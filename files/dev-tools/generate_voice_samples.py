"""Generate one short MP3 sample per registered voice for manual listening QA.

Writes to files/test-for-manual-listen-elmatthe/<backend>_<voice_id>.mp3.
Dev/QA helper — never imported by the app. Edge samples need network; Kokoro
samples need the local model (~300 MB); OmniVoice samples need its installed
engine and model. A missing dependency fails that voice's row and the run
continues — the application itself is unaffected either way.

Usage (a developer tool in files/dev-tools/ since v0.9.0 P04-E; scripts/tts/ before; run it with the base
environment's Python, from any folder):
    python generate_voice_samples.py                 # every registered voice
    python generate_voice_samples.py Jenny           # only voices matching "Jenny"
    python generate_voice_samples.py Jenny Michelle  # any voice matching either
    python generate_voice_samples.py --final-acceptance  # v0.6.5 Phase 8 evidence

Filters are case-insensitive substrings matched against the voice_id and the
display label — handy after adding a voice, so one new sample can be produced
without re-synthesizing (and overwriting) the existing set.

Filters, here and with ``--quality-suite`` or ``--final-acceptance``, are checked before anything runs (macOS P4C): a
filter that names a voice this platform does not offer refuses the whole request with exit status 2, and filters that
select no voice exit 1. In neither case is anything synthesised or written. (The Chatterbox Turbo listening-evaluation
modes, ``--chatterbox-eval`` and ``--chatterbox-candidates``, went with that engine in v0.9.0 P01-D.)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

_REPO_ROOT = Path(__file__).resolve().parents[2]  # <repo>/files/dev-tools/generate_voice_samples.py
_SOURCE_ROOT = _REPO_ROOT / "src"
if str(_SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(_SOURCE_ROOT))
#: This tool's own folder, for the QA corpus beside it (``quality_corpus``). Named for the ``-I`` run, which leaves a
#: script's folder off the path; appended, so a tool's name never shadows the application.
_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.append(_TOOLS_DIR)

from act.media.ffmpeg import utils as ffmpeg_utils
from act.core import paths  # noqa: E402
from act.features.tts.voices import VOICES, require_voice  # noqa: E402

SAMPLE_TEXT = (
    "The quick brown fox jumps over the lazy dog. "
    "This is a short sample of this voice reading two sentences aloud."
)

def _out_dir() -> Path:
    d = paths.REPO_ROOT / "files" / "test-for-manual-listen-elmatthe"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _matches(v, pattern: str) -> bool:
    # An exact backend name selects that whole group ("edge" / "kokoro");
    # anything else is a substring of the voice_id or the display label.
    if pattern == v.backend:
        return True
    return pattern in v.voice_id.lower() or pattern in v.display_label.lower()


def _select(patterns: list[str]) -> list:
    """Voices matching any pattern (case-insensitive). A pattern equal to a
    backend name selects that entire backend. No patterns means every voice.

    Every registered voice is offered on every platform (v0.9.0 P01-E retired
    the macOS P4C "NOT OFFERED" refusal of a voice a platform lacked), and a
    pattern naming a removed voice names nothing."""
    if not patterns:
        return list(VOICES)
    lowered = [p.lower() for p in patterns]
    return [v for v in VOICES if any(_matches(v, p) for p in lowered)]


def _explicit_selection(patterns: list[str], log: Callable[[str], None] = print) -> tuple[list, int]:
    """``(voices, 0)`` for the voices *patterns* select, or ``([], 1)`` after saying why nothing may run.

    The one check every pattern-taking mode makes before anything is synthesised or written: ordinary samples,
    ``--quality-suite`` and ``--final-acceptance`` (P4C independent-review remediation). No patterns: every voice.
    Patterns that select no voice: status 1, never an empty "0/0" success.
    """
    selected = _select(patterns)
    if not selected:
        log(f"No voice matched: {' '.join(patterns)}")
        log("Registered voices:")
        for v in _select([]):
            log(f"  {v.voice_id:32} {v.display_label}")
        return [], 1
    return selected, 0


def _synthesize_for_voice(v, text: str, dest: Path, log: Callable[[str], None] = print) -> None:
    """Dispatch synthesis to voice ``v``'s backend. The one place backend
    dispatch lives, shared by the ordinary per-voice loop and the
    ``--quality-suite`` harness so the two cannot drift apart. Only a
    registered voice reaches an engine (``voice_registry.require_voice``): an
    unknown or retired identity is refused before anything is imported."""
    require_voice(v.backend, v.voice_id)
    if v.backend == "kokoro":
        from act.features.tts.engines.kokoro import synthesize_text_to_mp3

        synthesize_text_to_mp3(text, str(dest), voice_id=v.voice_id)
    elif v.backend == "omnivoice":
        _synthesize_omnivoice(v, text, dest, log)
    elif v.backend == "edge":
        import asyncio

        import edge_tts

        async def _speak() -> None:
            await edge_tts.Communicate(text, v.voice_id).save(str(dest))

        asyncio.run(_speak())
    else:
        raise ValueError(f"No sample path for backend {v.backend!r} ({v.voice_id}).")


#: The MP3 bitrate a TTS run starts with in the panel (``TtsPanel.bitrate_var``): an OmniVoice sample is the file a
#: person would get from Create with the defaults.
OMNIVOICE_SAMPLE_BITRATE = "192k"


def omnivoice_speech_prep():
    """The production default ``v1`` snapshot, built the way the panel builds it at Create (the bundled mode table and
    glossary plus the person's own glossary and mode files, if any). v0.8.0 Phase 4: an OmniVoice listening sample must
    hear the prepared text, never the raw ``off`` text the other sample routes still pass (plan section 2)."""
    from act.features.tts.speech.pipeline import SETTING_V1, build_snapshot

    return build_snapshot(SETTING_V1, user_dir=paths.RESOURCES_DIR / "speech")


def _synthesize_omnivoice(v, text: str, dest: Path, log: Callable[[str], None] = print, *, speech_prep=None,
                          bitrate: str = OMNIVOICE_SAMPLE_BITRATE, **seams) -> None:
    """One OmniVoice sample through the production source-to-MP3 path (v0.8.0 Phase 4).

    ``omnivoice_file_to_mp3`` with the voice's own timing preset (paragraph pause, no closing pause), the panel's
    default bitrate and the ``v1`` snapshot, from a plain-text source written beside *dest* (inside the output folder,
    never the system temp folder) and removed afterwards. ``seams`` passes further keyword arguments to the entry point
    (``cancel_check``, or the ``encoder`` seam) so a QA harness can observe or cancel a run without changing it.
    """
    from act.features.tts.engines.omnivoice.synth import omnivoice_file_to_mp3

    dest = Path(dest)
    preset = v.timing_preset
    source = dest.with_name(dest.stem + ".source.txt")
    source.write_text(text, encoding="utf-8")
    try:
        omnivoice_file_to_mp3(str(source), str(dest), v.voice_id, end_silence_ms=int(preset["end_pause"]),
                              chunk_pause_ms=int(preset["paragraphpause"]), log=log, bitrate=bitrate,
                              speech_prep=omnivoice_speech_prep() if speech_prep is None else speech_prep, **seams)
    finally:
        source.unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# Quality suite (v0.6.5 Phase 1 — plan Section 8)
# --------------------------------------------------------------------------- #
#: Baseline (plan Section 8): sustained/longer samples are captured for these
#: six voices at minimum. Every other retained voice still gets the short
#: difficult-text baseline below.
REPRESENTATIVE_VOICE_IDS: frozenset[str] = frozenset({
    "en-US-SteffanNeural",
    "en-US-JennyNeural",
    "af_heart",
    "am_michael",
    # The cloned engine's two (Chatterbox Turbo's female-1/male-1 until v0.9.0 P01-D removed that engine).
    "omnivoice-female-1",
    "omnivoice-male-1",
})


def _quality_suite_dir() -> Path:
    """Local-only evidence: files/dev-work/ is repository-wide gitignored, so
    generated audio and manifests here never reach git (plan Section 8)."""
    d = paths.REPO_ROOT / "files" / "dev-work" / "quality-suite"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _git_commit_sha() -> str:
    import subprocess

    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(paths.REPO_ROOT),
            capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


@dataclass
class QualitySample:
    """One manifest row (P12): enough to redo or understand this one sample
    without keeping the audio itself in git. Mechanical fields only — never
    a pass/fail judgment; human listening is the only authority (P6)."""

    voice_id: str
    backend: str
    corpus_item: str
    assembly_path: str  # "standard" | "raw_chunk" | "folder_batch" | "direct"
    output_path: str
    commit_sha: str
    corpus_identity: str
    effective_settings: str
    sample_rate: int | None = None
    approx_bitrate_kbps: float | None = None
    duration_s: float | None = None
    wall_s: float | None = None
    rtf: float | None = None
    dbfs: float | None = None
    leading_silence_ms: int | None = None
    trailing_silence_ms: int | None = None
    ok: bool = False
    detail: str = ""

    def apply_evidence(self, evidence: dict) -> None:
        for key, value in evidence.items():
            setattr(self, key, value)


def _measure_audio(path: Path) -> dict:
    """Lightweight mechanical evidence only (plan Section 7): loudness,
    duration, and leading/trailing silence are diagnostic, not a mandate to
    refactor, and never decide anything on their own (P6)."""
    from pydub import AudioSegment
    from pydub.silence import detect_leading_silence

    seg = AudioSegment.from_file(path)
    duration_s = len(seg) / 1000.0
    leading_ms = detect_leading_silence(seg)
    trailing_ms = detect_leading_silence(seg.reverse())
    size_bytes = path.stat().st_size
    bitrate_kbps = (size_bytes * 8 / 1000.0) / duration_s if duration_s else None
    dbfs = seg.dBFS
    return {
        "sample_rate": seg.frame_rate,
        "duration_s": round(duration_s, 3),
        "dbfs": round(dbfs, 2) if dbfs != float("-inf") else None,
        "leading_silence_ms": leading_ms,
        "trailing_silence_ms": trailing_ms,
        "approx_bitrate_kbps": round(bitrate_kbps, 1) if bitrate_kbps else None,
    }


def _run_quality_sample(
    row: QualitySample, synth: Callable[[], str | None], dest: Path,
    log: Callable[[str], None], rows: list[QualitySample], out_root: Path,
) -> QualitySample:
    """Run one synthesis call, measure it, and record the row — success or
    failure, never dropped.

    Appends to ``rows`` and rewrites the manifest immediately, so a long
    run interrupted partway (a local engine's sustained/longer samples can take
    tens of minutes) still leaves every sample completed so far as evidence
    instead of losing it to a manifest written only at the very end."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(f"[{row.assembly_path}] {row.voice_id} / {row.corpus_item} -> {dest}")
    started = time.perf_counter()
    try:
        produced = synth()
        row.wall_s = round(time.perf_counter() - started, 2)
        actual = Path(produced) if produced else dest
        row.output_path = str(actual)
        evidence = _measure_audio(actual)
        row.apply_evidence(evidence)
        row.rtf = round(row.wall_s / row.duration_s, 3) if row.duration_s else None
        row.ok = True
        row.detail = "OK"
    except Exception as exc:
        row.wall_s = round(time.perf_counter() - started, 2)
        row.detail = str(exc) or repr(exc)
        log(f"FAIL [{row.assembly_path}] {row.voice_id} / {row.corpus_item}: {exc!r}")
    rows.append(row)
    _write_manifest(out_root, rows)
    return row


def _capture_edge_path_evidence(
    v, out_root: Path, commit_sha: str, identity: str, log: Callable[[str], None],
) -> list[QualitySample]:
    """Matched raw-chunk / folder-batch / direct-file evidence for one Edge
    voice (plan Sections 6-8) — evidence only; the assembly investigation
    itself is Phase 3's job. The folder/batch call runs the confirmed-
    preferred original pipeline unchanged since v0.5.0 (Decisions.md,
    2026-07-19), so it doubles as that historical reference."""
    import tempfile

    from act.features.tts.edge import batch_convert
    from act.features.tts import output_names
    import quality_corpus as qc
    from act.features.tts.edge import runner as edge_runner

    item = qc.STRUCTURAL_STRESS_KOKORO_EDGE
    edge_dir = out_root / "edge_path_comparison"
    edge_dir.mkdir(parents=True, exist_ok=True)
    rows: list[QualitySample] = []

    def _new_row(assembly_path: str, output_path: Path, settings: str) -> QualitySample:
        return QualitySample(
            voice_id=v.voice_id, backend=v.backend, corpus_item=item.name,
            assembly_path=assembly_path, output_path=str(output_path),
            commit_sha=commit_sha, corpus_identity=identity,
            effective_settings=settings,
        )

    # 1. Raw Edge chunk: one direct edge_tts.Communicate call, no assembly.
    raw_dest = edge_dir / "raw_chunk.mp3"
    _run_quality_sample(
        _new_row("raw_chunk", raw_dest, "rate=+0%"),
        lambda: batch_convert.synthesize_chunk_mp3(item.text, str(raw_dest), v.voice_id, "+0%"),
        raw_dest, log, rows, out_root,
    )

    with tempfile.TemporaryDirectory(prefix="qsuite_edge_src_") as tmp_src:
        src_txt = Path(tmp_src) / "structural_stress.txt"
        src_txt.write_text(item.text, encoding="utf-8")

        # 2. Folder/batch path.
        batch_out = edge_dir / "folder_batch"
        # v0.7.0 P02B: the helper names its file <stem>-<voice label>.mp3, like the app.
        produced_batch = batch_out / output_names.canonical_name(src_txt, v.display_label)

        def _run_batch() -> str:
            ok, fail, _errlog = batch_convert.run_batch_convert(
                tmp_src, batch_out, speaker=v.voice_id, workers=1,
                rate="+0%", use_tqdm=False, log=log,
            )
            if ok != 1 or not produced_batch.is_file():
                raise RuntimeError(f"batch reported ok={ok} fail={fail}")
            return str(produced_batch)

        _run_quality_sample(
            _new_row("folder_batch", produced_batch, "workers=1, rate=+0%"),
            _run_batch, produced_batch, log, rows, out_root,
        )

        # 3. Direct/rich path.
        direct_out_dir = edge_dir / "direct"
        _run_quality_sample(
            _new_row("direct", direct_out_dir, "audio_format=mp3, engine defaults"),
            lambda: edge_runner.run_conversion_job(
                str(src_txt), output_dir=str(direct_out_dir),
                speaker=v.voice_id, audio_format="mp3", overwrite=True,
            ),
            direct_out_dir, log, rows, out_root,
        )

    return rows


def run_quality_suite(patterns: list[str], log: Callable[[str], None] = print) -> list[QualitySample]:
    """Phase 1 harness (plan Section 8): short difficult-text baseline for
    every selected voice, sustained/longer baselines for the representative
    voices, and matched Edge direct/folder/raw-chunk evidence. Produces
    evidence and stops — no production change, no subjective judgment (P1,
    P6, P12)."""
    from act.features.tts.edge import batch_convert
    import quality_corpus as qc

    # A local engine's default logging may print a unicode arrow; a
    # non-UTF-8 Windows console (cp1252) raises UnicodeEncodeError on it
    # otherwise. Harness-side only — production callers supply their own
    # log sink (a GUI queue), so this never touches production code.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except Exception:
                pass

    selected, refusal = _explicit_selection(patterns, log)
    if refusal:  # nothing runs and no manifest is written (the report says so)
        return []
    commit_sha = _git_commit_sha()
    identity = qc.corpus_identity()
    out_root = _quality_suite_dir()
    rows: list[QualitySample] = []

    ffmpeg_utils.configure_pydub()

    for v in selected:
        dest_dir = out_root / f"{v.backend}_{v.voice_id}"
        difficult_dest = dest_dir / "difficult_short.mp3"
        _run_quality_sample(
            QualitySample(
                voice_id=v.voice_id, backend=v.backend,
                corpus_item=qc.DIFFICULT_SHORT.name, assembly_path="standard",
                output_path=str(difficult_dest), commit_sha=commit_sha,
                corpus_identity=identity, effective_settings="engine defaults",
            ),
            lambda v=v, d=difficult_dest: _synthesize_for_voice(v, qc.DIFFICULT_SHORT.text, d, log)
            or str(d),
            difficult_dest, log, rows, out_root,
        )
        if v.voice_id in REPRESENTATIVE_VOICE_IDS:
            for item in (qc.SUSTAINED_NARRATION, qc.LONGER_STRESS):
                dest = dest_dir / f"{item.name}.mp3"
                _run_quality_sample(
                    QualitySample(
                        voice_id=v.voice_id, backend=v.backend,
                        corpus_item=item.name, assembly_path="standard",
                        output_path=str(dest), commit_sha=commit_sha,
                        corpus_identity=identity, effective_settings="engine defaults",
                    ),
                    lambda v=v, t=item.text, d=dest: _synthesize_for_voice(v, t, d, log) or str(d),
                    dest, log, rows, out_root,
                )

    edge_selected = [v for v in selected if v.backend == "edge"]
    if edge_selected:
        v = next(
            (x for x in edge_selected if x.voice_id == batch_convert.DEFAULT_SPEAKER),
            edge_selected[0],
        )
        rows.extend(_capture_edge_path_evidence(v, out_root, commit_sha, identity, log))

    _write_manifest(out_root, rows)
    return rows


def _write_manifest(out_root: Path, rows: list[QualitySample]) -> None:
    manifest_path = out_root / "manifest.jsonl"
    with open(manifest_path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(asdict(row)) + "\n")

    lines = [
        "| Voice | Backend | Corpus item | Path | Duration | RTF | dBFS | "
        "Lead/Trail silence | Result |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        duration = f"{r.duration_s:.2f}s" if r.duration_s is not None else "—"
        rtf = f"{r.rtf:.3f}" if r.rtf is not None else "—"
        dbfs = f"{r.dbfs:.1f}" if r.dbfs is not None else "—"
        silence = (
            f"{r.leading_silence_ms}/{r.trailing_silence_ms} ms"
            if r.leading_silence_ms is not None else "—"
        )
        verdict = "OK" if r.ok else f"FAIL — {r.detail}"
        lines.append(
            f"| {r.voice_id} | {r.backend} | {r.corpus_item} | {r.assembly_path} | "
            f"{duration} | {rtf} | {dbfs} | {silence} | {verdict} |"
        )
    (out_root / "manifest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _report_quality_suite(rows: list[QualitySample], out_root: Path,
                          log: Callable[[str], None] = print) -> int:
    if not rows:  # no voice ran: never a "0/0" success
        log("")
        log("Quality suite: no sample was made (no voice was selected), so nothing was written.")
        return 1
    ok = sum(1 for r in rows if r.ok)
    log("")
    log(f"Quality suite: {ok}/{len(rows)} samples generated OK.")
    log(f"Manifest: {out_root / 'manifest.md'}")
    log(f"Audio + manifest under: {out_root}  (gitignored — local listening only)")
    log("")
    log("Listening decision belongs to the maintainer (P6). Nothing was "
        "registered or judged automatically.")
    return 0 if ok == len(rows) else 1


# --------------------------------------------------------------------------- #
# Final voice acceptance (v0.6.5 Phase 8 — plan Sections 9 and 15)
# --------------------------------------------------------------------------- #
#: Phase 8's representative longer-stress voices: one per backend.
FINAL_STRESS_VOICE_IDS: tuple[str, ...] = (
    "en-US-SteffanNeural",
    "af_heart",
    "omnivoice-male-1",  # the cloned engine's (Chatterbox Turbo's male-1 until v0.9.0 P01-D)
)

#: Local-only evidence; files/dev-work/ is repository-wide gitignored.
FINAL_ACCEPTANCE_SUBDIR = "v0.6.5-phase8-final-acceptance"

#: Mechanical plausibility bounds. Deliberately loose: they catch truncation,
#: runaway output and corruption, never judge quality (P3, P6). The Phase 1
#: baseline measured 12-19 characters per second across all three backends.
FINAL_CHARS_PER_SECOND = (8.0, 25.0)
#: Longest silence permitted inside a file, away from its two ends.
FINAL_MAX_INTERNAL_SILENCE_S = 4.0
#: Silence detection floor, matching pydub's detect_leading_silence default.
FINAL_SILENCE_DB = -50
#: Decoded vs. container duration agreement.
FINAL_DURATION_TOLERANCE_S = 0.5
#: Share of samples at digital full scale above which a file counts as clipped.
FINAL_MAX_CLIPPED_FRACTION = 1e-4


def _final_acceptance_dir() -> Path:
    d = paths.REPO_ROOT / "files" / "dev-work" / FINAL_ACCEPTANCE_SUBDIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def final_items_for(voice_id: str) -> tuple:
    """Plan Section 9's workload: every final voice reads the short difficult
    text and the moderate sustained passage; the representative voice of each
    backend also reads the longer stress passage."""
    import quality_corpus as qc

    items = (qc.DIFFICULT_SHORT, qc.SUSTAINED_NARRATION)
    if voice_id in FINAL_STRESS_VOICE_IDS:
        items += (qc.LONGER_STRESS,)
    return items


def _file_sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def protected_reference_state() -> dict[str, dict]:
    """Every bundled clone reference recording (``act.features.tts.engines.clone_references``: OmniVoice's six since v0.9.0 P01-D, which
    removed Chatterbox Turbo's): where it is, its approved hash, and its hash and mtime right now."""
    from act.features.tts.engines import clone_references

    state: dict[str, dict] = {}
    for (_backend, voice_id), asset in sorted(clone_references.load().items()):
        path = paths.REPO_ROOT.joinpath(*asset.parts)
        exists = path.is_file()
        state[voice_id] = {
            "path": str(path),
            "registered_sha256": asset.wav_sha256,
            "sha256": _file_sha256(path) if exists else None,
            "mtime_ns": path.stat().st_mtime_ns if exists else None,
        }
    return state


def compare_reference_state(before: dict[str, dict], after: dict[str, dict]) -> list[str]:
    """Problems only: a reference missing, not matching its registered hash,
    or changed in any way while the run was in progress. Empty means intact."""
    problems = []
    for voice_id in sorted(set(before) | set(after)):
        b, a = before.get(voice_id), after.get(voice_id)
        if b is None or a is None:
            problems.append(f"{voice_id}: reference appeared/disappeared during the run")
            continue
        if a["sha256"] is None:
            problems.append(f"{voice_id}: reference missing at {a['path']}")
        elif a["sha256"] != a["registered_sha256"]:
            problems.append(f"{voice_id}: reference hash differs from the registered one")
        if (b["sha256"], b["mtime_ns"]) != (a["sha256"], a["mtime_ns"]):
            problems.append(f"{voice_id}: reference changed during the run")
    return problems


def measure_final_artifact(path: Path) -> dict:
    """Mechanical measurements for one produced file: a full strict decode,
    container vs. decoded duration, loudness, peak/clipping and silences."""
    import re
    import subprocess

    import numpy as np
    from pydub import AudioSegment

    ffmpeg = ffmpeg_utils.ffmpeg_cmd()
    decode = subprocess.run(
        [ffmpeg, "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, errors="replace",
    )
    probe = subprocess.run(
        [ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-show_entries",
         "format=duration:stream=codec_name,sample_rate,channels,bit_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, errors="replace",
    )
    info = json.loads(probe.stdout or "{}")
    stream = (info.get("streams") or [{}])[0]
    silences = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-af",
         f"silencedetect=noise={FINAL_SILENCE_DB}dB:d=0.5", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace",
    )
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", silences.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", silences.stderr)]

    seg = AudioSegment.from_file(path)
    samples = np.abs(np.array(seg.get_array_of_samples(), dtype=np.int64))
    full_scale = (1 << (8 * seg.sample_width - 1)) - 1
    decoded_s = len(seg) / 1000.0
    spans = []
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else decoded_s
        spans.append((round(max(0.0, start), 3), round(end, 3)))
    return {
        "decode_ok": decode.returncode == 0 and not decode.stderr.strip(),
        "decode_errors": decode.stderr.strip()[:500],
        "codec": stream.get("codec_name"),
        "sample_rate": int(stream["sample_rate"]) if stream.get("sample_rate") else None,
        "channels": stream.get("channels"),
        "bit_rate_kbps": (round(int(stream["bit_rate"]) / 1000)
                          if stream.get("bit_rate") else None),
        "container_s": (round(float(info["format"]["duration"]), 3)
                        if info.get("format", {}).get("duration") else None),
        "decoded_s": round(decoded_s, 3),
        "dbfs": round(seg.dBFS, 2) if seg.dBFS != float("-inf") else None,
        "peak_dbfs": round(seg.max_dBFS, 2) if seg.max_dBFS != float("-inf") else None,
        "clipped_fraction": (float((samples >= full_scale).sum()) / samples.size
                             if samples.size else 0.0),
        "silences": spans,
        "size_bytes": path.stat().st_size,
    }


def judge_final_artifact(m: dict, chars: int) -> tuple[list[str], dict]:
    """Pure: the mechanical checks over one artifact's measurements.

    Returns ``(problems, derived)``. An empty ``problems`` means mechanically
    clean; it never means the voice is good — only listening decides that (P6).
    """
    problems: list[str] = []
    derived: dict = {}
    if not m.get("decode_ok"):
        problems.append(f"does not fully decode: {m.get('decode_errors') or 'unknown error'}")
    decoded = m.get("decoded_s") or 0.0
    container = m.get("container_s")
    if container is None or abs(container - decoded) > FINAL_DURATION_TOLERANCE_S:
        problems.append(f"container duration {container}s disagrees with decoded {decoded}s")
    if decoded <= 0:
        problems.append("empty audio")
        return problems, derived
    cps = chars / decoded
    derived["chars_per_s"] = round(cps, 2)
    low, high = FINAL_CHARS_PER_SECOND
    if not low <= cps <= high:
        problems.append(f"implausible duration: {cps:.1f} chars/s outside {low}-{high} "
                        "(truncated or runaway output)")
    if (m.get("clipped_fraction") or 0.0) > FINAL_MAX_CLIPPED_FRACTION:
        problems.append(f"clipping: {m['clipped_fraction']:.2e} of samples at full scale")
    internal = [(s, e) for s, e in m.get("silences", ())
                if s > 0.05 and e < decoded - 0.05]
    longest = max(internal, key=lambda span: span[1] - span[0], default=None)
    derived["longest_internal_silence_s"] = (
        round(longest[1] - longest[0], 3) if longest else 0.0)
    derived["longest_internal_silence_at_s"] = longest[0] if longest else None
    if longest and longest[1] - longest[0] > FINAL_MAX_INTERNAL_SILENCE_S:
        problems.append(f"pathological silence: {longest[1] - longest[0]:.2f}s "
                        f"starting at {longest[0]:.2f}s")
    return problems, derived


@dataclass
class FinalArtifact:
    """One manifest row of Phase 8's final-acceptance evidence (P12)."""

    voice_id: str
    display_label: str
    backend: str
    corpus_item: str
    chars: int
    source_path: str
    source_sha256: str
    output_path: str = ""
    run_state: str = ""
    frozen_backend: str = ""
    frozen_voice_id: str = ""
    effective_settings: dict = field(default_factory=dict)
    workers_line: str = ""
    commit_sha: str = ""
    corpus_identity: str = ""
    wall_s: float | None = None
    measurements: dict = field(default_factory=dict)
    derived: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)
    ok: bool = False


def _run_voice_through_production(v, sources: list[Path], log: Callable[[str], None],
                                  timeout_s: float) -> dict:
    """One real run exactly as the GUI performs it: a TtsPanel, its importer,
    the Start button's ``run_job`` and the worker it starts. Nothing here
    calls an engine directly."""
    import tkinter as tk

    from act.features.tts import panel as panel_module

    chosen = tuple(str(p) for p in sources)
    root = tk.Tk()
    root.withdraw()
    panel = panel_module.TtsPanel(root, choose_files=lambda: chosen)
    # The on-screen log keeps only its last LOG_LIMIT lines, so the complete
    # engine transcript is recorded as the panel's own drain receives it.
    transcript: list[str] = []
    show_engine_output = panel._append_engine_output

    def _recording(payload, *args, **kwargs):
        transcript.extend(str(payload).splitlines())
        return show_engine_output(payload, *args, **kwargs)

    panel._append_engine_output = _recording
    try:
        panel.importer.add_files()
        panel._pump.tick()
        panel.selected_voice_label.set(v.display_label)
        panel._on_voice_selected()
        started = time.perf_counter()
        worker = panel.run_job()
        if worker is None:
            raise RuntimeError("the Start button refused the run (voice unavailable or no input)")
        deadline = started + timeout_s
        while worker.is_alive() and time.perf_counter() < deadline:
            panel._pump.tick()
            worker.join(0.25)
        if worker.is_alive():
            raise RuntimeError(f"run did not finish within {timeout_s:.0f}s")
        wall_s = time.perf_counter() - started
        for _ in range(50):
            panel._pump.tick()
        options = panel._snapshot.tool_options
        by_source = {str(entry.source): str(entry.destination)
                     for entry in panel.destinations().values()}
        return {
            "state": panel._result.state.value if panel._result is not None else "none",
            "wall_s": round(wall_s, 2),
            "frozen_backend": options["backend"],
            "frozen_voice_id": options["voice_id"],
            "settings": {key: options[key] for key in (
                "rate", "bitrate", "workers", "kokoro_speed", "end_pause",
                "paragraph_pause", "resume", "overwrite")} | {
                    "pause_kw": dict(options["pause_kw"])},
            "destinations": by_source,
            "transcript": transcript,
        }
    finally:
        panel.close()
        root.destroy()


def run_final_acceptance(patterns: list[str], log: Callable[[str], None] = print,
                         timeout_s: float = 4 * 3600) -> tuple[list[FinalArtifact], list[str]]:
    """Phase 8: final listening evidence for every selected production voice,
    through the fully integrated production path, then mechanical validation.
    Returns the artifact rows and any protected-reference problems."""
    from act.core import output_paths
    import quality_corpus as qc

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(errors="replace")
            except Exception:
                pass

    selected, refusal = _explicit_selection(patterns, log)
    if refusal:  # nothing runs and the earlier manifest is left as it was (the report says so)
        return [], []
    out_root = _final_acceptance_dir()
    outputs = out_root / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    commit_sha = _git_commit_sha()
    identity = qc.corpus_identity()
    ffmpeg_utils.configure_pydub()

    rows = _load_final_manifest(out_root)
    rows = [r for r in rows if r.voice_id not in {v.voice_id for v in selected}]
    references_before = protected_reference_state()

    # The one harness-side redirection: every run's output base is this
    # gitignored folder instead of the maintainer's configured output location.
    # Planning, naming, synthesis and assembly are the production code's own.
    real_resolve = output_paths.resolve_output_base
    output_paths.resolve_output_base = lambda effective=None: outputs
    try:
        for v in selected:
            inputs = out_root / "inputs" / f"{v.backend}_{v.voice_id}"
            inputs.mkdir(parents=True, exist_ok=True)
            items = final_items_for(v.voice_id)
            sources = []
            for item in items:
                src = inputs / f"{item.name}.txt"
                src.write_text(item.text + "\n", encoding="utf-8")
                sources.append(src)
            source_hashes = {str(s): _file_sha256(s) for s in sources}
            voice_rows = [
                FinalArtifact(
                    voice_id=v.voice_id, display_label=v.display_label,
                    backend=v.backend, corpus_item=item.name, chars=len(item.text),
                    source_path=str(src), source_sha256=source_hashes[str(src)],
                    commit_sha=commit_sha, corpus_identity=identity,
                )
                for item, src in zip(items, sources)
            ]
            log(f"=== {v.display_label} ({v.backend}/{v.voice_id}): "
                f"{', '.join(i.name for i in items)}")
            try:
                run = _run_voice_through_production(v, sources, log, timeout_s)
            except Exception as exc:
                for row in voice_rows:
                    row.problems = [f"production run failed: {exc!r}"]
                rows.extend(voice_rows)
                _write_final_manifest(out_root, rows, None)
                log(f"FAIL {v.voice_id}: {exc!r}")
                continue
            transcript = out_root / "transcripts" / f"{v.backend}_{v.voice_id}.log"
            transcript.parent.mkdir(parents=True, exist_ok=True)
            transcript.write_text("\n".join(run["transcript"]) + "\n", encoding="utf-8")
            workers_line = next(
                (ln for ln in run["transcript"] if "Requested workers" in ln), "")
            for row in voice_rows:
                row.run_state = run["state"]
                row.wall_s = run["wall_s"]
                row.frozen_backend = run["frozen_backend"]
                row.frozen_voice_id = run["frozen_voice_id"]
                row.effective_settings = run["settings"]
                row.workers_line = workers_line
                row.output_path = run["destinations"].get(row.source_path, "")
                problems = []
                if run["state"] != "succeeded":
                    problems.append(f"run ended {run['state']}")
                if (row.frozen_backend, row.frozen_voice_id) != (v.backend, v.voice_id):
                    problems.append(f"provenance: run froze {row.frozen_backend}/"
                                    f"{row.frozen_voice_id}")
                if _file_sha256(Path(row.source_path)) != row.source_sha256:
                    problems.append("source file was modified by the run")
                out = Path(row.output_path) if row.output_path else None
                if out is None or not out.is_file():
                    problems.append(f"no output produced at {row.output_path or '(unplanned)'}")
                else:
                    row.measurements = measure_final_artifact(out)
                    judged, row.derived = judge_final_artifact(row.measurements, row.chars)
                    problems.extend(judged)
                row.problems = problems
                row.ok = not problems
                log(f"  {row.corpus_item}: {'OK' if row.ok else 'PROBLEM'} "
                    f"{row.measurements.get('decoded_s')}s {row.derived} {problems}")
            rows.extend(voice_rows)
            _write_final_manifest(out_root, rows, None)
    finally:
        output_paths.resolve_output_base = real_resolve

    reference_problems = compare_reference_state(references_before,
                                                 protected_reference_state())
    _write_final_manifest(out_root, rows, reference_problems)
    return rows, reference_problems


def _load_final_manifest(out_root: Path) -> list[FinalArtifact]:
    path = out_root / "manifest.jsonl"
    if not path.is_file():
        return []
    return [FinalArtifact(**json.loads(line))
            for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_final_manifest(out_root: Path, rows: list[FinalArtifact],
                          reference_problems: list[str] | None) -> None:
    """``reference_problems`` is ``None`` while a run is still in progress:
    the references are compared only once every selected voice has run."""
    order = {v.voice_id: i for i, v in enumerate(VOICES)}
    rows = sorted(rows, key=lambda r: (order.get(r.voice_id, 99), r.corpus_item != "difficult_short",
                                       r.corpus_item))
    with open(out_root / "manifest.jsonl", "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(asdict(row)) + "\n")
    lines = [
        "# v0.6.5 Phase 8 — final voice acceptance evidence (Windows)",
        "",
        "Mechanical evidence only. Listening decides acceptance (plan Section 9, P6).",
        "",
        "| Voice | Item | Decoded | Chars/s | Peak dBFS | Longest internal silence | Result | File |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        m, d = r.measurements, r.derived
        silence = (f"{d['longest_internal_silence_s']:.2f}s @ {d['longest_internal_silence_at_s']:.1f}s"
                   if d.get("longest_internal_silence_at_s") is not None else "none")
        verdict = "OK" if r.ok else "PROBLEM: " + "; ".join(r.problems)
        lines.append(
            f"| {r.display_label} | {r.corpus_item} | {m.get('decoded_s', '—')}s | "
            f"{d.get('chars_per_s', '—')} | {m.get('peak_dbfs', '—')} | {silence} | "
            f"{verdict} | {r.output_path} |")
    if reference_problems is None:
        status = "not yet checked (run in progress or interrupted)"
    elif not reference_problems:
        status = "intact (registered hash, unchanged during the run)"
    else:
        status = "PROBLEMS — " + "; ".join(reference_problems)
    lines += ["", "Protected clone references: " + status]
    (out_root / "manifest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _report_final_acceptance(rows: list[FinalArtifact], reference_problems: list[str],
                             log: Callable[[str], None] = print) -> int:
    if not rows:  # no voice ran: never a "0/0" success
        log("")
        log("Final acceptance: no artifact was made (no voice was selected), so nothing was written.")
        return 1
    ok = sum(1 for r in rows if r.ok)
    out_root = _final_acceptance_dir()
    log("")
    log(f"Final acceptance: {ok}/{len(rows)} artifacts mechanically clean; "
        f"references {'intact' if not reference_problems else 'NOT intact'}.")
    log(f"Manifest: {out_root / 'manifest.md'}")
    log("Listening decides acceptance (P6). Nothing was judged automatically.")
    return 0 if ok == len(rows) and not reference_problems else 1


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "patterns",
        nargs="*",
        help="optional voice filters (substring of voice_id or display label)",
    )
    ap.add_argument(
        "--quality-suite",
        dest="quality_suite",
        action="store_true",
        help="v0.6.5 Phase 1 baseline harness: short difficult-text sample "
             "for every selected voice, sustained/longer samples for the "
             "representative voices, and matched Edge direct/folder/"
             "raw-chunk evidence. Writes to files/dev-work/quality-suite/ "
             "(gitignored, local listening only).",
    )
    ap.add_argument(
        "--final-acceptance",
        dest="final_acceptance",
        action="store_true",
        help="v0.6.5 Phase 8: final listening evidence for every selected "
             "production voice through the real TTS panel job path (short "
             "difficult text + sustained narration; longer stress for "
             "Steffan, Heart and Male 1), mechanically validated. Writes to "
             "files/dev-work/v0.6.5-phase8-final-acceptance/ (gitignored).",
    )
    return ap


def main() -> int:
    args = _build_parser().parse_args()

    # P4C independent-review remediation: the explicit patterns of all three pattern-taking modes are checked here,
    # before any runner, folder or manifest is touched. A pattern naming a voice this platform does not offer refuses
    # the whole request (2); patterns that select nothing fail (1).
    selected, refusal = _explicit_selection(args.patterns)
    if refusal:
        return refusal

    if args.final_acceptance:
        rows, reference_problems = run_final_acceptance(args.patterns)
        return _report_final_acceptance(rows, reference_problems)

    if args.quality_suite:
        rows = run_quality_suite(args.patterns)
        return _report_quality_suite(rows, _quality_suite_dir())

    if args.patterns:
        print(f"Filtered to {len(selected)} of {len(_select([]))} voices.\n")

    ffmpeg_utils.configure_pydub()
    out = _out_dir()
    ok = fail = 0
    for v in selected:
        dest = out / f"{v.backend}_{v.voice_id}.mp3"
        try:
            # The ordinary sample: the same SAMPLE_TEXT and the same
            # <backend>_<voice_id>.mp3 name for every voice.
            _synthesize_for_voice(v, SAMPLE_TEXT, dest)
            print(f"OK   {v.display_label} -> {dest.name}")
            ok += 1
        except Exception as e:  # keep going; QA wants the survivors
            print(f"FAIL {v.display_label}: {e!r}")
            fail += 1
    print(f"\nDone: {ok} ok, {fail} failed. Samples in: {out}")
    return 0 if fail == 0 else 1


#: v0.9.0 P04-E3: how the gate's entrypoint table names this tool. It is classified real-engine and external-network,
#: refused in routine processes; as a program it now refuses itself there (``--help`` stays usable). Imported, its
#: synthesis stays inside the routine session's guard, which refuses network and model loading in-process (GATE.md).
ROUTINE_ENTRY = "files/dev-tools/generate_voice_samples.py"
ROUTINE_EFFECT = "real-engine"


def _refuse_under_routine() -> None:
    """First thing as a program: inside routine verification refuse (exit 2) before any engine, network, folder or
    sample is touched; ``--help``/``-h`` stays usable. The marker helper is the routine guard's (tests/support/routine_context.py),
    loaded by path; a copy of this tool with no tests beside it refuses on the marker alone."""
    import importlib.util
    import os

    name = "act_gate_routine_context"
    helper = _REPO_ROOT / "tests" / "support" / "routine_context.py"
    context = sys.modules.get(name)
    if context is None and helper.is_file():
        spec = importlib.util.spec_from_file_location(name, helper)
        context = importlib.util.module_from_spec(spec)
        sys.modules[name] = context
        spec.loader.exec_module(context)
    if context is not None:
        context.refuse_under_routine(ROUTINE_ENTRY, ROUTINE_EFFECT, anywhere=frozenset({"--help", "-h"}))
    elif os.environ.get("ACT_VERIFY_CONTEXT") == "routine":
        sys.stderr.write(f"{ROUTINE_ENTRY}: refused ({ROUTINE_EFFECT}) inside routine verification (GATE.md)\n")
        raise SystemExit(2)


if __name__ == "__main__":
    _refuse_under_routine()
    raise SystemExit(main())
