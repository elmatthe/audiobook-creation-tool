"""The TTS Audiobook's panel family: five modules and one direction between them (v0.9.0 P06-F).

``plan`` (what a run is, frozen, and where each file goes), ``preparation`` (the worker side of a Start: the run folder, the
plan of every file and the voice's last look), ``dispatch`` (which engine converts one item), ``worker`` (one attempt's pool of
file workers, its reporting and its settlement) and ``panel`` (the tool's window and its process entry). The first four need no
window: they import no Tk, no ``act.ui`` and neither the panel nor the shell, so the part that decides, the part that reserves,
the part that dispatches and the part that runs can be run, tested and reasoned about without a display. None of them provisions
anything: acquiring, installing and repairing a voice engine is ``voice_install`` and the engine setup modules, never dispatch.

These are the package's own rules. The behaviour of every part is pinned where it always was, in the topic files beside this
one; the application-wide layer rules are ``tests/repository/test_application_source_boundary.py``. The rest of ``act.features.tts``
(the voices, the output names, the publication, the worker limits, the speech pipeline, the Edge routes and the engines) is
not this family: it is what the family calls.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from collections import Counter

import pytest

import source_probe

PACKAGE = "act.features.tts"
FOLDER = source_probe.SRC / "act" / "features" / "tts"

#: Each module of the family and the only family modules it may import. Nothing imports the panel.
SIBLINGS = {
    "plan": set(),
    "preparation": {"plan"},
    "dispatch": {"plan"},
    "worker": {"dispatch"},
    "panel": {"plan", "preparation", "worker"},
}
WINDOWLESS = ("plan", "preparation", "dispatch", "worker")
WINDOWED = ("panel",)
#: The top-level modules of ``act.features.tts`` that are not the family: a new one must be added here on purpose.
OTHERS = {"output_names", "pdf_extractor", "publication", "voice_install", "voices", "worker_limits"}

#: What a windowless module may not import: Tk, the application's window layer and shell, and the tool's own window module.
#: A dotted name matches itself and anything below it.
WINDOW_CODE = ("tkinter", "_tkinter", "act.ui", "act.app", f"{PACKAGE}.panel")
WINDOW_NAMES = {"tk", "ttk", "tkfont", "messagebox", "filedialog", "PhotoImage", "StringVar", "BooleanVar", "IntVar"}
#: What the family may not reach: acquiring, installing or repairing an engine, its environment or its models. Dispatch runs the
#: voice the run froze; it never makes one runnable.
PROVISIONING = ("act.runtime.setup", "act.runtime.env", "act.runtime.bootstrap", f"{PACKAGE}.voice_install",
                f"{PACKAGE}.engines.omnivoice.setup")
#: Names two of the modules define for themselves, each for its own use: none.
REPEATED: set = set()


def relative(name: str) -> str:
    return f"act/features/tts/{name}.py"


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


def test_the_panel_family_is_these_five_modules_and_nothing_else_is_unaccounted_for():
    """A sixth module would be outside every rule here, and outside every whole-tool guard of the topic files."""
    on_disk = {path.stem for path in FOLDER.glob("*.py")} - {"__init__"}
    assert on_disk == set(SIBLINGS) | OTHERS
    assert set(WINDOWLESS) | set(WINDOWED) == set(SIBLINGS)
    assert set(source_probe.TTS_PANEL_MODULES) == {relative(name) for name in ("panel", *WINDOWLESS)}


@pytest.mark.parametrize("name", sorted(SIBLINGS))
def test_a_module_imports_exactly_its_allowed_siblings(name):
    tree = source_probe.module(relative(name))
    siblings = {dotted[len(PACKAGE) + 1:].split(".")[0] for dotted in imports_of(tree)
                if dotted.startswith(PACKAGE + ".") and dotted[len(PACKAGE) + 1:].split(".")[0] in SIBLINGS}
    assert siblings == SIBLINGS[name]
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.ImportFrom) and node.level), f"{name}: a relative import hides what it reaches"
        module = node.module or "" if isinstance(node, ast.ImportFrom) else ""
        # A family module is imported as a module (``from act.features.tts import plan``), never for its names, so a test
        # patches each name in one place.
        assert not (module.startswith(PACKAGE + ".") and module[len(PACKAGE) + 1:].split(".")[0] in SIBLINGS), \
            f"{name} takes names from a family module: {ast.unparse(node)}"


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
def test_what_decides_reserves_dispatches_and_runs_needs_no_window(name):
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
    pytest.param("from act.features.tts import panel", f"{PACKAGE}.panel", id="panel"),
    pytest.param("from act.app import launcher", "act.app.launcher", id="shell"),
    pytest.param("def picture(root):\n    return root.PhotoImage", "PhotoImage", id="tk-image"),
])
@pytest.mark.parametrize("name", WINDOWLESS)
def test_the_window_rule_fails_a_windowless_module_that_gains_one(name, addition, seen):
    source = source_probe.tts_source((relative(name),))
    assert window_reach(ast.parse(source)) == set()
    assert seen in window_reach(ast.parse(source + "\n\n" + addition + "\n"))


@pytest.mark.parametrize("name", WINDOWLESS)
def test_dispatch_is_not_provisioning(name):
    """Running a frozen voice and making a voice runnable are different jobs with different consent: nothing in the family that
    runs a conversion reaches the engine setup, its environment or the bootstrap."""
    assert within(imports_of(source_probe.module(relative(name))), PROVISIONING) == set()


@pytest.mark.parametrize("addition, seen", [
    pytest.param("from act.features.tts import voice_install", f"{PACKAGE}.voice_install", id="voice-install"),
    pytest.param("from act.runtime.setup import acquire", "act.runtime.setup.acquire", id="setup"),
    pytest.param("def late():\n    import act.runtime.env.kokoro_env", "act.runtime.env.kokoro_env", id="engine-env"),
])
@pytest.mark.parametrize("name", WINDOWLESS)
def test_the_provisioning_rule_fails_a_module_that_gains_it(name, addition, seen):
    """The control: the rule sees what it is there to stop."""
    source = source_probe.tts_source((relative(name),))
    assert within(imports_of(ast.parse(source)), PROVISIONING) == set()
    assert seen in within(imports_of(ast.parse(source + "\n\n" + addition + "\n")), PROVISIONING)


def test_the_preparation_worker_is_the_only_place_a_run_folder_is_reserved():
    """Only the panel starts a run, and only through the worker this module holds: the numbered run folder is made there and
    nowhere else in the family (``plan`` makes nothing; the panel and the run only give an empty one back)."""
    reserving = {name for name in SIBLINGS
                 if any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "reserve_run_directory"
                        for node in ast.walk(source_probe.module(relative(name))))}
    assert reserving == {"preparation"}


def test_the_hand_off_is_the_shared_service_and_nobody_copies_it():
    """v0.9.0 P06-F: the panel's own copy of the offer, adopt and withdraw hand-off is gone. What the family defines is the TTS's
    own contract around the shared one: the inputs, the plan, the refusals. A class that offers, adopts and withdraws would be
    a second place for the one-lock rule (exactly one side releases a reservation) to be forgotten."""
    for name in SIBLINGS:
        classes = {node.name: {m.name for m in node.body if isinstance(m, ast.FunctionDef)}
                   for node in source_probe.module(relative(name)).body if isinstance(node, ast.ClassDef)}
        for cls, methods in classes.items():
            assert not {"offer", "adopt", "withdraw"} & methods, f"{name}.{cls} re-implements the shared hand-off"
    preparation = source_probe.module(relative("preparation"))
    prepared = [node for node in ast.walk(preparation) if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute) and node.func.attr == "prepare"]
    assert len(prepared) == 1 and ast.unparse(prepared[0].func) == "prep.prepare"
    panel = source_probe.module(relative("panel"))
    assert not any(isinstance(node, ast.ClassDef) and "Preparation" in node.name for node in panel.body)


def test_the_tool_key_is_the_plans_and_nobody_repeats_it():
    """One spelling of the key a run's folder is reserved and released under: the plan's."""
    for name in SIBLINGS:
        defined = {target.id for node in source_probe.module(relative(name)).body if isinstance(node, ast.Assign)
                   for target in node.targets if isinstance(target, ast.Name)}
        assert ("TOOL_KEY" in defined) == (name == "plan"), name


def test_the_run_publisher_and_the_queue_writer_are_the_workers():
    """Only this tool has several producer threads reporting one run, so the one authority that orders them, and the one writer
    that keeps their lines whole, are the run's own (the worker's), not the panel's and not ``act.core``'s."""
    owners = {cls: name for name in SIBLINGS for cls in ("RunPublisher", "QueueWriter", "RunContext")
              if any(isinstance(node, ast.ClassDef) and node.name == cls for node in source_probe.module(relative(name)).body)}
    assert owners == {"RunPublisher": "worker", "QueueWriter": "worker", "RunContext": "worker"}


def test_only_the_panel_is_a_process_entry():
    """The panel is still what ``python panel.py`` and the launcher start. The other four are imported, never run: they carry no
    path prologue and no ``__main__`` block."""
    for name in SIBLINGS:
        tree = source_probe.module(relative(name))
        main_blocks = [node for node in tree.body if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)]
        touches_path = "sys.path" in ast.unparse(tree)
        assert (len(main_blocks) == 1, touches_path) == ((True, True) if name == "panel" else (False, False)), name
        assert (relative(name) in source_probe.PROCESS_ENTRIES) == (name == "panel")


#: Run in a fresh interpreter: import the four windowless modules and report every window module that got loaded.
WINDOWLESS_IMPORT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from act.features.tts import dispatch, plan, preparation, worker
loaded = sorted(name for name in sys.modules
                if name.split(".")[0] in ("tkinter", "_tkinter") or name.startswith(("act.ui", "act.app"))
                or name == "act.features.tts.panel")
print(json.dumps(loaded))
"""


def test_the_worker_side_loads_with_no_window_code():
    """The rule above is about source. This is the same thing measured, with everything those four import in turn."""
    child = subprocess.run([sys.executable, "-I", "-c", WINDOWLESS_IMPORT, str(source_probe.SRC)],
                           capture_output=True, text=True, timeout=120)
    assert child.returncode == 0, child.stderr[-2000:]
    assert json.loads(child.stdout.strip().splitlines()[-1]) == []
