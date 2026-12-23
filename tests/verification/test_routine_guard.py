"""The routine verification guard (v0.8.2 simplification, 2026-11-27; GATE.md "Routine guard").

What routine verification must still guarantee, after the launch interception and per-child accounting were retired:

* the marker reaches every ordinary child through the environment, and a real heavyweight entrypoint refuses under it;
* ambient real-engine opt-ins are scrubbed before any test module is imported;
* a refused effect fails the test that caused it even when the test swallowed the refusal, and fails the session;
* network and desktop hand-offs are refused in-process; nothing grants a heavyweight effect;
* every refusing entrypoint checks the marker in its own bytes, so a copy anywhere refuses as the original does;
* the synthetic gate fixture exception covers a declared disposable tree only;
* the marker contract is one file beside the guard (``tests/support/routine_context.py``, v0.9.0 P07-A), and every program that
  loads it by path names that file.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

import routine_effects as effects
from gate_locator import GATE_DIR, REPO_ROOT, load_gate

GATE = "files/dev-work/verification-gate/"
context = effects.context

INNER = '''
import os, socket, subprocess, sys
import routine_effects

def test_marker_reaches_a_child():
    out = subprocess.run([sys.executable, "-c", "import os; print(os.environ.get('ACT_VERIFY_CONTEXT'))"],
                         capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "routine"

def test_opt_in_was_scrubbed():
    assert "ACT_KOKORO_REAL" not in os.environ and "ACT_P2_EVIDENCE" not in os.environ

def test_a_real_entrypoint_refuses_in_a_child():
    runner = os.path.join(os.environ["ACT_TEST_REPO"], "files", "dev-work", "verification-gate", "acceptance_runner.py")
    out = subprocess.run([sys.executable, runner, "--only", "x"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 2 and "refused" in out.stderr, (out.returncode, out.stderr[-400:])

def test_swallowed_refusal():
    try:
        socket.getaddrinfo("example.invalid", 80)
    except PermissionError:
        pass
'''


def test_the_guard_marks_children_scrubs_opt_ins_and_fails_a_swallowed_refusal(tmp_path):
    """One real pytest child session with this repository's conftest: three behaviours pass, the swallowed refusal fails
    its own test, and the session exits non-zero."""
    inner = tmp_path / "test_inner.py"
    inner.write_text(textwrap.dedent(INNER), encoding="utf-8")
    junit = tmp_path / "inner.xml"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("PYTEST_", "ACT_VERIFY_"))}
    env.update(ACT_KOKORO_REAL="1", ACT_P2_EVIDENCE=str(tmp_path / "x"), ACT_TEST_REPO=str(REPO_ROOT),
               PYTHONPATH=os.pathsep.join([str(REPO_ROOT / "tests"), str(REPO_ROOT / "tests" / "support")]))
    result = subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", str(inner), "-q", "-p", "no:cacheprovider",
                             f"--basetemp={tmp_path / 'bt'}", f"--junitxml={junit}"],
                            cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=300)
    assert result.returncode == 1, result.stdout[-2000:]
    import xml.etree.ElementTree as ET

    cases = {case.get("name"): case for case in ET.parse(junit).getroot().iter("testcase")}
    failed = {name for name, case in cases.items() if case.find("failure") is not None or case.find("error") is not None}
    assert set(cases) >= {"test_marker_reaches_a_child", "test_opt_in_was_scrubbed", "test_a_real_entrypoint_refuses_in_a_child",
                          "test_swallowed_refusal"}, sorted(cases)
    assert failed == {"test_swallowed_refusal"}, result.stdout[-2000:]


GRANT_INNER = """
import json, os, subprocess, sys

import routine_effects

ACT_EFFECTS = {"test_declared": ("scaling",)}


def test_declared():
    child = subprocess.run([sys.executable, "-c", "import os; print(os.environ.get('ACT_VERIFY_GRANTED_EFFECTS', ''))"],
                           capture_output=True, text=True, timeout=60).stdout.strip()
    with open(os.environ["GRANT_PROBE_OUT"], "w", encoding="utf-8") as out:
        json.dump({"admitted": routine_effects.admitted("scaling"),
                   "in_environment": os.environ.get(routine_effects.GRANTED_ENV, ""), "child_sees": child}, out)
"""


def test_a_granted_session_keeps_its_grant_to_itself_and_no_child_inherits_it(tmp_path):
    """v0.9.0 P01-B (P01-A obligation, found by an inert probe): a grant in a pytest session's environment used to stay
    there, so every child it started -- a nested pytest session among them -- inherited it and admitted its own declared
    nodes. The session now takes it out of the environment at install: its own declared node is still admitted (a full
    run's pytest stage works as before), and nothing it starts sees the grant. Inert: ``admitted`` is only asked."""
    inner = tmp_path / "test_grant_inner.py"
    inner.write_text(textwrap.dedent(GRANT_INNER), encoding="utf-8")
    probe = tmp_path / "probe.json"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("PYTEST_", "ACT_VERIFY_"))}
    env.update(ACT_VERIFY_GRANTED_EFFECTS="scaling", GRANT_PROBE_OUT=str(probe),
               PYTHONPATH=os.pathsep.join([str(REPO_ROOT / "tests"), str(REPO_ROOT / "tests" / "support")]))
    result = subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", str(inner), "-q", "-p", "no:cacheprovider",
                             f"--basetemp={tmp_path / 'bt'}"], cwd=REPO_ROOT, env=env, capture_output=True, text=True,
                            timeout=300)
    assert result.returncode == 0, result.stdout[-2000:]
    seen = json.loads(probe.read_text(encoding="utf-8"))
    assert seen["admitted"] is True, "the session that was given the grant still has it for its declared node"
    assert seen["in_environment"] == "" and seen["child_sees"] == "", seen


def test_network_and_desktop_hand_offs_are_refused_in_process_and_nothing_is_admitted():
    with effects.expected_refusals("external-network"):
        with pytest.raises(effects.EffectRefused):
            socket.getaddrinfo("example.invalid", 443)
    with effects.expected_refusals("external-network"):
        with pytest.raises(effects.EffectRefused):
            socket.create_connection(("192.0.2.1", 9), timeout=1)
    if hasattr(os, "startfile"):
        with effects.expected_refusals("native-desktop"):
            with pytest.raises(effects.EffectRefused):
                os.startfile(str(REPO_ROOT / "README.md"))
    with effects.expected_refusals("real-engine"):
        with pytest.raises(effects.EffectRefused):
            effects.require("real-engine", "a declared boundary")
    assert not any(effects.admitted(effect) for effect in effects.EFFECTS)
    listener = socket.socket()
    try:
        listener.bind(("127.0.0.1", 0))  # loopback stays usable
    finally:
        listener.close()


def test_check_operation_refuses_under_the_marker_and_the_synthetic_exception_needs_a_declared_disposable_tree(tmp_path):
    with effects.expected_refusals("native-desktop"), pytest.raises(PermissionError):
        context.check_operation("native-desktop", "a test of the boundary")
    tree = tmp_path / "tree"
    (tree / GATE).mkdir(parents=True)
    stand_in = GATE + "acceptance_runner.py"
    argv = [sys.executable, str(tree / stand_in)]
    assert context.synthetic_fixture(tree) is None
    with effects.expected_refusals("native-desktop"), pytest.raises(PermissionError):
        context.check_operation("native-desktop", "undeclared", root=tree, stand_in=stand_in, argv=argv)
    (tree / context.SYNTHETIC_DECLARATION).write_text(json.dumps({"format": context.SYNTHETIC_FORMAT, "root": str(tree)}),
                                                      encoding="utf-8")
    assert context.synthetic_fixture(tree) is not None
    context.check_operation("native-desktop", "declared stand-in", root=tree, stand_in=stand_in, argv=argv)
    with effects.expected_refusals("native-desktop"), pytest.raises(PermissionError):  # nothing else is admitted
        context.check_operation("native-desktop", "other", root=tree, stand_in=stand_in, argv=[sys.executable, "x.py"])
    assert context.synthetic_fixture(REPO_ROOT) is None  # the marked checkout is never synthetic
    assert context.synthetic_fixture(tmp_path, environ={}) is None  # outside routine verification nothing is synthetic


def test_only_a_declared_synthetic_fixture_routes_only_the_frozen_windows_scenarios_on_this_host(tmp_path):
    """Revision 47's ``host_scenarios`` (checked independently in Revision 48): a valid synthetic declaration inside
    routine verification may name only the frozen Windows scenarios; any other name, a malformed value, a tree that is
    not a valid fixture, the marked checkout and anything outside routine verification route nothing on this host."""
    known = ("m4b-scaling", "edge-low-memory")
    tree = tmp_path / "tree"
    tree.mkdir()

    def declare(names) -> frozenset:
        (tree / context.SYNTHETIC_DECLARATION).write_text(json.dumps(
            {"format": context.SYNTHETIC_FORMAT, "root": str(tree), "host_scenarios": names}), encoding="utf-8")
        return context.synthetic_host_scenarios(tree, known)

    assert context.synthetic_host_scenarios(tree, known) == frozenset(), "undeclared"
    assert declare(list(known)) == frozenset(known)
    assert declare(["m4b-scaling"]) == {"m4b-scaling"}
    for invalid in (["m4b-scaling", "fresh-windows"], ["bogus"], "m4b-scaling", [1], {"m4b-scaling": True}):
        assert declare(invalid) == frozenset(), invalid
    declare(list(known))
    assert context.synthetic_host_scenarios(tree, known, environ={}) == frozenset(), "outside routine verification"
    assert context.synthetic_host_scenarios(REPO_ROOT, known) == frozenset(), "the marked checkout"
    (tree / context.SYNTHETIC_DECLARATION).write_text(json.dumps(
        {"format": context.SYNTHETIC_FORMAT, "root": str(tmp_path), "host_scenarios": list(known)}), encoding="utf-8")
    assert context.synthetic_host_scenarios(tree, known) == frozenset(), "a declaration naming another tree"


def _admissible_driver() -> str:
    (entry,) = context.ADMISSIBLE_DRIVERS
    return entry


#: v0.9.0 P04-B/C-R5-A2: the grant holder's declaration, published by a granted pytest process for its direct children.
HOLDER = "ACT_VERIFY_GRANT_HOLDER"


def _holder(pid: int | None = None, effects: str = "real-app-launch") -> str:
    return f"{os.getpid() if pid is None else pid}:{effects}"


def _admission(folder: Path, program, *, entry: str | None = None, effect: str = "real-app-launch",
               parent: int | None = None, token: str | None = None, issued: float | None = None) -> Path:
    """An admission as ``routine_effects.admit_child`` writes it, written by hand (a routine test is granted nothing, so it
    cannot issue one itself): exactly what an ungranted process can forge with plain file operations."""
    token = token or os.urandom(16).hex()
    path = folder / f"{context.ADMISSION_PREFIX}{token}.json"
    path.write_text(json.dumps({"format": context.ADMISSION_FORMAT, "token": token, "entry": entry or _admissible_driver(),
                                "effect": effect, "program": os.path.realpath(program),
                                "parent": os.getpid() if parent is None else parent,
                                "issued": time.time() if issued is None else issued}),
                    encoding="utf-8")
    return path


def test_only_the_marked_checkouts_registered_driver_is_admitted_and_only_on_its_parents_admission(tmp_path):
    """v0.9.0 P04-B/C-R5-A (D-R4-7): a full run grants a node's declared effects to its own pytest process only, while the
    routine marker reaches every child, so the real GUI driver refused itself in every route. A granted node now issues
    its one driver a one-time admission. Positive control: the marked checkout's own registered driver, on an unexpired
    admission its parent issued, the parent declaring itself the holder of that effect (R5-A2). Negative controls: every
    other driver, effect, issuer, holder, place, age or name; outside routine verification there is nothing to admit;
    and a routine test, granted nothing, cannot issue one."""
    entry = _admissible_driver()
    assert context.ADMISSIBLE_DRIVERS == {entry: "real-app-launch"} == {entry: context.LAUNCH_ROOTS[entry]}
    assert getattr(context, "HOLDER_ENV", None) == HOLDER
    driver = REPO_ROOT / entry
    env = {context.CONTEXT_ENV: context.ROUTINE, context.ROOT_ENV: str(REPO_ROOT), context.DISPOSABLE_ENV: str(tmp_path),
           HOLDER: _holder()}
    good = _admission(tmp_path, driver)

    def problem(origin=driver, effect="real-app-launch", admission=good, parent=None, environ=None, now=None):
        return context.admission_problem(origin, effect, admission, parent=os.getpid() if parent is None else parent,
                                         environ=env if environ is None else environ, now=now)

    assert problem() is None
    other = "issued for another driver, effect or process"
    assert problem(parent=os.getpid() + 100000) == "the grant holder is not this driver's parent", \
        "issued by another process than the driver's parent"
    assert problem(admission=_admission(tmp_path, driver, parent=os.getpid() + 100000)) == other, \
        "the record names another issuer than the holder"
    assert problem(admission=_admission(tmp_path, driver, effect="native-desktop"), effect="native-desktop") \
        == "not a registered driver of native-desktop"
    assert problem(admission=_admission(tmp_path, driver, effect="native-desktop")) == other
    runner = REPO_ROOT / GATE / "acceptance_runner.py"
    assert problem(origin=runner, admission=_admission(tmp_path, runner, entry=GATE + "acceptance_runner.py")) \
        == "not a registered driver of real-app-launch", "a refusing root that is not an admissible driver"
    copy = tmp_path / "copy" / entry
    copy.parent.mkdir(parents=True)
    copy.write_text("", encoding="utf-8")
    assert problem(origin=copy, admission=_admission(tmp_path, copy)) == "not the marked checkout's own driver"
    assert problem(environ={**env, context.DISPOSABLE_ENV: str(tmp_path / "elsewhere")}) \
        == "outside the session's disposable roots"
    assert problem(now=time.time() + context.ADMISSION_TTL_S + 1) == "expired"
    assert problem(admission=_admission(tmp_path, driver, issued=time.time() - context.ADMISSION_TTL_S - 1)) == "expired"
    assert problem(admission=_admission(tmp_path, driver, issued=time.time() + 60)) == "expired", "dated in the future"
    renamed = good.with_name(f"{context.ADMISSION_PREFIX}{'0' * 32}.json")
    shutil.copyfile(good, renamed)
    assert problem(admission=renamed) == other, "its name and its token disagree"
    assert problem(admission=tmp_path / "admission.json") == "not an admission"
    assert problem(admission=tmp_path / f"{context.ADMISSION_PREFIX}{'1' * 32}.json") \
        == "not a regular file (or already used)"
    assert problem(environ={key: value for key, value in env.items() if key != context.CONTEXT_ENV}) \
        == "not inside routine verification"
    # R5-A2 holder binding: the driver's parent must declare itself the holder of exactly this effect.
    assert problem(environ={key: value for key, value in env.items() if key != HOLDER}) == "no grant holder declared"
    for malformed in ("", "abc", str(os.getpid()), f":{'real-app-launch'}", f"x{os.getpid()}:real-app-launch",
                      f"{os.getpid()}:", f"{os.getpid()}:real-app-launch:extra", f"-{os.getpid()}:real-app-launch"):
        assert problem(environ={**env, HOLDER: malformed}) == "a malformed grant holder", malformed
    assert problem(environ={**env, HOLDER: _holder(os.getpid() + 100000)}) == "the grant holder is not this driver's parent"
    assert problem(environ={**env, HOLDER: _holder(effects="native-desktop")}) \
        == "the grant holder does not hold real-app-launch"
    assert problem(environ={**env, HOLDER: _holder(effects="native-desktop,real-app-launch")}) is None
    issued = tmp_path / "issued"
    with effects.expected_refusals("real-app-launch"), pytest.raises(effects.EffectRefused):
        effects.admit_child("real-app-launch", driver, issued)
    assert not issued.exists(), "refused before anything was written"


ADMITTED_STAND_IN = '''
import importlib.util, json, os, subprocess, sys, time

spec = importlib.util.spec_from_file_location("act_gate_routine_context", sys.argv[1])
context = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context)
at = float(os.environ.get("STAND_IN_AT") or 0)
while time.time() < at:
    pass
context.refuse_under_routine("stand-in", "real-app-launch", [], admission=sys.argv[2])
print("STARTED", "marker=" + (os.environ.get("ACT_VERIFY_CONTEXT") or "-"),
      "grant=" + (os.environ.get("ACT_VERIFY_GRANTED_EFFECTS") or "-"),
      "holder=" + (os.environ.get("ACT_VERIFY_GRANT_HOLDER") or "-"), flush=True)
mode = sys.argv[3:]
if mode == ["pass-it-on"]:  # the same admission, to its own child
    again = subprocess.run([sys.executable, "-I", sys.argv[0], sys.argv[1], sys.argv[2]], capture_output=True, text=True,
                           timeout=60)
    print("CHILD", again.returncode, flush=True)
    print("CHILD-REASON", again.stderr.strip()[-300:], file=sys.stderr, flush=True)
elif mode == ["forge-for-its-child"]:  # a fresh record naming itself, written by hand, for its own child
    token = os.urandom(16).hex()
    path = os.path.join(os.path.dirname(sys.argv[2]), "act-admission-%s.json" % token)
    with open(path, "w", encoding="utf-8") as out:
        json.dump({"format": "act-child-admission/1", "token": token, "entry": "tests/support/macos_gui_driver" + ".py",
                   "effect": "real-app-launch", "program": os.path.realpath(sys.argv[0]), "parent": os.getpid(),
                   "issued": time.time()}, out)
    again = subprocess.run([sys.executable, "-I", sys.argv[0], sys.argv[1], path], capture_output=True, text=True,
                           timeout=60)
    print("CHILD", again.returncode, flush=True)
    print("CHILD-REASON", again.stderr.strip()[-300:], file=sys.stderr, flush=True)
'''


def _stand_in_tree(tmp_path: Path) -> tuple[Path, Path]:
    """An inert stand-in at the registered driver's place in a disposable tree the tests mark as the checkout."""
    tree = tmp_path / "tree"
    stand_in = tree / _admissible_driver()
    stand_in.parent.mkdir(parents=True)
    stand_in.write_text(textwrap.dedent(ADMITTED_STAND_IN), encoding="utf-8")
    return tree, stand_in


def _bare_env() -> dict:
    return {key: value for key, value in os.environ.items() if not key.startswith(("PYTEST_", "ACT_VERIFY_"))}


def _stand_in_python() -> str:
    """The interpreter an inert driver stand-in starts on (v0.9.0 P04-B/C-R5-B1). On Windows a virtual environment's
    ``python.exe`` is a launcher that starts the real interpreter as its own child, so a stand-in started through
    ``sys.executable`` has the launcher, not this process, as its parent, and the direct-parent check refused it before
    anything else was judged (R5-B). There the stand-in starts directly on the environment's base interpreter, the owned
    managed Python; it runs with ``-I`` on the standard library alone. Everywhere else, and for every pytest process,
    nothing changes."""
    if sys.platform == "win32" and sys.prefix != sys.base_prefix:
        return getattr(sys, "_base_executable", "") or sys.executable
    return sys.executable


#: Why a spent admission is refused: its one use is gone (the claim, or the consumed file), never its parent.
ALREADY_USED = "already used"
#: Why a driver's own child is refused: the driver dropped the holder declaration once it was admitted.
NO_HOLDER = "no grant holder declared"


def test_an_admission_starts_its_driver_once_and_nothing_else(tmp_path):
    """The consuming half, end to end on an inert stand-in at the registered driver's place in a disposable marked tree,
    this test playing the granted parent (it declares itself the holder in the child's environment): with no admission,
    or one another process issued, it refuses (exit 2) and the admission is kept; on its parent's admission it starts
    once and consumes it, with the marker kept and no grant or holder left in its own environment; a second start, its
    own child on the same admission, and its own child on a record it forges are all refused; a stand-in outside the
    marked tree is refused."""
    tree, stand_in = _stand_in_tree(tmp_path)
    env = _bare_env()
    env.update({context.CONTEXT_ENV: context.ROUTINE, context.ROOT_ENV: str(tree), context.DISPOSABLE_ENV: str(tmp_path),
                HOLDER: _holder()})

    def start(admission, *extra, root=tree):
        return subprocess.run([_stand_in_python(), "-I", str(stand_in), str(effects.CONTEXT_PATH), str(admission), *extra],
                              env={**env, context.ROOT_ENV: str(root)}, capture_output=True, text=True, timeout=120)

    refused = start("")
    assert refused.returncode == context.REFUSED_EXIT and "STARTED" not in refused.stdout, refused.stderr
    assert "no marked checkout, disposable root, admission or driver" in refused.stderr, refused.stderr
    foreign = _admission(tmp_path, stand_in, parent=os.getpid() + 100000)
    refused = start(foreign)
    assert refused.returncode == context.REFUSED_EXIT and "another driver, effect or process" in refused.stderr
    assert foreign.exists(), "an admission that admits nothing is not consumed"
    elsewhere = _admission(tmp_path, stand_in)
    refused = start(elsewhere, root=tmp_path / "other-tree")
    assert refused.returncode == context.REFUSED_EXIT and "not the marked checkout's own driver" in refused.stderr
    admitted = _admission(tmp_path, stand_in)
    started = start(admitted, "pass-it-on")
    assert started.returncode == 0, started.stderr
    assert started.stdout.split() == ["STARTED", "marker=routine", "grant=-", "holder=-", "CHILD",
                                      str(context.REFUSED_EXIT)], "its own child is refused; nothing is passed on"
    assert NO_HOLDER in started.stderr, started.stderr
    assert not admitted.exists(), "consumed by its one start"
    again = start(admitted)
    assert again.returncode == context.REFUSED_EXIT and "STARTED" not in again.stdout, "one start per admission"
    assert ALREADY_USED in again.stderr, again.stderr
    forging = start(_admission(tmp_path, stand_in), "forge-for-its-child")
    assert forging.returncode == 0 and forging.stdout.split()[-2:] == ["CHILD", str(context.REFUSED_EXIT)], \
        "a record the driver forges for its own child admits nothing"
    assert NO_HOLDER in forging.stderr, forging.stderr


def test_a_copied_admission_starts_nothing_more_before_or_after_its_original_is_used(tmp_path):
    """R5-A1 finding 2: the one-use check was the file at its own path, so the same record copied into another disposable
    folder admitted a second start. The claim is now the token's own, in one canonical place, so a copy is the same
    admission: used first, it spends the original; made before or after the original is used, it admits nothing."""
    tree, stand_in = _stand_in_tree(tmp_path)
    env = _bare_env()
    env.update({context.CONTEXT_ENV: context.ROUTINE, context.ROOT_ENV: str(tree), context.DISPOSABLE_ENV: str(tmp_path),
                HOLDER: _holder()})

    def start(admission):
        done = subprocess.run([_stand_in_python(), "-I", str(stand_in), str(effects.CONTEXT_PATH), str(admission)],
                              env=env, capture_output=True, text=True, timeout=120)
        if done.returncode == context.REFUSED_EXIT:
            assert ALREADY_USED in done.stderr, done.stderr  # refused for its one use, never for its parent
        return done.returncode

    elsewhere = tmp_path / "second"
    elsewhere.mkdir()
    original = _admission(tmp_path, stand_in)
    copy = elsewhere / original.name
    shutil.copyfile(original, copy)
    assert (start(original), start(copy)) == (0, context.REFUSED_EXIT), "the copy, after its original was used"
    original = _admission(tmp_path, stand_in)
    copy = elsewhere / original.name
    shutil.copyfile(original, copy)
    assert (start(copy), start(original)) == (0, context.REFUSED_EXIT), "the original, after its copy was used"
    original = _admission(tmp_path, stand_in)
    saved = original.read_bytes()
    assert start(original) == 0
    late = elsewhere / original.name
    late.write_bytes(saved)  # a copy written after the original was consumed and removed
    assert start(late) == context.REFUSED_EXIT, "a copy made after consumption"
    assert start(original) == context.REFUSED_EXIT, "the original, recreated at its own path"
    original.write_bytes(saved)
    assert start(original) == context.REFUSED_EXIT, "the original, written back at its own path"


#: Bounded repetitions for the race: each trial is one admission, three contenders released at one instant.
RACE_TRIALS, RACE_CONTENDERS = 20, 3


def test_contenders_racing_for_one_admission_start_exactly_one(tmp_path):
    """R5-A1 finding 3: two direct children consuming one admission at the same instant were both admitted in 4 of 10
    trials (on APFS two simultaneous unlinks of one file both report success). The claim is now an exclusive directory
    creation, so exactly one contender starts per admission, in every trial."""
    tree, stand_in = _stand_in_tree(tmp_path)
    env = _bare_env()
    env.update({context.CONTEXT_ENV: context.ROUTINE, context.ROOT_ENV: str(tree), context.DISPOSABLE_ENV: str(tmp_path),
                HOLDER: _holder()})
    started_per_trial = []
    for _trial in range(RACE_TRIALS):
        admission = _admission(tmp_path, stand_in)
        at = time.time() + 0.6  # every contender is up and spinning before the instant
        contenders = [subprocess.Popen([_stand_in_python(), "-I", str(stand_in), str(effects.CONTEXT_PATH),
                                        str(admission)],
                                       env={**env, "STAND_IN_AT": repr(at)}, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=True) for _ in range(RACE_CONTENDERS)]
        outcomes = [contender.communicate(timeout=120) for contender in contenders]
        codes = [contender.returncode for contender in contenders]
        assert set(codes) <= {0, context.REFUSED_EXIT}, (codes, outcomes)
        assert all(ALREADY_USED in err for code, (_out, err) in zip(codes, outcomes) if code == context.REFUSED_EXIT), \
            (codes, outcomes)  # every loser lost the claim, none its parent
        started_per_trial.append(sum(code == 0 for code in codes))
    assert started_per_trial == [1] * RACE_TRIALS, started_per_trial


NESTED_GRANTED = '''
import json, os, subprocess, sys
from pathlib import Path

import routine_effects

ACT_EFFECTS = {"test_the_declared_node_starts_its_driver_once": ("real-app-launch",),
               "test_a_grant_added_after_installation_expands_nothing": ("real-app-launch", "scaling")}


def _stand_in_python():
    # v0.9.0 P04-B/C-R5-B1: on Windows a venv's python.exe is a launcher, so the stand-in starts on the base interpreter
    # and its parent is this granted process; this session itself still runs on the managed environment's interpreter.
    if sys.platform == "win32" and sys.prefix != sys.base_prefix:
        return getattr(sys, "_base_executable", "") or sys.executable
    return sys.executable


def _start(admission, *extra):
    done = subprocess.run([_stand_in_python(), "-I", os.environ["STAND_IN"], os.environ["CONTEXT_FILE"], str(admission),
                           *extra], capture_output=True, text=True, timeout=120)
    return [done.returncode, done.stdout.split(), done.stderr[-300:]]


def _child_sees():
    return subprocess.run([sys.executable, "-I", "-c", "import os; print(os.environ.get('ACT_VERIFY_GRANTED_EFFECTS') "
                           "or '-', os.environ.get('ACT_VERIFY_GRANT_HOLDER') or '-')"],
                          capture_output=True, text=True, timeout=60).stdout.split()


def _out(name, facts):
    Path(os.environ["PROBE_DIR"], name + ".json").write_text(json.dumps(facts), encoding="utf-8")


def test_the_declared_node_starts_its_driver_once(tmp_path):
    facts = {"pid": os.getpid(), "grant_in_env": os.environ.get("ACT_VERIFY_GRANTED_EFFECTS"),
             "holder": os.environ.get("ACT_VERIFY_GRANT_HOLDER"), "admitted": routine_effects.admitted("real-app-launch")}
    admission = routine_effects.admit_child("real-app-launch", os.environ["STAND_IN"], tmp_path)
    facts["first"] = _start(admission, "pass-it-on")
    facts["second"] = _start(admission)
    facts["kept"] = os.path.exists(admission)
    _out("granted", facts)


def test_an_undeclared_node_of_the_granted_session_cannot_issue(tmp_path):
    with routine_effects.expected_refusals("real-app-launch"):
        try:
            routine_effects.admit_child("real-app-launch", os.environ["STAND_IN"], tmp_path)
            issued = True
        except routine_effects.EffectRefused:
            issued = False
    _out("undeclared", {"issued": issued, "wrote": sorted(p.name for p in tmp_path.iterdir())})


def test_a_grant_added_after_installation_expands_nothing(tmp_path):
    facts = {"before": [routine_effects.admitted("real-app-launch"), routine_effects.admitted("scaling")]}
    os.environ["ACT_VERIFY_GRANTED_EFFECTS"] = "real-app-launch,scaling"
    facts["after"] = [routine_effects.admitted("real-app-launch"), routine_effects.admitted("scaling")]
    with routine_effects.expected_refusals():
        try:
            facts["child_after_grant"] = _child_sees()
        except routine_effects.EffectRefused as exc:
            facts["child_after_grant"] = "refused"
    facts["grant_left_in_env"] = os.environ.get("ACT_VERIFY_GRANTED_EFFECTS")
    os.environ.pop("ACT_VERIFY_GRANTED_EFFECTS", None)
    published = os.environ.get("ACT_VERIFY_GRANT_HOLDER")
    os.environ["ACT_VERIFY_GRANT_HOLDER"] = "%d:real-app-launch,scaling" % os.getpid()
    with routine_effects.expected_refusals():
        try:
            facts["child_after_holder"] = _child_sees()
        except routine_effects.EffectRefused:
            facts["child_after_holder"] = "refused"
    facts["holder_after"] = [published, os.environ.get("ACT_VERIFY_GRANT_HOLDER")]
    if published is None:
        os.environ.pop("ACT_VERIFY_GRANT_HOLDER", None)
    else:
        os.environ["ACT_VERIFY_GRANT_HOLDER"] = published
    _out("mutation", facts)
'''

NESTED_UNGRANTED = '''
import json, os, subprocess, sys, time
from pathlib import Path

import routine_effects


def test_an_ungranted_nested_session_cannot_authorize_its_child(tmp_path):
    facts = {"pid": os.getpid(), "holder": os.environ.get("ACT_VERIFY_GRANT_HOLDER"),
             "granted_here": sorted(routine_effects._granted_here)}
    with routine_effects.expected_refusals("real-app-launch"):
        try:
            routine_effects.admit_child("real-app-launch", os.environ["STAND_IN"], tmp_path)
            facts["issued"] = True
        except routine_effects.EffectRefused:
            facts["issued"] = False
    token = os.urandom(16).hex()
    forged = tmp_path / ("act-admission-%s.json" % token)
    forged.write_text(json.dumps({"format": "act-child-admission/1", "token": token,
                                  "entry": "tests/support/macos_gui_driver" + ".py", "effect": "real-app-launch",
                                  "program": os.path.realpath(os.environ["STAND_IN"]), "parent": os.getpid(),
                                  "issued": time.time()}), encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", os.environ["STAND_IN"], os.environ["CONTEXT_FILE"], str(forged)],
                          capture_output=True, text=True, timeout=120)
    facts["forged"] = [done.returncode, done.stdout.split(), done.stderr[-300:]]
    Path(os.environ["PROBE_DIR"], "ungranted.json").write_text(json.dumps(facts), encoding="utf-8")
'''


def _nested_session(tmp_path: Path, source: str, *, grant: str | None, holder: str | None = None):
    """A real nested pytest session with this repository's conftest, given the gate's startup contract for a granted
    stage (``ACT_VERIFY_GRANTED_EFFECTS`` in its starting environment, as ``verify.py`` sets it) or not, marking a
    disposable tree whose registered-driver place holds the inert stand-in."""
    tree, stand_in = _stand_in_tree(tmp_path)
    inner = tmp_path / "test_nested_inner.py"
    inner.write_text(textwrap.dedent(source), encoding="utf-8")
    probes = tmp_path / "probes"
    probes.mkdir()
    env = _bare_env()
    env.update({context.CONTEXT_ENV: context.ROUTINE, context.ROOT_ENV: str(tree), "STAND_IN": str(stand_in),
                "CONTEXT_FILE": str(effects.CONTEXT_PATH), "PROBE_DIR": str(probes),
                "PYTHONPATH": os.pathsep.join([str(REPO_ROOT / "tests"), str(REPO_ROOT / "tests" / "support")])})
    if grant is not None:
        env[effects.GRANTED_ENV] = grant
    if holder is not None:
        env[HOLDER] = holder
    result = subprocess.run([sys.executable, "-m", "pytest", "-p", "conftest", str(inner), "-q", "-p", "no:cacheprovider",
                             f"--basetemp={tmp_path / 'bt'}"], cwd=REPO_ROOT, env=env, capture_output=True, text=True,
                            timeout=600)
    assert result.returncode == 0, result.stdout[-3000:]
    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in probes.glob("*.json")}


def test_a_genuinely_granted_nested_session_starts_its_registered_driver_exactly_once(tmp_path):
    """The positive control, through the gate's own startup contract: a nested session started with
    ``real-app-launch`` granted. Its declared node calls the real, grant-checked ``admit_child``; the registered driver's
    place (an inert stand-in) starts exactly once as its direct child, the marker on, neither the grant nor a holder in
    its environment; its own child on that admission is refused, and so is a second start. The session publishes itself
    as the holder of that effect alone; an undeclared node of the same session issues nothing; a grant or holder put
    into the environment after installation expands nothing and reaches no child."""
    seen = _nested_session(tmp_path, NESTED_GRANTED, grant="real-app-launch")
    granted = seen["granted"]
    assert granted["admitted"] is True and granted["grant_in_env"] is None, granted
    assert granted["holder"] == f"{granted['pid']}:real-app-launch", granted
    code, words, stderr = granted["first"]
    assert code == 0 and words == ["STARTED", "marker=routine", "grant=-", "holder=-", "CHILD",
                                   str(context.REFUSED_EXIT)], granted["first"]
    assert NO_HOLDER in stderr, granted["first"]
    assert granted["second"][0] == context.REFUSED_EXIT and "STARTED" not in granted["second"][1], granted["second"]
    assert ALREADY_USED in granted["second"][2], granted["second"]
    assert granted["kept"] is False
    assert seen["undeclared"] == {"issued": False, "wrote": []}, seen["undeclared"]
    mutation = seen["mutation"]
    assert mutation["before"] == [True, False] and mutation["after"] == [True, False], mutation
    assert mutation["child_after_grant"] == "refused" and mutation["grant_left_in_env"] is None, mutation
    assert mutation["child_after_holder"] == "refused", mutation
    assert mutation["holder_after"][0] == mutation["holder_after"][1], "the published holder is put back"


def test_an_ungranted_routine_session_neither_keeps_an_inherited_holder_nor_authorizes_its_child(tmp_path):
    """R5-A1 finding 1 (port of its inert probe): a routine session granted nothing used to write a record equal to what
    ``admit_child`` writes, with ``json`` and a file write, and its child -- the registered driver's place, environment
    inherited untouched -- accepted it. A nested routine session given no grant, and started with a holder declaration
    in its environment (as a child of a granted session inherits one), now drops that declaration at installation,
    cannot issue, and its child refuses the record it writes by hand."""
    seen = _nested_session(tmp_path, NESTED_UNGRANTED, grant=None, holder=_holder(effects="real-app-launch"))
    facts = seen["ungranted"]
    assert facts["holder"] is None and facts["granted_here"] == [] and facts["issued"] is False, facts
    code, words, stderr = facts["forged"]
    assert code == context.REFUSED_EXIT and "STARTED" not in words and "no grant holder declared" in stderr, facts


def test_the_gate_scrubs_grants_and_holder_declarations_from_every_stage():
    """The gate's stage boundary: no stage inherits an ambient grant or grant-holder declaration from the agent's shell;
    only the pytest stage of a full run, or a scenario naming ``pytest_nodes``, is given a grant, by the gate itself."""
    gate = load_gate()
    assert {effects.GRANTED_ENV, HOLDER} <= gate._SCRUBBED_ENV


def test_the_real_gate_refuses_to_execute_a_run_inside_routine_verification_but_plans():
    verify = [sys.executable, str(GATE_DIR / "verify.py")]
    refused = subprocess.run([*verify, "--mode", "focused", "--test", "tests/verification/test_routine_guard.py"], cwd=REPO_ROOT,
                             capture_output=True, text=True, timeout=300)
    assert refused.returncode == 2 and "refused" in refused.stderr, refused.stderr[-500:]
    planned = subprocess.run([*verify, "--mode", "focused", "--test", "tests/verification/test_routine_guard.py", "--plan"],
                             cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
    assert planned.returncode == 3 and '"mode": "focused"' in planned.stdout, planned.stderr[-500:]


def _main_block(path: Path) -> list[ast.stmt]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.If) and "__main__" in ast.dump(node.test):
            return node.body
    return []


def _calls(nodes) -> set[str]:
    found = set()
    for node in nodes:
        for inner in ast.walk(node):
            if isinstance(inner, ast.Call):
                target = inner.func
                found.add(target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", ""))
    return found


#: v0.9.0 P04-E3 (HOME-MacOS P04-E2 checkpoint A): the two developer tools P04-E moved into ``files/dev-tools/`` are
#: classified refused, and they now refuse themselves; the folder's exemption below no longer covers them. (The folder's
#: other programs keep the exemption they had before P04-E: they are classified, not self-guarding; see GATE.md.)
SELF_GUARDED_DEV_TOOLS = frozenset({"files/dev-tools/release.py", "files/dev-tools/generate_voice_samples.py"})


def test_the_relocated_developer_tools_are_classified_refused_and_not_exempt():
    table = json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))["entrypoints"]
    assert table["files/dev-tools/release.py"]["routine"] == "refused"
    assert table["files/dev-tools/release.py"]["effects"] == ["release-build"]
    assert table["files/dev-tools/generate_voice_samples.py"]["routine"] == "refused"
    assert sorted(table["files/dev-tools/generate_voice_samples.py"]["effects"]) == ["external-network", "real-engine"]
    for relative in SELF_GUARDED_DEV_TOOLS:
        body = _main_block(REPO_ROOT / relative)
        assert body and "_refuse_under_routine" in _calls(body[:1]), f"{relative} refuses first in its __main__"
    assert context.launch_role("files/dev-tools/release.py")[1] == "release-build"
    assert context.launch_role("files/dev-tools/generate_voice_samples.py")[1] == "real-engine"


def _tool_outputs() -> dict:
    """Where the two tools write in the real checkout, as names and sizes (``files/releases`` and the three sample
    folders of ``generate_voice_samples.py``); compared before and after their refused runs."""
    found = {}
    for folder in ("files/releases", "files/test-for-manual-listen-elmatthe", "files/dev-work/quality-suite",
                   "files/dev-work/v0.6.5-phase8-final-acceptance"):
        base = REPO_ROOT / folder
        found[folder] = sorted((p.relative_to(base).as_posix(), p.stat().st_size if p.is_file() else -1)
                               for p in base.rglob("*")) if base.exists() else None
    return found


REFUSED_TOOL_RUNS = (
    ("files/dev-tools/release.py", []),
    ("files/dev-tools/release.py", ["build"]),
    ("files/dev-tools/release.py", ["build", "--dist", "{out}"]),
    ("files/dev-tools/release.py", ["promote", "{out}/candidates/v0.8.2-000000000000", "--dist", "{out}"]),
    ("files/dev-tools/generate_voice_samples.py", []),
    ("files/dev-tools/generate_voice_samples.py", ["Jenny"]),
    ("files/dev-tools/generate_voice_samples.py", ["--quality-suite"]),
    ("files/dev-tools/generate_voice_samples.py", ["--final-acceptance", "omnivoice"]),
)
HELP_TOOL_RUNS = (
    ("files/dev-tools/release.py", ["--help"]),
    ("files/dev-tools/release.py", ["build", "--help"]),
    ("files/dev-tools/release.py", ["promote", "-h"]),
    ("files/dev-tools/generate_voice_samples.py", ["--help"]),
    ("files/dev-tools/release.py", ["-h"]),
    ("files/dev-tools/release.py", ["build", "-h", "--dist", "x"]),
    ("files/dev-tools/generate_voice_samples.py", ["-h"]),
    ("files/dev-tools/generate_voice_samples.py", ["no-such-voice", "--help"]),
)
#: v0.9.0 P04-E5 (HOME-MacOS P04-E4: ``generate_voice_samples.py heart -- -h`` was not refused): after a standalone
#: ``--`` argparse reads ``-h``/``--help`` as ordinary arguments, so neither asks for help. No voice pattern here selects
#: a voice, so even a run that was wrongly let through could synthesise nothing.
END_OF_OPTIONS_RUNS = (
    ("files/dev-tools/generate_voice_samples.py", ["--", "-h"]),
    ("files/dev-tools/generate_voice_samples.py", ["--", "--help"]),
    ("files/dev-tools/generate_voice_samples.py", ["no-such-voice", "--", "-h"]),
    ("files/dev-tools/generate_voice_samples.py", ["--quality-suite", "no-such-voice", "--", "--help"]),
    ("files/dev-tools/release.py", ["promote", "--", "-h"]),
    ("files/dev-tools/release.py", ["build", "--", "--help"]),
)
ENGINE_AND_NETWORK_MODULES = frozenset({"aiohttp", "edge_tts", "huggingface_hub", "kokoro", "numpy", "omnivoice",
                                        "pydub", "soundfile", "torch", "transformers"})


@pytest.mark.parametrize("args,help_request", [
    (["-h"], True), (["--help"], True), (["build", "--help"], True), (["voice", "-h"], True), (["-h", "--", "x"], True),
    (["--", "-h"], False), (["voice", "--", "--help"], False), (["promote", "--", "-h"], False), (["--", "--", "-h"], False),
])
def test_only_a_help_option_argparse_would_read_is_a_help_request(args, help_request):
    assert context.data_only_shape(args, anywhere=frozenset({"--help", "-h"})) is help_request


@pytest.mark.parametrize("relative,args", END_OF_OPTIONS_RUNS,
                         ids=[f"{Path(tool).stem} {' '.join(args)}" for tool, args in END_OF_OPTIONS_RUNS])
def test_a_help_token_after_the_end_of_options_does_not_lift_the_routine_refusal(tmp_path, relative, args):
    before = _tool_outputs()
    result = subprocess.run([sys.executable, "-X", "importtime", str(REPO_ROOT / relative), *args], cwd=tmp_path,
                            capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    lines = result.stderr.splitlines()
    said = "\n".join(line for line in lines if not line.startswith("import time:"))
    imported = {line.rsplit("|", 1)[-1].strip().split(".")[0] for line in lines if line.startswith("import time:")}
    assert result.returncode == context.REFUSED_EXIT, (result.stdout[-500:], said[-1500:])
    assert f"{relative}: refused (" in said and "routine verification" in said, said[-1500:]
    assert result.stdout == "" and not imported & ENGINE_AND_NETWORK_MODULES, sorted(imported & ENGINE_AND_NETWORK_MODULES)
    assert _tool_outputs() == before and os.listdir(tmp_path) == []


def test_the_relocated_developer_tools_refuse_routine_execution_before_any_effect(tmp_path):
    """v0.9.0 P04-E3 (HOME-MacOS P04-E2: a routine-marked ``release.py build --dist <scratch>`` built a complete
    candidate). Started as programs inside routine verification -- the marker inherited, as every child of this
    session inherits it -- both tools refuse with the routine exit status before anything: no candidate, staging
    folder, promotion, sample folder or output. ``--help`` stays usable and data-only."""
    assert context.in_routine()
    out = tmp_path / "releases"
    before = _tool_outputs()
    for relative, args in REFUSED_TOOL_RUNS:
        argv = [arg.replace("{out}", str(out)) for arg in args]
        result = subprocess.run([sys.executable, str(REPO_ROOT / relative), *argv], cwd=tmp_path, capture_output=True,
                                text=True, timeout=120, stdin=subprocess.DEVNULL)
        assert result.returncode == context.REFUSED_EXIT, (relative, argv, result.stdout[-500:], result.stderr[-1500:])
        assert f"{relative}: refused (" in result.stderr and "routine verification" in result.stderr, result.stderr
        assert result.stdout == "", (relative, argv, result.stdout[-500:])
        assert not out.exists(), (relative, argv)
    for relative, args in HELP_TOOL_RUNS:
        result = subprocess.run([sys.executable, str(REPO_ROOT / relative), *args], cwd=tmp_path, capture_output=True,
                                text=True, timeout=120, stdin=subprocess.DEVNULL)
        assert result.returncode == 0 and "usage:" in result.stdout, (relative, args, result.stderr[-1500:])
    assert _tool_outputs() == before
    assert sorted(os.listdir(tmp_path)) == [], "nothing was written where the tools ran"


def test_every_loader_of_the_marker_contract_names_the_one_file_beside_the_guard():
    """v0.9.0 P07-A: the contract moved from the gate's ``helpers/`` to ``tests/support/`` so the routine guard needs nothing from
    the gate folder. Each program that loads it by path computes the path from its own place; a wrong parent index would only
    fail when that heavyweight program was started, so it fails here. One authority: no second copy, no loader that still
    names the old place."""
    target = REPO_ROOT / "tests" / "support" / "routine_context.py"
    assert target.is_file() and effects.CONTEXT_PATH == target, "the guard loads its sibling"
    assert not (GATE_DIR / "helpers" / "routine_context.py").exists(), "the gate holds no second copy"
    import re

    indexed = re.compile(r'Path\(__file__\)\.resolve\(\)\.parents\[(\d+)\] / "tests" / "support" / "routine_context\.py"')
    named = re.compile(r'"helpers" / "routine_context|helpers[/.]routine_context|"verification-gate" / "helpers"')
    listed = subprocess.run(["git", "ls-files", "--", "files/dev-work/verification-gate", "files/dev-tools"], cwd=REPO_ROOT,
                            capture_output=True, text=True, check=True).stdout.splitlines()
    programs = [REPO_ROOT / name for name in listed if name.endswith(".py")]
    assert len(programs) > 50, "the tracked gate and developer-tool programs were listed"
    loaders, stale = 0, []
    for program in programs:
        text = program.read_text(encoding="utf-8")
        if named.search(text):
            stale.append(program.relative_to(REPO_ROOT).as_posix())
        for match in indexed.finditer(text):
            loaders += 1
            assert program.resolve().parents[int(match.group(1))] / "tests" / "support" / "routine_context.py" == target, program
    assert stale == [], f"still naming the gate's old place for the contract: {stale}"
    assert loaders >= 17, f"expected the adapters, scaling programs and runners to load it by an indexed path, found {loaders}"
    for relative, needle in (("files/dev-work/verification-gate/verify.py", 'REPO_ROOT / "tests" / "support" / "routine_context.py"'),
                             ("files/dev-tools/release.py", 'DEV_TOOLS_DIR.parent.parent / "tests" / "support" / "routine_context.py"'),
                             ("files/dev-tools/generate_voice_samples.py", '_REPO_ROOT / "tests" / "support" / "routine_context.py"')):
        assert needle in (REPO_ROOT / relative).read_text(encoding="utf-8"), relative


def test_every_refused_entrypoint_guards_itself_before_it_does_anything():
    """Each maintained root the reviewed table refuses (or allows only data-only) calls the guard in the first statements of
    its ``__main__`` block; a qualification runner does it through ``common.start``; the callables that start real work
    check the operation themselves."""
    table = {key: value for key, value in json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))[
        "entrypoints"].items() if key != "about"}
    common = ast.parse((GATE_DIR / "qualification" / "common.py").read_text(encoding="utf-8"))
    start = next(node for node in common.body if isinstance(node, ast.FunctionDef) and node.name == "start")
    assert "_refuse_under_routine" in _calls(start.body[:2]), "common.start must refuse first (after its docstring)"
    unguarded = []
    for relative, entry in table.items():
        if entry.get("routine") == "bounded" or entry.get("class") == "obsolete" or (
                relative.startswith("files/dev-tools/") and relative not in SELF_GUARDED_DEV_TOOLS):
            continue
        body = _main_block(REPO_ROOT / relative)
        first = _calls(body[:6])
        if relative.startswith(GATE + "qualification/"):
            source = ast.parse((REPO_ROOT / relative).read_text(encoding="utf-8"))
            main = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == "main")
            if "main" in first and _calls(main.body[:2]) & {"start", "refuse_under_routine", "_refuse_under_routine"}:
                continue
        if not first & {"refuse_under_routine", "_refuse_under_routine"} and relative != GATE + "verify.py":
            unguarded.append(relative)
    assert unguarded == [], unguarded
    for relative, needle in ((GATE + "acceptance_runner.py", "native.DesktopLease()"),
                             (GATE + "adapters/windows/native_input.py", "user32.SendInput(len")):
        source = (REPO_ROOT / relative).read_text(encoding="utf-8")
        assert source.index("check_operation(") < source.index(needle), relative
    for name in ("bench_run", "calibrate", "qualify", "recipe"):
        source = (GATE_DIR / "scaling" / f"{name}.py").read_text(encoding="utf-8")
        main = source[source.index("\ndef main("):]
        assert "check_operation(\"scaling\"" in main.split("\ndef ", 2)[1], name


def test_every_node_a_scenario_runs_is_a_declared_heavy_node_of_exactly_that_scenarios_effects():
    """v0.9.0 D-90-1-R1: a scenario with ``pytest_nodes`` is the one way, besides a full run, that a declared heavyweight
    node is granted anything. So each node it names exists, declares in its own module exactly the effects the gate grants
    that scenario (routine plans therefore withhold it), and every heavy node of a module it draws from has that way."""
    policy = json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))
    scenarios = {**policy["scenarios"], **policy["darwin_scenarios"]}
    named = {name: scenario for name, scenario in scenarios.items() if "pytest_nodes" in scenario}
    assert sorted(named) == ["close-during-work", "macos-close-during-work"]
    for name, scenario in named.items():
        nodes = scenario["pytest_nodes"]
        assert len(nodes) == len(set(nodes)) and set(nodes) <= set(scenario["pass_requires"]["names"]), name
        modules = {node.split("::")[0] for node in nodes}
        assert len(modules) == 1, name
        tree = ast.parse((REPO_ROOT / modules.pop()).read_text(encoding="utf-8"))
        declared = next(ast.literal_eval(item.value) for item in tree.body
                        if isinstance(item, ast.Assign) and getattr(item.targets[0], "id", "") == "ACT_EFFECTS")
        functions = {node.split("::")[1].split("[")[0] for node in nodes}
        assert functions == set(declared), f"{name}: a declared heavy node with no scenario, or a node not declared"
        for function, wanted in declared.items():
            assert sorted(wanted) == sorted(scenario["effects"]), (name, function)
