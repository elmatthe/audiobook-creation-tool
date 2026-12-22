"""v0.8.2 Phase 6 -- the uv locks are the one source of every environment's packages.

Until Phase 6 each lock was held equal, by name, version, file and SHA-256, to a frozen v0.8.1 package list kept beside
it (``scripts/requirements.txt`` and its two hash locks for the base, Kokoro and Chatterbox; ``qwen3-requirements.txt``
and ``qwen3-artifacts.json``; ``tts/omnivoice_packages.json``). Those lists were retired once every environment was
installed from its lock; the parity they proved is in the history (the parity tests at ``fdd0790``). What stays here:

* **The qualified sets.** What each lock installs on each platform -- walked here independently of the application, with
  ``packaging``'s own marker evaluation and wheel-tag order, the way an installer reads a lock -- is pinned by count and
  by a digest of every (name, version, file, SHA-256). Those are the v0.8.1 sets. A re-lock that moved anything fails
  here before it could reach an installer; a deliberate dependency update (the developer workflow in
  ``md-instructions/Briefing.md``) measures and records the new set in the same reviewed change.
* **The application's own reader.** ``act.runtime.env.engine_env.locked_artifacts`` (standard library only: the judgement of an
  earlier engine and the download figures run before any package exists) must read every engine lock exactly as the
  independent walk does, and must refuse what it does not understand.
* **No off-switch for the gate's lock check** (``deps.uv_lock_check`` retired in Phase 6).

v0.9.0 P01-C: the Qwen3 engine project and its lock were removed with the engine, so its qualified set and download
figure are gone from here; P01-D did the same for Chatterbox Turbo's (its Windows set, 113 packages). Nothing was
re-locked: the remaining sets -- the base, Kokoro and OmniVoice -- are pinned unchanged.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest
from packaging import tags
from packaging.markers import Marker
from packaging.utils import parse_wheel_filename

from act.runtime.env import engine_env
from act.runtime import engines as registry

REPO = Path(__file__).resolve().parents[2]
PLATFORMS = {
    "win32": {"markers": {"sys_platform": "win32", "platform_machine": "AMD64", "platform_system": "Windows",
                          "os_name": "nt"}, "tags": ["win_amd64"]},
    "darwin": {"markers": {"sys_platform": "darwin", "platform_machine": "arm64", "platform_system": "Darwin",
                           "os_name": "posix"}, "tags": list(tags.mac_platforms(version=(15, 0), arch="arm64"))},
}
#: (count, SHA-256 of the sorted (name, version, file, sha256) rows) of what each lock installs, per platform. The base
#: is the root project with its dev group (pytest) left out, as a user profile installs it.
QUALIFIED_SETS = {
    ("base", "win32"): (29, "38a091fa554275f483f01453ef25dfed7915a0f841b6844ed512952442f20242"),
    ("base", "darwin"): (28, "2589033d02e5daa43ea614218ed87b20787b6705ceab2df8e27a2f887d7a8d26"),
    ("kokoro", "win32"): (99, "a1f5969f88bb24bea677e3cfec5df5d753d4f78494ed922b47e81cd2f5681ccb"),
    ("kokoro", "darwin"): (97, "4c0f786f9951abd28c3186b4c14271cea90562b10f7fe52a2faff9bf89eee469"),
    ("omnivoice", "win32"): (88, "417d4e5835c2d953002a0b2ff1a8b7cc06624f281d98052f82ffb99610a75a18"),
    ("omnivoice", "darwin"): (86, "7bf7a3033a7f0c128c4b3c01305a25464a8da723e38d79d5430273fc4d8c2088"),
}


@pytest.mark.parametrize("platform", sorted(PLATFORMS))
def test_the_user_profile_installs_no_developer_tool_and_the_dev_group_adds_exactly_ruff_and_pytest(platform):
    """v0.9.0 P07-B: the walk above leaves the ``dev`` group out, as a user profile installs it, so neither developer tool is in
    the qualified base set on either platform (the sets above are unchanged by Ruff). The group itself holds both, each with a
    wheel for this platform: that is what the developer profile's ``--group dev`` adds."""
    base = installed("base", platform)
    assert not {"pytest", "ruff"} & set(base), sorted(set(base) & {"pytest", "ruff"})
    lock = tomllib.loads((project_dir("base") / "uv.lock").read_text(encoding="utf-8"))
    root = next(package for package in lock["package"] if package.get("source") == {"virtual": "."})
    assert {item["name"] for item in root["dev-dependencies"]["dev"]} == {"pytest", "ruff"}
    wanted = {"win32": "win_amd64", "darwin": "arm64"}[platform]
    for name in ("pytest", "ruff"):
        package = next(item for item in lock["package"] if item["name"] == name)
        assert any(wanted in unquote(wheel["url"].rsplit("/", 1)[1]) or wheel["url"].endswith("py3-none-any.whl")
                   for wheel in package["wheels"]), (name, platform)


def test_the_qualified_sets_are_exactly_the_remaining_projects_on_their_platforms():
    """v0.9.0 P01-D: every uv project the app installs from is pinned above on every platform it supports -- the base on
    both, each engine on its registry platforms -- and no removed engine's set is left (Chatterbox Turbo's went)."""
    expected = {("base", platform) for platform in PLATFORMS} | {
        (d.key, platform) for d in registry.DEFINITIONS if d.placement == registry.PLACEMENT_ENGINE
        for platform in registry.PLATFORMS}
    assert set(QUALIFIED_SETS) == expected
    assert {key for key, _platform in QUALIFIED_SETS} == {"base", "kokoro", "omnivoice"}


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def project_dir(key: str) -> Path:
    return REPO / "env" if key == "base" else REPO.joinpath(*registry.definition(key).project.split("/"))


def installed(key: str, platform: str) -> dict:
    """What *key*'s lock installs on *platform*, read independently of the app: ``{name: (version, file, sha256, size,
    source)}``. The dependency graph from the project (its ``dev`` group left out) under ``packaging``'s marker
    evaluation, extras followed, and per package the best wheel by the standard tag order of CPython 3.12 (the source
    archive when no wheel fits)."""
    lock = tomllib.loads((project_dir(key) / "uv.lock").read_text(encoding="utf-8"))
    env = {"python_version": "3.12", "python_full_version": "3.12.15", "implementation_name": "cpython",
           "platform_python_implementation": "CPython", "platform_release": "", "platform_version": "", "extra": "",
           **PLATFORMS[platform]["markers"]}
    by_name: dict = {}
    for package in lock["package"]:
        by_name.setdefault(norm(package["name"]), []).append(package)

    def resolve(dep: dict) -> dict:
        found = [p for p in by_name[norm(dep["name"])]
                 if ("version" not in dep or p["version"] == dep["version"])
                 and ("source" not in dep or p["source"] == dep["source"])]
        if len(found) > 1:
            found = [p for p in found if any(Marker(m).evaluate(env) for m in p.get("resolution-markers", []))]
        assert len(found) == 1, dep
        return found[0]

    roots = [p for p in lock["package"] if p.get("source") in ({"virtual": "."}, {"editable": "."})]
    assert len(roots) == 1, f"{key}: one project"
    seen: dict = {}
    pending = [(roots[0], ())]
    while pending:
        package, extras = pending.pop()
        edges = list(package.get("dependencies", []))
        for extra in extras:
            edges += package.get("optional-dependencies", {}).get(extra, [])
        for dep in edges:
            if "marker" in dep and not Marker(dep["marker"]).evaluate(env):
                continue
            target = resolve(dep)
            name, wanted = norm(target["name"]), set(dep.get("extra", ()))
            if name in seen and wanted <= seen[name][1]:
                assert seen[name][0] is target, f"two versions of {name} on {platform}"
                continue
            seen[name] = (target, (seen[name][1] if name in seen else set()) | wanted)
            pending.append((target, tuple(wanted)))
    order = {tag: rank for rank, tag in enumerate(
        list(tags.cpython_tags(python_version=(3, 12), abis=["cp312"], platforms=PLATFORMS[platform]["tags"]))
        + list(tags.compatible_tags(python_version=(3, 12), interpreter="cp312", platforms=PLATFORMS[platform]["tags"])))}
    result = {}
    for name, (package, _extras) in seen.items():
        best = None
        for wheel in package.get("wheels", []):
            filename = unquote(wheel["url"].rsplit("/", 1)[1])
            rank = min((order[t] for t in parse_wheel_filename(filename)[3] if t in order), default=None)
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, filename, wheel)
        if best is None:
            artifact = package["sdist"]
            filename = unquote(artifact["url"].rsplit("/", 1)[1])
        else:
            _rank, filename, artifact = best
        result[name] = (package["version"], filename, artifact["hash"].removeprefix("sha256:"), artifact.get("size"),
                        package["source"])
    return result


def set_digest(found: dict) -> str:
    rows = sorted([name, item[0], item[1], item[2]] for name, item in found.items())
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode("utf-8")).hexdigest()


@pytest.mark.parametrize("key, platform", sorted(QUALIFIED_SETS))
def test_each_lock_installs_exactly_its_qualified_set(key, platform):
    count, digest = QUALIFIED_SETS[(key, platform)]
    found = installed(key, platform)
    assert len(found) == count, f"{key} on {platform}: {len(found)} packages"
    assert set_digest(found) == digest, (f"{key} on {platform}: what the lock installs moved; a deliberate update records "
                                         "the new set here in the same reviewed change")


#: What only a voice engine's own environment may hold (v0.8.2 Phases 5A-5D moved each out of the base).
ENGINE_ONLY = {"torch", "torchaudio", "transformers", "accelerate", "kokoro", "misaki", "spacy", "chatterbox-tts",
               "diffusers", "gradio", "qwen-tts", "omnivoice", "scipy", "numba", "onnxruntime", "librosa"}


@pytest.mark.parametrize("platform", sorted(PLATFORMS))
def test_the_base_installs_no_engine_package_so_nothing_heavy_can_be_imported_there(platform):
    """Plan Phase 6, "no heavy imports in base", checked statically: what the base lock does not install, no module of
    the app running in ``.venv`` can import."""
    assert ENGINE_ONLY & set(installed("base", platform)) == set()


def test_a_moved_hash_or_an_extra_package_changes_the_digest():
    found = installed("omnivoice", "win32")
    first = next(iter(sorted(found)))
    moved = dict(found)
    moved[first] = (found[first][0], found[first][1], "0" * 64, found[first][3], found[first][4])
    assert set_digest(moved) != set_digest(found)
    assert set_digest({**found, "extra-package": ("1.0", "extra-1.0-py3-none-any.whl", "1" * 64, 1, {})}) != set_digest(found)


@pytest.mark.parametrize("key", [d.key for d in registry.DEFINITIONS if d.placement == registry.PLACEMENT_ENGINE])
def test_the_application_reads_every_engine_lock_as_the_independent_walk_does(key):
    for platform in registry.PLATFORMS:
        expected = {name: (item[0], item[1], item[3]) for name, item in installed(key, platform).items()}
        got = {name: (a.version, a.filename, a.size) for name, a in engine_env.locked_artifacts(REPO, key, platform).items()}
        assert got == expected, f"{key} on {platform}"


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_the_application_reads_the_base_lock_as_the_independent_walk_does(platform):
    """v0.8.2 Phase 8: the first-run window's base download comes from the root lock through the app's own reader, so
    that reader must see exactly the user profile's set there (the ``dev`` group left out), every file with a size."""
    expected = {name: (item[0], item[1], item[3]) for name, item in installed("base", platform).items()}
    got = {name: (a.version, a.filename, a.size)
           for name, a in engine_env.locked_artifacts(REPO, engine_env.BASE_KEY, platform).items()}
    assert got == expected and "pytest" not in got
    assert all(size is not None for _version, _file, size in got.values()), "the base lock states every size"
    assert engine_env.lock_download_bytes(REPO, engine_env.BASE_KEY, platform, {}) == sum(
        size for _version, _file, size in expected.values())


def test_the_base_key_is_read_only_no_engine_step_accepts_it():
    """The lock reader's ``base`` names the app's own project; nothing that builds, syncs or proves an engine takes it."""
    assert engine_env.project_dir(REPO, engine_env.BASE_KEY) == REPO / "env"
    for step in (lambda: engine_env.env_dir(REPO, engine_env.BASE_KEY),
                 lambda: engine_env.sync_command(REPO, engine_env.BASE_KEY),
                 lambda: engine_env.venv_command(REPO, engine_env.BASE_KEY)):
        with pytest.raises((KeyError, ValueError)):
            step()


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_the_first_run_window_states_the_base_download_and_installed_size_of_its_platform(platform):
    """v0.8.2 Phase 8 (owner-approved): the welcome text said "about 2.5 GB" for the base long after Phases 5C/5D moved
    every engine out of it. It now reads the planner: the download from this platform's lock, the installed size from
    the one measured figure. Both differ, and the text never falls back to a fixed estimate."""
    from act.runtime.bootstrap import first_run
    from act.runtime.setup import client
    from act.runtime.setup import planner as osu

    download = sum(item[3] for item in installed("base", platform).values())
    figures = osu.base_package_figures(platform)
    assert [f.to_json() for f in figures] == [{"bytes": download, "basis": "approximate"},
                                             {"bytes": osu.BASE_PACKAGES_INSTALLED_BYTES, "basis": "approximate"}]
    expected = (f"about {client.format_bytes(download)} to download, "
                f"about {client.format_bytes(osu.BASE_PACKAGES_INSTALLED_BYTES)} once installed")
    assert first_run.base_packages_estimate(platform) == expected
    text = first_run.welcome_text(first_run.base_packages_estimate(platform))
    assert f"its packages (the packages alone: {expected}; each package checked against a fixed SHA-256)" in text
    # Phase 8 planning review (owner-approved): the figure is the packages', never the whole app's storage.
    assert ("The app's own Python, its package tool, the copy of the packages kept for repairs and the audio tools take "
            "more space than these package figures.") in text
    assert "2.5 GB" not in text and download < 100 * 10**6 < osu.BASE_PACKAGES_INSTALLED_BYTES < 300 * 10**6


def test_an_unreadable_base_lock_leaves_the_download_out_never_guessed(monkeypatch):
    from act.runtime.bootstrap import first_run
    from act.runtime.setup import client
    from act.runtime.setup import planner as osu

    def unreadable(*_args, **_kwargs):
        raise engine_env.LockUnreadable("the base lock could not be read (stand-in)")

    with monkeypatch.context() as patch:
        patch.setattr(engine_env, "lock_download_bytes", unreadable)
        download, installed_figure = osu.base_package_figures("win32")
        assert download.to_json()["bytes"] is None
        assert installed_figure.to_json()["bytes"] == osu.BASE_PACKAGES_INSTALLED_BYTES
        assert first_run.base_packages_estimate("win32") == (
            f"about {client.format_bytes(osu.BASE_PACKAGES_INSTALLED_BYTES)} once installed")
    assert osu.base_package_figures("linux")[0].to_json()["bytes"] is None  # a platform the reader does not know
    with monkeypatch.context() as patch:
        patch.setattr(osu, "base_package_figures", unreadable)
        assert first_run.base_packages_estimate("win32") == ""
    assert "(each package checked against a fixed SHA-256)" in first_run.welcome_text("")
    assert "these package figures" not in first_run.welcome_text(""), "no figures shown, none referred to"


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_the_welcome_text_calls_the_voice_download_sizes_estimates_never_exact(platform):
    """v0.9.0 P08-E, owner-approved: the figures the review screen shows are estimates, so the welcome says so."""
    from act.runtime.bootstrap import first_run

    text = first_run.welcome_text(first_run.base_packages_estimate(platform))
    assert ("Choose the voices to install on this computer. Estimated download sizes are shown for your review "
            "before anything is downloaded") in text
    assert "exact" not in text.lower() and "up to about" not in text.lower()


#: A lock whose one dependency has only a Windows wheel and no source archive: nothing installable for a Mac. (Until
#: v0.9.0 P01-D the real Chatterbox Turbo lock, Windows only, was the case.)
WINDOWS_ONLY_LOCK = (b'version = 1\nrequires-python = "==3.12.*"\n\n'
                     b'[[package]]\nname = "act-kokoro-engine"\nversion = "0.0.0"\nsource = { virtual = "." }\n'
                     b'dependencies = [{ name = "winonly" }]\n\n'
                     b'[[package]]\nname = "winonly"\nversion = "1.0"\nsource = { registry = "https://pypi.org/simple" }\n'
                     b'wheels = [{ url = "https://files.example/winonly-1.0-cp312-cp312-win_amd64.whl", hash = "sha256:'
                     + b"0" * 64 + b'", size = 7 }]\n')


def test_a_marker_or_lock_the_reader_does_not_understand_is_refused_never_guessed(tmp_path):
    values = engine_env.LOCK_PLATFORMS["win32"]
    assert engine_env._marker_holds("sys_platform == 'win32' and platform_machine == 'AMD64'", values) is True
    assert engine_env._marker_holds("sys_platform != 'win32'", values) is False
    for marker in ("python_full_version < '3.13'", "sys_platform == 'win32' or sys_platform == 'darwin'",
                   "extra == 'en'", "sys_platform == win32"):
        with pytest.raises(engine_env.LockUnreadable):
            engine_env._marker_holds(marker, values)
    lock = engine_env.project_dir(tmp_path, "kokoro") / "uv.lock"
    lock.parent.mkdir(parents=True)
    lock.write_bytes(WINDOWS_ONLY_LOCK)
    assert list(engine_env.locked_artifacts(tmp_path, "kokoro", "win32")) == ["winonly"]
    with pytest.raises(engine_env.LockUnreadable, match="nothing installable"):
        engine_env.locked_artifacts(tmp_path, "kokoro", "darwin")  # Windows only: nothing installable for a Mac
    with pytest.raises(engine_env.LockUnreadable, match="no size"):
        engine_env.lock_download_bytes(REPO, "omnivoice", "win32", {})  # the PyTorch index states no size


def test_the_download_figures_are_the_lock_s_sizes_and_the_few_it_cannot_state():
    from act.features.tts.engines.omnivoice import runtime as ov

    for key, platform, unsized in (("omnivoice", "win32", ov.UNSIZED_BYTES), ("omnivoice", "darwin", ov.UNSIZED_BYTES)):
        found = installed(key, platform)
        missing = {item[1] for item in found.values() if item[3] is None}
        assert missing <= set(unsized), f"{key} on {platform}: a locked file has no size: {missing - set(unsized)}"
        assert engine_env.lock_download_bytes(REPO, key, platform, unsized) == sum(
            item[3] if item[3] is not None else unsized[item[1]] for item in found.values())
    # The v0.8.1 figures, unchanged by the move from the retired lists to the locks.
    assert engine_env.lock_download_bytes(REPO, "omnivoice", "win32", ov.UNSIZED_BYTES) == 3_663_315_198
    assert engine_env.lock_download_bytes(REPO, "omnivoice", "darwin", ov.UNSIZED_BYTES) == 246_737_206


def test_every_uv_project_is_exactly_pinned_and_hash_locked():
    projects = ["base"] + [d.key for d in registry.DEFINITIONS if d.placement == registry.PLACEMENT_ENGINE]
    for key in projects:
        lock = tomllib.loads((project_dir(key) / "uv.lock").read_text(encoding="utf-8"))
        for package in lock["package"]:
            for artifact in [*package.get("wheels", []), *([package["sdist"]] if "sdist" in package else [])]:
                assert str(artifact.get("hash", "")).startswith("sha256:"), (key, package["name"])
    # The gate holds them to exact pins and runs uv lock --check; no policy setting turns that off any more.
    policy = json.loads((REPO / "files" / "dev-work" / "verification-gate" / "verification.json").read_text(encoding="utf-8"))
    assert "deps" not in policy, "the retired deps.uv_lock_check switch is not back"
    gate = (REPO / "files" / "dev-work" / "verification-gate" / "verify.py").read_text(encoding="utf-8")
    assert 'get("uv_lock_check"' not in gate and 'get("deps"' not in gate, "nothing reads a lock-check switch"
    assert "routine_context.synthetic_fixture(REPO_ROOT)" in gate, "only a declared synthetic fixture skips uv lock --check"


def test_the_retired_frozen_lists_and_their_tools_are_gone():
    for relative in ("scripts/requirements.txt", "scripts/requirements-lock-windows-py312.txt",
                     "scripts/requirements-lock-macos-arm64-py312.txt", "scripts/shared/base_packages.py",
                     "files/dev-tools/lock_base_requirements.py", "scripts/qwen3-requirements.txt",
                     "scripts/qwen3-artifacts.json", "scripts/tts/omnivoice_packages.json",
                     "scripts/tts/qwen3_package_manifest.py", "scripts/tts/qwen3_packages.py",
                     # v0.9.0 P01-C: the Qwen3 engine's own project, lock and package figures left with it
                     "scripts/tts/engines/qwen3", "scripts/tts/qwen3_wheels.py",
                     # v0.9.0 P01-D: Chatterbox Turbo's own project and lock, and its environment module
                     "scripts/tts/engines/chatterbox", "scripts/shared/chatterbox_env.py"):
        assert not (REPO / relative).exists(), relative
