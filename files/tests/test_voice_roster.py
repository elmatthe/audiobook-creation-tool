"""The retained voice roster, asserted by value (v0.9.0 P01-D).

Relocated from ``test_chatterbox_boundaries.py`` when Chatterbox Turbo was removed: that module also held the
registry-preservation gate for every *other* voice, and the gate outlives the engine it was written beside. The ten
original Edge and Kokoro rows are asserted by value -- every field of every row -- because a count check would pass a
silently edited preset; Decision B's four Kokoro rows, the six OmniVoice rows and the exact 20-row order are pinned too.

The engines that left are pinned elsewhere: their identities are refused by ``test_voice_labels`` section 11 and
``test_engine_policy`` (never resolved, offered or reused).

Also here: the bundled reference-asset rules (``.gitignore``), which used to be asserted beside the Chatterbox
recordings. Only OmniVoice's six recordings may be tracked; a Chatterbox or Qwen3 folder an earlier checkout left
behind is ignored whole.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

import source_probe

from act.features.tts import voices as voice_registry

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
#: The registry module (P04-B/C: moved from scripts/tts/voice_registry.py).
REGISTRY_SOURCE = REPO_ROOT / "src" / "act" / "features" / "tts" / "voices.py"

# --------------------------------------------------------------------------- #
# The ten existing rows, asserted by value
#
# v0.6.5 Phase 2 removed the two multilingual Edge rows (Andrew/Ava
# Multilingual) from the registry per the plan's final voice inventory
# (Section 3); this table follows. Ordinary Andrew and Ava are unaffected.
#
# v0.7.0 P01B (owner decision Q1, no closing pause): the five Kokoro rows' end_pause
# is now "0" -- the only value that moved; every other millisecond is unchanged.
# v0.7.0 P01C: the five Edge rows' end_pause "3000" -> "0" in the same way; their
# sentence, paragraph, title and chapter values are unchanged.
# --------------------------------------------------------------------------- #
EXPECTED_VOICES = [
    ("edge", "en-US-SteffanNeural", "Edge Male - Steffan (en-US)",
     "Microsoft Edge TTS — English (US)",
     {"sentencepause": "800", "paragraphpause": "850", "title_ms": "1200",
      "chapter_ms": "2000", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": True, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("edge", "en-US-AndrewNeural", "Edge Male - Andrew (en-US)",
     "Microsoft Edge TTS — English (US)",
     {"sentencepause": "820", "paragraphpause": "870", "title_ms": "1200",
      "chapter_ms": "2000", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": True, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("edge", "en-US-AriaNeural", "Edge Female - Aria (en-US)",
     "Microsoft Edge TTS — English (US)",
     {"sentencepause": "780", "paragraphpause": "830", "title_ms": "1200",
      "chapter_ms": "2000", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": True, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("edge", "en-US-AvaNeural", "Edge Female - Ava (en-US)",
     "Microsoft Edge TTS — English (US)",
     {"sentencepause": "780", "paragraphpause": "830", "title_ms": "1200",
      "chapter_ms": "2000", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": True, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("edge", "en-US-JennyNeural", "Edge Female - Jenny (en-US)",
     "Microsoft Edge TTS — English (US)",
     {"sentencepause": "750", "paragraphpause": "800", "title_ms": "1200",
      "chapter_ms": "2000", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": True, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("kokoro", "af_heart", "Kokoro Female (Default) - Heart (en-US)",
     "Kokoro Local AI — American English",
     {"sentencepause": "600", "paragraphpause": "700", "title_ms": "1000",
      "chapter_ms": "1800", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": False, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("kokoro", "af_bella", "Kokoro Female - Bella (en-US)",
     "Kokoro Local AI — American English",
     {"sentencepause": "620", "paragraphpause": "700", "title_ms": "1000",
      "chapter_ms": "1800", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": False, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("kokoro", "am_michael", "Kokoro Male - Michael (en-US)",
     "Kokoro Local AI — American English",
     {"sentencepause": "580", "paragraphpause": "700", "title_ms": "1000",
      "chapter_ms": "1800", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": False, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("kokoro", "bf_emma", "Kokoro Female - Emma (en-UK)",
     "Kokoro Local AI — British English",
     {"sentencepause": "640", "paragraphpause": "700", "title_ms": "1000",
      "chapter_ms": "1800", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": False, "rate": "+0%", "kokoro_speed": "1.0"}),
    ("kokoro", "bm_george", "Kokoro Male - George (en-UK)",
     "Kokoro Local AI — British English",
     {"sentencepause": "600", "paragraphpause": "700", "title_ms": "1000",
      "chapter_ms": "1800", "end_pause": "0", "trim_dbfs": "-58",
      "trim_edge_chunks": False, "rate": "+0%", "kokoro_speed": "1.0"}),
]


#: The four Kokoro voices the owner added in Decision B (2026-10-19), as (voice id, label, group). Each sits inside the
#: Kokoro block next to its language siblings; none is tuned (all take the shared neutral preset unmodified).
DECISION_B_KOKORO = [
    ("am_fenrir", "Kokoro Male - Fenrir (en-US)", "Kokoro Local AI — American English"),
    ("am_puck", "Kokoro Male - Puck (en-US)", "Kokoro Local AI — American English"),
    ("am_onyx", "Kokoro Male - Onyx (en-US)", "Kokoro Local AI — American English"),
    ("bm_daniel", "Kokoro Male - Daniel (en-UK)", "Kokoro Local AI — British English"),
]


#: The complete registry order: five Edge, nine Kokoro, then the six OmniVoice rows appended after every earlier row
#: (v0.8.0 Phase 2). (The eight Qwen3 rows v0.6.7 CP6 appended were removed in v0.9.0 P01-C, and the six Chatterbox
#: Turbo rows between Kokoro and OmniVoice in P01-D.)
REGISTRY_ORDER = [
    "en-US-SteffanNeural", "en-US-AndrewNeural", "en-US-AriaNeural", "en-US-AvaNeural", "en-US-JennyNeural",
    "af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma", "bm_george", "bm_daniel",
    "omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
    "omnivoice-male-3", "omnivoice-male-4",
]


def _by_id(voice_id):
    return next(v for v in voice_registry.VOICES if v.voice_id == voice_id)


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


# --------------------------------------------------------------------------- #
# The roster
# --------------------------------------------------------------------------- #
def test_the_registry_is_exactly_the_twenty_retained_voices_in_order():
    assert [v.voice_id for v in voice_registry.VOICES] == REGISTRY_ORDER
    assert {v.backend for v in voice_registry.VOICES} == {"edge", "kokoro", "omnivoice"}


def test_the_backend_literal_names_exactly_the_three_retained_engines():
    import typing

    assert set(typing.get_args(voice_registry.BACKEND)) == {"edge", "kokoro", "omnivoice"}
    assert voice_registry.BACKENDS == ("edge", "kokoro", "omnivoice")


def test_the_local_presets_share_the_edge_preset_s_field_names_and_never_trim_edge_chunks():
    """Trimming is an Edge-only artefact fix; local engines must not inherit it (asserted for Chatterbox's preset until
    v0.9.0 P01-D; the same holds for the two local presets left)."""
    reference = set(voice_registry._edge_preset())
    for preset in (voice_registry._kokoro_preset(), voice_registry._omnivoice_preset()):
        assert set(preset) == reference
        assert preset["trim_edge_chunks"] is False


def test_the_ten_original_rows_are_all_still_present_in_their_original_relative_order():
    """Decision B added four Kokoro rows INSIDE the Kokoro block, v0.8.0 appended six OmniVoice rows, and v0.9.0 removed
    the Qwen3 (P01-C) and Chatterbox Turbo (P01-D) rows. None of that displaced, re-ordered or replaced an original row:
    the ten are identified by voice id, still in their original order."""
    assert len(voice_registry.VOICES) == 20
    original = [expected[1] for expected in EXPECTED_VOICES]
    assert [v.voice_id for v in voice_registry.VOICES if v.voice_id in original] == original


def test_decision_b_adds_exactly_four_kokoro_rows_inside_the_kokoro_block():
    kokoro = [v for v in voice_registry.VOICES if v.backend == "kokoro"]
    assert len(kokoro) == 9
    assert [v.voice_id for v in voice_registry.VOICES[5:14]] == [v.voice_id for v in kokoro]  # one contiguous block
    for (voice_id, label, group), entry in zip(DECISION_B_KOKORO, [_by_id(i) for i, *_ in DECISION_B_KOKORO]):
        assert (entry.backend, entry.voice_id, entry.display_label, entry.group_label) == ("kokoro", voice_id, label, group)
        assert entry.timing_preset == voice_registry._kokoro_preset(speed=1.0)  # neutral, unmodified, untuned
        assert entry.timing_preset["kokoro_speed"] == "1.0"
    for _voice_id, label, _group in DECISION_B_KOKORO:
        assert label.startswith("Kokoro Male - ") and label.endswith(("(en-US)", "(en-UK)"))


@pytest.mark.parametrize("index,expected", list(enumerate(EXPECTED_VOICES)))
def test_each_existing_voice_row_keeps_its_engine_identity_and_timing(index, expected):
    """Everything the engines read is still exactly what was approved: the backend, the voice id, the label (the
    maintainer's Phase 13A.3 wording), the group and the whole timing preset, value for value."""
    backend, voice_id, display, group, preset = expected
    entry = _by_id(voice_id)
    assert entry.backend == backend
    assert entry.voice_id == voice_id
    assert entry.display_label == display
    assert entry.group_label == group
    assert entry.timing_preset == preset


def test_the_default_voice_is_still_steffan():
    assert voice_registry.DEFAULT_VOICE_LABEL == "Edge Male - Steffan (en-US)"
    assert voice_registry.DEFAULT_VOICE_LABEL == voice_registry.VOICES[0].display_label


def test_the_dropdown_still_opens_with_the_same_edge_labels_and_keeps_the_ten_in_order():
    labels = voice_registry.display_labels()
    assert labels[:5] == [v[2] for v in EXPECTED_VOICES[:5]]
    original = [v[2] for v in EXPECTED_VOICES]
    assert [label for label in labels if label in original] == original


def test_the_six_omnivoice_rows_are_appended_after_every_earlier_row_in_their_own_group():
    omnivoice = [v for v in voice_registry.VOICES if v.backend == "omnivoice"]
    assert voice_registry.VOICES[14:] == omnivoice and len(omnivoice) == 6
    assert [(v.voice_id, v.display_label) for v in omnivoice] == [
        ("omnivoice-female-1", "OmniVoice - Female 1"), ("omnivoice-female-2", "OmniVoice - Female 2"),
        ("omnivoice-male-1", "OmniVoice - Male 1"), ("omnivoice-male-2", "OmniVoice - Male 2"),
        ("omnivoice-male-3", "OmniVoice - Male 3"), ("omnivoice-male-4", "OmniVoice - Male 4")]
    assert {v.group_label for v in omnivoice} == {voice_registry.OMNIVOICE_GROUP_LABEL}
    assert all(v.timing_preset == voice_registry._omnivoice_preset() for v in omnivoice)
    # No removed engine's row, identity or label survives (their refusal: test_voice_labels section 11).
    assert not [v for v in voice_registry.VOICES if v.backend in ("qwen3", "chatterbox")]
    assert not {v.display_label for v in omnivoice} & set(voice_registry.RETIRED_VOICES.values())


def test_the_registry_source_declares_exactly_the_rows_it_should():
    """Belt and braces: an AST check, so a stray or duplicated row cannot creep in."""
    tree = _tree(REGISTRY_SOURCE)
    rows = [n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "VoiceEntry"]
    assert len(rows) == 20
    backends = [next(k.value.value for k in row.keywords if k.arg == "backend")
                for row in rows]
    assert backends[:5] == ["edge"] * 5
    assert backends[5:14] == ["kokoro"] * 9
    assert backends[14:] == ["omnivoice"] * 6


# --------------------------------------------------------------------------- #
# Bundled references are the only tracked assets; originals stay local
# --------------------------------------------------------------------------- #
def _ignored(relative: str) -> bool:
    """``git check-ignore --no-index``: the rules alone decide, whether or not the path is tracked today."""
    done = subprocess.run(["git", "check-ignore", "--no-index", "-q", "--", relative], cwd=REPO_ROOT)
    assert done.returncode in (0, 1), relative
    return done.returncode == 0


@pytest.mark.parametrize("stem", ["Female-1", "Female-2", "Male-1", "Male-2", "Male-3", "Male-4"])
def test_original_mp3_is_ignored_and_bundled_wav_is_not(stem):
    """Each of OmniVoice's six WAVs is re-addable by exact name in its folder; everything else is ignored.

    (The rules ignore everything in the engine's resource folder and then re-include its six WAVs by exact name.)
    P04-B/C moved the bundled recordings to ``src/act/resources/voices/omnivoice/``; their pre-move place under
    ``files/Cloned-Voice-Uploads/`` is local-only now, like every owner recording there and in the pre-v0.7.0
    ``files/Chatterbox-Voice-Uploads/`` folder.
    """
    folder, wav = voice_registry.REFERENCE_FOLDERS["omnivoice"], voice_registry.REFERENCE_RECORDINGS[("omnivoice", stem)]
    bundled = "/".join(voice_registry.reference_recording_parts("omnivoice", f"omnivoice-{stem.lower()}"))
    assert bundled == f"src/act/resources/voices/{folder.lower()}/{wav}"
    assert not _ignored(bundled)
    resources = "/".join((*voice_registry.REFERENCE_DIRECTORY, folder.lower()))
    for local_only in (f"files/Chatterbox-Voice-Uploads/{stem}.mp3", f"files/Cloned-Voice-Uploads/{stem}.mp3",
                       f"files/Chatterbox-Voice-Uploads/{wav}", f"files/Chatterbox-Voice-Uploads/{stem}.wav",
                       f"files/Cloned-Voice-Uploads/{stem}.wav", f"files/Cloned-Voice-Uploads/{wav}",
                       f"files/Cloned-Voice-Uploads/{folder}/{stem}.mp3", f"files/Cloned-Voice-Uploads/{folder}/{wav}.bak",
                       f"files/Cloned-Voice-Uploads/{folder}/{wav}",
                       f"{resources}/{stem}.mp3", f"{resources}/{wav}.bak", f"{resources}/{stem}.wav"):
        assert _ignored(local_only), local_only


def test_nothing_else_placed_in_the_reference_folder_can_be_staged_by_accident():
    for relative in ("files/Cloned-Voice-Uploads/Extra.wav", "files/Cloned-Voice-Uploads/notes.txt",
                     "files/Cloned-Voice-Uploads/OmniVoice - Female 1.wav.bak",
                     "files/Cloned-Voice-Uploads/sub/OmniVoice - Female 1.wav",
                     "files/Cloned-Voice-Uploads/OmniVoice/Extra.wav",
                     "files/Cloned-Voice-Uploads/OmniVoice/sub/OmniVoice - Female 1.wav",
                     "files/Cloned-Voice-Uploads/OmniVoice/Qwen3 - Female 1.wav",
                     "files/Cloned-Voice-Uploads/OmniVoice/Chatterbox - Female 1.wav",
                     "files/Cloned-Voice-Uploads/Qwen3/notes.md",
                     # v0.9.0 P01-C and P01-D: a removed engine's recordings can no longer be staged either
                     *(f"files/Cloned-Voice-Uploads/{engine}/{engine} - {voice}.wav"
                       for engine in ("Qwen3", "Chatterbox")
                       for voice in ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")),
                     "files/Cloned-Voice-Uploads/Cloned-Voice-Transcripts-Personally-written-and-owner-approved.md",
                     "files/Cloned-Voice-Uploads/Cloned-Voice-Uploads.zip",
                     # P04-B/C R3: the owner's pre-v0.7.0 recordings stay ignored whole (the migration had dropped
                     # this rule with the retired engine's folder; restored).
                     "files/Chatterbox-Voice-Uploads/anything.json",
                     "files/Chatterbox-Voice-Uploads/Female-1.mp3",
                     "files/Chatterbox-Voice-Uploads/sub/OmniVoice - Female 1.wav",
                     # and nothing else can be staged beside the six bundled WAVs in their resource folder
                     "src/act/resources/voices/omnivoice/Extra.wav",
                     "src/act/resources/voices/omnivoice/notes.txt",
                     "src/act/resources/voices/omnivoice/sub/OmniVoice - Female 1.wav",
                     "src/act/resources/voices/omnivoice/Qwen3 - Female 1.wav"):
        assert _ignored(relative), relative


def test_the_runtime_data_tree_holding_derivatives_is_ignored():
    ignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "files/runtime-data/" in ignore


def test_exactly_the_six_omnivoice_wavs_and_no_runtime_data_are_tracked():
    def tracked(*paths: str) -> set[str]:
        done = subprocess.run(["git", "ls-files", *paths], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
        return set(done.stdout.splitlines())

    expected = {f"src/act/resources/voices/omnivoice/OmniVoice - {stem}.wav"
                for stem in ["Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4"]}
    assert tracked("src/act/resources/voices/") == expected  # and nothing loose beside them
    # nothing at the pre-move or pre-v0.7.0 places and no runtime data (P04-B/C moved the six out of files/)
    assert tracked("files/Cloned-Voice-Uploads/", "files/Chatterbox-Voice-Uploads/", "files/runtime-data/") == set()


def test_the_registry_imports_no_engine_module():
    """Registration is data: it must not drag an engine or torch in at import time. The engine registry
    (``tts.engines``, standard library only) is the one piece of ``tts`` it may name: BACKENDS is derived from it."""
    tree = _tree(REGISTRY_SOURCE)
    # P04-B/C R3: every act.* import reads as the package it came from (source_probe.legacy_root), so "nothing of tts
    # but the engine registry" still discriminates inside the package.
    imported = {name for node in ast.walk(tree) for name in source_probe.imported_modules(node)}
    assert not any(((source_probe.legacy_root(name) == "tts" or name.startswith("act.features.tts"))
                    and name != "act.runtime.engines")
                   or name.split(".")[0] in {"torch", "kokoro", "omnivoice", "chatterbox"} for name in imported), imported
