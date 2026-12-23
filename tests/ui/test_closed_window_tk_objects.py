"""A window that closes while the application runs on leaves no live Tk object to the collector (v0.9.0 P05-C).

A closed window's ``tkinter.Variable`` sits in a reference cycle (widgets hold their parents), so it is the collector
that runs its ``__del__``, on whichever thread allocates next. In a native run of the real application the variables of
closed Preferences windows were finalised by the thread starting an FFmpeg. Tkinter hands that call to the main loop and
waits for it without a bound; Cancel waits, on that very loop, for the start in progress. Landing together, neither ever
continues and the window is frozen for good.

The last section reproduces exactly that in a child process of its own, with the real dialog, the real
``JobController`` and a real main loop. Only the landing is forced (``gc.collect()`` inside the start). Its control
leaves one variable in a cycle, as the dialogs did, and must freeze: otherwise the passing cases prove nothing.
"""

from __future__ import annotations

import ast
import gc
import subprocess
import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import font as tkfont  # noqa: E402

from act.core import config  # noqa: E402
from act.core import settings as app_settings  # noqa: E402
from act.ui import preferences as preferences_ui, tk_objects  # noqa: E402
import source_probe  # noqa: E402
import tk_gate  # noqa: E402

SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


@pytest.fixture(autouse=True)
def isolated_state(tmp_path):
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    config.invalidate()
    try:
        yield
    finally:
        app_settings.use_path(None)
        config.invalidate()


@pytest.fixture
def collector_off(tk_root):
    """Nothing but the window's own closing may free anything: the collector runs once before, and not again."""
    gc.collect()
    tk_gate.finalise_tk_objects(tk)
    gc.disable()
    try:
        yield
    finally:
        gc.enable()


# --------------------------------------------------------------------------- #
# One object at a time
# --------------------------------------------------------------------------- #


def test_finishing_does_what_del_would_and_only_once(tk_root):
    variable = tk.StringVar(tk_root, value="x")
    variable.trace_add("write", lambda *_a: None)
    name, commands = variable._name, list(variable._tclCommands)
    image = tk.PhotoImage(master=tk_root, width=2, height=2)
    font = tkfont.Font(root=tk_root, family="Arial", size=9)
    image_name, font_name = image.name, font.name
    interp = tk_root.tk

    assert [tk_objects.finish(obj, interp) for obj in (variable, image, font)] == [True, True, True]

    assert not interp.getboolean(interp.call("info", "exists", name))
    assert commands and not any(interp.splitlist(interp.call("info", "commands", each)) for each in commands)
    assert image_name not in interp.splitlist(interp.call("image", "names"))
    assert font_name not in interp.splitlist(interp.call("font", "names"))
    assert [tk_objects.finish(obj, interp) for obj in (variable, image, font)] == [False, False, False]
    assert tk_objects.finish(object(), interp) is False


def test_another_interpreters_object_is_left_alone(tk_root):
    variable = tk.StringVar(tk_root, value="kept")
    assert tk_objects.finish(variable, object()) is False
    assert variable.get() == "kept"


# --------------------------------------------------------------------------- #
# The application's own windows
# --------------------------------------------------------------------------- #


def _preferences(root, tmp_path):
    return preferences_ui.PreferencesDialog(root, {}, confirm=lambda *_a: True, ask_directory=lambda: None)


def _cleanup(root, tmp_path):
    return preferences_ui.CleanupDialog(root, {}, repo_root=tmp_path, measure=False, close_application=lambda: None)


CLOSINGS = {
    "close": lambda dialog: dialog.close(),
    "window button": lambda dialog: dialog.tk.call(dialog.protocol("WM_DELETE_WINDOW")),
    "destroyed with its parent": lambda dialog: dialog.master.destroy(),
}


@pytest.mark.parametrize("closing", CLOSINGS)
@pytest.mark.parametrize("build, held", [(_preferences, 5), (_cleanup, 2)], ids=["preferences", "clear-downloaded-data"])
def test_a_closed_window_leaves_nothing_for_the_collector(tk_root, tmp_path, collector_off, build, held, closing):
    parent = tk.Toplevel(tk_root)
    parent.withdraw()
    dialog = build(parent, tmp_path)
    armed = [obj for obj in tk_gate.armed_tk_objects(tk) if isinstance(obj, tk.Variable)]
    assert len(armed) >= held, "the window holds live variables while it is open"
    names = [variable._name for variable in armed]

    CLOSINGS[closing](dialog)

    assert not dialog.winfo_exists()
    assert [obj for obj in tk_gate.armed_tk_objects(tk) if isinstance(obj, tk.Variable)] == []
    assert not any(tk_root.tk.getboolean(tk_root.tk.call("info", "exists", name)) for name in names)
    if parent.winfo_exists():
        parent.destroy()


def test_a_status_for_a_window_that_has_closed_is_dropped_not_raised(tk_root, tmp_path):
    for build in (_preferences, _cleanup):
        dialog = build(tk_root, tmp_path)
        dialog.close()
        dialog._set_status("Reset cancelled. Nothing was changed.", "info")
        assert dialog.status_kind == "info"


def test_every_window_class_that_owns_a_variable_finishes_it_when_it_goes():
    """The rule, for the next window: a ``Toplevel`` of the application that makes a Tk variable finishes it in its own
    ``destroy``, which every way of closing it reaches."""
    owners = []
    for path in source_probe.package_python_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ClassDef) or not any("Toplevel" in ast.unparse(base) for base in node.bases):
                continue
            makes = {call.func.attr for call in ast.walk(node) if isinstance(call, ast.Call)
                     and isinstance(call.func, ast.Attribute)} & {"StringVar", "BooleanVar", "IntVar", "DoubleVar"}
            if makes:
                owners.append(node.name)
                destroy = [item for item in node.body if isinstance(item, ast.FunctionDef) and item.name == "destroy"]
                assert destroy and "tk_objects.finish_all(self" in ast.unparse(destroy[0]), (path.name, node.name)
    assert owners == ["PreferencesDialog", "CleanupDialog"], owners


# --------------------------------------------------------------------------- #
# Cancel, while a collection lands in the start it waits for
# --------------------------------------------------------------------------- #

CHILD = r"""
import faulthandler, gc, sys, threading, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
case, scratch = sys.argv[2], Path(sys.argv[3])
from act.core import paths
paths.LOGS_DIR, paths.SETTINGS_FILE = scratch, scratch / "settings.json"
import tkinter as tk
from act.core.jobs import JobController
from act.ui import preferences

root = tk.Tk()
root.withdraw()
gc.collect()
gc.disable()                                   # the one collection is the worker's, inside the start
controller = JobController("run-1")
entered = threading.Event()


def start_a_child():
    with controller.starting():                # what every FFmpeg start of a run is inside
        entered.set()
        while not controller.cancel_pending:
            time.sleep(0.002)
        gc.collect()


def press_cancel():                            # on Tk's thread, as the button does
    controller.start()
    threading.Thread(target=start_a_child, daemon=True).start()
    assert entered.wait(10)
    controller.request_cancel()
    print("CANCELLED", flush=True)
    root.quit()


def close_a_window():
    if case == "control":                      # what a closed window used to leave: a live variable in a cycle
        holder = [tk.StringVar(root, value="x")]
        holder.append(holder)
    else:
        window = (preferences.PreferencesDialog(root, {}) if case == "preferences" else
                  preferences.CleanupDialog(root, {}, repo_root=scratch, measure=False))
        root.update()
        window.close()
    root.after(50, press_cancel)


faulthandler.dump_traceback_later(float(sys.argv[4]), exit=True)
root.after(10, close_a_window)
root.mainloop()
"""


@pytest.mark.parametrize("case", ["preferences", "clear-downloaded-data", "control"])
def test_cancel_returns_when_a_collection_lands_in_the_start_it_waits_for(tk_root, tmp_path, case):
    bound = 4.0 if case == "control" else 30.0
    done = subprocess.run([sys.executable, "-I", "-B", "-c", CHILD, str(SOURCE_ROOT), case, str(tmp_path), str(bound)],
                          capture_output=True, text=True, timeout=90)
    if case == "control":
        assert done.returncode != 0 and "CANCELLED" not in done.stdout, "the control must freeze"
        assert "in request_cancel" in done.stderr and "in __del__" in done.stderr, done.stderr[-2000:]
    else:
        assert (done.returncode, done.stdout.split()) == (0, ["CANCELLED"]), done.stderr[-2000:]
