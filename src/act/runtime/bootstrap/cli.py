"""``main``: the bootstrap's arguments and routes (``__main__.py`` runs it after the script-entry prologue).

No arguments: the fast path when the environment is valid, else first-run setup (``--headless`` without the window,
``--skip-kokoro-download`` to leave Kokoro unchecked). ``--venv-check``, ``--launch-only`` and ``--repair-venv`` are the
launchers' routes (``launch``); ``--profile`` and ``--self-test`` are for developers. Exit statuses are
:mod:`act.runtime.bootstrap.common`'s. Standard library only.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

from act.core import paths
from act.media.ffmpeg import health as ffmpeg_health
from act.runtime.env import uv as uv_runner
from act.runtime.env import kokoro_env

from act.runtime.bootstrap import common, base_env, optional_engines, ffmpeg_repair, launch, first_run


# ===========================================================================
#  HuggingFace cache redirect (keep the ~300 MB Kokoro model in the project tree)
# ===========================================================================
def _configure_hf_cache() -> Path:
    """Point the HuggingFace cache at ``files/runtime-data/models/huggingface/``.

    Without this, the ~300 MB Kokoro-82M model lands in the user's home
    (``~/.cache/huggingface/``). Setting ``HF_HOME`` here — before any kokoro /
    huggingface import in this process — and relying on ``launch_gui`` copying
    ``os.environ`` to the spawned GUI keeps the model inside the project folder,
    so uninstalling the app is just deleting the folder. ``HUGGINGFACE_HUB_CACHE``
    is set too for older kokoro/huggingface_hub versions that still read it.
    """
    hf_cache = common.RESOURCES_DIR.joinpath(*paths.HF_CACHE_PARTS)
    try:
        hf_cache.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    os.environ["HF_HOME"] = str(hf_cache)
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_cache / paths.HF_HUB_NAME))
    return hf_cache


# ===========================================================================
#  Entry point
# ===========================================================================
def _platform_sane() -> bool:
    """Refuse to run the wrong OS's flow (defence in depth; the .bat/.command
    already gate this)."""
    return common.IS_WINDOWS or common.IS_MAC or sys.platform.startswith("linux")


# (v0.9.0 P02-A retired the leftover-layout notice: until v0.6.7 the application lived in ``the pre-v0.6.7 application
# folder``, and a launch reported such a folder in the launcher window's status bar. v0.9.0 is installed in a fresh
# folder; nothing looks for, reports, moves or deletes a ``the pre-v0.6.7 application folder`` any more.)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audiobook Creation Tool bootstrap")
    parser.add_argument("--launch-only", action="store_true",
                        help="Health-check the existing installation, repair "
                             "only what is broken (packages, FFmpeg, Kokoro), "
                             "then launch the GUI. The fast path used once "
                             "env/.venv exists; it does not run first-run setup.")
    parser.add_argument("--skip-kokoro-download", action="store_true",
                        help="Default the first-run Kokoro voices choice to unchecked. "
                             "Since v0.8.2 Phase 5C the Kokoro engine has its own environment, "
                             "installed with the Kokoro voices by the voice setup.")
    parser.add_argument("--headless", action="store_true",
                        help="Install without requiring a working Tkinter GUI "
                             "(CLI-only fallback, used when Tk cannot be set up).")
    parser.add_argument("--self-test", action="store_true",
                        help="Run detection logic only — no installs, no GUI. "
                             "For developer verification.")
    parser.add_argument("--venv-check", action="store_true",
                        help="Classify the existing environment and exit. Used by "
                             "the Windows launcher, which cannot wait for the "
                             "detached GUI launch and so asks first. No installs, "
                             "no GUI, no launch.")
    parser.add_argument("--profile", choices=uv_runner.PROFILES,
                        help="Developer use: choose this copy's installation profile ('dev' adds pytest and the "
                             "test tools; 'user', the default, does not), keep it for every later launch, sync "
                             "the environment to it and exit. A profile is never chosen automatically.")
    parser.add_argument("--repair-venv", action="store_true",
                        help="Rebuild the Python environment and its packages, "
                             "then launch. Must be run from a base interpreter, "
                             "never from inside the venv being replaced. The "
                             "rebuild touches only the Python environment; the "
                             "launch that follows checks FFmpeg, as every launch "
                             "does, and repairs it if it is missing or cannot run.")
    args = parser.parse_args(argv)

    if not _platform_sane():
        common.LOG.line(f"Unsupported platform: {sys.platform}")
        return 2

    # Keep the HuggingFace model cache inside the project tree for every path
    # (self-test, fast launch, and first-run setup all inherit it).
    _configure_hf_cache()

    if args.self_test:
        return _self_test()

    if args.profile:
        return _set_profile(args.profile)

    if args.venv_check:
        return launch._venv_check()

    if args.repair_venv:
        return launch._repair_and_launch(headless=args.headless)

    if args.launch_only and launch._running_interpreter_problem():
        # v0.9.0 P02-B-R2: both launchers start this on the app's own managed Python; one that is not exactly the
        # pinned build is replaced by stage 0 on the repair route.
        common.LOG.line(f"[launch] repairable: {launch._running_interpreter_problem()}.")
        return common.EXIT_VENV_REPAIR_REQUIRED

    if args.launch_only:
        # Fast path from the .bat/.command. Bounded self-heal — environment,
        # packages, FFmpeg, Kokoro — before launching, so a broken or partial
        # install is repaired on every launch and not only on a first run.
        handed_off = launch.hand_off_launch_only()  # Windows: continue in a hidden-console process; None elsewhere
        if handed_off is not None:
            return handed_off
        return launch._launch_with_kokoro_healthcheck()

    # Fast path: a valid venv already exists → health-check Kokoro, then launch.
    if base_env.venv_is_valid():
        common.LOG.line("Existing virtual environment detected — launching.")
        return launch._launch_with_kokoro_healthcheck()

    # First run. Headless mode skips the Tk dialog (no GUI-capable Python).
    if args.headless:
        return _run_headless(skip_kokoro=args.skip_kokoro_download)
    return first_run.run_with_gui(skip_kokoro_default=args.skip_kokoro_download)


def _set_profile(profile: str) -> int:
    """``--profile``: record the explicit choice (transitional rule 3), then sync the environment to it in place when
    that is safe, and exit. Launches keep the recorded profile from then on."""
    base_env.select_profile(profile)
    common.LOG.line(f"Installation profile set to '{profile}'; every later launch keeps it.")
    problem = base_env.in_place_sync_problem() or ("" if common.VENV_DIR.exists() else "there is no environment yet")
    if problem:
        common.LOG.line(f"  The environment is brought to it by the next Setup_and_Run ({problem}).")
        common.LOG.close()
        return 0
    if base_env.requirements_are_current():
        common.LOG.line("  The environment already has this profile.")
        common.LOG.close()
        return 0
    ok, reason = base_env.reconcile_requirements(common.LOG)
    common.LOG.line("  The environment now has this profile." if ok
                    else f"  The environment could not be synced ({reason}).")
    common.LOG.close()
    return 0 if ok else 1


def _run_headless(skip_kokoro: bool) -> int:
    """First-run setup with no Tk dialog: build venv + deps + ffmpeg + validate.

    Used when the launcher could not set up a GUI-capable Python. No optional voice is installed here: that needs the
    review screen and a person's confirmation, so this unattended path never downloads a model.
    """
    common.LOG.line("Running headless setup (no setup window).")

    def progress(step: int, message: str) -> None:
        common.LOG.line(f"[step {step}] {message}")

    ok, final = first_run.run_setup(progress, common.LOG, headless=True)
    common.LOG.line(final)
    if ok:
        # v0.8.2 Phase 4 (minor finding 2): headless is also chosen where Tk works (qualification, remote setup), so
        # the summary says what the environment really has instead of always claiming Tk is missing.
        if base_env._tcl_tk_ok(common.venv_python()):
            common.LOG.line("Setup finished. The app window can start: run Setup_and_Run-audiobook-creation-tool"
                            + (".command." if common.IS_MAC else ".bat."))
        else:
            common.LOG.line("Setup finished. The graphical window needs Tk, which this environment cannot start. "
                            "To enable it: " + (
                         "run Setup_and_Run-audiobook-creation-tool.command again (it replaces the app's own Python "
                         "if it cannot start Tk)." if common.IS_MAC else
                         "run Setup_and_Run-audiobook-creation-tool.bat again (it replaces the app's own Python if "
                         "it cannot start Tk)."))
    common.LOG.close()
    return 0 if ok else 1


def _self_test() -> int:
    """Exercise the read-only detection paths without installing anything."""
    common.LOG.line("[self-test] Running detection-only checks (no installs)…")
    common.LOG.line(f"[self-test] REPO_ROOT        = {common.REPO_ROOT}")
    common.LOG.line(f"[self-test] VENV_DIR         = {common.VENV_DIR} (exists={common.VENV_DIR.exists()})")
    common.LOG.line(f"[self-test] venv_is_valid    = {base_env.venv_is_valid()}")
    common.LOG.line(f"[self-test] uv.lock          = {common.UV_LOCK_FILE} (exists={common.UV_LOCK_FILE.exists()})")
    common.LOG.line(f"[self-test] HF_HOME          = {os.environ.get('HF_HOME')}")
    # Exercise the Kokoro health-check path (detection only — never installs here; v0.8.2 Phase 5C: its own environment).
    kokoro_state = kokoro_env.assess(common.REPO_ROOT)
    if kokoro_state.state == kokoro_env.READY:
        k_ok, k_reason = optional_engines.kokoro_is_healthy(kokoro_env.python(common.REPO_ROOT))
        common.LOG.line(f"[self-test] kokoro health    = {k_ok} ({k_reason})")
    else:
        common.LOG.line(f"[self-test] kokoro health    = n/a ({kokoro_state.reason})")
    py = base_env.find_suitable_python(common.LOG)
    common.LOG.line(f"[self-test] suitable Python  = {py}")
    if py is not None:
        common.LOG.line(f"[self-test] capabilities     = {base_env.probe_capabilities(py)}")
    common.LOG.line(f"[self-test] ffmpeg on PATH   = {ffmpeg_repair._ffmpeg_on_path()}")
    common.LOG.line(f"[self-test] ffmpeg in bin    = {ffmpeg_repair._ffmpeg_in_bin()}")
    common.LOG.line(f"[self-test] ffprobe available= {base_env._ffprobe_available()}")
    # Detection only: --self-test performs no installs and executes nothing, so
    # it reports the *pinned* pair rather than proving a new one.
    _pinned = ffmpeg_health.pinned_pair()
    common.LOG.line(f"[self-test] ffmpeg verified  = {_pinned.directory if _pinned else None}")
    common.LOG.line(f"[self-test] ffmpeg candidates= "
                    f"{[str(p.directory) for p in ffmpeg_health.discover_pairs()]}")
    common.LOG.line(f"[self-test] launch target    = {launch._launch_target()} "
                    f"(exists={launch._launch_target().exists()})")
    common.LOG.line("[self-test] OK — detection logic ran without side effects.")
    common.LOG.close()
    return 0
