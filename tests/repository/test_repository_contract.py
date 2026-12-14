"""The permanent repository contract: exact documentation names and the config gate.

The five canonical documents in ``md-instructions/`` (v0.8.2 Phase 0A; the
exact-four contract it replaced did not have ``Feature-Map.md``) must keep their
exact names and casing forever, no case-variant alias may reappear, and nothing
else may live beside them: active implementation plans belong in ``files/plans/``.
This suite proves
that with **real directory entries**, never ``Path.exists()`` — on Windows a
path lookup is case-insensitive, so ``md-instructions/CHANGELOG.md`` "exists"
even though the file is ``Changelog.md``. That is precisely how a stale
reference survived unnoticed in the verification gate.

Because a case-insensitive filesystem will not let us stage a real alias beside
the canonical file, the negative cases run against temporary trees through the
gate's injectable parameters.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
from gate_locator import GATE_PATH, load_gate  # noqa: E402
from source_probe import RETAINED_SCRIPT_SOURCES, application_python_files, production_python_files  # noqa: E402
MD_DIR = REPO_ROOT / "md-instructions"

CANONICAL_DOCS = ("Briefing.md", "Changelog.md", "Decisions.md", "Feature-Map.md", "Handoff.md")
FORBIDDEN_ALIASES = (
    "CHANGELOG.md",
    "DECISIONS.md",
    "handoff.md",
    "BRIEFING.md",
    "changelog.md",
    "decisions.md",
    "briefing.md",
    "FEATURE-MAP.md",
    "feature-map.md",
    "Feature-map.md",
)
# D-5 (v0.8.2 Phase 0A): the AI Workspace files are local-only on every checkout. The repository is public, so they are
# ignored and never tracked; a fresh clone, source ZIP or release ZIP has none of them and must not need them.
# The root AGENTS.md is the one exception (owner decision 2026-12-01): it is committed and shared by every device.
LOCAL_ONLY_WORKSPACE_PROBES = ("AI-WORKSPACE.md", "CLAUDE.md", ".ai/VERIFICATION.md",
                               ".ai/ENVIRONMENT.local.md", ".claude/CLAUDE.md", ".claude/settings.local.json")
LOCAL_ONLY_WORKSPACE_ROOTS = ("AI-WORKSPACE.md", "CLAUDE.md", ".ai", ".claude")
FEATURE_MAP_DIR = REPO_ROOT / "files" / "dev-work" / "feature-map"


def load_verify():
    """Import the gate as a module so its checks can be called directly."""
    return load_gate("act_verify")


def build_md_tree(root: Path, doc_names) -> Path:
    md = root / "md-instructions"
    md.mkdir(parents=True)
    for name in doc_names:
        (md / name).write_text("# doc\n", encoding="utf-8")
    return md


# --------------------------------------------------------------------------- #
# The live repository
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", CANONICAL_DOCS)
def test_each_canonical_document_exists_under_its_exact_name(name):
    entries = os.listdir(MD_DIR)
    assert name in entries, f"{name} is missing from md-instructions/ (exact-name check)"


@pytest.mark.parametrize("alias", FORBIDDEN_ALIASES)
def test_no_forbidden_case_variant_alias_exists(alias):
    entries = os.listdir(MD_DIR)
    assert alias not in entries, f"{alias} must never be recreated"


def test_no_two_documents_differ_only_by_case():
    entries = [e for e in os.listdir(MD_DIR) if (MD_DIR / e).is_file()]
    lowered = [e.lower() for e in entries]
    duplicates = {e for e in lowered if lowered.count(e) > 1}
    assert not duplicates, f"case-only duplicate documents: {sorted(duplicates)}"


def test_the_exact_name_check_is_genuinely_case_sensitive():
    """Guard the guard: prove exists() would have passed where listdir does not.

    On a case-insensitive filesystem this asserts the two disagree. On a
    case-sensitive one both reject the alias, which is also correct — so the
    test states the invariant that actually matters either way.
    """
    entries = os.listdir(MD_DIR)
    assert "CHANGELOG.md" not in entries
    if (MD_DIR / "CHANGELOG.md").exists():
        # Windows/macOS: the path lookup lies, the directory listing does not.
        assert "Changelog.md" in entries


def test_only_the_five_canonical_files_are_in_the_documentation_directory():
    assert set(os.listdir(MD_DIR)) == set(CANONICAL_DOCS)
    assert all((MD_DIR / name).is_file() for name in CANONICAL_DOCS)


def test_only_the_five_canonical_documents_are_tracked():
    tracked = subprocess.check_output(
        ["git", "ls-files", "--", "md-instructions"], cwd=REPO_ROOT, text=True)
    assert set(tracked.splitlines()) == {
        f"md-instructions/{name}" for name in CANONICAL_DOCS}


def test_the_local_only_workspace_files_are_ignored_and_never_tracked():
    """D-5: a public repository never carries the private AI Workspace files, not even briefly.

    Probed by name with ``--no-index``, so this holds in a fresh clone where none of them exists.
    """
    for probe in LOCAL_ONLY_WORKSPACE_PROBES:
        ignored = subprocess.run(["git", "check-ignore", "--no-index", "-q", "--", probe], cwd=REPO_ROOT)
        assert ignored.returncode == 0, f"{probe} must be gitignored (local-only workspace file)"
    tracked = subprocess.check_output(
        ["git", "ls-files", "--", *LOCAL_ONLY_WORKSPACE_ROOTS], cwd=REPO_ROOT, text=True)
    assert tracked == "", f"local-only workspace files are tracked: {tracked.split()}"


def test_the_feature_map_entrypoint_indexes_every_detailed_map_and_only_existing_ones():
    """Feature-Map.md is an index of files/dev-work/feature-map/, where the gate reads the maps; it holds no copy of them."""
    import re

    text = (MD_DIR / "Feature-Map.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"files/dev-work/feature-map/([A-Za-z0-9._-]+\.md)", text))
    on_disk = {path.name for path in FEATURE_MAP_DIR.glob("*.md")}
    assert listed == on_disk
    assert "files/dev-work/verification-gate/coverage.json" in text


def test_local_archives_and_the_retired_code_path_are_not_tracked():
    tracked = subprocess.check_output(
        ["git", "ls-files", "--", "files/Archives", "files/archived-code"],
        cwd=REPO_ROOT, text=True)
    assert not tracked
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", "--", "files/Archives/probe.txt"],
        cwd=REPO_ROOT, capture_output=True, text=True)
    assert ignored.returncode == 0


# --------------------------------------------------------------------------- #
# verify.py's own references
# --------------------------------------------------------------------------- #


def test_verify_py_points_at_the_canonical_changelog():
    verify = load_verify()
    assert verify.CHANGELOG.name == "Changelog.md"
    assert verify.BRIEFING.name == "Briefing.md"
    assert verify.CHANGELOG.is_file()


def test_verify_py_holds_no_stale_alias_as_a_real_string_value():
    """Only prose may still name the old spellings — never a string the gate uses.

    Docstrings are excluded deliberately: ``verify.py`` explains *why* the
    case-insensitive lookup was wrong, and that explanation is worth keeping.
    Everything else — constants, path fragments, messages — must be canonical.
    """
    import ast

    tree = ast.parse(GATE_PATH.read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docstrings.add(id(body[0].value))

    offending = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
        and node.value in ("CHANGELOG.md", "DECISIONS.md", "handoff.md")
    ]
    assert not offending, f"verify.py still uses stale document names: {offending}"


def test_verify_py_knows_the_same_contract_this_suite_does():
    verify = load_verify()
    assert verify.CANONICAL_DOCS == CANONICAL_DOCS


# --------------------------------------------------------------------------- #
# The gate accepts the real tree and rejects broken ones
# --------------------------------------------------------------------------- #


def test_the_gate_passes_against_the_real_repository():
    verify = load_verify()
    name, ok, detail = verify.check_doc_names()
    assert ok, detail


def test_the_gate_passes_a_healthy_temporary_tree(tmp_path):
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS)
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert ok, detail


@pytest.mark.parametrize("absent", CANONICAL_DOCS)
def test_the_gate_fails_when_a_canonical_document_is_missing(tmp_path, absent):
    verify = load_verify()
    md = build_md_tree(tmp_path, tuple(n for n in CANONICAL_DOCS if n != absent))
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "missing canonical file(s): " + absent in detail


def test_the_gate_fails_the_old_four_document_set(tmp_path):
    """The exact-four tree that was healthy before v0.8.2 Phase 0A now lacks Feature-Map.md."""
    verify = load_verify()
    md = build_md_tree(tmp_path, ("Briefing.md", "Changelog.md", "Decisions.md", "Handoff.md"))
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "Feature-Map.md" in detail


def test_the_gate_refuses_an_active_plan_in_the_documentation_directory(tmp_path):
    """Plans moved out of md-instructions/ (Phase 0A); the failure says where they belong."""
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS + ("Developer-Experience-Upgrade.md",))
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "unexpected entry(s): Developer-Experience-Upgrade.md" in detail
    assert "files/plans/" in detail


def test_the_gate_is_indifferent_to_plans_in_their_own_directory(tmp_path):
    """Any number of active plans may sit in files/plans/ beside a healthy md-instructions/."""
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS)
    plans = tmp_path / "files" / "plans"
    plans.mkdir(parents=True)
    for name in ("Developer-Experience-Upgrade.md", "Another-Plan.md", "Briefing.md"):
        (plans / name).write_text("# plan\n", encoding="utf-8")
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert ok, detail


def test_the_gate_fails_when_an_alias_replaces_a_canonical_document(tmp_path):
    """The exact case the stale verify.py reference hid: CHANGELOG.md, not Changelog.md."""
    verify = load_verify()
    md = build_md_tree(tmp_path, ("Briefing.md", "CHANGELOG.md", "Decisions.md", "Feature-Map.md", "Handoff.md"))
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "forbidden alias" in detail
    assert "CHANGELOG.md" in detail


@pytest.mark.parametrize("alias", ["handoff.md", "decisions.md", "briefing.md", "feature-map.md", "Feature-map.md",
                                   "FEATURE-MAP.md"])
def test_the_gate_fails_for_every_case_variant_alias(tmp_path, alias):
    verify = load_verify()
    canonical = next(n for n in CANONICAL_DOCS if n.lower() == alias.lower())
    names = tuple(n for n in CANONICAL_DOCS if n != canonical) + (alias,)
    md = build_md_tree(tmp_path, names)
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert alias in detail


@pytest.mark.parametrize("extra", ["notes.md", "0.6.6-ui-parity-hardening-release.md", "AGENTS.md", "FeatureMap.md"])
def test_the_gate_fails_for_an_extra_document(tmp_path, extra):
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS + (extra,))
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "unexpected entry" in detail
    assert extra in detail


@pytest.mark.parametrize("directory", ["don't-delete", "archive"])
def test_the_gate_fails_for_an_extra_directory(tmp_path, directory):
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS)
    (md / directory).mkdir()
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "unexpected entry" in detail
    assert directory in detail


def test_the_gate_fails_when_a_canonical_name_is_a_directory(tmp_path):
    verify = load_verify()
    md = build_md_tree(tmp_path, CANONICAL_DOCS[:-1])
    (md / "Handoff.md").mkdir()
    _name, ok, detail = verify.check_doc_names(md_dir=md)
    assert not ok
    assert "not a file" in detail and "Handoff.md" in detail


# --------------------------------------------------------------------------- #
# The committed configuration is part of the contract
# --------------------------------------------------------------------------- #


def test_the_committed_config_file_exists_in_files_config():
    """v0.9.0 P04-E moved it from the repository root; the loader, the gate and the packager name the same path."""
    from act.core import config, paths

    assert os.listdir(REPO_ROOT / "files" / "config") == ["config.toml"]
    assert "config.toml" not in os.listdir(REPO_ROOT)
    assert config.CONFIG_RELATIVE == "files/config/config.toml"
    verify = load_verify()
    assert verify.CONFIG_FILE == REPO_ROOT / config.CONFIG_RELATIVE
    spec = importlib.util.spec_from_file_location("_production_paths_contract", REPO_ROOT / "src/act/core/paths.py")
    production = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(production)
    assert production.CONFIG_FILE == REPO_ROOT / config.CONFIG_RELATIVE
    assert paths.CONFIG_FILE.relative_to(paths.REPO_ROOT).as_posix() == config.CONFIG_RELATIVE
    tracked = subprocess.run(["git", "ls-files", "--", "config.toml", "files/config"], cwd=REPO_ROOT,
                             capture_output=True, text=True, check=True).stdout.split()
    assert tracked == ["files/config/config.toml"]


def test_config_template_toml_is_not_the_projects_config():
    """The maintainer's unrelated root file must never become config.toml.

    Phase 6 names it in exactly one place — ``maintenance.PROTECTED_RELATIVE``,
    the list of paths a cleanup target may never be or contain. That is the
    opposite of using it, so the file is allowed to appear there and nowhere
    else; the assertions below pin it to that one list.
    """
    verify = load_verify()
    assert verify.CONFIG_FILE.name == "config.toml"
    maintenance_module = REPO_ROOT / "src" / "act" / "runtime" / "maintenance" / "maintenance.py"
    for path in [*production_python_files(REPO_ROOT / "src"), *RETAINED_SCRIPT_SOURCES]:
        text = path.read_text(encoding="utf-8")
        if path == maintenance_module:
            continue
        assert "config-template.toml" not in text, path

    from act.runtime.maintenance import maintenance

    assert "config-template.toml" in maintenance.PROTECTED_RELATIVE
    body = maintenance_module.read_text(encoding="utf-8")
    assert body.count("config-template.toml") == 1, "named once, as protected only"
    assert "tomllib" not in body and "open(" not in body


def test_the_config_gate_passes_against_the_committed_file():
    verify = load_verify()
    _name, ok, detail = verify.check_config()
    assert ok, detail


def test_the_config_gate_fails_an_invalid_committed_file(tmp_path):
    """The runtime tolerates a bad value; the repository gate must not."""
    verify = load_verify()
    root = tmp_path / "repo"
    (root / "src" / "act").mkdir(parents=True)
    (root / "src" / "act" / "__main__.py").write_text("#\n", encoding="utf-8")
    bad = root / "config.toml"
    bad.write_text(
        "[project]\n"
        'name = ""\n'
        '[logging]\n'
        "max_sessions = 0\n",
        encoding="utf-8",
    )
    _name, ok, detail = verify.check_config(config_file=bad, repo_root=root)
    assert not ok
    assert "project.name" in detail
    assert "logging.max_sessions" in detail


def test_the_config_gate_fails_a_missing_file(tmp_path):
    verify = load_verify()
    _name, ok, detail = verify.check_config(config_file=tmp_path / "nope.toml", repo_root=tmp_path)
    assert not ok
    assert "missing" in detail


def test_the_config_gate_fails_on_project_version_drift(tmp_path):
    verify = load_verify()
    root = tmp_path / "repo"
    (root / "src" / "act").mkdir(parents=True)
    (root / "src" / "act" / "__main__.py").write_text("#\n", encoding="utf-8")
    drifted = root / "config.toml"
    drifted.write_text('[project]\nversion = "9.9.9"\n', encoding="utf-8")
    _name, ok, detail = verify.check_config(config_file=drifted, repo_root=root)
    assert not ok
    assert "9.9.9" in detail


def test_the_config_gate_fails_malformed_toml(tmp_path):
    verify = load_verify()
    broken = tmp_path / "config.toml"
    broken.write_text("[project\nname = oops", encoding="utf-8")
    _name, ok, detail = verify.check_config(config_file=broken, repo_root=tmp_path)
    assert not ok
    assert "TOML" in detail


# --------------------------------------------------------------------------- #
# Phase 1 stayed inside its scope
# --------------------------------------------------------------------------- #


def test_the_application_version_is_unchanged():
    from act.core.version import VERSION

    # v0.8.2 Phase 7: the next shared Windows and macOS version after the published v0.8.1, set with config.toml
    # and the root pyproject.toml. This pins application identity; it does not assert publication.
    assert VERSION == "0.8.2"


def test_the_launcher_carries_no_cleanup_behaviour():
    """Phase 2 added Preferences; actual downloaded-data cleanup is Phase 6.

    This guard moved with the phase boundary rather than being deleted: the
    launcher may now name Preferences, but nothing in it may inventory, spawn,
    schedule or delete anything.
    """
    import ast

    source = (REPO_ROOT / "src" / "act" / "app" / "launcher.py").read_text(encoding="utf-8")
    assert "Preferences" in source, "Phase 2 owns the Preferences entry point"

    tree = ast.parse(source)
    defined = {n.name for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for phase_six in ("clear_downloaded_data", "run_cleanup", "schedule_cleanup",
                      "_cleanup", "delete_assets"):
        assert phase_six not in defined

    called = {n.func.attr for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    for destructive in ("rmtree", "unlink", "rmdir"):
        assert destructive not in called


def test_phase_one_added_no_output_run_reservation():
    """Run reservation, collision numbering and mirroring belong to Phase 3.

    Phase 1 may only *resolve* the output base; it must not reserve, number,
    create or mirror anything, and ``shared/paths.py`` must be untouched.
    """
    import ast

    src = REPO_ROOT / "src" / "act" / "core" / "config.py"
    tree = ast.parse(src.read_text(encoding="utf-8"))
    defined = {
        node.name for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for later_phase in ("reserve_run_dir", "next_run_dir", "plan_outputs", "mirror_relative"):
        assert later_phase not in defined

    called = {
        node.func.attr for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    # 'replace' is deliberately absent from this list: str.replace is legitimate.
    for filesystem_write in ("mkdir", "touch", "unlink", "rmtree", "write_text", "write_bytes"):
        assert filesystem_write not in called, "loading configuration must not write to disk"

    # The Phase 3 slug registry stays where it is and is not consumed yet.
    assert "TOOL_SLUGS" not in src.read_text(encoding="utf-8")
