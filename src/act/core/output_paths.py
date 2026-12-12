"""Shared output-base, run-reservation, collision and mirroring services.

The layout every tool will use from Phase 4 onward::

    <output base>/<Tool>-Outputs/<Tool>-N/

where the base defaults to ``~/Downloads/Audiobook-Creation-Tool-Outputs``, the
tool parent comes from the one central registry in :data:`TOOL_OUTPUT_PARENTS`,
and ``N`` is the lowest free positive run number.

**Planning is pure; materialisation is explicit.** Every ``plan_*`` function,
the sanitizer and the collision service compute paths and touch nothing. Only
:func:`ensure_output_base` and :func:`reserve_run_directory` create anything,
and they create directories only — never a file, never anything on the source
side. That split is what lets the whole surface be tested in a temporary tree.

Platform-neutral and Tk-free by construction: paths and an effective
configuration snapshot come in, immutable plans and typed errors come out.
Nothing here reads or writes media, spawns a process, or touches the network.

**All six tools consume this module** since v0.6.0 Drop 2 Phase 4. The
pre-Plan-2 route (``act.core.paths.next_output_dir`` /
``act.core.paths.avoid_input_overwrite``) is dormant and called by nothing in the
shipped tree; a test in ``files/tests/test_output_paths.py`` enforces that.
"""

from __future__ import annotations

import errno
import os
import re
import secrets
import stat
import sys
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path, PurePath, PureWindowsPath
from types import MappingProxyType
from typing import Iterable, Mapping, Sequence

from act.core import config, paths

# --------------------------------------------------------------------------- #
# Errors — typed, so a caller can tell a bad base from a bad name
# --------------------------------------------------------------------------- #


class OutputPathError(Exception):
    """Base class. Carries a message written for a person.

    ``detail`` keeps the technical remainder (the underlying OSError, the raw
    value) for the log, so a summary can be shown without a traceback.
    """

    def __init__(self, message: str, detail: str = ""):
        super().__init__(message)
        self.message = message
        self.detail = detail


class OutputBaseError(OutputPathError):
    """The configured output base is unusable and processing must not start."""


class UnknownToolError(OutputPathError):
    """A tool identifier is not in the central registry."""


class ReservationError(OutputPathError):
    """A run directory could not be reserved."""


class UnsafePathError(OutputPathError):
    """A destination would escape its root, overwrite an input, or follow a link."""


# --------------------------------------------------------------------------- #
# The central tool-parent registry
# --------------------------------------------------------------------------- #

#: Tool key -> parent folder under the output base. Derived from the one
#: existing slug registry so a slug is never written down twice; a tool panel
#: must ask for its folder by key rather than building a name itself.
TOOL_OUTPUT_PARENTS: Mapping[str, str] = MappingProxyType(
    {key: f"{slug}-Outputs" for key, slug in paths.TOOL_SLUGS.items()}
)

#: Tool key -> run-directory prefix, i.e. the ``<Tool>`` in ``<Tool>-N``.
TOOL_RUN_PREFIXES: Mapping[str, str] = MappingProxyType(dict(paths.TOOL_SLUGS))


def tool_parent_name(tool_key: str) -> str:
    """The ``<Tool>-Outputs`` folder name for *tool_key*.

    Raises :class:`UnknownToolError` rather than inventing a folder: an
    unrecognised key must never become an unchecked path fragment.
    """
    try:
        return TOOL_OUTPUT_PARENTS[tool_key]
    except (KeyError, TypeError):
        known = ", ".join(sorted(TOOL_OUTPUT_PARENTS))
        raise UnknownToolError(
            f"unknown tool {tool_key!r}; known tools are {known}",
            f"tool_key={tool_key!r}",
        ) from None


def tool_run_prefix(tool_key: str) -> str:
    """The ``<Tool>`` prefix used for that tool's run directories."""
    tool_parent_name(tool_key)  # validates
    return TOOL_RUN_PREFIXES[tool_key]


def tool_parent_dir(base: Path, tool_key: str) -> Path:
    """``<base>/<Tool>-Outputs``. Computed, not created."""
    return Path(base) / tool_parent_name(tool_key)


def destination_hint(tool_key: str, effective=None) -> str:
    """Where this tool's next run will go, for a read-only display.

    Pure: a panel can show this at build time without creating a directory or
    promising a run number that has not been reserved. The run folder appears
    only when a validated operation starts.
    """
    return str(tool_parent_dir(resolve_output_base(effective), tool_key))


# --------------------------------------------------------------------------- #
# Keeping the read-only "Output folder" displays honest
# --------------------------------------------------------------------------- #
#
# A panel reads :func:`destination_hint` once, when it is built, and the launcher
# builds each panel lazily and then reuses it. So a panel that already existed
# when the output base changed went on showing the old location until it was
# rebuilt — the run was always correct, but the application was telling the user
# something untrue. Rather than teach six panels how to recompute a path, each
# registers the variable it already owns and one helper re-points them all.
#
# Registrations are held strongly: the six panels live as long as the process,
# and a Tk variable whose widget has gone raises ``TclError`` on assignment, so a
# dead entry is dropped the first time it is touched.

_HINT_DISPLAYS: list[tuple[str, object]] = []


def register_destination_hint(tool_key: str, variable) -> None:
    """Track a panel's read-only output display so a preference change reaches it.

    *variable* is anything with Tk's ``set``/``get`` pair. The tool key is
    validated immediately, so a typo fails at build time rather than silently
    never refreshing.
    """
    tool_run_prefix(tool_key)  # raises UnknownToolError for an unknown tool
    for known_key, known in _HINT_DISPLAYS:
        if known is variable and known_key == tool_key:
            return
    _HINT_DISPLAYS.append((tool_key, variable))


def refresh_destination_hints(effective=None) -> int:
    """Re-point every live registered display at the current effective base.

    Returns how many were updated. Displays whose widget has been destroyed are
    forgotten rather than raised over — refreshing a label must never be able to
    break the caller that just saved a preference.
    """
    snapshot = config.get_effective() if effective is None else effective
    live: list[tuple[str, object]] = []
    updated = 0
    for tool_key, variable in _HINT_DISPLAYS:
        try:
            variable.set(destination_hint(tool_key, snapshot))
        except Exception:
            continue  # the panel is gone; drop the registration
        live.append((tool_key, variable))
        updated += 1
    _HINT_DISPLAYS[:] = live
    return updated


def forget_destination_hints() -> None:
    """Drop every registration. For tests that build and tear down panels."""
    _HINT_DISPLAYS.clear()


def ensure_tool_parent(tool_key: str, effective=None) -> Path:
    """Create and return ``<base>/<Tool>-Outputs`` for an explicit reveal.

    Used by "Open output folder" so a user always lands somewhere real. It
    creates the base and the tool parent — never a numbered run, which only
    :func:`reserve_run_directory` may do.
    """
    base = ensure_output_base(resolve_output_base(effective))
    parent = tool_parent_dir(base, tool_key)
    try:
        parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OutputBaseError(
            f"the folder for this tool could not be created: {parent}",
            f"{type(exc).__name__}: {exc}",
        ) from exc
    return parent


# --------------------------------------------------------------------------- #
# Output base
# --------------------------------------------------------------------------- #


def resolve_output_base(effective=None) -> Path:
    """The effective output base for an operation, from a config snapshot.

    Pass the snapshot captured at run start so a preference changed mid-run
    cannot move an operation's destination. With no argument the current
    process snapshot is used. Nothing is created here.

    The Phase 1 rules already applied when the snapshot was built: empty means
    ``~/Downloads/Audiobook-Creation-Tool-Outputs``; a custom value had to be
    absolute or ``~``-based; a relative path was rejected; environment
    variables were never expanded. This function does not re-open that.
    """
    snapshot = config.get_effective() if effective is None else effective
    base = Path(snapshot.output.base_directory)
    if not base.is_absolute():
        # Belt and braces: the snapshot should never produce this.
        raise OutputBaseError(
            "the output location is not a full path, so it cannot be used",
            f"resolved to {base!r}",
        )
    return base


def ensure_output_base(base: Path) -> Path:
    """Create the output base if needed and prove it is writable.

    This is a **materialisation** step, called at validated run start — never
    while a panel is being built. Raises :class:`OutputBaseError` with a
    useful message so a caller can refuse to start processing instead of
    failing halfway through.
    """
    base = Path(base)
    if _is_link(base):
        raise UnsafePathError(
            "the output location is a link, which is not used as an output destination",
            f"{base} is a symlink or junction",
        )
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise OutputBaseError(
            f"the output folder could not be created: {base}",
            f"{type(exc).__name__}: {exc}",
        ) from exc
    if not base.is_dir():
        raise OutputBaseError(
            f"the output location is not a folder: {base}", f"{base} exists but is not a directory"
        )
    if not os.access(base, os.W_OK):
        raise OutputBaseError(
            f"the output folder cannot be written to: {base}", "os.access reported no write permission"
        )
    return base


# --------------------------------------------------------------------------- #
# Filename sanitisation
# --------------------------------------------------------------------------- #

#: Characters Windows forbids in a filename, plus both separators.
_FORBIDDEN_CHARS = '<>:"/\\|?*'

#: Device names Windows reserves. Reserved with *any* extension too, so
#: ``CON.txt`` is as unusable as ``CON``.
_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)

#: What an unusable component becomes.
FALLBACK_COMPONENT = "output"

#: Maximum length of a single path component. 255 is the limit on NTFS, APFS
#: and ext4 alike; the extension is preserved and the stem is truncated.
MAX_COMPONENT_LENGTH = 255

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def split_suffix(name: str) -> tuple[str, str]:
    """Split *name* into ``(stem, suffix)`` using the **final** extension only.

    Deliberately not ``Path.suffixes``: audiobook filenames routinely contain
    dots that are not extensions (``Book 1.5 - Extras.m4b``), and treating the
    whole dotted tail as an extension would mangle far more real names than the
    ``.tar.gz`` case it would help. A leading dot is part of the stem, so a
    dotfile keeps its name.
    """
    pure = PurePath(name)
    suffix = pure.suffix
    if not suffix:
        return name, ""
    return name[: len(name) - len(suffix)], suffix


def sanitize_component(
    name: str, *, fallback: str = FALLBACK_COMPONENT, max_length: int = MAX_COMPONENT_LENGTH
) -> str:
    """Turn *name* into one safe path component, valid on Windows and macOS.

    A **single component** is expected. Anything that looks like a path is
    reduced to its last element rather than being accepted silently, so a
    caller cannot smuggle ``../..`` or ``C:\\Windows`` through a "filename"
    argument.

    Applied in order: separators dropped to the last element; control
    characters and forbidden characters replaced; Unicode normalised to NFC;
    trailing dots and spaces stripped (Windows silently drops them, which would
    otherwise turn two distinct names into one file); ``.``/``..``/blank
    replaced with *fallback*; a reserved device name (with or without an
    extension) given a safe prefix; and finally the stem truncated so the whole
    component fits *max_length* with its extension intact.
    """
    text = "" if name is None else str(name)

    # Never accept a path where a component belongs.
    text = text.replace("\\", "/")
    if "/" in text:
        text = text.rsplit("/", 1)[-1]

    text = unicodedata.normalize("NFC", text)
    text = _CONTROL_CHARS.sub("", text)
    text = "".join("_" if ch in _FORBIDDEN_CHARS else ch for ch in text)
    # Windows strips these on write, so two "different" names would land on one
    # file. Strip them here, deterministically, instead.
    text = text.rstrip(" .")
    text = text.strip()

    if text in ("", ".", ".."):
        text = fallback

    stem, suffix = split_suffix(text)
    if stem.upper() in _RESERVED_NAMES:
        stem = f"_{stem}"
        text = stem + suffix

    if len(text) > max_length:
        keep = max(1, max_length - len(suffix))
        stem = stem[:keep].rstrip(" .") or fallback
        text = stem + suffix
        if len(text) > max_length:          # a pathological suffix
            text = text[:max_length]

    return text or fallback


def sanitize_relative(relative: PurePath | str, *, fallback: str = FALLBACK_COMPONENT) -> PurePath:
    """Sanitise every component of a relative path, refusing to escape.

    Raises :class:`UnsafePathError` for an absolute path or any ``..`` element
    — a mirrored relative path must stay inside its root, and silently
    rewriting a traversal attempt would hide a real problem.

    Foreign Windows syntax is rejected too, on every platform. ``C:/Windows``
    parses as a harmless two-part relative path under POSIX rules, so a path
    that names a drive, a UNC share or a device would otherwise be *mirrored*
    into a literal ``C:`` folder rather than refused. The host OS cannot decide
    this — the text is read a second time with Windows rules, explicitly.
    """
    text = str(relative)
    windows = PureWindowsPath(text)
    if windows.is_absolute() or windows.drive or windows.root:
        raise UnsafePathError(
            "a source path outside the chosen folder cannot be mirrored",
            f"absolute relative path: {relative!r}",
        )
    pure = PurePath(text.replace("\\", "/"))
    if pure.is_absolute() or (pure.drive or pure.root):
        raise UnsafePathError(
            "a source path outside the chosen folder cannot be mirrored",
            f"absolute relative path: {relative!r}",
        )
    parts: list[str] = []
    for part in pure.parts:
        if part == "..":
            raise UnsafePathError(
                "a source path outside the chosen folder cannot be mirrored",
                f"'..' traversal in {relative!r}",
            )
        if part in ("", "."):
            continue
        parts.append(sanitize_component(part, fallback=fallback))
    return PurePath(*parts) if parts else PurePath()


# --------------------------------------------------------------------------- #
# Link and containment safety
# --------------------------------------------------------------------------- #


def _is_link(path: Path) -> bool:
    """True for a symlink, a Windows junction, or any other reparse point."""
    try:
        if path.is_symlink():
            return True
    except OSError:
        return False
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", None)
    if reparse is None:
        return False
    try:
        attributes = os.lstat(path).st_file_attributes  # Windows only
    except (OSError, AttributeError):
        return False
    return bool(attributes & reparse)


def assert_no_link_in(root: Path, candidate: Path) -> None:
    """Refuse if any existing component from *root* to *candidate* is a link.

    A destination is never established through a link: a junction inside the
    run directory could otherwise redirect a write anywhere on the machine.
    Components that do not exist yet cannot be links, so they are skipped.
    """
    root = Path(root)
    candidate = Path(candidate)
    if _is_link(root):
        raise UnsafePathError(
            "the output folder is a link, which is not used as an output destination",
            f"{root} is a symlink or junction",
        )
    try:
        relative = candidate.relative_to(root)
    except ValueError:
        relative = None
    if relative is None:
        return
    walked = root
    for part in relative.parts:
        walked = walked / part
        if not walked.exists() and not walked.is_symlink():
            continue
        if _is_link(walked):
            raise UnsafePathError(
                "part of the output path is a link, which is not followed",
                f"{walked} is a symlink or junction",
            )


def _normalise(path: Path) -> Path:
    """Absolute, symlink-resolved where possible, working-directory-independent."""
    try:
        return Path(path).resolve()
    except OSError:
        return Path(os.path.abspath(str(path)))


def assert_contained(root: Path, candidate: Path) -> Path:
    """Prove *candidate* stays inside *root*; return the normalised destination.

    Handles destinations that do not exist yet: the path is normalised without
    requiring it to be present, so an unresolved child is checked rather than
    assumed safe. Comparison is case-insensitive on a case-insensitive
    filesystem, matching what the OS would actually do.
    """
    root_n = _normalise(root)
    cand_n = _normalise(candidate)
    if not _within(root_n, cand_n):
        raise UnsafePathError(
            "the destination would be written outside the chosen output folder",
            f"{cand_n} is not inside {root_n}",
        )
    assert_no_link_in(Path(root), Path(candidate))
    return cand_n


def _within(root: Path, candidate: Path) -> bool:
    if candidate == root:
        return False  # the root itself is not a destination
    root_parts = _case_parts(root)
    cand_parts = _case_parts(candidate)
    return cand_parts[: len(root_parts)] == root_parts


def _case_parts(path: Path) -> tuple[str, ...]:
    parts = path.parts
    return tuple(p.casefold() for p in parts) if _CASE_INSENSITIVE_FS else parts


#: Windows and macOS both default to case-insensitive filesystems.
_CASE_INSENSITIVE_FS = os.name == "nt" or sys.platform == "darwin"


def _input_key(path: Path) -> tuple[str, Path]:
    """The one comparison key for "is this one of the inputs?", and the normalised path it came from.

    Case-folded on every platform, deliberately: erring toward a refusal is the safe side of an overwrite.
    """
    normalised = _normalise(Path(path))
    return str(normalised).casefold(), normalised


def _refuse_input(normalised_input: Path) -> UnsafePathError:
    return UnsafePathError(
        "an output would overwrite one of the files being read",
        f"destination equals input {normalised_input}",
    )


def assert_not_input(destination: Path, inputs: Iterable[Path]) -> None:
    """Refuse a destination that is one of the operation's own input files.

    One-shot: every input is normalised again on every call. A caller checking many destinations against the same
    inputs builds an :class:`InputIndex` once instead (v0.8.2: the MP3 planner did this per track and spent 20 minutes
    on 2,341 tracks).
    """
    dest_key, _ = _input_key(destination)
    for source in inputs:
        key, src_n = _input_key(source)
        if key == dest_key:
            raise _refuse_input(src_n)


class InputIndex:
    """Every input of ONE operation, normalised once, for :func:`assert_not_input`-identical checks (v0.8.2).

    Built from the operation's own inputs when it is planned and dropped with the plan: never global, never reused by
    another operation, never kept across a run. It is a snapshot of what each input resolved to at that moment, used to
    refuse a planned destination that names an input; it grants nothing at write time, where the existing fresh checks
    (containment, links, no-replace publication) still run.

    Same key as the one-shot guard (:func:`_input_key`: resolved where possible, ``abspath`` on ``OSError``,
    case-folded on every platform) and the same refusal, naming the first input in the given order with that key.
    Every input is normalised, duplicates included, so a bad path among them surfaces exactly as before.

    *checkpoint* (optional) is called before each input is normalised, so a cancellation can stop a long build.
    """

    __slots__ = ("_inputs", "_count")

    def __init__(self, inputs: Iterable[Path], *, checkpoint=None) -> None:
        found: dict[str, Path] = {}
        count = 0
        for source in inputs:
            if checkpoint is not None:
                checkpoint()
            key, normalised = _input_key(source)
            found.setdefault(key, normalised)
            count += 1
        self._inputs = found
        self._count = count

    @property
    def input_count(self) -> int:
        """How many inputs were indexed, repeats included."""
        return self._count

    def __len__(self) -> int:
        """How many distinct inputs (by key) the index holds."""
        return len(self._inputs)

    def assert_not_input(self, destination: Path) -> None:
        """:func:`assert_not_input` for this operation's inputs, by one lookup."""
        key, _ = _input_key(destination)
        found = self._inputs.get(key)
        if found is not None:
            raise _refuse_input(found)


def assert_outside_source_trees(destination: Path, source_roots: Iterable[Path]) -> None:
    """Refuse a destination that lands inside one of the declared source trees.

    Default operations are copy-based and write only under the reserved run
    directory. Writing into a source tree is reserved for the two explicit,
    separately confirmed exceptions (Cover source-side mode and the M4B Maker
    custom destination), which are not implemented here.
    """
    dest_n = _normalise(destination)
    for root in source_roots:
        root_n = _normalise(Path(root))
        if dest_n == root_n or _within(root_n, dest_n):
            raise UnsafePathError(
                "an output would be written inside the folder it is reading from",
                f"{dest_n} is inside source tree {root_n}",
            )


# --------------------------------------------------------------------------- #
# Collision numbering
# --------------------------------------------------------------------------- #

#: Cap on the collision search. A run that needs more than this has something
#: structurally wrong, and an unbounded loop would hang the worker.
MAX_COLLISION_ATTEMPTS = 10_000


def numbered_variant(name: str, index: int) -> str:
    """``stem-1.ext``, ``stem-2.ext``, … — the plan's exact collision format."""
    stem, suffix = split_suffix(name)
    return f"{stem}-{index}{suffix}"


class DestinationPlanner:
    """Per-batch collision tracker: one instance per run, never shared globally.

    Combines two sources of truth — what already exists on disk and what this
    batch has already *planned* — so two proposed outputs cannot select the
    same destination before either file exists. Separate batches get separate
    trackers, so results never depend on test order or on an earlier run.

    Comparison is **case-insensitive on every platform**, deliberately. Windows
    and macOS are case-insensitive by default, so ``Book.m4b`` and ``book.m4b``
    are one file there; matching that everywhere keeps a plan identical across
    platforms and errs toward an extra ``-1`` rather than toward an overwrite.

    Not thread-safe by itself: a plan is built on one thread and then handed to
    a worker, which is the pattern every tool already uses for its job snapshot.

    A numbered search **resumes** where the previous search of the same
    sequence ended (v0.8.2 Checkpoint 3). Before, every call started again at
    ``-1``, so k outputs sharing one name cost k(k+1)/2 candidates (2,341
    identical TTS titles: 23.8 s). Every index skipped was found taken or
    occupied by this planner during this planning operation, and a taken name
    stays taken, so on an unchanging folder the names are exactly the ones a
    restarted search finds. A name that is freed on disk while planning is not
    offered again (only ever a later number; publication is no-clobber in any
    case); every index not yet tried is still checked on disk when it is tried.
    """

    def __init__(self, root: Path, *, check_filesystem: bool = True):
        self.root = Path(root)
        self._check_filesystem = check_filesystem
        self._taken: set[str] = set()
        #: (kind, directory, sanitised name, first index) -> the first index not yet found taken or occupied.
        #: Per instance, so per planning operation; never shared or kept.
        self._resume: dict[tuple[str, str, str, int], int] = {}

    @staticmethod
    def _key(path: Path) -> str:
        return str(path).casefold()

    def _is_free(self, candidate: Path) -> bool:
        if self._key(candidate) in self._taken:
            return False
        if self._check_filesystem:
            # lexists, not exists: a broken symlink still occupies the name.
            if candidate.exists() or candidate.is_symlink():
                return False
        return True

    def _first_free(self, kind: str, directory: Path, safe_name: str, first: int, variant) -> Path | None:
        """Reserve the first free ``variant(index)`` from *first* on, resuming this sequence's last search.

        The sequence is keyed by the exact text of the folder and the name, so two spellings that collide
        case-insensitively keep separate resume points; each skips only indices it has itself found unavailable,
        which stay unavailable. Returns ``None`` when the bound is reached (the caller raises its own refusal).
        """
        key = (kind, str(directory), safe_name, first)
        for index in range(self._resume.get(key, first), MAX_COLLISION_ATTEMPTS + 1):
            candidate = directory / variant(index)
            if self._is_free(candidate):
                self._taken.add(self._key(candidate))
                self._resume[key] = index + 1
                return candidate
        self._resume[key] = MAX_COLLISION_ATTEMPTS + 1
        return None

    def plan(
        self, name: str, *, subdir: PurePath | str | None = None, start_index: int = 0
    ) -> Path:
        """Reserve the next free destination for *name* under an optional subdir.

        The requested (sanitised) name is tried first; on conflict the plan's
        ``stem-1.ext`` / ``stem-2.ext`` sequence is used. Returns the planned
        path and records it — **no file or directory is created**.

        ``start_index=1`` skips the unnumbered name and begins at ``stem-1.ext``.
        Cover Image's source-side mode needs that: beside a source, the
        unnumbered name *is* the source, so offering it would mean proposing to
        overwrite the very file being read.
        """
        safe_name = sanitize_component(name)
        directory = self.root
        if subdir is not None:
            relative = sanitize_relative(subdir)
            if relative.parts:
                directory = self.root / relative
        assert_contained(self.root, directory / safe_name)

        if start_index <= 0:
            candidate = directory / safe_name
            if self._is_free(candidate):
                self._taken.add(self._key(candidate))
                return candidate

        candidate = self._first_free("file", directory, safe_name, max(1, start_index),
                                     lambda index: numbered_variant(safe_name, index))
        if candidate is not None:
            return candidate

        raise ReservationError(
            f"no free name could be found for {safe_name!r} after "
            f"{MAX_COLLISION_ATTEMPTS} attempts",
            f"directory={directory}",
        )

    def plan_directory(self, name: str, *, subdir: PurePath | str | None = None) -> Path:
        """Reserve the next free **directory** name under an optional subdir.

        The one generic extension the multi-book MP3 redesign needed (v0.6.3
        focused MP3 plan, Phase 5): a run that gives every Book its own subfolder
        has to keep two Books called *Dune* apart with the same authority that
        keeps two files apart. So this shares :meth:`plan`'s sanitiser, its
        case-insensitive taken-set and its filesystem check, and differs in one
        respect only: a directory has no extension, so a conflict is numbered
        ``name-1`` / ``name-2`` on the whole name rather than on a stem.

        Returns the planned path and records it — **no directory is created**.
        A name reserved here is also unavailable to :meth:`plan`, and vice
        versa, because a file and a folder cannot share a name either.
        """
        safe_name = sanitize_component(name)
        directory = self.root
        if subdir is not None:
            relative = sanitize_relative(subdir)
            if relative.parts:
                directory = self.root / relative
        assert_contained(self.root, directory / safe_name)

        candidate = directory / safe_name
        if self._is_free(candidate):
            self._taken.add(self._key(candidate))
            return candidate
        candidate = self._first_free("folder", directory, safe_name, 1, lambda index: f"{safe_name}-{index}")
        if candidate is not None:
            return candidate
        raise ReservationError(
            f"no free folder name could be found for {safe_name!r} after "
            f"{MAX_COLLISION_ATTEMPTS} attempts",
            f"directory={directory}",
        )

    @property
    def planned_count(self) -> int:
        return len(self._taken)


# --------------------------------------------------------------------------- #
# Run reservation — the materialisation boundary
# --------------------------------------------------------------------------- #

#: Cap on the run-number search, so a wedged directory cannot spin forever.
MAX_RUN_ATTEMPTS = 10_000


@dataclass(frozen=True)
class RunReservation:
    """An immutable record of one reserved run directory.

    Captured at validated run start and handed to the worker, so a preference
    changed mid-run cannot move an operation that is already going.
    """

    tool_key: str
    base_directory: Path
    tool_directory: Path
    run_directory: Path
    run_number: int
    #: The effective configuration snapshot this run was planned against.
    config_snapshot: object = field(repr=False, default=None)

    def planner(self, **kwargs) -> DestinationPlanner:
        """A collision tracker scoped to this run directory."""
        return DestinationPlanner(self.run_directory, **kwargs)


def reserve_run_directory(
    tool_key: str,
    *,
    effective=None,
    base: Path | None = None,
    max_attempts: int = MAX_RUN_ATTEMPTS,
) -> RunReservation:
    """Atomically reserve ``<base>/<Tool>-Outputs/<Tool>-N`` at run start.

    ``mkdir`` without ``exist_ok`` is the correctness boundary: it either
    creates the directory or raises ``FileExistsError``, so two concurrent
    reservations can never claim the same number. There is deliberately **no**
    "does it exist?" check before the create — that would be exactly the
    check-then-create race this has to avoid.

    Creates only the base, the tool parent and the run directory. Creates no
    file, and never touches anything on the source side.
    """
    prefix = tool_run_prefix(tool_key)          # validates the key first
    snapshot = config.get_effective() if effective is None else effective
    base_dir = Path(base) if base is not None else resolve_output_base(snapshot)

    base_dir = ensure_output_base(base_dir)
    tool_dir = tool_parent_dir(base_dir, tool_key)
    try:
        tool_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ReservationError(
            f"the folder for this tool could not be created: {tool_dir}",
            f"{type(exc).__name__}: {exc}",
        ) from exc

    last_error = ""
    for number in range(1, max_attempts + 1):
        candidate = tool_dir / f"{prefix}-{number}"
        try:
            candidate.mkdir()                    # atomic: exclusive by contract
        except FileExistsError:
            continue                             # someone else has this number
        except OSError as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            raise ReservationError(
                f"the output folder could not be created: {candidate}", last_error
            ) from exc
        return RunReservation(
            tool_key=tool_key,
            base_directory=base_dir,
            tool_directory=tool_dir,
            run_directory=candidate,
            run_number=number,
            config_snapshot=snapshot,
        )

    raise ReservationError(
        f"no free run folder was available under {tool_dir} after {max_attempts} attempts",
        f"tried {prefix}-1 .. {prefix}-{max_attempts}",
    )


def release_if_empty(reservation: RunReservation) -> bool:
    """Remove a reserved run directory **only** if it is still empty.

    For the case where validation or cancellation ends a run before anything
    was written. Best-effort and deliberately timid: a directory with any
    content in it is never removed, and a failure is reported as ``False``
    rather than raised.
    """
    return _rmdir_if_empty(Path(reservation.run_directory))


def _rmdir_if_empty(directory: Path) -> bool:
    try:
        if not directory.is_dir() or _is_link(directory):
            return False
        if any(directory.iterdir()):
            return False
        directory.rmdir()
        return True
    except OSError:
        return False


def is_tool_run_directory(directory: Path | None, tool_key: str) -> bool:
    """``True`` only for a path shaped ``<...>/<Tool>-Outputs/<Tool>-N`` for *tool_key* (what
    :func:`reserve_run_directory` makes). A shape check; it touches nothing."""
    if directory is None:
        return False
    directory = Path(directory)
    prefix = f"{tool_run_prefix(tool_key)}-"
    return (directory.parent.name == tool_parent_name(tool_key) and directory.name.startswith(prefix)
            and directory.name[len(prefix):].isdigit())


def release_run_directory_if_empty(run_directory: Path | None, tool_key: str) -> bool:
    """v0.8.2 application closeout (C): remove a settled run's own folder when nothing was written into it.

    Only *tool_key*'s ``<Tool>-Outputs/<Tool>-N`` shape (:func:`is_tool_run_directory`), never a link, only while
    empty (:func:`release_if_empty`'s rules). The caller decides that no Retry Failed can use the folder any more.
    Never raises; ``True`` when the folder was removed."""
    try:
        if not is_tool_run_directory(run_directory, tool_key):
            return False
    except OutputPathError:
        return False
    return _rmdir_if_empty(Path(run_directory))


def reveal_target(run_directory: Path | None, tool_key: str, effective=None) -> Path:
    """What Open Output Folder shows: the run's own folder while it exists, else this tool's parent folder (a failed
    or cancelled run's empty folder may have been released, see :class:`SettledRunFolder`)."""
    if run_directory is not None and Path(run_directory).is_dir():
        return Path(run_directory)
    return ensure_tool_parent(tool_key, effective)


def _start_daemon(target, name: str):
    import threading
    return threading.Thread(target=target, name=name, daemon=True)


class SettledRunFolder:
    """v0.8.2 application closeout (C): a failed or cancelled run's **empty** run folder is given back.

    A tool panel tells this object when a run settles. A run with nothing Retry Failed could still use has its folder
    released at once if it is empty; a run that keeps a retryable failure keeps its folder (Retry Failed writes its
    planned outputs there) until a fresh run replaces it or the panel closes, and is released then if still empty.
    Only this tool's own ``<Tool>-Outputs/<Tool>-N`` folder, never a link, never one with anything in it
    (:func:`release_if_empty`'s rules): partial outputs, prior runs and user files are never touched. The removal runs
    on a short-lived thread from *thread_factory* (``factory(target, name)`` returning something with ``start()``), so
    slow storage never holds the Tk thread.
    """

    __slots__ = ("_tool_key", "_kept", "_factory", "_count")

    def __init__(self, tool_key: str, *, thread_factory=None) -> None:
        tool_run_prefix(tool_key)  # validates
        self._tool_key = tool_key
        self._kept: Path | None = None
        self._factory = thread_factory or _start_daemon
        self._count = 0

    @property
    def kept(self) -> Path | None:
        """The folder kept for Retry Failed, if any."""
        return self._kept

    def settled(self, run_directory: Path | None, *, keep_for_retry: bool) -> None:
        """A run in *run_directory* settled. Keep it for Retry Failed, or release it now if empty."""
        if run_directory is None:
            return
        run_directory = Path(run_directory)
        if keep_for_retry:
            if self._kept is not None and self._kept != run_directory:
                self._release(self._kept)
            self._kept = run_directory
            return
        if self._kept == run_directory:
            self._kept = None
        self._release(run_directory)

    def superseded(self, next_run_directory: Path | None = None) -> None:
        """A fresh run (not a retry) is starting, or the panel is closing: Retry Failed can no longer use the kept
        folder, so it is released if it is still empty."""
        kept, self._kept = self._kept, None
        if kept is not None and (next_run_directory is None or Path(next_run_directory) != kept):
            self._release(kept)

    close = superseded

    def _release(self, directory: Path) -> None:
        if not is_tool_run_directory(directory, self._tool_key):
            return
        self._count += 1
        try:
            self._factory(lambda: release_run_directory_if_empty(directory, self._tool_key),
                          f"{self._tool_key}-release-run-{self._count}").start()
        except Exception:  # noqa: BLE001 - an empty folder left behind is harmless; a failed ending is not
            pass


# --------------------------------------------------------------------------- #
# Pure path planning
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PlannedOutput:
    """One source file and the destination chosen for it. Nothing created."""

    source: Path
    destination: Path
    #: Destination path relative to the plan root, for display and logging.
    relative: PurePath


@dataclass(frozen=True)
class OutputPlan:
    """An immutable batch plan. Building one creates no directory or file."""

    root: Path
    items: tuple[PlannedOutput, ...]

    def __len__(self) -> int:
        return len(self.items)

    @property
    def destinations(self) -> tuple[Path, ...]:
        return tuple(item.destination for item in self.items)

    def directories(self) -> tuple[Path, ...]:
        """Every directory a caller would need to create to write this plan."""
        seen: list[Path] = []
        for item in self.items:
            parent = item.destination.parent
            if parent not in seen:
                seen.append(parent)
        return tuple(seen)


def _finish(root: Path, pairs: Sequence[tuple[Path, Path]]) -> OutputPlan:
    items = tuple(
        PlannedOutput(source=src, destination=dest, relative=PurePath(dest.relative_to(root)))
        for src, dest in pairs
    )
    return OutputPlan(root=Path(root), items=items)


def plan_flat(
    root: Path,
    sources: Iterable[Path],
    *,
    planner: DestinationPlanner | None = None,
    rename=None,
) -> OutputPlan:
    """Individually selected files land directly in the run directory.

    Their parent trees are **not** recreated — Decision 31A. Same-named files
    from different folders are separated by collision numbering
    (``Book.m4b``, ``Book-1.m4b``, …), in the order given, deterministically.

    ``rename`` optionally maps a source to the output filename it should use
    (a tool that changes extension, for example); the result is sanitised and
    collision-checked exactly like any other name.
    """
    tracker = planner if planner is not None else DestinationPlanner(root)
    pairs: list[tuple[Path, Path]] = []
    for source in sources:
        source = Path(source)
        name = rename(source) if rename is not None else source.name
        pairs.append((source, tracker.plan(name)))
    return _finish(root, pairs)


def plan_mirrored(
    root: Path,
    sources: Iterable[Path],
    source_root: Path,
    *,
    planner: DestinationPlanner | None = None,
    rename=None,
) -> OutputPlan:
    """One folder-import root: mirror each source's relative parent path.

    ``<run>/<relative parent>/<name>`` — so ``Books/Series A/ch1.mp3`` under
    root ``Books`` becomes ``<run>/Series A/ch1.mp3``, and same-stem files in
    different subfolders never collide because their folders differ.

    A source that is not inside *source_root* raises :class:`UnsafePathError`
    rather than being silently flattened into the run directory.
    """
    tracker = planner if planner is not None else DestinationPlanner(root)
    source_root_n = _normalise(Path(source_root))
    pairs: list[tuple[Path, Path]] = []
    for source in sources:
        source = Path(source)
        relative_parent = _relative_parent(source, source_root_n)
        name = rename(source) if rename is not None else source.name
        pairs.append((source, tracker.plan(name, subdir=relative_parent)))
    return _finish(root, pairs)


def plan_multi_root(
    root: Path,
    grouped: Sequence[tuple[Path, Sequence[Path]]],
    *,
    planner: DestinationPlanner | None = None,
    rename=None,
) -> OutputPlan:
    """Several folder-import roots: one collision-safe container per root.

    ``<run>/<root name>/<relative parent>/<name>``. Two roots whose final
    folder name is the same (``D:/A/Books`` and ``E:/B/Books``) get ``Books``
    and ``Books-1``, in the order supplied, so one root's tree can never be
    merged into another's.
    """
    tracker = planner if planner is not None else DestinationPlanner(root)
    labels = DestinationPlanner(root, check_filesystem=False)
    pairs: list[tuple[Path, Path]] = []
    for source_root, sources in grouped:
        source_root = Path(source_root)
        label = labels.plan(source_root.name or FALLBACK_COMPONENT).name
        source_root_n = _normalise(source_root)
        for source in sources:
            source = Path(source)
            relative_parent = _relative_parent(source, source_root_n)
            subdir = PurePath(label) / relative_parent if relative_parent.parts else PurePath(label)
            name = rename(source) if rename is not None else source.name
            pairs.append((source, tracker.plan(name, subdir=subdir)))
    return _finish(root, pairs)


def _relative_parent(source: Path, source_root_n: Path) -> PurePath:
    """The sanitised relative parent of *source* inside its declared root."""
    source_n = _normalise(source)
    try:
        relative = source_n.relative_to(source_root_n)
    except ValueError:
        raise UnsafePathError(
            "a selected file is not inside the folder it was imported from",
            f"{source_n} is not under {source_root_n}",
        ) from None
    return sanitize_relative(PurePath(relative).parent)


# --------------------------------------------------------------------------- #
# The two approved exception roots (v0.6.0 Drop 2 Phase 5)
# --------------------------------------------------------------------------- #
#
# Decision 10A allows exactly two departures from "everything lands in the
# reserved run": Cover Image writing beside its sources, and the M4B Maker
# writing straight into a directory the user picked. Both are opt-in, both are
# expressed here rather than inside a panel, and neither weakens the normal
# reserved-run rules — assert_no_link_in, assert_not_input and the collision
# service apply exactly as they do everywhere else.

#: Prefix for plan-owned temporary siblings. Distinctive on purpose: cleanup
#: must be able to tell its own artifact from a user's file at a glance.
TEMP_SIBLING_PREFIX = ".act-tmp-"


class SourceSidePlanner:
    """Numbered copies beside each source, tracked per source directory.

    One :class:`DestinationPlanner` per parent directory, so two sources in
    different folders never share a collision sequence — and two sources in the
    *same* folder do. Numbering starts at ``stem-1.ext`` because the unnumbered
    name is the source itself.
    """

    def __init__(self, *, check_filesystem: bool = True):
        self._check_filesystem = check_filesystem
        self._by_directory: dict[str, DestinationPlanner] = {}

    def _planner_for(self, directory: Path) -> DestinationPlanner:
        key = str(_normalise(directory)).casefold()
        planner = self._by_directory.get(key)
        if planner is None:
            planner = DestinationPlanner(directory, check_filesystem=self._check_filesystem)
            self._by_directory[key] = planner
        return planner

    def plan_beside(self, source: Path, *, name: str | None = None) -> Path:
        """The next free ``stem-N.ext`` beside *source*. Creates nothing.

        ``name`` overrides the filename when the writer will produce a
        different extension than the source carries.
        """
        source = Path(source)
        planned = self._planner_for(source.parent).plan(
            name or source.name, start_index=1
        )
        if _normalise(planned) == _normalise(source):
            # Unreachable while start_index=1, but a silent overwrite is the one
            # outcome this whole class exists to prevent, so assert it.
            raise UnsafePathError(
                "a numbered copy would have replaced its own source",
                f"planned {planned} for source {source}",
            )
        return planned

    @property
    def directory_count(self) -> int:
        return len(self._by_directory)


def temporary_sibling(source: Path, *, suffix: str | None = None) -> Path:
    """Create a unique, empty, plan-owned temporary file beside *source*.

    Beside it deliberately: an atomic replacement requires the temporary file
    and its target to share a filesystem, which a system temp directory cannot
    guarantee. ``mkstemp`` supplies uniqueness atomically, so the name can
    collide with neither the source, another planned temporary, nor an
    unrelated existing file.

    The caller owns the returned path and must remove it if the operation does
    not reach its replacement boundary.

    On macOS and Linux (v0.8.x P1B) the file is created the way ``mkstemp``
    creates one -- a new random name, exclusively, never through a link -- but
    with mode 0o666, so the user's umask decides its permissions as for any new
    file. ``mkstemp``'s 0o600 is for private scratch; this file becomes the
    output, and every Converter MP3 was readable by its owner only (measured on
    macOS 27). Windows is unchanged.
    """
    source = Path(source)
    directory = source.parent
    if not directory.is_dir():
        raise UnsafePathError(
            "the folder holding this image is not available",
            f"{directory} is not a directory",
        )
    if _is_link(directory):
        raise UnsafePathError(
            "the folder holding this image is a link, which is not written through",
            f"{directory} is a symlink or junction",
        )
    prefix = f"{TEMP_SIBLING_PREFIX}{source.stem}-"
    suffix = suffix if suffix is not None else source.suffix
    try:
        if os.name == "nt":
            handle, name = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=str(directory))
        else:
            handle, name = _create_for_the_user(directory, prefix, suffix)
    except OSError as exc:
        raise OutputPathError(
            f"a temporary file could not be created next to {source.name}",
            f"{type(exc).__name__}: {exc}",
        ) from exc
    os.close(handle)
    return Path(name)


def _create_for_the_user(directory: Path, prefix: str, suffix: str) -> tuple[int, str]:
    """POSIX: a new, exclusively created file with a random name, opened with mode 0o666 (the umask applies)."""
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    for _attempt in range(100):
        name = os.path.join(str(directory), f"{prefix}{secrets.token_hex(5)}{suffix}")
        try:
            return os.open(name, flags, 0o666), name
        except FileExistsError:
            continue
    raise FileExistsError(errno.EEXIST, "no free temporary name after 100 attempts", str(directory))


def discard_temporary(path) -> bool:
    """Remove a plan-owned temporary sibling. Never touches anything else.

    Refuses any path that does not carry :data:`TEMP_SIBLING_PREFIX`, so a
    cleanup path can never be talked into deleting a user's file.
    """
    if path is None:
        return False
    path = Path(path)
    if not path.name.startswith(TEMP_SIBLING_PREFIX):
        raise UnsafePathError(
            "refusing to remove a file that is not a temporary artifact",
            f"{path} does not carry the temporary prefix",
        )
    try:
        if _is_link(path):
            return False
        path.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def atomic_replace(temporary: Path, target: Path) -> None:
    """Install *temporary* over *target* in one same-filesystem operation.

    ``os.replace`` is atomic on both Windows and POSIX, so there is never a
    moment where the target is missing. Deliberately **not** a delete-then-
    rename: that leaves a window where a crash loses the original outright.
    """
    temporary, target = Path(temporary), Path(target)
    if not temporary.name.startswith(TEMP_SIBLING_PREFIX):
        raise UnsafePathError(
            "only a plan-owned temporary file may be installed over a source",
            f"{temporary} does not carry the temporary prefix",
        )
    if _is_link(target):
        raise UnsafePathError(
            "the target is a link, which is not replaced",
            f"{target} is a symlink or junction",
        )
    if os.name != "nt":
        _carry_permissions(target, temporary)
    try:
        os.replace(temporary, target)
    except OSError as exc:
        raise OutputPathError(
            f"{target.name} could not be replaced",
            f"{type(exc).__name__}: {exc}",
        ) from exc


def _carry_permissions(target: Path, temporary: Path) -> None:
    """POSIX (v0.8.x P1B): a file replaced in place keeps its permission bits, as an edit in place would. With no file
    there yet, the new file keeps the umask's mode. Best effort: a refusal leaves the replacement itself unaffected."""
    try:
        mode = stat.S_IMODE(os.stat(target, follow_symlinks=False).st_mode)
        os.chmod(temporary, mode)
    except OSError:
        pass


class DestinationOccupied(OutputPathError):
    """A new output's name was taken when it came to be published. Nothing was replaced."""


def move_without_replacing(source, destination) -> None:
    """Give *source* the name *destination* by one operation that itself refuses a name that is taken.

    The primitive under :func:`publish_new`, for writers that have already proved *source* is theirs some other way
    (a staged file inside its own run's private work area: the MP3 Tool and the M4B Maker and Metadata Editor, v0.7.2
    Phase 9 remote review R9-03). A taken name raises :class:`FileExistsError` and the file there is not touched;
    every other failure is the operating system's own :class:`OSError`, ``errno`` intact, so a caller can still tell a
    move to another volume (``EXDEV``) from the rest. Never a look followed by a move.

    * Windows: ``os.rename`` is ``MoveFileExW`` without ``MOVEFILE_REPLACE_EXISTING``: it fails when the name exists
      and never copies.
    * macOS (v0.8.x P1B, MAC-017): ``renamex_np(RENAME_EXCL)`` first, one rename the kernel itself refuses when the
      name is taken (``EEXIST``), leaving no second name behind. A filesystem that does not offer it answers ``ENOTSUP``
      and the hard link below is tried instead.
    * Elsewhere, and on a Mac whose filesystem has no exclusive rename, ``os.rename`` replaces silently, so ``os.link``
      makes the name (it fails when the name exists) and the old name is then removed. If that removal fails the move
      has still happened: the old name is only a second name for the same file.
    * A filesystem with neither (exFAT and FAT: measured on macOS 27, both answer ``ENOTSUP``) raises that
      ``OSError``. There is deliberately no fallback to a look followed by a move.
    """
    if os.name == "nt":
        os.rename(source, destination)
        return
    if sys.platform == "darwin" and _rename_exclusive(source, destination):
        return
    os.link(source, destination)
    try:
        os.unlink(source)
    except OSError:
        pass


#: ``<stdio.h>``: rename only if the destination does not exist (macOS 10.12 and later).
RENAME_EXCL = 0x00000004
_renamex_np = None


def _rename_exclusive(source, destination) -> bool:
    """``renamex_np(source, destination, RENAME_EXCL)``. True when it renamed. False only when this filesystem (or
    this system) does not offer it, so the caller can try a hard link; every other failure is raised as the kernel's
    own ``OSError`` -- ``FileExistsError`` when the name is taken, ``errno`` intact otherwise."""
    global _renamex_np
    if _renamex_np is None:
        try:
            import ctypes

            function = ctypes.CDLL(None, use_errno=True).renamex_np
            function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
            function.restype = ctypes.c_int
            _renamex_np = function
        except (OSError, AttributeError):
            _renamex_np = False
    if _renamex_np is False:
        return False
    import ctypes

    if _renamex_np(os.fsencode(source), os.fsencode(destination), RENAME_EXCL) == 0:
        return True
    number = ctypes.get_errno()
    if number in (errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", errno.ENOTSUP)):
        return False
    raise OSError(number, os.strerror(number), os.fspath(source), None, os.fspath(destination))


def publish_new(temporary: Path, destination: Path) -> None:
    """Give a plan-owned temporary file a **new** name, by one operation that itself refuses a name that is taken.

    For an output that must not replace anything: the name was planned as free, and if a file has taken it since, that
    file stays exactly as it is and :class:`DestinationOccupied` is raised (v0.7.2 Phase 9, review finding P9-05).
    :func:`atomic_replace` is the other operation and stays what it was: the deliberate, confirmed replacement of a
    file in place. Which of the two a writer means is chosen where it publishes, never inferred here.

    A look followed by a move is not this. Between ``exists()`` and ``os.replace`` another writer can create the name,
    and the move then replaces what it wrote; the Converter published that way until this phase. Here the refusal is
    the operation's own:

    * Windows: ``os.rename`` is ``MoveFileExW`` without ``MOVEFILE_REPLACE_EXISTING``, which fails when the name
      exists and never copies.
    * macOS (v0.8.x P1B): ``renamex_np(RENAME_EXCL)``, which the kernel refuses when the name is taken; a filesystem
      without it falls to the hard link below (:func:`move_without_replacing`).
    * Elsewhere ``os.rename`` replaces silently, so ``os.link`` makes the name (it fails when the name exists) and the
      temporary name is then removed. A filesystem with neither (exFAT and FAT) fails with a clear message; there is no
      fallback to a look followed by a move.

    Both are the primitives narration has published through since v0.7.1 (``act.features.tts.publication``), measured there on NTFS
    with eight processes racing for one name. On failure of either kind the temporary file is still the caller's, to
    discard; nothing here removes a destination.
    """
    temporary, destination = Path(temporary), Path(destination)
    if not temporary.name.startswith(TEMP_SIBLING_PREFIX):
        raise UnsafePathError(
            "only a plan-owned temporary file may be published",
            f"{temporary} does not carry the temporary prefix",
        )
    try:
        move_without_replacing(temporary, destination)
    except FileExistsError as exc:
        raise DestinationOccupied(
            f"{destination.name} already exists, so it was not replaced.",
            f"the name was taken when the finished file came to be published: {type(exc).__name__}: {exc}",
        ) from exc
    except OSError as exc:
        raise OutputPathError(
            f"{destination.name} could not be saved in {destination.parent}",
            _publication_failure_detail(exc),
        ) from exc


def _publication_failure_detail(exc: OSError) -> str:
    """Why a new output could not take its name. A drive without any exclusive way to name a file says so in words a
    person can act on (v0.8.x P1B: exFAT and FAT drives on a Mac); everything else is the system's own words, as
    before."""
    if getattr(exc, "errno", None) in (errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", errno.ENOTSUP)) and os.name != "nt":
        return ("this drive cannot give a new file its name without risking a file already there (it has neither an "
                "exclusive rename nor hard links, as exFAT and FAT drives do not), so nothing was saved there; choose "
                f"an output folder on another drive. ({type(exc).__name__}: {exc})")
    return f"{type(exc).__name__}: {exc}"


def validate_source_for_replacement(source: Path) -> Path:
    """Prove *source* may be replaced in place, or raise :class:`UnsafePathError`.

    Run for every file **before** the confirmation dialog, so the count shown
    is the count that can actually be processed and a rejected import can never
    reach the replacement boundary.
    """
    source = Path(source)
    if _is_link(source):
        raise UnsafePathError(
            f"{source.name} is a link, which is never replaced in place",
            f"{source} is a symlink or junction",
        )
    if not source.exists():
        raise UnsafePathError(f"{source.name} no longer exists", str(source))
    if not source.is_file():
        raise UnsafePathError(f"{source.name} is not a file", str(source))
    resolved = _normalise(source)
    if _is_link(resolved.parent):
        raise UnsafePathError(
            f"the folder holding {source.name} is a link",
            f"{resolved.parent} is a symlink or junction",
        )
    return resolved


def validate_custom_destination(raw) -> Path:
    """Prove a user-chosen output directory is usable, or raise.

    Used by the M4B Maker's custom-destination mode. Establishes writability
    with a plan-owned temporary file that is removed again, so an unrelated
    file in the user's folder is never created, touched or overwritten.
    """
    if raw is None or not str(raw).strip():
        raise OutputBaseError(
            "choose a destination folder first", "custom destination was blank"
        )
    candidate = Path(str(raw).strip()).expanduser()
    if not candidate.is_absolute():
        raise OutputBaseError("the destination must be a full path", f"got {raw!r}")
    if _is_link(candidate):
        raise UnsafePathError(
            "the destination folder is a link, which is not used as an output destination",
            f"{candidate} is a symlink or junction",
        )
    if not candidate.exists():
        raise OutputBaseError(
            f"the destination folder does not exist: {candidate}", "missing directory"
        )
    if not candidate.is_dir():
        raise OutputBaseError(
            f"the destination is a file, not a folder: {candidate}", "not a directory"
        )
    resolved = _normalise(candidate)
    try:
        handle, probe = tempfile.mkstemp(prefix=TEMP_SIBLING_PREFIX, dir=str(resolved))
    except OSError as exc:
        raise OutputBaseError(
            f"the destination folder cannot be written to: {resolved}",
            f"{type(exc).__name__}: {exc}",
        ) from exc
    os.close(handle)
    try:
        os.unlink(probe)
    except OSError:
        pass
    return resolved
