"""voice_install.py — which optional component a voice needs, and whether that component's models are installed.

v0.7.0 release (Install & Continue). Since P05B Stage 2, Kokoro never downloads on first use: it loads only verified
local files (``act.runtime.setup.model_assets``). So the TTS panel must know, before it starts a run, whether the selected voice's
models are on this computer, and if not, which of the two optional components installs them. This module answers both,
cheaply and without importing an engine. OmniVoice voices keep their own complete answer
(``omnivoice_runtime.voice_availability``); this module only names their component. (The Qwen3 voices and their two
components were removed in v0.9.0 P01-C, and the Chatterbox Turbo voices and component in P01-D: such a voice has no
component here, so Install & Continue never offers one.)

**Registered voices only (v0.9.0 P01-E, plan section 7.5).** Both answers start from the voice registry's identity check
(``act.features.tts.voices.voice_refusal``): a retired or unknown engine, or a voice id its engine does not have, names no
component and is never reported installed. Until P01-E :func:`models_status` answered ``(True, "")`` for every backend
but Kokoro, a retired or unknown one included (harmless then: the panel, the dispatch and :func:`component_for` refused
it first).
"""

from __future__ import annotations

from typing import Optional

from act.runtime import engine_policy
from act.runtime.setup import protocol as proto

#: The reason prefix the panel shows for a voice whose component can be installed with Install & Continue.
NOT_INSTALLED = "not installed"


def component_for(backend: str, voice_id: str) -> Optional[str]:
    """The optional component a registered voice belongs to, or ``None`` (Edge, which needs none, and any identity that
    is not a registered voice, so Install & Continue never offers to install it)."""
    from act.features.tts import voices as voice_registry

    if voice_registry.voice_refusal(backend, voice_id) is not None:
        return None
    if backend == "kokoro":
        return proto.KOKORO
    if backend == "omnivoice":
        from act.features.tts.engines.omnivoice import runtime as ov
        return ov.COMPONENT if voice_id in {v.voice_id for v in ov.OMNIVOICE_VOICES} else None
    return None


def models_status(backend: str, voice_id: str) -> tuple[bool, str]:
    """``(ok, reason)``: whether the local model files a registered voice loads are installed.

    * Not a registered voice (a retired or unknown engine, or a voice id its engine does not have): ``(False, why)``,
      the registry's own refusal; nothing is looked at.
    * Edge: ``(True, "")``; it loads no local model.
    * Kokoro: the pinned identities of its environment, models, voice file and pronunciation model (size, then SHA-256
      unless a verification record vouches for the unchanged file).
    * OmniVoice: its own complete answer, ``act.features.tts.engines.omnivoice.runtime.voice_availability`` (the panel asks that directly).

    Never downloads, imports an engine or writes anything.
    """
    from act.features.tts import voices as voice_registry

    refusal = voice_registry.voice_refusal(backend, voice_id)
    if refusal is not None:
        return False, refusal
    if backend == engine_policy.EDGE:
        return True, ""
    try:
        if backend == engine_policy.OMNIVOICE:
            from act.features.tts.engines.omnivoice import runtime as ov
            return ov.voice_availability(voice_id)
        from act.runtime.setup import model_assets as assets
        if backend == engine_policy.KOKORO:
            # v0.8.2 Phase 5C: the Kokoro engine has its own environment; without it (or with one its receipt does
            # not vouch for) the voice cannot run, and Install & Continue installs or repairs it.
            from act.runtime.env import kokoro_env
            from act.runtime import support as runtime_support

            root = runtime_support.repo_root()
            engine = kokoro_env.assess(root)
            if engine.state == kokoro_env.REFUSED:  # v0.9.0 P02-C: installing changes nothing there
                return False, engine.reason  # names its folder; short enough for the smallest window (P02-D)
            if engine.state != kokoro_env.READY:
                return False, ("The Kokoro voice engine is " + NOT_INSTALLED + " (or must be installed again) on this "
                               "computer. Choose Install & Continue to review it and install it; Edge voices work "
                               "meanwhile.")
            names = assets.KOKORO_MODEL_NAMES + (assets.kokoro_voice_name(voice_id),)
            states = assets.assess(assets.kokoro_set(), names)
            if any(state != assets.READY for state, _detail in states.values()):
                return False, ("The Kokoro voices are " + NOT_INSTALLED + " on this computer yet. Choose Install & "
                               "Continue to review the download and install them; Edge voices work meanwhile.")
            state, detail = assets.spacy_english_state(lambda name: kokoro_env.package_version(root, name))
            if state == assets.MISSING:
                return False, ("Kokoro's English pronunciation model is " + NOT_INSTALLED + " yet. Choose Install & "
                               "Continue to review the download and install it.")
            if state != assets.READY:
                return False, f"Kokoro cannot run here: {detail}."
            return True, ""
    except Exception as exc:  # noqa: BLE001 - reported, never a crash of the panel
        return False, f"The voice's model files could not be checked ({exc})."
    return False, f"No model check is known for the {backend} voices."  # a registered engine this module does not know


def installable(backend: str, voice_id: str, reason: str) -> Optional[str]:
    """The component Install & Continue should offer for an unavailable voice, or ``None`` when installing models
    cannot help (a missing reference recording, an unsupported platform, a busy engine, ...)."""
    component = component_for(backend, voice_id)
    if component is None:
        return None
    if backend == "kokoro":
        return component if NOT_INSTALLED in reason else None
    if backend == "omnivoice":
        # Offered through the existing optional setup (v0.8.0 Phase 3 added the component), and only when installing
        # could help: never without an NVIDIA GPU, never for a voice whose own recording is missing or changed, never
        # through a link or at a folder this copy did not make, nor once engine and model are ready. This copy's own
        # unchecked engine is offered: installing checks it without downloading.
        if component not in proto.COMPONENTS:
            return None
        try:
            from act.features.tts.engines.omnivoice import runtime as ov
            return component if ov.install_would_help(voice_id) else None
        except Exception:  # noqa: BLE001
            return None
    return None
