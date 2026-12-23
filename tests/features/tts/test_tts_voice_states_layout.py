"""Optional-voice notices at the supported sizes -- v0.7.2 Phase 5, ACT72-007.

With a Kokoro voice selected and its model files absent, the panel stacked two
messages: the "not installed, choose Install & Continue" status line under an
older notice still promising that "the first Kokoro run may download ~300 MB"
-- untrue since v0.7.0, when model files stopped being downloaded on first use.
At the 920x600 Windows minimum the two together pushed Start out of the window
(reproduced at ``fa9d3c3`` by the absent-Kokoro cases below; it passed on a
machine with Kokoro installed only because the status line never appeared).

Every state here is set explicitly through the panel's own seams -- installed
and absent, for Kokoro and OmniVoice -- so the result never depends on
what this machine happens to have installed. These fake only asset *health*:
nothing here loads an engine, synthesises audio or qualifies one, and nothing
is downloaded. The window is the real launcher shell at real sizes.

v0.9.0 P01-C removed the Qwen3 voices, and with them their hardware and speed
disclosure, its compact presentation at the 920x600 minimum (ACT72-058) and its
Install / repair and details buttons. The tests that were only about that
disclosure went with it; the general invariants they also checked (the split
arrangement at the minimum, the queue and log floors, Start and Cancel and every
voice message inside the window, resizing and the appearance toggle, a voice
becoming installed or missing) are kept below, now measured with the retained
voice state whose Voice & Audio section is the tallest.

v0.9.0 P01-D removed the Chatterbox Turbo voices and their seam. Their one state
here, a cloned voice whose model is absent (a status line and no notice), is the
shape every OmniVoice state below already has, so each retained state is still
checked at both sizes; the voice-change sequence now leaves an absent OmniVoice
voice for an installed Kokoro one where it left the absent Chatterbox voice.
"""

from __future__ import annotations

import pytest

#: Every voice state here is offered on every platform (one engine policy since v0.9.0 P01-E; until then this suite ran
#: on a Mac through the policy's Windows seam, for Chatterbox Turbo). A run on a Mac is never Windows-native evidence.

from act.ui import theme as ui_theme
from act.core.jobs import JobAction
from act.features.tts import panel as panel_module
from act.features.tts.engines.omnivoice import runtime as ov

from test_tts_appearance import (  # noqa: F401 - fixtures are used by name
    KOKORO,
    MINIMUM,
    _assert_on_screen,
    _fresh_shell,
    _inside,
    _required_controls,
    _settled,
    _tear_down_shell,
    fake_settings,
    output_base,
    tk_root,
)

OMNIVOICE = "OmniVoice - Female 1"
KOKORO_ABSENT = ("The Kokoro voices are not installed on this computer yet. Choose Install & Continue to review the "
                 "download and install them; Edge voices work meanwhile.")
KOKORO_SPACY_ABSENT = ("Kokoro's English pronunciation model is not installed yet. Choose Install & Continue to "
                       "review the download and install it.")
STATES = {
    "kokoro-installed": (KOKORO, (True, "")),
    "kokoro-absent": (KOKORO, (False, KOKORO_ABSENT)),
    "kokoro-pronunciation-absent": (KOKORO, (False, KOKORO_SPACY_ABSENT)),
    "omnivoice-installed": (OMNIVOICE, (True, "ok")),
    "omnivoice-absent": (OMNIVOICE, (False, ov.NOT_INSTALLED_MESSAGE)),
    "omnivoice-no-gpu": (OMNIVOICE, (False, ov.NO_GPU_MESSAGE)),
    "omnivoice-unchecked": (OMNIVOICE, (False, ov.UNCHECKED_MESSAGE)),
    # v0.9.0 P01-E: the longest messages a current install can show (the layout finding of P01-C concerned only the two
    # historical-migration states, NESTED_UNPROVED_MESSAGE and LEGACY_MOVE_MESSAGE, which v0.9.0 P02-A retired with
    # migration: neither message exists any more).
    "omnivoice-machine-denied": (OMNIVOICE, (False, ov.MACHINE_DENIED_MESSAGE)),
    "omnivoice-model-unverified": (OMNIVOICE, (False, "The OmniVoice model files are present but have not been verified "
                                                      "for this version of the app. " + ov.INSTALL_ACTION
                                                      + " to check them.")),
    "omnivoice-reference-missing": (OMNIVOICE, (False, "Setup required for OmniVoice - Female 1: its reference recording "
                                                       "'OmniVoice - Female 1.wav' is not present on this computer. This "
                                                       "voice is unavailable here; every other voice is unaffected.")),
}
#: The state with the tallest Voice & Audio content, which the size, resize and toggle tests below measure with
#: (until v0.9.0 P01-C: a Qwen3 voice with its hardware disclosure): Kokoro's absent line, whose voice also keeps its
#: speed control. ``test_the_tallest_state_is_really_the_tallest`` keeps this choice honest.
TALLEST = "kokoro-absent"
#: Panel attributes that belonged only to the removed Qwen3 voices.
REMOVED_QWEN3_WIDGETS = ("qwen3_actions", "qwen3_setup_btn", "qwen3_details_btn")
#: ... and the removed Chatterbox Turbo voices' availability seam (v0.9.0 P01-D).
REMOVED_CHATTERBOX_SEAMS = ("_chatterbox_status",)


def _edge_label() -> str:
    labels = [label for label in panel_module.display_labels()
              if panel_module.get_voice(label) and panel_module.get_voice(label).backend == "edge"]
    return labels[0]


def _set_state(panel, voice: str, status: tuple[bool, str]) -> None:
    """The panel's own seams, answering for asset health and nothing else."""
    panel._local_assets = lambda backend, voice_id: status
    panel._omnivoice_status = lambda voice_id: status
    panel.selected_voice_label.set(voice)
    panel._on_voice_selected()


def _visible_messages(panel) -> list[str]:
    shown = []
    for label, variable in ((panel.kokoro_notice_lbl, panel.kokoro_notice_var),
                            (panel.voice_status_lbl, panel.voice_status_var)):
        if label.winfo_ismapped():
            shown.append(variable.get())
    return shown


def _boxes_apart(a, b) -> bool:
    ax, ay, bx, by = a.winfo_rootx(), a.winfo_rooty(), b.winfo_rootx(), b.winfo_rooty()
    return (ax + a.winfo_width() <= bx or bx + b.winfo_width() <= ax
            or ay + a.winfo_height() <= by or by + b.winfo_height() <= ay)


#: Every state is required at both sizes.
CASES = tuple((state, geometry) for geometry in (MINIMUM, ui_theme.DEFAULT_GEOMETRY) for state in STATES)


@pytest.mark.parametrize(("state", "geometry"), CASES)
def test_every_optional_voice_state_keeps_start_and_cancel_on_screen(
        fake_settings, output_base, tk_root, state, geometry):
    voice, status = STATES[state]
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, geometry)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, voice, status)
        _settled(tk_root)
        where = f"{state} at {geometry}"
        _assert_on_screen(app, panel, where)
        start = panel.go_btn
        cancel = panel.jobs.controls.buttons[JobAction.CANCEL]
        for name, widget in (("Start", start), ("Cancel", cancel)):
            assert widget.winfo_ismapped() and _inside(widget, app.content), f"{name} is off screen: {where}"
        shown = [label for label in (panel.kokoro_notice_lbl, panel.voice_status_lbl) if label.winfo_ismapped()]
        for index, widget in enumerate(shown):
            assert _inside(widget, app.content), f"{widget} is clipped: {where}"
            for other in shown[index + 1:]:
                assert _boxes_apart(widget, other), f"two voice messages overlap: {where}"
        if not status[0]:
            assert status[1] in _visible_messages(panel), f"the reason is not shown: {where}"
    finally:
        _tear_down_shell(tk_root, existing)


@pytest.mark.parametrize("state", ("kokoro-absent", "kokoro-pronunciation-absent"))
def test_an_absent_kokoro_shows_one_message_that_says_what_to_do(fake_settings, output_base, tk_root, state):
    voice, status = STATES[state]
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, voice, status)
        _settled(tk_root)
        assert _visible_messages(panel) == [status[1]], "the setup line must stand alone, not under a second notice"
    finally:
        _tear_down_shell(tk_root, existing)


def test_an_installed_kokoro_notice_promises_no_download(fake_settings, output_base, tk_root):
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, *STATES["kokoro-installed"])
        _settled(tk_root)
        shown = _visible_messages(panel)
        assert len(shown) == 1, shown
        notice = shown[0].lower()
        assert "runs locally" in notice or "run locally" in notice
        assert "download" not in notice and "300 mb" not in notice, (
            "since v0.7.0 nothing is downloaded on a first run; the notice must not say otherwise")
    finally:
        _tear_down_shell(tk_root, existing)


@pytest.mark.parametrize("geometry", (MINIMUM, ui_theme.DEFAULT_GEOMETRY))
def test_changing_voice_while_idle_leaves_no_stale_message_and_start_reachable(
        fake_settings, output_base, tk_root, geometry):
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, geometry)
        panel = app.containers["tts"].winfo_children()[0]
        sequence = ("kokoro-absent", "omnivoice-absent", "omnivoice-no-gpu", "kokoro-installed", "omnivoice-installed",
                    "omnivoice-unchecked", "kokoro-absent", "omnivoice-installed")
        for state in sequence:
            _set_state(panel, *STATES[state])
            _settled(tk_root)
            _assert_on_screen(app, panel, f"after choosing {state} at {geometry}")
            status = STATES[state][1]
            if status[0] and not state.startswith("kokoro"):
                assert _visible_messages(panel) == [], f"a message left behind by an earlier voice: {state}"
        _set_state(panel, _edge_label(), (True, ""))
        _settled(tk_root)
        assert _visible_messages(panel) == [], "an Edge voice needs no notice and no setup line"
        assert not any(hasattr(panel, name) for name in REMOVED_QWEN3_WIDGETS), "v0.9.0 P01-C: no Qwen3 control is left"
        assert not any(hasattr(panel, name) for name in REMOVED_CHATTERBOX_SEAMS), "v0.9.0 P01-D: no Chatterbox seam"
        _assert_on_screen(app, panel, "back on an Edge voice")
    finally:
        _tear_down_shell(tk_root, existing)


def test_resizing_and_the_appearance_toggle_keep_an_absent_kokoro_usable(fake_settings, output_base, tk_root):
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, *STATES["kokoro-absent"])
        _settled(tk_root)
        for geometry in (ui_theme.DEFAULT_GEOMETRY, "1920x1009", MINIMUM):
            tk_root.geometry(geometry)
            _settled(tk_root)
            _assert_on_screen(app, panel, f"kokoro-absent resized to {geometry}")
        app._toggle_appearance()
        _settled(tk_root)
        _assert_on_screen(app, panel, "kokoro-absent after the appearance toggle")
        assert _visible_messages(panel) == [KOKORO_ABSENT]
        app._toggle_appearance()
        _settled(tk_root)
    finally:
        _tear_down_shell(tk_root, existing)


def test_the_kokoro_notice_returns_when_the_voice_becomes_installed(fake_settings, output_base, tk_root):
    """Start and Install & Continue ask the status again; the one message follows the answer."""
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, *STATES["kokoro-absent"])
        _settled(tk_root)
        assert _visible_messages(panel) == [KOKORO_ABSENT]
        panel._local_assets = lambda backend, voice_id: (True, "")
        panel._refresh_voice_status(panel_module.get_voice(KOKORO))
        panel._content_changed()  # what Start and the install route both do next
        _settled(tk_root)
        shown = _visible_messages(panel)
        assert len(shown) == 1 and "run locally" in shown[0], shown
        _assert_on_screen(app, panel, "kokoro installed after being absent")
    finally:
        _tear_down_shell(tk_root, existing)


# --------------------------------------------------------------------------- #
# The minimum size, resizing and the appearance toggle with the tallest voice section
#
# Ported from the ACT72-058 Qwen3 tests (v0.7.2 Phase 6; the Qwen3 disclosure, its compact presentation and its
# buttons were removed in v0.9.0 P01-C). What those tests also guarded, and every voice still needs: at the 920x600
# minimum the panel keeps its split arrangement, the queue and the log keep their floors, and Start, Cancel and the
# voice's own message stay inside the window and inside Voice & Audio. Every judgement reads actual Tk geometry
# (winfo_root*/winfo_height), not requested sizes.
# --------------------------------------------------------------------------- #
def _floors_hold(panel, where: str) -> None:
    """The queue and the Summary log keep their established floors, in real pixels."""
    import tkinter.font as tkfont

    listbox = panel.importer.list.listbox
    rows = (panel_module.IMPORTER_SPLIT_FLOOR_ROWS if panel._layout_mode[0] == "split"
            else panel_module.IMPORTER_FLOOR_ROWS)
    assert listbox.winfo_height() >= int(rows * panel._needs["list_row_px"]), f"queue below its floor: {where}"
    log = panel.log.summary_text
    line = tkfont.Font(font=log.cget("font")).metrics("linespace")
    assert log.winfo_height() >= panel_module.LOG_FLOOR_LINES * line, f"log below its floor: {where}"


def _start_and_cancel_on_screen(app, panel, where: str) -> None:
    for name, widget in (("Start", panel.go_btn), ("Cancel", panel.jobs.controls.buttons[JobAction.CANCEL])):
        assert widget.winfo_ismapped() and _inside(widget, app.content), f"{name} is off screen: {where}"


def _messages_in_voice_section(app, panel, status, where: str) -> None:
    for widget in (panel.kokoro_notice_lbl, panel.voice_status_lbl):
        if widget.winfo_ismapped():
            assert _inside(widget, app.content), f"{widget} is off screen: {where}"
            assert _inside(widget, panel.voice_section), f"{widget} left Voice & Audio: {where}"
    if not status[0]:
        assert status[1] in _visible_messages(panel), f"the reason is not shown: {where}"


def test_the_tallest_state_is_really_the_tallest(fake_settings, output_base, tk_root):
    """The resize and toggle tests measure with :data:`TALLEST`; if another state ever needs more height, they move."""
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        heights = {}
        for state in STATES:
            _set_state(panel, *STATES[state])
            _settled(tk_root)
            heights[state] = panel.voice_section.winfo_reqheight()
        assert heights[TALLEST] == max(heights.values()), heights
        _set_state(panel, _edge_label(), (True, ""))
        _settled(tk_root)
        assert panel.voice_section.winfo_reqheight() < heights[TALLEST], "the measured message really takes room"
    finally:
        _tear_down_shell(tk_root, existing)


@pytest.mark.parametrize("state", tuple(STATES))
def test_every_voice_state_at_the_minimum_keeps_the_split_layout_the_floors_and_every_action(
        fake_settings, output_base, tk_root, state):
    voice, status = STATES[state]
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, voice, status)
        _settled(tk_root)
        where = f"{state} at {MINIMUM}"
        assert panel._layout_mode == ("split", "narrow"), f"the panel stacked: {where}"
        assert panel._layout_mode == panel._choose_layout(panel.winfo_width(), panel.winfo_height()), where
        _assert_on_screen(app, panel, where)
        _start_and_cancel_on_screen(app, panel, where)
        _floors_hold(panel, where)
        _messages_in_voice_section(app, panel, status, where)
    finally:
        _tear_down_shell(tk_root, existing)


def test_resizing_and_the_appearance_toggle_keep_the_tallest_voice_section_usable(fake_settings, output_base, tk_root):
    voice, status = STATES[TALLEST]
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, voice, status)
        _settled(tk_root)
        for geometry in (MINIMUM, ui_theme.DEFAULT_GEOMETRY, MINIMUM, "1920x1009", MINIMUM):
            tk_root.geometry(geometry)
            _settled(tk_root)
            where = f"{TALLEST} resized to {geometry}"
            _assert_on_screen(app, panel, where)
            _start_and_cancel_on_screen(app, panel, where)
            _floors_hold(panel, where)
            _messages_in_voice_section(app, panel, status, where)
        for _ in range(2):
            app._toggle_appearance()
            _settled(tk_root)
            where = f"{TALLEST} after the appearance toggle"
            _assert_on_screen(app, panel, where)
            _start_and_cancel_on_screen(app, panel, where)
            _messages_in_voice_section(app, panel, status, where)
    finally:
        _tear_down_shell(tk_root, existing)


def test_an_omnivoice_voice_becoming_installed_or_missing_at_the_minimum_stays_usable(
        fake_settings, output_base, tk_root):
    """Start and Install & Continue ask the status again; the panel follows the answer at the minimum size."""
    existing = set(tk_root.winfo_children())
    try:
        app = _fresh_shell(tk_root, MINIMUM)
        panel = app.containers["tts"].winfo_children()[0]
        _set_state(panel, *STATES["omnivoice-absent"])
        _settled(tk_root)
        for answer in ((True, "ok"), (False, ov.UNCHECKED_MESSAGE), (True, "ok"), (False, ov.NO_GPU_MESSAGE)):
            panel._omnivoice_status = lambda voice_id, answer=answer: answer
            panel._refresh_voice_status(panel_module.get_voice(OMNIVOICE))
            panel._content_changed()  # what Start and the install route both do next
            _settled(tk_root)
            where = f"omnivoice now {'installed' if answer[0] else 'missing'}"
            assert _visible_messages(panel) == ([] if answer[0] else [answer[1]]), where
            _assert_on_screen(app, panel, where)
            _start_and_cancel_on_screen(app, panel, where)
            _floors_hold(panel, where)
    finally:
        _tear_down_shell(tk_root, existing)
