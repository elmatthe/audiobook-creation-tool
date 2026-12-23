"""PRE-PLAN-6 Phase 6 — the gaps the hardening matrix audit actually found.

The matrix has eighteen rows. Most were already covered, strongly, by the tests
Phases 1 to 5 left behind, and re-testing them here would inflate the count
without improving the gate. This module holds only what the audit found missing,
plus the small self-checks that keep the shared AST helper honest.

===  ==================================================  ====================
Row  Scenario                                            Where it lives
===  ==================================================  ====================
1    download failure                                    test_ffmpeg_portable
2    SHA / hash mismatch                                 test_ffmpeg_portable
3    archive missing ffprobe                             test_ffmpeg_portable
4    broken / unexecutable ffmpeg                        test_ffmpeg_health
5    mismatched halves from different directories        test_ffmpeg_health
6    stale pin — changed / deleted                       test_ffmpeg_health
6    stale pin — **moved**                               *here* (gap)
7    requirements validation failure                     test_bootstrap_requirements_state
8    broken venv                                         test_venv_recovery
9    multiple Python versions                            test_bootstrap_python_selection
10   spaced **interpreter** path                         test_bootstrap_python_selection
10   spaced **repository** path                          *here* (gap)
11   winget unavailable → repo-local fallback            test_launch_self_heal
12   no-admin / user-scope semantics                     test_launch_self_heal
13   interrupted staging and promotion                   test_ffmpeg_portable
14   last-known-good preservation                        test_ffmpeg_portable
15   successful repair → second launch no-op             test_launch_self_heal
16   macOS existing venv (own build; never Homebrew)     test_launch_self_heal
16   macOS **through the normal launch path**            *here* (gap)
17   full test isolation                                 test_suite_isolation
18   Tk finalisation on worker threads                   test_tk_finalisation
===  ==================================================  ====================

Everything here is mocked or ``tmp_path``-contained. Nothing installs a package,
downloads an archive, or writes production state.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

import source_probe
from act.runtime.bootstrap import common, processes, dialogs, base_env, optional_engines, ffmpeg_repair, repair, launch
from act.media.ffmpeg import health as ffmpeg_health
from act.runtime.env import kokoro_env
import shutil
from act.runtime.env import uv as uv_runner

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXE = ffmpeg_health.EXE


class Log:
    path = "<sandbox>"

    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str = "") -> None:
        self.lines.append(text)

    def close(self) -> None:
        pass


def install(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        (directory / f"{name}{EXE}").write_text("binary", encoding="utf-8")
    return directory


def completed(returncode: int = 0):
    return subprocess.CompletedProcess([], returncode, "", "")


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    """Every FFmpeg state path inside ``tmp_path``, nothing on PATH."""
    resources = tmp_path / "runtime-data"
    resources.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", tmp_path / "bin")
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [])
    monkeypatch.setenv("PATH", "")
    # The PATH-discovery contract (Windows and Linux), held on any machine; ``mac_launch`` simulates a Mac (P1A, D3).
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)
    return tmp_path


@pytest.fixture
def proves_everything(monkeypatch):
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=True, version_text="ffmpeg version 9.0.1"))


# =========================================================================== #
# Row 6 — a stale pin whose build MOVED
#
# The existing suite covers a changed binary and a deleted half. A move is the
# third shape and behaves differently from both: every byte is still there and
# still runs, so a hash would say the installation is fine. What has changed is
# the *path*, and the pin records absolute paths — a WinGet upgrade that
# relocates a versioned package directory is exactly this.
# =========================================================================== #
def test_a_pin_whose_build_moved_is_not_treated_as_working(
        sandbox, proves_everything, monkeypatch):
    original = install(sandbox / "installed" / "9.0.0" / "bin")
    monkeypatch.setenv("PATH", str(original))
    assert ffmpeg_health.establish() is not None
    pinned = ffmpeg_health.pinned_pair()
    assert pinned.directory == original

    moved = sandbox / "installed" / "9.0.1" / "bin"
    moved.parent.mkdir(parents=True, exist_ok=True)
    original.rename(moved)

    assert ffmpeg_health.pinned_pair() is None, \
        "the pin still names a path that no longer holds those binaries"


def test_a_moved_build_is_re_proved_at_its_new_location(
        sandbox, proves_everything, monkeypatch):
    """Not merely invalidated — repaired, without an install."""
    original = install(sandbox / "installed" / "9.0.0" / "bin")
    monkeypatch.setenv("PATH", str(original))
    ffmpeg_health.establish()

    moved = sandbox / "installed" / "9.0.1" / "bin"
    moved.parent.mkdir(parents=True, exist_ok=True)
    original.rename(moved)
    monkeypatch.setenv("PATH", str(moved))

    repaired = ffmpeg_health.ensure_ready(Log())

    assert repaired is not None
    assert repaired.directory == moved
    assert ffmpeg_health.pinned_pair().directory == moved


def test_a_moved_build_grants_no_runtime_permission_until_re_proved(
        sandbox, proves_everything, monkeypatch):
    """Phase-4 trust: an invalid pin is not a licence to run something else."""
    from act.media.ffmpeg import utils as ffmpeg_utils

    original = install(sandbox / "installed" / "9.0.0" / "bin")
    monkeypatch.setenv("PATH", str(original))
    ffmpeg_health.establish()
    ffmpeg_utils.refresh()
    assert ffmpeg_utils.verified_ffmpeg() is True

    moved = sandbox / "installed" / "9.0.1" / "bin"
    moved.parent.mkdir(parents=True, exist_ok=True)
    original.rename(moved)
    monkeypatch.setenv("PATH", str(moved))
    ffmpeg_utils.refresh()

    assert ffmpeg_utils.verified_ffmpeg() is False
    assert ffmpeg_utils.ffmpeg_path() is None
    with pytest.raises(ffmpeg_utils.FFmpegUnavailable):
        ffmpeg_utils.ffmpeg_cmd()
    ffmpeg_utils.refresh()


# =========================================================================== #
# Row 10 — a REPOSITORY path containing spaces
#
# The interpreter side is covered: candidates are structured argv and a spaced
# executable is never split. The repository side was not. It is the likelier of
# the two on the machines this ships to — ``C:\\Users\\Firstname Lastname\\``,
# ``~/My Documents/`` — and every path the app derives comes from ``__file__``,
# so a single unquoted interpolation anywhere would break all of them at once.
# =========================================================================== #
@pytest.fixture
def spaced_repo(monkeypatch, tmp_path):
    """Relocate every root bootstrap owns into a directory with spaces in it."""
    root = tmp_path / "My Audio Books" / "Audiobook Creation Tool"
    (root / "env" / ".venv" / "Scripts").mkdir(parents=True)  # v0.9.0 P03-C
    (root / "env" / ".venv" / "bin").mkdir(parents=True)
    monkeypatch.setattr(common, "REPO_ROOT", root)
    monkeypatch.setattr(common, "VENV_DIR", root / "env" / ".venv")
    monkeypatch.setattr(common, "FILES_DIR", root / "files")
    monkeypatch.setattr(common, "RESOURCES_DIR", root / "files" / "runtime-data")
    monkeypatch.setattr(common, "LOGS_DIR",
                        root / "files" / "runtime-data" / "logs")
    return root


def test_the_venv_interpreter_survives_a_spaced_repository_path(spaced_repo):
    interpreter = common.venv_python()

    assert " " in str(interpreter)
    assert str(interpreter).startswith(str(spaced_repo))
    assert interpreter.parent.parent == spaced_repo / "env" / ".venv"


def test_pip_is_one_argv_element_per_token_not_a_command_string(spaced_repo):
    """The failure this prevents is ``["C:/My", "Audio", "Books/...", "-m"]``. v0.8.2 Phase 4: the base environment's
    installer is uv (``uv_runner.sync_command``; the venv's own pip is gone), held to the same rule: every path is
    exactly one argument."""
    (spaced_repo / "env").mkdir(exist_ok=True)  # v0.9.0 P03-C: env/.venv is already in it
    for name in ("pyproject.toml", "uv.lock"):  # the wrapper refuses a project that is not there
        (spaced_repo / "env" / name).write_text("x = 1\n", encoding="utf-8")
    argv = uv_runner.sync_command(spaced_repo, common.VENV_DIR, profile="user", offline=True)

    assert isinstance(argv, list) and all(isinstance(part, str) for part in argv)
    assert " " in argv[0], "the fixture did not actually produce a spaced path"
    assert argv[0] == str(uv_runner.uv_exe(spaced_repo))
    assert argv[argv.index("--project") + 1] == str(spaced_repo / "env"), f"a spaced path was split into extra tokens: {argv}"
    assert argv[1] == "sync" and argv.count("--project") == 1


def test_no_production_command_is_built_by_splitting_a_string():
    """Structural, over every argv-building call in bootstrap (all its modules).

    ``shlex.split``/``str.split`` on a path is how a spaced repository breaks,
    and it breaks silently: the first element still looks like a program name.
    """
    tree = ast.parse(source_probe.bootstrap_source())
    offenders = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "split":
            # A split of a *path-derived* value is the hazard. Splitting a
            # version string or command output is not.
            source = ast.dump(func.value)
            if any(token in source for token in
                   ("REPO_ROOT", "VENV_DIR", "venv_python", "__file__")):
                offenders.append(ast.unparse(node))
    assert offenders == [], offenders


def test_every_subprocess_argv_in_bootstrap_is_a_list(spaced_repo):
    """A string command line is where quoting rules start deciding correctness."""
    tree = ast.parse(source_probe.bootstrap_source())
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", getattr(node.func, "id", None))
        if name not in ("run", "Popen", "_run") or not node.args:
            continue
        first = node.args[0]
        if isinstance(first, (ast.List, ast.Name, ast.Starred)):
            continue
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            bad.append(ast.unparse(node))
    assert bad == [], bad


def test_the_health_module_derives_its_roots_from_its_own_file():
    """It runs before the venv exists, so it cannot import act.core.paths.

    Which means a spaced repository has to work through ``__file__`` alone —
    stated here so the derivation is not quietly replaced with something that
    assumes a well-behaved path.
    """
    # P04-B/C: the module moved from scripts/shared/ffmpeg_health.py to src/act/media/ffmpeg/health.py, two
    # folders deeper below the repository root. It now takes the root from act.core.paths, which is itself derived
    # from __file__ alone and standard library only (no package import beyond act.core), so the before-the-venv
    # property above still holds through the package; the root must still be the real, spaced repository.
    assert ffmpeg_health.REPO_ROOT == Path(ffmpeg_health.__file__).resolve() \
        .parent.parent.parent.parent.parent
    assert ffmpeg_health.REPO_ROOT == REPO_ROOT
    assert ffmpeg_health.RESOURCES_DIR.is_absolute()
    assert ffmpeg_health.BIN_DIR.is_absolute()


def test_a_spaced_repository_still_yields_a_usable_state_path(monkeypatch,
                                                              tmp_path):
    resources = tmp_path / "My Audio Books" / "runtime-data"
    resources.mkdir(parents=True)
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)

    path = ffmpeg_health.state_path()

    assert " " in str(path)
    assert path.parent == resources
    assert path.name == ffmpeg_health.HEALTH_STATE_NAME


def test_a_pinned_pair_under_a_spaced_path_round_trips(monkeypatch, tmp_path,
                                                       proves_everything):
    """The pin stores absolute paths as JSON strings; spaces must survive that."""
    resources = tmp_path / "My Audio Books" / "runtime-data"
    resources.mkdir(parents=True)
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", tmp_path / "no-bin")
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)  # held through PATH discovery on any machine
    directory = install(tmp_path / "Program Files" / "FFmpeg build" / "bin")
    monkeypatch.setenv("PATH", str(directory))

    assert ffmpeg_health.establish() is not None
    pinned = ffmpeg_health.pinned_pair()

    assert pinned is not None
    assert pinned.directory == directory
    assert " " in str(pinned.ffmpeg.as_path)
    assert pinned.ffmpeg.as_path.parent == pinned.ffprobe.as_path.parent


# =========================================================================== #
# Row 16 — macOS repair reached through the NORMAL LAUNCH, not a unit call
#
# The Phase-5 macOS matrix drives ``repair_ffmpeg`` directly, which proves the
# orchestration but not the thing M4 was about: an existing ``.venv`` goes
# straight to ``--launch-only``, and that path could not repair at all. These
# drive ``_launch_with_kokoro_healthcheck`` — the function both launch entry
# points call — so the reachability itself is what is under test.
# =========================================================================== #
@pytest.fixture
def mac_launch(monkeypatch, tmp_path, sandbox):
    """A healthy macOS existing-venv launch with every seam recorded."""
    events: list[str] = []
    argv: list[list[str]] = []
    warnings: list[tuple[str, str]] = []

    monkeypatch.setattr(common, "IS_WINDOWS", False)
    monkeypatch.setattr(common, "IS_MAC", True)
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", True)
    monkeypatch.setattr(common, "LOG", Log())
    monkeypatch.setattr(base_env, "assess_venv_health",
                        lambda **kw: base_env.VenvHealth(
                            state=base_env.VENV_HEALTHY, reason="ok",
                            detail="ok", version=(3, 12), ssl=True, tk=True,
                            executes=True))
    monkeypatch.setattr(common, "venv_python",
                        lambda windowed=False: tmp_path / "python")
    monkeypatch.setattr(base_env, "requirements_are_current", lambda: True)
    monkeypatch.setattr(base_env, "required_modules_present",
                        lambda py: (True, "ok"))
    monkeypatch.setattr(base_env, "import_proof_is_current", lambda: True)
    # v0.9.0 P02-C: never the checkout's own .venv-engines (this launch reads Kokoro's state; it is not its subject).
    monkeypatch.setattr(kokoro_env, "assess",
                        lambda root: kokoro_env.State(kokoro_env.ABSENT))
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: (True, "ok"))
    monkeypatch.setattr(dialogs, "show_repair_dialog",
                        lambda work, **kw: (events.append("repair-dialog")
                                            or work()))
    monkeypatch.setattr(launch, "launch_gui",
                        lambda log: (events.append("launch_gui") or True))
    monkeypatch.setattr(dialogs, "show_warning_dialog",
                        lambda title, message: (events.append("warning")
                                                or warnings.append((title, message))))

    def _run(cmd, **kwargs):
        argv.append(list(cmd))
        return completed(0)

    monkeypatch.setattr(processes, "_run", _run)

    class Harness:
        events = None

        def __init__(self) -> None:
            self.events = events
            self.argv = argv
            self.warnings = warnings

        def with_own_build(self, delivers=None):
            """The app's own build (v0.8.x P1A, D3) -- and, if asked, it delivers when acquired. Homebrew is present
            on the machine and must never be run.

            ``delivers`` is created by the acquisition rather than beforehand: a folder that already holds a working
            pair would be found by the assessment step and the route would never be reached.
            """
            self.acquired = []
            monkeypatch.setattr(
                shutil, "which",
                lambda name: "/opt/homebrew/bin/brew" if name == "brew" else None)

            def acquire(log):
                self.acquired.append(1)
                if delivers is None:
                    return False
                install(delivers)
                return ffmpeg_health.adopt_pair(ffmpeg_health.pair_in(delivers), log).pinned

            monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos", acquire)

        def without_build(self):
            """No build is adopted (the state of P1A): nothing can be installed."""
            self.with_own_build(delivers=None)

        def run(self) -> int:
            return launch._launch_with_kokoro_healthcheck()

    return Harness()


def test_a_normal_mac_launch_reaches_the_apps_own_build(mac_launch, sandbox,
                                                        proves_everything):
    """M4, through the path a person actually takes: an existing installation repairs FFmpeg through the app's own
    build (v0.8.x P1A, D2/D3), and runs no package manager."""
    final = sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin"
    mac_launch.with_own_build(delivers=final)

    assert mac_launch.run() == 0

    assert mac_launch.argv == [] and mac_launch.acquired == [1]
    assert ffmpeg_health.pinned_pair().directory == final
    assert mac_launch.warnings == [], "a successful repair must say nothing"
    assert mac_launch.events.index("repair-dialog") < \
        mac_launch.events.index("launch_gui")


def test_a_normal_mac_launch_proves_the_pair_before_calling_it_ready(
        mac_launch, sandbox, monkeypatch):
    """An acquisition that delivers is not readiness; a pair that will not run is not ready."""
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="refused", failed="ffmpeg"))
    mac_launch.with_own_build(delivers=sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin")

    assert mac_launch.run() == 0

    assert mac_launch.argv == [] and mac_launch.acquired == [1]
    assert ffmpeg_health.pinned_pair() is None
    assert mac_launch.events.count("warning") == 1
    assert mac_launch.events.index("launch_gui") < \
        mac_launch.events.index("warning")


def test_a_normal_mac_launch_without_a_build_installs_nothing_and_says_so(
        mac_launch, sandbox, monkeypatch):
    """No install on the Mac from a launch repair, no loop, and a truthful notice (it names what was tried)."""
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="nothing here", failed="ffmpeg"))
    mac_launch.without_build()

    assert mac_launch.run() == 0

    assert mac_launch.argv == [], f"a command ran: {mac_launch.argv}"
    assert mac_launch.events.count("warning") == 1
    message = mac_launch.warnings[0][1]
    assert "the app's own verified FFmpeg build" in message
    assert "Homebrew" not in message and "brew.sh" not in message
    assert "WinGet" not in message


def test_a_normal_mac_launch_never_reaches_a_windows_portable_route(
        mac_launch, sandbox, monkeypatch):
    """The Windows build is never offered to a Mac; the Mac's route is its own."""
    portable: list = []
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: portable.append(1) or True)
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="nothing here", failed="ffmpeg"))
    mac_launch.without_build()

    mac_launch.run()

    assert portable == [] and mac_launch.acquired == [1]


def test_a_second_mac_launch_after_a_repair_calls_no_package_manager(
        mac_launch, sandbox, proves_everything):
    """Row 15's macOS half, through the launch path."""
    mac_launch.with_own_build(delivers=sandbox / "bin" / "ffmpeg" / "9.0.1" / "bin")
    assert mac_launch.run() == 0
    assert mac_launch.acquired == [1], "the first launch did repair"

    mac_launch.acquired.clear()
    mac_launch.events.clear()

    assert mac_launch.run() == 0

    assert mac_launch.argv == [] and mac_launch.acquired == []
    assert mac_launch.events == ["launch_gui"]
    assert mac_launch.warnings == []


def test_a_mac_ffmpeg_failure_never_rebuilds_the_environment(
        mac_launch, sandbox, monkeypatch):
    """Minimum scope, on the platform where the repair route is different."""
    repairs: list = []
    monkeypatch.setattr(repair, "repair_venv",
                        lambda *a, **kw: repairs.append(1) or (True, "ok"))
    monkeypatch.setattr(
        ffmpeg_health, "prove_pair",
        lambda pair, runner=None: ffmpeg_health.Proof(
            ok=False, detail="nothing here", failed="ffmpeg"))
    mac_launch.without_build()

    mac_launch.run()

    assert repairs == []


# =========================================================================== #
# The AST helper has to be able to fail
#
# A structural guard that cannot fail reads as coverage while testing nothing —
# which is exactly the weakness the substring slicing had. These run the helper
# against synthetic code whose answers are known, so the guards built on it are
# themselves grounded.
# =========================================================================== #
def _synthetic(source: str):
    tree = ast.parse(source)
    return next(node for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef))


def test_the_probe_sees_a_call_that_is_really_there():
    fn = _synthetic("def f():\n    _ffmpeg_on_path()\n")
    assert "_ffmpeg_on_path" in source_probe.calls(fn)


def test_the_probe_does_not_see_a_call_that_is_only_mentioned():
    """A docstring naming a symbol is prose, not a call — the old guard's bug."""
    fn = _synthetic('def f():\n    """Never call _ffmpeg_on_path()."""\n    return 1\n')
    assert "_ffmpeg_on_path" not in source_probe.calls(fn)


def test_the_probe_reports_call_order_and_can_see_it_reversed():
    forward = _synthetic("def f():\n    a()\n    b()\n")
    backward = _synthetic("def f():\n    b()\n    a()\n")

    assert source_probe.call_order(forward, ("a", "b")) == ["a", "b"]
    assert source_probe.call_order(backward, ("a", "b")) == ["b", "a"]


def test_the_probe_reads_an_argv_as_values_not_as_text():
    fn = _synthetic('def f():\n    run(["winget", "install", "--scope", "user"])\n')

    assert source_probe.literal_lists(fn) == [
        ["winget", "install", "--scope", "user"]]


def test_the_probe_separates_code_strings_from_docstrings():
    fn = _synthetic('def f():\n    """doc"""\n    return "code"\n')

    assert source_probe.code_strings(fn) == {"code"}


def test_the_probe_follows_an_edge_and_stops_at_a_missing_one():
    assert source_probe.reaches("act/runtime/bootstrap/ffmpeg_repair.py", "ensure_ffmpeg",
                                "repair_ffmpeg")
    assert not source_probe.reaches("act/runtime/bootstrap/ffmpeg_repair.py", "ensure_ffmpeg",
                                    "a_function_that_does_not_exist")


def test_the_probe_refuses_to_silently_match_nothing():
    """Naming a function that no longer exists must fail, not pass vacuously."""
    with pytest.raises(AssertionError):
        source_probe.function("act/runtime/bootstrap/ffmpeg_repair.py", "no_such_function")


def test_no_structural_guard_in_this_phase_slices_python_source():
    """The standing rule, enforced on the modules this phase touched.

    ``source.index("def f(")`` is a claim about where two lines sit in a file.
    Batch and shell launchers are exempt: they have no AST, and their ordering
    really is textual.
    """
    offenders = []
    tests = Path(__file__).resolve().parents[1]  # v0.9.0 P04-D: each module in its area folder below tests/
    for name in ("media/test_ffmpeg_health.py", "runtime/test_first_run_contract.py",
                 "media/test_hardening_matrix.py", "runtime/test_launch_self_heal.py",
                 "ui/test_tk_finalisation.py", "verification/test_suite_isolation.py"):
        tree = ast.parse((tests / name).read_text(
            encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "index"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                    and node.args[0].value.lstrip().startswith("def ")):
                offenders.append(f"{name}:{node.lineno}: {ast.unparse(node)}")
    assert offenders == [], offenders
