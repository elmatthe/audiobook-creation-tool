"""Single source of truth for project-relative paths. Standard library only.

Every path in the application derives from this module so that no script ever
depends on the current working directory or hardcodes an absolute path.

Layout (repo root)::

    <repo_root>/
        env/                      <- the dependency projects (``act.runtime.env.env_paths`` is their one authority)
        src/act/                  <- the application package
        files/
            config/config.toml    <- the shipped defaults (``act.core.config`` reads it; v0.9.0 P04-E)
            bin/                  <- portable ffmpeg, if bundled
            runtime-data/
                logs/
                models/
                    huggingface/  <- the Hugging Face (Kokoro) cache, ``HF_HOME``; its ``hub/`` is the hub cache
                settings.json

**One authority (v0.9.0 P05-A).** The places above are spelled once, here, as installation-relative ``/``-separated
names (``*_RELATIVE``, the form the Clear Downloaded Data catalog and the release name them in) and, for this copy,
as absolute paths (``*_DIR``, ``*_FILE``). A module that works on *another* installation (a test's temporary tree, the
post-exit cleanup helper, an explicit ``root`` argument) asks :func:`under`, :func:`runtime_data_dir`,
:func:`hf_cache_dir` or :func:`hf_hub_dir` with that root instead of re-spelling ``files/runtime-data``. The
dependency projects, environments, managed Python, uv and its caches stay with ``act.runtime.env.env_paths``; an
engine's or an asset's own folder inside the runtime data stays with its domain module, built from
:func:`runtime_data_dir`.

It imports nothing of the app (the bootstrap uses it before any environment exists, and so do the setup protocol's
pre-venv planning and the engine workers), and nothing here touches the filesystem except the ``ensure``-style helpers
whose names say so.
"""

from __future__ import annotations

import os
from pathlib import Path

ACT_DIR: Path = Path(__file__).resolve().parents[1]
SOURCE_ROOT: Path = ACT_DIR.parent
REPO_ROOT: Path = SOURCE_ROOT.parent

# --------------------------------------------------------------------------- #
# Installation-relative names (``/``-separated; the one spelling of each place)
# --------------------------------------------------------------------------- #
FILES_RELATIVE = "files"
RUNTIME_DATA_RELATIVE = f"{FILES_RELATIVE}/runtime-data"
LOGS_RELATIVE = f"{RUNTIME_DATA_RELATIVE}/logs"
MODELS_NAME = "models"
MODELS_RELATIVE = f"{RUNTIME_DATA_RELATIVE}/{MODELS_NAME}"
SETTINGS_RELATIVE = f"{RUNTIME_DATA_RELATIVE}/settings.json"
BIN_RELATIVE = f"{FILES_RELATIVE}/bin"
CONFIG_DIR_RELATIVE = f"{FILES_RELATIVE}/config"
#: v0.9.0 P04-E: the shipped defaults (at the repository root until then). ``act.core.config.CONFIG_RELATIVE`` is this.
CONFIG_RELATIVE = f"{CONFIG_DIR_RELATIVE}/config.toml"

#: The same places as path parts, for code that validates a folder component by component.
RUNTIME_DATA_PARTS: tuple[str, ...] = tuple(RUNTIME_DATA_RELATIVE.split("/"))
#: The Hugging Face cache (``HF_HOME``) inside the runtime-data folder, and its hub cache's name
#: (``HUGGINGFACE_HUB_CACHE``) inside that.
HF_CACHE_PARTS: tuple[str, ...] = (MODELS_NAME, "huggingface")
HF_HUB_NAME = "hub"


def under(root: str | os.PathLike[str], relative: str) -> Path:
    """The installation-relative *relative* (``/``-separated) below *root*."""
    return Path(root).joinpath(*relative.split("/"))


# --------------------------------------------------------------------------- #
# This copy's places
# --------------------------------------------------------------------------- #
FILES_DIR: Path = under(REPO_ROOT, FILES_RELATIVE)
RESOURCES_DIR: Path = under(REPO_ROOT, RUNTIME_DATA_RELATIVE)
LOGS_DIR: Path = under(REPO_ROOT, LOGS_RELATIVE)
BIN_DIR: Path = under(REPO_ROOT, BIN_RELATIVE)
SETTINGS_FILE: Path = under(REPO_ROOT, SETTINGS_RELATIVE)
CONFIG_FILE: Path = under(REPO_ROOT, CONFIG_RELATIVE)


def runtime_data_dir(root: str | os.PathLike[str] | None = None) -> Path:
    """``files/runtime-data`` of the installation at *root*; this copy's (:data:`RESOURCES_DIR`, read when called) when
    *root* is ``None``."""
    return RESOURCES_DIR if root is None else under(root, RUNTIME_DATA_RELATIVE)


def models_dir(root: str | os.PathLike[str] | None = None) -> Path:
    """``files/runtime-data/models`` of the installation at *root* (default: this copy): the Hugging Face cache, the
    spaCy store and the verified-model records are inside it (Clear Downloaded Data's "Downloaded voice models")."""
    return runtime_data_dir(root) / MODELS_NAME


def hf_cache_dir(root: str | os.PathLike[str] | None = None) -> Path:
    """The in-tree Hugging Face cache (``HF_HOME``), ``files/runtime-data/models/huggingface``, of the installation at
    *root* (default: this copy). The bootstrap, the launcher, Kokoro's synthesis and every Kokoro probe point the cache
    here, so the model never lands in the user's ``~/.cache/huggingface``."""
    return runtime_data_dir(root).joinpath(*HF_CACHE_PARTS)


def hf_hub_dir(root: str | os.PathLike[str] | None = None) -> Path:
    """The Hugging Face hub cache (``HUGGINGFACE_HUB_CACHE``) inside :func:`hf_cache_dir`."""
    return hf_cache_dir(root) / HF_HUB_NAME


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
# operation start by ``act.core.output_paths.reserve_run_directory()``. The two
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


def downloads_dir(home: Path | None = None) -> Path:
    """Resolve the current user's Downloads folder cross-platform.

    Falls back to the home directory if Downloads does not exist. *home* is the
    injection seam the configuration layer uses (``act.core.config.load(home=)``);
    ``None`` means the real home folder.
    """
    home = Path.home() if home is None else Path(home)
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

       New code must use ``act.core.output_paths.reserve_run_directory()``, which
       reserves ``<base>/<Tool>-Outputs/<Tool>-N`` atomically at validated run
       start. ``tests/core/test_output_paths.py`` asserts that nothing under
       ``src`` calls this function any more, so a regression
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
       other. ``act.core.output_paths.DestinationPlanner`` replaced it: it tracks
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
