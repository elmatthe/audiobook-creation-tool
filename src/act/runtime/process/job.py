"""process_containment.py — start a child process so that it, and everything it starts, can always be stopped.

The app's one process-containment implementation, used by every local voice engine's worker (Kokoro's host, OmniVoice),
the optional setup's worker and its commands, and the one-shot FFmpeg encodes. It was ``tts/qwen3_process.py`` until
v0.9.0 P01-B, which moved it here unchanged (it was never Qwen3-specific).

A local engine's worker runs under the engine's own environment. On Windows that environment's ``python.exe`` is a small
*launcher* that starts the real interpreter as a child. Killing only the launcher leaves inference (and GPU memory)
running, and ``taskkill /T`` cannot find the child once the launcher has exited, because the tree is discovered through
the parent link. So the worker is started **suspended**, placed in a Windows *Job Object* configured to kill every
member when it is closed, and only then allowed to run. From that moment every descendant is a member, whatever happens
to its parent, and ``TerminateJobObject`` stops all of them at once. If the Job Object cannot be created the worker is
simply started without one and the older ``taskkill /T`` route remains -- unless the caller requires containment
(``spawn(require_job=True)``), when it is never run at all.

Other platforms get a new process group instead. On macOS (v0.8.x P1B) an ACT Python child of the app window, or of one
of its own class-A children, is started through its owner (``act.runtime.process.ownership``): its own group, tied to the
owner's lifeline.

**A leader's exit proves nothing about its group** (v0.8.x P5-D, POSIX). A worker can exit -- normally, on Cancel, or
by crashing -- while something it started in its group runs on, and can still hold its output open. So a process
started here carries the kernel start time recorded at spawn (``act_start_time``), its group is ended while its id is
proved its own (``child_ownership.end_led_group``: waitpid lock held, unreaped, same start time, signalled until the
kernel says nothing is left), and only then is it reaped. Nothing here polls it first: a ``poll()`` that reaps a leader
which has already exited loses the only proof of its group's id.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import signal
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass, field
from typing import Callable, Optional

from act.runtime.process import subprocess_utils

CREATE_SUSPENDED = 0x00000004
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_TERMINATE_EXIT_CODE = 1


class _IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("BasicLimitInformation", _BasicLimits), ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]


_JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS = 1


class _BasicAccounting(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
        ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
        ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]


def _kernel32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.SetInformationJobObject.restype = wintypes.BOOL
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.restype = wintypes.BOOL
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.TerminateJobObject.restype = wintypes.BOOL
    k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.QueryInformationJobObject.restype = wintypes.BOOL
    k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                            ctypes.POINTER(wintypes.DWORD)]
    k.CloseHandle.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.IsProcessInJob.restype = wintypes.BOOL
    k.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    return k


_JOB_OBJECT_BASIC_PROCESS_ID_LIST_CLASS = 3
_SYNCHRONIZE = 0x00100000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WAIT_OBJECT_0 = 0x00000000
_WAIT_TIMEOUT = 0x00000102
_WAIT_FAILED = 0xFFFFFFFF
_ERROR_MORE_DATA = 234
#: Room for this many members in one process-id query; a worker's job holds three (the venv launcher, its interpreter
#: and their console host). A job with more is read as incomplete, never as the first 64.
_MEMBER_QUERY_LIMIT = 64
#: What :meth:`ProcessJob.end_and_confirm` records for a member whose own handle signalled.
ENDED = "ended"


class _ProcessIdList(ctypes.Structure):
    _fields_ = [("NumberOfAssignedProcesses", wintypes.DWORD), ("NumberOfProcessIdsInList", wintypes.DWORD),
                ("ProcessIdList", ctypes.c_size_t * _MEMBER_QUERY_LIMIT)]


@dataclass
class Membership:
    """One reading of a job's members (:meth:`ProcessJob.capture_members`, v0.8.2 Phase 9B-1)."""

    complete: bool  # the OS listed every member and each was opened and proved to be in this job
    members: list  # ``[(pid, handle)]``: each proved a member; the caller owns (and closes) the handles
    problem: str = ""  # why the reading is not complete
    total: Optional[int] = None  # ``TotalProcesses`` when it was read: how many processes have ever joined the job


@dataclass
class JobEnd:
    """How :meth:`ProcessJob.end_and_confirm` went (v0.8.2 Phase 9B-1, independent finding 9A-02)."""

    terminated: bool  # ``TerminateJobObject`` said it ended the job
    members: dict = field(default_factory=dict)  # pid -> :data:`ENDED`, or why that process is not proved ended
    problems: list = field(default_factory=list)  # every reason the retirement is not confirmed

    @property
    def confirmed(self) -> bool:
        """True only when every process the job ever held is proved ended by its own handle (see ``end_and_confirm``)."""
        return self.terminated and not self.problems and all(state == ENDED for state in self.members.values())

    @property
    def problem(self) -> str:
        unended = [f"process {pid} {state}" for pid, state in self.members.items() if state != ENDED]
        return "; ".join([*self.problems, *unended])


class ProcessJob:
    """A Windows Job Object that kills all of its members when terminated or closed."""

    def __init__(self, *, initialization_failed=None) -> None:
        self._k = _kernel32()
        self.handle = self._k.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
        try:
            limits = _ExtendedLimits()
            limits.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            configured = self._k.SetInformationJobObject(self.handle, _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
                                                          ctypes.byref(limits), ctypes.sizeof(limits))
        except BaseException:
            if initialization_failed is not None:
                initialization_failed(self)
            raise
        if not configured:
            error = ctypes.get_last_error()
            if initialization_failed is None:
                self.close()
            else:
                initialization_failed(self)
            raise OSError(error, "SetInformationJobObject failed")

    def assign(self, proc: subprocess.Popen) -> None:
        if not self._k.AssignProcessToJobObject(self.handle, int(proc._handle)):  # type: ignore[attr-defined]
            raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject failed")

    def _last_error(self) -> int:
        return ctypes.get_last_error()

    def terminate(self) -> bool:
        """End every process in the job. True when the kernel says it did (an empty job included); False when the job
        is closed or the call failed (its error is kept as ``terminate_error``)."""
        self.terminate_error = None
        if not self.handle:
            return False
        if self._k.TerminateJobObject(self.handle, _TERMINATE_EXIT_CODE):
            return True
        self.terminate_error = self._last_error()
        return False

    def accounting(self) -> tuple[int, int]:
        """``(members alive now, members ever)``: how a caller confirms that ending the job really ended everything."""
        if not self.handle:
            raise OSError("the job is already closed")
        info = _BasicAccounting()
        if not self._k.QueryInformationJobObject(self.handle, _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION_CLASS,
                                                 ctypes.byref(info), ctypes.sizeof(info), None):
            raise OSError(self._last_error(), "QueryInformationJobObject failed")
        return int(info.ActiveProcesses), int(info.TotalProcesses)

    def capture_members(self) -> Membership:
        """Read the job's members, each by a handle opened only to wait on it and proved to be of a process in this job
        (``IsProcessInJob``), so an id another process has meanwhile been given is never waited on (v0.8.2 Phase 9B-1).

        The reading is *complete* only when the process-id query succeeded, the job's own count of its members equals
        the number listed (and fits the query), every listed process was opened and proved a member, and no process
        joined while it was read (``TotalProcesses`` the same before and after). Anything else is said in ``problem``:
        an empty list is evidence of an empty job only when the OS says so. A process that could not be opened is not
        taken as ended -- nothing here proves that. The caller closes every handle returned; on an exception, the
        handles opened so far are closed here."""
        if not self.handle:
            return Membership(False, [], "the job is already closed")
        members: list = []
        try:
            try:
                _active, total_before = self.accounting()
            except OSError as exc:
                return Membership(False, [], f"its accounting could not be read ({exc})")
            ids = _ProcessIdList()
            if not self._k.QueryInformationJobObject(self.handle, _JOB_OBJECT_BASIC_PROCESS_ID_LIST_CLASS,
                                                     ctypes.byref(ids), ctypes.sizeof(ids), None):
                error = self._last_error()
                why = (f"it has more members than one reading holds ({_MEMBER_QUERY_LIMIT})" if error == _ERROR_MORE_DATA
                       else f"its member list could not be read (error {error})")
                return Membership(False, [], why, total_before)
            assigned, listed = int(ids.NumberOfAssignedProcesses), int(ids.NumberOfProcessIdsInList)
            problems = []
            if listed != assigned or listed > _MEMBER_QUERY_LIMIT:
                problems.append(f"it counts {assigned} member(s) but listed {listed}")
            seen = set()
            for index in range(min(listed, _MEMBER_QUERY_LIMIT)):
                pid = int(ids.ProcessIdList[index])
                if pid in seen:
                    problems.append(f"duplicate process id {pid} in the member list")
                    continue
                seen.add(pid)
                handle = self._k.OpenProcess(_SYNCHRONIZE | _PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                if not handle:
                    problems.append(f"member {pid} could not be opened (error {self._last_error()})")
                    continue
                try:
                    inside = wintypes.BOOL(False)
                    checked = self._k.IsProcessInJob(handle, self.handle, ctypes.byref(inside))
                    error = "" if checked else f"error {self._last_error()}"
                except Exception as exc:  # noqa: BLE001 - this member is unproved; the reading goes on
                    checked, error = False, f"{type(exc).__name__}: {exc}"
                except BaseException:
                    self._k.CloseHandle(handle)
                    raise
                if checked and inside.value:
                    members.append((pid, handle))
                    continue
                self._k.CloseHandle(handle)
                problems.append(f"process {pid} is no longer in the job (its id may now be another process's)" if checked
                                else f"member {pid}'s membership could not be checked ({error})")
            try:
                _active, total = self.accounting()
            except OSError as exc:
                problems.append(f"its accounting could not be read again ({exc})")
                total = None
            if total is not None and total != total_before:
                problems.append(f"{total - total_before} process(es) joined it while it was read")
            return Membership(not problems, members, "; ".join(problems), total if total is not None else total_before)
        except BaseException:
            for _pid, handle in members:
                with contextlib.suppress(Exception):
                    self._k.CloseHandle(handle)
            raise

    def _await_members(self, held: dict, outcome: dict, deadline: float) -> None:
        """Wait for each held member not yet proved ended, all within *deadline* (one budget: each wait gets only what
        is left; once it is spent, each remaining one is still asked once, without waiting). ``WAIT_FAILED`` is kept
        apart from a timeout."""
        for pid, handle in held.items():
            if outcome.get(pid) == ENDED:
                continue
            remaining_ms = max(0, int((deadline - time.monotonic()) * 1000))
            result = self._k.WaitForSingleObject(handle, remaining_ms)
            if result == _WAIT_OBJECT_0:
                outcome[pid] = ENDED
            elif result == _WAIT_TIMEOUT:
                outcome[pid] = "not ended in time"
            elif result == _WAIT_FAILED:
                outcome[pid] = f"could not be waited on (error {self._last_error()})"
            else:
                outcome[pid] = f"gave an unexpected wait answer ({int(result):#x})"

    def end_and_confirm(self, deadline: float, before_terminate: Optional[Callable[[], None]] = None) -> JobEnd:
        """Terminate the job and prove, before *deadline* (``time.monotonic()``), that every process it ever held has
        ended -- each by its own handle signalling, which on Windows comes after the process has released what it
        held (v0.8.2 Phase 8, found natively: the job counts a process ended, and the venv launcher has exited, while
        the interpreter is still ending). v0.8.2 Phase 9B-1 (independent finding 9A-02): confirmed only when

        * the members were read completely before termination (:meth:`capture_members`),
        * ``TerminateJobObject`` succeeded,
        * every member's handle signalled within the one budget,
        * a reading after termination finds no member that is not already held -- one that joined between the first
          reading and termination is opened, proved and waited for too, and one that joined but can no longer be found
          (``TotalProcesses`` grew by more than was found) leaves the result unconfirmed --,
        * and the final accounting shows no active process and a stable lifetime count equal to the distinct
          identities held. An already departed member or one missing from both readings has no handle proof.

        After the first reading the caller may request a graceful exit with the identities still pinned. Termination
        is attempted even if that request fails. Each opened handle has one close attempt. Errors are recorded in
        the result. Closing the job (kill on
        close, :func:`release`) stays the caller's ownership protection; it proves nothing and is not done here."""
        held: dict = {}
        opened: list = []
        outcome: dict = {}
        problems: list = []
        terminated = False

        def read(when: str) -> Optional[Membership]:
            try:
                reading = self.capture_members()
            except Exception as exc:  # noqa: BLE001 - a reading that failed is a reason, never a pass
                problems.append(f"its members could not be read {when} ({type(exc).__name__}: {exc})")
                return None
            if not reading.complete:
                problems.append(f"{when}, {reading.problem}")
            return reading

        def hold(reading: Membership) -> int:
            """Track every opened handle for cleanup and use the first one for each PID's wait.
            Keeping that first handle open prevents PID reuse across the two readings."""
            opened.extend(handle for _pid, handle in reading.members)
            earlier = len(held)
            for pid, handle in reading.members:
                held.setdefault(pid, handle)
            return len(held) - earlier

        try:
            before = read("before it was ended")
            if before is not None:
                hold(before)
            if before_terminate is not None:
                try:
                    before_terminate()
                except Exception as exc:  # noqa: BLE001 - still attempt termination with the held identities
                    problems.append(f"the worker's exit request could not be completed ({exc})")
            terminated = self.terminate()
            if not terminated:
                problems.append("the job could not be terminated"
                                + ("" if self.handle else ": it is already closed")
                                + (f" (error {self.terminate_error})" if self.terminate_error is not None else ""))
            self._await_members(held, outcome, deadline)
            after = read("after it was ended")
            if after is not None:
                found = hold(after)
                if before is not None and before.total is not None and after.total is not None:
                    joined = after.total - before.total
                    if joined > found:
                        problems.append(f"{joined - found} process(es) joined it after it was read and could not be "
                                        "found to wait for")
                self._await_members(held, outcome, deadline)
            try:
                active, total = self.accounting()
                if active:
                    problems.append(f"it still counts {active} active process(es)")
                if total != len(held):
                    problems.append(f"its lifetime count is {total}, but only {len(held)} distinct process(es) were held")
                if after is not None and after.total is not None and total != after.total:
                    problems.append(f"its lifetime count changed from {after.total} to {total} after the last reading")
            except OSError as exc:
                problems.append(f"its accounting could not be read after it was ended ({exc})")
        except Exception as exc:  # noqa: BLE001 - never raises; the reason is the result
            problems.append(f"ending it could not be confirmed ({type(exc).__name__}: {exc})")
        finally:
            for handle in opened:
                with contextlib.suppress(Exception):
                    self._k.CloseHandle(handle)
        return JobEnd(terminated, outcome, problems)

    def close(self) -> None:
        """Closing the last handle kills any member still alive (KILL_ON_JOB_CLOSE)."""
        if self.handle:
            self._k.CloseHandle(self.handle)
            self.handle = None


def _resume(proc: subprocess.Popen) -> None:
    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess(int(proc._handle))  # type: ignore[attr-defined]


class ContainmentUnavailable(RuntimeError):
    """The process could not be placed under the app's control, so it was never allowed to run."""


#: The thread ``shared/child_entry.py`` starts in a class-A child to watch its owner's lifeline.
_LIFELINE_THREAD = "act-lifeline"


def _under_a_lifeline() -> bool:
    """True in a class-A child: a process whose own end is tied to its owner's (macOS)."""
    import threading

    return any(thread.name == _LIFELINE_THREAD for thread in threading.enumerate())


def _posix_owner(cmd: list):
    """The containment owner to start the Python program *cmd* under, or ``None`` to start it as before (POSIX).

    The app window is an owner (``subprocess_utils.enable_containment``). A class-A child becomes one the first time it
    starts an ACT Python child of its own, so that child is tied to it in turn. Anything else -- a program that is not
    Python, a process that is neither -- starts in a new process group as before."""
    if not os.path.basename(str(cmd[0])).lower().startswith("python"):
        return None
    owner = subprocess_utils.containment_owner()
    if owner is None and _under_a_lifeline():
        owner = subprocess_utils.enable_containment()
    return owner


def spawn(cmd: list, *, require_job: bool = False, run=None, **kwargs) -> subprocess.Popen:
    """``subprocess.Popen`` (hidden console) that returns a process whose whole tree can be stopped.

    The returned object carries the job as ``proc.act_job`` (``None`` when there is none). Pass it to
    :func:`kill_tree` to stop everything and :func:`release` once the run is over.

    ``require_job=True`` is for commands that start children of their own (an engine worker's launcher, pip): if
    containment cannot be established the command is **not run** -- a process that was created suspended is killed
    before it executes a single instruction -- and :class:`ContainmentUnavailable` is raised, because an uncontained
    worker could outlive a Cancel and keep the GPU. A single-process command such as ffmpeg may go without.
    """
    if sys.platform != "win32":
        owner = _posix_owner(cmd)
        if owner is not None:
            # v0.8.x P1B (plan section 11.2.2): an ACT-authored Python child of the app window (the optional-setup
            # worker), or of such a child (the pip and the probes that worker runs), is class A -- its own process
            # group, started through ``child_entry.py`` whose first statements watch its owner's lifeline, so it and
            # everything it started end with its owner however the owner ends; the window's end therefore reaches
            # the worker's pip through the worker. Once the window is closing nothing new starts.
            try:
                # *run* (v0.8.x P5-I-R3 remediation 3): the run's ``cancel_check``, so the run's settlement accounts
                # for this worker as it does for its FFmpeg. Contained (macOS) only; nothing changes on Windows.
                proc = owner.popen_python([str(part) for part in cmd], label=os.path.basename(str(cmd[0])), run=run,
                                          **kwargs)
            except RuntimeError as exc:
                if type(exc).__name__ != "ContainmentUnavailable":
                    raise
                raise ContainmentUnavailable(str(exc)) from exc
        else:
            proc = subprocess_utils.popen(cmd, start_new_session=True, **kwargs)
        proc.act_job = None  # type: ignore[attr-defined]
        proc.act_start_time = leader_start_time(proc, owner)  # type: ignore[attr-defined]
        proc.act_owner = owner  # type: ignore[attr-defined]  # who keeps ending it if handed over (remediation 6)
        return proc
    job: Optional[ProcessJob] = None
    try:
        job = ProcessJob()
    except OSError as exc:
        if require_job:
            raise ContainmentUnavailable(f"a Windows Job Object could not be created ({exc})") from exc
    flags = kwargs.pop("creationflags", 0) | subprocess.CREATE_NO_WINDOW | (CREATE_SUSPENDED if job else 0)
    try:
        proc = subprocess_utils.popen(cmd, creationflags=flags, **kwargs)
    except BaseException:
        if job is not None:
            job.close()  # the job handle must not outlive a launch that never happened
        raise
    if job is not None:
        try:
            job.assign(proc)
        except OSError as exc:
            job.close()
            job = None
            if require_job:
                proc.kill()  # still suspended: it has not run a single instruction
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:  # pragma: no cover
                    pass
                raise ContainmentUnavailable(
                    f"the process could not be placed under the app's control ({exc})") from exc
        _resume(proc)  # a process left suspended would hang the caller
    proc.act_job = job  # type: ignore[attr-defined]
    return proc


#: POSIX (v0.8.x P5-D): how long ending a group may take before it counts as not confirmed ended. A SIGKILLed group is
#: empty within milliseconds; the bound keeps a caller's own stop bound (OmniVoice's 4 s Cancel) honest when it is not.
GROUP_END_BOUND_S = 1.5


def leader_start_time(proc: subprocess.Popen, owner=None) -> Optional[tuple[int, int]]:
    """POSIX: the kernel start time of *proc*, just started by :func:`spawn` as the leader of its own process group --
    the one its owner recorded, or read now (nobody can have reaped it yet, so its id is still its own)."""
    from act.runtime.process import ownership as child_ownership

    child = owner.child(proc) if owner is not None else None
    if child is not None and child.start_time is not None:
        return child.start_time
    return child_ownership.process_start_time(proc.pid)


def leads_proved_group(proc: subprocess.Popen) -> bool:
    """True for a POSIX process :func:`spawn` started as the leader of its own group, its start time recorded: its group
    can be ended -- whether or not it is still running -- until it is reaped (v0.8.x P5-D)."""
    return sys.platform != "win32" and isinstance(getattr(proc, "act_start_time", None), tuple)


def _spawned_on_posix(proc: subprocess.Popen) -> bool:
    """True for a POSIX process :func:`spawn` (or a caller recording its identity the same way) started as the leader of
    its own group -- whether or not its start time could be recorded (``act_start_time`` present, perhaps None)."""
    return sys.platform != "win32" and hasattr(proc, "act_start_time")


def identity_unrecorded(proc: subprocess.Popen) -> bool:
    """POSIX (v0.8.x P5-D-R1): True for a process started as the leader of its own group whose kernel start time could
    not be recorded at spawn. Its group can never be proved its own, so it can neither be ended on Cancel nor retired
    before it is reaped: a caller never admits it (:func:`end_unadmitted`). A process started any other way (Windows; a
    test's own ``Popen``) carries no ``act_start_time`` and is not this."""
    return _spawned_on_posix(proc) and not leads_proved_group(proc)


#: POSIX (v0.8.x P5-D-R1): how long a refused process may take to be reaped once it has been killed.
UNADMITTED_REAP_S = 1.0


def end_unadmitted(proc: subprocess.Popen, bound_s: float = UNADMITTED_REAP_S) -> None:
    """POSIX (v0.8.x P5-D-R1): end a process just started that is not admitted (:func:`identity_unrecorded`).

    Its group is NEVER signalled: that needs the proof it lacks. The leader alone is killed through ``Popen``'s own
    guarded ``kill`` -- delivered only while ``poll()`` finds it this process's own unexited child -- before it has run
    anything of its program, then reaped (bounded) and its pipes closed (no reader was started). Never raises."""
    with contextlib.suppress(OSError):
        proc.kill()
    with contextlib.suppress(subprocess.TimeoutExpired, ChildProcessError):
        proc.wait(timeout=bound_s)
    for stream in (proc.stdin, proc.stdout, proc.stderr):
        with contextlib.suppress(OSError, ValueError, AttributeError):
            if stream is not None:
                stream.close()


def leader_exited(proc: subprocess.Popen) -> bool:
    """POSIX: True once *proc* has exited -- observed, NEVER reaped, so its id and its group's stay reserved."""
    from act.runtime.process import ownership as child_ownership

    return child_ownership.has_exited(proc, proc.act_start_time)  # type: ignore[attr-defined]


#: How long a worker's own exit is awaited at the end of its run before it is ended with its group (as released).
LEADER_EXIT_WAIT_S = 10.0


def await_leader_exit(proc: subprocess.Popen, kill, must_stop=None, wait_s: float = LEADER_EXIT_WAIT_S) -> None:
    """POSIX: wait for *proc* to exit, observed without reaping it, at most *wait_s*, then end it with its group
    (*kill*). *must_stop* (v0.8.x P5-I-R3 remediation 3, finding 10) is asked on every look: a run's Cancel arriving
    while its worker finishes (its output already ended) is acted on here -- the worker is told and, past the route's
    grace, ended -- instead of waiting out the whole exit allowance."""
    from act.runtime.process import ownership as child_ownership

    end = time.monotonic() + wait_s
    while not child_ownership.wait_exited(proc, 0.05, proc.act_start_time):  # type: ignore[attr-defined]
        if (must_stop is not None and must_stop()) or time.monotonic() >= end:
            kill(proc)
            return


def end_group(proc: subprocess.Popen, bound_s: float = GROUP_END_BOUND_S) -> str:
    """POSIX (v0.8.x P5-D): SIGKILL every process in the group *proc* leads and confirm that none is left -- only while
    its id is proved *proc*'s own (``child_ownership.end_led_group``). Never reaps; never raises. The answer
    (``child_ownership.GROUP_*``) is kept as ``proc.act_group_end``; once *proc* has been reaped the group can no longer
    be ended, and the answer given before stands (none at all: ``GROUP_UNPROVED``)."""
    from act.runtime.process import ownership as child_ownership

    if proc.returncode is None:
        proc.act_group_end = child_ownership.end_led_group(  # type: ignore[attr-defined]
            proc, proc.act_start_time, bound_s=bound_s)  # type: ignore[attr-defined]
    return getattr(proc, "act_group_end", None) or child_ownership.GROUP_UNPROVED


def group_confirmed_ended(proc: subprocess.Popen) -> bool:
    """POSIX: :func:`end_group` confirmed the group empty (or, development platforms, signalled it)."""
    from act.runtime.process import ownership as child_ownership

    return getattr(proc, "act_group_end", None) in (child_ownership.GROUP_ENDED, child_ownership.GROUP_SIGNALLED)


def hand_over(proc: subprocess.Popen) -> None:
    """POSIX (v0.8.x P5-I-R3 remediation 2, finding 2): a worker whose group could not be confirmed ended is NOT reaped
    by its caller -- an unreaped leader keeps its id, and so its group's, reserved -- and is handed to the containment
    owner, which keeps ending its group (proved) and reaps it only once the group is gone. Never raises."""
    with contextlib.suppress(Exception):
        # The owner that started it (P5-I-R3 remediation 6): a worker of a command-line run belongs to that process's
        # own owner, not the app window's; handed to nobody it was never reaped, and every later run stayed unsettled.
        for owner in (getattr(proc, "act_owner", None), subprocess_utils.containment_owner()):
            if owner is not None and owner.child(proc) is not None:
                owner.forget(proc)
                return


def containment_problem(proc: subprocess.Popen, *, output_open: bool = False) -> Optional[str]:
    """POSIX: why nothing can vouch that *proc* and everything in its group have ended, or None when its group was
    confirmed ended (:func:`end_group`), its output reached its end and it was reaped (``child_ownership.Retired``)."""
    from act.runtime.process import ownership as child_ownership

    group = getattr(proc, "act_group_end", None) or child_ownership.GROUP_UNPROVED
    return child_ownership.Retired(returncode=proc.returncode, group=group, output_open=output_open).problem()


def kill_tree(proc: subprocess.Popen, wait_s: float = 15.0) -> None:
    """Stop the process and every descendant, whether or not the process itself is still running.

    POSIX, for a process :func:`spawn` started (v0.8.x P5-D): its group is ended while its id is proved its own
    (:func:`end_group`), then it is reaped; it is never polled first. One whose start time was not recorded never falls
    back to the older ``poll()``/``killpg()`` route (v0.8.x P5-D-R1): nothing is signalled (``GROUP_UNPROVED``)."""
    job: Optional[ProcessJob] = getattr(proc, "act_job", None)
    if job is not None:
        job.terminate()
    elif _spawned_on_posix(proc):
        end_group(proc, min(wait_s, GROUP_END_BOUND_S))
        if not group_confirmed_ended(proc) and proc.returncode is None:
            # v0.8.x P5-I-R3 remediation 3 (finding 2): never reaped with its group not confirmed ended -- its unreaped
            # id keeps the group reserved, and the owner keeps ending the group and reaps it afterwards.
            hand_over(proc)
            return
    elif proc.poll() is None:
        if sys.platform == "win32":
            subprocess_utils.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                proc.kill()
    try:
        proc.wait(timeout=wait_s)
    except subprocess.TimeoutExpired:  # pragma: no cover - the OS refused; nothing more can be done from here
        pass


def release(proc: subprocess.Popen) -> None:
    """End-of-run cleanup: close the job (which kills any straggler) and forget it."""
    job: Optional[ProcessJob] = getattr(proc, "act_job", None)
    if job is not None:
        job.close()
        proc.act_job = None  # type: ignore[attr-defined]
