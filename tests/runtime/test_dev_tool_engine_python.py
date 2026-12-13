"""v0.8.2 Phase 6 -- developer-tool steps that import an engine's packages run under that engine's own interpreter.

Since Phase 5C the app's ``.venv`` does not carry Kokoro (nor, from 5D until v0.9.0 P01-D, Chatterbox Turbo);
``files/dev-tools/engine_python.py`` reruns such a step with ``.venv-engines/<key>``'s interpreter. Synthetic: the
interpreters here are empty stand-in files in ``tmp_path`` and ``subprocess.call`` is replaced, so nothing runs an
engine.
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
from act.runtime.env import engine_env  # noqa: E402


def test_a_module_importable_here_runs_the_step_here():
    assert engine_python.run_under("kokoro", "json") is None


def test_without_the_engine_it_says_so_and_runs_nothing(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(engine_python.subprocess, "call", lambda *a, **k: calls.append(a) or 0)
    assert engine_python.run_under("kokoro", "no_such_module_act", root=tmp_path, argv=["tool.py"]) == 2
    assert calls == [] and ".venv-engines/kokoro" in capsys.readouterr().err


def test_with_the_engine_the_same_command_line_runs_under_its_interpreter(tmp_path, monkeypatch):
    python = engine_env.env_python(tmp_path, "omnivoice")
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    calls = []
    monkeypatch.setattr(engine_python.subprocess, "call", lambda command, cwd: calls.append((command, cwd)) or 7)
    assert engine_python.run_under("omnivoice", "no_such_module_act", root=tmp_path, argv=["tool.py", "--x"]) == 7
    assert calls == [([str(python), "tool.py", "--x"], str(tmp_path))]


def test_where_the_engine_is_not_offered_it_says_so_instead_of_asking_for_an_install(tmp_path, monkeypatch, capsys):
    """v0.8.2 Phase 6 macOS acceptance: a Mac was told to "install the chatterbox voices first", which it cannot. (The
    engine a platform does not offer is Kokoro here, made so by the stand-in policy, since Chatterbox Turbo was removed
    in v0.9.0 P01-D.)"""
    from act.runtime import engine_policy

    monkeypatch.setattr(engine_policy, "is_offered", lambda engine, platform=None: engine != "kokoro")
    calls = []
    monkeypatch.setattr(engine_python.subprocess, "call", lambda *a, **k: calls.append(a) or 0)
    assert engine_python.run_under("kokoro", "no_such_module_act", root=tmp_path, argv=["tool.py"]) == 2
    err = capsys.readouterr().err
    assert calls == [] and engine_policy.not_offered_message("kokoro") in err and "Install" not in err


@pytest.mark.parametrize("tool, engine, module", [
    ("macos_p2_qualify.py", "kokoro", "kokoro"),
    ("speech_ab.py", "kokoro", "misaki"),
    # chatterbox_colon_matrix.py routed itself to Chatterbox Turbo until v0.9.0 P01-D removed both.
])
def test_each_engine_step_routes_itself_from_a_root_the_tool_defines(tool, engine, module):
    """v0.8.2 Phase 6 macOS acceptance: ``speech_ab.py probe`` named a ``ROOT`` it never defined (a NameError on every
    platform), which a check of the call's text alone could not see."""
    import ast

    tree = ast.parse((DEV_TOOLS / tool).read_text(encoding="utf-8"))
    defined = {target.id for node in tree.body if isinstance(node, ast.Assign) for target in ast.walk(node)
               if isinstance(target, ast.Name) and isinstance(target.ctx, ast.Store)}
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and getattr(node.func, "attr", None) == "run_under"]
    assert len(calls) == 1, tool
    call = calls[0]
    assert [arg.value for arg in call.args] == [engine, module]
    root = {keyword.arg: keyword.value for keyword in call.keywords}["root"]
    assert isinstance(root, ast.Name) and root.id in defined, f"{tool} routes with root={ast.unparse(root)}"
