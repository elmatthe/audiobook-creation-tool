"""Setup's child processes: hidden on Windows, contained on POSIX, never on an environment this copy does not own.

:func:`_run` and :func:`_child_run` run ACT-authored children (probes, proofs, ``-m venv``); :func:`_uv` and :func:`_pip`
run the package installer, stoppable, with everything it starts. :func:`request_setup_stop` is the first-run window's
"Stop setup?" (v0.7.2 Phase 6). On POSIX every child belongs to :mod:`act.runtime.process.ownership` (v0.8.x P1A).
Standard library only.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

from act.runtime.process import ownership as child_ownership
from act.runtime.env import uv as uv_runner

from act.runtime.bootstrap import common, ownership


# ---------------------------------------------------------------------------------------------------------------------
#  The base environment's installer: uv, through act.runtime.env.uv (v0.8.2 Phase 4)
# ---------------------------------------------------------------------------------------------------------------------
#: POSIX: uv is not a Python program, so the contained runner (:func:`_pip`, which adds ACT's lifeline) starts this
#: one-line Python parent for it; uv runs as its child in the same process group and ends with it.
_UV_PARENT = "import subprocess, sys; sys.exit(subprocess.call(sys.argv[1:]))"


def _uv(command: list[str], *, offline: bool, log: Callable[[str], None], env_dir: Optional[Path]
        ) -> tuple[int, list[str]]:
    """Run one uv command with its output streamed to ``log``; ``(exit code, output lines)``. Stop and ownership are
    :func:`_pip`'s; the contained environment and the operation's own scratch are ``uv_runner``'s."""
    lines: list[str] = []

    def keep(line: str) -> None:
        lines.append(line)
        log(line)

    try:
        with uv_runner.Operation(common.REPO_ROOT) as operation:
            env = uv_runner.environment(common.REPO_ROOT, operation, offline=offline, env_dir=env_dir)
            argv = [sys.executable, "-I", "-c", _UV_PARENT, *command] if _contained() else list(command)
            return _pip(argv, env, keep), lines
    except (OSError, uv_runner.TargetRefused) as exc:
        log(f"  ERROR: uv could not be run: {exc}")
        return -1, lines


# ===========================================================================
#  Setup's children (console hidden on Windows, contained on POSIX)
# ===========================================================================
def _hidden() -> dict:
    if not common.IS_WINDOWS:
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return {"startupinfo": si, "creationflags": subprocess.CREATE_NO_WINDOW}


def _contained() -> bool:
    """v0.8.x P1A: True where setup's children go through :mod:`act.runtime.process.ownership` (macOS and other POSIX).
    Windows keeps its released spawn paths."""
    return not common.IS_WINDOWS and child_ownership.supported()


_OWNER_SHUTDOWN_REGISTERED = False


def _owner() -> "child_ownership.Owner":
    """This setup process's owner of its children. The orderly shutdown is registered as the last orderly resort;
    containment after a crash or SIGKILL never depends on it (the lifeline does that)."""
    global _OWNER_SHUTDOWN_REGISTERED
    owner = child_ownership.owner(common.LOG.line)
    if not _OWNER_SHUTDOWN_REGISTERED:
        import atexit

        atexit.register(owner.shutdown)
        _OWNER_SHUTDOWN_REGISTERED = True
    return owner


def _child_run(cmd: list, **kw) -> subprocess.CompletedProcess:
    """``subprocess.run`` of an ACT-authored Python child of setup (a probe, a proof, ``-m venv``, an offline pip).

    POSIX (v0.8.x P1A): a class-A child of :mod:`act.runtime.process.ownership` -- its own process group and the lifeline,
    so it and everything it starts end when this process ends, however it ends. Windows: exactly as before.

    v0.9.0 P02-B-R2: ``.venv``'s interpreter is run only when :func:`execution_problem` allows it at that moment."""
    ownership._refuse_unowned_interpreter(cmd)
    if not _contained():
        return subprocess.run(cmd, **kw)
    return _owner().run_python(cmd, **kw)


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    """Run a command, capturing output, with the console hidden on Windows. On POSIX only ACT-authored Python
    children come here (v0.8.x P1A: Homebrew is never run), contained by :func:`_child_run`."""
    ownership._refuse_unowned_interpreter(cmd)
    if not _contained():
        return subprocess.run(cmd, capture_output=True, text=True, **{**_hidden(), **kw})
    return _child_run(cmd, capture_output=True, text=True, **kw)


#: v0.7.2 Phase 6 (ACT72-039): the first-run window's "Stop setup?" answered Yes. Set once, for this process: no later
#: setup step starts, and the pip that is running is ended with everything it started.
_SETUP_STOP = threading.Event()
_PIP_LOCK = threading.Lock()
_RUNNING_PIP: Optional[subprocess.Popen] = None
#: What :func:`_pip` returns when setup was stopped (pip ended by the stop, or never started after it).
PIP_STOPPED = -2


def request_setup_stop(only: Optional[subprocess.Popen] = None, record: Optional[dict] = None) -> bool:
    """Stop the first-run setup: no further step starts, and a running pip is ended now, with everything it started.

    Only the pip this module started is touched, by its own process id, which Windows cannot give to another process
    while this one still holds the child's unreaped handle (:func:`_end_owned_pip`); never a process found by name.
    On POSIX (v0.8.x P1A) the stop goes through the containment layer: pip's whole group, identity-checked.
    Returns once the tree is told to end (the setup's worker reaps the child and reports); True if a running pip was
    told to stop.

    v0.8.x P5-C (POSIX): the stop never reaps pip. A pip that has exited but is not yet reaped still names its process
    group, and a helper it left there may still be running, so asking whether pip runs must not reap it (``poll()``
    did): its group is ended (:func:`_end_owned_pip`) and the thread following pip reaps it.

    v0.8.2 Phase 9B-1F (for the qualification's evidence; every existing caller passes nothing and is unchanged):
    *only* is the one ``Popen`` the caller observed. The pip registered when the stop is asked is compared with it by
    identity, under the lock its registration takes, and a pip registered in its place is left alone (the stop itself
    stands: no later step starts). *record*, when given, receives what was found and done: ``registered`` (a pip was
    registered), ``same`` (it was *only*, or nothing was named), ``pid``, ``running`` (it had not exited when asked)
    and ``end`` (what ending it reported).

    v0.8.2 Phase 9B-1S (finding 9B-1F-B1): on Windows a stop scoped by *only* ends that operation itself through the
    handle this process holds, with :data:`SCOPED_STOP_EXIT_CODE` (:func:`_terminate_observed`); *record* then also
    receives ``termination``. The exit status later read from the same handle tells this termination from an exit of the
    operation's own: ``taskkill /F`` ends a process with 1, which uv also answers.

    v0.8.2 Phase 9B-1T (Codex's 9B-1S finding B1): what the operation started is ended only through the operation's own
    Job Object, which the qualification launched it into suspended (:func:`_pip`'s *launch*): its members are the OS's to
    name. Without that proved ownership a scoped stop ends nothing, says so (*record* ``operation``) and returns False;
    it never looks for descendants by process id and never falls back to a ``taskkill /T`` tree walk.
    """
    facts = record if record is not None else {}
    _SETUP_STOP.set()
    with _PIP_LOCK:
        proc = _RUNNING_PIP
    facts.update(registered=proc is not None, same=proc is not None and (only is None or proc is only),
                 pid=getattr(proc, "pid", None), running=None, end=None)
    if proc is None or not facts["same"]:
        return False
    if _contained():
        child = _owner().child(proc)
        if child is None:
            facts["end"] = "not owned"
            return False
        running = not child_ownership.has_exited(proc, child.start_time)
        facts["running"] = running
        facts["end"] = _end_owned_pip(proc)
        return running
    if proc.poll() is not None:
        facts["running"] = False
        return False
    facts["running"] = True
    if only is not None and common.IS_WINDOWS:
        facts.update(_terminate_observed(proc))
        return facts["termination"]["requested"] is True  # refused unowned: nothing was told to stop
    facts["end"] = _end_owned_pip(proc)
    return True


#: v0.8.2 Phase 9B-1S: the exit code a stop scoped to one observed operation ends it with ("ACTS"). Windows reports
#: exactly the code ``TerminateProcess`` was given, and refuses to terminate a process that has already exited
#: (:data:`_ERROR_ACCESS_DENIED`), so this code, read through the handle that was held, is this stop's and no exit's own.
SCOPED_STOP_EXIT_CODE = 0x41435453
_ERROR_ACCESS_DENIED = 5


def _terminate_observed(proc: subprocess.Popen) -> dict:
    """Windows, a stop scoped to one observed operation: end exactly that operation and what its own Job Object holds.
    Every unscoped caller is unchanged (:func:`_end_owned_pip`).

    v0.8.2 Phase 9B-1T (Codex's 9B-1S finding B1; replaces 9B-1S's process-list walk, which opened ids a snapshot named
    and could reach an unrelated process that had been given a departed child's id). The operation must carry the Job
    Object it was launched into suspended (``act_operation``, the qualification's launcher through :func:`_pip`'s
    *launch*), and that job must hold it now (``act_operation.holds``, the OS's answer). Then, and only then:

    * the operation's root is terminated through the handle this process holds, with :data:`SCOPED_STOP_EXIT_CODE`
      (what attributes the interruption: the same handle later reports exactly that code, or its own if it had already
      exited -- Windows refuses the termination then, :data:`_ERROR_ACCESS_DENIED`);
    * its Job Object is terminated (``act_operation.terminate``): every process the OS made a member, wherever its parent
      went, and nothing else.

    Without a proved owned operation nothing is terminated -- no handle, no job, no tree walk, no ``taskkill`` -- and the
    record says why (the stop latch still stands, so no later step starts). Nothing here opens a handle of its own, and an
    exception from Windows or from the operation job is recorded, never raised.

    Returns ``termination`` (``requested``, ``exit_code``, ``ok``, ``error``: GetLastError when refused, -1 with
    ``exception`` when the call raised), ``operation`` (``owned``, and ``member``/``job_terminated``/``job_error`` or
    ``why``) and ``end``; never a claim that the tree is gone (the qualification proves that from the jobs' accounting)."""
    termination = {"requested": False, "exit_code": SCOPED_STOP_EXIT_CODE, "ok": False, "error": None}
    operation = getattr(proc, "act_operation", None)
    if operation is None:
        why = "the operation was not launched into a Job Object of its own"
    else:
        try:
            member = operation.holds(proc)
            why = "" if member is True else "the operation's Job Object does not hold it"
        except Exception as exc:  # noqa: BLE001 - an unreadable membership is unproved ownership, recorded
            why = f"its membership could not be read ({type(exc).__name__}: {exc})"
    if why:
        return {"termination": termination, "operation": {"owned": False, "why": why},
                "end": f"refused: nothing was terminated ({why})"}
    try:
        ok, error = _terminate_handle(proc, SCOPED_STOP_EXIT_CODE)
        termination.update(requested=True, ok=ok, error=0 if ok else error)
    except Exception as exc:  # noqa: BLE001 - recorded; the job below is still ended
        ok, error = False, -1
        termination.update(requested=True, ok=False, error=-1, exception=f"{type(exc).__name__}: {exc}")
    try:
        job_terminated, job_error = operation.terminate()
    except Exception as exc:  # noqa: BLE001 - recorded, never raised
        job_terminated, job_error = False, f"{type(exc).__name__}: {exc}"
    record = {"owned": True, "member": True, "job_terminated": job_terminated is True, "job_error": job_error}
    if ok:
        end = "terminated through the held handle"
    elif error == _ERROR_ACCESS_DENIED and proc.poll() is not None:
        end = f"the termination was refused (error {error}): it had already exited"
    else:
        end = f"the termination was refused (error {error})"
    end += ("; the operation's own job was terminated" if record["job_terminated"]
            else f"; the operation's own job could not be terminated ({job_error})")
    return {"termination": termination, "operation": record, "end": end}


def _kernel32():
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.TerminateProcess.restype = wintypes.BOOL
    return ctypes, wintypes, kernel


def _terminate_handle(proc: subprocess.Popen, code: int) -> tuple[bool, int]:
    """``TerminateProcess`` through the handle this process holds for *proc*: ``(succeeded, GetLastError if not)``."""
    handle = getattr(proc, "_handle", None)
    if handle is None:
        return False, -1
    ctypes, _wintypes, kernel = _kernel32()
    if kernel.TerminateProcess(int(handle), code):
        return True, 0
    return False, ctypes.get_last_error()


def setup_stop_requested() -> bool:
    return _SETUP_STOP.is_set()


def clear_setup_stop() -> None:
    """Forget a stop request (for a test; the setup process itself ends after one)."""
    _SETUP_STOP.clear()


def _end_owned_pip(proc: subprocess.Popen) -> str:
    """End this module's pip and every process it started (v0.7.2, ACT72-039).

    On Windows the tree is ended by ``taskkill /T`` from pip's own process id (the venv's ``python.exe`` is a launcher
    whose child is the real interpreter, and pip may start more), the route ``act.runtime.process.job`` also falls back to;
    the id cannot have been reused while this process holds the child's handle, unreaped. Elsewhere pip leads its own
    process group. bootstrap imports nothing from ``tts``, so a repair can never reach an engine installer.

    v0.8.x P5-C (POSIX, contained): pip's group is ended only while its id is proved pip's own
    (``child_ownership.end_led_group``: under the ``Popen``'s waitpid lock, unreaped, same kernel start time, signalled
    until nothing is left) -- also when pip itself has already exited -- and pip is never reaped here: the thread
    following it (:func:`_pip`) reaps it once its group has ended.

    v0.8.2 Phase 9B-1F: returns what ending the tree reported, for :func:`request_setup_stop`'s *record* (callers that
    ignore it are unchanged): ``already exited``; on Windows ``taskkill ended the tree`` (exit 0), ``taskkill found no
    such process`` (exit 128: it ended on its own first) or ``taskkill exited <n>``, then ``; killed`` when the
    fallback ``kill()`` was still needed; ``contained`` on POSIX. Never a claim that the tree is gone: the caller
    proves that from the process itself."""
    if _contained():
        child = _owner().child(proc)
        if child is not None:
            child_ownership.end_led_group(proc, child.start_time)
        return "contained"
    if proc.poll() is not None:
        return "already exited"
    outcome = "not attempted"
    try:
        if common.IS_WINDOWS:
            code = getattr(_run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], timeout=30), "returncode", None)
            outcome = {0: "taskkill ended the tree", 128: "taskkill found no such process"}.get(
                code, f"taskkill exited {code}")
        else:
            import signal

            os.killpg(proc.pid, signal.SIGKILL)
            outcome = "group signalled"
    except (OSError, subprocess.SubprocessError) as exc:
        outcome = f"ending the tree failed ({type(exc).__name__})"
    try:
        if proc.poll() is None:
            proc.kill()
            outcome += "; killed"
    except OSError:
        outcome += "; kill failed"
    return outcome


def _pip(command: list[str], env: dict, log: Callable[[str], None], *,
         launch: Optional[Callable[..., subprocess.Popen]] = None) -> int:
    """Run one pip command with its output streamed line by line to ``log``, so the progress log stays alive during a
    long download rather than blocking silently on a single capture. Returns pip's exit code (-1 if it cannot run,
    :data:`PIP_STOPPED` if setup was stopped).

    v0.8.2 Phase 9B-1T: *launch* (Windows; ``subprocess.Popen``'s signature) is the one narrow seam through which the
    fresh-install qualification starts its intended sync inside a Job Object of its own, created suspended and resumed
    only once it is a member (``fresh_copy.launch_owned``); every other caller passes nothing and is unchanged. A launcher
    that raises ``OSError`` could not establish that ownership and never let the command run: -1. Contained (POSIX)
    setup never takes one: -1, nothing started.

    The running pip is registered so a stop of the first-run setup can end it with everything it started
    (:func:`request_setup_stop`, v0.7.2, ACT72-039). Before, closing the window during the install left pip running,
    owned by nobody.

    v0.8.x P5-C (POSIX): pip is followed to its own exit, not to the end of its output, and is reaped only after its
    process group has been ended (``child_ownership.follow_lines``). A build backend pip left running in its group ends
    with it, and one holding pip's output open no longer keeps setup waiting. A group that could not be proved pip's
    own, or not confirmed ended, is logged and fails the step (-1), never a success."""
    if _SETUP_STOP.is_set():
        log("  The package installer was not started: setup is being stopped.")
        return PIP_STOPPED
    global _RUNNING_PIP
    group = {} if common.IS_WINDOWS else {"start_new_session": True}
    if launch is not None and _contained():
        log("  ERROR: the package installer was not started: an operation launcher is a Windows qualification seam.")
        return -1
    try:
        if _contained():
            # v0.8.x P1A: pip and its build backends are a class-A child (own group + lifeline): a setup that is
            # killed, crashes or loses its Terminal window leaves no pip running.
            proc = _owner().popen_python(command, label="pip", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         text=True, encoding="utf-8", errors="replace", env=env)
        else:
            options = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                           env=env, **_hidden(), **group)
            proc = subprocess.Popen(command, **options) if launch is None else launch(command, **options)
    except (OSError, child_ownership.ContainmentUnavailable) as exc:
        log(f"  ERROR: the package installer could not be started: {exc}")
        return -1
    with _PIP_LOCK:
        _RUNNING_PIP = proc
    if _SETUP_STOP.is_set():
        _end_owned_pip(proc)  # a stop that came between the check above and the registration

    def show(raw: str) -> None:
        line = raw.rstrip()
        if line:
            log("  " + line)

    problem = None
    try:
        assert proc.stdout is not None
        if _contained():
            child = _owner().child(proc)
            retired = child_ownership.follow_lines(proc, child.start_time if child is not None else None, show,
                                                   stop=_SETUP_STOP.is_set)
            code, problem = retired.returncode, retired.problem()
        else:
            for raw in proc.stdout:
                show(raw)
            code = proc.wait()
    finally:
        with _PIP_LOCK:
            _RUNNING_PIP = None
        if _contained() and proc.returncode is not None:
            _owner().forget(proc)
    if problem is not None:
        log(f"  ERROR: the package installer ended (exit {code}), but what it started could not be confirmed ended: "
            f"{problem}.")
    if _SETUP_STOP.is_set():
        log("  The package installer was stopped because setup is being stopped.")
        return PIP_STOPPED
    return -1 if problem is not None else code
