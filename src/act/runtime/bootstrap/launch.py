"""Starting the app: ``--venv-check``, ``--launch-only`` and the app's window.

:func:`_venv_check` is the launchers' fast health question (exit 0 healthy, 3 repair). :func:`hand_off_launch_only`
restarts ``--launch-only`` without a console on Windows, then :func:`_launch_with_kokoro_healthcheck` makes the
environment, FFmpeg and Kokoro ready (repairing what it can, saying what it cannot) and :func:`launch_gui` starts the
window and watches it start. :func:`_repair_and_launch` is the launcher's repair route. Standard library only.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from act.runtime.env import uv as uv_runner

from act.runtime.bootstrap import common, ownership, dialogs, base_env, optional_engines, ffmpeg_repair, repair


# ===========================================================================
#  Launch the GUI
# ===========================================================================
def _launch_target() -> Path:
    return common.LAUNCHER


# Seconds to watch a freshly-spawned GUI before declaring the launch a success.
# An import error / broken venv / Tk failure dies within a few hundred ms, so a
# short grace window reliably catches a crash without making a healthy launch
# wait. The launch is already detached, so this delay is never user-visible on
# the fast path (the .command/.bat has already backgrounded this process).
_LAUNCH_GRACE_SECONDS = 1.5


def _tail_text(path: Path, max_lines: int = 25) -> str:
    """Return the last ``max_lines`` lines of ``path`` (best-effort, never raises)."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-max_lines:])
    except Exception:
        return ""


def launch_gui(log: common.SetupLog) -> bool:
    """Spawn the launcher GUI detached so this process can exit.

    The child's stdout+stderr are redirected to
    ``files/runtime-data/logs/launch_<date>.log`` so a crash during import/startup is never
    invisible. On the fast path the ``.command``/``.bat`` send *this* process's
    output to the void (and on Windows the GUI runs windowless with no console),
    so without this capture a launcher crash produces a clean ``[Process
    completed]`` with no window and nothing to diagnose. After spawning we briefly
    watch the child: if it dies immediately, the captured output is surfaced and
    we report failure instead of a false success.
    """
    target = _launch_target()
    if not target.exists():
        log.line(f"  ERROR: no GUI to launch (looked for {common.LAUNCHER}).")
        return False
    # Never pythonw.exe: Windows Smart App Control blocks that unsigned launcher (WinError 4551) and a fallback to it
    # would only fail later, out of sight. The window is kept off the screen by the creation flags below instead.
    py = common.venv_python()
    if not py.exists():
        log.line(f"  ERROR: venv interpreter missing at {py}.")
        return False
    # v0.9.0 P02-B-R2: the environment's identity and interpreter are checked again immediately before the window's
    # process is started on it.
    refused = ownership.execution_problem()
    if refused:
        log.line(f"  ERROR: the app window was not started: {refused}")
        return False

    # Make a bundled portable ffmpeg discoverable to the launched app.
    env = os.environ.copy()
    env.pop(HIDDEN_LAUNCH_ENV, None)  # a marker for the hand-off only; the window and its workers never see it
    if ffmpeg_repair._ffmpeg_in_bin():
        env["PATH"] = str(common.BIN_DIR) + os.pathsep + env.get("PATH", "")

    # Capture the GUI's stdout+stderr to a dated log so a startup crash is visible.
    launch_log_path = common.LOGS_DIR / f"launch_{datetime.now():%Y-%m-%d}.log"
    try:
        # v0.8.2 Phase 8: inside the try -- an app folder that cannot be written to has no log folder to make, and the
        # window itself then says why it cannot start (launcher._open_session_log).
        common.LOGS_DIR.mkdir(parents=True, exist_ok=True)
        launch_fh = open(launch_log_path, "a", encoding="utf-8")
        launch_fh.write(f"\n===== Launch {datetime.now():%Y-%m-%d %H:%M:%S} : "
                        f"{py} {target} =====\n")
        launch_fh.flush()
    except Exception:
        # Could not open the capture file — fall back to inherited stdio rather
        # than fail the launch outright.
        launch_fh = None

    log.line(f"Launching {target.name} via {py.name} "
             + (f"(GUI output -> {launch_log_path.name})…" if launch_fh is not None
                else "(GUI output not kept: the log folder cannot be written to)…"))
    try:
        kwargs: dict = {"cwd": str(common.SOURCE_ROOT), "env": env}
        if launch_fh is not None:
            kwargs["stdout"] = launch_fh
            kwargs["stderr"] = subprocess.STDOUT
        if common.IS_WINDOWS:
            # CREATE_NO_WINDOW alone: the venv python.exe is a console-subsystem launcher that starts the real
            # interpreter. Under DETACHED_PROCESS (no console at all) that second process was given a fresh, visible
            # console (measured 2026-11-18, Windows Terminal host); under CREATE_NO_WINDOW it inherits a hidden one.
            # The GUI's own output goes to the launch log either way, and the process outlives this one regardless.
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            kwargs["close_fds"] = True
        else:
            kwargs["start_new_session"] = True
            # v0.8.2 application closeout: never the launcher Terminal's tty. The .command closes its window, which revokes
            # that tty, and every Python child inheriting it (FFmpeg's launch gate) then died at start with EBADF.
            kwargs["stdin"] = subprocess.DEVNULL
        proc = subprocess.Popen([str(py), str(target)], **kwargs)
    except Exception as exc:
        log.line(f"  ERROR launching GUI: {exc}")
        return False
    finally:
        # The child holds its own inherited copy of the handle; the parent's is
        # no longer needed (the survival check reads the log back by path).
        if launch_fh is not None:
            launch_fh.close()

    # Watch for an immediate crash so a broken launch is reported, not hidden.
    time.sleep(_LAUNCH_GRACE_SECONDS)
    rc = proc.poll()
    if rc is not None and rc != 0:
        log.line(f"  ERROR: the app window failed to start (exited with code {rc}).")
        tail = _tail_text(launch_log_path)
        if tail:
            log.line(f"  --- last lines of {launch_log_path.name} ---")
            for line in tail.splitlines():
                log.line("    " + line)
            log.line("  --- end ---")
        if launch_log_path.is_file():  # v0.8.2 Phase 8: never point at a log that could not be created
            log.line(f"  Full launch log: {launch_log_path}")
        else:
            log.line("  The window's output could not be kept: the app's log folder cannot be written to.")
        return False
    return True


#: Set for the process that ``hand_off_launch_only`` starts, so it never hands off again.
HIDDEN_LAUNCH_ENV = "ACT_LAUNCH_ONLY_HIDDEN"


def _has_console_window() -> bool:
    """Whether this process is attached to a console that has a window (Windows only; never raises)."""
    if not common.IS_WINDOWS:
        return False
    try:
        import ctypes

        return bool(ctypes.windll.kernel32.GetConsoleWindow())
    except Exception:  # noqa: BLE001 - not knowing means "do not hand off"
        return False


def hand_off_launch_only() -> Optional[int]:
    """Windows: run ``--launch-only`` in a process with a hidden console, so the batch file's window can close at once.

    The ``.bat`` starts ``--launch-only`` on a console ``python.exe`` -- since v0.9.0 P02-B-R2 the app's own managed
    Python, never ``.venv``'s, so nothing in the environment runs before bootstrap has judged it -- and once started it
    on ``pythonw.exe`` so that nothing stayed on screen; Smart App Control refuses ``pythonw.exe``. Everything
    ``--launch-only`` does (health check, FFmpeg, Kokoro, the repair dialogs, the GUI start) takes seconds, so doing it
    in the batch file's own console would leave a black window open for all of it. Instead this starts the same command
    again with ``CREATE_NO_WINDOW`` and returns, and the .bat's console ends with it, as it did before.

    Returns ``None`` when there is nothing to hand off (not Windows, no console window to leave, or this already is the
    hidden process), ``0`` once the hidden process has started, and ``1`` -- said on the console, which is still there --
    when it could not be started, so a launch that did not begin is never reported as one that did. What the hidden
    process then does is in ``setup_<date>.log`` and ``launch_<date>.log``, exactly as it was under ``pythonw.exe``.
    """
    if not common.IS_WINDOWS or os.environ.get(HIDDEN_LAUNCH_ENV) or not _has_console_window():
        return None
    env = os.environ.copy()
    env[HIDDEN_LAUNCH_ENV] = "1"
    try:
        subprocess.Popen([sys.executable, str(common.BOOTSTRAP_ENTRY), "--launch-only"], cwd=str(common.REPO_ROOT),
                         env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.CREATE_NO_WINDOW, close_fds=True)
    except Exception as exc:  # noqa: BLE001 - reported, and the launch is declared failed
        common.LOG.line(f"  ERROR: the app could not be started ({exc}).")
        return 1
    return 0


def _launch_with_kokoro_healthcheck(*, allow_repair_handoff: bool = True,
                                    notices: Optional[list[str]] = None) -> int:
    """Reconcile dependencies, probe Kokoro health, self-heal, then launch the GUI.

    Runs on *every* launch (both the ``--launch-only`` fast path used by the
    ``.bat``/``.command`` and the ``venv_is_valid()`` path in ``main()``), so a
    partial first-run install or a damaged Kokoro engine environment is repaired
    before the user ever hits a Kokoro batch. Never blocks launch: if a repair
    fails, the GUI still opens (Edge TTS works) and one notice follows it.

    **Repair first, then launch, then — at most once — say what is missing**
    (§8.7). Recoverable failures used to open a modal each, before the GUI
    existed: a stale environment, a missing FFmpeg and a broken Kokoro could
    stack three of them in front of a person who had double-clicked a launcher
    and walked away, with nothing on screen to explain them and no window
    behind them. They are collected in ``notices`` now and presented as one
    warning once ``launch_gui`` confirms the GUI actually started. A genuinely
    fatal environment still stops here, because there is no GUI to put it
    behind.

    The requirements reconciliation added in the v0.6.1 Plan 4 Phase 12
    remediation runs **first**, because a stale environment is exactly the case
    where Kokoro's own probe would otherwise be the only thing checked. When the
    pins are unchanged it is one file hash and costs nothing.

    Before any of that, the environment itself is assessed. The launcher used to
    decide this by asking whether ``pythonw.exe`` existed, which cannot tell a
    working environment from a wrecked one, and ``--launch-only`` returned here
    without ever calling ``venv_is_valid`` — so every recovery path the setup
    code already had was unreachable from a normal launch. A venv that needs
    replacing cannot be replaced from inside itself, so that case returns
    :data:`EXIT_VENV_REPAIR_REQUIRED` for the launcher to act on.

    ``notices`` seeds the one warning shown after the GUI opens (a repair that could not be completed says so there).
    """
    notices = list(notices or [])
    if allow_repair_handoff and repair.unfinished_replacement():
        # Never run, or install packages into, a candidate an interrupted repair never proved (unfinished_replacement).
        common.LOG.line("An earlier environment repair did not finish — handing back to the launcher to finish it.")
        return common.EXIT_VENV_REPAIR_REQUIRED
    health = base_env.assess_venv_health(require_tk=True)
    common.LOG.line(f"Environment health: {health.state} ({health.reason})")
    if not allow_repair_handoff and health.state == base_env.VENV_REPAIRABLE:
        # A repair has just run. Asking for another one would be a loop, and the
        # honest reading of "still repairable" after a completed repair is that
        # this machine cannot do better — so launch anyway if the environment
        # can carry the app at all, and say what is wrong.
        common.LOG.line(f"  Still not fully healthy after a repair: {health.detail}")
        if not health.executes or not health.ssl:
            dialogs.show_warning_dialog("The app's environment is not usable",
                                        f"{health.detail}\n\nSee log: {common.LOG.path}")
            return 1
        common.LOG.line("  Launching with limits rather than repairing again.")
    elif health.state == base_env.VENV_REPAIRABLE:
        # Confirm against a real base before asking for a rebuild: "repairable"
        # was decided without knowing whether anything better is obtainable, and
        # for the version/Tk cases the honest answer may be "no, this is as good
        # as this machine gets" — which is a degraded launch, not a rebuild loop.
        if health.reason in ("incompatible-python", "no-tk"):
            base = base_env.find_suitable_python(common.LOG, prefer_tk=True)
            better = base is not None and common.is_full_feature_python(
                base_env._interp_version_argv(base))
            health = base_env.assess_venv_health(require_tk=True,
                                                 compatible_base_available=better)
            common.LOG.line(f"Environment health after checking for a better Python: "
                            f"{health.state} ({health.reason})")
        if health.state == base_env.VENV_REPAIRABLE:
            common.LOG.line(f"  {health.detail}")
            common.LOG.line("  Handing back to the launcher for an environment repair.")
            return common.EXIT_VENV_REPAIR_REQUIRED
    if health.state == base_env.VENV_ABSENT and allow_repair_handoff:
        return common.EXIT_VENV_REPAIR_REQUIRED
    if health.state == base_env.VENV_DEGRADED:
        common.LOG.line(f"  Launching with limits: {health.detail}")

    venv_py = common.venv_python()

    if not base_env.requirements_are_current():
        common.LOG.line("Requirements changed since this environment was set up.")
        outcome: dict = {}

        def _reconcile() -> bool:
            ok_req, message = base_env.ensure_requirements_current(common.LOG)
            outcome["message"] = message
            return ok_req

        dialogs.show_repair_dialog(
            _reconcile,
            title="Updating the app's components…",
            detail="This version needs components the current installation does "
                   "not have yet. This is a one-time update; nothing is being "
                   "deleted and your settings are untouched.",
        )
        if not base_env.requirements_are_current():
            notices.append(
                "Some of the app's components could not be updated: "
                + outcome.get("message",
                              "some dependencies could not be installed."))
    else:
        # The fingerprint says which pins this environment was built against. It
        # cannot say the packages are still here, and it cannot say they still
        # import. Two different blind spots, so two different checks:
        #
        #   1. a cheap presence probe (~32 ms) every launch — a module with no
        #      spec at all cannot import, so absence is decisive immediately;
        #   2. a real import proof, re-established on a bounded schedule — the
        #      only thing that catches a module whose spec is fine but whose
        #      import raises (damaged native extension, missing DLL, broken
        #      import-time initialisation). None of those changes
        #      the lock, so without this a fingerprint match would hide
        #      them for as long as the pins stayed still.
        #
        # The proof costs ~6.8 s and is therefore not on every launch; the
        # recorded proof makes the steady state a single small file read.
        broken = ""
        present, detail = base_env.required_modules_present(venv_py)
        if not present:
            common.LOG.line(f"Required packages missing despite matching pins: {detail}")
            broken = detail
        elif not base_env.import_proof_is_current():
            common.LOG.line("Re-proving that the required packages still import…")
            proved, proof_detail, version = base_env.prove_required_imports(venv_py)
            if proved:
                base_env.record_import_proof(version)
                common.LOG.line(f"  All required packages import cleanly (Python {version}).")
            elif proved is None:
                # Could not run the probe. Not a finding; record nothing so the
                # next launch tries again rather than repairing on no evidence.
                common.LOG.line(f"  Import proof could not run: {proof_detail}")
            else:
                common.LOG.line(f"Required packages are present but do not import: "
                                f"{proof_detail}")
                broken = proof_detail

        if broken:
            outcome: dict = {}

            def _repair_missing() -> bool:
                ok_fix, message = base_env.repair_missing_requirements(common.LOG, broken)
                outcome["message"] = message
                return ok_fix

            dialogs.show_repair_dialog(
                _repair_missing,
                title="Restoring the app's components…",
                detail="Some components this app needs are missing or damaged. "
                       "They are being reinstalled now; nothing is being deleted "
                       "and your settings are untouched.",
            )
            if not base_env.import_proof_is_current():
                notices.append(
                    "Some of the app's components could not be restored: "
                    + outcome.get("message",
                                  "some dependencies could not be installed."))

    ffmpeg = ffmpeg_repair.ensure_ffmpeg_ready_for_launch()
    if not ffmpeg.ready:
        notices.append(ffmpeg.notice())

    optional_engines._check_kokoro_engine(notices)

    launched = launch_gui(common.LOG)
    if launched and notices:
        # One notice, and only now. A messagebox is modal while it is shown, so
        # this is only acceptable once there is a window behind it.
        dialogs.show_warning_dialog(
            "Some features are unavailable",
            "\n\n".join(notices) + f"\n\nSee log: {common.LOG.path}",
        )
    common.LOG.close()
    return 0 if launched else 1


def _venv_check() -> int:
    """Classify the environment for the launcher and exit. Never installs.

    Windows cannot use the launch path's own answer: it starts the GUI bootstrap
    detached so the console does not linger, which means the batch file is gone
    long before that process could report anything. So it asks this first — one
    bootstrap start plus one probe, ~150 ms measured — and only then starts the
    real launch. macOS already runs its launch synchronously and reads the same
    codes straight from it.

    v0.9.0 P02-B-R2: the launcher runs this on the app's own managed Python, chosen by its exact pinned folder; one that
    is not exactly the pinned build answers "repair", which makes stage 0 prove and, if need be, reinstall it.
    """
    running = _running_interpreter_problem()
    if running:
        common.LOG.line(f"[venv-check] repairable: {running}.")
        return common.EXIT_VENV_REPAIR_REQUIRED
    if repair.unfinished_replacement():
        common.LOG.line("[venv-check] repairable: an earlier environment repair did not finish; it is finished first.")
        return common.EXIT_VENV_REPAIR_REQUIRED
    health = base_env.assess_venv_health(require_tk=True)
    if health.state in ("repairable", "absent"):
        # Only spend interpreter probes once the cheap answer says something is
        # wrong, and only for the two reasons where "is anything better even
        # available?" changes the verdict from repair to degraded-but-usable.
        if health.reason in ("incompatible-python", "no-tk"):
            base = base_env.find_suitable_python(common.LOG, prefer_tk=True)
            better = base is not None and common.is_full_feature_python(
                base_env._interp_version_argv(base))
            health = base_env.assess_venv_health(require_tk=True,
                                                 compatible_base_available=better)
    common.LOG.line(f"[venv-check] {health.state}: {health.detail}")
    if health.can_launch:
        return 0
    return common.EXIT_VENV_REPAIR_REQUIRED


#: Repairable reasons whose environment can still carry the app when the repair itself fails. (v0.9.0 P02-B-R2: an
#: environment this copy made with another pinned uv still runs; "interpreter-ineligible" never does.)
_LAUNCHABLE_UNREPAIRED = ("damaged-packages", "repair-requested", "tools-changed")


def _running_interpreter_problem() -> str:
    """When this process runs on what should be the app's own managed Python, why it is not exactly the pinned build;
    ``""`` otherwise, including for any other interpreter (a developer's, a test's). One string compare and one
    ``samefile``: the launchers already checked its folders for links and its uv ``BUILD`` stamp before running it."""
    if not base_env._is_app_python(sys.executable):
        return ""
    if sys.version != uv_runner.pins().python_sys_version:
        return f"the app's own Python is not the pinned build ({sys.version.split()[0]})"
    return ""


def _repair_and_launch(headless: bool) -> int:
    """Bounded environment repair, then the normal launch health path.

    Reached only from a launcher that was told :data:`EXIT_VENV_REPAIR_REQUIRED`,
    and running on a base interpreter rather than the venv's own.
    """
    ok, message = repair.repair_venv(common.LOG, headless=headless)
    common.LOG.line(message)
    if not ok:
        kept = base_env.assess_venv_health(require_tk=not headless)
        if (kept.state == base_env.VENV_REPAIRABLE and kept.reason in _LAUNCHABLE_UNREPAIRED and kept.executes
                and kept.ssl):
            # The environment that was kept still runs; refusing to open the app would leave the user nothing
            # (v0.7.0 D3). It opens with limits, says why, and the repair is tried again on the next start.
            common.LOG.line("  The environment that was kept still runs; launching it with limits.")
            # v0.8.2 Phase 6: a refusal is not a missing file, so it is never answered with the internet.
            # v0.9.0 P02-A: a replacement refused to keep what is not this version's already says what to do.
            # v0.9.0 P02-B: a repair that was not allowed to download already says that nothing was changed.
            advice = ("Start the app again once the other install, repair or voice at work in this copy has finished."
                      if message.startswith(repair.REPAIR_REFUSED) and not repair.download_was_declined(message) else
                      "" if message.startswith(repair.REPLACE_REFUSED) or repair.download_was_declined(message) else
                      "If this keeps happening, connect to the internet and start the app again: a package file that "
                      "is missing or damaged on this computer can then be downloaded again (the app asks first).")
            return _launch_with_kokoro_healthcheck(allow_repair_handoff=False, notices=[
                f"The app's environment could not be repaired: {message} {advice}".rstrip()])
        dialogs.show_warning_dialog("The app's environment could not be repaired",
                                    f"{message}\n\nSee log: {common.LOG.path}")
        return 1
    # No second handoff: a repair has just run, so another request would loop.
    return _launch_with_kokoro_healthcheck(allow_repair_handoff=False)
