#!/usr/bin/env python3
"""Unified launcher for the Audiobook Creation Tool.

A single window with a sidebar of tools on the left and one swappable content
panel on the right. Each tool exposes ``build_ui(parent)`` and is built into its
own container the first time it is selected, then shown/hidden on later
selections so in-progress state (file lists, typed metadata) survives switching.

Theming lives in ``shared/ui_theme.py`` and the shell is chosen from
``theme["mode"]``:

- ``aqua`` (macOS) — a native Finder-style shell: source-list sidebar, toolbar
  strip, content card.
- ``windows`` — the v0.6.0 dark shell: navigation rail, header strip with the
  active tool's name/description, framed content card, status bar with a log
  action. Built entirely from the ``ACT.*`` styles in the theme bundle.
- ``classic`` (Linux/other) — the pre-v0.5.0 layout, byte-for-byte.

**The content host is never styled.** ``self.content`` and each tool's
container stay plain, unstyled ``ttk.Frame``s in every mode, so a panel that
has not been converted inherits nothing from the shell and keeps rendering
through the platform's generic ttk styles. A converted panel opts in by naming
``ACT.*`` styles itself.

**Separately (v0.6.6 Phase 1),** ``shared/appearance.py`` owns one global
remembered Light/Dark setting and its own ``Compact.*`` style family. The
shell layouts and style families above are retained — app-owned dialogs (Preferences &
Data, the launch-time warning/result dialogs) and, from later phases on,
individual tool-panel interiors read ``self.appearance_bundle``. A single
status-bar toggle (``self.appearance_button``, beside Preferences & Data)
flips it; :meth:`LauncherApp._on_appearance_changed` fans the refreshed bundle
out to whichever owned dialog is open, in place, with no widget destroyed.
On Aqua the window's native appearance also follows the app choice, preserving
native control and decoration layouts rather than installing Windows chrome.

Started on Windows by ``bootstrap.launch_gui`` as the venv's ``python.exe`` with ``CREATE_NO_WINDOW`` (it used to be
``pythonw.exe``, which Smart App Control blocks), so no console window appears; all external
binaries (ffmpeg/ffprobe) are invoked through ``shared.subprocess_utils`` which
hides their console windows too.
"""

from __future__ import annotations

import errno
import gc
import importlib
import importlib.util
import os
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

try:
    import tkinter as tk
    import tkinter.font as tkfont
    from tkinter import ttk
except (ImportError, ModuleNotFoundError) as _tk_err:  # Tk-less / headless Python
    import sys as _sys
    _sys.stderr.write(
        "\n[Audiobook Creation Tool] The graphical interface cannot start because\n"
        "this Python build has no working Tk (tkinter) support.\n\n"
        "To enable the window, install Tk and relaunch:\n"
        "  - macOS (Homebrew):  brew install python-tk@3.12\n"
        "  - then double-click Setup_and_Run-audiobook-creation-tool again.\n\n"
        f"(details: {_tk_err})\n"
    )
    raise SystemExit(1)

# Make the scripts/ root importable whether launched as `python scripts/launcher.py`
# or imported. (sys.path[0] is already scripts/ when run directly; this is belt-and-braces.)
_SCRIPTS_ROOT = Path(__file__).resolve().parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from shared import appearance, engine_policy, ffmpeg_utils, logging_setup, paths, preferences_ui, ui_theme
from shared import settings as app_settings
from shared import subprocess_utils as sp

APP_TITLE = "Audiobook Creation Tool"

#: Environment variable through which ``shared.bootstrap`` hands this window a one-line startup notice (kept in step with
#: ``bootstrap.STARTUP_NOTICE_ENV`` by a test; the launcher cannot import bootstrap, which is pre-venv setup code).
STARTUP_NOTICE_ENV = "ACT_STARTUP_NOTICE"

#: Label of the cross-platform Preferences & Data entry point in the status bar.
PREFERENCES_LABEL = preferences_ui.MENU_LABEL


def _appearance_toggle_label(current_appearance: str) -> str:
    """Text + icon for the shell toggle, per the Frozen UI Contract (§1)."""
    return "☀ Light mode" if current_appearance == appearance.DARK else "☾ Dark mode"


def _aqua_footer_colors(widget: tk.Misc) -> dict[str, str]:
    """The darwin footer's colours in the appearance its window shows now (ACT72-081, owner-approved).

    Tk Aqua fills each native ``ttk.Button``'s rectangle with the window colour of the window's *current* appearance -- the
    app's Light/Dark choice, which ``appearance.apply_native_appearance`` sets on the window -- and no ttk style reaches that
    fill (measured). The rest of the shell keeps the colours ``ui_theme`` resolved from the system at start; the footer,
    which holds the two native buttons, takes the window colour resolved now, so the buttons sit on their own colour in
    either appearance. The status text and the link use the shell's own formulas, held to WCAG AA on that colour (Light's
    system link colour measured 4.45:1 on Light's window colour). In a Dark window these are exactly the shell's Dark
    palette (``ui_theme._apply_darwin``).
    """
    window = ui_theme._resolve_color(widget, "systemWindowBackgroundColor", "#ececec")
    text = ui_theme._resolve_color(widget, "systemLabelColor", "#000000")
    link = ui_theme._resolve_color(widget, "systemLinkColor", "#0068da")
    return {
        "window": window,
        "secondary": ui_theme._readable_secondary(text, window, window, 0.45),
        # The link, moved toward the label colour only as far as AA needs (Light: 1 %).
        "link": ui_theme._readable_secondary(text, link, window, 1.0),
    }


@dataclass(frozen=True)
class ToolSpec:
    key: str
    title: str
    module: str  # importable module under scripts/, e.g. "tts.epub2tts_gui"
    description: str


#: The TTS tool's line on Windows and on a Mac (macOS P4C): each names only the engines its platform offers. (Windows'
#: named Kokoro, Chatterbox and Qwen3 until v0.9.0 P01-C, and Chatterbox until P01-D; the two lines are now the same and
#: P01-E makes them one.)
WINDOWS_TTS_DESCRIPTION = (
    "Convert PDF / TXT into a narrated MP3 using Edge TTS or the local Kokoro and OmniVoice voices.")
MAC_TTS_DESCRIPTION = "Convert PDF / TXT into a narrated MP3 using Edge TTS or the local Kokoro and OmniVoice voices."


def tts_description(platform: str) -> str:
    """The TTS tool's description on *platform* (a Mac's, or Windows')."""
    if platform == engine_policy.MACOS:
        return MAC_TTS_DESCRIPTION
    return WINDOWS_TTS_DESCRIPTION


# The six-tool sidebar. The Metadata Editor (Phase 6) is registered when its
# module exists; until then the launcher shows the five shipped tools.
TOOLS: list[ToolSpec] = [
    ToolSpec(
        "tts",
        "TTS Audiobook",
        "tts.epub2tts_gui",
        tts_description(sys.platform),
    ),
    ToolSpec(
        "m4b_converter",
        "M4B Converter",
        "m4b.converter.m4b_converter",
        "Batch-convert M4B audiobooks into clean MP3 files.",
    ),
    ToolSpec(
        "mp3_tool",
        "MP3 Tool",
        "mp3.mp3_tool",
        "Combine MP3s, add/remove time at track ends, and bulk-write ID3 tags.",
    ),
    ToolSpec(
        "m4b_maker",
        "M4B Maker",
        "m4b.maker.m4b_maker",
        "Assemble MP3 files into a chaptered M4B with cover art and metadata.",
    ),
    ToolSpec(
        "cover",
        "Cover Image",
        "artwork.cover_resizer",
        "Resize cover art to a clean square (letterbox without cropping, or center-crop).",
    ),
    ToolSpec(
        "m4b_metadata",
        "M4B Metadata",
        "m4b.metadata.m4b_metadata_editor",
        "Edit tags, series info, and chapter titles on existing M4B files without re-encoding.",
    ),
]


# Leading sidebar glyphs (macOS shell only; the classic layout has none).
_TOOL_GLYPHS = {
    "tts": "🎙",
    "m4b_converter": "🔄",
    "mp3_tool": "🎵",
    "m4b_maker": "📚",
    "cover": "🖼",
    "m4b_metadata": "🏷",
}


#: Where the voice table lives, as a maintainer would open it.
VOICE_REGISTRY_FILE = "scripts/tts/voice_registry.py"


def is_voice_registry_error(exc: BaseException) -> bool:
    """True only for the registry's own refusal (v0.7.0 P02B).

    ``tts.voice_registry`` checks itself on import, so when it refuses, the module
    is gone from ``sys.modules`` and its class cannot be imported to compare
    against; the class is recognised by where it was defined instead. Only the
    exception itself counts: a dependency failure that merely happened while
    handling another error keeps the ordinary advice.
    """
    cls = type(exc)
    return (cls.__name__ == "VoiceRegistryError" and cls.__module__ == "tts.voice_registry"
            and isinstance(exc, ValueError))


def load_error_message(spec: ToolSpec, exc: BaseException, details: str) -> str:
    """What a tool's error panel says. An invalid voice list is a registry edit to correct, not a missing dependency."""
    if is_voice_registry_error(exc):
        return (
            f"Could not load '{spec.title}'.\n\n"
            f"{exc}\n\n"
            f"Correct the entries listed above in {VOICE_REGISTRY_FILE}, then restart "
            f"the application. '{spec.title}' stays unavailable until the voice list is "
            "valid; no voice is skipped or swapped for another. The other tools are not "
            "affected."
        )
    return (
        f"Could not load '{spec.title}'.\n\n"
        f"{type(exc).__name__}: {exc}\n\n"
        "This usually means a dependency is missing. Try running the setup "
        "launcher again to reinstall requirements.\n\n"
        f"{details}"
    )


class LauncherApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.logger = logging_setup.get_logger()
        # Armed here, before any tool panel exists and long before a conversion
        # worker can reach a native engine: a fatal fault inside an extension
        # module kills the process without unwinding, so the only way to learn
        # what was running is to have asked for it in advance. Observation only,
        # and it cannot stop the launcher from opening.
        logging_setup.enable_fatal_diagnostics()
        ffmpeg_utils.configure_pydub()

        self.containers: dict[str, ttk.Frame] = {}
        #: Tools whose module failed to load: their container shows the error, and the status line says so every time
        #: the tool is selected (v0.7.2, ACT72-041; it used to say "ready").
        self.load_failed: set[str] = set()
        self.current_key: str | None = None
        self.buttons: dict[str, ttk.Button] = {}
        # The one live Preferences window. Held here so repeated activation
        # focuses it instead of stacking duplicates.
        self.preferences_dialog = None
        self.appearance_button: ttk.Button | None = None
        #: The darwin footer's classic widgets, recoloured in place for the window's appearance (ACT72-081); None elsewhere.
        self._footer: dict | None = None

        self._build_ui()
        # Told about every future toggle so the one currently-open owned
        # dialog (Preferences, and its nested cleanup review) can re-apply its
        # own raw window background in place. Registered once; this instance
        # never unregisters, since it lives exactly as long as the process.
        appearance.register_listener(self._on_appearance_changed)
        self._apply_default_geometry()
        self._bind_preferences_accelerators()
        self._closing = False
        self._register_mac_application_commands()

        # Open the last-used tool, or the first available one.
        last = app_settings.get("last_tool")
        start_key = last if any(t.key == last for t in self._available_tools()) else None
        if start_key is None and self._available_tools():
            start_key = self._available_tools()[0].key
        if start_key:
            self.select_tool(start_key)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Configuration diagnostics are reported once, after the window exists,
        # so a bad value can never turn into a startup failure.
        self.root.after(0, self.present_configuration_warnings)
        # Then, if a previous session cleared downloaded data, say what happened.
        # Second in the queue so the two reports cannot argue over focus, and
        # after the launcher is safely built either way.
        self.root.after(0, self.present_downloaded_data_report)

        # Last, and quietest: a one-line status-bar notice handed over by the launch (a leftover pre-v0.6.7 application folder).
        # Never a dialog, shown once, and a failure here cannot affect the window.
        self.root.after(0, self.present_startup_notice)

    # ----- which tools actually exist (Metadata Editor lands in Phase 6) -----
    def _available_tools(self) -> list[ToolSpec]:
        out: list[ToolSpec] = []
        for spec in TOOLS:
            if spec.key == "m4b_metadata" and not self._module_exists(spec.module):
                continue
            out.append(spec)
        return out

    @staticmethod
    def _module_exists(module: str) -> bool:
        try:
            return importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            return False

    # ----- UI -----
    def _build_ui(self):
        self.root.title(APP_TITLE)
        self.style = ttk.Style(self.root)
        self.theme = ui_theme.apply_theme(self.root, self.style)
        self.root.minsize(*self.theme["min_size"])
        self.font_heading = self.theme["font_heading"]
        self.font_button = self.theme["font_button"]
        # The new compact Light/Dark system (v0.6.6 Phase 1) is fully separate
        # from the shell style family above: shell layout remains
        # ``ui_theme``'s, and this bundle governs app-owned dialogs
        # (and, from later phases on, individual tool-panel interiors).
        self.appearance_bundle = appearance.build_bundle(
            self.style, appearance.get_appearance(), root=self.root
        )

        if self.theme["mode"] == "aqua":
            self._build_ui_darwin()
        elif self.theme["mode"] == "windows":
            self._build_ui_windows()
        else:
            self._build_ui_classic()

    def _build_ui_classic(self):
        """The pre-v0.5.0 layout — Windows rendering must stay byte-identical."""
        outer = ttk.Frame(self.root, padding=10)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=0)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(0, weight=1)

        # Sidebar
        sidebar = ttk.Frame(outer)
        sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        ttk.Label(sidebar, text="Tools", font=self.font_heading).pack(anchor="w", pady=(0, 10))

        for spec in self._available_tools():
            b = ttk.Button(
                sidebar, text=spec.title, command=lambda s=spec: self.select_tool(s.key)
            )
            b.pack(fill="x", pady=4, ipady=8)
            self.buttons[spec.key] = b

        # Content area (swappable)
        self.content = ttk.Frame(outer, relief="groove", borderwidth=1)
        self.content.grid(row=0, column=1, sticky="nsew")

        # Status bar
        status = ttk.Frame(self.root, padding=(10, 4))
        status.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(status, textvariable=self.status_var).pack(side="left")
        log_link = ttk.Label(
            status, text="Open log folder", foreground="#1d4ed8", cursor="hand2"
        )
        log_link.pack(side="right")
        log_link.bind("<Button-1>", lambda _e: self._open_logs())
        # A real button, not a link label: Preferences must be keyboard-reachable
        # on every platform, and the classic shell has no styling to preserve.
        self.preferences_button = ttk.Button(
            status, text=PREFERENCES_LABEL, command=self.open_preferences, takefocus=True
        )
        self.preferences_button.pack(side="right", padx=(0, 12))
        # The v0.6.6 Phase 1 shell toggle, placed beside Preferences & Data per
        # the Frozen UI Contract. Toggling this never changes the shell above —
        # only app-owned dialogs and, from later phases, tool-panel interiors.
        self.appearance_button = ttk.Button(
            status, text=_appearance_toggle_label(self.appearance_bundle["appearance"]),
            command=self._toggle_appearance, takefocus=True,
        )
        self.appearance_button.pack(side="right", padx=(0, 6))

    def _build_ui_windows(self):
        """The v0.6.0 dark Windows shell — navigation rail, header, card, status.

        Every widget here names an ``ACT.*`` style from ``theme["styles"]``;
        no generic style is configured and no value is hard-coded, so the five
        unconverted panels are untouched (see ``shared/ui_theme.py``).

        Nothing in this method uses a fixed pixel height: the header and status
        bar size themselves from their own fonts so 125% display scaling grows
        them instead of clipping them. The sidebar is the one fixed dimension
        (``metrics["sidebar_width"]``), which has ample slack for the longest
        tool name at 125%.
        """
        s = self.theme["styles"]
        c = self.theme["colors"]
        m = self.theme["metrics"]
        self.root.configure(background=c["window"])

        # --- status bar (packed first so it can never be squeezed out) -------
        status_outer = ttk.Frame(self.root, style=s["window"])
        status_outer.pack(fill="x", side="bottom")
        ttk.Frame(status_outer, style=s["divider"], height=1).pack(fill="x")
        status = ttk.Frame(status_outer, style=s["window"],
                           padding=(m["status_pad"][0], m["status_pad"][1]))
        status.pack(fill="x")
        self.status_var = tk.StringVar(value="Ready.")
        self._status_label = ttk.Label(
            status, textvariable=self.status_var, style=s["status_label"],
            anchor="w",
        )
        self._status_label.pack(side="left", fill="x", expand=True)
        # A real button rather than the classic clickable label: it takes
        # keyboard focus, shows the theme's focus ring, and fires on Enter and
        # Space. The action itself is unchanged.
        self._log_button = ttk.Button(
            status, text="Open log folder", style=s["ghost_button"],
            command=self._open_logs, takefocus=True,
        )
        self._log_button.pack(side="right", padx=(m["gap_md"], 0))
        # Same ghost treatment as the log action, so the status bar keeps one
        # visual language and both actions stay in the Tab order.
        self.preferences_button = ttk.Button(
            status, text=PREFERENCES_LABEL, style=s["ghost_button"],
            command=self.open_preferences, takefocus=True,
        )
        self.preferences_button.pack(side="right", padx=(m["gap_md"], 0))
        # The v0.6.6 Phase 1 shell toggle. It uses the shell's own existing
        # ghost_button style — the shell chrome itself is not changing — and
        # governs the separate compact Light/Dark bundle app-owned dialogs use.
        self.appearance_button = ttk.Button(
            status, text=_appearance_toggle_label(self.appearance_bundle["appearance"]),
            style=s["ghost_button"], command=self._toggle_appearance, takefocus=True,
        )
        self.appearance_button.pack(side="right", padx=(m["gap_md"], 0))

        outer = ttk.Frame(self.root, style=s["window"])
        outer.pack(fill="both", expand=True)

        # --- navigation rail --------------------------------------------------
        sidebar = ttk.Frame(outer, style=s["sidebar"], width=m["sidebar_width"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        ttk.Label(sidebar, text="TOOLS", style=s["sidebar_label"], anchor="w"
                  ).pack(fill="x", padx=m["sidebar_pad"] + m["row_padx"],
                         pady=(m["gap_lg"], m["gap_sm"]))

        for spec in self._available_tools():
            b = ttk.Button(
                sidebar, text=spec.title, style=s["nav_button"],
                command=lambda key=spec.key: self.select_tool(key),
            )
            b.pack(fill="x", padx=m["sidebar_pad"], pady=(0, m["row_gap"]))
            self.buttons[spec.key] = b

        ttk.Frame(outer, style=s["divider"], width=1).pack(side="left", fill="y")

        # --- header strip + content card -------------------------------------
        column = ttk.Frame(outer, style=s["window"])
        column.pack(side="left", fill="both", expand=True)

        header = ttk.Frame(column, style=s["toolbar"],
                           padding=(m["content_pad"], m["gap_md"],
                                    m["content_pad"], m["gap_sm"]))
        header.pack(fill="x")
        self._toolbar_title = ttk.Label(header, text=APP_TITLE, style=s["title"],
                                        anchor="w")
        self._toolbar_title.pack(fill="x")
        self._toolbar_desc = ttk.Label(header, text="", style=s["status_label"],
                                       anchor="w")
        self._toolbar_desc.pack(fill="x", pady=(m["gap_xs"], 0))
        ttk.Frame(column, style=s["divider"], height=1).pack(fill="x")

        # Deliberately the tight end of the spacing scale rather than
        # ``content_pad``: the rail plus this card frame already cost the tool
        # panels 143px of width against the classic shell, and every one of
        # those pixels is content the five unconverted panels cannot reflow.
        card_holder = ttk.Frame(column, style=s["window"])
        card_holder.pack(fill="both", expand=True, padx=m["gap_sm"],
                         pady=(m["gap_sm"], m["gap_sm"]))
        # A 1px hairline frame drawn *around* the content host, so the card has
        # a border without the host itself carrying a style a panel could
        # inherit from.
        card = ttk.Frame(card_holder, style=s["divider"])
        card.pack(fill="both", expand=True)

        # Deliberately unstyled: the swappable content area keeps the generic
        # ttk.Frame background so an unconverted panel renders exactly as it
        # does on master, and the converted editor paints over it in Phase 3.
        self.content = ttk.Frame(card)
        self.content.pack(fill="both", expand=True, padx=1, pady=1)

    def _build_ui_darwin(self):
        """Finder-style shell: source-list sidebar, toolbar strip, content card.

        Chrome is built from classic tk widgets because the aqua theme cannot
        recolor native-drawn ttk widgets; the tool panels themselves stay ttk
        and render as native aqua controls.
        """
        c = self.theme["colors"]
        m = self.theme["metrics"]
        self.root.configure(background=c["window"])

        # Status bar (packed first so it can never be squeezed out).
        status_outer = tk.Frame(self.root, bg=c["window"])
        status_outer.pack(fill="x", side="bottom")
        tk.Frame(status_outer, bg=c["separator"], height=1).pack(fill="x")
        status = tk.Frame(status_outer, bg=c["window"])
        status.pack(fill="x", padx=m["status_pad"][0], pady=m["status_pad"][1])
        self.status_var = tk.StringVar(value="Ready.")
        status_label = tk.Label(status, textvariable=self.status_var, bg=c["window"],
                                fg=c["secondary"], font=self.theme["font_status"],
                                anchor="w")
        status_label.pack(side="left")
        log_link = tk.Label(status, text="Open log folder", bg=c["window"],
                            fg=c["link"], cursor="pointinghand",
                            font=self.theme["font_status"])
        log_link.pack(side="right")
        log_link.bind("<Button-1>", lambda _e: self._open_logs())
        # A native aqua ttk.Button rather than another link label: Preferences
        # has to be keyboard-reachable, and an unstyled ttk widget is exactly
        # what keeps macOS rendering natively.
        self.preferences_button = ttk.Button(
            status, text=PREFERENCES_LABEL, command=self.open_preferences, takefocus=True
        )
        self.preferences_button.pack(side="right", padx=(0, m["row_padx"]))
        # The v0.6.6 Phase 1 shell toggle — an unstyled native aqua ttk.Button,
        # same as Preferences; its native window appearance follows the choice.
        self.appearance_button = ttk.Button(
            status, text=_appearance_toggle_label(self.appearance_bundle["appearance"]),
            command=self._toggle_appearance, takefocus=True,
        )
        self.appearance_button.pack(side="right", padx=(0, m["row_padx"]))
        # ACT72-081: the footer follows the appearance its window shows, so the
        # two native buttons above never sit in a box of another colour. Painted
        # now, on every appearance change (_on_appearance_changed), and when Tk
        # reports the window's own appearance changed (the app's choice applied
        # once the window maps, where Tk defers it). Bound once, here.
        self._footer = {"surfaces": (status_outer, status), "status": status_label,
                        "link": log_link}
        self._paint_footer()
        for sequence in ("<<LightAqua>>", "<<DarkAqua>>"):
            self.root.bind(sequence, self._paint_footer, add="+")

        outer = tk.Frame(self.root, bg=c["window"])
        outer.pack(fill="both", expand=True)

        # Source-list sidebar
        sidebar = tk.Frame(outer, bg=c["sidebar"], width=m["sidebar_width"])
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="TOOLS", bg=c["sidebar"], fg=c["sidebar_label"],
                 font=self.theme["font_section"], anchor="w"
                 ).pack(fill="x", padx=m["sidebar_pad"] + m["row_padx"],
                        pady=(m["sidebar_pad"] + 2, 4))

        self.sidebar_rows: dict[str, tuple[tk.Frame, tk.Label]] = {}
        for spec in self._available_tools():
            row = tk.Frame(sidebar, bg=c["sidebar"], height=m["row_height"])
            row.pack(fill="x", padx=m["sidebar_pad"], pady=(0, m["row_gap"]))
            row.pack_propagate(False)
            glyph = _TOOL_GLYPHS.get(spec.key, "")
            lbl = tk.Label(row, text=f"{glyph}  {spec.title}".strip(),
                           bg=c["sidebar"], fg=c["text"],
                           font=self.theme["font_row"], anchor="w",
                           padx=m["row_padx"])
            lbl.pack(fill="both", expand=True)
            for w in (row, lbl):
                w.bind("<Button-1>", lambda _e, s=spec: self.select_tool(s.key))
                w.bind("<Enter>", lambda _e, k=spec.key: self._row_hover(k, True))
                w.bind("<Leave>", lambda _e, k=spec.key: self._row_hover(k, False))
            self.sidebar_rows[spec.key] = (row, lbl)

        tk.Frame(outer, bg=c["separator"], width=1).pack(side="left", fill="y")

        # Toolbar strip + content card
        column = tk.Frame(outer, bg=c["window"])
        column.pack(side="left", fill="both", expand=True)

        toolbar = tk.Frame(column, bg=c["window"], height=m["toolbar_height"])
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        self._toolbar_title = tk.Label(toolbar, text=APP_TITLE, bg=c["window"],
                                       fg=c["text"], font=self.font_heading,
                                       anchor="w")
        self._toolbar_title.pack(side="left", padx=(m["content_pad"], 8))
        self._toolbar_desc = tk.Label(toolbar, text="", bg=c["window"],
                                      fg=c["secondary"],
                                      font=self.theme["font_status"], anchor="w",
                                      justify="left")
        self._toolbar_desc.pack(side="left", fill="x", expand=True)
        # ACT72-078: the TTS description is wider than the toolbar at the
        # 1120x800 minimum and was cut at the right edge. It wraps to the
        # width it is given instead (two lines fit the 44 pt toolbar).
        self._toolbar_desc.bind(
            "<Configure>",
            lambda event: event.widget.configure(wraplength=max(1, event.width)),
            add="+")
        tk.Frame(column, bg=c["separator"], height=1).pack(fill="x")

        card_holder = tk.Frame(column, bg=c["window"])
        card_holder.pack(fill="both", expand=True)
        # The hairline is drawn in highlightcolor whenever keyboard focus is
        # inside the card (Aqua), which turned it black or white around the
        # whole panel as soon as any field was used (P1B eye review). It is
        # chrome, not a focus indicator: one colour, and never a focus stop.
        card = tk.Frame(card_holder, bg=c["card"],
                        highlightbackground=c["separator"],
                        highlightcolor=c["separator"], highlightthickness=1,
                        takefocus=0)
        self._content_card = card
        card.pack(fill="both", expand=True,
                  padx=m["content_pad"], pady=m["content_pad"])

        # The swappable content area keeps its ttk.Frame type — every tool's
        # build_ui(parent) contract and container behaviour is unchanged.
        self.content = ttk.Frame(card)
        self.content.pack(fill="both", expand=True, padx=1, pady=1)

    def _row_hover(self, key: str, entering: bool):
        if key == self.current_key:
            return
        c = self.theme["colors"]
        bg = c["hover"] if entering else c["sidebar"]
        row, lbl = self.sidebar_rows[key]
        row.configure(bg=bg)
        lbl.configure(bg=bg)

    def _set_status(self, msg: str):
        self.status_var.set(msg)

    def _open_logs(self):
        paths.logs_dir()  # ensure it exists
        sp.reveal_in_file_manager(paths.LOGS_DIR)

    # ----- Preferences & Data -----
    def _bind_preferences_accelerators(self):
        """Ctrl+, and Cmd+, — the conventional Preferences shortcut on each OS.

        Both are bound unconditionally: a shortcut that the platform never
        emits simply never fires, which is cheaper than branching on
        ``sys.platform`` for a key binding.
        """
        for sequence in preferences_ui.ACCELERATORS:
            try:
                self.root.bind_all(sequence, lambda _e: self.open_preferences())
            except tk.TclError:
                pass

    def _register_mac_application_commands(self):
        """macOS (v0.8.x P1B, MAC-008): the application menu's Quit and Cmd+Q, and its Settings item and Cmd+,.

        Without ``::tk::mac::Quit`` Tk ends the process itself on Cmd+Q, skipping the close path below: the last tool
        was not remembered and the orderly end of the app's FFmpeg children did not run. Registered only where Tk
        draws natively on macOS (decided by the running Tk, never by guessing the OS); nothing changes elsewhere.
        """
        if not ui_theme.is_aqua(self.root):
            return
        try:
            self.root.createcommand("::tk::mac::Quit", self._on_close)
            self.root.createcommand("::tk::mac::ShowPreferences", self.open_preferences)
        except tk.TclError:
            self.logger.exception("Could not register the macOS application commands")

    def open_preferences(self):
        """Open Preferences & Data, or focus the window that is already open."""
        self.preferences_dialog = preferences_ui.open_preferences(
            self.root, self.appearance_bundle, self.preferences_dialog, logger=self.logger,
            close_application=self.close_for_downloaded_data,
        )
        self._set_status("Preferences & Data.")
        return self.preferences_dialog

    # ----- Light/Dark appearance (v0.6.6 Phase 1) -----
    def _toggle_appearance(self):
        """Flip the remembered Light/Dark setting and refresh live dialogs.

        The shell's layout/style family is retained. Native Aqua window
        appearance and the compact bundle follow the choice. The helper
        reconfigures the ``Compact.*`` ttk styles in place and notifies every
        registered listener, so nothing here destroys or rebuilds a widget.
        """
        self.appearance_bundle = appearance.toggle_appearance(self.style, root=self.root)
        if self.appearance_button is not None:
            self.appearance_button.configure(
                text=_appearance_toggle_label(self.appearance_bundle["appearance"])
            )
        self._set_status(
            f"Appearance: {self.appearance_bundle['appearance'].capitalize()}."
        )

    def _paint_footer(self, _event=None) -> None:
        """Recolour the darwin footer, in place, for the appearance its window shows now (ACT72-081). Idempotent.

        A no-op on the Windows and classic shells, whose status bars are ttk-styled and unchanged."""
        if self._footer is None:
            return
        try:
            colors = _aqua_footer_colors(self.root)
            for surface in self._footer["surfaces"]:
                surface.configure(bg=colors["window"])
            self._footer["status"].configure(bg=colors["window"], fg=colors["secondary"])
            self._footer["link"].configure(bg=colors["window"], fg=colors["link"])
        except tk.TclError:  # the window is being destroyed
            pass

    def _on_appearance_changed(self, bundle: dict) -> None:
        """Fan the new bundle out to whichever owned dialog is open right now."""
        self.appearance_bundle = bundle
        # The bundle has already set the window's native appearance: the
        # footer follows it in the same pass as the native buttons.
        self._paint_footer()
        if self.appearance_button is not None:
            self.appearance_button.configure(
                text=_appearance_toggle_label(bundle["appearance"]))
        try:
            alive = self.preferences_dialog is not None and self.preferences_dialog.winfo_exists()
        except tk.TclError:
            alive = False
        if alive:
            self.preferences_dialog.apply_appearance(bundle)

    def close_for_downloaded_data(self):
        """Shut the app down so the separate helper can clear the selected data.

        Reached only after that helper has acknowledged the request. The
        last-used tool is still remembered, exactly as on an ordinary close.
        """
        self._on_close()

    def present_downloaded_data_report(self):
        """Report what the last clearing run did — once, and never fatally."""
        try:
            return preferences_ui.present_cleanup_result(
                self.root, self.appearance_bundle, logger=self.logger
            )
        except Exception:
            self.logger.exception("Could not present the downloaded-data report")
            return None

    def present_startup_notice(self):
        """Show the launch's one-line notice (if it handed one over) in the status bar, once. Never fatal, never modal."""
        try:
            notice = os.environ.pop(STARTUP_NOTICE_ENV, "").strip()
            if not notice:
                return None
            self.logger.warning(notice)
            self._set_status(notice)
            return notice
        except Exception:
            self.logger.exception("Could not present the startup notice")
            return None

    def present_configuration_warnings(self):
        """Report configuration diagnostics once per launch. Never fatal."""
        try:
            summary = preferences_ui.present_launch_warnings(
                self.root, self.appearance_bundle, logger=self.logger
            )
        except Exception:
            # A warning about configuration must never itself break the launch.
            self.logger.exception("Could not present configuration warnings")
            return None
        if summary:
            self._set_status("Some settings could not be used — safe defaults are in force.")
        return summary

    # ----- tool switching -----
    def select_tool(self, key: str):
        if key == self.current_key:
            return

        # Hide the current tool's container.
        if self.current_key and self.current_key in self.containers:
            self.containers[self.current_key].pack_forget()

        # Build the tool once, lazily; reuse afterwards so state survives switches.
        if key not in self.containers:
            container = ttk.Frame(self.content)
            if not self._load_tool_into(key, container):
                container.destroy()
                return
            self.containers[key] = container

        self.containers[key].pack(fill="both", expand=True)
        self.current_key = key
        self._highlight_selection(key)

        spec = next((t for t in TOOLS if t.key == key), None)
        if spec:
            self._set_status(f"{spec.title} failed to load." if key in self.load_failed
                             else f"{spec.title} — ready.")
        app_settings.set("last_tool", key)

    def _load_tool_into(self, key: str, container: ttk.Frame) -> bool:
        spec = next((t for t in TOOLS if t.key == key), None)
        if spec is None:
            return False
        try:
            module = importlib.import_module(spec.module)
            module.build_ui(container)
            self.logger.debug("Loaded tool %s (%s)", key, spec.module)
            return True
        except Exception as exc:  # missing deps, import error, etc.
            self.logger.exception("Failed to load tool %s", key)
            self.load_failed.add(key)
            self._show_load_error(container, spec, exc)
            return True  # keep the container so the error message stays visible

    def _show_load_error(self, container: ttk.Frame, spec: ToolSpec, exc: Exception):
        msg = load_error_message(spec, exc, traceback.format_exc())
        # This panel is launcher-owned chrome, not tool content, so on Windows
        # it is themed. It is the one thing inside a tool container that may
        # carry an ACT.* style — and it only exists when that tool failed to
        # build, which the smoke tests assert never happens.
        if self.theme["mode"] == "windows":
            s, m = self.theme["styles"], self.theme["metrics"]
            frame = ttk.Frame(container, padding=m["content_pad"], style=s["window"])
            frame.pack(fill="both", expand=True)
            ttk.Label(frame, text=f"{spec.title}", style=s["title"]).pack(anchor="w")
            # ACT.Danger.TLabel sits on the card surface; this banner sits on
            # the window background, so the danger tone is taken from the same
            # token instead (still no literal, and no style is redefined).
            ttk.Label(frame, text="This tool could not be loaded.",
                      style=s["status_label"],
                      foreground=self.theme["colors"]["danger"],
                      ).pack(anchor="w", pady=(2, 0))
            txt = tk.Text(frame, wrap="word", height=18,
                          font=self.theme["fonts"]["mono"])
            ui_theme.style_tk_widget(txt, self.theme, "log")
            txt.pack(fill="both", expand=True, pady=(m["gap_md"], 0))
        else:
            frame = ttk.Frame(container, padding=16)
            frame.pack(fill="both", expand=True)
            ttk.Label(frame, text=f"{spec.title}", font=self.font_heading).pack(anchor="w")
            txt = tk.Text(frame, wrap="word", height=18)
            txt.pack(fill="both", expand=True, pady=(8, 0))
        txt.insert("1.0", msg)
        txt.configure(state=tk.DISABLED)
        self._set_status(f"{spec.title} failed to load.")

    def _highlight_selection(self, key: str):
        if self.theme["mode"] == "aqua":
            # Finder-style cue: accent highlight on the selected sidebar row,
            # and the toolbar strip names the active tool.
            c = self.theme["colors"]
            for k, (row, lbl) in self.sidebar_rows.items():
                bg = c["selection"] if k == key else c["sidebar"]
                fg = c["selection_text"] if k == key else c["text"]
                row.configure(bg=bg)
                lbl.configure(bg=bg, fg=fg)
            spec = next((t for t in TOOLS if t.key == key), None)
            if spec:
                self._toolbar_title.configure(text=spec.title)
                self._toolbar_desc.configure(text=spec.description)
            return
        if self.theme["mode"] == "windows":
            # The nav rail marks the active tool with the standard ttk
            # ``selected`` state flag, which ACT.Nav.TButton maps to the soft
            # accent fill. Unlike the classic cue the row stays enabled, so it
            # remains reachable by Tab and keeps its focus ring.
            for k, btn in self.buttons.items():
                btn.state(["selected"] if k == key else ["!selected"])
            spec = next((t for t in TOOLS if t.key == key), None)
            if spec:
                self._toolbar_title.configure(text=spec.title)
                self._toolbar_desc.configure(text=spec.description)
            return
        # Classic cue: disable the active button, enable the rest.
        for k, btn in self.buttons.items():
            btn.state(["disabled"] if k == key else ["!disabled"])

    # ----- geometry -----
    def _apply_default_geometry(self):
        # Always open at the default size — window size/position is intentionally
        # not persisted across sessions (only the last-selected tool is).
        self.root.geometry(self.theme["geometry"])

    def _on_close(self):
        # macOS and Linux: one close, however many ways it was asked for (the red button, Cmd+Q, a signal, all three at
        # once). Windows closes exactly as it did before (v0.8.x P1B: no Windows behaviour change without an owner decision).
        if sys.platform != "win32":
            if getattr(self, "_closing", False):
                return
            self._closing = True
        try:
            app_settings.set("last_tool", self.current_key)
        except Exception:
            pass
        # POSIX: from here no worker may start another FFmpeg; the running ones are ended once the window is gone
        # (main). Nothing on Windows.
        sp.begin_closing()
        self.root.destroy()


# The application's own hold on its Tk root, for the life of the process. Tcl deletes its interpreter on whichever thread frees the root,
# and a closed root freed by a collection on a worker thread ends the process with Tcl_AsyncDelete (0x80000003). Until v0.7.2 Phase 3
# only two module lists happened to keep it reachable. Held here, the interpreter is deleted only when Python shuts down, on the main
# thread, once it no longer runs daemon workers. Nothing else may clear this.
_ROOT: tk.Tk | None = None


def _finish_tk_objects(root: tk.Tk) -> int:
    """Finish the closed window's Tcl variables, images and fonts here, on the main thread (v0.7.2, ACT72-017).

    The window is gone, but closed panels' Tk objects can still sit in reference cycles, or be held by a worker that is
    finishing its run. Freed later by a collection on a worker thread, each one's ``__del__`` would call into Tcl from
    that thread: Tkinter then waits about a second for a main loop that has ended and raises "main thread is not in main
    loop", which Python reports and ignores. A forced landing measured 18 to 26 s of that at shutdown.

    So the teardown order is fixed here instead: a collection on this thread frees what is already garbage, and every
    variable, image and font of *root* still alive is deleted from Tcl exactly as its ``__del__`` would, then marked
    done, so that ``__del__`` has nothing left to do on whatever thread it eventually runs. Workers never use Tk objects
    (only plain copies cross to them), so nothing still alive needs these. The root itself is not touched: ``_ROOT``
    holds it until Python shuts down. Returns how many objects were finished here.
    """
    gc.collect()
    interp = root.tk
    finished = 0
    for obj in gc.get_objects():
        try:
            if isinstance(obj, tk.Variable):
                if obj._tk is not interp:
                    continue
                try:
                    if interp.getboolean(interp.call("info", "exists", obj._name)):
                        interp.globalunsetvar(obj._name)
                    for name in obj._tclCommands or ():
                        interp.deletecommand(name)
                except tk.TclError:
                    pass
                obj._tclCommands = None
                obj._tk = None
            elif isinstance(obj, tk.Image):
                if obj.tk is not interp or not obj.name:
                    continue
                try:
                    interp.call("image", "delete", obj.name)
                except tk.TclError:
                    pass
                obj.name = None
            elif isinstance(obj, tkfont.Font):
                if obj._tk is not interp or not obj.delete_font:
                    continue
                try:
                    interp.call("font", "delete", obj.name)
                except tk.TclError:
                    pass
                obj.delete_font = False
            else:
                continue
        except Exception:  # noqa: BLE001 - an object that cannot even be inspected is left as it is
            continue
        finished += 1
    return finished


def _configure_hf_cache() -> None:
    """Keep the HuggingFace model cache inside the project tree.

    Mirrors ``bootstrap.py``: point ``HF_HOME`` at ``files/runtime-data/models/huggingface/``
    so the ~300 MB Kokoro model never lands in ``~/.cache/huggingface/``. The
    bootstrap fast-path already sets this and it inherits to the launched GUI, but
    set it here too for the case where the launcher is started directly (dev /
    debug) so the redirect holds no matter how the GUI is launched. Must run
    before any kokoro/huggingface import (Kokoro is imported lazily by the TTS
    tool, well after this).
    """
    import os
    hf_cache = paths.RESOURCES_DIR / "models" / "huggingface"
    try:
        hf_cache.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    os.environ["HF_HOME"] = str(hf_cache)
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_cache / "hub"))


#: The application-menu commands the window registers on macOS (``LauncherApp._register_mac_application_commands``).
MAC_APPLICATION_COMMANDS = ("::tk::mac::Quit", "::tk::mac::ShowPreferences")


def _drop_mac_application_commands(root: tk.Tk) -> None:
    """macOS (v0.8.x P1B): once the main loop has ended, the Tcl commands that call back into the window are removed. Tcl
    holds their callbacks from C, out of the collector's sight, so otherwise the closed window would stay reachable
    through them for the rest of the process -- a holder besides ``_ROOT`` that the Windows design never had. Nothing on
    Windows."""
    if sys.platform != "darwin":
        return
    for name in MAC_APPLICATION_COMMANDS:
        try:
            root.tk.deletecommand(name)
        except (tk.TclError, AttributeError):
            pass


#: The signals that mean "close the app" on macOS: Activity Monitor's Quit and logout (SIGTERM), a closed Terminal
#: window (SIGHUP) and Ctrl+C in it (SIGINT).
CLOSE_SIGNALS = ("SIGTERM", "SIGHUP", "SIGINT")


def _route_signals_to_close(root: tk.Tk, app: LauncherApp):
    """POSIX (v0.8.x P1B): the close signals reach the same close path as the red button and Cmd+Q, on Tk's thread.

    Python runs a signal handler only when the main thread next gets control, and Tk's main loop can sleep inside Tcl
    until a window event arrives; so the signal also writes to a wake-up pipe that Tk watches, and the loop turns at
    once. The handler only schedules the close; it never touches a widget itself. Containment after SIGKILL or a crash
    never depends on this (the lifeline does that). Nothing on Windows (returns False).

    Returns the function that hands the signals back once the main loop has ended (or None when nothing was routed):
    the window is gone then, so a further signal must end the process as it did before, not be lost on a closed
    window -- and the handler must not keep that closed window reachable for the rest of the process.
    """
    if sys.platform == "win32":
        return False
    import signal

    def request_close(_signum, _frame):
        try:
            root.after(0, app._on_close)
        except Exception:  # noqa: BLE001 - the window is already going
            pass

    previous: dict = {}
    try:
        wake_read, wake_write = os.pipe()
        os.set_blocking(wake_read, False)
        os.set_blocking(wake_write, False)

        def drain(_fd, _mask):
            try:
                os.read(wake_read, 512)
            except OSError:
                pass

        root.createfilehandler(wake_read, tk.READABLE, drain)
        signal.set_wakeup_fd(wake_write)
        for name in CLOSE_SIGNALS:
            number = getattr(signal, name)
            # A signal this process was started ignoring stays ignored (``nohup``'s contract); the app the launch
            # script starts is in its own session, so a closed Terminal never sends it SIGHUP in any case.
            if signal.getsignal(number) is signal.SIG_IGN:
                continue
            previous[number] = signal.signal(number, request_close)
    except (OSError, ValueError, tk.TclError, AttributeError):
        app.logger.exception("Could not route the close signals to the close path")
        return None

    def hand_back() -> None:
        for number, handler in previous.items():
            try:
                signal.signal(number, handler)
            except (OSError, ValueError):
                pass
        try:
            signal.set_wakeup_fd(-1)
        except (OSError, ValueError):
            pass
        for descriptor in (wake_read, wake_write):
            try:
                os.close(descriptor)
            except OSError:
                pass

    return hand_back


def _raise_open_file_limit() -> tuple[int, int] | None:
    """macOS (v0.8.x P1B, MAC-012): raise this process's soft open-file limit to ``min(hard, 4096)``.

    An app started from Finder or Terminal inherits launchd's soft limit of 256. Process-local, never a system change,
    and never lowered. Returns ``(before, after)``, or None when nothing was changed. Nothing on Windows.
    """
    if sys.platform != "darwin":
        return None
    try:
        import resource

        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        target = OPEN_FILE_TARGET if hard == resource.RLIM_INFINITY else min(hard, OPEN_FILE_TARGET)
        if soft != resource.RLIM_INFINITY and soft < target:
            resource.setrlimit(resource.RLIMIT_NOFILE, (target, hard))
            return soft, target
    except (ImportError, OSError, ValueError):
        pass
    return None


#: The soft open-file limit the app asks for on macOS (plan section 11.3).
OPEN_FILE_TARGET = 4096


def _end_local_engine_worker() -> None:
    """Give a warm local-engine worker (Kokoro) its own orderly end as the app closes (v0.8.2 Phase 8): an
    exit request, then its end, and the temporary folder its host made for it goes with it -- the containment's
    shutdown and a Windows Job Object only ever kill it, and a killed worker's engine libraries leave their temporary
    copies behind. Bounded by the host's own close; nothing when no local engine was used. Never raises."""
    engines = sys.modules.get("tts.local_engine_host")
    if engines is not None:
        try:
            engines.release("app closing")
        except Exception:  # noqa: BLE001 - the containment's shutdown still ends the worker
            pass


#: v0.8.2 Phase 8 (owner-approved): the errors that mean "this folder cannot be written to" -- permission refused (a
#: protected or read-only folder, its permissions) or a read-only volume (a locked disk image or share).
UNWRITABLE_FOLDER_ERRNOS = frozenset({errno.EACCES, errno.EPERM, errno.EROFS})
#: The exit status when the app's own folder cannot be written to: a failure to start, never a success.
EXIT_FOLDER_NOT_WRITABLE = 1


def unwritable_folder_message(error: OSError, platform: str | None = None) -> str:
    """What a person reads when the app's own folder cannot be written to (v0.8.2 Phase 8, owner-approved): the folder,
    why the app needs it, and what to do -- in place of a ``PermissionError`` traceback nobody could act on."""
    platform = sys.platform if platform is None else platform
    example = ("your Desktop or Documents folder" if platform == "darwin"
               else r"C:\AudiobookTool or your Documents folder")
    detail = error.strerror or str(error)
    return (f"{APP_TITLE} cannot start: it cannot write to its own folder\n\n{paths.REPO_ROOT}\n\n"
            "The app keeps its settings, logs and work in progress inside that folder. Move the whole app folder to "
            f"a place you can write to, for example {example}, and start it again from there.\n\n"
            f"(The system said: {detail}.)")


def _show_startup_error(title: str, message: str) -> None:
    """One error dialog before any app window exists. On Windows the app runs with no console, so a dialog is the
    only place a person can read why it did not start.

    On macOS it is given no ``parent``: Aqua centres a parented alert on its parent, and this hidden root was never
    placed, so the alert hung off the left of the screen (found natively, v0.8.2 Phase 8). Unparented, Tk centres it."""
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showerror(title, message, **({} if sys.platform == "darwin" else {"parent": root}))
    finally:
        root.destroy()


def _open_session_log(show: Callable[[str, str], None] | None = None):
    """The session logger -- the first thing the window writes inside the app's folder -- or ``None`` when that folder
    cannot be written to, after saying so (stderr, and a dialog). Only the folder's write refusals are caught here
    (:data:`UNWRITABLE_FOLDER_ERRNOS`); any other failure is a startup defect and is raised as it always was."""
    try:
        return logging_setup.get_logger()
    except OSError as error:
        if error.errno not in UNWRITABLE_FOLDER_ERRNOS:
            raise
        message = unwritable_folder_message(error)
        try:
            sys.stderr.write(message + "\n")  # the launch log, a Mac's Terminal; None under pythonw
        except Exception:  # noqa: BLE001 - the dialog below still says it
            pass
        try:
            (show or _show_startup_error)(APP_TITLE, message)
        except Exception:  # noqa: BLE001 - no display: stderr is all there is
            pass
        return None


def main() -> int:
    global _ROOT
    # Install the global no-window guard first, before anything imports pydub /
    # edge-tts, so their internal ffmpeg spawns during the TTS combine stage
    # inherit hidden-window flags and do not flash console windows on Windows.
    sp.install_no_window_guard()
    _configure_hf_cache()
    raised = _raise_open_file_limit()
    session_log = _open_session_log()
    if session_log is None:  # v0.8.2 Phase 8: the app's own folder cannot be written to; said, not a traceback
        return EXIT_FOLDER_NOT_WRITABLE
    # POSIX (v0.8.x P1B): this window owns every FFmpeg and ffprobe it starts, and the optional-setup workers; they end
    # with it however it ends. None on Windows (Job Objects and the Toolhelp stop, unchanged).
    owner = sp.enable_containment(session_log.info)
    if owner is not None:
        import atexit

        atexit.register(owner.shutdown)  # the last orderly resort; never the containment after a crash
    root = _ROOT = tk.Tk()
    app = LauncherApp(root)
    if raised is not None:
        app.logger.info("Open-file limit raised from %d to %d for this process.", *raised)
    hand_back_signals = _route_signals_to_close(root, app)
    root.mainloop()
    if callable(hand_back_signals):
        hand_back_signals()
    _drop_mac_application_commands(root)
    # The window is gone: finish its Tk objects on this thread before any worker's collection can reach them (ACT72-017).
    _finish_tk_objects(root)
    # The window is gone and each panel has cancelled its run, but a worker blocked on FFmpeg cannot act on that before the interpreter ends it.
    sp.stop_media_children()
    _end_local_engine_worker()
    # POSIX: the rest of the orderly end -- the optional-setup worker, then the lifeline and the guardian. Bounded.
    sp.shutdown_containment()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
