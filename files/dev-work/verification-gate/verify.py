#!/usr/bin/env python3
"""verify.py — the one verification gate of the Audiobook Creation Tool.

Run it with the project environment's interpreter, from any directory:

    .venv\\Scripts\\python.exe files/dev-work/verification-gate/verify.py --mode focused --test files/tests/test_cancel_semantics.py [--test <node id>]
    ... --mode <any mode> ... --plan                 resolve and print the execution plan; nothing runs, nothing is written
    ... --mode quick | --mode changed [--base REV] | --mode regression --component ID | --mode focused --feature ID
    ... --mode qualification --scenario NAME | --mode qualification --journey ID [--journey ...] | --mode full
    ... --status files/dev-work/verification-gate/outputs/<run> [--require-current]
    ... --evidence [--test ID] [--journey ID] [--scenario NAME] [--evidence-root DIR]

Every request resolves into one explicit execution plan first (helpers/execution_plan.py, v0.8.2 Phase 1A-1): what was
asked for, what would run, the guards it owes, what is withheld and why, the native, qualification and owner obligations
that stay pending, and the selection gaps that keep a scope incomplete. Nothing is ever selected implicitly: only --mode
full names the complete release partition. Which plans execute, and who may start them, is GATE.md's policy:

  quick          fixed named static checks and a reviewed import smoke. Routine: executes.
  focused        --test selectors or --feature IDs (routine: executes), plus the required
                 guard. A feature's journeys are listed as obligations and never run. --journey is not a focused selector.
  changed        HEAD against staged, unstaged and untracked changes, or --base REV's merge base to HEAD plus those
                 (helpers/git_changes.py), routed through the reverse import closure and the reviewed routes
                 (helpers/selection.py). An unresolved path is a selection gap; nothing widens to the whole suite. No
                 relevant change is NOT RUN. Routine: executes.
  regression     repeatable --component IDs from verification.json, expanded through their features. Routine: executes.
  qualification  exactly one --scenario (executes; owner authorization required) or a set of --journey IDs (plan only).
                 A scenario that needs the network runs only with the --network policy it declares.
  full           the complete release partition: native journeys first, then the whole ordinary suite, every guarded
                 group, deps, docs, docnames, config, the collection partition, the coverage inventory and the gate's
                 self-tests. Owner authorization required; never routine. Not full acceptance or release readiness.
  --evidence     not a run: incremental-verification bookkeeping over the runs already recorded (helpers/evidence_ledger.py).
                 Prints EVIDENCE, never RESULT. Its rerun suggestions are subject to GATE.md like any other command.

Ordinary pytest runs as `python -s -m pytest` in a scrubbed environment (no PYTHONPATH, startup or user-site code, opt-ins
or pytest overrides) under a supervised stage (helpers/winproc.py: deadline, kill-on-close Job or process group, survivors
reported). conftest.py installs the small routine guard (files/tests/routine_effects.py) before any test module is
imported: the routine marker every child inherits, opt-ins scrubbed, network and real model loads refused in-process; the
heavyweight entrypoints refuse themselves under the marker.

The gates of a full run, always in this order and all of them even after a failure:

  acceptance  real Windows input into isolated instances of the real application, real media in and out, judged from outside
            (acceptance_runner.py, helpers/acceptance_report.py). First, because it needs the desktop while someone is at it, and a locked
            session reads BLOCKED, never a pass. Takes over the mouse and keyboard for its few minutes: nothing else should be used meanwhile.
  pytest    files/tests, leaving out the suites of files/tests/guarded_groups.json. Exit 0 alone never passes: the JUnit
            report and the session's own record must exist and agree with it.
  guarded   each group of guarded_groups.json through files/tests/guarded_pytest.py (process-lifetime write, process and
            network protection). A group passes only when pytest passed and the guard saw no unintended production write, no
            unqualified process and no network or model use. Its basetemps stay below files/dev-work/p05b-stage4c because six
            production modules pin that root and its prefixes (Decisions.md, v0.7.2 Phase 2); its reports are copied into
            this run's evidence.
  deps      every uv project (the base and each engine's own) declares only exact pins, and uv lock --check (offline,
            the copy's own uv) proves each uv.lock matches its pyproject.toml.
  docs      Changelog.md and Briefing.md are de-templated, with a real version entry.
  docnames  md-instructions/ holds the five canonical documents under their exact names and nothing else (active plans
            live in files/plans/).
  config    the committed root config.toml parses, every key validates, its version matches, and it states
            [development] developer_mode = false.

Every executed invocation owns one new directory below outputs/, and no other. See results.json, summary.md, start.json,
selection.json (the execution plan), logs/ and reports/ there. outputs/ is ignored and disposable; the next run recreates
it. Runs written by the old gate stay where they are and read as legacy, never as current acceptance.

Exit codes are the contract: 0 PASS for the requested scope, 1 FAIL, 2 BLOCKED (a prerequisite is unavailable), 3 NOT RUN or
incomplete (including no tests executed, a plan printed, or a plan not activated), 64 invalid invocation or configuration,
130 interrupted. Windows error dialogs are turned off for this process and everything it starts before anything starts
(helpers/winproc.py explains why that matters and what can undo it).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
import traceback
from pathlib import Path

GATE_DIR = Path(__file__).resolve().parent
# files/dev-work/verification-gate/verify.py: the repository root is three levels above this folder.
REPO_ROOT = GATE_DIR.parents[2]

_on_path = str(GATE_DIR) in sys.path
if not _on_path:
    sys.path.insert(0, str(GATE_DIR))
from helpers import acceptance_report, coverage_model, evidence_ledger, pytest_reports, runstore, scratch as scratch_store, selection as selection_rules, winproc  # noqa: E402
from helpers import effects as effect_rules, execution_plan, git_changes, routine_context  # noqa: E402
from helpers import inventory as inventory_tools  # noqa: E402
from helpers import candidate_source  # noqa: E402

if not _on_path:
    sys.path.remove(str(GATE_DIR))
#: v0.8.2 Phase 9B-2: reduced heavyweight admission, the one module object routine_context's checks consult.
admission = routine_context.admission_module()
#: v0.8.2 Revision 47 (A5-M): the POSIX stage observer, the same module object winproc and admission load by path.
posix_stage = admission._load_sibling("posix_stage")

SCRIPTS_DIR = REPO_ROOT / "scripts"
# The pytest suite is dev-only and lives under files/tests/ (not shipped).
TESTS_DIR = REPO_ROOT / "files" / "tests"
# TESTS_DIR / GUARDED_SPEC_NAME lists the suites that run only under the guarded runner, their groups and the reviewed
# process sources their run configuration pins. guarded_pytest.py accepts a basetemp and report only below
# REPO_ROOT / GUARDED_SUBDIR (ignored).
GUARDED_SPEC_NAME = "guarded_groups.json"
GUARDED_SUBDIR = Path("files") / "dev-work" / "p05b-stage4c"
MD_DIR = REPO_ROOT / "md-instructions"
CHANGELOG = MD_DIR / "Changelog.md"
BRIEFING = MD_DIR / "Briefing.md"
CONFIG_FILE = REPO_ROOT / "config.toml"
# scripts is the application's import root.
IMPORT_ROOT = SCRIPTS_DIR
# Every run owns one new child of this folder (ignored).
OUTPUTS_ROOT = GATE_DIR / "outputs"
# A run's disposable scratch (pytest basetemp, TEMP, pytest cache) is one new child of this folder, in the system temp folder
# where pytest has always put the suite's scratch. The owner approved this exact root as an exception on 2026-11-06, with the
# conditions helpers/scratch.py keeps (Decisions.md, v0.7.2 Phase 3). Deliberately not inside the repository, measured on HOME-PC.
# Something outside the process briefly holds directories created under the repository, so renaming one fails
# with WinError 5: 7 to 18 of 1,500 there against 0 of 1,500 here, which makes test_venv_recovery fail 2 runs in 6. And inside
# outputs/<run>/ git runs out of path: it is not long-path aware by default and a test's repository needs room for
# .git/objects/xx/<38 hex>.
SCRATCH_ROOT = Path(tempfile.gettempdir()) / "act-gate"
POLICY_FILE = GATE_DIR / "verification.json"
COVERAGE_FILE = GATE_DIR / "coverage.json"
ACCEPTANCE_RUNNER = GATE_DIR / "acceptance_runner.py"
BASELINES_FILE = GATE_DIR / "baselines" / "approved.json"
# Runs of the old gate, under their old schema. Read-only: never moved, rewritten or made current.
LEGACY_EVIDENCE_ROOT = REPO_ROOT / "files" / "dev-work" / "act070-remediation"
# Untracked files can change what is tested only here: a new test, source file or gate helper not yet added. Other
# untracked trees (pytest scratch under files/run-temp/, local notes) are deliberately outside the fingerprint.
FINGERPRINT_UNTRACKED_SCOPES: tuple[str, ...] = (
    "scripts", "files/tests", "files/dev-work/verification-gate", "files/dev-work/feature-map")
# Which identity a path belongs to, first match wins. Documentation is separate so a docs-only commit can truthfully carry
# code evidence forward; everything not named is "other", which never carries. v0.8.2 (R3 evidence finding): GATE.md and the
# published review summaries are documentation, so publishing a report never makes executable evidence stale.
DIGEST_CLASSES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("docs", ("files/dev-work/verification-gate/GATE.md", "files/codex-summary-for-remote-access/")),
    ("policy", ("files/dev-work/verification-gate/", "files/dev-work/feature-map/", "files/tests/guarded_groups.json",
                "pytest.ini", ".gitignore", ".gitattributes")),
    ("tests", ("files/tests/", "files/test-files/")),
    ("locks", ("pyproject.toml", "uv.lock", "scripts/tts/engines/chatterbox/", "scripts/tts/engines/kokoro/",
               "scripts/tts/engines/omnivoice/", "scripts/tts/engines/qwen3/")),
    ("source", ("scripts/", "config.toml", "Setup_and_Run-")),
    ("docs", ("md-instructions/", "files/plans/", "files/release-history/", "files/documentation-history/", "README.md",
              "REPO-STRUCTURE.md")),
)
_OUTPUTS_RELATIVE = "files/dev-work/verification-gate/outputs/"
SCENARIO_NAMES = ("m4b-scaling", "edge-low-memory", "optional-engines", "fresh-windows")
#: v0.8.x P1B (plan 14.3, D9b): the macOS qualification set. fresh-macos is mandatory and has no runner yet (its automation is
#: optional): it reports NOT RUN until the owner's signed run of qualification/fresh_macos_procedure.md exists. Windows' frozen
#: set above is unchanged, so a Windows run never lists a macOS scenario as pending.
DARWIN_SCENARIO_NAMES = ("fresh-macos", "macos-native-dialogs", "macos-visual", "macos-kx10")
#: Where the owner's signed macOS manual evidence lives, one folder per candidate SHA (ignored; never committed).
DARWIN_MANUAL_EVIDENCE = REPO_ROOT / "files" / "dev-work" / "macos-acceptance" / "evidence"


def platform_scenarios() -> tuple[str, ...]:
    return DARWIN_SCENARIO_NAMES if sys.platform == "darwin" else SCENARIO_NAMES
MODES = execution_plan.MODES
GATE_ORDER = ("acceptance", "pytest", "guarded", "deps", "docs", "docnames", "config")
# Never inherited by a stage: each could narrow, extend or redirect what pytest runs without appearing on its command line.
_SCRUBBED_ENV_PREFIXES = ("PYTEST_", "_PYTEST", "ACT_GATE_")
# v0.8.2: startup customization, real-engine opt-ins and destination overrides never reach any stage (R3-01: the stage's
# interpreter starts clean; files/tests/routine_effects.py scrubs the opt-ins again inside pytest).
_SCRUBBED_ENV = {"PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONUSERBASE",
                 "PYTHONEXECUTABLE", "PYTHONPLATLIBDIR", "ACT_P2_EVIDENCE", "ACT_XHE_PROOF_APPLE_CAF", "ACT_MAC_FFMPEG"}
_SCRUBBED_OPT_IN = re.compile(r"^ACT_[A-Z0-9_]*_REAL(_[A-Z0-9_]+)?$")
# Tests at this depth have a stack dumped into the log long before the stall limit ends them. The slowest is about 80 s.
FAULTHANDLER_SECONDS = 600
SUMMARY_BYTES = 1 << 16

# The five permanent documents, and the only entries md-instructions/ may hold (v0.8.2 Phase 0A; it superseded the
# exact-four contract). These names and this casing are a contract: never rename, recase, duplicate or alias them.
# Compared against the real on-disk names, so a case-insensitive filesystem cannot mask a mismatch. Active
# implementation plans live in PLANS_RELATIVE instead, which this check never reads.
CANONICAL_DOCS: tuple[str, ...] = (
    "Briefing.md",
    "Changelog.md",
    "Decisions.md",
    "Feature-Map.md",
    "Handoff.md",
)
PLANS_RELATIVE = "files/plans"

# Lines on this allowlist are exempt from the strict '==' rule. Documented exceptions only — currently none.
PINNING_ALLOWLIST: set[str] = set()

# Markers that betray an un-edited template/placeholder doc.
PLACEHOLDER_MARKERS = (
    "template —",
    "template -",
    "[describe",
    "[e.g.",
    "[list",
    "[what is planned",
    "[x.x.x]",
    "[yyyy-mm-dd",
    "[project name]",
    "[add a short description",
)


def _fail(check: str, detail: str) -> tuple[str, bool, str]:
    return (check, False, detail)


def _pass(check: str, detail: str = "") -> tuple[str, bool, str]:
    return (check, True, detail)


class GuardedSpecError(ValueError):
    """files/tests/guarded_groups.json is missing a part, names a missing suite or lists one twice."""


class PolicyError(ValueError):
    """verification.json or coverage.json is unusable."""


def load_guarded_spec() -> dict | None:
    """The guarded-suite specification, or None when the test tree has none (then nothing is guarded)."""
    path = TESTS_DIR / GUARDED_SPEC_NAME
    if not path.is_file():
        return None
    spec = json.loads(path.read_text(encoding="utf-8"))
    if spec.get("version") != 1 or not spec.get("groups"):
        raise GuardedSpecError(f"{path.name}: unknown version or no groups")
    seen: set[str] = set()
    for group in spec["groups"]:
        name, prefix, modules = group.get("name"), group.get("basetemp_prefix"), group.get("modules")
        if not name or not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*$", name) or not prefix or not modules:
            raise GuardedSpecError(f"{path.name}: group {name!r} needs a name, a basetemp_prefix and modules")
        for module in modules:
            if module in seen:
                raise GuardedSpecError(f"{path.name}: {module} is listed in more than one group")
            if Path(module).name != module or not (TESTS_DIR / module).is_file():
                raise GuardedSpecError(f"{path.name}: {module} is not a test module in {TESTS_DIR}")
            seen.add(module)
    return spec


def guarded_modules() -> list[str]:
    """Every suite the guarded gate runs and the ordinary pytest gate therefore leaves out."""
    spec = load_guarded_spec()
    return [] if spec is None else [m for group in spec["groups"] for m in group["modules"]]


def _ignore_arguments() -> list[str]:
    return [f"--ignore={TESTS_DIR / module}" for module in guarded_modules()]


def _sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


#: v0.8.x P1B (darwin preflight): what the guarded specification pins only for Windows. The Windows venv's reviewed numpy
#: site (``.venv/Lib/...``; guarded_pytest.py honours its rule only when ``os.name == "nt"``) and the Windows shells the
#: guarded runner allows only for Windows fixtures (``cmd /c mklink /J`` junctions, ``tasklist``/``taskkill``,
#: ``powershell``). Elsewhere they are inert, so they are left out of the darwin run's configuration instead of failing it
#: as missing; on Windows every entry is pinned exactly as before.
_WINDOWS_VENV_SITE = ".venv/Lib/"
_WINDOWS_SHELLS = frozenset({"cmd", "powershell", "tasklist", "taskkill"})


def _windows_only_guarded_entry(*, site: str | None = None, tool: str | None = None) -> bool:
    if sys.platform == "win32":
        return False
    return (site is not None and site.startswith(_WINDOWS_VENV_SITE)) or (tool is not None and tool in _WINDOWS_SHELLS)


def guarded_run_config(spec: dict) -> dict:
    """guarded_pytest.py configuration version 1 for this tree: each reviewed process source pinned by its current
    SHA-256 (the tree fingerprint and the runner's own re-check keep it from changing during the run), each tool by
    resolved path and SHA-256. A listed source or tool that is missing fails the gate rather than being dropped."""
    sites = {}
    for relative, functions in spec.get("process_sites", {}).items():
        if _windows_only_guarded_entry(site=relative):
            continue
        path = REPO_ROOT / relative
        if not path.is_file():
            raise GuardedSpecError(f"reviewed process source {relative} is missing")
        sites[relative] = {"sha256": _sha256_of(path), "functions": list(functions)}
    tools = {}
    for name in spec.get("tools", []):
        if _windows_only_guarded_entry(tool=name):
            continue
        found = shutil.which(name)
        if not found:
            raise GuardedSpecError(f"tool {name!r} is not on PATH")
        resolved = Path(found).resolve()
        tools[name] = {"path": str(resolved), "sha256": _sha256_of(resolved)}
    return {"version": 1, "process_sites": sites, "tools": tools}


def _guarded_command(config: Path, report: Path, basetemp: Path, targets: list[str], *, extra=()) -> list[str]:
    """The runner under ``-I -B``. ``targets`` are module names or node ids relative to TESTS_DIR's parent's parent."""
    resolved = [str(TESTS_DIR / target) for target in targets]
    return [sys.executable, "-I", "-B", str(TESTS_DIR / "guarded_pytest.py"), str(config), str(report), *resolved,
            "-q", "-p", "no:cacheprovider", *extra, f"--basetemp={basetemp}"]


def _read_guard_report(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"unreadable": f"{type(exc).__name__}: {exc}"}


def _judge_group(name: str, returncode: int, report: dict, *, require_tests: bool = True) -> tuple[bool, str]:
    """A group passes only on every one of: runner exit 0, pytest exit 0, at least one test passed, none failed
    or errored, no unintended production write, no unqualified process and no network/model use."""
    if "unreadable" in report:
        return False, f"{name}: exit {returncode}, guard report {report['unreadable']}"
    counts = report.get("counts", {})
    problems = []
    if returncode != 0 or report.get("outer_exit") != 0:
        problems.append(f"exit {returncode}/outer {report.get('outer_exit')}")
    if report.get("pytest_exit") != 0:
        problems.append(f"pytest exit {report.get('pytest_exit')}")
    if require_tests and not counts.get("passed"):
        problems.append("no test passed")
    for key in ("failed", "error"):
        if counts.get(key):
            problems.append(f"{counts[key]} {key}")
    for key, label in (("unintended_production_refusals", "unintended production write(s)"),
                       ("unexpected_processes", "unqualified process(es)"),
                       ("network_model_refusals", "network/model refusal(s)")):
        if report.get(key):
            problems.append(f"{len(report[key])} {label}")
    summary = ", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "no counts"
    if problems:
        return False, f"{name}: FAIL ({'; '.join(problems)}; {summary})"
    return True, f"{name}: {summary}"


def check_guarded_specification(membership: dict | None = None) -> tuple[str, bool, str]:
    """The guarded specification is usable, every source and tool it pins exists, and its groups are exactly the membership
    the policy names. Suite membership never changes as a side effect: moving a module takes an edit in both places."""
    try:
        spec = load_guarded_spec()
    except (GuardedSpecError, ValueError) as exc:
        return _fail("guarded", f"guarded-suite specification unusable: {exc}")
    if spec is None:
        return _fail("guarded", f"missing {TESTS_DIR / GUARDED_SPEC_NAME}")
    try:
        guarded_run_config(spec)
    except (GuardedSpecError, OSError) as exc:
        return _fail("guarded", str(exc))
    if membership is not None:
        actual = {group["name"]: list(group["modules"]) for group in spec["groups"]}
        if actual != membership:
            return _fail("guarded", f"guarded_groups.json {actual} differs from the policy's membership {membership}")
    return _pass("guarded", f"{len(spec['groups'])} groups, {len(guarded_modules())} modules")


def uv_projects() -> list[Path]:
    """The app's base project and every engine's own (``tts.engines.registry`` names them). A synthetic gate fixture
    carries no engine registry: its base project is its only one."""
    if not (IMPORT_ROOT / "tts" / "engines" / "registry.py").is_file():
        return [REPO_ROOT]
    if str(IMPORT_ROOT) not in sys.path:
        sys.path.insert(0, str(IMPORT_ROOT))
    from tts.engines import registry

    return [REPO_ROOT] + [REPO_ROOT.joinpath(*item.project.split("/")) for item in registry.DEFINITIONS if item.project]


def _unpinned(entries) -> list[str]:
    """Declared dependencies that are not exactly one ``==`` pin (the marker is not part of the rule)."""
    bad = []
    for entry in entries:
        spec = str(entry).split(";", 1)[0].strip()
        if spec in PINNING_ALLOWLIST:
            continue
        if re.search(r"(>=|<=|~=|!=|>|<)", spec) or "==" not in spec:
            bad.append(str(entry))
    return bad


def _project_name(project: Path) -> str:
    try:
        return project.relative_to(REPO_ROOT).as_posix() or "."
    except ValueError:  # a test's own copy of a project
        return str(project)


def check_requirements(projects: list | None = None) -> tuple[str, bool, str]:
    """Every uv project (the base and each engine's own) declares only exact pins, and its ``uv.lock`` matches its
    ``pyproject.toml`` (``uv lock --check --offline`` through ``shared/uv_runner.py``: no network, nothing written).

    v0.8.2 Phase 5C replaced the check of ``scripts/requirements.txt`` against its hash lock; Phase 6 retired those files.
    The lock check is not run only for a declared synthetic gate fixture (``helpers/routine_context.synthetic_fixture``:
    a test's disposable tree inside routine verification, which carries no uv of its own); the real checkout can never be
    one, and no policy setting turns it off (Phase 6 retired the ``deps.uv_lock_check`` switch).
    *projects*: the project folders to check (default: :func:`uv_projects`; tests pass their own copies)."""
    import tomllib

    try:
        projects = uv_projects() if projects is None else [Path(p) for p in projects]
    except Exception as exc:  # noqa: BLE001 - report, never crash the gate
        return _fail("deps", f"could not read the engine registry: {exc}")
    bad: list[str] = []
    for project in projects:
        name = _project_name(project)
        missing = [f for f in ("pyproject.toml", "uv.lock") if not (project / f).is_file()]
        if missing:
            bad.append(f"{name}: missing {', '.join(missing)}")
            continue
        try:
            data = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
        except ValueError as exc:
            bad.append(f"{name}: pyproject.toml is not valid TOML ({exc})")
            continue
        groups = data.get("dependency-groups", {})
        declared = list(data.get("project", {}).get("dependencies", [])) + [
            entry for group in groups.values() for entry in group if isinstance(entry, str)]
        bad += [f"{name}: {entry!r} (not exactly pinned)" for entry in _unpinned(declared)]
    if bad:
        return _fail("deps", "; ".join(bad[:5]))
    if routine_context.synthetic_fixture(REPO_ROOT) is not None:  # a test's declared tree: no uv of its own
        return _pass("deps", f"{len(projects)} uv project(s) exactly pinned; uv lock --check NOT RUN "
                             "(a declared synthetic gate fixture)")
    from shared import uv_runner

    problem = uv_runner.uv_problem(REPO_ROOT)
    if problem:
        return _fail("deps", f"the pinned uv is not installed in this copy ({problem}); start Setup_and_Run once")
    stale: list[str] = []
    flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {}
    with uv_runner.Operation(REPO_ROOT) as operation:
        env = uv_runner.environment(REPO_ROOT, operation, offline=True)
        for project in projects:
            name = _project_name(project)
            command = uv_runner.lock_command(REPO_ROOT, check=True, project=project) + ["--offline"]
            try:
                proc = subprocess.run(command, env=env, capture_output=True, text=True, encoding="utf-8",
                                      errors="replace", timeout=120, stdin=subprocess.DEVNULL, **flags)
            except (OSError, subprocess.TimeoutExpired) as exc:
                stale.append(f"{name}: uv could not check it ({exc})")
                continue
            if proc.returncode != 0:
                lines = [line.strip() for line in (proc.stderr + proc.stdout).splitlines() if line.strip()]
                stale.append(f"{name}: {lines[-1] if lines else f'exit {proc.returncode}'}")
    if stale:
        return _fail("deps", "uv.lock does not match pyproject.toml: " + "; ".join(stale[:5]))
    return _pass("deps", f"{len(projects)} uv projects exactly pinned; every uv.lock matches its pyproject.toml "
                         "(uv lock --check, offline)")


def _is_templated(text: str) -> str | None:
    low = text.lower()
    for marker in PLACEHOLDER_MARKERS:
        if marker in low:
            return marker
    return None


def check_docs() -> tuple[str, bool, str]:
    if not CHANGELOG.exists():
        return _fail("docs", f"missing {CHANGELOG}")
    if not BRIEFING.exists():
        return _fail("docs", f"missing {BRIEFING}")

    changelog = CHANGELOG.read_text(encoding="utf-8")
    briefing = BRIEFING.read_text(encoding="utf-8")

    marker = _is_templated(changelog)
    if marker:
        return _fail("docs", f"Changelog.md still has placeholder marker {marker!r}")
    marker = _is_templated(briefing)
    if marker:
        return _fail("docs", f"Briefing.md still has placeholder marker {marker!r}")

    # Require a real version entry: '## [X.Y.Z] - DATE' or '## vX.Y.Z'.
    if not re.search(r"^##\s*\[?v?\d+\.\d+\.\d+\]?", changelog, re.MULTILINE):
        return _fail("docs", "Changelog.md has no real version entry (## [X.Y.Z])")

    return _pass("docs", "Changelog.md + Briefing.md de-templated, version entry present")


def check_doc_names(md_dir: Path | None = None) -> tuple[str, bool, str]:
    """Only the five canonical files exist, under EXACTLY those names.

    Anything else in ``md-instructions/`` fails, an active plan included: plans belong in ``files/plans/``.

    ``os.listdir`` is used rather than ``Path.exists`` on purpose. On Windows a
    path lookup is case-insensitive, so ``md-instructions/CHANGELOG.md`` reports
    as existing even when the file on disk is ``Changelog.md`` — which is how a
    stale reference survived here undetected. Comparing the real directory
    entries as exact strings is the only check that behaves the same on NTFS,
    APFS and a case-sensitive Linux filesystem.

    ``md_dir`` exists so the test suite can point the check at a temporary tree
    that actually contains an alias — something a case-insensitive filesystem
    will not let us stage inside the real repository.
    """
    md_dir = MD_DIR if md_dir is None else Path(md_dir)
    if not md_dir.is_dir():
        return _fail("docnames", f"missing {md_dir}")
    entries = sorted(os.listdir(md_dir))
    problems: list[str] = []

    missing = [name for name in CANONICAL_DOCS if name not in entries]
    if missing:
        problems.append("missing canonical file(s): " + ", ".join(missing))

    canonical_lower = {name.lower(): name for name in CANONICAL_DOCS}
    for entry in entries:
        canonical = canonical_lower.get(entry.lower())
        if canonical is not None and entry != canonical:
            problems.append(f"forbidden alias {entry!r} (the canonical name is {canonical!r})")

    unexpected = [name for name in entries if name not in CANONICAL_DOCS]
    if unexpected:
        problems.append("unexpected entry(s): " + ", ".join(unexpected)
                        + f" (active plans belong in {PLANS_RELATIVE}/)")
    nonfiles = [name for name in CANONICAL_DOCS
                if name in entries and not (md_dir / name).is_file()]
    if nonfiles:
        problems.append("canonical name is not a file: " + ", ".join(nonfiles))

    if problems:
        return _fail("docnames", "; ".join(problems))
    return _pass(
        "docnames",
        f"exactly {len(CANONICAL_DOCS)} canonical files, no aliases or extra entries",
    )


def check_config(
    config_file: Path | None = None, repo_root: Path | None = None
) -> tuple[str, bool, str]:
    """The committed root config.toml parses and every key validates.

    Reuses the application's own loader so there is one set of rules rather than
    two that can drift. The runtime *tolerates* a bad value (it falls back and
    warns, so a user's hand-edit can never stop the app from starting); the
    repository gate does the opposite and fails on any diagnostic, because a
    committed file that needs a fallback is a defect we are shipping.

    The two arguments exist so the suite can prove that against a temporary
    invalid file without editing the committed one.
    """
    config_file = CONFIG_FILE if config_file is None else Path(config_file)
    repo_root = REPO_ROOT if repo_root is None else Path(repo_root)
    if not config_file.is_file():
        return _fail("config", f"missing {config_file}")
    if str(IMPORT_ROOT) not in sys.path:
        sys.path.insert(0, str(IMPORT_ROOT))
    try:
        from shared import config as shared_config
        from shared.version import VERSION
    except Exception as exc:  # noqa: BLE001 - report, never crash the gate
        return _fail("config", f"could not import the configuration loader: {exc}")

    effective = shared_config.load(
        config_path=config_file,
        settings_data={},          # the committed file is judged on its own
        repo_root=repo_root,
    )
    if effective.diagnostics:
        detail = "; ".join(d.summary_line() for d in effective.diagnostics)
        return _fail("config", detail)
    if effective.project.version != VERSION:
        return _fail(
            "config",
            f"project.version {effective.project.version!r} != version.py {VERSION!r}",
        )
    # v0.7.0 P03D: the shipped value is an explicit false. A developer who switched it on locally restores their own
    # edit before a checkpoint; a deleted line would silently stop documenting the setting.
    if effective.development.developer_mode:
        return _fail("config", "developer_mode = true must never be committed; set it back to false under [development]")
    if effective.source_of("development.developer_mode") != shared_config.SOURCE_TOML:
        return _fail("config", "config.toml must state developer_mode = false under [development]")
    return _pass(
        "config",
        f"config.toml valid; version {effective.project.version}, "
        f"platforms {', '.join(effective.project.platforms)}",
    )


def _static_gates():
    """The four gates after the suites. Looked up at call time so a test can stand one in for a synthetic one."""
    return [("deps", check_requirements), ("docs", check_docs), ("docnames", check_doc_names), ("config", check_config)]


_LINK = re.compile(r"\]\(([^)\s]+)\)")


def check_doc_links() -> tuple[str, bool, str]:
    """Relative links of the permanent documents, GATE.md and the active plan resolve to existing paths (quick, v0.8.2)."""
    sources = [MD_DIR / name for name in CANONICAL_DOCS] + [GATE_DIR / "GATE.md",
                                                            REPO_ROOT / PLANS_RELATIVE / "Developer-Experience-Upgrade.md"]
    broken = []
    for source in sources:
        if not source.is_file():
            continue  # a missing permanent document is docnames' finding; a tree without the plan has nothing to check
        for match in _LINK.finditer(source.read_text(encoding="utf-8", errors="replace")):
            target = match.group(1).split("#", 1)[0]
            if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
                continue
            if not (source.parent / target).exists():
                broken.append(f"{source.relative_to(REPO_ROOT).as_posix()} -> {target}")
    return ("doc-links", not broken, f"broken relative link(s): {broken[:6]}" if broken else
            f"every relative link of {len(sources)} document(s) resolves")


def check_json_validity() -> tuple[str, bool, str]:
    """The gate's policy files parse, and the committed config.toml parses (quick, v0.8.2)."""
    import tomllib

    problems = []
    for path in (POLICY_FILE, COVERAGE_FILE, TESTS_DIR / "guarded_groups.json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{path.name}: {exc}")
    try:
        tomllib.loads((REPO_ROOT / "config.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"config.toml: {exc}")
    return ("json-validity", not problems, "; ".join(problems) if problems else "policy JSON and config.toml parse")


def _quick_gates():
    """Every static check a plan may name, by its verification.json id (import-smoke runs as a supervised stage)."""
    return dict(_static_gates() + [("doc-links", check_doc_links), ("json-validity", check_json_validity)])


# --------------------------------------------------------------------------- #
# The identity of what is being tested
# --------------------------------------------------------------------------- #
def _git(repo_root: Path, *args: str) -> str:
    # --no-optional-locks: fingerprinting must not even refresh the index.
    proc = subprocess.run(
        ["git", "--no-optional-locks", *args],
        cwd=str(repo_root),
        capture_output=True,
        check=True,
    )
    return proc.stdout.decode("utf-8", "surrogateescape")


def _digest_class(relative: str) -> str:
    for name, prefixes in DIGEST_CLASSES:
        if any(relative == prefix or relative.startswith(prefix) for prefix in prefixes):
            return name
    return "other"


def _local_only() -> list | None:
    """The owner-declared local-only entries of the policy (Phase 1A-1 R2, C2), or None when the policy is unavailable,
    malformed or lacks them (R3): never an empty list standing in for "nothing is private". Every reader that is handed None
    withholds what it would read (tree_fingerprint, blob_map, the argv record), and the run stops at its own policy check."""
    try:
        return list(load_policy()["changed"]["local_only"])
    except (PolicyError, KeyError, TypeError):
        return None


_DIGEST_KEYS = ("sha256", "source_digest", "test_digest", "policy_digest", "locks_digest", "docs_digest", "other_digest")


def _withheld_identity(privacy: str, error: str, *, available: bool = True, **facts) -> dict:
    """A fingerprint that captured nothing (Phase 1A-1 R3, C2): no digest, no path name -- only its state, a count and a
    fixed reason. ``privacy`` is ``unavailable`` (no usable local-only policy), ``violation`` (tracked local-only paths) or
    ``linked`` (a tracked or in-scope path is a link or lies below one). runstore.compare_identity never calls it current."""
    return {"available": available, "privacy": privacy, "error": error, **{key: None for key in _DIGEST_KEYS},
            "head": None, "branch": None, "tracked_files": None, "private_tracked": None, "untracked_in_scope": [],
            "untracked_scopes": list(FINGERPRINT_UNTRACKED_SCOPES), "dirty_tracked": [], "deleted_tracked": [], **facts}


def tree_fingerprint(repo_root: Path | None = None, *, local_only=None) -> dict:
    """SHA-256 over the working-tree bytes of what the suite tests, as a whole and per class.

    The starting commit alone does not identify the tested tree when edits are uncommitted (plan §13.3), so this hashes
    what is on disk: every tracked file, plus untracked, non-ignored files in FINGERPRINT_UNTRACKED_SCOPES. A tracked file
    missing from the working tree is recorded as deleted, not skipped. Read-only: no index refresh, no objects written.
    outputs/ is excluded even if the ignore rules were damaged, since this run is writing there.

    Phase 1A-1 R3 (C2), in this order and before anything is read: without a usable local-only policy (``local_only`` None
    and the policy unavailable, or malformed) nothing is asked of Git at all (``available`` False, ``privacy``
    ``unavailable``); a tracked local-only path stops the capture (``violation``: a count, no digest, no status); a tracked
    or in-scope path that is a link or lies below one stops it too (``linked``). Only then does Git compare working files
    (``status``, without rename detection), and every byte hashed here is read through the no-follow inventory.
    """
    repo_root = REPO_ROOT if repo_root is None else Path(repo_root)
    local_only = _local_only() if local_only is None else local_only
    try:
        git_changes.require_policy(local_only)
    except git_changes.PrivacyViolation:
        return _withheld_identity("unavailable", "the owner-declared local-only policy is unavailable or malformed: nothing "
                                                 "was read or named", available=False)
    inventory = git_changes.repo_files.Inventory(Path(os.path.abspath(repo_root)))
    try:
        # Phase 1A-1 R2 (C2): owner-private paths are filtered out of every listing before any file is read or named.
        private = git_changes.private_predicate(local_only, case_sensitive=inventory.case_sensitive)
        listed = [p for p in _git(repo_root, "ls-files", "-z", "--cached").split("\0") if p]
        tracked = {p for p in listed if not private(p)}
        private_tracked = len(listed) - len(tracked)
        if private_tracked:
            return _withheld_identity("violation", f"{private_tracked} tracked path(s) at owner-declared local-only entries "
                                                   "(names withheld): nothing was read", private_tracked=private_tracked)
        untracked = {p for p in _git(repo_root, "ls-files", "-z", "--others", "--exclude-standard",
                                     "--", *FINGERPRINT_UNTRACKED_SCOPES).split("\0") if p and not private(p)}
        linked = git_changes.linked_count(inventory, sorted(tracked | {p for p in untracked
                                                                       if not p.startswith(_OUTPUTS_RELATIVE)}))
        if linked:
            return _withheld_identity("linked", f"{linked} tracked or in-scope path(s) are links or lie below one (names "
                                                "withheld): nothing was read through them", private_tracked=0,
                                      linked_paths=linked)
        fields = _git(repo_root, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--no-renames").split("\0")
        status, index = [], 0
        while index < len(fields):
            entry = fields[index]
            index += 1
            if not entry:
                continue
            code, path = entry[:2], entry[3:]
            if code[0] in "RC" and index < len(fields):
                index += 1  # the rename's source path follows; never named when private
            if not private(path):
                status.append(f"{code} {path}")
        try:
            head = _git(repo_root, "rev-parse", "--verify", "HEAD").strip()
        except subprocess.CalledProcessError:
            head = None  # a repository with no commit yet
        try:
            branch = _git(repo_root, "rev-parse", "--abbrev-ref", "HEAD").strip()
        except subprocess.CalledProcessError:
            branch = None
    except (OSError, subprocess.CalledProcessError) as exc:
        # Neither Git's stderr nor its argv is echoed: they can name paths (R3, C2).
        code = getattr(exc, "returncode", None)
        return {"available": False, "error": f"{type(exc).__name__}" + (f": git exited {code}" if code is not None else "")}
    digest = hashlib.sha256()
    classes = {name: hashlib.sha256() for name, _prefixes in DIGEST_CLASSES}
    classes["other"] = hashlib.sha256()
    deleted: list[str] = []
    unreadable = 0
    for relative in sorted(tracked | untracked):
        if relative.startswith(_OUTPUTS_RELATIVE):
            continue
        _spelled, kind, _detail = inventory.canonical(relative)
        if kind == git_changes.repo_files.FILE:
            try:
                content = hashlib.sha256(inventory.read_bytes(relative)).hexdigest()
            except OSError:
                content = "<unreadable>"
                unreadable += 1
        elif kind == git_changes.repo_files.MISSING:
            content = "<deleted>"
            deleted.append(relative)
        else:
            content = f"<{kind}>"
        line = relative.encode("utf-8", "surrogateescape") + b"\0" + content.encode("ascii") + b"\n"
        digest.update(line)
        classes[_digest_class(relative)].update(line)
    return {
        "available": True,
        "privacy": "ok",
        "sha256": digest.hexdigest(),
        "head": head,
        "branch": branch,
        "tracked_files": len(tracked),
        "private_tracked": private_tracked,
        "untracked_in_scope": sorted(untracked),
        "untracked_scopes": list(FINGERPRINT_UNTRACKED_SCOPES),
        "dirty_tracked": status,
        "deleted_tracked": deleted,
        **({"unreadable": unreadable} if unreadable else {}),
        "source_digest": classes["source"].hexdigest(),
        "test_digest": classes["tests"].hexdigest(),
        "policy_digest": classes["policy"].hexdigest(),
        "locks_digest": classes["locks"].hexdigest(),
        "docs_digest": classes["docs"].hexdigest(),
        "other_digest": classes["other"].hexdigest(),
    }


def _ffmpeg_identity() -> str | None:
    """The pinned FFmpeg's recorded hash, or None when this checkout has no proved pair."""
    try:
        state = json.loads((REPO_ROOT / "files" / "runtime-data" / "ffmpeg-state.json").read_text(encoding="utf-8"))
        return state["pair"]["ffmpeg"]["sha256"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _tk_identity() -> str | None:
    try:
        import tkinter

        return str(tkinter.Tcl().eval("info patchlevel"))
    except Exception:  # noqa: BLE001 - recorded as absent, never a reason for the gate to stop
        return None


def environment_identity() -> dict:
    mode = winproc.error_mode()
    try:
        pytest_version = importlib.metadata.version("pytest")
    except importlib.metadata.PackageNotFoundError:
        pytest_version = None
    return {
        "os_build": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version,
        "executable": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "sys_platform": sys.platform,
        "tk": _tk_identity(),
        "pytest": pytest_version,
        "ffmpeg_sha256": _ffmpeg_identity(),
        "error_mode": None if mode is None else hex(mode),
        "interactive_desktop": winproc.interactive_desktop(),
    }


# --------------------------------------------------------------------------- #
# Policy
# --------------------------------------------------------------------------- #
def load_policy(path: Path | None = None) -> dict:
    path = POLICY_FILE if path is None else Path(path)
    try:
        policy = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PolicyError(f"{path.name} is unusable: {type(exc).__name__}: {exc}") from None
    if not isinstance(policy, dict) or policy.get("schema_version") != 1:
        raise PolicyError(f"{path.name}: unknown schema")
    for key in ("stages", "process", "scenarios", "inventory", "later_phase_requirements", "skip_policy", "focused",
                "changed", "required_self_tests"):
        if key not in policy:
            raise PolicyError(f"{path.name}: missing {key!r}")
    # Phase 1A-1 R3 (C2): the owner's local-only declaration is mandatory. Absent or malformed, nothing can tell a private
    # path from a public one, so the policy is unusable -- never "nothing is private".
    try:
        git_changes.require_policy(policy["changed"].get("local_only") if isinstance(policy["changed"], dict) else None)
    except git_changes.PrivacyViolation:
        raise PolicyError(f"{path.name}: changed.local_only is missing or malformed: owner-private paths cannot be "
                          "established") from None
    if set(policy["scenarios"]) != set(SCENARIO_NAMES):
        raise PolicyError(f"{path.name}: scenarios {sorted(policy['scenarios'])} are not the frozen {sorted(SCENARIO_NAMES)}")
    if sys.platform == "darwin":
        darwin = policy.get("darwin_scenarios", {})
        if set(darwin) != set(DARWIN_SCENARIO_NAMES):
            raise PolicyError(f"{path.name}: darwin_scenarios {sorted(darwin)} are not the frozen {sorted(DARWIN_SCENARIO_NAMES)}")
        acceptance = policy.get("acceptance", {})
        problems = acceptance_report.darwin_map_problems(acceptance.get("darwin_map"), acceptance.get("required_scenarios", []),
                                                         acceptance.get("optional_scenarios", []))
        if problems:
            raise PolicyError(f"{path.name}: acceptance.darwin_map: {'; '.join(problems[:5])}")
    for rules in policy["skip_policy"].values():
        for rule in rules:
            try:
                re.compile(rule["pattern"])
            except (KeyError, re.error) as exc:
                raise PolicyError(f"{path.name}: bad skip rule {rule}: {exc}") from None
            if "nodeids" in rule:
                nodeids = rule["nodeids"]
                if (not isinstance(nodeids, list) or not nodeids
                        or any(not isinstance(nodeid, str) or not nodeid for nodeid in nodeids)
                        or len(set(nodeids)) != len(nodeids)):
                    raise PolicyError(f"{path.name}: skip rule {rule['id']} needs a nonempty list of unique node IDs")
    return policy


def load_coverage(path: Path | None = None) -> dict:
    path = COVERAGE_FILE if path is None else Path(path)
    try:
        coverage = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PolicyError(f"{path.name} is unusable: {type(exc).__name__}: {exc}") from None
    ids = [feature.get("id") for feature in coverage.get("features", [])]
    if len(ids) != len(set(ids)) or not all(ids):
        raise PolicyError(f"{path.name}: feature ids must be present and unique")
    return coverage


def coverage_problems(coverage: dict) -> list[str]:
    """The seed's own honesty: every test module and source it names must exist. It proves nothing about coverage."""
    problems = []
    for feature in coverage.get("features", []):
        for selector in feature.get("selection", []):
            if not (REPO_ROOT / selector).is_file():
                problems.append(f"{feature['id']} selects {selector}, which does not exist")
        for source in feature.get("source", []):
            if not (REPO_ROOT / source["path"]).is_file():
                problems.append(f"{feature['id']} names source {source['path']}, which does not exist")
    return problems


# --------------------------------------------------------------------------- #
# One gate run
# --------------------------------------------------------------------------- #
def _ordinary_scope(targets) -> list[str]:
    """An explicit plan's ordinary selectors. Only the full plan's ``ORDINARY_PARTITION`` stands for the whole ordinary suite
    (every test module except the guarded ones); there is no implicit "everything" (v0.8.2 Phase 1A-1)."""
    targets = list(targets)
    if not targets:
        raise ValueError("an empty ordinary selection has no pytest command")
    if targets == [execution_plan.ORDINARY_PARTITION]:
        return [str(TESTS_DIR), *_ignore_arguments()]
    if execution_plan.ORDINARY_PARTITION in targets:
        raise ValueError("the release partition cannot be combined with other selectors")
    # Phase 1A-1 R1 (H4): independently of the plan, no guarded member reaches ordinary pytest, in any spelling (a case
    # variant names the same file on NTFS and APFS) and with or without a node.
    guarded = {module.casefold() for module in guarded_modules()}
    for target in targets:
        module = str(target).split("::", 1)[0].replace("\\", "/").rsplit("/", 1)[-1]
        if module.casefold() in guarded:
            raise ValueError(f"{target}: a guarded module runs only under its guarded group, never in ordinary pytest")
    return targets


def _pytest_prefix() -> list[str]:
    """Ordinary pytest: this interpreter, unbuffered, without the user site directory, in the scrubbed stage environment."""
    return [sys.executable, "-u", "-s", "-m", "pytest"]


def _pytest_command(junit_xml: Path, *, token: str, basetemp: Path, cache: Path, targets) -> list[str]:
    """The plan's ordinary scope plus reporting and this run's own scratch. Nothing narrows it."""
    scope = _ordinary_scope(targets)
    return [*_pytest_prefix(), *scope, "-q", "-ra", f"--junitxml={junit_xml}",
            "-o", f"junit_suite_name={token}", f"--basetemp={basetemp}", "-o", f"cache_dir={cache}",
            "-o", f"faulthandler_timeout={FAULTHANDLER_SECONDS}"]


def _collect_command(*, token: str, basetemp: Path, cache: Path, targets) -> list[str]:
    scope = _ordinary_scope(targets)
    return [*_pytest_prefix(), *scope, "--collect-only", "-q",
            f"--basetemp={basetemp}", "-o", f"cache_dir={cache}", "-o", f"junit_suite_name={token}"]


def _dialog_probe_source(stub: Path) -> str:
    return ("import ctypes,json,subprocess,sys\n"
            "mode=ctypes.WinDLL('kernel32').GetErrorMode()\n"
            "if not mode&1:\n"
            "    print(json.dumps({'mode':hex(mode),'refused':True}));sys.exit(0)\n"
            "try:\n"
            f"    subprocess.run([{str(stub)!r}],capture_output=True,timeout=20)\n"
            "    print(json.dumps({'mode':hex(mode),'started':True}))\n"
            "except OSError as e:\n"
            "    print(json.dumps({'mode':hex(mode),'winerror':getattr(e,'winerror',None)}))\n")


class GateRun:
    """Everything one invocation does between reserving its directory and finalizing its result."""

    def __init__(self, args, argv: list[str], record: runstore.RunRecord, established: dict,
                 plan: execution_plan.ExecutionPlan | None = None, plan_error: str | None = None) -> None:
        self.args = args
        #: The execution plan resolved before this run existed (v0.8.2 Phase 1A-1); validated again before anything runs.
        self.plan = plan
        #: Why no plan could be resolved (the policy or the guarded specification was unusable); preflight names it first.
        self.plan_error = plan_error
        self.argv = argv
        self.record = record
        self.established = established
        self.directory = record.directory
        self.checks: list[dict] = []
        self.stages: list[dict] = []
        self.probes: dict[str, pytest_reports.Probe] = {}
        self.collected_ordinary: list[str] | None = None
        self.collected_guarded: dict[str, list[str]] = {}
        self.current_gate: str | None = None
        self.lifecycle = "created"
        self.policy: dict = {}
        self.coverage: dict | None = None
        self.identity_start: dict = {}
        self.environment: dict = {}
        self.started_at = runstore.now_utc()
        self.began = time.monotonic()
        self.temp_trees: list[tuple[Path, Path]] = []
        self.module_skips: set[str] = set()
        self.cleanup_violations: list[dict] = []
        self.guarded_work: tuple[Path, str] | None = None
        self.scratch_root: Path | None = None
        self.invocation_error: str | None = None
        self.scope = {"platform": sys.platform, "profile": args.mode, "full_acceptance": False}
        self.acceptance: acceptance_report.Judgement | None = None
        self.coverage_result: coverage_model.CoverageResult | None = None
        #: Qualification scenarios this run executed, and their verdicts.
        self.qualified: dict[str, str] = {}
        #: The contract the scenario's PASS was judged by, with what the gate measured (v0.8.2 Phase 9B-1F): sealed with the
        #: result, so the reader of retained evidence applies the same contract (runstore._scenario_problems).
        self.scenario_contract: dict | None = None
        #: v0.8.2 Phase 9B-1T: the independent expectation the gate established before the scenario started, if its contract
        #: names one (recorded with the contract; never the scenario's own word).
        self.scenario_expectation: dict | None = None
        #: v0.8.2 Phase 9B-2: the admitted heavyweight attempt this run holds (full, qualification --scenario), if any.
        self.attempt = None

    # ------------------------------------------------------------------ bookkeeping
    def enter(self, lifecycle: str) -> None:
        self.lifecycle = lifecycle
        self.record.log(f"lifecycle: {lifecycle}")
        self.mark()

    def mark(self) -> None:
        self.record.mark(self.lifecycle, reason="started; no normal completion has been recorded",
                         started_at=self.started_at, current_gate=self.current_gate)

    def check(self, name: str, status: str, detail: str = "", *, required: bool = True, **facts) -> dict:
        entry = {"name": name, "status": status, "required": required, "detail": detail, **facts}
        self.checks.append(entry)
        self.record.log(f"check {name}: {status} - {detail}")
        return entry

    def budget(self, stage: str) -> dict:
        return {**self.policy.get("process", {}), **self.policy.get("stages", {}).get(stage, {})}

    def supervise(self, stage: str, argv, *, log: Path, env: dict, progress=()) -> winproc.ChildResult:
        budget = self.budget(stage)
        binding = observer = None
        if self.attempt is not None:
            # v0.8.2 Phase 9B-2: inside an admitted attempt every stage is recorded before it starts and runs in its own
            # named kill-on-close job; its children prove membership of that job to use the stage's permissions. A stage
            # the attempt does not admit, or one past its deadline, never starts (admission.Refused -> BLOCKED).
            current = tree_fingerprint(local_only=_local_only())
            if (current.get("head") != self.attempt.record["identity"]["head"]
                    or current.get("sha256") != self.attempt.record["identity"]["fingerprint"]
                    or current.get("privacy") != "ok" or current.get("unreadable")
                    or current.get("dirty_tracked") or current.get("untracked_in_scope")):
                raise admission.Refused("mismatch", f"the admitted candidate changed before launching stage {stage}")
            registry = None
            if not winproc.IS_WINDOWS:
                # Revision 47 (A5-M): the stage's observer serves intentional detachments from this private registry.
                registry = self.scratch(f"a{len(self.attempt.record['stages'])}") / "reg"
            binding = self.attempt.bind_stage(stage, argv, registry=registry)
            env = {**env, **binding.env}
            if registry is not None:
                observer = posix_stage.StageObserver(
                    registry, binding.env[admission.STAGE_ENV],
                    lambda kind, entry, _binding=binding: self.attempt.posix_event(_binding, kind, entry),
                    log=self.record.log)
            self.record.log(f"{log.stem}: admitted stage {binding.index} ({stage}) of attempt {self.attempt.id}, "
                            f"{'job ' + binding.job if binding.job else 'POSIX session observer ' + str(registry)}")

        def started(result: winproc.ChildResult) -> None:
            self.record.log(f"{log.stem} child started, pid {result.pid}, ownership {result.ownership}, "
                            f"error mode {result.error_mode_at_launch}")
            if binding is not None:
                if winproc.IS_WINDOWS:
                    self.attempt.stage_started(binding, result.pid)
                else:
                    self.attempt.stage_started(binding, result.pid, leader=(result.posix or {}).get("leader"))

        if binding is not None:
            self.attempt.begin_launch(binding)
        try:
            result = winproc.run_supervised(
                argv, log_path=log, cwd=REPO_ROOT, env=env, timeout=budget.get("timeout_seconds", 600),
                stall=budget.get("stall_seconds"), progress_paths=progress, drain=budget.get("drain_seconds", 15),
                kill_wait=budget.get("kill_wait_seconds", 20), on_start=started,
                job_name=binding.job if binding is not None else None,
                execution_end=binding.execution_end if binding is not None else None, observer=observer)
        except winproc.JobUnavailable as exc:
            if binding is not None:
                started_stage = self.attempt.record["stages"][binding.index]
                self.attempt.stage_ended(binding, {"ended": "not-started", "error": str(exc), "remaining": [],
                                                   "survivors": [], "job_closed": exc.job_closed,
                                                   "pid": started_stage.get("pid"), "start_clean": exc.clean})
            raise
        if binding is not None:
            outcome = {"ended": result.ended, "returncode": result.returncode, "pid": result.pid,
                       "seconds": round(result.seconds, 3), "remaining": result.remaining,
                       "survivors": result.survivors, "job_closed": result.job_closed}
            if not winproc.IS_WINDOWS:
                outcome.update(posix=result.posix, doubts=result.doubts)
            self.attempt.stage_ended(binding, outcome)
        self.record.log(f"{log.stem} child pid {result.pid} ended: {result.ended}, exit {result.returncode}, "
                        f"{result.seconds:.1f}s, remaining {result.remaining}, survivors {result.survivors}"
                        + (f", doubts {result.doubts}" if result.doubts else ""))
        return result

    def stage_env(self, temp: Path, *, probe: Path | None = None, token: str = "") -> dict:
        env = {key: value for key, value in os.environ.items()
               if key.upper() not in _SCRUBBED_ENV and not key.upper().startswith(_SCRUBBED_ENV_PREFIXES)
               and key.upper() != admission.STAGE_ENV and not _SCRUBBED_OPT_IN.match(key.upper())}
        env.update(TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp))
        if probe is not None:
            env.update(ACT_GATE_PROBE=str(probe), ACT_GATE_TOKEN=token)
        return env

    def scratch(self, name: str) -> Path:
        """A disposable folder of this run. Short on purpose: see SCRATCH_ROOT."""
        if self.scratch_root is None:
            self.scratch_root = runstore.reserve_scratch_dir(SCRATCH_ROOT, SCRATCH_ROOT.parent)
            scratch_store.write_owner(self.scratch_root, self.record.run_id, self.record.nonce)
            self.record.log(f"scratch: {self.scratch_root}")
        path = self.scratch_root / name
        path.mkdir()
        (path / "t").mkdir()
        return path

    def reports(self) -> Path:
        path = self.directory / "reports"
        path.mkdir(exist_ok=True)
        return path

    def relative(self, path: Path | None) -> str | None:
        return None if path is None else path.relative_to(self.directory).as_posix()

    # ------------------------------------------------------------------ the sequence
    def execute(self) -> None:
        """Everything before finalizing. A path that turns out to be unsafe stops the run as BLOCKED, with nothing touched."""
        try:
            self._sequence()
        except runstore.RunRefused as exc:
            self.check("safe-paths", "BLOCKED", str(exc))
        except admission.Refused as exc:
            self.check("admission", "BLOCKED", f"{exc}; the stage did not start", refusal=exc.kind)

    def _sequence(self) -> None:
        self.enter("preflight")
        self.write_start()
        if self.identity_start.get("private_tracked"):
            self.check("privacy", "BLOCKED", f"{self.identity_start['private_tracked']} tracked path(s) at owner-declared "
                                             "local-only entries (names withheld): nothing runs until they are untracked")
            return
        if self.identity_start.get("privacy") == "linked":
            self.check("privacy", "BLOCKED", self.identity_start["error"] + ": nothing runs until the link is removed")
            return
        try:
            self.policy = load_policy()
            self.coverage = load_coverage()
        except PolicyError as exc:
            self.invocation_error = str(exc)
            self.check("policy", "NOT RUN", str(exc))
            return
        self.check("policy", "PASS", f"{POLICY_FILE.name}, {COVERAGE_FILE.name} usable")
        if self.identity_start.get("privacy", "ok") != "ok":  # unusable at the start, usable now: still nothing was captured
            self.check("privacy", "BLOCKED", f"the starting identity was withheld ({self.identity_start.get('privacy')}): "
                                             "nothing runs without it")
            return
        # Preflight first, as selection always followed it: a broken guarded specification or interpreter is named by its own
        # check, not hidden behind the plan it also prevents.
        if not self.preflight():
            return
        plan = self.admitted_plan()
        if plan is None:
            return
        if self.args.preflight_only:
            self.check("execution", "NOT RUN", "--preflight-only: no test ran, so this establishes nothing")
            return
        if self.args.mode == "qualification":
            self.check_scenario()
            return
        if plan.release_partition or self.args.collect_only:
            self.enter("collecting")
            if not self.collect(plan):
                return
        if self.args.collect_only:
            self.check("execution", "NOT RUN", "--collect-only: no test ran, so this establishes nothing")
            return
        if plan.mode == "full" and not self.admit_attempt(plan):
            return
        self.enter("running")
        self.run_acceptance(plan)
        self.run_ordinary(plan)
        self.run_guarded(plan)
        if plan.release_partition:
            self.run_static()
        elif plan.static_checks:
            self.run_named_static(plan.static_checks)

    def admitted_plan(self) -> execution_plan.ExecutionPlan | None:
        """The plan this run executes, validated again at the execution boundary, and recorded as selection.json. A plan that
        is not COMPLETE runs nothing: a withheld requested test or a selection gap is NOT RUN with the plan as its record."""
        plan = self.plan
        try:
            if plan is None:
                raise execution_plan.PlanError(self.plan_error or "no execution plan was resolved for this run")
            # Phase 1A-1 R1 (M3): the plan is admitted only as exactly the one resolve makes now from the authoritative
            # request (this command line) under the current policy, guarded membership, classification and candidate.
            request = plan_request(self.args)
            execution_plan.admit(plan, request, plan_context(request))
            if not plan.executable_now:
                raise execution_plan.PlanError(f"{plan.mode}: {plan.activation}")
        except (execution_plan.PlanError, GuardedSpecError, PolicyError, git_changes.ChangeError,
                effect_rules.DeclarationError, ValueError) as exc:
            self.invocation_error = str(exc)
            self.check("selection", "NOT RUN", str(exc))
            return None
        runstore.write_json_atomic(self.directory / "selection.json", plan.record())
        self.record.log(f"selection: {plan.kind}, plan {plan.status}")
        if plan.status != "COMPLETE":
            withheld = [f"{item.subject} ({item.reason})" for item in plan.withheld if item.requested][:5]
            gaps = [f"{item.subject}: {item.reason}" for item in plan.gaps][:5]
            self.check("selection", "NOT RUN", f"the execution plan is {plan.status}; nothing ran. Withheld as requested: "
                                               f"{withheld or 'none'}; gaps: {gaps or 'none'} (selection.json)")
            return None
        if plan.obligations:
            self.check("obligations", "NOT RUN", f"{len(plan.obligations)} obligation(s) outside this scope stay pending: "
                                                 + "; ".join(f"{item.subject} ({item.kind})" for item in plan.obligations[:6]),
                       required=False)
        self.admitted_scope_plan = plan  # held to account after the run (check_requested_scope)
        return plan

    def write_start(self) -> None:
        local_only = _local_only()
        self.identity_start = tree_fingerprint(local_only=local_only)
        self.environment = environment_identity()
        self.record.log(f"interpreter {sys.executable} ({sys.version.split()[0]})")
        self.record.log(f"tree fingerprint at start: {self.identity_start.get('sha256') or self.identity_start.get('error')}")
        self.record.write_start({
            "started_at": self.started_at, "mode": self.args.mode, "label": self.args.label, "argv": self.argv,
            "cwd": os.getcwd(), "repo_root": str(REPO_ROOT), "error_mode": self.established,
            "utc_offset": time.strftime("%z"), "environment": self.environment, "identity": self.identity_start,
        })
        # Every file this run sees, as a git blob: what lets --evidence tell later which of this run's results a change reaches.
        # Phase 1A-1 R3 (C2): never when the starting identity was withheld or unavailable -- nothing is hashed then.
        if not self.identity_start.get("available") or self.identity_start.get("privacy", "ok") != "ok":
            self.record.log("no file record for incremental evidence: the starting identity was withheld or unavailable")
            return
        try:
            runstore.write_json_atomic(self.directory / evidence_ledger.FILES_NAME,
                                       evidence_ledger.blob_map(REPO_ROOT, local_only=local_only))
        except (OSError, RuntimeError, git_changes.ChangeError) as exc:  # its privacy check asks Git too (R2, C2)
            self.record.log(f"no file record for incremental evidence: {exc}")

    def preflight(self) -> bool:
        wanted = self.args.platform
        actual = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
        if wanted and wanted != actual:
            self.check("platform", "BLOCKED", f"--platform {wanted} was asked for on {actual}")
            return False
        if not self.identity_start.get("available"):
            self.check("source-identity", "BLOCKED", f"fingerprint unavailable: {self.identity_start.get('error')}")
            return False
        self.check("source-identity", "PASS", f"HEAD {self.identity_start['head']}, tree {self.identity_start['sha256']}")
        _, spec_ok, detail = check_guarded_specification(self.policy["inventory"]["guarded_membership"])
        self.check("guarded-specification", "PASS" if spec_ok else "FAIL", detail)
        return self.preflight_children() and spec_ok

    def preflight_children(self) -> bool:
        """Prove on real children what the suite will depend on: the pin, the job, the inherited mode and no dialog."""
        scratch = self.scratch("p")
        log = self.directory / "logs" / "preflight-interpreter.log"
        env = self.stage_env(scratch / "t")
        try:
            result = self.supervise("preflight", [sys.executable, "-c", "import pytest;print('pytest',pytest.__version__)"],
                                    log=log, env=env)
        except winproc.JobUnavailable as exc:
            self.check("process-ownership", "BLOCKED", f"no owned process tree can be established: {exc}")
            return False
        output = log.read_text(encoding="utf-8", errors="replace")
        pin = _pinned_pytest()
        found = re.search(r"^pytest (\S+)\s*$", output, re.MULTILINE)
        if result.returncode != 0 or not found:
            self.check("interpreter", "BLOCKED", f"this interpreter cannot import pytest (exit {result.returncode}); "
                                                 "run the gate with the project environment's python")
            return False
        if pin is None or found.group(1) != pin:
            self.check("interpreter", "BLOCKED", f"pytest {found.group(1)} here; pyproject.toml's dev group pins {pin}")
            return False
        self.check("interpreter", "PASS", f"pytest {pin} under {sys.executable}")
        if not result.clean:
            self.check("process-ownership", "FAIL", f"{result.ownership}; leftovers {result.remaining} {result.survivors}")
            return False
        self.check("process-ownership", "PASS", f"{result.ownership}; the child and its tree ended clean")
        if not winproc.IS_WINDOWS:
            self.check("error-mode", "NOT APPLICABLE", "not Windows", required=False)
            return True
        if not self.established.get("ok"):
            self.check("error-mode", "BLOCKED", f"the flags could not be set: {self.established}")
            return False
        stub = scratch / "invalid.exe"
        stub.write_text("sandbox binary", encoding="utf-8")
        log = self.directory / "logs" / "preflight-dialog-probe.log"
        result = self.supervise("preflight", [sys.executable, "-c", _dialog_probe_source(stub)], log=log, env=env)
        reading = next((line for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
                        if line.startswith("{")), "{}")
        probe = json.loads(reading)
        expected = result.ended == "exited" and probe.get("winerror") == 216
        inherited = int(probe.get("mode", "0x0"), 16) & winproc.REQUIRED_ERROR_MODE == winproc.REQUIRED_ERROR_MODE
        if not (expected and inherited):
            self.check("error-mode", "BLOCKED", f"found {self.established['found']}, set {self.established['established']}; "
                                                f"a real child read {probe} and ended {result.ended}")
            return False
        self.check("error-mode", "PASS", f"found {self.established['found']}, set {self.established['established']}; a real "
                                         f"child inherited {probe['mode']} and starting an invalid executable failed at "
                                         "once with WinError 216, no dialog")
        return True

    def check_scenario(self) -> None:
        name = self.args.scenario
        if name in DARWIN_SCENARIO_NAMES:
            if sys.platform != "darwin":
                self.check(f"scenario:{name}", "BLOCKED", f"{name} is a macOS scenario")
                return
            scenario = self.policy["darwin_scenarios"][name]
            if not scenario.get("runner"):
                self.check(f"scenario:{name}", "NOT RUN", f"no runner (its automation is optional, D9b): satisfied only by the owner's "
                                                          f"signed run of {scenario['procedure']}; {scenario['detail']}")
                return
        else:
            scenario = self.policy["scenarios"][name]
        runner = scenario.get("runner")
        if not runner:
            self.check(f"scenario:{name}", "NOT RUN", f"not implemented yet; Phase {scenario['phase']} owns it: {scenario['detail']}")
            return
        script = GATE_DIR / runner
        if not script.is_file():
            self.check(f"scenario:{name}", "BLOCKED", f"its runner {runner} is not here")
            return
        # The scenario owns one folder of this run; its own runs, fixtures checks and verdict are evidence like any other.
        folder = self.directory / "qualification"
        scratch = self.scratch("q")
        log = self.directory / "logs" / f"qualification-{name}.log"
        self.enter("running")
        # A network policy the invocation was given is handed on by name and by nothing else (v0.7.2 Phase 8): a scenario that needs
        # the network refuses, BLOCKED, without its grant, and one that needs none keeps its own children offline.
        granted = ["--network", self.args.network] if self.args.network else []
        effects = [effect for effect in scenario.get("effects", []) if effect in routine_context.EFFECTS]
        command = [sys.executable, "-u", str(script), "--out", str(folder), *granted]
        if routine_context.in_routine():
            try:
                # v0.8.2 Phase 1A-1 R1: the operation boundary (see run_acceptance). The checked and supervised commands are one.
                routine_context.check_operation(effects[0] if effects else "real-app-launch",
                                                f"the qualification scenario {name}", root=REPO_ROOT,
                                                stand_in=f"{routine_context.GATE}{runner}", argv=command,
                                                recipe="scenario-runner")
            except PermissionError as exc:
                self.check(f"scenario:{name}", "BLOCKED", f"{exc}: a qualification scenario never starts inside routine "
                                                          "verification")
                return
        exact = runstore.exact_contract(scenario.get("pass_requires"))
        if exact is not None and exact.get("expectation"):
            # v0.8.2 Phase 9B-1T (Codex's 9B-1S A1/C1): what the candidate's own production metadata says the scenario must
            # observe, established here, before it starts and independently of anything it reports. Without one a PASS is
            # impossible, so the scenario is not started at all.
            # v0.8.2 Phase 9B-1U (Codex's 9B-1T A1/C1): derived in isolation from the candidate's committed source, held to
            # the same complete-expectation rules every reader of the sealed record applies, and the candidate checked
            # again for drift -- all before anything of the scenario starts.
            context = scenario_context(REPO_ROOT, self.identity_start.get("head"))
            self.scenario_expectation = candidate_expectation(
                exact["expectation"], runner, context, exact.get("semantics"), self.identity_start,
                scratch=self.scratch("x"), policy=self.policy, env=self.stage_env(scratch / "t"))
            if "unavailable" in self.scenario_expectation:
                self.check(f"scenario:{name}", "BLOCKED", f"no independent expectation ({exact['expectation']}) of the candidate "
                                                          f"could be established: {self.scenario_expectation['unavailable']}")
                return
            unusable = runstore.expectation_problems(exact, context, self.scenario_expectation)
            if unusable:
                self.check(f"scenario:{name}", "BLOCKED", f"the candidate's expectation ({exact['expectation']}) is not complete "
                                                          f"and proved: {'; '.join(unusable[:8])}"[:2000])
                return
            self.record.log(f"expectation: {exact['expectation']} {self.scenario_expectation['sha256']}")
            drift = candidate_drift(REPO_ROOT, self.identity_start, context, self.policy)
            if drift:
                self.check(f"scenario:{name}", "BLOCKED", f"the candidate changed after its expectation was derived: "
                                                          f"{'; '.join(drift)}")
                return
        # v0.8.2 Phase 9B-2: the preparation above is metadata only. Nothing of the scenario starts before one owner
        # authorization of this exact attempt is consumed under the machine-wide lock, and then only its admitted effects.
        if not self.admit_attempt(self.admitted_scope_plan):
            return
        try:
            for effect in effects or ["real-app-launch"]:
                routine_context.check_operation(effect, f"the qualification scenario {name}", root=REPO_ROOT,
                                                stand_in=f"{routine_context.GATE}{runner}", argv=command,
                                                recipe="scenario-runner")
        except PermissionError as exc:
            self.check(f"scenario:{name}", "BLOCKED", f"{exc}: the scenario did not start")
            return
        try:
            result = self.supervise("qualification", command,
                                    log=log, env=self.stage_env(scratch / "t"),
                                    progress=(folder / "progress.log",))
        except winproc.JobUnavailable as exc:
            self.check("process-ownership", "BLOCKED", f"no owned process tree can be established: {exc}")
            return
        self.stages.append({"name": f"qualification:{name}", "ended": result.ended, "returncode": result.returncode,
                            "log": self.relative(log), **result.record()})
        self.judge_cleanup(f"qualification:{name}", result)
        self.check("cleanup", "FAIL" if self.cleanup_violations else "PASS",
                   f"owned processes left behind: {self.cleanup_violations}" if self.cleanup_violations
                   else "no owned process remained after the scenario")
        verdict_file = folder / "verdict.json"
        verdict, unreadable = runstore.read_scenario_verdict(folder)
        if unreadable:
            self.check(f"scenario:{name}", "FAIL", f"the scenario ended {result.ended} (exit {result.returncode}) without a "
                                                   f"readable verdict: {unreadable}")
            return
        status, refused = judge_scenario(name, verdict, result.ended, result.returncode)
        if status is None:
            # Not this scenario's verdict at all: there is nothing of this scenario to record, so nothing is.
            self.check(f"scenario:{name}", "FAIL", f"the scenario ended {result.ended} (exit {result.returncode}) and left "
                                                   f"no verdict of its own: {'; '.join(refused)}; {self.relative(verdict_file)}")
            return
        judged = verdict.get("checks") if isinstance(verdict.get("checks"), list) else []
        failing = [item.get("name") if isinstance(item, dict) else repr(item)[:40] for item in judged
                   if not isinstance(item, dict) or item.get("status") != "PASS"]
        self.qualified[name] = status
        self.check(f"scenario:{name}", status, f"{verdict.get('reason', '')}; {len(judged)} checks, {verdict.get('runs', 0)!r} "
                                               f"runs; failing {failing[:8]}; verdict {self.relative(verdict_file)}"
                                               + (f"; NOT A PASS: {'; '.join(refused)}" if refused else ""))
        if status == "PASS":
            # What the reader cannot re-derive from the verdict alone, held by a check of its own (so the record stays one the
            # reader agrees with): the PASS is about this run's source, and it is the whole scenario.
            context = scenario_context(REPO_ROOT, self.identity_start.get("head"))
            expectation = self.scenario_expectation
            self.scenario_contract = {"scenario": name, "pass_requires": scenario.get("pass_requires"), "context": context,
                                      **({"expectation": expectation} if expectation is not None else {})}
            problems = scenario_evidence_problems(name, verdict, folder, self.identity_start.get("head"),
                                                  scenario.get("pass_requires"), context=context, expectation=expectation)
            self.check(f"scenario-evidence:{name}", "FAIL" if problems else "PASS",
                       "; ".join(problems[:8]) if problems else
                       f"its own identity names this run's HEAD, its runs are recorded, and every check the policy requires of "
                       f"a PASS is there ({len(judged)} checks, {verdict.get('runs')} runs)")

    # ------------------------------------------------------------------ heavyweight admission (v0.8.2 Phase 9B-2)
    def admitted_stages(self, plan: execution_plan.ExecutionPlan) -> list[dict]:
        """The stages this attempt may start, each with its exact permitted entrypoints, effects, pytest nodes, number of
        starts and budget: everything an owner authorizes is displayed from here."""

        def stage(name: str, *, program, selection=(), count: int = 1, entrypoints=(), effects=(), nodes=None) -> dict:
            budget = self.budget(name)
            return {"name": name, "count": count, "program": program, "selection": list(selection),
                    "entrypoints": sorted(entrypoints), "effects": sorted(set(effects)),
                    "nodes": dict(sorted((nodes or {}).items())),
                    "budget": {"timeout_seconds": budget.get("timeout_seconds", 600),
                               "stall_seconds": budget.get("stall_seconds"),
                               "drain_seconds": budget.get("drain_seconds", 15),
                               "kill_wait_seconds": budget.get("kill_wait_seconds", 20)}}

        if plan.mode == "qualification":
            name = plan.scenario
            entry = {**self.policy.get("scenarios", {}), **self.policy.get("darwin_scenarios", {})}[name]
            roots = [routine_context.GATE + entry["runner"], *(routine_context.GATE + child for child in entry.get("children", []))]
            return [stage("qualification", program=[sys.executable, "-u", str(REPO_ROOT / roots[0])],
                          selection=[name], entrypoints=roots, effects=entry.get("effects", []))]
        stages = []
        if plan.journeys:
            stages.append(stage("acceptance", program=[sys.executable, "-I", "-B", "-u", str(ACCEPTANCE_RUNNER)],
                                selection=plan.journeys, entrypoints=admission.ACCEPTANCE_ROOTS,
                                effects=("native-desktop", "real-app-launch")))
        if plan.ordinary:
            nodes = self.declared_nodes()
            stages.append(stage("pytest", program=_pytest_prefix(), selection=_ordinary_scope(plan.ordinary),
                                effects=[effect for effects in nodes.values() for effect in effects], nodes=nodes))
        groups = self.guarded_groups(plan) if plan.guarded else []
        if groups:
            stages.append(stage("guarded", program=[sys.executable, "-I", "-B", str(TESTS_DIR / "guarded_pytest.py")],
                                count=len(groups), selection=[[str(TESTS_DIR / target) for target in targets]
                                                              for _group, targets in groups]))
        return stages

    def declared_nodes(self) -> dict[str, list[str]]:
        """The release partition's declared heavyweight nodes (``ACT_EFFECTS``) outside the guarded groups: the only tests a
        full run's pytest stage may admit, each for its own effects only."""
        guarded = {f"files/tests/{module}" for modules in guarded_group_map().values() for module in modules}
        classifier = effect_rules.Classifier(REPO_ROOT, self.policy, evidence_ledger.Closures(REPO_ROOT))
        nodes = {}
        for relative in sorted(p for p in _git(REPO_ROOT, "ls-files", "-z", "--", "files/tests").split("\0")
                               if re.fullmatch(r"files/tests/(.*/)?test_[^/]*\.py", p or "") and p not in guarded):
            for key, effects in classifier.facts(relative).declared.items():
                nodes[relative if key == "*" else f"{relative}::{key}"] = sorted(effects)
        return nodes

    def attempt_identity(self, plan: execution_plan.ExecutionPlan) -> dict:
        """Everything one authorization binds, resolved now from the tree, the policy and the admitted plan."""
        start = tree_fingerprint(local_only=_local_only())
        try:
            tree = _git(REPO_ROOT, "rev-parse", f"{start.get('head')}^{{tree}}").strip()
        except (OSError, subprocess.CalledProcessError):
            tree = None
        clean = bool(start.get("available") and start.get("privacy", "ok") == "ok" and not start.get("dirty_tracked")
                     and not start.get("untracked_in_scope") and not start.get("deleted_tracked") and not start.get("unreadable"))
        scenario, contract = plan.scenario, None
        if scenario:
            entry = {**self.policy.get("scenarios", {}), **self.policy.get("darwin_scenarios", {})}[scenario]
            exact = runstore.exact_contract(entry.get("pass_requires")) or {}
            contract = {"pass_requires": admission.digest_of(entry.get("pass_requires")), "semantics": exact.get("semantics"),
                        "expectation_kind": exact.get("expectation")}
        stages = self.admitted_stages(plan)
        effects = sorted(set(plan.effects) | {effect for item in stages for effect in item["effects"]})
        return {"contract": admission.CONTRACT, "head": start.get("head"), "tree": tree, "clean": clean,
                "fingerprint": start.get("sha256"), "policy_digest": _policy_digest(),
                "plan_digest": admission.digest_of(plan.record()), "platform": f"{sys.platform}/{platform.machine()}",
                "mode": plan.mode, "scope": scenario or "full", "scenario_contract": contract,
                "expectation": (self.scenario_expectation or {}).get("sha256"), "effects": effects,
                "network": self.args.network, "stages": stages,
                "deadline_seconds": admission.bound_deadline(stages)}

    def admit_attempt(self, plan: execution_plan.ExecutionPlan) -> bool:
        """Present the bound identity, take one owner authorization, lock, check, revalidate and consume. False (with the
        refusal recorded as BLOCKED) when anything is missing, declined, expired, changed, busy, unverified or unresolved."""
        authority, why = admission.authority_for(REPO_ROOT)
        if authority is None:
            self.check("admission", "BLOCKED", why, refusal="platform")
            return False
        identity = self.attempt_identity(plan)
        if identity["fingerprint"] != self.identity_start.get("sha256"):
            self.check("admission", "BLOCKED", "the tree changed after this run's start: nothing was authorized",
                       refusal="mismatch")
            return False

        def revalidate() -> dict:
            request = plan_request(self.args)
            try:
                execution_plan.admit(plan, request, plan_context(request))
            except (execution_plan.PlanError, GuardedSpecError, PolicyError, git_changes.ChangeError,
                    effect_rules.DeclarationError, ValueError) as exc:
                raise admission.Refused("mismatch", f"the plan no longer resolves the same: {exc}") from None
            return self.attempt_identity(plan)

        gate = {"pid": os.getpid(), "run": self.record.run_id, "checkout": str(REPO_ROOT),
                "scratch": str(self.scratch_root) if self.scratch_root is not None else None}
        try:
            self.attempt = admission.admit(authority, identity, revalidate, gate=gate, log=self.record.log)
        except admission.Refused as exc:
            self.check("admission", "BLOCKED", str(exc), refusal=exc.kind, authority=authority.kind,
                       lock_abandoned=(exc.facts.get("lock") or {}).get("abandoned"))
            return False
        self.check("admission", "PASS", f"attempt {self.attempt.id} admitted ({self.attempt.kind}, {authority.mutex}); "
                                        f"{identity['mode']} {identity['scope']} on {identity['platform']}, at most "
                                        f"{identity['deadline_seconds']} s", attempt=self.attempt.id, kind=self.attempt.kind)
        return True

    # ------------------------------------------------------------------ collection and partition
    def collect(self, plan: execution_plan.ExecutionPlan) -> bool:
        """Know the inventory before spending an hour on it, and refuse a partition that does not hold."""
        (self.directory / "collection").mkdir()
        if plan.ordinary:
            scratch = self.scratch("co")
            token = f"{self.record.run_id}-collect-pytest"
            probe = self.reports() / "collect-pytest-probe.jsonl"
            log = self.directory / "logs" / "collect-pytest.log"
            command = _collect_command(token=token, basetemp=scratch / "b", cache=scratch / "c", targets=plan.ordinary)
            result = self.supervise("collect", command, log=log, progress=(probe,), env=self.stage_env(
                scratch / "t", probe=probe, token=token))
            parsed = pytest_reports.read_probe(probe, token)
            self.stages.append({"name": "collect-pytest", "log": self.relative(log), "probe": self.relative(probe), **result.record()})
            vanished = parsed.vanished() if parsed.valid and parsed.collected is not None else None
            if result.returncode != 0 or not parsed.valid or parsed.collected is None or parsed.collect_errors or vanished:
                self.check("collection", "FAIL" if result.returncode not in (0, 5) or parsed.collect_errors or vanished
                           else "NOT RUN", f"ordinary collection: exit {result.returncode}, {len(parsed.collect_errors)} "
                           f"error(s), record {parsed.problem or 'ok'}" + (f"; {vanished}" if vanished else ""))
                return False
            self.collected_ordinary = parsed.collected
            self._write_inventory("pytest", parsed.collected, parsed.collect_skips)
            self.judge_cleanup("collect-pytest", result)
        groups = self.guarded_groups(plan)
        for index, (group, targets) in enumerate(groups):
            collected = self.collect_group(group, targets, index)
            if collected is None:
                return False
            self.collected_guarded[group["name"]] = collected
        if not plan.release_partition:
            self.check("collection", "PASS", "selected scope collected")
            return True
        return self.check_partition()

    def _write_inventory(self, name: str, nodes: list[str], skips: list[dict]) -> None:
        with open(self.directory / "collection" / f"{name}.txt", "x", encoding="utf-8", newline="\n") as sink:
            sink.write("".join(f"{node}\n" for node in nodes))
        self.module_skips.update(row["id"] for row in skips if row["id"].endswith(".py"))

    def collect_group(self, group: dict, targets: list[str], index: int) -> list[str] | None:
        name, prefix = group["name"], group["basetemp_prefix"]
        work, stamp = self.guarded_work_dir()
        config = work / "config.json"
        if not config.exists():
            config.write_text(json.dumps(guarded_run_config(load_guarded_spec()), indent=1), encoding="utf-8")
        report = work / f"c-{name}.json"
        probe = work / f"c-{name}-probe.jsonl"
        token = f"{self.record.run_id}-collect-{name}"
        basetemp = self.guarded_root() / f"{prefix}c{stamp}{index}"
        log = self.directory / "logs" / f"collect-guarded-{name}.log"
        env = self.stage_env(self.scratch(f"cg{index}") / "t", probe=probe, token=token)
        result = self.supervise("collect", _guarded_command(config, report, basetemp, targets, extra=("--collect-only",)),
                                log=log, env=env, progress=(probe,))
        parsed = pytest_reports.read_probe(probe, token)
        stored = self.keep_report(probe, f"collect-guarded-{name}-probe.jsonl")
        stored_report = self.keep_report(report, f"collect-guarded-{name}.json")
        self.stages.append({"name": f"collect-guarded-{name}", "log": self.relative(log), "probe": self.relative(stored),
                            "report": self.relative(stored_report), **result.record()})
        ok, detail = _judge_group(name, result.returncode, _read_guard_report(report), require_tests=False)
        vanished = parsed.vanished() if parsed.valid and parsed.collected is not None else None
        if not ok or not parsed.valid or parsed.collected is None or parsed.collect_errors or vanished:
            self.check("collection", "FAIL", f"guarded collection: {detail}; record {parsed.problem or 'ok'}; "
                                             f"{len(parsed.collect_errors)} error(s)" + (f"; {vanished}" if vanished else ""))
            return None
        self.remember_temp(basetemp)
        self._write_inventory(f"guarded-{name}", parsed.collected, parsed.collect_skips)
        return parsed.collected

    def check_partition(self) -> bool:
        inventory = self.policy["inventory"]
        prefix = TESTS_DIR.relative_to(REPO_ROOT).as_posix()
        disk = {f"{prefix}/{path.name}" for path in TESTS_DIR.glob("test_*.py")}
        problems = pytest_reports.partition_problems(
            self.collected_ordinary or [], self.collected_guarded, inventory["guarded_membership"], disk, prefix,
            self.module_skips, set(inventory.get("modules_without_tests", {})))
        ordinary_count = len(self.collected_ordinary or [])
        if ordinary_count < inventory["minimum_ordinary"]:
            problems.append(f"{ordinary_count} ordinary tests collected, fewer than the required {inventory['minimum_ordinary']}")
        for group, floor in inventory["minimum_guarded"].items():
            if len(self.collected_guarded.get(group, [])) < floor:
                problems.append(f"{len(self.collected_guarded.get(group, []))} tests in {group}, fewer than the required {floor}")
        facts = {"ordinary": ordinary_count, "guarded": {g: len(n) for g, n in self.collected_guarded.items()},
                 "modules_on_disk": len(disk), "module_level_skips": sorted(self.module_skips)}
        runstore.write_json_atomic(self.directory / "collection" / "partition.json", {"problems": problems, **facts})
        if problems:
            self.check("partition", "FAIL", "; ".join(problems[:6]), **facts)
            return False
        self.check("partition", "PASS", f"{ordinary_count} ordinary + {sum(facts['guarded'].values())} guarded, disjoint, "
                                        f"covering all {len(disk)} test modules on disk", **facts)
        return True

    # ------------------------------------------------------------------ the suites
    def run_ordinary(self, plan: execution_plan.ExecutionPlan) -> None:
        self.current_gate = "pytest"
        self.mark()
        if not plan.ordinary:
            self.check("pytest", "NOT APPLICABLE", "the selection holds no ordinary test", required=False)
            return
        scratch = self.scratch("o")
        token = f"{self.record.run_id}-pytest"
        junit = self.reports() / "pytest.xml"
        probe = self.reports() / "pytest-probe.jsonl"
        log = self.directory / "logs" / "pytest.log"
        command = _pytest_command(junit, token=token, basetemp=scratch / "b", cache=scratch / "c",
                                  targets=plan.ordinary)
        self.record.log(f"pytest command: {command}")
        result = self.supervise("pytest", command, log=log, progress=(probe,),
                                env=self.stage_env(scratch / "t", probe=probe, token=token))
        report = pytest_reports.read_junit(junit, token)
        parsed = pytest_reports.read_probe(probe, token)
        verdict = pytest_reports.judge_stage(result.returncode, result.ended, report, parsed, _tail(log), child_pid=result.pid)
        self.probes["pytest"] = parsed
        self.stages.append({"name": "pytest", "log": self.relative(log), "junit": self.relative(junit) if junit.is_file() else None,
                            "probe": self.relative(probe) if probe.is_file() else None,
                            "junit_summary": pytest_reports.junit_summary(report), "counts": parsed.counts, **result.record()})
        self.judge_cleanup("pytest", result)
        self.check("pytest", verdict.status, verdict.detail, exit_status=result.returncode, seconds=round(result.seconds, 3))

    def run_acceptance(self, plan: execution_plan.ExecutionPlan) -> None:
        """Real input, real media, judged from outside the process that ran them. Never skipped quietly: nothing selected says so.
        Only a plan that names its journeys explicitly reaches here, and only the full plan names the whole registered set."""
        self.current_gate = "acceptance"
        self.mark()
        policy = self.policy.get("acceptance", {})
        required, optional = list(policy.get("required_scenarios", [])), list(policy.get("optional_scenarios", []))
        wanted = list(plan.journeys)
        if not wanted:
            self.check("acceptance", "NOT APPLICABLE", "the selection holds no native or media journey", required=False)
            return
        scratch = self.scratch("a")
        token = f"{self.record.run_id}-acceptance"
        report = self.reports() / "acceptance.json"
        evidence = self.directory / "acceptance"
        log = self.directory / "logs" / "acceptance.log"
        argv = [sys.executable, "-I", "-B", "-u", str(ACCEPTANCE_RUNNER), "--report", str(report), "--token", token,
                "--evidence", str(evidence), "--scratch", str(scratch / "w")]
        for scenario_id in wanted:
            argv += ["--only", scenario_id]
        try:
            # v0.8.2 Phase 1A-1 R1: the operation boundary. Inside routine verification the runner never starts, wherever
            # this gate lies, unless this is a reviewed synthetic fixture tree and the runner is its declared stand-in.
            routine_context.check_operation("native-desktop", "the acceptance runner (native journeys)", root=REPO_ROOT,
                                            stand_in=ACCEPTANCE_RUNNER.relative_to(REPO_ROOT).as_posix(), argv=argv)
        except PermissionError as exc:
            self.check("acceptance", "BLOCKED", f"{exc}: native journeys never start inside routine verification")
            return
        env = self.stage_env(scratch / "t")
        result = self.supervise("acceptance", argv, log=log, env=env, progress=(report,))
        self.judge_cleanup("acceptance", result)
        if sys.platform == "darwin":
            # v0.8.x P1B (plan 14.3): the darwin map's three counts; a manual item needs the owner's signed evidence for this SHA.
            self.acceptance = acceptance_report.judge_darwin(
                report, token=token, wanted=wanted, required=required, optional=optional, evidence_root=evidence,
                returncode=result.returncode, ended=result.ended, darwin_map=policy.get("darwin_map", {}),
                manual_evidence=DARWIN_MANUAL_EVIDENCE, sha=self.identity_start.get("head"),
                required_tools=list(policy.get("required_tools", [])), whole_set=plan.release_partition)
        else:
            self.acceptance = acceptance_report.judge(
                report, token=token, wanted=wanted, required=required, optional=optional, evidence_root=evidence, returncode=result.returncode,
                ended=result.ended, required_tools=list(policy.get("required_tools", [])), whole_set=plan.release_partition)
        self.stages.append({"name": "acceptance", "log": self.relative(log), "report": self.relative(report) if report.is_file() else None,
                            "scenarios": self.acceptance.scenarios, **result.record()})
        (self.directory / "acceptance-report.md").write_text("\n".join(acceptance_report.report_lines(self.acceptance)) + "\n",
                                                              encoding="utf-8", newline="\n")
        runstore.write_json_atomic(self.reports() / evidence_ledger.VERDICTS_NAME,
                                   [{key: item.get(key) for key in ("id", "verdict", "requirement", "reason")} for item in self.acceptance.scenarios])
        if sys.platform == "darwin" and self.acceptance.candidates:
            self.write_contact_sheet(evidence)
        self.check("acceptance", self.acceptance.status, self.acceptance.detail, exit_status=result.returncode, seconds=round(result.seconds, 3))
        self.check_visual_candidates()

    def write_contact_sheet(self, evidence: Path) -> None:
        """Every picture of this run's journeys, indexed with its provenance and its review (P1B closeout)."""
        from helpers import visual_review

        entries = []
        for item in self.acceptance.candidates:
            png = evidence / item["path"]
            record = visual_review.load_record(png) or {}
            entries.append({"path": item["path"], "record": record, "review": visual_review.review(png, record) if record else {}})
        try:
            sheet = visual_review.contact_sheet(entries, evidence, title=f"Pictures of {self.record.run_id}")
            self.record.log(f"contact sheet: {sheet}")
        except Exception as exc:  # noqa: BLE001 - the index is a convenience; the judgement above already read every picture
            self.record.log(f"contact sheet not written: {type(exc).__name__}: {exc}")

    def check_visual_candidates(self) -> None:
        """Pictures are candidates until the owner approves them. A normal run lists them for review and never writes the approved list."""
        candidates = self.acceptance.candidates if self.acceptance else []
        approved = load_approved_baselines()
        lines = ["# Visual candidates for owner review", "",
                 "Nothing here is approved by this run. Approving one takes an owner-signed entry in baselines/approved.json.", "",
                 "| Scenario | Picture | Client size | DPI |", "|---|---|---|---|"]
        lines += [f"| `{item['scenario']}` | {item.get('path')} | {item.get('client')} | {item.get('dpi')} |" for item in candidates]
        (self.directory / "visual-candidates.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        problems = baseline_problems(approved)
        if problems:
            self.check("visual-baselines", "FAIL", "; ".join(problems[:5]))
            return
        self.check("visual-baselines", "NOT RUN", f"{len(approved)} approved, {len(candidates)} candidates listed in visual-candidates.md for "
                                                  "the owner's review; no picture was compared or approved by this run", required=False)

    def guarded_root(self) -> Path:
        return REPO_ROOT / GUARDED_SUBDIR

    def guarded_work_dir(self) -> tuple[Path, str]:
        """This run's folder below the qualification root, created once. Short names on purpose: the spaCy consumer suite
        refuses a fixture path near Windows' 248-character cwd bound, and pinned production checks read these prefixes."""
        if self.guarded_work is None:
            stamp = time.strftime("%y%m%d%H%M%S", time.gmtime()) + self.record.run_id.rsplit("_", 1)[-1]
            root = self.guarded_root()
            runstore.refuse_links(root, REPO_ROOT)
            root.mkdir(parents=True, exist_ok=True)
            work = root / f"verify-{stamp}"
            work.mkdir()  # exclusive: nothing that exists is reused
            self.guarded_work = (work, stamp)
            self.remember_temp(work)
        return self.guarded_work

    def remember_temp(self, path: Path) -> None:
        self.temp_trees.append((path, self.guarded_root()))

    def keep_report(self, source: Path, name: str) -> Path | None:
        """Copy a guarded artefact out of the qualification tree, where the guard let it be written, into this run."""
        if not source.is_file():
            return None
        target = self.reports() / name
        shutil.copyfile(source, target)
        return target

    def guarded_groups(self, plan: execution_plan.ExecutionPlan) -> list[tuple[dict, list[str]]]:
        """The plan's guarded groups, each with the explicit targets it names (the full plan names every module of every group)."""
        wanted = dict(plan.guarded)
        return [(group, list(wanted[group["name"]])) for group in load_guarded_spec()["groups"] if group["name"] in wanted]

    def run_guarded(self, plan: execution_plan.ExecutionPlan) -> None:
        self.current_gate = "guarded"
        self.mark()
        groups = self.guarded_groups(plan)
        if not groups:
            self.check("guarded", "NOT APPLICABLE", "the selection holds no guarded test", required=False)
            return
        statuses, details = [], []
        for index, (group, targets) in enumerate(groups):
            status, detail = self.run_group(group, targets, index)
            statuses.append(status)
            details.append(detail)
        self.check("guarded", _worst(statuses), "; ".join(details))

    def run_group(self, group: dict, targets: list[str], index: int) -> tuple[str, str]:
        name, prefix = group["name"], group["basetemp_prefix"]
        try:
            work, stamp = self.guarded_work_dir()
            config = work / "config.json"
            if not config.exists():
                config.write_text(json.dumps(guarded_run_config(load_guarded_spec()), indent=1), encoding="utf-8")
        except (GuardedSpecError, OSError, runstore.RunRefused) as exc:
            return "FAIL", f"{name}: {exc}"
        report = work / f"{name}.json"
        probe = work / f"{name}-probe.jsonl"
        junit = work / f"{name}.xml"
        token = f"{self.record.run_id}-guarded-{name}"
        basetemp = self.guarded_root() / f"{prefix}v{stamp}{index}"
        log = self.directory / "logs" / f"guarded-{name}.log"
        command = _guarded_command(config, report, basetemp, targets,
                                   extra=(f"--junitxml={junit}", "-o", f"junit_suite_name={token}"))
        env = self.stage_env(self.scratch(f"g{index}") / "t", probe=probe, token=token)
        result = self.supervise("guarded", command, log=log, env=env, progress=(probe,))
        guard = _read_guard_report(report)
        parsed = pytest_reports.read_probe(probe, token)
        junit_report = pytest_reports.read_junit(junit, token)
        ok, detail = _judge_group(name, result.returncode, guard)
        problems = _guard_identity_problems(guard, config)
        if problems:
            ok, detail = False, f"{name}: the guard report does not belong to this run: {'; '.join(problems)}"
        verdict = pytest_reports.judge_stage(result.returncode, result.ended, junit_report, parsed, _tail(log),
                                             child_pid=result.pid)
        stored = {key: self.keep_report(source, target) for key, source, target in (
            ("report", report, f"guarded-{name}.json"), ("probe", probe, f"guarded-{name}-probe.jsonl"),
            ("junit", junit, f"guarded-{name}.xml"))}
        self.probes[f"guarded-{name}"] = parsed
        self.stages.append({"name": f"guarded-{name}", "log": self.relative(log),
                            **{key: self.relative(path) for key, path in stored.items()},
                            "junit_summary": pytest_reports.junit_summary(junit_report), "counts": parsed.counts,
                            "guard": {key: guard.get(key) for key in ("pytest_exit", "outer_exit", "counts", "error_mode")},
                            **result.record()})
        self.judge_cleanup(f"guarded-{name}", result)
        status = "FAIL" if not ok else verdict.status
        if status != "PASS":
            return status, detail if not ok else f"{name}: {verdict.detail}"
        self.remember_temp(basetemp)
        return "PASS", detail

    def run_static(self) -> None:
        for name, gate in _static_gates():
            self.current_gate = name
            self.mark()
            began = time.monotonic()
            _, ok, detail = gate()
            self.check(name, "PASS" if ok else "FAIL", detail, exit_status=None, seconds=round(time.monotonic() - began, 3))
        self.current_gate = None

    def run_named_static(self, names) -> None:
        """A routine plan's named static checks (quick, and what a changed plan routes to them; v0.8.2)."""
        gates = _quick_gates()
        for name in names:
            self.current_gate = name
            self.mark()
            began = time.monotonic()
            if name == "import-smoke":
                self.run_import_smoke()
                continue
            _, ok, detail = gates[name]()
            self.check(name, "PASS" if ok else "FAIL", detail, exit_status=None, seconds=round(time.monotonic() - began, 3))
        self.current_gate = None

    def run_import_smoke(self) -> None:
        """An isolated child (-I: no PYTHONPATH, user site or script folder) imports the reviewed side-effect-free modules."""
        modules = list(self.policy.get("quick", {}).get("import_smoke", []))
        if not modules or not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", name) for name in modules):
            self.check("import-smoke", "FAIL", f"verification.json quick.import_smoke is not a list of module names: {modules}")
            return
        scratch = self.scratch("i")
        code = f"import sys; sys.path.insert(0, {str(SCRIPTS_DIR)!r}); " + "; ".join(f"import {name}" for name in modules)
        log = self.directory / "logs" / "import-smoke.log"
        result = self.supervise("preflight", [sys.executable, "-I", "-B", "-c", code], log=log,
                                env=self.stage_env(scratch / "t"))
        self.judge_cleanup("import-smoke", result)
        ok = result.returncode == 0 and result.ended == "exited"
        self.check("import-smoke", "PASS" if ok else "FAIL",
                   f"imported {', '.join(modules)}" if ok else f"{result.ended}, exit {result.returncode}: {_tail(log)}",
                   exit_status=result.returncode)

    def judge_cleanup(self, stage: str, result: winproc.ChildResult) -> None:
        if result.remaining or result.survivors or result.doubts:
            self.cleanup_violations.append({"stage": stage, "remaining": result.remaining, "survivors": result.survivors,
                                            **({"doubts": result.doubts} if result.doubts else {})})

    # ------------------------------------------------------------------ finalizing
    def finalize(self) -> dict:
        self.enter("finalizing")
        cleanup = self.cleanup_violations
        ran_tests = any(s.get("counts", {}).get("executed") for s in self.stages)
        if self.lifecycle_reached_tests():
            self.check("cleanup", "FAIL" if cleanup else "PASS",
                       f"owned processes left behind: {cleanup}" if cleanup else "no owned process remained after any stage")
        self.check_requested_scope()
        if ran_tests:
            self.check_error_mode()
            self.check_skips()
            self.check_inventory_executed()
        if self.lifecycle_reached_tests():
            self.check_coverage()
        if self.args.mode == "full" and self.lifecycle_reached_tests():
            self.check_self_tests()
            self.check_later_requirements()
        identity_end = tree_fingerprint(local_only=_local_only()) if self.identity_start else {}
        match = self.check_tree(identity_end)
        status, exit_code = self.outcome()
        if self.attempt is not None:
            verified, doubts = self.attempt.cleanup_verified()
            if not verified:
                self.check("admission-cleanup", "FAIL", "; ".join(doubts))
            elif status == "PASS":
                plan = self.admitted_scope_plan.record()
                problems = admission.execution_problems(self.attempt.evidence(), self.stages, plan)
                if problems:
                    self.check("admission-execution", "FAIL", "; ".join(problems))
            status, exit_code = self.outcome()
        # Keep admitted scratch until the durable terminal write and checked lock release both succeed.
        temp_problems = [] if self.attempt is not None and status == "PASS" else self.remove_temp(status)
        counts = self.counts()
        # A scenario is satisfied by a run that itself passed: its own PASS verdict inside a run that failed its cleanup, its
        # evidence or its tree check satisfies nothing (v0.7.2 Phase 9). ``ran`` keeps what each verdict made, either way.
        satisfied = sorted(n for n, s in self.qualified.items() if s == "PASS") if status == "PASS" else []
        results = {
            "schema_version": runstore.SCHEMA_VERSION, "run_id": self.record.run_id, "nonce": self.record.nonce,
            "mode": self.args.mode, "label": self.args.label, "lifecycle": "completed", "status": status,
            "exit_code": exit_code, "scope": self.scope,
            "identity": {"head": self.identity_start.get("head"), "branch": self.identity_start.get("branch"),
                         "source_digest": self.identity_start.get("source_digest"),
                         "test_digest": self.identity_start.get("test_digest"),
                         "policy_digest": self.identity_start.get("policy_digest"),
                         "locks_digest": self.identity_start.get("locks_digest"),
                         "docs_digest": self.identity_start.get("docs_digest"),
                         "tree_digest": self.identity_start.get("sha256"), "start_end_match": match,
                         **({"git_tree": self.attempt.record["identity"]["tree"]} if self.attempt else {}),
                         "start": self.identity_start, "end": identity_end},
            "environment": self.environment, "counts": counts, "checks": self.checks, "stages": self.stages,
            "coverage": {**(self.coverage_result.record() if self.coverage_result else {"inventory_reviewed": False}),
                         "exceptions": [item for feature in (self.coverage or {}).get("features", []) for item in feature.get("exceptions", [])]},
            "qualification": {"required": [], "satisfied": satisfied,
                              "pending": [n for n in platform_scenarios() if n not in satisfied],
                              "ran": dict(self.qualified),
                              **({"contract": self.scenario_contract} if self.scenario_contract else {})},
            "pending_requirements": self.policy.get("later_phase_requirements", []),
            "release_ready": False,
            "cleanup": {"owned_children_remaining": sum(len(c["remaining"]) + len(c["survivors"]) for c in cleanup),
                        "violations": cleanup, "temp_not_removed": temp_problems,
                        "scratch": None if self.scratch_root is None or not self.scratch_root.exists()
                        else str(self.scratch_root)},
            "started_at": self.started_at, "finished_at": runstore.now_utc(),
            "elapsed_seconds": round(time.monotonic() - self.began, 3),
            "invocation_error": self.invocation_error,
        }
        if self.attempt is not None:
            results["admission"] = self.attempt.evidence()
            if status == "PASS":
                results["cleanup"]["scratch_removal"] = "after terminal publication"
        self.write_summary(results)
        # The log is an artifact like any other, so it is finished before the manifest hashes it.
        self.record.log("\n".join(_report_lines(results, self.directory)))
        self.record.log(f"complete: RESULT {status}")
        self.record.close()
        def complete_admission(sealed) -> None:
            release = self.attempt.close(sealed["run_id"], sealed["seal"], status)
            print(f"admission: attempt {self.attempt.id} {self.attempt.state}; lock released {release}")
            if status == "PASS":
                problems = self.remove_temp(status)
                if problems:
                    print(f"admission: scratch remains at {self.scratch_root}: {problems}")

        return self.record.finalize(results, before_complete=complete_admission if self.attempt is not None else None)

    def check_requested_scope(self) -> None:
        """Phase 1A-1 R1 (M1): every item of the admitted plan's reported scope executed. A requested node that static
        enumeration could not validate (a parametrized id, a generated test, a class with a base class) or that the session
        did not run is not covered by a stage's exit status. Judged only when every test stage itself passed: a stage that
        failed or did not run already makes the run non-PASS, with its own reason."""
        plan = getattr(self, "admitted_scope_plan", None)
        stages = [check for check in self.checks if check["name"] in ("pytest", "guarded")]
        if plan is None or not plan.scope or not stages or any(check["status"] not in ("PASS", "NOT APPLICABLE")
                                                                  for check in stages):
            return
        executed = {node if node.startswith("files/") else f"files/tests/{node}"
                    for probe in self.probes.values() for node in probe.executed()}
        missing = execution_plan.unexecuted(plan, executed)
        self.check("requested-scope", "FAIL" if missing else "PASS",
                   f"{len(missing)} item(s) of the requested scope never executed: {missing[:6]}" if missing else
                   f"every one of the {len(plan.scope)} requested scope item(s) executed")

    def lifecycle_reached_tests(self) -> bool:
        return any(c["name"] in ("acceptance", "pytest", "guarded") for c in self.checks)

    def check_error_mode(self) -> None:
        if not winproc.IS_WINDOWS:
            return
        problems, drifts = [], []
        for stage, probe in self.probes.items():
            if not probe.session:
                continue
            problems += [f"{stage}: {text}" for text in pytest_reports.error_mode_findings(
                probe, winproc.REQUIRED_ERROR_MODE, winproc.SEM_FAILCRITICALERRORS)]
            drifts += [{"stage": stage, **drift} for drift in probe.drifts]
        detail = "; ".join(problems) if problems else (
            f"every session started with the flags set; {len(drifts)} drift(s) of a non-critical flag repaired at a test "
            f"boundary" + (f", first {drifts[0]['found']} at {drifts[0]['where']}" if drifts else ""))
        self.check("error-mode-held", "FAIL" if problems else "PASS", detail, drifts=drifts[:50])

    def check_skips(self) -> None:
        policy = self.policy.get("skip_policy", {}).get(sys.platform)
        skips = [skip for probe in self.probes.values() for skip in probe.skips]
        xfails = [item for probe in self.probes.values() for item in probe.xfails]
        problems, tally = pytest_reports.skip_policy_problems(skips, xfails, policy)
        if policy is None and not problems:
            self.check("skips", "NOT APPLICABLE", f"no skip policy for {sys.platform}: {len(skips)} skip(s) recorded, not "
                                                  "judged", required=False, tally=tally)
            return
        self.check("skips", "FAIL" if problems else "PASS",
                   "; ".join(problems[:8]) if problems else f"{len(skips)} skip(s), each within its policy rule",
                   tally=tally)

    def check_inventory_executed(self) -> None:
        """Every test collected before the run actually ran, in the suite it belongs to."""
        problems = []
        if self.collected_ordinary is not None and "pytest" in self.probes:
            executed = self.probes["pytest"].executed()
            if executed != set(self.collected_ordinary):
                problems.append("ordinary: " + pytest_reports._difference(self.collected_ordinary, executed))
        for group, nodes in self.collected_guarded.items():
            probe = self.probes.get(f"guarded-{group}")
            if probe is not None and probe.executed() != set(nodes):
                problems.append(f"{group}: " + pytest_reports._difference(nodes, probe.executed()))
        if self.collected_ordinary is None and not self.collected_guarded:
            return
        self.check("inventory", "FAIL" if problems else "PASS",
                   "; ".join(problems) if problems else "selected, collected and executed tests are the same set")

    def check_self_tests(self) -> None:
        executed = {pytest_reports.module_of(node) for probe in self.probes.values() for node in probe.executed()}
        missing = [name for name in self.policy.get("required_self_tests", []) if name not in executed]
        self.check("self-tests", "FAIL" if missing else "PASS",
                   f"not executed: {missing}" if missing else "the gate's own negative controls executed in this run")

    def check_coverage(self) -> None:
        """The inventory held to account, in two checks kept apart.

        ``coverage-inventory`` is the inventory itself: reviewed, every discovered surface mapped, every application source file reviewed
        as it is now and named by a feature, no dangling id, test, scenario, symbol or document. A full run also holds every test id to
        this run's exact collection. It is required in full runs when the policy requires a reviewed inventory; routine runs report
        it without being stopped by it (v0.8.2 simplification: volatile inventory checking is off the routine path).

        ``coverage`` is what this run satisfied. Only a full run can be held to every required routine verification; a narrower run
        reports its own satisfaction and says so. Release-pending evidence (qualification, owner, planned) is reported, never satisfied.
        """
        full = self.args.mode == "full"
        policy = self.policy.get("acceptance", {})
        coverage = self.coverage or {}
        reviewed_required = bool(self.policy.get("coverage", {}).get("require_reviewed_inventory"))
        collected = None
        if full and self.collected_ordinary is not None:
            collected = set(self.collected_ordinary) | {node for nodes in self.collected_guarded.values() for node in nodes}
        passed = {node for probe in self.probes.values() for node, outcome in probe.outcomes.items()
                  if outcome.get("call") == "passed" and "failed" not in outcome.values()}
        passed_scenarios = {item["id"] for item in self.acceptance.scenarios if item["verdict"] == "PASS"} if self.acceptance else set()
        if coverage.get("schema_version", 1) >= 2:
            scenarios = inventory_tools.scenario_registry(self.policy)
            problems = inventory_tools.problems(coverage, self.policy, repo_root=REPO_ROOT, collected=collected, scenarios=scenarios)
        else:
            scenarios = {scenario_id: {"layers": _layers_of(scenario_id, self.acceptance) or None}
                         for scenario_id in [*policy.get("required_scenarios", []), *policy.get("optional_scenarios", [])]}
            problems = coverage_model.problems_in_inventory(
                coverage, scenarios=scenarios, collected=collected, disk_check=lambda relative: (REPO_ROOT / relative).is_file(),
                required_tools=list(policy.get("required_tools", [])))
            if reviewed_required:
                problems.append(f"schema {coverage.get('schema_version', 1)}: a reviewed inventory is schema 2 or later")
        self.coverage_result = coverage_model.evaluate(
            coverage, scenarios=scenarios, passed_tests=passed, passed_scenarios=passed_scenarios, collected=collected,
            required_tools=list(policy.get("required_tools", [])), qualification_scenarios=SCENARIO_NAMES)
        result = self.coverage_result
        result.problems = problems
        (self.directory / "coverage-report.md").write_text("\n".join(coverage_model.report_lines(result)) + "\n", encoding="utf-8", newline="\n")
        if reviewed_required:
            self.check("coverage-inventory", "FAIL" if problems else "PASS",
                       "; ".join(problems[:8]) + (f" (and {len(problems) - 8} more in coverage-report.md)" if len(problems) > 8 else "")
                       if problems else f"reviewed; {result.inventoried} features, {result.surfaces.get('static', 0)} static and "
                                        f"{result.surfaces.get('live', 0)} live surfaces indexed, every application source file reviewed "
                                        "as it is now; the live index is judged by inventory.live-surfaces",
                       required=self.args.mode == "full")
        else:
            self.check("coverage-inventory", "NOT APPLICABLE", "this policy does not require a reviewed inventory", required=False)
        if not full:
            self.check("coverage", "NOT APPLICABLE", f"this {self.args.mode} run satisfied {result.satisfied_required} of {result.required} required "
                                                     "entries; only a full run judges satisfaction", required=False)
            return
        # A blocked journey is reported as blocked by its own check, and what it would have satisfied stays visible in the report. Only a
        # run whose acceptance stage passed can be held to having satisfied everything.
        unsatisfied = result.unsatisfied if self.acceptance is not None and self.acceptance.status == "PASS" else []
        failing = [*([] if reviewed_required else problems), *(f"required but not satisfied in this full run: {item}" for item in unsatisfied[:20])]
        pending = ", ".join(f"{kind} {len(items)}" for kind, items in sorted(result.release_pending.items())) or "none"
        self.check("coverage", "FAIL" if failing else "PASS", "; ".join(failing[:8]) if failing else
                   f"{result.mapped_required} of {result.required} required entries mapped and {result.satisfied_required} satisfied here; "
                   f"{len(result.unmapped_required)} with no routine evidence; release-pending: {pending}")

    def check_later_requirements(self) -> None:
        for item in self.policy.get("later_phase_requirements", []):
            self.check(f"requirement:{item['id']}", "NOT RUN", f"Phase {item['phase']} owns it: {item['detail']}",
                       required=bool(item.get("required")))

    def check_tree(self, end: dict) -> bool:
        start = self.identity_start
        if not start.get("available") or start.get("privacy", "ok") != "ok":
            return False  # already reported as BLOCKED: nothing was compared, so nothing can match
        same = bool(start.get("available") and end.get("available") and start.get("sha256") == end.get("sha256")
                    and start.get("head") == end.get("head"))
        if same:
            detail = f"unchanged during the run ({end['sha256']})"
        elif not (start.get("available") and end.get("available")):
            detail = "fingerprint unavailable: " + "; ".join(
                item["error"] for item in (start, end) if not item.get("available"))
        else:
            moved = [key for key in (*runstore.EXECUTION_DIGESTS, "docs_digest", "head") if start.get(key) != end.get(key)]
            detail = f"changed during the run ({start['sha256']} -> {end['sha256']}, {moved}); the tested inputs were not frozen"
        self.check("tree", "PASS" if same else "FAIL", detail)
        return same

    def outcome(self) -> tuple[str, int]:
        if self.invocation_error:
            return "NOT RUN", runstore.EXIT_INVALID
        status = _worst(c["status"] for c in self.checks if c.get("required", True))
        counts = self.counts()
        static_only = bool(self.plan and self.plan.static_checks and not self.plan.ordinary and not self.plan.guarded
                               and not self.plan.journeys)
        if status == "PASS" and self.args.mode != "qualification" and not (counts["executed"] or counts["journeys_passed"]
                                                                            or static_only):
            status = "NOT RUN"
        return status, runstore.EXIT_FOR_STATUS[status]

    def counts(self) -> dict:
        totals = {"expected": len(self.collected_ordinary or []) + sum(len(n) for n in self.collected_guarded.values()),
                  "collected": 0, "executed": 0, "passed": 0, "failed": 0, "errors": 0, "blocked": 0, "skipped": 0,
                  "xfailed": 0, "xpassed": 0, "deselected": 0}
        for probe in self.probes.values():
            for key, value in probe.counts.items():
                totals[key] = totals.get(key, 0) + value
        # Kept apart from the test counts, which an independent recount of the JUnit must be able to reproduce.
        scenarios = self.acceptance.scenarios if self.acceptance else []
        totals["journeys_selected"] = len(scenarios)
        totals["journeys_passed"] = sum(1 for item in scenarios if item["verdict"] == "PASS")
        return totals

    def remove_temp(self, status: str) -> list[str]:
        """Disposable scratch goes on PASS. After a failure it stays, as evidence, and results.json names where it is."""
        problems: list[str] = []
        if status != "PASS":
            self.preserve_failure_diagnostics()
        if status == "PASS":
            for path, within in self.temp_trees:
                try:
                    problems += runstore.safe_remove_tree(path, within=within)
                except runstore.RunRefused as exc:
                    problems.append(str(exc))
            if self.scratch_root is not None:
                try:
                    problems += runstore.safe_remove_tree(self.scratch_root, within=SCRATCH_ROOT)
                    SCRATCH_ROOT.rmdir()  # only if no other run is using it
                except runstore.RunRefused as exc:
                    problems.append(str(exc))
                except OSError:
                    pass
        if problems:
            self.record.log(f"scratch not removed: {problems}")
        return problems

    def preserve_failure_diagnostics(self) -> None:
        """A failing test's temp folder goes into this run's evidence, within limits, before anything can clean its scratch."""
        if self.scratch_root is None:
            return
        preserved = {}
        for stage, probe in self.probes.items():
            failing = [node for node, outcome in probe.outcomes.items() if "failed" in outcome.values()]
            basetemp = self.scratch_root / "o" / "b" if stage == "pytest" else None
            if not failing or basetemp is None:
                continue
            preserved[stage] = scratch_store.preserve_failed(basetemp, failing, self.directory / "failed-scratch" / stage)
        if preserved:
            runstore.write_json_atomic(self.directory / "failed-scratch.json", preserved)
            self.record.log(f"failed tests' temp folders copied into this run: "
                            f"{ {stage: len(entry['copied']) for stage, entry in preserved.items()} }")

    def write_summary(self, results: dict) -> None:
        identity = results["identity"]
        lines = [f"# {results['run_id']}", "", f"**{results['status']}** (exit {results['exit_code']}), mode "
                 f"`{results['mode']}`, {results['elapsed_seconds']:.0f} s", "",
                 f"- HEAD `{identity['head']}`, branch `{identity['branch']}`",
                 f"- Tree `{identity['tree_digest']}`, unchanged during the run: {identity['start_end_match']}",
                 f"- Counts: {results['counts']}", f"- Full acceptance: {results['scope']['full_acceptance']}; "
                 f"release ready: {results['release_ready']}", "", "| Check | Status | Detail |", "|---|---|---|"]
        for check in results["checks"]:
            detail = str(check["detail"]).replace("|", "/").replace("\n", " ")
            lines.append(f"| {check['name']}{'' if check.get('required', True) else ' (not required)'} | {check['status']} "
                         f"| {detail[:600]} |")
        (self.directory / runstore.SUMMARY_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        failures = [check for check in results["checks"] if check.get("required", True)
                    and check["status"] in ("FAIL", "BLOCKED", "NOT RUN")]
        if failures:
            text = "\n\n".join(f"## {c['name']}: {c['status']}\n\n{c['detail']}" for c in failures)
            (self.directory / "failures.md").write_text(f"# What kept this run from PASS\n\n{text}\n", encoding="utf-8",
                                                        newline="\n")


def _layers_of(scenario_id: str, judgement: acceptance_report.Judgement | None) -> list[str]:
    if judgement is None:
        return []
    return next((item.get("layers", []) for item in judgement.scenarios if item["id"] == scenario_id), [])


def load_approved_baselines(path: Path | None = None) -> list[dict]:
    path = BASELINES_FILE if path is None else Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return list(data.get("approved", [])) if isinstance(data, dict) else []


def baseline_problems(approved: list[dict]) -> list[str]:
    """An approved baseline carries the owner's word and what it describes. An agent cannot approve one, and a run never writes one."""
    problems = []
    for entry in approved:
        if str(entry.get("approved_by", "")).strip().lower() != "owner":
            problems.append(f"baseline {entry.get('name')!r} is not approved by the owner")
        missing = [key for key in ("name", "sha256", "os", "tk", "dpi", "client") if not entry.get(key)]
        if missing:
            problems.append(f"baseline {entry.get('name')!r} does not record {missing}")
    return problems


_SEVERITY = ("FAIL", "BLOCKED", "NOT RUN", "PASS", "NOT APPLICABLE")


#: What a scenario's runner must exit with for its verdict to stand as written.
_SCENARIO_EXIT = {"PASS": 0, "FAIL": 1, "BLOCKED": 2}


def judge_scenario(name: str, verdict, ended: str, returncode) -> tuple[str | None, list[str]]:
    """What one scenario's own verdict and its runner's exit make of it, before anything is recorded (v0.7.2 Phase 9, P9-03).

    Returns the status to record and why it is not the one the verdict wrote. ``None`` means the file is not a verdict of
    this scenario at all (not an object, or about another scenario): there is nothing of this scenario to record.

    A verdict can only be lowered here, never raised. FAIL and BLOCKED stand as written. PASS stands only when the runner
    exited 0 and the verdict bears it out: at least one run, and checks, every one of them passed. Until this phase the
    exit was the only thing held against a PASS, so a verdict that said PASS beside a failed check, with nothing run, or for
    another scenario was sealed PASS with exit 0, and only the reader refused it afterwards (``runstore._scenario_problems``,
    which derives the same result from the sealed evidence by its own code).
    """
    if not isinstance(verdict, dict):
        return None, [f"the verdict is {type(verdict).__name__}, not an object"]
    if verdict.get("scenario") != name:
        return None, [f"the verdict is about scenario {verdict.get('scenario')!r}, not {name}"]
    said = verdict.get("status")
    if not isinstance(said, str) or said not in _SCENARIO_EXIT:
        return "FAIL", [f"the verdict's status is {said!r}"]
    if said != "PASS":
        return said, []
    problems = []
    if ended != "exited" or returncode != _SCENARIO_EXIT["PASS"]:
        problems.append(f"its runner {ended} with exit {returncode!r}")
    checks = verdict.get("checks")
    if not isinstance(checks, list) or not checks:
        problems.append("it holds no checks")
    else:
        bad = [item.get("name") if isinstance(item, dict) else repr(item)[:40] for item in checks
               if not isinstance(item, dict) or item.get("status") != "PASS"]
        if bad:
            problems.append(f"{len(bad)} of its checks did not pass: {bad[:8]}")
    runs = verdict.get("runs")
    if isinstance(runs, bool) or not isinstance(runs, int) or runs < 1:
        problems.append(f"it made no run ({runs!r})")
    return ("FAIL" if problems else "PASS"), problems


def scenario_context(repo_root: Path, head: str | None) -> dict:
    """What the gate itself measured for a scenario's exact contract (v0.8.2 Phase 9B-1F): this run's HEAD, its Git tree,
    the policy file's SHA-256 and the platform. Recorded with the sealed result, so a reader applies the same contract."""
    try:
        tree = _git(repo_root, "rev-parse", f"{head}^{{tree}}").strip() if head else None
    except (OSError, subprocess.CalledProcessError):
        tree = None
    try:
        policy = hashlib.sha256(POLICY_FILE.read_bytes()).hexdigest()
    except OSError:
        policy = None
    return {"head": head, "tree": tree or None, "policy_sha256": policy, "platform": sys.platform}


#: v0.8.2 Phase 9B-1T: how long the gate waits for a scenario runner to state the candidate's own expected assets.
EXPECTATION_TIMEOUT_S = 120


def _no_duplicate_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("a field is named twice")
    return fields


def derivation_sites() -> list[str]:
    """The site-packages the isolated derivation is given (the gate's own environment's, named explicitly: ``-S`` processes
    none), each an existing folder."""
    paths = sysconfig.get_paths()
    return sorted({os.path.abspath(paths[key]) for key in ("purelib", "platlib") if os.path.isdir(paths.get(key) or "")})


def candidate_expectation(kind: str, runner: str, context: dict, semantics, start: dict, *, scratch: Path, policy,
                          env: dict | None = None, run=subprocess.run, repo_root: Path | None = None) -> dict:
    """The independent expectation an exact contract names (``exact["expectation"]``; v0.8.2 Phase 9B-1T, Codex's 9B-1S
    findings A1/C1), established by the gate before the scenario starts and recorded with the contract it seals.

    v0.8.2 Phase 9B-1U (Codex's 9B-1T finding A1/C1): a clean starting fingerprint proved nothing about what the later
    derivation process executed, so the derivation no longer runs on the working tree at all. In this order, each failure
    giving ``unavailable`` (nothing then qualifies, and the gate starts nothing):

    * only a working tree that is exactly its commit speaks for the candidate (*start*, the gate's own starting
      fingerprint: no tracked file changed or deleted, no untracked file where code is read);
    * the effective policy (*policy*, the one this run applies) must be the candidate's committed policy, parsed;
    * the derivation's scopes are extracted from the candidate's Git tree, blob by blob, into *scratch*
      (``candidate_source.extract``);
    * the extracted ``helpers/derive_expectation.py`` runs the runner's ``derive_expectation()`` there (*runner*, relative
      to the gate's folder) in an isolated interpreter (``-I -S -B -X pycache_prefix=<an empty folder>``, the gate's own
      site-packages named explicitly), started with an empty working folder;
    * its report must prove the answer came from the candidate's committed source alone (``candidate_source
      .report_problems``), and the answer must be one JSON record with no field named twice.

    The record is bound to this run's HEAD, Git tree, policy digest and semantic identity (*context*, *semantics*), states
    the canonical SHA-256 of its assets and records how it was derived (``derivation``). Whether the assets are complete is
    ``runstore.expectation_problems``' question, which the gate asks next. Nothing the scenario reports plays any part in
    it; no path is named."""
    repo_root = REPO_ROOT if repo_root is None else Path(repo_root)
    bound = {"kind": kind, "head": context.get("head"), "tree": context.get("tree"),
             "policy_sha256": context.get("policy_sha256"), "semantics": semantics}
    start = start if isinstance(start, dict) else {}
    changed = [*start.get("dirty_tracked", []), *start.get("deleted_tracked", []),
               *(path for path in start.get("untracked_in_scope", []) if not str(path).startswith(_OUTPUTS_RELATIVE))]
    if not start.get("available") or start.get("privacy", "ok") != "ok" or not context.get("head") \
            or start.get("head") != context.get("head") or not context.get("tree") or not context.get("policy_sha256"):
        return {**bound, "unavailable": "the candidate's commit, tree or policy could not be identified"}
    if changed:
        return {**bound, "unavailable": f"the working tree is not exactly the candidate's commit ({len(changed)} path(s) "
                                        "differ from it)"}
    tree = context["tree"]
    try:
        committed = candidate_source.committed_file(repo_root, tree, POLICY_FILE.relative_to(REPO_ROOT).as_posix())
        if json.loads(committed.decode("utf-8")) != policy:
            return {**bound, "unavailable": "the policy this run applies is not the candidate's committed policy"}
        source = Path(scratch) / "src"
        manifest = candidate_source.extract(repo_root, tree, source)
        driver = candidate_source.committed_file(repo_root, tree, candidate_source.DRIVER)
    except (candidate_source.SourceUnavailable, OSError, ValueError) as exc:
        return {**bound, "unavailable": f"the candidate's committed source could not be extracted exactly: {exc}"[:1000]}
    pycache, work = Path(scratch) / "pyc", Path(scratch) / "w"
    pycache.mkdir()
    work.mkdir()
    sites = derivation_sites()
    command = [sys.executable, *candidate_source.ISOLATION, "-X", f"pycache_prefix={pycache}",
               "-c", candidate_source.LOAD_DRIVER, str(source.joinpath(*candidate_source.DRIVER.split("/"))), runner,
               *(item for site in sites for item in ("--site", site))]
    flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {}
    try:
        proc = run(command, cwd=str(work), env=env, capture_output=True, input=driver,
                   timeout=EXPECTATION_TIMEOUT_S, **flags)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {**bound, "unavailable": f"the isolated derivation could not finish ({type(exc).__name__})"}
    lines = [line for line in (proc.stdout or b"").splitlines() if line.strip()]
    try:
        report = json.loads(lines[-1], object_pairs_hook=_no_duplicate_fields) if proc.returncode == 0 and lines else None
    except ValueError:
        report = None
    if not isinstance(report, dict) or set(report) != {"answer", "provenance"}:
        return {**bound, "unavailable": f"the isolated derivation exited {proc.returncode} without a usable report"}
    unproved = candidate_source.report_problems(report, manifest, source, sites=sites, library=sys.base_prefix,
                                                pycache=pycache)
    if unproved:
        return {**bound, "unavailable": "the derivation is not proved to come from the candidate's committed source alone: "
                                        + "; ".join(unproved[:5])[:1500]}
    answer = report["answer"]
    if not isinstance(answer, dict) or not (set(answer) == {"assets"} or set(answer) == {"unavailable"}):
        return {**bound, "unavailable": "the isolated derivation gave no usable answer"}
    if "unavailable" in answer:
        return {**bound, "unavailable": f"the candidate's metadata does not give it: {str(answer['unavailable'])[:1000]}"}
    assets = answer["assets"]
    if not isinstance(assets, dict) or assets.get("schema") != kind:
        return {**bound, "unavailable": "the isolated derivation is not of the kind the contract names"}
    proof = report["provenance"]
    derivation = {
        "source": candidate_source.SOURCE, "tree": tree, "files": len(manifest),
        "inputs": runstore.scenario_semantics.DERIVATION_INPUTS,
        "manifest_sha256": candidate_source.manifest_digest(manifest),
        "policy_sha256": hashlib.sha256(committed).hexdigest(),
        "isolation": [*candidate_source.ISOLATION, "pycache_prefix"],
        "executed": len(proof["executed"]),
        "third_party": {name: {"present": item.get("origin") != "absent",
                               "version": item.get("version") if isinstance(item.get("version"), str) else None}
                        for name, item in sorted(proof["third_party"].items())},
        "proved": True}
    return {**bound, "assets": assets, "sha256": runstore.expectation_digest(assets), "derivation": derivation}


def candidate_drift(repo_root: Path, start: dict, context: dict, policy) -> list[str]:
    """Why the candidate is no longer exactly what the run started from and derived its expectation from (v0.8.2 Phase
    9B-1U), asked again just before the scenario starts: the working tree's bytes (a fresh ``tree_fingerprint``: the same
    digest, nothing changed, deleted or untracked where code is read), its HEAD and Git tree, the policy file's digest and
    the policy as parsed. ``[]`` when nothing moved. What changes after the scenario has started is the scenario's own
    evidence's concern (its identity and the gate's closing fingerprint)."""
    now = tree_fingerprint(repo_root)
    if not now.get("available") or now.get("privacy", "ok") != "ok":
        return ["the working tree could not be fingerprinted again"]
    problems = []
    if now.get("sha256") != start.get("sha256"):
        problems.append("the working tree's bytes are not those the run started from")
    moved = [*now.get("dirty_tracked", []), *now.get("deleted_tracked", []),
             *(path for path in now.get("untracked_in_scope", []) if not str(path).startswith(_OUTPUTS_RELATIVE))]
    if moved:
        problems.append(f"{len(moved)} path(s) now differ from the candidate's commit")
    if now.get("head") != start.get("head"):
        problems.append("HEAD moved")
    again = scenario_context(repo_root, now.get("head"))
    for key in ("tree", "policy_sha256"):
        if again.get(key) != context.get(key):
            problems.append(f"the {'Git tree' if key == 'tree' else 'policy file'} changed")
    try:
        if load_policy() != policy:
            problems.append("the policy as parsed changed")
    except (OSError, ValueError, PolicyError) as exc:
        problems.append(f"the policy can no longer be read ({type(exc).__name__})")
    return problems


def scenario_evidence_problems(name: str, verdict: dict, folder: Path, head: str | None, requires: dict | None, *,
                               context: dict | None = None, expectation=None) -> list[str]:
    """Why a scenario's PASS verdict is not enough to accept, from what lies beside it (v0.7.2 Phase 9, P9-03).

    The verdict is the scenario's own word. Accepting it also needs: the scenario's record of what it measured
    (``identity.json``) naming this run's HEAD and no other scenario; its runs recorded (``runs.json``), as many as the
    verdict counts; and the whole scenario, which the policy states as ``pass_requires``: a least number of checks and
    runs, the checks that must be there by name, and how many each family of checks must hold. A check that is missing
    was not passed. A scenario the policy gives no ``pass_requires`` cannot be accepted: nothing says what its PASS is.

    v0.8.2 Phase 9B-1F: a scenario whose ``pass_requires`` is an exact contract (fresh-windows, optional-engines) is judged
    by ``runstore.exact_scenario_problems`` alone -- exact check names and child labels, each child's actual outcome and an
    identity of this scenario, platform, HEAD, tree and policy (*context*, what the gate measured) -- the same function the
    reader of retained evidence applies. Counts are never enough for it.

    v0.8.2 Phase 9B-1T: a contract that names an independent expectation is also held to *expectation*, the one the gate
    established before the scenario started (:func:`candidate_expectation`), never anything the scenario wrote.
    """
    exact = runstore.exact_contract(requires)
    if exact is not None:
        return runstore.exact_scenario_problems(name, verdict, folder, exact, context or {"head": head},
                                                expectation=expectation)
    problems: list[str] = []
    try:
        identity = json.loads((folder / "identity.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        identity = None
        problems.append(f"no readable identity.json beside the verdict ({type(exc).__name__}): the PASS names no source")
    if identity is not None:
        if not isinstance(identity, dict) or not head or identity.get("head") != head:
            found = identity.get("head") if isinstance(identity, dict) else type(identity).__name__
            problems.append(f"the scenario measured HEAD {found!r}, this run is of {head!r}")
        elif identity.get("scenario", name) != name:
            problems.append(f"identity.json is of scenario {identity.get('scenario')!r}")
    try:
        runs = json.loads((folder / "runs.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        runs = None
        problems.append(f"no readable runs.json beside the verdict ({type(exc).__name__})")
    if runs is not None and (not isinstance(runs, list) or len(runs) != verdict.get("runs")):
        size = len(runs) if isinstance(runs, list) else type(runs).__name__
        problems.append(f"runs.json records {size} run(s), the verdict counts {verdict.get('runs')!r}")
    if not isinstance(requires, dict) or not requires:
        return problems + [f"the policy states no pass_requires for {name}, so nothing says what its PASS must contain"]
    names = [item.get("name") for item in verdict.get("checks", []) if isinstance(item, dict)]
    text = [item for item in names if isinstance(item, str)]
    if len(names) < int(requires.get("checks", 1)):
        problems.append(f"{len(names)} checks, the scenario has at least {requires.get('checks')}")
    if not isinstance(verdict.get("runs"), int) or verdict["runs"] < int(requires.get("runs", 1)):
        problems.append(f"{verdict.get('runs')!r} runs, the scenario has at least {requires.get('runs')}")
    missing = [wanted for wanted in requires.get("names", []) if wanted not in names]
    if missing:
        problems.append(f"required checks are missing: {missing[:8]}")
    for prefix, least in sorted((requires.get("families") or {}).items()):
        found = sum(1 for item in text if item.startswith(prefix))
        if found < int(least):
            problems.append(f"{found} checks named {prefix!r}*, the scenario has at least {least}")
    return problems


def _worst(statuses) -> str:
    """FAIL outranks BLOCKED outranks NOT RUN (plan §6.1). Nothing to judge is NOT RUN, never PASS."""
    seen = set(statuses)
    for status in _SEVERITY[:4]:
        if status in seen:
            return status
    return "NOT RUN"


def _tail(path: Path) -> str:
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - SUMMARY_BYTES))
            return handle.read().decode("utf-8", "replace")
    except OSError:
        return ""


def _guard_identity_problems(report: dict, config: Path) -> list[str]:
    """The report must have been written by this tree's runner over this run's configuration."""
    if "unreadable" in report:
        return []  # already a failure, reported as such
    problems = []
    if report.get("runner_sha256") != _sha256_of(TESTS_DIR / "guarded_pytest.py"):
        problems.append("runner hash differs")
    if report.get("config_sha256") != _sha256_of(config):
        problems.append("configuration hash differs")
    return problems


def _pinned_pytest() -> str | None:
    """The gate's one pytest pin: the ``dev`` dependency group of the root ``pyproject.toml`` (v0.8.2 Phase 4; the
    developer profile installs exactly it through uv)."""
    import tomllib

    try:
        project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for entry in project.get("dependency-groups", {}).get("dev", []):
        found = re.fullmatch(r"pytest==(\S+)", str(entry).strip())
        if found:
            return found.group(1)
    return None


def _report_lines(results: dict, directory: Path) -> list[str]:
    tags = {"NOT RUN": "NOT RUN", "NOT APPLICABLE": "N/A"}
    lines = ["=" * 60, "verify.py — Audiobook Creation Tool gate", "=" * 60, f"  mode: {results['mode']}"]
    for check in results["checks"]:
        line = f"  [{tags.get(check['status'], check['status'])}] {check['name']:<8}"
        if check["detail"]:
            line += f" - {str(check['detail'])[:400]}"
        lines.append(line)
    pending = [item["id"] for item in results.get("pending_requirements", [])]
    release = results.get("coverage", {}).get("release_pending", {})
    lines += ["-" * 60, f"  RESULT: {results['status']}"]
    if results["mode"] == "full":
        waiting = [f"{kind} {len(items)} feature(s)" for kind, items in sorted(release.items())]
        lines.append("  scope: the full release partition of this checkout; NOT full acceptance or release readiness"
                     + (f"; NOT RUN: {', '.join(pending)}" if pending else "")
                     + (f"; release-pending: {', '.join(waiting)}" if waiting else ""))
    elif results["status"] == "PASS":
        lines.append(f"  scope: {results['mode']} selection only; NOT full acceptance")
    lines += ["=" * 60, f"  evidence: {directory}"]
    return lines


#: What stands in a logged or recorded command line for an argument that names an owner-private path (R3, C2).
WITHHELD_ARGUMENT = "<withheld: names a local-only path>"


def redact_argv(argv, local_only=None) -> list[str]:
    """The command line as it may be logged or recorded (Phase 1A-1 R3, C2): an argument -- or an ``--option=value`` value --
    naming a local-only path (relative, or absolute inside this checkout) becomes WITHHELD_ARGUMENT. Without a usable policy
    nothing can be told apart, so every argument is withheld and only their count is kept."""
    argv = [str(item) for item in argv]
    local_only = _local_only() if local_only is None else local_only
    try:
        private = git_changes.private_predicate(local_only,
                                                case_sensitive=git_changes.repo_files.probe_case_sensitive(REPO_ROOT))
    except git_changes.PrivacyViolation:
        return [f"<{len(argv)} argument(s) withheld: the local-only policy is unavailable>"] if argv else []
    root = os.path.normcase(os.path.abspath(REPO_ROOT))

    def names_private(text: str) -> bool:
        values = [text] + ([text.split("=", 1)[1]] if text.startswith("-") and "=" in text else [])
        for value in values:
            if not value:
                continue
            if os.path.isabs(value) or (len(value) > 1 and value[1] == ":"):
                full = os.path.normcase(os.path.abspath(value))
                if not full.startswith(root + os.sep):
                    continue  # outside this checkout: no local-only entry can name it
                value = os.path.relpath(os.path.abspath(value), REPO_ROOT)
            if private(value.replace("\\", "/")):
                return True
        return False

    return [WITHHELD_ARGUMENT if names_private(item) else item for item in argv]


def _execute_run(args, argv: list[str], established: dict, plan: execution_plan.ExecutionPlan | None = None,
                 plan_error: str | None = None) -> int:
    try:
        directory = runstore.reserve_run_dir(OUTPUTS_ROOT, REPO_ROOT, args.mode)
    except runstore.RunRefused as exc:
        print(f"verify.py: refusing to create a run: {exc}", file=sys.stderr)
        return runstore.EXIT_INVALID
    argv = redact_argv(argv)  # R3 (C2): before the first log line and the start record
    record = runstore.RunRecord(directory)
    run = GateRun(args, argv, record, established, plan, plan_error)
    try:
        run.mark()
        record.log(f"verify.py run {record.run_id}; argv {argv}; error mode {established}")
        run.execute()
        results = run.finalize()
        print("\n".join(_report_lines(results, directory)))
        return results["exit_code"]
    except KeyboardInterrupt:
        _interrupt_attempt(run, "interrupted (KeyboardInterrupt)")
        record.log(f"INTERRUPTED (KeyboardInterrupt) during gate {run.current_gate}; no result was recorded")
        record.mark("interrupted", reason="interrupted (KeyboardInterrupt)", started_at=run.started_at,
                    current_gate=run.current_gate, interrupted_at=runstore.now_utc())
        print(f"verify.py: INCOMPLETE - interrupted during gate {run.current_gate}; evidence: {directory}", file=sys.stderr)
        return runstore.EXIT_INTERRUPTED
    except BaseException as exc:
        _interrupt_attempt(run, f"error: {type(exc).__name__}: {exc}")
        record.log(f"ERROR during gate {run.current_gate}; no result was recorded\n{traceback.format_exc()}")
        record.mark(run.lifecycle, reason=f"error: {type(exc).__name__}: {exc}", started_at=run.started_at,
                    current_gate=run.current_gate, failed_at=runstore.now_utc())
        raise
    finally:
        record.close()


def _interrupt_attempt(run: GateRun, reason: str) -> None:
    """An admitted attempt that did not reach its terminal record is recorded interrupted (it blocks the next attempt until
    manual recovery) and its lock released. Never a terminal result; never a refund."""
    attempt = run.attempt
    if attempt is None or not attempt.lock.owned:
        return
    try:
        attempt.interrupt(reason)
        run.record.log(f"admission: attempt {attempt.id} recorded interrupted; manual recovery is required")
    except BaseException as exc:  # noqa: BLE001 - the original exception is the one that propagates
        run.record.log(f"admission: attempt {attempt.id} could not be recorded interrupted ({type(exc).__name__}); its record "
                       "still blocks the next attempt")


def _admission_command(args) -> int:
    """--admission-status (read-only), --admission-init (create the protected control directory once) and
    --admission-recover ATTEMPT (manual recovery by verified job state). Inside routine verification only a synthetic
    fixture's own authority may be written."""
    authority, why = admission.authority_for(REPO_ROOT)
    if authority is None:
        print(f"verify.py: {why}", file=sys.stderr)
        return runstore.EXIT_BLOCKED
    if args.admission_status:
        print(json.dumps(admission.status(authority), indent=1))
        return runstore.EXIT_PASS
    if routine_context.in_routine() and authority.kind != "synthetic":
        print("verify.py: refused: the production admission authority is never written inside routine verification",
              file=sys.stderr)
        return routine_context.REFUSED_EXIT
    try:
        if args.admission_init:
            if authority.kind == "production" and not admission.console_input():
                raise admission.Refused("noninteractive", "--admission-init requires an interactive input and output console")
            store = admission.ControlStore(authority)
            lock = admission.Lock(authority)
            if admission.IS_WINDOWS:
                lock.acquire()  # the named machine-wide mutex exists apart from the directory it serializes
                try:
                    created = store.initialize()
                    store.verify()
                finally:
                    release = lock.release()
            else:
                # Revision 50: on POSIX the lock is a flock on the control directory itself, so it cannot exist before the
                # directory does. The directory's creation is its own serialization (an exclusive mkdir; a second initializer
                # is refused, nothing is replaced); then the new directory is locked and verified under that lock.
                try:
                    created = store.initialize()
                except FileExistsError as exc:
                    raise admission.Refused("control-exists", f"{exc.filename} already exists (another initialization "
                                                              "created it); nothing was replaced") from None
                lock.acquire()
                try:
                    store.verify()
                finally:
                    release = lock.release()
            if release.get("released") is not True or release.get("closed") is not True:
                raise admission.Refused("lock-release", f"initialization mutex release is unresolved: {release}")
            print(f"admission: initialized {authority.control} for {created['mutex']}")
            return runstore.EXIT_PASS
        outcome = admission.recover(authority, args.admission_recover)
        print(json.dumps(outcome, indent=1))
        return runstore.EXIT_PASS
    except admission.Refused as exc:
        print(f"verify.py: admission refused ({exc.kind}): {exc}", file=sys.stderr)
        return runstore.EXIT_BLOCKED


def _not_in_place(directory: Path) -> str | None:
    """Why this is not where the gate wrote a run, directly below ``outputs/`` with no link on the way, or None.

    Plan section 10: a copied run is rejected as current acceptance and its directory name is not trusted. A copy normally keeps
    its folder name, and its id, nonce and manifest travel with it, so its place is the one thing a copy cannot bring along.
    """
    path = Path(os.path.abspath(directory))
    if Path(os.path.normcase(path.parent)) != Path(os.path.normcase(os.path.abspath(OUTPUTS_ROOT))):
        return f"{path} is not directly below {OUTPUTS_ROOT}"
    try:
        runstore.refuse_links(path, REPO_ROOT)
    except runstore.RunRefused as exc:
        return str(exc)
    return None


def _status_command(args) -> int:
    directory = Path(args.status)
    if not directory.is_absolute():
        directory = REPO_ROOT / directory
    legacy = (directory / "result.json").is_file() and not (directory / runstore.RESULTS_NAME).exists()
    if legacy or LEGACY_EVIDENCE_ROOT in directory.parents:
        print(f"legacy evidence: {runstore.read_legacy_evidence_status(directory)}. A historical record of its own source, "
              "under the old schema; never current acceptance.")
        return runstore.EXIT_NOT_RUN
    identity, environment = (tree_fingerprint(), environment_identity()) if args.require_current else (None, None)
    outcome = runstore.read_run_status(directory, identity, environment)
    displaced = _not_in_place(directory)
    if displaced and outcome["current"] is not None:
        outcome["current"], outcome["identity_differences"] = "elsewhere", [displaced]
    print(f"status: {outcome['status']}" + (f" (run {outcome['results'].get('run_id')})" if outcome["results"] else ""))
    if displaced and outcome["valid"]:
        print(f"  not in place: {displaced}")
    for problem in outcome["problems"]:
        print(f"  problem: {problem}")
    if args.require_current:
        print(f"  current: {outcome['current']} {outcome.get('identity_differences', '')}")
    if outcome["status"] in ("INCOMPLETE", "INVALID"):
        return runstore.EXIT_NOT_RUN
    code = runstore.EXIT_FOR_STATUS.get(outcome["status"], runstore.EXIT_NOT_RUN)
    if args.require_current and code == runstore.EXIT_PASS and outcome["current"] != "exact":
        if outcome["current"] == "docs-only":
            print("  code, tests, policy, locks and environment match; only documents differ. That is not the same source: "
                  "this evidence carries forward only with the docs checks rerun and both SHAs recorded (plan section 13.3)")
        elif outcome["current"] == "elsewhere":
            print("  a run is current only where the gate wrote it; a copy or a link is a record of that run, not acceptance "
                  "of this source (plan section 10)")
        elif any(str(item).startswith("privacy:") for item in outcome.get("identity_differences") or []):
            print("  privacy requirements are not met (tracked local-only paths, an unusable local-only policy or a withheld "
                  "identity): nothing is current until they are")
        else:
            print("  this PASS does not describe the current source and environment")
        return runstore.EXIT_NOT_RUN
    if args.require_current and code == runstore.EXIT_PASS and outcome["results"]:
        # v0.8.2 Phase 9B-1F: a historical scenario PASS (sealed before, or under another, exact contract) stays authentic
        # as a record of its own run but is not acceptance of the current candidate.
        try:
            ineligible = runstore.qualification_eligibility(outcome["results"], load_policy())
        except PolicyError as exc:
            ineligible = [f"the current policy cannot be read ({exc})"]
        # v0.8.2 Phase 9B-2: a full or qualification PASS stands for the current candidate only with its admission, owned
        # stages and verified cleanup (act-admission/2); earlier runs keep their historical semantics.
        ineligible += admission.eligibility(outcome["results"], REPO_ROOT, directory)
        for problem in ineligible:
            print(f"  not eligible: {problem}")
        if ineligible:
            return runstore.EXIT_NOT_RUN
    return code


def _evidence_command(args) -> int:
    """The incremental-evidence ledger (helpers/evidence_ledger.py). Prints EVIDENCE, never RESULT: it is not a gate run."""
    # Phase 1A-1 R3 (C2): the policy and the current map (privacy and no-follow admission) come first; saved maps are read
    # only after, each filtered as it is consumed (evidence_ledger.admit_names).
    try:
        policy = load_policy()
        local_only = policy["changed"]["local_only"]
        current = evidence_ledger.blob_map(REPO_ROOT, local_only=local_only)
    except PolicyError as exc:
        print(f"EVIDENCE: BLOCKED: the policy is unusable: {exc}")
        return runstore.EXIT_BLOCKED
    except (git_changes.PrivacyViolation, git_changes.ChangeError, RuntimeError, OSError) as exc:
        print(f"EVIDENCE: BLOCKED: {exc}")
        return runstore.EXIT_BLOCKED
    roots = [OUTPUTS_ROOT, *[Path(item) if Path(item).is_absolute() else REPO_ROOT / item for item in (args.evidence_root or [])]]
    runs, skipped = evidence_ledger.load_runs(REPO_ROOT, roots, local_only=local_only)
    head = evidence_ledger._git(REPO_ROOT, "rev-parse", "HEAD").strip()
    environment = environment_identity()
    sys.path.insert(0, str(GATE_DIR))
    import acceptance_runner

    registry = acceptance_runner.load_scenarios()
    tools = {sid: scenario.tool for sid, scenario in registry.items()}
    requirements: list[dict] = []
    tests, journeys, scenarios = list(args.test or []), list(args.journey or []), [args.scenario] if args.scenario else []
    if not (tests or journeys or scenarios):
        block = policy.get("darwin_p1b", {})
        darwin = policy.get("acceptance", {}).get("darwin_map", {})
        for requirement in block.get("requirements", []):
            requirements.append(requirement)
            if requirement["kind"] == "journeys":
                journeys += [sid for sid, entry in darwin.items() if entry.get("class") == "automated" and not entry.get("pending_phase")]
            elif requirement["kind"] == "tests":
                tests += requirement["tests"]
            elif requirement["kind"] == "scenario":
                scenarios.append(requirement["scenario"])
    tests, journeys, scenarios = (list(dict.fromkeys(group)) for group in (tests, journeys, scenarios))
    items = evidence_ledger.build_items(REPO_ROOT, policy, tests=tests, journeys=journeys, scenarios=scenarios, journey_tools=tools)
    entries = {(item.kind, item.id): evidence_ledger.assess(item, runs, current, head, environment, policy, root=REPO_ROOT)
               for item in items}
    print(f"incremental evidence at HEAD {head[:12]} ({len(runs)} recorded runs read; {len(skipped)} not admissible: unfinished, "
          "unsealed or altered)")
    for entry in entries.values():
        print(f"  {entry['status']:<31} {entry['kind']:<8} {entry['item']}  -- {entry['why']}")
        for path in entry.get("changed", [])[:5]:
            print(f"{'':44}changed: {path}")
    verdicts = [entry["status"] for entry in entries.values()]
    if requirements:
        print("\nP1B requirements (verification.json darwin_p1b):")
        verdicts = []
        for requirement in requirements:
            kind = requirement["kind"]
            if kind == "journeys":
                status = evidence_ledger.worst(entries[("journey", sid)]["status"] for sid in journeys)
            elif kind == "tests":
                status = evidence_ledger.worst(entries[("test", test)]["status"] for test in requirement["tests"])
            elif kind == "scenario":
                status = entries[("scenario", requirement["scenario"])]["status"]
            elif kind == "owner-visual":
                status = _owner_visual_status(policy, current)
            elif kind == "blocked-permission":
                status = f"BLOCKED - needs {requirement['permission']}"
            elif kind == "approved-exception":
                status = approved_exception_label(requirement)
            elif kind == "later-phase":
                status = f"NOT RUN - LATER PHASE ({requirement['phase']})"
            else:
                status = "NOT APPLICABLE - JUSTIFIED"
            label = {"PASS (current)": "AUTOMATED PASS", "PREVIOUSLY PASS - NOT AFFECTED": "AUTOMATED PASS (carried)",
                     "FAIL": "AUTOMATED FAIL"}.get(status, status)
            verdicts.append(label)
            print(f"  {label:<40} {requirement['id']}: {requirement['what'][:110]}")
    plan = evidence_ledger.rerun_plan(list(entries.values()), "macos" if sys.platform == "darwin" else "windows")
    if plan:
        print("\nTo rerun exactly what is not current:")
        for line in plan:
            print(f"  {line}")
    outcome, code = evidence_outcome(verdicts)
    print(f"\nEVIDENCE: {outcome} (incremental bookkeeping; not a canonical gate PASS -- the final release gate runs in full on the "
          "finalized SHA on both platforms)")
    return code


#: The label every owner-approved P1B exception starts with. Never "PASS": the behaviour it names stays unverified.
APPROVED_EXCEPTION = "APPROVED P1B EXCEPTION"


def approved_exception_label(requirement: dict) -> str:
    """An owner-approved exception, as the ledger shows it: the issue, that the behaviour is UNVERIFIED, who decided, when it
    is revisited. A requirement that does not carry all four is refused rather than shown as accepted."""
    missing = [key for key in ("issue", "decided", "revisit") if not str(requirement.get(key, "")).strip()]
    if missing:
        return f"BLOCKED - the exception record lacks {', '.join(missing)}"
    return (f"{APPROVED_EXCEPTION} - {requirement['issue']} UNVERIFIED (owner decision {requirement['decided']}; revisit "
            f"{requirement['revisit']})")


def evidence_outcome(verdicts) -> tuple[str, int]:
    """The ledger's one-line outcome from its requirement verdicts. Pure.

    A failure, then anything blocked, then anything not current (a rerun the change needs, a requirement that never ran, the
    owner's visual record re-opened by an application change) each outrank a completion. An owner-approved exception is
    never a pass: it is named in the outcome, and it never stands in for any other requirement -- every other verdict is
    judged as if it were not there.
    """
    verdicts = [str(verdict) for verdict in verdicts]
    exceptions = [verdict for verdict in verdicts if verdict.startswith(APPROVED_EXCEPTION)]
    others = [verdict for verdict in verdicts if not verdict.startswith(APPROVED_EXCEPTION)]
    if any(verdict.startswith(("FAIL", "AUTOMATED FAIL")) for verdict in others):
        return "FAIL", runstore.EXIT_FAIL
    if any(verdict.startswith("BLOCKED") for verdict in others):
        return "BLOCKED", runstore.EXIT_BLOCKED
    if any(verdict.startswith(("NEEDS RERUN", "NOT RUN")) and not verdict.startswith("NOT RUN - LATER") for verdict in others):
        return "INCOMPLETE", runstore.EXIT_NOT_RUN
    if any(verdict.startswith("NEEDS RE-REVIEW") for verdict in others):
        return "AWAITING THE OWNER'S VISUAL RE-REVIEW", runstore.EXIT_NOT_RUN
    if exceptions:
        named = "; ".join(verdict.split(" - ", 1)[1].split(" ", 1)[0] for verdict in exceptions)
        return f"COMPLETE WITH {len(exceptions)} {APPROVED_EXCEPTION}(S) ({named}: UNVERIFIED)", runstore.EXIT_PASS
    return "COMPLETE", runstore.EXIT_PASS


def _owner_visual_status(policy: dict, current: dict) -> str:
    """The owner's reported visual acceptance carries while the application's code is the code they looked at.

    A path the policy names as never selecting anything (``changed.no_selection``, e.g. the owner's own untracked
    ``scripts/project-status.py``) is not the application, here as in the ledger."""
    pattern = policy.get("darwin_p1b", {}).get("owner_visual_record", "")
    not_code = tuple(policy.get("changed", {}).get("no_selection", []))
    found = sorted((REPO_ROOT / "files" / "dev-work" / "macos-acceptance" / "evidence").glob("*/owner-visual-acceptance.json"))
    for path in reversed(found):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        sha = record.get("code_sha") or record.get("sha")
        if not sha or path.parent.name != record.get("sha"):
            continue
        try:
            then = evidence_ledger.blob_map_at(REPO_ROOT, sha, local_only=policy.get("changed", {}).get("local_only", []))
        except RuntimeError:
            return f"NOT RUN - the owner's record names {str(sha)[:12]}, which this repository does not have"
        moved = [p for p in evidence_ledger.changed_between(then, current)
                 if p.startswith(("scripts/", "config.toml")) and not (not_code and p.startswith(not_code))]
        if moved:
            return f"NEEDS RE-REVIEW - {len(moved)} application file(s) changed since the owner looked at {sha[:12]}"
        return f"OWNER VISUAL ACCEPTANCE (reported at {sha[:12]}; application unchanged since)"
    return f"NOT RUN - no owner visual record ({pattern})"


class _OnceOnly(argparse.Action):
    """A single-value option. Given twice, argparse would let the last win in silence, so --platform macos --platform windows
    would step around the platform refusal and --status <missing> --status <good> would read PASS. Empty is never a value."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"{option_string} may be given only once")
        if not values:
            parser.error(f"{option_string} may not be empty")
        setattr(namespace, self.dest, values)


class _GateParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(runstore.EXIT_INVALID, f"{self.prog}: error: {message}\n")


_HELP_EPILOG = """\
modes: quick (no selector); focused needs --test or --feature; changed takes an optional --base REV (default: HEAD against
the working tree); regression needs --component; qualification needs exactly one --scenario or one or more --journey; full
takes no selector. --plan resolves and prints the execution plan of any of them and runs nothing.

execution (GATE.md, v0.8.2): quick, focused, changed and regression execute and are routine. full and qualification
--scenario execute only with the owner's authorization for that run. qualification --journey prints its plan only (exit 3).
focused never runs a journey: --journey is a qualification selector.

--preflight-only and --collect-only leave evidence and never establish acceptance; they go only with an executable plan.

exit codes: 0 PASS for the requested scope; 1 FAIL; 2 BLOCKED, a prerequisite is unavailable; 3 NOT RUN or incomplete,
including no tests executed or a plan printed; 64 invalid invocation or configuration; 130 interrupted. Exit 0 does not imply
release readiness.

--audit-scratch lists every child of the scratch root with its owning run, size and whether it is in use, and changes nothing.

--status reads a finished run back and checks it holds together, read-only. With --require-current a PASS must also describe
the current source and environment and still be where the gate wrote it; its digests, installation and place decide, never
the directory name.
"""


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = _GateParser(prog="verify.py", description="The verification gate of the Audiobook Creation Tool.",
                         epilog=_HELP_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", action=_OnceOnly, choices=MODES, help="what to verify; see below")
    parser.add_argument("--test", action="append", metavar="ID",
                        help="focused: a test module or node id under files/tests (repeatable)")
    parser.add_argument("--feature", action="append", metavar="ID",
                        help="focused: a stable feature id from coverage.json, such as ACT.TTS.CANCEL (repeatable)")
    parser.add_argument("--component", action="append", metavar="ID",
                        help="regression: a reviewed component of verification.json, such as tts (repeatable)")
    parser.add_argument("--journey", action="append", metavar="ID",
                        help="qualification: a native and real-media journey registered in verification.json (repeatable; plan "
                             "only); never a focused selector")
    parser.add_argument("--base", action=_OnceOnly, metavar="REF",
                        help="changed: also include the committed candidate side since the merge base of REF and HEAD")
    parser.add_argument("--platform", action=_OnceOnly, choices=("windows", "macos"), help="refuse to run (BLOCKED) on any other platform")
    parser.add_argument("--scenario", action=_OnceOnly, choices=(*SCENARIO_NAMES, *DARWIN_SCENARIO_NAMES),
                        help="qualification: the named scenario")
    parser.add_argument("--network", action=_OnceOnly, metavar="POLICY", help="qualification: a network policy the scenario declares; there is "
                                                            "no way to turn isolation off")
    parser.add_argument("--plan", action="store_true", help="resolve and print the execution plan; run and write nothing")
    parser.add_argument("--preflight-only", action="store_true", help="prove the prerequisites; run no test")
    parser.add_argument("--collect-only", action="store_true", help="also collect and check the partition; run no test")
    parser.add_argument("--label", action=_OnceOnly, metavar="NAME", help="a short name recorded with the run")
    parser.add_argument("--status", action=_OnceOnly, metavar="RUN_DIR", help="read a run back instead of starting one")
    parser.add_argument("--require-current", action="store_true", help="with --status: a PASS must describe the current source and environment")
    parser.add_argument("--audit-scratch", action="store_true", help="report who owns each scratch folder; removes nothing")
    parser.add_argument("--evidence", action="store_true", help="incremental evidence bookkeeping over recorded runs; runs nothing")
    parser.add_argument("--evidence-root", action="append", metavar="DIR",
                        help="with --evidence: also read the runs below this outputs folder (another worktree of this repository)")
    parser.add_argument("--admission-status", action="store_true", help="read the heavyweight admission authority; changes nothing")
    parser.add_argument("--admission-init", action="store_true",
                        help="create the protected admission control directory once (never replaces one)")
    parser.add_argument("--admission-recover", action=_OnceOnly, metavar="ATTEMPT",
                        help="manual recovery of one interrupted or unresolved attempt, by its recorded jobs")
    args = parser.parse_args(argv)
    chosen = [args.admission_status, args.admission_init, bool(args.admission_recover)]
    if any(chosen):
        if sum(chosen) != 1 or any((args.mode, args.status, args.evidence, args.audit_scratch, args.require_current,
                                     args.test, args.feature, args.component, args.journey, args.scenario, args.plan)):
            parser.error("--admission-status, --admission-init and --admission-recover each stand alone")
        return args
    if args.evidence:
        if args.component or args.feature or args.base or args.plan:
            parser.error("--evidence takes --test, --journey, --scenario and --evidence-root only")
        if args.mode or args.status or args.audit_scratch:
            parser.error("--evidence stands alone (with --test, --journey, --scenario, --evidence-root)")
        if args.test:
            try:
                args.test = [selection_rules.parse_selector(raw).split("::", 1)[0] for raw in args.test]
            except selection_rules.SelectorError as exc:
                parser.error(str(exc))
        return args
    if args.evidence_root:
        parser.error("--evidence-root goes with --evidence")
    if args.audit_scratch:
        if args.mode or args.status or args.require_current:
            parser.error("--audit-scratch stands alone")
        return args
    if bool(args.mode) == bool(args.status):
        parser.error("give exactly one of --mode and --status")
    if args.status:
        if args.plan:
            parser.error("--plan goes with --mode")
        return args
    if args.require_current:
        parser.error("--require-current goes with --status")
    if args.mode == "focused" and args.journey:
        parser.error(execution_plan.journey_migration())
    if args.mode != "focused" and (args.test or args.feature):
        parser.error("--test and --feature go with --mode focused")
    if args.mode == "focused" and not (args.test or args.feature):
        parser.error("--mode focused needs --test or --feature; an empty selection is not a test run")
    if args.mode != "regression" and args.component:
        parser.error("--component goes with --mode regression")
    if args.mode == "regression" and not args.component:
        parser.error("--mode regression needs at least one --component; there is no unnamed or 'all' regression")
    if args.mode != "changed" and args.base:
        parser.error("--base goes with --mode changed")
    if args.mode != "qualification" and (args.scenario or args.network or args.journey):
        parser.error("--scenario, --journey and --network go with --mode qualification")
    if args.mode == "qualification" and bool(args.scenario) == bool(args.journey):
        parser.error("--mode qualification needs exactly one --scenario or one or more --journey, not both")
    if args.network and not args.scenario:
        parser.error("--network goes with a qualification --scenario")
    if any(not str(value).strip() for value in [*(args.test or []), *(args.feature or []), *(args.component or []),
                                                 *(args.journey or [])]):
        parser.error("a selector may not be empty")
    if args.preflight_only and args.collect_only:
        parser.error("--preflight-only and --collect-only are alternatives")
    if args.plan and (args.preflight_only or args.collect_only):
        parser.error("--plan runs nothing; it does not go with --preflight-only or --collect-only")
    if args.mode == "qualification" and args.collect_only:
        parser.error("a qualification scenario has no test collection to stop at")
    if args.network and args.network not in _SCENARIO_NETWORK.get(args.scenario, ()):
        parser.error(f"--network {args.network!r} is not a policy of scenario {args.scenario!r}")
    try:
        if args.label:
            runstore.validate_label(args.label)
        if args.test:
            args.test = [selection_rules.parse_selector(raw) for raw in args.test]
    except (runstore.RunRefused, selection_rules.SelectorError) as exc:
        parser.error(str(exc))
    return args


# Named here as well as in the policy so a bad --network is refused before anything exists; a test keeps the two equal.
_SCENARIO_NETWORK = {"edge-low-memory": ("online-edge",), "fresh-windows": ("online-setup",)}


def main(argv: list[str] | None = None) -> int:
    # First, before anything can start a child: a gate launched from any terminal must not hang on a dialog.
    established = winproc.establish_error_mode()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # a test name the console cannot encode must not crash a finished run
            stream.reconfigure(errors="backslashreplace")
    args = _parse_args(argv)
    if args.admission_status or args.admission_init or args.admission_recover:
        return _admission_command(args)
    if args.audit_scratch:
        print("\n".join(scratch_store.audit_lines(scratch_store.audit(SCRATCH_ROOT, OUTPUTS_ROOT))))
        return runstore.EXIT_PASS
    if args.status:
        return _status_command(args)
    if args.evidence:
        return _evidence_command(args)
    plan_error = None
    try:
        plan = resolve_plan(args)
    except (execution_plan.PlanError, git_changes.ChangeError, effect_rules.DeclarationError) as exc:
        print(f"verify.py: invalid request: {exc}", file=sys.stderr)
        return runstore.EXIT_INVALID
    except (PolicyError, GuardedSpecError, ValueError) as exc:
        if args.plan or not _activated(args):
            print(f"verify.py: the policy cannot resolve a plan: {exc}", file=sys.stderr)
            return runstore.EXIT_INVALID
        plan, plan_error = None, f"the policy cannot resolve a plan: {exc}"  # the run's own checks name the cause
    if args.plan or (plan is not None and not plan.executable_now):
        if (args.preflight_only or args.collect_only) and not args.plan:
            print(f"verify.py: invalid request: --preflight-only and --collect-only go only with an executable plan; "
                  f"{plan.activation}", file=sys.stderr)
            return runstore.EXIT_INVALID
        return _print_plan(plan, explicit=args.plan)
    # v0.8.2 Phase 1A-1 (R1): inside routine verification (a pytest process, or any child of one) the gate never executes a
    # run, wherever it lies -- this checkout, another checkout, a copy; reading, planning and --help stay available. The one
    # exception is a reviewed synthetic fixture tree, whose journey and scenario launches still refuse unless they start a
    # declared stand-in (helpers/routine_context.py; check_operation in run_acceptance and check_scenario).
    routine_context.refuse_under_routine("verify.py", "native-desktop", argv=[], root=REPO_ROOT,
                                         origin=str(REPO_ROOT / routine_context.ORCHESTRATOR))
    return _execute_run(args, list(sys.argv if argv is None else argv), established, plan, plan_error)


# --------------------------------------------------------------------------- #
# The execution plan (v0.8.2 Phase 1A-1)
# --------------------------------------------------------------------------- #
def _activated(args) -> bool:
    """Whether this request's mode may execute (GATE.md): every routine mode, full, qualification --scenario."""
    return args.mode != "qualification" or bool(args.scenario)


def guarded_group_map() -> dict[str, list[str]]:
    spec = load_guarded_spec()
    return {} if spec is None else {group["name"]: list(group["modules"]) for group in spec["groups"]}


def _policy_digest() -> str:
    digest = hashlib.sha256()
    for path in (POLICY_FILE, COVERAGE_FILE, TESTS_DIR / GUARDED_SPEC_NAME):
        try:
            digest.update(path.name.encode() + b"\0" + path.read_bytes() + b"\n")
        except OSError:
            digest.update(path.name.encode() + b"\0<missing>\n")
    return digest.hexdigest()


def _candidate(policy: dict, digest: str) -> dict:
    """The candidate identity of a plan (Phase 1A-1 R1, C4): the selection identity ``helpers/git_changes.py`` computes for
    a changed plan, for every plan -- HEAD, the index entries, the working bytes of every changed and untracked path (local-only
    paths excluded, never read) and the policy digest -- so two candidates with the same porcelain status but different bytes
    differ. Diagnostic, not an authorization identity (its ``limitation`` says what Phase 1A-2 must bind)."""
    try:
        return git_changes.selection_identity(REPO_ROOT, policy_digest=digest,
                                              local_only=policy.get("changed", {}).get("local_only", []))
    except (OSError, subprocess.CalledProcessError) as exc:
        return {"available": False, "error": f"{type(exc).__name__}", "limitation": git_changes.IDENTITY_LIMITATION}


def plan_request(args) -> execution_plan.Request:
    return execution_plan.Request(mode=args.mode, tests=tuple(args.test or ()), features=tuple(args.feature or ()),
                                  components=tuple(args.component or ()), scenario=args.scenario,
                                  journeys=tuple(args.journey or ()), base=args.base)


def plan_context(request: execution_plan.Request) -> execution_plan.Context:
    """Everything a plan is resolved from. Reads policy, coverage, the guarded specification, Git and test source text; never
    imports a test module, probes a capability, starts a child or writes anything."""
    policy, coverage = load_policy(), load_coverage()
    groups = guarded_group_map()
    native = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
    closures = evidence_ledger.Closures(REPO_ROOT)
    classifier = effect_rules.Classifier(REPO_ROOT, policy, closures)
    scenarios = {**policy.get("scenarios", {}), **policy.get("darwin_scenarios", {})}
    platforms = {**{name: "windows" for name in policy.get("scenarios", {})},
                 **{name: "macos" for name in policy.get("darwin_scenarios", {})}}
    # Revision 47: only a declared synthetic gate fixture inside routine verification may route its inert Windows-scenario
    # recipes on this host; a real tree, or any other declaration, keeps every scenario on its own platform.
    hosted = routine_context.synthetic_host_scenarios(REPO_ROOT, SCENARIO_NAMES)
    platforms.update({name: native for name in hosted})
    digest = _policy_digest()
    # One no-follow inventory per snapshot, shared by selector identity, the closures and the classifier (R1, H4 and C1).
    context = execution_plan.Context(policy=policy, coverage=coverage, groups=groups, native_platform=native,
                                     effects_for=classifier, scenarios=scenarios, scenario_platform=platforms,
                                     candidate=_candidate(policy, digest) if request.mode != "changed" else {},
                                     policy_digest=digest, inventory=closures.inventory)
    if hosted:
        context.facts = {**context.facts, "synthetic_host_scenarios": sorted(hosted)}
    if request.mode == "changed":
        changes = git_changes.collect(REPO_ROOT, base=request.base, local_only=policy.get("changed", {}).get("local_only", []))
        context.candidate = {**git_changes.candidate_identity(REPO_ROOT, changes, digest, closures.inventory),
                             "limitation": git_changes.IDENTITY_LIMITATION}
        index = selection_rules.ReverseIndex(REPO_ROOT, closures)
        context.routing = selection_rules.route_changes(changes, policy, coverage, index, native_platform=native,
                                                        known_journeys=context.known_journeys())
    return context


def resolve_plan(args) -> execution_plan.ExecutionPlan:
    request = plan_request(args)
    return execution_plan.resolve(request, plan_context(request))


def _print_plan(plan: execution_plan.ExecutionPlan, *, explicit: bool) -> int:
    """The plan as JSON, then one human line. Nothing ran: exit 3, or 2 when the plan targets another native platform."""
    record = plan.record()
    print(json.dumps(record, indent=1, ensure_ascii=False))
    reason = "--plan: nothing ran" if explicit else f"{plan.mode}: {plan.activation}"
    print(f"PLAN: {plan.status} ({len(plan.pytest_selectors())} pytest selector(s), {len(plan.static_checks)} static "
          f"check(s), {len(plan.journeys)} journey(s), {len(plan.withheld)} withheld, {len(plan.obligations)} obligation(s), "
          f"{len(plan.gaps)} gap(s)); {reason}. A plan is never a PASS.")
    return runstore.EXIT_BLOCKED if plan.status == "BLOCKED" else runstore.EXIT_NOT_RUN


if __name__ == "__main__":
    sys.exit(main())
