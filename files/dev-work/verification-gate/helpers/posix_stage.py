"""POSIX ownership of one admitted heavyweight gate stage (v0.8.2 Revision 47, A5-M).

Windows puts an admitted stage in a named kill-on-close Job Object, which no descendant can leave. macOS has no such
object, and without elevation no way to follow every fork: a child that calls ``setsid()`` and whose parent then exits is
re-parented to launchd and keeps nothing that names the stage (Revision 47 measured the parent unique id: it is
rewritten on re-parenting). Revision 46 showed the result: the process-group supervisor reported ``clean=True`` while a
separate-session child of the stage still ran. This module is the contract that replaces it for admitted stages. It is
accident prevention for one developer account and cooperating agents, not an operating-system boundary.

**The stage.** The gate starts the stage's process held (``helpers/posix_hold.py``: it waits on a pipe before it
``exec``s the program) in a session of its own, reads its identity (pid, kernel start time, group, session, parent),
has the caller record it durably, and only then releases it. The stage's session is its unit: every process in it is
the stage's, whatever group it is in.

**Intentional detachments** (a native window launched in its own session, the force-quit test's first-run window) use
the pre-effect handoff (:func:`launch_detached`, called inside the stage): (1) the launcher asks this stage's observer
for a reservation, which is recorded durably before anything is created; (2) it starts the child held, in its own
session; (3) it reads the child's identity; (4) it registers that identity; the observer checks it independently in the
kernel (start time, parent, session, group, account, and that the process is still the held barrier) and records it
durably; (5) only on that acknowledgement is the child released to ``exec`` its program. A launcher or observer that
dies at any step leaves the held child to read end-of-file and exit without running anything, and leaves the
reservation unresolved, so no clean verdict follows.

**Accounting at the end of a stage** (:meth:`StageObserver.account`). Owned: every live process in the stage's session
or a registered session, every registered process, and every process whose live parent is owned. They are waited for
within the drain budget, then ended by identity only (pid and start time, re-read before each signal; never a numeric
group, never a name) and confirmed gone. Not clean -- a *doubt*, which keeps the admitted attempt unresolved -- when:
an owned process is in a session nobody registered (an unregistered detachment, still ended); a reservation never
reached registration; a process of this account that launchd adopted, born after the stage started, in this gate's
resource coalition (inherited across ``fork`` and ``setsid``, not changeable without privilege), is still alive and
cannot be attributed (it is never signalled); or the observer itself failed. A kill request is never counted as an end:
only a confirmed absence is.

**Revision 48 (P48-1).** A native read that fails is UNKNOWN (:func:`observe`): never an end (:func:`retired`), never
a running process (:func:`alive`), never signalled, and never an omitted census entry -- :func:`snapshot` raises instead,
the census is then not complete, and what is known by identity is still ended. A registered session number counts only
while no later process holds that pid (:func:`session_current`), so a recycled session is never owned or signalled.

**Limits, stated.** An unregistered double fork whose intermediate exits before the end of the stage leaves an orphan
that only the coalition census can see, so it is a doubt (never a clean result) but it is not ended. A process that moves
itself to another coalition, or a hostile process of this account, is outside the model. Platform services that launchd
starts on the stage's behalf (``/System``, ``/usr/libexec``) are recorded and left alone. Darwin only: elsewhere
:func:`supported` is False and nothing here runs.

Standard library only (ctypes).
"""

from __future__ import annotations

import ctypes
import errno
import json
import os
import re
import secrets
import signal
import stat
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

HOLD = Path(__file__).resolve().with_name("posix_hold.py")
HELD_EXIT = 113
#: Executables launchd starts on a client's behalf (XPC services, agents); never signalled, recorded only.
PLATFORM_PREFIXES = ("/System/", "/usr/libexec/")
#: At most this many reservations in one stage.
RESERVATION_LIMIT = 64
#: How long a launcher waits for the observer's acknowledgement.
ACK_SECONDS = 10.0
_ID = re.compile(r"^[0-9a-f]{32}$")
_REQUEST = re.compile(r"^([0-9a-f]{32})\.(reserve|register)\.json$")


def supported() -> bool:
    return sys.platform == "darwin"


# --------------------------------------------------------------------------- #
# Kernel process facts (Darwin)
# --------------------------------------------------------------------------- #
_CTL_KERN, _KERN_PROC, _KERN_PROC_PID, _KERN_PROCARGS2 = 1, 14, 1, 49
_P_STAT_OFFSET, _SZOMB = 36, 5
_PROC_PIDTBSDINFO, _PROC_PIDCOALITIONINFO = 3, 20
_LIBC = None
_LIBPROC = None


def _libc():
    global _LIBC
    if _LIBC is None:
        _LIBC = ctypes.CDLL(None, use_errno=True)
    return _LIBC


def _libproc():
    global _LIBPROC
    if _LIBPROC is None:
        library = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        library.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
        library.proc_pidinfo.restype = ctypes.c_int
        library.proc_pidpath.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        library.proc_pidpath.restype = ctypes.c_int
        library.proc_listallpids.argtypes = [ctypes.c_void_p, ctypes.c_int]
        library.proc_listallpids.restype = ctypes.c_int
        _LIBPROC = library
    return _LIBPROC


class Unobservable(OSError):
    """Revision 48 (P48-1): a native read about a process failed, so nothing about it is known. Never evidence that it
    ended, and never a reason to leave it out of a census."""


#: What one observation of a recorded identity established (:func:`observe`). Only EXITED and REUSED are an end.
RUNNING, EXITED, REUSED, UNKNOWN = "running", "exited", "reused", "unknown"
#: ``kinfo_proc.kp_eproc.e_ucred.cr_uid`` (Darwin arm64 and x86_64; Revision 48 checked it against ``ps`` natively).
_KINFO_UID_OFFSET = 420


def _sysctl(mib: list[int]) -> bytes | None:
    """The kernel's answer. None only when the kernel answers with nothing (``KERN_PROC_PID``: no such process); a call
    that fails raises :class:`Unobservable`."""
    libc = _libc()
    array = (ctypes.c_int * len(mib))(*mib)
    size = ctypes.c_size_t(0)
    if libc.sysctl(array, len(mib), None, ctypes.byref(size), None, 0) != 0:
        raise Unobservable(ctypes.get_errno(), f"sysctl {list(mib)} could not be read")
    if size.value == 0:
        return None
    buffer = ctypes.create_string_buffer(size.value)
    if libc.sysctl(array, len(mib), buffer, ctypes.byref(size), None, 0) != 0:
        raise Unobservable(ctypes.get_errno(), f"sysctl {list(mib)} could not be read")
    return buffer.raw[:size.value] if size.value else None


def _kinfo(pid: int) -> bytes | None:
    """``kinfo_proc`` of ``pid``; None when the kernel reports no such process. Raises Unobservable otherwise."""
    info = _sysctl([_CTL_KERN, _KERN_PROC, _KERN_PROC_PID, int(pid)])
    if info is not None and len(info) < _KINFO_UID_OFFSET + 4:
        raise Unobservable(f"pid {pid}: a truncated kinfo_proc")
    return info


def _started(info: bytes) -> tuple[int, int]:
    seconds, micros = struct.unpack_from("=qi", info, 0)
    return int(seconds), int(micros)


def start_time(pid: int) -> tuple[int, int] | None:
    """The kernel start time ``(seconds, microseconds)`` of ``pid``; a zombie still answers. None: no such process.
    Raises Unobservable when the kernel could not be read."""
    if not isinstance(pid, int) or pid <= 0:
        return None
    info = _kinfo(pid)
    return None if info is None else _started(info)


def observe(identity) -> str:
    """One kernel observation of a recorded identity: RUNNING (the same pid and start time, not a zombie), EXITED (no
    such process, or that process is a zombie), REUSED (the pid names a later process: the recorded one is gone), or
    UNKNOWN (the read failed or the identity is malformed). Revision 48: an unknown is never an end."""
    pid = identity.get("pid") if isinstance(identity, dict) else None
    start = identity.get("start") if isinstance(identity, dict) else None
    if type(pid) is not int or pid <= 0 or not isinstance(start, (list, tuple)) or len(start) != 2:
        return UNKNOWN
    try:
        info = _kinfo(pid)
    except Unobservable:
        return UNKNOWN
    if info is None:
        return EXITED
    if _started(info) != tuple(start):
        return REUSED
    return EXITED if info[_P_STAT_OFFSET] == _SZOMB else RUNNING


class _BsdInfo(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("status", ctypes.c_uint32), ("xstatus", ctypes.c_uint32),
                ("pid", ctypes.c_uint32), ("ppid", ctypes.c_uint32), ("uid", ctypes.c_uint32), ("gid", ctypes.c_uint32),
                ("ruid", ctypes.c_uint32), ("rgid", ctypes.c_uint32), ("svuid", ctypes.c_uint32), ("svgid", ctypes.c_uint32),
                ("rfu", ctypes.c_uint32), ("comm", ctypes.c_char * 16), ("name", ctypes.c_char * 32),
                ("nfiles", ctypes.c_uint32), ("pgid", ctypes.c_uint32), ("pjobc", ctypes.c_uint32),
                ("tdev", ctypes.c_uint32), ("tpgid", ctypes.c_uint32), ("nice", ctypes.c_int32),
                ("start_sec", ctypes.c_uint64), ("start_usec", ctypes.c_uint64)]


def _bsdinfo(pid: int) -> _BsdInfo | None:
    return _bsdinfo_read(pid)[0]


def _bsdinfo_read(pid: int) -> tuple[_BsdInfo | None, int]:
    """``proc_bsdinfo`` of ``pid`` and, when it could not be read, the errno (ESRCH: gone or a zombie; EPERM: another
    account's process)."""
    info = _BsdInfo()
    ctypes.set_errno(0)
    size = _libproc().proc_pidinfo(int(pid), _PROC_PIDTBSDINFO, ctypes.c_uint64(0), ctypes.byref(info),
                                   ctypes.sizeof(info))
    if size == ctypes.sizeof(info) and info.pid == pid:
        return info, 0
    return None, ctypes.get_errno() or errno.EIO


def coalition(pid: int) -> int | None:
    """The resource coalition of ``pid`` (inherited by every descendant, ``setsid`` included). None: unreadable."""
    ids = (ctypes.c_uint64 * 5)()
    size = _libproc().proc_pidinfo(int(pid), _PROC_PIDCOALITIONINFO, ctypes.c_uint64(0), ids, ctypes.sizeof(ids))
    return int(ids[0]) if size == ctypes.sizeof(ids) and ids[0] else None


def path_of(pid: int) -> str:
    buffer = ctypes.create_string_buffer(4096)
    size = _libproc().proc_pidpath(int(pid), buffer, ctypes.c_uint32(4096))
    return buffer.value.decode("utf-8", "replace") if size > 0 else ""


def arguments(pid: int) -> list[str] | None:
    """``argv`` of a process of this account (``KERN_PROCARGS2``), or None when unreadable."""
    raw = _sysctl([_CTL_KERN, _KERN_PROCARGS2, int(pid)])
    if raw is None or len(raw) < 4:
        return None
    argc = struct.unpack_from("=i", raw, 0)[0]
    rest = raw[4:]
    end = rest.find(b"\0")  # the executable path, then padding
    if end < 0:
        return None
    index = end
    while index < len(rest) and rest[index] == 0:
        index += 1
    parts = rest[index:].split(b"\0")
    if argc < 0 or len(parts) < argc:
        return None
    return [part.decode("utf-8", "replace") for part in parts[:argc]]


def all_pids() -> list[int]:
    """Every pid in the process table. Raises Unobservable when the table cannot be listed completely (Revision 48: a
    listing that fills its whole buffer may have been cut short, so it is not a census)."""
    libproc = _libproc()
    count = libproc.proc_listallpids(None, 0)
    if count <= 0:
        raise Unobservable("the process table could not be listed")
    capacity = count + 64
    buffer = (ctypes.c_int * capacity)()
    found = libproc.proc_listallpids(buffer, ctypes.sizeof(buffer))
    if found <= 0 or found >= capacity:
        raise Unobservable("the process table could not be listed completely")
    return [int(pid) for pid in buffer[:found] if pid > 0]


def _identify(pid: int) -> dict | None:
    """The identity of a live process of this account: pid, kernel start time, group, session, parent. None only when
    that is established otherwise: no such process, a zombie, or another account's process. Raises Unobservable when it
    cannot be established (Revision 48: an unreadable process is unknown, never absent)."""
    me = os.getuid()
    info = _kinfo(pid)
    if info is None or info[_P_STAT_OFFSET] == _SZOMB:
        return None
    started = _started(info)
    bsd, error = _bsdinfo_read(pid)
    if bsd is None:
        if error == errno.ESRCH:
            return None  # it exited (or became a zombie) since the read above
        if error == errno.EPERM and struct.unpack_from("=I", info, _KINFO_UID_OFFSET)[0] != me:
            return None  # another account's process: outside this model
        raise Unobservable(error, f"pid {pid}: its process facts could not be read")
    if bsd.uid != me:
        return None
    try:
        session, group = os.getsid(pid), os.getpgid(pid)
    except ProcessLookupError:
        return None
    except OSError as exc:
        raise Unobservable(exc.errno, f"pid {pid}: its session could not be read") from exc
    again = _kinfo(pid)
    if again is None or again[_P_STAT_OFFSET] == _SZOMB:
        return None
    if _started(again) != started:
        raise Unobservable(f"pid {pid} was reused while it was being read")
    return {"pid": pid, "start": list(started), "pgid": group, "sid": session, "ppid": int(bsd.ppid), "uid": int(bsd.uid)}


def identify(pid: int) -> dict | None:
    """:func:`_identify` for a caller that only proceeds on an established identity: anything else is None."""
    if not isinstance(pid, int) or pid <= 0:
        return None
    try:
        return _identify(pid)
    except Unobservable:
        return None


def snapshot() -> dict[int, dict]:
    """Every live process of this account: identity plus coalition and executable path. Raises OSError (Unobservable)
    when the table cannot be listed completely or any process in it cannot be established as gone, a zombie, another
    account's, or this account's with its identity (an observer failure, never an empty or shortened answer)."""
    found = {}
    for pid in all_pids():
        identity = _identify(pid)
        if identity is None:
            continue
        identity["coalition"] = coalition(pid)
        identity["path"] = path_of(pid)
        found[pid] = identity
    return found


def alive(identity: dict) -> bool:
    """The exact process (pid and start time) is observed running. For admitting something; an UNKNOWN is not alive."""
    return observe(identity) == RUNNING


def retired(identity: dict) -> bool:
    """The exact process is observed ended: exited, a zombie, or its pid now names another process. For accounting and
    recovery; an UNKNOWN is not ended (Revision 48, P48-1)."""
    return observe(identity) in (EXITED, REUSED)


def session_current(sid: int, leader_start) -> bool:
    """Whether session ``sid`` can still be the recorded session led by the process (pid ``sid``, start ``leader_start``):
    that leader still exists, or no process holds pid ``sid`` now (a session outlives its leader while a member lives, and
    Darwin does not hand out a pid still in use as a session id). False when a later process holds that pid: the number
    was recycled, so session ``sid`` is not the recorded one (Revision 48). Raises Unobservable when it cannot be read."""
    info = _kinfo(sid)
    return info is None or _started(info) == tuple(leader_start or ())


def signal_identity(identity: dict, sig: int) -> bool:
    """Signal one process only while it is still the recorded one; never a group, never a stale or unreadable id."""
    pid = identity.get("pid")
    try:
        started = start_time(pid)
    except Unobservable:
        return False
    if started is None or started != tuple(identity.get("start") or ()):
        return False
    try:
        os.kill(pid, sig)
        return True
    except OSError:
        return False


def brief(identity: dict) -> dict:
    return {key: identity[key] for key in ("pid", "start", "pgid", "sid", "ppid") if key in identity}


def _same(recorded: dict, item: dict) -> bool:
    return recorded.get("pid") == item.get("pid") and tuple(recorded.get("start") or ()) == tuple(item["start"])


def adopted_in(item: dict, coalition_id: int | None, born_after: float) -> bool:
    """A census entry launchd adopted, born at or after ``born_after`` (epoch seconds), whose resource coalition is
    ``coalition_id`` or cannot be read (Revision 48: unreadable is never a reason to leave it out). Platform services
    are told apart by the caller."""
    if item.get("ppid") != 1 or item["start"][0] + item["start"][1] / 1e6 < born_after:
        return False
    return item.get("coalition") is None or item.get("coalition") == coalition_id


def boot_session() -> str | None:
    """This boot's identity (``kern.bootsessionuuid``): a recorded process from another boot has certainly ended."""
    buffer = ctypes.create_string_buffer(64)
    size = ctypes.c_size_t(64)
    if _libc().sysctlbyname(b"kern.bootsessionuuid", buffer, ctypes.byref(size), None, 0) != 0:
        return None
    value = buffer.value.decode("ascii", "replace")
    return value if re.fullmatch(r"[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}", value) else None


def hold_argv(fd: int, token: str, argv) -> list[str]:
    return [sys.executable, "-I", "-S", "-B", str(HOLD), str(fd), token, "--", *map(str, argv)]


# --------------------------------------------------------------------------- #
# The observer: registrations during the stage, accounting at its end
# --------------------------------------------------------------------------- #
def _write_atomic(directory: Path, name: str, value: dict) -> None:
    data = json.dumps(value, sort_keys=True).encode("utf-8")
    temp = directory / f".{name}.{secrets.token_hex(4)}.tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.rename(temp, directory / name)


def _read_small(path: Path) -> dict | None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        meta = os.fstat(fd)
        if not stat.S_ISREG(meta.st_mode) or meta.st_uid != os.getuid() or meta.st_nlink != 1 or meta.st_size > 65536:
            return None
        value = json.loads(os.read(fd, 65537).decode("utf-8"))
    except (OSError, ValueError):
        return None
    finally:
        os.close(fd)
    return value if isinstance(value, dict) else None


class StageObserver:
    """The gate side of one admitted POSIX stage. ``persist(kind, entry)`` must record ``entry`` durably (raising when it
    cannot); ``kind`` is ``reservation`` or ``registration``. Nothing is acknowledged before ``persist`` returns."""

    def __init__(self, registry: Path, token: str, persist, *, log=None, poll: float = 0.02) -> None:
        self.registry = Path(registry)
        self.token = token
        self.persist = persist
        self.log = log or (lambda _text: None)
        self.poll = poll
        self.leader: dict | None = None
        self.began = 0.0
        self.coalition: int | None = None
        self.boot: str | None = None
        self.reservations: dict[str, dict] = {}
        self.registrations: dict[str, dict] = {}
        self.failures: list[str] = []
        self.refusals: list[str] = []
        #: Owned processes seen while their ancestry was live, kept by identity so an orphan stays attributable.
        self.tracked: dict[int, dict] = {}
        self._handled: set[str] = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- lifetime -------------------------------------------------------------------------- #
    def open(self) -> None:
        """Create the registry (exclusive, private) and read this gate's coalition and boot, before the stage launches."""
        self.registry.mkdir(mode=0o700)
        self.coalition = coalition(os.getpid())
        self.boot = boot_session()
        if self.coalition is None or self.boot is None:
            raise OSError("this gate's resource coalition or boot session cannot be read: the stage could not be "
                          "accounted for")
        self.began = time.time()

    def set_leader(self, identity: dict) -> None:
        self.leader = brief(identity)  # the same five facts the stage record keeps
        self._thread = threading.Thread(target=self._serve, name="act-posix-stage-observer", daemon=True)
        self._thread.start()

    def close(self, timeout: float = 5.0) -> None:
        """Stop serving; requests after this are refused. A request that arrived unserved stays unresolved."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(0.0, timeout))
            if self._thread.is_alive():
                self.failures.append("the observer thread did not stop")
        self._serve_once(final=True)

    def sessions(self) -> set[int]:
        """The stage's session and every registered session that is still the recorded one (:func:`session_current`;
        raises Unobservable when that cannot be read)."""
        leaders = {self.leader["sid"]: self.leader} if self.leader else {}
        with self._lock:
            leaders.update({entry["child"]["sid"]: entry["child"] for entry in self.registrations.values()})
        return {sid for sid, leader in leaders.items()
                if leader["pid"] != sid or session_current(sid, leader["start"])}

    # -- registrations --------------------------------------------------------------------- #
    def _serve(self) -> None:
        while not self._stop.wait(self.poll):
            try:
                self._serve_once()
            except Exception as exc:  # an observer that fails is reported, never silent
                self.failures.append(f"the observer failed: {type(exc).__name__}: {exc}"[:300])
                return

    def _serve_once(self, *, final: bool = False) -> None:
        try:
            names = sorted(os.listdir(self.registry))
        except OSError as exc:
            self.failures.append(f"the registry cannot be read: {exc}"[:300])
            return
        for name in names:
            match = _REQUEST.fullmatch(name)
            if not match or name in self._handled:
                continue
            self._handled.add(name)
            request = _read_small(self.registry / name)
            ident, op = match.groups()
            if final:
                answer = {"ok": False, "reason": "the stage has ended"}
            else:
                answer = self._answer(op, ident, request)
            if not answer["ok"]:
                self.refusals.append(f"{op} {ident}: {answer['reason']}"[:300])
            _write_atomic(self.registry, f"{ident}.{op}.ack.json", answer)

    def _member(self, identity: dict) -> bool:
        if not alive(identity):
            return False
        try:
            session = os.getsid(identity["pid"])
            return session in self.sessions()
        except OSError:
            return False

    def _answer(self, op: str, ident: str, request: dict | None) -> dict:
        if not isinstance(request, dict) or request.get("op") != op or request.get("id") != ident:
            return {"ok": False, "reason": "malformed request"}
        if op == "reserve":
            launcher = request.get("launcher")
            label = request.get("label")
            if request.get("stage") != self.token:
                return {"ok": False, "reason": "the request names another stage"}
            if not isinstance(launcher, dict) or not isinstance(label, str) or not label or len(label) > 120:
                return {"ok": False, "reason": "malformed reservation"}
            launcher = {"pid": launcher.get("pid"), "start": launcher.get("start")}
            if not self._member(launcher):
                return {"ok": False, "reason": "the launcher is not a live member of this stage"}
            with self._lock:
                if ident in self.reservations or len(self.reservations) >= RESERVATION_LIMIT:
                    return {"ok": False, "reason": "duplicate reservation or the stage's limit is reached"}
            entry = {"id": ident, "label": label, "launcher": launcher, "at": time.time()}
            try:
                self.persist("reservation", entry)
            except Exception as exc:
                self.failures.append(f"reservation {ident} could not be recorded: {exc}"[:300])
                return {"ok": False, "reason": "the reservation could not be recorded"}
            with self._lock:
                self.reservations[ident] = entry
            return {"ok": True}
        with self._lock:
            reservation = self.reservations.get(ident)
            registered = ident in self.registrations
        if reservation is None or registered:
            return {"ok": False, "reason": "no open reservation"}
        claim = request.get("child")
        if not isinstance(claim, dict):
            return {"ok": False, "reason": "malformed registration"}
        actual = identify(claim.get("pid")) if isinstance(claim.get("pid"), int) else None
        if actual is None or any(actual[key] != claim.get(key) for key in ("pid", "start", "pgid", "sid", "ppid")):
            return {"ok": False, "reason": "the claimed identity is not the process the kernel reports"}
        if actual["ppid"] != reservation["launcher"]["pid"] or not alive(reservation["launcher"]):
            return {"ok": False, "reason": "the child's parent is not the reserving launcher"}
        args = arguments(actual["pid"]) or []
        if str(HOLD) not in args or ident not in args:
            return {"ok": False, "reason": "the child is not held at its barrier (it may already have run)"}
        entry = {"id": ident, "label": reservation["label"], "child": brief(actual), "at": time.time()}
        try:
            self.persist("registration", entry)
        except Exception as exc:
            self.failures.append(f"registration {ident} could not be recorded: {exc}"[:300])
            return {"ok": False, "reason": "the registration could not be recorded"}
        with self._lock:
            self.registrations[ident] = entry
        self.log(f"posix stage: registered {reservation['label']} pid {actual['pid']} session {actual['sid']}")
        return {"ok": True}

    # -- accounting ------------------------------------------------------------------------ #
    def _owned(self, table: dict[int, dict]) -> tuple[dict[int, dict], dict[int, dict]]:
        """(owned, uncertain): owned by session, registration or a live owned parent; uncertain orphans in this coalition."""
        sessions = self.sessions()
        with self._lock:
            registered = {entry["child"]["pid"]: entry["child"] for entry in self.registrations.values()}
        owned = {pid: item for pid, item in table.items()
                 if item["sid"] in sessions or (pid in registered and _same(registered[pid], item))
                 or (pid in self.tracked and _same(self.tracked[pid], item))}
        changed = True
        while changed:
            changed = False
            for pid, item in table.items():
                parent = owned.get(item["ppid"])
                if pid not in owned and parent is not None and tuple(item["start"]) >= tuple(parent["start"]):
                    owned[pid] = item
                    changed = True
        uncertain = {pid: item for pid, item in table.items()
                     if pid not in owned and pid != os.getpid() and adopted_in(item, self.coalition, self.began)}
        self.tracked.update(owned)
        return owned, uncertain

    def track(self) -> None:
        """Observe now, while the stage's ancestry is live (before its leader is stopped), so what it owns stays attributable."""
        try:
            self._owned(snapshot())
        except OSError as exc:
            self.failures.append(f"the process table could not be read: {exc}"[:300])

    def account(self, *, ended: str, drain: float, kill_wait: float, poll: float = 0.05,
                end: float | None = None) -> dict:
        """Wait (when the stage exited by itself), end and confirm everything owned; return the facts and doubts.

        Revision 49: every wait below shares one monotonic cleanup deadline ``end`` (by default now + drain + 3 x
        kill-wait, the reserve admission keeps after a stage's execution window). Past it nothing waits any more: what is
        owned is still sent SIGKILL once (sending never waits), and whatever is not observed ended stays a survivor, with a
        doubt naming the exhausted budget, so it is never clean and its identity stays recorded for recovery."""
        end = time.monotonic() + drain + 3 * kill_wait if end is None else end

        def until(limit: float) -> float:
            return min(time.monotonic() + limit, end)

        doubts: list[str] = []
        remaining: list[dict] = []
        survivors: list[dict] = []
        unregistered: dict[int, dict] = {}
        services: dict[int, dict] = {}

        def look() -> tuple[dict, dict]:
            owned, uncertain = self._owned(snapshot())
            sessions = self.sessions()
            with self._lock:
                registered = {entry["child"]["pid"] for entry in self.registrations.values()}
            for pid, item in owned.items():
                if item["sid"] not in sessions and pid not in registered:
                    unregistered[pid] = item
            for pid in [pid for pid, item in uncertain.items() if item.get("path", "").startswith(PLATFORM_PREFIXES)]:
                services[pid] = uncertain.pop(pid)
            return owned, uncertain

        census = "complete"
        try:
            owned, uncertain = look()
            if ended == "exited":
                deadline = until(drain)
                while (owned or uncertain) and time.monotonic() < deadline:
                    time.sleep(poll)
                    owned, uncertain = look()
            if owned:
                remaining = [brief(item) for item in owned.values()]
                for item in owned.values():
                    signal_identity(item, signal.SIGTERM)
                deadline = until(kill_wait)
                while not all(retired(item) for item in owned.values()) and time.monotonic() < deadline:
                    time.sleep(poll)
                for _round in range(3):
                    owned, uncertain = look()
                    if not owned:
                        break
                    for item in owned.values():
                        signal_identity(item, signal.SIGKILL)
                    deadline = until(kill_wait)
                    while not all(retired(item) for item in owned.values()) and time.monotonic() < deadline:
                        time.sleep(poll)
                    if time.monotonic() >= end:
                        break
                owned, uncertain = look()
                survivors = [brief(item) for item in owned.values()]
        except OSError as exc:
            census = "failed"
            doubts.append(f"the process table could not be read completely: {exc}"[:300])
            uncertain = {}
            # Revision 48: without a complete census, still end what is known by identity, within the same bounds.
            with self._lock:
                known = {**self.tracked, **{entry["child"]["pid"]: entry["child"] for entry in self.registrations.values()}}
            pending = [item for item in known.values() if not retired(item)]
            remaining = remaining or [brief(item) for item in pending]
            for sig in (signal.SIGTERM, signal.SIGKILL):
                if not pending:
                    break
                for item in pending:
                    signal_identity(item, sig)
                deadline = until(kill_wait)
                while not all(retired(item) for item in pending) and time.monotonic() < deadline:
                    time.sleep(poll)
                pending = [item for item in pending if not retired(item)]
            survivors = [brief(item) for item in pending]
        if survivors and time.monotonic() >= end:
            doubts.append(f"the cleanup budget ({drain:g} s drain + 3 x {kill_wait:g} s) ended before {len(survivors)} "
                          "owned process(es) were confirmed ended")
        for item in unregistered.values():
            doubts.append(f"pid {item['pid']} ({Path(item.get('path') or '?').name}) left the stage in session "
                          f"{item['sid']} without a registration")
        for item in uncertain.values():
            doubts.append(f"pid {item['pid']} ({Path(item.get('path') or '?').name}), adopted by launchd after the stage "
                          "started in this gate's coalition, cannot be attributed: not signalled")
        with self._lock:
            reservations = dict(self.reservations)
            registrations = dict(self.registrations)
        for ident, entry in reservations.items():
            if ident not in registrations:
                doubts.append(f"reservation {ident} ({entry['label']}) never reached a registration")
        registered = []
        for ident, entry in registrations.items():
            seen = observe(entry["child"])
            gone = seen in (EXITED, REUSED)
            registered.append({"id": ident, "label": entry["label"], "child": entry["child"], "retired": gone})
            if not gone:
                doubts.append(f"registered {entry['label']} pid {entry['child']['pid']} was not confirmed ended ({seen})")
        doubts += self.failures
        if self.leader is not None and not retired(self.leader):
            doubts.append(f"the stage's leader {self.leader['pid']} was not confirmed ended ({observe(self.leader)})")
        return {"remaining": remaining, "survivors": survivors, "doubts": doubts,
                "posix": {"leader": self.leader, "registry": str(self.registry), "coalition": self.coalition,
                          "boot": self.boot, "census": census, "registered": registered,
                          "reservations": sorted(reservations), "refusals": list(self.refusals),
                          "platform_services": [brief(item) | {"path": item.get("path")} for item in services.values()]}}


# --------------------------------------------------------------------------- #
# The launcher side: one intentional detachment inside an admitted stage
# --------------------------------------------------------------------------- #
class HandoffRefused(RuntimeError):
    """The detachment was not acknowledged; whatever was started was told to end without running anything."""


def _request(registry: Path, ident: str, op: str, value: dict, timeout: float) -> dict:
    _write_atomic(registry, f"{ident}.{op}.json", value)
    deadline = time.monotonic() + timeout
    ack = registry / f"{ident}.{op}.ack.json"
    while time.monotonic() < deadline:
        answer = _read_small(ack)
        if answer is not None:
            return answer
        time.sleep(0.01)
    return {"ok": False, "reason": f"no acknowledgement within {timeout:.0f} s (the observer is gone or stalled)"}


def launch_detached(argv, *, registry: Path, token: str, label: str, timeout: float = ACK_SECONDS,
                    after_spawn=None, **popen_kwargs) -> subprocess.Popen:
    """Start ``argv`` in its own session as a registered detachment of the admitted stage ``token`` whose observer
    serves ``registry``: reserve, start held, identify, register, and release only on acknowledgement. Raises
    HandoffRefused otherwise (the held child, if any, has been told to end and was waited for). ``after_spawn`` is a test
    seam called with the held process before registration."""
    if not supported():
        raise HandoffRefused("the POSIX stage handoff exists on macOS only")
    for key in ("start_new_session", "process_group", "preexec_fn", "pass_fds", "close_fds"):
        if key in popen_kwargs:
            raise HandoffRefused(f"{key} is decided by the handoff")
    registry = Path(registry)
    ident = secrets.token_hex(16)
    me = os.getpid()
    try:
        launcher = {"pid": me, "start": list(start_time(me) or ())}
    except Unobservable as exc:
        raise HandoffRefused(f"the launcher's own identity could not be read: {exc}") from None
    answer = _request(registry, ident, "reserve", {"op": "reserve", "id": ident, "stage": token, "label": label,
                                                   "launcher": launcher}, timeout)
    if not answer.get("ok"):
        raise HandoffRefused(f"reservation refused: {answer.get('reason')}")
    read, write = os.pipe()
    try:
        proc = subprocess.Popen(hold_argv(read, ident, argv), pass_fds=(read,), start_new_session=True, **popen_kwargs)
    except BaseException:
        os.close(write)
        raise
    finally:
        os.close(read)
    released = False
    try:
        if after_spawn is not None:
            after_spawn(proc)
        child = identify(proc.pid)
        if child is None:
            raise HandoffRefused("the held child's identity could not be read")
        answer = _request(registry, ident, "register", {"op": "register", "id": ident, "child": brief(child)}, timeout)
        if not answer.get("ok"):
            raise HandoffRefused(f"registration refused: {answer.get('reason')}")
        os.write(write, b"g")
        released = True
        return proc
    finally:
        os.close(write)
        if not released:
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
