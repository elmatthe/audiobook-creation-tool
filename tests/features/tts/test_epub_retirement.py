"""v0.6.1 Plan 4 Phase 5 — EPUB is retired from production, and archived for reference.

The maintainer's 2026-08-11 decision (drop §1.2) removes EPUB as an application
input. PDF and TXT are the only TTS input types, for direct selection, folder
traversal, dialog filters, dispatch and retry alike.

**These guards are deliberately narrow about *where* they look.** The word "epub"
survives legitimately in three places and a bare repository-wide substring
prohibition would fail on every one of them:

* optional maintainer-local ``files/Archives/`` copies and Git history;
  neither is a required live source or test fixture;
* the historical record (``Changelog.md``, ``Decisions.md``,
  ``files/release-history/``) — append-only documents that must never be rewritten;
* the surviving package **names** ``epub2tts_edge`` / ``epub2tts_gui``, which are the
  upstream project's names and carry this project's GPL-3.0 lineage. Phase 5 chose
  not to rename them (drop §4.4, "On renaming"), so a path containing ``epub2tts``
  proves nothing about whether the code behind it is EPUB-specific.

So the production guards work by **AST** over an explicit allow-list of production
files, and by extension/dialog inspection — never by scanning the repository for a
string.
"""

from __future__ import annotations

import ast
import importlib.metadata as importlib_metadata
import re
import tomllib
from pathlib import Path

import pytest
from source_probe import pre_move_id
from source_probe import production_python_files  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
UNIVERSAL = REPO_ROOT / "src"
TTS = UNIVERSAL / "act/features/tts"
#: The two developer TTS sources the guards also read, both in files/dev-tools/ (scripts/tts/ before): the voice-sample
#: tool (since v0.9.0 P04-E) and the QA corpus (since P04-F1). Their guard ids keep the pre-move ``tts/`` names.
DEV_TTS_SOURCES = {REPO_ROOT / "files/dev-tools/generate_voice_samples.py", REPO_ROOT / "files/dev-tools/quality_corpus.py"}


def guarded_source(relative):
    if relative.startswith("tts/"):
        return REPO_ROOT / "files/dev-tools" / relative.removeprefix("tts/")
    return UNIVERSAL / relative

#: The packager's folder (scripts/shared/ until v0.9.0 P04-E).
DEV_TOOLS = REPO_ROOT / "files/dev-tools"
FILES = REPO_ROOT / "files"
ARCHIVE = FILES / "Archives" / "archived-code" / "epub-tts"
#: Every uv project the app installs from (v0.8.2 Phase 6 retired scripts/requirements.txt and its hash locks).
PROJECTS = (REPO_ROOT / "env" / "pyproject.toml", *sorted((REPO_ROOT / "env" / "projects").glob("*/pyproject.toml")))
README = REPO_ROOT / "README.md"

#: Every production file Phase 5 touched or had to reason about. The guards below
#: run over exactly these; apart from the two developer sources above, only ``src/`` is scanned for the word.
PRODUCTION_TTS_SOURCES = (
    "act/features/tts/engines/__init__.py",
    "act/runtime/engines.py",
    "act/features/tts/panel.py",
    # v0.9.0 P06-F: the four modules the panel's worker side, plan and engine dispatch moved into.
    "act/features/tts/plan.py",
    "act/features/tts/preparation.py",
    "act/features/tts/worker.py",
    "act/features/tts/dispatch.py",
    "act/features/tts/edge/epub2tts_edge.py",
    "act/features/tts/edge/runner.py",
    "act/features/tts/edge/__init__.py",
    "act/features/tts/__init__.py",
    "act/features/tts/edge/batch_convert.py",
    "act/features/tts/edge/edge_failures.py",
    "act/features/tts/pdf_extractor.py",
    "act/features/tts/engines/kokoro.py",
    "act/features/tts/voices.py",
    "tts/generate_voice_samples.py",
    # v0.6.1 Plan 4 Phase 8 added tts/chatterbox_synth.py here: listing a new engine
    # module puts it in scope for every EPUB-retirement guard below, which is the
    # point -- a new production TTS module must not be a place EPUB can quietly
    # come back. v0.9.0 P01-D removed that engine, so it left this list with its file.
    # Added by v0.6.5 Phase 1. The QA corpus text consumed by --quality-suite;
    # same reasoning as above.
    "tts/quality_corpus.py",
    # v0.6.7 CP6 added the Qwen3-TTS engine's modules here (qwen3_runtime, qwen3_synth, qwen3_worker); v0.9.0 P01-C
    # removed that engine, so they left this list with their files.
    # Added by v0.8.0 Phase 2: the OmniVoice engine (runtime facts, synthesis, the venv-side worker). Same reasoning as above.
    "act/features/tts/engines/omnivoice/runtime.py",
    "act/features/tts/engines/omnivoice/synth.py",
    "act/features/tts/engines/omnivoice/worker.py",
    # Added by the v0.8.0 Phase 2 correction: the 18 engine-specific clone references' authority. Same reasoning as above.
    "act/features/tts/engines/clone_references.py",
    # Added by the v0.7.1 R2 remediation: what supervises every FFmpeg on the Edge routes. Same reasoning as above.
    "act/features/tts/audio/ffmpeg_watch.py",
    # Added by v0.7.2 Phase 1: how one Edge request answers to Cancel. Same reasoning as above.
    "act/features/tts/edge/edge_requests.py",
    # tts/work_area.py (v0.7.2 Phase 6B, ACT72-009) moved to shared/ in v0.7.2 Phase 6: the M4B Maker stages in it too, and a tool
    # package may not import tts. This list is exactly the modules in tts/, so it left with the file.
    "act/features/tts/speech/__init__.py",
    "act/features/tts/speech/document.py",
    "act/features/tts/speech/classes.py",
    "act/features/tts/speech/glossary.py",
    "act/features/tts/speech/integrity.py",
    "act/features/tts/speech/normalize.py",
    "act/features/tts/speech/numbers_en.py",
    "act/features/tts/speech/pipeline.py",
    "act/features/tts/speech/profiles.py",
    "act/features/tts/speech/report.py",
    # tts/qwen3_process.py moved to shared/process_containment.py in v0.9.0 P01-B (engine-neutral containment), so it left
    # this list with the file.
    # (qwen3_setup, qwen3_install_ui, qwen3_clone_setup, qwen3_clone_setup_ui: removed with the engine in v0.9.0 P01-C.)
    # Added by v0.7.0 P01B: the shared final-tail policy every local engine's final encode applies.
    "act/features/tts/audio/audio_tail.py",
    # Added by v0.7.0 P02B: the one TTS output filename policy every route names its file through.
    "act/features/tts/output_names.py",
    # Added by v0.7.1: how many files one run converts at once (queue, engine, Edge service, processors, memory).
    "act/features/tts/worker_limits.py",
    # Added by v0.7.1: how a finished Edge narration reaches its final name, on every Edge route.
    "act/features/tts/publication.py",
    # Added by v0.7.1: assembling a narration on disk when it does not fit in memory, to the same bytes.
    "act/features/tts/audio/disk_assembly.py",
    # Added by v0.7.0 P05B Stage 1: the optional-voice planner and setup worker (both shipped by P05A without being
    # listed here, which already failed this allow-list check) and the operation lifecycle the worker answers through.
    "act/runtime/setup/planner.py",
    "act/runtime/setup/worker.py",
    "act/runtime/setup/lifecycle.py",
    "act/runtime/setup/acquire.py",
    "act/runtime/setup/health.py",
    "act/runtime/setup/model_assets.py",
    # (v0.8.2 Phase 6 retired the v0.7.0 P05B v3 sealed-package seam's modules that M3 had added here.)
    # v0.7.0 release installer.
    # (qwen3_wheels: removed with the engine in v0.9.0 P01-C.)
    "act/features/tts/voice_install.py",
    # v0.8.0 Phase 3: OmniVoice's part of the optional installer (install, adopt, repair, proof, receipt).
    "act/features/tts/engines/omnivoice/setup.py",
    # v0.8.x P2 (macOS): the preemptible local-engine worker, its parent side and its child. Same reasoning as above.
    "act/features/tts/engines/local_host.py",
    "act/features/tts/engines/local_worker.py",
    # v0.9.0 P01-B: the engine-neutral parts of the qwen3_* modules (runtime support, setup and download support, and
    # the local-engine synthesis planner, assembly and publication).
    "act/runtime/support.py",
    "act/runtime/setup/downloads.py",
    "act/features/tts/engines/local_synthesis.py",
)

#: The EPUB-exclusive functions Phase 5 removed from production. Every one of them
#: remains in Git history; local archives are optional.
RETIRED_FUNCTIONS = (
    "chap2text_epub",
    "get_epub_cover",
    "export",
    "check_for_file",
)

#: Dependencies whose only consumers were the retired functions.
REMOVED_DEPENDENCIES = ("ebooklib", "beautifulsoup4", "lxml")
REMOVED_IMPORT_NAMES = ("ebooklib", "bs4", "lxml")

#: Retained pins that must not drift while the three above are removed.
RETAINED_PINS = {
    # Moved 7.2.8 -> 7.3.1 on 2026-10-20 (owner-authorized): the read-aloud endpoint began refusing 7.2.8 with HTTP 403.
    # Unrelated to the EPUB retirement; tracked so it cannot drift silently. See test_edge_tts_pin.py.
    "edge-tts": "7.3.1",
    "mutagen": "1.47.0",
    "nltk": "3.9.4",
    "pillow": "12.2.0",
    "pillow-heif": "1.5.0",
    "pydub": "0.25.1",
    "pymupdf": "1.27.2.3",
    "pytest": "9.1.1",
    "scipy": "1.17.1",
    # Stepped back from 82.0.1 by v0.6.1 Plan 4 Phase 8 (maintainer-authorized):
    # 82 removed `pkg_resources`, which Chatterbox's watermark dependency still
    # imported. Unrelated to the EPUB retirement — the pin is tracked here only so
    # it cannot drift silently. (Chatterbox Turbo and its engine project were removed
    # in v0.9.0 P01-D; no dependency was relocked, so the base and Kokoro locks keep it.)
    "setuptools": "80.9.0",
    "soundfile": "0.13.1",
    "tqdm": "4.67.3",
}


def source(relative: str) -> str:
    return guarded_source(relative).read_text(encoding="utf-8")


def parse(relative: str) -> ast.Module:
    return ast.parse(source(relative), filename=relative)


def defined_functions(tree: ast.Module) -> set[str]:
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def imported_roots(tree: ast.Module) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                roots.add(node.module.split(".")[0])
    return roots


def string_constants(tree: ast.AST) -> list[str]:
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]


def requirement_lines() -> list[str]:
    """Every direct dependency of every uv project the app installs from (the base and each engine), as written."""
    lines = []
    for project in PROJECTS:
        data = tomllib.loads(project.read_text(encoding="utf-8"))
        lines += [spec.strip() for spec in data["project"]["dependencies"]]
        for group in data.get("dependency-groups", {}).values():
            lines += [spec.strip() for spec in group if isinstance(spec, str)]
    return lines


def requirement_names() -> dict[str, str]:
    """``{normalized distribution name: pinned version}`` of everything the app's locks install: the base lock and each
    engine's lock on both platforms (direct and transitive), so a removed package cannot hide in any of them."""
    import lock_pins

    pins: dict[str, str] = dict(lock_pins.base_lock_versions())
    for engine in sorted(path.parent.name for path in PROJECTS[1:]):
        for platform in ("win32", "darwin"):
            try:
                found = lock_pins.engine_versions(engine, platform)
            except ValueError:  # an engine its lock does not offer on this platform (Chatterbox on a Mac until v0.9.0 P01-D)
                continue
            for name, version in found.items():
                pins.setdefault(name, version)
    return pins


# --------------------------------------------------------------------------- #
# 1. PDF and TXT are the only active TTS input types
# --------------------------------------------------------------------------- #


def test_the_runner_accepts_exactly_pdf_and_txt():
    """The suffix gate of ``run_conversion_job`` and the ``_convert`` it runs under supervision is the single dispatch authority."""
    from act.features.tts.edge.runner import run_conversion_job  # noqa: F401

    tree = parse("act/features/tts/edge/runner.py")
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    job, convert = functions["run_conversion_job"], functions["_convert"]
    assert any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_convert"
        for node in ast.walk(job)
    ), "the job must go through the function holding the gate"
    suffixes = {
        value
        for function in (job, convert)
        for value in string_constants(function)
        if value.startswith(".") and len(value) <= 6
    }
    assert suffixes == {".pdf", ".txt"}, suffixes


def test_the_runner_refuses_an_epub_by_direct_internal_call(tmp_path):
    """Not through the UI, and not by reaching past it either."""
    from act.features.tts.edge.runner import run_conversion_job

    book = tmp_path / "novel.epub"
    book.write_bytes(b"PK\x03\x04not-really-an-epub")
    with pytest.raises(ValueError) as excinfo:
        run_conversion_job(str(book), output_dir=str(tmp_path / "out"))
    assert ".epub" in str(excinfo.value)


def test_the_runner_grew_no_epub_parameter():
    import inspect

    from act.features.tts.edge.runner import run_conversion_job

    parameters = inspect.signature(run_conversion_job).parameters
    assert not [name for name in parameters if "epub" in name.lower()], parameters


def test_the_batch_traversal_still_yields_pdf_and_txt_occurrences_only():
    """52B's folder-batching clause is untouched by retirement."""
    tree = parse("act/features/tts/edge/batch_convert.py")
    suffixes = {
        value
        for value in string_constants(tree)
        if value.startswith(".") and len(value) <= 6
    }
    assert ".epub" not in suffixes
    assert {".pdf", ".txt"} <= suffixes


def test_the_kokoro_folder_loop_filters_to_pdf_and_txt_only():
    """The panel's inline Kokoro traversal mirrors ``run_batch_convert`` exactly."""
    tree = parse("act/features/tts/panel.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.Tuple):
            values = string_constants(node)
            if ".pdf" in values or ".txt" in values:
                assert ".epub" not in values, values


# --------------------------------------------------------------------------- #
# 2. ``.epub`` cannot enter production by any route
# --------------------------------------------------------------------------- #


#: ``.epub`` as a *file extension*, not as the middle of a dotted module path.
#: ``tts.epub2tts_edge`` must not trip this; ``"*.epub *.pdf"`` must.
EPUB_EXTENSION = re.compile(r"\.epub(?![A-Za-z0-9_])", re.IGNORECASE)


@pytest.mark.parametrize("relative", PRODUCTION_TTS_SOURCES, ids=pre_move_id)
def test_no_production_tts_module_names_the_epub_extension(relative):
    """Every executable string literal, in every production TTS module, by AST.

    A comment cannot pass this and cannot fail it either — only real string
    constants are read, which is what makes it a dispatch guard rather than a
    spell-check. Docstrings are excluded on purpose: the panel's header documents
    the retirement, and describing it is not offering it.
    """
    tree = parse(relative)
    prose = docstring_node_ids(tree)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in prose:
            continue
        assert not EPUB_EXTENSION.search(node.value), (relative, node.value)


@pytest.mark.parametrize("relative", PRODUCTION_TTS_SOURCES, ids=pre_move_id)
def test_no_production_tts_module_imports_an_epub_parser(relative):
    assert not (imported_roots(parse(relative)) & set(REMOVED_IMPORT_NAMES)), relative


@pytest.mark.parametrize("name", RETIRED_FUNCTIONS)
def test_the_retired_functions_are_gone_from_the_engine(name):
    assert name not in defined_functions(parse("act/features/tts/edge/epub2tts_edge.py"))


@pytest.mark.parametrize("name", RETIRED_FUNCTIONS)
def test_nothing_in_production_still_imports_a_retired_function(name):
    for relative in PRODUCTION_TTS_SOURCES:
        tree = parse(relative)
        imported = {
            alias.asname or alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
        }
        assert name not in imported, (relative, name)


def test_the_engine_module_can_still_be_imported_without_the_removed_packages():
    """Import-blocking seam: PDF/TXT synthesis must not need the EPUB stack.

    ``sys.modules`` is poisoned with a sentinel that raises on attribute access, so
    a lingering ``from ebooklib import epub`` fails loudly instead of silently
    succeeding because the package happens to still be installed in this venv.
    """
    import sys

    class Poisoned:
        def __getattr__(self, item):  # pragma: no cover - only on a regression
            raise AssertionError(f"production imported a retired dependency: {item}")

    saved = {name: sys.modules.get(name) for name in REMOVED_IMPORT_NAMES}
    for name in list(sys.modules):
        if name.split(".")[0] in REMOVED_IMPORT_NAMES:
            saved.setdefault(name, sys.modules[name])
    try:
        for name in REMOVED_IMPORT_NAMES:
            for loaded in [k for k in sys.modules if k.split(".")[0] == name]:
                del sys.modules[loaded]
            sys.modules[name] = Poisoned()  # type: ignore[assignment]
        for loaded in [
            k for k in sys.modules if k.startswith("tts.epub2tts_edge") or k == "tts"
        ]:
            del sys.modules[loaded]
        import act.features.tts.edge.epub2tts_edge as engine
        import act.features.tts.edge.runner as runner

        assert callable(engine.read_book)
        assert callable(runner.run_conversion_job)
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def test_the_panel_keeps_no_epub_mode_variable():
    tree = parse("act/features/tts/panel.py")
    names = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    assert not [name for name in names if "epub" in name.lower()], names


def test_the_file_dialog_offers_pdf_and_txt_only():
    """The ``filetypes`` list a user actually sees, read off the AST."""
    tree = parse("act/features/tts/panel.py")
    patterns = [
        value
        for value in string_constants(tree)
        if "*." in value and "All files" not in value
    ]
    assert patterns, "the source-file dialog filter went missing"
    for value in patterns:
        assert "epub" not in value.lower(), value
    assert any("*.pdf" in value and "*.txt" in value for value in patterns), patterns


def test_a_stale_persisted_input_path_cannot_revive_epub_dispatch(tmp_path):
    """Even handed an ``.epub`` path directly, the dispatch layer refuses it."""
    from act.features.tts.edge.runner import run_conversion_job

    stale = tmp_path / "from-last-version.EPUB"
    stale.write_text("stale", encoding="utf-8")
    with pytest.raises(ValueError):
        run_conversion_job(str(stale), output_dir=str(tmp_path / "out"))


def test_a_retry_of_an_epub_path_is_refused_the_same_way(tmp_path):
    from act.features.tts.edge.runner import run_conversion_job

    book = tmp_path / "retry.epub"
    book.write_text("x", encoding="utf-8")
    for _attempt in range(3):
        with pytest.raises(ValueError):
            run_conversion_job(str(book), output_dir=str(tmp_path / "out"))


# --------------------------------------------------------------------------- #
# 3. No production UI, launcher description or help text offers EPUB
# --------------------------------------------------------------------------- #


def test_the_launcher_description_no_longer_advertises_epub():
    from importlib import reload

    import act.app.launcher as launcher

    reload(launcher)
    spec = next(tool for tool in launcher.TOOLS if tool.key == "tts")
    assert "epub" not in spec.description.lower(), spec.description
    assert "PDF" in spec.description and "TXT" in spec.description


def test_the_launcher_still_registers_exactly_six_tools():
    from importlib import reload

    import act.app.launcher as launcher

    reload(launcher)
    assert len(launcher.TOOLS) == 6
    assert [tool.key for tool in launcher.TOOLS] == [
        "tts", "m4b_converter", "mp3_tool", "m4b_maker", "cover", "m4b_metadata",
    ]


def test_no_visible_panel_label_mentions_epub():
    """Every user-visible ``text=`` keyword in the panel, by AST."""
    tree = parse("act/features/tts/panel.py")
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        for keyword in node.keywords:
            if keyword.arg in {"text", "title", "help", "label"} and isinstance(
                keyword.value, ast.Constant
            ):
                assert "epub" not in str(keyword.value.value).lower(), keyword.value.value


def test_the_command_line_help_no_longer_offers_an_epub_flag():
    tree = parse("act/features/tts/edge/epub2tts_edge.py")
    main = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "main"
    )
    for value in string_constants(main):
        assert "epub" not in value.lower() or value == "epub2tts-edge", value


# --------------------------------------------------------------------------- #
# 4/5. Edge and Kokoro PDF/TXT conversion is behaviourally unchanged
# --------------------------------------------------------------------------- #


def test_a_txt_source_still_reaches_the_edge_engine_unchanged(tmp_path, monkeypatch):
    """The `.txt` path: copied verbatim into the work directory, then synthesised."""
    from act.features.tts.edge import runner

    seen: dict[str, object] = {}

    def fake_get_book(work_txt):
        seen["work_txt"] = Path(work_txt).read_text(encoding="utf-8")
        return ([{"title": "One", "paragraphs": ["Hello."]}], "T", "A", ["One"])

    def fake_read_book(*args, **kwargs):
        seen["read_book_kwargs"] = kwargs
        # v0.7.1: scratch goes into the conversion's own working folder (the runner no longer changes directory).
        out = Path(kwargs["workdir"]) / "chapter.mp3"
        out.write_bytes(b"audio")
        return [str(out)]

    def fake_make_mp3(files, sourcefile, speaker, bitrate="192k"):
        produced = Path(sourcefile).with_suffix("") .with_name(
            Path(sourcefile).stem + f" ({speaker}).mp3"
        )
        produced.write_bytes(b"final")
        return str(produced)

    monkeypatch.setattr(runner, "get_book", fake_get_book)
    monkeypatch.setattr(runner, "read_book", fake_read_book)
    monkeypatch.setattr(runner, "make_mp3", fake_make_mp3)

    src = tmp_path / "chapter.txt"
    src.write_text("Title: T\nAuthor: A\n\n# One\n\nHello.\n", encoding="utf-8")
    out_dir = tmp_path / "run"
    result = runner.run_conversion_job(
        str(src), output_dir=str(out_dir), audio_format="mp3"
    )

    assert Path(result).parent == out_dir
    assert "Hello." in str(seen["work_txt"])


def test_a_pdf_source_still_goes_through_the_extractor_and_heading_injection(
    tmp_path, monkeypatch
):
    """PyMuPDF extraction, then ``_ensure_pdf_txt_has_chapter_heading``, unchanged."""
    import sys
    import types

    from act.features.tts.edge import runner

    extracted: list[str] = []
    handed_to_get_book: list[str] = []

    def fake_pdf_to_txt(source_path, target):
        extracted.append(source_path)
        Path(target).write_text("Chapter One\n\nBody text.\n", encoding="utf-8")
        return target

    stub = types.ModuleType("act.features.tts.pdf_extractor")
    stub.pdf_to_txt = fake_pdf_to_txt  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "act.features.tts.pdf_extractor", stub)

    def fake_get_book(work_txt):
        handed_to_get_book.append(Path(work_txt).read_text(encoding="utf-8"))
        return ([{"title": "Chapter One", "paragraphs": ["Body text."]}], "T", "A",
                ["Chapter One"])

    def fake_read_book(*args, **kwargs):
        chunk = Path(kwargs["workdir"]) / "chapter.mp3"  # v0.7.1: the conversion's own working folder
        chunk.write_bytes(b"audio")
        return [str(chunk)]

    def fake_make_mp3(files, sourcefile, speaker, bitrate="192k"):
        produced = Path(sourcefile).with_name(f"{Path(sourcefile).stem} ({speaker}).mp3")
        produced.write_bytes(b"final")
        return str(produced)

    monkeypatch.setattr(runner, "get_book", fake_get_book)
    monkeypatch.setattr(runner, "read_book", fake_read_book)
    monkeypatch.setattr(runner, "make_mp3", fake_make_mp3)

    src = tmp_path / "doc.pdf"
    src.write_bytes(b"%PDF-1.4 fake")
    result = runner.run_conversion_job(
        str(src), output_dir=str(tmp_path / "run"), audio_format="mp3"
    )

    assert Path(result).parent == tmp_path / "run"
    assert extracted == [str(src)]
    injected = handed_to_get_book[0]
    assert injected.startswith("Title: Unknown")
    assert "# Chapter One" in injected


def test_the_kokoro_engine_module_is_untouched_by_retirement():
    """`kokoro_synth.py` is shared, not EPUB code — it must be byte-stable here."""
    tree = parse("act/features/tts/engines/kokoro.py")
    assert not (imported_roots(tree) & set(REMOVED_IMPORT_NAMES))
    for value in string_constants(tree):
        assert ".epub" not in value.lower(), value


# --------------------------------------------------------------------------- #
# 6. Timing constants, retry constants, chunk delays and defaults are unchanged
# --------------------------------------------------------------------------- #


def test_every_edge_timing_constant_keeps_its_approved_value():
    from act.features.tts.edge import epub2tts_edge as engine

    assert engine.DEFAULT_SPEAKER == "en-US-SteffanNeural"
    assert engine.DEFAULT_SENTENCE_PAUSE_MS == 800
    assert engine.DEFAULT_PARAGRAPH_PAUSE_MS == 850
    assert engine.DEFAULT_TITLE_PAUSE_MS == 1200
    assert engine.DEFAULT_CHAPTER_PAUSE_MS == 2000
    assert engine.DEFAULT_END_OF_BOOK_PAUSE_MS == 0  # v0.7.0 P01C (Q1): was 3000
    assert engine.COMMA_PAUSE_MS == 300
    assert engine.ELLIPSIS_PAUSE_MS == 600
    assert engine.EM_DASH_PAUSE_MS == 400
    assert engine.DEFAULT_TRIM_SILENCE_DB == -58.0
    assert engine.DEFAULT_TRIM_CHUNK_MS == 10


def test_every_batch_retry_constant_keeps_its_approved_value():
    from act.features.tts.edge import batch_convert

    assert batch_convert.PDF_MAX_RETRIES == 2
    assert batch_convert.CHUNK_MAX_RETRIES == 5
    assert batch_convert.INTER_CHUNK_DELAY_SEC == 0.8


def test_the_edge_and_kokoro_voices_and_the_default_label_are_unchanged():
    """EPUB retirement did not touch the registry, and neither did adding a backend.

    The Edge and Kokoro counts are what this test is about; the other engines'
    rows are counted here only to prove nothing else appeared beside them (the
    Chatterbox rows Phase 10 appended were removed in v0.9.0 P01-D).
    """
    from act.features.tts import voices as vr

    assert len(vr.VOICES) == 20  # v0.8.0 appended six OmniVoice rows; v0.9.0 P01-C/P01-D removed the Qwen3/Chatterbox rows
    assert vr.DEFAULT_VOICE_LABEL == vr.display_labels()[0]
    assert len([v for v in vr.VOICES if v.backend == "edge"]) == 5
    assert len([v for v in vr.VOICES if v.backend == "kokoro"]) == 9
    assert len([v for v in vr.VOICES if v.backend == "chatterbox"]) == 0  # removed in v0.9.0 P01-D
    assert len([v for v in vr.VOICES if v.backend == "qwen3"]) == 0  # removed in v0.9.0 P01-C
    assert len([v for v in vr.VOICES if v.backend == "omnivoice"]) == 6
    for voice in vr.VOICES:
        assert isinstance(voice.timing_preset, dict) and voice.timing_preset


def test_the_shared_edge_synthesis_surface_survived_intact():
    from act.features.tts.edge import epub2tts_edge as engine

    for name in (
        "read_book", "run_edgespeak", "intra_sentence_chunks", "trim_silence_segment",
        "trim_tts_chunk_file", "append_silence", "make_mp3", "make_m4b", "add_cover",
        "generate_metadata", "get_duration", "get_book", "ensure_punkt",
        "parallel_edgespeak", "run_save",
    ):
        assert callable(getattr(engine, name)), name


# --------------------------------------------------------------------------- #
# 7. The run directory is reserved only after input validation
# --------------------------------------------------------------------------- #


def _tts_reservers_and_starters():
    """(functions that call ``reserve_run_directory``, functions that name ``prepare_start``) across the TTS panel's modules.

    v0.9.0 P06-F: the panel is five modules (``plan``, ``preparation``, ``dispatch``, ``worker``, ``panel``); a reservation
    made, or a preparation started, in any of them would be found here."""
    reservers, starters = set(), set()
    for module in ("plan", "preparation", "dispatch", "worker", "panel"):
        tree = ast.parse(source(f"act/features/tts/{module}.py"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Attribute) and inner.attr == "reserve_run_directory":
                    reservers.add(node.name)
                if isinstance(inner, ast.Attribute) and inner.attr == "prepare_start":
                    starters.add(node.name)
    return reservers, starters


def test_the_panel_still_validates_before_it_reserves_a_run_directory():
    # v0.8.2 Checkpoint 4: the reservation is made by the preparation worker's body, which only ``_start_frozen``
    # starts, and ``run_job`` reaches ``_start_frozen`` only after its validation. v0.9.0 P06-F: that body is
    # ``preparation.prepare_start`` and the reservation is its build step, ``preparation.reserve_run``.
    body = source("act/features/tts/panel.py").split("def run_job", 1)[1]
    assert body.index('messagebox.showwarning("Missing input"') < body.index("self._start_frozen(")
    reservers, starters = _tts_reservers_and_starters()
    assert reservers == {"reserve_run"} and starters == {"_start_frozen"}


def test_building_the_panel_reserves_nothing():
    """No reservation call sits anywhere but the preparation worker's build step that a validated Start starts."""
    reservers, _starters = _tts_reservers_and_starters()
    assert "__init__" not in reservers and "_install_jobs" not in reservers and reservers == {"reserve_run"}


# --------------------------------------------------------------------------- #
# 8. Local archives stay outside production and packaging
# --------------------------------------------------------------------------- #


def test_the_archive_lives_outside_the_production_scripts_tree():
    assert REPO_ROOT / "src" not in ARCHIVE.parents
    assert ARCHIVE.is_relative_to(FILES)


def docstring_node_ids(tree: ast.Module) -> set[int]:
    """Identity of every node that is a docstring, so prose can be excluded."""
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            body = getattr(node, "body", None)
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                ids.add(id(body[0].value))
    return ids


def test_no_production_module_puts_the_archive_on_sys_path():
    """A docstring may *point* at the archive; no executable string may name it.

    Docstrings are excluded deliberately — the panel's own header documents the
    naming compatibility boundary and cites the manifest, which is prose, not a
    path the interpreter ever resolves.
    """
    for path in production_python_files(UNIVERSAL):  # both trees while v0.9.0 P04 moves the source into src/act
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        prose = docstring_node_ids(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if id(node) in prose:
                    continue
                assert "archived-code" not in node.value, (path, node.value)
                assert "archived_code" not in node.value, (path, node.value)
                assert "files/Archives" not in node.value.replace("\\", "/"), (path, node.value)
        assert not [root for root in imported_roots(tree) if "archived" in root], path


def test_the_archive_is_not_importable_through_production():
    import sys

    assert not any("archived-code" in entry for entry in sys.path), sys.path
    assert not any(
        getattr(module, "__file__", None) and "archived-code" in str(module.__file__)
        for module in list(sys.modules.values())
    )


def test_the_release_packager_can_never_reach_the_archive():
    import release  # files/dev-tools/release.py since v0.9.0 P04-E

    # v0.8.2 Phase 4: the base project and its lock ship (uv syncs from them); v0.9.0 P04-E: config.toml ships from
    # files/config/, the one named file of files/, and the one walked tree is src/act.
    assert release.ROOT_FILES == ("README.md", "LICENSE") and release.CONFIG_FILE == "files/config/config.toml"
    assert release.BASE_PROJECT_FILES == ("env/pyproject.toml", "env/uv.lock")
    assert release.PACKAGED_TREE == "src/act" and release.DEV_TOOLS_DIR == DEV_TOOLS
    assert not ARCHIVE.is_relative_to(REPO_ROOT / release.PACKAGED_TREE)
    text = (DEV_TOOLS / "release.py").read_text(encoding="utf-8")
    assert "archived-code" not in text and "Archives" not in text
    assert "FILES_DIR" not in text


def test_no_archived_path_appears_in_the_built_release_file_list(tmp_path):
    """Check the committed release selection, including a tracked copy of the retired layout."""
    import release
    from test_release_packaging import FAKE_ENTRY, fake_repo, git, packaged_commit

    root = fake_repo(tmp_path / "repo")
    retired = f"{ARCHIVE.relative_to(REPO_ROOT).as_posix()}/epub2tts.py"
    old_module = root / retired
    old_module.parent.mkdir(parents=True, exist_ok=True)
    old_module.write_bytes(b"# retired module fixture\n")
    git(root, "add", "-f", "--", retired)
    git(root, "commit", "-q", "-m", "plant archived EPUB code")
    assert git(root, "ls-files", "--", retired).strip() == retired

    for repo in (REPO_ROOT, root):
        selection = release.select(repo, packaged_commit() if repo == REPO_ROOT else release.resolve_commit(repo))
        for members in selection.members.values():
            names = {member.name for member in members}
            assert "src/act/__main__.py" in names and FAKE_ENTRY == "src/act/__main__.py"
            assert not [name for name in names if "archived-code" in name.split("/")], names


# --------------------------------------------------------------------------- #
# 10. Licence and upstream attribution survive in production and Git history
# --------------------------------------------------------------------------- #


def test_the_readme_licence_section_is_untouched():
    text = README.read_text(encoding="utf-8")
    assert "GNU General Public License v3.0 (GPL‑3.0)" in text
    assert "inherited from the upstream" in text
    assert "derivative works must also be licensed under GPL‑3.0" in text


def test_the_readme_upstream_credit_is_untouched():
    text = README.read_text(encoding="utf-8")
    assert "https://github.com/aedocw/epub2tts-edge" in text
    assert "Christopher Aedo" in text
    assert "the basis of the TTS engine. Licensed **GPL‑3.0**" in text


def test_the_readme_capability_text_is_pdf_and_txt_only():
    """The user guide must limit TTS inputs while keeping upstream attribution."""
    text = README.read_text(encoding="utf-8")
    head, _, credits = text.partition("## Credits")
    #: Every surviving mention above the Credits section must be a retirement or
    #: provenance note, never an offer of EPUB as an input.
    for line in head.splitlines():
        if "EPUB" in line:
            assert "retired" in line, line
    assert "**PDF and TXT only**" in head
    assert "epub2tts" in credits


def test_the_engine_module_still_credits_upstream_in_its_generated_metadata():
    from act.features.tts.edge import epub2tts_edge as engine
    import inspect

    body = inspect.getsource(engine.generate_metadata)
    assert "https://github.com/aedocw/epub2tts-edge" in body


# --------------------------------------------------------------------------- #
# 11/12. Dependencies: removed ones have no consumer, retained ones keep their pins
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("package", REMOVED_DEPENDENCIES)
def test_a_removed_dependency_is_no_longer_pinned(package):
    assert package not in requirement_names()


@pytest.mark.parametrize("import_name", REMOVED_IMPORT_NAMES)
def test_a_removed_dependency_has_no_active_production_consumer(import_name):
    for path in production_python_files(UNIVERSAL):  # both trees while v0.9.0 P04 moves the source into src/act
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        assert import_name not in imported_roots(tree), path


@pytest.mark.parametrize("import_name", REMOVED_IMPORT_NAMES)
def test_a_removed_dependency_has_no_active_test_consumer(import_name):
    # v0.9.0 P04-D: the flat files/tests/*.py is every .py below tests/ now, apart from the stand-in recipes, which sat in
    # files/tests/routine_recipes/ (never scanned here) and still have their own folder.
    tests = REPO_ROOT / "tests"
    scanned = sorted(path for path in tests.rglob("*.py")
                     if not {"routine_recipes", "__pycache__"} & set(path.relative_to(tests).parts))
    assert len(scanned) > 300, "the suite was not found, so nothing would be checked"
    for path in scanned:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imported = imported_roots(tree)
        if path.name == "test_epub_retirement.py":
            continue
        assert import_name not in imported, path


@pytest.mark.parametrize("import_name", REMOVED_IMPORT_NAMES)
def test_bootstrap_no_longer_requires_a_removed_dependency(import_name):
    from act.runtime.bootstrap import base_env

    assert import_name not in base_env.REQUIRED_IMPORTS
    assert import_name not in base_env._PIP_NAME


def test_bootstrap_still_requires_every_surviving_package():
    from act.runtime.bootstrap import (  # "chatterbox" joined the list in v0.6.1 Plan 4 Phase 8 and left it in v0.8.2 Phase 5D (its packages moved to
        base_env
    )
    # .venv-engines/chatterbox until v0.9.0 P01-D removed the engine), replaced by the two it used to prove that the
    # app itself imports (numpy, soundfile);
    # the six EPUB-era survivors are unchanged and still in their original order.
    assert base_env.REQUIRED_IMPORTS == [
        "edge_tts", "pydub", "fitz", "mutagen", "PIL", "nltk", "numpy", "soundfile"
    ]


def test_no_retained_direct_dependency_needs_a_removed_one():
    """Only *optional extras* may still name them — a bare requirement would not do.

    Read from the installed distribution metadata, not from memory: this is the
    §4.7 evidence step that stops a package being removed because a comment called
    it an EPUB dependency.
    """
    retained = set(requirement_names())
    for distribution in importlib_metadata.distributions():
        name = (distribution.metadata["Name"] or "").lower().replace("_", "-")
        if name not in retained:
            continue
        for requirement in distribution.requires or []:
            base = re.split(r"[\s\[<>=!~;]", requirement, maxsplit=1)[0].lower()
            base = base.replace("_", "-")
            if base in REMOVED_DEPENDENCIES:
                assert "extra ==" in requirement, (name, requirement)


@pytest.mark.parametrize("package,version", sorted(RETAINED_PINS.items()))
def test_a_retained_dependency_keeps_its_exact_pin(package, version):
    assert requirement_names().get(package) == version


def test_every_requirement_is_still_exactly_pinned():
    lines = requirement_lines()
    assert lines
    for line in lines:
        spec = line.split(";", 1)[0].strip()
        assert "==" in spec, line
        assert not re.search(r"(>=|<=|~=|!=|(?<!=)>|(?<!=)<)", spec), line


def test_the_kokoro_and_heic_pins_did_not_drift():
    import lock_pins

    base = tomllib.loads(PROJECTS[0].read_text(encoding="utf-8"))["project"]["dependencies"]
    assert "pillow-heif==1.5.0" in base
    assert 'audioop-lts==0.2.2 ; python_version >= "3.13"' in base
    # Kokoro has its own project since v0.8.2 Phase 5C: the same release on both platforms.
    assert lock_pins.engine_versions("kokoro", "win32")["kokoro"] == lock_pins.engine_versions("kokoro", "darwin")["kokoro"] == "0.9.4"


# --------------------------------------------------------------------------- #
# 13. The guards exclude the archive, preserved history and manifest references
# --------------------------------------------------------------------------- #


def test_the_production_guard_list_covers_every_production_tts_module():
    """The allow-list can neither go stale nor be padded to hide a module."""
    on_disk = {
        str(path.relative_to(UNIVERSAL)).replace("\\", "/")
        for path in sorted(TTS.rglob("*.py"))
        if "__pycache__" not in path.parts
    }
    assert {path for path in on_disk - set(PRODUCTION_TTS_SOURCES) if not path.endswith("/__init__.py")} == set()
    assert all(guarded_source(path).is_file() for path in PRODUCTION_TTS_SOURCES)
    assert {"act/features/tts/panel.py", "act/features/tts/engines/omnivoice/worker.py",
            "act/runtime/setup/worker.py"} <= set(PRODUCTION_TTS_SOURCES)


def test_every_guarded_path_is_production_source_and_nothing_else():
    """The guards' scope, stated as data: ``src/`` files and the two developer TTS sources, nothing else.

    This is what stops a bare repository-wide substring prohibition creeping in.
    Optional local archives, append-only history and release-history notes may
    contain the word legitimately; none is scanned as production source.
    """
    for relative in PRODUCTION_TTS_SOURCES:
        target = guarded_source(relative)
        assert target.is_file(), relative
        assert target.is_relative_to(UNIVERSAL) or target in DEV_TTS_SOURCES, relative
        assert not target.is_relative_to(FILES) or target in DEV_TTS_SOURCES, relative
    for excluded in (
        REPO_ROOT / "md-instructions" / "Changelog.md",
        REPO_ROOT / "md-instructions" / "Decisions.md",
        FILES / "release-history",
    ):
        assert excluded.exists(), excluded
        assert not str(excluded).startswith(str(REPO_ROOT / "src")), excluded


def test_the_historical_record_still_contains_the_retired_word():
    """Proof the retirement did not rewrite append-only history."""
    changelog = (REPO_ROOT / "md-instructions" / "Changelog.md").read_text(
        encoding="utf-8"
    )
    assert "epub" in changelog.lower()


def test_the_surviving_package_names_are_a_documented_compatibility_boundary():
    """Phase 5 chose not to rename (drop §4.4). The choice must be written down."""
    assert (TTS / "edge/epub2tts_edge.py").is_file()
    assert (TTS / "panel.py").is_file()
    # v0.8.2 Phase 2 (DOC-1): the Decisions record is the permanent document plus its per-era archive files.
    record = [REPO_ROOT / "md-instructions" / "Decisions.md",
              *sorted((REPO_ROOT / "files" / "documentation-history" / "decisions").glob("*.md"))]
    decisions = "\n".join(path.read_text(encoding="utf-8") for path in record)
    assert "compatibility boundary" in decisions.lower()
    header = source("act/features/tts/panel.py")[:2000]
    assert "PDF" in header and "TXT" in header
