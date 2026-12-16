"""Finishing Tk variables, images and fonts on Tk's own thread (v0.9.0 P05-C; the window's teardown since v0.7.2).

A ``tkinter.Variable``, ``PhotoImage`` or ``Font`` deletes its Tcl side in ``__del__``. Left inside a reference cycle it
is the collector that runs that, on whichever thread happens to allocate -- often a worker -- and Tkinter then hands the
call to the main loop and waits for it. While the window is open that is usually only a short delay, but it has no bound:
if Tk's thread is at that moment waiting for something the worker holds, neither ever continues. (Cancel does wait for a
child start in progress, :meth:`act.core.jobs.JobController.request_cancel`, and a collection was seen landing in one.)

So what is done with its Tk objects finishes them itself, here, while it is on Tk's thread: exactly what ``__del__``
would do, after which ``__del__`` has nothing left to do wherever it eventually runs. The application does this for the
whole window once its main loop has ended (``launcher._finish_tk_objects``); a window that closes while the application
runs on does it for its own variables.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Iterable
from tkinter import font as tkfont


def finish(obj: object, interp: object) -> bool:
    """Delete *obj*'s Tcl variable, image or font from *interp* exactly as its ``__del__`` would, and mark it done.

    True when there was something to finish. False for anything else: another kind of object, another interpreter's, or
    one already finished. Tk's thread only.
    """
    if isinstance(obj, tk.Variable):
        if obj._tk is None or obj._tk is not interp:
            return False
        try:
            if interp.getboolean(interp.call("info", "exists", obj._name)):
                interp.globalunsetvar(obj._name)
            for name in obj._tclCommands or ():
                interp.deletecommand(name)
        except tk.TclError:
            pass
        obj._tclCommands = None
        obj._tk = None
        return True
    if isinstance(obj, tk.Image):
        if obj.tk is not interp or not obj.name:
            return False
        try:
            interp.call("image", "delete", obj.name)
        except tk.TclError:
            pass
        obj.name = None
        return True
    if isinstance(obj, tkfont.Font):
        if obj._tk is not interp or not obj.delete_font:
            return False
        try:
            interp.call("font", "delete", obj.name)
        except tk.TclError:
            pass
        obj.delete_font = False
        return True
    return False


def finish_all(owner: tk.Misc, objects: Iterable[object]) -> int:
    """:func:`finish` each of *objects* of the closing window *owner*. Returns how many were finished."""
    return sum(finish(obj, owner.tk) for obj in tuple(objects))
