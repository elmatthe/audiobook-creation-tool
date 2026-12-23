"""engine_policy.py — which voice engines and setup components this app offers: the one answer every TTS surface asks.

**One roster, every platform (v0.9.0 P01-E).** The app offers every registered engine (``act.runtime.engines``):
Microsoft Edge TTS, Kokoro and OmniVoice, 20 voices, on Windows and on macOS alike. Until v0.9.0 P01-D removed
Chatterbox Turbo (SKIPPED BY OWNER DECISION on a Mac, Q2=A) a Mac offered fewer engines than Windows, and this module
answered per platform; with no engine left that one platform lacks, that machinery is gone. Each engine's own gates
(an NVIDIA GPU on Windows, Apple Silicon on a Mac, its installed files) still decide whether a voice can run on a given
computer; this policy never adds or removes anything there. :data:`MACOS` and :func:`current_platform` remain for the
wording that really differs between the platforms (a Mac's OmniVoice line, its setup limits).

**Registered, retired, unknown.** An engine key is registered (:data:`ENGINES`), retired (:data:`RETIRED_ENGINE_NAMES`:
Qwen3-TTS removed in P01-C, Chatterbox Turbo in P01-D, named so a request for one is refused in words that say it was
removed) or unknown (anything else, refused as given). The same three-way answer holds for optional-setup components:
a component is registered only if the registry lists it as one (:data:`COMPONENT_ENGINES`); a registered *engine*
name is not a component (Edge needs no install), and a retired component is refused as removed. Nothing here is ever
substituted by another engine, voice or component.

Standard library only and free of every app import but the engine registry (``act.runtime.engines``, standard library
only too): the first-run setup imports it in the base interpreter before the app's environment exists, and
``act.features.tts.voices`` imports it. The engine list, the names and the component map are derived from that registry,
never kept here as a second copy.
"""

from __future__ import annotations

import sys
from typing import Iterable

from act.runtime import engines as _registry

EDGE = "edge"
KOKORO = "kokoro"
OMNIVOICE = "omnivoice"

#: Every engine the app offers, on every platform, in registry order (``act.features.tts.voices.BACKENDS`` is the same list).
ENGINES: tuple[str, ...] = _registry.TABLES.engines

#: ``sys.platform`` on macOS: only for wording that differs between the platforms, never for which engines exist.
MACOS = "darwin"

#: The names a person reads.
ENGINE_NAMES: dict[str, str] = dict(_registry.TABLES.names)

#: Engines earlier versions offered and v0.9.0 removed, with the name a person knew them by (Qwen3-TTS in P01-C,
#: Chatterbox Turbo in P01-D). Never offered, never registered, never imported: only named in the refusal. Their setup
#: components are listed so that a request for one is refused as retired rather than as unknown.
RETIRED_ENGINE_NAMES: dict[str, str] = {"qwen3": "Qwen3-TTS", "chatterbox": "Chatterbox Turbo"}
RETIRED_COMPONENT_ENGINES: dict[str, str] = {"qwen3-customvoice": "qwen3", "qwen3-base": "qwen3",
                                             "chatterbox": "chatterbox"}

#: Each optional-setup component and the engine it installs (``act.runtime.setup.protocol.COMPONENTS``, from the
#: same registry). Edge has no component: it needs no local model.
COMPONENT_ENGINES: dict[str, str] = dict(_registry.TABLES.component_engines)


class EngineNotOffered(RuntimeError):
    """An engine or setup component the app does not offer (retired or unknown) was asked to run, install, repair or be
    probed. Nothing happened. ``engine`` is the key as given (a retired component names its former engine)."""

    def __init__(self, engine: str, message: str) -> None:
        super().__init__(message)
        self.engine = engine


def current_platform() -> str:
    """``sys.platform``, read now (never cached): for wording that differs between the platforms."""
    return sys.platform


def is_offered(engine: object) -> bool:
    """Whether *engine* is a registered engine. Anything else -- a retired key, an unknown one, a non-string -- is not."""
    return isinstance(engine, str) and engine in ENGINES


def component_offered(component: object) -> bool:
    """Whether *component* is a registered optional-setup component. An engine name that is not also a component (Edge),
    a retired component and an unknown one are not."""
    return isinstance(component, str) and component in COMPONENT_ENGINES


def offered_components(components: Iterable[str]) -> tuple[str, ...]:
    """*components* without the ones that are not registered components, order kept."""
    return tuple(c for c in components if component_offered(c))


def offered_engine_list_text() -> str:
    """``"Microsoft Edge TTS, Kokoro or OmniVoice"``: the engines the app offers, for a sentence."""
    names = [ENGINE_NAMES[e] for e in ENGINES]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " or " + names[-1]


def is_retired(engine: object) -> bool:
    """Whether *engine* is an engine an earlier version offered and this version removed (:data:`RETIRED_ENGINE_NAMES`)."""
    return isinstance(engine, str) and engine in RETIRED_ENGINE_NAMES


def not_offered_message(engine: object) -> str:
    """The plain, actionable refusal for an engine key the app does not offer: what, that nothing happened, what to do.

    Any key is accepted and none raises: a retired engine is named as removed, anything else as given."""
    if is_retired(engine):
        return (f"{RETIRED_ENGINE_NAMES[engine]} voices are no longer part of this app (they were removed in v0.9.0), "
                f"so nothing was started, installed or downloaded. Choose a {offered_engine_list_text()} voice "
                "instead.")
    return (f"The voice engine {engine!r} is not part of this app, so nothing was started, installed or downloaded. "
            f"Choose a {offered_engine_list_text()} voice instead.")


def require_offered(engine: object) -> None:
    """Return quietly for a registered engine; otherwise raise :class:`EngineNotOffered` with its message."""
    if not is_offered(engine):
        raise EngineNotOffered(str(engine), not_offered_message(engine))


def component_refusal_message(component: object) -> str:
    """Why *component*, which is not a registered optional-setup component, cannot be installed: a retired engine's
    component in that engine's own words, anything else (an engine that needs no install, such as Edge, included) as
    not an optional component."""
    if isinstance(component, str) and component in RETIRED_COMPONENT_ENGINES:
        return not_offered_message(RETIRED_COMPONENT_ENGINES[component])
    return f"{component!r} is not an optional component"


def require_component_offered(component: object) -> None:
    """Return quietly for a registered optional-setup component; otherwise raise :class:`EngineNotOffered` (``engine``:
    the retired engine a retired component installed, else the component as given) with
    :func:`component_refusal_message`. Membership is strict: a name is never read as an engine instead."""
    if component_offered(component):
        return
    engine = RETIRED_COMPONENT_ENGINES.get(component, component) if isinstance(component, str) else component
    raise EngineNotOffered(str(engine), component_refusal_message(component))
