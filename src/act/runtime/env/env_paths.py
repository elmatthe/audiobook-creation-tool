"""env_paths.py — where this copy's Python projects, environments and tooling are (v0.9.0 P03-A). Standard library only.

The one authority for those places. It imports nothing of the app, so everything may import it: the bootstrap before any
environment exists, the setup and engine code, maintenance, release packaging and the developer commands.

**Permanent, tracked dependency projects** (``env/``; each is a ``pyproject.toml`` with its ``uv.lock``)::

    env/                      the base environment's project
    env/projects/<engine>/    each independent engine's own project (Kokoro, OmniVoice)

**Managed tooling** (v0.9.0 P03-B; generated, each folder ignored by its own ``.gitignore`` line, never packaged)::

    env/python                the uv-managed CPython (uv's Python install folder)
    env/uv                    the pinned uv, its confined home (``home``) and per-operation scratch (``t``)
    env/cache/uv              uv's package cache: uv owns everything in it
    env/cache/mirror          ACT's verified copy of the interpreter archive (uv's ``--mirror``)

The package cache and the mirror are siblings, never one inside the other: ``uv cache prune`` (run after every
successful base sync) deletes every top-level entry of its cache folder that is not one of uv's own buckets, so a mirror
kept inside it would be removed (shown with the pinned uv 0.13.10 in P03-B).

**Generated environments** (v0.9.0 P03-C; each ignored by its own ``.gitignore`` line, never packaged)::

    env/.venv                   the base environment
    env/.venv-engines/<engine>  an engine's environment (Kokoro, OmniVoice), never inside the base environment

The base environment's repair transaction folders are named by the bootstrap from :func:`base_env`, beside it under
``env/`` (``env/.venv.candidate-<token>``, ``env/.venv.replaced``, ``env/.venv.discarded``); only its ownership record
decides whether one of them is this copy's.

The places earlier versions used -- ``.venv``, ``.venv-engines`` and the ``.venv.replaced``/``.venv.discarded`` beside
them at the top of the app's folder (until P03-C), and ``uv``, ``uvc`` and ``python`` in ``files/runtime-data`` (until
P03-B) -- are no longer used, looked at, recovered or cleaned: nothing falls back to them, and what is there is left as
it is (whether to delete it is the owner's decision).

It only computes paths and never touches the filesystem. Whether a folder is this copy's, healthy, or may be changed
stays with ``act.runtime.env.env_ownership``, the bootstrap and ``act.runtime.env.engine_env``; link safety with ``act.runtime.env.venv_layout``;
which project a uv call may aim at an environment with ``act.runtime.env.uv.check_target``; pins (and the file names that
follow from them) with ``act.runtime.env.uv``.

Stage 0 (``bootstrap_host.ps1``, ``bootstrap_host_fallback.cmd``, ``bootstrap_host_macos.sh``) and the two launchers run
before any Python and spell the tooling places themselves; ``test_env_tooling.py`` holds them equal to these.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# --------------------------------------------------------------------------- #
# Dependency projects (permanent, tracked)
# --------------------------------------------------------------------------- #
PROJECT_FILE = "pyproject.toml"
LOCK_FILE = "uv.lock"
#: What makes a folder a dependency project of the app: both, as real files.
PROJECT_FILES = (PROJECT_FILE, LOCK_FILE)

#: Repo-relative (``/``-separated, as the release and the engine registry name them).
BASE_PROJECT = "env"
ENGINE_PROJECTS = "env/projects"

_ENGINE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")


def is_engine_name(name) -> bool:
    return bool(_ENGINE_NAME.fullmatch(name or ""))


def _engine_name(name) -> str:
    if not is_engine_name(name):
        raise ValueError(f"not an engine name: {name!r}")
    return name


def engine_project_relative(name: str) -> str:
    return f"{ENGINE_PROJECTS}/{_engine_name(name)}"


def project_files_relative(project: str) -> tuple[str, str]:
    """The manifest and lock of the repo-relative *project* folder, repo-relative."""
    return (f"{project}/{PROJECT_FILE}", f"{project}/{LOCK_FILE}")


BASE_PROJECT_FILES = project_files_relative(BASE_PROJECT)


def _under(root, relative: str) -> Path:
    return Path(root).joinpath(*relative.split("/"))


def base_project(root) -> Path:
    return _under(root, BASE_PROJECT)


def engine_project(root, name: str) -> Path:
    return _under(root, engine_project_relative(name))


# --------------------------------------------------------------------------- #
# Generated environments (v0.9.0 P03-C: under env/, beside the projects)
# --------------------------------------------------------------------------- #
#: The folders' own names (the release's exclusion rule and the bootstrap's transaction names are built from them) ...
BASE_ENV_NAME = ".venv"
ENGINE_ENVS_NAME = ".venv-engines"
#: ... and where they are, repo-relative.
BASE_ENV = f"{BASE_PROJECT}/{BASE_ENV_NAME}"
ENGINE_ENVS = f"{BASE_PROJECT}/{ENGINE_ENVS_NAME}"
#: The generated environment folders: ignored one by one (never ``env/`` itself), never packaged.
GENERATED_ENVIRONMENTS = (BASE_ENV, ENGINE_ENVS)


def base_env(root) -> Path:
    return _under(root, BASE_ENV)


def engine_envs_dir(root) -> Path:
    return _under(root, ENGINE_ENVS)


def engine_env(root, name: str) -> Path:
    return engine_envs_dir(root) / _engine_name(name)


#: An environment's console interpreter inside its folder: Windows, and every other platform (v0.9.0 P05-A: the one
#: spelling; ``act.runtime.env.uv.venv_python``, ``act.runtime.env.venv_layout.interpreter`` and the bootstrap's
#: ``venv_python`` all ask :func:`interpreter`). Always the console interpreter: ``pythonw.exe`` is never used.
WINDOWS_INTERPRETER = ("Scripts", "python.exe")
POSIX_INTERPRETER = ("bin", "python")


def interpreter(env, platform: str | None = None) -> Path:
    """The console interpreter of the environment folder *env*. *platform* is a ``sys.platform`` value (default: this
    one's); anything but ``win32`` is POSIX."""
    platform = sys.platform if platform is None else platform
    return Path(env).joinpath(*(WINDOWS_INTERPRETER if platform == "win32" else POSIX_INTERPRETER))


# --------------------------------------------------------------------------- #
# Managed tooling and the package cache (v0.9.0 P03-B)
# --------------------------------------------------------------------------- #
#: Repo-relative. Stage 0 and the two launchers run before any Python and spell the same places (a test holds them).
PYTHON_INSTALL = "env/python"
UV_HOME = "env/uv"
CACHE = "env/cache"
#: Short names on purpose: the cache's deepest path sets the Windows path budget of what uv unpacks.
PACKAGE_CACHE = "env/cache/uv"
MIRROR = "env/cache/mirror"
SCRATCH = "env/uv/t"
CONFINED = "env/uv/home"
#: The generated tooling folders: ignored one by one (never ``env/`` itself, which holds the tracked projects), never
#: packaged, and checked for links before anything is written, run or extracted in them.
GENERATED_TOOLING = (PYTHON_INSTALL, UV_HOME, CACHE)
#: Every tooling folder something is written in, deepest first; reaching one through no link covers its parents.
TOOLING_FOLDERS = (PYTHON_INSTALL, SCRATCH, CONFINED, PACKAGE_CACHE, MIRROR)


def uv_home(root) -> Path:
    """The pinned uv, its confined home and per-operation scratch."""
    return _under(root, UV_HOME)


def python_install_dir(root) -> Path:
    return _under(root, PYTHON_INSTALL)


def mirror_dir(root) -> Path:
    """ACT's own verified copy of the interpreter archive, laid out as uv's ``--mirror`` expects. Beside the package
    cache, never inside it (``uv cache prune`` would delete it)."""
    return _under(root, MIRROR)


def cache_root(root) -> Path:
    """The folder of the package cache and the mirror."""
    return _under(root, CACHE)


def cache_dir(root) -> Path:
    """uv's package cache, the repair cache (approved D-8): uv owns, prunes and cleans everything in it."""
    return _under(root, PACKAGE_CACHE)


def scratch_root(root) -> Path:
    return _under(root, SCRATCH)


def confined_dir(root) -> Path:
    """Folders uv must never use but would otherwise default to the user's profile for (bin, tools, credentials)."""
    return _under(root, CONFINED)


def tooling_folders(root) -> tuple[Path, ...]:
    """:data:`TOOLING_FOLDERS` below *root*."""
    return tuple(_under(root, relative) for relative in TOOLING_FOLDERS)
