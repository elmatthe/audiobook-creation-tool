"""chatterbox_env.py — the Chatterbox Turbo engine's own environment, ``ACT_ROOT/.venv-engines/chatterbox`` (v0.8.2 Phase 5D).

Chatterbox Turbo's packages (chatterbox-tts 0.1.7, torch/torchaudio 2.6.0, numpy 1.26.4, transformers 5.2.0, gradio,
diffusers and the rest chatterbox-tts requires: 113 on Windows x64) moved out of the app's ``.venv`` into an
environment of their own, built by uv from ``scripts/tts/engines/chatterbox/pyproject.toml`` + ``uv.lock`` (an exact
parity translation of the qualified v0.8.1 Windows pins, approved A3). The local-engine worker
(``tts.local_engine_worker``) runs in it; the app itself never imports Chatterbox, torch or any of them. Chatterbox
Turbo is offered on Windows only (``shared.engine_policy``): nothing here builds it anywhere else.

This module is the one place that builds and judges that environment, for both of its callers: the launcher
(``shared.bootstrap``: the move out of an earlier version's ``.venv``, and the offline self-heal of a not-ready
environment) and the voice setup (``tts.optional_setup_acquire``: Install & Continue, Check and repair). The build
steps are the ones Kokoro uses (``shared.engine_env.build_from_cache``): uv, offline first from the app's shared package
cache, a download only with the caller's consent, the RECORD check, the proof in this environment's own interpreter
(the launcher's Chatterbox import proof, ``shared.bootstrap.prove_chatterbox_dependencies``), the receipt last. What is
Chatterbox's own is here: its runtime-use lock, its words and its figures.

Retirement (planned for v0.9.0) is deleting this module, ``scripts/tts/engines/chatterbox/`` and the registry entry.

Standard library only (plus ``shared`` modules that are): the launcher reaches it before the app's environment is
proved. Consent and process ownership stay the caller's; the caller's ``run`` starts every uv process.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from shared import engine_env, engine_policy, uv_runner, venv_integrity, venv_layout

KEY = "chatterbox"
#: What a person reads (the shared cache build's words, ``shared.engine_env.build_from_cache``).
NAME = "Chatterbox Turbo"

#: :func:`assess` answers.
ABSENT = "absent"  # no environment: Chatterbox is not installed (Edge and every other feature work without it)
READY = "ready"  # this copy's own uv environment, on its managed CPython, with a current receipt
NOT_READY = "not-ready"  # there, but not vouched for: unfinished, built for another lock or Python, moved, damaged

#: The distributions a targeted Chatterbox repair always reinstalls (with whatever else fails its RECORD check): the
#: engine and its watermarker, and the setuptools whose ``pkg_resources`` that watermarker needs (v0.6.1 Plan 4).
REPAIR_DISTS = ("chatterbox-tts", "resemble-perth", "setuptools")

Result = engine_env.Result
Runner = engine_env.Runner
Prover = engine_env.Prover


@dataclass(frozen=True)
class State:
    state: str
    reason: str = ""


def runtime_dir(root) -> Path:
    """``files/runtime-data/chatterbox``: the runtime-use lock, the derived reference clips and conditionals, and
    anything a retirement sets aside."""
    return Path(root) / "files" / "runtime-data" / KEY


def engine_lock_path(root) -> Path:
    """Held by every running Chatterbox worker (``tts.local_engine_worker``) and by every change of the environment
    (:func:`build`), never waited for: a change is refused while a worker runs, and a worker is refused while a change
    runs, so neither ever works under the other."""
    return runtime_dir(root) / "engine.lock"


IN_USE_MESSAGE = ("A Chatterbox Turbo conversion is using the Chatterbox voice engine right now, so it was not changed. "
                  "Let it finish (or cancel it), then try again. Nothing was changed.")
WORKER_REFUSED_MESSAGE = ("The Chatterbox voice engine is in use by another window of this app, or is being installed "
                          "or repaired right now, so this conversion did not start. Let that finish (or close the other "
                          "window), then try again. Nothing was changed.")
LOCK_UNAVAILABLE_MESSAGE = ("whether the Chatterbox voice engine is in use could not be checked ({detail}); nothing "
                            "was changed")


def hold_runtime_lock(root, *, busy: str = IN_USE_MESSAGE, wait_s: float = 0.0):
    """The Chatterbox runtime-use lock, held (``engine_lease.FileLock``), or ``engine_lease.Refused`` saying why: a
    change of the environment takes it before it touches anything, a worker before it loads anything."""
    from shared import engine_lease

    return engine_lease.take_runtime_lock(engine_lock_path(root), engine=KEY, busy=busy,
                                          unavailable=LOCK_UNAVAILABLE_MESSAGE, wait_s=wait_s)


def env_dir(root) -> Path:
    return engine_env.env_dir(root, KEY)


def python(root) -> Path:
    return engine_env.env_python(root, KEY)


def project_dir(root) -> Path:
    return engine_env.project_dir(root, KEY)


def assess(root) -> State:
    """Cheap (no process started): is ``.venv-engines/chatterbox`` this copy's own environment, vouched for by a current
    receipt? A link anywhere on the way is never used."""
    folder = env_dir(root)
    linked = venv_layout.unsafe_component(root, folder)
    if linked is not None:
        return State(NOT_READY, f"it is reached through a link or lies outside the app folder ({linked.name})")
    if not os.path.lexists(folder):
        return State(ABSENT, "the Chatterbox Turbo voice engine is not installed")
    problem = engine_env.identity_problem(root, KEY) or engine_env.receipt_problem(root, KEY)
    return State(NOT_READY, problem) if problem else State(READY)


def installed(root) -> dict:
    """``{canonical name: version}`` of what the Chatterbox environment holds (metadata only; nothing is imported)."""
    found = {}
    for entry in venv_integrity.installed_distributions(env_dir(root)):
        name, _sep, version = entry.partition("==")
        found[name] = version
    return found


def base_carries_chatterbox(root) -> bool:
    """True while the app's own ``.venv`` still holds the Chatterbox engine an earlier version installed there."""
    return any(entry.startswith("chatterbox-tts==")
               for entry in venv_integrity.installed_distributions(Path(root) / uv_runner.BASE_ENV_NAME))


def model_present(root) -> bool:
    """Whether every pinned Chatterbox Turbo model file is on this computer at its approved size -- the sign that this
    copy's person set Chatterbox up (cheap: sizes only, no hashing; ``tts.model_assets`` judges the bytes before any
    use). An earlier version installed Chatterbox's packages into every Windows ``.venv`` whether or not anyone chose
    it, so an update moves them into their own environment only where this is true."""
    from tts import model_assets

    files = model_assets.chatterbox_set()
    folder = (Path(root) / "files" / "runtime-data" / "models" / "huggingface" / "hub"
              / ("models--" + files.repo.replace("/", "--")) / "snapshots" / files.revision)
    try:
        return all(os.stat(folder.joinpath(*name.split("/"))).st_size == size
                   for name, (size, _sha) in files.files.items())
    except OSError:
        return False


#: The deepest native library (.dll/.pyd) of ``.venv-engines/chatterbox`` below the app's folder, its separator
#: included: 139 characters (numpy.libs' OpenBLAS), measured on HOME-PC in v0.8.2 Phase 5D -- plus a margin. Deeper than
#: the app's own (``shared.bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS``, 136), so, as OmniVoice's is, this limit is applied
#: only to this engine's install (:func:`install_depth_problem`): the app and every other voice are unaffected.
DEEPEST_NATIVE_LIBRARY_CHARS = 143
#: The deepest file of any kind there (174: a bytecode file of a diffusers pipeline) plus a margin: the limit for every
#: file while Windows long-path support is off.
DEEPEST_FILE_CHARS = 178
WINDOWS_MAX_PATH = 259


def install_depth_problem(root, *, long_paths: Optional[bool] = None) -> str:
    """Why the Chatterbox Turbo engine cannot be installed in a copy of the app this deep, or ``""``. Asked before
    anything is installed or downloaded, so a too-deep copy is told once, plainly, instead of getting an engine whose
    libraries Windows refuses to load; an environment already ready here (by its receipt) is never refused. Windows
    only, the one platform that offers Chatterbox Turbo."""
    import sys

    if sys.platform != "win32":
        return ""
    root = Path(root)
    if assess(root).state == READY:
        return ""
    # Imported here: this module is on the pre-venv planning path, which stays free of process and thread modules.
    from shared import long_paths as lp

    length = lp.windows_length(str(root))
    enabled = lp.read_setting() if long_paths is None else long_paths
    limit = WINDOWS_MAX_PATH - (DEEPEST_NATIVE_LIBRARY_CHARS if enabled else DEEPEST_FILE_CHARS)
    if length <= limit:
        return ""
    with_long_paths = WINDOWS_MAX_PATH - DEEPEST_NATIVE_LIBRARY_CHARS
    other_way = ""
    if not enabled and length <= with_long_paths:
        other_way = (" Or switch on Windows long paths (README.md: \"Important: Windows Installation Path Length\"), "
                     "restart Windows and install the Chatterbox Turbo voices again: this folder is then within their "
                     f"limit of {with_long_paths}.")
    return (f"The Chatterbox Turbo voice engine cannot be installed in this copy of the app: the app's folder path is "
            f"{length} characters long and Chatterbox Turbo needs {limit} or fewer here, or Windows could not load its "
            "files. Nothing was installed. Move the whole app folder somewhere shorter (for example "
            "C:\\AudiobookTool), start it from there, and install the Chatterbox Turbo voices again." + other_way
            + " Every other voice is unaffected.")


def uv_problem(root) -> str:
    """Why uv cannot build the environment in this copy now, or ``""``."""
    for name in ("pyproject.toml", "uv.lock"):
        if not (project_dir(root) / name).is_file():
            return "the Chatterbox Turbo engine's package lock is missing from this copy of the app; reinstall the app"
    if (uv_runner.uv_problem(root) or not uv_runner.managed_python(root).is_file()
            or uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD):
        return ("the app's own Python or its package tool (uv) is missing or is not the pinned one; start the app with "
                "Setup_and_Run to repair it")
    return ""


def build(root, run: Runner, *, prove: Prover, ask_download: Callable[[str], bool],
          log: Callable[[str], None] = print, reinstall: Iterable[str] = (),
          check_cancel: Callable[[], None] = lambda: None) -> Result:
    """Make ``.venv-engines/chatterbox`` the locked Chatterbox Turbo environment and prove it (the shared cache build,
    ``engine_env.build_from_cache``), holding the runtime-use lock throughout: refused while a worker runs. Refused on
    a platform that does not offer Chatterbox Turbo, before anything is touched. The caller holds the install lock and
    owns the processes *run* starts; *check_cancel* raises the caller's own cancellation between steps."""
    root = Path(root)
    if not engine_policy.is_offered(engine_policy.CHATTERBOX):
        return Result(False, engine_policy.not_offered_message(engine_policy.CHATTERBOX) + " Nothing was installed.")
    try:
        engine_env.check(root, KEY)
    except uv_runner.TargetRefused as exc:
        return Result(False, f"the Chatterbox Turbo voice engine cannot be installed here ({exc}); nothing was "
                             "installed")
    too_deep = install_depth_problem(root)
    if too_deep:
        return Result(False, too_deep)
    problem = uv_problem(root)
    if problem:
        return Result(False, problem + ". Nothing was installed.")
    from shared import engine_lease

    try:
        lock = hold_runtime_lock(root)
    except engine_lease.Refused as exc:
        return Result(False, str(exc))
    try:
        return engine_env.build_from_cache(root, KEY, NAME, run, prove=prove, ask_download=ask_download, log=log,
                                           reinstall=tuple(reinstall), check_cancel=check_cancel)
    finally:
        lock.release()


def install_temp_bytes() -> int:
    """About how much free space a Chatterbox install needs beyond its own environment while it runs (uv's scratch)."""
    return 1_500_000_000


#: About how large the installed Chatterbox environment is, bytecode compiled, copy mode: measured on HOME-PC in v0.8.2
#: Phase 5D, 113 packages, 45,231 files, 2,140,068,418 bytes (``files/plans/Developer-Experience-Upgrade.md``, 5D
#: record). Windows only.
ENVIRONMENT_BYTES_WINDOWS = 2_140_068_418


def environment_bytes(platform: Optional[str] = None) -> int:
    return ENVIRONMENT_BYTES_WINDOWS


def download_bytes(root, platform: Optional[str] = None) -> int:
    """The most a Chatterbox install downloads into a copy whose package cache holds the base environment's packages:
    the locked Windows artifacts the base lock does not name (``engine_env.cache_download_bytes``). An updated copy's
    cache still holds the v0.8.1 base's Chatterbox packages, so the figure is an upper bound."""
    return engine_env.cache_download_bytes(root, KEY, "win32")
