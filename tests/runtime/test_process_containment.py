"""v0.6.7 CP6 — a worker and everything it starts can always be stopped (Windows Job Object).

v0.9.0 P01-B: this was ``test_qwen3_process.py``; the module it tests is ``shared/process_containment.py`` (it was
``tts/qwen3_process.py``) and every local engine, the optional setup and the FFmpeg encodes use it.

These run real processes. The Windows venv ``python.exe`` is a launcher that starts the real interpreter as a child; the
cases below model that arrangement and the harder one Codex raised: the launcher exits while its child lives on holding
the output pipe.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from act.runtime.process import job as process_containment

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Job Objects are a Windows mechanism")


def pid_alive(pid: int) -> bool:
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    return str(pid) in out


def wait_for(path: Path, timeout: float = 20.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists() and path.read_text().strip():
            return path.read_text().strip()
        time.sleep(0.1)
    raise AssertionError(f"{path} was never written")


def wait_dead(pid: int, timeout: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.2)
    return False


PARENT_THEN_CHILD = (
    "import subprocess, sys, time\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "open(sys.argv[1], 'w').write(str(child.pid))\n"
    "{tail}")


@windows_only
def test_killing_the_tree_takes_a_living_parents_child_too(tmp_path):
    marker = tmp_path / "child.pid"
    proc = process_containment.spawn([sys.executable, "-c", PARENT_THEN_CHILD.format(tail="time.sleep(120)\n"), str(marker)])
    try:
        pid = int(wait_for(marker))
        assert pid_alive(pid) and proc.poll() is None
        process_containment.kill_tree(proc)
        assert proc.poll() is not None and wait_dead(pid)
    finally:
        process_containment.release(proc)


@windows_only
def test_killing_the_tree_still_reaches_a_child_whose_parent_already_exited(tmp_path):
    """The launcher can be gone while the real interpreter keeps running with the output pipe open."""
    marker = tmp_path / "child.pid"
    proc = process_containment.spawn([sys.executable, "-c", PARENT_THEN_CHILD.format(tail=""), str(marker)],
                    stdout=subprocess.PIPE, text=True)
    try:
        pid = int(wait_for(marker))
        proc.wait(timeout=20)  # the parent is gone...
        assert proc.poll() is not None and pid_alive(pid)  # ...and its child is not
        process_containment.kill_tree(proc)  # taskkill /T could not find this child; the job can
        assert wait_dead(pid)
    finally:
        process_containment.release(proc)


@windows_only
def test_the_pipe_reaches_eof_once_the_whole_tree_is_killed(tmp_path):
    """A reader blocked on the worker's stdout must be released by the kill, not wait for a grandchild."""
    marker = tmp_path / "child.pid"
    code = PARENT_THEN_CHILD.format(tail="").replace("subprocess.Popen([sys.executable,",
                                                     "subprocess.Popen([sys.executable,") + "\n"
    proc = process_containment.spawn([sys.executable, "-c", code, str(marker)], stdout=subprocess.PIPE, text=True)
    try:
        wait_for(marker)
        proc.wait(timeout=20)
        process_containment.kill_tree(proc)
        started = time.monotonic()
        assert proc.stdout.read() == ""  # EOF arrives: no process holds the pipe any more
        assert time.monotonic() - started < 10
    finally:
        process_containment.release(proc)


@windows_only
def test_releasing_the_job_kills_any_straggler(tmp_path):
    marker = tmp_path / "child.pid"
    proc = process_containment.spawn([sys.executable, "-c", PARENT_THEN_CHILD.format(tail="time.sleep(120)\n"), str(marker)])
    pid = int(wait_for(marker))
    process_containment.release(proc)  # KILL_ON_JOB_CLOSE: closing the last handle is enough
    assert wait_dead(pid) and wait_dead(proc.pid)
    assert getattr(proc, "act_job") is None
    process_containment.release(proc)  # idempotent


@windows_only
def test_a_spawned_process_runs_normally_and_is_not_left_suspended(tmp_path):
    proc = process_containment.spawn([sys.executable, "-c", "print('hello from the worker')"], stdout=subprocess.PIPE, text=True)
    try:
        out, _ = proc.communicate(timeout=30)
        assert out.strip() == "hello from the worker" and proc.returncode == 0
        assert proc.act_job is not None  # it really was placed in a job
    finally:
        process_containment.release(proc)


@windows_only
def test_if_the_job_cannot_be_created_the_process_still_runs_and_the_older_kill_route_works(tmp_path, monkeypatch):
    def refuse():
        raise OSError(5, "access denied")

    monkeypatch.setattr(process_containment, "ProcessJob", refuse)
    marker = tmp_path / "child.pid"
    proc = process_containment.spawn([sys.executable, "-c", PARENT_THEN_CHILD.format(tail="time.sleep(120)\n"), str(marker)])
    try:
        pid = int(wait_for(marker))
        assert proc.act_job is None  # no job: the process was started normally, not left suspended
        process_containment.kill_tree(proc)  # falls back to taskkill /T, which works while the parent is alive
        assert proc.poll() is not None and wait_dead(pid)
    finally:
        process_containment.release(proc)


@windows_only
def test_a_failure_to_assign_the_job_does_not_leave_the_process_suspended(tmp_path, monkeypatch):
    real = process_containment.ProcessJob

    class FailsToAssign(real):
        def assign(self, proc):
            raise OSError(5, "already in a job that forbids nesting")

    monkeypatch.setattr(process_containment, "ProcessJob", FailsToAssign)
    proc = process_containment.spawn([sys.executable, "-c", "print('ran')"], stdout=subprocess.PIPE, text=True)
    try:
        out, _ = proc.communicate(timeout=30)
        assert out.strip() == "ran" and proc.act_job is None
    finally:
        process_containment.release(proc)


@windows_only
def test_a_command_that_must_be_contained_is_not_run_when_the_job_cannot_be_created(tmp_path, monkeypatch):
    def refuse():
        raise OSError(5, "access denied")

    monkeypatch.setattr(process_containment, "ProcessJob", refuse)
    ran = tmp_path / "ran.txt"
    with pytest.raises(process_containment.ContainmentUnavailable, match="Job Object could not be created"):
        process_containment.spawn([sys.executable, "-c", f"open(r'{ran}', 'w').write('ran')"], require_job=True)
    time.sleep(1.0)
    assert not ran.exists(), "an uncontained worker must never get to run"


@windows_only
def test_a_command_that_must_be_contained_is_killed_unstarted_when_the_job_refuses_it(tmp_path, monkeypatch):
    """Codex finding: a refused assignment used to resume the process uncontained, so Cancel could not stop it."""
    real = process_containment.ProcessJob

    class RefusesToAssign(real):
        def assign(self, proc):
            self.proc = proc
            raise OSError(5, "the process is already in a job that forbids nesting")

    monkeypatch.setattr(process_containment, "ProcessJob", RefusesToAssign)
    # Its first statement writes to its own output pipe: any instruction it ran would leave "ran" there. (An inert stand-in
    # by construction, D-R2-8 class A: the process is terminated while suspended, before any accounting could start.)
    code = "import sys; sys.stdout.write('ran'); sys.stdout.flush(); import time; time.sleep(60)"
    spawned = []
    original_popen = process_containment.subprocess_utils.popen

    def tracking_popen(cmd, **kwargs):
        proc = original_popen(cmd, **kwargs)
        spawned.append(proc)
        return proc

    monkeypatch.setattr(process_containment.subprocess_utils, "popen", tracking_popen)
    with pytest.raises(process_containment.ContainmentUnavailable, match="could not be placed under the app's control"):
        process_containment.spawn([sys.executable, "-c", code], require_job=True, stdout=subprocess.PIPE)
    proc = spawned[0]
    assert proc.poll() is not None, "the suspended process was terminated"
    assert proc.stdout.read() == b"", "it never executed a single instruction"
    proc.stdout.close()


@windows_only
def test_a_failed_launch_does_not_leak_the_job_handle(tmp_path, monkeypatch):
    """Codex finding: Popen raising (the executable vanished, execution blocked) used to leak the new job."""
    real = process_containment.ProcessJob
    created = []

    class Tracked(real):
        def __init__(self):
            super().__init__()
            self.closed = False
            created.append(self)

        def close(self):
            self.closed = True
            super().close()

    monkeypatch.setattr(process_containment, "ProcessJob", Tracked)
    for _ in range(3):
        with pytest.raises(FileNotFoundError):
            process_containment.spawn([str(tmp_path / "no-such-program.exe")], require_job=True)
    assert len(created) == 3 and all(job.closed for job in created)


@windows_only
def test_a_single_process_command_may_go_without_a_job_but_is_still_resumed(tmp_path, monkeypatch):
    class RefusesToAssign(process_containment.ProcessJob):
        def assign(self, proc):
            raise OSError(5, "nested")

    monkeypatch.setattr(process_containment, "ProcessJob", RefusesToAssign)
    proc = process_containment.spawn([sys.executable, "-c", "print('ffmpeg-like')"], stdout=subprocess.PIPE, text=True)
    try:
        out, _ = proc.communicate(timeout=30)
        assert out.strip() == "ffmpeg-like" and proc.act_job is None
    finally:
        process_containment.release(proc)


@pytest.mark.skipif(sys.platform != "win32", reason="the launcher/child arrangement is the Windows venv's")
def test_killing_a_worker_takes_its_children_too(tmp_path):
    """The Windows venv python.exe is a launcher that starts the real interpreter; both must die. (v0.9.0 P01-B: moved
    from test_qwen3_synth.py, where it went through ``qwen3_synth.kill_process_tree``, which is this ``kill_tree``.)"""
    child_pid = tmp_path / "child.pid"
    code = (
        "import subprocess, sys, time\n"
        f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open(r'{child_pid}', 'w').write(str(child.pid))\n"
        "time.sleep(120)\n")
    proc = subprocess.Popen([sys.executable, "-c", code])
    deadline = time.monotonic() + 20
    while not child_pid.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    pid = int(child_pid.read_text())
    assert pid_alive(pid)
    process_containment.kill_tree(proc)
    deadline = time.monotonic() + 15
    while pid_alive(pid) and time.monotonic() < deadline:
        time.sleep(0.2)
    assert proc.poll() is not None and not pid_alive(pid)


# --------------------------------------------------------------------------- #
#  v0.8.2 Phase 9B-1 (independent finding 9A-02): what proves a job's retirement
#
#  Each case runs the production ProcessJob methods against a stand-in kernel (job_kernel_standin.py): no process,
#  handle or folder of this computer is touched, so they run on every platform. Retirement is confirmed only when the
#  job's members were read completely (the OS's two counts agree, every listed process was opened and proved a member,
#  and nothing joined while it was read), the job was really terminated, every member's own handle signalled within one
#  shared budget, nothing joined afterwards that is not accounted for, and the job then has no active process. Anything
#  less is reported, never taken as done.
# --------------------------------------------------------------------------- #
import job_kernel_standin as ks  # noqa: E402

BUDGET_S = 0.3


def _end(kernel, budget_s: float = BUDGET_S):
    job = ks.job_with(kernel)
    ending = job.end_and_confirm(time.monotonic() + budget_s)
    return job, ending


def test_a_complete_membership_that_all_ended_is_confirmed_and_every_handle_is_closed_once():
    kernel = ks.StandInKernel([101, 102, 103])
    _job, ending = _end(kernel)
    assert ending.confirmed and ending.terminated and not ending.problem
    assert ending.members == {101: "ended", 102: "ended", 103: "ended"}
    assert kernel.terminated == 1
    assert len(kernel.process_handles_given()) >= 3 and kernel.every_process_handle_closed_once()


@pytest.mark.parametrize("members", [[101], []], ids=["some-still-listed", "none-still-listed"])
def test_a_previously_departed_job_member_has_no_signalled_process_proof(members):
    kernel = ks.StandInKernel(members)
    kernel.total += 1  # one member had already left the PID list before retirement began
    _job, ending = _end(kernel)
    assert ending.terminated and not ending.confirmed
    assert "lifetime count" in ending.problem
    assert kernel.every_process_handle_closed_once()


def test_a_duplicate_pid_in_one_reading_is_not_a_complete_snapshot():
    kernel = ks.StandInKernel([101, 101, 102])
    kernel.total = 2
    _job, ending = _end(kernel)
    assert not ending.confirmed and "duplicate" in ending.problem
    assert kernel.every_process_handle_closed_once()


def test_a_job_proved_empty_by_the_os_is_confirmed():
    kernel = ks.StandInKernel([])
    _job, ending = _end(kernel)
    assert ending.confirmed and ending.members == {} and kernel.terminated == 1
    assert kernel.process_handles_given() == []


@pytest.mark.parametrize("why", ["query-fails", "more-data", "query-raises"])
def test_a_membership_that_could_not_be_read_is_never_confirmed_and_the_job_is_still_ended(why):
    kernel = ks.StandInKernel([101, 102, 103])
    if why == "query-fails":
        kernel.query_error = ks.ERROR_ACCESS_DENIED
    elif why == "more-data":
        kernel.query_error = ks.ERROR_MORE_DATA
    else:
        kernel.query_raises = OSError(5, "stand-in refusal")
    _job, ending = _end(kernel)
    assert not ending.confirmed and ending.problem
    assert kernel.terminated == 1, "an unreadable membership never stops the job being ended"
    assert kernel.every_process_handle_closed_once()


@pytest.mark.parametrize("assigned, listed", [(3, 0), (3, 1), (70, 64), (2, 3)],
                         ids=["advertised-but-empty", "partial", "overflow", "more-listed-than-assigned"])
def test_a_list_whose_counts_disagree_is_incomplete_even_when_what_it_held_ended(assigned, listed):
    kernel = ks.StandInKernel([101, 102, 103])
    kernel.report_assigned, kernel.report_listed = assigned, listed
    _job, ending = _end(kernel)
    assert not ending.confirmed and "listed" in ending.problem
    assert all(state == "ended" for state in ending.members.values()), "what it held signalled: still not complete"
    assert kernel.every_process_handle_closed_once()


@pytest.mark.parametrize("why", ["open-fails", "not-in-the-job", "membership-check-fails", "membership-check-raises"])
def test_a_member_whose_identity_cannot_be_proved_leaves_the_retirement_unconfirmed(why):
    kernel = ks.StandInKernel([101, 102, 103])
    if why == "open-fails":
        kernel.open_error[102] = ks.ERROR_INVALID_PARAMETER
    elif why == "not-in-the-job":
        kernel.not_in_job.add(102)
    elif why == "membership-check-fails":
        kernel.in_job_error[102] = ks.ERROR_ACCESS_DENIED
    else:
        kernel.in_job_raises[102] = OSError(6, "stand-in invalid handle")
    _job, ending = _end(kernel)
    assert not ending.confirmed and "102" in ending.problem
    assert 102 not in ending.members, "a process not proved a member is never waited on as if it were one"
    assert kernel.terminated == 1 and kernel.every_process_handle_closed_once()


def test_a_process_that_joined_while_the_members_were_read_is_not_a_complete_reading():
    kernel = ks.StandInKernel([101, 102])
    kernel.join_while_read = [104]
    _job, ending = _end(kernel)
    assert not ending.confirmed and "joined" in ending.problem
    assert kernel.every_process_handle_closed_once()


def test_a_process_that_joined_before_termination_and_is_still_listed_is_waited_for_too():
    kernel = ks.StandInKernel([101, 102])
    kernel.join_before_terminate = [104]
    _job, ending = _end(kernel)
    assert ending.confirmed, ending.problem
    assert ending.members == {101: "ended", 102: "ended", 104: "ended"}
    assert kernel.every_process_handle_closed_once()


def test_a_process_that_joined_before_termination_and_left_the_list_cannot_be_accounted_for():
    kernel = ks.StandInKernel([101, 102])
    kernel.join_before_terminate = [104]
    kernel.leave_list_on_terminate = {104}
    _job, ending = _end(kernel)
    assert not ending.confirmed and "joined" in ending.problem and 104 not in ending.members
    assert kernel.every_process_handle_closed_once()


def test_a_failed_termination_is_never_confirmed_even_when_every_member_ended():
    kernel = ks.StandInKernel([101, 102])
    kernel.terminate_error = ks.ERROR_ACCESS_DENIED
    kernel.wait_result = {101: ks.WAIT_OBJECT_0, 102: ks.WAIT_OBJECT_0}
    _job, ending = _end(kernel)
    assert not ending.confirmed and not ending.terminated and "terminat" in ending.problem
    assert kernel.every_process_handle_closed_once()


def test_an_unsignalled_member_is_a_timeout_within_one_shared_budget_not_one_per_process():
    kernel = ks.StandInKernel([101, 102, 103])
    kernel.wait_result = {101: ks.WAIT_TIMEOUT, 102: ks.WAIT_TIMEOUT, 103: ks.WAIT_TIMEOUT}
    began = time.monotonic()
    _job, ending = _end(kernel, budget_s=0.2)
    assert time.monotonic() - began < 2.0
    assert not ending.confirmed and set(ending.members.values()) == {"not ended in time"}
    assert sum(kernel.wait_ms) <= 200 * 2, "every wait shares the one budget (each later wait gets only what is left)"
    assert kernel.every_process_handle_closed_once()


def test_a_failed_wait_is_reported_as_such_not_as_a_timeout():
    kernel = ks.StandInKernel([101, 102])
    kernel.wait_result = {102: ks.WAIT_FAILED}
    _job, ending = _end(kernel)
    assert not ending.confirmed
    assert ending.members[101] == "ended" and ending.members[102].startswith("could not be waited on")
    assert "error 87" in ending.members[102]
    assert kernel.every_process_handle_closed_once()


def test_a_job_that_still_counts_an_active_process_is_not_confirmed():
    kernel = ks.StandInKernel([101])
    kernel.active_after_terminate = 1
    _job, ending = _end(kernel)
    assert not ending.confirmed and "active" in ending.problem


def test_a_closed_job_proves_nothing():
    kernel = ks.StandInKernel([101])
    job = ks.job_with(kernel)
    job.handle = None
    ending = job.end_and_confirm(time.monotonic() + BUDGET_S)
    assert not ending.confirmed and not ending.terminated and kernel.process_handles_given() == []


def test_a_reading_returns_proved_members_and_says_why_one_is_incomplete():
    kernel = ks.StandInKernel([101, 102, 103])
    kernel.open_error[103] = ks.ERROR_INVALID_PARAMETER
    job = ks.job_with(kernel)
    reading = job.capture_members()
    try:
        assert not reading.complete and "103" in reading.problem
        assert [pid for pid, _handle in reading.members] == [101, 102]
        assert reading.total == 3
    finally:
        for _pid, handle in reading.members:
            kernel.CloseHandle(handle)
    assert kernel.every_process_handle_closed_once()


def test_terminate_reports_whether_the_kernel_did_it():
    kernel = ks.StandInKernel([101])
    job = ks.job_with(kernel)
    assert job.terminate() is True
    kernel.terminate_error = ks.ERROR_ACCESS_DENIED
    assert job.terminate() is False
    job.handle = None
    assert job.terminate() is False
