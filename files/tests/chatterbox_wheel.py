"""Test-only (v0.8.2 Phase 5D): the pinned Chatterbox Turbo wheel's own code, answered by the Chatterbox engine
environment's interpreter (``.venv-engines/chatterbox``, ``shared.chatterbox_env``).

Since 5D the app's ``.venv`` no longer carries chatterbox-tts (it lives only in the engine's own environment), so a test
that compares this repository's code with the wheel's -- its ``punc_norm``, the source of ``ChatterboxTurboTTS.generate``,
the defaults of its parameters -- asks that environment's interpreter instead of importing the wheel here. One child
process per test session answers every question (importing the wheel takes seconds); it reads JSON lines on standard
input, imports nothing but the wheel, loads no model and has the Hugging Face hub offline. It ends when this process
does.

Where this copy has no ready Chatterbox environment the asking test skips with :data:`ABSENT_REASON`. That absence is
not excused by the skip policy (an engine's absence never is): it is reported, never hidden. On a platform that does not
offer Chatterbox at all (macOS, owner decision P4C: ``shared.engine_policy``) there is no environment to be absent, and the
test skips with :data:`NOT_OFFERED_REASON` instead (v0.8.2 Revision 51), which that platform's policy names node by node.
Never shipped.
"""

from __future__ import annotations

import atexit
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ABSENT_REASON = ("the Chatterbox Turbo engine environment (.venv-engines/chatterbox) is not installed and ready in this "
                 "copy, so the pinned wheel's own code cannot be consulted")
NOT_OFFERED_REASON = ("Chatterbox Turbo is not offered on this platform (owner decision, macOS P4C), so there is no "
                      "engine environment whose pinned wheel could be consulted")
#: The child's whole program: the questions it answers, nothing else.
_SERVER = r"""
import inspect, json, sys
import chatterbox.tts_turbo as turbo
from chatterbox.tts_turbo import ChatterboxTurboTTS, punc_norm
generate = ChatterboxTurboTTS.generate

def defaults(function):
    return {name: p.default for name, p in inspect.signature(function).parameters.items()
            if p.default is not inspect.Parameter.empty}

for line in sys.stdin:
    request = json.loads(line)
    op = request["op"]
    if op == "punc_norm":
        answer = punc_norm(request["text"])
    elif op == "generate_source":
        answer = inspect.getsource(generate)
    elif op == "generate_defaults":
        answer = defaults(generate)
    elif op == "prepare_defaults":
        answer = defaults(ChatterboxTurboTTS.prepare_conditionals)
    elif op == "module_source":
        answer = open(turbo.__file__, encoding="utf-8").read()
    else:
        answer = None
    sys.stdout.write(json.dumps({"answer": answer}, default=repr) + "\n")
    sys.stdout.flush()
"""
_lock = threading.Lock()
_child: subprocess.Popen | None = None


def engine_python() -> Path | None:
    """The interpreter of this copy's Chatterbox environment when its receipt vouches for it, else ``None``."""
    from shared import chatterbox_env

    if chatterbox_env.assess(REPO).state != chatterbox_env.READY:
        return None
    return chatterbox_env.python(REPO)


def _stop() -> None:
    global _child
    child, _child = _child, None
    if child is not None and child.poll() is None:
        try:
            child.stdin.close()
            child.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            child.kill()
            child.wait(10)


def _ask(op: str, **fields):
    global _child
    with _lock:
        if _child is None or _child.poll() is not None:
            python = engine_python()
            if python is None:
                from shared import engine_policy

                offered = engine_policy.is_offered(engine_policy.CHATTERBOX, sys.platform)
                pytest.skip(ABSENT_REASON if offered else NOT_OFFERED_REASON)
            env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"}
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            _child = subprocess.Popen([str(python), "-I", "-B", "-c", _SERVER], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                      env=env, creationflags=flags)
            atexit.register(_stop)
        _child.stdin.write(json.dumps({"op": op, **fields}) + "\n")
        _child.stdin.flush()
        line = _child.stdout.readline()
    if not line:
        raise RuntimeError("the Chatterbox engine environment's interpreter ended without answering")
    return json.loads(line)["answer"]


def punc_norm(text: str) -> str:
    """``chatterbox.tts_turbo.punc_norm(text)`` exactly as the pinned wheel computes it."""
    return _ask("punc_norm", text=text)


def generate_source() -> str:
    """``inspect.getsource(ChatterboxTurboTTS.generate)`` of the pinned wheel."""
    return _ask("generate_source")


def generate_defaults() -> dict:
    """The defaults of ``ChatterboxTurboTTS.generate``'s parameters, as ``chatterbox_synth.generation_defaults`` reads
    them in the engine's own environment."""
    return _ask("generate_defaults")


def prepare_defaults() -> dict:
    """The defaults of ``ChatterboxTurboTTS.prepare_conditionals``'s parameters in the pinned wheel."""
    return _ask("prepare_defaults")


def module_source() -> str:
    """The text of the pinned wheel's ``chatterbox/tts_turbo.py``."""
    return _ask("module_source")
