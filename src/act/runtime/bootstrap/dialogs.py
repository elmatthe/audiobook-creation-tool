"""The small Tk windows start-up shows outside the first-run wizard, and the question before any download.

:func:`_ask_download_consent` asks once before going online (a window when Tk works, the console when there is one);
:func:`show_repair_dialog` runs a repair with a live log, :func:`show_warning_dialog` says what is limited. Tk is only
ever made on the main thread: work on a worker asks through the window that owns it (:data:`_CONSENT_ASKER`).
"""

from __future__ import annotations

import sys
import threading
from typing import Callable, Optional

from act.runtime.bootstrap import common


# (v0.9.0 P02-B retired ``_OFFLINE_MISSING_MARKERS``: no sync is tried offline first any more, so uv's "not in the
# cache" answers are no longer read as the gate to a download.)
#: About how much a sync of the base environment downloads when the repair cache is empty (Phase 3A/3B measurements).
BASE_DOWNLOAD_ESTIMATE = "about 500 MB" if common.IS_WINDOWS else "about 350 MB"
#: Who answers "may setup download?": None asks the person (a repair or a launch); setup itself sets True, because
#: starting the first-run installation is the consent to download what it installs (as it always has been).
_DOWNLOAD_ALLOWED: Optional[bool] = None


def allow_downloads(allowed: Optional[bool]) -> None:
    global _DOWNLOAD_ALLOWED
    _DOWNLOAD_ALLOWED = allowed


#: Who asks the download question for work running on a worker thread: the window that owns the main thread
#: (:func:`show_repair_dialog`) installs it for the time it runs. Tk is never created off the main thread -- a Tk root
#: made and destroyed on a worker while the main thread runs Tk ends the process inside Tcl.
_CONSENT_ASKER: Optional[Callable[[str], bool]] = None
CONSENT_TITLE = "Audiobook Creation Tool - download components"


def _ask_download_consent(log: Callable[[str], None], why: str) -> bool:
    """Ask once before going online. A window when Tk works, the console when there is one, else no.

    A person's answer stands for the rest of this process (v0.8.2 Phase 4, found natively on HOME-MacOS): a repair
    whose in-place attempt was refused goes on to the rebuild route, which reached the same question again, so a
    person who said No was asked twice in one repair. A No only because nothing could ask is not remembered."""
    global _DOWNLOAD_ALLOWED
    if _DOWNLOAD_ALLOWED is not None:
        return _DOWNLOAD_ALLOWED
    question = (f"{why}\n\nAllow downloading what is needed ({BASE_DOWNLOAD_ESTIMATE} at most, from the Python Package "
                "Index)? Package files already kept on this computer are reused, and what is downloaded is kept inside "
                "this folder for later installs and repairs.\n\nChoose No to leave everything as it is.")
    answer: Optional[bool] = None
    if threading.current_thread() is not threading.main_thread():
        asker = _CONSENT_ASKER
        if asker is None:
            log("  Download declined; nothing was downloaded (no window could ask).")
            return False
        try:
            answer = bool(asker(question))
        except Exception:  # noqa: BLE001 - no answer is a No
            answer = False
    else:
        try:
            import tkinter
            from tkinter import messagebox

            root = tkinter.Tk()
            root.withdraw()
            try:
                answer = bool(messagebox.askyesno(CONSENT_TITLE, question, parent=root))
            finally:
                root.destroy()
        except Exception:  # noqa: BLE001 - no display or no Tk: fall back to the console
            answer = None
    if answer is None and sys.stdin is not None and sys.stdin.isatty():
        try:
            answer = input(question + " [y/N] ").strip().lower().startswith("y")
        except (EOFError, OSError):
            answer = None
    if answer is not None:
        _DOWNLOAD_ALLOWED = answer  # a person answered: not asked again in this process
    log("  Download " + ("allowed." if answer else "declined; nothing was downloaded."))
    return bool(answer)


# ===========================================================================
#  First-run Tk dialog
# ===========================================================================
def _append_following(log_box, msg: str) -> None:
    """Add one line to a setup window's read-only log. Tk thread only.

    v0.7.2 Phase 6 (ACT72-059): the rule of the app's own Summary | Detailed log (``shared/job_ui.py``, ACT72-005),
    kept here because this file stays standard-library only. A reader is at the bottom when the newest line is on
    screen, even partly; then the log follows the new line. A reader who has scrolled up keeps their place -- Tk keeps
    the top line through an insert below the view -- and follows again once back at the bottom. A pane not yet laid
    out (one pixel high) has no reader to disturb, so it follows.
    """
    follow = log_box.winfo_height() <= 1 or log_box.dlineinfo("end-2c") is not None
    log_box.configure(state="normal")
    log_box.insert("end", msg + "\n")
    log_box.configure(state="disabled")
    if follow:
        log_box.see("end")


# ===========================================================================
#  Self-heal dialogs (small Tk windows reusing the first-run log-pane pattern)
# ===========================================================================
def show_repair_dialog(
    work: Callable[[], bool],
    *,
    title: str = "Repairing the Kokoro AI voice install…",
    detail: str = ("Installing the local AI voice libraries. This is a one-time "
                   "repair; Edge TTS voices work regardless."),
) -> bool:
    """Show a small progress window while ``work`` runs.

    Reuses the first-run flow's live-log pane: ``work`` runs on a worker thread
    and everything tee'd through ``LOG`` is mirrored into the Text pane. Returns
    ``work()``'s boolean result. If Tk cannot start (headless Python), ``work``
    is run directly with no window so the repair still happens.

    ``title``/``detail`` default to the original Kokoro wording, so the existing
    caller is unchanged; the Phase 12 requirements reconciliation passes its own.
    """
    try:
        import queue
        import tkinter as tk
        from tkinter import messagebox, ttk
    except Exception:
        return work()

    ui_queue: "queue.Queue[object]" = queue.Queue()
    result = {"ok": False, "done": False}
    #: Download questions from the worker, answered on this (the main) thread; any left when the window ends are No.
    pending: list[tuple[dict, threading.Event]] = []

    try:
        root = tk.Tk()
    except Exception:
        return work()
    root.title("Audiobook Creation Tool — Repairing")
    root.geometry("560x360")
    root.minsize(480, 300)
    try:
        ttk.Style().theme_use("vista" if common.IS_WINDOWS else "aqua")
    except Exception:
        pass

    frame = ttk.Frame(root, padding=14)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame, text=title,
        font=("Segoe UI" if common.IS_WINDOWS else "Helvetica", 12, "bold"),
    ).pack(anchor="w", pady=(0, 6))
    ttk.Label(
        frame, text=detail,
        wraplength=520, justify="left",
    ).pack(anchor="w", pady=(0, 8))
    bar = ttk.Progressbar(frame, mode="indeterminate")
    bar.pack(fill="x", pady=(0, 10))
    bar.start(12)
    log_box = tk.Text(frame, height=12, wrap="word", state="disabled",
                      font=("Consolas" if common.IS_WINDOWS else "Menlo", 9))
    log_box.pack(fill="both", expand=True)

    def ui_log(msg: str) -> None:
        ui_queue.put(msg)

    common.LOG.set_ui_sink(ui_log)

    def append(msg: str) -> None:
        _append_following(log_box, msg)

    def worker() -> None:
        ok = False
        try:
            ok = work()
        finally:
            result["ok"] = ok
            ui_queue.put(("__done__", ok))

    def ask_on_main_thread(question: str) -> bool:
        reply: dict = {"answer": False}
        answered = threading.Event()
        ui_queue.put(("__ask__", question, reply, answered))
        answered.wait()
        return bool(reply["answer"])

    global _CONSENT_ASKER
    _CONSENT_ASKER = ask_on_main_thread
    threading.Thread(target=worker, daemon=True).start()

    def poll() -> None:
        try:
            while True:
                item = ui_queue.get_nowait()
                if isinstance(item, tuple) and item and item[0] == "__done__":
                    result["done"] = True
                    bar.stop()
                    root.after(700, root.destroy)
                elif isinstance(item, tuple) and item and item[0] == "__ask__":
                    _tag, question, reply, answered = item
                    pending.append((reply, answered))
                    try:
                        reply["answer"] = bool(messagebox.askyesno(CONSENT_TITLE, question, parent=root))
                    except Exception:  # noqa: BLE001 - no answer is a No
                        reply["answer"] = False
                    finally:
                        answered.set()
                else:
                    append(str(item))
        except queue.Empty:
            pass
        if not result["done"]:
            root.after(100, poll)

    root.after(100, poll)
    try:
        root.mainloop()
    finally:
        common.LOG.set_ui_sink(None)
        _CONSENT_ASKER = None
        for item in [*pending, *[(entry[2], entry[3]) for entry in list(ui_queue.queue)
                                 if isinstance(entry, tuple) and entry and entry[0] == "__ask__"]]:
            item[1].set()  # a question the window can no longer show is answered No (the default reply)
    return bool(result["ok"])


def show_warning_dialog(title: str, message: str) -> None:
    """Show a non-blocking warning (Tk messagebox). Falls back to the log if Tk
    is unavailable so the message is never lost."""
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning(title, message)
        root.destroy()
    except Exception:
        common.LOG.line(f"[WARNING] {title}: {message}")
