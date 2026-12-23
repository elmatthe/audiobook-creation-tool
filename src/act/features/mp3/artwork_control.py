"""MP3 Tool: the Book Artwork control, one caption, a small preview and Choose / Clear. Tk presentation only.

Out of ``panel.py`` in v0.9.0 P06-B, unchanged. The panel draws one for Shared and one for the current Book. Decoding,
thumbnailing and every rule about what a chosen image becomes live in :mod:`act.media.artwork.images`; this only turns
that service's in-memory thumbnail into something a label can show. It reads no workspace and asks no dialog: choosing
and clearing are the panel's callbacks.
"""

import tkinter as tk
from tkinter import ttk

from act.media.artwork import images as artwork_images
from act.ui.widgets import action_style, style_name

# Tk's side of the artwork preview.
try:
    from PIL import ImageTk
except Exception:  # pragma: no cover - Pillow is a pinned requirement
    ImageTk = None

#: The preview's box, in pixels: the thumbnail is scaled into it, in memory.
PREVIEW_MAX = (40, 40)


class ArtworkControl:
    """Book Artwork: a caption, a small preview and Choose / Clear. MP3-owned.

    Deliberately **not** a ``SharedMetadataSurface`` field: artwork is a file, not
    a line of text, so it gets its own control drawn once for Shared and once for
    the current Book. Whether the Book copy is enabled is the model's Decision 20B
    answer (``disabled_fields``) combined with the run lock, in the same two-reason
    shape the surface uses — clearing one reason never wrongly enables a control
    the other still holds.

    The preview is a display-only thumbnail scaled in memory; the selected file
    is never opened for writing, resized or rewritten.
    """

    def __init__(self, parent, *, caption: str, theme, shared: bool,
                 on_choose, on_clear, natural: bool = False) -> None:
        self.caption = caption
        self.path = ""
        self.has_preview = False
        self._overridden = False
        self._locked = False
        self._closed = False
        self._image = None
        self._on_choose = on_choose
        self._on_clear = on_clear

        self.frame = ttk.Frame(
            parent, style=style_name(theme, "shared_surface" if shared else "surface"))
        self.caption_label = ttk.Label(
            self.frame, text=caption,
            style=style_name(theme, "shared_label" if shared else "label"))
        self.preview = ttk.Label(
            self.frame, text="(none)", anchor="center", width=6,
            style=style_name(theme, "shared_secondary" if shared else "secondary_label"))
        # Fixed character widths keep the pair compact; a theme whose native
        # buttons carry their own bezel padding (aqua) asks for the natural
        # width instead. ``theme`` is the appearance bundle and only styles.
        # Each takes its label's own width (ttk width 0), never a fixed
        # allocation: a width of 7 cut "Choose…" to "Choose." (v0.7.2 Phase 5,
        # ACT72-020; the same correction as act.ui.artwork_picker).
        self.btn_choose = ttk.Button(self.frame, text="Choose…",
                                     style=action_style(theme, "artwork_choose"),
                                     command=self._choose,
                                     **({} if natural else {"width": 0}))
        self.btn_clear = ttk.Button(self.frame, text="Clear",
                                    style=action_style(theme, "artwork_clear"),
                                    command=self._clear,
                                    **({} if natural else {"width": 0}))
        # Two rows only -- caption, then the two buttons side by side -- with
        # the preview spanning both on the left, so the control is no taller
        # than a label and an entry and the band it sits in stays compact.
        self.preview.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 6))
        self.caption_label.grid(row=0, column=1, columnspan=2, sticky="w")
        self.btn_choose.grid(row=1, column=1, sticky="ew")
        self.btn_clear.grid(row=1, column=2, sticky="ew", padx=(4, 0))

    def _choose(self) -> None:
        if not self._closed and self._usable():
            self._on_choose()

    def _clear(self) -> None:
        if not self._closed and self._usable():
            self._on_clear()

    @property
    def enabled(self) -> bool:
        """Usable only when **neither** reason holds — override or run lock."""
        return not (self._overridden or self._locked)

    def _usable(self) -> bool:
        return self.enabled

    def set_path(self, path: str) -> None:
        """Show *path*'s preview, or the no-artwork placeholder for blank.

        The thumbnail is the artwork service's, scaled in memory; the stored
        value stays the source path and the source is never touched. A path
        that cannot be previewed is shown as such rather than dropped: the
        selection is the user's until they change it.
        """
        self.path = str(path or "")
        self._image = None
        self.has_preview = False
        if not self.path:
            self.preview.configure(image="", text="(none)")
            return
        if ImageTk is None:
            self.preview.configure(image="", text="(no preview)")
            return
        try:
            thumb = artwork_images.preview_image(self.path, PREVIEW_MAX)
            self._image = ImageTk.PhotoImage(thumb)
            self.preview.configure(image=self._image, text="")
            self.has_preview = True
        except (artwork_images.ArtworkError, Exception):
            self.preview.configure(image="", text="(no preview)")

    def set_enabled(self, enabled: bool) -> None:
        """The Shared-override reason. ``set_locked`` is the run reason."""
        self._overridden = not bool(enabled)
        self._apply_state()

    def set_locked(self, locked: bool) -> None:
        self._locked = bool(locked)
        self._apply_state()

    def _apply_state(self) -> None:
        state = "normal" if self._usable() and not self._closed else "disabled"
        for button in (self.btn_choose, self.btn_clear):
            try:
                button.configure(state=state)
            except tk.TclError:
                pass

    def close(self) -> None:
        self._closed = True
        self._apply_state()
        self._image = None
