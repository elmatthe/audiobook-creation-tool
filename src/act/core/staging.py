"""Private staging and atomic publication of a staged output — v0.6.4 Phase 9; in ``act.core`` since v0.9.0 P05-D.

The minimum shared-safe pattern the M4B Maker's engine proved at Phase 4,
extracted so the Metadata Editor's engine uses the very same code rather than
a second copy. It is **not** a processing engine: it knows nothing about
FFmpeg, tags, covers or actions. It answers three bounded questions about one
planned output — make its private staging directory, publish its staged file
onto its already-planned final path atomically, and remove its staging and
nothing else.

**Why it lives in core (v0.9.0 P05-D).** Nothing here is media: it is filesystem
ownership on top of ``act.core.output_paths``' publication primitives, the layer
it belongs with. Its bounded removal, :func:`discard_directory`, is also the MP3
Tool's (which had carried a second copy of it); the per-output pattern —
:func:`prepare_staging`, :func:`publish_staged`, :func:`discard_staging` — is
still the two M4B engines' alone. Each other tool keeps its own publication
contract (the MP3 Tool's whole-Book publication with take-back, the Converter's,
Cover Image's and TTS's), because they are different contracts, not copies.

A *staged output* is any frozen plan value carrying ``book_id``, ``filename``,
``staging_dir``, ``staged`` and ``published`` (both M4B ``BookPlan`` types
do). Ownership is proved before anything is touched: the staging directory
must sit **directly** under the operation's work root and the staged file
directly inside it, or the call is refused.

Publication refuses an already-present destination (the planner reserved it;
anything there now is someone else's), moves by an operation that itself
refuses a taken name — or, when the work root is on another filesystem, copies
to a plan-owned temporary sibling in the destination folder and gives it the
name the same way — so the final name never holds a partial file and a file
that takes the name at the last moment is never replaced (v0.7.2 Phase 9 remote
review R9-03). Discard removes only the staging directory's own
entries, links unlinked and never followed; the work root itself is pruned
only when empty, with ``rmdir`` alone.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Protocol

from act.core import output_paths

__all__ = [
    "StagingError",
    "StagedOutput",
    "require_owned",
    "prepare_staging",
    "discard_directory",
    "discard_staging",
    "publish_staged",
    "prune_work_root",
]


class StagingError(Exception):
    """A staging boundary was violated or a publication failed. Carries the stage."""

    def __init__(self, message: str, *, stage: str = "staging", detail: str = "") -> None:
        super().__init__(message)
        self.stage = stage
        self.detail = detail


class StagedOutput(Protocol):
    book_id: str
    filename: str
    staging_dir: Path
    staged: Path
    published: Path


def require_owned(plan: StagedOutput, work_root: Path) -> Path:
    """The staging directory must be ``<work_root>/<name>``, exactly, and the
    staged file must be directly inside it."""
    work = Path(work_root)
    if plan.staging_dir.parent != work or plan.staged.parent != plan.staging_dir:
        raise StagingError(
            f"staging {plan.staging_dir} is not directly under the work area {work}",
            stage="staging")
    return work


def prepare_staging(plan: StagedOutput, *, work_root: Path) -> Path:
    """Create the output's private staging directory. Idempotent. Nothing visible."""
    work = require_owned(plan, work_root)
    if plan.staging_dir.exists() or plan.staging_dir.is_symlink():
        output_paths.assert_no_link_in(work, plan.staging_dir)
    plan.staging_dir.mkdir(parents=True, exist_ok=True)
    output_paths.assert_no_link_in(work, plan.staging_dir)
    return plan.staging_dir


def _is_link(path: Path) -> bool:
    """A symlink **or** a Windows junction / reparse point, by the shared authority.

    ``Path.is_symlink`` says no to a junction, and ``os.walk`` would descend
    into one as if it were an ordinary directory (v0.6.4 Phase 11 finding),
    so the question is put to ``output_paths`` — the one place that knows what
    a link is on every platform — rather than answered here a second way.
    """
    if path.is_symlink():
        return True
    try:
        output_paths.assert_no_link_in(path.parent, path)
    except output_paths.OutputPathError:
        return True
    return False


def _unlink_link(target: Path) -> None:
    """Remove a link itself — never what it points at."""
    try:
        os.unlink(target)
    except OSError:
        os.rmdir(target)           # a directory link on a platform that insists


def _remove_entries(root: Path, directory: Path) -> int:
    """Remove *directory*'s entries, bounded to *root*; links are never entered."""
    removed = 0
    with os.scandir(directory) as scan:
        entries = list(scan)
    for entry in entries:
        target = Path(entry.path)
        if _is_link(target):
            _unlink_link(target)
            removed += 1
            continue
        output_paths.assert_contained(root, target)
        if entry.is_dir(follow_symlinks=False):
            removed += _remove_entries(root, target)
            os.rmdir(target)
        else:
            os.unlink(target)
        removed += 1
    return removed


def discard_directory(directory: Path, *, work_root: Path) -> int:
    """Delete one private working directory and everything inside it, and nothing else.

    *directory* must sit **directly** under *work_root*, or nothing is touched. The
    caller has already proved it owns that work root (each tool by its own rule).
    Bounded to that one directory: every entry is re-checked to lie under it,
    links — symlinks and Windows junctions alike — are removed as links and
    never followed; a *directory* that is itself a link is refused. Returns
    entries removed (0 when it is already gone).
    """
    root = Path(directory)
    if root.parent != Path(work_root):
        raise StagingError(f"staging {root} is not directly under the work area {work_root}", stage="staging")
    if not root.exists() and not root.is_symlink():
        return 0
    if _is_link(root):
        raise StagingError(f"staging {root} is a link and was not touched", stage="staging")
    removed = _remove_entries(root, root)
    os.rmdir(root)
    return removed + 1


def discard_staging(plan: StagedOutput, *, work_root: Path) -> int:
    """Delete the staging area and everything inside it, and nothing else.

    Bounded to that one directory (:func:`discard_directory`): every entry is
    re-checked to lie under it, links — symlinks and Windows junctions alike —
    are removed as links and never followed. Returns entries removed.
    """
    work = require_owned(plan, work_root)
    return discard_directory(plan.staging_dir, work_root=work)


def _occupied(published: Path, exc: BaseException) -> StagingError:
    return StagingError(f"{published} already exists; nothing was published", stage="publish",
                        detail=f"the name was taken when the staged file came to be published: {exc!r}")


def publish_staged(plan: StagedOutput, *, work_root: Path) -> Path:
    """Make a fully staged output visible, atomically, at its planned path.

    Refuses — before moving anything — unless the staged file is a regular
    file and the published path does not already exist. That look is only an
    early, clear refusal: the move itself is the one that refuses a taken name
    (``output_paths.move_without_replacing``), so a file another writer puts at
    the name after the look is never replaced (v0.7.2 Phase 9 remote review
    R9-03; until then the move was ``os.replace``). When the work root is on
    another filesystem the staged file is copied to a plan-owned temporary
    sibling in the destination folder and given the name from there by
    ``output_paths.publish_new``, which refuses a taken name the same way, so the
    final name never holds a partial file and never loses someone else's.
    """
    require_owned(plan, work_root)
    staged, published = plan.staged, plan.published
    if staged.is_symlink() or not staged.is_file():
        raise StagingError(f"{plan.filename} was not staged; nothing was published",
                           stage="publish")
    if published.exists() or published.is_symlink():
        raise StagingError(f"{published} already exists; nothing was published",
                           stage="publish")
    if not published.parent.is_dir():
        raise StagingError(f"the destination folder {published.parent} is not available",
                           stage="publish")
    output_paths.assert_no_link_in(published.parent, published)
    try:
        output_paths.move_without_replacing(staged, published)
        return published
    except FileExistsError as exc:
        raise _occupied(published, exc) from exc
    except OSError as exc:
        if getattr(exc, "errno", None) not in (getattr(os, "EXDEV", 18), 18):
            raise StagingError(f"publishing {plan.filename} failed: {exc}",
                               stage="publish", detail=repr(exc)) from exc
    # Cross-device: stage a sibling in the destination folder, then give it the name.
    temporary = None
    try:
        temporary = output_paths.temporary_sibling(published)
        shutil.copyfile(staged, temporary)
        output_paths.publish_new(temporary, published)
        temporary = None
        os.unlink(staged)
    except output_paths.DestinationOccupied as exc:
        output_paths.discard_temporary(temporary)
        raise _occupied(published, exc) from exc
    except (OSError, output_paths.OutputPathError) as exc:
        if temporary is not None:
            output_paths.discard_temporary(temporary)
        raise StagingError(f"publishing {plan.filename} failed: {exc}",
                           stage="publish", detail=repr(exc)) from exc
    return published


def prune_work_root(work_root: Path) -> None:
    """Remove the work root once nothing is left in it. ``rmdir`` only, never a link."""
    work = Path(work_root)
    try:
        if work.is_dir() and not _is_link(work) and not any(work.iterdir()):
            work.rmdir()
    except OSError:
        pass
