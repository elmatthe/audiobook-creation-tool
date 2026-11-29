"""v0.8.2 Phase 5A — the Qwen3 engine's uv project installs exactly the 89 artifacts v0.8.1 reviewed.

``scripts/tts/engines/qwen3/pyproject.toml`` and its ``uv.lock`` are what the production installer syncs: torch/torchaudio
2.10.0+cu128 only from the explicit CUDA 12.8 index, sox as ACT's own commit-pinned derivative wheel, everything else
from PyPI; Windows x64 only; nothing built from source. Until v0.8.2 Phase 6 they were held equal, by version, file and
SHA-256, to ``scripts/qwen3-requirements.txt`` and ``scripts/qwen3-artifacts.json`` (the reviewed v0.8.1 manifest);
those files were retired and the set they pinned is now held by ``test_dependency_locks.py`` (count and digest). What
stays here is what is particular to this engine. No dependency is upgraded here.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest

from shared import engine_env, uv_runner
from tts import qwen3_runtime as rt
from tts import qwen3_wheels
from tts.engines import registry

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "scripts" / "tts" / "engines" / "qwen3"
CU128 = "https://download.pytorch.org/whl/cu128"
PYPI = "https://pypi.org/simple"
WINDOWS_X64 = "sys_platform == 'win32' and platform_machine == 'AMD64'"
#: ACT's derivative sox wheel, as the reviewed v0.8.1 manifest recorded it (its upstream source archive would need a build).
SOX_WHEEL = ("sox-1.5.0-py3-none-any.whl", "d7f2d5a2390fa235b4195700e72d5bd9b507d88e4598cadcfd17aaccae2b8934", 40_164)
SOX_COMMIT = "b7e1b1aea9cd78c67c540b556a64392f22d0bfc1"


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pyproject() -> dict:
    return tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))


def _lock() -> dict:
    return tomllib.loads((PROJECT / "uv.lock").read_text(encoding="utf-8"))


def _locked() -> dict:
    """The locked packages by normalised name, without the project itself."""
    return {_norm(p["name"]): p for p in _lock()["package"] if p["source"] != {"virtual": "."}}


def _wheel(entry: dict) -> tuple[str, str]:
    return unquote(entry["url"].rsplit("/", 1)[1]), entry["hash"].removeprefix("sha256:")


def test_the_project_is_the_registry_s_and_installs_nothing_of_its_own():
    assert registry.definition("qwen3").project == "scripts/tts/engines/qwen3"
    assert engine_env.project_dir(REPO, "qwen3") == PROJECT
    data = _pyproject()
    assert data["project"]["name"] == "act-qwen3-engine" and data["project"]["requires-python"] == "==3.12.*"
    uv = data["tool"]["uv"]
    assert uv["package"] is False and uv["no-build"] is True  # a virtual project; no source build, ever
    assert uv["environments"] == [WINDOWS_X64]
    lock = _lock()
    assert lock["requires-python"] == "==3.12.*"  # uv writes the same marker in its own canonical order
    assert lock["supported-markers"] == ["platform_machine == 'AMD64' and sys_platform == 'win32'"]
    virtual = [(p["name"], p["version"]) for p in lock["package"] if p["source"] == {"virtual": "."}]
    assert virtual == [("act-qwen3-engine", "0.0.0")]


def test_every_locked_version_is_exactly_its_own_constraint():
    """Each of the 89 packages is pinned by an exact constraint (sox by its one URL), and the lock holds that version."""
    locked = _locked()
    assert len(locked) == 89
    constraints = {_norm(c["name"]): c for c in _lock()["manifest"]["constraints"]}
    assert set(constraints) == set(locked)
    for name, entry in locked.items():
        if name == "sox":
            assert "url" in constraints[name] and "specifier" not in constraints[name]
            continue
        assert constraints[name].get("specifier") == f"=={entry['version']}", name


def test_what_installs_on_windows_is_a_wheel_of_every_package_by_its_exact_hash():
    """``no-build`` forbids a source build; every package must therefore have a wheel Windows x64 installs."""
    from test_dependency_locks import installed

    found = installed("qwen3", "win32")
    assert len(found) == 89
    for name, (_version, filename, sha, _size, _source) in found.items():
        assert filename.endswith(".whl") and re.fullmatch(r"[0-9a-f]{64}", sha), f"{name} would be built from source"


def test_torch_and_torchaudio_come_only_from_the_explicit_cuda_12_8_index():
    data = _pyproject()
    indexes = data["tool"]["uv"]["index"]
    assert indexes == [{"name": "pytorch-cu128", "url": CU128, "explicit": True}]
    assert data["tool"]["uv"]["sources"]["torch"] == {"index": "pytorch-cu128"}
    assert data["tool"]["uv"]["sources"]["torchaudio"] == {"index": "pytorch-cu128"}
    locked = _locked()
    for name in ("torch", "torchaudio"):
        assert locked[name]["version"] == "2.10.0+cu128" and locked[name]["source"] == {"registry": CU128}
        assert [_wheel(w)[0] for w in locked[name]["wheels"]] == [f"{name}-2.10.0+cu128-cp312-cp312-win_amd64.whl"]
    others = {n: e["source"] for n, e in locked.items() if n not in ("torch", "torchaudio", "sox")}
    assert set(map(str, others.values())) == {str({"registry": PYPI})}  # no other index, no fallback


def test_sox_is_act_s_commit_pinned_derivative_wheel():
    sox = _locked()["sox"]
    url = sox["source"]["url"]
    assert sox["version"] == "1.5.0" and "sdist" not in sox
    assert [_wheel(w) for w in sox["wheels"]] == [SOX_WHEEL[:2]]
    assert url == (f"https://raw.githubusercontent.com/elmatthe/audiobook-creation-tool/{SOX_COMMIT}/supply/python/sox/"
                   f"1.5.0/sha256-{SOX_WHEEL[1]}/{SOX_WHEEL[0]}")  # one commit, never a branch
    assert _pyproject()["tool"]["uv"]["sources"]["sox"] == {"url": url}
    assert qwen3_wheels.UNSIZED_BYTES[SOX_WHEEL[0]] == SOX_WHEEL[2], "its size is the reviewed one"


def test_the_download_size_shown_before_an_install_is_every_locked_wheel():
    """No Qwen3 package cache is kept, so an install downloads every locked artifact; the lock states every size but
    torch's, torchaudio's (the PyTorch index publishes none) and sox's (ACT's own), which qwen3_wheels names."""
    assert qwen3_wheels.total_bytes() == 3_074_017_943  # the reviewed v0.8.1 manifest's total, unchanged
    installs = engine_env.locked_artifacts(REPO, "qwen3", "win32")
    assert {a.filename for a in installs.values() if a.size is None} == set(qwen3_wheels.UNSIZED_BYTES)
    assert qwen3_wheels.total_bytes() == sum(a.size or qwen3_wheels.UNSIZED_BYTES[a.filename] for a in installs.values())


def test_an_earlier_engine_is_still_judged_by_the_v0_8_1_pins_identity():
    """Phase 6 retired qwen3-requirements.txt; an earlier version's engine records its hash, so that value is kept."""
    assert rt.requirements_sha256() == rt.V081_REQUIREMENTS_SHA256
    assert re.fullmatch(r"[0-9a-f]{64}", rt.V081_REQUIREMENTS_SHA256)
    assert not (REPO / "scripts" / "qwen3-requirements.txt").exists()


def test_the_lock_identity_a_receipt_binds_to_ignores_line_endings(tmp_path):
    for name in ("pyproject.toml", "uv.lock"):
        data = (PROJECT / name).read_bytes().replace(b"\r\n", b"\n")
        (tmp_path / name).write_bytes(data.replace(b"\n", b"\r\n"))
    assert uv_runner.lock_identity(REPO, project=tmp_path) == engine_env.lock_identity(REPO, "qwen3")
    assert engine_env.lock_identity(REPO, "qwen3")["uv"] == uv_runner.UV_VERSION


@pytest.mark.parametrize("profile_word", ["--no-dev", "--locked", "--no-cache", "--compile-bytecode"])
def test_the_production_sync_is_locked_cacheless_and_compiled(profile_word):
    command = engine_env.sync_command(REPO, "qwen3", platform="win32")  # Qwen3 is installed on Windows only
    assert profile_word in command
    assert "--link-mode" in command and command[command.index("--link-mode") + 1] == "copy"  # never a hardlink
    assert "--offline" not in command and "--upgrade" not in command and "--refresh" not in command
