"""env_ownership.py — the evidence that an environment folder is one this copy of the app made. Standard library only.

One identity and one small record mechanism for every environment (v0.9.0 P02-B-R2 introduced them for the base ``env/.venv``
in ``act.runtime.bootstrap.bootstrap``; P02-C moved them here, unchanged, so the engine environments use the same ones):

* :func:`directory_identity` -- which folder this is, kept through a rename and a restart.
* :func:`read_record` / :func:`write_record` -- a small JSON record in this copy's runtime data, read strictly and
  replaced atomically, never through a link. *folders* is how many folders above the record are judged (and, when
  writing, made one at a time): ``files/runtime-data/base-environment.json`` has two,
  ``files/runtime-data/<engine>/environment.json`` three.
* :func:`rename_new` -- publish a reserved folder at its place, never over anything.

What a record says, and what may be done on the strength of it, stays its owner's: ``act.runtime.bootstrap.bootstrap`` (the base
environment and its replacement transaction) and ``act.runtime.env.engine_env`` (the engine environments). Nothing here runs or
deletes anything but its own temporary file.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import time
from pathlib import Path
from typing import Optional

from act.runtime.env import venv_layout

#: Windows file systems whose folder ids are kept through a rename and a restart.
IDENTITY_FILESYSTEMS = ("NTFS", "ReFS")
_MAX_RECORD_BYTES = 64 * 1024
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
#: Windows refusals worth one more try when a folder just made is renamed: access denied and sharing violation, which a
#: rename gets while an indexer or a scanner briefly has the folder open. Anything still refused after the last delay is
#: real, and is reported.
_RENAME_TRANSIENT_WINERRORS = (5, 32)
_RENAME_RETRY_DELAYS_S = (0.01, 0.02, 0.04, 0.08, 0.16)


def directory_identity(path, anchor) -> Optional[list]:
    """``[file id, birth time in ns]`` of the real folder at *path*, or None when it cannot be told.

    None for: nothing there, a link or any other reparse point, a file, a folder on another volume than *anchor* (the
    installation folder: something mounted there), or a file system that gives no id or no birth time. NTFS keeps both
    through a rename and a restart, and a folder deleted and made again gets a new id (measured on HOME-PC with the
    pinned Python, 2026-12-04); APFS and HFS+ keep the inode and the creation date the same way. The volume is compared
    with the installation folder's at the moment of use instead of being recorded, because macOS numbers volumes as it
    mounts them. Reads metadata only."""
    try:
        info = os.lstat(path)
        parent = os.stat(anchor)
    except (OSError, ValueError):
        return None
    if (stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT
            or not stat.S_ISDIR(info.st_mode) or info.st_dev != parent.st_dev or not info.st_ino):
        return None
    birth = getattr(info, "st_birthtime_ns", None)
    if birth is None:
        seconds = getattr(info, "st_birthtime", None)
        if seconds is None:
            return None
        birth = int(seconds * 1_000_000_000)
    return [int(info.st_ino), int(birth)]


def filesystem_name(path) -> Optional[str]:
    """Windows: the file system of the volume *path* is on ("NTFS", "ReFS", "exFAT", ...), or None when it cannot be
    told (and on every other system). Two kernel32 calls, no process."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        volume = ctypes.create_unicode_buffer(1024)
        if not kernel32.GetVolumePathNameW(str(path), volume, len(volume)):
            return None
        name = ctypes.create_unicode_buffer(261)
        if not kernel32.GetVolumeInformationW(volume.value, None, 0, None, None, None, name, len(name)):
            return None
        return name.value or None
    except Exception:  # noqa: BLE001 - not knowing is "cannot be told"
        return None


class _Duplicate(ValueError):
    pass


def _strict_pairs(pairs) -> dict:
    seen: dict = {}
    for key, value in pairs:
        if key in seen:
            raise _Duplicate(f"duplicate key {key!r}")
        seen[key] = value
    return seen


def _refuse_constant(name):
    raise ValueError(f"{name} is not a number")


def record_link(path: Path, folders: int) -> Optional[Path]:
    """The first of the record's *folders* folders (outermost first) or the record itself that is a link, or None. What
    is above them is trusted, as everywhere (``venv_layout.unsafe_component``)."""
    path = Path(path)
    for part in (*reversed(path.parents[:folders]), path):
        if venv_layout.is_link(part):
            return part
    return None


def read_record(path: Path, folders: int) -> tuple[Optional[object], str]:
    """The JSON at *path*, or why it cannot be trusted; ``(None, "")`` when there is none. Strict: reached through no
    link, a regular file of at most 64 KB, no duplicate keys, no NaN."""
    path = Path(path)
    linked = record_link(path, folders)
    if linked is not None:
        return None, f"{linked} is a link"
    try:
        if not os.path.lexists(path):
            return None, ""
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_RECORD_BYTES:
            return None, "it is not a small file"
        data = json.loads(path.read_bytes().decode("utf-8"), object_pairs_hook=_strict_pairs,
                          parse_constant=_refuse_constant)
    except (OSError, ValueError, UnicodeDecodeError, RecursionError) as exc:  # RecursionError: nested deeper than json reads
        return None, f"it cannot be read ({exc.__class__.__name__})"
    return data, ""


def write_record(path: Path, data: dict, folders: int) -> None:
    """Replace the record atomically: a new temporary file beside it, flushed, then one rename. Raises ``OSError``; on
    any failure the previous record is still the one in place. Neither the file nor its folders may be links: each folder
    is judged before it is made (one at a time, so none is ever made through a link) and all are judged again just
    before the rename that publishes the record."""
    path = Path(path)
    folder = path.parent
    for part in reversed(path.parents[:folders]):
        if venv_layout.is_link(part):
            raise OSError(f"{part} is a link")
        if not os.path.lexists(part):
            try:
                os.mkdir(part)
            except FileExistsError:
                pass
        if venv_layout.is_link(part) or not part.is_dir():
            raise OSError(f"{part} is a link or not a folder")
    linked = record_link(path, folders)
    if linked is not None:
        raise OSError(f"{linked} is a link")
    temporary = folder / f".{path.name}.{os.getpid()}-{os.urandom(4).hex()}.tmp"
    try:
        with open(temporary, "x", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        linked = record_link(path, folders)
        if linked is not None:
            raise OSError(f"{linked} became a link while the record was written; it was not published")
        os.replace(temporary, path)
    finally:
        # nothing is deleted through a link: a temporary file left behind a folder swapped for one stays where it is
        if record_link(path, folders) is None and os.path.lexists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass


def rename_new(source: Path, destination: Path, *, sleep=time.sleep) -> None:
    """``os.rename`` of a folder to a path that does not exist yet, with a short bounded Windows retry. Never
    overwrites; raises ``OSError``."""
    for delay in (*_RENAME_RETRY_DELAYS_S, None):
        if os.path.lexists(destination):
            raise FileExistsError(f"{destination} already exists")
        try:
            os.rename(source, destination)
            return
        except OSError as exc:
            if delay is None or getattr(exc, "winerror", None) not in _RENAME_TRANSIENT_WINERRORS:
                raise
        sleep(delay)
