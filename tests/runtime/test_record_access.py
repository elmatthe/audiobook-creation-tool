"""Production record and receipt reads (``act.runtime.env.records``, ``act.runtime.env.engine_env``).

Moved verbatim in v0.9.0 P01-A from ``test_windows_qualification_adapters.py`` when the qualification adapters it tested
(fresh-windows, fresh-copy, optional-engines) were retired: these two tests exercise production modules, not the adapters.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path

import pytest


_OPEN_WATCH: list = []
_OPEN_HOOK: list = []


def _open_hook(event, args):
    if event != "open" or not _OPEN_WATCH or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    path = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    for watched, seen in _OPEN_WATCH:
        if path in watched:
            seen.append(watched[path])


@contextlib.contextmanager
def _ordinary_opens(named: dict):
    """Arm the observer for ``{name: path}``; yields the names of the watched files opened the ordinary way, in order."""
    if not _OPEN_HOOK:
        sys.addaudithook(_open_hook)
        _OPEN_HOOK.append(True)
    layer = ({os.path.normcase(os.path.abspath(path)): name for name, path in named.items()}, [])
    _OPEN_WATCH.append(layer)
    try:
        yield layer[1]
    finally:
        _OPEN_WATCH.remove(layer)


def test_the_record_reader_is_scoped_restored_and_never_falls_back(tmp_path):
    """``act.runtime.env.records``: by default the ordinary read; inside a block exactly the supplied reader (nested blocks
    stack); a refusal propagates as the reader's own ``OSError`` and nothing reads the path instead; the reader is restored
    when the block ends, an exception included."""
    from act.runtime.env import records as record_access

    record = tmp_path / "record.json"
    record.write_bytes(b'{"a": 1}')
    assert record_access.read_bytes(record) == b'{"a": 1}'
    asked: list = []

    def refusing(path):
        asked.append(path)
        raise PermissionError(13, "refused by the held reader")

    with _ordinary_opens({"record": record}) as ordinary:
        with record_access.reading_through(refusing):
            with pytest.raises(PermissionError, match="refused by the held reader"):
                record_access.read_bytes(record)
            with record_access.reading_through(lambda path: b"inner"):
                assert record_access.read_bytes(record) == b"inner"
            with pytest.raises(PermissionError):
                record_access.read_bytes(record)
        with pytest.raises(RuntimeError):
            with record_access.reading_through(lambda path: b"x"):
                raise RuntimeError("the block ends abnormally")
    assert ordinary == [] and asked == [record, record]
    assert record_access._READER.get() is None and record_access.read_bytes(record) == b'{"a": 1}'


@pytest.mark.parametrize("data", [b'{"schema": 1, "engine": "kokoro", "lock": {"x": 1}}', b'{"schema": 2, "engine": "kokoro"}',
                                  b'{"schema": 1, "engine": "qwen3"}', b"[1, 2]", b"{not json", b"\xff\xfe", b'\xef\xbb\xbf{}',
                                  None], ids=["valid", "another-schema", "another-engine", "not-an-object", "malformed",
                                              "not-utf8", "bom", "absent"])
def test_the_receipt_rules_are_the_same_for_a_path_read_and_for_bytes_read_another_way(tmp_path, monkeypatch, data):
    """``engine_env.parse_receipt`` and ``receipt_payload_problem`` are ``read_receipt``'s and ``receipt_problem``'s own rules,
    separated from the reading: judged from the bytes, every case answers exactly as the path read does."""
    from act.runtime.env import engine_env

    monkeypatch.setattr(engine_env, "lock_identity", lambda root, key: {"x": 1})
    path = engine_env.receipt_path(tmp_path, "kokoro")
    path.parent.mkdir(parents=True)
    if data is not None:
        path.write_bytes(data)
    payload = engine_env.parse_receipt(data, "kokoro")
    assert payload == engine_env.read_receipt(tmp_path, "kokoro") == _receipt_as_read_before_9b1u(path, "kokoro")
    assert engine_env.receipt_payload_problem(tmp_path, "kokoro", payload) == engine_env.receipt_problem(tmp_path, "kokoro")


def _receipt_as_read_before_9b1u(path: Path, key: str):
    """``engine_env.read_receipt`` as it was before v0.8.2 Phase 9B-1U (an independent oracle: the production read must be
    unchanged)."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get("schema") != 1 or payload.get("engine") != key:
        return None
    return payload
