"""v0.9.0 P01-B — what every optional install shares (``act.runtime.setup.downloads``): the verified, resumable download, the
install lock, and the contained command runner.

Moved here, unchanged in what they assert, from ``test_qwen3_setup.py`` when the code left ``tts/qwen3_setup.py``.
Downloads are served by a small local HTTP server that supports ``Range`` and can misbehave on request (drop the
connection, ignore ``Range``, send wrong bytes, redirect, refuse). The install-lock tests redirect only the app folder
(``runtime_support.repo_root``); the command-runner tests run a real, contained Python child. Nothing reaches the
network, a real installation or the developer's runtime folder. ``Hub``, ``opener`` and ``no_sleep`` serve the
engine-specific installer tests too.

v0.9.0 P01-C: the download's User-Agent is ``ACT-Setup`` (it was ``ACT-Qwen3-Setup``) and the install lock is the common
``setup.lock`` alone, refusing in the words every voice shares.
"""

from __future__ import annotations

import os
import sys
import threading
import types
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from act.runtime.process import job as process_containment
from act.runtime import support as runtime_support
from act.runtime.setup import downloads as setup_support

from test_runtime_support import hold_in_another_process, make_junction, stop_holder


@pytest.fixture()
def hub(monkeypatch):
    """A running, empty hub (``serve`` puts a file on it), with the installer's address and block size pointed at it."""
    server = Hub({})
    monkeypatch.setattr(setup_support, "HUB_URL", f"http://127.0.0.1:{server.port}/{{repo}}/resolve/{{revision}}/{{path}}")
    monkeypatch.setattr(setup_support, "DOWNLOAD_BLOCK", 4)  # several reads per file, so a mid-stream cut really is mid-stream
    yield server
    server.close()


@pytest.fixture()
def app_root(tmp_path, monkeypatch):
    """This copy's folder is ``tmp_path``: the setup lock (still in its historical ``files/runtime-data/qwen3/`` folder)
    lives there, never in the developer's real runtime folder."""
    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    (tmp_path / "scripts").mkdir()
    return tmp_path


# --------------------------------------------------------------------------- #
# A local stand-in for a model hub
# --------------------------------------------------------------------------- #
class Hub:
    def __init__(self, files: dict[str, bytes]):
        self.files = files  # request path -> bytes
        self.requests: list[dict] = []
        self.drop_once: dict[str, int] = {}  # path -> bytes to send before the connection is cut (first request only)
        self.status: dict[str, int] = {}
        self.ignore_range: set[str] = set()
        self.wrong_bytes: set[str] = set()  # right length, wrong content
        self.redirects: dict[str, str] = {}
        self.slow: set[str] = set()
        hub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):  # silence
                pass

            def do_GET(self):  # noqa: N802
                path = self.path
                hub.requests.append({"path": path, "range": self.headers.get("Range"),
                                     "agent": self.headers.get("User-Agent"),
                                     "auth": self.headers.get("Authorization")})
                if path in hub.status:
                    self.send_error(hub.status[path])
                    return
                if path in hub.redirects:
                    self.send_response(302)
                    self.send_header("Location", hub.redirects[path])
                    self.end_headers()
                    return
                data = hub.files.get(path)
                if data is None:
                    self.send_error(404)
                    return
                if path in hub.wrong_bytes:
                    data = bytes((b ^ 0xFF) for b in data)
                start, status = 0, 200
                header = self.headers.get("Range")
                if header and path not in hub.ignore_range:
                    start = int(header.split("=")[1].split("-")[0])
                    if start >= len(data):
                        self.send_error(416)
                        return
                    status = 206
                body = data[start:]
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                if status == 206:
                    self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
                self.end_headers()
                if path in hub.drop_once:
                    cut = hub.drop_once.pop(path)
                    self.wfile.write(body[:cut])
                    self.wfile.flush()
                    self.connection.close()
                    return
                try:
                    self.wfile.write(body)
                except OSError:
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def paths(self) -> list[str]:
        return [r["path"] for r in self.requests]


class PlainHttpOnly(urllib.request.HTTPSHandler):
    """Stands where ``build_opener`` puts its HTTPS handler, which builds a TLS context and so loads this platform's
    certificate store -- inside a sandbox answering Windows, Windows' own store (``ssl.enum_certificates``), which only
    Windows has. The hub is plain HTTP on loopback, so no TLS context is ever needed; an https URL fails the test
    instead of reaching anything. Every other handler ``build_opener`` installs is unchanged."""

    def __init__(self):
        urllib.request.AbstractHTTPHandler.__init__(self)  # no TLS context

    def https_open(self, req):
        raise AssertionError(f"the loopback hub is plain HTTP; {req.full_url} was asked for")


def opener(request):
    return urllib.request.build_opener(PlainHttpOnly).open(request, timeout=10)


def no_sleep(seconds: float) -> None:
    pass


# --------------------------------------------------------------------------- #
# Downloading one file: resumable, bounded, verified
# --------------------------------------------------------------------------- #
DATA = b"0123456789abcdefghijklmnopqrstuvwxyz" * 3


DIGEST = runtime_support.sha256_file.__globals__["hashlib"].sha256(DATA).hexdigest()


def serve(hub, data=DATA, path="/f.bin"):
    hub.files[path] = data
    return f"http://127.0.0.1:{hub.port}{path}"


def test_a_download_is_verified_and_leaves_no_part_file(hub, tmp_path):
    url = serve(hub)
    target = tmp_path / "out" / "f.bin"
    seen = []
    setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, progress=seen.append, sleep=no_sleep)
    assert target.read_bytes() == DATA and sum(seen) == len(DATA) and len(seen) > 2
    assert [p.name for p in target.parent.iterdir()] == ["f.bin"]
    request = hub.requests[0]
    assert request["agent"] == "ACT-Setup" and request["auth"] is None  # no credentials of any kind are sent
    assert request["range"] is None


def test_a_cut_connection_resumes_from_the_part_file_with_a_range_request(hub, tmp_path):
    url = serve(hub)
    hub.drop_once["/f.bin"] = 30
    target = tmp_path / "f.bin"
    setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert target.read_bytes() == DATA
    assert [r["range"] for r in hub.requests] == [None, "bytes=30-"]  # the second request asked only for the rest


def test_a_server_that_ignores_range_restarts_the_file_cleanly(hub, tmp_path):
    url = serve(hub)
    target = tmp_path / "f.bin"
    (tmp_path / "f.bin.part").write_bytes(DATA[:20])
    hub.ignore_range.add("/f.bin")
    setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert target.read_bytes() == DATA  # not 20 bytes of old data followed by a whole new copy
    assert hub.requests[0]["range"] == "bytes=20-"


def test_wrong_bytes_of_the_right_length_are_rejected_and_never_installed(hub, tmp_path):
    url = serve(hub)
    hub.wrong_bytes.add("/f.bin")
    target = tmp_path / "f.bin"
    with pytest.raises(setup_support.SetupError, match=r"after 3 attempts.*SHA-256"):
        setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, sleep=no_sleep, attempts=3)
    assert not target.exists() and not (tmp_path / "f.bin.part").exists()
    assert len(hub.requests) == 3 and all(r["range"] is None for r in hub.requests)  # corruption is not resumed


def test_a_short_file_is_a_failure_not_an_install(hub, tmp_path):
    url = serve(hub)
    target = tmp_path / "f.bin"
    with pytest.raises(setup_support.SetupError, match="after 2 attempts"):
        setup_support.download_file(url, target, len(DATA) + 10, DIGEST, opener=opener, sleep=no_sleep, attempts=2)
    assert not target.exists()  # the server had fewer bytes than the manifest promises: never installed


@pytest.mark.parametrize("code", [401, 403, 404])
def test_a_refusal_is_reported_at_once_without_retrying(hub, tmp_path, code):
    url = serve(hub)
    hub.status["/f.bin"] = code
    with pytest.raises(setup_support.SetupError, match=f"HTTP {code}"):
        setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert len(hub.requests) == 1


def test_a_server_error_is_retried_with_backoff_then_gives_up_with_progress_kept(hub, tmp_path):
    url = serve(hub)
    hub.status["/f.bin"] = 503
    (tmp_path / "f.bin.part").write_bytes(DATA[:10])
    waits = []
    with pytest.raises(setup_support.SetupError, match="Your progress is kept"):
        setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=waits.append, attempts=3)
    assert len(hub.requests) == 3 and waits == [2.0, 5.0]
    assert (tmp_path / "f.bin.part").read_bytes() == DATA[:10]  # the partial file survives for the next attempt


def test_a_range_that_no_longer_fits_discards_the_part_and_starts_over(hub, tmp_path):
    url = serve(hub)
    (tmp_path / "f.bin.part").write_bytes(DATA[:10])
    hub.status["/f.bin"] = 416
    calls = {"n": 0}

    def flaky_opener(request):
        calls["n"] += 1
        if calls["n"] == 2:
            hub.status.pop("/f.bin")  # the server recovers once the stale part is gone
        return opener(request)

    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=flaky_opener, sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA


def test_a_redirect_is_followed(hub, tmp_path):
    serve(hub, path="/cdn/blob")
    hub.redirects["/f.bin"] = f"http://127.0.0.1:{hub.port}/cdn/blob"
    setup_support.download_file(f"http://127.0.0.1:{hub.port}/f.bin", tmp_path / "f.bin", len(DATA), DIGEST, opener=opener,
                     sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA


def test_cancelling_keeps_the_part_and_the_next_attempt_resumes_it(hub, tmp_path):
    url = serve(hub)
    target = tmp_path / "f.bin"
    seen = []

    def progress(n):
        seen.append(n)

    with pytest.raises(setup_support.SetupCancelled):
        setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, progress=progress,
                         cancel_check=lambda: sum(seen) >= 12, sleep=no_sleep)
    part = tmp_path / "f.bin.part"
    assert part.is_file() and 12 <= part.stat().st_size < len(DATA) and not target.exists()
    held = part.stat().st_size
    setup_support.download_file(url, target, len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert target.read_bytes() == DATA and hub.requests[-1]["range"] == f"bytes={held}-"


def test_an_oversized_part_file_is_discarded(hub, tmp_path):
    url = serve(hub)
    (tmp_path / "f.bin.part").write_bytes(DATA + b"extra")
    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA and hub.requests[0]["range"] is None


def test_the_default_network_door_is_the_one_the_suite_closes(tmp_path):
    """A test that forgets to inject an opener must fail loudly instead of downloading gigabytes."""
    with pytest.raises(AssertionError, match="real network connection"):
        setup_support._default_opener(urllib.request.Request("http://127.0.0.1:9/never"))


def test_the_hub_url_pins_the_immutable_revision():
    """The address names the exact commit the manifest pins."""
    spec = types.SimpleNamespace(repo="Example/Model-Repo", revision="c" * 40)
    url = setup_support.hub_url(spec, "speech_tokenizer/model.safetensors")
    assert url == f"https://huggingface.co/{spec.repo}/resolve/{spec.revision}/speech_tokenizer/model.safetensors"


# --------------------------------------------------------------------------- #
# Responses that cannot be the expected file (Codex S3)
# --------------------------------------------------------------------------- #
class FakeResponse:
    """A response whose bytes and headers the test controls; only ``read1`` exists, like a streaming socket."""

    def __init__(self, status=200, headers=None, chunks=()):
        self.status, self.headers, self.chunks, self.reads = status, headers or {}, list(chunks), 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def getcode(self):
        return self.status

    def read1(self, n=-1):
        self.reads += 1
        return self.chunks.pop(0)[:n] if self.chunks else b""


def fake_opener(response):
    return lambda request: response


def test_a_body_longer_than_the_manifest_size_is_cut_off_and_rejected(tmp_path):
    big = FakeResponse(chunks=[b"x" * 10] * 50)  # no Content-Length, endless supply
    target = tmp_path / "f.bin"
    with pytest.raises(setup_support.SetupError, match="more data than the 25 bytes expected"):
        setup_support.download_file("http://x/f.bin", target, 25, "0" * 64, opener=fake_opener(big), sleep=no_sleep, attempts=1)
    part = tmp_path / "f.bin.part"
    assert part.stat().st_size <= 25 and big.reads < 10  # it stopped reading; it did not write the 500 offered bytes


@pytest.mark.parametrize("response, message", [
    (FakeResponse(200, {"Content-Length": "999"}, [b"x"]), "the server's file is 999 bytes but 25 were expected"),
    (FakeResponse(200, {"Content-Encoding": "gzip"}, [b"x"]), "gzip-encoded data"),
    (FakeResponse(206, {"Content-Range": "bytes 0-9/25"}, [b"x"]), "different part of the file"),
    (FakeResponse(206, {}, [b"x"]), "different part of the file"),
    (FakeResponse(204, {}, []), "unexpected HTTP status 204"),
])
def test_a_response_that_cannot_be_the_expected_file_is_refused_before_any_byte_is_written(tmp_path, response, message):
    target = tmp_path / "f.bin"
    (tmp_path / "f.bin.part").write_bytes(b"0123456789")  # forces a Range request, so a 206 is the right answer
    with pytest.raises(setup_support.SetupError, match=message):
        setup_support.download_file("http://x/f.bin", target, 25, "0" * 64, opener=fake_opener(response), sleep=no_sleep, attempts=1)
    assert (tmp_path / "f.bin.part").read_bytes() == b"0123456789" and not target.exists()


def test_reads_return_what_has_arrived_so_a_cancel_is_not_stuck_behind_a_stalled_block(tmp_path):
    response = FakeResponse(chunks=[b"abc", b"def", b"ghi"])
    seen = []
    with pytest.raises(setup_support.SetupCancelled):
        setup_support.download_file("http://x/f.bin", tmp_path / "f.bin", 9, "0" * 64, opener=fake_opener(response),
                         progress=seen.append, cancel_check=lambda: len(seen) >= 2, sleep=no_sleep)
    assert response.reads >= 2 and (tmp_path / "f.bin.part").is_file()


def test_the_default_read_timeout_is_short_enough_to_bound_a_cancel():
    assert setup_support.READ_TIMEOUT_S <= 30


# --------------------------------------------------------------------------- #
# Scratch files, links and a cancellable back-off (Codex S4)
# --------------------------------------------------------------------------- #
def link_or_skip(make):
    try:
        make()
    except (OSError, NotImplementedError):
        pytest.skip("this account may not create that kind of link")


def test_a_part_file_that_shares_its_bytes_with_another_file_is_never_appended_to(hub, tmp_path):
    outside = tmp_path / "outside.bin"
    outside.write_bytes(DATA[:10])
    part = tmp_path / "f.bin.part"
    os.link(outside, part)  # a second name for a file elsewhere: appending here would grow that file too
    assert runtime_support.scratch_is_unsafe(part)
    url = serve(hub)
    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA and outside.read_bytes() == DATA[:10]
    assert hub.requests[0]["range"] is None  # nothing was resumed from it


def test_a_part_file_that_is_a_symbolic_link_is_removed_not_followed(hub, tmp_path):
    outside = tmp_path / "outside.bin"
    outside.write_bytes(DATA[:10])
    part = tmp_path / "f.bin.part"
    link_or_skip(lambda: os.symlink(outside, part))
    url = serve(hub)
    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA and outside.read_bytes() == DATA[:10]
    assert not part.exists() and not part.is_symlink()


def test_an_ordinary_leftover_part_file_is_still_resumed(hub, tmp_path):
    (tmp_path / "f.bin.part").write_bytes(DATA[:10])
    assert not runtime_support.scratch_is_unsafe(tmp_path / "f.bin.part")
    url = serve(hub)
    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert hub.requests[0]["range"] == "bytes=10-" and (tmp_path / "f.bin").read_bytes() == DATA


def test_a_cancel_during_a_retry_wait_is_honoured_within_a_slice_not_after_the_whole_delay(hub, tmp_path):
    url = serve(hub)
    hub.status["/f.bin"] = 503
    waits = []

    def sleeping(seconds):
        waits.append(seconds)

    with pytest.raises(setup_support.SetupCancelled):
        setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=sleeping, attempts=3,
                         cancel_check=lambda: len(waits) >= 2)
    assert waits == [setup_support.BACKOFF_SLICE_S, setup_support.BACKOFF_SLICE_S] and len(hub.requests) == 1  # no third request either


def test_a_retry_wait_without_a_cancel_still_adds_up_to_the_full_delay_in_short_slices(hub, tmp_path):
    url = serve(hub)
    hub.status["/f.bin"] = 503
    waits = []
    with pytest.raises(setup_support.SetupError, match="Your progress is kept"):
        setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=waits.append, attempts=3,
                         cancel_check=lambda: False)
    assert abs(sum(waits) - (2.0 + 5.0)) < 1e-9 and max(waits) <= setup_support.BACKOFF_SLICE_S


@pytest.mark.skipif(sys.platform != "win32", reason="junctions are a Windows mechanism")
def test_a_part_path_that_is_a_junction_is_removed_and_its_target_is_left_alone(hub, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("precious", encoding="utf-8")
    part = tmp_path / "f.bin.part"
    make_junction(part, outside)
    assert runtime_support.scratch_is_unsafe(part)
    url = serve(hub)
    setup_support.download_file(url, tmp_path / "f.bin", len(DATA), DIGEST, opener=opener, sleep=no_sleep)
    assert (tmp_path / "f.bin").read_bytes() == DATA and (outside / "keep.txt").read_text("utf-8") == "precious"
    assert not part.exists() and list(outside.iterdir()) == [outside / "keep.txt"]


# --------------------------------------------------------------------------- #
# The install lock: one install or repair of this copy at a time
# --------------------------------------------------------------------------- #
def test_two_installs_cannot_run_at_once(app_root):
    with setup_support.InstallLock():
        with pytest.raises(setup_support.SetupError, match="already being installed") as refused:
            setup_support.InstallLock().acquire()
    # v0.9.0 P01-C: the words every platform has (no engine is named).
    assert str(refused.value) == ("Voices of this copy of the app are already being installed or repaired. Wait for "
                                  "that to finish.")
    again = setup_support.InstallLock()
    again.acquire()  # released: free again
    again.release()


def test_an_install_in_another_process_of_this_copy_blocks_us_and_a_crash_never_leaves_it_stale(app_root):
    """Same installation, second process (a second launch of this copy). Separate copies are kept apart on the GPU by
    each engine's ``MachineGuard`` instead; see test_runtime_support's guard tests."""
    holder = hold_in_another_process(runtime_support.setup_lock_path())  # another process of this copy is installing
    try:
        with pytest.raises(setup_support.SetupError, match="already being installed or repaired") as refused:
            setup_support.InstallLock().acquire()
        assert str(refused.value) == ("Voices of this copy of the app are already being installed or repaired, or the "
                                      "app's own environment is being repaired. Wait for that to finish.")
        assert setup_support._PROCESS_LOCK.acquire(blocking=False), "a refused attempt must give back the in-process lock"
        setup_support._PROCESS_LOCK.release()
    finally:
        stop_holder(holder, runtime_support.setup_lock_path())
    assert lock_is_free(), "the operating system released the dead copy's lock"


def test_an_empty_or_garbage_lock_file_cannot_be_taken_over_by_a_second_process(app_root):
    """Codex finding: an empty file used to look stale, so a second process could steal a lock that was just taken."""
    runtime_support.setup_lock_path().parent.mkdir(parents=True, exist_ok=True)
    first = setup_support.InstallLock()
    first.acquire()
    runtime_support.setup_lock_path().write_bytes(b"")  # (the old design treated an empty file as stale)
    try:
        other = runtime_support.FileLock(runtime_support.setup_lock_path())
        assert other.acquire() is False, "the lock is held by the operating system, not by what the file says"
    finally:
        first.release()


def lock_is_free() -> bool:
    lock = setup_support.InstallLock()
    try:
        lock.acquire()
    except setup_support.SetupError:
        return False
    lock.release()
    return True


def lock_is_free_of_setup() -> bool:
    probe = runtime_support.FileLock(runtime_support.setup_lock_path())
    free = probe.acquire()
    probe.release()
    return free


# --------------------------------------------------------------------------- #
# The real command runner (contained)
# --------------------------------------------------------------------------- #
def test_the_command_runner_streams_lines_and_returns_the_exit_code(tmp_path):
    lines = []
    code = setup_support.run_command.__wrapped__(  # the conftest guard replaces the module attribute; use the real function
        [sys.executable, "-c", "print('one'); print('two'); import sys; sys.exit(3)"], env=dict(os.environ),
        cwd=tmp_path, on_line=lines.append) if hasattr(setup_support.run_command, "__wrapped__") else _real_run(
        [sys.executable, "-c", "print('one'); print('two'); import sys; sys.exit(3)"], tmp_path, lines.append)
    assert lines == ["one", "two"] and code == 3


def test_the_command_runner_stops_a_command_when_the_user_cancels(tmp_path):
    started = {"t": None}
    import time

    def cancel():
        if started["t"] is None:
            started["t"] = time.monotonic()
        return time.monotonic() - started["t"] > 0.5

    began = time.monotonic()
    with pytest.raises(setup_support.SetupCancelled):
        _real_run([sys.executable, "-c", "import time; time.sleep(60)"], tmp_path, lambda line: None, cancel)
    assert time.monotonic() - began < 20


def _real_run(cmd, cwd, on_line, cancel_check=None):
    """The real ``run_command`` (conftest swaps the module attribute for a guard, so it is rebuilt from its source)."""
    import types

    source = Path(setup_support.__file__).read_text(encoding="utf-8")
    start = source.index("def run_command(")
    end = len(source)  # run_command and its two helpers end the module
    namespace = dict(vars(setup_support))
    exec(compile(source[start:end], setup_support.__file__, "exec"), namespace)  # noqa: S102 - the module's own source
    return namespace["run_command"](cmd, env=dict(os.environ), cwd=cwd, on_line=on_line, cancel_check=cancel_check)


def test_the_guard_stops_any_test_from_running_the_real_installer_commands():
    with pytest.raises(AssertionError, match="real install command"):
        setup_support.run_command(["pip", "install", "torch"], env={}, cwd=Path("."), on_line=print)


def test_installer_commands_are_started_with_mandatory_containment(tmp_path, monkeypatch):
    seen = []
    real = process_containment.spawn
    monkeypatch.setattr(process_containment, "spawn", lambda cmd, **kwargs: seen.append(kwargs.get("require_job")) or real(cmd, **kwargs))
    _real_run([sys.executable, "-c", "print(1)"], tmp_path, lambda line: None)
    assert seen == [True]


def test_an_installer_command_that_cannot_be_contained_is_refused_with_a_message(tmp_path, monkeypatch):
    def refuse(cmd, **kwargs):
        raise process_containment.ContainmentUnavailable("the process could not be placed under the app's control")

    monkeypatch.setattr(process_containment, "spawn", refuse)
    with pytest.raises(setup_support.SetupError, match="would not let this app keep control of the install"):
        _real_run([sys.executable, "-c", "print(1)"], tmp_path, lambda line: None)
