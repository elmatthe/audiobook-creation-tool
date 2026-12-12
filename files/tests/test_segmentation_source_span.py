"""v0.6.5 Phase 4 — source-span coverage and false-boundary evidence.

Phase 4's charter (plan Section 7 / Section 15) is to *prove* that every
current segmentation path preserves its source text exactly (no omission,
duplication or reordering) and to document, mechanically, how each false-
boundary case (abbreviations, initials, decimals, times, ratios, URLs,
ellipses, dialogue closing punctuation, parentheticals) is actually handled
today. This file adds no dictionary replacement, no per-word pronunciation
hack and no special case keyed to any one exact string — every check here is
a structural property of the corpus text quality_corpus.py already carries,
never modified to make an example pass.

Two backends already had a runtime content-preservation guard before this
file existed: ``chatterbox_synth.split_for_chatterbox`` raised
``ChunkPlanError`` internally, and its own dedicated
``test_chatterbox_chunking.py`` covered it with synthetic fixtures.
This file adds the same proof, against the real QA corpus text (not just
synthetic fixtures), for the two paths that previously had **no such guard
at all**: ``batch_convert.split_into_chunks`` (Edge folder/batch) and
``kokoro_synth.split_into_chunks`` (Kokoro) — plus the Edge direct/rich
path's own pipeline (NLTK ``sent_tokenize`` + ``intra_sentence_chunks``),
which is not a single function but the composition ``read_book`` actually
calls.

Until v0.9.0 P01-D sections A and B ran the Chatterbox Turbo splitter; with
that engine removed they run OmniVoice's planner instead (the shared local
planner at the same 300-character ceiling, which verifies its own plan as the
Chatterbox splitter did), and the Chatterbox-only prose-colon checks went with
the engine.

The NLTK/Punkt false-split section originally documented a **found, not
fixed** defect in the same spirit as the existing Ascended/Tamar Chatterbox
pronunciation guards (P9): evidence for a later phase's decision, not a
correctness assertion. **As of v0.6.5 Phase 6, the fix landed**: production's
``epub2tts_edge.sent_tokenize`` extends the stock tokenizer's own
``abbrev_types`` set with "i.e"/"e.g" (approved by the maintainer's Phase 5
iteration 2/4 verdict) and no longer false-splits at this boundary. The
section below is kept as a **stock-NLTK regression baseline** — it exercises
``nltk.tokenize.sent_tokenize`` directly, not production's own tokenizer, and
documents the behavior that motivated the fix. See
``test_edge_direct_pcm_assembly.py`` for tests against the integrated
production tokenizer.
"""

from __future__ import annotations

import pytest
from nltk.tokenize import sent_tokenize

from act.features.tts.edge import batch_convert
from act.features.tts.engines import kokoro as kokoro_synth
from act.features.tts.engines.omnivoice import synth as ovs
from scripts.tts import quality_corpus as qc
from act.features.tts.edge.epub2tts_edge import intra_sentence_chunks


# v0.7.0: NLTK's English sentence data comes from the suite's verified session copy (conftest
# ``_sentence_data_for_tests``), never from an import-time ``nltk.download`` into the user's profile.


def squeeze(text: str) -> str:
    """Every non-whitespace character, in order. Whitespace is not content."""
    return "".join(text.split())


def edge_direct_units(text: str) -> list[str]:
    """A content-preservation baseline for the Edge direct/rich path's
    two-stage pipeline: sentence splitting, then ``intra_sentence_chunks``
    per sentence for the comma/ellipsis/dash intra-sentence sub-splits.

    Uses NLTK's stock ``sent_tokenize`` rather than ``read_book``'s own
    sentence tokenizer (as of v0.6.5 Phase 6, ``epub2tts_edge.sent_tokenize``
    -- the same Punkt model extended with "i.e"/"e.g" in its
    ``abbrev_types`` set; see ``test_edge_direct_pcm_assembly.py`` for the
    integrated production behavior). Content preservation (section A below)
    holds under either tokenizer, since resegmenting sentences never drops or
    duplicates characters -- this baseline is retained rather than switched,
    so this file's proof does not depend on the production tokenizer's
    current abbreviation set. Every corpus item here is a single physical
    line (no embedded ``\\n``), matching how ``get_book`` would hand each of
    them to ``read_book`` as one paragraph.
    """
    units: list[str] = []
    for sentence in sent_tokenize(text):
        for sub_text, _pause_ms in intra_sentence_chunks(sentence):
            units.append(sub_text)
    return units


# --------------------------------------------------------------------------- #
# A. Content preservation — no omission, duplication or reordering.
# --------------------------------------------------------------------------- #


def omnivoice_chunks(text: str) -> list[str]:
    return [chunk.text for chunk in ovs.plan_chunks(text)]


@pytest.mark.parametrize("item", qc.ALL_ITEMS, ids=lambda i: i.name)
def test_omnivoice_preserves_every_corpus_item(item):
    """Belt-and-suspenders on the real QA corpus; the planner's own check
    already enforces this in production (was Chatterbox Turbo's until
    v0.9.0 P01-D)."""
    chunks = omnivoice_chunks(item.text)
    assert squeeze("".join(chunks)) == squeeze(item.text)


@pytest.mark.parametrize("item", qc.ALL_ITEMS, ids=lambda i: i.name)
def test_edge_folder_batch_preserves_every_corpus_item(item):
    """``batch_convert.split_into_chunks`` had no content-preservation guard
    before this Phase 4 test — it is a plain character-window splitter with
    no runtime assertion of its own."""
    chunks = batch_convert.split_into_chunks(item.text)
    assert squeeze("".join(chunks)) == squeeze(item.text)


@pytest.mark.parametrize("item", qc.ALL_ITEMS, ids=lambda i: i.name)
def test_kokoro_preserves_every_corpus_item(item):
    """``kokoro_synth.split_into_chunks`` had no content-preservation guard
    before this Phase 4 test either."""
    chunks = kokoro_synth.split_into_chunks(item.text)
    assert squeeze("".join(chunks)) == squeeze(item.text)


@pytest.mark.parametrize("item", qc.ALL_ITEMS, ids=lambda i: i.name)
def test_edge_direct_rich_preserves_every_corpus_item(item):
    """The Edge direct/rich path's own two-stage pipeline (NLTK sent_tokenize
    then intra_sentence_chunks) had no content-preservation proof at all —
    it is not one function but a composition ``read_book`` performs inline."""
    units = edge_direct_units(item.text)
    assert squeeze("".join(units)) == squeeze(item.text)


# --------------------------------------------------------------------------- #
# B. False-boundary survival — OmniVoice's final chunks (plan Section 7;
#    Chatterbox Turbo's until v0.9.0 P01-D).
# --------------------------------------------------------------------------- #

#: Every false-boundary case quality_corpus.DIFFICULT_SHORT was built to pack
#: into one paragraph (module docstring there). Each must land inside exactly
#: one final OmniVoice chunk — sentence-level over-splitting is harmless by
#: itself (packing rejoins consecutive units with a plain space, no pause),
#: but a marker split *across* two final chunks would insert an unwanted
#: chunk pause in the middle of it.
FALSE_BOUNDARY_MARKERS = [
    pytest.param("Dr. Elena", id="title-abbreviation"),
    pytest.param("J. R. Alvarez", id="initials"),
    pytest.param("6:45", id="time-1"),
    pytest.param("7:15", id="time-2"),
    pytest.param("3:1", id="ratio"),
    pytest.param("2.5 degrees", id="decimal"),
    pytest.param("Mr. Okafor", id="title-mr"),
    pytest.param("Mrs. Yates", id="title-mrs"),
    pytest.param("i.e.", id="abbrev-ie"),
    pytest.param("e.g.", id="abbrev-eg"),
    pytest.param("vs.", id="abbrev-vs"),
    pytest.param("https://example.com/lighthouse-log", id="url"),
    pytest.param("aside...", id="ellipsis"),
]


@pytest.mark.parametrize("marker", FALSE_BOUNDARY_MARKERS)
def test_omnivoice_final_chunks_never_split_a_false_boundary_marker(marker):
    chunks = omnivoice_chunks(qc.DIFFICULT_SHORT.text)
    assert any(marker in chunk for chunk in chunks), (
        f"{marker!r} was split across an OmniVoice chunk boundary "
        f"(a chunk pause would land inside it): {chunks!r}")


def test_edge_folder_batch_never_splits_at_a_false_boundary_marker():
    """A single-chunk regression: DIFFICULT_SHORT is well under Edge's
    ~3,000-char ceiling, so none of these markers should ever be cut."""
    chunks = batch_convert.split_into_chunks(qc.DIFFICULT_SHORT.text)
    assert len(chunks) == 1
    for marker in FALSE_BOUNDARY_MARKERS:
        assert marker.values[0] in chunks[0]


# --------------------------------------------------------------------------- #
# C. NLTK/Punkt sentence-boundary gap — found, not fixed (Phase 4 evidence).
# --------------------------------------------------------------------------- #


def test_nltk_sent_tokenize_currently_splits_mid_sentence_at_ie_and_eg():
    """**Documents NLTK's own stock behavior; no longer what production uses.**

    This asserts ``nltk.tokenize.sent_tokenize`` (the stock, unextended Punkt
    model) incorrectly treats "i.e." and "e.g." as sentence-ending
    abbreviations, splitting what is written as one continuous sentence into
    three NLTK "sentences". It originally documented a live defect: before
    v0.6.5 Phase 6, the Edge direct/rich path (``read_book``) called this
    exact stock function, so each false boundary earned an unwanted 800 ms
    ``sentencepause`` mid-sentence.

    **As of Phase 6, production no longer calls this stock function.**
    ``epub2tts_edge.sent_tokenize`` wraps the same Punkt model with "i.e"/
    "e.g" added to its ``abbrev_types`` set (approved by the maintainer's
    Phase 5 iteration 2/4 listening verdict) and no longer false-splits here
    -- see ``test_edge_direct_pcm_assembly.py`` for that integrated
    production behavior. This test is kept as a stock-NLTK regression
    baseline: it is what motivated the fix, not a description of current
    production behavior, and it is expected to keep passing regardless of
    this project's own tokenizer, since it exercises NLTK's unextended
    default. "vs." and every title abbreviation (Dr./Mr./Mrs./Prof.) are
    handled correctly and do NOT split, on both the stock and the extended
    tokenizer.
    """
    sentences = sent_tokenize(qc.DIFFICULT_SHORT.text)
    joined = " ".join(sentences)
    assert "Prof. Whitfield's theory, i.e." in joined  # split point 1 (found)
    assert sentences[4].endswith("i.e."), sentences[4]
    assert sentences[5].endswith("e.g."), sentences[5]
    # Confirmed NOT split at these — no false positive there today.
    assert "vs. gone out entirely." in sentences[6]
    assert sentences[0].startswith("Dr. Elena")


# --------------------------------------------------------------------------- #
# D. Kokoro's multi-chunk break placement — accepted as-is (v0.6.6 Phase 10).
# --------------------------------------------------------------------------- #


def test_kokoro_break_placement_is_accepted_as_is_and_preserves_every_character():
    """The v0.6.5 Phase 9 review note, characterized rather than retuned.

    ``split_into_chunks`` tries ``.``, ``!`` and ``?`` in turn and keeps the
    *last punctuation type* with a valid break. It does not keep the rightmost
    break. Here a ``?`` at 19 characters wins over a ``.`` near 3,000, so the
    first chunk is one short sentence. With no listening evidence the
    maintainer's 2026-09-28 ruling accepts that placement instead of retuning
    it (``Decisions.md``).

    What the acceptance rests on is pinned here, on text long enough to take
    several chunks: nothing is lost, duplicated or reordered, no chunk passes
    the ceiling, and every non-final chunk ends at sentence punctuation. The
    corpus items in section A are too short to split at all.
    """
    text = ("Is this a question? " + "Word " * 400 + "End of the long sentence. "
            + "More text here. " * 300)
    chunks = kokoro_synth.split_into_chunks(text)
    assert squeeze("".join(chunks)) == squeeze(text)
    assert all(len(chunk) <= 3000 for chunk in chunks)
    assert all(chunk[-1] in ".!?" for chunk in chunks[:-1])
    assert chunks[0] == "Is this a question?"
    assert len(chunks) == 4
