"""The base environment (``env/.venv``): its receipt and import proof, the uv sync, its health, the Python it is built on.

* Receipts and proofs: what the environment was synced against (:func:`requirements_are_current`) and whether every
  required module really imported (:func:`import_proof_is_current`).
* Installing: the locked uv sync of ``env/pyproject.toml`` and ``uv.lock`` (:func:`sync_base_packages`) and the
  targeted repair of damaged packages, always after the download question.
* Health, one authority: :func:`assess_venv_health` (healthy, repairable, degraded or absent, and why).
* Where it may be installed: the Windows install-folder depth rule (:func:`install_path_problem`, with
  :mod:`act.runtime.long_paths`).
* The interpreter: the app's own managed CPython (:func:`find_suitable_python`) and its capability probes.

Replacing the environment is ``repair``'s; whether it is this copy's is ``ownership``'s. Standard library only.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Callable, Optional

from act.media.ffmpeg import health as ffmpeg_health
from act.runtime.env import integrity as venv_integrity
from act.runtime import long_paths
from act.runtime.env import uv as uv_runner
from act.runtime.env import python as app_python

from act.runtime.bootstrap import common, ownership, processes, dialogs
from act.runtime.bootstrap.common import SetupLog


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
#: v0.8.1 it was ``.requirements-state.json``; v0.9.0 P02-A retired every reading of that pip-era stamp: an environment
#: this copy's record does not name is neither used nor replaced -- :func:`assess_venv_health`.)
REQUIREMENTS_STATE_NAME = ".act-environment.json"
RECEIPT_SCHEMA = 1
#: The installation profile chosen for this copy, outside .venv so a rebuilt environment keeps it. Absent means the
#: user profile; only the bootstrap's ``--profile dev`` writes "dev" (transitional rule 3: never inferred from pytest).
PROFILE_FILE = common.RESOURCES_DIR / "environment-profile.json"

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


def requirements_state_path() -> Path:
    return common.VENV_DIR / REQUIREMENTS_STATE_NAME


def selected_profile() -> str:
    """The profile this copy is to have: ``"dev"`` only when a developer chose it explicitly, else ``"user"``."""
    try:
        payload = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return uv_runner.PROFILE_USER
    profile = payload.get("profile") if isinstance(payload, dict) else None
    return profile if profile in uv_runner.PROFILES else uv_runner.PROFILE_USER


def select_profile(profile: str) -> None:
    """Record an explicit profile choice (the bootstrap's ``--profile``). The user profile is recorded by removing the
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
    return {"home": str(uv_runner.managed_venv_home(common.REPO_ROOT)),
            "build": uv_runner.interpreter_build(common.REPO_ROOT),
            "archive_sha256": pins.python_sha256, "sys_version": pins.python_sys_version}


def import_proof_path() -> Path:
    return common.VENV_DIR / IMPORT_PROOF_NAME


def _interpreter_identity() -> Optional[list]:
    """``[path, size, mtime_ns]`` of the venv interpreter, or None.

    Cheap enough (one ``stat``) to check on every launch, and specific enough
    that a rebuilt or replaced environment cannot inherit an older proof: a new
    venv writes a new ``python.exe``, so size and timestamp both move.
    """
    py = common.venv_python()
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
    """SHA-256 of the base project (``env/pyproject.toml``) and its lock (``uv.lock``), line endings normalised. Empty
    string when either is missing.

    Hashing the files rather than a parsed package list means any change that could affect an install (a pin, a
    marker, a locked transitive version or hash, an index) counts as drift, with no parser to disagree with uv.
    """
    try:
        project = common.PYPROJECT_FILE.read_bytes().replace(b"\r\n", b"\n")
        lock = common.UV_LOCK_FILE.read_bytes().replace(b"\r\n", b"\n")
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
        "lock": uv_runner.lock_identity(common.REPO_ROOT),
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
    package failing its RECORD check are reinstalled (one locked sync, after the download question: package files kept on
    this computer are reused), every installed file is proved, the required imports are proved, and only then is the
    receipt written again."""
    invalidate_receipt()
    sink = _LineLog(log)
    damaged = tuple(sorted(venv_integrity.record_damage(common.VENV_DIR)))
    if not sync_base_packages(log, reinstall=tuple(names) + damaged):
        return False
    ok, _reason = _prove_and_record(sink)
    return ok


def _prove_and_record(log) -> tuple[bool, str]:
    """The tail every sync shares: RECORD proof, import proof, receipt, import proof record. (spaCy's English model
    belongs to the Kokoro environment since v0.8.2 Phase 5C: ``act.runtime.env.kokoro_env`` reinstalls it there.)"""
    if not prove_installed_files(log):
        return False, RECONCILE_PIP_FAILED
    before = _REINSTALLS[0]
    if not validate_installed_packages(log):
        return False, RECONCILE_IMPORT_FAILED
    if _REINSTALLS[0] != before and not prove_installed_files(log):
        return False, RECONCILE_PIP_FAILED  # what the import repair reinstalled is proved too
    record_requirements_state(distributions=venv_integrity.installed_distributions(common.VENV_DIR),
                              health={"record": "ok", "imports": "ok", "proved_at": time.time()})
    record_import_proof()
    venv_integrity.package_damage(common.VENV_DIR)
    return True, RECONCILE_OK


def in_place_sync_problem() -> str:
    """Why uv must not sync ``.venv`` where it stands, or ``""``.

    uv deletes the whole environment when it decides to recreate it (an interpreter it cannot use), and with it anything
    else kept in that folder (Phase 3A/3B). It is therefore only ever run on the folder this copy's record names, whose
    interpreter may run and which this version's uv made; one of this copy's that does not is rebuilt through the
    recorded replacement (:class:`VenvReplacement`), and a folder the record does not name is never changed
    (:func:`replacement_refusal`)."""
    if not os.path.lexists(common.VENV_DIR):
        return ""
    # v0.9.0 P02-B-R2: asked immediately before every sync, so the folder's recorded identity is checked again right
    # before uv may touch it; then whether its interpreter may run, then whether it is this version's uv's.
    if ownership.ownership_problem(common.VENV_DIR):
        return "this copy of the app's record does not show that it made it"
    return ownership.interpreter_problem() or ownership.compatibility_problem()


#: How many targeted reinstalls this process has run (so a proof knows when files changed under it).
_REINSTALLS = [0]
#: Whether uv really synced in this process since the last prune (only then is there anything to tidy).
_SYNCED = [False]
#: What to do when this copy's uv is missing or not the pinned program: stage 0 (the launcher's first step) installs and
#: proves it on every launch, so this only happens when the app was started some other way.
_UV_FROM_LAUNCHER = ("The launcher's first step installs and checks the app's pinned uv: start the app from "
                     "Setup_and_Run.")


def sync_base_packages(log: Callable[[str], None], *, reinstall: tuple = (), refresh: tuple = ()) -> bool:
    """``uv sync --locked`` of ``.venv`` for this copy's profile: one sync, after the download question.

    v0.9.0 P02-B retired the mandatory offline trial (a sync with ``--offline`` first, and the internet only when uv's
    output said the cache lacked a file). Installing or repairing may need the internet, so the person is asked first
    (:func:`_ask_download_consent`; starting first-run setup is that consent); then one locked sync runs, and uv reuses
    every package file the repair cache already holds and downloads only the rest, each checked against the lock. A No,
    or nobody to ask, changes nothing. ``reinstall`` names packages to reinstall (a targeted repair); ``refresh`` names
    packages whose cached files are fetched again (a damaged cache): after the consent, and only then, their cache
    entries are removed (``uv cache clean <names>``) so uv must download them. A failed sync is reported as one."""
    for path in (common.PYPROJECT_FILE, common.UV_LOCK_FILE):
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
    uv_problem = uv_runner.uv_problem(common.REPO_ROOT)
    if uv_problem:
        log(f"  ERROR: {uv_problem}. {_UV_FROM_LAUNCHER}")
        return False
    why = ("Some of the app's kept package files are damaged and must be downloaded again." if refresh else
           "Installing or repairing the app's Python packages needs the internet for any package files not already "
           "kept on this computer.")
    if not dialogs._ask_download_consent(log, why):
        log("  The packages were not installed: downloading them was not allowed, so nothing was installed or "
            "downloaded.")
        return False
    if refresh:
        code, _lines = processes._uv(uv_runner.cache_clean_command(common.REPO_ROOT, refresh), offline=True, log=log,
                                     env_dir=None)
        if code != 0:
            log(f"  [!!] uv could not remove the damaged kept files (exit {code}); nothing was downloaded.")
            return False
    command = uv_runner.sync_command(common.REPO_ROOT, common.VENV_DIR, profile=profile, offline=False,
                                     reinstall_packages=tuple(reinstall) + tuple(refresh), refresh_packages=refresh)
    code, _lines = processes._uv(command, offline=False, log=log, env_dir=common.VENV_DIR)
    _SYNCED[0] = _SYNCED[0] or code == 0
    if code not in (0, processes.PIP_STOPPED):
        log(f"  [!!] uv could not install the packages (exit {code}).")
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
        damaged = venv_integrity.record_damage(common.VENV_DIR)
        if not damaged:
            log.line("  Every installed file matches its record.")
            return True
        shown = "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:4])
        log.line(f"  [!!] Installed files do not match their records ({len(damaged)} package(s): {shown}).")
        if attempt is None:
            return False
        names = tuple(sorted(damaged))
        if attempt == "cache":
            log.line("  Reinstalling them (package files kept on this computer are reused)…")
            ok = sync_base_packages(log.line, reinstall=names)
        else:
            log.line("  They were damaged in the kept files themselves; fetching them again…")
            ok = sync_base_packages(log.line, refresh=names)
        if not ok:
            return False
    return False


def _prune_cache(log: "SetupLog") -> None:
    """``uv cache prune`` after a successful sync: only entries nothing refers to are removed. Never fatal."""
    if not _SYNCED[0] or uv_runner.uv_problem(common.REPO_ROOT):
        return
    _SYNCED[0] = False
    code, _lines = processes._uv(uv_runner.cache_prune_command(common.REPO_ROOT), offline=True, log=lambda line: None,
                                 env_dir=None)
    if code != 0:
        log.line(f"  (The package cache could not be tidied, exit {code}; nothing depends on it.)")


# v0.8.2 Phase 5C: spaCy's English model is installed into the Kokoro engine's own environment from the verified kept
# wheel after each Kokoro sync (``act.runtime.env.kokoro_env.install_kept_spacy_model``), never into this base environment.


def ensure_requirements_current(log: "SetupLog") -> tuple[bool, str]:
    """Reconcile this environment with the base project's lock (``env/uv.lock``) if it changed.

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

    v0.9.0 P02-B-R2 (finding I): the default entry point asks this before anything else, so an environment this copy
    did not make, or whose interpreter may not run, is False without being run (:func:`execution_problem`).
    """
    py = common.venv_python()
    if not os.path.lexists(py) or ownership.execution_problem():
        return False
    if not py.exists():
        return False
    try:
        r = processes._child_run(
            [str(py), "-c", "import sys, ssl; print(sys.version)"],
            capture_output=True,
            text=True,
            timeout=30,
            **processes._hidden(),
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

#: v0.9.0 P02-A: the reason a health check gives for a ``.venv`` this copy of the app cannot show it made. Since P02-B-R2
#: that is decided by the base environment's ownership record alone (:func:`ownership_problem`), never by what the folder
#: holds: such a folder is never run, synced into, set aside or deleted, and a repair refuses (:func:`replacement_refusal`).
UNOWNED_ENVIRONMENT = "unowned-environment"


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
        r = processes._child_run([str(venv_py), "-c", _VENV_PROBE],
                           capture_output=True, text=True, timeout=TK_PROOF_TIMEOUT_S, **processes._hidden())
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
    unproven = ownership.ownership_problem()
    if unproven:
        # v0.9.0 P02-A, P02-B, P02-B-R2: a folder the ownership record does not name (an earlier version's, someone
        # else's, a copy, an empty or substituted folder, a link). Judged from metadata before anything in it runs: an
        # interpreter nobody vouches for is never run to find out whether to trust it. v0.9.0 needs a fresh installation
        # folder and never migrates one; the repair it hands over to refuses to replace it (replacement_refusal).
        return VenvHealth(VENV_REPAIRABLE, UNOWNED_ENVIRONMENT, unproven)

    py = common.venv_python()
    if not os.path.lexists(common.VENV_DIR) or not os.path.lexists(py):
        return VenvHealth(VENV_ABSENT, "no-venv",
                          "No virtual environment has been created yet.")

    # v0.9.0 P02-B-R2: this copy made the folder, but its interpreter runs only when it is still exactly what this copy's
    # uv made, reached through no link (a Scripts junction, a substituted python.exe, a redirected home or macOS link).
    ineligible = ownership.interpreter_problem()
    if ineligible:
        return VenvHealth(
            VENV_REPAIRABLE, "interpreter-ineligible",
            f"The environment's Python cannot be used as it is ({ineligible}), so it was not run. It is rebuilt.")

    caps = probe_venv(py)
    if caps is None:
        return VenvHealth(
            VENV_REPAIRABLE, "interpreter-dead",
            "The environment's Python cannot run. It has to be rebuilt.")

    version, has_ssl, has_tk = caps["version"], caps["ssl"], caps["tk"]

    if not has_ssl:
        # pip and Edge TTS both need ssl; this is a real failure, not a nuisance.
        return VenvHealth(
            VENV_REPAIRABLE, "no-ssl",
            "The environment's Python cannot import ssl, so downloads and Edge "
            "voices cannot work. It has to be rebuilt.",
            version=version, ssl=False, tk=has_tk, executes=True)

    incompatible = ownership.compatibility_problem()
    if incompatible:
        # v0.9.0 P02-B-R2: compatibility, never ownership -- an approved future change of the uv pin lands here. The
        # environment still runs, so a declined rebuild launches it with limits (_LAUNCHABLE_UNREPAIRED).
        return VenvHealth(
            VENV_REPAIRABLE, "tools-changed",
            f"The environment does not match this version's package tool ({incompatible}). It is rebuilt (package files "
            "already kept in this folder are reused, and anything missing is downloaded only if you allow it).",
            version=version, ssl=True, tk=has_tk, executes=True)

    if not common.is_full_feature_python(version):
        shown = f"{version[0]}.{version[1]}"
        local = "Kokoro"  # the one local engine a too-new base Python affects (Chatterbox, too, until v0.9.0 P01-D)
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
            f"({common.FULL_FEATURE_MIN[0]}.{common.FULL_FEATURE_MIN[1]}–"
            f"{common.FULL_FEATURE_BELOW[0]}.{common.FULL_FEATURE_BELOW[1] - 1}) could be "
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

    if venv_integrity.repair_requested(common.VENV_DIR):
        return VenvHealth(
            VENV_REPAIRABLE, "repair-requested",
            "A repair of the app's environment was requested (Preferences & Data > Repair App Environment). It is "
            "rebuilt (package files already kept in this folder are "
            "reused, and anything missing is downloaded only if you allow it).",
            version=version, ssl=True, tk=has_tk, executes=True)

    damage = venv_integrity.package_damage(common.VENV_DIR, required=_locked_distributions(version))
    if damage:
        # v0.7.0 acceptance D3: files gone below intact metadata pass every other cheap check. v0.8.2 Phase 4: the
        # repair reinstalls the damaged packages in place first, and rebuilds only if that fails.
        return VenvHealth(
            VENV_REPAIRABLE, "damaged-packages",
            "Some of the app's Python packages are missing or damaged (" + "; ".join(damage) + "). They are "
            "reinstalled (package files already kept in this folder are "
            "reused, and anything missing is downloaded only if you allow it).",
            version=version, ssl=True, tk=has_tk, executes=True)

    return VenvHealth(VENV_HEALTHY, "ok", "The environment is healthy.",
                      version=version, ssl=True, tk=has_tk, executes=True)


def _locked_distributions(version: Optional[tuple]) -> tuple[str, ...]:
    """Names of every package the environment's current receipt says its sync installed -- so each one must still be
    installed. Empty without a current receipt (nothing then says what must be there; the launch syncs first)."""
    return tuple(entry.split("==", 1)[0] for entry in receipt_distributions())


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
#: own stricter limit, applied only to its own install: ``act.features.tts.engines.omnivoice.runtime.install_depth_problem``.)
#: v0.9.0 P03-C: the environments moved under ``env\`` (``env\.venv``, ``env\.venv-engines\<engine>``), 4 characters
#: deeper, so 136 became 140 -- PROVISIONAL, by arithmetic on the measurements above, not measured at the new place
#: (P03-D re-measures it on a real install). Cross-check, read-only, of the relative depths inside environments this
#: machine already held: Kokoro's deepest native library would be 139 at ``env\.venv-engines\kokoro``.
#: v0.9.0 P03-D, MEASURED on HOME-PC (2026-12-06) on two real installs at the new places, a fresh extracted candidate
#: (user profile) and the rebuilt canonical checkout (dev profile), with identical results: the base environment's
#: deepest native library is 124 (``env\.venv\...\numpy.libs\libopenblas64__...dll``), Kokoro's 139 (the same
#: OpenBLAS under ``env\.venv-engines\kokoro``), the managed Python's 76. So 139 + 4, the margin the native limits have
#: carried since v0.8.0 (OmniVoice's too): 143. The locks are pinned, so the margin covers only what one measurement
#: cannot see (a rebuilt wheel with a longer file name), not drift; a new lock is measured again.
DEEPEST_NATIVE_LIBRARY_CHARS = 143
#: The deepest file of any kind (165 characters, in .venv/engines/qwen3) plus a margin: the limit for every file when
#: Windows long-path support is switched off (its default on many computers). v0.8.2 Phase 4, measured 2026-11-27 on
#: this exact lock: a uv-built .venv reaches 155 (native 120), the managed Python 164 (a pip .pyc it never imports).
#: The repair cache reaches 171 (a torch header under files\runtime-data\uvc\archive-v0\<entry>\; natives 147), but
#: only uv reads or writes it, and uv (Rust) switches to \\?\ paths by itself past MAX_PATH; nothing in the app's
#: Python opens or removes a file in it (a test holds that), so it is outside this budget.
#: (v0.9.0 P03-B moved the managed Python to env\python\ and the cache to env\cache\uv\: 18 and 10 characters shorter
#: than the measured places, by arithmetic only; the environments and their re-measurement follow in P03-C/P03-D.)
#: v0.9.0 P03-C: 172 became 176, PROVISIONAL like the native limit above (+4 for ``env\``; P03-D re-measures). The base
#: repair's aside (``env\.venv.replaced``) and discard (``env\.venv.discarded``) names are 9 and 11 characters longer
#: than ``env\.venv``; the measured 155 becomes 159 there, 168 and 170 in them, within this limit (they are only renamed
#: and deleted, never run). Read-only cross-check: Kokoro's deepest file would be 170 at ``env\.venv-engines\kokoro``.
#: v0.9.0 P03-D, MEASURED (the two installs above): the deepest file is Kokoro's 170 (a transformers ``.pyc``); the
#: base environment reaches 124 (both profiles), so its repair folders reach 133 and 135; the managed Python 146 (a pip
#: ``.pyc`` it never imports), the models 142 (Kokoro's voice files under ``files\runtime-data\models``). The package
#: cache ``env\cache\uv`` reaches 159 (natives 137) and stays outside this budget (only uv touches it, as above).
#: 170 + 7, the margin the file limits have carried: 177.
DEEPEST_FILE_CHARS = 177
#: Windows' limits, from their one authority (v0.9.0 P05-A): 259 for a file without long paths, and 250 for a native
#: library loaded by its full path, long paths or not (measured; ``act.runtime.long_paths``). The folder limits that
#: follow are :func:`app_path_limits`: 82 as Windows comes, 107 with long paths (116 until P05-A, which the live probe
#: never let a setup reach: it loads a library at the folder + 143 and refused from 108).
WINDOWS_MAX_PATH = long_paths.WINDOWS_MAX_PATH
WINDOWS_MAX_NATIVE_LIBRARY_PATH = long_paths.WINDOWS_MAX_NATIVE_LIBRARY_PATH


def windows_long_paths_enabled() -> Optional[bool]:
    """Whether Windows long-path support is switched on (``None``: not Windows, or it could not be read)."""
    if not common.IS_WINDOWS:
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
    if not common.IS_WINDOWS:
        return ""
    root = Path(common.REPO_ROOT if root is None else root)
    length = _windows_length(str(root))
    enabled = windows_long_paths_enabled() if long_paths is None else long_paths
    limits = app_path_limits()
    limit = limits.long_paths if enabled else limits.default
    if length <= limit:
        return ""
    with_long_paths = limits.long_paths
    if enabled:
        other_way = ""
    elif length <= with_long_paths:
        # The first-run window offers this itself (act.runtime.long_paths); a repair, or a setting that could not be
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
        Path(common.REPO_ROOT if root is None else root),
        deepest_file=max(DEEPEST_FILE_CHARS, long_paths.OMNIVOICE_DEEPEST_FILE_CHARS),
        deepest_native=DEEPEST_NATIVE_LIBRARY_CHARS)


def long_path_runtime_problem(log=None, root: Optional[Path] = None) -> str:
    """Why setup cannot go on in a folder that depends on Windows long paths, else ``""``.

    Asked only after :func:`install_path_problem` accepted the folder, and only where the folder is deeper than Windows
    allows without long paths -- that is, where the depth rule passed *because* the setting reads "on". A registry
    value is not proof: Windows applies it per process, an organisation's policy can put it back, and a setting
    switched on moments ago may need a restart. So a new process is asked whether it has long paths, and it writes a
    file, installs a package and loads a native library as deep as the installation goes (:mod:`act.runtime.long_paths`).
    Anything short of that is a refusal before anything is installed -- never a way round the depth rule."""
    if not common.IS_WINDOWS:
        return ""
    root = Path(common.REPO_ROOT if root is None else root)
    if _windows_length(str(root)) <= app_path_limits().default:
        return ""  # everything here fits Windows' ordinary limits: long paths are not needed
    result = prove_long_paths(root)
    if log is not None:
        log.line("Windows long paths (this folder needs them): " + ("checked in a new process and working."
                                                                    if result.ok else "NOT working. " + result.message))
    return "" if result.ok else result.message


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
        return processes._run(_as_argv(py) + ["-c", f"import {module}"],
                              timeout=timeout).returncode == 0
    except Exception:
        return False


def _tcl_tk_ok(py) -> bool:
    """True only if Tk can actually *initialize* (not merely import, and not Tcl alone).

    Same proof as the venv probe (``_TK_PROOF_LINES``), bounded by ``TK_PROOF_TIMEOUT_S``; a timeout counts as no Tk.
    """
    try:
        return processes._run(_as_argv(py) + ["-c", "\n".join(_TK_PROOF_LINES)],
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
    exe = common.BIN_DIR / ("ffprobe.exe" if common.IS_WINDOWS else "ffprobe")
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
    pair = ffmpeg_health.pair_in(common.BIN_DIR) or next(
        iter(ffmpeg_health.discover_pairs()), None)
    log.line(f"  {mark(pair is not None)} ffmpeg + ffprobe found "
             f"({pair.directory if pair else 'nowhere yet'})")
    return caps


# ===========================================================================
#  Locate / install a suitable Python interpreter for the venv
# ===========================================================================
def find_suitable_python(log: common.SetupLog, prefer_tk: bool = True) -> Optional[list[str]]:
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
    if sys.executable and common.is_full_feature_python(cur_ver) and _is_app_python(sys.executable):
        if not prefer_tk or _tcl_tk_ok([sys.executable]):
            log.line(f"  Using the current interpreter: {sys.executable} "
                     f"(Python {cur_ver[0]}.{cur_ver[1]})")
            return [sys.executable]
    argv = [str(common.APP_PYTHON)]
    ver = _interp_version_argv(argv) if Path(argv[0]).exists() else None
    if ver is None:
        log.line("  No suitable Python found: the app's own Python is missing from this folder or does not run.")
        return None
    ver_str = f"{ver[0]}.{ver[1]}"
    if not common.is_full_feature_python(ver):
        log.line(f"  No fully compatible Python ({common.FULL_FEATURE_MIN[0]}.{common.FULL_FEATURE_MIN[1]}–"
                 f"{common.FULL_FEATURE_BELOW[0]}."
                 f"{common.FULL_FEATURE_BELOW[1] - 1}) found; Python {ver_str} is a degraded fallback — local "
                 "Kokoro voices are unavailable on it.")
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
        return os.path.samefile(os.path.realpath(executable), os.path.realpath(common.APP_PYTHON))
    except OSError:
        return False


def _shown(argv: list[str]) -> str:
    """Render an argv for a log line without pretending it is a command string."""
    return " ".join(argv)


def _interp_version_argv(argv: list[str]) -> Optional[tuple[int, int]]:
    try:
        r = processes._run(argv + ["-c",
                           "import sys;print('%d.%d' % sys.version_info[:2])"], timeout=30)
        if r.returncode == 0 and r.stdout.strip():
            major, minor = r.stdout.strip().split(".")
            return int(major), int(minor)
    except Exception:
        pass
    return None


def install_python(log: common.SetupLog, prefer_tk: bool = True) -> Optional[list[str]]:
    """Attempt to install Python 3.12, then re-locate it. Returns argv or None."""
    if common.IS_WINDOWS:
        # v0.8.2 Phase 4: nothing is installed on the computer. Stage 0 (Setup_and_Run-audiobook-creation-tool.bat ->
        # bootstrap_host.ps1, or bootstrap_host_fallback.cmd when PowerShell cannot run) installs the app's own Python
        # into this folder with the pinned uv, from ACT's own verified archive, with consent for any download.
        log.line("  The app's own Python is provided by Setup_and_Run-audiobook-creation-tool.bat; run it to "
                 "download it into this folder.")
    elif common.IS_MAC:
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
# (v0.9.0 P02-A retired ``venv_creation_cut_short``, the v0.8.x P1A check for a ``python -m venv`` creation cut short
# before pip was installed: since v0.8.2 Phase 4 ``.venv`` is made by uv only, and a folder this copy's record does not
# name is never run or replaced -- UNOWNED_ENVIRONMENT.)


def create_venv(py_argv: list[str], log: common.SetupLog) -> bool:
    """Create an empty ``.venv`` on the app's managed interpreter with the pinned uv (v0.8.2 Phase 4); the packages
    follow in one locked sync. ``py_argv`` is the interpreter :func:`find_suitable_python` proved, which is always
    ``APP_PYTHON``: uv itself is told only the exact version, with managed Pythons only."""
    log.line(f"Creating virtual environment at {common.VENV_DIR}…")
    problem = uv_runner.uv_problem(common.REPO_ROOT)
    if problem:
        log.line(f"  ERROR creating venv: {problem}. {_UV_FROM_LAUNCHER}")
        return False
    if py_argv and not app_python.is_own_base(common.REPO_ROOT, py_argv[0]):
        log.line(f"  ERROR creating venv: {py_argv[0]} is not the app's own Python.")
        return False
    try:
        command = uv_runner.venv_command(common.REPO_ROOT, common.VENV_DIR)
    except uv_runner.TargetRefused as exc:
        log.line(f"  ERROR creating venv: {exc}")
        return False
    code, lines = processes._uv(command, offline=True, log=lambda line: None, env_dir=None)
    if code != 0:
        log.line("  ERROR creating venv: " + (" ".join(lines[-3:]) or f"uv exit {code}"))
        return False
    log.line("  Virtual environment created.")
    return True


# Import name -> pip distribution name, for packages whose import name differs.
_PIP_NAME = {
    "fitz": "pymupdf",
    "PIL": "pillow",
    "edge_tts": "edge-tts",
}
# Required (non-optional) imports to verify after install. Kokoro is not among them: since v0.8.2 Phase 5C its
# packages are not in this environment at all (``.venv-engines/kokoro``, proved by ``_check_kokoro_engine``). numpy
# and soundfile are: the app itself assembles every local engine's audio with them (``act.features.tts.audio.audio_tail``,
# ``act.features.tts.engines.local_host``).
REQUIRED_IMPORTS = ["edge_tts", "pydub", "fitz", "mutagen", "PIL", "nltk", "numpy", "soundfile"]

# Imports that the lock gates to Python <3.13. On a newer interpreter the
# wheel is legitimately absent, so probing it would report a false failure and
# trigger a reinstall that cannot succeed. Skip them there instead. (Empty since v0.8.2 Phase 5D: Chatterbox, the
# last such import, left the base environment.)
_GATED_BELOW_313: frozenset = frozenset()


def validate_installed_packages(log: common.SetupLog) -> bool:
    """Import-test each required package; reinstall any that fail.

    An installer exiting 0 does not guarantee a package imports (a partial wheel, an ABI
    mismatch, a clobbered install). Probe each import explicitly and try one
    targeted locked reinstall (v0.8.2 Phase 4: ``uv sync --reinstall-package``) per failing module before giving up.
    Returns True if all import.

    Bounded by construction: at most one reinstall per required module (a fixed, short list), never a second for a
    distribution already reinstalled, and none at all once a reinstall has failed -- a failed sync (no cached files,
    downloads refused) would only fail again, asking the same download question each time.
    """
    py = common.venv_python()
    log.line("Verifying required packages import…")
    venv_ver = _interp_version_argv([str(py)])
    failed: list[str] = []
    reinstalled: set[str] = set()
    sync_failed = False
    for mod in REQUIRED_IMPORTS:
        if mod in _GATED_BELOW_313 and not common._is_kokoro_compatible(venv_ver):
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
        # no longer match their RECORD (the cause may be any package below it). A second module that
        # fails afterwards gets its own (minor finding 4): its cause may lie in a different distribution.
        damaged = tuple(sorted(venv_integrity.record_damage(common.VENV_DIR)))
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
        r = processes._child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=60, **processes._hidden(),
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
        r = processes._child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=IMPORT_PROBE_TIMEOUT_S, **processes._hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out.startswith("OK"):
            return True, "ok", out[2:].strip()
        return False, out or (r.stderr or "").strip() or "unknown", ""
    except Exception as exc:
        return None, f"probe unavailable: {exc!r}", ""
