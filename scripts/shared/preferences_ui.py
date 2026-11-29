"""Preferences & Data: output preferences, reset, and downloaded-data cleanup.

Presentation only. Every rule these dialogs enforce — what a valid output base
is, what precedence applies, what a reset clears, which downloaded assets exist,
what they are allowed to point at, how big they are — lives in ``shared.config``,
``shared.settings`` and ``shared.maintenance`` and is tested without Tk. This
module collects choices and shows results; it decides nothing.

Nothing here deletes. The Clear Downloaded Data flow inventories, lets the user
select, confirms in the strongest terms, builds one immutable
:class:`~shared.maintenance.CleanupRequest` and hands it to an injected
callback — in the shipped app, :func:`shared.cleanup_state.start_cleanup`, which
saves the request and starts a separate helper process outside the virtual
environment. This module closes the application only after that helper has
positively acknowledged the request, and if anything at all goes wrong it says
so plainly, keeps every window open and leaves every asset untouched. The
deletion itself happens in another process, after this one has exited.

v0.8.2 Phase 6 adds one more consented action, Remove Earlier-Version Files…:
what earlier versions left behind and nothing uses any more is listed with its
sizes and, after a Yes, handed to ``shared.legacy_cleanup.remove``, which
removes it on a worker thread under this copy's environment lease (none of it
is in use by this process, so no exit is needed). This module still calls no
deleting primitive itself.

Every dialog here is an **app-owned dialog** under the v0.6.6 Frozen UI
Contract, so ``theme`` is a ``shared.appearance`` compact bundle (built by the
launcher from the remembered Light/Dark setting), not the ``shared.ui_theme``
shell bundle. On Windows and the classic branch every widget names a
``Compact.*`` style from ``theme["styles"]``; on macOS ``CompactAqua.*``
inherits native control layouts and metrics. The shared appearance helper
matches each app-owned window's native appearance to the preference. A live toggle
calls each open dialog's ``apply_appearance`` rather than rebuilding it, so
``ttk.Style.configure`` (already reconfigured by the caller) repaints every
child widget with no state lost; only the dialog's own raw ``Toplevel``
background needs the explicit re-apply that method does.

``confirm`` and ``ask_directory`` are injected so the suite can drive the reset
and browse flows deterministically without a real message box.
"""

from __future__ import annotations

import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import (appearance, cleanup_state, config, engine_policy, legacy_cleanup, maintenance, output_paths, paths,
               settings, venv_integrity)

DIALOG_TITLE = "Preferences & Data"

#: v0.8.1: where the output-location Browse… dialog opens. Browsing history only, kept apart from the saved output
#: location (``output_base_directory``, written by Save alone), so browsing never changes where audiobooks go.
KEY_OUTPUT_BROWSE_DIR = "preferences.output_browse_dir"
MENU_LABEL = "Preferences & Data…"

#: Shown beside the Clear Downloaded Data button. Reviewing is always safe: the
#: removal itself happens in another process, after this one has closed.
CLEANUP_PLACEHOLDER_TEXT = "Review what can be safely removed. Nothing is deleted yet."
CLEANUP_BUTTON_LABEL = "Clear Downloaded Data"

#: v0.7.0 D3: the repair route that removes nothing, so it stays available while the Qwen3 engine is installed.
REPAIR_BUTTON_LABEL = "Repair App Environment…"
REPAIR_CONFIRM_TITLE = "Repair the app's environment?"
WINDOWS_REPAIR_CONFIRM_TEXT = (
    "The app's own Python packages are reinstalled the next time the app starts, from the package files kept on "
    "this computer (nothing is downloaded when they are all here). This takes a few minutes.\n\n"
    "Your audiobooks, settings, voice models and the Qwen3 voice engine are kept.\n\n"
    "Nothing changes now: finish or cancel any conversion, close the app, then start it again with "
    "Setup_and_Run-audiobook-creation-tool.\n\nSchedule the repair?"
)
#: macOS P4C: the same confirmation naming the engine a Mac keeps in its environment (Qwen3 is not offered there).
MAC_REPAIR_CONFIRM_TEXT = (
    "The app's own Python packages are reinstalled the next time the app starts, from the package files kept on "
    "this computer (nothing is downloaded when they are all here). This takes a few minutes.\n\n"
    "Your audiobooks, settings, voice models and the OmniVoice voice engine are kept.\n\n"
    "Nothing changes now: finish or cancel any conversion, close the app, then start it again with "
    "Setup_and_Run-audiobook-creation-tool.\n\nSchedule the repair?"
)


def repair_confirm_text(platform: str) -> str:
    """The repair confirmation on *platform* (``shared.engine_policy``): Windows' as released, or a Mac's."""
    if engine_policy.offered_engines(platform) == engine_policy.MACOS_ENGINES:
        return MAC_REPAIR_CONFIRM_TEXT
    return WINDOWS_REPAIR_CONFIRM_TEXT


REPAIR_CONFIRM_TEXT = repair_confirm_text(sys.platform)
REPAIR_SCHEDULED_TEXT = ("Repair scheduled. Close the app and start it again with "
                         "Setup_and_Run-audiobook-creation-tool to repair the environment.")

#: Keyboard accelerators — the platform-conventional Preferences shortcuts.
#: v0.8.2 Phase 6: what earlier versions left behind that nothing uses any more (``shared.legacy_cleanup``). Listed with
#: every size, removed only after a Yes, and only what is still unused when the environment lease is held.
EARLIER_BUTTON_LABEL = "Remove Earlier-Version Files…"
EARLIER_CONFIRM_TITLE = "Remove what earlier versions left behind?"
EARLIER_SEARCHING_TEXT = "Looking for files earlier versions left behind…"
EARLIER_REMOVING_TEXT = "Removing the files earlier versions left behind…"
EARLIER_NOTHING_TEXT = "Nothing that earlier versions left behind needs removing."
EARLIER_CANCELLED_TEXT = "Nothing was removed."

ACCELERATORS = ("<Control-comma>", "<Command-comma>")

_SOURCE_TEXT = {
    config.SOURCE_DEFAULT: "the built-in default",
    config.SOURCE_TOML: "config.toml",
    config.SOURCE_SETTINGS: "your saved preference",
}


# --------------------------------------------------------------------------- #
# Theme access that degrades safely off Windows
# --------------------------------------------------------------------------- #


def _style(theme, name: str) -> str:
    """The ``Compact.*`` style for *name*, or ``""`` where the map does not exist.

    An empty style string resolves the platform's generic ttk style when a
    caller supplies no appearance bundle.
    """
    styles = (theme or {}).get("styles") or {}
    return styles.get(name, "")


def _action_style(theme, action: str) -> str:
    """The outlined role style for a stable button *action* (v0.8.1).

    The role lives in ``appearance.BUTTON_ACTION_ROLES``; ``""`` where the theme
    has no style map, exactly like :func:`_style`.
    """
    return _style(theme, appearance.button_style_key(action)) or _style(theme, "button")


def _metric(theme, name: str, fallback):
    metrics = (theme or {}).get("metrics") or {}
    value = metrics.get(name)
    return fallback if value is None else value


def _describe_source(effective) -> str:
    """Plain English for where the effective output base actually came from."""
    source = effective.source_of("output.base_directory")
    if effective.output.is_default:
        if source == config.SOURCE_DEFAULT:
            return "Using the default Downloads location (nothing has overridden it)."
        return f"Using the default Downloads location ({_SOURCE_TEXT[source]} leaves it unset)."
    return f"Using a custom location from {_SOURCE_TEXT[source]}."


# --------------------------------------------------------------------------- #
# The dialog
# --------------------------------------------------------------------------- #


class PreferencesDialog(tk.Toplevel):
    """Non-modal, single-instance Preferences & Data window.

    Deliberately not modal: the launcher stays usable behind it, and the
    launcher holds the one live instance so repeated activation focuses this
    window instead of stacking duplicates.
    """

    def __init__(self, master, theme=None, *, confirm=None, ask_directory=None,
                 logger=None, repo_root=None, start_cleanup=None,
                 close_application=None):
        super().__init__(master)
        self.theme = theme or {}
        appearance.apply_native_appearance(self, self.theme)
        self._confirm = confirm if confirm is not None else self._default_confirm
        self._ask_directory = ask_directory if ask_directory is not None else self._default_browse
        self._logger = logger
        #: Always explicit downstream, so the suite inventories a fake tree.
        self._repo_root = paths.REPO_ROOT if repo_root is None else repo_root
        self._start_cleanup = start_cleanup
        self._close_application = close_application
        #: The one live cleanup window, held for the same reason the launcher
        #: holds this one: repeated activation focuses rather than stacks.
        self.cleanup_dialog = None

        self.title(DIALOG_TITLE)
        self.transient(master)
        self.resizable(True, True)

        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            self.configure(background=colors["window"])

        self.var_mode = tk.StringVar(value="default")
        self.var_path = tk.StringVar(value="")
        self.var_effective = tk.StringVar(value="")
        self.var_source = tk.StringVar(value="")
        self.var_status = tk.StringVar(value="")
        self._status_kind = "info"

        self._build()
        self.refresh_from_config()

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        # Sized from its own content, then pinned so the bounded form can never
        # be squeezed below the point where Save/Close stop being reachable.
        self.update_idletasks()
        self.minsize(max(520, self.winfo_reqwidth()), max(360, self.winfo_reqheight()))

    # -- construction ------------------------------------------------------ #

    #: Text wrap width. Wide enough that every explanatory line stays one or two
    #: rows tall, which is what keeps the whole bounded form inside the app's
    #: 920x600 supported minimum without a scroll region.
    WRAP = 600

    def _build(self) -> None:
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        gap_md = _metric(t, "gap_md", 12)
        # The tight end of the spacing scale, not content_pad: the Windows build
        # renders at larger font and button sizes than the native macOS one, and
        # these are the pixels that keep the whole bounded form inside 920x600.
        pad = gap_md

        outer = ttk.Frame(self, style=_style(t, "window"), padding=pad)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)

        header = ttk.Frame(outer, style=_style(t, "window"))
        header.grid(row=0, column=0, sticky="ew", pady=(0, gap_md))
        header.columnconfigure(1, weight=1)
        ttk.Label(header, text=DIALOG_TITLE, style=_style(t, "title")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header, text="Saved to your settings — config.toml is never modified.",
            style=_style(t, "secondary_label"), anchor="e",
        ).grid(row=0, column=1, sticky="e")

        self._build_output_section(outer, row=1)
        self._build_reset_section(outer, row=2)
        self._build_cleanup_section(outer, row=3)

        # -- status + close ------------------------------------------------ #
        footer = ttk.Frame(outer, style=_style(t, "window"))
        footer.grid(row=4, column=0, sticky="ew", pady=(gap_md, 0))
        footer.columnconfigure(0, weight=1)
        self._status_label = ttk.Label(
            footer, textvariable=self.var_status, style=_style(t, "secondary_label"),
            wraplength=self.WRAP - 90, justify="left",
        )
        self._status_label.grid(row=0, column=0, sticky="w", padx=(0, gap_sm))
        self.button_close = ttk.Button(
            footer, text="Close", style=_action_style(t, "close"), command=self.close
        )
        self.button_close.grid(row=0, column=1, sticky="e")

    def _card(self, parent, row: int, title: str, *, last: bool = False):
        t = self.theme
        card = ttk.Frame(parent, style=_style(t, "card"),
                         padding=_metric(t, "card_pad", 14))
        card.grid(row=row, column=0, sticky="ew",
                  pady=(0, 0 if last else _metric(t, "gap_sm", 8)))
        card.columnconfigure(0, weight=1)
        ttk.Label(card, text=title, style=_style(t, "heading")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        return card

    def _build_output_section(self, parent, row: int) -> None:
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        card = self._card(parent, row, "Output location")

        ttk.Label(
            card, textvariable=self.var_effective, style=_style(t, "label"),
            wraplength=self.WRAP, justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(gap_sm, 0))
        ttk.Label(
            card, textvariable=self.var_source, style=_style(t, "secondary_label"),
            wraplength=self.WRAP, justify="left",
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(1, gap_sm))

        self.radio_default = ttk.Radiobutton(
            card, text="Use the default Downloads location",
            variable=self.var_mode, value="default",
            style=_style(t, "radiobutton"), command=self._on_mode_change,
        )
        self.radio_default.grid(row=3, column=0, columnspan=3, sticky="w")

        self.radio_custom = ttk.Radiobutton(
            card, text="Use a custom folder", variable=self.var_mode, value="custom",
            style=_style(t, "radiobutton"), command=self._on_mode_change,
        )
        self.radio_custom.grid(row=4, column=0, columnspan=3, sticky="w", pady=(1, gap_sm))

        # Entry, Browse and Save share one row. Three controls on a line rather
        # than three stacked rows is most of what keeps the Windows build —
        # larger fonts and button padding than the native macOS one — inside the
        # 920x600 supported minimum without a scroll region.
        self.entry_path = ttk.Entry(card, textvariable=self.var_path, style=_style(t, "entry"))
        self.entry_path.grid(row=5, column=0, sticky="ew", padx=(0, gap_sm))
        self.button_browse = ttk.Button(
            card, text="Browse…", style=_action_style(t, "browse"), command=self.browse
        )
        self.button_browse.grid(row=5, column=1, sticky="e", padx=(0, gap_sm))
        self.button_save = ttk.Button(
            card, text="Save", style=_action_style(t, "save"),
            command=self.save_output_base,
        )
        self.button_save.grid(row=5, column=2, sticky="e")

        ttk.Label(
            card,
            text="A full path, or one starting with ~. Relative paths and environment "
                 "variables are not accepted.",
            style=_style(t, "secondary_label"), wraplength=self.WRAP, justify="left",
        ).grid(row=6, column=0, columnspan=3, sticky="w", pady=(gap_sm, 0))

    def _build_reset_section(self, parent, row: int) -> None:
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        card = self._card(parent, row, "Reset preferences")
        card.columnconfigure(0, weight=1)

        # The action sits on the heading row, so the card costs two rows rather
        # than three (see the note on the output row above).
        self.button_reset = ttk.Button(
            card, text="Reset Preferences…", style=_action_style(t, "reset"),
            command=self.reset_preferences,
        )
        self.button_reset.grid(row=0, column=1, sticky="e")

        ttk.Label(
            card,
            # Every saved preference, named (v0.7.2, ACT72-042: the appearance was reset too but went unmentioned).
            text="Clears saved preferences only — last tool, remembered folders, any custom output "
                 "location and Light/Dark (back to Light). Nothing you downloaded or produced is removed.",
            style=_style(t, "secondary_label"), wraplength=self.WRAP, justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(gap_sm, 0))

    def _build_cleanup_section(self, parent, row: int) -> None:
        """Clear Downloaded Data — a separate action, never bundled with Reset.

        Deliberately its own card with its own button: a reset of preferences
        and a removal of downloaded data are different decisions and are never
        offered as one control or one confirmation.
        """
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        card = self._card(parent, row, "Downloaded data", last=True)
        card.columnconfigure(1, weight=1)
        # Half the usual gap below the heading row: the button there already separates it, and the bounded form
        # stays inside 920x600 on Windows.
        row_gap = max(gap_sm // 2, 2)

        # v0.8.2 Phase 6: on the heading row, like Reset Preferences…, so the card gains no height.
        self.button_earlier = ttk.Button(
            card, text=EARLIER_BUTTON_LABEL, style=_action_style(t, "clear_data"),
            command=self.review_earlier_files,
        )
        self.button_earlier.grid(row=0, column=2, sticky="e", padx=(gap_sm, 0))

        # Beside Clear Downloaded Data on its row, so the bounded form gains no height (v0.7.0 D3).
        self.button_repair = ttk.Button(
            card, text=REPAIR_BUTTON_LABEL, style=_action_style(t, "repair"),
            command=self.repair_environment,
        )
        self.button_repair.grid(row=1, column=2, sticky="e", padx=(gap_sm, 0), pady=(row_gap, 0))

        self.button_cleanup = ttk.Button(
            card, text=CLEANUP_BUTTON_LABEL, style=_action_style(t, "clear_data"),
            command=self.open_cleanup,
        )
        self.button_cleanup.grid(row=1, column=0, sticky="w", pady=(row_gap, 0))
        self.label_cleanup_placeholder = ttk.Label(
            card, text=CLEANUP_PLACEHOLDER_TEXT, style=_style(t, "secondary_label"),
            wraplength=self.WRAP - 160, justify="left",
        )
        self.label_cleanup_placeholder.grid(row=1, column=1, sticky="w",
                                            padx=(gap_sm, 0), pady=(row_gap, 0))

    # -- state ------------------------------------------------------------- #

    def refresh_from_config(self) -> None:
        """Repaint every field from a freshly read effective configuration."""
        effective = config.get_effective()
        self.var_effective.set(str(effective.output.base_directory))
        self.var_source.set(_describe_source(effective))
        if effective.output.is_default:
            self.var_mode.set("default")
            self.var_path.set("")
        else:
            self.var_mode.set("custom")
            self.var_path.set(str(effective.output.base_directory))
        self._on_mode_change()

    def _on_mode_change(self) -> None:
        custom = self.var_mode.get() == "custom"
        state = "normal" if custom else "disabled"
        self.entry_path.configure(state=state)
        self.button_browse.configure(state=state)

    def _set_status(self, message: str, kind: str = "info") -> None:
        self._status_kind = kind
        self.var_status.set(message)
        style_name = {
            "success": "success_label",
            "error": "danger_label",
        }.get(kind, "secondary_label")
        try:
            self._status_label.configure(style=_style(self.theme, style_name))
        except tk.TclError:
            pass

    @property
    def status_kind(self) -> str:
        return self._status_kind

    def _log(self, message: str) -> None:
        if self._logger is not None:
            try:
                self._logger.warning(message)
            except Exception:
                pass

    # -- actions ----------------------------------------------------------- #

    def _default_browse(self):
        return filedialog.askdirectory(parent=self, title="Choose an output folder",
                                       initialdir=str(settings.remembered_dir(KEY_OUTPUT_BROWSE_DIR)))

    def _default_confirm(self, title: str, message: str) -> bool:
        return bool(messagebox.askyesno(title, message, parent=self))

    def browse(self) -> None:
        chosen = self._ask_directory()
        if not chosen:
            return
        folder = settings.selected_dir(chosen, is_file=False)
        if folder and config.validate_output_base(folder)[0] is not None:
            # Where Browse… opens next. A folder the output rule refuses is not remembered; nothing is saved as the
            # output location until Save.
            settings.set(KEY_OUTPUT_BROWSE_DIR, folder)
        self.var_mode.set("custom")
        self._on_mode_change()
        self.var_path.set(str(chosen))

    def save_output_base(self) -> bool:
        """Validate, persist atomically, then reload. True when it stuck."""
        if self.var_mode.get() == "default":
            return self._commit(None, "Output location reset to the default Downloads folder.")

        raw = self.var_path.get().strip()
        if not raw:
            self._set_status("Enter a folder, or choose the default location.", "error")
            return False

        resolved, reason = config.validate_output_base(raw)
        if resolved is None:
            # The reason is written for a person; nothing raw reaches the GUI.
            self._set_status(f"That folder cannot be used — {reason}.", "error")
            self._log(f"preferences: rejected output base {raw!r} ({reason})")
            return False
        return self._commit(resolved, f"Output location saved: {resolved}")

    def _commit(self, value, success_message: str) -> bool:
        try:
            ok = config.set_output_base(value)
        except ValueError as exc:
            self._set_status(f"That folder cannot be used — {exc}.", "error")
            self._log(f"preferences: {exc}")
            return False
        except OSError as exc:
            self._set_status("Your preferences could not be saved. The previous "
                             "setting is still in use.", "error")
            self._log(f"preferences: settings write raised {type(exc).__name__}: {exc}")
            self.refresh_from_config()
            return False
        if not ok:
            # settings.set rolls the in-memory value back on a failed write, so
            # refreshing shows what is genuinely still in force.
            self._set_status("Your preferences could not be saved. The previous "
                             "setting is still in use.", "error")
            self._log("preferences: atomic settings write failed; previous value retained")
            self.refresh_from_config()
            return False
        self.refresh_from_config()
        # Only now, with the new base genuinely in force, may the already-built
        # tool panels be told. Every failure path above returns first, so a
        # rejected or unsaved value can never reach a panel's display.
        output_paths.refresh_destination_hints()
        self._set_status(success_message, "success")
        return True

    def reset_preferences(self) -> bool:
        """Confirm, then clear mutable preferences only. True when it happened."""
        agreed = self._confirm(
            "Reset preferences?",
            "This clears your saved preferences: the last tool you had open, remembered "
            "folders, any custom output location, and the Light/Dark appearance, which "
            "goes back to Light.\n\n"
            "It does not delete downloaded data, models, logs, produced files or any of "
            "your own media, and it does not change the project's config.toml.\n\n"
            "Reset them now?",
        )
        if not agreed:
            self._set_status("Reset cancelled. Nothing was changed.", "info")
            return False

        if not config.reset_preferences():
            self._set_status("Preferences could not be reset. Your existing settings "
                             "file is unchanged.", "error")
            self._log("preferences: atomic reset failed; settings file left intact")
            self.refresh_from_config()
            return False

        self.refresh_from_config()
        # The default base is back in force, so the built panels must say so.
        output_paths.refresh_destination_hints()
        self._set_status("Preferences reset. Defaults are back in force.", "success")
        if self.theme.get("mode") == "compact":
            # The interpreter's root owns the Aqua role-button images and element generation; a style
            # mastered by this dialog would paint a private copy the shared elements never use (review M2).
            root = self.master.winfo_toplevel()
            bundle = appearance.build_bundle(ttk.Style(root), root=root)
            appearance.notify_listeners(bundle)
            self.apply_appearance(bundle)
        return True

    def repair_environment(self) -> bool:
        """Schedule a rebuild of the app's Python environment for the next start. True when it is scheduled.

        v0.7.0 acceptance D3: a damaged environment had no in-app way back -- Clear Downloaded Data rightly refuses to
        remove ``.venv`` while it holds the Qwen3 engine. This removes nothing: it records a request inside the venv
        (``shared.venv_integrity``) that the launcher honours on the next start with its ordinary repair, which keeps
        the engine, takes the engine's lease and rebuilds from the package files kept on this computer. The running
        app and any conversion in it are left alone.
        """
        if not self._confirm(REPAIR_CONFIRM_TITLE, REPAIR_CONFIRM_TEXT):
            self._set_status("Repair cancelled. Nothing was changed.", "info")
            return False
        if not venv_integrity.request_repair(Path(self._repo_root) / ".venv", "Preferences & Data"):
            self._set_status("The repair could not be scheduled: the app's environment folder could not be "
                             "written. Close the app and start it again with Setup_and_Run-audiobook-creation-tool, "
                             "which checks the environment as it starts.", "error")
            self._log("preferences: the environment repair request could not be written")
            return False
        self._set_status(REPAIR_SCHEDULED_TEXT, "success")
        self._log("preferences: environment repair scheduled for the next start")
        return True

    def review_earlier_files(self) -> None:
        """v0.8.2 Phase 6: list what earlier versions left behind and remove what the person accepts.

        Both the survey and the removal run off the Tk thread (``shared.legacy_cleanup``); this only asks and reports.
        The removal holds this copy's environment lease, so an install, a repair or a Qwen3/OmniVoice conversion
        refuses it and nothing is removed. Models, voices, settings and audio are never part of it.
        """
        if str(self.button_earlier.cget("state")) == "disabled":
            return
        self.button_earlier.configure(state="disabled")
        self._set_status(EARLIER_SEARCHING_TEXT, "info")
        root = Path(self._repo_root)
        self._off_tk(lambda: legacy_cleanup.survey(root), self._earlier_surveyed, daemon=True)

    def _off_tk(self, work, then, *, daemon: bool) -> None:
        """Run *work* on a worker thread and hand ``(ok, result)`` to *then* on the Tk thread (never after close)."""
        results: queue.Queue = queue.Queue()

        def run():
            try:
                results.put((True, work()))
            except Exception as exc:  # reported, never raised on a worker
                results.put((False, exc))

        threading.Thread(target=run, daemon=daemon).start()

        def poll():
            if not _is_alive(self):
                return
            try:
                ok, result = results.get_nowait()
            except queue.Empty:
                self.after(60, poll)
                return
            then(ok, result)

        poll()

    def _earlier_finished(self, message: str, kind: str) -> None:
        self._set_status(message, kind)
        try:
            self.button_earlier.configure(state="normal")
        except tk.TclError:
            pass

    def _earlier_surveyed(self, ok: bool, items) -> None:
        if not ok:
            self._log(f"preferences: the earlier-version survey failed: {items!r}")
            self._earlier_finished("What earlier versions left behind could not be checked. Nothing was removed.",
                                   "error")
            return
        accepted = [item.id for item in legacy_cleanup.offered(items)]
        if not accepted:
            self._earlier_finished(EARLIER_NOTHING_TEXT, "info")
            return
        if not self._confirm(EARLIER_CONFIRM_TITLE, legacy_cleanup.describe(items) + "\n\nRemove them now?"):
            self._earlier_finished(EARLIER_CANCELLED_TEXT, "info")
            return
        self._set_status(EARLIER_REMOVING_TEXT, "info")
        root = Path(self._repo_root)
        # Not a daemon: closing the app waits for the removal to finish rather than cutting it short.
        self._off_tk(lambda: legacy_cleanup.remove(root, accepted), self._earlier_removed, daemon=False)

    def _earlier_removed(self, ok: bool, outcome) -> None:
        if not ok:
            self._log(f"preferences: removing earlier-version files failed: {outcome!r}")
            self._earlier_finished("The files could not be removed. What is left stays; try again later.", "error")
            return
        self._log("preferences: earlier-version files: " + legacy_cleanup.summary(outcome))
        clean = outcome.removed and not outcome.refused and not outcome.skipped
        self._earlier_finished(legacy_cleanup.summary(outcome), "success" if clean else "error")

    def open_cleanup(self):
        """Open the Clear Downloaded Data review, or focus the open one."""
        self.cleanup_dialog = open_cleanup_dialog(
            self, self.theme, self.cleanup_dialog,
            repo_root=self._repo_root, start_cleanup=self._start_cleanup,
            close_application=self._close_application, logger=self._logger,
        )
        return self.cleanup_dialog

    def apply_appearance(self, bundle: dict) -> None:
        """Live Light/Dark refresh: re-apply this window's own background.

        Every ``Compact.*``-styled child already repaints on its own — the
        caller reconfigured those styles in place before calling this — so
        nothing here is destroyed and no field, selection or status message
        is lost. Fans out to the nested cleanup dialog if one is open.
        """
        self.theme = bundle or {}
        appearance.apply_native_appearance(self, self.theme)
        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            try:
                self.configure(background=colors["window"])
            except tk.TclError:
                pass
        if _is_alive(self.cleanup_dialog):
            self.cleanup_dialog.apply_appearance(bundle)

    def focus_dialog(self) -> None:
        """Bring this window forward — the single-instance path."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass

    def close(self) -> None:
        try:
            self.destroy()
        except tk.TclError:
            pass


# --------------------------------------------------------------------------- #
# Single-instance entry point
# --------------------------------------------------------------------------- #


def _is_alive(dialog) -> bool:
    try:
        return bool(dialog is not None and dialog.winfo_exists())
    except tk.TclError:
        return False


def open_preferences(master, theme=None, existing=None, **kwargs):
    """Focus the live Preferences dialog, or create the one instance.

    The caller keeps the returned reference and hands it back next time, which
    is what makes repeated activation focus rather than stack duplicates.
    """
    if _is_alive(existing):
        existing.focus_dialog()
        return existing
    dialog = PreferencesDialog(master, theme, **kwargs)
    dialog.focus_dialog()
    return dialog


# --------------------------------------------------------------------------- #
# Clear Downloaded Data — inventory and selection
# --------------------------------------------------------------------------- #


class CleanupDialog(tk.Toplevel):
    """The itemized downloaded-data review. Selects and confirms; deletes nothing.

    Safe by construction rather than by discipline:

    * every checkbox is created unchecked, on every open, and no selection is
      ever written down or read back — closing and reopening starts over;
    * a missing or unsafe item has no usable checkbox at all;
    * ``Review Selected Data…`` stays disabled until something eligible is
      deliberately ticked;
    * the size walk runs on a worker thread and every Tk update is applied on
      the main thread through ``after``, because a full ``.venv`` walk on the
      Tk thread would freeze the window.

    Accepting hands the request to the handoff and waits for the cleanup helper
    to acknowledge it. Only then is the application closed — and while that wait
    is in flight the buttons are disabled, so a second click cannot start a
    second helper.
    """

    WRAP = 620

    #: Milliseconds the success message stays on screen before the app closes,
    #: so the user reads why the window is going away.
    CLOSE_DELAY_MS = 700

    def __init__(self, master, theme=None, *, repo_root=None, start_cleanup=None,
                 close_application=None, logger=None, confirm_factory=None,
                 measure=True, close_delay=None):
        super().__init__(master)
        self.theme = theme or {}
        appearance.apply_native_appearance(self, self.theme)
        self._repo_root = paths.REPO_ROOT if repo_root is None else repo_root
        #: The production handoff: save the request, start the helper outside
        #: the virtual environment, and report whether it acknowledged.
        self._start_cleanup = (
            self._default_start_cleanup if start_cleanup is None else start_cleanup
        )
        self._close_application = (
            self._default_close_application if close_application is None
            else close_application
        )
        self._close_delay = self.CLOSE_DELAY_MS if close_delay is None else close_delay
        #: True from the moment a handoff begins until it fails. It never goes
        #: back to False after success, because success ends with the app gone.
        self._handoff_pending = False
        self._logger = logger
        self._confirm_factory = confirm_factory or CleanupConfirmationDialog

        self.title(maintenance.CLEANUP_DIALOG_TITLE)
        self.transient(master)
        self.resizable(True, True)

        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            self.configure(background=colors["window"])

        #: The request handed to the callback on the last acceptance. Held for
        #: the suite and for logging; never persisted.
        self.last_request = None
        self._closed = False
        self._after_id = None
        self._queue: queue.Queue = queue.Queue()
        self._vars: dict[str, tk.BooleanVar] = {}
        self._rows: dict[str, dict] = {}
        self.var_status = tk.StringVar(value=maintenance.NOTHING_SELECTED_TEXT)
        self._status_kind = "info"

        # Unmeasured first: the rows paint immediately and the sizes arrive
        # from the worker, so opening the dialog is never a stall.
        self.items = maintenance.inventory(self._repo_root, measure=False)
        self._build()
        self._on_selection_change()

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self.update_idletasks()
        self.minsize(max(560, self.winfo_reqwidth()), max(320, self.winfo_reqheight()))

        if measure:
            self.start_inventory()

    # -- construction ------------------------------------------------------ #

    def _build(self) -> None:
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        gap_md = _metric(t, "gap_md", 12)

        outer = ttk.Frame(self, style=_style(t, "window"), padding=gap_md)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(2, weight=1)

        ttk.Label(outer, text=maintenance.CLEANUP_DIALOG_TITLE,
                  style=_style(t, "title")).grid(row=0, column=0, sticky="w")
        ttk.Label(
            outer, text=maintenance.CLEANUP_INTRO, style=_style(t, "secondary_label"),
            wraplength=self.WRAP, justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(2, gap_md))

        # The one region allowed to grow: four rows today, and a local scroll
        # rather than a scrolling dialog if a later plan adds more.
        self.item_frame = ttk.Frame(outer, style=_style(t, "card"),
                                    padding=_metric(t, "card_pad", 14))
        self.item_frame.grid(row=2, column=0, sticky="nsew")
        self.item_frame.columnconfigure(0, weight=1)

        for index, item in enumerate(self.items):
            self._build_row(self.item_frame, index * 2, item)

        footer = ttk.Frame(outer, style=_style(t, "window"))
        footer.grid(row=3, column=0, sticky="ew", pady=(gap_md, 0))
        footer.columnconfigure(0, weight=1)

        self.label_status = ttk.Label(
            footer, textvariable=self.var_status, style=_style(t, "secondary_label"),
            wraplength=self.WRAP - 220, justify="left",
        )
        self.label_status.grid(row=0, column=0, sticky="w", padx=(0, gap_sm))
        self.button_cancel = ttk.Button(
            footer, text=maintenance.CANCEL_BUTTON_LABEL, style=_action_style(t, "cancel"),
            command=self.close,
        )
        self.button_cancel.grid(row=0, column=1, sticky="e", padx=(0, gap_sm))
        self.button_review = ttk.Button(
            footer, text=maintenance.REVIEW_BUTTON_LABEL,
            style=_action_style(t, "review"), command=self.review_selection,
            state="disabled",
        )
        self.button_review.grid(row=0, column=2, sticky="e")

        # Cancel is the safe landing place for the keyboard on open.
        self.button_cancel.focus_set()
        self.default_widget = self.button_cancel

    def _build_row(self, parent, row: int, item) -> None:
        t = self.theme
        gap_sm = _metric(t, "gap_sm", 8)
        parent.columnconfigure(0, weight=1)

        var = tk.BooleanVar(value=False)          # unchecked, always
        self._vars[item.asset_id] = var
        check = ttk.Checkbutton(
            parent, text=item.display_name, variable=var,
            style=_style(t, "checkbutton"), command=self._on_selection_change,
        )
        check.grid(row=row, column=0, sticky="w", pady=(gap_sm if row else 0, 0))
        if not item.selectable:
            check.configure(state="disabled")

        state = ttk.Label(parent, text=item.state_text,
                          style=_style(t, "secondary_label"))
        state.grid(row=row, column=1, sticky="e", padx=(gap_sm, gap_sm),
                   pady=(gap_sm if row else 0, 0))
        size = ttk.Label(parent, text=item.size_text, style=_style(t, "label"))
        size.grid(row=row, column=2, sticky="e", pady=(gap_sm if row else 0, 0))

        detail = ttk.Label(
            parent, text=self._detail_text(item), style=_style(t, "secondary_label"),
            wraplength=self.WRAP - 40, justify="left",
        )
        detail.grid(row=row + 1, column=0, columnspan=3, sticky="w", padx=(20, 0))

        self._rows[item.asset_id] = {
            "check": check, "state": state, "size": size, "detail": detail,
        }

    @staticmethod
    def _detail_text(item) -> str:
        """The consequence, or the reason this item cannot be chosen."""
        return item.problem if item.problem else item.consequence

    # -- background inventory --------------------------------------------- #

    def start_inventory(self) -> None:
        """Measure sizes off the Tk thread; results land through :meth:`_poll`."""
        root = self._repo_root
        result_queue = self._queue

        def work():
            try:
                result_queue.put(("items", maintenance.inventory(root, measure=True)))
            except Exception as exc:                      # never kill the worker
                result_queue.put(("error", exc))

        self._worker = threading.Thread(target=work, daemon=True)
        self._worker.start()
        self._poll()

    def _poll(self) -> None:
        """Drain the worker's queue on the main thread. Safe after close."""
        if self._closed or not self._alive():
            return
        try:
            kind, payload = self._queue.get_nowait()
        except queue.Empty:
            self._after_id = self.after(60, self._poll)
            return
        if kind == "items":
            self.apply_measured(payload)
        else:
            self._log(f"cleanup inventory failed: {payload!r}")
            self._set_status("Some sizes could not be read. Nothing was changed.",
                             "error")

    def _alive(self) -> bool:
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def apply_measured(self, items) -> None:
        """Repaint sizes and details from a measured snapshot.

        Every write is guarded: the worker can finish after the user has closed
        the window, and updating a destroyed widget must be a no-op rather than
        a traceback.
        """
        if self._closed or not self._alive():
            return
        self.items = tuple(items)
        try:
            for item in self.items:
                widgets = self._rows.get(item.asset_id)
                if not widgets:
                    continue
                widgets["state"].configure(text=item.state_text)
                widgets["size"].configure(text=item.size_text)
                widgets["detail"].configure(text=self._detail_text(item))
                if not item.selectable:
                    # A target that became unsafe while we measured loses both
                    # its tick and its control.
                    self._vars[item.asset_id].set(False)
                    widgets["check"].configure(state="disabled")
        except tk.TclError:
            return
        self._on_selection_change()

    # -- selection --------------------------------------------------------- #

    def selected_ids(self) -> tuple[str, ...]:
        """Ticked *and* eligible, in catalog order. Never anything else."""
        eligible = {i.asset_id for i in self.items if i.selectable}
        return tuple(
            item.asset_id for item in self.items
            if item.asset_id in eligible and self._vars[item.asset_id].get()
        )

    def _on_selection_change(self) -> None:
        chosen = self.selected_ids()
        try:
            summary = maintenance.summarise_selection(self.items, chosen)
        except maintenance.MaintenanceError:
            # Cannot happen through the UI; if it ever did, refuse to proceed
            # rather than describe a selection we could not verify.
            self._set_status(maintenance.NOTHING_SELECTED_TEXT, "info")
            self._set_review_enabled(False)
            return
        self._set_status(maintenance.selected_total_text(summary), "info")
        self._set_review_enabled(bool(summary.asset_ids))

    def _set_review_enabled(self, enabled: bool) -> None:
        try:
            self.button_review.configure(state="normal" if enabled else "disabled")
        except tk.TclError:
            pass

    def _set_status(self, message: str, kind: str = "info") -> None:
        self._status_kind = kind
        self.var_status.set(message)
        style_name = {"success": "success_label", "error": "danger_label"}.get(
            kind, "secondary_label"
        )
        try:
            self.label_status.configure(style=_style(self.theme, style_name))
        except tk.TclError:
            pass

    @property
    def status_kind(self) -> str:
        return self._status_kind

    def _log(self, message: str) -> None:
        if self._logger is not None:
            try:
                self._logger.warning(message)
            except Exception:
                pass

    # -- review and confirm ------------------------------------------------ #

    def build_confirmation(self):
        """The confirmation window for the current selection, built fresh.

        Split from :meth:`review_selection` so the suite can inspect and drive
        the real dialog without entering its modal loop.
        """
        chosen = self.selected_ids()
        body = maintenance.confirmation_body(self.items, chosen)
        return self._confirm_factory(self, body, len(chosen), self.theme)

    def _default_start_cleanup(self, request):
        """The shipped handoff. Persisting and spawning live outside this module."""
        return cleanup_state.start_cleanup(request, self._repo_root,
                                           logger=self._logger)

    def _default_close_application(self) -> None:
        """Close the whole application, not just this window."""
        try:
            self.nametowidget(".").destroy()
        except tk.TclError:
            pass

    def review_selection(self) -> bool:
        """Confirm, then hand one validated request to the callback.

        Returns True only when the callback accepted it. Declining, or a
        callback that refuses, changes nothing at all.
        """
        chosen = self.selected_ids()
        if not chosen:
            self._set_status(maintenance.NOTHING_SELECTED_TEXT, "info")
            return False
        if self._handoff_pending:
            return False

        window = self.build_confirmation()
        if not window.show():
            self._set_status("Cleanup cancelled. Nothing was changed.", "info")
            return False
        return self.submit(chosen)

    def _set_busy(self, busy: bool) -> None:
        """Disable the controls while a handoff is in flight, and re-enable after.

        Repeated clicks cannot reach the handoff a second time — the flag is
        checked as well — but a dead-looking button during a bounded wait is
        also what tells the user the click landed.
        """
        state = "disabled" if busy else "normal"
        for widget in (getattr(self, "button_review", None),
                       getattr(self, "button_cancel", None)):
            try:
                if widget is not None:
                    widget.configure(state=state)
            except tk.TclError:
                pass
        if not busy:
            self._on_selection_change()

    def submit(self, chosen) -> bool:
        """Validate, build the immutable request, and hand it to the callback.

        True means the cleanup helper positively acknowledged the request and
        the application is closing. False means nothing was written, nothing was
        started and nothing was removed — and it says so.
        """
        if self._handoff_pending:
            return False
        try:
            request = maintenance.build_request(chosen)
        except maintenance.MaintenanceError as exc:
            self._log(f"cleanup request refused: {exc}")
            self._set_status("That selection could not be prepared. Nothing was "
                             "changed.", "error")
            return False

        self.last_request = request
        self._handoff_pending = True
        self._set_busy(True)
        self._set_status(maintenance.CLEANUP_PREPARING_MESSAGE, "info")
        try:
            self.update_idletasks()
        except tk.TclError:
            pass

        outcome = None
        try:
            outcome = self._start_cleanup(request)
        except Exception as exc:                      # a callback must never crash us
            self._log(f"cleanup handoff raised {type(exc).__name__}: {exc}")
            outcome = None

        if not outcome:
            # Fail closed: say so exactly, and leave everything usable.
            detail = getattr(outcome, "detail", "") or ""
            message = maintenance.CLEANUP_FAILED_MESSAGE
            if detail:
                message = f"{message} {detail}"
            self._handoff_pending = False
            self._set_busy(False)
            self._set_status(message, "error")
            self._log("cleanup did not start; no data was changed")
            return False

        self._set_status(maintenance.CLEANUP_SCHEDULED_MESSAGE, "success")
        self._log(f"cleanup acknowledged for {', '.join(request.asset_ids)}; closing")
        self._close_after_acceptance()
        return True

    def _close_after_acceptance(self) -> None:
        """Close the application, briefly after the success message is painted."""
        if self._close_delay and self._close_delay > 0:
            try:
                self.after(self._close_delay, self._close_application)
                return
            except tk.TclError:
                pass
        self._close_application()

    def close(self) -> None:
        """Cancel: stop polling first, then destroy. Nothing is written."""
        self._closed = True
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        try:
            self.destroy()
        except tk.TclError:
            pass

    def focus_dialog(self) -> None:
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass

    def apply_appearance(self, bundle: dict) -> None:
        """Live Light/Dark refresh — see ``PreferencesDialog.apply_appearance``."""
        self.theme = bundle or {}
        appearance.apply_native_appearance(self, self.theme)
        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            try:
                self.configure(background=colors["window"])
            except tk.TclError:
                pass


def open_cleanup_dialog(master, theme=None, existing=None, **kwargs):
    """Focus the live cleanup review, or create the one instance."""
    if _is_alive(existing):
        existing.focus_dialog()
        return existing
    dialog = CleanupDialog(master, theme, **kwargs)
    dialog.focus_dialog()
    return dialog


# --------------------------------------------------------------------------- #
# The strong confirmation
# --------------------------------------------------------------------------- #


class CleanupConfirmationDialog(tk.Toplevel):
    """One custom confirmation, never a generic Yes/No box.

    Cancel is the focused default and the destructive button never is, so a
    reflexive Return dismisses the dialog safely. Escape and the window close
    control both cancel. There is no "don't ask again": the window is rebuilt
    from the live selection every time it is needed.
    """

    #: Wide enough that each item's consequence stays on one line. Every line
    #: that wraps costs ~19px of height, and with all four items selected this
    #: is the difference between comfortably inside the 920x600 supported
    #: minimum and pressing against it.
    WRAP = 780

    def __init__(self, master, body: str, count: int, theme=None):
        super().__init__(master)
        self.theme = theme or {}
        appearance.apply_native_appearance(self, self.theme)
        t = self.theme
        self.title(maintenance.CONFIRM_TITLE)
        self.transient(master)
        self.resizable(False, False)

        colors = t.get("colors") or {}
        if t.get("ttk_active") and colors.get("window"):
            self.configure(background=colors["window"])

        self.result = False
        self.body_text = body

        pad = _metric(t, "gap_md", 12)
        gap_sm = _metric(t, "gap_sm", 8)

        outer = ttk.Frame(self, style=_style(t, "window"), padding=pad)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text=maintenance.CONFIRM_TITLE,
                  style=_style(t, "heading")).pack(anchor="w", pady=(0, gap_sm))
        self.label_message = ttk.Label(
            outer, text=body, style=_style(t, "label"),
            wraplength=self.WRAP, justify="left",
        )
        self.label_message.pack(anchor="w")

        actions = ttk.Frame(outer, style=_style(t, "window"))
        actions.pack(fill="x", pady=(pad, 0))
        self.btn_confirm = ttk.Button(
            actions, text=maintenance.confirmation_button_label(count),
            style=_action_style(t, "confirm_destructive"), command=self.confirm,
        )
        self.btn_confirm.pack(side="right")
        self.btn_cancel = ttk.Button(
            actions, text=maintenance.CANCEL_BUTTON_LABEL,
            style=_action_style(t, "cancel"), command=self.cancel,
        )
        self.btn_cancel.pack(side="right", padx=(0, gap_sm))

        # Recorded as well as set: focus cannot be observed reliably on a
        # withdrawn root, so the intended default is stated explicitly.
        self.default_widget = self.btn_cancel
        self.btn_cancel.focus_set()

        self.bind("<Escape>", lambda _e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.update_idletasks()

    def cancel(self) -> None:
        self.result = False
        self._finish()

    def confirm(self) -> None:
        self.result = True
        self._finish()

    def _finish(self) -> None:
        try:
            self.grab_release()
        except tk.TclError:
            pass
        try:
            self.destroy()
        except tk.TclError:
            pass

    def apply_appearance(self, bundle: dict) -> None:
        """Live Light/Dark refresh — see ``PreferencesDialog.apply_appearance``.

        Unreachable in practice while :meth:`show` holds its modal grab (the
        toggle lives in the blocked launcher window), but kept for interface
        consistency with the other app-owned dialogs in this module.
        """
        self.theme = bundle or {}
        appearance.apply_native_appearance(self, self.theme)
        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            try:
                self.configure(background=colors["window"])
            except tk.TclError:
                pass

    def show(self) -> bool:
        """Run modally and report the choice. False on every safe exit."""
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.wait_window()
        return bool(self.result)


# --------------------------------------------------------------------------- #
# The once-per-launch configuration warning
# --------------------------------------------------------------------------- #


class ConfigWarningDialog(tk.Toplevel):
    """One non-modal window carrying the whole aggregated summary.

    Deliberately not a ``messagebox``: it must not block, and it must be one
    window for every diagnostic rather than one per bad key.
    """

    def __init__(self, master, summary: str, theme=None):
        super().__init__(master)
        self.theme = theme or {}
        appearance.apply_native_appearance(self, self.theme)
        t = self.theme
        self.title("Configuration warnings")
        self.transient(master)

        colors = t.get("colors") or {}
        if t.get("ttk_active") and colors.get("window"):
            self.configure(background=colors["window"])

        pad = _metric(t, "content_pad", 16)
        gap_sm = _metric(t, "gap_sm", 8)
        gap_md = _metric(t, "gap_md", 12)

        outer = ttk.Frame(self, style=_style(t, "window"), padding=pad)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Some settings could not be used",
                  style=_style(t, "heading")).pack(anchor="w")
        ttk.Label(
            outer,
            text="The application started normally using safe default values. "
                 "You can carry on; fix these when convenient.",
            style=_style(t, "secondary_label"), wraplength=460, justify="left",
        ).pack(anchor="w", pady=(gap_sm, gap_md))
        self.label_summary = ttk.Label(
            outer, text=summary, style=_style(t, "label"), wraplength=460, justify="left"
        )
        self.label_summary.pack(anchor="w")
        ttk.Label(
            outer, text="Full technical details are in the session log.",
            style=_style(t, "secondary_label"), wraplength=460, justify="left",
        ).pack(anchor="w", pady=(gap_md, gap_md))

        ttk.Button(outer, text="Continue", style=_action_style(t, "continue"),
                   command=self.destroy).pack(anchor="e")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        self.minsize(max(420, self.winfo_reqwidth()), max(200, self.winfo_reqheight()))

    def apply_appearance(self, bundle: dict) -> None:
        """Live Light/Dark refresh — see ``PreferencesDialog.apply_appearance``."""
        self.theme = bundle or {}
        appearance.apply_native_appearance(self, self.theme)
        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            try:
                self.configure(background=colors["window"])
            except tk.TclError:
                pass


def present_launch_warnings(master, theme=None, logger=None, dialog_factory=None):
    """Show the aggregated configuration summary at most once per process.

    Returns the summary that was presented, or ``None`` when there was nothing
    actionable to say (or the guard had already been consumed). The technical
    detail goes to the log; only the human-readable summary reaches the window.
    """
    effective = config.get_effective()
    summary = config.take_launch_warning()
    if not summary:
        return None

    if logger is not None:
        for line in effective.technical_details():
            try:
                logger.warning("configuration: %s", line)
            except Exception:
                pass

    factory = dialog_factory if dialog_factory is not None else ConfigWarningDialog
    try:
        factory(master, summary, theme)
    except tk.TclError:
        # No display (headless). The summary is already in the log; never let
        # a warning about configuration become a startup failure.
        pass
    return summary


# --------------------------------------------------------------------------- #
# What the last cleanup actually did, shown once on the next launch
# --------------------------------------------------------------------------- #


class CleanupResultDialog(tk.Toplevel):
    """One summary of a finished cleanup: every item, its outcome, what to do next.

    Non-modal and dismissible, like the configuration warning: reporting what
    already happened must never block a launch.
    """

    WRAP = 520

    def __init__(self, master, result, theme=None):
        super().__init__(master)
        self.theme = theme or {}
        appearance.apply_native_appearance(self, self.theme)
        t = self.theme
        self.result = result
        self.title(maintenance.RESULT_DIALOG_TITLE)
        self.transient(master)

        colors = t.get("colors") or {}
        if t.get("ttk_active") and colors.get("window"):
            self.configure(background=colors["window"])

        pad = _metric(t, "content_pad", 16)
        gap_sm = _metric(t, "gap_sm", 8)
        gap_md = _metric(t, "gap_md", 12)

        outer = ttk.Frame(self, style=_style(t, "window"), padding=pad)
        outer.pack(fill="both", expand=True)

        self.heading_text = maintenance.result_heading(result)
        ttk.Label(outer, text=self.heading_text, style=_style(t, "heading")).pack(
            anchor="w"
        )
        self.body_text = maintenance.result_body(result)
        self.label_body = ttk.Label(
            outer, text=self.body_text, style=_style(t, "label"),
            wraplength=self.WRAP, justify="left",
        )
        self.label_body.pack(anchor="w", pady=(gap_sm, gap_md))
        ttk.Label(
            outer, text=maintenance.RESULT_LOG_LINE,
            style=_style(t, "secondary_label"), wraplength=self.WRAP, justify="left",
        ).pack(anchor="w", pady=(0, gap_md))

        self.button_close = ttk.Button(outer, text="Continue",
                                       style=_action_style(t, "continue"),
                                       command=self.destroy)
        self.button_close.pack(anchor="e")
        self.button_close.focus_set()

        self.bind("<Escape>", lambda _e: self.destroy())
        self.update_idletasks()
        self.minsize(max(420, self.winfo_reqwidth()), max(220, self.winfo_reqheight()))

    def apply_appearance(self, bundle: dict) -> None:
        """Live Light/Dark refresh — see ``PreferencesDialog.apply_appearance``."""
        self.theme = bundle or {}
        appearance.apply_native_appearance(self, self.theme)
        colors = self.theme.get("colors") or {}
        if self.theme.get("ttk_active") and colors.get("window"):
            try:
                self.configure(background=colors["window"])
            except tk.TclError:
                pass


def present_cleanup_result(master, theme=None, repo_root=None, logger=None,
                           dialog_factory=None):
    """Show the last cleanup's outcome once, if there is one to show.

    Returns the result that was presented, or ``None``. Reading executes
    nothing: an unusable record is logged and moved aside by the state layer,
    never acted on. The record is retired only after the window was built, so a
    failure to display it does not lose the report.
    """
    root = paths.REPO_ROOT if repo_root is None else repo_root
    try:
        result = cleanup_state.load_result(root)
    except Exception:
        result = None
    if result is None:
        return None

    if logger is not None:
        try:
            for outcome in result.outcomes:
                logger.info("cleanup %s: %s %s", outcome.asset_id, outcome.status,
                            outcome.message)
        except Exception:
            pass

    factory = dialog_factory if dialog_factory is not None else CleanupResultDialog
    try:
        factory(master, result, theme)
    except tk.TclError:
        # No display. Leave the record in place so the next launch can report it
        # rather than silently discarding what happened.
        return None
    cleanup_state.mark_result_presented(root, result)
    return result
