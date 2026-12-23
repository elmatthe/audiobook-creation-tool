"""The retained reader of a quick run (v0.8.2 Phase 9B-1S: the quick-mode retained-reader correction).

A quick run executes no test by design: its evidence is the fixed static checks its sealed plan names. The public reader
(``runstore.read_run_status``, what ``verify.py --status`` prints) required executed tests of every non-qualification PASS, so
every genuine quick PASS read back INVALID ("PASS with no executed tests"). A quick PASS now reads PASS only on its own
legitimate evidence: the sealed plan (``selection.json``, covered by the seal) is a quick plan of known static checks that
selects no test, journey or scenario; each of those checks passed and was required; pytest and acceptance are NOT
APPLICABLE; nothing was collected or executed; and the source identity and tree checks passed. There is no blanket allowance:
every other mode still needs executed tests, and anything else about the quick record reads INVALID.

Inert: each record is written and sealed here exactly as the gate seals one (``runstore.RunRecord``); nothing is run.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import pytest

from gate_locator import load_gate


@functools.lru_cache(maxsize=1)
def _gate():
    return load_gate("act_verify_quick_reader")


def _plan(mode: str = "quick") -> dict:
    static = list(_gate().execution_plan.STATIC_CHECKS)
    return {"format": "execution-plan/1", "kind": mode, "mode": mode, "status": "COMPLETE", "requested": [], "ordinary": [],
            "journeys": [], "scenario": None, "static_checks": static, "guards": [], "scope": [], "effects": [],
            "release_partition": False, "native_platform": "windows", "target_platforms": ["windows"], "executable_now": True,
            "activation": "", "obligations": [], "withheld": [], "gaps": [],
            "reasons": [{"selector": check, "why": "fixed quick check"} for check in static]}


def _checks(static) -> list[dict]:
    """The checks of a quick PASS, as the gate records them (2026-11-29_212707_quick_df1f, read back)."""
    names = ["policy", "source-identity", "interpreter", "process-ownership", "error-mode"]
    checks = [{"name": name, "status": "PASS", "required": True} for name in names]
    checks += [{"name": name, "status": "NOT APPLICABLE", "required": False} for name in ("acceptance", "pytest")]
    checks += [{"name": name, "status": "PASS", "required": True} for name in static]
    checks += [{"name": "cleanup", "status": "PASS", "required": True}, {"name": "coverage-inventory", "status": "PASS", "required": False},
               {"name": "coverage", "status": "NOT APPLICABLE", "required": False}, {"name": "tree", "status": "PASS", "required": True}]
    return checks


_ZERO = {"expected": 0, "collected": 0, "executed": 0, "passed": 0, "failed": 0, "errors": 0, "blocked": 0, "skipped": 0,
         "xfailed": 0, "xpassed": 0, "deselected": 0, "journeys_selected": 0, "journeys_passed": 0}


def _sealed(tmp_path: Path, *, mode: str = "quick", plan=None, checks=None, counts=None, before_seal=None) -> Path:
    """A routine run sealed as the gate seals it: start, log, summary, its plan as selection.json, then results."""
    runstore = _gate().runstore
    directory = tmp_path / f"2026-11-30_000000_{mode}_abcd"
    directory.mkdir()
    record = runstore.RunRecord(directory)
    record.write_start({"mode": mode})
    record.log("an inert sealed routine record")
    record.close()
    (directory / runstore.SUMMARY_NAME).write_text("inert\n", encoding="utf-8")
    plan = _plan(mode) if plan is None else plan
    if plan is not False:
        (directory / "selection.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    if before_seal is not None:
        before_seal(directory)
    record.mark("finalizing")
    record.finalize({
        "schema_version": runstore.SCHEMA_VERSION, "run_id": directory.name, "nonce": record.nonce, "lifecycle": "completed",
        "mode": mode, "status": "PASS", "exit_code": 0,
        "checks": _checks(_plan()["static_checks"]) if checks is None else checks, "stages": [],
        "identity": {"start": {"head": "a" * 40}, "start_end_match": True}, "cleanup": {"owned_children_remaining": 0},
        "counts": dict(_ZERO) if counts is None else counts})
    return directory


def test_a_genuine_quick_pass_reads_pass_through_the_public_reader(tmp_path):
    status = _gate().runstore.read_run_status(_sealed(tmp_path))
    assert (status["status"], status["problems"]) == ("PASS", [])


def test_a_quick_pass_sealed_before_the_guarded_split_was_removed_still_reads_pass(tmp_path):
    """v0.9.0 P07-A: plans sealed up to P06 carry an always-empty ``guarded`` map; the current plan has no such key. Both read the
    same, and only a populated map (selected tests the quick run never ran) is refused (the parametrized case below)."""
    status = _gate().runstore.read_run_status(_sealed(tmp_path, plan=dict(_plan(), guarded={})))
    assert (status["status"], status["problems"]) == ("PASS", [])


def _without(name):
    return lambda checks: [check for check in checks if check["name"] != name]


def _status_of(name, status):
    return lambda checks: [dict(check, status=status) if check["name"] == name else check for check in checks]


@pytest.mark.parametrize("change, fragment", [
    (lambda kw: kw.update(plan=False), "selection.json"),
    (lambda kw: kw.update(plan=dict(_plan(), mode="focused", kind="focused")), "not a quick plan"),
    (lambda kw: kw.update(plan=dict(_plan(), format="execution-plan/0")), "not a quick plan"),
    (lambda kw: kw.update(plan=dict(_plan(), static_checks=[])), "names no known static checks"),
    (lambda kw: kw.update(plan=dict(_plan(), static_checks=["docs", "unknown-check"])), "names no known static checks"),
    (lambda kw: kw.update(plan=dict(_plan(), ordinary=["tests/core/test_x.py::test_y"])), "selects tests"),
    (lambda kw: kw.update(plan=dict(_plan(), journeys=["a-journey"])), "selects tests"),
    (lambda kw: kw.update(plan=dict(_plan(), guarded={"g": ["tests/core/test_x.py::test_y"]})), "selects tests"),
    (lambda kw: kw.update(plan=dict(_plan(), scenario="edge-low-memory")), "selects tests"),
    (lambda kw: kw.update(checks=_without("docs")(_checks(_plan()["static_checks"]))), "docs"),
    (lambda kw: kw.update(checks=_status_of("doc-links", "NOT APPLICABLE")(_checks(_plan()["static_checks"]))), "doc-links"),
    (lambda kw: kw.update(checks=_status_of("pytest", "PASS")(_checks(_plan()["static_checks"]))), "pytest"),
    (lambda kw: kw.update(checks=_without("acceptance")(_checks(_plan()["static_checks"]))), "acceptance"),
    (lambda kw: kw.update(checks=_without("source-identity")(_checks(_plan()["static_checks"]))), "source-identity"),
    (lambda kw: kw.update(checks=_status_of("tree", "NOT APPLICABLE")(_checks(_plan()["static_checks"]))), "tree"),
    (lambda kw: kw.update(counts=dict(_ZERO, collected=3)), "collected"),
    (lambda kw: kw.update(counts=dict(_ZERO, executed=1, passed=1)), "executed"),
], ids=["no-plan", "another-mode", "another-format", "no-static-checks", "unknown-static-check", "selects-tests",
        "selects-journeys", "populated-guarded-map", "selects-a-scenario", "a-static-check-missing", "a-static-check-not-passed", "pytest-ran",
        "acceptance-missing", "no-source-identity", "tree-not-passed", "collected-tests", "executed-tests"])
def test_a_quick_pass_without_its_own_legitimate_evidence_reads_invalid(tmp_path, change, fragment):
    options: dict = {}
    change(options)
    status = _gate().runstore.read_run_status(_sealed(tmp_path, **options))
    assert status["status"] == "INVALID" and any(fragment in problem for problem in status["problems"]), status["problems"]


def test_a_self_consistent_but_incomplete_static_plan_is_invalid(tmp_path):
    static = ["docs"]
    directory = _sealed(tmp_path, plan=dict(_plan(), static_checks=static), checks=_checks(static))
    status = _gate().runstore.read_run_status(directory)
    assert status["status"] == "INVALID" and any("fixed static checks" in p for p in status["problems"])


def test_a_plan_changed_after_the_seal_is_refused_as_any_sealed_file_is(tmp_path):
    directory = _sealed(tmp_path)
    plan = json.loads((directory / "selection.json").read_text(encoding="utf-8"))
    plan["static_checks"] = plan["static_checks"][:1]
    (directory / "selection.json").write_text(json.dumps(plan), encoding="utf-8")
    status = _gate().runstore.read_run_status(directory)
    assert status["status"] == "INVALID" and any("selection.json changed after the run" in p for p in status["problems"])


def test_a_plan_reached_through_a_link_is_never_read(tmp_path):
    """A plan that is not the sealed file itself -- here a folder in its place, which the seal does not cover -- is refused."""
    def folder_instead(directory: Path) -> None:
        (directory / "selection.json").unlink()
        (directory / "selection.json").mkdir()

    status = _gate().runstore.read_run_status(_sealed(tmp_path, before_seal=folder_instead))
    assert status["status"] == "INVALID" and any("selection.json" in p for p in status["problems"]), status["problems"]


@pytest.mark.parametrize("mode", ["focused", "changed", "regression"])
def test_every_other_routine_mode_still_needs_executed_tests(tmp_path, mode):
    """No blanket allowance: a focused, changed or regression PASS that executed nothing still reads INVALID."""
    status = _gate().runstore.read_run_status(_sealed(tmp_path, mode=mode))
    assert status["status"] == "INVALID" and "PASS with no executed tests" in status["problems"]
