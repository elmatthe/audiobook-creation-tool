"""Closing the real application on macOS while a tool is really working (v0.9.0 D-90-1-R1, E1's native counterpart).

The disposable application, its inputs, what it leaves behind and the judgement of it are ``test_close_during_work.py``'s;
this module is what macOS needs of its own: how the application is owned, how it is closed and how its processes are
found.

* **The application** is the real ``launcher.main()`` in its own session, with its own containment (guardian and
  lifeline). Its standard input is a pipe held by the test: if the test process goes away, the application ends.
* **The close** is one of the application's two real entry points, both bound to the same handler. ``plain`` and
  ``forced`` run the command the red close button runs (the window's ``WM_DELETE_WINDOW`` protocol), asked for from
  inside the process, as the macOS shutdown journeys do. The *quit* tests have macOS itself deliver an application Quit
  from outside (``NSRunningApplication.terminate``, no Accessibility grant), which arrives as the menu's Quit and Cmd+Q
  do. Neither is a person's click: this is not physical GUI acceptance.
* **The observer** finds what the application started by evidence of ownership, never by name: a token of this run in the
  environment the kernel recorded for the process (inherited by every descendant, whatever session, group or parent it
  ends up with), or, for a process whose environment macOS does not show (an Apple platform binary), having been seen as
  the child or group member of an owned process while that process was alive. Each is identified by process id **and**
  kernel start time, and only such an identity is ever signalled.
* **Not covered:** a process that both hides its environment and loses its parent between two looks (0.1 s apart). ACT's
  FFmpeg is not an Apple platform binary, so the token finds it however it is orphaned.

The real-application tests start a real window, so they are never part of routine verification: they run in a gate full run
or through the qualification scenario ``macos-close-during-work`` (GATE.md), which only the gate grants their effects.
"""

from __future__ import annotations

import ctypes
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

import routine_effects
import test_close_during_work as shared_close
from act.runtime.process import ownership as child_ownership

NATIVE = "native macOS only (D-90-1-R1): the POSIX close-during-work observer"
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason=NATIVE)

ACT_EFFECTS = {
    "test_closing_the_mac_app_during_real_work_exits_cleanly_reaps_ffmpeg_and_publishes_nothing": ("native-desktop",
                                                                                                   "real-app-launch"),
    "test_a_quit_delivered_by_macos_during_real_work_closes_as_cleanly": ("native-desktop", "real-app-launch"),
    "test_with_the_mac_apps_stops_and_containment_bypassed_the_observer_finds_the_ffmpeg_left_behind": ("native-desktop",
                                                                                                        "real-app-launch"),
}

#: The environment name that carries a run's ownership token.
MARKER = "ACT_CLOSE_OBSERVER"
FFMPEG_IMAGE = "ffmpeg"
#: ``proc_pidinfo`` flavour and the size of ``struct proc_bsdinfo``.
_PROC_PIDTBSDINFO, _BSDINFO_SIZE = 3, 136


# --------------------------------------------------------------------------- the observer


def _libproc():
    return ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)


def _parent_and_group(pid: int) -> tuple[int, int] | None:
    """``(ppid, pgid)`` from ``struct proc_bsdinfo``, or None for a process that is gone or not this account's."""
    buffer = ctypes.create_string_buffer(_BSDINFO_SIZE)
    if _libproc().proc_pidinfo(int(pid), _PROC_PIDTBSDINFO, ctypes.c_uint64(0), buffer, _BSDINFO_SIZE) != _BSDINFO_SIZE:
        return None
    word = lambda offset: int.from_bytes(buffer.raw[offset:offset + 4], sys.byteorder)
    return word(16), word(100)


def _image(pid: int) -> str:
    buffer = ctypes.create_string_buffer(4096)
    return Path(os.fsdecode(buffer.value)).name.lower() if _libproc().proc_pidpath(int(pid), buffer, 4096) > 0 else ""


def alive(pid: int, created) -> bool:
    """Whether exactly that process (id and kernel start time) is still running: a reused id is another process, and one
    that has exited but is not yet reaped is not running."""
    return child_ownership.process_start_time(pid) == tuple(created) and not child_ownership._has_exited(pid)


class Observer:
    """Every process of one disposable application, by evidence of ownership (module docstring)."""

    def __init__(self, token: str) -> None:
        self.marker = f"{MARKER}={token}".encode("ascii")
        self.owned: set[tuple[int, tuple]] = set()
        self.problems: list[str] = []

    def adopt(self, pid: int) -> None:
        start = child_ownership.process_start_time(pid)
        if start is not None:
            self.owned.add((pid, start))

    def look(self) -> list[dict]:
        """The owned processes running now, as ``{"pid", "created", "image", "parent", "group"}``."""
        from act.runtime.process import guardian as child_guardian

        pids = child_guardian._all_pids()
        if not pids:
            self.problems.append("the system's process list could not be read")
        table = {}
        for pid in pids:
            if pid == os.getpid():
                continue
            start = child_ownership.process_start_time(pid)
            relation = _parent_and_group(pid)
            if start is not None and relation is not None:
                table[pid] = (start, *relation)
        found = {pid for pid, (start, _parent, _group) in table.items() if (pid, start) in self.owned}
        found |= {pid for pid in table if pid not in found and self.marker in child_guardian._environment(pid)}
        while True:  # the children and group members of what is owned and running now
            more = {pid for pid, (_start, parent, group) in table.items()
                    if pid not in found and (parent in found or group in found)}
            if not more:
                break
            found |= more
        members = []
        for pid in sorted(found):
            start, parent, group = table[pid]
            self.owned.add((pid, start))
            if alive(pid, start):
                members.append({"pid": pid, "created": list(start), "image": _image(pid), "parent": parent, "group": group})
        return members

    def end_owned(self, proc: subprocess.Popen | None, bound: float = shared_close.CLEANUP_BOUND_S) -> dict:
        """SIGKILL every owned process, each only while it is still the identity recorded, until none is running or *bound*
        runs out. Never raises: the facts are the result."""
        facts = {"terminated": False, "held": 0, "not_ended": [], "active_after": None, "seconds": 0.0}
        began = time.monotonic()
        try:
            held = self.look()
            facts["held"] = len(held)
            members = held
            while members and time.monotonic() - began < bound:
                for item in members:
                    child_ownership.signal_if_same(item["pid"], tuple(item["created"]), signal.SIGKILL)
                if proc is not None:
                    proc.poll()  # reap the application itself
                time.sleep(0.05)
                members = self.look()
            if proc is not None:
                proc.wait(timeout=max(1.0, bound - (time.monotonic() - began)))
            facts["not_ended"] = [item["pid"] for item in held if alive(item["pid"], item["created"])]
            facts["active_after"] = len(members)
            facts["terminated"] = True
        except Exception as exc:  # noqa: BLE001 - cleanup reports; it never hides the test's own result
            facts["error"] = f"{type(exc).__name__}: {exc}"
        facts["seconds"] = round(time.monotonic() - began, 3)
        return facts


# --------------------------------------------------------------------------- the close


def quit_from_macos(pid: int) -> str:
    """Have macOS ask exactly the process *pid* to quit, as its Dock or application menu does. Empty when it was sent."""
    script = ("ObjC.import('AppKit'); var app = $.NSRunningApplication.runningApplicationWithProcessIdentifier(%d); "
              "app.isNil() ? 'not an application' : String(app.terminate)" % pid)
    done = subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", script], capture_output=True, text=True,
                          timeout=20)
    said = done.stdout.strip()
    return "" if done.returncode == 0 and said == "true" else f"macOS did not send the Quit: {said} {done.stderr.strip()}"


def close_mac_app_during_work(work: Path, tool: str, inputs: list, *, arm: str, how: str = "window") -> tuple:
    """Start the disposable application, let it work, close it, and read the result. *arm* is ``plain``, ``forced`` or
    ``stops-bypassed`` (the control); *how* is ``window`` (the red button's command) or ``quit`` (macOS's Quit).
    Returns ``(facts, observer)``."""
    routine_effects.require("real-app-launch", "test_macos_close_during_work starts the real application in a child")
    work.mkdir(parents=True, exist_ok=True)
    (work / "tmp").mkdir()
    facts = shared_close.Closed(tool=tool, arm=arm)
    config = work / "config.json"
    request = work / "close.request"
    config.write_text(json.dumps({"work": str(work), "source_root": str(shared_close.SOURCE_ROOT), "repo": str(shared_close.REPO_ROOT),
                                  "tool": tool, "inputs": inputs, "arm": arm, "lifeline": True, "note_close_handler": True,
                                  "close_request": str(request)}), encoding="utf-8")
    token = uuid.uuid4().hex
    env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME")}
    env.update({"TMPDIR": str(work / "tmp"), "PYTHONDONTWRITEBYTECODE": "1", MARKER: token})
    observer = Observer(token)
    with open(work / "stdout.txt", "wb") as out, open(work / "stderr.txt", "wb") as err:
        proc = subprocess.Popen([sys.executable, "-I", "-B", "-c", shared_close._CHILD, str(config)], cwd=str(work),
                                env=env, stdin=subprocess.PIPE, stdout=out, stderr=err, start_new_session=True)
    first_seen: dict = {}
    last_seen: dict = {}
    try:
        observer.adopt(proc.pid)
        status = work / "status.jsonl"
        deadline = time.monotonic() + shared_close.WORK_BOUND_S
        ready = False
        while time.monotonic() < deadline and proc.poll() is None:
            events = shared_close._events(status)
            states = [event["state"] for event in events if event["phase"] == "state"]
            if any(event["phase"] in ("dialog", "watch-ended") for event in events) or \
                    (states and states[-1] not in ("IDLE", "RUNNING", None)):
                break  # a dialog, a broken drive, or the run already over: the close could not land during the work
            members = observer.look()
            now = time.monotonic()
            running = {(item["pid"], tuple(item["created"])) for item in members if item["image"] == FFMPEG_IMAGE}
            for key in running:
                first_seen.setdefault(key, now)
                last_seen[key] = now
            if states and states[-1] == "RUNNING" and \
                    any(now - first_seen[key] >= shared_close.LONG_ENCODE_S for key in running):
                ready = True
                break
            time.sleep(0.1)
        facts.ffmpeg_seen = [{"pid": pid, "created": list(created), "worked_s": round(last_seen[(pid, created)] - seen, 2)}
                             for (pid, created), seen in first_seen.items()]
        if not ready:
            facts.problem = ("the application never reached real work: " +
                             json.dumps(shared_close._events(status)[-6:]) + f" (exit {proc.poll()})")
            return facts, observer
        closed_at = time.monotonic()
        if how == "quit":
            facts.problem = quit_from_macos(proc.pid)
            if facts.problem:
                return facts, observer
        else:
            request.write_text(how, encoding="utf-8")
        try:
            facts.exit_code = proc.wait(timeout=shared_close.EXIT_BOUND_S)
            facts.exit_seconds = round(time.monotonic() - closed_at, 3)
        except subprocess.TimeoutExpired:
            facts.problem = f"the application did not exit within {shared_close.EXIT_BOUND_S} s of the close"
            return facts, observer
        grace_end = time.monotonic() + shared_close.SURVIVOR_GRACE_S
        while True:
            members = observer.look()
            if not members or time.monotonic() >= grace_end:
                break
            time.sleep(0.05)
        facts.survivors = members
        facts.ffmpeg_alive_after = [item for item in facts.ffmpeg_seen if alive(item["pid"], item["created"])]
    finally:
        facts.cleanup = observer.end_owned(proc)
        proc.stdin.close()
        facts.reading_problems = observer.problems[:3]
        shared_close.read_results(facts, work, tool)
    return facts, observer


def mac_closing_problems(facts) -> list[str]:
    """Everything a clean close during work must show (the shared judgement), and that the application's own close
    handler is what closed it."""
    problems = shared_close.closing_problems(facts)
    if not facts.problem and not [event for event in facts.events if event["phase"] == "close-handler"]:
        problems.append("the application's own close handler never ran")
    return problems


def _evidence(facts) -> str:
    return json.dumps(facts.summary(), indent=1, default=str)


# --------------------------------------------------------------------------- the tests


@pytest.fixture(scope="module")
def real_inputs(tmp_path_factory):
    routine_effects.require("real-app-launch", "test_macos_close_during_work starts the real application in a child")
    return shared_close.make_inputs(tmp_path_factory.mktemp("close-inputs"))


@pytest.mark.parametrize("tool, arm", [("converter", "plain"), ("converter", "forced"), ("maker", "plain"),
                                       ("maker", "forced")], ids=lambda value: value)
def test_closing_the_mac_app_during_real_work_exits_cleanly_reaps_ffmpeg_and_publishes_nothing(real_inputs, tmp_path,
                                                                                               tool, arm):
    """ACT.SHARED.CLOSE-DURING-WORK, ACT.CONVERTER.CLOSE-DURING-WORK, ACT.MAKER.CLOSE-DURING-BUILD on macOS: the red
    button's close, plain and with a collection forced onto a worker once ``main()`` has returned."""
    key = shared_close.TOOLS[tool]
    facts, _observer = close_mac_app_during_work(tmp_path / "app", key, real_inputs[key], arm=arm)
    assert mac_closing_problems(facts) == [], _evidence(facts)


@pytest.mark.parametrize("tool", ["converter", "maker"])
def test_a_quit_delivered_by_macos_during_real_work_closes_as_cleanly(real_inputs, tmp_path, tool):
    """The other real entry point, from outside the process: macOS's application Quit (the Dock, the menu, Cmd+Q)."""
    key = shared_close.TOOLS[tool]
    facts, _observer = close_mac_app_during_work(tmp_path / "app", key, real_inputs[key], arm="plain", how="quit")
    assert mac_closing_problems(facts) == [], _evidence(facts)


def test_with_the_mac_apps_stops_and_containment_bypassed_the_observer_finds_the_ffmpeg_left_behind(real_inputs, tmp_path):
    """The bounded control: the application's two stops and, on macOS, its containment are taken away, so the Maker's
    encode survives the application. The observer must find it, by now a child of ``launchd``, before it is ended."""
    key = shared_close.TOOLS["maker"]
    facts, _observer = close_mac_app_during_work(tmp_path / "app", key, real_inputs[key], arm="stops-bypassed")
    assert shared_close.control_problems(facts, image=FFMPEG_IMAGE, running=alive) == [], _evidence(facts)
    assert [item["parent"] for item in facts.survivors if item["image"] == FFMPEG_IMAGE] == [1], _evidence(facts)


_ORPHANING_PARENT = r'''
import subprocess, sys, time
from pathlib import Path
quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
python = subprocess.Popen([sys.executable, "-I", "-B", "-c", "import time; time.sleep(60)"], **quiet)
apple = subprocess.Popen(["/bin/sleep", "60"], **quiet)
Path(sys.argv[1]).write_text(f"{python.pid} {apple.pid}", encoding="ascii")
while not Path(sys.argv[2]).exists():
    time.sleep(0.02)
'''


def test_the_mac_observer_keeps_hold_of_orphans_that_left_their_parents_group_and_ends_only_those(tmp_path):
    """The observer's own control, routine (no application starts). A parent starts two children in sessions of their own,
    one of them an Apple platform binary whose environment macOS hides, and exits. Its process group is then empty, so a
    group check would report nothing left; the observer still holds both, by identity, and ends them. A process it does
    not own, started beside them, is left running."""
    pids_file, go = tmp_path / "pids", tmp_path / "go"
    token = uuid.uuid4().hex
    observer = Observer(token)
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    bystander = subprocess.Popen([sys.executable, "-I", "-B", "-c", "import time; time.sleep(60)"], **quiet)
    parent = subprocess.Popen([sys.executable, "-I", "-B", "-c", _ORPHANING_PARENT, str(pids_file), str(go)],
                              env={**os.environ, MARKER: token}, **quiet)
    cleanup: dict = {}
    started: list = []  # the children's own identities: ended below even if the observer under test misses them
    try:
        observer.adopt(parent.pid)
        deadline = time.monotonic() + 30
        while not (pids_file.exists() and len(pids_file.read_text(encoding="ascii").split()) == 2):
            assert time.monotonic() < deadline and parent.poll() is None, "the parent never started its children"
            time.sleep(0.02)
        children = [int(pid) for pid in pids_file.read_text(encoding="ascii").split()]
        started = [(pid, child_ownership.process_start_time(pid)) for pid in children]
        assert _parent_and_group(os.getpid()) == (os.getppid(), os.getpgrp()), "the structure is read correctly"
        while sorted(item["image"] for item in observer.look() if item["pid"] in children)[-1:] != ["sleep"]:
            assert time.monotonic() < deadline, "the children were never both seen"
            time.sleep(0.02)
        go.write_text("go", encoding="ascii")
        assert parent.wait(timeout=30) == 0
        with pytest.raises(ProcessLookupError):
            os.killpg(parent.pid, 0)  # nothing is left in the parent's group
        left = {item["pid"]: item for item in observer.look()}
        assert sorted(left) == sorted(children), (left, children)
        assert all(left[pid]["parent"] == 1 for pid in children), "both were handed to launchd"
        by_token = {item["pid"] for item in Observer(token).look()}
        assert children[0] in by_token and bystander.pid not in by_token, "the token alone finds the orphaned child"
        identity = (children[0], tuple(left[children[0]]["created"]))
        assert alive(*identity) and not alive(identity[0], (identity[1][0], identity[1][1] + 1)), \
            "another start time is another process"
    finally:
        cleanup = observer.end_owned(None)
        spared = bystander.poll() is None
        for pid, start in started:
            child_ownership.signal_if_same(pid, start, signal.SIGKILL)
        for proc in (parent, bystander):
            proc.kill()
            proc.wait(timeout=10)
    assert shared_close.cleanup_confirmed(cleanup) and cleanup["held"] == 2, cleanup
    assert spared, "a process that is not owned was signalled"
