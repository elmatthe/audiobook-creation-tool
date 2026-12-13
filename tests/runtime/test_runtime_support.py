"""v0.9.0 P01-B — the engine-neutral runtime support every local engine shares (``act.runtime.support``).

Moved here, unchanged in what they assert, from ``test_qwen3_runtime.py`` (and one from ``test_qwen3_setup.py``) when
the code they test left ``tts/qwen3_runtime.py``: the operating-system file lock (``FileLock``), the machine-wide
guard's mechanism (``MachineGuard``, here with the base class's own words), GPU detection and the scratch-link checks.
The helpers that answer a simulated Windows with this host's real locks and guard live here too; other engine and
lock tests import them. Everything runs offline in temporary directories; no model, engine or network is involved.

v0.9.0 P01-C: the Qwen3 guard's own words and name left with that engine (the base class's twins here remain).
"""

from __future__ import annotations

import contextlib
import os
import sys
import types
from pathlib import Path

import pytest

from act.runtime import support as runtime_support

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="the guard is a Windows named mutex")

#: ``msvcrt.locking`` modes (the values Windows' own module has); production uses only these two.
MSVCRT_LK_UNLCK, MSVCRT_LK_NBLCK = 0, 2


@pytest.fixture
def guard_name():
    """A machine-guard name of this test's own, so the suite never contends with a real copy of the app."""
    import uuid

    return f"AudiobookCreationTool-TEST-{uuid.uuid4().hex}"


@pytest.fixture
def no_gpu(monkeypatch):
    """No driver is asked and no earlier answer is remembered."""
    monkeypatch.setattr(runtime_support, "gpu_probe", lambda: None)
    runtime_support._GPU_CACHE.clear()
    yield
    runtime_support._GPU_CACHE.clear()


# --------------------------------------------------------------------------- #
# Answering a simulated Windows with this host's real locks and guard
# --------------------------------------------------------------------------- #
#: The platform this suite runs on, read at import, before any sandbox answers Windows.
HOST_PLATFORM = sys.platform


def windows_file_locks_on_this_host(monkeypatch) -> None:
    """The sandbox answers Windows, so production's file locks (``runtime_support.FileLock``, ``engine_lease.FileLock``,
    ``optional_setup_health.lock_held``) take their Windows branch: ``msvcrt.locking`` on byte 0 of an open handle.

    On Windows that is the real ``msvcrt``, untouched (its native contention is proved by the Windows controls). Any
    other host has no ``msvcrt`` -- the Windows branch was unreachable there, so every sandboxed install, busy check and
    repair stopped at ``import msvcrt`` instead of reaching what it tests. Off Windows the sandbox therefore supplies an
    ``msvcrt`` whose ``locking`` takes this host's own exclusive, non-blocking ``flock`` on the same descriptor: a real
    operating-system lock with the semantics that branch relies on (one holder per open handle, even inside one process;
    ``LK_NBLCK`` raises ``OSError`` while another handle holds it; released when the handle closes). Only byte 0, one
    byte, in the two modes production uses, is accepted; anything else fails the test rather than being emulated."""
    if os.name == "nt":
        return
    import fcntl

    def locking(fd: int, mode: int, nbytes: int) -> None:
        position = os.lseek(fd, 0, os.SEEK_CUR)
        assert (position, nbytes) == (0, 1), f"msvcrt.locking at byte {position} for {nbytes} bytes: not production's"
        if mode == MSVCRT_LK_NBLCK:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)  # BlockingIOError (an OSError) while another handle holds it
        elif mode == MSVCRT_LK_UNLCK:
            fcntl.flock(fd, fcntl.LOCK_UN)
        else:
            raise AssertionError(f"msvcrt.locking mode {mode} is not one production uses")

    msvcrt = types.ModuleType("msvcrt", "Host-backed stand-in for Windows' msvcrt.locking (test_runtime_support).")
    msvcrt.LK_UNLCK, msvcrt.LK_NBLCK, msvcrt.locking = MSVCRT_LK_UNLCK, MSVCRT_LK_NBLCK, locking
    monkeypatch.setitem(sys.modules, "msvcrt", msvcrt)


def machine_guard_as_on_this_host(monkeypatch) -> None:
    """``runtime_support.MachineGuard`` (every engine's guard) is a ``Global\\`` named kernel mutex, made through kernel32 (``ctypes.WinDLL``): one model
    operation per computer, a Windows-only mechanism. Inside the sandbox's Windows answer a host without kernel32 failed
    at ``ctypes.WinDLL`` wherever an install proved its engine under the guard. Off Windows the guard's ``acquire`` is
    therefore answered as production answers on this host (``scope`` ``"none"``: there is no machine-wide guard here),
    unless the test has steered the guard's own seam (``MachineGuard._kernel32``, as the tests below do): then its
    Windows branch runs against that stand-in kernel, exactly as before. The real mutex is proved natively on Windows.
    A sandboxed test that refuses the guard patches ``acquire`` over this one. On Windows nothing changes."""
    if os.name == "nt":
        return
    acquire = runtime_support.MachineGuard.acquire
    native_kernel32 = runtime_support.MachineGuard.__dict__["_kernel32"]

    def on_this_host(self) -> bool:
        if runtime_support.MachineGuard.__dict__.get("_kernel32") is not native_kernel32:
            return acquire(self)  # steered: the Windows branch, against the test's own kernel
        with pytest.MonkeyPatch.context() as host:
            host.setattr(sys, "platform", HOST_PLATFORM)
            return acquire(self)

    monkeypatch.setattr(runtime_support.MachineGuard, "acquire", on_this_host)  # every engine's guard inherits it


def make_junction(link: Path, target: Path) -> None:
    import subprocess

    link.parent.mkdir(parents=True, exist_ok=True)  # e.g. .venv/engines above the canonical engine; never the link itself
    result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True)
    if result.returncode != 0:
        pytest.skip(f"cannot create a junction here: {result.stdout} {result.stderr}")


# --------------------------------------------------------------------------- #
# GPU detection
# --------------------------------------------------------------------------- #
def test_gpu_detection_asks_the_driver_once_and_treats_a_failure_as_no_gpu(no_gpu, monkeypatch):
    calls = []
    monkeypatch.setattr(runtime_support, "gpu_probe", lambda: calls.append(1) or runtime_support.GpuInfo("X", 1024))
    runtime_support._GPU_CACHE.clear()
    assert runtime_support.detect_gpu() == runtime_support.detect_gpu() == runtime_support.GpuInfo("X", 1024)
    assert len(calls) == 1

    class Boom:
        returncode = 9
        stdout = ""

    monkeypatch.setattr("act.runtime.process.subprocess_utils.run", lambda *a, **k: Boom())
    assert runtime_support._query_nvidia_smi() is None

    def missing(*a, **k):
        raise FileNotFoundError("nvidia-smi")

    monkeypatch.setattr("act.runtime.process.subprocess_utils.run", missing)
    assert runtime_support._query_nvidia_smi() is None


def test_nvidia_smi_output_is_parsed(monkeypatch):
    class Ok:
        returncode = 0
        stdout = "NVIDIA GeForce RTX 5070, 12227\n"

    monkeypatch.setattr("act.runtime.process.subprocess_utils.run", lambda *a, **k: Ok())
    assert runtime_support._query_nvidia_smi() == runtime_support.GpuInfo("NVIDIA GeForce RTX 5070", 12227)


# --------------------------------------------------------------------------- #
# The operating-system lock
# --------------------------------------------------------------------------- #
HOLDER = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from act.runtime import support as runtime_support
lock = runtime_support.FileLock(Path(sys.argv[2]))
assert lock.acquire()
print("held", flush=True)
time.sleep(120)
"""


def hold_in_another_process(path: Path):
    """Another process holding the lock. Started through the job-object spawner, so killing it kills the whole tree
    (a Windows venv python is a launcher with a child, and the CHILD is what holds the lock).

    The holder is a real process of this host, so it is started -- and :func:`stop_holder` ends it -- by this host's own
    containment, whatever a sandbox answers for product policy: a Windows Job Object on Windows (unchanged), and on any
    other host an owned process group whose start time is recorded. Inside the sandbox's Windows answer a Mac reached
    the Job Object branch and failed at ``ctypes.WinDLL`` before any lock was held. The lock itself is not answered: the
    holder takes this host's real lock in its own process, and the caller's refusal and the lock's release after the
    holder is killed are decided by the operating system."""
    from act.runtime.process import job as process_containment

    import subprocess

    with _as_this_host_contains_processes():
        proc = process_containment.spawn([sys.executable, "-c", HOLDER, str(Path(runtime_support.__file__).resolve().parents[2]),
                                          str(path)], stdout=subprocess.PIPE, text=True)
    assert proc.stdout.readline().strip() == "held"
    return proc


@contextlib.contextmanager
def _as_this_host_contains_processes():
    """The real platform for process containment (spawn, kill, release); no change when nothing is simulated."""
    with pytest.MonkeyPatch.context() as host:
        host.setattr(sys, "platform", HOST_PLATFORM)
        yield


def stop_holder(proc, path: Path | None = None) -> None:
    """Kill the holder's whole tree. With ``path``, also wait (bounded) until the operating system has freed its lock:
    the kernel closes a dead process's handles a moment after the tree is torn down, so a check made in the same
    instant can race it. The tests' own assertions still decide whether the lock really became free."""
    import time

    from act.runtime.process import job as process_containment

    with _as_this_host_contains_processes():  # ended by the containment that started it (hold_in_another_process)
        process_containment.kill_tree(proc)
        process_containment.release(proc)
    if path is not None:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            probe = runtime_support.FileLock(path)
            if probe.acquire():
                probe.release()
                return
            time.sleep(0.05)


def test_the_file_lock_excludes_every_other_holder_and_frees_on_release(tmp_path):
    a, b = runtime_support.FileLock(tmp_path / "x.lock"), runtime_support.FileLock(tmp_path / "x.lock")
    assert a.acquire() and a.held and a.acquire()  # re-acquiring your own is a no-op
    assert b.acquire() is False and not b.held
    a.release()
    a.release()  # idempotent
    assert b.acquire() is True
    b.release()


def test_a_lock_held_by_another_process_blocks_us_and_dies_with_that_process(tmp_path):
    path = tmp_path / "other.lock"
    holder = hold_in_another_process(path)
    try:
        assert runtime_support.FileLock(path).acquire() is False
    finally:
        stop_holder(holder, path)
    mine = runtime_support.FileLock(path)
    assert mine.acquire() is True, "the operating system freed the lock when the holder died: nothing is ever stale"
    mine.release()


def test_per_installation_file_locks_alone_never_contended_across_copies(tmp_path):
    """The audit's reproduction, kept as a fact about FileLock: different roots, different files, no contention."""
    a = runtime_support.FileLock(tmp_path / "copy-a" / "inference.lock")
    b = runtime_support.FileLock(tmp_path / "copy-b" / "inference.lock")
    assert a.acquire() and b.acquire()
    a.release()
    b.release()


# --------------------------------------------------------------------------- #
# The machine-wide guard (v0.6.7 audit ACT67-AUD-003, closure review ACT67-CLR-002)
# --------------------------------------------------------------------------- #
class _FakeKernel:
    """Just enough of kernel32 to steer MachineGuard.acquire() down one branch; records every name it is asked for."""

    HANDLE = 0xBEEF

    def __init__(self, *, create_error=None, wait=0x0):
        self.create_error, self.wait = create_error, wait
        self.names: list[str] = []
        self.closed: list = []
        self.released: list = []
        self.error = 0

    def CreateMutexW(self, security, owner, name):  # noqa: N802 - mirrors the Win32 name
        self.names.append(name)
        if self.create_error is not None:
            self.error = self.create_error
            return None
        return self.HANDLE

    def WaitForSingleObject(self, handle, ms):  # noqa: N802
        return self.wait

    def ReleaseMutex(self, handle):  # noqa: N802
        self.released.append(handle)

    def CloseHandle(self, handle):  # noqa: N802
        self.closed.append(handle)


def _steer_guard(monkeypatch, kernel: _FakeKernel) -> None:
    import types

    ctypes_like = types.SimpleNamespace(get_last_error=lambda: kernel.error)
    monkeypatch.setattr(runtime_support.MachineGuard, "_kernel32", staticmethod(lambda: (kernel, ctypes_like)))
    monkeypatch.setattr(runtime_support.sys, "platform", "win32")


@windows_only
def test_the_guard_is_machine_scoped_and_released_idempotently(guard_name):
    guard = runtime_support.MachineGuard(guard_name)
    assert guard.acquire() and guard.held
    assert guard.scope == "machine"
    assert guard.acquire(), "re-acquiring your own is a no-op"
    guard.release()
    guard.release()
    assert not guard.held


def test_off_windows_the_guard_is_an_honest_no_op(monkeypatch, guard_name):
    monkeypatch.setattr(runtime_support.sys, "platform", "darwin")
    guard = runtime_support.MachineGuard(guard_name)
    assert guard.acquire() and guard.scope == "none"
    guard.release()
    assert guard.scope is None


def test_a_global_creation_failure_refuses_and_never_tries_a_local_mutex(monkeypatch, guard_name):
    kernel = _FakeKernel(create_error=6)  # ERROR_INVALID_HANDLE: the name is taken by a different kind of object
    _steer_guard(monkeypatch, kernel)
    guard = runtime_support.MachineGuard(guard_name)
    with pytest.raises(runtime_support.EngineUnavailable, match=r"(?s)could not create.*error 6"):
        guard.acquire()
    assert kernel.names == ["Global\\" + guard_name], "exactly one attempt, in the machine-wide namespace"
    assert not guard.held and guard.scope is None


def test_access_denied_refuses_without_claiming_another_user_is_busy(monkeypatch, guard_name):
    kernel = _FakeKernel(create_error=runtime_support._ERROR_ACCESS_DENIED)
    _steer_guard(monkeypatch, kernel)
    guard = runtime_support.MachineGuard(guard_name)
    assert guard.acquire() is False
    assert kernel.names == ["Global\\" + guard_name], "access denied is not a reason to try the session namespace"
    assert guard.failure == "denied" and not guard.held
    message = guard.refusal_message
    assert message != runtime_support.MachineGuard.BUSY_MESSAGE
    assert "permission" in message and "not started" in message
    assert "is using a voice model" not in message, "it was not shown that anyone is running anything"


def test_a_failed_wait_is_a_failure_not_busy(monkeypatch, guard_name):
    kernel = _FakeKernel(wait=0xFFFFFFFF)  # WAIT_FAILED
    kernel.error = 87
    _steer_guard(monkeypatch, kernel)
    guard = runtime_support.MachineGuard(guard_name)
    with pytest.raises(runtime_support.EngineUnavailable, match="error 87"):
        guard.acquire()
    assert kernel.closed == [kernel.HANDLE] and not guard.held


def test_a_genuinely_held_guard_is_busy_and_says_so(monkeypatch, guard_name):
    kernel = _FakeKernel(wait=0x102)  # WAIT_TIMEOUT
    _steer_guard(monkeypatch, kernel)
    guard = runtime_support.MachineGuard(guard_name)
    assert guard.acquire() is False
    assert guard.failure == "busy" and guard.refusal_message == runtime_support.MachineGuard.BUSY_MESSAGE
    assert kernel.closed == [kernel.HANDLE]


@windows_only
def test_a_real_kernel_name_collision_refuses_instead_of_falling_back_to_local(guard_name):
    """The audit's own reproduction: an Event already owns the Global name, so CreateMutexW fails with
    ERROR_INVALID_HANDLE. The old guard then took a Local mutex and reported success."""
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
    k.CreateEventW.restype = wintypes.HANDLE
    k.OpenMutexW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    k.OpenMutexW.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    event = k.CreateEventW(None, True, False, "Global\\" + guard_name)
    assert event, "the audit-only Event could not be created"
    try:
        guard = runtime_support.MachineGuard(guard_name)
        with pytest.raises(runtime_support.EngineUnavailable, match="could not create"):
            guard.acquire()
        assert not guard.held
        probe = k.OpenMutexW(0x00100000, False, "Local\\" + guard_name)  # SYNCHRONIZE
        if probe:
            k.CloseHandle(probe)
        assert not probe, "no session-scoped mutex was left behind"
    finally:
        k.CloseHandle(event)


# --------------------------------------------------------------------------- #
# Scratch files and links
# --------------------------------------------------------------------------- #
def test_a_link_is_judged_unsafe_whatever_it_points_at_and_is_removed_by_name(tmp_path, monkeypatch):
    plain = tmp_path / "x.part"
    plain.write_bytes(b"abc")
    assert not runtime_support.scratch_is_unsafe(plain)
    monkeypatch.setattr(runtime_support, "is_link", lambda p: Path(p) == plain)  # stands in for a symlink/junction (no privilege needed)
    assert runtime_support.scratch_is_unsafe(plain)
    runtime_support.remove_entry(plain)
    assert not plain.exists()
