"""omnivoice_setup.py — install, adopt or repair the OmniVoice engine and model (v0.8.0 Phase 3; uv since v0.8.2 5B).

The OmniVoice part of the app's ONE optional-voice installer. It is called only by
``act.runtime.setup.acquire.RealAcquirer``, in the setup worker, after the fresh plan was made, the person's consent
was proved to cover it and was spent; nothing here asks, plans or decides scope on its own, and nothing here runs at
import (the first-run window never imports it).

* **Packages (v0.8.2 Phase 5B).** The engine lives in ``env/.venv-engines/omnivoice``, an independent environment beside
  the app's ``env/.venv`` (approved A1), made by uv on this copy's managed CPython 3.12.15 (``uv venv``) and filled with
  exactly the hash-locked artifacts of ``env/projects/omnivoice/uv.lock`` (``uv sync --locked --no-dev
  --no-cache``, bytecode compiled, Windows copy / macOS clone; ``act.runtime.env.engine_env`` through ``act.runtime.env.uv``): 88
  packages on Windows (torch 2.8.0+cu128 only from the explicit CUDA 12.8 index), 86 on an Apple Silicon Mac (PyPI).
  No package cache is kept (approved A4/D-8): an interrupted or failed install keeps no packages, and the next one
  downloads them again. The v0.8.0-v0.8.1 route (verified wheels and offline pip into ``.venv/engines/omnivoice``) is
  gone, and v0.8.2 Phase 6 retired its package lists: the lock is the one source of the engine's packages.
* **Model.** Exactly the shipped manifest's snapshot (``tts/omnivoice_manifest.json``), each file by size and SHA-256,
  fetched through the caller's opener (the acquirer's scoped, budgeted door) and ``setup_support.download_file`` (resumes a
  ``.part``, accepts a file only at its exact size and hash). Package problems never re-download the model.
* **Proof before use.** An engine is accepted only after a direct RECORD check of every installed file
  (``act.runtime.env.integrity``: uv itself does not notice a modified or missing file) and the worker's own proof (pinned
  versions, isolation, imports, the GPU, an offline model load). Only then are the receipts written -- the one inside the
  environment (``act.runtime.env.engine_env``) and, last, the install receipt (``omnivoice_runtime.receipt_path``) -- and only
  then is it the engine in use (``omnivoice_runtime.venv_dir``).
* **Ownership (v0.9.0 P02-C).** Only this copy's record of the folder it made (``act.runtime.env.engine_env``) says the engine
  is its own. Anything else at ``env/.venv-engines/omnivoice`` -- a matching uv environment, a copy with its receipts, an
  empty or unknown folder, a link -- is refused with nothing changed: never adopted, run, moved or deleted.
* **Checking again.** This copy's own environment holding exactly the pinned set but with no current receipt is
  RECORD-checked and proved, never rebuilt or downloaded again (:func:`adopt_engine`). A check that shows it genuinely
  broken is recorded as rejected, so the next plan offers a repair -- under its own repair consent. A GPU, driver or
  memory problem rejects nothing.
* **Earlier engines.** v0.9.0 P02-A retired every recognition of an earlier version's engine: the v0.8.0-v0.8.1 engine
  at ``.venv/engines/omnivoice`` and the early sibling ``.venv-omnivoice`` are never used, adopted, moved or deleted (v0.9.0
  is installed in a fresh folder), and the v0.8.0-v0.8.1 installer's wheel folder is no longer emptied.
* **Repair.** This copy's own unfinished, rejected or damaged environment is removed and built again; an unfinished
  one whose environment uv already made is synced again in place (only what is missing is downloaded).
* **Locks.** ``setup.lock`` (every install and repair of this copy, and the repair of the app's own environment), then
  OmniVoice's ``inference.lock`` (every OmniVoice conversion holds it), and its ``engine.lock`` must be free (no worker
  left running), so no environment is changed while its worker is active. The proof also takes OmniVoice's machine-wide
  model guard, like a conversion.
* **Interruption.** A cancel stops the running download or child process with its whole tree (the caller's runner). A
  killed uv's partial downloads are cleared by the next install (``uv_runner.clear_stale_scratch``); an unfinished
  environment stays recorded as unfinished; nothing incomplete is ever ready.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

from act.runtime.env import venv_layout
from act.features.tts.engines.omnivoice import runtime as ov
from act.runtime import support as runtime_support
from act.runtime.setup import downloads as setup_support

CancelCheck = Callable[[], bool]
Progress = Callable[[dict], None]

#: How long one proof may take: a first torch import in a cold environment, Smart App Control's first look at each
#: new native file, and a model load (Phase 1 measured about 1.7 s for the load itself).
PROOF_TIMEOUT_S = 900.0
#: ``act.runtime.setup.health.APPLICATION_CONTROL_*``: Windows refuses the first load of each new unsigned native file
#: while it evaluates it, then allows it; only that refusal is retried, a bounded number of times.
APPLICATION_CONTROL_MARK = "Application Control policy"
APPLICATION_CONTROL_ATTEMPTS = 8
#: A proof that failed at one of these stages shows the environment itself is wrong (rejected: a repair is offered).
#: Any other failure (no usable GPU, the model would not load into memory, a busy guard) says nothing against it.
DAMAGING_STAGES = frozenset({"versions", "isolation", "import"})
#: The lines of uv's own output worth showing as a step while the engine installs (uv 0.13.10 wording).
UV_STEPS = ("Using CPython", "Creating virtual environment", "Resolved", "Prepared", "Installed", "Uninstalled",
            "Downloading", "Downloaded", "Bytecode compiled", "Audited", "error:", "Caused by:")


class OmniVoiceSetupError(RuntimeError):
    """One OmniVoice install step failed; the message is fit for a person and says what was kept."""


class ProofFailed(OmniVoiceSetupError):
    def __init__(self, message: str, *, stage: str = ""):
        super().__init__(message)
        self.stage = stage


def _check_cancel(cancel_check: Optional[CancelCheck]) -> None:
    setup_support._check_cancel(cancel_check)  # raises setup_support.SetupCancelled


def _require_inside(folder: Path, path: Path) -> None:
    """The write boundary: *path* lies lexically inside *folder*, and nothing from the repository root down to it is a
    link or junction. Checked immediately before and after each write."""
    if not venv_layout.is_within(folder, path):
        raise OmniVoiceSetupError(f"Refused to write {path}: it is outside {folder}.")
    unsafe = venv_layout.unsafe_component(ov.repo_root(), path)
    if unsafe is not None:
        raise OmniVoiceSetupError(f"Refused to write {path}: {unsafe} is a link or lies outside the app's folder.")


# --------------------------------------------------------------------------- #
# The install lock
# --------------------------------------------------------------------------- #
class InstallLock:
    """Exclusive right to change the OmniVoice installation of this copy, in the order every installer here uses.

    ``setup.lock`` keeps two installs or repairs of this copy apart (and a repair of the app's own environment, which
    takes it first); OmniVoice's ``inference.lock`` -- held by every OmniVoice conversion of this copy -- keeps an
    install from changing files a conversion is using; ``engine.lock`` must be free, so no OmniVoice worker is still
    running. All three are operating-system locks: a crash never leaves one stale.
    """

    def __init__(self) -> None:
        self._setup = runtime_support.FileLock(runtime_support.setup_lock_path())
        self._inference = runtime_support.FileLock(ov.inference_lock_path())
        self._held = False

    def acquire(self) -> None:
        ov.ensure_runtime_dir(ov.runtime_dir())
        if not self._setup.acquire():
            raise OmniVoiceSetupError("Another install or repair of this copy of the app is running (or the app's own "
                                      "environment is being repaired). Wait for it to finish; nothing was changed.")
        try:
            if not self._inference.acquire():
                raise OmniVoiceSetupError("The OmniVoice voices are being used by a conversion right now. Let it "
                                          "finish, or cancel it, before installing; nothing was changed.")
            engine = runtime_support.FileLock(ov.engine_lock_path())
            try:
                free = engine.acquire()
            finally:
                engine.release()
            if not free:
                raise OmniVoiceSetupError("The OmniVoice voice engine is still running (a conversion that has not "
                                          "stopped yet). Close the app and try again; nothing was changed.")
        except BaseException:
            # Refused, or a lock file that could not even be opened: whatever was taken is given back, so a failed
            # acquisition never leaves this copy looking busy to the next install, repair or cleanup.
            self._inference.release()
            self._setup.release()
            raise
        self._held = True

    def release(self) -> None:
        if self._held:
            self._inference.release()
            self._setup.release()
            self._held = False

    def __enter__(self) -> "InstallLock":
        self.acquire()
        return self

    def __exit__(self, *exc) -> None:
        self.release()


# --------------------------------------------------------------------------- #
# The model: missing or damaged pinned files fetched, every file proved, the record written
# --------------------------------------------------------------------------- #
def acquire_model(*, opener, progress: Progress, cancel_check: CancelCheck, allow_replace: bool,
                  sleep=time.sleep) -> int:
    """Fetch the pinned model files that are missing (or, under repair consent, damaged), then hash every file and
    record the verification (``omnivoice_runtime.verify_model_files``). Returns the bytes fetched."""
    problem = ov.model_folder_problem()
    if problem:
        raise OmniVoiceSetupError(problem)
    files = ov.model_spec()["files"]
    states = ov.model_file_states()
    for state, detail in states.values():
        if state == ov.FILE_UNVERIFIED:
            raise OmniVoiceSetupError(f"The OmniVoice model cannot be changed safely: {detail}.")
    damaged = [name for name, (state, _) in states.items() if state == ov.FILE_DAMAGED]
    if damaged and not allow_replace:
        raise OmniVoiceSetupError(f"The OmniVoice model file {damaged[0]} is not the approved one; replacing it needs a "
                                  "repair, confirmed on its own. Nothing was changed.")
    fetch = [name for name, (state, _) in states.items() if state != ov.FILE_READY]
    total, done = sum(files[name]["size"] for name in fetch), 0
    folder = ov.model_dir()
    if fetch:
        ov.ensure_runtime_dir(folder)
    for name in fetch:
        _check_cancel(cancel_check)
        target = folder.joinpath(*name.split("/"))
        _require_inside(folder, target)
        shown = {"done": done}

        def on_bytes(count: int, name: str = name) -> None:
            shown["done"] += count
            progress({"unit": "omnivoice-model", "step": "download", "done": shown["done"], "total": total,
                      "message": f"Downloading the OmniVoice model ({name})"})

        setup_support.download_file(ov.model_url(name), target, files[name]["size"], files[name]["sha256"], opener=opener,
                         progress=on_bytes, cancel_check=cancel_check, sleep=sleep)
        _require_inside(folder, target)
        done += files[name]["size"]
    progress({"unit": "omnivoice-model", "step": "verify", "done": 0, "total": 0,
              "message": "Checking every OmniVoice model file (SHA-256)"})
    _check_cancel(cancel_check)
    problems = ov.verify_model_files()
    if problems:
        raise OmniVoiceSetupError(f"The OmniVoice model is not the approved files after downloading ({problems[0]}).")
    return total


# --------------------------------------------------------------------------- #
# The engine: check, build, or (under repair consent) remove and build -- always at .venv-engines/omnivoice
# --------------------------------------------------------------------------- #
MODE_ADOPT, MODE_INSTALL, MODE_REPAIR = "adopt", "install", "repair"


def engine_mode(assessment: ov.EngineAssessment) -> Optional[str]:
    """What acquiring the engine unit means for *assessment* (``omnivoice_runtime.assess_install``): adopt, install,
    repair, or ``None`` (nothing may be done)."""
    return {ov.ENGINE_UNCHECKED: MODE_ADOPT, ov.ENGINE_ABSENT: MODE_INSTALL, ov.ENGINE_INCOMPLETE: MODE_REPAIR,
            ov.ENGINE_BROKEN: MODE_REPAIR}.get(assessment.state)


def remove_own_engine() -> None:
    """Remove ``env/.venv-engines/omnivoice`` and its receipt -- only the very folder this copy's record names
    (``engine_env.remove_environment``): what this copy did not make is never deleted."""
    from act.runtime.env import engine_env

    try:
        engine_env.remove_environment(ov.repo_root(), ov.ENGINE_KEY)
    except OSError as exc:
        raise OmniVoiceSetupError(f"The OmniVoice environment was not removed: {exc}") from None
    ov.clear_receipt()


def uv_problem() -> str:
    """Why the engine cannot be built by uv in this copy right now, or ``""``: the engine's project files, the pinned uv
    or this copy's managed CPython (stage 0 installs both) are missing or not the pinned ones."""
    from act.runtime.env import env_paths, uv as uv_runner

    root = ov.repo_root()
    for name in env_paths.PROJECT_FILES:
        if not (ov.project_dir() / name).is_file():
            return ("The OmniVoice engine's package lock is missing from this copy of the app; reinstall the app. "
                    "Nothing was installed.")
    if (uv_runner.uv_problem(root) or not uv_runner.managed_python(root).is_file()
            or uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD):
        return ("The app's own Python or its package tool (uv) is missing or is not the pinned one, so the OmniVoice "
                "voice engine cannot be installed. Start the app with Setup_and_Run to repair it, then try again. "
                "Nothing was installed.")
    return ""


def build_problem() -> str:
    """Why the engine cannot be built in this copy of the app right now, or ``""``: the copy is too deep for it
    (``omnivoice_runtime.install_depth_problem``), or uv or its project is not ready (:func:`uv_problem`). Asked before
    anything is downloaded for a build, and again by :func:`build_engine` itself."""
    return ov.install_depth_problem() or uv_problem()


def _tail(lines: list[str], count: int = 4) -> str:
    return " ".join(line.strip() for line in lines[-count:] if line.strip())


def _record_problem(folder: Path) -> str:
    """The first installed file that does not match its distribution's RECORD (presence, size, SHA-256), or ``""``."""
    from act.runtime.env import engine_env

    damaged = engine_env.record_damage(ov.repo_root(), ov.ENGINE_KEY)
    return "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:3])


def _verify_installed(folder: Path, progress: Progress) -> None:
    """The listing is exactly the pinned set and every installed file matches its RECORD; otherwise the environment is
    recorded as rejected (so the next plan rebuilds it instead of syncing it again) and the reason raised."""
    progress({"unit": "omnivoice-engine", "step": "verify", "done": 0, "total": 0,
              "message": "Checking every installed OmniVoice file against its record..."})
    problem = ov.listing_problem(folder)
    if problem:
        problem = f"it does not hold exactly its pinned packages ({problem})"
    else:
        damaged = _record_problem(folder)
        problem = f"its installed files do not match their records ({damaged})" if damaged else ""
    if problem:
        record_rejected(problem)
        raise OmniVoiceSetupError(f"The new OmniVoice environment is not the locked one: {problem}. Install & Continue "
                                  "offers to rebuild it.")


def build_engine(*, runner, progress: Progress, cancel_check: CancelCheck) -> None:
    """Make ``env/.venv-engines/omnivoice`` with uv from the engine's locked project and check every installed file.

    Created at its final path on this copy's managed CPython (``uv venv``), then ``uv sync --locked --no-dev
    --no-cache`` installs exactly the locked artifacts, downloading them. A folder this copy did not make is refused
    with nothing changed. This copy's own unfinished install, recorded after uv made the environment (``created``), is
    synced again in place; any other environment of this copy's there is removed first. Under :class:`InstallLock` from
    start to end.

    The receipt says ``creating`` from before the folder exists, ``created`` once uv made it at its place, and stays
    ``created`` -- a complete but unproved environment -- when this returns: only :func:`record_proved` makes it ready.
    An interruption therefore always leaves something the next plan can name. A listing or RECORD mismatch after the sync
    records the environment as rejected (:func:`_verify_installed`).
    """
    from act.runtime.env import engine_env, uv as uv_runner

    root, key, folder = ov.repo_root(), ov.ENGINE_KEY, ov.engine_venv_dir()
    if venv_layout.unsafe_component(root, folder) is not None:
        raise OmniVoiceSetupError(ov.LINKED_MESSAGE)
    refusal = engine_env.ownership_problem(root, key)
    if refusal:
        raise OmniVoiceSetupError(refusal)
    problem = build_problem()
    if problem:
        raise OmniVoiceSetupError(problem)
    try:
        engine_env.check(root, key)
    except uv_runner.TargetRefused as exc:
        raise OmniVoiceSetupError(f"The OmniVoice voice engine cannot be installed here ({exc}). Nothing was "
                                  "installed.") from None
    uv_runner.clear_stale_scratch(root)  # an earlier install that was killed left its partial downloads: none are kept
    tail: list[str] = []

    def on_line(line: str) -> None:
        tail.append(line)
        del tail[:-40]
        shown = line.strip()
        if shown.startswith(UV_STEPS):
            progress({"unit": "omnivoice-engine", "step": "install", "done": 0, "total": 0, "message": shown[:160]})

    resync = False
    if os.path.lexists(folder):
        if ov.read_receipt().get("stage") == ov.STAGE_CREATED and not ov.engine_identity_problem(folder):
            resync = True  # uv made it here and the sync did not finish: synced again, only what is missing downloaded
        else:
            progress({"unit": "omnivoice-engine", "step": "install", "done": 0, "total": 0,
                      "message": "Removing the app's OmniVoice environment that could not be finished or proved..."})
            remove_own_engine()
    _check_cancel(cancel_check)
    cwd = ov.repo_root()
    with uv_runner.Operation(root) as operation:
        env = engine_env.environment(root, operation, key)
        if not resync:
            ov.write_receipt(ov.STAGE_CREATING)
            progress({"unit": "omnivoice-engine", "step": "install", "done": 0, "total": 0,
                      "message": "Creating OmniVoice's own Python environment..."})
            try:
                engine_env.new_environment(root, key)
            except (OSError, uv_runner.TargetRefused) as exc:
                raise OmniVoiceSetupError(f"OmniVoice's Python environment could not be created ({exc}).") from None
            code = runner(engine_env.venv_command(root, key), env=env, cwd=cwd, on_line=on_line,
                          cancel_check=cancel_check)
            if code != 0 or not venv_layout.interpreter(folder).is_file():
                raise OmniVoiceSetupError("OmniVoice's Python environment could not be created. " + _tail(tail))
            problem = ov.engine_identity_problem(folder)
            if problem:
                raise OmniVoiceSetupError(f"OmniVoice's Python environment could not be verified ({problem}), so it is "
                                          "not used.")
            ov.write_receipt(ov.STAGE_CREATED)
        _check_cancel(cancel_check)
        engine_env.invalidate_receipt(root, key)
        try:  # the figure is only shown: uv installs from the lock itself, read or not by the app's reader
            about = f"about {runtime_support.format_bytes(ov.wheels_total_bytes())}, "
        except ov.OmniVoiceUnavailable:
            about = ""
        progress({"unit": "omnivoice-engine", "step": "install", "done": 0, "total": 0,
                  "message": f"Downloading and installing the OmniVoice packages ({about}each checked against the app's "
                             "lock)..."})
        code = runner(engine_env.sync_command(root, key), env=env, cwd=cwd, on_line=on_line, cancel_check=cancel_check)
        if code != 0:
            raise OmniVoiceSetupError("Installing the OmniVoice packages failed. No package files are kept, so trying "
                                      "again downloads them again. " + _tail(tail))
    _verify_installed(folder, progress)


def adopt_engine(*, progress: Progress) -> None:
    """This copy's own environment, holding exactly the pinned set, that no current receipt vouches for: every installed
    file is checked against its RECORD (nothing is downloaded, built or changed); the proof and :func:`record_proved`
    follow."""
    _verify_installed(ov.engine_venv_dir(), progress)


# --------------------------------------------------------------------------- #
# The proof: the engine imports, is isolated, holds the pinned versions, sees the GPU and loads the model, offline
# --------------------------------------------------------------------------- #
def foreign_environments() -> list[str]:
    """Every other environment of this copy the engine must stay apart from: the app's ``env/.venv`` (whose packages are
    never its own) and every other registered engine's environment. (v0.9.0 P02-A retired the earlier places this list
    also named -- Qwen3-TTS's three and OmniVoice's sibling; the worker refuses any ``site-packages`` outside its own
    environment whatever its name.)"""
    from act.runtime import engines as registry

    root = ov.repo_root()
    return [str(ov.parent_venv_dir())] + [str(root.joinpath(*d.environment.split("/"))) for d in registry.DEFINITIONS
                                          if d.environment and d.key != ov.ENGINE_KEY]


def proof_job(folder: Optional[Path] = None) -> dict:
    """The installer's proof job for the engine at *folder* (default: the one in use): on Windows CUDA float16, as
    released; on a Mac the device the person runs OmniVoice on (``omnivoice_runtime.device_policy``: the GPU by default,
    the CPU by choice), in float32."""
    manifest = ov.load_manifest()
    policy = ov.device_policy()
    return {"schema": 1, "kind": "probe", "model_dir": str(ov.model_dir()),
            "omnivoice_version": manifest["engine"]["omnivoice"], "dtype": policy.dtype, "device": policy.device,
            "engine_lock": str(ov.engine_lock_path()), "packages": ov.pinned_packages(),
            "environment": str(ov.venv_dir() if folder is None else folder), "foreign": foreign_environments()}


def _prove_once(*, runner, cancel_check: CancelCheck, timeout_s: float, folder: Path) -> dict:
    deadline = time.monotonic() + timeout_s
    expired = {"value": False}

    def stop() -> bool:
        if cancel_check():
            return True
        if time.monotonic() > deadline:
            expired["value"] = True
            return True
        return False

    jobs = ov.ensure_runtime_dir(ov.runtime_dir() / "probe")
    job_path = jobs / f"probe-{os.getpid()}-{uuid.uuid4().hex[:8]}.json"
    job_path.write_text(json.dumps(proof_job(folder)), encoding="utf-8")
    events: list[dict] = []
    other: list[str] = []

    def on_line(line: str) -> None:
        if line.startswith("@@EVENT "):
            try:
                events.append(json.loads(line[len("@@EVENT "):]))
            except ValueError:
                pass
        else:
            other.append(line)
            del other[:-40]

    guard = ov.MachineGuard()
    try:
        if not guard.acquire():
            raise ProofFailed(guard.refusal_message, stage="guard")
        try:
            code = runner([str(venv_layout.interpreter(folder)), "-I", str(ov.worker_script()), str(job_path)],
                          env=ov.worker_environment(own=folder), cwd=jobs, on_line=on_line, cancel_check=stop)
        except setup_support.SetupCancelled:
            if expired["value"]:
                raise ProofFailed(f"The OmniVoice check did not finish within {int(timeout_s)} s.", stage="timeout")
            raise
    finally:
        guard.release()
        job_path.unlink(missing_ok=True)
    failed = next((e for e in events if e.get("event") == "failed"), None)
    report = next((e for e in events if e.get("event") == "probe"), None)
    if failed is not None or report is None or code != 0:
        detail = (failed or {}).get("message") or _tail(other) or f"exit {code}"
        raise ProofFailed(f"The OmniVoice voice engine did not pass its check: {detail}",
                          stage=str((failed or {}).get("stage") or "worker"))
    return {k: v for k, v in report.items() if k != "event"}


def prove(*, runner, progress: Progress, cancel_check: CancelCheck, folder: Optional[Path] = None,
          timeout_s: float = PROOF_TIMEOUT_S) -> dict:
    """Run the worker's ``probe`` job in the engine at *folder* (default: the one in use; an install proves the new one
    before it is in use), offline, under the model guard, retrying only Smart App Control's first-load refusal. Returns
    its report, or raises :class:`ProofFailed` (``stage`` says whether it speaks against the environment) or
    ``setup_support.SetupCancelled``."""
    folder = ov.venv_dir() if folder is None else Path(folder)
    where = {ov.DEVICE_MPS: "this Mac's GPU", ov.DEVICE_CPU: "this Mac's processor"}.get(
        ov.device_policy().device, "this computer's GPU")
    progress({"unit": "omnivoice-engine", "step": "verify", "done": 0, "total": 0,
              "message": f"Checking that OmniVoice starts on {where} and loads its model (offline)..."})
    for attempt in range(APPLICATION_CONTROL_ATTEMPTS):
        try:
            return _prove_once(runner=runner, cancel_check=cancel_check, timeout_s=timeout_s, folder=folder)
        except ProofFailed as exc:
            if APPLICATION_CONTROL_MARK not in str(exc) or attempt + 1 == APPLICATION_CONTROL_ATTEMPTS:
                raise
            _check_cancel(cancel_check)
            progress({"unit": "omnivoice-engine", "step": "verify", "done": 0, "total": 0,
                      "message": "Windows is checking the new engine files (Smart App Control); trying again..."})
    raise AssertionError("unreachable")  # pragma: no cover


def speaks_against_environment(exc: ProofFailed) -> bool:
    """Whether a failed proof shows the environment itself is wrong (its packages, isolation or imports), rather than
    the GPU, its memory, a busy guard, a timeout -- or Windows' application control, which a rebuild cannot change."""
    return exc.stage in DAMAGING_STAGES and APPLICATION_CONTROL_MARK not in str(exc)


def _probe_summary(probe: dict) -> dict:
    summary = {key: probe.get(key) for key in ("versions", "device_name", "total_mib", "load_s", "vram_allocated_mib",
                                                "vram_reserved_mib", "network_attempts", "isolation")}
    if probe.get("device") is not None:  # a Mac: which device and dtype were proved, and the memory the proof used
        summary.update({key: probe.get(key) for key in ("device", "dtype", "footprint_mib", "peak_footprint_mib",
                                                        "mps_allocated_mib", "mps_driver_mib") if key in probe})
    return summary


def record_proved(probe: dict) -> dict:
    """Make ``env/.venv-engines/omnivoice`` ready: only after its RECORD check (:func:`build_engine`, :func:`adopt_engine`)
    and a successful :func:`prove`. Writes the receipt inside the environment (``act.runtime.env.engine_env``: lock,
    interpreter, profile, installed distributions, this proof) and then, last, the install receipt -- from that moment
    it is the engine in use (``omnivoice_runtime.venv_dir``)."""
    from act.runtime.env import engine_env

    if ov.engine_identity_problem():
        raise OmniVoiceSetupError("The OmniVoice environment is not this app's own uv-built engine, so it was not "
                                  "recorded as ready.")
    summary = _probe_summary(probe)
    engine_env.write_receipt(ov.repo_root(), ov.ENGINE_KEY,
                             health={"record": "ok", "probe": summary, "proved_at": time.time()})
    return ov.write_receipt(ov.STAGE_INSTALLED, probe=summary, probe_ok=True,
                            model_manifest_sha256=ov.model_manifest_sha256())


def record_rejected(reason: str) -> dict:
    """Record that this copy's ``env/.venv-engines/omnivoice`` was checked and does not work, so the next plan offers a
    repair."""
    return ov.write_receipt(ov.STAGE_REJECTED, reason=str(reason)[:300])
