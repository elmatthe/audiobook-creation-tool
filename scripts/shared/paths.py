"""Single source of truth for project-relative paths.

Every path in the application derives from this module so that no script ever
depends on the current working directory or hardcodes an absolute path.

Layout (repo root)::

    <repo_root>/
        env/                      <- the dependency projects (``shared.env_paths`` is their one authority)
        scripts/
            shared/paths.py       <- this file
            tts/
            mp3/                  <- MP3 Tool
            m4b/                  <- M4B Converter, Maker, Metadata Editor
            artwork/              <- Cover Image and shared artwork code
        files/
            bin/                  <- portable ffmpeg, if bundled
            runtime-data/
                logs/
                models/           <- HuggingFace (Kokoro) cache
                settings.json
"""

from __future__ import annotations

from pathlib import Path

# This file lives at <repo_root>/scripts/shared/paths.py
_THIS = Path(__file__).resolve()

SHARED_DIR: Path = _THIS.parent
SCRIPTS_DIR: Path = SHARED_DIR.parent          # scripts — the import root
REPO_ROOT: Path = SCRIPTS_DIR.parent

TTS_DIR: Path = SCRIPTS_DIR / "tts"
MP3_DIR: Path = SCRIPTS_DIR / "mp3"
M4B_DIR: Path = SCRIPTS_DIR / "m4b"
ARTWORK_DIR: Path = SCRIPTS_DIR / "artwork"

FILES_DIR: Path = REPO_ROOT / "files"
RESOURCES_DIR: Path = FILES_DIR / "runtime-data"
LOGS_DIR: Path = RESOURCES_DIR / "logs"
BIN_DIR: Path = FILES_DIR / "bin"
SETTINGS_FILE: Path = RESOURCES_DIR / "settings.json"


def ensure_dir(path: Path) -> Path:
    """Create ``path`` (and parents) if missing and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


# --------------------------------------------------------------------------- #
# Output-folder resolution (v0.1.1)
# --------------------------------------------------------------------------- #
#
# Since v0.6.0 Drop 2 Phase 4 every tool delivers its results to
# ``<output base>/<Tool>-Outputs/<Tool>-N/``, reserved atomically at validated
# operation start by ``shared.output_paths.reserve_run_directory()``. The two
# helpers below are the pre-Plan-2 route and are now dormant (see their
# docstrings); this module remains the single source of the slugs themselves.
#
# Canonical tool-name slugs (keep these stable — they are user-visible folder
# names). One per tool, matching the launcher sidebar.
# ``output_paths.TOOL_OUTPUT_PARENTS`` derives ``<slug>-Outputs`` from this map,
# so a slug is never written down twice:
TOOL_SLUGS: dict[str, str] = {
    "tts": "TTS-Audiobook",
    "m4b_converter": "M4B-Converter",
    "mp3_tool": "MP3-Tool",
    "m4b_maker": "M4B-Maker",
    "cover": "Cover-Image",
    "m4b_metadata": "M4B-Metadata",
}


def downloads_dir() -> Path:
    """Resolve the current user's Downloads folder cross-platform.

    Falls back to the home directory if Downloads does not exist.
    """
    home = Path.home()
    candidate = home / "Downloads"
    return candidate if candidate.exists() else home


def next_output_dir(tool_name: str, *, create: bool = False) -> Path:
    """Return ``Downloads/<tool_name>-N`` for the lowest free positive ``N``.

    .. deprecated:: v0.6.0 Drop 2 Phase 3, retired in Phase 4

       **Dormant compatibility API — no longer called by any shipped tool.**
       Phase 4 migrated all six panels away from it. This is the pre-Plan-2
       behaviour: a non-atomic check-then-create scan of Downloads, computed
       once at ``build_ui()`` time and frozen for the whole session, with no
       configurable base and no tool parent folder.

       New code must use ``shared.output_paths.reserve_run_directory()``, which
       reserves ``<base>/<Tool>-Outputs/<Tool>-N`` atomically at validated run
       start. ``files/tests/test_output_paths.py`` asserts that nothing under
       ``scripts`` calls this function any more, so a regression
       would fail the suite. It is kept only so an out-of-tree caller does not
       break; a later plan may delete it outright.

    ``N`` starts at 1 and increments only to avoid a folder that already exists
    at call time. With ``create=True`` the folder (and parents) is created;
    otherwise the path is returned without touching the filesystem.

    ``tool_name`` is the short tool slug (see :data:`TOOL_SLUGS`), e.g.
    ``"M4B-Metadata"`` or ``"TTS-Audiobook"``.
    """
    base = downloads_dir()
    n = 1
    while (base / f"{tool_name}-{n}").exists():
        n += 1
    target = base / f"{tool_name}-{n}"
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target


def avoid_input_overwrite(out_path: Path, inputs) -> Path:
    """Guarantee a transforming tool never writes over one of its own inputs.

    Returns ``out_path`` unchanged unless it resolves to one of the given input
    files — in which case it returns the first ``"<stem> (N)<suffix>"`` sibling
    that is neither an input nor an already-existing file. This is the
    input==output collision guard used when a tool's output folder happens to be
    the same folder the inputs were loaded from.

    .. deprecated:: v0.6.0 Drop 2 Phase 4

       **Dormant compatibility API — no longer called by any shipped tool.**
       It guarded only against writing *onto an input*, so two imported files
       with the same stem from different folders could still overwrite each
       other. ``shared.output_paths.DestinationPlanner`` replaced it: it tracks
       existing files *and* names already planned in the same batch, and uses
       the plan's ``stem-1.ext`` numbering. Use that plus
       ``output_paths.assert_not_input`` for any new destination.
    """
    resolved_inputs: set[Path] = set()
    for p in inputs:
        try:
            resolved_inputs.add(Path(p).resolve())
        except OSError:
            pass

    def is_input(p: Path) -> bool:
        try:
            return p.resolve() in resolved_inputs
        except OSError:
            return False

    if not is_input(out_path):
        return out_path

    parent, stem, suffix = out_path.parent, out_path.stem, out_path.suffix
    n = 1
    while True:
        candidate = parent / f"{stem} ({n}){suffix}"
        if not is_input(candidate) and not candidate.exists():
            return candidate
        n += 1


def resources_dir() -> Path:
    return ensure_dir(RESOURCES_DIR)


def logs_dir() -> Path:
    return ensure_dir(LOGS_DIR)


def bin_dir() -> Path:
    return ensure_dir(BIN_DIR)
