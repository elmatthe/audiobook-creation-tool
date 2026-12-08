"""v0.6.7 checkpoint B1 (Plan 01B) — the layout after ``scripts/Universal`` was lifted to ``scripts``.

The relocation changed no behaviour, only where the application's packages live: ``shared``, ``tts``, the tool packages (then one
``mp3_tools`` package, split into ``mp3``, ``m4b`` and ``artwork`` by checkpoint B2) and ``launcher.py`` moved up one level and ``scripts/`` became the import root. Every module that derives the repository root
from its own location (several must, because they run before the virtual environment exists) lost one ``.parent``.
These canaries make that class of mistake loud: every derivation has to land on the same folder, the entry point and the
launchers have to name files that exist, no tracked file may name the old layout, and the module maps in the READMEs
have to match the tree. (B1 also added a warning-only notice about a leftover ``scripts/Universal``; v0.9.0 P02-A
retired it, and the canaries below now pin that a launch never looks at, reports or touches such a folder.)
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import gate_locator

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS = REPO_ROOT / "scripts"

#: Tracked files that may name ``scripts/Universal`` because they are about the move itself.
OLD_LAYOUT_ALLOWED = {
    "files/dev-tools/speech_characterization.py",   # discovers whichever layout it is run against
    "files/tests/test_speech_characterization.py",  # its docstring says the goldens predate the move
    "files/tests/test_layout_canary.py",            # this file
    "scripts/shared/bootstrap.py",                  # the note on the retired leftover-folder warning names it
}
CODE_SUFFIXES = {".py", ".toml", ".bat", ".command", ".txt", ".cfg", ".ini"}
#: v0.8.2 Phase 6 retired the pip-era package lists that also stood here (requirements.txt and its two hash locks,
#: qwen3-requirements.txt, qwen3-artifacts.json): the base project is the root pyproject.toml + uv.lock, each engine's
#: is under tts/engines/.
TOP_LEVEL_SCRIPTS = {"launcher.py", "README.md"}
PACKAGES = ("shared", "tts", "mp3", "m4b", "artwork")
#: Sub-packages whose modules their parent package README also maps (B2 split ``m4b`` by tool).
README_SUBPACKAGES = {"m4b": ("converter", "maker", "metadata")}


def git_lines(*args: str) -> list[str]:
    result = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        pytest.skip(f"not a git checkout ({result.stderr.strip()[:80]})")
    return [line for line in result.stdout.split("\0" if "-z" in args else "\n") if line]


# --------------------------------------------------------------------------- #
# One repository root, however each module derives it
# --------------------------------------------------------------------------- #
def derived_roots() -> dict[str, Path]:
    from shared import bootstrap, cleanup_state, cleanup_worker, ffmpeg_health, ffmpeg_portable, paths, release
    from tts import kokoro_synth
    from tts import runtime_support

    verify = gate_locator.load_gate("act_verify_canary")
    return {
        "shared.paths": paths.REPO_ROOT, "shared.bootstrap": bootstrap.REPO_ROOT,
        "shared.ffmpeg_health": ffmpeg_health.REPO_ROOT, "shared.ffmpeg_portable": ffmpeg_portable.REPO_ROOT,
        "shared.release": release.REPO_ROOT, "shared.cleanup_state": cleanup_state.default_repo_root(),
        "shared.cleanup_worker": cleanup_worker.repository_root(), "tts.runtime_support": runtime_support.repo_root(),
        # tts.chatterbox_synth's root search went with that module in v0.9.0 P01-D; Kokoro's own derivation is checked.
        "tts.kokoro_synth": kokoro_synth._repo_root(), "verify": verify.REPO_ROOT,
    }


def test_every_module_that_derives_the_repository_root_lands_on_the_same_folder():
    for name, root in derived_roots().items():
        assert Path(root).resolve() == REPO_ROOT.resolve(), f"{name} derives {root}, not {REPO_ROOT}"


def test_the_fallback_root_of_the_engine_root_search_is_the_same_folder(monkeypatch):
    """It searches the parents for a folder holding ``scripts`` and ``files``; only the fallback is depth-dependent.
    (``runtime_support`` holds what was ``qwen3_runtime``'s root search; that module was removed in v0.9.0 P01-C. The
    second search, ``chatterbox_synth``'s, went with that module in v0.9.0 P01-D.)"""
    from tts import runtime_support

    monkeypatch.setattr(Path, "is_dir", lambda self: False)  # the search finds nothing, so the fallback answers
    assert Path(runtime_support.repo_root()).resolve() == REPO_ROOT.resolve()


def test_the_repository_root_agrees_with_git():
    top = git_lines("rev-parse", "--show-toplevel")[0]
    assert Path(top).resolve() == REPO_ROOT.resolve()


def test_scripts_is_the_import_root_and_the_packages_import_under_their_plain_names():
    from shared import bootstrap, cleanup_worker, paths, release

    verify = gate_locator.load_gate("act_verify_canary")
    for label, value in (("paths.SCRIPTS_DIR", paths.SCRIPTS_DIR), ("bootstrap.SCRIPTS_DIR", bootstrap.SCRIPTS_DIR),
                         ("release.SCRIPTS_DIR", release.SCRIPTS_DIR), ("cleanup_worker.IMPORT_ROOT", cleanup_worker.IMPORT_ROOT),
                         ("verify.IMPORT_ROOT", verify.IMPORT_ROOT)):
        assert Path(value).resolve() == SCRIPTS.resolve(), label
    assert paths.TTS_DIR == SCRIPTS / "tts" and paths.MP3_DIR == SCRIPTS / "mp3"
    assert paths.M4B_DIR == SCRIPTS / "m4b" and paths.ARTWORK_DIR == SCRIPTS / "artwork"
    assert not hasattr(paths, "MP3_TOOLS_DIR") and not (SCRIPTS / "mp3_tools" / "__init__.py").exists()
    for package in PACKAGES:
        module = importlib.import_module(package)
        assert Path(module.__file__).resolve().parent == (SCRIPTS / package).resolve(), package
    assert (SCRIPTS / "launcher.py").is_file()
    assert not (SCRIPTS / "Universal" / "launcher.py").exists()


def test_the_data_locations_did_not_move():
    from shared import paths

    assert paths.FILES_DIR == REPO_ROOT / "files" and paths.RESOURCES_DIR == REPO_ROOT / "files" / "runtime-data"
    assert not hasattr(paths, "REQUIREMENTS_FILE") and not (SCRIPTS / "requirements.txt").exists()  # retired (Phase 6)
    # The session redirects shared.paths.LOGS_DIR / SETTINGS_FILE to scratch (conftest._isolated_runtime_data), so the
    # production values are read from a fresh load of the module's own source instead of the live, redirected object.
    spec = importlib.util.spec_from_file_location("_production_paths_canary", SCRIPTS / "shared" / "paths.py")
    production = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(production)
    assert production.SETTINGS_FILE == REPO_ROOT / "files" / "runtime-data" / "settings.json"
    assert production.LOGS_DIR == REPO_ROOT / "files" / "runtime-data" / "logs"


def test_the_bundled_reference_recordings_are_where_they_were_and_bit_identical():
    """v0.8.0 (owner decision 2026-11-13): each cloned engine's own six, in its own folder -- 12 since v0.9.0 P01-C removed
    Qwen3's six, 6 since v0.9.0 P01-D removed Chatterbox Turbo's -- each bit-identical to the hash its engine pins."""
    import hashlib

    from shared import release
    from tts import omnivoice_runtime as ov

    expected = {v.reference_sha256 for v in ov.OMNIVOICE_VOICES}
    found = set()
    for relative in release.REFERENCE_ASSETS:
        path = REPO_ROOT / relative
        assert path.is_file(), relative
        found.add(hashlib.sha256(path.read_bytes()).hexdigest())
    assert found == expected and len(found) == 6


def test_whole_tree_parametrizations_see_exactly_the_application_source():
    """``scripts/`` also holds machine-local files, and until v0.7.2 held the gate; those are not application source."""
    import source_probe

    files = source_probe.application_python_files()
    relative = {p.relative_to(SCRIPTS).as_posix() for p in files}
    assert "launcher.py" in relative and "shared/paths.py" in relative and "tts/omnivoice_worker.py" in relative
    assert "project-status.py" not in relative
    assert all(r == "launcher.py" or r.split("/")[0] in PACKAGES for r in relative)
    assert not any("__pycache__" in r for r in relative)


# --------------------------------------------------------------------------- #
# Entry point and launchers
# --------------------------------------------------------------------------- #
def test_the_entry_point_and_both_launchers_name_files_that_exist():
    from shared import config

    assert config.DEFAULT_ENTRY_POINT == "scripts/launcher.py"
    entry = tomllib.loads((REPO_ROOT / "config.toml").read_text(encoding="utf-8"))["project"]["entry_point"]
    assert entry == "scripts/launcher.py" and (REPO_ROOT / entry).is_file()

    bat = (REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat").read_text(encoding="utf-8", errors="replace")
    command = (REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.command").read_text(encoding="utf-8")
    assert 'set "BOOTSTRAP=scripts\\shared\\bootstrap.py"' in bat
    assert 'BOOTSTRAP="scripts/shared/bootstrap.py"' in command
    assert "scripts/shared/close_terminal.py" in command
    for relative in ("scripts/shared/bootstrap.py", "scripts/shared/close_terminal.py"):
        assert (REPO_ROOT / relative).is_file(), relative
    assert "Universal" not in bat and "Universal" not in command


def test_until_the_move_the_shipped_application_and_its_launchers_never_reach_src():
    """v0.9.0 P04-A added ``src/act`` with the entry contract only. The release ships ``scripts/`` (``PACKAGED_TREE``) and
    no ``src/``, and both launchers start ``scripts/``, so nothing shipped may need ``src/``: no ``scripts/`` module
    imports ``act``, and neither launcher nor stage 0 names ``src``. P04-B/P04-C invert this when the application, its
    launchers and the packager move together (never one without the others: a candidate would be broken)."""
    import ast

    import source_probe
    from shared import release

    assert release.PACKAGED_TREE == "scripts" and not any(name.startswith("src") for name in release.ROOT_FILES)
    for path in source_probe.application_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        roots = {alias.name.partition(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                 for alias in node.names}
        roots |= {node.module.partition(".")[0] for node in ast.walk(tree)
                  if isinstance(node, ast.ImportFrom) and node.module and not node.level}
        assert "act" not in roots, path.relative_to(REPO_ROOT).as_posix()
    shipped_scripts = [REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat",
                       REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.command",
                       *(SCRIPTS / "shared" / name for name in ("bootstrap_host.ps1", "bootstrap_host_fallback.cmd",
                                                                "bootstrap_host_macos.sh"))]
    for path in shipped_scripts:
        text = path.read_text(encoding="utf-8", errors="replace")
        assert not re.search(r"(^|[\s\"'=/\\]|%~dp0)src[\\/]", text, re.IGNORECASE), path.name


# --------------------------------------------------------------------------- #
# The tracked tree
# --------------------------------------------------------------------------- #
def test_no_legacy_layout_folder_is_tracked_and_scripts_holds_only_the_approved_top_level():
    tracked = git_lines("ls-files", "--", "scripts")
    assert tracked
    for path in tracked:
        top = path.split("/")[1]
        assert top in TOP_LEVEL_SCRIPTS or top in PACKAGES, f"unexpected tracked path under scripts/: {path}"
        assert not path.startswith(("scripts/Universal/", "scripts/MacOS/", "scripts/Windows/")), path


def test_no_tracked_code_or_configuration_file_names_the_old_layout():
    offenders = []
    for relative in git_lines("ls-files", "-z"):
        if Path(relative).suffix.lower() not in CODE_SUFFIXES or relative in OLD_LAYOUT_ALLOWED:
            continue
        path = REPO_ROOT / relative
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if re.search(r"scripts[\\/]+Universal", text):
            offenders.append(relative)
    assert offenders == [], f"these tracked files still name scripts/Universal: {offenders}"


# --------------------------------------------------------------------------- #
# The leftover scripts/Universal notice, retired in v0.9.0 P02-A
# --------------------------------------------------------------------------- #
def snapshot(root: Path) -> dict[str, tuple[int, int]]:
    return {p.relative_to(root).as_posix(): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(root.rglob("*")) if p.is_file()}


def test_the_leftover_folder_notice_is_gone_and_a_launch_neither_reports_nor_touches_the_folder(monkeypatch, tmp_path):
    """v0.9.0 is installed in a fresh folder: nothing looks for a pre-v0.6.7 ``scripts/Universal`` any more. A launch
    with one present hands no notice to the window, writes nothing about it, and never deletes, moves or changes it."""
    from shared import bootstrap

    for retired in ("stale_layout_warning", "stale_layout_notice", "_scan_stale_layout", "STALE_LAYOUT_SCAN_LIMIT",
                    "STARTUP_NOTICE_ENV"):
        assert not hasattr(bootstrap, retired), retired
    old = tmp_path / "repo" / "scripts" / "Universal"
    for relative, data in {"launcher.py": b"x = 1\n", "shared/paths.py": b"y = 2\n", "data.json": b"{}"}.items():
        (old / relative).parent.mkdir(parents=True, exist_ok=True)
        (old / relative).write_bytes(data)
    before = snapshot(tmp_path / "repo")
    interpreter = tmp_path / "python.exe"
    interpreter.write_bytes(b"")
    target = tmp_path / "launcher.py"
    target.write_text("#", encoding="utf-8")
    spawned, lines = [], []

    class Log:
        def line(self, text):
            lines.append(text)

    class Running:
        def poll(self):
            return None

    monkeypatch.setattr(bootstrap, "REPO_ROOT", tmp_path / "repo")
    monkeypatch.setattr(bootstrap, "venv_python", lambda windowed=False: interpreter)
    monkeypatch.setattr(bootstrap, "_launch_target", lambda: target)
    monkeypatch.setattr(bootstrap, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(bootstrap, "_LAUNCH_GRACE_SECONDS", 0)
    monkeypatch.setattr(bootstrap, "_ffmpeg_in_bin", lambda: None)
    monkeypatch.delenv("ACT_STARTUP_NOTICE", raising=False)
    monkeypatch.setattr(bootstrap.subprocess, "Popen", lambda argv, **kwargs: spawned.append((argv, kwargs)) or Running())
    # v0.9.0 P02-B-R2: the window's process starts only on an environment this copy recorded; this test's subject is
    # the leftover folder, so its stand-in environment is treated as one (nothing is run: Popen is stood in for).
    monkeypatch.setattr(bootstrap, "execution_problem", lambda: "")
    assert bootstrap.launch_gui(Log()) is True
    assert "ACT_STARTUP_NOTICE" not in spawned[0][1]["env"]
    assert not any("Universal" in line for line in lines)
    assert snapshot(tmp_path / "repo") == before, "the leftover folder was touched"


# --------------------------------------------------------------------------- #
# The README module maps cannot rot
# --------------------------------------------------------------------------- #
README_PATH = re.compile(r"`([A-Za-z0-9_./\-]+\.(?:py|json|md|txt))`")


def readme(relative: str) -> str:
    return (SCRIPTS / relative).read_text(encoding="utf-8")


@pytest.mark.parametrize("package", PACKAGES)
def test_each_package_readme_names_every_module_and_only_real_files(package):
    text = readme(f"{package}/README.md")
    mentioned = set(README_PATH.findall(text))
    for token in mentioned:
        target = (SCRIPTS / package / token).resolve()
        assert target.is_file(), f"{package}/README.md names {token}, which does not exist"
    names = {Path(token).name for token in mentioned}
    folders = [SCRIPTS / package, *(SCRIPTS / package / sub for sub in README_SUBPACKAGES.get(package, ()))]
    modules = {p.name for folder in folders for p in folder.glob("*.py") if p.name != "__init__.py"}
    missing = sorted(modules - names)
    assert not missing, f"{package}/README.md does not mention: {missing}"


def test_the_top_level_readme_names_real_files_and_every_launcher_tool():
    text = readme("README.md")
    for token in README_PATH.findall(text):
        candidates = [SCRIPTS / token, REPO_ROOT / token]
        assert any(c.is_file() for c in candidates), f"scripts/README.md names {token}, which does not exist"
    sys.path.insert(0, str(SCRIPTS))
    try:
        import launcher
    finally:
        sys.path.remove(str(SCRIPTS))
    for spec in launcher.TOOLS:
        entry = spec.module.replace(".", "/") + ".py"
        assert f"`{entry}`" in text, f"scripts/README.md does not point to {entry} for {spec.label}"
