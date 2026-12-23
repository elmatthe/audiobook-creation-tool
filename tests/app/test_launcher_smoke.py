"""Behaviour preservation: the launcher registers all six tools and builds
every panel through the real ``LauncherApp`` with no error panels.

This is the same headless build-all used as the Phase 0 baseline of the
v0.5.0 restructure — 6/6 tools built then, and must keep building.

v0.6.0 Drop 1 Phase 2 converted the *Windows shell* (nav rail, header, content
card, status bar). The lifecycle contract below is what proves the conversion
did not cost anything: six tools in order, build-once containers, state that
survives switching, saved/fallback selection, launcher chrome on the intended
``ACT.*`` styles — and child-panel contents that inherit none of them.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402
import tk_gate  # noqa: E402

EXPECTED_TOOLS = ["tts", "m4b_converter", "mp3_tool", "m4b_maker", "cover", "m4b_metadata"]

#: Tool panels that name the shell's ``ACT.*`` styles themselves. The M4B
#: Metadata Editor was converted at v0.6.0 Drop 1 Phase 3, the MP3 Tool at the
#: focused MP3 plan's Phase 4 and the M4B Maker at v0.6.4 Phase 6; all three
#: left for the shared compact system at v0.6.6 Phases 6-8, so none remains.
CONVERTED_TOOLS: tuple[str, ...] = ()
#: Dense multi-Book panels rebuilt on the shared compact Light/Dark system
#: (v0.6.6 Phase 6 onward). Like the Family-A panels they carry no ``ACT.*``
#: style; unlike them, they are held to "every ttk widget is ``Compact.*``" here.
COMPACT_DENSE_TOOLS = ("mp3_tool", "m4b_maker", "m4b_metadata")
UNCONVERTED_TOOLS = [k for k in EXPECTED_TOOLS if k not in CONVERTED_TOOLS]

#: The Windows shell only exists on win32 — ``apply_theme`` routes on the real
#: platform, and monkeypatching ``sys.platform`` for a *whole launcher build*
#: would also lie to the six tool modules while they construct.
windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="the ACT Windows shell only builds on win32"
)


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


@pytest.fixture
def fresh_root(tk_root):
    """A root with no leftover shell, so each test builds its own launcher."""
    for child in tk_root.winfo_children():
        child.destroy()
    yield tk_root
    for child in tk_root.winfo_children():
        child.destroy()


@pytest.fixture
def fake_settings(monkeypatch):
    """In-memory ``last_tool`` storage, so no test touches settings.json."""
    import act.app.launcher as launcher

    store: dict = {}

    class _Settings:
        @staticmethod
        def get(key, default=None):
            return store.get(key, default)

        @staticmethod
        def set(key, value, **_kwargs):
            store[key] = value

    monkeypatch.setattr(launcher, "app_settings", _Settings)
    return store


@pytest.fixture
def error_recorder(monkeypatch):
    """Collects every tool that fell back to the launcher's error panel."""
    import act.app.launcher as launcher

    failures: list[str] = []
    orig = launcher.LauncherApp._show_load_error

    def record_error(self, container, spec, exc):
        failures.append(f"{spec.key}: {type(exc).__name__}: {exc}")
        orig(self, container, spec, exc)

    monkeypatch.setattr(launcher.LauncherApp, "_show_load_error", record_error)
    return failures


def _walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from _walk(child)


def _style_of(widget) -> str:
    try:
        return str(widget.cget("style"))
    except tk.TclError:  # a classic tk widget has no -style option
        return ""


def _first_entry(container):
    """The first *editable* text field: a read-only selector (the shared
    navigator's ``ttk.Combobox``, since v0.6.4 Phase 10 the first entry in the
    Metadata Editor) re-renders its own label and is not a state marker."""
    for widget in _walk(container):
        if isinstance(widget, ttk.Combobox):
            continue
        if isinstance(widget, (ttk.Entry, tk.Entry)):
            try:
                if "readonly" in widget.state():
                    continue
            except (tk.TclError, AttributeError):
                pass
            return widget
    return None


def test_all_six_tools_build_without_error_panels(tk_root, tmp_path, monkeypatch):
    import act.app.launcher as launcher
    from act.core import paths, settings

    # select_tool() persists last_tool and the launcher starts the application logger. Both must land in scratch, never
    # in the real runtime-data (closure review ACT67-CLR-004): conftest redirects the logs for the whole session, and this
    # test gives itself a settings file of its own instead of snapshotting and restoring the real one.
    real_runtime = (paths.REPO_ROOT / "files" / "runtime-data").resolve()
    assert real_runtime not in paths.LOGS_DIR.resolve().parents and paths.LOGS_DIR.resolve() != real_runtime
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "settings.json")
    settings.invalidate()

    failures: list[str] = []
    orig = launcher.LauncherApp._show_load_error

    def record_error(self, container, spec, exc):
        failures.append(f"{spec.key}: {type(exc).__name__}: {exc}")
        orig(self, container, spec, exc)

    monkeypatch.setattr(launcher.LauncherApp, "_show_load_error", record_error)

    try:
        app = launcher.LauncherApp(tk_root)
        tools = app._available_tools()
        assert [t.key for t in tools] == EXPECTED_TOOLS
        for spec in tools:
            app.select_tool(spec.key)
        tk_root.update_idletasks()
        assert failures == []
        assert len(app.containers) == len(EXPECTED_TOOLS)
    finally:
        settings.invalidate()


# ---------------------------------------------------------------------------
# Lifecycle: registry order, build-once containers, preserved state
# ---------------------------------------------------------------------------

def _navigation_map(app) -> dict:
    """The navigation control map the built shell actually fills, in its own order.

    The Finder-style macOS shell navigates through source-list rows
    (``sidebar_rows``); the Windows and classic shells navigate through nav
    buttons (``buttons``). Which one exists is a property of the shell, not
    something a test may pick — so the map is read from the built shell and the
    order assertion stays exact either way.
    """
    if app.theme["mode"] == "aqua":
        assert not app.buttons, "the Finder shell navigates by rows, not nav buttons"
        return app.sidebar_rows
    assert not hasattr(app, "sidebar_rows"), "only the Finder shell builds a source list"
    return app.buttons


def test_registry_order_is_unchanged_by_the_shell(fresh_root, fake_settings):
    """Whichever shell is built, the six tools stay in their existing order."""
    import act.app.launcher as launcher

    assert [t.key for t in launcher.TOOLS] == EXPECTED_TOOLS
    app = launcher.LauncherApp(fresh_root)
    assert [t.key for t in app._available_tools()] == EXPECTED_TOOLS
    # Every available tool got a navigation control in the same order, in
    # whichever map this shell navigates by.
    assert list(_navigation_map(app)) == EXPECTED_TOOLS
    # And each key really is a live control, not a bare dictionary entry.
    for key in EXPECTED_TOOLS:
        control = _navigation_map(app)[key]
        widget = control[0] if isinstance(control, tuple) else control
        assert widget.winfo_exists()


def test_panels_are_built_once_and_switching_does_not_rebuild(
    fresh_root, fake_settings, error_recorder
):
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    keys = [t.key for t in app._available_tools()]
    for key in keys:
        app.select_tool(key)
    fresh_root.update_idletasks()
    assert error_recorder == []

    first_pass = {key: app.containers[key] for key in keys}
    assert len(first_pass) == len(EXPECTED_TOOLS)

    # Two more full sweeps: same container objects, no new containers, and
    # still no error panel.
    for _ in range(2):
        for key in keys:
            app.select_tool(key)
    fresh_root.update_idletasks()

    assert error_recorder == []
    assert len(app.containers) == len(keys)
    for key in keys:
        assert app.containers[key] is first_pass[key], f"{key} was rebuilt"


def test_panel_state_survives_switching_away_and_back(
    fresh_root, fake_settings, error_recorder
):
    """A harmless typed value must still be there after leaving and returning."""
    import act.app.launcher as launcher

    marker = "ACT-STATE-MARKER"
    app = launcher.LauncherApp(fresh_root)
    app.select_tool("m4b_metadata")
    fresh_root.update_idletasks()
    assert error_recorder == []

    container = app.containers["m4b_metadata"]
    entry = _first_entry(container)
    assert entry is not None, "no text field found to use as a state marker"
    entry.delete(0, "end")
    entry.insert(0, marker)

    for key in ("tts", "mp3_tool", "cover", "m4b_metadata"):
        app.select_tool(key)
    fresh_root.update_idletasks()

    assert app.containers["m4b_metadata"] is container
    assert entry.get() == marker
    assert app.current_key == "m4b_metadata"


#: Three chapters of two seconds each: what the run that keeps going behind another tool must still publish.
_SWITCH_BOOK_META = (";FFMETADATA1\ntitle=Switch Book\nartist=Switch Author\n"
                     "\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=2000\ntitle=First Part\n"
                     "\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=2000\nEND=4000\ntitle=Second Part\n"
                     "\n[CHAPTER]\nTIMEBASE=1/1000\nSTART=4000\nEND=6000\ntitle=Third Part\n")


def _switch_book(folder) -> "Path":
    import subprocess

    from act.media.ffmpeg import utils as ffmpeg_utils

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "meta.txt").write_text(_SWITCH_BOOK_META, encoding="utf-8")
    book = folder / "Switch Book.m4b"
    done = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
                           "sine=frequency=440:sample_rate=44100:duration=6", "-i", str(folder / "meta.txt"),
                           "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1", "-c:a", "aac", "-b:a", "64k", str(book)],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-800:]
    return book


@pytest.fixture
def drawn_root(fresh_root):
    """The suite's root, mapped for the length of one test: the macOS shell's rail is driven by a pointer event, which Tk
    delivers only to a mapped window, and whether a tool is really showing can only be read from one."""
    fresh_root.deiconify()
    try:
        yield fresh_root
    finally:
        fresh_root.withdraw()


def press_rail(app, key: str) -> None:
    """The shell's own control for *key*, as a click runs it: the sidebar row's label and its ``<Button-1>`` binding on the
    macOS shell, the rail button's command elsewhere."""
    if key in getattr(app, "sidebar_rows", {}):
        app.sidebar_rows[key][1].event_generate("<Button-1>")
    else:
        app.buttons[key].invoke()


def test_a_converter_run_keeps_going_while_another_tool_is_shown_and_publishes_every_chapter(
        drawn_root, fake_settings, error_recorder, monkeypatch, tmp_path):
    """ACT.LAUNCHER.SWITCH-DURING-WORK (v0.9.0 D-90-1 E5, strengthened in D-90-1-R1; the journey
    ``launcher.switch-tools-during-work``): a real Converter split, started from the real shell's own panel, is held before
    its second chapter while the shell's rail control opens Cover Image. Released there, the run converts and publishes the
    second chapter and reaches the third while the Converter is hidden. The rail control then brings back the same panel,
    still running, and the run reaches SUCCEEDED with all three chapters as real MP3s. Only the file chooser, the output
    folder and the folder reveal are seams; the run, FFmpeg and publication are production's."""
    import subprocess
    import threading
    import time
    from pathlib import Path

    import act.app.launcher as launcher
    from act.features.m4b_converter import processing as m4b_processing
    from act.features.m4b_converter import panel as m4b_converter
    from act.features.m4b_converter.plan import ConversionMode
    from act.media.ffmpeg import utils as ffmpeg_utils
    from act.core import output_paths
    from act.core.jobs import JobState

    if not ffmpeg_utils.have_ffmpeg():
        pytest.skip("requires a real ffmpeg/ffprobe pair")
    book = _switch_book(tmp_path / "in")
    base = tmp_path / "Outputs"
    monkeypatch.setattr(output_paths, "resolve_output_base", lambda effective=None: base)
    monkeypatch.setattr(m4b_converter.sp, "reveal_in_file_manager", lambda target: None)
    real_convert = m4b_processing.convert_segment
    calls: list[int] = []
    holding = {2: threading.Event(), 3: threading.Event()}
    go = {2: threading.Event(), 3: threading.Event()}

    def held_before_the_later_chapters(*args, **kwargs):
        calls.append(1)
        chapter = len(calls)
        if chapter in holding:
            holding[chapter].set()
            go[chapter].wait(60)
        return real_convert(*args, **kwargs)

    monkeypatch.setattr(m4b_processing, "convert_segment", held_before_the_later_chapters)

    app = launcher.LauncherApp(drawn_root)
    drawn_root.update()
    press_rail(app, "m4b_converter")
    drawn_root.update()
    assert app.current_key == "m4b_converter"
    container = app.containers["m4b_converter"]
    panel = container.winfo_children()[0]
    panel.importer._choose_files = lambda: (str(book),)
    panel.importer.add_files()

    def pump_until(predicate, seconds, message):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            panel._pump.tick()
            drawn_root.update()
            if predicate():
                return
            time.sleep(0.01)
        assert predicate(), message

    def published() -> list:
        return sorted(path.name for path in base.rglob("*.mp3") if ".work" not in path.parts)

    def shown_progress() -> tuple:
        return float(panel.progress.bar.cget("value")), str(panel.progress.label.cget("text"))

    try:
        pump_until(lambda: panel.importer.list.listbox.size() == 1, 30, "the book was never listed")
        panel.var_mode.set(ConversionMode.SPLIT.value)
        panel.btn_convert.invoke()
        pump_until(holding[2].is_set, 60, "the run never reached its second chapter")
        assert panel.jobs.state is JobState.RUNNING

        assert panel.btn_convert.winfo_viewable(), "the Converter is showing before the switch"
        press_rail(app, "cover")
        drawn_root.update()
        assert app.current_key == "cover"
        assert app.containers["cover"].winfo_children()[0].btn_convert.winfo_viewable(), "Cover Image is really showing"
        assert container.winfo_manager() == "" and not panel.btn_convert.winfo_viewable(), "the Converter is really hidden"
        assert panel.jobs.state is JobState.RUNNING, "the run is still its own while another tool is shown"
        hidden_from = shown_progress()
        assert "02 - Second Part.mp3" not in published()

        go[2].set()
        pump_until(holding[3].is_set, 60, "the run did not move on while its tool was hidden")
        pump_until(lambda: shown_progress() != hidden_from, 30, "its progress did not move while it was hidden")
        assert app.current_key == "cover" and not panel.btn_convert.winfo_viewable(), "still hidden"
        assert published() == ["01 - First Part.mp3", "02 - Second Part.mp3"], published()
        assert panel.jobs.state is JobState.RUNNING

        press_rail(app, "m4b_converter")
        drawn_root.update()
        assert app.current_key == "m4b_converter" and panel.btn_convert.winfo_viewable(), "the Converter is showing again"
        assert app.containers["m4b_converter"] is container and container.winfo_children()[0] is panel
        assert panel.jobs.state is JobState.RUNNING, "the same run is still going on return"
    finally:
        go[2].set()
        go[3].set()
    pump_until(lambda: panel.jobs.state in (JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED,
                                            JobState.COMPLETED_WITH_FAILURES), 120, "the run never ended")
    assert panel.jobs.state is JobState.SUCCEEDED, panel.jobs.state
    assert error_recorder == []
    outputs = sorted(path for path in base.rglob("*.mp3") if ".work" not in path.parts)
    assert [path.name for path in outputs] == ["01 - First Part.mp3", "02 - Second Part.mp3", "03 - Third Part.mp3"]
    for path in outputs:
        done = subprocess.run([ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                               "stream=codec_name:format=duration", "-of", "default=noprint_wrappers=1", str(path)],
                              capture_output=True, text=True, timeout=60)
        facts = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
        assert facts.get("codec_name") == "mp3", (path.name, done.stdout)
        assert abs(float(facts.get("duration") or 0) - 2.0) < 0.15, (path.name, done.stdout)
    assert len(calls) == 3 and Path(book).is_file()


# ---------------------------------------------------------------------------
# Saved selection and safe fallback
# ---------------------------------------------------------------------------

def test_valid_saved_tool_is_restored(fresh_root, fake_settings, error_recorder):
    import act.app.launcher as launcher

    fake_settings["last_tool"] = "mp3_tool"
    app = launcher.LauncherApp(fresh_root)
    fresh_root.update_idletasks()

    assert app.current_key == "mp3_tool"
    assert error_recorder == []
    # Only the restored tool was built — the rest are still lazy.
    assert list(app.containers) == ["mp3_tool"]


def test_invalid_saved_tool_falls_back_to_the_first_available(
    fresh_root, fake_settings, error_recorder
):
    import act.app.launcher as launcher

    fake_settings["last_tool"] = "a_tool_that_never_existed"
    app = launcher.LauncherApp(fresh_root)
    fresh_root.update_idletasks()

    assert app.current_key == app._available_tools()[0].key == "tts"
    assert error_recorder == []


def test_a_tool_that_failed_to_load_is_never_called_ready(fresh_root, fake_settings, error_recorder, monkeypatch):
    """v0.7.2 Phase 6, ACT72-041: select_tool overwrote '<Tool> failed to load.' with '<Tool> — ready.', and said
    'ready' again each time the broken tool was selected."""
    import importlib

    import act.app.launcher as launcher

    real_import = importlib.import_module

    def import_module(name, *args, **kwargs):
        module = real_import(name, *args, **kwargs)
        if name == next(t.module for t in launcher.TOOLS if t.key == "cover"):
            class Broken:
                def __getattr__(self, attr):
                    if attr == "build_ui":
                        def build_ui(container):
                            raise RuntimeError("a dependency is missing")
                        return build_ui
                    return getattr(module, attr)
            return Broken()
        return module

    monkeypatch.setattr(launcher.importlib, "import_module", import_module)
    app = launcher.LauncherApp(fresh_root)
    spec = next(t for t in launcher.TOOLS if t.key == "cover")
    app.select_tool("cover")
    fresh_root.update_idletasks()
    assert [line.split(":")[0] for line in error_recorder] == ["cover"], "the error panel is shown"
    assert app.status_var.get() == f"{spec.title} failed to load."
    app.select_tool("tts")
    assert app.status_var.get().endswith("— ready."), "a tool that loaded is still ready"
    app.select_tool("cover")
    assert app.status_var.get() == f"{spec.title} failed to load.", "and the broken one says so every time"


def test_unavailable_saved_tool_falls_back_safely(
    fresh_root, fake_settings, error_recorder, monkeypatch
):
    """A saved tool whose module has gone missing must not strand the launcher."""
    import act.app.launcher as launcher

    monkeypatch.setattr(launcher.LauncherApp, "_module_exists",
                        staticmethod(lambda module: False))
    fake_settings["last_tool"] = "m4b_metadata"
    app = launcher.LauncherApp(fresh_root)
    fresh_root.update_idletasks()

    available = [t.key for t in app._available_tools()]
    assert "m4b_metadata" not in available
    assert available == EXPECTED_TOOLS[:-1]
    assert app.current_key == "tts"
    assert "m4b_metadata" not in app.buttons
    assert error_recorder == []


# ---------------------------------------------------------------------------
# Windows shell: namespaced chrome, and isolation from the child panels
# ---------------------------------------------------------------------------

@windows_only
def test_windows_shell_chrome_uses_act_styles(fresh_root, fake_settings):
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    s = app.theme["styles"]
    assert app.theme["mode"] == "windows"

    for key, button in app.buttons.items():
        assert str(button.cget("style")) == s["nav_button"], key
    assert str(app._toolbar_title.cget("style")) == s["title"]
    assert str(app._toolbar_desc.cget("style")) == s["status_label"]
    assert str(app._status_label.cget("style")) == s["status_label"]
    assert str(app._log_button.cget("style")) == s["ghost_button"]

    # Every styled widget in the shell chrome is inside the namespace, and the
    # shell actually uses it (a silently-unstyled shell would also pass "no
    # leak"). v0.6.6 Phase 3: the default tool (TTS) now draws its interior
    # with the shared compact tool-interior system, so the walk separates the
    # chrome from the hosted tool content -- which may use either namespace,
    # never a generic style name.
    content = str(app.content)
    widgets = list(_walk(fresh_root))
    chrome = [w for w in widgets if not str(w).startswith(content + ".")]
    hosted = [w for w in widgets if str(w).startswith(content + ".")]
    used = {_style_of(w) for w in chrome} - {""}
    assert used, "the Windows shell applied no styles at all"
    assert all(name.startswith("ACT.") for name in used), sorted(used)
    hosted_used = {_style_of(w) for w in hosted} - {""}
    assert all(name.startswith(("ACT.", "Compact.")) for name in hosted_used), \
        sorted(hosted_used)

    # The base theme is still the native one, so unconverted panels are safe.
    assert app.theme["base_theme"] == "vista"
    assert ttk.Style(fresh_root).theme_use() == "vista"


@windows_only
def test_windows_selected_tool_state_and_status(fresh_root, fake_settings,
                                                error_recorder):
    """Selection is the ttk ``selected`` flag, and the header/status follow."""
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    app.select_tool("m4b_maker")
    fresh_root.update_idletasks()
    assert error_recorder == []

    spec = next(t for t in launcher.TOOLS if t.key == "m4b_maker")
    assert "selected" in app.buttons["m4b_maker"].state()
    for key, button in app.buttons.items():
        if key != "m4b_maker":
            assert "selected" not in button.state(), key
        # Unlike the classic cue, no row is disabled — every one stays
        # reachable by keyboard.
        assert "disabled" not in button.state(), key

    assert app._toolbar_title.cget("text") == spec.title
    assert app._toolbar_desc.cget("text") == spec.description
    assert app.status_var.get() == f"{spec.title} — ready."

    # Switching moves the flag rather than accumulating it.
    app.select_tool("cover")
    assert "selected" not in app.buttons["m4b_maker"].state()
    assert "selected" in app.buttons["cover"].state()


@windows_only
def test_child_panels_do_not_inherit_act_styles(fresh_root, fake_settings,
                                                error_recorder):
    """No panel inherits the shell's ``ACT.*`` styles, and none opts in now.

    Phase 3 converted the M4B Metadata Editor, and later plans the MP3 Tool and
    the M4B Maker, so each once *named* ``ACT.*`` styles itself -- opting in,
    not inheriting. All three moved to the shared compact system at v0.6.6
    Phases 6-8, so all six panels now prove it by carrying not one ``ACT.*``
    style between them.
    """
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    for spec in app._available_tools():
        app.select_tool(spec.key)
    fresh_root.update_idletasks()
    assert error_recorder == [], "an error panel would be launcher-owned chrome"

    offenders = []
    counted = 0
    for key in UNCONVERTED_TOOLS:
        for widget in _walk(app.containers[key]):
            counted += 1
            style = _style_of(widget)
            if style.startswith("ACT."):
                offenders.append((key, str(widget), style))
    assert counted > 0
    assert offenders == [], f"panel contents inherited shell styles: {offenders}"
    assert UNCONVERTED_TOOLS == EXPECTED_TOOLS, "every panel is checked for ACT styles"

    # A dense panel on the compact system opted in completely: no ttk widget
    # in it was left on a generic style.
    # (the container itself is launcher-owned and stays deliberately unstyled)
    for key in COMPACT_DENSE_TOOLS:
        panel = list(_walk(app.containers[key]))[1:]
        compact = [w for w in panel if _style_of(w).startswith("Compact.")]
        assert len(compact) > 40, f"the compact {key} barely uses the shared system"
        generic = [str(w) for w in panel
                   if isinstance(w, ttk.Widget) and not _style_of(w)]
        assert generic == [], f"compact {key} left widgets on generic styles: {generic}"

    # The swap host and every tool container are deliberately unstyled, which
    # is *why* nothing inherits: there is nothing to inherit from.
    assert str(app.content.cget("style")) == ""
    for key, container in app.containers.items():
        assert str(container.cget("style")) == "", key

    # And the generic styles the panels render with are still the native ones.
    style = ttk.Style(fresh_root)
    assert style.lookup("TButton", "background") == "SystemButtonFace"
    assert style.lookup("TFrame", "background") == "SystemButtonFace"
    assert style.lookup(app.theme["styles"]["sidebar"], "background") \
        == app.theme["colors"]["sidebar"]


@windows_only
def test_narrowed_nav_rail_still_fits_every_tool_name(fresh_root, fake_settings):
    """The approved 232 -> 180 rail must give width back without cramping.

    Phase 2 measured the 232px rail costing the tool panels 110px of content
    width, which clipped a primary action at the 920x600 minimum. Narrowing it
    only helps if every tool name still fits, so both halves are asserted here.
    """
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    m = app.theme["metrics"]
    assert m["sidebar_width"] == 180, "the approved rail width regressed"

    rail = next(w for w in _walk(fresh_root)
                if _style_of(w) == app.theme["styles"]["sidebar"])
    assert int(rail.cget("width")) == m["sidebar_width"]

    # Every row must fit inside the rail's interior at its natural size. The
    # slack left over is the headroom for 125% display scaling.
    interior = m["sidebar_width"] - 2 * m["sidebar_pad"]
    widest = max(b.winfo_reqwidth() for b in app.buttons.values())
    assert widest <= interior, (
        f"a nav row needs {widest}px but the rail interior is {interior}px"
    )
    assert len(app.buttons) == len(EXPECTED_TOOLS)


# --------------------------------------------------------------------------- #
# Corrective checkpoint after B1 (a startup notice in the status bar), retired in v0.9.0 P02-A
# --------------------------------------------------------------------------- #
NOTICE = "Old folder X is no longer used (it still holds 3 Python file(s)). Delete it by hand if you like."


def toplevels(root):
    return [w for w in root.winfo_children() if w.winfo_class() == "Toplevel"]


def test_the_status_bar_opens_on_the_ordinary_ready_line_and_takes_no_handed_over_notice(fresh_root, fake_settings,
                                                                                        monkeypatch):
    """v0.9.0 P02-A retired the launch's one-line notice about a leftover pre-v0.6.7 application folder (its only
    use): the window shows its ordinary ready line, and no environment variable is read for a notice any more."""
    import act.app.launcher as launcher

    fresh_root.update()
    monkeypatch.setenv("ACT_STARTUP_NOTICE", NOTICE)
    before = len(toplevels(fresh_root))
    app = launcher.LauncherApp(fresh_root)
    fresh_root.update()
    assert app.status_var.get().lower().endswith("ready.") and "Old folder" not in app.status_var.get()
    assert len(toplevels(fresh_root)) == before
    assert not hasattr(launcher, "STARTUP_NOTICE_ENV") and not hasattr(app, "present_startup_notice")


@windows_only
def test_open_log_folder_creates_and_reveals_the_log_folder_and_nothing_else(fresh_root, fake_settings, monkeypatch, tmp_path):
    """ACT.LAUNCHER.OPEN-LOG-FOLDER had no automated check; the v0.7.2 Phase 4 inventory found it. The status bar's button reveals the
    session log folder, creating it first so the person always lands somewhere real, and reveals nothing else."""
    import act.app.launcher as launcher
    from act.core import paths

    target = tmp_path / "logs-not-yet-made"
    monkeypatch.setattr(paths, "LOGS_DIR", target)
    revealed: list = []
    monkeypatch.setattr(launcher.sp, "reveal_in_file_manager", revealed.append)
    app = launcher.LauncherApp(fresh_root)
    fresh_root.update()
    assert app._log_button.cget("text") == "Open log folder" and revealed == []
    app._log_button.invoke()
    assert revealed == [target] and target.is_dir()


# --------------------------------------------------------------------------- the launcher's own HF_HOME redirect (ACT72-056)


def test_the_launcher_keeps_the_model_cache_inside_the_project_before_any_window_exists(monkeypatch, tmp_path):
    """v0.7.2 Phase 6, ACT72-056: only bootstrap's copy of this redirect was exercised. Started directly (no bootstrap), the
    launcher must still point HF_HOME into the project tree, overriding a user-wide value, and do it before Tk exists, so no
    model import can reach ``~/.cache/huggingface``."""
    import act.app.launcher as launcher

    resources = tmp_path / "runtime-data"
    monkeypatch.setattr(launcher.paths, "RESOURCES_DIR", resources)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "user-wide-cache"))
    monkeypatch.delenv("HUGGINGFACE_HUB_CACHE", raising=False)
    monkeypatch.setattr(launcher.sp, "install_no_window_guard", lambda: None)
    # Not this test's subject, and process-wide: main() would leave its containment owner installed for every later test
    # in the process, and the next in-process close marks it closing -- after which every real FFmpeg start in that pytest
    # process is refused (found by the P1B remediation's combined focused run; per-file runs never met it).
    monkeypatch.setattr(launcher.sp, "enable_containment", lambda log=None: None)
    seen: dict = {}

    class Stop(Exception):
        pass

    def no_window():
        import os

        seen["HF_HOME"] = os.environ.get("HF_HOME")
        seen["HUGGINGFACE_HUB_CACHE"] = os.environ.get("HUGGINGFACE_HUB_CACHE")
        raise Stop

    monkeypatch.setattr(launcher.tk, "Tk", no_window)
    with pytest.raises(Stop):
        launcher.main()
    assert launcher.sp.containment_owner() is None, "no process-wide owner is left behind for the tests that follow"
    cache = resources / "models" / "huggingface"
    assert seen == {"HF_HOME": str(cache), "HUGGINGFACE_HUB_CACHE": str(cache / "hub")}
    assert cache.is_dir(), "the folder exists before anything could write to it"

    monkeypatch.setenv("HUGGINGFACE_HUB_CACHE", str(tmp_path / "chosen-hub"))
    launcher._configure_hf_cache()
    import os

    assert os.environ["HF_HOME"] == str(cache)
    assert os.environ["HUGGINGFACE_HUB_CACHE"] == str(tmp_path / "chosen-hub"), "an explicit hub cache is left as it is"


# --------------------------------------------------------------------------- an app folder it cannot write to (v0.8.2 Phase 8)
@pytest.fixture
def startup(monkeypatch):
    """``launcher.main`` up to its session log, with its process-wide steps and any window replaced: returns
    (launcher, the dialogs it showed). A test chooses what ``get_logger`` does."""
    import act.app.launcher as launcher

    monkeypatch.setattr(launcher.sp, "install_no_window_guard", lambda: None)
    monkeypatch.setattr(launcher, "_configure_hf_cache", lambda: None)
    monkeypatch.setattr(launcher, "_raise_open_file_limit", lambda: None)

    def never(*args, **kwargs):
        raise AssertionError("the app went on past a session log it could not open")

    monkeypatch.setattr(launcher.sp, "enable_containment", never)
    monkeypatch.setattr(launcher.tk, "Tk", never)
    shown: list = []
    monkeypatch.setattr(launcher, "_show_startup_error", lambda title, message: shown.append((title, message)))
    return launcher, shown


def _refusing(error):
    def get_logger():
        raise error

    return get_logger


@pytest.mark.parametrize("code", ["EACCES", "EPERM", "EROFS"])
def test_an_app_folder_that_cannot_be_written_to_is_said_plainly_never_a_traceback(startup, monkeypatch, capsys, code):
    """Phase 8, natively on both platforms: a read-only copy died with a ``PermissionError`` traceback from its session
    log -- in a Mac's Terminal, and on Windows nowhere at all (the window has no console). Now: one dialog and the same
    words on stderr, the folder named, what to do, and a failed start's status. Nothing after the log runs."""
    import errno

    launcher, shown = startup
    target = launcher.paths.LOGS_DIR / "session_2026-11-29_140357.log"
    monkeypatch.setattr(launcher.logging_setup, "get_logger",
                        _refusing(OSError(getattr(errno, code), "Permission denied", str(target))))
    assert launcher.main() == launcher.EXIT_FOLDER_NOT_WRITABLE != 0
    (title, message), = shown
    assert title == launcher.APP_TITLE
    assert f"cannot write to its own folder\n\n{launcher.paths.REPO_ROOT}\n\n" in message
    assert "Move the whole app folder to a place you can write to" in message
    assert "(The system said: Permission denied.)" in message
    err = capsys.readouterr().err
    assert message in err and "Traceback" not in err


@pytest.mark.parametrize("error", [OSError(28, "No space left on device"), RuntimeError("a startup defect")],
                         ids=["another-os-error", "not-an-os-error"])
def test_any_other_startup_failure_is_never_hidden_behind_that_message(startup, monkeypatch, error):
    """Only a refusal to write is caught: a full disk or a defect is raised as it always was."""
    launcher, shown = startup
    monkeypatch.setattr(launcher.logging_setup, "get_logger", _refusing(error))
    with pytest.raises(type(error)):
        launcher.main()
    assert shown == []


def test_without_a_display_the_message_still_reaches_stderr(startup, monkeypatch, capsys):
    import errno

    launcher, _shown = startup

    def no_display(title, message):
        raise tk.TclError("no display name and no $DISPLAY environment variable")

    monkeypatch.setattr(launcher, "_show_startup_error", no_display)
    monkeypatch.setattr(launcher.logging_setup, "get_logger", _refusing(PermissionError(errno.EACCES, "Access is denied")))
    assert launcher.main() == launcher.EXIT_FOLDER_NOT_WRITABLE
    assert "cannot write to its own folder" in capsys.readouterr().err


def test_the_advice_names_a_writable_place_for_each_platform():
    import errno

    import act.app.launcher as launcher

    error = PermissionError(errno.EACCES, "Access is denied")
    assert "for example your Desktop or Documents folder" in launcher.unwritable_folder_message(error, "darwin")
    assert r"for example C:\AudiobookTool or your Documents folder" in launcher.unwritable_folder_message(error, "win32")


@pytest.mark.parametrize("platform, parented", [("darwin", False), ("win32", True)])
def test_the_startup_dialog_is_not_parented_to_the_hidden_root_on_a_mac(monkeypatch, platform, parented):
    """v0.8.2 Phase 8 final macOS regression, found natively: on Aqua a parented alert is centred on its parent, and
    the parent here is a withdrawn, never-placed 200x200 root near the screen's left edge, so the 520-point alert hung
    off the screen and the start of every line was hidden. Without ``parent`` Tk centres it on the screen. Windows
    keeps the parent it was proved with."""
    from tkinter import messagebox

    import act.app.launcher as launcher

    class Root:
        withdrawn = destroyed = False

        def withdraw(self):
            self.withdrawn = True

        def destroy(self):
            self.destroyed = True

    root, calls = Root(), []
    monkeypatch.setattr(launcher.tk, "Tk", lambda: root)
    monkeypatch.setattr(messagebox, "showerror", lambda title, message, **options: calls.append((title, message, options)))
    monkeypatch.setattr(launcher.sys, "platform", platform)

    launcher._show_startup_error("title", "message")

    assert calls == [("title", "message", {"parent": root} if parented else {})]
    assert root.withdrawn and root.destroyed
