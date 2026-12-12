"""lock_pins.py -- the versions the app pins, read from its committed uv projects (v0.8.2 Phase 6).

Phase 6 retired ``scripts/requirements.txt`` and its two hash locks (and the Qwen3/OmniVoice package lists); a test that
needs "the version X is pinned at" now reads the locked projects themselves: ``env/pyproject.toml`` (exact ``==``
pins; pytest in the ``dev`` group) and ``uv.lock`` for the base environment, an engine's ``uv.lock`` (through
``act.runtime.env.engine_env.locked_versions``, the dependency graph under one platform's markers) for an engine. Standard
library only.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PYPROJECT = REPO / "env" / "pyproject.toml"
UV_LOCK = REPO / "env" / "uv.lock"

_PIN = re.compile(r"\s*([A-Za-z0-9_.-]+)\s*==\s*([^\s;]+)")


def norm(name: str) -> str:
    """A distribution name as PEP 503 compares them."""
    return re.sub(r"[-_.]+", "-", name).lower()


def project() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


def direct_pins() -> dict[str, str]:
    """``{name: version}`` of the base project's exact pins: its dependencies and its dependency groups (``dev``)."""
    data = project()
    specs = list(data["project"]["dependencies"])
    for group in data.get("dependency-groups", {}).values():
        specs += [spec for spec in group if isinstance(spec, str)]
    pins: dict[str, str] = {}
    for spec in specs:
        found = _PIN.match(spec)
        if found:
            pins[norm(found.group(1))] = found.group(2)
    return pins


def base_lock_versions() -> dict[str, str]:
    """``{name: version}`` of every package the base ``uv.lock`` names (the project itself excluded)."""
    lock = tomllib.loads(UV_LOCK.read_text(encoding="utf-8"))
    return {norm(p["name"]): str(p["version"]) for p in lock["package"] if "virtual" not in (p.get("source") or {})}


def engine_versions(key: str, platform: str = "win32") -> dict[str, str]:
    """``{name: version}`` that engine *key*'s ``uv.lock`` installs on *platform*."""
    from act.runtime.env import engine_env

    return engine_env.locked_versions(REPO, key, platform)
