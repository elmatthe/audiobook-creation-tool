"""The repository's test tree is tests/, its one pytest configuration is tests/pytest.ini, and local workspaces stay inert.

v0.9.0 P04-D moved the suite from files/tests/ to tests/ and the configuration from the repository root to
tests/pytest.ini (plan section 4: "explicit config (rootdir = tests/)"). The guards below hold that contract: exactly one
configuration, the gate naming it, every folder of tests on its import path, and the recursion exclusions intact. A bare
``pytest`` started from the repository root with no path no longer has a configuration; the commands name ``tests/``
(``GATE.md``). The history below is why the exclusions exist.

**The defect this exists to prevent.** The 2026-08-29 containment policy moved
roughly 5 GB of development evidence inside the repository, under the gitignored
``files/dev-work/``. One of those trees is a clean-room checkout carrying its own
copy of ``files/tests/``. With no pytest configuration at all, a bare ``pytest``
from the repository root recursed into it, imported those modules first, and
shadowed the real suite: **158 import-file-mismatch errors plus 6 unimportable
snapshot modules**, and 5021 of the 5083 items it did collect came from the
clean-room rather than from the project.

The verification gate never broke, because it passes ``files/tests`` as an
explicit path. That is exactly what made the breakage easy to miss, and it is why
the fix pins *both* entry points to the same tree rather than trusting the gate
alone.

``files/runtime-data/`` is excluded for the same reason and is **not** new to the
problem: its retained ``phase14/tree-phase12/`` snapshot has carried a second copy
of ``files/tests/`` since 2026-08-22, so ``pytest .`` was already broken before the
migration added a second instance of the same class.

Deliberately cheap: this reads configuration and the current tree. It does not
spawn pytest, so it cannot recurse into the very directories it is guarding.
"""

from __future__ import annotations

import configparser
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS_ROOT = REPO_ROOT / "tests"
PYTEST_INI = TESTS_ROOT / "pytest.ini"
#: Every file pytest would take as a configuration at the repository root (pytest 9.1.1 "Finding the rootdir"; a
#: pyproject.toml counts even without a pytest table). None may exist: a second configuration would decide some
#: invocations differently from tests/pytest.ini.
ROOT_CONFIG_CANDIDATES = ("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")

#: pytest's own built-in list. Re-declaring ``norecursedirs`` REPLACES it, so
#: dropping one of these silently would remove protection we never meant to touch
#: -- ``.*`` is what keeps ``.venv`` out.
PYTEST_DEFAULTS = (
    "*.egg", ".*", "_darcs", "build", "CVS", "dist", "node_modules", "venv", "{arch}",
)

#: Local-only trees that live inside the repository for containment but are not
#: project source. Both have been observed carrying a second ``files/tests/``.
LOCAL_WORKSPACES = ("dev-work", "runtime-data")


def _ini() -> configparser.RawConfigParser:
    parser = configparser.RawConfigParser()
    parser.read(PYTEST_INI, encoding="utf-8")
    return parser


def _norecursedirs() -> list[str]:
    return _ini().get("pytest", "norecursedirs").split()


def test_the_repository_declares_a_pytest_configuration():
    """Without one, pytest's rootdir heuristics decide the suite. They chose wrong. Since v0.9.0 P04-D there is exactly
    one, tests/pytest.ini, and nothing at the repository root that pytest could take for another."""
    assert PYTEST_INI.is_file(), "tests/pytest.ini is missing; pytest will recurse"
    assert _ini().has_section("pytest")
    assert [name for name in ROOT_CONFIG_CANDIDATES if (REPO_ROOT / name).exists()] == []


def test_the_default_test_tree_is_files_tests():
    """``testpaths`` is what pytest collects when started from its rootdir with no path. (The name is from files/tests/;
    since v0.9.0 P04-D the rootdir is tests/ itself, so the default tree is ``.``: all of tests/.)"""
    assert _ini().get("pytest", "testpaths").split() == ["."]


def test_the_verifier_and_a_bare_pytest_agree_on_the_tree():
    """The two entry points must not be able to drift apart.

    ``verify.py`` passes an explicit path, so it ignores ``testpaths`` entirely --
    which is precisely how the suite stayed green while ``pytest`` was broken.
    """
    import gate_locator
    verify = gate_locator.load_gate("act_verify_isolation")
    declared = Path(_ini().get("pytest", "testpaths").split()[0])
    assert verify.TESTS_DIR.resolve() == (PYTEST_INI.parent / declared).resolve()
    # v0.9.0 P04-D: the gate names this configuration on every pytest stage, so its rootdir is the developer's.
    assert verify.PYTEST_INI.resolve() == PYTEST_INI.resolve()
    assert verify._pytest_prefix()[-2:] == ["-c", str(verify.PYTEST_INI)]


@pytest.mark.parametrize("name", LOCAL_WORKSPACES)
def test_each_local_workspace_is_excluded_from_recursion(name):
    """``testpaths`` alone is not enough: ``pytest .`` supplies its own path."""
    assert name in _norecursedirs()


def test_maintainer_archives_are_excluded_from_recursion():
    assert "Archives" in _norecursedirs()


def test_the_environments_and_direct_run_scratch_are_excluded_from_recursion():
    """v0.9.0 P04-D: pytest started without a path outside tests/ collects from its working directory, so the managed
    Python and its environments (``env``, plan section 4) and direct-run scratch, where synthetic gate trees copy the
    suite (``run-temp``), are excluded by name too."""
    assert {"env", "run-temp"} <= set(_norecursedirs())


def test_every_test_folder_and_the_helpers_are_on_the_import_path():
    """v0.9.0 P04-D: a test imports a helper (``import tk_gate``) or a sibling test module (``import test_importing``) by
    its bare name, wherever it lives below tests/. ``pythonpath`` must name tests/support and exactly the folders that hold
    test modules, and every module name must be unique across them, or which file a name imports would depend on order."""
    declared = _ini().get("pytest", "pythonpath").split()
    assert declared[0] == "support" and len(declared) == len(set(declared))
    holding = {path.parent.relative_to(TESTS_ROOT).as_posix() for path in TESTS_ROOT.rglob("test_*.py")}
    assert holding and set(declared[1:]) == holding, (sorted(holding ^ set(declared[1:])))
    names = [path.name for folder in declared for path in (TESTS_ROOT / folder).glob("*.py")]
    assert len(names) > 300 and len(names) == len(set(names)), sorted({n for n in names if names.count(n) > 1})


@pytest.mark.parametrize("pattern", PYTEST_DEFAULTS)
def test_no_pytest_default_exclusion_was_dropped(pattern):
    """Re-declaring the key replaces the defaults; none may go missing."""
    assert pattern in _norecursedirs()


def test_the_patterns_are_basenames_not_paths():
    """``norecursedirs`` is fnmatch-ed against the directory *basename*.

    ``files/dev-work`` would silently match nothing, and a backslash form would
    only ever be right on one platform. Keeping every entry separator-free is
    what makes this identical on Windows, macOS and Linux.
    """
    for entry in _norecursedirs():
        assert "/" not in entry and "\\" not in entry, entry


def test_the_local_workspace_is_gitignored():
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "files/dev-work/" in text


def test_the_gate_and_map_are_trackable_and_everything_else_in_the_workspace_is_not():
    """A directory rule would make the exceptions dead: git never looks inside an excluded directory."""
    import subprocess

    def ignored(path):
        return subprocess.run(["git", "check-ignore", "--no-index", "-q", path], cwd=REPO_ROOT).returncode == 0

    for path in ("files/dev-work/verification-gate/verify.py", "files/dev-work/verification-gate/verification.json",
                 "files/dev-work/verification-gate/helpers/winproc.py", "files/dev-work/feature-map/README.md"):
        assert not ignored(path), path
    for path in ("files/dev-work/verification-gate/outputs/run/results.json", "files/dev-work/act070-remediation/x",
                 "files/dev-work/p05b-stage4c/x", "files/dev-work/local-model-worker-template.py",
                 "files/dev-work/verification-gate/helpers/__pycache__/x.pyc"):
        assert ignored(path), path
    assert "files/dev-work/verification-gate/verify.py" in subprocess.run(
        ["git", "ls-files", "--", "files/dev-work/verification-gate"], cwd=REPO_ROOT, capture_output=True, text=True).stdout


@pytest.mark.parametrize("name", LOCAL_WORKSPACES)
def test_the_hazard_is_real_where_the_workspace_exists(name):
    """Not hypothetical: prove a colliding basename is actually sitting there.

    Skipped rather than failed when the tree is absent -- both are local-only and
    a fresh clone has neither, which must not turn into a red suite.
    """
    root = REPO_ROOT / "files" / name
    if not root.is_dir():
        pytest.skip(f"files/{name}/ is local-only and not present here")
    mine = {path.name for path in TESTS_ROOT.rglob("test_*.py")}
    for stray in root.rglob("test_*.py"):
        if stray.name in mine:
            return
    pytest.skip(f"files/{name}/ currently holds no colliding test basename")
