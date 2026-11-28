"""kokoro_env.py — the Kokoro engine's own environment, ``ACT_ROOT/.venv-engines/kokoro`` (v0.8.2 Phase 5C).

Kokoro's packages (kokoro 0.9.4, torch 2.6.0, numpy 1.26.4, transformers 5.2.0, spaCy 3.8.16 and the rest: 99 on
Windows, 97 on an Apple Silicon Mac) moved out of the app's ``.venv`` into an environment of their own, built by uv from
``scripts/tts/engines/kokoro/pyproject.toml`` + ``uv.lock`` (an exact parity translation of the qualified v0.8.1 pins,
approved A3). The voice worker (``tts.local_engine_worker``) runs in it on every platform; the app itself never imports
Kokoro.

This module is the one place that builds and judges that environment, for both of its callers: the launcher
(``shared.bootstrap``: the move out of an earlier version's ``.venv``, and the offline self-heal after a move of the app
folder or an update) and the voice setup (``tts.optional_setup_acquire``: Install & Continue, and Check and repair). It
reuses ``shared.engine_env`` for everything an engine environment shares (place, ``uv venv``/``uv sync`` through
``shared.uv_runner``, identity, the RECORD check, the receipt) and adds only what is Kokoro's own:

* **The shared package cache.** Unlike Qwen3 and OmniVoice (``--no-cache``, approved A4/D-8), Kokoro syncs through the
  app's repair cache (``uv_runner.cache_dir``): Kokoro's packages are the ones the base environment qualified, so they
  are usually already there, and a rebuild or a repair is then fully offline. Every build tries offline first; a
  download happens only when the cache lacks a file and the caller says it may (its consent).
* **spaCy's English model** is not in the lock. It stays the consented, size- and SHA-256-verified wheel kept in
  ``files/runtime-data/models/spacy`` (``shared.spacy_store``), installed into this environment after each sync with no
  index and no dependencies, so a copy the person already has is never downloaded again. Without a kept wheel nothing
  is installed and the voice setup offers it.
* **The proof** (the launcher's own Kokoro dependency proof: the synthesis chain imports and the English G2P builds,
  offline) runs in this environment's interpreter after every sync; the receipt is written only after the RECORD check
  and the proof, never because uv exited 0.

Standard library only (plus ``shared`` modules that are): the launcher reaches it before the app's environment is
proved. Locks, consent and process ownership stay the caller's; the caller's ``run`` starts every uv process.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from shared import engine_env, spacy_store, uv_runner, venv_integrity, venv_layout

KEY = "kokoro"

#: :func:`assess` answers.
ABSENT = "absent"  # no environment: Kokoro is not installed (Edge and every other feature work without it)
READY = "ready"  # this copy's own uv environment, on its managed CPython, with a current receipt
NOT_READY = "not-ready"  # there, but not vouched for: unfinished, built for another lock or Python, moved, damaged

#: The distributions a targeted Kokoro repair always reinstalls (with whatever else fails its RECORD check).
REPAIR_DISTS = ("kokoro", "misaki", "soundfile", "scipy")
#: A first load of a new unsigned native file can be refused by Windows Smart App Control while it is evaluated;
#: the proof is repeated a bounded number of times while that is the only failure (nothing is bypassed).
APPLICATION_CONTROL_MARKS = ("Application Control policy", "4551")
PROOF_ATTEMPTS = 3

#: ``run(command, offline) -> (exit code, output lines)``: the caller's contained uv runner.
Runner = Callable[[list, bool], tuple]
#: ``prove(python) -> (True/False/None, detail, facts)``: the launcher's Kokoro dependency proof.
Prover = Callable[[Path], tuple]


@dataclass(frozen=True)
class State:
    state: str
    reason: str = ""


@dataclass
class Result:
    ok: bool
    message: str = ""
    #: the cache lacked a file and the caller did not allow a download (nothing was downloaded)
    needs_download: bool = False
    #: whether spaCy's English model is installed in the environment afterwards
    english_model: Optional[bool] = None
    facts: dict = field(default_factory=dict)
    #: the packages were synced and their files proved; only the engine proof is left (``proved`` says how it went:
    #: ``None`` is a proof that could not finish -- unverified, never "broken")
    installed: bool = False
    proved: Optional[bool] = None


def runtime_dir(root) -> Path:
    """``files/runtime-data/kokoro``: the runtime-use lock and anything a retirement sets aside."""
    return Path(root) / "files" / "runtime-data" / KEY


def engine_lock_path(root) -> Path:
    """Held by every running Kokoro worker (``tts.local_engine_worker``) and by :func:`build`, never waited for: a build
    is refused while a worker runs, so an environment in use is never changed under it."""
    return runtime_dir(root) / "engine.lock"


IN_USE_MESSAGE = ("A Kokoro conversion is using the Kokoro voice engine right now, so it was not changed. Let it finish "
                  "(or cancel it), then try again. Nothing was changed.")


def env_dir(root) -> Path:
    return engine_env.env_dir(root, KEY)


def python(root) -> Path:
    return engine_env.env_python(root, KEY)


def project_dir(root) -> Path:
    return engine_env.project_dir(root, KEY)


def assess(root) -> State:
    """Cheap (no process started): is ``.venv-engines/kokoro`` this copy's own environment, vouched for by a current
    receipt? A link anywhere on the way is never used."""
    folder = env_dir(root)
    linked = venv_layout.unsafe_component(root, folder)
    if linked is not None:
        return State(NOT_READY, f"it is reached through a link or lies outside the app folder ({linked.name})")
    if not os.path.lexists(folder):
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


def base_carries_kokoro(root) -> bool:
    """True while the app's own ``.venv`` still holds the Kokoro engine an earlier version installed there."""
    return any(entry.startswith("kokoro==")
               for entry in venv_integrity.installed_distributions(Path(root) / uv_runner.BASE_ENV_NAME))


def uv_problem(root) -> str:
    """Why uv cannot build the environment in this copy now, or ``""``."""
    for name in ("pyproject.toml", "uv.lock"):
        if not (project_dir(root) / name).is_file():
            return "the Kokoro engine's package lock is missing from this copy of the app; reinstall the app"
    if (uv_runner.uv_problem(root) or not uv_runner.managed_python(root).is_file()
            or uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD):
        return ("the app's own Python or its package tool (uv) is missing or is not the pinned one; start the app with "
                "Setup_and_Run to repair it")
    return ""


def _tail(lines: Iterable[str], count: int = 3) -> str:
    shown = [line.strip() for line in lines if line and line.strip()]
    return " ".join(shown[-count:])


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


def _sync(root, run: Runner, ask_download: Callable[[str], bool], log, *, reinstall=(), refresh=()) -> Result:
    """``uv sync --locked`` of the Kokoro environment from the shared cache: offline first; online only when the cache
    lacks a file (or *refresh* names damaged cached files) and *ask_download* allows it."""
    if not refresh:
        code, lines = run(engine_env.sync_command(root, KEY, offline=True, no_cache=False, reinstall=reinstall), True)
        if code == 0:
            return Result(True)
        if not engine_env.offline_miss(lines):
            return Result(False, f"uv could not install the Kokoro packages (exit {code}). {_tail(lines)}".strip())
        why = ("Some of the Kokoro voice engine's packages are not kept on this computer yet, so they cannot be "
               "installed offline.")
    else:
        why = "Some kept Kokoro package files are damaged and must be downloaded again."
    if not ask_download(why):
        return Result(False, why + " Nothing was downloaded.", needs_download=True)
    if refresh:
        code, lines = run(uv_runner.cache_clean_command(root, refresh), True)
        if code != 0:
            return Result(False, f"the damaged kept files could not be removed (exit {code}); nothing was downloaded")
    log("Downloading the Kokoro packages the app's package cache does not hold yet (each checked against the lock)...")
    code, lines = run(engine_env.sync_command(root, KEY, offline=False, no_cache=False,
                                              reinstall=tuple(reinstall) + tuple(refresh)), False)
    if code != 0:
        return Result(False, f"uv could not install the Kokoro packages (exit {code}). {_tail(lines)}".strip())
    return Result(True)


def build(root, run: Runner, *, prove: Prover, ask_download: Callable[[str], bool],
          log: Callable[[str], None] = print, reinstall: Iterable[str] = (),
          check_cancel: Callable[[], None] = lambda: None) -> Result:
    """Make ``.venv-engines/kokoro`` the locked Kokoro environment and prove it; the receipt is written last.

    An environment this copy's uv built that no longer fits (moved app folder, another Python) is removed and made
    again from the cache (uv would delete it whole itself); anything else found there is moved aside whole to
    ``files/runtime-data/kokoro/set-aside/`` (never deleted). An existing environment is synced in place: only what is
    missing or named in *reinstall* is (re)installed. The caller holds the install lock and owns the processes *run*
    starts; *check_cancel* raises the caller's own cancellation between steps."""
    root = Path(root)
    try:
        engine_env.check(root, KEY)
    except uv_runner.TargetRefused as exc:
        return Result(False, f"the Kokoro voice engine cannot be installed here ({exc}); nothing was installed")
    problem = uv_problem(root)
    if problem:
        return Result(False, problem + ". Nothing was installed.")
    from shared import engine_lease

    lock = engine_lease.FileLock(engine_lock_path(root))
    try:
        lock.path.parent.mkdir(parents=True, exist_ok=True)
        if not lock.acquire():
            return Result(False, IN_USE_MESSAGE)
    except OSError as exc:
        return Result(False, f"whether the Kokoro voice engine is in use could not be checked ({exc}); nothing was "
                             "changed")
    try:
        return _build(root, run, prove=prove, ask_download=ask_download, log=log, reinstall=tuple(reinstall),
                      check_cancel=check_cancel)
    finally:
        lock.release()


def _build(root: Path, run: Runner, *, prove: Prover, ask_download, log, reinstall: tuple, check_cancel) -> Result:
    folder = env_dir(root)
    engine_env.invalidate_receipt(root, KEY)  # an interrupted build never leaves a receipt behind
    uv_runner.clear_stale_scratch(root)
    if os.path.lexists(folder) and engine_env.identity_problem(root, KEY):
        if uv_runner.built_by_uv(folder) and not venv_layout.is_link(folder):
            log(f"Making the Kokoro environment again ({engine_env.identity_problem(root, KEY)})...")
            shutil.rmtree(folder)
        else:
            moved = engine_env.retire(root, KEY, folder, label="foreign-kokoro",
                                      note="This folder stood where the app keeps the Kokoro voice engine "
                                           "(.venv-engines/kokoro) but was not made by the app. It was moved here "
                                           "whole and never deleted; delete it when you no longer need it.\n")
            log(f"Something the app did not make stood at .venv-engines/kokoro; it was moved to {moved.parent}.")
    check_cancel()
    if not os.path.lexists(folder):
        log("Creating Kokoro's own Python environment...")
        code, lines = run(engine_env.venv_command(root, KEY), True)
        if code != 0 or not python(root).is_file():
            return Result(False, f"Kokoro's Python environment could not be created. {_tail(lines)}".strip())
        problem = engine_env.identity_problem(root, KEY)
        if problem:
            return Result(False, f"Kokoro's Python environment could not be verified ({problem})")
    check_cancel()
    log("Installing the Kokoro voice engine's packages (from the app's package cache when it holds them)...")
    result = _sync(root, run, ask_download, log, reinstall=tuple(reinstall))
    if not result.ok:
        return result
    check_cancel()
    for attempt in ("cache", "refresh", None):
        damaged = engine_env.record_damage(root, KEY)
        if not damaged:
            break
        shown = "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:3])
        if attempt is None:
            return Result(False, f"installed Kokoro files do not match their records ({shown})")
        log(f"Installed Kokoro files do not match their records ({shown}); reinstalling them...")
        names = tuple(sorted(damaged))
        result = (_sync(root, run, ask_download, log, reinstall=names) if attempt == "cache"
                  else _sync(root, run, ask_download, log, refresh=names))
        if not result.ok:
            return result
    check_cancel()
    english = install_kept_spacy_model(root, run, log)
    check_cancel()
    log("Proving the Kokoro voice engine in its own environment (offline; nothing is downloaded)...")
    proved, detail, facts = None, "", {}
    for _attempt in range(PROOF_ATTEMPTS):
        proved, detail, facts = prove(python(root))
        if proved is not False or not any(mark in str(detail) for mark in APPLICATION_CONTROL_MARKS):
            break
    if proved is not True:
        return Result(False, f"the Kokoro packages were installed but did not prove to work ({detail})",
                      english_model=english, facts=dict(facts or {}), installed=True, proved=proved)
    engine_env.write_receipt(root, KEY, health={"proof": "ok", **dict(facts or {})})
    return Result(True, "ok", english_model=english, facts=dict(facts or {}), installed=True, proved=True)


def install_temp_bytes() -> int:
    """About how much free space a Kokoro install needs beyond its own environment while it runs (uv's scratch)."""
    return 1_500_000_000


#: About how large the installed Kokoro environment is, bytecode compiled. Windows: measured on HOME-PC (v0.8.2 Phase
#: 5C: 1,945,543,243 bytes, 38,257 files, copy mode). macOS: estimated by the same ratio from the lock's Apple Silicon
#: wheels (175 MiB against Windows' 336 MiB) until it is measured natively.
ENVIRONMENT_BYTES_WINDOWS = 1_950_000_000
ENVIRONMENT_BYTES_MACOS = 1_000_000_000


def environment_bytes(platform: Optional[str] = None) -> int:
    import sys

    return ENVIRONMENT_BYTES_MACOS if (platform or sys.platform) == "darwin" else ENVIRONMENT_BYTES_WINDOWS


def download_bytes(root, platform: Optional[str] = None) -> int:
    """The most a Kokoro install downloads into a copy whose package cache holds the base environment's packages: the
    locked Kokoro artifacts for this platform the base lock does not name (by hash). The PyPI sizes are in the lock."""
    import sys
    import tomllib

    platform = platform or sys.platform
    def fits(url: str) -> bool:
        if platform == "win32":
            return "win_amd64" in url
        return "macosx" in url and ("arm64" in url or "universal2" in url)

    try:
        engine = tomllib.loads((project_dir(root) / "uv.lock").read_text(encoding="utf-8"))
        base = tomllib.loads((Path(root) / "uv.lock").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    known = {artifact.get("hash") for package in base.get("package", [])
             for artifact in [package.get("sdist", {}), *package.get("wheels", [])] if artifact.get("hash")}
    total = 0
    for package in engine.get("package", []):
        wheels = package.get("wheels", [])
        chosen = [w for w in wheels if fits(w.get("url", ""))] or [
            w for w in wheels if w.get("url", "").endswith("-none-any.whl")]
        artifact = chosen[0] if chosen else package.get("sdist")
        if artifact and artifact.get("hash") not in known:
            total += int(artifact.get("size") or 0)
    return total
