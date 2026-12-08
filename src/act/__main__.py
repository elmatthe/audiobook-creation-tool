"""The Audiobook Creation Tool's package entry: ``python -m act`` from ``src/``, or this file run as a script.

**Not active yet (v0.9.0 P04-A).** The application window still starts from ``scripts/launcher.py`` through the
supported launchers (``Setup_and_Run-audiobook-creation-tool.bat`` and ``.command``), unchanged. Until P04-B/P04-C
move the application into this package, this entry refuses clearly (exit status 2) rather than report a launch, so
there is no second start-up path with other initialisation. When the window's code moves here, :func:`main` starts it
and the bootstrap starts this file as a script; that is when this entry becomes the GUI's process entry.

The script-entry prologue (plan section 11, refinement 8)
--------------------------------------------------------
Every ACT process entry -- the GUI, the pre-venv bootstrap, the cleanup coordinator, the optional-setup worker, the
Kokoro and OmniVoice workers, the process guardian and launch gate, the long-path probe -- runs as a script file, is
never imported as a module, and begins with the block between the two marker comments below, copied exactly.
``files/tests/source_probe.py`` ``PROCESS_ENTRIES`` lists the entries, and ``test_process_entry_contract`` holds each
identical to this one. The block is standard library only and:

- finds ``src/`` from the entry file's own location: the nearest enclosing folder named ``act`` that is a package and
  stands in a folder named ``src``. There is no fixed parent count, so an entry may sit at any depth of the package.
  It never uses the working directory, ``PYTHONPATH``, the shell, an installed package, a ``.pth`` file or another
  copy;
- refuses, with a message and exit status 1, a file that is not inside such a package (a broken or rearranged copy);
- puts that ``src/`` first on ``sys.path`` and drops every path inside the package itself (the folder Python adds for
  a script run without ``-I``), so the package's modules are importable only as ``act.*``;
- imports ``act`` and refuses unless it is the package in that same ``src/``.

It needs nothing installed, so it works under ``-I`` and ``-B`` (the workers' protections, kept), in an engine
environment that does not contain ``act``, and on the managed Python before ``env/.venv`` exists.
"""

from __future__ import annotations

# --- ACT script-entry prologue (v0.9.0 P04-A): keep identical in every process entry ---
import sys
from pathlib import Path


def _act_source_root() -> Path:
    here = Path(__file__).resolve()
    for folder in here.parents:
        if folder.name == "act" and folder.parent.name == "src" and (folder / "__init__.py").is_file():
            return folder.parent
    raise SystemExit(f"ACT cannot start: {here} is not inside an app copy's src/act package.")


def _inside_act(entry: str) -> bool:
    place = Path(entry or ".").resolve()
    return place == _SRC / "act" or _SRC / "act" in place.parents


_SRC = _act_source_root()
sys.path[:] = [str(_SRC)] + [entry for entry in sys.path if not _inside_act(entry)]
import act  # noqa: E402

if Path(act.__file__).resolve() != _SRC / "act" / "__init__.py":
    raise SystemExit(f"ACT cannot start: act was imported from {act.__file__}, not from {_SRC / 'act'}.")
# --- end of the ACT script-entry prologue ---

#: The exit status of this entry while it is not active (P04-A): it starts nothing.
NOT_ACTIVE_EXIT = 2
NOT_ACTIVE_MESSAGE = (
    "The Audiobook Creation Tool does not start from here yet: in this version the act package holds only its "
    "entry contract.\nStart it with Setup_and_Run-audiobook-creation-tool.bat (Windows) or "
    "Setup_and_Run-audiobook-creation-tool.command (macOS).\n"
)


def main() -> int:
    """Refuse clearly: the window's code is still ``scripts/launcher.py`` (P04-B/P04-C replace this body)."""
    sys.stderr.write(NOT_ACTIVE_MESSAGE)
    return NOT_ACTIVE_EXIT


if __name__ == "__main__":
    sys.exit(main())
