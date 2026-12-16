"""What counts as a link for the output services, the importer and cleanup — v0.9.0 P05-D.

A symlink, a Windows junction and any other reparse point are all links. ``Path.is_symlink`` says no to a junction,
so a check built on it alone fails open on the case that matters most on Windows: a junction redirects every read,
walk, write and delete through it to somewhere else entirely.

Until P05-D the same function was written twice, byte for byte, in ``act.core.output_paths`` (destinations, staging)
and ``act.runtime.maintenance.maintenance`` (cleanup), and the importer borrowed the runtime copy, so loading the
import contracts loaded the environment layer. Now those three ask this module; none of them grows a second classifier.

Not every ``is_link`` in the application is this one, on purpose: ``act.runtime.env.venv_layout.is_link`` and
``act.runtime.support.is_link`` answer True for something they cannot read (they guard environments and engine data,
where an unreadable entry must be refused), while this rule answers False and its callers settle readability first.
Standard library only, no filesystem writes.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

__all__ = ["is_link"]


def is_link(path) -> bool:
    """True for a symlink, a Windows junction, or any other reparse point.

    ``False`` for a path that cannot be read at all: that is not "safe to walk into". A caller that would descend
    settles existence and readability first (the importer's scanner does), and a caller that would delete re-checks
    every entry it reaches.
    """
    path = Path(path)
    try:
        if path.is_symlink():
            return True
    except OSError:
        return False
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", None)
    if reparse is None:
        return False
    try:
        attributes = os.lstat(path).st_file_attributes  # Windows only
    except (OSError, AttributeError):
        return False
    return bool(attributes & reparse)
