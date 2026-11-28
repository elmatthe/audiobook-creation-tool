"""v0.6.1 Plan 4 Phase 9 — the Chatterbox listening-evaluation mode.

Phase 9 produces **exactly four** WAV files, one per maintainer-supplied reference
recording, and then stops for a human to listen. Nothing here loads real weights,
reads a real recording, or reaches the network: the engine is stubbed at the seams
``chatterbox_synth`` already exposes, and every audio fixture is generated into
``tmp_path``.

The rules under test are the drop's Phase 9 stop conditions: four sources in, four
outputs out, under the already-ignored manual-listen folder, with the raw MP3s
untouched, and nothing registered by the evaluation itself. Registration and GUI
dispatch arrived separately at Phase 10, once the maintainer had listened.

Section R was added by the **Phase 10 remediation**. Registering the four rows
changed what "every registered voice" means for this same utility's *ordinary*
mode, which still classified every non-Kokoro row as Edge and so handed the four
Chatterbox voice_ids to ``edge_tts``. Ordinary sampling is now backend-driven, and
section R pins that down while section A keeps the two modes apart.
"""

from __future__ import annotations

import ast
import sys
import types
import wave
from pathlib import Path

import numpy as np
import pytest

#: macOS P4C: this suite tests Chatterbox as Windows offers it; on a Mac it runs through the engine policy's
#: platform seam (conftest ``windows_engine_policy``), never as Windows-native evidence. A Mac's own roster
#: and refusals are pinned in test_engine_policy.py.
# v0.8.2 Phase 5D: the model runs in the Chatterbox worker; these tests stub it, so the worker's own adapter
# runs in-process (conftest ``chatterbox_in_process_worker``).
pytestmark = pytest.mark.usefixtures("windows_engine_policy", "chatterbox_in_process_worker")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TTS_DIR = REPO_ROOT / "scripts" / "tts"

from tts import chatterbox_synth as cbx  # noqa: E402
from tts import generate_voice_samples as gvs  # noqa: E402
from tts import voice_registry  # noqa: E402
from source_probe import application_python_files  # noqa: E402

#: The sentence the maintainer approved, byte for byte. Written out here rather
#: than imported, so the test fails if the production constant ever drifts.
APPROVED_TEXT = (
    "Welcome to the audiobook creation tool. This is a sample test evaluating "
    "Chatterbox for clarity, pacing, and emotional depth."
)

APPROVED_VOICE_IDS = (
    "chatterbox-female-1",
    "chatterbox-female-2",
    "chatterbox-male-1",
    "chatterbox-male-2",
)

APPROVED_OUTPUT_NAMES = (
    "chatterbox-female-1.wav",
    "chatterbox-female-2.wav",
    "chatterbox-male-1.wav",
    "chatterbox-male-2.wav",
)

#: The historical four plus Male 3 and Male 4 (both approved 2026-09-20 via
#: the *separate* candidate path, test_chatterbox_candidates.py — Male 3 is
#: the original candidate sample, not the rejected pitch-retry variant) —
#: what ordinary sampling actually iterates now, since it reads the live
#: registry, not CHATTERBOX_EVAL_VOICE_IDS. Registry order, not alphabetical.
REGISTERED_CHATTERBOX_IDS = APPROVED_VOICE_IDS + ("chatterbox-male-3", "chatterbox-male-4")


# --------------------------------------------------------------------------- #
# Harness — the engine stubbed at exactly the seams the evaluation may use
# --------------------------------------------------------------------------- #
class _StubModel:
    """Minimum model surface ``synthesize_text_to_wav`` is allowed to rely on."""

    def __init__(self, sr: int = 24000, seconds: float = 1.5) -> None:
        self.sr = sr
        self.seconds = seconds
        self.conds = None
        self.device = "cpu"
        self.generated: list[str] = []

    def generate(self, text, **kwargs):
        self.generated.append(text)
        return np.zeros((1, int(self.sr * self.seconds)), dtype="float32")


def _write_wav(path: Path, seconds: float = 1.5, rate: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * seconds))


class _Engine:
    """Records every call the evaluation makes into the engine."""

    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.resolved: list[str] = []
        self.prepared: list[str] = []
        self.generated: list[tuple[str, str, str]] = []  # (voice, text, out)
        self.conditionals_computed: list[str] = []
        self.audio_seconds = 1.5
        self.sample_rate = 24000
        self.fail_hash_for: str | None = None
        self.fail_generation_for: str | None = None
        self.generation_used: dict | None = None
        self.cached_conditionals: set[str] = set()

    # --- reference resolution -------------------------------------------- #
    def resolve_reference(self, voice_id: str) -> Path:
        if voice_id == self.fail_hash_for:
            raise cbx.ChatterboxUnavailable(
                f"The reference recording for {voice_id} does not match the "
                "expected sha256. Refusing to use it."
            )
        self.resolved.append(voice_id)
        source = self.tmp_path / "uploads" / cbx.REFERENCE_VOICES[voice_id].source_name
        source.parent.mkdir(parents=True, exist_ok=True)
        if not source.exists():
            source.write_bytes(b"protected maintainer recording for " + voice_id.encode())
        return source

    def prepare_reference_clip(self, voice_id: str, log=print) -> Path:
        self.prepared.append(voice_id)
        clip = self.tmp_path / "runtime-data" / "reference-clips" / f"{voice_id}.wav"
        _write_wav(clip, seconds=15.0)
        return clip

    def conditionals_path(self, voice_id: str, source_sha256: str) -> Path:
        path = self.tmp_path / "runtime-data" / "conditionals" / f"{voice_id}.pt"
        path.parent.mkdir(parents=True, exist_ok=True)
        if voice_id in self.cached_conditionals and not path.exists():
            path.write_bytes(b"cached conditionals")
        return path

    def load_conditionals(self, model, voice_id, log=print, device=None) -> None:
        cache = self.conditionals_path(voice_id, "0" * 64)
        if cache.is_file():
            return
        self.conditionals_computed.append(voice_id)
        cache.write_bytes(b"freshly computed conditionals")

    # --- synthesis --------------------------------------------------------- #
    def synthesize_text_to_wav(self, text, output_path, voice_id, log=print,
                               device=None, generation=None) -> int:
        # ``generation`` mirrors the production signature added by the v0.6.1
        # Plan 4 Phase 12 tuning pass, where --chatterbox-eval began passing the
        # historical Phase 9 parameters explicitly. Recorded so a test can assert
        # which contract the evaluation ran under.
        self.generation_used = generation
        if voice_id == self.fail_generation_for:
            raise cbx.ChatterboxUnavailable(
                f"Chatterbox produced no audio for voice '{voice_id}'.")
        # The real helper attaches the voice identity before generating; mirror
        # that here so cache reuse is genuinely exercised rather than assumed.
        self.load_conditionals(None, voice_id)
        self.generated.append((voice_id, text, str(output_path)))
        _write_wav(Path(output_path), seconds=self.audio_seconds, rate=self.sample_rate)
        return self.sample_rate

    def generation_defaults(self) -> dict:
        return {"temperature": 0.8, "repetition_penalty": 2.0, "top_p": 1.0}

    def phase9_evaluation_params(self) -> dict:
        """The historical Phase 9 contract the evaluation must reproduce."""
        return {"temperature": 0.8, "repetition_penalty": 2.0, "top_p": 1.0}


@pytest.fixture
def engine(monkeypatch, tmp_path):
    """Point the evaluation at a stub engine and a throwaway output tree."""
    stub = _Engine(tmp_path)
    for name in ("resolve_reference", "prepare_reference_clip", "conditionals_path",
                 "load_conditionals", "synthesize_text_to_wav", "generation_defaults",
                 "phase9_evaluation_params"):
        monkeypatch.setattr(cbx, name, getattr(stub, name), raising=False)
    monkeypatch.setattr(cbx, "select_device", lambda: "cpu")
    monkeypatch.setattr(cbx, "protected_uploads_dir", lambda: tmp_path / "uploads")
    monkeypatch.setattr(gvs, "_out_dir", lambda: _made(tmp_path / "manual-listen"))
    return stub


def _made(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def _run(log=None) -> list:
    return gvs.run_chatterbox_evaluation(log=log or (lambda _m: None))


def _tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


# --------------------------------------------------------------------------- #
# A. A dedicated mode — ordinary sample generation is unchanged
# --------------------------------------------------------------------------- #
def test_the_generator_exposes_a_dedicated_chatterbox_evaluation_entry_point():
    assert callable(gvs.run_chatterbox_evaluation)


def test_the_evaluation_requires_an_explicit_command_line_flag():
    parser = gvs._build_parser()
    assert parser.parse_args([]).chatterbox_eval is False
    assert parser.parse_args(["--chatterbox-eval"]).chatterbox_eval is True


def test_an_ordinary_sample_run_never_reaches_the_chatterbox_evaluation(monkeypatch):
    """Chatterbox synthesis is expensive; a plain invocation must not trigger it."""
    called: list[str] = []
    monkeypatch.setattr(gvs, "run_chatterbox_evaluation",
                        lambda *a, **k: called.append("ran") or [])
    monkeypatch.setattr("sys.argv", ["generate_voice_samples.py", "no-such-voice"])
    gvs.main()
    assert called == []


def test_the_ordinary_sample_text_is_untouched_by_phase_nine():
    assert gvs.SAMPLE_TEXT == (
        "The quick brown fox jumps over the lazy dog. "
        "This is a short sample of this voice reading two sentences aloud."
    )


def test_the_ordinary_selection_still_covers_every_registered_voice():
    """``_select`` means "every registered voice", and it still does.

    Phase 10 registered four more (twelve to sixteen); v0.6.5 Phase 2 then
    removed the two multilingual Edge rows (sixteen to fourteen) and later
    approved both Male 3 and Male 4 (fourteen to sixteen). ``_select`` itself
    is unchanged and its contract is unchanged. v0.6.7 added eight Qwen3 rows and v0.8.0 six OmniVoice rows (34).
    """
    assert len(gvs._select([])) == len(voice_registry.VOICES) == 34


def test_the_ordinary_backend_filters_still_work():
    assert {v.backend for v in gvs._select(["kokoro"])} == {"kokoro"}
    assert {v.backend for v in gvs._select(["edge"])} == {"edge"}


# --------------------------------------------------------------------------- #
# B. Exactly the four approved sources
# --------------------------------------------------------------------------- #
def test_the_evaluation_covers_exactly_the_four_approved_voices():
    assert tuple(gvs.CHATTERBOX_EVAL_VOICE_IDS) == APPROVED_VOICE_IDS


def test_the_evaluation_ids_are_a_subset_of_the_engines_reference_voices():
    """The historical four must always be real production reference voices;
    REFERENCE_VOICES may hold more than these four now that Phase 2 has
    approved a candidate (Male 4) through the separate candidate path."""
    assert set(gvs.CHATTERBOX_EVAL_VOICE_IDS) <= set(cbx.REFERENCE_VOICES)


def test_no_fifth_speaker_can_be_smuggled_in(engine):
    results = _run()
    assert len(results) == 4
    assert [r.voice_id for r in results] == list(APPROVED_VOICE_IDS)


# --------------------------------------------------------------------------- #
# C. The exact sample text
# --------------------------------------------------------------------------- #
def test_the_evaluation_text_is_the_approved_sentence_byte_for_byte():
    assert gvs.CHATTERBOX_EVAL_TEXT == APPROVED_TEXT


def test_every_output_is_generated_from_that_identical_text(engine):
    _run()
    assert {text for _voice, text, _out in engine.generated} == {APPROVED_TEXT}


def test_the_evaluation_text_is_not_the_ordinary_sample_text():
    assert gvs.CHATTERBOX_EVAL_TEXT != gvs.SAMPLE_TEXT


# --------------------------------------------------------------------------- #
# D/E. Exact output names, under exactly one root
# --------------------------------------------------------------------------- #
def test_the_four_outputs_carry_exactly_the_approved_filenames(engine):
    results = _run()
    assert [Path(r.output_path).name for r in results] == list(APPROVED_OUTPUT_NAMES)


def test_the_outputs_land_only_in_the_chatterbox_eval_folder(engine, tmp_path):
    results = _run()
    expected = tmp_path / "manual-listen" / "chatterbox-eval"
    for r in results:
        assert Path(r.output_path).parent == expected
    assert sorted(p.name for p in expected.iterdir()) == sorted(APPROVED_OUTPUT_NAMES)


def test_the_eval_folder_sits_inside_the_already_ignored_manual_listen_folder():
    assert gvs.CHATTERBOX_EVAL_SUBDIR == "chatterbox-eval"
    ignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "files/test-for-manual-listen-elmatthe/" in ignore


def test_the_real_output_root_is_the_approved_repository_path(monkeypatch):
    assert gvs._chatterbox_eval_dir.__doc__  # documented, not incidental
    expected = (REPO_ROOT / "files" / "test-for-manual-listen-elmatthe"
                / "chatterbox-eval")
    monkeypatch.setattr(gvs, "_out_dir", lambda: expected.parent)
    assert gvs._chatterbox_eval_dir(create=False) == expected


# --------------------------------------------------------------------------- #
# F. The rejected tracked sample directory is never used
# --------------------------------------------------------------------------- #
def test_the_generator_never_names_the_rejected_tracked_sample_directory():
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    assert "voice_eval" not in src


def test_no_tests_samples_directory_is_created_by_the_evaluation(engine, tmp_path):
    _run()
    assert not (tmp_path / "tests").exists()
    assert not (REPO_ROOT / "tests").exists()


# --------------------------------------------------------------------------- #
# G. Four generations — no sweeps, no variants, no retries
# --------------------------------------------------------------------------- #
def test_exactly_four_generations_happen(engine):
    _run()
    assert len(engine.generated) == 4


def test_each_voice_is_generated_exactly_once(engine):
    _run()
    assert [voice for voice, _t, _o in engine.generated] == list(APPROVED_VOICE_IDS)


def test_exactly_four_files_exist_afterwards(engine, tmp_path):
    _run()
    produced = list((tmp_path / "manual-listen" / "chatterbox-eval").glob("*"))
    assert len(produced) == 4


def test_a_poor_sounding_result_is_never_regenerated(engine):
    """No quality heuristic may exist: four calls, whatever comes back."""
    engine.audio_seconds = 0.2  # implausibly short, but still valid audio
    _run()
    assert len(engine.generated) == 4


# --------------------------------------------------------------------------- #
# H. A source hash mismatch is a hard stop
# --------------------------------------------------------------------------- #
def test_a_source_hash_mismatch_stops_before_any_generation(engine):
    engine.fail_hash_for = "chatterbox-male-1"
    _run()
    assert engine.generated == []


def test_a_source_hash_mismatch_still_reports_all_four_rows(engine):
    engine.fail_hash_for = "chatterbox-female-2"
    results = _run()
    assert [r.voice_id for r in results] == list(APPROVED_VOICE_IDS)


def test_a_source_hash_mismatch_names_the_failing_voice(engine):
    engine.fail_hash_for = "chatterbox-female-2"
    results = _run()
    failed = next(r for r in results if r.voice_id == "chatterbox-female-2")
    assert failed.ok is False
    assert "sha256" in failed.detail.lower()


def test_the_other_three_voices_are_not_quietly_declared_successful(engine):
    engine.fail_hash_for = "chatterbox-female-2"
    results = _run()
    assert all(r.ok is False for r in results)


def test_a_source_hash_mismatch_never_substitutes_another_source(engine):
    engine.fail_hash_for = "chatterbox-male-2"
    results = _run()
    sources = {Path(r.source_path).name for r in results if r.source_path}
    assert "Chatterbox - Male 2.wav" not in sources or all(not r.ok for r in results)
    assert engine.generated == []


# --------------------------------------------------------------------------- #
# I. Reference preparation is delegated, never re-implemented
# --------------------------------------------------------------------------- #
def test_the_evaluation_verifies_every_source_hash_through_the_engine(engine):
    _run()
    assert engine.resolved == list(APPROVED_VOICE_IDS)


def test_the_evaluation_delegates_derivative_preparation_to_the_engine(engine):
    _run()
    assert engine.prepared == list(APPROVED_VOICE_IDS)


def test_the_generator_contains_no_audio_slicing_logic_of_its_own():
    """The 15-second window belongs to the engine; duplicating it would drift.

    ``ffmpeg_utils.configure_pydub()`` is deliberately not in this list — it is the
    pre-existing Edge/Kokoro setup call, not reference decoding.
    """
    # "subprocess" itself is deliberately not in this list: the v0.6.5 Phase 1
    # quality suite uses it once, for `git rev-parse HEAD` (a manifest
    # reproducibility field, P12) — unrelated to audio decoding. These four
    # tokens are the actual ffmpeg-CLI markers a raw reimplementation would
    # need, so they remain the precise guard.
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    for token in ("pcm_s16le", "0:a:0", "map_metadata", "librosa"):
        assert token not in src, f"generate_voice_samples re-implements decoding via {token!r}"


def test_the_generator_defines_no_reference_window_of_its_own():
    tree = _tree(TTS_DIR / "generate_voice_samples.py")
    assigned = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
                for t in n.targets if isinstance(t, ast.Name)}
    assert "REFERENCE_WINDOW_SECONDS" not in assigned
    assert "REFERENCE_SAMPLE_RATE" not in assigned


def test_each_result_records_the_engine_prepared_derivative(engine):
    for r in _run():
        assert r.derivative_path
        assert Path(r.derivative_path).name.endswith(".wav")


# --------------------------------------------------------------------------- #
# J. Cached conditionals are reused, not recomputed
# --------------------------------------------------------------------------- #
def test_a_valid_cached_conditional_is_not_recomputed(engine):
    engine.cached_conditionals = set(APPROVED_VOICE_IDS)
    _run()
    assert engine.conditionals_computed == []


def test_a_missing_conditional_is_computed_once(engine):
    results = _run()
    assert all(r.conditional_state == "computed" for r in results)
    assert engine.conditionals_computed == list(APPROVED_VOICE_IDS)


def test_the_result_reports_a_reused_conditional_as_reused(engine):
    engine.cached_conditionals = set(APPROVED_VOICE_IDS)
    results = _run()
    assert all(r.conditional_state == "reused" for r in results)


def test_each_result_names_the_conditional_cache_path(engine):
    for r in _run():
        assert r.conditional_path.endswith(".pt")


# --------------------------------------------------------------------------- #
# K. WAV writing — the engine helper, at the model's own rate
# --------------------------------------------------------------------------- #
@pytest.fixture
def wav_ready(monkeypatch):
    model = _StubModel()
    monkeypatch.setattr(cbx, "_get_model", lambda device=None: model)
    monkeypatch.setattr(cbx, "load_conditionals",
                        lambda m, v, log=print, device=None: None)
    return model


def test_the_engine_writes_a_readable_non_empty_wav(wav_ready, tmp_path):
    out = tmp_path / "sample.wav"
    cbx.synthesize_text_to_wav(APPROVED_TEXT, str(out), "chatterbox-male-1",
                               log=lambda _m: None)
    assert out.exists() and out.stat().st_size > 0
    with wave.open(str(out), "rb") as w:
        assert w.getnframes() > 0


def test_the_wav_carries_the_engine_rate_and_audio_at_another_rate_is_refused(wav_ready, tmp_path):
    """v0.8.2 Phase 5D: the worker's audio is checked against the engine's one rate (Turbo's 24 kHz,
    ``SAMPLE_RATE``) before it is used; a model answering at any other rate fails the file, which is never written at
    a wrong rate. Before 5D the WAV took whatever rate the in-process model reported."""
    from tts import local_engine_host as hosts

    out = tmp_path / "sample.wav"
    rate = cbx.synthesize_text_to_wav(APPROVED_TEXT, str(out), "chatterbox-male-1",
                                      log=lambda _m: None)
    assert rate == cbx.SAMPLE_RATE == 24000
    with wave.open(str(out), "rb") as w:
        assert w.getframerate() == 24000
    wav_ready.sr = 22050
    refused = tmp_path / "refused.wav"
    with pytest.raises(hosts.LocalEngineFailed, match="22050 Hz"):
        cbx.synthesize_text_to_wav(APPROVED_TEXT, str(refused), "chatterbox-male-1", log=lambda _m: None)
    assert not refused.exists()


def test_the_wav_duration_matches_the_generated_waveform(wav_ready, tmp_path):
    wav_ready.seconds = 3.0
    out = tmp_path / "sample.wav"
    cbx.synthesize_text_to_wav("Narration.", str(out), "chatterbox-male-1",
                               log=lambda _m: None)
    with wave.open(str(out), "rb") as w:
        assert w.getnframes() / w.getframerate() == pytest.approx(3.0, abs=0.05)


def test_an_empty_waveform_is_refused_rather_than_written(wav_ready, tmp_path):
    wav_ready.seconds = 0.0
    with pytest.raises(cbx.ChatterboxUnavailable):
        cbx.synthesize_text_to_wav("Narration.", str(tmp_path / "empty.wav"),
                                   "chatterbox-male-1", log=lambda _m: None)


def test_the_wav_helper_refuses_a_destination_inside_the_protected_folder(wav_ready):
    target = cbx.protected_uploads_dir() / "leaked.wav"
    with pytest.raises(cbx.ChatterboxUnavailable):
        cbx.synthesize_text_to_wav("Narration.", str(target), "chatterbox-male-1",
                                   log=lambda _m: None)


def test_the_evaluation_writes_wav_not_mp3(engine):
    for r in _run():
        assert r.output_path.endswith(".wav")


# --------------------------------------------------------------------------- #
# L. Reporting — four rows, failures included
# --------------------------------------------------------------------------- #
def test_the_summary_table_has_the_approved_header(engine):
    table = gvs.format_chatterbox_table(_run())
    lines = table.strip().splitlines()
    assert lines[0] == (
        "| Voice | Reference source | Output path | Duration | Parameters | Result |")
    assert lines[1] == "|---|---|---|---|---|---|"


def test_the_summary_table_has_exactly_four_data_rows(engine):
    table = gvs.format_chatterbox_table(_run())
    rows = [ln for ln in table.strip().splitlines()[2:] if ln.startswith("|")]
    assert len(rows) == 4


def test_the_summary_table_names_every_voice(engine):
    table = gvs.format_chatterbox_table(_run())
    for voice_id in APPROVED_VOICE_IDS:
        assert voice_id in table


def test_a_failed_voice_still_appears_in_the_table(engine):
    engine.fail_generation_for = "chatterbox-male-2"
    results = _run()
    table = gvs.format_chatterbox_table(results)
    assert "chatterbox-male-2" in table
    assert "FAIL" in table


def test_a_generation_failure_is_recorded_not_dropped(engine):
    engine.fail_generation_for = "chatterbox-male-2"
    results = _run()
    assert len(results) == 4
    failed = next(r for r in results if r.voice_id == "chatterbox-male-2")
    assert failed.ok is False and failed.detail


def test_a_generation_failure_does_not_stop_the_remaining_voices(engine):
    engine.fail_generation_for = "chatterbox-female-1"
    results = _run()
    assert [r.ok for r in results] == [False, True, True, True]


def test_a_generation_failure_is_never_retried(engine):
    engine.fail_generation_for = "chatterbox-female-1"
    _run()
    assert [v for v, _t, _o in engine.generated] == list(APPROVED_VOICE_IDS[1:])


def test_the_table_reports_the_effective_parameters(engine):
    table = gvs.format_chatterbox_table(_run())
    assert "temperature=0.8" in table


def test_every_result_carries_the_engine_and_model_identity(engine):
    for r in _run():
        assert r.parameters["package"] == cbx.PACKAGE_REQUIREMENT
        assert r.parameters["model"] == cbx.MODEL_REPO_ID


def test_every_result_carries_the_reference_window_spec(engine):
    for r in _run():
        assert r.parameters["reference"] == cbx.derivative_spec()


# --------------------------------------------------------------------------- #
# M. Performance is measured per voice, never aggregated away
# --------------------------------------------------------------------------- #
def test_each_result_records_wall_time_audio_duration_and_rtf(engine):
    for r in _run():
        assert r.wall_seconds is not None and r.wall_seconds >= 0
        assert r.audio_seconds == pytest.approx(1.5, abs=0.05)
        assert r.rtf == pytest.approx(r.wall_seconds / r.audio_seconds, rel=1e-6)


def test_the_audio_duration_is_read_back_from_the_written_file(engine):
    engine.audio_seconds = 4.0
    for r in _run():
        assert r.audio_seconds == pytest.approx(4.0, abs=0.05)


def test_a_failed_voice_reports_no_invented_performance_figures(engine):
    engine.fail_generation_for = "chatterbox-male-1"
    failed = next(r for r in _run() if r.voice_id == "chatterbox-male-1")
    assert failed.audio_seconds is None
    assert failed.rtf is None


def test_every_result_names_the_device_actually_used(engine):
    assert {r.device for r in _run()} == {"cpu"}


# --------------------------------------------------------------------------- #
# N. The protected uploads folder is never written to
# --------------------------------------------------------------------------- #
def test_the_evaluation_leaves_the_protected_sources_byte_identical(engine, tmp_path):
    uploads = tmp_path / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    for voice in cbx.REFERENCE_VOICES.values():
        (uploads / voice.source_name).write_bytes(b"protected " + voice.voice_id.encode())
    before = {p.name: p.read_bytes() for p in uploads.iterdir()}
    _run()
    after = {p.name: p.read_bytes() for p in uploads.iterdir()}
    assert after == before


def test_the_evaluation_adds_no_file_to_the_protected_folder(engine, tmp_path):
    uploads = _made(tmp_path / "uploads")
    _run()
    assert {p.name for p in uploads.iterdir()} == {
        cbx.REFERENCE_VOICES[voice_id].source_name for voice_id in APPROVED_VOICE_IDS}


def test_the_generator_names_no_write_target_inside_the_protected_folder():
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    assert "Chatterbox-Voice-Uploads" not in src
    assert "Cloned-Voice-Uploads" not in src
    assert "protected_uploads_dir" not in src


# --------------------------------------------------------------------------- #
# O. The evaluation itself still registers nothing
# --------------------------------------------------------------------------- #
def test_every_historical_evaluation_id_is_still_registered():
    """Phase 9 registered nothing; Phase 10 registered exactly what it evaluated.

    v0.6.5 Phase 2 approved further candidates (Male 3 and Male 4) through a
    separate evaluation path (test_chatterbox_candidates.py) that never
    touches CHATTERBOX_EVAL_VOICE_IDS, so the registry may now legitimately
    hold more Chatterbox rows than the historical four-voice evaluation
    describes — but it may never hold fewer, and never a *different* four.
    """
    registered_ids = {v.voice_id for v in voice_registry.VOICES if v.backend == "chatterbox"}
    assert set(gvs.CHATTERBOX_EVAL_VOICE_IDS) <= registered_ids
    assert len(registered_ids) == 6
    assert len(voice_registry.VOICES) == 34


def test_running_the_evaluation_registers_nothing(engine):
    before = list(voice_registry.VOICES)
    _run()
    assert list(voice_registry.VOICES) == before


def test_the_default_voice_is_untouched_by_either_phase():
    assert voice_registry.DEFAULT_VOICE_LABEL == "Edge Male - Steffan (en-US)"


# --------------------------------------------------------------------------- #
# P/Q. The conversion engines were never edited to add a backend
# --------------------------------------------------------------------------- #
# ``epub2tts_gui.py`` was removed from this list at Phase 10, which was authorized
# to add exactly that dispatch. The engines below were not, and still must not.
PHASE_TEN_MODULES = (
    "batch_convert.py",
    "kokoro_synth.py",
    "epub2tts_edge/runner.py",
)


@pytest.mark.parametrize("filename", PHASE_TEN_MODULES)
def test_no_chatterbox_dispatch_reached_a_conversion_engine(filename):
    tree = _tree(TTS_DIR / filename)
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    names |= {n.value for n in ast.walk(tree)
              if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    assert not any("chatterbox" in str(n).lower() for n in names), \
        f"{filename} references Chatterbox — the engines stay untouched"


def test_the_gui_voice_dropdown_offers_the_fourteen_plus_the_six_approved_plus_the_eight_qwen3_plus_six_omnivoice():
    labels = voice_registry.display_labels()
    assert len(labels) == 34 == len(set(labels))


def test_the_generator_is_the_only_production_file_phase_nine_widened():
    """The evaluation is a dev-only path: nothing the app runs may import it."""
    offenders = []
    for path in application_python_files(REPO_ROOT / "scripts"):
        if path.name == "generate_voice_samples.py":
            continue
        source = path.read_text(encoding="utf-8")
        if path.name == "release.py" and path.parent.name == "shared":
            # v0.6.7 (audit ACT67-AUD-012): the developer packager names the generator only to keep it OUT of the
            # release archives. That one mention is allowed, and only as a string constant inside that assignment.
            source = _without_developer_only_exclusion(source)
        if "generate_voice_samples" in source:
            offenders.append(path.name)
    assert offenders == []


def _without_developer_only_exclusion(source: str) -> str:
    """``release.py``'s source with its ``DEVELOPER_ONLY_SCRIPTS = frozenset({...})`` string constants blanked."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    found = 0
    for node in tree.body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == ["DEVELOPER_ONLY_SCRIPTS"]:
            found += 1
            for const in ast.walk(node.value):
                if isinstance(const, ast.Constant) and isinstance(const.value, str):
                    row = const.lineno - 1
                    lines[row] = lines[row].replace(repr(const.value)[1:-1], "")
    assert found == 1, "release.DEVELOPER_ONLY_SCRIPTS is the one place allowed to name the generator"
    return "".join(lines)


# --------------------------------------------------------------------------- #
# The manifest — one manifest, extended, not a second competing one
# --------------------------------------------------------------------------- #
def test_the_manifest_records_the_conditional_cache_path():
    import inspect

    src = inspect.getsource(cbx._record_manifest)
    assert "conditionals_path" in src


def test_the_manifest_lives_under_the_ignored_runtime_tree():
    assert cbx.reference_clips_dir().is_relative_to(
        REPO_ROOT / "files" / "runtime-data")


def test_the_evaluation_writes_no_manifest_of_its_own():
    """Phase 8 already established the reference/conditional-cache manifest
    under ``reference_clips_dir()``; the Chatterbox evaluation must not write
    a second, competing one there.

    The unrelated v0.6.5 Phase 1 QA-evidence manifest
    (``files/dev-work/quality-suite/``) is a different concept entirely —
    sample-generation evidence, not reference/conditional-cache bookkeeping —
    and is explicitly authorized by the plan (Section 8, P12), so the guard
    now names the Phase 8 manifest's own symbols instead of banning the word
    "manifest" outright.
    """
    src = (TTS_DIR / "generate_voice_samples.py").read_text(encoding="utf-8")
    assert "reference_clips_dir" not in src
    assert "_record_manifest" not in src


# --------------------------------------------------------------------------- #
# R. Ordinary registered-voice sampling — three backends, driven by the row
# --------------------------------------------------------------------------- #
# The Phase 10 remediation. Ordinary mode's dispatch was "kokoro -> Kokoro,
# everything else -> Edge", which was true only while every non-Kokoro row was an
# Edge row. Registering four Chatterbox rows made it false, and the utility began
# posting Chatterbox voice_ids to the Edge service. The rule is the same one the
# TTS panel adopted at Phase 10: read ``VoiceEntry.backend``, never "not Kokoro".
#
# Every engine is stubbed. Nothing here loads a model, reaches the network, or
# writes outside ``tmp_path``.
ORDINARY_EDGE_IDS = (
    "en-US-SteffanNeural",
    "en-US-AndrewNeural",
    "en-US-AriaNeural",
    "en-US-AvaNeural",
    "en-US-JennyNeural",
)
# v0.6.7 Decision B added am_fenrir, am_puck, am_onyx and bm_daniel inside the Kokoro block (registry order).
ORDINARY_KOKORO_IDS = ("af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma",
                       "bm_george", "bm_daniel")


# v0.6.7 CP6: the eight Qwen3 rows come after the Chatterbox block, in registry order.
ORDINARY_QWEN3_IDS = ("qwen3-aiden", "qwen3-ryan", "qwen3-female-1", "qwen3-female-2",
                      "qwen3-male-1", "qwen3-male-2", "qwen3-male-3", "qwen3-male-4")
# v0.8.0: the six OmniVoice rows come after the Qwen3 block, in registry order.
ORDINARY_OMNIVOICE_IDS = ("omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
                          "omnivoice-male-3", "omnivoice-male-4")


class _SampleSeams:
    """Records every ordinary-mode synthesis call, per backend."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, str]] = []  # (seam, voice, text, dest)
        self.fail_chatterbox_for: str | None = None

    def record(self, seam: str, voice_id: str, text: str, dest) -> None:
        self.calls.append((seam, voice_id, text, str(dest)))
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"stub mp3 for " + str(voice_id).encode())

    def voices(self, seam: str) -> list[str]:
        return [voice for s, voice, _t, _d in self.calls if s == seam]

    def destinations(self, seam: str) -> list[str]:
        return [dest for s, _v, _t, dest in self.calls if s == seam]

    def texts(self, seam: str) -> set[str]:
        return {text for s, _v, text, _d in self.calls if s == seam}


@pytest.fixture
def sample_seams(monkeypatch, tmp_path):
    """Stub Edge, Kokoro and Chatterbox at the seams ordinary mode may use."""
    seams = _SampleSeams()

    out = _made(tmp_path / "manual-listen")
    monkeypatch.setattr(gvs, "_out_dir", lambda: out)
    monkeypatch.setattr(gvs.ffmpeg_utils, "configure_pydub", lambda: None)

    class _Communicate:
        """The only ``edge_tts`` surface the sample path uses."""

        def __init__(self, text, voice_id, *args, **kwargs) -> None:
            self._text, self._voice_id = text, voice_id

        async def save(self, path) -> None:
            seams.record("edge", self._voice_id, self._text, path)

    edge_module = types.ModuleType("edge_tts")
    edge_module.Communicate = _Communicate
    monkeypatch.setitem(sys.modules, "edge_tts", edge_module)

    def _kokoro_mp3(text, output_path, voice_id=None, **kwargs) -> None:
        seams.record("kokoro", voice_id, text, output_path)

    kokoro_module = types.ModuleType("tts.kokoro_synth")
    kokoro_module.synthesize_text_to_mp3 = _kokoro_mp3
    monkeypatch.setitem(sys.modules, "tts.kokoro_synth", kokoro_module)

    def _chatterbox_mp3(text, output_path, voice_id=None, **kwargs) -> None:
        if voice_id == seams.fail_chatterbox_for:
            raise cbx.ChatterboxUnavailable(
                f"The reference recording for {voice_id} is not installed.")
        seams.record("chatterbox", voice_id, text, output_path)

    monkeypatch.setattr(cbx, "synthesize_text_to_mp3", _chatterbox_mp3)

    def _qwen3_file_to_mp3(source_path, output_path, voice_id=None, **kwargs) -> None:
        seams.record("qwen3", voice_id, Path(source_path).read_text(encoding="utf-8"), output_path)

    qwen3_module = types.ModuleType("tts.qwen3_synth")
    qwen3_module.qwen3_file_to_mp3 = _qwen3_file_to_mp3
    monkeypatch.setitem(sys.modules, "tts.qwen3_synth", qwen3_module)

    # v0.8.0: OmniVoice's sample route reaches ``omnivoice_file_to_mp3`` (the production path); never the real engine here.
    def _omnivoice_file_to_mp3(source_path, output_path, voice_id=None, **kwargs) -> None:
        seams.record("omnivoice", voice_id, Path(source_path).read_text(encoding="utf-8"), output_path)

    omnivoice_module = types.ModuleType("tts.omnivoice_synth")
    omnivoice_module.omnivoice_file_to_mp3 = _omnivoice_file_to_mp3
    monkeypatch.setitem(sys.modules, "tts.omnivoice_synth", omnivoice_module)
    return seams


def _main(monkeypatch, *patterns: str) -> int:
    monkeypatch.setattr("sys.argv", ["generate_voice_samples.py", *patterns])
    return gvs.main()


def test_every_chatterbox_row_reaches_the_chatterbox_engine(sample_seams, monkeypatch):
    _main(monkeypatch)
    assert sample_seams.voices("chatterbox") == list(REGISTERED_CHATTERBOX_IDS)


def test_no_chatterbox_voice_is_ever_handed_to_edge_tts(sample_seams, monkeypatch):
    """The regression itself: a cloned-voice id is meaningless to the Edge service."""
    _main(monkeypatch)
    assert sample_seams.voices("edge") == list(ORDINARY_EDGE_IDS)
    for voice_id in APPROVED_VOICE_IDS:
        assert voice_id not in sample_seams.voices("edge")


def test_an_ordinary_run_covers_all_thirty_four_rows_split_by_backend(sample_seams,
                                                                       monkeypatch):
    _main(monkeypatch)
    assert len(sample_seams.calls) == 34
    assert len(sample_seams.voices("edge")) == 5
    assert len(sample_seams.voices("kokoro")) == 9
    assert len(sample_seams.voices("chatterbox")) == 6
    assert sample_seams.voices("qwen3") == list(ORDINARY_QWEN3_IDS)
    assert sample_seams.voices("omnivoice") == list(ORDINARY_OMNIVOICE_IDS)


def test_no_backend_reaches_another_backends_synthesis_seam(sample_seams, monkeypatch):
    _main(monkeypatch)
    assert sample_seams.voices("edge") == list(ORDINARY_EDGE_IDS)
    assert sample_seams.voices("kokoro") == list(ORDINARY_KOKORO_IDS)
    assert sample_seams.voices("chatterbox") == list(REGISTERED_CHATTERBOX_IDS)


@pytest.mark.parametrize("pattern,seam,expected", [
    ("edge", "edge", ORDINARY_EDGE_IDS),
    ("kokoro", "kokoro", ORDINARY_KOKORO_IDS),
    ("chatterbox", "chatterbox", REGISTERED_CHATTERBOX_IDS),
])
def test_a_backend_filter_selects_exactly_that_backend(sample_seams, monkeypatch,
                                                       pattern, seam, expected):
    _main(monkeypatch, pattern)
    assert sample_seams.voices(seam) == list(expected)
    assert len(sample_seams.calls) == len(expected)


def test_the_chatterbox_filter_selects_exactly_the_five_approved_rows():
    """One list of Chatterbox voices, and it is ``VOICES``."""
    assert [v.voice_id for v in gvs._select(["chatterbox"])] == list(REGISTERED_CHATTERBOX_IDS)


def test_an_ordinary_chatterbox_sample_reads_the_ordinary_sample_text(sample_seams,
                                                                     monkeypatch):
    _main(monkeypatch, "chatterbox")
    assert sample_seams.texts("chatterbox") == {gvs.SAMPLE_TEXT}
    assert gvs.CHATTERBOX_EVAL_TEXT not in sample_seams.texts("chatterbox")


def test_an_ordinary_chatterbox_sample_uses_the_generic_destination_name(sample_seams,
                                                                        monkeypatch,
                                                                        tmp_path):
    _main(monkeypatch, "chatterbox")
    assert [Path(d).name for d in sample_seams.destinations("chatterbox")] == [
        f"chatterbox_{voice_id}.mp3" for voice_id in REGISTERED_CHATTERBOX_IDS
    ]
    for dest in sample_seams.destinations("chatterbox"):
        assert Path(dest).parent == tmp_path / "manual-listen"


def test_an_ordinary_chatterbox_sample_never_lands_in_the_evaluation_folder(
        sample_seams, monkeypatch, tmp_path):
    """The four listening WAVs are evidence for a decision already made."""
    _main(monkeypatch)
    assert not (tmp_path / "manual-listen" / gvs.CHATTERBOX_EVAL_SUBDIR).exists()
    for dest in sample_seams.destinations("chatterbox"):
        assert gvs.CHATTERBOX_EVAL_SUBDIR not in Path(dest).parts
        assert dest.endswith(".mp3")


def test_ordinary_mode_never_calls_the_phase_nine_evaluation(sample_seams, monkeypatch):
    called: list[str] = []
    monkeypatch.setattr(gvs, "run_chatterbox_evaluation",
                        lambda *a, **k: called.append("ran") or [])
    _main(monkeypatch)
    assert called == []
    assert len(sample_seams.calls) == 34


def test_the_evaluation_flag_never_enters_ordinary_dispatch(sample_seams, monkeypatch):
    called: list[str] = []
    monkeypatch.setattr(gvs, "run_chatterbox_evaluation",
                        lambda *a, **k: called.append("ran") or [])
    monkeypatch.setattr(gvs, "_report_chatterbox_evaluation", lambda results, log=print: 0)
    _main(monkeypatch, "--chatterbox-eval")
    assert called == ["ran"]
    assert sample_seams.calls == []


def test_a_failing_chatterbox_sample_does_not_stop_the_remaining_voices(sample_seams,
                                                                       monkeypatch,
                                                                       capsys):
    sample_seams.fail_chatterbox_for = "chatterbox-female-2"
    code = _main(monkeypatch, "chatterbox")
    assert sample_seams.voices("chatterbox") == [
        "chatterbox-female-1", "chatterbox-male-1", "chatterbox-male-2",
        "chatterbox-male-3", "chatterbox-male-4"]
    out = capsys.readouterr().out
    assert "FAIL Chatterbox - Female 2" in out
    assert "1 failed" in out
    assert code == 1


def test_a_fully_successful_ordinary_run_reports_success(sample_seams, monkeypatch,
                                                         capsys):
    code = _main(monkeypatch)
    assert code == 0
    assert "34 ok, 0 failed" in capsys.readouterr().out


def test_edge_and_kokoro_sample_naming_is_unchanged(sample_seams, monkeypatch,
                                                    tmp_path):
    _main(monkeypatch, "edge", "kokoro")
    produced = sorted(p.name for p in (tmp_path / "manual-listen").iterdir())
    assert produced == sorted(
        [f"edge_{v}.mp3" for v in ORDINARY_EDGE_IDS]
        + [f"kokoro_{v}.mp3" for v in ORDINARY_KOKORO_IDS]
    )


# --------------------------------------------------------------------------- #
# The historical-evidence contract (v0.6.1 Plan 4 Phase 12 tuning pass)
# --------------------------------------------------------------------------- #
def test_the_evaluation_runs_at_the_historical_phase_nine_temperature(engine):
    """Production moved to 0.72; the approved WAVs were made at 0.8.

    --chatterbox-eval exists to reproduce that historical listening contract, so
    it must not silently re-render the approval evidence at the newer value.
    """
    gvs.run_chatterbox_evaluation(log=lambda _m: None)
    assert engine.generation_used is not None
    assert engine.generation_used["temperature"] == 0.8
