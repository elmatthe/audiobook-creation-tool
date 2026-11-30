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
            "uv_commands": [{"program": "uv.exe", "subcommand": "sync", "offline": True}]}


@pytest.mark.parametrize("damage, fragment", [
    (lambda r: r.update(offline=False), "not run as an offline arm"),
    (lambda r: r.update(network_attempts=[{"event": "socket.connect"}]), "connections were attempted"),
    (lambda r: r.update(uv_refused=[{"subcommand": "sync"}]), "could go online was asked for"),
    (lambda r: r["uv_commands"].append({"subcommand": "sync", "offline": False}), "ran without --offline"),
    (lambda r: r.pop("uv_commands"), "no record of the uv commands"),
    (lambda r: r.pop("network_attempts"), "no audit-hook record"),
    (lambda r: r.pop("uv_refused"), "no record of refused uv commands"),
    (lambda r: r.update(consent_asked=None), "no record of the download questions"),
], ids=["online-arm", "connection", "refused-uv", "online-uv", "no-uv-record", "no-audit-record", "no-refusal-record", "no-consent-record"])
def test_an_offline_arm_record_passes_only_when_it_shows_nothing_could_go_online(fw, damage, fragment):
    assert fw.offline_problems(_clean_offline_record()) == []
    record = _clean_offline_record()
    damage(record)
    assert any(fragment in problem for problem in fw.offline_problems(record)), fw.offline_problems(record)


def test_fresh_step_requires_its_own_record_and_clean_exit(fw, tmp_path, monkeypatch):
    copy, python = _copy_with_managed(tmp_path)
    seen = []
    result = {"finished": True, "copy": str(copy), "app_root": str(copy), "mode": "status",
              "offline": True, "python": str(python)}
    record = {"exit": 0, "ended": "exited", "result": result}
    run = SimpleNamespace(check=lambda *args: seen.append(args), child=lambda *args, **kwargs: record)
    fresh = fw.Fresh(run, tmp_path)
    monkeypatch.setattr(fresh, "env", lambda *args, **kwargs: {})

    def act():
        return fresh.act("A-status", copy, str(python), "status", offline=True, name="A", timeout=10)

    assert act() is result
    for patch in ({"exit": 7}, {"ended": "timeout"}, {"result": dict(result, finished="yes")},
                  {"result": dict(result, copy=str(tmp_path / "other"))}, {"result": dict(result, offline=False)},
                  {"result": dict(result, mode="tools")}, {"result": dict(result, python="other.exe")},
                  {"result": dict(result, error="contradictory")}, {"result": {"finished": True}}):
        saved = record.copy()
        record.update(patch)
        assert act() is None and seen[-1][1] is False, patch
        record.clear()
        record.update(saved)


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
    """A registered setup child, as ``bootstrap._pip`` registers its ``Popen``: ``args``, ``pid`` and ``poll()``."""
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

    def end(self, code: int) -> None:
        if self.returncode is None:
            self.returncode = code
            self.ended.set()


class _Bootstrap:
    """The production names the seams touch, with the production stop's rule: ``request_setup_stop`` ends only the registered
    process, and only while it runs (answering whether it did). ``_pip`` registers the command it is given, as production does."""
    PIP_STOPPED = -2

    def __init__(self, *, run_s=5.0, register_args=None, already_ended=False, ignore_stop=False, register_after_s=0.0,
                 linger_s=0.0) -> None:
        self._PIP_LOCK = threading.Lock()
        self._RUNNING_PIP = None
        self.run_s, self.register_args, self.already_ended = run_s, register_args, already_ended
        self.ignore_stop, self.register_after_s, self.linger_s = ignore_stop, register_after_s, linger_s
        self.started: list[_Proc] = []
        self.stops = 0
        self._pip = self._run

    def _run(self, command, env, log):
        time.sleep(self.register_after_s)
        proc = _Proc(self.register_args or command, running=not self.already_ended)
        self.started.append(proc)
        with self._PIP_LOCK:
            self._RUNNING_PIP = proc
        try:
            proc.ended.wait(self.run_s)
            time.sleep(self.linger_s)
            proc.end(0)
            return self.PIP_STOPPED if proc.returncode == self.PIP_STOPPED and not self.ignore_stop else 0
        finally:
            with self._PIP_LOCK:
                self._RUNNING_PIP = None

    def request_setup_stop(self) -> bool:
        self.stops += 1
        with self._PIP_LOCK:
            proc = self._RUNNING_PIP
        if proc is None or proc.poll() is not None:
            return False
        proc.end(self.PIP_STOPPED)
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
              "readiness": {"receipt": False, "current": False, "import_proof": False},
              "started_by_setup_and_still_running": []}
    record.update(more)
    return record


def _seam(fc, boot, copy, **kwargs):
    kwargs.setdefault("owned", lambda pid: pid in {proc.pid for proc in boot.started})
    return fc.RunnerSeam(boot, copy, offline=True, **kwargs).install()


def test_setup_is_stopped_through_the_production_stop_while_its_own_base_sync_runs(fc, fw, copy):
    from shared import uv_runner

    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    began = time.monotonic()
    answer = boot._pip(*_base_sync(copy), lambda line: None)
    assert answer == boot.PIP_STOPPED and time.monotonic() - began < 10.0, "stopped when seen, not when the sync would have ended"
    stop = seam.stop
    assert stop["observed"] and stop["owned_by_setup"] and stop["running_when_asked"] and stop["production_said_running"]
    assert stop["pid"] == boot.started[0].pid and boot.stops == 1 and stop["watcher_finished"]
    assert stop["runner_answered"] == stop["runner_stopped_code"] == boot.PIP_STOPPED
    assert stop["intended"]["subcommand"] == "sync" and stop["intended"]["offline"]
    judged = fw.stop_problems(_stop_record(stop), copy, uv_runner.uv_exe(copy))
    assert judged == {"identity": [], "interrupted": [], "retired": [], "readiness": []}, judged


@pytest.mark.parametrize("command", ["uv venv", "an engine's sync", "a repair's reinstall"],
                         ids=["uv-venv", "engine-sync", "repair-reinstall"])
def test_a_uv_command_that_is_not_the_base_sync_is_never_stopped(fc, fw, copy, command):
    from shared import uv_runner

    boot = _Bootstrap(run_s=0.05)
    seam = _seam(fc, boot, copy, stop_bound_s=5.0)
    built = {"uv venv": _uv_venv, "an engine's sync": _engine_sync,
             "a repair's reinstall": lambda c: _base_sync(c, reinstall=("mutagen",))}[command](copy)
    assert boot._pip(*built, lambda line: None) == 0
    assert seam.stop == {} and boot.stops == 0 and len(seam.commands) == 1
    judged = fw.stop_problems(_stop_record(seam.stop), copy, uv_runner.uv_exe(copy))
    assert "no record of the stop" in judged["identity"]


def test_an_unrelated_registered_process_is_never_stopped_and_the_wait_is_bounded(fc, fw, copy):
    from shared import uv_runner

    boot = _Bootstrap(run_s=1.0, register_args=["C:\\Windows\\System32\\notepad.exe"])
    seam = _seam(fc, boot, copy, stop_bound_s=0.2)
    assert boot._pip(*_base_sync(copy), lambda line: None) == 0
    assert boot.stops == 0 and seam.stop["observed"] is False and seam.stop["timed_out"] is True
    judged = fw.stop_problems(_stop_record(seam.stop), copy, uv_runner.uv_exe(copy))
    assert any("never seen running before the bound ran out" in problem for problem in judged["identity"])


def test_a_sync_that_had_already_ended_when_seen_is_not_an_interruption(fc, fw, copy):
    from shared import uv_runner

    boot = _Bootstrap(already_ended=True, linger_s=0.5)
    seam = _seam(fc, boot, copy, stop_bound_s=5.0)
    assert boot._pip(*_base_sync(copy), lambda line: None) == 0
    assert seam.stop["observed"] and seam.stop["running_when_asked"] is False and seam.stop["production_said_running"] is False
    judged = fw.stop_problems(_stop_record(seam.stop), copy, uv_runner.uv_exe(copy))
    assert any("already ended" in problem for problem in judged["identity"])
    assert any("did not find that sync running" in problem for problem in judged["identity"])
    assert any("did not report that sync stopped" in problem for problem in judged["interrupted"])


def test_a_stop_the_runner_did_not_report_is_not_evidence_of_an_interruption(fc, fw, copy):
    from shared import uv_runner

    boot = _Bootstrap(run_s=20.0, ignore_stop=True)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    assert boot._pip(*_base_sync(copy), lambda line: None) == 0
    judged = fw.stop_problems(_stop_record(seam.stop, ok=True, final="Setup complete"), copy, uv_runner.uv_exe(copy))
    assert judged["identity"] == []
    assert any("did not report that sync stopped" in problem for problem in judged["interrupted"])
    assert any("did not end as stopped" in problem for problem in judged["interrupted"])


def test_a_process_not_proved_to_be_setups_own_fails_the_identity(fc, fw, copy):
    from shared import uv_runner

    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0, owned=lambda pid: False)
    boot._pip(*_base_sync(copy), lambda line: None)
    judged = fw.stop_problems(_stop_record(seam.stop), copy, uv_runner.uv_exe(copy))
    assert any("not proved to be one this setup started" in problem for problem in judged["identity"])
    assert boot.stops == 0, "without ownership evidence the watcher must not ask production to stop"


def test_a_sync_that_ends_unseen_releases_the_runner_at_once_and_a_late_one_times_out(fc, copy):
    boot = _Bootstrap(run_s=0.05, register_args=["another"])
    seam = _seam(fc, boot, copy, stop_bound_s=30.0)
    began = time.monotonic()
    boot._pip(*_base_sync(copy), lambda line: None)
    assert time.monotonic() - began < 5.0, "the 30 s bound is not waited once the sync is over"
    assert seam.stop["observed"] is False and seam.stop["ended_unseen"] is True and seam.stop["timed_out"] is False
    assert seam.stop["watcher_finished"] is True
    late = _Bootstrap(run_s=0.05, register_after_s=0.4)
    seam = _seam(fc, late, copy, stop_bound_s=0.1)
    late._pip(*_base_sync(copy), lambda line: None)
    assert seam.stop["observed"] is False and seam.stop["timed_out"] is True and late.stops == 0


@pytest.mark.parametrize("record, check, fragment", [
    ({"started_by_setup_and_still_running": ["uv.exe (4242)"]}, "retired", "left running"),
    ({"started_by_setup_and_still_running": None}, "retired", "no record of what setup left running"),
    ({"readiness": {"receipt": True, "current": False, "import_proof": False}}, "readiness", "readiness was published"),
    ({"readiness": None}, "readiness", "no record of the environment's readiness"),
    ({"final": "Setup complete"}, "interrupted", "did not end as stopped"),
    ({"seconds": 31.0}, "interrupted", "s after the stop"),
], ids=["child-left", "no-child-record", "premature-receipt", "no-readiness-record", "not-stopped", "slow"])
def test_what_the_stopped_setup_left_behind_is_judged(fc, fw, copy, record, check, fragment):
    from shared import uv_runner

    boot = _Bootstrap(run_s=20.0)
    seam = _seam(fc, boot, copy, stop_bound_s=10.0)
    boot._pip(*_base_sync(copy), lambda line: None)
    judged = fw.stop_problems(_stop_record(seam.stop, **record), copy, uv_runner.uv_exe(copy))
    assert any(fragment in problem for problem in judged[check]), judged
    empty = fw.stop_problems({}, copy, uv_runner.uv_exe(copy))
    assert empty["identity"] and empty["interrupted"] and empty["retired"] and empty["readiness"], "an empty record proves nothing"


def test_an_offline_arm_never_starts_a_uv_command_that_could_go_online_and_refuses_downloads(fc, copy):
    boot = _Bootstrap(run_s=0.01)
    seam = fc.RunnerSeam(boot, copy, offline=True).install()
    assert boot._pip(*_base_sync(copy, offline=False), lambda line: None) == -1
    assert boot.started == [] and len(seam.refused) == 1 and seam.refused[0]["offline"] is False
    assert boot._pip(*_base_sync(copy, offline=True), lambda line: None) == 0 and len(boot.started) == 1
    consent = fc.ConsentSeam(boot, answer=False).install()
    assert boot._ask_download_consent(lambda line: None, "Some packages are not kept") is False
    assert consent.asked == ["Some packages are not kept"]
    online = _Bootstrap(run_s=0.01)
    fc.RunnerSeam(online, copy, offline=False).install()
    assert online._pip(*_base_sync(copy, offline=False), lambda line: None) == 0 and len(online.started) == 1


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


def test_the_policy_names_exactly_the_fresh_windows_runners_checks_and_children(fw):
    """v0.8.2 Phase 9B-1F: the exact contract is the runner's own list, check by check and child by child: a check or a child
    the runner stops recording is missing from every PASS it could write, and one the policy does not name is refused."""
    exact = POLICY["scenarios"]["fresh-windows"]["pass_requires"]["exact"]
    names = _check_names(QUALIFICATION / "fresh_windows.py", QUALIFICATION / "common.py",
                         values={"RECORDINGS_PER_ENGINE": str(fw.RECORDINGS_PER_ENGINE)})
    assert sorted(exact["checks"]) == sorted(names - OPTIONAL)
    assert set(exact["conditional_checks"]) == OPTIONAL and exact["conditional_checks"][next(iter(OPTIONAL))] == "candidate-bound"
    calls = _act_calls(QUALIFICATION / "fresh_windows.py")
    assert sorted(exact["runs"]) == sorted(calls)
    for label, spec in exact["runs"].items():
        assert (spec["mode"], spec["offline"], spec["finished"]) == (calls[label]["mode"], calls[label]["offline"], True), label
    assert exact["platform"] == "win32" and "archive" in exact["identity"]


def test_the_policy_names_exactly_the_optional_engines_checks_and_children(oe):
    exact = POLICY["scenarios"]["optional-engines"]["pass_requires"]["exact"]
    matrix = exact["check_matrix"][0]
    assert matrix["prefixes"] == [f"{engine} / {voice}" for engine, pair in oe.VOICES.items() for voice in pair]
    found = _check_names(QUALIFICATION / "optional_engines.py", QUALIFICATION / "common.py", values={"name": "<N>"})
    assert sorted(matrix["suffixes"]) == sorted(n[len("<N>"):] for n in found if n.startswith("<N>"))
    watched = oe.watched_folders(REPO_ROOT, {engine: {"environment": REPO_ROOT} for engine in oe.VOICES})
    expected = {n for n in found if "<N>" not in n} | {n.replace("<N>", key) for n in found
                                                       if "<N>" in n and not n.startswith("<N>") for key in watched}
    assert sorted(exact["checks"]) == sorted(expected)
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
