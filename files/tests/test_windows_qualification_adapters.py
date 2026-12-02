"""v0.8.2 Phase 9B-1, independent findings 9A-01 and 9A-06: the Windows qualification adapters against the current runtime
and packager.

``qualification/fresh_windows.py`` (with its child ``fresh_copy.py``) and ``qualification/optional_engines.py`` are judged
here with inert layouts, synthetic committed trees and stand-ins for the production setup runner: nothing is downloaded,
installed, packaged into ``dist/``, launched or synthesised, and no real setup, engine or desktop run happens. Each runner is
loaded from its file; the decisions under test are its own functions, never a copy of them. What these tests cannot show --
the real fresh install, the real stop of a real ``uv sync``, the real engines -- stays owed to the native qualification runs.

Every test runs on every platform (no skip): the adapters' decisions are pure, and the paths they judge are built with the
application's own helpers.
"""

from __future__ import annotations

import ast
from copy import copy as copy_zip_info
import contextlib
import ctypes
import functools
import importlib.util
import json
import re
import os
import sys
import threading
import time
import zipfile
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace

import pytest

from gate_locator import GATE_DIR, REPO_ROOT, load_gate

QUALIFICATION = GATE_DIR / "qualification"
POLICY = json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"act_9b1_{name}", QUALIFICATION / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def fw():
    return _load("fresh_windows")


@pytest.fixture(scope="module")
def fc():
    return _load("fresh_copy")


@pytest.fixture(scope="module")
def oe():
    return _load("optional_engines")


# =========================================================================== 9A-01: the retired interfaces are gone
def test_the_fresh_windows_runner_uses_the_current_packager_and_none_of_the_retired_interfaces(fw):
    """The runner reached ``release._uncommitted_changes``, ``_write_archive`` and ``_validate_archive`` and required the retired
    ``scripts/requirements.txt``. It must use the packager's supported interfaces instead, each of which exists."""
    from shared import release

    source = (QUALIFICATION / "fresh_windows.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    used = {node.attr for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "release"}
    retired = {"_uncommitted_changes", "_write_archive", "_validate_archive"}
    assert not used & retired, used & retired
    assert {"uncommitted_changes", "resolve_commit", "select", "write_archive", "validate_archive", "committed_version",
            "candidate_dir_name", "verify_pair"} <= used
    assert all(hasattr(release, name) for name in used), sorted(name for name in used if not hasattr(release, name))
    documents = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
    constants = {node.value for node in ast.walk(tree)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in documents}
    assert not any("requirements.txt" in value for value in constants), "the retired requirements file is required nowhere"
    child = (QUALIFICATION / "fresh_copy.py").read_text(encoding="utf-8")
    assert "--stop-after-pip" not in child and "--stop-at-base-sync" in child


# =========================================================================== 9A-01: stage 0's answer
def _copy_with_managed(root: Path, name: str = "Audiobook Creation Tool") -> tuple[Path, Path]:
    from shared import app_python

    copy = root / name
    python = app_python.managed(copy, platform="win32")
    python.parent.mkdir(parents=True)
    python.write_bytes(b"MZ")
    (copy / "scripts").mkdir()
    return copy, python


def _answer(copy: Path, python: Path) -> str:
    return str(PureWindowsPath(*python.relative_to(copy).parts))  # files\runtime-data\uv\python\<build>\python.exe


@pytest.mark.parametrize("folder", ["Audiobook Creation Tool", "Kopie ä ü 本 copy"], ids=["spaces", "unicode"])
def test_stage_zero_answer_is_resolved_against_the_extracted_copy_whatever_the_working_directory(fw, tmp_path, monkeypatch, folder):
    copy, python = _copy_with_managed(tmp_path, folder)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    answer = _answer(copy, python)
    for where in (elsewhere, copy, copy / "scripts"):
        monkeypatch.chdir(where)
        resolved, why = fw.resolve_stage_zero(copy, answer + "\r\n")
        assert why == "" and resolved is not None and resolved.is_absolute(), (where, why)
        assert os.path.normcase(str(resolved)) == os.path.normcase(os.path.abspath(python)), where
    monkeypatch.chdir(elsewhere)
    assert not Path(answer.replace("\\", os.sep)).exists(), "the answer, read against the runner's folder, names nothing"
    resolved, why = fw.resolve_stage_zero(copy, f'"{os.path.abspath(python)}"')
    assert why == "" and os.path.normcase(str(resolved)) == os.path.normcase(os.path.abspath(python)), "an absolute answer"


@pytest.mark.parametrize("case, fragment", [
    ("empty", "named no interpreter"),
    ("two lines", "not one path"),
    ("climbs out", "climbs out"),
    ("earlier interpreter", "not the copy's own managed interpreter"),
    ("unrelated interpreter", "not the copy's own managed interpreter"),
    ("another copy's", "not the copy's own managed interpreter"),
    ("missing", "is missing"),
], ids=["empty", "two-lines", "climbs-out", "earlier-interpreter", "unrelated-interpreter", "another-copy", "missing"])
def test_stage_zero_refuses_anything_but_the_copys_own_present_managed_interpreter(fw, tmp_path, case, fragment):
    from shared import app_python

    copy, python = _copy_with_managed(tmp_path)
    if case == "empty":
        answer = "  \r\n"
    elif case == "two lines":
        answer = _answer(copy, python) + "\nC:\\Windows\\py.exe"
    elif case == "climbs out":
        answer = "files\\..\\..\\elsewhere\\python.exe"
    elif case == "earlier interpreter":
        earlier = app_python.legacy(copy, platform="win32")
        earlier.parent.mkdir(parents=True)
        earlier.write_bytes(b"MZ")
        answer = _answer(copy, earlier)
    elif case == "unrelated interpreter":
        other = tmp_path / "system" / "python.exe"
        other.parent.mkdir()
        other.write_bytes(b"MZ")
        answer = str(other)
    elif case == "another copy's":
        _second, theirs = _copy_with_managed(tmp_path, "Another Copy")
        answer = str(theirs)
    else:
        python.unlink()
        answer = _answer(copy, python)
    resolved, why = fw.resolve_stage_zero(copy, answer)
    assert resolved is None and fragment in why, (case, why)


def test_stage_zero_refuses_normalized_traversal_and_unbalanced_quotes(fw, tmp_path):
    copy, python = _copy_with_managed(tmp_path)
    for answer in (str(python.parent / "outside" / ".." / python.name), '"' + str(python), "C:files/python.exe"):
        assert fw.resolve_stage_zero(copy, answer)[0] is None, answer


def test_seed_build_needs_the_pinned_stamp_and_full_interpreter_answer(fw, tmp_path, monkeypatch):
    from shared import uv_runner

    copy, python = _copy_with_managed(tmp_path)
    calls = []
    version = uv_runner.pins("win32").python_sys_version
    done = SimpleNamespace(returncode=0, stdout=version + "\n")

    def probe(argv, **kwargs):
        calls.append(argv)
        assert Path(argv[0]) == python and Path(argv[-1]) == python
        assert kwargs["cwd"] == copy and kwargs["timeout"] == 30
        return done

    monkeypatch.setattr(fw.subprocess, "run", probe)
    with pytest.raises(fw.common.Blocked, match="BUILD"):
        fw.seed_python_identity(copy, {})
    stamp = python.with_name("BUILD")
    stamp.write_text("other", encoding="utf-8")
    with pytest.raises(fw.common.Blocked, match="BUILD"):
        fw.seed_python_identity(copy, {})
    assert not calls
    stamp.write_text(uv_runner.PYTHON_BUILD, encoding="utf-8")
    assert fw.seed_python_identity(copy, {})["sys_version"] == version
    done.stdout = "3.12.15 on another build"
    with pytest.raises(fw.common.Blocked, match="pinned runtime"):
        fw.seed_python_identity(copy, {})
    done.stdout, done.returncode = version, 1
    with pytest.raises(fw.common.Blocked, match="exit 1"):
        fw.seed_python_identity(copy, {})


def test_stage_zero_refuses_an_interpreter_reached_through_a_link_inside_the_copy_but_not_a_copy_below_one(fw, tmp_path, monkeypatch):
    copy, python = _copy_with_managed(tmp_path)
    answer = _answer(copy, python)
    real = os.path.realpath
    target = os.path.normcase(os.path.abspath(python))

    def link_inside(path, *args, **kwargs):  # the managed folder is a link to somewhere else
        if os.path.normcase(os.path.abspath(path)) == target:
            return str(tmp_path / "outside" / "python.exe")
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os.path, "realpath", link_inside)
    resolved, why = fw.resolve_stage_zero(copy, answer)
    assert resolved is None and "link" in why, why

    base = os.path.normcase(os.path.abspath(tmp_path))

    def copy_below_a_link(path, *args, **kwargs):  # the whole temporary root is reached through a link: allowed
        absolute = os.path.abspath(path)
        if os.path.normcase(absolute).startswith(base):
            return str(tmp_path / "real-root") + absolute[len(base):]
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os.path, "realpath", copy_below_a_link)
    resolved, why = fw.resolve_stage_zero(copy, answer)
    assert why == "" and resolved is not None, why


# =========================================================================== 9A-01: the archive contract, independently
def _engine_projects() -> list[str]:
    from tts.engines import registry

    return sorted(definition.project for definition in registry.DEFINITIONS if definition.project)


def _tree(fw, version: str = "9.9.9") -> dict:
    """A synthetic committed tree shaped like the application's: what ships, what is developer-only and what never ships."""
    from shared import release

    tree = {
        "README.md": ("100644", b"read me\n"),
        "config.toml": ("100644", f'[project]\nversion = "{version}"\n\n[development]\ndeveloper_mode = false\n'.encode()),
        "LICENSE": ("100644", b"GPL-3.0\n"),
        "pyproject.toml": ("100644", f'[project]\nname = "act"\nversion = "{version}"\n'.encode()),
        "uv.lock": ("100644", b"version = 1\n"),
        ".gitattributes": ("100644", b"*.bat text eol=crlf\n*.cmd text eol=crlf\n"),
        fw.BAT: ("100644", b"@echo off\nrem the Windows launcher\n"),
        fw.MAC_LAUNCHER: ("100755", b"#!/bin/sh\n"),
        "scripts/launcher.py": ("100644", b"print('launcher')\n"),
        "scripts/shared/version.py": ("100644", f'VERSION = "{version}"\n'.encode()),
        "scripts/shared/release.py": ("100644", b"# the packager: developer only\n"),
        "scripts/tts/generate_voice_samples.py": ("100644", b"# developer only\n"),
        "scripts/shared/bootstrap_host_macos.sh": ("100755", b"#!/bin/sh\n"),
        "files/tests/test_something.py": ("100644", b"def test(): pass\n"),
        "files/plans/a-plan.md": ("100644", b"# plan\n"),
        "md-instructions/Briefing.md": ("100644", b"# briefing\n"),
    }
    for project in _engine_projects():
        tree[f"{project}/pyproject.toml"] = ("100644", f"[project]\nname = '{project}'\n".encode())
        tree[f"{project}/uv.lock"] = ("100644", b"version = 1\n")
    for name in release.REFERENCE_ASSETS:
        tree[name] = ("100644", b"RIFF" + name.encode())
    return tree


def _write(path: Path, members: dict, *, folder: str | None = None) -> Path:
    """An archive written the packager's way (``release.write_archive``), optionally with a folder entry."""
    from shared import release

    release.write_archive(path, [release.Member(name, mode, data) for name, (mode, data) in members.items()])
    if folder:
        with zipfile.ZipFile(path, "a") as bundle:
            bundle.writestr(zipfile.ZipInfo(folder), b"")
    return path


def test_the_expected_archive_is_derived_from_the_commit_alone(fw):
    from shared import release

    tree = _tree(fw)
    expected = fw.expected_members(tree)
    ships = {*fw.ROOT_FILES, fw.BAT, *release.REFERENCE_ASSETS,
             *(name for name in tree if name.startswith("scripts/") and name not in fw.DEVELOPER_ONLY)}
    assert set(expected) == ships
    assert all(f"{project}/{name}" in expected for project in _engine_projects() for name in ("pyproject.toml", "uv.lock")), \
        "the engines' own projects under scripts/tts/engines ship"
    assert expected[fw.BAT] == (0o755, b"@echo off\r\nrem the Windows launcher\r\n")
    assert expected["scripts/shared/bootstrap_host_macos.sh"][0] == 0o755 and expected["README.md"][0] == 0o644
    assert fw.MAC_LAUNCHER not in expected and not [name for name in expected if name.startswith(("files/tests", "files/plans", "md-"))]


def test_an_archive_holding_exactly_the_commits_files_passes_the_audit(fw, tmp_path):
    expected = fw.expected_members(_tree(fw))
    problems, members = fw.audit_members(_write(tmp_path / "w.zip", expected), expected)
    assert problems == [] and sorted(members) == sorted(expected)


@pytest.mark.parametrize("change, fragment", [
    ("an extra file", "not in the commit's expected set: scripts/stray.py"),
    ("a missing file", "missing: scripts/shared/version.py"),
    ("changed bytes", "differs from the commit: README.md"),
    ("the launcher not executable", "instead of 0o755: Setup_and_Run-audiobook-creation-tool.bat"),
    ("an installed engine environment", "must never ship: .venv-engines/kokoro/Lib/site.py"),
    ("the nested engine environment", "must never ship: .venv/engines/qwen3/pyvenv.cfg"),
    ("the uv package cache", "must never ship: files/runtime-data/uvc/archive-v0/x.whl"),
    ("a model", "must never ship: files/runtime-data/models/qwen3-tts/model.safetensors"),
    ("a private workspace file", "must never ship: .claude/settings.json"),
    ("compiled bytecode", "must never ship: scripts/shared/__pycache__/bootstrap.cpython-312.pyc"),
    ("a committed test", "unexpected under files/: files/tests/test_something.py"),
    ("the macOS launcher", "a kind of file that must not ship: Setup_and_Run-audiobook-creation-tool.command"),
    ("a folder entry", "a folder entry: scripts/"),
], ids=["extra", "missing", "changed", "launcher-mode", "engine-env", "nested-env", "uv-cache", "model", "private", "bytecode",
        "test-file", "macos-launcher", "folder-entry"])
def test_an_archive_that_differs_from_the_commit_in_any_way_is_refused_by_name(fw, tmp_path, change, fragment):
    tree = _tree(fw)
    expected = fw.expected_members(tree)
    members, folder = dict(expected), None
    if change == "an extra file":
        members["scripts/stray.py"] = (0o644, b"x = 1\n")
    elif change == "a missing file":
        del members["scripts/shared/version.py"]
    elif change == "changed bytes":
        members["README.md"] = (0o644, b"another readme\n")
    elif change == "the launcher not executable":
        members[fw.BAT] = (0o644, expected[fw.BAT][1])
    elif change == "a committed test":
        members["files/tests/test_something.py"] = (0o644, tree["files/tests/test_something.py"][1])
    elif change == "the macOS launcher":
        members[fw.MAC_LAUNCHER] = (0o755, tree[fw.MAC_LAUNCHER][1])
    elif change == "a folder entry":
        folder = "scripts/"
    else:
        name = fragment.split(": ", 1)[1]
        members[name] = (0o644, b"not the application")
    problems, _members = fw.audit_members(_write(tmp_path / "w.zip", members, folder=folder), expected)
    assert any(fragment in problem for problem in problems), problems


def test_independent_audit_refuses_an_identical_duplicate_and_excludes_unsanctioned_references(fw, tmp_path):
    tree = _tree(fw)
    extra = fw.REFERENCE_ROOT + "Qwen3/extra.wav"
    tree[extra] = ("100644", b"not an approved voice")
    expected = fw.expected_members(tree)
    assert extra not in expected
    path = _write(tmp_path / "duplicate.zip", expected)
    with zipfile.ZipFile(path, "a") as bundle, pytest.warns(UserWarning, match="Duplicate name"):
        bundle.writestr(copy_zip_info(bundle.getinfo("README.md")), expected["README.md"][1])
    assert "duplicate or case-colliding member: README.md" in fw.audit_members(path, expected)[0]


def test_existing_candidate_binding_rejects_a_wrong_tree_or_hash(fw, tmp_path, monkeypatch):
    import hashlib

    from shared import release

    monkeypatch.setattr(fw, "REPO", tmp_path)
    commit, version, tree = "a" * 40, "9.9.9", "b" * 40
    folder = tmp_path / "dist" / release.CANDIDATES_DIRNAME / release.candidate_dir_name(version, commit)
    digest = hashlib.sha256(b"synthetic Windows fixture").hexdigest()
    assert fw.candidate_binding(commit, version, digest, tree)[0] is None
    folder.parent.mkdir(parents=True)
    folder.write_bytes(b"occupied")
    assert fw.candidate_binding(commit, version, digest, tree)[0] is False
    folder.unlink()
    folder.mkdir()
    entries = []
    for platform in release.RELEASE_OS_NAMES:
        data = f"synthetic {platform} fixture".encode()
        name = release.archive_name(platform, version)
        (folder / name).write_bytes(data)
        entries.append({"platform": platform, "name": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    (folder / release.MANIFEST_NAME).write_text(json.dumps({
        "schema": release.MANIFEST_SCHEMA, "tag": release.release_tag(version), "version": version, "commit": commit,
        "tree": tree, "archives": entries,
    }), encoding="utf-8")
    assert fw.candidate_binding(commit, version, digest, tree)[0] is True
    assert fw.candidate_binding(commit, version, "0" * 64, tree)[0] is False
    assert fw.candidate_binding(commit, version, digest, "c" * 40)[0] is False
    (folder / release.archive_name("Windows", version)).write_bytes(b"changed underneath its manifest")
    assert fw.candidate_binding(commit, version, digest, tree)[0] is False


def test_an_expectation_that_wrongly_includes_what_never_ships_does_not_make_it_pass(fw, tmp_path):
    """Not circular: what may never ship is refused by rules of its own, even when the expectation itself is faulty."""
    expected = fw.expected_members(_tree(fw))
    faulty = dict(expected)
    for name in (".venv-engines/qwen3/Scripts/python.exe", "files/runtime-data/uvc/wheel.whl", "files/plans/a-plan.md",
                 "scripts/tts/engines/qwen3/.venv/pyvenv.cfg"):
        faulty[name] = (0o644, b"x")
    problems, _members = fw.audit_members(_write(tmp_path / "w.zip", faulty), faulty)
    for name in (".venv-engines/qwen3/Scripts/python.exe", "files/runtime-data/uvc/wheel.whl",
                 "scripts/tts/engines/qwen3/.venv/pyvenv.cfg"):
        assert f"must never ship: {name}" in problems, name
    assert "unexpected under files/: files/plans/a-plan.md" in problems


def test_the_independent_expectation_and_the_packager_agree_on_this_commit(fw):
    """Two derivations of the Windows archive of the commit checked out here -- Git's own tree (``git ls-tree``) and the packager's
    selection (``release.select``) -- hold the same members, bytes and modes, and the commit passes every archive rule."""
    from shared import release

    commit = release.resolve_commit(REPO_ROOT)
    tree = fw.committed_tree(commit, REPO_ROOT)
    expected = fw.expected_members(tree)
    selection = release.select(REPO_ROOT, commit, ["Windows"])
    assert {member.name: (member.mode, member.data) for member in selection.members["Windows"]} == expected
    files = {name: data for name, (_mode, data) in expected.items()}
    names = list(expected)
    assert not [name for name in names if fw.FORBIDDEN.search(name) or name.lower().endswith(fw.FORBIDDEN_SUFFIXES)]
    assert fw.project_problems(tree, names) == []
    assert fw.recording_problems(names, tree, files) == []
    assert fw.version_problems(files, release.committed_version(tree["scripts/shared/version.py"][1])) == []
    assert fw.launcher_problems(0o100755, files[fw.BAT], tree, names) == []


def test_the_version_is_the_commits_wherever_it_is_stated_and_never_a_fixed_one(fw):
    files = {name: data for name, (_mode, data) in fw.expected_members(_tree(fw, "9.9.9")).items()}
    assert fw.version_problems(files, "9.9.9") == []
    assert any("version.py" in problem for problem in fw.version_problems(files, "0.7.2"))
    stale = dict(files, **{"config.toml": b'[project]\nversion = "9.9.8"\n[development]\ndeveloper_mode = false\n'})
    assert any(problem.startswith("config.toml says '9.9.8'") for problem in fw.version_problems(stale, "9.9.9"))
    assert any("cannot be read" in problem for problem in fw.version_problems({k: v for k, v in files.items() if k != "pyproject.toml"}, "9.9.9"))


def test_exactly_the_sanctioned_recordings_six_per_cloned_engine_each_the_commits(fw):
    from shared import release

    tree = _tree(fw)
    tree["files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 5.wav"] = ("100644", b"RIFF extra")
    files = {name: data for name, (_mode, data) in tree.items()}
    sanctioned = list(release.REFERENCE_ASSETS)
    assert fw.recording_problems(sanctioned, tree, files) == []
    assert fw.recording_problems(sanctioned[1:], tree, files), "one missing"
    assert fw.recording_problems([*sanctioned, "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 5.wav"], tree, files), "a seventh"
    changed = dict(files, **{sanctioned[0]: b"RIFF changed"})
    assert any("not the commit's recording" in problem for problem in fw.recording_problems(sanctioned, tree, changed))


def test_the_windows_launcher_must_be_the_commits_crlf_executable_and_the_macos_one_absent(fw):
    tree = _tree(fw)
    crlf = fw.expected_members(tree)[fw.BAT][1]
    assert fw.launcher_problems(0o100755, crlf, tree, [fw.BAT]) == []
    assert fw.launcher_problems(0o100755, tree[fw.BAT][1], tree, [fw.BAT]), "LF line endings"
    assert fw.launcher_problems(0o100644, crlf, tree, [fw.BAT]), "not executable"
    assert fw.launcher_problems(None, None, tree, []), "absent"
    assert fw.launcher_problems(0o100755, crlf, tree, [fw.BAT, fw.MAC_LAUNCHER]), "the macOS launcher shipped"


def test_the_root_project_and_every_registry_engines_project_and_lock_must_be_committed_and_shipped(fw):
    tree = _tree(fw)
    names = list(fw.expected_members(tree))
    assert fw.project_problems(tree, names) == []
    lock = f"{_engine_projects()[-1]}/uv.lock"
    assert f"not committed: {lock}" in fw.project_problems({k: v for k, v in tree.items() if k != lock}, names)
    assert "not shipped: uv.lock" in fw.project_problems(tree, [name for name in names if name != "uv.lock"])
    assert f"not shipped: {lock}" in fw.project_problems(tree, [name for name in names if name != lock])


def _checkout(root: Path, tree: dict) -> Path:
    for name, (_mode, data) in tree.items():
        path = root.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for name in ("scripts/tts/epub2tts_gui.py", "scripts/shared/bootstrap.py", "scripts/shared/bootstrap_host.ps1",
                 "scripts/tts/engines/registry.py"):
        path = root.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"# present\n")
    return root


def test_the_prerequisites_are_the_current_projects_and_locks_not_the_retired_requirements_file(fw, tmp_path):
    repo = _checkout(tmp_path / "repo", _tree(fw))
    assert not (repo / "scripts" / "requirements.txt").exists()
    assert fw.prerequisites(repo) == [], "the current layout is accepted without the retired requirements file"
    lock = f"{_engine_projects()[0]}/uv.lock"
    repo.joinpath(*lock.split("/")).unlink()
    assert fw.prerequisites(repo) == [lock]
    (repo / "pyproject.toml").unlink()
    assert fw.prerequisites(repo) == ["pyproject.toml"]


# =========================================================================== 9A-01: the copy's offline arms and readiness
def _clean_offline_record() -> dict:
    return {"offline": True, "network_attempts": [], "uv_refused": [], "consent_asked": [],
            "uv_commands": [{"program": "uv.exe", "subcommand": "sync", "offline": True}],
            "authority": {"HTTP_PROXY": "http://act-offline-arm.invalid:9", "HTTPS_PROXY": "http://act-offline-arm.invalid:9",
                          "ALL_PROXY": "http://act-offline-arm.invalid:9", "NO_PROXY": ""},
            "acquisitions_refused": ["the portable FFmpeg download"], "standing_consent_refused": [True], "events": []}


@pytest.mark.parametrize("damage, fragment", [
    (lambda r: r.update(offline=False), "not run as an offline arm"),
    (lambda r: r.update(network_attempts=[{"event": "socket.connect"}]), "connections were attempted"),
    (lambda r: r.update(uv_refused=[{"subcommand": "sync"}]), "could go online was asked for"),
    (lambda r: r["uv_commands"].append({"subcommand": "sync", "offline": False}), "ran without --offline"),
    (lambda r: r.pop("uv_commands"), "no record of the uv commands"),
    (lambda r: r.pop("network_attempts"), "no audit-hook record"),
    (lambda r: r.pop("uv_refused"), "no record of refused uv commands"),
    (lambda r: r.update(consent_asked=None), "no record of the download questions"),
    (lambda r: r.pop("authority"), "no record of the proxy settings"),
    (lambda r: r["authority"].update(HTTPS_PROXY="http://127.0.0.1:9"), "a proxy that could be reached"),
    (lambda r: r.update(acquisitions_refused=None), "direct acquisition routes"),
    (lambda r: r.update(standing_consent_refused=None), "own download consent was withheld"),
    (lambda r: r.pop("events"), "no ordered record of what the step ran"),
    (lambda r: r["events"].append({"seq": 0, "consent": "download?", "answer": True, "after_uv": None}),
     "answered other than No in an offline arm"),
], ids=["online-arm", "connection", "refused-uv", "online-uv", "no-uv-record", "no-audit-record", "no-refusal-record",
        "no-consent-record", "no-authority-record", "loopback-proxy", "no-acquisition-record", "no-standing-consent-record",
        "no-events", "consented-offline"])
def test_an_offline_arm_record_passes_only_when_it_shows_nothing_could_go_online(fw, damage, fragment):
    assert fw.offline_problems(_clean_offline_record()) == []
    record = _clean_offline_record()
    damage(record)
    assert any(fragment in problem for problem in fw.offline_problems(record)), fw.offline_problems(record)


class _Boundary:
    """A stand-in per-run offline boundary: it proves nothing and runs nothing; it records what it was asked to wrap."""
    name = "stand-in"

    def __init__(self, controls=None) -> None:
        self.wrapped: list = []
        self.controls = controls if controls is not None else {"parent": "denied", "native-child": "denied",
                                                               "loopback-forwarder": "denied"}

    def prove(self, folder):
        return {"name": self.name, "proved": True, "controls": dict(self.controls)}

    def wrap(self, argv, env):
        self.wrapped.append(list(argv))
        return ["boundary-launcher", *argv], dict(env, ACT_BOUNDARY="1")


_CLEAN_TREE = {"left_running": 0, "ever": 3, "confirmed": True}


def test_fresh_step_requires_its_own_record_clean_exit_and_an_empty_tree(fw, tmp_path, monkeypatch):
    copy, python = _copy_with_managed(tmp_path)
    seen = []
    result = {"finished": True, "copy": str(copy), "app_root": str(copy), "mode": "status",
              "offline": True, "python": str(python)}
    record = {"exit": 0, "ended": "exited", "result": result, "tree": dict(_CLEAN_TREE)}
    asked: list = []
    run = SimpleNamespace(check=lambda *args: seen.append(args), child=lambda *args, **kwargs: asked.append(kwargs) or record)
    fresh = fw.Fresh(run, tmp_path, _Boundary())
    monkeypatch.setattr(fresh, "env", lambda *args, **kwargs: {})

    def act():
        return fresh.act("A-status", copy, str(python), "status", offline=True, name="A", timeout=10)

    assert act() == {**result, "tree": _CLEAN_TREE}
    assert asked[-1]["job"] is True and asked[-1]["wrap"] == fresh.boundary.wrap, "an offline arm: job-owned, inside the boundary"
    for patch in ({"exit": 7}, {"ended": "timeout"}, {"result": dict(result, finished="yes")},
                  {"result": dict(result, copy=str(tmp_path / "other"))}, {"result": dict(result, offline=False)},
                  {"result": dict(result, mode="tools")}, {"result": dict(result, python="other.exe")},
                  {"result": dict(result, error="contradictory")}, {"result": {"finished": True}},
                  {"tree": {"left_running": 1, "ever": 4, "confirmed": False, "ended_by_runner": True}},
                  {"tree": {"confirmed": False, "problem": "the job's accounting could not be read"}}, {"tree": None}):
        saved = record.copy()
        record.update(patch)
        assert act() is None and seen[-1][1] is False, patch
        record.clear()
        record.update(saved)


def test_an_offline_arm_never_runs_without_the_boundary_or_with_consent_and_an_online_arm_never_inside_it(fw, tmp_path, monkeypatch):
    copy, python = _copy_with_managed(tmp_path)
    asked: list = []
    run = SimpleNamespace(check=lambda *args: None, child=lambda *args, **kwargs: asked.append(kwargs) or {})
    unbounded = fw.Fresh(run, tmp_path)
    monkeypatch.setattr(unbounded, "env", lambda *args, **kwargs: {})
    with pytest.raises(fw.common.Blocked, match="no per-run offline boundary"):
        unbounded.act("B-install", copy, str(python), "install", offline=True, name="B", timeout=10)
    assert asked == [], "nothing was started"
    fresh = fw.Fresh(run, tmp_path, _Boundary())
    monkeypatch.setattr(fresh, "env", lambda name, offline: {"offline-env": offline})
    with pytest.raises(ValueError, match="never given download consent"):
        fresh.act("C-next-start-offline", copy, str(python), "next-start", offline=True, name="C", timeout=10,
                  extra=["--consent-yes"])
    fresh.act("C-next-start-online", copy, str(python), "next-start", offline=False, name="C", timeout=10, extra=["--consent-yes"])
    assert asked[-1]["wrap"] is None and asked[-1]["env"] == {"offline-env": False}, "an online arm runs outside the boundary"


def _act_calls_with_extra(path: Path) -> list[tuple[str, bool, list]]:
    calls = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "act" and node.args \
                and isinstance(node.args[0], ast.Constant):
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            extra = ast.literal_eval(keywords["extra"]) if "extra" in keywords else []
            calls.append((node.args[0].value, keywords["offline"].value, extra))
    return calls


def test_only_the_declared_online_arms_have_the_network_and_only_c_recovery_has_consent(fw):
    """The scenario's network grant reaches two steps only: A's first-run install and C's consented recovery. Every other
    step is an offline arm (inside the boundary, never consented), and stage 0 runs only for A."""
    calls = _act_calls_with_extra(QUALIFICATION / "fresh_windows.py")
    online = sorted(label for label, offline, _extra in calls if offline is False)
    assert online == ["A-install", "C-next-start-online"]
    assert [label for label, _offline, extra in calls if "--consent-yes" in extra] == ["C-next-start-online"]
    source = (QUALIFICATION / "fresh_windows.py").read_text(encoding="utf-8")
    assert source.count("self.stage_zero(") == 1 and "python = self.stage_zero(copy, name)" in source


def test_the_offline_proxy_names_a_host_that_never_resolves_not_a_loopback_port(fw):
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        assert fw.OFFLINE[key] == fw.UNREACHABLE_PROXY and ".invalid:" in fw.OFFLINE[key]
        assert "127.0.0.1" not in fw.OFFLINE[key] and "localhost" not in fw.OFFLINE[key]


@pytest.mark.parametrize("event, arguments, loopback, own, refused", [
    ("socket.connect", (None, ("192.0.2.1", 443)), "any", (), True),
    ("socket.sendto", (None, ("192.0.2.1", 53)), "any", (), True),
    ("socket.getaddrinfo", ("example.invalid", 443, 0, 0, 0), "any", (), True),
    ("socket.gethostbyname", ("example.invalid",), "any", (), True),
    ("socket.connect", (None, ("127.0.0.1", 9)), "any", (), False),
    ("socket.connect", (None, ("127.0.0.1", 9)), "own", (), True),
    ("socket.connect", (None, ("::1", 3128)), "own", (51000,), True),
    ("socket.connect", (None, ("127.0.0.1", 51000)), "own", (51000,), False),
    ("socket.connect", (None, ("0.0.0.0", 8080)), "own", (), True),
    ("socket.bind", (None, ("0.0.0.0", 0)), "own", (), False),
    ("socket.getaddrinfo", ("localhost", 80, 0, 0, 0), "own", (), False),
], ids=["external", "external-datagram", "lookup", "legacy-lookup", "loopback-default", "loopback-service", "loopback-v6-service",
        "own-listener", "unspecified-is-loopback", "bind", "loopback-name"])
def test_the_offline_hook_decision_refuses_every_route_out_and_only_ipc_to_its_own_listener(event, arguments, loopback, own, refused):
    """``common.offline_refusal`` is the hook's whole decision; it is judged here without installing a hook nobody can remove.
    In an offline setup arm (``loopback="own"``) a loopback service of another process -- a forwarding proxy -- is a route
    out; only a socket this process listens on is IPC."""
    common = _load("common")
    why = common.offline_refusal(event, arguments, loopback=loopback, own_ports=frozenset(own))
    assert (why is not None) is refused, why


def test_an_offline_arm_refuses_every_direct_acquisition_and_never_takes_setups_standing_consent(fc, monkeypatch):
    from shared import ffmpeg_portable, nltk_store

    for module, name in ((ffmpeg_portable, "download_archive"), (ffmpeg_portable, "_mac_open"), (nltk_store, "download")):
        monkeypatch.setattr(module, name, getattr(module, name))  # restored after the test
    boot = SimpleNamespace(_install_ffmpeg=lambda log: True, allow_downloads=lambda allowed: None, _DOWNLOAD_ALLOWED=None,
                           _ask_download_consent=lambda log, why: True)
    events: list = []
    consent = fc.ConsentSeam(boot, answer=False, events=events).install()
    seam = fc.AcquisitionSeam(boot).install()
    boot.allow_downloads(True)  # what run_setup does first: in an offline arm it is recorded and has no effect
    assert boot._DOWNLOAD_ALLOWED is False and consent.standing_refused == [True]
    assert ffmpeg_portable.download_archive(lambda line: None) is None
    with pytest.raises(PermissionError):
        ffmpeg_portable._mac_open("https://example.invalid/ffmpeg.zip")
    with pytest.raises(nltk_store.SentenceDataError, match="offline"):
        nltk_store.download()
    assert boot._install_ffmpeg(lambda line: None) is False
    assert seam.refused == ["the portable FFmpeg download", "the macOS FFmpeg download", "the sentence-data download",
                            "the package-manager FFmpeg install"]
    assert boot._ask_download_consent(lambda line: None, "Some packages are not kept") is False
    assert events == [{"seq": 0, "consent": "Some packages are not kept", "answer": False, "after_uv": None}]


def test_the_offline_boundary_is_blocked_until_one_is_approved_and_its_proof_needs_every_control():
    common = _load("common")
    boundary, why = common.offline_boundary()
    assert boundary is None and "native process" in why and why == common.NO_BOUNDARY
    good = {"name": "x", "proved": True, "controls": {name: "denied" for name in common.BOUNDARY_CONTROLS}}
    assert common.boundary_proof_problems(good) == []
    assert set(common.BOUNDARY_CONTROLS) == {"parent", "native-child", "loopback-forwarder"}
    for control in common.BOUNDARY_CONTROLS:
        bad = {**good, "controls": {**good["controls"], control: "reached 192.0.2.1"}}
        assert any(control in problem for problem in common.boundary_proof_problems(bad)), control
    assert common.boundary_proof_problems({**good, "proved": False}) and common.boundary_proof_problems({**good, "name": ""})
    assert common.boundary_proof_problems(None) == ["no proof of the offline boundary"]


def test_fresh_windows_is_blocked_before_it_packages_or_downloads_anything_without_a_proved_boundary(fw, monkeypatch):
    """The gate on the boundary comes before the scratch folder, the identity and the package (read from body's own source),
    and refuses a boundary whose proof is incomplete."""
    source = ast.unparse(next(node for node in ast.parse((QUALIFICATION / "fresh_windows.py").read_text(encoding="utf-8")).body
                              if isinstance(node, ast.FunctionDef) and node.name == "body"))
    order = [source.index(text) for text in ("common.offline_boundary()", "boundary_proof_problems(", "scratch.mkdir()",
                                              "run.identity(", "fresh.package()")]
    assert order == sorted(order), "the boundary is proved before anything is made"
    assert "Fresh(run, scratch, boundary)" in source


def test_readiness_is_judged_from_what_the_copy_published(fw, tmp_path):
    copy, python = _copy_with_managed(tmp_path)
    good = {"receipt": True, "current": True, "import_proof": True, "receipt_profile": "user", "receipt_home": str(python.parent)}
    assert fw.readiness_problems(good, expect_ready=True, copy=copy) == []
    for key, value, fragment in (("import_proof", False, "import_proof is missing"), ("current", False, "current is missing"),
                                 ("receipt_profile", "dev", "not the user profile"),
                                 ("receipt_home", str(tmp_path / "system"), "outside the copy")):
        assert any(fragment in p for p in fw.readiness_problems(dict(good, **{key: value}), expect_ready=True, copy=copy)), key
    nothing = {"receipt": False, "current": False, "import_proof": False}
    assert fw.readiness_problems(nothing, expect_ready=False) == []
    assert fw.readiness_problems({}, expect_ready=False)
    for key in ("receipt", "current", "import_proof"):
        assert fw.readiness_problems(dict(nothing, **{key: True}), expect_ready=False), f"a premature {key}"
    assert fw.readiness_problems(None, expect_ready=False) == ["no record of the environment's readiness"]


# =========================================================================== 9A-01: stopping the intended uv sync
class _Proc:
    """A registered setup child, as ``bootstrap._pip`` registers its ``Popen``: ``args``, ``pid``, ``poll()``, ``kill()``."""
    _pids = [41000]

    def __init__(self, args, *, running: bool) -> None:
        _Proc._pids[0] += 1
        self.pid = _Proc._pids[0]
        self.args = list(args)
        self.returncode = None if running else 0
        self.ended = threading.Event()
        if not running:
            self.ended.set()

    def poll(self):
        return self.returncode

    def kill(self):
        self.end(1)

    def end(self, code: int) -> None:
        if self.returncode is None:
            self.returncode = code
            self.ended.set()


def _identity(proc):
    """A stand-in for ``fresh_copy.process_identity``: the identity a held handle would give."""
    return {"pid": proc.pid, "created": 1000 + proc.pid}


#: The production stop's scoped exit code (``bootstrap.SCOPED_STOP_EXIT_CODE``; test_scenario_semantics holds the two equal).
STOP_CODE = 0x41435453


class _Bootstrap:
    """The production names the seams touch, with the production stop's rule (``request_setup_stop(only, record)``, v0.8.2
    Phase 9B-1T): it ends only the registered process, only when it is the one named and still running, and only when the
    operation's own Job Object holds it -- its root through the handle with the scoped exit code, then that job -- answering
    what it did. ``_pip`` starts the command through the launcher it is given (``launch=``, as production's runner does for
    the qualification's intended sync), registers it, logs *says* and answers *exit_code* when nothing stops it. ``end_code``
    is how the root's termination went: 0 it succeeded; 5 Windows refused it because the process had ended on its own with
    ``self_exit`` just before; anything else it was refused for that reason and the process was then ended by its job (1)."""
    PIP_STOPPED = -2

    def __init__(self, *, run_s=5.0, register_args=None, already_ended=False, ignore_stop=False, register_after_s=0.0,
                 linger_s=0.0, end_code=0, self_exit=2, swap_to=None, says=(), exit_code=0) -> None:
        from shared import uv_runner

        self._OFFLINE_MISSING_MARKERS = uv_runner.OFFLINE_MISSING_MARKERS
        self._PIP_LOCK = threading.Lock()
        self._RUNNING_PIP = None
        self.run_s, self.register_args, self.already_ended = run_s, register_args, already_ended
        self.ignore_stop, self.register_after_s, self.linger_s = ignore_stop, register_after_s, linger_s
        self.end_code, self.self_exit, self.swap_to = end_code, self_exit, swap_to
        self.says, self.exit_code = list(says), exit_code
        self.started: list[_Proc] = []
        self.launched: list = []
        self.stops: list = []
        self.stopping = False
        self._pip = self._run

    def _run(self, command, env, log, launch=None):
        time.sleep(self.register_after_s)
        if launch is None:
            proc = _Proc(self.register_args or command, running=not self.already_ended)
        else:
            self.launched.append(command)
            try:
                proc = launch(self.register_args or command, env=env)
            except OSError:  # as production's runner: a launcher that could not establish ownership never ran it
                return -1
            if self.already_ended:
                proc.end(0)
        self.started.append(proc)
        with self._PIP_LOCK:
            self._RUNNING_PIP = proc
        try:
            for line in self.says:
                log(line)
            proc.ended.wait(self.run_s)
            time.sleep(self.linger_s)
            proc.end(self.exit_code)
            return self.PIP_STOPPED if self.stopping and not self.ignore_stop else proc.returncode
        finally:
            with self._PIP_LOCK:
                self._RUNNING_PIP = None

    def request_setup_stop(self, only=None, record=None):
        facts = record if record is not None else {}
        self.stopping = True
        if self.swap_to is not None:  # another operation registered in the observed one's place
            with self._PIP_LOCK:
                self._RUNNING_PIP = self.swap_to
        with self._PIP_LOCK:
            proc = self._RUNNING_PIP
        facts.update(registered=proc is not None, same=proc is not None and (only is None or proc is only),
                     pid=getattr(proc, "pid", None), running=None, end=None)
        self.stops.append(getattr(proc, "pid", None))
        if proc is None or not facts["same"]:
            return False
        if proc.poll() is not None:
            facts["running"] = False
            return False
        facts["running"] = True
        operation = getattr(proc, "act_operation", None)
        if operation is None or operation.holds(proc) is not True:
            facts.update(termination={"requested": False, "exit_code": STOP_CODE, "ok": False, "error": None},
                         operation={"owned": False, "why": "unproved"}, end="refused: nothing was terminated (unproved)")
            return False
        if self.end_code == 0:
            proc.end(STOP_CODE)
            end = "terminated through the held handle"
        elif self.end_code == 5:
            proc.end(self.self_exit)
            end = "the termination was refused (error 5): it had already exited"
        else:
            end = f"the termination was refused (error {self.end_code})"
        ok, error = operation.terminate()
        proc.end(1)  # the job's own termination code, for a root its own termination did not end
        facts.update(termination={"requested": True, "exit_code": STOP_CODE, "ok": self.end_code == 0, "error": self.end_code},
                     operation={"owned": True, "member": True, "job_terminated": ok, "job_error": error},
                     end=end + "; the operation's own job was terminated")
        return True

    def _ask_download_consent(self, log, why):
        raise AssertionError("the arm's own answer must replace the copy's question")


@pytest.fixture
def copy(tmp_path):
    """An extracted copy with its root project and every engine's project, as the production command builders require."""
    copy = tmp_path / "fresh copy" / "Audiobook Creation Tool"
    for folder in ["", *_engine_projects()]:
        for name in ("pyproject.toml", "uv.lock"):
            path = copy.joinpath(*[part for part in folder.split("/") if part], name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("[project]\n", encoding="utf-8")
    return copy


def _base_sync(copy: Path, *, offline: bool = True, reinstall=()):
    """The base sync exactly as ``bootstrap.sync_base_packages`` builds it, with the environment ``bootstrap._uv`` gives it."""
    from shared import uv_runner

    argv = uv_runner.sync_command(copy, copy / ".venv", profile=uv_runner.PROFILE_USER, offline=offline, reinstall_packages=reinstall)
    env = {"UV_PROJECT_ENVIRONMENT": os.path.abspath(copy / ".venv"), **({"UV_OFFLINE": "1"} if offline else {})}
    return argv, env


def _engine_sync(copy: Path):
    from shared import engine_env

    return engine_env.sync_command(copy, "kokoro", offline=True), {
        "UV_PROJECT_ENVIRONMENT": os.path.abspath(engine_env.env_dir(copy, "kokoro")), "UV_OFFLINE": "1"}


def _uv_venv(copy: Path):
    from shared import uv_runner

    return uv_runner.venv_command(copy, copy / ".venv"), {"UV_OFFLINE": "1"}


def test_only_the_copys_own_base_uv_sync_is_the_one_to_stop(fc, copy, tmp_path):
    from shared import uv_runner

    uv = uv_runner.uv_exe(copy)
    for offline in (True, False):
        assert fc.is_base_sync(*_base_sync(copy, offline=offline), copy, uv)
    other = tmp_path / "other" / "copy"
    other.mkdir(parents=True)
    for name in ("pyproject.toml", "uv.lock"):
        (other / name).write_text("[project]\n", encoding="utf-8")
    argv, env = _base_sync(copy)
    project = argv.index("--project") + 1
    elsewhere = [*argv[:project], str(copy.joinpath(*_engine_projects()[0].split("/"))), *argv[project + 1:]]
    refused = {
        "another project into the base environment": (elsewhere, env),
        "uv venv": _uv_venv(copy),
        "an engine's sync": _engine_sync(copy),
        "a repair's reinstall": _base_sync(copy, reinstall=("mutagen",)),
        "another environment": (argv, dict(env, UV_PROJECT_ENVIRONMENT=os.path.abspath(copy / ".venv-engines" / "kokoro"))),
        "another copy's uv": _base_sync(other),
        "another program": ([sys.executable, "-m", "pip", "install", "x"], env),
        "nothing": ([], {}),
    }
    for why, (command, environment) in refused.items():
        assert not fc.is_base_sync(command, environment, copy, uv), why


def _stop_record(stop: dict, **more) -> dict:
    """The child's record of a stopped setup, as ``fresh_copy.main`` writes it (times relative to its start)."""
    stop = dict(stop)
    for key in ("began", "asked_at", "returned_at"):
        if key in stop:
            stop[key] = 1.0
    record = {"ok": False, "final": "stopped", "stopped_message": "stopped", "seconds": 2.0, "stop": stop,
              "readiness": {"receipt": False, "current": False, "import_proof": False}}
    record.update(more)
    return record


def _seam(fc, boot, copy, **kwargs):
    kwargs.setdefault("identity", _identity)
    kwargs.setdefault("launcher", _launcher([]))
    kwargs.setdefault("settle_s", 0.05)
    return fc.RunnerSeam(boot, copy, offline=True, **kwargs).install()


def _judged(fw, copy, seam, tree=_CLEAN_TREE, **record):
    from shared import uv_runner

    return fw.stop_problems(_stop_record(seam.stop, **record), copy, uv_runner.uv_exe(copy), tree=tree)


def test_setup_is_stopped_through_the_production_stop_scoped_to_its_own_base_sync(fc, fw, copy):
    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    began = time.monotonic()
    answer = boot._pip(*_base_sync(copy), lambda line: None)
    assert answer == boot.PIP_STOPPED and time.monotonic() - began < 10.0, "stopped when seen, not when the sync would have ended"
    stop = seam.stop
    assert stop["observed"] and stop["owned_by_setup"] and stop["running_when_seen"] and stop["production_said_running"]
    assert stop["pid"] == boot.started[0].pid and boot.stops == [stop["pid"]] and stop["watcher_finished"]
    assert stop["identity"] == stop["identity_after"] == _identity(boot.started[0]) and stop["exit_code"] == STOP_CODE
    assert stop["production"] == {"registered": True, "same": True, "pid": stop["pid"], "running": True,
                                  "termination": {"requested": True, "exit_code": STOP_CODE, "ok": True, "error": 0},
                                  "operation": {"owned": True, "member": True, "job_terminated": True, "job_error": None},
                                  "end": "terminated through the held handle; the operation's own job was terminated"}
    assert boot.launched and stop["operation_job"]["owned_before_execution"] is True and stop["operation_job"]["closed"]
    assert stop["outcome"] == fc.TERMINATED and stop["intended"]["base_sync"] is True
    assert _judged(fw, copy, seam) == {"identity": [], "interrupted": [], "retired": [], "readiness": []}
    import qualification_evidence as qe  # noqa: PLC0415 - files/tests support module

    built = qe.stopped_stop("B")
    assert set(stop) == set(built) and set(stop["production"]) == set(built["production"]), \
        "the evidence builder writes the stop record in the shape the real seam emits"


@pytest.mark.parametrize("end_code, self_exit, outcome", [
    (5, 23, "exited-independently"), (5, 0, "completed"), (6, 2, "termination-failed")],
    ids=["exit-23-before-the-stop", "finished-before-the-stop", "refused-then-ended"])
def test_a_refused_scoped_termination_is_never_an_interruption(fc, fw, copy, end_code, self_exit, outcome):
    """Codex's counterexample (an unrelated exit 23): a sync that ended on its own before the termination keeps its own code
    and Windows refuses the termination; a termination refused for another reason, ended by its tree instead, is not this
    stop's either."""
    boot = _Bootstrap(run_s=20.0, end_code=end_code, self_exit=self_exit)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == outcome
    assert any(outcome in problem for problem in _judged(fw, copy, seam)["interrupted"])


def test_the_registration_swap_never_ends_another_process_and_is_never_an_interruption(fc, fw, copy):
    """The independent reproduction: the watcher observed one process and, by the time the stop was asked, another was
    registered. The stop is scoped to the observed one, so the other is never ended, and the outcome names the change."""
    replacement = _Proc(["another"], running=True)
    boot = _Bootstrap(run_s=1.0, swap_to=replacement)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert replacement.poll() is None, "the process registered in its place was never ended"
    assert seam.stop["production"]["same"] is False and seam.stop["outcome"] == "changed-registration"
    assert any("changed-registration" in problem for problem in _judged(fw, copy, seam)["identity"])


def test_a_stop_found_ended_at_the_request_boundary_is_an_independent_exit_not_an_interruption(fc, fw, copy):
    boot = _Bootstrap(run_s=20.0, end_code=5, self_exit=2)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == "exited-independently"
    assert any("exited-independently" in problem for problem in _judged(fw, copy, seam)["interrupted"])


def test_a_termination_that_failed_is_never_an_interruption(fc, fw, copy):
    boot = _Bootstrap(run_s=0.5, end_code=1)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == "termination-failed"
    assert any("termination-failed" in problem for problem in _judged(fw, copy, seam)["interrupted"])


def test_an_exit_code_that_is_not_the_scoped_stops_own_is_unresolved_never_an_interruption(fc, fw, copy):
    """The termination was reported made, but the held handle reports another code: the OS record cannot tell the outcomes
    apart, so the attribution is unresolved -- never accepted."""
    boot = _Bootstrap(run_s=20.0)
    real = boot.request_setup_stop

    def stop_then_other_code(only=None, record=None):
        said = real(only=only, record=record)
        only.returncode = 23
        return said

    boot.request_setup_stop = stop_then_other_code
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == "attribution-unresolved"
    assert any("attribution-unresolved" in problem for problem in _judged(fw, copy, seam)["interrupted"])


def test_a_sync_that_had_already_ended_when_seen_is_not_stopped_and_not_an_interruption(fc, fw, copy):
    boot = _Bootstrap(already_ended=True, linger_s=0.5)
    seam = _seam(fc, boot, copy, stop_bound_s=5.0)
    assert boot._pip(*_base_sync(copy), lambda line: None) == 0
    assert seam.stop["observed"] and seam.stop["running_when_seen"] is False and seam.stop["requested"] is False
    assert boot.stops == [] and seam.stop["outcome"] == "ended-before-stop"
    assert any("ended-before-stop" in problem for problem in _judged(fw, copy, seam)["interrupted"])


def test_a_process_whose_identity_cannot_be_read_is_never_stopped(fc, fw, copy):
    boot = _Bootstrap(run_s=0.5)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, identity=lambda proc: None)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert boot.stops == [] and seam.stop["outcome"] == "ownership-unknown", "without its identity nothing is asked of production"
    assert any("ownership-unknown" in problem for problem in _judged(fw, copy, seam)["identity"])


def test_an_exit_status_read_under_another_identity_proves_nothing(fc, fw, copy):
    boot = _Bootstrap(run_s=20.0)
    readings = iter([{"pid": 1, "created": 1}, {"pid": 1, "created": 2}])
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, identity=lambda proc: dict(next(readings), pid=proc.pid))
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == "ownership-unknown"


def test_a_stop_latch_or_a_pip_stopped_answer_alone_is_never_an_interruption(fc, fw, copy):
    """The runner answered PIP_STOPPED, but production never ended the observed operation (it raised): not delivered."""
    boot = _Bootstrap(run_s=0.3)

    def raising(only=None, record=None):
        boot.stopping = True
        raise RuntimeError("the stop could not be delivered")

    boot.request_setup_stop = raising
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    assert boot._pip(*_base_sync(copy), lambda line: None) == boot.PIP_STOPPED
    assert seam.stop["outcome"] == "not-delivered" and seam.stop["runner_answered"] == boot.PIP_STOPPED
    assert any("not-delivered" in problem for problem in _judged(fw, copy, seam)["identity"])


def test_a_stop_the_runner_did_not_report_is_not_evidence_of_an_interruption(fc, fw, copy):
    boot = _Bootstrap(run_s=20.0, ignore_stop=True)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["outcome"] == "not-reported-stopped"
    judged = _judged(fw, copy, seam, ok=True, final="Setup complete")
    assert judged["identity"] == []
    assert any("not-reported-stopped" in problem for problem in judged["interrupted"])
    assert any("did not end as stopped" in problem for problem in judged["interrupted"])


@pytest.mark.parametrize("command", ["uv venv", "an engine's sync", "a repair's reinstall"],
                         ids=["uv-venv", "engine-sync", "repair-reinstall"])
def test_a_uv_command_that_is_not_the_base_sync_is_never_stopped(fc, fw, copy, command):
    boot = _Bootstrap(run_s=0.05)
    seam = _seam(fc, boot, copy, stop_bound_s=5.0)
    built = {"uv venv": _uv_venv, "an engine's sync": _engine_sync,
             "a repair's reinstall": lambda c: _base_sync(c, reinstall=("mutagen",))}[command](copy)
    assert boot._pip(*built, lambda line: None) == 0
    assert seam.stop == {} and boot.stops == [] and len(seam.commands) == 1 and seam.commands[0]["base_sync"] is False
    assert "no record of the stop" in _judged(fw, copy, seam)["identity"]


def test_an_unrelated_registered_process_is_never_stopped_and_the_wait_is_bounded(fc, fw, copy):
    boot = _Bootstrap(run_s=1.0, register_args=["C:\\Windows\\System32\\notepad.exe"])
    seam = _seam(fc, boot, copy, stop_bound_s=0.2)
    assert boot._pip(*_base_sync(copy), lambda line: None) == 0
    assert boot.stops == [] and seam.stop["observed"] is False and seam.stop["timed_out"] is True
    assert any("never seen running before the bound ran out" in problem for problem in _judged(fw, copy, seam)["identity"])


def test_a_sync_that_ends_unseen_releases_the_runner_at_once_and_a_late_one_times_out(fc, copy):
    boot = _Bootstrap(run_s=0.05, register_args=["another"])
    seam = _seam(fc, boot, copy, stop_bound_s=30.0)
    began = time.monotonic()
    boot._pip(*_base_sync(copy), lambda line: None)
    assert time.monotonic() - began < 5.0, "the 30 s bound is not waited once the sync is over"
    assert seam.stop["observed"] is False and seam.stop["ended_unseen"] is True and seam.stop["timed_out"] is False
    assert seam.stop["watcher_finished"] is True and seam.stop["outcome"] == "unobserved"
    late = _Bootstrap(run_s=0.05, register_after_s=0.4)
    seam = _seam(fc, late, copy, stop_bound_s=0.1)
    late._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["observed"] is False and seam.stop["timed_out"] is True and late.stops == []


@pytest.mark.parametrize("record, tree, check, fragment", [
    ({}, {"left_running": 1, "ever": 5, "confirmed": False, "ended_by_runner": True, "problem": ""}, "retired",
     "still running when it ended"),
    ({}, {"left_running": 2, "ever": 6, "confirmed": False, "ended_by_runner": False, "problem": "WAIT_FAILED"}, "retired",
     "unresolved"),
    ({}, {"confirmed": False, "problem": "the job's accounting could not be read"}, "retired", "unknown"),
    ({}, None, "retired", "no record of the child's owned process tree"),
    ({"readiness": {"receipt": True, "current": False, "import_proof": False}}, _CLEAN_TREE, "readiness", "readiness was published"),
    ({"readiness": None}, _CLEAN_TREE, "readiness", "no record of the environment's readiness"),
    ({"final": "Setup complete"}, _CLEAN_TREE, "interrupted", "did not end as stopped"),
    ({"seconds": 31.0}, _CLEAN_TREE, "interrupted", "s after the stop"),
], ids=["descendant-outlived-its-parent", "unresolved-retirement", "no-accounting", "no-tree", "premature-receipt",
        "no-readiness-record", "not-stopped", "slow"])
def test_what_the_stopped_setup_left_behind_is_judged_from_the_job_not_a_process_scan(fc, fw, copy, record, tree, check, fragment):
    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    judged = _judged(fw, copy, seam, tree=tree, **record)
    assert any(fragment in problem for problem in judged[check]), judged
    from shared import uv_runner

    empty = fw.stop_problems({}, copy, uv_runner.uv_exe(copy))
    assert empty["identity"] and empty["interrupted"] and empty["retired"] and empty["readiness"], "an empty record proves nothing"


def test_the_setup_child_makes_no_process_search_and_the_stop_is_judged_without_one(fw):
    """v0.8.2 Phase 9B-1F: the stop is attributed by the observed ``Popen``'s own handle and what setup left is proved by the
    parent's Job Object; the setup child never reads the machine's process list (a snapshot by parent links can name a process
    that reused an id, and a failed reading proves nothing). The A step's desktop launch-and-close keeps its own audited
    route in fresh_windows.py and is not part of the stop."""
    source = (QUALIFICATION / "fresh_copy.py").read_text(encoding="utf-8")
    for search in ("CreateToolhelp32Snapshot", "Process32", "EnumProcesses", "psutil", "tasklist", "wmic"):
        assert search not in source, search
    semantics = (GATE_DIR / "helpers" / "scenario_semantics.py").read_text(encoding="utf-8")
    stop_source = ast.unparse(next(node for node in ast.parse(semantics).body
                                   if isinstance(node, ast.FunctionDef) and node.name == "stop_problems"))
    assert "started_by_setup" not in stop_source and "process_table" not in stop_source
    assert fw.stop_problems is fw.scenario_semantics.stop_problems, "the runner judges with the semantic contract's own predicate"


class _Job:
    """A stand-in Job Object: its accounting over successive readings (the last one repeats), before and after the runner
    ends it (``TerminateJobObject``)."""

    def __init__(self, readings, *, after_end=((0, 9),), fails=False, terminates=True) -> None:
        self.readings, self.after_end = list(readings), list(after_end)
        self.fails, self.terminates, self.terminated = fails, terminates, 0
        self.terminate_error = None if terminates else 5

    def accounting(self):
        if self.fails:
            raise OSError("QueryInformationJobObject failed")
        source = self.after_end if self.terminated else self.readings
        return source.pop(0) if len(source) > 1 else source[0]

    def terminate(self):
        self.terminated += 1
        return self.terminates


def test_an_owned_tree_is_judged_by_the_jobs_own_accounting_and_anything_left_is_ended(fw):
    common = fw.common
    quick = {"settle_s": 0.2, "bound_s": 0.2}
    settled = _Job([(1, 3), (1, 3), (0, 3)])
    tree = common.owned_tree(settled, **quick)
    assert (tree["active_at_exit"], tree["left_running"], tree["ever"], tree["confirmed"]) == (1, 0, 3, True)
    assert settled.terminated == 0 and fw.tree_problems(tree) == [], "a console host that ends by itself is not left running"
    left = _Job([(1, 4)], after_end=[(1, 4), (0, 4)])
    tree = common.owned_tree(left, **quick)
    assert (tree["left_running"], tree["confirmed"], tree["ended_by_runner"], tree["problem"]) == (1, False, True, "")
    assert left.terminated == 1 and fw.tree_problems(tree), "what outlived the child fails the step even once it is ended"
    stuck = common.owned_tree(_Job([(2, 5)], after_end=[(1, 5)]), **quick)
    assert stuck["ended_by_runner"] is False and "still active" in stuck["problem"]
    refused = common.owned_tree(_Job([(1, 4)], terminates=False), **quick)
    assert refused["ended_by_runner"] is False and "TerminateJobObject failed" in refused["problem"]
    unread = common.owned_tree(_Job([(0, 0)], fails=True), **quick)
    assert unread["confirmed"] is False and "could not be read" in unread["problem"] and fw.tree_problems(unread)
    assert common.owned_tree(None) == {"confirmed": False, "problem": "the child had no Job Object"}


def test_a_descendant_that_outlives_its_parent_is_counted_by_the_real_job_and_ended(tmp_path):
    """The native control behind the stand-in above: a real job-owned child starts a grandchild and exits at once. On Windows
    the job still holds the grandchild after its parent has gone, so the tree reports it left running and the runner ends it
    and proves the job empty, while a child that starts nothing leaves an empty job (its console host ends by itself).
    Elsewhere there is no Job Object, and the tree says so instead of reading as empty. Nothing but this test's own Python
    is started; the grandchild is ended by the job within the test."""
    common = _load("common")
    outlive = "import subprocess, sys; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])"
    trees = {}
    for label, code in (("plain", "pass"), ("grandchild", outlive if sys.platform == "win32" else "pass")):
        (tmp_path / label).mkdir()
        with open(tmp_path / label / "output.log", "wb") as output:
            exit_code, ended, trees[label] = common.run_owned([sys.executable, "-c", code], output, dict(os.environ),
                                                              tmp_path / label, 60)
        assert (exit_code, ended) == (0, "exited"), label
    if sys.platform != "win32":
        assert trees == {label: {"confirmed": False, "problem": "the child had no Job Object"} for label in trees}
        return
    assert trees["plain"]["confirmed"] is True and trees["plain"]["left_running"] == 0, trees["plain"]
    grandchild = trees["grandchild"]
    assert grandchild["confirmed"] is False and grandchild["left_running"] >= 1 and grandchild["ever"] >= 2, grandchild
    assert grandchild["ended_by_runner"] is True and grandchild["problem"] == "", grandchild


# =========================================================================== 9B-1T (Codex's 9B-1S B1): the operation's own Job Object
class _OpJob:
    """A stand-in for ``fresh_copy.OperationJob``: what launching into it, proving it and ending it answered, in order."""

    def __init__(self, order: list, *, breakaway=False, assign=None, holds=True, accounting=((0, 3),), close_raises=False):
        self.order, self._breakaway, self._assign, self._holds = order, breakaway, assign, holds
        self._accounting, self.close_raises, self.closed, self.facts = list(accounting), close_raises, 0, {}

    def breakaway_allowed(self):
        self.order.append("limits")
        if isinstance(self._breakaway, BaseException):
            raise self._breakaway
        return self._breakaway

    def assign(self, proc):
        self.order.append("assign")
        if self._assign is not None:
            raise self._assign

    def holds(self, proc):
        self.order.append("holds")
        if isinstance(self._holds, BaseException):
            raise self._holds
        return self._holds

    def terminate(self):
        self.order.append("terminate")
        return True, None

    def accounting(self):
        value = self._accounting.pop(0) if len(self._accounting) > 1 else self._accounting[0]
        if isinstance(value, BaseException):
            raise value
        return value

    def close(self):
        self.order.append("close")
        self.closed += 1
        if isinstance(self.close_raises, BaseException):
            raise self.close_raises
        if self.close_raises:
            raise OSError("CloseHandle failed")


class _Suspended:
    """A process created suspended (``popen`` stand-in): it runs nothing until resumed; ``kill`` ends it unrun. *kill_error*
    and *wait_error* (v0.8.2 Phase 9B-1U) make ending it or reaping it fail on their own."""

    def __init__(self, order: list, command, kwargs, *, kill_error=None, wait_error=None) -> None:
        self.order, self.args, self.kwargs, self.pid, self.returncode = order, command, kwargs, 4242, None
        self.kill_error, self.wait_error = kill_error, wait_error
        order.append(("popen", kwargs.get("creationflags", 0) & 0x4 == 0x4))

    def kill(self):
        self.order.append("kill")
        if self.kill_error is not None:
            raise self.kill_error
        self.returncode = 1

    def wait(self, timeout=None):
        self.order.append("wait")
        if self.wait_error is not None:
            raise self.wait_error
        return self.returncode


def _launching(fc, order, *, kill_error=None, wait_error=None, **job):
    def resume(proc):
        order.append("resume")

    return dict(job_factory=lambda: _OpJob(order, **job), resume=resume, windows=True,
                popen=lambda command, **kwargs: _Suspended(order, command, kwargs, kill_error=kill_error, wait_error=wait_error))


def test_the_intended_sync_is_launched_suspended_into_its_own_job_and_only_then_runs(fc):
    """v0.8.2 Phase 9B-1T: ownership is established before the operation executes. Its Job Object is made, refuses breakaway,
    the process is created suspended, assigned, proved a member by the OS -- and only then resumed."""
    order: list = []
    proc = fc.launch_owned(["uv", "sync"], stdout=None, creationflags=0x08000000, **_launching(fc, order))
    assert order == ["limits", ("popen", True), "assign", "holds", "resume"]
    assert proc.kwargs["creationflags"] & 0x08000000, "the caller's own flags are kept (the hidden console)"
    assert proc.act_operation.facts == {"owned_before_execution": True, "created_suspended": True, "assigned": True,
                                        "member": True, "breakaway_allowed": False}
    assert proc.act_operation.closed == 0, "held for the operation's whole life"


@pytest.mark.parametrize("job, popen_fails, fragment, created", [
    ({"breakaway": True}, False, "would let processes break away", False),
    ({"breakaway": OSError(5, "denied")}, False, "limits could not be read", False),
    ({}, True, "it could not be created", False),
    ({"assign": OSError(5, "Access is denied")}, False, "could not be placed in its own Job Object", True),
    ({"holds": False}, False, "does not count it a member", True),
    ({"holds": OSError(6, "The handle is invalid")}, False, "its membership could not be read", True),
], ids=["breakaway-allowed", "limits-unreadable", "creation-failed", "assignment-refused-nested", "not-a-member",
        "membership-unreadable"])
def test_ownership_that_cannot_be_established_refuses_the_operation_before_it_runs(fc, job, popen_fails, fragment, created):
    """Any failure before the resume refuses the operation: the still-suspended process (it never ran an instruction) is
    ended and waited for, its Job Object is released, and the runner is told it could not be started -- never resumed."""
    order: list = []
    seams = _launching(fc, order, **job)
    if popen_fails:
        seams["popen"] = lambda command, **kwargs: (_ for _ in ()).throw(OSError(2, "The system cannot find the file"))
    with pytest.raises(fc.OwnershipUnavailable, match=fragment):
        fc.launch_owned(["uv", "sync"], **seams)
    assert "resume" not in order and order[-1] == "close" and order.count("close") == 1
    assert (["kill", "wait"] == [step for step in order if step in ("kill", "wait")]) is created
    assert isinstance(fc.OwnershipUnavailable("x"), OSError), "bootstrap._pip reads a refusal as a start that failed"


def test_a_job_that_cannot_be_made_or_a_platform_without_job_objects_refuses_the_operation(fc):
    with pytest.raises(fc.OwnershipUnavailable, match="no Job Object could be made"):
        fc.launch_owned(["uv"], job_factory=lambda: (_ for _ in ()).throw(OSError(1455, "paging file")), windows=True)
    with pytest.raises(fc.OwnershipUnavailable, match="Windows mechanism"):
        fc.launch_owned(["uv"], windows=False)


def test_a_failed_resume_ends_the_unstarted_operation_and_releases_its_job(fc):
    order: list = []
    seams = _launching(fc, order)
    seams["resume"] = lambda proc: (_ for _ in ()).throw(OSError("NtResumeProcess returned 0xc0000008"))
    with pytest.raises(fc.OwnershipUnavailable, match="could not be resumed"):
        fc.launch_owned(["uv", "sync"], **seams)
    assert order[-3:] == ["kill", "wait", "close"]


# --------------------------------------------------------------------------- 9B-1U (Codex's 9B-1T B1): checked release
class _FalseClose:
    """A job's kernel interface whose ``CloseHandle`` answers FALSE (``ERROR_INVALID_HANDLE``) and closes nothing; every other
    call goes to the real interface it wraps. Nothing real fails: the handle stays open and is released for real afterwards."""

    def __init__(self, real) -> None:
        self.real, self.calls = real, []

    def __getattr__(self, name):
        return getattr(self.real, name)

    def CloseHandle(self, handle):  # noqa: N802 - the kernel's own name
        self.calls.append(handle)
        if hasattr(ctypes, "set_last_error"):
            ctypes.set_last_error(6)
        return 0


def test_the_operation_jobs_release_is_checked_against_the_kernels_own_answer(fc):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T B1: an inert kernel answering zero from ``CloseHandle`` gave a normal return and a
    forgotten handle). On Windows a REAL operation Job Object is released through its own kernel interface, which here answers
    FALSE: the release raises ``ReleaseFailed`` with ``GetLastError`` and the handle, and the handle is KEPT -- never
    forgotten. Released for real afterwards, it succeeds, and releasing it again does nothing. Elsewhere (no Job Objects) the
    same rule runs on a stand-in job holding a stand-in handle."""
    if sys.platform == "win32":
        from tts import qwen3_process

        job = qwen3_process.ProcessJob()
    else:
        job = SimpleNamespace(handle=0x2A4, _k=SimpleNamespace(CloseHandle=lambda handle: 1), _last_error=lambda: 6)
    real_kernel, handle = job._k, job.handle
    operation = fc.OperationJob(job)
    job._k = _FalseClose(real_kernel)
    try:
        with pytest.raises(fc.ReleaseFailed) as refused:
            operation.close()
        assert isinstance(refused.value, OSError) and refused.value.errno == 6 and refused.value.handle == int(handle)
        assert job.handle == handle, "the only reference to the job is kept, never forgotten"
        assert fc.release_record(operation) == {"checked": True, "ok": False, "error": 6, "handle": int(handle)}
        assert job._k.calls == [handle, handle], "the kernel itself was asked each time"
    finally:
        job._k = real_kernel
    assert fc.release_record(operation) == {"checked": True, "ok": True, "error": None}
    assert job.handle is None
    operation.close()  # already released: nothing to do, nothing asked


def test_a_release_the_kernel_refuses_is_recorded_unresolved_never_closed(fc, fw, copy):
    """Through the runner seam: a refused release is ``closed: false``, its kernel answer and the kept handle are recorded, the
    cleanup is unresolved, and the stop is never a clean interruption (the job's accounting, read first, was empty)."""
    order: list = []
    boot = _Bootstrap(run_s=20.0)
    refused = fc.ReleaseFailed(6, "CloseHandle refused the operation's Job Object handle 0x2a4 (error 6); the handle is kept")
    refused.handle = 0x2A4
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, launcher=_launcher(order, close_raises=refused), settle_s=0.2)
    assert boot._pip(*_base_sync(copy), lambda line: None) == boot.PIP_STOPPED
    job = seam.stop["operation_job"]
    assert job["closed"] is False and job["release"] == {"checked": True, "ok": False, "error": 6, "handle": 0x2A4}
    assert job["after"]["active"] == 0 and job["unresolved"] and "its handle is kept" in job["unresolved"][0]
    assert seam.stop["outcome"] == fc.TERMINATED, "the interruption's attribution is its own claim"
    interrupted = _judged(fw, copy, seam)["interrupted"]
    assert any("was not released" in problem for problem in interrupted), interrupted
    assert any("left cleanup unresolved" in problem for problem in interrupted), interrupted


@pytest.mark.parametrize("seams, primary, unresolved", [
    ({"assign": OSError(5, "Access is denied"), "kill_error": OSError(5, "TerminateProcess failed"),
      "wait_error": TimeoutError("still there")}, "could not be placed in its own Job Object", ["not proved ended"]),
    ({"assign": OSError(5, "Access is denied")}, "could not be placed in its own Job Object", []),
    ({"holds": False, "close_raises": OSError(6, "CloseHandle failed")}, "does not count it a member",
     ["was not released"]),
    ({"holds": OSError(6, "The handle is invalid"), "kill_error": OSError(5, "denied"), "wait_error": TimeoutError("x"),
      "close_raises": OSError(6, "CloseHandle failed")}, "its membership could not be read", ["not proved ended", "was not released"]),
], ids=["assignment-refused-kill-and-wait-fail", "assignment-refused-cleanup-complete", "not-a-member-release-refused",
        "membership-unreadable-everything-fails"])
def test_a_refused_launch_reports_its_cleanup_apart_from_the_refusal(fc, seams, primary, unresolved):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T B1: kill and wait errors were dropped on the assumption that closing the job ends the
    process). The refusal stays the primary error; ending the never-resumed process through its own handle, reaping it, the
    job's accounting and the job's release are each recorded on their own; closing the job is never counted on to end a
    process whose membership was never established. ``complete`` only when the process is reaped and the job released."""
    order: list = []
    with pytest.raises(fc.OwnershipUnavailable, match=primary) as refused:
        fc.launch_owned(["uv", "sync"], **_launching(fc, order, **seams))
    cleanup = refused.value.cleanup
    assert "resume" not in order and order[-1] == "close" and order.count("close") == 1
    assert cleanup["process"]["pid"] == 4242 and cleanup["job"]["accounting"] == {"active": 0, "ever": 3}
    assert cleanup["process"]["kill"] == ("ok" if "kill_error" not in seams else f"OSError: {seams['kill_error']}")
    assert cleanup["process"]["reaped"] is ("wait_error" not in seams)
    assert [next(fragment for fragment in unresolved if fragment in entry) for entry in cleanup["unresolved"]] == unresolved
    assert cleanup["complete"] is (not unresolved)
    assert primary in str(refused.value) and "unresolved" not in str(refused.value), "the refusal is the refusal"


def test_a_refused_launch_with_unresolved_cleanup_is_named_in_the_stop_record(fc, fw, copy):
    """Through the seam: the launcher's refusal is recorded as the operation's problem, its cleanup apart, and an unresolved
    cleanup is listed -- the stop is never credited."""
    order: list = []
    boot = _Bootstrap(run_s=0.2)
    launch = functools.partial(fc.launch_owned, **_launching(fc, order, assign=OSError(5, "denied"),
                                                             kill_error=OSError(5, "denied"), wait_error=TimeoutError("x")))
    seam = _seam(fc, boot, copy, stop_bound_s=5.0, launcher=launch)
    assert boot._pip(*_base_sync(copy), lambda line: None) == -1
    job = seam.stop["operation_job"]
    assert job["owned_before_execution"] is False and "could not be placed" in job["problem"]
    assert job["refusal_cleanup"]["complete"] is False and "not proved ended" in job["unresolved"][0]
    assert seam.stop["outcome"] != fc.TERMINATED and seam.stop["watcher_finished"] is True


def test_a_runner_without_the_owned_launch_seam_is_never_asked_to_start_the_intended_sync(fc, copy):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T B1: the compatibility branch called a runner that has no ``launch`` seam). The intended
    sync is refused before anything is called -- no ordinary Popen, no taskkill tree, no unscoped stop -- as a start that
    failed (-1), and said so; a runner whose signature cannot be read is no seam either. Other commands still run."""

    class Opaque:
        def __call__(self, command, env, log, launch=None):
            raise AssertionError("never called")

        @property
        def __signature__(self):
            raise ValueError("no signature")

    for runner, fragment in ((lambda command, env, log: pytest.fail("the seam-less runner was called"),
                              "takes no operation launcher"), (Opaque(), "signature cannot be read")):
        boot = _Bootstrap(run_s=0.05)
        boot._pip = runner
        seam = _seam(fc, boot, copy, stop_bound_s=5.0)
        logged: list = []
        assert boot._pip(*_base_sync(copy), logged.append) == -1
        job = seam.stop["operation_job"]
        assert job["not_started"] is True and job["owned_before_execution"] is False and fragment in job["problem"]
        assert seam.stop["outcome"] == "unobserved" and seam._watcher is None
        assert seam.commands[-1]["refused"] is True and seam.refused == [], "not an offline refusal"
        assert any("was not started" in line for line in logged)
    plain = _Bootstrap(run_s=0.05)
    plain._pip = lambda command, env, log: 0
    _seam(fc, plain, copy, stop_bound_s=5.0)
    assert plain._pip(*_uv_venv(copy), lambda line: None) == 0


def test_a_runner_that_fails_after_the_start_still_records_every_terminal_observation(fc, copy):
    """Exceptional paths strand nothing (v0.8.2 Phase 9B-1U): the watcher is released and joined before the operation is
    released, the operation's release is checked, the runner's failure, the watcher's end and the outcome are recorded, and
    only then does the failure propagate."""
    order: list = []
    boot = _Bootstrap(run_s=0.05)

    def fails(command, env, log, launch=None):
        launch(command, env=env)
        order.append("runner-failed")
        raise RuntimeError("the runner failed after the start")

    boot._pip = fails
    seam = _seam(fc, boot, copy, stop_bound_s=5.0, launcher=_launcher(order), settle_s=0.05)
    with pytest.raises(RuntimeError, match="after the start"):
        boot._pip(*_base_sync(copy), lambda line: None)
    assert order[-2:] == ["runner-failed", "close"] and not seam._watcher.is_alive()
    stop = seam.stop
    assert stop["watcher_finished"] is True and stop["runner_error"] == "RuntimeError: the runner failed after the start"
    assert stop["operation_job"]["release"]["ok"] is True and stop["operation_job"]["closed"] is True
    assert stop["outcome"] == "unobserved" and "answer" not in stop["intended"]


def _launcher(order: list, **job):
    """A stand-in for ``fresh_copy.launch_owned``: the registered process carries its operation job."""
    def launch(command, **kwargs):
        proc = _Proc(command, running=True)
        proc.act_operation = _OpJob(order, **job)
        proc.act_operation.facts = {"owned_before_execution": True, "created_suspended": True, "assigned": True,
                                    "member": True, "breakaway_allowed": False}
        order.append("launched")
        return proc
    return launch


def test_the_runner_launches_only_the_intended_sync_into_its_own_job_and_always_releases_it(fc, fw, copy):
    """The seam passes its operation launcher for the copy's own base sync only. After the runner returns, the operation job's
    own accounting is read (what is left active in it) and the job is released -- kill on close is cleanup, recorded apart,
    never the proof of the interruption."""
    order: list = []
    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, launcher=_launcher(order), settle_s=0.2)
    assert boot._pip(*_base_sync(copy), lambda line: None) == boot.PIP_STOPPED
    assert boot.launched and order == ["launched", "holds", "terminate", "close"]
    job = seam.stop["operation_job"]
    assert job["owned_before_execution"] is True and job["breakaway_allowed"] is False and job["closed"] is True
    assert job["after"]["active"] == 0 and job["after"]["ever"] == 3
    assert seam.stop["outcome"] == fc.TERMINATED
    assert _judged(fw, copy, seam) == {"identity": [], "interrupted": [], "retired": [], "readiness": []}
    other: list = []
    plain = _Bootstrap(run_s=0.05)
    _seam(fc, plain, copy, stop_bound_s=5.0, launcher=_launcher(other))
    assert plain._pip(*_uv_venv(copy), lambda line: None) == 0 and plain.launched == [] and other == []


@pytest.mark.parametrize("accounting, fragment", [
    (((2, 4),), "still counted 2 active process(es)"),
    ((OSError("QueryInformationJobObject failed"),), "could not be read"),
], ids=["owned-descendant-survives", "accounting-unreadable"])
def test_a_survivor_in_the_operation_job_or_an_unreadable_one_is_never_a_clean_interruption(fc, fw, copy, accounting, fragment):
    order: list = []
    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, launcher=_launcher(order, accounting=accounting), settle_s=0.1)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["operation_job"]["closed"] is True, "released on every path"
    assert any(fragment in problem for problem in _judged(fw, copy, seam)["interrupted"]), _judged(fw, copy, seam)


def test_the_operation_job_is_released_when_the_runner_fails_or_the_release_fails(fc, copy):
    order: list = []
    boot = _Bootstrap(run_s=0.05)
    real = boot._pip

    def fails(command, env, log, launch=None):
        launch(command, env=env)
        raise RuntimeError("the runner failed after the start")

    boot._pip = fails
    seam = _seam(fc, boot, copy, stop_bound_s=5.0, launcher=_launcher(order), settle_s=0.05)
    with pytest.raises(RuntimeError):
        boot._pip(*_base_sync(copy), lambda line: None)
    assert order[-1] == "close" and seam.stop["operation_job"]["closed"] is True
    boot._pip = real
    broken: list = []
    seam = _seam(fc, boot, copy, stop_bound_s=5.0, launcher=_launcher(broken, close_raises=True), settle_s=0.05)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["operation_job"]["closed"] is False and "CloseHandle failed" in seam.stop["operation_job"]["close_error"]


@pytest.mark.parametrize("facts, production, outcome", [
    ({"owned_before_execution": False, "problem": "OwnershipUnavailable: no job"}, None, "ownership-unproved"),
    (None, None, "ownership-unproved"),
    ({"owned_before_execution": True, "created_suspended": True, "assigned": True, "member": True, "breakaway_allowed": True},
     None, "ownership-unproved"),
    (None, {"owned": False, "why": "unproved"}, "ownership-unproved"),
], ids=["launch-refused", "no-launch-record", "breakaway-allowed", "production-found-no-owned-job"])
def test_a_stop_of_an_operation_not_proved_owned_is_never_an_interruption(fc, fw, copy, facts, production, outcome):
    order: list = []
    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, launcher=_launcher(order), settle_s=0.05)
    boot._pip(*_base_sync(copy), lambda line: None)
    stop = json.loads(json.dumps(seam.stop))
    if facts is None:
        stop.pop("operation_job", None)
    else:
        stop["operation_job"] = dict(facts, after={"active": 0, "ever": 3, "settled_s": 0.0}, closed=True)
    if production is not None:
        stop["production"]["operation"] = production
    assert fc.stop_outcome(stop) == outcome
    assert any(outcome in problem for problem in fw.stop_problems(_stop_record(stop), copy, _uv(copy), tree=_CLEAN_TREE)["identity"])


def test_a_launch_the_job_refused_leaves_the_stop_unresolved_and_names_why(fc, fw, copy):
    """Through the seam: the launcher could not establish ownership, so the sync never ran owned; the production stop then
    finds no operation job, terminates nothing and answers False -- the outcome names the unproved ownership."""
    boot = _Bootstrap(run_s=0.5)

    def unowned(command, **kwargs):
        return _Proc(command, running=True)  # what a launcher that established nothing would hand back

    seam = _seam(fc, boot, copy, stop_bound_s=10.0, launcher=unowned)
    boot._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["production"]["operation"]["owned"] is False and seam.stop["production_said_running"] is False
    assert seam.stop["outcome"] == "ownership-unproved"
    assert seam.stop["operation_job"]["owned_before_execution"] is False


def _uv(copy):
    from shared import uv_runner

    return uv_runner.uv_exe(copy)


#: An inert stand-in for the intended sync: it starts a child that starts a grandchild and exits at once (a descendant that
#: outlives its intermediate parent), records who they are, then prints like uv until it is ended. Nothing is installed.
_OWNED_TREE = r"""
import json, os, subprocess, sys, time
from pathlib import Path
barrier, scripts = sys.argv[1], sys.argv[2]
sys.path.insert(0, scripts)
from shared import work_area
middle = ("import subprocess, sys; subprocess.Popen([sys.executable, '-c', "
          "'import json, os, sys, time; sys.path.insert(0, sys.argv[2]); from shared import work_area; "
          "from pathlib import Path; p = Path(sys.argv[1]); "
          "p.with_suffix(\".new\").write_text(json.dumps({\"pid\": os.getpid(), \"created\": work_area._own_creation_time()})); "
          "os.replace(p.with_suffix(\".new\"), p); time.sleep(300)', sys.argv[1], sys.argv[2]])")
subprocess.run([sys.executable, "-c", middle, barrier + ".grandchild", scripts], timeout=60)
deadline = time.monotonic() + 60
while not Path(barrier + ".grandchild").exists() and time.monotonic() < deadline:
    time.sleep(0.02)
me = {"pid": os.getpid(), "created": work_area._own_creation_time(), "grandchild": json.loads(Path(barrier + ".grandchild").read_text())}
Path(barrier + ".new").write_text(json.dumps(me))
os.replace(barrier + ".new", barrier)
while True:
    print("Resolved 1 package", flush=True)
    time.sleep(0.2)
"""


def _wait_json(path: Path, bound: float = 60.0) -> dict:
    deadline = time.monotonic() + bound
    while not path.exists():
        assert time.monotonic() < deadline, f"never appeared: {path}"
        time.sleep(0.02)
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_real_owned_operation_is_interrupted_and_everything_in_its_job_is_ended(fc, tmp_path):
    """The native control (inert Python only; nothing is installed or synced): the production runner starts the operation
    through the qualification's launcher, the scoped production stop ends its root through the held handle with the scoped
    code and then its own Job Object, and the grandchild that outlived its intermediate parent -- invisible to any walk by
    parent links -- is ended because the OS made it a member. An unrelated Python process started by this test is untouched.
    Elsewhere there is no Job Object: the operation is refused before it starts."""
    from shared import bootstrap, work_area

    barrier = tmp_path / "op-barrier"
    command = [sys.executable, "-c", _OWNED_TREE, str(barrier), str(REPO_ROOT / "scripts")]
    lines: list = []
    if sys.platform != "win32":
        assert bootstrap._pip(command, dict(os.environ), lines.append, launch=fc.launch_owned) == -1
        return
    sentinel = __import__("subprocess").Popen([sys.executable, "-c", "import time; time.sleep(300)"], creationflags=0x08000000)
    result: dict = {}
    launched: list = []

    def launch(argv, **kwargs):
        launched.append(fc.launch_owned(argv, **kwargs))
        return launched[-1]

    worker = threading.Thread(target=lambda: result.setdefault("code", bootstrap._pip(command, dict(os.environ), lines.append,
                                                                                       launch=launch)), daemon=True)
    bootstrap.clear_setup_stop()
    worker.start()
    try:
        ids = _wait_json(barrier)
        observed = launched[0]
        assert observed.act_operation.holds(observed) is True and observed.act_operation.breakaway_allowed() is False
        record: dict = {}
        assert bootstrap.request_setup_stop(only=observed, record=record) is True
        worker.join(30)
        assert not worker.is_alive(), "the stop did not end the operation"
        assert result["code"] == bootstrap.PIP_STOPPED and observed.returncode == bootstrap.SCOPED_STOP_EXIT_CODE
        assert record["termination"] == {"requested": True, "exit_code": bootstrap.SCOPED_STOP_EXIT_CODE, "ok": True, "error": 0}
        assert record["operation"] == {"owned": True, "member": True, "job_terminated": True, "job_error": None}
        deadline = time.monotonic() + 15
        while observed.act_operation.accounting()[0] and time.monotonic() < deadline:
            time.sleep(0.02)
        assert observed.act_operation.accounting()[0] == 0, "nothing is left active in the operation's job"
        for identity in (ids, ids["grandchild"]):
            assert work_area.owner_state(identity) == work_area.GONE, identity
        assert sentinel.poll() is None, "an unrelated Python process is untouched"
    finally:
        bootstrap.clear_setup_stop()
        for proc in launched:
            proc.act_operation.close()
        sentinel.kill()
        sentinel.wait(30)


#: Runs inside an OUTER job (as fresh_copy runs inside the qualification's): launches an inert operation through the launcher
#: twice -- rooted in the base interpreter, and in the venv's python.exe launcher (which nests a job of its own that permits
#: breakaway) -- and in each the operation asks for one child that breaks away from its job and one that does not. Reports
#: what Windows answered and whether each child is a member of the OPERATION's job, then ends the operation by its job.
_NESTED_DRIVER = r"""
import ctypes, json, subprocess, sys, time
from ctypes import wintypes
from pathlib import Path
out, fresh_copy, scripts = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
sys.path.insert(0, scripts)
import importlib.util
spec = importlib.util.spec_from_file_location("fc_nested", fresh_copy)
fc = importlib.util.module_from_spec(spec); spec.loader.exec_module(fc)
probe = ("import json, subprocess, sys\n"
         "out = {}\n"
         "for name, flags in (('breakaway', 0x01000000 | 0x08000000), ('plain', 0x08000000)):\n"
         "    try:\n"
         "        out[name] = {'pid': subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], creationflags=flags).pid}\n"
         "    except OSError as exc:\n"
         "        out[name] = {'refused': getattr(exc, 'winerror', None)}\n"
         "print(json.dumps(out)); sys.stdout.flush()\n"
         "import time; time.sleep(120)\n")
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.OpenProcess.restype = wintypes.HANDLE
k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
k.CloseHandle.argtypes = [wintypes.HANDLE]
report = {}
for label, exe in (("base", getattr(sys, "_base_executable", sys.executable)), ("launcher", sys.executable)):
    proc = fc.launch_owned([exe, "-c", probe], stdout=subprocess.PIPE, text=True)
    said = json.loads(proc.stdout.readline())
    entry = {"facts": proc.act_operation.facts, "root_member": proc.act_operation.holds(proc), "said": said}
    for name, child in said.items():
        if "pid" in child:
            handle = k.OpenProcess(0x1000, False, child["pid"])
            inside = wintypes.BOOL(False)
            entry[name + "_in_operation_job"] = bool(handle) and bool(k.IsProcessInJob(handle, proc.act_operation.job.handle, ctypes.byref(inside))) and bool(inside.value)
            if handle:
                k.CloseHandle(handle)
    ok, error = proc.act_operation.terminate()
    proc.wait(30)
    deadline = time.monotonic() + 10
    while proc.act_operation.accounting()[0] and time.monotonic() < deadline:
        time.sleep(0.02)
    entry.update(terminated=ok, active_after=proc.act_operation.accounting()[0])
    proc.act_operation.close()
    report[label] = entry
out.write_text(json.dumps(report))
"""


def test_the_operation_job_nests_inside_the_qualification_job_and_nothing_breaks_away_from_it(fc, tmp_path):
    """Native composition (inert Python only): the launcher runs inside an outer Job Object, as ``fresh_copy`` runs inside the
    qualification's, and the operation's own job nests in it (the outer job still counts it). Measured on HOME-PC: a process
    directly in the operation's job is refused breakaway (ERROR_ACCESS_DENIED); the venv's python.exe launcher nests a job of
    its own that permits breakaway, but a child that breaks away from it is still a member of the OPERATION's job -- Windows
    keeps it in the first enclosing job that does not permit breakaway -- and ending that job ends it."""
    common = _load("common")
    out = tmp_path / "nested.json"
    argv = [sys.executable, "-c", _NESTED_DRIVER, str(out), str(QUALIFICATION / "fresh_copy.py"), str(REPO_ROOT / "scripts")]
    (tmp_path / "run").mkdir()
    with open(tmp_path / "run" / "output.log", "wb") as output:
        code, ended, tree = common.run_owned(argv, output, dict(os.environ), tmp_path / "run", 180)
    if sys.platform != "win32":
        assert code != 0 and not out.exists(), "elsewhere the operation is refused before it starts"
        return
    assert (code, ended) == (0, "exited"), (tmp_path / "run" / "output.log").read_bytes()[-2000:]
    report = json.loads(out.read_text(encoding="utf-8"))
    for label in ("base", "launcher"):
        entry = report[label]
        assert entry["root_member"] is True and entry["facts"]["owned_before_execution"] is True, entry
        assert entry["plain_in_operation_job"] is True, entry
        assert entry["terminated"] is True and entry["active_after"] == 0, entry
    assert report["base"]["said"]["breakaway"] == {"refused": 5}, report["base"]
    assert report["launcher"]["breakaway_in_operation_job"] is True, report["launcher"]
    assert tree["ever"] >= 6, f"the outer job counted the nested operations too: {tree}"
    assert tree["confirmed"] is True, tree


def test_a_native_operation_whose_job_cannot_take_it_never_runs(fc, tmp_path):
    """Native refusal before execution: the process is really created suspended; its assignment is refused (a stand-in for
    a nested-job refusal), so it is ended unrun -- the file its first statement would write never appears."""
    marker = tmp_path / "ran"
    if sys.platform != "win32":
        with pytest.raises(fc.OwnershipUnavailable):
            fc.launch_owned([sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"])
        return
    from tts import qwen3_process

    jobs: list = []

    def refusing():
        operation = fc.OperationJob(qwen3_process.ProcessJob())
        operation.assign = lambda proc: (_ for _ in ()).throw(OSError(5, "Access is denied"))
        jobs.append(operation)
        return operation

    with pytest.raises(fc.OwnershipUnavailable, match="could not be placed") as refused:
        fc.launch_owned([sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"], job_factory=refusing)
    time.sleep(1.0)
    assert not marker.exists(), "the operation never ran a statement"
    assert jobs and jobs[0].job.handle is None, "its Job Object was released"
    # v0.8.2 Phase 9B-1U: the cleanup is its own record -- the real suspended process ended through its own handle and reaped
    # (never left to the job, which it never joined: the job's own accounting counted nothing), the job released, checked.
    cleanup = refused.value.cleanup
    assert cleanup["process"]["kill"] == "ok" and cleanup["process"]["reaped"] is True, cleanup
    assert cleanup["job"] == {"accounting": {"active": 0, "ever": 0}, "release": {"checked": True, "ok": True, "error": None}}
    assert cleanup["unresolved"] == [] and cleanup["complete"] is True


def test_an_offline_arm_never_starts_a_uv_command_that_could_go_online(fc, copy):
    boot = _Bootstrap(run_s=0.01)
    seam = fc.RunnerSeam(boot, copy, offline=True).install()
    assert boot._pip(*_base_sync(copy, offline=False), lambda line: None) == -1
    assert boot.started == [] and len(seam.refused) == 1 and seam.refused[0]["offline"] is False
    assert seam.commands[0]["refused"] is True and seam.events[0] == {"seq": 0, "uv": seam.commands[0]}
    assert boot._pip(*_base_sync(copy, offline=True), lambda line: None) == 0 and len(boot.started) == 1
    assert seam.commands[1]["answer"] == 0 and seam.commands[1]["base_sync"] is True
    online = _Bootstrap(run_s=0.01)
    fc.RunnerSeam(online, copy, offline=False).install()
    assert online._pip(*_base_sync(copy, offline=False), lambda line: None) == 0 and len(online.started) == 1


# =========================================================================== 9A-01 / 9B-1F: Scenario C's failure and recovery
@pytest.mark.parametrize("facts, state", [
    ({"venv": False}, "absent"),
    ({"venv": True, "python": False}, "nonrunnable"),
    ({"venv": True, "python": True, "runs": False}, "nonrunnable"),
    ({"venv": True, "python": True, "runs": True, "modules_present": False}, "missing-packages"),
    ({"venv": True, "python": True, "runs": True, "modules_present": True,
      "readiness": {"receipt": False, "current": False, "import_proof": False}}, "unproved-files"),
    ({"venv": True, "python": True, "runs": True, "modules_present": True,
      "readiness": {"receipt": True, "current": True, "import_proof": False}}, "unproved-files"),
    ({"venv": True, "python": True, "runs": True, "modules_present": True,
      "readiness": {"receipt": True, "current": True, "import_proof": True}}, "ready"),
], ids=["absent", "no-interpreter", "does-not-run", "missing-packages", "files-without-receipt", "files-without-import-proof", "ready"])
def test_the_state_a_setup_left_is_classified_by_what_was_observed(fc, facts, state):
    assert fc.classify_environment(facts) == state


@pytest.mark.parametrize("exists, answer, route", [
    (False, None, "first-run"), (True, 3, "repair"), (True, 1, "repair"), (True, "did not start: OSError", "repair"),
    (True, 0, "launch-only")], ids=["no-interpreter", "repair-asked", "check-failed", "did-not-start", "launch"])
def test_the_next_start_takes_the_launchers_own_route(fc, exists, answer, route):
    """``Setup_and_Run-audiobook-creation-tool.bat``: no ``.venv\\Scripts\\python.exe`` is a first run; a ``--venv-check`` that
    does not answer 0 (the interpreter failing to start included) is a repair; 0 is the launch path."""
    assert fc.launcher_route(exists, answer) == route


def _failed_setup(**more) -> dict:
    """C's offline setup as fresh_copy records the intended failure (the evidence builder's, whose events the real seams are
    held to in the next test): the offline base sync failed with production's recognized cache-miss diagnostic, the download
    question it leads to followed it at once and was refused, and setup ended failed leaving an unfinished environment."""
    record = _builder_results()["C-offline"]
    record.update(more)
    return record


@functools.lru_cache(maxsize=None)
def _builder_json(state: str) -> str:
    import tempfile

    import qualification_evidence as qe  # noqa: PLC0415 - files/tests support module

    with tempfile.TemporaryDirectory() as folder:
        return json.dumps(qe.FreshWindows(Path(folder), POLICY["scenarios"]["fresh-windows"]["pass_requires"], c_state=state).results)


def _builder_results(state: str = "missing-packages") -> dict:
    """Every fresh-windows child record as the evidence builder writes it (complete and consistent), a fresh copy each time."""
    return json.loads(_builder_json(state))


@pytest.mark.parametrize("change, fragment", [
    (lambda r: r.update(events=r["events"][:1], steps=[[0, "a"], [1, "b"]]), "safe early refusal"),
    (lambda r: r["events"][1]["uv"].update(answer=0), "did not fail"),
    (lambda r: r["events"][1]["uv"].update(answer=-37), "exit status of uv's own"),
    (lambda r: r["events"][1]["uv"].update(cache_miss={"recognized": False, "marker": None, "line": None}),
     "did not recognize a package-cache miss"),
    (lambda r: r["events"].pop(2), "did not follow that sync directly"),
    (lambda r: r["events"][2].update(after_uv=0), "did not follow that sync directly"),
    (lambda r: r["events"][2].update(answer=True), "a download was agreed to"),
    (lambda r: r["events"].append({"seq": 3, "uv": {"subcommand": "sync", "offline": False, "base_sync": True, "answer": 0}}),
     "could go online was started"),
    (lambda r: r.update(ok=True), "did not end failed"),
    (lambda r: r["environment"].update(state="ready"), "not an unfinished one"),
    (lambda r: r.pop("events"), "no record of what setup ran"),
    (lambda r: [event.pop("seq") for event in r["events"]], "do not carry their order"),
], ids=["early-refusal", "sync-succeeded", "unrelated-exit", "not-recognized", "no-question", "unrelated-question", "consented",
        "online-sync", "setup-succeeded", "false-ready", "no-record", "unordered"])
def test_only_the_intended_package_cache_miss_is_credited_as_scenario_cs_failure(fw, change, fragment):
    assert fw.cache_miss_problems(_failed_setup()) == []
    record = _failed_setup()
    change(record)
    assert any(fragment in problem for problem in fw.cache_miss_problems(record)), fw.cache_miss_problems(record)


def test_the_real_seams_record_the_cache_miss_and_the_question_it_leads_to_in_order(fc, fw, copy, monkeypatch):
    """The runner's seams around a stand-in production: the copy's offline base sync prints uv's cache-miss line and fails
    with uv's own exit status, then production asks the download question, which the offline arm refuses. The events carry
    their order, production's reading of that command's own output (``bootstrap._OFFLINE_MISSING_MARKERS``) and the command
    the question followed -- exactly the shape the evidence builder writes; an unrelated question is named as such."""
    from shared import uv_runner

    # Revision 51: the copy is a Windows copy (this scenario's judge names its uv as files\\runtime-data\\uv\\uv.exe); on any
    # other host the seam and the commands it records take that layout's uv, as they do on Windows by themselves.
    if sys.platform != "win32":
        windows_uv = functools.partial(uv_runner.uv_exe, platform="win32")
        monkeypatch.setattr(uv_runner, "uv_exe", lambda root, platform=None: windows_uv(root))
    line = "  error: Network connectivity is disabled, but the requested data wasn't found in the cache"
    boot = _Bootstrap(run_s=0.01, says=[line], exit_code=2)
    events: list = []
    seam = fc.RunnerSeam(boot, copy, offline=True, events=events).install()
    fc.ConsentSeam(boot, answer=False, events=events).install()
    assert boot._pip(*_uv_venv(copy), lambda text: None) == 2
    assert boot._pip(*_base_sync(copy), lambda text: None) == 2
    question = "Some of the app's Python packages are not kept on this computer yet, so they cannot be installed offline."
    assert boot._ask_download_consent(lambda text: None, question) is False
    assert [event["seq"] for event in events] == [0, 1, 2]
    assert events[1]["uv"]["cache_miss"] == {"recognized": True, "marker": "network connectivity is disabled", "line": line}
    assert events[2] == {"seq": 2, "consent": question, "answer": False, "after_uv": 1}
    built = _failed_setup()["events"]
    assert [sorted(event) for event in events] == [sorted(event) for event in built]
    assert sorted(events[1]["uv"]) == sorted(built[1]["uv"]) and seam.commands[1]["base_sync"] is True
    record = _failed_setup(copy=str(copy), events=events, uv_commands=seam.commands)
    assert fw.cache_miss_problems(record) == [], fw.cache_miss_problems(record)


def _moved(records: dict, copy: Path, run_root: Path) -> dict:
    """The evidence builder's records, moved from its scratch copy and run folder to this test's own."""
    import qualification_evidence as qe  # noqa: PLC0415 - files/tests support module

    text = json.dumps(records)
    for old, new in ((qe.copy_of("C"), str(copy)),
                     (qe.SCRATCH.replace("fw", "outputs") + "\\run\\qualification", str(run_root))):
        text = text.replace(json.dumps(old)[1:-1], json.dumps(new)[1:-1])
    moved = json.loads(text)
    if os.sep == "\\":
        return moved
    # Revision 51: elsewhere the rest of a moved path keeps the builder's Windows separators, which are no separators there
    # (".../Audiobook Creation Tool\\files\\bin\\ffmpeg.exe" is not inside the copy); a moved path takes this platform's.
    prefixes = tuple(str(folder) + "\\" for folder in (copy, run_root))

    def local(value):
        if isinstance(value, dict):
            return {key: local(item) for key, item in value.items()}
        if isinstance(value, list):
            return [local(item) for item in value]
        if isinstance(value, str) and value.startswith(prefixes):
            return value.replace("\\", os.sep)
        return value

    return local(moved)


def _scenario_c(fw, tmp_path, monkeypatch, *, state="missing-packages", python_exists=True, check=0, records=None):
    """Drive the real ``Fresh.third`` with stand-ins for extraction, seeding, the launcher's check and each step's child:
    returns the checks it recorded and the steps it asked for ``(label, python, mode, offline, extra)``. Each child's record is
    the evidence builder's for *state* (complete and consistent, v0.8.2 Phase 9B-1S), moved to this test's copy."""
    checks: dict = {}
    asked: list = []
    run = SimpleNamespace(root=tmp_path / "run", check=lambda name, ok, detail="", **facts: checks.__setitem__(name, (bool(ok), detail)) or ok,
                          log=lambda text: None)
    fresh = fw.Fresh(run, tmp_path, _Boundary())
    copy = tmp_path / "C" / "Audiobook Creation Tool"
    (copy / "files" / "runtime-data" / "logs").mkdir(parents=True)
    (copy / "files" / "runtime-data" / "logs" / "setup_1.log").write_text("log", encoding="utf-8")
    venv = copy / ".venv" / "Scripts" / "python.exe"
    if python_exists:
        venv.parent.mkdir(parents=True)
        venv.write_bytes(b"stand-in")
    monkeypatch.setattr(fresh, "extract", lambda archive, name: copy)
    monkeypatch.setattr(fresh, "seed", lambda first, target, name, cache: {
        "transplanted": [], "copied": {"a": 1, "b": 1, "c": 1}, "proved": {"uv": "the pinned uv", "python archive": "the pinned archive"}})
    # The launcher's check after the failed setup, again before the recovery (the offline start left the state as it was),
    # and once more after the recovery.
    checks_asked = iter([check, check, 0, 0])
    monkeypatch.setattr(fresh, "venv_check", lambda copy_, name: next(checks_asked))
    defaults = _moved({label: result for label, result in _builder_results(state).items() if label.startswith("C-")},
                      copy, run.root)
    for label, change in (records or {}).items():
        change(defaults[label])

    def act(label, copy_, python, mode, *, offline, name, timeout, extra=()):
        asked.append((label, python, mode, offline, list(extra)))
        return defaults.get(label)

    monkeypatch.setattr(fresh, "act", act)
    fresh.third(tmp_path / "archive.zip", tmp_path / "A")
    return checks, asked, copy


def _failing(checks):
    return sorted(name for name, (ok, _detail) in checks.items() if not ok)


def test_scenario_c_passes_only_with_the_intended_failure_the_launchers_route_and_a_proved_recovery(fw, tmp_path, monkeypatch):
    checks, asked, copy = _scenario_c(fw, tmp_path, monkeypatch)
    assert _failing(checks) == [], {name: checks[name] for name in _failing(checks)}
    venv = str(copy / ".venv" / "Scripts" / "python.exe")
    assert [step[0] for step in asked] == ["C-offline", "C-next-start-offline", "C-tools", "C-next-start-online", "C-status"]
    assert asked[1][1] == venv and asked[1][3] is True and "--consent-yes" not in asked[1][4], "offline: the launch path, never consented"
    assert asked[3][3] is False and asked[3][4] == ["--consent-yes"], "only the declared online recovery has the network"
    exact = POLICY["scenarios"]["fresh-windows"]["pass_requires"]["exact"]
    c_names = {name for name in checks if name.startswith("C:")}
    assert c_names <= set(exact["checks"]) | set(exact.get("conditional_checks", {}))


@pytest.mark.parametrize("state, python_exists, check, route", [
    ("absent", False, None, "first-run"), ("nonrunnable", True, 3, "repair")], ids=["absent", "nonrunnable"])
def test_an_absent_or_nonrunnable_environment_is_restarted_through_the_launchers_own_entrypoint(fw, tmp_path, monkeypatch, state,
                                                                                              python_exists, check, route):
    """A first run or a repair runs on the app's own Python and never opens the application on the unfinished copy."""
    checks, asked, copy = _scenario_c(fw, tmp_path, monkeypatch, state=state, python_exists=python_exists, check=check,
                                      records={"C-next-start-offline": lambda r: r.update(route=route)})
    fw._app_modules()
    from shared import app_python

    managed = str(app_python.managed(copy, platform="win32"))
    assert asked[1][0] == "C-next-start-offline" and asked[1][1] == managed
    assert "C-tools" not in [step[0] for step in asked]
    assert checks["C: the next start takes the launcher's own route for that state"][0] is True


@pytest.mark.parametrize("records, failing", [
    ({"C-offline": lambda r: r.update(events=r["events"][:1], steps=[[0, "a"]])},
     "C: setup reached its base package sync and failed there for want of the package cache (the intended failure)"),
    ({"C-offline": lambda r: r["environment"].update(route="repair")}, "C: the next start takes the launcher's own route for that state"),
    ({"C-next-start-offline": lambda r: r.update(route="repair")},
     "C: (headless) the next start does not take the failed setup for a finished installation"),
    ({"C-offline": lambda r: r["environment"].update(state="ready")},
     "C: the state the failed setup left is recorded, and it is not a finished installation"),
    ({"C-offline": lambda r: r.update(readiness={"receipt": True, "current": False, "import_proof": False})},
     "C: the failed setup published no readiness"),
    ({"C-next-start-online": lambda r: r.update(reconciled=False)},
     "C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself"),
    ({"C-next-start-online": lambda r: r["after"].update(modules_present=False)},
     "C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself"),
    ({"C-status": lambda r: r["readiness"].update(receipt=False)},
     "C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its receipt "
     "and import proof, the user profile, and the launcher's own check"),
    ({"C-status": lambda r: r["readiness"].update(import_proof=False)},
     "C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its receipt "
     "and import proof, the user profile, and the launcher's own check"),
    ({"C-status": lambda r: r["environment"].update(state="unproved-files")},
     "C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its receipt "
     "and import proof, the user profile, and the launcher's own check"),
    ({"C-status": lambda r: r.update(sentence_data_problem=None)}, "C: the sentence data is in place or its deferral is said"),
], ids=["early-refusal-credited", "wrong-route", "wrong-entrypoint", "false-ready-state", "false-readiness", "incomplete-recovery",
        "partial-dependencies", "missing-receipt", "missing-import-proof", "unproved-recovery", "sentence-data-unsaid"])
def test_scenario_c_refuses_each_false_failure_route_or_recovery(fw, tmp_path, monkeypatch, records, failing):
    checks, _asked, _copy = _scenario_c(fw, tmp_path, monkeypatch, records=records)
    assert failing in _failing(checks), _failing(checks)


# =========================================================================== 9A-01: the scenario's PASS is the whole scenario
def _check_names(*paths: Path, values: dict | None = None) -> set[str]:
    """Every check name a runner can record when its case passes, read from its source. ``values`` gives what a placeholder
    stands for (``{name}`` is ``A`` in fresh_windows.py, the only copy that uses it); a name that still starts with a
    placeholder (the per-step failure check ``{label}: ...``) is never part of a PASS."""
    values = {"name": "A", **(values or {})}
    names = set()
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "check" and node.args):
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                names.add(first.value)
            elif isinstance(first, ast.JoinedStr):
                text = "".join(part.value if isinstance(part, ast.Constant) else
                               values.get(ast.unparse(part.value), "{" + ast.unparse(part.value) + "}") for part in first.values)
                if not text.startswith("{"):
                    names.add(text)
    return names


def _act_calls(path: Path) -> dict[str, dict]:
    """``{label: {"mode", "offline"}}`` of every ``self.act(label, copy, python, mode, offline=...)`` in a runner's source."""
    calls = {}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "act" and node.args
                and isinstance(node.args[0], ast.Constant)):
            keywords = {keyword.arg: keyword.value for keyword in node.keywords}
            calls[node.args[0].value] = {"mode": node.args[3].value, "offline": keywords["offline"].value}
    return calls


#: Recorded only when this commit's release candidate is already built (``candidate_binding``): the contract's one condition.
OPTIONAL = {"package: the archive is byte-identical to this commit's release candidate"}
#: Scenario C's launch-path branch (v0.8.2 Phase 9B-1F): the launcher opens the application on an unfinished installation only
#: when the state setup left routes the next start to its launch path, which C-offline's own record names.
LAUNCH_PATH = {"run": "C-offline", "field": "environment.route", "equals": "launch-only"}


def _launch_path_branch(path: Path) -> tuple[set[str], set[str]]:
    """The check names and child labels inside ``Fresh.third``'s ``if route == "launch-only":`` branch, read from its source."""
    third = next(node for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                 if isinstance(node, ast.FunctionDef) and node.name == "third")
    branch = [node for node in ast.walk(third) if isinstance(node, ast.If) and ast.unparse(node.test) == "route == 'launch-only'"]
    assert len(branch) == 1, "Scenario C has exactly one launch-path branch"
    checks, labels = set(), set()
    for node in ast.walk(branch[0]):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args and isinstance(node.args[0], ast.Constant):
            (checks if node.func.attr == "check" else labels if node.func.attr == "act" else set()).add(node.args[0].value)
    return checks, labels


def test_the_policy_names_exactly_the_fresh_windows_runners_checks_and_children(fw):
    """v0.8.2 Phase 9B-1F: the exact contract is the runner's own list, check by check and child by child: a check or a child
    the runner stops recording is missing from every PASS it could write, and one the policy does not name is refused. What
    the runner records only on Scenario C's launch path is required exactly when C-offline's record names that route."""
    exact = POLICY["scenarios"]["fresh-windows"]["pass_requires"]["exact"]
    names = _check_names(QUALIFICATION / "fresh_windows.py", QUALIFICATION / "common.py",
                         values={"RECORDINGS_PER_ENGINE": str(fw.RECORDINGS_PER_ENGINE)})
    launch_checks, launch_labels = _launch_path_branch(QUALIFICATION / "fresh_windows.py")
    assert launch_labels == {"C-tools"} and launch_checks
    assert sorted(exact["checks"]) == sorted(names - OPTIONAL - launch_checks)
    assert exact["conditional_checks"] == {**{name: "candidate-bound" for name in OPTIONAL},
                                           **{name: LAUNCH_PATH for name in launch_checks}}
    assert exact["conditional_runs"] == {"C-tools": LAUNCH_PATH}
    calls = _act_calls(QUALIFICATION / "fresh_windows.py")
    assert sorted(exact["runs"]) == sorted(calls)
    for label, spec in exact["runs"].items():
        assert (spec["mode"], spec["offline"], spec["finished"]) == (calls[label]["mode"], calls[label]["offline"], True), label
    assert set(exact["runs"]["C-offline"]["environment.route"]) == set(fw.fresh_copy.ROUTES)
    assert exact["platform"] == "win32" and exact["identity"] == ["archive", "offline_boundary"]
    assert exact["offline_boundary_controls"] == list(fw.common.BOUNDARY_CONTROLS)


def test_the_policy_names_exactly_the_optional_engines_checks_and_children(oe):
    """v0.8.2 Phase 9B-1F (Group C): the structural inventory of each watched folder and the full content reading of each
    engine's protected files are separate checks, named for what each measures; the identity records the boundary, the
    exact prerequisites and the protected files' readings."""
    exact = POLICY["scenarios"]["optional-engines"]["pass_requires"]["exact"]
    matrix = exact["check_matrix"][0]
    assert matrix["prefixes"] == [f"{engine} / {voice}" for engine, pair in oe.VOICES.items() for voice in pair]
    found = _check_names(QUALIFICATION / "optional_engines.py", QUALIFICATION / "common.py", values={"name": "<N>", "engine": "<E>"})
    assert sorted(matrix["suffixes"]) == sorted(n[len("<N>"):] for n in found if n.startswith("<N>"))
    watched = oe.watched_folders(REPO_ROOT, {engine: {"environment": REPO_ROOT} for engine in oe.VOICES})
    expected = ({n for n in found if "<N>" not in n and "<E>" not in n}
                | {n.replace("<N>", key) for n in found if "<N>" in n and not n.startswith("<N>") for key in watched}
                | {n.replace("<E>", engine) for n in found if "<E>" in n for engine in oe.VOICES})
    assert sorted(exact["checks"]) == sorted(expected)
    assert [n for n in expected if n.startswith("protected ")] and all("SHA-256" in n for n in expected if n.startswith("protected "))
    assert all("names and sizes" in n for n in expected if n.startswith("installed "))
    assert exact["identity"] == ["offline_boundary", "prerequisites", "protected"]
    assert exact["offline_boundary_controls"] == list(oe.common.BOUNDARY_CONTROLS)
    labels = [f"{engine}-{re.sub(r'[^A-Za-z0-9]+', '-', voice).strip('-').lower()}" for engine, pair in oe.VOICES.items()
              for voice in pair]
    assert sorted(exact["runs"]) == sorted(labels)
    assert all(spec == {"finished": True, "state": "SUCCEEDED", "succeeded": 1} for spec in exact["runs"].values())


# =========================================================================== 9A-06: the engine the application would run
@pytest.fixture
def engines_root(tmp_path, monkeypatch):
    """An inert application folder: the engine projects, and Qwen3's own code asked about it (``qwen3_runtime.repo_root``)."""
    from tts import qwen3_runtime

    root = tmp_path / "app"
    for project in _engine_projects():
        for name in ("pyproject.toml", "uv.lock"):
            path = root.joinpath(*project.split("/"), name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("[project]\n", encoding="utf-8")
    (root / "scripts").mkdir(exist_ok=True)
    (root / "files" / "runtime-data").mkdir(parents=True)
    monkeypatch.setattr(qwen3_runtime, "repo_root", lambda: root)
    return root


def _interpreter(folder: Path) -> Path:
    from shared import uv_runner

    python = uv_runner.venv_python(folder)
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"MZ")
    return python


def _ready(monkeypatch, *, qwen3=True):
    """Each engine's own readiness answered ready (the inert folders hold no real environment); the selection stays the app's."""
    from shared import chatterbox_env, kokoro_env
    from tts import qwen3_runtime

    monkeypatch.setattr(kokoro_env, "assess", lambda root: kokoro_env.State(kokoro_env.READY))
    monkeypatch.setattr(chatterbox_env, "assess", lambda root: chatterbox_env.State(chatterbox_env.READY))
    monkeypatch.setattr(qwen3_runtime, "environment_status", lambda: (True, "ok") if qwen3 else (False, "not installed"))


def _sibling(root: Path, key: str) -> Path:
    from tts.engines import registry

    return root.joinpath(*registry.definition(key).environment.split("/"))


def test_the_current_sibling_engines_are_accepted_and_are_what_is_fingerprinted(oe, engines_root, monkeypatch):
    for key in oe.VOICES:
        _interpreter(_sibling(engines_root, key))
    _ready(monkeypatch)
    selected, problems = oe.engine_environments(engines_root)
    assert problems == []
    assert {key: entry["environment"] for key, entry in selected.items()} == {key: _sibling(engines_root, key) for key in oe.VOICES}
    watched = oe.watched_folders(engines_root, selected)
    assert {watched[f"{key}-engine"] for key in oe.VOICES} == {_sibling(engines_root, key) for key in oe.VOICES}
    assert not [path for path in watched.values() if ".venv" in path.parts and "engines" in path.parts], "never the nested folder"
    assert set(oe.VOICES) == {"kokoro", "chatterbox", "qwen3"} and all(len(voices) == 2 for voices in oe.VOICES.values())


def test_an_earlier_qwen3_engine_the_app_would_still_run_is_blocked_never_qualified_in_its_place(oe, engines_root, monkeypatch):
    from tts import qwen3_runtime

    for key in ("kokoro", "chatterbox"):
        _interpreter(_sibling(engines_root, key))
    _interpreter(qwen3_runtime.nested_venv_dir())
    _ready(monkeypatch)  # even when the earlier engine itself answers ready
    selected, problems = oe.engine_environments(engines_root)
    assert selected["qwen3"]["environment"] == qwen3_runtime.nested_venv_dir()
    assert [problem for problem in problems if problem.startswith("qwen3:")] == [problems[0]] and "earlier version's engine" in problems[0]
    _interpreter(_sibling(engines_root, "qwen3"))  # an unfinished new engine beside it: the app still runs the earlier one
    assert any("earlier version's engine" in problem for problem in oe.engine_environments(engines_root)[1])


def test_a_finished_sibling_qwen3_beside_an_earlier_one_is_the_one_selected_and_watched(oe, engines_root, monkeypatch):
    from tts import qwen3_runtime

    for key in oe.VOICES:
        _interpreter(_sibling(engines_root, key))
    _interpreter(qwen3_runtime.nested_venv_dir())
    qwen3_runtime.record_environment_stage(_sibling(engines_root, "qwen3"), qwen3_runtime.STAGE_INSTALLED)
    _ready(monkeypatch)
    selected, problems = oe.engine_environments(engines_root)
    assert problems == [] and selected["qwen3"]["environment"] == _sibling(engines_root, "qwen3")
    assert oe.watched_folders(engines_root, selected)["qwen3-engine"] == _sibling(engines_root, "qwen3")


def test_a_missing_interpreter_or_an_engine_the_app_says_is_not_ready_is_blocked(oe, engines_root, monkeypatch):
    for key in oe.VOICES:
        _sibling(engines_root, key).mkdir(parents=True)
    _ready(monkeypatch, qwen3=False)
    _selected, problems = oe.engine_environments(engines_root)
    for key in oe.VOICES:
        assert any(problem.startswith(f"{key}: its interpreter") for problem in problems), key
    assert "qwen3: not installed" in problems


def test_a_damaged_or_unreceipted_engine_is_judged_by_the_apps_own_readiness_check(oe, engines_root, monkeypatch):
    """No stand-in readiness here: the production ``assess`` of an environment with an interpreter but no receipt, and Qwen3's own
    status of one with no install record, each say why they cannot be used."""
    for key in oe.VOICES:
        _interpreter(_sibling(engines_root, key))
    _selected, problems = oe.engine_environments(engines_root)
    for key in oe.VOICES:
        assert any(problem.startswith(f"{key}: ") for problem in problems), (key, problems)
    assert not any("earlier version's engine" in problem for problem in problems)


def test_optional_engine_sample_rejects_a_success_claim_from_a_failed_child(oe):
    seen = []

    def check(name, ok, detail):
        seen.append((name, ok, detail))
        return ok

    oe.judge(SimpleNamespace(check=check), "qwen3", "Qwen3 - Ryan",
             {"result": {"finished": True, "state": "SUCCEEDED"}, "ended": "exited", "exit": 7, "seconds": 1})
    assert seen == [("qwen3 / Qwen3 - Ryan: the run produced a record", False, "exited, exit 7 after 1 s")]


def test_absent_engines_are_blocked_by_name(oe, engines_root):
    _selected, problems = oe.engine_environments(engines_root)
    assert sorted(problem.split(":")[0] for problem in problems if "interpreter" not in problem) == sorted(oe.VOICES)


def test_the_qwen3_engine_code_must_answer_for_this_folder(oe, engines_root, monkeypatch, tmp_path):
    from tts import qwen3_runtime

    for key in oe.VOICES:
        _interpreter(_sibling(engines_root, key))
    _ready(monkeypatch)
    monkeypatch.setattr(qwen3_runtime, "repo_root", lambda: tmp_path / "another-app")
    _selected, problems = oe.engine_environments(engines_root)
    assert any(problem.startswith("qwen3: the engine code answers for") for problem in problems)


# =========================================================================== 9B-1F Group C: the exact prerequisites and content integrity
_IDS = {"Kokoro Female (Default) - Heart (en-US)": ("kokoro", "af_heart"), "Kokoro Male - George (en-UK)": ("kokoro", "bm_george"),
        "Chatterbox - Female 1": ("chatterbox", "chatterbox-female-1"), "Chatterbox - Male 3": ("chatterbox", "chatterbox-male-3"),
        "Qwen3 - Ryan": ("qwen3", "qwen3-ryan"), "Qwen3 - Male 2": ("qwen3", "qwen3-male-2")}


@pytest.fixture
def app_root(engines_root, monkeypatch):
    """``engines_root`` with Chatterbox's own code asked about it too (its reference folder is found from its file)."""
    from tts import chatterbox_synth

    monkeypatch.setattr(chatterbox_synth, "_repo_root", lambda: engines_root)
    chatterbox_synth._AVAILABILITY_MEMO.clear()
    return engines_root


def test_each_of_the_six_voices_is_resolved_through_the_registry_to_its_own_engine(oe):
    identities = oe.voice_identities()
    assert {label: (item["engine"], item["voice_id"]) for label, item in identities.items()} == _IDS
    assert all(item["registered_for"] == item["engine"] for item in identities.values())


def test_the_protected_files_are_exactly_what_the_production_contracts_pin_for_the_six_voices(oe, app_root):
    """Nothing is read from disk: the list is the contracts' own -- Kokoro's model and each voice's file, Chatterbox Turbo's nine
    files and the two reference recordings, each Qwen3 voice's model manifest and Male 2's recording."""
    from tts import chatterbox_synth, model_assets, qwen3_runtime

    files, problems = oe.protected_files(app_root)
    assert problems == []
    kokoro = model_assets.snapshot_dir(model_assets.kokoro_set())
    expected = {str(kokoro.joinpath(*name.split("/"))): ("kokoro", "model", *model_assets.KOKORO_FILES[name])
                for name in ("config.json", "kokoro-v1_0.pth", "voices/af_heart.pt", "voices/bm_george.pt")}
    chatterbox = model_assets.snapshot_dir(model_assets.chatterbox_set())
    expected.update({str(chatterbox.joinpath(*name.split("/"))): ("chatterbox", "model", *pinned)
                     for name, pinned in model_assets.CHATTERBOX_FILES.items()})
    for voice_id in ("chatterbox-female-1", "chatterbox-male-3"):
        expected[str(chatterbox_synth.reference_source_path(voice_id))] = (
            "chatterbox", "reference", None, chatterbox_synth.get_reference_voice(voice_id).source_sha256)
    for voice_id in ("qwen3-ryan", "qwen3-male-2"):
        spec = qwen3_runtime.model_spec(qwen3_runtime.get_voice(voice_id).model_key)
        expected.update({str(spec.directory.joinpath(*name.split("/"))): ("qwen3", "model", info["size"], info["sha256"])
                         for name, info in spec.files.items()})
    male_2 = qwen3_runtime.get_voice("qwen3-male-2")
    expected[str(qwen3_runtime.reference_path(male_2))] = ("qwen3", "reference", None, male_2.reference_sha256)
    assert {path: (f["engine"], f["role"], f["size"], f["sha256"]) for path, f in files.items()} == expected
    assert sorted(files[str(kokoro / "config.json")]["voices"]) == sorted(label for label, key in _IDS.items() if key[0] == "kokoro")
    assert files[str(kokoro / "voices" / "af_heart.pt")]["voices"] == ["Kokoro Female (Default) - Heart (en-US)"]
    assert all(Path(path).is_relative_to(app_root) for path in files)


def _layout(tmp_path: Path, names=("model.bin", "voice.pt", "reference.wav")) -> tuple[Path, dict]:
    """Small files standing in for protected ones, and a table pinning each as the contracts do (the reference by content)."""
    import hashlib

    folder = tmp_path / "protected"
    folder.mkdir(parents=True)
    files = {}
    for index, name in enumerate(names):
        path = folder / name
        path.write_bytes(f"{name}-{index}".encode() * 64)
        files[str(path)] = {"engine": ("kokoro", "chatterbox", "qwen3")[index % 3], "role": "reference" if name.endswith(".wav") else "model",
                            "size": None if name.endswith(".wav") else path.stat().st_size,
                            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "voices": ["v"]}
    return folder, files


def test_unchanged_protected_files_read_the_same_before_and_after_and_pass(oe, tmp_path):
    folder, files = _layout(tmp_path)
    before = oe.content_identity(files, root=tmp_path)
    assert oe.content_problems(files, before, tmp_path) == []
    after = oe.content_identity(files, root=tmp_path)
    assert oe.content_changes(before, after, tmp_path) == []
    assert {engine: ok for engine, (ok, _detail) in oe.protected_content_verdicts(files, before, after, tmp_path).items()} == \
        {"kokoro": True, "chatterbox": True, "qwen3": True}


def test_a_same_size_replacement_is_invisible_to_the_structural_inventory_and_caught_by_the_content_reading(oe, tmp_path):
    folder, files = _layout(tmp_path)
    before, structure = oe.content_identity(files, root=tmp_path), oe.fingerprint(folder)
    target = folder / "model.bin"
    target.write_bytes(bytes(reversed(target.read_bytes())))  # other bytes, the same size and name
    assert oe.fingerprint(folder) == structure, "names and sizes cannot see it"
    after = oe.content_identity(files, root=tmp_path)
    assert any("model.bin" in change for change in oe.content_changes(before, after, tmp_path))
    assert any("SHA-256 is not the pinned one" in problem for problem in oe.content_problems(files, after, tmp_path))
    verdicts = oe.protected_content_verdicts(files, before, after, tmp_path)
    assert verdicts["kokoro"][0] is False and verdicts["chatterbox"][0] is True


@pytest.mark.parametrize("damage, fragment", [
    (lambda folder: (folder / "voice.pt").unlink(), "missing"),
    (lambda folder: ((folder / "voice.pt").unlink(), (folder / "voice.pt").mkdir()), "not a regular file"),
    (lambda folder: (folder / "voice.pt").write_bytes(b"longer" * 200), "bytes, not the pinned"),
    (lambda folder: (folder / "reference.wav").write_bytes((folder / "model.bin").read_bytes()), "SHA-256 is not the pinned one"),
], ids=["missing-model-file", "directory-in-its-place", "resized", "wrong-asset"])
def test_a_missing_resized_or_wrong_protected_file_is_named(oe, tmp_path, damage, fragment):
    folder, files = _layout(tmp_path)
    damage(folder)
    problems = oe.content_problems(files, oe.content_identity(files, root=tmp_path), tmp_path)
    assert any(fragment in problem for problem in problems), problems


def test_an_unreadable_protected_file_is_named_never_taken_for_an_unchanged_one(oe, tmp_path, monkeypatch):
    folder, files = _layout(tmp_path)
    before = oe.content_identity(files, root=tmp_path)

    def refuse(path):
        if Path(path).name == "voice.pt":
            raise PermissionError(13, "Access is denied")
        return oe.common.sha256(path)

    after = oe.content_identity(files, root=tmp_path, hash_file=refuse)
    assert after[str(folder / "voice.pt")]["problem"].startswith("unreadable (PermissionError")
    assert any("voice.pt" in change for change in oe.content_changes(before, after, tmp_path))
    assert any("unreadable" in problem for problem in oe.content_problems(files, after, tmp_path))


def _junction(link: Path, target: Path) -> None:
    """An inert reparse point inside the test's own folder: a directory junction on Windows (no privilege needed), a
    symbolic link elsewhere."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


@pytest.mark.parametrize("depth", [1, 3], ids=["parent-folder", "deeper-folder"])
def test_a_protected_file_reached_through_a_junction_anywhere_below_the_application_is_refused(oe, tmp_path, depth):
    """v0.8.2 Phase 9B-1S (finding 9B-1F-C1): every component from the application folder down is walked without following a
    reparse point; a junction in ANY of them -- not only the file itself -- refuses the reading, and nothing is hashed."""
    _folder, files = _layout(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "model.bin").write_bytes(b"same bytes as a protected file")
    parent = tmp_path.joinpath(*[f"level{n}" for n in range(depth - 1)])
    parent.mkdir(parents=True, exist_ok=True)
    _junction(parent / "linked", elsewhere)
    path = str(parent / "linked" / "model.bin")
    hashed: list = []
    reading = oe.content_identity([path], root=tmp_path, hash_file=lambda target: hashed.append(target) or "0" * 64)
    assert reading[path]["problem"].startswith("reached through a link, junction or unreadable component") and hashed == []
    assert "linked" in reading[path]["problem"]
    assert oe.path_problem(tmp_path, elsewhere / "model.bin") == "", "the same file reached through real folders is readable"


def test_a_protected_path_outside_the_application_or_climbing_out_of_it_is_refused(oe, tmp_path):
    root = tmp_path / "app"
    root.mkdir()
    (tmp_path / "outside.bin").write_bytes(b"outside")
    for path in (tmp_path / "outside.bin", root / ".." / "outside.bin", root / "sub" / ".." / ".." / "outside.bin"):
        assert oe.path_problem(root, path) == "outside this application's folder", path
        assert oe.content_identity([str(path)], root=root)[str(path)] == {"problem": "outside this application's folder"}


def test_a_component_whose_kind_cannot_be_read_is_refused_never_followed(oe, tmp_path, monkeypatch):
    """``venv_layout.is_link`` fails closed: a component whose attributes cannot be read is treated as a reparse point."""
    _folder, files = _layout(tmp_path)
    real = os.lstat

    def lstat(path, *args, **kwargs):
        if Path(path).name == "protected":
            raise PermissionError(13, "Access is denied")
        return real(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(os, "lstat", lstat)
        reading = oe.content_identity(files, root=tmp_path)
    assert all("unreadable component (protected)" in item["problem"] for item in reading.values()), reading


# --------------------------------------------------------------------------- 9B-1T (Codex's 9B-1S C1): reads that cannot be redirected
def _redirectable(tmp_path: Path) -> tuple[Path, Path, Path, bytes, bytes]:
    """A disposable application root with one protected file two folders down, and a disposable folder OUTSIDE it holding a
    file of the same name with other bytes: ``(root, protected file, outside folder, inside bytes, outside bytes)``."""
    root = tmp_path / "app"
    target = root / "models" / "deep" / "model.bin"
    target.parent.mkdir(parents=True)
    inside, outside = b"the protected bytes " * 64, b"the OUTSIDE bytes!! " * 64
    target.write_bytes(inside)
    elsewhere = tmp_path / "outside" / "deep"
    elsewhere.mkdir(parents=True)
    (elsewhere / "model.bin").write_bytes(outside)
    return root, target, elsewhere.parent, inside, outside


def _swap_in_junction(folder: Path, to: Path) -> str:
    """Replace *folder* with a junction (a symbolic link elsewhere) to *to*; ``"replaced"``, or why Windows refused."""
    try:
        folder.rename(folder.with_name(folder.name + ".orig"))
    except OSError as exc:
        return f"refused ({type(exc).__name__}, winerror {getattr(exc, 'winerror', None)})"
    _junction(folder, to)
    return "replaced"


def _hash_spy(monkeypatch) -> list:
    """Every chunk of bytes any SHA-256 in this process is fed, so a test can show what was (never) hashed."""
    import hashlib

    fed: list = []
    real = hashlib.sha256

    class Spy:
        def __init__(self, data=b""):
            self._digest = real(data)
            if data:
                fed.append(bytes(data))

        def update(self, data):
            fed.append(bytes(data))
            self._digest.update(data)

        def hexdigest(self):
            return self._digest.hexdigest()

    monkeypatch.setattr(hashlib, "sha256", Spy)
    return fed


def test_an_ancestor_replaced_by_a_junction_after_the_walk_is_never_read_through(oe, tmp_path, monkeypatch):
    """Codex's 9B-1S reproduction, deterministically timed: the walk validates the path, then a validated ancestor is replaced
    by a junction to an outside folder holding a same-named file. The reading must refuse -- the outside file is never read or
    hashed (a refusal after hashing it would not be containment)."""
    root, target, outside_folder, inside, outside = _redirectable(tmp_path)
    real = oe.path_problem
    swaps: list = []

    def walk_then_replace(app, path):
        answer = real(app, path)
        if not swaps:
            swaps.append(_swap_in_junction(root / "models", outside_folder))
        return answer

    monkeypatch.setattr(oe, "path_problem", walk_then_replace)
    fed = _hash_spy(monkeypatch)
    reading = oe.content_identity([str(target)], root=root)[str(target)]
    assert swaps == ["replaced"], "the replacement happened between the walk and the reading"
    assert "problem" in reading and "reached through a link, junction or unreadable component" in reading["problem"], reading
    assert not any(outside[:20] in chunk for chunk in fed), "the redirected out-of-root file was never hashed"
    assert reading.get("sha256") != hashlib_sha(outside)


def hashlib_sha(data: bytes) -> str:
    import hashlib

    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("which", ["ancestor", "own-folder"])
def test_a_held_ancestor_cannot_be_replaced_during_the_reading_and_the_file_read_is_the_one_in_it(oe, tmp_path, monkeypatch,
                                                                                                  which):
    """While the leaf is being opened every ancestor is held. On Windows a held folder cannot be renamed away (no delete
    sharing), so the replacement is refused; elsewhere it can be renamed, but the leaf is opened relative to the held folder, so
    the file read is still the one inside the application. Either way the outside bytes are never read.

    Both a higher ancestor and the leaf's own folder are replaced (9B-1T mutation control: a higher ancestor is also pinned
    by the held folder inside it, so only the leaf's own folder -- nothing below it open yet -- shows that the held folder
    itself refuses delete sharing)."""
    root, target, outside_folder, inside, outside = _redirectable(tmp_path)
    real = oe._open_leaf
    swaps: list = []
    folder, to = (root / "models", outside_folder) if which == "ancestor" else (target.parent, outside_folder / "deep")

    def replace_then_open(parent, name):
        if not swaps:
            swaps.append(_swap_in_junction(folder, to))
        return real(parent, name)

    monkeypatch.setattr(oe, "_open_leaf", replace_then_open)
    fed = _hash_spy(monkeypatch)
    reading = oe.content_identity([str(target)], root=root)[str(target)]
    if sys.platform == "win32":
        assert swaps and swaps[0].startswith("refused"), swaps
    else:
        assert swaps == ["replaced"]
    assert reading == {"size": len(inside), "sha256": hashlib_sha(inside)}, reading
    assert not any(outside[:20] in chunk for chunk in fed)


@pytest.mark.parametrize("where", ["root", "ancestor", "leaf"])
def test_the_held_reader_refuses_a_link_anywhere_on_its_own(oe, tmp_path, where):
    """The held reader judges every component itself -- it does not lean on the walk before it: the application root, a
    folder below it, or the protected file itself reached through a junction (a symbolic link elsewhere) is refused, and the
    linked bytes are never read."""
    root, target, outside_folder, inside, outside = _redirectable(tmp_path)
    if where == "root":
        real_root = tmp_path / "real-app"
        root.rename(real_root)
        _junction(root, real_root)
    elif where == "ancestor":
        (root / "models").rename(root / "models.orig")
        _junction(root / "models", outside_folder)
    else:
        target.unlink()
        target.parent.rmdir()
        _junction(target.parent, outside_folder / "deep")  # "deep" itself is the link; model.bin below it
        target = target.parent
    reading = oe._read_held(root, target)
    assert "problem" in reading and ("link" in reading["problem"] or "not a regular file" in reading["problem"]), reading
    assert reading.get("sha256") not in (hashlib_sha(outside),)


def test_a_component_that_cannot_be_held_or_a_failing_read_is_named_and_every_handle_released(oe, tmp_path, monkeypatch):
    """A folder that cannot be opened is an unreadable component; an error in the middle of reading the file is a named
    problem, never a digest; and on every path each folder and file opened is closed again."""
    root, target, _outside, inside, _ = _redirectable(tmp_path)
    opened, closed = [], []
    real_hold, real_leaf, real_close = oe._hold_dir, oe._open_leaf, oe._close_held

    def hold(parent, name):
        if name == "deep" and refuse_folder:
            raise PermissionError(13, "Access is denied")
        held = real_hold(parent, name)
        opened.append(held)
        return held

    def leaf(parent, name):
        fd = real_leaf(parent, name)
        opened.append(fd)
        return fd

    def close(item):
        closed.append(item)
        real_close(item)

    monkeypatch.setattr(oe, "_hold_dir", hold)
    monkeypatch.setattr(oe, "_open_leaf", leaf)
    monkeypatch.setattr(oe, "_close_held", close)
    refuse_folder = True
    reading = oe._read_held(root, target)
    assert "unreadable component" in reading["problem"] and "deep" in reading["problem"], reading
    assert sorted(map(repr, opened)) == sorted(map(repr, closed)), "every folder held was released"
    refuse_folder = False
    opened.clear()
    closed.clear()
    real_read = os.read

    def failing_read(fd, size):
        raise OSError(23, "Data error (cyclic redundancy check)")

    monkeypatch.setattr(os, "read", failing_read)
    reading = oe._read_held(root, target)
    monkeypatch.setattr(os, "read", real_read)
    assert reading["problem"].startswith("unreadable (OSError"), reading
    assert len(opened) >= 3 and sorted(map(repr, opened)) == sorted(map(repr, closed)), (opened, closed)
    opened.clear()
    closed.clear()
    assert oe._read_held(root, target) == {"size": len(inside), "sha256": hashlib_sha(inside)}
    assert sorted(map(repr, opened)) == sorted(map(repr, closed))


def test_a_receipt_or_model_record_reached_through_a_replaced_folder_is_never_read(oe, app_root, monkeypatch):
    """Receipts and model verification records contribute to the proof (their digest, the lock a receipt names), so they
    are read the same contained way: an engine folder replaced by a junction to a forged receipt is refused -- neither its
    digest nor its lock is recorded."""
    import shutil as _shutil

    from shared import engine_env

    for key in oe.VOICES:
        _interpreter(_sibling(app_root, key))
    _ready(monkeypatch)
    selected, _problems = oe.engine_environments(app_root)
    forged_root = app_root.parent / "forged"
    forged = forged_root / "kokoro"
    forged.mkdir(parents=True)
    lock = engine_env.lock_identity(app_root, "kokoro")
    (forged / ".act-environment.json").write_text(json.dumps({"schema": engine_env.RECEIPT_SCHEMA, "engine": "kokoro",
                                                             "lock": lock}), encoding="utf-8")
    real = _sibling(app_root, "kokoro")
    _shutil.rmtree(real)
    _junction(real, forged)
    record = oe.receipts(app_root, selected)["kokoro-engine"]
    assert "sha256" not in record["receipt"] and "link" in record["receipt"].get("problem", ""), record
    assert record["lock"] is None, "a lock read through the junction is never recorded"


# --------------------------------------------------------------------------- 9B-1U (Codex's 9B-1T C1): held records end to end
#: Ordinary ``open`` events (``builtins.open``, ``io.open``, ``Path.read_*``, ``os.open`` by path) of watched files, seen by an
#: audit hook installed once per process and inert unless armed. The held reader opens through handles it holds (Windows
#: ``CreateFileW``; elsewhere ``openat`` of a bare name below a held folder), which name no watched path: any event here is a
#: read of the record by its path.
_OPEN_WATCH: list = []
_OPEN_HOOK: list = []


def _open_hook(event, args):
    if event != "open" or not _OPEN_WATCH or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    for watched, seen in _OPEN_WATCH:
        if path in watched:
            seen.append(watched[path])


@contextlib.contextmanager
def _ordinary_opens(named: dict):
    """Arm the observer for ``{name: path}``; yields the names of the watched files opened the ordinary way, in order."""
    if not _OPEN_HOOK:
        sys.addaudithook(_open_hook)
        _OPEN_HOOK.append(True)
    layer = ({os.path.normcase(os.path.abspath(path)): name for name, path in named.items()}, [])
    _OPEN_WATCH.append(layer)
    try:
        yield layer[1]
    finally:
        _OPEN_WATCH.remove(layer)


def _records_app(oe, app_root, monkeypatch) -> dict:
    """Inert records only, in the disposable application folder: each engine's receipt (valid for its own lock and
    interpreter), the Kokoro and Chatterbox model verification records, both Qwen3 models' markers, and Qwen3's install
    record. The environments' identity is answered as proved (it is not what is under test: the record reads are)."""
    from shared import engine_env, uv_runner
    from tts import model_assets, qwen3_runtime

    monkeypatch.setattr(engine_env, "identity_problem", lambda root, key, folder=None: "")
    paths = {}
    for key in oe.VOICES:
        _interpreter(_sibling(app_root, key))
        path = engine_env.receipt_path(app_root, key)
        path.write_text(json.dumps({"schema": engine_env.RECEIPT_SCHEMA, "engine": key, "uv": uv_runner.UV_VERSION,
                                    "profile": uv_runner.PROFILE_USER, "lock": engine_env.lock_identity(app_root, key),
                                    "interpreter": engine_env._interpreter_record(app_root)}), encoding="utf-8")
        paths[f"{key}-engine"] = path
    for name, assets in (("kokoro-models", model_assets.kokoro_set()), ("chatterbox-models", model_assets.chatterbox_set())):
        path = model_assets.record_path(assets)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"repo": assets.repo, "revision": assets.revision, "files": {}}), encoding="utf-8")
        paths[name] = path
    for key in ("base", "customvoice"):
        path = qwen3_runtime.marker_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"manifest_sha256": qwen3_runtime.model_spec(key).manifest_sha256()}), encoding="utf-8")
        paths[f"qwen3-{key}"] = path
    state = qwen3_runtime.state_path()
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({qwen3_runtime.ENGINE_RECORD: {
        "path": str(_sibling(app_root, "qwen3")), "stage": qwen3_runtime.STAGE_INSTALLED, "probe_ok": True,
        "lock": engine_env.lock_identity(app_root, "qwen3")}}), encoding="utf-8")
    return paths


def _held_spy(oe, monkeypatch, named: dict) -> list:
    """The names of the watched files read under held access, in order, with whether the reading was refused."""
    real, watched, seen = oe._read_held, {os.path.normcase(os.path.abspath(p)): n for n, p in named.items()}, []

    def spy(root, target, **kwargs):
        reading = real(root, target, **kwargs)
        name = watched.get(os.path.normcase(os.path.abspath(target)))
        if name:
            seen.append((name, "problem" in reading))
        return reading

    monkeypatch.setattr(oe, "_read_held", spy)
    return seen


def test_every_protected_record_the_readiness_chain_reads_is_read_held_and_never_by_path(oe, app_root, monkeypatch):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T C1, reproduced: the engines' own readiness, the panel's voice readiness and the
    receipts' own judgement each read the receipts and model records again by path, also after a held read). Through the
    whole qualification chain -- each engine's readiness, each voice's readiness as the panel asks it, the receipts record --
    every engine receipt, model verification record and Qwen3 marker is read held, and never once by its path. Each
    receipt's digest, the lock it names and the application's own judgement of it come from the same held bytes."""
    import hashlib

    from shared import engine_env

    paths = _records_app(oe, app_root, monkeypatch)
    held = _held_spy(oe, monkeypatch, paths)
    with _ordinary_opens(paths) as ordinary:
        selected, problems = oe.engine_environments(app_root)
        assert not any(engine in problem for problem in problems for engine in ("receipt", "installation")), problems
        oe.voice_readiness_problems(app_root)
        readiness = [name for name, _refused in held]
        record = oe.receipts(app_root, selected)
    assert ordinary == [], f"read by path: {ordinary}"
    assert {name for name in readiness} >= {"kokoro-engine", "chatterbox-engine", "qwen3-engine", "kokoro-models"}
    if sys.platform == "win32":
        assert {"qwen3-base", "qwen3-customvoice"} & set(readiness), "the Qwen3 voices' markers, as the panel asks"
    assert {name for name, _refused in held} == set(paths) and not any(refused for _name, refused in held)
    for key in oe.VOICES:
        data = paths[f"{key}-engine"].read_bytes()
        payload = json.loads(data)
        entry = record[f"{key}-engine"]
        assert entry["receipt"]["sha256"] == hashlib.sha256(data).hexdigest(), "the digest of the bytes judged"
        assert entry["lock"] == payload["lock"] and entry["receipt_problem"] == "", entry
        assert entry["receipt_problem"] == engine_env.receipt_payload_problem(app_root, key, payload)
    assert [name for name, _refused in held[len(readiness):]].count("kokoro-engine") == 1, "one read per receipt"


@pytest.mark.parametrize("record, where", [
    ("kokoro-engine", "leaf"), ("kokoro-engine", "parent"), ("kokoro-engine", "ancestor"),
    ("kokoro-models", "leaf"), ("kokoro-models", "parent"),
    ("qwen3-base", "leaf"), ("qwen3-base", "parent"),
], ids=["receipt-leaf", "receipt-folder", "receipt-higher-folder", "model-record-leaf", "model-record-folder",
        "qwen3-marker-leaf", "qwen3-marker-folder"])
def test_a_record_the_held_reader_refuses_is_never_read_by_path_and_never_ready(oe, app_root, monkeypatch, tmp_path, record,
                                                                                where):
    """A protected record whose leaf, own folder or a higher folder is a link (a junction on Windows) to a forged copy outside
    the application: the held read refuses it, NOTHING reads it by path instead -- neither the record inside the
    application nor the forged one -- and the record is judged absent, never ready. (Before 9B-1U the readiness answer read
    the forged receipt through the junction and answered ready.)"""
    import shutil as _shutil

    paths = _records_app(oe, app_root, monkeypatch)
    target = paths[record]
    forged = tmp_path / "forged"
    folder = {"leaf": target, "parent": target.parent, "ancestor": target.parent.parent}[where]
    copy = forged / folder.name
    if folder.is_dir():
        _shutil.copytree(folder, copy)
        _shutil.rmtree(folder)
    else:
        copy.mkdir(parents=True)
        _shutil.copyfile(target, copy / target.name)
        target.unlink()
    _junction(folder, copy)
    forged_record = copy / target.name if where == "leaf" else copy.joinpath(target.relative_to(folder))
    watched = {**paths, "forged": forged_record}
    held = _held_spy(oe, monkeypatch, watched)
    with _ordinary_opens(watched) as ordinary:
        selected, problems = oe.engine_environments(app_root)
        answers, _unready = oe.voice_readiness_problems(app_root)
        recorded = oe.receipts(app_root, selected)
    assert ordinary == [], f"read by path: {ordinary}"
    assert not any(name in (record, "forged") and not refused for name, refused in held), held
    entry = recorded[record]
    if record.endswith("-engine"):
        assert "sha256" not in entry["receipt"] and entry["lock"] is None and "no installation receipt" in entry["receipt_problem"]
        assert any(problem.startswith("kokoro:") for problem in problems), problems
        assert answers["Kokoro Female (Default) - Heart (en-US)"] != "ready"
    else:
        assert "sha256" not in entry and ("problem" in entry or entry.get("present") is False), entry
    if record == "qwen3-base" and sys.platform == "win32":
        from tts import qwen3_runtime

        label = next(label for label, voice_id in (("Qwen3 - Ryan", "qwen3-ryan"), ("Qwen3 - Male 2", "qwen3-male-2"))
                     if qwen3_runtime.get_voice(voice_id).model_key == "base")
        # a linked folder: the marker looks like a file, the held read refuses it; a linked leaf is no file at all
        expected = "verification record is unreadable" if where == "parent" else "only partly installed"
        assert expected in answers[label], answers[label]


@pytest.mark.parametrize("damage", ["malformed", "not-utf8", "another-engine", "oversized", "unreadable"])
def test_a_malformed_oversized_or_unreadable_receipt_is_no_receipt_and_never_read_by_path(oe, app_root, monkeypatch, damage):
    """Each is the application's own judgement of what was read held -- no receipt, so not ready -- and nothing is read by
    path to look again. An oversized receipt (more than a record may hold) is never parsed."""
    paths = _records_app(oe, app_root, monkeypatch)
    receipt = paths["kokoro-engine"]
    if damage == "malformed":
        receipt.write_text("{not json", encoding="utf-8")
    elif damage == "not-utf8":
        receipt.write_bytes(b"\xff\xfe{}")
    elif damage == "another-engine":
        receipt.write_text(json.dumps({**json.loads(receipt.read_text(encoding="utf-8")), "engine": "chatterbox"}),
                           encoding="utf-8")
    elif damage == "oversized":
        receipt.write_bytes(b" " * (oe._RECORD_LIMIT + 1) + b"{}")
    else:
        real = os.read

        def failing(fd, size):
            raise OSError(23, "Data error (cyclic redundancy check)")

        _held_spy(oe, monkeypatch, paths)
        monkeypatch.setattr(os, "read", failing)
    with _ordinary_opens(paths) as ordinary:
        selected, problems = oe.engine_environments(app_root)
        recorded = oe.receipts(app_root, selected)
    if damage == "unreadable":
        monkeypatch.setattr(os, "read", real)
    assert ordinary == [], f"read by path: {ordinary}"
    assert any(problem.startswith("kokoro:") and "no installation receipt" in problem for problem in problems), problems
    assert recorded["kokoro-engine"]["lock"] is None and "no installation receipt" in recorded["kokoro-engine"]["receipt_problem"]


def test_outside_the_qualifications_block_the_application_reads_its_records_as_it_always_did(oe, app_root, monkeypatch):
    """Production behaviour is unchanged: with no reader supplied, the receipt, the model record and the marker are read
    by path (the ordinary read), exactly as before; the held reader exists only inside the qualification's block."""
    from shared import engine_env, record_access
    from tts import model_assets, qwen3_runtime

    paths = _records_app(oe, app_root, monkeypatch)
    with _ordinary_opens(paths) as ordinary:
        assert engine_env.read_receipt(app_root, "kokoro")["engine"] == "kokoro"
        assert engine_env.receipt_problem(app_root, "kokoro") == ""
        assert model_assets._record(model_assets.kokoro_set()) == {}
        qwen3_runtime.model_status("base")
    assert ordinary[:3] == ["kokoro-engine", "kokoro-engine", "kokoro-models"]
    assert ("qwen3-base" in ordinary) is True
    with oe.held_records(app_root), _ordinary_opens(paths) as inside:
        assert engine_env.read_receipt(app_root, "kokoro")["engine"] == "kokoro"
    assert inside == []
    assert record_access._READER.get() is None, "the reader is restored when the block ends"


def test_the_record_reader_is_scoped_restored_and_never_falls_back(tmp_path):
    """``shared.record_access``: by default the ordinary read; inside a block exactly the supplied reader (nested blocks
    stack); a refusal propagates as the reader's own ``OSError`` and nothing reads the path instead; the reader is restored
    when the block ends, an exception included."""
    from shared import record_access

    record = tmp_path / "record.json"
    record.write_bytes(b'{"a": 1}')
    assert record_access.read_bytes(record) == b'{"a": 1}'
    asked: list = []

    def refusing(path):
        asked.append(path)
        raise PermissionError(13, "refused by the held reader")

    with _ordinary_opens({"record": record}) as ordinary:
        with record_access.reading_through(refusing):
            with pytest.raises(PermissionError, match="refused by the held reader"):
                record_access.read_bytes(record)
            with record_access.reading_through(lambda path: b"inner"):
                assert record_access.read_bytes(record) == b"inner"
            with pytest.raises(PermissionError):
                record_access.read_bytes(record)
        with pytest.raises(RuntimeError):
            with record_access.reading_through(lambda path: b"x"):
                raise RuntimeError("the block ends abnormally")
    assert ordinary == [] and asked == [record, record]
    assert record_access._READER.get() is None and record_access.read_bytes(record) == b'{"a": 1}'


@pytest.mark.parametrize("data", [b'{"schema": 1, "engine": "kokoro", "lock": {"x": 1}}', b'{"schema": 2, "engine": "kokoro"}',
                                  b'{"schema": 1, "engine": "qwen3"}', b"[1, 2]", b"{not json", b"\xff\xfe", b'\xef\xbb\xbf{}',
                                  None], ids=["valid", "another-schema", "another-engine", "not-an-object", "malformed",
                                              "not-utf8", "bom", "absent"])
def test_the_receipt_rules_are_the_same_for_a_path_read_and_for_bytes_read_another_way(tmp_path, monkeypatch, data):
    """``engine_env.parse_receipt`` and ``receipt_payload_problem`` are ``read_receipt``'s and ``receipt_problem``'s own rules,
    separated from the reading: judged from the bytes, every case answers exactly as the path read does."""
    from shared import engine_env

    monkeypatch.setattr(engine_env, "lock_identity", lambda root, key: {"x": 1})
    path = engine_env.receipt_path(tmp_path, "kokoro")
    path.parent.mkdir(parents=True)
    if data is not None:
        path.write_bytes(data)
    payload = engine_env.parse_receipt(data, "kokoro")
    assert payload == engine_env.read_receipt(tmp_path, "kokoro") == _receipt_as_read_before_9b1u(path, "kokoro")
    assert engine_env.receipt_payload_problem(tmp_path, "kokoro", payload) == engine_env.receipt_problem(tmp_path, "kokoro")


def _receipt_as_read_before_9b1u(path: Path, key: str):
    """``engine_env.read_receipt`` as it was before v0.8.2 Phase 9B-1U (an independent oracle: the production read must be
    unchanged)."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("schema") != 1 or payload.get("engine") != key:
        return None
    return payload


def test_the_conditionals_inventory_names_a_folder_it_cannot_list(oe, app_root, monkeypatch):
    """The cache is listed through held folders only; a folder in it that cannot be listed is named (the inventory is then
    incomplete), and what was listed elsewhere stays listed."""
    from tts import chatterbox_synth

    cache = chatterbox_synth.conditionals_dir()
    (cache / "sub").mkdir(parents=True)
    (cache / "female-1.pt").write_bytes(b"conditionals" * 32)
    (cache / "sub" / "male-3.pt").write_bytes(b"more" * 32)
    record, cached = oe.conditionals_inventory(app_root)
    assert record["listed"] is True and record["problems"] == [], record
    assert sorted(path.name for path in cached) == ["female-1.pt", "male-3.pt"]
    real = oe._list_held

    def refuse(held):
        if Path(held.path).name == "sub":
            raise PermissionError(13, "Access is denied")
        return real(held)

    monkeypatch.setattr(oe, "_list_held", refuse)
    record, cached = oe.conditionals_inventory(app_root)
    shown = (cache / "sub").relative_to(app_root).as_posix()
    assert record["listed"] is False and record["problems"] == [f"{shown}: unreadable (PermissionError)"], record
    assert [path.name for path in cached] == ["female-1.pt"]


# =========================================================================== 9B-1T (Codex's 9B-1S A1/C1): the candidate's own expectation
#: What the derivation must never open: installed models, caches, engine environments and reference recordings.
_CONTENT_ROOTS = ("files/runtime-data/models", "files/runtime-data/chatterbox", "files/runtime-data/kokoro",
                  "files/runtime-data/qwen3", "files/runtime-data/omnivoice", ".venv-engines", "files/Cloned-Voice-Uploads")
#: Run as the gate runs it (``<runner> --expected-assets``), with an audit hook naming every file opened below those roots.
_EXPECTED_DRIVER = r"""
import contextlib, io, json, os, runpy, sys
roots = [os.path.normcase(os.path.abspath(p)) for p in sys.argv[2:]]
opened = []
def hook(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
        if any(path == root or path.startswith(root + os.sep) for root in roots):
            opened.append(path)
sys.addaudithook(hook)
script = sys.argv[1]
sys.path.insert(0, os.path.dirname(script))
sys.argv = [script, "--expected-assets"]
out, code = io.StringIO(), None
with contextlib.redirect_stdout(out):
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as exc:
        code = exc.code
engines = sorted({m.split(".")[0] for m in sys.modules} & {"torch", "transformers", "kokoro", "chatterbox", "qwen_tts",
                                                         "omnivoice", "onnxruntime", "huggingface_hub", "safetensors"})
print(json.dumps({"code": code, "lines": out.getvalue().splitlines(), "opened": opened, "engines": engines}))
"""


def test_the_candidates_expected_assets_are_its_production_contracts_exactly(oe):
    """v0.8.2 Phase 9B-1T: the six voices' registry ids and exact files; the 38 pinned files, each with its engine, role,
    voices and production pin (equal to the runner's own pinned list); each engine's own environment, interpreter, receipt
    and lock identity; each model verification record -- 12,382,615,842 bytes per reading (the references' sizes are their
    committed blobs'), conditionals separate and unpinned."""
    import subprocess

    from shared import engine_env, uv_runner
    from tts import model_assets, qwen3_runtime
    from tts.engines import registry

    assets = oe.expected_assets(REPO_ROOT)
    assert assets["schema"] == oe.EXPECTATION == "optional-engines-assets/1"
    assert {label: (v["engine"], v["voice_id"]) for label, v in assets["voices"].items()} == _IDS
    files, problems = oe.pinned_files(REPO_ROOT)
    assert problems == []
    assert {Path(path).relative_to(REPO_ROOT).as_posix(): (f["engine"], f["role"], sorted(f["voices"]), f["size"], f["sha256"])
            for path, f in files.items()} == \
        {path: (p["engine"], p["role"], p["voices"], p["size"], p["sha256"]) for path, p in assets["pinned"].items()}
    assert len(assets["pinned"]) == 38 and all(p["role"] in ("model", "reference") for p in assets["pinned"].values())
    for label, voice in assets["voices"].items():
        assert voice["files"] == sorted(path for path, p in assets["pinned"].items() if label in p["voices"])
    references = [path for path, p in assets["pinned"].items() if p["size"] is None]
    blobs = sum(int(subprocess.run(["git", "cat-file", "-s", f"HEAD:{path}"], cwd=REPO_ROOT, capture_output=True, text=True,
                                   check=True).stdout) for path in references)
    assert sum(p["size"] for p in assets["pinned"].values() if p["size"] is not None) + blobs == 12_382_615_842
    for engine in ("kokoro", "chatterbox", "qwen3"):
        environment = REPO_ROOT.joinpath(*registry.definition(engine).environment.split("/"))
        assert assets["engines"][engine] == {"environment": environment.relative_to(REPO_ROOT).as_posix(),
                                             "python": uv_runner.venv_python(environment).relative_to(REPO_ROOT).as_posix()}
        assert assets["receipts"][engine] == {"path": engine_env.receipt_path(REPO_ROOT, engine).relative_to(REPO_ROOT).as_posix(),
                                              "lock": engine_env.lock_identity(REPO_ROOT, engine)}
        assert isinstance(assets["receipts"][engine]["lock"], dict)
    assert assets["records"] == {
        "kokoro-models": model_assets.record_path(model_assets.kokoro_set()).relative_to(REPO_ROOT).as_posix(),
        "chatterbox-models": model_assets.record_path(model_assets.chatterbox_set()).relative_to(REPO_ROOT).as_posix(),
        **{f"qwen3-{key}": qwen3_runtime.marker_path(key).relative_to(REPO_ROOT).as_posix() for key in ("base", "customvoice")}}


def test_the_gates_derivation_runs_alone_reads_no_installed_content_and_loads_no_engine(oe):
    """Run as ``optional_engines.py --expected-assets`` runs (since v0.8.2 Phase 9B-1U a reading for people: the gate
    derives in isolation from the committed candidate, held by test_scenario_semantics): one JSON answer, equal to the
    contracts; nothing opened below the installed models, caches, engine environments or reference recordings; no engine
    or model library imported."""
    import subprocess

    script = QUALIFICATION / "optional_engines.py"
    roots = [str(REPO_ROOT.joinpath(*root.split("/"))) for root in _CONTENT_ROOTS]
    proc = subprocess.run([sys.executable, "-B", "-c", _EXPECTED_DRIVER, str(script), *roots], cwd=REPO_ROOT,
                          capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert proc.returncode == 0, proc.stderr[-2000:]
    report = json.loads(proc.stdout.strip().splitlines()[-1])
    assert report["code"] == 0 and report["opened"] == [] and report["engines"] == [], report
    assert [json.loads(line) for line in report["lines"]] == [{"assets": oe.expected_assets(REPO_ROOT)}]


def test_an_expectation_the_contracts_cannot_give_is_answered_unavailable_never_partial(oe, monkeypatch, capsys):
    from tts import voice_registry

    real = voice_registry.get_voice
    monkeypatch.setattr(voice_registry, "get_voice", lambda label: None if label == "Qwen3 - Ryan" else real(label))
    with pytest.raises(oe.ExpectationUnavailable, match="Qwen3 - Ryan: the voice registry holds it for None"):
        oe.expected_assets(REPO_ROOT)
    assert oe.main(["--expected-assets"]) == 0
    answer = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert list(answer) == ["unavailable"] and "ExpectationUnavailable" in answer["unavailable"], answer


def test_a_reading_hashes_the_very_file_the_walk_saw(oe, tmp_path, monkeypatch):
    """The bytes hashed come through the one handle the file was opened with, and that handle's file must be the one the walk
    looked at: a file swapped between the look and the open is named, never hashed in its place."""
    folder, files = _layout(tmp_path)
    good = oe.content_identity(files, root=tmp_path)
    assert all(set(item) == {"size", "sha256"} for item in good.values())
    assert good[str(folder / "model.bin")]["sha256"] == files[str(folder / "model.bin")]["sha256"]
    real = os.fstat
    voice = str(folder / "voice.pt")

    def other_file(descriptor):
        held = real(descriptor)
        return SimpleNamespace(st_dev=held.st_dev, st_ino=held.st_ino + 1, st_size=held.st_size)

    with monkeypatch.context() as patch:
        patch.setattr(os, "fstat", other_file)
        swapped = oe.content_identity([voice], root=tmp_path)
    assert swapped[voice] == {"problem": "replaced between the walk and the reading"}


def test_the_structural_inventory_names_an_unreadable_entry_instead_of_skipping_it(oe, tmp_path, monkeypatch):
    folder, _files = _layout(tmp_path)
    readable = oe.fingerprint(folder)
    real_stat = Path.stat

    def stat(self, *args, **kwargs):
        if self.name == "voice.pt":
            raise PermissionError(13, "Access is denied")
        return real_stat(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", stat)
        hidden = oe.fingerprint(folder)
    assert hidden["unreadable"] == ["voice.pt (PermissionError)"] and hidden != readable
    assert oe.fingerprint(tmp_path / "absent") == {"exists": False, "files": 0, "bytes": 0}


def test_an_engine_with_no_protected_file_or_a_changed_one_is_never_a_pass(oe, tmp_path):
    _folder, files = _layout(tmp_path, names=("model.bin", "voice.pt"))  # nothing of qwen3's
    reading = oe.content_identity(files, root=tmp_path)
    verdicts = oe.protected_content_verdicts(files, reading, reading, tmp_path)
    assert verdicts["kokoro"][0] and verdicts["chatterbox"][0] and verdicts["qwen3"][0] is False


def test_a_voice_the_panel_would_refuse_is_blocked_with_the_panels_own_reason(oe, app_root, monkeypatch):
    """No stand-in readiness for the voices: the panel's own question (``epub2tts_gui.voice_readiness`` with its own seams),
    with each engine environment answered ready and nothing else present -- every voice is refused, for its own reason: the
    Kokoro models and the Chatterbox references are absent, and Qwen3's model folders are unfinished or absent."""
    from tts import qwen3_runtime

    _ready(monkeypatch)
    ryan = qwen3_runtime.model_spec(qwen3_runtime.get_voice("qwen3-ryan").model_key)
    ryan.directory.mkdir(parents=True)  # a model folder with no verification record: an incomplete model
    answers, problems = oe.voice_readiness_problems(app_root)
    assert sorted(answers) == sorted(_IDS) and len(problems) == 6 and "ready" not in answers.values()
    assert "not installed" in answers["Kokoro Female (Default) - Heart (en-US)"]
    assert "reference recording" in answers["Chatterbox - Female 1"] and "not present" in answers["Chatterbox - Male 3"]
    if sys.platform == "win32":
        assert "only partly installed" in answers["Qwen3 - Ryan"] and "is not installed" in answers["Qwen3 - Male 2"]
    else:
        assert answers["Qwen3 - Ryan"] == answers["Qwen3 - Male 2"] == qwen3_runtime.platform_reason()


def test_a_model_whose_verification_record_names_another_version_is_refused_as_the_app_refuses_it(oe, app_root, monkeypatch):
    """An invalid receipt: Qwen3's verification record of a model the manifest does not describe."""
    from tts import qwen3_runtime

    _ready(monkeypatch)
    key = qwen3_runtime.get_voice("qwen3-ryan").model_key
    qwen3_runtime.marker_path(key).parent.mkdir(parents=True)
    qwen3_runtime.marker_path(key).write_text(json.dumps({"manifest_sha256": "0" * 64}), encoding="utf-8")
    answers, _problems = oe.voice_readiness_problems(app_root)
    if sys.platform == "win32":
        assert "different version" in answers["Qwen3 - Ryan"]
    assert answers["Qwen3 - Ryan"] != "ready"


def test_prerequisites_defer_reference_content_to_the_held_full_read(oe, app_root, monkeypatch):
    from tts import chatterbox_synth, epub2tts_gui, qwen3_runtime

    _ready(monkeypatch)
    monkeypatch.setattr(epub2tts_gui, "_default_local_assets", lambda *args: (True, ""))
    monkeypatch.setattr(qwen3_runtime, "model_status", lambda key: (True, ""))
    monkeypatch.setattr(qwen3_runtime, "load_transcript", lambda voice_id: qwen3_runtime.Transcript(True, "inert", "ok"))
    for voice_id in ("chatterbox-female-1", "chatterbox-male-3"):
        path = chatterbox_synth.reference_source_path(voice_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"RIFF another recording")
    files = {str(chatterbox_synth.reference_source_path(voice_id)): {
                 "sha256": chatterbox_synth.get_reference_voice(voice_id).source_sha256, "size": None,
                 "role": "reference", "voices": [voice_id]}
             for voice_id in ("chatterbox-female-1", "chatterbox-male-3")}
    voice = qwen3_runtime.get_voice("qwen3-male-2")
    target = qwen3_runtime.reference_path(voice)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"RIFF another recording")
    files[str(target)] = {"sha256": voice.reference_sha256, "size": None}

    def unexpected_hash(path):
        pytest.fail(f"ordinary reference read: {path}")

    with monkeypatch.context() as patch:
        patch.setattr(chatterbox_synth, "sha256_of", unexpected_hash)
        patch.setattr(qwen3_runtime, "sha256_file", unexpected_hash)
        answers, _problems = oe.voice_readiness_problems(app_root)
        assert answers["Chatterbox - Female 1"] == answers["Chatterbox - Male 3"] == "ready"
        if sys.platform == "win32":
            assert answers["Qwen3 - Male 2"] == "ready"
        reading = oe.content_identity(files, root=app_root)
        assert len(oe.content_problems(files, reading, app_root)) == 3
    assert "does not match" in chatterbox_synth.voice_availability("chatterbox-female-1")[1]
    assert "does not match" in qwen3_runtime.reference_status(voice)[1]


def _prerequisites_seams(oe, monkeypatch, tmp_path, *, environments=None, readiness=None):
    folder, files = _layout(tmp_path)
    monkeypatch.setattr(oe, "engine_environments", lambda root: (environments or {}, []))
    monkeypatch.setattr(oe, "model_needs", lambda root: {"kokoro": (folder,)})
    monkeypatch.setattr(oe, "protected_files", lambda root: (files, []))
    monkeypatch.setattr(oe, "voice_readiness_problems", lambda root: ({}, readiness or []))
    return folder, files


def test_prerequisites_pass_only_when_every_exact_file_is_there_as_pinned_and_every_voice_is_ready(oe, tmp_path, monkeypatch):
    folder, _files = _prerequisites_seams(oe, monkeypatch, tmp_path)
    assert oe.prerequisites(tmp_path)[1] == []
    (folder / "voice.pt").unlink()
    assert any("voice.pt is missing" in problem for problem in oe.prerequisites(tmp_path)[1])
    (folder / "voice.pt").write_bytes(b"x")
    assert any("voice.pt has 1 bytes, not the pinned" in problem for problem in oe.prerequisites(tmp_path)[1])
    _prerequisites_seams(oe, monkeypatch, tmp_path / "again", readiness=["qwen3 / Qwen3 - Ryan: not installed"])
    assert oe.prerequisites(tmp_path / "again")[1] == ["qwen3 / Qwen3 - Ryan: not installed"]


class _NoChildRun(SimpleNamespace):
    def child(self, *args, **kwargs):
        raise AssertionError("nothing may start once a prerequisite fails")


def test_optional_engines_is_blocked_before_any_child_or_full_reading_when_a_prerequisite_fails(oe, tmp_path, monkeypatch):
    monkeypatch.setattr(oe, "prerequisites", lambda root: ({}, ["kokoro: its interpreter .venv-engines/kokoro is missing"]))
    monkeypatch.setattr(oe, "content_identity", lambda files, **kw: pytest.fail("no full reading before the prerequisites hold"))
    with pytest.raises(oe.common.Blocked, match="interpreter"):
        oe.body(_NoChildRun(root=tmp_path, args=SimpleNamespace(smoke=False)))


def test_a_protected_file_damaged_before_the_run_blocks_it_before_any_child(oe, tmp_path, monkeypatch):
    folder, files = _layout(tmp_path)
    monkeypatch.setattr(oe, "prerequisites", lambda root: ({}, []))
    monkeypatch.setattr(oe, "protected_files", lambda root: (files, []))
    monkeypatch.setattr(oe.common, "offline_boundary", lambda: (_Boundary(), ""))
    (folder / "model.bin").write_bytes(bytes(reversed((folder / "model.bin").read_bytes())))  # same size, other bytes
    with pytest.raises(oe.common.Blocked, match="not the one its contract pins"):
        oe.body(_NoChildRun(root=tmp_path, args=SimpleNamespace(smoke=False), log=lambda text: None))


def test_the_record_names_each_engines_receipt_and_each_models_verification_record(oe, app_root, monkeypatch):
    from tts import qwen3_runtime

    for key in oe.VOICES:
        _interpreter(_sibling(app_root, key))
    _ready(monkeypatch)
    selected, _problems = oe.engine_environments(app_root)
    record = oe.receipts(app_root, selected)
    from shared import engine_env

    for key in oe.VOICES:
        assert record[f"{key}-engine"]["interpreter"] == _sibling_python(app_root, key)
        assert "receipt" in record[f"{key}-engine"]["receipt_problem"], record[f"{key}-engine"]
        assert record[f"{key}-engine"]["receipt"] == {"path": f".venv-engines/{key}/.act-environment.json", "present": False}
        assert record[f"{key}-engine"]["lock"] is None, "no receipt, so no lock it was installed for"
        assert record[f"{key}-engine"]["current_lock"] == engine_env.lock_identity(app_root, key)
    assert record["kokoro-models"]["present"] is False and record["chatterbox-models"]["present"] is False
    keys = {qwen3_runtime.get_voice(voice_id).model_key for voice_id in ("qwen3-ryan", "qwen3-male-2")}
    assert {name for name in record if name.startswith("qwen3-") and name != "qwen3-engine"} == {f"qwen3-{key}" for key in keys}


def _sibling_python(root: Path, key: str) -> str:
    from shared import uv_runner

    return uv_runner.venv_python(_sibling(root, key)).relative_to(root).as_posix()


def test_optional_engines_is_blocked_without_a_proved_offline_boundary_before_any_full_reading_or_child(oe, tmp_path, monkeypatch):
    """The panel's audit hook binds the panel's process only: the samples need the per-run boundary, as the fresh-windows
    offline arms do. None is approved, so the scenario stops there, after naming its cheap prerequisites."""
    monkeypatch.setattr(oe, "prerequisites", lambda root: ({}, []))
    monkeypatch.setattr(oe, "content_identity", lambda files, **kw: pytest.fail("no full reading without the boundary"))
    with pytest.raises(oe.common.Blocked, match="network-egress denial"):
        oe.body(_NoChildRun(root=tmp_path, args=SimpleNamespace(smoke=False)))
    leaky = _Boundary(controls={"parent": "denied", "native-child": "reached 192.0.2.1", "loopback-forwarder": "denied"})
    monkeypatch.setattr(oe.common, "offline_boundary", lambda: (leaky, ""))
    with pytest.raises(oe.common.Blocked, match="native-child"):
        oe.body(_NoChildRun(root=tmp_path, args=SimpleNamespace(smoke=False)))


def test_every_sample_runs_inside_the_boundary(oe):
    body = next(node for node in ast.parse((QUALIFICATION / "optional_engines.py").read_text(encoding="utf-8")).body
                if isinstance(node, ast.FunctionDef) and node.name == "body")
    children = [node for node in ast.walk(body) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "child"]
    assert len(children) == 1 and {kw.arg: ast.unparse(kw.value) for kw in children[0].keywords}["wrap"] == "boundary.wrap"


def test_the_conditionals_cache_is_inventoried_without_following_a_link_and_an_absent_one_is_listed_empty(oe, app_root):
    from tts import chatterbox_synth

    record, cached = oe.conditionals_inventory(app_root)
    assert (record["listed"], record["exists"], record["problems"], cached) == (True, False, [], [])
    cache = chatterbox_synth.conditionals_dir()
    cache.mkdir(parents=True)
    (cache / "female-1.pt").write_bytes(b"conditionals" * 32)
    record, cached = oe.conditionals_inventory(app_root)
    assert record["listed"] is True and record["problems"] == [] and cached == [cache / "female-1.pt"]
    elsewhere = app_root / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "more.pt").write_bytes(b"not the cache's")
    _junction(cache / "more", elsewhere)
    record, cached = oe.conditionals_inventory(app_root)
    shown = (cache / "more").relative_to(app_root).as_posix()
    assert record["listed"] is False and record["problems"] == [f"{shown} is a link, junction or unreadable entry"], record
    assert cached == [cache / "female-1.pt"], "nothing is listed through the junction, and nothing below it is walked"
    _files, problems = oe.protected_files(app_root)
    assert any(problem.startswith("the Chatterbox conditionals cache:") for problem in problems), "a prerequisite: BLOCKED"


def test_the_protected_record_keeps_both_complete_readings_and_the_cache_apart(oe, app_root):
    """identity.json's ``protected`` section as the runner writes it, judged by the semantic contract's own predicate: each
    pinned file with its engine, role, voices, pinned identity and both full readings; the conditionals cache's inventory
    and readings, before and after, apart. A same-size rewrite during the run, a file added to the cache and a junction
    placed in it afterwards are each named; the small layout's count of pinned files is the one record-level problem."""
    from tts import chatterbox_synth

    scenario_semantics = oe.scenario_semantics
    folder, files = _layout(app_root)
    for path, want in files.items():
        want["voices"] = [f"{want['engine']} voice"]
    voices = {f"{engine} voice": {"engine": engine, "files": sorted(Path(path).relative_to(app_root).as_posix()
                                                                   for path, want in files.items() if want["engine"] == engine)}
              for engine in ("kokoro", "chatterbox", "qwen3")}
    cache = chatterbox_synth.conditionals_dir()
    cache.mkdir(parents=True)
    (cache / "female-1.pt").write_bytes(b"conditionals" * 32)
    inventory, cached = oe.conditionals_inventory(app_root)
    files.update({str(path): oe.cache_entry() for path in cached})
    record = oe.protected_record(files, oe.content_identity(files, root=app_root), app_root, inventory)
    assert sorted(record["pinned"]) == ["protected/model.bin", "protected/reference.wav", "protected/voice.pt"]
    assert all("after" not in entry for entry in record["pinned"].values()) and "after" not in record["cache"]
    shown_cache = (cache / "female-1.pt").relative_to(app_root).as_posix()
    assert list(record["cache"]["before"]) == [shown_cache]
    finished = oe.finish_protected(record, files, app_root)
    entry = finished["pinned"]["protected/model.bin"]
    assert entry["before"] == entry["after"] and entry["before"]["sha256"] == entry["pinned"]["sha256"]
    assert (entry["engine"], entry["role"], entry["voices"]) == ("kokoro", "model", ["kokoro voice"])
    assert finished["cache"]["after"] == finished["cache"]["before"] and finished["cache"]["inventory_after"]["listed"] is True
    judged = scenario_semantics.protected_problems(finished, voices)
    assert judged == {"kokoro": [], "chatterbox": [], "qwen3": [],
                      "record": [f"3 pinned files were recorded, the six voices load {scenario_semantics.PINNED_FILES}"]}
    (folder / "model.bin").write_bytes(bytes(reversed((folder / "model.bin").read_bytes())))  # same size, other bytes
    (cache / "female-2.pt").write_bytes(b"new conditionals")
    _junction(cache / "more", folder)
    judged = scenario_semantics.protected_problems(oe.finish_protected(record, files, app_root), voices)
    assert any("model.bin: changed during the run" in problem for problem in judged["kokoro"]), judged
    assert any("holds other files after the run" in problem for problem in judged["chatterbox"]), judged
    assert any("could not be inventoried after the run" in problem for problem in judged["chatterbox"]), judged


def test_the_chatterbox_conditionals_cache_is_protected_by_its_own_content(oe, app_root):
    from tts import chatterbox_synth

    cache = chatterbox_synth.conditionals_dir()
    cache.mkdir(parents=True)
    (cache / "female-1.pt").write_bytes(b"conditionals" * 32)
    files, problems = oe.protected_files(app_root)
    entry = files[str(cache / "female-1.pt")]
    assert problems == [] and (entry["engine"], entry["role"], entry["size"], entry["sha256"]) == ("chatterbox", "cache", None, None)
    before = oe.content_identity(files, root=app_root)
    assert oe.content_problems({str(cache / "female-1.pt"): entry}, before, app_root) == []
    (cache / "female-1.pt").write_bytes(b"CONDITIONALS" * 32)  # rewritten in place, the same size
    after = oe.content_identity(files, root=app_root)
    assert any("female-1.pt" in change for change in oe.content_changes(before, after, app_root))


@pytest.mark.parametrize("accounting", [(1, 1), OSError("accounting unavailable")])
def test_refusal_cleanup_requires_proof_that_the_operation_job_is_empty(fc, accounting):
    operation = _OpJob([], accounting=[accounting])
    record = fc._refusal_cleanup(None, operation)
    assert record["job"]["release"]["ok"] is True
    assert record["complete"] is False and record["unresolved"]


@pytest.mark.parametrize("set_raises", [False, True])
@pytest.mark.parametrize("closed", [False, True])
def test_failed_job_initialization_checks_release_and_keeps_an_unreleased_owner(fc, monkeypatch, closed, set_raises):
    from tts import qwen3_process

    class Kernel:
        calls = []

        def CreateJobObjectW(self, *_args):
            return 29

        def SetInformationJobObject(self, *_args):
            if set_raises:
                raise OSError("SetInformationJobObject failed in the stand-in")
            return 0

        def QueryInformationJobObject(self, *_args):
            return 1

        def CloseHandle(self, handle):
            self.calls.append(handle)
            return int(closed)

    k = Kernel()
    monkeypatch.setattr(fc, "_unreleased_operations", [])
    monkeypatch.setattr(qwen3_process, "_kernel32", lambda: k)
    # Revision 51: the stand-in kernel's last-error slot as well -- ctypes.get_last_error exists only on Windows, so a
    # failing stand-in call (SetInformationJobObject answering 0) raised AttributeError elsewhere instead of its OSError.
    if sys.platform != "win32":
        monkeypatch.setattr(ctypes, "get_last_error", lambda: 87, raising=False)
    with pytest.raises(fc.OwnershipUnavailable, match="SetInformationJobObject") as err:
        fc.launch_owned(["inert"], windows=True, popen=lambda *a, **kw: pytest.fail("process creation"))
    assert k.calls == [29]
    assert err.value.cleanup["job"]["release"]["ok"] is closed
    assert err.value.cleanup["complete"] is closed
    if not closed:
        owner, = fc._unreleased_operations
        assert owner.job.handle == 29 and owner.job._k is k


def test_unfinished_stop_watcher_cannot_release_the_operation_or_change_terminal_evidence(fc, copy, monkeypatch):
    import threading

    entered, finish = threading.Event(), threading.Event()
    job = _OpJob([])
    boot = _Bootstrap()
    seam = _seam(fc, boot, copy, stop_bound_s=1.0)
    monkeypatch.setattr(fc, "WATCHER_JOIN_S", 0.01)

    def watch(_command):
        entered.set()
        finish.wait(2)
        seam._observations["requested"] = True

    def runner(command, env, log, launch):
        seam._operation = job
        assert entered.wait(2)
        return 0

    monkeypatch.setattr(seam, "_watch", watch)
    seam._real = runner
    try:
        boot._pip(*_base_sync(copy), lambda line: None)
        assert seam.stop["watcher_finished"] is False
        assert seam.stop["operation_job"]["unresolved"]
        assert job.closed == 0
        assert seam.stop["outcome"] != fc.TERMINATED
    finally:
        finish.set()
        seam._watcher.join(2)
    assert "requested" not in seam.stop


@pytest.mark.parametrize("damage", ["missing", "stale", "malformed", "refused", "current"])
def test_qualification_prerequisites_never_hash_models_when_a_record_cannot_vouch_for_them(
        oe, app_root, monkeypatch, damage):
    import hashlib

    from tts import model_assets

    paths = _records_app(oe, app_root, monkeypatch)
    record = paths["kokoro-models"]
    assets = model_assets.kokoro_set()
    name = next(iter(assets.files))
    payload = b"synthetic model"
    monkeypatch.setitem(assets.files, name, (len(payload), hashlib.sha256(payload).hexdigest()))
    target = model_assets.snapshot_dir(assets).joinpath(*name.split("/"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    if damage == "missing":
        record.unlink()
    elif damage in ("stale", "current"):
        mtime = target.stat().st_mtime_ns if damage == "current" else 0
        record.write_text(json.dumps({"repo": assets.repo, "revision": assets.revision, "files": {
            name: {"size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(), "mtime_ns": mtime}}}),
            encoding="utf-8")
    elif damage == "malformed":
        record.write_text("{", encoding="utf-8")
    else:
        original_read = oe._read_held
        monkeypatch.setattr(oe, "_read_held", lambda root, path, **kw:
                            {"problem": "inert held refusal"} if path == record else original_read(root, path, **kw))
    monkeypatch.setattr(model_assets, "kokoro_set", lambda: assets)
    traced = []
    hash_model = model_assets._sha256
    monkeypatch.setattr(model_assets, "_sha256", lambda path, size, mtime:
                        (traced.append(path), hash_model(path, size, mtime))[1])
    oe.prerequisites(app_root)
    assert traced == [], traced
    with oe.held_records(app_root):
        state, _reason = model_assets.assess(assets, [name])[name]
        assert state == (model_assets.READY if damage == "current" else model_assets.UNVERIFIED)
    assert traced == []
    assert model_assets.assess(assets, [name])[name][0] == model_assets.READY
    assert traced == ([] if damage == "current" else [target]), "production retains its fallback"


def test_oversized_small_records_are_refused_before_reading_their_contents(oe, app_root, monkeypatch):
    target = app_root / "record.json"
    target.write_bytes(b"x" * (oe._RECORD_LIMIT + 1))
    calls = []
    read = os.read
    monkeypatch.setattr(os, "read", lambda fd, count: (calls.append(count), read(fd, count))[1])
    with pytest.raises(oe.RecordRefused):
        oe.held_record_reader(app_root)(target)
    assert calls == []
