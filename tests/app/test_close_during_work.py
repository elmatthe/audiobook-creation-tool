"""Closing the real application while a tool is really working (v0.9.0 D-90-1 E1).

The native shutdown journeys (``shutdown.<tool>-close-during-work`` and ``-forced-landing``) closed the real window with
Alt+F4 while a tool worked and read the result from outside the process. This module keeps that proof without the gate's
native-input harness, for the two tools whose work is a long FFmpeg child: the M4B Converter (a split) and the M4B Maker
(a build).

* **The application** is a disposable instance of the real ``launcher.main()`` in its own process, its settings, logs and
  outputs redirected into this test's folder (as ``test_root_lifetime.py`` does). Inside it, the tool is driven through its
  own panel: the file chooser is the one seam, and Convert or Build M4B(s) is pressed by invoking the button itself.
* **The close** is the window manager's: ``WM_CLOSE`` posted to the application's own frame window, which Tk hands to the
  ``WM_DELETE_WINDOW`` protocol, the application's close handler. It is posted only once an ``ffmpeg.exe`` of this
  instance has been working for at least one second and the panel says RUNNING (synchronised on the work itself).
* **The observer** owns the instance: it is started by the application's own containment (``process_containment.spawn``,
  ``require_job=True``): created suspended, placed in a kill-on-close Job Object that allows no breakaway, then resumed.
  Every process the instance starts is therefore a member, whatever happens to its parent, so a child that outlives its
  parent or detaches from its console is still found. Each member is read by a handle proved to be in the job
  (``ProcessJob.capture_members``), and every FFmpeg seen during the work is identified by process id **and** creation
  time, and afterwards proved gone by that identity, not by a process-group or parent query.
* **Afterwards** the application must exit with status 0, within its bound, with no Tcl or interpreter fatal error, no
  owned process left after a 1.5 s grace (a console host's own short tail is reported, not counted), every FFmpeg it ran
  gone by identity, and nothing published under a final name. The forced arm then makes one full garbage collection run on
  a worker thread once ``main()`` has returned, with the closed root in a reference cycle and the module list that could
  hold it emptied, as the journeys' forced arm does: the root must still be held by the application, and the collection
  must make no Tk call.
* **The control** bypasses the application's two stops of a running FFmpeg (the launcher's stop of its media children
  and the supervised step's answer to the close-time Cancel) and must show the observer finding the FFmpeg left behind.
* **Cleanup is guaranteed:** whatever an assertion says, the job is terminated and its accounting polled to zero within a
  bound, and then closed (kill on close).

The tests here are Windows only: the observer is a Windows Job Object. The macOS counterpart, with a POSIX observer, is
``test_macos_close_during_work.py`` (v0.9.0 D-90-1-R1); it shares this module's disposable application, inputs, results
and judgements (``_CHILD``, ``make_inputs``, ``Closed``, ``read_results``, ``closing_problems``, ``control_problems``).
The real-application arms start a real window, so they are never part of routine verification: they run in a gate full run
or through the qualification scenario ``close-during-work`` (GATE.md), which only the gate grants their effects.
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import routine_effects

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows Job Object containment")

#: v0.9.0 D-90-1 E1: the real-application arms start the REAL application window in a child; only a gate full run is
#: granted their effects. The observer's own control below starts no application and is routine.
ACT_EFFECTS = {
    "test_closing_the_app_during_real_work_exits_cleanly_reaps_ffmpeg_and_publishes_nothing": ("native-desktop",
                                                                                               "real-app-launch"),
    "test_with_the_apps_stops_bypassed_the_observer_finds_the_ffmpeg_left_behind": ("native-desktop", "real-app-launch"),
}

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPO_ROOT / "src"
#: How long the instance may take to reach real work, and to exit once closed.
WORK_BOUND_S = 120.0
EXIT_BOUND_S = 60.0
#: An FFmpeg must have worked this long before the close, so the close lands in the encode and not between steps: the
#: Maker first measures each track with an FFmpeg decode of about a second (HOME-PC, a 40-minute track), and a close timed
#: on one of those found nothing left to stop.
LONG_ENCODE_S = 3.0
#: What an owned process gets to end after the application has exited before it counts as a survivor (Phase 3 measured:
#: with 5 s an unstopped encode can finish by itself and look stopped).
SURVIVOR_GRACE_S = 1.5
CLEANUP_BOUND_S = 15.0
FFMPEG_IMAGE = "ffmpeg.exe"
CONSOLE_HOST = "conhost.exe"
FATAL_MARKERS = ("Tcl_AsyncDelete", "Fatal Python error", "wrong thread")
TOOLS = {"converter": "m4b_converter", "maker": "m4b_maker"}
OUTPUT_FOLDERS = {"m4b_converter": "M4B-Converter-Outputs", "m4b_maker": "M4B-Maker-Outputs"}
FINAL_SUFFIX = {"m4b_converter": ".mp3", "m4b_maker": ".m4b"}

# The disposable application. Its configuration comes from the JSON file named by its first argument.
_CHILD = r'''
import contextlib, gc, json, os, shutil, sys, threading, time, weakref
from pathlib import Path

config = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
work = Path(config["work"])
status = work / "status.jsonl"


def note(**facts):
    facts["at"] = time.monotonic()
    with open(status, "a", encoding="utf-8") as sink:
        sink.write(json.dumps(facts) + "\n")


if config.get("lifeline"):
    # The macOS observer holds the other end of this process's standard input (Windows uses a kill-on-close Job): if the
    # test process that owns this application goes away, so does the application.
    def owner_gone():
        while os.read(0, 4096):
            pass
        os._exit(70)

    threading.Thread(target=owner_gone, name="owner-lifeline", daemon=True).start()

sys.path.insert(0, config["source_root"])
from act.ui import appearance
from act.media.ffmpeg import health as ffmpeg_health
from act.core import paths
from act.runtime.process import subprocess_utils

runtime = work / "runtime"
(runtime / "logs").mkdir(parents=True)
paths.RESOURCES_DIR, paths.LOGS_DIR, paths.SETTINGS_FILE = runtime, runtime / "logs", runtime / "settings.json"
ffmpeg_health.RESOURCES_DIR = runtime
shutil.copyfile(Path(config["repo"]) / "files" / "runtime-data" / ffmpeg_health.HEALTH_STATE_NAME,
                runtime / ffmpeg_health.HEALTH_STATE_NAME)
(runtime / "settings.json").write_text(json.dumps({"output_base_directory": str(work / "out"),
                                                   "last_tool": config["tool"]}), encoding="utf-8")

import tkinter.messagebox as messagebox


def refused(kind):
    def answer(*args, **kwargs):
        note(phase="dialog", kind=kind, text=[str(arg)[:300] for arg in args])
        return False
    return answer


for kind in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel", "askquestion",
             "askretrycancel"):
    setattr(messagebox, kind, refused(kind))
subprocess_utils.reveal_in_file_manager = lambda target: note(phase="reveal", target=str(target))

import act.app.launcher as launcher

if config["arm"] == "stops-bypassed":
    # The control: both of the application's stops of a running FFmpeg are taken away, so the observer must find it. On
    # macOS the window's containment (its guardian and lifeline) would end it too; on Windows this third line changes
    # nothing, because there is no containment owner there.
    subprocess_utils.stop_media_children = lambda: []
    subprocess_utils.cancellable = lambda *args, **kwargs: contextlib.nullcontext()
    subprocess_utils.enable_containment = lambda log=None: None

if config.get("note_close_handler"):
    real_close = launcher.LauncherApp._on_close

    def noted_close(self):
        note(phase="close-handler")
        return real_close(self)

    launcher.LauncherApp._on_close = noted_close

roots = []
real_app = launcher.LauncherApp


def drive(root, app):
    tool = config["tool"]
    app.select_tool(tool)
    panel = app.containers[tool].winfo_children()[0]
    inputs = tuple(config["inputs"])
    if tool == "m4b_converter":
        panel.importer._choose_files = lambda: inputs
        panel.importer.add_files()
        listed = lambda: panel.importer.list.listbox.size() == len(inputs)
    else:
        panel._choose_files = lambda: inputs
        panel.add_files()
        listed = lambda: panel.track_list.size() == len(inputs)
    root.update_idletasks()
    note(phase="started", pid=os.getpid(), hwnd=int(root.wm_frame(), 16))
    seen = {"state": None, "pressed": False}

    request = Path(config["close_request"]) if config.get("close_request") else None

    def watch():
        try:
            if request is not None and request.exists():
                request.unlink()
                note(phase="close-request")
                # The command the red close button runs: the window's own WM_DELETE_WINDOW protocol.
                root.after(0, lambda: root.tk.call(root.protocol("WM_DELETE_WINDOW")))
                return
            if not seen["pressed"] and listed():
                seen["pressed"] = True
                if tool == "m4b_converter":
                    from act.features.m4b_converter.plan import ConversionMode

                    panel.var_mode.set(ConversionMode.SPLIT.value)
                    panel.btn_convert.invoke()
                else:
                    panel.btn_build.invoke()
                note(phase="pressed")
            jobs = getattr(panel, "jobs", None)
            state = getattr(getattr(jobs, "state", None), "name", None)
            if state != seen["state"]:
                seen["state"] = state
                note(phase="state", state=state)
            root.after(50, watch)
        except Exception as exc:  # the window is going, or the drive broke: either way it is said
            note(phase="watch-ended", error=f"{type(exc).__name__}: {exc}")

    root.after(50, watch)


def app_driven(root):
    roots.append(weakref.ref(root))
    app = real_app(root)
    root.after(200, lambda: drive(root, app))
    return app


launcher.LauncherApp = app_driven
code = launcher.main()
note(phase="main-returned", code=code)
record = {"main_returned": code}
if config["arm"] == "forced":
    # As the journeys' forced arm: the closed root is put in a reference cycle, so that only a collection could free it,
    # and the list that could hold it is emptied, so the application's own holder is all that stands between a
    # collection on a worker and the Tcl_AsyncDelete crash.
    closed = roots[0]()
    closed._reference_cycle = closed
    del closed
    appearance._listeners.clear()
    passes, unraisable = [], []

    def worker():
        me = threading.current_thread()

        def watch(phase, info):
            if phase == "stop" and info["generation"] == 2 and threading.current_thread() is me:
                passes.append(info["collected"])

        previous = sys.unraisablehook

        def hook(info):
            if threading.current_thread() is me:
                unraisable.append(f"{type(info.exc_value).__name__}: {info.exc_value}"[:300])
            previous(info)

        sys.unraisablehook = hook
        gc.callbacks.append(watch)
        began = time.monotonic()
        while not passes and time.monotonic() - began < 20:
            gc.collect()
            if not passes:
                time.sleep(0.02)
        gc.callbacks.remove(watch)
        sys.unraisablehook = previous
        record["forced_seconds"] = round(time.monotonic() - began, 3)

    thread = threading.Thread(target=worker, name="forced-landing", daemon=True)
    thread.start()
    thread.join(30)
    alive = roots[0]() if roots else None
    record.update(full_passes_on_worker=len(passes), unraisable_on_worker=unraisable,
                  root_still_reachable=alive is not None,
                  held_by_application=alive is not None and getattr(launcher, "_ROOT", None) is alive)
    del alive
(work / "record.json").write_text(json.dumps(record), encoding="utf-8")
note(phase="exiting", code=code)
sys.exit(code)
'''


# --------------------------------------------------------------------------- the inputs


def _ffmpeg(*args: str) -> None:
    from act.media.ffmpeg import utils as ffmpeg_utils

    done = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-v", "error", "-y", *args], capture_output=True,
                          text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-800:]


#: Minutes of audio per Converter chapter and per Maker track: enough that each FFmpeg works for several seconds on a fast
#: machine (a 30-minute mono book was split in 2.4 s on HOME-PC, before any FFmpeg had worked a full second).
CHAPTER_MINUTES = 40
TRACK_MINUTES = 40


def make_inputs(folder: Path) -> dict:
    """A two-hour, three-chapter stereo M4B for the Converter and three 40-minute stereo MP3s for the Maker. Real AAC and
    MP3 packets repeated, which is cheap (well under a minute); their exact timing does not matter here (no signal is
    compared), only that each FFmpeg works for several seconds."""
    folder.mkdir(parents=True, exist_ok=True)
    minute_aac, minute_mp3 = folder / "minute.m4a", folder / "minute.mp3"
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=60", "-ac", "2", "-c:a", "aac", "-b:a",
            "128k", str(minute_aac))
    _ffmpeg("-f", "lavfi", "-i", "sine=frequency=660:sample_rate=44100:duration=60", "-ac", "2", "-c:a", "libmp3lame",
            "-b:a", "128k", str(minute_mp3))
    span = CHAPTER_MINUTES * 60000
    meta = folder / "chapters.txt"
    meta.write_text(";FFMETADATA1\ntitle=Close Test Book\nartist=Close Test Author\n" + "".join(
        f"\n[CHAPTER]\nTIMEBASE=1/1000\nSTART={index * span}\nEND={(index + 1) * span}\ntitle=Part {index + 1}\n"
        for index in range(3)), encoding="utf-8")
    book = folder / "Close Test Book.m4b"
    _ffmpeg("-stream_loop", str(3 * CHAPTER_MINUTES - 1), "-i", str(minute_aac), "-i", str(meta), "-map", "0:a",
            "-map_metadata", "1", "-map_chapters", "1", "-c", "copy", str(book))
    tracks = []
    for index in range(3):
        track = folder / f"{index + 1:02d} Track.mp3"
        _ffmpeg("-stream_loop", str(TRACK_MINUTES - 1), "-i", str(minute_mp3), "-c", "copy", str(track))
        tracks.append(track)
    return {"m4b_converter": [str(book)], "m4b_maker": [str(path) for path in tracks]}


# --------------------------------------------------------------------------- the observer

_SYNCHRONIZE, _QUERY_LIMITED = 0x00100000, 0x1000
_WAIT_TIMEOUT = 0x102
_WM_CLOSE = 0x0010


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    return kernel32


def _identity(kernel32, handle) -> tuple[str, int]:
    """``(image name, creation time)`` of the process behind *handle*."""
    size = wintypes.DWORD(1024)
    buffer = ctypes.create_unicode_buffer(1024)
    image = buffer.value if kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)) else ""
    times = [wintypes.FILETIME() for _ in range(4)]
    created = 0
    if kernel32.GetProcessTimes(handle, *[ctypes.byref(item) for item in times]):
        created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
    return Path(image).name.lower(), created


def read_members(job) -> tuple[list[dict], str]:
    """The job's live members as ``{"pid", "created", "image"}``, each proved a member; the reading's problem, if any."""
    kernel32 = _kernel32()
    reading = job.capture_members()
    members = []
    for pid, handle in reading.members:
        try:
            image, created = _identity(kernel32, handle)
            members.append({"pid": pid, "created": created, "image": image})
        finally:
            kernel32.CloseHandle(handle)
    return members, ("" if reading.complete else reading.problem)


def alive(pid: int, created: int) -> bool:
    """Whether exactly that process (id and creation time) is still running: a reused id is another process."""
    kernel32 = _kernel32()
    handle = kernel32.OpenProcess(_SYNCHRONIZE | _QUERY_LIMITED, False, pid)
    if not handle:
        return False
    try:
        return kernel32.WaitForSingleObject(handle, 0) == _WAIT_TIMEOUT and _identity(kernel32, handle)[1] == created
    finally:
        kernel32.CloseHandle(handle)


def end_owned(job, bound: float = CLEANUP_BOUND_S) -> dict:
    """Terminate the job and prove, within *bound*, that every member it held has ended -- each by its own handle, held
    from before the termination: the job's accounting reads 0 while a terminated process is still ending (measured on
    HOME-PC, v0.8.2 Phase 8) -- and that the job's own accounting then counts no live member. Then close it (kill on
    close). Never raises: the facts are the result."""
    kernel32 = _kernel32()
    facts = {"terminated": False, "held": 0, "not_ended": [], "active_after": None, "seconds": 0.0}
    began = time.monotonic()
    held: list = []
    try:
        reading = job.capture_members()
        held = list(reading.members)
        facts["held"] = len(held)
        if not reading.complete:
            facts["reading_problem"] = reading.problem
        facts["terminated"] = job.terminate()
        for pid, handle in held:
            remaining = max(0, int((bound - (time.monotonic() - began)) * 1000))
            if kernel32.WaitForSingleObject(handle, remaining) != 0:
                facts["not_ended"].append(pid)
        while time.monotonic() - began < bound:
            active, _total = job.accounting()
            facts["active_after"] = active
            if active == 0:
                break
            time.sleep(0.05)
    except Exception as exc:  # noqa: BLE001 - cleanup reports; it never hides the test's own result
        facts["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        for _pid, handle in held:
            kernel32.CloseHandle(handle)
        job.close()
    facts["seconds"] = round(time.monotonic() - began, 3)
    return facts


def cleanup_confirmed(facts: dict) -> bool:
    return bool(facts.get("terminated")) and not facts.get("not_ended") and facts.get("active_after") == 0 \
        and not facts.get("error")


def _events(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@dataclass
class Closed:
    """What one close of the real application left, read from outside it."""

    tool: str
    arm: str
    events: list = field(default_factory=list)
    exit_code: int | None = None
    exit_seconds: float | None = None
    stderr: str = ""
    ffmpeg_seen: list = field(default_factory=list)  # {"pid", "created", "worked_s"} seen during the work
    survivors: list = field(default_factory=list)  # owned processes alive after the grace (console hosts excluded)
    console_tail: list = field(default_factory=list)
    ffmpeg_alive_after: list = field(default_factory=list)  # FFmpeg identities still running after the grace
    reading_problems: list = field(default_factory=list)
    finals: list = field(default_factory=list)  # outputs under a final name
    temporaries: list = field(default_factory=list)  # anything else left in the output folder (reported)
    record: dict | None = None
    cleanup: dict = field(default_factory=dict)
    problem: str = ""  # why the close could not even be performed

    def summary(self) -> dict:
        return {key: value for key, value in self.__dict__.items() if key != "stderr"} | {"stderr_tail": self.stderr[-600:]}


def close_during_work(work: Path, tool: str, inputs: list, *, arm: str) -> Closed:
    """Start the disposable application under the observer's job, let it work, close its window, and read the result.
    *arm* is ``plain``, ``forced`` or ``stops-bypassed`` (the control)."""
    from act.runtime.process import job as process_containment

    work.mkdir(parents=True, exist_ok=True)
    facts = Closed(tool=tool, arm=arm)
    config = work / "config.json"
    config.write_text(json.dumps({"work": str(work), "source_root": str(SOURCE_ROOT), "repo": str(REPO_ROOT), "tool": tool,
                                  "inputs": inputs, "arm": arm}), encoding="utf-8")
    env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME")}
    env.update(TEMP=str(work), TMP=str(work), APPDATA=str(work / "appdata"), LOCALAPPDATA=str(work / "localappdata"),
               PYTHONDONTWRITEBYTECODE="1")
    with open(work / "stdout.txt", "wb") as out, open(work / "stderr.txt", "wb") as err:
        proc = process_containment.spawn([sys.executable, "-I", "-B", "-c", _CHILD, str(config)], require_job=True,
                                         cwd=str(work), env=env, stdout=out, stderr=err)
    job = proc.act_job
    first_seen: dict = {}
    last_seen: dict = {}
    try:
        status = work / "status.jsonl"
        deadline = time.monotonic() + WORK_BOUND_S
        ready = False
        while time.monotonic() < deadline and proc.poll() is None:
            events = _events(status)
            states = [event["state"] for event in events if event["phase"] == "state"]
            if any(event["phase"] in ("dialog", "watch-ended") for event in events) or \
                    (states and states[-1] not in ("IDLE", "RUNNING", None)):
                break  # a dialog, a broken drive, or the run already over: the close could not land during the work
            members, problem = read_members(job)
            if problem:
                facts.reading_problems.append(problem)
            now = time.monotonic()
            running = {(item["pid"], item["created"]) for item in members if item["image"] == FFMPEG_IMAGE}
            for key in running:
                first_seen.setdefault(key, now)
                last_seen[key] = now
            if states and states[-1] == "RUNNING" and any(now - first_seen[key] >= LONG_ENCODE_S for key in running):
                ready = True
                break
            time.sleep(0.1)
        facts.ffmpeg_seen = [{"pid": pid, "created": created, "worked_s": round(last_seen[(pid, created)] - seen, 2)}
                             for (pid, created), seen in first_seen.items()]
        started = next((event for event in _events(status) if event["phase"] == "started"), None)
        if not ready or started is None:
            facts.problem = ("the application never reached real work: " +
                             json.dumps(_events(status)[-6:]) + f" (exit {proc.poll()})")
            return facts
        closed_at = time.monotonic()
        if not ctypes.WinDLL("user32", use_last_error=True).PostMessageW(wintypes.HWND(started["hwnd"]), _WM_CLOSE, 0, 0):
            facts.problem = f"WM_CLOSE could not be posted (error {ctypes.get_last_error()})"
            return facts
        try:
            facts.exit_code = proc.wait(timeout=EXIT_BOUND_S)
            facts.exit_seconds = round(time.monotonic() - closed_at, 3)
        except subprocess.TimeoutExpired:
            facts.problem = f"the application did not exit within {EXIT_BOUND_S} s of the close"
            return facts
        grace_end = time.monotonic() + SURVIVOR_GRACE_S
        while True:
            members, problem = read_members(job)
            owned = [item for item in members if item["image"] != CONSOLE_HOST]
            if not owned or time.monotonic() >= grace_end:
                break
            time.sleep(0.05)
        if problem:
            facts.reading_problems.append(problem)
        facts.survivors = owned
        facts.console_tail = [item for item in members if item["image"] == CONSOLE_HOST]
        facts.ffmpeg_alive_after = [item for item in facts.ffmpeg_seen if alive(item["pid"], item["created"])]
    finally:
        facts.cleanup = end_owned(job)
        read_results(facts, work, tool)
    return facts


def read_results(facts: Closed, work: Path, tool: str) -> None:
    """What the application left in its own folder, read once it is gone; kept beside it as ``facts.json``."""
    facts.events = _events(work / "status.jsonl")
    facts.stderr = (work / "stderr.txt").read_text(encoding="utf-8", errors="replace") \
        if (work / "stderr.txt").is_file() else ""
    record = work / "record.json"
    facts.record = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None
    outputs = work / "out" / OUTPUT_FOLDERS[tool]
    for path in sorted(outputs.rglob("*")) if outputs.exists() else []:
        if not path.is_file():
            continue
        relative = path.relative_to(outputs).as_posix()
        final = path.suffix.lower() == FINAL_SUFFIX[tool] and ".work" not in path.parts and \
            not path.name.startswith(".act-tmp-")
        (facts.finals if final else facts.temporaries).append(relative)
    (work / "facts.json").write_text(json.dumps(facts.summary(), indent=1, default=str), encoding="utf-8")


def closing_problems(facts: Closed) -> list[str]:
    """Everything a clean close during work must show; empty when it did."""
    problems = [facts.problem] if facts.problem else []
    if facts.problem:
        return problems
    if not facts.ffmpeg_seen:
        problems.append("no FFmpeg of this instance was ever seen working")
    if facts.exit_code != 0:
        problems.append(f"exit status {facts.exit_code!r} ({(facts.exit_code or 0) & 0xFFFFFFFF:#x}), not 0")
    fatal = [marker for marker in FATAL_MARKERS if marker in facts.stderr]
    if fatal:
        problems.append(f"fatal error on the way out: {fatal}")
    if facts.survivors:
        problems.append(f"owned processes outlived the application by {SURVIVOR_GRACE_S} s: {facts.survivors}")
    if facts.ffmpeg_alive_after:
        problems.append(f"an FFmpeg it ran is still running by its identity: {facts.ffmpeg_alive_after}")
    if facts.reading_problems:
        problems.append(f"the job could not be read completely: {facts.reading_problems[:3]}")
    if facts.finals:
        problems.append(f"the interrupted work was published under a final name: {facts.finals}")
    if [event for event in facts.events if event["phase"] in ("dialog", "watch-ended") and event.get("error")] or \
            [event for event in facts.events if event["phase"] == "dialog"]:
        problems.append(f"the drive met a dialog or broke: {[e for e in facts.events if e['phase'] in ('dialog', 'watch-ended')]}")
    if facts.arm == "forced":
        record = facts.record or {}
        if record.get("full_passes_on_worker", 0) < 1:
            problems.append(f"no full collection ran on the worker, so the forced arm proves nothing: {record}")
        if not (record.get("root_still_reachable") and record.get("held_by_application")):
            problems.append(f"the closed root was not held by the application itself: {record}")
        from_tk = [line for line in record.get("unraisable_on_worker", []) if "main thread is not in main loop" in line]
        if from_tk:
            problems.append(f"the forced collection made Tk calls from the worker: {from_tk}")
        if record.get("forced_seconds", 99.0) >= 5.0:
            problems.append(f"the forced collection waited {record.get('forced_seconds')} s (bound 5 s)")
    if not cleanup_confirmed(facts.cleanup):
        problems.append(f"cleanup did not confirm an empty job: {facts.cleanup}")
    return problems


def control_problems(facts: Closed, *, image: str = FFMPEG_IMAGE, running=None) -> list[str]:
    """What the bypassed-stops control must show: the application itself exits cleanly, the observer finds the FFmpeg it
    left running, and the guaranteed cleanup still ends it."""
    if facts.problem:
        return [facts.problem]
    running = running or alive
    problems = []
    if facts.exit_code != 0:
        problems.append(f"the application itself did not exit cleanly: {facts.exit_code!r}")
    if not [item for item in facts.survivors if item["image"] == image]:
        problems.append(f"the observer did not see the FFmpeg left behind: survivors {facts.survivors}")
    if not facts.ffmpeg_alive_after:
        problems.append("no FFmpeg identity was found still running after the grace")
    if not cleanup_confirmed(facts.cleanup) or not facts.cleanup.get("held"):
        problems.append(f"the guaranteed cleanup did not end what was left: {facts.cleanup}")
    gone_after_cleanup = [item for item in facts.ffmpeg_seen if running(item["pid"], item["created"])]
    if gone_after_cleanup:
        problems.append(f"an FFmpeg outlived the cleanup: {gone_after_cleanup}")
    return problems


# --------------------------------------------------------------------------- the tests


@pytest.fixture(scope="module")
def real_inputs(tmp_path_factory):
    routine_effects.require("real-app-launch", "test_close_during_work starts the real application (launcher.main) in a child")
    return make_inputs(tmp_path_factory.mktemp("close-inputs"))


@pytest.mark.parametrize("tool, arm", [("converter", "plain"), ("converter", "forced"), ("maker", "plain"),
                                       ("maker", "forced")], ids=lambda value: value)
def test_closing_the_app_during_real_work_exits_cleanly_reaps_ffmpeg_and_publishes_nothing(real_inputs, tmp_path, tool,
                                                                                           arm):
    """ACT.SHARED.CLOSE-DURING-WORK, ACT.CONVERTER.CLOSE-DURING-WORK, ACT.MAKER.CLOSE-DURING-BUILD (D-90-1 E1)."""
    facts = close_during_work(tmp_path / "app", TOOLS[tool], real_inputs[TOOLS[tool]], arm=arm)
    assert closing_problems(facts) == [], json.dumps(facts.summary(), indent=1, default=str)


def test_with_the_apps_stops_bypassed_the_observer_finds_the_ffmpeg_left_behind(real_inputs, tmp_path):
    """The bounded control of E1: an observer that never finds a survivor would pass every clean close above.

    The Maker only. Its encode reads files and writes to temporary files, so with both of the application's stops taken
    away it keeps encoding after the window and the interpreter are gone (v0.7.2 Phase 3 measured exactly that). The
    Converter's encoder reads its PCM from the application through a pipe, so it reaches end of input and ends when the
    application does, stops or no stops (measured, D-90-1): no survivor can be made there without changing the product."""
    facts = close_during_work(tmp_path / "app", TOOLS["maker"], real_inputs[TOOLS["maker"]], arm="stops-bypassed")
    assert control_problems(facts) == [], json.dumps(facts.summary(), indent=1, default=str)


_ORPHANING_PARENT = r'''
import subprocess, sys
from pathlib import Path
flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
child = subprocess.Popen([sys.executable, "-I", "-B", "-c", "import time; time.sleep(60)"], creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
Path(sys.argv[1]).write_text(str(child.pid), encoding="ascii")
'''


def test_the_observer_finds_an_owned_process_that_outlived_its_detaching_parent_and_ends_it(tmp_path):
    """The observer's own control, routine (no application starts): a parent starts a child detached from its console and
    in a process group of its own, then exits. Nothing that walks the parent's tree or group finds that child any more;
    the observer's job still holds it, identifies it, and its guaranteed cleanup ends it within the bound."""
    from act.runtime.process import job as process_containment

    pid_file = tmp_path / "child.pid"
    proc = process_containment.spawn([sys.executable, "-I", "-B", "-c", _ORPHANING_PARENT, str(pid_file)],
                                     require_job=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    job = proc.act_job
    cleanup: dict = {}
    found: list = []
    try:
        assert proc.wait(timeout=60) == 0, "the parent did not start its child and exit"
        child_pid = int(pid_file.read_text(encoding="ascii"))
        members, problem = read_members(job)
        found = [item for item in members if item["pid"] == child_pid]
        assert len(found) == 1 and found[0]["image"].startswith("python"), (members, problem)
        assert alive(child_pid, found[0]["created"]), "the identity check sees the orphan running"
        assert not alive(child_pid, found[0]["created"] + 1), "another creation time is another process"
    finally:
        cleanup = end_owned(job)
    # The orphan is the venv's python.exe launcher and the interpreter it started: every one of them is held and ended.
    assert cleanup_confirmed(cleanup) and cleanup["held"] >= 1, cleanup
    assert not alive(child_pid, found[0]["created"]), "the cleanup ended it"
