"""The read-only "Output folder" displays, kept true for as long as their panels live (v0.9.0 P05-F; out of
``act.core.output_paths``).

A tool panel shows where its next run will go. The launcher builds each panel once and keeps it, and Preferences & Data
can change the output base while the panel is there, so a panel that read the answer only when it was built would go on
telling the user something untrue (the run itself was always right: it resolves its folder when it starts).

*Where a run goes* is decided in one place, :func:`act.core.output_paths.destination_hint`, which is pure: it creates
nothing and promises no run number. This module only keeps the variables that display it: :func:`display` gives a panel
its variable, and :func:`refresh` sets every one again after Preferences saved or reset the base. Six variables and one
caller, so a short list and not an event bus.

A display belongs to the widget it was made for and ends with it: the registration is dropped on that widget's
``<Destroy>``, so a closed panel is never written to and its variable is not kept alive here. What a panel shows besides
the hint (a run's own folder, once it has one) is the panel's, and never reaches a run's frozen destination.

Main thread only, like every Tk call.
"""

from __future__ import annotations

import tkinter as tk

from act.core import config, output_paths

#: ``(tool key, variable)`` of every display whose owner still exists, in the order they were made.
_displays: list[tuple[str, tk.Variable]] = []


def display(owner: tk.Misc, tool_key: str) -> tk.StringVar:
    """A variable showing where *tool_key*'s next run will go, kept current until *owner* is destroyed.

    An unknown tool key raises (:class:`~act.core.output_paths.UnknownToolError`) here, when the panel is built, rather
    than silently never refreshing.
    """
    variable = tk.StringVar(owner, value=output_paths.destination_hint(tool_key))
    entry = (tool_key, variable)
    _displays.append(entry)

    def ended(event) -> None:
        if str(event.widget) == str(owner):  # a toplevel also hears its children's
            _forget(entry)

    owner.bind("<Destroy>", ended, add="+")
    return variable


def refresh(effective=None) -> int:
    """Set every live display to the current effective base. Returns how many were set.

    Never raises: refreshing a label must not be able to break the caller that has just saved a preference. A variable
    that cannot be set any more (its interpreter has gone) is dropped.
    """
    snapshot = config.get_effective() if effective is None else effective
    updated = 0
    for entry in list(_displays):
        tool_key, variable = entry
        try:
            variable.set(output_paths.destination_hint(tool_key, snapshot))
        except Exception:  # noqa: BLE001 - the display is gone, or the base cannot be shown: never the caller's failure
            _forget(entry)
            continue
        updated += 1
    return updated


def _forget(entry: tuple[str, tk.Variable]) -> None:
    """Drop one registration, by identity (two Tk variables compare equal by name)."""
    _displays[:] = [known for known in _displays if known is not entry]
