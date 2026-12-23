"""PRE-PLAN-6 Phase 5 — a normal launch repairs what is broken, then launches.

**What was wrong.** Phases 1-4 built the pieces: an environment assessment that
can tell working from wrecked, a requirements/import contract that repairs in
place, a hash-verified repo-local FFmpeg build, and a runtime that refuses to
execute anything unproved. None of it was reachable from the thing people
actually do, which is double-click the launcher.

``--launch-only`` detected a missing FFmpeg, opened a modal saying the audio
tools were unavailable, and launched anyway (**C1**). The only provisioning
route lived behind ``run_setup``, which an existing installation never reaches.
The advice the app could offer therefore amounted to running the same launcher
again — the same non-repairing path, with the same result (**M3**). On macOS the
first-run ``.command`` knew how to ask Homebrew, but an existing ``.venv`` went
straight to ``--launch-only`` and could not (**M4**). And the WinGet FFmpeg call
never said which scope it wanted, so the answer depended on a package default
on machines where a machine-wide install prompts for a password nobody has
(**M5**).

**The contract now.** ASSESS → REPAIR → PROVE → PIN → LAUNCH, entered
identically by ``--launch-only`` and by a bare ``bootstrap.py`` that finds a
usable environment. Only the broken component does work. An installer's exit
code never means "ready" — ``ffmpeg_health`` alone decides that. And a
recoverable failure never holds the process in front of a person who is not
there: the GUI starts first, and at most one truthful notice follows it.

Everything here is mocked, staged or ``tmp_path``-contained. Nothing installs a
package, downloads an archive, touches the real ``.venv`` or writes real state —
see the ``_no_real_provisioning`` guard in ``conftest.py``.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

from act.runtime.bootstrap import (
    common, processes, dialogs, base_env, optional_engines, ffmpeg_repair, repair, launch as bootstrap_launch
)
from act.media.ffmpeg import health as ffmpeg_health, portable as ffmpeg_portable, utils as ffmpeg_utils
from source_probe import RETAINED_SCRIPT_SOURCES, application_python_files, pre_move_id, retained_source_id
import shutil
import source_probe  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
UNIVERSAL = REPO_ROOT / "src"
BOOTSTRAP_SRC = source_probe.bootstrap_source()
EXE = ffmpeg_health.EXE


class Log:
    """A SetupLog stand-in that keeps every line and writes nothing."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.path = "<sandbox>"

    def line(self, text: str = "") -> None:
        self.lines.append(text)

    def close(self) -> None:
        pass

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def install(directory: Path) -> Path:
    """A coherent ffmpeg + ffprobe pair on disk. Executes nothing."""
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        (directory / f"{name}{EXE}").write_text("binary", encoding="utf-8")
    return directory


def completed(returncode: int = 0, stdout: str = "", stderr: str = ""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    """Every FFmpeg state path inside ``tmp_path``, and nothing on PATH.

    Redirected *before* the first write, per the phase's isolation rule: the
    real ``ffmpeg-state.json``, ``files/bin`` and PATH are the preserved
    HOME-PC reproduction condition and Phase 7 needs them exactly as they are.
    """
    resources = tmp_path / "runtime-data"
    resources.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", tmp_path / "bin")
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [])
    monkeypatch.setenv("PATH", "")
    # These rows hold the PATH-discovery contract (Windows and Linux) on whatever machine runs them. A Mac looks only
    # in the app's own folders (v0.8.x P1A, D3); the ``macos`` fixture below simulates that.
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)
    ffmpeg_utils.refresh()
    yield tmp_path
    ffmpeg_utils.refresh()


@pytest.fixture
def proves_everything(monkeypatch):
    """Every pair that is asked to run, runs. Executes nothing."""
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=True, version_text="ffmpeg version 9.0.1"))


@pytest.fixture
def proves_nothing(monkeypatch):
    """Nothing this machine has will run — the blocked-binary shape."""
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="refused by policy", failed="ffmpeg"))


@pytest.fixture
def windows(monkeypatch):
    monkeypatch.setattr(common, "IS_WINDOWS", True)
    monkeypatch.setattr(common, "IS_MAC", False)
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)


@pytest.fixture
def macos(monkeypatch):
    monkeypatch.setattr(common, "IS_WINDOWS", False)
    monkeypatch.setattr(common, "IS_MAC", True)
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", True)


@pytest.fixture
def mac_own_build(monkeypatch, sandbox):
    """The app's own build on a Mac (v0.8.x P1A, D3): it lands in files/bin and is pinned there, as
    ``ffmpeg_portable.acquire_macos`` does once a build is adopted. Records each acquisition."""
    final = sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin"
    acquired: list = []

    def acquire(log):
        acquired.append(1)
        install(final)
        return ffmpeg_health.adopt_pair(ffmpeg_health.pair_in(final), log).pinned

    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", acquire)
    return acquired, final


@pytest.fixture
def tools(monkeypatch):
    """Control which package managers this machine appears to have."""
    present: set[str] = set()

    def which(name):
        return f"/usr/bin/{name}" if name in present else None

    monkeypatch.setattr(shutil, "which", which)
    return present


class Recorder(list):
    """The argv of every command that would have run. ``returncode`` is theirs."""

    returncode = 0


@pytest.fixture
def commands(monkeypatch):
    """Capture the argv of every package-manager call, running none of them."""
    calls = Recorder()

    def _run(cmd, **kwargs):
        calls.append(list(cmd))
        return completed(calls.returncode)

    monkeypatch.setattr(processes, "_run", _run)
    return calls


@pytest.fixture
def own_build(monkeypatch, sandbox):
    """The app's own pinned build (v0.7.0: the only Windows install route): it lands in files/bin and is pinned there,
    exactly as ``ffmpeg_portable.acquire`` does. Records each acquisition."""
    final = sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin"
    acquired: list = []

    def acquire(log):
        acquired.append(1)
        install(final)
        ffmpeg_health.adopt_pair(ffmpeg_health.pair_in(final), log)
        return True

    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows", acquire)
    return acquired, final


@pytest.fixture
def installs_when_run(commands, monkeypatch, sandbox):
    """A package manager that only delivers once its command has run.

    The realistic shape, and the one that makes these tests mean anything: if
    the installed files were already on disk before the repair started, step A
    would find them and the installer would never be reached — so a test that
    pre-creates them proves nothing about the install route.
    """
    package = sandbox / "package-manager-install"
    delivered: list[Path] = []
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs",
                        lambda: list(delivered))
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: list(delivered))
    recording_run = processes._run

    def _run(cmd, **kwargs):
        result = recording_run(cmd, **kwargs)
        if result.returncode == 0:
            install(package)
            delivered.append(package)
        return result

    monkeypatch.setattr(processes, "_run", _run)
    return package


# --------------------------------------------------------------------------- #
#  Call-graph helpers (AST — never substrings)
# --------------------------------------------------------------------------- #
_TREE = ast.parse(BOOTSTRAP_SRC)
_FUNCTIONS = {n.name: n for n in ast.walk(_TREE)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _called_names(fn) -> set[str]:
    names = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def _callee(call: ast.Call) -> str:
    """A call's name: ``f()`` and ``module.f()`` alike (the bootstrap's modules call each other as ``module.f``)."""
    return call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")


def reaches(entry: str, target: str) -> bool:
    """Whether ``target`` is reachable from ``entry`` in bootstrap's call graph."""
    seen: set[str] = set()

    def walk(name: str) -> bool:
        if name in seen:
            return False
        seen.add(name)
        fn = _FUNCTIONS.get(name)
        if fn is None:
            return False
        called = _called_names(fn)
        if target in called:
            return True
        return any(walk(other) for other in called)

    return walk(entry)


# =========================================================================== #
# A. One steady-state launch orchestration
# =========================================================================== #
def test_both_launch_entry_points_use_the_same_orchestration():
    """``--launch-only`` and a bare bootstrap must not drift apart.

    They are the same launch as far as a person is concerned — one comes from
    the ``.bat``/``.command``, the other from running bootstrap directly — and
    two implementations would mean the fast path could keep a defect the other
    had fixed. Asserted over ``main``'s own branches rather than by reading the
    file, so a second helper wired into one branch fails this.
    """
    main = _FUNCTIONS["main"]
    launch_calls = [n for n in ast.walk(main)
                    if isinstance(n, ast.Call)
                    and _callee(n).startswith("_launch")]
    assert launch_calls, "main() no longer calls a launch orchestration"
    assert {_callee(n) for n in launch_calls} == {"_launch_with_kokoro_healthcheck"}
    assert len(launch_calls) == 2, "the two existing-installation paths"


def test_the_post_repair_handoff_returns_to_the_same_orchestration():
    """After a venv repair, the Phase-2 no-second-handoff guard still applies."""
    fn = _FUNCTIONS["_repair_and_launch"]
    calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)
             and _callee(n) == "_launch_with_kokoro_healthcheck"]
    # After a repair, and (v0.7.0 D3) after a failed repair of an environment that still runs: never another handoff.
    assert len(calls) == 2
    for call in calls:
        keywords = {kw.arg: kw.value for kw in call.keywords}
        assert "allow_repair_handoff" in keywords
        assert keywords["allow_repair_handoff"].value is False


def test_the_normal_launch_now_reaches_provisioning():
    """C1, structurally. Phase 3 sealed this deliberately; Phase 5 opens it."""
    assert reaches("_launch_with_kokoro_healthcheck", "repair_ffmpeg")
    assert reaches("_launch_with_kokoro_healthcheck", "_install_ffmpeg")
    assert reaches("_launch_with_kokoro_healthcheck",
                   "_download_portable_ffmpeg_windows")


def test_the_classification_and_venv_repair_paths_still_do_not_provision():
    """``--venv-check`` answers a question; ``repair_venv`` repairs Python.

    Neither is allowed to acquire FFmpeg. ``--venv-check`` runs on the Windows
    launcher's critical path before anything is shown, and a venv repair that
    quietly downloaded 251 MB would be the opposite of minimum scope.
    """
    for entry in ("_venv_check", "repair_venv"):
        for target in ("acquire", "_download_portable_ffmpeg_windows",
                       "_install_ffmpeg", "repair_ffmpeg", "ensure_ffmpeg"):
            assert not reaches(entry, target), f"{entry} can reach {target}"


def test_setup_and_launch_share_one_ffmpeg_implementation():
    """One answer to "what happens when FFmpeg is missing?", not two."""
    assert reaches("run_setup", "repair_ffmpeg")
    assert reaches("ensure_ffmpeg_ready_for_launch", "repair_ffmpeg")
    assert BOOTSTRAP_SRC.count("def repair_ffmpeg(") == 1


# =========================================================================== #
# B. Windows FFmpeg route matrix
# =========================================================================== #
def test_a_healthy_active_pair_installs_nothing(
        sandbox, windows, tools, commands, proves_everything, monkeypatch):
    """Row 1. The steady state, and the one that must stay cheap."""
    tools.add("winget")
    directory = install(sandbox / "pinned")
    monkeypatch.setenv("PATH", str(directory))
    assert ffmpeg_health.establish() is not None
    monkeypatch.setenv("PATH", "")

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert result.routes == (ffmpeg_repair.FFMPEG_ROUTE_EXISTING,)
    assert commands == [], "a working machine was needlessly reinstalled"


def test_a_discovered_but_unpinned_pair_is_proved_rather_than_reinstalled(
        sandbox, windows, tools, commands, proves_everything, monkeypatch):
    """Row 2. Coherent and runnable, just never recorded — pin it, do not buy one."""
    tools.add("winget")
    directory = install(sandbox / "found")
    monkeypatch.setenv("PATH", str(directory))
    assert ffmpeg_health.pinned_pair() is None

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert commands == []
    assert ffmpeg_health.pinned_pair().directory == directory


def test_winget_present_is_never_used_the_apps_own_build_completes_the_repair(
        sandbox, windows, tools, commands, own_build, proves_everything):
    """Row 3, v0.7.0 portable layout. Even with WinGet on the machine nothing is installed on the computer: the app's
    own pinned build, inside its folder, is the route and its pin is the one used."""
    tools.add("winget")
    acquired, final = own_build

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert result.routes == (ffmpeg_repair.FFMPEG_ROUTE_EXISTING, ffmpeg_repair.FFMPEG_ROUTE_PORTABLE)
    assert commands == [], "a package manager was invoked"
    assert acquired == [1]
    assert ffmpeg_health.pinned_pair().directory == final


def test_a_missing_winget_falls_through_to_the_repo_local_build(
        sandbox, windows, tools, commands, proves_nothing, monkeypatch):
    """Row 4. No package manager is not a dead end."""
    portable: list = []
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: portable.append(1) or False)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert commands == [], "winget was invoked on a machine that has none"
    assert portable == [1]
    assert result.routes == (ffmpeg_repair.FFMPEG_ROUTE_EXISTING,
                             ffmpeg_repair.FFMPEG_ROUTE_PORTABLE)


def test_the_repo_local_build_completes_the_repair(
        sandbox, windows, tools, commands, proves_everything, monkeypatch):
    """Row 7. And the pin the fallback wrote is the one that is used."""
    final = install(sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin")

    def acquire(log):
        ffmpeg_health.adopt_pair(ffmpeg_health.pair_in(final), log)
        return True

    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows", acquire)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert ffmpeg_health.pinned_pair().directory == final


def test_a_portable_success_is_not_followed_by_a_second_discovery(
        sandbox, windows, tools, commands, proves_everything, monkeypatch):
    """Phase-3 interaction: do not replace a pin that was just written.

    ``acquire`` already proved the pair at its final paths and pinned it
    atomically. Running ``establish`` afterwards — which old code did after
    every install — could pin a *different* installation, so the orchestration
    confirms the pair that exists instead of asking the machine again.
    """
    final = install(sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin")
    decoy = install(sandbox / "decoy")

    def acquire(log):
        ffmpeg_health.adopt_pair(ffmpeg_health.pair_in(final), log)
        # A stranger appears on PATH between the pin and the confirmation.
        monkeypatch.setenv("PATH", str(decoy))
        return True

    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows", acquire)
    establishes: list = []
    real_establish = ffmpeg_health.establish
    monkeypatch.setattr(ffmpeg_health, "establish",
                        lambda *a, **kw: establishes.append(1) or real_establish(*a, **kw))

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert ffmpeg_health.pinned_pair().directory == final, \
        "a post-install discovery replaced the build that was just pinned"
    assert len(establishes) == 1, "discovery ran again after the portable pin"


def test_a_portable_install_that_does_not_prove_is_not_ready(
        sandbox, windows, tools, commands, monkeypatch):
    """Row 8's precondition. Installed is still not ready."""
    final = install(sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin")
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(ok=True))
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: ffmpeg_health.adopt_pair(
                            ffmpeg_health.pair_in(final), log) and True)
    # It pinned. Now the binary stops running before the final confirmation.
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="refused", failed="ffmpeg"))

    assert ffmpeg_repair.repair_ffmpeg(Log()).ready is False


def test_the_final_word_is_the_health_authority_not_the_installer(
        sandbox, windows, tools, commands, proves_nothing, monkeypatch):
    """Every route reported success; nothing proved; the repair failed."""
    tools.add("winget")
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: True)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready is False
    assert ffmpeg_health.pinned_pair() is None


# =========================================================================== #
# C. macOS route matrix (v0.8.x P1A, owner decisions D2/D3: Homebrew is never
#    run; the app's own pinned build in files/bin is the only install route)
# =========================================================================== #
def test_a_mac_with_a_valid_pin_never_calls_anything(
        sandbox, macos, tools, commands, proves_everything, monkeypatch):
    """Row 1."""
    tools.add("brew")
    install(sandbox / "bin")
    assert ffmpeg_health.establish() is not None

    assert ffmpeg_repair.repair_ffmpeg(Log()).ready
    assert commands == []


def test_an_existing_mac_venv_reaches_the_apps_own_build(
        sandbox, macos, tools, commands, mac_own_build, proves_everything):
    """Row 2 — M4. The existing-venv path repairs through the app's own build, never Homebrew (D2/D3)."""
    tools.add("brew")
    acquired, final = mac_own_build

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert commands == [], "nothing is run: no brew, no installer"
    assert result.ready and acquired == [1]
    assert result.routes == (ffmpeg_repair.FFMPEG_ROUTE_EXISTING,
                             ffmpeg_repair.FFMPEG_ROUTE_PORTABLE)
    assert ffmpeg_health.pinned_pair().directory == final


def test_the_mac_repair_never_escapes_into_the_host(
        sandbox, macos, tools, commands, mac_own_build, proves_everything,
        monkeypatch):
    """Row 2 again, but guarding the *isolation* rather than the route.

    This module used to pass or fail according to what the machine running it
    happened to have installed: green on a Mac with no Homebrew FFmpeg, red on
    the same Mac once one existed. Nothing in a sandboxed repair may look
    outside ``tmp_path`` — not PATH, not ``/opt/homebrew/bin``, not
    ``/usr/local/bin``, not a real Cellar — so the sweep itself is asserted on
    rather than only its result.
    """
    tools.add("brew")
    searched: list[Path] = []
    sweep = ffmpeg_health.candidate_directories

    def recording_sweep():
        directories = sweep()
        searched.extend(directories)
        return directories

    monkeypatch.setattr(ffmpeg_health, "candidate_directories", recording_sweep)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert result.ready
    assert searched, "the repair must actually have swept for candidates"
    escaped = [d for d in searched if not d.is_relative_to(sandbox)]
    assert escaped == [], f"the sandbox searched host directories: {escaped}"
    assert ffmpeg_health.pinned_pair().directory == mac_own_build[1]


def test_the_apps_own_build_reporting_success_is_not_ffmpeg_succeeding(
        sandbox, macos, tools, commands, proves_nothing, monkeypatch):
    """Row 3. An acquisition that says it finished is not a pair that runs."""
    tools.add("brew")
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", lambda log: True)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert commands == []
    assert result.ready is False
    assert ffmpeg_health.pinned_pair() is None


def test_a_mac_never_installs_homebrew_or_anything_on_the_computer(
        sandbox, macos, tools, commands, proves_nothing, monkeypatch):
    """Row 4. A launch repair installs nothing on the Mac and does not loop; with no build available it says so."""
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", lambda log: False)

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert commands == []
    assert result.ready is False
    assert result.routes == (ffmpeg_repair.FFMPEG_ROUTE_EXISTING, ffmpeg_repair.FFMPEG_ROUTE_PORTABLE)
    assert "Homebrew" not in result.detail and "brew.sh" not in result.detail


def test_the_mac_failure_notice_names_what_was_tried_truthfully(
        sandbox, macos, tools, commands, proves_nothing, monkeypatch):
    """It must not claim a route that was never attempted."""
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", lambda log: False)
    notice = ffmpeg_repair.repair_ffmpeg(Log()).notice()

    assert "the app's own verified FFmpeg build" in notice
    assert "Homebrew" not in notice
    assert "WinGet" not in notice
    assert "the FFmpeg copies already on this computer" in notice


def test_the_windows_portable_route_is_never_used_on_macos(
        sandbox, macos, tools, commands, proves_nothing, monkeypatch):
    """The Windows build is never offered to a Mac; the Mac's route is its own (``acquire_macos``)."""
    portable: list = []
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: portable.append(1) or True)
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", lambda log: False)
    tools.add("brew")

    result = ffmpeg_repair.repair_ffmpeg(Log())

    assert portable == []
    assert ffmpeg_repair.FFMPEG_ROUTE_PORTABLE in result.routes


# =========================================================================== #
# D. Minimum-scope repair
# =========================================================================== #
def test_no_ffmpeg_repair_path_rebuilds_the_environment():
    """A stale FFmpeg pin is not evidence that Python is unhealthy."""
    for entry in ("repair_ffmpeg", "ensure_ffmpeg",
                  "ensure_ffmpeg_ready_for_launch", "_install_ffmpeg",
                  "_download_portable_ffmpeg_windows"):
        # v0.9.0 P02-B-R2: _move_identified/_delete_identified are what moves or deletes an environment now.
        for target in ("repair_venv", "create_venv", "_create_validated_venv",
                       "_move_identified", "_delete_identified"):
            assert target in _FUNCTIONS, f"{target} no longer exists: this guard would pass without guarding"
            assert not reaches(entry, target), f"{entry} can reach {target}"


def test_the_requirements_drift_path_repairs_in_place():
    """A missing package is not evidence the interpreter needs replacing."""
    for entry in ("ensure_requirements_current", "reconcile_requirements",
                  "repair_missing_requirements"):
        for target in ("repair_venv", "create_venv", "_create_validated_venv"):
            assert not reaches(entry, target), f"{entry} can reach {target}"


def test_the_launch_path_does_not_route_through_full_setup():
    """Healing must stay bounded: no launch runs the whole first-run install."""
    assert not reaches("_launch_with_kokoro_healthcheck", "run_setup")


# =========================================================================== #
# E. Failure UX — repair first, GUI, then at most one notice
# =========================================================================== #
@pytest.fixture
def launch(monkeypatch, tmp_path, sandbox):
    """Drive ``_launch_with_kokoro_healthcheck`` with every seam recorded.

    The environment, requirements and Kokoro all report healthy unless a test
    says otherwise, so each test changes exactly one thing.
    """
    events: list[str] = []
    warnings: list[tuple[str, str]] = []

    log = Log()
    monkeypatch.setattr(common, "LOG", log)
    monkeypatch.setattr(base_env, "assess_venv_health",
                        lambda **kw: base_env.VenvHealth(
                            state=base_env.VENV_HEALTHY, reason="ok",
                            detail="ok", version=(3, 12), ssl=True, tk=True,
                            executes=True))
    monkeypatch.setattr(common, "venv_python", lambda windowed=False:
                        tmp_path / "python")
    monkeypatch.setattr(base_env, "requirements_are_current", lambda: True)
    monkeypatch.setattr(base_env, "required_modules_present",
                        lambda py: (True, "ok"))
    monkeypatch.setattr(base_env, "import_proof_is_current", lambda: True)
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: (True, "ok"))
    # v0.8.2 Phase 5C: the Kokoro engine has its own environment; here it is installed and vouched for, and the app's
    # .venv no longer carries it (never the real copy's state: an update's migration would otherwise act on it).
    from act.runtime.env import kokoro_env

    monkeypatch.setattr(kokoro_env, "assess", lambda root: kokoro_env.State(kokoro_env.READY, ""))
    monkeypatch.setattr(optional_engines, "rebuild_kokoro_engine",
                        lambda log, reinstall=(): pytest.fail("the Kokoro environment was rebuilt"))

    def repair_dialog(work, **kwargs):
        events.append("repair-dialog")
        return work()

    def gui(_log):
        events.append("launch_gui")
        return True

    def warn(title, message):
        events.append("warning")
        warnings.append((title, message))

    monkeypatch.setattr(dialogs, "show_repair_dialog", repair_dialog)
    monkeypatch.setattr(bootstrap_launch, "launch_gui", gui)
    monkeypatch.setattr(dialogs, "show_warning_dialog", warn)

    class Harness:
        def __init__(self) -> None:
            self.events = events
            self.warnings = warnings
            self.log = log

        def run(self) -> int:
            return bootstrap_launch._launch_with_kokoro_healthcheck()

    return Harness()


def test_a_successful_repair_shows_no_warning_at_all(
        launch, windows, tools, own_build, proves_everything, sandbox):
    """§8.7. Repair succeeded; there is nothing to tell anyone."""
    tools.add("winget")

    assert launch.run() == 0

    assert launch.warnings == []
    assert launch.events.index("repair-dialog") < launch.events.index("launch_gui")


def test_a_failed_repair_launches_the_gui_before_it_says_anything(
        launch, windows, tools, commands, proves_nothing, monkeypatch):
    """M3. The old order held the process in front of an empty screen.

    ``show_warning_dialog`` ran before ``launch_gui``, and a messagebox is
    modal while it is displayed — so a launcher double-clicked by someone who
    then walked away sat on a warning with no window behind it, forever.
    """
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: False)

    assert launch.run() == 0

    assert "warning" in launch.events
    assert launch.events.index("launch_gui") < launch.events.index("warning")


def test_several_broken_components_still_produce_exactly_one_notice(
        launch, windows, tools, commands, proves_nothing, monkeypatch):
    """Requirements, FFmpeg and Kokoro could each open their own modal."""
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: False)
    monkeypatch.setattr(base_env, "requirements_are_current", lambda: False)
    monkeypatch.setattr(base_env, "ensure_requirements_current",
                        lambda log: (False, "pip could not reach the index"))
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: (False, "no kokoro"))
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed", lambda py, log: False)

    assert launch.run() == 0

    assert launch.events.count("warning") == 1
    title, message = launch.warnings[0]
    assert "unavailable" in title.lower()
    assert "pip could not reach the index" in message
    assert "FFmpeg" in message
    assert "Kokoro" in message


def test_the_one_notice_names_only_the_routes_that_actually_ran(
        launch, windows, tools, commands, proves_nothing, monkeypatch):
    """A machine with no WinGet must not be told WinGet was tried."""
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: False)

    launch.run()

    message = launch.warnings[0][1]
    assert "The app tried the FFmpeg copies already on this computer and " \
           "the app's own verified FFmpeg build." in message
    assert "install through WinGet" not in message, \
        "the notice claimed a route this machine could not attempt"


def test_a_fatal_environment_still_reports_before_there_is_a_gui(monkeypatch,
                                                                 sandbox):
    """Not every failure is recoverable, and a fatal one has nothing to hide behind."""
    warned: list = []
    launched: list = []
    monkeypatch.setattr(common, "LOG", Log())
    monkeypatch.setattr(base_env, "assess_venv_health",
                        lambda **kw: base_env.VenvHealth(
                            state=base_env.VENV_REPAIRABLE, reason="broken",
                            detail="the interpreter does not run",
                            version=None, ssl=False, tk=False, executes=False))
    monkeypatch.setattr(dialogs, "show_warning_dialog",
                        lambda title, message: warned.append(title))
    monkeypatch.setattr(bootstrap_launch, "launch_gui",
                        lambda log: launched.append(1) or True)

    assert bootstrap_launch._launch_with_kokoro_healthcheck(
        allow_repair_handoff=False) == 1
    assert warned and not launched


# =========================================================================== #
# F. Second launch is a no-op
# =========================================================================== #
def test_a_second_launch_after_a_repair_does_no_work(
        launch, windows, tools, commands, own_build, proves_everything,
        monkeypatch, sandbox):
    """Launch #1 repairs and pins; launch #2 re-proves that pin and stops."""
    tools.add("winget")
    acquired, _final = own_build

    assert launch.run() == 0
    assert acquired == [1], "the first launch did repair"
    pinned = ffmpeg_health.pinned_pair()
    assert pinned is not None

    launch.events.clear()

    assert launch.run() == 0

    assert commands == [], "a launch called a package manager"
    assert acquired == [1], "the second launch acquired the build again"
    assert launch.events == ["launch_gui"], "the second launch did work"
    assert launch.warnings == []
    assert ffmpeg_health.pinned_pair().directory == pinned.directory


def test_a_second_launch_repairs_nothing_else_either(
        launch, windows, tools, commands, proves_everything, monkeypatch,
        sandbox):
    """No package sync (v0.8.2 Phase 4: uv), no venv repair, no Kokoro reinstall on a healthy machine."""
    directory = install(sandbox / "pinned")
    monkeypatch.setenv("PATH", str(directory))
    assert ffmpeg_health.establish() is not None
    forbidden = []
    for owner, name in ((repair, "repair_venv"), (base_env, "sync_base_packages"), (base_env, "install_requirements"),
                        (base_env, "ensure_requirements_current"), (optional_engines, "ensure_kokoro_installed")):
        monkeypatch.setattr(owner, name,
                            lambda *a, **kw: forbidden.append(name))

    assert launch.run() == 0
    assert forbidden == []
    assert launch.events == ["launch_gui"]


# =========================================================================== #
# G. A pin that has stopped being true
# =========================================================================== #
def test_a_broken_pin_enters_ffmpeg_repair_and_leaves_python_alone(
        launch, windows, tools, commands, own_build, monkeypatch,
        sandbox):
    """State names a pair; one binary is gone. That is an FFmpeg problem."""
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(ok=True))
    directory = install(sandbox / "was-good")
    monkeypatch.setenv("PATH", str(directory))
    assert ffmpeg_health.establish() is not None
    (directory / f"ffprobe{EXE}").unlink()

    tools.add("winget")
    acquired, final = own_build
    monkeypatch.setenv("PATH", "")
    repairs: list = []
    monkeypatch.setattr(repair, "repair_venv",
                        lambda *a, **kw: repairs.append(1) or (True, "ok"))

    assert launch.run() == 0

    assert acquired == [1] and commands == []
    assert repairs == [], "an FFmpeg problem cost a Python repair"
    assert ffmpeg_health.pinned_pair().directory == final
    assert launch.warnings == []


# =========================================================================== #
# H. Package-manager scope (M5)
# =========================================================================== #
def test_windows_ffmpeg_repair_never_runs_a_package_manager(
        sandbox, windows, tools, commands, proves_nothing, monkeypatch):
    """v0.7.0 portable layout (supersedes the M5 user-scope rule for Windows): nothing is installed on the computer,
    in any scope; a failed repair falls to the app's own build and nothing else."""
    tools.add("winget")
    portable: list = []
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: portable.append(1) or False)

    ffmpeg_repair.repair_ffmpeg(Log())

    assert commands == [] and portable == [1]


def test_windows_never_installs_python_on_the_computer(
        windows, tools, commands, monkeypatch):
    """v0.7.0 portable layout: the app's own Python is stage 0's (inside the app's folder); bootstrap runs nothing."""
    tools.add("winget")
    monkeypatch.setattr(base_env, "find_suitable_python",
                        lambda log, prefer_tk=True: None)

    base_env.install_python(Log())

    assert commands == []


def test_no_production_code_runs_winget_at_all():
    """Inventory, not a spot check: v0.7.0 removed every WinGet install, so a new call site cannot slip back in."""
    installs = []
    for node in ast.walk(_TREE):
        if not isinstance(node, ast.List):
            continue
        head = node.elts[0] if node.elts else None
        if isinstance(head, ast.Constant) and head.value == "winget":
            installs.append([e.value for e in node.elts
                             if isinstance(e, ast.Constant)])
    assert installs == [], installs


def test_nothing_in_the_windows_launchers_installs_python_on_the_computer():
    """The app's own Python is downloaded into its folder by stage 0; no installer, no WinGet, no machine or user
    registration (test_bootstrap_host.py pins the details)."""
    sources = [(REPO_ROOT / name).read_text(encoding="utf-8", errors="replace")
               for name in ("Setup_and_Run-audiobook-creation-tool.bat", "src/act/runtime/stage0/bootstrap_host.ps1")]
    for text in sources:
        assert "winget" not in text.lower()
        assert "InstallAllUsers" not in text and "python.org/ftp" not in text


def test_no_production_install_asks_for_machine_scope():
    """Never silently escalate because user scope failed."""
    for source in (BOOTSTRAP_SRC,
                   (REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat")
                   .read_text(encoding="utf-8", errors="replace")):
        assert "--scope machine" not in source
        assert "runas" not in source.lower()


# =========================================================================== #
# I. No "run it again" loop left in active user-facing text
# =========================================================================== #
def _active_source_id(path):
    if path.is_relative_to(UNIVERSAL):
        return source_probe.node_id(path.relative_to(UNIVERSAL).as_posix())
    return retained_source_id(path)  # v0.9.0 P04-E: two retained sources moved to files/dev-tools/, ids unchanged


_ACTIVE_SOURCES = sorted([*application_python_files(UNIVERSAL), *RETAINED_SCRIPT_SOURCES], key=_active_source_id)
assert (UNIVERSAL / "act/app/launcher.py") in _ACTIVE_SOURCES


@pytest.mark.parametrize("path", _ACTIVE_SOURCES, ids=lambda path: Path(_active_source_id(path)).name)
def test_no_active_source_tells_a_person_to_re_run_the_same_launcher(path):
    """M3's other half: advice that repeats an identical non-repairing path.

    The launch now performs the repair, so "run Setup_and_Run again" describes
    a path that has already run and already failed. Instructions that name a
    *different* action first — install Python, install Tk support — are not
    this, and are left alone.
    """
    text = path.read_text(encoding="utf-8", errors="replace").lower()
    for phrase in ("setup_and_run again", "re-run setup_and_run",
                   "rerun setup_and_run", "run the launcher again",
                   "double-click setup_and_run again"):
        assert phrase not in text, f"{path.name} still says {phrase!r}"


def test_the_ffmpeg_failure_text_says_retrying_will_not_help():
    message = ffmpeg_health.describe_failure()

    assert "already tried" in message
    assert "Setup_and_Run" not in message
    assert "administrator" in message


def test_no_failure_text_suggests_turning_protection_off():
    """Managed-machine guidance, unchanged and re-asserted."""
    message = ffmpeg_health.describe_failure().lower()

    assert "turning protection off" in message  # as the thing NOT to do
    assert "disable" not in message
    assert "turn off windows" not in message


# =========================================================================== #
# J. Phase-4 runtime trust is untouched by repairing earlier
# =========================================================================== #
def test_the_runtime_still_refuses_an_unproved_pair_after_all_this(
        sandbox, monkeypatch):
    directory = install(sandbox / "found")
    monkeypatch.setenv("PATH", str(directory))
    ffmpeg_utils.refresh()

    assert ffmpeg_utils.have_ffmpeg() is False
    assert ffmpeg_utils.ffmpeg_path() is None
    with pytest.raises(ffmpeg_utils.FFmpegUnavailable):
        ffmpeg_utils.ffmpeg_cmd()


def test_a_repaired_pin_is_what_the_runtime_then_executes(
        sandbox, windows, tools, commands, proves_everything, monkeypatch):
    """Provisioning happens before launch precisely so the gates open."""
    tools.add("winget")
    package = install(sandbox / "winget-package")
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [package])

    assert ffmpeg_repair.repair_ffmpeg(Log()).ready
    ffmpeg_utils.refresh()

    assert ffmpeg_utils.verified_ffmpeg() is True
    assert Path(ffmpeg_utils.ffmpeg_cmd()).parent == package
    assert Path(ffmpeg_utils.ffprobe_cmd()).parent == package


def test_ffmpeg_utils_still_provisions_nothing():
    source = (UNIVERSAL / "act/media/ffmpeg/utils.py").read_text(encoding="utf-8")
    for needle in ("ffmpeg_portable", "repair_ffmpeg", "_install_ffmpeg",
                   "winget", "brew"):
        assert needle not in source


# =========================================================================== #
# K. The launchers stayed thin transport
# =========================================================================== #
@pytest.mark.parametrize("launcher", ["Setup_and_Run-audiobook-creation-tool.bat",
                                      "Setup_and_Run-audiobook-creation-tool.command"])
def test_the_root_launchers_learned_no_ffmpeg_semantics(launcher):
    """They ask bootstrap for a verdict and invoke it. That is all they know."""
    text = (REPO_ROOT / launcher).read_text(encoding="utf-8", errors="replace")
    for needle in ("ffmpeg_health", "ffmpeg_portable", "ffprobe",
                   "Gyan.FFmpeg", "ffmpeg-state"):
        assert needle not in text, f"{launcher} learned {needle}"


# =========================================================================== #
# Kokoro: a truthful notice, one repair, no blind retries (audit ACT67-AUD-002)
# =========================================================================== #
@pytest.fixture
def ffmpeg_ready(monkeypatch):
    """FFmpeg is not the subject here; it is simply fine."""
    import types
    monkeypatch.setattr(ffmpeg_repair, "ensure_ffmpeg_ready_for_launch",
                        lambda: types.SimpleNamespace(ready=True))


BLOCKED_KOKORO = ("import: ImportError: DLL load failed while importing _epoch: "
                  "An Application Control policy has blocked this file.")


def test_a_policy_blocked_kokoro_gets_one_repair_and_an_honest_notice(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    repairs: list = []
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: (False, BLOCKED_KOKORO))
    monkeypatch.setattr(optional_engines, "kokoro_repair_is_worthwhile", lambda: True)
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed",
                        lambda py, log: repairs.append(py) or False)

    assert launch.run() == 0

    assert len(repairs) == 1
    message = launch.warnings[0][1]
    assert "Application Control" in message
    assert "3.13" not in message
    assert "pip install" not in message, "reinstalling the same blocked file is not a fix to offer"


def test_a_repair_that_already_failed_today_is_not_rerun(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    repairs: list = []
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy",
                        lambda py: (False, "import: ModuleNotFoundError: No module named 'misaki'"))
    monkeypatch.setattr(optional_engines, "kokoro_repair_is_worthwhile", lambda: False)
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed",
                        lambda py, log: repairs.append(py) or False)

    assert launch.run() == 0

    assert repairs == []
    assert "repair-dialog" not in launch.events
    message = launch.warnings[0][1]
    assert "Kokoro" in message and "missing" in message
    # v0.7.0: no hand-typed pip command (it would bypass the dependency lock and put pip's cache in the profile);
    # the app's own repair runs again on a later start.
    assert "pip install" not in message and "Starting the app again" in message


# --------------------------------------------------------------------------- #
# CLR-001: an unfinished Kokoro proof is "unverified" -- not healthy, not broken
# --------------------------------------------------------------------------- #
def test_an_unverified_kokoro_launches_with_an_honest_notice_and_no_repair(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    repairs: list = []
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy",
                        lambda py: (None, "could not be verified: the Kokoro proof did not finish within 120 s"))
    monkeypatch.setattr(optional_engines, "kokoro_repair_is_worthwhile", lambda: True)
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed",
                        lambda py, log: repairs.append(py) or False)

    assert launch.run() == 0

    assert repairs == [], "no repair, rebuild or download is started by an inconclusive check alone"
    assert "repair-dialog" not in launch.events
    assert launch.events.index("launch_gui") < launch.events.index("warning")
    message = launch.warnings[0][1]
    assert "could not be verified" in message and "Kokoro" in message
    assert "unavailable" not in message, "it is not known to be broken"
    assert "pip install" not in message


def test_a_repair_that_cannot_prove_its_result_is_reported_unverified_and_not_reprobed(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    probes: list = []
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy",
                        lambda py: probes.append(py) or (False, "import: ModuleNotFoundError: No module named 'misaki'"))
    monkeypatch.setattr(optional_engines, "kokoro_repair_is_worthwhile", lambda: True)
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed", lambda py, log: None)

    assert launch.run() == 0

    assert len(probes) == 1, "the proof that just failed to finish is not immediately run a second time"
    message = launch.warnings[0][1]
    assert "could not be verified" in message and "unavailable" not in message


def test_a_proved_repair_is_still_rechecked_and_launches_quietly(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    states = iter([(False, "MISSING:kokoro"), (True, "ok")])
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: next(states))
    monkeypatch.setattr(optional_engines, "kokoro_repair_is_worthwhile", lambda: True)
    monkeypatch.setattr(optional_engines, "ensure_kokoro_installed", lambda py, log: True)

    assert launch.run() == 0

    assert launch.warnings == []


# --------------------------------------------------------------------------- #
# v0.8.2 Phase 5C: the Kokoro engine's own environment at launch, and the update that moves it there
# --------------------------------------------------------------------------- #
def _kokoro_state(monkeypatch, state, reason=""):
    from act.runtime.env import kokoro_env

    monkeypatch.setattr(kokoro_env, "assess", lambda root: kokoro_env.State(state, reason))
    return kokoro_env


def test_no_kokoro_environment_is_no_finding_and_starts_nothing(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    kokoro_env = _kokoro_state(monkeypatch, "absent", "not installed")
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: pytest.fail("an absent engine was probed"))

    assert launch.run() == 0

    assert launch.warnings == [] and "repair-dialog" not in launch.events
    assert any("Kokoro voices: not installed" in line for line in launch.log.lines)
    assert kokoro_env.ABSENT == "absent"


def test_an_environment_its_receipt_does_not_vouch_for_is_rebuilt_offline_then_proved(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    kokoro_env = _kokoro_state(monkeypatch, "not-ready", "the app folder moved")
    rebuilt: list = []
    probed: list = []
    monkeypatch.setattr(optional_engines, "rebuild_kokoro_engine",
                        lambda log, reinstall=(): rebuilt.append(reinstall) or kokoro_env.Result(True, "ok"))
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: probed.append(py) or (True, "ok"))

    assert launch.run() == 0

    assert rebuilt == [()] and "repair-dialog" in launch.events
    assert probed == [kokoro_env.python(common.REPO_ROOT)], "proved in the Kokoro environment's own interpreter"
    assert launch.warnings == []


def test_a_rebuild_that_needs_a_download_launches_with_one_honest_notice(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    kokoro_env = _kokoro_state(monkeypatch, "not-ready", "no receipt")
    monkeypatch.setattr(optional_engines, "rebuild_kokoro_engine",
                        lambda log, reinstall=(): kokoro_env.Result(
                            False, "uv could not install the Kokoro packages from the files kept on this computer "
                                   "(nothing was downloaded) (exit 2)"))
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: pytest.fail("a failed rebuild was probed"))

    assert launch.run() == 0

    assert launch.events.index("launch_gui") < launch.events.index("warning")
    message = launch.warnings[0][1]
    assert "Install & Continue" in message and "Kokoro" in message and "Edge TTS" in message


def test_an_update_syncs_the_base_and_never_moves_kokoro_out_of_it(
        launch, windows, tools, commands, ffmpeg_ready, monkeypatch):
    """v0.9.0 P02-A retired the v0.8.2 Phase 5C move of a Kokoro an earlier version kept in the base ``.venv``: an
    update syncs the base only. The Kokoro engine is never built by the launch from what the base holds; while its own
    environment is absent the voice setup offers it, and the launch says nothing about it."""
    kokoro_env = _kokoro_state(monkeypatch, "absent", "not installed")
    order: list = []
    assert not hasattr(kokoro_env, "base_carries_kokoro") and not source_probe.bootstrap_defines("migrate_kokoro_out_of_base")
    monkeypatch.setattr(base_env, "requirements_are_current", lambda: order.count("base-sync") > 0)
    monkeypatch.setattr(optional_engines, "rebuild_kokoro_engine",
                        lambda log, reinstall=(): pytest.fail("the launch built the Kokoro engine"))

    def base_sync(log):
        order.append("base-sync")
        return True, "ok"

    monkeypatch.setattr(base_env, "ensure_requirements_current", base_sync)

    assert launch.run() == 0

    assert order == ["base-sync"]
    assert launch.warnings == []
