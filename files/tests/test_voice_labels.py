"""v0.6.1 Plan 4 Phase 13A.3 — the voice dropdown's exact display wording.

The maintainer specified sixteen strings, in this order, on 2026-08-20, and that
instruction explicitly supersedes the drop's earlier requirement that the first
twelve ``display_label`` values stay byte-identical. The override reaches
**user-facing text only**: this module wrote the sixteen strings down once, and
then pinned everything the rename was *not* allowed to touch — order, backends,
voice ids, group labels, timing presets, and the identity of the default voice.

v0.6.5 Phase 2 removed two of those sixteen rows entirely (the multilingual Edge
voices, not a relabeling) and later appended two new rows (Chatterbox Male 3 and
Male 4, both approved by the maintainer's final listening ruling, plan Section 5)
that the Phase 13A.3 rename never touched — neither was renamed because neither
existed at that rename's time, and their labels ("Chatterbox - Male 3" / "- Male
4") were simply assigned correctly the first time. Male 3's registration is the
*original* candidate sample — a separate bounded pitch-retry variant was tried
and rejected, so no pitch/timbre adjustment reached this label or any other
column. This module now tracks sixteen; nothing else about the Phase 13A.3
rename changed for the pre-existing rows.

The last section proves the fact that makes the rename safe without a migration:
nothing persists a chosen voice by its label. If that ever changes, the test that
says so fails, and whoever changes it has to decide what happens to labels stored
by an older version.

v0.7.0 P02A (sections 8-10) makes labels and order cosmetic: identity is ``(backend, voice_id)``, the reference
recordings are fixed by an explicit table, and disposable in-memory registries relabelled "1".."26" and reordered
prove that nothing else moves. The shipped labels above remain the initial values and are still pinned verbatim.

v0.9.0 P01-C removed the eight Qwen3-TTS rows (and their six recordings); the twenty-six that remain are pinned verbatim
in their unchanged order. The removed labels and identities are kept only as :data:`voice_registry.RETIRED_VOICES`:
section 11 proves none of them resolves, is offered, or may be reused by a registered voice.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tts import voice_registry as vr
from source_probe import application_python_files  # noqa: E402

#: The maintainer's exact strings, in the maintainer's exact order. ASCII
#: hyphen-minus throughout — no em dash anywhere in a voice name any more.
MAINTAINER_LABELS = [
    "Edge Male - Steffan (en-US)",
    "Edge Male - Andrew (en-US)",
    "Edge Female - Aria (en-US)",
    "Edge Female - Ava (en-US)",
    "Edge Female - Jenny (en-US)",
    "Kokoro Female (Default) - Heart (en-US)",
    "Kokoro Female - Bella (en-US)",
    "Kokoro Male - Michael (en-US)",
    "Kokoro Male - Fenrir (en-US)",
    "Kokoro Male - Puck (en-US)",
    "Kokoro Male - Onyx (en-US)",
    "Kokoro Female - Emma (en-UK)",
    "Kokoro Male - George (en-UK)",
    "Kokoro Male - Daniel (en-UK)",
    "Chatterbox - Female 1",
    "Chatterbox - Female 2",
    "Chatterbox - Male 1",
    "Chatterbox - Male 2",
    "Chatterbox - Male 3",
    "Chatterbox - Male 4",
]

#: v0.6.7 CP6 appended eight Qwen3-TTS rows after the twenty above; v0.9.0 P01-C removed them. Their labels are kept
#: here only as the record of what may never be offered, resolved or reused again (section 11).
RETIRED_QWEN3_LABELS = [
    "Qwen3 - Aiden",
    "Qwen3 - Ryan",
    "Qwen3 - Female 1",
    "Qwen3 - Female 2",
    "Qwen3 - Male 1",
    "Qwen3 - Male 2",
    "Qwen3 - Male 3",
    "Qwen3 - Male 4",
]
#: v0.8.0 Phase 2: the six OmniVoice rows, appended after every earlier row (plan section 3), in their own group. Since
#: v0.9.0 P01-C they follow the twenty above directly; the runtime roster is 26.
OMNIVOICE_LABELS = [
    "OmniVoice - Female 1",
    "OmniVoice - Female 2",
    "OmniVoice - Male 1",
    "OmniVoice - Male 2",
    "OmniVoice - Male 3",
    "OmniVoice - Male 4",
]
ALL_LABELS = MAINTAINER_LABELS + OMNIVOICE_LABELS

#: The wording each row used before this rename. None of these may survive as a
#: selectable label, and — because nothing persists a label — none of them needs
#: to resolve to anything either. The two multilingual formers are kept even
#: though v0.6.5 Phase 2 removed those rows entirely: the assertion (not offered)
#: only gets stronger, and this stays the historical record of what Phase 13A.3
#: renamed.
FORMER_LABELS = [
    "Steffan — en-US Male (default)",
    "Andrew Multilingual — en-US Male",
    "Andrew — en-US Male",
    "Aria — en-US Female",
    "Ava Multilingual — en-US Female",
    "Ava — en-US Female",
    "Jenny — en-US Female",
    "Heart (af_heart) — US Female (Kokoro default)",
    "Bella (af_bella) — US Female",
    "Michael (am_michael) — US Male",
    "Emma (bf_emma) — British Female",
    "George (bm_george) — British Male",
]

#: Every voice id, in registry order. The rename may not have moved or edited one.
#: v0.6.5 Phase 2 removed the two multilingual Edge ids entirely.
VOICE_IDS = [
    "en-US-SteffanNeural", "en-US-AndrewNeural",
    "en-US-AriaNeural", "en-US-AvaNeural",
    "en-US-JennyNeural",
    "af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma", "bm_george", "bm_daniel",
    "chatterbox-female-1", "chatterbox-female-2",
    "chatterbox-male-1", "chatterbox-male-2",
    "chatterbox-male-3", "chatterbox-male-4",
]
RETIRED_QWEN3_IDS = ["qwen3-aiden", "qwen3-ryan", "qwen3-female-1", "qwen3-female-2",
                     "qwen3-male-1", "qwen3-male-2", "qwen3-male-3", "qwen3-male-4"]
OMNIVOICE_IDS = ["omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
                 "omnivoice-male-3", "omnivoice-male-4"]

BACKENDS = ["edge"] * 5 + ["kokoro"] * 9 + ["chatterbox"] * 6

CHATTERBOX_LABELS = MAINTAINER_LABELS[14:]


# --------------------------------------------------------------------------- #
# 1. The dropdown text itself
# --------------------------------------------------------------------------- #


def test_the_dropdown_offers_the_maintainers_twenty_strings_in_order_then_the_six_omnivoice_strings():
    assert vr.display_labels()[:20] == MAINTAINER_LABELS  # nothing earlier moved, was renamed or was reordered
    assert vr.display_labels()[20:] == OMNIVOICE_LABELS  # v0.8.0: appended after every earlier row
    assert vr.display_labels() == ALL_LABELS and len(ALL_LABELS) == 26


def test_every_label_uses_the_ascii_hyphen_and_no_em_dash():
    for label in vr.display_labels():
        assert "—" not in label, f"{label!r} still carries the superseded em dash"
        assert " - " in label, f"{label!r} is missing the ASCII hyphen separator"


def test_the_labels_are_unique_so_one_never_shadows_another():
    labels = vr.display_labels()
    assert len(labels) == len(set(labels)) == 26


@pytest.mark.parametrize("label", ALL_LABELS)
def test_each_label_resolves_to_its_own_row(label):
    entry = vr.get_voice(label)
    assert entry is not None, f"{label!r} is not selectable"
    assert entry.display_label == label


@pytest.mark.parametrize("former", FORMER_LABELS)
def test_no_former_label_is_offered_any_more(former):
    assert former not in vr.display_labels()
    assert vr.get_voice(former) is None


# --------------------------------------------------------------------------- #
# 2-4. What the rename was not allowed to touch
# --------------------------------------------------------------------------- #


def test_the_backends_are_unchanged():
    assert [entry.backend for entry in vr.VOICES[:20]] == BACKENDS
    assert [entry.backend for entry in vr.VOICES[20:]] == ["omnivoice"] * 6
    assert vr.BACKENDS == ("edge", "kokoro", "chatterbox", "omnivoice")  # four engine families since v0.9.0 P01-C


def test_the_voice_ids_are_unchanged_and_still_in_the_same_order():
    assert [entry.voice_id for entry in vr.VOICES[:20]] == VOICE_IDS
    assert [entry.voice_id for entry in vr.VOICES[20:]] == OMNIVOICE_IDS
    assert not set(OMNIVOICE_IDS) & set(VOICE_IDS)  # an OmniVoice id never collides with an earlier one
    assert not set(RETIRED_QWEN3_IDS) & {v.voice_id for v in vr.VOICES}  # nor does any id reuse a removed voice's


def test_the_timing_presets_are_still_the_approved_values():
    """Against the literal table the Phase 8 gate froze, not against the helpers.

    Comparing a row to ``_edge_preset(...)`` would pass even if a helper *default*
    were edited, because both sides would move together. ``EXPECTED_VOICES`` spells
    every millisecond out, so a changed default fails here.
    """
    from test_chatterbox_boundaries import EXPECTED_VOICES

    by_id = {entry.voice_id: entry for entry in vr.VOICES}
    assert [by_id[expected[1]].timing_preset for expected in EXPECTED_VOICES] == [
        preset for *_head, preset in EXPECTED_VOICES]
    # The four Decision B Kokoro rows and all six Chatterbox rows take their shared preset unmodified.
    for voice_id in ("am_fenrir", "am_puck", "am_onyx", "bm_daniel"):
        assert by_id[voice_id].timing_preset == vr._kokoro_preset(speed=1.0)
    assert [entry.timing_preset for entry in vr.VOICES[14:20]] == [vr._chatterbox_preset()] * 6
    # v0.8.0: the six OmniVoice rows take the same local-engine policy, unmodified (plan section 3: no new tuning).
    assert [entry.timing_preset for entry in vr.VOICES[20:]] == [vr._omnivoice_preset()] * 6
    assert vr._omnivoice_preset() == vr._chatterbox_preset() == vr._kokoro_preset(speed=1.0)
    # v0.7.0 P01B (Q1): the local engines' closing pause is 0; the between-chunk pause is unchanged.
    assert vr._omnivoice_preset()["paragraphpause"] == "700" and vr._omnivoice_preset()["end_pause"] == "0"
    # v0.7.0 P01C (Q1): the Edge rows too; every voice of every engine freezes no closing pause.
    assert all(entry.timing_preset["end_pause"] == "0" for entry in vr.VOICES)
    assert vr._edge_preset()["end_pause"] == "0" and vr._edge_preset()["chapter_ms"] == "2000"


def test_the_group_labels_are_unchanged_and_are_never_the_voice_name():
    groups = [entry.group_label for entry in vr.VOICES]
    assert groups[:5] == ["Microsoft Edge TTS — English (US)"] * 5
    assert groups[5:11] == ["Kokoro Local AI — American English"] * 6
    assert groups[11:14] == ["Kokoro Local AI — British English"] * 3
    assert groups[14:20] == [vr.CHATTERBOX_GROUP_LABEL] * 6
    assert groups[20:] == [vr.OMNIVOICE_GROUP_LABEL] * 6
    assert vr.CHATTERBOX_GROUP_LABEL != vr.OMNIVOICE_GROUP_LABEL
    assert not any("Qwen" in g for g in groups) and not hasattr(vr, "QWEN3_GROUP_LABEL")  # v0.9.0 P01-C
    assert not set(groups) & set(vr.display_labels())


# --------------------------------------------------------------------------- #
# 5-6. Default identity, and the four labels that were already correct
# --------------------------------------------------------------------------- #


def test_steffan_is_still_the_default_voice_under_the_new_wording():
    assert vr.DEFAULT_VOICE_LABEL == "Edge Male - Steffan (en-US)"
    assert vr.DEFAULT_VOICE_LABEL == vr.VOICES[0].display_label
    assert vr.get_voice(vr.DEFAULT_VOICE_LABEL).voice_id == "en-US-SteffanNeural"
    assert vr.get_voice(vr.DEFAULT_VOICE_LABEL).backend == "edge"


def test_the_six_chatterbox_labels_were_already_right_and_did_not_change():
    """Four pre-existing (Phase 13A.3, untouched) plus Male 3 and Male 4
    (both new, Phase 2 — Male 3 is the original candidate, not the rejected
    pitch-retry variant)."""
    assert [entry.display_label for entry in vr.VOICES[14:20]] == CHATTERBOX_LABELS
    assert CHATTERBOX_LABELS == [
        "Chatterbox - Female 1", "Chatterbox - Female 2",
        "Chatterbox - Male 1", "Chatterbox - Male 2",
        "Chatterbox - Male 3", "Chatterbox - Male 4",
    ]


# --------------------------------------------------------------------------- #
# 7. Why no migration exists
# --------------------------------------------------------------------------- #


def test_no_persisted_setting_stores_a_voice_by_label():
    """The rename needs no compatibility seam, and this is the reason.

    A chosen voice lives in a ``tk.StringVar`` for the life of the panel and is
    never written to ``settings.json``: no production ``settings.set`` call names
    a voice, and the allowlist of keys the app understands has no entry for one.
    Should that ever change, this fails first.
    """
    from shared import config

    assert not any("voice" in key.lower() for key in config.USER_STATE_SETTINGS)

    scripts = Path(vr.__file__).resolve().parents[1]
    setters: list[str] = []
    for path in application_python_files(scripts):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr != "set" or not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                setters.append(first.value)
    assert setters, "the AST scan must actually find the settings writers"
    assert not any("voice" in key.lower() or "label" in key.lower() for key in setters), \
        f"a voice is being persisted after all: {setters}"


def test_the_panel_starts_on_the_default_voice_rather_than_a_stored_one():
    """Confirms the same fact from the panel's side, without building a window."""
    source = (Path(vr.__file__).resolve().parent / "epub2tts_gui.py").read_text(
        encoding="utf-8")
    # v0.7.0 P02A: the start label is the default voice's *current* label, asked of the registry by stable key
    assert "self.selected_voice_label = tk.StringVar(value=default_voice_label())" in source
    assert vr.DEFAULT_VOICE_KEY == ("edge", "en-US-SteffanNeural")


# --------------------------------------------------------------------------- #
# 8. v0.7.0 P02A — stable identities and the fixed reference recordings (one per engine since v0.8.0)
# --------------------------------------------------------------------------- #
UPLOADS = Path(__file__).resolve().parents[2] / "files" / "Cloned-Voice-Uploads"

#: Plan Revision 2, Appendix A, written out literally, as changed by the owner's 2026-11-13 decision: stable reference
#: id; the Chatterbox voice, its OWN recording and that recording's SHA-256; the OmniVoice voice of the same reference id
#: (its own recording and SHA-256 are pinned in test_clone_references.py). Nothing here may follow a display label.
#: (v0.9.0 P01-C: the Qwen3 clone of each reference, its recording and hash went with that engine.)
REFERENCES = [
    ("Female-1", "chatterbox-female-1", "Chatterbox - Female 1.wav",
     "994b700eb4fa65fff22da7af6c69517afa637921a79e356b43ef414f2b096374", "omnivoice-female-1"),
    ("Female-2", "chatterbox-female-2", "Chatterbox - Female 2.wav",
     "a1a6530fb06d8199a25e18224218c2d893b3c9a17f6c20738058a4da7947466e", "omnivoice-female-2"),
    ("Male-1", "chatterbox-male-1", "Chatterbox - Male 1.wav",
     "8f1999ded53fefd80a5659cd75ac6d016a0cfbd6031e79dcface454c7b1d875c", "omnivoice-male-1"),
    ("Male-2", "chatterbox-male-2", "Chatterbox - Male 2.wav",
     "d8939ad19dc90718efb2fb27251a5aa665c3cc76efa2ed161e6cac739400f69c", "omnivoice-male-2"),
    ("Male-3", "chatterbox-male-3", "Chatterbox - Male 3.wav",
     "152b8aa13fbf23d5ce73beee1ba348009f9b7b01b6fc838b0ea94ea834f22b8b", "omnivoice-male-3"),
    ("Male-4", "chatterbox-male-4", "Chatterbox - Male 4.wav",
     "9eb5722dee8fc186bcccdfef5b837160a8658374ac3d74106bb969184a96ca42", "omnivoice-male-4"),
]

#: The 26 durable identities in shipped order (5 Edge, 9 Kokoro, 6 Chatterbox, 6 OmniVoice) that the v0.7.0 P02A
#: relabel/reorder stress registries below are built from. (Until v0.9.0 P01-C: 28 with eight Qwen3 rows, and the
#: OmniVoice six kept apart; the stress registries now cover every shipped row.)
OMNIVOICE_KEYS = [("omnivoice", v) for v in OMNIVOICE_IDS]
SHIPPED_KEYS = [(b, v) for b, v in zip(BACKENDS, VOICE_IDS)] + OMNIVOICE_KEYS


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference_bindings() -> list[tuple]:
    """Everything that binds a cloned voice to its recording, as the engines themselves resolve it today."""
    from tts import chatterbox_synth as cbx, omnivoice_runtime as ov

    rows = []
    for _ref, chatterbox_id, _cname, _csha, omni_id in REFERENCES:
        clone = ov.get_voice(omni_id)
        twin = cbx.REFERENCE_VOICES[chatterbox_id]
        rows.append((vr.reference_id("chatterbox", chatterbox_id), vr.reference_id("omnivoice", omni_id),
                     clone.reference_id, cbx.reference_source_path(chatterbox_id).name, ov.reference_path(clone).name,
                     twin.source_sha256))
    return rows


EXPECTED_BINDINGS = [(ref, ref, ref, cname, f"OmniVoice - {ref.replace('-', ' ')}.wav", csha)
                     for ref, _c, cname, csha, _o in REFERENCES]


def test_the_26_stable_identities_are_exactly_the_shipped_roster():
    roster = SHIPPED_KEYS
    assert [v.key for v in vr.VOICES] == roster and len(set(roster)) == 26
    assert [b for b, _v in roster].count("edge") == 5 and [b for b, _v in roster].count("kokoro") == 9
    assert [b for b, _v in roster].count("chatterbox") == 6 and [b for b, _v in roster].count("qwen3") == 0
    assert [b for b, _v in roster].count("omnivoice") == 6 and len({b for b, _v in roster}) == 4
    assert vr.registry_problems(vr.VOICES) == [] and vr.reference_table_problems() == []


def test_the_recordings_are_fixed_by_explicit_tables_not_by_labels():
    from tts import chatterbox_synth as cbx, omnivoice_runtime as ov

    omni = {ref: f"OmniVoice - {ref.replace('-', ' ')}.wav" for ref, *_ in REFERENCES}
    assert vr.REFERENCE_RECORDINGS == {**{("chatterbox", ref): cname for ref, _c, cname, *_ in REFERENCES},
                                       **{("omnivoice", ref): name for ref, name in omni.items()}}
    assert vr.VOICE_REFERENCES == {**{("chatterbox", c): ref for ref, c, *_ in REFERENCES},
                                   **{("omnivoice", v.voice_id): v.reference_id for v in ov.OMNIVOICE_VOICES}}
    assert len(vr.REFERENCE_RECORDINGS) == len(vr.VOICE_REFERENCES) == 12
    assert reference_bindings() == EXPECTED_BINDINGS
    # each engine's tracked files are exactly these bytes (recomputed, not copied from the code under test)
    assert sorted(p.name for p in (UPLOADS / "Chatterbox").glob("*.wav")) == sorted(r[2] for r in REFERENCES)
    assert not list((UPLOADS / "Qwen3").glob("*.wav")), "v0.9.0 P01-C: the removed engine's recordings are gone"
    assert sorted(p.name for p in (UPLOADS / "OmniVoice").glob("*.wav")) == sorted(omni.values())
    assert not list(UPLOADS.glob("*.wav")), "nothing loose at the folder's root"
    for _ref, chatterbox_id, cname, csha, _omni_id in REFERENCES:
        assert _sha(UPLOADS / "Chatterbox" / cname) == csha
        assert cbx.reference_source_path(chatterbox_id) == UPLOADS / "Chatterbox" / cname
    for backend, voice_id in (("qwen3", "qwen3-aiden"), ("qwen3", "qwen3-female-1"), ("kokoro", "af_heart"),
                              ("edge", "en-US-AriaNeural"), ("qwen3", "chatterbox-female-1"),
                              ("chatterbox", "qwen3-female-1"), ("omnivoice", "chatterbox-female-1"),
                              ("qwen3", "nobody")):
        with pytest.raises(KeyError):
            vr.reference_recording_filename(backend, voice_id)


def test_no_production_module_derives_a_file_name_or_engine_from_a_label():
    """The pre-P02A ``f"{entry.display_label}.wav"`` derivation, and fixed engine copies of labels, are gone for good."""
    scripts = Path(vr.__file__).resolve().parents[1]
    offenders = []
    for path in application_python_files(scripts):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr) and "display_label" in ast.unparse(node) and ".wav" in ast.unparse(node):
                offenders.append(f"{path.name}: {ast.unparse(node)}")
            if isinstance(node, ast.keyword) and node.arg == "label" and isinstance(node.value, ast.Constant) \
                    and str(node.value.value).startswith(("Chatterbox", "Qwen3")):
                offenders.append(f"{path.name}: label={node.value.value!r}")
    assert offenders == []


# --------------------------------------------------------------------------- #
# 9. v0.7.0 P02A — arbitrary labels and order are cosmetic (disposable in-memory registries only)
# --------------------------------------------------------------------------- #
def relabelled(order: list[int], labels: list[str] | None = None) -> list:
    """The shipped rows in ``order`` (indexes into VOICES), relabelled ``labels`` (default "1".."26" by new position)."""
    from dataclasses import replace

    labels = labels or [str(n) for n in range(1, len(order) + 1)]
    return [replace(vr.VOICES[i], display_label=labels[n]) for n, i in enumerate(order)]


SHIPPED_COUNT = 26
REVERSED = list(range(SHIPPED_COUNT - 1, -1, -1))
#: Engines interleaved (shipped row indexes): OmniVoice, Edge, Chatterbox, Kokoro, OmniVoice, Edge, ... until each row is
#: placed once. (Until v0.9.0 P01-C the Qwen3 rows led; the OmniVoice rows now take their places.)
INTERLEAVED = [20, 0, 14, 5, 21, 1, 15, 6, 22, 2, 16, 7, 23, 3, 17, 8, 24, 4, 18, 9, 25, 19, 10, 11, 12, 13]
PERMUTATIONS = {"shipped": list(range(SHIPPED_COUNT)), "reversed": REVERSED, "interleaved": INTERLEAVED}


def test_the_interleaved_order_really_interleaves_every_engine():
    assert len(vr.VOICES) == SHIPPED_COUNT and sorted(INTERLEAVED) == list(range(SHIPPED_COUNT))
    backends = [vr.VOICES[i].backend for i in INTERLEAVED]
    assert backends[:4] == ["omnivoice", "edge", "chatterbox", "kokoro"]
    runs = sum(1 for a, b in zip(backends, backends[1:]) if a != b)
    assert runs >= 16  # not merely four contiguous engine blocks in a new order


@pytest.mark.parametrize("name", PERMUTATIONS)
def test_numbered_labels_in_any_order_keep_every_identity_reference_and_engine_label(monkeypatch, name):
    from tts import chatterbox_synth as cbx, omnivoice_runtime as ov

    order = PERMUTATIONS[name]
    shipped = list(vr.VOICES)
    voices = relabelled(order)
    assert vr.registry_problems(voices) == []
    monkeypatch.setattr(vr, "VOICES", voices)

    def numbered(key) -> str:  # the label the stress registry gives a stable key: its new position
        return str(order.index(SHIPPED_KEYS.index(key)) + 1)

    # the dropdown is exactly the edited order, labels "1".."26", never regrouped or sorted
    assert vr.display_labels() == [str(n) for n in range(1, SHIPPED_COUNT + 1)]
    for n, index in enumerate(order, start=1):
        entry = vr.get_voice(str(n))
        assert entry.key == SHIPPED_KEYS[index]  # the label "n" selects the voice placed there, nothing else
        assert entry.timing_preset == shipped[index].timing_preset and entry.group_label == shipped[index].group_label
    # the default is still Steffan, now under whatever label he carries
    assert vr.default_voice_label() == numbered(("edge", "en-US-SteffanNeural"))
    # recordings and hashes are untouched
    assert reference_bindings() == EXPECTED_BINDINGS
    # every visible engine label follows the registry
    for clone in ov.OMNIVOICE_VOICES:
        assert clone.label == numbered(("omnivoice", clone.voice_id))
    for voice in cbx.REFERENCE_VOICES.values():
        assert voice.label == numbered(("chatterbox", voice.voice_id))


def test_the_shipped_tables_are_not_edited_by_a_disposable_registry(monkeypatch):
    before = [(v.key, v.display_label) for v in vr.VOICES]
    monkeypatch.setattr(vr, "VOICES", relabelled(REVERSED))
    monkeypatch.undo()
    assert [(v.key, v.display_label) for v in vr.VOICES] == before
    source = Path(vr.__file__).read_text(encoding="utf-8")
    assert all(f'display_label="{label}"' in source for label in ALL_LABELS)


def test_punctuation_and_unicode_labels_are_kept_exactly_as_written(monkeypatch):
    labels = ["Ärger (Test) #1!", "日本語の声", "Zoë — the narrator", "A/B: \"quoted\"", "Ω", "Café"]
    labels += [f"voice {n}" for n in range(len(labels) + 1, SHIPPED_COUNT + 1)]
    voices = relabelled(list(range(SHIPPED_COUNT)), labels)
    assert vr.registry_problems(voices) == []
    monkeypatch.setattr(vr, "VOICES", voices)
    assert vr.display_labels() == labels  # displayed text is not normalised or escaped
    assert vr.get_voice("日本語の声").key == SHIPPED_KEYS[1]


# --------------------------------------------------------------------------- #
# 10. v0.7.0 P02A — an invalid or ambiguous registry is refused with the stable keys named
# --------------------------------------------------------------------------- #
def with_label(index: int, label: str) -> list:
    from dataclasses import replace

    return [replace(v, display_label=label) if i == index else v for i, v in enumerate(vr.VOICES)]


@pytest.mark.parametrize("label,expected", [
    ("", "is empty"),
    ("   ", "is empty"),
    (" Padded", "starts or ends with whitespace"),
    ("Padded\t", "starts or ends with whitespace"),
    ("Two\nlines", "control character"),
    ("Edge Male - Steffan (en-US)", "is used by 2 voices"),
])
def test_a_bad_label_is_refused_naming_the_voice(label, expected):
    problems = vr.registry_problems(with_label(5, label))
    assert any(expected in p for p in problems), problems
    assert any("kokoro/af_heart" in p for p in problems), problems
    with pytest.raises(vr.VoiceRegistryError, match="kokoro/af_heart"):
        vr.check_registry(with_label(5, label))


def test_labels_that_differ_only_in_unicode_composition_are_duplicates():
    composed, decomposed = "Café", "Café"
    assert composed != decomposed  # different code points, same text on screen
    voices = with_label(0, composed)
    voices = [*voices[:1], *with_label(1, decomposed)[1:]]
    problems = vr.registry_problems(voices)
    assert any("is used by 2 voices" in p and "edge/en-US-SteffanNeural" in p and "edge/en-US-AndrewNeural" in p
               for p in problems), problems
    assert vr.registry_problems(with_label(1, "Cafe")) == []  # different text is not a duplicate


def test_a_duplicate_or_malformed_identity_is_refused():
    from dataclasses import replace

    voices = list(vr.VOICES)
    twice = voices + [replace(voices[3], display_label="Ava again")]
    assert any("listed twice" in p and "edge/en-US-AvaNeural" in p for p in vr.registry_problems(twice))
    shared_id = voices + [replace(voices[5], backend="chatterbox", display_label="Heart elsewhere")]
    assert any("also used by the kokoro backend" in p for p in vr.registry_problems(shared_id))
    bad_id = [replace(voices[6], voice_id="af bella")] + voices[7:] + voices[:6]
    assert any("not a plain token" in p for p in vr.registry_problems(bad_id))
    bad_backend = [replace(voices[6], backend="piper")] + voices[7:] + voices[:6]
    assert any("unknown backend 'piper'" in p for p in vr.registry_problems(bad_backend))
    no_default = voices[1:]
    assert any("default voice edge/en-US-SteffanNeural is not registered" in p for p in vr.registry_problems(no_default))
    unmapped = voices + [replace(voices[14], voice_id="chatterbox-female-9", display_label="New clone")]
    assert any("chatterbox/chatterbox-female-9: no reference recording is mapped" in p for p in vr.registry_problems(unmapped))
    assert vr.registry_problems([]) == ["no voices are registered"]


def _load_copy(tmp_path, monkeypatch, text: str):
    import importlib.util
    import sys

    copy = tmp_path / "voice_registry_copy.py"
    copy.write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("voice_registry_copy", copy)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "voice_registry_copy", module)  # dataclasses look their module up while defining
    spec.loader.exec_module(module)
    return module


def test_the_module_refuses_to_load_an_invalid_registry(tmp_path, monkeypatch):
    """Negative control on a disposable copy of the real module: one duplicated label stops the import, with keys named."""
    source = Path(vr.__file__).read_text(encoding="utf-8")
    assert _load_copy(tmp_path, monkeypatch, source).display_labels() == ALL_LABELS  # the unedited copy loads
    broken = source.replace('display_label="Edge Male - Andrew (en-US)"', 'display_label="Edge Male - Steffan (en-US)"', 1)
    assert broken != source
    with pytest.raises(Exception) as caught:
        _load_copy(tmp_path, monkeypatch, broken)
    assert type(caught.value).__name__ == "VoiceRegistryError"
    assert "edge/en-US-SteffanNeural" in str(caught.value) and "edge/en-US-AndrewNeural" in str(caught.value)


# --------------------------------------------------------------------------- #
# 11. v0.9.0 P01-C -- the removed Qwen3-TTS voices: never resolved, offered or reused (plan §7.5)
# --------------------------------------------------------------------------- #
RETIRED_KEYS = [("qwen3", voice_id) for voice_id in RETIRED_QWEN3_IDS]


def test_the_retired_table_is_exactly_the_eight_removed_voices():
    assert vr.RETIRED_VOICES == dict(zip(RETIRED_KEYS, RETIRED_QWEN3_LABELS))


@pytest.mark.parametrize("key,label", list(zip(RETIRED_KEYS, RETIRED_QWEN3_LABELS)), ids=RETIRED_QWEN3_IDS)
def test_a_removed_voice_resolves_to_nothing_and_is_named_as_removed(key, label):
    from shared import engine_policy

    assert vr.get_voice(label) is None and vr.voice_by_key(*key) is None
    assert label not in vr.display_labels() and key not in [v.key for v in vr.VOICES]
    for platform in (engine_policy.MACOS, "win32"):
        assert label not in vr.offered_labels(platform)
    with pytest.raises(KeyError):
        vr.label_for(*key)
    assert vr.retired_voice_label(label=label) == label
    assert vr.retired_voice_label(backend=key[0], voice_id=key[1]) == label
    message = vr.unavailable_voice_message(label)
    assert message == (f'The voice "{label}" is no longer part of this app (it was removed in v0.9.0), so nothing was '
                       "started, installed or downloaded. Choose another voice from the list, then start again.")


def test_retired_lookups_name_only_removed_voices():
    assert vr.retired_voice_label(backend="qwen3", voice_id="qwen3-someone") == "Qwen3-TTS - qwen3-someone"
    for label in (vr.DEFAULT_VOICE_LABEL, "OmniVoice - Female 1", "Chatterbox - Male 1", "Qwen3 - Female 9", ""):
        assert vr.retired_voice_label(label=label) is None
    for key in (("omnivoice", "omnivoice-female-1"), ("chatterbox", "chatterbox-female-1"), ("edge", "qwen3-aiden")):
        assert vr.retired_voice_label(backend=key[0], voice_id=key[1]) is None
    assert vr.retired_voice_label() is None
    assert vr.unavailable_voice_message("No such voice") == (
        "The selected voice is not in the voice list. Choose a voice, then start again.")


def test_a_registered_voice_may_not_reuse_a_removed_identity_or_label():
    from dataclasses import replace

    voices = list(vr.VOICES)
    omni = vr.voice_by_key("omnivoice", "omnivoice-female-1")
    by_identity = voices + [replace(omni, backend="qwen3", voice_id="qwen3-female-1", display_label="New voice")]
    assert any("qwen3/qwen3-female-1: this identity belongs to a removed voice" in p
               for p in vr.registry_problems(by_identity)), vr.registry_problems(by_identity)
    by_engine = voices + [replace(omni, backend="qwen3", voice_id="qwen3-new", display_label="New voice")]
    assert any("qwen3/qwen3-new: this identity belongs to a removed voice" in p for p in vr.registry_problems(by_engine))
    by_label = [replace(v, display_label="Qwen3 - Female 1") if v.key == omni.key else v for v in voices]
    assert any("omnivoice/omnivoice-female-1: the display label 'Qwen3 - Female 1' was a removed voice's" in p
               for p in vr.registry_problems(by_label)), vr.registry_problems(by_label)
    with pytest.raises(vr.VoiceRegistryError, match="removed voice"):
        vr.check_registry(by_label)
    assert vr.registry_problems(voices) == []  # the shipped roster reuses nothing
