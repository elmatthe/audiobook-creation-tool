"""v0.9.0 P01-B — the local engines' shared synthesis path (``act.features.tts.engines.local_synthesis``): the chunk planner, assembly with
the pause policy, chunk-audio validation, the contained FFmpeg encode, atomic publication and worker-event parsing.

Moved here, unchanged in what they assert, from ``test_qwen3_synth.py`` when the code left ``tts/qwen3_synth.py``
(``Qwen3Failed`` is ``local_synthesis.SynthesisFailed`` itself). The planner is exercised at the ceiling those tests
always used (600 characters, Qwen3's); every engine passes its own ceiling to the same planner. Two planner tests that
ran through Qwen3's text preparation are added here on plain text. FFmpeg is a stand-in where it runs at all.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from act.runtime.process import job as process_containment
from act.core.cancellation import ConversionCancelled
from act.features.tts.engines import local_synthesis

#: The ceiling these planner tests were written at (Qwen3's ``QWEN3_MAX_CHUNK_CHARS``); any engine's ceiling uses the same
#: planner.
MAX_CHARS = 600


RATE = 24000


def tone(seconds: float) -> np.ndarray:
    return np.full(int(RATE * seconds), 0.25, dtype="float32")


# --------------------------------------------------------------------------- #
# The chunk planner
# --------------------------------------------------------------------------- #
def test_sentences_pack_up_to_the_ceiling_and_an_overlong_sentence_splits_at_clauses_then_words():
    sentence = "This is a sentence of moderate length. "
    paragraph = (sentence * 40).strip()  # ~1,560 characters in 40 sentences
    chunks = local_synthesis.plan_chunks(paragraph, 600)
    assert len(chunks) == 3 and all(len(c.text) <= 600 for c in chunks)
    assert [c.boundary for c in chunks] == ["sentence", "sentence", "end"]  # cut only at whole sentences

    clauses = "alpha beta gamma, " * 80
    chunks = local_synthesis.plan_chunks(clauses.strip().rstrip(",") + ".", 600)
    assert len(chunks) >= 2 and all(len(c.text) <= 600 for c in chunks)
    assert chunks[0].boundary == "clause"  # a long sentence is cut at punctuation first

    words = " ".join(["word"] * 400) + "."
    chunks = local_synthesis.plan_chunks(words, 600)
    assert all(len(c.text) <= 600 for c in chunks) and chunks[0].boundary == "word"

    with pytest.raises(local_synthesis.ChunkPlanError, match="single word"):
        local_synthesis.plan_chunks("x" * 700, 600)
    with pytest.raises(local_synthesis.ChunkPlanError, match="no chunks"):
        local_synthesis.plan_chunks("   ", MAX_CHARS)
    with pytest.raises(ValueError):
        local_synthesis.plan_chunks("text", 10)


@pytest.mark.parametrize("token", ["Dr.", "Mr.", "St.", "J.", "U.S."])
def test_an_abbreviation_never_ends_a_sentence_where_it_would_change_the_chunking(token):
    """Built at the ceiling so a wrongly detected boundary visibly moves text from one chunk to the next.

    A 585-character sentence leaves room for exactly the abbreviation (but not for the sentence after it) in the
    first chunk. If ``Dr.``/``J.``/``e.g.`` were taken for a sentence end, greedy packing would glue it onto the END of
    the first chunk and strand the name that belongs to it at the start of the second.
    """
    lead = " ".join(["aaaa"] * 117) + "."  # exactly 585 characters
    assert len(lead) == 585
    chunks = local_synthesis.plan_chunks(f"{lead} {token} Smith went home.", 600)
    assert [c.text for c in chunks] == [lead, f"{token} Smith went home."]


def test_verify_plan_rejects_a_plan_that_lost_or_reordered_text():
    text = "First sentence here. Second sentence here."
    chunks = local_synthesis.plan_chunks(text, MAX_CHARS)
    broken = [local_synthesis.Chunk(0, chunks[0].start, chunks[0].end, "First sentence", "end", 0)]
    with pytest.raises(local_synthesis.ChunkPlanError):
        local_synthesis.verify_plan(text, broken)
    with pytest.raises(local_synthesis.ChunkPlanError, match="out of order"):
        local_synthesis.verify_plan(text, [local_synthesis.Chunk(0, 10, 20, text[10:20], "x", 0),
                                           local_synthesis.Chunk(1, 0, 8, text[0:8], "x", 0)])


# --------------------------------------------------------------------------- #
# Assembly and the existing pause policy (Q6)
# --------------------------------------------------------------------------- #
def test_assembly_follows_the_local_engine_policy_exactly():
    """v0.7.0 P01B (Q1) replaced v0.6.6's gap after EVERY chunk (the last too): the pause now goes only between chunks.
    ``end_silence_ms`` stays an internal/diagnostic argument here; production always passes 0 (below)."""
    audio = [tone(0.5), tone(1.0), tone(0.25)]
    pcm, report = local_synthesis.assemble(audio, RATE, chunk_pause_ms=700, end_silence_ms=0)
    gap = int(RATE * 0.7)
    assert pcm.size == sum(a.size for a in audio) + 2 * gap  # two gaps for three chunks; nothing after the last
    assert report == {"sample_rate": RATE, "chunks": 3, "speech_samples": sum(a.size for a in audio),
                      "gap_samples": gap, "end_silence_samples": 0, "total_samples": pcm.size}
    first = audio[0].size
    assert np.all(pcm[:first] == 0.25) and np.all(pcm[first:first + gap] == 0.0)  # speech, then silence, in order
    assert np.all(pcm[first + gap:first + gap + audio[1].size] == 0.25)
    assert np.all(pcm[-audio[2].size:] == 0.25)  # the file ends on the last chunk's own final sample
    one, _ = local_synthesis.assemble([tone(0.5)], RATE, chunk_pause_ms=700, end_silence_ms=0)
    assert one.size == tone(0.5).size  # a single chunk gets no pause at all
    diagnostic, report = local_synthesis.assemble(audio, RATE, chunk_pause_ms=700, end_silence_ms=3000)  # the retained argument
    assert diagnostic.size == pcm.size + int(RATE * 3.0) and report["end_silence_samples"] == int(RATE * 3.0)


def test_zero_pauses_add_no_samples_and_negative_values_are_treated_as_zero():
    audio = [tone(0.1), tone(0.1)]
    pcm, report = local_synthesis.assemble(audio, RATE, chunk_pause_ms=0, end_silence_ms=0)
    assert pcm.size == sum(a.size for a in audio) and report["gap_samples"] == report["end_silence_samples"] == 0
    pcm, _ = local_synthesis.assemble(audio, RATE, chunk_pause_ms=-5, end_silence_ms=-5)
    assert pcm.size == sum(a.size for a in audio)


def test_assembly_takes_its_pauses_from_the_voice_preset_the_gui_freezes():
    """The GUI passes the voice's paragraph pause as the chunk pause; its end pause is 0 since v0.7.0 Q1."""
    from act.features.tts import voices as voice_registry

    # A cloned voice's preset (Chatterbox Turbo's chatterbox-female-1, the same 700/0 preset, until v0.9.0 P01-D).
    entry = next(v for v in voice_registry.VOICES if v.voice_id == "omnivoice-female-1")
    preset = entry.timing_preset
    pcm, report = local_synthesis.assemble([tone(0.2), tone(0.2)], RATE, chunk_pause_ms=int(preset["paragraphpause"]),
                              end_silence_ms=int(preset["end_pause"]))
    assert report["gap_samples"] == int(RATE * 0.7) and report["end_silence_samples"] == 0
    assert pcm.size == 2 * tone(0.2).size + int(RATE * 0.7)


@pytest.mark.parametrize("bad, message", [
    (np.zeros(0, dtype="float32"), "empty"),
    (np.array([0.0, np.nan], dtype="float32"), "non-finite"),
    (np.zeros((4, 2), dtype="float32"), "mono"),
])
def test_bad_chunk_audio_stops_assembly_instead_of_producing_audio_that_merely_looks_complete(bad, message):
    with pytest.raises(local_synthesis.AssemblyError, match=message):
        local_synthesis.validate_chunk_audio(bad, RATE, None)
    with pytest.raises(local_synthesis.AssemblyError, match="sample rate changed"):
        local_synthesis.validate_chunk_audio(tone(0.1), 16000, RATE)
    with pytest.raises(local_synthesis.AssemblyError):
        local_synthesis.assemble([], RATE, chunk_pause_ms=1, end_silence_ms=1)


# --------------------------------------------------------------------------- #
# Encoding and publication
# --------------------------------------------------------------------------- #
FAKE_FFMPEG = r"""
import json, os, sys, time
args = sys.argv[1:]
mode = os.environ.get("FAKE_FFMPEG_MODE", "ok")
out = args[-1]
if mode == "fail":
    open(out, "wb").write(b"HALF AN MP3")  # a failing encoder that had already started writing
    sys.stderr.write("[libmp3lame] Error initializing output stream: simulated\n")
    sys.exit(1)
if mode == "slow":
    time.sleep(60)
open(out, "wb").write(json.dumps({"args": args, "cwd": os.getcwd()}).encode())
"""


@pytest.fixture()
def fake_ffmpeg(tmp_path, monkeypatch):
    """A stand-in ffmpeg: a .cmd wrapper around a Python script, so the real spawn/poll/kill code runs."""
    script = tmp_path / "fake_ffmpeg.py"
    script.write_text(FAKE_FFMPEG, encoding="utf-8")
    wrapper = tmp_path / "fake_ffmpeg.cmd"
    wrapper.write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    return str(wrapper)


windows_only = pytest.mark.skipif(sys.platform != "win32", reason="the stand-in ffmpeg is a Windows .cmd wrapper")


@windows_only
def test_encode_runs_the_pinned_ffmpeg_with_the_shared_contract_and_keeps_every_scratch_file_in_the_job_folder(
        tmp_path, fake_ffmpeg, monkeypatch):
    import tempfile

    stray = tmp_path / "system-temp"
    stray.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(stray))  # anything written to "the system temp folder" lands here
    work = tmp_path / "work"
    work.mkdir()
    wav, mp3 = work / "in.wav", work / "out.mp3"
    sf.write(str(wav), tone(0.1), RATE)
    local_synthesis.encode_mp3(wav, mp3, "320k", work_dir=work, ffmpeg=fake_ffmpeg)
    seen = json.loads(mp3.read_bytes())
    assert seen["args"] == ["-y", "-nostdin", "-loglevel", "error", "-f", "wav", "-i", str(wav), "-f", "mp3",
                            "-codec:a", "libmp3lame", "-b:a", "320k", str(mp3)]
    assert Path(seen["cwd"]) == work
    assert list(stray.iterdir()) == []  # nothing outside the job folder, unlike pydub's own temporary files
    local_synthesis.encode_mp3(wav, mp3, None, work_dir=work, ffmpeg=fake_ffmpeg)
    assert json.loads(mp3.read_bytes())["args"][-2] == "192k"  # the shared default when the run names no bitrate


@windows_only
def test_a_failed_encode_reports_ffmpegs_own_message_and_leaves_no_partial_file(tmp_path, fake_ffmpeg, monkeypatch):
    monkeypatch.setenv("FAKE_FFMPEG_MODE", "fail")
    work = tmp_path / "work"
    work.mkdir()
    destination = tmp_path / "out" / "book.mp3"
    destination.parent.mkdir()
    destination.write_bytes(b"OLD GOOD FILE")

    def encoder(wav, mp3, bitrate, *, work_dir, cancel_check=None):
        local_synthesis.encode_mp3(wav, mp3, bitrate, work_dir=work_dir, cancel_check=cancel_check, ffmpeg=fake_ffmpeg)

    with pytest.raises(local_synthesis.SynthesisFailed, match=r"ffmpeg exit code 1\).*Error initializing output stream"):
        local_synthesis.publish_mp3(tone(0.1), RATE, destination, work_dir=work, encoder=encoder)
    assert destination.read_bytes() == b"OLD GOOD FILE"  # a failed run never damages an existing output
    assert [p.name for p in destination.parent.iterdir()] == ["book.mp3"]  # and leaves no .part behind


@windows_only
def test_cancelling_during_the_encode_stops_ffmpeg_and_leaves_the_destination_alone(tmp_path, fake_ffmpeg, monkeypatch):
    monkeypatch.setenv("FAKE_FFMPEG_MODE", "slow")
    work = tmp_path / "work"
    work.mkdir()
    destination = tmp_path / "book.mp3"
    destination.write_bytes(b"OLD GOOD FILE")
    started = time.monotonic()

    def encoder(wav, mp3, bitrate, *, work_dir, cancel_check=None):
        local_synthesis.encode_mp3(wav, mp3, bitrate, work_dir=work_dir, cancel_check=cancel_check, ffmpeg=fake_ffmpeg)

    with pytest.raises(ConversionCancelled):
        local_synthesis.publish_mp3(tone(0.1), RATE, destination, work_dir=work, encoder=encoder,
                       cancel_check=lambda: time.monotonic() - started > 0.5)
    assert time.monotonic() - started < 15  # the fake would run for 60 s
    assert destination.read_bytes() == b"OLD GOOD FILE"


def test_a_missing_ffmpeg_is_a_failed_encode_with_the_reason(tmp_path, monkeypatch):
    def unavailable():
        raise local_synthesis.ffmpeg_utils.FFmpegUnavailable("No verified FFmpeg is available on this computer yet.")

    monkeypatch.setattr(local_synthesis.ffmpeg_utils, "ffmpeg_cmd", unavailable)
    with pytest.raises(local_synthesis.SynthesisFailed, match="No verified FFmpeg"):
        local_synthesis.encode_mp3(tmp_path / "a.wav", tmp_path / "a.mp3", None, work_dir=tmp_path)


def test_publishing_is_atomic_and_cancel_wins_until_the_instant_of_the_move(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    destination = tmp_path / "out" / "book.mp3"
    destination.parent.mkdir()
    destination.write_bytes(b"OLD GOOD FILE")
    wavs = []

    def encoder(wav, mp3, bitrate, *, work_dir, cancel_check=None):
        wavs.append((wav.name, sf.info(str(wav)).subtype))
        mp3.write_bytes(b"NEW ENCODED FILE")

    local_synthesis.publish_mp3(tone(0.1), RATE, destination, work_dir=work, encoder=encoder)
    assert destination.read_bytes() == b"NEW ENCODED FILE" and wavs == [("encode.wav", "PCM_16")]
    assert [p.name for p in destination.parent.iterdir()] == ["book.mp3"]

    calls = {"n": 0}

    def cancel_on_the_third_look():
        calls["n"] += 1
        return calls["n"] >= 2  # look 1 follows the encode; look 2 is the last one, immediately before the move

    destination.write_bytes(b"OLD GOOD FILE")
    calls["n"] = 0
    with pytest.raises(ConversionCancelled):
        local_synthesis.publish_mp3(tone(0.1), RATE, destination, work_dir=work, encoder=encoder,
                       cancel_check=cancel_on_the_third_look)
    assert destination.read_bytes() == b"OLD GOOD FILE" and [p.name for p in destination.parent.iterdir()] == ["book.mp3"]


# --------------------------------------------------------------------------- #
# Worker events and the encoder's containment
# --------------------------------------------------------------------------- #
def test_event_parsing_distinguishes_noise_events_and_garbage():
    assert local_synthesis.parse_event("Loading weights...") is None
    assert local_synthesis.parse_event('@@EVENT {"event": "chunk", "index": 1}') == {"event": "chunk", "index": 1}
    assert local_synthesis.parse_event("@@EVENT {broken")["event"] == "_malformed"
    assert local_synthesis.parse_event('@@EVENT ["a list"]')["event"] == "_malformed"
    assert local_synthesis.parse_event('@@EVENT {"no_event_key": 1}')["event"] == "_malformed"


def test_the_ffmpeg_encode_may_go_without_a_job_because_it_starts_no_children(tmp_path, monkeypatch):
    seen = []

    class Done:
        returncode = 0
        act_job = None

        def poll(self):
            return 0

    monkeypatch.setattr(process_containment, "spawn", lambda cmd, **kwargs: seen.append(kwargs.get("require_job")) or Done())
    monkeypatch.setattr(process_containment, "release", lambda proc: None)
    local_synthesis.encode_mp3(tmp_path / "a.wav", tmp_path / "a.mp3", None, work_dir=tmp_path, ffmpeg="ffmpeg-for-the-test")
    assert seen == [None]


# --------------------------------------------------------------------------- #
# The planner on plain text (their Qwen3 copies, which ran through Qwen3's own text preparation, left with that engine)
# --------------------------------------------------------------------------- #
MANY = "\n\n".join(f"Paragraph number {i} says something quite different from the rest." for i in range(4))


def test_chunks_never_cross_a_paragraph_and_preserve_every_character_in_order():
    chunks = local_synthesis.plan_chunks(MANY, MAX_CHARS)
    assert len(chunks) == 4 and [c.paragraph for c in chunks] == [0, 1, 2, 3]
    assert [c.boundary for c in chunks] == ["paragraph"] * 3 + ["end"]
    assert "".join("".join(c.text.split()) for c in chunks) == "".join(MANY.split())
    assert all(a.end <= b.start for a, b in zip(chunks, chunks[1:]))  # ordered, non-overlapping source spans
    for c in chunks:
        assert "".join(MANY[c.start:c.end].split()) == "".join(c.text.split())


def test_a_blank_line_made_of_a_non_breaking_space_is_still_a_paragraph_break():
    text = "First paragraph.\n\u00a0\nSecond paragraph.\n \t \nThird.\r\n\r\nFourth."
    chunks = local_synthesis.plan_chunks(text, MAX_CHARS)
    assert [c.text for c in chunks] == ["First paragraph.", "Second paragraph.", "Third.", "Fourth."]
    assert [c.boundary for c in chunks] == ["paragraph", "paragraph", "paragraph", "end"]  # each earns a paragraph pause
