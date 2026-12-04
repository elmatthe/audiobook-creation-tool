"""qwen3_install_ui.py — the "Install / repair Qwen3 voices" dialog: the one in-app way to get the voices.

Owner rulings it implements (``Decisions.md``, 2026-10-19, CP6):

* Q2 — CustomVoice (Aiden, Ryan) and Base (the six clones) install independently, plus "Install Both"; the sizes are on
  the buttons and again in the confirmation, **before** anything is acquired; nothing downloads on ordinary launch,
  only when a button here is pressed and confirmed.
* The same dialog serves a first-time user and an existing user (or one who declined earlier): it is reachable from the
  voice panel whenever a Qwen3 voice is selected, and "Check and repair" re-verifies what is installed.
* Q3/Q4 — it states where Qwen3 will run (GPU or CPU, honestly) and, on a platform where the voices are not yet
  available, offers nothing to install.
* v0.7.0 P04C — it says which voice engine is in use (an earlier version's ``.venv-qwen3`` or ``.venv/engines/qwen3``)
  and, separately, where a new one is installed (:func:`location_text`), from the runtime's path authority.
* v0.7.0 P03D — the maintainer's reference-transcript workflow is a developer tool: its button
  (:data:`DEVELOPER_TOOLS_LABEL`) is created only when ``config.toml`` sets ``developer_mode = true``. Installing,
  repairing and all eight voices are the same in both modes.

Two layers, so the logic is testable without a display:

* :class:`SetupSession` -- no Tk. Runs ``qwen3_setup`` on one worker thread and reports through a queue. The worker never
  touches a widget; the dialog drains the queue on the main thread.
* :func:`build_dialog` -- the window. Returns the window without waiting on it (like the app's other dialogs) so a test
  can inspect and drive it; :func:`run_dialog` adds the modal wait.
"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from shared import appearance, venv_layout
from tts import qwen3_runtime as rt
from tts import qwen3_setup as su
from tts import runtime_support
from tts import setup_support

POLL_MS = 150

#: The one entry point to the reference-transcript tools, shown only in developer mode (v0.7.0 P03D).
DEVELOPER_TOOLS_LABEL = "Developer tools → Reference transcripts..."


# --------------------------------------------------------------------------- #
# The session: no Tk
# --------------------------------------------------------------------------- #
class SetupSession:
    """One install/repair at a time, run on a worker thread, reported through :attr:`events`.

    ``events`` carries ``("progress", su.Progress)``, for an analysis one ``("analysis", su.RepairPlan)``, and finally
    exactly one ``("done", su.SetupResult)``. Cancellation is a flag the installer checks between blocks; whatever
    completed is kept.
    """

    def __init__(self, *, thread_factory: Callable[..., threading.Thread] = threading.Thread) -> None:
        self._thread_factory = thread_factory
        self._thread: Optional[threading.Thread] = None
        self._cancel = threading.Event()
        self.events: "queue.Queue[tuple[str, object]]" = queue.Queue()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def cancel(self) -> None:
        self._cancel.set()

    def prepare_install(self, components) -> list[str]:
        """The lines to show before confirming: what will be downloaded, how big, what is reused."""
        return su.describe_plan(su.plan_install(components))

    def start_install(self, components) -> bool:
        return self._start(su.install, list(components))

    def start_analysis(self, components=None) -> bool:
        """Phase one of 'Check and repair': a read-only full check. Reports one ("analysis", RepairPlan), then "done"."""
        chosen = list(components) if components is not None else installed_or_partial_components()

        def run(progress, cancel_check):
            plan = su.analyze_repair(chosen, progress=progress, cancel_check=cancel_check)
            self.events.put(("analysis", plan))
            return su.SetupResult(True, "Check finished.")

        return self._start_job(run)

    def start_repair(self, plan) -> bool:
        """Phase two: act on the plan the user has seen and confirmed."""
        return self._start_job(lambda progress, cancel_check: su.repair(
            plan.components, plan=plan, progress=progress, cancel_check=cancel_check))

    def _start(self, operation, components) -> bool:
        if not components:
            return False
        return self._start_job(lambda progress, cancel_check: operation(
            components, progress=progress, cancel_check=cancel_check))

    def _start_job(self, job) -> bool:
        if self.running:
            return False
        self._cancel.clear()

        def run() -> None:
            try:
                result = job(lambda p: self.events.put(("progress", p)), self._cancel.is_set)
            except setup_support.SetupCancelled:
                result = su.SetupResult(False, "Cancelled. What was completed is kept.", cancelled=True)
            except (setup_support.SetupError, rt.Qwen3Unavailable) as exc:
                result = su.SetupResult(False, str(exc))
            except Exception as exc:  # noqa: BLE001 - the dialog must always get a result
                result = su.SetupResult(False, f"The operation stopped unexpectedly: {exc}")
            self.events.put(("done", result))

        self._thread = self._thread_factory(target=run, daemon=True)
        self._thread.start()
        return True

    def drain(self) -> list[tuple[str, object]]:
        out: list[tuple[str, object]] = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                return out


def installed_or_partial_components() -> list[str]:
    """Models that have a folder on disk (installed, partial or damaged); what 'Check and repair' looks at."""
    return [key for key in rt.MODEL_KEYS if rt.model_spec(key).directory.exists()]


# --------------------------------------------------------------------------- #
# What the dialog says about the present state
# --------------------------------------------------------------------------- #
def state_lines() -> list[str]:
    """Plain-language state: the platform, the engine, each model, where it will run."""
    if not rt.platform_supported():
        return [rt.platform_reason()]
    lines = []
    ok, reason = rt.environment_status()
    lines.append("Voice engine: installed." if ok else f"Voice engine: {_short(reason)}")
    for key in rt.MODEL_KEYS:
        spec = rt.model_spec(key)
        ok, reason = rt.model_status(key)
        if key == rt.MODEL_CUSTOMVOICE:  # the presets by their current registry labels (v0.7.0 P02A), never a fixed name
            voices = " and ".join(v.label for v in rt.QWEN3_VOICES if v.model_key == key)
        else:
            voices = "the six cloned voices"
        lines.append(f"{spec.label} model ({voices}): " + ("installed." if ok else _short(reason)))
        if key == rt.MODEL_BASE and ok:  # the shipped transcripts (v0.7.0 P03C), never a local store
            ok, reason = rt.bundle_status()
            lines.append("Cloned voice transcripts: included with the app." if ok
                         else f"Cloned voice transcripts: {_short(reason)}")
            if rt.developer_mode():  # say so whenever a developer's selection, not the bundle, decides (P03D)
                from tts import qwen3_clone_setup

                selected = qwen3_clone_setup.selected_voice_ids()
                if selected:
                    lines.append(f"Developer mode: {len(selected)} cloned voice(s) narrate with a locally selected "
                                 "transcript on this computer.")
    lines.append(rt.hardware_summary())
    return lines


def location_text() -> str:
    """Where the voice engine in use is, where a new one goes, and where the models are (v0.8.2 Phase 5A).

    Read from the runtime's path authority (``rt.venv_dir``/``rt.is_canonical``) and status, never inferred here: on a
    copy an earlier version set up, the engine in use is the one it installed (``.venv\\engines\\qwen3`` or the older
    ``.venv-qwen3``), which has not moved; a new or rebuilt engine always goes to ``.venv-engines\\qwen3``; once that one
    has finished installing it is the one in use, healthy or not, and an older folder is never used in its place.
    Nothing here invites deleting folders inside the app's environment.
    """
    if not rt.platform_supported():
        return "Nothing is downloaded until you press one of these buttons and confirm."
    in_use, canonical = rt.venv_dir(), rt.engine_venv_dir()
    new_place = runtime_support.shown_path(canonical)
    older = [folder for folder in (rt.nested_venv_dir(), rt.legacy_venv_dir())
             if os.path.lexists(folder) and not venv_layout.same_path(folder, in_use)]
    if not rt.is_canonical(in_use):
        old_place = runtime_support.shown_path(in_use)
        engine = (f"This copy uses the voice engine an earlier version installed in {old_place}; it has not been moved. "
                  f"A new or rebuilt engine is installed in {new_place} instead, and {old_place} keeps working until "
                  "the new one has passed its checks.")
    elif not os.path.lexists(canonical):
        engine = f"The voice engine will be installed in {new_place}."
    elif not older:
        engine = f"The voice engine is in {new_place}."
    elif rt.environment_status()[0]:
        engine = (f"The voice engine in use is in {new_place}. The older engine in {runtime_support.shown_path(older[0])} is no "
                  "longer used; this app does not delete it.")
    else:
        engine = (f"The voice engine in use is in {new_place}, and it needs to be repaired (see above). The older engine "
                  f"in {runtime_support.shown_path(older[0])} is not used in its place; this app does not delete it.")
    return (f"Nothing is downloaded until you press one of these buttons and confirm. {engine} The models are under "
            f"{runtime_support.shown_path(rt.models_root())}. The voice engine is not part of the app's own dependencies: "
            "rebuilding or clearing those leaves it alone.")


def _short(reason: str) -> str:
    """The first sentence of a status reason, without its instruction (the buttons below are the instruction)."""
    first = reason.split(". ")[0].rstrip(".")
    return first + "."


def button_labels() -> dict[str, str]:
    custom, base = rt.model_spec(rt.MODEL_CUSTOMVOICE), rt.model_spec(rt.MODEL_BASE)
    return {
        "customvoice": f"Install CustomVoice ({runtime_support.format_bytes(custom.total_bytes)})",
        "base": f"Install Base ({runtime_support.format_bytes(base.total_bytes)})",
        "both": f"Install Both ({runtime_support.format_bytes(su.both_total_download_bytes())})",
    }


# --------------------------------------------------------------------------- #
# The window
# --------------------------------------------------------------------------- #
def _ask_yes_no(parent: tk.Misc, title: str, message: str) -> bool:
    """The plain confirmation used when the host panel does not hand in its own."""
    from tkinter import messagebox

    return bool(messagebox.askyesno(title=title, message=message, parent=parent))


def build_dialog(parent: tk.Misc, *, theme: Optional[dict] = None, session: Optional[SetupSession] = None,
                 confirm: Optional[Callable[[tk.Misc, str, str], bool]] = None,
                 style_name: Optional[Callable[[Optional[dict], str], str]] = None,
                 on_change: Optional[Callable[[], None]] = None,
                 open_clones: Optional[Callable[[tk.Misc], None]] = None) -> tk.Toplevel:
    """Build the dialog and return it, without waiting on it.

    The returned window exposes what a test needs: ``session``, the buttons (``btn_customvoice``, ``btn_base``,
    ``btn_both``, ``btn_repair``, ``btn_clones``, ``btn_cancel``, ``btn_close``), ``state_var``, ``message_var``, ``progress`` and
    ``poll()`` (one main-thread drain of the worker's queue) / ``refresh()`` (re-read the installed state).
    ``btn_clones`` is ``None`` unless developer mode is on: in normal mode the button is never created.

    ``confirm`` and ``style_name`` are handed in by the host panel (the TTS panel, which has adopted the shared job
    foundation); this module deliberately imports none of that foundation itself. Without ``style_name`` every widget
    gets the native style (``""``).
    """
    theme = theme or {}
    session = session or SetupSession()
    confirm = confirm or _ask_yes_no
    st = (lambda key: style_name(theme, key)) if style_name is not None else (lambda key: "")
    # v0.8.1 outlined roles: each button names its stable action (appearance.BUTTON_ACTION_ROLES).
    role = lambda action: st(appearance.button_style_key(action))  # noqa: E731

    win = tk.Toplevel(parent)
    appearance.apply_native_appearance(win, theme)
    win.title("Install / repair Qwen3 voices")
    try:
        win.transient(parent.winfo_toplevel())
    except tk.TclError:
        pass
    win.resizable(False, False)
    colors = theme.get("colors") or {}
    if colors:
        try:
            win.configure(background=colors["window"])
        except tk.TclError:
            pass

    body = ttk.Frame(win, padding=16, style=st("window"))
    body.pack(fill=tk.BOTH, expand=True)
    win.session = session
    win.confirmed = confirm

    state_var, message_var = tk.StringVar(value=""), tk.StringVar(value="")
    win.state_var, win.message_var = state_var, message_var
    ttk.Label(body, textvariable=state_var, justify=tk.LEFT, wraplength=520, style=st("label")).pack(anchor="w")

    actions = ttk.Frame(body, style=st("window"))
    actions.pack(anchor="w", pady=(14, 0))
    labels = button_labels()
    win.btn_customvoice = ttk.Button(actions, text=labels["customvoice"], style=role("install"),
                                     command=lambda: _install(["customvoice"]))
    win.btn_base = ttk.Button(actions, text=labels["base"], style=role("install"), command=lambda: _install(["base"]))
    win.btn_both = ttk.Button(actions, text=labels["both"], style=role("install"), command=lambda: _install(["both"]))
    for column, button in enumerate((win.btn_customvoice, win.btn_base, win.btn_both)):
        button.grid(row=0, column=column, padx=(0, 8))
    win.btn_repair = ttk.Button(actions, text="Check and repair", style=role("repair"), command=lambda: _repair())
    win.btn_repair.grid(row=1, column=0, sticky="w", pady=(8, 0))
    win.btn_clones = None
    if rt.developer_mode():
        win.btn_clones = ttk.Button(actions, text=DEVELOPER_TOOLS_LABEL, style=role("developer_tools"),
                                    command=lambda: _clones())
        win.btn_clones.grid(row=1, column=1, columnspan=2, sticky="w", pady=(8, 0))

    location_var = tk.StringVar(value="")
    win.location_var = location_var
    ttk.Label(body, textvariable=location_var, justify=tk.LEFT, wraplength=520,
              style=st("secondary_label") or st("label")).pack(anchor="w", pady=(12, 0))

    win.progress = ttk.Progressbar(body, orient=tk.HORIZONTAL, mode="determinate", maximum=1000, length=520,
                                   style=st("progressbar"))
    win.progress.pack(anchor="w", pady=(14, 0))
    ttk.Label(body, textvariable=message_var, justify=tk.LEFT, wraplength=520, style=st("label")).pack(
        anchor="w", pady=(4, 0))

    footer = ttk.Frame(body, style=st("window"))
    footer.pack(anchor="e", pady=(16, 0))
    win.btn_cancel = ttk.Button(footer, text="Cancel install", style=role("cancel"), command=lambda: _cancel())
    win.btn_close = ttk.Button(footer, text="Close", style=role("close"), command=lambda: _close())
    win.btn_close.pack(side=tk.RIGHT)
    win.btn_cancel.pack(side=tk.RIGHT, padx=(0, 8))

    state = {"closing": False, "polling": None, "plan": None}

    def refresh() -> None:
        state_var.set("\n".join(line for line in state_lines() if line))
        location_var.set(location_text())  # re-read: an install or repair can change which engine is in use
        running = session.running
        supported = rt.platform_supported()
        installed = {key: rt.model_status(key)[0] for key in rt.MODEL_KEYS}
        enable = supported and not running
        _set(win.btn_customvoice, enable and not installed["customvoice"])
        _set(win.btn_base, enable and not installed["base"])
        _set(win.btn_both, enable and not all(installed.values()))
        _set(win.btn_repair, enable and bool(installed_or_partial_components() or rt.venv_dir().exists()))  # engine-only too
        if win.btn_clones is not None:
            _set(win.btn_clones, enable and installed["base"] and rt.environment_status()[0])
        _set(win.btn_cancel, running)
        _set(win.btn_close, not running)

    def _set(button, enabled: bool) -> None:
        button.configure(state=tk.NORMAL if enabled else tk.DISABLED)

    def _install(components) -> None:
        try:
            lines = session.prepare_install(components)
        except setup_support.SetupError as exc:
            message_var.set(str(exc))
            return
        if lines == ["Everything you selected is already installed."]:
            message_var.set(lines[0])
            return
        question = "\n".join(lines) + "\n\nDownload and install now? You can cancel at any time."
        if not confirm(win, "Install Qwen3 voices", question):
            return
        if session.start_install(components):
            message_var.set("Starting...")
            win.progress.configure(value=0)
            refresh()
            _schedule()

    def _repair() -> None:
        """Phase one: check everything read-only. What it found, and what fixing it would download, is shown and
        confirmed before anything is changed (see ``poll``)."""
        if not (installed_or_partial_components() or rt.venv_dir().exists()):
            message_var.set("Nothing is installed yet, so there is nothing to repair.")
            return
        if session.start_analysis():
            message_var.set("Checking the Qwen3 engine and every installed file (this can take a minute)...")
            win.progress.configure(value=0)
            refresh()
            _schedule()

    def _cancel() -> None:
        session.cancel()
        message_var.set("Cancelling...")
        _set(win.btn_cancel, False)

    def _clones() -> None:
        """The maintainer's local transcript workflow for the six clones (its own dialog); normal use needs none."""
        if not rt.developer_mode():  # the button exists only in developer mode; a stray call is refused too
            message_var.set(rt.DEVELOPER_MODE_REQUIRED)
            return
        if open_clones is not None:
            open_clones(win)
        else:
            from tts import qwen3_clone_setup_ui

            try:
                qwen3_clone_setup_ui.run_dialog(win, theme=theme, confirm=confirm, style_name=style_name,
                                                on_change=on_change)
            except setup_support.SetupError as exc:
                message_var.set(str(exc))
        refresh()

    def poll() -> None:
        state["polling"] = None  # this poll has fired; at most one is ever outstanding
        finished = False
        for kind, payload in session.drain():
            if kind == "analysis":
                state["plan"] = payload
            elif kind == "progress":
                message_var.set(payload.message)
                fraction = payload.fraction
                if fraction is not None:
                    win.progress.configure(mode="determinate", value=int(fraction * 1000))
            elif kind == "done":
                finished = True
                message_var.set(payload.message)
                win.progress.configure(value=1000 if payload.ok else win.progress["value"])
        if finished:
            refresh()
            if on_change is not None:
                on_change()
            if state["closing"]:
                _destroy()
                return
            plan, state["plan"] = state["plan"], None
            if plan is not None:
                _offer_repair(plan)
        elif session.running or not session.events.empty():
            _schedule()

    def _offer_repair(plan) -> None:
        """Phase two: say what is wrong and what fixing it would download; act only when the user confirms."""
        lines = su.describe_repair(plan)
        if plan.nothing_to_do:
            message_var.set(lines[0])
            return
        question = "\n".join(lines) + "\n\nRepair now? You can cancel at any time."
        if not confirm(win, "Repair Qwen3 voices", question):
            message_var.set("Nothing was changed.")
            return
        if session.start_repair(plan):
            message_var.set("Starting the repair...")
            refresh()
            _schedule()

    def _schedule() -> None:
        if state["polling"] is not None:
            return  # exactly one poll chain, however many things ask for one
        try:
            state["polling"] = win.after(POLL_MS, poll)
        except tk.TclError:
            state["polling"] = None

    def _close() -> None:
        if session.running:
            state["closing"] = True  # stop the work, then close once it has actually stopped
            _cancel()
            _schedule()
            return
        _destroy()

    def _destroy() -> None:
        handle = state.get("polling")
        if handle is not None:
            try:
                win.after_cancel(handle)  # a pending poll must not outlive the window it belongs to
            except tk.TclError:
                pass
            state["polling"] = None
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", _close)
    win.bind("<Escape>", lambda _event: _close())
    win.poll, win.refresh, win.close_request = poll, refresh, _close
    refresh()
    win.default_widget = win.btn_close
    return win


def run_dialog(parent: tk.Misc, **kwargs) -> None:
    """Show the dialog modally and return when it is closed."""
    win = build_dialog(parent, **kwargs)
    try:
        win.grab_set()
    except tk.TclError:
        pass
    win.wait_window()
