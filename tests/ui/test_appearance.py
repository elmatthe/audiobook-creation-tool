"""v0.6.6 Phase 1 — shared Light/Dark appearance foundation.

Three layers of coverage, in the order this module has them:

* pure settings-persistence logic (no Tk at all) — default, round-trip,
  toggle, and the invalid-value guards;
* the two palettes, held to the same WCAG contrast bar
  ``test_ui_theme.py`` holds the launcher's shell palette to;
* the live ``ttk.Style`` registration — every control's layout, states and
  Shared surface in both appearances, isolation from every generic style
  *and* from the shell's ``ACT.*`` (both families clone the same ``clam``
  elements under different prefixes and must never collide), plus the
  state-preserving refresh path a live toggle depends on.

Every test redirects the settings layer at a temporary file, exactly as
``test_settings.py`` does, so no test can touch the maintainer's real
preferences.
"""

from __future__ import annotations

import sys

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

from act.ui import appearance  # noqa: E402
from act.core import settings as app_settings  # noqa: E402
from act.ui import theme as ui_theme  # noqa: E402
import tk_gate  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path):
    """Point the settings layer at a throwaway file for the whole test."""
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    try:
        yield
    finally:
        app_settings.use_path(None)


# --------------------------------------------------------------------------- #
# Persisted setting — pure logic, no Tk
# --------------------------------------------------------------------------- #


def test_a_fresh_settings_file_defaults_to_light():
    assert appearance.get_appearance() == "light"
    assert appearance.DEFAULT_APPEARANCE == "light"


def test_set_and_get_round_trip():
    assert appearance.set_appearance("dark") is True
    assert appearance.get_appearance() == "dark"
    assert appearance.set_appearance("light") is True
    assert appearance.get_appearance() == "light"


def test_set_rejects_an_invalid_value():
    with pytest.raises(ValueError):
        appearance.set_appearance("blue")
    # Rejected outright — not stored, not silently coerced.
    assert appearance.get_appearance() == "light"


def test_a_hand_edited_invalid_stored_value_falls_back_to_the_default():
    app_settings.set("appearance", "not-a-real-value")
    assert appearance.get_appearance() == "light"


def test_toggle_stored_appearance_flips_and_persists():
    assert appearance.get_appearance() == "light"
    first = appearance.toggle_stored_appearance()
    assert first == "dark"
    assert appearance.get_appearance() == "dark"
    second = appearance.toggle_stored_appearance()
    assert second == "light"
    assert appearance.get_appearance() == "light"


def test_failed_appearance_write_keeps_the_live_bundle_in_sync(tk_root, monkeypatch):
    style = ttk.Style(tk_root)
    before = appearance.build_bundle(style, "light", root=tk_root)
    monkeypatch.setattr(app_settings, "_write", lambda _data: False)
    seen = []
    appearance.register_listener(seen.append)
    after = appearance.toggle_appearance(style, root=tk_root)
    assert appearance.get_appearance() == "light"
    assert after["appearance"] == before["appearance"]
    assert seen == [after]


@pytest.mark.parametrize("value,native", [("light", "aqua"), ("dark", "darkaqua")])
def test_darwin_bundle_drives_native_window_appearance(monkeypatch, value, native):
    """Prove the native command seam without claiming an Aqua rendering pass."""
    calls = []

    class Window:
        tk = None

        def __init__(self):
            self.tk = self
            self.mapped = False
            self.on_map = None

        def call(self, *args):
            calls.append(args)
            if args == ("tk", "windowingsystem"):
                return "aqua"
            if args[0] == "tk::unsupported::MacWindowStyle":
                return "auto" if self.mapped else ""

        def bind(self, event, callback, add):
            assert event == "<Map>" and add == "+"
            self.on_map = callback
            return "map-id"

        def unbind(self, event, binding):
            assert event == "<Map>" and binding == "map-id"

        def winfo_toplevel(self):
            return self

        def winfo_children(self):
            return []

        def __str__(self):
            return "."

    root = Window()
    monkeypatch.setattr(appearance, "_default_font_size", lambda _root: 13)
    monkeypatch.setattr(appearance, "mac_font_family", lambda _root: "Helvetica Neue")
    # The four outlined role buttons need a real Tk (images); test_button_roles
    # covers them. Here every other Aqua style must stay native.
    monkeypatch.setattr(appearance, "_register_aqua_role_buttons", lambda *_args: None)

    class NativeStyles:
        def configure(self, *_args, **kwargs):
            assert "padding" not in kwargs and "font" not in kwargs

        def map(self, *_args, **_kwargs):
            pass

        def element_names(self):
            return ()

        def element_create(self, _name, _source, _theme, element):
            assert element == "Labelframe.border"

        def layout(self, name, _layout):
            assert name == "CompactAqua.Shared.TLabelframe"

    bundle = appearance.build_bundle(NativeStyles(), value, platform="darwin", root=root)
    assert bundle["styles"]["shared_labelframe"] == "CompactAqua.Shared.TLabelframe"
    assert ("tk::unsupported::MacWindowStyle", "appearance", ".", native) in calls
    assert root.on_map is not None, "uncreated NSWindow needs a one-time map retry"
    root.mapped = True
    root.on_map(type("Event", (), {"widget": root})())
    assert calls.count(("tk::unsupported::MacWindowStyle", "appearance", ".", native)) == 2


def test_aqua_namespace_preserves_control_layouts_and_metrics(tk_root):
    """A branch comparison proves inheritance, not real macOS rendering."""
    style = ttk.Style(tk_root)
    appearance.build_bundle(style, "dark", platform="win32", root=tk_root)
    controls = ("TButton", "TEntry", "TCombobox", "TCheckbutton", "TRadiobutton")
    before = {name: (style.layout(name), style.lookup(name, "font"),
                     style.lookup(name, "padding")) for name in controls}
    bundle = appearance.build_bundle(style, "light", platform="darwin", root=tk_root)
    for name, expected in before.items():
        native_name = "CompactAqua." + name
        assert (style.layout(native_name), style.lookup(native_name, "font"),
                style.lookup(native_name, "padding")) == expected
        assert (style.layout(name), style.lookup(name, "font"),
                style.lookup(name, "padding")) == expected
    shared = bundle["styles"]["shared_labelframe"]
    assert style.lookup(shared, "background") == bundle["colors"]["shared_bg"]
    assert style.lookup(shared, "bordercolor") == bundle["colors"]["shared_border"]


def test_native_refresh_reaches_nested_dialogs_once(tk_root, monkeypatch):
    frame = ttk.Frame(tk_root)
    first = tk.Toplevel(frame)
    second = tk.Toplevel(ttk.Frame(first))
    seen = []
    monkeypatch.setattr(appearance, "apply_native_appearance",
                        lambda window, _bundle: seen.append(window))
    appearance.build_bundle(ttk.Style(tk_root), "dark", platform="darwin", root=tk_root)
    assert seen == [tk_root, first, second]


def test_the_setting_never_touches_config_toml(tmp_path):
    """The settings-key contract, asserted directly against the key name."""
    appearance.set_appearance("dark")
    assert app_settings.get("appearance") == "dark"
    assert appearance.SETTINGS_KEY == "appearance"


# --------------------------------------------------------------------------- #
# Palettes — structure and the same WCAG bar the shell's palette holds to
# --------------------------------------------------------------------------- #


def _luminance(hex_color: str) -> float:
    def channel(v: int) -> float:
        s = v / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def _contrast(fg: str, bg: str) -> float:
    a, b = _luminance(fg), _luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("colors,expected_dark", [
    (appearance.LIGHT_COLORS, False),
    (appearance.DARK_COLORS, True),
])
def test_palette_keys_and_shape(colors, expected_dark):
    assert set(appearance.LIGHT_COLORS) == set(appearance.DARK_COLORS)
    assert colors["is_dark"] is expected_dark
    for name, value in colors.items():
        if name == "is_dark":
            continue
        assert isinstance(value, str) and value.startswith("#") \
            and len(value) == 7, f"{name} not '#rrggbb': {value!r}"
        int(value[1:], 16)  # parses as hex

    required_roles = {
        "window", "surface", "elevated", "muted", "sidebar", "border",
        "divider", "text", "secondary", "disabled", "accent", "accent_hover",
        "accent_pressed", "focus", "success", "warning", "danger", "field",
        "selection", "selection_text", "shared_bg", "shared_border",
        "shared_header",
    }
    assert required_roles <= set(colors)


@pytest.mark.parametrize("c", [appearance.LIGHT_COLORS, appearance.DARK_COLORS])
def test_palette_contrast_clears_the_project_bar(c):
    surfaces = [c["window"], c["surface"], c["elevated"], c["muted"],
                c["sidebar"], c["field"], c["shared_bg"]]
    for bg in surfaces:
        assert _contrast(c["text"], bg) >= 7.0, f"primary text on {bg}"
        assert _contrast(c["secondary"], bg) >= 4.5, f"secondary text on {bg}"
        assert _contrast(c["disabled"], bg) >= 3.0, f"disabled text on {bg}"
        assert _contrast(c["focus"], bg) >= 3.0, f"focus ring on {bg}"

    for role in ("accent", "success", "warning", "danger"):
        assert _contrast(c[role], c["surface"]) >= 4.5, role
    assert _contrast(c["inverse"], c["accent"]) >= 4.5
    assert _contrast(c["selection_text"], c["selection"]) >= 4.5
    assert _contrast(c["shared_header"], c["shared_bg"]) >= 4.5
    assert c["shared_bg"] != c["surface"]
    assert c["shared_border"] != c["border"]


def test_light_and_dark_are_actually_different_palettes():
    assert appearance.LIGHT_COLORS["window"] != appearance.DARK_COLORS["window"]
    assert appearance.LIGHT_COLORS["text"] != appearance.DARK_COLORS["text"]


# --------------------------------------------------------------------------- #
# Live ttk registration — isolation and the refresh path
# --------------------------------------------------------------------------- #

#: Generic styles that must never be created, reconfigured or re-laid-out —
#: the same discipline the shell's ``ACT.*`` family holds itself to.
GENERIC_STYLES = (
    "TFrame", "TLabel", "TButton", "TEntry", "TCombobox", "TSpinbox",
    "TCheckbutton", "TRadiobutton", "TLabelframe", "TLabelframe.Label",
    "TNotebook", "TNotebook.Tab", "Treeview", "Treeview.Heading",
    "Horizontal.TProgressbar", "Vertical.TScrollbar", "Horizontal.TScrollbar",
    "TSeparator",
)

#: The shell's ``ACT.*`` styles. Must never be touched by this module — the two
#: families clone the same ``clam`` elements independently.
ACT_SAMPLE = (
    "ACT.Nav.TButton", "ACT.Ghost.TButton", "ACT.Window.TFrame", "ACT.Sidebar.TFrame",
    "ACT.Title.TLabel", "ACT.Status.TLabel",
)


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


def _snapshot(style: ttk.Style, names) -> dict:
    out = {}
    for name in names:
        try:
            layout = style.layout(name)
        except tk.TclError:
            layout = None
        out[name] = (
            layout, style.configure(name), style.map(name),
            style.lookup(name, "background"), style.lookup(name, "foreground"),
        )
    return out


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_build_bundle_contract(tk_root, platform):
    style = ttk.Style(tk_root)
    bundle = appearance.build_bundle(style, "light", platform=platform, root=tk_root)

    assert bundle["mode"] == "compact"
    assert bundle["appearance"] == "light"
    assert bundle["platform"] == platform
    assert bundle["colors"] and bundle["metrics"] and bundle["fonts"]

    assert bundle["styles"]
    assert bundle["ttk_active"] is True
    expected_prefix = "CompactAqua" if platform == "darwin" else appearance.STYLE_PREFIX
    assert bundle["style_prefix"] == expected_prefix
    for name in bundle["styles"].values():
        assert name.startswith(expected_prefix + "."), name


def test_registering_compact_styles_leaves_generic_styles_untouched(tk_root):
    style = ttk.Style(tk_root)
    before = _snapshot(style, GENERIC_STYLES)
    appearance.build_bundle(style, "dark", platform="win32", root=tk_root)
    after = _snapshot(style, GENERIC_STYLES)
    changed = [n for n in GENERIC_STYLES if before[n] != after[n]]
    assert not changed, f"Compact.* leaked into generic styles: {changed}"


def test_compact_and_act_coexist_without_collision(tk_root):
    """Both families clone the same clam elements under disjoint prefixes.

    Registering one after the other on the same live Style object — exactly
    what the launcher does at startup — must leave each family's own styles
    exactly as it left them.
    """
    style = ttk.Style(tk_root)
    ui_theme.apply_theme(tk_root, style, platform="win32")
    act_before = _snapshot(style, ACT_SAMPLE)
    assert all(layout and configured for layout, configured, *_rest in act_before.values()), act_before

    appearance.build_bundle(style, "dark", platform="win32", root=tk_root)

    act_after = _snapshot(style, ACT_SAMPLE)
    assert act_before == act_after, "Compact.* registration altered an ACT.* style"

    # And the reverse direction: re-applying the shell theme afterwards must
    # not touch what Compact.* just registered.
    compact_before = _snapshot(style, [f"{appearance.STYLE_PREFIX}.TButton",
                                        f"{appearance.STYLE_PREFIX}.TEntry"])
    ui_theme.apply_theme(tk_root, style, platform="win32")
    compact_after = _snapshot(style, [f"{appearance.STYLE_PREFIX}.TButton",
                                       f"{appearance.STYLE_PREFIX}.TEntry"])
    assert compact_before == compact_after, "re-applying the shell altered Compact.*"


@pytest.fixture(params=[appearance.LIGHT, appearance.DARK])
def controls(request, tk_root):
    """(style, bundle) of the catalogue every tool panel draws with, in each appearance.

    These four tests held the Windows-only ``ACT.*`` catalogue until v0.9.0 P05-F removed it; nothing had asked them of the
    catalogue that replaced it.
    """
    style = ttk.Style(tk_root)
    return style, appearance.build_bundle(style, request.param, platform="win32", root=tk_root)


def test_every_control_is_laid_out_from_the_cloned_elements(controls):
    """A style that fell back to the vista layout would silently ignore its fill."""
    style, bundle = controls
    for key, name in bundle["styles"].items():
        assert style.layout(name), f"{key} -> {name} has no layout"
    for key in ("button", "button_green", "button_red", "button_blue", "button_yellow", "primary_button", "danger_button",
                "ghost_button", "nav_button", "entry", "combobox", "spinbox", "checkbutton", "muted_checkbutton",
                "shared_checkbutton", "radiobutton", "notebook", "progressbar", "vscrollbar", "hscrollbar", "treeview",
                "labelframe", "shared_labelframe", "separator"):
        root_element = style.layout(bundle["styles"][key])[0][0]
        assert root_element.startswith("Compact.") or root_element in ("Checkbutton.padding", "Radiobutton.padding"), (
            f"{key} falls back to a native element: {root_element}")
    # Sub-styles the widgets resolve on their own.
    for name in ("Compact.TNotebook.Tab", "Compact.Treeview.Heading", "Compact.Treeview.Item", "Compact.Shared.TLabelframe.Label"):
        assert style.layout(name)


def test_every_control_defines_its_states(controls):
    """Hover, pressed, selected, disabled and focus, for what a person can act on."""
    style, bundle = controls
    c, s = bundle["colors"], bundle["styles"]

    def look(key, option, *state):
        return style.lookup(s[key], option, list(state))

    # (Not ``ghost_button``: nothing draws with it, and in Light its hover fill is the window's own colour.)
    for key in ("button", "button_green", "button_red", "button_blue", "button_yellow", "nav_button"):
        normal = look(key, "background")
        assert normal, key
        assert look(key, "background", "active") != normal, f"{key} has no hover state"
        assert look(key, "background", "pressed") != normal, f"{key} has no pressed state"
        assert look(key, "foreground", "disabled") == c["disabled"] != look(key, "foreground"), f"{key} disabled == normal"
        assert look(key, "focuscolor"), f"{key} has no focus color"
    for key in ("entry", "combobox", "spinbox"):
        assert look(key, "fieldbackground") == c["field"]
        assert look(key, "bordercolor", "focus") == c["focus"]
        assert look(key, "fieldbackground", "disabled") == c["field_disabled"]
        assert look(key, "foreground", "disabled") == c["disabled"]
    for key in ("checkbutton", "radiobutton", "muted_checkbutton", "shared_checkbutton"):
        base = look(key, "indicatorbackground")
        assert look(key, "indicatorbackground", "selected") != base, key
        assert look(key, "indicatorbackground", "disabled") != base, key
    assert look("treeview", "background", "selected") == c["selection"]
    assert style.lookup("Compact.TNotebook.Tab", "background", ["selected"]) != style.lookup("Compact.TNotebook.Tab", "background")
    assert look("vscrollbar", "background", "active") == c["scroll_thumb_hover"]


def test_the_shared_metadata_surface_has_its_own_styles(controls):
    """Its frame, labels, toggle and group are drawn on ``shared_bg`` and never borrow another family's token."""
    style, bundle = controls
    c, s = bundle["colors"], bundle["styles"]
    for key in ("shared_surface", "shared_label", "shared_secondary", "shared_checkbutton", "shared_labelframe", "shared_header"):
        assert style.lookup(s[key], "background") == c["shared_bg"], key
    assert style.lookup(s["shared_label"], "foreground") == c["text"]
    assert style.lookup(s["shared_secondary"], "foreground") == c["secondary"]
    assert style.lookup(s["shared_header"], "foreground") == c["shared_header"]
    assert style.lookup(s["shared_label"], "foreground", ["disabled"]) == c["disabled"]
    assert style.lookup(s["shared_checkbutton"], "indicatorbackground", ["selected"]) == c["accent"]
    # Distinct from a normal card, which is the entire point of the surface.
    assert style.lookup(s["card"], "background") != c["shared_bg"]
    assert style.lookup(s["shared_labelframe"], "bordercolor") == c["shared_border"] != c["border"]


def test_every_style_builds_on_a_real_widget(controls, tk_root):
    """Every registered style resolves on the widget class it is for, without raising."""
    _style, bundle = controls
    made = {"TFrame": ttk.Frame, "TLabel": ttk.Label, "TButton": ttk.Button, "TEntry": ttk.Entry, "TCombobox": ttk.Combobox,
            "TSpinbox": ttk.Spinbox, "TCheckbutton": ttk.Checkbutton, "TRadiobutton": ttk.Radiobutton, "TLabelframe": ttk.Labelframe,
            "TNotebook": ttk.Notebook, "TProgressbar": ttk.Progressbar, "TScrollbar": ttk.Scrollbar, "Treeview": ttk.Treeview,
            "TSeparator": ttk.Separator}
    host = ttk.Frame(tk_root, style=bundle["styles"]["window"])
    try:
        for key, name in bundle["styles"].items():
            options = {"orient": "horizontal" if "Horizontal" in name else "vertical"} if name.endswith("TScrollbar") else {}
            widget = made[name.rsplit(".", 1)[-1]](host, style=name, **options)
            widget.pack()
            assert str(widget.cget("style")) == name, key
        tk_root.update_idletasks()
    finally:
        host.destroy()


def test_refresh_in_place_changes_color_without_a_new_style_name(tk_root):
    """The state-preserving refresh path: same style names, new colors."""
    style = ttk.Style(tk_root)
    light = appearance.build_bundle(style, "light", platform="win32", root=tk_root)
    light_bg = style.lookup(f"{appearance.STYLE_PREFIX}.TButton", "background")

    dark = appearance.build_bundle(style, "dark", platform="win32", root=tk_root)
    dark_bg = style.lookup(f"{appearance.STYLE_PREFIX}.TButton", "background")

    assert light["styles"] == dark["styles"], "refresh must not rename any style"
    assert light_bg != dark_bg, "refreshing to Dark did not change the button color"


def test_a_widget_survives_a_refresh_with_its_state_intact(tk_root):
    """A live widget's own state must not be touched by a refresh."""
    style = ttk.Style(tk_root)
    appearance.build_bundle(style, "light", platform="win32", root=tk_root)
    entry_var = tk.StringVar(tk_root, value="untouched")
    entry = ttk.Entry(tk_root, textvariable=entry_var,
                      style=f"{appearance.STYLE_PREFIX}.TEntry")
    entry.pack()
    try:
        entry.icursor(3)
        appearance.build_bundle(style, "dark", platform="win32", root=tk_root)
        assert entry.winfo_exists()
        assert entry_var.get() == "untouched"
        assert str(entry.cget("style")) == f"{appearance.STYLE_PREFIX}.TEntry"
    finally:
        entry.destroy()


# --------------------------------------------------------------------------- #
# style_tk_widget — the classic-widget coloring primitive
# --------------------------------------------------------------------------- #


def test_style_tk_widget_is_a_no_op_without_colors():
    assert appearance.style_tk_widget(None, {}, "surface") == {}
    assert appearance.style_tk_widget(None, None, "surface") == {}


def test_style_tk_widget_rejects_an_unknown_role(tk_root):
    text = tk.Text(tk_root)
    try:
        with pytest.raises(ValueError):
            appearance.style_tk_widget(text, {"colors": appearance.LIGHT_COLORS}, "nonsense")
    finally:
        text.destroy()


def test_style_tk_widget_colors_a_classic_widget(tk_root):
    """Canvas/Listbox/Text get the tokens; unsupported options are dropped."""
    c = appearance.DARK_COLORS
    bundle = {"colors": c}
    listbox, text, canvas = tk.Listbox(tk_root), tk.Text(tk_root, height=2), tk.Canvas(tk_root)
    try:
        applied = appearance.style_tk_widget(listbox, bundle, "list")
        assert listbox.cget("background") == c["field"]
        assert listbox.cget("foreground") == c["text"]
        assert listbox.cget("selectbackground") == c["selection"]
        # Listbox has no insertion cursor: that option must be dropped, not
        # raise, so one call works for every classic widget.
        assert applied and "insertbackground" not in applied

        appearance.style_tk_widget(text, bundle, "elevated", foreground=c["secondary"])
        assert text.cget("background") == c["elevated"]
        assert text.cget("insertbackground") == c["text"]
        assert text.cget("foreground") == c["secondary"], "an override wins over the role"

        appearance.style_tk_widget(canvas, bundle, "surface", background=c["muted"], highlightthickness=1)
        assert canvas.cget("background") == c["muted"]
        assert int(canvas.cget("highlightthickness")) == 1
    finally:
        for widget in (listbox, text, canvas):
            widget.destroy()


# --------------------------------------------------------------------------- #
# Listener registry
# --------------------------------------------------------------------------- #


@pytest.fixture(autouse=True)
def _clear_listeners():
    """Every test starts and ends with an empty listener registry."""
    appearance._listeners.clear()
    yield
    appearance._listeners.clear()


def test_register_and_notify():
    seen = []
    appearance.register_listener(seen.append)
    appearance.notify_listeners({"appearance": "dark"})
    assert seen == [{"appearance": "dark"}]


def test_unregister_stops_notification():
    seen = []
    appearance.register_listener(seen.append)
    appearance.unregister_listener(seen.append)
    appearance.notify_listeners({"appearance": "dark"})
    assert seen == []


def test_registering_the_same_callback_twice_notifies_once():
    seen = []

    def callback(bundle):
        seen.append(bundle)

    appearance.register_listener(callback)
    appearance.register_listener(callback)
    appearance.notify_listeners({"x": 1})
    assert seen == [{"x": 1}]


def test_a_raising_listener_does_not_stop_the_others():
    seen = []

    def bad(_bundle):
        raise RuntimeError("boom")

    appearance.register_listener(bad)
    appearance.register_listener(seen.append)
    appearance.notify_listeners({"x": 1})  # must not raise
    assert seen == [{"x": 1}]


def test_toggle_appearance_persists_refreshes_and_notifies(tk_root):
    style = ttk.Style(tk_root)
    seen = []
    appearance.register_listener(seen.append)

    assert appearance.get_appearance() == "light"
    bundle = appearance.toggle_appearance(style, platform="win32", root=tk_root)

    assert bundle["appearance"] == "dark"
    assert appearance.get_appearance() == "dark"
    assert seen == [bundle]


def test_the_appearance_key_is_recognised_user_state_not_a_config_override():
    """Phase 1 regression, found in the Phase 2 remediation: once a person had
    toggled Light/Dark, every launch reported ``appearance`` in settings.json
    as an unrecognised configuration override. It is remembered user state,
    like ``last_tool``."""
    from act.core import config

    assert appearance.SETTINGS_KEY in config.USER_STATE_SETTINGS
    snapshot = config.load(settings_data={appearance.SETTINGS_KEY: appearance.DARK})
    assert not any(appearance.SETTINGS_KEY in str(note) for note in snapshot.diagnostics)
