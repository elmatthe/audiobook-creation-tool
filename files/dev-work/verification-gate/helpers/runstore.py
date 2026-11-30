"""One run's evidence: reserving its directory, writing it atomically, and reading it back without trusting appearances.

Each invocation owns exactly one new child of ``outputs/`` and never touches another's. Nothing here deletes a run. A run
reads PASS only through ``read_run_status``, which checks its schema, its identity against its own directory, every
artifact it lists and the consistency of the claim itself. The seal is tamper evidence for a copied or hand-edited run,
not a defence against someone who recomputes it; ``compare_identity`` is what stops an old run standing in for the current
source.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
import time
from datetime import datetime, timezone
from pathlib import Path

from helpers import scenario_semantics

SCHEMA_VERSION = 1
RESULTS_NAME = "results.json"
START_NAME = "start.json"
MARKER_NAME = "INCOMPLETE.json"
LOG_NAME = "logs/verify.log"
SUMMARY_NAME = "summary.md"
RESULTS = ("PASS", "FAIL", "BLOCKED", "NOT RUN", "NOT APPLICABLE")
LIFECYCLE = ("created", "preflight", "collecting", "running", "finalizing", "completed", "interrupted")
EXIT_PASS, EXIT_FAIL, EXIT_BLOCKED, EXIT_NOT_RUN, EXIT_INVALID, EXIT_INTERRUPTED = 0, 1, 2, 3, 64, 130
EXIT_FOR_STATUS = {"PASS": EXIT_PASS, "FAIL": EXIT_FAIL, "BLOCKED": EXIT_BLOCKED, "NOT RUN": EXIT_NOT_RUN}
RESERVE_ATTEMPTS = 16
_SETTLE_DELAYS = (0.02, 0.05, 0.1, 0.25, 0.5)

# Portable, no spaces, no trailing dot (Windows silently drops it, which would alias an existing name).
_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(?<!\.)$")
_WINDOWS_RESERVED = re.compile(r"^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?$", re.IGNORECASE)
# Digests whose change means the recorded execution no longer describes this source. "docs" is the one class that can
# change while the execution evidence still applies (plan §13.3), and only if none of these moved.
EXECUTION_DIGESTS = ("source_digest", "test_digest", "policy_digest", "locks_digest", "other_digest")
# What "the same environment" means to a later reader (plan §13.3): properties of the installation. The error mode and the
# desktop are recorded too, but they describe whichever session is reading, so comparing them could only cry wolf.
COMPARED_ENVIRONMENT = ("os_build", "machine", "python", "executable", "prefix", "base_prefix", "sys_platform", "tk",
                        "pytest", "ffmpeg_sha256")


class RunRefused(ValueError):
    """The run directory would be unsafe: a link in its path, an invalid label, or no free name."""


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def validate_label(label: str) -> str:
    if not label or not _COMPONENT.match(label) or _WINDOWS_RESERVED.match(label) or len(label) > 80:
        raise RunRefused(f"label {label!r} is not allowed (letters, digits, '.', '_', '-'; no leading or trailing "
                         "punctuation, no reserved device name, at most 80 characters)")
    return label


def is_link(path: Path) -> bool:
    """A symlink or any other reparse point, junctions included. A missing path is not a link."""
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(info.st_mode):
        return True
    return bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def refuse_links(path: Path, base: Path) -> None:
    """``path`` must be lexically inside ``base`` and pass through no link on the way down from it."""
    target, root = Path(os.path.abspath(path)), Path(os.path.abspath(base))
    try:
        relative = Path(os.path.normcase(target)).relative_to(Path(os.path.normcase(root)))
    except ValueError:
        raise RunRefused(f"{target} is not inside {root}") from None
    probe = root
    for part in target.parts[len(root.parts):len(root.parts) + len(relative.parts)]:
        probe = probe / part
        if is_link(probe):
            raise RunRefused(f"{probe} is a link or junction; a run directory never passes through one")


def reserve_run_dir(outputs_root: Path, base: Path, mode: str) -> Path:
    """Atomically take a new ``<timestamp>_<mode>_<random>`` child of ``outputs_root``, recreating the root if absent.

    The mkdir has no ``exist_ok``, so a collision means another run owns that name and a fresh random is drawn: nothing
    that exists is reused. A timestamp alone is not collision-safe, and the random part is not the only guard.
    """
    root = Path(os.path.abspath(outputs_root))
    try:
        refuse_links(root, base)
        root.mkdir(parents=True, exist_ok=True)
        refuse_links(root, base)
    except OSError as exc:
        raise RunRefused(f"cannot create {root}: {exc}") from None
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S")
    for _ in range(RESERVE_ATTEMPTS):
        target = root / f"{stamp}_{mode}_{secrets.token_hex(2)}"
        try:
            target.mkdir()
        except FileExistsError:
            continue
        except OSError as exc:
            raise RunRefused(f"cannot create {target}: {exc}") from None
        if os.path.normcase(str(target.resolve())) != os.path.normcase(str(target)):
            target.rmdir()
            raise RunRefused(f"{target} resolved through a link or junction after creation")
        return target
    raise RunRefused(f"no free run name below {root} after {RESERVE_ATTEMPTS} attempts")


def reserve_scratch_dir(scratch_root: Path, base: Path) -> Path:
    """A new short-named child of ``scratch_root``. The same rule as a run directory: nothing that exists is reused."""
    root = Path(os.path.abspath(scratch_root))
    try:
        refuse_links(root, base)
        root.mkdir(parents=True, exist_ok=True)
        refuse_links(root, base)
    except OSError as exc:
        raise RunRefused(f"cannot create {root}: {exc}") from None
    for _ in range(RESERVE_ATTEMPTS):
        target = root / secrets.token_hex(2)
        try:
            target.mkdir()
        except FileExistsError:
            continue
        except OSError as exc:
            raise RunRefused(f"cannot create {target}: {exc}") from None
        return target
    raise RunRefused(f"no free scratch name below {root} after {RESERVE_ATTEMPTS} attempts")


def settled(operation, *args):
    """Run a filesystem call that something outside this process may hold up for a moment.

    On Windows a watcher, indexer or scanner can hold a file or folder just created under the repository for about a
    millisecond, and the call then fails with Access Denied. That must not end a run that has otherwise finished, so this
    tries again for about a second. A real refusal still raises. Only the gate's own records use this: it never wraps code
    under test, whose handling of the same failure is exactly what those tests are for.
    """
    for delay in _SETTLE_DELAYS:
        try:
            return operation(*args)
        except PermissionError:
            time.sleep(delay)
    return operation(*args)


def write_json_atomic(path: Path, data: dict) -> None:
    """Write to a fresh temporary file, fsync, then rename into place: a reader sees the old file or the whole new one."""
    temporary = path.with_name(f".{path.name}.tmp")
    with open(temporary, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    settled(os.replace, temporary, path)


def seal_of(results: dict) -> str:
    body = {key: value for key, value in results.items() if key != "seal"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class RunRecord:
    """The files of one run directory. The log is flushed line by line; a killed run leaves its marker behind."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.run_id = directory.name
        self.nonce = secrets.token_hex(16)
        (directory / "logs").mkdir()
        self._log = open(directory / LOG_NAME, "x", encoding="utf-8", newline="\n")

    def log(self, message: str) -> None:
        if self._log.closed:  # finalizing failed after the log was finished; the marker still says so
            return
        for line in message.splitlines() or [""]:
            self._log.write(f"{now_utc()} {line}\n")
        self._log.flush()

    def close(self) -> None:
        self._log.close()

    def write_start(self, data: dict) -> None:
        with open(self.directory / START_NAME, "x", encoding="utf-8", newline="\n") as handle:
            json.dump({"schema_version": SCHEMA_VERSION, "run_id": self.run_id, "nonce": self.nonce, **data}, handle,
                      indent=2, ensure_ascii=False)
            handle.write("\n")

    def mark(self, lifecycle: str, **details) -> None:
        if lifecycle not in LIFECYCLE:
            raise ValueError(f"unknown lifecycle {lifecycle!r}")
        write_json_atomic(self.directory / MARKER_NAME, {"schema_version": SCHEMA_VERSION, "status": "INCOMPLETE",
                                                         "run_id": self.run_id, "lifecycle": lifecycle, **details})

    def finalize(self, results: dict, *, before_complete=None) -> dict:
        """results.json first, then the marker goes: a crash between the two still reads INCOMPLETE."""
        if (self.directory / RESULTS_NAME).exists():
            raise RunRefused(f"{RESULTS_NAME} already exists")
        results = {**results, "artifacts": artifact_manifest(self.directory)}
        results["seal"] = seal_of(results)
        write_json_atomic(self.directory / RESULTS_NAME, results)
        if before_complete is not None:
            before_complete(results)
        settled((self.directory / MARKER_NAME).unlink)
        return results


def artifact_manifest(directory: Path) -> list[dict]:
    """Every file of the run but the two that describe it, by size and SHA-256. A link is listed, never followed."""
    manifest = []
    stack = [directory]
    skip = {directory / RESULTS_NAME, directory / MARKER_NAME, directory / f".{RESULTS_NAME}.tmp"}
    while stack:
        with os.scandir(stack.pop()) as entries:
            for entry in sorted(entries, key=lambda item: item.name):
                path = Path(entry.path)
                relative = path.relative_to(directory).as_posix()
                if is_link(path):
                    manifest.append({"path": relative, "link": True})
                elif entry.is_dir(follow_symlinks=False):
                    stack.append(path)
                elif path not in skip:
                    manifest.append({"path": relative, "size": entry.stat(follow_symlinks=False).st_size,
                                     "sha256": sha256_file(path)})
    return sorted(manifest, key=lambda item: item["path"])


def safe_remove_tree(target: Path, *, within: Path) -> list[str]:
    """Remove a disposable tree the run owns. Never follows a link: a junction in it is removed, not walked into.

    Refused outright unless ``target`` is strictly below ``within`` with no link on the way. Returns what could not be
    removed, for the record; a leftover in the run's own temp is reported rather than chased.
    """
    target, within = Path(os.path.abspath(target)), Path(os.path.abspath(within))
    target_case, within_case = Path(os.path.normcase(target)), Path(os.path.normcase(within))
    if target_case == within_case or not target_case.is_relative_to(within_case):
        raise RunRefused(f"{target} is not strictly below {within}")
    refuse_links(target, within)
    if not os.path.lexists(target):
        return []
    problems: list[str] = []
    _remove_entry(target, problems)
    return problems


def _remove_entry(path: Path, problems: list[str]) -> None:
    try:
        if is_link(path):
            # rmdir on a junction or directory link removes the link alone; unlink handles the file kind.
            try:
                os.rmdir(path)
            except OSError:
                os.unlink(path)
            return
        if path.is_dir():
            with os.scandir(path) as entries:
                children = [Path(entry.path) for entry in entries]
            for child in children:
                _remove_entry(child, problems)
            settled(os.rmdir, path)
            return
        try:
            os.unlink(path)
        except PermissionError:
            os.chmod(path, stat.S_IWRITE)
            os.unlink(path)
    except OSError as exc:
        if len(problems) < 50:
            problems.append(f"{path}: {type(exc).__name__}: {exc}")


def compare_environment(recorded: dict | None, current: dict | None) -> list[str]:
    """The compared fields that differ, as ``environment.<field>``. A side with no record at all is never the same."""
    if not recorded or not current:
        return ["environment unavailable"]

    def comparable(value):
        return os.path.normcase(value) if isinstance(value, str) else value  # C:\X and c:\x are one interpreter on Windows

    return [f"environment.{key}" for key in COMPARED_ENVIRONMENT if comparable(recorded.get(key)) != comparable(current.get(key))]


def privacy_problems(identity: dict | None) -> list[str]:
    """Phase 1A-1 R3 (C2): why an identity cannot establish anything current on privacy grounds -- tracked owner-private
    paths, an unavailable privacy policy or fingerprint, or a capture that was withheld (a link on a tracked path). Counts
    and reasons only, never a name. A historical identity from before these fields existed has none of them: no problem."""
    if not isinstance(identity, dict):
        return []
    problems = []
    tracked = identity.get("private_tracked")
    if tracked:
        problems.append(f"privacy: {tracked if isinstance(tracked, int) else 'some'} tracked local-only path(s)")
    if identity.get("available") is False:
        problems.append("privacy: the identity is unavailable")
    status = identity.get("privacy")
    if status not in (None, "ok"):
        problems.append(f"privacy: {status}")
    return problems


def compare_identity(recorded: dict, current: dict, recorded_environment: dict | None = None,
                     current_environment: dict | None = None) -> tuple[str, list[str]]:
    """``exact``, ``docs-only`` (the execution evidence carries, the docs checks must be rerun) or ``stale``.

    Evidence carries only where the environment matches as well, so a reader that brings no environment gets ``stale``.
    Phase 1A-1 R3 (C2): equal digests never make an identity current when either side records a privacy problem
    (:func:`privacy_problems`): that is ``stale`` with the reasons, whatever the digests say.
    """
    if not recorded or not current:
        return "stale", ["identity unavailable"]
    withheld = privacy_problems(recorded) + privacy_problems(current)
    if withheld:
        return "stale", withheld
    moved = [key for key in EXECUTION_DIGESTS if not recorded.get(key) or recorded.get(key) != current.get(key)]
    moved += compare_environment(recorded_environment, current_environment)
    if moved:
        return "stale", moved
    if recorded.get("docs_digest") != current.get("docs_digest"):
        return "docs-only", ["docs_digest"]
    return "exact", []


def read_run_status(directory: Path, current_identity: dict | None = None, current_environment: dict | None = None) -> dict:
    """What a run directory may honestly be taken to say, as ``{"status", "valid", "problems", "current", "results"}``.

    ``status`` is one of the recorded results, or INCOMPLETE, or INVALID when the directory does not hold up. Only a
    finalized, self-consistent record with no marker can say PASS. ``current`` compares the run's source identity and
    environment with ``current_identity`` and ``current_environment`` when an identity is given; a PASS that is not current
    must not be taken as acceptance of this source on this installation.
    """
    directory = Path(directory)
    if not directory.is_dir():
        return _status("INVALID", ["not a directory"])
    if (directory / MARKER_NAME).exists() or not (directory / RESULTS_NAME).is_file():
        return _status("INCOMPLETE", ["no finalized result, or the marker is still present"])
    try:
        results = json.loads((directory / RESULTS_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return _status("INVALID", [f"{RESULTS_NAME} is unreadable: {type(exc).__name__}"])
    if not isinstance(results, dict):
        return _status("INVALID", [f"{RESULTS_NAME} is not an object"])
    try:
        problems = _record_problems(directory, results)
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        return _status("INVALID", [f"malformed or unreadable run evidence: {type(exc).__name__}"], results)
    status = results.get("status")
    if problems or status not in RESULTS:
        return _status("INVALID", problems or [f"unknown status {status!r}"], results)
    outcome = _status(status, [], results)
    outcome["valid"] = True
    if current_identity is not None:
        outcome["current"], outcome["identity_differences"] = compare_identity(
            results.get("identity", {}).get("start"), current_identity, results.get("environment"), current_environment)
    return outcome


def _status(status: str, problems: list[str], results: dict | None = None) -> dict:
    return {"status": status, "valid": False, "problems": problems, "current": None, "results": results}


def _record_problems(directory: Path, results: dict) -> list[str]:
    problems: list[str] = []
    if results.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version {results.get('schema_version')!r} is not {SCHEMA_VERSION}")
    if results.get("run_id") != directory.name:
        problems.append(f"run_id {results.get('run_id')!r} is not this directory ({directory.name}): copied or renamed")
    if results.get("lifecycle") != "completed":
        problems.append(f"lifecycle {results.get('lifecycle')!r} is not completed")
    if results.get("seal") != seal_of(results):
        problems.append("the seal does not match: results.json was edited after it was finalized")
    try:
        start = json.loads((directory / START_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        problems.append(f"{START_NAME} is missing or unreadable")
    else:
        if start.get("run_id") != results.get("run_id"):
            problems.append(f"{START_NAME} names another run ({start.get('run_id')!r})")
        if not start.get("nonce") or start.get("nonce") != results.get("nonce"):
            problems.append(f"{START_NAME} and {RESULTS_NAME} are not from the same run (nonce)")
    problems += _artifact_problems(directory, results.get("artifacts"), results)
    if results.get("mode") == "qualification":
        problems += _scenario_problems(directory, results)
    if results.get("status") == "PASS":
        problems += _pass_problems(results, directory)
    return problems


def _artifact_problems(directory: Path, artifacts, results: dict) -> list[str]:
    if not isinstance(artifacts, list) or not artifacts:
        return ["no artifact manifest"]
    problems = []
    listed = set()
    root = Path(os.path.abspath(directory))
    for item in artifacts:
        relative = item.get("path") if isinstance(item, dict) else None
        if not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
            problems.append(f"unsafe artifact path {relative!r}")
            continue
        listed.add(relative)
        if item.get("link"):
            problems.append(f"artifact {relative} is a link")
            continue
        path = root / relative
        # A link further up serves the same bytes from somewhere else, so the hashes below would still match.
        if any(is_link(root.joinpath(*Path(relative).parts[:depth])) for depth in range(1, len(Path(relative).parts))):
            problems.append(f"artifact {relative} is below a link")
        elif is_link(path) or not path.is_file():
            problems.append(f"artifact {relative} is missing")
        elif path.stat().st_size != item.get("size") or sha256_file(path) != item.get("sha256"):
            problems.append(f"artifact {relative} changed after the run")
    required = {START_NAME, LOG_NAME, SUMMARY_NAME}
    for stage in results.get("stages", []):
        required.update(value for key, value in stage.items() if key in ("log", "junit", "probe", "report") and value)
    problems += [f"required artifact {name} is not listed" for name in sorted(required - listed)]
    return problems


def _pass_problems(results: dict, directory: Path) -> list[str]:
    problems = []
    if results.get("exit_code") != EXIT_PASS:
        problems.append(f"PASS with exit code {results.get('exit_code')!r}")
    checks = results.get("checks")
    if not checks:
        problems.append("PASS with no checks")
    else:
        bad = [c.get("name") for c in checks if c.get("required", True) and c.get("status") not in ("PASS", "NOT APPLICABLE")]
        if bad:
            problems.append(f"PASS with required checks not passed: {bad}")
    if results.get("identity", {}).get("start_end_match") is not True:
        problems.append("PASS without a matching start and end identity")
    if results.get("cleanup", {}).get("owned_children_remaining") != 0:
        problems.append("PASS without a clean process cleanup")
    counts = results.get("counts") or {}
    if results.get("mode") == "qualification":
        # A qualification collects no test and runs no journey: what it executed is one scenario, and the scenario's own
        # verdict is its evidence. Until v0.7.2 Phase 8 the rule below was applied here as well, so every true
        # qualification PASS read INVALID. What stands in its place is checked by _scenario_problems.
        ran = (results.get("qualification") or {}).get("ran") or {}
        if list(ran.values()) != ["PASS"]:
            problems.append(f"a qualification PASS whose scenarios ended {ran}")
        elif (results.get("qualification") or {}).get("satisfied") != list(ran):
            problems.append(f"a qualification PASS that does not name {list(ran)} as satisfied")
    elif results.get("mode") == "quick":
        # v0.8.2 Phase 9B-1S: a quick run executes no test by design, so every genuine quick PASS read INVALID here. Its
        # evidence is the static checks its sealed plan names (_quick_problems); no other mode is relieved of the rule below.
        problems += _quick_problems(directory, results)
    elif not (counts.get("executed") or counts.get("journeys_passed")):
        problems.append("PASS with no executed tests")
    return problems


#: What a quick run never runs: its PASS shows them NOT APPLICABLE (v0.8.2 Phase 9B-1S).
_QUICK_NOT_RUN = ("pytest", "guarded", "acceptance")
#: What a quick PASS must still show passed besides its static checks: the source it read and the tree it left.
_QUICK_IDENTITY = ("source-identity", "tree")


def _quick_problems(directory: Path, results: dict) -> list[str]:
    """Why a quick PASS is not borne out by its own legitimate evidence (v0.8.2 Phase 9B-1S): its plan (``selection.json``,
    read only as the file the seal covers, reached through no link) is a quick plan of known static checks that selects no
    test, journey or scenario; each of those checks is there, required and PASS; pytest, guarded and acceptance are NOT
    APPLICABLE; nothing was collected or executed; and the source identity and tree checks passed. The seal itself, the
    start/end identity and the cleanup are judged for every mode (:func:`_record_problems`, :func:`_pass_problems`)."""
    from helpers import execution_plan

    listed = {item.get("path") for item in results.get("artifacts") or [] if isinstance(item, dict) and not item.get("link")}
    plan, why = _read_json(Path(directory), "selection.json", {path for path in listed if isinstance(path, str)})
    if plan is _MISSING:
        return [f"a quick PASS without its sealed plan: {why}"]
    problems = []
    if not isinstance(plan, dict) or (plan.get("format"), plan.get("mode"), plan.get("kind")) != ("execution-plan/1", "quick", "quick"):
        shown = {key: plan.get(key) for key in ("format", "mode", "kind")} if isinstance(plan, dict) else str(plan)[:160]
        return [f"selection.json is not a quick plan: {shown}"]
    static = plan.get("static_checks")
    if (not isinstance(static, list) or not static or len(set(map(str, static))) != len(static)
            or any(check not in execution_plan.STATIC_CHECKS for check in static)):
        problems.append(f"the quick plan names no known static checks: {static!r}")
        static = [check for check in static if isinstance(check, str)] if isinstance(static, list) else []
    elif tuple(static) != execution_plan.STATIC_CHECKS:
        problems.append("the quick plan does not contain the fixed static checks in their resolved order")
    if plan.get("ordinary") != [] or plan.get("guarded") != {} or plan.get("journeys") != [] or plan.get("scenario") is not None:
        problems.append("the quick plan selects tests, journeys or a scenario: "
                        f"{ {key: plan.get(key) for key in ('ordinary', 'guarded', 'journeys', 'scenario')} }")
    checks: dict = {}
    for check in results.get("checks") or []:
        if isinstance(check, dict) and isinstance(check.get("name"), str):
            checks.setdefault(check["name"], []).append(check)
    for name in [*static, *_QUICK_IDENTITY]:
        found = checks.get(name, [])
        if len(found) != 1 or found[0].get("status") != "PASS" or found[0].get("required", True) is not True:
            problems.append(f"the quick check {name} is {[c.get('status') for c in found] or 'absent'}, not one required PASS")
    for name in _QUICK_NOT_RUN:
        found = checks.get(name, [])
        if len(found) != 1 or found[0].get("status") != "NOT APPLICABLE":
            problems.append(f"a quick run never runs {name}, but its check is {[c.get('status') for c in found] or 'absent'}")
    counts = results.get("counts") if isinstance(results.get("counts"), dict) else {}
    for key in ("collected", "executed", "journeys_selected", "journeys_passed"):
        if counts.get(key) != 0:
            problems.append(f"a quick run {key} {counts.get(key)!r}, not 0")
    return problems


#: What a scenario's runner must exit with for its verdict to stand (verify.py, check_scenario).
_SCENARIO_EXIT = {"PASS": EXIT_PASS, "FAIL": EXIT_FAIL, "BLOCKED": EXIT_BLOCKED}
SCENARIO_VERDICT = "qualification/verdict.json"


def _scenario_problems(directory: Path, results: dict) -> list[str]:
    """Whether a qualification run's sealed scenario result follows from the scenario's own verdict and its runner's exit.

    The gate seals PASS for a scenario only when its runner exited 0 having written a PASS verdict that bears it out
    (checks, every one passed, and at least one run); FAIL or BLOCKED when the verdict says so; FAIL when a PASS verdict
    came with any other exit or does not bear itself out. A reader takes none of that on trust: the
    verdict must be part of the sealed evidence (so its bytes are the ones the run wrote), readable, about this scenario,
    and it and the recorded exit must lead to the sealed result. A PASS must also have run something: checks, every one
    passed, and at least one run. A run whose scenario never reached a verdict has nothing to compare and is left as
    sealed: it can only be FAIL, BLOCKED or NOT RUN, because a PASS needs a scenario that ended PASS.
    """
    ran = (results.get("qualification") or {}).get("ran")
    if not isinstance(ran, dict) or not ran:
        return []
    if len(ran) != 1:
        return [f"a qualification run that recorded {len(ran)} scenarios"]
    (name, sealed), = ran.items()
    problems: list[str] = []
    checks = [c for c in results.get("checks") or [] if isinstance(c, dict) and c.get("name") == f"scenario:{name}"]
    if len(checks) != 1 or checks[0].get("status") != sealed or checks[0].get("required", True) is not True:
        problems.append(f"scenario {name} is recorded as {sealed} but its check says "
                        f"{[c.get('status') for c in checks] or 'nothing'}")
    stages = [s for s in results.get("stages") or [] if isinstance(s, dict) and s.get("name") == f"qualification:{name}"]
    if len(stages) != 1:
        return problems + [f"scenario {name} has {len(stages)} recorded runs of its runner"]
    ended, code = stages[0].get("ended"), stages[0].get("returncode")
    listed = {item.get("path") for item in results.get("artifacts") or [] if isinstance(item, dict)}
    if SCENARIO_VERDICT not in listed:
        return problems + [f"scenario {name}'s verdict is not part of the sealed evidence"]
    verdict, why = read_scenario_verdict(Path(directory) / SCENARIO_FOLDER)
    if why:
        return problems + [f"scenario {name}'s verdict is missing or unreadable: {why}"]
    if not isinstance(verdict, dict) or verdict.get("scenario") != name:
        return problems + [f"{SCENARIO_VERDICT} is not the verdict of scenario {name}"]
    said = verdict.get("status")
    if not isinstance(said, str) or said not in _SCENARIO_EXIT:
        said = "FAIL"
    unborne = _pass_not_borne_out(name, verdict)
    # A PASS the verdict does not bear out makes FAIL, exactly as a PASS with any other exit does. Until v0.7.2 Phase 9 only
    # the exit was held against it here, so this line answered "that makes PASS" for a verdict with a failed check, and the
    # gate itself sealed such a verdict PASS (P9-03). The gate now records FAIL for it (verify.judge_scenario); this is the
    # same answer, derived here from the sealed evidence. A sealed PASS is refused by the lines below as before.
    stands = said != "PASS" or (ended == "exited" and code == EXIT_PASS and not unborne)
    follows = said if stands else "FAIL"
    if follows != sealed:
        problems.append(f"scenario {name} is sealed {sealed}, but its verdict says {verdict.get('status')!r} and its "
                        f"runner {ended} with exit {code!r}: that makes {follows}")
    if sealed == "PASS":
        problems += unborne
        # v0.8.2 Phase 9B-1F: a scenario with an exact contract is held to it here exactly as the gate held it.
        problems += _exact_retained_problems(directory, results, name, verdict, listed)
    return problems


def _exact_retained_problems(directory: Path, results: dict, name: str, verdict: dict, listed: set) -> list[str]:
    """A sealed PASS of a scenario whose recorded contract is exact (v0.8.2 Phase 9B-1F): the same validator the gate applied
    (:func:`exact_scenario_problems`), over the sealed evidence and only over files the seal covers, and the gate's own
    ``scenario-evidence`` check must be there and PASS. A record without a contract is left as it was sealed: whether it can
    qualify anything now is :func:`qualification_eligibility`'s question, not its authenticity."""
    contract = (results.get("qualification") or {}).get("contract")
    if not isinstance(contract, dict) or exact_contract(contract.get("pass_requires")) is None:
        return []
    if contract.get("scenario") != name:
        return [f"the recorded contract is of scenario {contract.get('scenario')!r}, not {name}"]
    context = contract.get("context") if isinstance(contract.get("context"), dict) else {}
    problems = []
    head = ((results.get("identity") or {}).get("start") or {}).get("head")
    if not head or context.get("head") != head:
        problems.append(f"the recorded contract names HEAD {context.get('head')!r}, the run started at {head!r}")
    evidence = [c for c in results.get("checks") or [] if isinstance(c, dict) and c.get("name") == f"scenario-evidence:{name}"]
    if len(evidence) != 1 or evidence[0].get("status") != "PASS":
        problems.append(f"the gate's own scenario-evidence:{name} check is {[c.get('status') for c in evidence] or 'absent'}")
    sealed = {path[len(SCENARIO_FOLDER) + 1:] for path in listed if isinstance(path, str) and path.startswith(SCENARIO_FOLDER + "/")}
    return problems + exact_scenario_problems(name, verdict, Path(directory) / SCENARIO_FOLDER,
                                              exact_contract(contract["pass_requires"]), context, sealed=sealed,
                                              expectation=contract.get("expectation"))


# --------------------------------------------------------------------------- independent expectations (v0.8.2 Phase 9B-1T)
def expectation_digest(assets) -> str:
    """The SHA-256 of an expectation's assets, canonically serialised (what binds the sealed record to its content)."""
    return hashlib.sha256(json.dumps(assets, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()


def expectation_problems(exact: dict, context: dict, expectation) -> list[str]:
    """Why the independent expectation a contract requires (``exact["expectation"]``, v0.8.2 Phase 9B-1T, Codex's 9B-1S
    findings A1/C1) is not usable for this evidence; ``[]`` when it is. The gate derives it from the candidate's own
    production metadata before the scenario starts, independently of what the scenario reports, and records it beside the
    contract it sealed; it must name the kind the contract requires and be bound to exactly this run's candidate -- its
    HEAD, Git tree, policy digest and semantic identity (*context* and the contract) -- with assets whose canonical SHA-256 it
    states. An expectation the gate could not establish, one bound to another candidate or tree, or one whose content does
    not match its digest refuses the PASS: observations are never judged against themselves. Under a contract of
    ``scenario_semantics.PROVED_EXPECTATIONS`` (v0.8.2 Phase 9B-1U) the assets must also be complete
    (``expectation_content_problems``) and the recorded derivation must show the candidate's committed source alone gave
    them (``derivation_problems``); the gate applies this same function before it starts the scenario."""
    kind = exact.get("expectation")
    if not isinstance(expectation, dict):
        return [f"no independent expectation ({kind}) of the candidate was recorded: the observed identities are anchored "
                "to nothing"]
    if "unavailable" in expectation:
        return [f"no independent expectation ({kind}) of the candidate could be established: "
                f"{str(expectation['unavailable'])[:300]}"]
    problems = []
    if expectation.get("kind") != kind:
        problems.append(f"the expectation is of kind {expectation.get('kind')!r}, the contract requires {kind!r}")
    for key, label in (("head", "HEAD"), ("tree", "Git tree"), ("policy_sha256", "policy")):
        if not context.get(key) or expectation.get(key) != context.get(key):
            problems.append(f"the expectation is bound to {label} {expectation.get(key)!r}, the run is of {context.get(key)!r}")
    if expectation.get("semantics") != exact.get("semantics"):
        problems.append(f"the expectation is bound to the semantic contract {expectation.get('semantics')!r}, "
                        f"not {exact.get('semantics')!r}")
    assets = expectation.get("assets")
    if not isinstance(assets, dict) or assets.get("schema") != kind:
        problems.append("the expectation holds no assets of its kind")
    elif expectation.get("sha256") != expectation_digest(assets):
        problems.append("the expectation's assets are not the ones its recorded SHA-256 names")
    if exact.get("semantics") in scenario_semantics.PROVED_EXPECTATIONS:
        # v0.8.2 Phase 9B-1U (Codex's 9B-1T A1/C1): the same rules before the scenario starts and whenever its record is
        # read -- complete content, and a derivation from the candidate's exact committed source alone.
        if isinstance(assets, dict):
            problems += [f"incomplete: {problem}" for problem in scenario_semantics.expectation_content_problems(assets)]
        problems += [f"unproved: {problem}" for problem in
                     scenario_semantics.derivation_problems(expectation.get("derivation"), context,
                                                           bound_inputs=exact.get("semantics") == scenario_semantics.OPTIONAL_ENGINES)]
    return problems


# --------------------------------------------------------------------------- exact scenario contracts (v0.8.2 Phase 9B-1F)
#: Where a qualification run keeps its scenario's evidence, below the run directory.
SCENARIO_FOLDER = "qualification"
#: The named conditions a contract may attach to a check that is required only sometimes, and what each one reads.
CONTRACT_CONDITIONS = ("candidate-bound",)
#: The other form of condition: one field of the result of a child the contract always requires, equal to a value
#: (Scenario C's route: what the launcher does next depends on the state its offline setup left).
RESULT_CONDITION = ("run", "field", "equals")
_SHA256_TEXT = re.compile(r"[0-9a-f]{64}")


def condition_problem(condition, exact: dict) -> str:
    """``""`` when *condition* is one the validator can judge for *exact*; else why not. A condition is a name of
    :data:`CONTRACT_CONDITIONS`, or ``{"run", "field", "equals"}`` reading one (dotted) field of the result of a child the
    contract always requires -- never of a child that is itself conditional, so no condition rests on another."""
    if isinstance(condition, str):
        return "" if condition in CONTRACT_CONDITIONS else f"the condition {condition!r} is not one this validator knows"
    if not isinstance(condition, dict) or sorted(condition) != sorted(RESULT_CONDITION):
        return f"the condition {condition!r} is neither a known name nor {{run, field, equals}}"
    runs = exact.get("runs") if isinstance(exact.get("runs"), dict) else {}
    conditional = exact.get("conditional_runs") if isinstance(exact.get("conditional_runs"), dict) else {}
    if not isinstance(condition["run"], str) or condition["run"] not in runs or condition["run"] in conditional:
        return f"the condition reads child {condition['run']!r}, which the contract does not always require"
    if not isinstance(condition["field"], str) or not condition["field"]:
        return f"the condition names no field of child {condition['run']!r}"
    return ""


def exact_contract(requires) -> dict | None:
    """The exact contract of a scenario's ``pass_requires``, or ``None`` for a scenario still judged by counts."""
    if isinstance(requires, dict) and isinstance(requires.get("exact"), dict):
        return requires["exact"]
    return None


def contract_checks(exact: dict) -> list[str]:
    """Every check an exact contract requires, in its order: the listed names, then each matrix's prefix-suffix products."""
    names = [name for name in exact.get("checks", []) if isinstance(name, str)]
    for matrix in exact.get("check_matrix", []):
        names += [f"{prefix}{suffix}" for prefix in matrix.get("prefixes", []) for suffix in matrix.get("suffixes", [])]
    return names


def safe_label(label) -> bool:
    """A child run's label is one plain path component (it names the run's own folder under ``runs/``)."""
    return isinstance(label, str) and len(label) <= 80 and bool(_COMPONENT.fullmatch(label)) and not _WINDOWS_RESERVED.fullmatch(label)


def _field(record: dict, dotted: str):
    value = record
    for key in dotted.split("."):
        if not isinstance(value, dict) or key not in value:
            return _MISSING
        value = value[key]
    return value


_MISSING = object()


def _contained_file(folder: Path, relative: str, sealed: set | None) -> tuple[Path | None, str]:
    """``folder/relative`` when it is inside *folder*, reached through no link, a regular file and (for a reader of sealed
    evidence) one the seal covers; else ``(None, why)``. Never follows a path out of the scenario's own folder."""
    parts = relative.split("/")
    if any(part in ("..", ".", "") for part in parts) or any(char in relative for char in ("\\", ":", "\x00")):
        return None, f"{relative!r} lies outside the scenario's folder"
    path = Path(folder).joinpath(*parts)
    if any(is_link(Path(folder).joinpath(*parts[:depth])) for depth in range(len(parts) + 1)):
        return None, f"{relative} is reached through a link"
    if not path.is_file():
        return None, f"{relative} is missing"
    if sealed is not None and Path(relative).as_posix() not in sealed:
        return None, f"{relative} is not part of the sealed evidence"
    return path, ""


def _read_json(folder: Path, relative: str, sealed: set | None):
    path, why = _contained_file(folder, relative, sealed)
    if path is None:
        return _MISSING, why
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except (OSError, RecursionError, ValueError) as exc:
        return _MISSING, f"{relative} is unreadable ({type(exc).__name__})"


def read_scenario_verdict(folder: Path) -> tuple[object, str]:
    """Read the verdict only from the scenario's own unlinked evidence folder."""
    return _read_json(folder, "verdict.json", None)


def exact_scenario_problems(name: str, verdict: dict, folder: Path, exact: dict, context: dict | None, *,
                            sealed: set | None = None, expectation=None) -> list[str]:
    """Why a PASS verdict of a scenario with an exact contract is not accepted; ``[]`` when it is (v0.8.2 Phase 9B-1F).

    The one validator for the gate's acceptance (``verify.scenario_evidence_problems``) and for retained evidence
    (:func:`_scenario_problems`, with *sealed*: the scenario-relative paths the run's seal covers). Nothing is inferred
    from counts. Required:

    * ``identity.json`` names this scenario, the contract's platform, and the HEAD, Git tree and policy digest of *context*
      (what the gate itself measured); each identity section the contract lists is present and consistent (``archive``: the
      Windows archive under ``package/``, its SHA-256 recomputed, of this HEAD and tree, never bound to a candidate it
      contradicts; ``offline_boundary``: a proved per-run egress denial with every control the contract names denied; any
      other section: a non-empty record);
    * every required check exactly once, each PASS, no check the contract does not name, and a conditional check present
      exactly when its condition holds;
    * every required child run exactly once (``runs.json``), under a safe label in its own folder, no other run, the
      verdict's run count equal to it, and each child ended by exiting 0 with a readable ``runs/<label>/result.json``
      whose fields are what the contract says that run must show: a child that failed or timed out is never a pass, while
      a product refusal a cleanly finished child recorded (Scenario C's offline setup) is evidence like any other. A
      conditional run (``conditional_runs``) is present exactly when its condition holds, and judged like the others then.

    A condition (:func:`condition_problem`) is judged from the evidence itself: ``candidate-bound`` from the archive's
    candidate binding, a result condition from the named child's result; one that cannot be judged -- that child's result
    missing, or the field absent -- is a problem, never taken to hold or not to hold.

    v0.8.2 Phase 9B-1S (finding 9B-1F-A1): structure is not enough. A contract that names a semantic identity
    (``semantics``) is also held to it: every claim is derived again from the facts the scenario retained
    (``scenario_semantics.validate``), reading only through this function's contained readers -- for retained evidence, only
    files the seal covers. A contract without one is the 9B-1F contract and is judged as it was sealed; whether such a PASS
    can qualify anything now is :func:`qualification_eligibility`'s question.

    v0.8.2 Phase 9B-1T (Codex's 9B-1S findings A1/C1): consistency is not identity either. A contract that names an
    independent expectation (``expectation``) is also held to the one the gate derived from the candidate's own production
    metadata and recorded with it (*expectation*: the gate's own record, never the scenario's): it must be bound to this
    candidate (:func:`expectation_problems`), and the semantic rules then compare the observations with it exactly.
    """
    problems: list[str] = []
    context = context if isinstance(context, dict) else {}
    bound = None
    if exact.get("expectation"):
        unbound = expectation_problems(exact, context, expectation)
        problems += [f"expectation: {problem}" for problem in unbound]
        bound = None if unbound else expectation["assets"]
    platform = exact.get("platform")
    identity, why = _read_json(folder, "identity.json", sealed)
    if identity is _MISSING or not isinstance(identity, dict):
        problems.append(f"no usable identity.json: {why or 'not an object'}")
        identity = {}
    if "scenario" not in identity:
        problems.append("identity.json names no scenario")
    elif identity["scenario"] != name:
        problems.append(f"identity.json is of scenario {identity['scenario']!r}, not {name}")
    if not platform or identity.get("platform") != platform or context.get("platform") != platform:
        problems.append(f"the scenario ran on platform {identity.get('platform')!r} and the gate on {context.get('platform')!r}; "
                        f"the contract is {platform!r}'s")
    for key, label in (("head", "HEAD"), ("tree", "Git tree"), ("policy_sha256", "policy")):
        if not context.get(key) or identity.get(key) != context.get(key):
            problems.append(f"the scenario measured {label} {identity.get(key)!r}, the gate's run is of {context.get(key)!r}")
    wanted_identity = exact.get("identity", [])
    archive = identity.get("archive") if isinstance(identity.get("archive"), dict) else None
    if "archive" in wanted_identity:
        problems += _archive_problems(folder, archive, context, sealed)
    if "offline_boundary" in wanted_identity:
        boundary = identity.get("offline_boundary") if isinstance(identity.get("offline_boundary"), dict) else {}
        controls = boundary.get("controls") if isinstance(boundary.get("controls"), dict) else {}
        undenied = [c for c in exact.get("offline_boundary_controls", []) if controls.get(c) != "denied"]
        if boundary.get("proved") is not True or not isinstance(boundary.get("name"), str) or not boundary.get("name") or undenied:
            problems.append(f"no proved per-run offline boundary (controls not denied: {undenied}): {boundary or 'none recorded'}")
    for section in [s for s in wanted_identity if s not in ("archive", "offline_boundary")]:
        # v0.8.2 Phase 9B-1F (Group C): any other section the contract lists is part of the evidence (optional-engines: the
        # voices' exact prerequisites and the full reading of every protected file).
        if not isinstance(identity.get(section), dict) or not identity[section]:
            problems.append(f"identity.json has no {section} record")
    # ---- checks: exactly the contract's
    checks = verdict.get("checks") if isinstance(verdict.get("checks"), list) else []
    names = [item["name"] for item in checks if isinstance(item, dict) and isinstance(item.get("name"), str)]
    if len(names) != len(checks):
        problems.append("a check without a name")
    failing = [item.get("name") for item in checks if isinstance(item, dict) and item.get("status") != "PASS"]
    if failing:
        problems.append(f"checks that did not pass: {failing[:8]}")
    seen, repeated = set(), []
    for item in names:
        if item in seen and item not in repeated:
            repeated.append(item)
        seen.add(item)
    if repeated:
        problems.append(f"duplicate check names: {repeated[:8]}")
    required = contract_checks(exact)
    conditional = exact.get("conditional_checks") if isinstance(exact.get("conditional_checks"), dict) else {}
    missing = [n for n in required if n not in seen]
    if missing:
        problems.append(f"required checks are missing: {missing[:8]}")
    foreign = [n for n in names if n not in required and n not in conditional]
    if foreign:
        problems.append(f"checks the contract does not name: {foreign[:8]}")
    # ---- child runs: exactly the contract's, each ended cleanly with the outcome it must show
    specs = exact.get("runs") if isinstance(exact.get("runs"), dict) else {}
    conditional_runs = exact.get("conditional_runs") if isinstance(exact.get("conditional_runs"), dict) else {}
    read: dict = {}  # label -> the child's result, as read here (what a result condition is judged from)
    runs, why = _read_json(folder, "runs.json", sealed)
    if runs is _MISSING or not isinstance(runs, list):
        problems.append(f"no usable runs.json: {why or 'not a list'}")
        runs = []
    if type(verdict.get("runs")) is not int or verdict["runs"] != len(runs):
        problems.append(f"runs.json records {len(runs)} run(s), the verdict counts {verdict.get('runs')!r}")
    labels = [run["label"] for run in runs if isinstance(run, dict) and safe_label(run.get("label"))]
    seen_labels, repeated = set(), []
    for label in labels:
        if label in seen_labels and label not in repeated:
            repeated.append(label)
        seen_labels.add(label)
    if repeated:
        problems.append(f"duplicate child labels: {repeated[:8]}")
    missing = [label for label in specs if label not in seen_labels and label not in conditional_runs]
    if missing:
        problems.append(f"required child runs are missing: {missing[:8]}")
    foreign = [label for label in labels if label not in specs]
    if foreign:
        problems.append(f"child runs the contract does not name: {foreign[:8]}")
    for run in runs:
        if not isinstance(run, dict):
            problems.append(f"a child run record is {type(run).__name__}, not an object")
            continue
        label = run.get("label")
        if not safe_label(label):
            problems.append(f"child label {label!r} is not a safe folder name")
            continue
        if run.get("folder") != label:
            problems.append(f"child {label}'s folder {run.get('folder')!r} is not its own (outside runs/{label})")
            continue
        code = run.get("exit")
        if run.get("ended") != "exited" or type(code) is not int or code != 0:
            problems.append(f"child {label} ended {run.get('ended')!r} with exit {code!r}: a qualification child that did not "
                            f"finish cleanly is never a pass")
        if "no_result" in run:
            problems.append(f"child {label} recorded no result: {str(run.get('no_result'))[:120]}")
        result, why = _read_json(folder, f"runs/{label}/result.json", sealed)
        if result is _MISSING:
            problems.append(f"child {label}: runs/{label}/result.json: {why}")
            continue
        if not isinstance(result, dict):
            problems.append(f"child {label}'s result is not an object")
            continue
        if labels.count(label) == 1:
            read[label] = result
        for key, expected in (specs.get(label) or {}).items():
            found = _field(result, key)
            allowed = expected if isinstance(expected, list) else [expected]
            if found is _MISSING or not any(found == value and type(found) is type(value) for value in allowed):
                problems.append(f"child {label}'s result says {key} = {'nothing' if found is _MISSING else repr(found)[:80]}, "
                                f"the contract requires {expected!r}")
    # ---- what is required only sometimes: present exactly when its condition holds, judged from the evidence
    for kind, items, present in (("check", conditional, seen), ("child run", conditional_runs, seen_labels)):
        for item, condition in items.items():
            unknown = condition_problem(condition, exact)
            if unknown:
                problems.append(f"the contract's condition for {kind} {item!r}: {unknown}")
                continue
            holds = _condition_holds(condition, archive, read)
            if holds is None:
                problems.append(f"the condition {condition!r} of {kind} {item!r} could not be judged: the result it reads "
                                f"is missing or does not have that field")
            elif holds != (item in present):
                detail = (f" (candidate binding {(archive or {}).get('candidate_binding')})" if condition == "candidate-bound"
                          else "")
                problems.append(f"{kind} {item!r} is {'missing' if holds else 'present'} although its condition {condition!r} "
                                f"{'holds' if holds else 'does not hold'}{detail}")
    # ---- what the records say, not only what they are called (v0.8.2 Phase 9B-1S)
    if "semantics" in exact:
        def read_json(relative: str):
            value, why = _read_json(folder, relative, sealed)
            return (None, why) if value is _MISSING else (value, "")

        def read_bytes(relative: str):
            path, why = _contained_file(folder, relative, sealed)
            if path is None:
                return None, why
            try:
                return path.read_bytes(), ""
            except OSError as exc:
                return None, f"{relative} is unreadable ({type(exc).__name__})"

        evidence = scenario_semantics.Evidence(identity=identity, runs=runs, results=read, checks=checks, read_json=read_json,
                                               read_bytes=read_bytes, expectation=bound)
        problems += [f"semantic: {problem}" for problem in scenario_semantics.validate(exact["semantics"], evidence)]
    return problems


def _condition_holds(condition, archive: dict | None, results: dict) -> bool | None:
    """Whether a known condition (:func:`condition_problem`) holds for this evidence, or ``None`` when it cannot be judged."""
    if condition == "candidate-bound":
        binding = (archive or {}).get("candidate_binding")
        return isinstance(binding, dict) and binding.get("matched") is True
    if isinstance(condition, dict):
        result = results.get(condition.get("run"))
        found = _field(result, condition["field"]) if isinstance(result, dict) else _MISSING
        if found is _MISSING:
            return None
        return found == condition["equals"] and type(found) is type(condition["equals"])
    return None


def _archive_problems(folder: Path, archive: dict | None, context: dict, sealed: set | None) -> list[str]:
    """The Windows archive the scenario qualified: named in its identity, kept under ``package/``, of this HEAD and tree, its
    SHA-256 recomputed here, and never one a release candidate of this commit contradicts."""
    if archive is None:
        return ["identity.json names no Windows archive"]
    problems = []
    named = archive.get("archive")
    if not safe_label(named) or not str(named).lower().endswith(".zip"):
        return [f"the archive name {named!r} is not a plain .zip name inside package/"]
    if archive.get("commit") != context.get("head") or not context.get("head"):
        problems.append(f"the archive is of commit {archive.get('commit')!r}, the run is of {context.get('head')!r}")
    if archive.get("tree") != context.get("tree") or not context.get("tree"):
        problems.append(f"the archive is of tree {archive.get('tree')!r}, the run is of {context.get('tree')!r}")
    if type(archive.get("members")) is not int or archive["members"] < 1:
        problems.append(f"the archive records {archive.get('members')!r} members")
    binding = archive.get("candidate_binding")
    if (not isinstance(binding, dict) or "matched" not in binding
            or (binding["matched"] is not True and binding["matched"] is not None)):
        problems.append(f"the archive is not bound to this commit's candidate: {binding}")
    recorded = archive.get("sha256")
    if not isinstance(recorded, str) or not _SHA256_TEXT.fullmatch(recorded):
        problems.append(f"the archive's SHA-256 {recorded!r} is not one")
        return problems
    path, why = _contained_file(folder, f"package/{named}", sealed)
    if path is None:
        problems.append(f"the archive itself: {why}")
    else:
        try:
            actual = sha256_file(path)
        except OSError as exc:
            problems.append(f"the archive package/{named} is unreadable ({type(exc).__name__})")
        else:
            if actual != recorded:
                problems.append(f"the archive package/{named} does not have the recorded SHA-256 {recorded[:16]}")
    return problems


def qualification_eligibility(results: dict, policy: dict) -> list[str]:
    """Why a sealed qualification PASS cannot qualify the current candidate although its own record holds (v0.8.2 Phase 9B-1F).

    Historical authenticity is :func:`read_run_status`'s answer and is never rewritten. For a scenario the CURRENT policy
    judges by an exact contract, a PASS qualifies only when the gate recorded that very contract with it: older evidence
    sealed before the contract existed, or under another contract, stays a historical result. Scenarios still judged by
    counts keep their semantics (``[]``)."""
    qualification = results.get("qualification") if isinstance(results.get("qualification"), dict) else {}
    ran = qualification.get("ran") if isinstance(qualification.get("ran"), dict) else {}
    scenarios = {**(policy.get("scenarios") or {}), **(policy.get("darwin_scenarios") or {})}
    problems = []
    for name, status in ran.items():
        current = (scenarios.get(name) or {}).get("pass_requires")
        if status != "PASS" or exact_contract(current) is None:
            continue
        contract = qualification.get("contract") if isinstance(qualification.get("contract"), dict) else None
        if contract is None or contract.get("scenario") != name:
            problems.append(f"{name}: a historical PASS sealed without the exact contract; it cannot qualify the current "
                            "candidate (rerun the scenario)")
        elif json.dumps(contract.get("pass_requires"), sort_keys=True) != json.dumps(current, sort_keys=True):
            problems.append(f"{name}: the PASS was judged by a contract that is not the current policy's; it cannot qualify "
                            "the current candidate (rerun the scenario)")
    return problems


def _pass_not_borne_out(name: str, verdict: dict) -> list[str]:
    """Why a verdict could not be a PASS whatever it says: no checks, a check that did not pass, or no run."""
    problems = []
    judged = verdict.get("checks")
    if not isinstance(judged, list) or not judged:
        problems.append(f"scenario {name} passed with no checks in its verdict")
    else:
        bad = [c.get("name") if isinstance(c, dict) else repr(c) for c in judged
               if not isinstance(c, dict) or c.get("status") != "PASS"]
        if bad:
            problems.append(f"scenario {name} passed with checks not passed in its verdict: {bad[:8]}")
    runs = verdict.get("runs")
    if isinstance(runs, bool) or not isinstance(runs, int) or runs < 1:
        problems.append(f"scenario {name} passed having made no run ({runs!r})")
    return problems


def read_legacy_evidence_status(directory: Path) -> str:
    """PASS, FAIL, INCOMPLETE or INVALID for an evidence directory written before the v0.7.2 migration.

    Read-only and for the record: these directories stay where they are, under their old schema, and are historical facts
    about their own source. A legacy PASS is never current acceptance of anything, which is why ``--status`` reports it as
    legacy. Only a finalized ``result.json`` with no marker beside it can say PASS.
    """
    directory = Path(directory)
    if (directory / MARKER_NAME).exists() or not (directory / "result.json").is_file():
        return "INCOMPLETE"
    try:
        result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "INVALID"
    if not isinstance(result, dict) or result.get("status") != "COMPLETE" or result.get("result") not in ("PASS", "FAIL"):
        return "INVALID"
    return result["result"]
