"""What every part of start-up shares: this copy's places, the platform, the Python range, the setup log, exit statuses.

Invoked through the root ``Setup_and_Run-audiobook-creation-tool.bat`` (Windows) and ``.command`` (macOS), which run
``__main__.py`` (see the package's docstring for the other modules). Every step of setup is tee'd to
``files/runtime-data/logs/setup_YYYY-MM-DD.log`` (:data:`LOG`) so a person can attach a log when reporting a problem.

Standard library only (plus Tk, which ships with CPython): start-up runs before the environment and its packages exist.
Importing this module makes the console's output UTF-8 tolerant (below), as importing the bootstrap always has.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

# The project layout comes from the one path authority, ``act.core.paths`` (standard library only, so it is safe in the
# fragile pre-venv environment; v0.9.0 P05-A). The names are attributes of this module on purpose: every bootstrap module
# reads them here (``common.REPO_ROOT``), and tests relocate a whole installation by replacing them here.
from act.core.paths import ACT_DIR, BIN_DIR, FILES_DIR, LOGS_DIR, REPO_ROOT, RESOURCES_DIR, SOURCE_ROOT  # noqa: F401
# v0.9.0 P03-A: where the dependency projects and environments are (standard library only, imports nothing of the app).
from act.runtime.env import env_paths
# v0.8.2 Phase 4: the one uv wrapper and the resolver of this copy's managed interpreter.
from act.runtime.env import uv as uv_runner

BOOTSTRAP_ENTRY = Path(__file__).resolve().with_name("__main__.py")

LAUNCHER = ACT_DIR / "__main__.py"

#: v0.8.2 Phase 4: the base environment's project and lock, installed only through ``act.runtime.env.uv`` (``env/`` since
#: v0.9.0 P03-A). The pip-era ``scripts/requirements.txt`` and its two hash locks were retired in v0.8.2 Phase 6.
PYPROJECT_FILE, UV_LOCK_FILE = (env_paths.base_project(REPO_ROOT) / name for name in env_paths.PROJECT_FILES)
VENV_DIR = env_paths.base_env(REPO_ROOT)

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

# Make console output UTF-8 tolerant so progress messages with punctuation never
# raise on a legacy Windows codepage. No-op under pythonw (stdout is None).
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass

#: v0.8.2 Phase 4: the app's own interpreter is the uv-managed CPython 3.12.15 (PBS 20261009) that stage 0
#: (bootstrap_host.ps1 / bootstrap_host_macos.sh) installs from ACT's own verified archive into
#: env/python/<versioned folder> (v0.9.0 P03-B; files/runtime-data/uv/python before, now never used). Outside .venv on
#: purpose: a repair sets .venv aside while this interpreter runs the repair. It is the only Python the app's
#: environment is ever built on, on both platforms.
APP_PYTHON_DIR = uv_runner.managed_python_home(REPO_ROOT)
APP_PYTHON = uv_runner.managed_python(REPO_ROOT)
#: v0.9.0 P02-B-R2: the folder ``APP_PYTHON`` is reached from through no link before the environment built on it may run
#: (:func:`interpreter_problem`); the installation folder itself, as everywhere (``venv_layout.unsafe_component``).
APP_PYTHON_ROOT = REPO_ROOT
#: (v0.9.0 P02-A: the interpreter v0.7.0 to v0.8.1 placed in files/runtime-data/python is no longer recognised, used or
#: trusted; nothing here moves or deletes it.)

# The project's full-feature range, in one place. 3.11 is the floor the project
# supports; 3.13 is excluded because the pinned Kokoro wheels require
# <3.13. Every "is this interpreter a fully supported target?" question goes
# through ``is_full_feature_python`` so a future 3.13 unlock is one edit here.
FULL_FEATURE_MIN = (3, 11)
FULL_FEATURE_BELOW = (3, 13)


def is_full_feature_python(ver: tuple[int, int] | None) -> bool:
    """True for an interpreter the project fully supports: >=3.11, <3.13.

    Deliberately *not* the same predicate as ``_is_kokoro_compatible``. That one
    states Kokoro's own wheel range, whose floor is 3.10; the project's floor is
    3.11 and must not be widened to 3.10 by reusing the wrong test. Both exist
    because they answer different questions about the same interpreter.
    """
    return ver is not None and FULL_FEATURE_MIN <= ver < FULL_FEATURE_BELOW


def _is_kokoro_compatible(ver: tuple[int, int] | None) -> bool:
    """Kokoro's PyPI wheels require >=3.10,<3.13."""
    return ver is not None and (3, 10) <= ver < (3, 13)


# ===========================================================================
#  Logging
# ===========================================================================
class SetupLog:
    """Tee setup output to a dated log file and an optional UI callback.

    **The file is opened on first use, never at construction.** Creating a
    ``SetupLog`` -- which importing this module does, for the shared ``LOG`` --
    used to create ``files/runtime-data/logs/`` and append a run header
    immediately. Every test that imported ``bootstrap`` therefore wrote into the
    production setup log, interleaving pytest temp paths with real runs and
    making a user-supplied log harder to trust when diagnosing a real failure.

    Deferring the open changes nothing a user sees: the header is still the first
    thing in the file, still written before any other line, and still mirrored to
    stdout but not to the UI sink -- it is emitted the moment the log is actually
    used rather than the moment it is constructed.
    """

    def __init__(self) -> None:
        self._fh = None
        self._path: Optional[Path] = None
        self._header_written = False
        self._ui: Optional[Callable[[str], None]] = None

    @property
    def path(self) -> Path:
        """The dated log path, resolved on first request and then fixed."""
        if self._path is None:
            self._path = LOGS_DIR / f"setup_{datetime.now():%Y-%m-%d}.log"
        return self._path

    def _handle(self):
        if self._fh is None:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            self._fh = open(self.path, "a", encoding="utf-8")
        return self._fh

    def _write_header_once(self) -> None:
        if self._header_written:
            return
        self._header_written = True  # set first: a failed write must not retry forever
        for msg in (f"\n===== Setup run {datetime.now():%Y-%m-%d %H:%M:%S} =====",
                    f"Repo root: {REPO_ROOT}"):
            self._to_file(msg)
            self._to_stdout(msg)

    def _to_file(self, msg: str) -> None:
        try:
            fh = self._handle()
            fh.write(msg + "\n")
            fh.flush()
        except Exception:
            pass

    def _to_stdout(self, msg: str) -> None:
        # Mirror to stdout when one exists. Under pythonw.exe (the fast-path
        # launcher) sys.stdout is None, and the console codepage may not encode
        # every character — both are swallowed rather than allowed to crash the
        # critical launch path.
        try:
            if sys.stdout is not None:
                print(msg, flush=True)
        except Exception:
            pass

    def set_ui_sink(self, sink: Optional[Callable[[str], None]]) -> None:
        self._ui = sink

    def line(self, msg: str) -> None:
        self._write_header_once()
        self._to_file(msg)
        if self._ui is not None:
            try:
                self._ui(msg)
            except Exception:
                pass
        self._to_stdout(msg)

    def close(self) -> None:
        try:
            if self._fh is not None:
                self._fh.close()
        except Exception:
            pass
        finally:
            self._fh = None


LOG = SetupLog()


# ===========================================================================
#  Venv helpers
# ===========================================================================
def venv_python(windowed: bool = False) -> Path:
    """Return the path to the venv's interpreter.

    Always the console interpreter (``python.exe`` on Windows). ``windowed`` is accepted and ignored: it used to select
    ``pythonw.exe``, which Windows Smart App Control refuses (WinError 4551; the unsigned venv launcher has no
    reputation) while the same venv's ``python.exe`` runs. A window-free start is made with process-creation flags
    instead (``launch_gui``, ``hand_off_launch_only``), never by choosing a different executable.
    """
    return env_paths.interpreter(VENV_DIR, "win32" if IS_WINDOWS else "posix")


# ===========================================================================
#  Exit statuses (the launchers read them)
# ===========================================================================
#: Exit code meaning "the user chose not to install", as distinct from "the
#: install broke".
#:
#: v0.6.1 Plan 4 Phase 12 remediation. ``run_with_gui`` used to end with
#: ``return 0 if state["ok"] else 1``, and ``state["ok"]`` is only ever set by a
#: *completed* install — so clicking Cancel returned 1, and the launcher, which
#: correctly treats any non-zero as failure, told the user "Setup did not
#: complete successfully (exit code 1)". Declining an optional install is not a
#: failure, and saying so is alarming and untrue.
#:
#: 2 is deliberately neither 0 (which would hide a real problem) nor 1 (the
#: failure code). A genuine error still exits 1.
EXIT_SETUP_CANCELLED = 2

#: "This environment needs rebuilding, and I cannot do it from in here."
#:
#: A bootstrap running *on* the venv interpreter cannot replace that venv: on
#: Windows the running ``python.exe`` is locked, so neither a delete nor a
#: rename of its directory can succeed. The launcher therefore has to be told,
#: rather than guessing, and it re-enters bootstrap on a base interpreter.
#: A distinct code because overloading 1 ("something failed") or 2 ("the user
#: cancelled") would make an ordinary failure indistinguishable from a request.
EXIT_VENV_REPAIR_REQUIRED = 3
