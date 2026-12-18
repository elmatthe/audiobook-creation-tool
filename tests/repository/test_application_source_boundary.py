"""Corrective checkpoint after B1 (Codex finding 1): production-module guards scan the application source, exactly.

After ``launcher.py``, ``shared/``, ``tts/`` and ``mp3_tools/`` were lifted to ``scripts/``, a guard written as
``scripts/**/*.py`` also read any machine-local, untracked script (a developer's
``project-status.py``), so an unrelated helper could fail a security or architecture guard on one machine only.
``source_probe.application_python_files`` is now the one definition of "the application's Python source". These tests pin
it from both sides: it must cover EVERY application module (nested packages and future top-level packages included, so a
syntax error or a forbidden call there still reaches the guards), and it must not cover anything else. The adversarial
tests then drive the real guards against a synthetic tree.

v0.9.0 P04-A: the application's Python source is two trees while P04 moves it, the registered ``scripts/`` packages and the
whole ``src/act`` package (``source_probe.production_python_files``). The package must keep its approved layout, and the
same guards must reach a module there; both are pinned below.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

import source_probe
import test_epub_retirement as epub_guards
import test_ffmpeg_runtime_trust as ffmpeg_guards
from source_probe import application_packages, application_python_files, production_python_files

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

BARE_FFMPEG = "import subprocess\nsubprocess.run(['ffmpeg', '-i', 'in.mp3', 'out.wav'])\n"
CLEAN = "VALUE = 1\n"


def write(root: Path, files: dict[str, str]) -> Path:
    for relative, text in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return root


def application_tree(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    return write(tmp_path / "scripts", {
        "launcher.py": CLEAN, "shared/__init__.py": "", "shared/paths.py": CLEAN, "tts/__init__.py": "",
        "tts/engine.py": CLEAN, "tts/speech/__init__.py": "", "tts/speech/rules.py": CLEAN,
        "m4b/__init__.py": "", "m4b/converter/__init__.py": "", "m4b/converter/m4b_plan.py": CLEAN, **(extra or {}),
    })


def relative(files: list[Path], root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in files}


# --------------------------------------------------------------------------- #
# The helper covers every application module and nothing else
# --------------------------------------------------------------------------- #
def test_every_tracked_application_module_is_covered_on_the_real_tree():
    result = subprocess.run(["git", "ls-files", "--", "src/act"], cwd=REPO_ROOT,
                            capture_output=True, text=True, encoding="utf-8", check=True)
    covered = relative(application_python_files(REPO_ROOT / "src"), REPO_ROOT)
    tracked = {path for path in result.stdout.splitlines() if path.endswith(".py")}
    assert tracked <= covered, sorted(tracked - covered)
    assert {"src/act/app/launcher.py", "src/act/features/tts/engines/omnivoice/worker.py"} <= covered


def test_a_file_tracked_under_scripts_again_is_reported(monkeypatch):
    """The control for the check below: it fails on the listing Git would give for a returned file."""
    listing = subprocess.CompletedProcess([], 0, stdout="scripts/dev_helpers/check.py\n", stderr="")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: listing)
    with pytest.raises(AssertionError, match="dev_helpers"):
        test_nothing_is_tracked_under_the_retired_scripts_folder()


def test_nothing_is_tracked_under_the_retired_scripts_folder():
    """v0.9.0 P04-F1: production is src/act and developer tools are files/dev-tools; no tracked file returns to scripts/."""
    result = subprocess.run(["git", "ls-files", "--", "scripts"], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        pytest.skip("not a git checkout")
    tracked = result.stdout.split()
    assert tracked == [], f"tracked under the retired scripts/ folder: {tracked}"


def test_nested_packages_are_covered_and_unregistered_folders_and_local_files_are_not(tmp_path):
    root = application_tree(tmp_path, {
        "speechkit/__init__.py": "", "speechkit/rules.py": CLEAN,       # an unregistered top-level package: NOT covered
        "dev_helpers/__init__.py": "", "dev_helpers/check_audio.py": BARE_FFMPEG,
        "project-status.py": CLEAN, "local_helper.py": CLEAN,   # not application source
        "notes/helper.py": CLEAN,                                        # a folder that is not a package
        "tts/__pycache__/stale.py": CLEAN,
    })
    covered = relative(application_python_files(root), root)
    assert covered == {"launcher.py", "shared/__init__.py", "shared/paths.py", "tts/__init__.py", "tts/engine.py",
                       "tts/speech/__init__.py", "tts/speech/rules.py", "m4b/__init__.py", "m4b/converter/__init__.py",
                       "m4b/converter/m4b_plan.py"}
    assert application_packages(root) == ["shared", "tts", "mp3", "m4b", "artwork"]


def test_a_missing_launcher_or_package_does_not_break_the_helper(tmp_path):
    assert application_python_files(write(tmp_path / "s", {"shared/__init__.py": ""})) == [tmp_path / "s" / "shared" / "__init__.py"]
    assert application_python_files(tmp_path / "does-not-exist") == []


# --------------------------------------------------------------------------- #
# The real guards: a local helper never contaminates them, a production module still fails them
# --------------------------------------------------------------------------- #
def run_bare_ffmpeg_guard(monkeypatch, root: Path) -> None:
    monkeypatch.setattr(ffmpeg_guards, "UNIVERSAL", root)
    ffmpeg_guards.test_no_production_module_spawns_a_bare_ffmpeg_name()


def run_removed_dependency_guard(monkeypatch, root: Path) -> None:
    monkeypatch.setattr(epub_guards, "UNIVERSAL", root)
    epub_guards.test_a_removed_dependency_has_no_active_production_consumer("lxml")


def test_a_local_helper_with_a_bare_ffmpeg_call_does_not_fail_the_ffmpeg_guard(monkeypatch, tmp_path):
    root = application_tree(tmp_path, {"project-status.py": BARE_FFMPEG, "local_helper.py": BARE_FFMPEG})
    run_bare_ffmpeg_guard(monkeypatch, root)  # passes


def test_the_same_call_inside_any_application_module_fails_the_ffmpeg_guard(monkeypatch, tmp_path):
    for module in ("launcher.py", "shared/paths.py", "tts/engine.py", "tts/speech/rules.py", "m4b/converter/m4b_plan.py"):
        root = application_tree(tmp_path / module.replace("/", "_"), {module: BARE_FFMPEG})
        with pytest.raises(AssertionError) as caught:
            run_bare_ffmpeg_guard(monkeypatch, root)
        assert module in str(caught.value).replace("\\\\", "/").replace("\\", "/"), module


def test_a_local_helper_with_invalid_syntax_does_not_break_the_guards(monkeypatch, tmp_path):
    root = application_tree(tmp_path, {"project-status.py": "def broken(:\n", "local_helper.py": "def broken(:\n"})
    run_bare_ffmpeg_guard(monkeypatch, root)
    run_removed_dependency_guard(monkeypatch, root)


def test_invalid_syntax_in_an_application_module_is_still_detected(monkeypatch, tmp_path):
    for module in ("launcher.py", "tts/engine.py", "tts/speech/rules.py"):
        root = application_tree(tmp_path / module.replace("/", "_"), {module: "def broken(:\n"})
        with pytest.raises(SyntaxError):
            run_removed_dependency_guard(monkeypatch, root)


def test_a_forbidden_import_in_an_application_module_fails_the_dependency_guard_but_not_in_a_local_helper(monkeypatch, tmp_path):
    run_removed_dependency_guard(monkeypatch, application_tree(tmp_path / "a", {"project-status.py": "import lxml\n"}))
    with pytest.raises(AssertionError):
        run_removed_dependency_guard(monkeypatch, application_tree(tmp_path / "b", {"tts/speech/rules.py": "import lxml\n"}))


DEV_HELPERS = {
    "dev_helpers/__init__.py": "", "dev_helpers/check_audio.py": BARE_FFMPEG,
    "dev_helpers/broken.py": "def broken(:\n", "dev_helpers/banned.py": "import lxml\n",
}


def test_an_untracked_dev_package_is_excluded_from_every_production_guard(monkeypatch, tmp_path):
    root = application_tree(tmp_path, DEV_HELPERS)
    run_bare_ffmpeg_guard(monkeypatch, root)
    run_removed_dependency_guard(monkeypatch, root)  # neither the syntax error nor the forbidden import is read


def test_registering_a_package_makes_the_same_violations_detectable(monkeypatch, tmp_path):
    root = application_tree(tmp_path, DEV_HELPERS)
    monkeypatch.setattr(source_probe, "APPLICATION_PACKAGES", ("shared", "tts", "mp3", "m4b", "artwork", "dev_helpers"))
    with pytest.raises((AssertionError, SyntaxError)):  # the broken module or the bare call, whichever is reached first
        run_bare_ffmpeg_guard(monkeypatch, root)


# --------------------------------------------------------------------------- #
# The package tree (v0.9.0 P04-A): src/act is production source in full, inside its approved layout
# --------------------------------------------------------------------------- #
def package_layout_problems(paths) -> list[str]:
    """Why ``src/`` paths (repository-relative, posix) fall outside the approved package boundary (plan sections 4 and 6)."""
    paths = sorted(paths)
    packages = {path.rsplit("/", 1)[0] for path in paths if path.endswith("/__init__.py")}
    problems = []
    for path in paths:
        parts = path.split("/")
        if len(parts) < 3 or parts[:2] != ["src", source_probe.PACKAGE]:
            problems.append(f"{path}: outside src/act, the one package under src/")
            continue
        if parts[2] not in source_probe.PACKAGE_TOP_LEVEL:
            problems.append(f"{path}: {parts[2]} is not an approved part of the act package")
        if any(part in ("act", "src") for part in parts[2:-1]):
            problems.append(f"{path}: a folder named act or src inside the package (the entry prologue finds src/act by name)")
        if path.endswith(".py") and path.rsplit("/", 1)[0] not in packages:
            problems.append(f"{path}: its folder is not a package (no __init__.py)")
    return problems


def test_every_package_module_is_covered_and_the_package_keeps_its_approved_layout():
    result = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", "src"], cwd=REPO_ROOT,
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        pytest.skip("not a git checkout")
    listed = [line for line in result.stdout.split("\n") if line]
    assert {"src/act/__init__.py", "src/act/__main__.py"} <= set(listed)
    assert package_layout_problems(listed) == []
    covered = relative(production_python_files(REPO_ROOT / "src"), REPO_ROOT)
    assert {path for path in listed if path.endswith(".py")} <= covered


@pytest.mark.parametrize("path, words", [
    ("src/helper.py", "outside src/act"),
    ("src/tools/__init__.py", "outside src/act"),
    ("src/act_extra/__init__.py", "outside src/act"),
    ("src/act/helper.py", "not an approved part"),
    ("src/act/plugins/__init__.py", "not an approved part"),
    ("src/act/core/act/__init__.py", "folder named act or src"),
    ("src/act/core/newpart/jobs.py", "not a package"),
])
def test_a_path_outside_the_approved_package_boundary_is_reported(path, words):
    legitimate = ["src/act/__init__.py", "src/act/__main__.py", "src/act/core/__init__.py", "src/act/core/jobs.py",
                  "src/act/resources/__init__.py", "src/act/resources/voices/omnivoice/a.wav"]
    assert package_layout_problems(legitimate) == []  # the control
    found = package_layout_problems(legitimate + [path])
    assert len(found) == 1 and words in found[0] and found[0].startswith(path), found


PACKAGE_TREE = {"act/__init__.py": "", "act/__main__.py": CLEAN, "act/media/__init__.py": "", "act/media/probe.py": CLEAN}


def package_tree(root: Path, extra: dict[str, str] | None = None) -> Path:
    """A synthetic ``scripts/`` with a ``src/act`` beside it; returns the scripts folder, as the guards take it."""
    write(root / "src", {**PACKAGE_TREE, **(extra or {})})
    return application_tree(root)


def test_both_trees_are_read_and_nothing_else_under_src(tmp_path):
    scripts = package_tree(tmp_path, {"act/__pycache__/stale.py": CLEAN})
    write(tmp_path / "src", {"helper.py": CLEAN, "tools/__init__.py": ""})
    files = relative(production_python_files(scripts), tmp_path)
    assert {"src/act/__init__.py", "src/act/__main__.py", "src/act/media/__init__.py", "src/act/media/probe.py"} <= files
    assert "scripts/launcher.py" in files and "scripts/tts/speech/rules.py" in files
    assert not {"src/helper.py", "src/tools/__init__.py", "src/act/__pycache__/stale.py"} & files
    assert production_python_files(application_tree(tmp_path / "only-scripts")) == application_python_files(
        tmp_path / "only-scripts" / "scripts")  # a pre-P04 tree without src/ reads as before


def test_a_package_module_meets_the_same_guards_as_a_scripts_module(monkeypatch, tmp_path):
    run_bare_ffmpeg_guard(monkeypatch, package_tree(tmp_path / "clean"))  # the control: a clean package passes both
    run_removed_dependency_guard(monkeypatch, package_tree(tmp_path / "clean"))
    with pytest.raises(AssertionError) as caught:
        run_bare_ffmpeg_guard(monkeypatch, package_tree(tmp_path / "ffmpeg", {"act/media/probe.py": BARE_FFMPEG}))
    assert "src/act/media/probe.py" in str(caught.value).replace("\\\\", "/").replace("\\", "/")
    with pytest.raises(AssertionError):
        run_removed_dependency_guard(monkeypatch, package_tree(tmp_path / "lxml", {"act/media/probe.py": "import lxml\n"}))
    with pytest.raises(SyntaxError):
        run_removed_dependency_guard(monkeypatch, package_tree(tmp_path / "syntax", {"act/media/probe.py": "def broken(:\n"}))


# --------------------------------------------------------------------------- #
# Bounded inventory: no production-module guard walks scripts/ with a raw rglob any more
# --------------------------------------------------------------------------- #
#: Scans that are broad ON PURPOSE: they inspect the whole shipped tree or a single package, or prove a file is absent.
DELIBERATELY_BROAD = {
    "test_epub_retirement.py": 2,         # TTS.rglob: one package; tests/: the suite's own modules (P04-D: no longer flat)
    "test_job_ui.py": 1,                  # the developer harness must be absent from the whole shipped tree (src/)
    "test_plan3_boundaries.py": 1,        # same, by name
    "test_plan6_boundaries.py": 1,        # the adapter module exists somewhere under scripts
}


def test_no_guard_over_production_modules_still_walks_scripts_with_a_raw_rglob():
    tests_dir = Path(__file__).resolve().parents[1]  # tests/: every area folder (v0.9.0 P04-D)
    found = {}
    for path in sorted(tests_dir.rglob("test_*.py")):
        count = 0
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "rglob"
                    and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "*.py"):
                count += 1
        if count:
            found[path.name] = count
    assert found == DELIBERATELY_BROAD, (
        "a production-module guard walks scripts/**/*.py directly; use source_probe.application_python_files "
        f"(or add a justified entry here): {found}")


# --------------------------------------------------------------------------- #
# Pre-move import roots (P04-B/C R3): the layer guards' vocabulary, mapped through the reviewed move list
# --------------------------------------------------------------------------- #
#: The package modules P04 created, which had no pre-move file: initializers of new sub-packages and the new entries.
CREATED_BY_P04 = {
    "act/__init__.py", "act/__main__.py", "act/app/__init__.py", "act/core/importing/__init__.py",
    "act/features/__init__.py", "act/features/tts/audio/__init__.py", "act/features/tts/engines/omnivoice/__init__.py",
    "act/media/__init__.py", "act/media/artwork/__init__.py", "act/media/ffmpeg/__init__.py", "act/resources/__init__.py",
    "act/runtime/__init__.py", "act/runtime/assets/__init__.py", "act/runtime/bootstrap/__init__.py",
    "act/runtime/bootstrap/__main__.py", "act/runtime/env/__init__.py", "act/runtime/macos/__init__.py",
    "act/runtime/maintenance/__init__.py", "act/runtime/process/__init__.py", "act/runtime/setup/__init__.py",
    "act/ui/__init__.py",
}
#: Modules written since, whose code no single pre-move file held: v0.9.0 P05-C's finishing of Tk objects, shared by the
#: window's teardown (``launcher.py`` before) and the dialogs. Their whole name is their root for the layer guards.
CREATED_SINCE = {"act/ui/tk_objects.py"}


def test_a_moved_import_keeps_its_pre_move_root_and_an_unreviewed_one_is_refused():
    """Positive: each moved module reads as the package it came from, through module and ``from`` imports alike.
    A package initializer P04 created reads as the one package everything below it came from, so a forbidden-set guard
    still sees ``from act.media import artwork``. Negative: a mixed package (``act``, ``act.media``) and a name that is
    no module are returned whole, so no legacy allowlist (``{"shared"}``, ``{"m4b"}``...) can accept them."""
    legacy_root = source_probe.legacy_root
    assert legacy_root("act.core.output_paths") == "shared"
    assert legacy_root("act.runtime.env.uv") == "shared"
    assert legacy_root("act.features.m4b_maker.panel") == "m4b"
    assert legacy_root("act.media.m4b.execution") == "m4b"
    assert legacy_root("act.media.artwork.m4b") == "artwork"
    assert legacy_root("act.features.cover_image.panel") == "artwork"
    assert legacy_root("act.features.mp3.plan") == "mp3"
    assert legacy_root("act.features.tts.voices") == "tts"
    assert legacy_root("act.app.launcher") == "launcher"
    assert legacy_root("tkinter.ttk") == "tkinter" and legacy_root("__future__") == "__future__"
    assert legacy_root("act.runtime.env") == "shared" and legacy_root("act.media.artwork") == "artwork"
    assert legacy_root("act.features.tts.audio") == "tts"
    for unreviewed in ("act", "act.media", "act.features", "act.core.not_a_module", "act.features.mp3.plan.Plan"):
        assert legacy_root(unreviewed) == unreviewed
    tree = ast.parse("from act.runtime.env import uv\nfrom act.core import output_paths\n"
                     "from act.core.output_paths import sanitize_filename\nfrom act.features.m4b_maker import panel\n"
                     "from act.media import NOT_A_MODULE\nfrom act.media import artwork\nfrom . import sibling\n"
                     "import tkinter\n")
    assert [source_probe.legacy_import_roots(node) for node in tree.body] == [
        {"shared"}, {"shared"}, {"shared"}, {"m4b"}, {"act.media"}, {"artwork"}, {""}, {"tkinter"}]


def test_a_layer_guard_over_legacy_roots_still_rejects_a_cross_layer_import():
    """The shape the ported guards take (test_m4b_naming: only ``__future__`` and the shared sanitiser): the real module
    passes, and the same module given a feature-package import or an unreviewed ``act`` import does not."""
    def roots(source: str) -> set[str]:
        return {root for node in ast.walk(ast.parse(source)) for root in source_probe.legacy_import_roots(node)}

    allowed = {"__future__", "shared"}
    # v0.9.0 P06-D: the Converter's naming left ``act/media/m4b`` for its feature package; its imports did not change.
    real = (source_probe.SRC / "act" / "features" / "m4b_converter" / "naming.py").read_text(encoding="utf-8")
    assert roots(real) == allowed
    assert roots(real + "\nfrom act.features.m4b_maker import panel\n") == allowed | {"m4b"}
    assert not roots(real + "\nfrom act.features.mp3 import plan\n") <= allowed
    assert not roots(real + "\nfrom act.media import NOT_A_MODULE\n") <= allowed
    assert not roots(real + "\nfrom act.media import artwork\n") <= allowed
    assert not roots(real + "\nimport tkinter\n") <= allowed


#: What each shared layer may import of the package. A tool is built from these layers, so a layer that imports a tool
#: (or the window) can no longer be read, tested or changed without it.
LAYERS = {"core": {"core"}, "media": {"core", "runtime", "media"}, "ui": {"core", "media", "runtime", "ui"}}


def package_imports(source: str) -> set[str]:
    """The first-level ``act`` packages a module's source imports, at any depth of its code."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [f"act.{alias.name}" for alias in node.names] if node.module == "act" else [node.module]
        found |= {name.split(".")[1] for name in names if name.startswith("act.")}
    return found


@pytest.mark.parametrize("layer", LAYERS)
def test_a_shared_layer_imports_no_tool_and_no_window(layer):
    """v0.9.0 P05-E: media read the Converter's tag policy (the probe) and applied its metadata modes (the executor)
    until each side kept its own half; ``act.core`` has been clean since P05-D. Both directions stay closed. The window
    layer (P05-F) may use both and still knows no tool and not the launcher."""
    modules = {path.relative_to(source_probe.SRC).as_posix(): path for path in source_probe.package_python_files()}
    below = {name: path for name, path in modules.items() if name.startswith(f"act/{layer}/")}
    assert len(below) > 10, sorted(below)
    for name, path in below.items():
        upward = package_imports(path.read_text(encoding="utf-8")) - LAYERS[layer]
        assert not upward, f"{name} imports {sorted(upward)}"
    real = (source_probe.SRC / "act" / "media" / "m4b" / "probe.py").read_text(encoding="utf-8")
    for upward in ("from act.features.m4b_converter import metadata\n", "import act.ui.job_ui\n", "from act import app\n",
                   "def late():\n    from act.features.mp3.plan import RunPlan\n"):
        assert package_imports(real + "\n" + upward) - LAYERS["media"], upward


#: v0.9.0 P06-A: the one tool module beside a panel that may use the window layer, by name. It is Cover Image's file
#: browser as widgets and nothing else: what the browser knows and decodes is ``browser_model.py``, which stays closed
#: with the tool's plan and its processing (``tests/features/cover_image/test_cover_package.py`` holds all three to no
#: Tk at all). A second entry is a review, never a convenience: a module that decides or writes does not belong here.
#: v0.9.0 P06-B adds MP3's artwork control, which shows a thumbnail: it alone may name the imaging it draws with.
PRESENTATION_BESIDE_A_PANEL = {"act/features/cover_image/browser.py": (),
                               "act/features/mp3/artwork_control.py": ("PIL", "act.media.artwork")}


def test_only_a_tools_panel_reaches_the_window_layer():
    """v0.9.0 P05-F. Each tool's models, plans and runners ban ``act.ui.job_ui`` by name in their own tests; the modules it
    became, and any later one, are closed to them here: what a tool decides and runs never needs a window. P06-A names one
    presentational module beside its panel (:data:`PRESENTATION_BESIDE_A_PANEL`), which reads no image and no media."""
    modules = {path.relative_to(source_probe.SRC).as_posix(): path.read_text(encoding="utf-8") for path in source_probe.package_python_files()}
    features = {name: source for name, source in modules.items() if name.startswith("act/features/")}
    reach = {name for name, source in features.items() if "ui" in package_imports(source)}
    panels = {f"act/features/{tool}/panel.py" for tool in ("cover_image", "m4b_converter", "m4b_maker", "m4b_metadata", "mp3", "tts")}
    assert reach == panels | set(PRESENTATION_BESIDE_A_PANEL)
    for relative, drawing in PRESENTATION_BESIDE_A_PANEL.items():
        tree = ast.parse(features[relative])
        imported = set().union(*(source_probe.imported_modules(node) for node in ast.walk(tree)))
        reached = {name for name in imported if name.split(".")[0] in ("PIL", "pillow_heif") or name.startswith(("act.media", "act.app"))}
        assert not {name for name in reached if not (drawing and name.startswith(drawing))}, relative
        assert f"{relative.rsplit('/', 1)[0]}/panel.py" in panels, f"{relative} stands beside no panel"
    assert len(features) > 40, sorted(features)
    for spelling in ("from act.ui import widgets\n", "from act.ui.main_thread import MainThreadGuard\n", "import act.ui.import_ui\n"):
        assert "ui" in package_imports(features["act/features/mp3/plan.py"] + "\n" + spelling), spelling


def test_every_moved_module_has_its_reviewed_pre_move_identity():
    """:func:`source_probe.legacy_root` is only as sound as MOVED_NODE_PATHS: every package module either maps to the
    file it was before P04 or is one P04 created. A module added without either is a review this test asks for."""
    files = {path.relative_to(source_probe.SRC).as_posix() for path in source_probe.package_python_files()}
    assert files - set(source_probe.MOVED_NODE_PATHS) == CREATED_BY_P04 | CREATED_SINCE
    assert set(source_probe.MOVED_NODE_PATHS) <= files, "a mapped module that no longer exists"
