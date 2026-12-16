"""The right to move a separately installed voice engine: every lock that says it is in use, taken together or not at all.

v0.7.0 P04C (plan Revision 2 §5.5). P04B proved natively that renaming the app's ``.venv`` aside is NOT stopped by an
engine worker running from inside it (then ``.venv/engines/qwen3``): Windows lets a folder be renamed while programs
inside it are mapped into memory. Nothing the file system does can be relied on here; the only thing that can is the
locks the engines' own users hold. All of them use ``act.runtime.support.FileLock``'s protocol -- a non-blocking
exclusive lock on the first byte -- so this module and the app's engine code see one lock, not two:

* ``setup.lock`` -- the one lock EVERY optional install or repair of this copy takes first (Kokoro, OmniVoice and
  the spaCy model: ``act.runtime.setup.downloads.InstallLock`` and ``act.features.tts.engines.omnivoice.setup.InstallLock``). It lives in
  ``files/runtime-data/locks/`` (:func:`setup_lock_dir`, the one definition of its place:
  ``act.runtime.support.setup_lock_path`` derives from it). v0.9.0 P01-E moved it there from
  ``files/runtime-data/qwen3/``, its home from v0.6.7, for every holder at once; nothing takes the old file any more,
  and a copy of it an earlier version created is left where it is, untouched.
* OmniVoice's ``inference.lock`` -- held by every OmniVoice conversion or engine check of this copy for its whole run;
* OmniVoice's ``engine.lock`` -- held by the OmniVoice worker process itself for as long as it runs, so even a worker
  whose app has gone is seen.

:class:`EnvironmentLease` is the right to move the app's ``env/.venv`` (which may still hold an OmniVoice engine an earlier
version built at ``.venv/engines/omnivoice``): ``setup.lock``, then OmniVoice's two, all or none. It is taken whether or
not an engine is installed: an install may be about to create its folder. A :class:`Lease` takes its locks in order,
never waits, and on any refusal releases what it took (reverse order) and says which one refused. The operating system
drops every one of them when its process ends, however it ends, so there is no stale-lock case. The machine-wide
``MachineGuard`` is deliberately not one of them: it keeps every copy of the app to one model on the GPU at a time and
protects no file of this copy.

The Kokoro environment lives outside ``env/.venv`` (``env/.venv-engines/kokoro``); its worker and every change of it hold its
own runtime-use lock (:func:`take_runtime_lock`), not this lease. (Chatterbox Turbo's did the same until v0.9.0 P01-D;
its ``files/runtime-data/chatterbox/engine.lock``, where an earlier version created it, is left where it is.)

**v0.9.0 P01-C.** Until then the lease also took the Qwen3 engine's own ``inference.lock`` and ``engine.lock`` (beside
``setup.lock``). Nothing that could hold them is left in the app, so they are no longer taken; the files an earlier
version created are left where they are.

Standard library only: the bootstrap runs it on a base interpreter before any environment exists, and the worker
runs in the engine's own environment. Taking a lock creates its (empty) file; nothing else is written or removed.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from act.core import paths
from act.runtime.env import venv_layout

SETUP_LOCK = "setup.lock"
INFERENCE_LOCK = "inference.lock"
ENGINE_LOCK = "engine.lock"
#: The one order every holder of more than one of them takes them in: the common install lock first, then an engine's
#: own runtime folder's ``inference.lock`` and ``engine.lock`` (``act.features.tts.engines.omnivoice.setup.InstallLock`` and this lease).
ORDER = (SETUP_LOCK, INFERENCE_LOCK, ENGINE_LOCK)

#: The common install lock alone: what :class:`EnvironmentLease` takes from the shared setup folder (v0.9.0 P01-C).
SETUP_ORDER = (SETUP_LOCK,)

BUSY = "busy"
UNAVAILABLE = "unavailable"

#: What to tell a person when the common install lock is held by someone else. ``setup.lock`` is the one lock EVERY
#: optional install or repair of this copy holds, so its sentence names no engine. Every refusal ends the same way:
#: nothing was changed.
SETUP_BUSY_MESSAGES = {
    SETUP_LOCK: "Voices of this copy of the app are being installed or repaired right now.",
}
NOTHING_CHANGED = ("Nothing was changed. Let it finish, or cancel it and close the app, then run this again.")
#: The common install lock could not be checked at all (the words every platform has used since v0.9.0 P01-C; until then
#: Windows named the Qwen3 voices, whose own locks shared that folder).
SHARED_UNAVAILABLE_MESSAGE = ("The app could not check whether voices of this copy are being installed or repaired "
                              "({detail}), so the environment was left exactly as it was. Nothing was changed.")

#: Whose lock refused (:attr:`Refused.engine`): the common install lock every voice shares, or OmniVoice's own.
SETUP = "setup"
OMNIVOICE = "omnivoice"
#: OmniVoice's own two locks, in its own runtime folder, taken after ``setup.lock``. Its installs and repairs are
#: already covered by ``setup.lock``, which ``act.features.tts.engines.omnivoice.setup.InstallLock`` takes first.
OMNIVOICE_ORDER = (INFERENCE_LOCK, ENGINE_LOCK)
OMNIVOICE_BUSY_MESSAGES = {
    INFERENCE_LOCK: "An OmniVoice conversion or engine check is running right now.",
    ENGINE_LOCK: "The OmniVoice voice engine is still running (a conversion that has not stopped yet).",
}
OMNIVOICE_UNAVAILABLE_MESSAGE = ("The app could not check whether the OmniVoice voices are in use ({detail}), so the "
                                 "environment was left exactly as it was. Nothing was changed.")


def setup_lock_dir(repo_root) -> Path:
    """The folder of the common install lock of the copy at *repo_root*: ``files/runtime-data/locks/`` (v0.9.0 P01-E;
    ``files/runtime-data/qwen3/`` until then). The one definition of that place: every holder -- this module's
    :class:`EnvironmentLease`, ``act.runtime.setup.downloads.InstallLock``, ``act.features.tts.engines.omnivoice.setup.InstallLock`` and the setup
    health's busy check, through ``act.runtime.support.setup_lock_path`` -- resolves the same file."""
    return paths.runtime_data_dir(repo_root) / "locks"


def setup_lock_path(repo_root) -> Path:
    """``setup.lock`` of the copy at *repo_root* (:func:`setup_lock_dir`)."""
    return setup_lock_dir(repo_root) / SETUP_LOCK


def omnivoice_runtime_dir(repo_root) -> Path:
    """``files/runtime-data/omnivoice/`` of the copy at *repo_root* (``act.features.tts.engines.omnivoice.runtime.runtime_dir``)."""
    return paths.runtime_data_dir(repo_root) / "omnivoice"


class FileLock:
    """``act.runtime.support.FileLock``'s protocol: a non-blocking exclusive lock on byte 0, held while this is open.

    ``acquire`` returns True or False for held/busy and raises ``OSError`` when the lock file cannot be opened at all,
    so a caller can tell "someone has it" from "it cannot be checked".
    """

    def __init__(self, path) -> None:
        self.path = Path(path)
        self._fd: Optional[int] = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> bool:
        if self._fd is not None:
            return True
        fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR)
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def release(self) -> None:
        if self._fd is None:
            return
        fd, self._fd = self._fd, None
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        finally:
            os.close(fd)


class Refused(Exception):
    """The lease was not granted. ``lock`` names the lock that refused (``None`` when the folder itself was unusable),
    ``reason`` is :data:`BUSY` or :data:`UNAVAILABLE`, ``engine`` says whose lock it was (:data:`SETUP`, the common
    install lock, or :data:`OMNIVOICE`; a runtime-use lock names its own engine), ``busy_sentence`` is that lock's own
    sentence when it was busy (else ``None``), and the message is fit to show a non-technical user."""

    def __init__(self, message: str, *, lock: Optional[str], reason: str, engine: str = SETUP,
                 busy_sentence: Optional[str] = None) -> None:
        super().__init__(message)
        self.lock = lock
        self.reason = reason
        self.engine = engine
        self.busy_sentence = busy_sentence


class Lease:
    """All the named locks in one folder of one copy, or none of them (by default the common install lock alone).

    *folder* is the lock folder (by default that copy's :func:`setup_lock_dir`); *root* is the copy's own folder, which
    bounds where the lock folder may be reached from. A link anywhere between them is refused rather than followed: the
    locks must be the files the engines' users lock, not a redirect. *order*, *messages*, *unavailable* and *engine* name
    another set of locks and its words (OmniVoice's, through :class:`EnvironmentLease`).
    """

    def __init__(self, folder, *, root, order: tuple[str, ...] = SETUP_ORDER, messages: Optional[dict] = None,
                 unavailable: str = SHARED_UNAVAILABLE_MESSAGE, engine: str = SETUP) -> None:
        self.folder = Path(folder)
        self.root = Path(root)
        self.order = tuple(order)
        self.messages = SETUP_BUSY_MESSAGES if messages is None else messages
        self.unavailable = unavailable
        self.engine = engine
        self._locks = [FileLock(self.folder / name) for name in self.order]
        self.taken: list[str] = []

    @property
    def held(self) -> bool:
        return len(self.taken) == len(self.order)

    def take(self) -> None:
        """Every lock of *order*, in that order, or raise :class:`Refused` holding none. (Not named ``acquire``: the bootstrap's
        call-graph guards reserve that name for FFmpeg acquisition, which no repair may reach.)"""
        if self.held:
            return
        try:
            linked = venv_layout.unsafe_component(self.root, self.folder)
            if linked is not None:
                raise Refused(self.unavailable.format(detail=f"{linked.name} is a link or lies outside the app "
                                                             "folder"), lock=None, reason=UNAVAILABLE,
                              engine=self.engine)
            self.folder.mkdir(parents=True, exist_ok=True)
            linked = venv_layout.unsafe_component(self.root, self.folder)  # nothing appeared behind it meanwhile
            if linked is not None:
                raise Refused(self.unavailable.format(detail=f"{linked.name} is a link"), lock=None,
                              reason=UNAVAILABLE, engine=self.engine)
            for name, lock in zip(self.order, self._locks):
                try:
                    got = lock.acquire()
                except OSError as exc:
                    raise Refused(self.unavailable.format(detail=f"{name}: {exc.strerror or exc}"), lock=name,
                                  reason=UNAVAILABLE, engine=self.engine) from exc
                if not got:
                    raise Refused(f"{self.messages[name]} {NOTHING_CHANGED}", lock=name, reason=BUSY,
                                  engine=self.engine, busy_sentence=self.messages[name])
                self.taken.append(name)
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        for lock in reversed(self._locks):
            lock.release()
        self.taken.clear()

    def __enter__(self) -> "Lease":
        self.take()
        return self

    def __exit__(self, *exc) -> None:
        self.release()


#: v0.8.2 Phase 5D: how long a starting worker keeps asking for its engine's runtime-use lock. The operating system
#: frees a lock when its holder ends, but Windows does so asynchronously once the process is gone (``LockFileEx``), so
#: the worker the host starts right after a Cancel can find its predecessor's lock for a moment. Never a wait for a
#: worker or an install that is really running: those keep the lock far longer, and the newcomer is then refused.
RUNTIME_LOCK_WAIT_S = 3.0
RUNTIME_LOCK_POLL_S = 0.05


def take_runtime_lock(path, *, engine: str, busy: str, unavailable: str, wait_s: float = 0.0) -> FileLock:
    """The runtime-use lock of an engine's own environment (``files/runtime-data/<engine>/engine.lock``, v0.8.2 Phases
    5C/5D), held, or :class:`Refused` -- never ignored. A running worker holds it for its whole life and every change
    of that environment (a build, a repair, an install into it) holds it while it works, so neither runs under the
    other. *busy* is the sentence for a lock someone else holds (after *wait_s*, see :data:`RUNTIME_LOCK_WAIT_S`);
    *unavailable* (with ``{detail}``) for a lock that cannot be checked at all, which is a refusal too."""
    import time

    lock = FileLock(path)
    deadline = time.monotonic() + max(0.0, wait_s)
    while True:
        try:
            lock.path.parent.mkdir(parents=True, exist_ok=True)
            if lock.acquire():
                return lock
        except OSError as exc:
            raise Refused(unavailable.format(detail=exc.strerror or exc), lock=ENGINE_LOCK, reason=UNAVAILABLE,
                          engine=engine) from exc
        if time.monotonic() >= deadline:
            raise Refused(busy, lock=ENGINE_LOCK, reason=BUSY, engine=engine, busy_sentence=busy)
        time.sleep(RUNTIME_LOCK_POLL_S)


class EnvironmentLease:
    """The right to move one copy's ``env/.venv``: the common install lock and every lock of the engine it may hold, or none.

    ``setup.lock`` (:data:`SETUP_ORDER`, which every install and repair of this copy takes first), then OmniVoice's two
    (:data:`OMNIVOICE_ORDER`). Never waits; a refusal by either set releases everything already taken, in reverse, and
    is that set's own :class:`Refused`. *root* is the copy's own folder. The same on every platform.
    """

    def __init__(self, root) -> None:
        self.root = Path(root)
        self._leases = (
            Lease(setup_lock_dir(self.root), root=self.root),
            Lease(omnivoice_runtime_dir(self.root), root=self.root, order=OMNIVOICE_ORDER,
                  messages=OMNIVOICE_BUSY_MESSAGES, unavailable=OMNIVOICE_UNAVAILABLE_MESSAGE, engine=OMNIVOICE),
        )

    @property
    def held(self) -> bool:
        return all(lease.held for lease in self._leases)

    @property
    def taken(self) -> list[tuple[str, str]]:
        """``(engine, lock)`` for every lock held, in the order taken."""
        return [(lease.engine, name) for lease in self._leases for name in lease.taken]

    def take(self) -> None:
        """Every lock of both sets, or raise :class:`Refused` holding none."""
        if self.held:
            return
        try:
            for lease in self._leases:
                lease.take()
        except BaseException:
            self.release()
            raise

    def release(self) -> None:
        for lease in reversed(self._leases):
            lease.release()

    def __enter__(self) -> "EnvironmentLease":
        self.take()
        return self

    def __exit__(self, *exc) -> None:
        self.release()
