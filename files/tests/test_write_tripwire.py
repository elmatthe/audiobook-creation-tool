"""The write tripwire and the Numba cache containment the routine test guard relies on.

Moved verbatim in v0.9.0 P01-A from ``test_p05b_isolation.py`` and ``test_verify_guarded.py`` when the guarded runner they
also tested (``guarded_pytest.py``) was retired: ``write_tripwire`` and ``cache_sandbox`` stay in use by ``conftest.py``.
The two calm-redirect cases are Qwen3 developer-harness checks and leave with Qwen3 (v0.9.0 P01-C).
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

import conftest
import write_tripwire as tripwire
from tts import qwen3_runtime as rt
from tts import runtime_support

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_a_numba_cache_disguised_as_python_bytecode_is_reported_and_refused(tmp_path):
    production = tmp_path / "production" / "librosa" / "__pycache__"
    production.mkdir(parents=True)
    for name in ("kernel.nbi", "kernel.nbc", "kernel.pyc", "new-directory"):
        start = len(tripwire.refusals)
        with tripwire.armed([production.parent]) as attempts, pytest.raises(PermissionError):
            if name == "new-directory":
                (production / name).mkdir(exist_ok=True)
            else:
                (production / name).write_bytes(b"native cache")
        assert len(attempts) == 1 and len(tripwire.refusals) == start + 1
        assert not tripwire.refusal_details[-1]["bytecode"]
        assert not (production / name).exists()


def test_existing_cache_directory_mkdir_refusal_cannot_be_swallowed_silently(tmp_path):
    with tripwire.armed([tmp_path]) as attempts:
        tmp_path.mkdir(exist_ok=True)  # pathlib swallows PermissionError when the directory exists
    assert attempts == [("os.mkdir", str(tmp_path))]


def test_removed_calm_redirect_is_refused_by_the_outer_guard(tmp_path):
    production, sandbox = tmp_path / "production", tmp_path / "sandbox"
    (production / "files").mkdir(parents=True)
    (sandbox / "files").mkdir(parents=True)
    with pytest.MonkeyPatch.context() as parent:
        parent.setattr(runtime_support, "repo_root", lambda: production)
        with tripwire.armed([production]) as attempts:
            with pytest.MonkeyPatch.context() as redirect:
                redirect.setattr(runtime_support, "repo_root", lambda: sandbox)
                assert Path(rt.worker_environment()["TEMP"]).is_relative_to(sandbox)
            with pytest.raises(PermissionError, match="write tripwire"):
                rt.worker_environment()
    assert attempts and not (production / "files/runtime-data").exists()


def test_calm_containment_survives_inner_undo_and_errors(tmp_path, monkeypatch):
    from test_qwen3_calm_harness import calm_runtime

    original = runtime_support.repo_root
    original_temp = os.environ.get("TEMP")
    fixture = calm_runtime.__wrapped__(tmp_path)
    root = next(fixture)
    try:
        monkeypatch.setenv("ACT_SYNTHETIC_FAULT", "1")
        monkeypatch.undo()
        with pytest.raises(RuntimeError), pytest.MonkeyPatch.context() as inner:
            inner.setenv("ACT_SYNTHETIC_FAULT", "2")
            raise RuntimeError("fault in contained operation")
        assert runtime_support.repo_root() == root
        assert Path(rt.worker_environment()["TEMP"]).is_relative_to(root)
        assert Path(os.environ["TEMP"]).is_relative_to(root)
    finally:
        fixture.close()
    assert runtime_support.repo_root is original and os.environ.get("TEMP") == original_temp


#: v0.8.2 Phase 5D: numba reached the base only with Chatterbox's librosa and left with it (it is in the Chatterbox
#: engine's environment, where no test process runs). Where it is absent nothing can JIT-compile into site-packages, and
#: the two controls below prove what still holds: the containment is in place before any import, and numba is not
#: importable. Where it is present they prove the containment itself, as before.
NUMBA_PRESENT = importlib.util.find_spec("numba") is not None


def _numba_containment_is_configured() -> None:
    assert os.environ["NUMBA_CACHE_DIR"] == str(conftest.NUMBA_TEST_CACHE)
    assert os.environ["NUMBA_CACHE_LOCATOR_CLASSES"] == "UserProvidedCacheLocator"
    assert "numba" not in sys.modules


def test_numba_compiles_and_writes_only_the_contained_cache(tmp_path):
    if not NUMBA_PRESENT:
        _numba_containment_is_configured()
        return
    import numba

    assert not numba.config.DISABLE_JIT
    assert Path(numba.config.CACHE_DIR) == conftest.NUMBA_TEST_CACHE
    assert numba.config.CACHE_LOCATOR_CLASSES == "UserProvidedCacheLocator"
    source = tmp_path / "compiled_probe.py"
    source.write_text("from numba import njit\n@njit(cache=True)\ndef square(x):\n    return x * x\n")
    spec = importlib.util.spec_from_file_location("compiled_probe", source)
    module = importlib.util.module_from_spec(spec)
    # Keep a regular module identity so Numba's compiled-cache deserialization works too.
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        assert module.square(7) == 49 and module.square.signatures
        assert Path(module.square._cache._impl.locator.get_cache_path()).is_relative_to(conftest.NUMBA_TEST_CACHE)
        assert list(conftest.NUMBA_TEST_CACHE.rglob("compiled_probe.square*.nbc"))
        assert list(conftest.NUMBA_TEST_CACHE.rglob("compiled_probe.square*.nbi"))
    assert not (tmp_path / "__pycache__").exists()


def test_numba_cache_failure_cannot_fall_back_to_the_installed_library(tmp_path, monkeypatch):
    if not NUMBA_PRESENT:
        _numba_containment_is_configured()
        with pytest.raises(ImportError):
            import numba  # noqa: F401
        return
    import numba

    source = tmp_path / "source.py"
    source.write_text("def kernel(x):\n    return x + 1\n")
    namespace = {}
    exec(compile(source.read_text(), str(source), "exec"), namespace)
    unavailable = tmp_path / "unavailable-cache"
    monkeypatch.setattr(numba.config, "CACHE_DIR", str(unavailable))
    with tripwire.armed([unavailable]) as attempts, pytest.raises(RuntimeError, match="no locator available"):
        numba.njit(cache=True)(namespace["kernel"])
    assert attempts and not unavailable.exists() and not (tmp_path / "__pycache__").exists()


_REFUSED_TEMPORARY = """\
import sys, tempfile
sys.path[:0] = [sys.argv[1]]
import write_tripwire
from pathlib import Path
protected = Path(sys.argv[2])
with write_tripwire.armed([protected]):
    try:
        getattr(tempfile, sys.argv[3])(dir=protected)
        print("created")
    except PermissionError:
        print("refused", len(write_tripwire.refusals))
"""
_REFUSED_SETTINGS = """\
import sys
sys.path[:0] = [sys.argv[1], sys.argv[3]]
import write_tripwire
from pathlib import Path
from shared import settings
protected = Path(sys.argv[2])
settings.use_path(protected / "settings.json")
with write_tripwire.armed([protected]):
    print("saved" if settings.set("key", "value") else "reported failure", len(write_tripwire.refusals) > 0)
"""


@pytest.mark.parametrize("call", ["mkstemp", "mkdtemp"])
def test_a_refused_temporary_name_ends_the_call_instead_of_being_retried(tmp_path, call):
    """On Windows tempfile takes a PermissionError from the OS call to mean a folder holds that name and tries the next one, up
    to TMP_MAX, which is 2**31 - 1. So a refusal at the OS call never returned: measured on HOME-PC, a refused mkstemp was still
    going after 300 s, and each attempt kept a stack, 2.8 GB in about 7 minutes. A regression that wrote a protected path through a
    temporary file stalled the whole group instead of failing the test that did it. The child is bounded, so this test cannot."""
    protected = tmp_path / "protected"
    protected.mkdir()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", _REFUSED_TEMPORARY, str(Path(__file__).parent), str(protected), call],
                          capture_output=True, text=True, timeout=45)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["refused", "1"]
    assert list(protected.iterdir()) == []


def test_a_refused_settings_write_comes_back_as_a_failed_save(tmp_path):
    """The application's own atomic writer goes through mkstemp, so this is the shape the hang took in practice."""
    protected = tmp_path / "protected"
    protected.mkdir()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", _REFUSED_SETTINGS, str(Path(__file__).parent), str(protected),
                           str(REPO_ROOT / "scripts")], capture_output=True, text=True, timeout=45)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["reported", "failure", "True"]
    assert list(protected.iterdir()) == []
