"""macOS P4C: one platform capability policy decides which voice engines the app offers (plan §12.F, §19 P4C).

Owner decisions (2026-11-16): Q2=A and the P4A acceptance. macOS offered Edge 5 + Kokoro 9 + OmniVoice 6 = 20 voices,
with Chatterbox Turbo SKIPPED BY OWNER DECISION there. v0.9.0 removed the two engines that made the platforms differ:
Qwen3-TTS (P01-C) and Chatterbox Turbo (P01-D). Since P01-D both platforms offer the same three engines and 20 voices,
and every request still naming a removed engine (a stale selection, a frozen run, Retry Failed, a setup component, the
acquirer, the sample helper) is refused with words that say it was removed -- never substituted by the default or any
other voice (plan §7.5; the regression tests at the end of this file are table-driven over both removed engines).

The per-platform policy itself (``offered_engines``, the "not available on macOS" refusal and the default substitution of
a restored selection) is still in the code until P01-E simplifies it. With no real engine left that one platform lacks,
those branches are held on a hypothetical roster in which a Mac does not offer OmniVoice (fixture
``omnivoice_not_on_mac``: the policy's own table, patched; nothing else changes).

Every test names the platform it asks about -- ``shared.engine_policy``'s ``platform=`` argument, its
``current_platform`` seam, or ``sys.platform`` where the code under test reads it -- so the file runs the same on a Mac
and on Windows. Nothing here is Windows-native evidence: the Windows rows prove the shared logic only.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from shared import engine_policy  # noqa: E402
from shared import optional_setup_protocol as proto  # noqa: E402
from tts import epub2tts_gui as panel_module  # noqa: E402
from tts import voice_install  # noqa: E402
from tts import voice_registry as vr  # noqa: E402

from test_tts_importing import (  # noqa: E402,F401
    _Stubs,
    make_panel,
    output_base,
    panel_tree,
    sources,
    stubs,
    tk_root,
)
from test_tts_jobs import accept, direct_panel, finish, landed, run_attempt  # noqa: E402,F401
from tts_panel_support import OmniVoiceStub  # noqa: E402
from test_setup_log_follow import native_theme, run_as_toplevel, settle, setup_log  # noqa: E402,F401

REPO = Path(__file__).resolve().parents[2]
MAC, WINDOWS = "darwin", "win32"
OTHER_ENGINES = ("Chatterbox", "Qwen3", "Qwen")

#: The roster both platforms offer, pinned by identity and label (owner decision, 2026-11-16, for the Mac; Windows' since
#: v0.9.0 P01-D removed Chatterbox Turbo): registry order, nothing renamed.
ROSTER = [
    ("edge", "en-US-SteffanNeural", "Edge Male - Steffan (en-US)"),
    ("edge", "en-US-AndrewNeural", "Edge Male - Andrew (en-US)"),
    ("edge", "en-US-AriaNeural", "Edge Female - Aria (en-US)"),
    ("edge", "en-US-AvaNeural", "Edge Female - Ava (en-US)"),
    ("edge", "en-US-JennyNeural", "Edge Female - Jenny (en-US)"),
    ("kokoro", "af_heart", "Kokoro Female (Default) - Heart (en-US)"),
    ("kokoro", "af_bella", "Kokoro Female - Bella (en-US)"),
    ("kokoro", "am_michael", "Kokoro Male - Michael (en-US)"),
    ("kokoro", "am_fenrir", "Kokoro Male - Fenrir (en-US)"),
    ("kokoro", "am_puck", "Kokoro Male - Puck (en-US)"),
    ("kokoro", "am_onyx", "Kokoro Male - Onyx (en-US)"),
    ("kokoro", "bf_emma", "Kokoro Female - Emma (en-UK)"),
    ("kokoro", "bm_george", "Kokoro Male - George (en-UK)"),
    ("kokoro", "bm_daniel", "Kokoro Male - Daniel (en-UK)"),
    ("omnivoice", "omnivoice-female-1", "OmniVoice - Female 1"),
    ("omnivoice", "omnivoice-female-2", "OmniVoice - Female 2"),
    ("omnivoice", "omnivoice-male-1", "OmniVoice - Male 1"),
    ("omnivoice", "omnivoice-male-2", "OmniVoice - Male 2"),
    ("omnivoice", "omnivoice-male-3", "OmniVoice - Male 3"),
    ("omnivoice", "omnivoice-male-4", "OmniVoice - Male 4"),
]
HEADINGS = ["Microsoft Edge TTS — English (US)", "Kokoro Local AI — American English",
            "Kokoro Local AI — British English", "OmniVoice Local AI — Cloned Voices"]
OMNIVOICE_VOICES = [v for v in vr.VOICES if v.backend == "omnivoice"]
#: The removed voices (Qwen3-TTS, v0.9.0 P01-C; Chatterbox Turbo, P01-D), by their former identity and label.
RETIRED = sorted(vr.RETIRED_VOICES.items())
#: Each removed engine, its former setup components, and the start of its refusal.
RETIRED_ENGINES = {
    "qwen3": (("qwen3-base", "qwen3-customvoice"), "Qwen3-TTS voices are no longer part of this app (they were removed in v0.9.0)"),
    "chatterbox": (("chatterbox",), "Chatterbox Turbo voices are no longer part of this app (they were removed in v0.9.0)"),
}


@pytest.fixture
def on_platform(monkeypatch):
    """Answer the policy for *name*, whatever this computer is (the policy's own seam; nothing else changes)."""
    def use(name: str) -> None:
        monkeypatch.setattr(engine_policy, "current_platform", lambda: name)
    return use


@pytest.fixture
def omnivoice_not_on_mac(monkeypatch):
    """A hypothetical roster in which a Mac does not offer OmniVoice: the policy's own macOS table, patched. Since v0.9.0
    P01-D no real registered engine is offered on one platform only, so this is how the still-present per-platform
    branches are held until P01-E simplifies them (Chatterbox Turbo was their subject until it was removed)."""
    monkeypatch.setattr(engine_policy, "MACOS_ENGINES", ("edge", "kokoro"))
    return OMNIVOICE_VOICES


def mentions_another_engine(text: str) -> bool:
    return any(word in text for word in OTHER_ENGINES)


# =========================================================================== #
# The policy itself
# =========================================================================== #
def test_the_policy_knows_every_registered_engine_and_every_setup_component():
    assert engine_policy.ENGINES == vr.BACKENDS == ("edge", "kokoro", "omnivoice")
    assert set(engine_policy.COMPONENT_ENGINES) == set(proto.COMPONENTS)
    assert set(engine_policy.ENGINE_NAMES) == set(engine_policy.ENGINES)
    assert engine_policy.COMPONENT_ENGINES[proto.OMNIVOICE] == "omnivoice"
    assert proto.COMPONENTS == (proto.KOKORO, proto.OMNIVOICE)
    # v0.9.0 P01-C and P01-D: the removed engines' components are known only as retired, never as installable.
    assert engine_policy.RETIRED_COMPONENT_ENGINES == {"qwen3-customvoice": "qwen3", "qwen3-base": "qwen3",
                                                      "chatterbox": "chatterbox"}
    assert engine_policy.RETIRED_ENGINE_NAMES == {"qwen3": "Qwen3-TTS", "chatterbox": "Chatterbox Turbo"}
    assert not set(engine_policy.RETIRED_COMPONENT_ENGINES) & set(engine_policy.COMPONENT_ENGINES)
    assert not set(engine_policy.RETIRED_ENGINE_NAMES) & set(engine_policy.ENGINES)


def test_both_platforms_offer_edge_kokoro_and_omnivoice_and_nothing_else():
    for platform in (MAC, WINDOWS):
        assert engine_policy.offered_engines(platform) == ("edge", "kokoro", "omnivoice")
        assert engine_policy.offered_components(proto.COMPONENTS, platform) == (proto.KOKORO, proto.OMNIVOICE)
        for removed_or_unknown in ("chatterbox", "qwen3", "piper"):
            assert not engine_policy.is_offered(removed_or_unknown, platform)
        assert not engine_policy.component_offered("omnivoice-model", platform)  # a unit is not a component
        assert not engine_policy.component_offered("chatterbox", platform)


def test_the_platform_is_the_real_one_read_at_call_time(monkeypatch, omnivoice_not_on_mac):
    monkeypatch.setattr(sys, "platform", MAC)
    assert engine_policy.current_platform() == MAC and not engine_policy.is_offered("omnivoice")
    monkeypatch.setattr(sys, "platform", WINDOWS)
    assert engine_policy.current_platform() == WINDOWS and engine_policy.is_offered("omnivoice")


@pytest.mark.parametrize("platform, where", [(MAC, "macOS"), (WINDOWS, "Windows")])
def test_a_refusal_says_what_is_not_offered_that_nothing_happened_and_what_to_choose(platform, where):
    """An engine key the app does not know (no removed engine's: those are named as removed, at the end of this file)."""
    message = engine_policy.not_offered_message("piper", platform)
    assert message.startswith(f"The voice engine 'piper' is not available in this app on {where}")
    assert "nothing was started, installed or downloaded" in message
    assert message.endswith("Choose a Microsoft Edge TTS, Kokoro or OmniVoice voice instead.")
    with pytest.raises(engine_policy.EngineNotOffered) as caught:
        engine_policy.require_offered("piper", platform)
    assert caught.value.engine == "piper" and str(caught.value) == message
    for offered in engine_policy.ENGINES:
        engine_policy.require_offered(offered, platform)  # nothing registered is refused on either platform


def test_a_registered_engine_a_platform_does_not_offer_is_refused_by_name(omnivoice_not_on_mac):
    message = engine_policy.not_offered_message("omnivoice", MAC)
    assert message == ("OmniVoice voices are not available in this app on macOS, so nothing was started, installed or "
                       "downloaded. Choose a Microsoft Edge TTS or Kokoro voice instead.")
    with pytest.raises(engine_policy.EngineNotOffered):
        engine_policy.require_offered("omnivoice", MAC)
    engine_policy.require_offered("omnivoice", WINDOWS)


# =========================================================================== #
# The roster
# =========================================================================== #
@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_each_platform_offers_exactly_the_twenty_voices_in_registry_order(platform):
    offered = vr.offered_voices(platform)
    assert [(v.backend, v.voice_id, v.display_label) for v in offered] == ROSTER
    assert offered == vr.VOICES and len({v.key for v in offered}) == 20
    assert vr.offered_labels(platform) == [label for _b, _v, label in ROSTER] == vr.display_labels()
    assert [sum(v.backend == b for v in offered) for b in ("edge", "kokoro", "omnivoice")] == [5, 9, 6]


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_the_engine_headings_are_only_the_offered_engines(platform):
    headings = list(dict.fromkeys(v.group_label for v in vr.offered_voices(platform)))
    assert headings == HEADINGS
    assert not any(mentions_another_engine(h) for h in headings)


def test_the_default_voice_is_steffan_and_offered_on_both_platforms():
    assert vr.DEFAULT_VOICE_KEY == ("edge", "en-US-SteffanNeural")
    for platform in (MAC, WINDOWS):
        assert vr.offered_labels(platform)[0] == vr.default_voice_label() == "Edge Male - Steffan (en-US)"


def test_a_default_voice_a_mac_would_not_offer_is_refused(monkeypatch, omnivoice_not_on_mac):
    monkeypatch.setattr(vr, "DEFAULT_VOICE_KEY", ("omnivoice", "omnivoice-female-1"))
    assert vr.registry_problems(vr.VOICES) == [
        "the default voice omnivoice/omnivoice-female-1 is not offered on macOS; the default must be offered everywhere"]
    monkeypatch.setattr(vr, "DEFAULT_VOICE_KEY", ("edge", "en-US-SteffanNeural"))
    assert vr.registry_problems(vr.VOICES) == []


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_all_six_omnivoice_voices_are_offered_with_their_own_recordings(on_platform, platform):
    on_platform(platform)
    omni = [v for v in vr.offered_voices(platform) if v.backend == "omnivoice"]
    assert [v.voice_id for v in omni] == [f"omnivoice-{n}" for n in
                                          ("female-1", "female-2", "male-1", "male-2", "male-3", "male-4")]
    assert len(vr.REFERENCE_RECORDINGS) == 6 and len(vr.VOICE_REFERENCES) == 6
    for voice in omni:
        parts = vr.reference_recording_parts(*voice.key)
        assert parts[2] == "OmniVoice" and REPO.joinpath(*parts).is_file()
        assert voice_install.component_for(*voice.key) == proto.OMNIVOICE  # installable on both platforms


# =========================================================================== #
# First-run setup (the wizard)
# =========================================================================== #
def test_the_mac_first_run_offers_exactly_kokoro_and_omnivoice():
    from shared import bootstrap

    mac = bootstrap.optional_choices_for(MAC)
    assert [(c, label, default) for c, label, default, _note in mac] == [
        ("kokoro", "Kokoro voices", True), ("omnivoice", "OmniVoice — Six Cloned Voices", False)]
    assert mac[0][3] == bootstrap.WINDOWS_OPTIONAL_CHOICES[0][3], "Kokoro's choice is Windows' own, unchanged"
    assert mac[1][3] == bootstrap.OMNIVOICE_MAC_NOTE and "Apple Silicon" in mac[1][3] and "NON-COMMERCIAL" in mac[1][3]
    assert not any(mentions_another_engine(" ".join(row[1:2] + row[3:])) for row in mac)
    assert bootstrap.OPTIONAL_CHOICES == bootstrap.optional_choices_for(sys.platform)


def test_windows_first_run_offers_its_two_choices():
    from shared import bootstrap

    windows = bootstrap.optional_choices_for(WINDOWS)
    assert windows is bootstrap.WINDOWS_OPTIONAL_CHOICES
    assert [(c, label, d) for c, label, d, _n in windows] == [
        ("kokoro", "Kokoro voices", True), ("omnivoice", "OmniVoice — Six Cloned Voices", False)]
    assert "NVIDIA" in windows[1][3] and "NON-COMMERCIAL" in windows[1][3], "OmniVoice's Windows line, unchanged"
    assert not any(mentions_another_engine(" ".join(row[1:2] + row[3:])) for row in windows), (
        "v0.9.0 P01-C/P01-D: no Qwen3 or Chatterbox choice or note")


def _descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from _descendants(child)


@pytest.mark.parametrize("skip_kokoro_default", [False, True])
def test_the_mac_first_run_window_shows_two_choices_and_names_no_other_engine(
        monkeypatch, tk_root, setup_log, native_theme, skip_kokoro_default):
    from shared import bootstrap

    monkeypatch.setattr(bootstrap, "OPTIONAL_CHOICES", bootstrap.optional_choices_for(MAC))
    monkeypatch.setattr(bootstrap, "optional_estimates", lambda: {})
    monkeypatch.setattr(bootstrap, "run_setup", lambda *a, **k: pytest.fail("Cancel started setup"))
    seen: dict = {}

    def script(window):
        settle(window)
        widgets = list(_descendants(window))
        checks = [w for w in widgets if isinstance(w, tk.ttk.Checkbutton)]
        seen["labels"] = [c.cget("text") for c in checks]
        seen["values"] = [bool(window.getvar(c.cget("variable"))) for c in checks]
        seen["texts"] = [str(w.cget("text")) for w in widgets if isinstance(w, (tk.ttk.Label, tk.ttk.Checkbutton,
                                                                                  tk.ttk.Button))]
        window.destroy()

    run_as_toplevel(monkeypatch, tk_root, script)
    bootstrap.run_with_gui(skip_kokoro_default=skip_kokoro_default)
    assert seen["labels"] == ["Kokoro voices", "OmniVoice — Six Cloned Voices"]
    assert seen["values"] == [not skip_kokoro_default, False], "Kokoro's default and its skip are unchanged"
    assert not [t for t in seen["texts"] if mentions_another_engine(t)], "no word about an engine a Mac does not offer"


# =========================================================================== #
# Optional setup: plans, consent, acquisition and health
# =========================================================================== #
@pytest.fixture
def mac_world(world, monkeypatch):  # noqa: F811 - the optional-setup sandbox, as a Mac
    monkeypatch.setattr(sys, "platform", MAC)
    return world


from test_optional_tts_setup import as_json, component, sandbox, tiny_assets, world  # noqa: E402,F401


def test_a_mac_plan_names_no_removed_engine_and_keeps_the_mac_wording(mac_world):
    data = as_json([proto.KOKORO, proto.OMNIVOICE], health={proto.KOKORO: True})
    assert [c["id"] for c in data["components"]] == [proto.KOKORO, proto.OMNIVOICE]
    assert not any(u.startswith(("chatterbox", "qwen3")) for u in [u["id"] for u in data["units"]])
    assert "qwen3" not in data["hardware"], "v0.9.0 P01-C: no Qwen3 hardware line on any platform"
    assert not any(mentions_another_engine(line) for line in data["hardware"]["limits"])
    assert not mentions_another_engine(data["base_packages"]["note"])
    assert not any("Windows" in line for line in data["hardware"]["limits"]), "a Mac's own limits"


def test_a_windows_plan_keeps_windows_own_wording_though_the_engines_are_now_the_same(world):
    """v0.9.0 P01-D: the plan's wording asks the platform, not whether the engine lists differ (they no longer do).
    (No NVIDIA GPU found: OmniVoice is planned unsupported before anything of it is read, as the sandbox plans it.)"""
    data = as_json([proto.KOKORO, proto.OMNIVOICE], health={proto.KOKORO: True}, gpu=False)
    limits = data["hardware"]["limits"]
    if sys.platform == "win32":
        assert limits[0].startswith("Windows 10/11 x64 are qualification targets")
        assert "Kokoro needs the app's CPython 3.12, 64-bit (in its own environment)." in limits
        assert "No speed is promised: Kokoro also runs on the CPU, more slowly." in limits
    assert not any(mentions_another_engine(line) for line in limits)
    assert data["base_packages"]["note"].endswith("the Kokoro and OmniVoice engines have their own environments, "
                                                  "installed only when chosen.")


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_the_acquirer_refuses_a_removed_component_before_any_download(on_platform, platform):
    from tts import optional_setup_acquire as osa

    on_platform(platform)
    plan = {"acquire_units": ["chatterbox-model"], "units": [
        {"id": "chatterbox-model", "label": "Chatterbox Turbo model", "components": ["chatterbox"],
         "source": "x"}], "totals": {"disk": {"bytes": 1}, "temp": {"bytes": 0}}}
    acquirer = osa.RealAcquirer(opener=lambda *a, **k: pytest.fail("opened the network"),
                                runner=lambda *a, **k: pytest.fail("started a process"),
                                disk_free=lambda root: pytest.fail("asked about disk"))
    with pytest.raises(osa.AcquisitionRefused) as caught:
        acquirer.acquire(plan, consent=None, progress=lambda event: None, cancel_check=lambda: False)
    assert str(caught.value) == engine_policy.not_offered_message("chatterbox", platform)
    assert str(caught.value).startswith(RETIRED_ENGINES["chatterbox"][1])
    assert acquirer.openers == []


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_a_health_check_never_probes_a_removed_engine(on_platform, monkeypatch, platform):
    from shared import kokoro_env
    from tts import optional_setup_health as osh

    # v0.8.2 Phase 5C: Kokoro is probed only in an installed environment of its own.
    monkeypatch.setattr(kokoro_env, "assess", lambda root: kokoro_env.State(kokoro_env.READY, ""))
    asked = []
    monkeypatch.setattr(osh, "kokoro_health", lambda root, **k: (asked.append("kokoro"), (True, ""))[1])
    on_platform(platform)
    assert osh.local_health(REPO, [proto.KOKORO, "chatterbox", "qwen3-base"], cancel_check=lambda: False) == {
        proto.KOKORO: True}
    assert asked == ["kokoro"]


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_install_and_continue_never_offers_a_removed_voice(on_platform, platform):
    """v0.9.0 P01-C and P01-D: a removed voice names no component on any platform, so nothing is offered or installed."""
    on_platform(platform)
    assert {backend for (backend, _voice_id), _label in RETIRED} == {"qwen3", "chatterbox"}
    for (backend, voice_id), _label in RETIRED:
        assert voice_install.component_for(backend, voice_id) is None
        assert voice_install.installable(backend, voice_id, f"x {voice_install.NOT_INSTALLED} y") is None
    assert voice_install.component_for("kokoro", "af_heart") == proto.KOKORO


# =========================================================================== #
# The TTS panel: the list, a restored selection, Start, the worker and Retry
# =========================================================================== #
@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_the_dropdown_lists_exactly_the_twenty_voices(make_panel, on_platform, platform):
    on_platform(platform)
    panel = make_panel()
    values = [str(v) for v in panel.voice_combo.cget("values")]
    assert values == [label for _b, _v, label in ROSTER] == vr.display_labels()
    assert not any(mentions_another_engine(v) for v in values)
    assert panel.selected_voice_label.get() == "Edge Male - Steffan (en-US)"


@pytest.mark.parametrize("voice", [OMNIVOICE_VOICES[0], OMNIVOICE_VOICES[-1]], ids=lambda v: v.voice_id)
def test_a_restored_selection_naming_an_unoffered_engine_becomes_the_default_and_is_logged(
        make_panel, on_platform, omnivoice_not_on_mac, voice):
    on_platform(MAC)
    panel = make_panel()
    panel.selected_voice_label.set(voice.display_label)
    panel._on_voice_selected()
    assert panel.selected_voice_label.get() == vr.default_voice_label()
    assert panel.voice_var.get() == "en-US-SteffanNeural"
    assert panel.log.summary[-1] == (f'The voice "{voice.display_label}" is not available on macOS; the default voice, '
                                     'Edge Male - Steffan (en-US), is selected instead.')
    assert "Engine: Microsoft Edge TTS" in panel.backend_label_var.get()


def test_on_windows_the_same_selection_is_kept(make_panel, on_platform, omnivoice_not_on_mac):
    on_platform(WINDOWS)
    panel = make_panel(omnivoice_status=lambda voice_id: (True, ""))
    label = vr.label_for("omnivoice", "omnivoice-female-1")
    panel.selected_voice_label.set(label)
    panel._on_voice_selected()
    assert panel.selected_voice_label.get() == label and panel.voice_var.get() == "omnivoice-female-1"


@pytest.mark.parametrize("voice", [OMNIVOICE_VOICES[0], OMNIVOICE_VOICES[-1]], ids=lambda v: v.voice_id)
def test_start_refuses_an_unoffered_voice_before_anything_is_frozen_or_reserved(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, omnivoice_not_on_mac, voice):
    from tkinter import messagebox

    omni = OmniVoiceStub().install(monkeypatch)
    warned = []
    monkeypatch.setattr(messagebox, "showwarning", lambda title, message, **k: warned.append((title, message)))
    on_platform(MAC)
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status)
    panel.selected_voice_label.set(voice.display_label)  # as if restored or imported: no selection event
    assert accept(panel) == {}, "nothing was started"
    assert warned == [("Voice unavailable", engine_policy.not_offered_message(voice.backend, MAC))]
    assert omni.calls == [] and panel._snapshot is None
    assert stubs.conversion_jobs == [] and stubs.kokoro_calls == [], "never switched to another engine"
    assert not any(Path(output_base).rglob("*")), "no run folder was reserved"


def test_a_frozen_run_that_reaches_the_worker_is_refused_before_the_engine_is_called(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, omnivoice_not_on_mac):
    omni = OmniVoiceStub().install(monkeypatch)
    on_platform(WINDOWS)
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status)
    panel.selected_voice_label.set(vr.label_for("omnivoice", "omnivoice-female-1"))
    panel._on_voice_selected()
    captured = accept(panel)
    assert captured["params"]["backend"] == "omnivoice"
    on_platform(MAC)  # the run reaches dispatch on a platform that does not offer it
    params = finish(panel, captured)
    assert omni.calls == [] and landed(params) == []
    record = panel._result.failures.records[-1]
    assert not record.retryable and record.technical_detail == (
        "EngineNotOffered: " + engine_policy.not_offered_message("omnivoice", MAC))


def test_retry_of_an_unoffered_engine_is_refused_and_starts_nothing(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, omnivoice_not_on_mac):
    from tkinter import messagebox

    omni = OmniVoiceStub(failing="bad").install(monkeypatch)
    on_platform(WINDOWS)
    panel, _chosen = direct_panel(make_panel, tmp_path, "bad.txt", omnivoice_status=omni.status)
    panel.selected_voice_label.set(vr.label_for("omnivoice", "omnivoice-female-1"))
    panel._on_voice_selected()
    run_attempt(panel)
    assert panel._result.has_retryable and len(omni.calls) == 1
    warned = []
    monkeypatch.setattr(messagebox, "showwarning", lambda title, message, **k: warned.append((title, message)))
    on_platform(MAC)
    assert accept(panel, panel.retry_failed) == {}
    assert warned == [("Voice unavailable", engine_policy.not_offered_message("omnivoice", MAC))]
    assert len(omni.calls) == 1, "the engine was not called again"


# =========================================================================== #
# The sample helper and its command line
# =========================================================================== #
@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_samples_cover_the_twenty_voices_and_no_removed_one(on_platform, monkeypatch, capsys, platform):
    from tts import generate_voice_samples as gvs

    on_platform(platform)
    assert [v.key for v in gvs._select([])] == [(b, v) for b, v, _l in ROSTER]
    for removed in ("chatterbox", "chatterbox-female-1", "qwen3"):
        assert gvs._select([removed]) == [] and gvs._refused([removed]) == [], "no voice of a removed engine is left"
    for flag in ("--chatterbox-eval", "--chatterbox-candidates"):  # v0.9.0 P01-D: the evaluation modes are gone
        monkeypatch.setattr(sys, "argv", ["generate_voice_samples.py", flag])
        with pytest.raises(SystemExit) as caught:
            gvs.main()
        assert caught.value.code == 2
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["generate_voice_samples.py", "chatterbox"])
    monkeypatch.setattr(gvs, "_synthesize_for_voice", lambda *a, **k: pytest.fail("synthesised"))
    assert gvs.main() == 1, "a pattern naming only a removed engine names no voice"
    assert "No voice matched: chatterbox" in capsys.readouterr().out


def test_samples_refuse_an_engine_a_platform_does_not_offer(on_platform, omnivoice_not_on_mac):
    from tts import generate_voice_samples as gvs

    on_platform(MAC)
    assert [v.key for v in gvs._refused(["omnivoice"])] == [v.key for v in OMNIVOICE_VOICES]
    with pytest.raises(engine_policy.EngineNotOffered):
        gvs._synthesize_for_voice(OMNIVOICE_VOICES[0], "Hi.", Path("never.mp3"))
    on_platform(WINDOWS)
    assert len(gvs._select([])) == 20 and gvs._refused(["omnivoice"]) == []


# =========================================================================== #
# Wording: the launcher, maintenance and repair; settings carry no voice
# =========================================================================== #
def test_the_launcher_describes_only_the_offered_engines_and_keeps_all_six_tools():
    import launcher

    mac = launcher.tts_description(MAC)
    assert "Edge TTS" in mac and "Kokoro" in mac and "OmniVoice" in mac and not mentions_another_engine(mac)
    assert launcher.tts_description(WINDOWS) == mac == (  # v0.9.0 P01-D: Windows no longer names Chatterbox
        "Convert PDF / TXT into a narrated MP3 using Edge TTS or the local Kokoro and OmniVoice voices.")
    assert [tool.key for tool in launcher.TOOLS] == ["tts", "m4b_converter", "mp3_tool", "m4b_maker", "cover",
                                                     "m4b_metadata"], "the five other tools are unchanged"
    assert launcher.TOOLS[0].description == launcher.tts_description(sys.platform)


def test_maintenance_and_repair_wording_on_a_mac_names_no_unoffered_engine():
    from shared import maintenance, preferences_ui

    mac = maintenance.catalog_for(MAC)
    windows = maintenance.catalog_for(WINDOWS)
    assert [a.asset_id for a in mac] == [a.asset_id for a in windows] == list(maintenance.ASSET_IDS)
    for asset in mac:
        assert not mentions_another_engine(asset.consequence + asset.effect_line), asset.asset_id
    assert [(a.relative_target, a.requires_post_exit, a.removes_target_itself, a.requires_engine_lease)
            for a in mac] == [(a.relative_target, a.requires_post_exit, a.removes_target_itself,
                               a.requires_engine_lease) for a in windows], "only the words differ"
    assert "The separately installed voice engines are not part of this item" in windows[0].consequence
    for asset in windows:  # v0.9.0 P01-C/P01-D: the removed engines are named nowhere in Windows' catalog either
        assert not mentions_another_engine(asset.consequence + asset.effect_line), asset.asset_id
    assert maintenance.CATALOG == maintenance.catalog_for(sys.platform)
    assert not mentions_another_engine(preferences_ui.repair_confirm_text(MAC))
    assert "voice models and the installed voice engines are kept" in preferences_ui.repair_confirm_text(WINDOWS)
    assert not mentions_another_engine(preferences_ui.repair_confirm_text(WINDOWS))
    assert preferences_ui.REPAIR_CONFIRM_TEXT == preferences_ui.repair_confirm_text(sys.platform)


def test_no_setting_can_carry_a_voice_or_an_engine():
    from shared import config

    names = " ".join(str(key) for key in config.USER_STATE_SETTINGS).lower()
    assert not any(word in names for word in ("voice", "engine", "backend", "speaker"))


# =========================================================================== #
# The sample helper's command line: explicit voice patterns (P4C independent-review remediation)
# =========================================================================== #
def _named_by(patterns, voices=vr.VOICES) -> list:
    """The registered voices *patterns* name, by the helper's documented rule (a backend name, or a case-insensitive
    substring of the voice id or the label), worked out here independently of the code under test."""
    lowered = [p.lower() for p in patterns]
    return [v.key for v in voices
            if any(p == v.backend or p in v.voice_id.lower() or p in v.display_label.lower() for p in lowered)]


class _SampleCli:
    """``generate_voice_samples.main`` with every folder it may write in *tmp_path* and every synthesis recorded."""

    def __init__(self, gvs, tmp_path, capsys, monkeypatch) -> None:
        self.gvs, self.tmp_path, self._capsys, self._monkeypatch = gvs, tmp_path, capsys, monkeypatch
        self.calls: list[tuple[str, tuple]] = []

    def main(self, *argv: str) -> int:
        self._monkeypatch.setattr(sys, "argv", ["generate_voice_samples.py", *argv])
        return self.gvs.main()

    def voices(self) -> list:
        """Every voice that reached synthesis, once each, in the order it first did."""
        return list(dict.fromkeys(key for _route, key in self.calls))

    def written(self) -> list[str]:
        return sorted(str(p.relative_to(self.tmp_path)) for p in self.tmp_path.rglob("*"))

    def out(self) -> str:
        return self._capsys.readouterr().out


@pytest.fixture
def sample_cli(monkeypatch, tmp_path, capsys):
    """The three pattern-taking modes, with nothing real reached: the manual-listen, quality-suite and
    final-acceptance folders are made in *tmp_path* only when the code asks for them (as the real ones are), and the
    two synthesis routes -- ``_synthesize_for_voice`` and the production run -- are recorders that keep the policy's
    own guard in front of them. No engine, network, FFmpeg or Tk window is touched."""
    from tts import generate_voice_samples as gvs

    cli = _SampleCli(gvs, tmp_path, capsys, monkeypatch)

    def folder(name: str):
        def make() -> Path:
            path = tmp_path / name
            path.mkdir(parents=True, exist_ok=True)
            return path
        return make

    monkeypatch.setattr(gvs, "_out_dir", folder("manual-listen"))
    monkeypatch.setattr(gvs, "_quality_suite_dir", folder("quality-suite"))
    monkeypatch.setattr(gvs, "_final_acceptance_dir", folder("final-acceptance"))
    monkeypatch.setattr(gvs, "_git_commit_sha", lambda: "test")
    monkeypatch.setattr(gvs.ffmpeg_utils, "configure_pydub", lambda: None)
    monkeypatch.setattr(gvs, "_capture_edge_path_evidence", lambda *a, **k: [])
    monkeypatch.setattr(gvs, "_measure_audio", lambda path: {"duration_s": 1.0})
    monkeypatch.setattr(gvs, "protected_reference_state", lambda: {})
    monkeypatch.setattr(gvs, "measure_final_artifact", lambda path: {"decoded_s": 1.0})
    monkeypatch.setattr(gvs, "judge_final_artifact", lambda measured, chars: ([], {}))

    def synthesize(v, text, dest, log=print, **kwargs):
        engine_policy.require_offered(v.backend)  # the real dispatch's guard, kept in front of the recorder
        cli.calls.append(("sample", v.key))
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"mp3")

    def production(v, sources, log, timeout_s):
        engine_policy.require_offered(v.backend)  # Start's guard, as the real panel applies it
        cli.calls.append(("production", v.key))
        published = {}
        for source in sources:
            out = tmp_path / "final-acceptance" / "outputs" / f"{v.voice_id}-{Path(source).stem}.mp3"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"mp3")
            published[str(source)] = str(out)
        return {"state": "succeeded", "wall_s": 1.0, "frozen_backend": v.backend, "frozen_voice_id": v.voice_id,
                "settings": {}, "destinations": published, "transcript": []}

    monkeypatch.setattr(gvs, "_synthesize_for_voice", synthesize)
    monkeypatch.setattr(gvs, "_run_voice_through_production", production)
    return cli


def _cli_id(argv) -> str:
    """A test id with no space in it: ``--quality-suite+Female_1``; ``no-pattern`` for none."""
    return "+".join(a.replace(" ", "_") for a in argv) or "no-pattern"


#: What a report or a sample run prints only when it claims something was made.
SUCCESS_WORDS = ("generated OK", "mechanically clean", "Done:", "Filtered to", "Manifest:")

#: Explicit Mac requests naming voices a Mac does not offer, alone or beside offered ones, in each pattern-taking mode,
#: on the hypothetical roster of ``omnivoice_not_on_mac`` (Chatterbox voices were the subject until v0.9.0 P01-D removed
#: them; a pattern naming a removed voice names nothing, below). "Female 1" names OmniVoice - Female 1 only.
MAC_REFUSED_REQUESTS = [
    ("--quality-suite", "omnivoice"),
    ("--quality-suite", "omnivoice-female-1"),
    ("--final-acceptance", "omnivoice"),
    ("--final-acceptance", "omnivoice-male-2"),
    ("omnivoice",),
    ("omnivoice-female-2",),
    ("--quality-suite", "omnivoice", "kokoro"),
    ("--final-acceptance", "Steffan", "omnivoice-male-1"),
    ("omnivoice", "Steffan"),
    ("Steffan", "omnivoice-female-1"),
    ("Female 1",),
    ("--quality-suite", "Female 1"),
]


@pytest.mark.parametrize("argv", MAC_REFUSED_REQUESTS, ids=_cli_id)
def test_a_mac_request_naming_an_unoffered_voice_fails_before_anything_runs_or_is_written(
        sample_cli, on_platform, omnivoice_not_on_mac, argv):
    """The independent review's finding: such a request selected nothing (or only its offered part) and reported
    success -- "0/0 OK", exit 0 -- or wrote a manifest. Now it is refused whole, with every refused voice named."""
    on_platform(MAC)
    patterns = [a for a in argv if not a.startswith("--")]

    status = sample_cli.main(*argv)

    out = sample_cli.out()
    assert status == 2, out
    assert sample_cli.calls == [], "nothing was synthesised, not even the offered part of a mixed request"
    assert sample_cli.written() == [], "no folder, manifest, input or output was written"
    refused = [v for v in OMNIVOICE_VOICES if v.key in _named_by(patterns)]
    assert refused
    for v in refused:
        assert f"NOT OFFERED {v.display_label}: {engine_policy.not_offered_message(v.backend, MAC)}" in out
    assert "Nothing was synthesised or written" in out
    assert not any(word in out for word in SUCCESS_WORDS), out


#: Mac requests for offered voices only, and each mode's no-pattern default (every offered voice).
MAC_OFFERED_REQUESTS = [
    ("--quality-suite", "kokoro"),
    ("--quality-suite", "omnivoice-female-1", "Steffan"),
    ("--final-acceptance", "omnivoice-male-1"),
    ("--final-acceptance", "edge"),
    ("omnivoice", "kokoro"),
    ("OmniVoice - Female 1",),
    ("--quality-suite",),
    ("--final-acceptance",),
    (),
]


@pytest.mark.parametrize("argv", MAC_OFFERED_REQUESTS, ids=_cli_id)
def test_a_mac_request_for_offered_voices_runs_exactly_them(sample_cli, on_platform, argv):
    on_platform(MAC)
    patterns = [a for a in argv if not a.startswith("--")]
    mac_voices = [v for v in vr.VOICES if v.backend in engine_policy.MACOS_ENGINES]

    assert sample_cli.main(*argv) == 0

    expected = _named_by(patterns, mac_voices) if patterns else [v.key for v in mac_voices]
    assert sample_cli.voices() == expected
    assert "NOT OFFERED" not in sample_cli.out()


#: The same kind of requests on Windows, where every engine is offered: each runs every voice it names, as released.
WINDOWS_REQUESTS = [
    ("--quality-suite", "omnivoice"),
    ("--final-acceptance", "omnivoice"),
    ("--final-acceptance", "kokoro"),
    ("--quality-suite", "omnivoice", "kokoro"),
    ("--final-acceptance", "edge", "omnivoice"),
    ("omnivoice", "Steffan"),
    ("Female 1",),
    ("--quality-suite",),
    (),
]


@pytest.mark.parametrize("argv", WINDOWS_REQUESTS, ids=_cli_id)
def test_on_windows_the_same_requests_run_every_voice_they_name(sample_cli, on_platform, argv):
    on_platform(WINDOWS)
    patterns = [a for a in argv if not a.startswith("--")]

    assert sample_cli.main(*argv) == 0

    assert sample_cli.voices() == (_named_by(patterns) if patterns else [v.key for v in vr.VOICES])
    assert "NOT OFFERED" not in sample_cli.out()


@pytest.mark.parametrize("pattern", ["no-such-voice", "qwen3", "qwen3-female-1", "chatterbox", "chatterbox-female-1"])
@pytest.mark.parametrize("platform", [MAC, WINDOWS])
@pytest.mark.parametrize("mode", ["--quality-suite", "--final-acceptance", None])
def test_a_pattern_that_names_no_voice_fails_and_writes_nothing(sample_cli, on_platform, platform, mode, pattern):
    """An empty selection is never a successful run, on either platform: the quality suite and final acceptance used
    to report "0/0" with exit 0 and rewrite their manifest; ordinary samples already failed, as they still do.
    (v0.9.0 P01-C and P01-D: a pattern naming a removed Qwen3 or Chatterbox voice names no voice either.)"""
    on_platform(platform)

    status = sample_cli.main(*([mode] if mode else []), pattern)

    out = sample_cli.out()
    assert status == 1, out
    assert sample_cli.calls == [] and sample_cli.written() == []
    assert f"No voice matched: {pattern}" in out
    assert not any(word in out for word in SUCCESS_WORDS), out


def test_the_runners_themselves_refuse_an_unoffered_or_empty_selection_and_write_nothing(
        sample_cli, on_platform, omnivoice_not_on_mac):
    """The same check guards the two runners for any other caller: nothing runs, no manifest is (re)written."""
    gvs = sample_cli.gvs
    on_platform(MAC)
    quiet = []
    assert gvs.run_quality_suite(["omnivoice", "kokoro"], log=quiet.append) == []
    assert gvs.run_quality_suite(["no-such-voice"], log=quiet.append) == []
    assert gvs.run_final_acceptance(["omnivoice-female-1"], log=quiet.append) == ([], [])
    assert gvs.run_final_acceptance(["qwen3"], log=quiet.append) == ([], [])
    assert gvs.run_final_acceptance(["chatterbox-female-1"], log=quiet.append) == ([], [])
    assert gvs.run_final_acceptance(["no-such-voice"], log=quiet.append) == ([], [])
    assert sample_cli.calls == [] and sample_cli.written() == []


def test_an_empty_quality_or_acceptance_report_is_never_a_success(sample_cli):
    gvs = sample_cli.gvs
    lines: list[str] = []
    assert gvs._report_quality_suite([], sample_cli.tmp_path / "quality-suite", log=lines.append) == 1
    assert gvs._report_final_acceptance([], [], log=lines.append) == 1
    assert not any(word in line for line in lines for word in SUCCESS_WORDS), lines
    assert sample_cli.written() == []


# =========================================================================== #
# Wording: an incompatible environment Python, and the engine locks (P4C independent-review remediation)
# =========================================================================== #
def test_an_environment_on_an_incompatible_python_names_only_kokoro(on_platform, monkeypatch, tmp_path):
    """Reachable where an existing ``.venv`` was built on another Python (one from before the app's own Python). Since
    v0.9.0 P01-D Windows names only Kokoro too (it named Kokoro and Chatterbox until then)."""
    from shared import bootstrap

    python = tmp_path / "python3"
    python.write_text("")
    monkeypatch.setattr(bootstrap, "venv_python", lambda: python)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda _py: {"version": (3, 13), "ssl": True, "tk": True})
    monkeypatch.setattr(bootstrap.venv_integrity, "foreign_base_python", lambda *a, **k: None)
    monkeypatch.setattr(bootstrap, "venv_creation_cut_short", lambda *a, **k: False)
    # v0.8.2 Phase 4: an environment pip built is rebuilt before its version is weighed ("legacy-environment"), so the
    # wording is reached by one uv built on the copy's own managed home that nevertheless reports another version.
    monkeypatch.setattr(bootstrap.uv_runner, "built_by_uv", lambda *a, **k: True)
    monkeypatch.setattr(bootstrap.uv_runner, "home_problem", lambda *a, **k: "")

    on_platform(MAC)
    mac = bootstrap.assess_venv_health(compatible_base_available=True)
    on_platform(WINDOWS)
    windows = bootstrap.assess_venv_health(compatible_base_available=True)

    assert mac.reason == windows.reason == "incompatible-python" and mac.state == windows.state
    assert mac.detail == windows.detail == ("The environment runs Python 3.13, which cannot install the local Kokoro "
                                            "voices. A compatible Python is available, so it can be rebuilt.")


class _Lines:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    def __call__(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@pytest.fixture
def lease_copy(tmp_path, monkeypatch):
    """A disposable copy of the app's folder for the engine lease; the repair's ``.venv`` is pointed inside it."""
    from shared import bootstrap

    root = tmp_path / "copy"
    (root / "files" / "runtime-data").mkdir(parents=True)
    monkeypatch.setattr(bootstrap, "VENV_DIR", root / ".venv")
    return root


def _uncheckable_lock(monkeypatch, folder: str, name: str) -> None:
    """*name* in ``files/runtime-data/<folder>`` cannot be opened. Everything else is the real lock code."""
    from shared import engine_lease

    real = engine_lease.FileLock.acquire

    def acquire(self):
        if self.path.parent.name == folder and self.path.name == name:
            raise PermissionError(13, "Permission denied")
        return real(self)

    monkeypatch.setattr(engine_lease.FileLock, "acquire", acquire)


#: (lock folder, lock, the lease's own refusal, the repair log's words, the cleanup log's words). ``setup.lock`` in
#: ``files/runtime-data/qwen3`` is the install lock every voice of a copy shares (the folder name is historical; v0.9.0
#: P01-C took the Qwen3 engine's own locks out of the lease, so this was ported from Qwen3's uncheckable
#: ``inference.lock`` to the common lock, and OmniVoice's own lock is checked the same way).
UNCHECKABLE = [
    ("qwen3", "setup.lock", "SHARED_UNAVAILABLE_MESSAGE", "Voices of this copy are being installed or repaired",
     "voices of this copy are being installed or repaired"),
    ("omnivoice", "inference.lock", "OMNIVOICE_UNAVAILABLE_MESSAGE",
     "The OmniVoice voice engine of this copy is in use", "the OmniVoice voices of this copy are in use or uncheckable"),
]


@pytest.mark.parametrize("folder, lock, unavailable, repair_words, cleanup_words", UNCHECKABLE,
                         ids=[row[0] for row in UNCHECKABLE])
def test_a_repair_or_cleanup_that_cannot_check_the_locks_names_no_unoffered_or_removed_engine(
        on_platform, monkeypatch, lease_copy, folder, lock, unavailable, repair_words, cleanup_words):
    from shared import bootstrap, cleanup_worker, engine_lease, maintenance

    _uncheckable_lock(monkeypatch, folder, lock)
    results = {}
    for platform in (MAC, WINDOWS):
        on_platform(platform)
        with pytest.raises(engine_lease.Refused) as caught:
            engine_lease.EnvironmentLease(lease_copy).take()
        repair_log, cleanup_log = _Lines(), _Lines()
        repair = bootstrap._take_engine_lease(repair_log, "Not repaired.")
        cleanup = cleanup_worker.hold_engine_still(lease_copy, cleanup_log)
        results[platform] = (str(caught.value), repair, repair_log.text, cleanup, cleanup_log.text)

    assert results[MAC] == results[WINDOWS], "v0.9.0 P01-C: every platform has the same words"
    lease, repair, repair_log, cleanup, cleanup_log = results[MAC]
    assert repair[0] is None and cleanup[0] is None, "refused, holding nothing, on both platforms"
    for text in (lease, repair[1], repair_log, cleanup[1], cleanup_log):
        assert "Qwen" not in text and "Chatterbox" not in text, text
    assert lease == getattr(engine_lease, unavailable).format(detail=f"{lock}: Permission denied")
    assert repair[1] == f"Not repaired. {lease}"
    assert "Nothing was changed" in repair[1] and "Permission denied" in repair[1]
    assert repair_words in repair_log
    assert cleanup[1] == maintenance.engine_uncheckable_problem(MAC) == maintenance.engine_uncheckable_problem(
        WINDOWS) == ("The cleanup helper could not check whether the OmniVoice voices are in use, so this item was "
                     "left alone. Nothing in it was removed.")
    assert cleanup_words in cleanup_log


def test_a_repair_names_only_omnivoice_when_the_locks_cannot_be_made_or_are_held_still(
        on_platform, monkeypatch, lease_copy):
    from shared import bootstrap, cleanup_worker, engine_lease

    def unmakeable(self):
        raise PermissionError(13, "Permission denied")

    texts = {}
    for platform in (MAC, WINDOWS):
        on_platform(platform)
        monkeypatch.setattr(engine_lease.EnvironmentLease, "take", unmakeable)
        refused_log = _Lines()
        refused = bootstrap._take_engine_lease(refused_log, "Not repaired.")
        cleanup = cleanup_worker.hold_engine_still(lease_copy, _Lines())
        monkeypatch.setattr(engine_lease.EnvironmentLease, "take", lambda self: None)
        held_log = _Lines()
        held = bootstrap._take_engine_lease(held_log, "Not repaired.")
        assert refused[0] is None and cleanup[0] is None and held[1] is None
        texts[platform] = (refused[1], cleanup[1], held_log.text)

    assert texts[MAC] == texts[WINDOWS], "v0.9.0 P01-C: Windows no longer names the removed Qwen3 engine"
    refused, cleanup, held = texts[MAC]
    assert refused == ("Not repaired. The app could not check whether the OmniVoice voices are in use "
                       "(Permission denied), so the environment was left exactly as it was. Nothing was changed.")
    assert cleanup == ("The cleanup helper could not check whether the OmniVoice voices are in use, so this item "
                       "was left alone. Nothing in it was removed.")
    assert held == ("  The OmniVoice voice engine is not in use or being installed; it is held still until this is "
                    "finished.")


def test_a_kokoro_install_refused_by_another_install_names_no_engine(on_platform, monkeypatch, tmp_path):
    """Kokoro's and spaCy's installs run under ``setup_support.InstallLock`` (its ``setup.lock`` is the one every
    install and repair of a copy shares), so its two "already being installed" refusals are reachable on every
    platform; since v0.9.0 P01-C (the Qwen3 engine, whose words Windows used, is gone) they are the same everywhere."""
    from tts import runtime_support
    from tts import setup_support

    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    texts = {}
    for platform in (MAC, WINDOWS):
        on_platform(platform)
        other = runtime_support.FileLock(runtime_support.setup_lock_path())  # another install or a repair of this copy holds setup.lock
        assert other.acquire()
        try:
            with pytest.raises(setup_support.SetupError) as by_another:
                setup_support.InstallLock().acquire()
        finally:
            other.release()
        assert setup_support._PROCESS_LOCK.acquire(blocking=False)  # an install already running in this process
        try:
            with pytest.raises(setup_support.SetupError) as in_process:
                setup_support.InstallLock().acquire()
        finally:
            setup_support._PROCESS_LOCK.release()
        texts[platform] = (str(by_another.value), str(in_process.value))

    assert texts[MAC] == texts[WINDOWS] == (
        "Voices of this copy of the app are already being installed or repaired, or the app's own environment is "
        "being repaired. Wait for that to finish.",
        "Voices of this copy of the app are already being installed or repaired. Wait for that to finish.")


# =========================================================================== #
# v0.9.0 P01-C and P01-D: the removed Qwen3-TTS and Chatterbox Turbo voices (plan §7.5). Refused, named as removed, never
# substituted. Table-driven: RETIRED is voice_registry.RETIRED_VOICES (14), RETIRED_ENGINES both engines.
# =========================================================================== #
RETIRED_LABELS = [label for _key, label in RETIRED]
#: One removed voice of each removed engine, as a frozen run of an earlier version would name it.
REMOVED_RUNS = [("qwen3", "qwen3-female-1"), ("chatterbox", "chatterbox-female-1")]


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
@pytest.mark.parametrize("engine", sorted(RETIRED_ENGINES))
def test_the_removed_engine_is_offered_nowhere_and_its_refusal_says_it_was_removed(platform, engine):
    components, start = RETIRED_ENGINES[engine]
    assert engine_policy.is_retired(engine) and not engine_policy.is_retired("omnivoice")
    assert not engine_policy.is_offered(engine, platform) and engine not in engine_policy.offered_engines(platform)
    message = engine_policy.not_offered_message(engine, platform)
    assert message.startswith(start)
    assert "nothing was started, installed or downloaded" in message
    assert message.endswith(f"Choose a {engine_policy.offered_engine_list_text(platform)} voice instead.")
    with pytest.raises(engine_policy.EngineNotOffered) as caught:
        engine_policy.require_offered(engine, platform)
    assert caught.value.engine == engine and str(caught.value) == message
    for retired_component in components:
        assert not engine_policy.component_offered(retired_component, platform)
        with pytest.raises(engine_policy.EngineNotOffered) as caught:
            engine_policy.require_component_offered(retired_component, platform)
        assert caught.value.engine == engine and str(caught.value) == message


def test_the_retired_engine_table_covers_every_removed_voice_and_component():
    assert sorted(RETIRED_ENGINES) == sorted(engine_policy.RETIRED_ENGINE_NAMES)
    assert {backend for (backend, _voice_id), _label in RETIRED} == set(RETIRED_ENGINES)
    assert len(RETIRED) == 14
    assert {c for components, _start in RETIRED_ENGINES.values() for c in components} == set(
        engine_policy.RETIRED_COMPONENT_ENGINES)


@pytest.mark.parametrize("engine", sorted(RETIRED_ENGINES))
def test_a_setup_request_naming_a_removed_component_is_refused_as_removed(world, engine):
    from tts import optional_setup as osu

    for retired_component in RETIRED_ENGINES[engine][0]:
        for request in (lambda: proto.canonical_selection([proto.KOKORO, retired_component]),
                        lambda: osu.estimate([proto.KOKORO, retired_component]),
                        lambda: osu.plan([retired_component])):
            with pytest.raises(proto.ProtocolError) as caught:
                request()
            assert caught.value.code == proto.UNKNOWN_COMPONENT
            assert engine_policy.not_offered_message(engine) in str(caught.value)
    with pytest.raises(proto.ProtocolError) as caught:
        proto.canonical_selection(["piper"])
    assert caught.value.code == proto.UNKNOWN_COMPONENT and "is not an optional component" in str(caught.value)


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
def test_a_new_session_still_starts_on_steffan(make_panel, on_platform, platform):
    on_platform(platform)
    panel = make_panel()
    assert vr.DEFAULT_VOICE_KEY == ("edge", "en-US-SteffanNeural")
    assert panel.selected_voice_label.get() == vr.default_voice_label() == "Edge Male - Steffan (en-US)"
    assert panel.voice_var.get() == "en-US-SteffanNeural"
    assert not any(label in [str(v) for v in panel.voice_combo.cget("values")] for label in RETIRED_LABELS)


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
@pytest.mark.parametrize("label", RETIRED_LABELS)
def test_selecting_a_removed_voice_substitutes_nothing(make_panel, on_platform, platform, label):
    on_platform(platform)
    panel = make_panel()
    voice_before, engine_before = panel.voice_var.get(), panel.backend_label_var.get()
    logged_before = list(panel.log.summary)
    panel.selected_voice_label.set(label)
    panel._on_voice_selected()
    assert panel.selected_voice_label.get() == label, "never switched to the default or any other voice"
    assert panel.voice_var.get() == voice_before and panel.backend_label_var.get() == engine_before
    assert list(panel.log.summary) == logged_before, "no 'selected instead' substitution was made or logged"


@pytest.mark.parametrize("platform", [MAC, WINDOWS])
@pytest.mark.parametrize("label", RETIRED_LABELS)
def test_start_with_a_removed_voice_is_refused_naming_it_and_nothing_runs(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, platform, label):
    from tkinter import messagebox

    omni = OmniVoiceStub().install(monkeypatch)
    warned = []
    monkeypatch.setattr(messagebox, "showwarning", lambda title, message, **k: warned.append((title, message)))
    monkeypatch.setattr(panel_module.output_paths, "reserve_run_directory",
                        lambda *a, **k: pytest.fail("a refused run reserved a directory"))
    on_platform(platform)
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status,
                                  installable=lambda *a: pytest.fail("an install was offered for a removed voice"))
    panel.selected_voice_label.set(label)  # as if restored or typed: the removed voice's own label
    panel._on_voice_selected()
    assert accept(panel) == {}, "nothing was started"
    message = vr.unavailable_voice_message(label)
    assert warned == [("Voice not recognised", message)]
    assert f'"{label}"' in message and "removed in v0.9.0" in message
    assert panel._snapshot is None, "no snapshot was frozen"
    assert not any(Path(output_base).rglob("*")), "no run folder was reserved"
    assert omni.calls == [] and stubs.conversion_jobs == [] and stubs.kokoro_calls == []
    assert panel.selected_voice_label.get() == label, "the selection was not switched to the default or any voice"


def _as_a_removed_engines_run(snapshot, backend: str, voice_id: str) -> None:
    """Make *snapshot* the frozen run of a removed voice (as a result settled by an earlier version would be). Only the
    frozen backend and voice id change; everything else is the real run's."""
    from shared import job_control

    options = dict(snapshot.tool_options)
    options.update(backend=backend, voice_id=voice_id)
    object.__setattr__(snapshot, "tool_options", job_control.freeze_options(options))


@pytest.mark.parametrize("backend, voice_id", REMOVED_RUNS)
def test_retry_failed_of_a_removed_engines_run_is_refused_as_removed_and_starts_nothing(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, backend, voice_id):
    from tkinter import messagebox

    omni = OmniVoiceStub(failing="bad").install(monkeypatch)
    on_platform(WINDOWS)
    panel, _chosen = direct_panel(make_panel, tmp_path, "bad.txt", omnivoice_status=omni.status)
    panel.selected_voice_label.set("OmniVoice - Female 1")
    panel._on_voice_selected()
    run_attempt(panel)
    assert panel._result.has_retryable and len(omni.calls) == 1
    _as_a_removed_engines_run(panel._result.snapshot, backend, voice_id)
    warned = []
    monkeypatch.setattr(messagebox, "showwarning", lambda title, message, **k: warned.append((title, message)))
    assert accept(panel, panel.retry_failed) == {}
    assert warned == [("Voice unavailable", engine_policy.not_offered_message(backend))]
    assert warned[0][1].startswith(RETIRED_ENGINES[backend][1])
    assert len(omni.calls) == 1 and stubs.conversion_jobs == [], "no engine was called again, Edge included"


def _frozen_omnivoice_run(make_panel, tmp_path, monkeypatch, backend: str, voice_id: str):
    omni = OmniVoiceStub().install(monkeypatch)
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", omnivoice_status=omni.status)
    panel.selected_voice_label.set("OmniVoice - Male 1")
    panel._on_voice_selected()
    captured = accept(panel)
    assert captured["params"]["backend"] == "omnivoice"
    captured["params"].update(backend=backend, voice_id=voice_id)  # a frozen run of a removed voice
    return panel, captured, omni


@pytest.mark.parametrize("backend, voice_id", REMOVED_RUNS)
def test_a_removed_engines_frozen_run_is_a_job_failure_before_any_item_converts(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, backend, voice_id):
    on_platform(WINDOWS)
    panel, captured, omni = _frozen_omnivoice_run(make_panel, tmp_path, monkeypatch, backend, voice_id)
    params = finish(panel, captured)
    assert omni.calls == [] and stubs.conversion_jobs == [] and stubs.kokoro_calls == [], "no Edge fall-through"
    assert landed(params) == []
    record = panel._result.failures.records[-1]
    assert not record.retryable
    assert record.technical_detail == "EngineNotOffered: " + engine_policy.not_offered_message(backend)


@pytest.mark.parametrize("backend, voice_id", REMOVED_RUNS)
def test_the_worker_dispatch_refuses_a_backend_that_is_not_registered_rather_than_taking_the_edge_route(
        make_panel, output_base, tmp_path, stubs, on_platform, monkeypatch, backend, voice_id):
    """Behind ``_RunContext.execute``'s own refusal: with that check disarmed, the per-item dispatch still raises
    ``EngineNotOffered`` for the removed backend and never reaches an Edge (or any other) engine."""
    on_platform(WINDOWS)
    panel, captured, omni = _frozen_omnivoice_run(make_panel, tmp_path, monkeypatch, backend, voice_id)
    monkeypatch.setattr(engine_policy, "require_offered", lambda *a, **k: None)
    params = finish(panel, captured)
    assert omni.calls == [] and stubs.conversion_jobs == [] and stubs.kokoro_calls == [], "no Edge fall-through"
    assert landed(params) == []
    details = [r.technical_detail for r in panel._result.failures.records]
    assert details and all(d == "EngineNotOffered: " + engine_policy.not_offered_message(backend) for d in details)
