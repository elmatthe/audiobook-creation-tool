"""bootstrap.py — first-run setup + launcher for the Audiobook Creation Tool.

Invoked by the root ``Setup_and_Run-audiobook-creation-tool.bat`` (Windows) /
``Setup_and_Run-audiobook-creation-tool.command`` (macOS). This is a **single
cross-platform file** at ``scripts/shared/``; all platform differences
are branches inside it. It is adapted from the legacy ``tts/setup_env.py``
(Path-A install-on-first-run bootstrap) per the implementation plan.

Responsibilities, in order:

1. Platform sanity check (refuse the wrong OS).
2. **Fast path** — if a valid ``.venv`` already exists, launch the GUI and exit
   with no setup UI. (The ``.bat`` routes here through ``--launch-only``; on Windows that step hands itself to a
   hidden-console process at once, so a normal launch leaves no console on screen -- see ``hand_off_launch_only``.)
3. **First run** — show a small Tk dialog (intro + Kokoro opt-in checkbox), then
   on a worker thread:
   - locate or install Python 3.11/3.12 (Kokoro wheels require <3.13),
   - create ``<repo_root>/.venv`` with that interpreter,
   - sync the locked base project (``pyproject.toml`` + ``uv.lock``) with the app's pinned uv,
   - ensure ffmpeg (the app's own pinned build in ``files/bin/``, never an install on the computer; v0.8.x P1A:
     macOS too, with no Homebrew),
   - optionally pre-download the Kokoro model (~300 MB).
4. Launch the unified launcher GUI detached (the venv's ``python.exe`` with no visible console on Windows) and exit.

Every step is tee'd to ``files/runtime-data/logs/setup_YYYY-MM-DD.log`` so a non-technical
user can attach a log when reporting a problem.

This module deliberately depends on **stdlib only** (plus Tk, which ships with
CPython) because it runs *before* the virtual environment and its packages exist.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

# --- Path resolution -------------------------------------------------------
# This file lives at <repo_root>/scripts/shared/bootstrap.py. Resolve
# the project layout from __file__ so the script is location-independent and
# never relies on the current working directory. We avoid importing shared.paths
# so bootstrap stays self-contained in the fragile pre-venv environment.
# (Keep these in sync with shared/paths.py.)
_THIS = Path(__file__).resolve()
SHARED_DIR = _THIS.parent
SCRIPTS_DIR = SHARED_DIR.parent                 # scripts — the import root
REPO_ROOT = SCRIPTS_DIR.parent

FILES_DIR = REPO_ROOT / "files"
RESOURCES_DIR = FILES_DIR / "runtime-data"
LOGS_DIR = RESOURCES_DIR / "logs"
BIN_DIR = FILES_DIR / "bin"
#: v0.8.2 Phase 4: the base environment's project and lock, installed only through ``shared.uv_runner``. (The pip-era
#: ``scripts/requirements.txt`` and its two hash locks, kept as a parity reference until then, were retired in Phase 6.)
PYPROJECT_FILE = REPO_ROOT / "pyproject.toml"
UV_LOCK_FILE = REPO_ROOT / "uv.lock"
VENV_DIR = REPO_ROOT / ".venv"

# The unified launcher (built in Phase 3). Until it exists, fall back to the
# existing TTS GUI so first-run setup still ends with a working window.
LAUNCHER = SCRIPTS_DIR / "launcher.py"
LAUNCHER_FALLBACK = SCRIPTS_DIR / "tts" / "epub2tts_gui.py"

# The one exception to "no sibling imports": v0.6.2 Plan 5 Phase 15 needs the
# *same* pair-proving logic in setup and at runtime, and duplicating it here is
# how the two would drift into disagreeing about which FFmpeg is in use.
# ``ffmpeg_health`` is stdlib-only and reaches into ``shared`` for nothing but
# the subprocess wrappers, so it is safe in the pre-venv environment this file
# runs in -- ``shared/__init__.py`` is a docstring and nothing else.
#
# Imported as ``shared.ffmpeg_health`` rather than by directory on purpose: a
# bare ``import ffmpeg_health`` off ``SHARED_DIR`` would create a *second*
# module object with its own state and its own caches, so setup and the app
# could hold different answers to "which FFmpeg?" while both looked correct.
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
from shared import ffmpeg_health  # noqa: E402
from shared import ffmpeg_portable  # noqa: E402
from shared import venv_layout  # noqa: E402
# v0.7.0 P04C: the locks that say a voice engine held inside the venv is in use. Standard library only, like the rest.
from shared import engine_lease  # noqa: E402
# v0.7.0 portability: the Edge voices' English sentence data, verified and kept in the app's folder. Standard library.
from shared import nltk_store  # noqa: E402
# v0.7.0 acceptance D1/D3: whose Python the venv runs on, whether its packages are whole, a requested repair. Stdlib.
from shared import venv_integrity  # noqa: E402
# v0.8.0: Windows long-path support against this folder's depth -- read, offer, change with consent, prove. Stdlib.
from shared import long_paths  # noqa: E402
# v0.8.x P1A: POSIX ownership of setup's children (lifeline + guardian), so none outlives this process. Stdlib.
from shared import child_ownership  # noqa: E402
# v0.8.x P4C: which voice engines this platform offers -- the wizard's choices on a Mac. Standard library only.
from shared import engine_policy  # noqa: E402
# v0.8.2 Phase 4: the one uv wrapper (pins, isolation, targets) and the resolver of this copy's two base interpreters.
from shared import uv_runner  # noqa: E402
from shared import app_python  # noqa: E402
# v0.8.2 Phase 5A: the engine registry (standard library only): the first-run choices are read from it.
from tts.engines import registry as _engine_registry  # noqa: E402
# v0.8.2 Phase 5C: the Kokoro engine's own environment (standard library only): the launch moves, proves and heals it.
from shared import engine_env  # noqa: E402
from shared import kokoro_env  # noqa: E402
from shared import chatterbox_env  # noqa: E402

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
#: files/runtime-data/uv/python/<versioned folder>. Outside .venv on purpose: a repair sets .venv aside while this
#: interpreter runs the repair. It is the only Python the app's environment is ever built on, on both platforms.
APP_PYTHON_DIR = uv_runner.managed_python_home(REPO_ROOT)
APP_PYTHON = uv_runner.managed_python(REPO_ROOT)
#: The interpreter v0.7.0 to v0.8.1 placed in files/runtime-data/python (the same build). Never deleted or moved here:
#: voice engines installed before Phase 4 run on it (transitional rule 2, ``shared.app_python``).
LEGACY_APP_PYTHON = app_python.legacy(REPO_ROOT)

# The project's full-feature range, in one place. 3.11 is the floor the project
# supports; 3.13 is excluded because the pinned Kokoro/Chatterbox wheels require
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

# The app's own FFmpeg build (Windows): the only FFmpeg it ever installs, inside its folder. The
# source pin lives in ``shared/ffmpeg_portable.py``: one authoritative set of
# constants, verified against the Gyan release and Microsoft's winget-pkgs
# manifest, rather than a URL floating on "latest" as this used to be.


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
    if IS_WINDOWS:
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


# ===========================================================================
#  Requirements drift — binding an environment to the pins it was built from
#
#  v0.6.1 Plan 4 Phase 12 remediation. `venv_is_valid()` below answers "can this
#  interpreter run?", which is *not* the same question as "does this environment
#  have the packages the current release needs?". Treating the first as the
#  second is what let a perfectly working pre-Plan-4 `.venv` sit there with no
#  `chatterbox-tts` and no `pillow-heif` after both were pinned: the fast path
#  saw pythonw.exe, launched, self-healed Kokoro only, and never mentioned that
#  two features were quietly missing. The only cure was deleting the venv by
#  hand, which no non-technical user would ever discover.
#
#  So an environment now carries a receipt of the exact project and lock it was
#  last successfully synced against. The comparison is one hash of two files:
#  cheap enough to do on every launch, which is what keeps the fast path fast.
#
#  The stamp lives INSIDE the venv on purpose. It is disposable local state that
#  is never tracked, and it travels with the directory — so renaming an old
#  environment back into place is correctly seen as stale rather than current.
# ===========================================================================
#: Filename of the per-environment receipt, inside the venv. v0.8.2 Phase 4: it is uv's environment receipt -- the
#: lock identity (pyproject.toml + uv.lock), the interpreter identity, the installation profile, the distributions the
#: sync installed and the health it proved -- written only after the RECORD check and the real import proof. (Until
#: v0.8.1 it was ``.requirements-state.json``, a hash of the retired requirements.txt; an environment pip built is not
#: uv's, so it is rebuilt through the set-aside transaction, and the old stamp goes with it.)
REQUIREMENTS_STATE_NAME = ".act-environment.json"
RECEIPT_SCHEMA = 1
#: The installation profile chosen for this copy, outside .venv so a rebuilt environment keeps it. Absent means the
#: user profile; only ``bootstrap.py --profile dev`` writes "dev" (transitional rule 3: never inferred from pytest).
PROFILE_FILE = RESOURCES_DIR / "environment-profile.json"

#: Filename of the per-environment *import proof*, inside the venv. Deliberately
#: a separate record from the requirements stamp, because it answers a different
#: question. The stamp says "this environment was reconciled against these pins";
#: the proof says "every required module was actually imported, successfully, at
#: this moment". A stamp can be true while the proof has gone stale — that is the
#: whole point of keeping them apart.
IMPORT_PROOF_NAME = ".import-proof.json"

#: How long a real-import proof is trusted before it is re-established.
#:
#: This is the bound on the one thing a content hash cannot see. The lock
#: does not change when a native extension is damaged, a DLL dependency goes
#: missing, or an antivirus quarantines a file inside an installed package — so a
#: fingerprint match can hide a genuinely broken import. Re-proving on a schedule
#: means such a break is caught within a week rather than never, without paying
#: the proof's cost on every launch.
IMPORT_PROOF_MAX_AGE_DAYS = 7

#: How long one real-import probe of the installed packages may take before it
#: counts as broken. Shared by the launch-time proof and the setup-time
#: per-module check. A *cold* first import in a brand-new venv compiles and
#: security-scans thousands of just-written files: measured on HOME-PC (v0.6.6
#: Phase 11) ``import nltk`` took 32.4 s cold against 1.1 s warm, and
#: ``chatterbox`` (torch) also ran past 30 s. The old 30 s setup window turned
#: that into a false "failed to import" and failed a healthy first-run install.
IMPORT_PROBE_TIMEOUT_S = 600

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


def setup_exit_code(*, started: bool, done: bool, ok: bool) -> int:
    """Map a first-run dialog outcome to a process exit code.

    Split out of ``run_with_gui`` so the mapping is testable without a display,
    and so all four outcomes are stated in one place rather than implied by a
    conditional expression:

    * completed successfully                      -> 0
    * closed without ever pressing Begin Setup    -> :data:`EXIT_SETUP_CANCELLED`
    * ran and failed                              -> 1
    * closed part-way through an install          -> 1

    The last case is deliberately *not* cancellation: an interrupted install can
    leave a partial environment behind, so reporting it as incomplete is the
    truthful answer.
    """
    if ok:
        return 0
    if not started:
        return EXIT_SETUP_CANCELLED
    return 1


def requirements_state_path() -> Path:
    return VENV_DIR / REQUIREMENTS_STATE_NAME


def selected_profile() -> str:
    """The profile this copy is to have: ``"dev"`` only when a developer chose it explicitly, else ``"user"``."""
    try:
        payload = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return uv_runner.PROFILE_USER
    profile = payload.get("profile") if isinstance(payload, dict) else None
    return profile if profile in uv_runner.PROFILES else uv_runner.PROFILE_USER


def select_profile(profile: str) -> None:
    """Record an explicit profile choice (``bootstrap.py --profile``). The user profile is recorded by removing the
    file, so a copy that never chose anything and one that chose "user" are the same."""
    if profile not in uv_runner.PROFILES:
        raise ValueError(f"unknown profile {profile!r}")
    if profile == uv_runner.PROFILE_USER:
        PROFILE_FILE.unlink(missing_ok=True)
        return
    PROFILE_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_FILE.write_text(json.dumps({"profile": profile, "chosen_at": time.strftime("%Y-%m-%dT%H:%M:%S")},
                                       indent=2), encoding="utf-8")


def _interpreter_record() -> dict:
    """The managed interpreter the receipt binds to: its folder, uv's BUILD stamp and the pinned archive."""
    pins = uv_runner.pins()
    return {"home": str(uv_runner.managed_venv_home(REPO_ROOT)), "build": uv_runner.interpreter_build(REPO_ROOT),
            "archive_sha256": pins.python_sha256, "sys_version": pins.python_sys_version}


def import_proof_path() -> Path:
    return VENV_DIR / IMPORT_PROOF_NAME


def _interpreter_identity() -> Optional[list]:
    """``[path, size, mtime_ns]`` of the venv interpreter, or None.

    Cheap enough (one ``stat``) to check on every launch, and specific enough
    that a rebuilt or replaced environment cannot inherit an older proof: a new
    venv writes a new ``python.exe``, so size and timestamp both move.
    """
    py = venv_python()
    try:
        stat = py.stat()
        return [str(py), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return None


def record_import_proof(python_version: str = "") -> None:
    """Record that every required module was just really imported.

    **Only ever call immediately after a successful real import proof.** Same
    discipline as the requirements stamp: evidence of success, never an intention.
    """
    fingerprint = requirements_fingerprint()
    try:
        import_proof_path().parent.mkdir(parents=True, exist_ok=True)
        import_proof_path().write_text(
            json.dumps({
                "requirements_sha256": fingerprint,
                "python_version": python_version,
                "interpreter": _interpreter_identity(),
                "proved_at": time.time(),
                "proved_at_human": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass  # an unproved environment re-proves next launch; safe, not fatal


def import_proof_is_current() -> bool:
    """True when a real-import proof for these pins is on file and still fresh.

    Costs one small file read and no subprocess, so the healthy launch pays
    nothing for it. Anything unexpected — missing, unreadable, malformed, for
    different pins, or simply old — means the same thing: prove it again. None of
    those is evidence that the environment still imports.
    """
    try:
        payload = json.loads(import_proof_path().read_text(encoding="utf-8"))
        if payload.get("requirements_sha256") != requirements_fingerprint():
            return False
        # A proof belongs to the interpreter that produced it. Phase 2 can
        # replace the venv underneath an otherwise-matching stamp, and a proof
        # carried over from the interpreter that was there before would be a
        # claim about a Python that no longer exists. A record written before
        # this field existed has no identity to match and is simply re-proved.
        if payload.get("interpreter") != _interpreter_identity():
            return False
        age = time.time() - float(payload["proved_at"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return False
    # A clock moved backwards makes ``age`` negative; treat that as stale too
    # rather than trusting a proof that appears to come from the future.
    return 0 <= age <= IMPORT_PROOF_MAX_AGE_DAYS * 86400


def requirements_fingerprint() -> str:
    """SHA-256 of the base project (``pyproject.toml``) and its lock (``uv.lock``), line endings normalised. Empty
    string when either is missing.

    Hashing the files rather than a parsed package list means any change that could affect an install (a pin, a
    marker, a locked transitive version or hash, an index) counts as drift, with no parser to disagree with uv.
    """
    try:
        project = PYPROJECT_FILE.read_bytes().replace(b"\r\n", b"\n")
        lock = UV_LOCK_FILE.read_bytes().replace(b"\r\n", b"\n")
    except OSError:
        return ""
    digest = hashlib.sha256(project)
    digest.update(b"\0uv.lock\0" + lock)
    return digest.hexdigest()


def read_receipt() -> Optional[dict]:
    """The environment's receipt, or None when there is none or it cannot be read as one."""
    try:
        payload = json.loads(requirements_state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) and payload.get("schema") == RECEIPT_SCHEMA else None


def requirements_are_current() -> bool:
    """True when this environment's receipt says it was synced and proved for exactly this lock, this interpreter,
    this uv and the profile this copy is to have.

    A missing, unreadable, malformed or mismatched receipt all mean the same thing -- sync once -- because none of
    them is evidence of success. Cheap: two small file reads and one hash, no subprocess.
    """
    fingerprint = requirements_fingerprint()
    if not fingerprint:
        return True  # nothing to sync against; never loop on uv
    receipt = read_receipt()
    if receipt is None or receipt.get("requirements_sha256") != fingerprint:
        return False
    if receipt.get("uv") != uv_runner.UV_VERSION or receipt.get("profile") != selected_profile():
        return False
    recorded = receipt.get("interpreter")
    current = _interpreter_record()
    return isinstance(recorded, dict) and current["build"] is not None and all(
        recorded.get(key) == current[key] for key in ("home", "build", "archive_sha256", "sys_version"))


def receipt_distributions() -> tuple[str, ...]:
    """The distributions the receipt's sync installed (``name==version``), when the receipt is current; else ()."""
    if not requirements_are_current():
        return ()
    receipt = read_receipt() or {}
    names = receipt.get("distributions")
    return tuple(str(name) for name in names) if isinstance(names, list) else ()


def invalidate_receipt() -> None:
    """Withdraw the receipt and the import proof before anything changes the environment: an interrupted sync must
    never leave a success record behind (Phase 4)."""
    for path in (requirements_state_path(), import_proof_path()):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


def record_requirements_state(*, distributions: Optional[list] = None, health: Optional[dict] = None) -> None:
    """Write the receipt. **Only ever call after the sync, the RECORD check and the real import proof succeeded.**"""
    fingerprint = requirements_fingerprint()
    if not fingerprint:
        return
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "manager": "uv",
        "uv": uv_runner.UV_VERSION,
        "requirements_sha256": fingerprint,
        "lock": uv_runner.lock_identity(REPO_ROOT),
        "interpreter": _interpreter_record(),
        "profile": selected_profile(),
        "distributions": sorted(distributions or []),
        "health": health or {},
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    try:
        requirements_state_path().parent.mkdir(parents=True, exist_ok=True)
        temporary = requirements_state_path().with_name(f"{REQUIREMENTS_STATE_NAME}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        os.replace(temporary, requirements_state_path())
    except OSError:
        pass  # an environment without a receipt is synced again; that is safe, not fatal


# Outcomes of ``reconcile_requirements``. Callers word them for their own
# context — a first-run setup dialog and a launch-time repair say different
# things about the same technical fact.
RECONCILE_OK = "ok"
RECONCILE_PIP_FAILED = "pip"
RECONCILE_IMPORT_FAILED = "import"


def reconcile_requirements(log: "SetupLog") -> tuple[bool, str]:
    """Sync the pins, prove the installed files and the imports, and **only then** write the receipt.

    This is the single owner of the pip → validate → stamp sequence, and the only
    place in this module that calls ``record_requirements_state``. It exists
    because the sequence was previously written out twice: correctly in the drift
    path, and incorrectly in ``run_setup``, which called
    ``validate_installed_packages`` for its side effects, discarded the boolean
    and stamped unconditionally. A first run whose package installed but did not
    import was then recorded as healthy permanently — the fingerprint matched on
    every later launch, so nothing ever re-probed the imports.

    The invariant, in one place so a future call site cannot restate it wrongly:
    **a success stamp is written if and only if pip succeeded and every required
    import was proved.** Either failure writes nothing, so the next invocation
    retries rather than remembering a failure as success.

    Returns ``(ok, reason)`` where ``reason`` is one of the ``RECONCILE_*``
    constants.

    v0.8.2 Phase 4: the installer is ``uv sync --locked`` (:func:`install_requirements`), and a uv exit of 0 proves
    nothing about the files on disk (Phase 3A/3B: an interrupted or cache-poisoned sync leaves damage ``uv sync
    --check`` does not see). So the receipt is withdrawn before anything changes, and written only after every
    installed file has matched its RECORD (:func:`prove_installed_files`) and every required module really imported.
    """
    invalidate_receipt()
    if not install_requirements(log):
        return False, RECONCILE_PIP_FAILED
    # uv exiting 0 is not proof that the files are whole or that anything imports — an interrupted sync, a damaged
    # cache, a partial wheel or an ABI mismatch all exit 0. Prove the files, then import (``_prove_and_record``); the
    # receipt and the import proof are written only after both.
    return _prove_and_record(log)


class _LineLog:
    """Gives a plain ``log(text)`` callable the ``.line`` a :class:`SetupLog` has."""

    def __init__(self, log: Callable[[str], None]) -> None:
        self.line = log


def repair_base_packages(names: tuple, log: Callable[[str], None]) -> bool:
    """A targeted repair of the base environment that ends exactly like any sync: the named distributions and every
    package failing its RECORD check are reinstalled (offline from the repair cache first), every installed file is
    proved, the required imports are proved, and only then is the receipt written again."""
    invalidate_receipt()
    sink = _LineLog(log)
    damaged = tuple(sorted(venv_integrity.record_damage(VENV_DIR)))
    if not sync_base_packages(log, reinstall=tuple(names) + damaged):
        return False
    ok, _reason = _prove_and_record(sink)
    return ok


def _prove_and_record(log) -> tuple[bool, str]:
    """The tail every sync shares: RECORD proof, import proof, receipt, import proof record. (spaCy's English model
    belongs to the Kokoro environment since v0.8.2 Phase 5C: ``shared.kokoro_env`` reinstalls it there.)"""
    if not prove_installed_files(log):
        return False, RECONCILE_PIP_FAILED
    before = _REINSTALLS[0]
    if not validate_installed_packages(log):
        return False, RECONCILE_IMPORT_FAILED
    if _REINSTALLS[0] != before and not prove_installed_files(log):
        return False, RECONCILE_PIP_FAILED  # what the import repair reinstalled is proved too
    record_requirements_state(distributions=venv_integrity.installed_distributions(VENV_DIR),
                              health={"record": "ok", "imports": "ok", "proved_at": time.time()})
    record_import_proof()
    venv_integrity.package_damage(VENV_DIR)
    return True, RECONCILE_OK


# ---------------------------------------------------------------------------------------------------------------------
#  The base environment's installer: uv, through shared.uv_runner (v0.8.2 Phase 4)
# ---------------------------------------------------------------------------------------------------------------------
#: POSIX: uv is not a Python program, so the contained runner (:func:`_pip`, which adds ACT's lifeline) starts this
#: one-line Python parent for it; uv runs as its child in the same process group and ends with it.
_UV_PARENT = "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"
#: What uv prints when an offline run needed a file its cache does not hold (``uv_runner.OFFLINE_MISSING_MARKERS``,
#: shared with the engine installers since Phase 5A).
_OFFLINE_MISSING_MARKERS = uv_runner.OFFLINE_MISSING_MARKERS
#: About how much a sync of the base environment downloads when the repair cache is empty (Phase 3A/3B measurements).
BASE_DOWNLOAD_ESTIMATE = "about 500 MB" if IS_WINDOWS else "about 350 MB"
#: Who answers "may setup download?": None asks the person (a repair or a launch); setup itself sets True, because
#: starting the first-run installation is the consent to download what it installs (as it always has been).
_DOWNLOAD_ALLOWED: Optional[bool] = None


def allow_downloads(allowed: Optional[bool]) -> None:
    global _DOWNLOAD_ALLOWED
    _DOWNLOAD_ALLOWED = allowed


#: Who asks the download question for work running on a worker thread: the window that owns the main thread
#: (:func:`show_repair_dialog`) installs it for the time it runs. Tk is never created off the main thread -- a Tk root
#: made and destroyed on a worker while the main thread runs Tk ends the process inside Tcl.
_CONSENT_ASKER: Optional[Callable[[str], bool]] = None
CONSENT_TITLE = "Audiobook Creation Tool - download components"


def _ask_download_consent(log: Callable[[str], None], why: str) -> bool:
    """Ask once before going online. A window when Tk works, the console when there is one, else no.

    A person's answer stands for the rest of this process (v0.8.2 Phase 4, found natively on HOME-MacOS): a repair
    whose in-place attempt was refused goes on to the rebuild route, which reached the same question again, so a
    person who said No was asked twice in one repair. A No only because nothing could ask is not remembered."""
    global _DOWNLOAD_ALLOWED
    if _DOWNLOAD_ALLOWED is not None:
        return _DOWNLOAD_ALLOWED
    question = (f"{why}\n\nDownload them now ({BASE_DOWNLOAD_ESTIMATE} at most, from the Python Package Index; kept "
                "inside this folder so later repairs work offline)?\n\nChoose No to leave everything as it is.")
    answer: Optional[bool] = None
    if threading.current_thread() is not threading.main_thread():
        asker = _CONSENT_ASKER
        if asker is None:
            log("  Download declined; nothing was downloaded (no window could ask).")
            return False
        try:
            answer = bool(asker(question))
        except Exception:  # noqa: BLE001 - no answer is a No
            answer = False
    else:
        try:
            import tkinter
            from tkinter import messagebox

            root = tkinter.Tk()
            root.withdraw()
            try:
                answer = bool(messagebox.askyesno(CONSENT_TITLE, question, parent=root))
            finally:
                root.destroy()
        except Exception:  # noqa: BLE001 - no display or no Tk: fall back to the console
            answer = None
    if answer is None and sys.stdin is not None and sys.stdin.isatty():
        try:
            answer = input(question + " [y/N] ").strip().lower().startswith("y")
        except (EOFError, OSError):
            answer = None
    if answer is not None:
        _DOWNLOAD_ALLOWED = answer  # a person answered: not asked again in this process
    log("  Download " + ("allowed." if answer else "declined; nothing was downloaded."))
    return bool(answer)


def _uv(command: list[str], *, offline: bool, log: Callable[[str], None], env_dir: Optional[Path]
        ) -> tuple[int, list[str]]:
    """Run one uv command with its output streamed to ``log``; ``(exit code, output lines)``. Stop and ownership are
    :func:`_pip`'s; the contained environment and the operation's own scratch are ``uv_runner``'s."""
    lines: list[str] = []

    def keep(line: str) -> None:
        lines.append(line)
        log(line)

    try:
        with uv_runner.Operation(REPO_ROOT) as operation:
            env = uv_runner.environment(REPO_ROOT, operation, offline=offline, env_dir=env_dir)
            argv = [sys.executable, "-I", "-c", _UV_PARENT, *command] if _contained() else list(command)
            return _pip(argv, env, keep), lines
    except (OSError, uv_runner.TargetRefused) as exc:
        log(f"  ERROR: uv could not be run: {exc}")
        return -1, lines


def in_place_sync_problem() -> str:
    """Why uv must not sync ``.venv`` where it stands, or ``""``.

    uv deletes the whole environment when it decides to recreate it (an interpreter it cannot use), and with it every
    voice engine still held in ``.venv/engines`` (Phase 3A/3B). It is therefore only ever run on an environment proved
    to be uv's own, on exactly this copy's managed interpreter, whose interpreter is there; anything else is rebuilt
    through the set-aside transaction (:class:`VenvReplacement`), which carries the engines across."""
    if not VENV_DIR.exists():
        return ""
    if not uv_runner.built_by_uv(VENV_DIR):
        return "it was not built by uv (an environment from an earlier version)"
    problem = uv_runner.home_problem(REPO_ROOT, VENV_DIR)
    if problem:
        return problem
    if not venv_python().is_file() or not APP_PYTHON.is_file():
        return "its interpreter is missing"
    return ""


#: How many targeted reinstalls this process has run (so a proof knows when files changed under it).
_REINSTALLS = [0]
#: Whether uv really synced in this process since the last prune (only then is there anything to tidy).
_SYNCED = [False]
#: What to do when this copy's uv is missing or not the pinned program: stage 0 (the launcher's first step) installs and
#: proves it on every launch, so this only happens when the app was started some other way.
_UV_FROM_LAUNCHER = ("The launcher's first step installs and checks the app's pinned uv: start the app from "
                     "Setup_and_Run.")


def sync_base_packages(log: Callable[[str], None], *, reinstall: tuple = (), refresh: tuple = ()) -> bool:
    """``uv sync --locked`` of ``.venv`` for this copy's profile: offline from the repair cache first, and online only
    with consent when the cache lacks something. ``reinstall`` names packages to reinstall from the cache (a targeted
    repair); ``refresh`` names packages whose cached files are fetched again (a damaged cache, online only): after the
    consent, and only then, their cache entries are removed (``uv cache clean <names>``) so uv must download them."""
    for path in (PYPROJECT_FILE, UV_LOCK_FILE):
        if not path.is_file():
            log(f"  ERROR: {path.name} not found at {path}")
            return False
    problem = in_place_sync_problem()
    if problem:
        log(f"  [!!] The environment was not synced where it stands: {problem}. It is rebuilt by a repair instead.")
        return False
    profile = selected_profile()
    if reinstall or refresh:
        _REINSTALLS[0] += 1
    uv_problem = uv_runner.uv_problem(REPO_ROOT)
    if uv_problem:
        log(f"  ERROR: {uv_problem}. {_UV_FROM_LAUNCHER}")
        return False
    if not refresh:
        command = uv_runner.sync_command(REPO_ROOT, VENV_DIR, profile=profile, offline=True, reinstall_packages=reinstall)
        code, lines = _uv(command, offline=True, log=log, env_dir=VENV_DIR)
        if code in (0, PIP_STOPPED):
            _SYNCED[0] = _SYNCED[0] or code == 0
            return code == 0
        if not any(marker in line.lower() for line in lines for marker in _OFFLINE_MISSING_MARKERS):
            log(f"  [!!] uv could not install the packages (exit {code}).")
            return False
        why = "Some of the app's Python packages are not kept on this computer yet, so they cannot be installed offline."
    else:
        why = "Some of the app's kept package files are damaged and must be downloaded again."
    if not _ask_download_consent(log, why):
        log("  The packages were not installed: downloading them was not allowed. Nothing else was changed.")
        return False
    if refresh:
        code, _lines = _uv(uv_runner.cache_clean_command(REPO_ROOT, refresh), offline=True, log=log, env_dir=None)
        if code != 0:
            log(f"  [!!] uv could not remove the damaged kept files (exit {code}); nothing was downloaded.")
            return False
    command = uv_runner.sync_command(REPO_ROOT, VENV_DIR, profile=profile, offline=False,
                                     reinstall_packages=tuple(reinstall) + tuple(refresh), refresh_packages=refresh)
    code, _lines = _uv(command, offline=False, log=log, env_dir=VENV_DIR)
    _SYNCED[0] = _SYNCED[0] or code == 0
    return code == 0


def install_requirements(log: "SetupLog") -> bool:
    """Install the app environment's packages (setup, repair and the drift reconcile all come here): one locked uv
    sync of the whole profile. Nothing else installs into the base environment (Phase 4: uv is its only installer)."""
    log.line("Installing Python packages (this is the slowest step)…")
    if not sync_base_packages(log.line):
        return False
    log.line("  All packages installed.")
    _prune_cache(log)
    return True


def prove_installed_files(log: "SetupLog") -> bool:
    """Every installed file against its distribution's RECORD (presence, size, SHA-256). Damage is reinstalled from
    the cache once; damage that survives that came from damaged cached files, which are fetched again (online, with
    consent). False -- and so no receipt -- whenever anything is still wrong."""
    for attempt in ("cache", "refresh", None):
        damaged = venv_integrity.record_damage(VENV_DIR)
        if not damaged:
            log.line("  Every installed file matches its record.")
            return True
        shown = "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:4])
        log.line(f"  [!!] Installed files do not match their records ({len(damaged)} package(s): {shown}).")
        if attempt is None:
            return False
        names = tuple(sorted(damaged))
        if attempt == "cache":
            log.line("  Reinstalling them from the files kept on this computer…")
            ok = sync_base_packages(log.line, reinstall=names)
        else:
            log.line("  They were damaged in the kept files themselves; fetching them again…")
            ok = sync_base_packages(log.line, refresh=names)
        if not ok:
            return False
    return False


def _prune_cache(log: "SetupLog") -> None:
    """``uv cache prune`` after a successful sync: only entries nothing refers to are removed. Never fatal."""
    if not _SYNCED[0] or uv_runner.uv_problem(REPO_ROOT):
        return
    _SYNCED[0] = False
    code, _lines = _uv(uv_runner.cache_prune_command(REPO_ROOT), offline=True, log=lambda line: None, env_dir=None)
    if code != 0:
        log.line(f"  (The package cache could not be tidied, exit {code}; nothing depends on it.)")


# v0.8.2 Phase 5C: spaCy's English model is installed into the Kokoro engine's own environment from the verified kept
# wheel after each Kokoro sync (``shared.kokoro_env.install_kept_spacy_model``), never into this base environment.


def ensure_requirements_current(log: "SetupLog") -> tuple[bool, str]:
    """Reconcile this environment with the base project's lock (``pyproject.toml`` + ``uv.lock``) if it changed.

    Returns ``(ok, message)``. The environment is **never** deleted or recreated:
    a changed pin costs one locked ``uv sync``, not a rebuild. Weights are not
    touched — package repair and the optional model pre-downloads stay separate,
    so a new pin can never trigger a multi-gigabyte surprise download.

    On failure no stamp is written, so the next launch tries again rather than
    remembering a failure as success.
    """
    if requirements_are_current():
        return True, "Dependencies match the installed requirements."

    log.line("Dependencies have changed since this environment was set up — "
             "reconciling it with the app's package lock (uv.lock)…")
    ok, reason = reconcile_requirements(log)
    if not ok:
        return False, _reconcile_launch_message(reason)
    log.line("  Dependencies reconciled; this environment is now up to date.")
    return True, "Dependencies reconciled."


def repair_missing_requirements(log: "SetupLog", missing: str) -> tuple[bool, str]:
    """Reconcile an environment whose fingerprint matches but whose packages don't.

    The fingerprint answers *"which pins was this environment built against?"* —
    not *"are those packages still here and still importable?"*. A required
    package that was never installed, or that stopped importing, leaves the
    fingerprint untouched, so the drift path's own gate would skip the repair
    forever. This route deliberately bypasses that gate; the proof and the stamp
    rules are unchanged, because both live in ``reconcile_requirements``.
    """
    log.line(f"Required packages are missing from this environment: {missing}")
    ok, reason = reconcile_requirements(log)
    if not ok:
        return False, _reconcile_launch_message(reason)
    log.line("  Required packages reinstalled and proved to import.")
    return True, "Dependencies repaired."


def _reconcile_launch_message(reason: str) -> str:
    """Launch-context wording for a reconciliation failure."""
    if reason == RECONCILE_IMPORT_FAILED:
        return ("Some dependencies installed but could not be imported. The "
                "application will still open, but features needing them may "
                "be unavailable.")
    return ("Some dependencies could not be installed. The application "
            "will still open, but features needing them may be "
            "unavailable.")


def venv_is_valid() -> bool:
    """A venv is usable if its interpreter exists, runs, and can import ssl.

    ``ssl`` is required for pip and edge-tts; a venv whose interpreter cannot
    import it is broken (a known failure mode when the base Python was built
    without OpenSSL). Treating such a venv as invalid sends the bootstrap down
    the recreate path instead of launching a half-working app.

    Kept as the narrow yes/no it always was. :func:`assess_venv_health` is the
    richer answer; this remains the one-bit version several callers still want.
    """
    py = venv_python()
    if not py.exists():
        return False
    try:
        r = _child_run(
            [str(py), "-c", "import sys, ssl; print(sys.version)"],
            capture_output=True,
            text=True,
            timeout=30,
            **_hidden(),
        )
        return r.returncode == 0
    except Exception:
        return False


# ===========================================================================
#  Venv health — one authority
# ===========================================================================
#: The venv is fine and the app should just start.
VENV_HEALTHY = "healthy"
#: The venv is unusable or wrong, and something better can be built.
VENV_REPAIRABLE = "repairable"
#: The venv works for real work but is not a fully healthy setup, and nothing
#: better is currently obtainable. It must launch — and must NOT be rebuilt on
#: every launch in the hope that this time will differ.
VENV_DEGRADED = "degraded"
#: There is no venv at all. First run.
VENV_ABSENT = "absent"


class VenvHealth:
    """What is actually true about the virtual environment.

    Deliberately a small structured result rather than a bare boolean. The
    launcher used to ask "does ``pythonw.exe`` exist?", which conflates *present*
    with *usable* and had no way to express "runs, but on the wrong Python" or
    "works except the GUI". Those distinctions decide whether to launch, repair,
    or launch-and-say-so, and each needs a different answer.
    """

    __slots__ = ("state", "reason", "detail", "version", "ssl", "tk", "executes")

    def __init__(self, state: str, reason: str, detail: str, *,
                 version: Optional[tuple] = None, ssl: bool = False,
                 tk: bool = False, executes: bool = False) -> None:
        self.state = state
        self.reason = reason
        self.detail = detail
        self.version = version
        self.ssl = ssl
        self.tk = tk
        self.executes = executes

    @property
    def can_launch(self) -> bool:
        """True when the app should start on this environment as it stands."""
        return self.state in (VENV_HEALTHY, VENV_DEGRADED)

    @property
    def is_fully_healthy(self) -> bool:
        return self.state == VENV_HEALTHY

    def __repr__(self) -> str:  # pragma: no cover - diagnostics only
        return (f"VenvHealth({self.state!r}, {self.reason!r}, "
                f"version={self.version!r}, ssl={self.ssl}, tk={self.tk})")


# The GUI proof every probe shares (v0.6.7, audit ACT67-AUD-006): really initialise Tk, then withdraw and destroy the
# root before the event loop ever runs, so no window is shown. ``tkinter.Tcl()`` -- what the probes used before -- starts
# Tcl only and never loads Tk: an interpreter whose ``tk.tcl`` is missing passed it and then failed opening the window.
_TK_PROOF_LINES = (
    "import tkinter",
    "_root = tkinter.Tk()",
    "_root.withdraw()",
    "_root.destroy()",
)
#: Seconds one Tk proof may take before it counts as not working (a Tk that hangs cannot open the launcher either).
TK_PROOF_TIMEOUT_S = 30
# A missing display is a property of where this runs (a service, a CI box), not of the Python install: a rebuild cannot
# fix it, so it is reported as such rather than as broken Tk.
_NO_DISPLAY_MARKERS = ("no display name", "couldn't connect to display", "cannot open display")

_VENV_PROBE = (
    "import json, platform, sys\n"
    "d = {'version': list(sys.version_info[:3]), 'sys_version': sys.version, 'machine': platform.machine()}\n"
    "try:\n"
    "    import ssl  # noqa: F401\n"
    "    d['ssl'] = True\n"
    "except Exception:\n"
    "    d['ssl'] = False\n"
    "try:\n"
    + "".join(f"    {line}\n" for line in _TK_PROOF_LINES) +
    "    d['tk'] = True\n"
    "except Exception as exc:\n"
    "    d['tk'] = False\n"
    "    d['tk_error'] = ('%s: %s' % (type(exc).__name__, exc))[:300]\n"
    "print(json.dumps(d))\n"
)


def tk_error_is_no_display(error: str) -> bool:
    lowered = (error or "").lower()
    return any(marker in lowered for marker in _NO_DISPLAY_MARKERS)


def probe_venv(venv_py: Path) -> Optional[dict]:
    """Version, ssl and *functional* Tk from the venv, in one subprocess.

    One spawn rather than :func:`probe_capabilities`' four, because this runs on
    the launch path: measured on HOME-PC, ~58 ms against ~190 ms. ``None`` means
    the interpreter did not execute at all, which is itself the answer.

    Tk is proved by initialising a real (withdrawn, destroyed) ``Tk()`` root,
    never by importing ``tkinter`` — the import succeeds on a Homebrew
    ``python@3.12`` with no ``python-tk@3.12`` — and never by ``Tcl()`` alone,
    which does not load Tk at all (audit ACT67-AUD-006).
    """
    try:
        r = _child_run([str(venv_py), "-c", _VENV_PROBE],
                           capture_output=True, text=True, timeout=TK_PROOF_TIMEOUT_S, **_hidden())
        if r.returncode != 0:
            return None
        payload = json.loads((r.stdout or "").strip())
        return {
            "version": tuple(payload["version"][:2]),
            "ssl": bool(payload["ssl"]),
            "tk": bool(payload["tk"]),
            "tk_error": str(payload.get("tk_error") or ""),
            "sys_version": str(payload.get("sys_version") or ""),
            "machine": str(payload.get("machine") or ""),
        }
    except Exception:
        return None


def assess_venv_health(*, require_tk: bool = True,
                       compatible_base_available: Optional[bool] = None
                       ) -> VenvHealth:
    """Classify the existing virtual environment. The single authority.

    ``compatible_base_available`` answers "could we build something better?" and
    is what separates *repairable* from *degraded*. It is a callable question
    (it spawns interpreters), so it is only ever asked when the venv is already
    known not to be fully healthy — a healthy launch never pays for it.
    """
    py = venv_python()
    if not py.exists():
        return VenvHealth(VENV_ABSENT, "no-venv",
                          "No virtual environment has been created yet.")

    caps = probe_venv(py)
    if caps is None:
        return VenvHealth(
            VENV_REPAIRABLE, "interpreter-dead",
            "The environment's Python cannot run. It has to be rebuilt.")

    version, has_ssl, has_tk = caps["version"], caps["ssl"], caps["tk"]

    foreign = venv_integrity.foreign_base_python(VENV_DIR, REPO_ROOT)
    if foreign is not None:
        # v0.7.0 acceptance D1: a copied app folder still runs on the original's Python (pyvenv.cfg ``home``), so it
        # breaks when that folder is moved or deleted. Rebuilt on this copy's own Python from its own package store.
        return VenvHealth(
            VENV_REPAIRABLE, "foreign-python",
            f"This environment runs on the Python of another copy of the app ({foreign}). It is rebuilt on this "
            "copy's own Python, from the package files kept in this folder.",
            version=version, ssl=has_ssl, tk=has_tk, executes=True)

    if IS_MAC and not uv_runner.built_by_uv(VENV_DIR) and venv_creation_cut_short():
        # v0.8.x P1A: its creation was interrupted before pip was installed: rebuilt, never filled in place. (Checked
        # before the general rule below, which rebuilds it too, so the person is told the more precise reason.)
        return VenvHealth(
            VENV_REPAIRABLE, "incomplete",
            "The environment's creation was interrupted before it finished (pip was never installed into it). It is "
            "rebuilt on the app's own Python.",
            version=version, ssl=has_ssl, tk=has_tk, executes=True)

    if not uv_runner.built_by_uv(VENV_DIR):
        # v0.8.2 Phase 4: an environment pip built (v0.8.1 and earlier). Rebuilt by uv through the set-aside
        # transaction, which carries any voice engine held in it across at the same path; models, settings and books
        # are outside the environment and are not touched.
        return VenvHealth(
            VENV_REPAIRABLE, "legacy-environment",
            "This environment was built by an earlier version of the app. It is rebuilt with the app's own pinned "
            "tools; voice engines, models, settings and books are kept.",
            version=version, ssl=has_ssl, tk=has_tk, executes=True)

    mismatch = uv_runner.home_problem(REPO_ROOT, VENV_DIR)
    if mismatch:
        # Built by uv, but not on exactly this copy's managed interpreter (a moved or copied folder, a link-recorded
        # home): rebuilt, never synced in place (uv would recreate it and take any held engine with it).
        return VenvHealth(
            VENV_REPAIRABLE, "interpreter-mismatch",
            f"The environment does not run on the app's own Python ({mismatch}). It is rebuilt.",
            version=version, ssl=has_ssl, tk=has_tk, executes=True)

    if not has_ssl:
        # pip and Edge TTS both need ssl; this is a real failure, not a nuisance.
        return VenvHealth(
            VENV_REPAIRABLE, "no-ssl",
            "The environment's Python cannot import ssl, so downloads and Edge "
            "voices cannot work. It has to be rebuilt.",
            version=version, ssl=False, tk=has_tk, executes=True)

    if not is_full_feature_python(version):
        shown = f"{version[0]}.{version[1]}"
        # macOS P4C: a Mac offers no Chatterbox voice (``shared.engine_policy``), so only Kokoro is named there.
        local = "Kokoro and Chatterbox" if engine_policy.is_offered(engine_policy.CHATTERBOX) else "Kokoro"
        if compatible_base_available is None or compatible_base_available:
            return VenvHealth(
                VENV_REPAIRABLE, "incompatible-python",
                f"The environment runs Python {shown}, which cannot install the "
                f"local {local} voices. A compatible Python is "
                "available, so it can be rebuilt.",
                version=version, ssl=True, tk=has_tk, executes=True)
        return VenvHealth(
            VENV_DEGRADED, "incompatible-python-no-base",
            f"The environment runs Python {shown} and no compatible Python "
            f"({FULL_FEATURE_MIN[0]}.{FULL_FEATURE_MIN[1]}–"
            f"{FULL_FEATURE_BELOW[0]}.{FULL_FEATURE_BELOW[1] - 1}) could be "
            "obtained. Edge TTS and the audio tools work; the local voices do not.",
            version=version, ssl=True, tk=has_tk, executes=True)

    if require_tk and not has_tk and tk_error_is_no_display(caps.get("tk_error", "")):
        return VenvHealth(
            VENV_DEGRADED, "no-display",
            "No display is available to this process, so no window can open here. "
            "That is not a fault of the environment, which was not rebuilt.",
            version=version, ssl=True, tk=False, executes=True)

    if require_tk and not has_tk:
        if compatible_base_available is None or compatible_base_available:
            return VenvHealth(
                VENV_REPAIRABLE, "no-tk",
                "The environment cannot open a window (Tcl/Tk does not start). "
                "It can be rebuilt from a Python that has Tk.",
                version=version, ssl=True, tk=False, executes=True)
        return VenvHealth(
            VENV_DEGRADED, "no-tk-unfixable",
            "The environment cannot open a window (Tcl/Tk does not start) and no "
            "Python with working Tk could be found. The command-line tools still "
            "work.",
            version=version, ssl=True, tk=False, executes=True)

    if venv_integrity.repair_requested(VENV_DIR):
        return VenvHealth(
            VENV_REPAIRABLE, "repair-requested",
            "A repair of the app's environment was requested (Preferences & Data > Repair App Environment). It is "
            "rebuilt from the package files kept in this folder.",
            version=version, ssl=True, tk=has_tk, executes=True)

    damage = venv_integrity.package_damage(VENV_DIR, required=_locked_distributions(version))
    if damage:
        # v0.7.0 acceptance D3: files gone below intact metadata pass every other cheap check. v0.8.2 Phase 4: the
        # repair reinstalls the damaged packages in place from the repair cache first, and rebuilds only if that fails.
        return VenvHealth(
            VENV_REPAIRABLE, "damaged-packages",
            "Some of the app's Python packages are missing or damaged (" + "; ".join(damage) + "). They are "
            "reinstalled from the package files kept in this folder.",
            version=version, ssl=True, tk=has_tk, executes=True)

    return VenvHealth(VENV_HEALTHY, "ok", "The environment is healthy.",
                      version=version, ssl=True, tk=has_tk, executes=True)


def _locked_distributions(version: Optional[tuple]) -> tuple[str, ...]:
    """Names of every package the environment's current receipt says its sync installed -- so each one must still be
    installed. Empty without a current receipt (nothing then says what must be there; the launch syncs first)."""
    return tuple(entry.split("==", 1)[0] for entry in receipt_distributions())


# ===========================================================================
#  Kokoro self-heal (probe + offline repair of the Kokoro engine's own environment)
# ===========================================================================
# v0.8.2 Phase 5C: Kokoro's packages live only in ``.venv-engines/kokoro`` (``shared.kokoro_env``), built by uv from
# ``scripts/tts/engines/kokoro`` through the app's shared package cache; the app's own ``.venv`` no longer holds them.
# The launcher proves and self-heals that environment exactly as it proved and healed the Kokoro packages of the base
# before: offline only (a launch never downloads for Kokoro; the voice setup does, with consent).
#: The distributions a Kokoro self-heal reinstalls (with whatever else fails its RECORD check).
KOKORO_DISTS = kokoro_env.REPAIR_DISTS

# Every Kokoro subprocess this module launches opens with these lines. Building a
# KPipeline is what first initializes eSpeak NG in native code, and on an
# installation whose paths are too long for eSpeak's fixed data-path buffer that
# initialization exits the process outright (see shared/espeak_data.py). Setup and
# runtime therefore apply the *same* contract in the same place — after the kokoro
# import, before the pipeline is built — rather than one hack each.
KOKORO_SUBPROCESS_PREAMBLE = (
    "import sys\n"
    f"sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n"
    "from shared import espeak_data\n"
)


#: Per-environment record of the last Kokoro dependency proof, inside the Kokoro environment (so a rebuilt environment
#: never inherits it). ``tts/kokoro_synth.py`` deletes it (by the same name, under the worker's ``sys.prefix``: the same
#: environment) when a real synthesis cannot load the
#: pipeline, so the next launch proves again instead of trusting a stale success.
KOKORO_PROOF_NAME = ".kokoro-proof.json"
#: A successful proof is trusted as long as the general import proof is.
KOKORO_PROOF_MAX_AGE_S = IMPORT_PROOF_MAX_AGE_DAYS * 86400
#: A failed proof is trusted for a day: long enough that a policy-blocked native file is not retried (and the repair
#: not rerun) on every launch, short enough that a fixed machine recovers without the user doing anything.
KOKORO_FAILED_PROOF_MAX_AGE_S = 86400
#: The proof imports torch; a first import in a brand-new venv is slow (see ``IMPORT_PROBE_TIMEOUT_S``).
KOKORO_PROOF_TIMEOUT_S = 300

# The proof: import the whole synthesis chain (kokoro -> torch, misaki -> spaCy -> srsly, soundfile, scipy) and, when
# spaCy's English model is already installed, build the English G2P exactly as a real pipeline does -- spaCy model,
# srsly, eSpeak NG -- but with no Kokoro model (model=False) and the Hugging Face hub offline, so it never downloads
# anything. Missing model weights are reported separately: they are an optional download, not a broken install. They
# are read from the app's own verified model store (``tts.model_assets``); until v0.8.2 Phase 6 they were looked up in
# the Hugging Face ``refs/`` layout, which that store does not keep, so installed weights were reported missing.
_KOKORO_PROOF = (
    "import os, sys, json\n"
    "os.environ['HF_HUB_OFFLINE'] = '1'\n"
    f"sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n"
    "stage = 'import'\n"
    "try:\n"
    "    import soundfile, scipy, srsly, spacy, misaki.en\n"
    "    from kokoro import KPipeline\n"
    "    from shared import espeak_data\n"
    "    stage = 'pipeline'\n"
    "    english = spacy.util.is_package('en_core_web_sm')\n"
    "    if english:\n"
    "        espeak_data.configure()\n"
    "        KPipeline(lang_code='a', repo_id='hexgrad/Kokoro-82M', model=False)\n"
    "    try:\n"
    "        from tts import model_assets\n"
    "        model_assets.kokoro_model_paths()\n"
    "        weights = True\n"
    "    except Exception:\n"
    "        weights = False\n"
    "except BaseException as exc:\n"
    "    print('BROKEN:' + json.dumps({'stage': stage, 'type': type(exc).__name__, 'error': str(exc)}))\n"
    "    sys.exit(1)\n"
    "print('OK:' + json.dumps({'english_model': english, 'weights': weights}))\n"
)


def kokoro_failure_message(detail: str) -> str:
    """Plain-language reason for a failed Kokoro proof; the raw detail goes to the log, not here."""
    lowered = detail.lower()
    if "application control" in lowered or "4551" in lowered:
        return ("Windows Application Control (Smart App Control or a company policy) blocked one of the files the "
                "Kokoro voices need, so they cannot run on this computer as it is set up. Reinstalling the same "
                "files does not change that decision")
    if "dll load failed" in lowered or "cannot load library" in lowered or "winerror 126" in lowered:
        return "a library the Kokoro voices need is installed but could not be loaded"
    if "modulenotfounderror" in lowered or "no module named" in lowered:
        return "a component the Kokoro voices need is missing"
    if lowered.startswith("missing:"):
        return "the Kokoro voice packages are not installed"
    return "the Kokoro voice components are installed but failed to start"


def kokoro_packages_present(venv_py: Path) -> tuple[bool, str]:
    """Cheap **presence** probe for kokoro + soundfile + scipy. Returns ``(ok, reason)``.

    ``find_spec`` (does not import torch) is fast enough for every launch, but it is presence only: a package
    whose native extension Windows refuses to load still has a spec. ``kokoro_is_healthy`` adds the real proof.
    """
    probe = (
        "import importlib.util as u, sys; "
        "mods = ['kokoro', 'soundfile', 'scipy']; "
        "missing = [m for m in mods if u.find_spec(m) is None]; "
        "print('MISSING:' + ','.join(missing) if missing else 'OK'); "
        "sys.exit(0 if not missing else 1)"
    )
    try:
        r = _child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=30, **_hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out == "OK":
            return True, "ok"
        return False, out or (r.stderr or "").strip() or "unknown"
    except Exception as exc:
        return False, f"probe failed: {exc!r}"


def prove_kokoro_dependencies(venv_py: Path) -> tuple[Optional[bool], str, dict]:
    """Really import Kokoro's synthesis chain and build its English G2P, offline. Returns ``(ok, detail, facts)``.

    Tri-state like ``prove_required_imports``: ``None`` means the probe itself could not run or finish (a cold
    first import can be very slow), which is not evidence of a broken install. ``facts`` says whether spaCy's
    English model and the Kokoro weights are already on this computer; neither being absent is a failure.
    """
    env = os.environ.copy()
    hf_cache = RESOURCES_DIR / "models" / "huggingface"
    env["HF_HOME"] = env.get("HF_HOME") or str(hf_cache)
    env.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_cache / "hub"))
    env["HF_HUB_OFFLINE"] = "1"
    try:
        r = _child_run([str(venv_py), "-c", _KOKORO_PROOF], capture_output=True, text=True,
                           timeout=KOKORO_PROOF_TIMEOUT_S, env=env, **_hidden())
    except subprocess.TimeoutExpired:
        return None, f"the Kokoro proof did not finish within {KOKORO_PROOF_TIMEOUT_S} s", {}
    except OSError as exc:
        return None, f"the Kokoro proof could not run: {exc!r}", {}
    lines = (r.stdout or "").strip().splitlines()
    last = lines[-1] if lines else ""
    try:
        if r.returncode == 0 and last.startswith("OK:"):
            return True, "ok", json.loads(last[3:])
        if last.startswith("BROKEN:"):
            info = json.loads(last[7:])
            return False, f"{info.get('stage')}: {info.get('type')}: {info.get('error')}", {}
    except ValueError:
        pass
    tail = (r.stderr or "").strip().splitlines()[-3:]
    # A native crash (no Python traceback) is still a real failure to start the engine.
    return False, f"exit {r.returncode}: " + (" | ".join(tail) or last or "no output"), {}


def kokoro_proof_path() -> Path:
    return kokoro_env.env_dir(REPO_ROOT) / KOKORO_PROOF_NAME


def _kokoro_pins() -> str:
    """The Kokoro engine's lock identity (its ``uv.lock`` hash, line endings normalised), or ``""``."""
    identity = engine_env.lock_identity(REPO_ROOT, kokoro_env.KEY) or {}
    return str(identity.get("uv_lock_sha256") or "")


def _kokoro_interpreter_identity() -> Optional[list]:
    """``[path, size, mtime_ns]`` of the Kokoro environment's interpreter (a rebuilt environment writes a new one)."""
    py = kokoro_env.python(REPO_ROOT)
    try:
        stat = py.stat()
        return [str(py), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return None


def record_kokoro_proof(ok: bool, detail: str, *, after_repair: bool = False) -> None:
    """Remember a completed proof (success or failure) for these pins and this interpreter. Never fatal."""
    try:
        if not kokoro_proof_path().parent.is_dir():
            return  # no Kokoro environment: nothing to vouch for (never creates the folder)
        kokoro_proof_path().write_text(json.dumps({
            "ok": bool(ok), "detail": detail, "after_repair": bool(after_repair),
            "requirements_sha256": _kokoro_pins(),
            "interpreter": _kokoro_interpreter_identity(),
            "proved_at": time.time(),
        }, indent=2), encoding="utf-8")
    except OSError:
        pass  # an unrecorded proof is simply repeated next launch


def current_kokoro_proof() -> Optional[dict]:
    """The recorded proof if it still applies (same pins, same interpreter, fresh enough), else None."""
    try:
        payload = json.loads(kokoro_proof_path().read_text(encoding="utf-8"))
        if payload.get("requirements_sha256") != _kokoro_pins():
            return None
        if payload.get("interpreter") != _kokoro_interpreter_identity():
            return None
        age = time.time() - float(payload["proved_at"])
        limit = KOKORO_PROOF_MAX_AGE_S if payload.get("ok") is True else KOKORO_FAILED_PROOF_MAX_AGE_S
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    return payload if 0 <= age <= limit else None


def kokoro_is_healthy(venv_py: Path) -> tuple[Optional[bool], str]:
    """Can the Kokoro voices actually run in this environment (the Kokoro engine's own, since v0.8.2 Phase 5C)?
    Returns ``(ok, reason)``.

    Tri-state, like ``prove_kokoro_dependencies``: ``True`` is proved healthy, ``False`` is proved (or known) broken,
    and ``None`` is **unverified** -- the proof timed out or could not run, which is not evidence either way. Callers
    must not treat ``None`` as healthy, and must not repair, reinstall or download because of it. It is never
    recorded, so the next launch simply proves again and a completed proof replaces the unverified state.

    Presence is checked on every launch (cheap). The real proof runs only when no recorded proof applies: after
    setup, a repair, a requirements change, a new interpreter, a failed real synthesis (which deletes the record), or
    after the record ages out. So the healthy launch costs one small subprocess and a file read.
    """
    present, reason = kokoro_packages_present(venv_py)
    if not present:
        return False, reason
    recorded = current_kokoro_proof()
    if recorded is not None:
        return recorded["ok"] is True, "ok" if recorded["ok"] is True else str(recorded.get("detail"))
    proved, detail, _facts = prove_kokoro_dependencies(venv_py)
    if proved is None:
        return None, f"could not be verified; the proof will be retried ({detail})"
    record_kokoro_proof(proved, detail)
    return proved, detail


def kokoro_unverified_message(detail: str) -> str:
    """Launch notice for an inconclusive Kokoro check: honest that it is unknown, and says what happens next."""
    return (f"The local Kokoro AI voices could not be verified this time ({detail}). They may work normally; the check "
            "is repeated each launch until it completes, and nothing was reinstalled or downloaded. If a Kokoro "
            "voice fails, restart the app. Edge TTS and the other voices are unaffected.")


def kokoro_repair_is_worthwhile() -> bool:
    """False while a repair has already run and its proof still failed (for these pins, today).

    Reinstalling identical pinned files cannot change an Application Control decision, so the launch does not
    rerun the installer (or reload a blocked file) every time; it says what is wrong instead.
    """
    recorded = current_kokoro_proof()
    return not (recorded is not None and recorded.get("ok") is False and recorded.get("after_repair"))


def _kokoro_runner(log: Callable[[str], None]):
    """``shared.kokoro_env``'s uv runner for the launcher: :func:`_uv` (contained, stoppable) on the Kokoro environment."""
    folder = kokoro_env.env_dir(REPO_ROOT)

    def run(command: list, offline: bool) -> tuple[int, list[str]]:
        return _uv(list(command), offline=offline, log=log, env_dir=folder)

    return run


def rebuild_kokoro_engine(log: Callable[[str], None], *, reinstall: tuple = ()) -> "kokoro_env.Result":
    """Make the Kokoro engine's own environment whole again from the files kept on this computer: offline only (a
    launch never downloads for Kokoro; Install & Continue does, with consent). Records the proof's outcome."""
    result = kokoro_env.build(REPO_ROOT, _kokoro_runner(log), prove=prove_kokoro_dependencies,
                              ask_download=lambda why: False, log=log, reinstall=reinstall)
    if result.ok:
        record_kokoro_proof(True, "ok", after_repair=True)
    return result


def kokoro_offline_hint(result: "kokoro_env.Result") -> str:
    """What a person reads when the Kokoro engine could not be made whole at launch."""
    if result.needs_download:
        return ("The local Kokoro AI voices need files that are not kept on this computer. Choose a Kokoro voice and "
                "Install & Continue to reinstall them (it shows the download first). Edge TTS and the other voices "
                "still work.")
    return (f"The local Kokoro AI voices are unavailable: {result.message}. Choose a Kokoro voice and Install & "
            "Continue to reinstall them. Edge TTS and the other voices still work.")


def ensure_kokoro_installed(venv_py: Path, log: Callable[[str], None]) -> Optional[bool]:
    """Repair the Kokoro engine's own environment with the app's one package installer (uv, offline).

    Returns ``True`` when proved working, ``False`` when the repair or its proof failed, and ``None`` when the
    packages installed but the proof could not finish: unverified, so neither claimed as working nor recorded as a
    failed repair (the next launch proves again; an unfinished proof is never a reason to reinstall).

    This is the *self-heal* path (v0.8.2 Phase 5C: of ``.venv-engines/kokoro``, ``shared.kokoro_env``): a locked uv
    sync that reinstalls the Kokoro stack and anything whose files no longer match their RECORD, from the app's
    package cache, never a hand-kept package list, so every qualified pin applies, notably ``srsly==2.5.3``, which a
    resolver left to itself replaced with a build Smart App Control blocks. ``log`` is the same callable the rest of
    the bootstrap uses, so output is tee'd to the setup log and the repair dialog's live log pane. The result is
    recorded, so a failed repair is not repeated on every launch. No model weights are downloaded here.
    """
    log("Repairing the Kokoro voice components…")
    try:
        result = rebuild_kokoro_engine(log, reinstall=KOKORO_DISTS)
        if not result.ok:
            log(f"  {result.message}")
            if result.installed and result.proved is None:
                return None  # unverified: neither working nor a failed repair; the next launch proves again
            record_kokoro_proof(False, result.message or "the Kokoro components could not be reinstalled",
                                after_repair=True)
            return False
        if not result.facts.get("weights"):
            log("  Kokoro model weights are not installed yet; the voice setup installs them (it asks first).")
        return True
    except Exception as exc:
        log(f"ensure_kokoro_installed failed: {exc!r}")
        record_kokoro_proof(False, f"repair could not run: {exc!r}", after_repair=True)
        return False


def migrate_kokoro_out_of_base(log: Callable[[str], None]) -> Optional["kokoro_env.Result"]:
    """v0.8.2 Phase 5C, before an update's base sync removes the Kokoro packages an earlier version kept in ``.venv``:
    build the Kokoro engine's own environment first, offline from the app's package cache (which holds exactly those
    packages, so nothing is downloaded). ``None`` when there is nothing to move (no Kokoro in the base, or its own
    environment is already ready). A failure leaves the package cache, the Kokoro model files and the kept spaCy wheel
    as they are; the base sync then goes ahead (the app must stay current and launchable). A half-built environment is
    made whole by the next launch's offline Kokoro check; without one, the Kokoro voices say they need installing and
    Install & Continue builds the environment from the cache (downloading, with consent, only what it lacks)."""
    if kokoro_env.assess(REPO_ROOT).state == kokoro_env.READY or not kokoro_env.base_carries_kokoro(REPO_ROOT):
        return None
    log(venv_layout.shown("Moving the Kokoro voice engine into its own environment (.venv-engines\\kokoro), from the "
                          "files kept on this computer…"))
    return rebuild_kokoro_engine(log)


# ===========================================================================
#  Chatterbox self-heal (probe + offline repair of the Chatterbox engine's own environment)
# ===========================================================================
# v0.8.2 Phase 5D: Chatterbox Turbo's packages live only in ``.venv-engines/chatterbox`` (``shared.chatterbox_env``),
# built by uv from ``scripts/tts/engines/chatterbox`` through the app's shared package cache, exactly as Kokoro's are;
# the app's own ``.venv`` no longer holds them. The launcher moves them out of an earlier version's ``.venv`` before
# the base sync removes them, and makes a not-ready environment whole again offline; a launch never downloads for
# Chatterbox (the voice setup does, with consent) and never runs the torch-importing proof on a healthy launch.
#: The distributions a Chatterbox self-heal reinstalls (with whatever else fails its RECORD check): the engine, its
#: watermarker and the setuptools whose ``pkg_resources`` that watermarker imports (setuptools 82 removed it; see the
#: note in the Chatterbox engine's pyproject.toml). Their versions are its own lock's.
CHATTERBOX_DISTS = chatterbox_env.REPAIR_DISTS

# The exact symbol the published 0.1.7 wheel ships. The package root exports only
# ChatterboxTTS / ChatterboxVC / ChatterboxMultilingualTTS, so the import shown in
# the upstream docs (`from chatterbox import ChatterboxTurboTTS`) does not work.
_CHATTERBOX_PROBE = (
    "import importlib.util as u, sys\n"
    "mods = ['chatterbox', 'torch', 'torchaudio', 'librosa']\n"
    "missing = [m for m in mods if u.find_spec(m) is None]\n"
    "if missing:\n"
    "    print('MISSING:' + ','.join(missing))\n"
    "    sys.exit(1)\n"
    "try:\n"
    "    import chatterbox.tts_turbo as turbo\n"
    "except Exception as exc:\n"
    "    print('BROKEN:chatterbox.tts_turbo %r' % (exc,))\n"
    "    sys.exit(1)\n"
    "if not hasattr(turbo, 'ChatterboxTurboTTS'):\n"
    "    print('BROKEN:ChatterboxTurboTTS is not exported by this release')\n"
    "    sys.exit(1)\n"
    "print('OK')\n"
)


#: The proof imports torch; a first import in a brand-new environment is slow.
CHATTERBOX_PROOF_TIMEOUT_S = 300


def chatterbox_is_healthy(venv_py: Path) -> tuple[bool, str]:
    """Probe *venv_py* (the Chatterbox engine's own interpreter since v0.8.2 Phase 5D) for the engine. Returns
    ``(ok, reason)``.

    Unlike ``kokoro_is_healthy`` this genuinely imports ``chatterbox.tts_turbo``
    and checks the class, because a resolvable-but-unusable install is the exact
    failure mode this engine has (see the setuptools note above). That costs a few
    seconds and pulls in torch, so it is deliberately **not** on the every-launch
    fast path — it runs from setup and repair only. No weights are downloaded and
    no model is constructed.
    """
    try:
        r = _child_run(
            [str(venv_py), "-c", _CHATTERBOX_PROBE],
            capture_output=True, text=True, timeout=CHATTERBOX_PROOF_TIMEOUT_S, **_hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out == "OK":
            return True, "ok"
        return False, out or (r.stderr or "").strip() or "unknown"
    except Exception as exc:
        return False, f"probe failed: {exc!r}"


def prove_chatterbox_dependencies(venv_py: Path) -> tuple[Optional[bool], str, dict]:
    """``shared.chatterbox_env``'s proof: the Chatterbox import probe in the engine's own interpreter, with the Hugging
    Face hub offline. Tri-state like ``prove_kokoro_dependencies``: ``None`` when the probe could not run or finish."""
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    try:
        r = _child_run([str(venv_py), "-c", _CHATTERBOX_PROBE], capture_output=True, text=True,
                       timeout=CHATTERBOX_PROOF_TIMEOUT_S, env=env, **_hidden())
    except subprocess.TimeoutExpired:
        return None, f"the Chatterbox proof did not finish within {CHATTERBOX_PROOF_TIMEOUT_S} s", {}
    except OSError as exc:
        return None, f"the Chatterbox proof could not run: {exc!r}", {}
    out = (r.stdout or "").strip().splitlines()
    last = out[-1] if out else ""
    if r.returncode == 0 and last == "OK":
        return True, "ok", {}
    tail = (r.stderr or "").strip().splitlines()[-3:]
    return False, last or (f"exit {r.returncode}: " + (" | ".join(tail) or "no output")), {}


def _chatterbox_runner(log: Callable[[str], None]):
    """``shared.chatterbox_env``'s uv runner for the launcher: :func:`_uv` (contained, stoppable) on its environment."""
    folder = chatterbox_env.env_dir(REPO_ROOT)

    def run(command: list, offline: bool) -> tuple[int, list[str]]:
        return _uv(list(command), offline=offline, log=log, env_dir=folder)

    return run


def rebuild_chatterbox_engine(log: Callable[[str], None], *, reinstall: tuple = ()) -> "chatterbox_env.Result":
    """Make the Chatterbox engine's own environment whole again from the files kept on this computer: offline only (a
    launch never downloads for Chatterbox; Install & Continue does, with consent)."""
    return chatterbox_env.build(REPO_ROOT, _chatterbox_runner(log), prove=prove_chatterbox_dependencies,
                                ask_download=lambda why: False, log=log, reinstall=reinstall)


def chatterbox_offline_hint(result: "chatterbox_env.Result") -> str:
    """What a person reads when the Chatterbox engine could not be made whole at launch."""
    if result.needs_download:
        return ("The Chatterbox Turbo voices need files that are not kept on this computer. Choose a Chatterbox voice "
                "and Install & Continue to reinstall them (it shows the download first). Edge TTS and the other "
                "voices still work.")
    return (f"The Chatterbox Turbo voices are unavailable: {result.message}. Choose a Chatterbox voice and Install & "
            "Continue to reinstall them. Edge TTS and the other voices still work.")


def ensure_chatterbox_installed(venv_py: Path, log: Callable[[str], None]) -> bool:
    """Repair the Chatterbox engine's own environment (v0.8.2 Phase 5D: ``.venv-engines/chatterbox``) offline from the
    app's package cache, reinstalling :data:`CHATTERBOX_DISTS` and anything whose files fail their RECORD, then proving
    it in its own interpreter. *venv_py* is that interpreter (the proof's; the build knows its own place)."""
    log(f"Repairing the Chatterbox voice components ({', '.join(CHATTERBOX_DISTS)} and anything damaged, from the "
        "files kept on this computer)…")
    try:
        result = rebuild_chatterbox_engine(log, reinstall=CHATTERBOX_DISTS)
        log(f"  Chatterbox repair: {result.message}")
        return bool(result.ok)
    except Exception as exc:
        log(f"ensure_chatterbox_installed failed: {exc!r}")
        return False


def migrate_chatterbox_out_of_base(log: Callable[[str], None]) -> Optional["chatterbox_env.Result"]:
    """v0.8.2 Phase 5D, before an update's base sync removes the Chatterbox packages an earlier version kept in
    ``.venv``: build the Chatterbox engine's own environment first, offline from the app's package cache (which holds
    exactly those packages, so nothing is downloaded) -- but only where Chatterbox was set up (its model is installed,
    ``chatterbox_env.model_present``) on a platform that offers it. ``None`` when there is nothing to move. A failure
    leaves the package cache, the model and the reference recordings as they are; the base sync then goes ahead (the
    app must stay current and launchable), the Chatterbox voices say they need installing, and Install & Continue
    builds the environment from the cache (downloading, with consent, only what it lacks)."""
    if not chatterbox_migration_due():
        return None
    log(venv_layout.shown("Moving the Chatterbox Turbo voice engine into its own environment "
                          "(.venv-engines\\chatterbox), from the files kept on this computer…"))
    return rebuild_chatterbox_engine(log)


def chatterbox_migration_due() -> bool:
    """Whether :func:`migrate_chatterbox_out_of_base` would move anything (cheap: no process is started)."""
    return (engine_policy.is_offered(engine_policy.CHATTERBOX)
            and chatterbox_env.base_carries_chatterbox(REPO_ROOT)
            and chatterbox_env.model_present(REPO_ROOT)
            and chatterbox_env.assess(REPO_ROOT).state != chatterbox_env.READY)




# ===========================================================================
#  Subprocess helper (hide console windows on Windows)
# ===========================================================================
# ===========================================================================
#  Install-folder depth (Windows path-length limits)
# ===========================================================================
#: The deepest native library (.dll/.pyd) the app's environments hold, measured below the app's folder with its
#: separator, plus a margin. Windows' DLL loader refuses a longer path even when long paths are enabled, which surfaces
#: as "DLL load failed ... The filename or extension is too long" deep inside an engine. Measured 2026-11-13 on HOME-PC
#: and on a cold install made by the first-run window: 120 in .venv itself and 132 in .venv/engines/qwen3
#: (scikit-learn's deepest extension). The earlier 128 was right while Qwen3 was a sibling folder (124 there) and was
#: not raised when the engine moved inside .venv (v0.7.0 P04C), so a folder of 128-131 characters was accepted although
#: that library could not have loaded in it. (The OmniVoice engine, deeper again at .venv/engines/omnivoice, has its
#: own stricter limit, applied only to its own install: ``tts.omnivoice_runtime.install_depth_problem``.)
DEEPEST_NATIVE_LIBRARY_CHARS = 136
#: The deepest file of any kind (165 characters, in .venv/engines/qwen3) plus a margin: the limit for every file when
#: Windows long-path support is switched off (its default on many computers). v0.8.2 Phase 4, measured 2026-11-27 on
#: this exact lock: a uv-built .venv reaches 155 (native 120), the managed Python 164 (a pip .pyc it never imports).
#: The repair cache reaches 171 (a torch header under files\runtime-data\uvc\archive-v0\<entry>\; natives 147), but
#: only uv reads or writes it, and uv (Rust) switches to \\?\ paths by itself past MAX_PATH; nothing in the app's
#: Python opens or removes a file in it (a test holds that), so it is outside this budget.
DEEPEST_FILE_CHARS = 172
WINDOWS_MAX_PATH = 259


def windows_long_paths_enabled() -> Optional[bool]:
    """Whether Windows long-path support is switched on (``None``: not Windows, or it could not be read)."""
    if not IS_WINDOWS:
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
            return winreg.QueryValueEx(key, "LongPathsEnabled")[0] == 1
    except OSError:
        return None


#: Read here because ``install_path_problem`` has a parameter named ``long_paths`` (kept: callers pass it by name).
LONG_PATHS_README_SECTION = long_paths.README_SECTION
SHORT_FOLDER_EXAMPLE = long_paths.SHORT_FOLDER_EXAMPLE
#: A folder's length as Windows counts it, in UTF-16 units (v0.8.0 independent review R2): never ``len()``.
_windows_length = long_paths.windows_length


def install_path_problem(root: Optional[Path] = None, *, long_paths: Optional[bool] = None) -> str:
    """A sentence for the person when this copy of the app sits too deep for Windows to load it, else ``""``.

    Checked before anything is installed, so a too-deep folder is refused with one clear instruction instead of a
    half-built environment whose engines fail with a cryptic DLL error later. Never changes any Windows setting.
    """
    if not IS_WINDOWS:
        return ""
    root = Path(REPO_ROOT if root is None else root)
    length = _windows_length(str(root))
    enabled = windows_long_paths_enabled() if long_paths is None else long_paths
    limit = WINDOWS_MAX_PATH - (DEEPEST_NATIVE_LIBRARY_CHARS if enabled else DEEPEST_FILE_CHARS)
    if length <= limit:
        return ""
    with_long_paths = WINDOWS_MAX_PATH - DEEPEST_NATIVE_LIBRARY_CHARS
    if enabled:
        other_way = ""
    elif length <= with_long_paths:
        # The first-run window offers this itself (shared.long_paths); a repair, or a setting that could not be
        # read, gets the manual way.
        other_way = (" Or switch on Windows long paths (README.md: \"" + LONG_PATHS_README_SECTION + "\"), restart "
                     f"Windows and start the app again: this folder is then within the limit of {with_long_paths}.")
    else:
        other_way = (f" Switching on Windows long paths would not be enough here (the limit is then {with_long_paths} "
                     "characters).")
    return (f"This copy of the app is in a folder whose path is too long for Windows ({length} characters; it must be "
            f"{limit} or fewer here), so its voice engines could not load. Nothing was installed. Move the whole "
            "\"Audiobook Creation Tool\" folder somewhere shorter, for example " + SHORT_FOLDER_EXAMPLE
            + " or directly in Downloads, and start the app from its new place." + other_way + "\n\nFolder: "
            + str(root))


def app_path_limits() -> "long_paths.Limits":
    """The longest path this copy's folder may have, as Windows comes and with long paths on (the two depth rules)."""
    return long_paths.limits_from(DEEPEST_NATIVE_LIBRARY_CHARS, DEEPEST_FILE_CHARS)


def prove_long_paths(root: Optional[Path] = None) -> "long_paths.ProbeResult":
    """Prove, in a fresh process of the interpreter running setup, that this folder's depth really works."""
    return long_paths.verify_runtime(
        Path(REPO_ROOT if root is None else root),
        deepest_file=max(DEEPEST_FILE_CHARS, long_paths.OMNIVOICE_DEEPEST_FILE_CHARS,
                         long_paths.CHATTERBOX_DEEPEST_FILE_CHARS),
        deepest_native=DEEPEST_NATIVE_LIBRARY_CHARS)


def long_path_runtime_problem(log=None, root: Optional[Path] = None) -> str:
    """Why setup cannot go on in a folder that depends on Windows long paths, else ``""``.

    Asked only after :func:`install_path_problem` accepted the folder, and only where the folder is deeper than Windows
    allows without long paths -- that is, where the depth rule passed *because* the setting reads "on". A registry
    value is not proof: Windows applies it per process, an organisation's policy can put it back, and a setting
    switched on moments ago may need a restart. So a new process is asked whether it has long paths, and it writes a
    file, installs a package and loads a native library as deep as the installation goes (:mod:`shared.long_paths`).
    Anything short of that is a refusal before anything is installed -- never a way round the depth rule."""
    if not IS_WINDOWS:
        return ""
    root = Path(REPO_ROOT if root is None else root)
    if _windows_length(str(root)) <= WINDOWS_MAX_PATH - DEEPEST_FILE_CHARS:
        return ""  # nothing here can pass Windows' ordinary limit: long paths are not needed
    result = prove_long_paths(root)
    if log is not None:
        log.line("Windows long paths (this folder needs them): " + ("checked in a new process and working."
                                                                    if result.ok else "NOT working. " + result.message))
    return "" if result.ok else result.message


def relaunch_setup() -> int:
    """Start first-run setup again in a NEW process and wait for it; its exit code becomes this one's.

    Used once, right after the person switched Windows long paths on from the setup window: Windows applies that
    setting per process, so the process that asked for the change can never see it. The launcher is still waiting on
    this process, so nothing about how setup ends changes."""
    return subprocess.call([sys.executable, str(_THIS), *sys.argv[1:]], cwd=str(REPO_ROOT))


def _hidden() -> dict:
    if not IS_WINDOWS:
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return {"startupinfo": si, "creationflags": subprocess.CREATE_NO_WINDOW}


def _contained() -> bool:
    """v0.8.x P1A: True where setup's children go through :mod:`shared.child_ownership` (macOS and other POSIX).
    Windows keeps its released spawn paths."""
    return not IS_WINDOWS and child_ownership.supported()


_OWNER_SHUTDOWN_REGISTERED = False


def _owner() -> "child_ownership.Owner":
    """This setup process's owner of its children. The orderly shutdown is registered as the last orderly resort;
    containment after a crash or SIGKILL never depends on it (the lifeline does that)."""
    global _OWNER_SHUTDOWN_REGISTERED
    owner = child_ownership.owner(LOG.line)
    if not _OWNER_SHUTDOWN_REGISTERED:
        import atexit

        atexit.register(owner.shutdown)
        _OWNER_SHUTDOWN_REGISTERED = True
    return owner


def _child_run(cmd: list, **kw) -> subprocess.CompletedProcess:
    """``subprocess.run`` of an ACT-authored Python child of setup (a probe, a proof, ``-m venv``, an offline pip).

    POSIX (v0.8.x P1A): a class-A child of :mod:`shared.child_ownership` -- its own process group and the lifeline,
    so it and everything it starts end when this process ends, however it ends. Windows: exactly as before."""
    if not _contained():
        return subprocess.run(cmd, **kw)
    return _owner().run_python(cmd, **kw)


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """Run a command, capturing output, with the console hidden on Windows. On POSIX only ACT-authored Python
    children come here (v0.8.x P1A: Homebrew is never run), contained by :func:`_child_run`."""
    if not _contained():
        return subprocess.run(cmd, capture_output=True, text=True, **{**_hidden(), **kw})
    return _child_run(cmd, capture_output=True, text=True, **kw)


# ===========================================================================
#  Capability probes (tkinter / ssl / venv / functional Tcl-Tk / ffprobe)
# ===========================================================================
def _as_argv(py) -> list[str]:
    return [str(x) for x in py] if isinstance(py, list) else [str(py)]


def _probe_import(py, module: str, timeout: float = 30) -> bool:
    """Return True if ``<py> -c 'import <module>'`` exits 0 within *timeout* s.

    30 s suits the stdlib capability probes on a base interpreter; checking an
    installed package passes :data:`IMPORT_PROBE_TIMEOUT_S` instead.
    """
    try:
        return _run(_as_argv(py) + ["-c", f"import {module}"],
                    timeout=timeout).returncode == 0
    except Exception:
        return False


def _tcl_tk_ok(py) -> bool:
    """True only if Tk can actually *initialize* (not merely import, and not Tcl alone).

    Same proof as the venv probe (``_TK_PROOF_LINES``), bounded by ``TK_PROOF_TIMEOUT_S``; a timeout counts as no Tk.
    """
    try:
        return _run(_as_argv(py) + ["-c", "\n".join(_TK_PROOF_LINES)],
                    timeout=TK_PROOF_TIMEOUT_S).returncode == 0
    except Exception:
        return False


def probe_capabilities(py) -> dict:
    """Test an interpreter for everything the GUI/app needs."""
    return {
        "tkinter": _probe_import(py, "tkinter"),
        "ssl": _probe_import(py, "ssl"),
        "venv": _probe_import(py, "venv"),
        "tcl_tk_functional": _tcl_tk_ok(py),
    }


def _ffprobe_available() -> bool:
    if shutil.which("ffprobe"):
        return True
    exe = BIN_DIR / ("ffprobe.exe" if IS_WINDOWS else "ffprobe")
    return exe.exists()


def preflight_report(py, log: "SetupLog") -> dict:
    """Log a human-readable capability table for the chosen interpreter."""
    caps = probe_capabilities(py)

    def mark(ok: bool) -> str:
        return "[OK]" if ok else "[XX]"

    log.line("Preflight report:")
    log.line(f"  {mark(sys.version_info[:2] >= (3, 11))} Python >= 3.11")
    log.line(f"  {mark(caps['venv'])} venv support")
    log.line(f"  {mark(caps['tkinter'])} tkinter import")
    log.line(f"  {mark(caps['tcl_tk_functional'])} Tcl/Tk functional")
    log.line(f"  {mark(caps['ssl'])} ssl support")
    # "found", not "ready": this report runs *before* ``ensure_ffmpeg`` proves
    # anything, and calling a located binary ready is the exact overstatement
    # Phase 15 removed. The verified line is written by ``ensure_ffmpeg``.
    pair = ffmpeg_health.pair_in(BIN_DIR) or next(
        iter(ffmpeg_health.discover_pairs()), None)
    log.line(f"  {mark(pair is not None)} ffmpeg + ffprobe found "
             f"({pair.directory if pair else 'nowhere yet'})")
    return caps


# ===========================================================================
#  Locate / install a suitable Python interpreter for the venv
# ===========================================================================
def find_suitable_python(log: SetupLog, prefer_tk: bool = True) -> Optional[list[str]]:
    """The argv of the app's own uv-managed Python (``APP_PYTHON``) when it is there and runs, else None.

    The environment is built by uv on this interpreter only, which stage 0 installs from ACT's own verified archive
    (v0.8.2 Phase 4 retired the py launcher, python.org and PATH discovery; Phase 6 removed the candidate walk that
    was left around this one interpreter), so a Python that merely happens to be on this computer is never started.
    The running interpreter is taken without a probe when it is the app's own. With ``prefer_tk`` (the GUI path) a
    missing Tk is reported, but the interpreter is still returned: the command line still works. A version outside the
    project's range is returned as a degraded fallback, never as the preferred result. A *list*, because it is an argv.
    """
    log.line("Locating the app's own Python…")
    cur_ver = sys.version_info[:2]
    if sys.executable and is_full_feature_python(cur_ver) and _is_app_python(sys.executable):
        if not prefer_tk or _tcl_tk_ok([sys.executable]):
            log.line(f"  Using the current interpreter: {sys.executable} "
                     f"(Python {cur_ver[0]}.{cur_ver[1]})")
            return [sys.executable]
    argv = [str(APP_PYTHON)]
    ver = _interp_version_argv(argv) if Path(argv[0]).exists() else None
    if ver is None:
        log.line("  No suitable Python found: the app's own Python is missing from this folder or does not run.")
        return None
    ver_str = f"{ver[0]}.{ver[1]}"
    if not is_full_feature_python(ver):
        log.line(f"  No fully compatible Python ({FULL_FEATURE_MIN[0]}.{FULL_FEATURE_MIN[1]}–{FULL_FEATURE_BELOW[0]}."
                 f"{FULL_FEATURE_BELOW[1] - 1}) found; Python {ver_str} is a degraded fallback — local "
                 "Kokoro/Chatterbox voices are unavailable on it.")
        return argv
    if prefer_tk and not _tcl_tk_ok(argv):
        log.line(f"  Using {_shown(argv)} (GUI may be unavailable; the command line still works).")
        return argv
    log.line(f"  Found Python {ver_str}: {_shown(argv)}")
    return argv


def _is_app_python(executable) -> bool:
    """True when ``executable`` is this installation's own base Python (``APP_PYTHON``), however it is spelled
    (``python3`` and ``python`` are links to ``python3.12`` in the standalone build)."""
    try:
        return os.path.samefile(os.path.realpath(executable), os.path.realpath(APP_PYTHON))
    except OSError:
        return False


def _shown(argv: list[str]) -> str:
    """Render an argv for a log line without pretending it is a command string."""
    return " ".join(argv)


def _interp_version_argv(argv: list[str]) -> Optional[tuple[int, int]]:
    try:
        r = _run(argv + ["-c",
                 "import sys;print('%d.%d' % sys.version_info[:2])"], timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            major, minor = r.stdout.strip().split(".")
            return int(major), int(minor)
    except Exception:
        pass
    return None


def install_python(log: SetupLog, prefer_tk: bool = True) -> Optional[list[str]]:
    """Attempt to install Python 3.12, then re-locate it. Returns argv or None."""
    if IS_WINDOWS:
        # v0.8.2 Phase 4: nothing is installed on the computer. Stage 0 (Setup_and_Run-audiobook-creation-tool.bat ->
        # bootstrap_host.ps1, or bootstrap_host_fallback.cmd when PowerShell cannot run) installs the app's own Python
        # into this folder with the pinned uv, from ACT's own verified archive, with consent for any download.
        log.line("  The app's own Python is provided by Setup_and_Run-audiobook-creation-tool.bat; run it to "
                 "download it into this folder.")
    elif IS_MAC:
        # v0.8.x P1A (D1/D2): the same portable layout. Stage 0 (Setup_and_Run-audiobook-creation-tool.command ->
        # bootstrap_host_macos.sh) downloads the app's own Python into this folder, with consent; nothing else is
        # installed and Homebrew is never used.
        log.line("  The app's own Python is provided by Setup_and_Run-audiobook-creation-tool.command; run it to "
                 "download it into this folder.")
    # Re-probe regardless (the installer may have succeeded).
    return find_suitable_python(log, prefer_tk=prefer_tk)


# ===========================================================================
#  Setup steps
# ===========================================================================
def venv_creation_cut_short(venv_dir: Optional[Path] = None) -> bool:
    """v0.8.x P1A (macOS): True when an environment's creation was cut short.

    ``python -m venv`` makes ``lib/python3.X/site-packages`` first and installs pip into it last (ensurepip), and pip
    writes its own ``RECORD`` only once it is installed. A setup killed in between leaves an interpreter with ssl and
    Tk and no pip -- every other check passes, the package reconcile then fails, and every later launch repeats it
    (found by the P1A SIMULATED interruption run). The existing authority, pip's own record, decides; nothing new is
    written. Without that folder there is no evidence either way, and the answer is False."""
    venv_dir = VENV_DIR if venv_dir is None else Path(venv_dir)
    sites = sorted((venv_dir / "lib").glob("python3*/site-packages"))
    if not sites:
        return False
    return not any(sites[-1].glob("pip-*.dist-info/RECORD"))


def create_venv(py_argv: list[str], log: SetupLog) -> bool:
    """Create an empty ``.venv`` on the app's managed interpreter with the pinned uv (v0.8.2 Phase 4); the packages
    follow in one locked sync. ``py_argv`` is the interpreter :func:`find_suitable_python` proved, which is always
    ``APP_PYTHON``: uv itself is told only the exact version, with managed Pythons only."""
    log.line(f"Creating virtual environment at {VENV_DIR}…")
    problem = uv_runner.uv_problem(REPO_ROOT)
    if problem:
        log.line(f"  ERROR creating venv: {problem}. {_UV_FROM_LAUNCHER}")
        return False
    if py_argv and not app_python.is_own_base(REPO_ROOT, py_argv[0]):
        log.line(f"  ERROR creating venv: {py_argv[0]} is not the app's own Python.")
        return False
    try:
        command = uv_runner.venv_command(REPO_ROOT, VENV_DIR)
    except uv_runner.TargetRefused as exc:
        log.line(f"  ERROR creating venv: {exc}")
        return False
    code, lines = _uv(command, offline=True, log=lambda line: None, env_dir=None)
    if code != 0:
        log.line("  ERROR creating venv: " + (" ".join(lines[-3:]) or f"uv exit {code}"))
        return False
    log.line("  Virtual environment created.")
    return True


#: Where a previous environment waits while its replacement is being proved.
VENV_ASIDE_SUFFIX = ".replaced"


def _venv_aside_path() -> Path:
    return VENV_DIR.with_name(VENV_DIR.name + VENV_ASIDE_SUFFIX)


#: Where a superseded environment is deleted from. Never restored: a leftover there is only ever finished off.
VENV_DISCARD_SUFFIX = ".discarded"


def _venv_discard_path() -> Path:
    return VENV_DIR.with_name(VENV_DIR.name + VENV_DISCARD_SUFFIX)


def unfinished_replacement() -> bool:
    """An earlier environment repair stopped part-way and left its aside (``.venv.replaced``) behind.

    Only a repair, on a base interpreter and never this environment's own, can settle that
    (:func:`recover_interrupted_replacement`). A candidate interrupted after its interpreter was built but before its
    packages were proved can already run, so the health check alone called it healthy, and the launch path then ran
    and reconciled packages into it while the environment it replaced -- and any Qwen3 engine it held -- stayed set
    aside (found on HOME-PC 2026-10-30 by a real interrupted repair). The launch paths hand over instead.

    The one state recovery deliberately leaves alone (both environments hold a separately installed engine) is not
    reported, so it can never become a repair on every launch.
    """
    aside = _venv_aside_path()
    if not os.path.lexists(aside):
        return False
    return not (VENV_DIR.exists() and venv_layout.holds_environments(aside)
                and venv_layout.holds_environments(VENV_DIR))


def _qwen3_lock_dir() -> Path:
    """The Qwen3 runtime folder of the copy of the app this ``.venv`` belongs to (``tts.qwen3_runtime.runtime_dir``).

    Derived from the environment's own location, not ``REPO_ROOT``, so it is always the folder whose locks the users
    of the engine this transaction would move actually hold.
    """
    return engine_lease.runtime_dir(VENV_DIR.parent)


def _take_engine_lease(log, refused_prefix: str) -> tuple[Optional[engine_lease.EnvironmentLease], Optional[str]]:
    """Before ANY change to the environment: the right to move what it holds, or will hold, under ``engines/``.

    (lease, refusal). v0.7.0 P04C. P04B proved that a running engine does not stop its parent being renamed aside
    (Windows allows that while its programs are mapped), so the engine's own locks are the only protection. All of
    ``shared.engine_lease`` is taken now -- before recovery, the aside, the rebuild, commit or rollback -- and the
    caller holds it until the transaction is over. It never waits: busy, denied or uncheckable is an immediate refusal
    with nothing changed.

    Since the canonical Qwen3 engine lives at ``.venv/engines/qwen3`` (P04C Stage 2) the lease is taken even when
    nothing is held there yet: an install creates that folder while it holds ``setup.lock``, so taking ``setup.lock``
    first is what stops a repair setting the parent aside under a first install that has just begun -- and stops a
    first install starting under a repair. A copy whose only engine is the legacy ``.venv-qwen3`` is leased the same
    way, so a repair also waits for that engine's conversion to finish rather than racing a new install.

    v0.8.0: the OmniVoice engine is held in the same folder (``.venv/engines/omnivoice``), so the lease is every lock
    of BOTH engines (``engine_lease.EnvironmentLease``): Qwen3's three -- whose ``setup.lock`` OmniVoice's installer
    takes first too -- then OmniVoice's own ``inference.lock`` and ``engine.lock``. A running OmniVoice conversion or
    worker therefore refuses a repair exactly as a Qwen3 one does.
    """
    # macOS P4C: a Mac offers no Qwen3 voice (``shared.engine_policy``), so these words name only OmniVoice there;
    # Qwen3's folder still holds the setup.lock every install and repair shares, and its lease is taken all the same.
    qwen3 = engine_policy.is_offered(engine_policy.QWEN3)
    lease = engine_lease.EnvironmentLease(VENV_DIR.parent)
    try:
        lease.take()
    except engine_lease.Refused as refused:
        if refused.lock == engine_lease.SETUP_LOCK:  # held by every optional install, whichever voices it is for
            who = "Voices of this copy are being installed or repaired"
        elif refused.engine == engine_lease.OMNIVOICE:
            who = "The OmniVoice voice engine of this copy is in use"
        elif qwen3:
            who = "The Qwen3 voice engine of this copy is in use"
        else:
            who = "The install locks every voice of this copy shares could not be checked"
        log.line(f"  [!!] {who}, so the environment was not touched: {refused}")
        return None, f"{refused_prefix} {refused}"
    except OSError as exc:
        # A lock folder that cannot even be made is not permission to go on: nothing can vouch that the engines are
        # idle, so the environment is left exactly as it is (v0.8.0: there are two such folders now).
        lease.release()
        detail = exc.strerror or str(exc)
        log.line(f"  [!!] The voice engines' locks could not be checked ({detail}), so the environment was not "
                 "touched.")
        engines = "Qwen3 or OmniVoice" if qwen3 else "OmniVoice"
        return None, (f"{refused_prefix} The app could not check whether the {engines} voices are in use "
                      f"({detail}), so the environment was left exactly as it was. Nothing was changed.")
    if qwen3:
        log.line("  The Qwen3 and OmniVoice voice engines are not in use or being installed; they are held still until "
                 "this is finished.")
    else:
        log.line("  The OmniVoice voice engine is not in use or being installed; it is held still until this is "
                 "finished.")
    return lease, None


#: Windows refusals worth one more try: ERROR_ACCESS_DENIED and
#: ERROR_SHARING_VIOLATION, which is what a rename gets while another process
#: (an indexer, a scanner, a file watcher) briefly has the directory open.
#: Measured on HOME-PC, every such refusal had cleared within 2 ms.
_ASIDE_TRANSIENT_WINERRORS = (5, 32)
#: The whole retry window, in seconds. Anything still held after this is not
#: transient, and the repair fails honestly rather than waiting on it.
_ASIDE_RETRY_BUDGET_S = 0.25
_ASIDE_RETRY_DELAYS_S = (0.005, 0.01, 0.02, 0.04, 0.08)
# Seams so the tests can drive the retry with a controlled clock.
_aside_monotonic = time.monotonic
_aside_sleep = time.sleep


def _move_venv_aside(log: SetupLog) -> Optional[Path]:
    """Rename the current venv out of the way. Returns the aside path, or None.

    A rename, not a delete, and on the same volume so it is atomic and cheap.
    The old environment is the only thing standing between the user and a
    machine with nothing on it, so it is not destroyed until its replacement has
    been proved to work.

    An aside that somehow still exists is **never** overwritten — it would be
    someone's last-known-good environment from an interrupted repair. A unique
    name is used instead, so the worst case is disk to clean rather than an
    environment nobody can get back. :func:`recover_interrupted_replacement`
    normally resolves that state before this is reached.

    On Windows a refusal in :data:`_ASIDE_TRANSIENT_WINERRORS` retries the same
    rename a few times inside :data:`_ASIDE_RETRY_BUDGET_S`, re-checking before
    each try that the aside has not appeared meanwhile. Any other error, or a
    refusal that outlasts the window, returns None.
    """
    if not VENV_DIR.exists():
        return None
    aside = _venv_aside_path()
    if aside.exists():
        aside = aside.with_name(f"{aside.name}-{int(time.time())}")
    attempts, error = _replace_retrying(VENV_DIR, aside, appeared=aside.exists)
    if error is None:
        if attempts > 1:
            log.line(f"  Set the existing environment aside on attempt {attempts}.")
        return aside
    # Typically the running interpreter is inside it (Windows locks it).
    log.line(f"  Could not set the existing environment aside "
             f"(attempts: {attempts}): {error}")
    return None


def _replace_retrying(source: Path, destination: Path, *,
                      appeared: Callable[[], bool]) -> tuple[int, Optional[OSError]]:
    """``os.replace`` with the bounded Windows retry. Returns (attempts, the last error or None).

    Retries only on Windows, only for :data:`_ASIDE_TRANSIENT_WINERRORS`, inside
    :data:`_ASIDE_RETRY_BUDGET_S`, and stops as soon as ``appeared()`` says the
    destination now exists. Shared by setting a venv aside and by carrying held
    voice engines between environments, which meet the same brief refusals.
    """
    deadline = _aside_monotonic() + _ASIDE_RETRY_BUDGET_S
    delays = iter(_ASIDE_RETRY_DELAYS_S)
    attempts = 0
    while True:
        attempts += 1
        try:
            os.replace(source, destination)
            return attempts, None
        except OSError as exc:
            error = exc
        delay = next(delays, None)
        if (not IS_WINDOWS
                or getattr(error, "winerror", None) not in _ASIDE_TRANSIENT_WINERRORS
                or delay is None
                or _aside_monotonic() + delay > deadline):
            break
        _aside_sleep(delay)
        if _aside_monotonic() > deadline or appeared():
            break
    return attempts, error


class _NoLog:
    def line(self, text: str) -> None:
        pass


def _carry_held_environments(source: Path, destination: Path, log) -> bool:
    """Move everything ``source`` holds under ``engines/`` to ``destination/engines`` in one rename.

    How an independent child environment kept inside the venv (``shared.venv_layout``; a candidate layout, not
    adopted) survives its parent being replaced: it is renamed back into the environment that will hold it, so it is
    only ever *used* at its one final absolute path. One ``os.replace`` of the whole folder, so the children are in
    exactly one of the two places at every instant. Refused, leaving both sides exactly as they were, when the source
    folder is a link, the destination already holds something (two copies are never merged or chosen between), or the
    rename fails (after the same bounded Windows retry as setting a venv aside). Returns True when ``source`` holds
    nothing afterwards.
    """
    if not venv_layout.holds_environments(source):
        return True
    held, target = venv_layout.engines_dir(source), venv_layout.engines_dir(destination)
    if venv_layout.is_link(held) or venv_layout.held_entries(source) is None:
        log.line(f"  [!!] {source.name}/{held.name} is a link or cannot be read, so it was left exactly where it is.")
        return False
    if os.path.lexists(target):
        log.line(f"  [!!] {source.name} and {destination.name} both hold separately installed voice engines; "
                 "neither was moved or deleted.")
        return False
    if venv_layout.is_link(destination) or not destination.is_dir():
        log.line(f"  [!!] {destination.name} is not a folder that can hold the voice engines; they were left in "
                 f"{source.name}.")
        return False
    attempts, error = _replace_retrying(held, target, appeared=lambda: os.path.lexists(target))
    if error is not None:
        log.line(f"  [!!] Could not move the separately installed voice engines from {source.name} to "
                 f"{destination.name} (attempts: {attempts}): {error}; they were left where they were.")
        return False
    log.line(f"  Moved the separately installed voice engines from {source.name} to {destination.name}.")
    return True


def _restore_venv(aside: Optional[Path], log: SetupLog) -> bool:
    """Put a set-aside environment back. Returns True if the venv is restored.

    Whatever the replacement holds under ``engines/`` goes back with the environment being restored before the
    replacement is deleted; if it cannot, nothing is deleted and both are kept. The replacement's import proof is
    removed first, so a rollback that is itself interrupted is never mistaken for a finished repair.
    """
    if aside is None or not aside.exists():
        return False
    if venv_layout.holds_environments(VENV_DIR) and not _carry_held_environments(VENV_DIR, aside, log):
        log.line("  [!!] Could not restore the previous environment without deleting a separately installed voice "
                 "engine held in the replacement, so both were kept and nothing was deleted.")
        return False
    try:
        import_proof_path().unlink(missing_ok=True)
    except OSError:
        pass
    shutil.rmtree(VENV_DIR, ignore_errors=True)
    try:
        os.replace(aside, VENV_DIR)
        log.line("  Restored the previous environment; nothing was lost.")
        return True
    except OSError as exc:
        log.line(f"  [!!] Could not restore the previous environment: {exc}")
        return False


def _discard_venv_aside(aside: Optional[Path], log=None) -> bool:
    """Delete a superseded environment, never one that still holds a separately installed voice engine.

    Returns False when it had to be kept: it may hold the only copy of that engine.

    It is first renamed to :func:`_venv_discard_path`, a name recovery never restores, so a deletion cut short -- a
    program still has one of its DLLs mapped, the process dies -- can only ever be finished off, never mistaken for
    the last-known-good environment. Anything left is said in the log and returns False, never a quiet success
    (v0.7.0 P04B saw 17 mapped DLLs survive a "successful" repair). A rename refused because a program has a file in
    it open keeps it whole, under its own name.
    """
    if aside is None:
        return True
    log = log or _NoLog()
    if venv_layout.holds_environments(aside):
        log.line(f"  [!!] Kept {aside.name}: it still holds a separately installed voice engine "
                 "that could not be moved back, so it was not deleted.")
        return False
    doomed = _venv_discard_path()
    if os.path.lexists(doomed):
        _finish_discarding(log)  # an earlier leftover first
        if os.path.lexists(doomed):
            doomed = doomed.with_name(f"{doomed.name}-{int(time.time())}")
    attempts, error = _replace_retrying(aside, doomed, appeared=lambda: os.path.lexists(doomed))
    if error is not None:
        log.line(f"  [!!] Could not delete the previous environment {aside.name} (attempts: {attempts}): {error}. "
                 "A program probably still has a file in it open; it was kept whole and is removed the next time "
                 "the environment is repaired.")
        return False
    shutil.rmtree(doomed, ignore_errors=True)
    if os.path.lexists(doomed):
        log.line(f"  [!!] Part of the previous environment could not be deleted (a program probably still has files "
                 f"in it open). What is left is in {doomed.name}; it is never used again and is removed the next "
                 "time the environment is repaired.")
        return False
    return True


def _finish_discarding(log) -> None:
    """Finish deleting what an earlier discard left in :func:`_venv_discard_path`. Never restored, never used."""
    doomed = _venv_discard_path()
    if not os.path.lexists(doomed):
        return
    if venv_layout.is_link(doomed) or venv_layout.holds_environments(doomed):
        log.line(f"  [!!] Kept {doomed.name}: it is a link or holds a separately installed voice engine, so it was "
                 "not deleted.")
        return
    shutil.rmtree(doomed, ignore_errors=True)
    if os.path.lexists(doomed):
        log.line(f"  [!!] {doomed.name}, left over from an earlier repair, still could not be deleted; it is never "
                 "used and is tried again next time.")
    else:
        log.line(f"  Removed {doomed.name}, left over from an earlier repair.")


class VenvReplacement:
    """The previous environment, held safe while its replacement is proved.

    Replacing an environment is a transaction, and the thing that makes it one
    is that the old environment stays recoverable until the new one has passed
    **every** check needed to take over — not merely until it can import ``ssl``.
    A venv that starts but whose packages will not install is not a replacement;
    committing at the capability check and only then discovering that would
    leave the user with nothing to go back to.

    So the caller driving the whole repair owns ``commit`` and ``rollback``, and
    the create-and-validate step only reports what it did. ``_create_validated_venv``
    still owns the transaction when nobody else does, which keeps first-run
    setup behaving exactly as before.
    """

    __slots__ = ("aside", "committed", "retained")

    def __init__(self, aside: Optional[Path] = None) -> None:
        self.aside = aside
        self.committed = False
        #: The previous environment, when commit had to keep it because it still holds a voice engine.
        self.retained: Optional[Path] = None

    @property
    def has_previous(self) -> bool:
        return self.aside is not None and self.aside.exists()

    def commit(self, log=None) -> bool:
        """Accept the replacement and discard the environment it replaced.

        Anything the previous environment held under ``engines/`` is first moved into the replacement, at the same
        absolute path it had before. If that cannot be done the previous environment is kept (``retained``) rather
        than deleted with it, and False is returned; the replacement itself stands either way, and
        :func:`recover_interrupted_replacement` tries again next time.
        """
        log = log or _NoLog()
        if self.has_previous:
            _carry_held_environments(self.aside, VENV_DIR, log)
        discarded = _discard_venv_aside(self.aside, log)
        self.retained = None if discarded else self.aside
        self.aside = None
        self.committed = True
        return discarded

    def rollback(self, log: SetupLog) -> bool:
        """Put the previous environment back. True if it is in place again.

        Returns False when there was nothing to restore *or* when restoring
        failed — the caller must not report a successful rollback it did not get.
        """
        if not self.has_previous:
            return False
        restored = _restore_venv(self.aside, log)
        if restored:
            self.aside = None
        return restored


def recover_interrupted_replacement(log: SetupLog, *,
                                    require_tk: bool = True) -> None:
    """Resolve a replacement that a previous run never finished.

    A repair can be interrupted at any point — the process killed, the machine
    restarted — and it leaves evidence: an aside directory that was never
    committed or rolled back. Two states are possible, and both get a
    deterministic answer rather than a guess:

    * **aside only, no venv** — interrupted between the rename and a working
      replacement. The aside *is* the last-known-good environment, so it goes
      back. Without this the next launch would see no environment at all and
      fall into a full first-run install, and the user's working environment
      would have been thrown away by a repair that existed to protect it.

    * **both present** — a candidate exists but the transaction never committed.
      It may only supersede the aside if recovery can establish the *same*
      facts the transaction itself requires before committing.

    **The commit condition is not the import proof alone**, and treating it that
    way was wrong: a real interruption window exists where pip succeeded, the
    imports were proved, the proof was written — and the process died before the
    final health check ever ran. Recovery would then have deleted a working
    environment on the strength of a proof about a candidate nobody had yet
    confirmed could launch. So both halves are re-established here, using the
    same authority and the same ``can_launch`` meaning ``repair_venv`` uses
    immediately before ``commit``:

    1. a current, interpreter-matching real-import proof, and
    2. the actual candidate environment passing ``assess_venv_health``.

    ``require_tk`` carries the caller's context, because an interrupted headless
    repair must not be judged against a GUI standard it never claimed to meet.

    Nothing here deletes an aside that has not been positively superseded, nor
    one that still holds a separately installed voice engine (``engines/``,
    see :func:`_carry_held_environments`): a superseded aside hands it to the
    candidate first, and a restore takes back whatever the candidate holds.

    What an earlier discard left (:func:`_venv_discard_path`) is only ever
    finished off here, whether or not an environment exists: it was superseded
    before its deletion began, so it is never put back.

    Callers hold ``_take_engine_lease`` around this (v0.7.0 P04C): it
    renames environments that may hold an engine.
    """
    _finish_discarding(log)
    aside = _venv_aside_path()
    if not aside.exists():
        return

    if not VENV_DIR.exists():
        log.line("A previous environment repair was interrupted — restoring the "
                 "environment it had set aside.")
        _restore_venv(aside, log)
        return

    if import_proof_is_current():
        health = assess_venv_health(require_tk=require_tk,
                                    compatible_base_available=False)
        if health.can_launch:
            log.line("A previous environment repair had reached its commit "
                     "condition — discarding the environment it replaced.")
            _carry_held_environments(aside, VENV_DIR, log)
            _discard_venv_aside(aside, log)
            return
        log.line("A previous environment repair proved its packages but left an "
                 f"environment that cannot run ({health.detail}) — restoring the "
                 "environment it had set aside.")
        _restore_venv(aside, log)
        return

    log.line("A previous environment repair was interrupted before it finished — "
             "restoring the environment it had set aside.")
    _restore_venv(aside, log)


def _create_validated_venv(py_argv: list[str], log: SetupLog, headless: bool,
                           txn: Optional[VenvReplacement] = None) -> bool:
    """Create the venv and confirm it is actually usable.

    Returns False only if a working venv (ssl at minimum) cannot be produced.

    **Whether to replace is one question, asked of one authority.** It used to be
    decided here by ``_is_kokoro_compatible``, whose floor is Kokoro's 3.10 and
    not the project's 3.11 — so a 3.10 environment that the health model had
    already called incompatible could arrive here and be kept, and the repair
    would report success having changed nothing. It now asks
    :func:`assess_venv_health` with the base interpreter's own compatibility, so
    the replace decision and the health verdict cannot disagree. A *degraded*
    environment — one nothing better can replace — is deliberately left alone.

    **Nothing destroys an environment this function did not create.** The Tk
    recreate step used to ``rmtree`` an existing venv outright, and because a
    Tk-broken environment still passes ``venv_is_valid`` (interpreter + ssl) it
    had never been set aside — so a CLI-capable environment could be destroyed
    and, if the rebuild then failed, be unrecoverable. The recreate now only ever
    discards a candidate created moments earlier.

    ``txn`` lets the caller own commit and rollback, because the full proof a
    replacement must pass — packages installed, real imports proved — happens
    *after* this returns. Without a ``txn`` the transaction is owned here, which
    is what first-run setup wants.
    """
    own_txn = txn is None
    if txn is None:
        txn = VenvReplacement()

    if VENV_DIR.exists():
        base_ver = _interp_version_argv(py_argv)
        health = assess_venv_health(
            require_tk=not headless,
            compatible_base_available=is_full_feature_python(base_ver))
        if health.state in (VENV_REPAIRABLE, VENV_ABSENT):
            # ABSENT *with the folder present* means it holds no interpreter (its python.exe was deleted or
            # quarantined, or an earlier creation was cut short): nothing in it can run, so it is replaced exactly
            # like a repairable one -- set aside, never deleted, and whatever it holds under engines/ is carried
            # into its replacement. It used to be "kept", which left setup with no interpreter to probe and the
            # same failure ("cannot import ssl after a recreate") on every start, with both voice engines inside
            # a folder the person would then be tempted to delete (found on a real test copy, 2026-11-13).
            detail = health.detail if health.state == VENV_REPAIRABLE else \
                "the environment folder is there but it has no Python interpreter."
            log.line(f"  Replacing the existing environment: {detail}")
            txn.aside = _move_venv_aside(log)
            if txn.aside is None and VENV_DIR.exists():
                # The environment that must be replaced is still in the way.
                # Carrying on would keep it, install packages into it and then
                # report a rebuild that never happened, so stop here with it
                # exactly as it was.
                log.line("  [!!] The existing environment could not be set aside, "
                         "so it was left unchanged and nothing was rebuilt.")
                return False
        else:
            log.line(f"  Keeping the existing environment ({health.state}).")

    created = False
    if not VENV_DIR.exists():
        if not create_venv(py_argv, log):
            if own_txn:
                txn.rollback(log)
            return False
        created = True

    caps = probe_capabilities(venv_python())
    needs_recreate = (not caps["ssl"]) or (not headless and not caps["tcl_tk_functional"])
    if needs_recreate and created:
        # Only ever a candidate built moments ago: anything worth keeping is
        # already aside, and anything not worth replacing was left alone above.
        reason = "cannot import ssl" if not caps["ssl"] else "cannot initialize Tcl/Tk"
        log.line(f"  [!!] New venv {reason} — recreating once from scratch.")
        shutil.rmtree(VENV_DIR, ignore_errors=True)
        if not create_venv(py_argv, log):
            if own_txn:
                txn.rollback(log)
            return False
        caps = probe_capabilities(venv_python())

    if not caps["ssl"]:
        log.line("  ERROR: the virtual environment still cannot import ssl after a "
                 "recreate. pip and Edge TTS will not work.")
        # A replacement that cannot import ssl is worse than what was there
        # before, so hand the previous environment back rather than keeping it.
        if own_txn:
            txn.rollback(log)
        return False
    if not headless and not caps["tcl_tk_functional"]:
        # ssl works (so setup can proceed), but the GUI base lost Tk. Don't abort —
        # finish installing so the CLI works, and warn clearly.
        log.line("  [!!] The virtual environment cannot initialize Tcl/Tk, so the "
                 "app window may not open. Setup will finish; " + (
                     "run Setup_and_Run-audiobook-creation-tool.command again: it replaces the app's own Python if "
                     "it cannot start Tk." if IS_MAC else
                     "install Tk support (macOS: brew install python-tk@3.12) and re-run to enable the GUI."))
    if own_txn:
        txn.commit(log)
    log.line(f"  venv ready (ssl={caps['ssl']}, tkinter={caps['tcl_tk_functional']}).")
    return True


# Import name -> pip distribution name, for packages whose import name differs.
_PIP_NAME = {
    "fitz": "pymupdf",
    "PIL": "pillow",
    "edge_tts": "edge-tts",
}
# Required (non-optional) imports to verify after install. Kokoro is not among them: since v0.8.2 Phase 5C its
# packages are not in this environment at all (``.venv-engines/kokoro``, proved by ``_check_kokoro_engine``); nor,
# since Phase 5D, is Chatterbox (``.venv-engines/chatterbox``, ``_check_chatterbox_engine``). numpy and soundfile are:
# the app itself assembles every local engine's audio with them (``tts.audio_tail``, ``tts.local_engine_host``), and
# Chatterbox's import used to prove numpy along the way.
REQUIRED_IMPORTS = ["edge_tts", "pydub", "fitz", "mutagen", "PIL", "nltk", "numpy", "soundfile"]

# Imports that the lock gates to Python <3.13. On a newer interpreter the
# wheel is legitimately absent, so probing it would report a false failure and
# trigger a reinstall that cannot succeed. Skip them there instead. (Empty since v0.8.2 Phase 5D: Chatterbox, the
# last such import, left the base environment.)
_GATED_BELOW_313: frozenset = frozenset()


def validate_installed_packages(log: SetupLog) -> bool:
    """Import-test each required package; reinstall any that fail.

    An installer exiting 0 does not guarantee a package imports (a partial wheel, an ABI
    mismatch, a clobbered install). Probe each import explicitly and try one
    targeted locked reinstall (v0.8.2 Phase 4: ``uv sync --reinstall-package``) per failing module before giving up.
    Returns True if all import.

    Bounded by construction: at most one reinstall per required module (a fixed, short list), never a second for a
    distribution already reinstalled, and none at all once a reinstall has failed -- a failed sync (no cached files,
    downloads refused) would only fail again, asking the same download question each time.
    """
    py = venv_python()
    log.line("Verifying required packages import…")
    venv_ver = _interp_version_argv([str(py)])
    failed: list[str] = []
    reinstalled: set[str] = set()
    sync_failed = False
    for mod in REQUIRED_IMPORTS:
        if mod in _GATED_BELOW_313 and not _is_kokoro_compatible(venv_ver):
            log.line(f"  '{mod}' is gated to Python <3.13 — skipping on this venv.")
            continue
        if _probe_import(py, mod, timeout=IMPORT_PROBE_TIMEOUT_S):
            continue
        dist = _PIP_NAME.get(mod, mod)
        if sync_failed or dist in reinstalled:
            log.line(f"  [!!] '{mod}' failed to import (" + ("a reinstall has already failed)." if sync_failed else
                                                          "its packages were just reinstalled)."))
            failed.append(mod)
            continue
        log.line(f"  [!!] '{mod}' failed to import — reinstalling {dist}…")
        # v0.8.2 Phase 4: a targeted, locked uv reinstall of the module's distribution plus every package whose files
        # no longer match their RECORD (the cause may be any package below it), offline first. A second module that
        # fails afterwards gets its own (minor finding 4): its cause may lie in a different distribution.
        damaged = tuple(sorted(venv_integrity.record_damage(VENV_DIR)))
        reinstalled.update((dist, *damaged))
        sync_failed = not sync_base_packages(log.line, reinstall=(dist, *damaged))
        if sync_failed or not _probe_import(py, mod, timeout=IMPORT_PROBE_TIMEOUT_S):
            failed.append(mod)
    if failed:
        log.line("  WARNING: these packages still fail to import: "
                 + ", ".join(failed))
        return False
    log.line("  All required packages import cleanly.")
    return True


def required_modules_present(venv_py: Path) -> tuple[bool, str]:
    """Cheap **presence** probe of ``REQUIRED_IMPORTS``. Returns ``(ok, detail)``.

    This is deliberately *not* proof of importability, and must never be
    described as such. ``importlib.util.find_spec`` answers "is there something
    here to import?"; a package with a broken native extension, a missing DLL or
    an ABI mismatch still has a spec and still raises on import. What the probe
    gives is a **decisive negative**: a module with no spec cannot possibly
    import, so its absence is enough, on its own, to send the launch into repair.

    It is therefore one half of the launch-time check and never the whole of it.
    The other half is ``prove_required_imports``, which really imports and is
    re-established on a schedule; between them, absence is caught immediately and
    breakage is caught within a bounded window. Neither replaces the other.

    Why presence is the half that runs every time — measured on HOME-PC against
    the real 3.12.10 venv, median of five runs, net of a 30 ms interpreter start:

    * this probe (all seven, one subprocess): **~32 ms** total;
    * a real ``import`` of the same seven: **~6 763 ms**, of which
      ``chatterbox`` alone is **~5 895 ms** (it pulls in torch). The other six
      together cost ~1 430 ms: ``nltk`` ~994, ``edge_tts`` ~500, ``fitz`` ~66,
      ``pydub`` ~26, ``mutagen`` ~14, ``PIL`` ~1.

    The version gate is evaluated *inside* the probe from the venv's own
    ``sys.version_info`` so this stays one subprocess rather than two.
    """
    probe = (
        "import importlib.util as u, sys; "
        f"mods = {list(REQUIRED_IMPORTS)!r}; "
        f"gated = {sorted(_GATED_BELOW_313)!r}; "
        "keep = sys.version_info[:2] < (3, 13); "
        "mods = [m for m in mods if keep or m not in gated]; "
        "missing = [m for m in mods if u.find_spec(m) is None]; "
        "print('MISSING:' + ','.join(missing) if missing else 'OK'); "
        "sys.exit(0 if not missing else 1)"
    )
    try:
        r = _child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=60, **_hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out == "OK":
            return True, "ok"
        return False, out or (r.stderr or "").strip() or "unknown"
    except Exception as exc:
        # A probe that cannot run is not evidence that anything is missing.
        return True, f"probe unavailable: {exc!r}"


def prove_required_imports(venv_py: Path) -> tuple[Optional[bool], str, str]:
    """Really import every required module. Returns ``(ok, detail, version)``.

    ``ok`` is tri-state on purpose: ``True`` proved, ``False`` proved broken, and
    ``None`` when the probe itself could not run. The third is not a finding —
    repairing a machine whose only problem was that a subprocess would not start
    would be worse than doing nothing.

    This is the authority that ``required_modules_present`` deliberately is not.
    ``find_spec`` answers "is there something here to import" and cannot answer
    "does importing it work": a damaged native extension, a missing DLL
    dependency and a package whose import-time initialisation raises all keep a
    perfectly good spec. Those are exactly the breakages a ``requirements.txt``
    hash cannot see either, because the file did not change.

    One subprocess for the whole set rather than one per module — 6.8 s measured
    together against 7.5 s apart, and this is a proof, not a diagnosis. When it
    fails, the existing ``validate_installed_packages`` does the per-module work
    of naming and repairing the culprit, so there is no second mechanism here.

    The ``<3.13`` gate is evaluated inside the child from its own
    ``sys.version_info``, keeping this to a single spawn.
    """
    probe = (
        "import sys\n"
        f"mods = {list(REQUIRED_IMPORTS)!r}\n"
        f"gated = {sorted(_GATED_BELOW_313)!r}\n"
        "keep = sys.version_info[:2] < (3, 13)\n"
        "mods = [m for m in mods if keep or m not in gated]\n"
        "bad = []\n"
        "for m in mods:\n"
        "    try:\n"
        "        __import__(m)\n"
        "    except BaseException as exc:\n"
        "        bad.append('%s (%s: %s)' % (m, type(exc).__name__, exc))\n"
        "if bad:\n"
        "    print('BROKEN:' + '; '.join(bad))\n"
        "    sys.exit(1)\n"
        "print('OK %d.%d.%d' % sys.version_info[:3])\n"
    )
    try:
        r = _child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=IMPORT_PROBE_TIMEOUT_S, **_hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out.startswith("OK"):
            return True, "ok", out[2:].strip()
        return False, out or (r.stderr or "").strip() or "unknown", ""
    except Exception as exc:
        return None, f"probe unavailable: {exc!r}", ""


def _repair_damaged_packages_in_place(log: SetupLog, headless: bool) -> Optional[str]:
    """The targeted repair :func:`repair_venv` tries first (v0.8.2 Phase 4). Only for an environment whose one problem
    is damaged packages and that uv may sync where it stands (:func:`in_place_sync_problem`); returns the success
    message when the environment is whole and launchable afterwards, else None (the caller rebuilds it)."""
    health = assess_venv_health(require_tk=not headless, compatible_base_available=False)
    if health.reason != "damaged-packages" or in_place_sync_problem():
        return None
    log.line("  Reinstalling only the damaged packages, in place, from the files kept on this computer…")
    if not repair_base_packages((), log.line):
        log.line("  The damaged packages could not be reinstalled in place; the environment is rebuilt instead.")
        return None
    after = assess_venv_health(require_tk=not headless, compatible_base_available=False)
    if not after.can_launch or after.reason == "damaged-packages":
        log.line(f"  The environment is still not whole ({after.detail}); it is rebuilt instead.")
        return None
    return "The app's damaged Python packages were reinstalled; the rest of the environment was kept."


def _move_engines_out_of_base(log: SetupLog) -> None:
    """Before an environment an earlier version built is replaced, move Kokoro and Chatterbox Turbo out of it into their
    own environments, from the files kept on this computer, as the launch path does before a sync.

    v0.8.2 Phase 6, found by the migration rehearsal from a genuine v0.8.1 copy: an environment pip built is judged
    repairable, so the launcher repairs it before the launch path ever runs, and the rebuilt base no longer carries
    either engine -- the launch path's move never happened and working voices were left to be installed again. Taken
    before the repair takes the environment lease (each build takes its own locks). A move that cannot be made now (a
    file the cache lacks and no consent) changes nothing and the repair goes ahead, as on the launch path: those voices
    then offer Install & Continue."""
    for name, due, move in (("Kokoro", lambda: kokoro_env.base_carries_kokoro(REPO_ROOT), migrate_kokoro_out_of_base),
                            ("Chatterbox", chatterbox_migration_due, migrate_chatterbox_out_of_base)):
        try:
            if not due():
                continue
            result = move(log.line)
        except Exception as exc:  # noqa: BLE001 - the repair itself must still run
            log.line(f"  The {name} voices could not be moved now: {exc!r}")
            continue
        if result is not None and not result.ok:
            log.line(f"  The {name} voices could not be moved now: {result.message}")


#: The first words of a repair refused because another install, repair or voice of this copy holds the environment.
REPAIR_REFUSED = "The app's environment was not repaired."


def repair_venv(log: SetupLog, *, headless: bool = False) -> tuple[bool, str]:
    """Rebuild the Python environment, and **only** the Python environment.

    This is the bounded recovery route an ordinary launcher run may reach when
    :func:`assess_venv_health` says the venv is repairable. It is deliberately
    *not* ``run_setup``, which owns general first-run installation: this
    function locates a base interpreter, replaces the venv, reconciles the
    Python packages, and stops. It never looks at FFmpeg. (v0.8.2 Phase 6: first,
    a Kokoro or Chatterbox Turbo an earlier version installed in that environment
    is moved to its own, :func:`_move_engines_out_of_base`.)

    FFmpeg is not left unrepaired by a repair run, though. ``--repair-venv``
    (:func:`_repair_and_launch`) goes on to the normal launch path,
    :func:`_launch_with_kokoro_healthcheck`, and that path checks the audio
    tools on every launch and installs or repairs them when they are missing or
    cannot run (:func:`ensure_ffmpeg_ready_for_launch`, since PRE-PLAN-6). This
    docstring and the ``--repair-venv`` help went on saying the launch path
    "never installs" long after that changed (v0.7.2, ACT72-040);
    ``files/tests/test_setup_help_text.py`` now holds both to the code.

    Must be called from an interpreter that is **not** the one inside the venv;
    see :data:`EXIT_VENV_REPAIR_REQUIRED`.
    """
    log.line("Repairing the Python environment (packages only — no other setup)…")
    too_deep = install_path_problem() or long_path_runtime_problem(log)
    if too_deep:
        log.line(too_deep)
        return False, too_deep
    _move_engines_out_of_base(log)

    # v0.7.0 P04C: before anything below can rename this environment -- recovery
    # included -- take the right to move what it holds, or is about to hold,
    # under engines/. A busy engine or an install under way is a refusal with
    # nothing changed, never a repair around it.
    lease, refusal = _take_engine_lease(log, REPAIR_REFUSED)
    if refusal is not None:
        return False, refusal
    try:
        # A previous attempt may have been interrupted mid-transaction. Resolve that
        # before starting a new one, so an aside is never treated as scrap. Same Tk
        # context this repair will judge its own result by.
        recover_interrupted_replacement(log, require_tk=not headless)

        # v0.8.2 Phase 4: damaged packages in uv's own environment on this copy's managed Python are reinstalled in
        # place first -- only what is damaged, offline from the repair cache -- and the environment is rebuilt only
        # when that does not make it whole.
        targeted = _repair_damaged_packages_in_place(log, headless)
        if targeted is not None:
            return True, targeted

        py_argv = find_suitable_python(log, prefer_tk=not headless)
        if py_argv is not None and not is_full_feature_python(_interp_version_argv(py_argv)):
            log.line("  The Python found is not fully compatible — trying to obtain 3.12…")
            better = install_python(log, prefer_tk=not headless)
            if better is not None and is_full_feature_python(_interp_version_argv(better)):
                py_argv = better
        if py_argv is None:
            py_argv = install_python(log, prefer_tk=not headless)
        if py_argv is None:
            return False, ("No suitable Python could be found or installed, so the "
                           "app's environment could not be repaired.")

        # One transaction, spanning the whole proof. The replacement does not take
        # over until its packages install *and* really import — a venv whose
        # interpreter starts but whose dependencies will not install is not a
        # replacement, and discovering that after the old environment had been
        # deleted would leave nothing to go back to.
        txn = VenvReplacement()
        failure: Optional[str] = None

        if not _create_validated_venv(py_argv, log, headless, txn=txn):
            failure = "The app's Python environment could not be rebuilt."
        else:
            ok, reason = reconcile_requirements(log)
            if not ok:
                # v0.8.2 Phase 4 (minor finding 1): never "was rebuilt" -- a replacement whose packages did not
                # install or import never takes over, and the rollback below says what became of the old one.
                failure = (
                    "The environment could not be rebuilt: its packages installed but could "
                    "not be imported." if reason == RECONCILE_IMPORT_FAILED else
                    "The environment could not be rebuilt: its packages could not be "
                    "installed.")

        if failure is None:
            # Judge the environment that now exists, never the base interpreter that
            # was selected to build it. Those are different claims, and reporting the
            # base's version would hide a replacement that silently did not happen.
            health = assess_venv_health(require_tk=not headless,
                                        compatible_base_available=False)
            if not health.can_launch:
                failure = f"The rebuilt environment is still not usable: {health.detail}"

        if failure is not None:
            restored = txn.rollback(log)
            if restored:
                return False, (f"{failure} The previous environment was put back, and "
                               "this will be retried next time.")
            if txn.aside is not None:
                return False, (f"{failure} The previous environment could not be put "
                               "back either — see the log.")
            return False, f"{failure} It will be retried next time."

        if txn.commit(log):
            kept = ""
        elif txn.retained is not None and venv_layout.holds_environments(txn.retained):
            kept = (" The previous environment folder was kept because it still holds a "
                    "separately installed voice engine that could not be moved back; nothing "
                    "was deleted, and this is retried next time.")
        else:
            # Never a clean success: something of the old environment is still on disk.
            kept = (" The previous environment could not be deleted completely because a "
                    "program still has files in it open. It is never used again and is "
                    "removed the next time the environment is repaired.")
        if not health.is_fully_healthy:
            return True, (f"The environment was rebuilt, with limits: {health.detail}{kept}")
        shown = (f"{health.version[0]}.{health.version[1]}"
                 if health.version else "unknown")
        return True, f"The app's Python environment was repaired (Python {shown}).{kept}"
    finally:
        if lease is not None:
            lease.release()


#: v0.7.2 Phase 6 (ACT72-039): the first-run window's "Stop setup?" answered Yes. Set once, for this process: no later
#: setup step starts, and the pip that is running is ended with everything it started.
_SETUP_STOP = threading.Event()
_PIP_LOCK = threading.Lock()
_RUNNING_PIP: Optional[subprocess.Popen] = None
#: What :func:`_pip` returns when setup was stopped (pip ended by the stop, or never started after it).
PIP_STOPPED = -2
SETUP_STOPPED_MESSAGE = ("Setup was stopped before it finished. Nothing already installed was removed; setup finishes "
                         "the next time you start the app with Setup_and_Run.")


def request_setup_stop(only: Optional[subprocess.Popen] = None, record: Optional[dict] = None) -> bool:
    """Stop the first-run setup: no further step starts, and a running pip is ended now, with everything it started.

    Only the pip this module started is touched, by its own process id, which Windows cannot give to another process
    while this one still holds the child's unreaped handle (:func:`_end_owned_pip`); never a process found by name.
    On POSIX (v0.8.x P1A) the stop goes through the containment layer: pip's whole group, identity-checked.
    Returns once the tree is told to end (the setup's worker reaps the child and reports); True if a running pip was
    told to stop.

    v0.8.x P5-C (POSIX): the stop never reaps pip. A pip that has exited but is not yet reaped still names its process
    group, and a helper it left there may still be running, so asking whether pip runs must not reap it (``poll()``
    did): its group is ended (:func:`_end_owned_pip`) and the thread following pip reaps it.

    v0.8.2 Phase 9B-1F (for the qualification's evidence; every existing caller passes nothing and is unchanged):
    *only* is the one ``Popen`` the caller observed. The pip registered when the stop is asked is compared with it by
    identity, under the lock its registration takes, and a pip registered in its place is left alone (the stop itself
    stands: no later step starts). *record*, when given, receives what was found and done: ``registered`` (a pip was
    registered), ``same`` (it was *only*, or nothing was named), ``pid``, ``running`` (it had not exited when asked)
    and ``end`` (what ending it reported).

    v0.8.2 Phase 9B-1S (finding 9B-1F-B1): on Windows a stop scoped by *only* ends that operation itself through the
    handle this process holds, with :data:`SCOPED_STOP_EXIT_CODE`, and then what it started (:func:`_terminate_observed`);
    *record* then also receives ``termination`` and ``children``. The exit status later read from the same handle tells
    this termination from an exit of the operation's own: ``taskkill /F`` ends a process with 1, which uv also answers.
    """
    facts = record if record is not None else {}
    _SETUP_STOP.set()
    with _PIP_LOCK:
        proc = _RUNNING_PIP
    facts.update(registered=proc is not None, same=proc is not None and (only is None or proc is only),
                 pid=getattr(proc, "pid", None), running=None, end=None)
    if proc is None or not facts["same"]:
        return False
    if _contained():
        child = _owner().child(proc)
        if child is None:
            facts["end"] = "not owned"
            return False
        running = not child_ownership.has_exited(proc, child.start_time)
        facts["running"] = running
        facts["end"] = _end_owned_pip(proc)
        return running
    if proc.poll() is not None:
        facts["running"] = False
        return False
    facts["running"] = True
    if only is not None and IS_WINDOWS:
        facts.update(_terminate_observed(proc))
    else:
        facts["end"] = _end_owned_pip(proc)
    return True


#: v0.8.2 Phase 9B-1S: the exit code a stop scoped to one observed operation ends it with ("ACTS"). Windows reports
#: exactly the code ``TerminateProcess`` was given, and refuses to terminate a process that has already exited
#: (:data:`_ERROR_ACCESS_DENIED`), so this code, read through the handle that was held, is this stop's and no exit's own.
SCOPED_STOP_EXIT_CODE = 0x41435453
_ERROR_ACCESS_DENIED = 5


def _terminate_observed(proc: subprocess.Popen) -> dict:
    """Windows, a stop scoped to one observed operation (v0.8.2 Phase 9B-1S): end exactly that operation, then what it
    started. Every unscoped caller is unchanged (:func:`_end_owned_pip`).

    Everything below the operation is found first and each process opened and held (:func:`_held_descendants`), while
    the tree can still be walked from it: a venv's ``python.exe`` is a launcher whose job ends its interpreter with it,
    and what that interpreter started is then no one's child that can be found. The operation itself is then terminated
    through the handle this process holds with :data:`SCOPED_STOP_EXIT_CODE`, the tree is looked at once more for what
    it started before it ended, and each held process is terminated through its own handle (its id cannot be reused
    while held). A refused termination is recorded with the reason Windows gave (an operation that had already exited
    keeps its own exit code); one still running after a refusal is ended by its tree as an unscoped stop would end it,
    and said so.

    Returns ``termination`` (``requested``, ``exit_code``, ``ok``, ``error``: GetLastError when refused), ``children``
    (each held process's ``pid`` and what ending it reported) and ``end``; never a claim that the tree is gone."""
    held = _held_descendants(proc, {})
    ok, error = _terminate_handle(proc, SCOPED_STOP_EXIT_CODE)
    held = _held_descendants(proc, held)
    termination = {"requested": True, "exit_code": SCOPED_STOP_EXIT_CODE, "ok": ok, "error": 0 if ok else error}
    children = []
    for pid, handle in held.items():
        try:
            children.append({"pid": pid, "end": _end_held(handle)})
        finally:
            _release_handle(handle)
    if ok:
        end = "terminated through the held handle"
    elif proc.poll() is not None:
        end = f"the termination was refused (error {error}): it had already exited"
    else:
        end = f"the termination was refused (error {error}); {_end_owned_pip(proc)}"
    return {"termination": termination, "children": children, "end": end}


def _kernel32():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.TerminateProcess.restype = wintypes.BOOL
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.GetProcessTimes.restype = wintypes.BOOL
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    return ctypes, wintypes, kernel


def _terminate_handle(proc: subprocess.Popen, code: int) -> tuple[bool, int]:
    """``TerminateProcess`` through the handle this process holds for *proc*: ``(succeeded, GetLastError if not)``."""
    handle = getattr(proc, "_handle", None)
    if handle is None:
        return False, -1
    ctypes, _wintypes, kernel = _kernel32()
    if kernel.TerminateProcess(int(handle), code):
        return True, 0
    return False, ctypes.get_last_error()


def _end_held(handle) -> str:
    """End one held process below a scoped stop's operation, through its own handle; what Windows answered."""
    ctypes, _wintypes, kernel = _kernel32()
    if kernel.TerminateProcess(handle, SCOPED_STOP_EXIT_CODE):
        return "terminated"
    error = ctypes.get_last_error()
    return "had already exited" if error == _ERROR_ACCESS_DENIED else f"the termination was refused (error {error})"


def _held_descendants(proc: subprocess.Popen, held: dict) -> dict:
    """Every process below *proc* that can be found from it, each opened and held: ``{pid: handle}``, *held* (from an
    earlier look) included. A process counts only when its recorded parent is *proc* or a held one and it was created
    after that parent (an id recorded as a parent may be an earlier process's); no id walked from can be reused while its
    handle is held. A process whose parent ended before it was found is not found: what proves a whole tree ended is the
    caller's (the qualification's job accounting). Release each with :func:`_release_handle`."""
    handle = getattr(proc, "_handle", None)
    if handle is None:
        return dict(held)
    ctypes, wintypes, kernel = _kernel32()

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]

    def created(process) -> Optional[int]:
        times = [wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(process, *(ctypes.byref(item) for item in times)):
            return None
        return (int(times[0].dwHighDateTime) << 32) | int(times[0].dwLowDateTime)

    found = dict(held)
    born = {pid: created(process) for pid, process in found.items()}
    born[proc.pid] = created(int(handle))
    if born[proc.pid] is None:
        return found
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    if not snapshot or snapshot == wintypes.HANDLE(-1).value:
        return found
    table = []
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(Entry)
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            table.append((int(entry.th32ProcessID), int(entry.th32ParentProcessID)))
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    grew = True
    while grew:
        grew = False
        for pid, parent in table:
            if pid in found or pid == proc.pid or born.get(parent) is None:
                continue
            process = kernel.OpenProcess(0x1000 | 0x0001 | 0x00100000, False, pid)  # query limited, terminate, synchronize
            if not process:
                continue
            when = created(process)
            if when is not None and when >= born[parent]:
                found[pid], born[pid], grew = process, when, True
            else:
                kernel.CloseHandle(process)
    return found


def _release_handle(handle) -> None:
    _ctypes, _wintypes, kernel = _kernel32()
    kernel.CloseHandle(handle)


def setup_stop_requested() -> bool:
    return _SETUP_STOP.is_set()


def clear_setup_stop() -> None:
    """Forget a stop request (for a test; the setup process itself ends after one)."""
    _SETUP_STOP.clear()


def _end_owned_pip(proc: subprocess.Popen) -> str:
    """End this module's pip and every process it started (v0.7.2, ACT72-039).

    On Windows the tree is ended by ``taskkill /T`` from pip's own process id (the venv's ``python.exe`` is a launcher
    whose child is the real interpreter, and pip may start more), the route ``tts.qwen3_process`` also falls back to;
    the id cannot have been reused while this process holds the child's handle, unreaped. Elsewhere pip leads its own
    process group. bootstrap imports nothing from ``tts``, so a repair can never reach an engine installer.

    v0.8.x P5-C (POSIX, contained): pip's group is ended only while its id is proved pip's own
    (``child_ownership.end_led_group``: under the ``Popen``'s waitpid lock, unreaped, same kernel start time, signalled
    until nothing is left) -- also when pip itself has already exited -- and pip is never reaped here: the thread
    following it (:func:`_pip`) reaps it once its group has ended.

    v0.8.2 Phase 9B-1F: returns what ending the tree reported, for :func:`request_setup_stop`'s *record* (callers that
    ignore it are unchanged): ``already exited``; on Windows ``taskkill ended the tree`` (exit 0), ``taskkill found no
    such process`` (exit 128: it ended on its own first) or ``taskkill exited <n>``, then ``; killed`` when the
    fallback ``kill()`` was still needed; ``contained`` on POSIX. Never a claim that the tree is gone: the caller
    proves that from the process itself."""
    if _contained():
        child = _owner().child(proc)
        if child is not None:
            child_ownership.end_led_group(proc, child.start_time)
        return "contained"
    if proc.poll() is not None:
        return "already exited"
    outcome = "not attempted"
    try:
        if IS_WINDOWS:
            code = getattr(_run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], timeout=30), "returncode", None)
            outcome = {0: "taskkill ended the tree", 128: "taskkill found no such process"}.get(
                code, f"taskkill exited {code}")
        else:
            import signal

            os.killpg(proc.pid, signal.SIGKILL)
            outcome = "group signalled"
    except (OSError, subprocess.SubprocessError) as exc:
        outcome = f"ending the tree failed ({type(exc).__name__})"
    try:
        if proc.poll() is None:
            proc.kill()
            outcome += "; killed"
    except OSError:
        outcome += "; kill failed"
    return outcome


def _pip(command: list[str], env: dict, log: Callable[[str], None]) -> int:
    """Run one pip command with its output streamed line by line to ``log``, so the progress log stays alive during a
    long download rather than blocking silently on a single capture. Returns pip's exit code (-1 if it cannot run,
    :data:`PIP_STOPPED` if setup was stopped).

    The running pip is registered so a stop of the first-run setup can end it with everything it started
    (:func:`request_setup_stop`, v0.7.2, ACT72-039). Before, closing the window during the install left pip running,
    owned by nobody.

    v0.8.x P5-C (POSIX): pip is followed to its own exit, not to the end of its output, and is reaped only after its
    process group has been ended (``child_ownership.follow_lines``). A build backend pip left running in its group ends
    with it, and one holding pip's output open no longer keeps setup waiting. A group that could not be proved pip's
    own, or not confirmed ended, is logged and fails the step (-1), never a success."""
    if _SETUP_STOP.is_set():
        log("  The package installer was not started: setup is being stopped.")
        return PIP_STOPPED
    global _RUNNING_PIP
    group = {} if IS_WINDOWS else {"start_new_session": True}
    try:
        if _contained():
            # v0.8.x P1A: pip and its build backends are a class-A child (own group + lifeline): a setup that is
            # killed, crashes or loses its Terminal window leaves no pip running.
            proc = _owner().popen_python(command, label="pip", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", env=env)
        else:
            proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace", env=env, **_hidden(), **group)
    except (OSError, child_ownership.ContainmentUnavailable) as exc:
        log(f"  ERROR: the package installer could not be started: {exc}")
        return -1
    with _PIP_LOCK:
        _RUNNING_PIP = proc
    if _SETUP_STOP.is_set():
        _end_owned_pip(proc)  # a stop that came between the check above and the registration

    def show(raw: str) -> None:
        line = raw.rstrip()
        if line:
            log("  " + line)

    problem = None
    try:
        assert proc.stdout is not None
        if _contained():
            child = _owner().child(proc)
            retired = child_ownership.follow_lines(proc, child.start_time if child is not None else None, show,
                                                   stop=_SETUP_STOP.is_set)
            code, problem = retired.returncode, retired.problem()
        else:
            for raw in proc.stdout:
                show(raw)
            code = proc.wait()
    finally:
        with _PIP_LOCK:
            _RUNNING_PIP = None
        if _contained() and proc.returncode is not None:
            _owner().forget(proc)
    if problem is not None:
        log(f"  ERROR: the package installer ended (exit {code}), but what it started could not be confirmed ended: "
            f"{problem}.")
    if _SETUP_STOP.is_set():
        log("  The package installer was stopped because setup is being stopped.")
        return PIP_STOPPED
    return -1 if problem is not None else code


def _ffmpeg_on_path() -> Optional[str]:
    return shutil.which("ffmpeg")


def _ffmpeg_in_bin() -> Optional[Path]:
    exe = BIN_DIR / ("ffmpeg.exe" if IS_WINDOWS else "ffmpeg")
    return exe if exe.exists() else None


# --- FFmpeg repair -----------------------------------------------------------
#
# Stable route keys. A limited-mode notice has to name what was *actually*
# attempted: a machine with no WinGet must not be told WinGet was tried, and a
# Mac with no Homebrew must be told that is why nothing could be repaired.
FFMPEG_ROUTE_EXISTING = "existing"
FFMPEG_ROUTE_WINGET = "winget-user"
FFMPEG_ROUTE_HOMEBREW = "homebrew"
FFMPEG_ROUTE_PORTABLE = "portable"

_FFMPEG_ROUTE_WORDING = {
    FFMPEG_ROUTE_EXISTING: "the FFmpeg copies already on this computer",
    FFMPEG_ROUTE_WINGET: "a user-scope Gyan.FFmpeg install through WinGet",
    FFMPEG_ROUTE_HOMEBREW: "a Homebrew install of ffmpeg",
    FFMPEG_ROUTE_PORTABLE: "the app's own verified FFmpeg build",
}


class FFmpegRepair:
    """The outcome of one FFmpeg repair attempt.

    Two facts that used to be one. ``ready`` is true **only** when
    ``ffmpeg_health`` holds a proved, persisted, still-running pair — an
    installer's exit code never sets it, because winget can return 0 and leave
    behind something this machine will not execute. ``routes`` records what was
    actually tried, which is what lets the failure notice be true rather than a
    hard-coded sentence claiming attempts that never happened.
    """

    __slots__ = ("ready", "routes", "detail")

    def __init__(self, ready: bool, routes=(), detail: str = "") -> None:
        self.ready = ready
        self.routes = tuple(routes)
        self.detail = detail

    def attempted(self) -> str:
        """The attempted routes as one human phrase, or ``""`` if none ran."""
        words = [_FFMPEG_ROUTE_WORDING[route] for route in self.routes
                 if route in _FFMPEG_ROUTE_WORDING]
        if not words:
            return ""
        if len(words) == 1:
            return words[0]
        return ", ".join(words[:-1]) + " and " + words[-1]

    def notice(self) -> str:
        """One truthful limited-mode sentence, naming the routes that ran."""
        parts = ["The audio tools (FFmpeg) could not be made available on this "
                 "computer."]
        attempted = self.attempted()
        if attempted:
            parts.append(f"The app tried {attempted}.")
        if self.detail:
            parts.append(self.detail)
        parts.append("Edge TTS voices still work; the tools that need FFmpeg "
                     "will say so rather than failing part-way through a job.")
        return " ".join(parts)


def _install_ffmpeg(log: SetupLog) -> bool:
    """Run the platform package manager's ffmpeg install. **Not** an authority.

    The return value means only *the acquisition command appeared to complete*.
    Whether this computer now has a pair it will actually run is a separate
    question, and ``ffmpeg_health`` is the only thing allowed to answer it —
    see :func:`repair_ffmpeg`. The portable fallback deliberately does **not**
    live in here any more: when it did, a winget run that exited 0 but left
    nothing provable ended the repair, because the fallback had already been
    skipped inside this function.
    """
    if IS_WINDOWS or IS_MAC:
        # v0.7.0 portable layout, and v0.8.x P1A on a Mac (D2/D3): never installed on the computer; repair_ffmpeg
        # uses the app's own build.
        return False
    log.line("  Please install ffmpeg via your package manager (apt/dnf/pacman).")
    return False


def _package_manager_route() -> Optional[str]:
    """Which package-manager route this machine can attempt, if any. None on Windows and (v0.8.x P1A) on a Mac:
    neither installs anything on the computer."""
    return None


def _no_package_manager_detail() -> str:
    """Why the package-manager route was skipped, in the user's terms."""
    if IS_WINDOWS or IS_MAC:
        return ("Nothing is installed on the computer for it: the app downloads its own verified FFmpeg build into "
                "its folder.")
    return "No supported package manager is available on this computer."


def repair_ffmpeg(log: SetupLog, *, assessed: bool = False) -> FFmpegRepair:
    """ASSESS → REPAIR → PROVE → PIN for FFmpeg. The one implementation.

    Setup and every normal launch both come here, so there is a single answer
    to "what does this app do when FFmpeg is missing?" rather than one answer
    for a first run and a different one for the launch that people actually
    perform every day.

    The order is containment order (§8.6): what is already here, then a
    user-scope package-manager install, then the app's own verified build.

    **Nothing short of a proved, persisted pair ends this.** The old code
    stopped as soon as the winget command exited 0 and ``establish`` then
    failed — an install that produced nothing runnable was a dead end with the
    repo-local fallback sitting unused behind it, because the fallback lived
    *inside* the installer function it had already returned from.

    ``assessed=True`` says the caller has just run the same assessment and
    found nothing, so step A is skipped rather than sweeping twice.
    """
    routes = [FFMPEG_ROUTE_EXISTING]

    if not assessed:
        pair = ffmpeg_health.ensure_ready(log)
        if pair is not None:
            log.line(f"FFmpeg verified: {pair.directory}")
            log.line(f"  {pair.version_text}")
            return FFmpegRepair(True, routes)

    log.line("No usable ffmpeg/ffprobe pair on this computer — repairing.")

    route = _package_manager_route()
    if route is not None:
        routes.append(route)
        _install_ffmpeg(log)
        # A fresh install is not on *this* process's PATH and its package
        # directory is not where it was a moment ago, so discovery runs again —
        # and its verdict, not the installer's, decides.
        pair = ffmpeg_health.establish(log)
        if pair is not None:
            log.line(f"FFmpeg verified after install: {pair.directory}")
            return FFmpegRepair(True, routes)
        log.line("  The install finished but no pair here could be proved.")
    else:
        log.line(f"  {_no_package_manager_detail()}")

    if IS_WINDOWS:
        routes.append(FFMPEG_ROUTE_PORTABLE)
        if _download_portable_ffmpeg_windows(log):
            # ``ffmpeg_portable`` already proved the pair at its final paths
            # and pinned it atomically. Re-running discovery here could replace
            # that pin with a different installation, so confirm *that* pair
            # instead of asking the machine again what it can find.
            pair = ffmpeg_health.pinned_pair()
            if pair is not None and ffmpeg_health.prove_pair(pair).ok:
                log.line(f"FFmpeg verified after the app's own install: "
                         f"{pair.directory}")
                return FFmpegRepair(True, routes)
            log.line("  The app's own build was installed but did not prove.")

    if IS_MAC:
        routes.append(FFMPEG_ROUTE_PORTABLE)
        if _download_portable_ffmpeg_macos(log):
            pair = ffmpeg_health.pinned_pair()
            if pair is not None and ffmpeg_health.prove_pair(pair).ok:
                log.line(f"FFmpeg verified after the app's own install: {pair.directory}")
                return FFmpegRepair(True, routes)
            log.line("  The app's own build was installed but did not prove.")

    detail = "" if route is not None else _no_package_manager_detail()
    return FFmpegRepair(False, routes, detail)


def ensure_ffmpeg(log: SetupLog) -> bool:
    """First-run setup's FFmpeg step — the same orchestration as a launch.

    v0.6.2 Plan 5 Phase 15 stopped this returning ``True`` the moment
    ``shutil.which("ffmpeg")`` answered. PRE-PLAN-6 Phase 5 went further and
    moved the whole sequence into :func:`repair_ffmpeg`, so first run and every
    later launch cannot drift into two different repair behaviours.
    """
    return repair_ffmpeg(log).ready


def _download_portable_ffmpeg_windows(log: SetupLog) -> bool:
    """Install the pinned portable FFmpeg build (Windows last resort).

    The work lives in :mod:`shared.ffmpeg_portable`, which owns the *source*
    pin — version, asset, exact URL and expected SHA-256 — and performs the
    whole transaction: stream, verify the digest before extracting anything,
    validate every archive member, prove the pair in staging, promote the
    complete build with one directory rename into a versioned destination,
    prove it again at its final paths, and only then pin it through
    ``ffmpeg_health``.

    The name is kept because the call site above reads well, and because this is
    the Windows install route (v0.7.0: the only one; nothing is installed on the computer). What changed is that it can no longer trade a working FFmpeg for a
    broken one — every failure before the final pin leaves whatever was already
    pinned untouched.
    """
    pinned = ffmpeg_portable.acquire(log)
    if pinned is None:
        log.line("  Could not install a portable FFmpeg build.")
        return False
    ffmpeg_portable.cleanup_staging()
    return True


def _download_portable_ffmpeg_macos(log: SetupLog) -> bool:
    """The macOS install route (v0.8.x P1A, D3): the adopted app-owned build, proofs 1-7 on every acquisition and
    repair (:func:`shared.ffmpeg_portable.acquire_macos`). With no adopted build it installs nothing and says so.
    Leftovers of an interrupted acquisition (its own staging and ``.part`` files) are removed first."""
    build = ffmpeg_portable.MACOS_FFMPEG_PIN
    if build is not None:
        ffmpeg_portable.recover_macos_staging(build)
    owner = _owner() if _contained() else None
    return ffmpeg_portable.acquire_macos(log, owner=owner) is not None








# ===========================================================================
#  Launch the GUI
# ===========================================================================
def _launch_target() -> Path:
    return LAUNCHER if LAUNCHER.exists() else LAUNCHER_FALLBACK


# Seconds to watch a freshly-spawned GUI before declaring the launch a success.
# An import error / broken venv / Tk failure dies within a few hundred ms, so a
# short grace window reliably catches a crash without making a healthy launch
# wait. The launch is already detached, so this delay is never user-visible on
# the fast path (the .command/.bat has already backgrounded this process).
_LAUNCH_GRACE_SECONDS = 1.5


def _tail_text(path: Path, max_lines: int = 25) -> str:
    """Return the last ``max_lines`` lines of ``path`` (best-effort, never raises)."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-max_lines:])
    except Exception:
        return ""


def launch_gui(log: SetupLog) -> bool:
    """Spawn the launcher GUI detached so this process can exit.

    The child's stdout+stderr are redirected to
    ``files/runtime-data/logs/launch_<date>.log`` so a crash during import/startup is never
    invisible. On the fast path the ``.command``/``.bat`` send *this* process's
    output to the void (and on Windows the GUI runs windowless with no console),
    so without this capture a launcher crash produces a clean ``[Process
    completed]`` with no window and nothing to diagnose. After spawning we briefly
    watch the child: if it dies immediately, the captured output is surfaced and
    we report failure instead of a false success.
    """
    target = _launch_target()
    if not target.exists():
        log.line(f"  ERROR: no GUI to launch (looked for {LAUNCHER} and "
                 f"{LAUNCHER_FALLBACK}).")
        return False
    # Never pythonw.exe: Windows Smart App Control blocks that unsigned launcher (WinError 4551) and a fallback to it
    # would only fail later, out of sight. The window is kept off the screen by the creation flags below instead.
    py = venv_python()
    if not py.exists():
        log.line(f"  ERROR: venv interpreter missing at {py}.")
        return False

    # Make a bundled portable ffmpeg discoverable to the launched app.
    env = os.environ.copy()
    # A leftover scripts/Universal is reported where a person can see it: one status-bar line in the window being
    # started (this process has no console on Windows). Only a real GUI launch sets it, so --venv-check and
    # --launch-only cannot report it twice, and nothing here may stop the launch.
    env.pop(STARTUP_NOTICE_ENV, None)
    env.pop(HIDDEN_LAUNCH_ENV, None)  # a marker for the hand-off only; the window and its workers never see it
    try:
        notice = stale_layout_notice()
        if notice:
            env[STARTUP_NOTICE_ENV] = notice
            log.line(stale_layout_warning() or notice)
    except Exception:  # noqa: BLE001 - a notice is never worth a failed launch
        pass
    if _ffmpeg_in_bin():
        env["PATH"] = str(BIN_DIR) + os.pathsep + env.get("PATH", "")

    # Capture the GUI's stdout+stderr to a dated log so a startup crash is visible.
    launch_log_path = LOGS_DIR / f"launch_{datetime.now():%Y-%m-%d}.log"
    try:
        # v0.8.2 Phase 8: inside the try -- an app folder that cannot be written to has no log folder to make, and the
        # window itself then says why it cannot start (launcher._open_session_log).
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        launch_fh = open(launch_log_path, "a", encoding="utf-8")
        launch_fh.write(f"\n===== Launch {datetime.now():%Y-%m-%d %H:%M:%S} : "
                        f"{py} {target} =====\n")
        launch_fh.flush()
    except Exception:
        # Could not open the capture file — fall back to inherited stdio rather
        # than fail the launch outright.
        launch_fh = None

    log.line(f"Launching {target.name} via {py.name} "
             + (f"(GUI output -> {launch_log_path.name})…" if launch_fh is not None
                else "(GUI output not kept: the log folder cannot be written to)…"))
    try:
        kwargs: dict = {"cwd": str(SCRIPTS_DIR), "env": env}
        if launch_fh is not None:
            kwargs["stdout"] = launch_fh
            kwargs["stderr"] = subprocess.STDOUT
        if IS_WINDOWS:
            # CREATE_NO_WINDOW alone: the venv python.exe is a console-subsystem launcher that starts the real
            # interpreter. Under DETACHED_PROCESS (no console at all) that second process was given a fresh, visible
            # console (measured 2026-11-18, Windows Terminal host); under CREATE_NO_WINDOW it inherits a hidden one.
            # The GUI's own output goes to the launch log either way, and the process outlives this one regardless.
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            kwargs["close_fds"] = True
        else:
            kwargs["start_new_session"] = True
        proc = subprocess.Popen([str(py), str(target)], **kwargs)
    except Exception as exc:
        log.line(f"  ERROR launching GUI: {exc}")
        return False
    finally:
        # The child holds its own inherited copy of the handle; the parent's is
        # no longer needed (the survival check reads the log back by path).
        if launch_fh is not None:
            launch_fh.close()

    # Watch for an immediate crash so a broken launch is reported, not hidden.
    time.sleep(_LAUNCH_GRACE_SECONDS)
    rc = proc.poll()
    if rc is not None and rc != 0:
        log.line(f"  ERROR: the app window failed to start (exited with code {rc}).")
        tail = _tail_text(launch_log_path)
        if tail:
            log.line(f"  --- last lines of {launch_log_path.name} ---")
            for line in tail.splitlines():
                log.line("    " + line)
            log.line("  --- end ---")
        if launch_log_path.is_file():  # v0.8.2 Phase 8: never point at a log that could not be created
            log.line(f"  Full launch log: {launch_log_path}")
        else:
            log.line("  The window's output could not be kept: the app's log folder cannot be written to.")
        return False
    return True


#: Set for the process that ``hand_off_launch_only`` starts, so it never hands off again.
HIDDEN_LAUNCH_ENV = "ACT_LAUNCH_ONLY_HIDDEN"


def _has_console_window() -> bool:
    """Whether this process is attached to a console that has a window (Windows only; never raises)."""
    if not IS_WINDOWS:
        return False
    try:
        import ctypes

        return bool(ctypes.windll.kernel32.GetConsoleWindow())
    except Exception:  # noqa: BLE001 - not knowing means "do not hand off"
        return False


def hand_off_launch_only() -> Optional[int]:
    """Windows: run ``--launch-only`` in a process with a hidden console, so the batch file's window can close at once.

    The ``.bat`` starts ``--launch-only`` on the venv's ``python.exe`` (a console program) and used to start it on
    ``pythonw.exe`` so that nothing stayed on screen; Smart App Control refuses ``pythonw.exe``. Everything
    ``--launch-only`` does (health check, FFmpeg, Kokoro, the repair dialogs, the GUI start) takes seconds, so doing it
    in the batch file's own console would leave a black window open for all of it. Instead this starts the same command
    again with ``CREATE_NO_WINDOW`` and returns, and the .bat's console ends with it, as it did before.

    Returns ``None`` when there is nothing to hand off (not Windows, no console window to leave, or this already is the
    hidden process), ``0`` once the hidden process has started, and ``1`` -- said on the console, which is still there --
    when it could not be started, so a launch that did not begin is never reported as one that did. What the hidden
    process then does is in ``setup_<date>.log`` and ``launch_<date>.log``, exactly as it was under ``pythonw.exe``.
    """
    if not IS_WINDOWS or os.environ.get(HIDDEN_LAUNCH_ENV) or not _has_console_window():
        return None
    env = os.environ.copy()
    env[HIDDEN_LAUNCH_ENV] = "1"
    try:
        subprocess.Popen([sys.executable, str(_THIS), "--launch-only"], cwd=str(REPO_ROOT), env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW, close_fds=True)
    except Exception as exc:  # noqa: BLE001 - reported, and the launch is declared failed
        LOG.line(f"  ERROR: the app could not be started ({exc}).")
        return 1
    return 0


# ===========================================================================
#  Orchestration (headless worker — drives the steps, reports progress)
# ===========================================================================
def run_setup(progress: Callable[[int, str], None], log: SetupLog,
              headless: bool = False) -> tuple[bool, str]:
    """Build the app's base installation. ``progress(step_index, message)`` updates the UI.

    The base is always the same: a private environment with every package of the dependency lock (no voice engine's
    packages since v0.8.2 Phases 5C/5D: Kokoro and Chatterbox Turbo have environments of their own, installed only
    when chosen), FFmpeg and the Edge voices' English sentence data (a few MB; a failed
    fetch is not fatal). v0.7.0: no voice model is downloaded here. The optional voices
    are chosen in the wizard and installed afterwards, only through the consented setup worker
    (``shared.optional_setup_panel``), so this step never fetches a model at a moving upstream revision.

    With ``headless=True`` the install never requires a working Tk (used when no GUI-capable Python can be set up):
    the venv, dependencies, ffmpeg and the package-validation stage all run, but a Tk-less base is accepted instead of
    aborting. Returns ``(success, final_message)``.
    """
    total = BASE_SETUP_STEPS
    too_deep = install_path_problem() or long_path_runtime_problem(log)
    if too_deep:
        log.line(too_deep)
        return False, too_deep
    # v0.8.2 Phase 4: starting the installation is the consent to download what it installs (as it always was); a
    # repair or a launch asks first instead (:func:`_ask_download_consent`).
    allow_downloads(True)

    # v0.7.0 P04C: recovery and the environment's own replacement both rename
    # environments that may hold a voice engine, so the same lease as a repair
    # is held across them (and released before the long package and FFmpeg steps).
    lease, refusal = _take_engine_lease(log, "Setup was not started.")
    if refusal is not None:
        return False, refusal
    try:
        # An interrupted repair can leave no ``.venv`` at all, which looks exactly
        # like a fresh machine and would land here. Put the environment it set aside
        # back first, so a first run never starts by discarding one that worked.
        recover_interrupted_replacement(log, require_tk=not headless)

        progress(0, "Locating a suitable Python…")
        py_argv = find_suitable_python(log, prefer_tk=not headless)
        if py_argv is not None:
            # A >=3.13 interpreter can build a venv but loses Kokoro (its wheels
            # require <3.13). Before accepting it, try to install 3.12; keep the
            # newer interpreter only if 3.12 truly cannot be had.
            sel_ver = _interp_version_argv(py_argv)
            if sel_ver is not None and not _is_kokoro_compatible(sel_ver):
                log.line(f"Python {sel_ver[0]}.{sel_ver[1]} is too new for Kokoro "
                         "(needs <3.13) — attempting to install Python 3.12…")
                fixed = install_python(log, prefer_tk=not headless)
                fixed_ver = _interp_version_argv(fixed) if fixed is not None else None
                if _is_kokoro_compatible(fixed_ver):
                    py_argv = fixed
                else:
                    log.line(f"  Python 3.12 could not be installed — continuing on "
                             f"{sel_ver[0]}.{sel_ver[1]} — Edge TTS works, Kokoro "
                             "voices disabled.")
        if py_argv is None:
            py_argv = install_python(log, prefer_tk=not headless)
        if py_argv is None:
            return False, ("Python 3.12 could not be found or installed automatically.\n"
                           + ("Run Setup_and_Run-audiobook-creation-tool.bat again: it downloads the app's own "
                              "Python into this folder." if IS_WINDOWS else
                              "Run Setup_and_Run-audiobook-creation-tool.command again: it downloads the app's own "
                              "Python into this folder." if IS_MAC else
                              "Please install Python 3.12 and run setup again."))

        # Surface the chosen interpreter's capabilities up front (audit preflight).
        preflight_report(py_argv, log)

        if _SETUP_STOP.is_set():
            return False, _stopped(log)
        progress(1, "Creating the virtual environment…")
        if not _create_validated_venv(py_argv, log, headless):
            if _SETUP_STOP.is_set():
                return False, _stopped(log)
            return False, "Failed to create a working virtual environment (see the log)."
    finally:
        if lease is not None:
            lease.release()

    # A stop is honoured between steps (v0.7.2, ACT72-039); the packages step's pip is also ended at once.
    if _SETUP_STOP.is_set():
        return False, _stopped(log)
    progress(2, "Installing packages (largest step — please wait)…")
    # One owner for pip → real import proof → stamp, shared with the drift path.
    # The environment is bound to the pins it was just built from only once those
    # pins are proved to import, so a later release that changes the lock
    # is detected instead of ignored, and a broken install is never remembered as
    # a success.
    ok_req, reason = reconcile_requirements(log)
    if _SETUP_STOP.is_set():
        return False, _stopped(log)
    if not ok_req:
        if reason == RECONCILE_IMPORT_FAILED:
            return False, ("Python packages installed but could not be imported "
                           "(see the log). Setup did not complete.")
        return False, "Failed to install Python packages (see the log)."

    progress(3, "Setting up ffmpeg…")
    if not ensure_ffmpeg(log):
        # Non-fatal: Edge TTS still works without ffmpeg for some paths, but most
        # tools need it. Surface clearly rather than crash.
        if IS_MAC:
            # v0.8.x P1A (D3): a Mac uses only the app's own verified build, so an FFmpeg installed elsewhere would
            # never be used; asking the person to install one would be advice the app then ignores.
            return False, ("The audio tools (FFmpeg) could not be set up.\n"
                           "The app uses only its own verified FFmpeg build, downloaded into this folder, and tries "
                           "again by itself the next time it starts. See the log for what failed.")
        return False, ("ffmpeg could not be installed automatically.\n"
                       "Install it (https://ffmpeg.org/download.html) and re-run, "
                       "or see the log for the manual steps.")

    if _SETUP_STOP.is_set():
        return False, _stopped(log)
    progress(4, "Downloading the English sentence data…")
    fetch_sentence_data(log)

    progress(total, "Base setup complete.")
    # An out-of-range base builds a working venv but cannot install the pinned
    # Kokoro/Chatterbox wheels, so reporting a plain success would overstate what
    # this machine got. Setup already tried to obtain 3.12 above and could not;
    # say so rather than let "Setup complete." stand for a degraded install.
    if not is_full_feature_python(_interp_version_argv(py_argv)):
        return True, ("Setup finished with limits: no fully compatible Python "
                      f"({FULL_FEATURE_MIN[0]}.{FULL_FEATURE_MIN[1]}–"
                      f"{FULL_FEATURE_BELOW[0]}.{FULL_FEATURE_BELOW[1] - 1}) "
                      "could be installed, so the local Kokoro and Chatterbox "
                      "voices are unavailable. Edge TTS and the audio tools "
                      "work normally.")
    return True, "Setup complete."


def _stopped(log: SetupLog) -> str:
    log.line(SETUP_STOPPED_MESSAGE)
    return SETUP_STOPPED_MESSAGE


#: The base setup's steps: Python, environment, packages, FFmpeg, the English sentence data.
BASE_SETUP_STEPS = 5


def fetch_sentence_data(log: SetupLog) -> bool:
    """First-run setup's last base step: the Edge voices' English sentence data (``shared.nltk_store``), fetched into
    ``files/runtime-data/nltk_data`` against its pinned SHA-256. The wizard discloses it before Begin Setup, so this
    is the consented fetch. Never fatal: without it every voice still installs, and an Edge conversion asks again
    before it needs the data. Returns True when the data is in place."""
    problem = nltk_store.problem(REPO_ROOT)
    if not problem:
        log.line("English sentence data: already installed and intact.")
        return True
    log.line(f"English sentence data: {problem}; downloading it ({nltk_store.DOWNLOAD_SIZE_TEXT}, "
             f"nltk_data commit {nltk_store.SOURCE_COMMIT[:7]}, checked against its SHA-256)…")
    try:
        nltk_store.download(REPO_ROOT)
    except nltk_store.SentenceDataError as exc:
        log.line(f"  Not installed: {exc} The Edge voices ask again before the first conversion that needs it.")
        return False
    log.line("  Installed and checked.")
    return True

#: The five optional voice choices of the first-run wizard, in the approved order, with the approved defaults
#: (Kokoro checked, the other four unchecked) and what each one is. v0.8.0 Phase 3 appends OmniVoice, unchecked.
#: These are Windows' words, as released; :func:`optional_choices_for` gives a Mac its own OmniVoice line.
#: v0.8.2 Phase 5A: read from the engine registry (``tts.engines.registry``, standard library only), never a copy.
WINDOWS_OPTIONAL_CHOICES = _engine_registry.TABLES.optional_choices
#: macOS P4B: the OmniVoice line on a Mac, where it runs on Apple Silicon (P4A owner-accepted, 2026-11-16).
OMNIVOICE_MAC_NOTE = ("Six more cloned voices from a separate engine, on this Mac's GPU (Apple Silicon). "
                      "NON-COMMERCIAL: the model weights are CC-BY-NC and its audio tokenizer has its own licence; the "
                      "full terms are shown before anything is downloaded.")


def optional_choices_for(platform: str) -> tuple:
    """The wizard's optional voice choices on *platform*: Windows' exactly as released. On a Mac (macOS P4C) only the
    choices ``shared.engine_policy`` offers there -- Kokoro (checked, as released) and OmniVoice (unchecked), in that
    order -- with OmniVoice's own Mac line; Chatterbox Turbo and both Qwen3 choices are not offered at all."""
    if platform != engine_policy.MACOS:
        return WINDOWS_OPTIONAL_CHOICES
    return tuple((c, label, default, OMNIVOICE_MAC_NOTE if c == "omnivoice" else note)
                 for c, label, default, note in WINDOWS_OPTIONAL_CHOICES if engine_policy.component_offered(c, platform))


OPTIONAL_CHOICES = optional_choices_for(sys.platform)


def optional_estimates() -> dict:
    """``{component: "about N GB"}`` from the pre-venv estimate (manifest figures; no probe, no network).

    The Qwen3 engine is shared by both Qwen3 choices and counted once in the real plan; each Qwen3 line here includes
    it. Any failure leaves the sizes out rather than stopping setup.
    """
    try:
        from shared import optional_setup_client as client
        return client.estimate_texts([component for component, *_rest in OPTIONAL_CHOICES])
    except Exception:  # noqa: BLE001 - sizes are informative only
        return {}


def base_packages_estimate(platform: Optional[str] = None) -> str:
    """The app's own packages on *platform*, for the welcome text: ``"about 53.5 MB to download, about 196.5 MB once
    installed"`` (v0.8.2 Phase 8; the planner's figures: the download from the root lock for this platform, the
    measured installed size). It replaced a fixed "about 2.5 GB" that no longer described the base after v0.8.2
    Phases 5C/5D. Any failure leaves the size out rather than stopping setup or guessing."""
    try:
        from shared import optional_setup_client as client
        return client.base_packages_text(platform)
    except Exception:  # noqa: BLE001 - sizes are informative only
        return ""


def welcome_text(base_sizes: str) -> str:
    """The first-run window's opening paragraphs; *base_sizes* from :func:`base_packages_estimate` (empty: no size).
    The figures are the packages' alone (v0.8.2 Phase 8 planning review): what else setup keeps is named, not sized."""
    sizes = f"the packages alone: {base_sizes}; " if base_sizes else ""
    beyond = (" The app's own Python, its package tool, the copy of the packages kept for repairs and the audio tools "
              "take more space than these package figures.") if base_sizes else ""
    return ("This one-time setup installs what the app needs: a private Python environment with its packages "
            f"({sizes}each package checked against a fixed SHA-256), the audio tools (ffmpeg) and the English "
            f"sentence data the Edge voices use ({nltk_store.DOWNLOAD_SIZE_TEXT} from NLTK's data repository). "
            f"Everything is kept inside this folder.{beyond} Edge TTS voices work as soon as that is done.\n\n"
            "Choose the voices to install on this computer. Their exact downloads are shown for your review "
            "before anything is downloaded, and you can add or skip any of them later from the app.")


# ===========================================================================
#  The first-run window owns its optional-setup workers (v0.8.x P5-B)
# ===========================================================================
#: How long this setup process, once its first-run window has closed, lets a voice check or install that is still
#: running end its worker by itself before the orderly end ends whatever is left. A run asked to stop gives its worker
#: ``optional_setup_protocol.CANCEL_GRACE_S`` (10 s) and then ends the worker's process group, confirming it empty
#: within ``TERMINATE_WAIT_S`` (15 s), before it reaps the worker; this bound covers both, with a margin.
OPTIONAL_SETUP_SETTLE_S = 30.0


def own_optional_setup() -> Optional["child_ownership.Owner"]:
    """Make this setup process the owner of the optional-setup workers its first-run window starts (v0.8.x P5-B).

    POSIX: the ownership the app window gives the workers it starts (``launcher.main`` calls
    ``subprocess_utils.enable_containment``), held by setup's own owner (:func:`_owner`, which also ends this process's
    children at exit). ``qwen3_process.spawn`` then starts each worker as a class-A child: its own process group,
    started through ``child_entry.py`` on this process's lifeline. A worker under a lifeline starts its pip and engine
    probes the same way on its own lifeline, so each of them -- in a process group of its own -- ends when the worker
    ends, however the worker ends (a forced Cancel or time-out ends the worker's group), and the worker ends when this
    process ends, however it ends (SIGKILL, a crash, Force Quit, a closed Terminal window). Before, the first-run window
    owned nothing: the worker and its pip led sessions of their own, and a forced stop or the window's end left them
    running. Returns the owner, or ``None`` on Windows, where nothing changes (Job Objects).
    """
    if not _contained():
        return None
    from shared import subprocess_utils

    owner = _owner()
    subprocess_utils.enable_containment(LOG.line)  # the same object: both are ``child_ownership.owner()``
    return owner


def settle_optional_setup(owner: "child_ownership.Owner", bound_s: float = OPTIONAL_SETUP_SETTLE_S) -> bool:
    """The first-run window has closed (v0.8.x P5-B, POSIX): nothing new starts, each worker still running is ended by
    its own run within *bound_s*, and then the orderly end (bounded) ends whatever this process still owns.

    The order is the point. A worker's own run (``WorkerRun``) ends the worker's process group only while that group's
    id is proved to be the worker's, confirms it empty and only then reaps the worker (P5-A), and its outcome is a clean
    one only when that end was confirmed (P5-A-R1). The orderly end (``Owner.shutdown``) signals and reaps without
    holding that proof, so it waits until every run has reaped its worker. A worker still unreaped when *bound_s* is
    spent has its group ended the P5-A way first (``child_ownership.end_led_group``: proved, signalled, confirmed, never
    reaped there), so even then nothing is reaped before its group was judged; its run, if it is still going, then
    reports what it can prove (never a clean outcome it cannot). This process's lifeline ends anything after that.
    Returns True when nothing this process owned was still unreaped once the window had closed and *bound_s* allowed.
    """
    owner.begin_closing()  # from here no worker, pip or probe starts in this process: a request raises, nothing runs
    deadline = time.monotonic() + max(0.0, bound_s)
    while True:
        running = [child for child in owner.children() if child.proc.returncode is None]
        if not running or time.monotonic() >= deadline:
            break
        time.sleep(0.05)
    if running:
        LOG.line(f"Setup is closing: {len(running)} optional-setup process(es) had not ended {bound_s:.0f} s after the "
                 "window closed; they are being ended now.")
        for child in running:
            if child.kind == child_ownership.CLASS_A:
                child_ownership.end_led_group(child.proc, child.start_time)
    owner.shutdown()
    return not running


# ===========================================================================
#  First-run Tk dialog
# ===========================================================================
def _append_following(log_box, msg: str) -> None:
    """Add one line to a setup window's read-only log. Tk thread only.

    v0.7.2 Phase 6 (ACT72-059): the rule of the app's own Summary | Detailed log (``shared/job_ui.py``, ACT72-005),
    kept here because this file stays standard-library only. A reader is at the bottom when the newest line is on
    screen, even partly; then the log follows the new line. A reader who has scrolled up keeps their place -- Tk keeps
    the top line through an insert below the view -- and follows again once back at the bottom. A pane not yet laid
    out (one pixel high) has no reader to disturb, so it follows.
    """
    follow = log_box.winfo_height() <= 1 or log_box.dlineinfo("end-2c") is not None
    log_box.configure(state="normal")
    log_box.insert("end", msg + "\n")
    log_box.configure(state="disabled")
    if follow:
        log_box.see("end")


def run_with_gui(skip_kokoro_default: bool = False) -> int:
    """Show the first-run setup dialog: the optional voice choices this platform offers (five on Windows, Kokoro and
    OmniVoice on a Mac), the base install on a worker thread, then the review-and-install panel for the chosen voices,
    then launch the app."""
    import queue
    import tkinter as tk
    from tkinter import ttk, messagebox

    ui_queue: "queue.Queue[tuple]" = queue.Queue()

    root = tk.Tk()
    root.title("Audiobook Creation Tool — Setup")
    root.geometry("760x680")
    root.minsize(660, 600)
    try:
        ttk.Style().theme_use("vista" if IS_WINDOWS else "aqua")
    except Exception:
        pass

    container = ttk.Frame(root, padding=18)
    container.pack(fill="both", expand=True)

    # ---- Responsive wrapping ---------------------------------------------
    #
    # v0.6.1 Plan 4 Phase 12 remediation. The first-run dialog clipped its own
    # explanatory text at 1920x1080 / 100% scaling: the option descriptions were
    # long single-line ``ttk.Checkbutton`` labels, and **ttk.Checkbutton has no
    # wraplength option** (only ttk.Label and the classic tk widgets do), so
    # there was nothing to make them fold. Widening the window would only move
    # the cut, so instead every long string lives in a real wrapped Label whose
    # wraplength tracks the actual window width. The checkbuttons keep only a
    # short actionable phrase, which cannot outgrow the frame.
    _wrapped: list = []

    def _wrap_to_width(event=None) -> None:
        width = container.winfo_width()
        if width <= 1:  # not yet mapped
            return
        # A description has the container's width less its 18 px of padding on each side and its own 22 px indent (58 px), and
        # Tk lets a wrapped line run up to 4 px past its wraplength: 62 is the smallest margin at which no label is given less
        # than it asks for, measured 660-1400 px wide with both rosters (48 cut up to 14 px; 60 still cut 2 px; P5-F).
        target = max(320, width - 62)
        for label in _wrapped:
            if label.cget("wraplength") != target:
                label.configure(wraplength=target)

    container.bind("<Configure>", _wrap_to_width)

    # The five approved choices: Kokoro checked, Chatterbox, both Qwen3 choices and OmniVoice unchecked (their downloads
    # are several GB each); a Mac's two (P4C): Kokoro checked, OmniVoice unchecked. Choosing is not consent: nothing
    # optional is downloaded until the review screen's Install.
    choices = {component: tk.BooleanVar(value=(default and not (component == "kokoro" and skip_kokoro_default)))
               for component, _label, default, _note in OPTIONAL_CHOICES}
    state = {"started": False, "done": False, "ok": False, "stopping": False}
    sizes = optional_estimates()

    # ---- Intro view -------------------------------------------------------
    intro = ttk.Frame(container)
    ttk.Label(intro, text="Welcome to the Audiobook Creation Tool",
              font=("Segoe UI" if IS_WINDOWS else "Helvetica", 16, "bold")
              ).pack(anchor="w", pady=(0, 8))
    _intro_body = ttk.Label(intro, text=welcome_text(base_packages_estimate()), justify="left")
    _intro_body.pack(anchor="w", fill="x")
    _wrapped.append(_intro_body)

    # Each option is a SHORT checkbutton label plus a wrapped description below
    # it, so nothing can be cut off.
    for component, label, _default, note in OPTIONAL_CHOICES:
        size = sizes.get(component)
        ttk.Checkbutton(intro, text=label + (f" (up to {size})" if size else ""),
                        variable=choices[component]).pack(anchor="w", pady=(12, 0))
        _note = ttk.Label(intro, text=note, justify="left")
        _note.pack(anchor="w", padx=(22, 0), fill="x")
        _wrapped.append(_note)
    if any(component.startswith("qwen3") for component, *_rest in OPTIONAL_CHOICES):  # P4C: no Qwen3 note on a Mac
        _qwen_note = ttk.Label(
            intro,
            text=("Both Qwen3 choices share one voice engine (about 3.1 GB), downloaded once. Sizes are the most each "
                  "choice could download; files already on this computer are reused."),
            justify="left",
        )
        _qwen_note.pack(anchor="w", fill="x", pady=(12, 0))
        _wrapped.append(_qwen_note)

    btn_row = ttk.Frame(intro)
    btn_row.pack(side="bottom", anchor="e", pady=(12, 0), fill="x")
    ttk.Button(btn_row, text="Cancel", command=root.destroy).pack(side="right", padx=(8, 0))
    begin_btn = ttk.Button(btn_row, text="Begin Setup")
    begin_btn.pack(side="right")

    # ---- Path-length page (Windows, v0.8.0) --------------------------------
    # Shown INSTEAD of the welcome page when this folder is too deep for Windows as it is set up and switching long
    # paths on would be enough; and, for a folder where only OmniVoice is too deep, when OmniVoice is chosen. It offers
    # the two ways forward (move the app -- recommended -- or switch long paths on with Windows' own approval prompt)
    # and never changes anything unasked. A folder too deep even with long paths is not offered a change that could
    # not work: run_setup refuses it as before. Nothing here goes round install_path_problem: after a change that
    # reads back and works in a fresh process, setup starts again in a new process and passes the same rules.
    path_check = long_paths.assess(REPO_ROOT, app_path_limits()) if IS_WINDOWS else None

    def show_path_page(*, omnivoice_only: bool) -> None:
        def working() -> None:
            state["relaunch"] = True
            root.destroy()

        def without_omnivoice() -> None:
            choices["omnivoice"].set(False)
            page.pack_forget()
            intro.pack(fill="both", expand=True)
            begin()

        try:
            import ctypes
            window = int(ctypes.windll.user32.GetParent(root.winfo_id()) or 0)
        except Exception:  # noqa: BLE001 - the prompt then simply has no owner window
            window = 0
        page = long_paths.ChoicePage(container, path_check, on_close=root.destroy, on_working=working,
                                     on_skip=without_omnivoice if omnivoice_only else None, verify=prove_long_paths,
                                     window=window, wrapped=_wrapped, log=LOG.line)
        LOG.line(f"This folder's path is {path_check.length} characters and Windows long paths are off: showing the "
                 "two ways forward (" + ("OmniVoice only" if omnivoice_only else "the app") + ").")
        intro.pack_forget()
        page.pack(fill="both", expand=True)
        _wrap_to_width()

    if path_check is not None and path_check.app_offer:
        show_path_page(omnivoice_only=False)
    else:
        intro.pack(fill="both", expand=True)

    # ---- Progress view ----------------------------------------------------
    progress_frame = ttk.Frame(container)
    step_var = tk.StringVar(value="Starting…")
    ttk.Label(progress_frame, textvariable=step_var,
              font=("Segoe UI" if IS_WINDOWS else "Helvetica", 12, "bold")
              ).pack(anchor="w", pady=(0, 8))
    bar = ttk.Progressbar(progress_frame, mode="determinate", maximum=BASE_SETUP_STEPS)
    bar.pack(fill="x", pady=(0, 12))
    log_box = tk.Text(progress_frame, height=14, wrap="word", state="disabled",
                      font=("Consolas" if IS_WINDOWS else "Menlo", 9))
    log_box.pack(fill="both", expand=True)

    def ui_log(msg: str) -> None:
        ui_queue.put(("log", msg))

    LOG.set_ui_sink(ui_log)

    def on_progress(step: int, message: str) -> None:
        ui_queue.put(("step", step, message))

    # The selection is read once, on the Tk thread, when Begin Setup is pressed; the worker thread never reads a Tk
    # variable.
    selection: list[str] = []
    # POSIX (v0.8.x P5-B): this process's owner of the optional-setup workers, once the voices' phase has begun.
    optional_owner: list = []

    def worker() -> None:
        ok, final = run_setup(on_progress, LOG)
        ui_queue.put(("done", ok, final))

    def append_log(msg: str) -> None:
        _append_following(log_box, msg)

    def on_close_during_base() -> None:
        """Closing while the base installs (v0.7.2, ACT72-039). It used to end the process at once and leave a running
        pip owned by nobody. Now it asks; Yes stops setup (the running pip is ended with everything it started, no later
        step begins) and the window closes once the worker has reported, so nothing of this setup outlives it."""
        if state["done"] or state["stopping"]:
            if state["done"]:
                root.destroy()
            return
        if not messagebox.askyesno(
                "Stop setup?",
                "Stop setting up the app? It cannot be used until setup has finished, which happens the next "
                "time you start it with Setup_and_Run. Anything already installed is kept."):
            return
        state["stopping"] = True
        step_var.set("Stopping setup…")
        request_setup_stop()

    def begin() -> None:
        if state["started"]:
            return
        if (path_check is not None and path_check.omnivoice_offer and choices["omnivoice"].get()
                and not state.get("path_asked")):
            # The app fits here as Windows is set up; OmniVoice alone does not. Asked once, before anything starts.
            state["path_asked"] = True
            show_path_page(omnivoice_only=True)
            return
        state["started"] = True
        selection[:] = [c for c, *_rest in OPTIONAL_CHOICES if choices[c].get()]
        intro.pack_forget()
        progress_frame.pack(fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", on_close_during_base)
        threading.Thread(target=worker, daemon=True).start()

    begin_btn.configure(command=begin)

    def finish_and_launch(outcome: Optional[dict] = None) -> None:
        if outcome is not None:
            LOG.line(f"Optional voices: {outcome.get('state')} {outcome.get('message', '')}".rstrip())
        state["done"], state["ok"] = True, True
        LOG.line("Launching the app…")
        launch_gui(LOG)
        root.after(900, root.destroy)

    def optional_phase() -> None:
        """After the base: review and install the chosen voices (or launch straight away if none were chosen)."""
        if not selection:
            finish_and_launch()
            return
        from shared.optional_setup_panel import OptionalSetupPanel
        owner = own_optional_setup()  # before the panel's first check: every worker it starts is owned (P5-B)
        if owner is not None:
            optional_owner.append(owner)
        progress_frame.pack_forget()
        # v0.8.1: the wizard window is the platform's own light surface whatever the remembered app appearance is,
        # so the panel's outlined buttons use the Light palette. A bundle that cannot be built leaves the panel on
        # the generic styles; setup is never affected.
        try:
            from shared import appearance
            theme = appearance.build_bundle(ttk.Style(root), appearance.LIGHT, root=root)
        except Exception:  # noqa: BLE001 - presentation only
            theme = None
        panel = OptionalSetupPanel(container, REPO_ROOT, selection, on_done=finish_and_launch,
                                   intro="The app is installed. Next, the voices you chose.", theme=theme)
        panel.pack(fill="both", expand=True)

        def on_close() -> None:
            # Ask first, cancel only on Yes (v0.7.2, ACT72-038): asking close_requested() first cancelled the running
            # check or install before the question was even shown, so No still stopped it and launched the app.
            if panel.busy and not messagebox.askyesno(
                    "Stop setup?", "Stop installing the voices? Anything already working is kept."):
                return
            panel.close_requested()
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", on_close)
        panel.start()

    def poll() -> None:
        try:
            while True:
                item = ui_queue.get_nowait()
                kind = item[0]
                if kind == "log":
                    append_log(item[1])
                elif kind == "step":
                    _, step, message = item
                    step_var.set(message)
                    bar.configure(value=step)
                elif kind == "done":
                    _, ok, final = item
                    if state["stopping"]:
                        # The person stopped setup and the worker has now reported: nothing of it is still running.
                        state["done"], state["ok"] = True, False
                        LOG.line(SETUP_STOPPED_MESSAGE)
                        root.destroy()
                        return
                    bar.configure(value=bar["maximum"])
                    step_var.set(final.splitlines()[0])
                    if ok:
                        optional_phase()
                        return
                    state["done"], state["ok"] = True, False
                    messagebox.showerror("Setup did not complete", final)
                    _add_failure_buttons()
        except queue.Empty:
            pass
        if not state["done"]:
            root.after(120, poll)

    def _add_failure_buttons() -> None:
        fr = ttk.Frame(progress_frame)
        fr.pack(anchor="e", pady=(10, 0))
        ttk.Button(fr, text="Open log folder",
                   command=lambda: _open_folder(LOGS_DIR)).pack(side="right", padx=(8, 0))
        ttk.Button(fr, text="Close", command=root.destroy).pack(side="right")

    root.after(120, poll)
    root.mainloop()
    if optional_owner:  # POSIX (P5-B): the window is gone; its runs end their workers first, then the orderly end
        settle_optional_setup(optional_owner[0])
    if state.get("relaunch"):
        LOG.line("Windows long paths were switched on and work in a new process; setup starts again in a new process "
                 "so that it uses the setting.")
        LOG.close()
        return relaunch_setup()
    LOG.close()
    return setup_exit_code(started=state["started"], done=state["done"],
                           ok=state["ok"])


# ===========================================================================
#  First-run Tk dialog
# ===========================================================================


def _open_folder(path: Path) -> None:
    try:
        if IS_WINDOWS:
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif IS_MAC:
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


# ===========================================================================
#  HuggingFace cache redirect (keep the ~300 MB Kokoro model in the project tree)
# ===========================================================================
def _configure_hf_cache() -> Path:
    """Point the HuggingFace cache at ``files/runtime-data/models/huggingface/``.

    Without this, the ~300 MB Kokoro-82M model lands in the user's home
    (``~/.cache/huggingface/``). Setting ``HF_HOME`` here — before any kokoro /
    huggingface import in this process — and relying on ``launch_gui`` copying
    ``os.environ`` to the spawned GUI keeps the model inside the project folder,
    so uninstalling the app is just deleting the folder. ``HUGGINGFACE_HUB_CACHE``
    is set too for older kokoro/huggingface_hub versions that still read it.
    """
    hf_cache = RESOURCES_DIR / "models" / "huggingface"
    try:
        hf_cache.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    os.environ["HF_HOME"] = str(hf_cache)
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_cache / "hub"))
    return hf_cache


# ===========================================================================
#  Self-heal dialogs (small Tk windows reusing the first-run log-pane pattern)
# ===========================================================================
def show_repair_dialog(
    work: Callable[[], bool],
    *,
    title: str = "Repairing the Kokoro AI voice install…",
    detail: str = ("Installing the local AI voice libraries. This is a one-time "
                   "repair; Edge TTS voices work regardless."),
) -> bool:
    """Show a small progress window while ``work`` runs.

    Reuses the first-run flow's live-log pane: ``work`` runs on a worker thread
    and everything tee'd through ``LOG`` is mirrored into the Text pane. Returns
    ``work()``'s boolean result. If Tk cannot start (headless Python), ``work``
    is run directly with no window so the repair still happens.

    ``title``/``detail`` default to the original Kokoro wording, so the existing
    caller is unchanged; the Phase 12 requirements reconciliation passes its own.
    """
    try:
        import queue
        import tkinter as tk
        from tkinter import messagebox, ttk
    except Exception:
        return work()

    ui_queue: "queue.Queue[object]" = queue.Queue()
    result = {"ok": False, "done": False}
    #: Download questions from the worker, answered on this (the main) thread; any left when the window ends are No.
    pending: list[tuple[dict, threading.Event]] = []

    try:
        root = tk.Tk()
    except Exception:
        return work()
    root.title("Audiobook Creation Tool — Repairing")
    root.geometry("560x360")
    root.minsize(480, 300)
    try:
        ttk.Style().theme_use("vista" if IS_WINDOWS else "aqua")
    except Exception:
        pass

    frame = ttk.Frame(root, padding=14)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame, text=title,
        font=("Segoe UI" if IS_WINDOWS else "Helvetica", 12, "bold"),
    ).pack(anchor="w", pady=(0, 6))
    ttk.Label(
        frame, text=detail,
        wraplength=520, justify="left",
    ).pack(anchor="w", pady=(0, 8))
    bar = ttk.Progressbar(frame, mode="indeterminate")
    bar.pack(fill="x", pady=(0, 10))
    bar.start(12)
    log_box = tk.Text(frame, height=12, wrap="word", state="disabled",
                      font=("Consolas" if IS_WINDOWS else "Menlo", 9))
    log_box.pack(fill="both", expand=True)

    def ui_log(msg: str) -> None:
        ui_queue.put(msg)

    LOG.set_ui_sink(ui_log)

    def append(msg: str) -> None:
        _append_following(log_box, msg)

    def worker() -> None:
        ok = False
        try:
            ok = work()
        finally:
            result["ok"] = ok
            ui_queue.put(("__done__", ok))

    def ask_on_main_thread(question: str) -> bool:
        reply: dict = {"answer": False}
        answered = threading.Event()
        ui_queue.put(("__ask__", question, reply, answered))
        answered.wait()
        return bool(reply["answer"])

    global _CONSENT_ASKER
    _CONSENT_ASKER = ask_on_main_thread
    threading.Thread(target=worker, daemon=True).start()

    def poll() -> None:
        try:
            while True:
                item = ui_queue.get_nowait()
                if isinstance(item, tuple) and item and item[0] == "__done__":
                    result["done"] = True
                    bar.stop()
                    root.after(700, root.destroy)
                elif isinstance(item, tuple) and item and item[0] == "__ask__":
                    _tag, question, reply, answered = item
                    pending.append((reply, answered))
                    try:
                        reply["answer"] = bool(messagebox.askyesno(CONSENT_TITLE, question, parent=root))
                    except Exception:  # noqa: BLE001 - no answer is a No
                        reply["answer"] = False
                    finally:
                        answered.set()
                else:
                    append(str(item))
        except queue.Empty:
            pass
        if not result["done"]:
            root.after(100, poll)

    root.after(100, poll)
    try:
        root.mainloop()
    finally:
        LOG.set_ui_sink(None)
        _CONSENT_ASKER = None
        for item in [*pending, *[(entry[2], entry[3]) for entry in list(ui_queue.queue)
                                 if isinstance(entry, tuple) and entry and entry[0] == "__ask__"]]:
            item[1].set()  # a question the window can no longer show is answered No (the default reply)
    return bool(result["ok"])


def show_warning_dialog(title: str, message: str) -> None:
    """Show a non-blocking warning (Tk messagebox). Falls back to the log if Tk
    is unavailable so the message is never lost."""
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(title, message)
        root.destroy()
    except Exception:
        LOG.line(f"[WARNING] {title}: {message}")


def ensure_ffmpeg_ready_for_launch() -> FFmpegRepair:
    """Assess the audio tools and, if they are not usable, **repair them**.

    **The Phase 15 gap** was that the fast path never looked at ffmpeg at all,
    so a machine whose ffmpeg had become unusable launched cheerfully and failed
    inside the first conversion.

    **The PRE-PLAN-6 gap (C1)** was what happened next: this detected the
    problem, showed a blocking warning, and launched anyway. Every repair route
    setup already had was unreachable from the launch people actually perform,
    so the app's advice amounted to running the same launcher again — the same
    non-repairing path, with the same result.

    So this now repairs. The assessment is unchanged and still costs a healthy
    machine two ``-version`` calls of the pair already proven, touching no other
    candidate: sweeping PATH here would be how a launch provokes a security
    notification by poking a blocked stranger. Only once that pinned pair is
    gone, or has stopped running, does the wider repair open — behind the
    existing progress window, because it is real work with an end.

    Never blocks launch, and never warns: the caller collects the result and
    shows at most one notice *after* the GUI exists (§8.7).
    """
    pair = ffmpeg_health.ensure_ready(LOG)
    if pair is not None:
        LOG.line(f"FFmpeg health-check: verified {pair.directory}")
        return FFmpegRepair(True, (FFMPEG_ROUTE_EXISTING,))

    LOG.line("FFmpeg health-check: no usable ffmpeg/ffprobe pair — repairing.")
    outcome: dict = {}

    def _repair() -> bool:
        outcome["result"] = repair_ffmpeg(LOG, assessed=True)
        return outcome["result"].ready

    show_repair_dialog(
        _repair,
        title="Setting up the audio tools…",
        detail="The audio tools this app uses for audio conversion are missing "
               "or cannot run on this computer. They are being installed now; "
               "nothing is being deleted and your settings are untouched.",
    )
    result = outcome.get("result") or FFmpegRepair(False, (FFMPEG_ROUTE_EXISTING,))
    if result.ready:
        LOG.line("FFmpeg repaired and verified before launch.")
    else:
        LOG.line("FFmpeg could not be repaired; launching in limited mode.")
    return result


def _launch_with_kokoro_healthcheck(*, allow_repair_handoff: bool = True,
                                    notices: Optional[list[str]] = None) -> int:
    """Reconcile dependencies, probe Kokoro health, self-heal, then launch the GUI.

    Runs on *every* launch (both the ``--launch-only`` fast path used by the
    ``.bat``/``.command`` and the ``venv_is_valid()`` path in ``main()``), so a
    partial first-run install or a damaged Kokoro engine environment is repaired
    before the user ever hits a Kokoro batch. Never blocks launch: if a repair
    fails, the GUI still opens (Edge TTS works) and one notice follows it.

    **Repair first, then launch, then — at most once — say what is missing**
    (§8.7). Recoverable failures used to open a modal each, before the GUI
    existed: a stale environment, a missing FFmpeg and a broken Kokoro could
    stack three of them in front of a person who had double-clicked a launcher
    and walked away, with nothing on screen to explain them and no window
    behind them. They are collected in ``notices`` now and presented as one
    warning once ``launch_gui`` confirms the GUI actually started. A genuinely
    fatal environment still stops here, because there is no GUI to put it
    behind.

    The requirements reconciliation added in the v0.6.1 Plan 4 Phase 12
    remediation runs **first**, because a stale environment is exactly the case
    where Kokoro's own probe would otherwise be the only thing checked. When the
    pins are unchanged it is one file hash and costs nothing.

    Before any of that, the environment itself is assessed. The launcher used to
    decide this by asking whether ``pythonw.exe`` existed, which cannot tell a
    working environment from a wrecked one, and ``--launch-only`` returned here
    without ever calling ``venv_is_valid`` — so every recovery path the setup
    code already had was unreachable from a normal launch. A venv that needs
    replacing cannot be replaced from inside itself, so that case returns
    :data:`EXIT_VENV_REPAIR_REQUIRED` for the launcher to act on.

    ``notices`` seeds the one warning shown after the GUI opens (a repair that could not be completed says so there).
    """
    notices = list(notices or [])
    if allow_repair_handoff and unfinished_replacement():
        # Never run, or install packages into, a candidate an interrupted repair never proved (unfinished_replacement).
        LOG.line("An earlier environment repair did not finish — handing back to the launcher to finish it.")
        return EXIT_VENV_REPAIR_REQUIRED
    health = assess_venv_health(require_tk=True)
    LOG.line(f"Environment health: {health.state} ({health.reason})")
    if not allow_repair_handoff and health.state == VENV_REPAIRABLE:
        # A repair has just run. Asking for another one would be a loop, and the
        # honest reading of "still repairable" after a completed repair is that
        # this machine cannot do better — so launch anyway if the environment
        # can carry the app at all, and say what is wrong.
        LOG.line(f"  Still not fully healthy after a repair: {health.detail}")
        if not health.executes or not health.ssl:
            show_warning_dialog("The app's environment is not usable",
                                f"{health.detail}\n\nSee log: {LOG.path}")
            return 1
        LOG.line("  Launching with limits rather than repairing again.")
    elif health.state == VENV_REPAIRABLE:
        # Confirm against a real base before asking for a rebuild: "repairable"
        # was decided without knowing whether anything better is obtainable, and
        # for the version/Tk cases the honest answer may be "no, this is as good
        # as this machine gets" — which is a degraded launch, not a rebuild loop.
        if health.reason in ("incompatible-python", "no-tk"):
            base = find_suitable_python(LOG, prefer_tk=True)
            better = base is not None and is_full_feature_python(
                _interp_version_argv(base))
            health = assess_venv_health(require_tk=True,
                                        compatible_base_available=better)
            LOG.line(f"Environment health after checking for a better Python: "
                     f"{health.state} ({health.reason})")
        if health.state == VENV_REPAIRABLE:
            LOG.line(f"  {health.detail}")
            LOG.line("  Handing back to the launcher for an environment repair.")
            return EXIT_VENV_REPAIR_REQUIRED
    if health.state == VENV_ABSENT and allow_repair_handoff:
        return EXIT_VENV_REPAIR_REQUIRED
    if health.state == VENV_DEGRADED:
        LOG.line(f"  Launching with limits: {health.detail}")

    venv_py = venv_python()

    if not requirements_are_current() and kokoro_env.base_carries_kokoro(REPO_ROOT):
        # v0.8.2 Phase 5C: the update's base sync is about to remove the Kokoro packages an earlier version kept in
        # .venv. The Kokoro engine's own environment is built first, offline from the app's package cache (which the
        # base sync never empties), so the old packages are removed only after their replacement was installed or at
        # least attempted from the same kept files.
        moved: dict = {}

        def _move_kokoro() -> bool:
            moved["result"] = migrate_kokoro_out_of_base(LOG.line)
            return moved["result"] is None or moved["result"].ok

        show_repair_dialog(_move_kokoro, title="Moving the Kokoro voices…",
                           detail="The Kokoro voices now have an environment of their own. It is being built from "
                                  "the files already on this computer; nothing is deleted and your settings are "
                                  "untouched.")
        result = moved.get("result")
        if result is not None and not result.ok:
            LOG.line(f"  The Kokoro voices could not be moved now: {result.message}")
            notices.append(kokoro_offline_hint(result))

    if not requirements_are_current() and chatterbox_migration_due():
        # v0.8.2 Phase 5D: the same move for Chatterbox Turbo, where it was set up (its model is installed): its own
        # environment first, offline from the kept files, then the base sync removes the old packages.
        moved_cb: dict = {}

        def _move_chatterbox() -> bool:
            moved_cb["result"] = migrate_chatterbox_out_of_base(LOG.line)
            return moved_cb["result"] is None or moved_cb["result"].ok

        show_repair_dialog(_move_chatterbox, title="Moving the Chatterbox voices…",
                           detail="The Chatterbox Turbo voices now have an environment of their own. It is being "
                                  "built from the files already on this computer; nothing is deleted and your "
                                  "settings are untouched.")
        result = moved_cb.get("result")
        if result is not None and not result.ok:
            LOG.line(f"  The Chatterbox voices could not be moved now: {result.message}")
            notices.append(chatterbox_offline_hint(result))

    if not requirements_are_current():
        LOG.line("Requirements changed since this environment was set up.")
        outcome: dict = {}

        def _reconcile() -> bool:
            ok_req, message = ensure_requirements_current(LOG)
            outcome["message"] = message
            return ok_req

        show_repair_dialog(
            _reconcile,
            title="Updating the app's components…",
            detail="This version needs components the current installation does "
                   "not have yet. This is a one-time update; nothing is being "
                   "deleted and your settings are untouched.",
        )
        if not requirements_are_current():
            notices.append(
                "Some of the app's components could not be updated: "
                + outcome.get("message",
                              "some dependencies could not be installed."))
    else:
        # The fingerprint says which pins this environment was built against. It
        # cannot say the packages are still here, and it cannot say they still
        # import. Two different blind spots, so two different checks:
        #
        #   1. a cheap presence probe (~32 ms) every launch — a module with no
        #      spec at all cannot import, so absence is decisive immediately;
        #   2. a real import proof, re-established on a bounded schedule — the
        #      only thing that catches a module whose spec is fine but whose
        #      import raises (damaged native extension, missing DLL, broken
        #      import-time initialisation). None of those changes
        #      the lock, so without this a fingerprint match would hide
        #      them for as long as the pins stayed still.
        #
        # The proof costs ~6.8 s and is therefore not on every launch; the
        # recorded proof makes the steady state a single small file read.
        broken = ""
        present, detail = required_modules_present(venv_py)
        if not present:
            LOG.line(f"Required packages missing despite matching pins: {detail}")
            broken = detail
        elif not import_proof_is_current():
            LOG.line("Re-proving that the required packages still import…")
            proved, proof_detail, version = prove_required_imports(venv_py)
            if proved:
                record_import_proof(version)
                LOG.line(f"  All required packages import cleanly (Python {version}).")
            elif proved is None:
                # Could not run the probe. Not a finding; record nothing so the
                # next launch tries again rather than repairing on no evidence.
                LOG.line(f"  Import proof could not run: {proof_detail}")
            else:
                LOG.line(f"Required packages are present but do not import: "
                         f"{proof_detail}")
                broken = proof_detail

        if broken:
            repair: dict = {}

            def _repair_missing() -> bool:
                ok_fix, message = repair_missing_requirements(LOG, broken)
                repair["message"] = message
                return ok_fix

            show_repair_dialog(
                _repair_missing,
                title="Restoring the app's components…",
                detail="Some components this app needs are missing or damaged. "
                       "They are being reinstalled now; nothing is being deleted "
                       "and your settings are untouched.",
            )
            if not import_proof_is_current():
                notices.append(
                    "Some of the app's components could not be restored: "
                    + repair.get("message",
                                 "some dependencies could not be installed."))

    ffmpeg = ensure_ffmpeg_ready_for_launch()
    if not ffmpeg.ready:
        notices.append(ffmpeg.notice())

    _check_kokoro_engine(notices)
    _check_chatterbox_engine(notices)

    launched = launch_gui(LOG)
    if launched and notices:
        # One notice, and only now. A messagebox is modal while it is shown, so
        # this is only acceptable once there is a window behind it.
        show_warning_dialog(
            "Some features are unavailable",
            "\n\n".join(notices) + f"\n\nSee log: {LOG.path}",
        )
    LOG.close()
    return 0 if launched else 1


def _check_kokoro_engine(notices: list[str]) -> None:
    """The launch's Kokoro check (v0.8.2 Phase 5C: of its own environment, ``shared.kokoro_env``). Not installed is
    no finding (Edge and everything else work; the voice setup offers Kokoro). An environment its receipt does not
    vouch for (the app folder moved, an update changed Kokoro's lock, an unfinished install) is made whole again
    offline from the kept files; then the released proof-and-self-heal applies to it. Never blocks the launch."""
    state = kokoro_env.assess(REPO_ROOT)
    if state.state == kokoro_env.ABSENT:
        LOG.line("Kokoro voices: not installed (the voice setup offers them; Edge TTS works without them).")
        return
    if state.state != kokoro_env.READY:
        LOG.line(f"Kokoro environment: {state.reason} — making it whole again from the files kept on this computer…")
        rebuilt: dict = {}

        def _rebuild() -> bool:
            rebuilt["result"] = rebuild_kokoro_engine(LOG.line)
            return rebuilt["result"].ok

        show_repair_dialog(_rebuild)
        result = rebuilt.get("result")
        if result is None or not result.ok:
            message = result.message if result is not None else "the repair could not run"
            LOG.line(f"  Kokoro environment not repaired: {message}")
            notices.append(kokoro_offline_hint(result or kokoro_env.Result(False, message)))
            return
    venv_py = kokoro_env.python(REPO_ROOT)
    ok, reason = kokoro_is_healthy(venv_py)
    LOG.line(f"Kokoro health-check: {reason}")
    # ``ok is None`` is unverified (the proof could not finish): not healthy, and not broken, so no repair.
    if ok is False and kokoro_repair_is_worthwhile():
        LOG.line("Kokoro voices not usable — attempting an in-venv repair…")
        # The repair proves the result itself: building the G2P loads the same native files a first synthesis
        # would, so Smart App Control evaluates them inside this dialog -- without the model, so no surprise
        # ~300 MB download.
        repair_result: dict = {}

        def _repair_kokoro() -> bool:
            repair_result["ok"] = ensure_kokoro_installed(venv_py, LOG.line)
            return bool(repair_result["ok"])

        show_repair_dialog(_repair_kokoro)
        if repair_result.get("ok") is None:
            # The repair finished without a completed proof; asking again now would just wait out the same limit.
            ok, reason = None, "the repair finished but its proof could not complete"
        else:
            ok, reason = kokoro_is_healthy(venv_py)
        LOG.line(f"Kokoro health-check after repair: {reason}")
    elif ok is False:
        LOG.line("  A repair already ran for this environment and could not fix it; not repeating it today.")
    if ok is None:
        notices.append(kokoro_unverified_message(reason))
    elif not ok:
        fix = ("" if "application control" in reason.lower() or "4551" in reason else
               venv_layout.shown(" Starting the app again on another day repeats the repair; the setup log is in "
                                 "files\\runtime-data\\logs."))
        notices.append(
            f"The local Kokoro AI voices are unavailable: {kokoro_failure_message(reason)}. Edge TTS and "
            f"the other voices still work.{fix}")


def _check_chatterbox_engine(notices: list[str]) -> None:
    """The launch's Chatterbox Turbo check (v0.8.2 Phase 5D: of its own environment, ``shared.chatterbox_env``). Not
    offered here or not installed is no finding. A ready environment is trusted by its receipt -- the torch-importing
    proof is never on a healthy launch. One its receipt does not vouch for (the app folder moved, an update changed
    Chatterbox's lock, an unfinished install) is made whole again offline from the kept files, which proves it. Never
    blocks the launch."""
    if not engine_policy.is_offered(engine_policy.CHATTERBOX):
        return
    state = chatterbox_env.assess(REPO_ROOT)
    if state.state == chatterbox_env.ABSENT:
        LOG.line("Chatterbox Turbo voices: not installed (the voice setup offers them; Edge TTS works without them).")
        return
    if state.state == chatterbox_env.READY:
        return
    LOG.line(f"Chatterbox environment: {state.reason} — making it whole again from the files kept on this computer…")
    rebuilt: dict = {}

    def _rebuild() -> bool:
        rebuilt["result"] = rebuild_chatterbox_engine(LOG.line)
        return rebuilt["result"].ok

    show_repair_dialog(_rebuild)
    result = rebuilt.get("result")
    if result is None or not result.ok:
        message = result.message if result is not None else "the repair could not run"
        LOG.line(f"  Chatterbox environment not repaired: {message}")
        notices.append(chatterbox_offline_hint(result or chatterbox_env.Result(False, message)))


# ===========================================================================
#  Entry point
# ===========================================================================
def _platform_sane() -> bool:
    """Refuse to run the wrong OS's flow (defence in depth; the .bat/.command
    already gate this)."""
    return IS_WINDOWS or IS_MAC or sys.platform.startswith("linux")


#: How many directory entries the leftover-layout check looks at before it stops. The folder it examines is normally
#: absent and otherwise small; the bound only keeps a pathological leftover from slowing a launch.
STALE_LAYOUT_SCAN_LIMIT = 4000

#: The environment variable through which a launch hands a one-line notice to the launcher window it starts. The
#: launcher shows it once in its status bar and removes it; ``--venv-check`` and ``--launch-only`` therefore cannot
#: show it twice, because only an actual GUI launch sets it. (Keep the name in step with ``scripts/launcher.py``.)
STARTUP_NOTICE_ENV = "ACT_STARTUP_NOTICE"

#: File types that mark a leftover ``scripts/Universal`` as the old application tree rather than debris.
_STALE_SUFFIXES = {".py": "Python", ".json": "JSON"}


def _scan_stale_layout(repo_root: Optional[Path] = None, *,
                       limit: int = STALE_LAYOUT_SCAN_LIMIT) -> Optional[tuple[Path, dict, bool]]:
    """``(folder, {kind: count}, capped)`` for a leftover ``scripts/Universal`` holding Python or JSON files, else ``None``.

    Bytecode caches (``__pycache__``) are ignored, so what a ``git pull`` across the move leaves behind stays silent. The
    scan is bounded by ``limit`` directory entries, only reads names, and never raises.
    """
    old = (Path(repo_root) if repo_root is not None else REPO_ROOT) / "scripts" / "Universal"
    try:
        if not old.is_dir():
            return None
        counts: dict[str, int] = {}
        seen = 0
        capped = False
        for _directory, directories, files in os.walk(old):
            directories[:] = [d for d in directories if d != "__pycache__"]
            for name in files:
                kind = _STALE_SUFFIXES.get(os.path.splitext(name)[1].lower())
                if kind:
                    counts[kind] = counts.get(kind, 0) + 1
            seen += len(files) + len(directories)
            if seen >= limit:
                capped = True
                break
    except OSError:
        return None
    return (old, counts, capped) if counts else None


def _describe_stale(counts: dict, capped: bool) -> str:
    parts = [f"{counts[kind]} {kind}" for kind in ("Python", "JSON") if kind in counts]
    text = " and ".join(parts)
    return f"at least {text}" if capped else text


def stale_layout_warning(repo_root: Optional[Path] = None, *,
                         limit: int = STALE_LAYOUT_SCAN_LIMIT) -> Optional[str]:
    """A one-line warning when the pre-v0.6.7 ``scripts/Universal`` folder still holds Python or JSON files, else ``None``.

    Until v0.6.7 the application lived under ``scripts/Universal``. Extracting a release over an old copy leaves that
    folder behind. Nothing imports from it, so it is harmless, but it can mislead a person reading the tree. This only
    *reports*: it never deletes, moves or edits anything.
    """
    scan = _scan_stale_layout(repo_root, limit=limit)
    if scan is None:
        return None
    old, counts, capped = scan
    return (f"WARNING: the old folder {old} (used before v0.6.7) still contains {_describe_stale(counts, capped)} "
            "file(s). This version does not use it. It is safe to delete by hand; the app never deletes it for you.")


def stale_layout_notice(repo_root: Optional[Path] = None, *,
                        limit: int = STALE_LAYOUT_SCAN_LIMIT) -> Optional[str]:
    """The same finding as a short sentence for the launcher window's status bar, else ``None``."""
    scan = _scan_stale_layout(repo_root, limit=limit)
    if scan is None:
        return None
    _old, counts, capped = scan
    return (f"Old folder scripts\\Universal is no longer used (it still holds {_describe_stale(counts, capped)} file(s)). "
            "Delete it by hand if you like; the app never deletes it.")


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audiobook Creation Tool bootstrap")
    parser.add_argument("--launch-only", action="store_true",
                        help="Health-check the existing installation, repair "
                             "only what is broken (packages, FFmpeg, Kokoro), "
                             "then launch the GUI. The fast path used once "
                             ".venv exists; it does not run first-run setup.")
    parser.add_argument("--skip-kokoro-download", action="store_true",
                        help="Default the first-run Kokoro voices choice to unchecked. "
                             "Since v0.8.2 Phase 5C the Kokoro engine has its own environment, "
                             "installed with the Kokoro voices by the voice setup.")
    parser.add_argument("--headless", action="store_true",
                        help="Install without requiring a working Tkinter GUI "
                             "(CLI-only fallback, used when Tk cannot be set up).")
    parser.add_argument("--self-test", action="store_true",
                        help="Run detection logic only — no installs, no GUI. "
                             "For developer verification.")
    parser.add_argument("--venv-check", action="store_true",
                        help="Classify the existing environment and exit. Used by "
                             "the Windows launcher, which cannot wait for the "
                             "detached GUI launch and so asks first. No installs, "
                             "no GUI, no launch.")
    parser.add_argument("--profile", choices=uv_runner.PROFILES,
                        help="Developer use: choose this copy's installation profile ('dev' adds pytest and the "
                             "test tools; 'user', the default, does not), keep it for every later launch, sync "
                             "the environment to it and exit. A profile is never chosen automatically.")
    parser.add_argument("--repair-venv", action="store_true",
                        help="Rebuild the Python environment and its packages, "
                             "then launch. Must be run from a base interpreter, "
                             "never from inside the venv being replaced. The "
                             "rebuild touches only the Python environment; the "
                             "launch that follows checks FFmpeg, as every launch "
                             "does, and repairs it if it is missing or cannot run.")
    args = parser.parse_args(argv)

    if not _platform_sane():
        LOG.line(f"Unsupported platform: {sys.platform}")
        return 2

    # Keep the HuggingFace model cache inside the project tree for every path
    # (self-test, fast launch, and first-run setup all inherit it).
    _configure_hf_cache()

    if args.self_test:
        return _self_test()

    if args.profile:
        return _set_profile(args.profile)

    if args.venv_check:
        return _venv_check()

    if args.repair_venv:
        return _repair_and_launch(headless=args.headless)

    if args.launch_only:
        # Fast path from the .bat/.command. Bounded self-heal — environment,
        # packages, FFmpeg, Kokoro — before launching, so a broken or partial
        # install is repaired on every launch and not only on a first run.
        handed_off = hand_off_launch_only()  # Windows: continue in a hidden-console process; None elsewhere
        if handed_off is not None:
            return handed_off
        return _launch_with_kokoro_healthcheck()

    # Fast path: a valid venv already exists → health-check Kokoro, then launch.
    if venv_is_valid():
        LOG.line("Existing virtual environment detected — launching.")
        return _launch_with_kokoro_healthcheck()

    # First run. Headless mode skips the Tk dialog (no GUI-capable Python).
    if args.headless:
        return _run_headless(skip_kokoro=args.skip_kokoro_download)
    return run_with_gui(skip_kokoro_default=args.skip_kokoro_download)


def _set_profile(profile: str) -> int:
    """``--profile``: record the explicit choice (transitional rule 3), then sync the environment to it in place when
    that is safe, and exit. Launches keep the recorded profile from then on."""
    select_profile(profile)
    LOG.line(f"Installation profile set to '{profile}'; every later launch keeps it.")
    problem = in_place_sync_problem() or ("" if VENV_DIR.exists() else "there is no environment yet")
    if problem:
        LOG.line(f"  The environment is brought to it by the next Setup_and_Run ({problem}).")
        LOG.close()
        return 0
    if requirements_are_current():
        LOG.line("  The environment already has this profile.")
        LOG.close()
        return 0
    ok, reason = reconcile_requirements(LOG)
    LOG.line("  The environment now has this profile." if ok else f"  The environment could not be synced ({reason}).")
    LOG.close()
    return 0 if ok else 1


def _venv_check() -> int:
    """Classify the environment for the launcher and exit. Never installs.

    Windows cannot use the launch path's own answer: it starts the GUI bootstrap
    detached so the console does not linger, which means the batch file is gone
    long before that process could report anything. So it asks this first — one
    bootstrap start plus one probe, ~150 ms measured — and only then starts the
    real launch. macOS already runs its launch synchronously and reads the same
    codes straight from it.
    """
    if unfinished_replacement():
        LOG.line("[venv-check] repairable: an earlier environment repair did not finish; it is finished first.")
        return EXIT_VENV_REPAIR_REQUIRED
    health = assess_venv_health(require_tk=True)
    if health.state in ("repairable", "absent"):
        # Only spend interpreter probes once the cheap answer says something is
        # wrong, and only for the two reasons where "is anything better even
        # available?" changes the verdict from repair to degraded-but-usable.
        if health.reason in ("incompatible-python", "no-tk"):
            base = find_suitable_python(LOG, prefer_tk=True)
            better = base is not None and is_full_feature_python(
                _interp_version_argv(base))
            health = assess_venv_health(require_tk=True,
                                        compatible_base_available=better)
    LOG.line(f"[venv-check] {health.state}: {health.detail}")
    if health.can_launch:
        return 0
    return EXIT_VENV_REPAIR_REQUIRED


#: Repairable reasons whose environment can still carry the app when the repair itself fails.
_LAUNCHABLE_UNREPAIRED = ("foreign-python", "damaged-packages", "repair-requested")


def _repair_and_launch(headless: bool) -> int:
    """Bounded environment repair, then the normal launch health path.

    Reached only from a launcher that was told :data:`EXIT_VENV_REPAIR_REQUIRED`,
    and running on a base interpreter rather than the venv's own.
    """
    ok, message = repair_venv(LOG, headless=headless)
    LOG.line(message)
    if not ok:
        kept = assess_venv_health(require_tk=not headless)
        if kept.state == VENV_REPAIRABLE and kept.reason in _LAUNCHABLE_UNREPAIRED and kept.executes and kept.ssl:
            # The environment that was kept still runs; refusing to open the app would leave the user nothing
            # (v0.7.0 D3). It opens with limits, says why, and the repair is tried again on the next start.
            LOG.line("  The environment that was kept still runs; launching it with limits.")
            # v0.8.2 Phase 6: a refusal is not a missing file, so it is never answered with the internet.
            advice = ("Start the app again once the other install, repair or voice at work in this copy has finished."
                      if message.startswith(REPAIR_REFUSED) else
                      "If this keeps happening, connect to the internet and start the app again: a package file that "
                      "is missing or damaged on this computer is then downloaded again.")
            return _launch_with_kokoro_healthcheck(allow_repair_handoff=False, notices=[
                f"The app's environment could not be repaired: {message} {advice}"])
        show_warning_dialog("The app's environment could not be repaired",
                            f"{message}\n\nSee log: {LOG.path}")
        return 1
    # No second handoff: a repair has just run, so another request would loop.
    return _launch_with_kokoro_healthcheck(allow_repair_handoff=False)


def _run_headless(skip_kokoro: bool) -> int:
    """First-run setup with no Tk dialog: build venv + deps + ffmpeg + validate.

    Used when the launcher could not set up a GUI-capable Python. No optional voice is installed here: that needs the
    review screen and a person's confirmation, so this unattended path never downloads a model.
    """
    LOG.line("Running headless setup (no setup window).")

    def progress(step: int, message: str) -> None:
        LOG.line(f"[step {step}] {message}")

    ok, final = run_setup(progress, LOG, headless=True)
    LOG.line(final)
    if ok:
        # v0.8.2 Phase 4 (minor finding 2): headless is also chosen where Tk works (qualification, remote setup), so
        # the summary says what the environment really has instead of always claiming Tk is missing.
        if _tcl_tk_ok(venv_python()):
            LOG.line("Setup finished. The app window can start: run Setup_and_Run-audiobook-creation-tool"
                     + (".command." if IS_MAC else ".bat."))
        else:
            LOG.line("Setup finished. The graphical window needs Tk, which this environment cannot start. "
                     "To enable it: " + (
                         "run Setup_and_Run-audiobook-creation-tool.command again (it replaces the app's own Python "
                         "if it cannot start Tk)." if IS_MAC else
                         "run Setup_and_Run-audiobook-creation-tool.bat again (it replaces the app's own Python if "
                         "it cannot start Tk)."))
    LOG.close()
    return 0 if ok else 1


def _self_test() -> int:
    """Exercise the read-only detection paths without installing anything."""
    LOG.line("[self-test] Running detection-only checks (no installs)…")
    LOG.line(f"[self-test] REPO_ROOT        = {REPO_ROOT}")
    LOG.line(f"[self-test] VENV_DIR         = {VENV_DIR} (exists={VENV_DIR.exists()})")
    LOG.line(f"[self-test] venv_is_valid    = {venv_is_valid()}")
    LOG.line(f"[self-test] uv.lock          = {UV_LOCK_FILE} (exists={UV_LOCK_FILE.exists()})")
    LOG.line(f"[self-test] HF_HOME          = {os.environ.get('HF_HOME')}")
    # Exercise the Kokoro health-check path (detection only — never installs here; v0.8.2 Phase 5C: its own environment).
    kokoro_state = kokoro_env.assess(REPO_ROOT)
    if kokoro_state.state == kokoro_env.READY:
        k_ok, k_reason = kokoro_is_healthy(kokoro_env.python(REPO_ROOT))
        LOG.line(f"[self-test] kokoro health    = {k_ok} ({k_reason})")
    else:
        LOG.line(f"[self-test] kokoro health    = n/a ({kokoro_state.reason})")
    py = find_suitable_python(LOG)
    LOG.line(f"[self-test] suitable Python  = {py}")
    if py is not None:
        LOG.line(f"[self-test] capabilities     = {probe_capabilities(py)}")
    LOG.line(f"[self-test] ffmpeg on PATH   = {_ffmpeg_on_path()}")
    LOG.line(f"[self-test] ffmpeg in bin    = {_ffmpeg_in_bin()}")
    LOG.line(f"[self-test] ffprobe available= {_ffprobe_available()}")
    # Detection only: --self-test performs no installs and executes nothing, so
    # it reports the *pinned* pair rather than proving a new one.
    _pinned = ffmpeg_health.pinned_pair()
    LOG.line(f"[self-test] ffmpeg verified  = {_pinned.directory if _pinned else None}")
    LOG.line(f"[self-test] ffmpeg candidates= "
             f"{[str(p.directory) for p in ffmpeg_health.discover_pairs()]}")
    LOG.line(f"[self-test] launch target    = {_launch_target()} "
             f"(exists={_launch_target().exists()})")
    LOG.line("[self-test] OK — detection logic ran without side effects.")
    LOG.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
