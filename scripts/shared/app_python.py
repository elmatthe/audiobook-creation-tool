"""app_python.py — this copy's own base interpreter, and whose interpreter a ``home`` is (v0.8.2 Phase 4). Standard
library only.

The app's environment (``.venv``) and every engine environment run on the uv-managed CPython 3.12.15 (PBS 20261009)
in ``files/runtime-data/uv/python/<versioned folder>``, which stage 0 installs. This module is the one resolver every
consumer asks, so they never drift apart:

* :func:`managed` -- the interpreter, by platform.
* :func:`is_own_base` -- whether a candidate is exactly that interpreter.
* :func:`owner_of_home` -- the installation root whose own interpreter folder a ``pyvenv.cfg`` ``home`` is (a copied
  app folder still runs on the original's Python: ``shared.venv_integrity.foreign_base_python``).

v0.9.0 P02-A retired the interpreter v0.7.0 to v0.8.1 placed in ``files/runtime-data/python``: v0.9.0 needs a fresh
installation folder, so nothing recognises, adopts or runs on it any more, and nothing here moves or deletes it. An
environment whose ``home`` names it is not this copy's managed interpreter, so the launch's interpreter check
(``shared.uv_runner.home_problem``) never trusts it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from shared import uv_runner


def _platform(platform: Optional[str]) -> str:
    return sys.platform if platform is None else platform


def managed(root, platform: Optional[str] = None) -> Path:
    return uv_runner.managed_python(root, platform)


def _same(first, second) -> bool:
    from shared import venv_layout

    return venv_layout.same_path(first, second)


def is_own_base(root, candidate, platform: Optional[str] = None) -> bool:
    """True when *candidate* is exactly this copy's managed base interpreter."""
    return _same(candidate, managed(root, platform))


def owner_of_home(home, platform: Optional[str] = None) -> Optional[Path]:
    """The installation root whose own managed interpreter folder *home* is, else None.

    Used to recognise an environment that runs on another copy's Python (a copied app folder, v0.7.0 D1)."""
    parts = Path(os.path.abspath(str(home))).parts
    folded = tuple(part.casefold() for part in parts)
    if _platform(platform) != "win32" and folded and folded[-1] == "bin":
        parts, folded = parts[:-1], folded[:-1]
    managed_tail = ("files", "runtime-data", "uv", "python", uv_runner.pins(platform).python_key.casefold())
    if len(parts) > len(managed_tail) and folded[-len(managed_tail):] == managed_tail:
        return Path(*parts[: -len(managed_tail)])
    return None
