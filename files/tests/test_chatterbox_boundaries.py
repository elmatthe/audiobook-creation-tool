"""v0.6.1 Plan 4 — the registry preservation gate and the phase boundary.

Phase 8 widened the ``BACKEND`` literal and added an engine module. Phase 9 added
the listening-evaluation mode to ``generate_voice_samples.py``. Phase 10 — after
the maintainer listened to all four evaluation outputs on 2026-08-15 and approved
every one of them — registered the four approved rows and taught the TTS panel a
three-way backend dispatch.

**The boundary these tests draw now sits after Phase 10.** Two guards were
retargeted rather than deleted, and the distinction matters:

* the registry is no longer asserted to hold *twelve* rows, because four approved
  rows were legitimately appended. What survives, and is asserted here in more
  detail than before, is that **the original twelve are untouched** — every field
  of every row, in the original order, as the first twelve of sixteen;
* ``epub2tts_gui.py`` left the "no Chatterbox may appear here" list, because
  integrating the approved voices into the one unified queue is precisely what
  Phase 10 was authorized to do. The four modules still on that list —
  ``epub2tts_edge/runner.py``, ``batch_convert.py``, ``kokoro_synth.py`` and
  ``pdf_extractor.py`` — are the ones adding a third engine must **not** have
  touched, and they remain guarded.

The panel-side contract that replaced the retired guard is asserted in full by
``test_chatterbox_integration.py``; nothing was dropped without a stronger
replacement.

The **Phase 10 remediation** retargeted a third guard for the same reason. The
sample generator's ordinary mode used to be asserted free of the word
``chatterbox`` entirely — a claim that was only true while no Chatterbox voice was
registered. It now dispatches on ``VoiceEntry.backend`` like the panel does, so
that assertion was replaced by two: one proving the Phase 9 *listening evaluation*
is still reachable only behind ``--chatterbox-eval``, and one proving ordinary mode
really does branch on the backend rather than treating "not Kokoro" as Edge.

The twelve pre-existing ``VoiceEntry`` rows are asserted by value — every field of
every row — because a count check would pass a silently edited preset.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

#: macOS P4C: this suite tests the Chatterbox engine as Windows offers it; on a Mac it runs through the engine policy's
#: platform seam (conftest ``windows_engine_policy``), never as Windows-native evidence. A Mac's own roster
#: and refusals are pinned in test_engine_policy.py.
# v0.8.2 Phase 5D: the model runs in the Chatterbox worker; these tests stub it, so the worker's own adapter
# runs in-process (conftest ``chatterbox_in_process_worker``).
pytestmark = pytest.mark.usefixtures("windows_engine_policy", "chatterbox_in_process_worker")

from tts import voice_registry  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TTS_DIR = REPO_ROOT / "scripts" / "tts"


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


# --------------------------------------------------------------------------- #
# The backend literal is widened — and only widened
# --------------------------------------------------------------------------- #
def test_the_backend_literal_admits_chatterbox_and_omnivoice():
    import typing

    # v0.8.0 Phase 2 widened it once more, for OmniVoice; v0.9.0 P01-C removed the v0.6.7 "qwen3" backend with its
    # engine (owner decision). Nothing else was removed or renamed.
    assert set(typing.get_args(voice_registry.BACKEND)) == {"edge", "kokoro", "chatterbox", "omnivoice"}


def test_a_chatterbox_preset_helper_exists_beside_the_other_two():
    assert callable(voice_registry._chatterbox_preset)
    assert callable(voice_registry._edge_preset)
    assert callable(voice_registry._kokoro_preset)


def test_the_chatterbox_preset_carries_the_same_gui_field_names():
    preset = voice_registry._chatterbox_preset()
    reference = voice_registry._kokoro_preset()
    assert set(preset) == set(reference)


def test_the_chatterbox_preset_disables_edge_chunk_trimming():
    """Trimming is an Edge-only artefact fix; local engines must not inherit it."""
    assert voice_registry._chatterbox_preset()["trim_edge_chunks"] is False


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

#: The complete registry order: five Edge, nine Kokoro, six Chatterbox, then six OmniVoice appended after every earlier
#: row (v0.8.0 Phase 2). (The eight Qwen3 rows v0.6.7 CP6 appended between them were removed in v0.9.0 P01-C.)
REGISTRY_ORDER = [
    "en-US-SteffanNeural", "en-US-AndrewNeural", "en-US-AriaNeural", "en-US-AvaNeural", "en-US-JennyNeural",
    "af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma", "bm_george", "bm_daniel",
    "chatterbox-female-1", "chatterbox-female-2", "chatterbox-male-1", "chatterbox-male-2",
    "chatterbox-male-3", "chatterbox-male-4",
    "omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
    "omnivoice-male-3", "omnivoice-male-4",
]


def _by_id(voice_id):
    return next(v for v in voice_registry.VOICES if v.voice_id == voice_id)


def test_the_ten_pre_existing_rows_are_all_still_present_in_their_original_relative_order():
    """Phase 10 appended; v0.6.5 Phase 2 removed two multilingual Edge rows and appended Male 3 and Male 4;
    v0.6.7 Decision B then added four Kokoro rows INSIDE the Kokoro block. None of that displaced, re-ordered or
    replaced an original row: the ten are identified by voice id, still in their original order. v0.8.0 appended six
    OmniVoice rows after all of them, and v0.9.0 P01-C removed the eight Qwen3 rows (26 in all)."""
    assert len(voice_registry.VOICES) == 26
    original = [expected[1] for expected in EXPECTED_VOICES]
    assert [v.voice_id for v in voice_registry.VOICES if v.voice_id in original] == original


def test_decision_b_adds_exactly_four_kokoro_rows_inside_the_kokoro_block():
    ids = [v.voice_id for v in voice_registry.VOICES]
    assert ids == REGISTRY_ORDER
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
    """Everything the engines read is still exactly what Phase 8 froze.

    The ``display_label`` column carries the wording the maintainer specified in
    Phase 13A.3, which explicitly supersedes the drop's byte-identical-label
    constraint. That is the *only* column the rename was allowed to touch, so the
    backend, the voice id, the group and the whole timing preset are still
    asserted here value for value.
    """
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


def test_exactly_six_chatterbox_rows_exist_and_all_sit_after_the_edge_and_kokoro_rows():
    """Closed at four by drop §5.7, then six after Male 3 and Male 4's final
    Phase 2 approval; none of them displaced a row, and Decision B left all six untouched."""
    chatterbox = [v for v in voice_registry.VOICES if v.backend == "chatterbox"]
    assert len(chatterbox) == 6
    assert voice_registry.VOICES[14:20] == chatterbox  # the six OmniVoice rows come after them, never between


def test_the_six_omnivoice_rows_are_appended_after_every_earlier_row_and_never_confused_with_chatterbox():
    """Ported from the eight Qwen3 rows' test (that engine was removed in v0.9.0 P01-C; its rows are gone, as
    ``test_voice_labels`` section 11 pins): the other cloned engine's six rows sit after the Chatterbox block, in their
    own identified group, and share no id or label with a Chatterbox clone of the same speaker."""
    omnivoice = [v for v in voice_registry.VOICES if v.backend == "omnivoice"]
    chatterbox = [v for v in voice_registry.VOICES if v.backend == "chatterbox"]
    assert voice_registry.VOICES[20:] == omnivoice and len(omnivoice) == 6
    assert not [v for v in voice_registry.VOICES if v.backend == "qwen3"]
    assert [(v.voice_id, v.display_label) for v in omnivoice] == [
        ("omnivoice-female-1", "OmniVoice - Female 1"), ("omnivoice-female-2", "OmniVoice - Female 2"),
        ("omnivoice-male-1", "OmniVoice - Male 1"), ("omnivoice-male-2", "OmniVoice - Male 2"),
        ("omnivoice-male-3", "OmniVoice - Male 3"), ("omnivoice-male-4", "OmniVoice - Male 4")]
    assert {v.group_label for v in omnivoice} == {voice_registry.OMNIVOICE_GROUP_LABEL}
    assert voice_registry.OMNIVOICE_GROUP_LABEL != voice_registry.CHATTERBOX_GROUP_LABEL  # a separate, identified group
    assert all(v.timing_preset == voice_registry._omnivoice_preset() for v in omnivoice)
    # Independent of Chatterbox: no OmniVoice id or label equals a Chatterbox one, so dispatch cannot confuse them.
    assert not {v.voice_id for v in omnivoice} & {v.voice_id for v in chatterbox}
    assert not {v.display_label for v in omnivoice} & {v.display_label for v in chatterbox}


def test_the_em_dash_labels_this_drop_proposed_are_not_what_was_registered():
    """§5.7 proposed em dashes; the maintainer approved ASCII hyphens instead."""
    for label in ("Chatterbox — Female 1", "Chatterbox — Female 2",
                  "Chatterbox — Male 1", "Chatterbox — Male 2"):
        assert voice_registry.get_voice(label) is None


def test_the_registry_source_declares_exactly_the_rows_it_should():
    """Belt and braces: an AST check, so a stray or duplicated row cannot creep in."""
    tree = _tree(TTS_DIR / "voice_registry.py")
    rows = [n for n in ast.walk(tree)
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "VoiceEntry"]
    assert len(rows) == 26
    backends = [next(k.value.value for k in row.keywords if k.arg == "backend")
                for row in rows]
    assert backends[:5] == ["edge"] * 5
    assert backends[5:14] == ["kokoro"] * 9
    assert backends[14:20] == ["chatterbox"] * 6
    assert backends[20:] == ["omnivoice"] * 6


# --------------------------------------------------------------------------- #
# The phase boundary — the engines themselves were never edited
# --------------------------------------------------------------------------- #
#
# ``epub2tts_gui.py`` left this list at Phase 10, which was authorized to add the
# GUI dispatch. Everything else here is an engine or an engine's runner: adding a
# third backend must not have reached into any of them, and that is still true.
UNTOUCHED_BY_CHATTERBOX = [
    "epub2tts_edge/runner.py",
    "batch_convert.py",
    "kokoro_synth.py",
    "pdf_extractor.py",
]


@pytest.mark.parametrize("filename", UNTOUCHED_BY_CHATTERBOX)
def test_no_chatterbox_dispatch_was_added_to_an_existing_tts_module(filename):
    tree = _tree(TTS_DIR / filename)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported.update(f"{node.module}.{a.name}" for a in node.names)
    assert not any("chatterbox" in name for name in imported), \
        f"{filename} imports the Chatterbox engine — engines stay untouched"


@pytest.mark.parametrize("filename", UNTOUCHED_BY_CHATTERBOX)
def test_no_existing_tts_module_names_a_chatterbox_symbol(filename):
    tree = _tree(TTS_DIR / filename)
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    names |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names |= {n.value for n in ast.walk(tree)
              if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert not any("chatterbox" in str(n).lower() for n in names), \
        f"{filename} references Chatterbox — engines stay untouched"


def test_the_phase_nine_evaluation_folder_stays_out_of_the_repository():
    """Phase 9 creates it locally; git must never see it or anything inside it."""
    import subprocess

    eval_dir = (REPO_ROOT / "files" / "test-for-manual-listen-elmatthe"
                / "chatterbox-eval")
    checked = subprocess.run(
        ["git", "check-ignore", "-q", str(eval_dir / "chatterbox-female-1.wav")],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert checked.returncode == 0, "the evaluation folder is not gitignored"


def _sample_generator_main() -> tuple[str, ast.FunctionDef]:
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    tree = _tree(TTS_DIR / "generate_voice_samples.py")
    main = next(n for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    return src, main


def _sample_generator_synthesize_for_voice() -> tuple[str, ast.FunctionDef]:
    """The one place ordinary per-voice backend dispatch lives (v0.6.5 Phase 1
    remediation): both ``main()``'s ordinary loop and ``--quality-suite``
    call this shared function, so there is exactly one seam to guard."""
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    tree = _tree(TTS_DIR / "generate_voice_samples.py")
    fn = next(n for n in tree.body
              if isinstance(n, ast.FunctionDef) and n.name == "_synthesize_for_voice")
    return src, fn


def _sample_generator_main_split() -> tuple[str, str]:
    """``main()`` cut in two: the ``--chatterbox-eval`` branch, and everything else."""
    src, main = _sample_generator_main()
    gated = [branch for branch in ast.walk(main)
             if isinstance(branch, ast.If)
             and "chatterbox_eval" in ast.get_source_segment(src, branch.test)]
    assert len(gated) == 1, "the Chatterbox evaluation is not gated behind its flag"
    inside = ast.get_source_segment(src, gated[0])
    outside = ast.get_source_segment(src, main).replace(inside, "")
    return inside, outside


def test_the_listening_evaluation_reaches_chatterbox_only_behind_its_own_flag():
    """Phase 9's *evaluation* is opt-in: an ordinary sample refresh must not run it.

    **Migrated by the Phase 10 remediation, not weakened.** This guard used to
    assert the far broader "the word ``chatterbox`` appears nowhere in ``main()``
    outside the flag branch". That was true only while no Chatterbox voice was
    registered. Phase 10 registered four, so ordinary mode must now reach the
    Chatterbox *engine* — while the four-WAV listening evaluation stays exactly as
    isolated as it was. The replacement therefore names the evaluation's own
    symbols instead of the engine's, and is paired with the positive test below,
    which proves ordinary mode really does dispatch on the backend. Behavioural
    proof of both halves lives in ``test_chatterbox_evaluation.py`` section R.
    """
    inside, outside = _sample_generator_main_split()

    assert "run_chatterbox_evaluation" in inside
    for evaluation_only in ("run_chatterbox_evaluation",
                            "_report_chatterbox_evaluation",
                            "CHATTERBOX_EVAL_TEXT",
                            "CHATTERBOX_EVAL_VOICE_IDS",
                            "CHATTERBOX_EVAL_SUBDIR",
                            "_chatterbox_eval_dir",
                            "synthesize_text_to_wav",
                            ".wav"):
        assert evaluation_only not in outside, (
            f"ordinary sample generation reaches {evaluation_only!r} — the Phase 9 "
            "listening evaluation must stay behind --chatterbox-eval")


def test_ordinary_sample_generation_dispatches_on_the_voice_row_backend():
    """The replacement for the half of the old guard that went stale.

    The regression the remediation fixed was structural: "kokoro -> Kokoro,
    everything else -> Edge" silently reclassified the four newly registered
    Chatterbox rows as Edge. Every branch must compare ``VoiceEntry.backend``
    against a named backend, so there is no "everything else" to fall into.

    v0.6.5 Phase 1 moved this dispatch out of ``main()`` into the shared
    ``_synthesize_for_voice`` (both ``main()`` and ``--quality-suite`` call
    it), so the guard now targets that function directly.
    """
    src, fn = _sample_generator_synthesize_for_voice()

    compared: list[str] = []
    for node in ast.walk(fn):
        if not isinstance(node, ast.Compare):
            continue
        left = node.left
        if not (isinstance(left, ast.Attribute) and left.attr == "backend"):
            continue
        compared.extend(c.value for c in node.comparators
                        if isinstance(c, ast.Constant) and isinstance(c.value, str))

    assert set(compared) == {"edge", "kokoro", "chatterbox", "omnivoice"}, (
        "ordinary sample dispatch does not test all four backends by name")

    body = ast.get_source_segment(src, fn)
    assert "chatterbox_synth" in body, (
        "the ordinary Chatterbox branch does not reach the engine module")
    assert "_synthesize_omnivoice" in body, "the OmniVoice branch does not reach its production-path route (v0.8.0)"
    assert "edge_tts" in body and "kokoro_synth" in body
    assert "qwen3" not in body.lower(), "v0.9.0 P01-C: the removed Qwen3 branch is gone, not left as a dead route"


def test_the_ordinary_chatterbox_branch_is_not_the_edge_branch():
    """A Chatterbox voice_id posted to the Edge service is exactly the old bug."""
    src, fn = _sample_generator_synthesize_for_voice()

    edge_calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)
                  and isinstance(n.func, ast.Attribute)
                  and n.func.attr == "Communicate"]
    assert len(edge_calls) == 1, "the Edge sample call is no longer a single seam"

    # An if/elif chain nests, so several ``If`` nodes contain the call; the one
    # that actually guards it is the innermost, i.e. the smallest subtree.
    enclosing = [n for n in ast.walk(fn) if isinstance(n, ast.If)
                 and edge_calls[0] in list(ast.walk(n))]
    branch = min(enclosing, key=lambda n: len(list(ast.walk(n))))
    assert isinstance(branch.test, ast.Compare)
    assert isinstance(branch.test.left, ast.Attribute)
    assert branch.test.left.attr == "backend"
    assert [c.value for c in branch.test.comparators] == ["edge"], (
        "the Edge sample branch is not guarded by backend == 'edge'")
    assert "chatterbox" not in ast.get_source_segment(src, branch).lower()


# --------------------------------------------------------------------------- #
# Bundled references are the only tracked assets; originals stay local
# --------------------------------------------------------------------------- #
def _ignored(relative: str) -> bool:
    """``git check-ignore --no-index``: the rules alone decide, whether or not the path is tracked today."""
    import subprocess

    done = subprocess.run(["git", "check-ignore", "--no-index", "-q", "--", relative], cwd=REPO_ROOT)
    assert done.returncode in (0, 1), relative
    return done.returncode == 0


@pytest.mark.parametrize("stem", ["Female-1", "Female-2", "Male-1", "Male-2", "Male-3", "Male-4"])
@pytest.mark.parametrize("backend", ["chatterbox", "omnivoice"])
def test_original_mp3_is_ignored_and_bundled_wav_is_not(backend, stem):
    """v0.8.0: each engine's six WAVs are re-addable by exact name in that engine's folder; everything else is ignored.

    (Git cannot re-include a file inside an ignored folder, so the rules re-include each engine folder and then ignore
    everything in it again except its six WAVs. The pre-P03A whitelist named ``Female-1.wav``-style files that never
    existed, so the real WAVs matched the ignore rule and stayed tracked only because they were already in the index.)
    """
    from tts import voice_registry as vr

    folder, wav = vr.REFERENCE_FOLDERS[backend], vr.REFERENCE_RECORDINGS[(backend, stem)]
    assert not _ignored(f"files/Cloned-Voice-Uploads/{folder}/{wav}")
    for local_only in (f"files/Chatterbox-Voice-Uploads/{stem}.mp3", f"files/Cloned-Voice-Uploads/{stem}.mp3",
                       f"files/Chatterbox-Voice-Uploads/{wav}", f"files/Chatterbox-Voice-Uploads/{stem}.wav",
                       f"files/Cloned-Voice-Uploads/{stem}.wav", f"files/Cloned-Voice-Uploads/{wav}",
                       f"files/Cloned-Voice-Uploads/{folder}/{stem}.mp3", f"files/Cloned-Voice-Uploads/{folder}/{wav}.bak"):
        assert _ignored(local_only), local_only


def test_nothing_else_placed_in_the_reference_folder_can_be_staged_by_accident():
    for relative in ("files/Cloned-Voice-Uploads/Extra.wav", "files/Cloned-Voice-Uploads/notes.txt",
                     "files/Cloned-Voice-Uploads/Chatterbox - Female 1.wav.bak",
                     "files/Cloned-Voice-Uploads/sub/Chatterbox - Female 1.wav",
                     "files/Cloned-Voice-Uploads/Chatterbox/Extra.wav",
                     "files/Cloned-Voice-Uploads/Chatterbox/sub/Chatterbox - Female 1.wav",
                     "files/Cloned-Voice-Uploads/OmniVoice/Qwen3 - Female 1.wav",
                     "files/Cloned-Voice-Uploads/Qwen3/Chatterbox - Female 1.wav",
                     "files/Cloned-Voice-Uploads/Qwen3/notes.md",
                     # v0.9.0 P01-C: a removed engine's recordings can no longer be staged either
                     *(f"files/Cloned-Voice-Uploads/Qwen3/Qwen3 - {voice}.wav"
                       for voice in ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")),
                     "files/Cloned-Voice-Uploads/Cloned-Voice-Transcripts-Personally-written-and-owner-approved.md",
                     "files/Cloned-Voice-Uploads/Cloned-Voice-Uploads.zip",
                     "files/Chatterbox-Voice-Uploads/anything.json"):
        assert _ignored(relative), relative


def test_the_runtime_data_tree_holding_derivatives_is_ignored():
    ignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "files/runtime-data/" in ignore


def test_exactly_twelve_canonical_wavs_and_no_runtime_data_are_tracked():
    import subprocess
    from tts import chatterbox_synth as cbx

    tracked = subprocess.run(
        ["git", "ls-files", "files/Cloned-Voice-Uploads/", "files/Chatterbox-Voice-Uploads/", "files/runtime-data/"],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    )
    expected = {f"files/Cloned-Voice-Uploads/{engine}/{engine} - {stem}.wav" for engine in ("Chatterbox", "OmniVoice")
                for stem in ["Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4"]}
    assert set(tracked.stdout.splitlines()) == expected  # and nothing loose, nothing at the pre-v0.7.0 path
    assert {cbx.reference_source_path(v.voice_id).relative_to(REPO_ROOT).as_posix()
            for v in cbx.REFERENCE_VOICES.values()} == {e for e in expected if "/Chatterbox/" in e}


def test_all_bundled_references_have_the_bound_hash_and_canonical_pcm_metadata():
    import hashlib
    import wave
    from tts import chatterbox_synth as cbx

    for voice in cbx.REFERENCE_VOICES.values():
        path = cbx.reference_source_path(voice.voice_id)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == voice.source_sha256
        with wave.open(str(path), "rb") as audio:
            assert audio.getcomptype() == "NONE"
            assert audio.getsampwidth() == 2
            assert audio.getnchannels() == 1
            # v0.8.0: the owner's new Chatterbox recordings are 44.1 kHz and 7.5-10.9 s long (the engine decodes them to
            # its own 24 kHz window); Chatterbox needs more than 5 seconds.
            assert audio.getframerate() == 44100
            assert cbx.REFERENCE_MIN_SECONDS < audio.getnframes() / audio.getframerate() < cbx.REFERENCE_WINDOW_SECONDS
