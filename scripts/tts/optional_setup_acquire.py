"""optional_setup_acquire.py — the consented acquirer: fetches exactly the units of a checked and spent consent.

v0.7.0 release: this is the production acquirer behind the first-run wizard and Install & Continue. The three
consent-scope escapes found in the P05B Stage 3 review are closed here, at the one place every byte passes:

* **Byte budget.** Every network response goes through :class:`ScopedOpener`, which charges a budget fixed by the
  consent (the known download it showed, plus the stated ceiling of any unit shown as of unknown size). A response
  whose length would exceed it is refused before its body is read, and the body is metered as it arrives. So a file
  that changed after the plan was shown (a same-size corruption found only by hashing, a file deleted between the plan
  and the lock) can never make the acquisition fetch more than the person agreed to; it fails and asks for a new plan.
* **Engine scope.** The Qwen3 installer is called with ``allow_environment`` only when the consent includes the
  ``qwen3-engine`` unit; a model-only consent can never build, rebuild or remove the engine.
* **Packages.** v0.8.2 Phase 5A: the engine's packages are installed by uv from the engine's locked project
  (``tts.qwen3_setup``, ``scripts/tts/engines/qwen3/uv.lock``), which downloads exactly the locked artifacts and checks
  each one's SHA-256 itself; the size shown and charged for the engine unit is the reviewed manifest's
  (:mod:`tts.qwen3_wheels`). The opener's byte budget governs the model files it fetches.

v0.7.0 P05B Stage 2 (plan Revision 2 §5.4). ``tts.optional_setup_lifecycle.Operation`` calls :class:`RealAcquirer` only
after the fresh plan was made, the consent was proved to cover it (``consent_covers``) and the consent was spent. The
acquirer still trusts nothing it is handed:

* every unit to acquire must be in the consent, and its plan source must equal the pinned source this build knows for
  it (a Hugging Face repository at one commit, the approved spaCy wheel, the Qwen3 manifest, the Qwen3 hash lock);
* the network is reached only through an opener that refuses any URL outside the confirmed files -- never a moving
  ``main``; every Hugging Face URL names the pinned commit;
* free space for the plan's new disk and temporary figures is checked first;
* Kokoro, Chatterbox and spaCy work runs under the Qwen3 ``InstallLock`` (``setup.lock`` then ``inference.lock``, and a
  running engine refused): the order every install, Qwen3 repair and repair of the app's own environment uses. Each
  change of the Kokoro or Chatterbox environment also holds that engine's runtime-use lock (v0.8.2 Phase 5D), so it is
  refused while one of its workers runs and no worker starts meanwhile. The
  Qwen3 part goes through ``qwen3_setup.install`` / ``repair`` -- the existing installer, its own lock, disk check,
  manifest, hash lock and load proof -- never a second installer;
* each destination is proved, at the moment of writing, to lie inside its own folder with no link on the way;
* every downloaded file must be the approved bytes (size and SHA-256: ``setup_support.download_file``, which resumes a
  ``.part`` and hashes the whole file before it is accepted); afterwards each unit is hashed again from disk, by
  ``tts.model_assets``, independently of the downloader, and that proof is recorded;
* the spaCy English model is the approved wheel, size- and hash-checked before uv sees it, installed offline from
  that local file with ``--no-index --no-deps --require-hashes`` into the Kokoro environment owned by this copy.
  The unit checks interpreter ownership before fetching and again under the runtime-use lock before installation.
  Its spaCy must be ``>=3.8.0,<3.9.0`` (never changed to fit), and the installed model version is read back afterwards.

Already-verified files are kept, never fetched again. A failure in one component does not stop the others; a cancel
stops everything (each child process is ended with its whole tree). A local engine whose packages were proved not to
load (plan ``engine: broken``) gets nothing downloaded: model files cannot repair packages -- the app's own repair at
launch does. The report names exactly what was completed; the
lifecycle then decides, by a fresh plan and health proof, what actually works.

v0.8.0 Phase 3: OmniVoice (``omnivoice-engine``, ``omnivoice-model``) goes through ``tts.omnivoice_setup`` -- the same
opener and byte budget, its own locks (``setup.lock`` then OmniVoice's ``inference.lock``, no engine running). Its model
files may come only from the URLs of the shipped manifest; since v0.8.2 Phase 5B uv installs its locked packages into
``.venv-engines/omnivoice`` itself. An environment there that uv built and that holds exactly the pinned set is adopted
after a RECORD check and a proof, never downloaded again; a broken one is rebuilt only under repair consent; an earlier
version's engine is moved aside once the new one is proved, never deleted.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Callable, Iterable, Optional

from shared import engine_policy
from shared import optional_setup_protocol as proto
from shared import venv_layout
from tts import model_assets as assets
from tts import optional_setup
from tts import qwen3_runtime as rt
from tts import qwen3_setup
from tts import runtime_support
from tts import setup_support
from tts.optional_setup_lifecycle import AcquisitionReport

#: Free space kept in reserve beyond a Kokoro/Chatterbox/spaCy acquisition's own figures (the Qwen3 installer keeps
#: its own, larger margin, already in the plan's temporary figure).
LOCAL_DISK_MARGIN_BYTES = 256 * 10**6
#: A download reports progress at most every 8 MiB (and when each file ends).
PROGRESS_STEP_BYTES = 8 * 1024 * 1024
PIP_TAIL = 6


class AcquisitionRefused(Exception):
    """Something the consent does not cover was about to happen. Deliberately not an ``OSError``/``ValueError``: the
    downloader retries those, and a refusal must stop at once."""


class AcquisitionError(Exception):
    """One component's acquisition failed; the others may still go ahead."""


# --------------------------------------------------------------------------- #
# What each unit is, and where it may come from
# --------------------------------------------------------------------------- #
def unit_files(unit_id: str) -> Optional[tuple[assets.AssetSet, tuple[str, ...]]]:
    """The pinned files of a Kokoro or Chatterbox unit, or ``None``."""
    if unit_id == "kokoro-model":
        return assets.kokoro_set(), assets.KOKORO_MODEL_NAMES
    if unit_id.startswith("kokoro-voice:"):
        name = assets.kokoro_voice_name(unit_id.split(":", 1)[1])
        return (assets.kokoro_set(), (name,)) if name in assets.KOKORO_FILES else None
    if unit_id == "chatterbox-model":
        return assets.chatterbox_set(), tuple(assets.CHATTERBOX_FILES)
    return None


def expected_source(unit_id: str) -> Optional[str]:
    """The only source this build will acquire *unit_id* from, or ``None`` (not acquirable)."""
    if unit_files(unit_id) is not None:
        files = unit_files(unit_id)[0]
        return optional_setup.hf_source(files.repo, files.revision)
    if unit_id == "spacy-english":
        return assets.spacy_source()
    if unit_id == optional_setup.KOKORO_ENGINE_UNIT:
        return optional_setup.kokoro_engine_source()
    if unit_id == optional_setup.CHATTERBOX_ENGINE_UNIT:
        return optional_setup.chatterbox_engine_source()
    if unit_id == "qwen3-engine":
        return optional_setup.qwen_engine_source()
    if unit_id.startswith("qwen3-model:"):
        key = unit_id.split(":", 1)[1]
        return optional_setup.qwen_model_source(rt.model_spec(key)) if key in rt.MODEL_KEYS else None
    if unit_id == optional_setup.OMNIVOICE_ENGINE_UNIT:
        return optional_setup.omnivoice_engine_source()
    if unit_id == optional_setup.OMNIVOICE_MODEL_UNIT:
        return optional_setup.omnivoice_model_source()
    return None


def unit_ceiling(unit_id: str) -> int:
    """The most a unit shown as of unknown size can fetch: a damaged Qwen3 model at most the whole model again."""
    if unit_id.startswith("qwen3-model:") and unit_id.split(":", 1)[1] in rt.MODEL_KEYS:
        return sum(int(f["size"]) for f in rt.model_spec(unit_id.split(":", 1)[1]).files.values())
    if unit_id == "qwen3-engine":
        from shared import engine_env
        from tts import qwen3_wheels

        try:
            return qwen3_wheels.total_bytes()
        except engine_env.LockUnreadable:
            return 0  # uv fetches the engine's packages itself; an unstated size adds nothing to the app's budget
    return 0


def hub_file_url(files: assets.AssetSet, name: str) -> str:
    return setup_support.HUB_URL.format(repo=files.repo, revision=files.revision, path=name)


class Budget:
    """The most bytes one acquisition may transfer: what the confirmed plan showed. Shared by every opener."""

    def __init__(self, limit: Optional[int]):
        self.limit, self.used = limit, 0

    def check(self, count: int, url: str) -> None:
        if self.limit is not None and self.used + count > self.limit:
            raise AcquisitionRefused(
                f"downloading {url.rsplit('/', 1)[-1]} would fetch more than the {runtime_support.format_bytes(self.limit)} you "
                "confirmed (something changed on disk after the plan was shown). Nothing more was downloaded; run "
                "setup again to see the updated plan.")

    def spend(self, count: int, url: str) -> None:
        self.check(count, url)
        self.used += count


class _Metered:
    """A response whose body is charged to a :class:`Budget` as it is read."""

    def __init__(self, response, budget: Budget, url: str):
        self._response, self._budget, self._url = response, budget, url

    def __getattr__(self, name):
        return getattr(self._response, name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        close = getattr(self._response, "__exit__", None)
        if close is not None:
            return close(*exc)
        self._response.close()
        return False

    def _charged(self, block: bytes) -> bytes:
        self._budget.spend(len(block), self._url)
        return block

    def read(self, *args):
        return self._charged(self._response.read(*args))

    def read1(self, *args):
        reader = getattr(self._response, "read1", None) or self._response.read
        return self._charged(reader(*args))


class ScopedOpener:
    """The only door to the network: a request for any URL outside *allowed* is refused before it is sent, and with a
    *budget* every response is charged to it (its announced length before the body is read, then each block)."""

    def __init__(self, allowed: Iterable[str], base: Optional[Callable] = None, budget: Optional[Budget] = None):
        self.allowed = frozenset(allowed)
        self._base = base
        self.budget = budget
        self.requested: list[str] = []

    def __call__(self, request):
        url = request.full_url
        if url not in self.allowed:
            raise AcquisitionRefused(f"refused to fetch {url}: it is not one of the confirmed files")
        if self.budget is not None:
            self.budget.check(1, url)  # nothing at all is left: not even a request is sent
        self.requested.append(url)
        response = (self._base or setup_support._default_opener)(request)
        if self.budget is None:
            return response
        headers = getattr(response, "headers", None)
        length = headers.get("Content-Length") if headers is not None else None
        try:
            if length is not None:
                self.budget.check(int(length), url)
        except (AcquisitionRefused, ValueError):
            response.close()
            raise
        return _Metered(response, self.budget, url)


def _require_inside(root: Path, folder: Path, path: Path) -> None:
    """The write boundary: *path* lies lexically inside *folder*, and nothing from the repository root down to it is a
    link or junction. Checked immediately before (and after) each write, not once at the start."""
    if not venv_layout.is_within(folder, path):
        raise AcquisitionRefused(f"refused to write {path}: it is outside {folder}")
    unsafe = venv_layout.unsafe_component(root, path)
    if unsafe is not None:
        raise AcquisitionRefused(f"refused to write {path}: {unsafe} is a link or lies outside the app's folder")


def _known(figure: dict) -> int:
    return figure["bytes"] or 0


class _Meter:
    """Byte progress for one unit, reported at most every :data:`PROGRESS_STEP_BYTES`."""

    def __init__(self, emit: Callable[[dict], None], unit: str, total: int):
        self.emit, self.unit, self.total, self.done, self.shown = emit, unit, total, 0, -PROGRESS_STEP_BYTES

    def add(self, count: int, message: str = "") -> None:
        self.done += count
        if self.done - self.shown >= PROGRESS_STEP_BYTES or self.done >= self.total:
            self.shown = self.done
            self.emit({"unit": self.unit, "step": "download", "done": self.done, "total": self.total,
                       "message": message})


# --------------------------------------------------------------------------- #
# The acquirer
# --------------------------------------------------------------------------- #
def _kokoro_version_of(name: str) -> Optional[str]:
    """v0.8.2 Phase 5C: the installed version of *name* in the Kokoro engine's own environment (metadata only)."""
    from shared import kokoro_env

    return kokoro_env.package_version(runtime_support.repo_root(), name)


class RealAcquirer:
    """Fetches the units of a consented plan. Every seam is a parameter, so tests reach no network and no real pip."""

    available = True

    def __init__(self, *, opener: Optional[Callable] = None, runner: Optional[Callable] = None,
                 disk_free: Callable[[Path], int] = setup_support.free_bytes, sleep: Callable[[float], None] = time.sleep,
                 version_of: Callable[[str], Optional[str]] = _kokoro_version_of,
                 qwen_install: Optional[Callable] = None, qwen_repair: Optional[Callable] = None,
                 python: Optional[Path] = None, kokoro_build: Optional[Callable] = None,
                 chatterbox_build: Optional[Callable] = None):
        self.opener, self.runner, self.disk_free, self.sleep = opener, runner, disk_free, sleep
        self.version_of, self.python = version_of, python
        self.kokoro_build = kokoro_build  # tests: a stand-in for shared.kokoro_env.build
        self.chatterbox_build = chatterbox_build  # tests: a stand-in for shared.chatterbox_env.build
        self.qwen_install = qwen_install or qwen3_setup.install
        self.qwen_repair = qwen_repair or qwen3_setup.repair
        self.openers: list[ScopedOpener] = []  # every network door opened, with what it fetched (for the record)
        self.budget: Optional[Budget] = None

    def _opener(self, allowed: Iterable[str]) -> ScopedOpener:
        opener = ScopedOpener(allowed, self.opener, self.budget)
        self.openers.append(opener)
        return opener

    def _run(self, cmd, **kwargs) -> int:
        return (self.runner or setup_support.run_command)(cmd, **kwargs)  # looked up at call time

    # -- the whole plan -------------------------------------------------------------------------------------------
    def acquire(self, plan: dict, consent: proto.Consent, *, progress: Callable[[dict], None],
                cancel_check: Callable[[], bool]) -> AcquisitionReport:
        wanted = list(plan["acquire_units"])
        units = {u["id"]: u for u in plan["units"]}
        # macOS P4C: nothing of an engine this platform does not offer is acquired or repaired, whatever a plan or a
        # consent names; refused before the disk, the network or a process is touched.
        for unit_id in wanted:
            for component in units.get(unit_id, {}).get("components", ()):
                if not engine_policy.component_offered(component):
                    raise AcquisitionRefused(engine_policy.not_offered_message(
                        engine_policy.COMPONENT_ENGINES.get(component, component)))
        root = runtime_support.repo_root()
        if not set(wanted) <= set(consent.units):
            raise AcquisitionRefused("the plan would acquire something the confirmation does not cover")
        for unit_id in wanted:
            source = expected_source(unit_id)
            if source is None or units[unit_id]["source"] != source:
                raise AcquisitionRefused(f"{units[unit_id]['label']} would come from a source this build does not "
                                         "approve for it")

        # The consent's own figures fix the most this acquisition may download (see the module docstring).
        self.budget = Budget(consent.download_bytes + sum(unit_ceiling(u) for u in consent.unknown_units))
        qwen = [u for u in wanted if u.startswith("qwen3-")]
        omni = [u for u in wanted if u.startswith("omnivoice-")]
        needed = _known(plan["totals"]["disk"]) + _known(plan["totals"]["temp"]) + (
            0 if qwen or omni else LOCAL_DISK_MARGIN_BYTES)  # those installers' own margins are in the plan's temp
        free = self.disk_free(root)
        if free < needed:
            return AcquisitionReport(False, (), f"there is not enough free disk space (about {runtime_support.format_bytes(needed)} "
                                                f"is needed and {runtime_support.format_bytes(free)} is free); nothing was downloaded")

        done: list[str] = []
        failures: list[str] = []
        groups = []
        kokoro_order = [optional_setup.KOKORO_ENGINE_UNIT, "spacy-english"]  # the environment first, then its model
        kokoro = sorted((u for u in wanted if u.startswith("kokoro-") or u == "spacy-english"),
                        key=lambda u: kokoro_order.index(u) if u in kokoro_order else len(kokoro_order))
        # v0.8.2 Phase 5D: Chatterbox's environment (its own unit, repaired by reinstalling it), then its model.
        chatterbox = [u for u in (optional_setup.CHATTERBOX_ENGINE_UNIT, "chatterbox-model") if u in wanted]
        for members in (kokoro, chatterbox):
            groups.append(members)
        try:
            if any(groups):
                self._acquire_local(root, groups, units, done, failures, progress, cancel_check)
            if qwen:
                self._acquire_qwen(plan, qwen, units, done, failures, progress, cancel_check)
            if omni:
                self._acquire_omnivoice(plan, omni, units, done, failures, progress, cancel_check)
        except setup_support.SetupCancelled:
            return AcquisitionReport(False, tuple(done), "cancelled")
        complete = not failures and set(done) == set(wanted)
        return AcquisitionReport(complete, tuple(done), "; ".join(failures))

    # -- Kokoro, Chatterbox, spaCy --------------------------------------------------------------------------------
    def _acquire_local(self, root, groups, units, done, failures, progress, cancel_check) -> None:
        try:
            lock = setup_support.InstallLock()
            lock.acquire()
        except (setup_support.SetupError, runtime_support.EngineUnavailable, OSError) as exc:
            failures.append(str(exc))
            return
        try:
            for group in groups:
                for unit_id in group:
                    setup_support._check_cancel(cancel_check)
                    try:
                        if unit_id == optional_setup.KOKORO_ENGINE_UNIT:
                            self._acquire_kokoro_engine(root, progress, cancel_check)
                        elif unit_id == optional_setup.CHATTERBOX_ENGINE_UNIT:
                            self._acquire_chatterbox_engine(root, progress, cancel_check)
                        elif unit_id == "spacy-english":
                            self._acquire_spacy(root, progress, cancel_check)
                        else:
                            self._acquire_files(root, unit_id, progress, cancel_check)
                    except setup_support.SetupCancelled:
                        raise
                    except (AcquisitionError, AcquisitionRefused, setup_support.SetupError, OSError) as exc:
                        failures.append(f"{units[unit_id]['label']}: {exc}")
                        break  # this component stops here; the next one still goes ahead
                    done.append(unit_id)
        finally:
            lock.release()

    def _acquire_files(self, root: Path, unit_id: str, progress, cancel_check) -> None:
        files, names = unit_files(unit_id)
        hub = assets.hf_hub_root()
        folder = assets.snapshot_dir(files)
        states = assets.assess(files, names)
        fetch = [name for name in names if states[name][0] != assets.READY]
        for name in fetch:
            if states[name][0] == assets.UNVERIFIED:  # reached through a link, or unreadable: never written through
                raise AcquisitionError(states[name][1])
        meter = _Meter(progress, unit_id, files.size(fetch))
        opener = self._opener(hub_file_url(files, name) for name in fetch)
        for name in fetch:
            size, sha256 = files.files[name]
            target = folder.joinpath(*name.split("/"))
            _require_inside(root, hub, target)
            setup_support.download_file(hub_file_url(files, name), target, size, sha256, opener=opener,
                                      progress=lambda count, name=name: meter.add(count, f"Downloading {name}"),
                                      cancel_check=cancel_check, sleep=self.sleep)
            _require_inside(root, hub, target)
        progress({"unit": unit_id, "step": "verify", "done": 0, "total": 0, "message": "Checking the files"})
        _require_inside(root, assets.record_dir(), assets.record_path(files))
        assets.record_verified(files, names)  # every file of the unit hashed again from disk, kept files included
        wrong = [detail for state, detail in assets.assess(files, names).values() if state != assets.READY]
        if wrong:
            raise AcquisitionError(f"not the approved files after downloading ({wrong[0]})")

    def _uv_runner(self, root: Path, progress, cancel_check, unit: str, env_dir: Optional[Path] = None):
        """The cache-built engines' runner here (``shared.kokoro_env``, ``shared.chatterbox_env``): each uv command
        contained (Job Object / class-A child), stoppable by the person's Cancel, with uv's own environment
        (``shared.uv_runner``) aimed at the environment being built (*env_dir*; Kokoro's by default)."""
        from shared import kokoro_env, uv_runner

        target = env_dir if env_dir is not None else kokoro_env.env_dir(root)

        def run(command: list, offline: bool) -> tuple[int, list[str]]:
            lines: list[str] = []

            def keep(line: str) -> None:
                lines.append(line)
                del lines[:-200]
                shown = line.strip()
                if shown:
                    progress({"unit": unit, "step": "install", "done": 0, "total": 0, "message": shown[:160]})

            with uv_runner.Operation(root) as operation:
                env = uv_runner.environment(root, operation, offline=offline, env_dir=target)
                code = self._run(list(command), env=env, cwd=root, on_line=keep, cancel_check=cancel_check)
            return code, lines

        return run

    def _acquire_chatterbox_engine(self, root: Path, progress, cancel_check) -> None:
        """v0.8.2 Phase 5D: ``.venv-engines/chatterbox`` built (or repaired) by ``shared.chatterbox_env`` from the
        app's package cache -- online only for what the cache lacks, which this consent covers -- then proved in its
        own interpreter (bounded, cancellable) before its receipt is written. Its model is the next unit."""
        from shared import chatterbox_env
        from tts import optional_setup_health as health

        unit = optional_setup.CHATTERBOX_ENGINE_UNIT
        progress({"unit": unit, "step": "install", "done": 0, "total": 0,
                  "message": "Installing the Chatterbox Turbo voice engine (from the app's package cache when it holds "
                             "it)..."})

        def prove(python: Path) -> tuple:
            ok, why = health.chatterbox_health(root, cancel_check=cancel_check, runner=self.runner, python=python)
            return ok, why, {}

        build = self.chatterbox_build or chatterbox_env.build
        result = build(root, self._uv_runner(root, progress, cancel_check, unit, chatterbox_env.env_dir(root)),
                       prove=prove, ask_download=lambda why: True,  # the confirmed plan named this unit and its download
                       log=lambda message: progress({"unit": unit, "step": "install", "done": 0, "total": 0,
                                                     "message": message}),
                       check_cancel=lambda: setup_support._check_cancel(cancel_check))
        if not result.ok:
            raise AcquisitionError(result.message)

    def _acquire_kokoro_engine(self, root: Path, progress, cancel_check) -> None:
        """v0.8.2 Phase 5C: ``.venv-engines/kokoro`` built (or repaired) by ``shared.kokoro_env`` from the app's
        package cache -- online only for what the cache lacks, which this consent covers -- then proved in its own
        interpreter (bounded, cancellable) before its receipt is written."""
        from shared import bootstrap, kokoro_env
        from tts import optional_setup_health as health

        unit = optional_setup.KOKORO_ENGINE_UNIT
        progress({"unit": unit, "step": "install", "done": 0, "total": 0,
                  "message": "Installing the Kokoro voice engine (from the app's package cache when it holds it)..."})

        def prove(python: Path) -> tuple:
            ok, why = health.kokoro_health(root, cancel_check=cancel_check, runner=self.runner, python=python)
            return ok, why, {}

        build = self.kokoro_build or kokoro_env.build
        result = build(root, self._uv_runner(root, progress, cancel_check, unit), prove=prove,
                       ask_download=lambda why: True,  # the confirmed plan named this unit and its download
                       log=lambda message: progress({"unit": unit, "step": "install", "done": 0, "total": 0,
                                                     "message": message}),
                       check_cancel=lambda: setup_support._check_cancel(cancel_check))
        if not result.ok:
            raise AcquisitionError(result.message)
        bootstrap.record_kokoro_proof(True, "ok")

    def _spacy_python(self, root: Path) -> Path:
        """The exact Kokoro interpreter uv may use, independently of the engine's readiness receipt."""
        from shared import engine_env, kokoro_env, uv_runner

        problem = engine_env.identity_problem(root, kokoro_env.KEY)
        if problem:
            raise AcquisitionError(f"the Kokoro environment cannot receive its English model: {problem}")
        python = kokoro_env.python(root)
        base = uv_runner.managed_python(root)
        if ((self.python is not None and not venv_layout.same_path(self.python, python))
                or venv_layout.unsafe_component(root, python.parent) is not None
                or venv_layout.unsafe_component(root, base) is not None):
            raise AcquisitionError("the Kokoro interpreter must belong to this copy's own environment")
        if venv_layout.is_link(python):
            # uv uses a regular launcher on Windows and a link to the managed Python on POSIX.
            try:
                if sys.platform != "win32" and venv_layout.same_path(python.resolve(strict=True), base.resolve(strict=True)):
                    return python
            except (OSError, RuntimeError):
                pass
            raise AcquisitionError("the Kokoro interpreter link must lead to this copy's managed Python")
        return python

    def _acquire_spacy(self, root: Path, progress, cancel_check) -> None:
        problem = assets.spacy_problem(self.version_of)
        if problem:
            raise AcquisitionError(problem)
        installed = self.version_of(assets.SPACY_ENGLISH)
        if installed == assets.SPACY_ENGLISH_VERSION:
            return  # already there (installed meanwhile, or with the Kokoro environment from the kept wheel)
        if installed is not None:
            raise AcquisitionError(f"spaCy English model {installed} is installed; it is not replaced automatically")
        from shared import engine_lease, kokoro_env, uv_runner

        # v0.8.2 Phase 5C: into the Kokoro engine's own environment, by uv (that environment has no pip).
        self._spacy_python(root)
        exchange = proto.exchange_root(root)
        staging = exchange / "downloads"
        # A verified wheel kept from an earlier install (a rebuilt .venv lost only the installed package) is reused:
        # nothing is downloaded for it.
        kept = assets.kept_spacy_wheel()
        wheel = kept if kept is not None else staging / assets.SPACY_WHEEL_NAME
        if kept is None:
            _require_inside(root, exchange, wheel)
            meter = _Meter(progress, "spacy-english", assets.SPACY_WHEEL_SIZE)
            setup_support.download_file(assets.SPACY_WHEEL_URL, wheel, assets.SPACY_WHEEL_SIZE,
                                      assets.SPACY_WHEEL_SHA256, opener=self._opener([assets.SPACY_WHEEL_URL]),
                                      progress=lambda count: meter.add(count, "Downloading the spaCy English model"),
                                      cancel_check=cancel_check, sleep=self.sleep)
            _require_inside(root, exchange, wheel)
        requirement = staging / "spacy-english-requirement.txt"
        tail: list[str] = []

        def keep(line: str) -> None:
            tail.append(line)
            del tail[:-40]

        progress({"unit": "spacy-english", "step": "install", "done": 0, "total": 0,
                  "message": "Installing the spaCy English model"})
        # v0.8.2 Phase 5D (correcting 5C): installing into the Kokoro environment changes it, so it holds the Kokoro
        # runtime-use lock as a build does -- refused while a Kokoro worker runs, and no worker starts meanwhile. Not
        # nested: the engine's own unit (``kokoro_env.build``) took and released it before this unit began.
        try:
            runtime = kokoro_env.hold_runtime_lock(root)
        except engine_lease.Refused as exc:
            raise AcquisitionError(str(exc)) from None
        try:
            python = self._spacy_python(root)
            _require_inside(root, exchange, requirement)
            staging.mkdir(parents=True, exist_ok=True)  # a kept wheel may have left no staging folder yet
            _require_inside(root, exchange, requirement)
            runtime_support.remove_entry(requirement)
            # uv reads only this verified local file, with the hash enforced a second time.
            requirement.write_text(assets.spacy_requirement_line(wheel), encoding="utf-8")
            with uv_runner.Operation(root) as operation:
                code = self._run(uv_runner.pip_install_command(root, python, requirement,
                                                               project=kokoro_env.project_dir(root)),
                                 env=uv_runner.environment(root, operation, offline=True), cwd=staging, on_line=keep,
                                 cancel_check=cancel_check)
        finally:
            runtime.release()
        if code != 0:
            raise AcquisitionError("uv could not install the approved spaCy English model ("
                                   + " ".join(line.strip() for line in tail[-PIP_TAIL:] if line.strip()) + ")")
        after = self.version_of(assets.SPACY_ENGLISH)
        if after != assets.SPACY_ENGLISH_VERSION:
            raise AcquisitionError(f"after installing, the spaCy English model reports version {after}, not "
                                   f"{assets.SPACY_ENGLISH_VERSION}")
        problem = assets.spacy_problem(self.version_of)
        if problem:
            raise AcquisitionError(problem)
        try:
            runtime_support.remove_entry(requirement)
        except OSError:
            pass
        if kept is None:
            # Kept beside the other models (12.8 MB) so a rebuilt .venv gets it back offline; best effort only.
            store = assets.spacy_store_dir()
            try:
                store.mkdir(parents=True, exist_ok=True)
                if venv_layout.unsafe_component(root, store / assets.SPACY_WHEEL_NAME) is None:
                    os.replace(wheel, store / assets.SPACY_WHEEL_NAME)
            except OSError:
                pass
            try:
                runtime_support.remove_entry(wheel)  # whatever could not be kept is given back
            except OSError:
                pass

    # -- Qwen3, through its own installer -------------------------------------------------------------------------
    def _acquire_qwen(self, plan, qwen, units, done, failures, progress, cancel_check) -> None:
        scopes = {c["id"]: c["consent_scope"] for c in plan["components"] if c["selected"]}
        served = {c for unit_id in qwen for c in units[unit_id]["components"]}
        keys = {scope: [proto.QWEN3_MODEL_KEYS[c] for c in (proto.QWEN3_CUSTOMVOICE, proto.QWEN3_BASE)
                        if c in served and scopes.get(c) == scope]
                for scope in (proto.SCOPE_REPAIR, proto.SCOPE_INSTALL)}
        allowed = [setup_support.hub_url(rt.model_spec(key), name) for key in rt.MODEL_KEYS
                   for name in rt.model_spec(key).files if key in keys[proto.SCOPE_REPAIR] + keys[proto.SCOPE_INSTALL]]
        engine = "qwen3-engine" in qwen  # only an engine unit in the consent lets the installer touch the engine
        opener = self._opener(allowed)  # model files only: uv fetches the engine's locked packages itself
        last = {"message": None, "done": -PROGRESS_STEP_BYTES}

        def report(update: qwen3_setup.Progress) -> None:
            if update.message != last["message"] or update.done_bytes - last["done"] >= PROGRESS_STEP_BYTES:
                last.update(message=update.message, done=update.done_bytes)
                progress({"unit": "qwen3", "step": update.step, "done": update.done_bytes,
                          "total": update.total_bytes, "message": update.message[:200]})

        ok_keys: list[str] = []
        for scope, run in ((proto.SCOPE_REPAIR, self.qwen_repair), (proto.SCOPE_INSTALL, self.qwen_install)):
            if not keys[scope]:
                continue
            setup_support._check_cancel(cancel_check)
            result = run(keys[scope], progress=report, cancel_check=cancel_check, opener=opener, runner=self.runner,
                         disk_free=self.disk_free, sleep=self.sleep, allow_environment=engine)
            if result.cancelled:
                raise setup_support.SetupCancelled()
            if not result.ok:
                failures.append(f"Qwen3 voices: {result.message}")
                continue
            ok_keys.extend(keys[scope])
        for unit_id in qwen:
            if unit_id == "qwen3-engine":
                if ok_keys:
                    done.append(unit_id)
            elif unit_id.split(":", 1)[1] in ok_keys:
                done.append(unit_id)

    # -- OmniVoice, through tts.omnivoice_setup (v0.8.0 Phase 3; uv since v0.8.2 Phase 5B) ------------------------
    def _acquire_omnivoice(self, plan, wanted, units, done, failures, progress, cancel_check) -> None:
        """Adopt, install or repair the engine at ``.venv-engines/omnivoice`` and fetch the model -- exactly what the
        plan (made moments ago in this same worker, and covered by the spent consent) said -- then prove the engine and
        only then record it ready; an earlier engine is retired only after that.

        The engine's current state must still be the one planned (adopt or install = missing, repair = damaged;
        ``omnivoice_runtime.assess_install``), and a repair needs repair consent; otherwise nothing is changed. uv
        fetches the engine's locked packages itself (the opener serves the model files only). A proof that shows the
        engine broken is recorded so the next plan offers a repair; any other failure keeps everything as it is
        (verified model files included, so a retry fetches nothing twice)."""
        from tts import omnivoice_runtime as ov
        from tts import omnivoice_setup as ovs

        label = proto.LABELS[proto.OMNIVOICE]
        entry = next((c for c in plan["components"] if c["id"] == proto.OMNIVOICE), {})
        scope = entry.get("consent_scope")
        engine_unit, model_unit = optional_setup.OMNIVOICE_ENGINE_UNIT, optional_setup.OMNIVOICE_MODEL_UNIT
        try:
            lock = ovs.InstallLock()
            lock.acquire()
        except (ovs.OmniVoiceSetupError, ov.OmniVoiceUnavailable, runtime_support.EngineUnavailable, OSError) as exc:
            failures.append(f"{label}: {exc}")
            return
        mode = None
        try:
            assessment = ov.assess_install()
            mode = ovs.engine_mode(assessment)
            if engine_unit in wanted:
                planned = units[engine_unit]
                expected_state = {ovs.MODE_ADOPT: proto.MISSING, ovs.MODE_INSTALL: proto.MISSING,
                                  ovs.MODE_REPAIR: proto.DAMAGED}.get(mode)
                adopting = planned["disk"]["bytes"] == 0  # an adoption writes no environment; a build always does
                if expected_state != planned["state"] or (mode == ovs.MODE_ADOPT) != adopting:
                    raise AcquisitionRefused("the OmniVoice environment changed after the plan was shown; nothing was "
                                             "changed. Run setup again to see the updated plan")
                if mode == ovs.MODE_REPAIR and scope != proto.SCOPE_REPAIR:
                    raise AcquisitionRefused("rebuilding the OmniVoice environment needs a repair, confirmed on its own")
            elif assessment.state != ov.ENGINE_READY:
                raise AcquisitionRefused("the OmniVoice engine is not ready and was not part of this confirmation")
            if engine_unit in wanted and mode in (ovs.MODE_INSTALL, ovs.MODE_REPAIR):
                # If the engine cannot be built here (this copy is too deep, or its uv or project is not ready), say so
                # before anything is fetched.
                blocked = ovs.build_problem()
                if blocked:
                    raise ovs.OmniVoiceSetupError(blocked)
            allowed = [ov.model_url(name) for name in ov.model_spec()["files"]] if model_unit in wanted else []
            opener = self._opener(allowed)  # model files only: uv fetches the engine's locked packages itself
            if model_unit in wanted:
                ovs.acquire_model(opener=opener, progress=progress, cancel_check=cancel_check,
                                  allow_replace=scope == proto.SCOPE_REPAIR, sleep=self.sleep)
                done.append(model_unit)
            if engine_unit in wanted and mode in (ovs.MODE_INSTALL, ovs.MODE_REPAIR):
                ovs.build_engine(runner=self._run, progress=progress, cancel_check=cancel_check)
            elif engine_unit in wanted and mode == ovs.MODE_ADOPT:
                ovs.adopt_engine(progress=progress)
            if not ov.model_recorded():
                raise ovs.OmniVoiceSetupError("the OmniVoice model is not verified, so the engine cannot be checked")
            # The engine unit proves the new engine before it is the one in use; a model alone is proved with the
            # engine already in use (which is not changed or re-recorded).
            folder = ov.engine_venv_dir() if engine_unit in wanted else ov.venv_dir()
            try:
                probe = ovs.prove(runner=self._run, progress=progress, cancel_check=cancel_check, folder=folder)
            except ovs.ProofFailed as exc:
                # An engine the proof shows broken -- the new one, or the one in use that its receipt still called
                # ready -- is recorded as such, so the next plan offers its repair.
                if ovs.speaks_against_environment(exc):
                    if engine_unit in wanted:
                        ovs.record_rejected(str(exc), built=mode != ovs.MODE_ADOPT)
                    else:
                        ov.reject_ready_engine(str(exc))
                raise
            if engine_unit in wanted:
                ovs.record_proved(ov.ORIGIN_ADOPTED if mode == ovs.MODE_ADOPT else ov.ORIGIN_INSTALLED, probe)
                done.append(engine_unit)
            # The earlier engines are retired only here -- the new one is proved and recorded, still under the install
            # lock -- and are moved, whole, to set-aside, never deleted. Failing to move one undoes nothing: it is not
            # used either way, and it is said.
            if ov.is_canonical() and ov.assess_engine().state == ov.ENGINE_READY:
                ovs.retire_nested(progress)
                ovs.discard_wheels()
            try:
                retired = ovs.retire_legacy()
            except (ovs.OmniVoiceSetupError, ov.OmniVoiceUnavailable, OSError) as exc:
                progress({"unit": engine_unit, "step": "install", "done": 0, "total": 0, "message": str(exc)[:400]})
            else:
                if retired is not None:
                    progress({"unit": engine_unit, "step": "install", "done": 0, "total": 0,
                              "message": "The earlier OmniVoice environment (.venv-omnivoice) is no longer used; it "
                                         f"was kept at {runtime_support.shown_path(retired)}"})
        except setup_support.SetupCancelled:
            raise
        except (ovs.OmniVoiceSetupError, ov.OmniVoiceUnavailable, AcquisitionRefused, setup_support.SetupError,
                runtime_support.EngineUnavailable, OSError) as exc:
            failures.append(f"{label}: {exc}")
        finally:
            lock.release()
