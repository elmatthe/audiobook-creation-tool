"""Neutral TTS-panel helpers for the engine-routing tests (v0.9.0 P01-C).

They replace ``Qwen3Stub``, ``panel_kwargs`` and ``select`` from the deleted ``test_qwen3_gui.py``: the invariants those
tests pinned (output names from frozen labels, a retry keeps its frozen label after a rename, each engine asks only its
own availability seam, a clone never reaches another engine's twin) are now driven through a retained local engine,
OmniVoice, through its ``omnivoice_status`` seam and a stub ``tts.omnivoice_synth`` module at ``sys.modules``.

**No synthesis ever runs**: nothing here touches a model, a GPU, the network or an engine environment.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

from shared.cancellation import ConversionCancelled


class OmniVoiceStub:
    """Stands in for ``tts.omnivoice_synth`` and answers the OmniVoice availability seam from a dictionary.

    ``failing`` makes every source whose name contains it fail (a retryable item failure); ``cancel_at_chunk`` makes
    the engine behave like one that observed a Cancel at a chunk boundary (it calls it, leaves a partial file, raises).
    """

    def __init__(self, *, available=None, failing: str = ""):
        self.calls: list[dict] = []
        self.status_requests: list[str] = []
        self.available: dict[str, tuple[bool, str]] = dict(available or {})
        self.failing = failing
        self.cancel_at_chunk = None

    def status(self, voice_id: str) -> tuple[bool, str]:
        self.status_requests.append(voice_id)
        return self.available.get(voice_id, (True, "ok"))

    def omnivoice_file_to_mp3(self, source_path, output_mp3_path, voice_id, **kwargs):
        self.calls.append({"source": str(source_path), "output": str(output_mp3_path), "voice_id": voice_id, **kwargs})
        cancel_check = kwargs.get("cancel_check")
        if cancel_check is not None and cancel_check():
            raise ConversionCancelled("Conversion cancelled by user.")
        if self.cancel_at_chunk is not None:
            self.cancel_at_chunk()
            Path(output_mp3_path).parent.mkdir(parents=True, exist_ok=True)
            Path(output_mp3_path).write_bytes(b"a partly written file")
            raise ConversionCancelled("Conversion cancelled by user.")
        if self.failing and self.failing in Path(source_path).name:
            raise RuntimeError("the OmniVoice engine refused this book")
        kwargs["progress_callback"](1, 1)
        Path(output_mp3_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_mp3_path).write_bytes(b"audio")

    def install(self, monkeypatch):
        module = types.ModuleType("tts.omnivoice_synth")
        module.omnivoice_file_to_mp3 = self.omnivoice_file_to_mp3
        monkeypatch.setitem(sys.modules, "tts.omnivoice_synth", module)
        return self


def panel_kwargs(omnivoice: OmniVoiceStub, chatterbox=None) -> dict:
    """The panel's availability seams answered by the stubs (and nothing installable: no Install & Continue offer)."""
    kwargs = {"omnivoice_status": omnivoice.status, "installable": lambda backend, voice_id, reason: None}
    if chatterbox is not None:
        kwargs["chatterbox_status"] = chatterbox.status
    return kwargs


def select(panel, label: str) -> None:
    """Choose *label* in the voice list as a person would (the selection event included)."""
    panel.selected_voice_label.set(label)
    panel._on_voice_selected()
