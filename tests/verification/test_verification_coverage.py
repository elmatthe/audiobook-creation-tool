"""The coverage inventory held to account (plan sections 7 and 10; v0.7.2 Phases 3 and 4).

Each control starts from an inventory that passes, damages one thing, and asserts the problem that names the damage. The last part holds
the real inventory, policy, source and feature-map documents to the same rules, so a source change, a new control, a renamed test or a
dangling id cannot reach a passing changed or full run without the mapping being reviewed (this module runs in every changed run).
"""

from __future__ import annotations

import json
import shutil
import sys

import pytest

from gate_locator import GATE_DIR, REPO_ROOT, load_gate

sys.path.insert(0, str(GATE_DIR))
from helpers import coverage_model as model  # noqa: E402
from helpers import inventory  # noqa: E402

sys.path.remove(str(GATE_DIR))

SCENARIOS = {"mp3.journey": {"layers": ["native", "media"]}, "control.only": {"layers": ["control"]}}
TEST_ID = "tests/test_x.py::test_y"
FAMILY = {"tts-audiobook": "TTS", "mp3-tool": "MP3", "m4b-converter": "CONVERTER", "m4b-maker": "MAKER", "m4b-metadata-editor": "METADATA",
          "cover-image": "COVER", "shared": "SHARED"}


def _feature(identity="ACT.X", tool="mp3-tool", *verifications, **extra) -> dict:
    return {"id": identity, "tool": tool, "release_required": True,
            "verification": {"all_of": list(verifications) or [{"kind": "behavior", "test": TEST_ID}, {"kind": "native", "scenario": "mp3.journey"},
                                                               {"kind": "media", "scenario": "mp3.journey"}]}, **extra}


def _inventory(*features) -> dict:
    tools = [_feature(f"ACT.T{index}", tool) for index, tool in enumerate(model.SIX_TOOLS)]
    return {"schema_version": 1, "inventory_reviewed": False, "features": [*tools, *features]}


def _problems(*features, collected=None) -> list[str]:
    return model.problems_in_inventory(_inventory(*features), scenarios=SCENARIOS, collected=collected)


# --------------------------------------------------------------------------- #
# The mapping rules (schema 1 and 2 alike)
# --------------------------------------------------------------------------- #
def test_the_no_change_control_a_sound_inventory_has_no_problems():
    assert _problems(collected={TEST_ID}) == []


def test_a_missing_tool_stops_it():
    coverage = {"features": [_feature("ACT.A", "mp3-tool")]}
    assert any("no feature maps these tools" in item and "cover-image" in item for item in
               model.problems_in_inventory(coverage, scenarios=SCENARIOS))


def test_a_required_feature_that_maps_to_nothing_stops_it():
    assert any("maps to nothing" in item for item in _problems({"id": "ACT.EMPTY", "tool": "shared", "release_required": True}))


def test_a_deleted_test_is_a_dead_id():
    assert any("dead test id" in item for item in _problems(_feature("ACT.A", "shared"), collected={"tests/test_x.py::test_other"}))


def test_a_module_or_glob_is_not_proof():
    bad = _feature("ACT.A", "shared", {"kind": "behavior", "test": "tests/test_x.py"})
    assert any("not an exact test id" in item for item in _problems(bad))


def test_an_unknown_scenario_is_dead():
    bad = _feature("ACT.A", "shared", {"kind": "native", "scenario": "nothing.here"})
    assert any("dead scenario id" in item for item in _problems(bad))


def test_a_unit_test_cannot_stand_in_for_native_or_media_evidence():
    for kind in ("native", "media"):
        bad = _feature("ACT.A", "shared", {"kind": kind, "test": TEST_ID})
        assert any("a test cannot stand in" in item for item in _problems(bad)), kind


def test_a_scenario_cannot_give_evidence_it_does_not_produce():
    bad = _feature("ACT.A", "shared", {"kind": "media", "scenario": "control.only"})
    assert any("does not give media evidence" in item for item in _problems(bad))


def test_an_agent_cannot_approve_its_own_exception():
    exception = {"approved_by": "claude", "scope": "x", "reason": "y", "compensating_check": "z", "review_trigger": "t", "release": "0.7.2"}
    assert any("not approved by the owner" in item for item in _problems(_feature("ACT.A", "shared", exceptions=[exception])))
    incomplete = {"approved_by": "owner", "reason": "y"}
    assert any("an exception without" in item for item in _problems(_feature("ACT.A", "shared", exceptions=[incomplete])))
    complete = {**exception, "approved_by": "owner"}
    assert _problems(_feature("ACT.A", "shared", exceptions=[complete]), collected={TEST_ID}) == [], "the no-change control"


def test_mapped_is_not_satisfied():
    result = model.evaluate(_inventory(), scenarios=SCENARIOS, passed_tests=set(), passed_scenarios=set())
    assert result.required == result.mapped_required == 6 and result.satisfied_required == 0 and len(result.unsatisfied) == 6


def test_every_part_of_all_of_must_have_been_satisfied():
    only_one = model.evaluate(_inventory(), scenarios=SCENARIOS, passed_tests={TEST_ID}, passed_scenarios=set())
    assert only_one.satisfied_required == 0
    both = model.evaluate(_inventory(), scenarios=SCENARIOS, passed_tests={TEST_ID}, passed_scenarios={"mp3.journey"})
    assert both.satisfied_required == 6 and both.unsatisfied == []


def test_the_report_keeps_the_measures_separate():
    result = model.evaluate(_inventory(), scenarios=SCENARIOS, passed_tests={TEST_ID}, passed_scenarios={"mp3.journey"})
    text = "\n".join(model.report_lines(result))
    assert "Required entries mapped: **6 of 6**" in text and "satisfied in this run: **6 of 6**" in text
    assert "Inventory reviewed: **False**" in text and "Line coverage: not collected" in text


# --------------------------------------------------------------------------- #
# Schema 2: identities, release-pending evidence, surfaces, the ledger, journeys
# --------------------------------------------------------------------------- #
V2_SCENARIOS = {"mp3.journey": {"layers": ["native", "media"], "required": True}, "control.only": {"layers": ["control"], "required": False}}
OPEN = {"id": "ACT72-901", "severity": "Minor", "title": "a known gap", "phase": 5, "status": "open", "features": []}


def _v2_feature(identity, tool="mp3-tool", *verifications, **extra) -> dict:
    return _feature(identity, tool, *verifications, source=[{"path": "scripts/x.py", "symbols": []}], **extra)


def _v2(*features, issues=(OPEN,), surfaces=None) -> dict:
    base = [_v2_feature(f"ACT.{FAMILY[tool]}.BASE", tool) for tool in model.SIX_TOOLS]
    return {"schema_version": 2, "inventory_reviewed": True, "tools": {tool: {"document": f"maps/{tool}.md"} for tool in FAMILY},
            "features": [*base, *features], "surfaces": surfaces or {"static": {}, "live": {}}, "issues": list(issues)}


def _v2_problems(coverage) -> list[str]:
    return model.problems_in_inventory(coverage, scenarios=V2_SCENARIOS, collected={TEST_ID}, qualification_scenarios=("edge-low-memory",))


def test_v2_the_no_change_control_has_no_problems():
    assert _v2_problems(_v2()) == []


@pytest.mark.parametrize("identity", ["ACT.mp3.lower", "ACT.NOPE.X", "ACT.MP3", "MP3.X", "ACT.MP3.TWO  WORDS"])
def test_v2_an_id_that_is_not_a_stable_feature_id_is_refused(identity):
    assert any("is not a feature id" in item for item in _v2_problems(_v2(_v2_feature(identity))))


def test_v2_a_feature_outside_the_known_tools_or_without_source_is_refused():
    assert any("is not one of the inventory's tools" in item for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "nowhere"))))
    assert any("names no source" in item for item in _v2_problems(_v2({**_v2_feature("ACT.MP3.X"), "source": []})))


def test_v2_a_dangling_feature_id_anywhere_is_refused():
    for surfaces in ({"static": {"widget:a": "ACT.MP3.GONE"}, "live": {}}, {"static": {}, "live": {"mp3_tool": {"btn": "ACT.MP3.GONE"}}}):
        assert any("ACT.MP3.GONE" in item and "dangling" in item for item in _v2_problems(_v2(surfaces=surfaces))), surfaces
    issue = {**OPEN, "features": ["ACT.MP3.GONE"]}
    assert any("issue ACT72-901 names 'ACT.MP3.GONE'" in item for item in _v2_problems(_v2(issues=(issue,))))
    assert _v2_problems(_v2(surfaces={"static": {"widget:a": "ACT.MP3.BASE"}, "live": {"mp3_tool": {"b": "ACT.MP3.BASE"}}})) == [], "the control"


def test_v2_a_planned_gap_needs_an_open_issue_and_a_later_phase():
    good = {"kind": "planned", "gap": "follow the bottom", "phase": 6, "issue": "ACT72-901"}
    assert _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", {"kind": "behavior", "test": TEST_ID}, good))) == [], "the control"
    for broken, needle in (({**good, "issue": None}, "must name an open issue"), ({**good, "issue": "ACT72-999"}, "must name an open issue"),
                           ({**good, "phase": 5}, "later phase"), ({**good, "gap": ""}, "what is missing")):
        assert any(needle in item for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", broken)))), broken
    closed = {**OPEN, "status": "closed"}
    assert any("must name an open issue" in item for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", good), issues=(closed,))))


def test_v2_qualification_and_owner_entries_must_be_real():
    assert any("unknown qualification scenario" in item
               for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", {"kind": "qualification", "scenario": "made-up"}))))
    assert any("owner check needs" in item for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", {"kind": "owner", "check": "listen"}))))


def test_v2_a_registered_journey_no_feature_maps_is_a_workflow_outside_the_inventory():
    scenarios = {**V2_SCENARIOS, "maker.new-journey": {"layers": ["native"], "required": True}}
    problems = model.problems_in_inventory(_v2(), scenarios=scenarios, collected={TEST_ID})
    assert problems == ["a registered journey no feature maps: maker.new-journey"]


def test_v2_a_control_journey_gives_control_evidence_only():
    assert any("does not give native evidence" in item
               for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", {"kind": "native", "scenario": "control.only"}))))
    assert _v2_problems(_v2(_v2_feature("ACT.MP3.X", "mp3-tool", {"kind": "control", "scenario": "control.only"}))) == []


def test_v2_an_owner_exception_must_cite_the_owners_approval():
    exception = {"approved_by": "owner", "scope": "x", "reason": "y", "compensating_check": "z", "review_trigger": "t", "release": "0.7.2"}
    assert any("must cite where the owner approved it" in item for item in _v2_problems(_v2(_v2_feature("ACT.MP3.X", exceptions=[exception]))))


def test_v2_release_pending_evidence_is_counted_apart_and_never_satisfied_by_a_routine_run():
    planned = {"kind": "planned", "gap": "g", "phase": 6, "issue": "ACT72-901"}
    owner = {"kind": "owner", "check": "listening", "detail": "the owner listens"}
    coverage = _v2(_v2_feature("ACT.MP3.PENDING", "mp3-tool", {"kind": "behavior", "test": TEST_ID}, owner),
                   _v2_feature("ACT.MP3.GAP", "mp3-tool", planned))
    result = model.evaluate(coverage, scenarios=V2_SCENARIOS, passed_tests={TEST_ID}, passed_scenarios={"mp3.journey"})
    assert result.required == 8 and result.mapped_required == 7 and result.unmapped_required == ["ACT.MP3.GAP"]
    assert result.satisfied_required == 7 and result.release_satisfied_required == 6 and result.unsatisfied == []
    assert result.release_pending == {"owner": ["ACT.MP3.PENDING"], "planned": ["ACT.MP3.GAP"]}
    text = "\n".join(model.report_lines(result))
    assert "with no routine evidence at all" in text and "`ACT.MP3.GAP`" in text and "nothing release-pending, satisfied here: **6 of 8**" in text


# --------------------------------------------------------------------------- #
# Unmapped source, documents and the resolvers (v0.9.0 P01-A retired the per-file review stamps and restamp)
# --------------------------------------------------------------------------- #
def _mapped(*paths) -> dict:
    coverage = _v2()
    coverage["features"][0]["source"] = [{"path": path, "symbols": []} for path in paths]
    return coverage


def test_unmapped_source_the_no_change_control():
    assert model.unmapped_source_problems(_mapped("scripts/a.py", "scripts/b.py"), ["scripts/a.py", "scripts/b.py"]) == []


def test_a_source_file_no_feature_names_is_named_and_nothing_else_is():
    problems = model.unmapped_source_problems(_mapped("scripts/a.py", "scripts/gone.py"), ["scripts/a.py", "scripts/new.py"])
    assert problems == ["scripts/new.py: no feature names this source file, so what it does is outside the inventory"]


def test_documents_must_describe_every_feature_and_name_only_real_ones(tmp_path):
    coverage = _v2()
    text = "\n".join(f"`{feature['id']}`" for feature in coverage["features"])
    documents = {f"maps/{tool}.md": text for tool in FAMILY}
    readme = " ".join(f"{tool}.md" for tool in FAMILY)
    assert model.discovery_problems(coverage, static_found=None, source_paths=None, documents=documents, readme=readme) == [], "the control"
    damaged = {**documents, "maps/mp3-tool.md": text.replace("`ACT.MP3.BASE`", "") + "\nSee ACT.MP3.NOTHING and tests/test_a.py::test_b"}
    problems = model.discovery_problems(coverage, static_found=None, source_paths=None, documents=damaged, readme=readme)
    assert "ACT.MP3.BASE is not described in maps/mp3-tool.md" in problems
    assert "maps/mp3-tool.md mentions ACT.MP3.NOTHING, which is no feature (a dangling id)" in problems
    assert "maps/mp3-tool.md names an exact test id; the mapping lives only in coverage.json" in problems
    missing = model.discovery_problems(coverage, static_found=None, source_paths=None, documents={**documents, "maps/shared.md": None},
                                       readme=readme.replace("shared.md", ""))
    assert "tool shared: its feature-map document maps/shared.md does not exist" in missing
    assert "the feature-map README does not list maps/shared.md" in missing


def test_a_deleted_or_renamed_test_is_seen_without_collecting(tmp_path):
    module = tmp_path / "tests" / "test_sample.py"
    module.parent.mkdir(parents=True)
    module.write_text("class Base:\n    def test_inherited(self):\n        pass\n\n\nclass TestThing(Base):\n    def test_method(self):\n        pass\n\n\n"
                      "def test_plain():\n    pass\n", encoding="utf-8")
    resolve = inventory.test_resolver(tmp_path)
    for good in ("tests/test_sample.py::test_plain", "tests/test_sample.py::test_plain[param-1]",
                 "tests/test_sample.py::TestThing::test_method", "tests/test_sample.py::TestThing::test_inherited"):
        assert resolve(good) is None, good
    assert "defines no test_renamed" in resolve("tests/test_sample.py::test_renamed")
    assert "does not exist" in resolve("tests/test_gone.py::test_plain")


def test_a_real_test_renamed_in_a_copy_is_dead_and_the_unchanged_copy_resolves(tmp_path):
    real = _real()[0]
    test_id = next(item["test"] for feature in real["features"] for item in model.verifications_of(feature) if item["kind"] == "behavior")
    module, _, rest = test_id.partition("::")
    name = rest.split("::")[-1].split("[")[0]
    copy = tmp_path / module
    copy.parent.mkdir(parents=True)
    shutil.copyfile(REPO_ROOT / module, copy)
    assert inventory.test_resolver(tmp_path)(test_id) is None, "the no-change control"
    copy.write_text(copy.read_text(encoding="utf-8").replace(f"def {name}(", f"def {name}_renamed(", 1), encoding="utf-8")
    inventory._tree.cache_clear()
    assert "defines no" in inventory.test_resolver(tmp_path)(test_id)


def test_a_symbol_that_does_not_exist_is_refused(tmp_path):
    (tmp_path / "m.py").write_text("X = 1\nclass A:\n    def b(self):\n        def c():\n            pass\n", encoding="utf-8")
    exists = inventory.symbol_resolver(tmp_path)
    assert all(exists("m.py", symbol) for symbol in ("X", "A", "A.b", "A.b.c"))
    assert not exists("m.py", "A.gone") and not exists("Setup_and_Run-x.bat", "anything")


def test_every_real_application_source_file_is_named_and_a_new_one_is_caught():
    coverage = _real()[0]
    paths = inventory.source_paths()
    assert "src/act/features/mp3/panel.py" in paths and "coverage.json" not in paths
    assert model.unmapped_source_problems(coverage, paths) == [], "the no-change control: the real source against the real map"
    problems = model.unmapped_source_problems(coverage, [*paths, "scripts/mp3/a_new_module.py"])
    assert problems == ["scripts/mp3/a_new_module.py: no feature names this source file, so what it does is outside the inventory"]


# --------------------------------------------------------------------------- #
# The real files
# --------------------------------------------------------------------------- #
def _real() -> tuple[dict, dict]:
    return (json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8")), json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8")))


def test_the_real_inventory_is_reviewed_and_has_no_problems():
    """The maintenance check itself, on the real inventory: discovered surfaces, unmapped source, documents, ids, tests, scenarios, symbols.
    A full run also checks every test id against the exact collection; the live index is checked by inventory.live-surfaces."""
    coverage, policy = _real()
    assert coverage["schema_version"] == 2 and coverage["inventory_reviewed"] is True
    assert inventory.problems(coverage, policy) == []


def test_the_real_policy_requires_the_reviewed_inventory_and_runs_this_module_on_every_change():
    _, policy = _real()
    assert policy["coverage"]["require_reviewed_inventory"] is True, "turning this off would let an unreviewed inventory pass the gate"
    assert "tests/verification/test_verification_coverage.py" in policy["changed"]["always"]
    assert {"tests/verification/test_verification_coverage.py", "tests/verification/test_surface_discovery.py"} <= set(policy["required_self_tests"])
    assert all(item.get("id") != "coverage-inventory" for item in policy["later_phase_requirements"]), "Phase 4 delivered it"


def test_the_real_inventory_maps_all_six_tools_to_native_and_media_evidence():
    coverage, _ = _real()
    for tool in model.SIX_TOOLS:
        kinds = {item["kind"] for feature in coverage["features"] if feature["tool"] == tool for item in model.verifications_of(feature)}
        assert {"native", "media", "behavior"} <= kinds, tool


def test_the_real_inventory_has_no_exception_and_every_gap_is_visible():
    """No owner has approved an exception, so there is none; a required feature with no routine evidence must say why, as an open issue."""
    coverage, _ = _real()
    assert all(not feature.get("exceptions") for feature in coverage["features"])
    open_issues = {issue["id"] for issue in coverage["issues"] if issue["status"] == "open"}
    for feature in coverage["features"]:
        if feature.get("release_required") and not model.routine_of(feature):
            planned = [item for item in model.verifications_of(feature) if item["kind"] == "planned"]
            assert planned and all(item["issue"] in open_issues for item in planned), feature["id"]


def test_the_real_policy_requires_a_complete_journey_for_each_tool():
    _, policy = _real()
    acceptance = policy["acceptance"]
    assert acceptance["required_tools"] == list(model.SIX_TOOLS)
    assert len(acceptance["required_scenarios"]) >= 40
    assert acceptance["optional_scenarios"] == ["tts.kokoro-local"], "an optional scenario needs a declared applicability rule; do not widen this quietly"


# --------------------------------------------------------------------------- #
# Platform applicability (v0.9.0 P04-B/C-R5-B1): only what the policy explicitly declares inapplicable on a platform is set aside
# --------------------------------------------------------------------------- #
WIN_NODE = "tests/test_x.py::test_windows_mechanics"
MAC_NODE = "tests/test_x.py::test_macos_link[uv-link]"
DEFERRED_NODE = "tests/test_x.py::test_deferred_build"
GENERIC_NODE = "tests/test_x.py::test_generic_skip"
MISSING_NODE = "tests/test_x.py::test_never_collected"
EXCLUSIVE = {"darwin": {"rules": ["windows-mechanics"]}, "win32": {"nodes": {MAC_NODE: "posix-only"}}}


def _platform_policy(exclusive=EXCLUSIVE) -> dict:
    return {"skip_policy": {
        "win32": [{"id": "posix-only", "pattern": "^macOS only$", "why": "the POSIX link rule", "max": 9}],
        "darwin": [{"id": "windows-mechanics", "pattern": "^Windows mechanics$", "why": "Windows only", "max": 9, "nodeids": [WIN_NODE]},
                   {"id": "build-deferred", "pattern": "^deferred$", "why": "deferred to a later phase", "max": 9, "nodeids": [DEFERRED_NODE]},
                   # Its reason text says Windows only, yet no classification names it: the text must not make it inapplicable.
                   {"id": "generic", "pattern": "^approved$", "why": "Windows only, never on macOS", "max": 9, "nodeids": [GENERIC_NODE]}]},
            "acceptance": {"darwin_map": {"control.only": {"class": "not-applicable", "reason_id": "windows-input-harness"},
                                          "mp3.journey": {"class": "automated"}}},
            "coverage": {"require_reviewed_inventory": True, **({"platform_exclusive": exclusive} if exclusive is not None else {})}}


def _judge(platform, *features, passed=(), scenarios=("mp3.journey",), policy=None):
    exclusions = model.platform_exclusions(policy or _platform_policy(), platform) if platform else None
    return model.evaluate(_inventory(*features), scenarios=SCENARIOS, passed_tests={TEST_ID, *passed},
                          passed_scenarios=set(scenarios), exclusions=exclusions)


def _behaviour(*nodes) -> list[dict]:
    return [{"kind": "behavior", "test": node} for node in nodes]


def test_platform_the_no_change_control_judges_every_routine_item_as_before():
    """Without exclusions nothing is set aside: the mixed feature needs both platforms' nodes in one run, exactly as before R5-B1."""
    mixed = _feature("ACT.MIXED", "shared", *_behaviour(WIN_NODE, MAC_NODE))
    result = _judge(None, mixed, passed=(WIN_NODE,))
    assert result.unsatisfied == ["ACT.MIXED"] and result.platform is None
    assert result.platform_inapplicable == [] and result.inapplicable_items == 0 and result.platform_exclusions == {}
    assert _judge(None, mixed, passed=(WIN_NODE, MAC_NODE)).unsatisfied == []


def test_a_mixed_platform_feature_is_satisfied_by_each_platforms_own_applicable_evidence():
    """ACT.SETUP.VENV-HEALTH's shape: Windows evidence plus macOS-only parameters under a pattern-only win32 rule."""
    mixed = _feature("ACT.MIXED", "shared", *_behaviour(WIN_NODE, MAC_NODE))
    windows = _judge("win32", mixed, passed=(WIN_NODE,))
    assert windows.unsatisfied == [] and windows.satisfied_required == 7
    assert windows.platform_exclusions == {"ACT.MIXED": ["skip_policy.win32:posix-only"]} and windows.inapplicable_items == 1
    assert _judge("win32", mixed).unsatisfied == ["ACT.MIXED"], "an applicable item that did not pass is never excused"
    mac = _judge("darwin", mixed, passed=(MAC_NODE,))
    assert mac.unsatisfied == [] and mac.platform_exclusions == {"ACT.MIXED": ["skip_policy.darwin:windows-mechanics"]}
    wrong_platform = _judge("darwin", mixed, passed=(WIN_NODE,))
    assert wrong_platform.unsatisfied == ["ACT.MIXED"], "an inapplicable item's pass earns nothing"
    items = next(row for row in wrong_platform.features if row["id"] == "ACT.MIXED")["verifications"]
    assert [(item["test"], item["satisfied"], item.get("inapplicable")) for item in items] == [
        (WIN_NODE, False, "skip_policy.darwin:windows-mechanics"), (MAC_NODE, False, None)], "nor is it shown as satisfied"


def test_a_feature_with_no_applicable_item_is_platform_inapplicable_and_earns_no_credit():
    only_windows = _feature("ACT.ONLY-WINDOWS", "shared", *_behaviour(WIN_NODE))
    base = _judge("darwin")
    mac = _judge("darwin", only_windows, passed=(WIN_NODE,))
    assert mac.platform_inapplicable == ["ACT.ONLY-WINDOWS"] and mac.unsatisfied == []
    assert mac.satisfied_required == base.satisfied_required and mac.release_satisfied_required == base.release_satisfied_required
    assert mac.required == base.required + 1 and mac.mapped_required == base.mapped_required + 1
    row = next(row for row in mac.features if row["id"] == "ACT.ONLY-WINDOWS")
    assert row["satisfied"] is False and row["platform_inapplicable"] is True
    assert mac.record()["platform_inapplicable"] == ["ACT.ONLY-WINDOWS"] and mac.record()["platform"] == "darwin"
    windows = _judge("win32", only_windows, passed=(WIN_NODE,))
    assert windows.platform_inapplicable == [] and windows.unsatisfied == [] and windows.satisfied_required == base.satisfied_required + 1
    assert _judge("win32", only_windows).unsatisfied == ["ACT.ONLY-WINDOWS"]


def test_only_a_journey_the_platform_map_classes_not_applicable_is_set_aside():
    harness = _feature("ACT.HARNESS", "shared", {"kind": "behavior", "test": TEST_ID}, {"kind": "control", "scenario": "control.only"})
    mac = _judge("darwin", harness)
    assert mac.unsatisfied == [] and mac.platform_exclusions == {"ACT.HARNESS": ["acceptance.darwin_map:windows-input-harness"]}
    assert _judge("win32", harness).unsatisfied == ["ACT.HARNESS"], "Windows has no not-applicable map: every journey applies"
    journey = _feature("ACT.JOURNEY", "shared", {"kind": "native", "scenario": "mp3.journey"})
    missing = _judge("darwin", journey, scenarios=())
    assert "ACT.JOURNEY" in missing.unsatisfied and missing.platform_exclusions == {}, "an automated darwin journey applies"


def test_applicable_failed_missing_generically_skipped_and_deferred_evidence_stays_unsatisfied():
    """None of these is declared inapplicable, so only a pass would do: a failed node, one never collected, a node under an approved
    skip whose reason says Windows only, and a node under a deferral."""
    features = [_feature(identity, "shared", *_behaviour(node)) for identity, node in
                (("ACT.FAILED", "tests/test_x.py::test_failed"), ("ACT.MISSING", MISSING_NODE),
                 ("ACT.GENERIC", GENERIC_NODE), ("ACT.DEFERRED", DEFERRED_NODE))]
    for platform in ("darwin", "win32"):
        result = _judge(platform, *features)
        assert result.unsatisfied == ["ACT.FAILED", "ACT.MISSING", "ACT.GENERIC", "ACT.DEFERRED"], platform
        assert result.platform_inapplicable == [] and result.platform_exclusions == {}, platform
    declared = _platform_policy({"darwin": {"rules": ["windows-mechanics", "generic"]}})
    assert "ACT.GENERIC" not in _judge("darwin", *features, policy=declared).unsatisfied, \
        "the control: the explicit classification, and nothing else, sets the item aside"


def test_the_report_and_record_show_the_platform_exclusions_and_what_stays_unsatisfied():
    result = _judge("darwin", _feature("ACT.MIXED", "shared", *_behaviour(WIN_NODE, MAC_NODE)),
                    _feature("ACT.ONLY-WINDOWS", "shared", *_behaviour(WIN_NODE)), _feature("ACT.DEFERRED", "shared", *_behaviour(DEFERRED_NODE)),
                    passed=(MAC_NODE,))
    text = "\n".join(model.report_lines(result))
    assert "Platform judged: **darwin**" in text and "inapplicable here: **2** in 2 entries" in text
    assert "## Required, not satisfied in this run" in text and "- `ACT.DEFERRED`" in text
    assert "## Not applicable on darwin, by explicit policy" in text
    assert "- `ACT.ONLY-WINDOWS`: no routine item applies here; basis skip_policy.darwin:windows-mechanics" in text
    assert "- `ACT.MIXED`: its other routine items apply; basis skip_policy.darwin:windows-mechanics" in text
    assert f"behavior:{WIN_NODE} (not applicable on darwin: skip_policy.darwin:windows-mechanics)" in text
    assert "| `ACT.ONLY-WINDOWS` | shared | True | not applicable on darwin |" in text
    record = result.record()
    assert record["inapplicable_items"] == 2 and record["unsatisfied"] == ["ACT.DEFERRED"]
    assert record["platform_exclusions"] == {"ACT.MIXED": ["skip_policy.darwin:windows-mechanics"],
                                             "ACT.ONLY-WINDOWS": ["skip_policy.darwin:windows-mechanics"]}


def test_the_exclusion_policy_is_explicit_and_checked():
    assert model.platform_exclusion_problems(_platform_policy()) == [], "the control"
    assert model.platform_exclusion_problems(_platform_policy(None)) == [], "no classification is no exclusion"
    for exclusive, needle in (
            ({"darwin": {"rules": ["no-such-rule"]}}, "'no-such-rule' is no darwin skip rule"),
            ({"win32": {"rules": ["posix-only"]}}, "posix-only names no exact node ids"),
            ({"darwin": {"nodes": {WIN_NODE: "windows-mechanics"}}}, "list the rule under rules instead"),
            ({"win32": {"nodes": {"test_x.py": "posix-only"}}}, "is not an exact test id"),
            ({"win32": {"nodes": {MAC_NODE: "nowhere"}}}, "'nowhere', which is no win32 skip rule"),
            ({"darwin": {"journeys": ["control.only"]}}, "only ['rules', 'nodes'] are known"),
            ({"linux": {"rules": []}}, "'linux' has no skip policy"),
            ({"darwin": {"rules": ["windows-mechanics", "windows-mechanics"]}}, "unique skip rule ids"),
            (["darwin"], "must map platforms")):
        assert any(needle in problem for problem in model.platform_exclusion_problems(_platform_policy(exclusive))), (exclusive, needle)


#: Each JSON value that is not a string, where a skip rule id belongs (v0.9.0 P04-B/C-R5-A4). A list or an object reached the rule
#: lookup's dictionary membership and raised TypeError, which the gate's policy-error path never saw.
NOT_A_RULE_ID = (["windows-mechanics"], {"id": "windows-mechanics"}, 7, None)


def test_a_rule_id_that_is_not_a_string_is_a_policy_problem_never_a_crash():
    for malformed in NOT_A_RULE_ID:
        listed = {"darwin": {"rules": ["windows-mechanics", malformed]}}
        assert model.platform_exclusion_problems(_platform_policy(listed)) == [
            f"coverage.platform_exclusive.darwin.rules: {malformed!r} is not a skip rule id string"], malformed
        mapped = {"win32": {"nodes": {MAC_NODE: malformed}}}
        assert model.platform_exclusion_problems(_platform_policy(mapped)) == [
            f"coverage.platform_exclusive.win32.nodes: {MAC_NODE} names {malformed!r}, which is not a skip rule id string"], malformed


def test_the_gate_refuses_a_rule_id_that_is_not_a_string_as_a_policy_error(tmp_path):
    verify = load_gate("act_verify_coverage_rule_id_type")
    _, policy = _real()
    policy["coverage"]["platform_exclusive"]["darwin"]["rules"].append(["windows-cmd-shell"])
    first = next(iter(policy["coverage"]["platform_exclusive"]["win32"]["nodes"]))
    policy["coverage"]["platform_exclusive"]["win32"]["nodes"][first] = {"id": "posix-venv-interpreter-links"}
    target = tmp_path / "verification.json"
    target.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(verify.PolicyError) as refused:
        verify.load_policy(target)
    assert "darwin.rules: ['windows-cmd-shell'] is not a skip rule id string" in str(refused.value)
    assert f"win32.nodes: {first} names {{'id': 'posix-venv-interpreter-links'}}, which is not a skip rule id string" in str(refused.value)


def test_the_gate_refuses_a_policy_whose_exclusions_are_unsound(tmp_path):
    verify = load_gate("act_verify_coverage_policy")
    _, policy = _real()
    target = tmp_path / "verification.json"
    target.write_text(json.dumps(policy), encoding="utf-8")
    assert verify.load_policy(target)["coverage"]["platform_exclusive"] == policy["coverage"]["platform_exclusive"], "the control"
    policy["coverage"]["platform_exclusive"]["darwin"]["rules"].append("m4b-continuous-darwin-build-deferr")
    target.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(verify.PolicyError, match="is no darwin skip rule"):
        verify.load_policy(target)


#: The darwin skip rules the real policy declares platform-exclusive. Each names exact node ids, and its own text says the mechanism is
#: Windows' and (where one exists) where its macOS counterpart is tested natively. The last two are owner-approved macOS scope: D11b
#: (v0.9.0 P04-F21; no counterpart, ACT72-076 still open) and D11c (P04-F26; the macOS Converter is seeking-only for v0.9.0).
DARWIN_EXCLUSIVE = {"windows-process-and-job-mechanics", "windows-filesystem-mechanics", "windows-launch-layout", "windows-design-shell",
                    "below-the-aqua-minimum", "windows-gate-harness", "windows-engine-stand-ins-and-named-mutex", "local-engine-windows-only",
                    "windows-cmd-shell", "windows-dialog-containment", "work-area-recovery-windows-only",
                    "m4b-continuous-darwin-build-deferred"}
#: The seven features whose mapped evidence holds continuous-route proofs.
CONTINUOUS_FEATURES = {f"ACT.CONVERTER.{name}" for name in ("CORRUPT", "PRIMING", "SAFE-PUBLISH", "CANCEL", "PAUSE", "RETRY", "SCALING")}
#: What Revision 49 skipped with them although it never starts that route: required on macOS since P04-F26.
SEEKING_RETAINED = {f"tests/media/test_m4b_continuous.py::{name}" for name in (
    "test_a_rate_lame_does_not_take_keeps_the_seeking_route",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[overlap]",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[gap]")}
VENV_HEALTH_MACOS = "tests/runtime/test_venv_recovery.py::test_the_macos_interpreter_must_be_uv_s_link_to_this_copy_s_own_python"


def test_the_real_policy_declares_only_platform_exclusive_evidence_and_keeps_the_rest_owed():
    coverage, policy = _real()
    assert model.platform_exclusion_problems(policy) == []
    declared = policy["coverage"]["platform_exclusive"]
    assert set(declared["darwin"]["rules"]) == DARWIN_EXCLUSIVE and set(declared["darwin"]) == {"rules"}
    assert declared["win32"] == {"nodes": {f"{VENV_HEALTH_MACOS}[{case}]": "posix-venv-interpreter-links"
                                           for case in ("dangling", "link-elsewhere", "linked-bin", "plain-file", "uv-link")}}
    # D11c (P04-F26): exactly the proofs of the continuous route, which macOS does not offer in v0.9.0. The seeking checks beside them
    # are no part of it: they stay applicable and owed on macOS.
    darwin = {rule["id"]: rule for rule in policy["skip_policy"]["darwin"]}
    mac = model.platform_exclusions(policy, "darwin")
    deferred = set(darwin["m4b-continuous-darwin-build-deferred"]["nodeids"])
    mapped = {item["test"] for feature in coverage["features"] for item in model.routine_of(feature) if item["kind"] == "behavior"}
    assert len(deferred) == 14 and deferred <= set(mac["tests"]) and len(deferred & mapped) == 13
    assert SEEKING_RETAINED <= mapped and not SEEKING_RETAINED & set(mac["tests"]), "the seeking checks stay owed on macOS"
    not_applicable = {key for key, entry in policy["acceptance"]["darwin_map"].items() if entry["class"] == "not-applicable"}
    assert set(mac["scenarios"]) == not_applicable and len(not_applicable) == 7
    win = model.platform_exclusions(policy, "win32")
    assert win["scenarios"] == {} and not (deferred | SEEKING_RETAINED) & set(win["tests"]), "Windows owes every journey and all 17 proofs"


def test_the_macos_scope_can_satisfy_every_required_feature_and_still_owes_the_seeking_evidence():
    """v0.9.0 P04-F26, the real policy and inventory through the real evaluator, synthetic outcomes only: with everything applicable on
    macOS passing and nothing else, all 267 required features are satisfied, none by having nothing to do. Windows gets no such credit,
    and losing one retained seeking check, or any other applicable item of the seven Converter features, is still noticed on macOS."""
    coverage, policy = _real()
    registry = {key: {} for key in policy["acceptance"]["darwin_map"]}
    routine = {feature["id"]: model.routine_of(feature) for feature in coverage["features"] if feature["release_required"]}
    assert len(coverage["features"]) == 270 and len(routine) == 267
    mac = model.platform_exclusions(policy, "darwin")
    tests = {item["test"] for items in routine.values() for item in items if item["kind"] == "behavior"} - set(mac["tests"])
    journeys = {item["scenario"] for items in routine.values() for item in items if item["kind"] != "behavior"} - set(mac["scenarios"])

    def unsatisfied(platform: str, missing: str | None = None) -> set[str]:
        result = model.evaluate(coverage, scenarios=registry, passed_tests=tests - {missing}, passed_scenarios=journeys - {missing},
                                exclusions=model.platform_exclusions(policy, platform))
        assert result.required == 267 and result.platform_inapplicable == []
        return set(result.unsatisfied)

    assert unsatisfied("darwin") == set(), "267 of 267 on applicable evidence"
    assert CONTINUOUS_FEATURES <= unsatisfied("win32"), "Windows still owes the continuous route's proofs"
    for feature in sorted(CONTINUOUS_FEATURES):
        applicable = {item.get("test") or item["scenario"] for item in routine[feature]} & (tests | journeys)
        assert len(applicable) >= 4, (feature, applicable)
        for item in sorted(applicable):
            assert feature in unsatisfied("darwin", item), (feature, item)
    assert SEEKING_RETAINED <= tests
