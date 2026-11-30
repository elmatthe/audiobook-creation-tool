"""One real setup action inside an extracted copy of the application (a child of fresh_windows.py). Standard library only: it is
run by the copy's own managed Python before any environment exists, and by the copy's environment afterwards.

    <python> fresh_copy.py --out <folder> --copy <extracted app> --mode install|repair|status|tools|next-start
                           [--offline] [--consent-yes] [--stop-at-base-sync SECONDS]

Every function it calls is the copy's own production code (``bootstrap.run_setup``, ``bootstrap.repair_venv``, the launch path's
functions, the panel's voice readiness, the launcher and its six tools). It refuses unless the code it imported really is the
copy's, and the copy is not this checkout, so nothing here can install into, repair or read the settings of the development
installation.

v0.8.2 Phase 9B-1 (independent finding 9A-01), the uv-era contract, and Phase 9B-1F (the independent re-verification):

* ``--offline`` is an offline arm. Inside this process every non-loopback connection is refused, and so is a loopback one to
  anything but a socket this process itself listens on (``common.no_network(loopback="own")``: a loopback service could
  forward); every download question the copy asks is refused and recorded, and setup's own standing consent
  (``bootstrap.allow_downloads``) is never taken; a uv command that does not carry ``--offline`` is never started; and the
  copy's direct acquisition routes that do not ask -- the portable FFmpeg archive, a package manager's FFmpeg, the sentence
  data -- are refused and recorded (:class:`AcquisitionSeam`). None of this binds a native process (uv, an interpreter it
  starts, a descendant): that needs the per-run egress denial the parent runs this child under (``common.offline_boundary``).
* ``--consent-yes`` (an online arm only) answers the copy's download question Yes, as a person would, and records it.
* ``--stop-at-base-sync`` stops setup while ITS OWN base ``uv sync`` runs. The copy's production runner (``bootstrap._pip``)
  is wrapped so the intended call is known before it starts (:func:`is_base_sync`). The registered ``Popen`` that is that very
  command is observed, its durable identity read through the handle this process holds (:func:`process_identity`: id and
  creation time; the id cannot be reused while the handle is held), and the production stop is asked for THAT operation only
  (``bootstrap.request_setup_stop(only=proc, record=...)``): a process registered in its place is never the one ended. What
  happened is classified by :func:`stop_outcome` from the production stop's own record and the exit status read from the
  observed handle: a stop latch or a ``PIP_STOPPED`` answer alone never proves an interruption. Whether anything setup
  started outlived it is proved by the parent, from the Job Object this child runs in (``common.Scenario.child(job=True)``).
* After setup, the environment it left is classified (:func:`classify_environment`) and the launcher's next route for it is
  derived from the launcher's own inputs (:func:`launcher_route`); ``--mode next-start`` follows that route, as
  ``Setup_and_Run-audiobook-creation-tool.bat`` would: first-run setup, the environment repair, or the launch path's
  reconciliation -- headless constituents, never the desktop launch.

v0.8.2 Phase 9B-1S (findings 9B-1F-A1, B1, B3): the classification, the route and the stop's outcome are the semantic
contract's own predicates (``helpers/scenario_semantics.py``), which the gate and the reader of sealed evidence apply again
to this record. Every event carries its order (``seq``); a uv command records production's own reading of its output
(``cache_miss``: the marker of ``bootstrap._OFFLINE_MISSING_MARKERS`` it matched, and the line), and a download question
names the uv command it followed (``after_uv``), so the intended package-cache miss and the question it leads to are
proved in order, not by their co-occurrence.
"""

from __future__ import annotations

import argparse
import inspect
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
from helpers import scenario_semantics  # noqa: E402  (standard library only: the semantic contract's own predicates)


def process_identity(proc) -> dict | None:
    """``{"pid", "created"}`` of a process this process started, read through the ``Popen``'s own handle: Windows cannot give
    its id to another process while the handle is held, and the creation time tells it from any earlier holder of the id.
    ``None`` when it cannot be read (no handle, not Windows, a failed call): ownership is then unknown, never assumed."""
    handle = getattr(proc, "_handle", None)
    if sys.platform != "win32" or handle is None:
        return None
    import ctypes
    import ctypes.wintypes as wt

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetProcessId.argtypes = [wt.HANDLE]
    k.GetProcessId.restype = wt.DWORD
    k.GetProcessTimes.argtypes = [wt.HANDLE, *([ctypes.POINTER(wt.FILETIME)] * 4)]
    k.GetProcessTimes.restype = wt.BOOL
    try:
        pid = int(k.GetProcessId(int(handle)))
        times = [wt.FILETIME() for _ in range(4)]
        if not pid or not k.GetProcessTimes(int(handle), *(ctypes.byref(item) for item in times)):
            return None
    except (OSError, ValueError, TypeError):
        return None
    return {"pid": pid, "created": (int(times[0].dwHighDateTime) << 32) | int(times[0].dwLowDateTime)}


# --------------------------------------------------------------------------- what a uv command is
def _same_path(first, second) -> bool:
    try:
        return os.path.normcase(os.path.abspath(str(first))) == os.path.normcase(os.path.abspath(str(second)))
    except (TypeError, ValueError):
        return False


def _option(argv: list, name: str):
    for index, item in enumerate(argv[:-1]):
        if item == name:
            return argv[index + 1]
    return None


def is_base_sync(argv, env, copy, uv_exe) -> bool:
    """True only for the copy's own base ``uv sync``: the copy's pinned uv (*uv_exe*), ``sync`` of the copy's own project into
    the copy's own ``.venv``, the whole lock -- never ``uv venv``, a cache command, an engine's project, a targeted reinstall
    or refresh (a repair), or another program."""
    argv = [str(part) for part in (argv or [])]
    if len(argv) < 2 or not _same_path(argv[0], uv_exe) or argv[1] != "sync":
        return False
    if "--locked" not in argv or argv.count("--project") != 1 or not _same_path(_option(argv, "--project") or "", copy):
        return False
    if not _same_path((env or {}).get("UV_PROJECT_ENVIRONMENT", ""), Path(copy) / ".venv"):
        return False
    return not any(flag in argv for flag in ("--reinstall-package", "--refresh-package", "--reinstall", "--refresh"))


def summary(argv, env) -> dict:
    """What the record keeps of one uv command: its program's name, its subcommand, its project and whether it was offline."""
    argv = [str(part) for part in (argv or [])]
    return {"program": Path(argv[0]).name if argv else "", "program_path": argv[0] if argv else "",
            "subcommand": argv[1] if len(argv) > 1 else "",
            "project": _option(argv, "--project"), "environment": (env or {}).get("UV_PROJECT_ENVIRONMENT"),
            "offline": "--offline" in argv or (env or {}).get("UV_OFFLINE") == "1"}


# --------------------------------------------------------------------------- the intended sync's own Job Object (9B-1T)
class OwnershipUnavailable(OSError):
    """The intended operation could not be placed in a Job Object of its own before it ran, so it never ran. An ``OSError``:
    ``bootstrap._pip`` reads it as a start that failed (-1).

    v0.8.2 Phase 9B-1U (Codex's 9B-1T B1): the refusal and the cleanup after it are separate outcomes. The message is the
    refusal's own (the primary error); ``cleanup`` is what ending the never-resumed process and releasing its job showed
    (:func:`_refusal_cleanup`), ``None`` when nothing had been made that needed it."""

    cleanup: dict | None = None


class ReleaseFailed(OSError):
    """``CloseHandle`` answered FALSE for the operation's Job Object handle (v0.8.2 Phase 9B-1U): the handle is kept, never
    forgotten, and the release is unresolved. ``errno`` is ``GetLastError``; ``handle`` the value that was not released."""

    handle: int | None = None


CREATE_SUSPENDED = 0x00000004
CREATE_NO_WINDOW = 0x08000000
#: Job limits that would let a member's children leave the job (``JOB_OBJECT_LIMIT_BREAKAWAY_OK``, ``..._SILENT_BREAKAWAY_OK``).
_BREAKAWAY_LIMITS = 0x00000800 | 0x00001000
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
#: How long the operation's job may take to empty once the runner has returned (its console host ends a moment later).
OPERATION_SETTLE_S = 5.0
#: How long a refused, never-resumed operation may take to be reaped once it was told to end.
UNSTARTED_WAIT_S = 15.0
#: How long the stop's watcher may take to finish once the runner has returned, before the operation is released.
WATCHER_JOIN_S = 5.0
# Keep the actual owners until this scenario process exits. A timed-out watcher may still be
# using its job. For a failed CloseHandle, a saved number alone is no basis for retrying.
_unreleased_operations: list = []


class OperationJob:
    """The intended operation's own Windows Job Object (v0.8.2 Phase 9B-1T, Codex's 9B-1S finding B1): the copy's own
    ``tts.qwen3_process.ProcessJob`` (kill on close; no breakaway limit is ever set on it), nested in the qualification's job
    this process runs in. The production stop asks it ``holds(proc)`` (``IsProcessInJob``: the OS's own membership answer)
    and ``terminate()`` (``TerminateJobObject``: every member the OS made, nothing else); this runner reads its
    ``accounting()`` and ``close()``\\ s it. ``facts`` is what launching into it established."""

    def __init__(self, job) -> None:
        self.job = job
        self.facts: dict = {}

    def _kernel(self):
        from tts import qwen3_process

        return qwen3_process._kernel32()

    def breakaway_allowed(self) -> bool:
        """Whether the job's own limits would let a member's children leave it (read back from Windows, never assumed)."""
        import ctypes

        from tts import qwen3_process

        limits = qwen3_process._ExtendedLimits()
        if not self._kernel().QueryInformationJobObject(self.job.handle, _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                                                        ctypes.byref(limits), ctypes.sizeof(limits), None):
            raise OSError(ctypes.get_last_error(), "QueryInformationJobObject failed")
        return bool(limits.BasicLimitInformation.LimitFlags & _BREAKAWAY_LIMITS)

    def assign(self, proc) -> None:
        self.job.assign(proc)

    def holds(self, proc) -> bool:
        """``IsProcessInJob`` for *proc*'s own handle and this job; raises when Windows cannot answer."""
        import ctypes
        from ctypes import wintypes

        inside = wintypes.BOOL(False)
        if not self._kernel().IsProcessInJob(int(proc._handle), self.job.handle, ctypes.byref(inside)):
            raise OSError(ctypes.get_last_error(), "IsProcessInJob failed")
        return bool(inside.value)

    def terminate(self) -> tuple[bool, object]:
        ok = self.job.terminate()
        return ok, None if ok else getattr(self.job, "terminate_error", None)

    def accounting(self) -> tuple[int, int]:
        return self.job.accounting()

    def close(self) -> None:
        """Release the job's handle, checked (v0.8.2 Phase 9B-1U, Codex's 9B-1T B1): ``CloseHandle`` is called through the
        job's own kernel interface and its answer is read. FALSE raises :class:`ReleaseFailed` (``GetLastError`` and the
        handle's value) and the handle is KEPT -- the only reference to the job is never discarded, so an unresolved
        release stays visible. Releasing an already released job does nothing. Production's
        ``ProcessJob.close`` (the voice workers' retirement), which discards that answer, is not used and is unchanged."""
        handle = getattr(self.job, "handle", None)
        if not handle:
            return
        if not self.job._k.CloseHandle(handle):
            error = self.job._last_error()
            failure = ReleaseFailed(error, f"CloseHandle refused the operation's Job Object handle {int(handle):#x} "
                                           f"(error {error}); the handle is kept")
            failure.handle = int(handle)
            raise failure
        self.job.handle = None


def release_record(operation) -> dict:
    """Release *operation*'s job (``operation.close()``) and say how it went, never more: ``checked`` (the kernel's own
    answer was read), ``ok``, ``error`` (``GetLastError`` for a refused ``CloseHandle``, else the exception) and, when
    refused, the ``handle`` that is still held."""
    try:
        operation.close()
    except ReleaseFailed as exc:
        _unreleased_operations.append(operation)
        return {"checked": True, "ok": False, "error": exc.errno, "handle": exc.handle}
    except Exception as exc:  # noqa: BLE001 - recorded; the release is then unresolved
        _unreleased_operations.append(operation)
        return {"checked": False, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"checked": True, "ok": True, "error": None}


def _resume_checked(proc) -> None:
    """Let a suspended process run (``NtResumeProcess``, as ``qwen3_process._resume``, whose status it discards: a resume that
    failed would leave the operation suspended and the runner waiting on it for ever)."""
    import ctypes
    from ctypes import wintypes

    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess.restype = ctypes.c_long
    status = ntdll.NtResumeProcess(int(proc._handle))
    if status != 0:
        raise OSError(f"NtResumeProcess returned {status & 0xFFFFFFFF:#010x}")


def _refusal_cleanup(proc, operation, *, wait_s: float = UNSTARTED_WAIT_S) -> dict:
    """After a refused launch (v0.8.2 Phase 9B-1U, Codex's 9B-1T B1): end the still-suspended process through its own
    handle and reap it, read what the operation's job counted, then release the job -- each step recorded on its own,
    never inferred from another. Closing the job is not counted on to end the process: its membership may never have been
    established (an assignment or membership refusal). The outer qualification job stays a separate boundary and is not
    claimed here. ``complete`` only with a reaped process (if made), verified empty accounting and checked release; otherwise
    ``unresolved`` names what is not proved."""
    record: dict = {"process": None, "job": {}, "unresolved": []}
    if proc is not None:
        process: dict = {"pid": getattr(proc, "pid", None)}
        try:
            proc.kill()
            process["kill"] = "ok"
        except Exception as exc:  # noqa: BLE001 - recorded; the wait below still says whether it ended
            process["kill"] = f"{type(exc).__name__}: {exc}"
        try:
            process["returncode"] = proc.wait(wait_s)
            process["reaped"] = True
        except Exception as exc:  # noqa: BLE001 - recorded: the process is then not proved ended
            process.update(reaped=False, wait=f"{type(exc).__name__}: {exc}")
        if not process["reaped"]:
            record["unresolved"].append(f"the never-resumed process {process['pid']} is not proved ended (kill: "
                                        f"{process['kill']}; wait: {process.get('wait')})")
        record["process"] = process
    try:
        active, ever = operation.accounting()
        record["job"]["accounting"] = {"active": int(active), "ever": int(ever)}
        if active != 0:
            record["unresolved"].append(f"the operation's Job Object still counted {active} active processes")
    except Exception as exc:  # noqa: BLE001 - recorded
        problem = f"{type(exc).__name__}: {exc}"
        record["job"]["accounting"] = {"problem": problem}
        record["unresolved"].append(f"the operation's Job Object accounting could not be read ({problem})")
    record["job"]["release"] = release_record(operation)
    if not record["job"]["release"]["ok"]:
        record["unresolved"].append(f"the operation's Job Object was not released ({record['job']['release']['error']})")
    record["complete"] = not record["unresolved"]
    return record


def launch_owned(command, *, job_factory=None, popen=None, resume=None, windows: bool | None = None, **kwargs):
    """Start *command* as the qualification's intended operation, owned before it executes (v0.8.2 Phase 9B-1T): its own Job
    Object is made and must refuse breakaway, the process is created suspended, assigned to that job and proved a member by
    Windows, and only then resumed. The returned ``Popen`` carries its :class:`OperationJob` as ``act_operation`` (what the
    production stop ends it by). Any failure before the resume ends the still-suspended process unrun, releases its job and
    raises :class:`OwnershipUnavailable`: the operation is refused, never run unowned. *kwargs* are ``subprocess.Popen``'s
    (``bootstrap._pip`` passes its own, the hidden console included). *job_factory*, *popen*, *resume* and *windows* are
    stand-in seams for the routine tests; the defaults are the copy's own Job Object machinery.

    v0.8.2 Phase 9B-1U (Codex's 9B-1T B1): a refusal and its cleanup are separate outcomes. The refusal raised is the
    primary error, unchanged; what ending the never-resumed process and releasing its job showed is its ``cleanup``
    (:func:`_refusal_cleanup`: kill, reap, the job's accounting and a checked release, each recorded), never assumed
    complete. A job that could not be made (``ProcessJob``'s own constructor failed) holds no process and raises no
    success. If a handle was acquired before initialization failed, its cleanup is recorded as well."""
    if not (sys.platform == "win32" if windows is None else windows):
        raise OwnershipUnavailable("an operation-owned Job Object is a Windows mechanism; the operation was not started")
    initialization_cleanup = None

    def initialization_failed(job) -> None:
        nonlocal initialization_cleanup
        initialization_cleanup = _refusal_cleanup(None, OperationJob(job))

    try:
        if job_factory is None:
            from tts import qwen3_process

            operation = OperationJob(qwen3_process.ProcessJob(initialization_failed=initialization_failed))
        else:
            operation = job_factory()
    except Exception as exc:
        refusal = OwnershipUnavailable(f"no Job Object could be made for the operation ({exc}); it was not started")
        refusal.cleanup = initialization_cleanup
        raise refusal from exc
    except BaseException as exc:
        if initialization_cleanup is not None:
            exc.add_note(f"fresh_copy.launch_owned initialization cleanup: {json.dumps(initialization_cleanup)}")
        raise
    proc = None
    try:
        try:
            allowed = operation.breakaway_allowed()
        except OSError as exc:
            raise OwnershipUnavailable(f"its Job Object's limits could not be read ({exc})") from exc
        if allowed:
            raise OwnershipUnavailable("its Job Object would let processes break away from it")
        flags = kwargs.pop("creationflags", 0) | CREATE_SUSPENDED | CREATE_NO_WINDOW
        try:
            proc = (popen or subprocess.Popen)(command, creationflags=flags, **kwargs)
        except OSError as exc:
            raise OwnershipUnavailable(f"it could not be created ({exc})") from exc
        try:
            operation.assign(proc)
        except OSError as exc:
            raise OwnershipUnavailable(f"it could not be placed in its own Job Object ({exc})") from exc
        try:
            member = operation.holds(proc)
        except OSError as exc:
            raise OwnershipUnavailable(f"its membership could not be read ({exc})") from exc
        if member is not True:
            raise OwnershipUnavailable("Windows does not count it a member of its own Job Object")
        try:
            (resume or _resume_checked)(proc)
        except OSError as exc:
            raise OwnershipUnavailable(f"it could not be resumed ({exc})") from exc
    except BaseException as refused:
        cleanup = _refusal_cleanup(proc, operation)
        if isinstance(refused, OwnershipUnavailable):
            refused.cleanup = cleanup
        else:  # not a refusal of ours (an interrupt, a defect): it propagates as it was, its cleanup noted on it
            refused.add_note(f"fresh_copy.launch_owned cleanup: {json.dumps(cleanup, default=str)}")
        raise
    operation.facts = {"owned_before_execution": True, "created_suspended": True, "assigned": True, "member": True,
                       "breakaway_allowed": False}
    proc.act_operation = operation
    return proc


def _settled(operation, bound_s: float, poll_s: float = 0.02) -> dict:
    """The operation job's own accounting once the runner has returned: what is still active in it (within *bound_s*, the
    console host's own end) and how many processes it ever held; a failed reading is named, never taken for empty."""
    began = time.monotonic()
    try:
        active, ever = operation.accounting()
        while active and time.monotonic() - began < bound_s:
            time.sleep(poll_s)
            active, ever = operation.accounting()
    except Exception as exc:  # noqa: BLE001 - recorded
        return {"problem": f"its accounting could not be read ({type(exc).__name__}: {exc})"}
    return {"active": int(active), "ever": int(ever), "settled_s": round(time.monotonic() - began, 3)}


#: :func:`stop_outcome`'s one answer that proves the interruption; every other answer names why it is not proved.
TERMINATED = scenario_semantics.TERMINATED
#: What the stop of the observed base sync established, from the record alone (v0.8.2 Phase 9B-1S: the semantic contract's
#: own predicate, operation-bound -- the production stop's termination of that very handle with
#: ``bootstrap.SCOPED_STOP_EXIT_CODE``, the same code read back through it, the same identity before and after).
stop_outcome = scenario_semantics.stop_outcome


class RunnerSeam:
    """The copy's production runner (``bootstrap._pip``) wrapped: every uv command it is asked to run is recorded, with whether
    it is the copy's base sync and what it answered; in an offline arm one without ``--offline`` is refused before it starts;
    with ``stop_bound_s`` the copy's own base sync is observed and stopped through the production stop scoped to it (bounded
    wait, no fixed delay; see the module docstring)."""

    def __init__(self, bootstrap, copy: Path, *, offline: bool, stop_bound_s=None, poll_s: float = 0.005, identity=None,
                 events=None, launcher=None, settle_s: float = OPERATION_SETTLE_S) -> None:
        self.bootstrap = bootstrap
        self.copy = Path(copy)
        self.offline = offline
        self.stop_bound_s = stop_bound_s
        self.poll_s = poll_s
        #: ``identity(proc) -> {"pid", "created"} | None`` (:func:`process_identity`; a stand-in in the routine tests).
        self.identity = identity or process_identity
        #: v0.8.2 Phase 9B-1T: how the intended sync is started, owned before it runs (:func:`launch_owned`; a stand-in in the
        #: routine tests), and how long its job may take to empty once the runner returned.
        self.launcher = launcher or launch_owned
        self.settle_s = settle_s
        #: Commands and download questions in the order they happened (shared with :class:`ConsentSeam`).
        self.events = events if events is not None else []
        self.commands: list = []
        self.refused: list = []
        self.stop: dict = {}
        self._watcher = None
        self._observations: dict = {}
        self._observed = None
        self._operation = None
        self._done = threading.Event()
        self._real = None

    def install(self) -> "RunnerSeam":
        self._real = self.bootstrap._pip
        self.bootstrap._pip = self._pip
        return self

    def _uv_exe(self) -> Path:
        from shared import uv_runner

        return uv_runner.uv_exe(self.copy)

    def _pip(self, command, env, log):
        entry = summary(command, env)
        entry["base_sync"] = is_base_sync(command, env, self.copy, self._uv_exe())
        self.commands.append(entry)
        self.events.append({"seq": len(self.events), "uv": entry})
        if self.offline and not entry["offline"]:
            self.refused.append(entry)
            entry.update(refused=True, answer=-1)
            log("  [qualification] refused: an offline arm never runs a uv command that may go online.")
            return -1
        said: list = []

        def heard(line):
            said.append(str(line))
            log(line)

        intended = self.stop_bound_s is not None and not self.stop and entry["base_sync"]
        if not intended:
            entry["answer"] = self._real(command, env, heard)
            entry["cache_miss"] = self.cache_miss(said)
            return entry["answer"]
        self.stop.update(intended=entry, began=round(time.monotonic(), 3))
        missing = self._owned_launch_missing()
        if missing:
            # v0.8.2 Phase 9B-1U (Codex's 9B-1T B1): a copy whose runner cannot start the sync owned is never asked to start
            # it at all -- no ordinary Popen, no taskkill tree, no unscoped stop. Refused before anything runs, as a start
            # that failed (-1), and said so; the stop is then unresolved (unobserved).
            self.stop["operation_job"] = {"owned_before_execution": False, "not_started": True, "problem": missing,
                                          "unresolved": []}
            self.stop.update(observed=False, runner_answered=-1, watcher_finished=True)
            self.stop["outcome"] = stop_outcome(self.stop)
            entry.update(refused=True, answer=-1, cache_miss=self.cache_miss([]))
            log(f"  [qualification] refused: {missing}; the copy's base sync was not started.")
            return -1
        self._watcher = threading.Thread(target=self._watch, args=([str(part) for part in command],), name="fresh-copy-stop",
                                         daemon=True)
        self._watcher.start()
        result, failure = None, None
        try:
            result = self._real(command, env, heard, launch=self._launch)
        except BaseException as exc:  # noqa: BLE001 - re-raised below, once the terminal observations are recorded
            failure = exc
        # The watcher may be inside the production stop. Use its observations and release the job only after it joins.
        # A timeout leaves the owner held to process exit and the terminal record independent of the watcher.
        self._done.set()  # the sync is over: a watcher that has not seen it running never will
        self._watcher.join(WATCHER_JOIN_S)
        watcher_finished = not self._watcher.is_alive()
        self.stop["watcher_finished"] = watcher_finished
        if watcher_finished:
            self.stop.update(self._observations)
            self._release_operation()
        else:
            facts = self.stop.setdefault("operation_job", {})
            facts.setdefault("unresolved", []).append("the stop watcher is still using or may use the operation's Job Object")
            if self._operation is not None:
                _unreleased_operations.append(self._operation)
        if failure is None:
            entry["answer"] = result
            entry["cache_miss"] = self.cache_miss(said)
        else:
            self.stop["runner_error"] = f"{type(failure).__name__}: {failure}"[:400]
        self.stop["runner_answered"] = result
        self.stop["runner_stopped_code"] = getattr(self.bootstrap, "PIP_STOPPED", None)
        observed = self._observed if watcher_finished else None
        if observed is not None:
            # Read from the observed operation's own handle, which the runner waited on: its exit status, and its identity
            # again, so the status is known to be that process's.
            self.stop["exit_code"] = observed.returncode if observed.returncode is not None else observed.poll()
            self.stop["identity_after"] = self.identity(observed)
        self.stop["outcome"] = stop_outcome(self.stop)
        if failure is not None:
            raise failure
        return result

    def _owned_launch_missing(self) -> str:
        """Why the copy's runner cannot start the intended sync through the owned launcher, or ``""``: it must take the
        ``launch`` keyword (``bootstrap._pip``'s seam, v0.8.2 Phase 9B-1T); a signature that cannot be read is no seam."""
        try:
            parameters = inspect.signature(self._real).parameters
        except (TypeError, ValueError) as exc:
            return f"the copy's setup runner's signature cannot be read ({type(exc).__name__}), so it has no owned-launch seam"
        if "launch" not in parameters:
            return "the copy's setup runner takes no operation launcher"
        return ""

    def _launch(self, command, **kwargs):
        """The intended sync's start, through :attr:`launcher`: what launching established (or why it was refused) is the
        stop record's ``operation_job``."""
        facts = self.stop.setdefault("operation_job", {})
        try:
            proc = self.launcher(command, **kwargs)
        except OSError as exc:
            # v0.8.2 Phase 9B-1U: the refusal (primary) and its cleanup are recorded apart; an unresolved cleanup is named.
            cleanup = getattr(exc, "cleanup", None)
            facts.update(owned_before_execution=False, problem=f"{type(exc).__name__}: {exc}")
            if cleanup is not None:
                facts.update(refusal_cleanup=cleanup, unresolved=list(cleanup.get("unresolved") or []))
            raise
        self._operation = getattr(proc, "act_operation", None)
        facts.update(dict(getattr(self._operation, "facts", None) or {"owned_before_execution": False,
                                                                       "problem": "the launcher returned no operation job"}))
        return proc

    def _release_operation(self) -> None:
        """Once the runner has returned (the sync's root reaped): read what is still active in the operation's own job, then
        release it -- on every path. Closing it kills a member still there (cleanup, recorded apart: ``after`` is the
        evidence, ``closed`` only that the job was let go).

        v0.8.2 Phase 9B-1U (Codex's 9B-1T B1): the release is checked (:meth:`OperationJob.close`). ``release`` says what
        the kernel answered; ``closed`` is True only when it released the handle; a refused release keeps the handle (named
        in ``release``) and is listed in ``unresolved`` -- never a closed job."""
        operation, self._operation = self._operation, None
        if operation is None:
            return
        facts = self.stop.setdefault("operation_job", {})
        unresolved = facts.setdefault("unresolved", [])
        try:
            facts["after"] = {**_settled(operation, self.settle_s), "bound_s": float(self.settle_s)}
        finally:
            facts["release"] = release = release_record(operation)
            facts["closed"] = release["ok"] is True
            if not release["ok"]:
                facts["close_error"] = str(release["error"])
                unresolved.append(f"the operation's Job Object was not released ({release['error']}); its handle is kept")

    def cache_miss(self, lines: list) -> dict:
        """Production's own reading of one uv command's output (``bootstrap.sync_base_packages``): whether a line holds one
        of ``bootstrap._OFFLINE_MISSING_MARKERS`` -- uv needed a file its cache does not hold -- and which, in which line."""
        markers = tuple(getattr(self.bootstrap, "_OFFLINE_MISSING_MARKERS", ()))
        for line in lines:
            for marker in markers:
                if marker in line.lower():
                    return {"recognized": True, "marker": marker, "line": line[:400]}
        return {"recognized": False, "marker": None, "line": None}

    def _watch(self, command: list) -> None:
        deadline = time.monotonic() + float(self.stop_bound_s)
        while time.monotonic() < deadline and not self._done.is_set():
            lock = getattr(self.bootstrap, "_PIP_LOCK", None)
            if lock is not None:
                with lock:
                    proc = self.bootstrap._RUNNING_PIP
            else:
                proc = self.bootstrap._RUNNING_PIP
            if proc is not None and [str(part) for part in getattr(proc, "args", None) or []] == command:
                self._observe_and_stop(proc)
                return
            time.sleep(self.poll_s)
        self._observations.update(observed=False, timed_out=not self._done.is_set(), ended_unseen=self._done.is_set())

    def _observe_and_stop(self, proc) -> None:
        """Hold the one observed ``Popen``, read its identity, and ask the production stop to end exactly that operation."""
        self._observed = proc
        seen = self.identity(proc)
        running = proc.poll() is None
        owned = isinstance(seen, dict) and seen.get("pid") == getattr(proc, "pid", None)
        self._observations.update(observed=True, pid=getattr(proc, "pid", None), identity=seen, owned_by_setup=owned,
                                  running_when_seen=running, asked_at=round(time.monotonic(), 3))
        if not (owned and running):
            self._observations["requested"] = False
            return
        facts: dict = {}
        try:
            said = self.bootstrap.request_setup_stop(only=proc, record=facts)
        except TypeError as exc:  # a copy whose production stop cannot be scoped to one operation: nothing is asked
            self._observations.update(requested=False,
                                      production={"error": f"the production stop cannot be scoped to one operation ({exc})"})
            return
        except Exception as exc:  # noqa: BLE001 - recorded; the outcome is then not-delivered
            self._observations.update(requested=False, production={"error": f"{type(exc).__name__}: {exc}"})
            return
        self._observations.update(requested=True, production_said_running=bool(said), production=dict(facts),
                                  returned_at=round(time.monotonic(), 3))


class ConsentSeam:
    """The copy's download question (``bootstrap._ask_download_consent``) answered by the arm: refused in an offline arm, Yes in
    an online arm given ``--consent-yes`` (standing for a person's Yes); every question is recorded either way. An offline arm
    also never takes setup's own standing consent (``bootstrap.allow_downloads``, set by ``run_setup``): each attempt to set
    it is recorded and has no effect."""

    def __init__(self, bootstrap, *, answer: bool, events=None) -> None:
        self.bootstrap = bootstrap
        self.answer = answer
        self.asked: list = []
        self.standing_refused: list = []
        self.events = events if events is not None else []

    def install(self) -> "ConsentSeam":
        self.bootstrap._ask_download_consent = self._ask
        if not self.answer:
            self.bootstrap.allow_downloads = lambda allowed: self.standing_refused.append(allowed)
            if hasattr(self.bootstrap, "_DOWNLOAD_ALLOWED"):
                self.bootstrap._DOWNLOAD_ALLOWED = False
        return self

    def _ask(self, log, why: str) -> bool:
        self.asked.append(str(why)[:200])
        after = next((event.get("seq") for event in reversed(self.events) if "uv" in event), None)
        self.events.append({"seq": len(self.events), "consent": str(why)[:200], "answer": self.answer, "after_uv": after})
        log("  [qualification] download " + ("allowed (the scenario answered Yes)." if self.answer else
                                            "refused: this arm is offline; nothing was downloaded."))
        return self.answer


class AcquisitionSeam:
    """An offline arm's refusal of the copy's direct acquisition routes, which do not ask the download question: the portable
    FFmpeg archive (``ffmpeg_portable.download_archive``, and the Mac's ``_mac_open``), a package manager's FFmpeg install
    (``bootstrap._install_ffmpeg``) and the sentence data (``nltk_store.download``). Each is refused before it could open a
    connection, answered as that route's own failure, and recorded."""

    def __init__(self, bootstrap) -> None:
        self.bootstrap = bootstrap
        self.refused: list = []

    def install(self) -> "AcquisitionSeam":
        from shared import ffmpeg_portable, nltk_store

        def refused(route: str):
            self.refused.append(route)
            return f"this qualification arm is offline: {route} was refused before any connection"

        ffmpeg_portable.download_archive = lambda log=None, **_kw: (refused("the portable FFmpeg download"), None)[1]

        def mac_open(url):
            raise PermissionError(refused("the macOS FFmpeg download"))

        def sentence_data(*_args, **_kw):
            raise nltk_store.SentenceDataError(refused("the sentence-data download"))

        ffmpeg_portable._mac_open = mac_open
        nltk_store.download = sentence_data
        self.bootstrap._install_ffmpeg = lambda log: (refused("the package-manager FFmpeg install"), False)[1]
        return self


def readiness_published(bootstrap) -> dict:
    """What the copy says about its own environment's readiness: the receipt, whether it vouches for the current lock, the
    import proof (each is written only after a complete, proved sync)."""
    receipt = bootstrap.read_receipt()
    return {"receipt": receipt is not None, "current": bool(bootstrap.requirements_are_current()),
            "import_proof": bootstrap.import_proof_path().is_file(),
            "receipt_profile": (receipt or {}).get("profile"),
            "receipt_home": ((receipt or {}).get("interpreter") or {}).get("home")}


#: The states a setup can leave the environment in, what Setup_and_Run-audiobook-creation-tool.bat does next, and how
#: each is derived from what was observed: the semantic contract's own (v0.8.2 Phase 9B-1S).
ENVIRONMENT_STATES = scenario_semantics.ENVIRONMENT_STATES
ROUTES = scenario_semantics.ROUTES
classify_environment = scenario_semantics.classify_environment
launcher_route = scenario_semantics.launcher_route


def environment_facts(bootstrap) -> dict:
    """What the environment is now, by the production checks the launcher and the launch path use."""
    venv, python = Path(bootstrap.VENV_DIR), Path(bootstrap.venv_python())
    facts: dict = {"venv": os.path.lexists(venv), "python": python.is_file()}
    facts["runs"] = bool(bootstrap.venv_is_valid()) if facts["python"] else False
    if facts["python"]:
        health = bootstrap.assess_venv_health(require_tk=True)
        facts["health"] = [health.state, health.reason]
        facts["venv_check"] = bootstrap._venv_check()
    else:
        facts["health"], facts["venv_check"] = None, None
    present, detail = bootstrap.required_modules_present(python) if facts["runs"] else (False, "the interpreter does not run")
    facts.update(modules_present=bool(present), modules_detail=str(detail)[:200], readiness=readiness_published(bootstrap))
    facts["state"] = classify_environment(facts)
    facts["route"] = launcher_route(facts["python"], facts["venv_check"])
    return facts


def engine_state(copy: Path) -> dict:
    """Each optional engine of this platform, from the engine registry: its environment, any earlier version's environment,
    and what its own receipt check says (``shared.engine_env.receipt_problem``)."""
    from shared import engine_env
    from tts.engines import registry

    state = {}
    for definition in registry.DEFINITIONS:
        if definition.placement != registry.PLACEMENT_ENGINE or sys.platform not in definition.platforms:
            continue
        state[definition.key] = {
            "environment": os.path.lexists(copy.joinpath(*definition.environment.split("/"))),
            "earlier": {folder: os.path.lexists(copy.joinpath(*folder.split("/"))) for folder in definition.legacy_environments},
            "receipt_problem": engine_env.receipt_problem(copy, definition.key)}
    return state


def offline_authority() -> dict:
    """What this process was given of the network, as recorded for the parent's judgement: the proxy settings it inherited."""
    return {key: os.environ.get(key) for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--copy", required=True, type=Path)
    parser.add_argument("--mode", required=True, choices=("install", "repair", "status", "tools", "next-start"))
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--consent-yes", action="store_true")
    parser.add_argument("--stop-at-base-sync", type=float, default=None)
    args = parser.parse_args()
    copy = args.copy.resolve()
    record: dict = {"mode": args.mode, "python": sys.executable, "version": sys.version.split()[0], "copy": str(copy),
                    "offline": args.offline}
    began = time.monotonic()
    network_attempts: list = []
    events: list = []
    try:
        if args.offline and args.consent_yes:
            raise SystemExit("refused: an offline arm is never given download consent")
        if args.offline:
            sys.path.insert(0, str(HERE))
            import common

            common.no_network(network_attempts, loopback="own")
            record["authority"] = offline_authority()
        sys.path.insert(0, str(copy / "scripts"))
        from shared import bootstrap

        if Path(bootstrap.REPO_ROOT).resolve() != copy or copy == CHECKOUT.resolve() or CHECKOUT.resolve() in copy.parents:
            raise SystemExit(f"refused: the code imported belongs to {bootstrap.REPO_ROOT}, not the extracted copy {copy}")
        record["app_root"] = str(bootstrap.REPO_ROOT)
        runner = RunnerSeam(bootstrap, copy, offline=args.offline, stop_bound_s=args.stop_at_base_sync, events=events).install()
        consent = None
        if args.offline or args.consent_yes:
            consent = ConsentSeam(bootstrap, answer=bool(args.consent_yes), events=events).install()
        acquisition = AcquisitionSeam(bootstrap).install() if args.offline else None

        def progress(steps: list):
            return lambda step, message: steps.append([step, message, round(time.monotonic() - began, 1)])

        if args.mode in ("install", "repair"):
            from shared import uv_runner

            record["uv_exe"] = str(uv_runner.uv_exe(copy))
            steps: list = []
            if args.mode == "install":
                ok, final = bootstrap.run_setup(progress(steps), bootstrap.LOG)
            else:
                ok, final = bootstrap.repair_venv(bootstrap.LOG, headless=True)
            returned = time.monotonic()
            record.update(ok=bool(ok), final=str(final), steps=steps, seconds=round(returned - began, 1),
                          readiness=readiness_published(bootstrap))
            if args.stop_at_base_sync is not None:
                stop = dict(runner.stop)
                for key in ("began", "asked_at", "returned_at"):
                    if key in stop:
                        stop[key] = round(stop[key] - began, 2)
                record["stop"] = stop
                record["stopped_message"] = bootstrap.SETUP_STOPPED_MESSAGE
                # What setup started and whether any of it outlived this process is proved by the parent, from the Job Object
                # this child runs in (common.owned_tree): never by reading the machine's process list.
            record["environment"] = environment_facts(bootstrap)
            bootstrap.LOG.close()
        elif args.mode == "status":
            if not args.offline:
                raise SystemExit("refused: the status check is an offline arm")
            record["venv_python"] = Path(sys.executable).resolve().is_relative_to(copy / ".venv")
            imports = {}
            for name in [*bootstrap.REQUIRED_IMPORTS, "tkinter"]:
                try:
                    __import__(name)
                    imports[name] = True
                except Exception as exc:  # noqa: BLE001 - recorded
                    imports[name] = f"{type(exc).__name__}: {exc}"[:160]
            record["imports"] = imports
            record["readiness"] = readiness_published(bootstrap)
            from shared import ffmpeg_utils, nltk_store, uv_runner

            record["ffmpeg_verified"] = bool(ffmpeg_utils.verified_ffmpeg())
            record["ffmpeg"] = ffmpeg_utils.ffmpeg_path() and str(ffmpeg_utils.ffmpeg_path())
            record["sentence_data_problem"] = nltk_store.problem(copy)
            cache = uv_runner.cache_dir(copy)
            record["repair_cache"] = {"path": str(cache), "exists": cache.is_dir(), "link": os.path.islink(cache)
                                      or bool(getattr(cache, "is_junction", lambda: False)())}
            from tts import epub2tts_gui, voice_install, voice_registry

            # Each voice's own answer, asked the way the TTS panel asks it before a run (``epub2tts_gui.voice_readiness`` with the
            # panel's own seams): is it usable here, and if not, would the panel offer Install & Continue for it.
            seams = {"qwen3": epub2tts_gui.qwen3_status, "omnivoice": epub2tts_gui.omnivoice_status,
                     "chatterbox": epub2tts_gui.chatterbox_status, "local_assets": epub2tts_gui._default_local_assets}
            voices: dict = {}
            for entry in voice_registry.VOICES:
                if entry.backend == "edge":
                    voices[f"edge:{entry.voice_id}"] = {"usable": True, "reason": "", "offered": None}
                    continue
                try:
                    usable, reason = epub2tts_gui.voice_readiness(entry, **seams)
                    offered = voice_install.installable(entry.backend, entry.voice_id, reason)
                except Exception as exc:  # noqa: BLE001 - recorded, and it fails the check that reads it
                    usable, reason, offered = None, f"{type(exc).__name__}: {exc}", None
                voices[f"{entry.backend}:{entry.voice_id}"] = {"usable": usable, "reason": str(reason)[:240], "offered": offered}
            record["voices"] = voices
            record["voice_counts"] = {backend: sum(1 for key in voices if key.startswith(backend + ":"))
                                      for backend in voice_registry.BACKENDS}
            record["engines"] = engine_state(copy)
            models = copy / "files" / "runtime-data" / "models"
            record["model_files"] = sum(1 for item in models.rglob("*") if item.is_file()) if models.is_dir() else 0
            record["environment"] = environment_facts(bootstrap)
        elif args.mode == "next-start":
            # What the next start of the app does before it opens its window, as the launcher routes it (launcher_route):
            # first-run setup, the environment repair, or the launch path's reconciliation (in the launch path's order,
            # bootstrap._launch_with_kokoro_healthcheck) -- HEADLESS constituents, not the launch. The progress dialogs those
            # paths wrap them in (show_repair_dialog, the first-run window) are not shown, and no window is started.
            record["surface"] = "headless: the launcher's route by its production functions, not the desktop launch"
            record["runs_on_the_copys_environment"] = Path(sys.executable).resolve().is_relative_to(copy / ".venv")

            def reading() -> dict:
                py = Path(bootstrap.venv_python())
                health = bootstrap.assess_venv_health(require_tk=True)
                present, detail = bootstrap.required_modules_present(py) if py.is_file() else (False, "no interpreter")
                return {"health": [health.state, health.reason], "requirements_current": bool(bootstrap.requirements_are_current()),
                        "modules_present": bool(present), "modules_detail": str(detail)[:200],
                        "readiness": readiness_published(bootstrap)}

            record["environment_before"] = environment_facts(bootstrap)
            record["route"] = route = record["environment_before"]["route"]
            record["before"] = reading()
            steps = []
            if route == "first-run":
                reconciled, message = bootstrap.run_setup(progress(steps), bootstrap.LOG, headless=True)
            elif route == "repair":
                reconciled, message = bootstrap.repair_venv(bootstrap.LOG, headless=True)
            else:
                reconciled, message = bootstrap.ensure_requirements_current(bootstrap.LOG)
            record.update(reconciled=bool(reconciled), message=str(message)[:400], steps=steps, after=reading())
            py = Path(bootstrap.venv_python())
            if record["after"]["modules_present"]:
                proved, proof_detail, version = bootstrap.prove_required_imports(py)
                record["imports_proved"] = [proved, str(proof_detail)[:200], str(version)]
            else:
                record["imports_proved"] = [False, "not attempted: required packages are missing", ""]
            from shared import ffmpeg_health

            pair = ffmpeg_health.ensure_ready(bootstrap.LOG)
            if pair is not None:
                ready, notice = True, ""
            else:
                repaired = bootstrap.repair_ffmpeg(bootstrap.LOG, assessed=True)
                ready, notice = bool(repaired.ready), "" if repaired.ready else str(repaired.notice())[:300]
            record.update(ffmpeg_ready=ready, ffmpeg_notice=notice, seconds=round(time.monotonic() - began, 1),
                          environment_after=environment_facts(bootstrap))
            bootstrap.LOG.close()
        elif args.mode == "tools":
            import tkinter as tk
            from tkinter import messagebox

            import launcher
            from shared import config as shared_config
            from shared import output_paths, paths

            # Before any window: the copy's own settings file, and an output base inside this run's folder, read back from the
            # application's effective configuration. Refused before anything is built if either is not so.
            outputs = (args.out / "outputs").resolve()
            settings_file = Path(paths.SETTINGS_FILE).resolve()
            if not settings_file.is_relative_to(copy):
                raise SystemExit(f"refused: the settings file is {settings_file}, outside the extracted copy")
            shared_config.set_output_base(str(outputs))
            effective = Path(output_paths.resolve_output_base(shared_config.get_effective())).resolve()
            if effective != outputs:
                raise SystemExit(f"refused: the effective output base is {effective}, not {outputs}")
            from shared import subprocess_utils as sp

            reveals: list = []
            sp.reveal_in_file_manager = lambda path, *a, **k: reveals.append(str(path))
            os.startfile = lambda *a, **k: reveals.append(str(a[:1]))
            record.update(settings_file=str(settings_file), output_base=str(effective), reveals=reveals)
            errors, boxes = [], []
            for name in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel"):
                setattr(messagebox, name, lambda *a, _n=name, **k: boxes.append([_n, *map(str, a)]) or False)
            root = tk.Tk()
            root.report_callback_exception = lambda exc, val, tb: errors.append("".join(traceback.format_exception(exc, val, tb))[-600:])
            app = launcher.LauncherApp(root)
            root.update()
            offered = [spec.key for spec in app._available_tools()]
            visited = []
            for key in offered:
                app.select_tool(key)
                for _ in range(15):
                    root.update()
                    time.sleep(0.02)
                visited.append([key, app.current_key == key])
            record.update(offered=offered, visited=visited, errors=errors, message_boxes=boxes, title=root.title(),
                          geometry=root.winfo_geometry(), output_created=outputs.exists() and any(outputs.rglob("*")))
            root.destroy()
        record["uv_commands"] = runner.commands
        record["uv_refused"] = runner.refused
        record["consent_asked"] = consent.asked if consent is not None else None
        record["standing_consent_refused"] = consent.standing_refused if consent is not None else None
        record["acquisitions_refused"] = acquisition.refused if acquisition is not None else None
        record["events"] = events
        record["finished"] = True
    except SystemExit as exc:
        record["refused"] = str(exc)
    except BaseException:  # noqa: BLE001 - the record is the result
        record["error"] = traceback.format_exc()[-2500:]
    record["network_attempts"] = network_attempts
    record["total_seconds"] = round(time.monotonic() - began, 1)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(json.dumps(record, indent=1, default=str), encoding="utf-8")
    return 0 if record.get("finished") else 1


if __name__ == "__main__":
    import importlib.util as _guard_util  # v0.8.2 Phase 1A-1: never inside routine verification (helpers/routine_context.py)
    _guard_spec = _guard_util.spec_from_file_location("act_gate_routine_context", Path(__file__).resolve().parents[1] / "helpers" / "routine_context.py")
    _guard = _guard_util.module_from_spec(_guard_spec)
    _guard_spec.loader.exec_module(_guard)
    _guard.refuse_under_routine("qualification/fresh_copy.py", "install")
    raise SystemExit(main())
