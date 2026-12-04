"""qwen3_setup.py — install, verify and repair the Qwen3 voices. Runs only when the user asks for it.

Owner rulings it implements (``Decisions.md``, 2026-10-19, CP6):

* Q1/Q2 — one isolated environment shared by two independently installable models: CustomVoice (Aiden, Ryan) and
  Base (the six clones), plus "install both". Since v0.8.2 Phase 5A it is always installed by uv at
  ``.venv-engines/qwen3`` from the engine's locked project ``scripts/tts/engines/qwen3`` (``shared.engine_env``,
  through ``shared.uv_runner``), on this copy's managed CPython 3.12.15. An engine an earlier version installed
  (``.venv/engines/qwen3`` or ``.venv-qwen3``) is used until the new one has passed its checks; it is never installed
  into or rebuilt here. Then the nested one is moved aside whole (kept); ``.venv-qwen3`` is never moved or deleted.
* Sizes are stated BEFORE anything is acquired (:func:`plan_install` / :func:`describe_plan`), files that are already
  present and intact are reused, bytes both models share are fetched once, and nothing is ever downloaded on ordinary
  launch: the only caller is the in-app "Install / repair Qwen3 voices" dialog.
* Windows only for now (Q4): other platforms are refused with the same "not yet available" sentence the status uses.

Everything is blocking and written for a worker thread; progress and cancellation are callbacks. Nothing here touches
Tk. Network, subprocess and clock seams are parameters so every branch is testable offline.

The three things that can go wrong on a user's machine each have an explicit, bounded answer:

* an interrupted download keeps a ``.part`` file and resumes from it (HTTP ``Range``) up to a bounded number of
  attempts; a finished file is accepted only when its size AND SHA-256 match the tracked manifest;
* an interrupted or cancelled environment install is simply reported as incomplete, and the next attempt clears it and
  installs again; no Qwen3 package cache is kept (approved A4/D-8), so its packages are downloaded again;
* a corrupt file is found by the full check, deleted, and fetched again; nothing else is touched.

v0.9.0 P01-B: what every optional install shares (``download_file``, ``run_command``, ``InstallLock``,
``SetupError``/``SetupCancelled``, ``free_bytes``, ``hub_url``, ``DISK_MARGIN_BYTES``) moved unchanged to
``tts/setup_support.py``; this module keeps only the Qwen3 installer and calls that one.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from shared import venv_layout
from tts import qwen3_runtime as rt
from tts import runtime_support
from tts import setup_support
from tts.qwen3_runtime import MODEL_BASE, MODEL_CUSTOMVOICE, MODEL_KEYS, Qwen3Unavailable
from tts.setup_support import CancelCheck, Opener, SetupCancelled, SetupError

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #
#: The evaluated stack is built for exactly this interpreter (every pin was resolved and tested on CPython 3.12).
SUPPORTED_PYTHON = (3, 12)
PIP_SUMMARY_LINES = 4


ENGINE_NOT_CONFIRMED = ("The Qwen3 voice engine needs to be installed or rebuilt, which was not part of what you "
                        "confirmed, so nothing was changed. Run setup again to see the updated plan.")


@dataclass(frozen=True)
class Progress:
    step: str  # environment | model:customvoice | model:base | verify
    message: str
    done_bytes: int = 0
    total_bytes: int = 0  # 0 = not a byte-counted step

    @property
    def fraction(self) -> Optional[float]:
        return min(1.0, self.done_bytes / self.total_bytes) if self.total_bytes else None


ProgressCallback = Callable[[Progress], None]


def _noop_progress(_: Progress) -> None:
    pass


# --------------------------------------------------------------------------- #
# The plan: what would be acquired, in bytes, before anything is
# --------------------------------------------------------------------------- #
@dataclass
class FilePlan:
    name: str
    size: int
    sha256: str
    action: str  # "have" (size/hash verified) | "share" (copy from the other model) | "download"
    source_dir: Optional[Path] = None  # for "share"


@dataclass
class ModelPlan:
    key: str
    label: str
    total_bytes: int
    files: list[FilePlan]
    installed: bool  # verified marker present and intact

    @property
    def download_bytes(self) -> int:
        return sum(f.size for f in self.files if f.action == "download")

    @property
    def shared_bytes(self) -> int:
        return sum(f.size for f in self.files if f.action == "share")


@dataclass
class InstallPlan:
    components: tuple[str, ...]
    needs_environment: bool
    environment_download_bytes: int
    environment_installed_bytes: int
    models: list[ModelPlan]

    @property
    def download_bytes(self) -> int:
        return (self.environment_download_bytes if self.needs_environment else 0) + sum(
            m.download_bytes for m in self.models)

    @property
    def disk_bytes(self) -> int:
        """Space the install will occupy: the new environment plus every model file it still has to write."""
        models = sum(f.size for m in self.models for f in m.files if f.action in ("download", "share"))
        return (self.environment_installed_bytes if self.needs_environment else 0) + models

    @property
    def nothing_to_do(self) -> bool:
        return not self.needs_environment and all(m.installed for m in self.models)


def normalize_components(components: Iterable[str], *, allow_empty: bool = False) -> tuple[str, ...]:
    """Validate and order the request: any of ``customvoice``/``base``/``both``."""
    wanted: list[str] = []
    for component in components:
        names = list(MODEL_KEYS) if component == "both" else [component]
        for name in names:
            if name not in MODEL_KEYS:
                raise SetupError(f"Unknown Qwen3 component '{component}'.")
            if name not in wanted:
                wanted.append(name)
    if not wanted and not allow_empty:
        raise SetupError("Choose at least one Qwen3 model to install.")
    return tuple(k for k in MODEL_KEYS if k in wanted)


def _present_and_verified(spec: rt.ModelSpec, name: str, want: dict) -> bool:
    path = rt.safe_model_path(spec, name)
    return path.is_file() and path.stat().st_size == want["size"] and runtime_support.sha256_file(path) == want["sha256"]


def plan_install(components: Iterable[str]) -> InstallPlan:
    """What an install of ``components`` would have to acquire. Read-only full content proof; no network.

    A file counts as ``have`` when its size AND hash match (installation rechecks before trusting it), as
    ``share`` when the other model — installed or being installed in the same request — holds an identical file, and
    as ``download`` otherwise.
    """
    keys = normalize_components(components)
    env_ok, _ = rt.environment_status()
    specs = {k: rt.model_spec(k) for k in MODEL_KEYS}
    plans: list[ModelPlan] = []
    for key in keys:
        spec = specs[key]
        ok, _ = rt.model_status(key)
        other = specs[MODEL_BASE if key == MODEL_CUSTOMVOICE else MODEL_CUSTOMVOICE]
        files: list[FilePlan] = []
        for name, want in spec.files.items():
            if _present_and_verified(spec, name, want):
                files.append(FilePlan(name, want["size"], want["sha256"], "have"))
                continue
            identical_in_other = other.files.get(name) == want
            on_disk = identical_in_other and _present_and_verified(other, name, want)
            installed_earlier_in_this_request = (
                identical_in_other and other.key in keys and keys.index(other.key) < keys.index(key))
            if on_disk or installed_earlier_in_this_request:
                files.append(FilePlan(name, want["size"], want["sha256"], "share", other.directory))
            else:
                files.append(FilePlan(name, want["size"], want["sha256"], "download"))
        plans.append(ModelPlan(key, spec.label, spec.total_bytes, files,
                               installed=ok and all(f.action == 'have' for f in files)))
    return InstallPlan(
        components=keys, needs_environment=not env_ok,
        environment_download_bytes=rt.environment_download_bytes(),
        environment_installed_bytes=rt.environment_installed_bytes(), models=plans)


def describe_plan(plan: InstallPlan) -> list[str]:
    """The lines shown to the user before they confirm: what, how big, what is reused, what is needed on disk."""
    lines: list[str] = []
    if plan.nothing_to_do:
        return ["Everything you selected is already installed."]
    if plan.needs_environment:
        lines.append(f"Qwen3 voice engine: about {runtime_support.format_bytes(plan.environment_download_bytes)} to download "
                     f"(about {runtime_support.format_bytes(plan.environment_installed_bytes)} on disk).")
        lines.extend(legacy_engine_note())
    else:
        lines.append("Qwen3 voice engine: already installed.")
    for model in plan.models:
        if model.installed:
            lines.append(f"{model.label} model: already installed.")
            continue
        text = f"{model.label} model: {runtime_support.format_bytes(model.total_bytes)}"
        notes = []
        reused = sum(f.size for f in model.files if f.action == "have")
        if reused:
            notes.append(f"{runtime_support.format_bytes(reused)} already on this computer")
        if model.shared_bytes:
            notes.append(f"{runtime_support.format_bytes(model.shared_bytes)} shared with the other model, not downloaded again")
        lines.append(text + (f" ({'; '.join(notes)})" if notes else "") + f" - download {runtime_support.format_bytes(model.download_bytes)}.")
    lines.append(f"Total to download: {runtime_support.format_bytes(plan.download_bytes)}. "
                 f"Disk space needed: about {runtime_support.format_bytes(plan.disk_bytes + setup_support.DISK_MARGIN_BYTES)}.")
    return lines


def legacy_engine_note() -> list[str]:
    """Said before the engine is installed or rebuilt on a computer that still has an engine of an earlier version: the
    install goes to the engine's own place and the older one keeps working until the new one has passed its checks
    (never a silent rebuild or delete)."""
    lines = []
    new_place = runtime_support.shown_path(rt.engine_venv_dir())
    if os.path.lexists(rt.nested_venv_dir()):
        lines.append(f"The voice engine is installed in its new place ({new_place}). The engine an earlier version "
                     f"installed in {runtime_support.shown_path(rt.nested_venv_dir())} keeps working until the new one passes its "
                     f"checks; it is then moved, unchanged, to {runtime_support.shown_path(rt.set_aside_dir())} (you may delete it "
                     "there).")
    if os.path.lexists(rt.legacy_venv_dir()):
        lines.append(f"The voice engine is installed in its new place ({new_place}). The older "
                     f"{venv_layout.LEGACY_QWEN3} folder from an earlier version is not changed or deleted, and is no "
                     "longer used once the new engine works; it stays until you remove it.")
    return lines


def both_total_download_bytes() -> int:
    """What 'Install Both' downloads for the two models (the shared files counted once), without the environment."""
    return rt.model_spec(MODEL_CUSTOMVOICE).total_bytes + rt.model_spec(MODEL_BASE).total_bytes - rt.shared_file_bytes()


# --------------------------------------------------------------------------- #
# Installing a model
# --------------------------------------------------------------------------- #
def _link_or_copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".part")
    runtime_support.remove_entry(tmp)  # never write through a leftover link
    try:
        os.link(source, tmp)  # same volume: instant, no extra disk space
    except OSError:
        shutil.copyfile(source, tmp)
    os.replace(tmp, target)


def install_model(key: str, *, progress: ProgressCallback = _noop_progress, cancel_check: Optional[CancelCheck] = None,
                  opener: Optional[Opener] = None, seed_dirs: Iterable[Path] = (),
                  sleep: Callable[[float], None] = time.sleep, total_for_progress: Optional[int] = None,
                  base_done: int = 0, trusted: Optional[dict] = None) -> None:
    """Make one model's folder complete and verified, fetching only what is missing or wrong.

    Per file: an existing file with the right size is hashed and kept if it matches (and deleted if not); otherwise an
    identical verified file from the other model or from ``seed_dirs`` is linked/copied in; otherwise it is downloaded.
    The verified marker is written last, so a model is never reported installed while any file is unchecked.
    ``trusted`` maps file names to ``(size, mtime_ns)`` for files a full check has just proved good: those are not
    hashed again if they are unchanged. Every target path is proved to lie inside this model's own folder first.
    """
    spec = rt.model_spec(key)
    other = rt.model_spec(MODEL_BASE if key == MODEL_CUSTOMVOICE else MODEL_CUSTOMVOICE)
    step = f"model:{key}"
    total = total_for_progress if total_for_progress is not None else spec.total_bytes
    done = base_done
    marker = rt.safe_model_path(spec, rt.MARKER_NAME)  # proves the model folder is not a link BEFORE anything is deleted
    marker.unlink(missing_ok=True)  # until every file is verified again, this model is not "installed"

    def report(message: str, delta: int = 0) -> None:
        nonlocal done
        done += delta
        progress(Progress(step, message, done, total))

    for name, want in spec.files.items():
        setup_support._check_cancel(cancel_check)
        target = rt.safe_model_path(spec, name)
        if target.is_file() and target.stat().st_size == want["size"]:
            stat = target.stat()
            if trusted and trusted.get(name) == (stat.st_size, stat.st_mtime_ns):
                report(f"{name}: already checked.", want["size"])
                continue
            report(f"Checking {name}...")
            if runtime_support.sha256_file(target) == want["sha256"]:
                report(f"{name}: already installed.", want["size"])
                continue
            target.unlink()  # same size, wrong content: never keep it
        elif target.is_file():
            target.unlink()
        twin = _find_local_twin(name, want, [rt.safe_model_path(other, name), *(Path(d) / name for d in seed_dirs)])
        if twin is not None:
            report(f"Reusing {name} from this computer...")
            _link_or_copy(twin, target)
            report(f"{name}: reused, not downloaded again.", want["size"])
            continue
        report(f"Downloading {name} ({runtime_support.format_bytes(want['size'])})...")
        setup_support.download_file(setup_support.hub_url(spec, name), target, want["size"], want["sha256"], opener=opener,
                      progress=lambda n: report(f"Downloading {name} ({runtime_support.format_bytes(want['size'])})...", n),
                      cancel_check=cancel_check, sleep=sleep)  # reports a resumed .part's bytes on its first call
    problems = rt.model_file_problems(key)
    if problems:
        raise SetupError(f"The {spec.label} model is incomplete after installing ({problems[0]}).")
    rt.write_model_marker(key)
    report(f"{spec.label} model installed.")


def _find_local_twin(name: str, want: dict, candidates: Iterable[Path]) -> Optional[Path]:
    """The first candidate file that is present with exactly this size AND SHA-256 (another model's copy, or a seed)."""
    for candidate in candidates:
        try:
            if candidate.is_file() and candidate.stat().st_size == want["size"] and \
                    runtime_support.sha256_file(candidate) == want["sha256"]:
                return candidate
        except OSError:
            continue
    return None


# --------------------------------------------------------------------------- #
# The isolated environment
# --------------------------------------------------------------------------- #
CommandRunner = Callable[..., int]


def installer_environment() -> dict:
    """The environment pip and the probe run in: isolated, with caches inside the repository tree."""
    env = rt.worker_environment()
    for name in [k for k in env if k.upper().startswith("PIP_")]:
        del env[name]  # ambient pip settings (PIP_TARGET, PIP_INDEX_URL, ...) must never steer this install
    env.update({"PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1"})
    env.pop("HF_HUB_OFFLINE", None)  # pip does not use it; kept off the installer for clarity
    return env


def clear_scratch() -> None:
    """Remove the installer's scratch folder (partial downloads and build leftovers). Best effort."""
    shutil.rmtree(rt.tmp_root(), ignore_errors=True)


def pip_cache_dir() -> Path:
    return rt.cache_root() / "pip"


def base_python_candidate() -> Path:
    """The base interpreter this app's environment was built from (``sys._base_executable``), as ``python.exe``.

    Never the app's own ``.venv`` interpreter: an environment built from another environment's interpreter depends on
    it (``pyvenv.cfg`` records it), and the engine must not depend on the environment that holds it. ``pythonw.exe``
    has no output, so ``python.exe`` beside it is used.
    """
    exe = Path(getattr(sys, "_base_executable", "") or sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.with_name("python.exe")).is_file():
        return exe.with_name("python.exe")
    return exe


#: Run with ``-I`` by :func:`verified_base_python`: what the candidate interpreter really is, asked of itself.
_BASE_PROBE_MARK = "@@BASE "
_BASE_PROBE = ("import json, sys; print('" + _BASE_PROBE_MARK + "' + json.dumps({'version': list(sys.version_info[:3]), "
               "'implementation': sys.implementation.name, 'prefix': sys.prefix, 'base_prefix': sys.base_prefix, "
               "'executable': sys.executable}))")


def _base_refusal(candidate: Path, why: str) -> SetupError:
    return SetupError(f"The Qwen3 voice engine is built with the Python {SUPPORTED_PYTHON[0]}.{SUPPORTED_PYTHON[1]} "
                      f"this app was installed with, and {candidate} cannot be used for it: {why}. Run the app's "
                      "Setup_and_Run to repair its Python, then try again. Nothing was installed.")


def verified_base_python(*, runner: CommandRunner, cancel_check: Optional[CancelCheck] = None) -> Path:
    """:func:`base_python_candidate`, proved to be a base CPython 3.12 that no environment owns, or :class:`SetupError`.

    Checked on disk (a file, not a link, outside this app's folder -- except the app's own base Python of the v0.7.0
    portable layout, :func:`tts.qwen3_runtime.app_base_python`, and nothing else inside it -- no ``pyvenv.cfg`` beside or
    above it) and then by running it in isolated mode: it must report CPython 3.12, ``sys.prefix == sys.base_prefix``
    (not an environment) and itself as its executable.
    """
    import json

    candidate = base_python_candidate()
    if not candidate.is_absolute() or not candidate.is_file():
        raise _base_refusal(candidate, "it is not there")
    if venv_layout.is_link(candidate):
        raise _base_refusal(candidate, "it is a link")
    if venv_layout.is_within(runtime_support.repo_root(), candidate) and not venv_layout.same_path(candidate, rt.app_base_python()):
        raise _base_refusal(candidate, "it is inside this app's folder, so it belongs to an environment")
    if any((folder / "pyvenv.cfg").is_file() for folder in (candidate.parent, candidate.parent.parent)):
        raise _base_refusal(candidate, "it belongs to a virtual environment")
    lines: list[str] = []
    code = runner([str(candidate), "-I", "-c", _BASE_PROBE], env=installer_environment(), cwd=runtime_support.repo_root(),
                  on_line=lines.append, cancel_check=cancel_check)
    report = None
    for line in lines:
        if line.startswith(_BASE_PROBE_MARK):
            try:
                report = json.loads(line[len(_BASE_PROBE_MARK):])
            except ValueError:
                report = None
    if code != 0 or not isinstance(report, dict):
        raise _base_refusal(candidate, "it did not start")
    if report.get("implementation") != "cpython" or list(report.get("version") or [])[:2] != list(SUPPORTED_PYTHON):
        shown = ".".join(str(part) for part in report.get("version") or []) or "an unknown version"
        raise _base_refusal(candidate, f"it is {report.get('implementation')} {shown}")
    if not venv_layout.same_path(report.get("prefix", ""), report.get("base_prefix", "")):
        raise _base_refusal(candidate, "it is a virtual environment's interpreter")
    if not venv_layout.same_path(report.get("executable", ""), candidate):
        raise _base_refusal(candidate, "it reports a different interpreter")
    return candidate


def check_python() -> None:
    """The evaluated wheels are cp312 builds; refuse early and clearly on any other interpreter."""
    if sys.version_info[:2] != SUPPORTED_PYTHON:
        raise SetupError(
            f"The Qwen3 voices need Python {SUPPORTED_PYTHON[0]}.{SUPPORTED_PYTHON[1]}, but this app is running on "
            f"Python {sys.version_info[0]}.{sys.version_info[1]}. Nothing was installed.")


def parent_problem() -> str:
    """Why the canonical engine cannot be created inside the app's ``.venv`` right now, or ``""``.

    The parent must be a real environment at its own path, and no repair of it may be pending: a set-aside
    ``.venv.replaced`` means the last repair did not finish, and only the app's own setup/repair resolves it.
    """
    parent = rt.parent_venv_dir()
    if venv_layout.unsafe_component(runtime_support.repo_root(), parent) is not None:
        return ("The app's own environment (.venv) is reached through a link, so the Qwen3 voice engine is not "
                "installed inside it. Nothing was installed.")
    if not (parent / "pyvenv.cfg").is_file():
        return ("The app's own environment (.venv) is missing or incomplete, so the Qwen3 voice engine cannot be "
                "installed inside it. Run the app's Setup_and_Run first. Nothing was installed.")
    try:
        pending = sorted(entry.name for entry in os.scandir(parent.parent)
                         if entry.name.startswith(parent.name + ".replaced"))
    except OSError:
        pending = [".venv.replaced"]
    if pending:
        return (f"A repair of the app's own environment did not finish ({pending[0]} is still there). Run the app's "
                "Setup_and_Run to finish it, then install the Qwen3 voices. Nothing was installed.")
    return ""


def safe_to_remove_environment(path: Path) -> bool:
    """Only the engine's own folder ``.venv-engines/qwen3`` (or, for the sealed-package seam alone, the nested
    ``.venv/engines/qwen3`` it installs into), only inside the repo and reached through no link, and only if it really is
    a virtual environment -- or one this app's own install record says it was creating or removing there (an
    interrupted step leaves no ``pyvenv.cfg`` behind). The legacy ``.venv-qwen3`` is never removable here."""
    try:
        path = Path(path)
        if not (venv_layout.same_path(path, rt.engine_venv_dir()) or venv_layout.same_path(path, rt.nested_venv_dir())):
            return False
        if runtime_support.is_link(path) or rt.link_below_root(path) is not None:
            return False  # deleting through a link/junction, here or in any folder above it, could remove somebody else's
        resolved = path.resolve()
        if not (resolved.is_dir() and resolved.is_relative_to(runtime_support.repo_root().resolve())):
            return False
        if (resolved / "pyvenv.cfg").is_file():
            return True
        return rt.environment_record(path).get("stage") in (rt.STAGE_CREATING, rt.STAGE_REMOVING)
    except OSError:
        return False


_PIP_DOWNLOADING = re.compile(r"^Downloading (\S+) \(([\d.]+) ?([kKMG]?B)\)")
_PIP_PROGRESS = re.compile(r"^Progress (\d+) of (\d+)$")
_UNITS = {"B": 1, "kB": 10**3, "KB": 10**3, "MB": 10**6, "GB": 10**9}
PIP_PROGRESS_STEP = 8 * 1024 * 1024  # report a download at most every 8 MiB


class PipProgress:
    """Turns pip's ``--progress-bar raw`` lines into byte-counted :class:`Progress` events.

    pip prints nothing incremental when its output is a pipe, so a 2.9 GB wheel would look frozen. In raw mode it prints
    ``Progress <done> of <total>`` per block; this keeps a running total over every wheel (against the manifest's
    approximate download size) and a per-wheel message, and throttles to one event per few MiB. Lines it does not
    recognise are left to the caller.
    """

    def __init__(self, emit: ProgressCallback, total_bytes: int, step: str = "environment") -> None:
        self._emit, self._total, self._step = emit, total_bytes, step
        self._finished = 0  # bytes of wheels already complete
        self._name, self._size = "", 0
        self._last = -PIP_PROGRESS_STEP

    def feed(self, line: str) -> bool:
        line = line.strip()  # pip indents its download line under --require-hashes
        match = _PIP_DOWNLOADING.match(line)
        if match:
            if match.group(1).endswith(".metadata"):
                return False  # a tiny metadata fetch before the real download: neither a wheel nor progress
            self._finished += self._size  # the previous wheel (if any) is now complete
            self._name = match.group(1).rsplit("/", 1)[-1].split("%2B")[0]
            self._size = int(float(match.group(2)) * _UNITS.get(match.group(3), 1))
            self._last = -PIP_PROGRESS_STEP
            return False  # the caller still shows the "Downloading ..." line itself
        match = _PIP_PROGRESS.match(line)
        if match is None:
            return False
        done, size = int(match.group(1)), int(match.group(2))
        self._size = size
        if done - self._last >= PIP_PROGRESS_STEP or done >= size:
            self._last = done
            self._emit(Progress(self._step, f"Downloading {self._name}: {runtime_support.format_bytes(done)} of "
                                            f"{runtime_support.format_bytes(size)}", self._finished + done, self._total))
        return True


@contextlib.contextmanager
def install_lock_held():
    """:class:`InstallLock` for the block: taken here, or the one this thread already holds (never taken twice, which
    would refuse itself: two handles on one lock conflict even inside one process)."""
    if setup_support.InstallLock.held_by_this_thread():
        yield
        return
    with setup_support.InstallLock():
        yield


def install_environment(*, progress: ProgressCallback = _noop_progress, cancel_check: Optional[CancelCheck] = None,
                        runner: Optional[CommandRunner] = None, rebuild: bool = False,
                        opener: Optional[Opener] = None, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Create ``.venv-engines/qwen3`` with uv, install the locked stack, prove it, and record the result (v0.8.2 Phase
    5A, :func:`_install_uv_environment`).

    Returns the probe report. A failure raises :class:`SetupError` carrying the tail of uv's own output. With
    ``rebuild`` an existing engine environment is removed first (only ever that folder -- see
    :func:`safe_to_remove_environment`; an earlier version's engine is never touched before the new one is proved).
    No package cache is kept, so a failed or cancelled install downloads its packages again next time.

    :class:`InstallLock` is held from the first check to the last record (taken here if the caller does not hold it), so
    no conversion, worker or other install of this copy runs while the engine is built, and a repair of the app's own
    environment -- which needs ``setup.lock`` first -- cannot run at the same time.
    """
    with install_lock_held():
        return _install_environment(progress, cancel_check, runner or setup_support.run_command, rebuild, opener, sleep)


def _install_environment(progress: ProgressCallback, cancel_check: Optional[CancelCheck], runner: CommandRunner,
                         rebuild: bool, opener: Optional[Opener] = None,
                         sleep: Callable[[float], None] = time.sleep) -> dict:
    return _install_uv_environment(progress, cancel_check, runner, rebuild)


#: The lines of uv's own output worth showing as a step while the engine installs (uv 0.13.10 wording).
_UV_STEPS = ("Using CPython", "Creating virtual environment", "Resolved", "Prepared", "Installed", "Uninstalled",
             "Downloading", "Downloaded", "Bytecode compiled", "Audited", "error:", "Caused by:")
#: The note left beside an engine of an earlier version once a new one has passed its checks.
RETIRED_NESTED_NOTE = (
    "This is the Qwen3 voice engine an earlier version of the Audiobook Creation Tool installed in .venv\\engines\\qwen3.\n"
    "Since v0.8.2 the engine is installed in .venv-engines\\qwen3, and the new one passed its checks before this folder "
    "was moved here,\nwhole and unchanged. The app no longer uses it. It is kept so nothing is lost; you may delete this "
    "folder to give its disk space back.\n")


def _uv_preconditions() -> None:
    """The engine project, this copy's pinned uv and its managed CPython must be there (stage 0 installs both)."""
    from shared import uv_runner

    root = runtime_support.repo_root()
    for name in ("pyproject.toml", "uv.lock"):
        if not (rt.project_dir() / name).is_file():
            raise SetupError("The Qwen3 engine's package lock is missing from this copy of the app; reinstall the "
                             "app. Nothing was installed.")
    if (uv_runner.uv_problem(root) or not uv_runner.managed_python(root).is_file()
            or uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD):
        raise SetupError("The app's own Python or its package tool (uv) is missing or is not the pinned one, so the "
                         "Qwen3 voice engine cannot be installed. Start the app with Setup_and_Run to repair it, then "
                         "try again. Nothing was installed.")


def _install_uv_environment(progress: ProgressCallback, cancel_check: Optional[CancelCheck],
                            runner: CommandRunner, rebuild: bool) -> dict:
    """v0.8.2 Phase 5A: build ``.venv-engines/qwen3`` with uv from the engine's locked project, prove it, record it.

    The environment is created at its final place on this copy's managed CPython (``uv venv``), then ``uv sync
    --locked --no-dev --no-cache`` installs exactly the 89 hash-locked artifacts of ``scripts/tts/engines/qwen3/uv.lock``
    (torch/torchaudio 2.10.0+cu128 only from the explicit CUDA 12.8 index; sox as ACT's own wheel; no source builds) --
    downloading them, because no Qwen3 package cache is kept (approved A4/D-8): an interrupted or failed install keeps
    no packages, and the next one downloads them again. It is accepted only after a direct RECORD check of every
    installed file and the worker's own load probe; the receipt and then the install record are written last, and only
    then is it the engine in use. An engine of an earlier version (``.venv/engines/qwen3`` or ``.venv-qwen3``) keeps
    working, untouched, until that moment; the nested one is then moved aside whole (:func:`_retire_nested`).
    """
    from shared import engine_env, uv_runner
    from tts import qwen3_wheels

    check_python()
    _uv_preconditions()
    root, key = runtime_support.repo_root(), rt.ENGINE_KEY
    venv = rt.engine_venv_dir()
    problem = rt.environment_location_problem(venv)
    if problem:
        raise SetupError(problem)
    try:
        engine_env.check(root, key)
    except uv_runner.TargetRefused as exc:
        raise SetupError(f"The Qwen3 voice engine cannot be installed here ({exc}). Nothing was installed.") from None
    uv_runner.clear_stale_scratch(root)  # an earlier install that was killed left its partial downloads: no cache is kept
    step = "environment"
    tail: list[str] = []

    def on_line(line: str) -> None:
        tail.append(line)
        del tail[:-40]
        shown = line.strip()
        if shown.startswith(_UV_STEPS):
            progress(Progress(step, shown[:140]))

    stage = rt.environment_record(venv).get("stage")
    unfinished = stage in (rt.STAGE_CREATING, rt.STAGE_REMOVING)  # a step that stopped half-way: the record vouches
    if os.path.lexists(venv) and (rebuild or unfinished):
        if not safe_to_remove_environment(venv):
            raise SetupError(f"Refusing to delete {venv}: it is not the Qwen3 environment this app created. Move it out "
                             "of the app's folder yourself, then run Install / repair again.")
        progress(Progress(step, "Clearing an install that did not finish..." if unfinished and not rebuild
                          else "Removing the old Qwen3 environment..."))
        rt.record_environment_stage(venv, rt.STAGE_REMOVING)
        engine_env.invalidate_receipt(root, key)
        shutil.rmtree(venv)
        rt.clear_environment_state(venv)
    elif os.path.lexists(venv):
        problem = rt.engine_identity_problem(venv) or ("" if stage else "no install record of this app names it")
        if problem:  # uv is never run into an environment that cannot be shown to be the app's own
            raise SetupError(f"The Qwen3 voice engine in {runtime_support.shown_path(venv)} cannot be verified ({problem}), so it was "
                             "left as it is. Choose \"Check and repair\" to rebuild it.")
    cwd = runtime_support.repo_root()
    with uv_runner.Operation(root) as operation:
        env = engine_env.environment(root, operation, key)
        if not os.path.lexists(venv):
            progress(Progress(step, "Creating the isolated Python environment..."))
            rt.record_environment_stage(venv, rt.STAGE_CREATING)
            code = runner(engine_env.venv_command(root, key), env=env, cwd=cwd, on_line=on_line,
                          cancel_check=cancel_check)
            if code != 0 or not venv_layout.interpreter(venv).is_file():
                raise SetupError("The isolated Python environment could not be created. " + _tail_text(tail))
            problem = rt.engine_identity_problem(venv)
            if problem:
                raise SetupError(f"The isolated Python environment could not be verified ({problem}), so it is not "
                                 "used. Choose \"Check and repair\" to rebuild it.")
            rt.record_environment_stage(venv, rt.STAGE_CREATED)
        else:
            rt.record_environment_stage(venv, rt.STAGE_CREATED)  # re-synced: not "installed" again until proved
        setup_support._check_cancel(cancel_check)
        engine_env.invalidate_receipt(root, key)
        try:  # the figure is only shown: uv installs from the lock itself, read or not by the app's reader
            about = f"about {runtime_support.format_bytes(qwen3_wheels.total_bytes())}, "
        except engine_env.LockUnreadable:
            about = ""
        progress(Progress(step, f"Downloading and installing the Qwen3 packages ({about}each checked against the app's "
                                "lock)..."))
        code = runner(engine_env.sync_command(root, key), env=env, cwd=cwd, on_line=on_line, cancel_check=cancel_check)
        if code != 0:
            raise SetupError("Installing the Qwen3 packages failed. No package files are kept, so Install / repair "
                             "downloads them again. " + _tail_text(tail))
    progress(Progress(step, "Checking every installed file against its record..."))
    damaged = engine_env.record_damage(root, key)
    if damaged:
        shown = "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:3])
        raise SetupError(f"The installed Qwen3 packages do not match their records ({shown}). Choose \"Check and "
                         "repair\" to rebuild the engine.")
    probe = probe_environment(runner=runner, progress=progress, cancel_check=cancel_check, folder=venv)
    engine_env.write_receipt(root, key, health={"record": "ok", "probe": probe, "proved_at": time.time()})
    rt.write_environment_state(probe, venv)  # the last step: from now on this is the engine in use
    _retire_nested(progress)
    shutil.rmtree(pip_cache_dir(), ignore_errors=True)  # an earlier version's pip cache, no longer used
    qwen3_wheels.discard_earlier_store()
    clear_scratch()
    progress(Progress(step, "The Qwen3 voice engine is installed."))
    return probe


def _retire_nested(progress: ProgressCallback) -> Optional[Path]:
    """Once ``.venv-engines/qwen3`` is the engine in use, move the engine v0.7.0-v0.8.1 installed at
    ``.venv/engines/qwen3`` -- only that exact folder, a real environment reached through no link -- whole into
    ``files/runtime-data/qwen3/set-aside/`` with a note (``shared.engine_env.retire``: a rename, nothing copied, nothing
    deleted). ``.venv-qwen3`` is never moved (the owner's to remove). A folder that cannot be moved now (a file in use)
    stays where it is, unused; nothing fails because of it."""
    from shared import engine_env

    nested = rt.nested_venv_dir()
    if not rt.is_canonical() or not os.path.lexists(nested):
        return None
    if runtime_support.is_link(nested) or rt.link_below_root(nested) is not None or not (nested / "pyvenv.cfg").is_file():
        return None
    try:
        moved = engine_env.retire(runtime_support.repo_root(), rt.ENGINE_KEY, nested, label="nested-qwen3",
                                  note=RETIRED_NESTED_NOTE)
    except OSError as exc:
        progress(Progress("environment", f"The earlier engine in {runtime_support.shown_path(nested)} is no longer used; it could not "
                                         f"be moved aside now ({exc}), and is left where it is."))
        return None
    rt.clear_environment_state(nested)
    progress(Progress("environment", f"The earlier engine is no longer used; it was moved, unchanged, to "
                                     f"{runtime_support.shown_path(moved.parent)}."))
    return moved


def _tail_text(tail: list[str], count: int = PIP_SUMMARY_LINES) -> str:
    return " ".join(line.strip() for line in tail[-count:] if line.strip())


#: See ``tts.optional_setup_health.APPLICATION_CONTROL_MARK``: Smart App Control refuses the first load of each new
#: unsigned native file of a freshly installed engine while it evaluates it, then allows it. The probe is repeated a
#: bounded number of times while that is the only failure; Windows decides each time and nothing is bypassed.
APPLICATION_CONTROL_MARK = "Application Control policy"
APPLICATION_CONTROL_ATTEMPTS = 8


def probe_environment(*, model_dir: Optional[Path] = None, runner: Optional[CommandRunner] = None,
                      progress: ProgressCallback = _noop_progress, cancel_check: Optional[CancelCheck] = None,
                      folder: Optional[Path] = None) -> dict:
    """Run the worker's ``probe`` job: import the whole stack, report GPU/CPU and versions; optionally load a model.

    *folder* is the engine environment to prove (default: the one in use, ``qwen3_runtime.venv_dir``); an install proves
    its new ``.venv-engines/qwen3`` before it becomes the one in use."""
    for attempt in range(APPLICATION_CONTROL_ATTEMPTS):
        try:
            return _probe_once(model_dir=model_dir, runner=runner, progress=progress, cancel_check=cancel_check,
                               folder=folder)
        except SetupError as exc:
            if APPLICATION_CONTROL_MARK not in str(exc) or attempt + 1 == APPLICATION_CONTROL_ATTEMPTS:
                raise
            setup_support._check_cancel(cancel_check)
            progress(Progress("verify", "Windows is checking the new engine files (Smart App Control); trying again..."))
    raise AssertionError("unreachable")  # pragma: no cover


def _probe_once(*, model_dir: Optional[Path], runner: Optional[CommandRunner], progress: ProgressCallback,
                cancel_check: Optional[CancelCheck], folder: Optional[Path] = None) -> dict:
    import json

    runner = runner or setup_support.run_command

    step = "verify"
    jobs = rt.ensure_runtime_dir(rt.runtime_dir() / "probe")
    job_path = jobs / f"probe-job-{os.getpid()}-{uuid.uuid4().hex[:8]}.json"  # unique: two probes never share a job file
    job = {"kind": "probe", "device": "auto", "dtype": "bfloat16", "attn": "sdpa",
           "engine_lock": str(rt.engine_lock_path())}
    if model_dir is not None:
        job["model_dir"] = str(model_dir)
    job_path.write_text(json.dumps(job), encoding="utf-8")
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

    progress(Progress(step, "Checking that the Qwen3 voice engine starts..." if model_dir is None
                      else "Checking that the model loads..."))
    # The probe starts CUDA and may load a whole model, so it takes the same machine-wide guard as a conversion: another
    # copy of the app cannot be loading a model at the same moment. (Downloads do not need it and do not hold it.)
    guard = rt.MachineGuard()
    try:
        if not guard.acquire():
            raise SetupError(guard.refusal_message + " Everything downloaded so far is kept.")
        python = rt.venv_python() if folder is None else venv_layout.interpreter(folder)
        code = runner([str(python), str(rt.worker_script()), str(job_path)],
                      env=rt.worker_environment(own=folder), cwd=jobs, on_line=on_line, cancel_check=cancel_check)
    finally:
        guard.release()
        job_path.unlink(missing_ok=True)
    failed = next((e for e in events if e.get("event") == "failed"), None)
    report = next((e for e in events if e.get("event") == "probe"), None)
    if failed is not None or report is None or code != 0:
        detail = (failed or {}).get("message") or _tail_text(other)
        raise SetupError(f"The Qwen3 voice engine did not start correctly: {detail}".strip())
    return {k: v for k, v in report.items() if k != "event"}


# --------------------------------------------------------------------------- #
# The top-level operations the dialog calls
# --------------------------------------------------------------------------- #
@dataclass
class SetupResult:
    ok: bool
    message: str
    cancelled: bool = False
    steps: list[str] = field(default_factory=list)


def refuse_if_unsupported() -> None:
    if not rt.platform_supported():
        raise SetupError(rt.platform_reason())


def install(components: Iterable[str], *, progress: ProgressCallback = _noop_progress,
            cancel_check: Optional[CancelCheck] = None, opener: Optional[Opener] = None,
            runner: Optional[CommandRunner] = None, seed_dirs: Iterable[Path] = (),
            disk_free: Callable[[Path], int] = setup_support.free_bytes, sleep: Callable[[float], None] = time.sleep,
            load_check: bool = True, allow_environment: bool = True) -> SetupResult:
    """Install the selected models (and the environment if it is missing), verifying every step.

    Never raises for an expected problem: the result carries a sentence for the user. A cancel returns a result with
    ``cancelled=True`` after keeping everything completed so far. With ``allow_environment=False`` (the person confirmed
    model downloads only) an engine that turns out to need installing is refused, never built.
    """
    steps: list[str] = []
    try:
        refuse_if_unsupported()
        plan = plan_install(components)
        if plan.nothing_to_do:
            return SetupResult(True, "Everything you selected is already installed.", steps=steps)
        needed = plan.disk_bytes + setup_support.DISK_MARGIN_BYTES
        available = disk_free(runtime_support.repo_root())
        if available < needed:
            return SetupResult(False, f"Not enough free disk space: this install needs about {runtime_support.format_bytes(needed)} "
                                      f"and {runtime_support.format_bytes(available)} is free. Nothing was downloaded.")
        with setup_support.InstallLock():
            if plan.needs_environment:
                if not allow_environment:
                    raise SetupError(ENGINE_NOT_CONFIRMED)
                install_environment(progress=progress, cancel_check=cancel_check, runner=runner, opener=opener,
                                    sleep=sleep)
                steps.append("environment")
            model_total = sum(m.total_bytes for m in plan.models if not m.installed)
            base = 0
            for model in plan.models:
                if model.installed:
                    continue
                install_model(model.key, progress=progress, cancel_check=cancel_check, opener=opener,
                              seed_dirs=seed_dirs, sleep=sleep, total_for_progress=model_total, base_done=base)
                base += model.total_bytes
                steps.append(f"model:{model.key}")
                if load_check:
                    probe_environment(model_dir=rt.model_spec(model.key).directory, runner=runner,
                                      progress=progress, cancel_check=cancel_check)
                    steps.append(f"verified:{model.key}")
        return SetupResult(True, "The Qwen3 voices you selected are installed.", steps=steps)
    except SetupCancelled:
        return SetupResult(False, "Cancelled. What was completed is kept; run Install / repair again to continue.",
                           cancelled=True, steps=steps)
    except (SetupError, Qwen3Unavailable) as exc:
        return SetupResult(False, str(exc), steps=steps)
    except OSError as exc:
        return SetupResult(False, f"The install stopped because of a file or disk problem: {exc}", steps=steps)


def verify(components: Iterable[str], *, progress: ProgressCallback = _noop_progress,
           cancel_check: Optional[CancelCheck] = None) -> dict[str, list[str]]:
    """Fully check (size and SHA-256 of every file) the selected installed models. Returns ``{model: [problems]}``."""
    result: dict[str, list[str]] = {}
    for key in normalize_components(components):
        spec = rt.model_spec(key)
        done = 0

        def count(n: int, label=spec.label) -> None:
            nonlocal done
            done += n
            progress(Progress(f"model:{key}", f"Checking the {label} model...", done, spec.total_bytes))
            setup_support._check_cancel(cancel_check)

        result[key] = rt.model_file_problems(key, full=True, progress=count)
    return result


@dataclass
class RepairPlan:
    """What a full check found, and so what a repair would have to do. Built read-only; nothing is changed by it."""

    components: tuple[str, ...]
    rebuild_environment: bool
    environment_reason: str
    bad_files: dict[str, list[tuple[str, str]]]  # model key -> [(file, what is wrong)]
    verified: dict[str, dict[str, tuple[int, int]]] = field(default_factory=dict)  # files proved good: (size, mtime_ns)
    unmarked: list[str] = field(default_factory=list)  # models whose files are all good but whose verified marker is not

    @property
    def model_download_bytes(self) -> int:
        return sum(rt.model_spec(key).files[name]["size"] for key, bad in self.bad_files.items() for name, _ in bad)

    @property
    def download_bytes(self) -> int:
        return (rt.environment_download_bytes() if self.rebuild_environment else 0) + self.model_download_bytes

    @property
    def nothing_to_do(self) -> bool:
        return not self.rebuild_environment and not any(self.bad_files.values()) and not self.unmarked


def analyze_repair(components: Iterable[str], *, progress: ProgressCallback = _noop_progress,
                   cancel_check: Optional[CancelCheck] = None, runner: Optional[CommandRunner] = None) -> RepairPlan:
    """Check everything that is installed -- the engine (does it actually start?) and every model file (SHA-256) --
    without changing a thing, so the user can be told what a repair would download before anything is.

    The engine is probed even when its files and install record look intact: an antivirus that removed one DLL leaves
    every record valid and the voices broken. ``components`` may be empty (an engine with no models yet).
    """
    runner = runner or setup_support.run_command
    refuse_if_unsupported()
    keys = normalize_components(components, allow_empty=True)
    # The probe starts the engine and the check reads every model file: neither may overlap an install, a repair in
    # another copy of the app, or a conversion that has the engine and the GPU.
    with setup_support.InstallLock():
        return _analyze(keys, progress, cancel_check, runner)


def _analyze(keys: tuple[str, ...], progress: ProgressCallback, cancel_check: Optional[CancelCheck],
             runner: CommandRunner) -> RepairPlan:
    rebuild, reason = False, ""
    env_ok, env_reason = rt.environment_status()
    if not env_ok:
        rebuild, reason = True, env_reason
    else:
        try:
            probe_environment(runner=runner, progress=progress, cancel_check=cancel_check)
        except SetupError as exc:
            rebuild, reason = True, str(exc)
    if not rebuild and rt.is_canonical():
        # v0.8.2 Phase 5A: a uv-built engine is also checked file by file against its packages' RECORDs (read-only),
        # as its install was: damage the start-up probe does not import is found here, not in the middle of a book.
        from shared import engine_env

        progress(Progress("verify", "Checking every installed engine file against its record..."))
        damaged = engine_env.record_damage(runtime_support.repo_root(), rt.ENGINE_KEY)
        if damaged:
            shown = "; ".join(f"{name}: {why}" for name, why in list(damaged.items())[:3])
            rebuild, reason = True, f"Installed Qwen3 packages do not match their records ({shown})."
    if not rebuild and rt.unfinished_engine_install():
        # v0.8.2 Phase 5A: the engine in use is an earlier version's and works, but an install of the new one in
        # .venv-engines/qwen3 did not finish: a repair finishes it (the working engine is used until then).
        rebuild, reason = True, ("An install of the voice engine in its new place did not finish. The earlier engine "
                                 "keeps working until it does.")
    bad: dict[str, list[tuple[str, str]]] = {}
    verified: dict[str, dict[str, tuple[int, int]]] = {}
    unmarked: list[str] = []
    for key in keys:
        spec = rt.model_spec(key)
        done = 0

        def count(n: int, label: str = spec.label, key: str = key, total: int = spec.total_bytes) -> None:
            nonlocal done
            done += n
            progress(Progress(f"model:{key}", f"Checking the {label} model...", done, total))
            setup_support._check_cancel(cancel_check)

        bad[key] = rt.model_bad_files(key, full=True, progress=count)
        bad_names = {name for name, _ in bad[key]}
        verified[key] = {}
        for name in spec.files:
            if name not in bad_names:
                stat = rt.safe_model_path(spec, name).stat()
                verified[key][name] = (stat.st_size, stat.st_mtime_ns)
        if not bad[key] and not rt.model_status(key)[0]:
            unmarked.append(key)  # every file is right, but the verified record is missing, unreadable or for another version
    return RepairPlan(keys, rebuild, reason, bad, verified, unmarked)


def describe_repair(plan: RepairPlan) -> list[str]:
    """The lines shown before a repair is confirmed: what is wrong and what it would download."""
    if plan.nothing_to_do:
        return ["Everything checks out. Nothing needs repair."]
    lines = []
    if plan.rebuild_environment:
        lines.append(f"Qwen3 voice engine: needs to be rebuilt ({_first_sentence(plan.environment_reason)}) - about "
                     f"{runtime_support.format_bytes(rt.environment_download_bytes())} to download.")
        lines.extend(legacy_engine_note())
    for key, bad in plan.bad_files.items():
        if bad:
            spec = rt.model_spec(key)
            size = sum(spec.files[name]["size"] for name, _ in bad)
            lines.append(f"{spec.label} model: {len(bad)} of {len(spec.files)} files are missing or damaged "
                         f"({', '.join(name for name, _ in bad[:3])}{'...' if len(bad) > 3 else ''}) - "
                         f"download {runtime_support.format_bytes(size)}.")
    for key in plan.unmarked:
        lines.append(f"{rt.model_spec(key).label} model: every file is intact, but it is not recorded as verified - it "
                     "will be marked again (nothing to download).")
    lines.append(f"Total to download: {runtime_support.format_bytes(plan.download_bytes)}.")
    return lines


def _first_sentence(text: str) -> str:
    return text.split(". ")[0].rstrip(".")


def repair(components: Iterable[str], *, plan: Optional[RepairPlan] = None, progress: ProgressCallback = _noop_progress,
           cancel_check: Optional[CancelCheck] = None, opener: Optional[Opener] = None,
           runner: Optional[CommandRunner] = None, seed_dirs: Iterable[Path] = (),
           disk_free: Callable[[Path], int] = setup_support.free_bytes, sleep: Callable[[float], None] = time.sleep,
           load_check: bool = True, allow_environment: bool = True) -> SetupResult:
    """Repair what a full check found wrong: rebuild a broken engine, re-fetch only the files that fail.

    Pass the ``plan`` the user has already seen and confirmed (:func:`analyze_repair`); without one a plan is made first,
    so a repair never acts on less than a full check. A healthy installation is left exactly as it is.
    """
    runner = runner or setup_support.run_command
    try:
        refuse_if_unsupported()
        plan = plan or analyze_repair(components, progress=progress, cancel_check=cancel_check, runner=runner)
        if plan.nothing_to_do:
            return SetupResult(True, "Everything checks out. Nothing needed repair.")
        needed = (rt.environment_installed_bytes() if plan.rebuild_environment else 0) + plan.model_download_bytes \
            + setup_support.DISK_MARGIN_BYTES
        available = disk_free(runtime_support.repo_root())
        if available < needed:
            return SetupResult(False, f"Not enough free disk space to repair: about {runtime_support.format_bytes(needed)} is needed "
                                      f"and {runtime_support.format_bytes(available)} is free. Nothing was changed.")
        steps: list[str] = []
        with setup_support.InstallLock():
            if plan.rebuild_environment:
                if not allow_environment:
                    raise SetupError(ENGINE_NOT_CONFIRMED)
                install_environment(progress=progress, cancel_check=cancel_check, runner=runner,
                                    rebuild=os.path.lexists(rt.engine_venv_dir()), opener=opener, sleep=sleep)
                steps.append("environment")
            for key, bad in plan.bad_files.items():
                if not bad and key not in plan.unmarked:
                    continue
                install_model(key, progress=progress, cancel_check=cancel_check, opener=opener, seed_dirs=seed_dirs,
                              sleep=sleep, trusted=plan.verified.get(key))
                steps.append(f"model:{key}")
                if load_check:
                    probe_environment(model_dir=rt.model_spec(key).directory, runner=runner, progress=progress,
                                      cancel_check=cancel_check)
                    steps.append(f"verified:{key}")
        return SetupResult(True, "The Qwen3 voices are repaired.", steps=steps)
    except SetupCancelled:
        return SetupResult(False, "Cancelled. What was completed is kept.", cancelled=True)
    except (SetupError, Qwen3Unavailable) as exc:
        return SetupResult(False, str(exc))
    except OSError as exc:
        return SetupResult(False, f"The repair stopped because of a file or disk problem: {exc}")
