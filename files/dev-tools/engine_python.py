"""Dev tools: run a step under a voice engine's own interpreter (v0.8.2 Phase 6).

Since v0.8.2 Phase 5C, Kokoro is installed in its own environment (``.venv-engines/<key>``; Chatterbox Turbo too, from
Phase 5D until v0.9.0 P01-D); the app's ``.venv`` no longer carries it. A developer-tool step that imports an engine's
packages in-process calls :func:`run_under` first. Where the package is importable it returns ``None`` and the step
runs in this process; under the root ``.venv`` it runs the same command line again with the engine's interpreter and
returns that exit code; and when the engine is not installed it says so and returns 2 (where this platform does not
offer the engine at all, ``act.runtime.engine_policy`` says that instead of asking for an install). Engine environments
import the app's own ``scripts`` modules (their workers run them), so a tool needs nothing else.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[2]


def run_under(key: str, module: str, *, root: Path = REPO_ROOT, argv: Optional[list] = None) -> Optional[int]:
    """``None`` when *module* imports here; otherwise the exit code of this command run by engine *key*'s interpreter."""
    if importlib.util.find_spec(module) is not None:
        return None
    scripts = str(root / "src")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from act.runtime.env import engine_env

    python = engine_env.env_python(root, key)
    if not python.is_file():
        from act.runtime import engine_policy

        if not engine_policy.is_offered(key):
            print(f"{module} is not importable by {sys.executable}: {engine_policy.not_offered_message(key)}",
                  file=sys.stderr)
            return 2
        print(f"{module} is not importable by {sys.executable}, and the {key} environment is not installed "
              f"({python.relative_to(root).as_posix()} is missing). Install the {key} voices first.", file=sys.stderr)
        return 2
    command = [str(python), *(sys.argv if argv is None else argv)]
    print(f"{module} lives in the {key} environment: running this step with {python.relative_to(root).as_posix()}",
          file=sys.stderr)
    return subprocess.call(command, cwd=str(root))
