"""v0.9.0 P04-A: the ``src/act`` package skeleton and the script-entry contract (plan section 11, refinement 8).

Every future ACT process entry runs as a script file and begins with the prologue in ``src/act/__main__.py``, which finds
``src/`` from the file's own location and imports ``act`` absolutely. These tests hold that contract structurally and
then prove it with real interpreters in child processes, never in this process (whose ``sys.path`` the suite arranged):

- the interpreter running the suite (the base developer environment, which has no ``act`` installed) and this checkout's
  managed CPython (classified by the app's own resolver and its pinned build), with ``-I -B`` as the workers start;
- an entry at the top of the package and one nested three packages deep, in a disposable copy whose path has spaces;
- a working directory elsewhere, a conflicting ``PYTHONPATH`` and a decoy ``act`` package in the working directory;
- the managed Python with no ``env/`` at all and no ``site`` (``-S``), as before the base environment exists;
- refusals: a copy without its package marker, an entry outside ``src/act``, an ``act`` imported from elsewhere.

The probe records, with an audit hook installed before the prologue, every write, network, process and removal event
the prologue causes, and which modules it imports; there must be none but the standard library's and ``act``'s. The
installed engine interpreters (Kokoro, OmniVoice) are optional per checkout, so their proof is the P04-A checkpoint's
bounded agent-run probe (plan section 16), not a test here: a test that skipped where they are absent would prove
nothing. Native macOS execution of this contract is still owed (P04-F).
"""

from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import source_probe
from act.runtime.env import env_paths, uv as uv_runner

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SRC = REPO_ROOT / "src"
PACKAGE = SRC / "act"
MAIN = PACKAGE / "__main__.py"
BEGIN = "# --- ACT script-entry prologue"
END = "# --- end of the ACT script-entry prologue ---"
NOT_INSIDE = "is not inside an app copy's src/act package"
NOT_OURS = "ACT cannot start: act was imported from"
TIMEOUT = 60

#: Run before the prologue: an audit hook that records what the prologue does, and the modules already loaded.
PROBE_HEAD = '''from __future__ import annotations

import sys as _probe_sys

_PROBE_BEFORE = set(_probe_sys.modules)
_PROBE_EVENTS = []
_PROBE_ON = [True]
_PROBE_WATCHED = {"os.mkdir", "os.rename", "os.replace", "os.remove", "os.rmdir", "os.unlink", "shutil.rmtree",
                  "shutil.copyfile", "shutil.move", "socket.connect", "socket.getaddrinfo", "socket.bind",
                  "subprocess.Popen", "os.system", "os.startfile", "os.posix_spawn", "os.spawn", "os.exec",
                  "os.fork", "os.kill", "winreg.SetValue", "winreg.CreateKey"}


def _probe_hook(event, args):
    if not _PROBE_ON[0]:
        return
    if event in _PROBE_WATCHED:
        _PROBE_EVENTS.append(event)
    elif event == "open" and len(args) > 2 and ((isinstance(args[1], str) and any(c in args[1] for c in "wax+"))
                                               or (isinstance(args[2], int) and args[2] & 3)):
        _PROBE_EVENTS.append(f"open for writing {args[0]!r}")


_probe_sys.addaudithook(_probe_hook)

'''

#: Run after the prologue: what it left behind, as one JSON line.
PROBE_TAIL = '''
_PROBE_ON[0] = False
_PROBE_ADDED = sorted(set(_probe_sys.modules) - _PROBE_BEFORE)
import json as _probe_json  # noqa: E402
from importlib.util import find_spec as _probe_find_spec  # noqa: E402

print(_probe_json.dumps({
    "act_file": act.__file__, "src": str(_SRC), "path": _probe_sys.path,
    "isolated": _probe_sys.flags.isolated, "no_bytecode": _probe_sys.flags.dont_write_bytecode,
    "no_site": _probe_sys.flags.no_site, "executable": _probe_sys.executable,
    "added": _PROBE_ADDED, "events": _PROBE_EVENTS,
    "not_stdlib": [name for name in _PROBE_ADDED if name.partition(".")[0] not in _probe_sys.stdlib_module_names
                   and name.partition(".")[0] != "act"],
    "bare_names": {name: _probe_find_spec(name) is not None for name in ("app", "core", "features", "runtime", "ui")},
}))
'''


# --------------------------------------------------------------------------- #
# Structure
# --------------------------------------------------------------------------- #
def prologue_of(text: str) -> str:
    """The block between the prologue's two marker comments, markers included."""
    start, end = text.index(BEGIN), text.index(END) + len(END)
    assert text.count(BEGIN) == 1 and text.count(END) == 1
    return text[start:end] + "\n"


def statements(block: str) -> list[str]:
    return [ast.dump(node) for node in ast.parse(block).body]


def test_every_process_entry_begins_with_the_identical_prologue():
    """The one contract every entry follows: after its docstring and ``from __future__``, the same block, statement for
    statement. P04-B/P04-C register each entry here as it moves into the package."""
    canonical = statements(prologue_of(MAIN.read_text(encoding="utf-8")))
    assert source_probe.PROCESS_ENTRIES and "act/__main__.py" in source_probe.PROCESS_ENTRIES
    for relative in source_probe.PROCESS_ENTRIES:
        text = (SRC / relative).read_text(encoding="utf-8")
        assert statements(prologue_of(text)) == canonical, relative
        body = ast.parse(text).body
        leading = [node for node in body[:2] if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                   or isinstance(node, ast.ImportFrom) and node.module == "__future__"]
        assert [ast.dump(node) for node in body[len(leading):len(leading) + len(canonical)]] == canonical, relative


def test_the_prologue_finds_src_from_its_own_file_only():
    """No fixed parent count, and nothing from the caller: not the working directory, the environment or ``site``."""
    block = prologue_of(MAIN.read_text(encoding="utf-8"))
    tree = ast.parse(block)
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
                for alias in node.names} | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported == {"sys", "pathlib", "Path", "act"}, imported
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "__file__" in names and "parents" in attributes
    assert not names & {"os", "site", "importlib"} and not attributes & {"getcwd", "cwd", "environ", "getenv", "home"}
    for node in ast.walk(tree):  # parents[N]: a depth that breaks when the entry moves
        assert not (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute)
                    and node.value.attr == "parents"), ast.unparse(node)
    assert "PYTHONPATH" not in block and ".pth" not in block


def test_the_package_initializers_import_and_define_nothing():
    """Every ``__init__.py`` on a bootstrap chain stays standard-library safe by holding nothing but its docstring: no
    eager import, no version constant (``act.__version__`` comes with ``core/version.py`` in P04-B), no state."""
    initializers = [path for path in source_probe.package_python_files() if path.name == "__init__.py"]
    assert PACKAGE / "__init__.py" in initializers and len(initializers) >= 2
    for path in initializers:
        body = ast.parse(path.read_text(encoding="utf-8")).body
        if path == PACKAGE / "__init__.py":
            version_import = body.pop()
            assert ast.unparse(version_import) == "from act.core.version import VERSION as __version__"
        assert len(body) == 1 and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str), path.relative_to(REPO_ROOT).as_posix()


def test_the_process_entries_import_only_the_standard_library_and_act():
    for relative in source_probe.PROCESS_ENTRIES:
        if relative.startswith("act/features/"):
            continue  # feature CLIs and isolated engine workers may load their installed dependencies
        tree = ast.parse((SRC / relative).read_text(encoding="utf-8"))
        roots = {alias.name.partition(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
                 for alias in node.names}
        roots |= {node.module.partition(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                  and node.module and not node.level}
        assert not {root for root in roots if root not in sys.stdlib_module_names and root not in ("act", "__future__")}, \
            (relative, roots)


# --------------------------------------------------------------------------- #
# Interpreters (classified by the app's own resolvers; nothing unclassified is run)
# --------------------------------------------------------------------------- #
def base_python() -> Path:
    """The interpreter running the suite: this checkout's base developer environment."""
    return Path(sys.executable)


def managed_python() -> Path:
    python = uv_runner.managed_python(REPO_ROOT)
    assert python.is_file(), f"this checkout's managed Python is missing: {python}"
    assert uv_runner.interpreter_build(REPO_ROOT) == uv_runner.PYTHON_BUILD, "not the pinned managed build"
    assert uv_runner.home_problem(REPO_ROOT, env_paths.base_env(REPO_ROOT)) == "", \
        "the base environment does not run on this managed Python"
    return python


INTERPRETERS = {"base": base_python, "managed": managed_python}


def clean_env(**extra: str) -> dict:
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PYTHON")}
    env.update(extra)
    return env


def run(python: Path, *args, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([str(python), *map(str, args)], cwd=str(cwd), env=clean_env() if env is None else env,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT)


def report(result: subprocess.CompletedProcess) -> dict:
    assert result.returncode == 0, (result.returncode, result.stdout[-800:], result.stderr[-1500:])
    return json.loads(result.stdout.strip().splitlines()[-1])


def inside_package(copy: Path, entries) -> list[str]:
    """The ``sys.path`` entries at or below the copy's ``src/act``: never an import root after the prologue."""
    package = (copy / "src" / "act").resolve()
    return [entry for entry in entries if (place := Path(entry or ".").resolve()) == package or package in place.parents]


def snapshot(root: Path) -> dict[str, int]:
    return {path.relative_to(root).as_posix(): path.stat().st_size for path in sorted(root.rglob("*"))}


# --------------------------------------------------------------------------- #
# A disposable copy of the package, with probe entries
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def copy(tmp_path_factory) -> Path:
    """``<tmp>/app copy (A b)/src/act``: the real package, plus a probe at the top and one three packages deep. No
    ``env/`` at all."""
    root = tmp_path_factory.mktemp("entry") / "app copy (A b)"
    shutil.copytree(PACKAGE, root / "src" / "act", ignore=shutil.ignore_patterns("__pycache__"))
    probe = PROBE_HEAD + prologue_of(MAIN.read_text(encoding="utf-8")) + PROBE_TAIL
    for relative in ("src/act/_probe_entry.py", "src/act/features/tts/engines/_probe_entry.py"):
        (root / relative).write_text(probe, encoding="utf-8")
    (root / "elsewhere").mkdir()
    decoy = root / "decoy"
    (decoy / "act").mkdir(parents=True)
    # A decoy package that would announce itself by creating a file: it must never be imported.
    (decoy / "act" / "__init__.py").write_text(
        "from pathlib import Path\n(Path(__file__).resolve().parent.parent / 'DECOY-IMPORTED').write_text('x')\n",
        encoding="utf-8")
    assert not (root / "env").exists()
    return root


TOP = "src/act/_probe_entry.py"
NESTED = "src/act/features/tts/engines/_probe_entry.py"


@pytest.mark.parametrize("interpreter", sorted(INTERPRETERS))
@pytest.mark.parametrize("entry", [TOP, NESTED], ids=["top", "nested"])
def test_an_isolated_entry_imports_this_copys_act_from_any_working_directory(copy, interpreter, entry):
    """``-I -B``, as the workers start: ``act`` is this copy's, ``src/`` leads ``sys.path``, nothing but the standard
    library and ``act`` is imported, nothing is written, spawned or connected, and no folder inside the package is an
    import root. The working directory (an unrelated folder) plays no part."""
    before = snapshot(copy)
    facts = report(run(INTERPRETERS[interpreter](), "-I", "-B", copy / entry, cwd=copy / "elsewhere"))
    assert Path(facts["act_file"]).resolve() == (copy / "src" / "act" / "__init__.py").resolve()
    assert Path(facts["src"]).resolve() == (copy / "src").resolve() == Path(facts["path"][0]).resolve()
    assert facts["isolated"] == 1 and facts["no_bytecode"] == 1
    assert facts["not_stdlib"] == [] and "act" in facts["added"], facts["added"]
    assert facts["events"] == [], facts["events"]
    assert not any(facts["bare_names"].values()) and inside_package(copy, facts["path"]) == [], facts["path"]
    assert not any("decoy" in entry_.lower() or "elsewhere" in entry_.lower() for entry_ in facts["path"])
    assert snapshot(copy) == before


@pytest.mark.parametrize("isolated", [True, False], ids=["isolated", "not-isolated"])
@pytest.mark.parametrize("entry", [TOP, NESTED], ids=["top", "nested"])
def test_a_conflicting_pythonpath_and_a_decoy_act_in_the_working_directory_are_never_imported(copy, entry, isolated):
    """``PYTHONPATH`` and the working directory both offer a decoy ``act``. Under ``-I`` Python ignores both; without it
    (how the GUI entry starts) the prologue still puts this copy's ``src/`` first, so the decoy is never imported, and
    it drops the script's own folder Python put on the path, so nothing inside the package is importable by a bare
    name."""
    decoy = copy / "decoy"
    flags = ["-I", "-B"] if isolated else ["-B"]
    facts = report(run(base_python(), *flags, copy / entry, cwd=decoy, env=clean_env(PYTHONPATH=str(decoy))))
    assert Path(facts["act_file"]).resolve() == (copy / "src" / "act" / "__init__.py").resolve()
    assert Path(facts["path"][0]).resolve() == (copy / "src").resolve()
    assert not (decoy / "DECOY-IMPORTED").exists()
    assert not any(facts["bare_names"].values()) and inside_package(copy, facts["path"]) == [], facts["path"]
    if not isolated:  # the decoy is on the path, behind src/: present, never reached
        assert any(Path(entry_ or ".").resolve() == decoy.resolve() for entry_ in facts["path"][1:])


def test_the_managed_python_runs_the_entry_with_no_environment_and_no_site(copy):
    """Before ``env/.venv`` exists: the managed CPython alone, with ``-S`` (no site-packages at all) as well as ``-I -B``.
    The copy has no ``env/`` folder."""
    assert not (copy / "env").exists()
    facts = report(run(managed_python(), "-I", "-S", "-B", copy / NESTED, cwd=copy / "elsewhere"))
    assert facts["no_site"] == 1 and facts["not_stdlib"] == [] and facts["events"] == []
    assert Path(facts["act_file"]).resolve() == (copy / "src" / "act" / "__init__.py").resolve()
    assert Path(facts["executable"]).resolve() == managed_python().resolve()


#: Runs the real ``uv.py`` the way ``python <path> --help`` does (its folder leads ``sys.path``, ``__name__`` is
#: ``__main__``), then reports what stayed on the path. ``--help`` ends in argparse, before any uv call.
UV_AS_SCRIPT = '''
import json, os, runpy, sys
from importlib.util import find_spec

script = sys.argv[1]
sys.path[0] = os.path.dirname(script)
sys.argv = [script, "--help"]
try:
    runpy.run_path(script, run_name="__main__")
    status = None
except SystemExit as exc:
    status = exc.code
print()
print(json.dumps({"status": status, "path": sys.path,
                  "bare_names": {name: find_spec(name) is not None
                                 for name in ("assets", "env", "engines", "long_paths", "support")}}))
'''


@pytest.mark.parametrize("isolated", [True, False], ids=["isolated", "not-isolated"])
def test_the_uv_command_run_as_a_script_leaves_nothing_inside_the_package_on_the_path(copy, isolated):
    """v0.9.0 P04-F5: after the prologue, the developer command adds no import root. A pre-move line put
    ``src/act/runtime`` back at the head of ``sys.path``, so the runtime's modules were importable by a bare name."""
    before = snapshot(copy)
    flags = ["-I", "-B"] if isolated else ["-B"]
    result = run(base_python(), *flags, "-c", UV_AS_SCRIPT, copy / "src" / "act" / "runtime" / "env" / "uv.py",
                 cwd=copy / "elsewhere")
    assert "check-lock" in result.stdout, "the command's own help was printed"
    facts = report(result)
    assert facts["status"] == 0
    assert inside_package(copy, facts["path"]) == [], facts["path"]
    assert not any(facts["bare_names"].values()), facts["bare_names"]
    assert snapshot(copy) == before


def test_the_suite_interpreters_have_no_act_installed():
    """Nothing named ``act`` is installed for the prologue to find instead (P04-A installs ACT nowhere)."""
    for name, python in sorted(INTERPRETERS.items()):
        result = run(python(), "-I", "-B", "-c", "import importlib.util; print(importlib.util.find_spec('act'))",
                     cwd=REPO_ROOT / "files")
        assert result.returncode == 0 and result.stdout.strip() == "None", (name, result.stdout, result.stderr)


# --------------------------------------------------------------------------- #
# Refusals: never another installation
# --------------------------------------------------------------------------- #
def test_a_copy_without_its_package_marker_is_refused_and_never_redirected(tmp_path, copy):
    """``src/act/__init__.py`` missing: the entry is not inside a package, so it refuses, even with a decoy ``act`` on
    ``PYTHONPATH`` that it could otherwise have imported."""
    broken = tmp_path / "broken copy"
    shutil.copytree(copy / "src", broken / "src")
    (broken / "src" / "act" / "__init__.py").unlink()
    decoy = copy / "decoy"
    result = run(base_python(), "-B", broken / NESTED, cwd=tmp_path, env=clean_env(PYTHONPATH=str(decoy)))
    assert result.returncode == 1 and NOT_INSIDE in result.stderr, (result.returncode, result.stderr)
    assert not (decoy / "DECOY-IMPORTED").exists() and result.stdout == ""


def test_an_entry_outside_src_act_is_refused(tmp_path, copy):
    """A probe at ``scripts/``, in a ``src/`` that holds no ``act``, or in an ``act`` package that is not in a ``src``
    folder belongs to no app copy's package: refused."""
    package_elsewhere = tmp_path / "rearranged" / "lib" / "act" / "__init__.py"
    package_elsewhere.parent.mkdir(parents=True)
    package_elsewhere.write_text("", encoding="utf-8")
    for relative in ("scripts/_probe_entry.py", "src/_probe_entry.py", "lib/act/_probe_entry.py"):
        place = tmp_path / "rearranged" / relative
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(copy / TOP, place)
        result = run(base_python(), "-I", "-B", place, cwd=tmp_path)
        assert result.returncode == 1 and NOT_INSIDE in result.stderr, (relative, result.returncode, result.stderr)


def test_an_act_already_imported_from_elsewhere_is_refused(copy):
    """The prologue's last check: an ``act`` loaded before it ran (here a decoy, then the entry run in the same process)
    is not this copy's, so the entry refuses instead of carrying on with it."""
    decoy = copy / "decoy"
    marker = decoy / "DECOY-IMPORTED"
    code = ("import runpy, sys; sys.path.insert(0, sys.argv[1]); import act; "
            "runpy.run_path(sys.argv[2], run_name='__main__')")
    try:
        result = run(base_python(), "-I", "-B", "-c", code, decoy, copy / NESTED, cwd=copy / "elsewhere")
        assert result.returncode == 1 and NOT_OURS in result.stderr, (result.returncode, result.stderr)
        assert marker.exists()  # the control: the decoy really was imported first
    finally:
        marker.unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# The real entry (P04-A: not active; refuses clearly, writes nothing)
# --------------------------------------------------------------------------- #
def test_the_real_entry_refuses_clearly_as_a_script_and_as_python_m_act():
    """The real file and module entries delegate to the same GUI main and propagate its status."""
    code = """
import runpy, sys, types
entry, mode = sys.argv[1:]
stub = types.ModuleType("act.app.launcher")
stub.main = lambda: 23
sys.modules[stub.__name__] = stub
if mode == "file":
    runpy.run_path(entry, run_name="__main__")
else:
    runpy.run_module("act", run_name="__main__", alter_sys=True)
"""
    before = snapshot(SRC)
    for mode, flags, cwd in (("file", ("-I", "-B"), REPO_ROOT / "files"), ("module", ("-B",), SRC)):
        result = run(base_python(), *flags, "-c", code, MAIN, mode, cwd=cwd)
        assert result.returncode == 23 and result.stdout == result.stderr == "", (
            result.returncode, result.stdout, result.stderr)
    result = run(managed_python(), "-I", "-B", "-S", SRC / "act/runtime/bootstrap/__main__.py",
                 "--help", cwd=REPO_ROOT / "files")
    assert result.returncode == 0 and "--venv-check" in result.stdout, (result.stdout, result.stderr)
    assert snapshot(SRC) == before
