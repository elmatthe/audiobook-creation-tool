"""Already-built panels must show the real output base the moment it changes.

Plan 2's preference contract is that the shared output base is chosen once in
Preferences & Data and every tool obeys it. A panel built *before* the change
kept its build-time label, so the application showed a destination it would not
actually use until the panel was rebuilt. The run itself was always correct —
``reserve_run_directory`` re-reads the effective configuration at operation
start — but a user must not be shown a stale destination.

``act.ui.destination_hints`` keeps every panel's display current (v0.9.0 P05-F; a
registry in ``output_paths`` before): it gives a panel the variable it shows, a
successful preference change sets every live one again, and a display ends with its
panel. *Where* a run goes stays ``output_paths``' one pure answer. No panel duplicates
the resolution rules, no panel is rebuilt, and nothing about reservation changes.
"""

from __future__ import annotations

import ast
import gc
import importlib
import re
import sys
import weakref
from pathlib import Path
from tkinter import ttk

import pytest

tk = pytest.importorskip("tkinter")

from act.core import config, output_paths
from act.ui import destination_hints, preferences as preferences_ui  # noqa: E402
from act.core import settings as app_settings  # noqa: E402
import tk_gate  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
UNIVERSAL = REPO_ROOT / "src"

TOOL_KEYS = ("tts", "m4b_converter", "mp3_tool", "m4b_maker", "cover", "m4b_metadata")

PANEL_SOURCES = {
    "tts": UNIVERSAL / "act/features/tts/panel.py",
    "m4b_converter": UNIVERSAL / "act/features/m4b_converter/panel.py",
    "mp3_tool": UNIVERSAL / "act/features/mp3/panel.py",
    "m4b_maker": UNIVERSAL / "act/features/m4b_maker/panel.py",
    "cover": UNIVERSAL / "act/features/cover_image/panel.py",
    "m4b_metadata": UNIVERSAL / "act/features/m4b_metadata/panel.py",
}


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    config.invalidate()
    config.reset_launch_warning_guard()
    monkeypatch.setattr(destination_hints, "_displays", [])  # only this test's own displays
    try:
        yield tmp_path
    finally:
        app_settings.use_path(None)
        config.invalidate()
        config.reset_launch_warning_guard()


class _Confirm:
    def __init__(self, answer: bool):
        self.answer = answer
        self.calls: list[tuple[str, str]] = []

    def __call__(self, title, message):
        self.calls.append((title, message))
        return self.answer


def make_dialog(root, *, answer=True, chosen=None):
    return preferences_ui.PreferencesDialog(
        root, {}, confirm=_Confirm(answer), ask_directory=lambda: chosen, logger=None,
    )


def panels(root):
    """Stand in for the six built panels: one display each, owned by a frame of its own."""
    return {key: destination_hints.display(ttk.Frame(root), key) for key in TOOL_KEYS}


def expected(base: Path, key: str) -> str:
    return str(Path(base) / output_paths.tool_parent_name(key))


# --------------------------------------------------------------------------- #
# The registry itself
# --------------------------------------------------------------------------- #


def test_a_registered_display_follows_the_effective_base(tk_root, tmp_path):
    shown = panels(tk_root)
    target = tmp_path / "Ré'sumé outputs Ñ"
    target.mkdir()
    config.set_output_base(target)
    destination_hints.refresh()
    for key, var in shown.items():
        assert var.get() == expected(target, key), key


def test_refresh_reports_how_many_displays_it_updated(tk_root):
    panels(tk_root)
    assert destination_hints.refresh() == len(TOOL_KEYS)


def test_an_unregistered_variable_is_never_touched(tk_root):
    loose = tk.StringVar(master=tk_root, value="untouched")
    panels(tk_root)
    destination_hints.refresh()
    assert loose.get() == "untouched"


def test_an_unknown_tool_key_is_refused(tk_root):
    """A typo fails at build time, not by silently never refreshing."""
    with pytest.raises(output_paths.UnknownToolError):
        destination_hints.display(ttk.Frame(tk_root), "not_a_tool")
    assert destination_hints.refresh() == 0


def test_a_dead_display_is_pruned_rather_than_raising(tk_root):
    """A variable that can no longer be set (its interpreter has gone) raises; Preferences has just saved and must not hear of it."""
    doomed = destination_hints.display(ttk.Frame(tk_root), "tts")
    attempts = []

    def refused(value):
        attempts.append(value)
        raise tk.TclError('can\'t set "x": variable does not exist')

    doomed.set = refused
    survivor = destination_hints.display(ttk.Frame(tk_root), "mp3_tool")
    survivor.set("")

    assert destination_hints.refresh() == 1
    assert survivor.get() == expected(config.get_effective().output.base_directory, "mp3_tool")
    assert len(attempts) == 1
    # dropped, so it is never tried again
    assert destination_hints.refresh() == 1
    assert len(attempts) == 1


def test_a_display_ends_with_its_panel_and_is_not_kept_alive(tk_root, tmp_path):
    """The v0.9.0 P05-F defect: a Tk variable does not end with the widget that showed it, so setting a closed panel's
    went on succeeding and the registry held it for the life of the process."""
    panel, other = ttk.Frame(tk_root), ttk.Frame(tk_root)
    gone, kept = destination_hints.display(panel, "tts"), destination_hints.display(other, "mp3_tool")
    at_close, held = gone.get(), weakref.ref(gone)

    panel.destroy()
    target = tmp_path / "after the panel closed"
    target.mkdir()
    config.set_output_base(target)
    assert destination_hints.refresh() == 1
    assert gone.get() == at_close, "a closed panel is never written to"
    assert kept.get() == expected(target, "mp3_tool")

    del gone, panel
    gc.collect()
    assert held() is None, "nothing here keeps a closed panel's variable"


def test_a_display_ends_when_the_widget_around_its_panel_goes(tk_root):
    """How the launcher's window ends every panel at once; and one panel's end is not another's."""
    window = tk.Toplevel(tk_root)
    container = ttk.Frame(window)
    first, second = ttk.Frame(container), ttk.Frame(container)
    for key, owner in (("tts", first), ("cover", second), ("mp3_tool", window)):
        destination_hints.display(owner, key)
    first.destroy()
    assert destination_hints.refresh() == 2, "a toplevel hears its children's end and keeps its own display"
    container.destroy()
    assert destination_hints.refresh() == 1
    window.destroy()
    assert destination_hints.refresh() == 0


def test_two_panels_of_one_tool_each_keep_their_own_display(tk_root):
    """Each owner's registration is its own, whatever tool it names: ending one leaves the other."""
    one, two = ttk.Frame(tk_root), ttk.Frame(tk_root)
    destination_hints.display(one, "tts")
    destination_hints.display(two, "tts")
    assert destination_hints.refresh() == 2
    one.destroy()
    assert destination_hints.refresh() == 1


def test_the_registry_uses_the_shared_resolution_not_its_own(tk_root, tmp_path):
    """The refreshed text must equal destination_hint exactly."""
    shown = panels(tk_root)
    target = tmp_path / "base"
    target.mkdir()
    config.set_output_base(target)
    destination_hints.refresh()
    for key, var in shown.items():
        assert var.get() == output_paths.destination_hint(key), key


# --------------------------------------------------------------------------- #
# Through the real Preferences dialog
# --------------------------------------------------------------------------- #


def test_saving_a_custom_base_refreshes_every_existing_panel(tk_root, tmp_path):
    shown = panels(tk_root)
    before = {key: var.get() for key, var in shown.items()}
    target = tmp_path / "Ré'sumé Ñ outputs"
    target.mkdir()

    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is True

    for key, var in shown.items():
        assert var.get() == expected(target, key), key
        assert var.get() != before[key]
    dialog.destroy()


def test_resetting_preferences_refreshes_every_existing_panel(tk_root, tmp_path):
    shown = panels(tk_root)
    target = tmp_path / "temporary base"
    target.mkdir()

    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is True
    assert shown["tts"].get() == expected(target, "tts")

    assert dialog.reset_preferences() is True
    default = config.get_effective().output.base_directory
    for key, var in shown.items():
        assert var.get() == expected(default, key), key
    dialog.destroy()


def test_an_invalid_path_leaves_every_label_unchanged(tk_root):
    shown = panels(tk_root)
    before = {key: var.get() for key, var in shown.items()}

    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set("relative/not/allowed")
    assert dialog.save_output_base() is False

    assert {key: var.get() for key, var in shown.items()} == before
    dialog.destroy()


def test_an_empty_path_leaves_every_label_unchanged(tk_root):
    shown = panels(tk_root)
    before = {key: var.get() for key, var in shown.items()}
    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set("   ")
    assert dialog.save_output_base() is False
    assert {key: var.get() for key, var in shown.items()} == before
    dialog.destroy()


def test_a_cancelled_reset_leaves_every_label_unchanged(tk_root, tmp_path):
    shown = panels(tk_root)
    target = tmp_path / "kept base"
    target.mkdir()
    dialog = make_dialog(tk_root, answer=False)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is True
    after_save = {key: var.get() for key, var in shown.items()}

    assert dialog.reset_preferences() is False
    assert {key: var.get() for key, var in shown.items()} == after_save
    dialog.destroy()


def test_a_failed_settings_write_leaves_labels_at_the_prior_effective_value(
        tk_root, tmp_path, monkeypatch):
    shown = panels(tk_root)
    before = {key: var.get() for key, var in shown.items()}
    target = tmp_path / "never lands"
    target.mkdir()

    monkeypatch.setattr(config, "set_output_base", lambda value: False)
    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is False

    assert {key: var.get() for key, var in shown.items()} == before
    dialog.destroy()


def test_a_settings_write_that_raises_leaves_labels_unchanged(tk_root, tmp_path, monkeypatch):
    shown = panels(tk_root)
    before = {key: var.get() for key, var in shown.items()}
    target = tmp_path / "explodes"
    target.mkdir()

    def boom(value):
        raise OSError("disk gone")

    monkeypatch.setattr(config, "set_output_base", boom)
    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is False

    assert {key: var.get() for key, var in shown.items()} == before
    dialog.destroy()


def test_a_panel_built_after_the_change_shows_the_new_value(tk_root, tmp_path):
    target = tmp_path / "later base"
    target.mkdir()
    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is True
    dialog.destroy()

    late = panels(tk_root)
    for key, var in late.items():
        assert var.get() == expected(target, key), key


def test_the_displayed_destination_is_where_a_run_actually_lands(tk_root, tmp_path):
    shown = panels(tk_root)
    target = tmp_path / "Ré'sumé run Ñ"
    target.mkdir()

    dialog = make_dialog(tk_root)
    dialog.var_mode.set("custom")
    dialog.var_path.set(str(target))
    assert dialog.save_output_base() is True
    dialog.destroy()

    reservation = output_paths.reserve_run_directory("mp3_tool")
    assert str(reservation.tool_directory) == shown["mp3_tool"].get()
    assert reservation.run_directory.parent == reservation.tool_directory
    assert reservation.run_directory.is_dir()


def test_opening_preferences_twice_still_yields_one_dialog(tk_root):
    first = preferences_ui.open_preferences(tk_root, {}, None, logger=None)
    second = preferences_ui.open_preferences(tk_root, {}, first, logger=None)
    assert second is first
    first.destroy()


# --------------------------------------------------------------------------- #
# Structure: shared, not duplicated; no rebuild; no style churn
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("key", TOOL_KEYS)
def test_every_panel_registers_its_display(key):
    source = PANEL_SOURCES[key].read_text(encoding="utf-8")
    # The tool's key, as a name (``TOOL_KEY``) or, for the Maker, as the one definition its plan keeps (``mp.TOOL_KEY``, v0.9.0 P06-C).
    assert len(re.findall(r"self\.var_outdir = destination_hints\.display\(self, (?:\w+\.)?TOOL_KEY\)", source)) == 1, key
    assert source.count("self.var_outdir = ") == 1, "one variable, never replaced by one nothing refreshes"


@pytest.mark.parametrize("key", TOOL_KEYS)
def test_a_real_panel_follows_preferences_and_leaves_with_its_window(tk_root, tmp_path, key):
    """The panel itself, not a stand-in: built, the base saved through Preferences, then closed."""
    module = importlib.import_module("act." + PANEL_SOURCES[key].relative_to(UNIVERSAL / "act").with_suffix("").as_posix().replace("/", "."))
    holder = ttk.Frame(tk_root)
    ui = module.build_ui(holder)
    try:
        assert ui.var_outdir.get() == expected(config.get_effective().output.base_directory, key)
        target = tmp_path / "chosen while it was open"
        target.mkdir()
        dialog = make_dialog(tk_root)
        dialog.var_mode.set("custom")
        dialog.var_path.set(str(target))
        assert dialog.save_output_base() is True
        dialog.destroy()
        assert ui.var_outdir.get() == expected(target, key)
        assert list(target.iterdir()) == [], "a display promises nothing on disk"
    finally:
        ui.close()
        holder.destroy()
    assert destination_hints._displays == []


@pytest.mark.parametrize("key", TOOL_KEYS)
def test_no_panel_recomputes_the_output_base_itself(key):
    """Resolution lives in output_paths; a panel may only display it."""
    source = PANEL_SOURCES[key].read_text(encoding="utf-8")
    for forbidden in ("Audiobook-Creation-Tool-Outputs", "resolve_output_base(",
                      "-Outputs\""):
        assert forbidden not in source, (key, forbidden)


def test_preferences_refreshes_through_the_shared_helper_only():
    source = (UNIVERSAL / "act/ui/preferences.py").read_text(encoding="utf-8")
    assert "destination_hints.refresh()" in source
    assert "destination_hint(" not in source and "output_paths" not in source


def test_preferences_refreshes_on_both_success_paths_and_nowhere_else():
    """Exactly two call sites: the successful commit and the successful reset."""
    tree = ast.parse((UNIVERSAL / "act/ui/preferences.py").read_text(encoding="utf-8"))
    owners = []
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        for node in ast.walk(function):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and ast.unparse(node.func) == "destination_hints.refresh"):
                owners.append(function.name)
    assert sorted(owners) == ["_commit", "reset_preferences"]


def test_no_panel_is_destroyed_or_rebuilt_to_refresh_a_label():
    source = (UNIVERSAL / "act/ui/preferences.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    for function in ast.walk(tree):
        if not isinstance(function, ast.FunctionDef):
            continue
        if function.name not in {"_commit", "reset_preferences"}:
            continue
        for node in ast.walk(function):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {"destroy", "pack_forget", "grid_forget"}


def test_the_launcher_still_owns_panel_lifecycle():
    """The refresh must not have moved panel building into Preferences."""
    source = (UNIVERSAL / "act/ui/preferences.py").read_text(encoding="utf-8")
    assert "containers" not in source and "select_tool" not in source


@pytest.mark.parametrize("key", TOOL_KEYS)
def test_registration_added_no_styling_or_layout_change(key):
    """Registration is the one statement that makes the variable, nothing more.

    No panel names ``ACT.*`` styles: the M4B Metadata editor (Plan 1), the MP3
    Tool and the M4B Maker, once converted, left them for the shared compact
    system at v0.6.6 Phases 6-8.
    """
    source = PANEL_SOURCES[key].read_text(encoding="utf-8")
    assert source.count("destination_hints.") == 1, key
    assert "ACT." not in source, key


def test_reservation_still_re_reads_the_configuration_at_run_start():
    source = (UNIVERSAL / "act/core/output_paths.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "reserve_run_directory")
    body = ast.dump(function)
    assert "get_effective" in body


def test_the_registry_creates_nothing_on_disk(tk_root, tmp_path):
    target = tmp_path / "nothing here"
    target.mkdir()
    config.set_output_base(target)
    panels(tk_root)
    destination_hints.refresh()
    assert list(target.iterdir()) == []


def test_where_a_run_goes_stays_free_of_tk_and_of_who_shows_it():
    """``output_paths`` answers; it neither keeps a display nor knows there are any (v0.9.0 P05-F)."""
    source = (UNIVERSAL / "act/core/output_paths.py").read_text(encoding="utf-8")
    assert "def destination_hint(" in source
    for gone in ("_HINT_DISPLAYS", "register_destination_hint", "refresh_destination_hints", "forget_destination_hints", "tkinter", "act.ui import"):
        assert gone not in source, gone
