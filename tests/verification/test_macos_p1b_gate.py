"""v0.8.x P1B -- the darwin gate cannot report a false PASS (plan section 14.3, MAC-027, MAC-045).

Pure tests of the policy and the judgement, on every platform: the real ``verification.json`` maps every acceptance
scenario exactly once on macOS and its skip policies are exact; and negative controls show that an unmapped scenario,
a malformed entry, a counterpart that passed without evidence, an automated counterpart that waits on an owner's signed
record (no longer allowed since the owner's P1B closeout instruction of 2026-11-15), a required scenario not yet
runnable, an unknown skip reason and a skip count over its limit each keep the darwin stage from passing. The pictures and
the dialog contract are in test_macos_p1b_closeout_gate.py. Windows' judgement and its policy are untouched.
"""

from __future__ import annotations

import json
import re
import sys

import pytest

from gate_locator import GATE_DIR, REPO_ROOT, load_gate

sys.path.insert(0, str(GATE_DIR))
from helpers import acceptance_report as ar  # noqa: E402
from helpers import inventory, pytest_reports  # noqa: E402

sys.path.remove(str(GATE_DIR))

POLICY = json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))
ACCEPTANCE = POLICY["acceptance"]
REQUIRED, OPTIONAL = ACCEPTANCE["required_scenarios"], ACCEPTANCE["optional_scenarios"]
SHA = "a" * 40


# --------------------------------------------------------------------------- #
#  The real policy
# --------------------------------------------------------------------------- #
def test_the_real_darwin_map_maps_every_scenario_exactly_once():
    assert ar.darwin_map_problems(ACCEPTANCE["darwin_map"], REQUIRED, OPTIONAL) == []
    assert len(REQUIRED) == 55 and OPTIONAL == ["tts.kokoro-local"], "Windows' acceptance set is unchanged"


def test_not_applicable_on_macos_is_only_the_windows_input_harness_and_the_one_installation_path_exception():
    na = {sid: entry["reason_id"] for sid, entry in ACCEPTANCE["darwin_map"].items() if entry["class"] == "not-applicable"}
    harness = sorted(["control.real-click-reaches-the-target", "control.lost-foreground-blocks-input",
                      "control.covered-target-is-refused", "control.partly-hidden-window-is-not-pictured",
                      "control.other-desktop-is-blocked", "control.dead-input-path-blocks"])
    assert sorted(sid for sid, reason in na.items() if reason == "windows-input-harness") == harness
    # P5-G (owner exception, 2026-11-18): exactly one more, with its own reason id, keeping the macos-installation check
    # (formerly the fresh-macos procedure, retired in v0.9.0 P01-A).
    assert {sid: reason for sid, reason in na.items() if reason != "windows-input-harness"} == {
        "setup.first-run-refuses-a-folder-too-deep": "windows-only-installation-path-limit"}
    assert ACCEPTANCE["darwin_map"]["setup.first-run-refuses-a-folder-too-deep"]["qualification"] == "macos-installation"


def test_the_five_tools_shutdown_and_behaviour_controls_are_automated_now():
    darwin = ACCEPTANCE["darwin_map"]
    now = {sid for sid, entry in darwin.items() if entry["class"] == "automated" and not entry.get("pending_phase")}
    for prefix in ("mp3.", "converter.", "maker.", "metadata.", "cover.", "control.disabled", "control.second-run",
                   "control.forced-landing", "control.act-", "control.unmapped"):
        assert any(sid.startswith(prefix) for sid in now), prefix
    assert {sid for sid in REQUIRED if sid.startswith("shutdown.") and "tts" not in sid} <= now
    assert _tts_and_pending_problems(darwin) == []


def _tts_and_pending_problems(darwin):
    """TTS and TTS-shutdown scenarios completed (P2 and later): automated, not manual, not pending, with full evidence. What is
    nothing is pending any more (P5-E and P5-F-R1 made the last two setup.* counterparts automated, and P5-G mapped
    setup.first-run-refuses-a-folder-too-deep NOT APPLICABLE ON MACOS under its own reviewed reason)."""
    problems = []
    for sid, entry in darwin.items():
        if sid.startswith(("tts.", "shutdown.tts-")):
            if entry.get("class") != "automated" or entry.get("manual") or entry.get("pending_phase"):
                problems.append(f"{sid}: a completed TTS scenario must be automated, non-manual and not pending")
            elif not {"journey-checks", "real-screenshots", "dialog-contract"} <= set(entry.get("evidence") or []):
                problems.append(f"{sid}: lacks the required evidence classes")
    pending = {sid: entry["pending_phase"] for sid, entry in darwin.items() if entry.get("pending_phase")}
    expected = {}
    if pending != expected:
        problems.append(f"pending set is {pending}, expected {expected}")
    return problems


def test_a_wrong_reclassification_of_a_tts_or_setup_scenario_is_caught():
    import copy
    real = ACCEPTANCE["darwin_map"]
    assert _tts_and_pending_problems(real) == []
    for sid, change in (("tts.pdf-without-text", {"pending_phase": "P2"}),
                        ("shutdown.tts-close-during-work", {"manual": True}),
                        ("tts.cancel-during-narration", {"evidence": ["journey-checks"]}),
                        ("setup.clear-downloaded-data", {"pending_phase": "P5"}),
                        ("setup.first-run-refuses-a-folder-too-deep", {"pending_phase": "P5"}),
                        ("setup.first-run-choices-and-cancel", {"pending_phase": "P5"}),
                        ("setup.first-run-choices-and-cancel", {"pending_phase": "P2"})):
        mutated = copy.deepcopy(real)
        mutated[sid].update(change)
        assert _tts_and_pending_problems(mutated), (sid, change)


def test_every_skip_rule_compiles_and_the_windows_rules_stay_exact():
    for platform, rules in POLICY["skip_policy"].items():
        assert len({rule["id"] for rule in rules}) == len(rules), platform
        for rule in rules:
            re.compile(rule["pattern"])
            assert isinstance(rule["max"], int) and rule["max"] >= 0
    win = {rule["id"]: rule for rule in POLICY["skip_policy"]["win32"]}
    assert win["native-macos-only"]["max"] == 39, "the Aqua rule Windows had is unchanged"
    assert re.fullmatch(win["native-macos-p1b"]["pattern"],
                        "native macOS only (P1B): Aqua Tk 9 shell, POSIX containment and macOS filesystem checks")
    assert not re.search(win["native-macos-p1b"]["pattern"], "native macOS only (P1B): something else")


#: v0.8.1 Checkpoint F1: each Windows rule for a macOS-only reason is exact, counted, explained, and cannot be stretched to
#: cover a reason nobody reviewed. The ceilings are the counts measured on the failed Full gate and after the F1 gating.
F1_WINDOWS_RULES = {
    "native-macos-aqua-native-size": (16, "compares with the native Aqua button"),
    "native-macos-p1b-aqua-geometry": (48, "Aqua geometry regression: native macOS metrics only"),
    "native-macos-p5h-assembly": (18, "containment is the Mac's"),
    "native-macos-p5h-kx1-drill": (6, "the KX-1 drill and its kernel start times are macOS's"),
    "native-macos-p5i-posix-containment": (137, "POSIX containment is the Mac's"),
    "native-macos-p5-first-run-adapter": (2, "the launcher loads the macOS adapter on the app's base Python"),
    "macos-pinned-archives-not-downloaded": (2, "the pinned archive has not been downloaded here"),
    "posix-process-id-probe": (1, "POSIX process-id probe: on Windows os.kill(pid, 0) ends the process"),
    "posix-fcntl-simulation": (8, "this macOS simulation imports fcntl, which only POSIX has"),
}


def test_the_windows_rules_for_macos_only_tests_are_exact_counted_and_explained():
    win = {rule["id"]: rule for rule in POLICY["skip_policy"]["win32"]}
    for rule_id, (ceiling, reason) in F1_WINDOWS_RULES.items():
        rule = win[rule_id]
        assert rule["max"] == ceiling, rule_id
        assert len(rule.get("why", "")) > 120, f"{rule_id} must say why it is not applicable and where it runs"
        assert re.search(rule["pattern"], reason), rule_id
        assert rule["pattern"].startswith("^") and rule["pattern"].rstrip(")").endswith("$"), f"{rule_id} must be anchored"
        for wide in ("a reason nobody reviewed", "macOS", "native macOS only", "skipped", "POSIX", "Mac", ""):
            assert not re.search(rule["pattern"], wide), (rule_id, wide)
    assert win["posix-synthesis-worker-retirement-p5d"]["max"] == 44
    assert win["native-macos-only"]["max"] == 39


def test_an_unreviewed_macos_skip_and_one_over_a_new_ceiling_still_fail_on_windows():
    windows = POLICY["skip_policy"]["win32"]
    problems, _ = pytest_reports.skip_policy_problems(
        [{"id": "t::new_mac_test", "reason": "native macOS only: a reason a person has not reviewed"}], [], windows)
    assert problems and problems[0].startswith("unexpected skip")
    for rule_id, (ceiling, reason) in F1_WINDOWS_RULES.items():
        over = [{"id": f"t::{index}", "reason": reason} for index in range(ceiling + 1)]
        problems, _ = pytest_reports.skip_policy_problems(over, [], windows)
        assert any("more than" in problem and rule_id in problem for problem in problems), rule_id
        problems, tally = pytest_reports.skip_policy_problems(over[:ceiling], [], windows)
        assert problems == [] and tally == {rule_id: ceiling}, rule_id


#: v0.8.1 review R2: the isolation guard's real-link test has its own skip reason and rule (ceiling 1), apart from the
#: generic no-symlink-privilege rule (ceiling 17) that it used to be counted against.
ISOLATION_LINK_REASON = (
    "Windows refused to create a real symbolic link in the bundled-Python cache (WinError 1314: this account does not "
    "hold the symbolic-link privilege), so the isolation guard link control cannot be exercised here")


def test_the_isolation_guards_link_skip_has_its_own_exact_rule_and_the_generic_one_is_unchanged():
    windows = POLICY["skip_policy"]["win32"]
    rules = {rule["id"]: rule for rule in windows}
    own, generic = rules["windows-isolation-guard-symlink-privilege-not-held"], rules["no-symlink-privilege"]
    assert own["max"] == 1 and len(own["why"]) > 120 and generic["max"] == 17, "the old allowance is preserved"
    assert re.search(own["pattern"], ISOLATION_LINK_REASON) and not re.search(generic["pattern"], ISOLATION_LINK_REASON)
    for other in rules.values():
        if other is not own:
            assert not re.search(other["pattern"], ISOLATION_LINK_REASON), other["id"]
    for wide in ("", "Windows refused to create a real symbolic link", "this account cannot create symbolic links"):
        assert not re.search(own["pattern"], wide), wide
    # Exactly one such skip passes, a second is over the ceiling, and the generic rule still stops at its own 17.
    one = [{"id": "t::link", "reason": ISOLATION_LINK_REASON}]
    problems, tally = pytest_reports.skip_policy_problems(one, [], windows)
    assert problems == [] and tally == {own["id"]: 1}
    problems, _ = pytest_reports.skip_policy_problems(one + [{"id": "t::link2", "reason": ISOLATION_LINK_REASON}], [], windows)
    assert any("more than" in problem and own["id"] in problem for problem in problems)
    generic_reason = "this account cannot create symbolic links"
    seventeen = [{"id": f"t::{n}", "reason": generic_reason} for n in range(17)]
    problems, tally = pytest_reports.skip_policy_problems(seventeen + one, [], windows)
    assert problems == [] and tally == {generic["id"]: 17, own["id"]: 1}, "the two allowances do not share a count"
    problems, _ = pytest_reports.skip_policy_problems(seventeen + [{"id": "t::18", "reason": generic_reason}], [], windows)
    assert any("more than" in problem and generic["id"] in problem for problem in problems)
    problems, _ = pytest_reports.skip_policy_problems(
        [{"id": "t::x", "reason": "Windows refused to create a real symbolic link somewhere else entirely"}], [], windows)
    assert problems and problems[0].startswith("unexpected skip")


#: v0.8.2 skip-policy reconciliation: a clean Windows clone has files/dev-work/ (tracked gate and feature-map trees) but no
#: local test copies, so test_dev_work_isolation's dev-work case skips with exactly this reason. macOS already excused it.
DEV_WORK_REASON = "files/dev-work/ currently holds no colliding test basename"
RUNTIME_DATA_REASON = "files/runtime-data/ currently holds no colliding test basename"
#: Qwen3's absence reason (the engine was removed in v0.9.0 P01-C): no platform excuses it any more.
QWEN3_REASON = "no Qwen3 environment or Base model on this machine"
#: test_engine_env.py's module skip (v0.8.2 Phase 5A; rebuilt on OmniVoice in v0.9.0 P01-C).
ENGINE_ENV_REASON = ("these tests build Windows-shaped stand-ins of an .venv-engines environment and of the managed "
                     "CPython (Scripts/python.exe)")
GUARD_REASON = "the guard is a Windows named mutex"


def test_windows_excuses_only_the_dev_work_local_fixture_absence_and_nothing_wider():
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rules = {rule["id"]: rule for rule in windows}
    own, generic = rules["windows-dev-work-local-fixture-absent"], rules["local-fixture-absent"]
    assert own["max"] == 1 and len(own["why"]) > 120 and own["pattern"].startswith("^") and own["pattern"].endswith("$")
    assert generic["max"] == 6 and not re.search(generic["pattern"], DEV_WORK_REASON), "the generic rule is unchanged"
    assert re.search(generic["pattern"], RUNTIME_DATA_REASON), "the sibling workspace stays with the generic rule"
    assert not re.search(own["pattern"], RUNTIME_DATA_REASON)
    # The exact expected skip is accepted, counted once, and a second is over the ceiling.
    one =[{"id": "test_dev_work_isolation.py::test_the_hazard_is_real_where_the_workspace_exists[dev-work]",
            "reason": DEV_WORK_REASON}]
    problems, tally = pytest_reports.skip_policy_problems(one, [], windows)
    assert problems == [] and tally == {own["id"]: 1}
    problems, _ = pytest_reports.skip_policy_problems(one + [{"id": "t::two", "reason": DEV_WORK_REASON}], [], windows)
    assert any("more than" in problem and own["id"] in problem for problem in problems)
    # Nothing near it is excused: the sibling workspace, a loose or prefixed reason, the Qwen3 absence, an unrelated reason.
    for other in (QWEN3_REASON, "files/dev-work/ currently holds no colliding test basename.",
                  "x files/dev-work/ currently holds no colliding test basename", "files/dev-work/ is local-only and not present here",
                  "files/dev-work/", "a reason nobody reviewed", ""):
        problems, _ = pytest_reports.skip_policy_problems([{"id": "t::x", "reason": other}], [], windows)
        assert problems and problems[0].startswith("unexpected skip"), other
    for rule in windows:
        if rule is not own:
            assert not re.search(rule["pattern"], DEV_WORK_REASON), rule["id"]
    # Windows has no Qwen3 allowance, and since v0.9.0 P01-C (Qwen3 removed) neither has macOS.
    assert not any(re.search(rule["pattern"], QWEN3_REASON) for rule in windows)
    assert not any(re.search(rule["pattern"], QWEN3_REASON) for rule in darwin)
    darwin_rules = {rule["id"]: rule for rule in darwin}
    assert "qwen3-windows-only" not in darwin_rules
    # test_engine_env.py's 32 module skips plus test_runtime_support.py's two named-mutex tests (v0.9.0 P01-C: the
    # eight Qwen3 reasons went with that engine; the rule was qwen3-windows-only, 27; v0.9.0 P02-C: the set-aside
    # tests left and the engine ownership-record tests joined, 21 -> 34).
    stand_ins = darwin_rules["windows-engine-stand-ins-and-named-mutex"]
    assert stand_ins["max"] == 34 and re.search(stand_ins["pattern"], ENGINE_ENV_REASON)
    assert re.search(stand_ins["pattern"], GUARD_REASON)
    # Revision 51: 8, the whole partition's. v0.9.0 P04-F5 (D-90-6, owner-approved): 7, the one test that read the sealed
    # e12e run from this checkout's outputs was retired, and no rule on either platform excuses its reason any more.
    fixtures = darwin_rules["local-fixture-absent"]
    assert fixtures["max"] == 7 == len(fixtures["nodeids"]) and re.search(fixtures["pattern"], DEV_WORK_REASON)
    assert not any("sealed_historical_run" in node for node in fixtures["nodeids"])
    retired = "the sealed e12e run is not in this checkout's outputs"
    assert not any(re.search(rule["pattern"], retired) for rule in windows + darwin)
    assert "windows-dev-work-local-fixture-absent" not in darwin_rules


#: v0.8.2 Phase 9 (finding 9A-03, owner-approved exact scope): the nine Windows-native tests of the dialog-containment
#: module, which now collects on macOS. Its two portable checks run there and are not excused.
DIALOG_CONTAINMENT_SKIP_REASON = "Windows integrity levels"
DIALOG_CONTAINMENT_SKIP_IDS = {
    f"tests/verification/test_dialog_containment.py::{name}"
    for name in (
        "test_a_process_started_low_is_low_and_this_one_is_not",
        "test_the_preflight_finds_every_dialog_history_key_refused",
        "test_the_same_probe_at_this_processs_level_is_granted_so_the_check_can_tell",
        "test_the_preflight_refuses_when_the_child_is_not_low",
        "test_require_low_refuses_a_process_above_low",
        "test_a_low_process_writes_its_labelled_scratch_and_nothing_beside_it",
        "test_the_session_refuses_a_file_dialog_before_any_input_unless_contained",
        "test_the_runner_refuses_every_scenario_when_containment_is_unavailable",
        "test_the_oracle_sees_values_that_name_the_needle",
    )
}
DIALOG_CONTAINMENT_PORTABLE_IDS = {
    "tests/verification/test_dialog_containment.py::test_history_added_sees_new_and_changed_entries_and_not_the_owner_pushing_old_ones_out",
    "tests/verification/test_dialog_containment.py::test_nothing_in_containment_can_write_the_registry",
}


def test_dialog_containment_skips_require_the_exact_node_and_reason_on_darwin():
    darwin = POLICY["skip_policy"]["darwin"]
    windows = POLICY["skip_policy"]["win32"]
    rule_id = "windows-dialog-containment"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None
    assert not any(item["id"] == rule_id for item in windows)
    assert rule["max"] == len(DIALOG_CONTAINMENT_SKIP_IDS) == 9
    assert sorted(rule["nodeids"]) == sorted(DIALOG_CONTAINMENT_SKIP_IDS)
    assert not DIALOG_CONTAINMENT_SKIP_IDS & DIALOG_CONTAINMENT_PORTABLE_IDS
    assert [item["id"] for item in darwin if re.search(item["pattern"], DIALOG_CONTAINMENT_SKIP_REASON)] == [rule_id]

    expected = [{"id": nodeid, "reason": DIALOG_CONTAINMENT_SKIP_REASON} for nodeid in sorted(DIALOG_CONTAINMENT_SKIP_IDS)]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 9})
    assert len(pytest_reports.skip_policy_problems(expected, [], windows)[0]) == 9
    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]

    wrong = [{"id": nodeid, "reason": DIALOG_CONTAINMENT_SKIP_REASON} for nodeid in sorted(DIALOG_CONTAINMENT_PORTABLE_IDS)]
    wrong += [
        {"id": "tests/verification/test_other.py::" + expected[0]["id"].split("::")[1], "reason": DIALOG_CONTAINMENT_SKIP_REASON},
        {"id": expected[0]["id"] + "[extra]", "reason": DIALOG_CONTAINMENT_SKIP_REASON},
        {"id": expected[0]["id"], "reason": DIALOG_CONTAINMENT_SKIP_REASON + " (unreviewed)"},
        {"id": expected[0]["id"], "reason": "Windows integrity"},
        {"id": expected[0]["id"], "reason": "the fresh-windows qualification is Windows-only"},  # a retired rule's reason
    ]
    for skip in wrong:
        problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


def test_the_dialog_containment_module_marks_exactly_the_excused_tests_windows_only():
    """The rule and the module agree: every excused node carries the Windows-only mark, and the portable ones do not."""
    import ast

    tree = ast.parse((REPO_ROOT / "tests" / "verification" / "test_dialog_containment.py").read_text(encoding="utf-8"))
    marked, unmarked = set(), set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            names = {d.id for d in node.decorator_list if isinstance(d, ast.Name)}
            (marked if "windows_only" in names else unmarked).add(f"tests/verification/test_dialog_containment.py::{node.name}")
    assert marked == DIALOG_CONTAINMENT_SKIP_IDS
    assert unmarked == DIALOG_CONTAINMENT_PORTABLE_IDS
    assert not any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
                   for node in tree.body), "a module-wide mark would skip the portable checks too"


#: (Qwen3's installer's partial-download test was the second node until v0.9.0 P01-C removed that engine.)
WORK_AREA_SKIP_IDS = (
    "tests/runtime/test_uv_provisioning.py::test_only_the_scratch_of_a_provably_gone_operation_is_cleared",
)
WORK_AREA_SKIP_REASON = "a process's creation time is read on Windows only (work_area)"


def test_work_area_skips_require_the_exact_node_and_reason_on_darwin():
    darwin = POLICY["skip_policy"]["darwin"]
    windows = POLICY["skip_policy"]["win32"]
    rule_id = "work-area-process-creation-time-windows-only"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None
    assert rule["max"] == 1 and sorted(rule["nodeids"]) == sorted(WORK_AREA_SKIP_IDS)
    assert rule["pattern"] == r"\Aa process's creation time is read on Windows only \(work_area\)\Z"
    assert not any(item["id"] == rule_id for item in windows)

    expected = [{"id": node, "reason": WORK_AREA_SKIP_REASON} for node in WORK_AREA_SKIP_IDS]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 1})
    for event in expected:
        assert pytest_reports.skip_policy_problems([event], [], darwin) == ([], {rule_id: 1})

    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]
    problems, tally = pytest_reports.skip_policy_problems(expected, [], windows)
    assert len(problems) == 1 and all(problem.startswith("unexpected skip:") for problem in problems)
    assert tally == {}

    for event in expected:
        node = event["id"]
        wrong = (
            dict(event, id="tests/media/test_unrelated.py::" + node.split("::")[1]),
            dict(event, id=node + "[extra]"),
            dict(event, reason=WORK_AREA_SKIP_REASON + "."),
        )
        for skip in wrong:
            problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
            assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


#: The 14 real-media proofs that need the continuous route's qualified build, deferred on macOS beyond v0.9.0 by the owner
#: (v0.9.0 P04-F26: macOS is seeking-only). Revision 49's 17 held three more, which never start that route and now run there.
M4B_DEFERRED_IDS = tuple(f"tests/media/test_m4b_continuous.py::{name}" for name in (
    "test_a_book_whose_audio_is_damaged_fails_on_the_continuous_route_without_publishing",
    "test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[decoder]",
    "test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[encoder]",
    "test_an_occupied_destination_fails_the_book_and_foreign_files_are_left_alone",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[mono22k]",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[noelst]",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[s48k]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[preserve]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[replace]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[strip]",
    "test_cancel_during_a_late_chapter_reaps_both_processes_and_keeps_the_finished_book",
    "test_pause_between_chapters_then_resume_gives_the_same_bytes",
    "test_the_packet_scan_proves_a_real_book_and_its_total",
    "test_two_copies_of_one_book_get_numbered_folders_on_the_continuous_route",
))
#: The three that stay required on macOS: a skip of one, even with the deferral's own words, is refused.
M4B_RETAINED_IDS = tuple(f"tests/media/test_m4b_continuous.py::{name}" for name in (
    "test_a_rate_lame_does_not_take_keeps_the_seeking_route",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[gap]",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[overlap]",
))
M4B_DEFERRED_REASON = "macOS continuous-route FFmpeg build qualification is deferred beyond v0.9.0"


def test_the_m4b_continuous_deferral_excuses_exactly_its_14_nodes_once_each_on_darwin_only():
    """Exact node IDs, one reason, at most 14 events, Darwin only. An unrelated node, an extra parameter variant, an altered
    reason, a fifteenth event, a retained seeking check and the same events under the Windows policy are all refused."""
    darwin, windows = POLICY["skip_policy"]["darwin"], POLICY["skip_policy"]["win32"]
    rule_id = "m4b-continuous-darwin-build-deferred"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None and len(M4B_DEFERRED_IDS) == 14 == len(set(M4B_DEFERRED_IDS))
    assert rule["max"] == 14 and sorted(rule["nodeids"]) == sorted(M4B_DEFERRED_IDS)
    assert rule["pattern"] == r"\AmacOS continuous\-route FFmpeg build qualification is deferred beyond v0\.9\.0\Z"
    assert not any(item["id"] == rule_id for item in windows)
    assert not any(re.search(item["pattern"], M4B_DEFERRED_REASON) for item in windows)
    module = (REPO_ROOT / "tests" / "media" / "test_m4b_continuous.py").read_text(encoding="utf-8")
    assert f'DEFERRED_DARWIN_REASON = "{M4B_DEFERRED_REASON}"' in module, "the reason is the test's own words"

    expected = [{"id": node, "reason": M4B_DEFERRED_REASON} for node in M4B_DEFERRED_IDS]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 14})
    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than the 14" in problems[0], problems
    problems, tally = pytest_reports.skip_policy_problems(expected, [], windows)
    assert len(problems) == 14 and all(problem.startswith("unexpected skip:") for problem in problems) and tally == {}
    for node in M4B_RETAINED_IDS:
        problems, tally = pytest_reports.skip_policy_problems([{"id": node, "reason": M4B_DEFERRED_REASON}], [], darwin)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, node
    for event in expected:
        node = event["id"]
        base = node.split("[")[0]
        wrong = (
            dict(event, id="tests/features/m4b_converter/test_m4b_metadata.py::" + node.split("::")[1]),
            dict(event, id=base + "[extra]"),
            dict(event, id=base + "[shape-from-a-new-parameter]" if "[" in node else node + "[variant]"),
            dict(event, reason=M4B_DEFERRED_REASON + "."),
            dict(event, reason="this machine's FFmpeg is not a qualified build"),
        )
        for skip in wrong:
            problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
            assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


def test_the_m4b_deferral_rule_and_module_agree_on_the_tests_that_need_the_qualified_build():
    """Every deferred node is a test that takes the books fixture (the one place the qualified build is required), and
    every such test is deferred: no portable timeline, fallback, publication or safety test is excused. The retained seeking
    checks take seeking_books, which asks for FFmpeg and never for the qualified build."""
    import ast

    tree = ast.parse((REPO_ROOT / "tests" / "media" / "test_m4b_continuous.py").read_text(encoding="utf-8"))
    def taking(fixture: str) -> set[str]:
        return {node.name for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
                and fixture in [arg.arg for arg in node.args.args]}

    assert taking("books") == {node.split("::")[1].split("[")[0] for node in M4B_DEFERRED_IDS}
    assert taking("seeking_books") == {node.split("::")[1].split("[")[0] for node in M4B_RETAINED_IDS}
    fixture, = (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "seeking_books")
    called = {node.func.id for node in ast.walk(fixture) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert "require_ffmpeg" in called and "require_qualified_build" not in called
    assert not any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
                   for node in tree.body), "a module-wide mark would skip the portable checks too"


#: The reason of the four Windows-only local-engine test bodies (owner-approved darwin rule, v0.8.2 Phase 6). Its second
#: reason, "Chatterbox Turbo is offered on Windows only" (test_chatterbox_env.py's depth test), left with that engine and
#: its tests in v0.9.0 P01-D.
JOB_OBJECT_REASON = "the Windows worker route: a Job Object of its own"
RETIRED_CHATTERBOX_REASON = "Chatterbox Turbo is offered on Windows only"


def test_the_local_engine_windows_only_rule_excuses_exactly_its_one_reason_up_to_four_on_darwin_only():
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rule = {r["id"]: r for r in darwin}["local-engine-windows-only"]
    assert rule["max"] == 4 and rule["pattern"].startswith("^") and rule["pattern"].endswith("$")
    # The reason is the tests' own words, not a paraphrase.
    worker = (REPO_ROOT / "tests" / "features" / "tts" / "test_local_engine_worker.py").read_text(encoding="utf-8")
    assert f'reason="{JOB_OBJECT_REASON}"' in worker
    # Revision 51: the rule names its node ids -- since v0.9.0 P01-D the four worker tests only (the depth test went).
    assert len(rule["nodeids"]) == 4
    assert all(node.startswith("tests/features/tts/test_local_engine_worker.py::") for node in rule["nodeids"])
    four = [{"id": node, "reason": JOB_OBJECT_REASON} for node in rule["nodeids"]]
    problems, tally = pytest_reports.skip_policy_problems(four, [], darwin)
    assert problems == [] and tally == {"local-engine-windows-only": 4}
    problems, _ = pytest_reports.skip_policy_problems(four + four[:1], [], darwin)
    assert any("more than" in p and "local-engine-windows-only" in p for p in problems), "a fifth is over the ceiling"
    problems, _ = pytest_reports.skip_policy_problems([{"id": "t::five", "reason": JOB_OBJECT_REASON}], [], darwin)
    assert problems and problems[0].startswith("unexpected skip"), "its reason on another node is not excused"
    for other in (JOB_OBJECT_REASON + ".", RETIRED_CHATTERBOX_REASON, "the Windows worker route",
                  "Chatterbox Turbo is offered on Windows", "Kokoro is offered on Windows only", ""):
        problems, _ = pytest_reports.skip_policy_problems([{"id": "t::x", "reason": other}], [], darwin)
        assert problems and problems[0].startswith("unexpected skip"), other
    # the retired reason is excused nowhere any more, on its old node included
    problems, _ = pytest_reports.skip_policy_problems(
        [{"id": "tests/runtime/test_chatterbox_env.py::test_x", "reason": RETIRED_CHATTERBOX_REASON}], [], darwin)
    assert problems and problems[0].startswith("unexpected skip")
    # Windows runs these bodies; it excuses neither reason.
    for reason in (JOB_OBJECT_REASON, RETIRED_CHATTERBOX_REASON):
        assert not any(re.search(r["pattern"], reason) for r in windows), reason


def test_the_darwin_and_windows_scenario_sets_are_frozen():
    """v0.9.0 P01-A retired fresh-windows, optional-engines and the fresh-macos procedure; what stays is frozen here."""
    verify = load_gate("act_verify_p1b_gate")

    assert verify.SCENARIO_NAMES == ("m4b-scaling", "edge-low-memory", "close-during-work")  # the last: D-90-1-R1
    assert set(POLICY["darwin_scenarios"]) == set(verify.DARWIN_SCENARIO_NAMES) == {
        "macos-native-dialogs", "macos-visual", "macos-kx10", "macos-close-during-work"}
    assert all((GATE_DIR / entry["runner"]).is_file() for entry in POLICY["darwin_scenarios"].values())


def test_every_feature_has_exactly_one_macos_standing_derived_from_the_census():
    """MAC-027: coverage.json's macOS block covers every feature once, with a reviewed class; none is left to review."""
    coverage = json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8"))
    block = coverage["macos"]
    assert re.fullmatch(r"[0-9a-f]{40}", block["census"]["sha"])
    assert sorted(block["features"]) == sorted(feature["id"] for feature in coverage["features"])
    for feature_id, entry in block["features"].items():
        kind = entry["class"]
        assert kind in ("native", "native-with-failures", "pending", "not-applicable"), (feature_id, kind)
        assert entry.get("why"), feature_id
        if kind == "native":
            assert entry["tests"].get("pass", 0) > 0 and not entry["tests"].get("fail"), feature_id
        if kind == "native-with-failures":
            assert entry.get("failing"), feature_id
        if kind == "pending":
            assert re.fullmatch(r"P[2-7][A-Ca-c]?(/P[2-7][A-Ca-c]?)*", entry.get("phase", "")), feature_id


CENSUS_CATEGORIES = {"retired-product", "retired-installer-or-migration", "renamed", "parameters-changed", "unresolved",
                     "redefined-by-owner-decision"}


def test_every_census_id_that_no_longer_resolves_is_reconciled_once_and_its_counterpart_exists():
    """v0.9.0 P07-C. The census above is history (frozen v0.8.x failing lists, never edited), but 37 of the ids it lists no longer name
    a collected test: the Qwen3 and Chatterbox layout tests, the pre-uv OmniVoice installer and migration tests, six long-path rows
    and one parametrization that were renumbered or renamed. ``census_reconciliation`` says what became of each, so none is silently
    lost: an id whose test function is gone is in it exactly once (the node-level ids, whose parametrization changed, were established
    against the real collection when it was written), every counterpart it names is still a real test, and a requirement that has no
    counterpart stays an explicit UNRESOLVED entry until someone decides it. v0.9.0 P08-B: the one such requirement (the OmniVoice
    download consent) was decided by the owner (Q2, option A) and is redefined; its entry keeps its original verdict and note."""
    block = json.loads((GATE_DIR / "coverage.json").read_text(encoding="utf-8"))["macos"]
    resolves = inventory.test_resolver(REPO_ROOT)
    failing = {test: [fid for fid, entry in block["features"].items() if test in entry.get("failing", [])]
               for entry in block["features"].values() for test in entry.get("failing", [])}
    entries = block["census_reconciliation"]["entries"]
    ids = [entry["id"] for entry in entries]
    assert len(ids) == len(set(ids)) == 37, "each of the 37 historical identities is reconciled exactly once"
    assert set(ids) <= set(failing), "only ids the census itself listed"
    gone = {test for test in failing if resolves(test)}
    assert gone <= set(ids), f"a census id whose test no longer exists and is not reconciled: {sorted(gone - set(ids))}"
    for entry in entries:
        name = entry["id"]
        assert entry["category"] in CENSUS_CATEGORIES and entry["note"] and entry["ended_in"], name
        assert sorted(entry["features"]) == sorted(failing[name]), name
        assert isinstance(entry["assertion_survives"], (bool, str)), name
        if "[" not in name:
            assert resolves(name) is not None, f"{name} resolves again: its entry is stale"
        for current in entry["current"]:
            assert resolves(current) is None, f"{name}: its counterpart {current} does not exist"
        if entry["assertion_survives"] is True:
            assert entry["current"], f"{name}: an assertion that survives names where"
    unresolved = [entry for entry in entries if entry["category"] == "unresolved"]
    assert all(entry["note"].startswith("UNRESOLVED") for entry in unresolved)
    assert unresolved == [], "no requirement is left undecided: the one that was is redefined below (P08-B, owner decision Q2)"
    redefined = [entry for entry in entries if entry["category"] == "redefined-by-owner-decision"]
    assert [entry["id"] for entry in redefined] == [
        "tests/runtime/test_omnivoice_setup.py::test_the_byte_budget_stops_a_download_larger_than_was_confirmed"]
    (decided,) = redefined
    assert decided["original_category"] == "unresolved" and decided["original_note"].startswith("UNRESOLVED"), \
        "the historical verdict and its note are kept, never rewritten"
    assert "option A" in decided["decision"] and "not an application-enforced cumulative maximum" in decided["decision"]
    assert len(decided["current"]) >= 4 and all(resolves(current) is None for current in decided["current"]), \
        "the decision is held by tests that exist"


# --------------------------------------------------------------------------- #
#  Negative controls: the map
# --------------------------------------------------------------------------- #
def test_an_unmapped_or_misclassified_scenario_is_a_problem():
    darwin = dict(ACCEPTANCE["darwin_map"])
    removed = darwin.pop("mp3.write-id3-then-combine")
    assert any("unmapped" in p for p in ar.darwin_map_problems(darwin, REQUIRED, OPTIONAL))
    darwin["mp3.write-id3-then-combine"] = {"class": "not-applicable", "reason_id": "windows-input-harness"}
    assert any("not applicable on macOS only" in p for p in ar.darwin_map_problems(darwin, REQUIRED, OPTIONAL))
    darwin["mp3.write-id3-then-combine"] = {"class": "skipped"}
    assert any("is not one of" in p for p in ar.darwin_map_problems(darwin, REQUIRED, OPTIONAL))
    darwin["mp3.write-id3-then-combine"] = removed
    assert ar.darwin_map_problems(darwin, REQUIRED, OPTIONAL) == []
    assert ar.darwin_map_problems(None, REQUIRED, OPTIONAL) == ["there is no acceptance.darwin_map"]
    assert ar.darwin_map_problems(None, ["mp3.write-id3-then-combine"], []) == ["there is no acceptance.darwin_map"]
    assert ar.darwin_map_problems(None, [], []) == [], "a policy with no scenarios has nothing to map"


# --------------------------------------------------------------------------- #
#  Negative controls: the judgement
# --------------------------------------------------------------------------- #
def _entry(sid: str, **extra) -> dict:
    return {"id": sid, "status": "PASS", "reason": "", "tool": "mp3-tool", "tier": "journey", "layers": ["native", "media"],
            "checks": [{"name": "a check", "ok": True}], "native_inputs": 4, "sessions": ["app"],
            "fixtures": [{"id": "f", "kind": "generated", "validation": [{"ok": True}]}],
            "outputs": [{"name": "o.mp3", "sha256": "x", "bytes": 10}], "notes": {"exits": []}, **extra}


def _judge(tmp_path, entries, *, wanted=None, signed=(), darwin_map=None, runtime_after=None, report_extra=None,
           returncode=0, required_tools=(), whole_set=False):
    darwin_map = darwin_map or {
        "mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine", "evidence": ["journey-checks"]},
        "tts.edge-replay-direct-file": {"class": "automated", "journey": "tts.edge-replay-direct-file", "pending_phase": "P2"},
        "control.real-click-reaches-the-target": {"class": "not-applicable", "reason_id": "windows-input-harness"},
    }
    required = [sid for sid in darwin_map if sid != "tts.kokoro-local"]
    evidence = tmp_path / "evidence"
    (evidence / "mp3.write-id3-then-combine").mkdir(parents=True)
    (evidence / "mp3.write-id3-then-combine" / "app-actions.jsonl").write_text("{}\n")
    manual = tmp_path / "manual"
    for item in signed:
        (manual / SHA).mkdir(parents=True, exist_ok=True)
        (manual / SHA / f"{item.replace(':', '--')}.json").write_text(json.dumps({"sha": SHA, "signed_by": "owner", "result": "PASS"}))
    report = {"schema_version": 1, "token": "t", "finished": True, "scenarios": entries, "registered": required,
              "runtime_before": {"x": 1}, "runtime_after": runtime_after or {"x": 1}, **(report_extra or {})}
    path = tmp_path / "acceptance.json"
    path.write_text(json.dumps(report))
    return ar.judge_darwin(path, token="t", wanted=wanted or required, required=required, optional=[], evidence_root=evidence,
                           returncode=returncode, ended="exited", darwin_map=darwin_map, manual_evidence=manual, sha=SHA,
                           required_tools=list(required_tools), whole_set=whole_set)


def test_a_required_scenario_pending_its_phase_keeps_the_stage_from_passing(tmp_path):
    judged = _judge(tmp_path, [_entry("mp3.write-id3-then-combine")])
    verdicts = {item["id"]: item["verdict"] for item in judged.scenarios}
    assert verdicts == {"mp3.write-id3-then-combine": "PASS", "tts.edge-replay-direct-file": "NOT RUN",
                        "control.real-click-reaches-the-target": "NOT APPLICABLE"}
    assert judged.status == "NOT RUN"


def test_only_a_complete_map_with_its_evidence_passes(tmp_path):
    darwin_map = {"mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine",
                                                 "evidence": ["journey-checks"]},
                  "control.real-click-reaches-the-target": {"class": "not-applicable", "reason_id": "windows-input-harness"}}
    judged = _judge(tmp_path, [_entry("mp3.write-id3-then-combine")], darwin_map=darwin_map)
    assert judged.status == "PASS", judged.detail
    assert "1 automated PASS" in judged.detail and "1 not applicable" in judged.detail
    labels = {item["id"]: item["requirement"] for item in judged.scenarios}
    assert labels == {"mp3.write-id3-then-combine": "AUTOMATED PASS",
                      "control.real-click-reaches-the-target": "NOT APPLICABLE — JUSTIFIED"}


def test_an_automated_counterpart_may_not_wait_on_an_owner_signature(tmp_path):
    """P1B closeout: no fabricated or real owner signature stands in for an automated check; the map itself is refused."""
    darwin_map = {"mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine",
                                                 "evidence": ["journey-checks"], "manual": ["macos-checklist:native-dialogs"]}}
    judged = _judge(tmp_path, [_entry("mp3.write-id3-then-combine")], signed=["macos-checklist:native-dialogs"], darwin_map=darwin_map)
    assert judged.status == "FAIL" and "may not wait on an owner's signed record" in judged.detail


@pytest.mark.parametrize("damage", ["no checks", "failed check", "worker thread called Tk", "status says N/A"])
def test_a_counterpart_that_passed_without_its_evidence_fails(tmp_path, damage):
    entry = _entry("mp3.write-id3-then-combine")
    if damage == "no checks":
        entry["checks"] = []
    elif damage == "failed check":
        entry["checks"] = [{"name": "x", "ok": False}]
    elif damage == "worker thread called Tk":
        entry["notes"] = {"exits": [{"exit_status": 0, "orphans": [], "windows_after": [], "tk_off_thread": [{"call": "call"}]}]}
    else:
        entry["status"] = "NOT APPLICABLE"
    darwin_map = {"mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine",
                                                 "evidence": ["journey-checks"]}}
    assert _judge(tmp_path, [entry], darwin_map=darwin_map).status == "FAIL"


def test_a_run_that_changed_the_real_runtime_data_fails(tmp_path):
    darwin_map = {"mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine",
                                                 "evidence": ["journey-checks"]}}
    judged = _judge(tmp_path, [_entry("mp3.write-id3-then-combine")], darwin_map=darwin_map, runtime_after={"x": 2})
    assert judged.status == "FAIL"


_ONE = {"mp3.write-id3-then-combine": {"class": "automated", "journey": "mp3.write-id3-then-combine", "evidence": ["journey-checks"]}}


@pytest.mark.parametrize("damage, words", [
    ({"report_extra": {"registered": ["mp3.write-id3-then-combine", "sneaked.in"]}}, "sneaked.in"),
    ({"report_extra": {"token": "an-old-run"}}, "copied or stale"),
    ({"returncode": 1}, "disagree"),
    ({"report_extra": {"unknown": ["typo.journey"]}}, "unknown scenarios"),
    ({"required_tools": ["mp3-tool", "cover-image"], "whole_set": True}, "cover-image has no complete"),
], ids=["registered-but-not-in-the-policy", "stale-token", "finished-but-exited-1", "unknown-asked-for", "tool-without-a-journey"])
def test_the_report_itself_is_held_to_the_windows_judges_rules(tmp_path, damage, words):
    entries = [_entry("mp3.write-id3-then-combine")]
    judged = _judge(tmp_path, entries, darwin_map=_ONE, **damage)
    assert judged.status == "FAIL" and words in judged.detail, judged.detail
    assert _judge(tmp_path / "control", entries, darwin_map=_ONE, required_tools=["mp3-tool"], whole_set=True).status == "PASS"


def test_a_tool_whose_journeys_are_mapped_to_a_later_phase_is_not_run_not_failed(tmp_path):
    darwin_map = dict(_ONE)
    darwin_map["tts.edge-replay-direct-file"] = {"class": "automated", "journey": "tts.edge-replay-direct-file",
                                                 "pending_phase": "P2", "tool": "tts-audiobook"}
    judged = _judge(tmp_path, [_entry("mp3.write-id3-then-combine")], darwin_map=darwin_map,
                    required_tools=["mp3-tool", "tts-audiobook"], whole_set=True)
    assert judged.status == "NOT RUN" and judged.problems == [], judged.detail


def test_an_unmapped_scenario_fails_before_anything_is_read(tmp_path):
    judged = ar.judge_darwin(tmp_path / "missing.json", token="t", wanted=REQUIRED, required=REQUIRED, optional=OPTIONAL,
                             evidence_root=tmp_path, returncode=0, ended="exited", darwin_map={}, manual_evidence=None, sha=SHA)
    assert judged.status == "FAIL" and "unmapped" in judged.detail


# --------------------------------------------------------------------------- #
#  Negative controls: the skip policy
# --------------------------------------------------------------------------- #
def test_an_unknown_darwin_skip_and_one_over_its_limit_fail():
    darwin = POLICY["skip_policy"]["darwin"]
    problems, _ = pytest_reports.skip_policy_problems([{"id": "t::x", "reason": "a reason nobody reviewed"}], [], darwin)
    assert problems and problems[0].startswith("unexpected skip")
    rule = next(rule for rule in darwin if rule["id"] == "empty-parameter-set")
    own = [{"id": node, "reason": "got empty parameter set for (relative)"} for node in rule["nodeids"]]
    problems, tally = pytest_reports.skip_policy_problems(own, [], darwin)
    assert problems == [] and tally == {"empty-parameter-set": rule["max"]}
    # Revision 51: the rule is exact -- its reason on any other node is not excused, and its own node twice is over it.
    problems, _ = pytest_reports.skip_policy_problems(own + [{"id": "t::0", "reason": own[0]["reason"]}], [], darwin)
    assert any(problem.startswith("unexpected skip: t::0") for problem in problems), problems
    problems, _ = pytest_reports.skip_policy_problems(own + own[:1], [], darwin)
    assert any("more than" in problem for problem in problems), problems


#: v0.8.2 Revision 51: the five rules the whole-partition inventory added, each with its verified count.
#: (optional-analysis-library-absent was 3: the Qwen3 calm harness's two librosa checks went with that engine in P01-C.
#: chatterbox-not-offered-on-macos, 60 nodes, went with Chatterbox Turbo and its tests in P01-D.
#: windows-cmd-shell was 2: v0.9.0 P03-D-R1 added test_env_environments.py's three Windows-launcher tests.)
R51_NEW_RULES = {"windows-cmd-shell": 5, "optional-analysis-library-absent": 1, "macos-xhe-owner-fixture": 2,
                 "omnivoice-real-clone-opt-in": 1}


def test_every_darwin_rule_is_exact_from_the_revision_51_whole_partition_inventory():
    """Revision 51 ran the whole macOS partition module by module and rebuilt the Darwin policy from it: every rule names
    the node ids it excuses (no pattern-only rule), its ceiling is their count (no headroom), no node is excused twice,
    every pattern is anchored and excuses no unreviewed reason, and every named node is a test this tree defines."""
    darwin = POLICY["skip_policy"]["darwin"]
    ids = [rule["id"] for rule in darwin]
    assert len(ids) == len(set(ids))
    seen: set = set()
    for rule in darwin:
        nodes = rule.get("nodeids")
        assert nodes and rule["max"] == len(nodes) == len(set(nodes)), rule["id"]
        assert not seen & set(nodes), rule["id"]
        seen |= set(nodes)
        anchored = rule["pattern"].startswith(("^", "\\A")) and rule["pattern"].endswith(("$", "\\Z"))
        assert anchored and len(rule["why"]) > 80, rule["id"]
        assert not re.search(rule["pattern"], "a reason nobody reviewed") and not re.search(rule["pattern"], ""), rule["id"]
        for node in nodes:
            module, _, name = node.partition("::")
            assert module.startswith("tests/") and module.rsplit("/", 1)[-1].startswith("test_") and name, node
            function = name.split("::")[-1].split("[")[0]
            assert f"def {function}(" in (REPO_ROOT / module).read_text(encoding="utf-8"), node
    assert {rule["id"]: rule["max"] for rule in darwin if rule["id"] in R51_NEW_RULES} == R51_NEW_RULES
    # The withdrawn TTS Toolbutton restyle left no reason behind it, and Windows' own rules were not touched here.
    assert not any("Toolbutton" in rule["pattern"] for rule in darwin)
    windows = {rule["id"] for rule in POLICY["skip_policy"]["win32"]}
    assert not windows & {"windows-cmd-shell", "optional-analysis-library-absent", "chatterbox-not-offered-on-macos"}
    assert "chatterbox-not-offered-on-macos" not in ids, "v0.9.0 P01-D: nothing of the removed engine is excused"


def test_the_revision_51_rules_excuse_their_own_nodes_and_reasons_only():
    darwin = POLICY["skip_policy"]["darwin"]
    rules = {rule["id"]: rule for rule in darwin}
    for rule_id in R51_NEW_RULES:
        rule = rules[rule_id]
        reasons = re.findall(r"(?:[^|\\]|\\.)+", rule["pattern"][2:-2])
        for node in rule["nodeids"]:
            for reason in (re.sub(r"\\(.)", r"\1", text) for text in reasons):
                problems, tally = pytest_reports.skip_policy_problems([{"id": node, "reason": reason}], [], darwin)
                assert problems == [] and tally == {rule_id: 1}, (node, reason, tally)
            problems, _ = pytest_reports.skip_policy_problems([{"id": node, "reason": "Windows behaviour."}], [], darwin)
            assert problems, node
        stranger = {"id": "tests/core/test_elsewhere.py::test_x", "reason": re.sub(r"\\(.)", r"\1", reasons[0])}
        problems, _ = pytest_reports.skip_policy_problems([stranger], [], darwin)
        assert problems and problems[0].startswith("unexpected skip"), rule_id


#: v0.9.0 P08-C (owner decision Q18): the gate-harness tests P08-B and P08-C added whose harness modules bind Windows DLLs
#: at import. `windows-gate-harness` grew by these six and nothing else, 104 -> 110.
_CONTRACT = "tests/verification/test_verification_gate_contract.py"
Q18_HARNESS_SKIP_IDS = {
    f"{_CONTRACT}::{name}"
    for name in (
        "test_t5_holds_genuine_media_and_diagnostics_and_counts_progress_records_apart",
        "test_a_progress_record_a_child_was_handed_is_counted_apart_and_only_that_file",
        "test_the_real_measurement_pass_leaves_a_proven_progress_record",
        "test_the_benchmark_tells_a_measurement_pass_from_an_audio_pass",
        "test_a_scaling_run_whose_folder_the_application_gave_back_is_removed_without_error",
        "test_a_directory_watch_that_is_stopped_between_two_reads_still_ends",
    )
}
#: ...and what the same work added that is portable, so macOS still owes it a run.
Q18_PORTABLE_TESTS = ("test_a_progress_record_is_ffmpegs_grammar_and_nothing_else",
                      "test_raw_staging_totals_that_are_missing_or_contradict_each_other_are_refused",
                      "test_the_edge_qualification_child_replaces_only_names_the_application_still_has")


def test_the_q18_harness_skips_are_the_six_approved_ids_and_the_portable_tests_stay_owed():
    darwin = POLICY["skip_policy"]["darwin"]
    rule = next(rule for rule in darwin if rule["id"] == "windows-gate-harness")
    assert len(Q18_HARNESS_SKIP_IDS) == 6 and Q18_HARNESS_SKIP_IDS <= set(rule["nodeids"])
    assert rule["max"] == 110 == len(rule["nodeids"])
    for node in Q18_HARNESS_SKIP_IDS:
        problems, tally = pytest_reports.skip_policy_problems([{"id": node, "reason": "Windows behaviour"}], [], darwin)
        assert problems == [] and tally == {"windows-gate-harness": 1}, node
    source = (REPO_ROOT / _CONTRACT).read_text(encoding="utf-8")
    for name in Q18_PORTABLE_TESTS:
        assert f"def {name}(" in source, name
        skip = {"id": f"{_CONTRACT}::{name}", "reason": "Windows behaviour"}
        problems, _ = pytest_reports.skip_policy_problems([skip], [], darwin)
        assert problems and problems[0].startswith("unexpected skip"), name


#: v0.9.0 P02-B-R2 (owner-authorized 2026-12-05): one Windows-only open-handle test that the native macOS focused gate on
#: 954c5c4 (2026-12-05_095652_focused_623a) reported as its only unexpected skip.
OPEN_HANDLE_SKIP_ID = ("tests/runtime/test_venv_recovery.py::"
                       "test_a_real_open_handle_in_the_previous_environment_keeps_it_whole_and_is_reported")
OPEN_HANDLE_SKIP_REASON = "an open handle only blocks a rename on Windows"


def test_the_open_handle_skip_is_excused_on_darwin_for_exactly_one_test_and_one_reason():
    darwin = POLICY["skip_policy"]["darwin"]
    rule_id = "venv-previous-environment-open-handle-windows-only"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None
    assert rule["max"] == 1 and rule["nodeids"] == [OPEN_HANDLE_SKIP_ID]
    assert not any(item["id"] == rule_id for item in POLICY["skip_policy"]["win32"])

    recorded = {"id": OPEN_HANDLE_SKIP_ID, "reason": OPEN_HANDLE_SKIP_REASON}
    assert pytest_reports.skip_policy_problems([recorded], [], darwin) == ([], {rule_id: 1})
    assert len(pytest_reports.skip_policy_problems([recorded], [], POLICY["skip_policy"]["win32"])[0]) == 1
    problems, _ = pytest_reports.skip_policy_problems([recorded, recorded], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]

    for skip in (
        {"id": OPEN_HANDLE_SKIP_ID + "[extra]", "reason": OPEN_HANDLE_SKIP_REASON},
        {"id": "tests/runtime/test_other.py::" + OPEN_HANDLE_SKIP_ID.split("::")[1], "reason": OPEN_HANDLE_SKIP_REASON},
        {"id": "tests/runtime/test_venv_recovery.py::test_an_unreviewed_test", "reason": OPEN_HANDLE_SKIP_REASON},
        {"id": OPEN_HANDLE_SKIP_ID, "reason": OPEN_HANDLE_SKIP_REASON + " (unreviewed)"},
        {"id": OPEN_HANDLE_SKIP_ID, "reason": "an open handle only blocks deletion on Windows"},
        {"id": OPEN_HANDLE_SKIP_ID, "reason": "Job Objects are a Windows mechanism"},
    ):
        problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


#: v0.9.0 P04-F5 (owner-approved): the one comparison against num2words, a library no environment locks or installs. macOS
#: already excused it by name; Windows now excuses the same node for the same reason, once.
NUM2WORDS_SKIP_ID = "tests/features/tts/test_speech_normalize.py::test_the_verbalizer_agrees_with_num2words_where_installed"
NUM2WORDS_SKIP_REASON = "could not import 'num2words': No module named 'num2words'"


def test_windows_excuses_the_absent_num2words_comparison_for_exactly_one_node_and_one_reason():
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rule_id = "windows-optional-analysis-library-absent"
    rule = next((item for item in windows if item["id"] == rule_id), None)
    assert rule is not None
    assert rule["max"] == 1 and rule["nodeids"] == [NUM2WORDS_SKIP_ID] and len(rule["why"]) > 80
    mac = next(item for item in darwin if item["id"] == "optional-analysis-library-absent")
    assert rule["pattern"] == mac["pattern"], "the same precise missing-library allowance, no wider"
    assert not any(item["id"] == rule_id for item in darwin)

    recorded = {"id": NUM2WORDS_SKIP_ID, "reason": NUM2WORDS_SKIP_REASON}
    assert pytest_reports.skip_policy_problems([recorded], [], windows) == ([], {rule_id: 1})
    assert pytest_reports.skip_policy_problems([recorded], [], darwin) == ([], {mac["id"]: 1}), "macOS keeps its own rule"
    problems, _ = pytest_reports.skip_policy_problems([recorded, recorded], [], windows)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]

    module, name = NUM2WORDS_SKIP_ID.split("::")
    for skip in (
        {"id": NUM2WORDS_SKIP_ID + "[extra]", "reason": NUM2WORDS_SKIP_REASON},
        {"id": f"tests/features/tts/test_other.py::{name}", "reason": NUM2WORDS_SKIP_REASON},
        {"id": f"{module}::test_an_unreviewed_test", "reason": NUM2WORDS_SKIP_REASON},
        {"id": NUM2WORDS_SKIP_ID, "reason": "could not import 'librosa': No module named 'librosa'"},
        {"id": NUM2WORDS_SKIP_ID, "reason": NUM2WORDS_SKIP_REASON + " (unreviewed)"},
        {"id": NUM2WORDS_SKIP_ID, "reason": "No module named 'num2words'"},
    ):
        problems, tally = pytest_reports.skip_policy_problems([skip], [], windows)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


#: v0.9.0 P04-F5 (owner-approved): two Windows rules that excused any test giving their reason now name their tests. Each
#: ceiling is the count of the names (66 and 37, measured by the P04-F4 collection census and reproduced in P04-F5).
P04_F5_EXACT_WINDOWS_RULES = {"native-macos-p1b": 66, "posix-normal-exit-retirement-p5c": 37}


def test_the_windows_rules_made_exact_accept_their_own_nodes_and_reason_and_nothing_else():
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rules = {rule["id"]: rule for rule in windows}
    seen: set = set()
    for rule_id, count in P04_F5_EXACT_WINDOWS_RULES.items():
        rule = rules[rule_id]
        nodes = rule.get("nodeids") or []
        assert rule["max"] == count == len(nodes) == len(set(nodes)), rule_id
        assert not seen & set(nodes), rule_id
        seen |= set(nodes)
        for node in nodes:
            module, _, name = node.partition("::")
            assert module.startswith("tests/") and f"def {name.split('[')[0]}(" in (REPO_ROOT / module).read_text(
                encoding="utf-8"), node
        reason = re.sub(r"\\(.)", r"\1", rule["pattern"][2:-2])
        every = [{"id": node, "reason": reason} for node in nodes]
        assert pytest_reports.skip_policy_problems(every, [], windows) == ([], {rule_id: count}), rule_id
        # The pattern alone used to excuse any node: an unlisted one, in the same module too, is unexpected now.
        for stranger in (f"{nodes[0].partition('::')[0]}::test_an_unreviewed_test", "tests/core/test_elsewhere.py::test_x",
                         nodes[0] + "[extra]"):
            problems, tally = pytest_reports.skip_policy_problems([{"id": stranger, "reason": reason}], [], windows)
            assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, (rule_id, stranger)
        for wrong in (reason + " (unreviewed)", "native macOS only", "POSIX"):
            problems, _ = pytest_reports.skip_policy_problems([{"id": nodes[0], "reason": wrong}], [], windows)
            assert problems and problems[0].startswith("unexpected skip:"), (rule_id, wrong)
        problems, _ = pytest_reports.skip_policy_problems(every + every[:1], [], windows)
        assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]
        # Windows only: macOS runs these tests and excuses none of them.
        assert not any(item["id"] == rule_id for item in darwin)
        problems, tally = pytest_reports.skip_policy_problems([{"id": nodes[0], "reason": reason}], [], darwin)
        assert problems and tally == {}, rule_id
