"""What Cover Image's source browser shows and decides, without a window.

Out of ``panel.py`` in v0.9.0 P06-A, unchanged. No Tk here: the Details fields and the thumbnails are read on a decoder
thread and cross to the window as plain data, and the selection rules are pure functions, so all three views behave
alike and every one of these can be tested without a display. :mod:`act.features.cover_image.browser` draws them.

- :class:`ImageFacts`, :func:`read_image_facts`, :func:`encode_thumbnail`: one image's Details fields and its preview,
  never raising and never writing.
- :class:`PreviewRequest`, :class:`PreviewResult`, :func:`decode_previews`, :func:`run_previews_in_thread`: the decoder.
- :func:`resolve_selection`, :func:`resolve_key`: click, Ctrl/Command-click, Shift-click and the keyboard, in list order.
- :func:`visible_span`: which items are on screen, capped at :data:`MAX_VISIBLE_ITEMS` a request.
- :class:`ThumbnailCache`: the one bounded owner of the decoded previews (:data:`THUMBNAIL_CACHE_LIMIT`).
"""

import io
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps  # needs: pip install pillow

from act.media import image_capabilities

# HEIC/HEIF is optional and is *probed*, not assumed (Decision 54A). The shared seam imports pillow-heif once, registers
# its Pillow plugin once, and reports decode and encode capability separately (Decision 3A). It never raises, so a
# machine without the codec still imports this module and still handles JPG/JPEG/PNG exactly as before. Called at
# import rather than lazily, as it was when the panel held this code, so the plugin is registered before the first
# image is opened; the probe is cached, so the modules that open images each asking costs nothing.
image_capabilities.heif_capability()

#: "Medium", in pixels: the long side of a preview tile's image.
THUMBNAIL_SIZE = 128

#: The cache's explicit, finite bound — the number of decoded previews held at
#: once, not a byte budget, because eviction has to be deterministic and a byte
#: budget would depend on the images a user happened to import. At 128px RGB
#: that is a few megabytes, and it is deliberately larger than one screenful so
#: scrolling back up does not re-decode.
THUMBNAIL_CACHE_LIMIT = 96

#: The hard cap on how many items one refresh may ask the decoder for. It is
#: what makes "visible only" true rather than merely intended: an unmapped or
#: freshly built widget honestly answers "all of it" for its own scroll extent,
#: and without this cap a 5,000-image import would decode 5,000 previews.
MAX_VISIBLE_ITEMS = 60

PENDING_TEXT = "…"
UNAVAILABLE_TEXT = "Unavailable"

FACTS_PENDING = "pending"
FACTS_READY = "ready"
FACTS_UNAVAILABLE = "unavailable"

#: Selection modifiers. ``toggle`` is Ctrl on Windows and Linux and Command on
#: macOS; ``extend`` is Shift.
SELECT_REPLACE = "replace"
SELECT_TOGGLE = "toggle"
SELECT_EXTEND = "extend"


def format_file_size(size: object) -> str:
    """A human file size, or a truthful ``Unavailable`` for anything unusable."""
    try:
        value = int(size)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return UNAVAILABLE_TEXT
    if value < 0:
        return UNAVAILABLE_TEXT
    if value < 1024:
        return f"{value} B"
    scaled = float(value)
    for unit in ("KB", "MB", "GB", "TB"):
        scaled /= 1024.0
        if scaled < 1024.0 or unit == "TB":
            return f"{scaled:.1f} {unit}"
    return UNAVAILABLE_TEXT  # pragma: no cover - the loop always returns


@dataclass(frozen=True)
class ImageFacts:
    """The five Details fields for one occurrence, and how much of it is real.

    ``filename`` and ``folder`` come from the path and are therefore always
    truthful, even for a file that cannot be opened. The other three are read
    from disk, so they carry a state: pending until the decoder answers, then
    either ready or unavailable. Nothing here ever guesses.
    """

    filename: str
    folder: str
    dimensions: str = PENDING_TEXT
    image_format: str = PENDING_TEXT
    size: str = PENDING_TEXT
    state: str = FACTS_PENDING
    detail: str = ""

    @property
    def columns(self) -> tuple[str, str, str, str, str]:
        """The Details row, in :data:`DETAILS_COLUMNS` order."""
        return (self.filename, self.dimensions, self.image_format,
                self.size, self.folder)


def path_facts(path: Path) -> ImageFacts:
    """What a path alone knows: the name and the folder. The rest is pending."""
    resolved = Path(path)
    return ImageFacts(filename=resolved.name, folder=str(resolved.parent))


#: The EXIF Orientation tag, and the values of it that turn a photo a quarter.
_EXIF_ORIENTATION = 0x0112
_QUARTER_TURNS = (5, 6, 7, 8)


def read_image_facts(path: Path) -> ImageFacts:
    """Read one image's Details fields. Never raises, and never writes.

    Runs on the decoder thread, so it touches no Tk object. A file that has
    been deleted, replaced by a directory, truncated or was never an image at
    all comes back marked unavailable with the reason kept for the log — it is
    never dropped from the list and never repaired.
    """
    resolved = Path(path)
    filename, folder = resolved.name, str(resolved.parent)
    try:
        size_text = format_file_size(resolved.stat().st_size)
    except OSError as exc:
        return ImageFacts(filename, folder, UNAVAILABLE_TEXT, UNAVAILABLE_TEXT,
                          UNAVAILABLE_TEXT, FACTS_UNAVAILABLE, str(exc))
    try:
        with Image.open(resolved) as img:
            width, height = img.size
            fmt = (img.format or "").upper() or UNAVAILABLE_TEXT
            # The size the user sees: EXIF orientations 5-8 turn the photo a
            # quarter, as the output from processing.resize_for_audiobook does.
            if img.getexif().get(_EXIF_ORIENTATION) in _QUARTER_TURNS:
                width, height = height, width
    except Exception as exc:  # noqa: BLE001 - any decoder failure is the same answer
        return ImageFacts(filename, folder, UNAVAILABLE_TEXT, UNAVAILABLE_TEXT,
                          size_text, FACTS_UNAVAILABLE, str(exc))
    return ImageFacts(filename, folder, f"{width} × {height}", fmt, size_text,
                      FACTS_READY)


def encode_thumbnail(path: Path, size: int) -> bytes | None:
    """A medium preview as PNG bytes, or ``None`` if the image cannot be read.

    PNG bytes rather than a Tk image on purpose: this runs on a worker thread,
    and plain bytes are the only thing allowed to cross the queue. ``draft``
    lets the JPEG decoder skip most of the work for a preview this small.
    """
    try:
        with Image.open(path) as img:
            img.draft("RGB", (size, size))
            preview = ImageOps.exif_transpose(img).convert("RGB")
            preview.thumbnail((size, size), Image.LANCZOS)
            buffer = io.BytesIO()
            preview.save(buffer, format="PNG")
            return buffer.getvalue()
    except Exception:  # noqa: BLE001 - an unreadable image is a placeholder, not a crash
        return None


@dataclass(frozen=True)
class PreviewRequest:
    """One item's metadata, and optionally its preview, asked for at a revision."""

    occurrence_id: str
    path: Path
    revision: int
    want_image: bool
    size: int = THUMBNAIL_SIZE


@dataclass(frozen=True)
class PreviewResult:
    """What the decoder answers. Plain data only — no widget, no Tk image."""

    occurrence_id: str
    revision: int
    facts: ImageFacts
    image_data: bytes | None = None


def decode_previews(requests, publish) -> None:
    """The decoder body. Reads images, publishes plain data, creates no Tk object.

    Kept a module-level function rather than a method so the thing that runs off
    the main thread cannot reach a widget even by accident: it is handed the
    requests and a publisher and has no other collaborator.
    """
    for request in requests:
        facts = read_image_facts(request.path)
        data = None
        if request.want_image and facts.state == FACTS_READY:
            data = encode_thumbnail(request.path, request.size)
        publish(PreviewResult(request.occurrence_id, request.revision, facts, data))


def run_previews_in_thread(requests, publish) -> threading.Thread:
    """The production runner: one short-lived daemon thread per batch.

    Batches are already capped at :data:`MAX_VISIBLE_ITEMS`, so this cannot
    accumulate threads the way a per-item thread would, and each one ends when
    its batch does.
    """
    thread = threading.Thread(
        target=decode_previews, args=(tuple(requests), publish),
        name="cover-previews", daemon=True)
    thread.start()
    return thread


def resolve_selection(order, selected, anchor, target, modifier):
    """Compute a new selection and anchor. Pure, and ordered by *order*.

    The whole point of doing this here rather than leaving it to each widget is
    that all three views then behave identically, and that ranges and anchors
    follow **manager order** rather than whatever order a widget happens to hold
    its rows in. A target that is no longer in the list changes nothing.
    """
    positions = {occurrence: index for index, occurrence in enumerate(order)}
    current = set(selected)
    if target not in positions:
        return tuple(o for o in order if o in current), anchor

    if modifier == SELECT_TOGGLE:
        if target in current:
            current.discard(target)
        else:
            current.add(target)
        new_anchor = target
    elif modifier == SELECT_EXTEND:
        start = positions[anchor] if anchor in positions else positions[target]
        stop = positions[target]
        low, high = (start, stop) if start <= stop else (stop, start)
        current = set(order[low:high + 1])
        new_anchor = anchor if anchor in positions else target
    else:
        current = {target}
        new_anchor = target
    return tuple(o for o in order if o in current), new_anchor


def resolve_key(order, selected, anchor, cursor, action):
    """Keyboard navigation over *order*. Returns (selection, anchor, cursor).

    The cursor is the item the keyboard is standing on; plain arrows move it and
    replace the selection, Shift-arrows move it and extend from the anchor, and
    nothing wraps at either end.
    """
    if not order:
        return (), anchor, cursor
    positions = {occurrence: index for index, occurrence in enumerate(order)}
    if action == "select_all":
        return (tuple(order),
                anchor if anchor in positions else order[0],
                cursor if cursor in positions else order[-1])

    index = positions.get(cursor)
    if index is None:
        index = positions.get(selected[-1], 0) if selected else 0
    if action in ("up", "extend_up"):
        index = max(0, index - 1)
    elif action in ("down", "extend_down"):
        index = min(len(order) - 1, index + 1)
    elif action == "home":
        index = 0
    elif action == "end":
        index = len(order) - 1
    else:
        raise ValueError(f"unknown key action {action!r}")

    target = order[index]
    modifier = (SELECT_EXTEND if action in ("extend_up", "extend_down")
                else SELECT_REPLACE)
    selection, new_anchor = resolve_selection(order, selected, anchor, target, modifier)
    return selection, new_anchor, target


def visible_span(first, last, count, *, maximum=MAX_VISIBLE_ITEMS):
    """Turn a pair of Tk scroll fractions into an index range, hard-capped.

    The cap is the load-bearing part. A widget that has not been mapped reports
    that all of its content is visible, which is true of its own extent and
    useless as a decoding budget, so the range is clamped to *maximum* items no
    matter what the widget says.
    """
    if count <= 0:
        return (0, 0)
    start = max(0, min(count - 1, int(math.floor(float(first) * count))))
    stop = max(start + 1, min(count, int(math.ceil(float(last) * count))))
    return (start, min(stop, start + max(1, int(maximum))))


class ThumbnailCache:
    """A bounded, least-recently-used cache of Tk images, keyed by occurrence id.

    It is the **only** owner of a decoded preview. Nothing else keeps a
    reference, so dropping an entry here is what releases the underlying Tk
    image — which is why eviction, :meth:`retain` and :meth:`clear` are the
    whole lifetime story and there is no second place to look.
    """

    __slots__ = ("_limit", "_items", "_evicted")

    def __init__(self, *, limit: int = THUMBNAIL_CACHE_LIMIT) -> None:
        bound = int(limit)
        if bound < 1:
            raise ValueError(f"a thumbnail cache needs a positive bound, got {limit!r}")
        self._limit = bound
        self._items: "OrderedDict[str, object]" = OrderedDict()
        self._evicted = 0

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def size(self) -> int:
        return len(self._items)

    @property
    def evicted(self) -> int:
        """How many entries have been dropped to stay inside the bound."""
        return self._evicted

    @property
    def keys(self) -> tuple[str, ...]:
        """Least recently used first, so eviction order is inspectable."""
        return tuple(self._items)

    def peek(self, occurrence_id: str):
        """Read without promoting — for rendering, which must not reorder use."""
        return self._items.get(occurrence_id)

    def get(self, occurrence_id: str):
        image = self._items.get(occurrence_id)
        if image is not None:
            self._items.move_to_end(occurrence_id)
        return image

    def put(self, occurrence_id: str, image: object) -> tuple[str, ...]:
        """Store *image*, returning whatever had to be evicted to make room."""
        self._items.pop(occurrence_id, None)
        self._items[occurrence_id] = image
        evicted = []
        while len(self._items) > self._limit:
            key, _dropped = self._items.popitem(last=False)
            evicted.append(key)
            self._evicted += 1
        return tuple(evicted)

    def discard(self, occurrence_id: str) -> bool:
        return self._items.pop(occurrence_id, None) is not None

    def retain(self, occurrence_ids) -> tuple[str, ...]:
        """Drop every entry that is not in *occurrence_ids*. Returns what went."""
        keep = set(occurrence_ids)
        dropped = tuple(key for key in self._items if key not in keep)
        for key in dropped:
            self._items.pop(key, None)
        return dropped

    def clear(self) -> None:
        self._items.clear()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ThumbnailCache(size={len(self._items)}, limit={self._limit})"


def placeholder_png(side: int) -> bytes:
    """The picture shown for anything that cannot be decoded, as PNG bytes: a grey square with a darker mark."""
    canvas = Image.new("RGB", (side, side), (232, 232, 232))
    mark = Image.new("RGB", (side // 3, side // 3), (176, 176, 176))
    canvas.paste(mark, (side // 3, side // 3))
    buffer = io.BytesIO()
    canvas.save(buffer, format="PNG")
    return buffer.getvalue()
