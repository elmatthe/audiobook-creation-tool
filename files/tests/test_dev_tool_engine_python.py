"""v0.8.2 Phase 6 -- developer-tool steps that import Kokoro or Chatterbox run under that engine's own interpreter.

Since Phases 5C and 5D the app's ``.venv`` carries neither engine; ``files/dev-tools/engine_python.py`` reruns such a
step with ``.venv-engines/<key>``'s interpreter. Synthetic: the interpreters here are empty stand-in files in
``tmp_path`` and ``subprocess.call`` is replaced, so nothing runs an engine.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DEV_TOOLS = REPO / "files" / "dev-tools"
if str(DEV_TOOLS) not in sys.path:
    sys.path.insert(0, str(DEV_TOOLS))

import engine_python  # noqa: E402
from shared import engine_env  # noqa: E402


def test_a_module_importable_here_runs_the_step_here():
    assert engine_python.run_under("kokoro", "json") is None


def test_without_the_engine_it_says_so_and_runs_nothing(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(engine_python.subprocess, "call", lambda *a, **k: calls.append(a) or 0)
    assert engine_python.run_under("kokoro", "no_such_module_act", root=tmp_path, argv=["tool.py"]) == 2
    assert calls == [] and ".venv-engines/kokoro" in capsys.readouterr().err


def test_with_the_engine_the_same_command_line_runs_under_its_interpreter(tmp_path, monkeypatch):
    python = engine_env.env_python(tmp_path, "chatterbox")
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    calls = []
    monkeypatch.setattr(engine_python.subprocess, "call", lambda command, cwd: calls.append((command, cwd)) or 7)
    assert engine_python.run_under("chatterbox", "no_such_module_act", root=tmp_path, argv=["tool.py", "--x"]) == 7
    assert calls == [([str(python), "tool.py", "--x"], str(tmp_path))]


@pytest.mark.parametrize("tool, call", [
    ("macos_p2_qualify.py", 'run_under("kokoro", "kokoro", root=ROOT)'),
    ("speech_ab.py", 'run_under("kokoro", "misaki", root=ROOT)'),
    ("chatterbox_colon_matrix.py", 'run_under("chatterbox", "chatterbox", root=REPO_ROOT)'),
])
def test_each_engine_step_routes_itself(tool, call):
    assert call in (DEV_TOOLS / tool).read_text(encoding="utf-8")
