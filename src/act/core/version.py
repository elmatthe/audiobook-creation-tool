"""Single source of truth for the application version.

Bumped at the approved release-candidate checkpoint. ``0.8.2`` is the next shared Windows and macOS version after the
published ``0.8.1`` (v0.8.2 Phase 7). Read by ``files/dev-tools/release.py`` (v0.9.0 P04-E), which names the
distribution zips after the version a commit holds here, and available to any future about-box / ``--version`` output.
"""

VERSION = "0.8.2"
