"""Reusable Tk adapters for the importing and job-control foundation.

v0.6.0 Drop 3 (Plan 3), Phase 8 — §6.15 of the active drop.

This module is the *only* place in Plan 3 that is allowed to know Tk exists, and it
is deliberately the thinnest layer in the drop. Every decision it renders was already
made somewhere else:

===========================  =========================================================
Question                     Who answers it
===========================  =========================================================
What is in the list?         :class:`~act.core.importing.importing.ImportedFileManager`
What may be added?           :func:`~act.core.importing.importing.scan_roots` / ``validate_direct_files``
When may a scan start?       :class:`~act.core.importing.import_coordination.ImportCoordinator`
What state is the job in?    :class:`~act.core.jobs.JobController`, through its events
Which controls are locked?   :data:`~act.core.jobs.LOCK_MATRIX` / ``is_locked``
Which buttons are offered?   :func:`~act.core.jobs.is_available`
Which events count?          :class:`~act.core.job_reporting.JobEventStream`
What does Summary say?       :func:`~act.core.job_reporting.project_summary`
What does Details say?       :func:`~act.core.job_reporting.detail_lines`
How much progress?           :class:`~act.core.job_reporting.ProgressView`
How long is left?            :class:`~act.core.job_reporting.EtaEstimator`
Where does a log line go?    :class:`~act.core.job_reporting.LoggerBridge`
What does it look like?      :mod:`act.ui.theme` — ``ACT.*`` on Windows, native on aqua
===========================  =========================================================

Nothing above is reimplemented here. There is no second manager, no second
coordinator, no second cancellation controller, no second event stream, no second
progress implementation, no second logger bridge, no second estimator, no output
planner and no job-state authority. If a question is not answered by one of the
services in that table, this module does not answer it either.

Composition, not inheritance
---------------------------
§6.15 asks for "composition and callback/protocol boundaries rather than a universal
base panel or inheritance hierarchy that later tools must fight". So every class here
*owns* a ``frame`` rather than *being* one, every decision a tool must make arrives as
a callback, and nothing is abstract. A future production panel builds what it wants
and hands these components a parent widget; it never inherits from one, and it is
never forced into a layout this module chose.

The main-thread rule, made testable
-----------------------------------
Widgets, Tk variables, dialogs, styles, ``ProgressIndicator`` and ``after`` scheduling
are touched on the thread that constructed the adapter, and on no other. That is not
left to convention: every method that could reach Tk begins with
:meth:`MainThreadGuard.require`, so a call from a worker raises :class:`MainThreadError`
*before* a widget is read or written, and a test can prove it by calling from a thread
and finding the widget unchanged. Workers communicate one way only — by putting
immutable values on a queue that the main thread drains.

One scheduled callback
----------------------
:class:`MainThreadPump` owns the single ``after`` chain. Import polling and job event
draining both ride on it, so "how often does this adapter wake up" has exactly one
answer and "is anything still scheduled after close" has exactly one place to look.
:class:`~act.core.importing.import_coordination.ImportPoller` is composed rather than replaced: it
is handed the pump's ``schedule``/``cancel`` seam, which is the same shape as
``root.after``/``root.after_cancel``, so its approved Phase 4 lifecycle keeps running
while the pump keeps the promise that at most one Tk callback is ever outstanding.

What this module still does not do
----------------------------------
It adopts nothing. No production panel imports it, the launcher gains no seventh tool,
no output is created, reserved, inspected or validated, no source file is touched, no
subprocess runs, no setting is written, and no real broad location is scanned. Plans
4–8 own adoption; Plan 9 owns the remaining visual and platform work.

v0.6.6 Phase 2 — Light/Dark and the ordered-list keyboard contract
-------------------------------------------------------------------
Two additions make this module's Activity and importer/list components satisfy the
Frozen UI Contract's §3/§4 without any adopting panel changing its own layout:

* :func:`style_tk_widget` colors the classic Tk widgets this module owns
  (:class:`ImportedFileList`'s ``Listbox``, :class:`SummaryDetailsView`'s two
  ``Text`` widgets) from *either* bundle shape a caller may hold — the existing
  ``ui_theme`` shell bundle (``mode == "windows"``, ``ACT.*``) or the v0.6.6
  ``act.ui.appearance`` compact bundle (``mode == "compact"``, ``Compact.*``) —
  dispatching on the bundle's own ``mode`` rather than asking a panel to know which
  colorer its theme needs. Both :class:`ImportedFileList` and
  :class:`SummaryDetailsView` gained ``apply_appearance()`` so a caller holding a live
  ``act.ui.appearance`` listener registration can re-color these raw Tk widgets in
  place after a toggle — the one thing ``ttk.Style`` mutation cannot reach, exactly
  the gap :mod:`act.ui.appearance` documents for a ``Toplevel``'s own background.
* :func:`bind_list_shortcuts` binds the frozen ordered-list keyboard contract — Ctrl/
  Cmd+A, Delete/BackSpace, Alt+Up/Alt+Down — to one ``Listbox``. :class:`ImportedFileList`
  uses it on its own listbox, and an adopting panel with its own bespoke ``Listbox``
  (a dense tool's per-Book track list, for instance) may call it directly, which is
  how a shared primitive reaches a widget this module never built. Shift-click range
  selection and Ctrl/Cmd-click additive selection need no binding: Tk's own
  ``selectmode="extended"`` already does both.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from tkinter import font as tkfont
from tkinter import ttk

from act.ui import appearance, theme as ui_theme
from act.core.importing.import_coordination import (
    DEFAULT_POLL_INTERVAL_MS,
    ImportCoordinator,
    ImportOutcome,
    ImportPoller,
    OutcomeStatus,
    StartOutcome,
    TERMINAL_STATUSES,
)
from act.core.importing.importing import (
    IdFactory,
    ImportedFileManager,
    ImportOptions,
    ImportRoot,
    RootKind,
    ScanRequest,
    SupportedTypeCatalog,
)
from act.core.job_reporting import (
    CALCULATING,
    DEFAULT_PUMP_LIMIT,
    EtaEstimator,
    JobEvent,
    JobEventStream,
    LoggerBridge,
    ProgressMode,
    ProgressView,
    SummaryView,
    detail_lines,
    project_summary,
)
from act.core.jobs import ControlKind, JobAction, JobState, RunResult, is_available, is_locked

__all__ = [
    "JobUiError",
    "MainThreadError",
    "MainThreadGuard",
    "DEFAULT_PUMP_INTERVAL_MS",
    "style_name",
    "style_tk_widget",
    "bind_list_shortcuts",
    "queue_pull",
    "MainThreadPump",
    "LockGroup",
    "ImportedFileList",
    "ImportOptionsBar",
    "ImportStatusBar",
    "ImportAdapter",
    "JobControlBar",
    "JobStatusView",
    "SummaryDetailsView",
    "JobAdapter",
    "eta_is_estimated",
    "ask_files",
    "ask_folder",
    "ask_confirm",
    "import_choice_accepted",
]

#: How often the single ``after`` chain wakes up. The same default the approved Phase 4
#: poller already uses, so composing the two changes nobody's cadence.
DEFAULT_PUMP_INTERVAL_MS = DEFAULT_POLL_INTERVAL_MS

#: How many follow-up outcomes one user action may resolve to before the adapter stops
#: chasing them. A confirmation resolves to a commit, and that is the end of it; the
#: bound exists so a future coordinator change can never turn this into a spin.
_MAX_OUTCOME_FOLLOW_UPS = 4

#: Distinguishes "the caller passed nothing" from "the caller passed ``None``", which
#: for ``home`` are genuinely different requests — the same sentinel the coordinator
#: uses, for the same reason.
_UNSET = object()


class JobUiError(RuntimeError):
    """Raised when an adapter is used in a way its contract forbids."""


class MainThreadError(JobUiError):
    """Raised when Tk would have been touched from somewhere other than its thread."""


# --------------------------------------------------------------------------- #
# Thread ownership
# --------------------------------------------------------------------------- #


class MainThreadGuard:
    """Remembers which thread owns Tk, and refuses every other one.

    Constructed by each adapter on the thread that built its widgets, which in a Tk
    application is the main thread. ``thread_id`` exists so a test can construct an
    adapter on one thread and still assert what a *different* identity would be told;
    production code never passes it.

    :meth:`require` raises rather than returning a flag on purpose. A guard that can
    be ignored is a comment, and the whole point of §5.1 is that the boundary holds
    even when somebody forgets it exists.
    """

    __slots__ = ("_thread_id",)

    def __init__(self, thread_id: int | None = None) -> None:
        self._thread_id = threading.get_ident() if thread_id is None else int(thread_id)

    @property
    def thread_id(self) -> int:
        return self._thread_id

    @property
    def is_current(self) -> bool:
        return threading.get_ident() == self._thread_id

    def require(self, action: str) -> None:
        if not self.is_current:
            raise MainThreadError(
                f"{action}() touches Tk and must run on the thread that owns it "
                f"(owner={self._thread_id}, caller={threading.get_ident()}); a worker "
                "puts immutable values on a queue and the main thread drains them")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"MainThreadGuard(thread_id={self._thread_id})"


# --------------------------------------------------------------------------- #
# Small widget helpers
# --------------------------------------------------------------------------- #


def _alive(widget: object) -> bool:
    """Whether *widget* still exists. A destroyed widget is an answer, not a crash."""
    if widget is None:
        return False
    exists = getattr(widget, "winfo_exists", None)
    if exists is None:
        return False
    try:
        return bool(exists())
    except tk.TclError:
        return False


def _configure(widget: object, **options: object) -> bool:
    """Configure *widget* if it is still there. Returns whether anything happened."""
    if not _alive(widget):
        return False
    try:
        widget.configure(**options)  # type: ignore[attr-defined]
    except tk.TclError:
        return False
    return True


def _enable(widget: object, enabled: bool) -> bool:
    return _configure(widget, state="normal" if enabled else "disabled")


def style_name(theme: Mapping[str, object] | None, key: str) -> str:
    """The registered ``ACT.*`` style for *key*, or ``""`` for the native branch.

    Only the Windows branch of :func:`act.ui.theme.apply_theme` publishes a
    ``styles`` mapping. On macOS aqua and on the classic branch there is none, and an
    empty style name is exactly what ttk means by "draw this the way the platform
    draws it" — which is how the native Finder appearance is preserved without this
    module ever testing ``sys.platform`` for itself.
    """
    styles = (theme or {}).get("styles") or {}
    if not isinstance(styles, Mapping):
        return ""
    name = styles.get(key, "")
    return name if isinstance(name, str) else ""


def action_style(theme: Mapping[str, object] | None, action: str) -> str:
    """The outlined-role style for a stable button *action* key (v0.8.1).

    The role is decided once, in ``appearance.BUTTON_ACTION_ROLES``; a shared
    control names the action it performs, never a colour. An unknown action
    raises rather than quietly drawing a plain button. Like :func:`style_name` it
    returns ``""`` for a theme with no styles (the native branch). A theme that
    publishes styles but has no role styles (the shell's ``ACT.*`` bundle, which
    no tool panel uses) gives the plain ``button`` style, never a coloured one.
    """
    name = style_name(theme, appearance.button_style_key(action))
    return name or style_name(theme, "button")


def style_tk_widget(
    widget: object, theme: Mapping[str, object] | None, role: str, **overrides: object,
) -> Mapping[str, object]:
    """Color a classic Tk widget from either bundle shape this module accepts.

    ``ui_theme``'s bundle (``mode == "windows"``) and ``act.ui.appearance``'s compact
    bundle (``mode == "compact"``) both expose ``colors`` under the same role
    vocabulary — see each module's own ``style_tk_widget`` — but ``ui_theme``'s gates
    on ``mode == "windows"`` specifically, so it silently no-ops for a compact bundle.
    Dispatching here on the bundle's own ``mode`` means :class:`ImportedFileList` and
    :class:`SummaryDetailsView` render correctly under either theme system without
    either one importing the other.
    """
    module = appearance if (theme or {}).get("mode") == "compact" else ui_theme
    return module.style_tk_widget(widget, theme or {}, role, **overrides)


#: Select-All as Windows and Linux type it. Bound by hand because Tk binds it to Control-a on Windows only.
_CONTROL_SELECT_ALL = ("<Control-a>", "<Control-A>")
#: Select-All as macOS types it (v0.8.x P1B, MAC-037). Bound only where Tk draws natively on macOS: on Windows Tk maps
#: NumLock to the same modifier bit, so a Command binding there could fire on a plain key.
_COMMAND_SELECT_ALL = ("<Command-a>", "<Command-A>")


def select_all_sequences(widget: tk.Misc) -> tuple[str, ...]:
    """The key sequences that mean Select All for *widget*'s windowing system."""
    return _CONTROL_SELECT_ALL + (_COMMAND_SELECT_ALL if ui_theme.is_aqua(widget) else ())


def bind_list_shortcuts(
    listbox: tk.Listbox,
    *,
    on_select_all: Callable[[], object] | None = None,
    on_move_up: Callable[[], object] | None = None,
    on_move_down: Callable[[], object] | None = None,
    on_remove: Callable[[], object] | None = None,
) -> None:
    """Bind the frozen ordered-list keyboard contract (§4) to one ``Listbox``.

    * **Ctrl/Cmd+A** selects every row. *on_select_all*, if supplied, is called
      instead of the generic behaviour — :class:`ImportedFileList` uses this to keep
      its manager's own selection in sync rather than only painting the widget.
      Without one, every row in the listbox itself is selected and
      ``<<ListboxSelect>>`` fires, so a caller's own selection-change handler still
      runs.
    * **Delete** / **BackSpace** calls *on_remove*, if supplied.
    * **Alt+Up** / **Alt+Down** calls *on_move_up* / *on_move_down*, if supplied —
      block-move semantics (moving a multi-row selection as one unit while preserving
      internal order) are the callback's own contract, not this function's.

    Every binding is attached to *this one widget*, never to its toplevel, so a
    shortcut here can never reach a focused ``Entry``/``Text``/chapter-edit control
    elsewhere — the "focus-sensitive" half of §4 is this function's binding target,
    not a mode flag. Shift-click range selection and Ctrl/Cmd-click additive/toggle
    selection need no binding: Tk's own ``selectmode="extended"`` already provides
    both natively. Each handler returns ``"break"`` so it never falls through to a
    ``Listbox``'s own default binding for the same key (``BackSpace`` and the arrow
    keys otherwise move the active row without touching the selection).
    """

    def _select_all(_event: object = None) -> str:
        if on_select_all is not None:
            on_select_all()
            return "break"
        if not _alive(listbox):
            return "break"
        try:
            listbox.selection_set(0, "end")
            listbox.event_generate("<<ListboxSelect>>")
        except tk.TclError:
            pass
        return "break"

    def _bound(callback: Callable[[], object] | None) -> Callable[[object], str]:
        def _handler(_event: object = None) -> str:
            if callback is not None:
                callback()
            return "break"

        return _handler

    for sequence in select_all_sequences(listbox):
        listbox.bind(sequence, _select_all)
    if on_move_up is not None:
        listbox.bind("<Alt-Up>", _bound(on_move_up))
    if on_move_down is not None:
        listbox.bind("<Alt-Down>", _bound(on_move_down))
    if on_remove is not None:
        for sequence in ("<Delete>", "<BackSpace>"):
            listbox.bind(sequence, _bound(on_remove))


def queue_pull(source: "queue.Queue | queue.SimpleQueue") -> Callable[[], object]:
    """Wrap a queue as the ``pull`` seam :meth:`JobEventStream.pump` expects.

    Returns the next item, or ``None`` when the queue is empty. Never blocks and never
    asks how many items are waiting — ``qsize`` is unreliable under concurrency and
    the whole draining contract is written to avoid needing it.
    """
    get_nowait = source.get_nowait

    def pull() -> object:
        try:
            return get_nowait()
        except queue.Empty:
            return None

    return pull


# --------------------------------------------------------------------------- #
# The one main-thread pump
# --------------------------------------------------------------------------- #


class _Handle:
    """A cancellable token for one scheduled callback. Deliberately opaque."""

    __slots__ = ("callback", "cancelled")

    def __init__(self, callback: Callable[[], object]) -> None:
        self.callback = callback
        self.cancelled = False

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"_Handle(cancelled={self.cancelled})"


class MainThreadPump:
    """The single ``after`` chain every adapter drains on.

    Two kinds of work ride it:

    * **drains** — registered once with :meth:`add_drain` and run on every tick, in
      registration order. The job adapter's queue drain is one of these.
    * **scheduled callbacks** — one-shot, registered through :meth:`schedule`, which
      has the exact shape of ``root.after``. :class:`ImportPoller` re-registers itself
      through this seam on every tick, so the approved Phase 4 lifecycle runs unchanged
      while still costing no second ``after`` handle.

    Guarantees, all of them checked by ``files/tests/test_job_ui.py``:

    * at most one Tk callback is outstanding at any moment;
    * insertion order is preserved and draining is deterministic;
    * an empty tick is legal and does nothing;
    * :meth:`stop` and :meth:`close` are idempotent, cancel the outstanding callback,
      and leave nothing scheduled;
    * a tick that arrives after :meth:`close` returns immediately;
    * a destroyed widget stops the chain instead of raising through it.
    """

    __slots__ = (
        "_widget", "_guard", "_interval_ms", "_drains", "_due", "_handle",
        "_running", "_closed", "_ticks",
    )

    def __init__(
        self,
        widget: object,
        *,
        interval_ms: int = DEFAULT_PUMP_INTERVAL_MS,
        thread_id: int | None = None,
    ) -> None:
        if not callable(getattr(widget, "after", None)):
            raise JobUiError("a pump needs a Tk widget or root with .after()")
        interval = int(interval_ms)
        if interval < 1:
            raise JobUiError(f"interval_ms must be at least 1, got {interval_ms!r}")
        self._widget = widget
        self._guard = MainThreadGuard(thread_id)
        self._interval_ms = interval
        self._drains: list[Callable[[], object]] = []
        self._due: list[_Handle] = []
        self._handle: object | None = None
        self._running = False
        self._closed = False
        self._ticks = 0

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def interval_ms(self) -> int:
        return self._interval_ms

    @property
    def running(self) -> bool:
        return self._running

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def pending(self) -> object | None:
        """The outstanding ``after`` id, or ``None``. There is never more than one."""
        return self._handle

    @property
    def scheduled_count(self) -> int:
        """How many one-shot callbacks are waiting for the next tick."""
        return sum(1 for handle in self._due if not handle.cancelled)

    @property
    def drain_count(self) -> int:
        return len(self._drains)

    @property
    def ticks(self) -> int:
        return self._ticks

    # -- registration ------------------------------------------------------ #

    def add_drain(self, drain: Callable[[], object]) -> None:
        """Run *drain* on every tick, after any earlier-registered drain."""
        self._guard.require("add_drain")
        if not callable(drain):
            raise JobUiError("a drain must be callable")
        if self._closed:
            return
        if drain not in self._drains:
            self._drains.append(drain)

    def remove_drain(self, drain: Callable[[], object]) -> None:
        self._guard.require("remove_drain")
        if drain in self._drains:
            self._drains.remove(drain)

    def schedule(self, delay_ms: int, callback: Callable[[], object]) -> object:
        """The ``root.after`` seam. Runs *callback* on the next tick of this chain.

        The pump's own cadence is the delay: a caller asking for "about 120 ms" is
        answered by the chain that already wakes up on that interval, which is what
        keeps the single-outstanding-callback promise true. The returned handle is
        accepted by :meth:`cancel`.
        """
        self._guard.require("schedule")
        if not callable(callback):
            raise JobUiError("a scheduled callback must be callable")
        handle = _Handle(callback)
        if self._closed:
            handle.cancelled = True
            return handle
        self._due.append(handle)
        if self._running:
            self._reschedule()
        return handle

    def cancel(self, handle: object) -> None:
        """The ``root.after_cancel`` seam. Idempotent, and safe for a stale handle."""
        if isinstance(handle, _Handle):
            handle.cancelled = True

    # -- running ----------------------------------------------------------- #

    def start(self) -> bool:
        """Begin ticking. ``False`` when already running or already closed."""
        self._guard.require("start")
        if self._closed or self._running:
            return False
        self._running = True
        self._reschedule()
        return True

    def tick(self) -> int:
        """Run every drain, then every one-shot callback. Returns how many ran.

        Exposed publicly because a deterministic test needs to advance the adapter
        without a real event loop, and because a manual harness occasionally wants to
        flush before it asks a question.
        """
        self._guard.require("tick")
        if self._closed:
            return 0
        self._ticks += 1
        ran = 0
        for drain in tuple(self._drains):
            if self._closed:
                break
            drain()
            ran += 1
        due, self._due = self._due, []
        for handle in due:
            if self._closed:
                break
            if handle.cancelled:
                continue
            handle.callback()
            ran += 1
        if self._running and not self._closed:
            self._reschedule()
        return ran

    def stop(self) -> None:
        """Stop ticking and cancel the outstanding callback. Idempotent."""
        self._guard.require("stop")
        self._running = False
        self._cancel_pending()

    def close(self) -> None:
        """Stop, forget every drain and callback, and refuse all further work.

        Idempotent. Afterwards :attr:`pending` is ``None``, no drain remains
        registered, and a late Tk callback that was already in flight returns without
        touching anything.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._running = False
        self._cancel_pending()
        self._closed = True
        self._drains.clear()
        for handle in self._due:
            handle.cancelled = True
        self._due.clear()

    # -- internals --------------------------------------------------------- #

    def _reschedule(self) -> None:
        if self._handle is not None or self._closed or not self._running:
            return
        if not _alive(self._widget):
            self._running = False
            return
        try:
            self._handle = self._widget.after(  # type: ignore[attr-defined]
                self._interval_ms, self._on_after)
        except tk.TclError:
            # The root went away between the liveness check and the call. Stopping is
            # the honest response; resurrecting the chain is not.
            self._running = False
            self._handle = None

    def _on_after(self) -> None:
        self._handle = None
        if self._closed or not self._running:
            return
        self.tick()

    def _cancel_pending(self) -> None:
        handle, self._handle = self._handle, None
        if handle is None:
            return
        if _alive(self._widget):
            cancel = getattr(self._widget, "after_cancel", None)
            if cancel is None:
                return
            try:
                cancel(handle)
            except tk.TclError:
                pass
            return
        # The widget is gone; the timer is not. An ``after`` id belongs to the
        # interpreter, and destroying the widget only deleted the command it
        # would call -- so left alone it fires into a deleted command and Tk
        # reports a background error. Cancel it where it lives.
        interpreter = getattr(self._widget, "tk", None)
        call = getattr(interpreter, "call", None)
        if call is None:
            return
        try:
            call("after", "cancel", handle)
        except tk.TclError:
            pass

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"MainThreadPump(running={self._running}, closed={self._closed}, "
                f"pending={self._handle is not None}, drains={len(self._drains)})")


# --------------------------------------------------------------------------- #
# Input and processing-option locking
# --------------------------------------------------------------------------- #


class LockGroup:
    """Applies the approved UI-neutral lock contract to real widgets.

    A caller registers widgets under a :class:`~act.core.jobs.ControlKind` and
    calls :meth:`apply` with the job's state. Which kinds lock in which states is not
    decided here — :data:`~act.core.jobs.LOCK_MATRIX` decided it in Phase 6, and
    this only turns the answer into ``state="disabled"``.

    A registered target may be a widget, or any object exposing ``set_locked(bool)``
    (which is how the composite components below register as a single unit).
    """

    __slots__ = ("_guard", "_targets", "_closed", "_last")

    def __init__(self, *, thread_id: int | None = None) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._targets: dict[ControlKind, list[object]] = {}
        self._closed = False
        self._last: Mapping[ControlKind, bool] = {}

    @property
    def last_applied(self) -> Mapping[ControlKind, bool]:
        return dict(self._last)

    @property
    def closed(self) -> bool:
        return self._closed

    def register(self, kind: ControlKind, *targets: object) -> None:
        self._guard.require("register")
        if not isinstance(kind, ControlKind):
            raise JobUiError(f"kind must be a ControlKind, got {type(kind).__name__}")
        if self._closed:
            return
        bucket = self._targets.setdefault(kind, [])
        for target in targets:
            if target is not None and target not in bucket:
                bucket.append(target)

    def registered(self, kind: ControlKind) -> tuple[object, ...]:
        return tuple(self._targets.get(kind, ()))

    def apply(self, state: JobState) -> Mapping[ControlKind, bool]:
        """Lock or unlock every registered target. Returns kind -> locked."""
        self._guard.require("apply")
        if not isinstance(state, JobState):
            raise JobUiError(f"state must be a JobState, got {type(state).__name__}")
        applied: dict[ControlKind, bool] = {}
        for kind in ControlKind:
            locked = is_locked(kind, state)
            applied[kind] = locked
            if self._closed:
                continue
            for target in self._targets.get(kind, ()):
                setter = getattr(target, "set_locked", None)
                if callable(setter):
                    setter(locked)
                else:
                    _enable(target, not locked)
        self._last = applied
        return applied

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._targets.clear()


# --------------------------------------------------------------------------- #
# The imported-file list
# --------------------------------------------------------------------------- #


class ImportedFileList:
    """An extended-selection list over an :class:`ImportedFileManager`.

    The manager owns the order, the occurrences and the selection; this owns pixels.
    Every action delegates — :meth:`move_up` is ``manager.move_selected_up()`` and
    nothing else — and every rebuild restores the selection **by occurrence ID**, so a
    row that moved is still the row that is selected and two deliberate duplicates of
    the same path stay two independently selectable rows.
    """

    __slots__ = (
        "_guard", "_manager", "_theme", "_closed", "_locked", "_order",
        "_on_add_files", "_on_add_folder", "_on_selection_change",
        "frame", "listbox", "scrollbar", "count_label", "buttons",
    )

    #: Action key -> button text, in the order §6.15 lists them.
    ACTIONS = (
        ("add_files", "Add Files…"),
        ("add_folder", "Add Folder…"),
        ("move_up", "Move Up"),
        ("move_down", "Move Down"),
        ("remove", "Remove"),
        # Decision 14A corrects the *visible wording* only. The action key stays
        # "clear", as do ImportedFileList.clear(), ImportedFileManager.clear() and
        # button_states()["clear"] — every existing caller and test reaches this
        # control by that key, so a label fix must not become an API rename.
        ("clear", "Clear All"),
    )

    def __init__(
        self,
        parent: object,
        manager: ImportedFileManager,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        height: int = 10,
        on_add_files: Callable[[], object] | None = None,
        on_add_folder: Callable[[], object] | None = None,
        on_selection_change: Callable[[tuple[str, ...]], object] | None = None,
    ) -> None:
        if not isinstance(manager, ImportedFileManager):
            raise JobUiError(
                f"manager must be an ImportedFileManager, got {type(manager).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._manager = manager
        self._theme = theme
        self._closed = False
        self._locked = False
        self._order: tuple[str, ...] = ()
        self._on_add_files = on_add_files
        self._on_add_folder = on_add_folder
        self._on_selection_change = on_selection_change

        self.frame = ttk.Frame(parent, style=style_name(theme, "card"))
        self.count_label = ttk.Label(
            self.frame, text=_count_text(0, 0), style=style_name(theme, "secondary_label"))
        self.count_label.grid(row=0, column=0, columnspan=2, sticky="w")

        self.listbox = tk.Listbox(
            self.frame, selectmode="extended", exportselection=False,
            height=max(1, int(height)), activestyle="none")
        style_tk_widget(self.listbox, theme, "list")
        self.listbox.grid(row=1, column=0, sticky="nsew")

        self.scrollbar = ttk.Scrollbar(
            self.frame, orient="vertical", command=self.listbox.yview,
            style=style_name(theme, "vscrollbar"))
        self.scrollbar.grid(row=1, column=1, sticky="ns")
        self.listbox.configure(yscrollcommand=self.scrollbar.set)

        actions = ttk.Frame(self.frame, style=style_name(theme, "card"))
        actions.grid(row=2, column=0, columnspan=2, sticky="w")
        handlers = {
            "add_files": self.add_files,
            "add_folder": self.add_folder,
            "move_up": self.move_up,
            "move_down": self.move_down,
            "remove": self.remove_selected,
            "clear": self.clear,
        }
        self.buttons: dict[str, ttk.Button] = {}
        for column, (key, label) in enumerate(self.ACTIONS):
            button = ttk.Button(
                actions, text=label, command=handlers[key],
                style=action_style(theme, key))
            button.grid(row=0, column=column, padx=(0 if column == 0 else 6, 0))
            self.buttons[key] = button

        self.frame.rowconfigure(1, weight=1)
        self.frame.columnconfigure(0, weight=1)
        self.listbox.bind(
            "<<ListboxSelect>>", lambda _event: self.sync_selection(), add="+")
        bind_list_shortcuts(
            self.listbox, on_select_all=self.select_all, on_move_up=self.move_up,
            on_move_down=self.move_down, on_remove=self.remove_selected)
        self.refresh()

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def manager(self) -> ImportedFileManager:
        return self._manager

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def locked(self) -> bool:
        return self._locked

    @property
    def order(self) -> tuple[str, ...]:
        """The occurrence IDs currently on screen, top to bottom."""
        return self._order

    @property
    def count(self) -> int:
        return self._manager.count

    @property
    def selected_count(self) -> int:
        return len(self.selection)

    @property
    def selection(self) -> tuple[str, ...]:
        """The selected occurrence IDs, in list order — never indices, never paths."""
        if self._closed or not _alive(self.listbox):
            return ()
        try:
            indices = self.listbox.curselection()
        except tk.TclError:
            return ()
        return tuple(
            self._order[index] for index in indices if 0 <= index < len(self._order))

    def rows(self) -> tuple[str, ...]:
        """The row text currently on screen. Reads the widget, so: main thread."""
        self._guard.require("rows")
        if self._closed or not _alive(self.listbox):
            return ()
        try:
            return tuple(self.listbox.get(0, "end"))
        except tk.TclError:
            return ()

    def button_states(self) -> Mapping[str, bool]:
        """Action key -> enabled. Derived, so the buttons cannot drift from the list."""
        self._guard.require("button_states")
        count = self._manager.count
        # v0.8.2 Checkpoint 6: one set, not one per row -- rebuilt per row it made Select All quadratic (0.75 s at
        # 5,000 imported files).
        selected = set(self.selection)
        indices = tuple(
            index for index, occurrence in enumerate(self._order)
            if occurrence in selected)
        usable = not self._locked and not self._closed
        return {
            "add_files": usable and self._on_add_files is not None,
            "add_folder": usable and self._on_add_folder is not None,
            "move_up": usable and bool(indices) and min(indices) > 0,
            "move_down": usable and bool(indices) and max(indices) < count - 1,
            "remove": usable and bool(indices),
            "clear": usable and count > 0,
        }

    # -- rendering --------------------------------------------------------- #

    def refresh(self, selection: Iterable[str] | None = None) -> tuple[str, ...]:
        """Rebuild every row from the manager and restore the selection by ID."""
        self._guard.require("refresh")
        if self._closed or not _alive(self.listbox):
            return ()
        snapshot = self._manager.snapshot()
        wanted = tuple(self._manager.selection if selection is None else selection)
        self._order = snapshot.occurrence_ids
        try:
            self.listbox.delete(0, "end")
            rows = [_row_text(position, imported) for position, imported in enumerate(snapshot.files, start=1)]
            if rows:
                self.listbox.insert("end", *rows)  # one Tk call for the whole list (v0.8.2 Checkpoint 6)
        except tk.TclError:
            return ()
        restored = self._apply_selection(wanted)
        self._render_count()
        self.apply_button_states()
        return restored

    def select(self, occurrence_ids: Iterable[str]) -> tuple[str, ...]:
        """Select exactly these occurrences, in both the manager and the widget."""
        self._guard.require("select")
        if self._closed:
            return ()
        restored = self._apply_selection(tuple(occurrence_ids))
        self._render_count()
        self.apply_button_states()
        return restored

    def clear_selection(self) -> None:
        self._guard.require("clear_selection")
        self.select(())

    def select_all(self) -> tuple[str, ...]:
        """Select every row. The keyboard contract's Ctrl/Cmd+A, and reusable directly."""
        self._guard.require("select_all")
        selected = self.select(self._order)
        self._notify(selected)
        return selected

    def sync_selection(self) -> tuple[str, ...]:
        """Adopt whatever the widget is showing as selected.

        This is what the ``<<ListboxSelect>>`` binding calls, and it is public because
        that is the one path a click or an arrow key travels: Tk changes the widget,
        and the manager has to follow. Keeping it named means the behaviour can be
        driven in a test without simulating a mouse.
        """
        self._guard.require("sync_selection")
        if self._closed:
            return ()
        selected = self.selection
        self._manager.select(selected)
        self._render_count()
        self.apply_button_states()
        self._notify(selected)
        return selected

    def apply_button_states(self) -> Mapping[str, bool]:
        self._guard.require("apply_button_states")
        states = self.button_states()
        for key, enabled in states.items():
            _enable(self.buttons.get(key), enabled)
        return states

    def set_locked(self, locked: bool) -> None:
        """Lock the whole component as one unit, the way §6.11 locks inputs."""
        self._guard.require("set_locked")
        self._locked = bool(locked)
        if self._closed:
            return
        wanted = "disabled" if self._locked else "normal"
        try:
            showing = str(self.listbox.cget("state"))
        except tk.TclError:
            showing = None
        if showing != wanted:
            # v0.8.2 Checkpoint 4: only a real change reaches Tk. Reconfiguring a Listbox re-measures every row (about
            # 40 ms at 5,000 imported files), and the lock matrix re-applies an unchanged lock on every render.
            _configure(self.listbox, state=wanted)
        self.apply_button_states()

    def focus(self) -> None:
        self._guard.require("focus")
        if self._closed or not _alive(self.listbox):
            return
        try:
            self.listbox.focus_set()
        except tk.TclError:
            pass

    def apply_appearance(self, theme: Mapping[str, object] | None) -> None:
        """Re-color the raw ``Listbox`` in place after an appearance change.

        The buttons and the count label are ``ttk``, so a style-name mutation already
        repaints them; the ``Listbox`` is classic Tk and needs this one explicit call.
        """
        self._guard.require("apply_appearance")
        self._theme = theme
        if self._closed:
            return
        style_tk_widget(self.listbox, theme, "list")

    # -- actions ----------------------------------------------------------- #

    def add_files(self) -> None:
        self._guard.require("add_files")
        if self._closed or self._locked or self._on_add_files is None:
            return
        self._on_add_files()

    def add_folder(self) -> None:
        self._guard.require("add_folder")
        if self._closed or self._locked or self._on_add_folder is None:
            return
        self._on_add_folder()

    def move_up(self) -> tuple[str, ...]:
        return self._mutate("move_up", self._manager.move_selected_up)

    def move_down(self) -> tuple[str, ...]:
        return self._mutate("move_down", self._manager.move_selected_down)

    def remove_selected(self) -> tuple[str, ...]:
        return self._mutate("remove_selected", self._manager.remove_selected)

    def clear(self) -> tuple[str, ...]:
        return self._mutate("clear", self._manager.clear)

    def close(self) -> None:
        """Stop responding. Idempotent, and safe after the widgets are destroyed."""
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        if _alive(self.listbox):
            try:
                self.listbox.unbind("<<ListboxSelect>>")
            except tk.TclError:
                pass
        self._on_add_files = None
        self._on_add_folder = None
        self._on_selection_change = None

    # -- internals --------------------------------------------------------- #

    def _mutate(self, action: str, operation: Callable[[], object]) -> tuple[str, ...]:
        self._guard.require(action)
        if self._closed or self._locked:
            return self.selection
        result = operation()
        restored = self.refresh(getattr(result, "selection", None))
        self._notify(restored)
        return restored

    def _apply_selection(self, wanted: Sequence[str]) -> tuple[str, ...]:
        present = set(self._order)
        keep = tuple(occurrence for occurrence in wanted if occurrence in present)
        self._manager.select(keep)
        if not _alive(self.listbox):
            return keep
        chosen = set(keep)
        try:
            self.listbox.selection_clear(0, "end")
            # v0.8.2 Checkpoint 6: one set (not one per row), and one Tk call per run of adjacent selected rows.
            first = None
            for index, occurrence in enumerate(self._order):
                if occurrence in chosen:
                    if first is None:
                        first = index
                elif first is not None:
                    self.listbox.selection_set(first, index - 1)
                    first = None
            if first is not None:
                self.listbox.selection_set(first, len(self._order) - 1)
        except tk.TclError:
            return keep
        return keep

    def _notify(self, selected: tuple[str, ...]) -> None:
        if self._on_selection_change is not None:
            self._on_selection_change(selected)

    def _render_count(self) -> None:
        _configure(self.count_label,
                   text=_count_text(self._manager.count, len(self.selection)))

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"ImportedFileList(count={self._manager.count}, "
                f"selected={self.selected_count}, locked={self._locked})")


def _row_text(position: int, imported: object) -> str:
    """One row. The relative path when there is one, so mirrored roots read clearly."""
    relative = getattr(imported, "relative_path", None)
    label = str(relative) if relative is not None else getattr(imported, "path").name
    return f"{position}. {label}"


def _count_text(count: int, selected: int) -> str:
    noun = "file" if count == 1 else "files"
    if selected:
        return f"{count:,} {noun} imported — {selected:,} selected"
    return f"{count:,} {noun} imported"


# --------------------------------------------------------------------------- #
# Import options
# --------------------------------------------------------------------------- #


class ImportOptionsBar:
    """Supported-type checkboxes plus the three frozen per-import options.

    The catalog is supplied by the adopting tool, never invented here: §6.2 is explicit
    that the shared layer contains no universal media list. Every supplied type starts
    selected, any combination is representable including none, and
    :meth:`options` captures the Tk variables into a frozen
    :class:`~act.core.importing.importing.ImportOptions` **on the main thread** so a worker only
    ever sees immutable values.
    """

    __slots__ = (
        "_guard", "_catalog", "_theme", "_closed", "_locked", "_on_change",
        "frame", "type_vars", "type_buttons", "var_hidden", "var_duplicates",
        "check_hidden", "check_duplicates", "var_subfolders", "check_subfolders",
    )

    def __init__(
        self,
        parent: object,
        catalog: SupportedTypeCatalog,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        include_hidden_folders: bool = False,
        allow_duplicate_files: bool = False,
        include_subfolders: bool = True,
        on_change: Callable[[ImportOptions], object] | None = None,
    ) -> None:
        if not isinstance(catalog, SupportedTypeCatalog):
            raise JobUiError(
                f"catalog must be a SupportedTypeCatalog, got {type(catalog).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._catalog = catalog
        self._theme = theme
        self._closed = False
        self._locked = False
        self._on_change = on_change

        self.frame = ttk.Frame(parent, style=style_name(theme, "card"))
        selected = set(catalog.default_selection())
        self.type_vars: dict[str, tk.BooleanVar] = {}
        self.type_buttons: dict[str, ttk.Checkbutton] = {}
        for column, supported in enumerate(catalog.types):
            variable = tk.BooleanVar(master=self.frame,
                                     value=supported.type_id in selected)
            button = ttk.Checkbutton(
                self.frame, text=supported.label, variable=variable,
                command=self._changed, style=style_name(theme, "checkbutton"))
            button.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 10, 0))
            self.type_vars[supported.type_id] = variable
            self.type_buttons[supported.type_id] = button

        self.var_hidden = tk.BooleanVar(master=self.frame, value=bool(include_hidden_folders))
        self.check_hidden = ttk.Checkbutton(
            self.frame, text="Include hidden folders", variable=self.var_hidden,
            command=self._changed, style=style_name(theme, "checkbutton"))
        self.check_hidden.grid(row=1, column=0, columnspan=max(1, len(catalog.types)),
                               sticky="w", pady=(6, 0))

        self.var_duplicates = tk.BooleanVar(master=self.frame,
                                            value=bool(allow_duplicate_files))
        self.check_duplicates = ttk.Checkbutton(
            self.frame, text="Allow duplicate files", variable=self.var_duplicates,
            command=self._changed, style=style_name(theme, "checkbutton"))
        self.check_duplicates.grid(row=2, column=0, columnspan=max(1, len(catalog.types)),
                                   sticky="w")

        # Appended below the existing options rather than inserted among them, so
        # no existing widget's grid position moves. Adopting panels arrange their
        # own layout; this bar only guarantees the control exists and freezes.
        self.var_subfolders = tk.BooleanVar(master=self.frame,
                                            value=bool(include_subfolders))
        self.check_subfolders = ttk.Checkbutton(
            self.frame, text="Include subfolders", variable=self.var_subfolders,
            command=self._changed, style=style_name(theme, "checkbutton"))
        self.check_subfolders.grid(row=3, column=0, columnspan=max(1, len(catalog.types)),
                                   sticky="w")

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def catalog(self) -> SupportedTypeCatalog:
        return self._catalog

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def locked(self) -> bool:
        return self._locked

    def selected_type_ids(self) -> frozenset[str]:
        self._guard.require("selected_type_ids")
        return frozenset(
            type_id for type_id, variable in self.type_vars.items()
            if _read_bool(variable))

    def options(self) -> ImportOptions:
        """Freeze the current widget values. Main thread only, by construction."""
        self._guard.require("options")
        return ImportOptions(
            selected_type_ids=self.selected_type_ids(),
            include_hidden_folders=_read_bool(self.var_hidden),
            allow_duplicate_files=_read_bool(self.var_duplicates),
            include_subfolders=_read_bool(self.var_subfolders),
        )

    # -- writing ----------------------------------------------------------- #

    def set_types(self, type_ids: Iterable[str]) -> frozenset[str]:
        self._guard.require("set_types")
        wanted = set(type_ids)
        for type_id, variable in self.type_vars.items():
            _write_bool(variable, type_id in wanted)
        return self.selected_type_ids()

    def set_include_hidden(self, value: bool) -> None:
        self._guard.require("set_include_hidden")
        _write_bool(self.var_hidden, bool(value))

    def set_allow_duplicates(self, value: bool) -> None:
        self._guard.require("set_allow_duplicates")
        _write_bool(self.var_duplicates, bool(value))

    def set_include_subfolders(self, value: bool) -> None:
        self._guard.require("set_include_subfolders")
        _write_bool(self.var_subfolders, bool(value))

    def set_locked(self, locked: bool) -> None:
        self._guard.require("set_locked")
        self._locked = bool(locked)
        if self._closed:
            return
        for button in (*self.type_buttons.values(), self.check_hidden,
                       self.check_duplicates, self.check_subfolders):
            _enable(button, not self._locked)

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._on_change = None

    # -- internals --------------------------------------------------------- #

    def _changed(self) -> None:
        if self._closed or self._on_change is None:
            return
        self._on_change(self.options())

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ImportOptionsBar(types={len(self.type_vars)}, locked={self._locked})"


def _read_bool(variable: tk.BooleanVar) -> bool:
    try:
        return bool(variable.get())
    except tk.TclError:
        return False


def _write_bool(variable: tk.BooleanVar, value: bool) -> None:
    try:
        variable.set(bool(value))
    except tk.TclError:
        pass


# --------------------------------------------------------------------------- #
# Import status and Cancel Import
# --------------------------------------------------------------------------- #


class ImportStatusBar:
    """Live import status, the discovered count, and a *separate* Cancel Import.

    §6.7 is emphatic that this button controls the scan and only the scan. There is
    nothing here that could reach a processing job: the callback is supplied by the
    import adapter, which wires it to
    :meth:`~act.core.importing.import_coordination.ImportCoordinator.request_cancel` and to
    nothing else.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_on_cancel", "_count",
                 "frame", "var_status", "label", "button_cancel")

    IDLE_TEXT = "No import running."
    CANCELLING_TEXT = "Cancelling the import…"

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        on_cancel: Callable[[], object] | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._on_cancel = on_cancel
        self._count = 0

        self.frame = ttk.Frame(parent, style=style_name(theme, "card"))
        self.var_status = tk.StringVar(master=self.frame, value=self.IDLE_TEXT)
        self.label = ttk.Label(self.frame, textvariable=self.var_status,
                               style=style_name(theme, "secondary_label"))
        self.label.grid(row=0, column=0, sticky="w")
        self.button_cancel = ttk.Button(
            self.frame, text="Cancel Import", command=self.cancel,
            style=action_style(theme, "cancel_import"))
        self.button_cancel.grid(row=0, column=1, padx=(10, 0))
        self.frame.columnconfigure(0, weight=1)
        _enable(self.button_cancel, False)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def discovered_count(self) -> int:
        return self._count

    @property
    def text(self) -> str:
        try:
            return str(self.var_status.get())
        except tk.TclError:
            return ""

    @property
    def cancel_enabled(self) -> bool:
        if not _alive(self.button_cancel):
            return False
        try:
            return "disabled" not in self.button_cancel.state()
        except tk.TclError:
            return False

    def set_message(self, message: str) -> None:
        self._guard.require("set_message")
        if self._closed:
            return
        try:
            self.var_status.set(str(message))
        except tk.TclError:
            pass

    def set_idle(self, message: str = "") -> None:
        self._guard.require("set_idle")
        self._count = 0
        self.set_message(message or self.IDLE_TEXT)
        self.set_cancel_enabled(False)

    def set_scanning(self, discovered: int) -> None:
        """The live count: compatible candidates found so far, never an estimate."""
        self._guard.require("set_scanning")
        self._count = max(0, int(discovered))
        noun = "file" if self._count == 1 else "files"
        self.set_message(f"Scanning… {self._count:,} {noun} found")
        self.set_cancel_enabled(True)

    def set_cancelling(self) -> None:
        self._guard.require("set_cancelling")
        self.set_message(self.CANCELLING_TEXT)
        self.set_cancel_enabled(False)

    def set_cancel_enabled(self, enabled: bool) -> None:
        self._guard.require("set_cancel_enabled")
        _enable(self.button_cancel, bool(enabled) and not self._closed)

    def set_locked(self, locked: bool) -> None:
        # The import status is a report, not an input: a running *job* does not disable
        # it, and Cancel Import stays governed by whether an import is actually running.
        self._guard.require("set_locked")

    def cancel(self) -> None:
        self._guard.require("cancel")
        if self._closed or self._on_cancel is None:
            return
        self._on_cancel()

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._on_cancel = None
        _enable(self.button_cancel, False)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ImportStatusBar(count={self._count}, closed={self._closed})"


# --------------------------------------------------------------------------- #
# The imported-file adapter
# --------------------------------------------------------------------------- #


class ImportAdapter:
    """One compositional adapter for the whole imported-file side of §6.15.

    It owns three components (list, options, status), composes one
    :class:`~act.core.importing.import_coordination.ImportCoordinator` and one
    :class:`~act.core.importing.import_coordination.ImportPoller`, and rides the caller's
    :class:`MainThreadPump`. Everything the user can decide arrives as a main-thread
    callback:

    * ``choose_files`` / ``choose_folder`` open the dialogs, and are called on the main
      thread before any worker exists;
    * ``confirm_broad_root`` is handed straight to the coordinator, which calls it
      *before* creating a thread and refuses the scan if it says no;
    * ``confirm_large_result`` answers Plan 2's captured threshold after the scan has
      completed and before anything is committed.

    A missing confirmer fails closed. An import that would need a decision nobody wired
    up is declined and says so, rather than being taken silently.
    """

    __slots__ = (
        "_guard", "_pump", "_catalog", "_effective_config", "_clock", "_ids",
        "_manager", "_coordinator", "_poller", "_choose_files", "_choose_folder",
        "_confirm_large", "_on_outcome", "_closed", "_reason",
        "frame", "list", "options", "status",
    )

    def __init__(
        self,
        parent: object,
        *,
        catalog: SupportedTypeCatalog,
        effective_config: object,
        pump: MainThreadPump,
        manager: ImportedFileManager | None = None,
        coordinator: ImportCoordinator | None = None,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        clock: Callable[[], float] | None = None,
        id_factory: IdFactory | None = None,
        choose_files: Callable[[], Iterable[object]] | None = None,
        choose_folder: Callable[[], Iterable[object]] | None = None,
        confirm_broad_root: Callable[[tuple[Path, ...]], bool] | None = None,
        confirm_large_result: Callable[[ImportOutcome], bool] | None = None,
        on_outcome: Callable[[ImportOutcome], object] | None = None,
        home: object = _UNSET,
        list_height: int = 10,
    ) -> None:
        if not isinstance(pump, MainThreadPump):
            raise JobUiError(f"pump must be a MainThreadPump, got {type(pump).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._pump = pump
        self._catalog = catalog
        self._effective_config = effective_config
        self._clock = (lambda: 0.0) if clock is None else clock
        self._ids = IdFactory() if id_factory is None else id_factory
        self._choose_files = choose_files
        self._choose_folder = choose_folder
        self._confirm_large = confirm_large_result
        self._on_outcome = on_outcome
        self._closed = False
        # Why the *adapter* refused, when that is more informative than the coordinator's
        # own "nothing was added" — a decline nobody chose should say so.
        self._reason = ""

        if coordinator is None:
            self._manager = ImportedFileManager() if manager is None else manager
            extra = {} if home is _UNSET else {"home": home}
            self._coordinator = ImportCoordinator(
                self._manager,
                clock=self._clock,
                confirm_broad_root=confirm_broad_root,
                **extra,
            )
        else:
            if manager is None:
                raise JobUiError(
                    "a supplied coordinator must arrive with the manager it commits to; "
                    "the adapter renders that list and never reaches inside for it")
            self._manager = manager
            self._coordinator = coordinator

        self.frame = ttk.Frame(parent, style=style_name(theme, "surface"))
        self.list = ImportedFileList(
            self.frame, self._manager, theme=theme, thread_id=thread_id,
            height=list_height, on_add_files=self.add_files,
            on_add_folder=self.add_folder)
        self.options = ImportOptionsBar(
            self.frame, catalog, theme=theme, thread_id=thread_id)
        self.status = ImportStatusBar(
            self.frame, theme=theme, thread_id=thread_id, on_cancel=self.cancel_import)

        self.list.frame.grid(row=0, column=0, sticky="nsew")
        self.options.frame.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.status.frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.frame.rowconfigure(0, weight=1)
        self.frame.columnconfigure(0, weight=1)

        self._poller = ImportPoller(
            self._coordinator, pump.schedule, cancel=pump.cancel,
            interval_ms=pump.interval_ms, on_outcome=self._handle_outcome)

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def coordinator(self) -> ImportCoordinator:
        return self._coordinator

    @property
    def poller(self) -> ImportPoller:
        return self._poller

    @property
    def manager(self) -> ImportedFileManager:
        return self._manager

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def count(self) -> int:
        return self.manager.count

    @property
    def selected_count(self) -> int:
        return self.list.selected_count

    @property
    def is_importing(self) -> bool:
        return self._coordinator.is_active

    # -- actions ----------------------------------------------------------- #

    def add_files(self) -> ImportOutcome | None:
        """Add individually chosen files, in the order the dialog returned them."""
        self._guard.require("add_files")
        if self._closed or self._choose_files is None or self._refuse_while_active():
            return None
        paths = tuple(self._choose_files() or ())
        if not paths:
            return None
        root = ImportRoot(root_id=self._ids.next_id("root"), path=None, order=0,
                          kind=RootKind.DIRECT_FILES)
        outcome = self._coordinator.import_files(self._request((root,)), paths)
        return self._handle_outcome(outcome)

    def add_folder(self) -> ImportOutcome | None:
        """Start a background scan of one or more chosen roots, in chosen order."""
        self._guard.require("add_folder")
        if self._closed or self._choose_folder is None or self._refuse_while_active():
            return None
        chosen = tuple(self._choose_folder() or ())
        if not chosen:
            return None
        roots = tuple(
            ImportRoot(root_id=self._ids.next_id("root"), path=Path(entry),
                       order=order, kind=RootKind.FOLDER)
            for order, entry in enumerate(chosen))
        report = self._coordinator.start(self._request(roots))
        if report.outcome is StartOutcome.STARTED:
            self.status.set_scanning(0)
            self._poller.start()
            return None
        self.status.set_idle(report.display_message)
        return None

    def cancel_import(self) -> bool:
        """`Cancel Import`. Touches this scan and nothing else, ever."""
        self._guard.require("cancel_import")
        if self._closed:
            return False
        cancelled = self._coordinator.request_cancel()
        if cancelled:
            self.status.set_cancelling()
        return cancelled

    def refresh(self) -> tuple[str, ...]:
        self._guard.require("refresh")
        return self.list.refresh()

    def set_locked(self, locked: bool) -> None:
        """Lock the imported inputs and the import options as one unit."""
        self._guard.require("set_locked")
        self.list.set_locked(locked)
        self.options.set_locked(locked)

    def close(self) -> None:
        """Cancel any scan, stop polling, and make every later event inert.

        Idempotent. The coordinator's own close cancels the worker, joins it within its
        bounded timeout and empties its queue, so nothing published during teardown can
        be mistaken for live work — and nothing here claims an indivisible ``scandir``
        was interrupted, because it was not.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        self._poller.close()
        self.list.close()
        self.options.close()
        self.status.close()
        self._choose_files = None
        self._choose_folder = None
        self._confirm_large = None
        self._on_outcome = None

    # -- internals --------------------------------------------------------- #

    def _refuse_while_active(self) -> bool:
        """Refuse an overlapping Add Files / Add Folder *before* any chooser opens.

        The coordinator would refuse it as busy anyway, but only after the tool's chooser
        had overwritten the one remembered-folder candidate the running import is waiting
        to settle (v0.8.1 review M1). Asking first means a cancelled or rejected second
        dialog can neither discard the accepted import's history nor become the next
        initial folder. Touches the status line only; the running import is left alone.
        """
        if not self._coordinator.is_active:
            return False
        self.status.set_message("An import is already running.")
        return True

    def _request(self, roots: tuple[ImportRoot, ...]) -> ScanRequest:
        """Freeze the widgets into an immutable request, on this thread."""
        return ScanRequest(
            request_id=self._ids.next_id("req"),
            roots=roots,
            catalog=self._catalog,
            options=self.options.options(),
            effective_config=self._effective_config,
            created_at=self._clock(),
        )

    def _handle_outcome(self, outcome: ImportOutcome) -> ImportOutcome:
        """Render one coordinator outcome, and resolve any decision it asked for."""
        if self._closed:
            return outcome
        for _ in range(_MAX_OUTCOME_FOLLOW_UPS):
            status = outcome.status
            if status is OutcomeStatus.RUNNING:
                self.status.set_scanning(outcome.discovered_count)
                break
            if status is OutcomeStatus.AWAITING_CONFIRMATION:
                follow_up = self._resolve_confirmation(outcome)
                if follow_up is None:
                    break
                outcome = follow_up
                continue
            if status in TERMINAL_STATUSES or status is OutcomeStatus.CLOSED:
                self._poller.stop()
                self.list.refresh()
                reason, self._reason = self._reason, ""
                self.status.set_idle(reason or outcome.display_message)
                break
            if status in (OutcomeStatus.BUSY, OutcomeStatus.NO_TYPES_SELECTED):
                self.status.set_message(outcome.display_message)
                break
            # ``IDLE`` — nothing was drained and nothing is waiting. Say nothing.
            break
        if self._on_outcome is not None:
            self._on_outcome(outcome)
        return outcome

    def _resolve_confirmation(self, outcome: ImportOutcome) -> ImportOutcome | None:
        proposed = outcome.proposed_count
        if self._confirm_large is None:
            # Fail closed, exactly as the coordinator does for an unwired broad-root
            # warning: a threshold nobody can answer must not be answered by silence.
            self._reason = (
                f"{proposed:,} files need confirmation, which is not available here. "
                "Nothing was added.")
            self.status.set_message(self._reason)
            return self._coordinator.decline_pending()
        self.status.set_message(f"{proposed:,} files found — waiting for confirmation…")
        if self._confirm_large(outcome):
            return self._coordinator.confirm_pending()
        return self._coordinator.decline_pending()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"ImportAdapter(count={self.count}, importing={self.is_importing}, "
                f"closed={self._closed})")


# --------------------------------------------------------------------------- #
# Job controls
# --------------------------------------------------------------------------- #


class JobControlBar:
    """Pause / Resume / Cancel / Retry Failed, offered exactly when §6.14 allows.

    Availability is not decided here. :func:`~act.core.jobs.is_available` decided
    it in Phase 6, including the rule that Retry Failed appears only when a completed
    run actually holds a retryable failure, and this turns that answer into button
    state. Pressing a button calls the caller's callback; the adapter never guesses
    what a tool wants pausing or retrying to mean.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_state", "_has_retryable",
                 "_callbacks", "frame", "buttons")

    LABELS = {
        JobAction.PAUSE: "Pause",
        JobAction.RESUME: "Resume",
        JobAction.CANCEL: "Cancel",
        JobAction.RETRY_FAILED: "Retry Failed",
    }

    #: The stable ``appearance.BUTTON_ACTION_ROLES`` key each control draws by.
    STYLE_ACTIONS = {
        JobAction.PAUSE: "pause",
        JobAction.RESUME: "resume",
        JobAction.CANCEL: "cancel",
        JobAction.RETRY_FAILED: "retry",
    }

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        on_pause: Callable[[], object] | None = None,
        on_resume: Callable[[], object] | None = None,
        on_cancel: Callable[[], object] | None = None,
        on_retry: Callable[[], object] | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._state = JobState.IDLE
        self._has_retryable = False
        self._callbacks: dict[JobAction, Callable[[], object] | None] = {
            JobAction.PAUSE: on_pause,
            JobAction.RESUME: on_resume,
            JobAction.CANCEL: on_cancel,
            JobAction.RETRY_FAILED: on_retry,
        }

        self.frame = ttk.Frame(parent, style=style_name(theme, "card"))
        self.buttons: dict[JobAction, ttk.Button] = {}
        for column, action in enumerate(self.LABELS):
            button = ttk.Button(
                self.frame, text=self.LABELS[action],
                command=lambda bound=action: self.invoke(bound),
                style=action_style(theme, self.STYLE_ACTIONS[action]))
            button.grid(row=0, column=column, padx=(0 if column == 0 else 6, 0))
            self.buttons[action] = button
        self.apply(JobState.IDLE)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def state(self) -> JobState:
        return self._state

    @property
    def has_retryable(self) -> bool:
        return self._has_retryable

    def availability(self) -> Mapping[JobAction, bool]:
        return {
            action: is_available(action, self._state, has_retryable=self._has_retryable)
            for action in self.LABELS
        }

    def apply(self, state: JobState, *, has_retryable: bool = False) -> Mapping[JobAction, bool]:
        self._guard.require("apply")
        if not isinstance(state, JobState):
            raise JobUiError(f"state must be a JobState, got {type(state).__name__}")
        self._state = state
        self._has_retryable = bool(has_retryable)
        available = self.availability()
        if not self._closed:
            for action, enabled in available.items():
                _enable(self.buttons.get(action), enabled)
        return available

    def invoke(self, action: JobAction) -> bool:
        """Press one button. A press the current state forbids does nothing at all."""
        self._guard.require("invoke")
        if self._closed or not self.availability().get(action, False):
            return False
        callback = self._callbacks.get(action)
        if callback is None:
            return False
        callback()
        return True

    def set_locked(self, locked: bool) -> None:
        # Job controls are the one kind §6.11 keeps usable during a run: locking them
        # would remove Cancel exactly when it matters. Availability alone governs them.
        self._guard.require("set_locked")

    def close(self) -> None:
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        for button in self.buttons.values():
            _enable(button, False)
        self._callbacks = dict.fromkeys(self._callbacks, None)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"JobControlBar(state={self._state.name}, closed={self._closed})"


class JobStatusView:
    """The shared :class:`~act.ui.theme.ProgressIndicator`, plus stage, item and ETA.

    The indicator is the existing one — §5.2 forbids a second progress implementation,
    so this creates no progressbar of its own and passes it no style, leaving the five
    unconverted panels' rendering untouched. What is shown is exactly what the
    Phase 7 :class:`~act.core.job_reporting.ProgressView` says: an unknown total stays
    indeterminate, a cancelled or failed run keeps the count it really reached, and
    nothing is ever rounded up to a hundred per cent to make an ending look tidy.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_view", "_status_trace",
                 "frame", "indicator", "var_stage", "var_eta", "var_status",
                 "label_stage", "label_eta", "label_status")

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        progress_length: int = 240,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._view: ProgressView | None = None
        self._status_trace: str | None = None

        self.frame = ttk.Frame(parent, style=style_name(theme, "card"))
        self.indicator = ui_theme.ProgressIndicator(self.frame, length=progress_length)
        self.indicator.frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.var_stage = tk.StringVar(master=self.frame, value="")
        self.label_stage = ttk.Label(self.frame, textvariable=self.var_stage,
                                     style=style_name(theme, "secondary_label"))
        self.label_stage.grid(row=1, column=0, sticky="w")

        # Empty until a run is working: an idle panel is estimating nothing (ACT72-079).
        self.var_eta = tk.StringVar(master=self.frame, value="")
        self.label_eta = ttk.Label(self.frame, textvariable=self.var_eta,
                                   style=style_name(theme, "secondary_label"))
        self.label_eta.grid(row=1, column=1, sticky="e")

        self.var_status = tk.StringVar(master=self.frame, value="")
        self.label_status = ttk.Label(self.frame, textvariable=self.var_status,
                                      style=style_name(theme, "status_label"))
        self.label_status.grid(row=2, column=0, columnspan=2, sticky="w")
        self.frame.columnconfigure(0, weight=1)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def view(self) -> ProgressView | None:
        return self._view

    @property
    def stage_text(self) -> str:
        return _read_str(self.var_stage)

    @property
    def eta_text(self) -> str:
        return _read_str(self.var_eta)

    @property
    def status_text(self) -> str:
        return _read_str(self.var_status)

    def apply(
        self,
        view: ProgressView,
        *,
        stage: str | None = None,
        item_id: str | None = None,
    ) -> ProgressView:
        self._guard.require("apply")
        if not isinstance(view, ProgressView):
            raise JobUiError(f"view must be a ProgressView, got {type(view).__name__}")
        self._view = view
        if self._closed or not _alive(self.indicator.bar):
            return view
        # The indicator is the shared one and knows nothing about teardown, so the
        # destroyed-widget guard belongs here: a worker's last event can easily arrive
        # after the window went away, and drawing it must be a no-op rather than a
        # traceback out of an ``after`` callback.
        try:
            if view.mode is ProgressMode.DETERMINATE and view.total is not None:
                self.indicator.update(view.completed, view.total)
            elif view.mode is ProgressMode.INDETERMINATE:
                self.indicator.set_indeterminate(view.label or "Working…")
            else:
                self.indicator.reset()
        except tk.TclError:
            return view
        self._write(self.var_stage, _stage_text(stage, item_id))
        return view

    def set_eta(self, text: str) -> None:
        self._guard.require("set_eta")
        self._write(self.var_eta, str(text))

    def set_status(self, text: str) -> None:
        self._guard.require("set_status")
        self._write(self.var_status, str(text))

    @property
    def status_shown(self) -> str:
        """What the status line shows now: :attr:`status_text`, or its fitted form."""
        if self._status_trace is None:
            return self.status_text
        try:
            return str(self.label_status.cget("text"))
        except tk.TclError:
            return ""

    def fit_status(self, enabled: bool) -> None:
        """One line, shortened to the width it is given, or the shared label as it was.

        v0.8.x P1B remediation (ACT72-078): a consumer that sets the status
        beside its controls in a narrow column (the Maker's tight density on
        Aqua) had Tk cut it mid-word ("Book 1: trac"). Fitted, it asks for no
        width and ends in an ellipsis; :attr:`var_status` keeps the whole line,
        which is also the last line of the Summary log. Presentation only.
        """
        self._guard.require("fit_status")
        label = self.label_status
        if enabled and self._status_trace is None:
            label.configure(textvariable="", width=1, wraplength=0)
            label.bind("<Configure>", self._fit_status_label, add="+")
            self._status_trace = self.var_status.trace_add(
                "write", lambda *_a: self._fit_status_label())
            self._fit_status_label()
        elif not enabled and self._status_trace is not None:
            try:
                self.var_status.trace_remove("write", self._status_trace)
            except tk.TclError:
                pass
            self._status_trace = None
            label.configure(textvariable=self.var_status, width=0)

    def _fit_status_label(self, _event: object = None) -> None:
        if self._closed or self._status_trace is None or not _alive(self.label_status):
            return
        label = self.label_status
        try:
            measure = ui_theme.label_font(label).measure
            room = ui_theme.text_room(label, measure)
            label.configure(text=ui_theme.fit_end(_read_str(self.var_status), room, measure))
        except tk.TclError:
            pass

    def finish(self) -> None:
        """End-of-run cleanup. Stops an animation; never invents a completion."""
        self._guard.require("finish")
        if self._closed or not _alive(self.indicator.bar):
            return
        try:
            self.indicator.finish()
        except tk.TclError:
            pass

    def set_locked(self, locked: bool) -> None:
        # Progress and status stay readable in every state, exactly as §6.11 requires.
        self._guard.require("set_locked")

    def close(self) -> None:
        """Retire the view. An animating bar's timer is the view's own and ends here.

        ``ttk.Progressbar.start`` schedules a timer that Tk only stops when told
        to; destroying the bar leaves it pending until it next fires. A view
        retired mid-animation -- the adapter of a run replaced by the next one --
        must not leave that behind, so the animation is stopped before the
        widgets go, never after.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        if not _alive(self.indicator.bar):
            return
        try:
            self.indicator.finish()
        except tk.TclError:
            pass

    def _write(self, variable: tk.StringVar, value: str) -> None:
        try:
            variable.set(value)
        except tk.TclError:
            pass

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"JobStatusView(eta={self.eta_text!r}, closed={self._closed})"


def _read_str(variable: tk.StringVar) -> str:
    try:
        return str(variable.get())
    except tk.TclError:
        return ""


def _stage_text(stage: str | None, item_id: str | None) -> str:
    if stage and item_id:
        return f"{stage} — {item_id}"
    return stage or item_id or ""


class _LogPane:
    """What one log pane holds, and whether its reader follows it (v0.7.2, ACT72-005).

    ``shown`` is exactly what the widget displays, as entries. ``dropped``
    counts entries that have left the *front* of the content -- history
    trimmed to the limit, or cleared -- and ``drawn_dropped`` how many of
    those the widget has already deleted, so a render removes exactly the
    lines that left instead of rewriting the pane. ``follow`` is the last
    known answer to "is the newest line on screen?"; it is consulted only
    where the pane's geometry cannot answer: before the pane has ever been
    laid out, and in the instant of a resize.
    """

    __slots__ = ("shown", "dropped", "drawn_dropped", "follow")

    def __init__(self) -> None:
        self.shown: tuple[str, ...] = ()
        self.dropped = 0
        self.drawn_dropped = 0
        self.follow = True


def _rows(entries: Sequence[str]) -> int:
    """Text rows these entries take once joined: an entry may hold newlines."""
    return "\n".join(entries).count("\n") + 1 if entries else 0


def _shared_prefix(old: tuple[str, ...], new: tuple[str, ...]) -> int:
    """How many leading entries *old* and *new* have in common."""
    count = min(len(old), len(new))
    if old[:count] == new[:count]:
        return count
    for index in range(count):
        if old[index] != new[index]:
            return index
    return count  # pragma: no cover - the slice comparison above already said so


class SummaryDetailsView:
    """The Summary / Details pair, each fed by its own approved projection.

    Summary renders :func:`~act.core.job_reporting.project_summary`'s lines; Details
    renders :func:`~act.core.job_reporting.detail_lines`. Neither is filtered, reordered or
    embellished here — in particular Summary is never given a diagnostic, because the
    projection that builds it never reads the field diagnostics live in.

    **History (v0.6.3 focused MP3 plan, Phase 9).** A panel that keeps one log
    region across many runs hands each run's adapter this same view. Each pane
    then shows two parts: a frozen *history* — earlier runs, the panel's own
    lines from :meth:`append`, and the :meth:`divider` lines between them — and
    the *live* section, which is whatever the current run's projection last
    handed to :meth:`set_summary` / :meth:`set_details`. A projection is
    cumulative, so re-rendering it replaces the live section and never the
    history. :meth:`clear` empties the visible text only: the frozen history is
    dropped and the live lines already shown are remembered as *seen*, so the
    next cumulative render of the same run shows only what came after. Nothing
    here reaches the event stream, the session log or a settled result.

    A view built the Phase 8 way — no history calls — behaves exactly as before:
    ``set_summary`` replaces everything, and the second tab is ``Details``.

    **Following (v0.7.2 Phase 5, ACT72-005).** Each pane follows on its own. A
    reader at the bottom -- the newest line on screen, even partly -- stays at
    the bottom as lines arrive, through a resize and a tab switch. A reader
    who has scrolled up keeps the same line at the top while lines arrive,
    history is trimmed or the live section re-renders, and follows again on
    returning to the bottom. A render changes only the lines that changed, so
    a long run's log costs one append per render rather than a rewrite.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_summary", "_details",
                 "_summary_history", "_details_history", "_summary_seen",
                 "_details_seen", "_limit", "_summary_pane", "_details_pane",
                 "frame", "summary_text", "details_text",
                 "summary_frame", "details_frame", "_height")

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        height: int = 10,
        width: int = 60,
        details_label: str = "Details",
        limit: int | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._summary: tuple[str, ...] = ()
        self._details: tuple[str, ...] = ()
        # The frozen part of each pane, and how many live lines were already
        # shown before the last freeze -- the mechanism that keeps a cleared
        # run from re-populating when its cumulative projection renders again.
        self._summary_history: list[str] = []
        self._details_history: list[str] = []
        self._summary_seen = 0
        self._details_seen = 0
        self._limit = None if limit is None else max(1, int(limit))
        self._summary_pane = _LogPane()
        self._details_pane = _LogPane()

        self._height = max(1, int(height))

        # ``padding=0`` is a widget option, not a style: the style stays exactly
        # what ``style_name`` chose, so the Windows ``ACT.*`` branch and the
        # native empty-style branch are both untouched.
        #
        # Why it is needed at all: ``aqua`` gives every ``TNotebook`` a padding
        # of ``18 8 18 17`` -- the inset a full-window document tab set wants,
        # and 25 vertical pixels that a status pane inside an already-padded
        # panel does not. At the supported 920x600 minimum that inset was larger
        # than the space this pane is allocated, so the text collapsed to a
        # single pixel while every surrounding control stayed reachable: the
        # view existed and showed nothing. Measured chrome, two tabs, one Text:
        # aqua 59 -> 34 px; ``clam`` 30, ``alt`` 27, ``default`` 25 and
        # ``classic`` 29 are unchanged, because none of them pads a notebook.
        # The *tab* padding is deliberately left alone -- overriding that made
        # those same themes 4 px worse.
        self.frame = ttk.Notebook(parent, style=style_name(theme, "notebook"),
                                  padding=0)
        # v0.8.2 application closeout (A): Summary lines wrap at word boundaries, so a narrow (minimum-size) window
        # still shows every milestone whole; Detailed keeps one line per entry (tracebacks keep their shape).
        self.summary_frame, self.summary_text = self._page(
            theme, height, width, self._summary_pane, wrap="word")
        self.details_frame, self.details_text = self._page(
            theme, height, width, self._details_pane)
        self.frame.add(self.summary_frame, text="Summary")
        self.frame.add(self.details_frame, text=str(details_label) or "Details")

    def minimum_height(self) -> int:
        """Pixels this notebook needs to keep **one** readable line of text.

        The natural request covers ``height`` lines; give up all but one and the
        remainder is the theme's own chrome — tab strip, border and padding —
        plus a single line and the text widget's own insets. Measured from the
        live widgets rather than assumed, so it is correct under any theme,
        font or scaling rather than being a pixel count that happens to suit one
        machine.
        """
        self._guard.require("minimum_height")
        try:
            line = tkfont.Font(font=self.summary_text.cget("font")).metrics("linespace")
            natural = self.frame.winfo_reqheight()
        except Exception:                      # pragma: no cover - no display
            return 0
        return max(0, natural - (self._height - 1) * int(line))

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def summary(self) -> tuple[str, ...]:
        """What the Summary pane shows: frozen history, then the unseen live lines."""
        return self._visible(self._summary_history, self._summary, self._summary_seen)

    @property
    def details(self) -> tuple[str, ...]:
        return self._visible(self._details_history, self._details, self._details_seen)

    def set_summary(self, lines: Iterable[str]) -> tuple[str, ...]:
        """Replace the live Summary section with this cumulative projection."""
        self._guard.require("set_summary")
        self._summary = tuple(str(line) for line in lines)
        if len(self._summary) < self._summary_seen:
            # A shorter projection is a new source, not a shrunken one: a
            # cumulative stream never loses lines. Nothing of it was seen.
            self._summary_seen = 0
        shown = self.summary
        self._write(self.summary_text, self._summary_pane, shown)
        return shown

    def set_details(self, lines: Iterable[str]) -> tuple[str, ...]:
        """Replace the live Details section with this cumulative projection."""
        self._guard.require("set_details")
        self._details = tuple(str(line) for line in lines)
        if len(self._details) < self._details_seen:
            self._details_seen = 0
        shown = self.details
        self._write(self.details_text, self._details_pane, shown)
        return shown

    # -- history ------------------------------------------------------------ #

    def append(self, line: str, detail: str | None = None) -> None:
        """Add one line of the owner's own to both panes, after what is showing.

        The live section shown so far is frozen into history first, so the line
        lands *after* it; the live projection re-rendering later shows only
        what it gains from here on.
        """
        self._guard.require("append")
        self._freeze()
        self._summary_history.append(str(line))
        self._details_history.append(str(line if detail is None else detail))
        self._trim()
        self._redraw()

    def divider(self, text: str) -> None:
        """Freeze the current run's lines and rule a line under them."""
        self._guard.require("divider")
        self.append(text, text)

    def append_detail(self, lines: str | Iterable[str]) -> None:
        """Add one or more of the owner's own lines to Details only.

        Same freeze-then-extend contract as :meth:`append`, but Summary's
        history and live projection are left untouched -- for raw engine
        chatter that belongs in Details but would just be noise in Summary.
        """
        self._guard.require("append_detail")
        if isinstance(lines, str):
            lines = (lines,)
        self._freeze()
        self._details_history.extend(str(line) for line in lines)
        self._trim()
        self._redraw()

    def clear(self) -> None:
        """Clear the visible text of both panes, and only that.

        The frozen history is dropped and every live line already shown is
        remembered as seen, so a re-render of the same run puts nothing back.
        No event, no result and no session log entry is touched: this is the
        one place the view forgets, and it forgets pixels.
        """
        self._guard.require("clear")
        self._freeze()
        # After the freeze each pane shows exactly its history: all of it leaves.
        self._summary_pane.dropped += len(self._summary_history)
        self._details_pane.dropped += len(self._details_history)
        self._summary_history = []
        self._details_history = []
        self._redraw()

    def _freeze(self) -> None:
        self._summary_history.extend(self._summary[self._summary_seen:])
        self._summary_seen = len(self._summary)
        self._details_history.extend(self._details[self._details_seen:])
        self._details_seen = len(self._details)

    def _trim(self) -> None:
        if self._limit is None:
            return
        for history, pane in ((self._summary_history, self._summary_pane),
                              (self._details_history, self._details_pane)):
            excess = len(history) - self._limit
            if excess > 0:
                del history[:excess]
                pane.dropped += excess

    def _redraw(self) -> None:
        self._write(self.summary_text, self._summary_pane, self.summary)
        self._write(self.details_text, self._details_pane, self.details)

    @staticmethod
    def _visible(history: list[str], live: tuple[str, ...], seen: int) -> tuple[str, ...]:
        return tuple(history) + live[seen:]

    def show_summary(self) -> None:
        self._guard.require("show_summary")
        self._select(0)

    def show_details(self) -> None:
        self._guard.require("show_details")
        self._select(1)

    def selected_tab(self) -> int:
        """Which page is showing. Reads the widget, so: main thread."""
        self._guard.require("selected_tab")
        if not _alive(self.frame):
            return -1
        try:
            return self.frame.index(self.frame.select())
        except tk.TclError:
            return -1

    def rendered(self, widget: tk.Text) -> str:
        """What one pane is actually displaying. Reads the widget, so: main thread."""
        self._guard.require("rendered")
        if not _alive(widget):
            return ""
        try:
            return widget.get("1.0", "end-1c")
        except tk.TclError:
            return ""

    def set_locked(self, locked: bool) -> None:
        # §6.11 keeps the log views usable in every state; they are read-only already.
        self._guard.require("set_locked")

    def apply_appearance(self, theme: Mapping[str, object] | None) -> None:
        """Re-color both raw ``Text`` widgets in place after an appearance change.

        The notebook tabs are ``ttk`` and already repaint from a style-name mutation;
        ``Text`` is classic Tk and needs this one explicit call.
        """
        self._guard.require("apply_appearance")
        self._theme = theme
        if self._closed:
            return
        for widget, pane in ((self.summary_text, self._summary_pane),
                             (self.details_text, self._details_pane)):
            if not _alive(widget):
                continue
            try:
                # A restyle can change the line height without resizing the
                # widget, so a following reader is put back at the bottom.
                follow = self._newest_line_shown(widget, pane)
                style_tk_widget(widget, theme, "log")
                if follow:
                    widget.yview_moveto(1.0)
                pane.follow = follow
            except tk.TclError:
                continue

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True

    # -- internals --------------------------------------------------------- #

    def _page(
        self, theme: Mapping[str, object] | None, height: int, width: int,
        pane: _LogPane, *, wrap: str = "none",
    ) -> tuple[ttk.Frame, tk.Text]:
        page = ttk.Frame(self.frame, style=style_name(theme, "surface"))
        text = tk.Text(page, height=max(1, int(height)), width=max(1, int(width)),
                       wrap=wrap, state="disabled")
        style_tk_widget(text, theme, "log")
        # Read-only is not unselectable: a person sends the log by selecting it.
        # Tk binds Select-All to Control-a on Windows only, so it is bound here
        # for every platform; Copy is the class binding and works when disabled.
        for sequence in select_all_sequences(text):
            text.bind(sequence, self._select_all)
        text.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(page, orient="vertical", command=text.yview,
                            style=style_name(theme, "vscrollbar"))
        bar.grid(row=0, column=1, sticky="ns")

        def scrolled(first: str, last: str) -> None:
            # Every view change ends here -- wheel, scrollbar, keys, a drag,
            # a resize and this view's own renders -- so the remembered answer
            # stays current between renders.
            try:
                bar.set(first, last)
                if text.winfo_height() > 1:
                    pane.follow = text.dlineinfo("end-1c") is not None
            except tk.TclError:
                pass

        def resized(_event: object = None) -> None:
            # Tk keeps the top line through a resize, so a shrinking pane
            # would push the newest line off screen: a follower is re-pinned
            # before the pane is redrawn at its new size.
            if self._closed or not pane.follow:
                return
            try:
                text.yview_moveto(1.0)
            except tk.TclError:
                pass

        text.configure(yscrollcommand=scrolled)
        text.bind("<Configure>", resized, add="+")
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        return page, text

    @staticmethod
    def _newest_line_shown(widget: tk.Text, pane: _LogPane) -> bool:
        """Whether this pane's reader is at the bottom, from what is on screen.

        At the bottom means the newest line is on screen, even partly: a
        tolerance of under one line. Scrolling up by a line (the wheel moves
        several) hides it and holds the view; a scrollbar thumb dragged to
        within a line of the end still follows. A pane that has never been
        laid out -- one pixel high, as an unopened tab is -- has no geometry
        to ask, and nobody can have scrolled it, so its last answer stands.
        """
        if widget.winfo_height() <= 1:
            return pane.follow
        return widget.dlineinfo("end-1c") is not None

    def _write(self, widget: tk.Text, pane: _LogPane, lines: Sequence[str]) -> None:
        """Bring one pane to *lines* by the smallest edit, then follow or hold.

        A cumulative projection only grows, so the usual render appends the
        new lines and nothing else; a trimmed or cleared history deletes
        exactly the lines that left the front; anything else replaces the
        tail from the first line that differs. Tk keeps the top line through
        an append below the view and a deletion above it (measured on 8.6),
        so a reader who has scrolled up keeps their place, pixel for pixel.
        Only when the tail replaced reaches the reader's top line is the view
        put back on the same line number. A reader at the bottom before the
        edit is put back at the bottom after it.
        """
        if self._closed or not _alive(widget):
            return
        lines = tuple(lines)
        try:
            follow = self._newest_line_shown(widget, pane)
            top = 0 if follow else int(widget.index("@0,0").split(".")[0])
            widget.configure(state="normal")
            try:
                front = self._edit(widget, pane, lines)
            finally:
                widget.configure(state="disabled")
            if follow:
                widget.yview_moveto(1.0)
            else:
                wanted = max(1, top - front)
                if int(widget.index("@0,0").split(".")[0]) != wanted:
                    widget.yview(f"{wanted}.0")
            pane.follow = follow
        except tk.TclError:
            return

    @staticmethod
    def _edit(widget: tk.Text, pane: _LogPane, lines: tuple[str, ...]) -> int:
        """Change only what differs; return how many rows left the front."""
        old = pane.shown
        drop = min(pane.dropped - pane.drawn_dropped, len(old))
        pane.drawn_dropped = pane.dropped
        front = 0
        if drop:
            front = _rows(old[:drop])
            if drop == len(old):
                widget.delete("1.0", "end")
            else:
                widget.delete("1.0", f"{front + 1}.0")
            old = old[drop:]
        keep = _shared_prefix(old, lines)
        if keep < len(old):
            # From the end of the last kept row, its newline included.
            widget.delete(f"{_rows(old[:keep])}.end" if keep else "1.0", "end")
        if len(lines) > keep:
            added = "\n".join(lines[keep:])
            widget.insert("end", "\n" + added if keep else added)
        pane.shown = lines
        return front

    def _select(self, index: int) -> None:
        if self._closed or not _alive(self.frame):
            return
        try:
            self.frame.select(index)
        except tk.TclError:
            pass

    @staticmethod
    def _select_all(event) -> str:
        try:
            event.widget.tag_add("sel", "1.0", "end-1c")
            event.widget.mark_set("insert", "1.0")
        except tk.TclError:
            pass
        return "break"

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"SummaryDetailsView(summary={len(self._summary)}, "
                f"details={len(self._details)}, closed={self._closed})")


# --------------------------------------------------------------------------- #
# The job adapter
# --------------------------------------------------------------------------- #


class JobAdapter:
    """One compositional adapter for the whole job side of §6.15.

    Its only source of truth is the :class:`~act.core.job_reporting.JobEventStream`. Every
    state-bearing event in that stream was minted by Phase 7's reporter *from a
    controller snapshot*, so rendering the stream is rendering the controller — and the
    two claims §5.4 forbids are unconstructible rather than merely avoided: a `PAUSED`
    the worker never acknowledged and a `CANCELLED` that came before cleanup cannot
    exist as events, so they cannot be drawn.

    Draining happens on the caller's :class:`MainThreadPump`. A stale-run event, an
    unknown occurrence, a second ending and anything after an ending are rejected by
    the stream itself, and a rejected event is inert here too: it is not rendered, not
    counted, and not logged. Accepted technical events are already forwarded by the
    stream's :class:`~act.core.job_reporting.LoggerBridge`, so this never logs them again.
    """

    __slots__ = (
        "_guard", "_pump", "_stream", "_estimator", "_pull", "_limit", "_closed",
        "_result", "_summary_view", "_verdicts", "_on_event", "_on_terminal",
        "_owns_views", "_context",
        "frame", "controls", "status", "views", "locks",
    )

    def __init__(
        self,
        parent: object,
        *,
        run_id: str,
        pump: MainThreadPump,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        pull: Callable[[], object] | None = None,
        stream: JobEventStream | None = None,
        estimator: EtaEstimator | None = None,
        bridge: LoggerBridge | None = None,
        item_ids: Iterable[str] | None = None,
        limit: int = DEFAULT_PUMP_LIMIT,
        on_pause: Callable[[], object] | None = None,
        on_resume: Callable[[], object] | None = None,
        on_cancel: Callable[[], object] | None = None,
        on_retry: Callable[[], object] | None = None,
        on_event: Callable[[JobEvent], object] | None = None,
        on_terminal: Callable[[JobEvent], object] | None = None,
        details_height: int = 10,
        views: SummaryDetailsView | None = None,
        context: Callable[[str | None, str | None], str] | None = None,
    ) -> None:
        """Build the job side for one run.

        ``views`` (v0.6.3 focused MP3 plan, Phase 9) hands the adapter a
        :class:`SummaryDetailsView` the *caller* owns — one log region that
        outlives the run, so history survives from one adapter to the next.
        It is rendered into, never placed and never closed here. ``context``
        turns the projected stage and current occurrence into the one line the
        status view shows beneath the bar (``"Book 2 of 10 — Track 14 of 32"``
        rather than a raw occurrence id); without it the line is the shared
        default, unchanged.
        """
        if not isinstance(pump, MainThreadPump):
            raise JobUiError(f"pump must be a MainThreadPump, got {type(pump).__name__}")
        if views is not None and not isinstance(views, SummaryDetailsView):
            raise JobUiError(
                f"views must be a SummaryDetailsView, got {type(views).__name__}")
        if context is not None and not callable(context):
            raise JobUiError("context must be callable")
        self._guard = MainThreadGuard(thread_id)
        self._pump = pump
        self._stream = (
            JobEventStream(run_id, item_ids=item_ids, bridge=bridge)
            if stream is None else stream)
        if self._stream.run_id != run_id:
            raise JobUiError(
                f"the supplied stream belongs to run {self._stream.run_id!r}, "
                f"not {run_id!r}")
        self._estimator = estimator
        self._pull = pull
        self._limit = int(limit)
        self._closed = False
        self._result: RunResult | None = None
        self._summary_view: SummaryView | None = None
        self._verdicts: tuple[object, ...] = ()
        self._on_event = on_event
        self._on_terminal = on_terminal
        self._owns_views = views is None
        self._context = context

        self.frame = ttk.Frame(parent, style=style_name(theme, "surface"))
        try:
            self.controls = JobControlBar(
                self.frame, theme=theme, thread_id=thread_id, on_pause=on_pause,
                on_resume=on_resume, on_cancel=on_cancel, on_retry=on_retry)
            self.status = JobStatusView(self.frame, theme=theme, thread_id=thread_id)
            self.views = (SummaryDetailsView(
                self.frame, theme=theme, thread_id=thread_id, height=details_height)
                if views is None else views)
            self.locks = LockGroup(thread_id=thread_id)

            self.controls.frame.grid(row=0, column=0, sticky="w")
            self.status.frame.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            if self._owns_views:
                self.views.frame.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
                self.frame.rowconfigure(2, weight=1)
            self.frame.columnconfigure(0, weight=1)

            self.locks.register(ControlKind.JOB_CONTROL, self.controls)
            self.locks.register(ControlKind.PROGRESS_STATUS, self.status)
            self.locks.register(ControlKind.LOG_VIEW, self.views)

            pump.add_drain(self.drain)
            self.render()
        except BaseException:
            # v0.8.2 R1: the caller gets no object to close when construction raises, so a failed constructor takes
            # down what it put up -- its pump drain and its frame (with every child in it) -- before the error leaves.
            # A caller-owned ``views`` is the caller's and is left exactly as it was handed in.
            self._discard_unbuilt(pump)
            raise

    def _discard_unbuilt(self, pump: MainThreadPump) -> None:
        """Undo a construction that raised: no drain on the pump, no frame in the parent. Never raises."""
        self._closed = True
        self._pull = None
        self._on_event = None
        self._on_terminal = None
        steps = [lambda: pump.remove_drain(self.drain)]
        for name in ("controls", "status") + (("views",) if self._owns_views else ()):
            part = getattr(self, name, None)
            if part is not None:
                steps.append(part.close)
        steps.append(self.frame.destroy)
        for step in steps:
            try:
                step()
            except Exception:  # noqa: BLE001 - the construction error is the one the caller must see
                pass

    def minimum_height(self) -> int:
        """Pixels this whole job area needs to stay functional.

        The control bar and the status view are fixed-height rows; only the
        Summary/Details notebook is elastic, and :meth:`SummaryDetailsView.
        minimum_height` says how far it may give way. A consumer whose window is
        over-subscribed can hand this to ``rowconfigure(..., minsize=...)`` so
        ``grid`` shrinks its genuinely scrollable regions instead of shrinking
        this one past the point where it shows anything.

        Measured from the live widgets, so it needs no per-platform pixel
        constant. Returns 0 if geometry cannot be read, which leaves the caller
        exactly as it was rather than imposing a wrong floor.
        """
        self._guard.require("minimum_height")
        try:
            controls = self.controls.frame.winfo_reqheight()
            status = self.status.frame.winfo_reqheight()
        except Exception:                      # pragma: no cover - no display
            return 0
        views = self.views.minimum_height()
        if not views:
            return 0
        # The two 8 px gaps are the ones this method's own grid calls set above.
        return controls + 8 + status + 8 + views

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def run_id(self) -> str:
        return self._stream.run_id

    @property
    def stream(self) -> JobEventStream:
        return self._stream

    @property
    def estimator(self) -> EtaEstimator | None:
        return self._estimator

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def state(self) -> JobState:
        view = self._summary_view
        return JobState.IDLE if view is None or view.state is None else view.state

    @property
    def summary_view(self) -> SummaryView | None:
        return self._summary_view

    @property
    def result(self) -> RunResult | None:
        return self._result

    @property
    def last_verdicts(self) -> tuple[object, ...]:
        """What the stream made of the events drained on the most recent tick."""
        return self._verdicts

    # -- draining ---------------------------------------------------------- #

    def drain(self) -> int:
        """One bounded drain of the worker queue, then one render. Main thread only."""
        self._guard.require("drain")
        if self._closed or self._pull is None:
            self._verdicts = ()
            return 0
        before = len(self._stream.events)
        self._verdicts = self._stream.pump(self._pull, limit=self._limit)
        accepted = self._stream.events[before:]
        for entry in accepted:
            if self._estimator is not None:
                self._estimator.observe(entry)
            if self._on_event is not None:
                self._on_event(entry)
        if accepted:
            self.render()
            terminal = self._stream.terminal
            if terminal is not None and terminal in accepted and self._on_terminal:
                self._on_terminal(terminal)
        return len(accepted)

    def render(self) -> SummaryView:
        """Redraw everything from the accepted events. Deterministic and idempotent."""
        self._guard.require("render")
        events = self._stream.events
        view = project_summary(events)
        view = replace(view, eta=self._eta_text(view.state, view.progress))
        self._summary_view = view
        if self._closed:
            return view
        state = view.state or JobState.IDLE
        if self._context is None:
            # v0.8.2 application closeout (B): the line under the bar is the tool's own words for the current item
            # ("Converting chapter.txt"), never an internal occurrence id, and an ended run claims no current item.
            self.status.apply(view.progress, stage=_item_caption(view, state))
        else:
            self.status.apply(view.progress,
                              stage=self._context(view.stage, view.current_item_id))
        self.status.set_eta(view.eta)
        self.status.set_status(view.final or _summary_status(view))
        self.views.set_summary(view.lines)
        self.views.set_details(detail_lines(events))
        self.controls.apply(state, has_retryable=self.has_retryable)
        self.locks.apply(state)
        if state in _ENDED_STATES:
            self.status.finish()
        return view

    @property
    def has_retryable(self) -> bool:
        """Only a settled run can offer Retry Failed, and only if it holds one."""
        result = self._result
        return bool(result is not None and result.has_retryable)

    def set_result(self, result: RunResult | None) -> SummaryView:
        """Hand the adapter the settled run so Retry Failed can become available.

        A :class:`~act.core.jobs.RunResult`, or a settled result composed
        of them that answers ``has_retryable`` the same way — Plan 6's
        ``WorkspaceRunResult`` is one. Nothing else is accepted: the adapter
        asks that one question of the result and decides nothing itself.
        """
        self._guard.require("set_result")
        if result is not None and not isinstance(result, RunResult):
            answer = getattr(result, "has_retryable", None)
            if not isinstance(answer, bool):
                raise JobUiError(
                    f"result must be a RunResult, got {type(result).__name__}")
        self._result = result
        return self.render()

    def register_inputs(self, *targets: object) -> None:
        """Register imported-input widgets so a run locks them through the matrix."""
        self._guard.require("register_inputs")
        self.locks.register(ControlKind.IMPORTED_INPUT, *targets)

    def register_options(self, *targets: object) -> None:
        """Register processing-option widgets so a run locks them through the matrix."""
        self._guard.require("register_options")
        self.locks.register(ControlKind.PROCESSING_OPTION, *targets)

    def close(self) -> None:
        """Detach from the pump and make every later event inert. Idempotent."""
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        self._pump.remove_drain(self.drain)
        self._pull = None
        self.controls.close()
        self.status.close()
        if self._owns_views:
            self.views.close()
        self.locks.close()
        self._on_event = None
        self._on_terminal = None

    # -- internals --------------------------------------------------------- #

    def _eta_text(self, state: JobState | None, progress: ProgressView) -> str:
        """The estimate, only while the run is working; otherwise nothing (ACT72-079).

        Before a run has reported anything there is nothing to estimate from; a
        paused, cancelling or ended run is not working, so there is nothing left
        to estimate. The lifecycle is the stream's: this only chooses the text.
        """
        working = (progress.mode is not ProgressMode.IDLE if state is None
                   else eta_is_estimated(state))
        if not working:
            return ""
        if self._estimator is None:
            return CALCULATING
        remaining: int | None = None
        if progress.mode is ProgressMode.DETERMINATE and progress.total is not None:
            remaining = max(0, progress.total - progress.completed)
        return self._estimator.display(remaining, run_id=self.run_id)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"JobAdapter(run_id={self.run_id!r}, state={self.state.name}, "
                f"closed={self._closed})")


#: The states in which a run is doing work whose remaining time can be estimated
#: (ACT72-079). Pause *requested* is still work: §6.10 lets the stage run on to its
#: checkpoint. Idle, paused, cancelling and every ending estimate nothing.
_ESTIMATED_STATES = frozenset({JobState.RUNNING, JobState.PAUSE_REQUESTED})


def eta_is_estimated(state: JobState) -> bool:
    """Whether a run in *state* shows an estimate (or ``Calculating…`` while one forms)."""
    return state in _ESTIMATED_STATES


#: States in which an animating indeterminate bar should stop. A determinate bar keeps
#: whatever count it genuinely reached — see ``ProgressIndicator.finish``.
_ENDED_STATES = frozenset({
    JobState.SUCCEEDED, JobState.COMPLETED_WITH_FAILURES, JobState.FAILED,
    JobState.CANCELLED,
})


def _item_caption(view: SummaryView, state: JobState) -> str:
    if state in _ENDED_STATES:
        return ""
    return view.current_item_label or view.stage or ""


def _summary_status(view: SummaryView) -> str:
    """A one-line status while a run is still going: the last Summary line."""
    return view.lines[-1] if view.lines else ""


# --------------------------------------------------------------------------- #
# Optional main-thread dialog helpers
# --------------------------------------------------------------------------- #
#
# The adapters take their dialogs as callbacks so a test can drive them without a
# single modal window. These three are what a real panel — or the developer harness —
# passes in. Every one of them imports its Tk dialog module *inside* the function, so
# merely importing this module opens nothing, and the adapters keep working on a host
# where no dialog can be shown.


def ask_files(parent: object, title: str = "Add files",
              filetypes: Sequence[tuple[str, str]] = ()) -> tuple[str, ...]:
    """Ask for files. The dialog's filter is convenience; Phase 3 revalidates them."""
    from tkinter import filedialog

    chosen = filedialog.askopenfilenames(
        parent=parent, title=title, filetypes=tuple(filetypes) or [("All files", "*.*")])
    return tuple(chosen or ())


def ask_folder(parent: object, title: str = "Add folder") -> tuple[str, ...]:
    """Ask for one folder root. Returns a tuple so it matches ``choose_folder``."""
    from tkinter import filedialog

    chosen = filedialog.askdirectory(parent=parent, title=title, mustexist=True)
    return (chosen,) if chosen else ()


def import_choice_accepted(outcome: ImportOutcome) -> bool | None:
    """Whether an import outcome settled what the chooser behind it offered.

    ``True`` once the selection was committed, ``False`` once it ended any other way
    (nothing added, declined, cancelled, failed, a conflict, busy, no type ticked,
    closed), ``None`` while it is still running or waiting for a confirmation. A tool
    remembers a dialog's folder only on ``True`` (v0.8.1 file-dialog history), so a
    rejected or declined selection never moves where its dialog opens next.
    """
    status = outcome.status
    if status is OutcomeStatus.COMMITTED:
        return True
    if status in TERMINAL_STATUSES or status in (
            OutcomeStatus.CLOSED, OutcomeStatus.BUSY, OutcomeStatus.NO_TYPES_SELECTED):
        return False
    return None


def ask_confirm(parent: object, title: str, message: str) -> bool:
    """A yes/no confirmation, on the main thread, before anything is committed."""
    from tkinter import messagebox

    return bool(messagebox.askyesno(title=title, message=message, parent=parent))
