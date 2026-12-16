"""v0.9.0 P03-A: one environment path authority, the dependency projects under ``env/``, and which project may feed which
environment.

The authority (``act.runtime.env.env_paths``) must work before any environment exists; every uv operation must name its project
and its environment independently, so a project can never be installed into another project's environment; and moving the
manifests must change no dependency identity.
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

import source_probe
from act.runtime.env import env_paths, engine_env, uv as uv_runner
from act.runtime.maintenance import maintenance
from act.runtime import engines as registry

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
SOURCE_ROOT = REPO / "src"
#: The authority's file (P04-B/C: moved from scripts/shared/env_paths.py).
AUTHORITY = SOURCE_ROOT / "act" / "runtime" / "env" / "env_paths.py"
PROJECTS = ("base", "kokoro", "omnivoice")


def relative_project(key: str) -> str:
    return "env" if key == "base" else f"env/projects/{key}"


def project_of(root: Path, key: str) -> Path:
    return env_paths.base_project(root) if key == "base" else env_paths.engine_project(root, key)


def env_of(root: Path, key: str) -> Path:
    return env_paths.base_env(root) if key == "base" else env_paths.engine_env(root, key)


@pytest.fixture
def copy(tmp_path):
    """A copy of the app holding the three real dependency projects."""
    root = tmp_path / "ACT"
    for key in PROJECTS:
        folder = root.joinpath(*relative_project(key).split("/"))
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("pyproject.toml", "uv.lock"):
            shutil.copyfile(REPO.joinpath(*relative_project(key).split("/"), name), folder / name)
    return root


# --------------------------------------------------------------------------- #
# Importable before any environment exists
# --------------------------------------------------------------------------- #
def test_the_authority_imports_alone_with_the_standard_library_only(tmp_path):
    """Loaded from its file by an isolated interpreter with no site-packages (``-I -S``) and nothing of the app on the
    path: what it pulls in is the standard library, so it works before any environment exists."""
    program = (
        "import importlib.util, json, sys\n"
        "before = set(sys.modules)\n"
        "spec = importlib.util.spec_from_file_location('env_paths', sys.argv[1])\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "added = sorted({name.split('.')[0] for name in set(sys.modules) - before} - {'env_paths'})\n"
        "print(json.dumps({'foreign': [n for n in added if n not in sys.stdlib_module_names],\n"
        "                  'base': str(module.base_project('R'))}))\n"
    )
    done = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program, str(AUTHORITY)],
                          capture_output=True, text=True, cwd=tmp_path, timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"foreign": [], "base": str(Path("R") / "env")}


def test_the_authority_imports_nothing_of_the_application():
    tree = ast.parse(AUTHORITY.read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported == {"__future__", "re", "sys", "pathlib"}  # sys: the interpreter rule reads sys.platform (P05-A)


# --------------------------------------------------------------------------- #
# The staged layout after P03-A
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("flavour, root", [(PureWindowsPath, "C:\\Apps\\ACT"), (PurePosixPath, "/Users/a/ACT")])
def test_every_place_is_below_the_copy_on_both_platforms(monkeypatch, flavour, root):
    monkeypatch.setattr(env_paths, "Path", flavour)
    places = {
        "base project": env_paths.base_project(root), "kokoro project": env_paths.engine_project(root, "kokoro"),
        "omnivoice project": env_paths.engine_project(root, "omnivoice"), "base env": env_paths.base_env(root),
        "kokoro env": env_paths.engine_env(root, "kokoro"), "uv": env_paths.uv_home(root),
        "python": env_paths.python_install_dir(root), "mirror": env_paths.mirror_dir(root),
        "cache": env_paths.cache_dir(root), "scratch": env_paths.scratch_root(root),
        "confined": env_paths.confined_dir(root),
    }
    assert {name: place.relative_to(flavour(root)).as_posix() for name, place in places.items()} == {
        "base project": "env", "kokoro project": "env/projects/kokoro",
        # v0.9.0 P03-C: the environments moved into env/ (they were .venv and .venv-engines/<engine> at the top).
        "omnivoice project": "env/projects/omnivoice", "base env": "env/.venv", "kokoro env": "env/.venv-engines/kokoro",
        # v0.9.0 P03-B: the tools moved into env/, the package cache and the mirror side by side.
        "uv": "env/uv", "python": "env/python", "mirror": "env/cache/mirror",
        "cache": "env/cache/uv", "scratch": "env/uv/t", "confined": "env/uv/home",
    }


@pytest.mark.parametrize("name", ["", "..", "Kokoro", "a/b", "a\\b", "kokoro\n", ".venv", "x" * 33])
def test_a_name_that_is_not_an_engine_name_makes_no_path(name):
    for make in (env_paths.engine_env, env_paths.engine_project):
        with pytest.raises(ValueError):
            make("R", name)


@pytest.mark.parametrize("key", PROJECTS)
def test_the_real_projects_are_where_the_authority_says(key):
    for name in ("pyproject.toml", "uv.lock"):
        assert project_of(REPO, key).joinpath(name).is_file()


def test_no_second_copy_of_a_manifest_or_lock_is_left_at_a_retired_place():
    retired = [REPO / "pyproject.toml", REPO / "uv.lock"]
    for key in ("kokoro", "omnivoice"):
        retired += [SCRIPTS / "tts" / "engines" / key / name for name in ("pyproject.toml", "uv.lock")]
        # P04-B/C moved that engines folder into the package; nothing may have travelled with it.
        retired += [SOURCE_ROOT / "act" / "features" / "tts" / "engines" / key / name
                    for name in ("pyproject.toml", "uv.lock")]
    assert [path for path in retired if path.exists()] == []


def test_the_registry_and_the_engine_units_use_the_authority():
    for key in ("kokoro", "omnivoice"):
        assert registry.definition(key).project == env_paths.engine_project_relative(key)
        assert engine_env.project_dir(REPO, key) == env_paths.engine_project(REPO, key)
        assert engine_env.env_dir(REPO, key) == env_paths.engine_env(REPO, key)
    assert engine_env.project_dir(REPO, engine_env.BASE_KEY) == env_paths.base_project(REPO)
    assert uv_runner.project_dir(REPO) == env_paths.base_project(REPO)


def test_only_the_authority_spells_these_places():
    """No second, separately editable source: no other application module holds one of these names as a path literal.
    (Messages and comments may describe them.)"""
    names = {".venv", ".venv-engines", "pyproject.toml", "uv.lock", "uvc", "env/projects",
             # v0.9.0 P03-C: the environments
             "env/.venv", "env/.venv-engines",
             # v0.9.0 P03-B: the managed tooling
             "env/python", "env/uv", "env/cache", "env/cache/uv", "env/cache/mirror", "env/uv/t", "env/uv/home"}
    spelling = {}
    # P04-B/C: the application's source is the package under src/ plus the three developer sources in files/dev-tools/
    # (the same files the scan covered when everything was under scripts/). ``scripts/tts/engines`` stays the retired
    # spelling of the engine projects' place; they now live under ``env/projects/``.
    for path in [*source_probe.application_python_files(), *source_probe.RETAINED_SCRIPT_SOURCES]:
        found = {node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                 if isinstance(node, ast.Constant) and isinstance(node.value, str)
                 and (node.value in names
                      or node.value.startswith(("scripts/tts/engines", "env/projects/", "env/.venv")))}
        if found:
            spelling[path.relative_to(REPO).as_posix()] = found
    assert set(spelling) == {AUTHORITY.relative_to(REPO).as_posix()}, spelling


# --------------------------------------------------------------------------- #
# Which project may feed which environment
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("project", PROJECTS)
@pytest.mark.parametrize("environment", PROJECTS)
def test_an_environment_takes_only_its_own_project(copy, environment, project):
    target, source = env_of(copy, environment), project_of(copy, project)
    python = uv_runner.venv_python(target)
    commands = (
        lambda: uv_runner.check_target(copy, target, project=source),
        lambda: uv_runner.venv_command(copy, target, project=source),
        lambda: uv_runner.sync_command(copy, target, profile="user", offline=True, project=source),
        lambda: uv_runner.pip_install_command(copy, python, copy / "requirement.txt", project=source),
    )
    for command in commands:
        if project == environment:
            command()
        else:
            with pytest.raises(uv_runner.TargetRefused):
                command()


@pytest.mark.parametrize("engine", ["kokoro", "omnivoice"])
def test_leaving_the_project_out_never_puts_the_base_project_into_an_engine(copy, engine):
    target = env_paths.engine_env(copy, engine)
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.sync_command(copy, target, profile="user", offline=True)
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.venv_command(copy, target)
    command = uv_runner.sync_command(copy, env_paths.base_env(copy), profile="user", offline=True)
    assert command[command.index("--project") + 1] == str(env_paths.base_project(copy))


@pytest.mark.parametrize("place", ["env", "env/projects", "env/projects/kokoro", "env/projects/kokoro/.venv",
                                   "env/projects/.venv", "env/.venv/.venv", "env/.venv-engines"])
def test_no_environment_is_accepted_inside_the_project_tree_or_in_its_place(copy, place):
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.check_target(copy, copy.joinpath(*place.split("/")), project=env_paths.base_project(copy))


@pytest.mark.parametrize("name", ["pyproject.toml", "uv.lock"])
@pytest.mark.parametrize("key", PROJECTS)
def test_a_project_without_its_manifest_or_lock_is_refused(copy, key, name):
    (project_of(copy, key) / name).unlink()
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.check_target(copy, env_of(copy, key), project=project_of(copy, key))
    (project_of(copy, key) / name).mkdir()  # a folder of that name is not the file either
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.check_target(copy, env_of(copy, key), project=project_of(copy, key))


@pytest.mark.parametrize("key, linked", [("base", "env"), ("kokoro", "env"), ("kokoro", "env/projects"),
                                         ("omnivoice", "env/projects/omnivoice")])
def test_a_project_reached_through_a_link_is_refused(copy, tmp_path, key, linked):
    folder = copy.joinpath(*linked.split("/"))
    outside = tmp_path / "outside"
    folder.rename(outside)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(outside), str(folder))
    else:
        folder.symlink_to(outside, target_is_directory=True)
    try:
        assert (project_of(copy, key) / "uv.lock").is_file()  # reachable, and still refused
        with pytest.raises(uv_runner.TargetRefused):
            uv_runner.check_target(copy, env_of(copy, key), project=project_of(copy, key))
    finally:
        folder.rmdir() if sys.platform == "win32" else folder.unlink()


# --------------------------------------------------------------------------- #
# What a receipt binds to: contents, never places
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("key", PROJECTS)
def test_a_lock_identity_depends_on_the_two_files_alone(copy, tmp_path, key):
    elsewhere = tmp_path / "some other place"
    elsewhere.mkdir()
    for name in ("pyproject.toml", "uv.lock"):
        shutil.copyfile(project_of(copy, key) / name, elsewhere / name)
    here = uv_runner.lock_identity(copy, project=project_of(copy, key))
    assert here == uv_runner.lock_identity(copy, project=elsewhere)
    assert set(here) == {"pyproject_sha256", "uv_lock_sha256", "uv"}


def test_the_default_lock_identity_is_the_base_projects(copy):
    assert uv_runner.lock_identity(copy) == uv_runner.lock_identity(copy, project=env_paths.base_project(copy))
    assert uv_runner.lock_identity(copy) != uv_runner.lock_identity(copy, project=env_paths.engine_project(copy, "kokoro"))


def test_the_kokoro_download_figure_reads_the_base_lock_from_env(copy):
    """It subtracts what the base environment already cached; without the base lock there is no figure."""
    assert engine_env.cache_download_bytes(copy, "kokoro", "win32") > 0
    (env_paths.base_project(copy) / "uv.lock").unlink()
    assert engine_env.cache_download_bytes(copy, "kokoro", "win32") == 0


# --------------------------------------------------------------------------- #
# The developer commands, and cleanup
# --------------------------------------------------------------------------- #
@pytest.fixture
def developer(monkeypatch):
    """``uv_runner._main`` with nothing started: the command and the environment it would run with."""
    started = []

    class _Operation:
        def __init__(self, root):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    monkeypatch.setattr(uv_runner, "Operation", _Operation)
    monkeypatch.setattr(uv_runner, "environment", lambda root, operation, **kw: {})
    monkeypatch.setattr(uv_runner, "run", lambda command, env, **kw: started.append((list(command), dict(env))) or 0)
    return started


@pytest.mark.parametrize("key", PROJECTS)
def test_the_developer_passthrough_names_one_project_and_its_environment(developer, key):
    argv = ["uv"] + ([] if key == "base" else ["--engine", key]) + ["--", "tree"]
    assert uv_runner._main(argv) == 0
    [(command, env)] = developer
    assert command[1:] == ["tree"]
    assert env["UV_PROJECT"] == str(project_of(REPO, key))
    assert env["UV_PROJECT_ENVIRONMENT"] == str(env_of(REPO, key))


@pytest.mark.parametrize("extra", [["sync", "--project", "env/projects/kokoro"], ["sync", "--project=x"],
                                   ["--directory", "env", "sync"], ["sync", "--directory=env"]])
def test_the_developer_passthrough_refuses_a_second_project(developer, capsys, extra):
    assert uv_runner._main(["uv", "--", *extra]) == 2
    assert developer == [] and "--engine" in capsys.readouterr().out


@pytest.mark.parametrize("key", PROJECTS)
def test_the_developer_lock_check_names_the_project(developer, key):
    assert uv_runner._main(["check-lock"] + ([] if key == "base" else ["--engine", key])) == 0
    [(command, _env)] = developer
    assert command[command.index("--project") + 1] == str(project_of(REPO, key))


@pytest.mark.parametrize("relative", ["env/pyproject.toml", "env/uv.lock", "env/projects"])
def test_cleanup_can_never_reach_a_dependency_project(relative):
    assert relative in maintenance.PROTECTED_RELATIVE
