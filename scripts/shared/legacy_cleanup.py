"""legacy_cleanup.py — what earlier versions left behind, offered for removal with the person's consent (v0.8.2 Phase 6).

Updating a copy of the app from v0.8.1 or earlier leaves things nothing reads any more: the v0.8.1 pip-era package store
and pip cache, the earlier Qwen3 and OmniVoice wheel stores, earlier engine environments the app retired to a
``set-aside`` folder after their replacement was installed and proved, uv scratch folders from before uv operations
recorded their owner, and -- once no environment of this copy runs on it any more -- the Python interpreter v0.7.0 to
v0.8.1 placed in ``files/runtime-data/python``. Nothing here runs on its own: Preferences & Data asks for a
:func:`survey`, shows it with every size, and only a person's Yes calls :func:`remove` with the items they accepted.

The rules, in the order they are applied:

* **Exact places only.** Every candidate is a fixed path below ``files/runtime-data`` (or an app-made set-aside folder
  whose name and note say the app retired it there). Nothing is searched for; nothing else is ever offered.
* **Never through a link.** An item that is, or is reached through, a symlink or junction is not offered, nor one that
  holds a junction or a link to a folder. Off Windows a Python layout holds file links of its own (a Mac interpreter's
  ``bin/python3 -> python3.12``, an environment's ``bin/python``): such a link is removed as a name, never followed,
  so what it points at is never changed (v0.8.2 Phase 6 macOS acceptance; Windows layouts hold none).
* **Never what is still needed.** The earlier interpreter is offered only when no environment of this copy -- the app's
  ``.venv``, an earlier version's engine still in use, a new engine, the environment a repair set aside and the engines
  it holds -- names it in its ``pyvenv.cfg``. An environment folder or ``pyvenv.cfg`` that cannot be read keeps it:
  an incomplete inventory is never proof that nothing runs on it. A set-aside the app did not make (``foreign-*``,
  ``venv-engines-*``) is someone's data and is only reported. The base environment a repair is still replacing
  (``.venv.replaced``) is never touched.
* **Nothing in use.** :func:`remove` holds this copy's environment lease (``shared.engine_lease``: every install or
  repair, and any OmniVoice conversion or worker, refuses it) for the whole removal, surveys again under it,
  and removes only what is still offered then. A refusal removes nothing.

Standard library only: the bootstrap may import it before the app's environment exists.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from shared import app_python, uv_runner, venv_layout

#: The engines whose runtime folders may hold a ``set-aside`` of retired environments. ``qwen3`` stays although v0.9.0
#: P01-C removed that engine: what an earlier version set aside there is still an earlier version's leftover (P02).
ENGINE_KEYS = ("qwen3", "omnivoice", "kokoro", "chatterbox")
#: The folder-name prefixes the app gives an environment it retired itself (``engine_env.retire`` labels and
#: ``omnivoice_setup.RETIRED_PREFIX``); each also carries the note below.
APP_RETIRED_PREFIXES = ("nested-qwen3-", "nested-omnivoice-", "legacy-venv-omnivoice-")
RETIRED_NOTE_NAME = "RETIRED-READ-ME.txt"
#: A uv scratch folder with no owner record is offered only once it is this old (no operation runs this long).
UNOWNED_SCRATCH_AGE_S = 24 * 3600

KIND_STORE = "store"
KIND_SET_ASIDE = "set-aside"
KIND_SCRATCH = "scratch"
KIND_INTERPRETER = "interpreter"


@dataclass(frozen=True)
class Item:
    id: str  # stable: the relative path, posix
    kind: str
    label: str  # what a person reads
    path: Path
    size: int
    removable: bool
    reason: str = ""  # why it is offered, or why not

    @property
    def relative(self) -> str:
        return self.id


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _removable_link(path: Path) -> bool:
    """Whether a link found *inside* a candidate is removed with it as a name: off Windows, a symbolic link that does
    not lead to a folder (a dangling one included). ``shutil.rmtree`` unlinks it without following it. A junction, any
    other Windows reparse point and a link to a folder still keep the candidate."""
    if os.name == "nt":
        return False
    try:
        return stat.S_ISLNK(os.lstat(path).st_mode) and not os.path.isdir(path)
    except OSError:
        return False


def _has_link(root: Path, path: Path) -> Optional[str]:
    """A link at *path* or on the way to it, or one inside it that is not removed as a name; ``None`` when there is
    none."""
    unsafe = venv_layout.unsafe_component(root, path)
    if unsafe is not None:
        return str(unsafe)
    stack = [path]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    full = Path(entry.path)
                    if venv_layout.is_link(full):
                        if _removable_link(full):
                            continue
                        return str(full)
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(full)
        except OSError:
            return str(folder)  # unreadable: never offered
    return None


def _size(path: Path) -> int:
    total, stack = 0, [path]
    while stack:
        folder = stack.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        stack.append(Path(entry.path))
                    else:
                        total += info.st_size
        except OSError:
            pass
    return total


def _item(root: Path, path: Path, kind: str, label: str, why: str) -> Optional[Item]:
    if not os.path.lexists(path):
        return None
    link = _has_link(root, path)
    if link is not None or not path.is_dir():
        reason = (f"not offered: it is, holds or is reached through a link ({Path(link).name})" if link is not None
                  else "not offered: it is not a folder")
        return Item(_rel(root, path), kind, label, path, 0, False, reason)
    return Item(_rel(root, path), kind, label, path, _size(path), True, why)


# --------------------------------------------------------------------------- #
#  Which environments still run on the earlier interpreter
# --------------------------------------------------------------------------- #
#: A folder that is not there, or is not a folder, holds no environment; any other refusal leaves it unknown.
_ABSENT = (FileNotFoundError, NotADirectoryError)


def _folders_in(parent: Path, unread: list[Path]) -> list[Path]:
    """The folders directly inside *parent* (links to folders included); *parent* goes to *unread* when it, or an
    entry of it, cannot be read."""
    try:
        with os.scandir(parent) as entries:
            found = []
            for entry in entries:
                try:
                    if entry.is_dir():
                        found.append(Path(entry.path))
                except _ABSENT:
                    continue  # a link that leads nowhere holds nothing
                except OSError:
                    unread.append(Path(entry.path))
            return found
    except _ABSENT:
        return []
    except OSError:
        unread.append(parent)
        return []


def _environments(root: Path) -> tuple[list[Path], list[Path]]:
    """Every place an environment of this copy may be (what may still name the earlier interpreter), and every place
    whose contents could not be read: an inventory with an unread place is incomplete, never proof of absence."""
    places = [root / ".venv", root / ".venv.replaced", root / ".venv-qwen3", root / ".venv-omnivoice"]
    unread: list[Path] = []
    for parent in (root / ".venv" / venv_layout.ENGINES_DIRNAME, root / ".venv.replaced" / venv_layout.ENGINES_DIRNAME,
                   root / ".venv-engines"):
        places += _folders_in(parent, unread)
    for key in ENGINE_KEYS:
        for holder in _folders_in(root / "files" / "runtime-data" / key / "set-aside", unread):
            places += [holder] + _folders_in(holder, unread)
    return places, unread


def _pyvenv_home(env: Path) -> tuple[Optional[str], bool]:
    """``(home, known)`` from ``env/pyvenv.cfg``: ``(None, True)`` when there is none (not an environment), and
    ``known`` False when one is there but cannot be read or names no home (it may still run on anything)."""
    try:
        text = (env / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    except _ABSENT:
        return None, True
    except OSError:
        return None, False
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip().lower() == "home" and value.strip():
            return value.strip(), True
    return None, False


def interpreter_references(root) -> tuple[list[str], list[str]]:
    """``(users, unknown)``, relative paths: the environments whose ``pyvenv.cfg`` names the earlier interpreter as
    their home, and the places that could not be checked. Only both empty means nothing runs on it."""
    root = Path(root)
    legacy_home = app_python.own_homes(root)[1]
    places, unread = _environments(root)
    users, unknown = [], [_rel(root, place) for place in unread]
    for env in places:
        home, known = _pyvenv_home(env)
        if not known:
            unknown.append(_rel(root, env))
        elif home is not None and venv_layout.same_path(home, legacy_home):
            users.append(_rel(root, env))
    return sorted(users), sorted(set(unknown))


def interpreter_users(root) -> list[str]:
    """The environments (relative paths) whose ``pyvenv.cfg`` names the earlier interpreter as their home."""
    return interpreter_references(root)[0]


def _unknown_reason(unknown: list[str]) -> str:
    return ("not offered: " + ", ".join(unknown) + " could not be read, so it cannot be told whether an environment "
            "there still runs on it")


# --------------------------------------------------------------------------- #
#  The survey
# --------------------------------------------------------------------------- #
def survey(root) -> list[Item]:
    """What earlier versions left in this copy, each with its size and whether it is offered (and why). Read-only."""
    root = Path(os.path.abspath(str(root)))
    data = root / "files" / "runtime-data"
    items: list[Item] = []
    stores = (
        (data / "python-packages", "Package files v0.8.1 and earlier installed the app from (uv's cache replaced them)"),
        (data / "pip-cache", "pip's download cache from v0.8.1 and earlier"),
        (data / "qwen3" / "cache" / "wheels", "Qwen3 package files v0.7.0-v0.8.1 kept between installs"),
        (data / "qwen3" / "cache" / "pip", "Qwen3's pip cache from v0.7.0-v0.8.1"),
        (data / "omnivoice" / "cache" / "wheels", "OmniVoice package files v0.8.0-v0.8.1 kept between installs"),
    )
    for path, label in stores:
        found = _item(root, path, KIND_STORE, label, "no longer read: every environment now installs from its uv lock")
        if found is not None:
            items.append(found)
    for key in ENGINE_KEYS:
        try:
            holders = sorted((data / key / "set-aside").iterdir())
        except OSError:
            continue
        for holder in holders:
            ours = holder.name.startswith(APP_RETIRED_PREFIXES) and (holder / RETIRED_NOTE_NAME).is_file()
            label = f"An earlier {key} voice engine the app retired after installing its replacement"
            if not ours:
                items.append(Item(_rel(root, holder), KIND_SET_ASIDE, f"A folder moved aside from the {key} engine's place",
                                  holder, 0, False, "not offered: the app did not make it, so it may be someone's data"))
                continue
            found = _item(root, holder, KIND_SET_ASIDE, label, "superseded: its replacement is installed and proved")
            if found is not None:
                items.append(found)
    now = time.time()
    scratch = uv_runner.scratch_root(root)
    try:
        entries = sorted(scratch.iterdir())
    except OSError:
        entries = []
    for entry in entries:
        if not uv_runner._SCRATCH_NAME.fullmatch(entry.name) or (entry / uv_runner.OWNER_NAME).exists():
            continue  # an owned folder is the app's own business (uv_runner.clear_stale_scratch)
        try:
            old = now - entry.lstat().st_mtime > UNOWNED_SCRATCH_AGE_S
        except OSError:
            continue
        found = _item(root, entry, KIND_SCRATCH, "A uv working folder from before uv operations recorded their owner",
                      "left by an operation that ended long ago")
        if found is not None:
            items.append(found if old else Item(found.id, found.kind, found.label, found.path, found.size, False,
                                                "not offered: it is recent, so an operation may still own it"))
    legacy = app_python.legacy_home(root)
    found = _item(root, legacy, KIND_INTERPRETER, "The Python that v0.7.0 to v0.8.1 ran on",
                  "no environment of this copy runs on it any more")
    if found is not None and found.removable:
        users, unknown = interpreter_references(root)
        retired = {item.id for item in items if item.kind == KIND_SET_ASIDE and item.removable}
        blocking = [user for user in users if not any(user == r or user.startswith(r + "/") for r in retired)]
        if unknown:
            found = Item(found.id, found.kind, found.label, found.path, found.size, False, _unknown_reason(unknown))
        elif blocking:
            found = Item(found.id, found.kind, found.label, found.path, found.size, False,
                         "not offered: still used by " + ", ".join(blocking))
        elif users:
            found = Item(found.id, found.kind, found.label, found.path, found.size, True,
                         "offered with the earlier engines that run on it (" + ", ".join(users) + ")")
    if found is not None:
        items.append(found)
    return items


def offered(items: Iterable[Item]) -> list[Item]:
    return [item for item in items if item.removable]


def format_bytes(count: int) -> str:
    for unit, size in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if count >= size:
            return f"{count / size:.1f} {unit}"
    return f"{count} bytes"


def describe(items: Iterable[Item]) -> str:
    """The consent text: every offered item with its size and folder, the total, and what is kept and why."""
    items = list(items)
    chosen = offered(items)
    lines = [f"- {item.label}: {format_bytes(item.size)}\n  ({item.relative})" for item in chosen]
    total = sum(item.size for item in chosen)
    text = (f"Earlier versions of the app left {format_bytes(total)} that nothing uses any more:\n\n" + "\n".join(lines)
            + "\n\nModels, voices, settings, books and your audio are not part of this and are never removed.")
    kept = [item for item in items if not item.removable]
    if kept:
        text += "\n\nKept:\n" + "\n".join(f"- {item.relative}: {item.reason}" for item in kept)
    return text


@dataclass(frozen=True)
class Outcome:
    removed: tuple[str, ...]
    freed: int
    skipped: tuple[tuple[str, str], ...]  # (id, why)
    refused: str = ""  # the lease could not be taken: nothing was removed


def _retry_writable(function, target, exc) -> None:
    """``shutil.rmtree``'s error handler: a read-only file (a wheel store on Windows) has the flag cleared and is tried
    once more. Never through a link: ``os.chmod`` would change what the link points at."""
    if venv_layout.is_link(target):
        raise exc
    os.chmod(target, stat.S_IWRITE)
    function(target)


def _remove_tree(path: Path) -> None:
    shutil.rmtree(path, onexc=_retry_writable)


def remove(root, ids: Iterable[str], *, lease=None) -> Outcome:
    """Remove the accepted items (*ids* from :func:`survey`) that are still offered when surveyed again under this
    copy's environment lease. The earlier interpreter goes last, and only if nothing still runs on it then."""
    from shared import engine_lease

    root = Path(os.path.abspath(str(root)))
    wanted = list(dict.fromkeys(ids))
    lease = engine_lease.EnvironmentLease(root) if lease is None else lease
    try:
        lease.take()
    except engine_lease.Refused as exc:
        return Outcome((), 0, (), refused=str(exc))
    removed, skipped, freed = [], [], 0
    try:
        order = {KIND_STORE: 0, KIND_SCRATCH: 0, KIND_SET_ASIDE: 1, KIND_INTERPRETER: 2}
        current = {item.id: item for item in survey(root)}  # again, now that nothing can start under the lease
        for item_id in sorted(wanted, key=lambda i: order.get(current[i].kind, 3) if i in current else 4):
            item = current.get(item_id)
            if item is not None and item.kind == KIND_INTERPRETER:  # once more, after the engines above went
                item = {i.id: i for i in survey(root)}.get(item_id)
            if item is None:
                skipped.append((item_id, "it is no longer there"))
                continue
            if item.kind == KIND_INTERPRETER:
                users, unknown = interpreter_references(root)
                if users or unknown:
                    skipped.append((item_id, ("still used by " + ", ".join(users)) if users
                                    else _unknown_reason(unknown).removeprefix("not offered: ")))
                    continue
            if not item.removable:
                skipped.append((item_id, item.reason))
                continue
            try:
                _remove_tree(item.path)
            except OSError as exc:
                skipped.append((item_id, f"could not be removed ({exc.strerror or exc}); what is left stays"))
                continue
            if os.path.lexists(item.path):
                skipped.append((item_id, "could not be removed completely; what is left stays"))
                continue
            removed.append(item_id)
            freed += item.size
    finally:
        lease.release()
    return Outcome(tuple(removed), freed, tuple(skipped))


def summary(outcome: Outcome) -> str:
    if outcome.refused:
        return outcome.refused
    text = f"Removed {len(outcome.removed)} item(s), {format_bytes(outcome.freed)} freed."
    if outcome.skipped:
        text += " Kept: " + "; ".join(f"{item} ({why})" for item, why in outcome.skipped)
    return text


def to_json(items: Iterable[Item]) -> str:
    return json.dumps([{"id": i.id, "kind": i.kind, "size": i.size, "removable": i.removable, "reason": i.reason}
                       for i in items], indent=1)
