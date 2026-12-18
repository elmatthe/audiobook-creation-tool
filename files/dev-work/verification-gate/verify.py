#!/usr/bin/env python3
"""verify.py — the one verification gate of the Audiobook Creation Tool.

Run it with the project environment's interpreter, from any directory:

    env\\.venv\\Scripts\\python.exe files/dev-work/verification-gate/verify.py --mode focused --test tests/features/tts/test_cancel_semantics.py [--test <node id>]
    ... --mode <any mode> ... --plan                 resolve and print the execution plan; nothing runs, nothing is written
    ... --mode quick | --mode changed [--base REV] | --mode regression --component ID | --mode focused --feature ID
    ... --mode qualification --scenario NAME | --mode qualification --journey ID [--journey ...] | --mode full
    ... --status files/dev-work/verification-gate/outputs/<run> [--require-current]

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
  qualification  exactly one --scenario (executes when an agent runs it deliberately; never inside routine verification)
                 or a set of --journey IDs (plan only). A scenario that needs the network runs only with the --network
                 policy it declares. Scenarios: m4b-scaling and edge-low-memory (Windows), the native macOS checks.
  full           the complete release partition: native journeys first, then the whole ordinary suite, deps, docs,
                 docnames, config, the collection partition, the coverage inventory and the gate's self-tests. Agent-run
                 and heavy; never routine. Not full acceptance or release readiness.

v0.9.0 P01-A retired the owner-operated heavyweight admission, the incremental evidence ledger (--evidence), the guarded
runner and the exact-contract qualification scenarios (fresh-windows, optional-engines, fresh-macos). Git history holds them.

Ordinary pytest runs as `python -s -m pytest` in a scrubbed environment (no PYTHONPATH, startup or user-site code, opt-ins
or pytest overrides) under a supervised stage (helpers/winproc.py: deadline, kill-on-close Job or process group, survivors
reported). conftest.py installs the small routine guard (tests/support/routine_effects.py) before any test module is
imported: the routine marker every child inherits, opt-ins scrubbed, network and real model loads refused in-process; the
heavyweight entrypoints refuse themselves under the marker.

The gates of a full run, always in this order and all of them even after a failure:

  acceptance  real Windows input into isolated instances of the real application, real media in and out, judged from outside
            (acceptance_runner.py, helpers/acceptance_report.py). First, because it needs the desktop while someone is at it, and a locked
            session reads BLOCKED, never a pass. Takes over the mouse and keyboard for its few minutes: nothing else should be used meanwhile.
  pytest    tests/ (tests/pytest.ini, its rootdir: node ids are read back as repository paths, tests/<area>/...). Exit 0
            alone never passes: the JUnit report and the session's own record must exist and agree
            with it. In a full run only, the tests that declare a heavyweight effect (ACT_EFFECTS) are granted the effects
            the plan declares (tests/support/routine_effects.py GRANTED_ENV); no routine run is.
  deps      every uv project (the base and each engine's own) declares only exact pins, and uv lock --check (offline,
            the copy's own uv, a private empty uv cache, never env/cache) proves each uv.lock matches its pyproject.toml.
  docs      Changelog.md and Briefing.md are de-templated, with a real version entry.
  docnames  md-instructions/ holds the five canonical documents under their exact names and nothing else (active plans
            live in files/plans/).
  config    the committed files/config/config.toml (the root until v0.9.0 P04-E) parses, every key validates and its
            version matches (v0.9.0 P01-C removed the [development] developer_mode check with that setting).

Every executed invocation owns one new directory below outputs/, and no other. See results.json, summary.md, start.json,
selection.json (the execution plan), logs/ and reports/ there. outputs/ is ignored and disposable; the next run recreates
it. Runs written by the old gate stay where they are and read as legacy, never as current acceptance.

Exit codes are the contract: 0 PASS for the requested scope, 1 FAIL, 2 BLOCKED (a prerequisite is unavailable), 3 NOT RUN or
incomplete (including no tests executed, a plan printed, or a plan not activated), 64 invalid invocation or configuration,
130 interrupted (Ctrl-C; on POSIX 143 by SIGTERM and 129 by SIGHUP, which stop the run the same way, v0.9.0 P04-E2).
Windows error dialogs are turned off for this process and everything it starts before anything starts
(helpers/winproc.py explains why that matters and what can undo it).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
import traceback
from pathlib import Path

GATE_DIR = Path(__file__).resolve().parent
# files/dev-work/verification-gate/verify.py: the repository root is three levels above this folder.
REPO_ROOT = GATE_DIR.parents[2]

_on_path = str(GATE_DIR) in sys.path
if not _on_path:
    sys.path.insert(0, str(GATE_DIR))
from helpers import acceptance_report, coverage_model, import_closure, pytest_reports, runstore, scratch as scratch_store, selection as selection_rules, winproc  # noqa: E402
from helpers import effects as effect_rules, execution_plan, git_changes  # noqa: E402
from helpers import inventory as inventory_tools  # noqa: E402

if not _on_path:
    sys.path.remove(str(GATE_DIR))



def _load_routine_context():
    """The routine guard's marker contract, ``tests/support/routine_context.py`` (v0.9.0 P07-A: the gate's ``helpers/`` before),
    loaded by path under the one module name every refusing root shares, so this process holds one copy."""
    name = "act_gate_routine_context"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "tests" / "support" / "routine_context.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


routine_context = _load_routine_context()
SOURCE_ROOT = REPO_ROOT / "src"
# The pytest suite is dev-only and lives under tests/ (not shipped; files/tests/ until v0.9.0 P04-D). Every pytest stage runs
# with its explicit configuration, so tests/ is the rootdir and pytest names a test relative to it (core/test_x.py::t). The
# gate's identity of a test stays its repository path (tests/core/test_x.py::t): selectors, policy node ids and records all
# use it, and the session probe and JUnit report are read back through TEST_ID_ROOT (pytest_reports id_root).
TESTS_DIR = REPO_ROOT / "tests"
PYTEST_INI = TESTS_DIR / "pytest.ini"
TEST_ID_ROOT = TESTS_DIR.relative_to(REPO_ROOT).as_posix()
MD_DIR = REPO_ROOT / "md-instructions"
CHANGELOG = MD_DIR / "Changelog.md"
BRIEFING = MD_DIR / "Briefing.md"
# v0.9.0 P04-E: the shipped defaults moved from the root (act.core.config.CONFIG_RELATIVE).
CONFIG_FILE = REPO_ROOT / "files" / "config" / "config.toml"
# Application imports resolve from this checkout's src directory.
IMPORT_ROOT = SOURCE_ROOT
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
# Untracked files can change what is tested only here: a new test, source file or gate helper not yet added. Other
# untracked trees (pytest scratch under files/run-temp/, local notes) are deliberately outside the fingerprint. v0.9.0 P04-A:
# src (the act package) is application source beside scripts until P04-F deletes scripts.
FINGERPRINT_UNTRACKED_SCOPES: tuple[str, ...] = (
    "scripts", "src", "env", "tests", "files/dev-work/verification-gate", "files/dev-work/feature-map")
# Which identity a path belongs to, first match wins. Documentation is separate so a docs-only commit can truthfully carry
# code evidence forward; everything not named is "other", which never carries. v0.8.2 (R3 evidence finding): GATE.md and the
# published review summaries are documentation, so publishing a report never makes executable evidence stale.
DIGEST_CLASSES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("docs", ("files/dev-work/verification-gate/GATE.md", "files/codex-summary-for-remote-access/")),
    ("policy", ("files/dev-work/verification-gate/", "files/dev-work/feature-map/", "tests/pytest.ini", ".gitignore",
                ".gitattributes")),
    ("tests", ("tests/", "files/test-files/")),
    ("locks", ("env/",)),
    ("source", ("scripts/", "src/", "files/config/", "config.toml", "Setup_and_Run-")),
    ("docs", ("md-instructions/", "files/plans/", "files/release-history/", "files/documentation-history/", "README.md",
              "REPO-STRUCTURE.md")),
)
_OUTPUTS_RELATIVE = "files/dev-work/verification-gate/outputs/"
#: The application qualification scenarios kept in v0.9.0 P01-A: the M4B Converter at scale and Edge under low memory
#: (Windows), and the native macOS checks. The installation qualifications (fresh-windows, optional-engines, the manual
#: fresh-macos procedure) were retired with mandatory offline repair and the retired engines. v0.9.0 D-90-1-R1 added the
#: close of the real application during work, one per platform.
SCENARIO_NAMES = ("m4b-scaling", "edge-low-memory", "close-during-work")
DARWIN_SCENARIO_NAMES = ("macos-native-dialogs", "macos-visual", "macos-kx10", "macos-close-during-work")
#: Where the owner's signed macOS manual evidence lives, one folder per candidate SHA (ignored; never committed).
DARWIN_MANUAL_EVIDENCE = REPO_ROOT / "files" / "dev-work" / "macos-acceptance" / "evidence"


def platform_scenarios() -> tuple[str, ...]:
    return DARWIN_SCENARIO_NAMES if sys.platform == "darwin" else SCENARIO_NAMES
MODES = execution_plan.MODES
GATE_ORDER = ("acceptance", "pytest", "deps", "docs", "docnames", "config")
# Never inherited by a stage: each could narrow, extend or redirect what pytest runs without appearing on its command line.
_SCRUBBED_ENV_PREFIXES = ("PYTEST_", "_PYTEST", "ACT_GATE_")
# v0.8.2: startup customization, real-engine opt-ins and destination overrides never reach any stage (R3-01: the stage's
# interpreter starts clean; tests/support/routine_effects.py scrubs the opt-ins again inside pytest).
_SCRUBBED_ENV = {"PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONINSPECT", "PYTHONBREAKPOINT", "PYTHONUSERBASE",
                 "PYTHONEXECUTABLE", "PYTHONPLATLIBDIR", "ACT_P2_EVIDENCE", "ACT_XHE_PROOF_APPLE_CAF", "ACT_MAC_FFMPEG",
                 "ACT_VERIFY_GRANTED_EFFECTS", "ACT_VERIFY_GRANT_HOLDER"}
# v0.9.0 P04-B/C-R5-A2: ACT_VERIFY_GRANT_HOLDER (tests/support/routine_context.py HOLDER_ENV) is published only by a granted
# pytest process for its own direct children; an ambient one never reaches a stage.
#: tests/support/routine_effects.py GRANTED_ENV: set by this gate on a full run's pytest stage alone (never inherited).
GRANTED_ENV = "ACT_VERIFY_GRANTED_EFFECTS"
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
#: The active implementation plan, whose relative links the quick doc-links check also holds to existing paths.
ACTIVE_PLAN = "ACT-v0.9.0-Architecture-and-Codebase-Simplification.md"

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


class PolicyError(ValueError):
    """verification.json or coverage.json is unusable."""


def uv_projects() -> list[Path]:
    """The app's base project and every engine's own (``act.runtime.engines`` names them). A synthetic gate fixture
    carries no engine registry: its base project is its only one."""
    base = REPO_ROOT / "env"  # act.runtime.env.env_paths.base_project; spelled here so a synthetic fixture needs no application
    if not (IMPORT_ROOT / "act" / "runtime" / "engines.py").is_file():
        return [base]
    if str(IMPORT_ROOT) not in sys.path:
        sys.path.insert(0, str(IMPORT_ROOT))
    from act.runtime import engines as registry

    return [base] + [REPO_ROOT.joinpath(*item.project.split("/")) for item in registry.DEFINITIONS if item.project]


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


#: v0.9.0 P04-E3: the folder, inside the ``deps`` check's own uv operation scratch (``env/uv/t/<id>/``), that serves as
#: its private uv cache instead of the copy's ``env/cache/uv``.
DEPS_UV_CACHE = "cache"


def check_requirements(projects: list | None = None) -> tuple[str, bool, str]:
    """Every uv project (the base and each engine's own) declares only exact pins, and its ``uv.lock`` matches its
    ``pyproject.toml`` (``uv lock --check --offline`` through ``act.runtime.env.uv``: no network, and since v0.9.0
    P04-E3 nothing written outside the check's own uv operation folder, whose private empty cache
    (:data:`DEPS_UV_CACHE`) replaces the copy's package cache ``env/cache/uv`` for these uv processes).

    v0.8.2 Phase 5C replaced the check of ``scripts/requirements.txt`` against its hash lock; Phase 6 retired those files.
    The lock check is not run only for a declared synthetic gate fixture (``routine_context.synthetic_fixture``:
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
    from act.runtime.env import uv as uv_runner

    problem = uv_runner.uv_problem(REPO_ROOT)
    if problem:
        return _fail("deps", f"the pinned uv is not installed in this copy ({problem}); start Setup_and_Run once")
    stale: list[str] = []
    flags = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {}
    try:
        with uv_runner.Operation(REPO_ROOT) as operation:
            env = uv_runner.environment(REPO_ROOT, operation, offline=True)
            # v0.9.0 P04-E3: the check never uses the copy's package cache (env/cache/uv, the owner's repair
            # cache). On an interpreter-cache miss -- after an OS update re-keys it, measured twice on HOME-PC -- uv
            # writes there. The lock check needs no package from any cache (offline, it passes from an empty one),
            # so it gets a fresh empty cache inside its own uv operation folder, removed with that folder when the
            # check ends (a killed check's is cleared like any gone operation's, uv_runner.clear_stale_scratch).
            # Setup and repair keep env/cache/uv.
            isolated = operation.path / DEPS_UV_CACHE
            isolated.mkdir()
            env["UV_CACHE_DIR"] = str(isolated)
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
    except (uv_runner.TargetRefused, OSError) as exc:  # v0.9.0 P04-E3: before any uv process; never a pass
        return _fail("deps", f"uv.lock was not checked: the check's own uv operation folder or private cache could "
                             f"not be made ({exc})")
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
    """The committed files/config/config.toml parses and every key validates.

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
        from act.core import config as shared_config
        from act.core.version import VERSION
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
                                                            REPO_ROOT / PLANS_RELATIVE / ACTIVE_PLAN]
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
    for path in (POLICY_FILE, COVERAGE_FILE):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"{path.name}: {exc}")
    try:
        tomllib.loads(CONFIG_FILE.read_text(encoding="utf-8"))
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
    withholds what it would read (tree_fingerprint, the change set, the argv record), and the run stops at its own policy check."""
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
    exclusion_problems = coverage_model.platform_exclusion_problems(policy)
    if exclusion_problems:
        raise PolicyError(f"{path.name}: {'; '.join(exclusion_problems[:5])}")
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
    """An explicit plan's ordinary selectors. Only the full plan's ``ORDINARY_PARTITION`` stands for the whole ordinary suite;
    there is no implicit "everything" (v0.8.2 Phase 1A-1)."""
    targets = list(targets)
    if not targets:
        raise ValueError("an empty ordinary selection has no pytest command")
    if targets == [execution_plan.ORDINARY_PARTITION]:
        return [str(TESTS_DIR)]
    if execution_plan.ORDINARY_PARTITION in targets:
        raise ValueError("the release partition cannot be combined with other selectors")
    return targets


def _pytest_prefix() -> list[str]:
    """Ordinary pytest: this interpreter, unbuffered, without the user site directory, in the scrubbed stage environment, on
    the suite's own configuration named explicitly (v0.9.0 P04-D): tests/pytest.ini and its directory as the rootdir, whatever
    the selectors, so the stage and a developer's ``pytest -c tests/pytest.ini`` read the same configuration."""
    return [sys.executable, "-u", "-s", "-m", "pytest", "-c", str(PYTEST_INI)]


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
        #: Why no plan could be resolved (the policy was unusable); preflight names it first.
        self.plan_error = plan_error
        self.argv = argv
        self.record = record
        self.established = established
        self.directory = record.directory
        self.checks: list[dict] = []
        self.stages: list[dict] = []
        self.probes: dict[str, pytest_reports.Probe] = {}
        self.collected_ordinary: list[str] | None = None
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
        self.scratch_root: Path | None = None
        self.invocation_error: str | None = None
        self.scope = {"platform": sys.platform, "profile": args.mode, "full_acceptance": False}
        self.acceptance: acceptance_report.Judgement | None = None
        self.coverage_result: coverage_model.CoverageResult | None = None
        #: Qualification scenarios this run executed, and their verdicts.
        self.qualified: dict[str, str] = {}
        #: The requirements the scenario's PASS was judged by (sealed with the result for its reader).
        self.scenario_contract: dict | None = None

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

        def started(result: winproc.ChildResult) -> None:
            self.record.log(f"{log.stem} child started, pid {result.pid}, ownership {result.ownership}, "
                            f"error mode {result.error_mode_at_launch}")

        result = winproc.run_supervised(
            argv, log_path=log, cwd=REPO_ROOT, env=env, timeout=budget.get("timeout_seconds", 600),
            stall=budget.get("stall_seconds"), progress_paths=progress, drain=budget.get("drain_seconds", 15),
            kill_wait=budget.get("kill_wait_seconds", 20), on_start=started)
        self.record.log(f"{log.stem} child pid {result.pid} ended: {result.ended}, exit {result.returncode}, "
                        f"{result.seconds:.1f}s, remaining {result.remaining}, survivors {result.survivors}"
                        + (f", doubts {result.doubts}" if result.doubts else ""))
        return result

    def stage_env(self, temp: Path, *, probe: Path | None = None, token: str = "") -> dict:
        env = {key: value for key, value in os.environ.items()
               if key.upper() not in _SCRUBBED_ENV and not key.upper().startswith(_SCRUBBED_ENV_PREFIXES)
               and not _SCRUBBED_OPT_IN.match(key.upper())}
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
        # Preflight first, as selection always followed it: a broken interpreter is named by its own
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
        self.enter("running")
        self.run_acceptance(plan)
        self.run_ordinary(plan)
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
            # request (this command line) under the current policy, classification and candidate.
            request = plan_request(self.args)
            execution_plan.admit(plan, request, plan_context(request))
            if not plan.executable_now:
                raise execution_plan.PlanError(f"{plan.mode}: {plan.activation}")
        except (execution_plan.PlanError, PolicyError, git_changes.ChangeError,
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
        return self.preflight_children()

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
            self.check("interpreter", "BLOCKED", f"pytest {found.group(1)} here; env/pyproject.toml's dev group pins {pin}")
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
        try:
            for effect in effects or ["real-app-launch"]:
                routine_context.check_operation(effect, f"the qualification scenario {name}", root=REPO_ROOT,
                                                stand_in=f"{routine_context.GATE}{runner}", argv=command,
                                                recipe="scenario-runner")
        except PermissionError as exc:
            self.check(f"scenario:{name}", "BLOCKED", f"{exc}: the scenario did not start")
            return
        env = self.stage_env(scratch / "t")
        if scenario.get("pytest_nodes"):
            # v0.9.0 D-90-1-R1: this scenario is a pytest session of the declared nodes its policy names. As for a full
            # run's pytest stage, the gate alone grants their effects, to this stage alone; routine_effects still admits
            # each node only what its own module declares for it.
            env[GRANTED_ENV] = ",".join(effects)
            self.record.log(f"qualification stage granted: {env[GRANTED_ENV]}")
        try:
            result = self.supervise("qualification", command, log=log, env=env, progress=(folder / "progress.log",))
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
            self.scenario_contract = {"scenario": name, "pass_requires": scenario.get("pass_requires")}
            problems = scenario_evidence_problems(name, verdict, folder, self.identity_start.get("head"),
                                                  scenario.get("pass_requires"))
            self.check(f"scenario-evidence:{name}", "FAIL" if problems else "PASS",
                       "; ".join(problems[:8]) if problems else
                       f"its own identity names this run's HEAD, its runs are recorded, and every check the policy requires of "
                       f"a PASS is there ({len(judged)} checks, {verdict.get('runs')} runs)")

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
            parsed = pytest_reports.read_probe(probe, token, id_root=TEST_ID_ROOT)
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
        if not plan.release_partition:
            self.check("collection", "PASS", "selected scope collected")
            return True
        return self.check_partition()

    def _write_inventory(self, name: str, nodes: list[str], skips: list[dict]) -> None:
        with open(self.directory / "collection" / f"{name}.txt", "x", encoding="utf-8", newline="\n") as sink:
            sink.write("".join(f"{node}\n" for node in nodes))
        self.module_skips.update(row["id"] for row in skips if row["id"].endswith(".py"))

    def check_partition(self) -> bool:
        inventory = self.policy["inventory"]
        prefix = TEST_ID_ROOT
        # v0.9.0 P04-D: test modules live in the area folders below tests/ (tests/<area>/test_x.py), never in tests/ itself.
        disk = {path.relative_to(REPO_ROOT).as_posix() for path in TESTS_DIR.rglob("test_*.py")}
        problems = pytest_reports.partition_problems(
            self.collected_ordinary or [], disk, prefix, self.module_skips, set(inventory.get("modules_without_tests", {})))
        ordinary_count = len(self.collected_ordinary or [])
        if ordinary_count < inventory["minimum_ordinary"]:
            problems.append(f"{ordinary_count} ordinary tests collected, fewer than the required {inventory['minimum_ordinary']}")
        facts = {"ordinary": ordinary_count, "modules_on_disk": len(disk), "module_level_skips": sorted(self.module_skips)}
        runstore.write_json_atomic(self.directory / "collection" / "partition.json", {"problems": problems, **facts})
        if problems:
            self.check("partition", "FAIL", "; ".join(problems[:6]), **facts)
            return False
        self.check("partition", "PASS", f"{ordinary_count} tests covering all {len(disk)} test modules on disk", **facts)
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
        env = self.stage_env(scratch / "t", probe=probe, token=token)
        granted = sorted({effect for effects in self.declared_nodes().values() for effect in effects}) \
            if plan.mode == "full" else []
        if granted:
            # The release partition's declared heavyweight tests (ACT_EFFECTS) may do what they declare, each only its own
            # (routine_effects.admitted checks the running node's own declaration), and nothing else.
            env[GRANTED_ENV] = ",".join(granted)
            self.record.log(f"pytest stage granted: {env[GRANTED_ENV]}")
        result = self.supervise("pytest", command, log=log, progress=(probe,), env=env)
        report = pytest_reports.read_junit(junit, token, id_root=TEST_ID_ROOT)
        parsed = pytest_reports.read_probe(probe, token, id_root=TEST_ID_ROOT)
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
        code = f"import sys; sys.path.insert(0, {str(SOURCE_ROOT)!r}); " + "; ".join(f"import {name}" for name in modules)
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
        temp_problems = self.remove_temp(status)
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
        self.write_summary(results)
        # The log is an artifact like any other, so it is finished before the manifest hashes it.
        self.record.log("\n".join(_report_lines(results, self.directory)))
        self.record.log(f"complete: RESULT {status}")
        self.record.close()
        return self.record.finalize(results)

    def check_requested_scope(self) -> None:
        """Phase 1A-1 R1 (M1): every item of the admitted plan's reported scope executed. A requested node that static
        enumeration could not validate (a parametrized id, a generated test, a class with a base class) or that the session
        did not run is not covered by a stage's exit status. Judged only when every test stage itself passed: a stage that
        failed or did not run already makes the run non-PASS, with its own reason."""
        plan = getattr(self, "admitted_scope_plan", None)
        stages = [check for check in self.checks if check["name"] == "pytest"]
        if plan is None or not plan.scope or not stages or any(check["status"] not in ("PASS", "NOT APPLICABLE")
                                                                  for check in stages):
            return
        executed = {node if node.startswith(f"{TEST_ID_ROOT}/") else f"{TEST_ID_ROOT}/{node}"
                    for probe in self.probes.values() for node in probe.executed()}
        missing = execution_plan.unexecuted(plan, executed)
        self.check("requested-scope", "FAIL" if missing else "PASS",
                   f"{len(missing)} item(s) of the requested scope never executed: {missing[:6]}" if missing else
                   f"every one of the {len(plan.scope)} requested scope item(s) executed")

    def declared_nodes(self) -> dict[str, list[str]]:
        """The release partition's declared heavyweight nodes (``ACT_EFFECTS``): the only tests a full run's pytest stage
        is granted anything for, each its own effects only (kept from v0.8.2 Phase 9B-2 without the admission around it)."""
        classifier = effect_rules.Classifier(REPO_ROOT, self.policy, import_closure.Closures(REPO_ROOT))
        nodes = {}
        for relative in sorted(p for p in _git(REPO_ROOT, "ls-files", "-z", "--", TEST_ID_ROOT).split("\0")
                               if re.fullmatch(re.escape(TEST_ID_ROOT) + r"/(.*/)?test_[^/]*\.py", p or "")):
            for key, effects in classifier.facts(relative).declared.items():
                nodes[relative if key == "*" else f"{relative}::{key}"] = sorted(effects)
        return nodes

    def lifecycle_reached_tests(self) -> bool:
        return any(c["name"] in ("acceptance", "pytest") for c in self.checks)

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
        if self.collected_ordinary is None:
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

        ``coverage-inventory`` is the inventory itself: reviewed, every discovered surface mapped, every application source file named
        by a feature, no dangling id, test, scenario, symbol or document (the per-file review stamps were retired in v0.9.0 P01-A). A full run also holds every test id to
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
            collected = set(self.collected_ordinary)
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
        # v0.9.0 P04-B/C-R5-B1: satisfaction is judged on this platform; only what the policy explicitly declares inapplicable here is set
        # aside, and a feature with nothing applicable here earns nothing.
        self.coverage_result = coverage_model.evaluate(
            coverage, scenarios=scenarios, passed_tests=passed, passed_scenarios=passed_scenarios, collected=collected,
            required_tools=list(policy.get("required_tools", [])), qualification_scenarios=SCENARIO_NAMES,
            exclusions=coverage_model.platform_exclusions(self.policy, sys.platform))
        result = self.coverage_result
        result.problems = problems
        (self.directory / "coverage-report.md").write_text("\n".join(coverage_model.report_lines(result)) + "\n", encoding="utf-8", newline="\n")
        if reviewed_required:
            self.check("coverage-inventory", "FAIL" if problems else "PASS",
                       "; ".join(problems[:8]) + (f" (and {len(problems) - 8} more in coverage-report.md)" if len(problems) > 8 else "")
                       if problems else f"checked; {result.inventoried} features, {result.surfaces.get('static', 0)} static and "
                                        f"{result.surfaces.get('live', 0)} live surfaces indexed, every application source file mapped; "
                                        "the live index is judged by inventory.live-surfaces",
                       required=self.args.mode == "full")
        else:
            self.check("coverage-inventory", "NOT APPLICABLE", "this policy does not require a reviewed inventory", required=False)
        if not full:
            self.check("coverage", "NOT APPLICABLE", f"this {self.args.mode} run satisfied {result.satisfied_required} of {result.required} required "
                                                     "entries; only a full run judges satisfaction", required=False)
            return
        # A blocked journey is reported as blocked by its own check, and what it would have satisfied stays visible in the report. Only a
        # run whose acceptance stage passed can be held to having satisfied everything.
        judged = self.acceptance is not None and self.acceptance.status == "PASS"
        unsatisfied = result.unsatisfied if judged else []
        failing = [*([] if reviewed_required else problems), *(f"required but not satisfied in this full run: {item}" for item in unsatisfied[:20])]
        pending = ", ".join(f"{kind} {len(items)}" for kind, items in sorted(result.release_pending.items())) or "none"
        # What this run could not be held to stays visible (v0.9.0 P04-B/C-R5-B1); the verdict and its precedence are unchanged.
        platform = (f"; on {result.platform} {result.inapplicable_items} routine item(s) of {len(result.platform_exclusions)} entries are "
                    f"inapplicable by explicit policy and {len(result.platform_inapplicable)} entries have none applicable here "
                    "(owed by the other platform's full run of the same source)") if result.platform_exclusions else ""
        not_judged = "" if judged else (
            f"; satisfaction not judged because acceptance did not pass: {len(result.unsatisfied)} required entries unsatisfied here"
            + (f" ({', '.join(result.unsatisfied[:5])}{', ...' if len(result.unsatisfied) > 5 else ''})" if result.unsatisfied else ""))
        self.check("coverage", "FAIL" if failing else "PASS", "; ".join(failing[:8]) + platform if failing else
                   f"{result.mapped_required} of {result.required} required entries mapped and {result.satisfied_required} satisfied here; "
                   f"{len(result.unmapped_required)} with no routine evidence; release-pending: {pending}{platform}{not_judged}")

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
        static_only = bool(self.plan and self.plan.static_checks and not self.plan.ordinary and not self.plan.journeys)
        if status == "PASS" and self.args.mode != "qualification" and not (counts["executed"] or counts["journeys_passed"]
                                                                            or static_only):
            status = "NOT RUN"
        return status, runstore.EXIT_FOR_STATUS[status]

    def counts(self) -> dict:
        totals = {"expected": len(self.collected_ordinary or []),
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


def scenario_evidence_problems(name: str, verdict: dict, folder: Path, head: str | None, requires: dict | None) -> list[str]:
    """Why a scenario's PASS verdict is not enough to accept, from what lies beside it (v0.7.2 Phase 9, P9-03).

    The verdict is the scenario's own word. Accepting it also needs: the scenario's record of what it measured
    (``identity.json``) naming this run's HEAD and no other scenario; its runs recorded (``runs.json``), as many as the
    verdict counts; and the whole scenario, which the policy states as ``pass_requires``: a least number of checks and
    runs, the checks that must be there by name, and how many each family of checks must hold. A check that is missing
    was not passed. A scenario the policy gives no ``pass_requires`` cannot be accepted: nothing says what its PASS is.

    """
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


def _pinned_pytest() -> str | None:
    """The gate's one pytest pin: the ``dev`` dependency group of the base ``env/pyproject.toml`` (v0.8.2 Phase 4; the
    developer profile installs exactly it through uv)."""
    import tomllib

    try:
        project = tomllib.loads((REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8"))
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


#: v0.9.0 P04-E2: the POSIX signals that interrupt a run as Ctrl-C does (GATE.md, "Interruptions"). Windows has none to
#: add: the kill-on-close Job ends a stopped gate's tree, SIGHUP does not exist and SIGTERM cannot be caught there.
TERMINATION_SIGNALS: tuple = () if winproc.IS_WINDOWS else (signal.SIGTERM, signal.SIGHUP)


class GateInterrupted(BaseException):
    """SIGTERM or SIGHUP during a run (POSIX, v0.9.0 P04-E2). Raised wherever the gate is, like KeyboardInterrupt, so the
    supervised stage's tree is stopped (``winproc.run_supervised``) and the run is recorded as interrupted. Not a
    KeyboardInterrupt itself: one that escaped would end the process as if by SIGINT."""

    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum
        self.name = signal.Signals(signum).name


class _TerminationSignals:
    """The gate's own SIGTERM and SIGHUP handlers, held only while a run executes on the main thread (signal handlers
    exist only there). Before v0.9.0 P04-E2 Python's default action ended the gate at once and its stage's process group,
    a session of its own, worked on. The first such signal raises :class:`GateInterrupted`. One that arrives while an
    interruption is already being stopped (this one or Ctrl-C's) or after the result is sealed is noted and ignored, so
    the stop of the tree and the record always finish (SIGKILL still ends everything at once). Ctrl-C is untouched."""

    def __init__(self) -> None:
        self.previous: dict = {}
        self.raised: int | None = None
        self.sealed = False
        self.ignored: list[str] = []

    def install(self) -> None:
        if TERMINATION_SIGNALS and threading.current_thread() is threading.main_thread():
            for signum in TERMINATION_SIGNALS:
                self.previous[signum] = signal.signal(signum, self._handle)

    def _handle(self, signum, frame) -> None:
        if self.raised is not None or self.sealed or isinstance(sys.exc_info()[1], (KeyboardInterrupt, GateInterrupted)):
            self.ignored.append(signal.Signals(signum).name)
            return
        self.raised = signum
        raise GateInterrupted(signum)

    def restore(self) -> None:
        for signum, handler in self.previous.items():
            signal.signal(signum, signal.SIG_DFL if handler is None else handler)
        self.previous = {}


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
    signals = _TerminationSignals()
    try:
        signals.install()  # inside the try: a signal that lands while it installs is already an interruption of this run
        run.mark()
        record.log(f"verify.py run {record.run_id}; argv {argv}; error mode {established}")
        run.execute()
        results = run.finalize()
        signals.sealed = True
        print("\n".join(_report_lines(results, directory)))
        return results["exit_code"]
    except (KeyboardInterrupt, GateInterrupted) as exc:
        cause = exc.name if isinstance(exc, GateInterrupted) else "KeyboardInterrupt"
        record.log(f"INTERRUPTED ({cause}) during gate {run.current_gate}; no result was recorded")
        record.mark("interrupted", reason=f"interrupted ({cause})", started_at=run.started_at,
                    current_gate=run.current_gate, interrupted_at=runstore.now_utc())
        by = f" by {exc.name}" if isinstance(exc, GateInterrupted) else ""
        try:
            print(f"verify.py: INCOMPLETE - interrupted{by} during gate {run.current_gate}; evidence: {directory}",
                  file=sys.stderr)
        except OSError:  # SIGHUP: the terminal may be gone; the record already says what happened
            pass
        # 130 for Ctrl-C as always; 128 plus the signal's number for SIGTERM (143) and SIGHUP (129), as a shell reports.
        return 128 + exc.signum if isinstance(exc, GateInterrupted) else runstore.EXIT_INTERRUPTED
    except BaseException as exc:
        record.log(f"ERROR during gate {run.current_gate}; no result was recorded\n{traceback.format_exc()}")
        record.mark(run.lifecycle, reason=f"error: {type(exc).__name__}: {exc}", started_at=run.started_at,
                    current_gate=run.current_gate, failed_at=runstore.now_utc())
        raise
    finally:
        signals.restore()
        if signals.ignored:
            record.log(f"{', '.join(signals.ignored)} received while the run was stopping or sealed: noted, not acted on")
        record.close()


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
    return code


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

execution (GATE.md): quick, focused, changed and regression execute and are routine. full and qualification --scenario
execute when an agent runs them deliberately (heavy; never inside routine verification). qualification --journey prints its
plan only (exit 3). focused never runs a journey: --journey is a qualification selector.

--preflight-only and --collect-only leave evidence and never establish acceptance; they go only with an executable plan.

exit codes: 0 PASS for the requested scope; 1 FAIL; 2 BLOCKED, a prerequisite is unavailable; 3 NOT RUN or incomplete,
including no tests executed or a plan printed; 64 invalid invocation or configuration; 130 interrupted (Ctrl-C; on POSIX 143 by SIGTERM,
129 by SIGHUP). Exit 0 does not imply release readiness.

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
                        help="focused: a test module or node id under tests/ (repeatable)")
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
    args = parser.parse_args(argv)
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
_SCENARIO_NETWORK = {"edge-low-memory": ("online-edge",)}


def main(argv: list[str] | None = None) -> int:
    # First, before anything can start a child: a gate launched from any terminal must not hang on a dialog.
    established = winproc.establish_error_mode()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):  # a test name the console cannot encode must not crash a finished run
            stream.reconfigure(errors="backslashreplace")
    args = _parse_args(argv)
    if args.audit_scratch:
        print("\n".join(scratch_store.audit_lines(scratch_store.audit(SCRATCH_ROOT, OUTPUTS_ROOT))))
        return runstore.EXIT_PASS
    if args.status:
        return _status_command(args)
    plan_error = None
    try:
        plan = resolve_plan(args)
    except (execution_plan.PlanError, git_changes.ChangeError, effect_rules.DeclarationError) as exc:
        print(f"verify.py: invalid request: {exc}", file=sys.stderr)
        return runstore.EXIT_INVALID
    except (PolicyError, ValueError) as exc:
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
    # declared stand-in (tests/support/routine_context.py; check_operation in run_acceptance and check_scenario).
    routine_context.refuse_under_routine("verify.py", "native-desktop", argv=[], root=REPO_ROOT,
                                         origin=str(REPO_ROOT / routine_context.ORCHESTRATOR))
    return _execute_run(args, list(sys.argv if argv is None else argv), established, plan, plan_error)


# --------------------------------------------------------------------------- #
# The execution plan (v0.8.2 Phase 1A-1)
# --------------------------------------------------------------------------- #
def _activated(args) -> bool:
    """Whether this request's mode may execute (GATE.md): every routine mode, full, qualification --scenario."""
    return args.mode != "qualification" or bool(args.scenario)


def _policy_digest() -> str:
    digest = hashlib.sha256()
    for path in (POLICY_FILE, COVERAGE_FILE):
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
    """Everything a plan is resolved from. Reads policy, coverage, Git and test source text; never imports a test module,
    probes a capability, starts a child or writes anything."""
    policy, coverage = load_policy(), load_coverage()
    native = {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)
    closures = import_closure.Closures(REPO_ROOT)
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
    context = execution_plan.Context(policy=policy, coverage=coverage, native_platform=native,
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
