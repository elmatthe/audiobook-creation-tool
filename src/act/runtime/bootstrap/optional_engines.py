"""The optional voice engines as start-up sees them: the first-run choices, the setup workers, Kokoro at launch.

The wizard offers Kokoro (checked) and OmniVoice (unchecked) from the engine registry (:data:`OPTIONAL_CHOICES`); the
voice setup itself is :mod:`act.runtime.setup`, whose workers the first-run window owns here (:func:`own_optional_setup`).
At every launch :func:`_check_kokoro_engine` proves the Kokoro engine's own environment
(``env/.venv-engines/kokoro``) and heals it offline from the files kept on this computer; a launch never downloads for
it. Standard library only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

from act.core import paths
from act.runtime.env import venv_layout
from act.runtime.process import ownership as child_ownership
from act.runtime import engine_policy
from act.runtime import engines as _engine_registry
from act.runtime.env import engine_env
from act.runtime.env import kokoro_env

from act.runtime.bootstrap import common, processes, dialogs, base_env


# ===========================================================================
#  Kokoro self-heal (probe + offline repair of the Kokoro engine's own environment)
# ===========================================================================
# v0.8.2 Phase 5C: Kokoro's packages live only in ``.venv-engines/kokoro`` (``act.runtime.env.kokoro_env``), built by uv from
# ``scripts/tts/engines/kokoro`` through the app's shared package cache; the app's own ``.venv`` no longer holds them.
# The launcher proves and self-heals that environment exactly as it proved and healed the Kokoro packages of the base
# before: offline only (a launch never downloads for Kokoro; the voice setup does, with consent).
#: The distributions a Kokoro self-heal reinstalls (with whatever else fails its RECORD check).
KOKORO_DISTS = kokoro_env.REPAIR_DISTS

# Every Kokoro subprocess this module launches opens with these lines. Building a
# KPipeline is what first initializes eSpeak NG in native code, and on an
# installation whose paths are too long for eSpeak's fixed data-path buffer that
# initialization exits the process outright (see shared/espeak_data.py). Setup and
# runtime therefore apply the *same* contract in the same place — after the kokoro
# import, before the pipeline is built — rather than one hack each.
KOKORO_SUBPROCESS_PREAMBLE = (
    "import sys\n"
    f"sys.path.insert(0, {str(common.SOURCE_ROOT)!r})\n"
    "from act.runtime.assets import espeak_data\n"
)


#: Per-environment record of the last Kokoro dependency proof, inside the Kokoro environment (so a rebuilt environment
#: never inherits it). ``tts/kokoro_synth.py`` deletes it (by the same name, under the worker's ``sys.prefix``: the same
#: environment) when a real synthesis cannot load the
#: pipeline, so the next launch proves again instead of trusting a stale success.
KOKORO_PROOF_NAME = ".kokoro-proof.json"
#: A successful proof is trusted as long as the general import proof is.
KOKORO_PROOF_MAX_AGE_S = base_env.IMPORT_PROOF_MAX_AGE_DAYS * 86400
#: A failed proof is trusted for a day: long enough that a policy-blocked native file is not retried (and the repair
#: not rerun) on every launch, short enough that a fixed machine recovers without the user doing anything.
KOKORO_FAILED_PROOF_MAX_AGE_S = 86400
#: The proof imports torch; a first import in a brand-new venv is slow (see ``IMPORT_PROBE_TIMEOUT_S``).
KOKORO_PROOF_TIMEOUT_S = 300

# The proof: import the whole synthesis chain (kokoro -> torch, misaki -> spaCy -> srsly, soundfile, scipy) and, when
# spaCy's English model is already installed, build the English G2P exactly as a real pipeline does -- spaCy model,
# srsly, eSpeak NG -- but with no Kokoro model (model=False) and the Hugging Face hub offline, so it never downloads
# anything. Missing model weights are reported separately: they are an optional download, not a broken install. They
# are read from the app's own verified model store (``act.runtime.setup.model_assets``); until v0.8.2 Phase 6 they were looked up in
# the Hugging Face ``refs/`` layout, which that store does not keep, so installed weights were reported missing.
_KOKORO_PROOF = (
    "import os, sys, json\n"
    "os.environ['HF_HUB_OFFLINE'] = '1'\n"
    f"sys.path.insert(0, {str(common.SOURCE_ROOT)!r})\n"
    "stage = 'import'\n"
    "try:\n"
    "    import soundfile, scipy, srsly, spacy, misaki.en\n"
    "    from kokoro import KPipeline\n"
    "    from act.runtime.assets import espeak_data\n"
    "    stage = 'pipeline'\n"
    "    english = spacy.util.is_package('en_core_web_sm')\n"
    "    if english:\n"
    "        espeak_data.configure()\n"
    "        KPipeline(lang_code='a', repo_id='hexgrad/Kokoro-82M', model=False)\n"
    "    try:\n"
    "        from act.runtime.setup import model_assets\n"
    "        model_assets.kokoro_model_paths()\n"
    "        weights = True\n"
    "    except Exception:\n"
    "        weights = False\n"
    "except BaseException as exc:\n"
    "    print('BROKEN:' + json.dumps({'stage': stage, 'type': type(exc).__name__, 'error': str(exc)}))\n"
    "    sys.exit(1)\n"
    "print('OK:' + json.dumps({'english_model': english, 'weights': weights}))\n"
)


def kokoro_failure_message(detail: str) -> str:
    """Plain-language reason for a failed Kokoro proof; the raw detail goes to the log, not here."""
    lowered = detail.lower()
    if "application control" in lowered or "4551" in lowered:
        return ("Windows Application Control (Smart App Control or a company policy) blocked one of the files the "
                "Kokoro voices need, so they cannot run on this computer as it is set up. Reinstalling the same "
                "files does not change that decision")
    if "dll load failed" in lowered or "cannot load library" in lowered or "winerror 126" in lowered:
        return "a library the Kokoro voices need is installed but could not be loaded"
    if "modulenotfounderror" in lowered or "no module named" in lowered:
        return "a component the Kokoro voices need is missing"
    if lowered.startswith("missing:"):
        return "the Kokoro voice packages are not installed"
    return "the Kokoro voice components are installed but failed to start"


def kokoro_packages_present(venv_py: Path) -> tuple[bool, str]:
    """Cheap **presence** probe for kokoro + soundfile + scipy. Returns ``(ok, reason)``.

    ``find_spec`` (does not import torch) is fast enough for every launch, but it is presence only: a package
    whose native extension Windows refuses to load still has a spec. ``kokoro_is_healthy`` adds the real proof.
    """
    probe = (
        "import importlib.util as u, sys; "
        "mods = ['kokoro', 'soundfile', 'scipy']; "
        "missing = [m for m in mods if u.find_spec(m) is None]; "
        "print('MISSING:' + ','.join(missing) if missing else 'OK'); "
        "sys.exit(0 if not missing else 1)"
    )
    try:
        r = processes._child_run(
            [str(venv_py), "-c", probe],
            capture_output=True, text=True, timeout=30, **processes._hidden(),
        )
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out == "OK":
            return True, "ok"
        return False, out or (r.stderr or "").strip() or "unknown"
    except Exception as exc:
        return False, f"probe failed: {exc!r}"


def prove_kokoro_dependencies(venv_py: Path) -> tuple[Optional[bool], str, dict]:
    """Really import Kokoro's synthesis chain and build its English G2P, offline. Returns ``(ok, detail, facts)``.

    Tri-state like ``prove_required_imports``: ``None`` means the probe itself could not run or finish (a cold
    first import can be very slow), which is not evidence of a broken install. ``facts`` says whether spaCy's
    English model and the Kokoro weights are already on this computer; neither being absent is a failure.
    """
    env = os.environ.copy()
    hf_cache = common.RESOURCES_DIR.joinpath(*paths.HF_CACHE_PARTS)
    env["HF_HOME"] = env.get("HF_HOME") or str(hf_cache)
    env.setdefault("HUGGINGFACE_HUB_CACHE", str(hf_cache / paths.HF_HUB_NAME))
    env["HF_HUB_OFFLINE"] = "1"
    try:
        r = processes._child_run([str(venv_py), "-c", _KOKORO_PROOF], capture_output=True, text=True,
                           timeout=KOKORO_PROOF_TIMEOUT_S, env=env, **processes._hidden())
    except subprocess.TimeoutExpired:
        return None, f"the Kokoro proof did not finish within {KOKORO_PROOF_TIMEOUT_S} s", {}
    except OSError as exc:
        return None, f"the Kokoro proof could not run: {exc!r}", {}
    lines = (r.stdout or "").strip().splitlines()
    last = lines[-1] if lines else ""
    try:
        if r.returncode == 0 and last.startswith("OK:"):
            return True, "ok", json.loads(last[3:])
        if last.startswith("BROKEN:"):
            info = json.loads(last[7:])
            return False, f"{info.get('stage')}: {info.get('type')}: {info.get('error')}", {}
    except ValueError:
        pass
    tail = (r.stderr or "").strip().splitlines()[-3:]
    # A native crash (no Python traceback) is still a real failure to start the engine.
    return False, f"exit {r.returncode}: " + (" | ".join(tail) or last or "no output"), {}


def kokoro_proof_path() -> Path:
    return kokoro_env.env_dir(common.REPO_ROOT) / KOKORO_PROOF_NAME


def _kokoro_pins() -> str:
    """The Kokoro engine's lock identity (its ``uv.lock`` hash, line endings normalised), or ``""``."""
    identity = engine_env.lock_identity(common.REPO_ROOT, kokoro_env.KEY) or {}
    return str(identity.get("uv_lock_sha256") or "")


def _kokoro_interpreter_identity() -> Optional[list]:
    """``[path, size, mtime_ns]`` of the Kokoro environment's interpreter (a rebuilt environment writes a new one)."""
    py = kokoro_env.python(common.REPO_ROOT)
    try:
        stat = py.stat()
        return [str(py), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return None


def record_kokoro_proof(ok: bool, detail: str, *, after_repair: bool = False) -> None:
    """Remember a completed proof (success or failure) for these pins and this interpreter. Never fatal."""
    if engine_env.ownership_problem(common.REPO_ROOT, kokoro_env.KEY):
        return  # the proof is kept inside the environment: nothing is written into a folder this copy did not make
    try:
        if not kokoro_proof_path().parent.is_dir():
            return  # no Kokoro environment: nothing to vouch for (never creates the folder)
        kokoro_proof_path().write_text(json.dumps({
            "ok": bool(ok), "detail": detail, "after_repair": bool(after_repair),
            "requirements_sha256": _kokoro_pins(),
            "interpreter": _kokoro_interpreter_identity(),
            "proved_at": time.time(),
        }, indent=2), encoding="utf-8")
    except OSError:
        pass  # an unrecorded proof is simply repeated next launch


def current_kokoro_proof() -> Optional[dict]:
    """The recorded proof if it still applies (same pins, same interpreter, fresh enough), else None."""
    try:
        payload = json.loads(kokoro_proof_path().read_text(encoding="utf-8"))
        if payload.get("requirements_sha256") != _kokoro_pins():
            return None
        if payload.get("interpreter") != _kokoro_interpreter_identity():
            return None
        age = time.time() - float(payload["proved_at"])
        limit = KOKORO_PROOF_MAX_AGE_S if payload.get("ok") is True else KOKORO_FAILED_PROOF_MAX_AGE_S
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
    return payload if 0 <= age <= limit else None


def kokoro_is_healthy(venv_py: Path) -> tuple[Optional[bool], str]:
    """Can the Kokoro voices actually run in this environment (the Kokoro engine's own, since v0.8.2 Phase 5C)?
    Returns ``(ok, reason)``.

    Tri-state, like ``prove_kokoro_dependencies``: ``True`` is proved healthy, ``False`` is proved (or known) broken,
    and ``None`` is **unverified** -- the proof timed out or could not run, which is not evidence either way. Callers
    must not treat ``None`` as healthy, and must not repair, reinstall or download because of it. It is never
    recorded, so the next launch simply proves again and a completed proof replaces the unverified state.

    Presence is checked on every launch (cheap). The real proof runs only when no recorded proof applies: after
    setup, a repair, a requirements change, a new interpreter, a failed real synthesis (which deletes the record), or
    after the record ages out. So the healthy launch costs one small subprocess and a file read.
    """
    present, reason = kokoro_packages_present(venv_py)
    if not present:
        return False, reason
    recorded = current_kokoro_proof()
    if recorded is not None:
        return recorded["ok"] is True, "ok" if recorded["ok"] is True else str(recorded.get("detail"))
    proved, detail, _facts = prove_kokoro_dependencies(venv_py)
    if proved is None:
        return None, f"could not be verified; the proof will be retried ({detail})"
    record_kokoro_proof(proved, detail)
    return proved, detail


def kokoro_unverified_message(detail: str) -> str:
    """Launch notice for an inconclusive Kokoro check: honest that it is unknown, and says what happens next."""
    return (f"The local Kokoro AI voices could not be verified this time ({detail}). They may work normally; the check "
            "is repeated each launch until it completes, and nothing was reinstalled or downloaded. If a Kokoro "
            "voice fails, restart the app. Edge TTS and the other voices are unaffected.")


def kokoro_repair_is_worthwhile() -> bool:
    """False while a repair has already run and its proof still failed (for these pins, today).

    Reinstalling identical pinned files cannot change an Application Control decision, so the launch does not
    rerun the installer (or reload a blocked file) every time; it says what is wrong instead.
    """
    recorded = current_kokoro_proof()
    return not (recorded is not None and recorded.get("ok") is False and recorded.get("after_repair"))


def _kokoro_runner(log: Callable[[str], None]):
    """``act.runtime.env.kokoro_env``'s uv runner for the launcher: :func:`_uv` (contained, stoppable) on the Kokoro environment."""
    folder = kokoro_env.env_dir(common.REPO_ROOT)

    def run(command: list, offline: bool) -> tuple[int, list[str]]:
        return processes._uv(list(command), offline=offline, log=log, env_dir=folder)

    return run


def rebuild_kokoro_engine(log: Callable[[str], None], *, reinstall: tuple = ()) -> "kokoro_env.Result":
    """Make the Kokoro engine's own environment whole again from the files kept on this computer: offline only (a
    launch never downloads for Kokoro and has no consent to; Install & Continue does, with consent). Records the
    proof's outcome."""
    result = kokoro_env.build(common.REPO_ROOT, _kokoro_runner(log), prove=prove_kokoro_dependencies,
                              downloads=False, log=log, reinstall=reinstall)
    if result.ok:
        record_kokoro_proof(True, "ok", after_repair=True)
    return result


def kokoro_offline_hint(result: "kokoro_env.Result") -> str:
    """What a person reads when the Kokoro engine could not be made whole at launch, which uses only the files kept on
    this computer (v0.9.0 P02-B: one answer, whatever uv's output said; the reinstall shows any download first)."""
    return (f"The local Kokoro AI voices are unavailable: {result.message}. Choose a Kokoro voice and Install & "
            "Continue to reinstall them (it shows any download first). Edge TTS and the other voices still work.")


def ensure_kokoro_installed(venv_py: Path, log: Callable[[str], None]) -> Optional[bool]:
    """Repair the Kokoro engine's own environment with the app's one package installer (uv, offline).

    Returns ``True`` when proved working, ``False`` when the repair or its proof failed, and ``None`` when the
    packages installed but the proof could not finish: unverified, so neither claimed as working nor recorded as a
    failed repair (the next launch proves again; an unfinished proof is never a reason to reinstall).

    This is the *self-heal* path (v0.8.2 Phase 5C: of ``.venv-engines/kokoro``, ``act.runtime.env.kokoro_env``): a locked uv
    sync that reinstalls the Kokoro stack and anything whose files no longer match their RECORD, from the app's
    package cache, never a hand-kept package list, so every qualified pin applies, notably ``srsly==2.5.3``, which a
    resolver left to itself replaced with a build Smart App Control blocks. ``log`` is the same callable the rest of
    the bootstrap uses, so output is tee'd to the setup log and the repair dialog's live log pane. The result is
    recorded, so a failed repair is not repeated on every launch. No model weights are downloaded here.
    """
    log("Repairing the Kokoro voice components…")
    try:
        result = rebuild_kokoro_engine(log, reinstall=KOKORO_DISTS)
        if not result.ok:
            log(f"  {result.message}")
            if result.installed and result.proved is None:
                return None  # unverified: neither working nor a failed repair; the next launch proves again
            record_kokoro_proof(False, result.message or "the Kokoro components could not be reinstalled",
                                after_repair=True)
            return False
        if not result.facts.get("weights"):
            log("  Kokoro model weights are not installed yet; the voice setup installs them (it asks first).")
        return True
    except Exception as exc:
        log(f"ensure_kokoro_installed failed: {exc!r}")
        record_kokoro_proof(False, f"repair could not run: {exc!r}", after_repair=True)
        return False


# (v0.9.0 P02-A retired ``migrate_kokoro_out_of_base``, which moved a Kokoro an earlier version had installed in the
# base ``.venv`` into its own environment: v0.9.0 needs a fresh installation folder, so the Kokoro engine is only ever
# installed in ``.venv-engines/kokoro`` by the voice setup.)


# ===========================================================================
#  The first-run wizard's optional voice choices
# ===========================================================================
#: The two optional voice choices of the first-run wizard, in the approved order, with the approved defaults
#: (Kokoro checked, OmniVoice unchecked) and what each one is. v0.8.0 Phase 3 appended OmniVoice, unchecked; the
#: Qwen3 choices went in v0.9.0 P01-C and Chatterbox Turbo's in P01-D.
#: These are Windows' words, as released; :func:`optional_choices_for` gives a Mac its own OmniVoice line.
#: v0.8.2 Phase 5A: read from the engine registry (``act.runtime.engines``, standard library only), never a copy.
WINDOWS_OPTIONAL_CHOICES = _engine_registry.TABLES.optional_choices
#: macOS P4B: the OmniVoice line on a Mac, where it runs on Apple Silicon (P4A owner-accepted, 2026-11-16).
OMNIVOICE_MAC_NOTE = ("Six more cloned voices from a separate engine, on this Mac's GPU (Apple Silicon). "
                      "NON-COMMERCIAL: the model weights are CC-BY-NC and its audio tokenizer has its own licence; the "
                      "full terms are shown before anything is downloaded.")


def optional_choices_for(platform: str) -> tuple:
    """The wizard's optional voice choices on *platform*: the same two everywhere, Kokoro (checked) and OmniVoice
    (unchecked), in that order. Windows' exactly as released; a Mac's (macOS P4B) with OmniVoice's own Mac line, the one
    real difference (Apple Silicon rather than an NVIDIA GPU)."""
    if platform != engine_policy.MACOS:
        return WINDOWS_OPTIONAL_CHOICES
    return tuple((c, label, default, OMNIVOICE_MAC_NOTE if c == "omnivoice" else note)
                 for c, label, default, note in WINDOWS_OPTIONAL_CHOICES)


OPTIONAL_CHOICES = optional_choices_for(sys.platform)


def optional_estimates() -> dict:
    """``{component: "about N GB"}`` from the pre-venv estimate (manifest figures; no probe, no network).

    Any failure leaves the sizes out rather than stopping setup.
    """
    try:
        from act.runtime.setup import client
        return client.estimate_texts([component for component, *_rest in OPTIONAL_CHOICES])
    except Exception:  # noqa: BLE001 - sizes are informative only
        return {}


# ===========================================================================
#  The first-run window owns its optional-setup workers (v0.8.x P5-B)
# ===========================================================================
#: How long this setup process, once its first-run window has closed, lets a voice check or install that is still
#: running end its worker by itself before the orderly end ends whatever is left. A run asked to stop gives its worker
#: ``optional_setup_protocol.CANCEL_GRACE_S`` (10 s) and then ends the worker's process group, confirming it empty
#: within ``TERMINATE_WAIT_S`` (15 s), before it reaps the worker; this bound covers both, with a margin.
OPTIONAL_SETUP_SETTLE_S = 30.0


def own_optional_setup() -> Optional["child_ownership.Owner"]:
    """Make this setup process the owner of the optional-setup workers its first-run window starts (v0.8.x P5-B).

    POSIX: the ownership the app window gives the workers it starts (``launcher.main`` calls
    ``subprocess_utils.enable_containment``), held by setup's own owner (:func:`_owner`, which also ends this process's
    children at exit). ``process_containment.spawn`` then starts each worker as a class-A child: its own process group,
    started through ``child_entry.py`` on this process's lifeline. A worker under a lifeline starts its pip and engine
    probes the same way on its own lifeline, so each of them -- in a process group of its own -- ends when the worker
    ends, however the worker ends (a forced Cancel or time-out ends the worker's group), and the worker ends when this
    process ends, however it ends (SIGKILL, a crash, Force Quit, a closed Terminal window). Before, the first-run window
    owned nothing: the worker and its pip led sessions of their own, and a forced stop or the window's end left them
    running. Returns the owner, or ``None`` on Windows, where nothing changes (Job Objects).
    """
    if not processes._contained():
        return None
    from act.runtime.process import subprocess_utils

    owner = processes._owner()
    subprocess_utils.enable_containment(common.LOG.line)  # the same object: both are ``child_ownership.owner()``
    return owner


def settle_optional_setup(owner: "child_ownership.Owner", bound_s: float = OPTIONAL_SETUP_SETTLE_S) -> bool:
    """The first-run window has closed (v0.8.x P5-B, POSIX): nothing new starts, each worker still running is ended by
    its own run within *bound_s*, and then the orderly end (bounded) ends whatever this process still owns.

    The order is the point. A worker's own run (``WorkerRun``) ends the worker's process group only while that group's
    id is proved to be the worker's, confirms it empty and only then reaps the worker (P5-A), and its outcome is a clean
    one only when that end was confirmed (P5-A-R1). The orderly end (``Owner.shutdown``) signals and reaps without
    holding that proof, so it waits until every run has reaped its worker. A worker still unreaped when *bound_s* is
    spent has its group ended the P5-A way first (``child_ownership.end_led_group``: proved, signalled, confirmed, never
    reaped there), so even then nothing is reaped before its group was judged; its run, if it is still going, then
    reports what it can prove (never a clean outcome it cannot). This process's lifeline ends anything after that.
    Returns True when nothing this process owned was still unreaped once the window had closed and *bound_s* allowed.
    """
    owner.begin_closing()  # from here no worker, pip or probe starts in this process: a request raises, nothing runs
    deadline = time.monotonic() + max(0.0, bound_s)
    while True:
        running = [child for child in owner.children() if child.proc.returncode is None]
        if not running or time.monotonic() >= deadline:
            break
        time.sleep(0.05)
    if running:
        common.LOG.line(f"Setup is closing: {len(running)} optional-setup process(es) had not ended {bound_s:.0f} s "
                        "after the window closed; they are being ended now.")
        for child in running:
            if child.kind == child_ownership.CLASS_A:
                child_ownership.end_led_group(child.proc, child.start_time)
    owner.shutdown()
    return not running


# ===========================================================================
#  The launch's Kokoro check
# ===========================================================================
def _check_kokoro_engine(notices: list[str]) -> None:
    """The launch's Kokoro check (v0.8.2 Phase 5C: of its own environment, ``act.runtime.env.kokoro_env``). Not installed is
    no finding (Edge and everything else work; the voice setup offers Kokoro). An environment its receipt does not
    vouch for (an update changed Kokoro's lock, an unfinished install) is made whole again
    offline from the kept files; then the released proof-and-self-heal applies to it. Never blocks the launch."""
    state = kokoro_env.assess(common.REPO_ROOT)
    if state.state == kokoro_env.ABSENT:
        common.LOG.line("Kokoro voices: not installed (the voice setup offers them; Edge TTS works without them).")
        return
    if state.state == kokoro_env.REFUSED:
        # v0.9.0 P02-C: not this copy's own: never repaired, run or changed.
        common.LOG.line(f"Kokoro environment: {state.reason}")
        notices.append(f"The local Kokoro AI voices are unavailable. {state.reason} Edge TTS and the other voices still "
                       "work.")
        return
    if state.state != kokoro_env.READY:
        common.LOG.line(f"Kokoro environment: {state.reason} — making it whole again from the files kept on "
                        "this computer…")
        rebuilt: dict = {}

        def _rebuild() -> bool:
            rebuilt["result"] = rebuild_kokoro_engine(common.LOG.line)
            return rebuilt["result"].ok

        dialogs.show_repair_dialog(_rebuild)
        result = rebuilt.get("result")
        if result is None or not result.ok:
            message = result.message if result is not None else "the repair could not run"
            common.LOG.line(f"  Kokoro environment not repaired: {message}")
            notices.append(kokoro_offline_hint(result or kokoro_env.Result(False, message)))
            return
    venv_py = kokoro_env.python(common.REPO_ROOT)
    ok, reason = kokoro_is_healthy(venv_py)
    common.LOG.line(f"Kokoro health-check: {reason}")
    # ``ok is None`` is unverified (the proof could not finish): not healthy, and not broken, so no repair.
    if ok is False and kokoro_repair_is_worthwhile():
        common.LOG.line("Kokoro voices not usable — attempting an in-venv repair…")
        # The repair proves the result itself: building the G2P loads the same native files a first synthesis
        # would, so Smart App Control evaluates them inside this dialog -- without the model, so no surprise
        # ~300 MB download.
        repair_result: dict = {}

        def _repair_kokoro() -> bool:
            repair_result["ok"] = ensure_kokoro_installed(venv_py, common.LOG.line)
            return bool(repair_result["ok"])

        dialogs.show_repair_dialog(_repair_kokoro)
        if repair_result.get("ok") is None:
            # The repair finished without a completed proof; asking again now would just wait out the same limit.
            ok, reason = None, "the repair finished but its proof could not complete"
        else:
            ok, reason = kokoro_is_healthy(venv_py)
        common.LOG.line(f"Kokoro health-check after repair: {reason}")
    elif ok is False:
        common.LOG.line("  A repair already ran for this environment and could not fix it; not repeating it today.")
    if ok is None:
        notices.append(kokoro_unverified_message(reason))
    elif not ok:
        fix = ("" if "application control" in reason.lower() or "4551" in reason else
               venv_layout.shown(" Starting the app again on another day repeats the repair; the setup log is in "
                                 "files\\runtime-data\\logs."))
        notices.append(
            f"The local Kokoro AI voices are unavailable: {kokoro_failure_message(reason)}. Edge TTS and "
            f"the other voices still work.{fix}")
