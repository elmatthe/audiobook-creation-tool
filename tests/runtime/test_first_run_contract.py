"""The first-run product contract — v0.6.2 Plan 5, Phase 15 acceptance checkpoint.

**What a person is promised.** They download the tool, double-click
``Setup_and_Run-audiobook-creation-tool.bat``, and it works. They are **not**
expected to have Python, to have FFmpeg, or to be told to go and fetch either
one. A machine that already has a *broken* FFmpeg must not be worse off than a
machine with none at all.

That promise had never been pinned anywhere. Phase 15's blocker was one half of
it failing in the field — an unusable FFmpeg being accepted because a path
resolved — and the fix would be worth very little if the *other* half, actually
obtaining a usable one on a machine that has none, quietly regressed later.

Three chains are asserted here:

* **No Python.** The ``.bat`` is the only part of the product that runs before
  Python exists, so its contract is asserted against its text; everything after
  it is asserted against the code.
* **No FFmpeg.** Setup must install one itself, prove both halves, and pin them.
* **A blocked FFmpeg already installed.** The presence of *something* called
  ffmpeg must not be mistaken for readiness, and must not stop setup installing
  something that works.

Nothing here installs anything, downloads anything, runs winget, or touches the
machine's real state: the installer seams are stubbed and every candidate is a
generated placeholder under ``tmp_path``. The live end-to-end proof is recorded
in the Handoff.
"""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

import source_probe

from act.runtime.bootstrap import common, processes, base_env, ffmpeg_repair, first_run as bootstrap_first_run
from act.media.ffmpeg import health as ffmpeg_health

from test_ffmpeg_health import Log, both, install, runner_for  # noqa: F401
import shutil
from act.runtime.env import uv as uv_runner

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BAT = REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat"
EXE = ffmpeg_health.EXE


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """No test may read or write the developer's real FFmpeg state."""
    resources = tmp_path / "runtime-data"
    resources.mkdir()
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", tmp_path / "bin")
    monkeypatch.setenv("PATH", "")
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [])
    # v0.8.x P1A: the PATH-discovery contract (Windows and Linux), held on any machine; a Mac looks only in the app's
    # own folders (D3), which test_macos_foundation holds.
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)
    return resources


@pytest.fixture()
def bat_text() -> str:
    return BAT.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# A. No Python on the machine
# --------------------------------------------------------------------------- #


def test_the_launcher_takes_the_fast_path_only_when_the_venv_is_healthy(bat_text):
    """Existence is not health (PRE-PLAN-6 Phase 2).

    This used to assert ``if exist ".venv\\Scripts\\pythonw.exe"``, which is a
    question about a file. An environment whose Python cannot run, that lost
    ssl, or that sits on a version too new for the pinned voice engines still
    has that file, so the launcher started something that could not work and
    bootstrap's own recovery paths were unreachable. The gate is now bootstrap's
    verdict. Behavioural coverage lives in ``test_venv_recovery.py``, which runs
    this launcher against sandbox trees.
    """
    assert "--venv-check" in bat_text
    assert "--launch-only" in bat_text
    assert r'if exist ".venv\Scripts\pythonw.exe"' not in bat_text


def test_a_freshly_extracted_tree_therefore_runs_first_run_setup(bat_text):
    """No ``env/.venv`` means the health gate cannot be reached, so setup runs (v0.9.0 P03-C: ``.venv`` before, which
    is no longer looked at)."""
    fast = bat_text.index(r'if not exist "env\.venv\Scripts\python.exe" goto firstrun')
    assert r'if not exist ".venv\Scripts\python.exe"' not in bat_text
    first_run = bat_text.index("first-time setup")
    assert fast < first_run


def test_it_never_falls_back_to_a_python_that_happens_to_be_on_the_computer(bat_text):
    """v0.8.2 Phase 4 (owner decision D-6): when PowerShell cannot run, the launcher sets the app's own Python up with
    Windows' own curl.exe, certutil and tar.exe; it no longer looks for ``py`` or ``python`` on PATH."""
    assert "where py" not in bat_text and "where python" not in bat_text
    assert 'call "src\\act\\runtime\\stage0\\bootstrap_host_fallback.cmd" "%PYFILE%"' in bat_text
    assert (REPO_ROOT / "src" / "act" / "runtime" / "stage0" / "bootstrap_host_fallback.cmd").is_file()


def _stage0() -> str:
    """Python acquisition moved from the launcher into Windows stage 0 (v0.6.7); the launcher hands off to it."""
    return (Path(__file__).resolve().parents[2] / "src" / "act" / "runtime" / "stage0" / "bootstrap_host.ps1").read_text(encoding="ascii")


def test_it_provides_the_apps_own_python_312_when_none_is_there(bat_text):
    """v0.7.0 portable layout: stage 0 downloads the pinned standalone 3.12 into the app's folder (never an install on
    the computer, never winget); test_bootstrap_host.py pins the details."""
    stage0 = _stage0()
    assert "bootstrap_host.ps1" in bat_text
    assert "$PyVersion = '3.12.15'" in stage0 and "install_only.tar.gz" in stage0
    assert "winget" not in stage0 and "python.org/ftp" not in stage0


def test_the_unpacked_python_is_proved_at_its_final_place_not_trusted_from_the_archive(bat_text):
    """Unpacking is not proof: the interpreter is run where the app will use it, after uv installed it there (v0.8.2
    Phase 4: uv unpacks the verified archive into env/python (v0.9.0 P03-B); stage 0 then runs it)."""
    stage0 = _stage0()
    installed_at = stage0.index("Install-Managed ($stale -or (Test-Path -LiteralPath $PyHome))")
    proved_at = stage0.index("$python = Test-Python", installed_at)
    assert installed_at < proved_at
    assert stage0.index("if (-not $python) {", proved_at) < stage0.index("Write-Result $python", proved_at)


def test_the_located_interpreter_is_what_runs_the_bootstrap(bat_text):
    assert '"%PYCMD%" "%BOOTSTRAP%"' in bat_text
    assert r"set \"BOOTSTRAP=src\act\runtime\bootstrap\__main__.py\"".replace("\\\"", '"') \
        in bat_text or "BOOTSTRAP=src\\act\\runtime\\bootstrap\\__main__.py" in bat_text
    # P04-B/C: that entry is the bootstrap's program entry; run, it runs the bootstrap's own main().
    entry = ast.parse((REPO_ROOT / "src" / "act" / "runtime" / "bootstrap" / "__main__.py").read_text(encoding="utf-8"))
    assert any(isinstance(node, ast.ImportFrom) and node.module == "act.runtime.bootstrap.cli"
               and [alias.name for alias in node.names] == ["main"] for node in entry.body)
    run = [node for node in entry.body
           if isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'"]
    assert len(run) == 1 and "main" in source_probe.calls(run[0])


def test_failing_to_obtain_python_fails_truthfully_rather_than_obscurely(bat_text):
    """The worst outcome is running ``"" bootstrap.py`` and showing a shell error."""
    tail = bat_text[bat_text.index("if not defined PYCMD (", bat_text.index("bootstrap_host.ps1")):]
    assert "The app's own Python could not be set up" in tail
    assert "python.org" not in tail  # the user is never sent to install Python on the computer
    assert "exit /b 1" in tail
    # And it must stop rather than fall through into the bootstrap call.
    assert tail.index("exit /b 1") < tail.index('"%PYCMD%" "%BOOTSTRAP%"')


def test_a_cancelled_setup_is_not_reported_as_a_failure(bat_text):
    assert '"%RC%"=="2"' in bat_text
    assert "Setup cancelled" in bat_text


def test_the_bootstrap_probes_only_the_apps_own_python(monkeypatch):
    """The same PATH-independence, on the Python side of the boundary (v0.8.2 Phase 4: the app's own uv-managed
    CPython is the only candidate; a Python merely installed on the computer -- py, PATH, the winget user-scope
    location v0.8.1 still probed -- is never a base, on either platform).

    Forced onto the Windows branch rather than skipped off it: this is a
    Windows contract, and a macOS run that quietly skipped it would stop
    protecting it.
    """
    monkeypatch.setattr(common, "IS_WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\someone\AppData\Local")
    assert not source_probe.bootstrap_defines("_candidate_interpreters"), "no discovery walk: the app's own Python is the only base"
    assert common.APP_PYTHON == uv_runner.managed_python(common.REPO_ROOT)


def test_installing_python_re_probes_even_if_winget_reports_a_problem(monkeypatch):
    """A non-zero package-manager exit is not proof the interpreter is absent (Windows installs nothing here at all)."""
    calls: list = []
    monkeypatch.setattr(shutil, "which", lambda name: "winget")
    monkeypatch.setattr(processes, "_run",
                        lambda *a, **k: calls.append(a) or _Completed(1))
    probed: list = []
    monkeypatch.setattr(base_env, "find_suitable_python",
                        lambda log, prefer_tk=True: probed.append(1) or ["python"])
    assert base_env.install_python(Log()) == ["python"]
    assert probed == [1], "the re-probe must happen regardless of the exit code"


def test_no_python_at_all_produces_a_truthful_setup_failure(monkeypatch, tmp_path):
    # v0.7.0 P04C Stage 2: run_setup always takes the engine lease beside VENV_DIR (and recovers it first; since v0.9.0
    # P01-C the common setup lock and OmniVoice's locks), so the environment it would set up is one of this test's own,
    # never the developer's real one.
    # v0.9.0 P03-C: the lease is the app folder's (REPO_ROOT), the environment env/.venv in it.
    monkeypatch.setattr(common, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(common, "VENV_DIR", tmp_path / "env" / ".venv")
    monkeypatch.setattr(base_env, "find_suitable_python", lambda log, prefer_tk=True: None)
    monkeypatch.setattr(base_env, "install_python", lambda log, prefer_tk=True: None)
    ok, message = bootstrap_first_run.run_setup(lambda step, text: None, Log())
    assert ok is False
    assert "Python 3.12 could not be found or installed" in message


class _Completed:
    def __init__(self, code: int) -> None:
        self.returncode = code
        self.stdout = ""
        self.stderr = ""


# --------------------------------------------------------------------------- #
# B. No FFmpeg on the machine
# --------------------------------------------------------------------------- #


@pytest.fixture()
def installer(monkeypatch, tmp_path):
    """Stand in for ``winget install Gyan.FFmpeg``.

    It does what a real install does and nothing more: puts a working pair in a
    package directory that is **not on PATH**, because a fresh winget install
    never is in the process that ran it. If setup only looked at PATH it would
    conclude its own install had failed.
    """
    package = tmp_path / "WinGet" / "Packages" / "Gyan.FFmpeg_x" / "ffmpeg-9.0-full_build" / "bin"
    state = {"installed": 0}

    def do_install(log):
        state["installed"] += 1
        install(package)
        monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [package])
        return True

    monkeypatch.setattr(ffmpeg_repair, "_install_ffmpeg", do_install)
    if common.IS_WINDOWS or common.IS_MAC:
        # v0.7.0 portable layout: on Windows the app installs only its own pinned build, into files/bin, and pins it
        # (ffmpeg_portable.acquire does that through ffmpeg_health). The stand-in does exactly that much. v0.8.x P1A:
        # a Mac does the same through its own route (ffmpeg_portable.acquire_macos; D2/D3, no Homebrew).
        package = ffmpeg_health.portable_root() / "9.0.1" / "bin"

        def own_build(log):
            state["installed"] += 1
            install(package)
            ffmpeg_health.establish(log)
            return True

        monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows" if common.IS_WINDOWS
                            else "_download_portable_ffmpeg_macos", own_build)
        monkeypatch.setattr(shutil, "which", lambda name: None)
        state["package"] = package
        return state
    # PRE-PLAN-6 Phase 5 chooses the route before calling the installer, and it
    # chooses on ``shutil.which``. These tests deliberately empty or poison
    # PATH, so say plainly that this machine has a package manager rather than
    # letting the answer fall out of a PATH the test is manipulating for an
    # unrelated reason.
    monkeypatch.setattr(shutil, "which",
                        lambda name: f"/usr/bin/{name}"
                        if name in ("winget", "brew") else None)
    # The repo-local fallback now sits behind the installer instead of inside
    # it. It exists and delivers nothing, so these tests still prove that the
    # package-manager route is what succeeded.
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: False)
    state["package"] = package
    return state


@pytest.fixture()
def no_package_manager(monkeypatch):
    """A machine with neither winget nor brew, and no repo-local build either."""
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        lambda log: False)
    # v0.8.x P1A D3: a Mac's own-build route, which now has an adopted build to fetch.
    monkeypatch.setattr(ffmpeg_repair, "_download_portable_ffmpeg_macos",
                        lambda log: False)


def test_an_empty_machine_is_not_reported_as_ready(monkeypatch,
                                                   no_package_manager):
    monkeypatch.setattr(ffmpeg_repair, "_install_ffmpeg", lambda log: False)
    assert ffmpeg_repair.ensure_ffmpeg(Log()) is False
    assert ffmpeg_health.pinned_pair() is None


def test_setup_installs_ffmpeg_itself_and_pins_the_result(monkeypatch, installer):
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(
                            ok=True, version_text="ffmpeg version 9.0"))
    log = Log()
    assert ffmpeg_repair.ensure_ffmpeg(log) is True
    assert installer["installed"] == 1
    pinned = ffmpeg_health.pinned_pair()
    assert pinned is not None
    assert pinned.directory == installer["package"]


def test_the_installed_pair_is_found_even_though_path_never_refreshed(
        monkeypatch, installer):
    """The install lands off-PATH, which is the realistic case."""
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(ok=True))
    ffmpeg_repair.ensure_ffmpeg(Log())
    assert os.environ.get("PATH", "") == ""
    assert ffmpeg_health.pinned_pair().directory == installer["package"]


def test_both_halves_of_the_installed_pair_are_executed(monkeypatch, installer):
    executed: list = []

    def watching(pair, runner=None):
        executed.append(pair.ffmpeg.as_path)
        executed.append(pair.ffprobe.as_path)
        return ffmpeg_health.Proof(ok=True)

    monkeypatch.setattr(ffmpeg_health, "prove_pair", watching)
    ffmpeg_repair.ensure_ffmpeg(Log())
    # Every proof runs both halves (the Windows route proves while pinning and again before use).
    assert executed and len(executed) % 2 == 0
    assert all(a.name.startswith("ffmpeg") and b.name.startswith("ffprobe")
               for a, b in zip(executed[::2], executed[1::2]))


def test_an_install_that_still_does_not_run_is_reported_as_failure(
        monkeypatch, installer):
    """Installing something is not the same as having something that works."""
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(
                            ok=False, detail="blocked", failed="ffprobe"))
    log = Log()
    assert ffmpeg_repair.ensure_ffmpeg(log) is False
    assert ("installed but did not prove" if common.IS_WINDOWS or common.IS_MAC
            else "no pair here could be proved") in log.text
    assert ffmpeg_health.pinned_pair() is None


def test_setup_does_not_reinstall_when_a_healthy_pair_already_exists(
        monkeypatch, tmp_path, installer):
    directory = install(tmp_path / "already-good")
    monkeypatch.setenv("PATH", str(directory))
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(ok=True))
    assert ffmpeg_repair.ensure_ffmpeg(Log()) is True
    assert installer["installed"] == 0


def test_windows_never_installs_ffmpeg_on_the_computer_only_the_apps_own_pinned_build():
    """v0.7.0 portable layout: no WinGet (or any other) install on Windows; the app's own stable, pinned Gyan build
    (ffmpeg_portable, verified by SHA-256) is the Windows route, into files/bin. A moving nightly cannot accumulate the
    reputation an unsigned build needs, so the pin stays a stable release (test_ffmpeg_portable.py)."""
    source = source_probe.bootstrap_source()
    assert '"winget", "install"' not in source.replace("'", '"')
    original = common.IS_WINDOWS
    try:
        common.IS_WINDOWS = True
        assert ffmpeg_repair._package_manager_route() is None
        assert ffmpeg_repair._install_ffmpeg(Log()) is False
    finally:
        common.IS_WINDOWS = original

    order = source_probe.call_order(
        source_probe.function("act/runtime/bootstrap/ffmpeg_repair.py", "repair_ffmpeg"),
        ("_install_ffmpeg", "_download_portable_ffmpeg_windows"))
    assert order == ["_install_ffmpeg", "_download_portable_ffmpeg_windows"]


def test_the_user_is_never_told_to_fetch_ffmpeg_before_using_the_app():
    """A manual-download instruction may only ever be a last-resort message.

    It must not appear anywhere that a normal first run would reach.

    Phase 6 restated this as AST. The slice it replaced happened to span
    ``run_setup`` only because ``_install_ffmpeg`` was defined after it; Phase 5
    moved that function, and the slice silently began covering a different range
    of the file while still passing.
    """
    setup = source_probe.function("act/runtime/bootstrap/first_run.py", "run_setup")
    strings = source_probe.code_strings(setup)
    links = [text for text in strings if "ffmpeg.org/download" in text]

    if links:
        assert any("could not be installed automatically" in text
                   for text in strings), (
            "a download link may only follow an automatic-install failure")


# --------------------------------------------------------------------------- #
# C. A blocked FFmpeg is already installed
# --------------------------------------------------------------------------- #


@pytest.fixture()
def blocked(monkeypatch, tmp_path):
    """The Phase 15 machine, reduced: something named ffmpeg that will not run."""
    directory = install(tmp_path / "blocked-ffmpeg")
    monkeypatch.setenv("PATH", str(directory))
    return directory


def test_a_blocked_installation_does_not_count_as_ready(monkeypatch, blocked,
                                                       no_package_manager):
    monkeypatch.setattr(ffmpeg_repair, "_install_ffmpeg", lambda log: False)
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(
                            ok=False, detail="WinError 4551", failed="ffprobe"))
    assert ffmpeg_repair.ensure_ffmpeg(Log()) is False


def test_setup_still_installs_rather_than_giving_up_because_ffmpeg_exists(
        monkeypatch, blocked, installer):
    """The heart of it: a broken machine must not be worse off than an empty one.

    ``ensure_ffmpeg`` used to return ``True`` the moment ``shutil.which`` found
    anything, so a blocked installation stopped setup from ever installing a
    working one.
    """
    healthy = installer["package"]

    def prove(pair, runner=None):
        ok = os.path.normcase(str(pair.directory)) == os.path.normcase(str(healthy))
        return ffmpeg_health.Proof(ok=ok, detail="WinError 4551",
                                   failed="" if ok else "ffprobe")

    monkeypatch.setattr(ffmpeg_health, "prove_pair", prove)
    assert ffmpeg_repair.ensure_ffmpeg(Log()) is True
    assert installer["installed"] == 1, "setup gave up instead of installing"
    assert ffmpeg_health.pinned_pair().directory == healthy


def test_the_new_pair_wins_even_though_the_blocked_one_is_earlier_on_path(
        monkeypatch, blocked, installer):
    healthy = installer["package"]

    def prove(pair, runner=None):
        return ffmpeg_health.Proof(
            ok=os.path.normcase(str(pair.directory)) == os.path.normcase(str(healthy)))

    monkeypatch.setattr(ffmpeg_health, "prove_pair", prove)
    ffmpeg_repair.ensure_ffmpeg(Log())

    # The blocked directory is still first on PATH, and still loses.
    assert os.environ["PATH"].startswith(str(blocked))
    pinned = ffmpeg_health.pinned_pair()
    assert pinned.directory == healthy
    assert pinned.ffmpeg.as_path.parent == pinned.ffprobe.as_path.parent


def test_the_blocked_candidate_is_not_executed_again_after_the_install(
        monkeypatch, blocked, installer):
    """One security notification per broken installation, not one per attempt."""
    healthy = installer["package"]
    seen: list = []

    def prove(pair, runner=None):
        seen.append(os.path.normcase(str(pair.directory)))
        return ffmpeg_health.Proof(
            ok=os.path.normcase(str(pair.directory)) == os.path.normcase(str(healthy)))

    monkeypatch.setattr(ffmpeg_health, "prove_pair", prove)
    ffmpeg_repair.ensure_ffmpeg(Log())
    assert seen.count(os.path.normcase(str(blocked))) == 1, seen


def test_a_later_launch_does_not_probe_the_blocked_installation_at_all(
        monkeypatch, blocked, installer):
    healthy = installer["package"]
    monkeypatch.setattr(ffmpeg_health, "prove_pair",
                        lambda pair, runner=None: ffmpeg_health.Proof(
                            ok=os.path.normcase(str(pair.directory))
                            == os.path.normcase(str(healthy))))
    ffmpeg_repair.ensure_ffmpeg(Log())

    seen: list = []

    def prove(pair, runner=None):
        seen.append(os.path.normcase(str(pair.directory)))
        return ffmpeg_health.Proof(ok=True)

    monkeypatch.setattr(ffmpeg_health, "prove_pair", prove)
    assert ffmpeg_repair.ensure_ffmpeg_ready_for_launch().ready is True
    assert seen == [os.path.normcase(str(healthy))], seen


def test_nothing_in_the_setup_path_weakens_a_security_policy():
    """**Structural.** The one thing this must never buy readiness with."""
    # P04-B/C: scripts/shared/{bootstrap,ffmpeg_health,ffmpeg_utils}.py moved into the package; the bootstrap's new
    # program entry (what the launcher runs) is on the setup path too.
    for name in ("runtime/bootstrap/__main__.py", *(relative.removeprefix("act/") for relative in
                                                    source_probe.BOOTSTRAP_MODULES), "media/ffmpeg/health.py",
                 "media/ffmpeg/utils.py"):
        source = (REPO_ROOT / "src" / "act" / name).read_text(encoding="utf-8")
        lowered = source.lower()
        for banned in ("unblock-file", "zone.identifier", "set-mppreference",
                       "add-mppreference", "exclusionpath", "icacls",
                       "verifiedandreputablepolicystate", "smartscreenenabled"):
            assert banned not in lowered, (name, banned)


def test_the_setup_bat_installs_no_security_change(bat_text):
    lowered = bat_text.lower()
    for banned in ("unblock-file", "set-mppreference", "exclusionpath",
                   "icacls", "attrib -r", "reg add"):
        assert banned not in lowered, banned
