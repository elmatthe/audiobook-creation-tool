"""local_synthesis.py — what every local engine's conversion shares: plan, assemble, encode once, publish whole.

Extracted unchanged from the Qwen3 engine's ``qwen3_synth`` in v0.9.0 P01-B (that engine was removed in P01-C);
OmniVoice (``omnivoice_synth``) uses it. An engine keeps its own worker, seeds, chunk ceiling and failure words; this module holds the parts that
are the same for all of them:

1. **Planning** (:func:`plan_chunks`): the prepared text in ordered chunks of whole sentences, never across a paragraph
   or title boundary, each with its exact span; an over-long sentence is cut at clause punctuation, then at a word
   boundary. The engine passes its own ceiling. :func:`chunk_source_spans` maps each chunk back to the decoded source.
2. **Assembly** (:func:`validate_chunk_audio`, :func:`assemble`): native-rate mono PCM joined with the voice preset's
   paragraph pause between chunks and nothing after the last one, with an exact accounting.
3. **Encode and publication** (:func:`encode_mp3`, :func:`publish_mp3`): the v0.7.0 final-tail policy, then ONE encode
   with the app's pinned FFmpeg and the shared MP3 contract, every scratch file in the job folder, Cancel honoured up
   to the instant the finished file is moved into place -- whole or not at all, never over a partial or existing file.
4. **Worker events** (:func:`parse_event`): the ``@@EVENT`` lines a local engine's worker prints.

It imports numpy and soundfile (application dependencies) and nothing from torch or a model stack, so the GUI process
never loads one.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import soundfile as sf

from act.media.ffmpeg import utils as ffmpeg_utils
from act.runtime.process import job as process_containment
from act.runtime.process import subprocess_utils
from act.core.cancellation import ConversionCancelled
from act.features.tts.audio import audio_tail
from act.features.tts.speech.pipeline import PreparedText

STDERR_TAIL_CHARS = 1500


class SynthesisFailed(RuntimeError):
    """This file could not be produced (its encode failed). The message is fit to show a user."""


# --------------------------------------------------------------------------- #
# Chunk plan with ordered source spans (ported from the evaluation's verified planner)
# --------------------------------------------------------------------------- #
class ChunkPlanError(RuntimeError):
    """The plan could not be built or did not preserve its source text."""


@dataclass(frozen=True)
class Chunk:
    index: int
    start: int  # offset of the first source character in the prepared text
    end: int  # exclusive
    text: str  # what the engine speaks: the source words, single-space separated
    boundary: str  # what follows this chunk: sentence | clause | word | paragraph | end
    paragraph: int

    def to_dict(self) -> dict:
        return asdict(self)


_CLOSERS = "\"'”’)]"
_OPENERS = "\"'“‘(["
_TERMINATOR = re.compile(r"([.!?…]+)([" + re.escape(_CLOSERS) + r"]*)$")
_DOTTED = re.compile(r"^(?:[A-Za-z]\.)+[A-Za-z]$")
_INITIAL = re.compile(r"^[A-Z]$")
_ABBREVIATIONS = frozenset({
    "dr", "mr", "mrs", "ms", "prof", "st", "capt", "col", "gen", "lt", "sgt", "jr", "sr", "mt", "ft",
    "vs", "no", "hon", "rev", "gov", "sen", "rep", "dept", "inc", "ltd", "co",
})
# Tried in order, and only for a sentence that is already over the ceiling.
_CLAUSE_LEVELS = ((";",), (":",), ("—", "–"), (",",))


def _is_sentence_end(word: str, next_word: Optional[str]) -> bool:
    match = _TERMINATOR.search(word)
    if not match:
        return False
    if next_word is None:
        return True
    core = word[:match.start()].lstrip(_OPENERS)
    if match.group(1) == ".":
        # Mr. / Dr. / St. ..., initials (J. R.), dotted forms (e.g., i.e.) never end a sentence.
        if core.lower() in _ABBREVIATIONS or _INITIAL.match(core) or _DOTTED.match(core):
            return False
    following = next_word.lstrip(_OPENERS)
    return not (following and following[0].islower())


def _joined_len(words: list[str], lo: int, hi: int) -> int:
    return sum(len(w) for w in words[lo:hi]) + max(0, hi - lo - 1)


def _ends_with(word: str, marks: tuple[str, ...]) -> bool:
    return word.rstrip(_CLOSERS).endswith(marks)


def _split_units(words: list[str], lo: int, hi: int, max_chars: int, level: int) -> list[list]:
    """Word range [lo, hi) into [lo, hi, boundary_after] units of at most ``max_chars``."""
    if _joined_len(words, lo, hi) <= max_chars:
        return [[lo, hi, None]]
    if level < len(_CLAUSE_LEVELS):
        marks = _CLAUSE_LEVELS[level]
        cuts = [i + 1 for i in range(lo, hi - 1) if _ends_with(words[i], marks)]
        if cuts:
            units: list[list] = []
            start = lo
            for cut in cuts + [hi]:
                piece = _split_units(words, start, cut, max_chars, level + 1)
                if cut != hi and piece[-1][2] is None:
                    piece[-1][2] = "clause"
                units.extend(piece)
                start = cut
            return units
        return _split_units(words, lo, hi, max_chars, level + 1)
    units, start, current = [], lo, 0
    for i in range(lo, hi):
        size = len(words[i])
        if size > max_chars:
            raise ChunkPlanError(f"a single word of {size} characters exceeds the {max_chars}-character ceiling")
        added = size if i == start else size + 1
        if current + added > max_chars:
            units.append([start, i, "word"])
            start, current = i, size
        else:
            current += added
    units.append([start, hi, None])
    return units


def _paragraph_spans(text: str) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for match in re.finditer(r"\n[^\S\n]*\n\s*", text):  # a blank line is any line of whitespace, NBSP included
        spans.append((pos, match.start()))
        pos = match.end()
    spans.append((pos, len(text)))
    return [(s, e) for s, e in spans if text[s:e].strip()]


def plan_chunks(text: str, max_chars: int) -> list[Chunk]:
    """Ordered chunks of whole sentences, never crossing a paragraph or title boundary.

    Every chunk carries the exact source span it came from. Sentences are packed greedily up to ``max_chars`` (the
    engine's own ceiling, e.g. ``omnivoice_synth.OMNIVOICE_MAX_CHUNK_CHARS``); an
    over-long sentence is cut at clause punctuation, then at a word boundary, and only there. The plan is verified
    against the source before it is returned.
    """
    if max_chars < 50:
        raise ValueError("max_chars is unreasonably small")
    chunks: list[Chunk] = []
    paragraphs = _paragraph_spans(text)
    for p_index, (p_start, p_end) in enumerate(paragraphs):
        matches = list(re.finditer(r"\S+", text[p_start:p_end]))
        words = [m.group(0) for m in matches]
        spans = [(p_start + m.start(), p_start + m.end()) for m in matches]
        units: list[list] = []
        lo = 0
        for i, word in enumerate(words):
            last = i == len(words) - 1
            if last or _is_sentence_end(word, words[i + 1]):
                sentence = _split_units(words, lo, i + 1, max_chars, 0)
                if sentence[-1][2] is None:
                    sentence[-1][2] = "sentence"
                units.extend(sentence)
                lo = i + 1
        merged: list[list] = []
        for unit in units:
            if merged and _joined_len(words, merged[-1][0], unit[1]) <= max_chars:
                merged[-1][1], merged[-1][2] = unit[1], unit[2]
            else:
                merged.append(list(unit))
        merged[-1][2] = "end" if p_index == len(paragraphs) - 1 else "paragraph"
        for u_lo, u_hi, boundary in merged:
            chunks.append(Chunk(
                index=len(chunks), start=spans[u_lo][0], end=spans[u_hi - 1][1],
                text=" ".join(words[u_lo:u_hi]), boundary=boundary, paragraph=p_index))
    verify_plan(text, chunks)
    return chunks


def verify_plan(text: str, chunks: list[Chunk]) -> None:
    """Every non-whitespace source character, once, in order; spans ordered and non-overlapping."""
    if not chunks:
        raise ChunkPlanError("the plan has no chunks")
    previous_end = 0
    for chunk in chunks:
        if not chunk.text.strip():
            raise ChunkPlanError(f"chunk {chunk.index} is empty")
        if chunk.start < previous_end or chunk.end <= chunk.start:
            raise ChunkPlanError(f"chunk {chunk.index} span {chunk.start}-{chunk.end} is out of order")
        if "".join(text[chunk.start:chunk.end].split()) != "".join(chunk.text.split()):
            raise ChunkPlanError(f"chunk {chunk.index} text does not match its source span")
        previous_end = chunk.end
    if "".join("".join(c.text.split()) for c in chunks) != "".join(text.split()):
        raise ChunkPlanError("the chunk plan did not preserve its source text")


def chunk_source_spans(prepared: PreparedText, chunks: list[Chunk]) -> list[tuple[int, int]]:
    """Each chunk's span in the decoded source text (Plan 01B 4.4), ordered and non-overlapping.

    ``Chunk.start``/``end`` keep indexing the spoken (prepared) text, and seeds keep hashing the spoken chunk text, so a
    document without edits keeps identical chunks and seeds. The source span is derived through the verified structure
    and normalization maps; a span that runs backwards or outside the source is a defect and fails the plan.
    """
    source_map = prepared.source_map()
    spans = [source_map.source_span(chunk.start, chunk.end) for chunk in chunks]
    previous_end, limit = 0, len(prepared.normalized.source)
    for chunk, (start, end) in zip(chunks, spans):
        if start < previous_end or end <= start or end > limit:
            raise ChunkPlanError(f"chunk {chunk.index} maps to source span {start}-{end}, out of order")
        previous_end = end
    return spans


# --------------------------------------------------------------------------- #
# Assembly: native-rate PCM joined with the configured pauses, then ONE encode
# --------------------------------------------------------------------------- #
class AssemblyError(RuntimeError):
    pass


def validate_chunk_audio(audio, sample_rate: int, expected_rate: Optional[int]) -> np.ndarray:
    """One chunk as mono float32, or an error: nothing is flattened, resampled or guessed."""
    arr = np.asarray(audio)
    if arr.ndim != 1:
        raise AssemblyError(f"a chunk has shape {arr.shape}; a mono waveform is required")
    if arr.size == 0:
        raise AssemblyError("a chunk is empty")
    if not np.isfinite(arr).all():
        raise AssemblyError("a chunk contains non-finite samples")
    if int(sample_rate) <= 0:
        raise AssemblyError(f"a chunk has an invalid sample rate {sample_rate!r}")
    if expected_rate is not None and int(sample_rate) != int(expected_rate):
        raise AssemblyError(f"the sample rate changed within one file ({expected_rate} -> {sample_rate})")
    return arr.astype("float32", copy=False)


def assemble(chunk_audio: list[np.ndarray], sample_rate: int, *, chunk_pause_ms: int,
             end_silence_ms: int) -> tuple[np.ndarray, dict]:
    """Join the chunks and return the PCM plus an exact accounting.

    The policy is the local-engine one (v0.7.0 Q1): the paragraph pause goes *between* rendered chunks and nothing
    follows the last one. Silence is built at the model's own rate, so the configured pauses are exact sample counts.
    No normalisation, crossfade, trimming or denoise here; the final-tail policy runs at publication.

    ``end_silence_ms`` is a retained internal/diagnostic argument: production (every engine's conversion) always passes
    0, so no closing pause can reach a published MP3 through this function.
    """
    if not chunk_audio:
        raise AssemblyError("there is nothing to assemble")
    gap = np.zeros(int(sample_rate * max(chunk_pause_ms, 0) / 1000.0), dtype="float32")
    end = np.zeros(int(sample_rate * max(end_silence_ms, 0) / 1000.0), dtype="float32")
    pieces: list[np.ndarray] = []
    for i, arr in enumerate(chunk_audio):
        if i and gap.size:
            pieces.append(gap)
        pieces.append(arr)
    if end.size:
        pieces.append(end)
    out = np.concatenate(pieces)
    speech = sum(int(a.size) for a in chunk_audio)
    report = {
        "sample_rate": int(sample_rate), "chunks": len(chunk_audio), "speech_samples": speech,
        "gap_samples": int(gap.size), "end_silence_samples": int(end.size), "total_samples": int(out.size),
    }
    if out.size != speech + gap.size * (len(chunk_audio) - 1) + end.size:  # internal consistency, never expected to fire
        raise AssemblyError("the assembled length does not match the planned length")
    return out, report


def _raise_if_cancelled(cancel_check: Optional[Callable[[], bool]]) -> None:
    if cancel_check is not None and cancel_check():
        raise ConversionCancelled("Conversion cancelled by user.")


def encode_mp3(wav_path: Path, mp3_path: Path, bitrate: Optional[str], *, work_dir: Path,
               cancel_check: Optional[Callable[[], bool]] = None, ffmpeg: Optional[str] = None) -> None:
    """Encode one WAV to MP3 with the app's pinned ffmpeg and the shared MP3 contract (format, codec, bitrate).

    ffmpeg is run directly, not through pydub, for two reasons that both come from keeping the user's narration
    contained: pydub makes its own temporary files in the system temp folder and leaves them behind when an encode
    fails, and it holds the output file open inside a traceback, so a failed encode cannot even remove its own
    partial file on Windows. Here every scratch file lives in ``work_dir`` and a cancel request stops the encode.
    """
    options = ffmpeg_utils.mp3_export_options(bitrate)  # one definition of the MP3 contract, shared with every engine
    try:
        executable = ffmpeg or ffmpeg_utils.ffmpeg_cmd()
    except ffmpeg_utils.FFmpegUnavailable as exc:
        raise SynthesisFailed(f"The MP3 could not be encoded: {exc}") from exc
    command = [executable, "-y", "-nostdin", "-loglevel", "error", "-f", "wav", "-i", str(wav_path),
               "-f", options["format"], "-codec:a", options["codec"], "-b:a", options["bitrate"], str(mp3_path)]
    stderr_path = work_dir / "ffmpeg-stderr.txt"
    if subprocess_utils.contained(command):
        # As Popen(cwd=work_dir) would resolve them: the contained run takes no working directory.
        here = {str(wav_path): os.path.join(os.path.abspath(work_dir), str(wav_path)),
                str(mp3_path): os.path.join(os.path.abspath(work_dir), str(mp3_path))}
        code = _encode_contained([here.get(part, part) for part in command], stderr_path, cancel_check)
        if code != 0:
            raise SynthesisFailed(f"The MP3 could not be encoded (ffmpeg exit code {code}). {_tail(stderr_path)}".strip())
        return
    with open(stderr_path, "w", encoding="utf-8") as stderr_file:
        proc = process_containment.spawn(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=stderr_file, cwd=str(work_dir))
        try:
            while proc.poll() is None:
                _raise_if_cancelled(cancel_check)
                time.sleep(0.1)
        except BaseException:
            process_containment.kill_tree(proc)
            raise
        finally:
            process_containment.release(proc)
    if proc.returncode != 0:
        raise SynthesisFailed(f"The MP3 could not be encoded (ffmpeg exit code {proc.returncode}). "
                              f"{_tail(stderr_path)}".strip())


def _encode_contained(command: list, stderr_path: Path, cancel_check: Optional[Callable[[], bool]]) -> int:
    """v0.8.x P5-I-R3 (macOS with a containment owner): the encode as a contained FFmpeg -- in the guardian's group,
    begun only inside the run's Cancel ordering, ended with its owner however the owner ends -- instead of a process in
    a session of its own that nothing contains. A Cancel stops it and raises ``ConversionCancelled``; a stop that
    cannot be confirmed raises ``subprocess_utils.ChildNotStopped`` (a failure, never a clean Cancel). Every path in
    *command* is absolute, so it needs no working directory. Returns the exit code; its last standard-error output
    goes to *stderr_path*."""
    supervision = (subprocess_utils.cancellable(cancel_check) if cancel_check is not None
                   else contextlib.nullcontext())
    with supervision:
        result = subprocess_utils.run_supervised(command)
    with contextlib.suppress(OSError):
        stderr_path.write_bytes(result.stderr or b"")
    return result.returncode


def publish_mp3(arr: np.ndarray, sample_rate: int, output_path: str | Path, bitrate: Optional[str] = None, *,
                work_dir: Path, cancel_check: Optional[Callable[[], bool]] = None,
                encoder: Callable = encode_mp3, log: Optional[Callable[[str], None]] = None) -> None:
    """Write the assembled PCM as the one and only lossy generation, and publish it atomically.

    The WAV and the MP3 are made inside ``work_dir`` (the job folder, which is always removed). The finished MP3 is
    copied beside the destination under a temporary name and moved into place only when complete, so a failure never
    leaves a partial file and never damages one that was already there. Cancellation is checked after the encode and
    again immediately before the move: a Cancel pressed at any point before the file is published wins.

    The v0.7.0 final-tail policy (:mod:`act.features.tts.audio.audio_tail`) runs first, on the finished PCM, exactly as it does in the
    other local engines' one encode.
    """
    destination = Path(output_path)
    wav, mp3 = work_dir / "encode.wav", work_dir / "encode.mp3"
    tail = audio_tail.apply_final_tail_policy(arr, sample_rate)
    if log is not None:
        log(f"  {tail.summary()}")
    sf.write(str(wav), tail.pcm, sample_rate)  # 16-bit PCM, what the other local engines hand to their encoder
    encoder(wav, mp3, bitrate, work_dir=work_dir, cancel_check=cancel_check)
    _raise_if_cancelled(cancel_check)
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + f".{uuid.uuid4().hex[:8]}.part")
    try:
        shutil.copyfile(mp3, part)
        _raise_if_cancelled(cancel_check)
        os.replace(part, destination)
    finally:
        part.unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# A worker's output
# --------------------------------------------------------------------------- #
def _tail(path: Path, limit: int = STDERR_TAIL_CHARS) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[-limit:].strip()
    except OSError:
        return ""


def parse_event(line: str) -> Optional[dict]:
    """A worker event, or ``None`` for any other line (library noise) and for a malformed event."""
    if not line.startswith("@@EVENT "):
        return None
    try:
        event = json.loads(line[len("@@EVENT "):])
    except ValueError:
        return {"event": "_malformed", "raw": line[:200]}
    return event if isinstance(event, dict) and isinstance(event.get("event"), str) else {
        "event": "_malformed", "raw": line[:200]}
