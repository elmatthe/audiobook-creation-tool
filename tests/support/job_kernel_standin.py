"""A deterministic stand-in for the Windows kernel calls a worker's Job Object makes (v0.8.2 Phase 9B-1, finding 9A-02).

``act.runtime.process.job.ProcessJob`` makes every kernel call through its ``_k`` attribute and reads the last error through its
own ``_last_error``. :func:`job_with` builds a real ``ProcessJob`` (its production methods, unchanged) whose ``_k`` is a
:class:`StandInKernel`, so the retirement proof's decision paths run on any platform with no process, handle or folder of
the computer touched. Each test states the kernel's answers; the stand-in records every call and every handle it gave out
and took back, so a test can prove that each handle is closed exactly once.

Not a model of Windows: only the documented observable answers the production code reads (the process-id list's two
counts, ``TotalProcesses``/``ActiveProcesses``, ``OpenProcess``, ``IsProcessInJob``, ``TerminateJobObject`` and
``WaitForSingleObject``'s result codes).
"""

from __future__ import annotations

import time
from typing import Optional

WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
WAIT_FAILED = 0xFFFFFFFF
ERROR_ACCESS_DENIED = 5
ERROR_INVALID_PARAMETER = 87
ERROR_MORE_DATA = 234

ACCOUNTING_CLASS = 1
ID_LIST_CLASS = 3
JOB = 0x7A0B


class StandInKernel:
    """The answers of one job's kernel calls, set by the test; every call and handle recorded."""

    def __init__(self, members=(101, 102, 103)) -> None:
        self.members: list[int] = list(members)  # the pids the job lists now
        self.total = len(self.members)  # TotalProcesses: every process that ever joined
        self.active = len(self.members)  # ActiveProcesses before termination
        self.active_after_terminate = 0
        self.error = 0  # what the production code's _last_error() reads
        # Per-call answers (None: the ordinary answer).
        self.query_error: Optional[int] = None  # the id-list query returns FALSE with this error
        self.query_raises: Optional[BaseException] = None
        self.accounting_error: Optional[int] = None
        self.report_assigned: Optional[int] = None  # NumberOfAssignedProcesses, when it differs from the list
        self.report_listed: Optional[int] = None  # NumberOfProcessIdsInList, when it differs from the list
        self.open_error: dict[int, int] = {}  # pid -> OpenProcess fails with this error
        self.not_in_job: set[int] = set()  # IsProcessInJob answers FALSE in its result (an id now another process's)
        self.in_job_error: dict[int, int] = {}  # pid -> IsProcessInJob itself fails
        self.in_job_raises: dict[int, BaseException] = {}
        self.wait_result: dict[int, int] = {}  # pid -> WaitForSingleObject's answer (default: ended once terminated)
        self.wait_error = ERROR_INVALID_PARAMETER  # the error a WAIT_FAILED leaves
        self.terminate_error: Optional[int] = None  # TerminateJobObject returns FALSE with this error
        self.join_while_read: list[int] = []  # joined between the reading's two accounting reads
        self.join_before_terminate: list[int] = []  # joined after the reading, as the job is being terminated
        self.leave_list_on_terminate: set[int] = set()  # no longer listed once the job is terminated
        # Records.
        self.calls: list[tuple] = []
        self.handles: dict[int, int] = {}  # open handle -> pid
        self.closed: list[int] = []
        self.wait_ms: list[int] = []
        self.terminated = 0
        self._next = 0x1000
        self._readings = 0
        self._accounting_reads = 0

    # -- the calls ProcessJob makes ----------------------------------------------------------------------------------
    def QueryInformationJobObject(self, job, info_class, info, size, returned):  # noqa: N802 - the kernel's name
        target = info._obj  # ctypes.byref(structure)
        self.calls.append(("query", info_class))
        if info_class == ACCOUNTING_CLASS:
            self._accounting_reads += 1
            if self.accounting_error is not None:
                self.error = self.accounting_error
                return False
            if self._accounting_reads == 2 and self.join_while_read:
                self._join(self.join_while_read)
                self.join_while_read = []
            target.ActiveProcesses = self.active
            target.TotalProcesses = self.total
            return True
        assert info_class == ID_LIST_CLASS, info_class
        self._readings += 1
        if self.query_raises is not None:
            raise self.query_raises
        if self.query_error is not None:
            self.error = self.query_error
            return False
        listed = list(self.members)
        target.NumberOfAssignedProcesses = len(listed) if self.report_assigned is None else self.report_assigned
        count = len(listed) if self.report_listed is None else self.report_listed
        target.NumberOfProcessIdsInList = count
        for index, pid in enumerate(listed[:min(count, len(target.ProcessIdList))]):
            target.ProcessIdList[index] = pid
        return True

    def _join(self, pids) -> None:
        for pid in pids:
            self.members.append(pid)
            self.total += 1
            self.active += 1

    def OpenProcess(self, access, inherit, pid):  # noqa: N802
        self.calls.append(("open", pid))
        if pid in self.open_error:
            self.error = self.open_error[pid]
            return 0
        handle = self._next
        self._next += 4
        self.handles[handle] = pid
        return handle

    def IsProcessInJob(self, handle, job, result):  # noqa: N802
        pid = self.handles[handle]
        self.calls.append(("in-job", pid))
        if pid in self.in_job_raises:
            raise self.in_job_raises[pid]
        if pid in self.in_job_error:
            self.error = self.in_job_error[pid]
            return False
        result._obj.value = pid not in self.not_in_job
        return True

    def TerminateJobObject(self, job, code):  # noqa: N802
        self.calls.append(("terminate", code))
        if self.join_before_terminate:
            self._join(self.join_before_terminate)
            self.join_before_terminate = []
        self.terminated += 1
        if self.terminate_error is not None:
            self.error = self.terminate_error
            return False
        self.active = self.active_after_terminate
        self.members = [pid for pid in self.members if pid not in self.leave_list_on_terminate]
        return True

    def WaitForSingleObject(self, handle, milliseconds):  # noqa: N802
        pid = self.handles[handle]
        self.calls.append(("wait", pid, milliseconds))
        self.wait_ms.append(milliseconds)
        if pid in self.wait_result:
            result = self.wait_result[pid]
        else:
            result = WAIT_OBJECT_0 if self.terminated and self.terminate_error is None else WAIT_TIMEOUT
        if result == WAIT_FAILED:
            self.error = self.wait_error
        elif result == WAIT_TIMEOUT:
            time.sleep(milliseconds / 1000)  # a timeout is an answer given only once that long has passed
        return result

    def CloseHandle(self, handle):  # noqa: N802
        self.calls.append(("close", handle))
        self.closed.append(handle)
        return True

    # -- what a test reads back --------------------------------------------------------------------------------------
    def process_handles_given(self) -> list[int]:
        return sorted(self.handles)

    def process_handles_closed(self) -> list[int]:
        return sorted(handle for handle in self.closed if handle in self.handles)

    def every_process_handle_closed_once(self) -> bool:
        closed = [handle for handle in self.closed if handle in self.handles]
        return sorted(closed) == sorted(self.handles) and len(set(closed)) == len(closed)


def job_with(kernel: StandInKernel):
    """A real ``ProcessJob`` -- every production method -- whose kernel is *kernel* (none of ``__init__``'s real calls)."""
    from act.runtime.process import job as process_containment

    job = object.__new__(process_containment.ProcessJob)
    job._k = kernel
    job.handle = JOB
    job._last_error = lambda: kernel.error
    return job
