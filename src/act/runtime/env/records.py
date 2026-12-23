"""record_access.py — the one read of the small records that vouch for what is installed (v0.8.2 Phase 9B-1U).

The engine environments' receipts (``act.runtime.env.engine_env``) and the Kokoro model verification records
(``act.runtime.setup.model_assets``) are small JSON records the readiness checks read (the Qwen3 models' markers and Chatterbox Turbo's
model records were too, until v0.9.0 P01-C and P01-D removed those engines). :func:`read_bytes` is that read. By default it is exactly the ordinary read by path it always was,
so the application's behaviour is unchanged.

A caller that must not read them by path supplies its own reader for the duration of a block (:func:`reading_through`).
The optional-engines qualification does: it reads every protected file through folders it holds open, so a folder swapped
for a link between a look and a read cannot redirect it (Codex's 9B-1T finding C1: the readiness checks it asks read those
records again by path). Inside the block every record read goes through that reader alone. Its refusal is an ``OSError``,
which every caller already answers as an unreadable record -- not ready -- and it is never a reason to read the path
instead: there is no fallback here. The reader belongs to the calling context (a ``contextvars`` variable), so it is
restored when the block ends however it ends, and nothing changes for other callers; a thread started inside the block
does not inherit it.

Standard library only: the bootstrap and the pre-venv estimate import its callers.
"""

from __future__ import annotations

import contextlib
import contextvars
from pathlib import Path
from typing import Callable, Iterator, Optional

#: ``reader(path) -> bytes`` for the current context, or ``None`` for the ordinary read.
_READER: contextvars.ContextVar[Optional[Callable[[Path], bytes]]] = contextvars.ContextVar("act_record_reader", default=None)


def using_reader() -> bool:
    """Whether the caller requires protected record access in this context."""
    return _READER.get() is not None


def read_bytes(path) -> bytes:
    """The bytes of the record at *path*: through the reader of the current :func:`reading_through` block if there is one
    (its refusal propagates as the ``OSError`` it raised), otherwise the ordinary read. Raises ``OSError`` either way."""
    reader = _READER.get()
    if reader is None:
        return Path(path).read_bytes()
    return reader(Path(path))


@contextlib.contextmanager
def reading_through(reader: Callable[[Path], bytes]) -> Iterator[None]:
    """Read every record through *reader* until the block ends (see the module docstring)."""
    token = _READER.set(reader)
    try:
        yield
    finally:
        _READER.reset(token)
