"""Closing the first-run setup window — v0.7.2 Phase 6, ACT72-038 and ACT72-039.

**ACT72-039.** Closing the window during the base install ended the process with no close handler: the pip child that
``bootstrap._pip`` had started with a bare ``Popen`` kept running, owned by nobody, still writing into the app's
environment. Now the running pip is registered, the window asks "Stop setup?" first, and Yes ends exactly that pip and
everything it started (``taskkill /T`` from its own process id, which cannot be reused while its handle is held), no later
step starts, and the window closes once the setup's worker has reported.

**ACT72-038.** After the base install, answering No to "Stop setup?" still cancelled the optional-voice check or
install: the panel's cancel flag was set before the question was asked, and the cancelled outcome then launched the app
and closed the window. Now No leaves the running step alone.

The window is the real one (``run_with_gui``: its widgets, its worker thread, its queue and poll), made a Toplevel of
the suite's one interpreter whose main loop is this test's script, as ``test_setup_log_follow.py`` does. The window's
own close handler is invoked through the protocol command the window registered, which is what the window manager
calls when the X is clicked; the question's answer is supplied by replacing ``messagebox.askyesno``. No OS dialog or
mouse click is driven here. "pip" is a stand-in Python that prints the way pip does and starts a grandchild, so a real
process tree is stopped; nothing is installed. An unrelated Python process started by the test must survive.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import messagebox, ttk  # noqa: E402  (run_with_gui imports this module's functions)

from act.runtime.bootstrap import (  # noqa: E402
    common, processes, base_env, optional_engines, ffmpeg_repair, repair, launch, first_run
)
from act.ui import setup_panel as optional_setup_panel  # noqa: E402
from act.runtime.setup import protocol as proto  # noqa: E402
from act.core import work_area  # noqa: E402

from test_setup_log_follow import (  # noqa: E402,F401  (fixtures are collected by name)
    WAIT,
    descendants,
    native_theme,
    run_as_toplevel,
    settle,
    setup_log,
    tk_root,
)
import source_probe  # noqa: E402

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

#: Says who it really is (the venv's python.exe is a launcher), starts a grandchild that says the same, then prints
#: pip-like lines until it is stopped.
PIP_STANDIN = r"""
import json, os, subprocess, sys, time
from pathlib import Path
barrier, scripts = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
from act.core import work_area
GRANDCHILD = ("import json, os, sys, time; sys.path.insert(0, sys.argv[2]); from act.core import work_area; "
              "from pathlib import Path; p = Path(sys.argv[1]); "
              "p.with_suffix('.new').write_text(json.dumps({'pid': os.getpid(), 'created': work_area._own_creation_time()})); "
              "os.replace(p.with_suffix('.new'), p); time.sleep(300)")
child = subprocess.Popen([sys.executable, "-c", GRANDCHILD, barrier + ".grandchild", scripts])
deadline = time.monotonic() + 60
while not Path(barrier + ".grandchild").exists() and time.monotonic() < deadline:
    time.sleep(0.02)
me = {"pid": os.getpid(), "created": work_area._own_creation_time(),
      "grandchild": json.loads(Path(barrier + ".grandchild").read_text())}
Path(barrier + ".new").write_text(json.dumps(me))
os.replace(barrier + ".new", barrier)
i = 0
while True:
    print(f"Collecting package-{i}==1.0", flush=True)
    i += 1
    time.sleep(0.2)
"""


@pytest.fixture(autouse=True)
def no_leftover_stop():
    """The stop request is the setup process's own; each test starts and ends without one."""
    processes.clear_setup_stop()
    yield
    processes.clear_setup_stop()


@pytest.fixture
def sentinel():
    """An unrelated Python process. Nothing here may stop it."""
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], creationflags=NO_WINDOW)
    yield proc
    proc.kill()
    proc.wait(30)


def wait_for(path: Path) -> dict:
    deadline = time.monotonic() + WAIT
    while not path.exists():
        assert time.monotonic() < deadline, f"never appeared: {path}"
        time.sleep(0.02)
    return json.loads(path.read_text())


def state(identity: dict) -> str:
    return work_area.owner_state({"pid": identity["pid"], "created": identity["created"]})


def end_standin(ids: dict) -> None:
    """Whatever this test's stand-in left (only if the code under test failed): exactly those two processes, each by
    its process id *and* creation time, never a process found by name."""
    for identity in (ids, ids["grandchild"]):
        if state(identity) == work_area.ALIVE:
            subprocess.run(["taskkill", "/PID", str(identity["pid"]), "/F"], capture_output=True, timeout=30)


def standin(tmp_path: Path) -> tuple[list[str], Path]:
    barrier = tmp_path / "pip-barrier"
    return [sys.executable, "-c", PIP_STANDIN, str(barrier), str(SOURCE_ROOT)], barrier


# --------------------------------------------------------------------------- the pip step itself (ACT72-039)


@pytest.mark.skipif(os.name != "nt", reason="the identity checks read Windows process creation times")
def test_a_stop_request_ends_the_running_pip_and_everything_it_started_and_nothing_else(tmp_path, sentinel):
    command, barrier = standin(tmp_path)
    lines: list[str] = []
    result: dict = {}
    # A daemon, and a bounded join: a stop that fails must fail this test, not hang the suite on a pipe that stays open.
    worker = threading.Thread(target=lambda: result.setdefault("code", processes._pip(command, dict(os.environ), lines.append)),
                              daemon=True)
    worker.start()
    ids = wait_for(barrier)
    try:
        assert state(ids) == work_area.ALIVE and state(ids["grandchild"]) == work_area.ALIVE
        began = time.monotonic()
        assert processes.request_setup_stop() is True, "a running pip was told to stop"
        worker.join(20)
        assert not worker.is_alive(), "the stop did not end pip's tree"
    finally:
        end_standin(ids)
    assert time.monotonic() - began < 10, "bounded: the job is ended, not waited out"
    assert result["code"] == processes.PIP_STOPPED
    assert state(ids) == work_area.GONE, "the pip process itself"
    assert state(ids["grandchild"]) == work_area.GONE, "and what it started"
    assert sentinel.poll() is None, "an unrelated Python process is untouched"
    assert any("Collecting package-" in line for line in lines), "its output was streamed as before"
    assert any("stopped" in line for line in lines)


class _StandInPip:
    """A registered pip as ``bootstrap._pip`` registers its ``Popen`` (``pid``, ``poll``, ``kill``), touching no process."""

    def __init__(self, pid: int, *, code=None, kill_fails: bool = False) -> None:
        self.pid, self.returncode, self.kill_fails, self.killed = pid, code, kill_fails, 0

    def poll(self):
        return self.returncode

    def kill(self):
        self.killed += 1
        if self.kill_fails:
            raise OSError("access denied")
        self.returncode = 1


def _windows_stop(monkeypatch, registered, taskkill_code):
    """The production stop's Windows branch with stand-ins: what it asks of taskkill is recorded and answered with
    *taskkill_code* (``None``: a stub that returns nothing, as the older tests' does)."""
    asked: list = []

    def taskkill(command, **_kwargs):
        asked.append(command)
        if taskkill_code is None:
            return None
        if taskkill_code == 0:
            registered.returncode = 1  # taskkill /F ended it
        return subprocess.CompletedProcess(command, taskkill_code)

    monkeypatch.setattr(processes, "_contained", lambda: False)
    monkeypatch.setattr(common, "IS_WINDOWS", True)
    monkeypatch.setattr(processes, "_run", taskkill)
    monkeypatch.setattr(processes, "_RUNNING_PIP", registered)
    return asked


def test_a_stop_scoped_to_the_observed_pip_never_ends_one_registered_in_its_place(monkeypatch):
    """v0.8.2 Phase 9B-1F (the independent registration-swap reproduction): the qualification observed one pip; by the time it
    asks, another is registered. The production stop compares them by identity under the registration lock and ends
    nothing; the stop itself still stands, so no later step starts."""
    observed, replacement = _StandInPip(9001), _StandInPip(9002)
    asked = _windows_stop(monkeypatch, replacement, 0)
    record: dict = {}
    assert processes.request_setup_stop(only=observed, record=record) is False
    assert asked == [] and replacement.returncode is None and replacement.killed == 0, "the replacement was never touched"
    assert record == {"registered": True, "same": False, "pid": 9002, "running": None, "end": None}
    assert processes.setup_stop_requested(), "the stop still stands: no later step starts"


class _Operation:
    """A stand-in for the operation-owned Job Object the qualification launches its intended sync in (``fresh_copy.OperationJob``,
    v0.8.2 Phase 9B-1T): whether the OS counts the observed process a member of it (*holds*: True, False or an exception to
    raise) and what ending the job answered (*terminates*: ``(ok, error)`` or an exception). What is asked is recorded."""

    def __init__(self, *, holds=True, terminates=(True, None)) -> None:
        self._holds, self._terminates, self.asked = holds, terminates, []

    def holds(self, proc):
        self.asked.append(("holds", proc.pid))
        if isinstance(self._holds, BaseException):
            raise self._holds
        return self._holds

    def terminate(self):
        self.asked.append(("terminate",))
        if isinstance(self._terminates, BaseException):
            raise self._terminates
        return self._terminates


class _Entry:
    def __init__(self, call) -> None:
        self._call = call

    def __call__(self, *args):
        return self._call(*args)


class _Kernel:
    """A stand-in kernel32 that records every call. Its process snapshot lists *listed* ``(pid, parent pid)`` and ``OpenProcess``
    hands out *unrelated* -- what a stale snapshot id yields once the child it named has gone and Windows gave the id to a later
    process (Codex's 9B-1S finding): that handle's creation time is later than the observed operation's, so a creation-time
    comparison accepts it. ``TerminateProcess`` answers *terminate_ok* (GetLastError *error* when it refuses)."""

    def __init__(self, *, listed=(), unrelated: int = 555, terminate_ok: bool = True, error: int = 0) -> None:
        self.calls: list = []
        self.listed, self.unrelated, self.terminate_ok, self.error = list(listed), unrelated, terminate_ok, error
        self._next = 0
        for name in ("TerminateProcess", "GetProcessTimes", "CreateToolhelp32Snapshot", "Process32FirstW", "Process32NextW",
                     "OpenProcess", "CloseHandle"):
            setattr(self, name, _Entry(getattr(self, name)))  # a kernel entry point carries argtypes, as ctypes' do

    def TerminateProcess(self, handle, code):  # noqa: N802 - the kernel's own name
        self.calls.append(("TerminateProcess", int(handle), int(code)))
        return self.terminate_ok

    def GetProcessTimes(self, handle, *times):  # noqa: N802
        self.calls.append(("GetProcessTimes", int(handle)))
        times[0]._obj.dwLowDateTime = 200 if int(handle) == self.unrelated else 100
        return True

    def CreateToolhelp32Snapshot(self, flags, pid):  # noqa: N802
        self.calls.append(("CreateToolhelp32Snapshot",))
        self._next = 0
        return 4321

    def Process32FirstW(self, snapshot, entry):  # noqa: N802
        self._next = 0
        return self.Process32NextW(snapshot, entry)

    def Process32NextW(self, snapshot, entry):  # noqa: N802
        if self._next >= len(self.listed):
            return False
        entry._obj.th32ProcessID, entry._obj.th32ParentProcessID = self.listed[self._next]
        self._next += 1
        return True

    def OpenProcess(self, access, inherit, pid):  # noqa: N802
        self.calls.append(("OpenProcess", int(pid)))
        return self.unrelated

    def CloseHandle(self, handle):  # noqa: N802
        self.calls.append(("CloseHandle", int(handle)))
        return True


class _Ctypes:
    """The real ``ctypes`` with GetLastError answered by the stand-in kernel (the real one exists on Windows only)."""

    def __init__(self, kernel: _Kernel) -> None:
        self._kernel = kernel

    def __getattr__(self, name):
        import ctypes

        return getattr(ctypes, name)

    def get_last_error(self) -> int:
        return self._kernel.error


def _owned_stop(monkeypatch, observed, kernel: _Kernel):
    """The production stop's Windows branch over the stand-in kernel (``bootstrap._kernel32``): everything it asks of Windows
    is recorded by *kernel*, and taskkill by the returned list."""
    from ctypes import wintypes

    asked = _windows_stop(monkeypatch, observed, 0)
    monkeypatch.setattr(processes, "_kernel32", lambda: (_Ctypes(kernel), wintypes, kernel))
    return asked


def test_a_scoped_stop_terminates_the_held_root_and_the_owned_operation_job_and_nothing_found_by_id(monkeypatch):
    """v0.8.2 Phase 9B-1T (Codex's 9B-1S finding B1): a stop scoped to one observed operation ends exactly that operation's root,
    through the handle this process holds, with its own exit code, and then the operation's own Job Object -- whose members
    the OS established when the operation was launched into it suspended. No process list is read and no id is opened: the
    stand-in snapshot names a child whose id now belongs to an unrelated, later process, and it is never touched."""
    observed = _StandInPip(9001)
    observed._handle, observed.act_operation = 777, _Operation()
    kernel = _Kernel(listed=[(5555, 9001)])
    asked = _owned_stop(monkeypatch, observed, kernel)
    record: dict = {}
    assert processes.request_setup_stop(only=observed, record=record) is True
    assert kernel.calls == [("TerminateProcess", 777, processes.SCOPED_STOP_EXIT_CODE)], "only the held root, by its handle"
    assert observed.act_operation.asked == [("holds", 9001), ("terminate",)], "its membership proved before the job is ended"
    assert asked == [], "taskkill is never asked"
    assert record == {"registered": True, "same": True, "pid": 9001, "running": True,
                      "termination": {"requested": True, "exit_code": processes.SCOPED_STOP_EXIT_CODE, "ok": True, "error": 0},
                      "operation": {"owned": True, "member": True, "job_terminated": True, "job_error": None},
                      "end": "terminated through the held handle; the operation's own job was terminated"}


@pytest.mark.parametrize("operation, why", [
    (None, "the operation was not launched into a Job Object of its own"),
    (_Operation(holds=False), "the operation's Job Object does not hold it"),
    (_Operation(holds=OSError(6, "The handle is invalid")), "its membership could not be read (OSError"),
], ids=["no-operation-job", "not-a-member", "membership-unreadable"])
def test_a_scoped_stop_whose_ownership_is_unproved_terminates_nothing_and_never_falls_back(monkeypatch, operation, why):
    """Without an owned operation proved by the OS, a scoped stop ends nothing: no termination through the handle, no Job
    Object, no process list, no taskkill tree walk. It is recorded unresolved (the stop itself still stands: no later step
    starts), never taken for an interruption."""
    observed = _StandInPip(9001)
    observed._handle = 777
    if operation is not None:
        observed.act_operation = operation
    kernel = _Kernel(listed=[(5555, 9001)])
    asked = _owned_stop(monkeypatch, observed, kernel)
    record: dict = {}
    assert processes.request_setup_stop(only=observed, record=record) is False, "nothing was told to stop"
    assert kernel.calls == [] and asked == [] and observed.killed == 0 and observed.poll() is None
    assert record["termination"] == {"requested": False, "exit_code": processes.SCOPED_STOP_EXIT_CODE, "ok": False, "error": None}
    assert record["operation"]["owned"] is False and why in record["operation"]["why"], record
    assert record["end"].startswith("refused: nothing was terminated"), record
    assert operation is None or ("terminate",) not in operation.asked
    assert processes.setup_stop_requested()


@pytest.mark.parametrize("error, end", [
    (5, "the termination was refused (error 5): it had already exited; the operation's own job was terminated"),
    (6, "the termination was refused (error 6); the operation's own job was terminated"),
], ids=["already-exited", "refused"])
def test_a_refused_root_termination_is_recorded_and_only_the_owned_job_is_ended(monkeypatch, error, end):
    """Windows refuses to terminate a process that has already exited (ERROR_ACCESS_DENIED), and the operation keeps its own
    code. A refusal is recorded as such; the operation's own Job Object is still ended (its members are the OS's to name) and
    no taskkill tree walk is made in its place."""
    observed = _StandInPip(9001)
    observed._handle, observed.act_operation = 777, _Operation()
    kernel = _Kernel(terminate_ok=False, error=error)
    refuse = kernel.TerminateProcess

    def terminate(handle, code):
        if error == 5:
            observed.returncode = 23  # running when the stop was asked; it ended by itself just before the termination
        return refuse(handle, code)

    kernel.TerminateProcess = terminate
    asked = _owned_stop(monkeypatch, observed, kernel)
    record: dict = {}
    processes.request_setup_stop(only=observed, record=record)
    assert record["termination"] == {"requested": True, "exit_code": processes.SCOPED_STOP_EXIT_CODE, "ok": False, "error": error}
    assert record["operation"]["job_terminated"] is True and asked == [] and observed.killed == 0
    assert record["end"] == end


@pytest.mark.parametrize("where", ["root", "job"])
def test_an_exception_while_terminating_is_recorded_never_raised(monkeypatch, where):
    observed = _StandInPip(9001)
    observed._handle = 777
    observed.act_operation = _Operation(terminates=OSError(5, "Access is denied") if where == "job" else (True, None))
    kernel = _Kernel()
    _owned_stop(monkeypatch, observed, kernel)
    if where == "root":
        def broken(*_args):
            raise OSError(6, "The handle is invalid")

        kernel.TerminateProcess = broken
    record: dict = {}
    assert processes.request_setup_stop(only=observed, record=record) is True
    if where == "root":
        assert record["termination"]["ok"] is False and record["termination"]["error"] == -1
        assert "OSError" in record["termination"]["exception"] and record["operation"]["job_terminated"] is True
    else:
        assert record["termination"]["ok"] is True and record["operation"]["job_terminated"] is False
        assert "OSError" in record["operation"]["job_error"]


def test_a_scoped_stop_of_a_pip_that_already_exited_ends_nothing_and_says_so(monkeypatch):
    observed = _StandInPip(9001, code=0)
    asked = _windows_stop(monkeypatch, observed, 0)
    record: dict = {}
    assert processes.request_setup_stop(only=observed, record=record) is False
    assert asked == [] and record["running"] is False and record["end"] is None


def test_the_scoped_stop_has_no_process_list_route_left():
    """The unsafe descendant discovery (a Toolhelp snapshot, ids opened and compared by creation time) is gone from bootstrap,
    and the scoped route never reaches the taskkill tree walk."""
    import ast
    import inspect

    source = source_probe.bootstrap_source()
    for gone in ("CreateToolhelp32Snapshot", "Process32FirstW", "_held_descendants", "_end_held", "_release_handle"):
        assert gone not in source, gone
    scoped = next(node for node in ast.parse(source).body
                  if isinstance(node, ast.FunctionDef) and node.name == "_terminate_observed")
    used = {node.id for node in ast.walk(scoped) if isinstance(node, ast.Name)}
    used |= {node.attr for node in ast.walk(scoped) if isinstance(node, ast.Attribute)}
    assert {"_terminate_handle", "act_operation"} <= used | {"act_operation"} and "_terminate_handle" in used
    assert not used & {"_end_owned_pip", "_run", "OpenProcess", "kill", "killpg"}, used


def test_the_runner_starts_the_operation_through_the_launcher_it_is_given(monkeypatch):
    """The narrow launch seam (``_pip(..., launch=)``): the qualification supplies the launcher that starts its intended sync
    inside an operation-owned Job Object; every other caller is unchanged. A launcher that refuses (it could not establish
    ownership) means the operation never ran: -1, nothing registered."""
    monkeypatch.setattr(processes, "_contained", lambda: False)
    started: list = []

    class Done:
        def __init__(self, command, **kwargs):
            started.append((command, sorted(kwargs)))
            self.stdout, self.returncode = iter(["Collecting x\n"]), None

        def wait(self):
            self.returncode = 0
            return 0

    lines: list = []
    assert processes._pip(["uv", "sync"], {}, lines.append, launch=Done) == 0
    assert started and started[0][0] == ["uv", "sync"] and "env" in started[0][1] and "stdout" in started[0][1]

    def refuses(command, **kwargs):
        raise OSError("ownership could not be established")

    lines.clear()
    assert processes._pip(["uv", "sync"], {}, lines.append, launch=refuses) == -1
    assert processes._RUNNING_PIP is None and any("could not be started" in line for line in lines)
    monkeypatch.setattr(processes, "_contained", lambda: True)
    assert processes._pip(["uv", "sync"], {}, lines.append, launch=Done) == -1, "an operation launcher is Windows' only"
    assert len(started) == 1


@pytest.mark.parametrize("own_code", [23, 0], ids=["exit-23", "exit-0"])
def test_a_scoped_termination_of_an_operation_that_already_ended_is_refused_and_keeps_its_own_code(own_code):
    """Codex's counterexample (an unrelated exit 23): an operation that ended by itself before the stop is never reported
    as terminated. Windows refuses the termination (ERROR_ACCESS_DENIED) and the held handle keeps its own exit code.
    Elsewhere a ``Popen`` holds no Windows handle, and the termination is refused without one."""
    proc = subprocess.Popen([sys.executable, "-c", f"raise SystemExit({own_code})"], creationflags=NO_WINDOW)
    proc.wait(30)
    ok, error = processes._terminate_handle(proc, processes.SCOPED_STOP_EXIT_CODE)
    assert (ok, error) == ((False, 5) if os.name == "nt" else (False, -1))
    assert proc.returncode == own_code and proc.poll() == own_code


def test_an_unscoped_stop_is_unchanged_for_every_existing_caller(monkeypatch):
    """The window's "Stop setup?" (and every other caller) passes nothing: the registered pip is ended as before."""
    registered = _StandInPip(9003)
    asked = _windows_stop(monkeypatch, registered, None)
    assert processes.request_setup_stop() is True
    assert asked and asked[0][:3] == ["taskkill", "/PID", "9003"] and registered.killed == 1
    monkeypatch.setattr(processes, "_RUNNING_PIP", None)
    assert processes.request_setup_stop() is False


def test_after_a_stop_no_pip_is_started(tmp_path, monkeypatch):
    command, barrier = standin(tmp_path)
    spawned: list = []
    real_popen = subprocess.Popen
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: spawned.append(a) or real_popen(*a, **k))
    processes.request_setup_stop()
    lines: list[str] = []
    assert processes._pip(command, dict(os.environ), lines.append) == processes.PIP_STOPPED
    time.sleep(0.5)
    assert spawned == [], "no process was even created"
    assert not barrier.exists(), "nothing was launched"


def test_a_stop_during_the_packages_step_starts_no_later_step(monkeypatch, setup_log):
    """run_setup checks between its steps: after a stop, FFmpeg and the sentence data are not even begun."""
    calls: list[str] = []
    monkeypatch.setattr(base_env, "install_path_problem", lambda: None)
    monkeypatch.setattr(repair, "_take_engine_lease", lambda log, refusal: (None, None))
    monkeypatch.setattr(repair, "recover_interrupted_replacement", lambda log, require_tk: None)
    monkeypatch.setattr(base_env, "find_suitable_python", lambda log, prefer_tk: ["python"])
    monkeypatch.setattr(base_env, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(base_env, "preflight_report", lambda argv, log: None)
    monkeypatch.setattr(repair, "_create_validated_venv", lambda argv, log, headless, txn=None: True)

    def reconcile(log):
        calls.append("packages")
        processes.request_setup_stop()      # the person said Yes while pip ran
        return False, "pip"

    monkeypatch.setattr(base_env, "reconcile_requirements", reconcile)
    monkeypatch.setattr(ffmpeg_repair, "ensure_ffmpeg", lambda log: calls.append("ffmpeg") or True)
    monkeypatch.setattr(first_run, "fetch_sentence_data", lambda log: calls.append("sentence data") or True)
    ok, message = first_run.run_setup(lambda step, text: None, setup_log)
    assert (ok, message) == (False, first_run.SETUP_STOPPED_MESSAGE)
    assert calls == ["packages"], calls


# --------------------------------------------------------------------------- the window (ACT72-039 and ACT72-038)


def close_window(window) -> None:
    """What the window manager does when the X is clicked: call the protocol command the window registered."""
    command = window.protocol("WM_DELETE_WINDOW")
    assert command, "the window registered a close handler"
    window.tk.call(command)


def pump_for(window, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end and window.winfo_exists():
        settle(window)
        time.sleep(0.01)


def press(window, label: str) -> None:
    button = next(w for w in descendants(window) if isinstance(w, ttk.Button) and str(w.cget("text")) == label)
    button.invoke()


@pytest.mark.skipif(os.name != "nt", reason="the identity checks read Windows process creation times")
def test_closing_during_the_base_install_asks_and_no_keeps_pip_running_then_yes_stops_it(
        monkeypatch, tk_root, setup_log, native_theme, tmp_path, sentinel):
    command, barrier = standin(tmp_path)
    seen = {"launched": 0, "questions": [], "errors": [], "answer": False}

    def run_setup(on_progress, log):
        on_progress(2, "Installing packages (largest step — please wait)…")
        if processes._pip(command, dict(os.environ), log.line) == processes.PIP_STOPPED:
            return False, first_run.SETUP_STOPPED_MESSAGE
        return True, "Setup complete."

    monkeypatch.setattr(first_run, "run_setup", run_setup)
    monkeypatch.setattr(optional_engines, "optional_estimates", lambda: {})
    monkeypatch.setattr(launch, "launch_gui", lambda log: seen.__setitem__("launched", seen["launched"] + 1))
    monkeypatch.setattr(messagebox, "askyesno",
                        lambda title, text, **kw: seen["questions"].append((title, text)) or seen["answer"])
    monkeypatch.setattr(messagebox, "showerror", lambda *a, **k: seen["errors"].append(a))

    def script(window):
        press(window, "Begin Setup")
        deadline = time.monotonic() + WAIT
        while not barrier.exists():
            assert time.monotonic() < deadline, "pip never started"
            settle(window)
            time.sleep(0.02)
        seen["ids"] = json.loads(barrier.read_text())
        close_window(window)                              # No: setup goes on
        pump_for(window, 1.0)
        seen["after_no"] = (window.winfo_exists(), state(seen["ids"]), processes.setup_stop_requested())
        seen["answer"] = True
        close_window(window)                              # Yes: setup stops; the window closes when the worker has

    run_as_toplevel(monkeypatch, tk_root, script)
    code = first_run.run_with_gui(skip_kokoro_default=True)
    try:
        assert seen["after_no"] == (True, work_area.ALIVE, False), "No changed nothing: pip still running, no stop asked"
        assert [title for title, _text in seen["questions"]] == ["Stop setup?", "Stop setup?"]
        assert state(seen["ids"]) == work_area.GONE and state(seen["ids"]["grandchild"]) == work_area.GONE
        assert sentinel.poll() is None
        assert code == 1, "an install stopped part-way is incomplete, not cancelled (setup_exit_code)"
        assert seen["launched"] == 0 and seen["errors"] == [], "no app launch and no 'did not complete' dialog for a stop"
        assert "stopped before it finished" in setup_log.path.read_text(encoding="utf-8"), "the log says what happened"
    finally:
        if "ids" in seen:
            end_standin(seen["ids"])


class GatedPanel(optional_setup_panel.OptionalSetupPanel):
    """The real panel, with its read-only check replaced by a gate the test releases. Records whether Cancel reached it."""

    gate = None

    def __init__(self, *args, **kwargs):
        gate = GatedPanel.gate

        def run_plan(repo_root, components, cancelled):
            gate["started"].set()
            while not gate["release"].wait(0.05):
                if cancelled():
                    gate["cancelled"] = True
                    return {"state": proto.CANCELLED_STATE}
            return {"state": proto.SUCCEEDED, "plan": None}

        super().__init__(*args, run_plan=run_plan, run_install=lambda *a, **k: pytest.fail("nothing is installed"),
                         **kwargs)


def continue_button(window):
    """The panel's way on once the check has ended ("Continue", or "Continue without them" when nothing was planned)."""
    return next((w for w in descendants(window) if isinstance(w, ttk.Button)
                 and str(w.cget("text")).startswith("Continue")), None)


# v0.8.x P5-B: the voices' phase makes this process an owner of its workers; a fresh one per test, shut down after.
@pytest.mark.usefixtures("fresh_containment_owner")
@pytest.mark.parametrize("answer", [False, True], ids=["no", "yes"])
def test_stop_setup_during_the_optional_voices_check_honours_the_answer(
        answer, monkeypatch, tk_root, setup_log, native_theme):
    gate = {"started": threading.Event(), "release": threading.Event(), "cancelled": False}
    GatedPanel.gate = gate
    seen = {"launched": 0, "questions": []}
    monkeypatch.setattr(optional_setup_panel, "OptionalSetupPanel", GatedPanel)
    monkeypatch.setattr(first_run, "run_setup", lambda on_progress, log: (True, "Setup complete."))
    monkeypatch.setattr(optional_engines, "optional_estimates", lambda: {})
    monkeypatch.setattr(launch, "launch_gui", lambda log: seen.__setitem__("launched", seen["launched"] + 1))
    monkeypatch.setattr(messagebox, "askyesno",
                        lambda title, text, **kw: seen["questions"].append(title) or answer)

    def script(window):
        press(window, "Begin Setup")
        deadline = time.monotonic() + WAIT
        while not gate["started"].is_set():
            assert time.monotonic() < deadline, "the voice check never started"
            settle(window)
            time.sleep(0.02)
        close_window(window)
        pump_for(window, 1.0)
        if answer:                                      # the check's own thread sees the Cancel at its next look
            deadline = time.monotonic() + WAIT
            while not gate["cancelled"] and time.monotonic() < deadline:
                time.sleep(0.02)
        seen["after"] = (bool(window.winfo_exists()), gate["cancelled"], seen["launched"])
        if not answer:
            gate["release"].set()                       # the check finishes by itself
            deadline = time.monotonic() + WAIT
            while not continue_button(window):
                assert time.monotonic() < deadline, "the check never finished"
                settle(window)
                time.sleep(0.02)
            continue_button(window).invoke()

    run_as_toplevel(monkeypatch, tk_root, script)
    code = first_run.run_with_gui(skip_kokoro_default=False)
    assert seen["questions"] == ["Stop setup?"]
    if answer:
        assert seen["after"][1] is True, "Yes stops the check"
        assert seen["launched"] == 0, "and nothing is launched as though setup had ended"
        assert code == 1
    else:
        assert seen["after"] == (True, False, 0), "No: the window stays, the check goes on, nothing is launched"
        assert seen["launched"] == 1, "the app launches once, after the check really finished"
        assert code == 0
