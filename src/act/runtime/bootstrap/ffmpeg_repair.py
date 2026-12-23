"""The app's own FFmpeg: made ready during first-run setup (:func:`ensure_ffmpeg`) and checked at every launch
(:func:`ensure_ffmpeg_ready_for_launch`).

The app's own build is the only FFmpeg it ever installs, inside its folder (``files/bin``); its source pin lives in
:mod:`act.media.ffmpeg.portable`, one authoritative set of constants, and its health in :mod:`act.media.ffmpeg.health`.
A limited-mode notice names only the routes really attempted. Standard library only.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

from act.media.ffmpeg import health as ffmpeg_health
from act.media.ffmpeg import portable as ffmpeg_portable

from act.runtime.bootstrap import common, processes, dialogs


def _ffmpeg_on_path() -> Optional[str]:
    return shutil.which("ffmpeg")


def _ffmpeg_in_bin() -> Optional[Path]:
    exe = common.BIN_DIR / ("ffmpeg.exe" if common.IS_WINDOWS else "ffmpeg")
    return exe if exe.exists() else None


# --- FFmpeg repair -----------------------------------------------------------
#
# Stable route keys. A limited-mode notice has to name what was *actually*
# attempted: a machine with no WinGet must not be told WinGet was tried, and a
# Mac with no Homebrew must be told that is why nothing could be repaired.
FFMPEG_ROUTE_EXISTING = "existing"
FFMPEG_ROUTE_WINGET = "winget-user"
FFMPEG_ROUTE_HOMEBREW = "homebrew"
FFMPEG_ROUTE_PORTABLE = "portable"

_FFMPEG_ROUTE_WORDING = {
    FFMPEG_ROUTE_EXISTING: "the FFmpeg copies already on this computer",
    FFMPEG_ROUTE_WINGET: "a user-scope Gyan.FFmpeg install through WinGet",
    FFMPEG_ROUTE_HOMEBREW: "a Homebrew install of ffmpeg",
    FFMPEG_ROUTE_PORTABLE: "the app's own verified FFmpeg build",
}


class FFmpegRepair:
    """The outcome of one FFmpeg repair attempt.

    Two facts that used to be one. ``ready`` is true **only** when
    ``ffmpeg_health`` holds a proved, persisted, still-running pair — an
    installer's exit code never sets it, because winget can return 0 and leave
    behind something this machine will not execute. ``routes`` records what was
    actually tried, which is what lets the failure notice be true rather than a
    hard-coded sentence claiming attempts that never happened.
    """

    __slots__ = ("ready", "routes", "detail")

    def __init__(self, ready: bool, routes=(), detail: str = "") -> None:
        self.ready = ready
        self.routes = tuple(routes)
        self.detail = detail

    def attempted(self) -> str:
        """The attempted routes as one human phrase, or ``""`` if none ran."""
        words = [_FFMPEG_ROUTE_WORDING[route] for route in self.routes
                 if route in _FFMPEG_ROUTE_WORDING]
        if not words:
            return ""
        if len(words) == 1:
            return words[0]
        return ", ".join(words[:-1]) + " and " + words[-1]

    def notice(self) -> str:
        """One truthful limited-mode sentence, naming the routes that ran."""
        parts = ["The audio tools (FFmpeg) could not be made available on this "
                 "computer."]
        attempted = self.attempted()
        if attempted:
            parts.append(f"The app tried {attempted}.")
        if self.detail:
            parts.append(self.detail)
        parts.append("Edge TTS voices still work; the tools that need FFmpeg "
                     "will say so rather than failing part-way through a job.")
        return " ".join(parts)


def _install_ffmpeg(log: common.SetupLog) -> bool:
    """Run the platform package manager's ffmpeg install. **Not** an authority.

    The return value means only *the acquisition command appeared to complete*.
    Whether this computer now has a pair it will actually run is a separate
    question, and ``ffmpeg_health`` is the only thing allowed to answer it —
    see :func:`repair_ffmpeg`. The portable fallback deliberately does **not**
    live in here any more: when it did, a winget run that exited 0 but left
    nothing provable ended the repair, because the fallback had already been
    skipped inside this function.
    """
    if common.IS_WINDOWS or common.IS_MAC:
        # v0.7.0 portable layout, and v0.8.x P1A on a Mac (D2/D3): never installed on the computer; repair_ffmpeg
        # uses the app's own build.
        return False
    log.line("  Please install ffmpeg via your package manager (apt/dnf/pacman).")
    return False


def _package_manager_route() -> Optional[str]:
    """Which package-manager route this machine can attempt, if any. None on Windows and (v0.8.x P1A) on a Mac:
    neither installs anything on the computer."""
    return None


def _no_package_manager_detail() -> str:
    """Why the package-manager route was skipped, in the user's terms."""
    if common.IS_WINDOWS or common.IS_MAC:
        return ("Nothing is installed on the computer for it: the app downloads its own verified FFmpeg build into "
                "its folder.")
    return "No supported package manager is available on this computer."


def repair_ffmpeg(log: common.SetupLog, *, assessed: bool = False) -> FFmpegRepair:
    """ASSESS → REPAIR → PROVE → PIN for FFmpeg. The one implementation.

    Setup and every normal launch both come here, so there is a single answer
    to "what does this app do when FFmpeg is missing?" rather than one answer
    for a first run and a different one for the launch that people actually
    perform every day.

    The order is containment order (§8.6): what is already here, then a
    user-scope package-manager install, then the app's own verified build.

    **Nothing short of a proved, persisted pair ends this.** The old code
    stopped as soon as the winget command exited 0 and ``establish`` then
    failed — an install that produced nothing runnable was a dead end with the
    repo-local fallback sitting unused behind it, because the fallback lived
    *inside* the installer function it had already returned from.

    ``assessed=True`` says the caller has just run the same assessment and
    found nothing, so step A is skipped rather than sweeping twice.
    """
    routes = [FFMPEG_ROUTE_EXISTING]

    if not assessed:
        pair = ffmpeg_health.ensure_ready(log)
        if pair is not None:
            log.line(f"FFmpeg verified: {pair.directory}")
            log.line(f"  {pair.version_text}")
            return FFmpegRepair(True, routes)

    log.line("No usable ffmpeg/ffprobe pair on this computer — repairing.")

    route = _package_manager_route()
    if route is not None:
        routes.append(route)
        _install_ffmpeg(log)
        # A fresh install is not on *this* process's PATH and its package
        # directory is not where it was a moment ago, so discovery runs again —
        # and its verdict, not the installer's, decides.
        pair = ffmpeg_health.establish(log)
        if pair is not None:
            log.line(f"FFmpeg verified after install: {pair.directory}")
            return FFmpegRepair(True, routes)
        log.line("  The install finished but no pair here could be proved.")
    else:
        log.line(f"  {_no_package_manager_detail()}")

    if common.IS_WINDOWS:
        routes.append(FFMPEG_ROUTE_PORTABLE)
        if _download_portable_ffmpeg_windows(log):
            # ``ffmpeg_portable`` already proved the pair at its final paths
            # and pinned it atomically. Re-running discovery here could replace
            # that pin with a different installation, so confirm *that* pair
            # instead of asking the machine again what it can find.
            pair = ffmpeg_health.pinned_pair()
            if pair is not None and ffmpeg_health.prove_pair(pair).ok:
                log.line(f"FFmpeg verified after the app's own install: "
                         f"{pair.directory}")
                return FFmpegRepair(True, routes)
            log.line("  The app's own build was installed but did not prove.")

    if common.IS_MAC:
        routes.append(FFMPEG_ROUTE_PORTABLE)
        if _download_portable_ffmpeg_macos(log):
            pair = ffmpeg_health.pinned_pair()
            if pair is not None and ffmpeg_health.prove_pair(pair).ok:
                log.line(f"FFmpeg verified after the app's own install: {pair.directory}")
                return FFmpegRepair(True, routes)
            log.line("  The app's own build was installed but did not prove.")

    detail = "" if route is not None else _no_package_manager_detail()
    return FFmpegRepair(False, routes, detail)


def ensure_ffmpeg(log: common.SetupLog) -> bool:
    """First-run setup's FFmpeg step — the same orchestration as a launch.

    v0.6.2 Plan 5 Phase 15 stopped this returning ``True`` the moment
    ``shutil.which("ffmpeg")`` answered. PRE-PLAN-6 Phase 5 went further and
    moved the whole sequence into :func:`repair_ffmpeg`, so first run and every
    later launch cannot drift into two different repair behaviours.
    """
    return repair_ffmpeg(log).ready


def _download_portable_ffmpeg_windows(log: common.SetupLog) -> bool:
    """Install the pinned portable FFmpeg build (Windows last resort).

    The work lives in :mod:`act.media.ffmpeg.portable`, which owns the *source*
    pin — version, asset, exact URL and expected SHA-256 — and performs the
    whole transaction: stream, verify the digest before extracting anything,
    validate every archive member, prove the pair in staging, promote the
    complete build with one directory rename into a versioned destination,
    prove it again at its final paths, and only then pin it through
    ``ffmpeg_health``.

    The name is kept because the call site above reads well, and because this is
    the Windows install route (v0.7.0: the only one; nothing is installed on the computer). What changed is that it can no longer trade a working FFmpeg for a
    broken one — every failure before the final pin leaves whatever was already
    pinned untouched.
    """
    pinned = ffmpeg_portable.acquire(log)
    if pinned is None:
        log.line("  Could not install a portable FFmpeg build.")
        return False
    ffmpeg_portable.cleanup_staging()
    return True


def _download_portable_ffmpeg_macos(log: common.SetupLog) -> bool:
    """The macOS install route (v0.8.x P1A, D3): the adopted app-owned build, proofs 1-7 on every acquisition and
    repair (:func:`act.media.ffmpeg.portable.acquire_macos`). With no adopted build it installs nothing and says so.
    Leftovers of an interrupted acquisition (its own staging and ``.part`` files) are removed first."""
    build = ffmpeg_portable.MACOS_FFMPEG_PIN
    if build is not None:
        ffmpeg_portable.recover_macos_staging(build)
    owner = processes._owner() if processes._contained() else None
    return ffmpeg_portable.acquire_macos(log, owner=owner) is not None


def ensure_ffmpeg_ready_for_launch() -> FFmpegRepair:
    """Assess the audio tools and, if they are not usable, **repair them**.

    **The Phase 15 gap** was that the fast path never looked at ffmpeg at all,
    so a machine whose ffmpeg had become unusable launched cheerfully and failed
    inside the first conversion.

    **The PRE-PLAN-6 gap (C1)** was what happened next: this detected the
    problem, showed a blocking warning, and launched anyway. Every repair route
    setup already had was unreachable from the launch people actually perform,
    so the app's advice amounted to running the same launcher again — the same
    non-repairing path, with the same result.

    So this now repairs. The assessment is unchanged and still costs a healthy
    machine two ``-version`` calls of the pair already proven, touching no other
    candidate: sweeping PATH here would be how a launch provokes a security
    notification by poking a blocked stranger. Only once that pinned pair is
    gone, or has stopped running, does the wider repair open — behind the
    existing progress window, because it is real work with an end.

    Never blocks launch, and never warns: the caller collects the result and
    shows at most one notice *after* the GUI exists (§8.7).
    """
    pair = ffmpeg_health.ensure_ready(common.LOG)
    if pair is not None:
        common.LOG.line(f"FFmpeg health-check: verified {pair.directory}")
        return FFmpegRepair(True, (FFMPEG_ROUTE_EXISTING,))

    common.LOG.line("FFmpeg health-check: no usable ffmpeg/ffprobe pair — repairing.")
    outcome: dict = {}

    def _repair() -> bool:
        outcome["result"] = repair_ffmpeg(common.LOG, assessed=True)
        return outcome["result"].ready

    dialogs.show_repair_dialog(
        _repair,
        title="Setting up the audio tools…",
        detail="The audio tools this app uses for audio conversion are missing "
               "or cannot run on this computer. They are being installed now; "
               "nothing is being deleted and your settings are untouched.",
    )
    result = outcome.get("result") or FFmpegRepair(False, (FFMPEG_ROUTE_EXISTING,))
    if result.ready:
        common.LOG.line("FFmpeg repaired and verified before launch.")
    else:
        common.LOG.line("FFmpeg could not be repaired; launching in limited mode.")
    return result
