"""The explicit execution plan, changed selection and routine capability classification (v0.8.2 Phase 1A-1).

Pure and synthetic: every plan here is resolved from a small policy and inventory written in the test, every change set
from a throwaway Git repository, every classification from test source written into a temporary tree. Nothing here runs
the gate, a journey, a scenario or a real engine. The gate's own command-line contracts are proved from outside in
``test_verification_gate_contract.py``; this module pins the pieces those runs are built from.
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from gate_locator import GATE_DIR, REPO_ROOT

sys.path.insert(0, str(GATE_DIR))
from helpers import effects, git_changes, import_closure, selection  # noqa: E402
from helpers import execution_plan as ep  # noqa: E402

GUARD = "tests/test_guard.py"


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=ACT test", "-c", "user.email=act-test@example.invalid", "-c", "commit.gpgsign=false",
         "-c", "core.autocrlf=false", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def passthrough(selectors, explicit):
    return ep.EffectResult(executable=tuple(selectors))


def context(*, policy=None, coverage=None, effects_for=passthrough, **extra) -> ep.Context:
    base_policy = {"focused": {"required_guards": [GUARD]}, "changed": {"always": [GUARD]},
                   "quick": {"checks": [{"id": "docnames"}, {"id": "json-validity"}]},
                   "regression": {"components": {"mp3": {"tools": ["mp3-tool"]}, "gate": {"tools": [],
                                                                                          "tests": ["tests/test_gate.py"]}}},
                   "acceptance": {"required_scenarios": ["mp3.journey"], "optional_scenarios": ["mp3.optional"]}}
    base_coverage = {"features": [
        {"id": "ACT.MP3.ONE", "tool": "mp3-tool", "selection": ["tests/test_mp3.py"], "journeys": ["mp3.journey"],
         "verification": {"all_of": [{"kind": "behavior", "test": "tests/test_mp3.py::test_one"},
                                     {"kind": "native", "scenario": "mp3.journey"},
                                     {"kind": "owner", "what": "listen to it"}]}},
        {"id": "ACT.MP3.EMPTY", "tool": "mp3-tool", "selection": [], "verification": {"all_of": []}}]}
    return ep.Context(policy=policy or base_policy, coverage=coverage or base_coverage,
                      native_platform="windows", effects_for=effects_for,
                      scenarios={"edge-low-memory": {"runner": "qualification/edge.py", "effects": ["external-network"]},
                                 "fresh-macos": {"runner": "qualification/mac.py"}},
                      scenario_platform={"edge-low-memory": "windows", "fresh-macos": "macos"}, **extra)


def resolve(mode, ctx=None, **selectors) -> ep.ExecutionPlan:
    return ep.resolve(ep.Request(mode=mode, **selectors), ctx or context())


# --------------------------------------------------------------------------- #
#  The representation
# --------------------------------------------------------------------------- #
def test_every_collection_of_a_plan_defaults_to_empty_and_empty_selects_nothing():
    plan = ep.ExecutionPlan(mode="focused", kind="focused", requested=(), native_platform="windows",
                            target_platforms=("windows",))
    for name in ("static_checks", "guards", "scope", "ordinary", "journeys", "effects", "obligations", "withheld", "gaps"):
        assert getattr(plan, name) == (), name
    assert plan.scenario is None and plan.release_partition is False and plan.executable_now is False
    assert plan.status == "NOT RUN" and plan.record()["ordinary"] == []
    assert not hasattr(plan, "guarded") and "guarded" not in plan.record(), "the guarded-group split was removed (P07-A)"
    with pytest.raises(dataclasses.FrozenInstanceError):
        plan.ordinary = ("tests",)


def test_only_the_full_constructor_names_the_release_partition():
    full = resolve("full")
    assert full.ordinary == (ep.ORDINARY_PARTITION,) and full.release_partition is True
    assert full.journeys == ("mp3.journey", "mp3.optional")
    assert full.executable_now and full.activation == ep.DELIBERATE_RUN and "no download" in full.activation
    assert "owner authorization" not in full.activation, "GATE.md: a deliberate agent run (v0.9.0 P01-A; D-90-1-R2)"
    assert [item.subject for item in full.obligations] == ["scenario:edge-low-memory"], "another platform's scenario is not owed here"
    with pytest.raises(ep.PlanError):
        ep.full_plan(ep.Request(mode="full", tests=("tests/test_a.py",)), context())
    with pytest.raises(ep.PlanError):
        ep.full_plan(ep.Request(mode="focused", tests=("tests/test_a.py",)), context())
    for mode, selectors in (("focused", {"tests": ("tests/test_a.py",)}), ("quick", {}),
                            ("regression", {"components": ("mp3",)}), ("qualification", {"journeys": ("mp3.journey",)})):
        plan = resolve(mode, **selectors)
        assert plan.release_partition is False and ep.ORDINARY_PARTITION not in plan.ordinary, mode


# --------------------------------------------------------------------------- #
#  The six modes
# --------------------------------------------------------------------------- #
def test_quick_is_the_fixed_static_checks_and_executes():
    plan = resolve("quick")
    assert plan.static_checks == ("docnames", "json-validity") and plan.pytest_selectors() == ()
    assert plan.status == "COMPLETE" and plan.executable_now is True and plan.activation == ""
    with pytest.raises(ep.PlanError, match="known static checks"):
        resolve("quick", context(policy={"quick": {"checks": [{"id": "rm -rf"}]}}))


def test_focused_tests_keep_suite_order_drop_duplicates_and_add_the_required_guard():
    plan = resolve("focused", tests=("tests/test_b.py", "tests/test_a.py::test_x", "tests/test_a.py",
                                     "tests/test_b.py"))
    assert plan.ordinary == ("tests/test_a.py", "tests/test_b.py", GUARD)
    assert plan.scope == ("tests/test_b.py", "tests/test_a.py::test_x", "tests/test_a.py")
    assert plan.guards == (GUARD,) and plan.status == "COMPLETE" and plan.executable_now is True
    assert plan.requested == ("test:tests/test_b.py", "test:tests/test_a.py::test_x", "test:tests/test_a.py",
                              "test:tests/test_b.py")


def test_a_focused_feature_runs_its_tests_and_lists_its_journeys_and_owner_checks_as_obligations():
    plan = resolve("focused", features=("ACT.MP3.ONE",))
    assert plan.ordinary == (GUARD, "tests/test_mp3.py") and plan.journeys == ()
    owed = {(item.subject, item.kind) for item in plan.obligations}
    assert owed == {("journey:mp3.journey", "native"), ("owner:ACT.MP3.ONE", "owner")}
    assert plan.status == "COMPLETE" and plan.executable_now is True, "focused --feature executes (v0.8.2 simplification)"


def test_a_guard_alone_never_satisfies_requested_work():
    plan = resolve("focused", features=("ACT.MP3.EMPTY",))
    assert plan.scope == () and plan.ordinary == (GUARD,) and plan.status == "INCOMPLETE"
    assert [gap.subject for gap in plan.gaps] == ["feature:ACT.MP3.EMPTY"]

    def withhold(selectors, explicit):
        return ep.EffectResult(withheld=tuple(ep.Entry(s, "declares real-engine", "effect", ("real-engine",), s in explicit)
                                              for s in selectors))

    plan = resolve("focused", context(effects_for=withhold), tests=("tests/test_engine.py",))
    assert plan.ordinary == (GUARD,) and plan.scope == () and plan.status == "INCOMPLETE"
    assert plan.withheld[0].requested is True


def test_regression_names_its_components_and_never_all():
    plan = resolve("regression", components=("mp3",))
    assert plan.ordinary == (GUARD, "tests/test_mp3.py") and plan.executable_now is True
    assert {item.subject for item in plan.obligations} >= {"journey:mp3.journey"}
    assert resolve("regression", components=("gate",)).ordinary == ("tests/test_gate.py", GUARD)
    for components in ((), ("all",), ("no-such",)):
        with pytest.raises(ep.PlanError):
            resolve("regression", components=components)


def test_qualification_takes_one_scenario_or_a_set_of_journeys():
    scenario = resolve("qualification", scenario="edge-low-memory")
    assert scenario.scenario == "edge-low-memory" and scenario.effects == ("external-network",)
    assert scenario.executable_now is True and scenario.activation == ep.DELIBERATE_RUN
    assert resolve("qualification", scenario="fresh-macos").status == "BLOCKED", "another platform's scenario"
    journeys = resolve("qualification", journeys=("mp3.optional", "mp3.journey", "mp3.optional"))
    assert journeys.journeys == ("mp3.optional", "mp3.journey") and journeys.executable_now is False
    assert journeys.pytest_selectors() == () and journeys.static_checks == ()
    for bad in ({"journeys": ("nothing.here",)}, {"scenario": "made-up"}, {},
                {"scenario": "edge-low-memory", "journeys": ("mp3.journey",)}):
        with pytest.raises(ep.PlanError):
            resolve("qualification", **bad)


@pytest.mark.parametrize("mode, selectors, needle", [
    ("focused", {"journeys": ("mp3.journey",)}, "--mode qualification --journey"),
    ("focused", {}, "an empty selection is not a test run"),
    ("focused", {"tests": ("",)}, "may not be empty"),
    ("quick", {"tests": ("tests/test_a.py",)}, "--test does not go with --mode quick"),
    ("full", {"components": ("mp3",)}, "--component does not go with --mode full"),
    ("full", {"base": "HEAD"}, "--base does not go with --mode full"),
    ("changed", {"features": ("ACT.MP3.ONE",)}, "--feature does not go with --mode changed"),
    ("regression", {"scenario": "edge-low-memory"}, "--scenario does not go with --mode regression"),
    ("everything", {}, "unknown mode"),
])
def test_an_invalid_request_is_refused_with_a_reason(mode, selectors, needle):
    with pytest.raises(ep.PlanError, match=None) as raised:
        ep.check_request(ep.Request(mode=mode, **selectors))
    assert needle in str(raised.value)


def test_a_changed_plan_without_relevant_change_is_not_run_and_runs_no_guard():
    plan = resolve("changed", context(routing=selection.Routing()))
    assert plan.status == "NOT RUN" and plan.ordinary == () and plan.guards == () and plan.executable_now is False


def test_a_changed_test_withheld_as_heavyweight_is_a_gap_not_a_skip():
    def withhold(selectors, explicit):
        heavy = [s for s in selectors if "engine" in s]
        return ep.EffectResult(executable=tuple(s for s in selectors if s not in heavy),
                               withheld=tuple(ep.Entry(s, "declares real-engine", "effect", ("real-engine",)) for s in heavy))

    routing = selection.Routing(relevant=["tests/test_engine.py", "tests/test_a.py"],
                                tests=["tests/test_engine.py", "tests/test_a.py"])
    plan = resolve("changed", context(effects_for=withhold, routing=routing))
    assert plan.ordinary == ("tests/test_a.py", GUARD) and plan.status == "INCOMPLETE"
    assert [(gap.subject, gap.kind) for gap in plan.gaps] == [("tests/test_engine.py", "withheld")]


# --------------------------------------------------------------------------- #
#  The execution-boundary check, with its mutations
# --------------------------------------------------------------------------- #
@pytest.fixture
def valid_plan() -> ep.ExecutionPlan:
    plan = resolve("focused", tests=("tests/test_a.py", "tests/test_b.py"))
    ep.validate(plan)  # the no-change control: a resolved plan passes
    return plan


@pytest.mark.parametrize("change, needle", [
    ({"ordinary": ("tests",)}, "release partition"),
    ({"release_partition": True}, "release partition"),
    ({"journeys": ("mp3.journey",)}, "routine modes never start native work"),
    ({"scenario": "edge-low-memory"}, "routine modes never start native work"),
    ({"effects": ("real-engine",)}, "heavyweight effects"),
    ({"ordinary": ("tests/test_a.py",)}, "required guard"),
    ({"ordinary": ("tests/test_a.py", "tests/test_a.py", GUARD)}, "listed twice"),
    ({"ordinary": ("tests/test_a.py; rm x", GUARD)}, "not a test identity"),
    ({"ordinary": ("-k nothing", GUARD)}, "not a test identity"),
    ({"static_checks": ("format-disk",)}, "unknown static check"),
    ({"mode": "everything"}, "unknown mode"),
])
def test_the_boundary_refuses_a_plan_resolve_could_not_have_made(valid_plan, change, needle):
    mutated = dataclasses.replace(valid_plan, **change)
    with pytest.raises(ep.PlanError) as raised:
        ep.validate(mutated)
    assert needle in str(raised.value)


def test_the_full_plan_cannot_be_narrowed_at_the_boundary():
    full = resolve("full")
    ep.validate(full)
    for change in ({"ordinary": ("tests/test_a.py",)}, {"release_partition": False},
                   {"ordinary": (ep.ORDINARY_PARTITION, "tests/test_a.py")}):
        with pytest.raises(ep.PlanError):
            ep.validate(dataclasses.replace(full, **change))


def test_order_keeps_suite_order_and_drops_a_node_of_a_module_selected_whole():
    assert ep.order(["tests/test_b.py", "tests/test_a.py::x", "tests/test_a.py", "tests/test_c.py::t"]) == [
        "tests/test_a.py", "tests/test_b.py", "tests/test_c.py::t"]


# --------------------------------------------------------------------------- #
#  Changed files, read from Git
# --------------------------------------------------------------------------- #
LOCAL_ONLY = [".ai/", "AGENTS.md", "files/run-temp/"]


@pytest.fixture
def repo(tmp_path) -> Path:
    root = (tmp_path / "r").resolve()
    (root / "src").mkdir(parents=True)
    (root / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
    (root / "src" / "b.py").write_text("B = 1\n", encoding="utf-8")
    (root / "README.md").write_text("readme\n", encoding="utf-8")
    (root / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    return root


def collect(root, **kwargs) -> git_changes.ChangeSet:
    return git_changes.collect(root, local_only=LOCAL_ONLY, **kwargs)


def by_path(changes) -> dict:
    return {change.path: (change.status, change.old_path, change.sources) for change in changes.changes}


def test_head_is_the_default_anchor_and_every_working_stream_is_seen(repo):
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    git(repo, "add", "src/a.py")
    (repo / "src" / "b.py").write_text("B = 2\n", encoding="utf-8")
    (repo / "deep" / "er").mkdir(parents=True)
    (repo / "deep" / "er" / "new.txt").write_text("x\n", encoding="utf-8")
    (repo / "ignored").mkdir()
    (repo / "ignored" / "skip.txt").write_text("x\n", encoding="utf-8")
    changes = collect(repo)
    assert changes.base is None and changes.head == git(repo, "rev-parse", "HEAD").strip()
    assert by_path(changes) == {"src/a.py": ("M", None, ("staged",)), "src/b.py": ("M", None, ("unstaged",)),
                                "deep/er/new.txt": ("?", None, ("untracked",))}


def test_a_clean_checkout_after_a_commit_has_no_change(repo):
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    git(repo, "commit", "-qam", "c")
    assert collect(repo).changes == []


def test_a_base_adds_the_candidate_side_since_the_merge_base_and_never_the_other_side(repo):
    git(repo, "branch", "base")
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    git(repo, "commit", "-qam", "candidate")
    git(repo, "checkout", "-q", "base")
    (repo / "README.md").write_text("theirs\n", encoding="utf-8")
    git(repo, "commit", "-qam", "theirs")
    git(repo, "checkout", "-q", "main")
    changes = collect(repo, base="base")
    assert by_path(changes) == {"src/a.py": ("M", None, ("committed",))}, "the base's own README change is not ours"
    assert changes.base["ref"] == "base" and changes.base["merge_base"] == git(repo, "rev-parse", "main~1").strip()
    ancestor = collect(repo, base="HEAD~1")
    assert by_path(ancestor) == {"src/a.py": ("M", None, ("committed",))}


@pytest.mark.parametrize("base, needle", [("no-such-ref", "does not name a commit"), ("-x", "is not a revision"),
                                          (" HEAD", "is not a revision")])
def test_an_unknown_or_malformed_base_is_refused(repo, base, needle):
    with pytest.raises(git_changes.ChangeError, match=needle):
        collect(repo, base=base)


def test_an_unrelated_base_is_refused(repo):
    git(repo, "checkout", "-q", "--orphan", "other")
    git(repo, "commit", "-q", "-m", "unrelated", "--allow-empty")
    git(repo, "branch", "-q", "unrelated")
    git(repo, "checkout", "-q", "-f", "main")
    with pytest.raises(git_changes.ChangeError, match="shares no history"):
        collect(repo, base="unrelated")


def test_a_staged_change_reversed_in_the_working_tree_is_still_a_change(repo):
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    git(repo, "add", "src/a.py")
    (repo / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
    changes = collect(repo)
    assert by_path(changes)["src/a.py"][2] == ("staged", "unstaged")
    assert any("reversed in the working tree" in note for note in changes.notes)


def test_a_rename_keeps_both_paths_and_a_case_only_rename_too(repo):
    git(repo, "mv", "src/a.py", "src/renamed.py")
    git(repo, "mv", "src/b.py", "src/B.py")
    changes = collect(repo)
    found = by_path(changes)
    assert found["src/renamed.py"][:2] == ("R", "src/a.py") and found["src/B.py"][:2] == ("R", "src/b.py")
    assert set(changes.paths()) == {"src/renamed.py", "src/a.py", "src/B.py", "src/b.py"}


def test_a_staged_delete_recreated_in_the_working_tree_is_seen_from_both_sides(repo):
    git(repo, "rm", "-q", "src/a.py")
    (repo / "src" / "a.py").write_text("A = 3\n", encoding="utf-8")
    status, _old, sources = by_path(collect(repo))["src/a.py"]
    assert status == "D" and sources == ("staged", "untracked")


def test_unresolved_conflicts_are_refused(repo):
    git(repo, "checkout", "-q", "-b", "side")
    (repo / "src" / "a.py").write_text("A = 'side'\n", encoding="utf-8")
    git(repo, "commit", "-qam", "side")
    git(repo, "checkout", "-q", "main")
    (repo / "src" / "a.py").write_text("A = 'main'\n", encoding="utf-8")
    git(repo, "commit", "-qam", "main")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "merge", "-q", "side"], cwd=repo,
                   capture_output=True)
    with pytest.raises(git_changes.ChangeError, match="unresolved conflicts"):
        collect(repo)


def test_local_only_files_are_excluded_by_entry_and_count_and_never_named(repo):
    (repo / ".ai").mkdir()
    (repo / ".ai" / "private-notes.md").write_text("secret\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("private\n", encoding="utf-8")
    (repo / ".aim.txt").write_text("not local-only: a bare prefix never matches\n", encoding="utf-8")
    changes = collect(repo)
    assert by_path(changes) == {".aim.txt": ("?", None, ("untracked",))}
    assert changes.excluded == {".ai/": 1, "AGENTS.md": 1}
    assert "private-notes" not in json.dumps(changes.record())


def test_a_tracked_local_only_path_is_a_violation_and_a_gap(repo):
    (repo / "AGENTS.md").write_text("private\n", encoding="utf-8")
    git(repo, "add", "AGENTS.md")
    changes = collect(repo)
    assert changes.changes == [] and changes.violations and "AGENTS.md" in changes.violations[0]
    routing = selection.route_changes(changes, {}, {}, _index(repo), native_platform="windows", known_journeys=[])
    assert [(gap.subject, gap.kind) for gap in routing.gaps] == [("local-only", "policy-violation")]


def test_the_candidate_identity_binds_the_working_bytes_and_never_follows_a_link(repo):
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    first = git_changes.candidate_identity(repo, collect(repo), "policy")
    again = git_changes.candidate_identity(repo, collect(repo), "policy")
    assert first == again and first["paths"] == 1 and first["head"]
    (repo / "src" / "a.py").write_text("A = 3\n", encoding="utf-8")
    assert git_changes.candidate_identity(repo, collect(repo), "policy")["working_digest"] != first["working_digest"]
    assert git_changes.candidate_identity(repo, collect(repo), "other")["policy_digest"] == "other"
    target = repo.parent / "outside"
    target.mkdir()
    (target / "x.txt").write_text("outside\n", encoding="utf-8")
    link = repo / "linked"
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))  # a reparse point; needs no privilege
    else:
        link.symlink_to(target, target_is_directory=True)
    changes = collect(repo)
    git_changes.candidate_identity(repo, changes, "policy")
    assert any("link or reparse point" in problem for problem in changes.problems), changes.problems
    routing = selection.route_changes(changes, {}, {}, _index(repo), native_platform="windows", known_journeys=[])
    assert any(gap.kind == "unreadable" for gap in routing.gaps)


def test_the_name_status_parser_reads_nul_records_and_refuses_truncation():
    assert git_changes.parse_name_status("M\0a b.txt\0R100\0old\0new\0D\0gone\0") == [
        ("M", None, "a b.txt"), ("R", "old", "new"), ("D", None, "gone")]
    for text in ("M\0", "R100\0old\0"):
        with pytest.raises(git_changes.ChangeError):
            git_changes.parse_name_status(text)
    assert git_changes.matches("files/run-temp/x", "files/run-temp/") and not git_changes.matches("files/run-tempx", "files/run-temp/")


# --------------------------------------------------------------------------- #
#  Routing through the reverse import closure
# --------------------------------------------------------------------------- #
def _index(root: Path) -> selection.ReverseIndex:
    return selection.ReverseIndex(root, import_closure.Closures(root))


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def code_tree(tmp_path) -> Path:
    root = (tmp_path / "c").resolve()
    write(root, "scripts/tts/__init__.py", "")
    write(root, "scripts/tts/engine.py", "from . import voices\nVALUE = voices.NAMES\n")
    write(root, "scripts/tts/voices.py", "NAMES = ['a']\n")
    write(root, "scripts/shared/util.py", "def helper():\n    return 1\n")
    write(root, "scripts/lonely.py", "X = 1\n")
    write(root, "tests/conftest.py", "")
    write(root, "tests/test_engine.py", "from tts import engine\n\ndef test_engine():\n    assert engine.VALUE\n")
    write(root, "tests/test_util.py", "from shared.util import helper\n\ndef test_util():\n    assert helper()\n")
    write(root, "tests/test_other.py", "def test_other():\n    pass\n")
    return root


POLICY = {"changed": {"routes": {".gitignore": ["tests/test_other.py"]},
                      "static": {"md-instructions/": ["docnames", "docs"], "config.toml": ["config"]},
                      "obligations": {"Setup.bat": {"kind": "archive", "why": "a launcher: owed to the release archive"}},
                      "suite_wide": {"tests/conftest.py": ["tests/test_other.py"]},
                      "max_routed_modules": 40}}


def changed(*rows) -> git_changes.ChangeSet:
    return git_changes.ChangeSet(head="h", base=None, changes=[git_changes.Change(path, status, old, ("unstaged",))
                                                               for path, status, old in rows])


def route(root, *rows, policy=POLICY, coverage=None, native="windows", old_source=None) -> selection.Routing:
    return selection.route_changes(changed(*rows), policy, coverage or {}, _index(root), native_platform=native,
                                   known_journeys=[], old_source=old_source)


def test_a_changed_module_selects_the_tests_that_reach_it_directly_and_through_relative_imports(code_tree):
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None))
    assert routing.tests == ["tests/test_engine.py"] and routing.gaps == []
    assert route(code_tree, ("scripts/shared/util.py", "M", None)).tests == ["tests/test_util.py"]


def test_the_reverse_index_is_built_once_per_snapshot(code_tree, monkeypatch):
    closures = import_closure.Closures(code_tree)
    calls = []
    original = closures.closure
    monkeypatch.setattr(closures, "closure", lambda entries, **kw: calls.append(entries) or original(entries, **kw))
    index = selection.ReverseIndex(code_tree, closures)
    assert len(calls) == 3
    for path in ("scripts/tts/voices.py", "scripts/shared/util.py", "scripts/tts/engine.py"):
        index.consumers(path)
    assert len(calls) == 3, "a lookup must not rebuild a closure"


def test_a_deleted_or_renamed_away_module_still_finds_its_former_consumers(code_tree):
    (code_tree / "scripts" / "shared" / "util.py").unlink()
    routing = route(code_tree, ("scripts/shared/util.py", "D", None))
    assert routing.tests == ["tests/test_util.py"] and routing.gaps == []


def test_a_deleted_test_never_satisfies_itself(code_tree):
    (code_tree / "tests" / "test_util.py").unlink()
    routing = route(code_tree, ("tests/test_util.py", "D", None))
    assert routing.tests == [] and [(gap.subject, gap.kind) for gap in routing.gaps] == [
        ("tests/test_util.py", "deleted-test")]
    coverage = {"features": [{"id": "ACT.X.Y", "selection": ["tests/test_util.py", "tests/test_other.py"]}]}
    survived = route(code_tree, ("tests/test_util.py", "D", None), coverage=coverage)
    assert survived.tests == ["tests/test_other.py"] and survived.gaps == []


def test_a_parse_error_is_a_gap_never_no_dependencies(code_tree):
    write(code_tree, "scripts/shared/util.py", "def broken(:\n")
    routing = route(code_tree, ("scripts/shared/util.py", "M", None))
    assert ("scripts/shared/util.py", "unparsed") in [(gap.subject, gap.kind) for gap in routing.gaps]
    write(code_tree, "tests/test_broken.py", "def test_x(:\n")
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None))
    assert ("tests/test_broken.py", "unparsed") in [(gap.subject, gap.kind) for gap in routing.gaps]


def test_an_unreached_source_and_an_unknown_path_are_gaps_and_nothing_widens(code_tree):
    routing = route(code_tree, ("scripts/lonely.py", "M", None), ("some/new/place.bin", "A", None))
    assert routing.tests == [] and {gap.subject for gap in routing.gaps} == {"scripts/lonely.py", "some/new/place.bin"}
    assert all(gap.kind == "unmapped" for gap in routing.gaps)


def test_documents_configuration_and_launchers_route_to_static_checks_and_obligations(code_tree):
    routing = route(code_tree, ("md-instructions/Handoff.md", "M", None), ("config.toml", "M", None),
                    ("Setup.bat", "M", None), (".gitignore", "M", None))
    assert routing.static_checks == ["config", "docnames", "docs"] and routing.gaps == []  # paths in sorted order
    assert routing.tests == ["tests/test_other.py"]
    assert [(item.subject, item.kind) for item in routing.obligations] == [("archive:Setup.bat", "archive")]


def test_suite_wide_infrastructure_selects_representatives_and_keeps_the_scope_incomplete(code_tree):
    routing = route(code_tree, ("tests/conftest.py", "M", None))
    assert routing.tests == ["tests/test_other.py"]
    assert [(gap.subject, gap.kind) for gap in routing.gaps] == [("tests/conftest.py", "over-budget")]


OVER_BUDGET = {"changed": {**POLICY["changed"], "max_routed_modules": 0},
               "regression": {"components": {"tts": {"tools": ["tts-audiobook"]}, "all-m4b": {"tools": ["m4b-maker", "m4b-converter"]}}}}
TTS_FEATURE = {"features": [{"id": "ACT.TTS.X", "tool": "tts-audiobook", "source": [{"path": "scripts/tts/voices.py"}],
                             "selection": ["tests/test_engine.py"]}]}


def test_a_source_over_the_budget_runs_its_reviewed_tests_and_owes_a_runnable_component_regression(code_tree):
    """v0.9.0 P07-A. The path is resolved (its reviewed feature tests are selected), so it is no gap: what the dependents need is
    an obligation, listed and never satisfied, spelled as the id ``--mode regression --component`` takes (``tts``, not the
    coverage tool name ``tts-audiobook``; before P07-A the planner owed ``component:tts-audiobook``, which no command accepts)."""
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None), policy=OVER_BUDGET, coverage=TTS_FEATURE)
    assert routing.tests == ["tests/test_engine.py"], "the reviewed feature tests still run"
    assert routing.gaps == []
    assert [(item.subject, item.kind) for item in routing.obligations] == [("component:tts", "regression")]
    assert "over the 0-module budget" in routing.obligations[0].reason


def test_a_source_over_the_budget_that_no_reviewed_test_names_is_still_a_gap(code_tree):
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None), policy=OVER_BUDGET, coverage={})
    assert routing.tests == [] and [(gap.subject, gap.kind) for gap in routing.gaps] == [("scripts/tts/voices.py", "over-budget")]
    assert routing.obligations == []


def test_a_tool_without_a_component_of_its_own_is_a_gap_not_an_obligation_nobody_can_run(code_tree):
    coverage = {"features": [{"id": "ACT.M4B.X", "tool": "m4b-maker", "source": [{"path": "scripts/tts/voices.py"}],
                              "selection": ["tests/test_engine.py"]}]}
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None), policy=OVER_BUDGET, coverage=coverage)
    assert routing.tests == ["tests/test_engine.py"] and not routing.obligations
    assert {(gap.subject, gap.kind) for gap in routing.gaps} == {("scripts/tts/voices.py", "unmapped"),
                                                                 ("scripts/tts/voices.py", "over-budget")}
    assert any("m4b-maker" in gap.reason for gap in routing.gaps)


def test_a_shared_source_owes_the_regression_of_every_tool_it_serves(code_tree):
    coverage = {"features": [*TTS_FEATURE["features"],
                             {"id": "ACT.TTS.Y", "tool": "tts-audiobook", "source": [{"path": "scripts/tts/voices.py"}], "selection": []}]}
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None), policy=OVER_BUDGET, coverage=coverage)
    assert [item.subject for item in routing.obligations] == ["component:tts"], "one obligation per tool, not per feature"


def test_a_deleted_test_of_the_old_suite_folder_runs_where_it_went_and_is_resolved_only_by_what_git_held(code_tree):
    """v0.9.0 P07-A: a base older than P04-D shows the suite's old ``files/tests/`` paths. P07-B: a module that now lives below
    ``tests/`` under the same name is how the move is *found* and it runs, but a name is not evidence that it is the same test: without
    the old text the responsibility stays unresolved; with it, the same function over the same body resolves it, and the same
    name over another body does not."""
    named = route(code_tree, ("files/tests/test_other.py", "D", None))
    assert named.tests == ["tests/test_other.py"], "found by its module name: it still runs"
    assert named.routes["files/tests/test_other.py"] == ["test tests/test_other.py", "gap deleted-test"]
    assert [(gap.subject, gap.kind) for gap in named.gaps] == [("files/tests/test_other.py", "deleted-test")]
    assert "only its module name is left, and a name is not evidence" in named.gaps[0].reason
    old = "files/tests/test_other.py"
    held = route(code_tree, (old, "D", None), old_source={old: "def test_other():\n    pass\n"}.get)
    assert held.tests == ["tests/test_other.py"] and held.gaps == [], "the same function over the same body: verified"
    rewritten = route(code_tree, (old, "D", None),
                      old_source={old: "def test_other():\n    assert helper(4) == 5\n    assert sum([1, 2, 3]) == 6\n"}.get)
    assert rewritten.tests == ["tests/test_other.py"], "still discovered, so still run"
    assert [(gap.subject, gap.kind) for gap in rewritten.gaps] == [(old, "deleted-test")]
    assert "test_other (the name exists in 1 module(s), but none keeps 70% of the body" in rewritten.gaps[0].reason
    gone = route(code_tree, ("files/tests/test_nowhere.py", "D", None))
    assert gone.tests == [] and [(gap.subject, gap.kind) for gap in gone.gaps] == [("files/tests/test_nowhere.py", "deleted-test")]
    alive = route(code_tree, ("tests/test_other.py", "D", None))  # the working tree still holds it: routed as a changed test
    assert alive.tests == ["tests/test_other.py"] and alive.gaps == []


def test_a_deleted_current_test_that_moved_between_folders_is_found_by_its_module_name_and_resolved_by_its_functions(code_tree):
    write(code_tree, "tests/area/test_moved.py", "def test_moved():\n    pass\n")
    unread = route(code_tree, ("tests/test_moved.py", "D", None))
    assert unread.tests == ["tests/area/test_moved.py"] and [gap.kind for gap in unread.gaps] == ["deleted-test"]
    read = route(code_tree, ("tests/test_moved.py", "D", None), old_source={"tests/test_moved.py": "def test_moved():\n    pass\n"}.get)
    assert read.tests == ["tests/area/test_moved.py"] and read.gaps == []


def test_the_old_side_of_a_git_rename_is_the_move_when_the_new_path_has_routes_and_a_gap_when_it_has_none(code_tree):
    """v0.9.0 P07-A: the rename rule is not special to ``scripts/`` -> ``src/act/``: a test or a document moved anywhere is
    the same fact, and a move whose new side routes nowhere keeps both gaps."""
    write(code_tree, "tests/area/test_renamed.py", "def test_renamed():\n    pass\n")
    routing = route(code_tree, ("tests/area/test_renamed.py", "R", "tests/test_old_name.py"))
    assert routing.tests == ["tests/area/test_renamed.py"] and routing.gaps == []
    assert routing.routes["tests/test_old_name.py"] == ["renamed to tests/area/test_renamed.py; see its test routes"]
    write(code_tree, "md-instructions/New.md", "# moved\n")
    document = route(code_tree, ("md-instructions/New.md", "R", "md-instructions/Old.md"))
    assert document.gaps == [] and document.static_checks == ["docnames", "docs"], "both sides of a document move are static-routed"
    write(code_tree, "somewhere/new_thing.bin", "x")
    unrouted = route(code_tree, ("somewhere/new_thing.bin", "R", "elsewhere/old_thing.bin"))
    assert {(gap.subject, gap.kind) for gap in unrouted.gaps} == {("somewhere/new_thing.bin", "unmapped"),
                                                                 ("elsewhere/old_thing.bin", "unmapped")}


def test_a_rename_into_static_checking_never_discharges_the_behavior_of_code(code_tree):
    """v0.9.0 P07-B (C-R2). Source nothing tests (``unmapped``) renamed to a document: the destination routes only static checks, which
    say nothing about what the code did, so the old path's gap stays. Controls: the same rename between two documents is resolved
    (the old side was static too), and the unmoved source is the no-change control."""
    (code_tree / "scripts" / "lonely.py").unlink()
    write(code_tree, "md-instructions/Lonely.md", "# was code\n")
    moved = route(code_tree, ("md-instructions/Lonely.md", "R", "scripts/lonely.py"))
    assert moved.static_checks == ["docnames", "docs"], "the destination is statically checked, as ever"
    assert [(gap.subject, gap.kind) for gap in moved.gaps] == [("scripts/lonely.py", "unmapped")]
    assert "moves from production to static" in moved.gaps[0].reason and "do not discharge it" in moved.gaps[0].reason
    assert moved.routes["scripts/lonely.py"][-1].startswith("renamed to md-instructions/Lonely.md, but it moves from production to static")
    write(code_tree, "md-instructions/Moved.md", "# moved\n")
    note = route(code_tree, ("md-instructions/Moved.md", "R", "somewhere/old-notes.txt"))
    assert note.gaps == [] and note.routes["somewhere/old-notes.txt"] == ["renamed to md-instructions/Moved.md; see its static checks"], \
        "control: a static path with no route that becomes a checked document is resolved, as before"


def test_a_rename_into_another_classification_keeps_the_old_gap_although_the_new_path_runs_tests(code_tree):
    """Production source renamed into a test module: the new path runs (it is a changed test), but that is not what the old source's
    behavior was verified by; the gap stays, with why. Control: source renamed to source of the same kind resolves."""
    (code_tree / "scripts" / "lonely.py").unlink()
    write(code_tree, "tests/test_was_source.py", "def test_new():\n    pass\n")
    moved = route(code_tree, ("tests/test_was_source.py", "R", "scripts/lonely.py"))
    assert moved.tests == ["tests/test_was_source.py"]
    assert [(gap.subject, gap.kind) for gap in moved.gaps] == [("scripts/lonely.py", "unmapped")]
    assert "moves from production to test" in moved.gaps[0].reason
    write(code_tree, "scripts/shared/lonely_again.py", "X = 1\n")
    write(code_tree, "tests/test_lonely_again.py", "from shared import lonely_again\n\ndef test_x():\n    assert lonely_again.X\n")
    same = route(code_tree, ("scripts/shared/lonely_again.py", "R", "scripts/lonely.py"))
    assert same.tests == ["tests/test_lonely_again.py"] and same.gaps == []
    assert same.routes["scripts/lonely.py"] == ["renamed to scripts/shared/lonely_again.py; see its test routes"]


def test_a_renamed_test_module_whose_functions_were_replaced_is_not_resolved_by_the_new_module_running(code_tree):
    """A Git rename (the file kept enough text to be paired) whose test functions were replaced: the new module runs as a changed test,
    and that discharges nothing for the functions that are gone (before P07-B the rename cleared the old path's gap). Control: the
    same rename that keeps its function is resolved."""
    old = {"tests/test_old_name.py": "def test_kept():\n    assert helper(1) == 2\n\ndef test_lost():\n    assert helper(2) == 3\n"}.get
    write(code_tree, "tests/area/test_new_name.py", "def test_kept():\n    assert helper(1) == 2\n\ndef test_added():\n    pass\n")
    replaced = route(code_tree, ("tests/area/test_new_name.py", "R", "tests/test_old_name.py"), old_source=old)
    assert replaced.tests == ["tests/area/test_new_name.py"]
    assert [(gap.subject, gap.kind) for gap in replaced.gaps] == [("tests/test_old_name.py", "deleted-test")]
    assert any("1 of its 2 test function(s) verified" in why for _test, why in replaced.reasons)
    assert "test_lost (no successor)" in replaced.gaps[0].reason
    write(code_tree, "tests/area/test_new_name.py", "def test_kept():\n    assert helper(1) == 2\n\ndef test_lost():\n    assert helper(2) == 3\n")
    kept = route(code_tree, ("tests/area/test_new_name.py", "R", "tests/test_old_name.py"), old_source=old)
    assert kept.gaps == [] and kept.tests == ["tests/area/test_new_name.py"]


def test_the_classification_of_a_path_is_what_a_rename_must_keep():
    cases = {"tests/test_a.py": "test", "tests/area/test_a.py": "test", "files/tests/test_a.py": "test", "tests/support/helper.py": "test-support",
             "tests/conftest.py": "test-support", "src/act/core/x.py": "production", "scripts/x.py": "production",
             "files/dev-work/verification-gate/helpers/x.py": "gate", "files/dev-tools/x.py": "dev-tool", "md-instructions/Handoff.md": "static",
             "env/pyproject.toml": "static", "src/act/data.json": "static", "somewhere/else.py": "static"}
    assert {path: selection.classification(path) for path in cases} == cases


def test_a_platform_specific_change_owes_the_other_platform(code_tree):
    write(code_tree, "scripts/shared/macos_bits.py", "X = 1\n")
    routing = route(code_tree, ("scripts/shared/macos_bits.py", "M", None))
    assert ("platform:macos", "platform") in [(item.subject, item.kind) for item in routing.obligations]


def test_a_journey_route_is_a_suggested_obligation_never_a_journey_to_run(code_tree):
    policy = {"changed": POLICY["changed"], "acceptance": {"journey_routes": {"scripts/tts/": ["tts.journey"]}}}
    routing = selection.route_changes(changed(("scripts/tts/voices.py", "M", None)), policy, {}, _index(code_tree),
                                      native_platform="windows", known_journeys=["tts.journey"])
    assert [(item.subject, item.kind) for item in routing.obligations] == [("journey:tts.journey", "native")]


# --------------------------------------------------------------------------- #
#  The act package (v0.9.0 P04-A): src/ is production source, routed like scripts/
# --------------------------------------------------------------------------- #
@pytest.fixture
def package_tree(code_tree) -> Path:
    """``code_tree`` (its ``scripts/`` routing unchanged) plus a ``src/act`` package that a test reaches through
    absolute ``act.*`` imports, one module nothing reaches, and the test of it."""
    write(code_tree, "src/act/__init__.py", '"""act"""\n')
    write(code_tree, "src/act/core/__init__.py", "")
    write(code_tree, "src/act/core/jobs.py", "from act.core import paths\nVALUE = paths.ROOT\n")
    write(code_tree, "src/act/core/paths.py", "ROOT = 'r'\n")
    write(code_tree, "src/act/core/orphan.py", "X = 1\n")
    write(code_tree, "tests/test_jobs.py", "from act.core import jobs\n\ndef test_jobs():\n    assert jobs.VALUE\n")
    return code_tree


def test_a_package_module_is_routed_by_the_tests_that_import_it_through_absolute_act_imports(package_tree):
    """v0.9.0 P07-C: a production module's tests are the ones that import it themselves (one hop), resolved through absolute
    ``act.*`` imports. The test reaches ``paths`` only through ``jobs`` (two hops), which no longer routes: nothing was written
    against ``paths``, and a module no feature names and no test imports is an ``unmapped`` gap, never a quiet pass. The legacy
    ``scripts/`` routing is unchanged (it follows the whole closure)."""
    closures = import_closure.Closures(package_tree)
    assert {"src/act/core/__init__.py", "src/act/core/paths.py"} <= closures.edges("src/act/core/jobs.py")
    direct = route(package_tree, ("src/act/core/jobs.py", "M", None))
    assert direct.tests == ["tests/test_jobs.py"]
    assert [(gap.subject, gap.kind) for gap in direct.gaps] == [("src/act/core/jobs.py", "unmapped")]  # no feature names it
    assert "the test modules that import it themselves" in direct.reasons[0][1]
    two_hops = route(package_tree, ("src/act/core/paths.py", "M", None))
    assert two_hops.tests == [], "a test that reaches it only through another module is not one of its tests"
    assert [(gap.subject, gap.kind) for gap in two_hops.gaps] == [("src/act/core/paths.py", "unmapped")]
    assert route(package_tree, ("scripts/tts/voices.py", "M", None)).tests == ["tests/test_engine.py"]


def test_a_deleted_package_module_still_finds_its_former_consumers(package_tree):
    (package_tree / "src" / "act" / "core" / "paths.py").unlink()
    routing = route(package_tree, ("src/act/core/paths.py", "D", None))
    assert routing.tests == ["tests/test_jobs.py"], "the tests that used it, by the names they import, still run"
    assert [(gap.subject, gap.kind) for gap in routing.gaps] == [("src/act/core/paths.py", "unmapped")], "no feature names it"


def test_a_moved_package_module_keeps_a_test_route_for_both_git_paths(package_tree):
    old = "scripts/tts/engine.py"
    new = "src/act/core/backend.py"
    (package_tree / old).rename(package_tree / new)
    write(package_tree, "tests/test_engine.py", "from act.core import backend\n")
    routing = route(package_tree, (new, "R", old))
    assert routing.tests == ["tests/test_engine.py"]
    assert routing.routes[old] == [f"renamed to {new}; see its test routes"], "the old side is the move"
    assert [(gap.subject, gap.kind) for gap in routing.gaps] == [(new, "unmapped")], "no feature names the new path yet"

    write(package_tree, "tests/test_engine.py", "pass\n")
    routing = route(package_tree, (new, "R", old))
    assert {(gap.subject, gap.kind) for gap in routing.gaps} == {(old, "unmapped"), (new, "unmapped")}

    write(package_tree, "tests/test_engine.py", "from tts import engine\n")
    routing = route(package_tree, (new, "R", old))
    assert routing.routes[old] == ["test tests/test_engine.py"]
    assert [(gap.subject, gap.kind) for gap in routing.gaps] == [(new, "unmapped")]


def test_a_package_module_with_a_reviewed_mapping_routes_to_the_feature_tests(package_tree):
    coverage = {"features": [{"id": "ACT.LAUNCHER.X", "tool": "launcher", "source": [{"path": "src/act/core/orphan.py"}],
                              "selection": ["tests/test_other.py"]}]}
    policy = {"changed": POLICY["changed"], "regression": {"components": {"launcher": {"tools": ["launcher"]}}}}
    routing = route(package_tree, ("src/act/core/orphan.py", "M", None), coverage=coverage, policy=policy)
    assert routing.tests == ["tests/test_other.py"] and routing.gaps == []
    assert [(item.subject, item.kind) for item in routing.obligations] == [("component:launcher", "regression")], \
        "what no test imports is owed through the component, never dropped"


def test_an_unmapped_package_module_is_a_gap_never_ignored_or_widened(package_tree):
    write(package_tree, "src/act/core/new.py", "Y = 2\n")
    routing = route(package_tree, ("src/act/core/orphan.py", "M", None), ("src/act/core/new.py", "A", None))
    assert routing.tests == [] and routing.relevant == ["src/act/core/new.py", "src/act/core/orphan.py"]
    assert {(gap.subject, gap.kind) for gap in routing.gaps} == {("src/act/core/orphan.py", "unmapped"),
                                                                 ("src/act/core/new.py", "unmapped")}


def test_an_unknown_import_relationship_in_the_package_is_a_gap(package_tree):
    """A package module that does not parse has unknown edges: a change it might hide from its test is never routed
    as complete, and the broken module itself is reported."""
    write(package_tree, "src/act/core/jobs.py", "def broken(:\n")
    routing = route(package_tree, ("src/act/core/paths.py", "M", None))
    assert ("src/act/core/paths.py", "unparsed") in [(gap.subject, gap.kind) for gap in routing.gaps]
    broken = route(package_tree, ("src/act/core/jobs.py", "M", None))
    assert ("src/act/core/jobs.py", "unparsed") in [(gap.subject, gap.kind) for gap in broken.gaps]


# --------------------------------------------------------------------------- #
#  v0.9.0 P07-C: the source and test correspondence, and the identity of a deleted test
# --------------------------------------------------------------------------- #
COMPONENTS = {"regression": {"components": {"launcher": {"tools": ["launcher"]}}}}
LAUNCHER = {"features": [{"id": "ACT.LAUNCHER.X", "tool": "launcher", "source": [{"path": "src/act/core/jobs.py"}],
                          "selection": ["tests/test_other.py"]}]}
LAUNCHER_POLICY = {"changed": POLICY["changed"], **COMPONENTS}


def test_a_production_module_runs_its_reviewed_tests_and_the_tests_that_import_it_and_owes_what_reaches_it_through_others(package_tree):
    """The correspondence: a ``src/act`` module's tests are the reviewed feature tests of the features that name it plus the test
    modules that import it themselves (one hop). The graph beyond one hop is dense and discriminates nothing, so what reaches the
    module through other modules is owed through the regression component, a command that exists, and never dropped."""
    routing = route(package_tree, ("src/act/core/jobs.py", "M", None), coverage=LAUNCHER, policy=LAUNCHER_POLICY)
    assert routing.tests == ["tests/test_other.py", "tests/test_jobs.py"] and routing.gaps == []
    assert [(item.subject, item.kind) for item in routing.obligations] == [("component:launcher", "regression")]
    assert "tests/test_jobs.py" in routing.derived and "tests/test_other.py" in routing.firm


def test_a_module_imported_by_more_tests_than_the_budget_runs_only_its_reviewed_tests(package_tree):
    """A hub (the launcher, the job and output layers) is imported by tests that were not written against it: they are not its
    tests. Negative control: with no reviewed test either, nothing can be selected for it and it is a visible gap."""
    policy = {"changed": {**POLICY["changed"], "max_routed_modules": 0}, **COMPONENTS}
    routing = route(package_tree, ("src/act/core/jobs.py", "M", None), coverage=LAUNCHER, policy=policy)
    assert routing.tests == ["tests/test_other.py"] and routing.gaps == []
    assert "over the 0-module budget" in routing.obligations[0].reason
    unnamed = route(package_tree, ("src/act/core/jobs.py", "M", None), policy=policy)
    assert unnamed.tests == [] and [(gap.subject, gap.kind) for gap in unnamed.gaps] == [("src/act/core/jobs.py", "over-budget")]


def _plan(root, *rows, coverage, policy):
    closures = import_closure.Closures(root)
    ctx = ep.Context(policy=policy, coverage=coverage, native_platform="windows", effects_for=effects.Classifier(root, policy, closures),
                     scenarios={}, scenario_platform={}, inventory=closures.inventory)
    ctx.routing = selection.route_changes(changed(*rows), policy, coverage, selection.ReverseIndex(root, closures),
                                          native_platform="windows", known_journeys=[])
    return ep.resolve(ep.Request(mode="changed"), ctx)


def test_a_heavyweight_test_that_only_imports_a_changed_module_is_an_owed_qualification_but_a_changed_one_is_a_gap(package_tree):
    """Nothing in a test that merely imports a changed production module changed, so its being heavyweight leaves nothing
    unresolved: the qualification obligation the classifier names is the disclosure. The test that itself changed and cannot run
    here is still a gap (a changed test is never skipped)."""
    write(package_tree, "tests/test_heavy_app.py",
          "ACT_EFFECTS = {'*': ('native-desktop',)}\nfrom act.core import jobs\n\ndef test_heavy():\n    assert jobs.VALUE\n")
    derived = _plan(package_tree, ("src/act/core/jobs.py", "M", None), coverage=LAUNCHER, policy=LAUNCHER_POLICY)
    assert derived.status == "COMPLETE" and derived.gaps == ()
    assert [(item.subject, item.requested) for item in derived.withheld] == [("tests/test_heavy_app.py", False)]
    assert ("test:tests/test_heavy_app.py", "qualification") in {(item.subject, item.kind) for item in derived.obligations}
    changed_test = _plan(package_tree, ("tests/test_heavy_app.py", "M", None), coverage=LAUNCHER, policy=LAUNCHER_POLICY)
    assert changed_test.status == "INCOMPLETE"
    assert [(gap.subject, gap.kind) for gap in changed_test.gaps] == [("tests/test_heavy_app.py", "withheld")]


MOVED = "def test_alpha():\n    pass\n\ndef test_beta():\n    pass\n\nclass TestGroup:\n    def test_gamma(self):\n        pass\n"


def test_a_deleted_test_is_found_by_the_functions_it_defined_and_a_same_named_module_without_them_is_not_its_successor(code_tree):
    """A deleted test routes to where its test functions are now, not to whichever module shares its file name."""
    old = {"tests/test_moved.py": MOVED}.get
    write(code_tree, "tests/area/test_moved.py", "def test_alpha():\n    pass\n\ndef test_beta():\n    pass\n\ndef test_gamma():\n    pass\n")
    routing = route(code_tree, ("tests/test_moved.py", "D", None), old_source=old)
    assert routing.tests == ["tests/area/test_moved.py"] and routing.gaps == []
    assert "3 of its 3 test function(s) verified" in routing.reasons[0][1]
    write(code_tree, "tests/area/test_moved.py", "def test_unrelated():\n    pass\n")  # same name, none of its tests
    other = route(code_tree, ("tests/test_moved.py", "D", None), old_source=old)
    assert other.tests == [] and [(gap.subject, gap.kind) for gap in other.gaps] == [("tests/test_moved.py", "deleted-test")]
    surviving = route(code_tree, ("tests/test_moved.py", "D", None), old_source=old,
                      coverage={"features": [{"id": "ACT.X", "tool": "t", "source": [], "selection": ["tests/test_moved.py", "tests/test_other.py"]}]})
    assert surviving.tests == ["tests/test_other.py"] and surviving.gaps == [], "the features it verified still run what survives"


def test_a_renamed_or_split_test_module_is_found_wherever_its_functions_went_and_what_has_no_successor_stays_unresolved(code_tree):
    """v0.9.0 P07-B (C-R1). A split whose halves keep every function is resolved. A *partial* relocation is a truthful partial
    selection: the surviving module still runs, and each function nothing accounts for is named in a ``deleted-test`` gap, so the
    plan is INCOMPLETE rather than COMPLETE with a note (before P07-B this was ``gaps == []``)."""
    old = {"tests/test_whole.py": MOVED}.get
    write(code_tree, "tests/area/test_first_half.py", "def test_alpha():\n    pass\n")
    write(code_tree, "tests/area/test_second_half.py", "def test_beta():\n    pass\n\ndef test_gamma():\n    pass\n")
    split = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old)
    assert split.tests == ["tests/area/test_first_half.py", "tests/area/test_second_half.py"] and split.gaps == []
    (code_tree / "tests/area/test_second_half.py").unlink()
    partial = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old)
    assert partial.tests == ["tests/area/test_first_half.py"], "the surviving half still runs"
    assert [(gap.subject, gap.kind) for gap in partial.gaps] == [("tests/test_whole.py", "deleted-test")]
    assert "1 of its 3 test function(s) verified" in partial.reasons[0][1]
    assert "2 unresolved: test_beta (no successor); test_gamma (no successor)" in partial.gaps[0].reason
    assert partial.routes["tests/test_whole.py"] == ["test tests/area/test_first_half.py", "gap deleted-test"]
    for module in ("test_first_half", "test_second_half"):  # a name that many modules define is no evidence of a move
        (code_tree / "tests/area" / f"{module}.py").unlink(missing_ok=True)
    generic = "def test_it():\n    pass\n"
    for number in range(4):
        write(code_tree, f"tests/generic/test_g{number}.py", generic)
    lost = route(code_tree, ("tests/test_gone.py", "D", None), old_source={"tests/test_gone.py": generic}.get)
    assert lost.tests == [] and [(gap.subject, gap.kind) for gap in lost.gaps] == [("tests/test_gone.py", "deleted-test")]
    assert "no evidence" in lost.gaps[0].reason


def test_a_same_named_function_over_another_body_is_discovered_but_is_not_a_successor_and_an_edited_move_still_is(code_tree):
    """The name finds the candidate; the body corroborates it (the share of the old body kept, ``selection.SAME_TEST``). Negative
    control: the same three names over unrelated bodies leave all three unresolved though the module runs. Positive control: a moved
    test that was edited on the way (a literal changed, an assertion added) keeps most of its body and is verified."""
    old_text = ("def test_alpha():\n    value = compute(1, 2)\n    assert value == 3\n    assert str(value) == '3'\n\n"
                "def test_beta():\n    items = [make(n) for n in range(4)]\n    assert len(items) == 4\n    assert items[0].ready\n")
    old = {"tests/test_whole.py": old_text}.get
    write(code_tree, "tests/area/test_whole.py",
          "def test_alpha():\n    assert True\n\ndef test_beta():\n    raise NotImplementedError('later')\n")
    other = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old)
    assert other.tests == ["tests/area/test_whole.py"], "discovered by the names, so it runs"
    assert [gap.kind for gap in other.gaps] == ["deleted-test"]
    assert "2 unresolved: test_alpha (the name exists in 1 module(s), but none keeps 70% of the body" in other.gaps[0].reason
    write(code_tree, "tests/area/test_whole.py",
          "def test_alpha():\n    value = compute(1, 2)\n    assert value == 3\n    assert str(value) == '3'\n    assert value > 0\n\n"
          "def test_beta():\n    items = [make(n) for n in range(5)]\n    assert len(items) == 5\n    assert items[0].ready\n")
    edited = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old)
    assert edited.tests == ["tests/area/test_whole.py"] and edited.gaps == []
    assert "2 of its 2 test function(s) verified" in edited.reasons[0][1]
    assert selection.body_similarity(selection.defined_bodies(old_text)["test_alpha"],
                                     selection.defined_bodies("def test_alpha():\n    assert True\n")["test_alpha"]) < selection.SAME_TEST
    assert selection.body_similarity(selection.defined_bodies("def test_a():\n    '''doc'''\n    assert f(1)\n")["test_a"],
                                     selection.defined_bodies("def test_a(self, tmp_path):\n    assert f(1)\n")["test_a"]) == 1.0, \
        "a docstring and a signature are not the body"


def test_a_test_edited_as_it_moved_is_verified_in_the_module_git_paired_it_with_at_half_its_body_and_nowhere_else(code_tree):
    """The real P04-D relocation repointed 37 guard tests as it moved them (60 to 69% of the body kept, all in the module Git paired).
    Positive control: in the paired module half the body is enough. Negative controls: the same body in a module Git did not pair
    needs 70% and stays unresolved; and below half, even in the paired module, it is another test."""
    old_text = ("def test_layout():\n    root = repo_root()\n    names = sorted(p.name for p in (root / 'scripts').iterdir())\n"
                "    assert names == ['shared', 'tts']\n    assert read(root / 'scripts' / 'README.md')\n")
    repointed = ("def test_layout():\n    root = repo_root()\n    found = {entry.name for entry in (root / 'src' / 'act').iterdir() if entry.is_dir()}\n"
                 "    assert found >= {'core', 'media'}\n    assert len(found) > 2\n")
    share = selection.body_similarity(selection.defined_bodies(old_text)["test_layout"], selection.defined_bodies(repointed)["test_layout"])
    assert selection.SAME_TEST_PAIRED <= share < selection.SAME_TEST, share
    old = {"tests/test_old_name.py": old_text}.get
    write(code_tree, "tests/area/test_new_name.py", repointed)
    paired = route(code_tree, ("tests/area/test_new_name.py", "R", "tests/test_old_name.py"), old_source=old)
    assert paired.gaps == [] and any("1 of its 1 test function(s) verified" in why for _test, why in paired.reasons)
    unpaired = route(code_tree, ("tests/test_old_name.py", "D", None), old_source=old)
    assert [gap.kind for gap in unpaired.gaps] == ["deleted-test"] and unpaired.tests == ["tests/area/test_new_name.py"]
    assert "none keeps 70% of the body (best" in unpaired.gaps[0].reason and "in the module Git paired" not in unpaired.gaps[0].reason
    write(code_tree, "tests/area/test_new_name.py", "def test_layout():\n    assert True\n")
    other = route(code_tree, ("tests/area/test_new_name.py", "R", "tests/test_old_name.py"), old_source=old)
    assert [(gap.subject, gap.kind) for gap in other.gaps] == [("tests/test_old_name.py", "deleted-test")]
    assert "(50% in the module Git paired it with)" in other.gaps[0].reason


RETIREMENT = {"macos": {"census_reconciliation": {"entries": [
    {"id": "tests/test_whole.py::test_beta[param-1]", "category": "retired-product"},
    {"id": "tests/test_whole.py::TestGroup::test_gamma", "category": "retired-installer-or-migration"},
    {"id": "tests/test_whole.py::test_alpha", "category": "unresolved"},
    {"id": "tests/test_other_module.py::test_alpha", "category": "retired-product"}]}}}


def test_a_function_is_retired_only_by_a_record_in_coverage_and_not_by_anything_else(code_tree):
    """The authorized-retirement authority is ``coverage.json`` ``macos.census_reconciliation`` (``RETIRING`` categories), keyed by
    the deleted module and function (a parametrization and a class are not part of the function). Controls: no record leaves the
    same plan unresolved; a record of another category (unresolved) or of another module retires nothing."""
    old = {"tests/test_whole.py": MOVED}.get
    write(code_tree, "tests/area/test_first_half.py", "def test_alpha():\n    pass\n")
    unrecorded = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old)
    assert [gap.kind for gap in unrecorded.gaps] == ["deleted-test"], "the no-change control: nothing records the retirement"
    recorded = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old, coverage=RETIREMENT)
    assert recorded.tests == ["tests/area/test_first_half.py"] and recorded.gaps == []
    assert "1 of its 3 test function(s) verified" in recorded.reasons[0][1] and "2 retired by a record in coverage.json" in recorded.reasons[0][1]
    assert selection.recorded_retirements(RETIREMENT) == {"tests/test_whole.py": {"test_beta": "retired-product",
                                                                                  "test_gamma": "retired-installer-or-migration"},
                                                          "tests/test_other_module.py": {"test_alpha": "retired-product"}}
    only_unresolved = {"macos": {"census_reconciliation": {"entries": [RETIREMENT["macos"]["census_reconciliation"]["entries"][2]]}}}
    write(code_tree, "tests/area/test_first_half.py", "def test_unrelated():\n    pass\n")
    nothing = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old, coverage=only_unresolved)
    assert [gap.kind for gap in nothing.gaps] == ["deleted-test"] and "3 unresolved" in nothing.gaps[0].reason


def test_the_reviewed_feature_mapping_carries_a_deleted_test_that_a_feature_names_and_nothing_else_does(code_tree):
    """A feature that names the deleted module and still has reviewed tests keeps verifying what it verified (the authority the router
    uses for source modules too); a feature that does not name it carries nothing. Both run what survives."""
    old = {"tests/test_whole.py": MOVED}.get
    write(code_tree, "tests/area/test_first_half.py", "def test_alpha():\n    pass\n")
    naming = {"features": [{"id": "ACT.X", "tool": "t", "source": [], "selection": ["tests/test_whole.py", "tests/test_other.py"]}]}
    carried = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old, coverage=naming)
    assert carried.tests == ["tests/area/test_first_half.py", "tests/test_other.py"] and carried.gaps == []
    not_naming = {"features": [{"id": "ACT.X", "tool": "t", "source": [], "selection": ["tests/test_other.py"]}]}
    uncarried = route(code_tree, ("tests/test_whole.py", "D", None), old_source=old, coverage=not_naming)
    assert uncarried.tests == ["tests/area/test_first_half.py"] and [gap.kind for gap in uncarried.gaps] == ["deleted-test"]


def test_a_deleted_test_whose_text_cannot_be_read_is_discovered_by_name_but_stays_unresolved_unless_git_paired_it(code_tree):
    """v0.9.0 P07-B (C-R2). With no text to compare, the module name finds a candidate that runs, and says it is not evidence: the
    responsibility stays unresolved. The one credible corroboration left is Git's own content comparison (a detected rename) to a
    current test module; a pairing with something that is not a test module corroborates nothing."""
    routing = route(code_tree, ("files/tests/test_other.py", "D", None), old_source=lambda path: None)
    assert routing.tests == ["tests/test_other.py"] and [gap.kind for gap in routing.gaps] == ["deleted-test"]
    assert "its text could not be read from Git, so only its module name is left" in routing.reasons[0][1]
    write(code_tree, "tests/area/test_renamed_elsewhere.py", "def test_whatever():\n    pass\n")
    paired = route(code_tree, ("tests/area/test_renamed_elsewhere.py", "R", "tests/test_gone.py"), old_source=lambda path: None)
    assert paired.gaps == [] and paired.routes["tests/test_gone.py"] == [
        "renamed to tests/area/test_renamed_elsewhere.py; see its test routes"]
    write(code_tree, "tests/support/renamed_helper.py", "VALUE = 1\n")
    not_a_test = route(code_tree, ("tests/support/renamed_helper.py", "R", "tests/test_gone.py"), old_source=lambda path: None)
    left = [gap for gap in not_a_test.gaps if gap.subject == "tests/test_gone.py"]
    assert [gap.kind for gap in left] == ["deleted-test"] and "a name is not evidence that it moved" in left[0].reason


def test_the_old_text_of_a_deleted_module_is_read_from_git_objects_only(tmp_path):
    """``git_changes.old_source_reader``: HEAD first, then the merge base of the committed side; never the working tree."""
    root = tmp_path / "r"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "tests").mkdir()
    (root / "tests" / "test_a.py").write_bytes(b"def test_one():\n    pass\n")  # exact bytes: write() translates \n to \r\n on Windows
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "one")
    base = git(root, "rev-parse", "HEAD").strip()
    (root / "tests" / "test_a.py").unlink()
    changes = git_changes.ChangeSet(head=base, base=None)
    assert git_changes.old_source_reader(root, changes)("tests/test_a.py") == "def test_one():\n    pass\n"
    assert git_changes.old_source_reader(root, changes)("tests/never_in_git.py") is None
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "delete")
    after = git(root, "rev-parse", "HEAD").strip()
    only_the_base = git_changes.ChangeSet(head=after, base={"ref": base, "sha": base, "merge_base": base})
    assert git_changes.old_source_reader(root, only_the_base)("tests/test_a.py") == "def test_one():\n    pass\n"
    assert git_changes.old_source_reader(root, git_changes.ChangeSet(head=after, base=None))("tests/test_a.py") is None


# --------------------------------------------------------------------------- #
#  Routine capability classification, read statically
# --------------------------------------------------------------------------- #
@pytest.fixture
def effect_tree(tmp_path) -> Path:
    root = (tmp_path / "e").resolve()
    write(root, "tests/test_plain.py", "def test_a():\n    pass\n")
    write(root, "tests/test_heavy.py", "ACT_EFFECTS = {'*': ('real-engine',)}\n\ndef test_a():\n    pass\n")
    write(root, "tests/test_mixed.py", "ACT_EFFECTS = {'test_real': ('real-engine',), 'TestWindow': "
                                             "('native-desktop',)}\n\ndef test_quick():\n    pass\n\ndef test_real():\n"
                                             "    pass\n\nclass TestWindow:\n    def test_x(self):\n        pass\n")
    write(root, "tests/test_generated.py", "ACT_EFFECTS = {'test_real': ('real-engine',)}\n\n"
                                                 "def pytest_generate_tests(metafunc):\n    pass\n\ndef test_real():\n    pass\n")
    write(root, "tests/driver_helper.py", "ACT_EFFECTS = {'*': ('native-desktop',)}\n")
    write(root, "tests/test_via_helper.py", "import driver_helper\n\ndef test_a():\n    pass\n")
    write(root, "tests/test_opt_in.py", "import os\n\nREAL = os.environ.get('ACT_FOO_REAL')\n\ndef test_a():\n    pass\n")
    write(root, "tests/test_reviewed.py", "import os\n\nREAL = os.environ.get('ACT_BAR_REAL')\n\ndef test_a():\n    pass\n")
    return root


def classify(root, selectors, explicit=()):
    classifier = effects.Classifier(root, {"effects": {"reviewed_bounded": {"tests/test_reviewed.py": "reviewed"}}},
                                    import_closure.Closures(root))
    return classifier(list(selectors), set(explicit))


def test_an_ordinary_test_declares_nothing_and_runs(effect_tree):
    result = classify(effect_tree, ["tests/test_plain.py", "tests/test_reviewed.py", "tests/test_gone.py"])
    assert result.executable == ("tests/test_plain.py", "tests/test_reviewed.py")
    assert result.withheld == ()
    # Phase 1A-1 R1 (M1): a missing module is this plan's selection gap, no longer left for pytest to report.
    assert [(gap.subject, gap.kind) for gap in result.gaps] == [("tests/test_gone.py", "missing")]


def test_a_declared_module_or_node_is_withheld_and_owed(effect_tree):
    result = classify(effect_tree, ["tests/test_heavy.py", "tests/test_mixed.py::test_real[a]",
                                    "tests/test_mixed.py::TestWindow::test_x"], explicit=["tests/test_heavy.py"])
    assert result.executable == ()
    assert [(item.subject, item.requested) for item in result.withheld] == [
        ("tests/test_heavy.py", True), ("tests/test_mixed.py::test_real[a]", False),
        ("tests/test_mixed.py::TestWindow::test_x", False)]
    assert {item.kind for item in result.obligations} == {"qualification"}


def test_a_mixed_module_selected_whole_runs_only_its_routine_tests(effect_tree):
    result = classify(effect_tree, ["tests/test_mixed.py"], explicit=["tests/test_mixed.py"])
    assert result.executable == ("tests/test_mixed.py::test_quick",)
    # Phase 1A-1 R1 (M1, semantics A): requested explicitly, the whole module is the scope, so each declared node is withheld
    # from it and disclosed exactly; reached any other way, only the obligations below.
    assert {(item.subject, item.requested) for item in result.withheld} == {
        ("tests/test_mixed.py::test_real", True), ("tests/test_mixed.py::TestWindow", True)}
    assert classify(effect_tree, ["tests/test_mixed.py"]).withheld == ()
    assert {item.subject for item in result.obligations} == {"test:tests/test_mixed.py::test_real",
                                                            "test:tests/test_mixed.py::TestWindow"}
    generated = classify(effect_tree, ["tests/test_generated.py"])
    assert generated.executable == () and [gap.kind for gap in generated.gaps] == ["unenumerable"]


def test_a_declaring_test_helper_is_inherited_through_the_import_closure(effect_tree):
    result = classify(effect_tree, ["tests/test_via_helper.py"])
    assert result.executable == () and "through tests/driver_helper.py" in result.withheld[0].reason


def test_an_unclassified_live_boundary_is_withheld_as_a_gap(effect_tree):
    result = classify(effect_tree, ["tests/test_opt_in.py"], explicit=["tests/test_opt_in.py"])
    assert result.executable == () and [gap.kind for gap in result.gaps] == ["unclassified"]
    assert result.withheld[0].requested is True


def test_a_declaration_must_be_a_literal_naming_known_effects(tmp_path):
    for text in ("ACT_EFFECTS = {'*': ('teleport',)}\n", "ACT_EFFECTS = dict(x=1)\n", "ACT_EFFECTS = {}\n",
                 "ACT_EFFECTS = {'*': ()}\n"):
        write(tmp_path, "tests/test_bad.py", text)
        with pytest.raises(effects.DeclarationError):
            effects.module_facts(tmp_path, "tests/test_bad.py")


def test_markers_and_file_names_alone_classify_nothing(tmp_path):
    write(tmp_path, "tests/test_real_engine_gui_native.py",
          "import pytest\n\n@pytest.mark.slow\ndef test_a():\n    pass\n")
    facts = effects.module_facts(tmp_path, "tests/test_real_engine_gui_native.py")
    assert facts.declared == {} and facts.indicators == []


# --------------------------------------------------------------------------- #
#  The real tree: every boundary classified, every entrypoint reviewed
# --------------------------------------------------------------------------- #
def _policy() -> dict:
    return json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ v0.9.0 P07-A: the real policy, coverage and suite
def _tracked() -> set[str]:
    done = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    return set(done.stdout.splitlines())


def test_the_real_changed_policy_names_only_tracked_paths_and_tests_that_exist():
    """Stale routes were the P04-F26 carry: 23 keys named paths P04 had moved (``scripts/``, the root ``config.toml``), and an
    unrunnable component name hid beside them. Every key is a tracked file or a folder holding one (``scripts/`` is the one
    declared exception: a legacy layout folder reappearing is exactly what its route, the layout canary, exists to catch), and
    every test a route, a suite-wide control, an always-guard or a regression component names resolves."""
    from helpers import inventory

    policy, tracked = _policy(), _tracked()
    changed = policy["changed"]
    legacy_directory_routes = {"scripts/"}
    gone = []
    for section in ("routes", "static", "obligations", "suite_wide"):
        for key in changed[section]:
            if key in legacy_directory_routes and section == "routes":
                continue
            held = any(item.startswith(key) for item in tracked) if key.endswith("/") else key in tracked
            if not held:
                gone.append(f"{section}: {key}")
    assert gone == [], gone
    resolve = inventory.test_resolver(REPO_ROOT)
    named = [*changed["always"], *policy["focused"]["required_guards"],
             *(test for section in ("routes", "suite_wide") for tests in changed[section].values() for test in tests),
             *(test for spec in policy["regression"]["components"].values() for test in spec.get("tests", []))]
    unresolved = [test for test in named if (resolve(test) if "::" in test else (None if (REPO_ROOT / test).is_file() else "no file"))]
    assert unresolved == [], unresolved
    assert "no_selection" not in changed, "a key nothing reads (the evidence ledger that used it was retired in P01-A)"


def test_every_tool_the_coverage_names_has_a_regression_component_of_its_own():
    """The obligation a shared change owes is ``component:<id>``; ``--component`` accepts the id, so each coverage tool must map
    to exactly one (``mp3-tool`` -> ``mp3``, the discrepancy P04-F4 recorded)."""
    policy = _policy()
    coverage = json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8"))
    tools = {feature["tool"] for feature in coverage["features"]}
    mapped = {tool: selection.regression_component(policy, tool) for tool in sorted(tools)}
    assert [tool for tool, component in mapped.items() if component is None] == []
    assert len(set(mapped.values())) == len(mapped), "one component per tool"
    assert mapped["mp3-tool"] == "mp3" and mapped["tts-audiobook"] == "tts" and mapped["m4b-maker"] == "maker"
    assert set(mapped.values()) <= set(policy["regression"]["components"])


REAL_CASES = {
    "the path authority": [("M", "src/act/core/" + "paths.py", None)],  # built, not spelled: a ``.py`` string is an import edge
    "a hub": [("M", "src/act/core/" + "jobs.py", None)],
    "a TTS feature": [("M", "src/act/features/tts/dispatch.py", None)],
    "an MP3 feature": [("M", "src/act/features/mp3/processing.py", None)],
    "a shared core service": [("M", "src/act/core/preparation.py", None)],
    "a shared media module": [("M", "src/act/media/metadata.py", None)],
    "a relocated test, old path": [("D", "files/tests/test_mp3_preparation.py", None)],
    "a relocated test, rename": [("R", "tests/features/mp3/test_mp3_preparation.py", "files/tests/test_mp3_preparation.py")],
    "an unknown path": [("A", "somewhere/new_thing.xyz", None)],
    "an unmapped new module": [("A", "src/act/core/brand_new_module.py", None)],
    "the environment manifests": [("M", "env/pyproject.toml", None), ("M", "env/uv.lock", None)],
    "the shipped configuration": [("M", "files/config/config.toml", None)],
    "documents only": [("M", "md-instructions/Handoff.md", None), ("M", "README.md", None)],
    "test-support infrastructure": [("M", "tests/support/routine_effects.py", None)],
    "collection infrastructure": [("M", "tests/conftest.py", None), ("M", "tests/pytest.ini", None)],
    "a changed test": [("M", "tests/features/mp3/test_mp3_preparation.py", None)],
}


@pytest.fixture(scope="module")
def real_tree():
    """The real policy, coverage, import closures and reverse index of this checkout, built once (read-only)."""
    policy = _policy()
    coverage = json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8"))
    closures = import_closure.Closures(REPO_ROOT)
    return policy, coverage, closures, selection.ReverseIndex(REPO_ROOT, closures)


@pytest.fixture(scope="module")
def real_routing(real_tree):
    """The real policy, coverage and import index (read-only); each case resolves the real ``changed`` plan."""
    policy, coverage, closures, index = real_tree
    ctx = ep.Context(policy=policy, coverage=coverage, native_platform="windows",
                     effects_for=effects.Classifier(REPO_ROOT, policy, closures), scenarios=policy.get("scenarios", {}),
                     scenario_platform={name: "windows" for name in policy.get("scenarios", {})}, inventory=closures.inventory)
    known = ctx.known_journeys()

    def resolve_case(name: str, old_source=None) -> ep.ExecutionPlan:
        found = [git_changes.Change(path=path, status=status, old_path=old, sources=("test",), present=(REPO_ROOT / path).exists())
                 for status, path, old in REAL_CASES[name]]
        ctx.routing = selection.route_changes(git_changes.ChangeSet(head="test", base=None, changes=found), policy, coverage, index,
                                              native_platform="windows", known_journeys=known, old_source=old_source)
        return ep.resolve(ep.Request(mode="changed"), ctx)

    return resolve_case


def _owed(plan: ep.ExecutionPlan, kind: str) -> set[str]:
    return {item.subject for item in plan.obligations if item.kind == kind}


def test_the_real_router_runs_what_a_source_change_verifies_and_names_what_it_still_owes(real_routing):
    """v0.9.0 P07-A, on the real tree. Before it every source change was INCOMPLETE (317 of 330 test modules reach any source
    file through the import graph, so the budget was always exceeded) and owed `component:mp3-tool`, which no command accepts."""
    guard = "tests/repository/test_application_source_boundary.py"
    for name, component, anchor in (("a TTS feature", {"component:tts"}, "tests/features/tts/"),
                                    ("an MP3 feature", {"component:mp3"}, "tests/features/mp3/"),
                                    ("a shared media module", {"component:shared"}, "tests/")):
        plan = real_routing(name)
        assert plan.status == "COMPLETE" and plan.gaps == (), (name, [(g.subject, g.kind) for g in plan.gaps])
        assert guard in plan.ordinary and any(item.startswith(anchor) for item in plan.scope), name
        assert _owed(plan, "regression") == component, (name, _owed(plan, "regression"))
        assert _owed(plan, "native"), f"{name}: its native journeys are listed, never run"
    shared = real_routing("a shared core service")
    assert shared.status == "COMPLETE" and shared.gaps == ()
    assert _owed(shared, "regression") == {"component:cover", "component:maker", "component:metadata", "component:mp3", "component:tts"}
    assert {component.removeprefix("component:") for component in _owed(shared, "regression")} <= set(_policy()["regression"]["components"])


MOVED_TEST = "tests/features/mp3/test_mp3_preparation.py"
LEGACY_TEST = "files/tests/test_mp3_preparation.py"


def test_the_real_router_resolves_moved_tests_and_leaves_unknown_paths_visible(real_routing):
    """A deleted test of the old suite folder is resolved by what Git held. The stand-in below is the module's own text, the case of a
    move that changed nothing (9,958 of the 9,967 functions the real P04-D relocation moved kept at least 0.9 of their body)."""
    current = (REPO_ROOT / MOVED_TEST).read_text(encoding="utf-8")
    old = real_routing("a relocated test, old path", old_source={LEGACY_TEST: current}.get)
    assert old.status == "COMPLETE" and MOVED_TEST in old.ordinary and old.gaps == ()
    moved = real_routing("a relocated test, rename")
    assert moved.status == "COMPLETE" and moved.gaps == () and "tests/features/mp3/test_mp3_preparation.py" in moved.ordinary
    for name, subject in (("an unknown path", "somewhere/new_thing.xyz"), ("an unmapped new module", "src/act/core/brand_new_module.py")):
        plan = real_routing(name)
        assert plan.status == "INCOMPLETE" and [(gap.subject, gap.kind) for gap in plan.gaps] == [(subject, "unmapped")], name
    changed = real_routing("a changed test")
    assert changed.status == "COMPLETE" and "tests/features/mp3/test_mp3_preparation.py" in changed.ordinary


def test_the_real_router_keeps_a_relocated_tests_unaccounted_responsibility_visible_and_still_runs_what_survives(real_routing):
    """v0.9.0 P07-B, through the canonical plan on the real tree. The same deleted module of the old suite folder: its text unreadable
    (a name finds the module, which runs, and is not evidence), a body the current module does not keep, and one function of three
    gone. Each is INCOMPLETE with the one ``deleted-test`` gap and the surviving module still selected; the no-change control (the
    module's own text) is COMPLETE in the test above."""
    current = (REPO_ROOT / MOVED_TEST).read_text(encoding="utf-8")
    names = sorted(selection.defined_tests(current))
    assert len(names) > 3
    rewritten = "\n".join(f"def {name}():\n    assert unrelated_thing({number}) == {number + 1}\n" for number, name in enumerate(names))
    extra = current + "\n\ndef test_a_function_this_module_no_longer_has():\n    assert legacy_behavior('x') == 'y'\n    assert legacy_behavior('z')\n"
    for label, text, named in (("unreadable", None, "its text could not be read from Git"),
                               ("rewritten", rewritten, "but none keeps 70% of the body"),
                               ("one more than survives", extra, "test_a_function_this_module_no_longer_has (no successor)")):
        plan = real_routing("a relocated test, old path", old_source={LEGACY_TEST: text}.get)
        assert plan.status == "INCOMPLETE", label
        assert [(gap.subject, gap.kind) for gap in plan.gaps] == [(LEGACY_TEST, "deleted-test")], (label, plan.gaps)
        assert named in plan.gaps[0].reason, (label, plan.gaps[0].reason)
        assert MOVED_TEST in plan.ordinary, f"{label}: the module that carries its names still runs"


def test_every_recorded_retirement_is_a_function_of_a_test_module_the_census_reconciliation_names(real_tree):
    """The authorized-retirement authority is read from ``coverage.json``: the 25 reconciled census ids of a retiring category give the
    functions below, by module (a parametrization is not a function). The five reconciled ids that are renamed, parameters changed
    or unresolved are not retirements."""
    _policy_real, coverage, _closures, _index_real = real_tree
    entries = coverage["macos"]["census_reconciliation"]["entries"]
    retiring = [entry for entry in entries if entry["category"] in selection.RETIRING]
    assert len(entries) == 37 and len(retiring) == 25
    found = selection.recorded_retirements(coverage)
    assert sum(len(functions) for functions in found.values()) == len({(entry["id"].split("::")[0], entry["id"].split("::")[-1].split("[")[0])
                                                                       for entry in retiring})
    assert all(category in selection.RETIRING for functions in found.values() for category in functions.values())
    assert not {"tests/runtime/test_long_paths.py"} & set(found), "the six long-path rows changed parameters, they did not retire"


def test_the_real_router_separates_static_checks_obligations_and_collection_infrastructure(real_routing):
    documents = real_routing("documents only")
    assert documents.status == "COMPLETE" and {"docnames", "docs", "doc-links"} <= set(documents.static_checks)
    assert _owed(documents, "archive") == {"archive:README.md"}, "README ships: archive evidence is owed, not run"
    manifests = real_routing("the environment manifests")
    assert manifests.status == "COMPLETE" and "deps" in manifests.static_checks
    assert _owed(manifests, "qualification") == {"qualification:env/pyproject.toml", "qualification:env/uv.lock"}
    assert real_routing("the shipped configuration").static_checks == ("config",)
    for name in ("test-support infrastructure", "collection infrastructure"):
        plan = real_routing(name)
        assert plan.status == "INCOMPLETE" and {gap.kind for gap in plan.gaps} == {"over-budget"}, name
        assert "tests/verification/test_routine_guard.py" in plan.scope, f"{name}: the representative controls are selected"


#: Production modules whose reviewed feature tests reach them as a program (a child the tests start) or through another module,
#: not by importing them. Reviewed in the documents consolidation (v0.9.0 P07-D), for the four of these five that have an importer
#: test: ``media/ffmpeg/macho`` is genuinely tested (two functions of ``test_macos_foundation.py`` call it on constructed and real
#: Mach-O files), so ACT.SETUP.FFMPEG.HEALTH now selects that module and ``macho`` left this table. The importer tests of the other
#: three only list the module's *path* as a string (an entrypoint table, the launcher command, a file inventory), which the router
#: reads as an import edge but which is not a test of the module: nothing is mapped for them and they stay here, exact. The router
#: still runs those importers when the module changes.
REVIEWED_TESTS_DO_NOT_IMPORT = {  # keyed below ``src/act/`` without the extension: a path spelled as a ``.py`` string is an import edge to the router
    "features/tts/engines/local_worker": "the synthesis worker program the tests start as a child; its two importers only list its path",
    "runtime/macos/close_terminal": "the detached helper the launcher script runs; its importers only name its path",
    "runtime/process/entry": "the first statements of every child, named as a program (child_entry), never imported",
    "runtime/process/launch_gate": "the launch gate a child executes, never imported; its one importer lists it in an entrypoint table",
}


def _production_modules() -> list[str]:
    return sorted(path for path in _tracked() if path.startswith("src/act/") and path.endswith(".py") and not path.endswith("__init__.py"))


def test_the_real_source_and_test_correspondence_holds_for_every_production_module(real_tree):
    """v0.9.0 P07-C, proved on the real tree. The planned name correspondence (``src/act/x/y.py`` and ``tests/x/test_y*.py``) holds
    for 18 of 166 modules and cannot be the rule; what holds is the import: every production module has reviewed tests that
    exist, and one of them imports it itself, for all but the five that are programs or reached through other modules (listed, with
    why, and exact: a module that stops needing its entry fails here). The tests that import a module are its other tests."""
    _policy_real, coverage, _closures, index = real_tree
    reviewed: dict[str, set[str]] = {}
    for feature in coverage["features"]:
        tests = {test.split("::", 1)[0] for test in selection._feature_tests(feature)}
        for source in feature.get("source", []):
            reviewed.setdefault(source["path"], set()).update(tests)
    modules = _production_modules()
    assert len(modules) > 150
    missing = [module for module in modules if not reviewed.get(module)]
    assert missing == [], f"production modules no reviewed feature test names: {missing}"
    gone = sorted(test for module in modules for test in reviewed[module] if not (REPO_ROOT / test).is_file())
    assert gone == [], f"reviewed tests that do not exist: {gone}"
    unimported = {module for module in modules if not reviewed[module] & index.importers(module)}
    listed = {f"src/act/{key}.py" for key in REVIEWED_TESTS_DO_NOT_IMPORT}
    assert unimported == listed, (sorted(unimported - listed), sorted(listed - unimported))


def test_every_test_module_is_selectable_by_some_change(real_tree):
    """A test module no reviewed feature, component, route or guard names and that imports nothing it tests can only run in the
    full gate: no change ever selects it. That is the invisible case; every one of the suite's modules is reachable."""
    policy, coverage, closures, index = real_tree
    named = {test.split("::", 1)[0] for feature in coverage["features"] for test in selection._feature_tests(feature)}
    named |= {test.split("::", 1)[0] for spec in policy["regression"]["components"].values() for test in spec.get("tests", [])}
    named |= {test.split("::", 1)[0] for tests in (*policy["changed"]["routes"].values(), *policy["changed"]["suite_wide"].values())
              for test in tests}
    named |= set(policy["changed"]["always"]) | set(policy["focused"]["required_guards"])
    unreachable = [test for test in index.tests
                   if test not in named and not any(not path.startswith("tests/") or path.startswith("tests/support/")
                                                    for path in index.closure_of[test] - {test})]
    assert unreachable == [], f"test modules no change can select: {unreachable}"


def test_a_production_change_on_the_real_tree_runs_the_test_written_for_it_and_a_hub_runs_only_its_reviewed_tests(real_routing, real_tree):
    """Before P07-C a change to ``core/paths.py`` ran two test modules and never ``test_paths_authority.py``, the test of the
    path authority itself (no feature names it). Negative control: a hub imported by more than the budget runs its reviewed tests
    only, none of the (many) modules that merely import it."""
    _policy_real, coverage, _closures, index = real_tree

    def reviewed(source):
        return {test.split("::", 1)[0] for feature in coverage["features"] if any(item["path"] == source for item in feature["source"])
                for test in selection._feature_tests(feature)}

    def modules(plan):
        return {item.split("::", 1)[0] for item in plan.scope}

    paths = real_routing("the path authority")
    assert paths.status == "COMPLETE" and "tests/core/test_paths_authority.py" in paths.ordinary
    assert modules(paths) == reviewed("src/act/core/paths.py") | index.importers("src/act/core/paths.py")
    hub = real_routing("a hub")
    over = index.importers("src/act/core/jobs.py") - reviewed("src/act/core/jobs.py")
    assert hub.status == "COMPLETE" and len(index.importers("src/act/core/jobs.py")) > 40 and over
    assert modules(hub) == reviewed("src/act/core/jobs.py") and not modules(hub) & over
    assert _owed(paths, "regression") and _owed(hub, "regression")


def test_the_real_suite_has_no_unclassified_live_boundary():
    found = effects.unclassified_boundaries(REPO_ROOT, _policy(), import_closure.Closures(REPO_ROOT))
    assert found == {}, found


def test_the_reviewed_bounded_list_names_only_real_modules_with_a_reason():
    reviewed = _policy()["effects"]["reviewed_bounded"]
    for module, why in reviewed.items():
        assert (REPO_ROOT / module).is_file() and str(why).strip(), module
        facts = effects.module_facts(REPO_ROOT, module)
        assert facts.indicators, f"{module} shows no live-boundary indicator: it needs no review entry"


@pytest.mark.parametrize("module, selector, effect", [
    ("tests/app/test_macos_p1b_gui_containment.py", "*", "real-app-launch"),
    ("tests/features/tts/test_macos_p2_kokoro_real.py", "*", "real-engine"),
    ("tests/verification/test_omnivoice_phase1.py", "test_real_clone_proof", "real-engine"),
    ("tests/app/test_root_lifetime.py", "test_the_negative_control_crashes_once_the_application_holder_is_gone_too",
     "real-app-launch"),
    ("tests/runtime/test_first_run_setup_ownership.py",
     "test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper", "native-desktop"),
])
def test_the_boundaries_the_architecture_spike_named_are_declared(module, selector, effect):
    assert effect in effects.module_facts(REPO_ROOT, module).declared[selector]


def test_every_executable_verification_entrypoint_is_classified():
    tracked = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=REPO_ROOT,
                             capture_output=True, check=True).stdout.decode("utf-8", "surrogateescape").split("\0")
    discovered = effects.tracked_entrypoints(REPO_ROOT, [path for path in tracked if path])
    table = _policy()["entrypoints"]
    assert effects.entrypoint_problems(table, discovered) == []
    assert {"files/dev-work/verification-gate/acceptance_runner.py", "files/dev-work/verification-gate/verify.py"} <= set(discovered)
    assert table["files/dev-work/verification-gate/acceptance_runner.py"]["routine"] == "data-only"
    assert all(table[path]["routine"] == "refused" for path in discovered
               if path.startswith(("files/dev-work/verification-gate/qualification/", "files/dev-work/verification-gate/scaling/"))
               and path in table and table[path]["class"] != "support")
    # The check has teeth: a new __main__ the table does not know, and a row with an unknown disposition.
    assert effects.entrypoint_problems(table, [*discovered, "files/dev-tools/new_tool.py"]) == [
        "unclassified executable entrypoint files/dev-tools/new_tool.py"]
    broken = {**table, "files/dev-tools/new_tool.py": {"class": "active", "routine": "sometimes", "why": "x"}}
    assert any("not a known value" in problem
               for problem in effects.entrypoint_problems(broken, [*discovered, "files/dev-tools/new_tool.py"]))


def test_the_real_policy_resolves_every_mode_without_importing_a_test():
    """Resolution reads text: a test module imported by it would show up in sys.modules."""
    before = set(sys.modules)
    policy = _policy()
    coverage = json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8"))
    closures = import_closure.Closures(REPO_ROOT)
    ctx = ep.Context(policy=policy, coverage=coverage, native_platform="windows",
                     effects_for=effects.Classifier(REPO_ROOT, policy, closures), scenarios=policy.get("scenarios", {}),
                     scenario_platform={name: "windows" for name in policy.get("scenarios", {})})
    for mode, selectors in (("quick", {}), ("focused", {"tests": ("tests/verification/test_omnivoice_phase1.py",)}),
                            ("regression", {"components": ("gate",)}), ("full", {})):
        plan = ep.resolve(ep.Request(mode=mode, **selectors), ctx)
        ep.validate(plan)
    focused = ep.resolve(ep.Request(mode="focused", tests=("tests/verification/test_omnivoice_phase1.py",)), ctx)
    assert "tests/verification/test_omnivoice_phase1.py::test_real_clone_proof" not in focused.ordinary
    assert "test:tests/verification/test_omnivoice_phase1.py::test_real_clone_proof" in {item.subject for item in focused.obligations}
    heavy = ep.resolve(ep.Request(mode="focused", tests=("tests/features/tts/test_macos_p2_kokoro_real.py",)), ctx)
    assert heavy.status == "INCOMPLETE" and heavy.scope == ()
    imported = {name for name in set(sys.modules) - before if name.startswith("test_")}
    assert imported == set(), imported
    assert os.environ.get("ACT_VERIFY_CONTEXT") == "routine", "this suite runs inside the routine envelope"


# =========================================================================== #
#  Phase 1A-1 R1 regression controls (H4, M1, M3, C1-C4). Each was run against the defective 8d7226d implementation first
#  and failed there (the R1 record in the plan lists them). All synthetic: in-memory plans, temporary trees and Git
#  repositories, and the real gate only in --plan mode (prints a plan, runs nothing).
# =========================================================================== #
from helpers import repo_files  # noqa: E402

CASE_INSENSITIVE_CHECKOUT = not repo_files.probe_case_sensitive(REPO_ROOT)


def _link_dir(target: Path, link: Path) -> None:
    """A directory link that needs no privilege: a junction on Windows, a symlink elsewhere."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _real_plan(*selectors: str) -> dict:
    """The real gate's plan for a focused request: ``--plan`` prints it and runs nothing (data-only)."""
    argv = [sys.executable, str(GATE_DIR / "verify.py"), "--mode", "focused"]
    for selector in selectors:
        argv += ["--test", selector]
    done = subprocess.run([*argv, "--plan"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
    assert done.returncode in (3, 64), (done.returncode, done.stdout[-2000:], done.stderr[-2000:])
    if done.returncode == 64:
        return {"refused": done.stderr}
    text = done.stdout
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


# ------------------------------------------------------------------ H4: canonical identity


def test_r1_h4_a_test_in_another_directory_is_not_a_test_identity():
    # v0.9.0 P04-D: an area folder below tests/ is a test identity now, so "another directory" is the old root.
    for raw in ("files/tests/test_p05b_isolation.py", "scripts/test_p05b_isolation.py",
                "../elsewhere/tests/test_guarded.py"):
        with pytest.raises(selection.SelectorError):
            selection.parse_selector(raw)
    plan = resolve("focused", tests=("tests/test_a.py",))
    for target in ("sub/test_a.py", "../x/test_a.py", "tests/sub/dir name/test_a.py::t"):
        with pytest.raises(ep.PlanError, match="not a test identity"):
            ep.validate(dataclasses.replace(plan, ordinary=(target, GUARD)))


@pytest.mark.parametrize("raw", [".\\tests\\test_a.py", "./tests/test_a.py", "tests//./test_a.py",
                                 "tests\\test_a.py"])
def test_r1_h4_alternate_separators_and_dot_spellings_normalize_to_one_identity(raw):
    assert selection.parse_selector(raw) == "tests/test_a.py"
    assert selection.parse_selector(raw + "::test_x[a/b]") == "tests/test_a.py::test_x[a/b]"


def test_r1_h4_a_linked_test_directory_is_refused_and_never_read(tmp_path):
    root = (tmp_path / "t").resolve()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "test_x.py").write_text("ACT_EFFECTS = {'*': ('real-engine',)}\n\ndef test_a():\n    pass\n",
                                       encoding="utf-8")
    (root / "files").mkdir(parents=True)
    _link_dir(outside, root / "tests")
    result = classify(root, ["tests/test_x.py"], explicit=["tests/test_x.py"])
    assert result.executable == () and [gap.kind for gap in result.gaps] == ["unsafe"], result
    inventory = repo_files.Inventory(root)
    assert inventory.canonical("tests/test_x.py")[1] == repo_files.INSIDE_LINK
    with pytest.raises(repo_files.UnsafePath):
        inventory.read_text("tests/test_x.py")


def test_r1_h4_case_semantics_are_the_filesystems_simulated_portably(tmp_path):
    """Native macOS (APFS) verification of this is still pending; this injects the listing and the case rule."""
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "tests" / "test_a.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    insensitive = repo_files.Inventory(tmp_path, case_sensitive=False)
    assert insensitive.canonical("TESTS/TEST_A.py")[:2] == ("tests/test_a.py", repo_files.FILE)
    sensitive = repo_files.Inventory(tmp_path, case_sensitive=True)
    assert sensitive.canonical("tests/TEST_A.py")[1] == repo_files.MISSING
    listing = {"": ["tests"], "tests": ["test_a.py", "Test_A.py"]}

    def fake(path):
        relative = Path(path).relative_to(tmp_path).as_posix()
        return listing["" if relative == "." else relative]

    twins = repo_files.Inventory(tmp_path, case_sensitive=False, listdir=fake)
    assert twins.canonical("tests/test_a.py")[1] == repo_files.AMBIGUOUS
    ctx = context(inventory=repo_files.Inventory(tmp_path, case_sensitive=False))
    plan = resolve("focused", ctx, tests=("tests/TEST_A.py",))
    assert plan.requested == ("test:tests/test_a.py",) and "tests/test_a.py" in plan.ordinary
    with pytest.raises(ep.PlanError, match="ambiguous"):
        resolve("focused", context(inventory=twins), tests=("tests/test_a.py",))


# ------------------------------------------------------------------ M1: requested-scope reconciliation
def _effects_ctx(root, **extra):
    classifier = effects.Classifier(root, {"effects": {"reviewed_bounded": {}}}, import_closure.Closures(root))
    return context(effects_for=classifier, **extra)  # resolution uses the classifier's own inventory


def test_r1_m1a_an_explicit_mixed_module_is_the_whole_scope_and_discloses_each_withheld_node(effect_tree):
    plan = resolve("focused", _effects_ctx(effect_tree), tests=("tests/test_mixed.py",))
    assert plan.status == "INCOMPLETE", plan.record()
    assert {(item.subject, item.requested) for item in plan.withheld} == {
        ("tests/test_mixed.py::test_real", True), ("tests/test_mixed.py::TestWindow", True)}
    assert "tests/test_mixed.py::test_quick" in plan.ordinary


def test_r1_m1b_a_routine_node_runs_and_a_heavy_node_is_withheld(effect_tree):
    ctx = _effects_ctx(effect_tree)
    assert resolve("focused", ctx, tests=("tests/test_mixed.py::test_quick",)).status == "COMPLETE"
    heavy = resolve("focused", ctx, tests=("tests/test_mixed.py::test_real",))
    assert heavy.status == "INCOMPLETE" and [i.subject for i in heavy.withheld] == ["tests/test_mixed.py::test_real"]


@pytest.mark.parametrize("node", ["tests/test_plain.py::test_nope", "tests/test_plain.py::test_nope[1]",
                                  "tests/test_mixed.py::TestNobody::test_x"])
def test_r1_m1b_a_nonexistent_node_never_disappears_under_its_whole_module(effect_tree, node):
    module = node.split("::", 1)[0]
    plan = resolve("focused", _effects_ctx(effect_tree), tests=(module, node))
    assert plan.status == "INCOMPLETE", plan.record()
    assert any(gap.subject == node and gap.requested and gap.kind == "missing" for gap in plan.gaps), plan.gaps


def test_r1_m1b_a_parametrized_node_is_validated_by_its_head(effect_tree):
    plan = resolve("focused", _effects_ctx(effect_tree), tests=("tests/test_plain.py::test_a[x-1]",))
    assert plan.status == "COMPLETE" and "tests/test_plain.py::test_a[x-1]" in plan.ordinary


def test_r1_m1_a_module_with_a_heavy_node_requested_too_is_incomplete(effect_tree):
    plan = resolve("focused", _effects_ctx(effect_tree), tests=("tests/test_mixed.py",
                                                                "tests/test_mixed.py::test_real"))
    assert plan.status == "INCOMPLETE" and "tests/test_mixed.py::test_real" not in plan.ordinary


def test_r1_m1_a_missing_module_is_a_requested_gap_not_pytests_problem(effect_tree):
    plan = resolve("focused", _effects_ctx(effect_tree), tests=("tests/test_gone.py",))
    assert plan.status == "INCOMPLETE" and "tests/test_gone.py" not in plan.ordinary
    assert [(gap.subject, gap.kind, gap.requested) for gap in plan.gaps] == [("tests/test_gone.py", "missing", True)]


def _feature_coverage(*selections):
    return {"features": [{"id": f"ACT.F.{index}", "tool": "t", "selection": list(selection)}
                         for index, selection in enumerate(selections)]}


def test_r1_m1c_a_feature_on_a_mixed_module_keeps_routine_coverage_and_owes_the_heavy_nodes(effect_tree):
    plan = resolve("focused", _effects_ctx(effect_tree, coverage=_feature_coverage(["tests/test_mixed.py"])),
                   features=("ACT.F.0",))
    assert plan.status == "COMPLETE" and plan.scope == ("tests/test_mixed.py::test_quick",)
    assert {item.subject for item in plan.obligations} >= {"test:tests/test_mixed.py::test_real"}


def test_r1_m1c_a_feature_with_only_withheld_behaviour_or_a_missing_test_file_is_incomplete(effect_tree):
    coverage = _feature_coverage(["tests/test_heavy.py"], ["tests/test_plain.py", "tests/test_gone.py"])
    ctx = _effects_ctx(effect_tree, coverage=coverage)
    assert resolve("focused", ctx, features=("ACT.F.0",)).status == "INCOMPLETE"
    missing = resolve("focused", ctx, features=("ACT.F.1",))
    assert missing.status == "INCOMPLETE"
    assert [(g.subject, g.kind) for g in missing.gaps] == [("tests/test_gone.py", "missing")]


def test_r1_m1_requested_nodes_are_reconciled_with_what_executed():
    plan = resolve("focused", tests=("tests/test_a.py", "tests/test_b.py::test_x[1]",
                                     "tests/test_c.py::TestK"))
    executed = {"tests/test_a.py::test_one", "tests/test_b.py::test_x[1]", "tests/test_c.py::TestK::test_m"}
    assert ep.unexecuted(plan, executed) == []
    assert ep.unexecuted(plan, executed - {"tests/test_b.py::test_x[1]"}) == ["tests/test_b.py::test_x[1]"]
    assert ep.unexecuted(plan, {"tests/test_b.py::test_x[10]"}) == [
        "tests/test_a.py", "tests/test_b.py::test_x[1]", "tests/test_c.py::TestK"]


# ------------------------------------------------------------------ M3: the execution-boundary trust boundary
def test_r1_m3_an_omitted_required_guard_is_refused_against_the_policy():
    request = ep.Request(mode="focused", tests=("tests/test_a.py",))
    plan = ep.resolve(request, context())
    ep.admit(plan, request, context())  # the no-change control
    mutated = dataclasses.replace(plan, guards=(), ordinary=("tests/test_a.py",))
    with pytest.raises(ep.PlanError, match="guard"):
        ep.admit(mutated, request, context())


@pytest.mark.parametrize("change, needle", [
    (lambda p: {"ordinary": ("tests/test_a.py", "tests/test_a.py::test_x", GUARD),
                "scope": ("tests/test_a.py", "tests/test_a.py::test_x")}, "overlap"),
    (lambda p: {"scope": ("tests/test_b.py",)}, "scope"),
    (lambda p: {"withheld": (ep.Entry("tests/test_a.py", "declares real-engine", "effect", ("real-engine",)),)},
     "withheld and executable"),
    (lambda p: {"requested": (*p.requested, "test:tests/test_c.py")}, "unrepresented"),
], ids=["whole-module-and-its-node", "disjoint-reported-scope", "withheld-and-executable", "unrepresented-request"])
def test_r1_m3_the_boundary_refuses_contradictory_scope(change, needle):
    plan = resolve("focused", tests=("tests/test_a.py",))
    ep.validate(plan)
    with pytest.raises(ep.PlanError, match=needle):
        ep.validate(dataclasses.replace(plan, **change(plan)))


@pytest.mark.parametrize("mode, selectors", [("qualification", {"journeys": ("mp3.journey",)})])
def test_r1_m3_a_plan_only_mode_marked_executable_is_refused(mode, selectors):
    plan = resolve(mode, **selectors)
    assert plan.executable_now is False
    with pytest.raises(ep.PlanError, match="activated"):
        ep.validate(dataclasses.replace(plan, executable_now=True))


def test_r1_m3_a_heavyweight_selector_with_empty_declared_effects_is_reclassified_and_refused():
    request = ep.Request(mode="focused", tests=("tests/test_engine.py",))
    plan = ep.resolve(request, context())  # a caller whose classification declared nothing

    def withhold(selectors, explicit):
        heavy = tuple(s for s in selectors if "engine" in s)
        return ep.EffectResult(executable=tuple(s for s in selectors if s not in heavy),
                               withheld=tuple(ep.Entry(s, "declares real-engine", "effect", ("real-engine",), s in explicit)
                                              for s in heavy))

    with pytest.raises(ep.PlanError):
        ep.admit(plan, request, context(effects_for=withhold))


def test_r1_m3_the_request_the_plan_claims_must_be_the_authoritative_one():
    plan = ep.resolve(ep.Request(mode="focused", tests=("tests/test_a.py",)), context())
    with pytest.raises(ep.PlanError, match="resolve"):
        ep.admit(plan, ep.Request(mode="focused", tests=("tests/test_b.py",)), context())


@pytest.mark.parametrize("fact", ["status", "ordinary", "requested", "executable_now"])
def test_r1_m3_a_supplemental_fact_never_overwrites_an_authoritative_field(fact):
    plan = resolve("focused", tests=("tests/test_a.py",))
    with pytest.raises(ep.PlanError, match="authoritative"):
        record = dataclasses.replace(plan, facts={fact: "forged"}).record()
        assert record[fact] != "forged", "a forged fact reached the record"


def test_r1_m3_identity_fields_cannot_be_changed_after_construction():
    candidate = {"head": "abc", "nested": {"x": [1]}}
    facts = {"change": {"paths": ["a"]}}
    plan = resolve("focused", context(candidate=candidate, facts=facts), tests=("tests/test_a.py",))
    candidate["head"] = "forged"
    facts["change"]["paths"].append("forged")
    assert plan.record()["candidate"]["head"] == "abc" and plan.record()["change"] == {"paths": ["a"]}
    with pytest.raises(TypeError):
        plan.candidate["head"] = "forged"
    with pytest.raises((TypeError, AttributeError)):
        plan.facts["change"]["paths"].append("forged")
    json.dumps(plan.record())  # still serializable


# ------------------------------------------------------------------ C1: one no-follow inventory
def test_r1_c1_the_import_closure_never_reads_through_a_link(tmp_path):
    root = (tmp_path / "c").resolve()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "mod.py").write_text("import secret_thing\n", encoding="utf-8")
    write(root, "scripts/real.py", "X = 1\n")
    write(root, "tests/test_l.py", "from linked import mod\nimport real\n\ndef test_a():\n    pass\n")
    _link_dir(outside, root / "scripts" / "linked")
    closures = import_closure.Closures(root)
    reach = closures.closure(["tests/test_l.py"])
    assert "scripts/linked/mod.py" not in reach and "scripts/real.py" in reach, reach
    assert "secret_thing" not in str(closures.names)
    routing = route(root, ("scripts/linked/mod.py", "M", None))
    assert routing.gaps and all(gap.kind in ("unreadable", "unsafe") for gap in routing.gaps), routing.gaps


def test_r1_c1_a_directory_where_a_test_module_should_be_is_a_gap(effect_tree):
    (effect_tree / "tests" / "test_dir.py").mkdir()
    result = classify(effect_tree, ["tests/test_dir.py"], explicit=["tests/test_dir.py"])
    assert result.executable == () and [gap.kind for gap in result.gaps] == ["unsafe"], result


# ------------------------------------------------------------------ C2: local-only privacy identity
def test_r1_c2_an_already_tracked_local_only_path_is_a_violation_without_any_delta(repo):
    (repo / "AGENTS.md").write_text("private\n", encoding="utf-8")
    git(repo, "add", "AGENTS.md")
    git(repo, "commit", "-q", "-m", "a mistake")
    changes = collect(repo)
    assert changes.changes == [] and changes.violations, changes.record()
    assert "private" not in json.dumps(changes.record())


@pytest.mark.skipif(not CASE_INSENSITIVE_CHECKOUT, reason="the alias needs a case-insensitive filesystem")
def test_r1_c2_a_case_alias_of_a_local_only_path_is_still_local_only(repo):
    (repo / ".AI").mkdir()
    (repo / ".AI" / "private-notes.md").write_text("secret\n", encoding="utf-8")
    (repo / "agents.md").write_text("private\n", encoding="utf-8")
    changes = collect(repo)
    assert changes.changes == [] and changes.excluded == {".ai/": 1, "AGENTS.md": 1}, changes.record()
    assert "private-notes" not in json.dumps(changes.record())


def test_r1_c2_local_only_matching_follows_the_case_rule_and_component_boundaries():
    assert git_changes.local_only_entry("AGENTS.MD", LOCAL_ONLY, case_sensitive=False) == "AGENTS.md"
    assert git_changes.local_only_entry(".AI\\x.md", LOCAL_ONLY, case_sensitive=False) == ".ai/"
    assert git_changes.local_only_entry(".aim.txt", LOCAL_ONLY, case_sensitive=False) is None
    assert git_changes.local_only_entry("AGENTS.MD", LOCAL_ONLY, case_sensitive=True) is None
    assert git_changes.local_only_entry("docs/AGENTS.md", LOCAL_ONLY, case_sensitive=False) is None


def test_r1_c2_a_rename_out_of_a_local_only_path_keeps_the_public_side_and_names_no_private_path(repo):
    (repo / ".ai").mkdir()
    (repo / ".ai" / "secret-plan.md").write_text("x\n", encoding="utf-8")
    git(repo, "add", "-f", ".ai/secret-plan.md")
    git(repo, "commit", "-q", "-m", "a mistake")
    git(repo, "mv", ".ai/secret-plan.md", "docs-plan.md")
    changes = collect(repo)
    assert changes.violations and "docs-plan.md" in by_path(changes), changes.record()
    assert "secret-plan" not in json.dumps(changes.record())


# ------------------------------------------------------------------ C3: staged deletion and recreation
def test_r1_c3_a_staged_deletion_recreated_keeps_both_facts_and_routes_the_working_file(repo, code_tree):
    git(repo, "rm", "-q", "src/a.py")
    (repo / "src" / "a.py").write_text("A = 3\n", encoding="utf-8")
    change = next(item for item in collect(repo).changes if item.path == "src/a.py")
    assert change.status == "D" and "staged" in change.sources and change.present is True
    assert change.record()["present"] is True
    routing = route(code_tree, ("tests/test_other.py", "D", None))  # deleted in the index, present in the tree
    assert routing.tests == ["tests/test_other.py"] and not [g for g in routing.gaps if g.kind == "deleted-test"]


# ------------------------------------------------------------------ C4: dependency uncertainty and candidate identity
def test_r1_c4_an_unparsed_helper_in_a_tests_closure_keeps_a_changed_source_incomplete(code_tree):
    write(code_tree, "scripts/shared/broken_helper.py", "def broken(:\n")
    write(code_tree, "tests/test_more.py", "from shared import broken_helper\n\ndef test_more():\n    pass\n")
    routing = route(code_tree, ("scripts/tts/voices.py", "M", None))
    assert "tests/test_engine.py" in routing.tests
    assert any(gap.kind == "unparsed" and "broken_helper" in gap.reason for gap in routing.gaps), routing.gaps


def test_r1_c4_an_ambiguous_import_reaches_every_candidate(code_tree):
    write(code_tree, "tests/shared/util.py", "def helper():\n    return 2\n")
    routing = route(code_tree, ("tests/shared/util.py", "M", None))
    assert "tests/test_util.py" in routing.tests, routing.gaps


def test_r1_c4_a_missing_mapped_test_is_a_gap_and_a_static_route_alone_never_covers_python(code_tree):
    coverage = {"features": [{"id": "ACT.X", "tool": "t", "source": [{"path": "scripts/lonely.py"}],
                              "selection": ["tests/test_other.py", "tests/test_missing.py"]}]}
    routing = route(code_tree, ("scripts/lonely.py", "M", None), coverage=coverage)
    assert any(gap.kind == "missing" and "test_missing" in gap.subject + gap.reason for gap in routing.gaps), routing.gaps
    policy = {"changed": {**POLICY["changed"], "static": {"scripts/lonely.py": ["config"]}}}
    static_only = route(code_tree, ("scripts/lonely.py", "M", None), policy=policy)
    assert any(gap.kind == "unmapped" for gap in static_only.gaps), static_only.gaps


def test_r1_c4_the_plan_candidate_binds_working_bytes_not_porcelain_status(repo):
    (repo / "src" / "a.py").write_text("A = 2\n", encoding="utf-8")
    first = git_changes.selection_identity(repo, policy_digest="p", local_only=LOCAL_ONLY)
    (repo / "src" / "a.py").write_text("A = 3\n", encoding="utf-8")  # the same porcelain status " M src/a.py"
    second = git_changes.selection_identity(repo, policy_digest="p", local_only=LOCAL_ONLY)
    assert first["available"] and first["working_digest"] != second["working_digest"]
    assert "not an authorization" in first["limitation"]


# --------------------------------------------------------------------------- #
#  Phase 1A-1 R2: privacy before reads (C2) and ambiguous imports as gaps (C4)
# --------------------------------------------------------------------------- #
def test_r2_c2_a_tracked_private_path_is_counted_without_naming_it(repo):
    (repo / ".ai").mkdir()
    (repo / ".ai" / "secret-notes.md").write_text("private\n", encoding="utf-8")
    assert git_changes.tracked_private_count(repo, LOCAL_ONLY) == 0, "untracked: not counted"
    git(repo, "add", "-f", ".ai/secret-notes.md")
    assert git_changes.tracked_private_count(repo, LOCAL_ONLY) == 1


def test_r2_c2_the_tree_fingerprint_neither_reads_nor_names_a_private_path(repo, monkeypatch):
    sys.path.insert(0, str(GATE_DIR))
    import verify as gate  # noqa: E402 - the gate module, imported for its pure fingerprint

    (repo / ".ai").mkdir()
    (repo / ".ai" / "secret.md").write_text("private\n", encoding="utf-8")
    git(repo, "add", "-f", ".ai/secret.md")
    (repo / ".ai" / "secret.md").write_text("changed\n", encoding="utf-8")
    read = []
    real = gate.runstore.sha256_file
    monkeypatch.setattr(gate.runstore, "sha256_file", lambda path: (read.append(str(path)), real(path))[1])
    found = gate.tree_fingerprint(repo, local_only=LOCAL_ONLY)
    assert found["available"] and found["private_tracked"] == 1
    assert not any("secret" in path for path in read), "a private file is never read"
    assert "secret" not in json.dumps(found), "a private path is never named"


def test_r2_c2_a_candidate_with_tracked_private_paths_blocks_the_plan():
    plan = ep.ExecutionPlan(mode="focused", kind="focused", requested=("tests/test_a.py",), native_platform="windows",
                            target_platforms=("windows",), candidate={"violations": 1}, scope=("tests/test_a.py",),
                            ordinary=("tests/test_a.py",))
    assert plan.status == "BLOCKED"
    assert dataclasses.replace(plan, candidate={"violations": 0}).status != "BLOCKED"


def test_r2_c4_a_relevant_ambiguous_import_is_a_gap_for_the_importer_the_candidates_and_what_they_reach(code_tree):
    write(code_tree, "tests/shared/__init__.py", "")
    write(code_tree, "tests/shared/util.py", "from shared import deeper\n\ndef helper():\n    return 2\n")
    write(code_tree, "tests/shared/deeper.py", "X = 1\n")
    for path in ("scripts/shared/util.py", "tests/shared/util.py", "tests/shared/deeper.py",
                 "tests/test_util.py"):
        routing = route(code_tree, (path, "M", None))
        assert any(gap.kind == "ambiguous" and gap.subject == path for gap in routing.gaps), (path, routing.gaps)
    unrelated = route(code_tree, ("scripts/tts/voices.py", "M", None))
    assert not any(gap.kind == "ambiguous" for gap in unrelated.gaps), unrelated.gaps


def test_r2_c4_an_ambiguous_import_no_test_reaches_decides_nothing(code_tree):
    write(code_tree, "scripts/orphan.py", "from shared import util\n")
    write(code_tree, "tests/shared/util.py", "def helper():\n    return 2\n")
    write(code_tree, "tests/test_util.py", "def test_util():\n    pass\n")  # nothing imports shared.util any more
    routing = route(code_tree, ("scripts/shared/util.py", "M", None))
    assert not any(gap.kind == "ambiguous" for gap in routing.gaps), routing.gaps
