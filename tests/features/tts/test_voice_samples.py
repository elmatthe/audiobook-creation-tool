"""Ordinary registered-voice sampling (``files/dev-tools/generate_voice_samples.py``): one sample per voice, each through its own engine.

Moved here in v0.9.0 P01-D from the Chatterbox evaluation suite (section R, the v0.6.1 Plan 4 Phase 10 remediation),
which was removed with that engine. The rule it proves is shared: ordinary mode dispatches on ``VoiceEntry.backend``
(Edge, Kokoro, OmniVoice), never "not Kokoro means Edge"; one failing voice is reported and the others continue; a
fully successful run says so; and samples are named ``<backend>_<voice_id>.mp3`` in the manual-listen folder. Since
P01-D both platforms offer the same 20 voices.

Every engine is stubbed at the seam ordinary mode uses. Nothing here loads a model, reaches the network, or writes
outside ``tmp_path``.
"""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
# v0.9.0 P04-E: the voice-sample tool is a developer tool in files/dev-tools/ (scripts/tts/ before); conftest.py puts
# that folder on sys.path.

import generate_voice_samples as gvs  # noqa: E402

#: Written out literally, in registry order (never read from the code under test).
EDGE_IDS = ("en-US-SteffanNeural", "en-US-AndrewNeural", "en-US-AriaNeural", "en-US-AvaNeural", "en-US-JennyNeural")
# v0.6.7 Decision B added am_fenrir, am_puck, am_onyx and bm_daniel inside the Kokoro block (registry order).
KOKORO_IDS = ("af_heart", "af_bella", "am_michael", "am_fenrir", "am_puck", "am_onyx", "bf_emma", "bm_george",
              "bm_daniel")
# v0.8.0: the six OmniVoice rows come last (the Qwen3 rows that stood before them went in v0.9.0 P01-C, the Chatterbox
# Turbo rows in P01-D).
OMNIVOICE_IDS = ("omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
                 "omnivoice-male-3", "omnivoice-male-4")


class _SampleSeams:
    """Records every ordinary-mode synthesis call, per engine seam."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, str]] = []  # (seam, voice, text, dest)
        self.fail_for: str | None = None

    def record(self, seam: str, voice_id: str, text: str, dest) -> None:
        if voice_id == self.fail_for:
            raise RuntimeError(f"the {seam} engine could not narrate {voice_id}")
        self.calls.append((seam, voice_id, text, str(dest)))
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"stub mp3 for " + str(voice_id).encode())

    def voices(self, seam: str) -> list[str]:
        return [voice for s, voice, _t, _d in self.calls if s == seam]

    def destinations(self, seam: str) -> list[str]:
        return [dest for s, _v, _t, dest in self.calls if s == seam]


@pytest.fixture
def sample_seams(monkeypatch, tmp_path):
    """Stub Edge, Kokoro and OmniVoice at the seams ordinary mode may use."""
    seams = _SampleSeams()
    out = tmp_path / "manual-listen"
    out.mkdir()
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

    kokoro_module = types.ModuleType("act.features.tts.engines.kokoro")
    kokoro_module.synthesize_text_to_mp3 = _kokoro_mp3
    monkeypatch.setitem(sys.modules, "act.features.tts.engines.kokoro", kokoro_module)

    # v0.8.0: OmniVoice's sample route reaches ``omnivoice_file_to_mp3`` (the production path); never the real engine.
    def _omnivoice_file_to_mp3(source_path, output_path, voice_id=None, **kwargs) -> None:
        seams.record("omnivoice", voice_id, Path(source_path).read_text(encoding="utf-8"), output_path)

    omnivoice_module = types.ModuleType("act.features.tts.engines.omnivoice.synth")
    omnivoice_module.omnivoice_file_to_mp3 = _omnivoice_file_to_mp3
    monkeypatch.setitem(sys.modules, "act.features.tts.engines.omnivoice.synth", omnivoice_module)
    return seams


def _main(monkeypatch, *patterns: str) -> int:
    monkeypatch.setattr("sys.argv", ["generate_voice_samples.py", *patterns])
    return gvs.main()


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_an_ordinary_run_covers_all_twenty_rows_split_by_backend(sample_seams, monkeypatch, platform):
    """Both platforms sample the same 20 voices since v0.9.0 P01-D (Windows sampled 26 until then)."""
    from act.runtime import engine_policy

    monkeypatch.setattr(engine_policy, "current_platform", lambda: platform)
    _main(monkeypatch)
    assert len(sample_seams.calls) == 20
    assert sample_seams.voices("edge") == list(EDGE_IDS)
    assert sample_seams.voices("kokoro") == list(KOKORO_IDS)
    assert sample_seams.voices("omnivoice") == list(OMNIVOICE_IDS)
    assert {seam for seam, *_rest in sample_seams.calls} == {"edge", "kokoro", "omnivoice"}


@pytest.mark.parametrize("pattern,seam,expected", [
    ("edge", "edge", EDGE_IDS),
    ("kokoro", "kokoro", KOKORO_IDS),
    ("omnivoice", "omnivoice", OMNIVOICE_IDS),
])
def test_a_backend_filter_selects_exactly_that_backend(sample_seams, monkeypatch, pattern, seam, expected):
    _main(monkeypatch, pattern)
    assert sample_seams.voices(seam) == list(expected)
    assert len(sample_seams.calls) == len(expected)


def test_a_failing_sample_does_not_stop_the_remaining_voices(sample_seams, monkeypatch, capsys):
    sample_seams.fail_for = "omnivoice-female-2"
    code = _main(monkeypatch, "omnivoice")
    assert sample_seams.voices("omnivoice") == [v for v in OMNIVOICE_IDS if v != "omnivoice-female-2"]
    out = capsys.readouterr().out
    assert "FAIL OmniVoice - Female 2" in out
    assert "5 ok, 1 failed" in out
    assert code == 1


def test_a_fully_successful_ordinary_run_reports_success(sample_seams, monkeypatch, capsys):
    code = _main(monkeypatch)
    assert code == 0
    assert "20 ok, 0 failed" in capsys.readouterr().out


def test_sample_naming_is_backend_and_voice_id_in_the_manual_listen_folder(sample_seams, monkeypatch, tmp_path):
    _main(monkeypatch)
    produced = sorted(p.name for p in (tmp_path / "manual-listen").iterdir())
    assert produced == sorted([f"edge_{v}.mp3" for v in EDGE_IDS] + [f"kokoro_{v}.mp3" for v in KOKORO_IDS]
                              + [f"omnivoice_{v}.mp3" for v in OMNIVOICE_IDS])
    for seam in ("edge", "kokoro", "omnivoice"):
        assert all(Path(d).parent == tmp_path / "manual-listen" for d in sample_seams.destinations(seam))


#: Written out literally (the same sentence since before v0.6.1 Plan 4).
SAMPLE_TEXT = ("The quick brown fox jumps over the lazy dog. "
               "This is a short sample of this voice reading two sentences aloud.")


def test_every_engine_reads_the_one_ordinary_sample_text(sample_seams, monkeypatch):
    assert gvs.SAMPLE_TEXT == SAMPLE_TEXT
    _main(monkeypatch)
    for seam in ("edge", "kokoro", "omnivoice"):
        assert {text.strip() for s, _v, text, _d in sample_seams.calls if s == seam} == {SAMPLE_TEXT}, seam


def test_the_real_output_folder_is_the_ignored_manual_listen_folder(monkeypatch):
    import subprocess

    made: list[Path] = []
    monkeypatch.setattr(Path, "mkdir", lambda self, *a, **k: made.append(self))  # name it, never create it
    assert gvs._out_dir() == REPO_ROOT / "files" / "test-for-manual-listen-elmatthe"
    probe = subprocess.run(["git", "check-ignore", "--no-index", "-q",
                            "files/test-for-manual-listen-elmatthe/omnivoice_omnivoice-female-1.mp3"],
                           cwd=REPO_ROOT, capture_output=True)
    assert probe.returncode == 0, "the samples must never be staged by accident"
