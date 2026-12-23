"""The v0.6.6 shared Light/Dark appearance system: one remembered setting, one
compact cross-platform ttk style catalogue, and a state-preserving refresh path.

This is deliberately **separate** from ``act.ui.theme``. That module owns the
launcher's outer shell chrome (the dark/navy Windows design and the native
aqua Finder chrome), which the v0.6.6 Frozen UI Contract keeps "substantially
unchanged" and which does not follow the setting. This module owns the
**compact Tkinter/ttk visual system** every tool panel and app-owned dialog
draws from, under one global remembered ``"light"``/``"dark"`` setting — a
decision orthogonal to platform, unlike the shell's per-platform branching.

Persistence goes through ``act.core.settings`` under the key ``"appearance"`` —
never ``config.toml`` — exactly as the frozen contract requires. ``"light"`` is
the default for a first run or an unrecognised stored value, so a corrupted or
hand-edited setting degrades to the documented default rather than raising.

Why the styles clone ``clam`` elements
---------------------------------------
Windows' native ``vista`` base theme ignores ``-background``/``-foreground`` on
its native elements, so a palette does not stick to them. The recolorable
``clam`` elements are cloned into the live theme under ``Compact.*`` instead
(:func:`clone_elements`) — a namespace disjoint from the shell's few ``ACT.*``
styles and from every generic style name. Nothing here ever touches ``ACT.*``,
a generic ``TButton``/``TFrame``/etc., or ``style.theme_use()``. (The first
Windows-only catalogue of every control under ``ACT.*``, which this one
replaced panel by panel in v0.6.6, was removed in v0.9.0 P05-F.)

On macOS, the controls retain their native Aqua layouts and metrics. Their
window's native appearance is explicitly set to match the app preference;
otherwise native controls follow the OS while classic Tk content follows the
app, producing a mixed Light/Dark interior. Namespaced surface/label colors
and the Shared border provide the same semantic distinction as other platforms,
without installing Windows button, field or check/radio layouts on Aqua.
The one exception is the four outlined semantic button roles (v0.8.1): Aqua
cannot colour a native button's outline, so those four styles draw a small
rounded-outline image of the same size as the native button.

State-preserving refresh
-------------------------
``ttk.Style.configure`` mutates a *named style* process-wide: every widget
already built with that style name repaints the next time Tk redraws, with no
widget destroyed and no Python-level state touched. So :func:`build_bundle`
doubles as the refresh path — calling it again with a new appearance
reconfigures the same ``Compact.*`` names in place. The one thing ttk styling
cannot reach is a raw ``Toplevel``'s own ``-background`` (it is a plain Tk
window option, not a ttk style), so an app-owned dialog that sets its own
background from ``bundle["colors"]["window"]`` must re-apply that one line
itself when notified — see :func:`register_listener`.
"""

from __future__ import annotations

import struct
import sys
import tkinter as tk
import zlib
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

from act.core import settings as app_settings

#: The persisted settings key. Never written to config.toml.
SETTINGS_KEY = "appearance"

LIGHT = "light"
DARK = "dark"
_VALID = (LIGHT, DARK)

#: First-run default, per the frozen UI contract.
DEFAULT_APPEARANCE = LIGHT

#: Every ttk style this module registers begins with this prefix. Disjoint
#: from ``theme.WINDOWS_STYLE_PREFIX`` ("ACT") and from every generic name.
STYLE_PREFIX = "Compact"


# ---------------------------------------------------------------------------
# persisted setting
# ---------------------------------------------------------------------------


def get_appearance() -> str:
    """The remembered appearance, or the documented default.

    A missing key, or a value that is not exactly ``"light"``/``"dark"``
    (hand-edited settings, an older/newer build's value), falls back to the
    default rather than raising — the same forgiving contract
    ``act.core.settings`` itself documents.
    """
    value = app_settings.get(SETTINGS_KEY, DEFAULT_APPEARANCE)
    return value if value in _VALID else DEFAULT_APPEARANCE


def set_appearance(value: str) -> bool:
    """Persist *value* (``"light"`` or ``"dark"``). True when it reached disk.

    Raises ``ValueError`` for anything else — this is a programming-error
    guard, not a place to silently coerce an invalid caller-supplied value.
    """
    if value not in _VALID:
        raise ValueError(f"appearance must be one of {_VALID}, got {value!r}")
    return app_settings.set(SETTINGS_KEY, value)


def toggle_stored_appearance() -> str:
    """Flip and persist the stored setting; return the new value.

    Pure data — no ``ttk.Style``/root involved, so it is safe to unit-test
    without a display. :func:`toggle_appearance` is the Tk-aware counterpart a
    shell toggle button actually calls.
    """
    new_value = DARK if get_appearance() == LIGHT else LIGHT
    set_appearance(new_value)
    # settings.set rolls back on a failed atomic write. Render that actual
    # value as well, so a failed save cannot put the live UI ahead of storage.
    return get_appearance()


# ---------------------------------------------------------------------------
# palettes
# ---------------------------------------------------------------------------

#: Close to the current compact classic Tkinter presentation, per the frozen
#: contract's instruction for Light mode.
#: v0.6.6 Phase 2 remediation: retuned so Light reads as the classic Windows
#: presentation the TTS panel (the maintainer's visual-control reference) draws
#: natively -- a #f0f0f0 panel and sections, near-white bordered buttons and
#: white fields -- rather than white sections with darker buttons, which
#: inverted it. The accent was darkened just enough to keep its >= 4.5:1 bar
#: against the now-grey surface.
LIGHT_COLORS: dict[str, object] = {
    "window": "#f0f0f0", "sidebar": "#eeeeee", "surface": "#f0f0f0",
    "elevated": "#fdfdfd", "muted": "#e9edf3", "border": "#c9c9c9",
    "divider": "#d9d9d9",
    "text": "#1a1a1a", "secondary": "#555555", "disabled": "#6b6b6b",
    "inverse": "#ffffff",
    "accent": "#1860c0", "accent_hover": "#2f74d0", "accent_pressed": "#134f9e",
    "accent_soft": "#dce8fb", "focus": "#1860c0", "link": "#1860c0",
    "success": "#166b2e", "warning": "#744300", "danger": "#b42424",
    "danger_hover": "#c83a3a", "danger_pressed": "#931c1c",
    "field": "#ffffff", "field_disabled": "#f4f4f4", "field_border": "#adadad",
    "selection": "#1860c0", "selection_text": "#ffffff",
    "selection_inactive": "#cfe0f7",
    "scroll_trough": "#eeeeee", "scroll_thumb": "#c4c4c4",
    "scroll_thumb_hover": "#adadad",
    # Shared vs Current Book tint (Frozen UI Contract §2), ready for the
    # Family B tools this module does not itself build.
    "shared_bg": "#e7edf7", "shared_border": "#8fa9d1", "shared_header": "#2f5da8",
    # v0.8.1 outlined semantic buttons: the yellow text/border, and the two
    # NEUTRAL greys a role button shows under the pointer and while pressed.
    # The red, green and blue role colours are the danger/success/accent
    # tokens above (see the update below the palettes), so one retune moves
    # both. Every role text colour keeps >= 4.5:1 on its base, hover and
    # pressed background (pinned by test_button_roles).
    "role_yellow": "#7a5c00", "role_hover": "#e8e8e8", "role_pressed": "#e0e0e0",
    "is_dark": False,
}

#: A neutral charcoal/dark-grey palette with restrained navy/blue accents, per
#: the frozen contract: "the same UI with a dark appearance, not a second
#: design system."
DARK_COLORS: dict[str, object] = {
    "window": "#1e1f22", "sidebar": "#232427", "surface": "#26282c",
    "elevated": "#2d2f34", "muted": "#20242b", "border": "#3a3c41",
    "divider": "#33353a",
    "text": "#e7e8ea", "secondary": "#a6a9ae", "disabled": "#767a80",
    "inverse": "#101113",
    "accent": "#5b9bf7", "accent_hover": "#7bacf8", "accent_pressed": "#3f80dd",
    "accent_soft": "#233551", "focus": "#5b9bf7", "link": "#7bacf8",
    "success": "#57b975", "warning": "#d3a94a", "danger": "#e57a72",
    "danger_hover": "#ec8f88", "danger_pressed": "#c24f48",
    "field": "#1c1d20", "field_disabled": "#26282c", "field_border": "#44474d",
    "selection": "#3f6fb0", "selection_text": "#ffffff",
    "selection_inactive": "#33475f",
    "scroll_trough": "#232427", "scroll_thumb": "#42454b",
    "scroll_thumb_hover": "#54585f",
    "shared_bg": "#1c2733", "shared_border": "#3a5a80", "shared_header": "#9cc2f5",
    "role_yellow": "#e0b83a", "role_hover": "#2e3035", "role_pressed": "#1f2124",
    "is_dark": True,
}

# The semantic outline roles reuse the existing danger/success/accent colours.
for _palette in (LIGHT_COLORS, DARK_COLORS):
    _palette.update(role_red=_palette["danger"], role_green=_palette["success"],
                    role_blue=_palette["accent"])
del _palette

_PALETTES = {LIGHT: LIGHT_COLORS, DARK: DARK_COLORS}

#: Compact spacing/sizing tokens. Appearance-independent — only colors differ
#: between Light and Dark, per the frozen contract's "same geometry/hierarchy".
#:
#: v0.6.6 Phase 2 remediation: ``field_pad``/``button_pad``/``tab_pad``/
#: ``tree_row_height`` were retuned so a compact control measures the same as
#: the native control the TTS panel (the visual-control reference) draws. With
#: the body font at ``TkDefaultFont``'s size, measured on Windows ``vista``:
#: Button "Add Files" 76x25 native vs 76x25 compact (was 103x31); Entry
#: width=10 66x21 vs 68x21 (was 76x25); Combobox width=7 65x21 vs 63x21 (was
#: 71x25); Checkbutton 21 px tall either way (was 23).
METRICS: dict[str, object] = {
    "gap_xs": 2, "gap_sm": 4, "gap_md": 8, "gap_lg": 12, "gap_xl": 16,
    "card_pad": 6, "card_gap": 6, "section_gap": 8,
    "field_pad": (2, 1), "button_pad": (2, 2), "nav_pad": (8, 4),
    "tab_pad": (8, 2),
    "border_width": 1, "focus_width": 1, "scroll_width": 11,
    "progress_thickness": 8, "tree_row_height": 20,
    "row_height": 26, "row_padx": 8, "row_gap": 1,
    "content_pad": 10, "status_pad": (10, 4),
}

#: Semantic name -> registered ttk style name: the vocabulary every panel and
#: app-owned dialog asks by (``act.ui.widgets.style_name``).
_STYLES: dict[str, str] = {
    "window": f"{STYLE_PREFIX}.Window.TFrame",
    "surface": f"{STYLE_PREFIX}.TFrame",
    "card": f"{STYLE_PREFIX}.Card.TFrame",
    "elevated": f"{STYLE_PREFIX}.Elevated.TFrame",
    "muted": f"{STYLE_PREFIX}.Muted.TFrame",
    "shared_surface": f"{STYLE_PREFIX}.Shared.TFrame",
    "sidebar": f"{STYLE_PREFIX}.Sidebar.TFrame",
    "divider": f"{STYLE_PREFIX}.Divider.TFrame",
    "toolbar": f"{STYLE_PREFIX}.Toolbar.TFrame",
    "label": f"{STYLE_PREFIX}.TLabel",
    "title": f"{STYLE_PREFIX}.Title.TLabel",
    "heading": f"{STYLE_PREFIX}.Heading.TLabel",
    "subheading": f"{STYLE_PREFIX}.Subheading.TLabel",
    "section": f"{STYLE_PREFIX}.Section.TLabel",
    "secondary_label": f"{STYLE_PREFIX}.Secondary.TLabel",
    "status_label": f"{STYLE_PREFIX}.Status.TLabel",
    "link_label": f"{STYLE_PREFIX}.Link.TLabel",
    "success_label": f"{STYLE_PREFIX}.Success.TLabel",
    "warning_label": f"{STYLE_PREFIX}.Warning.TLabel",
    "danger_label": f"{STYLE_PREFIX}.Danger.TLabel",
    "muted_label": f"{STYLE_PREFIX}.Muted.TLabel",
    "shared_header": f"{STYLE_PREFIX}.SharedHeader.TLabel",
    "shared_label": f"{STYLE_PREFIX}.Shared.TLabel",
    "shared_secondary": f"{STYLE_PREFIX}.SharedSecondary.TLabel",
    "button": f"{STYLE_PREFIX}.TButton",
    # v0.8.1 outlined semantic roles (A red, B green, C yellow, D blue; E is
    # ``button``). ``primary_button`` and ``danger_button`` are the older names
    # for the green and red roles: they are the same style, never a filled one.
    "button_red": f"{STYLE_PREFIX}.Red.TButton",
    "button_green": f"{STYLE_PREFIX}.Green.TButton",
    "button_yellow": f"{STYLE_PREFIX}.Yellow.TButton",
    "button_blue": f"{STYLE_PREFIX}.Blue.TButton",
    "primary_button": f"{STYLE_PREFIX}.Green.TButton",
    "danger_button": f"{STYLE_PREFIX}.Red.TButton",
    "ghost_button": f"{STYLE_PREFIX}.Ghost.TButton",
    "nav_button": f"{STYLE_PREFIX}.Nav.TButton",
    "entry": f"{STYLE_PREFIX}.TEntry",
    "combobox": f"{STYLE_PREFIX}.TCombobox",
    "spinbox": f"{STYLE_PREFIX}.TSpinbox",
    "checkbutton": f"{STYLE_PREFIX}.TCheckbutton",
    "radiobutton": f"{STYLE_PREFIX}.TRadiobutton",
    "muted_checkbutton": f"{STYLE_PREFIX}.Muted.TCheckbutton",
    "shared_checkbutton": f"{STYLE_PREFIX}.Shared.TCheckbutton",
    "labelframe": f"{STYLE_PREFIX}.TLabelframe",
    "shared_labelframe": f"{STYLE_PREFIX}.Shared.TLabelframe",
    "notebook": f"{STYLE_PREFIX}.TNotebook",
    "progressbar": f"{STYLE_PREFIX}.Horizontal.TProgressbar",
    "vscrollbar": f"{STYLE_PREFIX}.Vertical.TScrollbar",
    "hscrollbar": f"{STYLE_PREFIX}.Horizontal.TScrollbar",
    "treeview": f"{STYLE_PREFIX}.Treeview",
    "separator": f"{STYLE_PREFIX}.TSeparator",
}

# ---------------------------------------------------------------------------
# v0.8.1 outlined semantic button roles
# ---------------------------------------------------------------------------

ROLE_RED = "red"
ROLE_GREEN = "green"
ROLE_YELLOW = "yellow"
ROLE_BLUE = "blue"
ROLE_NORMAL = "normal"

#: The owner-approved taxonomy (Roadmap Appendix A). Red = stop / discard /
#: destructive; green = start / build / save / install; yellow = pause / resume
#: / retry; blue = Book navigation and creation, repair and review tools;
#: normal = every ordinary action. Every role draws a neutral background in
#: every state: only the text and the border carry the colour.
BUTTON_ROLE_LETTERS: dict[str, str] = {
    "A": ROLE_RED, "B": ROLE_GREEN, "C": ROLE_YELLOW, "D": ROLE_BLUE,
    "E": ROLE_NORMAL,
}

#: Role -> the ``_STYLES`` key (and so the ttk style) that draws it.
BUTTON_ROLE_STYLE_KEYS: dict[str, str] = {
    ROLE_RED: "button_red", ROLE_GREEN: "button_green",
    ROLE_YELLOW: "button_yellow", ROLE_BLUE: "button_blue",
    ROLE_NORMAL: "button",
}

#: Stable action key -> role. A shared control names the action it performs and
#: never a colour, so "Cancel" is red and "Pause" yellow in every tool, and a
#: later re-assignment is made here once. The same action keeps one role in
#: every surface; the per-surface 146-control inventory is pinned against the
#: live widgets by ``test_button_roles``.
BUTTON_ACTION_ROLES: dict[str, str] = {
    # importing and the imported-file list
    "add_files": ROLE_NORMAL, "add_folder": ROLE_NORMAL,
    "import_folder": ROLE_NORMAL, "move_up": ROLE_NORMAL,
    "move_down": ROLE_NORMAL, "remove": ROLE_RED, "remove_selected": ROLE_RED,
    "clear": ROLE_RED, "clear_imports": ROLE_RED, "cancel_import": ROLE_RED,
    # the Book navigator
    "book_previous": ROLE_BLUE, "book_next": ROLE_BLUE, "book_add": ROLE_BLUE,
    "book_duplicate": ROLE_BLUE, "book_remove": ROLE_RED,
    # artwork pickers
    "artwork_choose": ROLE_NORMAL, "artwork_clear": ROLE_RED,
    # the run and its job controls
    "run": ROLE_GREEN, "save": ROLE_GREEN, "install": ROLE_GREEN,
    "pause": ROLE_YELLOW, "resume": ROLE_YELLOW, "retry": ROLE_YELLOW,
    "cancel": ROLE_RED, "clear_log": ROLE_RED,
    # ordinary utilities
    "open_output": ROLE_NORMAL, "browse": ROLE_NORMAL, "close": ROLE_NORMAL,
    "continue": ROLE_NORMAL, "details": ROLE_NORMAL, "skip": ROLE_NORMAL,
    "open_document": ROLE_NORMAL,
    # destructive tag, preference and data actions
    "clear_tags": ROLE_RED, "remove_numbering": ROLE_RED, "reset": ROLE_RED,
    "clear_data": ROLE_RED, "confirm_destructive": ROLE_RED,
    # repair, review and developer tools
    "repair": ROLE_BLUE, "review": ROLE_BLUE, "developer_tools": ROLE_BLUE,
}


def button_style_key(role_or_action: str) -> str:
    """The ``styles`` key that draws a role, a role letter or a stable action.

    Raises ``ValueError`` for an unknown name: a shared control must never fall
    back to a plain button silently, because that is exactly how a role gets lost.
    """
    role = BUTTON_ACTION_ROLES.get(role_or_action)
    if role is None:
        role = BUTTON_ROLE_LETTERS.get(role_or_action, role_or_action)
    try:
        return BUTTON_ROLE_STYLE_KEYS[role]
    except KeyError:
        raise ValueError(
            f"unknown button role or action {role_or_action!r}; expected a role "
            f"{sorted(BUTTON_ROLE_STYLE_KEYS)}, a letter "
            f"{sorted(BUTTON_ROLE_LETTERS)} or one of "
            f"{sorted(BUTTON_ACTION_ROLES)}") from None


#: Role -> the palette token holding its text/border colour.
_BUTTON_ROLE_COLOR_TOKENS = {
    ROLE_RED: "role_red", ROLE_GREEN: "role_green",
    ROLE_YELLOW: "role_yellow", ROLE_BLUE: "role_blue",
}

# A separate namespace prevents a Windows comparison/test registration from
# leaving cloned control layouts or padding behind in the native Aqua branch.
_AQUA_STYLE_PREFIX = "CompactAqua"
_AQUA_STYLES = {key: name.replace(STYLE_PREFIX + ".", _AQUA_STYLE_PREFIX + ".", 1)
                for key, name in _STYLES.items()}

#: What a recolorable flat button needs (the shell's two buttons clone these as well).
BUTTON_ELEMENTS: tuple[str, ...] = ("Button.border", "Button.focus")

#: ``clam`` elements cloned under this module's own prefix.
_CLONED_ELEMENTS: tuple[str, ...] = (
    *BUTTON_ELEMENTS, "Entry.field", "Combobox.field",
    "Combobox.downarrow", "Spinbox.field", "Spinbox.uparrow",
    "Spinbox.downarrow", "Checkbutton.indicator", "Radiobutton.indicator",
    "Notebook.client", "Notebook.tab", "Horizontal.Progressbar.trough",
    "Horizontal.Progressbar.pbar", "Vertical.Scrollbar.trough",
    "Vertical.Scrollbar.thumb", "Vertical.Scrollbar.uparrow",
    "Vertical.Scrollbar.downarrow", "Horizontal.Scrollbar.trough",
    "Horizontal.Scrollbar.thumb", "Horizontal.Scrollbar.leftarrow",
    "Horizontal.Scrollbar.rightarrow", "Treeview.field", "Treeitem.indicator",
    "Treeheading.cell", "Treeheading.border", "Labelframe.border",
    "Separator.separator",
)

_P = STYLE_PREFIX  # keeps the layout tables readable


def button_layout(prefix: str) -> list:
    """clam's button shape, with the two elements :data:`BUTTON_ELEMENTS` cloned under *prefix*."""
    return [
        (f"{prefix}.Button.border", {"sticky": "nswe", "border": "1", "children": [
            (f"{prefix}.Button.focus", {"sticky": "nswe", "children": [
                ("Button.padding", {"sticky": "nswe", "children": [
                    ("Button.label", {"sticky": "nswe"})]})]})]})]


#: Layouts for the Compact styles. The shapes are clam's; only the element
#: names are this module's own clones.
_LAYOUTS: dict[str, list] = {
    f"{_P}.TButton": button_layout(_P),
    f"{_P}.TEntry": [
        (f"{_P}.Entry.field", {"sticky": "nswe", "border": "1", "children": [
            ("Entry.padding", {"sticky": "nswe", "children": [
                ("Entry.textarea", {"sticky": "nswe"})]})]})],
    f"{_P}.TCombobox": [
        (f"{_P}.Combobox.downarrow", {"side": "right", "sticky": "ns"}),
        (f"{_P}.Combobox.field", {"sticky": "nswe", "children": [
            ("Combobox.padding", {"sticky": "nswe", "children": [
                ("Combobox.textarea", {"sticky": "nswe"})]})]})],
    f"{_P}.TSpinbox": [
        (f"{_P}.Spinbox.field", {"side": "top", "sticky": "we", "children": [
            ("null", {"side": "right", "sticky": "", "children": [
                (f"{_P}.Spinbox.uparrow", {"side": "top", "sticky": "e"}),
                (f"{_P}.Spinbox.downarrow", {"side": "bottom", "sticky": "e"})]}),
            ("Spinbox.padding", {"sticky": "nswe", "children": [
                ("Spinbox.textarea", {"sticky": "nswe"})]})]})],
    f"{_P}.TCheckbutton": [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            (f"{_P}.Checkbutton.check", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})],
    f"{_P}.TRadiobutton": [
        ("Radiobutton.padding", {"sticky": "nswe", "children": [
            (f"{_P}.Radiobutton.radio", {"side": "left", "sticky": ""}),
            ("Radiobutton.focus", {"side": "left", "sticky": "", "children": [
                ("Radiobutton.label", {"sticky": "nswe"})]})]})],
    f"{_P}.TNotebook": [(f"{_P}.Notebook.client", {"sticky": "nswe"})],
    f"{_P}.TNotebook.Tab": [
        (f"{_P}.Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.focus", {"side": "top", "sticky": "nswe", "children": [
                    ("Notebook.label", {"side": "top", "sticky": ""})]})]})]})],
    f"{_P}.Horizontal.TProgressbar": [
        (f"{_P}.Horizontal.Progressbar.trough", {"sticky": "nswe", "children": [
            (f"{_P}.Horizontal.Progressbar.pbar",
             {"side": "left", "sticky": "ns"})]})],
    f"{_P}.Vertical.TScrollbar": [
        (f"{_P}.Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            (f"{_P}.Vertical.Scrollbar.uparrow", {"side": "top", "sticky": ""}),
            (f"{_P}.Vertical.Scrollbar.downarrow", {"side": "bottom", "sticky": ""}),
            (f"{_P}.Vertical.Scrollbar.thumb", {"sticky": "nswe"})]})],
    f"{_P}.Horizontal.TScrollbar": [
        (f"{_P}.Horizontal.Scrollbar.trough", {"sticky": "we", "children": [
            (f"{_P}.Horizontal.Scrollbar.leftarrow", {"side": "left", "sticky": ""}),
            (f"{_P}.Horizontal.Scrollbar.rightarrow", {"side": "right", "sticky": ""}),
            (f"{_P}.Horizontal.Scrollbar.thumb", {"sticky": "nswe"})]})],
    f"{_P}.Treeview": [
        (f"{_P}.Treeview.field", {"sticky": "nswe", "border": "1", "children": [
            ("Treeview.padding", {"sticky": "nswe", "children": [
                ("Treeview.treearea", {"sticky": "nswe"})]})]})],
    f"{_P}.Treeview.Item": [
        ("Treeitem.padding", {"sticky": "nswe", "children": [
            (f"{_P}.Treeitem.indicator", {"side": "left", "sticky": ""}),
            ("Treeitem.image", {"side": "left", "sticky": ""}),
            ("Treeitem.text", {"sticky": "nswe"})]})],
    f"{_P}.Treeview.Heading": [
        (f"{_P}.Treeheading.cell", {"sticky": "nswe"}),
        (f"{_P}.Treeheading.border", {"sticky": "nswe", "children": [
            ("Treeheading.padding", {"sticky": "nswe", "children": [
                ("Treeheading.image", {"side": "right", "sticky": ""}),
                ("Treeheading.text", {"sticky": "we"})]})]})],
    f"{_P}.TLabelframe": [(f"{_P}.Labelframe.border", {"sticky": "nswe"})],
    f"{_P}.TLabelframe.Label": [
        ("Label.fill", {"sticky": "nswe", "children": [
            ("Label.text", {"sticky": "nswe"})]})],
    f"{_P}.TSeparator": [(f"{_P}.Separator.separator", {"sticky": "nswe"})],
}

# ttk resolves a style name by stripping leading components, so a variant with no
# layout of its own falls back to the native generic style, not to its base.
for _variant, _base in (
    (f"{_P}.Red.TButton", f"{_P}.TButton"),
    (f"{_P}.Green.TButton", f"{_P}.TButton"),
    (f"{_P}.Yellow.TButton", f"{_P}.TButton"),
    (f"{_P}.Blue.TButton", f"{_P}.TButton"),
    (f"{_P}.Ghost.TButton", f"{_P}.TButton"),
    (f"{_P}.Nav.TButton", f"{_P}.TButton"),
    (f"{_P}.Muted.TCheckbutton", f"{_P}.TCheckbutton"),
    (f"{_P}.Shared.TCheckbutton", f"{_P}.TCheckbutton"),
    (f"{_P}.Shared.TLabelframe", f"{_P}.TLabelframe"),
    (f"{_P}.Shared.TLabelframe.Label", f"{_P}.TLabelframe.Label"),
):
    _LAYOUTS[_variant] = _LAYOUTS[_base]
del _variant, _base


def classic_font_family(platform: str) -> str:
    """The app's font family on a platform whose system font is not asked for by alias (the shell's too)."""
    if platform == "win32":
        return "Segoe UI"
    if platform == "darwin":
        return "Helvetica Neue"
    return "TkDefaultFont"


def mac_font_family(root: tk.Misc) -> str:
    """San Francisco via the system-font alias, else Helvetica Neue (the shell's too).

    SF Pro Text/Display are NOT installed as named font families on macOS (verified live on macOS 26 / Tk 9.0.3), so
    the alias is the sanctioned way to get SF; the fallback is for older Tk builds that don't resolve it.
    """
    try:
        probe = tkfont.Font(root=root, family=".AppleSystemUIFont", size=13)
        if probe.actual("family") == ".AppleSystemUIFont":
            return ".AppleSystemUIFont"
    except tk.TclError:
        pass
    return "Helvetica Neue"


#: The body size when no live root can be asked -- ``TkDefaultFont``'s size on
#: Windows, where the ``Compact.*`` catalogue is actually registered.
_FALLBACK_BODY_SIZE = 9


def _default_font_size(root: tk.Misc | None) -> int:
    """``TkDefaultFont``'s point size: what the TTS panel's native controls use.

    The TTS panel is the maintainer's visual-control reference (Decisions.md,
    2026-09-27), and it draws every label, button and check with the platform's
    own default font. Deriving the compact body size from that font -- rather than
    choosing a number -- is what keeps a compact control the same size as its
    native TTS counterpart on any scaling. A pixel size (negative) or an
    unreadable font falls back to the Windows value.
    """
    if root is None:
        return _FALLBACK_BODY_SIZE
    try:
        size = int(tkfont.nametofont("TkDefaultFont", root=root).actual("size"))
    except (tk.TclError, ValueError, RuntimeError):
        return _FALLBACK_BODY_SIZE
    return size if size > 0 else _FALLBACK_BODY_SIZE


def _mono_family(platform: str) -> str:
    """The fixed-width family for logs. Consolas exactly as before everywhere but macOS, which has no Consolas and
    would fall back to its proportional system font; Menlo is the monospaced face every macOS ships (v0.8.x P1B,
    MAC-020)."""
    return "Menlo" if platform == "darwin" else "Consolas"


def _fonts(family: str, body: int = _FALLBACK_BODY_SIZE, platform: str | None = None) -> dict[str, tuple]:
    mono = _mono_family(sys.platform if platform is None else platform)
    return {
        "title": (family, body + 6, "bold"), "heading": (family, body + 4, "bold"),
        "subheading": (family, body + 1, "bold"), "section": (family, body),
        "body": (family, body), "body_bold": (family, body, "bold"),
        "row": (family, body), "small": (family, body), "status": (family, body),
        "button": (family, body), "mono": (mono, body),
    }


def clone_elements(style: ttk.Style, prefix: str, elements: tuple[str, ...]) -> None:
    """Clone recolorable clam *elements* into the live theme under *prefix*, once.

    Tolerant of a repeated call (``element_create`` raises "Duplicate element"
    the second time) and of a missing source element on an exotic Tk build:
    the style that needs it simply fails to lay out and is skipped, which the
    tests detect rather than the user.
    """
    try:
        existing = set(style.element_names())
    except tk.TclError:
        existing = set()
    for element in elements:
        target = f"{prefix}.{element}"
        if target in existing:
            continue
        try:
            style.element_create(target, "from", "clam", element)
        except tk.TclError:
            continue


#: Side, in pixels, of the drawn check/radio indicators -- the size TTS's native
#: Windows indicators draw at 100% scaling.
_INDICATOR_SIZE = 13
#: Transparent columns to the right of each indicator: the gap before its
#: label (an image element ignores the ``indicatormargin`` style option).
_INDICATOR_GAP = 5
_CHECK_MARK = ((3, 6), (4, 7), (5, 8), (6, 7), (7, 6), (8, 5), (9, 4),
               (3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6), (9, 5))
_INDICATOR_STATES = ("off", "on", "disabled_off", "disabled_on")


def _indicator_pixels(kind: str, state: str, c: dict) -> dict[tuple[int, int], str]:
    """Pixel -> color for one indicator image; unlisted pixels stay transparent.

    Drawn from the palette so the same box-and-checkmark / ringed-dot the TTS
    panel shows natively reads correctly on every surface, Light or Dark. The
    ``clam`` indicator this replaces draws an X, which is not the control
    language the maintainer's reference uses.
    """
    disabled = state.startswith("disabled")
    selected = state.endswith("on")
    size = _INDICATOR_SIZE
    pixels: dict[tuple[int, int], str] = {}
    if kind == "check":
        if selected:
            edge = fill = c["disabled"] if disabled else c["accent"]
        else:
            edge = c["border"] if disabled else c["field_border"]
            fill = c["field_disabled"] if disabled else c["field"]
        for y in range(size):
            for x in range(size):
                border = x in (0, size - 1) or y in (0, size - 1)
                pixels[(x, y)] = edge if border else fill
        if selected:
            mark = c["field_disabled"] if disabled else c["inverse"]
            for point in _CHECK_MARK:
                pixels[point] = mark
        return pixels
    centre = (size - 1) / 2
    if selected:
        ring = dot = c["disabled"] if disabled else c["accent"]
    else:
        ring = c["border"] if disabled else c["field_border"]
        dot = None
    fill = c["field_disabled"] if disabled else c["field"]
    for y in range(size):
        for x in range(size):
            distance = ((x - centre) ** 2 + (y - centre) ** 2) ** 0.5
            if distance < 5.0:
                pixels[(x, y)] = dot if dot is not None and distance <= 2.6 else fill
            elif distance < 6.3:
                pixels[(x, y)] = ring
    return pixels


def _indicator_images(style: ttk.Style, c: dict) -> dict[str, tk.PhotoImage]:
    """Create (once per interpreter) and redraw the indicator images in place.

    Redrawing the *same* image objects is what makes a Light/Dark toggle
    repaint every existing Checkbutton/Radiobutton without rebuilding any of
    them -- the indicator equivalent of reconfiguring a named style.
    """
    holder = style.master if style.master is not None else tk._default_root
    # Held by the toplevel, never by whichever panel frame asked: the elements
    # are created once per interpreter and outlive any one panel, and a
    # collected PhotoImage deletes its Tcl image out from under them.
    try:
        holder = holder.winfo_toplevel()
    except (AttributeError, tk.TclError):
        pass
    images = getattr(holder, "_compact_indicator_images", None)
    if images is None:
        images = {f"{kind}_{state}": tk.PhotoImage(
                      master=holder, width=_INDICATOR_SIZE + _INDICATOR_GAP,
                  height=_INDICATOR_SIZE)
                  for kind in ("check", "radio") for state in _INDICATOR_STATES}
        holder._compact_indicator_images = images
    for key, image in images.items():
        kind, state = key.split("_", 1)
        image.blank()
        for (x, y), color in _indicator_pixels(kind, state, c).items():
            image.put(color, to=(x, y, x + 1, y + 1))
    return images


def _ensure_indicator_elements(style: ttk.Style, c: dict) -> None:
    images = _indicator_images(style, c)
    try:
        existing = set(style.element_names())
    except tk.TclError:
        existing = set()
    for kind, element in (("check", f"{STYLE_PREFIX}.Checkbutton.check"),
                          ("radio", f"{STYLE_PREFIX}.Radiobutton.radio")):
        if element in existing:
            continue
        try:
            style.element_create(
                element, "image", images[f"{kind}_off"],
                ("disabled", "selected", images[f"{kind}_disabled_on"]),
                ("disabled", images[f"{kind}_disabled_off"]),
                ("selected", images[f"{kind}_on"]),
                sticky="")
        except tk.TclError:
            continue


def _register_ttk_styles(style: ttk.Style, c: dict, m: dict, f: dict) -> None:
    """Define every ``Compact.*`` style. No generic style is touched."""
    clone_elements(style, STYLE_PREFIX, _CLONED_ELEMENTS)
    _ensure_indicator_elements(style, c)

    for name, layout in _LAYOUTS.items():
        try:
            style.layout(name, layout)
        except tk.TclError:
            continue

    style.configure(f"{_P}.TFrame", background=c["surface"])
    style.configure(f"{_P}.Window.TFrame", background=c["window"])
    style.configure(f"{_P}.Card.TFrame", background=c["surface"])
    style.configure(f"{_P}.Elevated.TFrame", background=c["elevated"])
    style.configure(f"{_P}.Muted.TFrame", background=c["muted"])
    style.configure(f"{_P}.Shared.TFrame", background=c["shared_bg"])
    style.configure(f"{_P}.Sidebar.TFrame", background=c["sidebar"])
    style.configure(f"{_P}.Toolbar.TFrame", background=c["window"])
    style.configure(f"{_P}.Divider.TFrame", background=c["border"])

    style.configure(f"{_P}.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["body"])
    style.configure(f"{_P}.Title.TLabel", background=c["window"],
                    foreground=c["text"], font=f["title"])
    style.configure(f"{_P}.Heading.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["heading"])
    style.configure(f"{_P}.Subheading.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["subheading"])
    style.configure(f"{_P}.Section.TLabel", background=c["surface"],
                    foreground=c["secondary"], font=f["section"])
    style.configure(f"{_P}.Secondary.TLabel", background=c["surface"],
                    foreground=c["secondary"], font=f["body"])
    style.configure(f"{_P}.Status.TLabel", background=c["window"],
                    foreground=c["secondary"], font=f["status"])
    # An accent caption inside a tool section (TTS's engine line), so it sits
    # on the section surface like every other content label.
    style.configure(f"{_P}.Link.TLabel", background=c["surface"],
                    foreground=c["link"], font=f["body"])
    style.configure(f"{_P}.Success.TLabel", background=c["surface"],
                    foreground=c["success"], font=f["body"])
    style.configure(f"{_P}.Warning.TLabel", background=c["surface"],
                    foreground=c["warning"], font=f["body"])
    style.configure(f"{_P}.Danger.TLabel", background=c["surface"],
                    foreground=c["danger"], font=f["body"])
    style.configure(f"{_P}.Muted.TLabel", background=c["muted"],
                    foreground=c["text"], font=f["body"])
    style.configure(f"{_P}.SharedHeader.TLabel", background=c["shared_bg"],
                    foreground=c["shared_header"], font=f["subheading"])
    style.configure(f"{_P}.Shared.TLabel", background=c["shared_bg"],
                    foreground=c["text"], font=f["body"])
    style.configure(f"{_P}.SharedSecondary.TLabel", background=c["shared_bg"],
                    foreground=c["secondary"], font=f["small"])
    for name in (f"{_P}.TLabel", f"{_P}.Heading.TLabel", f"{_P}.Subheading.TLabel",
                 f"{_P}.Secondary.TLabel", f"{_P}.Muted.TLabel",
                 f"{_P}.Shared.TLabel", f"{_P}.SharedSecondary.TLabel"):
        style.map(name, foreground=[("disabled", c["disabled"])])

    # A bordered box in every state, the way TTS's native buttons draw: the
    # field-border outline stays visible even disabled, so a greyed action
    # still reads as a button rather than as stray text.
    style.configure(
        f"{_P}.TButton", background=c["elevated"], foreground=c["text"],
        bordercolor=c["field_border"], lightcolor=c["elevated"],
        darkcolor=c["elevated"], focuscolor=c["focus"], font=f["button"],
        padding=m["button_pad"], relief="raised", borderwidth=m["border_width"],
        anchor="center",
    )
    style.map(
        f"{_P}.TButton",
        background=[("disabled", c["field_disabled"]), ("pressed", c["accent_soft"]),
                    ("active", c["accent_soft"]), ("selected", c["accent_soft"])],
        foreground=[("disabled", c["disabled"])],
        # ``alternate`` is ttk's state for ``default="active"`` -- the same
        # restrained primary-action cue TTS's Start button gets natively.
        bordercolor=[("disabled", c["border"]), ("focus", c["focus"]),
                     ("alternate", c["accent"]), ("active", c["accent"])],
        lightcolor=[("disabled", c["field_disabled"]), ("pressed", c["accent_soft"]),
                    ("active", c["accent_soft"])],
        darkcolor=[("disabled", c["field_disabled"]), ("pressed", c["accent_soft"]),
                   ("active", c["accent_soft"])],
    )
    # The four outlined semantic roles. One definition drives all four, so a
    # role can differ from another only in its text/border colour. Background
    # is neutral in EVERY state: hover and pressed shift between two neutral
    # greys, and the ``alternate`` (default="active") state changes nothing, so
    # Start/Build/Save read green through their outline alone. The border keeps
    # the role colour while focused; the focus indicator is the dotted ring
    # (``focuscolor``, the neutral text colour) that the Button.focus element
    # draws inside it. Disabled drops the text and border to the neutral
    # disabled greys so a role never looks live when it is not.
    for role, token in _BUTTON_ROLE_COLOR_TOKENS.items():
        name = _STYLES[BUTTON_ROLE_STYLE_KEYS[role]]
        tone = c[token]
        style.configure(
            name, background=c["surface"], foreground=tone, bordercolor=tone,
            lightcolor=c["surface"], darkcolor=c["surface"],
            focuscolor=c["text"], font=f["button"], padding=m["button_pad"],
            relief="raised", borderwidth=m["border_width"], anchor="center",
        )
        neutral_states = [
            ("disabled", c["field_disabled"]), ("pressed", c["role_pressed"]),
            ("active", c["role_hover"]), ("selected", c["role_hover"])]
        style.map(
            name,
            background=neutral_states,
            foreground=[("disabled", c["disabled"])],
            bordercolor=[("disabled", c["border"])],
            lightcolor=neutral_states, darkcolor=neutral_states,
        )
    style.configure(
        f"{_P}.Ghost.TButton", background=c["window"], foreground=c["secondary"],
        bordercolor=c["window"], lightcolor=c["window"], darkcolor=c["window"],
        focuscolor=c["focus"], font=f["button"], padding=m["button_pad"],
        relief="flat", borderwidth=0, anchor="center",
    )
    style.map(
        f"{_P}.Ghost.TButton",
        background=[("disabled", c["window"]), ("pressed", c["surface"]),
                    ("active", c["surface"])],
        foreground=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"])],
        lightcolor=[("pressed", c["surface"]), ("active", c["surface"])],
        darkcolor=[("pressed", c["surface"]), ("active", c["surface"])],
    )
    style.configure(
        f"{_P}.Nav.TButton", background=c["sidebar"], foreground=c["secondary"],
        bordercolor=c["sidebar"], lightcolor=c["sidebar"], darkcolor=c["sidebar"],
        focuscolor=c["focus"], font=f["row"], padding=m["nav_pad"],
        relief="flat", borderwidth=0, anchor="w",
    )
    style.map(
        f"{_P}.Nav.TButton",
        background=[("disabled", c["sidebar"]), ("selected", c["accent_soft"]),
                    ("pressed", c["accent_soft"]), ("active", c["surface"])],
        foreground=[("disabled", c["disabled"]), ("selected", c["text"]),
                    ("active", c["text"])],
        bordercolor=[("focus", c["focus"])],
        lightcolor=[("selected", c["accent_soft"]), ("pressed", c["accent_soft"]),
                    ("active", c["surface"])],
        darkcolor=[("selected", c["accent_soft"]), ("pressed", c["accent_soft"]),
                   ("active", c["surface"])],
    )

    style.configure(
        f"{_P}.TEntry", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"], bordercolor=c["field_border"],
        lightcolor=c["field"], darkcolor=c["field"], insertcolor=c["text"],
        padding=m["field_pad"], borderwidth=m["border_width"], relief="flat",
        selectbackground=c["selection"], selectforeground=c["selection_text"],
    )
    style.map(
        f"{_P}.TEntry",
        fieldbackground=[("disabled", c["field_disabled"]),
                         ("readonly", c["field_disabled"])],
        foreground=[("disabled", c["disabled"])],
        bordercolor=[("focus", c["focus"]), ("hover", c["border"])],
        lightcolor=[("focus", c["focus"])], darkcolor=[("focus", c["focus"])],
    )
    style.configure(
        f"{_P}.TCombobox", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"], bordercolor=c["field_border"],
        lightcolor=c["field"], darkcolor=c["field"], arrowcolor=c["secondary"],
        arrowsize=12, padding=m["field_pad"], borderwidth=m["border_width"],
        relief="flat", selectbackground=c["selection"],
        selectforeground=c["selection_text"], insertcolor=c["text"],
    )
    style.map(
        f"{_P}.TCombobox",
        fieldbackground=[("disabled", c["field_disabled"]), ("readonly", c["field"])],
        foreground=[("disabled", c["disabled"])],
        arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"]), ("active", c["border"])],
        lightcolor=[("focus", c["focus"])], darkcolor=[("focus", c["focus"])],
    )
    style.configure(
        f"{_P}.TSpinbox", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"], bordercolor=c["field_border"],
        lightcolor=c["field"], darkcolor=c["field"], arrowcolor=c["secondary"],
        arrowsize=11, padding=m["field_pad"], borderwidth=m["border_width"],
        relief="flat", insertcolor=c["text"], selectbackground=c["selection"],
        selectforeground=c["selection_text"],
    )
    style.map(
        f"{_P}.TSpinbox",
        fieldbackground=[("disabled", c["field_disabled"])],
        foreground=[("disabled", c["disabled"])],
        arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"])],
        lightcolor=[("focus", c["focus"])], darkcolor=[("focus", c["focus"])],
    )

    for name, surface in ((f"{_P}.TCheckbutton", c["surface"]),
                          (f"{_P}.Muted.TCheckbutton", c["muted"]),
                          (f"{_P}.Shared.TCheckbutton", c["shared_bg"]),
                          (f"{_P}.TRadiobutton", c["surface"])):
        style.configure(
            name, background=surface, foreground=c["text"], font=f["body"],
            focuscolor=c["focus"], indicatorbackground=c["field"],
            indicatorforeground=c["accent"], indicatormargin=(0, 0, 6, 0),
            bordercolor=c["field_border"], lightcolor=c["field"],
            darkcolor=c["field"], padding=(0, 2),
        )
        style.map(
            name,
            background=[("active", surface)],
            foreground=[("disabled", c["disabled"])],
            indicatorbackground=[("disabled", c["field_disabled"]),
                                 ("selected", c["accent"]),
                                 ("pressed", c["accent_pressed"]),
                                 ("active", c["field"])],
            indicatorforeground=[("disabled", c["disabled"]),
                                 ("selected", c["inverse"])],
            bordercolor=[("focus", c["focus"]), ("selected", c["accent"]),
                         ("active", c["border"])],
        )

    style.configure(f"{_P}.TLabelframe", background=c["surface"],
                    bordercolor=c["border"], lightcolor=c["surface"],
                    darkcolor=c["surface"], borderwidth=m["border_width"],
                    relief="solid", padding=m["card_pad"])
    # The section caption reads like TTS's native LabelFrame caption: the body
    # font in the ordinary text color, not a smaller bold secondary heading.
    style.configure(f"{_P}.TLabelframe.Label", background=c["surface"],
                    foreground=c["text"], font=f["section"])
    style.configure(f"{_P}.Shared.TLabelframe", background=c["shared_bg"],
                    bordercolor=c["shared_border"], lightcolor=c["shared_bg"],
                    darkcolor=c["shared_bg"], borderwidth=m["border_width"],
                    relief="solid", padding=m["card_pad"])
    style.configure(f"{_P}.Shared.TLabelframe.Label", background=c["shared_bg"],
                    foreground=c["shared_header"], font=f["subheading"])

    style.configure(f"{_P}.TNotebook", background=c["surface"],
                    bordercolor=c["border"], lightcolor=c["surface"],
                    darkcolor=c["surface"], borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure(f"{_P}.TNotebook.Tab", background=c["surface"],
                    foreground=c["secondary"], font=f["body"], padding=m["tab_pad"],
                    bordercolor=c["border"], lightcolor=c["surface"],
                    darkcolor=c["surface"], focuscolor=c["focus"], borderwidth=0)
    style.map(
        f"{_P}.TNotebook.Tab",
        background=[("selected", c["elevated"]), ("active", c["elevated"])],
        foreground=[("selected", c["text"]), ("active", c["text"]),
                    ("disabled", c["disabled"])],
        lightcolor=[("selected", c["elevated"]), ("active", c["elevated"])],
        darkcolor=[("selected", c["elevated"]), ("active", c["elevated"])],
    )

    style.configure(f"{_P}.Horizontal.TProgressbar",
                    background=c["accent"], troughcolor=c["field"],
                    bordercolor=c["border"], lightcolor=c["accent"],
                    darkcolor=c["accent"], borderwidth=0,
                    thickness=m["progress_thickness"])
    for name in (f"{_P}.Vertical.TScrollbar", f"{_P}.Horizontal.TScrollbar"):
        style.configure(name, background=c["scroll_thumb"],
                        troughcolor=c["scroll_trough"], bordercolor=c["scroll_trough"],
                        lightcolor=c["scroll_thumb"], darkcolor=c["scroll_thumb"],
                        arrowcolor=c["secondary"], borderwidth=0,
                        arrowsize=m["scroll_width"], gripcount=0,
                        width=m["scroll_width"])
        style.map(
            name,
            background=[("disabled", c["scroll_trough"]), ("pressed", c["accent"]),
                        ("active", c["scroll_thumb_hover"])],
            arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
            lightcolor=[("active", c["scroll_thumb_hover"])],
            darkcolor=[("active", c["scroll_thumb_hover"])],
        )

    style.configure(f"{_P}.Treeview", background=c["field"],
                    fieldbackground=c["field"], foreground=c["text"],
                    bordercolor=c["field_border"], lightcolor=c["field"],
                    darkcolor=c["field"], borderwidth=m["border_width"],
                    relief="flat", font=f["row"], rowheight=m["tree_row_height"])
    style.map(f"{_P}.Treeview",
              background=[("selected", c["selection"])],
              foreground=[("selected", c["selection_text"]),
                          ("disabled", c["disabled"])])
    style.configure(f"{_P}.Treeview.Heading", background=c["elevated"],
                    foreground=c["secondary"], font=f["section"],
                    bordercolor=c["border"], lightcolor=c["elevated"],
                    darkcolor=c["elevated"], relief="flat",
                    padding=(m["gap_sm"], m["gap_xs"]))
    style.map(f"{_P}.Treeview.Heading",
              background=[("active", c["border"])],
              foreground=[("active", c["text"])])

    style.configure(f"{_P}.TSeparator", background=c["border"])


# ---------------------------------------------------------------------------
# the bundle
# ---------------------------------------------------------------------------


def apply_native_appearance(window: tk.Misc, bundle: dict) -> bool:
    """Match one app-owned Aqua window to the app setting, keeping native controls.

    Tk 8.6's documented MacWindowStyle appearance command operates per window.
    Unsupported/older Tk builds and other window systems are harmless no-ops.
    https://github.com/tcltk/tk/blob/core-8-6-branch/macosx/README
    """
    try:
        if window.tk.call("tk", "windowingsystem") != "aqua":
            return False
        native = "darkaqua" if bundle.get("appearance") == DARK else "aqua"
        top = window.winfo_toplevel()
        pending = getattr(top, "_compact_native_map_binding", None)
        if pending is not None:
            top.unbind("<Map>", pending)
            top._compact_native_map_binding = None
        previous = window.tk.call("tk::unsupported::MacWindowStyle", "appearance",
                                  str(top), native)
        if previous == "":
            # Tk's WmWinAppearance silently returns empty before an NSWindow
            # exists. Retry once when this window maps, without running an
            # event loop inside a half-built launcher/dialog constructor.
            def on_map(event):
                if event.widget is top:
                    apply_native_appearance(top, bundle)

            top._compact_native_map_binding = top.bind("<Map>", on_map, add="+")
            return False
        return True
    except tk.TclError:
        return False


def _refresh_native_windows(root: tk.Misc, bundle: dict) -> None:
    """Refresh already-open app windows, including modeless result/warning dialogs."""
    apply_native_appearance(root, bundle)

    def visit(widget):
        try:
            children = widget.winfo_children()
        except tk.TclError:
            return
        for child in children:
            if isinstance(child, tk.Toplevel):
                apply_native_appearance(child, bundle)
            # A Toplevel may be owned by a panel or another dialog's frame.
            visit(child)

    visit(root)


# ---------------------------------------------------------------------------
# Aqua outlined role buttons (v0.8.1 Checkpoint E)
# ---------------------------------------------------------------------------
#
# Aqua draws ``Button.button`` with Cocoa and ignores ttk's border and
# background options, so a style can recolour the text of a native button but
# never its outline. The four role styles therefore swap that one element for a
# small rounded-outline *image* element drawn from the palette, with the same
# footprint as the native button: a native pushbutton asks for the label plus
# 40 px by 28 px and draws 3 px inside that box. Every other Aqua control, and
# the neutral ``button`` role, stays native.

#: Transparent margin round the drawn outline, and the native request size
#: beyond the label (measured on Tk 9.0 Aqua at the system font).
_AQUA_INSET = 3
_AQUA_BUTTON_EXTRA = (40, 12)  # label width + 40, label height + 12
_AQUA_RADIUS = 5.0
_AQUA_SLICE = 9
_AQUA_IMAGE_SIZE = (24, 28)
#: Fill variants an image is drawn in; each also exists with a focus halo.
_AQUA_FILLS = ("normal", "active", "pressed", "disabled")
#: Strength of the keyboard-focus halo drawn in the transparent margin.
_AQUA_HALO = 0.55


def _rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _png(width: int, height: int, rows: list[bytes]) -> bytes:
    """A minimal 8-bit RGBA PNG: Tk reads it with alpha, and the standard
    library is enough to write it."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _rounded_cover(x: float, y: float, left: float, top: float, right: float,
                   bottom: float, radius: float) -> float:
    """Anti-aliased coverage (0..1) of the pixel at (x, y) by a rounded rectangle."""
    hits = 0
    for sy in range(4):
        for sx in range(4):
            px, py = x + (sx + 0.5) / 4, y + (sy + 0.5) / 4
            dx = max(left + radius - px, px - (right - radius), 0.0)
            dy = max(top + radius - py, py - (bottom - radius), 0.0)
            if (left <= px <= right and top <= py <= bottom
                    and dx * dx + dy * dy <= radius * radius):
                hits += 1
    return hits / 16


def _aqua_button_png(fill: str, edge: str, halo: str | None) -> bytes:
    """One outlined-button image: a 1 px *edge* outline round a *fill* body,
    transparent outside, and with *halo* a soft ring in the transparent margin
    (the keyboard-focus cue)."""
    width, height = _AQUA_IMAGE_SIZE
    inset, radius = _AQUA_INSET, _AQUA_RADIUS
    box = (inset, inset, width - inset, height - inset)
    grown = (inset - 2, inset - 2, width - inset + 2, height - inset + 2)
    inner = (inset + 1, inset + 1, width - inset - 1, height - inset - 1)
    fill_rgb, edge_rgb = _rgb(fill), _rgb(edge)
    halo_rgb = _rgb(halo) if halo else None
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            outer = _rounded_cover(x, y, *box, radius)
            body = _rounded_cover(x, y, *inner, radius - 1)
            glow = _AQUA_HALO * _rounded_cover(x, y, *grown, radius + 2) if halo else 0.0
            alpha = outer + glow * (1 - outer)
            if alpha <= 0:
                row += b"\x00\x00\x00\x00"
                continue
            shape = [(edge_rgb[i] * (outer - body) + fill_rgb[i] * body) for i in range(3)]
            rgb = [shape[i] + (halo_rgb[i] * glow * (1 - outer) if halo_rgb else 0)
                   for i in range(3)]
            row += bytes(min(255, round(v / alpha)) for v in rgb) + bytes([round(alpha * 255)])
        rows.append(bytes(row))
    return _png(width, height, rows)


def _aqua_button_images(style: ttk.Style, c: dict) -> tuple[dict[str, tk.PhotoImage], int]:
    """Create (once per interpreter) and redraw the role button images in place,
    so a Light/Dark toggle repaints every existing button as the check/radio
    indicators do. Held by the toplevel for the same reason theirs are.

    Returns the images and a generation number. An image that was finalised
    behind this module's back (a test harness disarms every leftover Tk image
    between modules while the shared root lives on) cannot be revived, and a ttk
    element cannot be redefined; so the images are rebuilt under a new
    generation, which names a new element for the layouts to point at.
    """
    holder = style.master if style.master is not None else tk._default_root
    try:
        holder = holder.winfo_toplevel()
    except (AttributeError, tk.TclError):
        pass
    images = getattr(holder, "_compact_aqua_button_images", None)
    generation = getattr(holder, "_compact_aqua_generation", 0)
    if images is None or any(image.name is None for image in images.values()):
        generation += 1
        images = {f"{role}_{fill}_{ring}": tk.PhotoImage(master=holder)
                  for role in _BUTTON_ROLE_COLOR_TOKENS
                  for fill in _AQUA_FILLS for ring in ("flat", "ring")}
        holder._compact_aqua_button_images = images
        holder._compact_aqua_generation = generation
    fills = {"normal": c["field"], "active": c["role_hover"],
             "pressed": c["role_pressed"], "disabled": c["field_disabled"]}
    for key, image in images.items():
        role, fill, ring = key.split("_")
        edge = c["border"] if fill == "disabled" else c[_BUTTON_ROLE_COLOR_TOKENS[role]]
        halo = c["focus"] if ring == "ring" and fill != "disabled" else None
        image.configure(data=_aqua_button_png(fills[fill], edge, halo), format="png")
    return images, generation


def _register_aqua_role_buttons(style: ttk.Style, c: dict) -> None:
    """Outlined red/green/yellow/blue buttons: colour on the text and the
    outline only, a neutral body in every state, native size."""
    images, generation = _aqua_button_images(style, c)
    try:
        existing = set(style.element_names())
    except tk.TclError:
        existing = set()
    pad = (_AQUA_BUTTON_EXTRA[0] // 2 - _AQUA_INSET,
           (_AQUA_BUTTON_EXTRA[1] - 2 * _AQUA_INSET) // 2)
    for role, token in _BUTTON_ROLE_COLOR_TOKENS.items():
        name = _AQUA_STYLES[BUTTON_ROLE_STYLE_KEYS[role]]
        element = f"{_AQUA_STYLE_PREFIX}.{role}.button.{generation}"
        if element not in existing:
            def pick(fill: str, ring: str, role=role) -> tk.PhotoImage:
                return images[f"{role}_{fill}_{ring}"]
            style.element_create(
                element, "image", pick("normal", "flat"),
                ("disabled", pick("disabled", "flat")),
                ("focus", "pressed", pick("pressed", "ring")),
                ("pressed", pick("pressed", "flat")),
                ("focus", "active", pick("active", "ring")),
                ("active", pick("active", "flat")),
                ("focus", pick("normal", "ring")),
                border=_AQUA_SLICE, padding=_AQUA_INSET, sticky="nswe")
        style.layout(name, [(element, {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [
                ("Button.label", {"sticky": "nswe"})]})]})])
        style.configure(name, foreground=c[token], padding=pad, anchor="center")
        style.map(name, foreground=[("disabled", c["disabled"])])


def _register_aqua_styles(style: ttk.Style, c: dict) -> dict[str, str]:
    """Native control inheritance, with named colors and one tinted Shared border.

    No control padding, fonts, indicator images or native control layouts change,
    except for the four outlined role buttons (:func:`_register_aqua_role_buttons`).
    The cloned element is the Shared group's recolorable section border.
    """
    for key, color in {
        "window": "window", "surface": "surface", "card": "surface",
        "elevated": "elevated", "muted": "muted", "shared_surface": "shared_bg",
        "sidebar": "sidebar", "divider": "border", "toolbar": "window",
    }.items():
        style.configure(_AQUA_STYLES[key], background=c[color])
    for key, foreground in {
        "label": "text", "title": "text", "heading": "text", "subheading": "text",
        "section": "text", "secondary_label": "secondary", "status_label": "secondary",
        "link_label": "link", "success_label": "success", "warning_label": "warning",
        "danger_label": "danger", "muted_label": "secondary",
        "shared_header": "shared_header", "shared_label": "text",
        "shared_secondary": "secondary",
    }.items():
        shared = key.startswith("shared_")
        style.configure(_AQUA_STYLES[key], foreground=c[foreground],
                        background=c["shared_bg" if shared else "surface"])
        style.map(_AQUA_STYLES[key], foreground=[("disabled", c["disabled"])])
    style.configure(_AQUA_STYLES["treeview"], background=c["field"],
                    fieldbackground=c["field"], foreground=c["text"])
    style.map(_AQUA_STYLES["treeview"], background=[("selected", c["selection"])],
              foreground=[("selected", c["selection_text"])])
    shared = _AQUA_STYLES["shared_labelframe"]
    element = f"{_AQUA_STYLE_PREFIX}.Shared.border"
    if element not in style.element_names():
        style.element_create(element, "from", "clam", "Labelframe.border")
    style.layout(shared, [(element, {"sticky": "nswe"})])
    style.configure(shared, background=c["shared_bg"], bordercolor=c["shared_border"],
                    lightcolor=c["shared_bg"], darkcolor=c["shared_bg"],
                    borderwidth=1, relief="solid")
    style.configure(shared + ".Label", background=c["shared_bg"],
                    foreground=c["shared_header"])
    _register_aqua_role_buttons(style, c)
    return dict(_AQUA_STYLES)


def build_bundle(style: ttk.Style, appearance: str | None = None, *,
                 platform: str | None = None, root: tk.Misc | None = None) -> dict:
    """Build (or refresh in place) the compact bundle for *appearance*.

    Never calls ``style.theme_use()`` and never touches ``ACT.*`` or a generic
    style name — the base theme a caller already applied (via
    ``theme.apply_theme``) is left exactly as it was.

    Calling this again with the same ``style`` object is the state-preserving
    refresh path: every ``Compact.*`` style is reconfigured in place, so any
    widget already built with one repaints without being destroyed. Nothing
    here reads or writes Python-level widget state.

    On macOS, names inherit native Aqua controls; only semantic surface/label
    colors and the Shared section border are configured. The native window
    appearance and classic Tk colors follow the same resolved setting.
    """
    resolved = appearance if appearance in _VALID else get_appearance()
    branch = sys.platform if platform is None else platform
    colors = dict(_PALETTES[resolved])
    body = _default_font_size(root)

    if branch == "darwin":
        family = mac_font_family(root) if root is not None else "Helvetica Neue"
        styles = _register_aqua_styles(style, colors)
    else:
        family = classic_font_family(branch)
        _register_ttk_styles(style, colors, METRICS, _fonts(family, body, branch))
        styles = dict(_STYLES)

    bundle = {
        "mode": "compact",
        "appearance": resolved,
        "platform": branch,
        "family": family,
        "fonts": _fonts(family, body, branch),
        "colors": colors,
        "metrics": dict(METRICS),
        "styles": styles,
        "style_prefix": _AQUA_STYLE_PREFIX if branch == "darwin" else STYLE_PREFIX,
        "ttk_active": bool(styles),
    }
    if branch == "darwin" and root is not None:
        _refresh_native_windows(root, bundle)
    return bundle


# ---------------------------------------------------------------------------
# classic Tk widget coloring (Canvas/Listbox/Text — ttk cannot style these)
# ---------------------------------------------------------------------------

_TK_WIDGET_ROLES: dict[str, tuple[str, str]] = {
    "window": ("window", "text"), "surface": ("surface", "text"),
    "elevated": ("elevated", "text"), "muted": ("muted", "text"),
    "sidebar": ("sidebar", "text"), "shared": ("shared_bg", "text"),
    "field": ("field", "text"), "list": ("field", "text"),
    "text": ("field", "text"),
    # A white field in Light, as TTS's native log pane is.
    "log": ("field", "text"),
    "canvas": ("surface", "text"), "divider": ("border", "text"),
}


def style_tk_widget(widget, bundle: dict, role: str = "surface", **overrides):
    """Color a classic Tk widget ttk cannot style (``Canvas``, ``Listbox``, ``Text``) from *bundle*.

    The one sanctioned way to do that: a panel carries no colour literal of its
    own. Options the widget does not support are dropped, ``overrides`` win over
    the role's, and what was applied is returned. A no-op (``{}``) when *bundle*
    carries no ``colors``, so a caller may call it whatever it was handed.
    """
    colors = (bundle or {}).get("colors")
    if not colors:
        return {}
    if role not in _TK_WIDGET_ROLES:
        raise ValueError(
            f"unknown appearance role {role!r}; expected one of "
            f"{sorted(_TK_WIDGET_ROLES)}"
        )
    bg_key, fg_key = _TK_WIDGET_ROLES[role]
    opts = {
        "background": colors[bg_key], "foreground": colors[fg_key],
        "highlightbackground": colors["border"], "highlightcolor": colors["focus"],
        "highlightthickness": 0, "borderwidth": 0, "relief": "flat",
        "insertbackground": colors["text"], "selectbackground": colors["selection"],
        "selectforeground": colors["selection_text"],
        "inactiveselectbackground": colors["selection_inactive"],
        "disabledforeground": colors["disabled"], "troughcolor": colors["scroll_trough"],
        "activebackground": colors["elevated"], "activeforeground": colors["text"],
    }
    opts.update(overrides)
    try:
        supported = set(widget.keys())
    except tk.TclError:
        supported = set()
    applied = {k: v for k, v in opts.items() if k in supported}
    if applied:
        widget.configure(**applied)
    return applied


def style_combobox_popdown(combo, bundle: dict) -> bool:
    """Color a ``Compact.TCombobox``'s drop-down list from *bundle*.

    The list a combobox drops down is a classic Tk ``Listbox`` inside a popdown
    ``Toplevel`` that ttk builds on its own; no ttk style reaches it, so a Dark
    combobox would otherwise open a white list. ttk's own
    ``ttk::combobox::PopdownWindow`` returns (creating it if needed) that
    popdown, and its listbox is always ``<popdown>.f.l``. Calling this again
    after a toggle recolors the same listbox in place.

    Only where the compact ttk styles are active: on aqua the combobox is
    native and so is its menu. Returns whether anything was colored.
    """
    colors = (bundle or {}).get("colors")
    if (not colors or not (bundle or {}).get("ttk_active")
            or bundle.get("platform") == "darwin"):
        return False
    try:
        popdown = combo.tk.eval(f"ttk::combobox::PopdownWindow {combo}")
        combo.tk.call(
            f"{popdown}.f.l", "configure",
            "-background", colors["field"], "-foreground", colors["text"],
            "-selectbackground", colors["selection"],
            "-selectforeground", colors["selection_text"],
            "-highlightthickness", 0, "-borderwidth", 0)
    except tk.TclError:
        return False
    return True


# ---------------------------------------------------------------------------
# live refresh notification
# ---------------------------------------------------------------------------

#: Callbacks notified after a toggle, so a currently-open app-owned dialog can
#: re-apply its own raw ``Toplevel`` background (the one thing ttk style
#: mutation cannot reach) without losing any widget state. Each callback takes
#: the new bundle and must not raise; a dead window is the callback's own
#: problem to detect (e.g. via ``winfo_exists``), not this registry's.
_listeners: list[Callable[[dict], None]] = []


def register_listener(callback: Callable[[dict], None]) -> None:
    """Ask to be told about every future appearance change."""
    if callback not in _listeners:
        _listeners.append(callback)


def unregister_listener(callback: Callable[[dict], None]) -> None:
    """Stop being told — call this when the listening window closes."""
    try:
        _listeners.remove(callback)
    except ValueError:
        pass


def notify_listeners(bundle: dict) -> None:
    """Tell every registered listener about *bundle*. Never raises."""
    for callback in list(_listeners):
        try:
            callback(bundle)
        except Exception:
            continue


def toggle_appearance(style: ttk.Style, *, platform: str | None = None,
                      root: tk.Misc | None = None) -> dict:
    """Flip the stored setting, refresh the ``Compact.*`` styles in place, tell
    every registered listener, and return the new bundle.

    This is the one call a shell toggle button needs: ``ttk.Style.configure``
    repaints every already-built widget that names a ``Compact.*`` style with
    no destruction and no lost state, and :func:`notify_listeners` covers the
    one thing that mutation cannot reach — a Toplevel's own raw background.
    """
    new_value = toggle_stored_appearance()
    bundle = build_bundle(style, new_value, platform=platform, root=root)
    notify_listeners(bundle)
    return bundle
