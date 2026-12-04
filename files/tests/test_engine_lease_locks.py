"""v0.9.0 P01-B — the engine lease's own locks (``shared.engine_lease``): one lock with two implementations, one order,
all or none, fail closed, never through a link.

Moved here, unchanged in what they assert, from ``test_qwen3_lifecycle_locks.py``: these cases need no engine, only
temporary folders. ``free``, ``ALL_FREE`` and ``wait_free`` look at the general three-lock order (``el.ORDER``).

v0.9.0 P01-C. A plain :class:`engine_lease.Lease` is now the common install lock alone (``setup.lock``); the cases about
the multi-lock mechanism (order, all or none, fail closed) name ``el.ORDER`` explicitly. The lease-level cases of
``test_qwen3_lifecycle_locks.py`` (a busy lock in another process, a holder that dies) now hold OmniVoice's locks and
the install lock through :class:`engine_lease.EnvironmentLease`; its repair cases moved to ``test_venv_recovery.py``.
New: the lease and the install lock no longer take the Qwen3 engine's own ``inference.lock`` and ``engine.lock``.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

from shared import engine_lease as el
from tts import runtime_support
from tts import setup_support

from engine_test_support import all_lease_locks_free, held_by_another_process, lease_free, setup_lock_dir
from test_runtime_support import hold_in_another_process, make_junction, stop_holder


def free(folder: Path) -> dict[str, bool]:
    """Which of the three locks another process could take right now."""
    out = {}
    for name in el.ORDER:
        folder.mkdir(parents=True, exist_ok=True)
        lock = el.FileLock(folder / name)
        out[name] = lock.acquire()
        lock.release()
    return out


ALL_FREE = {name: True for name in el.ORDER}


def wait_free(folder: Path, timeout_s: float = 10.0) -> dict[str, bool]:
    """``free`` once a killed holder's locks are gone. Windows drops them as the process is torn down, which can lag
    the process's own exit slightly; a repair that comes in during that moment is refused (safely) and retried."""
    deadline = time.monotonic() + timeout_s
    while True:
        state = free(folder)
        if state == ALL_FREE or time.monotonic() > deadline:
            return state
        time.sleep(0.05)


# --------------------------------------------------------------------------- #
# The lease mechanism: three locks, one order, all or none
# --------------------------------------------------------------------------- #
def test_one_lock_two_implementations(tmp_path):
    """``engine_lease.FileLock`` and ``runtime_support.FileLock`` are the same lock, whichever takes it first."""
    path = tmp_path / "x.lock"
    theirs, ours = runtime_support.FileLock(path), el.FileLock(path)
    assert theirs.acquire() and not ours.acquire()
    theirs.release()
    assert ours.acquire() and not theirs.acquire()
    ours.release()


def test_locks_are_taken_in_one_order_and_released_in_reverse(tmp_path, monkeypatch):
    seen = []
    real_acquire, real_release = el.FileLock.acquire, el.FileLock.release
    monkeypatch.setattr(el.FileLock, "acquire", lambda self: seen.append(("take", self.path.name)) or real_acquire(self))
    monkeypatch.setattr(el.FileLock, "release",
                        lambda self: (self.held and seen.append(("give", self.path.name))) or real_release(self))
    folder = tmp_path / "repo" / "files" / "runtime-data" / "qwen3"
    with el.Lease(folder, root=tmp_path / "repo", order=el.ORDER) as lease:
        assert lease.held
    assert seen == [("take", n) for n in el.ORDER] + [("give", n) for n in reversed(el.ORDER)]


def test_a_lock_file_that_cannot_be_opened_fails_closed(tmp_path, monkeypatch):
    """Denied (an ACL, a read-only file): not "free", and not "busy" either -- it cannot be checked."""
    folder = tmp_path / "repo" / "files" / "runtime-data" / "qwen3"
    real_open = el.os.open

    def denying_open(path, *args, **kwargs):
        if Path(path).name == el.ENGINE_LOCK:
            raise PermissionError(13, "Access is denied")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(el.os, "open", denying_open)
    lease = el.Lease(folder, root=tmp_path / "repo", order=el.ORDER)
    with pytest.raises(el.Refused) as refused:
        lease.take()
    assert refused.value.reason == el.UNAVAILABLE and refused.value.lock == el.ENGINE_LOCK
    assert "could not check" in str(refused.value) and "Nothing was changed" in str(refused.value)
    monkeypatch.undo()
    assert free(folder) == ALL_FREE  # the two it had taken were given back


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are a Windows mechanism")
def test_a_linked_runtime_folder_is_refused_not_followed(tmp_path):
    root, elsewhere = tmp_path / "repo", tmp_path / "elsewhere"
    (root / "files").mkdir(parents=True)
    elsewhere.mkdir()
    make_junction(root / "files" / "runtime-data", elsewhere)
    with pytest.raises(el.Refused) as refused:
        el.Lease(el.runtime_dir(root), root=root).take()
    assert refused.value.reason == el.UNAVAILABLE and refused.value.lock is None
    assert list(elsewhere.iterdir()) == []  # nothing was created behind the link


def test_the_lease_is_released_when_its_block_raises(tmp_path):
    folder = tmp_path / "repo" / "files" / "runtime-data" / "qwen3"
    with pytest.raises(RuntimeError):
        with el.Lease(folder, root=tmp_path / "repo", order=el.ORDER):
            assert not any(free(folder).values())
            raise RuntimeError("boom")
    assert free(folder) == ALL_FREE


def test_a_plain_lease_is_the_common_install_lock_alone(tmp_path):
    """v0.9.0 P01-C: the default is ``setup.lock`` only, in the words every voice shares; nothing else is created."""
    root = tmp_path / "repo"
    lease = el.Lease(el.runtime_dir(root), root=root)
    assert lease.order == el.SETUP_ORDER == (el.SETUP_LOCK,) and lease.engine == el.SETUP == "setup"
    assert lease.messages is el.SETUP_BUSY_MESSAGES and lease.unavailable == el.SHARED_UNAVAILABLE_MESSAGE
    with lease:
        assert lease.held and lease.taken == [el.SETUP_LOCK]
        assert sorted(p.name for p in el.runtime_dir(root).iterdir()) == [el.SETUP_LOCK]
        assert free(el.runtime_dir(root)) == {el.SETUP_LOCK: False, el.INFERENCE_LOCK: True, el.ENGINE_LOCK: True}
    assert free(el.runtime_dir(root)) == ALL_FREE
    holder = el.FileLock(el.runtime_dir(root) / el.SETUP_LOCK)
    assert holder.acquire()
    try:
        with pytest.raises(el.Refused) as refused:
            el.Lease(el.runtime_dir(root), root=root).take()
    finally:
        holder.release()
    assert (refused.value.lock, refused.value.reason, refused.value.engine) == (el.SETUP_LOCK, el.BUSY, el.SETUP)
    assert refused.value.busy_sentence == el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK]
    assert "Qwen3" not in str(refused.value) and "Nothing was changed" in str(refused.value)


# --------------------------------------------------------------------------- #
# The environment lease against real holders in other processes (v0.9.0 P01-C: from test_qwen3_lifecycle_locks.py,
# now OmniVoice's locks and the install lock)
# --------------------------------------------------------------------------- #
def wait_lease_free(root: Path, timeout_s: float = 10.0) -> dict[str, bool]:
    """:func:`engine_test_support.lease_free` once a killed holder's locks are gone (Windows drops them as the process is
    torn down, which can lag its exit slightly)."""
    deadline = time.monotonic() + timeout_s
    while True:
        state = lease_free(root)
        if state == all_lease_locks_free(root) or time.monotonic() > deadline:
            return state
        time.sleep(0.05)


def test_the_environment_lease_is_the_install_lock_then_omnivoice_s_two(tmp_path):
    root = tmp_path / "repo"
    with el.EnvironmentLease(root) as lease:
        assert lease.held and lease.taken == [(el.SETUP, el.SETUP_LOCK), (el.OMNIVOICE, el.INFERENCE_LOCK),
                                              (el.OMNIVOICE, el.ENGINE_LOCK)]
        assert not any(lease_free(root).values())
    assert lease_free(root) == all_lease_locks_free(root)
    assert sorted(p.name for p in setup_lock_dir(root).iterdir()) == [el.SETUP_LOCK]  # no Qwen3 lock is created


def test_a_busy_omnivoice_lock_in_another_process_refuses_and_takes_nothing(tmp_path):
    root = tmp_path / "repo"
    with held_by_another_process("omnivoice-conversion", root):
        lease = el.EnvironmentLease(root)
        with pytest.raises(el.Refused) as refused:
            lease.take()
        assert refused.value.lock == el.INFERENCE_LOCK and refused.value.reason == el.BUSY
        assert refused.value.engine == el.OMNIVOICE
        assert "conversion" in str(refused.value) and "Nothing was changed" in str(refused.value)
        assert lease.taken == [] and not lease.held
        # setup.lock was taken first and given back; OmniVoice's engine.lock was never reached.
        state = lease_free(root)
        assert state["setup/setup.lock"] and state["omnivoice/engine.lock"] and not state["omnivoice/inference.lock"]
    assert lease_free(root) == all_lease_locks_free(root)


@pytest.mark.parametrize("mode, lock, engine", [
    ("install", el.SETUP_LOCK, el.SETUP),
    ("lease", el.SETUP_LOCK, el.SETUP),
    ("omnivoice-conversion", el.INFERENCE_LOCK, el.OMNIVOICE),
    ("omnivoice-worker", el.ENGINE_LOCK, el.OMNIVOICE),
])
def test_every_holder_of_this_copy_refuses_the_environment_lease_by_its_own_lock(tmp_path, mode, lock, engine):
    root = tmp_path / "repo"
    with held_by_another_process(mode, root):
        with pytest.raises(el.Refused) as refused:
            el.EnvironmentLease(root).take()
    assert (refused.value.lock, refused.value.reason, refused.value.engine) == (lock, el.BUSY, engine)
    assert lease_free(root) == all_lease_locks_free(root)


def test_a_holder_that_dies_releases_every_lock(tmp_path):
    """No stale-lock case: the operating system drops the locks of a killed process."""
    root = tmp_path / "repo"
    with held_by_another_process("lease", root, kill=True):
        assert not any(lease_free(root).values())
    assert wait_lease_free(root) == all_lease_locks_free(root)


# --------------------------------------------------------------------------- #
# v0.9.0 P01-C regression: the Qwen3 engine's own locks are no longer part of any lease or install lock
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name", [el.INFERENCE_LOCK, el.ENGINE_LOCK])
def test_the_old_qwen3_engine_locks_no_longer_refuse_the_lease_or_an_install(tmp_path, monkeypatch, name):
    """``files/runtime-data/qwen3/inference.lock`` and ``engine.lock`` (left on a copy an earlier version used) are held
    by another process: the environment lease and an install still go ahead, and neither file is changed."""
    root = tmp_path / "repo"
    path = setup_lock_dir(root) / name
    path.parent.mkdir(parents=True)
    holder = hold_in_another_process(path)
    try:
        with el.EnvironmentLease(root) as lease:
            assert lease.held
        with el.Lease(el.runtime_dir(root), root=root) as plain:
            assert plain.held
        monkeypatch.setattr(runtime_support, "repo_root", lambda: root)
        install = setup_support.InstallLock()
        install.acquire()
        install.release()
        assert el.FileLock(path).acquire() is False  # the control: it really is held all along
    finally:
        stop_holder(holder, path)


def test_setup_lock_in_that_same_folder_still_refuses_both(tmp_path, monkeypatch):
    """The control for the case above: ``setup.lock`` beside them, held by another process, still refuses."""
    root = tmp_path / "repo"
    path = setup_lock_dir(root) / el.SETUP_LOCK
    path.parent.mkdir(parents=True)
    holder = hold_in_another_process(path)
    try:
        with pytest.raises(el.Refused) as refused:
            el.EnvironmentLease(root).take()
        assert (refused.value.lock, refused.value.engine) == (el.SETUP_LOCK, el.SETUP)
        monkeypatch.setattr(runtime_support, "repo_root", lambda: root)
        with pytest.raises(setup_support.SetupError, match="already being installed or repaired"):
            setup_support.InstallLock().acquire()
    finally:
        stop_holder(holder, path)
    assert not setup_support.InstallLock.held_by_this_thread()
