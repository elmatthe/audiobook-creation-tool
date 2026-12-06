"""env_paths.py — where this copy's Python projects, environments and tooling are (v0.9.0 P03-A). Standard library only.

The one authority for those places. It imports nothing of the app, so everything may import it: the bootstrap before any
environment exists, the setup and engine code, maintenance, release packaging and the developer commands.

**Permanent, tracked dependency projects** (``env/``; each is a ``pyproject.toml`` with its ``uv.lock``)::

    env/                      the base environment's project
    env/projects/<engine>/    each independent engine's own project (Kokoro, OmniVoice)

**Generated environments and managed tooling** -- ignored, and still where v0.8.2 put them. P03-B moves the tooling and
P03-C the environments; until then these are their only places and nothing looks anywhere else::

    .venv                     the base environment
    .venv-engines/<engine>    an engine's environment
    files/runtime-data/uv     the pinned uv, the managed Python, ACT's archive mirror, per-operation scratch
    files/runtime-data/uvc    the package cache

It only computes paths and never touches the filesystem. Whether a folder is this copy's, healthy, or may be changed
stays with ``shared.env_ownership``, the bootstrap and ``shared.engine_env``; link safety with ``shared.venv_layout``;
which project a uv call may aim at an environment with ``shared.uv_runner.check_target``; pins (and the file names that
follow from them) with ``shared.uv_runner``.

Stage 0 (``bootstrap_host.ps1``, ``bootstrap_host_fallback.cmd``, ``bootstrap_host_macos.sh``) and the two launchers run
before any Python and spell the tooling places themselves.
"""

from __future__ import annotations

import re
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
# Generated environments (moved by P03-C)
# --------------------------------------------------------------------------- #
BASE_ENV_NAME = ".venv"
ENGINE_ENVS_NAME = ".venv-engines"


def base_env(root) -> Path:
    return Path(root) / BASE_ENV_NAME


def engine_envs_dir(root) -> Path:
    return Path(root) / ENGINE_ENVS_NAME


def engine_env(root, name: str) -> Path:
    return engine_envs_dir(root) / _engine_name(name)


# --------------------------------------------------------------------------- #
# Managed tooling and the package cache (moved by P03-B)
# --------------------------------------------------------------------------- #
def runtime_dir(root) -> Path:
    return Path(root) / "files" / "runtime-data"


def uv_home(root) -> Path:
    """The pinned uv, the managed Python, ACT's archive mirror and per-operation scratch."""
    return runtime_dir(root) / "uv"


def python_install_dir(root) -> Path:
    return uv_home(root) / "python"


def mirror_dir(root) -> Path:
    """ACT's own verified copy of the interpreter archive, laid out as uv's ``--mirror`` expects."""
    return uv_home(root) / "mirror"


def cache_dir(root) -> Path:
    """The repair cache (approved D-8). A short name on purpose: its deepest path sets the Windows path budget."""
    return runtime_dir(root) / "uvc"


def scratch_root(root) -> Path:
    return uv_home(root) / "t"


def confined_dir(root) -> Path:
    """Folders uv must never use but would otherwise default to the user's profile for (bin, tools, credentials)."""
    return uv_home(root) / "home"
