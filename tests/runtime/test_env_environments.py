"""v0.9.0 P03-C: the generated environments under ``env/``, beside the dependency projects.

``env/.venv`` is the base environment and ``env/.venv-engines/<engine>`` each engine's; the base repair's transaction
folders (``.venv.candidate-<token>``, ``.venv.replaced``, ``.venv.discarded``) stand beside ``env/.venv``. The places
earlier versions used at the top of the app's folder (``.venv``, ``.venv-engines`` and their transaction folders) are no
longer used, looked at, recovered or cleaned -- and are never changed. These tests hold:

* the path contract: every consumer names the same places, both launchers look there, every uv target pairs with its own
  project only, and the earlier places are refused as targets;
* ownership and transactions: ``env`` reached through a link is never used or written through; a record written before
  P03-C (naming the app's folder) is never evidence for anything under ``env``, and recovery never acts on the earlier
  transaction folders; an engine record of the earlier place does not make the new place this copy's;
* cleanup: Clear Downloaded Data removes exactly ``env/.venv`` and never ``env`` itself, the projects, the managed
  tools, the caches, the engines or anything an environment links to;
* developer protection: the ignore rules and the test-session guard cover the new places, ``env/python`` included, whose
  interpreter may add its own standard library's first-import bytecode and nothing else.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

import conftest
import ownership_support
from act.runtime.bootstrap import bootstrap
from act.runtime.maintenance import cleanup_worker, maintenance
from act.runtime.env import engine_env, env_paths, kokoro_env, uv as uv_runner, venv_layout
from act.runtime.setup import protocol as optional_setup_protocol
from act.features.tts.engines.omnivoice import runtime as omnivoice_runtime
from act.runtime import engines as registry

REPO = Path(__file__).resolve().parents[2]
BAT = REPO / "Setup_and_Run-audiobook-creation-tool.bat"
COMMAND = REPO / "Setup_and_Run-audiobook-creation-tool.command"
ENGINES = ("kokoro", "omnivoice")
PROJECTS = ("base", *ENGINES)


def _link(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _unlink(link: Path) -> None:
    link.rmdir() if sys.platform == "win32" else link.unlink()


def _tree(folder: Path) -> dict:
    """Every file below *folder* by its bytes' hash, links followed nowhere (a link is reported as one)."""
    found = {}
    for current, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs + files:
            path = Path(current) / name
            relative = path.relative_to(folder).as_posix()
            if venv_layout.is_link(path):
                found[relative] = "link"
            elif path.is_file():
                found[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def _write(path: Path, data: bytes = b"sentinel") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _project(root: Path, key: str) -> Path:
    return env_paths.base_project(root) if key == "base" else env_paths.engine_project(root, key)


def _env(root: Path, key: str) -> Path:
    return env_paths.base_env(root) if key == "base" else env_paths.engine_env(root, key)


@pytest.fixture
def copy(tmp_path):
    """A copy of the app with the three real dependency projects in ``env/``."""
    root = tmp_path / "ACT"
    for key in PROJECTS:
        folder = _project(root, key)
        folder.mkdir(parents=True, exist_ok=True)
        for name in env_paths.PROJECT_FILES:
            (folder / name).write_bytes((_project(REPO, key) / name).read_bytes())
    return root


# --------------------------------------------------------------------------- #
# A. The path contract
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("flavour, root", [(PureWindowsPath, "C:\\Apps\\ACT"), (PurePosixPath, "/Users/a/ACT")])
def test_the_environments_stand_in_env_beside_the_projects(monkeypatch, flavour, root):
    monkeypatch.setattr(env_paths, "Path", flavour)
    assert env_paths.base_env(root) == flavour(root, "env", ".venv")
    assert env_paths.engine_envs_dir(root) == flavour(root, "env", ".venv-engines")
    assert env_paths.engine_env(root, "kokoro") == flavour(root, "env", ".venv-engines", "kokoro")
    assert env_paths.GENERATED_ENVIRONMENTS == ("env/.venv", "env/.venv-engines")
    assert (env_paths.BASE_ENV_NAME, env_paths.ENGINE_ENVS_NAME) == (".venv", ".venv-engines")


def test_the_registry_names_each_engine_environment_under_env_and_the_release_refuses_the_folder_names():
    for key in ENGINES:
        assert registry.definition(key).environment == f"env/.venv-engines/{key}"
    assert (registry.BASE_ENV_DIR, registry.ENGINE_ENVS_DIR) == ("env/.venv", "env/.venv-engines")
    # Folder names, wherever they appear (the release's walk of scripts/): never "env", which holds the projects.
    assert registry.TABLES.environment_folders == frozenset({".venv", ".venv-engines"})


def test_every_consumer_names_the_same_environments_and_transaction_folders():
    base = env_paths.base_env(REPO)
    assert bootstrap.VENV_DIR == base == uv_runner.base_env(REPO) == optional_setup_protocol.main_venv(REPO)
    assert maintenance.compiled_target("virtual_environment", REPO) == base
    assert bootstrap._venv_aside_path() == REPO / "env" / ".venv.replaced"
    assert bootstrap._venv_discard_path() == REPO / "env" / ".venv.discarded"
    assert bootstrap._reserved_path("0123abcd") == REPO / "env" / ".venv.candidate-0123abcd"
    for key in ENGINES:
        assert engine_env.env_dir(REPO, key) == env_paths.engine_env(REPO, key) == REPO / "env" / ".venv-engines" / key
    assert kokoro_env.env_dir(REPO) == env_paths.engine_env(REPO, "kokoro")
    runtime_root = omnivoice_runtime.repo_root()
    assert omnivoice_runtime.parent_venv_dir() == env_paths.base_env(runtime_root)
    assert omnivoice_runtime.venv_dir() == env_paths.engine_env(runtime_root, "omnivoice")


def _code_lines(path: Path, comment: str) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line for line in lines if not line.strip().upper().startswith(comment)]


def test_both_launchers_look_for_the_environment_under_env_and_nowhere_else():
    bat = _code_lines(BAT, "REM")
    assert 'if not exist "env\\.venv\\Scripts\\python.exe" goto firstrun' in bat
    assert [line for line in bat if ".venv" in line and "env\\.venv" not in line] == []
    command = _code_lines(COMMAND, "#")
    assert 'if [ -e "env/.venv/bin/python" ] || [ -L "env/.venv/bin/python" ]; then' in command
    assert [line for line in command if ".venv" in line and "env/.venv" not in line] == []


#: A stand-in for PowerShell stage 0 in the launcher's scratch copy: "the person cancelled", so nothing is installed.
_STAGE_ZERO_CANCELS = "exit 2\r\n"


@pytest.fixture
def launcher_copy(tmp_path):
    """The real BAT in a scratch app folder whose stage 0 only cancels: the launcher's own routing, natively, with
    nothing installed, downloaded or started beyond cmd and that one PowerShell stand-in."""
    if sys.platform != "win32":
        pytest.skip("cmd.exe is needed")
    root = tmp_path / "ACT"
    stage0 = root / "src" / "act" / "runtime" / "stage0"  # where the launcher runs stage 0 from (P04-B/C)
    stage0.mkdir(parents=True)
    (root / BAT.name).write_bytes(BAT.read_bytes())
    (stage0 / "bootstrap_host.ps1").write_text(_STAGE_ZERO_CANCELS, encoding="ascii")
    return root


def _run_launcher(root: Path) -> tuple[int, str]:
    result = subprocess.run(["cmd", "/d", "/c", ".\\" + BAT.name], cwd=root, input="\r\n" * 4, capture_output=True,
                            text=True, timeout=120)
    return result.returncode, result.stdout


def test_the_launcher_starts_first_run_setup_when_only_an_earlier_versions_venv_is_there(launcher_copy):
    _write(launcher_copy / ".venv" / "Scripts" / "python.exe", b"an earlier version's interpreter")
    code, out = _run_launcher(launcher_copy)
    assert "first-time setup" in out and "repairing" not in out, out
    assert "Setup cancelled" in out and code == 0, out
    assert (launcher_copy / ".venv" / "Scripts" / "python.exe").read_bytes() == b"an earlier version's interpreter"


def test_the_launcher_treats_an_environment_under_env_as_this_copys_and_repairs_it_without_its_own_python(
        launcher_copy):
    _write(launcher_copy / "env" / ".venv" / "Scripts" / "python.exe", b"not run")
    code, out = _run_launcher(launcher_copy)
    assert "repairing the app environment" in out and "first-time setup" not in out, out
    assert "Setup cancelled" in out and code == 0, out


def test_the_launcher_refuses_an_env_folder_reached_through_a_link(launcher_copy, tmp_path):
    foreign = tmp_path / "someone else's env"
    _write(foreign / ".venv" / "Scripts" / "python.exe", b"not run")
    before = _tree(foreign)
    _link(launcher_copy / "env", foreign)
    try:
        code, out = _run_launcher(launcher_copy)
        assert "is a link to somewhere else" in out and code == 1, out
        assert "Setup cancelled" not in out
    finally:
        _unlink(launcher_copy / "env")
    assert _tree(foreign) == before


@pytest.mark.parametrize("project", PROJECTS)
@pytest.mark.parametrize("environment", PROJECTS)
def test_each_environment_under_env_takes_only_its_own_project(copy, environment, project):
    if project == environment:
        uv_runner.check_target(copy, _env(copy, environment), project=_project(copy, project))
    else:
        with pytest.raises(uv_runner.TargetRefused):
            uv_runner.check_target(copy, _env(copy, environment), project=_project(copy, project))


@pytest.mark.parametrize("place, key", [
    (".venv", "base"),                                   # the base environment of earlier versions
    (".venv-engines/kokoro", "kokoro"),                  # an engine environment of earlier versions
    (".venv-engines/omnivoice", "omnivoice"),
    ("env/.venv-engines/../../.venv-engines/kokoro", "kokoro"),   # a way back to it
    ("env/.venv.replaced", "base"),                      # the base repair's transaction folders
    ("env/.venv.discarded", "base"),
    ("env/.venv.candidate-0123abcd", "base"),
    ("env/.venv-engines/kokoro.candidate-0123abcd", "kokoro"),
    ("env/.venv-engines", "base"),
    ("env/.venv/.venv-engines/kokoro", "kokoro"),        # inside the base environment
    ("env/projects/kokoro/.venv", "kokoro"),             # where uv would put one of its own accord
])
def test_the_earlier_places_and_everything_near_the_new_ones_are_not_targets(copy, place, key):
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.check_target(copy, copy.joinpath(*place.split("/")), project=_project(copy, key))


@pytest.mark.parametrize("linked", ["env/.venv", "env/.venv-engines", "env/.venv-engines/kokoro"])
def test_an_environment_place_reached_through_a_link_is_refused(copy, tmp_path, linked):
    foreign = tmp_path / "someone else's"
    _write(foreign / "sentinel.bin")
    before = _tree(foreign)
    _link(copy.joinpath(*linked.split("/")), foreign)
    try:
        key = "base" if linked == "env/.venv" else "kokoro"
        with pytest.raises(uv_runner.TargetRefused):
            uv_runner.check_target(copy, _env(copy, key), project=_project(copy, key))
    finally:
        _unlink(copy.joinpath(*linked.split("/")))
    assert _tree(foreign) == before


# --------------------------------------------------------------------------- #
# B. Ownership and the base repair's transactions
# --------------------------------------------------------------------------- #
@pytest.fixture
def app(monkeypatch, tmp_path):
    """A disposable app folder for the bootstrap: ``REPO_ROOT`` and ``VENV_DIR`` (``env/.venv``) inside it."""
    root = tmp_path / "ACT"
    (root / "env").mkdir(parents=True)
    monkeypatch.setattr(bootstrap, "REPO_ROOT", root)
    monkeypatch.setattr(bootstrap, "VENV_DIR", env_paths.base_env(root))
    monkeypatch.setattr(bootstrap, "LOGS_DIR", tmp_path / "logs")
    ownership_support.stand_in_app_python(monkeypatch, tmp_path)
    return root


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def _fake_create(argv, log) -> bool:
    """What the pinned uv leaves in the published folder: a pyvenv.cfg and an interpreter, nothing else."""
    _write(bootstrap.VENV_DIR / "pyvenv.cfg", f"home = {bootstrap.APP_PYTHON.parent}\nuv = {uv_runner.UV_VERSION}\n"
           .encode())
    ownership_support.make_interpreter(bootstrap.venv_python())
    return True


def test_a_new_environment_is_reserved_beside_env_venv_published_there_and_recorded(app, monkeypatch):
    monkeypatch.setattr(bootstrap, "create_venv", _fake_create)
    log = _Log()
    transaction = bootstrap.VenvReplacement()
    assert transaction.create(["python"], log), log.text
    assert sorted(p.name for p in (app / "env").iterdir()) == [".venv"]  # the reservation was renamed into place
    record, problem = bootstrap.ownership_record()
    assert problem == "" and record["root"] == str(app / "env") and record["name"] == ".venv"
    assert bootstrap.ownership_problem() == ""
    assert bootstrap.directory_identity(bootstrap.VENV_DIR) == record["environment"]["id"]


def test_env_reached_through_a_link_is_never_used_written_through_or_recorded(app, monkeypatch, tmp_path):
    monkeypatch.setattr(bootstrap, "create_venv", _fake_create)
    foreign = tmp_path / "someone else's env"
    _write(foreign / "pyproject.toml", b"not the app's")
    (app / "env").rmdir()
    _link(app / "env", foreign)
    try:
        before = _tree(foreign)
        assert bootstrap.environments_folder_link() == app / "env"
        log = _Log()
        assert not bootstrap.VenvReplacement().create(["python"], log)
        assert "reached through a link" in log.text
        assert _tree(foreign) == before, "something was reserved, published or built through the link"
        assert bootstrap.ownership_record() == (None, "")
        # Something already there through the link is not this copy's, and its interpreter may not run.
        _write(foreign / ".venv" / "pyvenv.cfg")
        assert bootstrap.directory_identity(bootstrap.VENV_DIR) is None
        assert bootstrap.ownership_problem() == bootstrap.UNRECORDED_ENVIRONMENT_DETAIL
        assert bootstrap.execution_problem()
    finally:
        _unlink(app / "env")


def _earlier_record(app: Path, environment: dict | None, pending: dict | None) -> None:
    """A record as a build before P03-C wrote it: ``root`` is the app's folder itself, where its ``.venv`` stood."""
    data = {"schema": bootstrap.OWNERSHIP_SCHEMA, "role": bootstrap.OWNERSHIP_ROLE, "root": str(app), "name": ".venv",
            "environment": environment, "pending": pending, "written_at": "2026-12-05T10:00:00"}
    bootstrap.env_ownership.write_record(Path(bootstrap.OWNERSHIP_FILE), data, bootstrap._RECORD_FOLDERS)


def _identity(path: Path) -> list:
    identity = bootstrap.env_ownership.directory_identity(path, path.parent)
    assert identity is not None
    return identity


def test_a_record_written_before_p03c_is_never_evidence_for_env_and_its_folders_stay_as_they_are(app, monkeypatch):
    earlier = {name: _write(app / name / "pyvenv.cfg").parent for name in (".venv", ".venv.replaced")}
    _write(app / ".venv-engines" / "kokoro" / "pyvenv.cfg")
    entry = lambda path: {"id": _identity(path), "interpreter": None, "reserved": None}  # noqa: E731
    _earlier_record(app, None, {"operation": "replace", "previous": entry(earlier[".venv.replaced"]),
                                "candidate": entry(earlier[".venv"]), "discard": None})
    before = _tree(app)
    assert bootstrap.ownership_record() == (None, bootstrap.MOVED_INSTALLATION_DETAIL)
    assert not bootstrap.unfinished_replacement()
    log = _Log()
    assert bootstrap.recover_interrupted_replacement(log) == ""
    assert _tree(app) == before, "recovery acted on a folder an earlier build recorded at the top of the app's folder"
    # A folder put at env/.venv is not vouched for by that record.
    _write(bootstrap.VENV_DIR / "pyvenv.cfg")
    assert bootstrap.ownership_problem() == bootstrap.MOVED_INSTALLATION_DETAIL
    assert bootstrap.replacement_refusal()
    bootstrap.VENV_DIR.joinpath("pyvenv.cfg").unlink()
    bootstrap.VENV_DIR.rmdir()
    # This copy makes its own: the earlier folders are left exactly as they were.
    monkeypatch.setattr(bootstrap, "create_venv", _fake_create)
    assert bootstrap.VenvReplacement().create(["python"], log), log.text
    record, problem = bootstrap.ownership_record()
    assert problem == "" and record["root"] == str(app / "env") and record["pending"] is None
    after = {path: digest for path, digest in _tree(app).items() if not path.startswith("env/")}
    assert after == before


def test_recovery_never_reaches_an_earlier_transaction_folder_even_when_the_record_names_its_identity(app):
    """A current-layout record whose previous environment's identity is that of the earlier ``.venv.replaced`` at the
    top (a folder moved there by hand): recovery finds it only where it may stand, under ``env``, so it is never moved back
    or deleted."""
    earlier = _write(app / ".venv.replaced" / "pyvenv.cfg").parent
    entry = {"id": _identity(earlier), "interpreter": None, "reserved": None}
    bootstrap._write_record(None, {"operation": "replace", "previous": entry, "candidate": None, "discard": None})
    before = _tree(app)
    log = _Log()
    bootstrap.recover_interrupted_replacement(log)
    assert _tree(app) == before
    assert not bootstrap.VENV_DIR.exists()


def test_a_full_replacement_under_env_keeps_the_previous_environment_until_the_new_one_commits(app, monkeypatch):
    """Positive control: make, record, set aside to ``env/.venv.replaced``, make again, roll back, then commit."""
    monkeypatch.setattr(bootstrap, "create_venv", _fake_create)
    log = _Log()
    assert bootstrap.VenvReplacement().create(["python"], log), log.text
    first = bootstrap.directory_identity(bootstrap.VENV_DIR)
    _write(app / ".venv" / "pyvenv.cfg", b"an earlier version's")  # the top's .venv is never touched
    before_top = _tree(app / ".venv")

    failed = bootstrap.VenvReplacement()
    assert failed.set_aside(log), log.text
    assert failed.aside == app / "env" / ".venv.replaced" and bootstrap.directory_identity(failed.aside) == first
    assert failed.create(["python"], log), log.text
    assert failed.rollback(log), log.text  # a candidate that failed its proof: the previous environment comes back
    assert bootstrap.directory_identity(bootstrap.VENV_DIR) == first
    assert not (app / "env" / ".venv.replaced").exists()

    replacement = bootstrap.VenvReplacement()
    assert replacement.set_aside(log) and replacement.create(["python"], log), log.text
    assert replacement.commit(log), log.text
    assert bootstrap.directory_identity(bootstrap.VENV_DIR) not in (None, first)
    assert sorted(p.name for p in (app / "env").iterdir()) == [".venv"]
    assert _tree(app / ".venv") == before_top


def test_the_engine_lease_of_a_repair_is_the_app_folder_s_never_one_under_env(app):
    """The locks every install, repair and OmniVoice user of this copy shares stay in the app's runtime data: anchored
    at the folder the environment stands in, they would have moved into ``env/files/...`` with it, beyond every other
    user's reach."""
    log = _Log()
    lease, refusal = bootstrap._take_engine_lease(log, "refused")
    try:
        assert refusal is None and lease is not None, log.text
        assert (app / "files" / "runtime-data" / "locks" / "setup.lock").exists()
        assert not (app / "env" / "files").exists()
    finally:
        lease.release()


def test_an_unrecorded_folder_at_the_aside_under_env_blocks_a_repair_and_is_kept(app, monkeypatch):
    monkeypatch.setattr(bootstrap, "create_venv", _fake_create)
    log = _Log()
    assert bootstrap.VenvReplacement().create(["python"], log), log.text
    stranger = _write(app / "env" / ".venv.replaced" / "keep.txt", b"somebody's")
    assert bootstrap.replacement_refusal()
    assert not bootstrap.VenvReplacement().set_aside(log)
    assert stranger.read_bytes() == b"somebody's"


# --------------------------------------------------------------------------- #
# Engine environments: the record of the earlier place does not vouch for the new one
# --------------------------------------------------------------------------- #
def test_an_engine_record_of_the_earlier_place_does_not_make_the_new_place_this_copys(copy):
    folder = env_paths.engine_env(copy, "kokoro")
    _write(folder / "pyvenv.cfg")
    earlier = {"schema": engine_env.OWNERSHIP_SCHEMA, "role": engine_env.OWNERSHIP_ROLE, "engine": "kokoro",
               "root": str(copy), "name": ".venv-engines/kokoro", "environment": _identity(folder),
               "written_at": "2026-12-05T10:00:00"}
    record = engine_env.ownership_record_path(copy, "kokoro")
    bootstrap.env_ownership.write_record(record, earlier, engine_env._RECORD_FOLDERS)
    problem = engine_env.ownership_problem(copy, "kokoro")
    assert problem and "moved or copied" in problem
    with pytest.raises(OSError):
        engine_env.remove_environment(copy, "kokoro")
    assert (folder / "pyvenv.cfg").read_bytes() == b"sentinel"


def test_an_engine_environment_is_never_reserved_through_a_linked_engines_folder(copy, tmp_path):
    foreign = tmp_path / "someone else's engines"
    foreign.mkdir()
    before = _tree(foreign)
    _link(env_paths.engine_envs_dir(copy), foreign)
    try:
        assert engine_env.ownership_problem(copy, "kokoro")
        with pytest.raises((OSError, uv_runner.TargetRefused)):
            engine_env.new_environment(copy, "kokoro")
    finally:
        _unlink(env_paths.engine_envs_dir(copy))
    assert _tree(foreign) == before


def test_the_earlier_engine_environment_is_never_this_versions(copy):
    earlier = _write(copy / ".venv-engines" / "kokoro" / "pyvenv.cfg").parent
    assert engine_env.env_dir(copy, "kokoro") != earlier
    assert engine_env.ownership_problem(copy, "kokoro") == ""  # nothing is at the new place
    assert (earlier / "pyvenv.cfg").read_bytes() == b"sentinel"


# --------------------------------------------------------------------------- #
# C. Cleanup: exactly env/.venv, never env itself or anything beside it
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("relative", ["env", "env/pyproject.toml", "env/uv.lock", "env/projects", "env/projects/kokoro",
                                      "env/python", "env/uv", "env/cache", "env/cache/uv", "env/cache/mirror",
                                      "env/.venv-engines", "env/.venv-engines/kokoro"])
def test_no_cleanup_target_may_be_env_or_anything_permanent_or_generated_beside_the_environment(copy, monkeypatch,
                                                                                               relative):
    monkeypatch.setattr(maintenance, "compiled_target",
                        lambda asset_id, root: Path(root).joinpath(*relative.split("/")))
    with pytest.raises(maintenance.UnsafeTargetError):
        maintenance.authorized_target("virtual_environment", copy)


def test_no_catalog_item_names_an_earlier_versions_place_or_reaches_env_beyond_the_base_environment():
    targets = {asset.relative_target for asset in maintenance.CATALOG}
    assert "env/.venv" in targets
    assert not {target for target in targets if target.startswith((".venv", "env")) and target != "env/.venv"}


def test_clear_downloaded_data_removes_exactly_env_venv(tmp_path):
    root = tmp_path / "ACT"
    for name in ("config.toml", "files/config/config.toml", "README.md", "files/runtime-data/settings.json",
                 "md-instructions/Briefing.md"):
        _write(root.joinpath(*name.split("/")))
    (root / "src" / "act" / "runtime" / "maintenance").mkdir(parents=True)  # the app's source (P04-B/C layout)
    (root / "files" / "tests").mkdir(parents=True)
    _write(root / "env" / ".venv" / "pyvenv.cfg")
    _write(root / "env" / ".venv" / "Lib" / "site-packages" / "thing.py")
    outside = _write(tmp_path / "outside" / "sentinel.txt", b"never removed").parent
    _link(root / "env" / ".venv" / "Lib" / "escape", outside)
    kept = ("env/pyproject.toml", "env/uv.lock", "env/projects/kokoro/uv.lock", "env/python/x/python.exe",
            "env/uv/uv.exe", "env/cache/uv/CACHEDIR.TAG", "env/cache/mirror/20261009/a.tar.gz",
            "env/.venv-engines/kokoro/pyvenv.cfg", "env/.venv.replaced/pyvenv.cfg", ".venv/pyvenv.cfg",
            ".venv-engines/kokoro/pyvenv.cfg", ".venv.replaced/pyvenv.cfg")
    for name in kept:
        _write(root.joinpath(*name.split("/")))
    before = {name: digest for name, digest in _tree(root).items() if not name.startswith("env/.venv/")
              and name != "env/.venv"}
    outside_before = _tree(outside)
    assert maintenance.authorized_target("virtual_environment", root) == root / "env" / ".venv"
    outcome = cleanup_worker.process_asset("virtual_environment", root)
    assert outcome.status == "removed", outcome.message
    assert not (root / "env" / ".venv").exists()
    after = {name: digest for name, digest in _tree(root).items()
             if not name.startswith(("files/runtime-data/locks", "files/runtime-data/omnivoice"))}
    assert after == {name: digest for name, digest in before.items()
                     if not name.startswith(("files/runtime-data/locks", "files/runtime-data/omnivoice"))}
    assert _tree(outside) == outside_before


def test_clear_downloaded_data_refuses_env_reached_through_a_link(tmp_path):
    root, foreign = tmp_path / "ACT", tmp_path / "foreign env"
    _write(foreign / ".venv" / "pyvenv.cfg")
    (root / "src").mkdir(parents=True)
    _link(root / "env", foreign)
    try:
        before = _tree(foreign)
        with pytest.raises(maintenance.UnsafeTargetError):
            maintenance.authorized_target("virtual_environment", root)
        outcome = cleanup_worker.process_asset("virtual_environment", root)
        assert outcome.status != "removed"
        assert _tree(foreign) == before
    finally:
        _unlink(root / "env")


# --------------------------------------------------------------------------- #
# E. Developer protection: ignore rules and the test-session guard
# --------------------------------------------------------------------------- #
def _ignored(relative: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", "--no-index", relative], cwd=REPO).returncode == 0


@pytest.mark.parametrize("relative", ["env/.venv/pyvenv.cfg", "env/.venv-engines/kokoro/pyvenv.cfg",
                                      "env/.venv.replaced/pyvenv.cfg", "env/.venv.discarded/pyvenv.cfg",
                                      "env/.venv.candidate-0123abcd/pyvenv.cfg",
                                      ".venv/pyvenv.cfg", ".venv-engines/kokoro/pyvenv.cfg",
                                      ".venv.replaced/pyvenv.cfg"])
def test_the_new_and_the_earlier_environment_places_are_ignored(relative):
    assert _ignored(relative)


def test_env_itself_and_its_projects_are_not_ignored():
    for relative in ("env/pyproject.toml", "env/uv.lock", "env/projects/kokoro/pyproject.toml",
                     "env/projects/kokoro/uv.lock", "env/projects/omnivoice/pyproject.toml",
                     "env/projects/omnivoice/uv.lock"):
        assert not _ignored(relative), relative


def test_the_session_guard_watches_the_new_places_and_keeps_the_earlier_ones():
    guarded = conftest._GUARDED_PATHS
    expected_per_test = {
        "the real env folder": REPO / "env",
        "the real base environment marker": REPO / "env" / ".venv" / "pyvenv.cfg",
        "the real base environment requirements stamp": REPO / "env" / ".venv" / ".requirements-state.json",
        "the real base environment receipt": REPO / "env" / ".venv" / ".act-environment.json",
        "the real base environment import proof": REPO / "env" / ".venv" / ".import-proof.json",
        "the real base environment Kokoro proof": REPO / "env" / ".venv" / ".kokoro-proof.json",
        "the real env engine environments": REPO / "env" / ".venv-engines",
        "the real env Kokoro environment marker": REPO / "env" / ".venv-engines" / "kokoro" / "pyvenv.cfg",
        "the real env OmniVoice environment marker": REPO / "env" / ".venv-engines" / "omnivoice" / "pyvenv.cfg",
    }
    for name, path in expected_per_test.items():
        assert guarded[name] == path and name in conftest._PER_TEST_GUARDED, name
    assert {"the real env folder", "the real env engine environments"} <= conftest._SHALLOW_GUARDED
    assert guarded["the real managed interpreter"] == REPO / "env" / "python"
    assert "the real managed interpreter" not in conftest._PER_TEST_GUARDED  # a whole tree: once per session
    assert "the real managed interpreter" in conftest._LINK_SAFE_TREES
    # The earlier places keep their guards.
    assert guarded["the real requirements stamp"] == REPO / ".venv" / ".requirements-state.json"
    assert guarded["the real independent engine environments"] == REPO / ".venv-engines"
    assert REPO / "env" in conftest.PRODUCTION_WRITE_ROOTS and REPO / ".venv" in conftest.PRODUCTION_WRITE_ROOTS


def _interpreter(root: Path, key: str = "cpython-3.12.15-windows-x86_64-none") -> Path:
    home = root / key
    _write(home / "python.exe", b"MZ interpreter")
    _write(home / "python312.dll", b"MZ library")
    _write(home / "Lib" / "json" / "__init__.py", b"# stdlib\n")
    _write(home / "Lib" / "site-packages" / "pip" / "__init__.py", b"# pip\n")
    _write(home / "Tools" / "scripts" / "demo.py", b"# a script outside the standard library\n")
    return home


def _fingerprint(root: Path):
    return conftest._fingerprint(root, follow_links=False, ignore=conftest._env_python_ignore(root))


def test_the_managed_interpreter_may_add_its_own_stdlib_bytecode_and_nothing_else(tmp_path):
    root = tmp_path / "env" / "python"
    home = _interpreter(root)
    before = _fingerprint(root)
    _write(home / "Lib" / "json" / "__pycache__" / "__init__.cpython-312.pyc", b"bytecode")
    assert _fingerprint(root) == before, "the interpreter's own first import of its standard library was not excused"


@pytest.mark.parametrize("change", ["interpreter", "library", "site-packages", "outside Lib", "foreign tag", "no source",
                                    "new file", "link"])
def test_any_other_change_to_the_managed_interpreter_is_seen(tmp_path, change):
    root = tmp_path / "env" / "python"
    home = _interpreter(root)
    before = _fingerprint(root)
    if change == "interpreter":
        _write(home / "python.exe", b"MZ something else")
    elif change == "library":
        _write(home / "DLLs" / "_ssl.pyd", b"MZ")
    elif change == "site-packages":
        _write(home / "Lib" / "site-packages" / "pip" / "__pycache__" / "__init__.cpython-312.pyc", b"bytecode")
    elif change == "outside Lib":  # its own tag and its source beside it, but not the standard library's bytecode
        _write(home / "Tools" / "scripts" / "__pycache__" / "demo.cpython-312.pyc", b"bytecode")
    elif change == "foreign tag":
        _write(home / "Lib" / "json" / "__pycache__" / "__init__.cpython-313.pyc", b"bytecode")
    elif change == "no source":
        _write(home / "Lib" / "json" / "__pycache__" / "missing.cpython-312.pyc", b"bytecode")
    elif change == "new file":
        _write(root / "cache.bin", b"x")
    else:
        _link(root / "elsewhere", tmp_path)
    assert _fingerprint(root) != before, change


def test_the_managed_interpreter_s_own_bytecode_is_excused_only_with_its_own_tag(tmp_path):
    root = tmp_path / "env" / "python"
    _interpreter(root)
    assert conftest._bundled_cache_tag(root, conftest._ENV_PYTHON_FOLDERS) == "cpython-312"
    (root / "cpython-3.12.15-windows-x86_64-none" / "python313.dll").write_bytes(b"MZ")
    assert conftest._bundled_cache_tag(root, conftest._ENV_PYTHON_FOLDERS) is None, "two tags excuse nothing"
