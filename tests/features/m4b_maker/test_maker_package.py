"""The M4B Maker as a feature package: six modules and one direction between them (v0.9.0 P06-C).

``workflow`` (what the Books hold), ``plan`` (what a run may write and where), ``processing`` (the engines for one Book),
``batch`` (one run and its attempts), ``preparation`` (what a Build press freezes and the worker that reserves a destination
and plans every Book) and ``panel`` (the tool's window and its process entry). The first five need no window: they import no
Tk, no ``act.ui`` and neither the panel nor the shell, so the part that decides, the part that writes and the part that
reserves can be run, tested and reasoned about without a display.

These are the package's own rules. The behaviour of every part is pinned where it always was, in the topic files beside
this one; the application-wide layer rules are ``tests/repository/test_application_source_boundary.py``.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from collections import Counter

import pytest

import source_probe

PACKAGE = "act.features.m4b_maker"
FOLDER = source_probe.SRC / "act" / "features" / "m4b_maker"

#: Each module and the only sibling modules it may import. Nothing imports the panel.
SIBLINGS = {
    "workflow": set(),
    "plan": {"workflow"},
    "processing": {"plan"},
    "batch": {"plan", "processing"},
    "preparation": {"plan", "workflow"},
    "panel": {"batch", "plan", "preparation", "workflow"},
}
WINDOWLESS = ("workflow", "plan", "processing", "batch", "preparation")
WINDOWED = ("panel",)

#: What a windowless module may not import: Tk, the application's window layer and shell, and the tool's own window module.
#: A dotted name matches itself and anything below it.
WINDOW_CODE = ("tkinter", "_tkinter", "act.ui", "act.app", f"{PACKAGE}.panel")
WINDOW_NAMES = {"tk", "ttk", "tkfont", "messagebox", "filedialog", "PhotoImage", "StringVar", "BooleanVar", "IntVar"}
#: The names a module takes from a sibling instead of the sibling itself; each was so before the package gained its
#: sixth module. ``BookPlan`` and ``RunPlan`` are the run's value types, ``TOOL_KEY`` the one key a run's folder is reserved
#: and released under.
NAMED_IMPORTS = {("processing", f"{PACKAGE}.plan", "BookPlan"),
                 ("batch", f"{PACKAGE}.plan", "BookPlan"), ("batch", f"{PACKAGE}.plan", "RunPlan"),
                 ("batch", f"{PACKAGE}.plan", "TOOL_KEY")}
#: Names two of the modules already defined for themselves before the package had a sixth module, each for its own use.
REPEATED = {"__all__", "_collapse"}


def relative(name: str) -> str:
    return f"act/features/m4b_maker/{name}.py"


def imports_of(tree: ast.AST) -> set[str]:
    """Every dotted module *tree* imports, at any depth (a function's own import counts)."""
    found: set[str] = set()
    for node in ast.walk(tree):
        found |= source_probe.imported_modules(node)
    return found


def within(imported: set[str], roots: tuple[str, ...]) -> set[str]:
    return {name for name in imported for root in roots if name == root or name.startswith(root + ".")}


def window_reach(tree: ast.AST) -> set[str]:
    """What *tree* names of the window side: the imports of :data:`WINDOW_CODE` and the bare :data:`WINDOW_NAMES`."""
    named = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    named |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    return within(imports_of(tree), WINDOW_CODE) | (named & WINDOW_NAMES)


def test_the_tool_is_these_six_modules():
    """A seventh module would be outside every rule here, and outside every whole-tool guard of the topic files."""
    on_disk = {path.stem for path in FOLDER.glob("*.py")} - {"__init__"}
    assert on_disk == set(SIBLINGS)
    assert set(WINDOWLESS) | set(WINDOWED) == set(SIBLINGS)
    assert set(source_probe.MAKER_PANEL_MODULES) == {relative(name) for name in ("panel", "preparation")}


@pytest.mark.parametrize("name", sorted(SIBLINGS))
def test_a_module_imports_exactly_its_allowed_siblings(name):
    tree = source_probe.module(relative(name))
    siblings = {dotted[len(PACKAGE) + 1:].split(".")[0] for dotted in imports_of(tree) if dotted.startswith(PACKAGE + ".")}
    assert siblings == SIBLINGS[name]
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.ImportFrom) and node.level), f"{name}: a relative import hides what it reaches"
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(PACKAGE):
            # A sibling is imported as a module, never for its names, so a test patches each name in one place.
            if node.module != PACKAGE:
                assert {(name, node.module, alias.name) for alias in node.names} <= NAMED_IMPORTS, ast.unparse(node)
            else:
                assert all(alias.name in SIBLINGS for alias in node.names), ast.unparse(node)


def test_no_name_is_defined_in_two_modules():
    owners: Counter = Counter()
    for name in SIBLINGS:
        for node in source_probe.module(relative(name)).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                owners[node.name] += 1
            elif isinstance(node, ast.Assign):
                owners.update(target.id for target in node.targets if isinstance(target, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                owners[node.target.id] += 1
    assert len(owners) > 100, "the walk found the tool's definitions"
    assert {name for name, count in owners.items() if count > 1} == REPEATED


@pytest.mark.parametrize("name", WINDOWLESS)
def test_what_decides_reserves_and_writes_needs_no_window(name):
    assert window_reach(source_probe.module(relative(name))) == set()


@pytest.mark.parametrize("name", WINDOWED)
def test_the_window_rule_sees_a_window_module(name):
    """The control: the same reading finds Tk and the window layer where they really are."""
    reach = window_reach(source_probe.module(relative(name)))
    assert {"tkinter", "act.ui.widgets", "ttk"} <= reach, reach


@pytest.mark.parametrize("addition, seen", [
    pytest.param("import tkinter", "tkinter", id="tk"),
    pytest.param("from tkinter import messagebox", "tkinter", id="tk-name"),
    pytest.param("def late():\n    import tkinter.ttk", "tkinter.ttk", id="tk-inside-a-function"),
    pytest.param("from act.ui import widgets", "act.ui.widgets", id="window-layer"),
    pytest.param("from act.features.m4b_maker import panel", f"{PACKAGE}.panel", id="panel"),
    pytest.param("from act.app import launcher", "act.app.launcher", id="shell"),
    pytest.param("def picture(root):\n    return root.PhotoImage", "PhotoImage", id="tk-image"),
])
@pytest.mark.parametrize("name", WINDOWLESS)
def test_the_window_rule_fails_a_windowless_module_that_gains_one(name, addition, seen):
    source = source_probe.maker_source((relative(name),))
    assert window_reach(ast.parse(source)) == set()
    assert seen in window_reach(ast.parse(source + "\n\n" + addition + "\n"))


def test_the_preparation_worker_is_the_only_place_something_is_reserved():
    """Only the panel starts a Build, and only through the worker this module holds: the numbered run folder and the owned
    work-area entry are made there and nowhere else in the tool (``plan`` checks a custom folder again, as it always did, and
    makes nothing). The panel decides neither."""
    reserving = {name for name in SIBLINGS
                 if any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ("reserve_run_directory", "new_folder")
                        for node in ast.walk(source_probe.module(relative(name))))}
    assert reserving == {"preparation"}


def test_only_the_panel_is_a_process_entry():
    """The panel is still what ``python panel.py`` and the launcher start. The other five are imported, never run: they
    carry no path prologue and no ``__main__`` block."""
    for name in SIBLINGS:
        tree = source_probe.module(relative(name))
        main_blocks = [node for node in tree.body if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)]
        touches_path = "sys.path" in ast.unparse(tree)
        assert (len(main_blocks) == 1, touches_path) == ((True, True) if name == "panel" else (False, False)), name
        assert (relative(name) in source_probe.PROCESS_ENTRIES) == (name == "panel")


#: Run in a fresh interpreter: import the five windowless modules and report every window module that got loaded.
WINDOWLESS_IMPORT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from act.features.m4b_maker import batch, plan, preparation, processing, workflow
loaded = sorted(name for name in sys.modules
                if name.split(".")[0] in ("tkinter", "_tkinter") or name.startswith(("act.ui", "act.app"))
                or name == "act.features.m4b_maker.panel")
print(json.dumps(loaded))
"""


def test_the_worker_side_loads_with_no_window_code():
    """The rule above is about source. This is the same thing measured, with everything those five import in turn."""
    child = subprocess.run([sys.executable, "-I", "-c", WINDOWLESS_IMPORT, str(source_probe.SRC)],
                           capture_output=True, text=True, timeout=120)
    assert child.returncode == 0, child.stderr[-2000:]
    assert json.loads(child.stdout.strip().splitlines()[-1]) == []
