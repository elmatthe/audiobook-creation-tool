"""The verification gate leaves durable, honest evidence of every run (carried over from v0.7.0 P00C, gate moved in v0.7.2).

A run that fails or is cut short must leave something to inspect (plan §6.2). The gate streams the child's output to disk as
it arrives, records every gate, the interpreter and the tested tree, and finalizes ``results.json`` only after normal
completion. These tests hold it to that: every way a run can end — pass, failure, empty collection, a bad JUnit report, a
moved tree, an interruption, an error, a kill — reads back as what it was. Never PASS by omission.

pytest itself is never run here. A small synthetic child stands in for it through ``verify._pytest_command`` and behaves
like pytest at the boundary the gate sees: merged output in a file, an exit code, a JUnit file and a session record. Real
pytest over a real tree is ``test_verification_gate_contract.py``. The tree fingerprint runs real ``git`` against a
throwaway repository, so nothing touches this checkout's evidence folder.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import types
import _thread
from pathlib import Path

import pytest

import routine_effects
from gate_locator import GATE_DIR, GATE_PATH, load_gate

GATE_ORDER = ["pytest", "deps", "docs", "docnames", "config"]  # v0.9.0 P01-A: the guarded stage is retired
EVIDENCE_FILES = {"logs/verify.log", "logs/pytest.log", "reports/pytest.xml", "reports/pytest-probe.jsonl", "start.json",
                  "results.json", "selection.json", "summary.md", "coverage-report.md"}

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="the tree fingerprint needs git")

# Stands in for pytest: argv is <junit path> <mode> [extra] (tests/support/routine_recipes/fake_pytest.py).
FAKE_PYTEST = (GATE_DIR.parents[2] / "tests" / "support" / "routine_recipes" / "fake_pytest.py").read_bytes()

POLICY = {
    "schema_version": 1, "stages": {"preflight": {"timeout_seconds": 60}, "collect": {"timeout_seconds": 60},
                                    "pytest": {"timeout_seconds": 90}},
    "process": {"drain_seconds": 2, "kill_wait_seconds": 10},
    "scenarios": {name: {"phase": 8, "network": [], "detail": "synthetic"}
                  for name in ("m4b-scaling", "edge-low-memory", "close-during-work")},
    # v0.8.x P1B: the macOS gate's own frozen qualification set; Windows never reads it.
    "darwin_scenarios": {name: {"phase": "P1B", "network": [], "procedure": "synthetic", "detail": "synthetic"}
                         for name in ("macos-native-dialogs", "macos-visual", "macos-kx10", "macos-close-during-work")},
    "later_phase_requirements": [{"id": "native-journeys", "phase": 3, "required": False, "detail": "synthetic"}],
    "inventory": {"minimum_ordinary": 1},
    "required_self_tests": [],
    "skip_policy": {platform: [{"id": "synthetic", "pattern": "^synthetic skip reason$", "max": 1}]
                    for platform in ("win32", "darwin", "linux")},
    "focused": {"required_guards": []}, "changed": {"always": [], "no_selection": [], "routes": {}, "full_on": [], "local_only": []},
}

# Runs the real verify.main in its own process so the test can kill it outright, as a power cut or a task kill would.
KILLABLE_RUN = r'''
import importlib.util, sys
from pathlib import Path
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("verify_killable", sys.argv[1])
v = importlib.util.module_from_spec(spec)
sys.modules["verify_killable"] = v
spec.loader.exec_module(v)
root = Path(sys.argv[2])
v.REPO_ROOT = root
v.OUTPUTS_ROOT = root / "files" / "dev-work" / "verification-gate" / "outputs"
v.SCRATCH_ROOT = root.parent / "scratch"
v.TESTS_DIR = root / "tests"
v.POLICY_FILE, v.COVERAGE_FILE = Path(sys.argv[3]), Path(sys.argv[4])
v.GateRun.preflight_children = lambda self: True
v.GateRun.collect = lambda self, selection: True
fake = sys.argv[5]
v._pytest_prefix = lambda: [sys.executable, "-u", fake]
v._ordinary_scope = lambda targets: []
v._pytest_command = lambda junit, **kw: [*v._pytest_prefix(), str(junit), "forever"]
sys.exit(v.main(["--mode", "full"]))
'''


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=ACT test", "-c", "user.email=act-test@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
        cwd=root, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def fake_repo(tmp_path) -> Path:
    """A real git repository with one tracked file, a tracked test and the outputs folder ignored."""
    root = (tmp_path / "repo").resolve()
    (root / "tests").mkdir(parents=True)
    (root / "tracked.txt").write_text("original\n", encoding="utf-8")
    (root / "tests" / "test_tracked.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (root / ".gitignore").write_text("files/dev-work/\n" + routine_effects.context.SYNTHETIC_DECLARATION + "\n",
                                     encoding="utf-8")
    # v0.8.2 Phase 1A-1 R1: a reviewed synthetic gate fixture (tests/support/routine_context.py): the gate run against this repository
    # inside routine verification is permitted only because this declaration names it, it lies in this session's disposable
    # root and it carries the real orchestrator's bytes (so the gate's own operation boundaries hold). It declares no stand-in.
    orchestrator = root / routine_effects.context.ORCHESTRATOR
    orchestrator.parent.mkdir(parents=True)
    shutil.copyfile(GATE_PATH, orchestrator)
    (root / routine_effects.context.SYNTHETIC_DECLARATION).write_text(json.dumps(
        {"format": routine_effects.context.SYNTHETIC_FORMAT, "root": str(root), "recipes": {}}), encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    return root


@pytest.fixture
def fake_pytest(tmp_path) -> Path:
    script = tmp_path / "fake_pytest.py"
    script.write_bytes(FAKE_PYTEST)
    return script


@pytest.fixture
def policy_files(tmp_path) -> tuple[Path, Path]:
    policy, coverage = tmp_path / "verification.json", tmp_path / "coverage.json"
    policy.write_text(json.dumps(POLICY), encoding="utf-8")
    coverage.write_text(json.dumps({"schema_version": 1, "inventory_reviewed": False, "features": []}), encoding="utf-8")
    return policy, coverage


@pytest.fixture
def verify(monkeypatch, fake_repo, policy_files):
    """The real gate module, in this process, against the synthetic repository."""
    yield _verify_module(monkeypatch, fake_repo, policy_files)


def _verify_module(monkeypatch, fake_repo, policy_files):
    module = load_gate("act_verify_evidence")
    monkeypatch.setattr(module, "REPO_ROOT", fake_repo)
    monkeypatch.setattr(module, "OUTPUTS_ROOT", fake_repo / "files" / "dev-work" / "verification-gate" / "outputs")
    monkeypatch.setattr(module, "SCRATCH_ROOT", fake_repo.parent / "scratch")
    monkeypatch.setattr(module, "TESTS_DIR", fake_repo / "tests")
    monkeypatch.setattr(module, "POLICY_FILE", policy_files[0])
    monkeypatch.setattr(module, "COVERAGE_FILE", policy_files[1])
    # The real non-pytest gates read this checkout and are covered by their own test below; here they stand still.
    for function, gate in (("check_requirements", "deps"), ("check_docs", "docs"),
                           ("check_doc_names", "docnames"), ("check_config", "config")):
        monkeypatch.setattr(module, function, lambda gate=gate: (gate, True, f"synthetic {gate} ok"))
    monkeypatch.setattr(module.GateRun, "preflight_children", lambda self: True)
    monkeypatch.setattr(module.GateRun, "collect", lambda self, selection: True)
    return module


def use_child(monkeypatch, verify, script: Path, mode: str, extra: str | None = None) -> None:
    tail = [extra] if extra is not None else []
    # The inert executable stands in for pytest. Admission and launch must see the same program and test scope.
    monkeypatch.setattr(verify, "_pytest_prefix", lambda: [sys.executable, "-u", str(script)])
    monkeypatch.setattr(verify, "_ordinary_scope", lambda targets: [])
    monkeypatch.setattr(verify, "_pytest_command",
                        lambda junit, **kw: [*verify._pytest_prefix(), str(junit), mode, *tail])


def run_dirs(verify) -> list[Path]:
    root = verify.OUTPUTS_ROOT
    return sorted(root.iterdir(), key=lambda path: path.stat().st_mtime_ns) if root.is_dir() else []


def run(verify, *argv: str) -> tuple[int, Path]:
    before = set(run_dirs(verify))
    code = verify.main(list(argv) or ["--mode", "full"])
    created = [path for path in run_dirs(verify) if path not in before]
    assert len(created) == 1, created
    return code, created[0]


def load(directory: Path, name: str) -> dict:
    return json.loads((directory / name).read_text(encoding="utf-8"))


def check(results: dict, name: str) -> dict:
    return next(item for item in results["checks"] if item["name"] == name)


def files_of(directory: Path) -> set[str]:
    return {path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()}


def wait_for(predicate, timeout: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return predicate()


def log_text(directory: Path, name: str) -> str:
    path = directory / name
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


# --------------------------------------------------------------------------- #
# The entry point
# --------------------------------------------------------------------------- #
def test_no_arguments_is_an_invalid_invocation_and_runs_nothing(verify, monkeypatch, capsys):
    """A bare command used to start a 75-minute gate. Now the mode is always said out loud."""
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main([])
    assert raised.value.code == 64
    assert "exactly one of --mode and --status" in capsys.readouterr().err
    assert not verify.OUTPUTS_ROOT.exists()


def test_the_script_entry_point_still_exits_with_the_gate_result():
    tree = ast.parse(GATE_PATH.read_text(encoding="utf-8"))
    last = tree.body[-1]
    assert isinstance(last, ast.If) and ast.unparse(last.body[0]) == "sys.exit(main())"


def test_verify_imports_only_the_standard_library_at_module_level():
    """The gate must not import the application or a third-party package to judge them; check_config's and
    check_requirements' lazy imports are the existing exceptions and stay inside those gates. Its own helpers obey the same."""
    for path in [GATE_PATH, *(GATE_DIR / "helpers").glob("*.py")]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names.add(node.module.split(".")[0])
        assert names - {"__future__", "helpers"} <= set(sys.stdlib_module_names), (path.name, names)


def test_a_full_run_runs_exactly_the_six_gates_in_the_established_order(verify, fake_pytest, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    calls = []
    for function, gate in (("check_requirements", "deps"), ("check_docs", "docs"), ("check_doc_names", "docnames"),
                           ("check_config", "config")):
        monkeypatch.setattr(verify, function, lambda gate=gate: calls.append(gate) or (gate, True, f"{gate} ok"))
    code, target = run(verify)
    assert code == 0
    assert calls == GATE_ORDER[1:]
    names = [item["name"] for item in load(target, "results.json")["checks"]]
    assert [name for name in names if name in GATE_ORDER] == GATE_ORDER


def test_only_the_installation_decides_whether_two_environments_match():
    load_gate("act_verify_evidence_environment")
    from helpers import runstore

    base = {key: f"value of {key}" for key in runstore.COMPARED_ENVIRONMENT}
    assert runstore.compare_environment(base, dict(base)) == []
    for key in runstore.COMPARED_ENVIRONMENT:
        assert runstore.compare_environment(base, {**base, key: "another"}) == [f"environment.{key}"]
    assert runstore.compare_environment({**base, key: None}, {k: v for k, v in base.items() if k != key}) == []
    session = {"error_mode": "0x3", "interactive_desktop": False}
    assert runstore.compare_environment({**base, "error_mode": "0x8003", "interactive_desktop": True}, {**base, **session}) == []
    for recorded, current in ((None, base), (base, None), ({}, base), (base, {})):
        assert runstore.compare_environment(recorded, current) == ["environment unavailable"]
    # A path that differs only by case is the same path exactly where the filesystem says so, and not otherwise.
    shouted = {**base, "executable": base["executable"].upper()}
    expected = [] if os.path.normcase("A") == "a" else ["environment.executable"]
    assert runstore.compare_environment(base, shouted) == expected


def test_the_real_gate_lists_the_static_gates_in_order():
    module = load_gate("act_verify_evidence_static")
    assert [(name, fn) for name, fn in module._static_gates()] == [
        ("deps", module.check_requirements), ("docs", module.check_docs),
        ("docnames", module.check_doc_names), ("config", module.check_config)]


def test_the_evidence_pytest_command_adds_only_reporting_to_the_ordinary_scope(tmp_path):
    """v0.8.2: pytest starts as ``python -u -s -m pytest`` in the scrubbed stage environment (v0.9.0 P04-D: on
    ``-c tests/pytest.ini``), and only the full plan's
    release partition stands for the whole ordinary suite; an explicit plan passes its selectors, and nothing is implicit."""
    module = load_gate("act_verify_evidence_command")
    junit = tmp_path / "pytest.xml"
    partition = module.execution_plan.ORDINARY_PARTITION
    command = module._pytest_command(junit, token="run-pytest", basetemp=tmp_path / "b", cache=tmp_path / "c",
                                     targets=[partition])
    assert command[:8] == [sys.executable, "-u", "-s", "-m", "pytest", "-c", str(module.PYTEST_INI), str(module.TESTS_DIR)]
    rest = command[8:]  # v0.9.0 P01-A: no guarded module is left to --ignore
    assert rest == ["-q", "-ra", f"--junitxml={junit}", "-o", "junit_suite_name=run-pytest", f"--basetemp={tmp_path / 'b'}",
                    "-o", f"cache_dir={tmp_path / 'c'}", "-o", f"faulthandler_timeout={module.FAULTHANDLER_SECONDS}"]
    pytest_arguments = command[5:]
    for narrowing in ("-x", "-k", "-m", "--lf", "--deselect", "--maxfail", "-p"):
        assert narrowing not in pytest_arguments
    chosen = module._pytest_command(junit, token="t", basetemp=tmp_path / "b", cache=tmp_path / "c",
                                    targets=["tests/test_a.py", "tests/test_b.py::test_x"])
    assert chosen[7:9] == ["tests/test_a.py", "tests/test_b.py::test_x"] and str(module.TESTS_DIR) not in chosen
    for targets in ([], [partition, "tests/test_a.py"]):
        with pytest.raises(ValueError):
            module._pytest_command(junit, token="t", basetemp=tmp_path / "b", cache=tmp_path / "c", targets=targets)
        with pytest.raises(ValueError):
            module._collect_command(token="t", basetemp=tmp_path / "b", cache=tmp_path / "c", targets=targets)
    with pytest.raises(TypeError):
        module._pytest_command(junit, token="t", basetemp=tmp_path / "b", cache=tmp_path / "c")  # no implicit scope


# --------------------------------------------------------------------------- #
# Malformed arguments and unsafe or colliding paths are refused before anything runs
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("argv", [
    ["--bogus"],
    ["--mode"],
    ["positional"],
    ["--mode", "nonsense"],
    ["--evidence-dir", "files/dev-work/act070-remediation/a"],  # the retired flag is an error, not silently ignored
    ["--mode", "full", "--status", "x"],
    ["--mode", "full", "--test", "tests/test_a.py"],
    ["--mode", "full", "--base", "main"],
    ["--mode", "full", "--scenario", "m4b-scaling"],
    ["--mode", "focused"],
    ["--mode", "qualification"],
    ["--mode", "qualification", "--scenario", "made-up"],
    ["--mode", "qualification", "--scenario", "m4b-scaling", "--network", "online-edge"],
    ["--mode", "full", "--preflight-only", "--collect-only"],
    ["--status", "x", "--mode", "full"],
    ["--mode", "full", "--require-current"],
    # v0.8.2 Phase 1A-1 mode contracts
    ["--mode", "focused", "--journey", "mp3.write-id3-then-combine"],
    ["--mode", "focused", "--test", "tests/test_a.py", "--journey", "mp3.write-id3-then-combine"],
    ["--mode", "regression"],
    ["--mode", "regression", "--test", "tests/test_a.py"],
    ["--mode", "full", "--component", "gate"],
    ["--mode", "full", "--feature", "ACT.X.Y"],
    ["--mode", "quick", "--test", "tests/test_a.py"],
    ["--mode", "quick", "--base", "HEAD"],
    ["--mode", "changed", "--test", "tests/test_a.py"],
    ["--mode", "qualification", "--scenario", "m4b-scaling", "--journey", "x.y"],
    ["--mode", "qualification", "--journey", "x.y", "--network", "online-edge"],
    ["--mode", "focused", "--feature", " "],
    ["--mode", "regression", "--component", ""],
    ["--status", "x", "--plan"],
    ["--evidence", "--component", "gate"],
    ["--mode", "full", "--plan", "--preflight-only"],
])
def test_malformed_arguments_exit_64_without_running_a_gate(verify, monkeypatch, capsys, argv):
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main(argv)
    assert raised.value.code == 64
    assert "usage: verify.py" in capsys.readouterr().err
    assert not verify.OUTPUTS_ROOT.exists()


@pytest.mark.parametrize("raw", ["", " name", "bad name", "CON", "nul.txt", "trailing.", "a:b", ".hidden", "a/b", "..", "a\\b"])
def test_an_unsafe_label_is_refused_before_anything_exists(verify, monkeypatch, capsys, raw):
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main(["--mode", "full", f"--label={raw}"])
    assert raised.value.code == 64
    assert ("is not allowed" if raw else "may not be empty") in capsys.readouterr().err
    assert not verify.OUTPUTS_ROOT.exists()


@pytest.mark.parametrize("argv", [
    ["--mode", "full", "--mode", "focused", "--test=tests/test_a.py"],
    ["--status", "a", "--status", "b"],
    ["--mode", "full", "--platform", "macos", "--platform", "windows"],
    ["--mode", "full", "--label", "a", "--label", "b"],
    ["--mode", "changed", "--base", "a", "--base", "b"],
    ["--mode", "qualification", "--scenario", "m4b-scaling", "--scenario", "edge-low-memory"],
    ["--mode", "qualification", "--scenario", "edge-low-memory", "--network", "online-edge", "--network", "online-edge"],
], ids=["mode", "status", "platform", "label", "base", "scenario", "network"])
def test_a_repeated_option_exits_64_without_running_a_gate(verify, monkeypatch, capsys, argv):
    """Otherwise the last value wins in silence: --platform macos --platform windows steps around the platform refusal, and
    --status <missing> --status <good> reads PASS. --test and --feature repeat on purpose and are not in this list."""
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main(argv)
    assert raised.value.code == 64
    assert "may be given only once" in capsys.readouterr().err
    assert not verify.OUTPUTS_ROOT.exists()


@pytest.mark.parametrize("argv", [["--mode", "full", "--label="], ["--mode", "focused", "--test="], ["--status="],
                                  ["--mode", "full", "--status="], ["--mode", "changed", "--base="]],
                         ids=["label", "test", "status-alone", "status-with-mode", "base"])
def test_an_empty_value_is_refused(verify, monkeypatch, argv):
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main(argv)
    assert raised.value.code == 64
    assert not verify.OUTPUTS_ROOT.exists()


@pytest.mark.parametrize("raw", [
    "test_a.py", "tests/../secrets.py", "C:\\elsewhere\\test_a.py", "/etc/test_a.py", "tests/test_a.py; rm x",
    "tests/test_a.py::t && del", "-k nothing", "scripts/test_a.py", "files/dev-work/x/test_a.py", " tests/test_a.py",
])
def test_a_test_selector_is_an_identity_never_a_command_fragment(verify, monkeypatch, capsys, raw):
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    with pytest.raises(SystemExit) as raised:
        verify.main(["--mode", "focused", f"--test={raw}"])
    assert raised.value.code == 64
    assert not verify.OUTPUTS_ROOT.exists()


def test_each_run_takes_a_new_directory_and_leaves_the_last_byte_identical(verify, fake_pytest, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    code, first = run(verify)
    assert code == 0
    before = {name: (first / name).read_bytes() for name in files_of(first)}
    use_child(monkeypatch, verify, fake_pytest, "fail")
    code, second = run(verify)
    assert code == 1 and second != first
    assert {name: (first / name).read_bytes() for name in files_of(first)} == before


def test_a_file_holding_the_drawn_name_is_left_alone_and_another_is_drawn(tmp_path, monkeypatch):
    load_gate("act_verify_evidence_reserve_file")
    from helpers import runstore

    outputs = tmp_path / "outputs"
    outputs.mkdir()
    holder = outputs / "2026-01-01_000000_full_aaaa"
    holder.write_text("keep me", encoding="utf-8")
    monkeypatch.setattr(runstore, "datetime", _FrozenClock.at(holder.name))
    draws = iter(["aaaa", "bbbb"])
    monkeypatch.setattr(runstore.secrets, "token_hex", lambda n: next(draws))
    assert runstore.reserve_run_dir(outputs, tmp_path, "full").name.endswith("_bbbb")
    assert holder.read_text(encoding="utf-8") == "keep me"


def test_a_name_already_taken_is_never_reused(verify, fake_pytest, monkeypatch):
    """Two runs in one second with the same random part: the second finds the first's directory and draws another."""
    use_child(monkeypatch, verify, fake_pytest, "pass")
    from helpers import runstore

    code, first = run(verify)
    taken = first.name.rsplit("_", 1)[-1]
    before = {name: (first / name).read_bytes() for name in files_of(first)}
    draws = iter([taken, "beef", "cafe"])
    monkeypatch.setattr(runstore.secrets, "token_hex", lambda n: next(draws) if n == 2 else "0" * (n * 2))
    monkeypatch.setattr(runstore, "datetime", _FrozenClock.at(first.name))
    code, second = run(verify)
    assert second.name.endswith("_beef") and second != first
    assert {name: (first / name).read_bytes() for name in files_of(first)} == before


class _FrozenClock:
    """``datetime.now().astimezone().strftime`` always answering with the stamp of one run's name."""

    def __init__(self, stamp):
        self.stamp = stamp

    @classmethod
    def at(cls, run_name):
        import datetime as real

        stamp = "_".join(run_name.split("_")[:2])

        class Clock(real.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls._frozen if tz is None else real.datetime.now(tz)

        class Frozen:
            def astimezone(self):
                return self

            def strftime(self, _format):
                return stamp

        Clock._frozen = Frozen()
        return Clock


def test_when_no_name_can_be_had_the_run_is_refused_and_nothing_is_touched(verify, fake_pytest, monkeypatch, capsys):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    from helpers import runstore

    code, first = run(verify)
    taken = first.name.rsplit("_", 1)[-1]
    before = sorted(path.name for path in verify.OUTPUTS_ROOT.iterdir())
    monkeypatch.setattr(runstore.secrets, "token_hex", lambda n: taken if n == 2 else "0" * (n * 2))
    monkeypatch.setattr(runstore, "datetime", _FrozenClock.at(first.name))
    assert verify.main(["--mode", "full"]) == 64
    assert "no free run name" in capsys.readouterr().err
    assert sorted(path.name for path in verify.OUTPUTS_ROOT.iterdir()) == before


def _link_directory(target: Path, link: Path) -> None:
    try:
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(target, link, target_is_directory=True)
    except (OSError, AttributeError) as exc:
        pytest.skip(f"cannot create a link here: {exc}")


def test_an_outputs_root_that_is_a_link_or_junction_is_refused_and_its_target_untouched(verify, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "sentinel.txt").write_text("keep", encoding="utf-8")
    verify.OUTPUTS_ROOT.parent.mkdir(parents=True, exist_ok=True)  # the synthetic fixture's gate folder (fake_repo)
    _link_directory(outside, verify.OUTPUTS_ROOT)
    assert verify.main(["--mode", "full"]) == 64
    assert "link or junction" in capsys.readouterr().err
    assert [path.name for path in outside.iterdir()] == ["sentinel.txt"]


def test_a_link_further_up_the_outputs_path_is_refused_too(verify, tmp_path, capsys):
    outside = tmp_path / "outside"
    outside.mkdir()
    gate = verify.REPO_ROOT / "files" / "dev-work" / "verification-gate"
    shutil.move(str(gate / "verify.py"), str(outside / "verify.py"))  # the fixture's orchestrator now lies behind the link
    gate.rmdir()
    _link_directory(outside, gate)
    # v0.8.2 Phase 1A-1 R1: the fixture's orchestrator behind a link has no contained identity, so inside routine verification
    # the gate refuses before it reaches its own link check (test_an_outputs_root_that_is_a_link... keeps that one); outside
    # routine verification the link check refuses (exit 64). Either way nothing is written behind the link.
    with routine_effects.expected_refusals("native-desktop"):
        with pytest.raises(routine_effects.EffectRefused):
            verify.main(["--mode", "full"])
    assert [path.name for path in outside.iterdir()] == ["verify.py"], "the run wrote nothing behind the link"


def test_outputs_removed_between_runs_is_recreated_by_the_next_run(verify, fake_pytest, monkeypatch):
    """The whole subtree is disposable: nothing a run needs may live only in an earlier run."""
    use_child(monkeypatch, verify, fake_pytest, "pass")
    assert run(verify)[0] == 0
    shutil.rmtree(verify.OUTPUTS_ROOT)
    code, target = run(verify)
    assert code == 0 and target.parent == verify.OUTPUTS_ROOT


# --------------------------------------------------------------------------- #
# Completed runs: PASS and FAIL are finalized, and say why
# --------------------------------------------------------------------------- #
def test_a_successful_run_is_finalized_with_every_gate_the_interpreter_and_the_tree(
        verify, fake_pytest, fake_repo, monkeypatch, capsys):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    from helpers import runstore

    code, target = run(verify)
    assert code == 0
    found = {re.sub(r"/r-[0-9a-f]{20}\.json$", "/<reservation>.json",
                    re.sub(r"/p\d+-[^/]+\.jsonl$", "/<process>.jsonl", name)) for name in files_of(target)}
    assert found == EVIDENCE_FILES  # no marker, no temporary file left behind
    results = load(target, "results.json")
    outcome = runstore.read_run_status(target)
    assert outcome["status"] == "PASS" and outcome["valid"], outcome["problems"]
    assert (results["schema_version"], results["lifecycle"], results["status"], results["exit_code"]) == (
        1, "completed", "PASS", 0)
    assert results["mode"] == "full" and results["release_ready"] is False and results["scope"]["full_acceptance"] is False
    pytest_gate = check(results, "pytest")
    assert pytest_gate["exit_status"] == 0 and pytest_gate["detail"] == "2 passed, 1 skipped in 0.01s"
    assert all(check(results, name)["status"] == "PASS" and check(results, name)["seconds"] >= 0
               for name in ("pytest", "deps", "docs", "docnames", "config"))
    stage = results["stages"][0]
    assert stage["junit_summary"]["valid"] and stage["junit_summary"]["tests"] == 3 and stage["junit_summary"]["skipped"] == 1
    assert results["counts"]["executed"] == 3 and results["counts"]["passed"] == 2 and results["counts"]["skipped"] == 1
    assert results["environment"]["executable"] == sys.executable
    identity = results["identity"]
    assert identity["start"]["available"] and identity["start"]["sha256"] == identity["end"]["sha256"]
    assert identity["start_end_match"] is True and identity["head"] == git(fake_repo, "rev-parse", "HEAD").strip()
    tree_check = check(results, "tree")
    assert tree_check["status"] == "PASS" and tree_check["detail"] == f"unchanged during the run ({identity['end']['sha256']})"
    start = load(target, "start.json")
    assert start["argv"][-1] == "full" and start["identity"] == identity["start"] and start["run_id"] == target.name
    pytest_log = log_text(target, "logs/pytest.log")
    assert "synthetic session starts" in pytest_log and "synthetic stderr line" in pytest_log
    assert "SKIPPED [1] synthetic_test.py:4: synthetic skip reason" in pytest_log
    verify_log = log_text(target, "logs/verify.log")
    assert "check pytest: PASS" in verify_log and "complete: RESULT PASS" in verify_log
    out = capsys.readouterr().out
    assert "  RESULT: PASS" in out and f"  evidence: {target}" in out
    assert "NOT full acceptance" in out and "native-journeys" in out


def test_a_failing_run_keeps_the_whole_traceback_and_still_runs_every_gate(verify, fake_pytest, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "fail")
    from helpers import runstore

    code, target = run(verify)
    assert code == 1
    assert runstore.read_run_status(target)["status"] == "FAIL"
    results = load(target, "results.json")
    names = [item["name"] for item in results["checks"]]
    assert [name for name in names if name in GATE_ORDER] == GATE_ORDER
    pytest_gate = check(results, "pytest")
    assert (pytest_gate["status"], pytest_gate["exit_status"]) == ("FAIL", 1)
    assert pytest_gate["detail"] == "exit 1: 1 failed, 2 passed in 0.01s"
    assert results["stages"][0]["junit_summary"]["failures"] == 1
    pytest_log = log_text(target, "logs/pytest.log")
    for line in ("Traceback (most recent call last):", 'File "synthetic_test.py", line 7, in test_boom',
                 "E   AssertionError: synthetic boom", "FAILED synthetic_test.py::test_boom"):
        assert line in pytest_log
    assert "pytest" in (target / "failures.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("mode, code, status, exit_status, detail", [
    ("empty", 3, "NOT RUN", 5, "no tests collected (an empty gate is not valid)"),
    ("collection-error", 1, "FAIL", 2, "exit 2: 1 error in 0.01s"),
])
def test_empty_and_errored_collections_are_not_passes(verify, fake_pytest, monkeypatch, mode, code, status, exit_status, detail):
    use_child(monkeypatch, verify, fake_pytest, mode)
    got, target = run(verify)
    assert got == code
    results = load(target, "results.json")
    assert results["status"] == status
    gate = check(results, "pytest")
    assert (gate["exit_status"], gate["detail"]) == (exit_status, detail)


@pytest.mark.parametrize("mode, code, status, detail", [
    ("exit0-no-junit", 3, "NOT RUN", "exit 0 but the JUnit report is missing"),
    ("exit0-truncated-junit", 3, "NOT RUN", "exit 0 but the JUnit report is unreadable or truncated"),
    ("exit0-zero-tests", 3, "NOT RUN", "exit 0 but the JUnit report records no tests"),
    ("exit0-junit-failures", 1, "FAIL", "exit 0 but the JUnit report records 1 failure(s) and 0 error(s)"),
    ("exit0-no-record", 3, "NOT RUN", "exit 0 but the session record is missing"),
    ("exit0-unfinished-record", 3, "NOT RUN", "exit 0 but the session record is the session never reported its finish"),
    ("exit0-masked-session", 1, "FAIL", "exit 0 masks the session's own exit status 1"),
    ("exit0-stale-report", 1, "FAIL", "exit 0 but the JUnit report does not hold together: the report belongs to"),
    ("exit0-count-mismatch", 1, "FAIL", "exit 0 but the JUnit report does not hold together: it declares 3 tests but lists 2"),
    ("exit0-collected-not-run", 1, "FAIL", "collected and executed tests differ"),
])
def test_exit_zero_without_records_that_agree_is_not_a_pass(verify, fake_pytest, monkeypatch, mode, code, status, detail):
    use_child(monkeypatch, verify, fake_pytest, mode)
    got, target = run(verify)
    assert got == code
    results = load(target, "results.json")
    assert results["status"] == status
    from helpers import runstore

    assert runstore.read_run_status(target)["status"] == status
    gate = check(results, "pytest")
    assert gate["exit_status"] == 0 and gate["status"] == status
    assert gate["detail"].startswith(detail), gate["detail"]


def test_a_failing_static_gate_stops_nothing_and_the_report_says_so(verify, fake_pytest, monkeypatch, capsys):
    """RESULT is the line people and the project's instructions read, so a wrong one must fail a test. Nothing else asserted a
    failing report: every other RESULT assertion is a PASS."""
    use_child(monkeypatch, verify, fake_pytest, "pass")
    calls = []
    for function, gate in (("check_requirements", "deps"), ("check_docs", "docs"), ("check_doc_names", "docnames"),
                           ("check_config", "config")):
        monkeypatch.setattr(verify, function, lambda gate=gate: calls.append(gate) or (gate, gate != "docs", f"{gate} detail"))
    code, _ = run(verify)
    out = capsys.readouterr().out
    assert code == 1 and calls == GATE_ORDER[1:]
    assert "  [FAIL] docs     - docs detail" in out and "  RESULT: FAIL" in out


def test_a_failing_non_pytest_gate_is_recorded_as_such(verify, fake_pytest, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    monkeypatch.setattr(verify, "check_requirements", lambda: ("deps", False, "'pkg' (bare/unpinned package)"))
    code, target = run(verify)
    assert code == 1
    results = load(target, "results.json")
    deps = check(results, "deps")
    assert (deps["status"], deps["exit_status"], deps["detail"]) == ("FAIL", None, "'pkg' (bare/unpinned package)")
    assert check(results, "pytest")["status"] == "PASS" and results["status"] == "FAIL"


def test_the_real_non_pytest_gates_are_recorded_exactly_as_they_report(monkeypatch, fake_pytest, policy_files, tmp_path):
    """No stand-ins for deps/docs/docnames/config: the run records the checkout's real answers unchanged."""
    module = load_gate("act_verify_evidence_real")
    # v0.8.2 Phase 1A-1 R1: this run reads the real checkout, so its candidate identity must exclude the real local-only paths
    # (files/run-temp holds this very test's scratch in a direct run): the synthetic policy carries the real list.
    synthetic = json.loads(policy_files[0].read_text(encoding="utf-8"))
    synthetic["changed"]["local_only"] = module.load_policy()["changed"]["local_only"]
    policy_files[0].write_text(json.dumps(synthetic), encoding="utf-8")
    monkeypatch.setattr(module, "OUTPUTS_ROOT", tmp_path / "outputs")
    monkeypatch.setattr(module, "SCRATCH_ROOT", tmp_path / "vg")
    # The gates read this checkout; the run's own files go to tmp_path, so the link checks start there.
    reserve_run = module.runstore.reserve_run_dir
    monkeypatch.setattr(module.runstore, "reserve_run_dir", lambda root, _base, mode: reserve_run(root, tmp_path, mode))
    monkeypatch.setattr(module, "POLICY_FILE", policy_files[0])
    monkeypatch.setattr(module, "COVERAGE_FILE", policy_files[1])
    use_child(monkeypatch, module, fake_pytest, "pass")
    monkeypatch.setattr(module.GateRun, "preflight_children", lambda self: True)
    monkeypatch.setattr(module.GateRun, "collect", lambda self, selection: True)
    # v0.8.2 Phase 1A-1: the real gate refuses to execute a run against this checkout inside routine verification. Every
    # heavyweight stage of this run is a stand-in (fake pytest child, collection stubbed, a synthetic policy
    # with no journey), so this fresh module instance stands the guard in as well; the audit hook still refuses any real
    # heavyweight launch from this process.
    real = module.routine_context
    names = {name: getattr(real, name) for name in dir(real) if not name.startswith("__")}
    names["refuse_under_routine"] = lambda *args, **kwargs: None
    monkeypatch.setattr(module, "routine_context", types.SimpleNamespace(**names))
    module.main(["--mode", "full"])
    target = next((tmp_path / "outputs").iterdir())
    recorded = {item["name"]: item for item in load(target, "results.json")["checks"]}
    for function, name in (("check_requirements", "deps"), ("check_docs", "docs"),
                           ("check_doc_names", "docnames"), ("check_config", "config")):
        _, ok, detail = getattr(module, function)()
        assert (recorded[name]["status"] == "PASS", recorded[name]["detail"], recorded[name]["exit_status"]) == (ok, detail, None)


# --------------------------------------------------------------------------- #
# The deps check's uv cache (v0.9.0 P04-E3: Windows routine deps uv-cache isolation)
# --------------------------------------------------------------------------- #
def _tree_facts(root: Path) -> dict:
    """Every entry under *root*: relative name -> (kind, size, mtime_ns). The copy's package cache is compared whole."""
    facts = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            st = path.lstat()
            facts[path.relative_to(root).as_posix()] = ("d" if path.is_dir() else "f", st.st_size, st.st_mtime_ns)
    return facts


def _deps_stand_in(module, outcome: str, seen: list):
    """``module.subprocess`` for ``check_requirements``: each uv call records what it was given, writes into the cache it
    was given (as uv does on an interpreter-cache miss), then ends as *outcome* says."""
    def run(command, **kwargs):
        env = kwargs["env"]
        cache = Path(env["UV_CACHE_DIR"])
        seen.append({"command": list(command), "cache": cache, "existed_empty": cache.is_dir() and not any(cache.iterdir()),
                     "offline": env.get("UV_OFFLINE"), "python_cache": Path(env["UV_PYTHON_CACHE_DIR"])})
        (cache / "interpreter-v6" / "bucket").mkdir(parents=True, exist_ok=True)
        (cache / "interpreter-v6" / "bucket" / f"{len(seen)}.msgpack").write_bytes(b"\x80")
        if outcome == "uv-fails":
            return subprocess.CompletedProcess(command, 2, "", "error: The lockfile needs to be updated\n")
        if outcome == "cannot-start":
            raise OSError("uv could not be started")
        if outcome == "interrupted":
            raise KeyboardInterrupt
        return subprocess.CompletedProcess(command, 0, "", "Resolved 1 package\n")

    return types.SimpleNamespace(run=run, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired,
                                 CREATE_NO_WINDOW=getattr(subprocess, "CREATE_NO_WINDOW", 0))


@pytest.mark.parametrize("outcome", ["passes", "uv-fails", "cannot-start", "interrupted"])
def test_the_deps_check_gives_uv_a_private_empty_cache_and_removes_it_whatever_happens(monkeypatch, tmp_path, outcome):
    """Every ``uv lock --check --offline`` of the deps check is given one fresh, empty cache inside the check's own uv
    operation folder -- never the copy's package cache ``env/cache/uv``, never an inherited ``UV_CACHE_DIR`` -- and that
    folder is gone when the check ends: passed, failed (still FAIL, never a pass), unable to start uv, or interrupted.
    (A check killed outright leaves its operation folder, which ``uv_runner.clear_stale_scratch`` clears like any gone
    operation's: ``test_uv_provisioning.py``.)"""
    from act.runtime.env import uv as uv_runner

    module = load_gate("act_verify_evidence_deps_cache")
    root = module.REPO_ROOT
    if uv_runner.uv_problem(root):
        assert module.check_requirements()[1] is False  # no pinned uv: refused before any uv process or folder
        return
    inherited = tmp_path / "inherited-uv-cache"
    monkeypatch.setenv("UV_CACHE_DIR", str(inherited))
    monkeypatch.setenv("UV_NO_CACHE", "0")
    seen: list = []
    monkeypatch.setattr(module, "subprocess", _deps_stand_in(module, outcome, seen))
    scratch = uv_runner.scratch_root(root)
    scratch_before = sorted(os.listdir(scratch)) if scratch.is_dir() else None
    owner_cache = uv_runner.cache_dir(root)
    owner_before = _tree_facts(owner_cache)
    if outcome == "interrupted":
        with pytest.raises(KeyboardInterrupt):
            module.check_requirements()
    else:
        name, ok, detail = module.check_requirements()
        assert name == "deps" and ok is (outcome == "passes"), detail
        if outcome == "uv-fails":
            assert "uv.lock does not match" in detail and "needs to be updated" in detail
        elif outcome == "cannot-start":
            assert "uv could not check it" in detail
    projects = module.uv_projects()
    assert len(seen) == (1 if outcome == "interrupted" else len(projects))
    caches = {row["cache"] for row in seen}
    assert len(caches) == 1
    cache = caches.pop()
    assert cache.name == module.DEPS_UV_CACHE and cache.parent.parent == scratch
    assert cache.parent == seen[0]["python_cache"].parent, "the operation's own folder"
    assert seen[0]["existed_empty"] and all(row["offline"] == "1" and "--offline" in row["command"] for row in seen)
    assert os.path.normcase(str(cache)) not in {os.path.normcase(str(owner_cache)), os.path.normcase(str(inherited))}
    assert not cache.parent.exists(), "the operation folder and its cache are removed"
    assert (sorted(os.listdir(scratch)) if scratch.is_dir() else None) == scratch_before
    assert not inherited.exists()
    assert _tree_facts(owner_cache) == owner_before


def test_a_deps_check_that_cannot_make_its_own_folder_fails_before_any_uv_process(monkeypatch):
    """A tooling folder reached through a link (``uv_runner.tooling_problem``) refuses the operation before anything is
    created: the check reports FAIL -- never a pass, never a crash of the gate -- starts no uv and makes no folder."""
    from act.runtime.env import uv as uv_runner

    module = load_gate("act_verify_evidence_deps_refused")
    root = module.REPO_ROOT
    if uv_runner.uv_problem(root):
        assert module.check_requirements()[1] is False
        return
    seen: list = []
    monkeypatch.setattr(module, "subprocess", _deps_stand_in(module, "passes", seen))
    monkeypatch.setattr(uv_runner, "tooling_problem", lambda r: f"{uv_runner.scratch_root(r)} is reached through a link")
    scratch = uv_runner.scratch_root(root)
    before = sorted(os.listdir(scratch)) if scratch.is_dir() else None
    name, ok, detail = module.check_requirements()
    assert (name, ok) == ("deps", False) and "was not checked" in detail and "through a link" in detail, detail
    assert seen == [] and (sorted(os.listdir(scratch)) if scratch.is_dir() else None) == before


def test_setup_and_repair_keep_the_copy_s_package_cache(tmp_path):
    """The isolation is the deps check's alone: production installation and repair still name ``env/cache/uv``."""
    from act.runtime.env import uv as uv_runner

    root = tmp_path / "ACT"
    with uv_runner.Operation(root) as operation:
        assert uv_runner.environment(root, operation)["UV_CACHE_DIR"] == str(uv_runner.cache_dir(root))
        assert uv_runner.environment(root, operation, offline=True)["UV_CACHE_DIR"] == str(uv_runner.cache_dir(root))
    source = GATE_PATH.read_text(encoding="utf-8")
    check = source[source.index("def check_requirements("):source.index("\ndef ", source.index("def check_requirements("))]
    assert 'env["UV_CACHE_DIR"] = str(isolated)' in check and "uv_runner.Operation(REPO_ROOT)" in check


def test_the_real_deps_check_never_changes_the_copy_s_uv_cache(monkeypatch):
    """Native: the real check with the copy's pinned uv. uv writes its interpreter cache into the private cache it is
    given (always a miss there), the check passes as before, and the copy's whole ``env/cache`` -- package cache and
    archive mirror -- has the same entries, sizes and modification times afterwards; no operation folder is left."""
    from act.runtime.env import uv as uv_runner

    module = load_gate("act_verify_evidence_deps_real")
    root = module.REPO_ROOT
    if uv_runner.uv_problem(root):
        assert module.check_requirements()[1] is False
        return
    real_run, observed = subprocess.run, []

    def observing(command, **kwargs):
        result = real_run(command, **kwargs)
        cache = Path(kwargs["env"]["UV_CACHE_DIR"])
        observed.append((cache, sorted(p.relative_to(cache).as_posix() for p in cache.rglob("*")), result.returncode))
        return result

    monkeypatch.setattr(module, "subprocess", types.SimpleNamespace(
        run=observing, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired,
        CREATE_NO_WINDOW=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
    scratch = uv_runner.scratch_root(root)
    scratch_before = sorted(os.listdir(scratch)) if scratch.is_dir() else None
    owner = root / "env" / "cache"
    before = _tree_facts(owner)
    name, ok, detail = module.check_requirements()
    assert (name, ok) == ("deps", True), detail
    assert _tree_facts(owner) == before
    assert len(observed) == len(module.uv_projects()) and {cache for cache, _, _ in observed} == {observed[0][0]}
    cache, written, _ = observed[0]
    assert cache.parent.parent == scratch and not cache.parent.exists()
    assert any(entry.startswith("interpreter-v") for entry in written), written
    assert (sorted(os.listdir(scratch)) if scratch.is_dir() else None) == scratch_before


def test_a_tree_that_changes_during_the_run_cannot_pass(verify, fake_pytest, fake_repo, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "touch", str(fake_repo / "tracked.txt"))
    code, target = run(verify)
    assert code == 1
    results = load(target, "results.json")
    assert check(results, "pytest")["status"] == "PASS" and results["status"] == "FAIL"
    tree = check(results, "tree")
    assert tree["status"] == "FAIL" and "changed during the run" in tree["detail"]
    assert results["identity"]["start_end_match"] is False


def test_an_unavailable_fingerprint_blocks_the_run_before_any_test(verify, fake_pytest, monkeypatch, tmp_path):
    """Nothing could be said about what was tested, so an hour is not spent testing it."""
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "no-such-git-dir"))  # every git call now fails, as without a checkout
    monkeypatch.setattr(verify, "_pytest_command", lambda junit, **kw: pytest.fail("pytest was started"))
    code, target = run(verify)
    assert code == 2
    results = load(target, "results.json")
    assert results["status"] == "BLOCKED"
    gate = check(results, "source-identity")
    assert gate["status"] == "BLOCKED" and gate["detail"].startswith("fingerprint unavailable")


# --------------------------------------------------------------------------- #
# Runs that do not finish are INCOMPLETE, never PASS
# --------------------------------------------------------------------------- #
def test_output_is_on_disk_while_pytest_is_still_running(verify, fake_pytest, monkeypatch, tmp_path):
    go = tmp_path / "go"
    use_child(monkeypatch, verify, fake_pytest, "wait", str(go))
    from helpers import runstore

    outcome = {}
    worker = threading.Thread(target=lambda: outcome.setdefault("code", verify.main(["--mode", "full"])))
    worker.start()
    try:
        assert wait_for(lambda: bool(run_dirs(verify))), "the run never reserved a directory"
        target = run_dirs(verify)[0]
        assert wait_for(lambda: "..partial-progress" in log_text(target, "logs/pytest.log")), "output was not streamed"
        assert "first streamed line" in log_text(target, "logs/pytest.log")
        assert "pytest child started" in log_text(target, "logs/verify.log")
        assert (target / "INCOMPLETE.json").is_file() and not (target / "results.json").exists()
        marker = load(target, "INCOMPLETE.json")
        assert marker["current_gate"] == "pytest" and marker["lifecycle"] == "running"
        assert runstore.read_run_status(target)["status"] == "INCOMPLETE"
    finally:
        go.write_text("go", encoding="utf-8")
        worker.join(timeout=60)
    assert outcome["code"] == 0
    assert runstore.read_run_status(target)["status"] == "PASS"


def test_an_interrupted_run_stops_its_child_and_is_recorded_as_incomplete(verify, fake_pytest, monkeypatch, capsys):
    use_child(monkeypatch, verify, fake_pytest, "forever")
    from helpers import runstore

    def interrupt_once_streaming():
        def streaming():
            dirs = run_dirs(verify)
            return bool(dirs) and "still running" in log_text(dirs[0], "logs/pytest.log")
        if wait_for(streaming):
            _thread.interrupt_main()

    trigger = threading.Thread(target=interrupt_once_streaming)
    trigger.start()
    try:
        code = verify.main(["--mode", "full"])
    finally:
        trigger.join(timeout=60)
    target = run_dirs(verify)[0]
    assert code == 130
    assert runstore.read_run_status(target)["status"] == "INCOMPLETE"
    assert not (target / "results.json").exists()
    marker = load(target, "INCOMPLETE.json")
    assert (marker["status"], marker["reason"], marker["current_gate"], marker["lifecycle"]) == (
        "INCOMPLETE", "interrupted (KeyboardInterrupt)", "pytest", "interrupted")
    verify_log = log_text(target, "logs/verify.log")
    assert "INTERRUPTED (KeyboardInterrupt) during gate pytest" in verify_log
    assert "still running" in log_text(target, "logs/pytest.log")  # partial diagnostics are kept
    assert "INCOMPLETE" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# v0.9.0 P04-E2: SIGTERM and SIGHUP are interruptions (POSIX)
# --------------------------------------------------------------------------- #
def _posix_signals_or_windows(verify) -> bool:
    """True on POSIX. On Windows the kill-on-close Job ends a stopped gate's tree, SIGHUP does not exist and SIGTERM
    cannot be caught, so the gate installs nothing: that is checked and the test has nothing more to prove."""
    if sys.platform != "win32":
        return True
    assert verify.TERMINATION_SIGNALS == () and not hasattr(signal, "SIGHUP")
    return False


def _child_pid(target: Path) -> int:
    line = next(l for l in log_text(target, "logs/verify.log").splitlines() if "pytest child started, pid" in l)
    return int(line.split(" pid ", 1)[1].split(",", 1)[0])


def _gone(pid: int) -> bool:
    def check() -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        return False
    return wait_for(check, timeout=15)


def _signal_once_streaming(verify, signum: int, done: threading.Event) -> None:
    """Deliver ``signum`` to the main thread once the child streams. Without a handler of the gate's own, interrupt_main
    does nothing (SIG_DFL): Ctrl-C then ends the run, so the test fails rather than waits for the child's minute."""
    def streaming():
        dirs = run_dirs(verify)
        return bool(dirs) and "still running" in log_text(dirs[0], "logs/pytest.log")
    if wait_for(streaming):
        _thread.interrupt_main(signum)
        if not done.wait(30):
            _thread.interrupt_main()


@pytest.mark.parametrize("name", ["SIGTERM", "SIGHUP"])
def test_a_termination_signal_stops_the_child_and_is_recorded_as_interrupted(verify, fake_pytest, monkeypatch, capsys,
                                                                            name):
    """SIGTERM and SIGHUP reach the stop Ctrl-C reaches: the child is stopped, the run is INCOMPLETE with its partial
    diagnostics and names its signal, and the exit status is 128 plus the signal's number. The gate's handlers are its
    own only while the run lasts, and Ctrl-C's handler is never replaced."""
    if not _posix_signals_or_windows(verify):
        return
    signum = getattr(signal, name)
    before = {number: signal.getsignal(number) for number in verify.TERMINATION_SIGNALS}
    interrupt_handler = signal.getsignal(signal.SIGINT)
    use_child(monkeypatch, verify, fake_pytest, "forever")
    from helpers import runstore

    done = threading.Event()
    trigger = threading.Thread(target=_signal_once_streaming, args=(verify, signum, done))
    trigger.start()
    try:
        code = verify.main(["--mode", "full"])
    finally:
        done.set()
        trigger.join(timeout=60)
    target = run_dirs(verify)[0]
    assert code == 128 + signum
    assert runstore.read_run_status(target)["status"] == "INCOMPLETE" and not (target / "results.json").exists()
    marker = load(target, "INCOMPLETE.json")
    assert (marker["status"], marker["reason"], marker["current_gate"], marker["lifecycle"]) == (
        "INCOMPLETE", f"interrupted ({name})", "pytest", "interrupted")
    assert f"INTERRUPTED ({name}) during gate pytest" in log_text(target, "logs/verify.log")
    assert "still running" in log_text(target, "logs/pytest.log")
    assert _gone(_child_pid(target)), "the child outlived the gate's stop"
    assert f"INCOMPLETE - interrupted by {name}" in capsys.readouterr().err
    assert {number: signal.getsignal(number) for number in verify.TERMINATION_SIGNALS} == before
    assert signal.getsignal(signal.SIGINT) is interrupt_handler


@pytest.mark.parametrize("first", ["SIGINT", "SIGTERM"])
def test_a_signal_arriving_while_the_tree_is_stopped_never_cuts_the_stop_short(verify, fake_pytest, monkeypatch, first):
    """A second SIGTERM or SIGHUP, delivered inside the stop of the tree that one interruption started (Ctrl-C's or a
    termination signal's), is noted in the log and ignored, so the stop and the record always finish; the run keeps the
    first interruption's name and status."""
    if not _posix_signals_or_windows(verify):
        return
    use_child(monkeypatch, verify, fake_pytest, "forever")
    original = verify.winproc._stop_tree
    delivered = []

    def stop_tree(proc, job, *, kill_wait):
        for later in (signal.SIGTERM, signal.SIGHUP):
            _thread.interrupt_main(later)
            delivered.append(later)
        for _ in range(10000):  # the main thread runs a pending handler at its next check, here, inside the stop
            pass
        return original(proc, job, kill_wait=kill_wait)

    monkeypatch.setattr(verify.winproc, "_stop_tree", stop_tree)
    done = threading.Event()
    trigger = threading.Thread(target=_signal_once_streaming, args=(verify, getattr(signal, first), done))
    trigger.start()
    try:
        code = verify.main(["--mode", "full"])
    finally:
        done.set()
        trigger.join(timeout=60)
    target = run_dirs(verify)[0]
    cause = "KeyboardInterrupt" if first == "SIGINT" else first
    assert code == (130 if first == "SIGINT" else 128 + signal.SIGTERM)
    assert load(target, "INCOMPLETE.json")["reason"] == f"interrupted ({cause})"
    assert delivered and _gone(_child_pid(target)), "the stop was cut short"
    assert "SIGTERM, SIGHUP received while the run was stopping or sealed" in log_text(target, "logs/verify.log")


def test_a_termination_signal_before_any_stage_leaves_an_incomplete_run_and_nothing_running(verify, fake_pytest,
                                                                                             monkeypatch):
    """Partial initialization: SIGTERM while the run is still preparing (no stage child exists yet) is recorded as an
    interruption of that gate; nothing is started afterwards."""
    if not _posix_signals_or_windows(verify):
        return
    use_child(monkeypatch, verify, fake_pytest, "pass")

    def preflight_children(self):
        _thread.interrupt_main(signal.SIGTERM)
        for _ in range(10000):
            pass
        return True

    monkeypatch.setattr(verify.GateRun, "preflight_children", preflight_children)
    code, target = run(verify)
    assert code == 128 + signal.SIGTERM
    marker = load(target, "INCOMPLETE.json")
    assert (marker["reason"], marker["lifecycle"]) == ("interrupted (SIGTERM)", "interrupted")
    assert "child started" not in log_text(target, "logs/verify.log")


def test_a_normal_run_holds_the_termination_handlers_only_while_it_runs(verify, fake_pytest, monkeypatch):
    """Normal completion is unchanged: PASS, exit 0, and the handlers that were there before the run are back after it."""
    if not _posix_signals_or_windows(verify):
        return
    use_child(monkeypatch, verify, fake_pytest, "pass")
    before = {number: signal.getsignal(number) for number in verify.TERMINATION_SIGNALS}
    interrupt_handler = signal.getsignal(signal.SIGINT)
    during = {}

    def preflight_children(self):
        during.update({number: signal.getsignal(number) for number in verify.TERMINATION_SIGNALS})
        return True

    monkeypatch.setattr(verify.GateRun, "preflight_children", preflight_children)
    code, target = run(verify)
    assert code == 0 and load(target, "results.json")["status"] == "PASS"
    assert set(during) == set(before) and all(during[n] not in (before[n], signal.SIG_DFL, signal.SIG_IGN) for n in during)
    assert {number: signal.getsignal(number) for number in verify.TERMINATION_SIGNALS} == before
    assert signal.getsignal(signal.SIGINT) is interrupt_handler


def test_an_unexpected_error_keeps_its_traceback_and_leaves_the_run_incomplete(verify, fake_pytest, monkeypatch):
    use_child(monkeypatch, verify, fake_pytest, "pass")
    from helpers import runstore

    def broken_gate():
        raise RuntimeError("synthetic gate crash")

    monkeypatch.setattr(verify, "check_docs", broken_gate)
    with pytest.raises(RuntimeError, match="synthetic gate crash"):
        verify.main(["--mode", "full"])
    target = run_dirs(verify)[0]
    assert runstore.read_run_status(target)["status"] == "INCOMPLETE"
    marker = load(target, "INCOMPLETE.json")
    assert marker["reason"] == "error: RuntimeError: synthetic gate crash" and marker["current_gate"] == "docs"
    verify_log = log_text(target, "logs/verify.log")
    assert "Traceback (most recent call last):" in verify_log and "synthetic gate crash" in verify_log
    assert "check pytest: PASS" in verify_log


def test_a_run_killed_outright_reads_incomplete(fake_repo, fake_pytest, policy_files, tmp_path):
    wrapper = tmp_path / "killable_run.py"
    wrapper.write_text(KILLABLE_RUN, encoding="utf-8")
    root = fake_repo / "files" / "dev-work" / "verification-gate" / "outputs"
    proc = subprocess.Popen([sys.executable, str(wrapper), str(GATE_PATH), str(fake_repo), str(policy_files[0]),
                             str(policy_files[1]), str(fake_pytest)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    child_pid = None
    target = None
    try:
        def streaming():
            nonlocal target
            found = list(root.iterdir()) if root.is_dir() else []
            target = found[0] if found else None
            return target is not None and "still running" in log_text(target, "logs/pytest.log")
        assert wait_for(streaming), "the run never started"
        line = next(l for l in log_text(target, "logs/verify.log").splitlines() if "pytest child started, pid" in l)
        child_pid = int(line.split(" pid ", 1)[1].split(",", 1)[0])
    finally:
        proc.kill()
        proc.wait(timeout=30)
        if child_pid is not None and sys.platform != "win32":  # on Windows the job went with the gate
            try:
                os.kill(child_pid, signal.SIGTERM)
            except OSError:
                pass
    assert not (target / "results.json").exists()
    marker = load(target, "INCOMPLETE.json")
    assert marker["reason"] == "started; no normal completion has been recorded"
    assert marker["current_gate"] == "pytest"
    from helpers import runstore

    assert runstore.read_run_status(target)["status"] == "INCOMPLETE"


# --------------------------------------------------------------------------- #
# The tested-tree fingerprint
# --------------------------------------------------------------------------- #
def test_the_fingerprint_tracks_working_tree_bytes_and_new_test_files_only(fake_repo):
    module = load_gate("act_verify_evidence_fingerprint")
    first = module.tree_fingerprint(fake_repo)
    assert first["available"] and module.tree_fingerprint(fake_repo)["sha256"] == first["sha256"]
    assert first["tracked_files"] == 3 and first["untracked_in_scope"] == []

    (fake_repo / "files" / "run-temp").mkdir(parents=True)
    (fake_repo / "files" / "run-temp" / "scratch.txt").write_text("scratch", encoding="utf-8")
    (fake_repo / "notes.txt").write_text("local note", encoding="utf-8")
    assert module.tree_fingerprint(fake_repo)["sha256"] == first["sha256"], "out-of-scope untracked files counted"

    (fake_repo / "tests" / "test_new.py").write_text("def test_new():\n    pass\n", encoding="utf-8")
    with_new_test = module.tree_fingerprint(fake_repo)
    assert with_new_test["sha256"] != first["sha256"]
    assert with_new_test["untracked_in_scope"] == ["tests/test_new.py"]

    (fake_repo / "tracked.txt").write_text("edited\n", encoding="utf-8")
    edited = module.tree_fingerprint(fake_repo)
    assert edited["sha256"] not in (first["sha256"], with_new_test["sha256"])
    assert any(line.endswith("tracked.txt") for line in edited["dirty_tracked"])

    (fake_repo / "tracked.txt").unlink()
    deleted = module.tree_fingerprint(fake_repo)
    assert deleted["deleted_tracked"] == ["tracked.txt"] and deleted["sha256"] != edited["sha256"]


def test_the_fingerprint_reports_when_it_is_unavailable(monkeypatch, tmp_path):
    module = load_gate("act_verify_evidence_unavailable")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))  # never discover an enclosing checkout
    fingerprint = module.tree_fingerprint(tmp_path)
    assert fingerprint["available"] is False and fingerprint["error"]


def test_an_untracked_gate_helper_changes_the_policy_digest_even_below_an_ignored_parent(tmp_path):
    """New canonical files under the once wholly-ignored files/dev-work must be inputs, not invisible local files."""
    module = load_gate("act_verify_evidence_helper")
    root = (tmp_path / "repo").resolve()
    (root / "files" / "dev-work" / "verification-gate").mkdir(parents=True)
    (root / ".gitignore").write_text(
        "files/dev-work/*\n!files/dev-work/verification-gate/\nfiles/dev-work/verification-gate/outputs/\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    first = module.tree_fingerprint(root)
    (root / "files" / "dev-work" / "verification-gate" / "new_helper.py").write_text("x = 1\n", encoding="utf-8")
    second = module.tree_fingerprint(root)
    assert second["policy_digest"] != first["policy_digest"] and second["test_digest"] == first["test_digest"]
    outputs = root / "files" / "dev-work" / "verification-gate" / "outputs" / "some-run"
    outputs.mkdir(parents=True)
    (outputs / "results.json").write_text("{}", encoding="utf-8")
    assert module.tree_fingerprint(root)["sha256"] == second["sha256"], "a run's own output entered the fingerprint"
    (root / "files" / "dev-work" / "other.txt").write_text("ignored", encoding="utf-8")
    assert module.tree_fingerprint(root)["sha256"] == second["sha256"]


def test_each_class_of_file_moves_only_its_own_digest(tmp_path):
    """Documentation is separate on purpose, so a docs-only commit can truthfully carry code evidence forward (plan §13.3)."""
    module = load_gate("act_verify_evidence_classes")
    root = (tmp_path / "repo").resolve()
    files = {"scripts/app.py": "source_digest", "tests/test_x.py": "test_digest", "tests/pytest.ini": "policy_digest",
             "env/uv.lock": "locks_digest", "md-instructions/Handoff.md": "docs_digest", "stray.txt": "other_digest"}
    for relative in files:
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text("one\n", encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "fixture")
    keys = set(files.values())
    before = module.tree_fingerprint(root)
    for relative, key in files.items():
        (root / relative).write_text("two\n", encoding="utf-8")
        after = module.tree_fingerprint(root)
        assert {k for k in keys if before[k] != after[k]} == {key}, relative
        (root / relative).write_text("one\n", encoding="utf-8")
