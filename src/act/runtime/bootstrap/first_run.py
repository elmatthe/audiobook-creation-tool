"""First-run setup: the install sequence (:func:`run_setup`, headless or under the window) and its window.

:func:`run_setup` installs the base in five steps (Python, environment, packages, FFmpeg, the English sentence data);
:func:`run_with_gui` is the first-run window around it: the welcome, the optional voice choices, the Windows long-path
offer, progress, Stop, and the app's launch at the end. Standard library only (plus Tk).
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

from act.runtime.assets import nltk_store
from act.runtime import long_paths

from act.runtime.bootstrap import common, processes, dialogs, base_env, optional_engines, ffmpeg_repair, repair, launch


def setup_exit_code(*, started: bool, done: bool, ok: bool) -> int:
    """Map a first-run dialog outcome to a process exit code.

    Split out of ``run_with_gui`` so the mapping is testable without a display,
    and so all four outcomes are stated in one place rather than implied by a
    conditional expression:

    * completed successfully                      -> 0
    * closed without ever pressing Begin Setup    -> :data:`EXIT_SETUP_CANCELLED`
    * ran and failed                              -> 1
    * closed part-way through an install          -> 1

    The last case is deliberately *not* cancellation: an interrupted install can
    leave a partial environment behind, so reporting it as incomplete is the
    truthful answer.
    """
    if ok:
        return 0
    if not started:
        return common.EXIT_SETUP_CANCELLED
    return 1


def relaunch_setup() -> int:
    """Start first-run setup again in a NEW process and wait for it; its exit code becomes this one's.

    Used once, right after the person switched Windows long paths on from the setup window: Windows applies that
    setting per process, so the process that asked for the change can never see it. The launcher is still waiting on
    this process, so nothing about how setup ends changes."""
    return subprocess.call([sys.executable, str(common.BOOTSTRAP_ENTRY), *sys.argv[1:]], cwd=str(common.REPO_ROOT))
SETUP_STOPPED_MESSAGE = ("Setup was stopped before it finished. Nothing already installed was removed; setup finishes "
                         "the next time you start the app with Setup_and_Run.")


# ===========================================================================
#  Orchestration (headless worker — drives the steps, reports progress)
# ===========================================================================
def run_setup(progress: Callable[[int, str], None], log: common.SetupLog,
              headless: bool = False) -> tuple[bool, str]:
    """Build the app's base installation. ``progress(step_index, message)`` updates the UI.

    The base is always the same: a private environment with every package of the dependency lock (no voice engine's
    packages since v0.8.2 Phases 5C/5D: Kokoro and OmniVoice have environments of their own, installed only
    when chosen), FFmpeg and the Edge voices' English sentence data (a few MB; a failed
    fetch is not fatal). v0.7.0: no voice model is downloaded here. The optional voices
    are chosen in the wizard and installed afterwards, only through the consented setup worker
    (``act.ui.setup_panel``), so this step never fetches a model at a moving upstream revision.

    With ``headless=True`` the install never requires a working Tk (used when no GUI-capable Python can be set up):
    the venv, dependencies, ffmpeg and the package-validation stage all run, but a Tk-less base is accepted instead of
    aborting. Returns ``(success, final_message)``.
    """
    total = BASE_SETUP_STEPS
    too_deep = base_env.install_path_problem() or base_env.long_path_runtime_problem(log)
    if too_deep:
        log.line(too_deep)
        return False, too_deep
    # v0.8.2 Phase 4: starting the installation is the consent to download what it installs (as it always was); a
    # repair or a launch asks first instead (:func:`_ask_download_consent`).
    dialogs.allow_downloads(True)

    # v0.7.0 P04C: recovery and the environment's own replacement both rename
    # environments that may hold a voice engine, so the same lease as a repair
    # is held across them (and released before the long package and FFmpeg steps,
    # unless a previous environment waits aside: v0.9.0 P02-B-R2 below).
    lease, refusal = repair._take_engine_lease(log, "Setup was not started.")
    if refusal is not None:
        return False, refusal
    txn = repair.VenvReplacement()
    try:
        # An interrupted repair can leave no ``.venv`` at all, which looks exactly
        # like a fresh machine and would land here. Put the environment it set aside
        # back first, so a first run never starts by discarding one that worked.
        repair.recover_interrupted_replacement(log, require_tk=not headless)

        progress(0, "Locating a suitable Python…")
        py_argv = base_env.find_suitable_python(log, prefer_tk=not headless)
        if py_argv is not None:
            # A >=3.13 interpreter can build a venv but loses Kokoro (its wheels
            # require <3.13). Before accepting it, try to install 3.12; keep the
            # newer interpreter only if 3.12 truly cannot be had.
            sel_ver = base_env._interp_version_argv(py_argv)
            if sel_ver is not None and not common._is_kokoro_compatible(sel_ver):
                log.line(f"Python {sel_ver[0]}.{sel_ver[1]} is too new for Kokoro "
                         "(needs <3.13) — attempting to install Python 3.12…")
                fixed = base_env.install_python(log, prefer_tk=not headless)
                fixed_ver = base_env._interp_version_argv(fixed) if fixed is not None else None
                if common._is_kokoro_compatible(fixed_ver):
                    py_argv = fixed
                else:
                    log.line(f"  Python 3.12 could not be installed — continuing on "
                             f"{sel_ver[0]}.{sel_ver[1]} — Edge TTS works, Kokoro "
                             "voices disabled.")
        if py_argv is None:
            py_argv = base_env.install_python(log, prefer_tk=not headless)
        if py_argv is None:
            return False, ("Python 3.12 could not be found or installed automatically.\n"
                           + ("Run Setup_and_Run-audiobook-creation-tool.bat again: it downloads the app's own "
                              "Python into this folder." if common.IS_WINDOWS else
                              "Run Setup_and_Run-audiobook-creation-tool.command again: it downloads the app's own "
                              "Python into this folder." if common.IS_MAC else
                              "Please install Python 3.12 and run setup again."))

        # Surface the chosen interpreter's capabilities up front (audit preflight).
        base_env.preflight_report(py_argv, log)

        if processes._SETUP_STOP.is_set():
            return False, _stopped(log)
        progress(1, "Creating the virtual environment…")
        if not repair._create_validated_venv(py_argv, log, headless, txn):
            restored = txn.rollback(log)
            if processes._SETUP_STOP.is_set():
                return False, _stopped(log)
            return False, "Failed to create a working virtual environment (see the log)." + (
                " The previous environment was put back." if restored else "")
        if txn.previous is None and lease is not None:
            # Nothing was replaced: the new environment is already this copy's, and setup carries on from it next
            # time if anything below fails (as it always has). The lease is not needed for the long steps.
            lease.release()
            lease = None
        # v0.9.0 P02-B-R2: a previous environment waits aside. It stays recoverable, under the lease, until the new
        # one has every package, file and import proof and passes the health check -- first-run setup used to discard
        # it as soon as the new interpreter imported ssl.

        # A stop is honoured between steps (v0.7.2, ACT72-039); the packages step's pip is also ended at once.
        if processes._SETUP_STOP.is_set():
            txn.rollback(log)
            return False, _stopped(log)
        progress(2, "Installing packages (largest step — please wait)…")
        # One owner for pip → real import proof → stamp, shared with the drift path.
        # The environment is bound to the pins it was just built from only once those
        # pins are proved to import, so a later release that changes the lock
        # is detected instead of ignored, and a broken install is never remembered as
        # a success.
        ok_req, reason = base_env.reconcile_requirements(log)
        failure = ""
        if not ok_req:
            failure = ("Python packages installed but could not be imported (see the log). Setup did not complete."
                       if reason == base_env.RECONCILE_IMPORT_FAILED else "Failed to install Python packages (see the log).")
        elif txn.previous is not None:
            health = base_env.assess_venv_health(require_tk=not headless, compatible_base_available=False)
            if not health.can_launch:
                failure = f"The new environment is still not usable: {health.detail}"
        if txn.previous is not None:
            if failure or processes._SETUP_STOP.is_set():
                restored = txn.rollback(log)
                if processes._SETUP_STOP.is_set():
                    return False, _stopped(log)
                return False, failure + (" The previous environment was put back." if restored else "")
            txn.commit(log)
        if processes._SETUP_STOP.is_set():
            return False, _stopped(log)
        if failure:
            return False, failure
    finally:
        if lease is not None:
            lease.release()

    progress(3, "Setting up ffmpeg…")
    if not ffmpeg_repair.ensure_ffmpeg(log):
        # Non-fatal: Edge TTS still works without ffmpeg for some paths, but most
        # tools need it. Surface clearly rather than crash.
        if common.IS_MAC:
            # v0.8.x P1A (D3): a Mac uses only the app's own verified build, so an FFmpeg installed elsewhere would
            # never be used; asking the person to install one would be advice the app then ignores.
            return False, ("The audio tools (FFmpeg) could not be set up.\n"
                           "The app uses only its own verified FFmpeg build, downloaded into this folder, and tries "
                           "again by itself the next time it starts. See the log for what failed.")
        return False, ("ffmpeg could not be installed automatically.\n"
                       "Install it (https://ffmpeg.org/download.html) and re-run, "
                       "or see the log for the manual steps.")

    if processes._SETUP_STOP.is_set():
        return False, _stopped(log)
    progress(4, "Downloading the English sentence data…")
    fetch_sentence_data(log)

    progress(total, "Base setup complete.")
    # An out-of-range base builds a working venv but cannot install the pinned
    # Kokoro wheels, so reporting a plain success would overstate what
    # this machine got. Setup already tried to obtain 3.12 above and could not;
    # say so rather than let "Setup complete." stand for a degraded install.
    if not common.is_full_feature_python(base_env._interp_version_argv(py_argv)):
        return True, ("Setup finished with limits: no fully compatible Python "
                      f"({common.FULL_FEATURE_MIN[0]}.{common.FULL_FEATURE_MIN[1]}–"
                      f"{common.FULL_FEATURE_BELOW[0]}.{common.FULL_FEATURE_BELOW[1] - 1}) "
                      "could be installed, so the local Kokoro voices are "
                      "unavailable. Edge TTS and the audio tools work "
                      "normally.")
    return True, "Setup complete."


def _stopped(log: common.SetupLog) -> str:
    log.line(SETUP_STOPPED_MESSAGE)
    return SETUP_STOPPED_MESSAGE


#: The base setup's steps: Python, environment, packages, FFmpeg, the English sentence data.
BASE_SETUP_STEPS = 5


def fetch_sentence_data(log: common.SetupLog) -> bool:
    """First-run setup's last base step: the Edge voices' English sentence data (``act.runtime.assets.nltk_store``), fetched into
    ``files/runtime-data/nltk_data`` against its pinned SHA-256. The wizard discloses it before Begin Setup, so this
    is the consented fetch. Never fatal: without it every voice still installs, and an Edge conversion asks again
    before it needs the data. Returns True when the data is in place."""
    problem = nltk_store.problem(common.REPO_ROOT)
    if not problem:
        log.line("English sentence data: already installed and intact.")
        return True
    log.line(f"English sentence data: {problem}; downloading it ({nltk_store.DOWNLOAD_SIZE_TEXT}, "
             f"nltk_data commit {nltk_store.SOURCE_COMMIT[:7]}, checked against its SHA-256)…")
    try:
        nltk_store.download(common.REPO_ROOT)
    except nltk_store.SentenceDataError as exc:
        log.line(f"  Not installed: {exc} The Edge voices ask again before the first conversion that needs it.")
        return False
    log.line("  Installed and checked.")
    return True


def base_packages_estimate(platform: Optional[str] = None) -> str:
    """The app's own packages on *platform*, for the welcome text: ``"about 53.5 MB to download, about 196.5 MB once
    installed"`` (v0.8.2 Phase 8; the planner's figures: the download from the root lock for this platform, the
    measured installed size). It replaced a fixed "about 2.5 GB" that no longer described the base after v0.8.2
    Phases 5C/5D. Any failure leaves the size out rather than stopping setup or guessing."""
    try:
        from act.runtime.setup import client
        return client.base_packages_text(platform)
    except Exception:  # noqa: BLE001 - sizes are informative only
        return ""


def welcome_text(base_sizes: str) -> str:
    """The first-run window's opening paragraphs; *base_sizes* from :func:`base_packages_estimate` (empty: no size).
    The figures are the packages' alone (v0.8.2 Phase 8 planning review): what else setup keeps is named, not sized."""
    sizes = f"the packages alone: {base_sizes}; " if base_sizes else ""
    beyond = (" The app's own Python, its package tool, the copy of the packages kept for repairs and the audio tools "
              "take more space than these package figures.") if base_sizes else ""
    return ("This one-time setup installs what the app needs: a private Python environment with its packages "
            f"({sizes}each package checked against a fixed SHA-256), the audio tools (ffmpeg) and the English "
            f"sentence data the Edge voices use ({nltk_store.DOWNLOAD_SIZE_TEXT} from NLTK's data repository). "
            f"Everything is kept inside this folder.{beyond} Edge TTS voices work as soon as that is done.\n\n"
            "Choose the voices to install on this computer. Their exact downloads are shown for your review "
            "before anything is downloaded, and you can add or skip any of them later from the app.")


def run_with_gui(skip_kokoro_default: bool = False) -> int:
    """Show the first-run setup dialog: the optional voice choices this platform offers (five on Windows, Kokoro and
    OmniVoice on a Mac), the base install on a worker thread, then the review-and-install panel for the chosen voices,
    then launch the app."""
    import queue
    import tkinter as tk
    from tkinter import ttk, messagebox

    ui_queue: "queue.Queue[tuple]" = queue.Queue()

    root = tk.Tk()
    root.title("Audiobook Creation Tool — Setup")
    root.geometry("760x680")
    root.minsize(660, 600)
    try:
        ttk.Style().theme_use("vista" if common.IS_WINDOWS else "aqua")
    except Exception:
        pass

    container = ttk.Frame(root, padding=18)
    container.pack(fill="both", expand=True)

    # ---- Responsive wrapping ---------------------------------------------
    #
    # v0.6.1 Plan 4 Phase 12 remediation. The first-run dialog clipped its own
    # explanatory text at 1920x1080 / 100% scaling: the option descriptions were
    # long single-line ``ttk.Checkbutton`` labels, and **ttk.Checkbutton has no
    # wraplength option** (only ttk.Label and the classic tk widgets do), so
    # there was nothing to make them fold. Widening the window would only move
    # the cut, so instead every long string lives in a real wrapped Label whose
    # wraplength tracks the actual window width. The checkbuttons keep only a
    # short actionable phrase, which cannot outgrow the frame.
    _wrapped: list = []

    def _wrap_to_width(event=None) -> None:
        width = container.winfo_width()
        if width <= 1:  # not yet mapped
            return
        # A description has the container's width less its 18 px of padding on each side and its own 22 px indent (58 px), and
        # Tk lets a wrapped line run up to 4 px past its wraplength: 62 is the smallest margin at which no label is given less
        # than it asks for, measured 660-1400 px wide with both rosters (48 cut up to 14 px; 60 still cut 2 px; P5-F).
        target = max(320, width - 62)
        for label in _wrapped:
            if label.cget("wraplength") != target:
                label.configure(wraplength=target)

    container.bind("<Configure>", _wrap_to_width)

    # The two approved choices on both platforms: Kokoro checked, OmniVoice unchecked (its download is several GB;
    # the two Qwen3 choices were removed in v0.9.0 P01-C and Chatterbox Turbo's in P01-D). Choosing is not consent:
    # nothing optional is downloaded until the review screen's Install.
    choices = {component: tk.BooleanVar(value=(default and not (component == "kokoro" and skip_kokoro_default)))
               for component, _label, default, _note in optional_engines.OPTIONAL_CHOICES}
    state = {"started": False, "done": False, "ok": False, "stopping": False}
    sizes = optional_engines.optional_estimates()

    # ---- Intro view -------------------------------------------------------
    intro = ttk.Frame(container)
    ttk.Label(intro, text="Welcome to the Audiobook Creation Tool",
              font=("Segoe UI" if common.IS_WINDOWS else "Helvetica", 16, "bold")
              ).pack(anchor="w", pady=(0, 8))
    _intro_body = ttk.Label(intro, text=welcome_text(base_packages_estimate()), justify="left")
    _intro_body.pack(anchor="w", fill="x")
    _wrapped.append(_intro_body)

    # Each option is a SHORT checkbutton label plus a wrapped description below
    # it, so nothing can be cut off.
    for component, label, _default, note in optional_engines.OPTIONAL_CHOICES:
        size = sizes.get(component)
        ttk.Checkbutton(intro, text=label + (f" (up to {size})" if size else ""),
                        variable=choices[component]).pack(anchor="w", pady=(12, 0))
        _note = ttk.Label(intro, text=note, justify="left")
        _note.pack(anchor="w", padx=(22, 0), fill="x")
        _wrapped.append(_note)

    btn_row = ttk.Frame(intro)
    btn_row.pack(side="bottom", anchor="e", pady=(12, 0), fill="x")
    ttk.Button(btn_row, text="Cancel", command=root.destroy).pack(side="right", padx=(8, 0))
    begin_btn = ttk.Button(btn_row, text="Begin Setup")
    begin_btn.pack(side="right")

    # ---- Path-length page (Windows, v0.8.0) --------------------------------
    # Shown INSTEAD of the welcome page when this folder is too deep for Windows as it is set up and switching long
    # paths on would be enough; and, for a folder where only OmniVoice is too deep, when OmniVoice is chosen. It offers
    # the two ways forward (move the app -- recommended -- or switch long paths on with Windows' own approval prompt)
    # and never changes anything unasked. A folder too deep even with long paths is not offered a change that could
    # not work: run_setup refuses it as before. Nothing here goes round install_path_problem: after a change that
    # reads back and works in a fresh process, setup starts again in a new process and passes the same rules.
    path_check = long_paths.assess(common.REPO_ROOT, base_env.app_path_limits()) if common.IS_WINDOWS else None

    def show_path_page(*, omnivoice_only: bool) -> None:
        def working() -> None:
            state["relaunch"] = True
            root.destroy()

        def without_omnivoice() -> None:
            choices["omnivoice"].set(False)
            page.pack_forget()
            intro.pack(fill="both", expand=True)
            begin()

        try:
            import ctypes
            window = int(ctypes.windll.user32.GetParent(root.winfo_id()) or 0)
        except Exception:  # noqa: BLE001 - the prompt then simply has no owner window
            window = 0
        page = long_paths.ChoicePage(container, path_check, on_close=root.destroy, on_working=working,
                                     on_skip=without_omnivoice if omnivoice_only else None, verify=base_env.prove_long_paths,
                                     window=window, wrapped=_wrapped, log=common.LOG.line)
        common.LOG.line(f"This folder's path is {path_check.length} characters and Windows long paths are off: showing the "
                        "two ways forward (" + ("OmniVoice only" if omnivoice_only else "the app") + ").")
        intro.pack_forget()
        page.pack(fill="both", expand=True)
        _wrap_to_width()

    if path_check is not None and path_check.app_offer:
        show_path_page(omnivoice_only=False)
    else:
        intro.pack(fill="both", expand=True)

    # ---- Progress view ----------------------------------------------------
    progress_frame = ttk.Frame(container)
    step_var = tk.StringVar(value="Starting…")
    ttk.Label(progress_frame, textvariable=step_var,
              font=("Segoe UI" if common.IS_WINDOWS else "Helvetica", 12, "bold")
              ).pack(anchor="w", pady=(0, 8))
    bar = ttk.Progressbar(progress_frame, mode="determinate", maximum=BASE_SETUP_STEPS)
    bar.pack(fill="x", pady=(0, 12))
    log_box = tk.Text(progress_frame, height=14, wrap="word", state="disabled",
                      font=("Consolas" if common.IS_WINDOWS else "Menlo", 9))
    log_box.pack(fill="both", expand=True)

    def ui_log(msg: str) -> None:
        ui_queue.put(("log", msg))

    common.LOG.set_ui_sink(ui_log)

    def on_progress(step: int, message: str) -> None:
        ui_queue.put(("step", step, message))

    # The selection is read once, on the Tk thread, when Begin Setup is pressed; the worker thread never reads a Tk
    # variable.
    selection: list[str] = []
    # POSIX (v0.8.x P5-B): this process's owner of the optional-setup workers, once the voices' phase has begun.
    optional_owner: list = []

    def worker() -> None:
        ok, final = run_setup(on_progress, common.LOG)
        ui_queue.put(("done", ok, final))

    def append_log(msg: str) -> None:
        dialogs._append_following(log_box, msg)

    def on_close_during_base() -> None:
        """Closing while the base installs (v0.7.2, ACT72-039). It used to end the process at once and leave a running
        pip owned by nobody. Now it asks; Yes stops setup (the running pip is ended with everything it started, no later
        step begins) and the window closes once the worker has reported, so nothing of this setup outlives it."""
        if state["done"] or state["stopping"]:
            if state["done"]:
                root.destroy()
            return
        if not messagebox.askyesno(
                "Stop setup?",
                "Stop setting up the app? It cannot be used until setup has finished, which happens the next "
                "time you start it with Setup_and_Run. Anything already installed is kept."):
            return
        state["stopping"] = True
        step_var.set("Stopping setup…")
        processes.request_setup_stop()

    def begin() -> None:
        if state["started"]:
            return
        if (path_check is not None and path_check.omnivoice_offer and choices["omnivoice"].get()
                and not state.get("path_asked")):
            # The app fits here as Windows is set up; OmniVoice alone does not. Asked once, before anything starts.
            state["path_asked"] = True
            show_path_page(omnivoice_only=True)
            return
        state["started"] = True
        selection[:] = [c for c, *_rest in optional_engines.OPTIONAL_CHOICES if choices[c].get()]
        intro.pack_forget()
        progress_frame.pack(fill="both", expand=True)
        root.protocol("WM_DELETE_WINDOW", on_close_during_base)
        threading.Thread(target=worker, daemon=True).start()

    begin_btn.configure(command=begin)

    def finish_and_launch(outcome: Optional[dict] = None) -> None:
        if outcome is not None:
            common.LOG.line(f"Optional voices: {outcome.get('state')} {outcome.get('message', '')}".rstrip())
        state["done"], state["ok"] = True, True
        common.LOG.line("Launching the app…")
        launch.launch_gui(common.LOG)
        root.after(900, root.destroy)

    def optional_phase() -> None:
        """After the base: review and install the chosen voices (or launch straight away if none were chosen)."""
        if not selection:
            finish_and_launch()
            return
        from act.ui.setup_panel import OptionalSetupPanel
        # Before the panel's first check: every worker it starts is owned (P5-B).
        owner = optional_engines.own_optional_setup()
        if owner is not None:
            optional_owner.append(owner)
        progress_frame.pack_forget()
        # v0.8.1: the wizard window is the platform's own light surface whatever the remembered app appearance is,
        # so the panel's outlined buttons use the Light palette. A bundle that cannot be built leaves the panel on
        # the generic styles; setup is never affected.
        try:
            from act.ui import appearance
            theme = appearance.build_bundle(ttk.Style(root), appearance.LIGHT, root=root)
        except Exception:  # noqa: BLE001 - presentation only
            theme = None
        panel = OptionalSetupPanel(container, common.REPO_ROOT, selection, on_done=finish_and_launch,
                                   intro="The app is installed. Next, the voices you chose.", theme=theme)
        panel.pack(fill="both", expand=True)

        def on_close() -> None:
            # Ask first, cancel only on Yes (v0.7.2, ACT72-038): asking close_requested() first cancelled the running
            # check or install before the question was even shown, so No still stopped it and launched the app.
            if panel.busy and not messagebox.askyesno(
                    "Stop setup?", "Stop installing the voices? Anything already working is kept."):
                return
            panel.close_requested()
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", on_close)
        panel.start()

    def poll() -> None:
        try:
            while True:
                item = ui_queue.get_nowait()
                kind = item[0]
                if kind == "log":
                    append_log(item[1])
                elif kind == "step":
                    _, step, message = item
                    step_var.set(message)
                    bar.configure(value=step)
                elif kind == "done":
                    _, ok, final = item
                    if state["stopping"]:
                        # The person stopped setup and the worker has now reported: nothing of it is still running.
                        state["done"], state["ok"] = True, False
                        common.LOG.line(SETUP_STOPPED_MESSAGE)
                        root.destroy()
                        return
                    bar.configure(value=bar["maximum"])
                    step_var.set(final.splitlines()[0])
                    if ok:
                        optional_phase()
                        return
                    state["done"], state["ok"] = True, False
                    messagebox.showerror("Setup did not complete", final)
                    _add_failure_buttons()
        except queue.Empty:
            pass
        if not state["done"]:
            root.after(120, poll)

    def _add_failure_buttons() -> None:
        fr = ttk.Frame(progress_frame)
        fr.pack(anchor="e", pady=(10, 0))
        ttk.Button(fr, text="Open log folder",
                   command=lambda: _open_folder(common.LOGS_DIR)).pack(side="right", padx=(8, 0))
        ttk.Button(fr, text="Close", command=root.destroy).pack(side="right")

    root.after(120, poll)
    root.mainloop()
    if optional_owner:  # POSIX (P5-B): the window is gone; its runs end their workers first, then the orderly end
        optional_engines.settle_optional_setup(optional_owner[0])
    if state.get("relaunch"):
        common.LOG.line("Windows long paths were switched on and work in a new process; setup starts again in a new process "
                        "so that it uses the setting.")
        common.LOG.close()
        return relaunch_setup()
    common.LOG.close()
    return setup_exit_code(started=state["started"], done=state["done"],
                           ok=state["ok"])


# ===========================================================================
#  First-run Tk dialog
# ===========================================================================


def _open_folder(path: Path) -> None:
    try:
        if common.IS_WINDOWS:
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif common.IS_MAC:
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass
