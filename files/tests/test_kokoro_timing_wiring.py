"""Kokoro timing wiring: chunk_pause_ms must reach the output, and no closing pause may.

v0.7.0 P01B (owner decision Q1) replaced the v0.6.6 contract that ``end_silence_ms`` and a pause after *every* chunk
lengthen the file: the pause now separates rendered chunks only, and ``end_silence_ms`` adds nothing.

_get_pipeline is monkeypatched to a fake yielding fixed audio, so neither the
kokoro package nor the 300 MB model is touched. Output duration is measured
with pydub, so a local ffmpeg is required — the module skips cleanly without one.
"""

from __future__ import annotations

import numpy as np
import pytest

from act.media.ffmpeg import utils as ffmpeg_utils

if not ffmpeg_utils.have_ffmpeg():  # pragma: no cover - environment guard
    pytest.skip("ffmpeg not available for pydub", allow_module_level=True)

ffmpeg_utils.configure_pydub()

from pydub import AudioSegment  # noqa: E402

import act.features.tts.engines.kokoro as ks  # noqa: E402

# 0.25 s of a steady tone at Kokoro's fixed 24 kHz sample rate, per pipeline call: a real sound, so the final-tail
# policy has an ending to keep (an all-silent fake would give it nothing to measure).
_FAKE_AUDIO = (0.3 * np.sin(2 * np.pi * 220 * np.arange(6000) / 24000)).astype(np.float32)


class _FakePipeline:
    def __call__(self, text, voice=None, speed=1.0, split_pattern=None):
        yield ("graphemes", "phonemes", _FAKE_AUDIO)


@pytest.fixture
def fake_pipeline(monkeypatch):
    monkeypatch.setattr(ks, "_get_pipeline", lambda lang_code: _FakePipeline())
    # v0.8.2 Phase 5C: Kokoro always renders in its worker (test_local_engine_worker.py); here the worker's half is the
    # same pipeline call in this process, so only the parent's flow is under test.
    monkeypatch.setattr(ks, "_worker_renderer", lambda lang_code, voice_id, speed, log, cancel_check: (
        lambda chunk: ks.render_with_pipeline(ks._get_pipeline(lang_code), chunk, voice_id, speed)))


# Long enough to split into exactly two chunks (split_into_chunks max is 3000
# chars), so chunk_pause_ms is applied twice and its effect is measurable.
_TWO_CHUNK_TEXT = ("This is a sentence that fills the chunk. " * 90).strip()


def _duration_ms(tmp_path, name: str, *, end_silence_ms: int, chunk_pause_ms: int) -> int:
    src = tmp_path / f"{name}.txt"
    src.write_text(_TWO_CHUNK_TEXT, encoding="utf-8")
    out = tmp_path / f"{name}.mp3"
    ks.kokoro_file_to_mp3(
        str(src),
        str(out),
        voice_id="af_heart",
        end_silence_ms=end_silence_ms,
        chunk_pause_ms=chunk_pause_ms,
        log=lambda s: None,
    )
    return len(AudioSegment.from_mp3(str(out)))


def test_text_splits_into_two_chunks():
    assert len(ks.split_into_chunks(_TWO_CHUNK_TEXT)) == 2


def test_kokoro_still_splits_at_three_thousand_characters():
    """Kokoro's chunk ceiling is unchanged and deterministic (moved here in v0.9.0 P01-D from the removed Chatterbox
    long-form suite, which pinned it beside Chatterbox's own 300-character ceiling)."""
    import inspect

    assert inspect.signature(ks.split_into_chunks).parameters["max_chars"].default == 3000
    prose = " ".join(f"Sentence number {i} runs on for a little while before it stops." for i in range(400))
    chunks = ks.split_into_chunks(prose)
    assert len(chunks) > 1 and max(len(c) for c in chunks) <= 3000 and max(len(c) for c in chunks) > 300
    assert chunks == ks.split_into_chunks(prose)


def test_an_explicit_end_silence_adds_no_closing_pause(tmp_path, fake_pipeline):
    """v0.6.6 lengthened this file by the 2000 ms asked for; Q1 forbids any closing pause, whoever asks."""
    base = _duration_ms(tmp_path, "end0", end_silence_ms=0, chunk_pause_ms=50)
    asked = _duration_ms(tmp_path, "end2000", end_silence_ms=2000, chunk_pause_ms=50)
    assert asked == base, f"end_silence_ms added {asked - base} ms after the last sound"
    # Two 250 ms chunks and the one 50 ms pause between them; nothing after the last chunk.
    assert abs(base - 550) <= 30, base


def test_chunk_pause_ms_separates_the_rendered_chunks_only(tmp_path, fake_pipeline):
    base = _duration_ms(tmp_path, "pause50", end_silence_ms=0, chunk_pause_ms=50)
    longer = _duration_ms(tmp_path, "pause1050", end_silence_ms=0, chunk_pause_ms=1050)
    # Two chunks -> one pause between them. v0.6.6 also put it after the last chunk (a delta of ~2000 ms).
    delta = longer - base
    assert 970 <= delta <= 1030, f"chunk_pause_ms is not exactly one between-chunk pause (delta={delta}ms)"
