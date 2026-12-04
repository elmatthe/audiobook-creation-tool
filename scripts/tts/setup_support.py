"""setup_support.py — what every optional install shares: verified downloads, contained commands, one installer.

Extracted unchanged from ``qwen3_setup`` in v0.9.0 P01-B so that the optional setup (``optional_setup_acquire``,
``optional_setup_health``), OmniVoice's installer (``omnivoice_setup``) and Kokoro's and spaCy's acquisition no longer
depend on a Qwen3 module. Each engine's installer keeps its own plan, packages, models and words; this module holds:

* :func:`download_file` -- one file fetched to a ``.part`` and resumed from it (HTTP ``Range``) up to a bounded number
  of attempts, never written through a link, accepted only when its size AND SHA-256 match what was approved; Cancel
  is honoured within half a second, even during a back-off. The default opener is ``urllib.request.urlopen``, the one
  network door the test suite closes.
* :func:`run_command` -- a command (uv, pip, an engine's load probe) run to completion inside the app's process
  containment (``shared.process_containment.spawn(require_job=True)``: never run uncontained), its output streamed line
  by line, its whole tree stopped on Cancel. The test suite replaces it (``conftest``), so callers look it up here at
  call time.
* :class:`InstallLock` -- one optional install or repair of this copy at a time (``setup.lock``, which a repair of the
  app's own environment takes first too), never while a Qwen3 conversion uses its files. Its Qwen3 part (that
  engine's ``inference.lock`` and ``engine.lock``, and its Windows wording) is removed together with Qwen3 in P01-C.
* :class:`SetupError` / :class:`SetupCancelled`, :func:`free_bytes`, :data:`DISK_MARGIN_BYTES`, :data:`HUB_URL` /
  :func:`hub_url`.

Everything is blocking and written for a worker thread; nothing here touches Tk.
"""

from __future__ import annotations

import http.client
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from shared import engine_policy
from shared import process_containment
from tts import runtime_support

HUB_URL = "https://huggingface.co/{repo}/resolve/{revision}/{path}"

DOWNLOAD_BLOCK = 1 << 20
READ_TIMEOUT_S = 20.0  # also bounds how long a Cancel can wait on a stalled connection
MAX_ATTEMPTS = 5
BACKOFF_S = (2.0, 5.0, 15.0, 30.0)
#: Free space kept in reserve beyond the bytes an install itself needs (temp files, hashing, the OS).
DISK_MARGIN_BYTES = 2 * 10**9


class SetupError(RuntimeError):
    """An install, verify or repair step failed. The message is fit to show a non-technical user."""


class SetupCancelled(Exception):
    """The user cancelled. Whatever was completed is kept; the next attempt continues from it."""


CancelCheck = Callable[[], bool]


def _check_cancel(cancel_check: Optional[CancelCheck]) -> None:
    if cancel_check is not None and cancel_check():
        raise SetupCancelled()


def free_bytes(path: Path) -> int:
    probe = Path(path)
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    return shutil.disk_usage(probe).free


# --------------------------------------------------------------------------- #
# Locking: one installer at a time, and never while a conversion is using the voices
# --------------------------------------------------------------------------- #
_PROCESS_LOCK = threading.Lock()
_HOLDER: Optional[int] = None  # the thread holding the process's InstallLock, while one does


class InstallLock:
    """Exclusive right to change this copy's optional installation.

    Two operating-system file locks plus an in-process lock: ``setup.lock`` (:func:`runtime_support.setup_lock_path`)
    keeps two installs/repairs of THIS copy apart -- and keeps a repair of the app's own environment
    (``shared.engine_lease``, which takes ``setup.lock`` first) from setting aside the folder an engine is being created
    in -- and ``inference.lock`` beside it -- the same lock every Qwen3 conversion of this copy holds while it runs --
    keeps an install from replacing files a worker has open. Both live in this installation's own runtime folder, so
    they protect its files, not the machine: a separate copy of the app has its own files and its own locks. The
    GPU/RAM side -- one model loaded at a time across every copy -- is each engine's ``MachineGuard``
    (``runtime_support.MachineGuard``). The operating system drops all of them when a process ends however it ends, so a
    crash can never leave a stale lock behind.

    ``engine.lock`` (held by a running Qwen3 worker itself) is checked, not kept: a worker whose app has gone holds
    nothing else, and installing under it would change files it is running. It is released at once because every
    worker this copy starts is started under ``inference.lock``, which this lock holds -- so none can start meanwhile
    except the installer's own probe, which must be able to take it.

    ``inference.lock``, ``engine.lock`` and the Windows wording are Qwen3's; P01-C removes them together with Qwen3.
    """

    def __init__(self) -> None:
        setup = runtime_support.setup_lock_path()
        self._setup = runtime_support.FileLock(setup)
        self._inference = runtime_support.FileLock(setup.with_name("inference.lock"))
        self._held = False

    @staticmethod
    def held_by_this_thread() -> bool:
        return _HOLDER == threading.get_ident()

    def acquire(self) -> None:
        global _HOLDER
        # macOS P4C: a Mac offers no Qwen3 voice (``shared.engine_policy``) but runs its Kokoro and spaCy installs under
        # this lock, so its two "already being installed" refusals name no engine there. Windows' words as released.
        voices = ("The Qwen3 voices", "The Qwen3 voices of this copy of the app") if engine_policy.is_offered(
            engine_policy.QWEN3) else ("Voices of this copy of the app",) * 2
        if not _PROCESS_LOCK.acquire(blocking=False):
            raise SetupError(f"{voices[0]} are already being installed or repaired. Wait for that to finish.")
        try:
            if not self._setup.acquire():
                raise SetupError(f"{voices[1]} are already being installed or "
                                 "repaired, or the app's own environment is being repaired. Wait for that to finish.")
            if not self._inference.acquire():
                self._setup.release()
                raise SetupError("The Qwen3 voices are being used by a conversion right now. Let it finish, or cancel "
                                 "it, before installing or repairing.")
            engine = runtime_support.FileLock(self._setup.path.with_name("engine.lock"))
            try:
                free = engine.acquire()
            finally:
                engine.release()
            if not free:
                self._inference.release()
                self._setup.release()
                raise SetupError("The Qwen3 voice engine is still running (a conversion that has not stopped yet). "
                                 "Close the app and try again. Nothing was changed.")
            self._held = True
            _HOLDER = threading.get_ident()
        except BaseException:
            if not self._held:
                self._inference.release()
                self._setup.release()
            _PROCESS_LOCK.release()
            raise

    def release(self) -> None:
        global _HOLDER
        if self._held:
            self._inference.release()
            self._setup.release()
            self._held = False
            _HOLDER = None
            _PROCESS_LOCK.release()

    def __enter__(self) -> "InstallLock":
        self.acquire()
        return self

    def __exit__(self, *exc) -> None:
        self.release()


# --------------------------------------------------------------------------- #
# Downloading one file: resumable, bounded, verified
# --------------------------------------------------------------------------- #
Opener = Callable[[urllib.request.Request], object]


def _default_opener(request: urllib.request.Request):
    # ``urllib.request.urlopen`` on purpose: it is the one network door the test suite closes (conftest), so a test that
    # forgets to inject an opener fails loudly instead of downloading gigabytes.
    return urllib.request.urlopen(request, timeout=READ_TIMEOUT_S)


def hub_url(spec, name: str) -> str:
    """The Hugging Face URL of *name* in a model pinned at a commit (*spec* has ``repo`` and ``revision``)."""
    return HUB_URL.format(repo=spec.repo, revision=spec.revision, path=name)


def download_file(url: str, destination: Path, size: int, sha256: str, *, opener: Optional[Opener] = None,
                  progress: Optional[Callable[[int], None]] = None, cancel_check: Optional[CancelCheck] = None,
                  sleep: Callable[[float], None] = time.sleep, attempts: int = MAX_ATTEMPTS) -> None:
    """Fetch ``url`` to ``destination``, resuming a ``.part`` file, and accept it only if size and SHA-256 match.

    ``progress(n)`` reports the bytes written by each block (including the bytes a resumed ``.part`` already held,
    reported once at the start). A cancel keeps the ``.part`` so the next attempt resumes. A file that downloads in
    full but fails its hash is deleted (resuming it would only reproduce the corruption) and fetched afresh, once per
    attempt, so a flaky link cannot loop forever.
    """
    open_url = opener or _default_opener
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + ".part")
    last_error = "unknown error"
    for attempt in range(max(attempts, 1)):
        _check_cancel(cancel_check)
        if runtime_support.scratch_is_unsafe(part):
            runtime_support.remove_entry(part)  # a link (or shared file) here would send the appended bytes somewhere else
        have = part.stat().st_size if part.is_file() else 0
        if have > size:
            part.unlink()
            have = 0
        if progress is not None and have and attempt == 0:
            progress(have)
        try:
            if have < size:
                _fetch_into(open_url, url, part, have, size, progress, cancel_check)
            if part.stat().st_size != size:
                raise SetupError(f"the downloaded file has {part.stat().st_size} bytes, expected {size}")
            if runtime_support.sha256_file(part) != sha256:
                part.unlink()
                raise SetupError("the downloaded file does not match its expected SHA-256")
            os.replace(part, destination)
            return
        except SetupCancelled:
            raise
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, SetupError,
                ConnectionError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 404):
                raise SetupError(f"The download was refused by the server (HTTP {exc.code}) for {destination.name}. "
                                 "Check your internet connection and try again later.") from exc
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 416:
                part.unlink(missing_ok=True)  # the partial file no longer fits what the server has: start that file over
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt + 1 < attempts:
                _backoff(BACKOFF_S[min(attempt, len(BACKOFF_S) - 1)], sleep, cancel_check)
    raise SetupError(f"Could not download {destination.name} after {attempts} attempts ({last_error}). "
                     "Your progress is kept; run Install / repair again to continue.")


BACKOFF_SLICE_S = 0.5


def _backoff(delay: float, sleep: Callable[[float], None], cancel_check: Optional[CancelCheck]) -> None:
    """Wait out a retry delay in short slices so a Cancel is honoured within half a second, not after 30 seconds."""
    if cancel_check is None:
        sleep(delay)
        return
    remaining = delay
    while remaining > 0:
        _check_cancel(cancel_check)
        step = min(BACKOFF_SLICE_S, remaining)
        sleep(step)
        remaining -= step
    _check_cancel(cancel_check)


def _check_response(status: int, headers, have: int, size: int) -> None:
    """Refuse a response that cannot be the bytes the manifest describes, before writing any of them."""
    encoding = (headers.get("Content-Encoding") if headers is not None else None) or "identity"
    if encoding.lower() != "identity":
        raise SetupError(f"the server sent {encoding}-encoded data instead of the file")
    length = headers.get("Content-Length") if headers is not None else None
    if status == 206:
        expected = f"bytes {have}-{size - 1}/{size}"
        if headers is None or headers.get("Content-Range") != expected:
            raise SetupError("the server answered a different part of the file than was asked for")
    elif status == 200:
        if length is not None and int(length) != size:
            raise SetupError(f"the server's file is {length} bytes but {size} were expected")
    else:
        raise SetupError(f"unexpected HTTP status {status}")


def _fetch_into(open_url: Opener, url: str, part: Path, have: int, size: int,
                progress: Optional[Callable[[int], None]], cancel_check: Optional[CancelCheck]) -> None:
    """Append the rest of the file to ``part``, never writing more than the manifest says the file holds."""
    request = urllib.request.Request(url, headers={"User-Agent": "ACT-Qwen3-Setup", "Accept-Encoding": "identity"})
    if have:
        request.add_header("Range", f"bytes={have}-")
    with open_url(request) as response:
        status = getattr(response, "status", None) or response.getcode()
        _check_response(status, getattr(response, "headers", None), have, size)
        mode = "ab"
        if have and status == 200:  # the server ignored Range and is sending the whole file: start over
            mode, have = "wb", 0
        read = getattr(response, "read1", None) or response.read  # return what has arrived: a Cancel is not stuck on a stall
        with open(part, mode) as handle:
            written = have
            while True:
                _check_cancel(cancel_check)
                remaining = size - written
                block = read(min(DOWNLOAD_BLOCK, remaining + 1))  # one byte of slack: enough to notice a body that is too long
                if not block:
                    break
                if len(block) > remaining:
                    handle.write(block[:remaining])
                    raise SetupError(f"the server sent more data than the {size} bytes expected")
                handle.write(block)
                written += len(block)
                if progress is not None:
                    progress(len(block))
        if written != size:
            raise SetupError(f"the connection ended after {written} of {size} bytes")


# --------------------------------------------------------------------------- #
# Running one installer command, contained
# --------------------------------------------------------------------------- #
def run_command(cmd: list[str], *, env: dict, cwd: Path, on_line: Callable[[str], None],
                cancel_check: Optional[CancelCheck] = None) -> int:
    """Run a command to completion, streaming its combined output line by line; stop it if the user cancels."""
    lines: "queue.Queue[Optional[str]]" = queue.Queue()
    try:
        proc = process_containment.spawn(cmd, require_job=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                         env=env, cwd=str(cwd))
    except process_containment.ContainmentUnavailable as exc:
        raise SetupError("Windows would not let this app keep control of the install, so it was not started "
                         f"(it could not be stopped safely if you cancelled). ({exc})") from exc
    if sys.platform != "win32" and getattr(proc, "act_job", None) is None:
        try:
            return _follow_led_command(cmd, proc, on_line, cancel_check)
        finally:
            _command_finished(cmd, proc)

    def pump() -> None:
        try:
            for line in proc.stdout:  # type: ignore[union-attr]
                lines.put(line.rstrip("\r\n"))
        finally:
            lines.put(None)

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    try:
        while True:
            if cancel_check is not None and cancel_check():
                process_containment.kill_tree(proc)
                raise SetupCancelled()
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                continue
            if line is None:
                break
            if line:
                on_line(line)
        proc.wait(timeout=30)
        return proc.returncode if proc.returncode is not None else -1
    except BaseException:
        process_containment.kill_tree(proc)
        raise
    finally:
        reader.join(timeout=5)
        if not reader.is_alive() and proc.stdout is not None:
            proc.stdout.close()
        _command_finished(cmd, proc)


def _command_finished(cmd: list[str], proc) -> None:
    """The end of every :func:`run_command`, whichever way it went: the process is released (Windows: its Job Object
    is closed, which ends any straggler)."""
    process_containment.release(proc)


def _follow_led_command(cmd: list[str], proc, on_line: Callable[[str], None],
                        cancel_check: Optional[CancelCheck]) -> int:
    """:func:`run_command` on POSIX (v0.8.x P5-C): the command -- pip or an engine probe, leading its own process group
    -- is followed to ITS exit, not to the end of its output, and reaped only after its group has been ended
    (``shared.child_ownership.follow_lines``: proved, signalled, confirmed). Before, a build backend it left running in
    that group outlived the install, and one that held its output open kept this call waiting as long as it ran.

    Cancel ends the command's whole group at once (:class:`SetupCancelled`). A group that could not be proved the
    command's own, or not confirmed ended, is a :class:`SetupError` -- never its exit status, never a success, and never
    a clean Cancel either."""
    from shared import child_ownership, subprocess_utils

    owner = subprocess_utils.containment_owner()
    child = owner.child(proc) if owner is not None else None
    # Recorded at spawn when an owner started it; otherwise now, while this call alone holds it, unreaped.
    start = child.start_time if child is not None else child_ownership.process_start_time(proc.pid)

    def show(raw: str) -> None:
        line = raw.rstrip("\r\n")
        if line:
            on_line(line)

    try:
        retired = child_ownership.follow_lines(proc, start, show, stop=cancel_check)
    finally:
        if owner is not None and proc.returncode is not None:
            owner.forget(proc)
    problem = retired.problem()
    if problem is not None:
        happened = "was cancelled" if retired.stopped else f"ended (exit status {retired.returncode})"
        raise SetupError(f"An installer step ({os.path.basename(str(cmd[0]))}) {happened}, but what it started could "
                         f"not be confirmed ended: {problem}.")
    if retired.stopped:
        raise SetupCancelled()
    return retired.returncode
