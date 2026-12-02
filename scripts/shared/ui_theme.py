"""Platform-aware UI theming for the launcher shell.

``apply_theme(root, style)`` is the single place the launcher's theme, fonts,
colors and metrics come from, so the platform split stays auditable in one
file:

- **darwin** — the native ``aqua`` ttk theme (real macOS controls in every
  tool panel, automatic light/dark adaptation) plus a Finder-style palette
  resolved from macOS *semantic* system colors (window background, the user's
  accent color for selection, label/link colors). aqua cannot recolor
  native-drawn ttk buttons, so the launcher builds its sidebar chrome from
  classic tk widgets using the ``colors`` dict returned here.
- **win32** — ``mode="windows"``: the ``vista`` base theme is *kept* so every
  panel that has not been converted still renders exactly as it did before
  v0.6.0, and a dark design system is layered on top as a set of
  ``ACT``-namespaced ttk styles plus centralized semantic colors, metrics and
  fonts. Nothing in the bundle is applied to a widget automatically — a panel
  opts in by naming an ``ACT.*`` style or by calling ``style_tk_widget``.
- **everything else** — the historical classic look: ``clam`` +
  TkDefaultFont, ``colors``/``metrics`` ``None``. Unchanged.

Fonts on macOS use ``.AppleSystemUIFont`` (San Francisco). SF Pro Text/Display
are NOT installed as named font families on macOS (verified live on macOS 26 /
Tk 9.0.3), so the system-font alias is the sanctioned way to get SF, with
"Helvetica Neue" as the fallback for older Tk builds that don't resolve it.

Alpha-based semantic colors (separators, secondary labels) flatten to their
base color through ``winfo_rgb``, so those shades are computed blends instead.

Why the Windows dark styles clone ``clam`` elements
---------------------------------------------------
``vista`` draws buttons, entries, comboboxes, scrollbars, notebook tabs and
Treeview headings with native Windows theme parts that ignore ``-background``
and ``-foreground``; a dark palette simply does not stick to them. Switching
the whole application to ``clam`` *would* recolor, but it would also silently
restyle the five tool panels this drop must leave alone.

So the base theme stays ``vista`` and each recolorable element is cloned into
it under an ``ACT.`` prefix (``ttk::style element create ACT.Button.border
from clam Button.border``). The ``ACT.*`` styles are then given layouts built
from those clones. Generic ``TButton``/``TEntry``/``Treeview``/... are never
touched, so an unconverted panel keeps its native vista rendering while a
converted one gets a fully colorable dark control set from the same widget
toolkit. ``tests/test_ui_theme.py`` asserts that isolation.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

DEFAULT_GEOMETRY = "1024x720"
MIN_SIZE = (920, 600)
#: The smallest window the native aqua composition fits, and the size the
#: launcher opens at on macOS. Native buttons, entries, labels and bezels are
#: larger than the ACT design's, so the 920x600 minimum the Windows
#: composition is accepted at leaves a 484 px content host on macOS — less
#: than the fixed bands of the MP3 Tool alone; 1024x720 was ruled and accepted
#: for it (v0.6.3 MP3 Phase 12). The two M4B tools carry one more fixed band
#: each (run options, read-back) and their seven-field Editor vocabulary must
#: fold onto two lines under aqua metrics, which leaves a 604 px host too
#: short for a readable chapter editor and log at the same time; the
#: maintainer ruled 1024x800 for macOS (v0.6.4 Phase 13). Windows and the
#: classic branch keep ``MIN_SIZE`` and ``DEFAULT_GEOMETRY``.
#:
#: v0.8.x P1B: measured again on the app's own Aqua Tk 9.0.4 with today's panels,
#: 1024 px no longer holds the composition this constant defines: the Cover
#: tool falls into its stacked layout (17 px short of its columns layout), so
#: Cancel, Retry Failed and the progress line run below the window; the Editor's
#: actions row is 31 px wider than its host (Retry Failed is cut off); the
#: Maker's progress line runs past the right edge. 1120 px is the smallest width
#: at which all five non-TTS tools fit whole (files/dev-work/macos-p1b, the Aqua
#: probe). The height is unchanged. The TTS panel's height at 800 is P2's.
AQUA_MIN_SIZE = (1120, 800)
AQUA_GEOMETRY = "{}x{}".format(*AQUA_MIN_SIZE)

#: Every ttk style this module registers for Windows begins with this prefix.
#: Nothing outside the prefix is created, redefined or configured, which is
#: what keeps the unconverted panels on their native vista rendering.
WINDOWS_STYLE_PREFIX = "ACT"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _classic_font_family(platform: str) -> str:
    """The historical launcher font choice (Windows branch must not change)."""
    if platform == "win32":
        return "Segoe UI"
    if platform == "darwin":
        return "Helvetica Neue"
    return "TkDefaultFont"


def _resolve_color(root: tk.Tk, name: str, fallback: str) -> str:
    """Resolve a (possibly semantic) Tk color name to '#rrggbb'."""
    try:
        r, g, b = root.winfo_rgb(name)
    except tk.TclError:
        return fallback
    return "#%02x%02x%02x" % (r // 257, g // 257, b // 257)


def _blend(hex_a: str, hex_b: str, t: float) -> str:
    """Mix two '#rrggbb' colors: 0.0 -> a, 1.0 -> b."""
    a = [int(hex_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(hex_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(
        round(ca + (cb - ca) * t) for ca, cb in zip(a, b)
    )


def _luminance(hex_color: str) -> float:
    """WCAG 2 relative luminance of '#rrggbb'."""
    def channel(value: int) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG 2 contrast ratio of two '#rrggbb' colors (1.0 to 21.0)."""
    light, dark = sorted((_luminance(foreground), _luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


#: WCAG 2 AA for normal-size text.
MIN_TEXT_CONTRAST = 4.5


def _readable_secondary(text: str, toward: str, background: str, t: float,
                        minimum: float = MIN_TEXT_CONTRAST) -> str:
    """``_blend(text, toward, t)``, moved back toward *text* only as far as *background* needs for *minimum*.

    The secondary grey is a blend of the label color into the window color; on
    a tinted surface (the sidebar) that blend can fall under AA (ACT72-078's
    advisory: "TOOLS" at 4.31). The step is a hundredth of the blend, so the
    color changes no more than the contrast requires.
    """
    while t > 0 and contrast_ratio(_blend(text, toward, t), background) < minimum:
        t = round(t - 0.01, 2)
    return _blend(text, toward, max(0.0, t))


def _is_dark(hex_color: str) -> bool:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128


def _mac_font_family(root: tk.Tk) -> str:
    """San Francisco via the system-font alias, else Helvetica Neue."""
    try:
        probe = tkfont.Font(root=root, family=".AppleSystemUIFont", size=13)
        if probe.actual("family") == ".AppleSystemUIFont":
            return ".AppleSystemUIFont"
    except tk.TclError:
        pass
    return "Helvetica Neue"


# ---------------------------------------------------------------------------
# branches
# ---------------------------------------------------------------------------

def _apply_classic(root: tk.Tk, style: ttk.Style, platform: str) -> dict:
    """Reproduce today's exact look (vista/Segoe UI on Windows, clam elsewhere)."""
    try:
        style.theme_use("vista" if platform == "win32" else "clam")
    except tk.TclError:
        pass
    family = _classic_font_family(platform)
    return {
        "mode": "classic",
        "family": family,
        "font_heading": (family, 15, "bold"),
        "font_button": (family, 11),
        "geometry": DEFAULT_GEOMETRY,
        "min_size": MIN_SIZE,
        "colors": None,
        "metrics": None,
    }


def _apply_darwin(root: tk.Tk, style: ttk.Style) -> dict:
    """Native aqua controls + a Finder-style chrome palette (auto light/dark)."""
    try:
        style.theme_use("aqua")
    except tk.TclError:  # a Tk built without aqua — style like the classic look
        return _apply_classic(root, style, "darwin")

    window = _resolve_color(root, "systemWindowBackgroundColor", "#ececec")
    text = _resolve_color(root, "systemLabelColor", "#000000")
    accent = _resolve_color(root, "systemSelectedContentBackgroundColor", "#0a5fd7")
    link = _resolve_color(root, "systemLinkColor", "#0068da")
    dark = _is_dark(window)

    # aqua draws ttk.Frame interiors (i.e. every tool panel) in the plain
    # window background and ignores background styling on native widgets, so
    # the content card must stay window-colored (hairline-outlined) and the
    # Finder tint goes on the sidebar instead — lighter than the content in
    # dark mode, darker in light mode, like Finder's source list.
    sidebar = (_blend(window, "#ffffff", 0.055) if dark
               else _blend(window, "#000000", 0.045))
    colors = {
        "window": window,
        "sidebar": sidebar,
        "card": window,
        "text": text,
        "secondary": _blend(text, window, 0.45),
        # The sidebar's "TOOLS" heading: the same grey, held to AA on the
        # sidebar tint (v0.8.x P1B remediation; it measured 4.31).
        "sidebar_label": _readable_secondary(text, window, sidebar, 0.45),
        "accent": accent,
        "selection": accent,
        "selection_text": "#ffffff",
        "hover": _blend(sidebar, text, 0.08),
        "separator": _blend(window, text, 0.14),
        "link": link,
        "is_dark": dark,
    }

    family = _mac_font_family(root)
    return {
        "mode": "aqua",
        "family": family,
        "font_heading": (family, 15, "bold"),
        "font_button": (family, 11),
        "font_body": (family, 13),
        "font_row": (family, 13),
        "font_section": (family, 11, "bold"),
        "font_status": (family, 11),
        "geometry": AQUA_GEOMETRY,
        "min_size": AQUA_MIN_SIZE,
        "colors": colors,
        "metrics": {
            "sidebar_width": 220,
            "row_height": 30,
            "row_padx": 10,
            "row_gap": 2,
            "sidebar_pad": 10,
            "toolbar_height": 44,
            "content_pad": 14,
            "status_pad": (12, 5),
            # Panel composition hints (v0.6.3 MP3 Phase 12). Native aqua
            # buttons, entries and labels are wider and taller than the ACT
            # design's, so a composition accepted on Windows can ask for more
            # width than the content host has here: the MP3 Tool's navigator
            # and job-control rows were cut off, and its metadata entries
            # were squeezed to a few characters. A panel reads these with its
            # own defaults as the fallback; the Windows bundle carries none,
            # so its accepted layout is untouched. Presentation only — what
            # the controls do is the same on every platform.
            "panel_pad": 8,               # the panel's outer margin
            "panel_gap": 4,               # between its bands
            "panel_gap_small": 2,         # between a band and its neighbour row
            "navigator_layout": "stacked",  # Prev/Next/selector over Add/Dup/Remove
            "actions_layout": "stacked",    # primary actions in a column
            "field_entry_width": 8,       # characters; ~10 px each at 13 pt
            "field_label_wrap": 155,      # px; the longest field label folds once
            "field_label_wrap_narrow": 100,  # px; other labels stay near their entry
            "artwork_buttons": "natural",  # Choose/Clear at their native width
            "artwork_gap": 8,             # px between the text fields and artwork
            # v0.6.4 Phase 13 (macOS parity). The two M4B tools measured on
            # the real launcher at the aqua floor: the import band — widened
            # by Clear All Imports on all three multi-Book tools — squeezed
            # the import status bar to one pixel and pushed the output hint
            # (and the Editor's Open Output Folder) past the host; the
            # Editor's seven fields plus artwork left every entry at ~61 px;
            # the Maker's Book-only row and run options ran past the host.
            # Same rule as above: read with Windows defaults, presentation
            # only, the same controls and captions on both platforms.
            "import_band_layout": "compact",  # one line; the output hint yields
            "group_pad": 4,               # px inside the Shared / Book groups
            "field_gap": 6,               # px between neighbouring fields
            "field_columns": 4,           # Editor: seven fields fold to 4 + 3
            "field_label_wrap_short": 110,  # px; a ~200 px caption folds once
            "book_fields_span": "wide",   # Maker: Book-only row under the artwork
            "options_layout": "stacked",  # Maker: custom destination on its own line
            "actions_columns": 2,         # Editor: actions in two columns
            "navigator_layout_one_action": "row",  # a Remove-only navigator fits
            "readback_layout": "compact",  # Editor: facts + status on the read-back line
            "note_wrap": 740,             # px; the Editor's preserve note folds once
            "chapter_rows": 6,            # the chapter editor's request (P1B: was 2, the
                                          # floor it showed one row of); it grows
            # v0.8.x P1B remediation (ACT72-078), measured on the real launcher
            # at 1120x800: a long Book title cut the navigator's counter to
            # "(1 of", the Editor's Chapter Titles box held one line, and the
            # Editor's Source line lost its path and status at the right edge.
            "navigator_heading": "fit",   # the title yields, "(X of Y)" stays whole
            "chapter_floor_rows": 3,      # Editor: chapter rows kept in either density
            "source_line": "fit",         # Editor: Source line fits, full value on hover
            "status_line": "fit",         # Maker: the tight status line fits one line
        },
    }


# ---------------------------------------------------------------------------
# Windows design system (v0.6.0 Drop 1)
# ---------------------------------------------------------------------------

#: Semantic Windows color roles. Panels must read these through the theme
#: bundle (``theme["colors"]["accent"]``) or through an ``ACT.*`` ttk style —
#: never re-declare a hex literal in a panel.
_WINDOWS_COLORS: dict[str, str | bool] = {
    # --- surfaces, back to front -------------------------------------------
    "window": "#0f1319",        # application background
    "sidebar": "#151b24",       # navigation rail
    "surface": "#1a212b",       # primary surface / card
    "elevated": "#212a36",      # elevated surface (popover, log, toolbar)
    "muted": "#17222f",         # muted surface (Shared Metadata group)
    "border": "#2b3542",        # card + control border
    "divider": "#232c38",       # hairline rule inside a surface
    # --- text ---------------------------------------------------------------
    "text": "#e8edf4",          # primary text
    "secondary": "#a3b0c2",     # secondary / supporting text
    "disabled": "#6d7a8c",      # disabled text (>=3:1 on every surface above)
    "inverse": "#0b0f14",       # text drawn on an accent fill
    # --- accent + focus -----------------------------------------------------
    "accent": "#4f8ff7",
    "accent_hover": "#6ba2fa",
    "accent_pressed": "#3a76d8",
    "accent_soft": "#1e3350",   # tinted fill for selected nav rows
    "focus": "#8ab6ff",         # keyboard focus ring, readable on every surface
    "link": "#6ba2fa",
    # --- status -------------------------------------------------------------
    "success": "#4cb782",
    "warning": "#d9a441",
    "danger": "#e0645c",
    "danger_hover": "#ec7a72",
    "danger_pressed": "#c24f48",
    # --- inputs, lists, text areas -----------------------------------------
    "field": "#141a22",
    "field_disabled": "#1a212b",
    "field_border": "#33404f",
    "selection": "#2b5488",
    "selection_text": "#ffffff",
    "selection_inactive": "#243a55",
    # --- scrollbars ---------------------------------------------------------
    "scroll_trough": "#151b24",
    "scroll_thumb": "#39465a",
    "scroll_thumb_hover": "#4a5a72",
    # --- Shared Metadata surface (the drop's distinct batch-wide treatment) --
    "shared_bg": "#17222f",
    "shared_border": "#3a5a80",
    "shared_header": "#9cc2f5",
    # --- meta ---------------------------------------------------------------
    "is_dark": True,
}

#: Spacing, sizing and density tokens. Same rule as the colors: no panel-local
#: magic numbers.
_WINDOWS_METRICS: dict[str, object] = {
    # shell
    # 180, not 232: Phase 2 measured the rail costing the tool panels 110px of
    # content width against the classic shell, which clipped a primary action at
    # the 920x600 minimum. 180 recovers 52px and still leaves ~44px of slack
    # after the longest tool name at 125% scaling (maintainer-approved, Phase 3).
    "sidebar_width": 180,
    "row_height": 34,
    "row_padx": 12,
    "row_gap": 2,
    "sidebar_pad": 10,
    "toolbar_height": 52,
    "content_pad": 16,
    "status_pad": (14, 6),
    "content_max_width": 1180,
    # cards / sections
    "card_pad": 14,
    "card_gap": 12,
    "section_gap": 18,
    # spacing scale
    "gap_xs": 4,
    "gap_sm": 8,
    "gap_md": 12,
    "gap_lg": 18,
    "gap_xl": 26,
    # controls
    "field_pad": (10, 6),
    "button_pad": (14, 7),
    "nav_pad": (12, 8),
    "tab_pad": (16, 8),
    "border_width": 1,
    "focus_width": 1,
    "scroll_width": 13,
    "progress_thickness": 10,
    "tree_row_height": 26,
}

#: Semantic name -> registered ttk style name. Panels should look styles up
#: here (``theme["styles"]["primary_button"]``) so a later rename stays in this
#: module.
_WINDOWS_STYLES: dict[str, str] = {
    # frames / surfaces
    "window": "ACT.Window.TFrame",
    "surface": "ACT.TFrame",
    "card": "ACT.Card.TFrame",
    "elevated": "ACT.Elevated.TFrame",
    "muted": "ACT.Muted.TFrame",
    "shared_surface": "ACT.Shared.TFrame",
    "sidebar": "ACT.Sidebar.TFrame",
    "divider": "ACT.Divider.TFrame",
    "toolbar": "ACT.Toolbar.TFrame",
    # labels
    "label": "ACT.TLabel",
    "title": "ACT.Title.TLabel",
    "heading": "ACT.Heading.TLabel",
    "subheading": "ACT.Subheading.TLabel",
    "section": "ACT.Section.TLabel",
    "secondary_label": "ACT.Secondary.TLabel",
    "status_label": "ACT.Status.TLabel",
    "link_label": "ACT.Link.TLabel",
    "success_label": "ACT.Success.TLabel",
    "warning_label": "ACT.Warning.TLabel",
    "danger_label": "ACT.Danger.TLabel",
    "sidebar_label": "ACT.Sidebar.TLabel",
    "muted_label": "ACT.Muted.TLabel",
    "shared_header": "ACT.SharedHeader.TLabel",
    "shared_label": "ACT.Shared.TLabel",
    "shared_secondary": "ACT.SharedSecondary.TLabel",
    # buttons
    "button": "ACT.TButton",
    "primary_button": "ACT.Primary.TButton",
    "danger_button": "ACT.Danger.TButton",
    "ghost_button": "ACT.Ghost.TButton",
    "nav_button": "ACT.Nav.TButton",
    # inputs
    "entry": "ACT.TEntry",
    "combobox": "ACT.TCombobox",
    "spinbox": "ACT.TSpinbox",
    "checkbutton": "ACT.TCheckbutton",
    "radiobutton": "ACT.TRadiobutton",
    "muted_checkbutton": "ACT.Muted.TCheckbutton",
    "shared_checkbutton": "ACT.Shared.TCheckbutton",
    # containers / indicators
    "labelframe": "ACT.TLabelframe",
    "shared_labelframe": "ACT.Shared.TLabelframe",
    "notebook": "ACT.TNotebook",
    "progressbar": "ACT.Horizontal.TProgressbar",
    "vscrollbar": "ACT.Vertical.TScrollbar",
    "hscrollbar": "ACT.Horizontal.TScrollbar",
    "treeview": "ACT.Treeview",
    "separator": "ACT.TSeparator",
}

#: ``clam`` elements cloned into the live theme under the ACT prefix. vista
#: draws these natively and ignores color options, so a clone is the only way
#: to recolor them without switching the whole application to clam.
_CLONED_ELEMENTS: tuple[str, ...] = (
    "Button.border",
    "Button.focus",
    "Entry.field",
    "Combobox.field",
    "Combobox.downarrow",
    "Spinbox.field",
    "Spinbox.uparrow",
    "Spinbox.downarrow",
    "Checkbutton.indicator",
    "Radiobutton.indicator",
    "Notebook.client",
    "Notebook.tab",
    "Horizontal.Progressbar.trough",
    "Horizontal.Progressbar.pbar",
    "Vertical.Scrollbar.trough",
    "Vertical.Scrollbar.thumb",
    "Vertical.Scrollbar.uparrow",
    "Vertical.Scrollbar.downarrow",
    "Horizontal.Scrollbar.trough",
    "Horizontal.Scrollbar.thumb",
    "Horizontal.Scrollbar.leftarrow",
    "Horizontal.Scrollbar.rightarrow",
    "Treeview.field",
    "Treeitem.indicator",
    "Treeheading.cell",
    "Treeheading.border",
    "Labelframe.border",
    "Separator.separator",
)

_A = WINDOWS_STYLE_PREFIX  # keeps the layout tables readable

#: Layouts for the ACT styles, expressed with the cloned elements above. The
#: shapes are clam's, captured verbatim; only the element names are prefixed.
_ACT_LAYOUTS: dict[str, list] = {
    "ACT.TButton": [
        (f"{_A}.Button.border", {"sticky": "nswe", "border": "1", "children": [
            (f"{_A}.Button.focus", {"sticky": "nswe", "children": [
                ("Button.padding", {"sticky": "nswe", "children": [
                    ("Button.label", {"sticky": "nswe"})]})]})]})],
    "ACT.TEntry": [
        (f"{_A}.Entry.field", {"sticky": "nswe", "border": "1", "children": [
            ("Entry.padding", {"sticky": "nswe", "children": [
                ("Entry.textarea", {"sticky": "nswe"})]})]})],
    "ACT.TCombobox": [
        (f"{_A}.Combobox.downarrow", {"side": "right", "sticky": "ns"}),
        (f"{_A}.Combobox.field", {"sticky": "nswe", "children": [
            ("Combobox.padding", {"sticky": "nswe", "children": [
                ("Combobox.textarea", {"sticky": "nswe"})]})]})],
    "ACT.TSpinbox": [
        (f"{_A}.Spinbox.field", {"side": "top", "sticky": "we", "children": [
            ("null", {"side": "right", "sticky": "", "children": [
                (f"{_A}.Spinbox.uparrow", {"side": "top", "sticky": "e"}),
                (f"{_A}.Spinbox.downarrow", {"side": "bottom", "sticky": "e"})]}),
            ("Spinbox.padding", {"sticky": "nswe", "children": [
                ("Spinbox.textarea", {"sticky": "nswe"})]})]})],
    "ACT.TCheckbutton": [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            (f"{_A}.Checkbutton.indicator", {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})],
    "ACT.TRadiobutton": [
        ("Radiobutton.padding", {"sticky": "nswe", "children": [
            (f"{_A}.Radiobutton.indicator", {"side": "left", "sticky": ""}),
            ("Radiobutton.focus", {"side": "left", "sticky": "", "children": [
                ("Radiobutton.label", {"sticky": "nswe"})]})]})],
    "ACT.TNotebook": [(f"{_A}.Notebook.client", {"sticky": "nswe"})],
    "ACT.TNotebook.Tab": [
        (f"{_A}.Notebook.tab", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.focus", {"side": "top", "sticky": "nswe", "children": [
                    ("Notebook.label", {"side": "top", "sticky": ""})]})]})]})],
    "ACT.Horizontal.TProgressbar": [
        (f"{_A}.Horizontal.Progressbar.trough", {"sticky": "nswe", "children": [
            (f"{_A}.Horizontal.Progressbar.pbar",
             {"side": "left", "sticky": "ns"})]})],
    "ACT.Vertical.TScrollbar": [
        (f"{_A}.Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            (f"{_A}.Vertical.Scrollbar.uparrow", {"side": "top", "sticky": ""}),
            (f"{_A}.Vertical.Scrollbar.downarrow", {"side": "bottom", "sticky": ""}),
            (f"{_A}.Vertical.Scrollbar.thumb", {"sticky": "nswe"})]})],
    "ACT.Horizontal.TScrollbar": [
        (f"{_A}.Horizontal.Scrollbar.trough", {"sticky": "we", "children": [
            (f"{_A}.Horizontal.Scrollbar.leftarrow", {"side": "left", "sticky": ""}),
            (f"{_A}.Horizontal.Scrollbar.rightarrow", {"side": "right", "sticky": ""}),
            (f"{_A}.Horizontal.Scrollbar.thumb", {"sticky": "nswe"})]})],
    "ACT.Treeview": [
        (f"{_A}.Treeview.field", {"sticky": "nswe", "border": "1", "children": [
            ("Treeview.padding", {"sticky": "nswe", "children": [
                ("Treeview.treearea", {"sticky": "nswe"})]})]})],
    "ACT.Treeview.Item": [
        ("Treeitem.padding", {"sticky": "nswe", "children": [
            (f"{_A}.Treeitem.indicator", {"side": "left", "sticky": ""}),
            ("Treeitem.image", {"side": "left", "sticky": ""}),
            ("Treeitem.text", {"sticky": "nswe"})]})],
    "ACT.Treeview.Heading": [
        (f"{_A}.Treeheading.cell", {"sticky": "nswe"}),
        (f"{_A}.Treeheading.border", {"sticky": "nswe", "children": [
            ("Treeheading.padding", {"sticky": "nswe", "children": [
                ("Treeheading.image", {"side": "right", "sticky": ""}),
                ("Treeheading.text", {"sticky": "we"})]})]})],
    "ACT.TLabelframe": [(f"{_A}.Labelframe.border", {"sticky": "nswe"})],
    "ACT.TLabelframe.Label": [
        ("Label.fill", {"sticky": "nswe", "children": [
            ("Label.text", {"sticky": "nswe"})]})],
    "ACT.TSeparator": [(f"{_A}.Separator.separator", {"sticky": "nswe"})],
}

# ttk resolves a style name by stripping leading components, so
# "ACT.Primary.TButton" falls back to plain "TButton" — the *native vista*
# button — unless the variant is given its own layout. Without this the dark
# fill would silently not stick to any variant style.
for _variant, _base in (
    ("ACT.Primary.TButton", "ACT.TButton"),
    ("ACT.Danger.TButton", "ACT.TButton"),
    ("ACT.Ghost.TButton", "ACT.TButton"),
    ("ACT.Nav.TButton", "ACT.TButton"),
    ("ACT.Muted.TCheckbutton", "ACT.TCheckbutton"),
    ("ACT.Shared.TCheckbutton", "ACT.TCheckbutton"),
    ("ACT.Shared.TLabelframe", "ACT.TLabelframe"),
    ("ACT.Shared.TLabelframe.Label", "ACT.TLabelframe.Label"),
):
    _ACT_LAYOUTS[_variant] = _ACT_LAYOUTS[_base]
del _variant, _base


def _windows_fonts(family: str) -> dict[str, tuple]:
    """The Windows type scale. ``heading``/``button`` keep their historical
    values so the bundle stays drop-in compatible with the classic launcher."""
    mono = "Consolas"
    return {
        "title": (family, 17, "bold"),
        "heading": (family, 15, "bold"),
        "subheading": (family, 11, "bold"),
        "section": (family, 9, "bold"),
        "body": (family, 10),
        "body_bold": (family, 10, "bold"),
        "row": (family, 10),
        "small": (family, 9),
        "status": (family, 9),
        "button": (family, 10),
        "mono": (mono, 9),
    }


def _windows_base_theme(style: ttk.Style) -> str:
    """Keep the native Windows base theme so unconverted panels don't change.

    ``vista`` is the real target. ``clam`` is the fallback when this runs on a
    host without it (a monkeypatched-platform test on macOS/Linux, or a Tk
    build without the vista engine) — theme application must never raise just
    because the preferred native theme is missing.
    """
    for name in ("vista", "clam", "default"):
        try:
            style.theme_use(name)
            return name
        except tk.TclError:
            continue
    try:
        return style.theme_use()
    except tk.TclError:
        return "unknown"


def _clone_elements(style: ttk.Style) -> None:
    """Clone the recolorable clam elements into the live theme, once.

    ``element_create`` raises "Duplicate element" on a second call, so a
    repeated ``apply_theme`` (the launcher probes the theme, tests re-apply)
    must swallow that. A genuinely missing source element is also non-fatal:
    the style that needs it simply fails to lay out and is skipped, which the
    tests detect rather than the user.
    """
    try:
        existing = set(style.element_names())
    except tk.TclError:
        existing = set()
    for element in _CLONED_ELEMENTS:
        target = f"{WINDOWS_STYLE_PREFIX}.{element}"
        if target in existing:
            continue
        try:
            style.element_create(target, "from", "clam", element)
        except tk.TclError:
            continue


def _register_windows_styles(
    style: ttk.Style, c: dict, m: dict, f: dict
) -> None:
    """Define every ``ACT.*`` style. No generic style is created or modified."""
    _clone_elements(style)

    for name, layout in _ACT_LAYOUTS.items():
        try:
            style.layout(name, layout)
        except tk.TclError:
            # A missing cloned element on an exotic Tk build: leave the style
            # undefined rather than half-drawn. test_ui_theme asserts the set
            # that must exist on a supported host.
            continue

    # --- surfaces ----------------------------------------------------------
    style.configure("ACT.TFrame", background=c["surface"])
    style.configure("ACT.Window.TFrame", background=c["window"])
    style.configure("ACT.Card.TFrame", background=c["surface"])
    style.configure("ACT.Elevated.TFrame", background=c["elevated"])
    style.configure("ACT.Muted.TFrame", background=c["muted"])
    # The Shared Metadata surface gets its own frame/label/toggle family rather
    # than borrowing the "muted" ones: the two tokens happen to be equal today,
    # and a converted panel must not silently depend on that.
    style.configure("ACT.Shared.TFrame", background=c["shared_bg"])
    style.configure("ACT.Sidebar.TFrame", background=c["sidebar"])
    style.configure("ACT.Toolbar.TFrame", background=c["window"])
    # A 1px hairline: pack/grid this frame with height=1 or width=1.
    style.configure("ACT.Divider.TFrame", background=c["border"])

    # --- labels ------------------------------------------------------------
    style.configure("ACT.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["body"])
    style.configure("ACT.Title.TLabel", background=c["window"],
                    foreground=c["text"], font=f["title"])
    style.configure("ACT.Heading.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["heading"])
    style.configure("ACT.Subheading.TLabel", background=c["surface"],
                    foreground=c["text"], font=f["subheading"])
    style.configure("ACT.Section.TLabel", background=c["surface"],
                    foreground=c["secondary"], font=f["section"])
    style.configure("ACT.Secondary.TLabel", background=c["surface"],
                    foreground=c["secondary"], font=f["body"])
    style.configure("ACT.Status.TLabel", background=c["window"],
                    foreground=c["secondary"], font=f["status"])
    style.configure("ACT.Link.TLabel", background=c["window"],
                    foreground=c["link"], font=f["status"])
    style.configure("ACT.Success.TLabel", background=c["surface"],
                    foreground=c["success"], font=f["body"])
    style.configure("ACT.Warning.TLabel", background=c["surface"],
                    foreground=c["warning"], font=f["body"])
    style.configure("ACT.Danger.TLabel", background=c["surface"],
                    foreground=c["danger"], font=f["body"])
    style.configure("ACT.Sidebar.TLabel", background=c["sidebar"],
                    foreground=c["secondary"], font=f["section"])
    style.configure("ACT.Muted.TLabel", background=c["muted"],
                    foreground=c["text"], font=f["body"])
    style.configure("ACT.SharedHeader.TLabel", background=c["shared_bg"],
                    foreground=c["shared_header"], font=f["subheading"])
    style.configure("ACT.Shared.TLabel", background=c["shared_bg"],
                    foreground=c["text"], font=f["body"])
    style.configure("ACT.SharedSecondary.TLabel", background=c["shared_bg"],
                    foreground=c["secondary"], font=f["small"])
    for name in ("ACT.TLabel", "ACT.Heading.TLabel", "ACT.Subheading.TLabel",
                 "ACT.Secondary.TLabel", "ACT.Muted.TLabel",
                 "ACT.Shared.TLabel", "ACT.SharedSecondary.TLabel"):
        style.map(name, foreground=[("disabled", c["disabled"])])

    # --- buttons -----------------------------------------------------------
    # Secondary (default) button: quiet surface fill, accent focus ring.
    style.configure(
        "ACT.TButton", background=c["elevated"], foreground=c["text"],
        bordercolor=c["border"], lightcolor=c["elevated"],
        darkcolor=c["elevated"], focuscolor=c["focus"], font=f["button"],
        padding=m["button_pad"], relief="flat", borderwidth=m["border_width"],
        anchor="center",
    )
    style.map(
        "ACT.TButton",
        background=[("disabled", c["surface"]), ("pressed", c["border"]),
                    ("active", c["border"]), ("selected", c["accent_soft"])],
        foreground=[("disabled", c["disabled"])],
        bordercolor=[("focus", c["focus"]), ("active", c["field_border"])],
        lightcolor=[("pressed", c["border"]), ("active", c["border"])],
        darkcolor=[("pressed", c["border"]), ("active", c["border"])],
    )
    # Primary action.
    style.configure(
        "ACT.Primary.TButton", background=c["accent"], foreground=c["inverse"],
        bordercolor=c["accent"], lightcolor=c["accent"], darkcolor=c["accent"],
        focuscolor=c["inverse"], font=f["button"], padding=m["button_pad"],
        relief="flat", borderwidth=m["border_width"], anchor="center",
    )
    style.map(
        "ACT.Primary.TButton",
        background=[("disabled", c["surface"]), ("pressed", c["accent_pressed"]),
                    ("active", c["accent_hover"])],
        foreground=[("disabled", c["disabled"])],
        bordercolor=[("disabled", c["border"]), ("focus", c["focus"]),
                     ("pressed", c["accent_pressed"]),
                     ("active", c["accent_hover"])],
        lightcolor=[("pressed", c["accent_pressed"]), ("active", c["accent_hover"])],
        darkcolor=[("pressed", c["accent_pressed"]), ("active", c["accent_hover"])],
    )
    # Destructive action (Clear All Tags, Remove Series Numbering, ...).
    style.configure(
        "ACT.Danger.TButton", background=c["surface"], foreground=c["danger"],
        bordercolor=c["danger"], lightcolor=c["surface"], darkcolor=c["surface"],
        focuscolor=c["focus"], font=f["button"], padding=m["button_pad"],
        relief="flat", borderwidth=m["border_width"], anchor="center",
    )
    style.map(
        "ACT.Danger.TButton",
        background=[("disabled", c["surface"]), ("pressed", c["danger_pressed"]),
                    ("active", c["danger"])],
        foreground=[("disabled", c["disabled"]), ("pressed", c["selection_text"]),
                    ("active", c["selection_text"])],
        bordercolor=[("disabled", c["border"]), ("focus", c["focus"]),
                     ("pressed", c["danger_pressed"]), ("active", c["danger_hover"])],
        lightcolor=[("pressed", c["danger_pressed"]), ("active", c["danger"])],
        darkcolor=[("pressed", c["danger_pressed"]), ("active", c["danger"])],
    )
    # Borderless button for toolbars / inline actions.
    style.configure(
        "ACT.Ghost.TButton", background=c["window"], foreground=c["secondary"],
        bordercolor=c["window"], lightcolor=c["window"], darkcolor=c["window"],
        focuscolor=c["focus"], font=f["button"], padding=m["button_pad"],
        relief="flat", borderwidth=0, anchor="center",
    )
    style.map(
        "ACT.Ghost.TButton",
        background=[("disabled", c["window"]), ("pressed", c["surface"]),
                    ("active", c["surface"])],
        foreground=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"])],
        lightcolor=[("pressed", c["surface"]), ("active", c["surface"])],
        darkcolor=[("pressed", c["surface"]), ("active", c["surface"])],
    )
    # Sidebar navigation row. The launcher marks the active tool with the
    # standard ttk ``selected`` state flag rather than a second style.
    style.configure(
        "ACT.Nav.TButton", background=c["sidebar"], foreground=c["secondary"],
        bordercolor=c["sidebar"], lightcolor=c["sidebar"],
        darkcolor=c["sidebar"], focuscolor=c["focus"], font=f["row"],
        padding=m["nav_pad"], relief="flat", borderwidth=0, anchor="w",
    )
    style.map(
        "ACT.Nav.TButton",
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

    # --- text inputs -------------------------------------------------------
    style.configure(
        "ACT.TEntry", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"],
        bordercolor=c["field_border"], lightcolor=c["field"],
        darkcolor=c["field"], insertcolor=c["text"], padding=m["field_pad"],
        borderwidth=m["border_width"], relief="flat",
        selectbackground=c["selection"], selectforeground=c["selection_text"],
    )
    style.map(
        "ACT.TEntry",
        fieldbackground=[("disabled", c["field_disabled"]),
                         ("readonly", c["field_disabled"])],
        foreground=[("disabled", c["disabled"])],
        bordercolor=[("focus", c["focus"]), ("hover", c["border"])],
        lightcolor=[("focus", c["focus"])],
        darkcolor=[("focus", c["focus"])],
    )
    style.configure(
        "ACT.TCombobox", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"], bordercolor=c["field_border"],
        lightcolor=c["field"], darkcolor=c["field"], arrowcolor=c["secondary"],
        arrowsize=13, padding=m["field_pad"], borderwidth=m["border_width"],
        relief="flat", selectbackground=c["selection"],
        selectforeground=c["selection_text"], insertcolor=c["text"],
    )
    style.map(
        "ACT.TCombobox",
        fieldbackground=[("disabled", c["field_disabled"]),
                         ("readonly", c["field"])],
        foreground=[("disabled", c["disabled"])],
        arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"]), ("active", c["border"])],
        lightcolor=[("focus", c["focus"])],
        darkcolor=[("focus", c["focus"])],
    )
    style.configure(
        "ACT.TSpinbox", fieldbackground=c["field"], background=c["field"],
        foreground=c["text"], bordercolor=c["field_border"],
        lightcolor=c["field"], darkcolor=c["field"], arrowcolor=c["secondary"],
        arrowsize=12, padding=m["field_pad"], borderwidth=m["border_width"],
        relief="flat", insertcolor=c["text"],
        selectbackground=c["selection"], selectforeground=c["selection_text"],
    )
    style.map(
        "ACT.TSpinbox",
        fieldbackground=[("disabled", c["field_disabled"])],
        foreground=[("disabled", c["disabled"])],
        arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
        bordercolor=[("focus", c["focus"])],
        lightcolor=[("focus", c["focus"])],
        darkcolor=[("focus", c["focus"])],
    )

    # --- toggles -----------------------------------------------------------
    for name, surface in (("ACT.TCheckbutton", c["surface"]),
                          ("ACT.Muted.TCheckbutton", c["muted"]),
                          ("ACT.Shared.TCheckbutton", c["shared_bg"]),
                          ("ACT.TRadiobutton", c["surface"])):
        style.configure(
            name, background=surface, foreground=c["text"], font=f["body"],
            focuscolor=c["focus"], indicatorbackground=c["field"],
            indicatorforeground=c["accent"], indicatormargin=(0, 0, 8, 0),
            bordercolor=c["field_border"], lightcolor=c["field"],
            darkcolor=c["field"], padding=(0, 3),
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

    # --- grouping containers ----------------------------------------------
    style.configure("ACT.TLabelframe", background=c["surface"],
                    bordercolor=c["border"], lightcolor=c["surface"],
                    darkcolor=c["surface"], borderwidth=m["border_width"],
                    relief="solid", padding=m["card_pad"])
    style.configure("ACT.TLabelframe.Label", background=c["surface"],
                    foreground=c["secondary"], font=f["section"])
    # The Shared Metadata surface: muted accent fill, accent border, accent
    # header — the batch-wide treatment this drop must make visibly distinct.
    style.configure("ACT.Shared.TLabelframe", background=c["shared_bg"],
                    bordercolor=c["shared_border"], lightcolor=c["shared_bg"],
                    darkcolor=c["shared_bg"], borderwidth=m["border_width"],
                    relief="solid", padding=m["card_pad"])
    style.configure("ACT.Shared.TLabelframe.Label", background=c["shared_bg"],
                    foreground=c["shared_header"], font=f["subheading"])

    # --- notebook (Summary / Details specimen in Phase 3) ------------------
    style.configure("ACT.TNotebook", background=c["surface"],
                    bordercolor=c["border"], lightcolor=c["surface"],
                    darkcolor=c["surface"], borderwidth=0,
                    tabmargins=(0, 0, 0, 0))
    style.configure("ACT.TNotebook.Tab", background=c["surface"],
                    foreground=c["secondary"], font=f["body"],
                    padding=m["tab_pad"], bordercolor=c["border"],
                    lightcolor=c["surface"], darkcolor=c["surface"],
                    focuscolor=c["focus"], borderwidth=0)
    style.map(
        "ACT.TNotebook.Tab",
        background=[("selected", c["elevated"]), ("active", c["elevated"])],
        foreground=[("selected", c["text"]), ("active", c["text"]),
                    ("disabled", c["disabled"])],
        lightcolor=[("selected", c["elevated"]), ("active", c["elevated"])],
        darkcolor=[("selected", c["elevated"]), ("active", c["elevated"])],
    )

    # --- progress / scrollbars --------------------------------------------
    style.configure("ACT.Horizontal.TProgressbar",
                    background=c["accent"], troughcolor=c["field"],
                    bordercolor=c["border"], lightcolor=c["accent"],
                    darkcolor=c["accent"], borderwidth=0,
                    thickness=m["progress_thickness"])
    for name in ("ACT.Vertical.TScrollbar", "ACT.Horizontal.TScrollbar"):
        style.configure(name, background=c["scroll_thumb"],
                        troughcolor=c["scroll_trough"],
                        bordercolor=c["scroll_trough"],
                        lightcolor=c["scroll_thumb"],
                        darkcolor=c["scroll_thumb"],
                        arrowcolor=c["secondary"], borderwidth=0,
                        arrowsize=m["scroll_width"], gripcount=0,
                        width=m["scroll_width"])
        style.map(
            name,
            background=[("disabled", c["scroll_trough"]),
                        ("pressed", c["accent"]),
                        ("active", c["scroll_thumb_hover"])],
            arrowcolor=[("disabled", c["disabled"]), ("active", c["text"])],
            lightcolor=[("active", c["scroll_thumb_hover"])],
            darkcolor=[("active", c["scroll_thumb_hover"])],
        )

    # --- treeview ----------------------------------------------------------
    style.configure("ACT.Treeview", background=c["field"],
                    fieldbackground=c["field"], foreground=c["text"],
                    bordercolor=c["field_border"], lightcolor=c["field"],
                    darkcolor=c["field"], borderwidth=m["border_width"],
                    relief="flat", font=f["row"],
                    rowheight=m["tree_row_height"])
    style.map("ACT.Treeview",
              background=[("selected", c["selection"])],
              foreground=[("selected", c["selection_text"]),
                          ("disabled", c["disabled"])])
    style.configure("ACT.Treeview.Heading", background=c["elevated"],
                    foreground=c["secondary"], font=f["section"],
                    bordercolor=c["border"], lightcolor=c["elevated"],
                    darkcolor=c["elevated"], relief="flat",
                    padding=(m["gap_sm"], m["gap_xs"]))
    style.map("ACT.Treeview.Heading",
              background=[("active", c["border"])],
              foreground=[("active", c["text"])])

    # --- separator ---------------------------------------------------------
    style.configure("ACT.TSeparator", background=c["border"])


def _apply_windows(root: tk.Tk, style: ttk.Style) -> dict:
    """Explicit Windows branch: native base theme + the ACT dark design system.

    This registers styles and returns tokens. It deliberately changes nothing
    that an existing widget already renders with, so a panel that has not been
    converted looks exactly as it did before this branch existed.
    """
    base = _windows_base_theme(style)
    family = _classic_font_family("win32")
    colors = dict(_WINDOWS_COLORS)
    metrics = dict(_WINDOWS_METRICS)
    fonts = _windows_fonts(family)

    _register_windows_styles(style, colors, metrics, fonts)

    return {
        "mode": "windows",
        "base_theme": base,
        "family": family,
        # Kept at their historical values so the bundle stays a drop-in
        # replacement for the classic one until the shell is converted.
        "font_heading": (family, 15, "bold"),
        "font_button": (family, 11),
        "font_body": fonts["body"],
        "font_row": fonts["row"],
        "font_section": fonts["section"],
        "font_status": fonts["status"],
        "fonts": fonts,
        "geometry": DEFAULT_GEOMETRY,
        "min_size": MIN_SIZE,
        "colors": colors,
        "metrics": metrics,
        "styles": dict(_WINDOWS_STYLES),
        "style_prefix": WINDOWS_STYLE_PREFIX,
    }


#: Role -> (background token, foreground token) for classic Tk widgets.
_TK_WIDGET_ROLES: dict[str, tuple[str, str]] = {
    "window": ("window", "text"),
    "surface": ("surface", "text"),
    "elevated": ("elevated", "text"),
    "muted": ("muted", "text"),
    "sidebar": ("sidebar", "text"),
    "shared": ("shared_bg", "text"),
    "field": ("field", "text"),
    "list": ("field", "text"),
    "text": ("field", "text"),
    "log": ("elevated", "secondary"),
    "canvas": ("surface", "text"),
    "divider": ("border", "text"),
}


def style_tk_widget(widget, theme: dict, role: str = "surface", **overrides):
    """Apply the theme's tokens to a classic Tk widget ttk cannot style.

    ``Canvas``, ``Listbox``, ``Text``, ``Frame`` and friends are not ttk
    widgets, so scroll regions, log boxes and chapter editors have to be
    colored by hand. This is the one sanctioned way to do that — panels must
    not carry their own hex literals.

    Options the widget does not support are dropped, so the same call works
    for a ``Canvas`` (no ``foreground``) and a ``Text`` (no
    ``selectborderwidth`` concerns). ``overrides`` win over the role defaults.

    A no-op on any theme without a color bundle (macOS aqua chrome has its own
    palette; the Linux/other classic branch has none), so a panel may call it
    unconditionally.

    Returns the option dict that was applied, which is ``{}`` on a no-op.
    """
    if role not in _TK_WIDGET_ROLES:
        raise ValueError(
            f"unknown ui_theme role {role!r}; "
            f"expected one of {sorted(_TK_WIDGET_ROLES)}"
        )
    colors = (theme or {}).get("colors")
    if not colors or theme.get("mode") != "windows":
        return {}

    bg_key, fg_key = _TK_WIDGET_ROLES[role]
    opts = {
        "background": colors[bg_key],
        "foreground": colors[fg_key],
        "highlightbackground": colors["border"],
        "highlightcolor": colors["focus"],
        "highlightthickness": 0,
        "borderwidth": 0,
        "relief": "flat",
        "insertbackground": colors["text"],
        "selectbackground": colors["selection"],
        "selectforeground": colors["selection_text"],
        "inactiveselectbackground": colors["selection_inactive"],
        "disabledforeground": colors["disabled"],
        "troughcolor": colors["scroll_trough"],
        "activebackground": colors["elevated"],
        "activeforeground": colors["text"],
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


#: Tk 9 delivers a two-finger trackpad scroll as ``<TouchpadScroll>`` (TIP 684), not ``<MouseWheel>``. Tk 8.6 (Windows)
#: has no such event and rejects a binding to it, so every use is guarded by the *running* Tk version (v0.8.x P1B).
TOUCHPAD_SCROLL = "<TouchpadScroll>"


def touchpad_scroll_supported() -> bool:
    """True when the running Tk sends trackpad scrolls as ``<TouchpadScroll>`` (Tk 9 and later)."""
    return tk.TkVersion >= 9.0


def is_aqua(widget) -> bool:
    """True when *widget* is drawn by Tk's native macOS windowing system (``tk windowingsystem`` is ``aqua``)."""
    try:
        return str(widget.tk.call("tk", "windowingsystem")) == "aqua"
    except (tk.TclError, AttributeError):
        return False


def height_in_minimum_window(panel, height: int) -> int:
    """The height *panel* has when its window is at the window's own minimum size (v0.8.2 Revision 51).

    Its live height less what the window has grown by above that minimum: the launcher's chrome around a tool panel does
    not change with the window, so this is the panel's height at the platform minimum (``AQUA_MIN_SIZE`` on macOS). A
    panel not laid out yet, or in a window that declares no minimum, is judged at *height* itself.
    """
    try:
        top = panel.winfo_toplevel()
        minimum = int(top.wm_minsize()[1])
        live, window = int(panel.winfo_height()), int(top.winfo_height())
    except (tk.TclError, AttributeError, TypeError, ValueError, IndexError):
        return height
    if minimum <= 1 or live <= 1 or window <= 1:
        return height
    return live - max(0, window - minimum)


def wheel_units(delta: int) -> int:
    """Units to scroll for one ``<MouseWheel>`` event: Windows' ±120 steps by their count, a smaller (macOS) delta by
    its sign only, so a small delta never rounds to no movement and never jumps by its raw size."""
    delta = int(delta)
    if abs(delta) >= 120:
        return int(-delta / 120)  # the Windows formula exactly
    return -1 if delta > 0 else (1 if delta < 0 else 0)


def _native_touchpad_class(widget) -> bool:
    """True when *widget*'s own Tk class already scrolls it by trackpad (Tk 9's Text, Listbox and Treeview)."""
    try:
        return bool(widget.tk.call("bind", widget.winfo_class(), TOUCHPAD_SCROLL))
    except (tk.TclError, AttributeError):
        return False


def scroll_by_touchpad(target, event) -> bool:
    """Scroll *target* vertically by one ``<TouchpadScroll>`` event, as precisely as the widget allows. True if it moved.

    Tk packs both axes into ``%D``; ``tk::PreciseScrollDeltas`` (Tk's own decoder, the one its Text binding uses) turns it
    into pixels. A Text scrolls by those pixels, exactly as Tk's class binding does. A Canvas or Listbox has no pixel unit
    in Tk 9.0, so it moves by the same distance as a fraction of its whole scrollable height. Never raises.
    """
    try:
        _dx, dy = (int(float(value)) for value in
                   target.tk.splitlist(target.tk.call("tk::PreciseScrollDeltas", event.delta)))
    except (tk.TclError, ValueError, TypeError, AttributeError):
        return False
    if not dy:
        return False
    try:
        target.tk.call(target._w, "yview", "scroll", -dy, "pixels")
        return True
    except tk.TclError:
        pass
    try:
        first, last = (float(value) for value in target.yview())
        span = last - first
        if span <= 0.0 or span >= 1.0:
            return False  # everything is already visible
        whole = max(1, target.winfo_height()) / span
        target.yview_moveto(min(1.0, max(0.0, first - dy / whole)))
        return True
    except (tk.TclError, ValueError, ZeroDivisionError):
        return False


def enable_mousewheel(scroll_target, hover_region=None):
    """Make wheel + two-finger trackpad scroll work while the pointer is anywhere
    over hover_region (defaults to scroll_target). scroll_target must support
    yview_scroll (a Canvas, Listbox, or Text)."""
    hover_region = hover_region or scroll_target

    def _on_mousewheel(event):
        # Sign-only scrolling is correct on both macOS raw deltas and the
        # Windows ±120 convention.
        if getattr(event, "delta", 0):
            scroll_target.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def _on_touchpad(event):
        # Tk 9's Text, Listbox and Treeview classes scroll themselves by trackpad, and the class binding runs before
        # this "all" one: scrolling again here would move them twice. Only the pointer over something else in the
        # region (a label, a frame, a canvas) needs this.
        widget = getattr(event, "widget", None)
        if widget is scroll_target or _native_touchpad_class(widget):
            return
        scroll_by_touchpad(scroll_target, event)

    # Tk 8.6 (Windows) has one sequence to own; Tk 9 has the trackpad's as well.
    handlers = {"<MouseWheel>": _on_mousewheel}
    if touchpad_scroll_supported():
        handlers[TOUCHPAD_SCROLL] = _on_touchpad

    # The launcher runs every tool in one root, so "all" holds a single
    # <MouseWheel> slot that all hover regions take turns owning. A region may
    # therefore only ever give back the binding it still holds: the script Tk
    # installs names this region's own registered callback, which makes it a
    # self-describing ownership token. If another region has since been entered
    # the script no longer matches, and this one leaves the wheel alone.
    # (Tk 9: the <TouchpadScroll> slot is owned and given back the same way.)
    owned_scripts: dict[str, str] = {}

    def _claim():
        for sequence, handler in handlers.items():
            scroll_target.bind_all(sequence, handler)
            owned_scripts[sequence] = hover_region.tk.call("bind", "all", sequence)

    def _release():
        if not owned_scripts:
            return
        for sequence, owned_script in list(owned_scripts.items()):
            try:
                if hover_region.tk.call("bind", "all", sequence) == owned_script:
                    hover_region.tk.call("bind", "all", sequence, "")
            except tk.TclError:
                pass  # the interpreter is already going away — nothing left to own
        owned_scripts.clear()

    def _on_enter(_event):
        _claim()

    def _on_leave(detail):
        # Tk fires <Leave detail=NotifyInferior> when the pointer merely
        # crosses into a CHILD widget of hover_region — the pointer is still
        # over the region, so tearing the binding down there would break
        # scroll over the form's own controls.
        if detail == "NotifyInferior":
            return
        _release()

    hover_region.bind("<Enter>", _on_enter, add="+")
    # A region can stop being hovered without ever seeing <Leave>: switching
    # tools unmaps it out from under the pointer and closing one destroys it
    # outright. Both used to strand this region's binding on the shared root —
    # scrolling the tool the user just left, and, once the widget was gone,
    # firing at a Tcl command that no longer existed on every wheel tick.
    hover_region.bind("<Unmap>", lambda _event: _release(), add="+")
    hover_region.bind("<Destroy>", lambda _event: _release(), add="+")
    # tkinter's bind() never substitutes the crossing detail (%d is absent
    # from Misc._subst_format_str, so event.detail does not exist), so the
    # Leave side must be bound at the Tcl level to see NotifyInferior.
    leave_cb = hover_region.register(_on_leave)
    hover_region.tk.call(
        "bind", hover_region._w, "<Leave>", "+%s %%d" % leave_cb
    )


# ---------------------------------------------------------------------------
# Text that must fit a width (v0.8.x P1B remediation, ACT72-078)
# ---------------------------------------------------------------------------
#
# A Tk label given less room than its text needs cuts the text at the edge,
# whatever its anchor -- which is how a Book counter became "(1 of" and a
# source path lost its status. These choose what to keep instead: the part
# that must stay whole (a counter, a status) is kept, the rest yields behind
# an ellipsis. Pure: *measure* is the label's own font (``Font.measure``), so
# the rule is tested without a display. A width of 1 or less means "not laid
# out yet" and the text comes back whole.

ELLIPSIS = "\u2026"


def _longest(count: int, fits) -> int:
    """The largest ``k`` in ``0..count`` with ``fits(k)`` true (``fits`` is monotone)."""
    low, high = 0, count
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low


def label_font(label) -> tkfont.Font:
    """The font a ttk label draws its text in (its style's, else Tk's default), for measuring that text."""
    described = ttk.Style(label).lookup(str(label.cget("style")) or "TLabel", "font")
    return tkfont.Font(font=described or "TkDefaultFont")


def text_room(label, measure) -> int:
    """The width a label really has for its text: its width less its own padding.

    A ttk label draws its text inside padding of its own (2 pt a side on Aqua,
    measured), so text fitted to the whole widget width lost the end of its
    last glyph (the output-folder hint's final "s"). The padding is read from
    the label itself: its request less what its text, or its ``-width`` in
    average characters, needs.
    """
    width = label.winfo_width()
    if width <= 1:
        return width
    try:
        chars = int(str(label.cget("width")) or 0)
        shown = str(label.cget("text"))
    except (tk.TclError, ValueError):
        return width
    natural = measure("0") * chars if chars > 0 else measure(shown)
    return max(1, width - max(0, label.winfo_reqwidth() - natural))


def fit_end(text: str, width: int, measure, *, suffix: str = "") -> str:
    """*text* then *suffix*, or as much of *text* as fits, an ellipsis, then *suffix* whole."""
    whole = text + suffix
    if width <= 1 or measure(whole) <= width:
        return whole
    keep = _longest(len(text), lambda k: measure(text[:k].rstrip() + ELLIPSIS + suffix) <= width)
    return text[:keep].rstrip() + ELLIPSIS + suffix


def fit_middle(text: str, width: int, measure, *, prefix: str = "", suffix: str = "") -> str:
    """*prefix* + *text* + *suffix*, or with the middle of *text* replaced by an ellipsis so it fits.

    The start and the end of *text* are kept in equal measure (the end of a path
    names the folder, its start where it lives). At the least, *text* becomes the
    ellipsis alone; whether that fits is the caller's to judge.
    """
    whole = prefix + text + suffix
    if width <= 1 or measure(whole) <= width:
        return whole

    def shown(k: int) -> str:
        head, tail = (k + 1) // 2, k // 2
        return prefix + text[:head] + ELLIPSIS + (text[len(text) - tail:] if tail else "") + suffix

    return shown(_longest(len(text) - 1, lambda k: measure(shown(k)) <= width))


class HoverText:
    """The whole of a shortened label, shown while the pointer rests on it (ACT72-078).

    A label that elides its text must still give the full value. *full* returns
    it; nothing appears when the label already shows all of it. A borderless
    window beside the pointer, built on the main thread from the label's own
    events and gone on Leave, a press or the label's destruction.
    """

    DELAY_MS = 500
    WRAP = 640

    def __init__(self, widget, full, *, colors: tuple[str, str] = ("#ffffe1", "#000000")) -> None:
        self.widget = widget
        self._full = full
        self._colors = colors
        self._after: str | None = None
        self.window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def text(self) -> str:
        """The full value, or ``""`` when the label already shows it."""
        try:
            full = str(self._full())
            shown = str(self.widget.cget("text"))
        except tk.TclError:
            return ""
        return "" if full == shown else full

    def _schedule(self, _event=None) -> None:
        self._cancel()
        try:
            self._after = self.widget.after(self.DELAY_MS, self.show)
        except tk.TclError:
            self._after = None

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def show(self) -> None:
        self._after = None
        text = self.text()
        if not text or self.window is not None:
            return
        try:
            x = self.widget.winfo_pointerx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
            window = tk.Toplevel(self.widget)
            window.wm_overrideredirect(True)
            background, foreground = self._colors
            tk.Label(window, text=text, justify="left", wraplength=self.WRAP, padx=6, pady=3,
                     background=background, foreground=foreground, relief="solid", borderwidth=1).pack()
            window.wm_geometry(f"+{x}+{y}")
        except tk.TclError:
            return
        self.window = window

    def hide(self, _event=None) -> None:
        self._cancel()
        window, self.window = self.window, None
        if window is not None:
            try:
                window.destroy()
            except tk.TclError:
                pass


class ProgressIndicator:
    """A ttk.Progressbar plus a counter/percentage label, shared by all tools.

    MAIN-THREAD ONLY: every method here touches Tk widgets, so workers must
    never call them directly. A worker enqueues e.g. ``("progress", (done,
    total))`` on its tool's existing queue and the main-thread drain loop
    calls ``update`` — the same path that feeds the tool's Log box.

    ``self.frame`` is the widget to pack/grid into the tool's layout.
    """

    def __init__(self, parent, *, length: int = 240):
        self.frame = ttk.Frame(parent)
        self.bar = ttk.Progressbar(
            self.frame, mode="determinate", length=length
        )
        self.bar.pack(side="left", fill="x", expand=True)
        self.label = ttk.Label(self.frame, text="", width=14, anchor="e")
        self.label.pack(side="left", padx=(6, 0))
        self._indeterminate = False

    def _stop_indeterminate(self) -> None:
        if self._indeterminate:
            self.bar.stop()
            self.bar.configure(mode="determinate")
            self._indeterminate = False

    def update(self, done, total) -> None:
        """Show determinate progress: done/total items and a percentage."""
        self._stop_indeterminate()
        total = max(1, int(total))
        done = min(max(0, int(done)), total)
        self.bar.configure(maximum=total, value=done)
        pct = round(100 * done / total)
        self.label.configure(text=f"{done}/{total}  {pct}%")

    def set_indeterminate(self, text: str = "Working…") -> None:
        """Animate the bar when no meaningful total exists."""
        if not self._indeterminate:
            self.bar.configure(mode="indeterminate")
            self.bar.start(60)
            self._indeterminate = True
        self.label.configure(text=text)

    def reset(self) -> None:
        """Return to the idle state (empty bar, blank label)."""
        self._stop_indeterminate()
        self.bar.configure(maximum=100, value=0)
        self.label.configure(text="")

    def finish(self) -> None:
        """End-of-run cleanup: a still-animating indeterminate bar resets to
        idle; a determinate bar keeps its final value on screen."""
        if self._indeterminate:
            self.reset()


def apply_theme(root: tk.Tk, style: ttk.Style, *,
                platform: str | None = None) -> dict:
    """Apply the platform theme and return the resolved fonts/colors/metrics.

    The launcher builds its widgets exclusively from this dict. Each platform
    is routed explicitly — Windows is never inferred from "not macOS":

    - ``darwin`` -> ``mode="aqua"``  (Finder chrome palette + metrics)
    - ``win32``  -> ``mode="windows"`` (dark tokens + ACT ttk styles)
    - otherwise  -> ``mode="classic"`` (``colors``/``metrics`` are ``None``)

    Every mode returns the same bundle keys the launcher already reads, so a
    caller written against the classic bundle keeps working.

    ``platform`` names the branch explicitly; it defaults to the host's
    ``sys.platform``. It is the one sanctioned way to ask for another
    platform's *presentation* — a test that wants the Windows bundle on a Mac
    passes ``platform="win32"`` here instead of rewriting ``sys.platform``,
    which would also tell every real subprocess it was on Windows.
    """
    branch = sys.platform if platform is None else platform
    if branch == "darwin":
        return _apply_darwin(root, style)
    if branch == "win32":
        return _apply_windows(root, style)
    return _apply_classic(root, style, branch)
