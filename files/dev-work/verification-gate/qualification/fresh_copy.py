"""One real setup action inside an extracted copy of the application (a child of fresh_windows.py). Standard library only: it is
run by the copy's own managed Python before any environment exists, and by the copy's environment afterwards.

    <python> fresh_copy.py --out <folder> --copy <extracted app> --mode install|repair|status|tools|next-start
                           [--offline] [--consent-yes] [--stop-at-base-sync SECONDS]

Every function it calls is the copy's own production code (``bootstrap.run_setup``, ``bootstrap.repair_venv``, the launch path's
functions, the panel's voice readiness, the launcher and its six tools). It refuses unless the code it imported really is the
copy's, and the copy is not this checkout, so nothing here can install into, repair or read the settings of the development
installation.

v0.8.2 Phase 9B-1 (independent finding 9A-01), the uv-era contract, and Phase 9B-1F (the independent re-verification):

* ``--offline`` is an offline arm. Inside this process every non-loopback connection is refused, and so is a loopback one to
  anything but a socket this process itself listens on (``common.no_network(loopback="own")``: a loopback service could
  forward); every download question the copy asks is refused and recorded, and setup's own standing consent
  (``bootstrap.allow_downloads``) is never taken; a uv command that does not carry ``--offline`` is never started; and the
  copy's direct acquisition routes that do not ask -- the portable FFmpeg archive, a package manager's FFmpeg, the sentence
  data -- are refused and recorded (:class:`AcquisitionSeam`). None of this binds a native process (uv, an interpreter it
  starts, a descendant): that needs the per-run egress denial the parent runs this child under (``common.offline_boundary``).
* ``--consent-yes`` (an online arm only) answers the copy's download question Yes, as a person would, and records it.
* ``--stop-at-base-sync`` stops setup while ITS OWN base ``uv sync`` runs. The copy's production runner (``bootstrap._pip``)
  is wrapped so the intended call is known before it starts (:func:`is_base_sync`). The registered ``Popen`` that is that very
  command is observed, its durable identity read through the handle this process holds (:func:`process_identity`: id and
  creation time; the id cannot be reused while the handle is held), and the production stop is asked for THAT operation only
  (``bootstrap.request_setup_stop(only=proc, record=...)``): a process registered in its place is never the one ended. What
  happened is classified by :func:`stop_outcome` from the production stop's own record and the exit status read from the
  observed handle: a stop latch or a ``PIP_STOPPED`` answer alone never proves an interruption. Whether anything setup
  started outlived it is proved by the parent, from the Job Object this child runs in (``common.Scenario.child(job=True)``).
* After setup, the environment it left is classified (:func:`classify_environment`) and the launcher's next route for it is
  derived from the launcher's own inputs (:func:`launcher_route`); ``--mode next-start`` follows that route, as
  ``Setup_and_Run-audiobook-creation-tool.bat`` would: first-run setup, the environment repair, or the launch path's
  reconciliation -- headless constituents, never the desktop launch.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[3]


def process_identity(proc) -> dict | None:
    """``{"pid", "created"}`` of a process this process started, read through the ``Popen``'s own handle: Windows cannot give
    its id to another process while the handle is held, and the creation time tells it from any earlier holder of the id.
    ``None`` when it cannot be read (no handle, not Windows, a failed call): ownership is then unknown, never assumed."""
    handle = getattr(proc, "_handle", None)
    if sys.platform != "win32" or handle is None:
        return None
    import ctypes
    import ctypes.wintypes as wt

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetProcessId.argtypes = [wt.HANDLE]
    k.GetProcessId.restype = wt.DWORD
    k.GetProcessTimes.argtypes = [wt.HANDLE, *([ctypes.POINTER(wt.FILETIME)] * 4)]
    k.GetProcessTimes.restype = wt.BOOL
    try:
        pid = int(k.GetProcessId(int(handle)))
        times = [wt.FILETIME() for _ in range(4)]
        if not pid or not k.GetProcessTimes(int(handle), *(ctypes.byref(item) for item in times)):
            return None
    except (OSError, ValueError, TypeError):
        return None
    return {"pid": pid, "created": (int(times[0].dwHighDateTime) << 32) | int(times[0].dwLowDateTime)}


# --------------------------------------------------------------------------- what a uv command is
def _same_path(first, second) -> bool:
    try:
        return os.path.normcase(os.path.abspath(str(first))) == os.path.normcase(os.path.abspath(str(second)))
    except (TypeError, ValueError):
        return False


def _option(argv: list, name: str):
    for index, item in enumerate(argv[:-1]):
        if item == name:
            return argv[index + 1]
    return None


def is_base_sync(argv, env, copy, uv_exe) -> bool:
    """True only for the copy's own base ``uv sync``: the copy's pinned uv (*uv_exe*), ``sync`` of the copy's own project into
    the copy's own ``.venv``, the whole lock -- never ``uv venv``, a cache command, an engine's project, a targeted reinstall
    or refresh (a repair), or another program."""
    argv = [str(part) for part in (argv or [])]
    if len(argv) < 2 or not _same_path(argv[0], uv_exe) or argv[1] != "sync":
        return False
    if "--locked" not in argv or argv.count("--project") != 1 or not _same_path(_option(argv, "--project") or "", copy):
        return False
    if not _same_path((env or {}).get("UV_PROJECT_ENVIRONMENT", ""), Path(copy) / ".venv"):
        return False
    return not any(flag in argv for flag in ("--reinstall-package", "--refresh-package", "--reinstall", "--refresh"))


def summary(argv, env) -> dict:
    """What the record keeps of one uv command: its program's name, its subcommand, its project and whether it was offline."""
    argv = [str(part) for part in (argv or [])]
    return {"program": Path(argv[0]).name if argv else "", "program_path": argv[0] if argv else "",
            "subcommand": argv[1] if len(argv) > 1 else "",
            "project": _option(argv, "--project"), "environment": (env or {}).get("UV_PROJECT_ENVIRONMENT"),
            "offline": "--offline" in argv or (env or {}).get("UV_OFFLINE") == "1"}


#: :func:`stop_outcome`'s one answer that proves the interruption; every other answer names why it is not proved.
TERMINATED = "terminated"
#: What the production stop's record says ending the tree did, when it did end it (``bootstrap._end_owned_pip``).
_TREE_ENDED = "taskkill ended the tree"


def stop_outcome(stop: dict) -> str:
    """What the stop of the observed base sync established, from the record alone (v0.8.2 Phase 9B-1F). One of:

    ``unobserved`` (the sync was never seen registered and running), ``ownership-unknown`` (its identity could not be read,
    or the identity read after it ended is not the one seen), ``ended-before-stop`` (it had exited when seen), ``not-delivered``
    (the production stop was not asked, raised, or found nothing registered), ``changed-registration`` (another process was
    registered by the time it was asked: nothing was ended), ``exited-independently`` (it ended on its own at the request
    boundary: the production stop found it exited, or taskkill found no such process), ``termination-failed`` (ending the tree
    reported a failure and the fallback kill was not needed or did not work), ``termination-unconfirmed`` (no exit status was
    read from its handle), ``completed`` (it exited 0: the sync finished, nothing was interrupted), ``not-reported-stopped``
    (the runner did not answer ``PIP_STOPPED``), or :data:`TERMINATED`: the observed operation, by its own identity, was
    ended by that request and setup's runner reported it stopped."""
    if not isinstance(stop, dict) or not stop.get("observed"):
        return "unobserved"
    if stop.get("owned_by_setup") is not True:
        return "ownership-unknown"
    if stop.get("running_when_seen") is not True:
        return "ended-before-stop"
    production = stop.get("production") if isinstance(stop.get("production"), dict) else {}
    if stop.get("requested") is not True or "error" in production or production.get("registered") is not True:
        return "not-delivered"
    if production.get("same") is not True:
        return "changed-registration"
    end = str(production.get("end") or "")
    if production.get("running") is not True or end.startswith(("taskkill found no such process", "already exited")):
        return "exited-independently"
    if not (end.startswith(_TREE_ENDED) or end.endswith("; killed")):
        return "termination-failed"
    if not stop.get("identity") or stop.get("identity_after") != stop.get("identity"):
        return "ownership-unknown"
    code = stop.get("exit_code")
    if type(code) is not int:
        return "termination-unconfirmed"
    if code == 0:
        return "completed"
    if stop.get("runner_stopped_code") is None or stop.get("runner_answered") != stop.get("runner_stopped_code"):
        return "not-reported-stopped"
    return TERMINATED


class RunnerSeam:
    """The copy's production runner (``bootstrap._pip``) wrapped: every uv command it is asked to run is recorded, with whether
    it is the copy's base sync and what it answered; in an offline arm one without ``--offline`` is refused before it starts;
    with ``stop_bound_s`` the copy's own base sync is observed and stopped through the production stop scoped to it (bounded
    wait, no fixed delay; see the module docstring)."""

    def __init__(self, bootstrap, copy: Path, *, offline: bool, stop_bound_s=None, poll_s: float = 0.005, identity=None,
                 events=None) -> None:
        self.bootstrap = bootstrap
        self.copy = Path(copy)
        self.offline = offline
        self.stop_bound_s = stop_bound_s
        self.poll_s = poll_s
        #: ``identity(proc) -> {"pid", "created"} | None`` (:func:`process_identity`; a stand-in in the routine tests).
        self.identity = identity or process_identity
        #: Commands and download questions in the order they happened (shared with :class:`ConsentSeam`).
        self.events = events if events is not None else []
        self.commands: list = []
        self.refused: list = []
        self.stop: dict = {}
        self._watcher = None
        self._observed = None
        self._done = threading.Event()
        self._real = None

    def install(self) -> "RunnerSeam":
        self._real = self.bootstrap._pip
        self.bootstrap._pip = self._pip
        return self

    def _uv_exe(self) -> Path:
        from shared import uv_runner

        return uv_runner.uv_exe(self.copy)

    def _pip(self, command, env, log):
        entry = summary(command, env)
        entry["base_sync"] = is_base_sync(command, env, self.copy, self._uv_exe())
        self.commands.append(entry)
        self.events.append({"uv": entry})
        if self.offline and not entry["offline"]:
            self.refused.append(entry)
            entry.update(refused=True, answer=-1)
            log("  [qualification] refused: an offline arm never runs a uv command that may go online.")
            return -1
        intended = self.stop_bound_s is not None and not self.stop and entry["base_sync"]
        if not intended:
            entry["answer"] = self._real(command, env, log)
            return entry["answer"]
        self.stop.update(intended=entry, began=round(time.monotonic(), 3))
        self._watcher = threading.Thread(target=self._watch, args=([str(part) for part in command],), name="fresh-copy-stop",
                                         daemon=True)
        self._watcher.start()
        try:
            result = self._real(command, env, log)
        finally:
            self._done.set()  # the sync is over: a watcher that has not seen it running never will
        entry["answer"] = result
        self.stop["runner_answered"] = result
        self.stop["runner_stopped_code"] = getattr(self.bootstrap, "PIP_STOPPED", None)
        self._watcher.join(5.0)
        self.stop["watcher_finished"] = not self._watcher.is_alive()
        observed = self._observed
        if observed is not None:
            # Read from the observed operation's own handle, which the runner waited on: its exit status, and its identity
            # again, so the status is known to be that process's.
            self.stop["exit_code"] = observed.returncode if observed.returncode is not None else observed.poll()
            self.stop["identity_after"] = self.identity(observed)
        self.stop["outcome"] = stop_outcome(self.stop)
        return result

    def _watch(self, command: list) -> None:
        deadline = time.monotonic() + float(self.stop_bound_s)
        while time.monotonic() < deadline and not self._done.is_set():
            lock = getattr(self.bootstrap, "_PIP_LOCK", None)
            if lock is not None:
                with lock:
                    proc = self.bootstrap._RUNNING_PIP
            else:
                proc = self.bootstrap._RUNNING_PIP
            if proc is not None and [str(part) for part in getattr(proc, "args", None) or []] == command:
                self._observe_and_stop(proc)
                return
            time.sleep(self.poll_s)
        self.stop.update(observed=False, timed_out=not self._done.is_set(), ended_unseen=self._done.is_set())

    def _observe_and_stop(self, proc) -> None:
        """Hold the one observed ``Popen``, read its identity, and ask the production stop to end exactly that operation."""
        self._observed = proc
        seen = self.identity(proc)
        running = proc.poll() is None
        owned = isinstance(seen, dict) and seen.get("pid") == getattr(proc, "pid", None)
        self.stop.update(observed=True, pid=getattr(proc, "pid", None), identity=seen, owned_by_setup=owned,
                         running_when_seen=running, asked_at=round(time.monotonic(), 3))
        if not (owned and running):
            self.stop["requested"] = False
            return
        facts: dict = {}
        try:
            said = self.bootstrap.request_setup_stop(only=proc, record=facts)
        except TypeError as exc:  # a copy whose production stop cannot be scoped to one operation: nothing is asked
            self.stop.update(requested=False, production={"error": f"the production stop cannot be scoped to one operation ({exc})"})
            return
        except Exception as exc:  # noqa: BLE001 - recorded; the outcome is then not-delivered
            self.stop.update(requested=False, production={"error": f"{type(exc).__name__}: {exc}"})
            return
        self.stop.update(requested=True, production_said_running=bool(said), production=dict(facts),
                         returned_at=round(time.monotonic(), 3))


class ConsentSeam:
    """The copy's download question (``bootstrap._ask_download_consent``) answered by the arm: refused in an offline arm, Yes in
    an online arm given ``--consent-yes`` (standing for a person's Yes); every question is recorded either way. An offline arm
    also never takes setup's own standing consent (``bootstrap.allow_downloads``, set by ``run_setup``): each attempt to set
    it is recorded and has no effect."""

    def __init__(self, bootstrap, *, answer: bool, events=None) -> None:
        self.bootstrap = bootstrap
        self.answer = answer
        self.asked: list = []
        self.standing_refused: list = []
        self.events = events if events is not None else []

    def install(self) -> "ConsentSeam":
        self.bootstrap._ask_download_consent = self._ask
        if not self.answer:
            self.bootstrap.allow_downloads = lambda allowed: self.standing_refused.append(allowed)
            if hasattr(self.bootstrap, "_DOWNLOAD_ALLOWED"):
                self.bootstrap._DOWNLOAD_ALLOWED = False
        return self

    def _ask(self, log, why: str) -> bool:
        self.asked.append(str(why)[:200])
        self.events.append({"consent": str(why)[:200], "answer": self.answer})
        log("  [qualification] download " + ("allowed (the scenario answered Yes)." if self.answer else
                                            "refused: this arm is offline; nothing was downloaded."))
        return self.answer


class AcquisitionSeam:
    """An offline arm's refusal of the copy's direct acquisition routes, which do not ask the download question: the portable
    FFmpeg archive (``ffmpeg_portable.download_archive``, and the Mac's ``_mac_open``), a package manager's FFmpeg install
    (``bootstrap._install_ffmpeg``) and the sentence data (``nltk_store.download``). Each is refused before it could open a
    connection, answered as that route's own failure, and recorded."""

    def __init__(self, bootstrap) -> None:
        self.bootstrap = bootstrap
        self.refused: list = []

    def install(self) -> "AcquisitionSeam":
        from shared import ffmpeg_portable, nltk_store

        def refused(route: str):
            self.refused.append(route)
            return f"this qualification arm is offline: {route} was refused before any connection"

        ffmpeg_portable.download_archive = lambda log=None, **_kw: (refused("the portable FFmpeg download"), None)[1]

        def mac_open(url):
            raise PermissionError(refused("the macOS FFmpeg download"))

        def sentence_data(*_args, **_kw):
            raise nltk_store.SentenceDataError(refused("the sentence-data download"))

        ffmpeg_portable._mac_open = mac_open
        nltk_store.download = sentence_data
        self.bootstrap._install_ffmpeg = lambda log: (refused("the package-manager FFmpeg install"), False)[1]
        return self


def readiness_published(bootstrap) -> dict:
    """What the copy says about its own environment's readiness: the receipt, whether it vouches for the current lock, the
    import proof (each is written only after a complete, proved sync)."""
    receipt = bootstrap.read_receipt()
    return {"receipt": receipt is not None, "current": bool(bootstrap.requirements_are_current()),
            "import_proof": bootstrap.import_proof_path().is_file(),
            "receipt_profile": (receipt or {}).get("profile"),
            "receipt_home": ((receipt or {}).get("interpreter") or {}).get("home")}


#: The states a setup can leave the environment in (:func:`classify_environment`).
ENVIRONMENT_STATES = ("absent", "nonrunnable", "missing-packages", "unproved-files", "ready")
#: What Setup_and_Run-audiobook-creation-tool.bat does next (:func:`launcher_route`).
ROUTES = ("first-run", "repair", "launch-only")


def classify_environment(facts: dict) -> str:
    """The environment a setup left, from what was observed of it: ``absent`` (no ``.venv``), ``nonrunnable`` (its interpreter
    is missing or does not run with ``ssl``), ``missing-packages`` (it runs, the required packages are not all there),
    ``unproved-files`` (the packages are there, the receipt, its currency or the import proof is not), or ``ready`` (all of
    it). File presence alone, or imports that happen to work, are never ``ready``."""
    if not facts.get("venv"):
        return "absent"
    if not facts.get("python") or facts.get("runs") is not True:
        return "nonrunnable"
    if facts.get("modules_present") is not True:
        return "missing-packages"
    readiness = facts.get("readiness") if isinstance(facts.get("readiness"), dict) else {}
    proved = all(readiness.get(key) is True for key in ("receipt", "current", "import_proof"))
    return "ready" if proved else "unproved-files"


def launcher_route(python_exists: bool, venv_check) -> str:
    """What ``Setup_and_Run-audiobook-creation-tool.bat`` does next, from its own two inputs: no ``.venv\\Scripts\\python.exe``
    is a first run (stage 0, then ``bootstrap.py``); a ``--venv-check`` that does not answer 0 -- the interpreter failing to
    start included -- is a repair (``--repair-venv`` on the app's own Python); 0 is the launch path (``--launch-only``)."""
    if not python_exists:
        return "first-run"
    return "launch-only" if venv_check == 0 else "repair"


def environment_facts(bootstrap) -> dict:
    """What the environment is now, by the production checks the launcher and the launch path use."""
    venv, python = Path(bootstrap.VENV_DIR), Path(bootstrap.venv_python())
    facts: dict = {"venv": os.path.lexists(venv), "python": python.is_file()}
    facts["runs"] = bool(bootstrap.venv_is_valid()) if facts["python"] else False
    if facts["python"]:
        health = bootstrap.assess_venv_health(require_tk=True)
        facts["health"] = [health.state, health.reason]
        facts["venv_check"] = bootstrap._venv_check()
    else:
        facts["health"], facts["venv_check"] = None, None
    present, detail = bootstrap.required_modules_present(python) if facts["runs"] else (False, "the interpreter does not run")
    facts.update(modules_present=bool(present), modules_detail=str(detail)[:200], readiness=readiness_published(bootstrap))
    facts["state"] = classify_environment(facts)
    facts["route"] = launcher_route(facts["python"], facts["venv_check"])
    return facts


def engine_state(copy: Path) -> dict:
    """Each optional engine of this platform, from the engine registry: its environment, any earlier version's environment,
    and what its own receipt check says (``shared.engine_env.receipt_problem``)."""
    from shared import engine_env
    from tts.engines import registry

    state = {}
    for definition in registry.DEFINITIONS:
        if definition.placement != registry.PLACEMENT_ENGINE or sys.platform not in definition.platforms:
            continue
        state[definition.key] = {
            "environment": os.path.lexists(copy.joinpath(*definition.environment.split("/"))),
            "earlier": {folder: os.path.lexists(copy.joinpath(*folder.split("/"))) for folder in definition.legacy_environments},
            "receipt_problem": engine_env.receipt_problem(copy, definition.key)}
    return state


def offline_authority() -> dict:
    """What this process was given of the network, as recorded for the parent's judgement: the proxy settings it inherited."""
    return {key: os.environ.get(key) for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--copy", required=True, type=Path)
    parser.add_argument("--mode", required=True, choices=("install", "repair", "status", "tools", "next-start"))
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--consent-yes", action="store_true")
    parser.add_argument("--stop-at-base-sync", type=float, default=None)
    args = parser.parse_args()
    copy = args.copy.resolve()
    record: dict = {"mode": args.mode, "python": sys.executable, "version": sys.version.split()[0], "copy": str(copy),
                    "offline": args.offline}
    began = time.monotonic()
    network_attempts: list = []
    events: list = []
    try:
        if args.offline and args.consent_yes:
            raise SystemExit("refused: an offline arm is never given download consent")
        if args.offline:
            sys.path.insert(0, str(HERE))
            import common

            common.no_network(network_attempts, loopback="own")
            record["authority"] = offline_authority()
        sys.path.insert(0, str(copy / "scripts"))
        from shared import bootstrap

        if Path(bootstrap.REPO_ROOT).resolve() != copy or copy == CHECKOUT.resolve() or CHECKOUT.resolve() in copy.parents:
            raise SystemExit(f"refused: the code imported belongs to {bootstrap.REPO_ROOT}, not the extracted copy {copy}")
        record["app_root"] = str(bootstrap.REPO_ROOT)
        runner = RunnerSeam(bootstrap, copy, offline=args.offline, stop_bound_s=args.stop_at_base_sync, events=events).install()
        consent = None
        if args.offline or args.consent_yes:
            consent = ConsentSeam(bootstrap, answer=bool(args.consent_yes), events=events).install()
        acquisition = AcquisitionSeam(bootstrap).install() if args.offline else None

        def progress(steps: list):
            return lambda step, message: steps.append([step, message, round(time.monotonic() - began, 1)])

        if args.mode in ("install", "repair"):
            steps: list = []
            if args.mode == "install":
                ok, final = bootstrap.run_setup(progress(steps), bootstrap.LOG)
            else:
                ok, final = bootstrap.repair_venv(bootstrap.LOG, headless=True)
            returned = time.monotonic()
            record.update(ok=bool(ok), final=str(final), steps=steps, seconds=round(returned - began, 1),
                          readiness=readiness_published(bootstrap))
            if args.stop_at_base_sync is not None:
                stop = dict(runner.stop)
                for key in ("began", "asked_at", "returned_at"):
                    if key in stop:
                        stop[key] = round(stop[key] - began, 2)
                record["stop"] = stop
                record["stopped_message"] = bootstrap.SETUP_STOPPED_MESSAGE
                # What setup started and whether any of it outlived this process is proved by the parent, from the Job Object
                # this child runs in (common.owned_tree): never by reading the machine's process list.
            record["environment"] = environment_facts(bootstrap)
            bootstrap.LOG.close()
        elif args.mode == "status":
            if not args.offline:
                raise SystemExit("refused: the status check is an offline arm")
            record["venv_python"] = Path(sys.executable).resolve().is_relative_to(copy / ".venv")
            imports = {}
            for name in [*bootstrap.REQUIRED_IMPORTS, "tkinter"]:
                try:
                    __import__(name)
                    imports[name] = True
                except Exception as exc:  # noqa: BLE001 - recorded
                    imports[name] = f"{type(exc).__name__}: {exc}"[:160]
            record["imports"] = imports
            record["readiness"] = readiness_published(bootstrap)
            from shared import ffmpeg_utils, nltk_store, uv_runner

            record["ffmpeg_verified"] = bool(ffmpeg_utils.verified_ffmpeg())
            record["ffmpeg"] = ffmpeg_utils.ffmpeg_path() and str(ffmpeg_utils.ffmpeg_path())
            record["sentence_data_problem"] = nltk_store.problem(copy)
            cache = uv_runner.cache_dir(copy)
            record["repair_cache"] = {"path": str(cache), "exists": cache.is_dir(), "link": os.path.islink(cache)
                                      or bool(getattr(cache, "is_junction", lambda: False)())}
            from tts import epub2tts_gui, voice_install, voice_registry

            # Each voice's own answer, asked the way the TTS panel asks it before a run (``epub2tts_gui.voice_readiness`` with the
            # panel's own seams): is it usable here, and if not, would the panel offer Install & Continue for it.
            seams = {"qwen3": epub2tts_gui.qwen3_status, "omnivoice": epub2tts_gui.omnivoice_status,
                     "chatterbox": epub2tts_gui.chatterbox_status, "local_assets": epub2tts_gui._default_local_assets}
            voices: dict = {}
            for entry in voice_registry.VOICES:
                if entry.backend == "edge":
                    voices[f"edge:{entry.voice_id}"] = {"usable": True, "reason": "", "offered": None}
                    continue
                try:
                    usable, reason = epub2tts_gui.voice_readiness(entry, **seams)
                    offered = voice_install.installable(entry.backend, entry.voice_id, reason)
                except Exception as exc:  # noqa: BLE001 - recorded, and it fails the check that reads it
                    usable, reason, offered = None, f"{type(exc).__name__}: {exc}", None
                voices[f"{entry.backend}:{entry.voice_id}"] = {"usable": usable, "reason": str(reason)[:240], "offered": offered}
            record["voices"] = voices
            record["voice_counts"] = {backend: sum(1 for key in voices if key.startswith(backend + ":"))
                                      for backend in voice_registry.BACKENDS}
            record["engines"] = engine_state(copy)
            models = copy / "files" / "runtime-data" / "models"
            record["model_files"] = sum(1 for item in models.rglob("*") if item.is_file()) if models.is_dir() else 0
            record["environment"] = environment_facts(bootstrap)
        elif args.mode == "next-start":
            # What the next start of the app does before it opens its window, as the launcher routes it (launcher_route):
            # first-run setup, the environment repair, or the launch path's reconciliation (in the launch path's order,
            # bootstrap._launch_with_kokoro_healthcheck) -- HEADLESS constituents, not the launch. The progress dialogs those
            # paths wrap them in (show_repair_dialog, the first-run window) are not shown, and no window is started.
            record["surface"] = "headless: the launcher's route by its production functions, not the desktop launch"
            record["runs_on_the_copys_environment"] = Path(sys.executable).resolve().is_relative_to(copy / ".venv")

            def reading() -> dict:
                py = Path(bootstrap.venv_python())
                health = bootstrap.assess_venv_health(require_tk=True)
                present, detail = bootstrap.required_modules_present(py) if py.is_file() else (False, "no interpreter")
                return {"health": [health.state, health.reason], "requirements_current": bool(bootstrap.requirements_are_current()),
                        "modules_present": bool(present), "modules_detail": str(detail)[:200],
                        "readiness": readiness_published(bootstrap)}

            record["environment_before"] = environment_facts(bootstrap)
            record["route"] = route = record["environment_before"]["route"]
            record["before"] = reading()
            steps = []
            if route == "first-run":
                reconciled, message = bootstrap.run_setup(progress(steps), bootstrap.LOG, headless=True)
            elif route == "repair":
                reconciled, message = bootstrap.repair_venv(bootstrap.LOG, headless=True)
            else:
                reconciled, message = bootstrap.ensure_requirements_current(bootstrap.LOG)
            record.update(reconciled=bool(reconciled), message=str(message)[:400], steps=steps, after=reading())
            py = Path(bootstrap.venv_python())
            if record["after"]["modules_present"]:
                proved, proof_detail, version = bootstrap.prove_required_imports(py)
                record["imports_proved"] = [proved, str(proof_detail)[:200], str(version)]
            else:
                record["imports_proved"] = [False, "not attempted: required packages are missing", ""]
            from shared import ffmpeg_health

            pair = ffmpeg_health.ensure_ready(bootstrap.LOG)
            if pair is not None:
                ready, notice = True, ""
            else:
                repaired = bootstrap.repair_ffmpeg(bootstrap.LOG, assessed=True)
                ready, notice = bool(repaired.ready), "" if repaired.ready else str(repaired.notice())[:300]
            record.update(ffmpeg_ready=ready, ffmpeg_notice=notice, seconds=round(time.monotonic() - began, 1),
                          environment_after=environment_facts(bootstrap))
            bootstrap.LOG.close()
        elif args.mode == "tools":
            import tkinter as tk
            from tkinter import messagebox

            import launcher
            from shared import config as shared_config
            from shared import output_paths, paths

            # Before any window: the copy's own settings file, and an output base inside this run's folder, read back from the
            # application's effective configuration. Refused before anything is built if either is not so.
            outputs = (args.out / "outputs").resolve()
            settings_file = Path(paths.SETTINGS_FILE).resolve()
            if not settings_file.is_relative_to(copy):
                raise SystemExit(f"refused: the settings file is {settings_file}, outside the extracted copy")
            shared_config.set_output_base(str(outputs))
            effective = Path(output_paths.resolve_output_base(shared_config.get_effective())).resolve()
            if effective != outputs:
                raise SystemExit(f"refused: the effective output base is {effective}, not {outputs}")
            from shared import subprocess_utils as sp

            reveals: list = []
            sp.reveal_in_file_manager = lambda path, *a, **k: reveals.append(str(path))
            os.startfile = lambda *a, **k: reveals.append(str(a[:1]))
            record.update(settings_file=str(settings_file), output_base=str(effective), reveals=reveals)
            errors, boxes = [], []
            for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel"):
                setattr(messagebox, name, lambda *a, _n=name, **k: boxes.append([_n, *map(str, a)]) or False)
            root = tk.Tk()
            root.report_callback_exception = lambda exc, val, tb: errors.append("".join(traceback.format_exception(exc, val, tb))[-600:])
            app = launcher.LauncherApp(root)
            root.update()
            offered = [spec.key for spec in app._available_tools()]
            visited = []
            for key in offered:
                app.select_tool(key)
                for _ in range(15):
                    root.update()
                    time.sleep(0.02)
                visited.append([key, app.current_key == key])
            record.update(offered=offered, visited=visited, errors=errors, message_boxes=boxes, title=root.title(),
                          geometry=root.winfo_geometry(), output_created=outputs.exists() and any(outputs.rglob("*")))
            root.destroy()
        record["uv_commands"] = runner.commands
        record["uv_refused"] = runner.refused
        record["consent_asked"] = consent.asked if consent is not None else None
        record["standing_consent_refused"] = consent.standing_refused if consent is not None else None
        record["acquisitions_refused"] = acquisition.refused if acquisition is not None else None
        record["events"] = events
        record["finished"] = True
    except SystemExit as exc:
        record["refused"] = str(exc)
    except BaseException:  # noqa: BLE001 - the record is the result
        record["error"] = traceback.format_exc()[-2500:]
    record["network_attempts"] = network_attempts
    record["total_seconds"] = round(time.monotonic() - began, 1)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(json.dumps(record, indent=1, default=str), encoding="utf-8")
    return 0 if record.get("finished") else 1


if __name__ == "__main__":
    import importlib.util as _guard_util  # v0.8.2 Phase 1A-1: never inside routine verification (helpers/routine_context.py)
    _guard_spec = _guard_util.spec_from_file_location("act_gate_routine_context", Path(__file__).resolve().parents[1] / "helpers" / "routine_context.py")
    _guard = _guard_util.module_from_spec(_guard_spec)
    _guard_spec.loader.exec_module(_guard)
    _guard.refuse_under_routine("qualification/fresh_copy.py", "install")
    raise SystemExit(main())
