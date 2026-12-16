"""One run of work: its states, its frozen inputs, what failed in it, and the controller that owns it.

The contracts every tool's run shares. What a run *says* -- events, progress, Summary and Details, the estimate -- is
:mod:`act.core.job_reporting`, which depends on this module and never the other way round (v0.9.0 P05-C; one module,
``shared/job_control.py``, before).

What lives here
---------------
* **States.** ``JobState`` and ``LEGAL_TRANSITIONS``: the complete vocabulary and the transition table, so an illegal
  move is rejected deterministically rather than being an emergent property of whoever wrote the controller.
* **The frozen run.** :func:`freeze_options` (the deep copy-and-freeze that makes a tool's options safe to hand to a
  worker), :class:`RunSnapshot` (one run's single source of truth) and :func:`capture_run`, which takes it at the moment
  a run is accepted.
* **What went wrong, and what may be retried.** :class:`FailureRecord`, :class:`FailureLog`, :class:`RetryRequest` and
  :class:`RunResult`, which settles what became of every occurrence.
* **What the UI may touch while a run exists.** :func:`is_locked` and :func:`is_available`, derived from the states.
* **The run's owner.** :class:`JobController` and the immutable :class:`JobSnapshot` it hands out.

Item failure is not job failure
-------------------------------
A run that lost some items but orchestrated fine is ``COMPLETED_WITH_FAILURES``, not ``FAILED``; ``FAILED`` is reserved
for a run that broke as a whole and is recorded as an item-less :class:`FailureRecord`. Keeping those apart is what makes
Retry Failed meaningful, and :class:`RunResult` derives the distinction rather than letting a caller assert it.

What deliberately does **not** live here
---------------------------------------
Nothing here starts a thread, runs work, touches a widget, reads a disk or writes a log: the controller coordinates a
worker that somebody else started, and its whole concurrency budget is one :class:`threading.Condition` guarding its own
state. There is no output placement of any kind: a destination choice reaches a run only inside its tool's frozen
options, and ``act.core.output_paths`` remains the only owner of paths. Nothing here reads a clock: every timestamp
arrives through a clock the caller injected.

The relationship with ``act.core.cancellation``
---------------------------------------------
The controller **extends** the cooperative pattern rather than replacing it. Its checkpoint raises that module's
:class:`ConversionCancelled`, and :meth:`JobController.cancel_check` has exactly the ``CancelCheck`` shape
``raise_if_cancelled`` accepts, so a worker keeps working whether it is handed a bare ``threading.Event().is_set`` or a
controller.

Importing a folder is a different job with a different Cancel button: ``act.core.importing.import_coordination`` owns
that one, does not import ``act.core.cancellation`` at all, and is unaffected by anything here.

Truthfulness
------------
Pause and cancel are *requests*. ``PAUSE_REQUESTED`` and ``CANCEL_REQUESTED`` exist as first-class states precisely so
the UI can say "Pause requested" while an indivisible stage keeps running, instead of claiming an OS call stopped
instantly. There is one place a request and a worker must agree on who went first (v0.7.2): a worker about to make a
result final asks :meth:`JobController.authorize_commit`, under the same lock the Cancel latch is taken under. Exactly
one of them wins, the outcome is recorded, and that lock is never held while the result is being made final.
"""

from __future__ import annotations

import contextlib
import dataclasses
import math
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import PurePath
from types import MappingProxyType
from typing import Any

from act.core import config as _config
from act.core.cancellation import ConversionCancelled
from act.core.importing.importing import (
    ImportContractError,
    ImportedFileSnapshot,
    ImportOptions,
    SupportedTypeCatalog,
    ensure_display_safe,
)

__all__ = [
    "JobContractError",
    "IllegalJobTransition",
    "OptionFreezeError",
    "RetryContractError",
    "JobState",
    "LEGAL_TRANSITIONS",
    "TERMINAL_STATES",
    "INPUT_LOCKED_STATES",
    "is_legal_transition",
    "require_legal_transition",
    "freeze_options",
    "is_frozen_options",
    "RunSnapshot",
    "FailureRecord",
    "FailureLog",
    "RetryRequest",
    "MAX_FAILURE_DETAIL",
    "JobSnapshot",
    "JobController",
    "capture_run",
    "ControlKind",
    "LOCK_MATRIX",
    "is_locked",
    "JobAction",
    "is_available",
    "ItemStatus",
    "ItemOutcome",
    "RunResult",
]


class JobContractError(ValueError):
    """Base for every invariant this module enforces."""


class IllegalJobTransition(JobContractError):
    """Raised for a state change the model does not allow."""


class OptionFreezeError(JobContractError):
    """Raised when an options payload cannot be frozen without keeping a live reference."""


class RetryContractError(JobContractError):
    """Raised when a retry would not refer to the exact original run."""


# --------------------------------------------------------------------------- #
# Job states
# --------------------------------------------------------------------------- #


class JobState(Enum):
    """Every state a single run may occupy."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSE_REQUESTED = "pause_requested"
    PAUSED = "paused"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELLED = "cancelled"
    SUCCEEDED = "succeeded"
    COMPLETED_WITH_FAILURES = "completed_with_failures"
    FAILED = "failed"


#: The four states from which nothing further may happen. A controller belongs to
#: one run: reaching any of these ends it, and it may not be revived by clearing
#: an event and starting again.
TERMINAL_STATES = frozenset({
    JobState.CANCELLED,
    JobState.SUCCEEDED,
    JobState.COMPLETED_WITH_FAILURES,
    JobState.FAILED,
})

#: The states in which the job owns its inputs, so imported-file and processing
#: option controls are read-only (Decision 9A). Deriving the per-control lock
#: matrix from this set is Phase 6's work; the set itself is vocabulary.
INPUT_LOCKED_STATES = frozenset({
    JobState.RUNNING,
    JobState.PAUSE_REQUESTED,
    JobState.PAUSED,
    JobState.CANCEL_REQUESTED,
})

_ENDINGS = frozenset({
    JobState.SUCCEEDED,
    JobState.COMPLETED_WITH_FAILURES,
    JobState.FAILED,
})

#: The complete transition table.
#:
#: Two entries are worth explaining, because both encode truthfulness rather than
#: tidiness:
#:
#: * ``PAUSE_REQUESTED`` may end the run directly. A pause asked for during an
#:   indivisible stage does not stop that stage, and the stage may well be the last
#:   one — reporting ``SUCCEEDED`` there is the honest outcome, and forcing a detour
#:   through ``PAUSED`` would mean claiming the job paused when it had finished.
#: * ``CANCEL_REQUESTED`` may also end in success or failure, not only in
#:   ``CANCELLED``. Cancel is a cooperative request checked at the next safe
#:   checkpoint; if the work genuinely completed before that checkpoint arrived,
#:   saying so is correct and pretending it was cancelled is not.
LEGAL_TRANSITIONS: Mapping[JobState, frozenset[JobState]] = MappingProxyType({
    JobState.IDLE: frozenset({JobState.RUNNING}),
    JobState.RUNNING: frozenset(
        {JobState.PAUSE_REQUESTED, JobState.CANCEL_REQUESTED} | _ENDINGS),
    JobState.PAUSE_REQUESTED: frozenset(
        {JobState.PAUSED, JobState.RUNNING, JobState.CANCEL_REQUESTED} | _ENDINGS),
    JobState.PAUSED: frozenset({JobState.RUNNING, JobState.CANCEL_REQUESTED}),
    JobState.CANCEL_REQUESTED: frozenset({JobState.CANCELLED} | _ENDINGS),
    JobState.CANCELLED: frozenset(),
    JobState.SUCCEEDED: frozenset(),
    JobState.COMPLETED_WITH_FAILURES: frozenset(),
    JobState.FAILED: frozenset(),
})


def is_legal_transition(current: JobState, proposed: JobState) -> bool:
    """Pure table lookup. No controller, no locking, no side effect."""
    if not isinstance(current, JobState) or not isinstance(proposed, JobState):
        raise JobContractError("transitions are between JobState members")
    return proposed in LEGAL_TRANSITIONS[current]


def require_legal_transition(current: JobState, proposed: JobState) -> None:
    """Raise :class:`IllegalJobTransition` unless the move is in the table."""
    if not is_legal_transition(current, proposed):
        raise IllegalJobTransition(
            f"{current.value} -> {proposed.value} is not a legal job transition")


# --------------------------------------------------------------------------- #
# Copy-safe option freezing
# --------------------------------------------------------------------------- #

#: Values that are already immutable and may be kept as they are.
_IMMUTABLE_SCALARS = (type(None), bool, int, str, bytes, PurePath, Enum)

#: Types that look container-ish but can never be frozen into a value: they either
#: alias a live buffer or carry executable/live state.
_ALWAYS_REJECTED = (bytearray, memoryview)


def _freeze_value(value: Any, path: str, seen: set[int]) -> Any:
    if isinstance(value, _ALWAYS_REJECTED):
        raise OptionFreezeError(
            f"{path}: {type(value).__name__} aliases a live buffer and cannot be frozen")
    if isinstance(value, _IMMUTABLE_SCALARS):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise OptionFreezeError(f"{path}: {value!r} is not a finite number")
        return value

    identifier = id(value)
    if identifier in seen:
        raise OptionFreezeError(f"{path}: options must not contain a reference cycle")
    seen.add(identifier)
    try:
        if isinstance(value, Mapping):
            frozen: dict[str, Any] = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise OptionFreezeError(
                        f"{path}: option keys must be strings, got {type(key).__name__}")
                frozen[key] = _freeze_value(item, f"{path}.{key}", seen)
            return MappingProxyType(frozen)
        if isinstance(value, (tuple, list)):
            return tuple(
                _freeze_value(item, f"{path}[{index}]", seen)
                for index, item in enumerate(value)
            )
        if isinstance(value, (set, frozenset)):
            members = tuple(
                _freeze_value(item, f"{path}{{}}", seen) for item in value)
            try:
                return frozenset(members)
            except TypeError as exc:
                raise OptionFreezeError(
                    f"{path}: a set may only hold hashable frozen values ({exc})") from exc
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            if not value.__dataclass_params__.frozen:
                raise OptionFreezeError(
                    f"{path}: {type(value).__name__} is a mutable dataclass; "
                    "pass a frozen one or a plain mapping")
            for entry in dataclasses.fields(value):
                _freeze_value(getattr(value, entry.name), f"{path}.{entry.name}", seen)
            return value
        raise OptionFreezeError(
            f"{path}: {type(value).__name__} is not a supported option value; "
            "options must be plain immutable data, never a live object")
    finally:
        seen.discard(identifier)


def freeze_options(options: Any) -> Mapping[str, Any]:
    """Deep-copy *options* into an immutable mapping, or refuse.

    The point is not tidiness, it is that a worker must not be able to observe a
    later edit. Lists become tuples and dicts become new read-only mappings, so
    mutating whatever was passed in afterwards cannot reach the snapshot.

    Anything that cannot be copied into a value — a widget, a variable, a callable,
    a thread, an open file, a mutable dataclass, a reference cycle — is **rejected**
    rather than stored as a live reference, because storing it would quietly turn a
    "frozen" snapshot into a window onto changing state.
    """
    if options is None:
        return MappingProxyType({})
    if not isinstance(options, Mapping):
        raise OptionFreezeError(
            f"options must be a mapping, got {type(options).__name__}")
    frozen: dict[str, Any] = {}
    for key, value in options.items():
        if not isinstance(key, str):
            raise OptionFreezeError(
                f"option keys must be strings, got {type(key).__name__}")
        frozen[key] = _freeze_value(value, key, set())
    return MappingProxyType(frozen)


def is_frozen_options(value: Any) -> bool:
    """True when *value* is exactly what :func:`freeze_options` produces."""
    if not isinstance(value, MappingProxyType):
        return False
    try:
        for key, item in value.items():
            if not isinstance(key, str):
                return False
            _freeze_value(item, key, set())
    except OptionFreezeError:
        return False
    return True


# --------------------------------------------------------------------------- #
# The frozen run
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class RunSnapshot:
    """One run's complete, frozen configuration — the only thing a worker reads.

    Decision 9A in data form: inputs, options and effective configuration are
    captured once, on the main thread, before any work starts. A preference saved,
    a checkbox toggled, or a file added afterwards cannot reach a run already under
    way, because the run never consults them again.

    ``tool_options`` is whatever a later adopting tool needs, deep-frozen on
    construction. This drop looks inside it for nothing: a destination mode, a
    bitrate or a metadata choice travels there opaquely, and Plan 2 stays the only
    owner of what a destination *means*.

    Not hashable in practice — ``EffectiveConfig`` and the frozen options mapping
    are unhashable by construction. Equality is well defined and is what to compare.
    """

    snapshot_id: str
    files: ImportedFileSnapshot
    catalog: SupportedTypeCatalog
    import_options: ImportOptions
    effective_config: "_config.EffectiveConfig"
    tool_options: Mapping[str, Any] = field(default_factory=dict)
    created_at: float = 0.0

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "snapshot_id", _require_identifier("snapshot_id", self.snapshot_id))
        if not isinstance(self.files, ImportedFileSnapshot):
            raise JobContractError(
                f"files must be an ImportedFileSnapshot, got {type(self.files).__name__}")
        if not isinstance(self.catalog, SupportedTypeCatalog):
            raise JobContractError("catalog must be a SupportedTypeCatalog")
        if not isinstance(self.import_options, ImportOptions):
            raise JobContractError("import_options must be an ImportOptions")
        if not isinstance(self.effective_config, _config.EffectiveConfig):
            raise JobContractError(
                "effective_config must be a captured config.EffectiveConfig")

        known = set(self.catalog.type_ids)
        unknown_selected = set(self.import_options.selected_type_ids) - known
        if unknown_selected:
            raise JobContractError(
                f"selected type ids are not in the catalog: {sorted(unknown_selected)}")
        unknown_files = {
            entry.supported_type_id for entry in self.files.files
        } - known
        if unknown_files:
            raise JobContractError(
                f"imported files reference types outside the catalog: "
                f"{sorted(unknown_files)}")

        # Freeze here rather than trusting the caller: this is the single point at
        # which a live payload can be turned away.
        object.__setattr__(self, "tool_options", freeze_options(self.tool_options))
        object.__setattr__(self, "created_at", _require_timestamp("created_at", self.created_at))

    @property
    def item_ids(self) -> tuple[str, ...]:
        """The ordered occurrence ids this run was created for."""
        return self.files.occurrence_ids

    @property
    def count(self) -> int:
        return self.files.count


# --------------------------------------------------------------------------- #
# Failures and retry
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class FailureRecord:
    """One thing that went wrong, tied to the run it went wrong in.

    ``item_id`` is ``None`` for a fatal, job-level failure. A fatal failure can
    never be retryable: Retry Failed re-runs *items*, and offering to retry a run
    that died as a whole would promise something the model cannot express.
    """

    item_id: str | None
    stage: str
    display_message: str
    technical_detail: str
    retryable: bool
    snapshot_id: str

    def __post_init__(self) -> None:
        if self.item_id is not None:
            object.__setattr__(self, "item_id", _require_identifier("item_id", self.item_id))
        object.__setattr__(self, "stage", _require_identifier("stage", self.stage))
        object.__setattr__(
            self,
            "display_message",
            _require_display_safe("display_message", self.display_message),
        )
        if not isinstance(self.technical_detail, str):
            raise JobContractError("technical_detail must be a string")
        if not isinstance(self.retryable, bool):
            raise JobContractError("retryable must be a bool")
        object.__setattr__(
            self, "snapshot_id", _require_identifier("snapshot_id", self.snapshot_id))
        if self.item_id is None and self.retryable:
            raise JobContractError(
                "a fatal job-level failure has no item to retry; set retryable=False")

    @property
    def is_fatal(self) -> bool:
        return self.item_id is None


@dataclass(frozen=True, slots=True)
class FailureLog:
    """The ordered failures of one run.

    Order is the order things failed, and it is what a retry follows. An item may
    appear once: a second record for the same item would make "the ordered subset of
    failed ids" ambiguous, and a retry built from an ambiguous list is a retry
    nobody can predict.
    """

    snapshot_id: str
    records: tuple[FailureRecord, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "snapshot_id", _require_identifier("snapshot_id", self.snapshot_id))
        if isinstance(self.records, (str, bytes)) or not isinstance(self.records, Iterable):
            raise JobContractError("records must be an iterable of FailureRecord")
        entries = tuple(self.records)
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, FailureRecord):
                raise JobContractError(
                    f"records must be FailureRecord, got {type(entry).__name__}")
            if entry.snapshot_id != self.snapshot_id:
                raise JobContractError(
                    f"failure for snapshot {entry.snapshot_id!r} does not belong to "
                    f"{self.snapshot_id!r}")
            if entry.item_id is not None:
                if entry.item_id in seen:
                    raise JobContractError(
                        f"item {entry.item_id!r} already has a failure record")
                seen.add(entry.item_id)
        object.__setattr__(self, "records", entries)

    @property
    def is_empty(self) -> bool:
        return not self.records

    @property
    def fatal(self) -> tuple[FailureRecord, ...]:
        return tuple(entry for entry in self.records if entry.is_fatal)

    def retryable_ids(self) -> tuple[str, ...]:
        """Retryable item ids, in the order they failed."""
        return tuple(
            entry.item_id for entry in self.records
            if entry.retryable and entry.item_id is not None
        )

    @property
    def has_retryable(self) -> bool:
        """Retry Failed is offered only when this is true."""
        return bool(self.retryable_ids())

    def for_item(self, item_id: str) -> FailureRecord | None:
        for entry in self.records:
            if entry.item_id == item_id:
                return entry
        return None


@dataclass(frozen=True, slots=True)
class RetryRequest:
    """Re-run only the failed items, against the **exact** original snapshot.

    ``snapshot`` is the original object, not a copy or a rebuild: a retry must use
    the configuration the run actually used, never today's widgets, today's settings
    or today's imported list. Tests assert object identity for that reason.

    Where a retried output lands is deliberately undecided here. That is an adopting
    plan's choice, made through Plan 2's services.
    """

    snapshot: RunSnapshot
    item_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.snapshot, RunSnapshot):
            raise RetryContractError(
                f"snapshot must be a RunSnapshot, got {type(self.snapshot).__name__}")
        if isinstance(self.item_ids, (str, bytes)) or not isinstance(self.item_ids, Iterable):
            raise RetryContractError("item_ids must be an iterable of item ids")
        entries = tuple(self.item_ids)
        if not entries:
            raise RetryContractError("a retry needs at least one item")
        known = set(self.snapshot.item_ids)
        seen: set[str] = set()
        for entry in entries:
            identifier = _require_identifier("item_id", entry)
            if identifier in seen:
                raise RetryContractError(f"item {identifier!r} is listed twice")
            seen.add(identifier)
            if identifier not in known:
                raise RetryContractError(
                    f"item {identifier!r} does not belong to snapshot "
                    f"{self.snapshot.snapshot_id!r}")
        object.__setattr__(self, "item_ids", entries)

    @classmethod
    def from_failures(
        cls,
        snapshot: RunSnapshot,
        failures: FailureLog,
        item_ids: Iterable[str] | None = None,
    ) -> "RetryRequest":
        """Build a retry from a run's own failure log.

        Rejects a foreign snapshot, an unknown item, an item that succeeded, one
        that failed unretryably, and a duplicate. With *item_ids* omitted, every
        retryable failure is retried.

        The result is always ordered by the failure log, whatever order the caller
        asked in, so the same set of ids always produces the same request.
        """
        if not isinstance(snapshot, RunSnapshot):
            raise RetryContractError("snapshot must be a RunSnapshot")
        if not isinstance(failures, FailureLog):
            raise RetryContractError("failures must be a FailureLog")
        if failures.snapshot_id != snapshot.snapshot_id:
            raise RetryContractError(
                f"failure log {failures.snapshot_id!r} does not belong to run "
                f"{snapshot.snapshot_id!r}")

        candidates = failures.retryable_ids()
        if not candidates:
            raise RetryContractError(
                "Retry Failed is unavailable: this run recorded no retryable failure")
        if item_ids is None:
            return cls(snapshot=snapshot, item_ids=candidates)

        if isinstance(item_ids, (str, bytes)) or not isinstance(item_ids, Iterable):
            raise RetryContractError("item_ids must be an iterable of item ids")
        requested = tuple(item_ids)
        if not requested:
            raise RetryContractError("a retry needs at least one item")
        allowed = set(candidates)
        seen: set[str] = set()
        for entry in requested:
            identifier = _require_identifier("item_id", entry)
            if identifier in seen:
                raise RetryContractError(f"item {identifier!r} is listed twice")
            seen.add(identifier)
            if identifier not in allowed:
                record = failures.for_item(identifier)
                if record is None:
                    reason = "it did not fail in this run"
                elif not record.retryable:
                    reason = "its failure is not retryable"
                else:  # pragma: no cover - covered by the branches above
                    reason = "it is not a retry candidate"
                raise RetryContractError(f"cannot retry {identifier!r}: {reason}")
        ordered = tuple(entry for entry in candidates if entry in seen)
        return cls(snapshot=snapshot, item_ids=ordered)

    @property
    def snapshot_id(self) -> str:
        return self.snapshot.snapshot_id

    @property
    def count(self) -> int:
        return len(self.item_ids)


# --------------------------------------------------------------------------- #
# Capture — Phase 6
#
# The moment a run is accepted. Everything a run will ever read is copied here, on
# the caller's own thread, and nothing is ever consulted again.
# --------------------------------------------------------------------------- #


def capture_run(
    *,
    snapshot_id: str,
    files: Any,
    catalog: SupportedTypeCatalog,
    import_options: ImportOptions,
    effective_config: "_config.EffectiveConfig",
    tool_options: Any = None,
    created_at: float = 0.0,
) -> RunSnapshot:
    """Freeze one run's complete configuration. Decision 9A, as a single call.

    *files* may be an :class:`~act.core.importing.importing.ImportedFileSnapshot` or anything
    that hands one back from a ``snapshot()`` method — the imported-file manager
    does. It is duck-typed on purpose: this module coordinates a run, and giving it
    an import to reach into would be the beginning of a second manager.

    Everything is copied, not referenced. ``tool_options`` is deep-frozen by
    :func:`freeze_options`, which refuses a widget, a variable, a callable, a
    thread, an open file, a mutable dataclass or a reference cycle rather than
    storing a live handle. The imported list arrives as an already-immutable
    snapshot. The result is the **only** configuration the run and any later retry
    may read: a preference saved, a checkbox toggled, a file added or the list
    cleared afterwards cannot reach it, because nothing consults them again.

    Call this on the thread that owns the widgets, before any worker starts.
    """
    if files is None:
        raise JobContractError("a run needs its imported files")
    if not isinstance(files, ImportedFileSnapshot):
        taker = getattr(files, "snapshot", None)
        if not callable(taker):
            raise JobContractError(
                "files must be an ImportedFileSnapshot or an object offering "
                f"snapshot(), got {type(files).__name__}")
        files = taker()
    return RunSnapshot(
        snapshot_id=snapshot_id,
        files=files,
        catalog=catalog,
        import_options=import_options,
        effective_config=effective_config,
        tool_options={} if tool_options is None else tool_options,
        created_at=created_at,
    )


# --------------------------------------------------------------------------- #
# The lock-state derivation — Phase 6
#
# §8 task 2 asks for a *UI-neutral derivation*, not a per-panel table. That is the
# right shape for this drop: §5.3 forbids any production panel from adopting this
# foundation, so a table of panel and widget names would be a table of names
# nothing may use, and it would drift the moment a panel was redesigned. What §6.11
# actually fixes is a rule about **kinds** of control, and a kind survives a
# redesign. Every member below is traceable to one phrase of that sentence.
# --------------------------------------------------------------------------- #


class ControlKind(Enum):
    """The kinds of control §6.11 distinguishes, and no others."""

    #: The imported-file list and everything that edits it: Add Files, Add Folder,
    #: Remove, Clear, Move Up/Down, and the selection itself.
    IMPORTED_INPUT = "imported_input"
    #: "processing-option controls" — a tool's own settings for the run.
    PROCESSING_OPTION = "processing_option"
    #: Pause, Resume, Cancel. Never an ordinary input, and never locked *as* one.
    JOB_CONTROL = "job_control"
    #: "log tabs" — Summary/Details and any other read-only view switch.
    LOG_VIEW = "log_view"
    #: "progress/status" — read-only reporting.
    PROGRESS_STATUS = "progress_status"
    #: "Open Output" — harmless navigation, not a processing input.
    OPEN_OUTPUT = "open_output"


#: Which kinds a run takes ownership of while it is active. Derived from the Phase 1
#: frozen set rather than restated, so the two can never disagree: if a state joins
#: ``INPUT_LOCKED_STATES``, everything below follows automatically.
_LOCKED_KINDS = frozenset({
    ControlKind.IMPORTED_INPUT,
    ControlKind.PROCESSING_OPTION,
})

#: The complete matrix, materialised so a test can walk every cell. Every kind
#: appears; a kind that is never locked maps to an empty set rather than being
#: absent, because "absent" and "never locked" must not look the same.
LOCK_MATRIX: Mapping[ControlKind, frozenset[JobState]] = MappingProxyType({
    kind: (INPUT_LOCKED_STATES if kind in _LOCKED_KINDS else frozenset())
    for kind in ControlKind
})


def is_locked(kind: ControlKind, state: JobState) -> bool:
    """Whether *kind* is read-only while a run sits in *state*.

    §6.11: inputs and processing options are locked while the job owns them —
    running, pause-requested, paused and cancel-requested. Job controls, log views,
    progress and Open Output are never locked; whether they are *meaningful* is a
    different question, answered by :func:`is_available`.
    """
    if not isinstance(kind, ControlKind):
        raise JobContractError(
            f"kind must be a ControlKind, got {type(kind).__name__}")
    if not isinstance(state, JobState):
        raise JobContractError(
            f"state must be a JobState, got {type(state).__name__}")
    return state in LOCK_MATRIX[kind]


class JobAction(Enum):
    """The run controls whose availability depends on where the run is."""

    START = "start"
    PAUSE = "pause"
    RESUME = "resume"
    CANCEL = "cancel"
    RETRY_FAILED = "retry_failed"


#: When each action is meaningful. Read straight off the Phase 1 transition table
#: wherever the action *is* a transition, so an action can never be offered for a
#: move the controller would refuse.
_ACTION_STATES: Mapping[JobAction, frozenset[JobState]] = MappingProxyType({
    JobAction.START: frozenset({JobState.IDLE}),
    JobAction.PAUSE: frozenset({JobState.RUNNING}),
    JobAction.RESUME: frozenset({JobState.PAUSE_REQUESTED, JobState.PAUSED}),
    JobAction.CANCEL: frozenset({
        JobState.RUNNING, JobState.PAUSE_REQUESTED, JobState.PAUSED}),
    # §6.14: offered only after a run that finished with something worth retrying.
    JobAction.RETRY_FAILED: frozenset({JobState.COMPLETED_WITH_FAILURES}),
})


def is_available(
    action: JobAction, state: JobState, *, has_retryable: bool = False) -> bool:
    """Whether *action* is meaningful in *state*.

    ``Retry Failed`` additionally requires at least one retryable failure (§6.14) —
    offering it after a run whose only failure was fatal would promise something
    the model cannot deliver.
    """
    if not isinstance(action, JobAction):
        raise JobContractError(
            f"action must be a JobAction, got {type(action).__name__}")
    if not isinstance(state, JobState):
        raise JobContractError(
            f"state must be a JobState, got {type(state).__name__}")
    if not isinstance(has_retryable, bool):
        raise JobContractError("has_retryable must be a bool")
    if state not in _ACTION_STATES[action]:
        return False
    if action is JobAction.RETRY_FAILED:
        return has_retryable
    return True


# --------------------------------------------------------------------------- #
# Item outcomes and the run's disposition — Phase 6
# --------------------------------------------------------------------------- #


class ItemStatus(Enum):
    """What became of one imported occurrence in one run.

    Three answers, all of them derivable and none of them policy. A tool that wants
    to *skip* an item decides that for itself and reports it however its own plan
    says; this drop only distinguishes what it can honestly tell from a snapshot
    and a failure log.
    """

    SUCCEEDED = "succeeded"
    FAILED = "failed"
    #: The run ended — usually cancelled — before this occurrence was reached. It is
    #: emphatically not a failure, and §6.14's Retry Failed never offers it.
    NOT_ATTEMPTED = "not_attempted"


@dataclass(frozen=True, slots=True)
class ItemOutcome:
    """One occurrence's result. Produced by :class:`RunResult`, never assembled loose.

    Contradictions are unconstructible rather than merely discouraged: a succeeded
    or unattempted item cannot carry a failure, and a failed one must carry the
    record that says why, for the same occurrence.

    There is deliberately **no output field.** §8's Phase 6 risk gate says to stop
    rather than add a generic output descriptor that would duplicate or contradict
    Plan 2, and an "output" on an item outcome is exactly that descriptor. Where a
    retried or original file lands stays Plan 2's to decide, through the adopting
    plan.
    """

    item_id: str
    status: ItemStatus
    failure: FailureRecord | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "item_id", _require_identifier("item_id", self.item_id))
        if not isinstance(self.status, ItemStatus):
            raise JobContractError(
                f"status must be an ItemStatus, got {type(self.status).__name__}")
        if self.failure is not None and not isinstance(self.failure, FailureRecord):
            raise JobContractError(
                f"failure must be a FailureRecord, got {type(self.failure).__name__}")
        if self.status is ItemStatus.FAILED:
            if self.failure is None:
                raise JobContractError("a failed item must carry the record that says why")
            if self.failure.item_id != self.item_id:
                raise JobContractError(
                    f"failure for {self.failure.item_id!r} cannot describe {self.item_id!r}")
        elif self.failure is not None:
            raise JobContractError(
                f"a {self.status.value} item carries no failure record")

    @property
    def succeeded(self) -> bool:
        return self.status is ItemStatus.SUCCEEDED

    @property
    def failed(self) -> bool:
        return self.status is ItemStatus.FAILED

    @property
    def retryable(self) -> bool:
        return self.failure is not None and self.failure.retryable


@dataclass(frozen=True, slots=True)
class RunResult:
    """One run's complete, ordered disposition — and the only thing a retry reads.

    Built by :meth:`settle` from three immutable facts: the snapshot the run was
    accepted with, the ordered failures it collected, and which occurrences it
    finished. Everything else is derived, so two counters can never disagree and a
    summary can never contradict the records it summarises.

    **An item failure never forces a job-level failure.** ``FAILED`` here means the
    run itself broke — a fatal, item-less :class:`FailureRecord`. A run that
    orchestrated fine and lost some items reports ``COMPLETED_WITH_FAILURES``, which
    is what makes Retry Failed possible at all (§6.14). Nothing in this class calls
    a controller; the disposition is a value the worker then settles *with*.
    """

    snapshot: RunSnapshot
    failures: FailureLog
    completed_ids: tuple[str, ...] = ()
    state: JobState = JobState.SUCCEEDED

    def __post_init__(self) -> None:
        if not isinstance(self.snapshot, RunSnapshot):
            raise JobContractError(
                f"snapshot must be a RunSnapshot, got {type(self.snapshot).__name__}")
        if not isinstance(self.failures, FailureLog):
            raise JobContractError(
                f"failures must be a FailureLog, got {type(self.failures).__name__}")
        if self.failures.snapshot_id != self.snapshot.snapshot_id:
            raise JobContractError(
                f"failure log {self.failures.snapshot_id!r} does not belong to run "
                f"{self.snapshot.snapshot_id!r}")
        if not isinstance(self.state, JobState):
            raise JobContractError(
                f"state must be a JobState, got {type(self.state).__name__}")
        if self.state not in TERMINAL_STATES:
            raise JobContractError(
                f"a run result describes a finished run; {self.state.value} is not "
                "a terminal state")

        known = set(self.snapshot.item_ids)
        failed = {
            entry.item_id for entry in self.failures.records if entry.item_id is not None}
        entries: list[str] = []
        seen: set[str] = set()
        for value in self.completed_ids:
            identifier = _require_identifier("item_id", value)
            if identifier in seen:
                raise JobContractError(f"item {identifier!r} is listed twice as completed")
            seen.add(identifier)
            if identifier not in known:
                raise JobContractError(
                    f"item {identifier!r} does not belong to snapshot "
                    f"{self.snapshot.snapshot_id!r}")
            if identifier in failed:
                raise JobContractError(
                    f"item {identifier!r} cannot have both succeeded and failed")
            entries.append(identifier)
        object.__setattr__(self, "completed_ids", tuple(entries))

        for entry in self.failures.records:
            if entry.item_id is not None and entry.item_id not in known:
                raise JobContractError(
                    f"failed item {entry.item_id!r} does not belong to snapshot "
                    f"{self.snapshot.snapshot_id!r}")

        if self.state is JobState.FAILED and not self.failures.fatal:
            raise JobContractError(
                "a job-level failure must record why it failed as a whole; an item "
                "failure is not a job failure")
        if self.state is JobState.COMPLETED_WITH_FAILURES and not failed:
            raise JobContractError(
                "completed_with_failures needs at least one failed item")
        if self.state is JobState.SUCCEEDED and self.failures.records:
            raise JobContractError(
                "a run that recorded a failure did not simply succeed")

    @classmethod
    def settle(
        cls,
        snapshot: RunSnapshot,
        failures: FailureLog | None = None,
        *,
        completed_ids: Iterable[str] = (),
        cancelled: bool = False,
    ) -> "RunResult":
        """Derive the one terminal disposition this run deserves.

        In order, because the order is the meaning:

        1. **Cancelled** wins outright. A run the user stopped is not a run that
           completed with failures, however many items it had lost by then — and it
           can never be overwritten by completion, because a cancelled result cannot
           be settled again into anything else.
        2. **A fatal failure** — a record with no item — means the run itself broke:
           ``FAILED``.
        3. **Any failed item** means the orchestration finished but the run lost
           something: ``COMPLETED_WITH_FAILURES``, and Retry Failed becomes possible.
        4. Otherwise ``SUCCEEDED``.

        Items that were never reached are neither failed nor completed. They are
        reported as ``NOT_ATTEMPTED`` rather than being invented into failures.
        """
        if not isinstance(snapshot, RunSnapshot):
            raise JobContractError("snapshot must be a RunSnapshot")
        log = FailureLog(snapshot_id=snapshot.snapshot_id) if failures is None else failures
        if not isinstance(cancelled, bool):
            raise JobContractError("cancelled must be a bool")
        if not isinstance(log, FailureLog):
            raise JobContractError("failures must be a FailureLog")

        if cancelled:
            state = JobState.CANCELLED
        elif log.fatal:
            state = JobState.FAILED
        elif any(entry.item_id is not None for entry in log.records):
            state = JobState.COMPLETED_WITH_FAILURES
        else:
            state = JobState.SUCCEEDED
        return cls(
            snapshot=snapshot,
            failures=log,
            completed_ids=tuple(completed_ids),
            state=state,
        )

    @property
    def outcomes(self) -> tuple[ItemOutcome, ...]:
        """Every occurrence, in the order the run was given them.

        Derived on demand from the snapshot and the failure log, so an outcome can
        never drift out of step with the records it was built from. Deliberate
        duplicates stay distinct because everything here is keyed on occurrence id,
        never on a path.
        """
        completed = set(self.completed_ids)
        results: list[ItemOutcome] = []
        for item_id in self.snapshot.item_ids:
            record = self.failures.for_item(item_id)
            if record is not None:
                results.append(ItemOutcome(
                    item_id=item_id, status=ItemStatus.FAILED, failure=record))
            elif item_id in completed:
                results.append(ItemOutcome(item_id=item_id, status=ItemStatus.SUCCEEDED))
            else:
                results.append(
                    ItemOutcome(item_id=item_id, status=ItemStatus.NOT_ATTEMPTED))
        return tuple(results)

    def outcome_for(self, item_id: str) -> ItemOutcome | None:
        identifier = _require_identifier("item_id", item_id)
        for entry in self.outcomes:
            if entry.item_id == identifier:
                return entry
        return None

    @property
    def counts(self) -> Mapping[ItemStatus, int]:
        """Derived, never stored — two counters cannot disagree if there is one."""
        tally: dict[ItemStatus, int] = {status: 0 for status in ItemStatus}
        for entry in self.outcomes:
            tally[entry.status] += 1
        return MappingProxyType(tally)

    @property
    def succeeded_count(self) -> int:
        return self.counts[ItemStatus.SUCCEEDED]

    @property
    def failed_count(self) -> int:
        return self.counts[ItemStatus.FAILED]

    @property
    def not_attempted_count(self) -> int:
        return self.counts[ItemStatus.NOT_ATTEMPTED]

    @property
    def has_retryable(self) -> bool:
        """Whether Retry Failed may be offered at all (§6.14)."""
        return self.failures.has_retryable

    @property
    def retryable_ids(self) -> tuple[str, ...]:
        return self.failures.retryable_ids()

    @property
    def cancelled(self) -> bool:
        return self.state is JobState.CANCELLED

    def retry(self, item_ids: Iterable[str] | None = None) -> "RetryRequest":
        """Build Retry Failed from this result, against the **exact** original snapshot.

        Reads nothing live: not a widget, not the current configuration, not the
        imported-file manager as it stands now. Everything comes from the snapshot
        this run was accepted with and the failures it actually recorded.
        """
        return RetryRequest.from_failures(self.snapshot, self.failures, item_ids)


# --------------------------------------------------------------------------- #
# The cooperative run controller — Phase 5
#
# Everything above is vocabulary: values that describe a run without owning one.
# This is the one object that *owns* a run's state, and it owns exactly that. It
# starts no thread, runs no work, touches no widget and reads no disk; a worker
# someone else started calls into it, and a UI someone else built reads it.
# --------------------------------------------------------------------------- #

#: A technical detail is allowed to be long, but not unbounded — it travels into a
#: snapshot that a UI may render. Anything past this is truncated rather than
#: refused, because losing the first two thousand characters of a diagnostic to a
#: validation error helps nobody.
MAX_FAILURE_DETAIL = 2000


@dataclass(frozen=True, slots=True)
class JobSnapshot:
    """One internally consistent moment of a run, safe to read from any thread.

    Every field is a plain immutable value. No lock, condition, event, callback,
    exception object or live collection is reachable from here, so holding one
    while the controller moves on cannot show a half-changed run — the snapshot
    you have is the run as it was, permanently.

    The invariants below are enforced rather than assumed, which is what makes
    "cancelled" trustworthy: a snapshot cannot claim :attr:`JobState.CANCELLED`
    unless a worker actually acknowledged the cancellation at a checkpoint.
    """

    run_id: str
    state: JobState
    revision: int = 0
    pause_requested: bool = False
    cancel_requested: bool = False
    cancel_acknowledged: bool = False
    failure_message: str = ""
    failure_detail: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "run_id", _require_identifier("run_id", self.run_id))
        if not isinstance(self.state, JobState):
            raise JobContractError(
                f"state must be a JobState, got {type(self.state).__name__}")
        object.__setattr__(self, "revision", _require_index("revision", self.revision))
        for name in ("pause_requested", "cancel_requested", "cancel_acknowledged"):
            value = getattr(self, name)
            if not isinstance(value, bool):
                raise JobContractError(f"{name} must be a bool, got {type(value).__name__}")
        object.__setattr__(
            self,
            "failure_message",
            _require_display_safe("failure_message", self.failure_message, allow_blank=True),
        )
        if not isinstance(self.failure_detail, str):
            raise JobContractError("failure_detail must be a string")

        expected_pause = self.state in (JobState.PAUSE_REQUESTED, JobState.PAUSED)
        if self.pause_requested is not expected_pause:
            raise JobContractError(
                f"pause_requested must be {expected_pause} in {self.state.value}")
        if self.cancel_acknowledged and not self.cancel_requested:
            raise JobContractError(
                "a cancellation cannot be acknowledged without having been requested")
        if self.state is JobState.CANCEL_REQUESTED and not self.cancel_requested:
            raise JobContractError("cancel_requested must be set in cancel_requested")
        if self.state is JobState.CANCELLED and not self.cancel_acknowledged:
            raise JobContractError(
                "a run is cancelled only once a worker acknowledged it at a checkpoint; "
                "requesting cancellation is not acknowledgement")
        if self.state is JobState.FAILED and not self.failure_message:
            raise JobContractError("a failed run must say why: record a message")
        if self.state is not JobState.FAILED and (self.failure_message or self.failure_detail):
            raise JobContractError(
                f"a {self.state.value} run carries no failure information")

    @property
    def is_terminal(self) -> bool:
        return self.state in TERMINAL_STATES

    @property
    def is_running(self) -> bool:
        return self.state is JobState.RUNNING

    @property
    def is_paused(self) -> bool:
        """The worker has actually stopped at a checkpoint — not merely been asked to."""
        return self.state is JobState.PAUSED

    @property
    def pause_pending(self) -> bool:
        """``Pause requested``: asked for, and truthfully not yet acknowledged."""
        return self.state is JobState.PAUSE_REQUESTED

    @property
    def inputs_locked(self) -> bool:
        return self.state in INPUT_LOCKED_STATES

    @property
    def succeeded(self) -> bool:
        return self.state in (JobState.SUCCEEDED, JobState.COMPLETED_WITH_FAILURES)

    @property
    def cancelled(self) -> bool:
        return self.state is JobState.CANCELLED

    @property
    def failed(self) -> bool:
        return self.state is JobState.FAILED


def _bounded_detail(value: object) -> str:
    """Accept technical text; refuse a live exception object.

    Passing the exception itself is the easy mistake, and it is the one that puts a
    mutable object with live traceback frames into a value that crosses threads.
    Refusing it here means the caller writes ``f"{type(exc).__name__}: {exc}"`` once,
    which is also what every existing tool already does.
    """
    if isinstance(value, BaseException):
        raise JobContractError(
            "pass technical text, not the exception object: an exception is mutable "
            "and carries live frames, so it must not enter a snapshot")
    if not isinstance(value, str):
        raise JobContractError(
            f"failure detail must be a string, got {type(value).__name__}")
    if len(value) > MAX_FAILURE_DETAIL:
        return value[:MAX_FAILURE_DETAIL - 1].rstrip() + "…"
    return value


class JobController:
    """One run's cooperative state: pause, resume, cancel, and how it ended.

    **Cooperative, never forced.** Pause and cancel are *requests*. This object
    suspends no thread and terminates no process; it changes what the next
    checkpoint does. That is why ``PAUSE_REQUESTED`` and ``CANCEL_REQUESTED`` are
    first-class states — so a UI can honestly say "Pause requested" while an
    indivisible stage keeps running, instead of claiming an ``ffmpeg`` call stopped
    the instant a button was pressed.

    **One run, one controller.** Reaching a terminal state ends it. There is no
    ``reset``: reviving a finished run by clearing a flag is exactly how a stale
    cancellation ends up stopping fresh work.

    Typical worker shape, unchanged from what the existing tools already write::

        try:
            for chapter in chapters:
                controller.checkpoint()       # pauses here, or raises here
                convert(chapter)
            controller.succeed()
        except ConversionCancelled:
            cleanup()                          # the worker's own, first
            controller.finish_cancelled()      # then the run is truly cancelled
        except Exception as exc:
            controller.fail("Conversion failed.", f"{type(exc).__name__}: {exc}")

    A worker written against :func:`~act.core.cancellation.raise_if_cancelled` needs
    no rewrite either: :meth:`cancel_check` has exactly the shape that function
    expects, so ``raise_if_cancelled(controller.cancel_check)`` works.

    **Thread safety.** Every command may be called from any thread. State lives
    behind one :class:`threading.Condition` built on a deliberately *non-reentrant*
    lock, so an accidental re-entry deadlocks a test rather than silently
    succeeding. No listener is ever called while that lock is held.
    """

    __slots__ = (
        "_run_id", "_condition", "_state", "_revision", "_cancel_requested",
        "_cancel_acknowledged", "_failure_message", "_failure_detail", "_listener",
        "_commits_in_flight", "_starts_in_progress", "_cancel_pending", "_cancel_clicked_at",
        "_cancel_clock",
    )

    def __init__(
        self,
        run_id: str,
        *,
        listener: "Callable[[JobSnapshot], Any] | None" = None,
        cancel_clock: "Callable[[], float] | None" = None,
    ) -> None:
        if listener is not None and not callable(listener):
            raise JobContractError("listener must be callable")
        if cancel_clock is not None and not callable(cancel_clock):
            raise JobContractError("cancel_clock must be callable")
        self._run_id = _require_identifier("run_id", run_id)
        # A plain Lock, not the default RLock: re-entering from a listener is a bug,
        # and a bug that deadlocks a test is worth far more than one that does not.
        self._condition = threading.Condition(threading.Lock())
        self._state = JobState.IDLE
        self._revision = 0
        self._cancel_requested = False
        self._cancel_acknowledged = False
        self._failure_message = ""
        self._failure_detail = ""
        self._listener = listener
        self._commits_in_flight = 0
        # v0.8.x P5-H-R1: child processes being created right now (``starting``), and a Cancel waiting for them before it
        # latches (``request_cancel``), so that no child of this run is created after the latch. Guarded by the one lock.
        self._starts_in_progress = 0
        self._cancel_pending = False
        # v0.8.x P5-I-R3: when the first Cancel arrived, read from the injected *cancel_clock* (the tools give
        # ``time.monotonic``; this module reads no clock of its own) before it waited for anything: the instant every
        # stopping deadline of the run is measured from. Read-only to everyone else; no behaviour uses it here.
        self._cancel_clock = cancel_clock
        self._cancel_clicked_at: "float | None" = None

    # -- reading ----------------------------------------------------------- #

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def state(self) -> JobState:
        with self._condition:
            return self._state

    @property
    def revision(self) -> int:
        with self._condition:
            return self._revision

    @property
    def is_terminal(self) -> bool:
        with self._condition:
            return self._state in TERMINAL_STATES

    @property
    def is_running(self) -> bool:
        with self._condition:
            return self._state is JobState.RUNNING

    @property
    def pause_requested(self) -> bool:
        with self._condition:
            return self._state in (JobState.PAUSE_REQUESTED, JobState.PAUSED)

    @property
    def cancel_acknowledged(self) -> bool:
        with self._condition:
            return self._cancel_acknowledged

    @property
    def commits_in_flight(self) -> int:
        """How many results were authorized to become final and have not finished trying.

        Once cancellation has been requested this can only fall, because nothing new is
        authorized. So reading it after :meth:`request_cancel` is the complete answer to
        "what can still appear now?": at most this many results, and nothing else.
        """
        with self._condition:
            return self._commits_in_flight

    def snapshot(self) -> JobSnapshot:
        """The run as it is right now. Reading changes nothing and blocks nobody."""
        with self._condition:
            return self._snapshot_locked()

    @property
    def cancel_pending(self) -> bool:
        """v0.8.x P5-I-R3: a Cancel has arrived (latched, or waiting for the starts in progress to finish). A counted
        start reads it to stop waiting and let the latch through. Reading changes nothing; never blocks for long."""
        with self._condition:
            return self._cancel_pending or self._cancel_requested

    @property
    def cancel_clicked_at(self) -> "float | None":
        """v0.8.x P5-I-R3: the injected ``cancel_clock`` read at the first :meth:`request_cancel` on a run that had not
        ended, before it waited for anything; ``None`` before any, or with no clock injected. Every route's stopping
        deadline is measured from it."""
        with self._condition:
            return self._cancel_clicked_at

    def cancel_check(self) -> bool:
        """Whether cancellation has been requested — the existing ``CancelCheck`` shape.

        Hand this straight to ``raise_if_cancelled`` or to any worker already written
        against a ``threading.Event().is_set``. It reports the *request*, not the
        acknowledgement, which is exactly what the old predicate always meant.
        """
        with self._condition:
            return self._cancel_requested

    # -- commands ---------------------------------------------------------- #

    def start(self) -> JobSnapshot:
        """Begin the run. Legal once, from ``IDLE``.

        Starting a second time raises: a controller belongs to one run, and a
        terminal run may never be revived by starting it again.
        """
        return self._command(JobState.RUNNING, allowed_from=(JobState.IDLE,), strict=True)

    def request_pause(self) -> JobSnapshot:
        """Ask the worker to pause at its next safe checkpoint.

        Truthful by construction: this reaches ``PAUSE_REQUESTED`` and stops there.
        Only the worker, arriving at :meth:`checkpoint`, can make it ``PAUSED``.

        A no-op — not an error — when there is nothing to pause: before the run
        starts, while already pausing or paused, once cancellation has been
        requested (cancel outranks pause), and after the run has ended. A disabled
        button should not raise.
        """
        return self._command(JobState.PAUSE_REQUESTED, allowed_from=(JobState.RUNNING,))

    def resume(self) -> JobSnapshot:
        """Return a paused or pausing run to ``RUNNING`` and wake any waiter.

        A no-op when the run is not pausing or paused, so it can never resurrect
        work that was cancelled, failed or completed.
        """
        return self._command(
            JobState.RUNNING, allowed_from=(JobState.PAUSE_REQUESTED, JobState.PAUSED))

    def request_cancel(self) -> JobSnapshot:
        """Ask the run to stop at its next checkpoint. Idempotent, from any thread.

        Cancel outranks pause: it wakes a worker waiting in :meth:`checkpoint`, and
        that worker re-checks cancellation before it re-checks pause.

        Requested **before** the run starts, the flag is recorded while the state
        stays ``IDLE`` — there is nothing running to cancel yet, and the first
        checkpoint after :meth:`start` will honour it. Requested **after** the run
        has ended it does nothing at all, because a finished run must not start
        describing itself as cancelled.

        v0.8.x P5-H-R1: a child process being created (:meth:`starting`) is created
        before the latch, and is the Cancel's to stop, or is refused. Cancel first
        refuses any new start, then waits on the condition (the lock let go) for the
        creations already in progress, which are spawns and nothing longer, and only
        then latches. It never waits for any work.
        """
        clicked = self._cancel_clock() if self._cancel_clock is not None else None  # the caller's clock, never under the lock
        with self._condition:
            if self._state in TERMINAL_STATES:
                return self._snapshot_locked()
            if self._cancel_clicked_at is None:
                self._cancel_clicked_at = clicked
            self._cancel_pending = True
            while self._starts_in_progress:
                self._condition.wait()
            if self._state in TERMINAL_STATES:
                return self._snapshot_locked()
            changed = not self._cancel_requested
            self._cancel_requested = True
            if self._state in (
                    JobState.RUNNING, JobState.PAUSE_REQUESTED, JobState.PAUSED):
                # One observable change, so one revision and one notification: the
                # state move carries the flag with it.
                self._set_locked(JobState.CANCEL_REQUESTED)
                changed = True
            elif changed:
                # Requested before the run started: the flag moved, the state did not.
                self._revision += 1
                self._condition.notify_all()
            snapshot = self._snapshot_locked()
        if changed:
            self._dispatch(snapshot)
        return snapshot

    # -- the commit boundary ------------------------------------------------ #

    def authorize_commit(self) -> bool:
        """Cancel or this commit: whichever takes the lock first wins (review finding P1-R01).

        ``False`` means cancellation was requested first, and the result must not become
        final. ``True`` means this commit won: it is recorded before the lock is released,
        so a :meth:`request_cancel` arriving now can be told about it, and the caller
        proceeds with no lock held. A checked flag alone cannot do this. It orders the read
        but leaves nothing behind, so nobody could tell a commit about to land from none
        at all. Pair each ``True`` with :meth:`commit_finished`.

        Deliberately not a state change and not a new revision: no observer of the run
        has anything new to show until the commit's own result arrives.
        """
        with self._condition:
            if self._cancel_requested:
                return False
            self._commits_in_flight += 1
            return True

    @contextlib.contextmanager
    def starting(self, message: str = "Cancelled.") -> Iterator[None]:
        """Start one child process of this run, ordered against Cancel (v0.8.x P5-H-R1).

        The body (the spawn, and whatever must be in place before anyone may stop it) runs
        with the lock let go but counted as a start in progress, and :meth:`request_cancel`
        does not latch while one is. If cancellation was requested first, or is waiting to
        latch, :class:`ConversionCancelled` is raised and the body never runs; otherwise the
        latch cannot be set until the body has finished, so the child exists, and can be
        found and stopped, before it is. :meth:`authorize_commit`'s count does not hold
        Cancel back, which is right for a commit that must not hold Cancel up and wrong for
        a start that must never follow it. The body must be short (a Cancel waits for it)
        and must never request Cancel itself, which would wait for its own start.
        """
        with self._condition:
            if self._cancel_requested or self._cancel_pending:
                raise ConversionCancelled(message)
            self._starts_in_progress += 1
        try:
            yield
        finally:
            with self._condition:
                self._starts_in_progress -= 1
                if not self._starts_in_progress:
                    self._condition.notify_all()

    def commit_finished(self) -> None:
        """The authorized attempt is over, whether or not the result became final."""
        with self._condition:
            if self._commits_in_flight <= 0:
                raise JobContractError("commit_finished without an authorized commit")
            self._commits_in_flight -= 1

    # -- the worker-facing checkpoint --------------------------------------- #

    def checkpoint(self) -> None:
        """The cooperative boundary. Returns, blocks, or raises.

        * Running — returns immediately. This is the common path and costs one
          uncontended lock acquisition, so it is safe between chapters or chunks.
        * Pause requested — acknowledges it by moving to ``PAUSED``, then waits on
          the condition. Waiting **releases the lock**, so the UI can still read a
          snapshot, resume, or cancel while the worker sleeps. There is no polling,
          no sleep and no timeout: the worker is woken, not checked on.
        * Cancelled — records the acknowledgement exactly once and raises
          :class:`~act.core.cancellation.ConversionCancelled`, so the worker's own
          ``try/finally`` cleanup runs before the run settles.
        * Terminal — returns. The run is over; a late checkpoint is not an error.

        Every wake re-checks everything from the top, so a spurious wake-up simply
        waits again and a cancel that arrives during a pause is honoured on the
        next pass rather than being lost.
        """
        while True:
            paused: JobSnapshot | None = None
            cancelled: JobSnapshot | None = None
            with self._condition:
                if self._state in TERMINAL_STATES:
                    return
                if self._cancel_requested:
                    # Cancel outranks pause, and is checked first for that reason.
                    if self._state is not JobState.CANCEL_REQUESTED:
                        self._set_locked(JobState.CANCEL_REQUESTED)
                    self._acknowledge_locked()
                    cancelled = self._snapshot_locked()
                elif self._state is JobState.PAUSE_REQUESTED:
                    self._set_locked(JobState.PAUSED)
                    paused = self._snapshot_locked()
                elif self._state is JobState.PAUSED:
                    self._condition.wait()
                    continue
                else:
                    return
            # The lock is released here, which is why a listener may safely call
            # back into this controller.
            if cancelled is not None:
                self._dispatch(cancelled)
                raise ConversionCancelled("Cancelled.")
            self._dispatch(paused)

    # -- terminal settlement ------------------------------------------------ #

    def succeed(self) -> JobSnapshot:
        """Settle the run as ``SUCCEEDED``. Exactly one terminal result may win."""
        return self._settle(JobState.SUCCEEDED)

    def complete_with_failures(self) -> JobSnapshot:
        """Settle as ``COMPLETED_WITH_FAILURES``: it finished, some items did not."""
        return self._settle(JobState.COMPLETED_WITH_FAILURES)

    def fail(self, message: str, detail: str = "") -> JobSnapshot:
        """Settle the run as ``FAILED``, with a display-safe reason.

        The message is validated *before* the state moves, so a badly formed reason
        cannot leave a run half-settled, and the detail refuses a live exception.
        """
        safe_message = _require_display_safe("failure message", message)
        safe_detail = _bounded_detail(detail)
        return self._settle(
            JobState.FAILED, failure=(safe_message, safe_detail))

    def finish_cancelled(self) -> JobSnapshot:
        """Settle the run as ``CANCELLED`` — only after the worker acknowledged it.

        Called by the worker once its own cleanup is done, which is what makes
        ``CANCELLED`` mean "it has actually stopped" rather than "someone clicked
        Cancel". Refuses outright if no checkpoint ever observed the cancellation,
        because a fabricated acknowledgement is worse than a loud error.
        """
        with self._condition:
            if not self._cancel_acknowledged:
                raise JobContractError(
                    "the worker has not acknowledged cancellation at a checkpoint; a "
                    "run may not be reported cancelled until it has actually stopped")
            if self._commits_in_flight:
                raise JobContractError(
                    "a result this run authorized may still become final; a run may "
                    "not be reported cancelled until that attempt has finished")
        return self._settle(JobState.CANCELLED)

    # -- internals ---------------------------------------------------------- #

    def _command(
        self,
        proposed: JobState,
        *,
        allowed_from: tuple[JobState, ...],
        strict: bool = False,
    ) -> JobSnapshot:
        """Apply one UI command, or do nothing when it does not apply.

        ``strict`` is for :meth:`start`, where "you already started" is a programming
        error worth raising. The pause/resume commands are buttons, and a button
        pressed in a state where it means nothing should be inert, not explosive.
        """
        with self._condition:
            if self._state not in allowed_from:
                if strict:
                    require_legal_transition(self._state, proposed)
                return self._snapshot_locked()
            self._set_locked(proposed)
            snapshot = self._snapshot_locked()
        self._dispatch(snapshot)
        return snapshot

    def _settle(
        self, proposed: JobState, failure: tuple[str, str] | None = None) -> JobSnapshot:
        with self._condition:
            # ``require_legal_transition`` inside ``_set_locked`` is what makes a
            # second terminal result impossible: every terminal state maps to an
            # empty set of successors, so the second attempt raises rather than
            # replacing the first.
            self._set_locked(proposed)
            if failure is not None:
                self._failure_message, self._failure_detail = failure
            snapshot = self._snapshot_locked()
        self._dispatch(snapshot)
        return snapshot

    def _set_locked(self, proposed: JobState) -> None:
        """The single authority for changing state. Nothing else assigns ``_state``.

        Every move is checked against the frozen Phase 1 table first, so an illegal
        transition cannot reach the attribute by any path — including a future one
        somebody adds without reading this docstring.
        """
        require_legal_transition(self._state, proposed)
        self._state = proposed
        self._revision += 1
        # Waking on every state change means no waiter can miss the one it needed.
        self._condition.notify_all()

    def _acknowledge_locked(self) -> bool:
        """Record that a worker observed the cancellation. At most once per run."""
        if self._cancel_acknowledged:
            return False
        self._cancel_acknowledged = True
        self._revision += 1
        return True

    def _snapshot_locked(self) -> JobSnapshot:
        return JobSnapshot(
            run_id=self._run_id,
            state=self._state,
            revision=self._revision,
            pause_requested=self._state in (JobState.PAUSE_REQUESTED, JobState.PAUSED),
            cancel_requested=self._cancel_requested,
            cancel_acknowledged=self._cancel_acknowledged,
            failure_message=self._failure_message,
            failure_detail=self._failure_detail,
        )

    def _dispatch(self, snapshot: "JobSnapshot | None") -> None:
        """Call the listener with the lock released, or not at all."""
        if snapshot is None or self._listener is None:
            return
        self._listener(snapshot)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"JobController(run_id={self._run_id!r}, state={self.state.value})"


# --------------------------------------------------------------------------- #
# Local validators
#
# Deliberately duplicated in name only: these delegate nothing to the filesystem
# and exist so this module raises JobContractError rather than leaking the
# importing module's error type for a job-side field.
# --------------------------------------------------------------------------- #


def _require_display_safe(field_name: str, value: object, *, allow_blank: bool = False) -> str:
    """Reuse the importing module's one display-safety rule, raise this module's error.

    The rule lives in exactly one place — duplicating it is how two surfaces end up
    disagreeing about what "concise" means — but a job-side field that breaks it
    should still fail as a :class:`JobContractError`.
    """
    try:
        return ensure_display_safe(field_name, value, allow_blank=allow_blank)
    except ImportContractError as exc:
        raise JobContractError(str(exc)) from exc


def _require_identifier(field_name: str, value: object) -> str:
    if not isinstance(value, str):
        raise JobContractError(
            f"{field_name} must be a string, got {type(value).__name__}")
    text = value.strip()
    if not text:
        raise JobContractError(f"{field_name} must not be blank")
    if any(character.isspace() for character in text):
        raise JobContractError(f"{field_name} must not contain whitespace: {text!r}")
    return text


def _require_index(field_name: str, value: object, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise JobContractError(f"{field_name} must be an int, got {type(value).__name__}")
    if value < minimum:
        raise JobContractError(f"{field_name} must be >= {minimum}, got {value}")
    return value


def _require_timestamp(field_name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise JobContractError(f"{field_name} must be a number, got {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise JobContractError(f"{field_name} must be finite, got {value!r}")
    if number < 0:
        raise JobContractError(f"{field_name} must not be negative, got {value!r}")
    return number
