"""Cover Image as a feature package: five modules and one direction between them (v0.9.0 P06-A).

The tool was one 4,037-line panel file. It is now ``plan`` (what a run may write and where), ``processing`` (the resize
and the batch that publishes it), ``browser_model`` (what the file browser knows and decodes), ``browser`` (the
browser's widgets) and ``panel`` (the tool's window and its process entry). The first three need no window: they import
no Tk, no ``act.ui`` and neither window module, so the part that decides and the part that writes can be run, tested
and reasoned about without a display. The two window modules decode and encode no image themselves.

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

PACKAGE = "act.features.cover_image"
FOLDER = source_probe.SRC / "act" / "features" / "cover_image"

#: Each module and the only sibling modules it may import. Nothing imports the panel; the two halves (planning and
#: processing, the browser's model and its widgets) meet only there.
SIBLINGS = {
    "plan": set(),
    "processing": {"plan"},
    "browser_model": set(),
    "browser": {"browser_model"},
    "panel": {"browser", "plan", "processing"},
}
WINDOWLESS = ("plan", "processing", "browser_model")
WINDOWED = ("browser", "panel")

#: What a windowless module may not import: Tk, the application's window layer and shell, and the tool's own window
#: modules. A dotted name matches itself and anything below it.
WINDOW_CODE = ("tkinter", "_tkinter", "act.ui", "act.app", f"{PACKAGE}.browser", f"{PACKAGE}.panel")
WINDOW_NAMES = {"tk", "ttk", "tkfont", "messagebox", "filedialog", "PhotoImage", "StringVar", "BooleanVar", "IntVar"}
#: What a window module leaves to the windowless ones: reading and writing image data.
IMAGE_CODE = ("PIL", "pillow_heif", "act.media.image_capabilities")


def relative(name: str) -> str:
    return f"act/features/cover_image/{name}.py"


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


def test_the_tool_is_these_five_modules():
    """A sixth module would be outside every rule here, and outside every whole-tool guard of the topic files."""
    on_disk = {path.stem for path in FOLDER.glob("*.py")} - {"__init__"}
    assert on_disk == set(SIBLINGS)
    assert set(source_probe.COVER_MODULES) == {relative(name) for name in SIBLINGS}
    assert set(source_probe.COVER_WINDOWLESS) == {relative(name) for name in WINDOWLESS}
    assert set(WINDOWLESS) | set(WINDOWED) == set(SIBLINGS)


@pytest.mark.parametrize("name", sorted(SIBLINGS))
def test_a_module_imports_exactly_its_allowed_siblings(name):
    tree = source_probe.module(relative(name))
    siblings = {dotted[len(PACKAGE) + 1:] for dotted in imports_of(tree) if dotted.startswith(PACKAGE + ".")}
    assert siblings == SIBLINGS[name]
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.ImportFrom) and node.level), f"{name}: a relative import hides what it reaches"
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(PACKAGE):
            # A sibling is imported as a module, never for its names: each name keeps one owner, so a test patches it
            # in one place and a stale reference fails instead of quietly reading a copy.
            assert node.module == PACKAGE and all(alias.name in SIBLINGS for alias in node.names), ast.unparse(node)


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
    assert {name: count for name, count in owners.items() if count > 1} == {}


@pytest.mark.parametrize("name", WINDOWLESS)
def test_what_decides_and_writes_needs_no_window(name):
    assert window_reach(source_probe.module(relative(name))) == set()


@pytest.mark.parametrize("name", WINDOWED)
def test_the_window_rule_sees_a_window_module(name):
    """The control: the same reading finds Tk and the window layer where they really are."""
    reach = window_reach(source_probe.module(relative(name)))
    assert {"tkinter", "act.ui.appearance", "ttk"} <= reach, reach


@pytest.mark.parametrize("addition, seen", [
    pytest.param("import tkinter", "tkinter", id="tk"),
    pytest.param("from tkinter import messagebox", "tkinter", id="tk-name"),
    pytest.param("def late():\n    import tkinter.ttk", "tkinter.ttk", id="tk-inside-a-function"),
    pytest.param("from act.ui import widgets", "act.ui.widgets", id="window-layer"),
    pytest.param("from act.features.cover_image import panel", f"{PACKAGE}.panel", id="panel"),
    pytest.param("from act.features.cover_image import browser", f"{PACKAGE}.browser", id="browser-widgets"),
    pytest.param("from act.app import launcher", "act.app.launcher", id="shell"),
    pytest.param("def picture(root):\n    return root.PhotoImage", "PhotoImage", id="tk-image"),
])
@pytest.mark.parametrize("name", WINDOWLESS)
def test_the_window_rule_fails_a_windowless_module_that_gains_one(name, addition, seen):
    source = source_probe.cover_source((relative(name),))
    assert window_reach(ast.parse(source)) == set()
    assert seen in window_reach(ast.parse(source + "\n\n" + addition + "\n"))


def test_the_browser_model_is_not_caught_by_the_rule_against_the_browser():
    """``browser_model`` begins with ``browser``: the rule matches whole dotted names, so the model may import nothing
    of the widgets while the widgets import the model."""
    assert within({f"{PACKAGE}.browser_model"}, WINDOW_CODE) == set()
    assert within({f"{PACKAGE}.browser", f"{PACKAGE}.browser.x"}, WINDOW_CODE) == {f"{PACKAGE}.browser", f"{PACKAGE}.browser.x"}


@pytest.mark.parametrize("name", WINDOWED)
def test_a_window_module_reads_and_writes_no_image_itself(name):
    assert within(imports_of(source_probe.module(relative(name))), IMAGE_CODE) == set()


def test_the_image_rule_sees_the_modules_that_do():
    assert within(imports_of(source_probe.module(relative("processing"))), IMAGE_CODE) == {"PIL", "act.media.image_capabilities"}
    assert within(imports_of(source_probe.module(relative("browser_model"))), IMAGE_CODE) == {"PIL", "act.media.image_capabilities"}
    assert within(imports_of(source_probe.module(relative("plan"))), IMAGE_CODE) == {"act.media.image_capabilities"}, (
        "planning asks what this computer can read; it opens no image")


def test_only_the_panel_is_a_process_entry():
    """The panel is still what ``python panel.py`` and the launcher start. The other four are imported, never run: they
    carry no path prologue and no ``__main__`` block."""
    assert relative("panel") in source_probe.PROCESS_ENTRIES
    for name in SIBLINGS:
        tree = source_probe.module(relative(name))
        main_blocks = [node for node in tree.body if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)]
        touches_path = "sys.path" in ast.unparse(tree)
        assert (len(main_blocks) == 1, touches_path) == ((True, True) if name == "panel" else (False, False)), name
        assert (relative(name) in source_probe.PROCESS_ENTRIES) == (name == "panel")


#: Run in a fresh interpreter: plan a name, resize one generated image into it through the whole batch body, read its
#: facts and a thumbnail as the browser's decoder does, then report every window module that got loaded on the way.
WINDOWLESS_RUN = r"""
import json, sys, threading
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from PIL import Image
from act.core import output_paths
from act.features.cover_image import browser_model, plan, processing

work = Path(sys.argv[2])
source = work / "in" / "Cover.bmp"
source.parent.mkdir(parents=True)
Image.new("RGB", (300, 200), (10, 120, 200)).save(source)
original = source.read_bytes()
run = work / "out"
run.mkdir()
size, problem = plan.target_size_problem("256")
said = []
processing.run_batch(
    {"size": size, "letterbox": True, "mode": plan.MODE_STANDARD, "files": [source],
     "planner": output_paths.DestinationPlanner(run), "source_planner": None},
    cancel_event=threading.Event(), post=said.append)
answers = []
browser_model.decode_previews([browser_model.PreviewRequest("one", source, 1, True, 64)], answers.append)
written = sorted(path.name for path in run.iterdir())
with Image.open(run / written[0]) as image:
    dimensions = list(image.size)
loaded = sorted(name for name in sys.modules
                if name.split(".")[0] in ("tkinter", "_tkinter") or name.startswith(("act.ui", "act.app"))
                or name in ("act.features.cover_image.panel", "act.features.cover_image.browser"))
print(json.dumps({
    "problem": problem, "written": written, "dimensions": dimensions, "untouched": source.read_bytes() == original,
    "kinds": [message[0] for message in said], "last": said[-1][1],
    "facts": answers[0].facts.state == browser_model.FACTS_READY, "thumbnail": bool(answers[0].image_data), "loaded": loaded,
    "planned": plan.written_name(source),
}))
"""


def test_a_run_and_a_preview_happen_with_no_window_code_loaded(tmp_path):
    """The rule above is about source. This is the same thing measured: a real resize through ``processing.run_batch``
    and a real preview through ``browser_model.decode_previews``, in an interpreter that never loads Tk, ``act.ui``,
    the browser's widgets or the panel."""
    pytest.importorskip("PIL.Image")
    child = subprocess.run([sys.executable, "-I", "-c", WINDOWLESS_RUN, str(source_probe.SRC), str(tmp_path)],
                           capture_output=True, text=True, timeout=120)
    assert child.returncode == 0, child.stderr[-2000:]
    told = json.loads(child.stdout.strip().splitlines()[-1])
    assert told["loaded"] == [], told["loaded"]
    assert told["problem"] == "" and told["planned"] == "Cover.jpg"
    assert told["written"] == ["Cover.jpg"] and told["dimensions"] == [256, 256] and told["untouched"] is True
    assert told["kinds"] == ["log", "log", "progress", "done"] and told["last"] == "\nAll done. "
    assert told["facts"] is True and told["thumbnail"] is True
