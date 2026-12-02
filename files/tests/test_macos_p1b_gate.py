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
from helpers import pytest_reports  # noqa: E402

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
    # P5-G (owner exception, 2026-11-18): exactly one more, with its own reason id, keeping the fresh-macos qualification.
    assert {sid: reason for sid, reason in na.items() if reason != "windows-input-harness"} == {
        "setup.first-run-refuses-a-folder-too-deep": "windows-only-installation-path-limit"}
    assert ACCEPTANCE["darwin_map"]["setup.first-run-refuses-a-folder-too-deep"]["qualification"] == "fresh-macos"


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
QWEN3_REASON = "no Qwen3 environment or Base model on this machine"
#: test_engine_env.py's module skip (v0.8.2 Phase 5A; its reason corrected in the combined 5A/5B macOS acceptance).
ENGINE_ENV_REASON = ("Qwen3 is Windows-only, and these tests build Windows-shaped stand-ins of its .venv-engines environment "
                     "(on a Mac the shared code is proved through OmniVoice's engine)")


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
    # Windows still has no Qwen3 allowance; the macOS rule that excuses it (and the dev-work reason) is untouched.
    assert not any(re.search(rule["pattern"], QWEN3_REASON) for rule in windows)
    darwin_rules = {rule["id"]: rule for rule in darwin}
    # 8 for the Qwen3 reasons plus test_engine_env.py's 19 module skips (combined 5A/5B macOS acceptance, 2026-11-28)
    assert darwin_rules["qwen3-windows-only"]["max"] == 27 and re.search(darwin_rules["qwen3-windows-only"]["pattern"], QWEN3_REASON)
    assert re.search(darwin_rules["qwen3-windows-only"]["pattern"], ENGINE_ENV_REASON)
    # Revision 51: 8, the whole partition's (the Jack Ryan, A4 listening and sealed e12e owner fixtures joined it)
    assert darwin_rules["local-fixture-absent"]["max"] == 8 and re.search(darwin_rules["local-fixture-absent"]["pattern"], DEV_WORK_REASON)
    assert "windows-dev-work-local-fixture-absent" not in darwin_rules



FRESH_WINDOWS_SKIP_REASON = "the fresh-windows qualification is Windows-only"
FRESH_WINDOWS_SKIP_IDS = {
    f"files/tests/test_launch_crash_detection.py::{name}"
    for name in (
        "test_the_qualification_runner_starts_no_pythonw_and_uses_the_launchers_creation_flag",
        "test_descendants_include_the_real_interpreter_behind_the_venv_launcher_and_nothing_else",
        "test_an_image_is_inside_the_copy_only_when_it_is_really_inside_it",
        "test_the_window_is_the_one_of_the_interpreter_inside_this_copy_below_the_started_process",
        "test_no_other_window_is_ever_a_candidate_for_close[only-the-production-window]",
        "test_no_other_window_is_ever_a_candidate_for_close[owned-popup]",
        "test_no_other_window_is_ever_a_candidate_for_close[not-a-tk-window]",
        "test_no_other_window_is_ever_a_candidate_for_close[descendant-outside-the-copy]",
        "test_stopping_the_launch_ends_only_its_own_processes_deepest_first",
        "test_a_process_that_cannot_be_ended_is_skipped_not_fatal",
    )
}


def test_fresh_windows_skips_require_the_exact_node_and_reason_on_darwin():
    darwin = POLICY["skip_policy"]["darwin"]
    windows = POLICY["skip_policy"]["win32"]
    rule_id = "fresh-windows-qualification-contract"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None
    assert not any(item["id"] == rule_id for item in windows)
    assert rule["max"] == len(FRESH_WINDOWS_SKIP_IDS) == 10
    assert sorted(rule["nodeids"]) == sorted(FRESH_WINDOWS_SKIP_IDS)

    expected = [{"id": nodeid, "reason": FRESH_WINDOWS_SKIP_REASON} for nodeid in sorted(FRESH_WINDOWS_SKIP_IDS)]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 10})
    assert len(pytest_reports.skip_policy_problems(expected, [], windows)[0]) == 10
    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]

    wrong = [
        {"id": "files/tests/test_launch_crash_detection.py::test_the_mac_launch_is_unchanged", "reason": FRESH_WINDOWS_SKIP_REASON},
        {"id": "files/tests/test_other.py::" + expected[0]["id"].split("::")[1], "reason": FRESH_WINDOWS_SKIP_REASON},
        {"id": "files/tests/test_launch_crash_detection.py::test_no_other_window_is_ever_a_candidate_for_close[extra]",
         "reason": FRESH_WINDOWS_SKIP_REASON},
        {"id": expected[0]["id"], "reason": FRESH_WINDOWS_SKIP_REASON + " (unreviewed)"},
        {"id": expected[0]["id"], "reason": FRESH_WINDOWS_SKIP_REASON + "\n"},
        {"id": expected[0]["id"], "reason": "macOS fixture failed"},
    ]
    for skip in wrong:
        problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


#: v0.8.2 Phase 9 (finding 9A-03, owner-approved exact scope): the nine Windows-native tests of the dialog-containment
#: module, which now collects on macOS. Its two portable checks run there and are not excused.
DIALOG_CONTAINMENT_SKIP_REASON = "Windows integrity levels"
DIALOG_CONTAINMENT_SKIP_IDS = {
    f"files/tests/test_dialog_containment.py::{name}"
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
    "files/tests/test_dialog_containment.py::test_history_added_sees_new_and_changed_entries_and_not_the_owner_pushing_old_ones_out",
    "files/tests/test_dialog_containment.py::test_nothing_in_containment_can_write_the_registry",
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
        {"id": "files/tests/test_other.py::" + expected[0]["id"].split("::")[1], "reason": DIALOG_CONTAINMENT_SKIP_REASON},
        {"id": expected[0]["id"] + "[extra]", "reason": DIALOG_CONTAINMENT_SKIP_REASON},
        {"id": expected[0]["id"], "reason": DIALOG_CONTAINMENT_SKIP_REASON + " (unreviewed)"},
        {"id": expected[0]["id"], "reason": "Windows integrity"},
        {"id": expected[0]["id"], "reason": FRESH_WINDOWS_SKIP_REASON},
    ]
    for skip in wrong:
        problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
        assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


def test_the_dialog_containment_module_marks_exactly_the_excused_tests_windows_only():
    """The rule and the module agree: every excused node carries the Windows-only mark, and the portable ones do not."""
    import ast

    tree = ast.parse((REPO_ROOT / "files" / "tests" / "test_dialog_containment.py").read_text(encoding="utf-8"))
    marked, unmarked = set(), set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            names = {d.id for d in node.decorator_list if isinstance(d, ast.Name)}
            (marked if "windows_only" in names else unmarked).add(f"files/tests/test_dialog_containment.py::{node.name}")
    assert marked == DIALOG_CONTAINMENT_SKIP_IDS
    assert unmarked == DIALOG_CONTAINMENT_PORTABLE_IDS
    assert not any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
                   for node in tree.body), "a module-wide mark would skip the portable checks too"


WORK_AREA_SKIP_IDS = (
    "files/tests/test_qwen3_setup.py::test_a_killed_installs_partial_downloads_are_cleared_by_the_next_install",
    "files/tests/test_uv_provisioning.py::test_only_the_scratch_of_a_provably_gone_operation_is_cleared",
)
WORK_AREA_SKIP_REASON = "a process's creation time is read on Windows only (work_area)"


def test_work_area_skips_require_the_exact_node_and_reason_on_darwin():
    darwin = POLICY["skip_policy"]["darwin"]
    windows = POLICY["skip_policy"]["win32"]
    rule_id = "work-area-process-creation-time-windows-only"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None
    assert rule["max"] == 2 and sorted(rule["nodeids"]) == sorted(WORK_AREA_SKIP_IDS)
    assert rule["pattern"] == r"\Aa process's creation time is read on Windows only \(work_area\)\Z"
    assert not any(item["id"] == rule_id for item in windows)

    expected = [{"id": node, "reason": WORK_AREA_SKIP_REASON} for node in WORK_AREA_SKIP_IDS]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 2})
    for event in expected:
        assert pytest_reports.skip_policy_problems([event], [], darwin) == ([], {rule_id: 1})

    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than" in problems[0]
    problems, tally = pytest_reports.skip_policy_problems(expected, [], windows)
    assert len(problems) == 2 and all(problem.startswith("unexpected skip:") for problem in problems)
    assert tally == {}

    for event in expected:
        node = event["id"]
        wrong = (
            dict(event, id="files/tests/test_unrelated.py::" + node.split("::")[1]),
            dict(event, id=node + "[extra]"),
            dict(event, reason=WORK_AREA_SKIP_REASON + "."),
        )
        for skip in wrong:
            problems, tally = pytest_reports.skip_policy_problems([skip], [], darwin)
            assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


#: v0.8.2 Revision 49 (owner-approved release scope): the 17 continuous-route real-media proofs deferred to v0.9.0 on
#: macOS, exactly the 17 setup errors of the retained Mac JUnit (macos-p1b/perfile-p1b-final, Revisions 38-39).
M4B_DEFERRED_IDS = tuple(f"files/tests/test_m4b_continuous.py::{name}" for name in (
    "test_a_book_whose_audio_is_damaged_fails_on_the_continuous_route_without_publishing",
    "test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[decoder]",
    "test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[encoder]",
    "test_a_rate_lame_does_not_take_keeps_the_seeking_route",
    "test_an_occupied_destination_fails_the_book_and_foreign_files_are_left_alone",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[mono22k]",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[noelst]",
    "test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[s48k]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[preserve]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[replace]",
    "test_both_routes_write_the_same_bytes_in_every_metadata_mode[strip]",
    "test_cancel_during_a_late_chapter_reaps_both_processes_and_keeps_the_finished_book",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[gap]",
    "test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[overlap]",
    "test_pause_between_chapters_then_resume_gives_the_same_bytes",
    "test_the_packet_scan_proves_a_real_book_and_its_total",
    "test_two_copies_of_one_book_get_numbered_folders_on_the_continuous_route",
))
M4B_DEFERRED_REASON = "macOS continuous-route FFmpeg build qualification is deferred to v0.9.0"


def test_the_m4b_continuous_deferral_excuses_exactly_its_17_nodes_once_each_on_darwin_only():
    """Revision 49: exact node IDs, one reason, at most 17 events, Darwin only. An unrelated node, an extra parameter
    variant, an altered reason, an eighteenth event and the same events under the Windows policy are all refused."""
    darwin, windows = POLICY["skip_policy"]["darwin"], POLICY["skip_policy"]["win32"]
    rule_id = "m4b-continuous-darwin-build-deferred"
    rule = next((item for item in darwin if item["id"] == rule_id), None)
    assert rule is not None and len(M4B_DEFERRED_IDS) == 17 == len(set(M4B_DEFERRED_IDS))
    assert rule["max"] == 17 and sorted(rule["nodeids"]) == sorted(M4B_DEFERRED_IDS)
    assert rule["pattern"] == r"\AmacOS continuous\-route FFmpeg build qualification is deferred to v0\.9\.0\Z"
    assert not any(item["id"] == rule_id for item in windows)
    assert not any(re.search(item["pattern"], M4B_DEFERRED_REASON) for item in windows)
    module = (REPO_ROOT / "files" / "tests" / "test_m4b_continuous.py").read_text(encoding="utf-8")
    assert f'DEFERRED_DARWIN_REASON = "{M4B_DEFERRED_REASON}"' in module, "the reason is the test's own words"

    expected = [{"id": node, "reason": M4B_DEFERRED_REASON} for node in M4B_DEFERRED_IDS]
    assert pytest_reports.skip_policy_problems(expected, [], darwin) == ([], {rule_id: 17})
    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], darwin)
    assert len(problems) == 1 and rule_id in problems[0] and "more than the 17" in problems[0], problems
    problems, tally = pytest_reports.skip_policy_problems(expected, [], windows)
    assert len(problems) == 17 and all(problem.startswith("unexpected skip:") for problem in problems) and tally == {}
    for event in expected:
        node = event["id"]
        base = node.split("[")[0]
        wrong = (
            dict(event, id="files/tests/test_m4b_metadata.py::" + node.split("::")[1]),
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
    every such test is deferred: no portable timeline, fallback, publication or safety test is excused."""
    import ast

    tree = ast.parse((REPO_ROOT / "files" / "tests" / "test_m4b_continuous.py").read_text(encoding="utf-8"))
    needing = {node.name for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
               and "books" in [arg.arg for arg in node.args.args]}
    assert needing == {node.split("::")[1].split("[")[0] for node in M4B_DEFERRED_IDS}
    assert not any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
                   for node in tree.body), "a module-wide mark would skip the portable checks too"


#: The two reasons of the five Windows-only local-engine test bodies (owner-approved darwin rule, v0.8.2 Phase 6).
JOB_OBJECT_REASON = "the Windows worker route: a Job Object of its own"
CHATTERBOX_WINDOWS_REASON = "Chatterbox Turbo is offered on Windows only"


def test_the_local_engine_windows_only_rule_excuses_exactly_its_two_reasons_up_to_five_on_darwin_only():
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rule = {r["id"]: r for r in darwin}["local-engine-windows-only"]
    assert rule["max"] == 5 and rule["pattern"].startswith("^") and rule["pattern"].endswith("$")
    # The reasons are the tests' own words, not a paraphrase.
    worker = (REPO_ROOT / "files" / "tests" / "test_local_engine_worker.py").read_text(encoding="utf-8")
    depth = (REPO_ROOT / "files" / "tests" / "test_chatterbox_env.py").read_text(encoding="utf-8")
    assert f'reason="{JOB_OBJECT_REASON}"' in worker and f'reason="{CHATTERBOX_WINDOWS_REASON}"' in depth
    # Revision 51: the rule names its five node ids (four worker tests, one depth test); each is excused with its own reason.
    five = [{"id": node, "reason": CHATTERBOX_WINDOWS_REASON if "test_chatterbox_env.py" in node else JOB_OBJECT_REASON}
            for node in rule["nodeids"]]
    assert sorted(item["reason"] for item in five) == sorted([JOB_OBJECT_REASON] * 4 + [CHATTERBOX_WINDOWS_REASON])
    problems, tally = pytest_reports.skip_policy_problems(five, [], darwin)
    assert problems == [] and tally == {"local-engine-windows-only": 5}
    problems, _ = pytest_reports.skip_policy_problems(five + five[:1], [], darwin)
    assert any("more than" in p and "local-engine-windows-only" in p for p in problems), "a sixth is over the ceiling"
    problems, _ = pytest_reports.skip_policy_problems([{"id": "t::six", "reason": JOB_OBJECT_REASON}], [], darwin)
    assert problems and problems[0].startswith("unexpected skip"), "its reason on another node is not excused"
    for other in (JOB_OBJECT_REASON + ".", "x " + CHATTERBOX_WINDOWS_REASON, "the Windows worker route",
                  "Chatterbox Turbo is offered on Windows", "Kokoro is offered on Windows only", ""):
        problems, _ = pytest_reports.skip_policy_problems([{"id": "t::x", "reason": other}], [], darwin)
        assert problems and problems[0].startswith("unexpected skip"), other
    # Windows runs these bodies; it excuses neither reason.
    for reason in (JOB_OBJECT_REASON, CHATTERBOX_WINDOWS_REASON):
        assert not any(re.search(r["pattern"], reason) for r in windows), reason


#: v0.8.2 Revision 50 (owner-approved Decision B of Revision 49): the A5-M POSIX stage tests of the admission module, as Windows
#: collects them. Reconciled against collection, markers, parameters and reasons in Revision 50 (29 events, 14 functions).
ADMISSION = "files/tests/test_heavyweight_admission.py::"
A5M_REASONS = {"the POSIX stage handoff is macOS's (A5-M)", "the POSIX stage accounting is macOS's (A5-M)",
               "the POSIX stage recovery is macOS's (A5-M)", "POSIX accounting (Revision 47)"}
A5M_FUNCTIONS = {  # function: parameter ids (None: not parametrized)
    "test_a_registered_detachment_is_inside_its_stage_and_an_unregistered_one_is_not": ["registered", "unregistered"],
    "test_posix_recovery_refuses_while_a_recorded_stage_still_holds_a_process_and_never_touches_a_bystander": None,
    "test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting": [
        "None-None", "doubt-ownership doubts", "census-census was not complete", "unretired-was not confirmed ended",
        "unregistered-never reached a registration", "job-Job Object fact", "foreign-not a POSIX stage",
        "revision-47-not a POSIX stage", "other-coalition-coalition and boot", "other-boot-coalition and boot"],
    "test_the_pre_effect_handoff_releases_only_an_acknowledged_registered_identity": None,
    "test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean": [
        "substituted-identity", "record-fails", "no-observer", "child-dies"],
    "test_a_kill_request_is_never_counted_as_an_end": None,
    "test_an_unreadable_owned_or_uncertain_process_is_never_accounted_as_ended_or_absent": ["kinfo", "bsdinfo", "coalition"],
    "test_posix_recovery_never_reads_an_unreadable_recorded_leader_as_gone": None,
    "test_interrupted_recovery_refuses_while_an_unregistered_descendant_of_the_stage_survives": None,
    "test_posix_recovery_findings_keep_this_boots_doubts_and_resolve_only_an_earlier_boots": None,
    "test_an_observation_tells_running_exited_reused_and_unknown_apart": None,
    "test_a_recycled_session_number_is_never_owned_or_signalled": None,
    "test_posix_cleanup_never_outlasts_the_admitted_reserve_and_an_exhausted_budget_is_never_clean": None,
    "test_a_failed_census_still_ends_known_identities_only_within_the_shared_cleanup_deadline": None,
}
A5M_IDS = [ADMISSION + name + (f"[{param}]" if param is not None else "")
           for name, params in A5M_FUNCTIONS.items() for param in (params or [None])]


def _admission_skip_reasons() -> dict:
    """``{function: (condition, reason)}`` of every skipif in the admission module (its source, never its import)."""
    import ast

    tree = ast.parse((REPO_ROOT / "files" / "tests" / "test_heavyweight_admission.py").read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            for deco in node.decorator_list:
                if isinstance(deco, ast.Call) and ast.unparse(deco.func) == "pytest.mark.skipif":
                    reason = next(k.value.value for k in deco.keywords if k.arg == "reason")
                    found[node.name] = (ast.unparse(deco.args[0]), reason)
    return found


def _a5m_reason(node: str) -> str:
    return _admission_skip_reasons()[node.split("::")[1].split("[")[0]][1]


def test_the_a5m_windows_rule_excuses_exactly_its_29_posix_stage_events_once_each_on_windows_only():
    """Revision 50: exact node IDs, the four exact reasons, at most 29 events, win32 only. Every intended event and any subset of
    them pass; an unrelated node, an extra or new parameter variant, a changed reason, a thirtieth event and the same events under
    the Darwin policy are each refused."""
    windows, darwin = POLICY["skip_policy"]["win32"], POLICY["skip_policy"]["darwin"]
    rule_id = "a5m-posix-stage-darwin-only"
    rule = next((item for item in windows if item["id"] == rule_id), None)
    assert rule is not None and len(A5M_IDS) == 29 == len(set(A5M_IDS))
    assert rule["max"] == 29 and rule["nodeids"] == A5M_IDS
    assert rule["pattern"] == r"\A(the POSIX stage (handoff|accounting|recovery) is macOS's \(A5\-M\)|POSIX accounting \(Revision 47\))\Z"
    assert len(rule.get("why", "")) > 120
    assert not any(item["id"] == rule_id for item in darwin), "Darwin runs these tests; it has no such rule"
    for reason in A5M_REASONS:  # first match wins: no other Windows rule may absorb these events
        assert [item["id"] for item in windows if re.search(item["pattern"], reason)] == [rule_id], reason
        assert not any(re.search(item["pattern"], reason) for item in darwin), reason

    expected = [{"id": node, "reason": _a5m_reason(node)} for node in A5M_IDS]
    assert {event["reason"] for event in expected} == A5M_REASONS
    assert pytest_reports.skip_policy_problems(expected, [], windows) == ([], {rule_id: 29})
    subset = expected[::3]
    assert pytest_reports.skip_policy_problems(subset, [], windows) == ([], {rule_id: len(subset)})
    problems, _ = pytest_reports.skip_policy_problems(expected + expected[:1], [], windows)
    assert len(problems) == 1 and rule_id in problems[0] and "more than the 29" in problems[0], problems
    problems, tally = pytest_reports.skip_policy_problems(expected, [], darwin)
    assert len(problems) == 29 and all(problem.startswith("unexpected skip:") for problem in problems) and tally == {}
    for event in expected:
        node = event["id"]
        base = node.split("[")[0]
        wrong = (
            dict(event, id="files/tests/test_routine_guard.py::" + node.split("::")[1]),
            dict(event, id=ADMISSION + "test_a_change_to_any_bound_field_after_authorization_is_refused_and_consumes_nothing"),
            dict(event, id=base + "[extra]"),
            dict(event, id=base + "[a-new-parameter]" if "[" in node else node + "[variant]"),
            dict(event, reason=event["reason"] + "."),
            dict(event, reason="Windows behaviour"),
            dict(event, reason="the POSIX stage cleanup is macOS's (A5-M)"),
        )
        for skip in wrong:
            problems, tally = pytest_reports.skip_policy_problems([skip], [], windows)
            assert len(problems) == 1 and problems[0].startswith("unexpected skip:") and tally == {}, skip


def test_the_a5m_windows_rule_and_the_admission_module_agree_and_every_windows_admission_test_still_runs():
    """The rule's functions are exactly the module's tests that skip on Windows (Darwin-only, or not Windows), and with exactly the
    four reasons; every other test of the module -- the Windows admission, Job Object, lifecycle and recovery controls -- is not
    excused and runs on Windows."""
    marks = _admission_skip_reasons()
    off_windows = {name for name, (condition, _reason) in marks.items() if condition in ("not DARWIN", "WINDOWS")}
    assert off_windows == set(A5M_FUNCTIONS)
    assert {marks[name][1] for name in off_windows} == A5M_REASONS
    assert {condition for name, (condition, _r) in marks.items() if name not in off_windows} == {"not WINDOWS"}, \
        "the only other skips are Windows-only tests, which run on Windows"
    import ast

    tree = ast.parse((REPO_ROOT / "files" / "tests" / "test_heavyweight_admission.py").read_text(encoding="utf-8"))
    tests = {node.name for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}
    for name in ("test_failed_native_close_preserves_the_job_handle", "test_native_inert_supervision_honors_the_absolute_execution_deadline",
                 "test_recovery_refuses_while_a_recorded_stage_job_still_holds_a_process_and_never_touches_a_bystander",
                 "test_unverified_cleanup_leaves_the_attempt_unresolved", "test_two_checkout_copies_sharing_one_authority_exclude_each_other_natively"):
        assert name in tests and name not in A5M_FUNCTIONS, name
    assert not any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in node.targets)
                   for node in tree.body), "a module-wide mark would excuse the Windows controls too"


def test_fresh_macos_is_a_darwin_scenario_and_windows_keeps_its_frozen_set():
    verify = load_gate("act_verify_p1b_gate")

    assert verify.SCENARIO_NAMES == ("m4b-scaling", "edge-low-memory", "optional-engines", "fresh-windows")
    assert set(POLICY["darwin_scenarios"]) == set(verify.DARWIN_SCENARIO_NAMES) == {
        "fresh-macos", "macos-native-dialogs", "macos-visual", "macos-kx10"}
    assert "runner" not in POLICY["darwin_scenarios"]["fresh-macos"], "REAL CLEAN stays the owner's run of the procedure (P7c)"
    assert (REPO_ROOT / POLICY["darwin_scenarios"]["fresh-macos"]["procedure"]).is_file()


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
R51_NEW_RULES = {"windows-cmd-shell": 2, "optional-analysis-library-absent": 3, "macos-xhe-owner-fixture": 2,
                 "chatterbox-not-offered-on-macos": 60, "omnivoice-real-clone-opt-in": 1}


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
            assert module.startswith("files/tests/test_") and name, node
            function = name.split("::")[-1].split("[")[0]
            assert f"def {function}(" in (REPO_ROOT / module).read_text(encoding="utf-8"), node
    assert {rule["id"]: rule["max"] for rule in darwin if rule["id"] in R51_NEW_RULES} == R51_NEW_RULES
    # The withdrawn TTS Toolbutton restyle left no reason behind it, and Windows' own rules were not touched here.
    assert not any("Toolbutton" in rule["pattern"] for rule in darwin)
    windows = {rule["id"] for rule in POLICY["skip_policy"]["win32"]}
    assert not windows & {"windows-cmd-shell", "optional-analysis-library-absent", "chatterbox-not-offered-on-macos"}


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
        stranger = {"id": "files/tests/test_elsewhere.py::test_x", "reason": re.sub(r"\\(.)", r"\1", reasons[0])}
        problems, _ = pytest_reports.skip_policy_problems([stranger], [], darwin)
        assert problems and problems[0].startswith("unexpected skip"), rule_id
