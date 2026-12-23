"""v0.6.7 CP6 — the permanent 10-second voice previews, their publication record, and the tool that guards both.

Owner ruling Q8 (2026-10-19) made a preview publishable only for a voice whose rights were confirmed. The owner's decision
of 2026-10-20 supersedes that for preview audio: short generated previews of all 28 registered voices are authorized. It is a
publication decision, not a third-party legal finding, and it covers generated audio only. These tests pin what remains
true: every authorized voice is generated or *pending with an exact reason* (never silently blocked or faked), a withdrawn
voice is still never generated, the deliverable is never declared complete while any preview is missing, and the audio that
is committed is valid and distinct per voice.

v0.9.0 P01-C removed Qwen3-TTS: its eight previews (two presets, six clones) left the collection (20 voices now), and the
tests of what only a Qwen3-TTS clone preview had (approved/provisional transcripts, seed takes, speech read-back, removal of
a reference leftover, the clone generation profile) went with it. Where a test used a Qwen3 voice as the subject of a shared
rule (withdrawal, pending, the checker, sync), it now uses an Edge or Kokoro voice.

v0.9.0 P01-D removed Chatterbox Turbo the same way: its six previews left the collection (14 voices now: Edge and Kokoro),
and with them the tests of what only it had (its encoder swap, now pinned on Kokoro's; its clone publication basis; the
per-voice availability answer that kept an unavailable voice pending). Where a test used a Chatterbox voice as the subject
of a shared rule, it now uses an Edge or Kokoro voice.

v0.9.0 P09-E: the owner authorized the six OmniVoice previews (a separate, dated decision; the 2026-10-20 one and its
listening review stay as they were made), so the collection is the whole registry, 20 voices, and the six "To Be Added"
rows are gone. An OmniVoice preview also records what made it. The gallery's links are relative and name no branch or commit.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "files" / "dev-tools"))

import voice_previews as vp  # noqa: E402


@pytest.fixture()
def folder(tmp_path, monkeypatch):
    """A scratch copy of the previews folder; the tool is pointed at it so nothing real is modified."""
    target = tmp_path / "voice-previews"
    shutil.copytree(vp.PREVIEW_DIR, target)
    monkeypatch.setattr(vp, "PREVIEW_DIR", target)
    monkeypatch.setattr(vp, "MANIFEST", target / "previews.json")
    monkeypatch.setattr(vp, "README", target / "README.md")
    return target


def manifest():
    return json.loads(vp.MANIFEST.read_text("utf-8"))


# --------------------------------------------------------------------------- #
# The committed folder
# --------------------------------------------------------------------------- #
def test_the_committed_folder_is_consistent_with_the_registry_the_files_and_the_readme():
    assert vp.check() == []


def test_the_manifest_lists_exactly_the_20_registered_voices_in_registry_order():
    from act.features.tts import voices as voice_registry

    ids = [v["voice_id"] for v in manifest()["voices"]]
    # v0.9.0 P09-E: the collection is the whole runtime roster (it was the first 14 rows, Edge and Kokoro, before).
    assert ids == [e.voice_id for e in vp.registry_voices()] == [e.voice_id for e in voice_registry.VOICES] and len(ids) == 20
    assert ids == EDGE_IDS + KOKORO_IDS + OMNIVOICE_IDS
    assert [v["backend"] for v in manifest()["voices"]] == ["edge"] * 5 + ["kokoro"] * 9 + ["omnivoice"] * 6
    excluded = ("dylan", "eric", "ono", "serena", "sohee", "uncle", "vivian")
    assert not any(any(name in voice_id for name in excluded) for voice_id in ids)  # rejected presets never appear


EDGE_IDS = ["en-US-SteffanNeural", "en-US-AndrewNeural", "en-US-AriaNeural", "en-US-AvaNeural", "en-US-JennyNeural"]
KOKORO_IDS = ["af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma", "bm_george", "bm_daniel"]
OMNIVOICE_IDS = ["omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2", "omnivoice-male-3",
                 "omnivoice-male-4"]
#: The 14 previews published before v0.9.0 P09-E, by their recorded SHA-256: that phase added six files and changed none.
EARLIER_PREVIEWS = {
    "en-US-SteffanNeural": "cf5a61e8c00dc4da2ff4c1851d217b0e4de52b0bc0fca8d5f74f2a1516cc1777",
    "en-US-AndrewNeural": "57c9472b235499a4ac6a48444bcbcafcd33a5e4544472a9ce10ccfa32882dce6",
    "en-US-AriaNeural": "680b424400ea831d349fa150d2817b6e5badff1ef2c8d49de7dd546d11be6baa",
    "en-US-AvaNeural": "6068763c5e28fdb87e7804d011050ec503fd54717ce6d43c25941922cfd972f2",
    "en-US-JennyNeural": "4fd22451e4f4f5a7a5111720e380c374e824fa063af01dd4e57b211a827eda35",
    "af_heart": "0dbbce50f9128ffe2645496d7e59c061bbf447931412b5ccdb58c62e1cf9fae7",
    "af_bella": "10fa3e725455dbd3f7e50055d17c2f7d8f18b851a1c33787ed9d7190a8c498fc",
    "am_michael": "a9aa7bb60467194a8f96c174dd8717d1b2b8ac0e522bd16d15720931b06892fc",
    "am_fenrir": "f23fac62fedd7c7c7bb5ce41b690d802b49bf4fd8c82d33587e725223f3bf082",
    "am_puck": "cbb43dfc6c39adacd66f74e5bd9c150467817f631e4c730ccf3fef03dc80082a",
    "am_onyx": "8086dc2fe4d7ed5d5fb8277aeed6c13c0e816439dd4eb762ea773917c86819b0",
    "bf_emma": "55a9f80ebade7373ad180c7a4fa30a387670d08fbd9da567ae4eba04ed252a9b",
    "bm_george": "4d81d99b867d477be4b6f4f2216a093ab40667ac58f9af87418ebbbe15712dea",
    "bm_daniel": "30bfd5dea8d4dfff8c93ce7ac5676c8c85873ea5e3ab7fd0528411f2b6e001a4",
}


def test_the_14_earlier_previews_are_the_same_files_with_the_same_records():
    assert sorted(EARLIER_PREVIEWS) == sorted(EDGE_IDS + KOKORO_IDS)
    for voice_id, digest in EARLIER_PREVIEWS.items():
        preview = record_of(voice_id)["preview"]
        assert preview["sha256"] == digest == vp.sha256_file(vp.PREVIEW_DIR / f"{voice_id}.wav"), voice_id
        assert preview["generated_on"] in ("2026-10-19", "2026-10-20"), voice_id  # not made again


#: The eight Qwen3-TTS voices whose previews were published until v0.9.0 P01-C removed that engine.
RETIRED_IDS = ["qwen3-aiden", "qwen3-ryan", *(f"qwen3-{g}-{n}" for g, n in (("female", 1), ("female", 2), ("male", 1),
                                                                            ("male", 2), ("male", 3), ("male", 4)))]
#: The six Chatterbox Turbo voices whose previews were published until v0.9.0 P01-D removed that engine.
RETIRED_CHATTERBOX_IDS = [f"chatterbox-{g}-{n}" for g, n in (("female", 1), ("female", 2), ("male", 1), ("male", 2),
                                                              ("male", 3), ("male", 4))]


def test_the_eight_qwen3_previews_are_gone_from_the_manifest_the_folder_the_readme_and_the_tool():
    data = manifest()
    assert not [v for v in data["voices"] if v["voice_id"] in RETIRED_IDS or v["backend"] == "qwen3"]
    assert not [p.name for p in vp.PREVIEW_DIR.iterdir() if p.name.startswith("qwen3")]
    readme = vp.README.read_text("utf-8")
    assert "qwen3-" not in readme and "| qwen3 |" not in readme and "clone narration profile" not in readme
    assert vp.RETIRED_NOTE in readme and "removed with those engines in v0.9.0" in vp.RETIRED_NOTE
    assert vp.PREVIEW_BACKENDS == ("edge", "kokoro", "omnivoice")
    assert not set(RETIRED_IDS) & (vp.OWNER_AUTHORIZED_VOICES | vp.OMNIVOICE_AUTHORIZED_VOICES)
    for gone in ("QWEN3_PRESETS", "QWEN3_PRESET_BASIS", "CLONE_PENDING", "is_clone", "current_clone_profile",
                 "provisional_transcripts", "seed_take", "read_back_problems", "strip_leading_fragment", "MAX_TAKES"):
        assert not hasattr(vp, gone), gone
    assert not any(field in record["preview"] for record in data["voices"] for field in vp.CLONE_ONLY_FIELDS)


def test_the_six_chatterbox_previews_are_gone_from_the_manifest_the_folder_the_readme_and_the_tool():
    data = manifest()
    assert not [v for v in data["voices"] if v["voice_id"] in RETIRED_CHATTERBOX_IDS or v["backend"] == "chatterbox"]
    assert not [p.name for p in vp.PREVIEW_DIR.iterdir() if p.name.startswith("chatterbox")]
    readme = vp.README.read_text("utf-8")
    assert "chatterbox-" not in readme and "| chatterbox |" not in readme
    assert vp.RETIRED_NOTE in readme and "the six Chatterbox Turbo previews" in vp.RETIRED_NOTE
    assert "chatterbox" not in vp.PREVIEW_BACKENDS and not set(RETIRED_CHATTERBOX_IDS) & vp.OWNER_AUTHORIZED_VOICES
    for gone in ("CLONE_BASIS", "unavailable_reason"):
        assert not hasattr(vp, gone), gone


def record_of(voice_id, data=None):
    return next(v for v in (data or manifest())["voices"] if v["voice_id"] == voice_id)


def test_every_voice_is_authorized_and_each_record_is_internally_consistent():
    assert vp.manifest_problems(manifest()) == []
    for record in manifest()["voices"]:
        rights, preview = record["rights"], record["preview"]
        assert rights["basis"] and rights["status"] in vp.AUTHORIZED, record["voice_id"]  # nothing is blocked any more
        assert preview["status"] in (vp.PREVIEW_GENERATED, vp.PREVIEW_PENDING), record["voice_id"]
        if preview["status"] == vp.PREVIEW_GENERATED:
            assert preview["file"] and re.fullmatch(r"[0-9a-f]{64}", preview["sha256"]), record["voice_id"]
        else:
            assert preview["file"] is None and preview["pending_reason"], record["voice_id"]
        if rights["status"] == vp.RIGHTS_CONFIRMED:
            assert rights["evidence"], record["voice_id"]  # a license a reader can check


def test_the_owner_decision_is_recorded_as_a_publication_decision_not_a_legal_finding():
    data = manifest()
    decision = data["owner_decision"]
    assert decision == vp.OWNER_DECISION and data["schema"] == vp.SCHEMA == 2
    assert decision["date"] == "2026-10-20" and "28" in decision["decision"]
    assert "supersedes" in decision and "2026-10-19" in decision["supersedes"]  # the old rule is history, not erased
    assert "did not independently verify" in decision["verification"]  # no invented third-party legal opinion
    assert any("reference recordings" in item for item in decision["not_covered"])
    assert any("transcript" in item for item in decision["not_covered"])
    owner = sorted(v["voice_id"] for v in data["voices"] if v["rights"]["status"] == vp.RIGHTS_OWNER
                   and v["rights"]["authorized_on"] == "2026-10-20")
    assert owner == sorted(EDGE_IDS) == sorted(vp.OWNER_AUTHORIZED_VOICES)  # it still covers no OmniVoice voice
    for voice_id in owner:
        basis = record_of(voice_id)["rights"]["basis"]
        assert "owner" in basis and "makes no claim" in basis and "independently" in basis, voice_id
        assert record_of(voice_id)["rights"]["authorized_on"] == "2026-10-20"
    for voice_id in KOKORO_IDS:
        assert record_of(voice_id)["rights"]["status"] == vp.RIGHTS_CONFIRMED  # license evidence is untouched


def test_the_omnivoice_authorization_is_a_separate_dated_record_for_exactly_those_six_generated_previews():
    data = manifest()
    decision = data["omnivoice_decision"]
    assert decision == vp.OMNIVOICE_DECISION and decision["date"] == vp.OMNIVOICE_DECISION_DATE == "2026-12-23"
    assert decision["decided_by"] == "owner" and decision["voices"] == OMNIVOICE_IDS
    assert vp.OMNIVOICE_AUTHORIZED_VOICES == frozenset(OMNIVOICE_IDS)
    not_covered = " | ".join(decision["not_covered"])
    for item in ("reference recordings", "reference transcripts", "untracked or private", "audio quality"):
        assert item in not_covered, item
    owner = [v["voice_id"] for v in data["voices"] if v["rights"].get("authorized_on") == "2026-12-23"]
    assert owner == OMNIVOICE_IDS
    for voice_id in OMNIVOICE_IDS:
        rights = record_of(voice_id)["rights"]
        assert rights["status"] == vp.RIGHTS_OWNER and rights["basis"] == vp.OMNIVOICE_BASIS, voice_id
    # The licences are stated, not judged: the weights are non-commercial and the tokenizer has its own licence.
    assert "CC-BY-NC" in vp.OMNIVOICE_BASIS and "Boson Higgs Audio 2" in vp.OMNIVOICE_BASIS
    assert "makes no claim" in vp.OMNIVOICE_BASIS
    # The earlier decision and the earlier listening review name neither these voices nor this date.
    assert "omnivoice" not in json.dumps([vp.OWNER_DECISION, vp.OWNER_LISTENING]).lower()


def test_every_preview_of_the_collection_is_generated_and_none_is_pending():
    for voice_id in EDGE_IDS + KOKORO_IDS + OMNIVOICE_IDS:
        record = record_of(voice_id)
        assert record["preview"]["status"] == vp.PREVIEW_GENERATED, voice_id
        assert (vp.PREVIEW_DIR / record["preview"]["file"]).is_file(), voice_id
    assert not [r["voice_id"] for r in manifest()["voices"] if r["preview"]["status"] == vp.PREVIEW_PENDING]


def test_no_two_previews_are_the_same_recording_so_none_is_a_copy_under_another_name():
    hashes = {}
    for record in manifest()["voices"]:
        if record["preview"]["status"] == vp.PREVIEW_GENERATED:
            digest = vp.sha256_file(vp.PREVIEW_DIR / record["preview"]["file"])
            assert digest == record["preview"]["sha256"]
            assert hashes.setdefault(digest, record["voice_id"]) == record["voice_id"], (digest, record["voice_id"])
            assert record["preview"]["file"] == f"{record['voice_id']}.wav"


def test_the_counts_add_up_and_nothing_is_blocked():
    c = vp.counts(manifest())
    generated = [v for v in manifest()["voices"] if v["preview"]["status"] == vp.PREVIEW_GENERATED]
    assert c == {"total": 20, "generated": len(generated), "pending": 20 - len(generated), "blocked": 0}
    assert c["generated"] == 20  # five Edge, nine Kokoro, six OmniVoice


def test_the_confirmed_voices_carry_evidence_a_reader_can_check():
    for record in manifest()["voices"]:
        if record["rights"]["status"] != vp.RIGHTS_CONFIRMED:
            continue
        for item in record["rights"]["evidence"]:
            assert item["url"].startswith("https://huggingface.co/") and re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
        assert "Apache-2.0" in record["rights"]["basis"] or "apache-2.0" in record["rights"]["basis"].lower()


def omnivoice_facts(voice_id):
    """What the tool records about the making of an OmniVoice preview (its production route returns it)."""
    from act.features.tts.engines.omnivoice import runtime as ov

    return {"engine": {"omnivoice": "0.2.1", "model": "k2-fsa/OmniVoice", "model_revision": "c" * 40, "pipeline_revision": 1,
                       "device": "a test device"},
            "reference_sha256": ov.get_voice(voice_id).reference_sha256, "application_commit": "a" * 40}


def complete_set(data):
    """A manifest in which every voice is authorized and has a generated preview (what a finished set would be)."""
    for record in data["voices"]:
        if record["rights"]["status"] == vp.RIGHTS_UNRESOLVED:
            record["rights"] = {"status": vp.RIGHTS_CONFIRMED, "basis": "test", "evidence": [{"url": "https://example.test"}]}
        record["preview"] = {"status": vp.PREVIEW_GENERATED, "file": f"{record['voice_id']}.wav", "sha256": "0" * 64}
        if record["backend"] == "omnivoice":
            record["preview"].update(bytes=1, **omnivoice_facts(record["voice_id"]))
    return data


#: The voices the tests below put back to pending (until v0.9.0 P01-C these were the six Qwen3-TTS clones, until P01-D two
#: Chatterbox Turbo voices).
PENDING_IDS = ["am_fenrir", "bm_george"]


def make_pending(folder, voice_ids=PENDING_IDS):
    """Put these voices back to pending in the scratch copy, so these tests do not depend on how complete the real folder is."""
    registry = {e.voice_id: e for e in vp.registry_voices()}
    data = manifest()
    for voice_id in voice_ids:
        record_of(voice_id, data)["preview"] = {"status": vp.PREVIEW_PENDING, "file": None,
                                                 "pending_reason": vp.pending_reason_for(registry[voice_id])}
        (folder / f"{voice_id}.wav").unlink(missing_ok=True)
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    vp.write_readme(data)



def withdraw(record):
    """What the owner withdrawing a voice looks like in the record."""
    record["rights"] = {"status": vp.RIGHTS_UNRESOLVED, "basis": "owner withdrew this", "evidence": []}
    record["preview"] = {"status": vp.PREVIEW_BLOCKED, "file": None}


def test_the_readme_never_calls_an_incomplete_set_complete(folder):
    text = vp.README.read_text("utf-8")
    c = vp.counts(manifest())
    assert text == vp.render_readme(manifest())
    assert f"**{c['generated']} of 20 previews are available.**" in text
    complete = vp.render_readme(complete_set(manifest()))  # only when every row has authorization AND a preview
    assert "**20 of 20 previews are available.**" in complete and "not a complete set" not in complete
    assert "Pending previews" not in complete
    make_pending(folder)
    incomplete = vp.README.read_text("utf-8")
    assert "**18 of 20 previews are available.**" in incomplete
    assert "not a complete set until every row is available" in incomplete and "pending generation" in incomplete
    assert "## Pending previews" in incomplete and f"- **Kokoro Male - George (en-UK)**: {vp.GENERIC_PENDING}" in incomplete


def test_the_gallery_has_20_rows_with_a_link_each_and_no_placeholder_is_left():
    """(Until v0.9.0 P09-E the six OmniVoice rows were display-only placeholders without a manifest record.)"""
    data = manifest()
    text = vp.render_readme(data)
    assert "| Voice | Engine | Preview (raw WAV) | Availability |" in text and "| Publication |" not in text
    rows = [line for line in text.splitlines() if line.endswith("| MacOS + Windows |")]
    assert [r.split(" | ")[0][2:] for r in rows] == [e.display_label for e in vp.registry_voices()] and len(rows) == 20
    assert [r.split(" | ")[1] for r in rows] == ["edge"] * 5 + ["kokoro"] * 9 + ["omnivoice"] * 6
    assert all(f"[{v['voice_id']}.wav](" in r for v, r in zip(data["voices"], rows))
    assert "To Be Added" not in text and "**20 of 20 previews are available.**" in text and "of 14" not in text
    for gone in ("OMNIVOICE_PLACEHOLDER_ROWS", "OMNIVOICE_PLACEHOLDER_ENGINE", "PLACEHOLDER_TEXT", "RAW_BASE"):
        assert not hasattr(vp, gone), gone


def test_the_readme_states_the_omnivoice_decision_its_licences_and_what_it_does_not_cover():
    from act.features.tts.engines.omnivoice import runtime as ov

    text = vp.render_readme(manifest())
    section = text.split("## Publication decision for the OmniVoice voices")[1].split("\n## ")[0]
    assert "2026-12-23" in section and vp.OMNIVOICE_DECISION["decision"] in section
    assert "reference recordings" in section and "reference transcripts" in section
    assert "NON-COMMERCIAL" in section and ov.TOKENIZER_ATTRIBUTION in section  # the attribution, as the licence words it
    review = text.split("## Owner listening review")[1].split("\n## ")[0]
    assert vp.OWNER_LISTENING["result"] in review and vp.LISTENING_SCOPE_NOTE in review
    assert "does not cover the six OmniVoice previews" in vp.LISTENING_SCOPE_NOTE  # an earlier approval is never stretched


def test_each_availability_cell_follows_the_applications_engine_policy():
    text = vp.render_readme(manifest())
    for v in manifest()["voices"]:
        row = next(line for line in text.splitlines() if line.startswith(f"| {v['label']} |"))
        assert row.endswith("| MacOS + Windows |")  # every registered engine on both (one roster since v0.9.0 P01-E)


def test_the_owner_listening_review_is_stated_only_for_a_complete_set_and_approves_no_transcript():
    """The 2026-10-20 review covered the 28 files then; an incomplete set cannot claim it, and it is not a transcript approval.
    It is stated as it was made (the Qwen3-TTS clones it names are gone; the README says so beside it)."""
    complete = vp.render_readme(complete_set(manifest()))
    assert "## Owner listening review" in complete and "approved their audio quality" in complete
    assert vp.OWNER_LISTENING["result"] in complete and "all 28 published previews" in complete  # the record, verbatim
    assert "does not approve any reference transcript" in complete
    assert complete.index(vp.RETIRED_NOTE) < complete.index("## Owner listening review")
    incomplete = manifest()
    incomplete["voices"][-1]["preview"] = {"status": vp.PREVIEW_PENDING, "file": None, "sha256": None,
                                           "pending_reason": "regenerating"}
    assert "Owner listening review" not in vp.render_readme(incomplete)


def test_the_readme_states_the_owner_decision_its_scope_and_that_no_third_party_terms_were_verified():
    text = vp.README.read_text("utf-8")
    assert "## Publication decision" in text and "2026-10-20" in text and "supersedes" in text
    assert "did not independently verify" in text and "makes no claim" in text
    assert "Generated preview audio only." in text and "reference recordings" in text
    assert "Separate gate" in text and "owner-approved transcript" in text  # the decision is rendered as it was made
    assert "**Kokoro voices** are generated by a local model whose license is Apache-2.0" in text
    assert "blocked" not in text.lower()  # the old "17 blocked" story is gone


def test_a_preview_for_a_withdrawn_voice_is_never_published_counted_or_claimed():
    data = manifest()
    steffan = record_of("en-US-SteffanNeural", data)
    before = vp.counts(data)["generated"]
    withdraw(steffan)
    steffan["preview"] = {"status": vp.PREVIEW_GENERATED, "file": "en-US-SteffanNeural.wav", "sha256": "0" * 64}
    assert not vp.is_available(steffan) and vp.counts(data)["generated"] == before - 1  # never over-claims
    with pytest.raises(vp.PreviewError, match="inconsistent"):
        vp.render_readme(data)
    complete = complete_set(manifest())
    withdraw(complete["voices"][0])  # one withdrawn voice out of 20
    assert vp.counts(complete)["generated"] == 19 and vp.counts(complete)["blocked"] == 1
    assert any("not authorized" in p for p in vp.manifest_problems(data))


def test_the_old_blanket_block_is_gone_but_a_withdrawal_still_blocks():
    data = manifest()
    assert vp.counts(data)["blocked"] == 0
    withdraw(record_of("am_onyx", data))
    assert vp.counts(data)["blocked"] == 1 and vp.manifest_problems(data) == []
    assert "withdrawn" in vp.render_readme(data)
    authorized_but_blocked = manifest()
    authorized_but_blocked["voices"][0]["preview"] = {"status": vp.PREVIEW_BLOCKED, "file": None}
    assert any("never blocked" in p for p in vp.manifest_problems(authorized_but_blocked))
    no_reason = manifest()
    record_of("am_puck", no_reason)["preview"] = {"status": vp.PREVIEW_PENDING, "file": None}
    assert any("exactly why" in p for p in vp.manifest_problems(no_reason))


def test_status_and_generate_refuse_a_manifest_that_contradicts_the_publication_rule(folder, capsys, monkeypatch):
    data = manifest()
    withdraw(data["voices"][0])
    data["voices"][0]["preview"] = {"status": vp.PREVIEW_GENERATED, "file": "x.wav", "sha256": "0" * 64}
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    assert vp.main(["status"]) == 3 and "PROBLEM" in capsys.readouterr().out

    def forbidden(*args):
        pytest.fail("an engine ran against an inconsistent manifest")

    monkeypatch.setattr(vp, "synthesize", forbidden)
    with pytest.raises(vp.PreviewError, match="inconsistent"):
        vp.generate(["af_heart"], log=lambda m: None)


def test_sync_refreshes_a_confirmed_basis_but_never_reconfirms_a_withdrawn_voice(folder):
    data = manifest()
    kokoro = next(v for v in data["voices"] if v["voice_id"] == "af_heart")
    kokoro["rights"]["basis"] = "stale text"
    bella = next(v for v in data["voices"] if v["voice_id"] == "af_bella")
    bella["rights"] = {"status": vp.RIGHTS_UNRESOLVED, "basis": "owner withdrew this", "evidence": []}
    bella["preview"] = {"status": vp.PREVIEW_BLOCKED, "file": None}
    fresh = vp.sync(data)
    by_id = {v["voice_id"]: v for v in fresh["voices"]}
    assert by_id["af_heart"]["rights"]["basis"] == vp.KOKORO_BASIS
    assert by_id["af_bella"]["rights"] == {"status": vp.RIGHTS_UNRESOLVED, "basis": "owner withdrew this", "evidence": []}


def test_the_recorded_basis_does_not_repeat_the_claim_the_kokoro_card_contradicts():
    """The pinned card says synthetic audio from closed TTS providers was part of the training data."""
    text = vp.KOKORO_BASIS
    assert "no synthetic audio" not in text.lower() and "involved" not in text.lower()
    assert "ACT supplies no reference recording" in text
    assert "synthetic audio from closed TTS models" in vp.KOKORO_BASIS


def test_writes_are_atomic_and_leave_no_temporary_file(folder):
    vp.write_atomic(folder / "x.txt", "one")
    vp.write_atomic(folder / "x.txt", "two")
    assert (folder / "x.txt").read_text("utf-8") == "two" and not list(folder.glob("*.tmp"))
    vp.save_manifest({**manifest(), "_failures": ["not data"]})
    assert "_failures" not in manifest() and not list(folder.glob("*.tmp"))


def folder_state(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}


def succeed(entry, text_path, out_wav):
    write_wav(out_wav, seconds=10.0, amplitude=0.1)


def boom(*args, **kwargs):
    raise OSError("disk full")


def test_a_failure_while_reading_the_new_takes_metadata_leaves_everything_as_it_was(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", succeed)
    before = folder_state(folder)
    real_sha = vp.sha256_file
    calls = []

    def fail_on_the_candidate(path):
        calls.append(path.name)
        if path.name.endswith(".candidate.wav"):
            raise OSError("antivirus has the file open")
        return real_sha(path)

    monkeypatch.setattr(vp, "sha256_file", fail_on_the_candidate)
    data = vp.generate(["af_heart"], log=lambda m: None)
    monkeypatch.setattr(vp, "sha256_file", real_sha)
    assert "af_heart.candidate.wav" in calls and "antivirus" in data["_failures"][0]
    assert folder_state(folder) == before  # old audio, old manifest, old README: nothing changed, no strays
    assert vp.check(None, folder) == []


@pytest.mark.parametrize("failing", ["save_manifest", "write_readme"])
def test_a_failure_while_publishing_rolls_the_audio_manifest_and_readme_back(folder, monkeypatch, failing):
    monkeypatch.setattr(vp, "synthesize", succeed)
    before = folder_state(folder)
    monkeypatch.setattr(vp, failing, boom)
    with pytest.raises(OSError, match="disk full"):
        vp.generate(["af_heart"], log=lambda m: None)
    assert folder_state(folder) == before and not (folder / ".scratch").exists()


def test_a_failure_while_publishing_a_first_preview_removes_it_again(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", succeed)
    (folder / "af_heart.wav").unlink()
    data = manifest()
    heart = next(v for v in data["voices"] if v["voice_id"] == "af_heart")
    heart["preview"] = {"status": vp.PREVIEW_PENDING, "file": None, "pending_reason": vp.GENERIC_PENDING}
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    vp.write_readme(data)
    before = folder_state(folder)
    monkeypatch.setattr(vp, "write_readme", boom)
    with pytest.raises(OSError):
        vp.generate(["af_heart"], log=lambda m: None)
    assert folder_state(folder) == before and not (folder / "af_heart.wav").exists()


def test_a_successful_take_replaces_the_file_and_the_record_together(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", succeed)
    old_hash = next(v for v in manifest()["voices"] if v["voice_id"] == "af_heart")["preview"]["sha256"]
    logs = []
    data = vp.generate(["af_heart"], log=logs.append)
    heart = next(v for v in data["voices"] if v["voice_id"] == "af_heart")
    assert heart["preview"]["sha256"] != old_hash and heart["preview"]["sha256"] == vp.sha256_file(folder / "af_heart.wav")
    assert heart["preview"]["generated_on"] == datetime.date.today().isoformat() and not data["_failures"]
    assert vp.check(None, folder) == [] and not (folder / ".scratch").exists()
    assert any(line.startswith("GENERATED af_heart") for line in logs)


def test_the_folder_holds_only_audio_the_manifest_lists_plus_its_two_documents_and_stays_small():
    names = sorted(p.name for p in vp.PREVIEW_DIR.iterdir())
    listed = sorted(v["preview"]["file"] for v in manifest()["voices"] if v["preview"]["file"])
    assert names == sorted(listed + ["previews.json", "README.md"])
    sizes = [p.stat().st_size for p in vp.PREVIEW_DIR.iterdir()]
    assert max(sizes) < 10**6  # a ten-second 24 kHz mono clip is about 0.5 MB; far below any hosting limit
    assert sum(sizes) < 16 * 10**6  # about 10 MB for all 20: a public repo is not a media store


def test_no_private_path_or_account_name_is_in_the_published_record():
    text = (vp.PREVIEW_DIR / "previews.json").read_text("utf-8") + vp.README.read_text("utf-8")
    assert not re.search(r"[A-Za-z]:[\\/]+(Users|Documents and Settings)[\\/]", text)  # a drive path into a home folder
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)  # an e-mail address
    assert "AppData" not in text and "/home/" not in text


def test_the_previews_are_not_part_of_the_release_archive_or_bundled_anywhere():
    import release  # files/dev-tools/release.py since v0.9.0 P04-E (it named the clone references until then)

    assert release.PACKAGED_TREE == "src/act" and "voice-previews" not in release.CLONE_REFERENCE_ROOT
    assert "voice-previews" not in " ".join((*release.ROOT_FILES, release.CONFIG_FILE, *release.PROJECT_FILES))
    tracked = subprocess.run(["git", "ls-files", release.PACKAGED_TREE], cwd=REPO_ROOT, capture_output=True,
                             text=True).stdout
    assert "voice-previews" not in tracked


# --------------------------------------------------------------------------- #
# The validator
# --------------------------------------------------------------------------- #
def write_wav(path, seconds=10.0, rate=24000, amplitude=0.2, subtype="PCM_16", channels=1, lead=0.15):
    """A test tone that, like a real preview, begins from silence (``lead`` seconds of it); ``lead=0`` starts mid-sound."""
    t = np.arange(int(rate * seconds)) / rate
    wave = (amplitude * np.sin(2 * np.pi * 220 * t)).astype("float32")
    wave[:int(rate * lead)] = 0
    if channels == 2:
        wave = np.stack([wave, wave], axis=1)
    sf.write(str(path), wave, rate, subtype=subtype)
    return path


def test_a_good_preview_has_no_problems(tmp_path):
    assert vp.audio_problems(write_wav(tmp_path / "ok.wav")) == []


@pytest.mark.parametrize("kwargs, expected", [
    ({"seconds": 3}, "outside 8-13 s"),
    ({"seconds": 25}, "outside 8-13 s"),
    ({"amplitude": 1.0}, "clips"),
    ({"amplitude": 0.0001}, "nearly silent"),
    ({"channels": 2}, "must be mono"),
    ({"rate": 16000}, "sample rate 16000"),
    ({"subtype": "PCM_24"}, "16-bit PCM WAV"),
    ({"subtype": "FLOAT"}, "16-bit PCM WAV"),
])
def test_every_way_a_preview_can_be_unusable_is_named(tmp_path, kwargs, expected):
    problems = vp.audio_problems(write_wav(tmp_path / "bad.wav", **kwargs))
    assert any(expected in p for p in problems), problems


def test_an_unreadable_file_is_a_problem_not_an_exception(tmp_path):
    (tmp_path / "junk.wav").write_bytes(b"not audio")
    assert "unreadable audio" in vp.audio_problems(tmp_path / "junk.wav")[0]


def test_trimming_keeps_a_short_margin_and_never_touches_the_speech():
    rate = 24000
    speech = (0.3 * np.cos(2 * np.pi * 300 * np.arange(rate) / rate)).astype("float32")  # loud from the very first sample
    padded = np.concatenate([np.zeros(rate * 2, dtype="float32"), speech, np.zeros(rate * 3, dtype="float32")])
    trimmed = vp.trim_edges(padded, rate)
    margin = int(rate * vp.EDGE_SILENCE_MS / 1000)
    assert abs(trimmed.size - (speech.size + 2 * margin)) <= 2
    assert np.array_equal(trimmed[margin:margin + speech.size], speech)
    assert vp.trim_edges(np.zeros(100, dtype="float32"), rate).size == 100  # all silence: returned unchanged


# --------------------------------------------------------------------------- #
# The tool refuses what the rights record forbids, and the checker catches every inconsistency
# --------------------------------------------------------------------------- #
def test_generate_refuses_a_voice_the_owner_has_withdrawn(folder, monkeypatch):
    def forbidden(entry, text_path, out_wav):
        pytest.fail(f"an engine was run for {entry.voice_id}, whose publication is withdrawn")

    data = manifest()
    for voice_id in ("en-US-SteffanNeural", "am_michael", "bf_emma"):
        withdraw(record_of(voice_id, data))
        (folder / f"{voice_id}.wav").unlink(missing_ok=True)
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(vp, "synthesize", forbidden)
    logs = []
    before = vp.counts(manifest())
    result = vp.generate(["en-US-SteffanNeural", "am_michael", "bf_emma"], log=logs.append)
    assert [l for l in logs if l.startswith("BLOCKED")] == [
        "BLOCKED  en-US-SteffanNeural: publication is not authorized; no preview is made",
        "BLOCKED  am_michael: publication is not authorized; no preview is made",
        "BLOCKED  bf_emma: publication is not authorized; no preview is made"]
    assert vp.counts(result) == before and not (folder / "en-US-SteffanNeural.wav").exists()


def test_a_withdrawn_omnivoice_preview_is_blocked_never_regenerated_and_never_reauthorized_by_a_sync(folder, monkeypatch):
    data = manifest()
    withdraw(record_of("omnivoice-male-1", data))
    (folder / "omnivoice-male-1.wav").unlink(missing_ok=True)
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(vp, "synthesize", lambda *a: pytest.fail("an engine was run for a withdrawn voice"))
    logs = []
    result = vp.generate(["omnivoice-male-1"], log=logs.append)
    assert logs == ["BLOCKED  omnivoice-male-1: publication is not authorized; no preview is made"]
    assert record_of("omnivoice-male-1", result)["rights"]["status"] == vp.RIGHTS_UNRESOLVED
    assert vp.counts(result)["blocked"] == 1 and "withdrawn" in vp.render_readme({**result, "_failures": None})


@pytest.mark.parametrize("asked", [["nobody"], ["af_heart", "omnivoice-male-9"], ["qwen3-aiden"]])
def test_generate_refuses_a_voice_id_that_is_not_registered_before_any_engine_runs(folder, monkeypatch, asked):
    monkeypatch.setattr(vp, "synthesize", lambda *a: pytest.fail("an engine ran although one id is unknown"))
    before = folder_state(folder)
    with pytest.raises(vp.PreviewError, match="not a registered voice"):
        vp.generate(asked, log=lambda m: None)
    assert folder_state(folder) == before and vp.main(["generate", *asked]) == 3


def test_a_voice_that_fails_is_reported_and_does_not_lose_the_others(folder, monkeypatch):
    def flaky(entry, text_path, out_wav):
        if entry.voice_id == "af_heart":
            raise RuntimeError("the engine fell over")
        write_wav(out_wav, seconds=10.0)

    monkeypatch.setattr(vp, "synthesize", flaky)
    before = (folder / "af_heart.wav").read_bytes()
    logs = []
    data = vp.generate(["af_heart", "af_bella"], log=logs.append)
    assert any(l.startswith("FAILED   af_heart") and "fell over" in l for l in logs)
    by_id = {v["voice_id"]: v for v in data["voices"]}
    assert by_id["af_bella"]["preview"]["status"] == vp.PREVIEW_GENERATED
    assert (folder / "af_heart.wav").read_bytes() == before  # the failed voice keeps its previous good preview
    assert data["_failures"] and vp.check({k: v for k, v in data.items() if k != "_failures"}, folder) == []


def test_a_take_that_fails_validation_never_replaces_the_published_file(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", lambda entry, text_path, out_wav: write_wav(out_wav, seconds=2.0))
    before = (folder / "af_heart.wav").read_bytes()
    data = vp.generate(["af_heart"], log=lambda m: None)
    assert "outside 8-13 s" in data["_failures"][0]
    assert (folder / "af_heart.wav").read_bytes() == before
    assert not (folder / ".scratch").exists() and not list(folder.glob("*.candidate.wav"))  # no scratch left behind
    assert vp.check({k: v for k, v in data.items() if k != "_failures"}, folder) == []


def manifest_problems_of(mutate):
    """The manifest-only judgement (no files involved) of the committed manifest after one mutation."""
    data = manifest()
    mutate(data)
    return vp.manifest_problems(data)


def test_the_checker_catches_each_kind_of_inconsistency(folder):
    make_pending(folder)
    base = manifest()

    def problems(mutate):
        data = json.loads(json.dumps(base))
        mutate(data)
        return vp.check(data, folder)

    assert any("registry" in p for p in problems(lambda d: d["voices"].pop()))
    assert any("registry" in p for p in problems(lambda d: d["voices"].reverse()))
    assert any("publication is not authorized" in p for p in problems(
        lambda d: (withdraw(d["voices"][0]),
                   d["voices"][0]["preview"].update(status="generated", file="en-US-SteffanNeural.wav", sha256="0" * 64))))
    assert any("unresolved but the preview" in p for p in problems(
        lambda d: (withdraw(d["voices"][0]), d["voices"][0]["preview"].update(status="pending"))))
    assert any("must name its file and SHA-256" in p or "preview file is missing" in p for p in problems(
        lambda d: record_of("am_fenrir", d)["preview"].update(status="generated", file="am_fenrir.wav")))
    assert any("not named" in p or "does not name this voice" in p for p in problems(
        lambda d: record_of("af_heart", d)["rights"].update(status=vp.RIGHTS_OWNER, authorized_on="2026-10-20",
                                                            authorized_by="owner")))
    assert any("date and who gave it" in p for p in problems(
        lambda d: record_of("en-US-AriaNeural", d)["rights"].update(authorized_on="2020-01-01")))
    assert any("pending voice must have no preview file" in p for p in manifest_problems_of(
        lambda d: record_of("bm_george", d)["preview"].update(file="bm_george.wav", sha256="0" * 64)))
    assert any("schema 1" in p for p in problems(lambda d: d.update(schema=1)))
    assert any("owner's publication decision" in p for p in problems(lambda d: d.update(owner_decision={})))
    assert any("OmniVoice decision" in p for p in problems(lambda d: d.pop("omnivoice_decision")))
    # each decision authorizes its own voices, by its own date
    assert any("date and who gave it" in p for p in problems(
        lambda d: record_of("omnivoice-male-1", d)["rights"].update(authorized_on="2026-10-20")))
    assert any("date and who gave it" in p for p in problems(
        lambda d: record_of("en-US-AvaNeural", d)["rights"].update(authorized_on="2026-12-23")))
    assert any("only by the owner's decision" in p for p in problems(
        lambda d: record_of("omnivoice-male-1", d)["rights"].update(status=vp.RIGHTS_CONFIRMED, evidence=[{"url": "x"}])))
    assert any("the registry has it as 'omnivoice'" in p for p in problems(
        lambda d: record_of("omnivoice-female-2", d).update(backend="kokoro")))
    # an OmniVoice preview says what made it, from the voice's own approved recording
    for field in ("engine", "reference_sha256", "application_commit", "bytes"):
        assert any("omnivoice-male-2" in p and "must record" in p for p in problems(
            lambda d, f=field: record_of("omnivoice-male-2", d)["preview"].pop(f))), field
    assert any("another voice's reference" in p for p in problems(
        lambda d: record_of("omnivoice-male-2", d)["preview"].update(
            reference_sha256=omnivoice_facts("omnivoice-male-3")["reference_sha256"])))
    assert any("size differs" in p for p in problems(lambda d: record_of("omnivoice-male-2", d)["preview"].update(bytes=5)))
    assert any("no evidence" in p for p in problems(lambda d: d["voices"][5]["rights"].update(evidence=[])))
    assert any("no recorded basis" in p for p in problems(lambda d: d["voices"][5]["rights"].update(basis="")))
    assert any("does not match its recorded SHA-256" in p for p in problems(
        lambda d: d["voices"][5]["preview"].update(sha256="0" * 64)))
    assert any("sample text differs" in p for p in problems(lambda d: d.update(sample_text="another sentence")))
    (folder / "af_heart.wav").write_bytes(b"x")
    assert any("af_heart" in p and ("SHA-256" in p or "unreadable" in p) for p in vp.check(base, folder))


def test_the_checker_flags_stray_audio_a_pending_voices_file_and_a_stale_readme(folder):
    make_pending(folder)
    pending = next(v["voice_id"] for v in manifest()["voices"] if v["preview"]["status"] == vp.PREVIEW_PENDING)
    shutil.copy(folder / "af_heart.wav", folder / "extra-take.wav")
    shutil.copy(folder / "af_heart.wav", folder / f"{pending}.wav")  # a stand-in under a pending voice's name
    (folder / "README.md").write_text("old", encoding="utf-8")
    found = " | ".join(vp.check(None, folder))
    assert "extra-take.wav" in found and f"{pending}: a pending voice must have no preview file" in found
    assert "README.md is out of date" in found


def test_the_checker_flags_a_missing_preview_file(folder):
    (folder / "bm_daniel.wav").unlink()
    assert any("bm_daniel: the preview file is missing" in p for p in vp.check(None, folder))


def test_sync_adds_a_new_registry_voice_as_blocked_or_pending_never_as_available(folder, monkeypatch):
    from act.features.tts import voices as voice_registry

    collection = vp.registry_voices()
    # The template was a Chatterbox Turbo voice until v0.9.0 P01-D.
    template = next(e for e in collection if e.voice_id == "en-US-JennyNeural")
    extra = replace(template, voice_id="en-US-NewOneNeural", display_label="Edge Female - New One (en-US)")
    assert extra.group_label == template.group_label and extra not in voice_registry.VOICES
    monkeypatch.setattr(vp, "registry_voices", lambda: [*collection, extra])
    data = vp.sync(manifest())
    new = data["voices"][-1]
    assert new["voice_id"] == "en-US-NewOneNeural" and new["preview"]["status"] == vp.PREVIEW_BLOCKED
    # the owner's decision named the voices registered then; a voice added later is blocked until someone decides about it
    assert new["rights"]["status"] == vp.RIGHTS_UNRESOLVED


def old_schema_manifest():
    """The committed manifest as the 2026-10-19 rule left it: its five Edge voices unresolved and blocked, schema 1 (17
    with the six Chatterbox Turbo voices and the six Qwen3-TTS clones, which left the collection in v0.9.0)."""
    data = manifest()
    data["schema"] = 1
    data.pop("owner_decision")
    for voice_id in EDGE_IDS:
        record = record_of(voice_id, data)
        record["rights"] = {"status": vp.RIGHTS_UNRESOLVED, "basis": "old blanket block", "evidence": []}
        record["preview"] = {"status": vp.PREVIEW_BLOCKED, "file": None}
    return data


def test_sync_adds_the_six_omnivoice_voices_as_pending_and_changes_nothing_of_the_other_14():
    """The manifest as it was before v0.9.0 P09-E: 14 records and no OmniVoice decision."""
    before = manifest()
    before["voices"] = before["voices"][:14]
    before.pop("omnivoice_decision")
    snapshot = json.loads(json.dumps(before))
    after = vp.sync(before)
    assert after["voices"][:14] == snapshot["voices"] and after["owner_decision"] == snapshot["owner_decision"]
    assert [v["voice_id"] for v in after["voices"][14:]] == OMNIVOICE_IDS
    assert after["omnivoice_decision"] == vp.OMNIVOICE_DECISION and vp.manifest_problems(after) == []
    assert vp.counts(after) == {"total": 20, "generated": 14, "pending": 6, "blocked": 0}
    for record in after["voices"][14:]:
        assert record["rights"]["status"] == vp.RIGHTS_OWNER and record["preview"]["pending_reason"] == vp.GENERIC_PENDING


def test_sync_migrates_the_old_blanket_block_once_into_authorized_and_pending():
    old = old_schema_manifest()
    assert vp.counts(old)["blocked"] == 5
    migrated = vp.sync(old)
    assert migrated["schema"] == 2 and migrated["owner_decision"] == vp.OWNER_DECISION
    assert vp.counts(migrated) == {"total": 20, "generated": 15, "pending": 5, "blocked": 0}
    for voice_id in EDGE_IDS:
        record = record_of(voice_id, migrated)
        assert record["rights"]["status"] == vp.RIGHTS_OWNER and record["preview"]["status"] == vp.PREVIEW_PENDING
        assert record["preview"]["pending_reason"] and record["preview"]["file"] is None
    assert vp.manifest_problems(migrated) == []


def test_after_the_migration_an_unresolved_voice_means_withdrawn_and_a_sync_keeps_it_withdrawn():
    data = manifest()
    withdraw(record_of("en-US-AndrewNeural", data))
    synced = vp.sync(data)  # schema 2 already: this is the owner's withdrawal, not the old block
    assert record_of("en-US-AndrewNeural", synced)["rights"]["status"] == vp.RIGHTS_UNRESOLVED
    assert record_of("en-US-AndrewNeural", synced)["preview"]["status"] == vp.PREVIEW_BLOCKED


def test_status_reports_what_is_missing_and_why_and_exits_nonzero_until_all_20_exist(folder, capsys):
    c = vp.counts(manifest())
    assert c["generated"] == 20 and vp.main(["status"]) == 0
    assert "20 of 20 previews available; 0 pending generation, 0 withdrawn." in capsys.readouterr().out
    make_pending(folder)
    assert vp.main(["status"]) == 2
    out = capsys.readouterr().out
    assert "18 of 20 previews available; 2 pending generation, 0 withdrawn." in out
    assert "am_fenrir" in out and vp.GENERIC_PENDING in out


def test_a_failed_publish_gives_back_the_record_and_a_readme_that_was_already_rewritten(folder, monkeypatch):
    data = manifest()
    heart = next(v for v in data["voices"] if v["voice_id"] == "af_heart")
    previous = dict(heart["preview"])
    candidate = folder / "candidate.wav"
    write_wav(candidate, seconds=10.0, amplitude=0.1)
    meta = {**previous, "sha256": vp.sha256_file(candidate)}
    scratch = folder / ".scratch"
    scratch.mkdir()
    before = folder_state(folder)

    def write_then_fail(d):
        vp.README.write_text("half-written garbage", encoding="utf-8")  # a README that did change before the failure
        raise OSError("disk full")

    monkeypatch.setattr(vp, "write_readme", write_then_fail)
    with pytest.raises(OSError):
        vp.publish(heart, meta, candidate, folder / "af_heart.wav", data, scratch)
    assert heart["preview"] == previous  # the in-memory record is not left describing a take that was not published
    after = folder_state(folder)
    assert after["README.md"] == before["README.md"] and after["af_heart.wav"] == before["af_heart.wav"]
    assert after["previews.json"] == before["previews.json"]


def test_a_write_that_fails_part_way_leaves_the_previous_bytes_and_no_temporary_file(folder, monkeypatch):
    vp.write_atomic(folder / "x.txt", "published")
    monkeypatch.setattr(vp.os, "replace", boom)  # the step that makes the new text visible fails
    with pytest.raises(OSError):
        vp.write_atomic(folder / "x.txt", "new text that must not appear")
    monkeypatch.undo()
    assert (folder / "x.txt").read_text("utf-8") == "published" and not list(folder.glob("*.tmp"))


def test_a_rollback_needs_no_free_disk_space_because_it_renames(folder, monkeypatch):
    """The manifest was published, then the README write found the disk full; nothing new may be written to undo it."""
    monkeypatch.setattr(vp, "synthesize", succeed)
    before = folder_state(folder)
    no_space_message = "no space left on device"

    def disk_fills_up(data):
        def refuse(*args, **kwargs):
            raise OSError(no_space_message)

        for owner, name in ((Path, "write_bytes"), (Path, "write_text"), (vp.shutil, "copyfile")):
            monkeypatch.setattr(owner, name, refuse)
        raise OSError(no_space_message)

    monkeypatch.setattr(vp, "write_readme", disk_fills_up)
    with pytest.raises(OSError, match=no_space_message):
        vp.generate(["af_heart"], log=lambda m: None)
    monkeypatch.undo()
    assert folder_state(folder) == before and not (folder / ".scratch").exists()


def test_a_publish_that_cannot_be_undone_says_where_the_recovery_files_are_and_keeps_them(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", succeed)
    before = folder_state(folder)
    real_replace = vp.os.replace
    state = {"publishing": False}

    def replace(src, dst):
        if state["publishing"] and Path(dst).name == "README.md":
            raise OSError("antivirus holds README.md")  # the rollback's own rename fails
        return real_replace(src, dst)

    def readme_fails(data):
        state["publishing"] = True
        raise OSError("disk full")

    monkeypatch.setattr(vp, "write_readme", readme_fails)
    monkeypatch.setattr(vp.os, "replace", replace)
    with pytest.raises(vp.RollbackError, match="Recovery files are in"):
        vp.generate(["af_heart"], log=lambda m: None)
    monkeypatch.undo()
    scratch = folder / ".scratch"
    assert (scratch / "README.md.bak").is_file()  # the one document that could not be put back is still on disk
    assert (folder / "af_heart.wav").read_bytes() == before["af_heart.wav"]  # what could be restored, was
    assert (folder / "previews.json").read_bytes() == before["previews.json"]


@pytest.mark.parametrize("argv", [["af_heart"], None])
@pytest.mark.parametrize("recovery_file", ["README.md.bak", "previews.json.bak", "af_heart.previous.wav"])
def test_a_run_never_cleans_up_recovery_files_a_failed_rollback_left_behind(folder, monkeypatch, argv, recovery_file):
    """Each recovery format alone must stop the run (removing either pattern from the guard fails a case here)."""
    scratch = folder / ".scratch"
    scratch.mkdir()
    (scratch / recovery_file).write_bytes(b"the only copy")
    monkeypatch.setattr(vp, "synthesize", lambda *a: pytest.fail("a take was made over unresolved recovery files"))
    with pytest.raises(vp.PreviewError, match="recovery files"):
        vp.generate(argv, log=lambda m: None)
    assert (scratch / recovery_file).read_bytes() == b"the only copy"


def test_ordinary_leftovers_in_the_scratch_folder_are_cleaned_up_by_the_next_run(folder, monkeypatch):
    scratch = folder / ".scratch"
    scratch.mkdir()
    (scratch / "af_heart.candidate.wav").write_bytes(b"debris from an interrupted run")
    monkeypatch.setattr(vp, "synthesize", succeed)
    vp.generate(["af_heart"], log=lambda m: None)
    assert not scratch.exists()


# --------------------------------------------------------------------------- #
# Edge and Kokoro previews go through the production routes, with no substitution
# --------------------------------------------------------------------------- #
class FakeCommunicate:
    """Replaces ``edge_tts.Communicate`` (the one network boundary). Arguments are bound against the real signature."""

    outcome = None  # an exception to raise from save(), or None to write a valid mono 24 kHz clip
    calls: list = []

    def __init__(self, *args, **kwargs):
        import inspect

        import edge_tts

        inspect.signature(edge_tts.Communicate.__init__).bind(None, *args, **kwargs)  # a call the real class would reject fails
        type(self).calls.append((args, kwargs))

    async def save(self, path, *_):
        if type(self).outcome is not None:
            raise type(self).outcome
        write_content_as(path, seconds=10.5, amplitude=0.1)


def write_content_as(path, **kwargs):
    """Audio content under the ".mp3" name the service's file would have; libsndfile reads by content, not by name."""
    wav = write_wav(Path(path).with_suffix(".tmp.wav"), **kwargs)
    Path(path).unlink(missing_ok=True)
    wav.rename(path)


@pytest.fixture()
def fake_edge(monkeypatch):
    import act.features.tts.edge.batch_convert as bc

    FakeCommunicate.outcome, FakeCommunicate.calls = None, []
    monkeypatch.setattr(bc.edge_tts, "Communicate", FakeCommunicate)
    return FakeCommunicate


def handshake_error(status):
    import aiohttp
    from multidict import CIMultiDict, CIMultiDictProxy
    from yarl import URL

    url = URL("wss://speech.platform.bing.com/consumer/speech/synthesize/readaloud/edge/v1?TrustedClientToken=SECRET")
    info = aiohttp.RequestInfo(url=url, method="GET", headers=CIMultiDictProxy(CIMultiDict()), real_url=url)
    return aiohttp.WSServerHandshakeError(info, (), status=status, message="Invalid response status")


@pytest.mark.parametrize("voice_id", EDGE_IDS)
def test_an_edge_preview_is_the_folder_routes_own_request_for_exactly_that_voice(fake_edge, tmp_path, voice_id):
    from act.features.tts import voices as voice_registry

    entry = next(e for e in voice_registry.VOICES if e.voice_id == voice_id)
    text_path = tmp_path / "sample.txt"
    text_path.write_text(vp.SAMPLE_TEXT, encoding="utf-8")
    vp.synthesize(entry, text_path, tmp_path / "out.wav")
    assert fake_edge.calls == [((), {"text": vp.SAMPLE_TEXT, "voice": voice_id, "rate": entry.timing_preset["rate"]})]
    assert vp.audio_problems(tmp_path / "out.wav") == []
    assert sf.info(str(tmp_path / "out.wav")).subtype == "PCM_16"


def test_an_edge_refusal_leaves_the_voice_pending_with_advice_and_substitutes_nothing(folder, fake_edge, monkeypatch):
    from act.features.tts.engines import kokoro as kokoro_synth
    from act.features.tts.engines.omnivoice import synth as omnivoice_synth

    for module, name in ((kokoro_synth, "kokoro_file_to_mp3"), (omnivoice_synth, "omnivoice_file_to_mp3")):
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail("another engine was used in place of Edge"))
    data = manifest()
    record = record_of("en-US-AriaNeural", data)
    (folder / "en-US-AriaNeural.wav").unlink()
    record["preview"] = {"status": vp.PREVIEW_PENDING, "file": None, "pending_reason": vp.GENERIC_PENDING}
    vp.MANIFEST.write_text(json.dumps(data), encoding="utf-8")
    fake_edge.outcome = handshake_error(403)
    logs = []
    result = vp.generate(["en-US-AriaNeural"], log=logs.append)
    assert len(fake_edge.calls) == 1  # a refusal is final: one request, no retry storm, no second voice
    assert any(l.startswith("FAILED   en-US-AriaNeural") and "refused the connection" in l for l in logs)
    assert not any("SECRET" in l for l in logs)  # the handshake token never reaches the log
    assert not (folder / "en-US-AriaNeural.wav").exists()
    assert record_of("en-US-AriaNeural", result)["preview"]["status"] == vp.PREVIEW_PENDING and result["_failures"]


def test_an_edge_clip_that_comes_back_stereo_or_wrong_is_rejected_not_published(folder, fake_edge, monkeypatch):
    monkeypatch.setattr(FakeCommunicate, "save", lambda self, path, *_: _write_stereo(path))
    before = folder_state(folder)
    result = vp.generate(["en-US-SteffanNeural"], log=lambda m: None)
    assert result["_failures"] and folder_state(folder) == before  # the previous good preview is untouched


async def _write_stereo(path):
    write_content_as(path, seconds=10.5, channels=2)


def test_a_kokoro_preview_runs_the_production_entry_with_zero_pauses_and_writes_a_pcm16_wav(tmp_path, monkeypatch):
    """(Pinned on Chatterbox Turbo's entry point until v0.9.0 P01-D; Kokoro's follows the same rule.)"""
    from act.features.tts.engines import kokoro as kokoro_synth
    from act.features.tts import voices as voice_registry

    entry = next(e for e in voice_registry.VOICES if e.voice_id == "am_michael")
    original = kokoro_synth._export_mp3
    seen = {}

    def fake_entry(source, output, **kwargs):
        seen.update(source=Path(source).read_text("utf-8"), kwargs=kwargs)
        kokoro_synth._export_mp3(np.full(24000 * 10, 0.1, dtype="float32"), 24000, output)

    monkeypatch.setattr(kokoro_synth, "kokoro_file_to_mp3", fake_entry)
    text_path = tmp_path / "sample.txt"
    text_path.write_text(vp.SAMPLE_TEXT, encoding="utf-8")
    vp.synthesize(entry, text_path, tmp_path / "out.wav")
    assert seen == {"source": vp.SAMPLE_TEXT, "kwargs": {"voice_id": "am_michael", "end_silence_ms": 0,
                                                         "chunk_pause_ms": 0}}  # the registered voice, the shared text, no pauses
    assert sf.info(str(tmp_path / "out.wav")).subtype == "PCM_16" and sf.info(str(tmp_path / "out.wav")).samplerate == 24000
    assert kokoro_synth._export_mp3 is original  # the production encoder is put back


def test_the_kokoro_encoder_swap_is_undone_even_when_the_engine_fails(tmp_path, monkeypatch):
    from act.features.tts.engines import kokoro as kokoro_synth
    from act.features.tts import voices as voice_registry

    entry = next(e for e in voice_registry.VOICES if e.voice_id == "af_bella")
    original = kokoro_synth._export_mp3

    def explode(*args, **kwargs):
        raise RuntimeError("the model fell over")

    monkeypatch.setattr(kokoro_synth, "kokoro_file_to_mp3", explode)
    text_path = tmp_path / "sample.txt"
    text_path.write_text(vp.SAMPLE_TEXT, encoding="utf-8")
    with pytest.raises(RuntimeError, match="fell over"):
        vp.synthesize(entry, text_path, tmp_path / "out.wav")
    assert kokoro_synth._export_mp3 is original  # a failed take must not leave the app's encoder replaced


def registered(voice_id):
    from act.features.tts import voices as voice_registry

    return next(e for e in voice_registry.VOICES if e.voice_id == voice_id)


@pytest.fixture()
def fake_omnivoice(tmp_path_factory, monkeypatch):
    """The OmniVoice entry point's own last steps (its real publication and encoder seam) after a stand-in for the worker."""
    from act.features.tts.engines import kokoro as kokoro_synth
    from act.features.tts.engines import local_synthesis
    from act.features.tts.engines.omnivoice import synth as omnivoice_synth

    calls = []

    def entry_point(source, output, voice_id, end_silence_ms=0, chunk_pause_ms=700, log=print, *, encoder, **kwargs):
        calls.append({"source": Path(source).read_text("utf-8"), "voice_id": voice_id, "end_silence_ms": end_silence_ms,
                      "chunk_pause_ms": chunk_pause_ms, "other": kwargs})
        log("OmniVoice is running on the GPU: Test GPU (model 1.0 s, clone prompt created in 0.1 s).")
        work = tmp_path_factory.mktemp("job")  # the real one is in the engine's own jobs folder, never beside the output
        t = np.arange(24000 * 10) / 24000
        pcm = (0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32")
        pcm[:3600] = 0
        fake.pcm = pcm
        local_synthesis.publish_mp3(pcm, 24000, output, None, work_dir=work, encoder=encoder)

    fake = type("Fake", (), {"calls": calls, "pcm": None})()
    monkeypatch.setattr(omnivoice_synth, "omnivoice_file_to_mp3", entry_point)
    monkeypatch.setattr(kokoro_synth, "kokoro_file_to_mp3", lambda *a, **k: pytest.fail("Kokoro stood in for OmniVoice"))
    monkeypatch.setattr(vp, "_synthesize_edge", lambda *a, **k: pytest.fail("Edge stood in for OmniVoice"))
    monkeypatch.setattr(vp, "application_commit", lambda: "b" * 40)
    return fake


@pytest.mark.parametrize("voice_id", OMNIVOICE_IDS)
def test_an_omnivoice_preview_is_the_production_entrys_own_pcm_for_exactly_that_voice(fake_omnivoice, tmp_path, voice_id):
    from act.features.tts.engines.omnivoice import runtime as ov

    text_path = tmp_path / "sample.txt"
    text_path.write_text(vp.SAMPLE_TEXT, encoding="utf-8")
    facts = vp.synthesize(registered(voice_id), text_path, tmp_path / "out.wav")
    # the shared sentence, the registered voice, no pauses, and every other argument the production default (the engine
    # environment, the worker, the references, the locks and the availability answer are never replaced here)
    assert fake_omnivoice.calls == [{"source": vp.SAMPLE_TEXT, "voice_id": voice_id, "end_silence_ms": 0,
                                     "chunk_pause_ms": 0, "other": {}}]
    info = sf.info(str(tmp_path / "out.wav"))
    assert (info.format, info.subtype, info.samplerate, info.channels) == ("WAV", "PCM_16", 24000, 1)
    samples, _rate = sf.read(str(tmp_path / "out.wav"), dtype="int16")
    expected = np.clip(np.round(fake_omnivoice.pcm * 32767), -32768, 32767)
    assert np.max(np.abs(samples[:expected.size].astype(int) - expected.astype(int))) <= 1  # lossless: never an MP3 decoded back
    manifest_ = ov.load_manifest()
    assert facts == {"engine": {"omnivoice": manifest_["engine"]["omnivoice"], "model": manifest_["model"]["repo"],
                                "model_revision": manifest_["model"]["revision"], "pipeline_revision": 1,
                                "device": "GPU: Test GPU"},
                     "reference_sha256": ov.get_voice(voice_id).reference_sha256, "application_commit": "b" * 40}


def test_each_omnivoice_voice_is_bound_to_its_own_registered_reference():
    from act.features.tts.engines.omnivoice import runtime as ov

    recorded = {v["voice_id"]: v["preview"]["reference_sha256"] for v in manifest()["voices"] if v["backend"] == "omnivoice"}
    assert recorded == {v.voice_id: v.reference_sha256 for v in ov.OMNIVOICE_VOICES} and len(set(recorded.values())) == 6
    assert {vid: vp.sha256_file(ov.reference_path(ov.get_voice(vid))) for vid in OMNIVOICE_IDS} == recorded


@pytest.mark.parametrize("voice_id, backend", [("af_heart", "omnivoice"), ("omnivoice-male-1", "kokoro"),
                                               ("omnivoice-male-1", "edge"), ("omnivoice-male-9", "omnivoice")])
def test_a_voice_is_never_sent_to_an_engine_the_registry_does_not_give_it(fake_omnivoice, tmp_path, voice_id, backend):
    entry = type("Entry", (), {"backend": backend, "voice_id": voice_id, "timing_preset": {"rate": "+0%"}})()
    with pytest.raises(vp.PreviewError, match="not registered with the engine"):
        vp.synthesize(entry, tmp_path / "s.txt", tmp_path / "o.wav")
    assert fake_omnivoice.calls == [] and not (tmp_path / "o.wav").exists()


def test_an_omnivoice_preview_is_published_with_its_record_and_the_other_files_stay(folder, fake_omnivoice):
    before = folder_state(folder)
    data = vp.generate(["omnivoice-female-1"], log=lambda m: None)
    assert not data["_failures"] and [c["voice_id"] for c in fake_omnivoice.calls] == ["omnivoice-female-1"]
    preview = record_of("omnivoice-female-1")["preview"]
    assert set(preview) == {"status", "file", "sha256", "duration_s", "sample_rate", "generated_on", "bytes", "engine",
                            "reference_sha256", "application_commit"}
    path = folder / "omnivoice-female-1.wav"
    assert preview["bytes"] == path.stat().st_size and preview["sha256"] == vp.sha256_file(path)
    assert vp.check(None, folder) == []
    after = folder_state(folder)

    def same(name):  # a checkout may hold the two documents with CRLF; the tool writes LF
        old, new = before.get(name), after.get(name)
        return old == new or (not name.endswith(".wav") and old and old.replace(b"\r\n", b"\n") == new)

    changed = {name for name in {*before, *after} if not same(name)}
    assert changed == {"omnivoice-female-1.wav", "previews.json"}  # the README states no hash, so it reads the same


@pytest.mark.parametrize("reason", ["the engine is not installed", "its reference recording cannot be used"])
def test_an_unavailable_omnivoice_voice_stays_as_it_was_and_nothing_stands_in(folder, fake_omnivoice, monkeypatch, reason):
    from act.features.tts.engines.omnivoice import runtime as ov
    from act.features.tts.engines.omnivoice import synth as omnivoice_synth

    def refuse(*args, **kwargs):
        raise ov.OmniVoiceUnavailable(reason)

    monkeypatch.setattr(omnivoice_synth, "omnivoice_file_to_mp3", refuse)
    before = folder_state(folder)
    data = vp.generate(["omnivoice-male-4"], log=lambda m: None)
    assert len(data["_failures"]) == 1 and reason in data["_failures"][0] and folder_state(folder) == before


@pytest.mark.parametrize("failing", ["save_manifest", "write_readme"])
def test_an_omnivoice_publish_that_fails_puts_audio_manifest_and_readme_back(folder, fake_omnivoice, monkeypatch, failing):
    before = folder_state(folder)
    monkeypatch.setattr(vp, failing, boom)
    with pytest.raises(OSError, match="disk full"):
        vp.generate(["omnivoice-male-3"], log=lambda m: None)
    assert folder_state(folder) == before and not (folder / ".scratch").exists()


def test_an_omnivoice_take_without_its_provenance_is_not_published(folder, monkeypatch):
    """A route that did not say what made the audio (a stand-in, a lossy detour) cannot reach the gallery."""
    monkeypatch.setattr(vp, "synthesize", succeed)  # valid audio, but no engine, reference or commit
    before = folder_state(folder)
    with pytest.raises(vp.PreviewError, match="inconsistent"):
        vp.generate(["omnivoice-male-2"], log=lambda m: None)
    assert folder_state(folder) == before


def test_the_provenance_commit_is_the_last_application_commit_and_uncommitted_application_code_is_refused(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "src" / "act").mkdir(parents=True)

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false", *args],
                              cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    (repo / "src" / "act" / "a.py").write_text("one\n", encoding="utf-8")
    git("add", "src")
    git("commit", "-q", "-m", "application")
    application = git("rev-parse", "HEAD")
    (repo / "notes.md").write_text("a document\n", encoding="utf-8")
    git("add", "notes.md")
    git("commit", "-q", "-m", "document")
    monkeypatch.setattr(vp, "ROOT", repo)
    assert vp.application_commit() == application != git("rev-parse", "HEAD")
    (repo / "src" / "act" / "b.py").write_text("not committed\n", encoding="utf-8")
    with pytest.raises(vp.PreviewError, match="uncommitted"):
        vp.application_commit()


def test_neither_a_reference_recording_nor_its_transcript_is_in_the_gallery():
    from act.features.tts.engines.omnivoice import runtime as ov

    published = {vp.sha256_file(p) for p in vp.PREVIEW_DIR.glob("*.wav")}
    text = (vp.PREVIEW_DIR / "previews.json").read_text("utf-8") + vp.README.read_text("utf-8")
    for voice_id in OMNIVOICE_IDS:
        spec = ov.reference_spec(voice_id)
        assert spec.wav_sha256 not in published, voice_id
        words = spec.text.split()
        assert len(words) >= 5 and not any(" ".join(words[i:i + 5]) in text for i in range(len(words) - 4)), voice_id


@pytest.mark.parametrize("backend", ["mystery", "qwen3", "chatterbox"])
def test_a_backend_with_no_preview_path_is_refused_not_guessed(tmp_path, backend):
    entry = type("Entry", (), {"backend": backend, "voice_id": "x"})()
    with pytest.raises(vp.PreviewError, match="no preview path"):
        vp.synthesize(entry, tmp_path / "s.txt", tmp_path / "o.wav")


# --------------------------------------------------------------------------- #
# Direct raw links; no preview records a clone generation profile any more
# --------------------------------------------------------------------------- #
def test_every_available_preview_has_a_direct_raw_wav_link_to_a_file_that_exists():
    text = vp.README.read_text("utf-8")
    links = re.findall(r"\[([^\]]+\.wav)\]\(([^)]+)\)", text)
    available = [v["preview"]["file"] for v in manifest()["voices"] if v["preview"]["status"] == vp.PREVIEW_GENERATED]
    assert [name for name, _ in links] == available and len(links) == 20  # one link per available preview, in registry order
    for name, url in links:
        # v0.9.0 P09-E: relative, so GitHub resolves it on whichever branch, tag or commit the page is read from; "?raw=true"
        # is GitHub's own switch from the file's page to its bytes. No branch or commit is named, so none can go stale.
        assert url == f"{name}?raw=true" and (vp.PREVIEW_DIR / name).is_file()
    assert "/raw/" not in text and "/blob/" not in text and "github.com" not in text
    assert "not an approval of its audio quality" in text and "saves the file" in text  # honest about downloads and about quality


@pytest.mark.parametrize("field", ["generation_profile", "transcript", "seed_take", "leading_fragment_trimmed_ms",
                                   "read_back_checked"])
def test_no_preview_may_record_a_clone_generation_field_any_more(field):
    """Only a Qwen3-TTS clone preview recorded these (removed in v0.9.0 P01-C): on any record now each is a problem that
    stops the README, so a stale or hand-edited clone record cannot be published as a current preview."""
    data = complete_set(manifest())
    assert vp.manifest_problems(data) == []
    record_of("af_heart", data)["preview"][field] = 0
    problems = vp.manifest_problems(data)
    assert any(f"af_heart: records {field}, which only a Qwen3-TTS clone preview had" in p for p in problems), problems
    with pytest.raises(vp.PreviewError, match="inconsistent"):
        vp.render_readme(data)


def test_a_generated_preview_records_its_file_and_audio_facts_and_nothing_of_a_clone(folder, monkeypatch):
    monkeypatch.setattr(vp, "synthesize", succeed)
    data = vp.generate(["en-US-AvaNeural", "af_heart"], log=lambda m: None)
    assert not data["_failures"]
    for voice_id in ("en-US-AvaNeural", "af_heart"):
        preview = record_of(voice_id, data)["preview"]
        assert set(preview) == {"status", "file", "sha256", "duration_s", "sample_rate", "generated_on"}, voice_id
    assert vp.check({k: v for k, v in data.items() if k != "_failures"}, folder) == []


def test_the_command_line_hands_generate_the_voice_ids_and_refuses_the_removed_clone_options(monkeypatch, capsys):
    seen = {}
    monkeypatch.setattr(vp, "generate", lambda ids, **k: seen.update(ids=ids, kwargs=k) or {"voices": [], "_failures": []})
    monkeypatch.setattr(vp, "counts", lambda d: {})
    assert vp.main(["generate", "af_heart", "bm_george"]) == 0
    assert seen == {"ids": ["af_heart", "bm_george"], "kwargs": {}}
    assert vp.main(["generate"]) == 0 and seen["ids"] is None
    seen.clear()
    for argv in (["generate", "--provisional-transcripts", "af_heart"], ["generate", "--takes", "3", "af_heart"]):
        assert vp.main(argv) == 3 and seen == {}  # refused before anything ran
        assert "not an option" in capsys.readouterr().out


# --------------------------------------------------------------------------- #
# A preview must open from silence; nothing trims an abrupt opening away
# --------------------------------------------------------------------------- #
def test_a_clip_that_begins_mid_sound_is_rejected_and_one_that_begins_from_silence_is_not(tmp_path):
    assert vp.audio_problems(write_wav(tmp_path / "ok.wav")) == []
    problems = vp.audio_problems(write_wav(tmp_path / "abrupt.wav", lead=0))
    assert any("begins mid-sound" in p for p in problems), problems
    # a quiet fragment is tolerated only below the threshold: -50 dBFS in the first 10 ms
    faint = write_wav(tmp_path / "faint.wav", amplitude=0.2, lead=0.15)
    data, rate = sf.read(str(faint), dtype="float32")
    data[:240] = 10 ** (-60 / 20)
    sf.write(str(faint), data, rate, subtype="PCM_16")
    assert vp.audio_problems(faint) == []


def test_the_published_previews_all_begin_from_silence():
    for record in manifest()["voices"]:
        if record["preview"]["status"] == vp.PREVIEW_GENERATED:
            assert not any("begins mid-sound" in p for p in vp.audio_problems(vp.PREVIEW_DIR / record["preview"]["file"])), record["voice_id"]


RATE = 24000


def burst(seconds, hz=200, amplitude=0.2):
    t = np.arange(int(RATE * seconds)) / RATE
    return (amplitude * np.sin(2 * np.pi * hz * t)).astype("float32")


def silence(seconds):
    return np.zeros(int(RATE * seconds), dtype="float32")


@pytest.mark.parametrize("voice_id", ["af_heart", "en-US-AndrewNeural"])
def test_an_abrupt_start_fails_for_every_voice_and_nothing_trims_it_away(folder, monkeypatch, voice_id):
    """A short opening sound before a pause (what a clone's reference leftover looked like) is never cut: it fails, once."""
    calls = []

    def synth(entry, text_path, out_wav):
        calls.append(entry.voice_id)
        sf.write(str(out_wav), np.concatenate([burst(0.24), silence(0.45), burst(10.0, amplitude=0.1)]), RATE, subtype="PCM_16")

    monkeypatch.setattr(vp, "synthesize", synth)
    before = folder_state(folder)
    data = vp.generate([voice_id], log=lambda m: None)
    assert data["_failures"] and "begins mid-sound" in data["_failures"][0]
    assert calls == [voice_id] and folder_state(folder) == before  # one render, no retake; the published file is kept


# --------------------------------------------------------------------------- #
# v0.7.0 P02A: a metadata-only label sync (cosmetic registry edits need new metadata, never new audio)
# --------------------------------------------------------------------------- #
def _audio_hashes(folder_path: Path) -> dict:
    return {p.name: vp.sha256_file(p) for p in sorted(folder_path.glob("*.wav"))}


def _stress_registry(monkeypatch, name="interleaved"):
    """The 20 collection rows relabelled "1".."20" and reordered, in memory only.

    "interleaved" deals the engines out in turn (Edge, Kokoro, Edge, ...) until each row is placed once. (The orders were
    borrowed from ``test_voice_labels`` while they covered exactly the collection; v0.9.0 made the collection 20 rows in
    P01-C, 14 in P01-D and the whole roster of 20 in P09-E, so they are built here from it.)"""
    from act.features.tts import voices as voice_registry

    rows = vp.registry_voices()
    if name == "reversed":
        order = list(range(len(rows)))[::-1]
    else:
        queues = [[i for i, e in enumerate(rows) if e.backend == b] for b in vp.PREVIEW_BACKENDS]
        order = [q.pop(0) for _ in range(max(map(len, queues))) for q in queues if q]
    assert sorted(order) == list(range(len(rows))) and order != list(range(len(rows)))
    voices = [replace(rows[i], display_label=str(n)) for n, i in enumerate(order, start=1)]
    monkeypatch.setattr(voice_registry, "VOICES", voices)
    return voices


def _no_audio_path(monkeypatch):
    """Every way the tool can make, read or download audio raises, so a sync that tried would fail loudly."""
    def refuse(*_a, **_k):
        raise AssertionError("a metadata-only sync touched an audio path")

    for name in ("synthesize", "_synthesize_edge", "generate", "publish", "audio_problems", "trim_edges"):
        monkeypatch.setattr(vp, name, refuse)


@pytest.mark.parametrize("name", ["reversed", "interleaved"])
def test_a_label_sync_changes_only_labels_and_order_and_never_the_audio(folder, monkeypatch, name):
    live = {p: p.read_bytes() for p in (REPO_ROOT / "files" / "voice-previews").iterdir()}
    before = manifest()
    audio = _audio_hashes(folder)
    voices = _stress_registry(monkeypatch, name)
    _no_audio_path(monkeypatch)

    assert vp.main(["sync-labels"]) == 0
    after = manifest()
    assert [v["voice_id"] for v in after["voices"]] == [e.voice_id for e in voices]  # the edited order
    assert [v["label"] for v in after["voices"]] == [str(n) for n in range(1, len(voices) + 1)]  # the edited labels
    assert vp.label_sync_problems(before, after) == []  # nothing else moved: files, hashes, history, rights
    old = {v["voice_id"]: v for v in before["voices"]}
    for record in after["voices"]:
        assert {**record, "label": None} == {**old[record["voice_id"]], "label": None}
    assert _audio_hashes(folder) == audio and len(audio) == 20  # every WAV byte-identical
    readme = vp.README.read_text("utf-8")
    assert readme == vp.render_readme(after) and "| 1 |" in readme and "Edge Male - Steffan" not in readme
    # the live, tracked folder was never written
    assert {p: p.read_bytes() for p in (REPO_ROOT / "files" / "voice-previews").iterdir()} == live


def test_after_a_label_sync_the_folder_checks_clean_and_before_it_the_stale_labels_are_named(folder, monkeypatch):
    _stress_registry(monkeypatch)
    problems = vp.check()
    assert any("labels differ from the registry" in p and "run sync-labels" in p for p in problems), problems
    data = vp.sync_labels(manifest())
    vp.save_manifest(data)
    vp.write_readme(data)
    assert vp.check() == []


def test_the_committed_manifest_already_carries_the_registrys_labels():
    """Negative control for the check above: with the shipped registry, nothing is stale."""
    from act.features.tts import voices as voice_registry

    assert [v["label"] for v in manifest()["voices"]] == [e.display_label for e in vp.registry_voices()]
    assert [e.display_label for e in vp.registry_voices()] == [e.display_label for e in voice_registry.VOICES]
    assert vp.sync_labels(manifest()) == manifest()  # a label sync of an up-to-date manifest is a no-op


def test_a_label_sync_refuses_a_roster_or_engine_change_and_leaves_the_data_alone(monkeypatch):
    from dataclasses import replace

    from act.features.tts import voices as voice_registry

    data = manifest()
    snapshot = json.dumps(data, sort_keys=True)
    shipped = vp.registry_voices()
    assert len(shipped) == len(voice_registry.VOICES) == 20
    extra = replace(shipped[0], voice_id="en-US-NewNeural", display_label="Edge - New")
    for voices, expected in ((shipped[:-1], "list different voices"), (shipped + [extra], "list different voices"),
                             ([replace(shipped[5], backend="edge")] + shipped[:5] + shipped[6:], "identity change")):
        with pytest.raises(vp.PreviewError, match=expected):
            vp.sync_labels(data, voices)
        assert json.dumps(data, sort_keys=True) == snapshot


def test_the_label_sync_guard_catches_every_non_cosmetic_change():
    """Negative controls on the guard itself: each of these edits must be reported."""
    before = manifest()
    edits = {
        "file": lambda d: d["voices"][0]["preview"].__setitem__("file", "other.wav"),
        "sha256": lambda d: d["voices"][1]["preview"].__setitem__("sha256", "0" * 64),
        "rights": lambda d: d["voices"][2]["rights"].__setitem__("status", vp.RIGHTS_UNRESOLVED),
        "backend": lambda d: d["voices"][3].__setitem__("backend", "kokoro"),
        "generated_on": lambda d: d["voices"][4]["preview"].__setitem__("generated_on", "2099-01-01"),
        "sample_text": lambda d: d.__setitem__("sample_text", "Different words."),
        "owner_decision": lambda d: d["owner_decision"].__setitem__("date", "2099-01-01"),
        "dropped voice": lambda d: d["voices"].pop(),
    }
    for what, edit in edits.items():
        after = json.loads(json.dumps(before))
        edit(after)
        assert vp.label_sync_problems(before, after), what
    relabelled = json.loads(json.dumps(before))
    relabelled["voices"].reverse()
    relabelled["voices"][0]["label"] = "Renamed"
    assert vp.label_sync_problems(before, relabelled) == []  # labels and order alone are fine


def test_a_label_sync_whose_result_fails_the_guard_writes_nothing(folder, monkeypatch):
    _stress_registry(monkeypatch)
    monkeypatch.setattr(vp, "label_sync_problems", lambda before, after: ["simulated stray change"])
    manifest_bytes, readme_bytes = vp.MANIFEST.read_bytes(), vp.README.read_bytes()
    assert vp.main(["sync-labels"]) == 3
    assert vp.MANIFEST.read_bytes() == manifest_bytes and vp.README.read_bytes() == readme_bytes
