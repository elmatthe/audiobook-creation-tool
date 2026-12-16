"""Whether ``env/.venv`` is this copy's own environment, and whether it may be run, synced into or replaced.

The base environment's ownership record (``files/runtime-data/base-environment.json``, :data:`OWNERSHIP_FILE`) is the
only evidence: never the folder's name, contents, ``pyvenv.cfg`` or a working interpreter (v0.9.0 P02-B-R2). This module
reads, judges and writes that record and words every refusal; it never moves or deletes a folder (``repair`` does, and
only what the record names). Standard library only.
"""

from __future__ import annotations

import os
import stat
import time
from pathlib import Path
from typing import Optional

from act.runtime.env import env_paths
from act.runtime.env import venv_layout
from act.runtime.env import uv as uv_runner
from act.runtime.env import env_ownership

from act.runtime.bootstrap import common


FRESH_INSTALL_ADVICE = ("This version of the app is installed in a new, empty folder: extract it there and start it "
                        "from there. Keep or delete this folder yourself once you have saved your files.")
#: v0.9.0 P02-B-R2 (the P02-B-R1 review's findings A, C, E, K): a ``.venv`` that this copy's ownership record does not
#: name -- an earlier version's environment, one another program or another copy made, a folder put there by hand, an
#: empty folder, a link, or a folder put in place of the one this copy made. Nothing about the folder itself is evidence:
#: not its name, an empty folder, its ``pyvenv.cfg`` (a byte-for-byte copy of this copy's own passes every file check),
#: its uv or Python version, a copied receipt, a working interpreter or successful imports -- only the record of the very
#: folder this copy made (:data:`OWNERSHIP_FILE`). The advice never makes deleting the folder the first step.
#: How a message names the base environment's folder, the way this system writes it (``env\.venv`` on Windows,
#: ``env/.venv`` on a Mac; v0.9.0 P03-C, ``.venv`` before).
VENV_SHOWN = venv_layout.shown(env_paths.BASE_ENV.replace("/", "\\"))
UNRECORDED_ENVIRONMENT_DETAIL = (
    f"The app's environment folder ({VENV_SHOWN}) is not the one this copy of the app made (its record of the "
    "environment it made does not name this folder), so it is not used, and nothing in it is changed or deleted. " + FRESH_INSTALL_ADVICE)
#: The record names another installation folder: this copy was moved, copied or renamed after its environment was made.
MOVED_INSTALLATION_DETAIL = (
    f"This copy of the app's folder was moved, copied or renamed after its environment ({VENV_SHOWN}) was made, so "
    "that environment is not used, and nothing in it is changed or deleted. " + FRESH_INSTALL_ADVICE)
#: The record itself cannot be trusted (unreadable, malformed, conflicting, reached through a link): fail closed.
OWNERSHIP_RECORD_DETAIL = venv_layout.shown(
    "The app's record of the environment it made (files\\runtime-data\\base-environment.json) cannot be read, does not "
    "make sense or is reached through a link, so the environment folder (env\\.venv) is not used, and nothing in it is "
    "changed or deleted. " + FRESH_INSTALL_ADVICE)
#: v0.9.0 P02-A: what a base repair says when ``.venv`` holds something under ``engines/`` -- where v0.7.0 to v0.8.1 kept
#: voice engines inside the app's environment. This version never uses, moves or deletes it, so the environment that
#: holds it is never replaced (a replacement would set it aside and then delete it with the old environment).
HELD_ENGINES_DETAIL = venv_layout.shown(
    "The app's environment folder (env\\.venv) holds folders in env\\.venv\\engines that an earlier version of the app "
    "put there. "
    "This version does not use them, and replacing the environment would remove them with it, so it was not replaced "
    "and nothing in it was changed or deleted. " + FRESH_INSTALL_ADVICE)
#: v0.9.0 P02-B-R2: a folder not in the record stands where a replacement would put the previous environment or what it
#: deletes. It is somebody's: nothing is moved there, and it is never deleted to make room.
OBSTRUCTED_DETAIL = (
    "A folder this copy of the app did not make ({}) stands where a repair keeps the previous environment, so the "
    "environment was not replaced and nothing was changed or deleted. Move that folder out of the app's folder if you "
    "want to keep it, then start the app again.")
#: v0.9.0 P02-B-R2: an earlier repair's recorded transaction that recovery could not settle on its own. P02-C: says
#: what to do, and never to delete either folder.
UNFINISHED_DETAIL = venv_layout.shown(
    "An earlier repair of the app's environment is not finished, so no new repair was started and nothing more was "
    "changed. Close every other program that is using files in the app's folder and start the app again, which tries to "
    "finish it. Do not delete env\\.venv or env\\.venv.replaced yourself; the reason is in the log "
    "(files\\runtime-data\\logs).")
#: v0.9.0 P02-C: the environment a repair replaced holds an earlier version's engines, so it is neither restored nor
#: deleted, and it stands where the next repair would set the environment aside. ``{}`` is its folder name.
PROTECTED_ASIDE_DETAIL = (
    "The folder {} keeps an environment that an earlier repair replaced. It holds folders under engines/ that an earlier "
    "version of the app put there, which this version never uses, moves or deletes, so the app's environment cannot be "
    "repaired while it is there. Nothing was changed. If you want repairs to work again, move that folder out of the "
    "app's folder and keep it.")
#: v0.9.0 P02-B-R2: Windows file systems whose folder ids are kept through a rename and a restart.
IDENTITY_FILESYSTEMS = env_ownership.IDENTITY_FILESYSTEMS
IDENTITY_UNAVAILABLE_DETAIL = (
    "The app's folder is on a drive whose file system ({}) cannot identify folders reliably, so the app does not build "
    "or change its environment there. Extract the app into a folder on a drive formatted NTFS (the computer's own "
    "drive is) and start it from there.")
#: v0.9.0 P03-C: the folder the base environment stands in (``env``), or a folder on the way to it, is a link.
ENVIRONMENTS_FOLDER_LINKED_DETAIL = (
    "The folder the app keeps its environment in is reached through a link ({}), so no environment was made, used or "
    "changed there and nothing was deleted. Extract this version of the app into a new, empty folder and start it from "
    "there.")


def _cfg_values(text: str) -> dict[str, list[str]]:
    """Every ``key = value`` of a ``pyvenv.cfg``, keys folded, each key's values in order (duplicates kept)."""
    values: dict[str, list[str]] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values.setdefault(key.strip().lower(), []).append(value.strip())
    return values


# ===========================================================================
#  The base environment's ownership record (v0.9.0 P02-B-R2)
#
#  Five questions, answered separately and never by one another:
#    1. ownership     -- is the folder at .venv the very folder this copy made?          ownership_problem
#    2. compatibility -- was it made with this version's pinned uv?                        compatibility_problem
#    3. interpreter   -- may its interpreter be run (links, home, the recorded file)?     interpreter_problem
#    4. health        -- does it run, with ssl, Tk and whole packages?                    assess_venv_health
#    5. recovery      -- is there a recorded, coherent transaction to finish?             recover_interrupted_replacement
#  Ownership is one small record outside .venv, in this copy's runtime data, written atomically (a temporary file beside
#  it, then one rename) and only while the setup lock and engine leases are held. It binds the folder the environment
#  stands in (``root``), the base-environment role's place (``name``, ``.venv``) and the identity of each folder this copy
#  made, and names any replacement or deletion in progress. Ownership does not depend on uv's version, survives damage to
#  pyvenv.cfg or the interpreter, and is never inferred. The threat boundary is accidental or unsafe handling of folders
#  this copy did not make, not an adversary able to rewrite the copy's own files. Nothing here runs anything.
#
#  v0.9.0 P03-C: the environment and its transaction folders stand in ``<app>/env`` (they stood in the app's folder
#  itself before), so ``root`` is ``<app>/env``. A record written before P03-C names the app's folder as ``root`` --
#  another place -- and is treated exactly like a moved copy's record (:data:`MOVED_INSTALLATION_DETAIL`): it is never
#  evidence that anything under ``env`` is this copy's, recovery never acts on what it names (the earlier ``.venv``,
#  ``.venv.replaced`` and ``.venv.discarded`` at the top of the app's folder stay exactly as they are), and it is replaced
#  only when this copy creates its own new environment. ``env`` and every folder on the way to it must not be a link
#  (:func:`environments_folder_link`); the app's folder itself may be reached through one, as everywhere.
# ===========================================================================
OWNERSHIP_FILE = common.RESOURCES_DIR / "base-environment.json"
OWNERSHIP_SCHEMA = 1
OWNERSHIP_ROLE = "base-environment"
_OPERATIONS = ("create", "replace", "discard")
_PENDING_ROLES = ("previous", "candidate", "discard")
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
#: ``files`` and ``runtime-data``: the record's folders, judged for links (``env_ownership``).
_RECORD_FOLDERS = 2


def _reserved_path(token: str) -> Path:
    """Where a new environment is reserved (exclusively, empty) before it is published at ``.venv``."""
    return common.VENV_DIR.with_name(f"{common.VENV_DIR.name}.candidate-{token}")


def _is_token(text) -> bool:
    return isinstance(text, str) and len(text) == 8 and all(c in "0123456789abcdef" for c in text)


def environments_folder_link() -> Optional[Path]:
    """The link between the installation folder and the folder the base environment and its transaction folders stand
    in (``env``), or None (v0.9.0 P03-C). Until P03-C that folder was the installation folder itself, which is trusted as
    everywhere (``venv_layout.unsafe_component``); ``env`` is not: a link there would put this copy's environment, its
    reservation, its aside and what it deletes in somebody else's folder."""
    return venv_layout.unsafe_component(common.REPO_ROOT, common.VENV_DIR.parent)


def directory_identity(path) -> Optional[list]:
    """``env_ownership.directory_identity`` of *path* (the base environment or one of its transaction folders, all in
    ``env``), on the installation folder's volume; None too when ``env`` is reached through a link
    (:func:`environments_folder_link`), so nothing there is ever recorded, run, moved or deleted."""
    if environments_folder_link() is not None:
        return None
    return env_ownership.directory_identity(path, common.REPO_ROOT)


def _file_identity(path) -> Optional[list]:
    """``[file id, size, modification time in ns]`` of a regular file that is no link, or None (Windows: the interpreter
    uv put in ``Scripts``; a different or rewritten file has a different id, size or time)."""
    try:
        info = os.lstat(path)
    except (OSError, ValueError):
        return None
    if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & _REPARSE_POINT
            or not info.st_ino):
        return None
    return [int(info.st_ino), int(info.st_size), int(info.st_mtime_ns)]


_filesystem_name = env_ownership.filesystem_name


def identity_problem() -> str:
    """Why folders in the installation folder cannot be told apart reliably -- so this copy makes and changes no
    environment there -- or ``""``. Asked before anything is made or changed, never on a launch.

    Windows: NTFS and ReFS keep a folder's id through a rename and a restart; FAT and exFAT derive it from where the
    folder's entry happens to sit, so a rename can change it and a new folder can be given an old one. macOS: APFS and
    HFS+ keep inodes; the volume type is not asked there (the native macOS checkpoint examines it), and a folder whose
    id or birth time cannot be read is refused anyway (:func:`directory_identity`)."""
    if not common.IS_WINDOWS:
        return ""
    name = _filesystem_name(common.REPO_ROOT)
    if name in IDENTITY_FILESYSTEMS:
        return ""
    return IDENTITY_UNAVAILABLE_DETAIL.format(name or "unknown")


def _ids_ok(value, length: int) -> bool:
    return (isinstance(value, list) and len(value) == length
            and all(type(part) is int and part >= 0 for part in value))


def _entry_ok(entry, *, may_reserve: bool) -> bool:
    if not isinstance(entry, dict) or set(entry) != {"id", "interpreter", "reserved"}:
        return False
    if not _ids_ok(entry["id"], 2):
        return False
    if entry["interpreter"] is not None and not _ids_ok(entry["interpreter"], 3):
        return False
    return entry["reserved"] is None or (may_reserve and _is_token(entry["reserved"]))


#: Which recorded folders each pending operation names: (previous, candidate, discard), True required, None optional.
_PENDING_SHAPES = {"create": (False, True, False), "replace": (True, None, False), "discard": (False, False, True)}


def _record_problem(data) -> str:
    """Why *data* is not a coherent ownership record, or ``""``."""
    if not isinstance(data, dict) or set(data) != {"schema", "role", "root", "name", "environment", "pending",
                                                   "written_at"}:
        return "its fields are not the record's"
    if data["schema"] != OWNERSHIP_SCHEMA or data["role"] != OWNERSHIP_ROLE:
        return "another kind of record"
    if not all(isinstance(data[key], str) and data[key] for key in ("root", "name", "written_at")):
        return "it names no installation"
    environment, pending = data["environment"], data["pending"]
    if environment is not None and not _entry_ok(environment, may_reserve=False):
        return "its environment entry is malformed"
    ids = [tuple(environment["id"])] if environment else []
    if pending is not None:
        if not isinstance(pending, dict) or set(pending) != {"operation", *_PENDING_ROLES}:
            return "its pending operation is malformed"
        if not isinstance(pending["operation"], str):
            return "its pending operation is malformed"  # never used as a key: an array or object there is malformed
        shape = _PENDING_SHAPES.get(pending["operation"])
        if shape is None:
            return "its pending operation is unknown"
        for role, required in zip(_PENDING_ROLES, shape):
            entry = pending[role]
            if (required is True and entry is None) or (required is False and entry is not None):
                return f"its pending {pending['operation']} is incoherent"
            if entry is not None:
                if not _entry_ok(entry, may_reserve=role == "candidate"):
                    return f"its pending {role} entry is malformed"
                ids.append(tuple(entry["id"]))
        if pending["operation"] != "discard" and environment is not None:
            # while an environment is being made or replaced, the record names it only as the candidate or previous
            return "its pending operation and its environment disagree"
    if len(set(ids)) != len(ids):
        return "it names one folder twice"
    return ""


def _read_record() -> tuple[Optional[dict], str]:
    """The record as written, or why it cannot be trusted; ``(None, "")`` when there is none."""
    data, problem = env_ownership.read_record(Path(OWNERSHIP_FILE), _RECORD_FOLDERS)
    if problem or data is None:
        return None, problem
    problem = _record_problem(data)
    return (None, problem) if problem else (data, "")


def ownership_record() -> tuple[Optional[dict], str]:
    """``(record, why not)`` for this installation: the record when it is coherent and names this installation folder and
    the base environment's place; ``(None, "")`` when there is none; ``(None, detail)`` when it cannot be trusted
    (:data:`OWNERSHIP_RECORD_DETAIL`) or names another folder (:data:`MOVED_INSTALLATION_DETAIL`)."""
    record, problem = _read_record()
    if problem:
        return None, OWNERSHIP_RECORD_DETAIL
    if record is None:
        return None, ""
    if record["name"] != common.VENV_DIR.name:
        return None, OWNERSHIP_RECORD_DETAIL
    if not venv_layout.same_path(record["root"], common.VENV_DIR.parent):
        return None, MOVED_INSTALLATION_DETAIL
    return record, ""


def _write_record(environment: Optional[dict], pending: Optional[dict]) -> None:
    """Replace the record atomically, never through a link (``env_ownership.write_record``), refusing an incoherent
    one. Raises ``OSError``; on any failure the previous record is still the one in place."""
    data = {"schema": OWNERSHIP_SCHEMA, "role": OWNERSHIP_ROLE, "root": str(common.VENV_DIR.parent),
            "name": common.VENV_DIR.name,
            "environment": environment, "pending": pending, "written_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    problem = _record_problem(data)
    if problem:
        raise OSError(f"refusing to write an incoherent ownership record: {problem}")
    env_ownership.write_record(Path(OWNERSHIP_FILE), data, _RECORD_FOLDERS)


def _entry(identity: list, *, interpreter: Optional[list] = None, reserved: Optional[str] = None) -> dict:
    return {"id": list(identity), "interpreter": interpreter, "reserved": reserved}


def _places(record: dict) -> dict:
    """Where each recorded folder may stand: the environment at ``.venv``; a replacement's previous environment at
    ``.venv`` (before it is set aside) or the aside; its candidate at its reservation or ``.venv``; a discard at the
    aside (before its rename) or the discard name."""
    candidate = (record["pending"] or {}).get("candidate")
    reserved = (_reserved_path(candidate["reserved"]),) if candidate and candidate["reserved"] else ()
    return {"environment": (common.VENV_DIR,), "previous": (common.VENV_DIR, _venv_aside_path()),
            "candidate": (common.VENV_DIR, *reserved), "discard": (_venv_aside_path(), _venv_discard_path())}


def _recorded(record: dict, role: str) -> Optional[dict]:
    return record["environment"] if role == "environment" else (record["pending"] or {}).get(role)


def _role_at(path, record: dict) -> Optional[str]:
    """Which recorded folder the folder at *path* is ("environment", "previous", "candidate", "discard"), by its
    identity and where that folder may stand, or None."""
    identity = directory_identity(path)
    if identity is None:
        return None
    for role, places in _places(record).items():
        entry = _recorded(record, role)
        if entry and entry["id"] == identity and any(venv_layout.same_path(path, place) for place in places):
            return role
    return None


def _find(record: dict, role: str) -> Optional[Path]:
    """Where the recorded folder of *role* stands now, or None when it is at none of its places."""
    entry = _recorded(record, role)
    if entry is None:
        return None
    for place in _places(record)[role]:
        if directory_identity(place) == entry["id"]:
            return place
    return None


def ownership_problem(venv_dir: Optional[Path] = None) -> str:
    """Why the folder at *venv_dir* (default ``.venv``) cannot be shown to be one this copy of the app made, or ``""``.

    v0.9.0 P02-B-R2: only the ownership record decides -- the folder's identity must be the one recorded for its place
    (the environment, or a recorded transaction's previous environment, candidate or discard), and the record must name
    this installation folder. ``""`` too when nothing is there. Otherwise :data:`UNRECORDED_ENVIRONMENT_DETAIL` (no
    record, or a folder it does not name: never inferred from its name, its emptiness, its ``pyvenv.cfg``, its uv or
    Python, a receipt, an interpreter or imports), :data:`MOVED_INSTALLATION_DETAIL` or :data:`OWNERSHIP_RECORD_DETAIL`.
    Ownership survives a damaged or missing ``pyvenv.cfg`` or interpreter; whether the interpreter may run is
    :func:`interpreter_problem`. Reads metadata only: nothing is run."""
    venv_dir = common.VENV_DIR if venv_dir is None else Path(venv_dir)
    if not os.path.lexists(venv_dir):
        return ""
    record, problem = ownership_record()
    if problem:
        return problem
    if record is None or _role_at(venv_dir, record) is None:
        return UNRECORDED_ENVIRONMENT_DETAIL
    return ""


def compatibility_problem() -> str:
    """Why the environment this copy made does not match this version's pinned tools, or ``""`` (``pyvenv.cfg``: exactly
    one ``uv`` line naming :data:`uv_runner.UV_VERSION`). Never ownership: an approved future change of the uv pin makes
    every environment incompatible, not foreign, and it is then rebuilt with consent through the replacement
    transaction -- never synced in place, because uv may recreate an environment, and with it delete the folder."""
    try:
        text = (common.VENV_DIR / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "it has no readable pyvenv.cfg"
    found = _cfg_values(text).get("uv", [])
    if found != [uv_runner.UV_VERSION]:
        return (f"it was made by uv {', '.join(found) or 'of no stated version'}, and this version of the app uses uv "
                f"{uv_runner.UV_VERSION}")
    return ""


def interpreter_problem() -> str:
    """Why ``.venv``'s interpreter may not be run, or ``""``. Asked only of a folder :func:`ownership_problem` found this
    copy made; reads files only. Ownership survives damage to these files; this does not:

    * ``pyvenv.cfg`` is no link and names exactly one ``home``, this copy's managed Python (uv's Windows launcher starts
      ``<home>\\python.exe``), which is a file reached from the installation folder through no link;
    * Windows: ``Scripts\\python.exe`` is reached through no link (a ``Scripts`` junction is refused) and is the very
      file this copy's uv made: the id, size and time recorded when it was made;
    * macOS: ``bin/python`` is reached through no linked folder and is the link uv makes, whose chain ends at exactly
      this copy's managed ``python3.12`` (a dangling, redirected or foreign target, or a plain file, is refused)."""
    record, problem = ownership_record()
    if problem or record is None:
        return problem or UNRECORDED_ENVIRONMENT_DETAIL
    role = _role_at(common.VENV_DIR, record)
    if role is None:
        return UNRECORDED_ENVIRONMENT_DETAIL
    cfg = common.VENV_DIR / "pyvenv.cfg"
    if venv_layout.is_link(cfg):
        return "its pyvenv.cfg is a link"
    try:
        homes = _cfg_values(cfg.read_text(encoding="utf-8", errors="replace")).get("home", [])
    except OSError:
        return "it has no readable pyvenv.cfg"
    home = uv_runner.home_problem(common.REPO_ROOT, common.VENV_DIR)
    if len(homes) != 1 or home:
        return home or "its pyvenv.cfg names more than one home"
    if (venv_layout.unsafe_component(common.APP_PYTHON_ROOT, common.APP_PYTHON) is not None
            or not common.APP_PYTHON.is_file()):
        return "this copy's own Python is missing or reached through a link"
    py = common.venv_python()
    if common.IS_WINDOWS:
        if venv_layout.unsafe_component(common.REPO_ROOT, py) is not None:
            return "its interpreter is reached through a link"
        current = _file_identity(py)
        if current is None:
            return "its interpreter is missing"
        if current != _recorded(record, role)["interpreter"]:
            return "its interpreter is not the file this copy of the app made"
        return ""
    if venv_layout.unsafe_component(common.REPO_ROOT, py.parent) is not None:
        return "its interpreter's folder is reached through a link"
    if not venv_layout.is_link(py):
        return "its interpreter is not the link uv makes to this copy's own Python"
    try:
        if not os.path.samefile(py, common.APP_PYTHON):
            return "its interpreter leads to a Python that is not this copy's own"
    except OSError:
        return "its interpreter is a broken link"
    return ""


def execution_problem() -> str:
    """Why ``.venv``'s interpreter may not be run now, or ``""``: ownership first, then the interpreter
    (:func:`interpreter_problem`). Asked immediately before every probe, proof and launch that runs it."""
    if not os.path.lexists(common.VENV_DIR):
        return "there is no environment"
    return ownership_problem() or interpreter_problem()


class InterpreterRefused(OSError):
    """``.venv``'s interpreter was about to be run although :func:`execution_problem` refuses it."""


def _refuse_unowned_interpreter(cmd) -> None:
    """Raise :class:`InterpreterRefused` when *cmd* would run ``.venv``'s interpreter and that is not allowed now. Every
    child this module runs passes here (:func:`_child_run`, :func:`_run`, :func:`launch_gui`); callers already treat a
    child that could not start as one that did not run."""
    if not cmd:
        return
    try:
        target = venv_layout.same_path(str(cmd[0]), common.venv_python())
    except (TypeError, ValueError):
        return
    if target:
        problem = execution_problem()
        if problem:
            raise InterpreterRefused(f"the app environment's interpreter was not run: {problem}")


def _obstruction_problem() -> str:
    """Why a new replacement must not begin, or ``""``: an unsettled recorded transaction, or a folder the record does
    not name at the aside or the discard name (never moved onto, never deleted to make room)."""
    record, problem = ownership_record()
    if problem:
        return problem
    pending = record["pending"] if record else None
    if pending is not None:
        for place in (_venv_aside_path(), _venv_discard_path()):
            if os.path.lexists(place) and venv_layout.holds_environments(place):
                return PROTECTED_ASIDE_DETAIL.format(place.name)
        return UNFINISHED_DETAIL
    for place in (_venv_aside_path(), _venv_discard_path()):
        if os.path.lexists(place):
            return OBSTRUCTED_DETAIL.format(place.name)
    return ""


def replacement_refusal() -> str:
    """Why ``.venv`` must not be set aside and replaced, or ``""`` (v0.9.0 P02-A, P02-B, P02-B-R2).

    * The record does not show this copy made it (:func:`ownership_problem`).
    * It holds something under ``engines/`` (``act.runtime.env.venv_layout.holds_environments``; an unreadable ``engines`` counts
      as holding something): an earlier version's voice engines, which this version never uses, moves or deletes.
    * Folders here cannot be identified reliably (:func:`identity_problem`).
    * An earlier transaction is unsettled, or something the record does not name stands at the aside or the discard
      name (:func:`_obstruction_problem`).

    Read-only; asked before anything is renamed."""
    problem = ownership_problem()
    if problem:
        return problem
    if os.path.lexists(common.VENV_DIR) and venv_layout.holds_environments(common.VENV_DIR):
        return HELD_ENGINES_DETAIL
    return identity_problem() or _obstruction_problem()


#: Where a previous environment waits while its replacement is being proved.
VENV_ASIDE_SUFFIX = ".replaced"


def _venv_aside_path() -> Path:
    return common.VENV_DIR.with_name(common.VENV_DIR.name + VENV_ASIDE_SUFFIX)


#: Where a superseded environment is deleted from. Never restored: a leftover there is only ever finished off.
VENV_DISCARD_SUFFIX = ".discarded"


def _venv_discard_path() -> Path:
    return common.VENV_DIR.with_name(common.VENV_DIR.name + VENV_DISCARD_SUFFIX)
