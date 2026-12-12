"""app_python.py — this copy's own base interpreter (v0.8.2 Phase 4). Standard library only.

The app's environment (``env/.venv``) and every engine environment run on the uv-managed CPython 3.12.15 (PBS 20261009)
in ``env/python/<versioned folder>`` (v0.9.0 P03-B), which stage 0 installs. This module is the one resolver every
consumer asks, so they never drift apart:

* :func:`managed` -- the interpreter, by platform.
* :func:`is_own_base` -- whether a candidate is exactly that interpreter.

(v0.9.0 P02-C retired ``owner_of_home``, which recognised a copied app folder from ``pyvenv.cfg``: the environment
records name the installation folder they were made in, so a moved or copied one is refused by that.)

v0.9.0 P02-A retired the interpreter v0.7.0 to v0.8.1 placed in ``files/runtime-data/python``: v0.9.0 needs a fresh
installation folder, so nothing recognises, adopts or runs on it any more, and nothing here moves or deletes it. An
environment whose ``home`` names it is not this copy's managed interpreter, so the launch's interpreter check
(``act.runtime.env.uv.home_problem``) never trusts it.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional

from act.runtime.env import uv as uv_runner


def _platform(platform: Optional[str]) -> str:
    return sys.platform if platform is None else platform


def managed(root, platform: Optional[str] = None) -> Path:
    return uv_runner.managed_python(root, platform)


def _same(first, second) -> bool:
    from act.runtime.env import venv_layout

    return venv_layout.same_path(first, second)


def is_own_base(root, candidate, platform: Optional[str] = None) -> bool:
    """True when *candidate* is exactly this copy's managed base interpreter."""
    return _same(candidate, managed(root, platform))
