#!/usr/bin/env python3
"""close-during-work (Windows) / macos-close-during-work: the real application closed while a tool is really working.

    verify.py --mode qualification --scenario close-during-work
    verify.py --mode qualification --platform macos --scenario macos-close-during-work

The repeatable way to run the heavy nodes of ``tests/app/test_close_during_work.py`` and
``test_macos_close_during_work.py`` outside a full run (v0.9.0 D-90-1-R1). They start the real application, so routine
verification refuses them. This runner runs exactly the node ids the scenario's policy names (``pytest_nodes``) as an
ordinary pytest session of this checkout: the same ``conftest.py``, the same routine guard, the same production-state
guard. The effects those nodes declare are granted by ``verify.py`` alone, to this one scenario stage; started any other
way, the runner finds no grant and is BLOCKED.

Each node is one check of the verdict, under its own node id, taken from pytest's JUnit report. Each arm's own record
(``facts.json``, the application's status lines, its standard error and forced-collection record) is kept with the run.
A desktop that cannot show a window, or another native run holding the desktop, is BLOCKED, never a pass.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qualification import common  # noqa: E402

NAME = "macos-close-during-work" if sys.platform == "darwin" else "close-during-work"
#: The variable the gate grants a pytest session its declared effects with (``tests/support/routine_effects.py``).
GRANT = "ACT_VERIFY_GRANTED_EFFECTS"
#: The whole pytest session: the inputs and every arm (about a minute each at most).
SESSION_BOUND_S = 1800
KEPT = ("facts.json", "status.jsonl", "stderr.txt", "stdout.txt", "record.json", "config.json")


def policy_nodes() -> list[str]:
    policy = json.loads((common.GATE_DIR / "verification.json").read_text(encoding="utf-8"))
    table = policy["darwin_scenarios" if sys.platform == "darwin" else "scenarios"]
    return list(table[NAME]["pytest_nodes"])


def outcomes(report: Path) -> dict[str, tuple[str, str, float]]:
    """``{node id: (outcome, detail, seconds)}`` from a JUnit report of this checkout's test files.

    v0.9.0 P04-D: pytest's rootdir is tests/, so a module-level test's classname is its path below tests/ in dots
    (``app.test_close_during_work``); the node id is that path under ``tests/``, the policy's spelling."""
    found = {}
    for case in ElementTree.parse(report).getroot().iter("testcase"):
        module = case.get("classname", "").replace(".", "/")
        node = f"tests/{module}.py::{case.get('name')}"
        bad = next((child for child in case if child.tag in ("failure", "error", "skipped")), None)
        found[node] = (("passed", "") if bad is None else (bad.tag, (bad.get("message") or "")[:1000])) + (
            float(case.get("time") or 0.0),)
    return found


def keep_evidence(basetemp: Path, kept: Path) -> tuple[int, list[str]]:
    """Copy each arm's own record out of the session's scratch before it is removed; the audio stays behind. Returns how
    many were kept and, for each record that could not be, its path and why: one that fails does not stop the others."""
    count, failed = 0, []
    for path in sorted(basetemp.rglob("*")):
        if path.name in KEPT and path.is_file():
            target = kept / path.parent.relative_to(basetemp) / path.name
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
            except OSError as exc:
                failed.append(f"{path}: {type(exc).__name__}: {exc}")
                continue
            count += 1
    return count, failed


#: The check a run gets only when an arm's record could not be kept (v0.9.0 D-90-1-R4); a normal run's checks are unchanged.
EVIDENCE_CHECK = "evidence: every arm's record was kept"


def settle_evidence(q: common.Scenario, basetemp: Path, scratch: Path) -> None:
    """Keep what each arm wrote before the session's scratch goes, on every path (D-90-1-R2: a session that timed out or
    was interrupted included). A record that could not be copied is not lost with the scratch (D-90-1-R3): the runner's own
    scratch then stays where it is, named in the log. And the run cannot pass (D-90-1-R4): the gate removes a stage's scratch
    after a PASS, and this scratch is inside it, so a PASS took the uncopied record with it; a failing check keeps the run
    out of PASS and the gate's own rule then keeps its scratch. A verdict is only ever lowered by this, never raised."""
    try:
        count, failed = keep_evidence(basetemp, q.root / "evidence")
        q.log(f"evidence: {count} file(s) kept")
        for problem in failed:
            q.log(f"evidence: not kept: {problem}")
    except OSError as exc:
        failed = [f"{type(exc).__name__}: {exc}"]
        q.log(f"evidence: not all kept ({failed[0]})")
    if failed:
        q.log(f"evidence: the session's scratch is retained, not removed: {scratch}")
        q.check(EVIDENCE_CHECK, False, f"{len(failed)} record(s) not kept; the session's scratch is retained at {scratch}")
    else:
        shutil.rmtree(scratch, ignore_errors=True)


def run(q: common.Scenario) -> None:
    if sys.platform == "darwin":
        from adapters.macos import native_input as native
    elif sys.platform == "win32":
        from adapters.windows import native_input as native
    else:
        raise common.Blocked("a Windows or macOS scenario")
    if not os.environ.get(GRANT):
        raise common.Blocked(f"no {GRANT} grant: this scenario runs only through verify.py --mode qualification")
    status = native.desktop_status()
    if not status.ok:
        raise common.Blocked(f"no usable desktop: {status.reason}")
    nodes = policy_nodes()
    q.identity(nodes=nodes, grant=os.environ[GRANT])
    scratch = Path(tempfile.mkdtemp(prefix="cdw-"))
    basetemp, report, log = scratch / "b", q.root / "pytest.xml", q.root / "pytest.log"
    # v0.9.0 P04-D: the suite's own configuration, named explicitly, as every gate stage runs it (tests/ is the rootdir).
    command = [sys.executable, "-u", "-s", "-m", "pytest", "-c", str(common.REPO_ROOT / "tests" / "pytest.ini"), *nodes,
               "-v", "-rfEs", "-p", "no:cacheprovider",
               "--basetemp", str(basetemp), "--junitxml", str(report)]
    try:
        with native.DesktopLease():
            q.log(f"pytest: {len(nodes)} node(s)")
            with open(log, "wb") as sink:
                done = subprocess.run(command, cwd=str(common.REPO_ROOT), stdout=sink, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, timeout=SESSION_BOUND_S,
                                      creationflags=common._NO_WINDOW)
        q.log(f"pytest: exit {done.returncode}")
        found = outcomes(report) if report.is_file() else {}
        for node in nodes:
            outcome, detail, seconds = found.get(node, ("not run", "the report does not hold this node", 0.0))
            if node in found:
                q.runs.append({"label": node, "exit": 0 if outcome == "passed" else 1, "ended": "exited",
                               "seconds": seconds})
            q.check(node, outcome == "passed", f"{outcome} in {seconds:.1f} s {detail}".strip())
        q.check("pytest: the session exited 0 having run exactly the policy's nodes",
                done.returncode == 0 and sorted(found) == sorted(nodes),
                f"exit {done.returncode}, {len(found)} node(s) reported")
    except native.DesktopUnavailable as exc:  # the lease is another run's: not a failure of the application
        raise common.Blocked(str(exc)) from None
    finally:
        settle_evidence(q, basetemp, scratch)


def main(argv=None) -> int:
    q = common.start(NAME, argv)
    if isinstance(q, int):
        return q
    return q.finish(run)


if __name__ == "__main__":
    sys.exit(main())
