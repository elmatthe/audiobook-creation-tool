"""runtime_support.py — what every local voice engine and its setup need from this computer, for any engine.

Extracted from the Qwen3 runtime in v0.9.0 P01-B so that OmniVoice, Kokoro's acquisition, the optional setup and the
model records no longer depended on a Qwen3 module; that engine was removed in P01-C. Each engine's own module keeps its
own names, words, folders and records (``omnivoice_runtime``) and asks this one for:

* the copy of the app it belongs to (:func:`repo_root`) and how to show a path inside it (:func:`shown_path`);
* the setup lock every optional install of this copy takes (:func:`setup_lock_path`);
* locks the operating system owns, so a crash can never leave one stale: :class:`FileLock` (this copy) and the
  machine-wide :class:`MachineGuard` base (one heavy model on the computer at a time; each engine subclasses it with
  its own name and words);
* the NVIDIA GPU, if any (:func:`detect_gpu`);
* file identity and link-safe paths: :func:`sha256_file`, :func:`format_bytes`, :func:`is_link`, :func:`refuse_link`,
  :func:`remove_entry`, :func:`scratch_is_unsafe`, :func:`check_relative_name`;
* a ``PATH`` without other Python environments' folders (:func:`scrubbed_path`);
* :class:`EngineUnavailable`, the one exception these raise.

Standard library only (plus ``shared.subprocess_utils`` for the GPU query, ``shared.venv_layout`` for path comparison
and ``shared.engine_lease`` for the place of the setup lock). It imports nothing heavy, downloads nothing and loads no model.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from shared import engine_lease, venv_layout


class EngineUnavailable(RuntimeError):
    """A local voice engine, one of its models or one of its files is not usable right now.

    Always carries a message fit to show a non-technical user. Raised instead of falling back to another voice,
    another engine or another model, so no substituted voice is ever produced.
    """


# --------------------------------------------------------------------------- #
# Locations — everything lives inside the repository tree (AI-WORKSPACE containment)
# --------------------------------------------------------------------------- #
def repo_root() -> Path:
    """The folder containing both ``scripts/`` and ``files/``."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "scripts").is_dir() and (parent / "files").is_dir():
            return parent
    return Path(__file__).resolve().parents[2]


def shown_path(folder: Path) -> str:
    """*folder* relative to the app's folder, the way a person would type it (``.venv-engines\\omnivoice``)."""
    try:
        return str(Path(os.path.abspath(folder)).relative_to(Path(os.path.abspath(repo_root()))))
    except ValueError:
        return str(folder)


def setup_lock_path() -> Path:
    """This copy's ``setup.lock``: every optional install or repair takes it, and so does a repair of the app's own
    environment (``shared.engine_lease``). ``files/runtime-data/locks/setup.lock`` since v0.9.0 P01-E, from the one
    definition of that place (``engine_lease.setup_lock_dir``), so the lease and every install lock are the same file."""
    return engine_lease.setup_lock_path(repo_root())


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path, progress: Optional[Callable[[int], None]] = None) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
            if progress is not None:
                progress(len(block))
    return digest.hexdigest()


def format_bytes(count: int) -> str:
    """'4.5 GB' / '686 MB' — decimal units, the way download sizes are normally quoted."""
    if count >= 10**9:
        return f"{count / 10**9:.1f} GB"
    if count >= 10**6:
        return f"{count / 10**6:.0f} MB"
    return f"{max(count, 0) / 10**3:.0f} KB"


def is_link(path: Path) -> bool:
    """A symbolic link or (on Windows) a junction: something that can make a path lead somewhere else."""
    try:
        return path.is_symlink() or bool(getattr(os.path, "isjunction", lambda p: False)(path))
    except OSError:
        return True


def refuse_link(folder: Path, *, what: str = "data folder") -> None:
    """Refuse a folder that is a link or junction: state, locks and job text must land where the app put them.
    *what* names the folder in the message (an engine passes its own words)."""
    if is_link(folder):
        raise EngineUnavailable(f"The {what} {Path(folder).name!r} is a link to another folder; the app refuses to "
                                "use it. Remove the link (not its target).")


def remove_entry(path: Path) -> None:
    """Remove a leftover file, or a link itself, without ever following a link (a junction goes as a directory).

    A real directory is refused rather than deleted. Nothing happens if the path does not exist.
    """
    if is_link(path):
        try:
            os.unlink(path)
        except OSError:
            os.rmdir(path)
    elif path.exists():
        path.unlink()


def scratch_is_unsafe(path: Path) -> bool:
    """A leftover scratch file that is a link, or that other names share (a hard link to a file elsewhere).

    Appending to such a file would write through to its target, outside the model folder, so it is never resumed.
    """
    if is_link(path):
        return True
    try:
        return path.is_file() and path.stat().st_nlink > 1
    except OSError:
        return True


_SEGMENT = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._+-]*$")
_WINDOWS_RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)),
                               *(f"lpt{n}" for n in range(1, 10))})


def check_relative_name(name: object, *, what: str = "file name", listing: str = "model list") -> str:
    """A manifest name that can only ever mean a plain relative path below its own folder.

    Rejects (with the manifest named as the cause, *listing* in the message): non-strings, empty or oversized names,
    absolute paths, drive letters, backslashes, ``.``/``..``/empty segments, anything outside a conservative character
    set, Windows device names (``con``, ``nul``...), and segments ending in a dot or space (which Windows silently
    strips, aliasing another file).
    """
    if not isinstance(name, str) or not name or len(name) > 200:
        raise EngineUnavailable(f"The {listing} is invalid: a {what} is missing or too long.")
    if name.startswith("/") or "\\" in name or ":" in name:
        raise EngineUnavailable(f"The {listing} is invalid: {what} {name!r} is not a plain relative path.")
    for part in name.split("/"):
        if part in ("", ".", "..") or not _SEGMENT.match(part) or part != part.rstrip(". ") \
                or part.split(".")[0].lower() in _WINDOWS_RESERVED:
            raise EngineUnavailable(f"The {listing} is invalid: {what} {name!r} is not allowed.")
    return name


# --------------------------------------------------------------------------- #
# Locks that the operating system owns (so a crash can never leave one stale)
# --------------------------------------------------------------------------- #
class FileLock:
    """A non-blocking exclusive lock on a file, held for as long as this object holds it open.

    The operating system drops the lock when the process ends, however it ends, so there is no stale-lock case and no
    process-id bookkeeping. Two holders in the same process conflict too (separate handles), which is what keeps a
    conversion and an install apart even inside one app.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._fd: Optional[int] = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> bool:
        if self._fd is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        refuse_link(self.path.parent)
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


_WAIT_OBJECT_0, _WAIT_ABANDONED, _WAIT_TIMEOUT = 0x0, 0x80, 0x102
_ERROR_ACCESS_DENIED = 5


class MachineGuard:
    """One heavy model operation at a time across EVERY copy of the app on this computer (audit ACT67-AUD-003).

    ``FileLock`` lives in each installation's own runtime folder, so two extracted copies of the app lock two different
    files and could each load a multi-gigabyte model at once. This guard is a Windows named mutex instead: a kernel
    object every copy finds by *name*, with no file anywhere. It lives in the ``Global\\`` namespace only -- the whole
    machine, across Windows users and logon sessions (one GPU, one RAM) -- and it **fails closed**: a ``Local\\``
    mutex covers one logon session, so quietly falling back to it would drop the one-operation-per-computer guarantee
    (closure review ACT67-CLR-002). If the machine-wide mutex cannot be had, nothing is protected and the operation is
    refused, with ``failure`` saying which of three things happened:

    * ``"busy"``   -- another owner genuinely holds it right now (``acquire`` returns False);
    * ``"denied"`` -- Windows would not let this user open the existing mutex (``acquire`` returns False). Another Windows
      user's copy having it open is the usual cause, but that is not proven, so the message does not claim it;
    * creation or wait failed outright -- ``acquire`` raises :class:`EngineUnavailable` carrying the Windows error
      number.

    Acquisition never waits: it succeeds at once or refuses, so nothing can hang on it. The kernel releases the mutex
    when its owner dies however it dies (the next owner sees WAIT_ABANDONED and simply takes it), so a crash cannot
    strand it. It belongs to the acquiring thread, which is why it is only ever used as a ``with`` block. Elsewhere than
    Windows this base is a no-op with ``scope`` "none" (OmniVoice's subclass takes a ``flock`` on a Mac).

    Each engine subclasses it with its own versioned *name* (so a future, incompatible guard is never confused with
    this one) and its own words: :data:`DENIED_MESSAGE`, :data:`BUSY_MESSAGE`, :data:`UNAVAILABLE_MESSAGE`.
    """

    DENIED_MESSAGE = ("Windows did not give this user permission to open the lock that keeps copies of this app from "
                      "loading a voice model at the same time. Another Windows user's copy may have it open, or this "
                      "may be a permission problem. The voice was not started, so two models cannot load at once.")
    BUSY_MESSAGE = ("Another copy of this app (possibly another Windows user's) is using a voice model right now, and "
                    "only one can use the models at a time. Try again when it has finished.")
    #: Raised as :class:`EngineUnavailable` when the mutex cannot be created or checked: ``{action}`` is "create" or
    #: "check", ``{error}`` the Windows error number.
    UNAVAILABLE_MESSAGE = ("Windows could not {action} the lock that keeps two copies of this app from loading voice "
                           "models at the same time (error {error}), so the voice was not started.")

    def __init__(self, name: str) -> None:
        self.name = name
        self.scope: Optional[str] = None
        self.failure: Optional[str] = None
        self._handle = None

    @property
    def refusal_message(self) -> str:
        """What to tell the user after ``acquire`` returned False."""
        return self.DENIED_MESSAGE if self.failure == "denied" else self.BUSY_MESSAGE

    @property
    def held(self) -> bool:
        return self._handle is not None or self.scope == "none"

    @staticmethod
    def _kernel32():
        import ctypes
        from ctypes import wintypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        return k, ctypes

    def acquire(self) -> bool:
        if self.held:
            return True
        if sys.platform != "win32":
            self.scope = "none"
            return True
        k, ctypes = self._kernel32()
        self.failure = None
        handle = k.CreateMutexW(None, False, "Global\\" + self.name)
        if not handle:
            error = ctypes.get_last_error()
            if error == _ERROR_ACCESS_DENIED:
                self.failure = "denied"
                return False
            raise EngineUnavailable(self.UNAVAILABLE_MESSAGE.format(action="create", error=error))
        result = k.WaitForSingleObject(handle, 0)
        if result in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
            self._handle = handle
            self.scope = "machine"
            return True
        error = ctypes.get_last_error()
        k.CloseHandle(handle)
        if result == _WAIT_TIMEOUT:
            self.failure = "busy"
            return False
        raise EngineUnavailable(self.UNAVAILABLE_MESSAGE.format(action="check", error=error))

    def release(self) -> None:
        if self.scope == "none":
            self.scope = None
            return
        if self._handle is None:
            return
        handle, self._handle = self._handle, None
        k, _ctypes = self._kernel32()
        try:
            k.ReleaseMutex(handle)
        finally:
            k.CloseHandle(handle)
            self.scope = None


# --------------------------------------------------------------------------- #
# Hardware
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class GpuInfo:
    name: str
    memory_mb: int


_GPU_CACHE: dict = {}


def _query_nvidia_smi() -> Optional[GpuInfo]:
    from shared import subprocess_utils

    try:
        result = subprocess_utils.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15)
    except Exception:  # noqa: BLE001 - no NVIDIA driver is an answer, not an error
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    name, _, memory = result.stdout.strip().splitlines()[0].partition(",")
    try:
        return GpuInfo(name.strip(), int(float(memory.strip())))
    except ValueError:
        return GpuInfo(name.strip(), 0)


#: Replaceable by tests; production always asks the driver.
gpu_probe: Callable[[], Optional[GpuInfo]] = _query_nvidia_smi


def detect_gpu(refresh: bool = False) -> Optional[GpuInfo]:
    """The first NVIDIA GPU the driver reports, or ``None``. Asked once per process."""
    if refresh or "gpu" not in _GPU_CACHE:
        _GPU_CACHE["gpu"] = gpu_probe()
    return _GPU_CACHE["gpu"]


# --------------------------------------------------------------------------- #
# A worker's PATH
# --------------------------------------------------------------------------- #
def _foreign_environment(entry: str, own: Path) -> bool:
    """Whether a ``PATH`` entry belongs to a Python environment other than *own*: a venv's ``Scripts``/``bin`` (its
    folder or the one above holds ``pyvenv.cfg``) or a conda environment's folders (``conda-meta`` up to two levels
    above, which covers ``Library\\bin``). Ordinary folders -- Windows, the GPU driver, CUDA, a base Python -- are not."""
    folder = Path(entry.strip().strip('"'))
    candidates = (folder, folder.parent, folder.parent.parent)
    try:
        for candidate in candidates[:2]:
            if (candidate / "pyvenv.cfg").is_file():
                return not venv_layout.same_path(candidate, own)
        return any((candidate / "conda-meta").is_dir() for candidate in candidates)
    except OSError:
        return False


def scrubbed_path(value: str, own: Path) -> str:
    """*value* (a ``PATH``) without empty entries and without folders of any other Python environment (the app's own
    ``env/.venv`` included). Order is kept; nothing is added."""
    return os.pathsep.join(entry for entry in value.split(os.pathsep)
                           if entry.strip() and not _foreign_environment(entry, own))
