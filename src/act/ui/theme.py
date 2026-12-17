"""Platform-aware theming of the launcher's shell: the window around the tools.

``apply_theme(root, style)`` is the single place the shell's theme, fonts,
colors and metrics come from, so the platform split stays auditable in one
file:

- **darwin** — the native ``aqua`` ttk theme (real macOS controls in every
  tool panel, automatic light/dark adaptation) plus a Finder-style palette
  resolved from macOS *semantic* system colors (window background, the user's
  accent color for selection, label/link colors). aqua cannot recolor
  native-drawn ttk buttons, so the launcher builds its sidebar chrome from
  classic tk widgets using the ``colors`` dict returned here.
- **win32** — ``mode="windows"``: the ``vista`` base theme is *kept*, so every
  generic ttk style renders natively, and the dark shell is layered on top as a
  few ``ACT``-namespaced ttk styles plus its colors, metrics and fonts: the
  navigation rail, the header strip, the card's hairline and the status bar.
- **everything else** — the historical classic look: ``clam`` +
  TkDefaultFont, ``colors``/``metrics`` ``None``.

What is *inside* the window is not themed here. Every tool panel and app-owned
dialog draws from ``act.ui.appearance``'s Light/Dark bundle (since v0.6.6), and
what their widgets do is ``act.ui.widgets``. Until v0.9.0 P05-F this module
also registered a second, Windows-only catalogue of every control (``ACT.TEntry``,
``ACT.Treeview``, ...) that no widget had used since then, and held the widget
behaviour. Two things here still reach the panels: the window sizes, and the
aqua bundle's composition hints (``metrics``).

Fonts on macOS use ``.AppleSystemUIFont`` (San Francisco); see
``appearance.mac_font_family``.

Alpha-based semantic colors (separators, secondary labels) flatten to their
base color through ``winfo_rgb``, so those shades are computed blends instead.

Why the two Windows shell buttons clone ``clam`` elements
---------------------------------------------------------
``vista`` draws buttons with native Windows theme parts that ignore
``-background`` and ``-foreground``. Switching the whole application to ``clam``
*would* recolor, but it would also restyle every generic widget. So the base
theme stays ``vista`` and the two elements a flat shell button needs are cloned
into it under an ``ACT.`` prefix (``ttk::style element create ACT.Button.border
from clam Button.border``). Generic ``TButton``/``TEntry``/``Treeview``/... are
never touched. ``tests/ui/test_ui_theme.py`` asserts that isolation.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from act.ui import appearance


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
#: Nothing outside the prefix is created, redefined or configured, so every
#: generic style keeps its native vista rendering.
WINDOWS_STYLE_PREFIX = "ACT"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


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


def aqua_footer_colors(widget: tk.Misc) -> dict[str, str]:
    """The darwin footer's colours in the appearance its window shows now (ACT72-081, owner-approved).

    Tk Aqua fills each native ``ttk.Button``'s rectangle with the window colour of the window's *current* appearance -- the
    app's Light/Dark choice, which ``appearance.apply_native_appearance`` sets on the window -- and no ttk style reaches that
    fill (measured). The rest of the shell keeps the colours :func:`apply_theme` resolved from the system at start; the footer,
    which holds the two native buttons, takes the window colour resolved now, so the buttons sit on their own colour in
    either appearance. The status text and the link use the shell's own formulas, held to WCAG AA on that colour (Light's
    system link colour measured 4.45:1 on Light's window colour). In a Dark window these are exactly the shell's Dark
    palette (:func:`_apply_darwin`).
    """
    window = _resolve_color(widget, "systemWindowBackgroundColor", "#ececec")
    text = _resolve_color(widget, "systemLabelColor", "#000000")
    link = _resolve_color(widget, "systemLinkColor", "#0068da")
    return {
        "window": window,
        "secondary": _readable_secondary(text, window, window, 0.45),
        # The link, moved toward the label colour only as far as AA needs (Light: 1 %).
        "link": _readable_secondary(text, link, window, 1.0),
    }


# ---------------------------------------------------------------------------
# branches
# ---------------------------------------------------------------------------


def _apply_classic(root: tk.Tk, style: ttk.Style, platform: str) -> dict:
    """Reproduce today's exact look (vista/Segoe UI on Windows, clam elsewhere)."""
    try:
        style.theme_use("vista" if platform == "win32" else "clam")
    except tk.TclError:
        pass
    family = appearance.classic_font_family(platform)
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

    family = appearance.mac_font_family(root)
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
# The Windows shell (v0.6.0 Drop 1; trimmed to what the shell draws in v0.9.0 P05-F)
# ---------------------------------------------------------------------------


#: The shell's colour roles, read through the bundle (``theme["colors"]["window"]``) or an ``ACT.*`` style, never
#: re-declared as a literal.
_WINDOWS_COLORS: dict[str, str | bool] = {
    "window": "#0f1319",        # application background
    "sidebar": "#151b24",       # navigation rail
    "surface": "#1a212b",       # primary surface / card
    "elevated": "#212a36",      # elevated surface (popover, log, toolbar)
    "border": "#2b3542",        # card + control border
    "text": "#e8edf4",          # primary text
    "secondary": "#a3b0c2",     # secondary / supporting text
    "disabled": "#6d7a8c",      # disabled text (>=3:1 on every surface above)
    "accent_soft": "#1e3350",   # tinted fill for selected nav rows
    "focus": "#8ab6ff",         # keyboard focus ring, readable on every surface
    "danger": "#e0645c",
    "selection": "#2b5488",
    "selection_text": "#ffffff",
    "selection_inactive": "#243a55",
    "scroll_trough": "#151b24",
    "is_dark": True,
}


#: The shell's spacing and sizing tokens. Same rule as the colors.
_WINDOWS_METRICS: dict[str, object] = {
    # 180, not 232: Phase 2 measured the rail costing the tool panels 110px of
    # content width against the classic shell, which clipped a primary action at
    # the 920x600 minimum. 180 recovers 52px and still leaves ~44px of slack
    # after the longest tool name at 125% scaling (maintainer-approved, Phase 3).
    "sidebar_width": 180,
    "row_padx": 12,
    "row_gap": 2,
    "sidebar_pad": 10,
    "content_pad": 16,
    "status_pad": (14, 6),
    # spacing scale
    "gap_xs": 4,
    "gap_sm": 8,
    "gap_md": 12,
    "gap_lg": 18,
    "button_pad": (14, 7),
    "nav_pad": (12, 8),
}


#: Semantic name -> registered ttk style name, so a later rename stays in this module.
_WINDOWS_STYLES: dict[str, str] = {
    "window": "ACT.Window.TFrame",
    "sidebar": "ACT.Sidebar.TFrame",
    "divider": "ACT.Divider.TFrame",
    "toolbar": "ACT.Toolbar.TFrame",
    "title": "ACT.Title.TLabel",
    "status_label": "ACT.Status.TLabel",
    "sidebar_label": "ACT.Sidebar.TLabel",
    "ghost_button": "ACT.Ghost.TButton",
    "nav_button": "ACT.Nav.TButton",
}


def _windows_fonts(family: str) -> dict[str, tuple]:
    """The Windows shell's type scale."""
    mono = "Consolas"
    return {
        "title": (family, 17, "bold"),
        "section": (family, 9, "bold"),
        "body": (family, 10),
        "row": (family, 10),
        "status": (family, 9),
        "button": (family, 10),
        "mono": (mono, 9),
    }


def _windows_base_theme(style: ttk.Style) -> str:
    """Keep the native Windows base theme so every generic widget stays native.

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


def _register_windows_styles(
    style: ttk.Style, c: dict, m: dict, f: dict
) -> None:
    """Define the shell's ``ACT.*`` styles. No generic style is created or modified."""
    appearance.clone_elements(style, WINDOWS_STYLE_PREFIX, appearance.BUTTON_ELEMENTS)
    # ttk resolves a style name by stripping leading components, so "ACT.Nav.TButton" falls back to plain "TButton" — the
    # *native vista* button — unless it is given its own layout. Without this the dark fill would silently not stick.
    for name in ("ACT.Ghost.TButton", "ACT.Nav.TButton"):
        try:
            style.layout(name, appearance.button_layout(WINDOWS_STYLE_PREFIX))
        except tk.TclError:
            # A missing cloned element on an exotic Tk build: leave the style
            # undefined rather than half-drawn. test_ui_theme asserts the set
            # that must exist on a supported host.
            continue

    # --- surfaces ----------------------------------------------------------
    style.configure("ACT.Window.TFrame", background=c["window"])
    style.configure("ACT.Sidebar.TFrame", background=c["sidebar"])
    style.configure("ACT.Toolbar.TFrame", background=c["window"])
    # A 1px hairline: pack/grid this frame with height=1 or width=1.
    style.configure("ACT.Divider.TFrame", background=c["border"])

    # --- labels ------------------------------------------------------------
    style.configure("ACT.Title.TLabel", background=c["window"],
                    foreground=c["text"], font=f["title"])
    style.configure("ACT.Status.TLabel", background=c["window"],
                    foreground=c["secondary"], font=f["status"])
    style.configure("ACT.Sidebar.TLabel", background=c["sidebar"],
                    foreground=c["secondary"], font=f["section"])

    # --- buttons -----------------------------------------------------------
    # Borderless button for the status bar's actions.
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


def _apply_windows(root: tk.Tk, style: ttk.Style) -> dict:
    """Explicit Windows branch: native base theme + the dark shell.

    This registers styles and returns tokens. It deliberately changes nothing
    that a widget outside the shell renders with.
    """
    base = _windows_base_theme(style)
    family = appearance.classic_font_family("win32")
    colors = dict(_WINDOWS_COLORS)
    metrics = dict(_WINDOWS_METRICS)
    fonts = _windows_fonts(family)

    _register_windows_styles(style, colors, metrics, fonts)

    return {
        "mode": "windows",
        "base_theme": base,
        "family": family,
        # The same keys the classic and aqua bundles carry, at their historical values.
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


def apply_theme(root: tk.Tk, style: ttk.Style, *,
                platform: str | None = None) -> dict:
    """Apply the platform theme and return the resolved fonts/colors/metrics.

    The launcher builds its widgets exclusively from this dict. Each platform
    is routed explicitly — Windows is never inferred from "not macOS":

    - ``darwin`` -> ``mode="aqua"``  (Finder chrome palette + metrics)
    - ``win32``  -> ``mode="windows"`` (the dark shell's tokens + ACT ttk styles)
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
