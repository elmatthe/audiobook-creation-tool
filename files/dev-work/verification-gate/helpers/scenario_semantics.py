"""What an exact qualification scenario's evidence must *say*, judged from the retained facts (v0.8.2 Phase 9B-1S).

``runstore.exact_scenario_problems`` holds a PASS to its exact contract's structure: every check and child run by name, each
child ended cleanly with the result fields the contract lists, an identity of this scenario, platform, HEAD, tree and policy.
The independent Phase 9B-1F re-verification (finding 9B-1F-A1) showed that structure alone accepts records that contradict
themselves: a stop recorded as an independent exit beside published readiness and a process left running, a sample child
claiming success beside failed work, no output and a network attempt. A contract that names a semantic identity
(``"semantics"``) is therefore also judged here. Each required claim is derived again from the facts the scenario retained --
the children's own results, the runner's recorded observations (a check's ``facts``), the archive, the sample and source files
themselves -- and any contradiction refuses the PASS, whatever the check labels say.

The scenario runners judge with these same functions (``fresh_windows.py``, ``fresh_copy.py``, ``optional_engines.py``), so the
runner, the gate's first acceptance and the reader of sealed evidence apply one set of decisions.

Pure: standard library only, no application import, no process, no network. A validator reads only through the
:class:`Evidence` it is given (contained files the seal covers), and malformed facts are problems, never exceptions. Every check
present in a verdict must be judged by some rule here (:func:`validate`): a check no rule judges refuses the PASS, so this
module's coverage of the contract is part of what it proves.
"""

from __future__ import annotations

import hashlib
import io
import ntpath
import re
import tomllib
import zipfile

#: The semantic identities a contract may name (``pass_requires.exact.semantics``), one per scenario and version. The current
#: policy names the newest of each; an older one stays readable exactly as it was sealed (historical authenticity), and a
#: PASS sealed under it cannot qualify the current candidate (``runstore.qualification_eligibility``).
#: v0.8.2 Phase 9B-1T: ``fresh-windows/2`` also requires the stopped sync's ownership proved before it ran and its own Job
#: Object ended (Codex's 9B-1S B1); ``optional-engines/2`` also requires the observed assets to be exactly the candidate's own
#: production identities, against an expectation the gate derived and bound independently of the run (A1/C1).
#: v0.8.2 Phase 9B-1U (Codex's 9B-1T findings): ``fresh-windows/3`` also requires the operation job's evidence to be complete
#: and free of contradiction -- the termination without an error beside it, the lifetime accounting, a checked release and
#: no unresolved cleanup (:func:`operation_job_problems`). The ``/2`` rules are unchanged and judge ``/2`` records as they
#: were sealed. ``optional-engines/3`` also requires the expectation to be complete (:func:`expectation_content_problems`)
#: and proved to come from the candidate's exact committed source alone (:func:`derivation_problems`), before the scenario
#: starts and whenever its record is read (:data:`PROVED_EXPECTATIONS`).
FRESH_WINDOWS_1 = "fresh-windows/1"
OPTIONAL_ENGINES_1 = "optional-engines/1"
FRESH_WINDOWS_2 = "fresh-windows/2"
OPTIONAL_ENGINES_2 = "optional-engines/2"
FRESH_WINDOWS_3 = "fresh-windows/3"
OPTIONAL_ENGINES_3 = "optional-engines/3"
FRESH_WINDOWS = "fresh-windows/4"
OPTIONAL_ENGINES = "optional-engines/4"

_SHA256 = re.compile(r"[0-9a-f]{64}")
_MISSING = object()


# --------------------------------------------------------------------------- small typed readers
def _is_int(value) -> bool:
    return type(value) is int


def _is_number(value) -> bool:
    return type(value) in (int, float)


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha(value) -> bool:
    return isinstance(value, str) and bool(_SHA256.fullmatch(value))


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _field(record, dotted: str):
    value = record
    for key in dotted.split("."):
        if not isinstance(value, dict) or key not in value:
            return _MISSING
        value = value[key]
    return value


# --------------------------------------------------------------------------- Windows paths, judged lexically
def _norm(path) -> str | None:
    if not isinstance(path, str) or not path.strip():
        return None
    return ntpath.normcase(ntpath.normpath(path))


def same_path(first, second) -> bool:
    """Two recorded paths name the same place (Windows rules: case and separators do not matter)."""
    a, b = _norm(first), _norm(second)
    return a is not None and a == b


def inside(path, folder) -> bool:
    """*path* lies strictly inside *folder* (lexically: retained evidence is judged where it was written, not followed)."""
    a, b = _norm(path), _norm(folder)
    return a is not None and b is not None and a.startswith(b.rstrip("\\") + "\\")


def venv_python(copy) -> str:
    return ntpath.join(str(copy), ".venv", "Scripts", "python.exe")


def managed_root(copy) -> str:
    """Where a copy's managed interpreters live (``app_python.managed``: ``files\\runtime-data\\uv\\python\\<build>``)."""
    return ntpath.join(str(copy), "files", "runtime-data", "uv", "python")


# --------------------------------------------------------------------------- the environment a setup left, and the route
#: The states a setup can leave the environment in (:func:`classify_environment`).
ENVIRONMENT_STATES = ("absent", "nonrunnable", "missing-packages", "unproved-files", "ready")
#: Every state but ``ready``: what a stopped or failed setup may leave.
UNFINISHED = ENVIRONMENT_STATES[:-1]
#: What Setup_and_Run-audiobook-creation-tool.bat does next (:func:`launcher_route`).
ROUTES = ("first-run", "repair", "launch-only")


def classify_environment(facts: dict) -> str:
    """The environment a setup left, from what was observed of it: ``absent`` (no ``.venv``), ``nonrunnable`` (its interpreter
    is missing or does not run with ``ssl``), ``missing-packages`` (it runs, the required packages are not all there),
    ``unproved-files`` (the packages are there, the receipt, its currency or the import proof is not), or ``ready`` (all of
    it). File presence alone, or imports that happen to work, are never ``ready``."""
    if not facts.get("venv"):
        return "absent"
    if not facts.get("python") or facts.get("runs") is not True:
        return "nonrunnable"
    if facts.get("modules_present") is not True:
        return "missing-packages"
    readiness = facts.get("readiness") if isinstance(facts.get("readiness"), dict) else {}
    proved = all(readiness.get(key) is True for key in ("receipt", "current", "import_proof"))
    return "ready" if proved else "unproved-files"


def launcher_route(python_exists: bool, venv_check) -> str:
    """What ``Setup_and_Run-audiobook-creation-tool.bat`` does next, from its own two inputs: no ``.venv\\Scripts\\python.exe``
    is a first run (stage 0, then ``bootstrap.py``); a ``--venv-check`` that does not answer 0 -- the interpreter failing to
    start included -- is a repair (``--repair-venv`` on the app's own Python); 0 is the launch path (``--launch-only``).

    The launch path's own hand-back to a repair (exit 3, the batch file's ``needsrepair``) is decided at its start by the same
    production functions ``--venv-check`` asks (``unfinished_replacement``, ``assess_venv_health``), so an environment whose
    check answers 0 is not handed back there; one that would be is routed to the repair here already."""
    if not python_exists:
        return "first-run"
    return "launch-only" if venv_check == 0 else "repair"


def environment_problems(environment, *, unfinished: bool | None = None) -> list[str]:
    """Why a recorded environment reading contradicts itself: its state and route are derived again from its own facts
    (:func:`classify_environment`, :func:`launcher_route`). *unfinished* True requires a state other than ``ready``; False
    requires ``ready``."""
    if not isinstance(environment, dict):
        return ["no record of the environment's state"]
    problems = []
    for key in ("venv", "python", "runs", "modules_present"):
        if type(environment.get(key)) is not bool:
            problems.append(f"the environment reading has no {key} observation")
    state, route = environment.get("state"), environment.get("route")
    if state not in ENVIRONMENT_STATES:
        problems.append(f"the recorded state {state!r} is not one of {ENVIRONMENT_STATES}")
    elif classify_environment(environment) != state:
        problems.append(f"the recorded state {state!r} is not what its own facts make it ({classify_environment(environment)!r})")
    derived = launcher_route(bool(environment.get("python")), environment.get("venv_check"))
    if route != derived:
        problems.append(f"the recorded route {route!r} is not the launcher's for its own facts ({derived!r})")
    if environment.get("python") and not (_is_int(environment.get("venv_check")) or isinstance(environment.get("venv_check"), str)):
        problems.append("an interpreter is there but its --venv-check answer was not recorded")
    if unfinished is True and state == "ready":
        problems.append("the environment is ready although setup did not finish")
    if unfinished is False and state != "ready":
        problems.append(f"the environment is {state!r}, not ready")
    return problems


# --------------------------------------------------------------------------- readiness, owned trees, offline arms
def readiness_problems(readiness, *, expect_ready: bool, copy=None) -> list[str]:
    """Why what the copy published about its environment is not what it must be: nothing at all after a stopped or failed setup
    (no receipt, nothing current, no import proof, each observed); a current receipt and an import proof after a completed
    one, for the user profile, on an interpreter inside the copy."""
    if not isinstance(readiness, dict):
        return ["no record of the environment's readiness"]
    keys = ("receipt", "current", "import_proof")
    if not expect_ready:
        found = [key for key in keys if readiness.get(key) is True]
        missing = [key for key in keys if not isinstance(readiness.get(key), bool)]
        problems = [f"readiness was published although setup did not finish: {found}"] if found else []
        if missing:
            problems.append(f"no readiness observation for {missing}")
        return problems
    problems = [f"{key} is missing" for key in keys if readiness.get(key) is not True]
    if readiness.get("receipt_profile") != "user":
        problems.append(f"the receipt's profile is {readiness.get('receipt_profile')!r}, not the user profile")
    home = readiness.get("receipt_home")
    if copy is not None and (not isinstance(home, str) or not inside(ntpath.join(home, "python.exe"), str(copy))):
        problems.append(f"the receipt names an interpreter outside the copy: {home}")
    return problems


def tree_problems(tree) -> list[str]:
    """Why a job-owned child's record does not prove that nothing it started outlived it (``common.owned_tree``)."""
    if not isinstance(tree, dict):
        return ["no record of the child's owned process tree"]
    if tree.get("confirmed") is True and tree.get("left_running") == 0 and _is_int(tree.get("left_running")):
        return []
    if "left_running" not in tree:
        return [f"what the child left running is unknown: {tree.get('problem') or 'not read'}"]
    unresolved = "" if tree.get("ended_by_runner") else f"; their end is unresolved: {tree.get('problem') or 'not proved'}"
    return [f"{tree.get('left_running')} process(es) it started were still running when it ended{unresolved}"]


#: An offline arm's proxy settings (v0.8.2 Phase 9B-1F): a name under the reserved ``.invalid`` domain (RFC 2606), which never
#: resolves, instead of a loopback port another process could be listening on and forwarding from.
UNREACHABLE_PROXY = "http://act-offline-arm.invalid:9"


def offline_problems(result: dict) -> list[str]:
    """Why an offline arm's record does not show that nothing could reach the network from the copy's own code: no audited
    attempt, no uv command that could go online, every download question and every direct acquisition refused and recorded,
    setup's standing consent never taken, and no proxy setting that names a reachable host."""
    if not isinstance(result, dict):
        return ["no record of the step"]
    problems = []
    if result.get("offline") is not True:
        problems.append("the step was not run as an offline arm")
    authority = result.get("authority")
    if not isinstance(authority, dict):
        problems.append("no record of the proxy settings the step ran with")
    else:
        reachable = {key: value for key, value in authority.items()
                     if value and str(key).upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY") and value != UNREACHABLE_PROXY}
        if reachable:
            problems.append(f"a proxy that could be reached was set: {reachable}")
    if not isinstance(result.get("acquisitions_refused"), list):
        problems.append("no record of the direct acquisition routes refused")
    if not isinstance(result.get("standing_consent_refused"), list):
        problems.append("no record that setup's own download consent was withheld")
    attempts, refused = result.get("network_attempts"), result.get("uv_refused")
    if not isinstance(attempts, list):
        problems.append("no audit-hook record")
    elif attempts:
        problems.append(f"connections were attempted: {attempts[:3]}")
    if not isinstance(refused, list):
        problems.append("no record of refused uv commands")
    elif refused:
        problems.append(f"a uv command that could go online was asked for: {refused[:2]}")
    commands = result.get("uv_commands")
    if not isinstance(commands, list):
        problems.append("no record of the uv commands")
    elif any(not isinstance(entry, dict) or entry.get("offline") is not True for entry in commands):
        problems.append("a uv command ran without --offline")
    if not isinstance(result.get("consent_asked"), list):
        problems.append("no record of the download questions")
    events = result.get("events")
    if not isinstance(events, list):
        problems.append("no ordered record of what the step ran")
    elif any(isinstance(event, dict) and "consent" in event and event.get("answer") is not False for event in events):
        problems.append("a download question was answered other than No in an offline arm")
    return problems


# --------------------------------------------------------------------------- the interrupted base sync (finding 9B-1F-B1)
#: The exit code the production stop, when scoped to one observed operation, terminates that operation with through the
#: handle setup holds (``bootstrap.SCOPED_STOP_EXIT_CODE``: "ACTS"). Windows reports exactly the code ``TerminateProcess`` was
#: given, and ``TerminateProcess`` fails with ERROR_ACCESS_DENIED on a process that has already exited, so this code read from
#: the same handle, beside a termination the production stop reports it made, tells the requested stop from a process that
#: ended by itself. A code alone proves nothing (:func:`stop_outcome` requires every fact together).
STOP_EXIT_CODE = 0x41435453
#: ``GetLastError`` after ``TerminateProcess`` on a process that had already exited (documented).
ACCESS_DENIED = 5
#: What the production runner answers for a stopped setup (``bootstrap.PIP_STOPPED``).
PIP_STOPPED = -2
#: :func:`stop_outcome`'s one answer that proves the interruption; every other answer names why it is not proved.
TERMINATED = "terminated"
#: Outcomes that say the operation ended was not shown to be the one observed, or that no operation-bound stop was made.
IDENTITY_OUTCOMES = ("unobserved", "ownership-unknown", "changed-registration", "target-mismatch", "not-delivered",
                     "termination-not-requested", "unexpected-termination-code", "ownership-unproved")


def _owned_operation(stop: dict, production: dict) -> bool:
    """v0.8.2 Phase 9B-1T (``fresh-windows/2``): the stopped sync was launched owned before it executed -- its own Job
    Object refused breakaway, it was created suspended, assigned and proved a member, then resumed (the runner's
    ``operation_job``) -- and the production stop found that very job holding it (``production.operation``)."""
    launched = stop.get("operation_job") if isinstance(stop.get("operation_job"), dict) else {}
    found = production.get("operation") if isinstance(production.get("operation"), dict) else {}
    return (all(launched.get(key) is True for key in ("owned_before_execution", "created_suspended", "assigned", "member"))
            and launched.get("breakaway_allowed") is False and found.get("owned") is True and found.get("member") is True)


#: The most an operation job may have held (``ever``) for its record to be read as a real accounting (the sync, its
#: interpreter, their console host and a handful of helpers; a count beyond this is not a reading of that job).
OPERATION_JOB_EVER_MAX = 4096
#: How far past its own recorded bound a settle may be read (the last poll's own time).
SETTLE_TOLERANCE_S = 1.0


def operation_job_problems(stop, *, complete: bool = True, exclusive: bool = True) -> list[str]:
    """What ending the operation's own Job Object must show, apart from the interruption's attribution
    (:func:`stop_outcome`) and from the end-of-step qualification job (:func:`tree_problems`): the production stop terminated
    that job, nothing was active in it once the runner had returned (its own accounting, within the recorded settle), and
    the job was released. Zero active members is the job's own count, not a claim that every resource was released.

    *complete* (``fresh-windows/3``, v0.8.2 Phase 9B-1U, Codex's 9B-1T B1; the default) also refuses evidence that is
    incomplete or contradicts itself, each claim judged on its own facts: a termination reported beside an error of its own;
    an accounting without its lifetime count (``ever``, at least the operation itself, never below ``active``) or its settle
    time inside its recorded bound, or with a problem beside its numbers; a release that was not checked against the kernel's
    own answer, failed, or is contradicted by a ``close_error``; and any unresolved cleanup. ``fresh-windows/2`` records are
    judged without it, as they were sealed. Interruption attribution, this job's termination, its accounting, the outer
    qualification job's accounting, the handle's release, the release of every resource and scratch cleanup stay separate
    claims: none is read as another."""
    stop = stop if isinstance(stop, dict) else {}
    production = stop.get("production") if isinstance(stop.get("production"), dict) else {}
    found = production.get("operation") if isinstance(production.get("operation"), dict) else {}
    problems = []
    if found.get("job_terminated") is not True:
        problems.append(f"the operation's own Job Object was not terminated: {found.get('job_error', found.get('why'))!r}")
    elif complete and found.get("job_error") is not None:
        problems.append(f"the operation's own Job Object is recorded terminated beside a termination error "
                        f"{found.get('job_error')!r}: the record contradicts itself")
    launched = stop.get("operation_job") if isinstance(stop.get("operation_job"), dict) else {}
    after = launched.get("after") if isinstance(launched.get("after"), dict) else {}
    if "problem" in after or not after:
        problems.append(f"the operation's own Job Object: {after.get('problem', 'no reading after the stop')}")
    elif not _is_int(after.get("active")) or after["active"] != 0:
        problems.append(f"the operation's own Job Object still counted {after.get('active')!r} active process(es) "
                        f"{after.get('settled_s')!r} s after the runner returned")
    elif complete:
        problems += _accounting_problems(after)
    if launched.get("closed") is not True:
        problems.append(f"the operation's own Job Object was not released: {launched.get('close_error', 'no record')}")
    elif complete:
        problems += _release_problems(launched)
        if exclusive and isinstance(launched.get("release"), dict):
            release = launched["release"]
            if "handle" in release or "error" not in release:
                problems.append("a successful release cannot retain its handle and must explicitly record its error result")
    if complete:
        if exclusive and ({"refusal_cleanup", "problem"} & launched.keys() or launched.get("not_started") is True):
            problems.append("an operation reported stopped cannot also record a refused launch")
        unresolved = launched.get("unresolved")
        if not isinstance(unresolved, list):
            problems.append(f"the operation's own Job Object: no record of what cleanup is unresolved ({unresolved!r})")
        elif unresolved:
            problems.append(f"the operation's own Job Object left cleanup unresolved: {unresolved[:3]}")
    return problems


def _accounting_problems(after: dict) -> list[str]:
    """``fresh-windows/3``: an accounting of zero active processes is evidence only beside its lifetime count and its settle
    time inside the bound it was read within."""
    problems = []
    ever, settled, bound = after.get("ever"), after.get("settled_s"), after.get("bound_s")
    if not _is_int(ever) or not 1 <= ever <= OPERATION_JOB_EVER_MAX:
        problems.append(f"the operation's own Job Object's accounting has no lifetime count it could hold ({ever!r}): "
                        "zero active is unproved without it")
    if not _is_number(bound) or bound <= 0:
        problems.append(f"the operation's own Job Object's accounting names no settle bound ({bound!r})")
    elif not _is_number(settled) or not 0 <= settled <= bound + SETTLE_TOLERANCE_S:
        problems.append(f"the operation's own Job Object's accounting was read after {settled!r} s, outside its "
                        f"{bound!r} s bound")
    return problems


def _release_problems(launched: dict) -> list[str]:
    """``fresh-windows/3``: a released job is one whose ``CloseHandle`` answer was read and was success, with no error
    recorded beside it."""
    release = launched.get("release") if isinstance(launched.get("release"), dict) else None
    if release is None:
        return ["the operation's own Job Object's release was not checked against the kernel's answer"]
    problems = []
    if release.get("checked") is not True or release.get("ok") is not True or release.get("error") is not None:
        problems.append(f"the operation's own Job Object's release is not a checked success: {release}")
    if "close_error" in launched:
        problems.append(f"the operation's own Job Object is recorded released beside a release error "
                        f"{launched['close_error']!r}: the record contradicts itself")
    return problems


def _identity_complete(value) -> bool:
    return (isinstance(value, dict) and _is_int(value.get("pid")) and value["pid"] > 0
            and _is_int(value.get("created")) and value["created"] > 0)


def stop_outcome(stop, *, owned: bool = True) -> str:
    """What the stop of the observed base sync established, from the record alone (v0.8.2 Phase 9B-1S). Every fact must hold
    together for :data:`TERMINATED`.

    *owned* (``fresh-windows/2``, v0.8.2 Phase 9B-1T, the default): the stopped operation's ownership must also have been
    established before it ran and found by the production stop (:func:`_owned_operation`) -- else ``ownership-unproved``.
    ``fresh-windows/1`` records are judged without it, as they were sealed:

    * the operation was observed registered and running, under a complete identity (process id AND creation time) read
      through the handle setup holds, the same before and after, and the one setup registered (``owned_by_setup``, the
      recorded id) -- else ``unobserved``, ``ownership-unknown`` or ``ended-before-stop``;
    * the production stop was asked for that operation and found exactly it registered and running, by the same process id
      -- else ``not-delivered``, ``changed-registration``, ``target-mismatch`` or ``exited-independently``;
    * production made an operation-bound termination with :data:`STOP_EXIT_CODE` -- else ``termination-not-requested`` or
      ``unexpected-termination-code``;
    * the termination succeeded and the exit status read from the held handle is that code -- else
      ``termination-unconfirmed`` (no status), ``exited-independently`` or ``completed`` (Windows refused the termination
      because the process had already exited, with its own code), ``termination-failed``, or ``attribution-unresolved`` (the
      termination was reported made but the handle reports another code: the OS record cannot separate the outcomes);
    * setup's runner answered :data:`PIP_STOPPED` -- else ``not-reported-stopped``.

    A stop latch or a ``PIP_STOPPED`` answer alone never establishes an interruption."""
    if not isinstance(stop, dict) or stop.get("observed") is not True:
        return "unobserved"
    seen = stop.get("identity")
    if not _identity_complete(seen) or stop.get("owned_by_setup") is not True or stop.get("pid") != seen["pid"]:
        return "ownership-unknown"
    if stop.get("running_when_seen") is not True:
        return "ended-before-stop"
    production = stop.get("production") if isinstance(stop.get("production"), dict) else {}
    if stop.get("requested") is not True or "error" in production or production.get("registered") is not True:
        return "not-delivered"
    if production.get("same") is not True:
        return "changed-registration"
    if production.get("pid") != seen["pid"]:
        return "target-mismatch"
    if production.get("running") is not True:
        return "exited-independently"
    if owned and not _owned_operation(stop, production):
        return "ownership-unproved"
    if stop.get("production_said_running") is not True:
        return "not-delivered"
    termination = production.get("termination")
    if not isinstance(termination, dict) or termination.get("requested") is not True:
        return "termination-not-requested"
    if not _is_int(termination.get("exit_code")) or termination["exit_code"] != STOP_EXIT_CODE:
        return "unexpected-termination-code"
    if stop.get("identity_after") != seen:
        return "ownership-unknown"
    code = stop.get("exit_code")
    if not _is_int(code):
        return "termination-unconfirmed"
    if termination.get("ok") is not True:
        if termination.get("error") == ACCESS_DENIED and code != STOP_EXIT_CODE:
            return "completed" if code == 0 else "exited-independently"
        return "termination-failed"
    if type(termination.get("error")) is not int or termination["error"] != 0:
        return "termination-failed"
    if code != STOP_EXIT_CODE:
        return "attribution-unresolved"
    if not all(_is_int(stop.get(key)) and stop[key] == PIP_STOPPED for key in ("runner_stopped_code", "runner_answered")):
        return "not-reported-stopped"
    return TERMINATED


def stop_problems(result: dict, copy, uv_exe, tree=None, *, owned: bool = True,
                  complete: bool = True, exclusive: bool = True) -> dict[str, list[str]]:
    """What the B-stop record must show, check by check (an empty list passes): the stop's outcome (:func:`stop_outcome`,
    derived again here, never read from the record's own ``outcome``) is :data:`TERMINATED` for the copy's base sync; setup
    ended as stopped and said so promptly; nothing it started outlived it, which the job proves (*tree*); and no readiness was
    published. Under *owned* (``fresh-windows/2``) the operation's own Job Object must also have been ended
    (:func:`operation_job_problems`, judged with the interruption); under *complete* (``fresh-windows/3``, v0.8.2 Phase
    9B-1U) that evidence must also be complete and free of contradiction."""
    result = result if isinstance(result, dict) else {}
    stop = result.get("stop")
    identity, interrupted = [], []
    if not isinstance(stop, dict) or not stop:
        identity.append("no record of the stop")
        stop = {}
    intended = stop.get("intended") if isinstance(stop.get("intended"), dict) else {}
    outcome = stop_outcome(stop, owned=owned)
    if not stop.get("observed"):
        identity.append("the copy's base uv sync was never seen running" + (" before the bound ran out" if stop.get("timed_out") else ""))
    if (intended.get("subcommand") != "sync" or intended.get("offline") is not True or intended.get("base_sync") is not True
            or not same_path(intended.get("program_path"), str(uv_exe)) or not same_path(intended.get("project"), str(copy))
            or not same_path(intended.get("environment"), ntpath.join(str(copy), ".venv"))
            or not inside(str(uv_exe), str(copy))):
        identity.append(f"the command stopped is not the copy's base sync: {intended}")
    if stop and stop.get("outcome") != outcome:
        identity.append(f"the record names the outcome {stop.get('outcome')!r}, its own facts make it {outcome!r}")
    if outcome in IDENTITY_OUTCOMES:
        identity.append(f"the stop is not proved to be of the sync that was seen: {outcome} "
                        f"(seen {stop.get('identity')}, production found {stop.get('production')})")
    elif outcome != TERMINATED:
        interrupted.append(f"the stop did not end the sync it was asked for: {outcome} "
                           f"(production {stop.get('production')}, exit {stop.get('exit_code')!r})")
    if owned and stop and outcome not in IDENTITY_OUTCOMES:
        interrupted += operation_job_problems(stop, complete=complete, exclusive=exclusive)
    if stop.get("watcher_finished") is not True:
        interrupted.append("the stop's own watcher did not finish")
    message = result.get("stopped_message")
    if result.get("ok") is not False or not _text(message) or result.get("final") != message:
        interrupted.append(f"setup did not end as stopped: {str(result.get('final'))[:120]}")
    elif not (_is_number(result.get("seconds")) and _is_number(stop.get("asked_at"))):
        interrupted.append("when setup ended after the stop was not recorded")
    elif result["seconds"] - stop["asked_at"] > 20:
        interrupted.append(f"setup ended {result['seconds'] - stop['asked_at']:.1f} s after the stop")
    readiness = readiness_problems(result.get("readiness"), expect_ready=False)
    environment = result.get("environment")
    if isinstance(environment, dict) and environment.get("state") == "ready":
        readiness.append("the environment the stopped setup left reads as ready")
    return {"identity": identity, "interrupted": interrupted, "retired": tree_problems(tree), "readiness": readiness}


# --------------------------------------------------------------------------- Scenario C's intended failure (finding 9B-1F-B3)
#: What uv prints (lower-cased) when an offline run needed a file its cache does not hold: production's own interpretation
#: (``uv_runner.OFFLINE_MISSING_MARKERS``; a routine test holds the two equal).
OFFLINE_MISSING_MARKERS = ("network connectivity is disabled", "wasn't found in the cache", "not found in the cache")
BASE_CACHE_MISS_QUESTION = ("Some of the app's Python packages are not kept on this computer yet, "
                            "so they cannot be installed offline.")
WINDOWS_UV = r"files\runtime-data\uv\uv.exe"


def cache_miss_problems(result: dict) -> list[str]:
    """Why Scenario C's offline setup did not show the intended failure (v0.8.2 Phase 9B-1S), from its ordered events:

    * the events carry their order (``seq`` 0, 1, 2, ...);
    * no base sync without ``--offline`` was started or asked for anywhere in the step;
    * the first offline base sync of the copy failed with an exit status of uv's own (a positive code: not ``-1``, never
      started, nor :data:`PIP_STOPPED`), and production recognized a package-cache miss in THAT command's own output
      (``cache_miss``: the marker of :data:`OFFLINE_MISSING_MARKERS` it matched and the line it matched in);
    * the very next event is the download question that cache miss leads production to ask (``after_uv`` names that sync),
      refused; no download was agreed to and no other base sync followed;
    * setup ended failed, said so, published no readiness, and left an unfinished environment.

    A safe refusal earlier than the base sync is not a product defect, but it is not this experiment: it is named as such."""
    if not isinstance(result, dict):
        return ["no record of what setup ran"]
    events = result.get("events")
    if not isinstance(events, list) or not all(isinstance(event, dict) for event in events):
        return ["no record of what setup ran"]
    problems = []
    if [event.get("seq") for event in events] != list(range(len(events))):
        problems.append("the events do not carry their order (seq 0, 1, 2, ...): their sequence cannot be judged")
    commands = [(index, event["uv"]) for index, event in enumerate(events) if isinstance(event.get("uv"), dict)]
    if [command for _index, command in commands] != result.get("uv_commands"):
        problems.append("the ordered events disagree with the recorded uv commands")
    syncs = [(index, command) for index, command in commands if command.get("base_sync") is True]
    if any(command.get("offline") is not True for _index, command in commands
           if command.get("subcommand") == "sync" or command.get("base_sync") is True):
        problems.append("a base sync that could go online was started or asked for in the offline arm")
    offline = [(index, sync) for index, sync in syncs if sync.get("offline") is True]
    if not offline:
        steps = _list(result.get("steps"))
        return problems + [f"setup never reached its base package sync (a safe early refusal, not the intended package-cache "
                           f"miss): stopped after {steps[-1][:2] if steps and isinstance(steps[-1], list) else 'no step'}: "
                           f"{str(result.get('final'))[:160]}"]
    first, sync = offline[0]
    copy = result.get("copy")
    if (not _text(copy) or sync.get("subcommand") != "sync"
            or not same_path(sync.get("program_path"), ntpath.join(copy, WINDOWS_UV))
            or not same_path(sync.get("project"), copy)
            or not same_path(sync.get("environment"), ntpath.join(copy, ".venv"))
            or sync.get("refused") is True):
        problems.append("the command credited with the cache miss is not the copy's base sync")
    answer = sync.get("answer")
    if not _is_int(answer) or answer <= 0:
        problems.append(f"the offline base sync did not fail with an exit status of uv's own (it answered {answer!r})")
    diagnosis = sync.get("cache_miss") if isinstance(sync.get("cache_miss"), dict) else {}
    marker, line = diagnosis.get("marker"), diagnosis.get("line")
    if (diagnosis.get("recognized") is not True or marker not in OFFLINE_MISSING_MARKERS or not isinstance(line, str)
            or marker not in line.lower()):
        problems.append(f"production did not recognize a package-cache miss in that sync's own output: {diagnosis or 'not recorded'}")
    following = events[first + 1] if first + 1 < len(events) else {}
    if (following.get("consent") != BASE_CACHE_MISS_QUESTION or following.get("after_uv") != events[first].get("seq")
            or following.get("answer") is not False):
        problems.append("the download question production asks after a package-cache miss did not follow that sync directly, "
                        f"refused: {following or 'nothing followed it'}")
    if len(offline) > 1:
        problems.append(f"setup ran {len(offline)} base syncs; only the one that failed for want of the cache is this experiment")
    if any(index > first and command.get("subcommand") == "sync" for index, command in commands):
        problems.append("another sync followed the intended offline failure")
    if any("consent" in event and event.get("answer") is not False for event in events):
        problems.append("a download was agreed to in the offline arm")
    if result.get("ok") is not False:
        problems.append("setup did not end failed")
    if not _text(result.get("final")):
        problems.append("setup did not say why it failed")
    problems += readiness_problems(result.get("readiness"), expect_ready=False)
    state = (result.get("environment") or {}).get("state") if isinstance(result.get("environment"), dict) else None
    if state not in UNFINISHED:
        problems.append(f"the environment setup left is {state!r}, not an unfinished one")
    return problems


def next_start_problems(result: dict, *, recovered: bool) -> list[str]:
    """Why a next start (``fresh_copy --mode next-start``) contradicts the state it found (v0.8.2 Phase 9B-1S, finding B3).

    The route is the launcher's for the environment the child read before acting (:func:`environment_problems`), and the
    reading before is judged by its state, not by package presence: ``unproved-files`` holds importable packages and still is
    no finished installation, so ``modules_present`` must agree with the classified state (present only for
    ``unproved-files``), and missing readiness is judged separately (nothing published). Offline (*recovered* False) the start
    must refuse, say so, record nothing as installed and leave an unfinished state; with the network back (*recovered* True)
    it must reconcile, every package present and imports proved, and leave a ``ready`` environment."""
    if not isinstance(result, dict):
        return ["no record of the next start"]
    problems = []
    before_env = result.get("environment_before")
    problems += [f"before: {p}" for p in environment_problems(before_env, unfinished=True)]
    before_env = _dict(before_env)
    route = result.get("route")
    if route not in ROUTES or route != before_env.get("route"):
        problems.append(f"the child followed route {route!r}, the environment it read routes to {before_env.get('route')!r}")
    if result.get("runs_on_the_copys_environment") is not (route == "launch-only"):
        problems.append("the launch path runs on the environment's own Python and a first run or a repair on the app's own: "
                        f"route {route!r}, ran on the environment's own Python {result.get('runs_on_the_copys_environment')!r}")
    before = _dict(result.get("before"))
    state = before_env.get("state")
    if before.get("requirements_current") is not False:
        problems.append("the next start took the failed setup's environment for a current one")
    if type(before.get("modules_present")) is not bool or before.get("modules_present") is not (state == "unproved-files"):
        problems.append(f"packages present {before.get('modules_present')!r} contradicts the classified state {state!r}")
    problems += [f"before: {p}" for p in readiness_problems(before.get("readiness"), expect_ready=False)]
    after = _dict(result.get("after"))
    after_env = result.get("environment_after")
    if not recovered:
        if result.get("reconciled") is not False:
            problems.append("offline the next start reported the installation finished")
        if not _text(result.get("message")):
            problems.append("offline the next start did not say why it could not finish")
        if after.get("requirements_current") is not False:
            problems.append("offline the next start recorded the environment as current")
        problems += [f"after: {p}" for p in readiness_problems(after.get("readiness"), expect_ready=False)]
        problems += [f"after: {p}" for p in environment_problems(after_env, unfinished=True)]
        if result.get("ffmpeg_ready") is not False or not _text(result.get("ffmpeg_notice")):
            problems.append("offline FFmpeg was not said to be unavailable, with the reason")
    else:
        if result.get("reconciled") is not True:
            problems.append("with the network back the next start did not finish the installation")
        if after.get("requirements_current") is not True or after.get("modules_present") is not True:
            problems.append(f"after recovery the environment is not current with every package present: {after}")
        proof = result.get("imports_proved")
        if not isinstance(proof, list) or not proof or proof[0] is not True:
            problems.append(f"after recovery the imports were not proved: {proof!r}")
        problems += [f"after: {p}" for p in environment_problems(after_env, unfinished=False)]
        if result.get("ffmpeg_ready") is not True:
            problems.append("after recovery FFmpeg is not ready")
    return problems


# --------------------------------------------------------------------------- the published narration (optional-engines)
def length_problem(characters, seconds) -> str:
    """Its length is what its text takes to read: between 5 and 30 characters a second."""
    if not _is_int(characters) or characters <= 0 or not _is_number(seconds):
        return f"no length to judge ({seconds!r} s for {characters!r} characters)"
    return "" if characters / 30 <= seconds <= characters / 5 else f"{seconds} s for {characters} characters"


def speech_problem(audio: dict) -> str:
    """Speech throughout: at least 40% voiced, louder than -45 dBFS overall, no inner silence longer than 3.5 s."""
    voiced, rms, gap = audio.get("voiced_fraction"), audio.get("rms_dbfs"), audio.get("longest_inner_silence_s")
    if not all(_is_number(value) for value in (voiced, rms, gap)):
        return f"the speech measurements are missing: {voiced!r}, {rms!r}, {gap!r}"
    return "" if voiced >= 0.4 and rms > -45 and gap <= 3.5 else f"voiced {voiced}, {rms} dBFS, longest silence {gap} s"


def ending_problem(audio: dict) -> str:
    """It starts promptly and ends as a narration ends: leading silence at most 2 s, trailing at most 2.5 s, last frame quiet."""
    lead, tail, last = audio.get("leading_silence_s"), audio.get("trailing_silence_s"), audio.get("last_frame_dbfs")
    if not all(_is_number(value) for value in (lead, tail, last)):
        return f"the start and end measurements are missing: {lead!r}, {tail!r}, {last!r}"
    return "" if lead <= 2.0 and tail <= 2.5 and last <= -30 else f"leading {lead} s, trailing {tail} s, last frame {last} dBFS"


_PIECES = re.compile(r"\d+\s*/\s*(\d+)|(\d+) (?:chunk|segment)")


def pieces(chunk_lines) -> int:
    """The largest piece count the panel's log names (``3/5``, ``4 chunks``)."""
    return max((int(number) for line in _list(chunk_lines) if isinstance(line, str) for found in _PIECES.findall(line)
                for number in found if number), default=0)


def one_worker(worker_lines) -> bool:
    """The panel's log says one worker was used."""
    return any(isinstance(line, str) and re.search(r"\b1\b", line) for line in _list(worker_lines))


_REFUSED_MESSAGES = ("install-dialog", "showerror", "askyesno")


def downloaded_problem(result: dict) -> str:
    """Nothing was downloaded, asked for or installed: no audited connection, no install dialog, error or question."""
    attempts, messages = result.get("network_attempts"), result.get("messages")
    if not isinstance(attempts, list) or not isinstance(messages, list):
        return "no record of connections or messages"
    asked = [m for m in messages if isinstance(m, list) and m and m[0] in _REFUSED_MESSAGES]
    return "" if not attempts and not asked else f"network {attempts[:3]}, messages {asked[:3]}"


def slug(voice: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", voice).strip("-")


def run_label(engine: str, voice: str) -> str:
    """A sample child's label (``optional_engines.body``)."""
    return f"{engine}-{slug(voice).lower()}"


def sample_name(engine: str, voice: str) -> str:
    """Where the runner keeps a sample for listening, below the scenario's folder (``optional_engines.judge``)."""
    return f"samples/{engine}--{slug(voice)}.mp3"


# =========================================================================== the validators
class Evidence:
    """What a semantic validator may read of one scenario: its parsed identity, child records and verdict checks, and
    ``read_json`` / ``read_bytes`` of other files below the scenario's folder -- contained, unlinked and, for retained
    evidence, covered by the seal (``runstore`` supplies both readers). Each reader returns ``(value, why)`` with ``value``
    ``None`` when it cannot be read."""

    def __init__(self, *, identity: dict, runs: list, results: dict, checks: list, read_json, read_bytes,
                 expectation=None) -> None:
        #: v0.8.2 Phase 9B-1T: the candidate's own expected assets, already proved bound to this run by the caller
        #: (``runstore.expectation_problems``), or ``None`` when there is none.
        self.expectation = expectation if isinstance(expectation, dict) else None
        self.identity = identity if isinstance(identity, dict) else {}
        self.runs = {run["label"]: run for run in runs if isinstance(run, dict) and isinstance(run.get("label"), str)}
        self.results = results if isinstance(results, dict) else {}
        self.checks = [check for check in checks if isinstance(check, dict)] if isinstance(checks, list) else []
        self.read_json = read_json
        self.read_bytes = read_bytes

    def facts(self, name: str) -> dict:
        """The runner's own recorded observations beside the named check (``Scenario.check(..., **facts)``)."""
        found = [check for check in self.checks if check.get("name") == name]
        return found[0] if len(found) == 1 else {}

    def result(self, label: str) -> dict:
        return _dict(self.results.get(label))


class _Judge:
    def __init__(self, evidence: Evidence, semantics: str = "") -> None:
        self.evidence = evidence
        self.semantics = semantics  # the semantic identity being applied (a rule shared by two versions reads it)
        self.problems: list[str] = []
        self.judged: set[str] = set()

    def claim(self, names, problems, tag: str) -> None:
        """*names* (check names) are judged by these *problems*, reported under *tag*."""
        self.judged.update([names] if isinstance(names, str) else names)
        self.problems += [f"{tag}: {problem}" for problem in problems]

    def note(self, problems, tag: str) -> None:
        self.problems += [f"{tag}: {problem}" for problem in problems]


def validate(semantics, evidence: Evidence) -> list[str]:
    """Why the evidence does not bear out its scenario's claims under the semantic contract *semantics*; ``[]`` when it does.
    An unknown identity, a rule that cannot read malformed facts, and a verdict check no rule judges are problems too."""
    rules = _RULES.get(semantics) if isinstance(semantics, str) else None
    if rules is None:
        return [f"the contract names the semantic contract {semantics!r}, which this validator does not know"]
    judge = _Judge(evidence, semantics)
    for rule in rules:
        try:
            rule(judge)
        except Exception as exc:  # noqa: BLE001 - malformed facts are a controlled diagnostic, never a PASS
            judge.problems.append(f"{rule.__name__}: the facts could not be read ({type(exc).__name__}: {str(exc)[:120]})")
    named = [check.get("name") for check in evidence.checks if isinstance(check.get("name"), str)]
    unjudged = [name for name in named if name not in judge.judged]
    if unjudged:
        judge.problems.append(f"no semantic rule judges these checks, so their claims are unproved: {unjudged[:8]}")
    return judge.problems


# --------------------------------------------------------------------------- fresh-windows
#: The Windows engines the base setup must leave absent (the engine registry's engine placement on win32; a test holds them).
WINDOWS_ENGINES = ("kokoro", "chatterbox", "qwen3", "omnivoice")
#: Every Windows backend whose voices the app lists (the registry's win32 entries; a test holds them).
WINDOWS_BACKENDS = ("edge", "kokoro", "chatterbox", "qwen3", "omnivoice")
BAT = "Setup_and_Run-audiobook-creation-tool.bat"
MAC_LAUNCHER = "Setup_and_Run-audiobook-creation-tool.command"
ROOT_FILES = ("README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock")
REFERENCE_ROOT = "files/Cloned-Voice-Uploads/"
RECORDINGS_PER_ENGINE = 6
#: The labels of the fresh-windows children, by the copy they act on.
_FW_COPY = {"A-install": "A", "A-status": "A", "A-tools": "A", "A-repair": "A", "B-stop": "B", "B-install": "B",
            "C-offline": "C", "C-next-start-offline": "C", "C-tools": "C", "C-next-start-online": "C", "C-status": "C"}
_VENV_MODES = ("status", "tools")


def _fw_copies(identity: dict) -> dict:
    scratch = identity.get("scratch")
    if not _text(scratch):
        return {}
    return {letter: ntpath.join(scratch, letter, "Audiobook Creation Tool") for letter in "ABC"}


def _fw_authority(j: _Judge) -> None:
    identity = j.evidence.identity
    problems = []
    if identity.get("elevated") is not False:
        problems.append(f"the run's elevation is {identity.get('elevated')!r}, not False")
    if identity.get("network") != "online-setup":
        problems.append(f"the run's network grant is {identity.get('network')!r}, not online-setup")
    if not _text(identity.get("scratch")):
        problems.append("the run names no scratch folder for its copies")
    j.claim("this run is not elevated: setup needs no administrator rights", problems, "identity")


def _fw_package(j: _Judge) -> None:
    """The archive's three independent descriptions agree -- ``identity.json``, ``package/package.json`` and the package
    check's own facts -- and the archive's retained bytes bear out its size, member count, version, developer mode, recordings,
    launchers and projects."""
    ev = j.evidence
    archive = _dict(ev.identity.get("archive"))
    keys = ("archive", "sha256", "bytes", "members", "commit", "tree", "version", "toolchain", "candidate_binding")
    problems = []
    package, why = ev.read_json("package/package.json")
    if not isinstance(package, dict):
        problems.append(f"package/package.json: {why or 'not an object'}")
    elif {key: package.get(key, _MISSING) for key in keys} != {key: archive.get(key, _MISSING) for key in keys} or set(package) != set(archive):
        problems.append(f"package/package.json disagrees with identity.json's archive: "
                        f"{sorted(key for key in set(package) | set(archive) if package.get(key) != archive.get(key))}")
    built = ev.facts("package: every member is the commit's own file, nothing else is inside and nothing that ships is missing")
    if any(built.get(key, _MISSING) != archive.get(key, _MISSING) for key in keys[:-1]):
        problems.append("the package check's own facts disagree with identity.json's archive")
    if not _text(archive.get("version")):
        problems.append("the archive's version is not recorded")
    members: dict = {}
    name = archive.get("archive")
    data, why = ev.read_bytes(f"package/{name}") if isinstance(name, str) else (None, "no archive named")
    if data is None:
        problems.append(f"the archive itself: {why}")
    else:
        if archive.get("bytes") != len(data):
            problems.append(f"the archive has {len(data)} bytes, its record says {archive.get('bytes')!r}")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as bundle:
                for info in bundle.infolist():
                    if not info.is_dir():
                        members[info.filename] = (info.external_attr >> 16, info)
                version_py = bundle.read("scripts/shared/version.py") if "scripts/shared/version.py" in members else b""
                config = bundle.read("config.toml") if "config.toml" in members else b""
        except (zipfile.BadZipFile, OSError, ValueError, KeyError) as exc:
            problems.append(f"the retained archive does not open ({type(exc).__name__})")
            version_py = config = b""
        if members and archive.get("members") != len(members):
            problems.append(f"the archive holds {len(members)} members, its record says {archive.get('members')!r}")
    j.claim(["package: the release packager built and validated the Windows archive of this commit",
             "package: every member is the commit's own file, nothing else is inside and nothing that ships is missing"],
            problems, "package")
    if data is None or not members:
        j.claim(["package: the version is one version, and it is the commit's", "package: developer mode ships off",
                 f"package: exactly the sanctioned reference recordings, {RECORDINGS_PER_ENGINE} per cloned engine, byte for byte",
                 "package: the Windows launcher is the commit's, in its CRLF checkout form, executable, and the macOS one is absent",
                 "package: the root project and every engine's own project and lock ship",
                 "package: the archive is byte-identical to this commit's release candidate"], [], "package")
        return
    found = re.search(rb"^VERSION\s*=\s*[\"']([^\"']+)[\"']", version_py, re.MULTILINE)
    shipped_version = found.group(1).decode("ascii", "replace") if found else None
    versions = []
    if shipped_version != archive.get("version"):
        versions.append(f"the archive's version.py says {shipped_version!r}, its record {archive.get('version')!r}")
    try:
        parsed = tomllib.loads(config.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError):
        parsed = {}
    if _dict(parsed.get("project")).get("version") != archive.get("version"):
        versions.append(f"the archive's config.toml says {_dict(parsed.get('project')).get('version')!r}")
    j.claim("package: the version is one version, and it is the commit's", versions, "package")
    developer = _dict(parsed.get("development")).get("developer_mode")
    j.claim("package: developer mode ships off", [] if developer is False else [f"developer_mode is {developer!r}"], "package")
    recordings = sorted(n for n in members if n.startswith("files/"))
    per_engine: dict = {}
    for item in recordings:
        parts = item.split("/")
        per_engine[parts[2] if len(parts) > 3 else "?"] = per_engine.get(parts[2] if len(parts) > 3 else "?", 0) + 1
    wrong = [] if (recordings and all(n.startswith(REFERENCE_ROOT) and n.lower().endswith(".wav") for n in recordings)
                   and sorted(per_engine) == ["Chatterbox", "OmniVoice", "Qwen3"]
                   and all(count == RECORDINGS_PER_ENGINE for count in per_engine.values())) else [f"recordings {per_engine}"]
    j.claim(f"package: exactly the sanctioned reference recordings, {RECORDINGS_PER_ENGINE} per cloned engine, byte for byte",
            wrong, "package")
    launcher = members.get(BAT)
    launchers = []
    if launcher is None or launcher[0] != 0o100755:
        launchers.append(f"the Windows launcher is {'absent' if launcher is None else oct(launcher[0])}, not an executable regular file")
    if MAC_LAUNCHER in members:
        launchers.append("the macOS launcher is in the Windows archive")
    j.claim("package: the Windows launcher is the commit's, in its CRLF checkout form, executable, and the macOS one is absent",
            launchers, "package")
    engines = {n.split("/")[3] for n in members if n.startswith("scripts/tts/engines/") and n.count("/") == 4
               and n.endswith(("/pyproject.toml", "/uv.lock"))}
    projects = [f"not shipped: {n}" for n in ("pyproject.toml", "uv.lock") if n not in members]
    for engine in sorted(engines | set(WINDOWS_ENGINES)):
        if not all(f"scripts/tts/engines/{engine}/{name}" in members for name in ("pyproject.toml", "uv.lock")):
            projects.append(f"an engine without its project and lock: {engine}")
    j.claim("package: the root project and every engine's own project and lock ship", projects, "package")
    binding = _dict(archive.get("candidate_binding"))
    candidate = []
    if ev.facts("package: the archive is byte-identical to this commit's release candidate") and binding.get("matched") is not True:
        candidate.append("a candidate check without a matched candidate binding")
    j.claim("package: the archive is byte-identical to this commit's release candidate", candidate, "package")


def _fw_runs(j: _Judge, copies: dict) -> None:
    """Each child's own identity: the copy it acted on (this run's scratch, by its letter), the interpreter it ran on, a clean
    owned tree, and for an offline arm the offline record; an online arm is one of the two the grant reaches."""
    ev = j.evidence
    for label, letter in _FW_COPY.items():
        result = ev.results.get(label)
        if not isinstance(result, dict):
            continue  # a missing required child is the structural validator's
        copy = copies.get(letter)
        problems = []
        if copy is None or not same_path(result.get("copy"), copy) or not same_path(result.get("app_root"), copy):
            problems.append(f"acted on {result.get('copy')!r} (app root {result.get('app_root')!r}), not copy {letter} {copy!r}")
        python, mode = result.get("python"), result.get("mode")
        if copy is not None:
            if mode in _VENV_MODES and not same_path(python, venv_python(copy)):
                problems.append(f"a {mode} step ran on {python!r}, not the copy's environment")
            elif mode in ("install", "repair") and not inside(python, managed_root(copy)):
                problems.append(f"setup ran on {python!r}, not the copy's managed interpreter")
        if "error" in result or "refused" in result:
            problems.append(f"the child recorded {'an error' if 'error' in result else 'a refusal'}")
        problems += tree_problems(_dict(ev.runs.get(label)).get("tree"))
        if result.get("offline") is True:
            problems += offline_problems(result)
        elif label not in ("A-install", "C-next-start-online"):
            problems.append("an online step the network grant does not reach")
        j.note(problems, label)


def _fw_stage_zero_and_seeds(j: _Judge, copies: dict) -> None:
    ev = j.evidence
    fresh = ev.facts("A: a fresh extraction holds the application and nothing set up")
    expected = sorted(["scripts", "files", *ROOT_FILES, BAT])
    j.claim("A: a fresh extraction holds the application and nothing set up",
            [] if fresh.get("entries") == expected else [f"the extraction held {fresh.get('entries')!r}"], "A")
    stage = ev.facts("A: stage 0 gave the app its own Python, inside its folder")
    problems = []
    if stage.get("exit") != 0 or not _is_int(stage.get("exit")):
        problems.append(f"stage 0 exited {stage.get('exit')!r}")
    if not inside(stage.get("python"), managed_root(copies.get("A", "?"))) or ntpath.basename(str(stage.get("python"))).lower() != "python.exe":
        problems.append(f"stage 0 named {stage.get('python')!r}, not the copy's managed interpreter")
    for label in ("A-install", "A-repair"):
        if label in ev.results and not same_path(ev.result(label).get("python"), stage.get("python")):
            problems.append(f"{label} ran on {ev.result(label).get('python')!r}, not stage 0's interpreter")
    j.claim("A: stage 0 gave the app its own Python, inside its folder", problems, "A")
    seeds = {}
    for letter, name, count in (("B", "B: seeded only with what A verified -- stage 0's outputs, the uv cache, FFmpeg, sentence data "
                                      "-- and nothing set up", 6),
                                ("C", "C: seeded with stage 0's outputs only: no package cache, FFmpeg or sentence data", 3)):
        seeded = _dict(ev.facts(name).get("seeded"))
        proved, copied = _dict(seeded.get("proved")), _dict(seeded.get("copied"))
        managed = _dict(proved.get("managed python"))
        problems = []
        if seeded.get("transplanted") != []:
            problems.append(f"something set up was carried across: {seeded.get('transplanted')!r}")
        if proved.get("uv") != "the pinned uv" or proved.get("python archive") != "the pinned archive":
            problems.append(f"stage 0's outputs were not proved where they landed: {proved}")
        if not inside(managed.get("path"), managed_root(copies.get(letter, "?"))) or not _text(managed.get("build")) \
                or not _text(managed.get("sys_version")):
            problems.append(f"the copied managed interpreter was not proved in copy {letter}: {managed}")
        if len(copied) != count:
            problems.append(f"{len(copied)} items were seeded, not {count}")
        seeds[letter] = (copied, managed.get("path"))
        j.claim(name, problems, letter)
    b_items, c_items = set(seeds["B"][0]), set(seeds["C"][0])
    problems = []
    if not c_items or not c_items < b_items or any(item.replace("/", "\\").lower() == "files\\bin" for item in c_items):
        problems.append(f"C was seeded with more than stage 0's outputs, or B without them: {sorted(c_items)} / {sorted(b_items)}")
    relative = {letter: ntpath.relpath(path, copies[letter]).lower() if _text(path) and letter in copies and inside(path, copies[letter]) else None
                for letter, (_items, path) in seeds.items()}
    stage_relative = (ntpath.relpath(stage.get("python"), copies["A"]).lower()
                      if "A" in copies and inside(stage.get("python"), copies["A"]) else None)
    if not (relative["B"] and relative["B"] == relative["C"] == stage_relative):
        problems.append(f"B, C and stage 0 name different managed interpreters: {relative}, A {stage_relative}")
    for label, letter in (("B-stop", "B"), ("B-install", "B"), ("C-offline", "C")):
        if label in ev.results and not same_path(ev.result(label).get("python"), seeds[letter][1]):
            problems.append(f"{label} ran on {ev.result(label).get('python')!r}, not the interpreter seeded into copy {letter}")
    j.note(problems, "seeds")


def _fw_first(j: _Judge, copies: dict) -> None:
    ev = j.evidence
    copy = copies.get("A", "?")
    install = ev.result("A-install")
    problems = [] if install.get("ok") is True and _text(install.get("final")) else [f"setup ended {install.get('ok')!r}: {install.get('final')!r}"]
    problems += [f"environment: {p}" for p in environment_problems(install.get("environment"), unfinished=False)]
    j.claim("A: the real first-run base setup completed", problems, "A-install")
    steps = [step[0] if isinstance(step, list) and step else None for step in _list(install.get("steps"))]
    j.claim("A: it went through its five steps in order", [] if steps == [0, 1, 2, 3, 4, 5] else [f"steps {steps}"], "A-install")
    j.claim("A: the environment's receipt is current for this copy's lock, interpreter and user profile, and its imports are proved",
            readiness_problems(install.get("readiness"), expect_ready=True, copy=copy), "A-install")
    for name in ("A: the environment check now says it can launch", "repair: the environment check says it can launch again",
                 "B: the environment check says it can launch"):
        answer = ev.facts(name).get("venv_check")
        j.claim(name, [] if _is_int(answer) and answer == 0 else [f"the launcher's own --venv-check answered {answer!r}"], name[:6])
    programs = _list(ev.facts("A: FFmpeg is the app's own, inside its folder").get("programs"))
    names = {ntpath.basename(str(item)).lower() for item in programs
             if isinstance(item, str) and not ntpath.isabs(item) and ".." not in item.replace("/", "\\").split("\\")}
    j.claim("A: FFmpeg is the app's own, inside its folder",
            [] if {"ffmpeg.exe", "ffprobe.exe"} <= names else [f"the copy's FFmpeg programs are {programs!r}"], "A")
    status = ev.result("A-status")
    imports = status.get("imports")
    j.claim("A: the installed environment imports what the app needs",
            [] if isinstance(imports, dict) and imports and all(v is True for v in imports.values()) and status.get("venv_python") is True
            else [f"imports {imports!r}, on the environment's Python {status.get('venv_python')!r}"], "A-status")
    problems = []
    if status.get("ffmpeg_verified") is not True or not inside(status.get("ffmpeg"), copy):
        problems.append(f"FFmpeg {status.get('ffmpeg')!r}, verified {status.get('ffmpeg_verified')!r}")
    if status.get("sentence_data_problem") not in ("", None):
        problems.append(f"the sentence data: {status.get('sentence_data_problem')!r}")
    j.claim("A: FFmpeg is proved and the sentence data is in place", problems, "A-status")
    cache = _dict(status.get("repair_cache"))
    j.claim("A: the uv package cache is the app's own, inside its folder (its sufficiency is what the offline repair proves)",
            [] if cache.get("exists") is True and cache.get("link") is False and inside(cache.get("path"), copy)
            else [f"the package cache {cache}"], "A-status")
    voices, counts = _dict(status.get("voices")), _dict(status.get("voice_counts"))
    edge = {k: v for k, v in voices.items() if k.startswith("edge:")}
    optional = {k: v for k, v in voices.items() if not k.startswith("edge:")}
    listed = [] if (all(_is_int(counts.get(b)) and counts[b] > 0 for b in WINDOWS_BACKENDS) and edge
                    and all(_dict(v).get("usable") is True for v in edge.values())) else [f"voice counts {counts}"]
    j.claim("A: every engine's voices are listed, and the Edge voices need nothing installed", listed, "A-status")
    absent = [k for k, v in optional.items() if _dict(v).get("usable") is not False or not _text(_dict(v).get("reason"))]
    problems = [f"voices not reported absent with a reason: {absent[:4]}"] if absent or not optional else []
    if status.get("network_attempts") != []:
        problems.append(f"asking made connections: {status.get('network_attempts')!r}")
    j.claim("A: every optional voice says it is not installed, with a reason, and asking made no connection", problems, "A-status")
    engines = _dict(status.get("engines"))
    installed = [k for k, v in engines.items() if not isinstance(v, dict) or v.get("environment") is not False
                 or any(x is not False for x in _dict(v.get("earlier")).values()) or not _text(v.get("receipt_problem"))]
    problems = [] if sorted(engines) == sorted(WINDOWS_ENGINES) and not installed and status.get("model_files") == 0 \
        else [f"engines {sorted(engines)}, installed {installed}, model files {status.get('model_files')!r}"]
    j.claim("A: no optional engine is installed by the base setup: no engine environment, earlier engine or model", problems, "A-status")
    unoffered = [k for k, v in optional.items() if not _dict(v).get("offered")]
    j.claim("A: the app would offer Install & Continue for each of them, and installs none by itself",
            [f"not offered: {unoffered[:4]}"] if unoffered or not optional else [], "A-status")
    j.note([f"environment: {p}" for p in environment_problems(status.get("environment"), unfinished=False)], "A-status")
    _fw_tools(j, "A-tools", copy, ["A: the copy's settings are its own, its output base is inside this run, and no folder window was asked for",
                                   "A: the real launcher builds all six tools with no error and writes no output"])
    window = ev.facts("A: the application's window opened")
    image = window.get("image")
    j.claim("A: the application's window opened",
            [] if _is_int(window.get("pid")) and _is_int(window.get("hwnd")) and window["hwnd"] > 0 and inside(image, copy)
            else [f"the window {dict((k, window.get(k)) for k in ('hwnd', 'pid', 'image'))} is not this copy's"], "desktop")
    closed = ev.facts("A: it closed and exited cleanly").get("exit")
    j.claim("A: it closed and exited cleanly", [] if _is_int(closed) and closed == 0 else [f"it exited {closed!r}"], "desktop")
    left = ev.facts("A: nothing the window started is left running").get("left")
    j.claim("A: nothing the window started is left running", [] if left == [] else [f"left running: {left!r}"], "desktop")
    outside = ev.facts("A: nothing was installed outside the app's folder").get("pythons")
    j.claim("A: nothing was installed outside the app's folder", [] if outside == [] else [f"interpreters outside the copy: {outside!r}"], "A")


def _fw_tools(j: _Judge, label: str, copy: str, names: list[str]) -> None:
    tools = j.evidence.result(label)
    outputs = str(tools.get("output_base", ""))
    parts = [part.lower() for part in outputs.replace("/", "\\").split("\\")]
    contained = []
    if not inside(tools.get("settings_file"), copy):
        contained.append(f"the settings file {tools.get('settings_file')!r} is not the copy's")
    if parts[-3:] != ["runs", label.lower(), "outputs"]:
        contained.append(f"the output base {outputs!r} is not this child's own folder")
    if tools.get("reveals") != []:
        contained.append(f"a folder window was asked for: {tools.get('reveals')!r}")
    offered = _list(tools.get("offered"))
    built = [] if (len(offered) == 6 == len(set(map(str, offered))) and tools.get("visited") == [[key, True] for key in offered]
                   and tools.get("errors") == [] and tools.get("output_created") is False) else [
        f"offered {offered}, visited {tools.get('visited')!r}, errors {str(tools.get('errors'))[:120]}, output {tools.get('output_created')!r}"]
    if len(names) == 2:
        j.claim(names[0], contained, label)
        j.claim(names[1], built, label)
    else:
        j.claim(names[0], contained + built, label)


def _fw_repair(j: _Judge, copies: dict) -> None:
    ev = j.evidence
    copy = copies.get("A", "?")
    victim = ev.facts("repair: the package to damage is installed")
    j.claim("repair: the package to damage is installed",
            [] if victim.get("present") is True and inside(victim.get("victim"), ntpath.join(copy, ".venv"))
            else [f"the package to damage {victim.get('victim')!r} was not in the copy's environment"], "repair")
    repair = ev.result("A-repair")
    restored_name = "repair: the real repair restored the environment from the copy's own uv cache"
    restored = ev.facts(restored_name).get("restored")
    syncs = [c for c in _list(repair.get("uv_commands")) if isinstance(c, dict) and c.get("subcommand") == "sync"
             and c.get("offline") is True and same_path(c.get("environment"), ntpath.join(copy, ".venv")) and c.get("answer") == 0]
    problems = [] if repair.get("ok") is True and restored is True else [
        f"the repair ended {repair.get('ok')!r} and the damaged package is back: {restored!r}"]
    if not syncs:
        problems.append("no offline sync of the copy's environment succeeded")
    if _list(repair.get("consent_asked")):
        problems.append("the repair asked to download: the copy's own cache did not suffice")
    problems += [f"environment: {p}" for p in environment_problems(repair.get("environment"), unfinished=False)]
    j.claim(restored_name, problems, "A-repair")
    j.claim("repair: the copy-side offline controls held", offline_problems(repair), "A-repair")
    j.claim("repair: the receipt is current again and the imports are proved",
            readiness_problems(repair.get("readiness"), expect_ready=True, copy=copy), "A-repair")


def _fw_second(j: _Judge, copies: dict) -> None:
    ev = j.evidence
    copy = copies.get("B", "?")
    stopped = ev.result("B-stop")
    uv_exe = stopped.get("uv_exe")
    judged = stop_problems(stopped, copy, uv_exe if inside(uv_exe, copy) else ntpath.join(copy, "?"),
                           tree=_dict(ev.runs.get("B-stop")).get("tree"), owned=j.semantics != FRESH_WINDOWS_1,
                           complete=j.semantics not in (FRESH_WINDOWS_1, FRESH_WINDOWS_2), exclusive=j.semantics == FRESH_WINDOWS)
    j.claim("B: setup was stopped while its own base uv sync was running, through the production stop", judged["identity"], "B-stop")
    j.claim("B: the stop ended that sync, and setup ended as stopped and said so, promptly", judged["interrupted"], "B-stop")
    j.claim("B: nothing the stopped setup started was left running", judged["retired"], "B-stop")
    j.claim("B: the stopped setup published no readiness (no receipt, no import proof)", judged["readiness"], "B-stop")
    j.claim("B: the copy-side offline controls held while setup was stopped", offline_problems(stopped), "B-stop")
    again = ev.result("B-install")
    problems = [] if again.get("ok") is True else [f"setup ended {again.get('ok')!r}: {str(again.get('final'))[:120]}"]
    if not any(isinstance(c, dict) and c.get("base_sync") is True and c.get("offline") is True and c.get("answer") == 0
               for c in _list(again.get("uv_commands"))):
        problems.append("no offline base sync completed")
    if again.get("consent_asked") != []:
        problems.append(f"the retry asked to download: {again.get('consent_asked')!r}")
    problems += [f"environment: {p}" for p in environment_problems(again.get("environment"), unfinished=False)]
    j.claim("B: run again, setup completed offline from the reused files", problems, "B-install")
    j.claim("B: its receipt is current and its imports are proved",
            readiness_problems(again.get("readiness"), expect_ready=True, copy=copy), "B-install")
    j.claim("B: the copy-side offline controls held on retry", offline_problems(again), "B-install")


def _fw_third(j: _Judge, copies: dict) -> None:
    ev = j.evidence
    copy = copies.get("C", "?")
    failed = ev.result("C-offline")
    j.claim("C: offline and with no package cache, setup fails and says so",
            [] if failed.get("ok") is False and _text(failed.get("final")) else [f"setup ended {failed.get('ok')!r}: {failed.get('final')!r}"],
            "C-offline")
    j.claim("C: the failed setup published no readiness", readiness_problems(failed.get("readiness"), expect_ready=False), "C-offline")
    problems = offline_problems(failed)
    if not _list(failed.get("consent_asked")):
        problems.append("the download question was never asked, so it was never refused")
    j.claim("C: the copy-side offline controls held (download consent was refused)", problems, "C-offline")
    logs = _list(ev.facts("C: the setup log is there to read").get("logs"))
    j.claim("C: the setup log is there to read",
            [] if logs and all(isinstance(n, str) and re.fullmatch(r"setup_[^\\/]*\.log", n) for n in logs) else [f"setup logs {logs!r}"],
            "C-offline")
    j.claim("C: setup reached its base package sync and failed there for want of the package cache (the intended failure)",
            cache_miss_problems(failed), "C-offline")
    environment = _dict(failed.get("environment"))
    j.claim("C: the state the failed setup left is recorded, and it is not a finished installation",
            environment_problems(failed.get("environment"), unfinished=True), "C-offline")
    route = ev.facts("C: the next start takes the launcher's own route for that state")
    problems = route_problems(route, environment, "the failed setup's")
    j.claim("C: the next start takes the launcher's own route for that state", problems, "C-route")
    offline = ev.result("C-next-start-offline")
    judged = next_start_problems(offline, recovered=False)
    if offline.get("route") != environment.get("route"):
        judged.append(f"the next start followed {offline.get('route')!r}, the failed setup left route {environment.get('route')!r}")
    _python_for(offline, copy, judged)
    j.claim(["C: (headless) the next start does not take the failed setup for a finished installation",
             "C: (headless) still offline it cannot finish, says so, and records nothing as installed",
             "C: (headless) FFmpeg is said to be unavailable, with the reason"], judged, "C-next-start-offline")
    j.claim("C: (headless) the copy-side offline controls held on the next start", offline_problems(offline), "C-next-start-offline")
    if "C-tools" in ev.results:
        _fw_tools(j, "C-tools", copy, ["C: as its message says, the application still opens: the launcher builds all six tools with no error"])
    online = ev.result("C-next-start-online")
    judged = next_start_problems(online, recovered=True)
    recovery = ev.facts("C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself")
    judged += route_problems(recovery, _dict(online.get("environment_before")), "the recovery's")
    after_offline = _dict(offline.get("environment_after"))
    if online.get("route") != after_offline.get("route"):
        judged.append(f"the recovery followed {online.get('route')!r}, the offline start left route {after_offline.get('route')!r}")
    consents = [event for event in _list(online.get("events")) if isinstance(event, dict) and "consent" in event]
    if not consents or any(event.get("answer") is not True for event in consents) or not _list(online.get("consent_asked")):
        judged.append(f"the download was not asked and agreed to: {consents[:3]}")
    _python_for(online, copy, judged)
    j.claim("C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself",
            judged, "C-next-start-online")
    j.claim("C: and FFmpeg is the app's own again, proved",
            [] if online.get("ffmpeg_ready") is True else [f"FFmpeg ready {online.get('ffmpeg_ready')!r}"], "C-next-start-online")
    status = ev.result("C-status")
    imports = status.get("imports")
    j.claim("C: the recovered environment imports what the app needs and its FFmpeg is inside its folder",
            [] if isinstance(imports, dict) and imports and all(v is True for v in imports.values())
            and status.get("ffmpeg_verified") is True and inside(status.get("ffmpeg"), copy)
            else [f"imports {imports!r}, FFmpeg {status.get('ffmpeg')!r} verified {status.get('ffmpeg_verified')!r}"], "C-status")
    final = ev.facts("C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, "
                     "its receipt and import proof, the user profile, and the launcher's own check")
    problems = readiness_problems(status.get("readiness"), expect_ready=True, copy=copy)
    problems += [f"environment: {p}" for p in environment_problems(status.get("environment"), unfinished=False)]
    if not _is_int(final.get("venv_check")) or final.get("venv_check") != 0:
        problems.append(f"the launcher's own check answered {final.get('venv_check')!r}")
    if not inside(_dict(status.get("readiness")).get("receipt_home"), managed_root(copy)):
        problems.append(f"the receipt's interpreter {_dict(status.get('readiness')).get('receipt_home')!r} is not the copy's managed one")
    j.claim("C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its receipt "
            "and import proof, the user profile, and the launcher's own check", problems, "C-status")
    j.claim("C: the sentence data is in place or its deferral is said",
            [] if isinstance(status.get("sentence_data_problem"), str) else [f"the sentence data is {status.get('sentence_data_problem')!r}"],
            "C-status")


def route_problems(observed: dict, environment: dict, whose: str) -> list[str]:
    """The runner's own observation of the launcher's inputs (interpreter present, the external ``--venv-check``) routes the
    next start exactly as the child's in-process reading of the same production check does."""
    exists, answer, route = observed.get("python_exists"), observed.get("venv_check"), observed.get("route")
    problems = []
    if type(exists) is not bool or route != launcher_route(exists, answer):
        problems.append(f"the runner's observation (interpreter {exists!r}, --venv-check {answer!r}) does not route to {route!r}")
    if route != environment.get("route") or exists is not environment.get("python"):
        problems.append(f"{whose} environment routes to {environment.get('route')!r} with interpreter {environment.get('python')!r}, "
                        f"the runner saw {route!r} with interpreter {exists!r}")
    if _is_int(answer) and _is_int(environment.get("venv_check")) and answer != environment["venv_check"]:
        problems.append(f"the launcher's external --venv-check answered {answer}, production's own check in the child "
                        f"{environment['venv_check']}")
    return problems


def _python_for(result: dict, copy: str, problems: list) -> None:
    route, python = result.get("route"), result.get("python")
    if route == "launch-only":
        if not same_path(python, venv_python(copy)):
            problems.append(f"the launch path ran on {python!r}, not the environment's own Python")
    elif not inside(python, managed_root(copy)):
        problems.append(f"a {route!r} start ran on {python!r}, not the app's own managed Python")


def _containment(j: _Judge) -> None:
    for name in ("containment: the owner's default output tree is unchanged",
                 "containment: this checkout's settings and logs are unchanged",
                 "containment: no file-manager window was opened"):
        facts = j.evidence.facts(name)
        before, after = facts.get("before", _MISSING), facts.get("after", _MISSING)
        if name.endswith("opened"):
            ok = _is_int(before) and _is_int(after) and after <= before
        else:
            ok = isinstance(before, str) and before != "" and before == after
        j.claim(name, [] if ok else [f"before {before if before is not _MISSING else 'unrecorded'!r}, "
                                     f"after {after if after is not _MISSING else 'unrecorded'!r}"], "containment")


def _with_copies(rule):
    """A fresh-windows rule given the run's three copies (``identity.json``'s scratch), under the rule's own name."""
    def judged(j: _Judge) -> None:
        rule(j, _fw_copies(j.evidence.identity))
    judged.__name__ = rule.__name__
    return judged


# --------------------------------------------------------------------------- optional-engines
#: The six voices, each with its engine and how many pinned files of each role it loads (the production contracts: Kokoro's
#: model and voice file, Chatterbox Turbo's nine files and the voice's reference, each Qwen3 voice's model manifest and a
#: clone's reference). A routine test holds these against the contracts themselves.
OPTIONAL_VOICES = (
    ("kokoro", "Kokoro Female (Default) - Heart (en-US)", {"model": 3, "reference": 0}),
    ("kokoro", "Kokoro Male - George (en-UK)", {"model": 3, "reference": 0}),
    ("chatterbox", "Chatterbox - Female 1", {"model": 9, "reference": 1}),
    ("chatterbox", "Chatterbox - Male 3", {"model": 9, "reference": 1}),
    ("qwen3", "Qwen3 - Ryan", {"model": 11, "reference": 0}),
    ("qwen3", "Qwen3 - Male 2", {"model": 11, "reference": 1}),
)
OPTIONAL_ENGINE_KEYS = ("kokoro", "chatterbox", "qwen3")
#: Every distinct pinned file the six voices load (Codex's independent census: 38 files).
PINNED_FILES = 38
#: What the runner records for the voices' engines, as paths relative to the application folder.
ENGINE_ENVIRONMENTS = {engine: f".venv-engines/{engine}" for engine in OPTIONAL_ENGINE_KEYS}
WATCHED = ("models", "kokoro-engine", "chatterbox-engine", "qwen3-engine", "chatterbox-conditionals", "reference-voices")
#: The text each engine's voices narrate is kept beside the run, read back here to judge the narration's length.
SOURCE_TEXT = "source/{engine}/The Keeper.txt"


def reading_problem(reading) -> str:
    """A full reading of one file: its size and SHA-256, never a problem in their place."""
    if not isinstance(reading, dict):
        return "not read"
    if "problem" in reading:
        return str(reading.get("problem"))
    if not _is_int(reading.get("size")) or reading["size"] < 0 or not _sha(reading.get("sha256")) or set(reading) != {"size", "sha256"}:
        return f"not a reading: {reading}"
    return ""


def _relative(path) -> bool:
    if not isinstance(path, str) or not path or "\\" in path or ":" in path or path.startswith("/"):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def protected_problems(protected, voices: dict) -> dict[str, list[str]]:
    """``{engine: [problems]}`` (plus ``"record"``) for the protected-content record (v0.8.2 Phase 9B-1S, finding 9B-1F-C1):

    * ``pinned``: exactly the files the six voices load (each voice's ``files``; together :data:`PINNED_FILES`), each under a
      safe relative path, with its engine, role and voices, its pinned SHA-256 (and size where the contract pins one), and two
      complete readings -- before and after the run -- each the pinned content, equal to each other;
    * ``cache``: Chatterbox's conditionals cache, unpinned, inventoried separately before and after the run (listed without
      following any link, with no problem) and read in full both times: the same files, the same content.

    *voices* is the prerequisites' ``voices`` record (each voice's engine and file list)."""
    out: dict[str, list[str]] = {engine: [] for engine in OPTIONAL_ENGINE_KEYS}
    out["record"] = []
    protected = protected if isinstance(protected, dict) else {}
    pinned = protected.get("pinned")
    if not isinstance(pinned, dict) or not pinned:
        out["record"].append("no pinned protected files were recorded")
        pinned = {}
    claimed: dict[str, set] = {}
    for label, voice in _dict(voices).items():
        for path in _list(_dict(voice).get("files")):
            claimed.setdefault(path, set()).add(label)
    if len(pinned) != PINNED_FILES:
        out["record"].append(f"{len(pinned)} pinned files were recorded, the six voices load {PINNED_FILES}")
    for path in sorted(set(claimed) - set(pinned)):
        out["record"].append(f"{path}: a voice loads it, but it has no protected reading")
    for path, entry in pinned.items():
        entry = _dict(entry)
        engine = entry.get("engine")
        bucket = out.get(engine) if engine in OPTIONAL_ENGINE_KEYS else out["record"]
        if not _relative(path):
            bucket.append(f"{path!r} is not a path inside the application")
        if engine not in OPTIONAL_ENGINE_KEYS or entry.get("role") not in ("model", "reference"):
            bucket.append(f"{path}: engine {engine!r}, role {entry.get('role')!r}")
        listed = set(map(str, _list(entry.get("voices"))))
        if not listed or listed != claimed.get(path, set()):
            bucket.append(f"{path}: it records the voices {sorted(listed)}, the voices' own lists name {sorted(claimed.get(path, set()))}")
        if any(_dict(voices.get(label)).get("engine") != engine for label in listed):
            bucket.append(f"{path}: a voice of another engine is said to load it")
        pin = _dict(entry.get("pinned"))
        if not _sha(pin.get("sha256")) or not (pin.get("size") is None or (_is_int(pin.get("size")) and pin["size"] >= 0)) \
                or (entry.get("role") == "model" and not _is_int(pin.get("size"))):
            bucket.append(f"{path}: its pinned identity is not a SHA-256 (and size): {pin}")
        for when in ("before", "after"):
            why = reading_problem(entry.get(when))
            if why:
                bucket.append(f"{path}: the reading {when} the run: {why}")
        before, after = _dict(entry.get("before")), _dict(entry.get("after"))
        if not reading_problem(before) and not reading_problem(after):
            if before != after:
                bucket.append(f"{path}: changed during the run ({before['size']} -> {after['size']} bytes, content "
                              f"{'the same' if before['sha256'] == after['sha256'] else 'different'})")
            if _sha(pin.get("sha256")) and before["sha256"] != pin["sha256"]:
                bucket.append(f"{path}: its content is not the pinned one")
            if _is_int(pin.get("size")) and before["size"] != pin["size"]:
                bucket.append(f"{path}: {before['size']} bytes, not the pinned {pin['size']}")
    cache = protected.get("cache")
    if not isinstance(cache, dict):
        out["chatterbox"].append("no inventory of the Chatterbox conditionals cache was recorded")
    else:
        for key, when in (("inventory", "before"), ("inventory_after", "after")):
            inventory = _dict(cache.get(key))
            if inventory.get("listed") is not True or inventory.get("problems") != []:
                out["chatterbox"].append(f"the conditionals cache could not be inventoried {when} the run: {inventory}")
        before, after = cache.get("before"), cache.get("after")
        if not isinstance(before, dict) or not isinstance(after, dict):
            out["chatterbox"].append("the conditionals cache was not read both before and after the run")
        else:
            if set(before) != set(after):
                out["chatterbox"].append(f"the conditionals cache holds other files after the run: "
                                         f"{sorted(set(before) ^ set(after))[:4]}")
            for path in sorted(set(before) | set(after)):
                if not _relative(path):
                    out["chatterbox"].append(f"{path!r} is not a path inside the application")
                for when, reading in (("before", before.get(path)), ("after", after.get(path))):
                    why = reading_problem(reading)
                    if why:
                        out["chatterbox"].append(f"{path}: the cache reading {when} the run: {why}")
                if before.get(path) != after.get(path):
                    out["chatterbox"].append(f"{path}: the cached conditionals changed during the run")
    return out


def _oe_prerequisites(j: _Judge) -> dict:
    ev = j.evidence
    record = _dict(ev.identity.get("prerequisites"))
    voices = _dict(record.get("voices"))
    problems = []
    expected = {voice: (engine, roles) for engine, voice, roles in OPTIONAL_VOICES}
    if sorted(voices) != sorted(expected):
        problems.append(f"the prerequisites name the voices {sorted(voices)}, not the six")
    pinned = _dict(_dict(ev.identity.get("protected")).get("pinned"))
    for voice, (engine, roles) in expected.items():
        entry = _dict(voices.get(voice))
        if entry.get("engine") != engine or entry.get("registered_for") != engine or not _text(entry.get("voice_id")):
            problems.append(f"{voice}: the registry resolves it to {entry.get('registered_for')!r} / {entry.get('voice_id')!r}, "
                            f"it is recorded for {entry.get('engine')!r}; it is {engine}'s")
        if entry.get("readiness") != "ready":
            problems.append(f"{voice}: the application would not run it: {entry.get('readiness')!r}")
        files = _list(entry.get("files"))
        counted = {"model": 0, "reference": 0}
        for path in files:
            role = _dict(pinned.get(path)).get("role")
            if role in counted and _dict(pinned.get(path)).get("engine") == engine:
                counted[role] += 1
        if len(files) != len(set(map(str, files))) or counted != roles or len(files) != sum(roles.values()):
            problems.append(f"{voice}: it loads {counted} of {len(files)} recorded files, the contract pins {roles}")
    receipts = _dict(record.get("receipts"))
    for engine in OPTIONAL_ENGINE_KEYS:
        receipt = _dict(receipts.get(f"{engine}-engine"))
        if receipt.get("receipt_problem") != "":
            problems.append(f"{engine}: its environment's receipt does not vouch for it: {receipt.get('receipt_problem')!r}")
        if not _sha(_dict(receipt.get("receipt")).get("sha256")):
            problems.append(f"{engine}: the receipt's own digest was not recorded: {receipt.get('receipt')!r}")
        if receipt.get("lock") is None or receipt.get("lock") != receipt.get("current_lock"):
            problems.append(f"{engine}: the receipt's lock identity is not the current lock's")
        if receipt.get("environment") != ENGINE_ENVIRONMENTS[engine] \
                or _dict(_dict(ev.identity.get("engines")).get(engine)).get("environment") != ENGINE_ENVIRONMENTS[engine]:
            problems.append(f"{engine}: the engine qualified is {receipt.get('environment')!r}, not this version's "
                            f"{ENGINE_ENVIRONMENTS[engine]}")
    models = [key for key in receipts if not key.endswith("-engine")]
    for key in models:
        if not _sha(_dict(receipts[key]).get("sha256")):
            problems.append(f"{key}: the model's verification record is {receipts[key]!r}")
    qwen3_models = [key for key in models if key.startswith("qwen3-")]
    if sorted(set(models) - set(qwen3_models)) != ["chatterbox-models", "kokoro-models"] or len(qwen3_models) != 2:
        problems.append(f"the models' verification records are {sorted(models)}, not Kokoro's, Chatterbox's and two Qwen3 models'")
    after = record.get("receipts_after")
    if after != receipts:
        problems.append("the receipts read after the run are not the ones read before it")
    j.note(problems, "prerequisites")
    return voices


def _oe_samples(j: _Judge) -> list[dict]:
    ev = j.evidence
    measured, why = ev.read_json("measured.json")
    measured = measured if isinstance(measured, list) else []
    if not measured:
        j.note([f"measured.json: {why or 'no measurement'}"], "measured")
    by_label = {}
    for entry in measured:
        if isinstance(entry, dict) and isinstance(entry.get("engine"), str) and isinstance(entry.get("voice"), str):
            by_label[run_label(entry["engine"], entry["voice"])] = entry
    texts: dict[str, int] = {}
    for engine, voice, _roles in OPTIONAL_VOICES:
        label, name = run_label(engine, voice), f"{engine} / {voice}"
        result = ev.result(label)
        if engine not in texts:
            raw, why = ev.read_bytes(SOURCE_TEXT.format(engine=engine))
            try:
                texts[engine] = len(raw.decode("utf-8").replace("\r\n", "\n")) if raw is not None else 0
            except UnicodeDecodeError:
                texts[engine] = 0
        problems = []
        if result.get("label") != label or result.get("voice") != voice:
            problems.append(f"the child ran {result.get('voice')!r} as {result.get('label')!r}, not {voice}")
        j.claim(f"{name}: the run produced a record", problems, label)
        state = [] if (result.get("finished") is True and result.get("state") == "SUCCEEDED" and _is_int(result.get("succeeded"))
                       and result["succeeded"] == 1 and _is_int(result.get("failed")) and result["failed"] == 0
                       and result.get("cancelled") is False and result.get("imported") is True) else [
            f"state {result.get('state')!r}, succeeded {result.get('succeeded')!r}, failed {result.get('failed')!r}, "
            f"cancelled {result.get('cancelled')!r}, imported {result.get('imported')!r}"]
        j.claim(f"{name}: narrated to the end", state, label)
        outputs = _list(result.get("outputs"))
        audio = _dict(outputs[0]) if len(outputs) == 1 else {}
        published = []
        if len(outputs) != 1 or result.get("published_at_end") != [audio.get("name")] or not str(audio.get("name", "")).endswith(".mp3"):
            published.append(f"{len(outputs)} outputs, published {result.get('published_at_end')!r}")
        sample, why = ev.read_bytes(sample_name(engine, voice))
        if sample is None:
            published.append(f"the sample kept for listening: {why}")
        elif hashlib.sha256(sample).hexdigest() != audio.get("sha256") or len(sample) != audio.get("bytes"):
            published.append("the sample kept for listening is not the MP3 the run published")
        j.claim(f"{name}: exactly one MP3 was published", published, label)
        stream = _dict((_list(_dict(audio.get("probe")).get("streams")) or [{}])[0])
        j.claim(f"{name}: it is a real MP3 that decodes without error",
                [] if stream.get("codec_name") == "mp3" and audio.get("decode_exit") == 0 and audio.get("decode_errors") == ""
                and _sha(audio.get("sha256")) and _is_int(audio.get("bytes")) and audio["bytes"] > 0
                else [f"codec {stream.get('codec_name')!r}, decode exit {audio.get('decode_exit')!r}, errors {audio.get('decode_errors')!r}"],
                label)
        length = length_problem(texts.get(engine), audio.get("decoded_seconds"))
        j.claim(f"{name}: its length is what its text takes to read", [length] if length else [], label)
        speech = speech_problem(audio)
        j.claim(f"{name}: there is speech throughout, with no hole where a chunk went missing", [speech] if speech else [], label)
        ending = ending_problem(audio)
        j.claim(f"{name}: it starts promptly and ends as a narration ends (quiet, not cut off, no long tail)",
                [ending] if ending else [], label)
        j.claim(f"{name}: the text was narrated in more than one piece",
                [] if pieces(result.get("chunk_lines")) >= 2 else [f"the log names {pieces(result.get('chunk_lines'))} piece(s)"], label)
        j.claim(f"{name}: eight workers were asked for and one was used",
                [] if result.get("requested_workers") == 8 and one_worker(result.get("worker_lines"))
                else [f"asked {result.get('requested_workers')!r}, the log says {_list(result.get('worker_lines'))[:2]}"], label)
        downloaded = downloaded_problem(result)
        j.claim(f"{name}: nothing was downloaded, asked for or installed", [downloaded] if downloaded else [], label)
        base = str(_dict(result.get("containment")).get("output_base", "")).replace("/", "\\").lower().split("\\")
        untouched = [] if (result.get("sources_unchanged") is True and result.get("leftovers_in_output") == []
                           and base[-3:] == ["runs", label, "output-base"]) else [
            f"sources unchanged {result.get('sources_unchanged')!r}, leftovers {result.get('leftovers_in_output')!r}, "
            f"output base {_dict(result.get('containment')).get('output_base')!r}"]
        j.claim(f"{name}: the source text is untouched and nothing but the MP3 was left in the output folder", untouched, label)
        sampled = _dict(result.get("sampler"))
        entry = _dict(by_label.get(label))
        problems = []
        if entry.get("sha256") != audio.get("sha256") or entry.get("seconds") != audio.get("decoded_seconds"):
            problems.append("measured.json does not describe the MP3 this run published")
        if not _is_int(sampled.get("peak_private_mb")) or sampled["peak_private_mb"] <= 0 or entry.get("peak_private_mb") != sampled.get("peak_private_mb"):
            problems.append(f"no memory measurement: {sampled.get('peak_private_mb')!r}")
        if not _is_number(result.get("run_seconds")) or result["run_seconds"] <= 0:
            problems.append(f"no run time: {result.get('run_seconds')!r}")
        j.note(problems, label)
    return measured


def _oe_whole(j: _Judge, measured: list) -> None:
    ev = j.evidence
    kinds = sorted({entry.get("engine") for entry in measured if isinstance(entry, dict)})
    j.claim("every engine produced a measured sample",
            [] if kinds == sorted(OPTIONAL_ENGINE_KEYS) and len(measured) == len(OPTIONAL_VOICES) else [f"measured {kinds}, {len(measured)} samples"],
            "measured")
    qwen = [entry for entry in measured if isinstance(entry, dict) and entry.get("engine") == "qwen3"]
    j.claim("Qwen3 ran in its own engine process",
            [] if len(qwen) == 2 and all(any("python" in str(image) for image in _list(e.get("child_images_seen"))) for e in qwen)
            else ["no Qwen3 sample shows its engine's own process"], "measured")
    j.claim("memory was measured for every sample",
            [] if measured and all(_is_int(_dict(e).get("peak_private_mb")) and e["peak_private_mb"] > 0 for e in measured)
            else ["a sample has no memory measurement"], "measured")
    before, after = _dict(ev.identity.get("installed")), _dict(ev.identity.get("installed_after"))
    for name in WATCHED:
        problems = []
        for when, reading in (("before", before.get(name)), ("after", after.get(name))):
            reading = _dict(reading)
            if type(reading.get("exists")) is not bool or not _is_int(reading.get("files")) or not _is_int(reading.get("bytes")):
                problems.append(f"no structural inventory {when} the run")
            elif "unreadable" in reading:
                problems.append(f"entries could not be read {when} the run: {reading['unreadable'][:3]}")
        if before.get(name) != after.get(name):
            problems.append(f"{before.get(name)} -> {after.get(name)}")
        j.claim(f"installed {name}: inventoried file names and sizes unchanged", problems, "inventory")
    verdicts = protected_problems(ev.identity.get("protected"), _dict(_dict(ev.identity.get("prerequisites")).get("voices")))
    j.note(verdicts.pop("record"), "protected")
    for engine, problems in verdicts.items():
        j.claim(f"protected {engine} files: full SHA-256 content unchanged and still as pinned", problems, "protected")


def _oe_measured(j: _Judge) -> None:
    _oe_whole(j, _oe_samples(j))


# --------------------------------------------------------------------------- the complete expectation (v0.8.2 Phase 9B-1U)
#: The semantic contracts whose independent expectation must be complete and proved (Codex's 9B-1T finding A1/C1: a
#: schema-only expectation, or one a later process could have supplied from outside the candidate, was accepted). The gate
#: applies the same rules before it starts the scenario (``runstore.expectation_problems``), and every reader of the sealed
#: record applies them again.
PROVED_EXPECTATIONS = frozenset({OPTIONAL_ENGINES_3, OPTIONAL_ENGINES})
#: The expectation's kind, its exact fields and its parts' exact fields.
EXPECTATION_KIND = "optional-engines-assets/1"
EXPECTATION_FIELDS = ("engines", "pinned", "receipts", "records", "schema", "voices")
_VOICE_FIELDS = ("engine", "files", "voice_id")
_PIN_FIELDS = ("engine", "role", "sha256", "size", "voices")
_ENGINE_FIELDS = ("environment", "python")
_RECEIPT_FIELDS = ("lock", "path")
_LOCK_FIELDS = ("pyproject_sha256", "uv", "uv_lock_sha256")
#: Each model verification record the six voices' readiness rests on, and its engine.
EXPECTED_RECORDS = {"chatterbox-models": "chatterbox", "kokoro-models": "kokoro", "qwen3-base": "qwen3",
                    "qwen3-customvoice": "qwen3"}
#: How the gate derived the expectation (``helpers/candidate_source.py``, ``helpers/derive_expectation.py``).
DERIVATION_SOURCE = "candidate-git-tree"
DERIVATION_INPUTS = "consumed-git-blobs"
DERIVATION_ISOLATION = ("-I", "-S", "-B", "pycache_prefix")
DERIVATION_FIELDS = ("executed", "files", "isolation", "manifest_sha256", "policy_sha256", "proved", "source",
                     "third_party", "tree")


def safe_relative(path) -> bool:
    """A canonical relative POSIX path: text without a drive, a root, a backslash, surrounding space or an empty, ``.`` or
    ``..`` part."""
    return _relative(path) and path == path.strip()


def _fields(value, fields, label: str, problems: list) -> dict:
    """*value* as a dict with exactly *fields*; each missing or unexpected field is named. ``{}`` when it is no dict."""
    if not isinstance(value, dict):
        problems.append(f"{label} is not a record")
        return {}
    missing, extra = sorted(set(fields) - set(value)), sorted(set(value) - set(fields))
    if missing:
        problems.append(f"{label} lacks {missing}")
    if extra:
        problems.append(f"{label} holds unexpected fields {extra}")
    return value


def expectation_content_problems(assets) -> list[str]:
    """Why *assets* are not a complete optional-engines expectation (v0.8.2 Phase 9B-1U, Codex's 9B-1T finding A1/C1); ``[]``
    when they are. Shape alone is not completeness: exactly the six voices, each with its engine, its registry voice id and
    the exact pinned files it loads (as many of each role as :data:`OPTIONAL_VOICES` names); exactly :data:`PINNED_FILES`
    pinned files, each at a canonical relative path, of one of the voices' engines, a model with its pinned size or a
    reference without one, its SHA-256, and exactly the voices that list it; each engine's environment and the interpreter
    inside it; each engine receipt's path inside that environment and the lock identity it must name; each model
    verification record's path; every path distinct, nothing missing, duplicated or unexpected."""
    problems: list[str] = []
    assets = _fields(assets, EXPECTATION_FIELDS, "the expectation", problems)
    if not assets:
        return problems
    if assets.get("schema") != EXPECTATION_KIND:
        problems.append(f"the expectation is of kind {assets.get('schema')!r}, not {EXPECTATION_KIND}")
    roles = {label: (engine, want) for engine, label, want in OPTIONAL_VOICES}
    voices = assets.get("voices") if isinstance(assets.get("voices"), dict) else None
    pinned = assets.get("pinned") if isinstance(assets.get("pinned"), dict) else None
    if voices is None or pinned is None:
        problems.append("the expectation holds no voices or no pinned files")
        return problems
    if sorted(voices) != sorted(roles):
        problems.append(f"the expectation's voices are {sorted(voices)}, the contract's six are {sorted(roles)}")
    if len(pinned) != PINNED_FILES:
        problems.append(f"the expectation pins {len(pinned)} files, not {PINNED_FILES}")
    for path, pin in sorted(pinned.items()):
        label = f"the pinned file {path!r}"
        if not safe_relative(path):
            problems.append(f"{label} is not a canonical relative path")
        pin = _fields(pin, _PIN_FIELDS, label, problems)
        if not pin:
            continue
        if pin.get("engine") not in OPTIONAL_ENGINE_KEYS:
            problems.append(f"{label} is of the engine {pin.get('engine')!r}")
        if pin.get("role") == "model":
            if not _is_int(pin.get("size")) or pin["size"] <= 0:
                problems.append(f"{label} is a model without a pinned size ({pin.get('size')!r})")
        elif pin.get("role") == "reference":
            if pin.get("size") is not None:
                problems.append(f"{label} is a reference with a size {pin.get('size')!r}: only its content is pinned")
        else:
            problems.append(f"{label} has the role {pin.get('role')!r}")
        if not isinstance(pin.get("sha256"), str) or not _SHA256.fullmatch(pin["sha256"]):
            problems.append(f"{label} pins no SHA-256 ({pin.get('sha256')!r})")
        listed = pin.get("voices")
        if not isinstance(listed, list) or not listed or listed != sorted(set(map(str, listed))) \
                or not all(isinstance(item, str) for item in listed):
            problems.append(f"{label} names its voices as {listed!r}, not a sorted list of distinct voices")
            continue
        for voice in listed:
            if voice not in roles:
                problems.append(f"{label} is loaded by {voice!r}, not one of the six voices")
            elif roles[voice][0] != pin.get("engine"):
                problems.append(f"{label} is a {pin.get('engine')!r} file, loaded by the {roles[voice][0]} voice {voice!r}")
            elif path not in _list(_dict(voices.get(voice)).get("files")):
                problems.append(f"{label} names {voice!r}, which does not list it")
    for voice, item in sorted(voices.items()):
        label = f"the voice {voice!r}"
        item = _fields(item, _VOICE_FIELDS, label, problems)
        if not item or voice not in roles:
            continue
        engine, want = roles[voice]
        if item.get("engine") != engine:
            problems.append(f"{label} is of the engine {item.get('engine')!r}, not {engine}")
        if not _text(item.get("voice_id")):
            problems.append(f"{label} has no registry voice id")
        files = item.get("files")
        if not isinstance(files, list) or files != sorted(set(map(str, files))) \
                or not all(isinstance(path, str) for path in files):
            problems.append(f"{label} names its files as {files!r}, not a sorted list of distinct paths")
            continue
        counts = {"model": 0, "reference": 0}
        for path in files:
            pin = _dict(pinned.get(path))
            if not pin:
                problems.append(f"{label} loads {path!r}, which the expectation does not pin")
                continue
            if voice not in _list(pin.get("voices")):
                problems.append(f"{label} loads {path!r}, whose pin does not name it")
            if pin.get("role") in counts:
                counts[pin["role"]] += 1
        if counts != want:
            problems.append(f"{label} loads {counts}, its contract {want}")
    engines = assets.get("engines") if isinstance(assets.get("engines"), dict) else {}
    receipts = assets.get("receipts") if isinstance(assets.get("receipts"), dict) else {}
    if sorted(engines) != sorted(OPTIONAL_ENGINE_KEYS):
        problems.append(f"the expectation's engines are {sorted(engines)}, not {sorted(OPTIONAL_ENGINE_KEYS)}")
    if sorted(receipts) != sorted(OPTIONAL_ENGINE_KEYS):
        problems.append(f"the expectation's receipts are {sorted(receipts)}, not {sorted(OPTIONAL_ENGINE_KEYS)}")
    elsewhere: list[str] = []
    for engine in OPTIONAL_ENGINE_KEYS:
        own = _fields(engines.get(engine), _ENGINE_FIELDS, f"the {engine} engine", problems)
        environment = own.get("environment")
        if environment != ENGINE_ENVIRONMENTS[engine]:
            problems.append(f"the {engine} engine's environment is {environment!r}, not {ENGINE_ENVIRONMENTS[engine]}")
        python = own.get("python")
        if not safe_relative(python) or not str(python).startswith(f"{ENGINE_ENVIRONMENTS[engine]}/"):
            problems.append(f"the {engine} engine's interpreter {python!r} is not inside its environment")
        receipt = _fields(receipts.get(engine), _RECEIPT_FIELDS, f"the {engine} receipt", problems)
        path = receipt.get("path")
        if not safe_relative(path) or not str(path).startswith(f"{ENGINE_ENVIRONMENTS[engine]}/"):
            problems.append(f"the {engine} receipt {path!r} is not inside its environment")
        else:
            elsewhere.append(path)
        lock = _fields(receipt.get("lock"), _LOCK_FIELDS, f"the {engine} receipt's lock identity", problems)
        for field in ("pyproject_sha256", "uv_lock_sha256"):
            if lock and (not isinstance(lock.get(field), str) or not _SHA256.fullmatch(lock[field])):
                problems.append(f"the {engine} receipt's lock identity has no {field}")
        if lock and not _text(lock.get("uv")):
            problems.append(f"the {engine} receipt's lock identity names no uv")
    records = assets.get("records") if isinstance(assets.get("records"), dict) else None
    if records is None or sorted(records) != sorted(EXPECTED_RECORDS):
        problems.append(f"the expectation's model records are {sorted(records or {})}, not {sorted(EXPECTED_RECORDS)}")
    for key, path in sorted((records or {}).items()):
        if not safe_relative(path):
            problems.append(f"the model record {key} is at {path!r}, not a canonical relative path")
        else:
            elsewhere.append(path)
    for path in sorted({path for path in elsewhere if elsewhere.count(path) > 1 or path in pinned}):
        problems.append(f"{path!r} is named twice in the expectation")
    return problems


def derivation_problems(derivation, context, *, bound_inputs: bool = False) -> list[str]:
    """Why the expectation's recorded derivation does not show it came from this candidate's committed source alone (v0.8.2
    Phase 9B-1U); ``[]`` when it does: from the candidate's Git tree (*context*'s), so many files and that manifest digest,
    the committed policy, the isolation the gate requires, the candidate modules it executed, its account of every
    third-party import, and the gate's own verdict that the derivation's report proved it."""
    problems: list[str] = []
    fields = (*DERIVATION_FIELDS, "inputs") if bound_inputs else DERIVATION_FIELDS
    derivation = _fields(derivation, fields, "the expectation's derivation", problems)
    if not derivation:
        return problems or ["the expectation records no derivation"]
    context = context if isinstance(context, dict) else {}
    if derivation.get("source") != DERIVATION_SOURCE:
        problems.append(f"the expectation was derived from {derivation.get('source')!r}, not {DERIVATION_SOURCE}")
    if not context.get("tree") or derivation.get("tree") != context.get("tree"):
        problems.append(f"the expectation was derived from the tree {derivation.get('tree')!r}, the run is of "
                        f"{context.get('tree')!r}")
    files, executed = derivation.get("files"), derivation.get("executed")
    if not _is_int(files) or files < 1 or not _is_int(executed) or not 1 <= executed <= files:
        problems.append(f"the derivation's counts are not coherent: {files!r} files, {executed!r} executed")
    for field in ("manifest_sha256", "policy_sha256"):
        if not isinstance(derivation.get(field), str) or not _SHA256.fullmatch(derivation[field]):
            problems.append(f"the derivation names no {field}")
    if derivation.get("isolation") != list(DERIVATION_ISOLATION):
        problems.append(f"the derivation ran under {derivation.get('isolation')!r}, not {list(DERIVATION_ISOLATION)}")
    third_party = derivation.get("third_party")
    if not isinstance(third_party, dict) or not all(
            isinstance(name, str) and isinstance(item, dict) and sorted(item) == ["present", "version"]
            and type(item["present"]) is bool and (item["version"] is None or isinstance(item["version"], str))
            for name, item in third_party.items()):
        problems.append("the derivation gives no account of its third-party imports")
    if bound_inputs and derivation.get("inputs") != DERIVATION_INPUTS:
        problems.append("the derivation did not bind the driver and metadata bytes it consumed")
    if derivation.get("proved") is not True:
        problems.append("the gate did not find the derivation proved")
    return problems


def expected_asset_problems(identity: dict, expected) -> list[str]:
    """Why the observed optional-engine assets are not exactly the candidate's own production identities (v0.8.2 Phase
    9B-1T, Codex's 9B-1S findings A1/C1; ``optional-engines/2``). *expected* is the expectation the gate derived from the
    candidate's production metadata, independently of the run, and bound to it (``runstore.expectation_problems``); without
    one nothing is anchored and the record is refused. Counts are not identities: each voice's engine, registry voice id and
    exact files; each pinned file's path, engine, role, voices, pinned size and SHA-256 (none missing, none extra); each
    engine's environment and interpreter; each receipt's path and the candidate lock it and the current lock name; and each
    model verification record's path must be the expected one. Each mismatch is named."""
    if not isinstance(expected, dict):
        return ["no independent expectation of the candidate's assets was bound to this run: what it observed is anchored "
                "to nothing"]
    problems: list[str] = []
    prerequisites = _dict(identity.get("prerequisites"))
    voices, want_voices = _dict(prerequisites.get("voices")), _dict(expected.get("voices"))
    if sorted(voices) != sorted(want_voices):
        problems.append(f"the voices recorded are {sorted(voices)}, the candidate's are {sorted(want_voices)}")
    for label, want in sorted(want_voices.items()):
        got = _dict(voices.get(label))
        if got.get("engine") != want.get("engine") or got.get("registered_for") != want.get("engine"):
            problems.append(f"{label}: recorded for {got.get('engine')!r} / {got.get('registered_for')!r}, the candidate's "
                            f"registry holds it for {want.get('engine')!r}")
        if got.get("voice_id") != want.get("voice_id"):
            problems.append(f"{label}: registry voice id {got.get('voice_id')!r}, the candidate's is {want.get('voice_id')!r}")
        files, want_files = sorted(map(str, _list(got.get("files")))), sorted(map(str, _list(want.get("files"))))
        if files != want_files:
            problems.append(f"{label}: it is recorded loading {sorted(set(files) - set(want_files))[:3]} instead of "
                            f"{sorted(set(want_files) - set(files))[:3]}, as the candidate's contracts say")
    pinned, want_pinned = _dict(_dict(identity.get("protected")).get("pinned")), _dict(expected.get("pinned"))
    for path in sorted(set(pinned) - set(want_pinned)):
        problems.append(f"{path}: recorded as a protected file, but the candidate pins no such file")
    for path in sorted(set(want_pinned) - set(pinned)):
        problems.append(f"{path}: the candidate pins it, but it was not recorded")
    for path in sorted(set(pinned) & set(want_pinned)):
        got, want = _dict(pinned[path]), _dict(want_pinned[path])
        if (got.get("engine"), got.get("role")) != (want.get("engine"), want.get("role")):
            problems.append(f"{path}: recorded as {got.get('engine')!r} {got.get('role')!r}, the candidate's is "
                            f"{want.get('engine')!r} {want.get('role')!r}")
        listed, want_listed = sorted(map(str, _list(got.get("voices")))), sorted(map(str, _list(want.get("voices"))))
        if listed != want_listed:
            problems.append(f"{path}: recorded for the voices {listed}, the candidate associates it with {want_listed}")
        pin = _dict(got.get("pinned"))
        if pin.get("sha256") != want.get("sha256"):
            problems.append(f"{path}: recorded pin {str(pin.get('sha256'))[:16]}, the candidate pins "
                            f"{str(want.get('sha256'))[:16]}")
        if pin.get("size") != want.get("size"):
            problems.append(f"{path}: recorded pinned size {pin.get('size')!r}, the candidate pins {want.get('size')!r}")
    engines, want_engines = _dict(identity.get("engines")), _dict(expected.get("engines"))
    receipts, want_receipts = _dict(prerequisites.get("receipts")), _dict(expected.get("receipts"))
    if sorted(engines) != sorted(want_engines):
        problems.append(f"the engines recorded are {sorted(engines)}, the candidate's are {sorted(want_engines)}")
    for engine, want in sorted(want_engines.items()):
        got = _dict(engines.get(engine))
        if got.get("environment") != want.get("environment") or got.get("python") != want.get("python"):
            problems.append(f"{engine}: the engine qualified is {got.get('environment')!r} ({got.get('python')!r}), the "
                            f"candidate's is {want.get('environment')!r} ({want.get('python')!r})")
        receipt = _dict(receipts.get(f"{engine}-engine"))
        if receipt.get("environment") != want.get("environment") or receipt.get("interpreter") != want.get("python"):
            problems.append(f"{engine}: its receipt record is of {receipt.get('environment')!r} "
                            f"({receipt.get('interpreter')!r}), not the candidate's {want.get('environment')!r}")
    for engine, want in sorted(want_receipts.items()):
        receipt = _dict(receipts.get(f"{engine}-engine"))
        if _dict(receipt.get("receipt")).get("path") != want.get("path"):
            problems.append(f"{engine}: the receipt read is {_dict(receipt.get('receipt')).get('path')!r}, the candidate's "
                            f"is {want.get('path')!r}")
        if not isinstance(want.get("lock"), dict) or receipt.get("lock") != want.get("lock") \
                or receipt.get("current_lock") != want.get("lock"):
            problems.append(f"{engine}: the recorded lock identity {receipt.get('lock')!r} (current "
                            f"{receipt.get('current_lock')!r}) is not the candidate's {want.get('lock')!r}")
    want_records = _dict(expected.get("records"))
    recorded = sorted(key for key in receipts if not key.endswith("-engine"))
    if recorded != sorted(want_records):
        problems.append(f"the model verification records read are {recorded}, the candidate's are {sorted(want_records)}")
    for key, path in sorted(want_records.items()):
        if key in receipts and _dict(receipts[key]).get("path") != path:
            problems.append(f"{key}: the verification record read is {_dict(receipts[key]).get('path')!r}, the "
                            f"candidate's is {path!r}")
    return problems


def _oe_expected(j: _Judge) -> None:
    j.note(expected_asset_problems(j.evidence.identity, j.evidence.expectation), "expected")


#: Each semantic contract's rules, in order. Each rule runs on its own: one that cannot read malformed facts is reported and
#: the others still judge theirs (:func:`validate`).
_FRESH_WINDOWS_RULES = (_fw_authority, _fw_package, _with_copies(_fw_runs), _with_copies(_fw_stage_zero_and_seeds),
                        _with_copies(_fw_first), _with_copies(_fw_repair), _with_copies(_fw_second), _with_copies(_fw_third),
                        _containment)
_RULES = {
    # The same rules; _fw_second judges the stop by the identity being applied (/1 as sealed, /2 with owned operation, /3
    # with complete, non-contradictory operation-job evidence).
    FRESH_WINDOWS_1: _FRESH_WINDOWS_RULES,
    FRESH_WINDOWS_2: _FRESH_WINDOWS_RULES,
    FRESH_WINDOWS_3: _FRESH_WINDOWS_RULES,
    FRESH_WINDOWS: _FRESH_WINDOWS_RULES,
    OPTIONAL_ENGINES_1: (_oe_prerequisites, _oe_measured, _containment),
    # v0.8.2 Phase 9B-1T: /2 also holds the observations to the candidate's own independently derived assets.
    OPTIONAL_ENGINES_2: (_oe_prerequisites, _oe_measured, _containment, _oe_expected),
    # v0.8.2 Phase 9B-1U: /3 judges the same rules; its expectation must also be complete and proved (PROVED_EXPECTATIONS,
    # applied by runstore.expectation_problems before the rules see it).
    OPTIONAL_ENGINES_3: (_oe_prerequisites, _oe_measured, _containment, _oe_expected),
    OPTIONAL_ENGINES: (_oe_prerequisites, _oe_measured, _containment, _oe_expected),
}
