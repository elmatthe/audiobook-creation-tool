"""Standalone launcher tests are contained, whatever the import order (v0.6.7 closure review, ACT67-CLR-004).

``test_launcher_smoke.py`` builds the real ``LauncherApp``, which starts the application logger, and the logger prunes old
session logs down to ``logging.max_sessions``. The suite redirects ``act.core.paths.LOGS_DIR`` to scratch, but used to do so
only if ``act.core.paths`` had already been imported by something else -- true in a full run, false when the file runs on
its own. Run alone, startup then pruned the developer's REAL logs (and the first smoke test rewrote the real settings).

Proving that against the real checkout would repeat the damage, so everything here happens in a DISPOSABLE checkout: a
copy of ``src/act/`` plus the suite's configuration, conftest, helpers and the launcher test (laid out as ``tests/`` is
since v0.9.0 P04-D), seeded with synthetic logs and settings, run by a fresh interpreter in
which ``act.core.paths`` has not been imported. Nothing here reads or writes the real ``files/runtime-data``.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS = REPO_ROOT / "tests"
SEEDED_LOGS = 45  # comfortably more than the default retention (30), so pruning has something to delete
SETTINGS_BYTES = b'{"last_tool": "mp3_tool", "marker": "synthetic-settings-do-not-touch"}'

# A fresh interpreter, with the precondition the audit named stated and checked before pytest starts.
CHILD = (
    "import sys\n"
    "assert 'act.core.paths' not in sys.modules and 'act.core.logging_setup' not in sys.modules\n"
    "import pytest\n"
    "sys.exit(pytest.main(sys.argv[1:]))\n"
)


def _tk_works_here() -> bool:
    # Independent of the production proof on purpose, so a weakened proof cannot skip the test that judges it.
    return subprocess.run([sys.executable, "-c", "import tkinter; r = tkinter.Tk(); r.withdraw(); r.destroy()"],
                          capture_output=True, timeout=60).returncode == 0


needs_tk = pytest.mark.skipif(not _tk_works_here(), reason="no working Tk/display for this interpreter")


def _snapshot(folder: Path) -> dict[str, tuple[int, int, str]]:
    """Every file under *folder*: relative path -> (size, mtime_ns, sha256). Missing folder -> empty."""
    result = {}
    if folder.exists():
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                stat = path.stat()
                result[path.relative_to(folder).as_posix()] = (
                    stat.st_size, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
    return result


def _disposable_checkout(root: Path, *, settings: bytes | None) -> Path:
    """A throwaway repo root holding the application code, the launcher test, and seeded synthetic runtime data."""
    copy = root / "checkout"
    shutil.copytree(REPO_ROOT / "src", copy / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (copy / "files" / "config").mkdir(parents=True)  # v0.9.0 P04-E: the shipped defaults' place
    shutil.copy2(REPO_ROOT / "files" / "config" / "config.toml", copy / "files" / "config" / "config.toml")
    # v0.9.0 P04-D: the suite's one configuration, its conftest, the helpers conftest imports and the launcher test, each
    # where it lives in tests/ (the configuration's pythonpath names the helpers' and the tests' folders).
    for relative in ("pytest.ini", "conftest.py", "support/cache_sandbox.py", "support/gate_session_probe.py",
                     "support/tk_gate.py", "app/test_launcher_smoke.py"):
        (copy / "tests" / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TESTS / relative, copy / "tests" / relative)
    # conftest.py installs the routine guard first; the guard and the marker contract it loads (v0.8.2 simplification).
    for relative in ("tests/support/routine_effects.py", "files/dev-work/verification-gate/helpers/routine_context.py"):
        (copy / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, copy / relative)
    logs = copy / "files" / "runtime-data" / "logs"
    logs.mkdir(parents=True)
    for index in range(SEEDED_LOGS):
        (logs / f"session_2001-01-01_{index:06d}.log").write_text(f"synthetic log {index}\n", encoding="utf-8")
    if settings is not None:
        (copy / "files" / "runtime-data" / "settings.json").write_bytes(settings)
    return copy


def _run_smoke(copy: Path, basetemp: Path) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-c", CHILD, "tests/app/test_launcher_smoke.py", "-q", "-p", "no:cacheprovider",
         "--basetemp", str(basetemp)],
        cwd=copy, env=env, capture_output=True, text=True, timeout=600)


@needs_tk
@pytest.mark.parametrize("settings", [SETTINGS_BYTES, None], ids=["existing-settings", "absent-settings"])
def test_standalone_launcher_tests_leave_real_runtime_data_alone(tmp_path, settings):
    copy = _disposable_checkout(tmp_path, settings=settings)
    runtime = copy / "files" / "runtime-data"
    before = _snapshot(runtime)
    assert len([p for p in before if p.startswith("logs/")]) == SEEDED_LOGS

    done = _run_smoke(copy, tmp_path / "pytest-base")
    output = done.stdout + done.stderr

    assert done.returncode == 0, output
    assert " passed" in output and " failed" not in output and " error" not in output, output
    after = _snapshot(runtime)
    lost = sorted(set(before) - set(after))
    assert lost == [], f"{len(lost)} existing log/settings file(s) were deleted by the standalone run: {lost[:3]}"
    assert after == before, "the standalone run created or modified files under the (disposable) runtime-data"
    if settings is None:
        assert not (runtime / "settings.json").exists(), "an absent settings file was created outside test scratch"
    else:
        assert (runtime / "settings.json").read_bytes() == SETTINGS_BYTES


@needs_tk
def test_the_standalone_run_builds_all_six_panels(tmp_path):
    copy = _disposable_checkout(tmp_path, settings=SETTINGS_BYTES)
    done = _run_smoke(copy, tmp_path / "pytest-base")
    assert done.returncode == 0, done.stdout + done.stderr
    # The test that builds the six real panels ran, and passed, in the isolated checkout.
    verbose = subprocess.run(
        [sys.executable, "-c", CHILD, "tests/app/test_launcher_smoke.py::test_all_six_tools_build_without_error_panels",
         "-v", "-p", "no:cacheprovider", "--basetemp", str(tmp_path / "pytest-base-2")],
        cwd=copy, env={k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")},
        capture_output=True, text=True, timeout=600)
    assert "test_all_six_tools_build_without_error_panels PASSED" in verbose.stdout, verbose.stdout + verbose.stderr


# --------------------------------------------------------------------------- #
# What the redirect cannot reach, a guard has to see
# --------------------------------------------------------------------------- #
#: Each writes the disposable checkout's "real" runtime data in a way the session's redirect of ``act.core.paths`` cannot stop: by a
#: literal path, from a child interpreter (the redirect is per process), and during import, before any fixture has run.
_ROOTS = "from pathlib import Path\nimport subprocess, sys\nCHECKOUT = Path(__file__).resolve().parents[2]\n"
_CHILD_SETTINGS = ("import sys; sys.path.insert(0, sys.argv[1]); from act.core import settings; "
                   "assert settings.set('from_a_child', True)")
_CHILD_FILE = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('from a child', encoding='utf-8')"
_WRITERS = {
    "settings-by-literal-path": (
        "the real settings file",
        "def test_it():\n    (CHECKOUT / 'files/runtime-data/settings.json').write_text('{}', encoding='utf-8')\n"),
    "settings-by-a-child": (
        "the real settings file",
        f"def test_it():\n    subprocess.run([sys.executable, '-c', {_CHILD_SETTINGS!r}, str(CHECKOUT / 'src')], check=True)\n"),
    "other-runtime-data-by-a-child": (
        "the real runtime data",
        f"def test_it():\n    subprocess.run([sys.executable, '-c', {_CHILD_FILE!r}, "
        "str(CHECKOUT / 'files/runtime-data/marker.json')], check=True)\n"),
    "settings-during-import": (
        "the real runtime data",
        "sys.path.insert(0, str(CHECKOUT / 'src'))\nfrom act.core import settings\nassert settings.set('at_import', True)\n\n"
        "def test_it():\n    pass\n"),
}


@pytest.mark.parametrize("name", sorted(_WRITERS))
def test_a_write_to_real_runtime_data_fails_the_run_whoever_makes_it(tmp_path, name):
    guard, body = _WRITERS[name]
    copy = _disposable_checkout(tmp_path, settings=SETTINGS_BYTES)
    (copy / "tests" / "app" / "test_writer.py").write_text(_ROOTS + body, encoding="utf-8", newline="\n")
    runtime = copy / "files" / "runtime-data"
    before = _snapshot(runtime)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run([sys.executable, "-c", CHILD, "tests/app/test_writer.py", "-q", "-p", "no:cacheprovider",
                           "--basetemp", str(tmp_path / "pytest-base")], cwd=copy, env=env, capture_output=True, text=True, timeout=300)
    output = done.stdout + done.stderr
    assert _snapshot(runtime) != before, "this control wrote nothing, so it proves nothing"
    assert done.returncode != 0, output
    assert "mutated real production state" in output and guard in output, output
