"""v0.7.0, moved in v0.8.2 Phase 5C: Kokoro's English pronunciation model comes back offline, from the verified wheel
kept locally, whenever the Kokoro environment is (re)built.

The model is a package inside an environment, so a rebuilt environment lost it while every other Kokoro file under
files/ survived, and Kokoro then asked to download it again (found on HOME-PC 2026-10-30 by a real repair of an
extracted copy). The consented install keeps its verified wheel under files/runtime-data/models/spacy. Until Phase 5C
bootstrap restored it into the app's .venv after each reconcile; since then the model lives in the Kokoro engine's own
environment (.venv-engines/kokoro, outside its uv lock), and ``act.runtime.env.kokoro_env`` installs it there after every sync:
uv, offline, no index, no dependencies, hash enforced, nothing downloaded. Nothing here runs uv or touches a real
installation: the runner and the installed versions are fakes.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, base_env
from act.runtime.env import kokoro_env, uv as uv_runner
from act.runtime.assets import spacy_store
from act.runtime.setup import model_assets as assets
import source_probe  # noqa: E402

WHEEL = b"synthetic en_core_web_sm wheel " * 64
ENGLISH = spacy_store.SPACY_ENGLISH


@pytest.fixture
def kept(tmp_path, monkeypatch):
    for module in (assets, spacy_store):  # the shared pins, and model_assets' copies of them
        monkeypatch.setattr(module, "SPACY_WHEEL_SIZE", len(WHEEL))
        monkeypatch.setattr(module, "SPACY_WHEEL_SHA256", hashlib.sha256(WHEEL).hexdigest())
    store = spacy_store.store_dir(tmp_path)
    store.mkdir(parents=True)
    (store / spacy_store.SPACY_WHEEL_NAME).write_bytes(WHEEL)
    project = kokoro_env.project_dir(tmp_path)  # uv installs only into an environment of a real project
    project.mkdir(parents=True)
    for name in ("pyproject.toml", "uv.lock"):
        (project / name).write_text("# stand-in\n", encoding="utf-8")
    kokoro_env.python(tmp_path).parent.mkdir(parents=True)
    return store / spacy_store.SPACY_WHEEL_NAME


class Uv:
    """uv, faked: records each command and the requirement it was given, then reports the model installed."""

    def __init__(self) -> None:
        self.versions: dict = {"spacy": "3.8.16", ENGLISH: None}
        self.code = 0
        self.calls: list = []
        self.requirements: list[str] = []

    def __call__(self, command, offline):
        command = [str(part) for part in command]
        self.calls.append((command, offline))
        self.requirements.append(Path(command[command.index("-r") + 1]).read_text(encoding="utf-8"))
        if self.code:
            return self.code, ["error: the wheel is invalid"]
        self.versions[ENGLISH] = spacy_store.SPACY_ENGLISH_VERSION
        return 0, []


@pytest.fixture
def uv(monkeypatch):
    fake = Uv()
    monkeypatch.setattr(kokoro_env, "package_version", lambda root, name: fake.versions.get(name))
    return fake


def test_a_missing_model_is_installed_offline_into_the_kokoro_environment_from_the_kept_wheel(kept, uv, tmp_path):
    log: list[str] = []
    assert kokoro_env.install_kept_spacy_model(tmp_path, uv, log.append) is True
    ((cmd, offline),) = uv.calls
    assert offline is True
    assert cmd[:3] == [str(uv_runner.uv_exe(tmp_path)), "pip", "install"]
    assert cmd[cmd.index("--python") + 1] == str(kokoro_env.python(tmp_path)), "never the app's own .venv"
    for flag in ("--offline", "--no-index", "--no-deps", "--require-hashes"):
        assert flag in cmd
    (requirement,) = uv.requirements
    assert requirement == spacy_store.requirement_line(kept)
    assert not (spacy_store.store_dir(tmp_path) / "kokoro-requirement.txt").exists(), "nothing left behind"
    assert any("nothing is" in line and "downloaded" in line for line in log)


@pytest.mark.parametrize("versions, expected", [
    ({"spacy": "3.8.16", ENGLISH: "3.8.0"}, True),    # already there
    ({"spacy": "3.8.16", ENGLISH: "3.7.1"}, False),   # another model version is never replaced automatically
    ({"spacy": "3.9.1", ENGLISH: None}, False),       # spaCy outside the approved range
    ({"spacy": None, ENGLISH: None}, False),          # no spaCy at all
])
def test_nothing_is_installed_unless_the_model_is_absent_and_spacy_is_compatible(kept, uv, tmp_path, versions,
                                                                                 expected):
    uv.versions = dict(versions)
    assert kokoro_env.install_kept_spacy_model(tmp_path, uv, lambda line: None) is expected
    assert uv.calls == []


@pytest.mark.parametrize("damage", ["absent", "size", "content"])
def test_without_an_exact_kept_wheel_nothing_runs_at_all(kept, uv, tmp_path, damage):
    if damage == "absent":
        kept.unlink()
    elif damage == "size":
        kept.write_bytes(WHEEL + b"x")
    else:
        kept.write_bytes(WHEEL[:-1] + b"!")
    assert kokoro_env.install_kept_spacy_model(tmp_path, uv, lambda line: None) is None  # the voice setup offers it
    assert uv.calls == []


def test_a_failed_install_is_reported_as_not_installed_and_leaves_nothing_behind(kept, uv, tmp_path):
    uv.code = 1
    assert kokoro_env.install_kept_spacy_model(tmp_path, uv, lambda line: None) is False
    assert not (spacy_store.store_dir(tmp_path) / "kokoro-requirement.txt").exists()


def test_an_environment_outside_the_copy_is_refused_before_anything_runs(kept, uv, tmp_path, monkeypatch):
    monkeypatch.setattr(kokoro_env, "python", lambda root: tmp_path / "elsewhere" / "Scripts" / "python.exe")
    assert kokoro_env.install_kept_spacy_model(tmp_path, uv, lambda line: None) is False
    assert uv.calls == []


@pytest.mark.parametrize("validated", [True, False])
def test_the_base_reconcile_no_longer_touches_the_english_model(monkeypatch, tmp_path, validated):
    """Phase 5C: the app's .venv holds no spaCy; its reconcile stamps and proves only its own packages."""
    calls = []
    monkeypatch.setattr(common, "VENV_DIR", tmp_path / ".venv")  # the receipt is withdrawn first: never the real one
    monkeypatch.setattr(base_env, "install_requirements", lambda log: True)
    monkeypatch.setattr(base_env, "validate_installed_packages", lambda log: validated)
    monkeypatch.setattr(base_env, "record_requirements_state", lambda **kw: calls.append("stamp"))
    monkeypatch.setattr(base_env, "record_import_proof", lambda: calls.append("proof"))
    ok, _reason = base_env.reconcile_requirements(type("Log", (), {"line": lambda self, text: None})())
    assert ok is validated
    assert calls == (["stamp", "proof"] if validated else [])
    assert not source_probe.bootstrap_defines("restore_kept_spacy_model")
