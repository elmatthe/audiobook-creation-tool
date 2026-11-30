"""One real setup action inside an extracted copy of the application (a child of fresh_windows.py). Standard library only: it is
run by the copy's own managed Python before any environment exists, and by the copy's environment afterwards.

    <python> fresh_copy.py --out <folder> --copy <extracted app> --mode install|repair|status|tools|next-start
                           [--offline] [--consent-yes] [--stop-at-base-sync SECONDS]

Every function it calls is the copy's own production code (``bootstrap.run_setup``, ``bootstrap.repair_venv``, the launch path's
functions, the panel's voice readiness, the launcher and its six tools). It refuses unless the code it imported really is the
copy's, and the copy is not this checkout, so nothing here can install into, repair or read the settings of the development
installation.

v0.8.2 Phase 9B-1 (independent finding 9A-01), the uv-era contract:

* ``--offline`` is an offline arm: every non-loopback connection of this process is refused (``common.no_network``), every
  download consent the copy asks for is refused and recorded, and a uv command that does not carry ``--offline`` is never
  started (it is recorded and answered as a failure) -- so neither an accidental fallback nor a consented download can reach
  the network from this process. Proxy variables the parent sets are only one more layer, not the proof.
* ``--consent-yes`` (an online arm only) answers the copy's download question Yes, as a person would, and records it.
* ``--stop-at-base-sync`` stops setup while ITS OWN base ``uv sync`` runs: the copy's production runner (``bootstrap._pip``)
  is wrapped so the intended call is known before it starts (:func:`is_base_sync`); once the registered process is that very
  command and still running, the production stop (``bootstrap.request_setup_stop``) is asked for. No fixed delay: the bound
  is only how long the intended sync may take to appear. What happened -- every uv command seen, the one stopped, whether it
  was running, what the production stop and the runner answered -- is the record the parent judges.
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


def children_of_this_process() -> list[str]:
    """Images of every process below this one, read from Windows' own process list."""
    import ctypes
    import ctypes.wintypes as wt

    class ENTRY(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG),
                    ("dwFlags", wt.DWORD), ("szExeFile", wt.WCHAR * 260)]

    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(ENTRY)]
    k.CloseHandle.argtypes = [wt.HANDLE]
    snapshot = k.CreateToolhelp32Snapshot(2, 0)
    entry = ENTRY()
    entry.dwSize = ctypes.sizeof(ENTRY)
    parents = {}
    more = k.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        parents[int(entry.th32ProcessID)] = (int(entry.th32ParentProcessID), entry.szExeFile)
        more = k.Process32NextW(snapshot, ctypes.byref(entry))
    k.CloseHandle(snapshot)
    mine, grew = {os.getpid()}, True
    found = []
    while grew:
        grew = False
        for pid, (parent, image) in parents.items():
            if parent in mine and pid not in mine:
                mine.add(pid)
                found.append(f"{image} ({pid})")
                grew = True
    return found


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


class RunnerSeam:
    """The copy's production runner (``bootstrap._pip``) wrapped: every uv command it is asked to run is recorded; in an offline
    arm one without ``--offline`` is refused before it starts; with ``stop_bound_s`` the copy's own base sync is stopped through
    the production stop once it is seen running (bounded wait, no fixed delay)."""

    def __init__(self, bootstrap, copy: Path, *, offline: bool, stop_bound_s=None, poll_s: float = 0.005, owned=None) -> None:
        self.bootstrap = bootstrap
        self.copy = Path(copy)
        self.offline = offline
        self.stop_bound_s = stop_bound_s
        self.poll_s = poll_s
        #: ``owned(pid) -> bool``: whether *pid* is a process this setup process started (read from the OS process list).
        self.owned = owned
        self.commands: list = []
        self.refused: list = []
        self.stop: dict = {}
        self._watcher = None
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
        self.commands.append(entry)
        if self.offline and not entry["offline"]:
            self.refused.append(entry)
            log("  [qualification] refused: an offline arm never runs a uv command that may go online.")
            return -1
        intended = (self.stop_bound_s is not None and not self.stop
                    and is_base_sync(command, env, self.copy, self._uv_exe()))
        if not intended:
            return self._real(command, env, log)
        self.stop.update(intended=entry, began=round(time.monotonic(), 3))
        self._watcher = threading.Thread(target=self._watch, args=([str(part) for part in command],), name="fresh-copy-stop",
                                         daemon=True)
        self._watcher.start()
        try:
            result = self._real(command, env, log)
        finally:
            self._done.set()  # the sync is over: a watcher that has not seen it running never will
        self.stop["runner_answered"] = result
        self.stop["runner_stopped_code"] = getattr(self.bootstrap, "PIP_STOPPED", None)
        self._watcher.join(5.0)
        self.stop["watcher_finished"] = not self._watcher.is_alive()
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
                owned = bool(self.owned(proc.pid)) if self.owned is not None else None
                running = proc.poll() is None
                self.stop.update(observed=True, pid=proc.pid, owned_by_setup=owned, running_when_asked=running,
                                 asked_at=round(time.monotonic(), 3))
                self.stop["production_said_running"] = bool(owned and running and self.bootstrap.request_setup_stop())
                self.stop["returned_at"] = round(time.monotonic(), 3)
                return
            time.sleep(self.poll_s)
        self.stop.update(observed=False, timed_out=not self._done.is_set(), ended_unseen=self._done.is_set())


class ConsentSeam:
    """The copy's download question (``bootstrap._ask_download_consent``) answered by the arm: refused in an offline arm, Yes in
    an online arm given ``--consent-yes`` (standing for a person's Yes); every question is recorded either way."""

    def __init__(self, bootstrap, *, answer: bool) -> None:
        self.bootstrap = bootstrap
        self.answer = answer
        self.asked: list = []

    def install(self) -> "ConsentSeam":
        self.bootstrap._ask_download_consent = self._ask
        return self

    def _ask(self, log, why: str) -> bool:
        self.asked.append(str(why)[:200])
        log("  [qualification] download " + ("allowed (the scenario answered Yes)." if self.answer else
                                            "refused: this arm is offline; nothing was downloaded."))
        return self.answer


def readiness_published(bootstrap) -> dict:
    """What the copy says about its own environment's readiness: the receipt, whether it vouches for the current lock, the
    import proof (each is written only after a complete, proved sync)."""
    receipt = bootstrap.read_receipt()
    return {"receipt": receipt is not None, "current": bool(bootstrap.requirements_are_current()),
            "import_proof": bootstrap.import_proof_path().is_file(),
            "receipt_profile": (receipt or {}).get("profile"),
            "receipt_home": ((receipt or {}).get("interpreter") or {}).get("home")}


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
    try:
        if args.offline and args.consent_yes:
            raise SystemExit("refused: an offline arm is never given download consent")
        if args.offline:
            sys.path.insert(0, str(HERE))
            import common

            common.no_network(network_attempts)
        sys.path.insert(0, str(copy / "scripts"))
        from shared import bootstrap

        if Path(bootstrap.REPO_ROOT).resolve() != copy or copy == CHECKOUT.resolve() or CHECKOUT.resolve() in copy.parents:
            raise SystemExit(f"refused: the code imported belongs to {bootstrap.REPO_ROOT}, not the extracted copy {copy}")
        record["app_root"] = str(bootstrap.REPO_ROOT)
        runner = RunnerSeam(bootstrap, copy, offline=args.offline, stop_bound_s=args.stop_at_base_sync,
                            owned=lambda pid: any(item.endswith(f"({pid})") for item in children_of_this_process())).install()
        consent = None
        if args.offline or args.consent_yes:
            consent = ConsentSeam(bootstrap, answer=bool(args.consent_yes)).install()
        if args.mode in ("install", "repair"):
            steps: list = []
            # What was below this process before setup began (the console host Windows gives a windowless console program) is not
            # something setup started, so it is taken as the baseline.
            before_setup = children_of_this_process()
            record["children_before_setup"] = before_setup
            if args.mode == "install":
                ok, final = bootstrap.run_setup(lambda step, message: steps.append([step, message, round(time.monotonic() - began, 1)]),
                                                bootstrap.LOG)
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
                # Nothing of the stopped setup may outlive it: looked for at once, then until none is left (bounded).
                record["started_by_setup_and_running_when_it_returned"] = [item for item in children_of_this_process()
                                                                           if item not in before_setup]
                deadline = time.monotonic() + 10.0
                left = record["started_by_setup_and_running_when_it_returned"]
                while left and time.monotonic() < deadline:
                    time.sleep(0.2)
                    left = [item for item in children_of_this_process() if item not in before_setup]
                record["started_by_setup_and_still_running"] = left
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
        elif args.mode == "next-start":
            # What the next start of the app decides and repairs before it opens its window, with the functions the launch path
            # itself calls, in its order (bootstrap._launch_with_kokoro_healthcheck): HEADLESS constituents, not the launch. The
            # progress dialogs that path wraps them in (show_repair_dialog) are not shown, and no window is started.
            record["surface"] = "headless: the launch path's constituent functions, not the desktop launch"
            py = bootstrap.venv_python()
            record["runs_on_the_copys_environment"] = Path(sys.executable).resolve().is_relative_to(copy / ".venv")

            def reading() -> dict:
                health = bootstrap.assess_venv_health(require_tk=True)
                present, detail = bootstrap.required_modules_present(py)
                return {"health": [health.state, health.reason], "requirements_current": bool(bootstrap.requirements_are_current()),
                        "modules_present": bool(present), "modules_detail": str(detail)[:200],
                        "readiness": readiness_published(bootstrap)}

            record["before"] = reading()
            reconciled, message = bootstrap.ensure_requirements_current(bootstrap.LOG)
            record.update(reconciled=bool(reconciled), message=str(message)[:400], after=reading())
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
            record.update(ffmpeg_ready=ready, ffmpeg_notice=notice, seconds=round(time.monotonic() - began, 1))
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
