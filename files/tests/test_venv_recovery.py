"""PRE-PLAN-6 Phase 2 — venv liveness, recovery, and the launcher handoff.

**The defect this file pins down.** The Windows launcher decided the environment
was fine by asking whether ``.venv\\Scripts\\pythonw.exe`` existed, and macOS by
asking whether ``.venv/bin/python`` was executable. Both are questions about a
*file*, not about an environment: a venv whose Python no longer runs, that lost
``ssl``, or that sits on a Python too new for the pinned voice engines still has
that file. ``bootstrap.main`` then returned from ``--launch-only`` before
``venv_is_valid()`` was ever consulted, so every recovery path the setup code
already owned was structurally unreachable from a normal launch.

**The contract now.** Bootstrap owns one health authority,
:func:`assess_venv_health`, which classifies rather than answers yes/no. The
launchers know nothing about Python versions, ssl or Tk; they ask, and act on an
exit code. A venv cannot replace itself — Windows locks the running
``python.exe`` — so replacement is requested with
:data:`bootstrap.EXIT_VENV_REPAIR_REQUIRED` and performed from a base
interpreter.

**Scope boundaries this file also guards.** Recovery goes through
``repair_venv``, never through ``run_setup``: the latter reaches
``ensure_ffmpeg`` and, beyond it, portable FFmpeg acquisition, which Phase 3
exists to make safe *before* a launch can reach it. And a missing or stale
package is never a reason to rebuild an environment.

Every environment here is built in ``tmp_path``. Nothing touches the real venv,
installs anything, or provisions FFmpeg.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from shared import bootstrap  # noqa: E402
from shared import child_ownership  # noqa: E402
from shared import venv_layout  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BAT = REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat"
COMMAND = REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.command"

WINDOWS_ONLY = pytest.mark.skipif(not bootstrap.IS_WINDOWS,
                                  reason="exercises the Windows .bat launcher")


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@pytest.fixture
def env(monkeypatch, tmp_path):
    """A disposable venv location, fully detached from the real one."""
    venv = tmp_path / ".venv"
    monkeypatch.setattr(bootstrap, "VENV_DIR", venv)
    monkeypatch.setattr(bootstrap, "LOGS_DIR", tmp_path / "logs")
    # v0.8.2 Phase 4: the receipt's profile choice lives in runtime data; a test reads a scratch one.
    monkeypatch.setattr(bootstrap, "PROFILE_FILE", tmp_path / "environment-profile.json")
    # v0.9.0 P02-B: every repair asks before it may download; here the person has allowed it (the question itself and a
    # No are held by test_uv_provisioning.py). Nothing here downloads: every uv run is stood in for.
    monkeypatch.setattr(bootstrap, "_DOWNLOAD_ALLOWED", True)
    return SimpleNamespace(venv=venv, tmp=tmp_path)


def _uv_pyvenv_cfg(root: Path) -> None:
    """v0.8.2 Phase 4: the ``pyvenv.cfg`` uv writes for an environment on this copy's managed interpreter. Without it
    the health check rightly calls the environment a legacy (pip-built) one, which is classified on its own below."""
    (root / "pyvenv.cfg").write_text(
        f"home = {bootstrap.uv_runner.managed_venv_home(bootstrap.REPO_ROOT)}\nimplementation = CPython\n"
        f"uv = {bootstrap.uv_runner.UV_VERSION}\nversion_info = 3.12.15\ninclude-system-site-packages = false\n",
        encoding="utf-8")


def _fake_interpreter(env) -> Path:
    """A file where the venv interpreter goes, so ``exists()`` is satisfied, in a uv environment's layout."""
    py = bootstrap.venv_python()
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_bytes(b"not a real interpreter")
    _uv_pyvenv_cfg(bootstrap.VENV_DIR)
    return py


def _seed_interpreter(root: Path) -> Path:
    """Put an interpreter under ``root`` at the layout *this* platform uses.

    Derived from ``venv_python()`` relative to ``VENV_DIR`` rather than spelled
    out, because that relative path is ``Scripts/python.exe`` on Windows and
    ``bin/python`` on macOS and Linux. Seeding a set-aside environment with a
    hard-coded ``Scripts`` produced an aside that production restored correctly
    and ``assess_venv_health`` then classified ``absent``, because the
    interpreter it looks for was not where the test had put it — so a test
    written to be cross-platform could only ever pass on Windows.
    """
    interpreter = root / bootstrap.venv_python().relative_to(bootstrap.VENV_DIR)
    interpreter.parent.mkdir(parents=True, exist_ok=True)
    interpreter.write_bytes(b"interpreter")
    _uv_pyvenv_cfg(root)
    return interpreter


def _probe(version=(3, 12), ssl=True, tk=True):
    return {"version": version, "ssl": ssl, "tk": tk}


# --------------------------------------------------------------------------- #
# A. Health is classified, not reduced to a boolean
# --------------------------------------------------------------------------- #
def test_no_environment_at_all_is_absent(env):
    health = bootstrap.assess_venv_health()
    assert health.state == bootstrap.VENV_ABSENT
    assert health.can_launch is False


def test_an_interpreter_that_cannot_execute_is_repairable(env, monkeypatch):
    """The case the old existence test could not see."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)

    health = bootstrap.assess_venv_health()

    assert health.state == bootstrap.VENV_REPAIRABLE
    assert health.reason == "interpreter-dead"
    assert health.can_launch is False


def test_a_healthy_environment_is_healthy(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    health = bootstrap.assess_venv_health()

    assert health.state == bootstrap.VENV_HEALTHY
    assert health.is_fully_healthy is True
    assert health.can_launch is True


def test_a_311_environment_is_healthy(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 11)))
    assert bootstrap.assess_venv_health().state == bootstrap.VENV_HEALTHY


def test_a_missing_ssl_environment_is_repairable(env, monkeypatch):
    """pip and Edge TTS both need ssl, so this is a real failure."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(ssl=False))

    health = bootstrap.assess_venv_health()

    assert health.state == bootstrap.VENV_REPAIRABLE
    assert health.reason == "no-ssl"


def test_a_313_environment_with_a_compatible_base_is_repairable(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))

    health = bootstrap.assess_venv_health(compatible_base_available=True)

    assert health.state == bootstrap.VENV_REPAIRABLE
    assert health.reason == "incompatible-python"


def test_a_313_environment_with_no_compatible_base_is_degraded_not_broken(
        env, monkeypatch):
    """It runs. Rebuilding it every launch would achieve nothing but churn."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))

    health = bootstrap.assess_venv_health(compatible_base_available=False)

    assert health.state == bootstrap.VENV_DEGRADED
    assert health.can_launch is True
    assert health.is_fully_healthy is False


def test_a_tkless_environment_with_a_better_base_is_repairable(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))

    health = bootstrap.assess_venv_health(compatible_base_available=True)

    assert health.state == bootstrap.VENV_REPAIRABLE
    assert health.reason == "no-tk"


def test_a_tkless_environment_with_no_better_base_is_degraded(env, monkeypatch):
    """The CLI still works; destroying it every launch would not help."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))

    health = bootstrap.assess_venv_health(compatible_base_available=False)

    assert health.state == bootstrap.VENV_DEGRADED
    assert health.reason == "no-tk-unfixable"
    assert health.can_launch is True


def test_tk_is_not_required_in_headless_mode(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    assert bootstrap.assess_venv_health(require_tk=False).state == bootstrap.VENV_HEALTHY


def test_tk_health_means_tk_actually_initialises_not_that_tkinter_imports():
    """Homebrew python@3.12 imports tkinter fine and then cannot open a window; and Tcl() alone never loads Tk at all
    (audit ACT67-AUD-006). The proof is a real, withdrawn, destroyed Tk root; test_tk_proof.py runs it for real."""
    assert "_root = tkinter.Tk()" in bootstrap._VENV_PROBE and "_root.withdraw()" in bootstrap._VENV_PROBE
    assert "Tcl()" not in bootstrap._VENV_PROBE


def test_the_whole_assessment_costs_one_subprocess(env, monkeypatch):
    """It is on the launch path; four spawns (probe_capabilities) is too many."""
    _fake_interpreter(env)
    calls: list = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"version": [3, 12, 10], "ssl": True, "tk": True}),
            stderr="")

    monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)
    # A contained POSIX setup runs the probe through its owner (v0.8.x P5-C: ``Owner.run_python`` no longer goes
    # through ``subprocess.run``); every probe either way is counted.
    monkeypatch.setattr(child_ownership.Owner, "run_python", lambda self, argv, **kwargs: fake_run(argv, **kwargs))
    bootstrap.assess_venv_health()
    assert len(calls) == 1


# --------------------------------------------------------------------------- #
# B. The launch path acts on health instead of ignoring it
# --------------------------------------------------------------------------- #
@pytest.fixture
def launch_spies(monkeypatch):
    """Neutralise everything after the health gate so routing is what is tested."""
    seen = {"launched": 0, "ffmpeg": 0, "kokoro": 0}
    monkeypatch.setattr(bootstrap, "launch_gui",
                        lambda log: seen.__setitem__("launched", seen["launched"] + 1) or True)
    monkeypatch.setattr(
        bootstrap, "ensure_ffmpeg_ready_for_launch",
        lambda: seen.__setitem__("ffmpeg", seen["ffmpeg"] + 1)
        or bootstrap.FFmpegRepair(True, (bootstrap.FFMPEG_ROUTE_EXISTING,)))
    monkeypatch.setattr(bootstrap, "kokoro_is_healthy",
                        lambda py: (seen.__setitem__("kokoro", seen["kokoro"] + 1), (True, "ok"))[1])
    monkeypatch.setattr(bootstrap, "requirements_are_current", lambda: True)
    monkeypatch.setattr(bootstrap, "required_modules_present", lambda py: (True, "ok"))
    monkeypatch.setattr(bootstrap, "import_proof_is_current", lambda: True)
    monkeypatch.setattr(bootstrap, "show_warning_dialog", lambda *a, **k: None)
    return seen


def test_a_healthy_environment_launches_without_any_repair(env, monkeypatch,
                                                           launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    rc = bootstrap._launch_with_kokoro_healthcheck()

    assert rc == 0
    assert launch_spies["launched"] == 1


def test_a_dead_interpreter_asks_the_launcher_for_a_repair(env, monkeypatch,
                                                           launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)

    rc = bootstrap._launch_with_kokoro_healthcheck()

    assert rc == bootstrap.EXIT_VENV_REPAIR_REQUIRED
    assert launch_spies["launched"] == 0


def test_a_broken_ssl_environment_asks_the_launcher_for_a_repair(env, monkeypatch,
                                                                 launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(ssl=False))
    assert bootstrap._launch_with_kokoro_healthcheck() == \
        bootstrap.EXIT_VENV_REPAIR_REQUIRED


def test_a_313_environment_asks_for_repair_when_a_312_can_be_had(
        env, monkeypatch, launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))

    assert bootstrap._launch_with_kokoro_healthcheck() == \
        bootstrap.EXIT_VENV_REPAIR_REQUIRED


def test_a_313_environment_launches_degraded_when_nothing_better_exists(
        env, monkeypatch, launch_spies):
    """No compatible Python anywhere: launch and say so, do not loop."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: None)

    rc = bootstrap._launch_with_kokoro_healthcheck()

    assert rc == 0
    assert launch_spies["launched"] == 1


def test_a_tkless_environment_launches_degraded_when_nothing_better_exists(
        env, monkeypatch, launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: None)

    rc = bootstrap._launch_with_kokoro_healthcheck()

    assert rc == 0
    assert launch_spies["launched"] == 1


def test_a_repair_never_asks_for_a_second_repair(env, monkeypatch, launch_spies):
    """The loop guard: after a repair, still-imperfect means launch, not retry."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))

    rc = bootstrap._launch_with_kokoro_healthcheck(allow_repair_handoff=False)

    assert rc == 0
    assert launch_spies["launched"] == 1


def test_an_unusable_environment_after_a_repair_fails_truthfully(
        env, monkeypatch, launch_spies):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)

    rc = bootstrap._launch_with_kokoro_healthcheck(allow_repair_handoff=False)

    assert rc == 1
    assert launch_spies["launched"] == 0


# --------------------------------------------------------------------------- #
# C. Repair scope — packages are repaired in place, FFmpeg is never provisioned
# --------------------------------------------------------------------------- #
def test_repair_venv_never_reaches_ffmpeg_provisioning():
    """Structural, on the parsed tree: Phase 3 owns making that route safe."""
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "repair_venv")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "ensure_ffmpeg" not in called
    assert "_install_ffmpeg" not in called
    assert "run_setup" not in called
    # What it must do instead.
    assert "_create_validated_venv" in called
    assert "reconcile_requirements" in called


def test_the_repair_entry_point_never_reaches_run_setup():
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "_repair_and_launch")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "run_setup" not in called
    assert "ensure_ffmpeg" not in called
    assert "repair_venv" in called


def test_a_repair_run_installs_no_ffmpeg(env, monkeypatch):
    """Behavioural companion to the structural guard above."""
    touched: list[str] = []
    monkeypatch.setattr(bootstrap, "ensure_ffmpeg",
                        lambda log: touched.append("ensure_ffmpeg") or True)
    monkeypatch.setattr(bootstrap, "_install_ffmpeg",
                        lambda log: touched.append("_install_ffmpeg") or True)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda argv, log, headless, txn=None: True)
    monkeypatch.setattr(bootstrap, "reconcile_requirements",
                        lambda log: (True, bootstrap.RECONCILE_OK))
    monkeypatch.setattr(bootstrap, "assess_venv_health",
                        lambda **kw: bootstrap.VenvHealth(
                            bootstrap.VENV_HEALTHY, "ok", "ok",
                            version=(3, 12), ssl=True, tk=True, executes=True))

    ok, _msg = bootstrap.repair_venv(_Log())

    assert ok is True
    assert touched == []


@pytest.mark.parametrize("reason, says", [(bootstrap.RECONCILE_PIP_FAILED, "could not be installed"),
                                          (bootstrap.RECONCILE_IMPORT_FAILED, "could not be imported")])
def test_a_rebuild_whose_packages_fail_never_says_the_environment_was_rebuilt(env, monkeypatch, reason, says):
    """v0.8.2 Phase 4 (minor finding 1): a replacement whose packages did not install or import never takes over, so
    the message must not claim a rebuild; it says the rebuild could not be done, and why."""
    monkeypatch.setattr(bootstrap, "find_suitable_python", lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "_create_validated_venv", lambda argv, log, headless, txn=None: True)
    monkeypatch.setattr(bootstrap, "reconcile_requirements", lambda log: (False, reason))
    monkeypatch.setattr(bootstrap, "assess_venv_health",
                        lambda **kw: bootstrap.VenvHealth(bootstrap.VENV_HEALTHY, "ok", "ok",
                                                          version=(3, 12), ssl=True, tk=True, executes=True))

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False
    assert "was rebuilt" not in message
    assert message.startswith("The environment could not be rebuilt:") and says in message


def test_a_package_problem_does_not_rebuild_the_environment(env, monkeypatch):
    """Phase 1 owns packages. A missing module is not an environment failure."""
    rebuilt: list[str] = []
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda *a, **k: rebuilt.append("rebuild") or True)
    monkeypatch.setattr(bootstrap, "install_requirements", lambda log: True)
    monkeypatch.setattr(bootstrap, "validate_installed_packages", lambda log: True)

    ok, _msg = bootstrap.repair_missing_requirements(_Log(), "MISSING:pydub")

    assert ok is True
    assert rebuilt == []


def test_a_missing_ffmpeg_never_triggers_an_environment_rebuild(env, monkeypatch,
                                                                launch_spies):
    """FFmpeg absence is the preserved HOME-PC condition; it is not a venv fault."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    rc = bootstrap._launch_with_kokoro_healthcheck()

    assert rc == 0
    assert launch_spies["ffmpeg"] == 1     # detection still runs
    assert launch_spies["launched"] == 1   # and it still launches


# --------------------------------------------------------------------------- #
# D. Replacement is rollback-safe
# --------------------------------------------------------------------------- #
def test_a_failed_rebuild_restores_the_previous_environment(env, monkeypatch):
    """The invariant: never leave the user with nothing.

    The old code deleted the environment and only then tried to build one. A
    failing ``create_venv`` — no base interpreter, no disk, an interrupted run —
    left a machine that had been working a moment earlier with nothing at all.
    """
    py = _fake_interpreter(env)
    marker = env.venv / "keepsake.txt"
    marker.write_text("the previous environment", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: False)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "create_venv", lambda argv, log: False)

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is False
    assert env.venv.is_dir()
    assert marker.read_text(encoding="utf-8") == "the previous environment"
    assert py.exists()


def test_a_replacement_that_cannot_import_ssl_gives_the_old_one_back(env, monkeypatch):
    marker = env.venv / "keepsake.txt"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("the previous environment", encoding="utf-8")
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: False)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))

    def fake_create(argv, log):
        bootstrap.VENV_DIR.mkdir(parents=True, exist_ok=True)
        return True

    monkeypatch.setattr(bootstrap, "create_venv", fake_create)
    monkeypatch.setattr(bootstrap, "probe_capabilities",
                        lambda py: {"ssl": False, "tcl_tk_functional": False,
                                    "tkinter": False, "venv": True})

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is False
    assert marker.exists(), "a worse replacement replaced a usable environment"


def test_a_successful_rebuild_discards_the_set_aside_copy(env, monkeypatch):
    """Rollback safety must not leave a duplicate environment behind forever."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: False)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))

    def fake_create(argv, log):
        bootstrap.VENV_DIR.mkdir(parents=True, exist_ok=True)
        return True

    monkeypatch.setattr(bootstrap, "create_venv", fake_create)
    monkeypatch.setattr(bootstrap, "probe_capabilities",
                        lambda py: {"ssl": True, "tcl_tk_functional": True,
                                    "tkinter": True, "venv": True})

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is True
    assert not bootstrap._venv_aside_path().exists()


def test_setting_aside_is_a_rename_not_a_copy(env):
    """Same volume, so it is atomic and costs nothing on a large environment."""
    _fake_interpreter(env)
    aside = bootstrap._move_venv_aside(_Log())
    assert aside is not None
    assert aside.parent == env.venv.parent
    assert not env.venv.exists()
    assert bootstrap._restore_venv(aside, _Log()) is True
    assert env.venv.is_dir()


# --------------------------------------------------------------------------- #
# E. An import proof belongs to the interpreter that produced it
# --------------------------------------------------------------------------- #
def test_a_replaced_interpreter_invalidates_the_import_proof(env):
    """Phase 2 can swap the interpreter under an otherwise-matching stamp."""
    py = _fake_interpreter(env)
    bootstrap.record_import_proof("3.12.10")
    assert bootstrap.import_proof_is_current() is True

    # A rebuild writes a new python.exe: different bytes, different timestamp.
    py.write_bytes(b"a different interpreter entirely")
    os.utime(py, ns=(0, 1))

    assert bootstrap.import_proof_is_current() is False


def test_a_rebuilt_environment_cannot_inherit_the_old_proof(env, monkeypatch):
    _fake_interpreter(env)
    bootstrap.record_import_proof("3.12.10")
    assert bootstrap.import_proof_path().exists()

    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: False)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: bootstrap.VENV_DIR.mkdir(parents=True,
                                                                   exist_ok=True) or True)
    monkeypatch.setattr(bootstrap, "probe_capabilities",
                        lambda py: {"ssl": True, "tcl_tk_functional": True,
                                    "tkinter": True, "venv": True})

    bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert not bootstrap.import_proof_path().exists()
    assert bootstrap.import_proof_is_current() is False


def test_a_proof_without_an_interpreter_identity_is_re_proved(env):
    """Records written before Phase 2 simply have nothing to match."""
    _fake_interpreter(env)
    bootstrap.record_import_proof("3.12.10")
    payload = json.loads(bootstrap.import_proof_path().read_text(encoding="utf-8"))
    del payload["interpreter"]
    bootstrap.import_proof_path().write_text(json.dumps(payload), encoding="utf-8")

    assert bootstrap.import_proof_is_current() is False


def test_the_proof_window_is_still_one_named_constant():
    assert bootstrap.IMPORT_PROOF_MAX_AGE_DAYS == 7


# --------------------------------------------------------------------------- #
# F. The launchers, run for real in a sandbox
# --------------------------------------------------------------------------- #
#: Where stage 0 keeps the app's own Python (v0.9.0 P02-B-R1: the launcher runs ``--venv-check`` on it, never on
#: ``.venv``'s interpreter). The sandbox's stand-in is a venv launcher copied to that folder's root.
_MANAGED_STAND_IN = Path("files") / "runtime-data" / "uv" / "python" / "cpython-3.12.15-windows-x86_64-none"


def _sandbox(tmp_path: Path, *, exit_code: int | None, runnable: bool = True,
             venv_present: bool = True, launch_exit_code: int | None = None, managed: bool = True) -> Path:
    """A copy of the real launcher beside a stub bootstrap that answers as told.

    ``exit_code`` is what the stub returns for ``--venv-check`` (and everything else); ``launch_exit_code``, when
    given, is what it returns for ``--launch-only`` instead; ``runnable``
    decides whether the venv interpreter is a real one or a file that merely
    exists. A first-run fixture never creates an environment just to delete it.
    """
    root = tmp_path / "tree"
    (root / "scripts" / "shared").mkdir(parents=True)
    if venv_present:
        (root / ".venv" / "Scripts").mkdir(parents=True)

    if venv_present and runnable:
        subprocess.run([sys.executable, "-m", "venv", "--without-pip",
                        str(root / ".venv")], capture_output=True, check=True)
    elif venv_present:
        (root / ".venv" / "Scripts" / "python.exe").write_bytes(b"not an executable")
    # No pythonw.exe in the sandbox: the launch step runs on python.exe, and a launcher that reached for pythonw.exe
    # here would find nothing and fail these tests (as Smart App Control makes it fail on a real machine).
    if venv_present:
        (root / ".venv" / "Scripts" / "pythonw.exe").unlink(missing_ok=True)
    if managed:
        home = root / _MANAGED_STAND_IN
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(home)], capture_output=True, check=True)
        shutil.copy2(home / "Scripts" / "python.exe", home / "python.exe")
    base = exit_code if exit_code is not None else 0
    launch = launch_exit_code if launch_exit_code is not None else base
    stub = root / "scripts" / "shared" / "bootstrap.py"
    # --venv-check stands in for assess_venv_health: like the real one it probes .venv's interpreter (only that probe
    # runs it) and asks for a repair when it cannot run. Every start records which interpreter ran bootstrap.
    stub.write_text(
        "import subprocess, sys, pathlib\n"
        "root = pathlib.Path(__file__).resolve().parents[2]\n"
        "with (root / 'calls.log').open('a', encoding='utf-8') as fh:\n"
        "    fh.write(' '.join(sys.argv[1:]) + '\\n')\n"
        "with (root / 'interpreters.log').open('a', encoding='utf-8') as fh:\n"
        "    fh.write(sys.argv[1:][-1] + ' ' + sys.executable + '\\n')\n"
        "if '--venv-check' in sys.argv:\n"
        "    try:\n"
        "        subprocess.run([str(root / '.venv' / 'Scripts' / 'python.exe'), '-c', 'pass'], check=True)\n"
        "    except (OSError, subprocess.CalledProcessError):\n"
        f"        sys.exit({bootstrap.EXIT_VENV_REPAIR_REQUIRED})\n"
        f"sys.exit({launch} if '--launch-only' in sys.argv else {base})\n",
        encoding="utf-8")
    # v0.8.2 Phase 4 (D-6): a launcher never falls back to a Python found on PATH any more, so the sandbox carries a
    # stand-in stage 0 that reports this interpreter the way the real one reports the app's managed Python.
    (root / "scripts" / "shared" / "bootstrap_host.ps1").write_text(
        "param([string]$OutFile)\n"
        f"[IO.File]::WriteAllText((Join-Path (Get-Location) $OutFile), '{sys.executable}')\n"
        "exit 0\n", encoding="ascii")
    (root / BAT.name).write_bytes(BAT.read_bytes())
    return root


def _calls(root: Path) -> list[str]:
    log = root / "calls.log"
    return log.read_text(encoding="utf-8").split("\n") if log.exists() else []


def _interpreters(root: Path) -> list[tuple[str, Path]]:
    """``(last argument, interpreter that ran bootstrap)`` for every bootstrap start in the sandbox."""
    log = root / "interpreters.log"
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return [(line.split(" ", 1)[0], Path(line.split(" ", 1)[1])) for line in lines]


@WINDOWS_ONLY
def test_a_healthy_environment_launches_once_and_does_not_repair(tmp_path):
    root = _sandbox(tmp_path, exit_code=0)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root,
                       capture_output=True, text=True, timeout=120)

    assert r.returncode == 0
    calls = _calls(root)
    assert "--venv-check" in calls
    assert not any("--repair-venv" in c for c in calls)


@WINDOWS_ONLY
def test_a_healthy_launch_runs_launch_only_on_the_console_interpreter(tmp_path):
    """The launch step is asked for (on python.exe: the sandbox has no pythonw.exe at all) and ends the .bat cleanly."""
    root = _sandbox(tmp_path, exit_code=0)
    assert not (root / ".venv" / "Scripts" / "pythonw.exe").exists()

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=120)

    assert r.returncode == 0, r.stdout + r.stderr
    assert "--launch-only" in _calls(root)
    assert "could not be started" not in r.stdout


@WINDOWS_ONLY
def test_a_launch_that_did_not_start_is_reported_and_fails_the_launcher(tmp_path):
    """bootstrap exits non-zero when it could not start the hidden launch: never a silent 'started'."""
    root = _sandbox(tmp_path, exit_code=0, launch_exit_code=1)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=120,
                       input="\r\n")

    assert r.returncode == 1
    assert "The app could not be started" in r.stdout and "exit code 1" in r.stdout
    assert not any("--repair-venv" in c for c in _calls(root)), "a failed start is not a repair request"


@WINDOWS_ONLY
def test_a_launch_that_asks_for_a_repair_is_sent_to_the_repair_path(tmp_path):
    """The code can only come back when --launch-only ran in the .bat's own process; it is honoured, not lost."""
    root = _sandbox(tmp_path, exit_code=0, launch_exit_code=bootstrap.EXIT_VENV_REPAIR_REQUIRED)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=180)

    assert any("--repair-venv" in c for c in _calls(root)), r.stdout
    assert "repairing the app environment" in r.stdout.lower()


@WINDOWS_ONLY
def test_an_environment_bootstrap_calls_unhealthy_is_repaired(tmp_path):
    root = _sandbox(tmp_path, exit_code=bootstrap.EXIT_VENV_REPAIR_REQUIRED)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root,
                       capture_output=True, text=True, timeout=180)

    calls = _calls(root)
    assert "--venv-check" in calls
    assert any("--repair-venv" in c for c in calls), r.stdout
    assert "repairing the app environment" in r.stdout.lower()


@WINDOWS_ONLY
def test_an_interpreter_that_cannot_run_at_all_is_repaired(tmp_path):
    """Since v0.9.0 P02-B-R1 bootstrap judges it on the app's own Python, so it does get to start, and its probe of
    ``.venv``'s interpreter (the stub's stand-in for assess_venv_health) is what finds that it cannot run."""
    root = _sandbox(tmp_path, exit_code=0, runnable=False)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root,
                       capture_output=True, text=True, timeout=180)

    assert any("--repair-venv" in c for c in _calls(root)), r.stdout


@WINDOWS_ONLY
def test_a_missing_environment_still_runs_first_time_setup(tmp_path):
    root = _sandbox(tmp_path, exit_code=0, venv_present=False)
    assert not (root / ".venv").exists()

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root,
                       capture_output=True, text=True, timeout=180)

    assert "first-time setup" in r.stdout.lower()
    calls = _calls(root)
    assert not any("--venv-check" in c for c in calls)
    assert not any("--repair-venv" in c for c in calls)


@WINDOWS_ONLY
def test_the_windows_launcher_judges_the_environment_on_the_app_s_own_python(tmp_path):
    """v0.9.0 P02-B-R1: nothing in ``.venv`` runs before bootstrap has judged, from its files, that this app built it."""
    root = _sandbox(tmp_path, exit_code=0)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=120)

    assert r.returncode == 0, r.stdout + r.stderr
    starts = _interpreters(root)
    assert [step for step, _ in starts] == ["--venv-check", "--launch-only"]
    assert starts[0][1].parent == root / _MANAGED_STAND_IN, "the check ran on .venv's interpreter"
    assert starts[1][1] == root / ".venv" / "Scripts" / "python.exe"


@WINDOWS_ONLY
def test_an_environment_bootstrap_refuses_is_never_run_by_the_launcher(tmp_path):
    """An environment the check refuses (an unowned one answers 3) goes to the repair path; its interpreter never runs
    bootstrap. (The stand-in check probes it, as assess_venv_health does only for an environment it has judged owned.)"""
    root = _sandbox(tmp_path, exit_code=bootstrap.EXIT_VENV_REPAIR_REQUIRED)

    subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=180)

    starts = _interpreters(root)
    assert starts and starts[0][0] == "--venv-check"
    assert not any(exe == root / ".venv" / "Scripts" / "python.exe" for _, exe in starts)
    assert any(step == "--repair-venv" for step, _ in starts)


@WINDOWS_ONLY
def test_without_the_app_s_own_python_the_launcher_repairs_and_runs_nothing_in_venv(tmp_path):
    root = _sandbox(tmp_path, exit_code=0, managed=False)

    r = subprocess.run(["cmd", "/c", str(root / BAT.name)], cwd=root, capture_output=True, text=True, timeout=180)

    starts = _interpreters(root)
    assert not any(exe == root / ".venv" / "Scripts" / "python.exe" for _, exe in starts)
    assert [step for step, _ in starts] == ["--repair-venv"], r.stdout


# --------------------------------------------------------------------------- #
# G. Launcher contracts that are cheaper to state than to run
# --------------------------------------------------------------------------- #
def test_the_windows_launcher_asks_bootstrap_instead_of_looking_for_a_file():
    text = BAT.read_text(encoding="utf-8", errors="replace")
    assert "--venv-check" in text
    assert "--repair-venv" in text
    assert "--launch-only" in text
    # The old contract, gone: existence of pythonw.exe is no longer the gate.
    assert 'if exist ".venv\\Scripts\\pythonw.exe"' not in text


def test_the_windows_launcher_still_launches_without_a_console():
    """Still console-free, no longer through ``pythonw.exe`` (Smart App Control blocks it): bootstrap's hidden hand-off.

    The name is kept on purpose: the verification gate's feature map names this test id."""
    text = BAT.read_text(encoding="utf-8", errors="replace")
    assert '".venv\\Scripts\\python.exe" "%BOOTSTRAP%" --launch-only' in text
    assert "pythonw.exe\" \"%BOOTSTRAP%" not in text and 'start "" ".venv\\Scripts\\pythonw.exe"' not in text
    assert ":launchfailed" in text and "The app could not be started" in text, "a failed start is never silent"


def test_the_windows_launcher_owns_no_python_version_policy():
    """Version, ssl and Tk rules live in bootstrap, in one place."""
    text = BAT.read_text(encoding="utf-8", errors="replace").lower()
    for leaked in ("import ssl", "tkinter", "3.13", "version_info"):
        assert leaked not in text


def test_the_macos_launcher_acts_on_the_repair_exit_code():
    text = COMMAND.read_text(encoding="utf-8", errors="replace")
    assert "VENV_REPAIR_REQUIRED=3" in text
    assert "--repair-venv" in text
    assert "--launch-only" in text


def test_the_macos_launcher_notices_an_unrunnable_interpreter():
    text = COMMAND.read_text(encoding="utf-8", errors="replace")
    assert 'elif [ -e ".venv/bin/python" ]' in text


def test_the_repair_exit_code_is_not_an_overloaded_one():
    assert bootstrap.EXIT_VENV_REPAIR_REQUIRED == 3
    assert bootstrap.EXIT_VENV_REPAIR_REQUIRED != bootstrap.EXIT_SETUP_CANCELLED
    assert bootstrap.EXIT_VENV_REPAIR_REQUIRED not in (0, 1)


def test_python_is_never_installed_on_the_computer():
    """Reachable from an ordinary repair, and CSPW-PC has no admin rights. v0.7.0 portable layout: nothing is installed
    in any scope; the app's own Python is downloaded into its folder by stage 0."""
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "install_python")
    literals = [n.value for n in ast.walk(fn)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert "winget" not in literals and "--scope" not in literals

    text = BAT.read_text(encoding="utf-8", errors="replace")
    assert "bootstrap_host.ps1" in text  # the launcher hands Python acquisition to stage 0
    stage0 = (BAT.parent / "scripts" / "shared" / "bootstrap_host.ps1").read_text(encoding="ascii")
    assert "winget" not in stage0 and "InstallAllUsers" not in stage0
    assert "files\\runtime-data\\python" in stage0


def test_the_ffmpeg_winget_command_is_left_alone():
    """M5's FFmpeg half belongs to a later phase; only Python changed here."""
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "_install_ffmpeg")
    literals = [n.value for n in ast.walk(fn)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert "--scope" not in literals


# --------------------------------------------------------------------------- #
# H. The replacement transaction (Phase 2 remediation)
#
# The first cut of Phase 2 preserved the old environment, but not for long
# enough and not on every path. Review found four related gaps, all of which
# come down to the same thing: replacing an environment is a transaction, and it
# is not finished when the new interpreter can import ssl.
#
#   1. A Tk-broken environment passes venv_is_valid (interpreter + ssl), so it
#      was never set aside -- and the recreate step then rmtree'd it outright.
#   2. The aside was discarded when the candidate's capabilities passed, before
#      repair_venv had installed or proved a single package.
#   3. The replace decision used _is_kokoro_compatible (floor 3.10) while the
#      health model used is_full_feature_python (floor 3.11), so a 3.10 venv
#      could be called incompatible and then kept.
#   4. The final report read the version of the *base* interpreter, which says
#      nothing about the environment that actually ended up on disk.
# --------------------------------------------------------------------------- #
def _reconcile_spy(monkeypatch, *, pip_ok=True, validate_ok=True):
    calls = {"pip": 0, "validate": 0}

    def fake_pip(log):
        calls["pip"] += 1
        return pip_ok

    def fake_validate(log):
        calls["validate"] += 1
        return validate_ok

    monkeypatch.setattr(bootstrap, "install_requirements", fake_pip)
    monkeypatch.setattr(bootstrap, "validate_installed_packages", fake_validate)
    return calls


def _existing_venv(env, marker: str = "previous") -> Path:
    """An environment on disk with something identifiable inside it."""
    keepsake = env.venv / "keepsake.txt"
    keepsake.parent.mkdir(parents=True, exist_ok=True)
    keepsake.write_text(marker, encoding="utf-8")
    _fake_interpreter(env)
    return keepsake


def _creates_venv(monkeypatch, *, ok=True):
    def fake_create(argv, log):
        if not ok:
            return False
        (bootstrap.VENV_DIR / "Scripts").mkdir(parents=True, exist_ok=True)
        (bootstrap.VENV_DIR / "candidate.txt").write_text("new", encoding="utf-8")
        _fake_interpreter(SimpleNamespace(venv=bootstrap.VENV_DIR))
        return True

    monkeypatch.setattr(bootstrap, "create_venv", fake_create)


def _caps(ssl=True, tk=True):
    return {"ssl": ssl, "tcl_tk_functional": tk, "tkinter": tk, "venv": True}


# --- Gap 1: a Tk-broken environment is preserved before it is replaced ------ #
def _versions(monkeypatch, *, venv, base):
    """Make the venv interpreter and the base report different versions.

    Load-bearing for the 3.10 case: with a single flat stub both sides look
    alike and the replace decision cannot be observed at all.
    """
    venv_exe = str(bootstrap.venv_python())

    def fake_version(argv):
        return venv if argv and str(argv[0]) == venv_exe else base

    monkeypatch.setattr(bootstrap, "_interp_version_argv", fake_version)


def test_a_tk_broken_environment_is_set_aside_before_replacement(env, monkeypatch):
    """The exact Gap-1 precondition: venv_is_valid says yes, Tk says no.

    ``venv_is_valid`` tests the interpreter and ssl only, so a Tk-broken
    environment passed it — and nothing set it aside before the recreate step
    deleted it outright.
    """
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps(tk=False))
    _versions(monkeypatch, venv=(3, 12), base=(3, 12))
    _creates_venv(monkeypatch, ok=False)          # the replacement fails

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is False
    assert keepsake.exists(), "a CLI-capable environment was destroyed"
    assert keepsake.read_text(encoding="utf-8") == "previous"


def test_a_tk_broken_environment_is_replaced_when_a_better_base_exists(env, monkeypatch):
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    _versions(monkeypatch, venv=(3, 12), base=(3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is True
    assert (env.venv / "candidate.txt").exists()
    assert not keepsake.exists()
    assert not bootstrap._venv_aside_path().exists()


def test_nothing_destroys_an_environment_it_did_not_create(env, monkeypatch):
    """The recreate step may only ever discard a candidate."""
    keepsake = _existing_venv(env)
    # Healthy enough to keep, but the capability probe disagrees about Tk.
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 13))
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps(tk=False))
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: pytest.fail("must not rebuild"))

    bootstrap._create_validated_venv(["py", "-3.13"], _Log(), False)

    assert keepsake.exists()


# --- Gap 2: the transaction spans package install and real imports ---------- #
def test_a_pip_failure_after_a_new_venv_restores_the_previous_one(env, monkeypatch):
    """Capabilities passing is not the commit point."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)   # dead: replace
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch, pip_ok=False)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False
    assert keepsake.exists(), "the old environment was gone before pip even ran"
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert "put back" in message
    assert not (env.venv / "candidate.txt").exists()


def test_an_import_failure_after_a_new_venv_restores_the_previous_one(env, monkeypatch):
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch, validate_ok=False)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False
    assert keepsake.exists()
    assert "put back" in message


def test_no_success_state_is_written_when_the_replacement_fails(env, monkeypatch):
    """Phase 1's rules are untouched by the transaction change."""
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch, validate_ok=False)

    bootstrap.repair_venv(_Log())

    assert not bootstrap.requirements_state_path().exists()
    assert not bootstrap.import_proof_path().exists()


def test_a_committed_replacement_removes_the_previous_environment(env, monkeypatch):
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch)

    # The real health authority throughout: dead until the candidate exists,
    # healthy afterwards. Stubbing it out would have hidden the replace
    # decision, which is the thing under test.
    def staged_probe(py):
        return _probe() if (bootstrap.VENV_DIR / "candidate.txt").exists() else None

    monkeypatch.setattr(bootstrap, "probe_venv", staged_probe)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is True
    assert not keepsake.exists()
    assert (env.venv / "candidate.txt").exists()
    assert not bootstrap._venv_aside_path().exists()
    assert "repaired" in message


# --- Gap 3: one compatibility authority, floor 3.11 ------------------------- #
def test_a_310_environment_is_replaced_by_a_312_base(env, monkeypatch):
    """3.10 satisfies Kokoro's floor and not the project's. The project wins.

    ``venv_is_valid`` is True here on purpose: the 3.10 environment runs and has
    ssl, so the only thing that can decide to replace it is the version
    predicate — which is exactly the one that was wrong.
    """
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 10)))
    _versions(monkeypatch, venv=(3, 10), base=(3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())

    ok = bootstrap._create_validated_venv(["py", "-3.12"], _Log(), False)

    assert ok is True
    assert not keepsake.exists(), "the 3.10 environment was kept"
    assert (env.venv / "candidate.txt").exists()


def test_the_two_compatibility_predicates_disagree_about_310_on_purpose():
    """The bug was using the wrong one; both still exist and mean what they say."""
    assert bootstrap._is_kokoro_compatible((3, 10)) is True
    assert bootstrap.is_full_feature_python((3, 10)) is False


def test_a_310_environment_with_no_better_base_is_not_called_healthy(env, monkeypatch):
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 10)))

    health = bootstrap.assess_venv_health(compatible_base_available=False)

    assert health.state == bootstrap.VENV_DEGRADED
    assert health.is_fully_healthy is False
    assert health.can_launch is True


def test_a_310_environment_is_not_replaced_when_the_base_is_no_better(env, monkeypatch):
    """Nothing better to build with means churn, not repair."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 10)))
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 10))
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: pytest.fail("must not rebuild"))

    bootstrap._create_validated_venv(["py", "-3.10"], _Log(), False)

    assert keepsake.exists()


# --- Gap 4: report the environment that exists, not the base that built it -- #
def test_a_repair_reports_the_resulting_venv_not_the_selected_base(env, monkeypatch):
    """Base 3.12, resulting venv still 3.10: no full-health claim."""
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda argv, log, headless, txn=None: True)
    _reconcile_spy(monkeypatch)
    # The environment on disk did not actually become 3.12.
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 10)))

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is True                      # usable
    assert "repaired (Python" not in message   # but not claimed as full health
    assert "limits" in message
    assert "3.10" in message


def test_a_repair_that_leaves_an_unusable_venv_is_reported_as_failure(env, monkeypatch):
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda argv, log, headless, txn=None: True)
    _reconcile_spy(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)   # dead

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False
    assert "still not usable" in message


def test_a_successful_repair_names_the_version_the_venv_actually_has(env, monkeypatch):
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda argv, log, headless, txn=None: True)
    _reconcile_spy(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 11)))

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is True
    assert "3.11" in message


# --- Interrupted repairs -------------------------------------------------- #
def test_an_aside_left_with_no_environment_is_restored(env, monkeypatch):
    """Interruption A: renamed aside, killed before a candidate existed."""
    aside = bootstrap._venv_aside_path()
    (aside / "Scripts").mkdir(parents=True)
    _uv_pyvenv_cfg(aside)  # v0.9.0 P02-B-R1: what a repair sets aside is this copy's own environment
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")

    bootstrap.recover_interrupted_replacement(_Log())

    assert env.venv.is_dir()
    assert (env.venv / "keepsake.txt").read_text(encoding="utf-8") == "previous"
    assert not aside.exists()


def test_an_unproven_candidate_loses_to_the_preserved_environment(env, monkeypatch):
    """Interruption B: both present, candidate never finished its proof."""
    aside = bootstrap._venv_aside_path()
    (aside / "Scripts").mkdir(parents=True)
    _uv_pyvenv_cfg(aside)  # v0.9.0 P02-B-R1: what a repair sets aside is this copy's own environment
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    (env.venv / "Scripts").mkdir(parents=True)
    (env.venv / "candidate.txt").write_text("unproven", encoding="utf-8")
    _uv_pyvenv_cfg(env.venv)  # uv's own candidate (v0.9.0 P02-B: a folder nothing shows the app built is never deleted)

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "keepsake.txt").exists()
    assert not (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def _interrupted_both(env, *, proved: bool = True) -> Path:
    """Both directories present: a preserved environment and a candidate."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    _fake_interpreter(env)
    (env.venv / "candidate.txt").write_text("candidate", encoding="utf-8")
    if proved:
        bootstrap.record_import_proof("3.12.10")
    return aside


def test_an_interrupted_aside_is_seeded_with_this_platform_s_venv_layout(env):
    """The recovery fixtures must describe *this* platform's venv, not Windows'.

    ``aside / "Scripts" / <python>`` is where a Windows venv keeps its
    interpreter; on macOS and Linux it is ``bin/``. Seeding the Windows shape on
    a Mac produced an aside that production restored perfectly — the log says
    "Restored the previous environment; nothing was lost." — and that
    ``assess_venv_health`` then called ``absent``, because the interpreter was
    not where ``venv_python()`` looks. The repair therefore reported failure for
    a reason that existed only in the test. Asserted behaviourally: after a real
    restore, production must find its interpreter.
    """
    aside = _interrupted_both(env)

    assert (aside / bootstrap.venv_python().relative_to(bootstrap.VENV_DIR)).is_file()

    assert bootstrap._restore_venv(aside, _Log()) is True
    assert bootstrap.venv_python().is_file(), \
        "a restored aside must satisfy the interpreter production looks for"


def test_a_proved_and_launchable_candidate_supersedes_the_preserved_environment(
        env, monkeypatch):
    """Both halves of the commit condition, so the transaction had finished."""
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def test_a_proved_but_unlaunchable_candidate_does_not_win(env, monkeypatch):
    """The interruption window the import proof alone could not see.

    pip succeeded, the imports were proved, the proof was written -- and the
    process died before the final health check ever ran. Treating the proof as
    the whole commit condition deleted a working environment on the strength of
    a candidate nobody had confirmed could launch.
    """
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)   # will not run

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "keepsake.txt").read_text(encoding="utf-8") == "previous"
    assert not (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def test_a_proved_candidate_that_lost_ssl_does_not_win(env, monkeypatch):
    """Same window, a different way for the candidate to be unusable."""
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(ssl=False))

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "keepsake.txt").exists()
    assert not aside.exists()


def test_recovery_uses_the_same_health_meaning_as_the_commit(env, monkeypatch):
    """A degraded-but-launchable candidate is committable, so it wins.

    ``can_launch``, not ``is_fully_healthy`` -- the same meaning repair_venv
    uses immediately before commit. A different standard here would make
    recovery disagree with the transaction it is completing.
    """
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def test_an_interrupted_headless_repair_is_not_judged_against_a_gui_standard(
        env, monkeypatch):
    """A headless transaction never claimed Tk, so recovery must not demand it."""
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))

    bootstrap.recover_interrupted_replacement(_Log(), require_tk=False)

    assert (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def test_a_tkless_candidate_is_launchable_under_either_context(env, monkeypatch):
    """Honest about what ``require_tk`` does and does not decide here.

    With no better base available, a Tk-less environment is *degraded*, and
    degraded still launches — so the Tk context changes the state that gets
    reported, not whether the candidate may commit. The context is threaded
    through anyway so recovery evaluates the identical call to the one
    ``repair_venv`` makes before committing; a divergence there is precisely how
    the two would drift apart later.
    """
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    gui = bootstrap.assess_venv_health(require_tk=True,
                                       compatible_base_available=False)
    headless = bootstrap.assess_venv_health(require_tk=False,
                                            compatible_base_available=False)

    assert gui.state == bootstrap.VENV_DEGRADED
    assert headless.state == bootstrap.VENV_HEALTHY
    assert gui.can_launch is headless.can_launch is True

    bootstrap.recover_interrupted_replacement(_Log(), require_tk=True)

    assert (env.venv / "candidate.txt").exists()
    assert not aside.exists()


def test_an_unlaunchable_candidate_loses_under_both_contexts(env, monkeypatch):
    """The conditions that do decide it are context-independent, by design."""
    for require_tk in (True, False):
        aside = _interrupted_both(env)
        monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(ssl=False))

        bootstrap.recover_interrupted_replacement(_Log(), require_tk=require_tk)

        assert (env.venv / "keepsake.txt").exists(), require_tk
        shutil.rmtree(env.venv, ignore_errors=True)


def test_both_callers_pass_their_own_tk_context():
    """Recovery must not silently apply a standard the caller did not choose."""
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for name in ("repair_venv", "run_setup"):
        fn = next(n for n in ast.walk(tree)
                  if isinstance(n, ast.FunctionDef) and n.name == name)
        call = next(c for c in ast.walk(fn)
                    if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                    and c.func.id == "recover_interrupted_replacement")
        assert [kw.arg for kw in call.keywords] == ["require_tk"], name


def test_no_new_success_marker_file_was_introduced(env, monkeypatch):
    """Recovery re-evaluates the existing authorities; it records nothing new."""
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    before = {p.name for p in env.venv.iterdir()}

    bootstrap.recover_interrupted_replacement(_Log())

    assert {p.name for p in env.venv.iterdir()} == before
    assert not aside.exists()


def test_a_repair_recovers_before_starting_a_new_transaction(env, monkeypatch):
    """Interruption A, then the next repair: no manual deletion anywhere."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch)

    ok, _message = bootstrap.repair_venv(_Log())

    assert ok is True
    assert env.venv.is_dir()
    assert not aside.exists()


def test_an_aside_is_never_silently_overwritten(env):
    """If one somehow survives, a second gets a unique name rather than eating it."""
    aside = bootstrap._venv_aside_path()
    (aside / "Scripts").mkdir(parents=True)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    _fake_interpreter(env)

    second = bootstrap._move_venv_aside(_Log())

    assert second is not None
    assert second != aside
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "previous"


def test_first_run_setup_also_recovers_an_interrupted_repair():
    """An interrupted repair leaves no .venv, which looks like a fresh machine."""
    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef) and n.name == "run_setup")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "recover_interrupted_replacement" in called


def test_a_rollback_that_failed_is_not_reported_as_success(env, monkeypatch):
    txn = bootstrap.VenvReplacement(None)
    assert txn.rollback(_Log()) is False

    aside = bootstrap._venv_aside_path()
    (aside / "Scripts").mkdir(parents=True)
    txn = bootstrap.VenvReplacement(aside)
    monkeypatch.setattr(bootstrap, "_restore_venv", lambda a, log, **kwargs: False)
    assert txn.rollback(_Log()) is False


def test_the_second_launch_after_a_repair_is_an_ordinary_fast_path(env, monkeypatch,
                                                                   launch_spies):
    """No repair loop: a committed replacement just launches next time."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    first = bootstrap._launch_with_kokoro_healthcheck()
    second = bootstrap._launch_with_kokoro_healthcheck()

    assert (first, second) == (0, 0)
    assert launch_spies["launched"] == 2
    assert not bootstrap._venv_aside_path().exists()


# --------------------------------------------------------------------------- #
# I. The launcher's "any non-zero means repair" rule is safe
#
# The .bat cannot tell "bootstrap ran and returned 3" from "the interpreter
# could not start" -- cmd reports both as a non-zero errorlevel, and the second
# is precisely the case bootstrap cannot report, because it never runs. So the
# launcher treats every non-zero answer as a repair request.
#
# That is only defensible because a repair request is not itself destructive.
# --repair-venv re-asks the health authority, and an environment that turns out
# to be healthy is kept, not replaced. So an unrelated bootstrap failure costs a
# reconcile pass, never the environment. These tests hold that property in place,
# since it is what makes the coarse launcher rule acceptable.
# --------------------------------------------------------------------------- #
def test_a_spurious_repair_request_does_not_replace_a_healthy_environment(
        env, monkeypatch):
    """The safety net under the launcher's coarse exit-code rule."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    _versions(monkeypatch, venv=(3, 12), base=(3, 12))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: pytest.fail("a healthy environment was replaced"))
    _reconcile_spy(monkeypatch)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is True
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert "repaired" in message


def test_the_launcher_treats_every_non_zero_check_as_a_repair_request():
    """Documented on purpose: cmd cannot distinguish the dead-interpreter case."""
    text = BAT.read_text(encoding="utf-8", errors="replace")
    assert "if errorlevel 1 goto needsrepair" in text


def test_the_repair_request_code_is_what_bootstrap_actually_returns(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)
    monkeypatch.setattr(bootstrap, "show_warning_dialog", lambda *a, **k: None)

    assert bootstrap._venv_check() == bootstrap.EXIT_VENV_REPAIR_REQUIRED


def test_a_healthy_environment_answers_the_check_with_zero(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    assert bootstrap._venv_check() == 0


def test_a_degraded_environment_answers_the_check_with_zero(env, monkeypatch):
    """Degraded launches. Only a genuine repair opportunity returns 3."""
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: None)

    assert bootstrap._venv_check() == 0


def _interrupted_repair(env, *, aside_engine=False, candidate_engine=False) -> Path:
    """What a repair killed during pip leaves: a candidate whose interpreter runs, and the aside it replaced.

    ``aside_engine``/``candidate_engine`` put something under that side's ``engines/`` (only an earlier version did)."""
    _fake_interpreter(env)
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    if aside_engine:
        aside.joinpath(*_ENGINE).mkdir(parents=True)
    if candidate_engine:
        env.venv.joinpath(*_ENGINE).mkdir(parents=True)
    return aside


def test_an_unfinished_repair_is_a_repair_request_even_when_the_candidate_runs(env, monkeypatch):
    """HOME-PC 2026-10-30: the candidate's interpreter already ran, so the health check called it healthy and the
    launcher used it, while the replaced environment stayed set aside. (Since v0.9.0 P02-A this holds when neither side
    holds anything under ``engines/``; the state where one does is left alone, below.)"""
    _interrupted_repair(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())  # healthy on its own
    assert bootstrap.unfinished_replacement() is True
    assert bootstrap._venv_check() == bootstrap.EXIT_VENV_REPAIR_REQUIRED


def test_the_launch_path_hands_an_unfinished_repair_back_before_touching_packages(env, monkeypatch):
    _interrupted_repair(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    monkeypatch.setattr(bootstrap, "requirements_are_current",
                        lambda *a, **k: pytest.fail("packages were reconciled into an unproved candidate"))
    monkeypatch.setattr(bootstrap, "launch_gui", lambda *a, **k: pytest.fail("an unproved candidate was launched"))
    assert bootstrap._launch_with_kokoro_healthcheck() == bootstrap.EXIT_VENV_REPAIR_REQUIRED


@pytest.mark.parametrize("holder", ["aside", "candidate", "both"])
def test_a_left_alone_held_engine_state_never_becomes_a_repair_on_every_launch(env, monkeypatch, holder):
    """v0.9.0 P02-A: recovery leaves an interrupted replacement alone on purpose when either side holds anything under
    ``engines/`` (it never moves or deletes those); asking for a repair would loop."""
    _interrupted_repair(env, aside_engine=holder in ("aside", "both"), candidate_engine=holder in ("candidate", "both"))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    assert bootstrap.unfinished_replacement() is False
    assert bootstrap._venv_check() == 0


def test_without_an_aside_nothing_changes(env, monkeypatch):
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    assert bootstrap.unfinished_replacement() is False
    assert bootstrap._venv_check() == 0


# --------------------------------------------------------------------------- #
# J. A refused rename is a failed replacement, never a kept-and-reported one
#
# On Windows another process (an indexer, a scanner, an editor's file watcher)
# can hold a directory open for a millisecond or two, and while it does,
# os.replace of that directory fails with WinError 5. _move_venv_aside reported
# that by returning None, and _create_validated_venv carried on regardless: it
# kept the environment it had just decided must be replaced, reconciled packages
# into it, and repair_venv told the user "The environment was rebuilt, with
# limits" when nothing had been rebuilt. This was caught as an intermittent
# failure of the 3.10 and Tk-broken replacement tests above.
#
# The rule now: when a replacement is required, the old environment must have
# been moved aside before anything is created in its place. If it cannot be,
# the repair stops and says so, with the old environment exactly as it was.
# Short-lived refusals (WinError 5 and 32 only) get a few retries of the same
# rename inside one bounded window, driven here by a controlled clock.
# --------------------------------------------------------------------------- #
class _Clock:
    """Stands in for the retry's monotonic clock and sleep."""

    def __init__(self, *, oversleep: float = 0.0) -> None:
        self.start = self.now = 1000.0
        self.oversleep = oversleep
        self.sleeps: list[float] = []
        self.planned_wakes: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.planned_wakes.append(self.now + seconds)
        self.now += seconds + self.oversleep


def _controlled_time(monkeypatch, **kwargs) -> _Clock:
    clock = _Clock(**kwargs)
    monkeypatch.setattr(bootstrap, "_aside_monotonic", clock.monotonic)
    monkeypatch.setattr(bootstrap, "_aside_sleep", clock.sleep)
    return clock


def _windows_rename_retry(monkeypatch) -> None:
    """Windows' bounded retry of a refused rename (WinError 5 or 32), applied where it acts: ``_replace_retrying``, which
    both setting the venv aside and moving a superseded one to its discard name use, runs with ``bootstrap.IS_WINDOWS``
    answering True.

    ``IS_WINDOWS`` also chooses the venv's layout (``Scripts/python.exe`` or ``bin/python``) and switches on the repair's
    long-path preflight, which reads this copy's real folder depth and the machine's registry (``winreg``; proved in
    test_long_paths). Set for the whole test after the fixture had laid the venv out for this host, it made the repair
    look for an interpreter that was not there and read a registry a Mac does not have, so the refusal injected at
    ``os.replace`` was never reached. Here everything else the repair does stays this host's, and the injected refusal
    meets exactly the Windows retry policy. On Windows nothing changes."""
    retrying = bootstrap._replace_retrying

    def with_the_windows_policy(*args, **kwargs):
        with pytest.MonkeyPatch.context() as policy:
            policy.setattr(bootstrap, "IS_WINDOWS", True)
            return retrying(*args, **kwargs)

    monkeypatch.setattr(bootstrap, "_replace_retrying", with_the_windows_policy)


def _win_error(code: int | None) -> OSError:
    """A refusal carrying ``code`` as its Windows error, on any platform."""
    exc = PermissionError(13, "Access is denied")
    exc.winerror = code
    return exc


def _always(code: int | None):
    while True:
        yield _win_error(code)


def _refusing_rename(monkeypatch, refusals, clock: _Clock | None = None,
                     *, cost: float = 0.0) -> list:
    """``os.replace`` that refuses to move the venv, then really moves it.

    Each attempt on the venv takes the next exception from ``refusals`` and
    raises it; once they run out the real rename happens. Every other rename
    (restoring an aside, pytest's own) goes straight through. Returns the
    attempts, stamped with the controlled clock's time when there is one;
    ``cost`` is how long each attempt takes on that clock.
    """
    real_replace = os.replace
    pending = iter(refusals)
    attempts: list = []

    def fake_replace(src, dst, *args, **kwargs):
        if Path(src) == bootstrap.VENV_DIR:
            attempts.append(clock.now if clock is not None else None)
            if clock is not None:
                clock.now += cost
            exc = next(pending, None)
            if exc is not None:
                raise exc
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(bootstrap.os, "replace", fake_replace)
    return attempts


def _no_aside_exists(env) -> bool:
    return not any(p.name.startswith(bootstrap._venv_aside_path().name)
                   for p in env.tmp.iterdir())


def test_a_refused_aside_stops_the_replacement_before_anything_is_built(
        env, monkeypatch):
    """Scenario A, first-run ownership: the replace decision stands or nothing happens."""
    keepsake = _existing_venv(env)
    _windows_rename_retry(monkeypatch)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(tk=False))
    _versions(monkeypatch, venv=(3, 12), base=(3, 12))
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: pytest.fail("built over an environment "
                                                      "that was never set aside"))
    clock = _controlled_time(monkeypatch)
    _refusing_rename(monkeypatch, _always(5), clock)
    log = _Log()

    ok = bootstrap._create_validated_venv(["py", "-3.12"], log, False)

    assert ok is False
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert bootstrap.venv_python().read_bytes() == b"not a real interpreter"
    assert _no_aside_exists(env)
    assert "Could not set the existing environment aside" in log.text
    assert "venv ready" not in log.text


def test_a_refused_aside_is_a_truthful_repair_failure(env, monkeypatch):
    """Scenario A through repair_venv: the exact false success that was observed.

    A 3.10 environment runs, so with the rename refused the old code kept it,
    reconciled into it and reported "rebuilt, with limits".
    """
    keepsake = _existing_venv(env)
    _windows_rename_retry(monkeypatch)
    monkeypatch.setattr(bootstrap, "venv_is_valid", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 10)))
    _versions(monkeypatch, venv=(3, 10), base=(3, 12))
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    monkeypatch.setattr(bootstrap, "create_venv",
                        lambda argv, log: pytest.fail("built over an environment "
                                                      "that was never set aside"))
    calls = _reconcile_spy(monkeypatch)
    clock = _controlled_time(monkeypatch)
    _refusing_rename(monkeypatch, _always(5), clock)
    log = _Log()

    ok, message = bootstrap.repair_venv(log)

    assert ok is False
    assert "could not be rebuilt" in message
    assert "with limits" not in message and "repaired" not in message
    assert calls == {"pip": 0, "validate": 0}, "packages went into the old environment"
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert _no_aside_exists(env)
    assert not bootstrap.requirements_state_path().exists()
    assert not bootstrap.import_proof_path().exists()
    assert "Could not set the existing environment aside" in log.text


@pytest.mark.parametrize("code", [5, 32])
def test_a_momentary_refusal_is_retried_and_the_replacement_goes_ahead(
        env, monkeypatch, code):
    """Scenario B: one refusal, then the same rename succeeds and the transaction runs."""
    keepsake = _existing_venv(env)
    _windows_rename_retry(monkeypatch)
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _reconcile_spy(monkeypatch)
    monkeypatch.setattr(
        bootstrap, "probe_venv",
        lambda py: _probe() if (bootstrap.VENV_DIR / "candidate.txt").exists() else None)
    clock = _controlled_time(monkeypatch)
    attempts = _refusing_rename(monkeypatch, [_win_error(code)], clock)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is True
    assert "repaired" in message
    assert len(attempts) == 2
    assert len(clock.sleeps) == 1
    assert not keepsake.exists()
    assert (env.venv / "candidate.txt").exists()
    assert _no_aside_exists(env)


@pytest.mark.parametrize("oversleep, cost", [(0.0, 0.0), (0.1, 0.0), (0.0, 0.06)])
def test_a_refusal_that_persists_is_retried_inside_one_bounded_window(
        env, monkeypatch, oversleep, cost):
    """Scenario C: bounded by attempts and by the clock, then an honest None.

    ``oversleep`` makes every sleep run long and ``cost`` makes every refused
    rename slow, as a busy machine can, so the deadline rather than the attempt
    count is what has to stop it: no attempt starts after it, and no sleep is
    begun that would only end beyond it.
    """
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    clock = _controlled_time(monkeypatch, oversleep=oversleep)
    attempts = _refusing_rename(monkeypatch, _always(5), clock, cost=cost)
    log = _Log()

    assert bootstrap._move_venv_aside(log) is None

    window_end = clock.start + bootstrap._ASIDE_RETRY_BUDGET_S
    assert 1 < len(attempts) <= len(bootstrap._ASIDE_RETRY_DELAYS_S) + 1
    assert all(t <= window_end for t in attempts)
    assert all(t <= window_end for t in clock.planned_wakes)
    assert sum(clock.sleeps) <= bootstrap._ASIDE_RETRY_BUDGET_S
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert _no_aside_exists(env)
    assert "Could not set the existing environment aside" in log.text


def test_the_retry_window_is_the_one_the_owner_approved():
    assert bootstrap._ASIDE_RETRY_BUDGET_S <= 0.25
    assert sum(bootstrap._ASIDE_RETRY_DELAYS_S) <= bootstrap._ASIDE_RETRY_BUDGET_S
    assert set(bootstrap._ASIDE_TRANSIENT_WINERRORS) == {5, 32}


@pytest.mark.parametrize("code", [None, 2, 3, 17, 183])
def test_any_other_refusal_fails_at_once(env, monkeypatch, code):
    """Scenario D: not access-denied or a sharing violation, so not retried."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    clock = _controlled_time(monkeypatch)
    attempts = _refusing_rename(monkeypatch, _always(code), clock)

    assert bootstrap._move_venv_aside(_Log()) is None

    assert len(attempts) == 1
    assert clock.sleeps == []
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert _no_aside_exists(env)


def test_off_windows_a_refusal_is_never_retried(env, monkeypatch):
    """Non-Windows semantics are unchanged, whatever the exception carries."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", False)
    clock = _controlled_time(monkeypatch)
    attempts = _refusing_rename(monkeypatch, _always(5), clock)

    assert bootstrap._move_venv_aside(_Log()) is None

    assert len(attempts) == 1
    assert clock.sleeps == []
    assert keepsake.exists()


def test_a_retry_never_lands_on_an_aside_that_appeared_meanwhile(env, monkeypatch):
    """The guard is re-checked before every retry, not only the first attempt."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    clock = _controlled_time(monkeypatch)
    aside = bootstrap._venv_aside_path()

    def sleep_while_an_aside_appears(seconds):
        clock.sleep(seconds)
        aside.mkdir()
        (aside / "keepsake.txt").write_text("someone else's", encoding="utf-8")

    monkeypatch.setattr(bootstrap, "_aside_sleep", sleep_while_an_aside_appears)
    attempts = _refusing_rename(monkeypatch, [_win_error(5)], clock)

    assert bootstrap._move_venv_aside(_Log()) is None

    assert len(attempts) == 1
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "someone else's"
    assert keepsake.read_text(encoding="utf-8") == "previous"


def test_a_degraded_environment_is_still_kept_without_any_rename(env, monkeypatch):
    """Scenario E: the new stop applies only when replacement was actually required."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(version=(3, 13)))
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 13))
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    attempts = _refusing_rename(monkeypatch, _always(5))

    ok = bootstrap._create_validated_venv(["py", "-3.13"], _Log(), False)

    assert ok is True
    assert attempts == []
    assert keepsake.read_text(encoding="utf-8") == "previous"


# --------------------------------------------------------------------------- #
# K. Anything held under ``.venv/engines`` is never moved, deleted or replaced with its environment
#    (v0.7.0 P04A, plan Revision 2 §5.5; v0.9.0 P02-A)
#
# v0.7.0 to v0.8.1 kept independent engine environments at ``.venv/engines/<engine>`` (Qwen3 v0.7.0-v0.8.1,
# OmniVoice v0.8.0-v0.8.1); a copy may still hold one. Setting ``.venv`` aside carries such a child into
# ``.venv.replaced``, and ``commit`` then ``rmtree``'d that whole folder -- a multi-gigabyte engine gone with the old app
# environment. Until v0.9.0 P02-A the repair carried ``engines/`` home across the replacement. P02-A retired that
# cross-version migration: this version never uses, moves or deletes anything under ``engines/``, so it fails closed.
#
# * A repair, or first-run setup's own replacement, of a ``.venv`` holding anything under ``engines/`` (an engine, a
#   file, an ``engines`` that is a file or a link, or one that cannot be read) is refused before anything changes:
#   ``.venv`` byte-identical, nothing set aside or discarded, the lease still taken first and given back.
# * An interrupted replacement where either side holds something there is left exactly as it is, and is never reported
#   as unfinished (that would be a repair on every launch). An aside holding one with no ``.venv`` is restored whole.
# * Nothing deletes a folder that holds something there: not the discard, not the rollback, not the cleanup of a
#   ``.venv.discarded`` (which is also never deleted when it is a link). A link is never followed.
#
# Every engine here is a synthetic folder whose bytes are hashed before and after.
# --------------------------------------------------------------------------- #
_ENGINE = ("engines", "omnivoice")
#: Where v0.7.0 P04C to v0.8.1 built the Qwen3 engine (``.venv/engines/qwen3``): the engine is gone from the app, a copy
#: may still hold one, and it is owner data held like anything else under ``engines/``.
_LEFTOVER_QWEN3 = ("engines", "qwen3")
#: What ``.venv/engines`` may hold on a copy an earlier version used; each one refuses a replacement on its own.
_HELD = ("omnivoice", "leftover-qwen3", "a-single-file", "engines-is-a-file")


def _tree(root: Path) -> dict[str, str]:
    """Every file under ``root`` by relative path, with its SHA-256."""
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _engine_in(parent: Path, engine: tuple[str, str] = _ENGINE) -> Path:
    return parent.joinpath(*engine)


def _plant_engine(parent: Path, marker: str = "engine", engine: tuple[str, str] = _ENGINE) -> dict[str, str]:
    """A held child environment's worth of identifiable files. Returns their hashes."""
    child = _engine_in(parent, engine)
    (child / "Lib" / "site-packages" / "torch").mkdir(parents=True)
    (child / "pyvenv.cfg").write_text("home = C:/base\ninclude-system-site-packages = false\n", encoding="utf-8")
    (child / "Scripts").mkdir()
    (child / "Scripts" / "python.exe").write_bytes(b"child interpreter " + marker.encode())
    (child / "Lib" / "site-packages" / "torch" / "weights.bin").write_bytes(marker.encode() * 4096)
    return _tree(child)


def _hold(parent: Path, what: str) -> None:
    """Put one of :data:`_HELD` under ``parent/engines``."""
    engines = parent / venv_layout.ENGINES_DIRNAME
    if what == "omnivoice":
        _plant_engine(parent)
    elif what == "leftover-qwen3":
        _plant_engine(parent, "qwen3", _LEFTOVER_QWEN3)
    elif what == "a-single-file":
        engines.mkdir(parents=True)
        (engines / "notes.txt").write_text("the owner's", encoding="utf-8")
    elif what == "engines-is-a-file":
        parent.mkdir(parents=True, exist_ok=True)
        engines.write_text("not a folder", encoding="utf-8")
    else:
        raise AssertionError(what)


def _protected(env) -> dict[str, str]:
    """Models, transcripts, settings, caches and logs: outside every environment, and hashed.

    The lock files are here too, empty, as on any copy that has installed an engine: since v0.7.0 P04C a repair locks
    ``setup.lock`` and OmniVoice's two (``shared.engine_lease``), and locking must neither change them nor add anything
    beside them. The Qwen3 data and its ``inference.lock``/``engine.lock`` are what a copy an earlier version used
    still holds (v0.9.0 P01-C: no longer taken, never changed).
    """
    data = env.tmp / "files" / "runtime-data"
    for relative, payload in (("models/qwen3/base/model.safetensors", b"model" * 512),
                              ("qwen3/transcript-selection.json", b'{"schema": 1, "voices": {}}'),
                              ("qwen3/cache/hf/blob", b"cache"),
                              ("qwen3/setup.lock", b""), ("qwen3/inference.lock", b""), ("qwen3/engine.lock", b""),
                              ("locks/setup.lock", b""),
                              ("omnivoice/inference.lock", b""), ("omnivoice/engine.lock", b""),
                              ("settings.json", b"{}"),
                              ("logs/session.log", b"log")):
        target = data / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    return _tree(data)


def _protected_after(env) -> dict[str, str]:
    return _tree(env.tmp / "files" / "runtime-data")


def _successful_repair_fakes(monkeypatch, *, reconcile=None):
    """Everything ``repair_venv`` calls out to, faked so the real transaction runs."""
    monkeypatch.setattr(bootstrap, "find_suitable_python", lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    _creates_venv(monkeypatch)
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    if reconcile is None:
        _reconcile_spy(monkeypatch)
    else:
        monkeypatch.setattr(bootstrap, "reconcile_requirements", reconcile)
    monkeypatch.setattr(bootstrap, "probe_venv",
                        lambda py: _probe() if (bootstrap.VENV_DIR / "candidate.txt").exists() else None)


def _never_rebuilt(monkeypatch) -> None:
    """A refused replacement searches for no interpreter, sets nothing aside and builds nothing."""
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: pytest.fail("an interpreter was searched for"))
    monkeypatch.setattr(bootstrap, "install_python", lambda log, prefer_tk=True: pytest.fail("a Python was installed"))
    monkeypatch.setattr(bootstrap, "_move_venv_aside", lambda log: pytest.fail("the environment was set aside"))
    monkeypatch.setattr(bootstrap, "create_venv", lambda argv, log: pytest.fail("an environment was built"))


def _assert_refused_and_untouched(env, ok: bool, message: str, before: dict[str, str]) -> None:
    assert ok is False
    assert message.startswith(bootstrap.REPLACE_REFUSED) and bootstrap.HELD_ENGINES_DETAIL in message
    assert _tree(env.venv) == before  # byte-identical, engines/ included
    assert _no_aside_exists(env) and not os.path.lexists(bootstrap._venv_discard_path())


def _refusing_rename_of(monkeypatch, name: str, refusals) -> list:
    """``os.replace`` that refuses to move the folder called ``name``, then really moves it."""
    real_replace = os.replace
    pending = iter(refusals)
    attempts: list = []

    def fake_replace(src, dst, *args, **kwargs):
        if Path(src).name == name:
            attempts.append(str(dst))
            exc = next(pending, None)
            if exc is not None:
                raise exc
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(bootstrap.os, "replace", fake_replace)
    return attempts


# --- the whole repair: refused before anything changes ---------------------- #
@pytest.mark.parametrize("held", _HELD)
def test_a_repair_of_an_environment_holding_anything_under_engines_is_refused_before_anything_changes(
        env, monkeypatch, held):
    _existing_venv(env)
    _hold(env.venv, held)
    before = _tree(env.venv)
    protected = _protected(env)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)
    log = _Log()

    ok, message = bootstrap.repair_venv(log)

    _assert_refused_and_untouched(env, ok, message, before)
    assert f"[!!] {bootstrap.REPLACE_REFUSED}" in log.text
    assert not (env.venv / "candidate.txt").exists()
    assert _protected_after(env) == protected


def test_a_repair_of_an_environment_whose_engines_cannot_be_read_is_refused(env, monkeypatch):
    """An unreadable ``engines`` counts as holding something (fail closed)."""
    _existing_venv(env)
    _plant_engine(env.venv)
    before = _tree(env.venv)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)
    real_scandir = os.scandir

    def refused(path):
        if Path(path).name == venv_layout.ENGINES_DIRNAME:
            raise PermissionError(13, "Access is denied", str(path))
        return real_scandir(path)

    with monkeypatch.context() as patch:
        patch.setattr(venv_layout.os, "scandir", refused)
        ok, message = bootstrap.repair_venv(_Log())

    _assert_refused_and_untouched(env, ok, message, before)


@pytest.mark.parametrize("state", ["repairable", "no-interpreter"])
def test_first_run_setup_refuses_to_replace_an_environment_holding_an_engine(env, monkeypatch, state):
    """``_create_validated_venv`` owning the transaction (first-run setup) refuses the same way, whether the environment
    cannot run (repairable) or its folder holds no interpreter at all (absent, folder present)."""
    if state == "repairable":
        _existing_venv(env)
    _plant_engine(env.venv)
    _uv_pyvenv_cfg(env.venv)  # uv's own (v0.9.0 P02-B: one nothing shows the app built is refused as unproven first)
    before = _tree(env.venv)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)  # nothing in it runs
    monkeypatch.setattr(bootstrap, "probe_capabilities", lambda py: _caps())
    _never_rebuilt(monkeypatch)
    log = _Log()

    assert bootstrap._create_validated_venv(["py", "-3.12"], log, False) is False

    assert f"[!!] {bootstrap.REPLACE_REFUSED} {bootstrap.HELD_ENGINES_DETAIL}" in log.text
    assert _tree(env.venv) == before
    assert _no_aside_exists(env) and not os.path.lexists(bootstrap._venv_discard_path())


def test_the_lease_is_taken_before_the_held_engine_refusal_and_given_back_after_it(env, monkeypatch):
    """The order every repair keeps: the lease, then recovery, then the question whether ``.venv`` may be replaced."""
    _existing_venv(env)
    _plant_engine(env.venv)
    before = _tree(env.venv)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)
    order = []
    real_lease = bootstrap._take_engine_lease
    real_recover = bootstrap.recover_interrupted_replacement
    real_refusal = bootstrap.replacement_refusal
    monkeypatch.setattr(bootstrap, "_take_engine_lease", lambda log, what: order.append("lease") or real_lease(log, what))
    monkeypatch.setattr(bootstrap, "recover_interrupted_replacement",
                        lambda log, require_tk=True: order.append("recover") or real_recover(log, require_tk=require_tk))
    monkeypatch.setattr(bootstrap, "replacement_refusal", lambda: order.append("refusal") or real_refusal())

    ok, message = bootstrap.repair_venv(_Log(), headless=True)

    assert order == ["lease", "recover", "refusal"]
    _assert_refused_and_untouched(env, ok, message, before)
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)  # given back on the refusal path too


def test_something_that_lands_in_the_previous_environment_mid_repair_is_kept_not_deleted(env, monkeypatch):
    """Defence in depth: the repair refuses to start on a parent holding anything under ``engines/``, and the discard
    still refuses on its own, whatever got there afterwards."""
    keepsake = _existing_venv(env)
    planted: dict = {}

    def reconcile_while_something_lands_in_the_aside(log):
        planted.update(_plant_engine(bootstrap._venv_aside_path()))
        return True, bootstrap.RECONCILE_OK

    _successful_repair_fakes(monkeypatch, reconcile=reconcile_while_something_lands_in_the_aside)

    ok, message = bootstrap.repair_venv(_Log())

    aside = bootstrap._venv_aside_path()
    assert ok is True  # the app environment itself was repaired
    assert "kept" in message and "nothing was deleted" in message
    assert _tree(_engine_in(aside)) == planted and (aside / keepsake.name).read_text(encoding="utf-8") == "previous"
    assert not _engine_in(env.venv).exists()  # never carried over, never pretended to be installed
    assert not os.path.lexists(bootstrap._venv_discard_path())
    assert bootstrap.unfinished_replacement() is False  # and never a repair on every launch


# --- 1. before the parent is replaced -------------------------------------- #
def test_a_parent_holding_an_engine_is_never_even_tried_to_be_set_aside(env, monkeypatch):
    """The refusal comes before any rename: none is attempted, so none can half-happen."""
    keepsake = _existing_venv(env)
    engine = _plant_engine(env.venv)
    _successful_repair_fakes(monkeypatch)
    _windows_rename_retry(monkeypatch)
    _controlled_time(monkeypatch)
    attempts = _refusing_rename(monkeypatch, _always(5))

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False and message.startswith(bootstrap.REPLACE_REFUSED)
    assert attempts == []
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert _tree(_engine_in(env.venv)) == engine
    assert _no_aside_exists(env)


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="an open handle only blocks a rename on Windows")
def test_a_running_engine_holds_its_parent_in_place_and_nothing_is_lost(env):
    """A real Windows handle inside the child (a worker still running), not a simulated refusal."""
    keepsake = _existing_venv(env)
    engine = _plant_engine(env.venv)
    weights = _engine_in(env.venv) / "Lib" / "site-packages" / "torch" / "weights.bin"
    log = _Log()
    with open(weights, "rb"):
        assert bootstrap._move_venv_aside(log) is None
    assert "Could not set the existing environment aside" in log.text
    assert keepsake.exists() and _tree(_engine_in(env.venv)) == engine
    assert _no_aside_exists(env)


# --- 2. after the parent was set aside ------------------------------------- #
def test_interrupted_after_the_aside_the_parent_comes_back_with_its_engine(env):
    """No ``.venv``: the aside is the last-known-good environment and goes back whole, ``engines/`` included."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    engine = _plant_engine(aside)

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "keepsake.txt").exists() and _tree(_engine_in(env.venv)) == engine
    assert not aside.exists()


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="an open handle only blocks a rename on Windows")
def test_a_real_handle_on_the_held_engine_keeps_the_aside_whole_until_it_is_released(env):
    """The restore is one rename of the whole aside; a program with a file of the engine open refuses it, and the
    aside stays whole under its own name until the next run."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    engine = _plant_engine(aside)
    weights = _engine_in(aside) / "Lib" / "site-packages" / "torch" / "weights.bin"
    log = _Log()
    with open(weights, "rb"):
        bootstrap.recover_interrupted_replacement(log)
    assert "Could not restore the previous environment" in log.text
    assert not env.venv.exists() and _tree(_engine_in(aside)) == engine

    bootstrap.recover_interrupted_replacement(_Log())

    assert (env.venv / "keepsake.txt").exists() and _tree(_engine_in(env.venv)) == engine
    assert not aside.exists()


# --- 3. both present and either holds something: left exactly alone -------- #
@pytest.mark.parametrize("proof", ["proved", "unproved", "proved-but-cannot-run"])
@pytest.mark.parametrize("holder", ["aside", "candidate", "both"])
def test_an_interrupted_replacement_where_either_side_holds_an_engine_is_left_exactly_alone(
        env, monkeypatch, holder, proof):
    """Neither is restored, discarded or even judged, whatever the candidate's proof says."""
    aside = _interrupted_both(env, proved=proof != "unproved")
    if holder in ("aside", "both"):
        _plant_engine(aside, "old")
    if holder in ("candidate", "both"):
        _plant_engine(env.venv, "new")
    before_aside, before_venv = _tree(aside), _tree(env.venv)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe(ssl=proof != "proved-but-cannot-run"))
    monkeypatch.setattr(bootstrap, "assess_venv_health",
                        lambda **kwargs: pytest.fail("recovery judged a candidate it must leave alone"))
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert "both were left exactly as they are" in log.text
    assert _tree(aside) == before_aside and _tree(env.venv) == before_venv
    assert not os.path.lexists(bootstrap._venv_discard_path())
    assert bootstrap.unfinished_replacement() is False


# --- 4. after commit, before / during cleanup ------------------------------- #
def test_interrupted_during_cleanup_a_half_deleted_aside_is_finished_off(env, monkeypatch):
    """Commit had begun deleting the aside (it held nothing under ``engines/``) and was cut short. v0.9.0 P02-B: what is
    left still carries uv's ``pyvenv.cfg``, which every deletion removes last (``_delete_environment``)."""
    aside = bootstrap._venv_aside_path()
    (aside / "Lib" / "leftover").mkdir(parents=True)
    (aside / "Lib" / "leftover" / "half.pyc").write_bytes(b"x")
    _uv_pyvenv_cfg(aside)
    _fake_interpreter(env)
    (env.venv / "candidate.txt").write_text("candidate", encoding="utf-8")
    bootstrap.record_import_proof("3.12.10")
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    bootstrap.recover_interrupted_replacement(_Log())

    assert not aside.exists() and not os.path.lexists(bootstrap._venv_discard_path())
    assert (env.venv / "candidate.txt").read_text(encoding="utf-8") == "candidate"


# --- 5. during the rollback ------------------------------------------------- #
class _Killed(BaseException):
    """The process dying mid-step: not an error anything may catch."""


def test_a_rollback_killed_while_deleting_the_candidate_is_not_mistaken_for_a_finished_repair(env, monkeypatch):
    aside = _interrupted_both(env)  # the candidate carries a current proof
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    def killed(*args, **kwargs):
        raise _Killed()

    with monkeypatch.context() as patch:
        patch.setattr(bootstrap.shutil, "rmtree", killed)
        with pytest.raises(_Killed):
            bootstrap._restore_venv(aside, _Log())

    # The candidate's proof went before any deletion began, and the aside is still whole.
    assert not bootstrap.import_proof_is_current()
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "previous"

    bootstrap.recover_interrupted_replacement(_Log())  # the next run: a healthy-looking candidate must not win

    assert (env.venv / "keepsake.txt").exists() and not (env.venv / "candidate.txt").exists()
    assert not aside.exists()


@pytest.mark.parametrize("held", _HELD)
def test_restoring_never_deletes_a_candidate_holding_anything_under_engines(env, held):
    aside = _interrupted_both(env)
    _hold(env.venv, held)
    before_aside, before_venv = _tree(aside), _tree(env.venv)
    log = _Log()

    assert bootstrap._restore_venv(aside, log) is False

    assert "both were kept and nothing was deleted" in log.text
    assert _tree(aside) == before_aside and _tree(env.venv) == before_venv


def test_a_rollback_never_deletes_a_candidate_holding_an_engine(env, monkeypatch):
    """Something was put under the candidate's ``engines/`` while it was being proved, and the proof failed: the
    rollback deletes neither environment."""
    keepsake = _existing_venv(env)
    protected = _protected(env)
    new_engine: dict = {}

    def reconcile_installs_an_engine_then_fails(log):
        new_engine.update(_plant_engine(bootstrap.VENV_DIR, "new"))
        return False, "pip failed"

    _successful_repair_fakes(monkeypatch, reconcile=reconcile_installs_an_engine_then_fails)
    log = _Log()

    ok, message = bootstrap.repair_venv(log)

    aside = bootstrap._venv_aside_path()
    assert ok is False and "could not be put back either" in message
    assert "both were kept and nothing was deleted" in log.text
    assert (aside / keepsake.name).read_text(encoding="utf-8") == "previous"
    assert _tree(_engine_in(env.venv)) == new_engine and (env.venv / "candidate.txt").exists()
    assert _protected_after(env) == protected
    assert bootstrap.unfinished_replacement() is False


# --- 6. refused renames and deletes ---------------------------------------- #
def test_a_momentary_discard_refusal_is_retried_and_the_replaced_environment_still_goes(env, monkeypatch):
    """The bounded Windows retry also covers moving a superseded environment to its discard name."""
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    _windows_rename_retry(monkeypatch)
    clock = _controlled_time(monkeypatch)
    attempts = _refusing_rename_of(monkeypatch, aside.name, [_win_error(5)])

    bootstrap.recover_interrupted_replacement(_Log())

    assert len(attempts) == 2 and len(clock.sleeps) == 1
    assert not aside.exists() and not os.path.lexists(bootstrap._venv_discard_path())
    assert (env.venv / "candidate.txt").exists()


def test_a_discard_refusal_that_is_not_transient_is_not_retried_and_keeps_it_whole(env, monkeypatch):
    aside = _interrupted_both(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    _windows_rename_retry(monkeypatch)
    clock = _controlled_time(monkeypatch)
    attempts = _refusing_rename_of(monkeypatch, aside.name, _always(1392))  # ERROR_FILE_CORRUPT
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert len(attempts) == 1 and clock.sleeps == []
    assert "Could not delete the previous environment" in log.text
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "previous"  # whole, under its own name
    assert (env.venv / "candidate.txt").exists()


def test_a_backup_holding_the_only_copy_of_an_engine_is_never_deleted(env):
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    engine = _plant_engine(aside)
    txn = bootstrap.VenvReplacement(aside)
    _fake_interpreter(env)
    log = _Log()

    assert txn.commit(log) is False
    assert txn.retained == aside and txn.committed
    assert "Kept .venv.replaced" in log.text
    assert _tree(_engine_in(aside)) == engine
    assert bootstrap._discard_venv_aside(aside, _Log()) is False and _tree(_engine_in(aside)) == engine


def test_a_leftover_qwen3_engine_alone_in_a_backup_is_never_deleted(env):
    leftover = env.tmp / ".venv.discarded"
    engine = _plant_engine(leftover, engine=_LEFTOVER_QWEN3)
    log = _Log()
    bootstrap.recover_interrupted_replacement(log)
    assert _tree(_engine_in(leftover, _LEFTOVER_QWEN3)) == engine and "[!!]" in log.text


def test_an_unreadable_engines_folder_is_never_deleted_with_its_parent(env, monkeypatch):
    aside = bootstrap._venv_aside_path()
    aside.joinpath(*_ENGINE).mkdir(parents=True)
    real_scandir = os.scandir

    def refused(path):
        if Path(path).name == "engines":
            raise PermissionError(13, "Access is denied", str(path))
        return real_scandir(path)

    monkeypatch.setattr(venv_layout.os, "scandir", refused)
    assert bootstrap._discard_venv_aside(aside, _Log()) is False
    assert aside.joinpath(*_ENGINE).is_dir()


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_an_engines_junction_is_neither_followed_nor_moved_nor_deleted_through(env, monkeypatch):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "somebody-elses-folder"
    elsewhere.mkdir()
    (elsewhere / "precious.txt").write_text("keep", encoding="utf-8")
    aside = _interrupted_both(env)
    make_junction(aside / "engines", elsewhere)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert "both were left exactly as they are" in log.text
    assert venv_layout.is_link(aside / "engines") and not (env.venv / "engines").exists()
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "previous"
    assert [p.name for p in elsewhere.iterdir()] == ["precious.txt"]
    assert (elsewhere / "precious.txt").read_text(encoding="utf-8") == "keep"
    assert bootstrap.unfinished_replacement() is False


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_a_repair_of_an_environment_whose_engines_is_a_junction_is_refused_and_never_follows_it(env, monkeypatch):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "somebody-elses-folder"
    elsewhere.mkdir()
    (elsewhere / "precious.txt").write_text("keep", encoding="utf-8")
    keepsake = _existing_venv(env)
    make_junction(env.venv / "engines", elsewhere)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)

    ok, message = bootstrap.repair_venv(_Log())

    assert ok is False
    assert message.startswith(bootstrap.REPLACE_REFUSED) and bootstrap.HELD_ENGINES_DETAIL in message
    assert venv_layout.is_link(env.venv / "engines") and keepsake.read_text(encoding="utf-8") == "previous"
    assert [p.name for p in elsewhere.iterdir()] == ["precious.txt"]
    assert (elsewhere / "precious.txt").read_text(encoding="utf-8") == "keep"
    assert _no_aside_exists(env) and not os.path.lexists(bootstrap._venv_discard_path())


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
@pytest.mark.parametrize("link", ["discarded-is-a-junction", "its-engines-is-a-junction"])
def test_a_leftover_that_is_or_holds_a_link_is_never_deleted_or_followed(env, link):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "somebody-elses-folder"
    elsewhere.mkdir()
    (elsewhere / "precious.txt").write_text("keep", encoding="utf-8")
    leftover = bootstrap._venv_discard_path()
    linked = leftover if link == "discarded-is-a-junction" else leftover / "engines"
    make_junction(linked, elsewhere)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert "[!!] Kept .venv.discarded" in log.text
    assert venv_layout.is_link(linked)
    assert [p.name for p in elsewhere.iterdir()] == ["precious.txt"]
    assert (elsewhere / "precious.txt").read_text(encoding="utf-8") == "keep"


def test_a_uniquely_named_older_aside_holding_an_engine_is_never_touched(env, monkeypatch):
    """``_move_venv_aside`` never overwrites an aside; recovery only ever resolves the canonical one."""
    stranded = env.tmp / (bootstrap._venv_aside_path().name + "-1790000000")
    _seed_interpreter(stranded)
    engine = _plant_engine(stranded)
    _fake_interpreter(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())

    bootstrap.recover_interrupted_replacement(_Log())

    assert _tree(_engine_in(stranded)) == engine


# --- boundaries ------------------------------------------------------------ #
def test_the_app_environment_repair_can_never_reach_an_engine_installer():
    """A main repair must not be able to start a multi-gigabyte engine acquisition."""
    tree = ast.parse(Path(bootstrap.__file__).read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    # v0.8.2 Phase 5A: the engine registry (tts.engines, standard library only, test_engine_registry.py) names the
    # first-run choices; nothing else of tts -- no installer, no runtime -- may be reached from here.
    assert not any((name == "tts" or name.startswith("tts.")) and name not in ("tts.engines", "tts.engines.registry")
                   for name in imported), imported
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
        {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    # v0.9.0 P01-C: the Qwen3 installer and runtime named here before are gone; OmniVoice's are the remaining ones.
    for installer in ("omnivoice_setup", "install_environment", "install_model", "omnivoice_runtime"):
        assert installer not in names, installer


def test_every_delete_of_a_whole_environment_is_guarded_by_the_held_engine_check():
    """Every place that deletes a set-aside, replaced or discarded parent asks first -- whether it holds anything under
    ``engines/``, and (v0.9.0 P02-B) whether anything shows this app built it; the recreate deletes only its own
    candidate."""
    from source_probe import function

    def called(call) -> str:
        return call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")

    for name in ("_discard_venv_aside", "_restore_venv", "_finish_discarding"):
        node = function("shared/bootstrap.py", name)
        calls = [n for n in ast.walk(node) if isinstance(n, ast.Call)]
        held = [n.lineno for n in calls if called(n) == "holds_environments"]
        owned = [n.lineno for n in calls if called(n) == "ownership_problem"]
        deletes = [n.lineno for n in calls if called(n) in ("rmtree", "_delete_environment")]
        assert held and owned and deletes and max(min(held), min(owned)) < min(deletes), name


def test_the_retired_cross_version_migration_is_gone():
    """v0.9.0 P02-A: nothing moves an earlier version's engines -- not across a replacement, not out of the base. (Until
    then the carry, the Kokoro move out of the base and Chatterbox Turbo's before it were proved here.)"""
    from shared import kokoro_env

    for owner, name in ((bootstrap, "_carry_held_environments"), (bootstrap, "migrate_kokoro_out_of_base"),
                        (bootstrap, "_move_engines_out_of_base"), (bootstrap, "chatterbox_migration_due"),
                        (bootstrap, "migrate_chatterbox_out_of_base"), (kokoro_env, "base_carries_kokoro"),
                        (venv_layout, "NESTED_QWEN3")):
        assert not hasattr(owner, name), f"{owner.__name__}.{name}"


# --------------------------------------------------------------------------- #
# L. A repair around a running engine: the environment lease (v0.7.0 P04C Stage 1)
#
# v0.9.0 P01-C: moved from ``test_qwen3_lifecycle_locks.py`` onto the locks that remain. Before ANY change to the
# environment the bootstrap takes ``engine_lease.EnvironmentLease`` -- the ``setup.lock`` every install of this copy
# takes first, then OmniVoice's ``inference.lock`` and ``engine.lock`` -- and holds it through recovery, replacement,
# rollback, commit and cleanup. Busy, denied or unusable is an immediate refusal that changes nothing. The holders are
# real separate processes (``engine_test_support.held_by_another_process``) on this test's own copy (``env.tmp``).
# The Qwen3 worker's own claim (its ``engine.lock`` and set-aside refusal) left with that worker. The machine-wide GPU
# guard is not part of the lease, and the repair cannot reach it: it imports no engine runtime (the boundary above).
#
# v0.9.0 P02-A: a parent holding anything under ``engines/`` is never replaced (section K), but the lease comes first:
# such a parent with a busy or unusable lock is refused for the lock (``_nested_parent``). Wherever a repair is expected
# to succeed, the parent holds nothing there (``_plain_parent``).
# --------------------------------------------------------------------------- #
import time  # noqa: E402

from shared import engine_lease as el  # noqa: E402
from engine_test_support import (  # noqa: E402
    all_lease_locks_free, held_by_another_process, lease_free, omnivoice_lock_dir, setup_lock_dir,
)


def _wait_lease_free(root: Path, timeout_s: float = 10.0) -> dict[str, bool]:
    """``lease_free`` once a killed holder's locks are gone (Windows drops them as the process is torn down, a moment
    after its exit); a repair that came in during that moment would be refused (safely) and retried."""
    deadline = time.monotonic() + timeout_s
    while True:
        state = lease_free(root)
        if state == all_lease_locks_free(root) or time.monotonic() > deadline:
            return state
        time.sleep(0.05)


def _none_free(root: Path) -> dict[str, bool]:
    return {name: False for name in all_lease_locks_free(root)}


def _nested_parent(env, monkeypatch) -> tuple[Path, dict]:
    """A repairable parent holding OmniVoice's nested engine (an earlier version's), with everything a successful repair
    calls faked. Only ever used where the repair is refused for the lease before anything else is asked."""
    keepsake = _existing_venv(env)
    engine = _plant_engine(env.venv)
    _successful_repair_fakes(monkeypatch)
    return keepsake, engine


def _plain_parent(env, monkeypatch) -> Path:
    """A repairable parent holding nothing under ``engines/``, with everything a successful repair calls faked."""
    keepsake = _existing_venv(env)
    _successful_repair_fakes(monkeypatch)
    return keepsake


def _assert_nothing_changed(env, keepsake: Path, engine: dict) -> None:
    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert not (env.venv / "candidate.txt").exists()
    assert _tree(_engine_in(env.venv)) == engine
    assert not os.path.lexists(bootstrap._venv_aside_path())


def test_the_repair_takes_the_lease_of_the_copy_whose_environment_it_is(env):
    assert el.EnvironmentLease(bootstrap.VENV_DIR.parent).root == env.tmp
    assert setup_lock_dir(env.tmp) == env.tmp / "files" / "runtime-data" / "locks"  # v0.9.0 P01-E (qwen3 until then)
    assert omnivoice_lock_dir(env.tmp) == env.tmp / "files" / "runtime-data" / "omnivoice"


@pytest.mark.parametrize("mode, words", [
    ("omnivoice-worker", "voice engine is still running"),
    ("omnivoice-conversion", "conversion"),
    ("install", "being installed or repaired"),
])
def test_a_repair_refuses_while_an_engine_of_this_copy_is_in_use(env, monkeypatch, mode, words):
    keepsake, engine = _nested_parent(env, monkeypatch)
    recovered = []
    monkeypatch.setattr(bootstrap, "recover_interrupted_replacement",
                        lambda log, require_tk=True: recovered.append(1))
    log = _Log()
    with held_by_another_process(mode, env.tmp):
        ok, message = bootstrap.repair_venv(log, headless=True)
    assert ok is False and words in message and "Nothing was changed" in message
    assert "[!!]" in log.text
    assert recovered == []  # refused before recovery, too
    _assert_nothing_changed(env, keepsake, engine)
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


def test_a_second_repair_of_the_same_copy_refuses_while_one_runs(env, monkeypatch):
    keepsake, engine = _nested_parent(env, monkeypatch)
    with held_by_another_process("lease", env.tmp):
        ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is False and "being installed or repaired" in message
    _assert_nothing_changed(env, keepsake, engine)


@pytest.mark.parametrize("mode", ["omnivoice-worker", "install"])
def test_a_killed_holder_does_not_block_the_next_repair(env, monkeypatch, mode):
    keepsake = _plain_parent(env, monkeypatch)
    with held_by_another_process(mode, env.tmp, kill=True):
        ok, message = bootstrap.repair_venv(_Log(), headless=True)
        assert ok is False  # refused while it was alive
        assert keepsake.read_text(encoding="utf-8") == "previous" and _no_aside_exists(env)
    assert _wait_lease_free(env.tmp) == all_lease_locks_free(env.tmp)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is True and (env.venv / "candidate.txt").exists() and not keepsake.exists()


def test_a_repair_goes_ahead_once_the_holder_has_ended(env, monkeypatch):
    keepsake = _plain_parent(env, monkeypatch)
    with held_by_another_process("omnivoice-conversion", env.tmp):
        assert bootstrap.repair_venv(_Log(), headless=True)[0] is False
    assert keepsake.read_text(encoding="utf-8") == "previous" and _no_aside_exists(env)
    assert _wait_lease_free(env.tmp) == all_lease_locks_free(env.tmp)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is True and not keepsake.exists() and (env.venv / "candidate.txt").exists()


def test_first_run_setup_refuses_the_same_way_before_it_recovers_anything(env, monkeypatch):
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    engine = _plant_engine(aside)  # an interrupted repair left the engine in the set-aside parent
    searched = []
    monkeypatch.setattr(bootstrap, "find_suitable_python", lambda log, prefer_tk=True: searched.append(1))
    with held_by_another_process("omnivoice-worker", env.tmp):
        ok, message = bootstrap.run_setup(lambda i, m: None, _Log(), headless=True)
    assert ok is False and "voice engine is still running" in message
    assert searched == [] and not env.venv.exists()  # not restored, not rebuilt
    assert _tree(_engine_in(aside)) == engine


def test_an_interrupted_repair_holding_the_engine_is_recovered_only_under_the_lease(env, monkeypatch):
    """The aside holds the only copy of the engine and no parent exists: recovery would rename it; it must wait.

    v0.9.0 P02-A: once the lease is free, recovery puts the aside back whole, engine included, and the repair then
    refuses to replace the environment it restored (it holds something under ``engines/``)."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    engine = _plant_engine(aside)
    _successful_repair_fakes(monkeypatch)
    with held_by_another_process("omnivoice-conversion", env.tmp):
        ok, message = bootstrap.repair_venv(_Log(), headless=True)
        assert ok is False and not env.venv.exists() and _tree(_engine_in(aside)) == engine
    assert _wait_lease_free(env.tmp) == all_lease_locks_free(env.tmp)
    _never_rebuilt(monkeypatch)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)  # released: recovery, then the refusal
    assert ok is False and message.startswith(bootstrap.REPLACE_REFUSED)
    assert bootstrap.HELD_ENGINES_DETAIL in message
    assert (env.venv / "keepsake.txt").read_text(encoding="utf-8") == "previous" and not aside.exists()
    assert not (env.venv / "candidate.txt").exists() and _tree(_engine_in(env.venv)) == engine
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


def _deny_lock(monkeypatch, name: str) -> None:
    real_open = el.os.open

    def denying_open(path, *args, **kwargs):
        if Path(path).name == name:
            raise PermissionError(13, "Access is denied")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(el.os, "open", denying_open)


@pytest.mark.parametrize("name", [el.SETUP_LOCK, el.ENGINE_LOCK])
def test_a_denied_lock_refuses_the_repair_and_gives_back_what_it_took(env, monkeypatch, name):
    """All or none: a lock that cannot be checked is a refusal, and every lock taken before it is released."""
    keepsake, engine = _nested_parent(env, monkeypatch)
    with pytest.MonkeyPatch.context() as denied:
        _deny_lock(denied, name)
        log = _Log()
        ok, message = bootstrap.repair_venv(log, headless=True)
    assert ok is False and "could not check" in message and "Nothing was changed" in message
    assert "[!!]" in log.text
    _assert_nothing_changed(env, keepsake, engine)
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
@pytest.mark.parametrize("which", ["setup", "omnivoice"])
def test_a_linked_lock_folder_refuses_the_repair_and_nothing_is_created_behind_it(env, monkeypatch, which):
    from test_runtime_support import make_junction

    keepsake, engine = _nested_parent(env, monkeypatch)
    elsewhere = env.tmp / "somebody-elses-folder"
    elsewhere.mkdir()
    folder = setup_lock_dir(env.tmp) if which == "setup" else omnivoice_lock_dir(env.tmp)
    make_junction(folder, elsewhere)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is False and "link" in message and "Nothing was changed" in message
    _assert_nothing_changed(env, keepsake, engine)
    assert list(elsewhere.iterdir()) == []
    if which == "omnivoice":  # the install lock it had taken first was given back
        probe = el.FileLock(setup_lock_dir(env.tmp) / el.SETUP_LOCK)
        assert probe.acquire()
        probe.release()


def test_the_lease_is_held_for_the_whole_replacement_and_refuses_every_newcomer(env, monkeypatch):
    from tts import omnivoice_runtime as ov
    from tts import runtime_support, setup_support

    keepsake = _plain_parent(env, monkeypatch)
    monkeypatch.setattr(runtime_support, "repo_root", lambda: env.tmp)
    monkeypatch.setattr(ov, "MACHINE_GUARD_NAME", f"ACT-test-guard-{os.getpid()}-{env.tmp.name}")
    observed = {}

    def reconcile_mid_transaction(log):
        aside = bootstrap._venv_aside_path()
        observed["previous_in_aside"] = (aside / keepsake.name).is_file()
        observed["free"] = lease_free(env.tmp)
        with pytest.raises(ov.OmniVoiceUnavailable):  # an OmniVoice conversion of this copy cannot start
            with ov.inference_lease():
                pass
        with pytest.raises(setup_support.SetupError, match="already being installed or repaired"):
            setup_support.InstallLock().acquire()  # nor can an install
        return True, bootstrap.RECONCILE_OK

    monkeypatch.setattr(bootstrap, "reconcile_requirements", reconcile_mid_transaction)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)

    assert ok is True and observed["previous_in_aside"] is True
    assert observed["free"] == _none_free(env.tmp)
    assert not keepsake.exists() and (env.venv / "candidate.txt").exists()
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


def test_the_lease_is_held_through_a_rollback_too(env, monkeypatch):
    keepsake = _plain_parent(env, monkeypatch)
    during = {}
    real_restore = bootstrap._restore_venv

    def watched_restore(aside, log, **kwargs):
        during["free"] = lease_free(env.tmp)
        return real_restore(aside, log, **kwargs)

    monkeypatch.setattr(bootstrap, "_restore_venv", watched_restore)
    monkeypatch.setattr(bootstrap, "reconcile_requirements", lambda log: (False, bootstrap.RECONCILE_PIP_FAILED))
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is False and "put back" in message
    assert during["free"] == _none_free(env.tmp)
    assert keepsake.read_text(encoding="utf-8") == "previous" and not (env.venv / "candidate.txt").exists()
    assert _no_aside_exists(env)
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


def test_a_repair_that_crashes_mid_transaction_releases_the_lease(env, monkeypatch):
    _plain_parent(env, monkeypatch)

    def crash(log):
        raise RuntimeError("pip exploded")

    monkeypatch.setattr(bootstrap, "reconcile_requirements", crash)
    with pytest.raises(RuntimeError):
        bootstrap.repair_venv(_Log(), headless=True)
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)


def test_with_nothing_held_a_repair_still_takes_the_whole_lease_and_still_works(env, monkeypatch):
    """P04C Stage 2: an install holding ``setup.lock`` may be about to create an engine, so the lease does not depend on
    what the parent holds. v0.9.0 P01-C: the install lock, then OmniVoice's two -- no Qwen3 lock is taken or created."""
    keepsake = _existing_venv(env)
    _successful_repair_fakes(monkeypatch)
    taken: list[list[str]] = []
    real_take = el.Lease.take

    def spy(self):
        real_take(self)
        taken.append(list(self.taken))

    monkeypatch.setattr(el.Lease, "take", spy)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is True and not keepsake.exists() and (env.venv / "candidate.txt").exists()
    assert taken == [list(el.SETUP_ORDER), list(el.OMNIVOICE_ORDER)]
    assert sorted(p.name for p in setup_lock_dir(env.tmp).iterdir()) == [el.SETUP_LOCK]  # nothing else beside it
    omnivoice = omnivoice_lock_dir(env.tmp)
    assert sorted(p.name for p in omnivoice.iterdir()) == sorted(el.OMNIVOICE_ORDER)  # its two, and nothing else
    assert all(p.stat().st_size == 0 for folder in (setup_lock_dir(env.tmp), omnivoice) for p in folder.iterdir())
    assert lease_free(env.tmp) == all_lease_locks_free(env.tmp)  # and all given back


def test_the_lease_module_is_standard_library_only():
    """The bootstrap runs it on a base interpreter before any environment exists. (The Qwen3 worker's claim, checked
    here too before v0.9.0 P01-C, left with that worker.)"""
    tree = ast.parse((Path(bootstrap.SCRIPTS_DIR) / "shared" / "engine_lease.py").read_text(encoding="utf-8"))
    top = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            top.add((node.module or "").split(".")[0])
    top -= {"__future__", "shared"}
    assert top <= set(sys.stdlib_module_names), top - set(sys.stdlib_module_names)


# --------------------------------------------------------------------------- #
# M. A previous environment that could not all be deleted is never a clean success and never comes back
#
# v0.9.0 P01-C: moved unchanged from ``test_qwen3_lifecycle_locks.py`` (they never needed an engine).
# --------------------------------------------------------------------------- #
def _leaving_one_file(monkeypatch):
    """``shutil.rmtree`` as it behaves with a DLL still mapped: everything goes except one file. (v0.9.0 P02-B: the
    discard deletes the folder's contents one by one, ``pyvenv.cfg`` last, so the file stays behind in a folder of it.)"""
    real_rmtree = bootstrap.shutil.rmtree

    def partial(path, ignore_errors=False, **kwargs):
        path = Path(path)
        result = real_rmtree(path, ignore_errors=ignore_errors, **kwargs)
        if path.parent.name.startswith(".venv.discarded"):
            stuck = path.parent / "Lib" / "site-packages" / "mapped.dll"
            stuck.parent.mkdir(parents=True, exist_ok=True)
            stuck.write_bytes(b"still mapped")
        return result

    monkeypatch.setattr(bootstrap.shutil, "rmtree", partial)


def test_a_partly_deleted_previous_environment_is_reported_not_hidden(env, monkeypatch):
    _existing_venv(env)
    _successful_repair_fakes(monkeypatch)
    _leaving_one_file(monkeypatch)
    log = _Log()
    ok, message = bootstrap.repair_venv(log, headless=True)
    assert ok is True  # the environment itself was repaired and can launch
    assert "could not be deleted" in message and "removed the next time" in message
    assert "separately installed voice engine" not in message
    assert "[!!]" in log.text
    assert not os.path.lexists(bootstrap._venv_aside_path())  # never left under the name recovery restores
    assert (env.tmp / ".venv.discarded" / "Lib" / "site-packages" / "mapped.dll").exists()


def test_a_clean_discard_is_still_a_plain_success(env, monkeypatch):
    keepsake = _existing_venv(env)
    _successful_repair_fakes(monkeypatch)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is True and message == "The app's Python environment was repaired (Python 3.12)."
    assert not keepsake.exists() and not os.path.lexists(env.tmp / ".venv.discarded")


@pytest.mark.parametrize("parent_exists", [True, False])
def test_recovery_finishes_deleting_a_leftover_and_never_restores_it(env, monkeypatch, parent_exists):
    leftover = env.tmp / ".venv.discarded"
    _seed_interpreter(leftover)  # uv's pyvenv.cfg: what this app discards keeps it to the last (v0.9.0 P02-B)
    if parent_exists:
        keepsake = _existing_venv(env, marker="current")  # no import proof: an aside would have been put back
    bootstrap.recover_interrupted_replacement(_Log())
    assert not os.path.lexists(leftover)
    if parent_exists:
        assert keepsake.read_text(encoding="utf-8") == "current"
    else:
        assert not env.venv.exists()  # scrap is never promoted to the environment


def test_a_leftover_holding_an_engine_is_never_deleted(env):
    leftover = env.tmp / ".venv.discarded"
    engine = _plant_engine(leftover)
    log = _Log()
    bootstrap.recover_interrupted_replacement(log)
    assert _tree(_engine_in(leftover)) == engine and "[!!]" in log.text


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="an open handle only blocks a rename on Windows")
def test_a_real_open_handle_in_the_previous_environment_keeps_it_whole_and_is_reported(env, monkeypatch):
    """Not simulated: a handle a program still has open refuses the rename, so nothing of it is deleted at all."""
    _existing_venv(env)
    held = env.venv / "Lib" / "held.bin"
    held.parent.mkdir(parents=True)
    held.write_bytes(b"open in another program")
    _successful_repair_fakes(monkeypatch)
    real_commit = bootstrap.VenvReplacement.commit
    handles = []

    def commit_with_a_handle_open(self, log=None):
        handles.append(open(self.aside / "Lib" / "held.bin", "rb"))
        try:
            return real_commit(self, log)
        finally:
            handles[-1].close()

    monkeypatch.setattr(bootstrap.VenvReplacement, "commit", commit_with_a_handle_open)
    ok, message = bootstrap.repair_venv(_Log(), headless=True)
    assert ok is True and "could not be deleted" in message
    aside = bootstrap._venv_aside_path()
    assert (aside / "keepsake.txt").read_text(encoding="utf-8") == "previous"  # whole, not half-deleted
    assert (aside / "Lib" / "held.bin").exists()


# --------------------------------------------------------------------------- #
# N. v0.9.0 P02-B: a folder at .venv nothing shows this app built is never run, replaced, restored over or deleted
#
# The P02-A review's finding: ``environment_unowned`` called a ``.venv`` with no readable ``pyvenv.cfg`` "no evidence
# either way", so ``replacement_refusal`` let a repair (or first-run setup) set an arbitrary folder aside and delete it
# once its replacement was proved, and the health check ran whatever ``python.exe`` it held to judge it. Ownership is
# now positive evidence only: uv's own ``uv =`` line in a readable ``pyvenv.cfg`` of a folder that is no link (or an
# empty folder, which holds nothing to lose). Everything here is synthetic, in ``tmp_path``, with sentinel contents.
# --------------------------------------------------------------------------- #
_SENTINEL = b"the owner's file, not the app's"


def _unknown_folder(root: Path, kind: str) -> None:
    """Something at ``root`` that this app cannot show it built, with a sentinel file in it."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "sentinel.bin").write_bytes(_SENTINEL)
    if kind == "no-cfg-with-interpreter":  # a python.exe and no pyvenv.cfg: anyone's
        interpreter = root / bootstrap.venv_python().relative_to(bootstrap.VENV_DIR)
        interpreter.parent.mkdir(parents=True, exist_ok=True)
        interpreter.write_bytes(b"somebody's program")
    elif kind == "unreadable-cfg":  # pyvenv.cfg cannot be read (here: a folder of that name)
        (root / "pyvenv.cfg").mkdir()
        (root / "pyvenv.cfg" / "inside.bin").write_bytes(_SENTINEL)
    elif kind != "no-cfg":
        raise AssertionError(kind)


_UNKNOWN = ["no-cfg", "no-cfg-with-interpreter", "unreadable-cfg"]


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_an_unknown_folder_at_venv_is_unproven_and_never_run_to_find_out(env, monkeypatch, kind):
    _unknown_folder(env.venv, kind)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))
    monkeypatch.setattr(bootstrap, "_child_run", lambda *a, **k: pytest.fail("a process was started"))

    health = bootstrap.assess_venv_health()

    assert (health.state, health.reason) == (bootstrap.VENV_REPAIRABLE, bootstrap.UNOWNED_ENVIRONMENT)
    assert health.detail == bootstrap.UNPROVEN_ENVIRONMENT_DETAIL and not health.can_launch
    assert bootstrap.environment_unowned() is True
    assert bootstrap.replacement_refusal() == bootstrap.UNPROVEN_ENVIRONMENT_DETAIL


def test_an_environment_another_tool_built_is_judged_before_its_interpreter_runs(env, monkeypatch):
    """A ``pyvenv.cfg`` without uv's line (pip or ``venv`` built it): unowned, and its interpreter is never run."""
    _existing_venv(env)
    (env.venv / "pyvenv.cfg").write_text("home = C:/elsewhere\nversion = 3.12.1\n", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))

    health = bootstrap.assess_venv_health()

    assert (health.reason, health.detail) == (bootstrap.UNOWNED_ENVIRONMENT, bootstrap.UNOWNED_ENVIRONMENT_DETAIL)


def test_an_empty_folder_at_venv_holds_nothing_to_lose_and_is_still_replaced(env):
    """A creation stopped before uv wrote anything leaves an empty folder: no evidence is needed to replace nothing."""
    env.venv.mkdir()
    assert bootstrap.ownership_problem() == "" and bootstrap.replacement_refusal() == ""
    assert bootstrap.assess_venv_health().state == bootstrap.VENV_ABSENT


def test_this_app_s_own_environment_is_still_owned(env):
    _existing_venv(env)
    assert bootstrap.ownership_problem() == "" and bootstrap.environment_unowned() is False


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_a_repair_never_sets_aside_or_deletes_an_unknown_folder(env, monkeypatch, kind):
    _unknown_folder(env.venv, kind)
    before = _tree(env.venv)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)
    log = _Log()

    ok, message = bootstrap.repair_venv(log, headless=True)

    assert ok is False and message == f"{bootstrap.REPLACE_REFUSED} {bootstrap.UNPROVEN_ENVIRONMENT_DETAIL}"
    assert "delete the .venv folder yourself" in message
    assert _tree(env.venv) == before and (env.venv / "sentinel.bin").read_bytes() == _SENTINEL
    assert _no_aside_exists(env) and not os.path.lexists(bootstrap._venv_discard_path())


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_first_run_setup_never_sets_aside_or_deletes_an_unknown_folder(env, monkeypatch, kind):
    _unknown_folder(env.venv, kind)
    before = _tree(env.venv)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))
    _never_rebuilt(monkeypatch)
    log = _Log()

    assert bootstrap._create_validated_venv(["py", "-3.12"], log, True) is False

    assert f"[!!] {bootstrap.REPLACE_REFUSED} {bootstrap.UNPROVEN_ENVIRONMENT_DETAIL}" in log.text
    assert _tree(env.venv) == before
    assert _no_aside_exists(env) and not os.path.lexists(bootstrap._venv_discard_path())


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_a_venv_that_is_a_junction_is_unproven_never_followed_or_replaced(env, monkeypatch):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "elsewhere"
    _seed_interpreter(elsewhere)  # even a real uv environment behind it: reached through a link, never trusted
    (elsewhere / "sentinel.bin").write_bytes(_SENTINEL)
    make_junction(env.venv, elsewhere)
    before = _tree(elsewhere)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)

    assert bootstrap.ownership_problem() == bootstrap.UNPROVEN_ENVIRONMENT_DETAIL
    ok, message = bootstrap.repair_venv(_Log(), headless=True)

    assert ok is False and bootstrap.UNPROVEN_ENVIRONMENT_DETAIL in message
    assert venv_layout.is_link(env.venv) and _tree(elsewhere) == before


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_recovery_never_deletes_an_unknown_folder_to_put_the_previous_environment_back(env, monkeypatch, kind):
    """An interrupted repair's aside, and at ``.venv`` something nothing shows this app built: both kept as they are."""
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    _unknown_folder(env.venv, kind)
    before, kept = _tree(env.venv), _tree(aside)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert _tree(env.venv) == before and _tree(aside) == kept
    assert "[!!]" in log.text


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_recovery_never_discards_an_unknown_aside_even_behind_a_proved_environment(env, monkeypatch, kind):
    aside = bootstrap._venv_aside_path()
    _unknown_folder(aside, kind)
    _fake_interpreter(env)
    bootstrap.record_import_proof("3.12.10")
    monkeypatch.setattr(bootstrap, "import_proof_is_current", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: _probe())
    kept = _tree(aside)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert _tree(aside) == kept and (aside / "sentinel.bin").read_bytes() == _SENTINEL
    assert not os.path.lexists(bootstrap._venv_discard_path())
    assert "[!!]" in log.text


@pytest.mark.parametrize("kind", _UNKNOWN)
def test_an_unknown_leftover_under_the_discard_name_is_never_deleted(env, kind):
    """The name ``.venv.discarded`` is not proof: only uv's ``pyvenv.cfg`` line (or an empty folder) is."""
    leftover = bootstrap._venv_discard_path()
    _unknown_folder(leftover, kind)
    kept = _tree(leftover)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert _tree(leftover) == kept and "[!!]" in log.text


def test_a_deletion_cut_short_still_shows_uv_built_it_so_it_is_finished_later(env, monkeypatch):
    """``pyvenv.cfg`` goes last: what a held file leaves behind keeps uv's line, so recovery may finish it off."""
    _existing_venv(env)
    stuck = env.venv / "Lib" / "site-packages" / "mapped.dll"
    stuck.parent.mkdir(parents=True)
    stuck.write_bytes(b"still mapped")
    _successful_repair_fakes(monkeypatch)
    real_unlink = os.unlink

    def held(path, *args, **kwargs):
        if Path(path).name == "mapped.dll":
            raise PermissionError(13, "Access is denied", str(path))
        return real_unlink(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(bootstrap.shutil.os, "unlink", held)
        ok, message = bootstrap.repair_venv(_Log(), headless=True)
    leftover = bootstrap._venv_discard_path()
    assert ok is True and "could not be deleted" in message
    assert (leftover / "Lib" / "site-packages" / "mapped.dll").exists()
    assert bootstrap.uv_runner.built_by_uv(leftover), "the leftover no longer shows that uv built it"

    bootstrap.recover_interrupted_replacement(_Log())  # the file is no longer held
    assert not os.path.lexists(leftover)


def test_a_rollback_still_removes_a_candidate_this_repair_made_before_uv_wrote_its_cfg(env, monkeypatch):
    """Inside one transaction the candidate is provably this repair's own (the previous environment was set aside
    under the lease, then the candidate was made), so a creation that failed half-way is rolled back as before."""
    keepsake = _existing_venv(env)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)  # the previous one cannot run: it is replaced

    def half_made(argv, log):
        (bootstrap.VENV_DIR / "Scripts").mkdir(parents=True)
        (bootstrap.VENV_DIR / "Scripts" / "python.exe").write_bytes(b"half")
        return False  # uv stopped before it wrote pyvenv.cfg

    monkeypatch.setattr(bootstrap, "create_venv", half_made)

    assert bootstrap._create_validated_venv(["py", "-3.12"], _Log(), True) is False

    assert keepsake.read_text(encoding="utf-8") == "previous"
    assert not (env.venv / "Scripts" / "python.exe").read_bytes() == b"half"
    assert _no_aside_exists(env)



# --------------------------------------------------------------------------- #
# O. v0.9.0 P02-B-R1: uv's line in pyvenv.cfg is uv's provenance, not this app's ownership
#
# The P02-B review's finding: ``built_by_uv`` accepted any ``pyvenv.cfg`` line whose key is ``uv`` -- a uv environment
# built by someone else, another copy's, or a folder holding a copied or malformed marker passed the checks that let a
# repair, first-run setup or recovery set it aside and delete it, and an aside was restored by its name alone. This
# app's own environment is one this copy's pinned uv built on this copy's managed Python: exactly one ``uv`` line with
# the pinned version and exactly one ``home`` line naming that interpreter, in a folder (and file) that is no link.
# --------------------------------------------------------------------------- #
_NOT_OURS = ["foreign-uv", "another-copy", "uv-without-version", "other-uv-version", "marker-only", "two-homes"]


def _uv_but_not_ours(root: Path, kind: str, tmp: Path) -> None:
    """A uv-style environment at ``root`` that this copy did not build, with a sentinel and an interpreter file."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "sentinel.bin").write_bytes(_SENTINEL)
    interpreter = root / bootstrap.venv_python().relative_to(bootstrap.VENV_DIR)
    interpreter.parent.mkdir(parents=True, exist_ok=True)
    interpreter.write_bytes(b"somebody's program")
    ours = bootstrap.uv_runner.managed_venv_home(bootstrap.REPO_ROOT)
    pinned = bootstrap.uv_runner.UV_VERSION
    other_copy = tmp / "Another-Copy" / Path(ours).relative_to(bootstrap.REPO_ROOT)
    lines = {
        "foreign-uv": [f"home = {tmp / 'someone-else' / 'python'}", "implementation = CPython", f"uv = {pinned}",
                       "version_info = 3.12.15", "include-system-site-packages = false"],
        "another-copy": [f"home = {other_copy}", "implementation = CPython", f"uv = {pinned}"],
        "uv-without-version": [f"home = {ours}", "uv ="],
        "other-uv-version": [f"home = {ours}", "uv = 0.4.0"],
        "marker-only": [f"uv = {pinned}"],
        "two-homes": [f"home = {tmp / 'elsewhere'}", f"home = {ours}", f"uv = {pinned}"],
    }[kind]
    (root / "pyvenv.cfg").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.parametrize("kind", _NOT_OURS)
def test_uv_provenance_alone_is_not_this_app_s_ownership(env, monkeypatch, kind):
    _uv_but_not_ours(env.venv, kind, env.tmp)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))
    monkeypatch.setattr(bootstrap, "_child_run", lambda *a, **k: pytest.fail("a process was started"))

    health = bootstrap.assess_venv_health()

    assert (health.reason, health.can_launch) == (bootstrap.UNOWNED_ENVIRONMENT, False)
    assert health.detail == bootstrap.ownership_problem() != ""
    assert bootstrap.replacement_refusal() == health.detail
    assert bootstrap.in_place_sync_problem() != "", "uv must never sync (and so maybe recreate) it in place"


@pytest.mark.parametrize("kind", _NOT_OURS)
def test_a_repair_never_replaces_a_uv_environment_this_copy_did_not_build(env, monkeypatch, kind):
    _uv_but_not_ours(env.venv, kind, env.tmp)
    before = _tree(env.venv)
    _successful_repair_fakes(monkeypatch)
    _never_rebuilt(monkeypatch)

    ok, message = bootstrap.repair_venv(_Log(), headless=True)

    assert ok is False and message.startswith(bootstrap.REPLACE_REFUSED)
    assert "delete the .venv folder yourself" in message
    assert _tree(env.venv) == before and _no_aside_exists(env)
    assert not os.path.lexists(bootstrap._venv_discard_path())


@pytest.mark.parametrize("kind", _NOT_OURS)
def test_first_run_setup_never_replaces_a_uv_environment_this_copy_did_not_build(env, monkeypatch, kind):
    _uv_but_not_ours(env.venv, kind, env.tmp)
    before = _tree(env.venv)
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))
    _never_rebuilt(monkeypatch)
    log = _Log()

    assert bootstrap._create_validated_venv(["py", "-3.12"], log, True) is False

    assert f"[!!] {bootstrap.REPLACE_REFUSED}" in log.text
    assert _tree(env.venv) == before and _no_aside_exists(env)


def test_this_copy_s_own_environment_and_a_half_deleted_one_are_still_owned(env):
    _existing_venv(env)
    assert bootstrap.ownership_problem() == "" and bootstrap.in_place_sync_problem() == ""
    leftover = bootstrap._venv_discard_path()
    leftover.mkdir()
    _uv_pyvenv_cfg(leftover)  # what _delete_environment leaves last: pyvenv.cfg alone
    assert bootstrap.ownership_problem(leftover) == ""


def _unknown_aside(env, kind: str) -> Path:
    aside = bootstrap._venv_aside_path()
    if kind in _NOT_OURS:
        _uv_but_not_ours(aside, kind, env.tmp)
    else:
        _unknown_folder(aside, kind)
    return aside


@pytest.mark.parametrize("kind", _UNKNOWN + _NOT_OURS)
def test_recovery_never_restores_an_aside_this_app_cannot_show_it_made(env, kind):
    """With no environment at all, an interrupted repair's aside goes back -- but only one this app's own."""
    aside = _unknown_aside(env, kind)
    kept = _tree(aside)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert not os.path.lexists(env.venv), "an unknown folder was moved into .venv by its name"
    assert _tree(aside) == kept and (aside / "sentinel.bin").read_bytes() == _SENTINEL
    assert "[!!]" in log.text


@pytest.mark.parametrize("kind", _UNKNOWN + _NOT_OURS)
def test_recovery_never_deletes_this_app_s_environment_to_restore_an_unknown_aside(env, monkeypatch, kind):
    """The candidate is this app's own but unproved; the aside is not: neither is deleted, renamed or run."""
    aside = _unknown_aside(env, kind)
    keepsake = _existing_venv(env, marker="candidate")
    monkeypatch.setattr(bootstrap, "import_proof_is_current", lambda: False)
    kept, candidate = _tree(aside), _tree(env.venv)
    log = _Log()

    bootstrap.recover_interrupted_replacement(log)

    assert _tree(env.venv) == candidate and keepsake.read_text(encoding="utf-8") == "candidate"
    assert _tree(aside) == kept and "[!!]" in log.text


def test_a_genuine_interrupted_repair_is_still_put_back_and_says_so(env):
    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    log = _Log()

    finished = bootstrap.recover_interrupted_replacement(log)

    assert (env.venv / "keepsake.txt").read_text(encoding="utf-8") == "previous" and not aside.exists()
    assert finished, "recovery reports what it completed"


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_a_rollback_never_deletes_through_a_candidate_that_became_a_link(env, monkeypatch):
    """``candidate_is_ours`` vouches for what the transaction made, never for a link found at its place."""
    from test_runtime_support import make_junction

    aside = bootstrap._venv_aside_path()
    _seed_interpreter(aside)
    elsewhere = env.tmp / "elsewhere"
    _seed_interpreter(elsewhere)
    (elsewhere / "sentinel.bin").write_bytes(_SENTINEL)
    make_junction(env.venv, elsewhere)
    before, kept = _tree(elsewhere), _tree(aside)
    real_delete = bootstrap._delete_environment

    def never_the_link(path):
        assert Path(path) != env.venv, "the link at .venv was handed to deletion"
        return real_delete(path)

    monkeypatch.setattr(bootstrap, "_delete_environment", never_the_link)

    assert bootstrap.VenvReplacement(aside).rollback(_Log()) is False

    assert _tree(elsewhere) == before and _tree(aside) == kept and venv_layout.is_link(env.venv)


@pytest.mark.parametrize("kind", ["no-cfg", "foreign-uv", "marker-only"])
def test_a_rollback_never_moves_an_aside_this_app_cannot_show_it_made_into_venv(env, kind):
    """``candidate_is_ours`` vouches for the candidate only; the aside being restored must still be this app's own."""
    aside = _unknown_aside(env, kind)
    kept = _tree(aside)

    assert bootstrap.VenvReplacement(aside).rollback(_Log()) is False

    assert not os.path.lexists(env.venv) and _tree(aside) == kept


@pytest.mark.parametrize("kind", ["no-cfg", "foreign-uv"])
def test_an_unknown_aside_never_has_the_app_s_environment_run_or_judged_for_it(env, monkeypatch, kind):
    """An aside nothing shows this app set aside decides nothing: the candidate is neither probed, discarded for it,
    nor kept because of it -- recovery leaves both and the normal health check takes over."""
    aside = _unknown_aside(env, kind)
    _existing_venv(env, marker="candidate")
    monkeypatch.setattr(bootstrap, "import_proof_is_current", lambda: True)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("the candidate was run for an unknown aside"))
    kept, candidate = _tree(aside), _tree(env.venv)

    assert bootstrap.recover_interrupted_replacement(_Log()) == ""

    assert _tree(aside) == kept and _tree(env.venv) == candidate


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_an_aside_that_is_a_link_is_never_restored_and_never_followed(env):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "elsewhere"
    _seed_interpreter(elsewhere)  # even this app's own environment, reached through a link
    (elsewhere / "sentinel.bin").write_bytes(_SENTINEL)
    aside = bootstrap._venv_aside_path()
    make_junction(aside, elsewhere)
    before = _tree(elsewhere)

    bootstrap.recover_interrupted_replacement(_Log())

    assert not os.path.lexists(env.venv) and venv_layout.is_link(aside) and _tree(elsewhere) == before


@pytest.mark.skipif(not bootstrap.IS_WINDOWS, reason="junctions are a Windows mechanism")
def test_deleting_an_environment_never_goes_through_a_link(env):
    from test_runtime_support import make_junction

    elsewhere = env.tmp / "elsewhere"
    _seed_interpreter(elsewhere)
    (elsewhere / "sentinel.bin").write_bytes(_SENTINEL)
    link = env.tmp / "linked-environment"
    make_junction(link, elsewhere)
    before = _tree(elsewhere)

    bootstrap._delete_environment(link)

    assert _tree(elsewhere) == before


def test_a_declined_repair_never_claims_nothing_changed_after_recovery_finished_earlier_work(env, monkeypatch):
    """Recovery completes an earlier, already-agreed repair before the new download question; a No must say so."""
    _existing_venv(env)
    leftover = bootstrap._venv_discard_path()
    _seed_interpreter(leftover)  # what an earlier repair's interrupted discard left
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)  # the environment cannot run: it needs a rebuild
    monkeypatch.setattr(bootstrap, "_ask_download_consent", lambda *a, **k: False)
    _never_rebuilt(monkeypatch)

    ok, message = bootstrap.repair_venv(_Log(), headless=True)

    assert ok is False and not os.path.lexists(leftover)
    assert "Nothing was changed" not in message and "Nothing was downloaded" in message
    assert "earlier repair" in message


def test_a_declined_repair_with_nothing_to_finish_still_says_nothing_was_changed(env, monkeypatch):
    _existing_venv(env)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: None)
    monkeypatch.setattr(bootstrap, "_ask_download_consent", lambda *a, **k: False)
    _never_rebuilt(monkeypatch)

    assert bootstrap.repair_venv(_Log(), headless=True) == (False, bootstrap.DOWNLOAD_DECLINED)
