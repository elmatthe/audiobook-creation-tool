"""kokoro_env.py — the Kokoro engine's own environment, ``ACT_ROOT/env/.venv-engines/kokoro`` (v0.8.2 Phase 5C).

Kokoro's packages (kokoro 0.9.4, torch 2.6.0, numpy 1.26.4, transformers 5.2.0, spaCy 3.8.16 and the rest: 99 on
Windows, 97 on an Apple Silicon Mac) moved out of the app's ``.venv`` into an environment of their own, built by uv from
``env/projects/kokoro/pyproject.toml`` + ``uv.lock`` (an exact parity translation of the qualified v0.8.1 pins,
approved A3). The voice worker (``act.features.tts.engines.local_worker``) runs in it on every platform; the app itself never imports
Kokoro.

This module is the one place that builds and judges that environment, for both of its callers: the launcher
(``act.runtime.bootstrap.optional_engines``: the offline self-heal of this copy's own environment after an update or damage) and the voice setup (``act.runtime.setup.acquire``: Install & Continue, and Check and repair). It
reuses ``act.runtime.env.engine_env`` for everything an engine environment shares (place, ``uv venv``/``uv sync`` through
``act.runtime.env.uv``, identity, the RECORD check, the receipt) and adds only what is Kokoro's own:

* **The shared package cache.** Unlike OmniVoice (``--no-cache``, approved A4/D-8), Kokoro syncs through the
  app's repair cache (``uv_runner.cache_dir``), so every package file the cache already holds is reused. The caller
  decides before anything runs whether uv may download what the cache lacks (``downloads``): the voice setup may, under
  its confirmed plan's consent; the launcher's self-heal never does (it syncs ``--offline``). (v0.9.0 P02-B retired
  the offline trial every build made first.)
* **spaCy's English model** is not in the lock. It stays the consented, size- and SHA-256-verified wheel kept in
  ``files/runtime-data/models/spacy`` (``act.runtime.assets.spacy_store``), installed into this environment after each sync with no
  index and no dependencies, so a copy the person already has is never downloaded again. Without a kept wheel nothing
  is installed here, and the voice setup's own spaCy unit downloads and verifies it (with its consent).
* **The proof** (the launcher's own Kokoro dependency proof: the synthesis chain imports and the English G2P builds,
  offline) runs in this environment's interpreter after every sync; the receipt is written only after the RECORD check
  and the proof, never because uv exited 0.

Standard library only (plus ``shared`` modules that are): the launcher reaches it before the app's environment is
proved. Locks, consent and process ownership stay the caller's; the caller's ``run`` starts every uv process.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from act.core import paths
from act.runtime.env import engine_env, env_paths, uv as uv_runner, integrity as venv_integrity
from act.runtime.assets import spacy_store

KEY = "kokoro"

#: :func:`assess` answers.
ABSENT = "absent"  # no environment: Kokoro is not installed (Edge and every other feature work without it)
READY = "ready"  # this copy's own uv environment, on its managed CPython, with a current receipt
NOT_READY = "not-ready"  # this copy's own, but unfinished, damaged or built for another lock or Python: repairable
REFUSED = "refused"  # v0.9.0 P02-C: not shown to be this copy's own, or reached through a link: never used or changed

#: What a person reads (the shared cache build's words, ``act.runtime.env.engine_env.build_from_cache``).
NAME = "Kokoro"
#: The distributions a targeted Kokoro repair always reinstalls (with whatever else fails its RECORD check).
REPAIR_DISTS = ("kokoro", "misaki", "soundfile", "scipy")
#: v0.8.2 Phase 5D: the build steps Kokoro shared with Chatterbox Turbo (until v0.9.0 P01-D) live in
#: ``act.runtime.env.engine_env`` (unchanged).
APPLICATION_CONTROL_MARKS = engine_env.APPLICATION_CONTROL_MARKS
PROOF_ATTEMPTS = engine_env.PROOF_ATTEMPTS
Runner = engine_env.Runner
Prover = engine_env.Prover
Result = engine_env.Result


@dataclass(frozen=True)
class State:
    state: str
    reason: str = ""


def runtime_dir(root) -> Path:
    """``files/runtime-data/kokoro``: the runtime-use lock and the record of the environment this copy made."""
    return paths.runtime_data_dir(root) / KEY


def engine_lock_path(root) -> Path:
    """Held by every running Kokoro worker (``act.features.tts.engines.local_worker``) and by every change of the environment
    (:func:`build`, the spaCy model's install), never waited for: a change is refused while a worker runs, and a worker
    is refused while a change runs (v0.8.2 Phase 5D), so neither ever works under the other."""
    return runtime_dir(root) / "engine.lock"


IN_USE_MESSAGE = ("A Kokoro conversion is using the Kokoro voice engine right now, so it was not changed. Let it finish "
                  "(or cancel it), then try again. Nothing was changed.")
#: v0.8.2 Phase 5D: what a Kokoro worker that cannot have the runtime-use lock says instead of running.
WORKER_REFUSED_MESSAGE = ("The Kokoro voice engine is in use by another window of this app, or is being installed or "
                          "repaired right now, so this conversion did not start. Let that finish (or close the other "
                          "window), then try again. Nothing was changed.")
LOCK_UNAVAILABLE_MESSAGE = ("whether the Kokoro voice engine is in use could not be checked ({detail}); nothing was "
                            "changed")


def hold_runtime_lock(root, *, busy: str = IN_USE_MESSAGE, wait_s: float = 0.0):
    """The Kokoro runtime-use lock, held (``engine_lease.FileLock``), or ``engine_lease.Refused`` saying why: a change
    of the environment takes it before it touches anything, a worker before it loads anything."""
    from act.runtime.env import leases as engine_lease

    return engine_lease.take_runtime_lock(engine_lock_path(root), engine=KEY, busy=busy,
                                          unavailable=LOCK_UNAVAILABLE_MESSAGE, wait_s=wait_s)


def env_dir(root) -> Path:
    return engine_env.env_dir(root, KEY)


def python(root) -> Path:
    return engine_env.env_python(root, KEY)


def project_dir(root) -> Path:
    return engine_env.project_dir(root, KEY)


def assess(root) -> State:
    """Cheap (no process started): is ``env/.venv-engines/kokoro`` this copy's own environment, vouched for by a current
    receipt? A folder this copy did not make, or a link anywhere on the way, is :data:`REFUSED`."""
    refusal = engine_env.ownership_problem(root, KEY)
    if refusal:
        return State(REFUSED, refusal)
    if not os.path.lexists(env_dir(root)):
        return State(ABSENT, "the Kokoro voices are not installed")
    problem = engine_env.identity_problem(root, KEY) or engine_env.receipt_problem(root, KEY)
    return State(NOT_READY, problem) if problem else State(READY)


def installed(root) -> dict:
    """``{canonical name: version}`` of what the Kokoro environment holds (metadata only; nothing is imported)."""
    found = {}
    for entry in venv_integrity.installed_distributions(env_dir(root)):
        name, _sep, version = entry.partition("==")
        found[name] = version
    return found


def package_version(root, distribution: str) -> Optional[str]:
    """The installed version of *distribution* in the Kokoro environment, or ``None`` (metadata only)."""
    return installed(root).get(venv_integrity._canonical(distribution))


# (v0.9.0 P02-A retired ``base_carries_kokoro``: a Kokoro an earlier version installed in the app's own ``.venv`` is no
# longer recognised or moved; the engine is only ever installed in ``env/.venv-engines/kokoro``.)


def uv_problem(root) -> str:
    """Why uv cannot build the environment in this copy now, or ``""``."""
    for name in env_paths.PROJECT_FILES:
        if not (project_dir(root) / name).is_file():
            return "the Kokoro engine's package lock is missing from this copy of the app; reinstall the app"
    if (uv_runner.uv_problem(root) or not uv_runner.managed_python(root).is_file()
            or uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD):
        return ("the app's own Python or its package tool (uv) is missing or is not the pinned one; start the app with "
                "Setup_and_Run to repair it")
    return ""


def install_kept_spacy_model(root, run: Runner, log: Callable[[str], None]) -> Optional[bool]:
    """Install spaCy's English model from the verified wheel kept on this computer, offline: ``True`` installed (or
    already there), ``False`` it could not be, ``None`` no kept wheel (the voice setup offers it). A model of another
    version is never replaced automatically, nor is spaCy changed to fit (as before Phase 5C)."""
    current = package_version(root, spacy_store.SPACY_ENGLISH)
    if current == spacy_store.SPACY_ENGLISH_VERSION:
        return True
    if current is not None:
        return False
    wheel = spacy_store.kept_wheel(root)
    if wheel is None:
        return None
    spacy = package_version(root, "spacy") or ""
    try:
        version = tuple(int(part) for part in spacy.split(".")[:3])
    except ValueError:
        return False
    low, high = spacy_store.SPACY_COMPATIBLE
    if not low <= version < high:
        return False
    requirement = spacy_store.store_dir(root) / "kokoro-requirement.txt"
    log("Installing Kokoro's English pronunciation model from the copy kept on this computer (nothing is "
        "downloaded)...")
    try:
        requirement.write_text(spacy_store.requirement_line(wheel), encoding="utf-8")
        code, _lines = run(uv_runner.pip_install_command(root, python(root), requirement, project=project_dir(root)),
                           True)
    except (OSError, uv_runner.TargetRefused):
        code = -1
    finally:
        try:
            requirement.unlink()
        except OSError:
            pass
    return code == 0 and package_version(root, spacy_store.SPACY_ENGLISH) == spacy_store.SPACY_ENGLISH_VERSION


def _sync(root, run: Runner, log, *, downloads: bool, reinstall=(), refresh=()) -> Result:
    """``uv sync --locked`` of the Kokoro environment through the shared cache; uv downloads what the cache lacks only
    when *downloads* (the caller's consent) says it may (``engine_env.sync_from_cache``)."""
    return engine_env.sync_from_cache(root, KEY, NAME, run, log, downloads=downloads, reinstall=reinstall,
                                      refresh=refresh)


def build(root, run: Runner, *, prove: Prover, downloads: bool,
          log: Callable[[str], None] = print, reinstall: Iterable[str] = (),
          check_cancel: Callable[[], None] = lambda: None) -> Result:
    """Make ``env/.venv-engines/kokoro`` the locked Kokoro environment and prove it; the receipt is written last.

    A folder this copy did not make is refused with nothing changed; its own environment that no longer fits is removed
    and made again from the cache; one that fits is synced in place: only what is missing or named in *reinstall* is
    (re)installed. The caller holds the install lock and owns the processes *run*
    starts; *check_cancel* raises the caller's own cancellation between steps. *downloads*: whether the caller's consent
    lets uv fetch what the shared package cache lacks (False: only the files kept on this computer are used)."""
    root = Path(root)
    try:
        engine_env.check(root, KEY)
    except uv_runner.TargetRefused as exc:
        return Result(False, f"the Kokoro voice engine cannot be installed here ({exc}); nothing was installed")
    problem = uv_problem(root)
    if problem:
        return Result(False, problem + ". Nothing was installed.")
    from act.runtime.env import leases as engine_lease

    try:
        lock = hold_runtime_lock(root)
    except engine_lease.Refused as exc:
        return Result(False, str(exc))
    try:
        return _build(root, run, prove=prove, downloads=downloads, log=log, reinstall=tuple(reinstall),
                      check_cancel=check_cancel)
    finally:
        lock.release()


def _build(root: Path, run: Runner, *, prove: Prover, downloads: bool, log, reinstall: tuple, check_cancel) -> Result:
    """The shared cache build (``engine_env.build_from_cache``, under :func:`build`'s lock) with Kokoro's own extra:
    spaCy's English model from the kept, verified wheel, installed after the files are proved, before the proof."""
    return engine_env.build_from_cache(root, KEY, NAME, run, prove=prove, downloads=downloads, log=log,
                                       reinstall=reinstall, check_cancel=check_cancel,
                                       after_sync=lambda: install_kept_spacy_model(root, run, log))


def install_temp_bytes() -> int:
    """About how much free space a Kokoro install needs beyond its own environment while it runs (uv's scratch)."""
    return 1_500_000_000


#: About how large the installed Kokoro environment is, bytecode compiled. Windows: measured on HOME-PC (v0.8.2 Phase
#: 5C: 1,945,543,243 bytes, 38,257 files, copy mode). macOS: measured on HOME-MacOS (v0.8.2 combined 5C/5D macOS
#: acceptance: 931,446,674 bytes, 38,275 files, the 97 locked packages plus spaCy's English model, clone mode; APFS
#: clones of the package cache share their blocks, so the new disk space used is smaller).
ENVIRONMENT_BYTES_WINDOWS = 1_950_000_000
ENVIRONMENT_BYTES_MACOS = 935_000_000


def environment_bytes(platform: Optional[str] = None) -> int:
    import sys

    return ENVIRONMENT_BYTES_MACOS if (platform or sys.platform) == "darwin" else ENVIRONMENT_BYTES_WINDOWS


def download_bytes(root, platform: Optional[str] = None) -> int:
    """The most a Kokoro install downloads into a copy whose package cache holds the base environment's packages: the
    locked Kokoro artifacts for this platform the base lock does not name (by hash; ``engine_env.cache_download_bytes``).
    Since v0.8.2 Phase 5D the base no longer carries torch and the rest of the stack Kokoro shared with Chatterbox, so
    on a fresh copy that is most of the lock; an updated copy's cache still holds them (the figure is an upper bound)."""
    import sys

    return engine_env.cache_download_bytes(root, KEY, platform or sys.platform)
