"""v0.9.0 P01-B — the engine lease's own locks (``shared.engine_lease``): one lock with two implementations, one order,
all or none, fail closed, never through a link.

Moved here, unchanged in what they assert, from ``test_qwen3_lifecycle_locks.py``: these cases need no engine, only
temporary folders. The repair-around-a-running-engine cases there still build a Qwen3 engine and stay with it until
P01-C moves them onto an engine that remains. ``free``, ``ALL_FREE`` and ``wait_free`` are shared with those tests.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

from shared import engine_lease as el
from tts import runtime_support

from test_runtime_support import make_junction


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
# The lease: three locks, one order, all or none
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
    with el.Lease(folder, root=tmp_path / "repo") as lease:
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
    lease = el.Lease(folder, root=tmp_path / "repo")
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
        with el.Lease(folder, root=tmp_path / "repo"):
            assert not any(free(folder).values())
            raise RuntimeError("boom")
    assert free(folder) == ALL_FREE
