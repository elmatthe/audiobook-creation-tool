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
* **Never through a link.** An item that is, or is reached through, or holds a symlink or junction is not offered.
* **Never what is still needed.** The earlier interpreter is offered only when no environment of this copy -- the app's
  ``.venv``, an earlier version's engine still in use, a new engine, the environment a repair set aside -- names it
  in its ``pyvenv.cfg``. A set-aside the app did not make (``foreign-*``, ``venv-engines-*``) is someone's data and is
  only reported. The base environment a repair is still replacing (``.venv.replaced``) is never touched.
* **Nothing in use.** :func:`remove` holds this copy's environment lease (``shared.engine_lease``: every install or
  repair, and any Qwen3 or OmniVoice conversion or worker, refuses it) for the whole removal, surveys again under it,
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

#: The engines whose runtime folders may hold a ``set-aside`` of retired environments.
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


def _has_link(root: Path, path: Path) -> Optional[str]:
    """A link at *path*, on the way to it, or anywhere inside it; ``None`` when there is none."""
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
def _environments(root: Path) -> list[Path]:
    """Every place an environment of this copy may be: what may still name the earlier interpreter."""
    places = [root / ".venv", root / ".venv.replaced", root / ".venv-qwen3", root / ".venv-omnivoice"]
    for parent in (root / ".venv" / venv_layout.ENGINES_DIRNAME, root / ".venv-engines"):
        try:
            places += [child for child in parent.iterdir() if child.is_dir()]
        except OSError:
            pass
    for key in ENGINE_KEYS:
        try:
            holders = list((root / "files" / "runtime-data" / key / "set-aside").iterdir())
        except OSError:
            continue
        for holder in holders:
            try:
                places += [holder] + [child for child in holder.iterdir() if child.is_dir()]
            except OSError:
                pass
    return places


def interpreter_users(root) -> list[str]:
    """The environments (relative paths) whose ``pyvenv.cfg`` names the earlier interpreter as their home."""
    root = Path(root)
    legacy_home = app_python.own_homes(root)[1]
    users = []
    for env in _environments(root):
        home = uv_runner.read_pyvenv_home(env)
        if home is not None and venv_layout.same_path(home, legacy_home):
            users.append(_rel(root, env))
    return sorted(users)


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
        users = interpreter_users(root)
        retired = {item.id for item in items if item.kind == KIND_SET_ASIDE and item.removable}
        blocking = [user for user in users if not any(user == r or user.startswith(r + "/") for r in retired)]
        if blocking:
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


def _remove_tree(path: Path) -> None:
    def retry(function, target, _exc):  # a read-only file (a wheel store on Windows): clear the flag and retry once
        os.chmod(target, stat.S_IWRITE)
        function(target)

    shutil.rmtree(path, onexc=retry)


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
            if item.kind == KIND_INTERPRETER and interpreter_users(root):
                skipped.append((item_id, "still used by " + ", ".join(interpreter_users(root))))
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
