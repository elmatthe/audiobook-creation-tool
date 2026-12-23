"""Replacing the base environment: the recorded transaction, recovery of an interrupted one, and ``repair_venv``.

A replacement (:class:`VenvReplacement`) records each step in the ownership record before taking it, keeps the previous
environment set aside until the new one is proved, and settles or rolls back; an interrupted one is finished by
:func:`recover_interrupted_replacement` on the next start. Only folders the record names are ever moved or deleted,
under the lease every install, repair and OmniVoice user of this copy shares (:func:`_take_engine_lease`). Standard
library only.
"""

from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Callable, Optional

from act.runtime.env import venv_layout
from act.runtime.env import leases as engine_lease

from act.runtime.bootstrap import common, ownership, dialogs, base_env


#: The first words of a repair that refused to replace ``env/.venv`` for one of the reasons ``ownership`` words.
REPLACE_REFUSED = "The app's environment was not replaced."


def _take_engine_lease(log, refused_prefix: str) -> tuple[Optional[engine_lease.EnvironmentLease], Optional[str]]:
    """Before ANY change to the environment: the locks every install, repair and OmniVoice user of this copy shares.

    (lease, refusal). v0.7.0 P04C. P04B proved that a running engine does not stop its parent being renamed aside
    (Windows allows that while its programs are mapped), so the engine's own locks are the only protection. All of
    ``act.runtime.env.leases`` is taken now -- before recovery, the aside, the rebuild, commit or rollback -- and the
    caller holds it until the transaction is over. It never waits: busy, denied or uncheckable is an immediate refusal
    with nothing changed.

    The lease is taken even when nothing is held in ``.venv`` yet: an install takes ``setup.lock`` before it creates
    anything, so taking ``setup.lock`` first is what stops a repair setting the parent aside under an install that has
    just begun -- and stops an install starting under a repair.

    The lease is ``engine_lease.EnvironmentLease``: the ``setup.lock`` every install takes first, then OmniVoice's own
    ``inference.lock`` and ``engine.lock``. A running OmniVoice conversion or worker therefore refuses a repair.
    (Until v0.9.0 P01-C the Qwen3 engine's own two locks were taken too; that engine is gone. Since v0.9.0 P02-A an
    environment that holds anything under ``engines/`` is never replaced at all: :func:`replacement_refusal`.)
    """
    lease = engine_lease.EnvironmentLease(common.REPO_ROOT)
    try:
        lease.take()
    except engine_lease.Refused as refused:
        if refused.lock == engine_lease.SETUP_LOCK:  # held by every optional install, whichever voices it is for
            who = "Voices of this copy are being installed or repaired"
        elif refused.engine == engine_lease.OMNIVOICE:
            who = "The OmniVoice voice engine of this copy is in use"
        else:
            who = "The install locks every voice of this copy shares could not be checked"
        log.line(f"  [!!] {who}, so the environment was not touched: {refused}")
        return None, f"{refused_prefix} {refused}"
    except OSError as exc:
        # A lock folder that cannot even be made is not permission to go on: nothing can vouch that the engines are
        # idle, so the environment is left exactly as it is (v0.8.0: there are two such folders now).
        lease.release()
        detail = exc.strerror or str(exc)
        log.line(f"  [!!] The voice engines' locks could not be checked ({detail}), so the environment was not "
                 "touched.")
        return None, (f"{refused_prefix} The app could not check whether the OmniVoice voices are in use "
                      f"({detail}), so the environment was left exactly as it was. Nothing was changed.")
    log.line("  The OmniVoice voice engine is not in use or being installed; it is held still until this is "
             "finished.")
    return lease, None


#: Windows refusals worth one more try: ERROR_ACCESS_DENIED and
#: ERROR_SHARING_VIOLATION, which is what a rename gets while another process
#: (an indexer, a scanner, a file watcher) briefly has the directory open.
#: Measured on HOME-PC, every such refusal had cleared within 2 ms.
_ASIDE_TRANSIENT_WINERRORS = (5, 32)
#: The whole retry window, in seconds. Anything still held after this is not
#: transient, and the repair fails honestly rather than waiting on it.
_ASIDE_RETRY_BUDGET_S = 0.25
_ASIDE_RETRY_DELAYS_S = (0.005, 0.01, 0.02, 0.04, 0.08)
# Seams so the tests can drive the retry with a controlled clock.
_aside_monotonic = time.monotonic
_aside_sleep = time.sleep


def _replace_retrying(source: Path, destination: Path, *,
                      appeared: Callable[[], bool]) -> tuple[int, Optional[OSError]]:
    """``os.replace`` with the bounded Windows retry. Returns (attempts, the last error or None).

    Retries only on Windows, only for :data:`_ASIDE_TRANSIENT_WINERRORS`, inside
    :data:`_ASIDE_RETRY_BUDGET_S`, and stops as soon as ``appeared()`` says the
    destination now exists. Shared by setting a venv aside and by moving a
    superseded one to its discard name, which meet the same brief refusals.
    """
    deadline = _aside_monotonic() + _ASIDE_RETRY_BUDGET_S
    delays = iter(_ASIDE_RETRY_DELAYS_S)
    attempts = 0
    while True:
        attempts += 1
        try:
            os.replace(source, destination)
            return attempts, None
        except OSError as exc:
            error = exc
        delay = next(delays, None)
        if (not common.IS_WINDOWS
                or getattr(error, "winerror", None) not in _ASIDE_TRANSIENT_WINERRORS
                or delay is None
                or _aside_monotonic() + delay > deadline):
            break
        _aside_sleep(delay)
        if _aside_monotonic() > deadline or appeared():
            break
    return attempts, error


class _NoLog:
    def line(self, text: str) -> None:
        pass


# (v0.9.0 P02-A retired ``_carry_held_environments``, which moved voice engines an earlier version kept under
# ``.venv/engines`` from a replaced environment into its replacement. This version never moves, uses or deletes them:
# an environment that holds anything there is never replaced (:func:`replacement_refusal`), and neither of the two
# environments of a replacement is ever deleted while it holds something there.)


def _delete_environment(path: Path) -> None:
    """Delete an environment folder of this app's, its ``pyvenv.cfg`` last (v0.9.0 P02-B).

    Only ever called through :func:`_delete_identified`, which first checks the folder is the very one the ownership
    record names (v0.9.0 P02-B-R2): a deletion cut short -- a program still has one of its DLLs mapped, the process ends
    -- leaves that folder, with its identity, for recovery to finish later; its name or contents are never the reason.
    Links inside are removed, never followed. Errors are left for the caller to see in what remains. *path* itself
    being a link deletes nothing (v0.9.0 P02-B-R1): listing it would list, and delete, what it leads to."""
    if venv_layout.is_link(path):
        return
    try:
        with os.scandir(path) as entries:
            children = [Path(entry.path) for entry in entries if entry.name != "pyvenv.cfg"]
    except OSError:
        return
    for child in children:
        try:
            if child.is_dir() and not venv_layout.is_link(child):
                shutil.rmtree(child, ignore_errors=True)
            else:
                os.unlink(child)  # a file, or a link (a junction too) removed as a link, never followed
        except OSError:
            pass
    try:
        with os.scandir(path) as entries:
            if any(entry.name != "pyvenv.cfg" for entry in entries):
                return
    except OSError:
        return
    shutil.rmtree(path, ignore_errors=True)  # only pyvenv.cfg is left: it goes last, with its folder


def _delete_identified(path: Path, identity: list, log, what: str) -> tuple[bool, bool]:
    """Delete the folder at *path* only while it is still the recorded folder *identity* (v0.9.0 P02-B-R2): never one
    put in its place, never one holding anything under ``engines/``, never through a link. ``(gone, touched)``:
    *touched* once deletion began, so a later message never claims that nothing changed after a deletion cut short."""
    if ownership.directory_identity(path) != identity:
        log.line(f"  [!!] {path.name} is not the {what} this app recorded (another folder is there now), so it was "
                 "neither deleted nor used.")
        return False, False
    if venv_layout.holds_environments(path):
        log.line(f"  [!!] Kept {path.name}: it holds folders under engines/ that an earlier version of the app put "
                 "there, so it was not deleted.")
        return False, False
    _delete_environment(path)
    if os.path.lexists(path):
        log.line(f"  [!!] Part of {path.name} could not be deleted (a program probably still has files in it open). It "
                 "is never used, and deleting it is tried again the next time the environment is repaired.")
        return False, True
    return True, True


def _move_identified(source: Path, destination: Path, identity: list, log, what: str) -> bool:
    """Rename the recorded folder *identity* from *source* to the vacant *destination* (v0.9.0 P02-B-R2): never a folder
    put in its place, never one holding anything under ``engines/`` (the protected content is never moved), never onto
    something already there. Checked again where it landed."""
    if ownership.directory_identity(source) != identity:
        log.line(f"  [!!] {source.name} is not the {what} this app recorded, so it was not moved.")
        return False
    if os.path.lexists(destination):
        log.line(f"  [!!] {destination.name} is in the way, so {source.name} was not moved there and nothing was "
                 "deleted.")
        return False
    if venv_layout.holds_environments(source):
        log.line(f"  [!!] {source.name} holds folders under engines/ that an earlier version of the app put there, so it "
                 "was not moved.")
        return False
    attempts, error = _replace_retrying(source, destination, appeared=lambda: os.path.lexists(destination))
    if error is not None:
        log.line(f"  [!!] Could not move {source.name} to {destination.name} (attempts: {attempts}): {error}")
        return False
    if ownership.directory_identity(destination) != identity:
        log.line(f"  [!!] {destination.name} is not the folder that was moved there; nothing more was changed.")
        return False
    return True


def _save_record(log, environment: Optional[dict], pending: Optional[dict]) -> bool:
    try:
        ownership._write_record(environment, pending)
        return True
    except OSError as exc:
        log.line(f"  [!!] The app's record of its environment could not be written ({exc}); nothing more was changed.")
        return False


def _discard_recorded(record: dict, log) -> tuple[bool, bool]:
    """Finish the recorded discard of a superseded environment: rename it to :func:`_venv_discard_path` (a name recovery
    never restores), delete it, then clear the record. ``(gone, touched)``. A folder not recorded is never deleted; when
    the recorded one is at neither place, it is gone, and only the record is cleared."""
    entry, environment = record["pending"]["discard"], record["environment"]
    aside, doomed = ownership._venv_aside_path(), ownership._venv_discard_path()
    at = ownership._find(record, "discard")
    if at is None:
        for place in (aside, doomed):
            if os.path.lexists(place):
                log.line(f"  [!!] {place.name} is not the folder an earlier repair was deleting, so it was kept.")
        _save_record(log, environment, None)
        return False, False
    if venv_layout.same_path(at, aside) and not _move_identified(aside, doomed, entry["id"], log,
                                                                 "previous environment"):
        return False, False
    gone, touched = _delete_identified(doomed, entry["id"], log, "previous environment")
    if gone:
        _save_record(log, environment, None)
    return gone, touched


class VenvReplacement:
    """One replacement -- or first creation -- of the base environment, recorded before anything changes.

    Replacing an environment is a transaction, and the thing that makes it one is that the old environment stays
    recoverable until the new one has passed **every** check needed to take over -- packages installed, every file
    against its RECORD, real imports and the health check -- not merely an interpreter that runs (v0.9.0 P02-B-R2: first
    run too). So the caller driving the whole repair or setup owns :meth:`commit` and :meth:`rollback`; the
    create-and-validate step only reports what it did.

    v0.9.0 P02-B-R2: the ownership record names the previous environment and the candidate by their identity before
    each step (``files/runtime-data/base-environment.json``). A new environment is reserved empty and exclusively under a
    name of its own, recorded, then published at ``.venv`` and populated by uv in place (the pinned uv keeps the folder:
    measured). Every rename, deletion and execution first checks the actual folder against the recorded identity, so a
    folder put in place of one this transaction made is never run, moved or deleted on the strength of the earlier one.
    With nothing to replace, the new environment is recorded as the environment as soon as uv has made it: there is
    nothing to protect, and setup carries on from it next time, as it always has.
    """

    __slots__ = ("aside", "previous", "candidate", "committed", "retained")

    def __init__(self, aside: Optional[Path] = None) -> None:
        #: Where the previous environment waits (:func:`_venv_aside_path`), once :meth:`set_aside` moved it there.
        self.aside = aside
        #: The recorded entries of the previous environment and of the one this transaction made.
        self.previous: Optional[dict] = None
        self.candidate: Optional[dict] = None
        self.committed = False
        #: The previous environment, when commit had to keep it (it holds something under ``engines/``, or a program
        #: still had a file in it open).
        self.retained: Optional[Path] = None

    @property
    def has_previous(self) -> bool:
        return self.previous is not None and self.aside is not None and os.path.lexists(self.aside)

    def set_aside(self, log) -> bool:
        """Record the replacement, then rename the environment this copy made to the aside -- on the same volume, so
        atomic and cheap; the old environment is never destroyed before its replacement is proved. Windows retries a
        brief refusal (:func:`_replace_retrying`). False with nothing moved when it cannot."""
        record, problem = ownership.ownership_record()
        if (problem or record is None or record["pending"] is not None
                or ownership._role_at(common.VENV_DIR, record) != "environment"):
            unfinished = record is not None and record["pending"] is not None
            refused = problem or (ownership.UNFINISHED_DETAIL if unfinished else ownership.UNRECORDED_ENVIRONMENT_DETAIL)
            log.line(f"  [!!] {refused}")
            return False
        aside = ownership._venv_aside_path()
        if os.path.lexists(aside):
            log.line(f"  [!!] {ownership.OBSTRUCTED_DETAIL.format(aside.name)}")
            return False
        if venv_layout.holds_environments(common.VENV_DIR):
            log.line(f"  [!!] {ownership.HELD_ENGINES_DETAIL}")
            return False
        previous = dict(record["environment"])
        if not _save_record(log, None, {"operation": "replace", "previous": previous, "candidate": None,
                                        "discard": None}):
            return False
        attempts, error = _replace_retrying(common.VENV_DIR, aside, appeared=lambda: os.path.lexists(aside))
        if error is not None:
            # Typically the running interpreter is inside it (Windows locks it). Nothing moved: it is still the
            # environment.
            log.line(f"  Could not set the existing environment aside (attempts: {attempts}): {error}")
            _save_record(log, previous, None)
            return False
        if attempts > 1:
            log.line(f"  Set the existing environment aside on attempt {attempts}.")
        self.aside, self.previous = aside, previous
        if ownership.directory_identity(aside) != previous["id"]:
            log.line(f"  [!!] {aside.name} is not the folder that was set aside; nothing more was changed.")
            return False
        return True

    def create(self, py_argv: list[str], log) -> bool:
        """Reserve a new, empty folder exclusively, record it, publish it at ``.venv`` and let the pinned uv make the
        environment in it; then check that uv kept that very folder and record its interpreter (Windows)."""
        problem = ownership.identity_problem()
        if problem:
            log.line(f"  [!!] {problem}")
            return False
        record, problem = ownership.ownership_record()
        if problem and problem != ownership.MOVED_INSTALLATION_DETAIL:  # a moved copy's record names nothing here: replaced
            log.line(f"  [!!] {problem}")
            return False
        pending = record["pending"] if record else None
        if self.previous is None and pending is not None:
            log.line(f"  [!!] {ownership.UNFINISHED_DETAIL}")
            return False
        if os.path.lexists(common.VENV_DIR):
            log.line(f"  [!!] Something is at {ownership.VENV_SHOWN} already, so no new environment was made there.")
            return False
        linked = ownership.environments_folder_link()
        if linked is not None:  # v0.9.0 P03-C: never reserve, publish or build an environment through a link
            log.line(f"  [!!] {ownership.ENVIRONMENTS_FOLDER_LINKED_DETAIL.format(linked)}")
            return False
        token = os.urandom(4).hex()
        reserved = ownership._reserved_path(token)
        try:
            os.mkdir(reserved)
        except OSError as exc:
            log.line(f"  ERROR creating venv: its folder could not be reserved ({exc}).")
            return False
        identity = ownership.directory_identity(reserved)
        if identity is None:
            log.line(f"  ERROR creating venv: the new folder {reserved.name} cannot be identified, so it is not used.")
            return False
        candidate = ownership._entry(identity, reserved=token)
        if not _save_record(log, None, {"operation": "replace" if self.previous else "create",
                                        "previous": self.previous, "candidate": candidate, "discard": None}):
            return False  # the empty reservation is unrecorded, so it is never deleted on a guess
        self.candidate = candidate
        if not _move_identified(reserved, common.VENV_DIR, identity, log, "new environment"):
            return False
        if not base_env.create_venv(py_argv, log):
            return False
        if ownership.directory_identity(common.VENV_DIR) != identity:
            log.line("  [!!] uv did not keep the folder it was given for the environment, so it is not used.")
            return False
        self.candidate = ownership._entry(
            identity, interpreter=ownership._file_identity(common.venv_python()) if common.IS_WINDOWS else None)
        if self.previous is None:
            return _save_record(log, self.candidate, None)
        return _save_record(log, None, {"operation": "replace", "previous": self.previous, "candidate": self.candidate,
                                        "discard": None})

    def recreate(self, py_argv: list[str], log) -> bool:
        """Delete the new environment this transaction made -- only that very folder (P02-B-R2 finding E: the capability
        retry used to ``rmtree`` whatever stood at ``.venv``) -- and make it once more."""
        if self.candidate is None:
            return False
        gone, _touched = _delete_identified(common.VENV_DIR, self.candidate["id"], log, "new environment")
        if not gone:
            return False
        if self.previous is None and not _save_record(log, None, None):
            return False
        self.candidate = None
        return self.create(py_argv, log)

    def commit(self, log=None) -> bool:
        """Accept the new environment -- only after it passed every proof -- and discard the one it replaced.

        The new environment must still be the very folder this transaction made. A previous environment that holds
        anything under ``engines/`` (only an earlier version put anything there), or that a program still has a file
        open in, is kept (``retained``) rather than deleted, and False is returned; the replacement stands either way."""
        log = log or _NoLog()
        if self.previous is None:
            self.committed = True
            return True
        if self.candidate is None or ownership.directory_identity(common.VENV_DIR) != self.candidate["id"]:
            log.line("  [!!] The new environment is not the folder this repair made, so it was not accepted and the "
                     "previous environment was kept.")
            self.retained = self.aside
            return False
        if not _save_record(log, dict(self.candidate, reserved=None),
                            {"operation": "discard", "previous": None, "candidate": None,
                             "discard": ownership._entry(self.previous["id"])}):
            self.retained = self.aside
            return False
        self.committed = True
        record, _problem = ownership.ownership_record()
        gone = bool(record and record["pending"]) and _discard_recorded(record, log)[0]
        if not gone:
            self.retained = (ownership._find(record, "discard") if record and record["pending"] else None) or self.aside
        self.aside = None
        return gone

    def rollback(self, log: common.SetupLog) -> bool:
        """Put the previous environment back. True only when it is in place again.

        The new environment is deleted to make room only while it is exactly the folder this transaction made and holds
        nothing under ``engines/``; anything else at ``.venv`` -- a folder put there, a link -- is kept, and so is the
        previous environment, for recovery or the person to settle. The previous environment itself is moved only when
        it is the recorded folder and holds nothing under ``engines/`` either. The new environment's import proof is
        removed first, so a rollback that is itself interrupted is never mistaken for a finished repair.
        """
        if self.previous is None or self.aside is None or not os.path.lexists(self.aside):
            return False
        # Everything is checked before anything is destroyed: the previous environment must be the recorded folder and
        # movable (finding D: nothing under engines/), or the new one is not deleted to make room for it.
        if ownership.directory_identity(self.aside) != self.previous["id"] or venv_layout.holds_environments(self.aside):
            log.line(f"  [!!] {self.aside.name} is not the recorded previous environment, or holds folders under "
                     "engines/ that an earlier version of the app put there, so nothing was moved or deleted to put it "
                     "back; both were kept.")
            return False
        if os.path.lexists(common.VENV_DIR):
            if self.candidate is None or ownership.directory_identity(common.VENV_DIR) != self.candidate["id"]:
                log.line(f"  [!!] What is at {ownership.VENV_SHOWN} now is not the environment this repair made, so it was not "
                         f"deleted to put the previous environment ({self.aside.name}) back; both were kept.")
                return False
            if venv_layout.holds_environments(common.VENV_DIR):
                log.line(f"  [!!] Kept {ownership.VENV_SHOWN}: it holds folders under engines/ that an earlier version of the app "
                         "put there, so it was not deleted to put the previous environment back; both were kept.")
                return False
            try:
                base_env.import_proof_path().unlink(missing_ok=True)
            except OSError:
                pass
            gone, _touched = _delete_identified(common.VENV_DIR, self.candidate["id"], log, "new environment")
            if not gone:
                return False
        reserved = self.candidate["reserved"] if self.candidate else None
        if reserved and os.path.lexists(ownership._reserved_path(reserved)):
            gone, _touched = _delete_identified(ownership._reserved_path(reserved), self.candidate["id"], log,
                                                "new environment")
            if not gone:
                return False
        if not _move_identified(self.aside, common.VENV_DIR, self.previous["id"], log, "previous environment"):
            return False
        _save_record(log, self.previous, None)
        log.line("  Restored the previous environment; nothing was lost.")
        self.aside = None
        return True


def unfinished_replacement() -> bool:
    """A recorded replacement or creation that an earlier run never finished and that a repair -- on a base interpreter,
    never this environment's own -- can settle now (:func:`recover_interrupted_replacement`).

    A candidate interrupted after its interpreter was built but before its packages were proved can already run, so the
    health check alone called it healthy, and the launch path then ran and reconciled packages into it while the
    environment it replaced stayed set aside (found on HOME-PC 2026-10-30 by a real interrupted repair). The launch paths
    hand over instead.

    v0.9.0 P02-B-R2 (finding J): only the record decides, never a folder's presence -- an unrelated ``.venv.replaced``
    beside a healthy environment is no reason to repair. Not reported, so none can become a repair on every launch: a
    recorded deletion still to finish (the environment is already the new one; the next repair finishes it), and a
    transaction recovery cannot settle by itself (a folder it did not make at ``.venv``, the previous environment missing
    or holding something under ``engines/``)."""
    record, problem = ownership.ownership_record()
    if problem or record is None or record["pending"] is None:
        return False
    operation = record["pending"]["operation"]
    if operation == "discard":
        return False
    candidate_at = ownership._find(record, "candidate")
    if operation == "create":
        return candidate_at is not None
    previous_at = ownership._find(record, "previous")
    if previous_at is None:
        return candidate_at is not None and venv_layout.same_path(candidate_at, common.VENV_DIR)
    if venv_layout.same_path(previous_at, common.VENV_DIR):
        return True
    if os.path.lexists(common.VENV_DIR) and not (candidate_at is not None
                                                and venv_layout.same_path(candidate_at, common.VENV_DIR)):
        return False
    return not (venv_layout.holds_environments(previous_at)
                or (candidate_at is not None and venv_layout.holds_environments(candidate_at)))


def recover_interrupted_replacement(log: common.SetupLog, *,
                                    require_tk: bool = True) -> str:
    """Settle a recorded transaction that a previous run never finished (v0.9.0 P02-B-R2: only a recorded, coherent one).

    A repair can be interrupted at any point -- the process killed, the machine restarted -- on either side of every
    rename and deletion. The record (:data:`OWNERSHIP_FILE`) names, by identity, the previous environment, the candidate
    and anything being deleted, and recovery acts only on those folders, found by identity where each may stand:

    * **the previous environment never left** ``.venv`` -- the transaction stopped before it set it aside: a reserved
      candidate is removed, and it is the environment again;
    * **the previous environment waits at the aside and nothing is at .venv** -- it goes back. Without this the next
      launch would see no environment at all and fall into a full first-run install;
    * **the candidate is at .venv** -- it may only supersede the previous environment if recovery can establish the
      *same* facts the transaction itself requires before committing: a current, interpreter-matching real-import proof
      and the actual candidate passing ``assess_venv_health`` (the same ``can_launch`` meaning ``repair_venv`` uses).
      Otherwise the candidate -- only that very folder -- is deleted and the previous environment goes back;
    * **a deletion was cut short** -- only the recorded folder is finished off, never restored;
    * **a creation was cut short** (first-run setup) -- the recorded, unfinished folder is removed, even before uv wrote
      any ``pyvenv.cfg`` or interpreter into it.

    Never acted on: a folder the record does not name (an unknown ``.venv.replaced``, ``.venv.discarded``, a reservation
    or timestamped leftover, a folder put at ``.venv`` in place of the candidate), anything that holds something under
    ``engines/`` (checked on both sides of every move and deletion), and a record that cannot be trusted. Both folders
    are then kept exactly as they are and the record is kept until the filesystem confirms an outcome.

    ``require_tk`` carries the caller's context, because an interrupted headless repair must not be judged against a
    GUI standard it never claimed to meet. Callers hold ``_take_engine_lease`` around this (v0.7.0 P04C): it renames
    environments. Returns what it completed of an earlier repair, in words (``""`` when nothing) -- including a deletion
    that began and could not finish -- so a repair that then asks to download can say truthfully what a No leaves changed.
    """
    done: list[str] = []
    record, problem = ownership.ownership_record()
    if problem:
        log.line(f"  [!!] {problem}")
        return ""
    pending = record["pending"] if record else None
    if pending is None:
        for place in (ownership._venv_aside_path(), ownership._venv_discard_path()):
            if os.path.lexists(place):
                log.line(f"  [!!] {place.name} is not a folder this copy of the app recorded, so it was neither restored "
                         "nor deleted. Move it out of the app's folder if you want to keep it.")
        return ""
    if pending["operation"] == "discard":
        gone, touched = _discard_recorded(record, log)
        if gone:
            done.append("removed what an earlier repair had left to delete")
        elif touched:
            done.append("deleted part of what an earlier repair had left to delete (the rest is still in use)")
        return "; ".join(done)
    if pending["operation"] == "create":
        at = ownership._find(record, "candidate")
        if at is None:
            _save_record(log, None, None)  # nothing of it is where it was recorded: only the record is cleared
            return ""
        log.line("An earlier setup stopped while it was making the app's environment -- removing what it had begun.")
        gone, touched = _delete_identified(at, pending["candidate"]["id"], log, "unfinished environment")
        if gone and _save_record(log, None, None):
            done.append("removed an environment an earlier setup had only begun to make")
        elif touched:
            done.append("deleted part of an environment an earlier setup had only begun to make")
        return "; ".join(done)
    return _recover_replacement(record, log, require_tk, done)


def _recover_replacement(record: dict, log: common.SetupLog, require_tk: bool, done: list) -> str:
    """:func:`recover_interrupted_replacement` for a recorded replacement."""
    pending = record["pending"]
    previous, candidate = pending["previous"], pending["candidate"]
    aside = ownership._venv_aside_path()
    previous_at, candidate_at = ownership._find(record, "previous"), ownership._find(record, "candidate")
    candidate_in_venv = candidate_at is not None and venv_layout.same_path(candidate_at, common.VENV_DIR)
    if previous_at is not None and venv_layout.same_path(previous_at, common.VENV_DIR):
        log.line("An earlier environment repair stopped before it set the environment aside; nothing needs putting back.")
        if candidate_at is not None:  # only its empty reservation can be anywhere else
            gone, touched = _delete_identified(candidate_at, candidate["id"], log, "unfinished environment")
            if not gone:
                if touched:
                    done.append("deleted part of a folder an earlier repair had reserved")
                return "; ".join(done)
            done.append("removed a folder an earlier repair had reserved")
        _save_record(log, previous, None)
        return "; ".join(done)
    if previous_at is None:
        if candidate_in_venv and not os.path.lexists(aside):
            log.line("  [!!] The environment an earlier repair had set aside is gone; the new one it made is kept as the "
                     "environment and checked like any other.")
            _save_record(log, dict(candidate, reserved=None), None)
        else:
            log.line("  [!!] The environment an earlier repair had set aside is not where it was recorded, so nothing "
                     "was restored or deleted and the record was kept.")
        return "; ".join(done)
    # The previous environment waits at the aside. v0.9.0 P02-A, P02-B-R2 (finding D): what holds anything under
    # engines/ -- on either side, with or without a candidate -- is never judged, moved or deleted.
    if venv_layout.holds_environments(previous_at) or (candidate_in_venv
                                                       and venv_layout.holds_environments(common.VENV_DIR)):
        log.line("A previous environment repair could not be finished, and " + (
            "one of the two environments" if candidate_in_venv else f"the environment it set aside ({aside.name})")
            + " holds folders under engines/ that an earlier version of the app put there. This version never moves "
            "or deletes those, so " + ("both were left exactly as they are." if candidate_in_venv else
                                       "it was left exactly as it is."))
        return "; ".join(done)
    if os.path.lexists(common.VENV_DIR) and not candidate_in_venv:
        log.line(f"  [!!] An earlier repair set the environment aside ({aside.name}), and a folder it did not make is now "
                 f"at {ownership.VENV_SHOWN}. Both were kept exactly as they are. Move that {ownership.VENV_SHOWN} folder out of the app's "
                 "folder if you "
                 "want to keep it; the app then puts its environment back.")
        return "; ".join(done)
    if candidate_in_venv:
        health = None
        if base_env.import_proof_is_current():
            health = base_env.assess_venv_health(require_tk=require_tk, compatible_base_available=False)
            if health.can_launch:
                log.line("A previous environment repair had reached its commit condition -- discarding the environment "
                         "it replaced.")
                if not _save_record(log, dict(candidate, reserved=None),
                                    {"operation": "discard", "previous": None, "candidate": None,
                                     "discard": ownership._entry(previous["id"])}):
                    return "; ".join(done)
                committed, _problem = ownership.ownership_record()
                gone, touched = _discard_recorded(committed, log) if committed else (False, False)
                if gone:
                    done.append("removed the environment it had replaced")
                elif touched:
                    done.append("deleted part of the environment it had replaced (the rest is still in use)")
                return "; ".join(done)
        log.line("A previous environment repair " + (
            f"proved its packages but left an environment that cannot run ({health.detail})" if health is not None else
            "was interrupted before it finished") + " -- restoring the environment it had set aside.")
        try:
            base_env.import_proof_path().unlink(missing_ok=True)
        except OSError:
            pass
        gone, touched = _delete_identified(common.VENV_DIR, candidate["id"], log, "unfinished environment")
        if not gone:
            if touched:
                done.append("deleted part of the unfinished environment an earlier repair had made")
            return "; ".join(done)
        done.append("removed the unfinished environment an earlier repair had made")
    else:
        log.line("A previous environment repair was interrupted -- restoring the environment it had set aside.")
        if candidate_at is not None:  # still at its reservation
            gone, touched = _delete_identified(candidate_at, candidate["id"], log, "unfinished environment")
            if not gone:
                if touched:
                    done.append("deleted part of a folder an earlier repair had reserved")
                return "; ".join(done)
    if _move_identified(aside, common.VENV_DIR, previous["id"], log, "previous environment"):
        _save_record(log, previous, None)
        log.line("  Restored the previous environment; nothing was lost.")
        done.append("put back the environment it had set aside")
    return "; ".join(done)


def _create_validated_venv(py_argv: list[str], log: common.SetupLog, headless: bool,
                           txn: Optional[VenvReplacement] = None) -> bool:
    """Create the venv and confirm it is actually usable.

    Returns False only if a working venv (ssl at minimum) cannot be produced.

    **Whether to replace is one question, asked of one authority.** It used to be
    decided here by ``_is_kokoro_compatible``, whose floor is Kokoro's 3.10 and
    not the project's 3.11 — so a 3.10 environment that the health model had
    already called incompatible could arrive here and be kept, and the repair
    would report success having changed nothing. It now asks
    :func:`assess_venv_health` with the base interpreter's own compatibility, so
    the replace decision and the health verdict cannot disagree. A *degraded*
    environment — one nothing better can replace — is deliberately left alone.

    **Nothing destroys an environment this function did not create.** The Tk
    recreate step only ever discards the candidate this transaction made moments
    earlier -- v0.9.0 P02-B-R2: that very folder, by its recorded identity
    (:meth:`VenvReplacement.recreate`), never whatever stands at ``.venv``.

    **It never commits.** The full proof a replacement must pass -- packages installed, every file against its
    RECORD, real imports, the health check -- happens *after* this returns, so the caller owns commit and rollback
    (v0.9.0 P02-B-R2: first-run setup too; it used to discard the previous environment as soon as the new interpreter
    imported ssl). Without a ``txn`` a failure is rolled back here and a success leaves the replacement recorded and
    unfinished, which recovery settles by the same proof and health meaning (:func:`recover_interrupted_replacement`).
    """
    own_txn = txn is None
    if txn is None:
        txn = VenvReplacement()

    if os.path.lexists(common.VENV_DIR):
        base_ver = base_env._interp_version_argv(py_argv)
        health = base_env.assess_venv_health(
            require_tk=not headless,
            compatible_base_available=common.is_full_feature_python(base_ver))
        if health.state in (base_env.VENV_REPAIRABLE, base_env.VENV_ABSENT):
            # ABSENT *with the folder present* means it holds no interpreter (its python.exe was deleted or
            # quarantined, or an earlier creation was cut short): nothing in it can run, so it is replaced exactly
            # like a repairable one -- set aside, never deleted until its replacement is proved. v0.9.0 P02-A/P02-B-R2:
            # a folder the record does not name, or one holding anything under engines/, is never set aside at all.
            refusal = ownership.replacement_refusal()
            if refusal:
                log.line(f"  [!!] {REPLACE_REFUSED} {refusal}")
                return False
            detail = health.detail if health.state == base_env.VENV_REPAIRABLE else \
                "the environment folder is there but it has no Python interpreter."
            log.line(f"  Replacing the existing environment: {detail}")
            if not txn.set_aside(log):
                # The environment that must be replaced is still in the way. Carrying on would keep it, install
                # packages into it and then report a rebuild that never happened, so stop here with it exactly as it
                # was.
                log.line("  [!!] The existing environment could not be set aside, "
                         "so it was left unchanged and nothing was rebuilt.")
                return False
        else:
            log.line(f"  Keeping the existing environment ({health.state}).")

    created = False
    if not os.path.lexists(common.VENV_DIR):
        if not txn.create(py_argv, log):
            if own_txn:
                txn.rollback(log)
            return False
        created = True

    caps = base_env.probe_capabilities(common.venv_python())
    needs_recreate = (not caps["ssl"]) or (not headless and not caps["tcl_tk_functional"])
    if needs_recreate and created:
        # Only ever the candidate built moments ago: anything worth keeping is
        # already aside, and anything not worth replacing was left alone above.
        reason = "cannot import ssl" if not caps["ssl"] else "cannot initialize Tcl/Tk"
        log.line(f"  [!!] New venv {reason} — recreating once from scratch.")
        if not txn.recreate(py_argv, log):
            if own_txn:
                txn.rollback(log)
            return False
        caps = base_env.probe_capabilities(common.venv_python())

    if not caps["ssl"]:
        log.line("  ERROR: the virtual environment still cannot import ssl after a "
                 "recreate. pip and Edge TTS will not work.")
        # A replacement that cannot import ssl is worse than what was there
        # before, so the previous environment is handed back rather than kept.
        if own_txn:
            txn.rollback(log)
        return False
    if not headless and not caps["tcl_tk_functional"]:
        # ssl works (so setup can proceed), but the GUI base lost Tk. Don't abort —
        # finish installing so the CLI works, and warn clearly.
        log.line("  [!!] The virtual environment cannot initialize Tcl/Tk, so the "
                 "app window may not open. Setup will finish; " + (
                     "run Setup_and_Run-audiobook-creation-tool.command again: it replaces the app's own Python if "
                     "it cannot start Tk." if common.IS_MAC else
                     "install Tk support (macOS: brew install python-tk@3.12) and re-run to enable the GUI."))
    log.line(f"  venv ready (ssl={caps['ssl']}, tkinter={caps['tcl_tk_functional']}).")
    return True


#: v0.9.0 P02-B: why a repair asks before it changes anything, and what it says when that was not allowed. The question
#: comes before any package is touched and before anything is set aside, so a No really changes nothing.
REPAIR_DOWNLOAD_WHY = ("Repairing the app's Python environment needs the internet for any package files not already kept "
                       "on this computer.")
DOWNLOAD_DECLINED = ("The app's environment was not repaired: repairing it may need to download package files, and "
                     "that was not allowed. Nothing was changed.")
#: v0.9.0 P02-B-R1: a No after recovery completed part of an earlier repair (one already agreed to, and asked about
#: then) must not claim that nothing changed. ``{}`` is what recovery did, in words -- v0.9.0 P02-B-R2: including a
#: deletion it began and could not finish (finding F).
DOWNLOAD_DECLINED_AFTER_RECOVERY = (
    "The app's environment was not repaired: repairing it may need to download package files, and that was not "
    "allowed. Nothing was downloaded. Before asking, the app continued an earlier repair that had stopped part-way: {}.")


def download_was_declined(message: str) -> bool:
    """Whether a repair's message is one of the two answers to a No (v0.9.0 P02-B-R1)."""
    return message == DOWNLOAD_DECLINED or message.startswith(DOWNLOAD_DECLINED_AFTER_RECOVERY.split("{}")[0])


def _repair_damaged_packages_in_place(log: common.SetupLog, headless: bool, *,
                                      allowed: Callable[[], bool] = lambda: True) -> Optional[str]:
    """The targeted repair :func:`repair_venv` tries first (v0.8.2 Phase 4). Only for an environment whose one problem
    is damaged packages and that uv may sync where it stands (:func:`in_place_sync_problem`); returns the success
    message when the environment is whole and launchable afterwards, :data:`DOWNLOAD_DECLINED` when *allowed* (the
    download question, asked once it applies) says no, else None (the caller rebuilds it)."""
    health = base_env.assess_venv_health(require_tk=not headless, compatible_base_available=False)
    if health.reason != "damaged-packages" or base_env.in_place_sync_problem():
        return None
    if not allowed():
        return DOWNLOAD_DECLINED
    log.line("  Reinstalling only the damaged packages, in place (package files kept on this computer are reused)…")
    if not base_env.repair_base_packages((), log.line):
        log.line("  The damaged packages could not be reinstalled in place; the environment is rebuilt instead.")
        return None
    after = base_env.assess_venv_health(require_tk=not headless, compatible_base_available=False)
    if not after.can_launch or after.reason == "damaged-packages":
        log.line(f"  The environment is still not whole ({after.detail}); it is rebuilt instead.")
        return None
    return "The app's damaged Python packages were reinstalled; the rest of the environment was kept."


# (v0.9.0 P02-A retired ``_move_engines_out_of_base``, which moved a Kokoro an earlier version had installed in the
# base environment into its own before that environment was replaced.)


#: The first words of a repair refused because another install, repair or voice of this copy holds the environment.
REPAIR_REFUSED = "The app's environment was not repaired."


def repair_venv(log: common.SetupLog, *, headless: bool = False) -> tuple[bool, str]:
    """Rebuild the Python environment, and **only** the Python environment.

    This is the bounded recovery route an ordinary launcher run may reach when
    :func:`assess_venv_health` says the venv is repairable. It is deliberately
    *not* ``run_setup``, which owns general first-run installation: this
    function locates a base interpreter, replaces the venv, reconciles the
    Python packages, and stops. It never looks at FFmpeg. (v0.9.0 P02-A, P02-B-R2: a
    folder this copy's record does not name, or one that holds anything under
    ``engines/``, is never replaced: :func:`replacement_refusal`.)

    FFmpeg is not left unrepaired by a repair run, though. ``--repair-venv``
    (:func:`_repair_and_launch`) goes on to the normal launch path,
    :func:`_launch_with_kokoro_healthcheck`, and that path checks the audio
    tools on every launch and installs or repairs them when they are missing or
    cannot run (:func:`ensure_ffmpeg_ready_for_launch`, since PRE-PLAN-6). This
    docstring and the ``--repair-venv`` help went on saying the launch path
    "never installs" long after that changed (v0.7.2, ACT72-040);
    ``files/tests/test_setup_help_text.py`` now holds both to the code.

    Must be called from an interpreter that is **not** the one inside the venv;
    see :data:`EXIT_VENV_REPAIR_REQUIRED`.
    """
    log.line("Repairing the Python environment (packages only — no other setup)…")
    too_deep = base_env.install_path_problem() or base_env.long_path_runtime_problem(log)
    if too_deep:
        log.line(too_deep)
        return False, too_deep

    # v0.7.0 P04C: before anything below can rename this environment -- recovery
    # included -- take the locks every install, repair and OmniVoice user shares.
    # A busy engine or an install under way is a refusal with nothing changed,
    # never a repair around it.
    lease, refusal = _take_engine_lease(log, REPAIR_REFUSED)
    if refusal is not None:
        return False, refusal
    try:
        # A previous attempt may have been interrupted mid-transaction. Resolve that
        # before starting a new one, so an aside is never treated as scrap. Same Tk
        # context this repair will judge its own result by.
        finished = recover_interrupted_replacement(log, require_tk=not headless)
        # v0.9.0 P02-B-R1: recovery completes an earlier repair (one already agreed to) before the new question, so a
        # No says what that changed instead of "Nothing was changed".
        declined = DOWNLOAD_DECLINED_AFTER_RECOVERY.format(finished) if finished else DOWNLOAD_DECLINED

        # v0.9.0 P02-B: a repair may need the internet (no repair is tried offline first any more), so the person is
        # asked before any package is touched or anything is set aside; the answer stands for this process, so the
        # sync that follows does not ask again. Starting first-run setup is that consent (run_setup).
        def downloads_allowed() -> bool:
            if dialogs._ask_download_consent(log.line, REPAIR_DOWNLOAD_WHY):
                return True
            log.line(f"  {declined}")
            return False

        # v0.8.2 Phase 4: damaged packages in uv's own environment on this copy's managed Python are reinstalled in
        # place first -- only what is damaged, reusing the package files kept on this computer -- and the environment
        # is rebuilt only when that does not make it whole.
        targeted = _repair_damaged_packages_in_place(log, headless, allowed=downloads_allowed)
        if targeted == DOWNLOAD_DECLINED:
            return False, declined
        if targeted is not None:
            return True, targeted

        # v0.9.0 P02-A: an environment whose owner cannot be established, or that holds an earlier version's engines,
        # is never set aside: a refusal with nothing changed.
        refusal = ownership.replacement_refusal()
        if refusal:
            log.line(f"  [!!] {REPLACE_REFUSED} {refusal}")
            return False, f"{REPLACE_REFUSED} {refusal}"
        if not downloads_allowed():
            return False, declined

        py_argv = base_env.find_suitable_python(log, prefer_tk=not headless)
        if py_argv is not None and not common.is_full_feature_python(base_env._interp_version_argv(py_argv)):
            log.line("  The Python found is not fully compatible — trying to obtain 3.12…")
            better = base_env.install_python(log, prefer_tk=not headless)
            if better is not None and common.is_full_feature_python(base_env._interp_version_argv(better)):
                py_argv = better
        if py_argv is None:
            py_argv = base_env.install_python(log, prefer_tk=not headless)
        if py_argv is None:
            return False, ("No suitable Python could be found or installed, so the "
                           "app's environment could not be repaired.")

        # One transaction, spanning the whole proof. The replacement does not take
        # over until its packages install *and* really import — a venv whose
        # interpreter starts but whose dependencies will not install is not a
        # replacement, and discovering that after the old environment had been
        # deleted would leave nothing to go back to.
        txn = VenvReplacement()
        failure: Optional[str] = None

        if not _create_validated_venv(py_argv, log, headless, txn=txn):
            failure = "The app's Python environment could not be rebuilt."
        else:
            ok, reason = base_env.reconcile_requirements(log)
            if not ok:
                # v0.8.2 Phase 4 (minor finding 1): never "was rebuilt" -- a replacement whose packages did not
                # install or import never takes over, and the rollback below says what became of the old one.
                failure = (
                    "The environment could not be rebuilt: its packages installed but could "
                    "not be imported." if reason == base_env.RECONCILE_IMPORT_FAILED else
                    "The environment could not be rebuilt: its packages could not be "
                    "installed.")

        if failure is None:
            # Judge the environment that now exists, never the base interpreter that
            # was selected to build it. Those are different claims, and reporting the
            # base's version would hide a replacement that silently did not happen.
            health = base_env.assess_venv_health(require_tk=not headless,
                                                 compatible_base_available=False)
            if not health.can_launch:
                failure = f"The rebuilt environment is still not usable: {health.detail}"

        if failure is not None:
            restored = txn.rollback(log)
            if restored:
                return False, (f"{failure} The previous environment was put back, and "
                               "this will be retried next time.")
            if txn.aside is not None:
                return False, (f"{failure} The previous environment could not be put back either. It is kept in "
                               f"{txn.aside.name} in the app's folder; do not delete it. Close every other program that "
                               "is using files in the app's folder and start the app again, which tries to put it back. "
                               + venv_layout.shown("The reason is in the log (files\\runtime-data\\logs)."))
            return False, f"{failure} It will be retried next time."

        if txn.commit(log):
            kept = ""
        elif not txn.committed:
            # v0.9.0 P02-B-R2: the new environment was no longer the folder this repair made: nothing was accepted.
            return False, ("The environment could not be rebuilt: the new environment changed before it could be "
                           "accepted. The previous environment was kept and nothing was deleted; see the log.")
        elif txn.retained is not None and venv_layout.holds_environments(txn.retained):
            kept = (" The previous environment folder was kept because it holds folders under "
                    "engines/ that an earlier version of the app put there; nothing was deleted.")
        else:
            # Never a clean success: something of the old environment is still on disk.
            kept = (" The previous environment could not be deleted completely because a "
                    "program still has files in it open. It is never used again and is "
                    "removed the next time the environment is repaired.")
        if not health.is_fully_healthy:
            return True, (f"The environment was rebuilt, with limits: {health.detail}{kept}")
        shown = (f"{health.version[0]}.{health.version[1]}"
                 if health.version else "unknown")
        return True, f"The app's Python environment was repaired (Python {shown}).{kept}"
    finally:
        if lease is not None:
            lease.release()
