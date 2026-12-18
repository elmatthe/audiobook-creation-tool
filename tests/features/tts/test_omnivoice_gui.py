"""v0.8.0 Phase 2 -- the six OmniVoice voices in the TTS panel's existing queue.

Dispatch reads ``VoiceEntry.backend``; the voices route to ``omnivoice_file_to_mp3`` by voice id; the output is named by
the frozen label; an unavailable voice is reported with the engine's own sentence and refused at Start before a run is
reserved when installing cannot help (no NVIDIA GPU, a changed recording); otherwise (v0.8.0 Phase 3) the existing
Install & Continue offers the ``omnivoice`` component, and only an installed-and-rechecked voice starts the frozen run,
once. Cancel and the file-boundary run loop are the ones every local engine uses. **No synthesis runs**:
``act.features.tts.engines.omnivoice.synth`` is a stub, and the review dialog is a stand-in (nothing is planned, downloaded or installed).
"""

from __future__ import annotations

from pathlib import Path

import pytest

import source_probe

tk = pytest.importorskip("tkinter")

from act.features.tts import panel as panel_module  # noqa: E402
from act.features.tts import voices as vr  # noqa: E402

from test_tts_importing import (  # noqa: E402,F401
    _Stubs,
    make_panel,
    output_base,
    panel_tree,
    sources,
    stubs,
    tk_root,
)
from test_tts_jobs import accept, direct_panel, landed, run_attempt  # noqa: E402,F401
# v0.9.0 P01-C: the stub moved to the shared, engine-neutral support module (with the deleted Qwen3 suite's helpers).
from tts_panel_support import OmniVoiceStub, select  # noqa: E402,F401

OMNIVOICE = [(v.voice_id, v.display_label) for v in vr.VOICES if v.backend == "omnivoice"]


@pytest.fixture()
def omni(monkeypatch):
    return OmniVoiceStub().install(monkeypatch)


def offers(log: list):
    def installable(backend, voice_id, reason):
        from act.features.tts import voice_install

        component = voice_install.installable(backend, voice_id, reason)
        log.append((backend, component))
        return component
    return installable


@pytest.mark.parametrize("platform, count", [("win32", 20), ("darwin", 20)])
def test_the_six_voices_are_in_the_dropdown_after_every_earlier_voice(make_panel, omni, monkeypatch, platform, count):
    """Both platforms list the same 20 voices (Windows listed 26 until v0.9.0 P01-D removed the six Chatterbox Turbo
    voices; a Mac, P4C, already offered 20). The six OmniVoice voices come last on both."""
    from act.runtime import engine_policy

    monkeypatch.setattr(engine_policy, "current_platform", lambda: platform)
    panel = make_panel(omnivoice_status=omni.status)
    values = list(panel.voice_combo["values"])
    assert values[-6:] == [label for _id, label in OMNIVOICE] and len(values) == count


@pytest.mark.parametrize("voice_id,label", OMNIVOICE)
def test_each_voice_routes_to_the_omnivoice_engine_by_voice_id(make_panel, output_base, tmp_path, stubs, omni,
                                                              voice_id, label):
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status)
    select(panel, label)
    params = run_attempt(panel)
    assert params["backend"] == "omnivoice"
    (call,) = omni.calls
    assert call["voice_id"] == voice_id and call["chunk_pause_ms"] == 700 and call["end_silence_ms"] == 0
    assert call["cancel_check"] == panel._controller.cancel_check
    assert landed(params) == [f"one-{label}.mp3"], "named by the frozen label, never the id"
    assert stubs.conversion_jobs == [] and stubs.kokoro_calls == []


# (test_an_omnivoice_clone_never_reaches_its_chatterbox_twin went in v0.9.0 P01-D: OmniVoice is the only cloned engine
# left, so no same-named twin of another engine exists; each voice reaching only OmniVoice, never Edge or Kokoro, is
# asserted by test_each_voice_routes_to_the_omnivoice_engine_by_voice_id above.)


def test_the_engine_line_names_omnivoice_and_no_speed_control_or_notice_is_shown(make_panel, omni):
    panel = make_panel(omnivoice_status=omni.status)
    select(panel, "OmniVoice - Female 2")
    assert panel.backend_label_var.get().startswith(f"Engine: {panel_module.OMNIVOICE_ENGINE_LABEL}  |")
    assert not panel.kokoro_speed_frm.winfo_manager() and not panel.edge_rate_frm.winfo_manager()
    assert not panel.kokoro_notice_lbl.winfo_manager()
    assert omni.status_requests == ["omnivoice-female-2"]


def test_choosing_other_engines_asks_the_omnivoice_seam_nothing(make_panel, omni):
    panel = make_panel(omnivoice_status=omni.status)
    kokoro = next(v for v in vr.VOICES if v.backend == "kokoro")
    for label in (kokoro.display_label, vr.DEFAULT_VOICE_LABEL):
        select(panel, label)
    assert omni.status_requests == []


def test_an_unavailable_voice_installing_cannot_help_is_refused_at_start_without_an_install_offer(
        make_panel, output_base, tmp_path, stubs, monkeypatch):
    """No NVIDIA GPU (or a changed recording): the real ``voice_install.installable`` answers ``None``, so the voice's
    own sentence is shown and nothing is offered, frozen or reserved (v0.8.0 Phase 3: never a useless install)."""
    from tkinter import messagebox

    from act.features.tts.engines.omnivoice import runtime as ov

    omni = OmniVoiceStub(available={"omnivoice-male-3": (False, ov.NO_GPU_MESSAGE)}).install(monkeypatch)
    monkeypatch.setattr(ov, "detect_gpu", lambda: None)
    asked: list = []
    warnings: list = []
    monkeypatch.setattr(messagebox, "showwarning", lambda title, message, **k: warnings.append((title, message)))
    monkeypatch.setattr(panel_module.output_paths, "reserve_run_directory",
                        lambda *a, **k: pytest.fail("a refused run reserved a directory"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                  installable=offers(asked),
                                  install_dialog=lambda *a: pytest.fail("an install that cannot help was offered"))
    select(panel, "OmniVoice - Male 3")
    assert panel._voice_available is False and panel.voice_status_var.get() == ov.NO_GPU_MESSAGE
    assert accept(panel) == {}, "no worker was started"
    assert warnings == [("Voice unavailable", ov.NO_GPU_MESSAGE)]
    assert asked == [("omnivoice", None)] and omni.calls == []


def test_a_selection_that_goes_stale_after_selection_is_refused_at_start(
        make_panel, output_base, tmp_path, stubs, omni, monkeypatch):
    """Available when picked, gone when Start is pressed: availability is asked again at Start and the run never begins;
    no other voice or engine is used. (Proved on a Chatterbox Turbo voice until v0.9.0 P01-D removed that engine.)"""
    from tkinter import messagebox

    monkeypatch.setattr(messagebox, "showwarning", lambda *a, **k: None)
    monkeypatch.setattr(panel_module.output_paths, "reserve_run_directory",
                        lambda *a, **k: pytest.fail("a refused run reserved a directory"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                  installable=lambda backend, voice_id, reason: None)
    select(panel, "OmniVoice - Female 1")
    assert panel._voice_available is True

    omni.available["omnivoice-female-1"] = (False, "the recording was removed")
    assert accept(panel) == {}, "the stale selection started a run"
    assert omni.calls == [] and stubs.conversion_jobs == [] and stubs.kokoro_calls == []
    assert panel.selected_voice_label.get() == "OmniVoice - Female 1", "no silent swap"
    assert panel._voice_available is False
    assert "removed" in panel.voice_status_var.get()


def _install_offer(monkeypatch, *, outcome: dict, make_available: bool):
    """A stand-in review dialog: records the offer and, like the real one, makes the voice available only by
    'installing' it. The real ``voice_install.installable`` decides the offer (installing would help: a GPU is present,
    the engine is not ready)."""
    from act.features.tts.engines.omnivoice import runtime as ov

    omni = OmniVoiceStub(available={"omnivoice-female-2": (False, ov.UNCHECKED_MESSAGE)}).install(monkeypatch)
    monkeypatch.setattr(ov, "install_would_help", lambda voice_id=None: True)
    offered: list = []

    def dialog(panel, component, reason):
        offered.append((component, reason, len(omni.calls)))
        if make_available:
            omni.available["omnivoice-female-2"] = (True, "ok")
        return dict(outcome)

    return omni, offered, dialog


def test_a_skipped_omnivoice_voice_offers_install_and_continue_and_starts_the_frozen_run_once(
        make_panel, output_base, tmp_path, stubs, monkeypatch):
    from tkinter import messagebox

    from act.features.tts.engines.omnivoice import runtime as ov

    omni, offered, dialog = _install_offer(monkeypatch, outcome={"state": "installed", "verified": ["omnivoice"]},
                                           make_available=True)
    monkeypatch.setattr(messagebox, "showwarning", lambda *a, **k: pytest.fail(f"warned: {a}"))
    asked: list = []
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                  installable=offers(asked), install_dialog=dialog)
    select(panel, "OmniVoice - Female 2")
    params = run_attempt(panel)
    assert asked == [("omnivoice", "omnivoice")]
    assert offered == [("omnivoice", ov.UNCHECKED_MESSAGE, 0)], "offered once, before anything was synthesised"
    assert [c["voice_id"] for c in omni.calls] == ["omnivoice-female-2"], "the frozen run started exactly once"
    assert landed(params) == ["one-OmniVoice - Female 2.mp3"]


@pytest.mark.parametrize("outcome", [{}, {"state": "skipped"}, {"state": "cancelled"},
                                     {"state": "failed", "message": "offline"}])
def test_closing_skipping_cancelling_or_failing_the_install_never_starts_a_conversion(
        make_panel, output_base, tmp_path, stubs, monkeypatch, outcome):
    from tkinter import messagebox

    omni, offered, dialog = _install_offer(monkeypatch, outcome=outcome, make_available=False)
    said: list = []
    monkeypatch.setattr(messagebox, "showinfo", lambda title, message, **k: said.append((title, message)))
    monkeypatch.setattr(panel_module.output_paths, "reserve_run_directory",
                        lambda *a, **k: pytest.fail("an abandoned install reserved a directory"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                  installable=offers([]), install_dialog=dialog)
    select(panel, "OmniVoice - Female 2")
    assert accept(panel) == {}
    assert len(offered) == 1 and omni.calls == []
    assert said and said[0][0] == "Conversion not started"


def test_a_source_changed_during_install_and_continue_is_not_narrated(
        make_panel, output_base, tmp_path, stubs, monkeypatch):
    """The run is frozen before the install; a source that changes meanwhile is never silently narrated."""
    from tkinter import messagebox

    omni, offered, dialog = _install_offer(monkeypatch, outcome={"state": "installed"}, make_available=True)
    panel, chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                 installable=offers([]), install_dialog=None)

    def changing_dialog(panel_, component, reason):
        result = dialog(panel_, component, reason)
        for source in chosen:
            Path(source).write_text("a different book", encoding="utf-8")
        return result

    panel._install_dialog = changing_dialog
    said: list = []
    monkeypatch.setattr(messagebox, "showinfo", lambda title, message, **k: said.append((title, message)))
    select(panel, "OmniVoice - Female 2")
    assert accept(panel) == {}
    assert len(offered) == 1 and omni.calls == []
    assert said and "changed or was removed" in said[0][1]


def test_a_cancel_mid_file_removes_the_partial_output(make_panel, output_base, tmp_path, stubs, omni):
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status)
    select(panel, "OmniVoice - Female 1")
    omni.cancel_at_chunk = panel.cancel_job
    params = run_attempt(panel)
    assert omni.calls, "the engine was reached"
    assert not any(item["destination"].exists() for item in params["items"])


def test_dispatch_reads_the_backend_never_the_label():
    import ast

    compares = [ast.unparse(node) for node in ast.walk(panel_tree()) if isinstance(node, ast.Compare)]
    omni_tests = [text for text in compares if "'omnivoice'" in text]
    assert omni_tests and all("backend" in t and "display_label" not in t for t in omni_tests)
    assert "convert_with_omnivoice" in ast.unparse(panel_tree())


# --------------------------------------------------------------------------- #
# Moved here in v0.9.0 P01-D from the Chatterbox integration and engine suites, which were removed with that engine:
# shared panel behaviour and structure they proved with a Chatterbox voice, now proved with OmniVoice, the cloned
# engine left. (An audit of the 17 deleted modules listed them.)
# --------------------------------------------------------------------------- #
def test_startup_imports_load_no_local_engine_module_or_torch():
    """The lazy engine imports are not reachable from startup: the launcher, this panel and Kokoro's host module open
    on a machine with no local engine installed (formerly proved for Chatterbox Turbo)."""
    import subprocess
    import sys

    scripts = Path(panel_module.__file__).resolve().parents[3]
    probe = ("import sys; sys.path.insert(0, %r); import act.app.launcher, act.features.tts.panel, act.features.tts.engines.kokoro; "
             "print(sorted(m for m in sys.modules if m.split('.')[0] in ('torch', 'omnivoice', 'kokoro') "
             "or m in ('act.features.tts.engines.omnivoice.synth', 'act.features.tts.engines.omnivoice.runtime', 'act.features.tts.engines.omnivoice.worker')))" % str(scripts))
    result = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_an_unimportable_engine_is_reported_rather_than_raised(make_panel, monkeypatch):
    """The real seam, with no ``act.features.tts.engines.omnivoice.runtime`` importable at all: a status with a reason, never a crash."""
    panel = make_panel(omnivoice_status=panel_module.omnivoice_status,
                       installable=lambda backend, voice_id, reason: None)
    with pytest.MonkeyPatch.context() as mp:
        mp.setitem(__import__("sys").modules, "act.features.tts.engines.omnivoice.runtime", None)
        select(panel, "OmniVoice - Female 1")
    assert panel._voice_available is False
    assert "not available on this computer" in panel.voice_status_var.get()
    assert "Every other voice is unaffected." in panel.voice_status_var.get()


def test_a_run_is_refused_when_the_engine_itself_cannot_be_checked(make_panel, output_base, tmp_path, stubs,
                                                                   monkeypatch):
    """The real seam, whose engine raises when asked: Start is refused and nothing else is used instead."""
    import sys
    import types
    from tkinter import messagebox

    module = types.ModuleType("act.features.tts.engines.omnivoice.runtime")
    module.voice_availability = lambda _v: (_ for _ in ()).throw(ModuleNotFoundError("No module named 'torch'"))
    monkeypatch.setitem(sys.modules, "act.features.tts.engines.omnivoice.runtime", module)
    monkeypatch.setattr(messagebox, "showwarning", lambda *a, **k: None)
    monkeypatch.setattr(panel_module.output_paths, "reserve_run_directory",
                        lambda *a, **k: pytest.fail("a refused run reserved a directory"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=panel_module.omnivoice_status,
                                  installable=lambda backend, voice_id, reason: None)
    select(panel, "OmniVoice - Female 1")
    assert "could not be checked" in panel.voice_status_var.get()
    assert accept(panel) == {}, "an unusable engine started a run"
    assert stubs.conversion_jobs == [] and stubs.kokoro_calls == [], "and did not quietly use another engine"
    assert panel.selected_voice_label.get() == "OmniVoice - Female 1", "no silent swap"


def test_a_direct_txt_is_handed_to_the_engine_as_it_stands_and_lands_flat(make_panel, output_base, tmp_path, stubs,
                                                                          omni):
    panel, chosen = direct_panel(make_panel, tmp_path, "solo.txt", omnivoice_status=omni.status)
    select(panel, "OmniVoice - Female 1")
    params = run_attempt(panel)
    (call,) = omni.calls
    assert call["source"] == str(chosen[0]), "a TXT is handed over as it stands"
    assert call["voice_id"] == "omnivoice-female-1"
    assert landed(params) == ["solo-OmniVoice - Female 1.mp3"]
    assert stubs.conversion_jobs == [] and stubs.batch_items == []


def _panel_code() -> str:
    """The panel's executable source with every docstring removed, so prose may name what it retired."""
    import ast

    tree = panel_tree()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(ast.fix_missing_locations(tree))


def _panel_class(name: str) -> str:
    import ast

    return ast.unparse(next(n for n in panel_tree().body if isinstance(n, ast.ClassDef) and n.name == name))


def test_the_panel_imports_only_its_seams_from_the_local_engines():
    import ast

    names = {(node.module, alias.name) for node in ast.walk(panel_tree()) if isinstance(node, ast.ImportFrom)
             and any(engine in (node.module or "") for engine in ("omnivoice", "kokoro"))
             for alias in node.names}
    assert names == {("act.features.tts.engines.omnivoice.runtime", "voice_availability"), ("act.features.tts.engines.omnivoice.synth", "omnivoice_file_to_mp3"),
                     ("act.features.tts.engines.kokoro", "kokoro_file_to_mp3")}, names


def test_the_panel_asks_the_engine_and_reimplements_none_of_its_checks():
    """No hashing, manifest reading, reference paths or derivative naming in the GUI; no voice table of its own."""
    code = _panel_code()
    for forbidden in ("sha256", "hashlib", "manifest", "conditionals", "reference_clips_dir", "Chatterbox-Voice-Uploads",
                      "Cloned-Voice-Uploads", "protected_uploads_dir", "derivative_path"):
        assert forbidden not in code, forbidden
    for entry in (v for v in vr.VOICES if v.backend in ("kokoro", "omnivoice")):
        assert entry.voice_id not in code and entry.display_label not in code, entry.key


def test_one_backend_value_no_boolean_per_engine():
    code = _panel_code()
    for forbidden in ("is_kokoro", "is_omnivoice", "is_edge", "is_chatterbox"):
        assert forbidden not in code, forbidden


def test_no_second_queue_controller_publisher_or_planner_was_added():
    import ast

    # v0.9.0 P06-F: the panel's one file is five (panel, plan, preparation, worker, dispatch); the preparation's own record is
    # ``RunInputs`` and the hand-off itself (``_Preparation``, ``_PreparationMessage``) is the shared service's.
    classes = {n.name for n in panel_tree().body if isinstance(n, ast.ClassDef)}
    assert classes == {"PlannedOutput", "RunPublisher", "TtsPanel", "RunContext", "QueueWriter",
                       "RunInputs", "PreparedRun", "_AttemptNotStarted"}, classes
    preparation = ast.unparse(source_probe.module("act/features/tts/preparation.py"))
    assert "JobController" not in preparation and "RunPublisher" not in preparation
    body = ast.unparse(panel_tree())
    assert body.count("capture_run(") == 1
    assert "plan_multi_root" in body and body.count("def plan_destinations") == 1


def test_no_engine_has_a_cancellation_event_of_its_own_and_the_worker_never_rescans_a_folder():
    """The busy and retirement flags and a preparation's two are the panel's only Events; the run's controller is the
    one cancellation authority, and a frozen occurrence already carries its provenance."""
    import ast

    body = ast.unparse(panel_tree())
    assert body.count("threading.Event()") == 2  # the panel's busy flag and the publisher's retirement flag
    shared = next(n for n in source_probe.module("act/core/preparation.py").body
                  if isinstance(n, ast.ClassDef) and n.name == "Preparation")
    assert ast.unparse(shared).count("threading.Event()") == 2  # a preparation's two: its Cancel and its "painted"
    for forbidden in ("cancel_event", "_cancel_flag", "cancel_requested_event"):
        assert forbidden not in body, forbidden
    run_context = _panel_class("RunContext")
    assert "threading.Event" not in run_context and "controller.cancel_check" in run_context
    for forbidden in ("rglob", "iterdir", "walk", "scan_roots", "planning_groups"):
        assert forbidden not in run_context, forbidden


def test_a_local_engines_progress_reaches_the_ui_only_as_the_runs_current_item():
    """One progress model per run (completed source files): Kokoro is given no fine-grained callback, and OmniVoice's
    chunk progress only refreshes the current-item message through the run's publisher, never a second bar."""
    import ast

    def converter(name):
        return next(n for n in panel_tree().body if isinstance(n, ast.FunctionDef) and n.name == name)

    kokoro = converter("convert_with_kokoro")
    assert "progress = None" in ast.unparse(kokoro)
    assert not any(isinstance(n, ast.FunctionDef) and n.name == "progress" for n in ast.walk(kokoro))
    omnivoice = converter("convert_with_omnivoice")
    progress = next(n for n in ast.walk(omnivoice) if isinstance(n, ast.FunctionDef) and n.name == "progress")
    calls = {ast.unparse(c.func) for c in ast.walk(progress) if isinstance(c, ast.Call)}
    assert calls == {"publisher.current_item"}, calls
