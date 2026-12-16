"""v0.6.1 Plan 4 Phase 13A.2 — the eSpeak data-path seam.

Kokoro's English G2P dies on this Mac before any Python handler can run: eSpeak NG
copies the data path it is given into a fixed 160-byte buffer as
``"<path>/espeak-ng-data"``, and the project's own install path is longer than
that. The truncated path does not exist, so the library falls back to the path
compiled into the wheel on its *build machine*, fails to open ``phontab`` and
calls ``exit()``. Measured: the bundled directory is 162 characters here, and the
boundary is exactly where the arithmetic says — a 144-character root works, 145
does not.

Everything below is deterministic. No model is downloaded, no network is used,
no native library is initialised, and the fixtures are ordinary temporary
directories: the seam is a path calculation plus one link, and that is what is
proved.
"""

from __future__ import annotations

import ast
import inspect
import os
import shutil
import sys
from pathlib import Path

import pytest

from act.runtime.assets import espeak_data


@pytest.fixture(autouse=True)
def _forget_process_answer():
    espeak_data.reset_cache()
    yield
    espeak_data.reset_cache()


class FakeLoader:
    """Stands in for ``espeakng_loader`` — the seam must ask, never assume."""

    def __init__(self, data_path, *, raises: bool = False):
        self._data_path = str(data_path)
        self._raises = raises

    def get_data_path(self):
        if self._raises:
            raise RuntimeError("data path not exists")
        return self._data_path


def make_data_dir(root: Path) -> Path:
    """A directory shaped like the wheel's: named espeak-ng-data, holding phontab."""
    data = root / espeak_data.DATA_DIR_NAME
    data.mkdir(parents=True, exist_ok=True)
    (data / "phontab").write_bytes(b"\x00")
    return data


def deep_dir(tmp_path: Path, length: int) -> Path:
    """A real directory whose absolute path is at least *length* characters."""
    current = tmp_path
    while len(str(current)) < length:
        current = current / ("d" * 24)
    current.mkdir(parents=True, exist_ok=True)
    return current


# --------------------------------------------------------------------------- #
# The measured rule: eSpeak NG's fixed path_home buffer
# --------------------------------------------------------------------------- #


def test_the_limit_is_the_libraries_own_buffer_size():
    assert espeak_data.PATH_HOME_LIMIT == 160
    assert espeak_data.DATA_DIR_NAME == "espeak-ng-data"


def test_the_boundary_sits_where_the_arithmetic_says(tmp_path):
    """144 characters of root fit; 145 do not. Measured against the real library."""
    budget = espeak_data.PATH_HOME_LIMIT - len(os.sep) - len(espeak_data.DATA_DIR_NAME)
    fitting = "r" * (budget - 1)
    assert espeak_data.root_fits(fitting)
    assert not espeak_data.root_fits("r" * budget)


# --------------------------------------------------------------------------- #
# Discovery — dynamic, and truthful when the capability is genuinely absent
# --------------------------------------------------------------------------- #


def test_the_bundled_directory_is_discovered_from_the_installed_package(tmp_path):
    data = make_data_dir(tmp_path / "pkg")
    assert espeak_data.bundled_data_dir(FakeLoader(data)) == data


def test_a_loader_without_usable_data_answers_none(tmp_path):
    """No phontab means no capability — and the seam says so instead of guessing."""
    empty = tmp_path / "pkg" / espeak_data.DATA_DIR_NAME
    empty.mkdir(parents=True)
    assert espeak_data.bundled_data_dir(FakeLoader(empty)) is None
    assert espeak_data.bundled_data_dir(FakeLoader(empty, raises=True)) is None


def test_no_espeak_installed_changes_nothing_and_raises_nothing(monkeypatch):
    """A venv without the optional wheel behaves exactly as it does today."""
    monkeypatch.setattr(espeak_data, "bundled_data_dir", lambda *a, **k: None)
    environ: dict = {}
    assert espeak_data.configure(environ=environ) is None
    assert environ == {}


def test_no_user_or_machine_path_is_hardcoded():
    """Every path is computed; the only absolute paths in the file are prose."""
    source = Path(inspect.getfile(espeak_data)).read_text(encoding="utf-8")
    module = ast.parse(source)
    docstring_nodes = set()
    for node in ast.walk(module):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                docstring_nodes.add(id(first.value))
    for node in ast.walk(module):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in docstring_nodes:
                continue
            assert not node.value.startswith(("/Users", "/home", "/var", "C:\\")), node.value
            assert "espeakng-loader" not in node.value


# --------------------------------------------------------------------------- #
# The no-op case: an installation whose paths already fit
# --------------------------------------------------------------------------- #


def test_an_installation_that_already_fits_is_left_completely_alone(tmp_path, monkeypatch):
    """This is every machine Kokoro works on today, Windows included.

    No link, no environment variable, no override of what misaki configured —
    the seam exists for the overflow case and must be invisible otherwise.
    """
    # Keep the spelling passed to eSpeak short even in a deeply nested checkout;
    # all actual filesystem work still lives inside pytest's temporary directory.
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(Path("short"))
    assert espeak_data.root_fits(data) and espeak_data.root_fits(data.parent)
    environ: dict = {}
    assert espeak_data.configure(data_dir=data, environ=environ) is None
    assert environ == {}
    assert not (tmp_path / "short" / "linked").exists()


# --------------------------------------------------------------------------- #
# The overflow case: a short root, linked, never copied
# --------------------------------------------------------------------------- #


def test_a_path_too_long_is_relinked_under_a_root_that_fits(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(deep_dir(tmp_path / "deep", 150))
    assert not espeak_data.root_fits(data)
    short = Path("s")
    environ: dict = {}

    root = espeak_data.configure(data_dir=data, candidates=[short], environ=environ)

    assert root == str(short)
    assert espeak_data.root_fits(root)
    link = short / espeak_data.DATA_DIR_NAME
    assert (link / "phontab").exists(), "eSpeak must reach the real tables"
    assert environ["ESPEAK_DATA_PATH"] == str(short)


def test_the_bundled_data_is_linked_and_never_copied(tmp_path, monkeypatch):
    """The wheel stays the one source of the data; the seam adds a pointer."""
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(deep_dir(tmp_path / "deep", 150))
    short = Path("s")
    espeak_data.configure(data_dir=data, candidates=[short], environ={})
    link = short / espeak_data.DATA_DIR_NAME
    if sys.platform == "win32":          # a junction reports as a directory
        assert (link / "phontab").exists()
    else:
        assert link.is_symlink()
        assert Path(os.readlink(link)) == data


def test_configuring_twice_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(deep_dir(tmp_path / "deep", 150))
    short = Path("s")
    environ: dict = {}
    first = espeak_data.configure(data_dir=data, candidates=[short], environ=environ)
    before = sorted(p.name for p in short.iterdir())
    second = espeak_data.configure(data_dir=data, candidates=[short], environ=environ)
    assert first == second
    assert sorted(p.name for p in short.iterdir()) == before == [espeak_data.DATA_DIR_NAME]


@pytest.mark.parametrize("platform, fits", [("win32", False), ("darwin", True)])
def test_a_windows_path_espeak_cannot_open_by_name_does_not_fit(monkeypatch, platform, fits):
    """v0.8.2 Phase 6: eSpeak NG gets the path UTF-8 encoded and opens it with ANSI calls on Windows."""
    monkeypatch.setattr(sys, "platform", platform)
    assert espeak_data.root_fits("Ä b") is fits
    assert espeak_data.root_fits("a b") is True


def test_the_buffer_is_counted_in_the_bytes_espeak_is_given(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    budget = espeak_data.PATH_HOME_LIMIT - len(os.sep) - len(espeak_data.DATA_DIR_NAME)
    two_bytes_each = budget // 2 + 1  # few enough characters to fit, too many bytes
    assert espeak_data.root_fits("r" * two_bytes_each)
    assert not espeak_data.root_fits("Ä" * two_bytes_each)
    assert espeak_data.root_fits("Ä" * ((budget - 1) // 2))


def test_a_windows_installation_under_a_non_ascii_folder_is_relinked_under_one_espeak_can_open(
        tmp_path, monkeypatch):
    """The rehearsal's case: a short path whose folder name is not ASCII uses the existing short-root link."""
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(tmp_path / "Ä b" / "pkg")
    monkeypatch.setattr(sys, "platform", "win32")
    environ: dict = {}
    root = espeak_data.configure(data_dir=data, candidates=[Path("Ä"), Path("s")], environ=environ)
    assert root == "s" and environ["ESPEAK_DATA_PATH"] == "s"
    assert (Path("s") / espeak_data.DATA_DIR_NAME / "phontab").exists()
    assert not (Path("Ä") / espeak_data.DATA_DIR_NAME).exists()


def test_a_link_left_by_a_moved_or_deleted_installation_is_replaced_and_its_target_never_touched(tmp_path):
    """v0.8.2 Phase 6: a junction to a folder that is gone must not block the link for good (relocation, uninstall)."""
    ours = make_data_dir(tmp_path / "ours")
    other = make_data_dir(tmp_path / "other")
    gone = make_data_dir(tmp_path / "gone")
    link = tmp_path / "s" / espeak_data.DATA_DIR_NAME

    assert espeak_data._link_to(other, link) and espeak_data._leads_to(link, other)
    assert espeak_data._link_to(ours, link) and espeak_data._leads_to(link, ours)
    assert (other / "phontab").exists(), "replacing a link never touches what it pointed at"

    assert espeak_data._link_to(gone, link)
    shutil.rmtree(gone)
    assert not link.exists() and (link.is_symlink() or link.is_junction()), "a dangling link"
    assert espeak_data._link_to(ours, link) and (link / "phontab").exists()
    assert espeak_data._link_to(ours, link), "a link that already leads there is kept"


def test_a_real_folder_in_the_links_place_is_never_touched(tmp_path):
    ours = make_data_dir(tmp_path / "ours")
    real = tmp_path / "s" / espeak_data.DATA_DIR_NAME
    real.mkdir(parents=True)
    (real / "keep.txt").write_text("x")
    assert espeak_data._link_to(ours, real) is False
    assert (real / "keep.txt").exists() and not (real.is_symlink() or real.is_junction())


def test_a_candidate_that_is_itself_too_long_is_skipped_for_one_that_fits(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = make_data_dir(deep_dir(tmp_path / "deep", 150))
    too_long = deep_dir(tmp_path / "also-deep", 150)
    short = Path("s")
    root = espeak_data.configure(data_dir=data, candidates=[too_long, short],
                                 environ={})
    assert root == str(short)
    assert not (too_long / espeak_data.DATA_DIR_NAME).exists()


def test_when_no_candidate_can_be_used_the_failure_stays_truthful(tmp_path):
    """No silent success, no exception: the caller is told nothing was done."""
    data = make_data_dir(deep_dir(tmp_path / "deep", 150))
    only = deep_dir(tmp_path / "still-deep", 150)
    environ: dict = {}
    assert espeak_data.configure(data_dir=data, candidates=[only],
                                 environ=environ) is None
    assert environ == {}


def test_the_link_step_is_explicit_about_the_platform(tmp_path, monkeypatch):
    """A symlink first; the Windows junction fallback is a named branch, not luck."""
    data = make_data_dir(tmp_path / "pkg")

    def refuse(*_args, **_kwargs):
        raise OSError("symlinks are not permitted here")

    monkeypatch.setattr(os, "symlink", refuse)
    monkeypatch.setattr(sys, "platform", "linux")
    assert espeak_data._link_to(data, tmp_path / "s" / espeak_data.DATA_DIR_NAME) is False

    source = inspect.getsource(espeak_data._link_to)
    assert 'sys.platform == "win32"' in source
    assert "CreateJunction" in source


def test_the_default_candidates_live_in_ignored_runtime_data():
    from act.core import paths

    first = espeak_data.candidate_roots()[0]
    assert first.parent == paths.RESOURCES_DIR, "project scratch, already git-ignored"
    assert len(espeak_data.candidate_roots()) > 1, "a fallback for a deep checkout"


def _installation(tmp_path: Path, name: str) -> tuple[Path, Path]:
    """A copy of the app so deep that its own runtime data cannot hold the link: (its runtime data, its eSpeak data)."""
    root = deep_dir(tmp_path / name, 150)
    data = make_data_dir(root / "env")
    (data / "phontab").write_text(name)
    return root / "files" / "runtime-data", data


def test_two_installations_on_the_temporary_fallback_never_redirect_each_others_link(tmp_path, monkeypatch):
    """Planning review finding B (v0.8.2 Phase 6 macOS acceptance): one shared temporary name let a second copy of
    the app re-point the first copy's link at its own data, and leave it dangling once that copy was moved or removed."""
    from act.core import paths

    monkeypatch.chdir(tmp_path)  # a short temporary folder, as a real one is
    temp = Path("t")
    temp.mkdir()
    monkeypatch.setattr(espeak_data.tempfile, "tempdir", str(temp))
    roots = {}
    for name in ("first", "second"):
        resources, data = _installation(tmp_path, name)
        monkeypatch.setattr(paths, "RESOURCES_DIR", resources)
        espeak_data.reset_cache()
        roots[name] = (espeak_data.configure(data_dir=data, environ={}), data)
    (first_root, first_data), (second_root, second_data) = roots["first"], roots["second"]
    assert first_root and second_root and first_root != second_root
    assert Path(first_root).parent == temp and Path(second_root).parent == temp
    assert espeak_data._leads_to(Path(first_root) / espeak_data.DATA_DIR_NAME, first_data)
    assert (Path(first_root) / espeak_data.DATA_DIR_NAME / "phontab").read_text() == "first"
    assert (Path(second_root) / espeak_data.DATA_DIR_NAME / "phontab").read_text() == "second"


def test_the_temporary_fallback_name_is_short_ascii_and_stable_for_one_installation(tmp_path, monkeypatch):
    from act.core import paths

    monkeypatch.setattr(paths, "RESOURCES_DIR", tmp_path / "Ä b" / "files" / "runtime-data")
    name = espeak_data.candidate_roots()[1].name
    assert name == espeak_data.candidate_roots()[1].name, "the same installation always gets the same name"
    assert name.startswith(espeak_data.TEMP_ROOT_NAME + "-") and name.isascii() and len(name) <= 24
    monkeypatch.setattr(paths, "RESOURCES_DIR", tmp_path / "Ä c" / "files" / "runtime-data")
    assert espeak_data.candidate_roots()[1].name != name, "another installation, another name"


def test_a_stale_link_of_the_same_installation_is_replaced_and_its_target_never_touched(tmp_path, monkeypatch):
    """The installation's Kokoro environment was rebuilt elsewhere inside it: its own fallback link is made current."""
    from act.core import paths

    monkeypatch.chdir(tmp_path)  # a short temporary folder, as a real one is
    temp = Path("t")
    temp.mkdir()
    monkeypatch.setattr(espeak_data.tempfile, "tempdir", str(temp))
    resources, data = _installation(tmp_path, "copy")
    monkeypatch.setattr(paths, "RESOURCES_DIR", resources)
    old = make_data_dir(tmp_path / "old-env")
    link = espeak_data.candidate_roots()[1] / espeak_data.DATA_DIR_NAME
    assert espeak_data._link_to(old, link)
    root = espeak_data.configure(data_dir=data, environ={})
    assert root == str(link.parent) and espeak_data._leads_to(link, data)
    assert (old / "phontab").exists(), "replacing a link never touches what it pointed at"


# --------------------------------------------------------------------------- #
# One contract, applied in the same place by runtime and by setup
# --------------------------------------------------------------------------- #


def test_the_runtime_configures_after_importing_kokoro_and_before_the_pipeline():
    """Ordering is the whole point: misaki sets the long path at import time, and
    building the pipeline is what first opens it in native code."""
    from act.features.tts.engines import kokoro as kokoro_synth

    events: list[str] = []

    class FakeKPipeline:
        # v0.7.0 P05B Stage 2: built with the verified local model (repo_id=, model=), never one it downloads.
        def __init__(self, lang_code, repo_id=None, model=None):
            events.append(f"pipeline:{lang_code}")
            self.voices = {}

        def load_single_voice(self, voice):
            return voice

    fake_module = type(sys)("kokoro")
    fake_module.KPipeline = FakeKPipeline
    sys.modules["kokoro"] = fake_module
    original = espeak_data.configure
    original_model = kokoro_synth._local_model
    try:
        espeak_data.configure = lambda *a, **k: events.append("configure")
        kokoro_synth._local_model = lambda: events.append("local model") or "model"
        kokoro_synth._instantiate_pipeline("a")
    finally:
        espeak_data.configure = original
        kokoro_synth._local_model = original_model
        sys.modules.pop("kokoro", None)

    assert events == ["local model", "configure", "pipeline:a"]


def _sys_path_insert_argument(source: str) -> str:
    """The path the preamble's ``sys.path.insert`` really inserts, read as code.

    The preamble is *generated Python*, so the directory is embedded with ``!r`` and
    its separators arrive escaped on Windows. Parsing the generated source and
    evaluating the literal proves what the subprocess will actually receive, instead
    of asserting one platform's spelling of that escaping.
    """
    calls = [
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == "insert"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "path"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id == "sys"
    ]
    assert len(calls) == 1, "the preamble owns exactly one sys.path.insert"
    assert len(calls[0].args) == 2, "sys.path.insert(position, entry)"
    position, inserted = (ast.literal_eval(argument) for argument in calls[0].args)
    assert position == 0, "the checkout's own source directory must come first"
    assert isinstance(inserted, str), "the inserted entry must be a plain literal path"
    return inserted


def test_setup_and_runtime_share_one_espeak_contract():
    """Not two hacks: the bootstrap subprocesses call the same function."""
    from act.runtime.bootstrap import common, optional_engines

    preamble = optional_engines.KOKORO_SUBPROCESS_PREAMBLE
    assert "from act.runtime.assets import espeak_data" in preamble
    assert _sys_path_insert_argument(preamble) == str(common.SOURCE_ROOT), (
        "the subprocess must put this checkout's own source directory on sys.path")

