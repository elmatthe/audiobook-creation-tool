"""Plan 01B checkpoint A5: the production mode table is exactly the owner's G1 verdicts, and every route applies it.

``files/tests/golden/speech/g1-verdicts.json`` is the tracked record of the listening verdicts, decoded through the private
A4 key (A/B were listening slots, never preparation sides). Rule: a cell expands unless the owner preferred the engine's
own reading; a Same verdict expands (Plan 01B 7.2, convergence decision D6) because every pair passed its mechanical checks.
The owner gave 60; comparisons 31-45 were Qwen3-TTS's and left the active checks with that engine in v0.9.0 P01-C, and
comparisons 1-15 were Chatterbox Turbo's and left them in P01-D. The other 30 keep their numbers (the Decisions record
cites them) and are unchanged; the record itself is kept whole. Chatterbox Turbo's colon-compatibility pins went with
that engine in P01-D.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from act.core import config as shared_config
from scripts.tts import quality_corpus as qc
from act.features.tts.speech import classes, profiles
from act.features.tts.speech.glossary import ENGINE_IDS
from act.features.tts.speech.pipeline import OFF, SETTING_V1, build_snapshot, prepare

RECORD = json.loads((Path(__file__).resolve().parent / "golden" / "speech" / "g1-verdicts.json").read_text(encoding="utf-8"))
#: The owner's record is kept whole (v0.9.0): the 15 verdicts for Qwen3-TTS (numbers 31-45, P01-C) and the 15 for
#: Chatterbox Turbo (numbers 1-15, P01-D) stay in it as history, but only the engines that remain have a mode-table row,
#: so the checks below read the record's retained verdicts.
RETIRED_VERDICT_ENGINES = ("qwen3", "chatterbox")
VERDICTS = [v for v in RECORD["verdicts"] if v["engine"] not in RETIRED_VERDICT_ENGINES]
EXCEPTIONS = {("edge", "CUR"), ("edge", "FRAC"), ("edge", "SYM"), ("kokoro", "CUR")}

#: One A4 snippet per class (the sentences the owner judged).
SNIPPETS = {
    "CARD": "The ledger listed 1,250 pages, 12 chapters and 1,000,000 words.",
    "CUR": "The ticket cost $12.50, and the meal was $5.",
    "DATE": "The letter was dated March 5, 2024.",
    "DEC": "The beam's rotation had slowed by 2.5 degrees per second.",
    "FRAC": "Add 1/2 cup of flour.",
    "ORD": "She finished 1st and he came 2nd.",
    "PCT": "Turnout rose 12.5% this year.",
    "RANGE": "Read pages 12-15 tonight.",
    "RATIO": "They won 3:1 at home.",
    "ROMAN": "Chapter IV opens in the court of Henry VIII.",
    "SYM": "Smith & Wesson made the lock.",
    "TIME": "The ferry would not arrive before 7:15.",
    "TITLE": "Dr. Elena Marsh checked the logbook.",
    "UNIT": "They hiked 5 km at 72°F.",
    "YEAR": "Built in 1905, restored by 1999.",
}


@pytest.fixture(scope="module")
def production(tmp_path_factory):
    snapshot = build_snapshot(SETTING_V1, user_dir=tmp_path_factory.mktemp("no-user-files"))
    assert snapshot.enabled and not snapshot.notes
    return snapshot


def test_the_record_holds_the_owners_verdicts_for_the_engines_that_remain():
    # The owner's record is unchanged: 60 verdicts (A 11, B 18, Same 31). Chatterbox Turbo's 15 (numbers 1-15; A 3, B 4,
    # Same 8) and Qwen3-TTS's 15 (numbers 31-45; A 1, B 7, Same 7) stay in it as history although those engines were
    # removed in v0.9.0 (P01-D and P01-C); 30 remain for the live engines.
    assert RECORD["counts"] == {"A": 11, "B": 18, "Same": 31, "Neither": 0}
    assert Counter(v["verdict"] for v in RECORD["verdicts"]) == {"A": 11, "B": 18, "Same": 31}
    retired = {engine: [v for v in RECORD["verdicts"] if v["engine"] == engine] for engine in RETIRED_VERDICT_ENGINES}
    assert [v["number"] for v in retired["chatterbox"]] == list(range(1, 16))
    assert Counter(v["verdict"] for v in retired["chatterbox"]) == {"A": 3, "B": 4, "Same": 8}
    assert [v["number"] for v in retired["qwen3"]] == list(range(31, 46))
    assert Counter(v["verdict"] for v in retired["qwen3"]) == {"A": 1, "B": 7, "Same": 7}
    assert Counter(v["verdict"] for v in VERDICTS) == {"A": 7, "B": 7, "Same": 16}
    assert [v["number"] for v in VERDICTS] == [*range(16, 31), *range(46, 61)]
    assert len({(v["engine"], v["class"]) for v in VERDICTS}) == 30
    assert not [v for v in VERDICTS if {v["engine"], v["route"]} & set(RETIRED_VERDICT_ENGINES)]
    blocks = {"kokoro": range(16, 31), "edge": range(46, 61)}
    for engine, numbers in blocks.items():
        assert [v["number"] for v in VERDICTS if v["engine"] == engine] == list(numbers)
    assert all(v["mechanical_pass"] for v in VERDICTS)
    for v in VERDICTS:
        assert (v["prefers"] == "same") == (v["verdict"] == "Same")


def test_the_bundled_mode_table_is_exactly_the_g1_matrix():
    table = profiles.load_mode_table()
    expected = {engine: {cls: "expand" for cls in classes.RULE_CLASSES} for engine in ENGINE_IDS}
    for v in VERDICTS:
        expected[v["engine"]][v["class"]] = "native" if v["prefers"] == "native" else "expand"
    assert table == expected
    assert {(e, c) for e, row in table.items() for c, m in row.items() if m != "expand"} == EXCEPTIONS
    assert all(row["HYG"] == "expand" for row in table.values()), "hygiene is mechanical-only and expands everywhere"


def test_every_exception_is_an_explicit_owner_preference_and_is_documented():
    # v0.8.2 Phase 2 (DOC-1): the Decisions record is the permanent document plus its per-era archive files.
    repo = Path(__file__).resolve().parents[2]
    record = [repo / "md-instructions" / "Decisions.md", *sorted((repo / "files" / "documentation-history" / "decisions").glob("*.md"))]
    decisions = "\n".join(path.read_text(encoding="utf-8") for path in record)
    for engine, cls in EXCEPTIONS:
        verdict = next(v for v in VERDICTS if (v["engine"], v["class"]) == (engine, cls))
        assert verdict["verdict"] in ("A", "B") and verdict["prefers"] == "native"
        assert f"{engine} {cls} (comparison {verdict['number']:03d}" in decisions


def test_speech_preparation_is_on_by_default_through_the_reviewed_cells(production):
    assert shared_config.DEFAULT_SPEECH_PREP == "v1"
    assert {(e, c) for e, c, m in production.exceptions()} == EXCEPTIONS


@pytest.mark.parametrize("route", profiles.ROUTES)
def test_each_route_changes_exactly_the_approved_classes(route, production):
    engine = profiles.PROFILES[route].engine
    for cls, text in SNIPPETS.items():
        prepared = prepare(text, production, route)
        changed = {e.cls for e in prepared.normalized.edits}
        assert changed == (set() if (engine, cls) in EXCEPTIONS else {cls}), (route, cls, prepared.text)


def test_edge_direct_and_edge_folder_each_apply_the_matrix_through_their_own_entry_points(production, tmp_path, monkeypatch):
    from act.features.tts.edge import batch_convert as bc
    from act.features.tts.edge import epub2tts_edge as edge

    text = "Title: Book 5\n# Chapter 5\n\nMr. Smith paid $5 for 1/2 cup & a 3:1 ratio in 1999."
    source = tmp_path / "book.txt"
    source.write_text(text, encoding="utf-8")
    contents, title, _author, chapters = edge.get_book(str(source), production)
    assert (title, chapters) == ("Book 5", ["Chapter five"])
    assert contents[0]["paragraphs"] == ["Mister Smith paid $5 for 1/2 cup & a three to one ratio in nineteen ninety nine."]
    sent: list[str] = []
    monkeypatch.setattr(bc, "synthesize_chunk_mp3", lambda chunk, path, voice, rate: sent.append(chunk) or Path(path).write_bytes(b""))
    monkeypatch.setattr(bc, "merge_mp3s", lambda paths, output, bitrate=None: Path(output).write_bytes(b"mp3") and None)
    status = bc.convert_single_pdf(source, tmp_path / "o", "v", "+0%", log=lambda m: None, out_mp3=tmp_path / "o" / "a.mp3",
                                   speech_prep=production)
    assert status[0] == "success"
    assert sent == ["Title: Book 5\n# Chapter five\n\nMister Smith paid $5 for 1/2 cup & a three to one ratio in nineteen ninety nine."]


def test_kokoro_keeps_its_own_currency_reading_and_expands_the_rest(production):
    prepared = prepare("It cost $5 in 1999 and 1/2 cup.", production, "kokoro")
    assert prepared.text == "It cost $5 in nineteen ninety nine and one half cup."


def test_trigger_free_and_approved_passages_are_unchanged_under_production(production):
    from scripts.tts import generate_voice_samples as gvs

    for route in profiles.ROUTES:
        for item in (v for v in vars(qc).values() if isinstance(v, qc.CorpusItem) and v.name != "difficult_short"):
            assert not prepare(item.text, production, route).normalized.edits, (route, item.name)
        # The Chatterbox Turbo evaluation and candidate texts went with that engine's tooling in v0.9.0 P01-D.
        assert not prepare(gvs.SAMPLE_TEXT, production, route).normalized.edits


def test_protected_spans_and_ambiguous_tokens_survive_production(production):
    text = "Visit https://example.com/5 or C:\\x\\7 now; 1999 was odd, John 3:16 too, and 24/7 help."
    for route in profiles.ROUTES:
        prepared = prepare(text, production, route)
        assert "https://example.com/5" in prepared.text and "C:\\x\\7" in prepared.text
        assert all(t in prepared.text for t in ("1999 was", "3:16", "24/7"))


def test_the_off_path_leaves_every_route_unchanged():
    # Qwen3-TTS's pipeline-revision pins went with that engine in v0.9.0 P01-C; the off path is pinned on every route.
    for route in profiles.ROUTES:
        assert prepare("It cost $5.", None, route).text == prepare("It cost $5.", OFF, route).text == "It cost $5."
