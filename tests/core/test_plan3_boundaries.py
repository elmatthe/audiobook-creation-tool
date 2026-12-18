"""The Plan 3 boundary guards — v0.6.0 Drop 3, Phase 1 onward.

Plan 3 builds a reusable importing and job-control foundation and **adopts it
nowhere**. Production tools get it in Plans 4–8; until then the strongest thing
this drop can offer is proof that nothing changed. These are structural tests: they
read source with ``ast`` rather than running behaviour, so they keep holding as the
foundation grows through Phases 2–8.

They live in their own module rather than inside ``test_repository_contract.py`` so
Plan 2's repository contract stays exactly as it was approved, and so every guard a
later Plan 3 phase has to move sits in one obvious place.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest
from source_probe import RETAINED_SCRIPT_SOURCES, node_id, pre_move_id, retained_source_id

from source_probe import application_python_files

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
UNIVERSAL = REPO_ROOT / "src"
SHARED_SOURCE = {
    "book_workspace.py": "src/act/core/book_workspace.py",
    "book_workspace_ui.py": "src/act/ui/book_workspace_ui.py",
    "cancellation.py": "src/act/core/cancellation.py",
    "config.py": "src/act/core/config.py",
    "import_coordination.py": "src/act/core/importing/import_coordination.py",
    "import_ui.py": "src/act/ui/import_ui.py",  # v0.9.0 P05-F: the import side, out of job_ui.py
    "importing.py": "src/act/core/importing/importing.py",
    "job_control.py": "src/act/core/jobs.py",
    "job_reporting.py": "src/act/core/job_reporting.py",  # v0.9.0 P05-C: Phase 1's events and Phase 7, out of jobs.py
    "job_ui.py": "src/act/ui/job_ui.py",
    "logging_setup.py": "src/act/core/logging_setup.py",
    "main_thread.py": "src/act/ui/main_thread.py",  # v0.9.0 P05-F: the guard and the pump, out of job_ui.py
    "maintenance.py": "src/act/runtime/maintenance/maintenance.py",
    "metadata.py": "src/act/media/metadata.py",
    "numbering.py": "src/act/core/numbering.py",
    "output_paths.py": "src/act/core/output_paths.py",
    "paths.py": "src/act/core/paths.py",
    "release.py": "files/dev-tools/release.py",  # v0.9.0 P04-E (scripts/shared/release.py before)
    "ui_theme.py": "src/act/ui/theme.py",
    "widgets.py": "src/act/ui/widgets.py",  # v0.9.0 P05-F: the generic helpers, out of job_ui.py and ui_theme.py
}


def shared_source(name):
    return REPO_ROOT / SHARED_SOURCE[name]


def source_module(name):
    relative = SHARED_SOURCE[name + ".py"]
    return relative.removeprefix("src/").removesuffix(".py").replace("/", ".")
#: v0.9.0 P04-D: the suite is tests/ (helpers in support/, each test module in its area folder; files/tests/ before).
TESTS = REPO_ROOT / "tests"


def suite_file(name):
    """Where a suite file of this name lives below tests/ (names are unique there), or tests/<name> when none does."""
    found = sorted(TESTS.rglob(name))
    assert len(found) <= 1, found
    return found[0] if found else TESTS / name

#: The Tk-free core this drop owns. The adapters are deliberately **not** here: Phase 8
#: made them the ones allowed to import Tk, and every guard below that says "no Tk"
#: is precisely the guarantee they exist to keep true of everything else.
PLAN3_MODULES = ("importing.py", "job_control.py", "job_reporting.py", "import_coordination.py")

#: Phase 8's adapters. One module per §6.15 until v0.9.0 P05-F, which split it where its own two halves
#: never met: who may touch Tk and the one pump (``main_thread``), the import side, and the job side. Every
#: rule below that held for the one module holds for each of these.
ADAPTER_MODULES = ("main_thread.py", "import_ui.py", "job_ui.py")

#: The generic helpers the adapters share with every panel: not the foundation (the launcher and Preferences
#: use them too), but the part of them that was the adapter's keeps the adapter's rules.
WIDGETS_MODULE = "widgets.py"
ADAPTERS_AND_WIDGETS = ADAPTER_MODULES + (WIDGETS_MODULE,)

#: Every module this drop owns, adapters included.
ALL_PLAN3_MODULES = PLAN3_MODULES + ADAPTER_MODULES

PLAN3_MODULE_NAMES = ("importing", "job_control", "job_reporting", "import_coordination",
                      "main_thread", "import_ui", "job_ui")

#: The objects a module has to **construct** in order to be using the foundation
#: rather than merely knowing it exists. v0.6.1 Plan 4 Phase 11 added this so the
#: no-adoption guards can ask a structural question — "was one of these built?" —
#: instead of the textual one they used to ask.
PLAN3_ADOPTION_SURFACES = (
    "ImportedFileManager", "ImportCoordinator", "ImportPoller", "ImportAdapter",
    "MainThreadPump", "ImportedFileList", "ImportOptionsBar", "ImportStatusBar",
    "LockGroup", "JobController", "JobAdapter", "JobControlBar", "JobStatusView",
    "SummaryDetailsView", "JobReporter", "JobEventStream", "EtaEstimator",
    "ProgressTracker", "LoggerBridge",
)

#: The foundation's data types. Naming one of these is adoption too: a panel that
#: has never imported Plan 3 has no way to refer to them.
PLAN3_VOCABULARY = (
    "RunSnapshot", "RetryRequest", "FailureLog", "FailureRecord", "JobState",
    "JobEvent", "JobSnapshot", "RunResult", "ItemOutcome", "EventVerdict",
    "ImportedFileSnapshot", "ImportedFile", "SupportedTypeCatalog", "SupportedType",
    "ScanRequest", "ScanResult", "ImportTransaction", "ImportOutcome",
    "ImportOptions", "ImportRoot", "ImportCancellation",
)

#: The module that is pure *vocabulary and synchronous behaviour*. Phase 4 put its
#: thread and its queue in ``import_coordination.py``, and Phase 5 put its condition
#: in ``job_control.py``, precisely so this one keeps its approved proof that it
#: constructs no concurrency primitive at all — see the guards below.
PURE_VOCABULARY_MODULES = ("importing.py",)

#: Every production module that must remain unaware of Plan 3. The adapter is excluded
#: because composing the foundation is the one thing it is *for*; that it is still
#: adopted by nothing is proved separately, from the launcher and panel side.
PRODUCTION_SOURCES = tuple(
    path for path in [*application_python_files(UNIVERSAL), *RETAINED_SCRIPT_SOURCES]
    if path.name not in ALL_PLAN3_MODULES
)

PANELS = (
    "act/app/launcher.py",
    "act/features/tts/panel.py",
    "act/features/m4b_converter/panel.py",
    "act/features/mp3/panel.py",
    "act/features/m4b_maker/panel.py",
    "act/features/cover_image/panel.py",
    "act/features/m4b_metadata/panel.py",
)

#: The production modules that have **adopted** the Plan 3 foundation, and are
#: therefore excluded from the two no-adoption guards below.
#:
#: Plan 3 shipped the foundation adopted by nothing, and these guards proved it.
#: Plan 4 adopts it, one panel at a time, so the guards are **narrowed** to the
#: modules that have not adopted yet rather than deleted or weakened — every
#: other panel and every other module in ``scripts/`` is still held to
#: exactly the boundary Plan 3 approved.
#:
#: v0.6.1 Plan 4 Phase 2 added the Cover panel and Phase 6 added the TTS panel,
#: which is the phase that actually makes TTS the second production adopter. Plan 4
#: Phase 11 owns what is left of this migration — replacing the substring mechanism
#: in ``test_tool_output_integration`` — so nothing else belongs here yet. Adding a
#: name to this tuple is the only way a module can start using the foundation,
#: and ``test_exactly_these_production_modules_have_adopted_the_foundation``
#: pins the tuple against the tree so it cannot drift.
ADOPTED = ("act/features/cover_image/panel.py", "act/features/tts/panel.py",
            "act/features/m4b_converter/panel.py", "act/features/m4b_converter/destinations.py",
            "act/features/m4b_converter/plan.py", "act/core/book_workspace.py",
            "act/ui/book_workspace_ui.py", "act/features/mp3/workflow.py",
            "act/features/mp3/panel.py", "act/features/mp3/plan.py",
            "act/features/mp3/processing.py", "act/features/m4b_maker/workflow.py",
            "act/features/m4b_maker/plan.py", "act/features/m4b_maker/batch.py",
            "act/ui/artwork_picker.py", "act/features/m4b_maker/panel.py",
            "act/features/m4b_metadata/workflow.py", "act/features/m4b_metadata/plan.py",
            "act/features/m4b_metadata/batch.py", "act/features/m4b_metadata/panel.py",
            "act/features/cover_image/plan.py", "act/features/cover_image/processing.py",
            "act/features/cover_image/browser.py", "act/features/mp3/attempt.py",
            # v0.9.0 P06-C: the Maker's preparation worker (what a Build press froze, the destination it reserves, the plan of every Book).
            "act/features/m4b_maker/preparation.py",
            # v0.9.0 P06-D: the Converter's worker side of a run (preflight, the attempt, its settlement), out of its panel.
            "act/features/m4b_converter/worker.py",
            # v0.9.0 P06-E: the Editor's preparation worker (what an action press froze, the run it reserves, the plan of every Book).
            "act/features/m4b_metadata/preparation.py",
            # v0.9.0 P06-F: TTS's plan (it builds the tool's ``SupportedTypeCatalog``) and its run worker (``worker.py``: the run's
            # ``JobController`` hand-off, ``JobReporter`` events and ``RunResult`` settlement), out of its panel.
            "act/features/tts/plan.py", "act/features/tts/worker.py")
#: The adopters that are result-side engines: they settle a run from the foundation's own records and build no controller.
RESULT_SIDE = ("act/features/mp3/processing.py", "act/features/cover_image/processing.py")
#: v0.9.0 P06-B: the worker side of a tool's run. It drives the controller the panel built and builds none of its own.
#: v0.9.0 P06-F: TTS's run worker is one too.
WORKER_SIDE = ("act/features/mp3/attempt.py", "act/features/m4b_converter/worker.py", "act/features/tts/worker.py")


def relative_name(path: Path) -> str:
    if path.is_relative_to(UNIVERSAL):
        return path.relative_to(UNIVERSAL).as_posix()
    return retained_source_id(path)  # v0.9.0 P04-E: two of them moved to files/dev-tools/, their ids did not


#: Everything still required to know nothing of Plan 3.
FOUNDATION = {shared_source(name) for name in ALL_PLAN3_MODULES}
UNADOPTED_SOURCES = tuple(
    path for path in PRODUCTION_SOURCES if path not in FOUNDATION and relative_name(path) not in set(ADOPTED))
UNADOPTED_PANELS = tuple(entry for entry in PANELS if entry not in set(ADOPTED))


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def imported_names(tree: ast.Module) -> set[str]:
    """Every module named by an ``import`` or ``from ... import`` statement."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names.add(module)
            for alias in node.names:
                names.add(f"{module}.{alias.name}" if module else alias.name)
    return names


def referenced_names(tree: ast.Module) -> set[str]:
    """Every identifier the module actually *names in code*.

    ``ast.Name`` ids and ``ast.Attribute`` attrs only, so a comment, a docstring
    or any other string literal contributes nothing — which is precisely the
    property the substring guards this replaced did not have.
    """
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
    return names


def called_attributes(tree: ast.Module) -> set[str]:
    return {
        node.func.attr for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }


def called_bare_names(tree: ast.Module) -> set[str]:
    return {
        node.func.id for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }


def defined_names(tree: ast.Module) -> set[str]:
    return {
        node.name for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }


def constructed_names(tree: ast.Module) -> set[str]:
    """Every callee of a ``Call``, whether written bare or through an attribute."""
    return called_bare_names(tree) | called_attributes(tree)


def imports_the_plan3_foundation(tree: ast.Module) -> bool:
    """Whether this module imports any Plan 3 module, in any import spelling."""
    modules = imported_names(tree)
    return any(
        source_module(plan3) in modules
        or any(entry.startswith(source_module(plan3) + ".") for entry in modules)
        or plan3 in modules
        for plan3 in PLAN3_MODULE_NAMES
    )


def assert_no_plan3_adoption(tree: ast.Module, label: str) -> None:
    """The one structural no-adoption proof, shared by every guard that needs it.

    v0.6.1 Plan 4 Phase 11 introduced this. Adoption can arrive three ways, and
    each is checked as an ``ast`` node kind rather than as text:

    * an **import** — an ``Import`` / ``ImportFrom`` naming a Plan 3 module, in
      any spelling including a bare one;
    * a **reference** — a ``Name`` or ``Attribute`` naming a Plan 3 module or one
      of its types;
    * a **construction** — a ``Call`` whose callee is one of the adoption
      surfaces.

    A module that passes all three has not adopted the foundation, whatever its
    comments, docstrings or button labels happen to say. That last clause is the
    whole point of the migration: UI wording is not evidence either way, and the
    guards that used to read for it were answering a question nobody asked.
    """
    modules = imported_names(tree)
    for plan3 in PLAN3_MODULE_NAMES:
        assert source_module(plan3) not in modules, (label, plan3)
        assert not any(
            entry.startswith(source_module(plan3) + ".") for entry in modules), (label, plan3)
        assert plan3 not in modules, (label, f"bare import {plan3}")

    referenced = referenced_names(tree)
    for plan3 in PLAN3_MODULE_NAMES:
        assert plan3 not in referenced, (label, f"names the module {plan3}")
    named = referenced & set(PLAN3_VOCABULARY + PLAN3_ADOPTION_SURFACES)
    assert not named, (label, sorted(named))

    built = constructed_names(tree) & set(PLAN3_ADOPTION_SURFACES)
    assert not built, (label, sorted(built))


@pytest.fixture(scope="module")
def plan3_trees() -> dict[str, ast.Module]:
    return {name: parse(shared_source(name)) for name in PLAN3_MODULES}


# --------------------------------------------------------------------------- #
# The pure modules stay pure
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", PLAN3_MODULES)
def test_a_plan3_module_imports_no_tk(plan3_trees, name):
    """§5.1: the platform-neutral core must be testable with no display at all."""
    for module in imported_names(plan3_trees[name]):
        assert "tkinter" not in module.lower(), (name, module)
    text = (shared_source(name)).read_text(encoding="utf-8")
    for forbidden in ("tkinter", "ttk.", "tk.Tk", "StringVar", "BooleanVar", ".after("):
        assert forbidden not in text, (name, forbidden)


#: Concurrency primitives a *vocabulary* module has no business constructing.
#: ``Lock`` is absent on purpose — see the test below it.
_CONCURRENCY_CONSTRUCTORS = (
    "Thread", "Timer", "Queue", "SimpleQueue", "LifoQueue", "PriorityQueue",
    "Condition", "Event", "Semaphore", "BoundedSemaphore", "Barrier",
    "ThreadPoolExecutor", "ProcessPoolExecutor", "Pool", "Process",
)


@pytest.mark.parametrize("name", PURE_VOCABULARY_MODULES)
def test_a_plan3_module_starts_no_worker_and_owns_no_queue(plan3_trees, name):
    """Threads, queues and polling live in the coordinator, never in the vocabulary.

    Phase 4 could have folded its worker into ``importing.py``. Keeping it out is what
    lets this guard survive unchanged: the value objects, the traversal core and the
    imported-file manager are still provably free of concurrency, so anything that
    later grows a thread has to do it somewhere this test is watching.
    """
    tree = plan3_trees[name]
    for module in imported_names(tree):
        assert module.split(".")[0] not in {"queue", "asyncio", "concurrent", "multiprocessing"}, (
            name, module)
    constructed = called_attributes(tree) | called_bare_names(tree)
    for primitive in _CONCURRENCY_CONSTRUCTORS:
        assert primitive not in constructed, (name, primitive)


def test_the_only_threading_use_in_the_vocabulary_is_a_lock_for_identifiers():
    """``IdFactory`` needs a lock. A lock is not concurrency; a thread is."""
    text = (shared_source("importing.py")).read_text(encoding="utf-8")
    assert "threading.Lock()" in text
    assert text.count("threading.") == 1, "threading is used for exactly one lock"


def test_the_job_controller_owns_one_condition_and_starts_nothing():
    """Phase 5's whole concurrency budget, pinned so it cannot quietly grow.

    A controller coordinates a worker; it never *is* one. One condition guards its
    own state and there is nothing else — no thread, no queue, no executor, no
    timer, and no second lock that could give two acquisition orders a chance to
    disagree.

    Phase 7 added exactly one more lock, and it belongs to ``JobReporter``'s sequence
    counter (in ``job_reporting.py`` since v0.9.0 P05-C) rather than to the controller.
    The counts below are therefore checked *per class*, over both modules: the
    controller's budget is still one condition and the one lock inside it, and the
    reporter's is one plain lock over an integer.
    """
    sources = {}
    for name in ("job_control.py", "job_reporting.py"):
        tree = parse(shared_source(name))
        modules = imported_names(tree)
        for forbidden in ("asyncio", "concurrent", "multiprocessing", "queue", "sched"):
            assert forbidden not in {entry.split(".")[0] for entry in modules}, forbidden

        constructed = called_attributes(tree) | called_bare_names(tree)
        for primitive in ("Thread", "Timer", "Queue", "SimpleQueue", "LifoQueue",
                          "PriorityQueue", "Semaphore", "BoundedSemaphore", "Barrier",
                          "ThreadPoolExecutor", "ProcessPoolExecutor", "Pool", "Process",
                          "Event"):
            assert primitive not in constructed, primitive

        text = (shared_source(name)).read_text(encoding="utf-8")
        sources.update({
            node.name: ast.get_source_segment(text, node)
            for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
        })

    controller = sources["JobController"]
    assert controller.count("threading.Condition(") == 1, "exactly one condition"
    assert controller.count("threading.Lock()") == 1, "and exactly one lock, inside it"
    # A plain ``Lock``, not the default ``RLock``: re-entering from a listener must
    # deadlock a test rather than quietly succeed.
    assert "threading.Condition(threading.Lock())" in controller

    reporter = sources["JobReporter"]
    assert reporter.count("threading.Lock()") == 1, "one lock, over the counter"
    assert "Condition" not in reporter, "numbering needs no one to wait on it"

    holders = {
        name for name, source in sources.items() if "threading.Lock()" in source}
    assert holders == {"JobController", "JobReporter"}, holders


def test_the_reporter_calls_no_user_code_while_holding_its_lock():
    """§5.4, checked where Phase 7 could most easily have broken it.

    The clock and the publisher both belong to the caller. Neither may be invoked
    inside the ``with self._lock`` block, because a lock held across somebody else's
    code is how a reporting call ends up deadlocking a conversion.
    """
    tree = parse(shared_source("job_reporting.py"))
    emit = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_emit")
    guarded = [node for node in ast.walk(emit) if isinstance(node, ast.With)]
    assert len(guarded) == 1, "one guarded region"
    inside = {
        call.func.attr for call in ast.walk(guarded[0])
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
    }
    for user_code in ("_clock", "_publish"):
        assert user_code not in inside, user_code


def test_the_pause_wait_is_a_condition_wait_and_never_a_sleep():
    """§6.10: "waits on a condition without busy-spinning" — checked in the source."""
    text = (shared_source("job_control.py")).read_text(encoding="utf-8")
    assert "self._condition.wait()" in text
    assert "notify_all()" in text

    tree = parse(shared_source("job_control.py"))
    # Checked as *calls*, not as substrings: the prose is entitled to say the word
    # "sleep" while explaining that nothing here does it.
    called = called_attributes(tree) | called_bare_names(tree)
    for busy in ("sleep", "monotonic", "perf_counter", "time"):
        assert busy not in called, busy
    assert "time" not in {entry.split(".")[0] for entry in imported_names(tree)}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "wait"):
            assert not node.args and not node.keywords, (
                "a timeout on the pause wait would be a poll wearing a condition's hat")


#: Calls that would either change something or follow a link. Neither Plan 3 module
#: may make any of these, in any phase.
_FORBIDDEN_FILESYSTEM_CALLS = (
    # writing, in any form
    "mkdir", "makedirs", "touch", "unlink", "rmdir", "rmtree", "remove",
    "write_text", "write_bytes", "copy", "copy2", "copytree", "move", "rename",
    "chmod", "chown", "utime", "truncate", "symlink", "link", "mkfifo",
    # reading contents rather than metadata
    "read_text", "read_bytes",
    # following, or asking a question that follows
    "resolve", "realpath", "samefile", "readlink",
    "stat", "exists", "is_file", "is_dir", "is_symlink", "is_mount",
    # bulk traversal helpers this drop deliberately does not use
    "walk", "iterdir", "glob", "rglob", "listdir",
)


def test_the_coordinator_owns_exactly_one_worker_and_one_queue():
    """Phase 4's whole concurrency budget, pinned so it cannot quietly grow.

    One thread factory, one queue, and the locks behind the cancellation flag and the
    progress gate. No executor, no pool, no second queue, no timer, and no ``asyncio``
    loop hiding behind an import.
    """
    tree = parse(shared_source("import_coordination.py"))
    modules = imported_names(tree)
    for forbidden in ("asyncio", "concurrent", "multiprocessing", "subprocess", "sched"):
        assert forbidden not in {entry.split(".")[0] for entry in modules}, forbidden

    constructed = called_attributes(tree) | called_bare_names(tree)
    for primitive in ("Timer", "ThreadPoolExecutor", "ProcessPoolExecutor", "Pool",
                      "Process", "Queue", "LifoQueue", "PriorityQueue", "Semaphore",
                      "BoundedSemaphore", "Barrier", "Condition"):
        assert primitive not in constructed, primitive

    text = (shared_source("import_coordination.py")).read_text(encoding="utf-8")
    assert text.count("threading.Thread(") == 1, "exactly one place creates a worker"
    assert text.count("queue.SimpleQueue()") == 1, "exactly one queue"
    assert ".daemon = " not in text, "the daemon flag is set at construction or not at all"


def test_the_coordinator_touches_no_filesystem_at_all():
    """It coordinates the scanner; it never becomes one.

    Every filesystem verb in this drop belongs to ``importing.py``, where the fail-
    closed rules live. ``Path.home()`` is the single exception and reads an
    environment variable rather than a disk — it classifies a broad root without
    scanning to decide, exactly as §6.7 requires.
    """
    tree = parse(shared_source("import_coordination.py"))
    attributes = called_attributes(tree)
    for forbidden in _FORBIDDEN_FILESYSTEM_CALLS + ("scandir", "lstat"):
        assert forbidden not in attributes, forbidden
    assert "open" not in called_bare_names(tree)
    assert attributes & {"home"} == {"home"}, "the one lexical exception is still there"


def test_import_cancellation_cannot_reach_the_processing_controller():
    """The mandatory Phase 4 isolation gate, proved structurally.

    ``Cancel Import`` may not invoke, share, mutate, wrap or replace the processing
    job's controller. The coordinator does not import that module at all, so there is
    nothing for it to reach — and the module it would have had to touch is byte-for-
    byte the one Plan 2 approved.
    """
    tree = parse(shared_source("import_coordination.py"))
    modules = imported_names(tree)
    assert not any("cancellation" in entry for entry in modules), modules

    assert not any(entry.startswith("act.core.jobs") for entry in modules), modules

    text = (shared_source("import_coordination.py")).read_text(encoding="utf-8")
    for processing_concept in (
        "ConversionCancelled", "raise_if_cancelled", "JobState(", "JobController",
    ):
        assert processing_concept not in text, processing_concept

    # And the import-scoped primitive is genuinely its own: a plain Event, created per
    # operation, with no reset that could let a stale cancellation stop a fresh import.
    from act.core.importing.import_coordination import ImportCancellation

    first, second = ImportCancellation(), ImportCancellation()
    first.request()
    assert first.requested and not second.requested
    assert not hasattr(first, "reset")


def test_the_worker_never_had_a_manager_to_mutate():
    """Ownership as a property of the code, not a rule someone has to remember.

    ``_run_scan`` is a module-level function: everything it can see is a parameter,
    none of those parameters is the manager, and nothing in its body calls a mutation.
    """
    tree = parse(shared_source("import_coordination.py"))
    worker = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_run_scan")

    parameters = {
        argument.arg
        for group in (worker.args.args, worker.args.kwonlyargs, worker.args.posonlyargs)
        for argument in group
    }
    assert "manager" not in parameters
    assert not any("manager" in name for name in parameters), parameters

    called = {
        node.func.attr for node in ast.walk(worker)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    for mutation in ("commit", "plan", "recompute", "remove_selected", "clear",
                     "move_selected_up", "move_selected_down", "select",
                     "clear_selection", "advance", "pump", "confirm_pending",
                     "decline_pending", "close"):
        assert mutation not in called, mutation

    for name in ast.walk(worker):
        if isinstance(name, ast.Name):
            assert "manager" not in name.id.lower(), name.id


def test_only_the_commit_helper_appends_to_the_manager():
    """One door into the list, so every unhappy path is one that never reaches it."""
    text = (shared_source("import_coordination.py")).read_text(encoding="utf-8")
    assert text.count("self._manager.commit(") == 2, (
        "the first attempt and the single recomputed retry, and nothing else")
    assert text.count("self._manager.plan(") == 1
    assert text.count("self._manager.recompute(") == 1
    tree = parse(shared_source("import_coordination.py"))
    committing = {
        node.name for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and any(
            isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
            and call.func.attr == "commit"
            for call in ast.walk(node))
    }
    assert committing == {"_commit"}, committing


def test_the_coordinator_depends_on_importing_and_not_the_other_way_round():
    coordination = imported_names(parse(shared_source("import_coordination.py")))
    importing = imported_names(parse(shared_source("importing.py")))
    job_control = imported_names(parse(shared_source("job_control.py")))
    assert any(entry.startswith("act.core.importing.importing") for entry in coordination)
    job_reporting = imported_names(parse(shared_source("job_reporting.py")))
    for consumer in (importing, job_control, job_reporting):
        assert not any("import_coordination" in entry for entry in consumer)


def test_job_control_touches_no_filesystem_at_all():
    """The job vocabulary never had a reason to look at a disk, and still has none."""
    for name in ("job_control.py", "job_reporting.py"):
        tree = parse(shared_source(name))
        attributes = called_attributes(tree)
        for forbidden in _FORBIDDEN_FILESYSTEM_CALLS + ("scandir", "lstat"):
            assert forbidden not in attributes, (name, forbidden)
        assert "open" not in called_bare_names(tree), name


def test_the_scanner_reads_metadata_and_can_never_write_or_follow():
    """Phase 2 gave ``importing`` exactly two filesystem verbs, and no more.

    ``scandir`` and ``lstat`` are the whole budget: both are read-only and neither
    follows a link. Every write, every content read and every following call stays
    forbidden — ``resolve`` and ``stat`` especially, because those are the two that
    would quietly walk through a junction.
    """
    tree = parse(shared_source("importing.py"))
    attributes = called_attributes(tree)
    for forbidden in _FORBIDDEN_FILESYSTEM_CALLS:
        assert forbidden not in attributes, forbidden
    assert "open" not in called_bare_names(tree)

    filesystem_verbs = {"scandir", "lstat"} & attributes
    assert filesystem_verbs == {"scandir", "lstat"}, \
        "the traversal core is expected to use exactly these two"

    text = (shared_source("importing.py")).read_text(encoding="utf-8")
    assert "follow_symlinks=True" not in text
    assert ".resolve()" not in text


@pytest.mark.parametrize("name", PLAN3_MODULES)
def test_a_plan3_module_reimplements_no_plan2_service(plan3_trees, name):
    """§5.2: extend the existing services, never grow a parallel one."""
    tree = plan3_trees[name]
    modules = imported_names(tree)
    forbidden_modules = [
        "tomllib", "subprocess", "logging", "shutil", "socket", "urllib", "http",
        "act.core.output_paths", "act.core.settings", "act.ui.preferences",
        "act.runtime.maintenance.cleanup_state", "act.runtime.maintenance.cleanup_worker",
        "scripts.shared.release", "release", "act.runtime.process.subprocess_utils",
        "act.ui.theme", "act.media.ffmpeg.utils", "act.media.metadata", "act.runtime.bootstrap",
        "act.media.m4b.tags", "act.media.m4b.chapter_titles",
    ]
    if name != "job_reporting.py":
        # §8's Phase 7 task 2 directs the reporting module to bridge technical events into
        # ``logging_setup.get_logger()``. *Using* the one session logger is the
        # opposite of reimplementing it — which is why the stdlib ``logging`` import
        # stays forbidden above for every module including this one, and why the
        # guard below pins what the bridge is allowed to do with it.
        forbidden_modules.append("act.core.logging_setup")
    if name != "importing.py":
        # Phase 2 gave the scanner one narrow, sanctioned edge to maintenance; the
        # test below pins it to exactly ``is_link``.
        forbidden_modules.append("act.runtime.maintenance.maintenance")
    for forbidden in forbidden_modules:
        assert not any(entry == forbidden or entry.startswith(forbidden + ".")
                       for entry in modules), (name, forbidden)

    defined = defined_names(tree)
    for owned_elsewhere in (
        "load", "reload", "invalidate", "get_effective", "default_output_base",
        "reserve_run_directory", "ensure_output_base", "destination_hint",
        "plan_flat", "plan_mirrored", "plan_multi_root", "sanitize_component",
        "DestinationPlanner", "RunReservation", "get_logger", "run", "popen",
        "check_output", "is_link", "authorized_target", "ConversionCancelled",
        "raise_if_cancelled", "ProgressIndicator",
    ):
        assert owned_elsewhere not in defined, (name, owned_elsewhere)


def test_the_scanner_borrows_exactly_one_name_for_the_link_rule():
    """The sanctioned edge, and nothing wider.

    The active drop directed Phase 2 to reuse the cleanup module's ``is_link`` rather
    than grow a second link classifier — a junction reports ``is_symlink() == False``,
    so a naive check would fail open on the exact case that matters most. v0.9.0 P05-D
    moved that one rule to ``act.core.links`` (core must not reach into the runtime
    layer for it); the edge is still one borrowed function, and nothing of the cleanup
    module may leak into the importer.
    """
    tree = parse(shared_source("importing.py"))
    borrowed = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "") == "act.core.links":
            borrowed |= {alias.name for alias in node.names}
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or "").endswith("maintenance"), "the importer imports nothing of the cleanup module"
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.endswith(("maintenance", "links")), \
                    "import the one function, not a whole module"
    assert borrowed == {"is_link"}, borrowed

    text = (shared_source("importing.py")).read_text(encoding="utf-8")
    for cleanup_concept in (
        "authorized_target", "compiled_target", "inventory", "estimate_size",
        "PROTECTED_RELATIVE", "ASSET_IDS", "CleanupRequest", "asset(",
    ):
        assert cleanup_concept not in text, cleanup_concept


def test_maintenance_itself_was_not_refactored_for_the_importer():
    """Reuse, not rearrangement. ``is_link`` keeps its shape and its one caller set.

    v0.9.0 P05-D: its private ``_is_link`` is now the one core rule (``act.core.links``), imported, not a copy.
    """
    tree = parse(shared_source("maintenance.py"))
    defined = defined_names(tree)
    for name in ("is_link", "authorized_target", "inventory", "estimate_size"):
        assert name in defined, name
    assert "_is_link" not in defined, "no second copy of the link rule"
    rule = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module == "act.core.links"]
    assert [(alias.name, alias.asname) for node in rule for alias in node.names] == [("is_link", "_is_link")]
    modules = imported_names(tree)
    for plan3 in PLAN3_MODULE_NAMES:
        assert not any(entry.endswith(plan3) for entry in modules), plan3
    # Its own standing guarantee, checked from this side too: the module that the
    # importer now borrows from still imports nothing that could delete anything.
    # (``test_maintenance.py`` owns the full version of this contract.)
    for destructive in ("shutil", "subprocess"):
        assert destructive not in modules, destructive


def test_configuration_is_consumed_not_rebuilt():
    """A captured ``EffectiveConfig`` is carried; no second loader exists."""
    text = (shared_source("importing.py")).read_text(encoding="utf-8")
    assert "from act.core import config as _config" in text
    assert "EffectiveConfig" in text
    assert "tomllib" not in text


def test_the_dependency_between_config_and_importing_runs_one_way():
    """The same rule ``logging_setup`` follows: config must not learn about us."""
    config_modules = imported_names(parse(shared_source("config.py")))
    for name in PLAN3_MODULE_NAMES:
        assert not any(entry.endswith(name) for entry in config_modules), name


def test_job_control_depends_on_importing_and_not_the_other_way_round():
    job = imported_names(parse(shared_source("job_control.py")))
    imports = imported_names(parse(shared_source("importing.py")))
    assert any(entry.startswith("act.core.importing.importing") for entry in job)
    assert not any("act.core.job" in entry for entry in imports)


def test_reporting_depends_on_the_run_and_never_the_other_way_round():
    """v0.9.0 P05-C: what a run *is* knows nothing of what is said about it, and needs no session logger."""
    run = imported_names(parse(shared_source("job_control.py")))
    reporting = imported_names(parse(shared_source("job_reporting.py")))
    assert "act.core.jobs" in reporting and "act.core.logging_setup" in reporting
    assert not any("job_reporting" in entry or "logging_setup" in entry for entry in run), run
    # It reads a run's states and snapshots; it is never handed the object that moves them.
    assert "act.core.jobs.JobController" not in reporting
    assert "JobController" not in referenced_names(parse(shared_source("job_reporting.py")))


# --------------------------------------------------------------------------- #
# Nothing in production adopts Plan 3
# --------------------------------------------------------------------------- #


def test_exactly_these_twenty_four_production_modules_are_authorized_to_adopt():
    """``ADOPTED`` is the whole authorization, stated once and pinned here.

    Phase 11 stated it as its own assertion rather than leaving it implicit in a
    tuple literal, because every guard below narrows itself by this set. Widening
    it is how a further adopter would hide, so widening it has to fail a test
    whose name says what it is protecting.

    v0.6.2 Plan 5 Phase 7B added the **third** adopter deliberately: the M4B
    Converter now composes the shared importer, so the shared
    ``ImportedFileManager`` is its only input authority. That is an adoption of
    the Plan 3 *foundation* and not a Plan 1 visual conversion — the panel stays
    classic and appears in ``UNCONVERTED_PANELS`` exactly as before.

    Phase 8 adds the **fourth**, and it is not a panel at all:
    ``m4b/converter/m4b_destinations.py`` is the Converter's own output-planning
    bridge, so it necessarily reads ``ImportedFile`` provenance and consults
    ``planning_groups``. It is listed here for the same reason the panel is —
    the guard measures the tree, so an adopter that is not declared fails.

    Phase 10 adds the **fifth**, and it is not a panel either:
    ``m4b/converter/m4b_plan.py`` assembles the run's immutable conversion plan,
    so it reads each occurrence's identity, source root and root-relative
    path to decide where that book's outputs go. It consumes the foundation
    and defines none of it, which is what the guards below measure.

    v0.6.3 Plan 6 Phase 1 adds the **sixth**, and it is the first that is neither a
    panel nor a tool module: ``shared/book_workspace.py`` is the multi-book data
    layer, so it necessarily names ``IdFactory``, ``Revision``,
    ``ImportedFileSnapshot`` and ``freeze_options`` — reusing the one identifier
    factory, the one revision stamp, the one file-list type and the one deep-freeze
    instead of growing a second of each. It defines none of them, which is exactly
    what ``test_the_adopting_panel_composes_the_foundation_and_reimplements_none_of_it``
    measures, and ``tests/core/test_plan6_boundaries.py`` holds it to the rest of
    its own boundaries. **This entry authorises that one module and nothing else:**
    Plan 6's ``shared/numbering.py`` (Phase 6) and ``shared/book_workspace_ui.py``
    (Phase 8) did not exist yet when that was written, and whether either needed
    declaring was left to this guard measuring the tree rather than assumed in
    advance. Both answers are now in: **numbering did not**, because the promoted
    allocator imports nothing but ``dataclasses``, and it is deliberately absent
    below.

    v0.6.3 Plan 6 Phase 8 adds the **seventh**: ``shared/book_workspace_ui.py`` is
    the one Plan 6 Tk adapter, so it necessarily names ``MainThreadGuard``,
    ``LockGroup``, ``style_name`` and ``ControlKind`` — reusing the one thread
    guard, the one lock contract and the one style lookup instead of growing a
    second of each. It defines none of them, and it recreates none of the Plan 3
    widgets: ``tests/ui/test_book_workspace_ui.py`` holds it to that, and
    ``test_the_adopting_panel_composes_the_foundation_and_reimplements_none_of_it``
    measures it here. **This entry authorises that one module and nothing else** —
    the manual harness is not production and is not listed.

    v0.6.3 focused MP3 plan Phase 3 adds the **eighth**: ``mp3/mp3_workflow.py``
    is the MP3 Tool's pure model — the MP3 ``SupportedTypeCatalog``, folder-to-Book
    and Add-Files projection over the Plan 6 workspace, source ID3 observation and
    the title/number/time contracts. It names ``ImportedFile``,
    ``ImportedFileSnapshot``, ``SupportedType`` and ``IdFactory`` because those are
    the importer's own values and a second spelling of any of them would be a
    second importer. It builds no manager, coordinator, controller or widget, and
    ``tests/features/mp3/test_mp3_workflow.py`` holds it to that.

    v0.6.3 focused MP3 plan Phase 4 adds the **ninth**, and it is the panel:
    ``mp3/mp3_tool.py`` is redesigned as the first production adopter of
    the Plan 6 workspace — the shared ``BookNavigator`` and
    ``SharedMetadataSurface``, the Phase 3 model, and the Plan 3
    ``ImportCoordinator`` / ``ImportedFileManager`` / job-control shells, exactly
    as the Converter, Cover and TTS panels compose the importer. It is the one
    supersession the focused plan records; **M4B Maker and the M4B Metadata
    Editor stay unadopted and are still checked below.**

    v0.6.3 focused MP3 plan Phase 5 adds the **tenth**: ``mp3/mp3_plan.py``
    freezes one operation into an immutable run plan — one shared reservation,
    the Plan 6 capture and its exact ``RunSnapshot`` per Book, every name and
    destination — and names ``IdFactory``, ``ImportOptions`` and
    ``SupportedTypeCatalog`` only to hand them to that capture. It is the MP3
    counterpart of the Converter's ``m4b_plan.py`` and, like it, builds no
    manager, coordinator, controller or widget.

    v0.6.3 focused MP3 plan Phase 7 adds the **eleventh**:
    ``mp3/mp3_processing.py`` is the Write ID3 engine. It settles every
    Book into the foundation's own ``RunResult`` from ``FailureRecord`` values
    keyed by the real occurrence id — which is exactly what Plan 6's
    ``WorkspaceRunResult`` and ``retry_failed_books`` consume — so it names
    ``act.core.jobs`` and nothing else of Plan 3: no importer, no
    controller, no adapter. The composition guard below asks that of it
    positively as a result-side adopter.

    v0.6.4 Phase 2 adds the **twelfth**: ``m4b/maker/m4b_maker_workflow.py`` is
    the M4B Maker's pure model — the Maker ``SupportedTypeCatalog``, folder-to-Book
    and Add-Files projection over the Plan 6 workspace, the Maker's own chapter
    title, Silence and Start Part contracts, and the Decision 51A naming inputs.
    Like ``mp3_workflow`` it names ``ImportedFile``, ``ImportedFileSnapshot``,
    ``SupportedType``, ``IdFactory`` and ``natural_key`` because those are the
    importer's own values and a second spelling of any of them would be a second
    importer. It builds no manager, coordinator, controller or widget, observes
    no source tags, and ``tests/features/m4b_maker/test_m4b_maker_workflow.py`` holds it to
    that. **The Maker panel itself is still unadopted and still checked below.**

    v0.6.4 Phase 3 adds the **thirteenth**: ``m4b/maker/m4b_maker_plan.py``
    freezes one Maker operation into an immutable run plan — one shared
    destination (a reserved run or a validated custom folder), the Plan 6
    capture and its exact ``RunSnapshot`` per Book, every name and path — and
    names ``IdFactory``, ``ImportOptions`` and ``SupportedTypeCatalog`` only to
    hand them to that capture, and ``RunSnapshot`` only as the type it carries.
    It is the Maker counterpart of ``mp3_plan.py`` and, like it, builds no
    manager, coordinator, controller or widget; ``tests/features/m4b_maker/test_m4b_maker_plan.py``
    holds it to that. **The Maker panel is still unadopted and still checked.**

    v0.6.4 Phase 5 adds the **fourteenth**: ``m4b/maker/m4b_maker_batch.py``
    runs one frozen Maker plan through the shared job architecture — one
    ``JobController`` and one ``JobReporter`` per batch attempt, the Plan 3
    ``RunResult`` / ``FailureRecord`` vocabulary per Book, the Plan 6
    ``WorkspaceRunResult`` and ``retry_failed_books``, and the shared
    ``SuccessNumbers`` allocator — and names ``IdFactory`` only to mint the run
    id. It is the Maker's Tk-free counterpart of the orchestration the MP3 Tool
    keeps in its panel; it starts no thread, defines no controller, adapter or
    widget, and ``tests/features/m4b_maker/test_m4b_maker_batch.py`` holds it to that.
    **The Maker panel is still unadopted and still checked.**

    v0.6.4 Phase 6 adds the **fifteenth and sixteenth**:
    ``artwork/m4b_artwork_ui.py`` is the one M4B artwork Tk control (the
    Phase 1 seam, due at its first consumer), naming ``MainThreadGuard``,
    ``style_name`` and ``ControlKind`` so the shared lock group can hold it;
    and ``m4b/maker/m4b_maker.py`` is the M4B Maker panel, redesigned as the
    **second** production adopter of the Plan 6 workspace — the shared
    ``BookNavigator`` and ``SharedMetadataSurface``, the Phase 2 model, the
    Plan 3 ``ImportCoordinator`` / ``ImportedFileManager`` / job-control shells
    and the Phase 5 ``MakerRun`` — exactly as the MP3 Tool composes them. **The
    M4B Metadata Editor stays unadopted and is still checked below.**

    v0.6.4 Phase 7 adds the **seventeenth**: ``m4b/metadata/m4b_metadata_workflow.py``
    is the M4B Metadata Editor's pure model — the Editor ``SupportedTypeCatalog``,
    the one-occurrence-one-Book projection over the Plan 6 workspace, frozen
    source observations through ``act.media.m4b`` and the source-versus-edit
    intent rules. Like the two other workflow models it names ``ImportedFile``,
    ``ImportedFileSnapshot``, ``SupportedType`` and ``IdFactory`` because those
    are the importer's own values. It builds no manager, coordinator, controller
    or widget, and ``tests/features/m4b_metadata/test_m4b_metadata_workflow.py`` holds it to
    that. **The Metadata Editor panel itself stays unadopted and still checked.**

    v0.6.4 Phase 8 adds the **eighteenth**: ``m4b/metadata/m4b_metadata_plan.py``
    freezes one Editor action into an immutable run plan — one shared
    reservation, the Plan 6 capture and its exact ``RunSnapshot`` per Book, the
    explicit intent kept apart from the source observation, every name and
    path — and names ``IdFactory``, ``ImportOptions`` and ``SupportedTypeCatalog``
    only to hand them to that capture, and ``RunSnapshot`` only as the type it
    carries. It is the Editor counterpart of ``m4b_maker_plan.py`` and, like
    it, builds no manager, coordinator, controller or widget;
    ``tests/features/m4b_metadata/test_m4b_metadata_plan.py`` holds it to that. **The Metadata
    Editor panel itself stays unadopted and still checked.**

    v0.6.4 Phase 9 adds the **nineteenth**: ``m4b/metadata/m4b_metadata_batch.py``
    runs one frozen Editor plan through the shared job architecture — one
    ``JobController`` / ``JobReporter`` per attempt, the Plan 3 ``RunResult`` /
    ``FailureRecord`` / ``FailureLog`` vocabulary per Book, the Plan 6
    ``WorkspaceRunResult`` and ``retry_failed_books`` for Retry Failed, and the
    shared ``SuccessNumbers`` for Auto-number — over the Tk-free Phase 9 engine
    ``m4b_metadata_processing.py`` (not an adopter: it imports only the media
    authorities and the shared staging pattern). It is the Editor counterpart
    of ``m4b_maker_batch.py``, starts no thread and touches no widget;
    ``tests/features/m4b_metadata/test_m4b_metadata_batch.py`` holds it to that. **The Metadata
    Editor panel itself stays unadopted and still checked.**

    v0.6.4 Phase 10 adds the **twentieth**: ``m4b/metadata/m4b_metadata_editor.py``
    itself — the Metadata Editor panel, rewritten as a thin Tk adapter that
    composes the shared navigator (with the Editor's action subset), the
    Shared surface, the common artwork control, the Plan 3 importer and job
    adapters, and hands each frozen Editor plan to ``m4b_metadata_batch``. It
    is the third production panel on the shared workspace and the last
    consumer panel to leave the Plan 6 hash gate; ``tests/features/m4b_metadata/
    test_m4b_metadata_editor_ui.py`` holds it to that. **No panel is left
    unadopted and unchecked: ``UNADOPTED_PANELS`` is now the launcher alone.**

    v0.9.0 P06-A adds the **twenty-first to twenty-third**, and adopts nothing new: the first adopter, the Cover
    Image panel, was one file and is five modules. What it used of the foundation is used where it now lives:
    ``features/cover_image/plan.py`` builds the tool's ``SupportedTypeCatalog`` and plans destinations through
    ``planning_groups``; ``features/cover_image/processing.py`` is the resize worker's body and settles each run
    from ``FailureRecord`` / ``FailureLog`` / ``RunResult`` (a result-side engine, held to that composition below
    like the MP3 one: it is handed its controller and builds none); ``features/cover_image/browser.py`` is the
    browser's widgets, which follow the panel's ``ImportedFileManager`` and build none. The fifth module,
    ``browser_model.py``, reads images and names nothing of the foundation, so it is not here and stays checked.
    ``tests/features/cover_image/test_cover_package.py`` holds the five to their direction.

    The name says "these twenty-four" rather than "twenty" because the count is
    part of what is pinned: a widening that did not have to rename this test
    would be a widening nobody had to think about.
    """
    assert ADOPTED == ("act/features/cover_image/panel.py", "act/features/tts/panel.py",
                       "act/features/m4b_converter/panel.py",
                       "act/features/m4b_converter/destinations.py",
                       "act/features/m4b_converter/plan.py",
                       "act/core/book_workspace.py",
                       "act/ui/book_workspace_ui.py",
                       "act/features/mp3/workflow.py",
                       "act/features/mp3/panel.py",
                       "act/features/mp3/plan.py",
                       "act/features/mp3/processing.py",
                       "act/features/m4b_maker/workflow.py",
                       "act/features/m4b_maker/plan.py",
                       "act/features/m4b_maker/batch.py",
                       "act/ui/artwork_picker.py",
                       "act/features/m4b_maker/panel.py",
                       "act/features/m4b_metadata/workflow.py",
                       "act/features/m4b_metadata/plan.py",
                       "act/features/m4b_metadata/batch.py",
                       "act/features/m4b_metadata/panel.py",
                       "act/features/cover_image/plan.py",
                       "act/features/cover_image/processing.py",
                       "act/features/cover_image/browser.py",
                       "act/features/mp3/attempt.py",
                       "act/features/m4b_maker/preparation.py",
                       "act/features/m4b_converter/worker.py",
                       "act/features/m4b_metadata/preparation.py",
                       "act/features/tts/plan.py", "act/features/tts/worker.py")
    assert set(UNADOPTED_PANELS) == {
        "act/app/launcher.py",
    }


@pytest.mark.parametrize("path", UNADOPTED_SOURCES, ids=lambda path: node_id(relative_name(path)))
def test_no_production_module_imports_the_plan3_foundation(path):
    """The whole shipped tree, minus the modules in ``ADOPTED``.

    Still ``ast``, still the same strictness, still the same parametrization.
    v0.6.1 Plan 4 Phase 11 added one clause and loosened none: a **bare** import
    (``import job_ui``) is now refused as well as a ``shared.``-qualified one, so
    the spelling cannot be used to slip past the guard.
    """
    modules = imported_names(parse(path))
    for plan3 in PLAN3_MODULE_NAMES:
        assert source_module(plan3) not in modules, (path.name, plan3)
        assert not any(entry.startswith(source_module(plan3) + ".") for entry in modules), path.name
        assert plan3 not in modules, (path.name, f"bare import {plan3}")


@pytest.mark.parametrize("relative", UNADOPTED_PANELS, ids=pre_move_id)
def test_the_launcher_and_every_panel_still_names_nothing_from_plan3(relative):
    """The launcher and every panel that has not adopted, proved structurally.

    **Mechanism changed in v0.6.1 Plan 4 Phase 11: substring → AST.** This guard
    used to read the panel as text and search for module names and vocabulary
    words. Text cannot tell a real reference from a docstring, and Plan 4's two
    adopters made the blanket claim false anyway, so the migration replaced the
    mechanism rather than relaxing the assertion: imports, references and
    constructions are now read as ``Import`` / ``ImportFrom`` / ``Name`` /
    ``Attribute`` / ``Call`` nodes. A comment mentioning ``JobController``
    neither fails this test nor passes it.

    Cover and TTS are the two authorized exclusions; every other panel — and the
    launcher — is held to exactly the boundary Plan 3 approved.
    """
    assert relative not in set(ADOPTED), "an adopter must never be checked here"
    assert_no_plan3_adoption(parse(UNIVERSAL / relative), relative)


def test_exactly_these_production_modules_have_adopted_the_foundation():
    """``ADOPTED`` is measured against the tree, not trusted.

    This is what keeps narrowing the two guards above honest: a module that
    starts importing the foundation without being listed fails here, and a
    module listed here that does *not* import it fails here too. So the
    exclusion list can neither grow silently nor be padded to make a guard pass.
    """
    importers = {
        relative_name(path) for path in PRODUCTION_SOURCES
        if path not in FOUNDATION and imports_the_plan3_foundation(parse(path))
    }
    assert importers == set(ADOPTED), importers
    assert len(importers) == 29, importers


def test_the_adopting_panel_composes_the_foundation_and_reimplements_none_of_it():
    """Adoption means *using* the shared services, not copying them.

    Cover may name the foundation; what it may not do is define its own manager,
    coordinator, poller, adapter or pump beside it. Checked by AST over the
    module's own class and function definitions rather than by substring, so a
    comment or a docstring cannot pass or fail it.

    **The two halves apply to different sets, deliberately.** The
    reimplementation ban applies to *every* adopter — that is the real
    protection and it was not narrowed. The "composes all three foundation
    modules" half applies to the adopting **panels**, because it describes what
    a panel has to wire up. v0.6.2 Plan 5 Phase 8 added an adopter that is not a
    panel: ``m4b/converter/m4b_destinations.py`` is the Converter's pure
    output-planning bridge, so it reads ``ImportedFile`` provenance and consults
    ``planning_groups`` while having no coordinator and no widgets. Requiring it
    to import ``job_ui`` to satisfy a guard would be backwards — it would force a
    dependency the module must not have. Phase 10's ``m4b/converter/m4b_plan.py``
    is the same kind of adopter for the same reason.

    **v0.6.3 Plan 6 Phase 8 adds the mirror-image case, and it is the same
    argument pointed the other way.** ``shared/book_workspace_ui.py`` adopts the
    *UI* half of the foundation — ``MainThreadGuard``, ``style_name``,
    ``ControlKind`` — and has no business naming
    ``act.core.importing.importing`` at all: it is handed an immutable ``WorkspaceSnapshot``
    and renders it, so an ``IdFactory`` or an ``ImportedFileSnapshot`` would be a
    dependency it must not have. So the "composes the importer" half is asked of
    the adopters that adopt the importer, and a UI-side adopter is held to the
    **UI** composition instead — which is a stricter question for that module, not
    a waived one. The reimplementation ban above still applies to every adopter
    without exception, and that is the real protection.
    """
    forbidden = {
        "ImportedFileManager", "ImportCoordinator", "ImportPoller",
        "ImportAdapter", "MainThreadPump", "ImportedFileList", "ImportOptionsBar",
        "ImportStatusBar", "JobController", "JobAdapter",
    }
    for relative in ADOPTED:
        tree = parse(UNIVERSAL / relative)
        defined = {
            node.name for node in ast.walk(tree)
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        }
        assert not (defined & forbidden), (relative, defined & forbidden)
        modules = imported_names(tree)
        ui_side = "act.ui.main_thread" in modules and "act.core.importing.importing" not in modules
        result_side = relative in RESULT_SIDE
        if ui_side:
            # A UI-side adopter composes the UI foundation. Asked positively, so
            # this branch cannot become an escape hatch for adopting nothing.
            assert "act.core.jobs" in modules, relative
            for reused in ("MainThreadGuard", "style_name"):
                assert reused in modules or any(
                    entry.endswith(f".{reused}") for entry in modules), (relative, reused)
        elif relative in WORKER_SIDE:
            assert "act.core.jobs" in modules, relative
            assert "act.core.importing.importing" not in modules, relative
            assert not {"JobController", "JobReporter", "JobAdapter"} & set(constructed_names(tree)), relative
        elif result_side:
            # A result-side engine composes the result vocabulary and nothing
            # more: it settles Books into RunResults and must build them from
            # the foundation's own records, never from a controller of its own.
            assert "act.core.jobs" in modules, relative
            assert "act.core.importing.importing" not in modules, relative
            for reused in ("FailureRecord", "FailureLog", "RunResult"):
                assert reused in modules or any(
                    entry.endswith(f".{reused}") for entry in modules), (relative, reused)
            built = constructed_names(tree)
            assert "settle" in built, "RunResult.settle decides the state, not the engine"
            assert "JobController" not in built, relative
        else:
            assert "act.core.importing.importing" in modules, relative
        if relative in set(PANELS):
            assert "act.core.importing.import_coordination" in modules, relative
            for adapter in ADAPTER_MODULES:
                assert source_module(adapter.removesuffix(".py")) in modules, (relative, adapter)


def test_every_adopting_panel_is_still_checked_for_the_full_composition():
    """The narrowing above must not quietly empty the panel half."""
    panels = [relative for relative in ADOPTED if relative in set(PANELS)]
    assert sorted(panels) == [
        "act/features/cover_image/panel.py",
        "act/features/m4b_converter/panel.py",
        "act/features/m4b_maker/panel.py",
        "act/features/m4b_metadata/panel.py",
        "act/features/mp3/panel.py",
        "act/features/tts/panel.py",
    ], panels


def test_the_launcher_tool_registry_gained_no_seventh_entry():
    tree = parse(UNIVERSAL / "act/app/launcher.py")
    for node in ast.walk(tree):
        targets = (
            node.targets if isinstance(node, ast.Assign)
            else [node.target] if isinstance(node, ast.AnnAssign)
            else []
        )
        if any(isinstance(target, ast.Name) and target.id == "TOOLS" for target in targets):
            assert isinstance(node.value, (ast.List, ast.Tuple))
            assert len(node.value.elts) == 6, "Plan 3 adds no tool"
            break
    else:  # pragma: no cover - the registry is expected to exist
        pytest.fail("launcher.TOOLS was not found")


# --------------------------------------------------------------------------- #
# The cancellation primitive is untouched
# --------------------------------------------------------------------------- #


def test_the_existing_cancellation_api_is_unchanged_and_unwrapped():
    """The Phase 5 compatibility gate, checked in code rather than promised.

    Phase 5 was authorized to extend this module. What it was not authorized to do
    is change what was already there, so both original names keep their exact
    signature and their exact observable behaviour — including the default message
    — and the only growth is one additive predicate beside them.
    """
    import inspect

    from act.core import cancellation

    assert issubclass(cancellation.ConversionCancelled, Exception)
    assert cancellation.ConversionCancelled.__mro__[1] is Exception
    assert str(inspect.signature(cancellation.raise_if_cancelled)) == (
        "(cancel_check: 'CancelCheck', message: 'str' = 'Cancelled.') -> 'None'")
    assert cancellation.raise_if_cancelled(None) is None
    assert cancellation.raise_if_cancelled(lambda: False) is None
    with pytest.raises(cancellation.ConversionCancelled) as excinfo:
        cancellation.raise_if_cancelled(lambda: True)
    assert str(excinfo.value) == "Cancelled."
    with pytest.raises(cancellation.ConversionCancelled) as excinfo:
        cancellation.raise_if_cancelled(lambda: True, "Stopped.")
    assert "Stopped." in str(excinfo.value)

    # Additive only: the non-raising counterpart follows the same ``None`` rule.
    assert cancellation.is_cancelled(None) is False
    assert cancellation.is_cancelled(lambda: True) is True

    tree = parse(shared_source("cancellation.py"))
    assert defined_names(tree) == {
        "ConversionCancelled", "raise_if_cancelled", "is_cancelled"}
    assert imported_names(tree) == {"__future__", "__future__.annotations",
                                    "typing", "typing.Callable", "typing.Optional"}


def test_every_pre_existing_caller_of_the_cancellation_api_still_resolves():
    """The production modules and two tests that already import these names.

    The MP3 Tool was a caller until the focused MP3 plan's Phase 4 replaced its
    ad-hoc worker with the shared job-control shell; its processing phases run
    through ``JobController``, whose cooperative cancellation is Plan 3's, so
    the panel no longer names the primitive itself. The M4B Maker followed at
    v0.6.4 Phase 6 for the same reason: its engine (``m4b_maker_processing``)
    and batch runner (``m4b_maker_batch``) are the callers now, and the panel
    only forwards the controller's requests. The Metadata Editor followed at
    v0.6.4 Phase 10 the same way — its engine (``m4b_metadata_processing``,
    Phase 9) and runner (``m4b_metadata_batch``) are the callers. The
    remaining callers are unchanged.
    """
    callers = {
        "act/features/m4b_maker/processing.py": ("ConversionCancelled", "raise_if_cancelled"),
        "act/features/m4b_maker/batch.py": ("ConversionCancelled",),
        "act/features/m4b_metadata/processing.py": ("ConversionCancelled", "raise_if_cancelled"),
        "act/features/m4b_metadata/batch.py": ("ConversionCancelled",),
        "act/features/tts/worker.py": ("ConversionCancelled",),  # v0.9.0 P06-F: the panel's worker side moved here
        "act/features/tts/edge/epub2tts_edge.py": ("ConversionCancelled",),
        "act/features/tts/engines/kokoro.py": ("ConversionCancelled",),
    }
    from act.core import cancellation

    for relative, names in callers.items():
        text = (UNIVERSAL / relative).read_text(encoding="utf-8")
        for name in names:
            assert f"from act.core.cancellation import" in text, relative
            assert name in text, (relative, name)
            assert hasattr(cancellation, name), name


def test_only_the_job_controller_may_raise_the_conversion_exception():
    """Phase 5 extends the cooperative pattern; the importer stays out of it.

    ``job_control.py`` is now authorized to raise ``ConversionCancelled`` at its
    checkpoint — that *is* the compatible extension. The importing modules are not,
    and must keep their own unrelated cancellation, which is what stops a Cancel
    Import button from ever reaching a conversion.
    """
    authorized = (shared_source("job_control.py")).read_text(encoding="utf-8")
    assert "ConversionCancelled" in authorized
    assert "from act.core.cancellation import ConversionCancelled" in authorized

    for name in ("importing.py", "import_coordination.py"):
        text = (shared_source(name)).read_text(encoding="utf-8")
        assert "ConversionCancelled" not in text, name
        assert "raise_if_cancelled" not in text, name
        assert "is_cancelled" not in text, name
        modules = imported_names(parse(shared_source(name)))
        assert not any("cancellation" in entry for entry in modules), (name, modules)


# --------------------------------------------------------------------------- #
# No later-phase behaviour has leaked in
# --------------------------------------------------------------------------- #


#: Phase 3 landed the imported-file manager in ``importing.py``. These names stay
#: forbidden in ``job_control.py``, which owns no list, no selection and no
#: transaction — a job runs what the manager already decided.
_PHASE_THREE_NAMES = (
    "ImportedFileManager", "ImportTransaction", "CommitResult", "MutationResult",
    "add_files", "add_folder", "move_up", "move_down", "remove_selected",
    "clear_all", "commit", "deduplicate", "allow_duplicates",
)

#: Phase 4 landed coordination in ``import_coordination.py``. These names stay
#: forbidden in the two vocabulary modules, which own no thread and no lifecycle.
#: ``request_cancel`` sits here rather than under Phase 5 because the *import*
#: cancellation now owns that name; Phase 5's controller will define its own on
#: ``job_control.py``, and this list moves again then — exactly as it did now.
_PHASE_FOUR_NAMES = (
    "ImportCoordinator", "ImportPoller", "ImportCancellation", "ImportEvent",
    "ImportOutcome", "StartReport", "CloseReport", "request_cancel", "pump",
    "confirm_pending", "decline_pending", "import_files",
)

#: Phase 5 landed the cooperative controller in ``job_control.py``. These names stay
#: forbidden in the importing modules, which run no job and own no run state.
#: ``request_cancel`` is deliberately absent: both the import coordinator and the job
#: controller legitimately own that name now, each for its own subsystem, which is
#: exactly the separation Phase 4's isolation gate exists to keep.
_PHASE_FIVE_NAMES = (
    "JobController", "JobSnapshot", "request_pause", "resume", "checkpoint",
    "succeed", "complete_with_failures", "finish_cancelled",
)

#: Phase 7 landed reporting in ``job_control.py`` (``job_reporting.py`` since v0.9.0 P05-C). These names stay forbidden in the
#: importing modules, which report no job. ``pump`` is deliberately absent for the
#: same reason ``request_cancel`` is: the import coordinator and the job event stream
#: each legitimately drain their own subsystem's queue, and one name owned by two
#: subsystems is exactly the separation Phase 4's isolation gate exists to keep.
_PHASE_SEVEN_NAMES = (
    "JobReporter", "JobEventStream", "EventVerdict", "LoggerBridge", "EtaEstimator",
    "ProgressTracker", "ProgressView", "ProgressMode", "SummaryView",
    "summary_lines", "detail_lines", "project_summary", "state_message",
    "format_duration",
)

#: Phase 8 landed the adapters (``ADAPTER_MODULES`` now). These names stay forbidden in all the
#: Tk-free modules, which draw nothing. ``build_ui``, ``JobPanel`` and ``ImportPanel``
#: are forbidden **everywhere including the adapter**: §6.15 asks for composition and
#: callbacks rather than a universal base panel a later tool would have to fight, and
#: those three were the shapes that would have been one.
_LATER_PHASE_NAMES = (
    "ImportedFileList", "JobControlBar", "build_ui", "JobPanel", "ImportPanel",
)

#: What no module in this drop may define, in any phase — the base-panel shapes above.
_FORBIDDEN_EVERYWHERE = ("build_ui", "JobPanel", "ImportPanel", "BasePanel", "ToolPanel")

#: What Phase 8 delivered, and the one module each lives in (v0.9.0 P05-F).
_PHASE_EIGHT_OWNERS = {
    "main_thread.py": ("MainThreadGuard", "MainThreadError", "MainThreadPump", "queue_pull"),
    "import_ui.py": ("ImportedFileList", "ImportOptionsBar", "ImportStatusBar", "ImportAdapter", "ask_files", "ask_folder"),
    "job_ui.py": ("LockGroup", "JobControlBar", "JobStatusView", "SummaryDetailsView", "JobAdapter"),
    "widgets.py": ("style_name", "ask_confirm"),
}

#: What each module is forbidden from defining, now that Phase 7 has landed.
_FORBIDDEN_BY_MODULE = {
    "importing.py": (
        _LATER_PHASE_NAMES + _PHASE_FOUR_NAMES + _PHASE_FIVE_NAMES
        + _PHASE_SEVEN_NAMES + ("request_cancel",)),
    # v0.9.0 P05-C: the module that owns the run reports nothing, and the one that reports it runs nothing.
    "job_control.py": _LATER_PHASE_NAMES + _PHASE_THREE_NAMES + _PHASE_SEVEN_NAMES + tuple(
        name for name in _PHASE_FOUR_NAMES if name != "request_cancel"),
    "job_reporting.py": _LATER_PHASE_NAMES + _PHASE_THREE_NAMES + _PHASE_FIVE_NAMES + tuple(
        name for name in _PHASE_FOUR_NAMES if name != "pump"),
    # The coordinator drives the manager; it must never grow a second one, and it
    # runs no processing job either.
    "import_coordination.py": (
        _LATER_PHASE_NAMES + _PHASE_THREE_NAMES + _PHASE_FIVE_NAMES
        + _PHASE_SEVEN_NAMES),
}


@pytest.mark.parametrize("name", PLAN3_MODULES)
def test_no_phase_six_to_eight_behaviour_exists_yet(plan3_trees, name):
    """Each phase's own names move off this list as they are implemented.

    Phase 2's traversal core and Phase 3's manager live in ``importing.py``; Phase 4's
    import lifecycle lives in ``import_coordination.py``; Phase 5's run controller
    lives in ``job_control.py``. Everything below still belongs to a later phase, and
    each module stays out of the other two's business: the job module owns no
    imported-file list, and the importing modules run no job.
    """
    defined = defined_names(plan3_trees[name])
    for later_phase in _FORBIDDEN_BY_MODULE[name]:
        assert later_phase not in defined, (name, later_phase)


def test_phase_six_delivered_its_own_names_and_no_more():
    """Capture, locking, outcomes and retry exist, and still do."""
    from act.core import jobs as job_control

    for delivered in (
        "capture_run", "ControlKind", "LOCK_MATRIX", "is_locked",
        "JobAction", "is_available", "ItemStatus", "ItemOutcome", "RunResult",
    ):
        assert hasattr(job_control, delivered), delivered


def test_phase_seven_delivered_its_own_names_and_no_more():
    """Reporting exists, in its own module since v0.9.0 P05-C, and Phase 8's adapters still do not."""
    from act.core.importing import import_coordination, importing
    from act.core import job_reporting, jobs as job_control

    for delivered in _PHASE_SEVEN_NAMES + (
        "SUMMARY_KINDS", "CALCULATING", "DEFAULT_MINIMUM_SAMPLES",
        "DEFAULT_SAMPLE_WINDOW", "IDLE_PROGRESS",
    ):
        assert hasattr(job_reporting, delivered), delivered
        assert not hasattr(job_control, delivered), (delivered, "one owner, and no forwarding name")

    for later in _LATER_PHASE_NAMES:
        assert not hasattr(job_control, later), later
        assert not hasattr(job_reporting, later), later
    # Reporting a job is not importing files: neither importing module gained any
    # of it, and the job module still owns no imported list and no import lifecycle.
    for module in (importing, import_coordination):
        for foreign in _PHASE_SEVEN_NAMES:
            assert not hasattr(module, foreign), (module.__name__, foreign)
    for foreign in ("ImportedFileManager", "ImportCoordinator", "ImportPoller"):
        assert not hasattr(job_control, foreign), foreign
        assert not hasattr(job_reporting, foreign), foreign


def test_the_phase_seven_surface_is_pure_and_owns_no_lifecycle():
    """It reports a run. It does not run one, render one, or store one."""
    from act.core import job_reporting

    assert job_reporting.SUMMARY_KINDS.isdisjoint({
        job_reporting.JobEventKind.PROGRESS,
        job_reporting.JobEventKind.CURRENT_ITEM,
        job_reporting.JobEventKind.TECHNICAL_DETAIL,
    }), "per-item churn and diagnostics never become Summary lines"

    # The event vocabulary Phase 1 froze was extended by nothing.
    assert len(job_reporting.JobEventKind) == 11
    assert job_reporting.JobEvent.__slots__ == (
        "kind", "run_id", "sequence", "timestamp", "message", "detail", "state",
        "stage", "item_id", "completed", "total", "count", "location")

    # And no severity, lineage or output field arrived on the new types either.
    for owner in (job_reporting.ProgressView, job_reporting.SummaryView):
        fields = set(getattr(owner, "__slots__", ()))
        for forbidden in ("severity", "level", "lineage", "parent_run", "output",
                          "output_path", "destination", "run_directory",
                          "reservation"):
            assert forbidden not in fields, (owner.__name__, forbidden)


def test_no_second_progress_or_logging_implementation_exists():
    """§5.2: reuse ``ProgressIndicator`` and the session logger; build neither again."""
    run, text = ((shared_source(name)).read_text(encoding="utf-8") for name in ("job_control.py", "job_reporting.py"))
    for owned_by_ui_theme in ("Progressbar", "ProgressIndicator(", "ttk.", "apply_theme"):
        assert owned_by_ui_theme not in run + text, owned_by_ui_theme
    for owned_by_logging_setup in (
        "FileHandler", "StreamHandler", "basicConfig", "addHandler", "setFormatter",
        "Formatter", "setLevel", "getLogger", "max_sessions", "_prune_old_logs",
        "LOGS_DIR", "logs_dir",
    ):
        assert owned_by_logging_setup not in run + text, owned_by_logging_setup
    assert "logging_setup.get_logger()" in text, "it uses the one that already exists"

    # The two reused services are themselves untouched by this drop.
    for reused in ("logging_setup.py", "ui_theme.py", WIDGETS_MODULE):
        modules = imported_names(parse(shared_source(reused)))
        for plan3 in PLAN3_MODULE_NAMES:
            assert not any(entry.endswith(plan3) for entry in modules), (reused, plan3)
    assert "ProgressIndicator" in defined_names(parse(shared_source(WIDGETS_MODULE)))
    # Still an exact set, so a second logging implementation appearing here would
    # still fail this test. The four names beyond the original three are v0.6.1
    # Plan 4 Phase 12's fatal-fault diagnostic: a native crash inside a torch
    # extension kills the process without unwinding, so the session logger — the
    # one place this application writes diagnostics — is where `faulthandler` had
    # to be wired. That is an authorized Plan 4 extension of this module, not
    # Plan 3 rebuilding logging, which is what the assertion exists to forbid.
    assert defined_names(parse(shared_source("logging_setup.py"))) == {
        "configured_max_sessions", "_prune_old_logs", "get_logger",
        "session_log_path", "enable_fatal_diagnostics",
        "disable_fatal_diagnostics", "fatal_diagnostics_armed"}


def test_phase_six_added_no_output_descriptor():
    """§8's Phase 6 risk gate, honoured by omission and checked here.

    A generic "where did this item go" field would duplicate Plan 2 and contradict
    it the first time the two disagreed. Nothing in the outcome, the result or the
    retry names a destination, and the module still imports no output service.
    """
    from act.core.jobs import ItemOutcome, RetryRequest, RunResult

    for owner in (ItemOutcome, RunResult, RetryRequest):
        fields = set(getattr(owner, "__slots__", ()))
        for forbidden in ("output", "output_path", "destination", "output_base",
                          "run_directory", "reservation", "planned", "plan"):
            assert forbidden not in fields, (owner.__name__, forbidden)

    text = "".join((shared_source(name)).read_text(encoding="utf-8") for name in ("job_control.py", "job_reporting.py"))
    for owned_by_output_paths in (
        "numbered_variant", "sanitize_component", "sanitize_relative",
        "reserve_run_directory", "release_if_empty", "assert_contained",
        "atomic_replace", "temporary_sibling", "MAX_COLLISION_ATTEMPTS",
        "TOOL_OUTPUT_PARENTS", "OutputPlan", "PlannedOutput", "DestinationPlanner",
    ):
        assert owned_by_output_paths not in text, owned_by_output_paths


def test_the_lock_matrix_is_derived_and_exhaustive():
    """Every kind classified in every state, from the Phase 1 frozen set alone."""
    from act.core.jobs import (
        INPUT_LOCKED_STATES, LOCK_MATRIX, ControlKind, JobState, is_locked)

    assert set(LOCK_MATRIX) == set(ControlKind), "no kind may be silently absent"
    for kind in ControlKind:
        for state in JobState:
            assert isinstance(is_locked(kind, state), bool), (kind, state)
    locked_states = {
        state for kind in ControlKind for state in JobState if is_locked(kind, state)}
    assert locked_states == set(INPUT_LOCKED_STATES), (
        "the matrix locks exactly the states Phase 1 froze, and derives them")


def test_an_item_failure_cannot_force_a_job_level_failure():
    """§6.14: a run that lost items still completed; only a fatal record fails it."""
    tree = parse(shared_source("job_control.py"))
    result_class = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == "RunResult")
    called = {
        node.func.attr for node in ast.walk(result_class)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    for controller_call in ("fail", "succeed", "complete_with_failures",
                            "finish_cancelled", "request_cancel", "checkpoint"):
        assert controller_call not in called, controller_call
    # And no instance of the controller is constructed anywhere near the result.
    assert "JobController(" not in ast.get_source_segment(
        (shared_source("job_control.py")).read_text(encoding="utf-8"), result_class)


def test_phase_five_delivered_its_own_names_and_no_more():
    """The run controller exists, in the job module, and nothing beyond it does."""
    from act.core.importing import import_coordination, importing
    from act.core import jobs as job_control

    for delivered in (
        # Phase 1 vocabulary
        "JobState", "LEGAL_TRANSITIONS", "TERMINAL_STATES", "freeze_options",
        "RunSnapshot", "FailureRecord", "FailureLog", "RetryRequest",
        # Phase 5
        "JobController", "JobSnapshot", "MAX_FAILURE_DETAIL",
    ):
        assert hasattr(job_control, delivered), delivered

    from act.core import job_reporting
    assert hasattr(job_reporting, "JobEvent"), "Phase 1's event vocabulary lives with what is said about a run"

    for later in _LATER_PHASE_NAMES:
        assert not hasattr(job_control, later), later
    # The controller runs a job; it does not own an imported list or an import.
    for foreign in ("ImportedFileManager", "ImportCoordinator", "ImportPoller"):
        assert not hasattr(job_control, foreign), foreign
    for foreign in ("JobController", "JobSnapshot"):
        assert not hasattr(importing, foreign), foreign
        assert not hasattr(import_coordination, foreign), foreign


def test_phase_four_delivered_its_own_names_and_no_more():
    """The coordinator exists, in its own module, and nothing beyond it does."""
    from act.core.importing import import_coordination, importing

    for delivered in (
        # Phase 2
        "scan_roots", "natural_key", "classify_root_breadth", "is_broad_root",
        "is_hidden_name", "has_hidden_attribute", "capture_identity", "RootBreadth",
        # Phase 3
        "ImportedFileManager", "ImportTransaction", "CommitResult", "MutationResult",
        "CommitStatus", "ManagerOperation", "PlanningGroups",
        "validate_direct_files", "plan_transaction", "planning_groups",
    ):
        assert hasattr(importing, delivered), delivered

    for delivered in (
        "ImportCoordinator", "ImportPoller", "ImportCancellation", "ImportEvent",
        "ImportEventKind", "ImportOutcome", "OutcomeStatus", "ImportPhase",
        "StartOutcome", "StartReport", "CloseReport", "ImportCoordinationError",
    ):
        assert hasattr(import_coordination, delivered), delivered

    for later in ("EtaEstimator", "JobController", "ImportedFileList", "JobControlBar"):
        assert not hasattr(importing, later), later
        assert not hasattr(import_coordination, later), later
    # The vocabulary module gained nothing from Phase 4.
    assert not hasattr(importing, "ImportCoordinator")


def test_the_manager_neither_plans_nor_creates_an_output_path():
    """§6.8: the importer *retains* root and relative data; Plan 2 turns it into paths.

    ``planning_groups`` is a regrouping and nothing more. If collision numbering,
    sanitising or run reservation ever appeared here, two services would be deciding
    where a file lands and they would eventually disagree.
    """
    text = (shared_source("importing.py")).read_text(encoding="utf-8")
    for owned_by_output_paths in (
        "numbered_variant", "sanitize_component", "sanitize_relative",
        "reserve_run_directory", "release_if_empty", "assert_contained",
        "atomic_replace", "temporary_sibling", "MAX_COLLISION_ATTEMPTS",
        "TOOL_OUTPUT_PARENTS", "OutputPlan", "PlannedOutput",
    ):
        assert owned_by_output_paths not in text, owned_by_output_paths

    tree = parse(shared_source("importing.py"))
    modules = imported_names(tree)
    assert not any(entry.startswith("act.core.output_paths") for entry in modules)


def test_output_paths_was_not_changed_for_the_importer():
    """Reuse, not rearrangement — the Phase 3 compatibility gate, checked in code."""
    tree = parse(shared_source("output_paths.py"))
    defined = defined_names(tree)
    for planner in ("plan_flat", "plan_mirrored", "plan_multi_root",
                    "DestinationPlanner", "RunReservation", "reserve_run_directory"):
        assert planner in defined, planner
    modules = imported_names(tree)
    for plan3 in PLAN3_MODULE_NAMES:
        assert not any(entry.endswith(plan3) for entry in modules), plan3


def test_no_module_in_the_foundation_reads_a_clock_of_its_own():
    """Every timestamp and every duration arrives through an injected clock.

    Phase 7 gave the foundation (``job_reporting.py`` since v0.9.0 P05-C) the estimator, so it now subtracts timestamps —
    but it still may not *read* one. That is what keeps the whole of §6.13 testable
    with a fake clock and without a single sleep. Phase 8's adapter is held to the same
    rule for the same reason: an adapter that read a clock could produce a timestamp
    nobody injected, and the boundary test would have nothing to pin.
    """
    for name in ALL_PLAN3_MODULES:
        tree = plan3_trees_for(name)
        top_level = {entry.split(".")[0] for entry in imported_names(tree)}
        for clock_module in ("time", "datetime", "calendar"):
            assert clock_module not in top_level, (name, clock_module)
        called = called_attributes(tree) | called_bare_names(tree)
        for clock in ("monotonic", "perf_counter", "time", "now", "utcnow"):
            assert clock not in called, (name, clock)


def test_the_importing_modules_still_do_no_eta_arithmetic():
    """The estimate belongs to the job, not to the import that filled its list.

    Checked as *defined names*, not as substrings: the coordinator's prose is
    entitled to say that its live count is "never an estimate" while defining
    nothing that produces one.
    """
    for name in ("importing.py", "import_coordination.py"):
        assert "Calculating" not in (shared_source(name)).read_text(encoding="utf-8"), name
        defined = defined_names(plan3_trees_for(name))
        for symbol in defined:
            lowered = symbol.lower()
            for estimator_concept in ("eta", "estimate", "remaining", "duration"):
                assert estimator_concept not in lowered, (name, symbol)


def test_the_estimate_lives_in_exactly_one_place():
    """One estimator, one reliability policy, one place that formats a duration."""
    text = (shared_source("job_reporting.py")).read_text(encoding="utf-8")
    assert text.count("class EtaEstimator") == 1
    assert text.count("def format_duration") == 1
    assert text.count('CALCULATING = "Calculating…"') == 1

    tree = parse(shared_source("job_reporting.py"))
    formatting = {
        node.name for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and any(
            isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
            and call.func.id == "format_duration"
            for call in ast.walk(node))
    }
    assert formatting == {"display"}, formatting


def plan3_trees_for(name: str) -> ast.Module:
    return parse(shared_source(name))


# --------------------------------------------------------------------------- #
# Phase 8 — the Tk boundary
# --------------------------------------------------------------------------- #


def test_the_adapter_is_the_only_new_reusable_tk_module():
    """Each thing Phase 8 delivered is defined in exactly one module of the whole application, the one it is expected in.

    That is what §6.15's "one module" protected. The modules it became (v0.9.0 P05-F) may not grow a fourth beside them.
    """
    owners = {name: shared_source(module) for module, names in _PHASE_EIGHT_OWNERS.items() for name in names}
    found = {name: [] for name in owners}
    for path in application_python_files(UNIVERSAL):
        for name in defined_names(parse(path)) & set(owners):
            found[name].append(path)
    assert found == {name: [path] for name, path in owners.items()}
    assert set(_PHASE_EIGHT_OWNERS) == set(ADAPTERS_AND_WIDGETS)


def test_the_single_intended_ui_test_module_is_the_one_that_exists():
    """§6.15 put every adapter in one ``shared/job_ui.py``, and one Tk-boundary test module covers them.

    The plan's "likely new tests" list names both ``test_import_ui.py`` and
    ``test_job_ui.py``. ``tests/ui/test_job_ui.py`` is the intended name — recorded as
    a decision in Phase 1, honoured in Phase 8 — and it went on covering both halves
    after v0.9.0 P05-F split the module: the tests drive them together, as a panel does.
    """
    assert suite_file("test_job_ui.py").is_file()
    assert not list(TESTS.rglob("test_import_ui.py"))


def test_the_tk_free_core_is_still_tk_free_now_that_tk_exists_next_door():
    """The adapter's whole reason for being: three modules that still know no Tk."""
    for name in PLAN3_MODULES:
        tree = parse(shared_source(name))
        for module in imported_names(tree):
            assert "tkinter" not in module.lower(), (name, module)
    for adapter in ADAPTER_MODULES:
        assert "tkinter" in imported_names(parse(shared_source(adapter))), (adapter, "the adapter is where Tk is allowed to be")


def test_the_adapters_depend_in_one_direction():
    """v0.9.0 P05-F: helpers, then who may touch Tk, then the two halves, which never meet.

    The import side knows no job and the job side no import, as ``act.core``'s own two sides are arranged; and the two
    Book-workspace modules, which need only the helpers and the guard, no longer load either.
    """
    ui = {}
    for path in application_python_files(UNIVERSAL):
        if path.parent == UNIVERSAL / "act/ui":
            ui[path.stem] = {entry.split(".")[2] for entry in imported_names(parse(path)) if entry.startswith("act.ui.")}
    assert ui["widgets"] == {"appearance"}
    assert ui["main_thread"] == {"widgets"}
    assert ui["import_ui"] == {"appearance", "main_thread", "widgets"}
    assert ui["job_ui"] == {"appearance", "main_thread", "widgets"}
    assert ui["book_workspace_ui"] == ui["artwork_picker"] == {"main_thread", "widgets"}
    assert ui["appearance"] == set() and ui["theme"] == {"appearance"}, "the palettes ask nobody; the shell borrows its fonts and shapes"
    imports = imported_names(parse(shared_source("import_ui.py")))
    assert not any(entry.startswith("act.core.job") for entry in imports), imports


def test_the_adapter_composes_the_foundation_and_duplicates_none_of_it():
    """It draws the answers. It never becomes a second place that decides them."""
    composed = {"import_ui.py": ("act.core.importing.importing", "act.core.importing.import_coordination"),
                "job_ui.py": ("act.core.jobs", "act.core.job_reporting")}
    defined = set()
    for adapter in ADAPTER_MODULES:
        tree = parse(shared_source(adapter))
        modules = imported_names(tree)
        for required in composed.get(adapter, ()) + ("act.ui.widgets",):
            assert any(entry == required or entry.startswith(required + ".")
                       for entry in modules), (adapter, required)
        defined |= defined_names(tree)

    for owned_elsewhere in (
        # Phase 3-4: the list and its lifecycle
        "ImportedFileManager", "ImportTransaction", "ImportCoordinator", "ImportPoller",
        "ImportCancellation", "plan_transaction", "validate_direct_files", "scan_roots",
        # Phase 5-7: the run and its reporting
        "JobController", "JobSnapshot", "JobEventStream", "JobReporter", "LoggerBridge",
        "EtaEstimator", "ProgressTracker", "ProgressView", "SummaryView", "RunResult",
        "RetryRequest", "FailureLog", "project_summary", "summary_lines", "detail_lines",
        "format_duration", "is_locked", "is_available", "state_message",
        # Elsewhere entirely
        "ProgressIndicator", "apply_theme", "get_logger", "get_effective",
        "plan_flat", "plan_mirrored", "plan_multi_root", "reserve_run_directory",
        "ConversionCancelled", "raise_if_cancelled",
    ):
        assert owned_elsewhere not in defined, owned_elsewhere


def test_the_adapter_owns_no_state_machine_and_no_second_estimator():
    """No enum of job states, no lock matrix, no duration arithmetic of its own."""
    for adapter in ADAPTERS_AND_WIDGETS:
        tree = parse(shared_source(adapter))
        text = (shared_source(adapter)).read_text(encoding="utf-8")

        enums = {
            node.name for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
            and any(isinstance(base, ast.Name) and base.id == "Enum" for base in node.bases)
        }
        assert not enums, f"the vocabulary is Phase 1's, not the adapter's: {enums}"

        assert "LOCK_MATRIX = " not in text and "LEGAL_TRANSITIONS = " not in text
        assert 'CALCULATING = "' not in text, "the fallback string has one owner"
        called = called_attributes(tree) | called_bare_names(tree)
        for estimator_verb in ("format_duration", "estimate"):
            assert estimator_verb not in called, estimator_verb
        if adapter == "job_ui.py":
            assert "display" in called, "the ETA text comes from the approved estimator"


def test_the_adapter_reuses_the_shared_progress_indicator():
    """§5.2: reuse it. A second progressbar here would be a second implementation."""
    built = {}
    for adapter in ADAPTERS_AND_WIDGETS:
        tree = parse(shared_source(adapter))
        calls = [node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                 for node in ast.walk(tree) if isinstance(node, ast.Call)]
        built[adapter] = (calls.count("ProgressIndicator"), calls.count("Progressbar"))
    assert built == {"main_thread.py": (0, 0), "import_ui.py": (0, 0), "job_ui.py": (1, 0), WIDGETS_MODULE: (0, 1)}, "no second bar"
    assert "widgets.ProgressIndicator(" in (shared_source("job_ui.py")).read_text(encoding="utf-8")


def test_the_adapter_creates_no_thread_and_no_queue_of_its_own():
    """It drains what a worker publishes; it never becomes the worker."""
    threading_uses = {}
    for adapter in ADAPTERS_AND_WIDGETS:
        tree = parse(shared_source(adapter))
        constructed = called_attributes(tree) | called_bare_names(tree)
        for primitive in ("Thread", "Timer", "Queue", "SimpleQueue", "LifoQueue",
                          "PriorityQueue", "Condition", "Event", "Semaphore", "Barrier",
                          "Lock", "RLock", "ThreadPoolExecutor", "ProcessPoolExecutor",
                          "Pool", "Process"):
            assert primitive not in constructed, (adapter, primitive)
        threading_uses[adapter] = {
            node.attr for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
            and node.value.id == "threading"
        }
        assert "qsize" not in {
            node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert threading_uses == {"main_thread.py": {"get_ident"}, "import_ui.py": set(), "job_ui.py": set(),
                              WIDGETS_MODULE: set()}, "one module asks which thread this is"


def test_every_tk_reaching_method_asks_the_guard_first():
    """The main-thread rule, checked as a property of the code.

    A public method that mutates or reads a widget must open with
    ``self._guard.require(...)``. Anything that only *reads* adapter state is a
    property and is deliberately not on this list — a property that raised would make
    a repr unprintable from a debugger thread.

    Three methods are named exemptions, each because it provably reaches no Tk object:
    ``MainThreadPump.cancel`` flips a flag on its own token and must survive being
    handed a stale one, ``LockGroup.registered`` reads a dictionary, and
    ``JobControlBar.availability`` is arithmetic over :func:`is_available`. The four
    list/reorder actions delegate to ``_mutate``, whose own first statement is the
    guard, so they are checked through that delegation rather than exempted.
    """
    trees = [parse(shared_source(adapter)) for adapter in ADAPTER_MODULES]
    exempt = {"MainThreadPump.cancel", "LockGroup.registered",
              "JobControlBar.availability"}
    unguarded = []
    checked = 0
    for node in (found for tree in trees for found in ast.walk(tree)):
        if not isinstance(node, ast.ClassDef) or node.name == "MainThreadGuard":
            continue
        for member in node.body:
            if not isinstance(member, ast.FunctionDef):
                continue
            if member.name.startswith("_"):
                continue
            if any(isinstance(decorator, ast.Name) and decorator.id in
                   ("property", "classmethod", "staticmethod")
                   for decorator in member.decorator_list):
                continue
            body = [
                statement for statement in member.body
                if not (isinstance(statement, ast.Expr)
                        and isinstance(statement.value, ast.Constant)
                        and isinstance(statement.value.value, str))
            ]
            qualified = f"{node.name}.{member.name}"
            if qualified in exempt:
                continue
            checked += 1
            first = body[0] if body else None
            guarded = (
                isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
                and isinstance(first.value.func, ast.Attribute)
                and first.value.func.attr == "require")
            delegated = (
                len(body) == 1 and isinstance(first, ast.Return)
                and isinstance(first.value, ast.Call)
                and isinstance(first.value.func, ast.Attribute)
                and first.value.func.attr == "_mutate")
            if not (guarded or delegated):
                unguarded.append(qualified)
    assert unguarded == [], unguarded
    assert checked >= 40, f"only {checked} methods were examined"

    # And the helper those four delegate to guards before it touches anything.
    (mutate,) = [
        node for tree in trees for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_mutate"]
    opening = mutate.body[0]
    assert (isinstance(opening, ast.Expr) and isinstance(opening.value, ast.Call)
            and opening.value.func.attr == "require")


@pytest.mark.parametrize("adapter", ADAPTERS_AND_WIDGETS)
def test_the_adapter_neither_creates_nor_inspects_an_output(adapter):
    """An output-location event may be displayed. It may not be acted on."""
    tree = parse(shared_source(adapter))
    attributes = called_attributes(tree)
    # ``remove`` is the one name on the shared list that a list also answers to — the
    # pump removes a *drain*. The import check below is what actually closes it: with
    # no ``os`` and no ``shutil`` in the module, ``os.remove`` is unreachable.
    for forbidden in tuple(
            verb for verb in _FORBIDDEN_FILESYSTEM_CALLS if verb != "remove"
    ) + ("scandir", "lstat"):
        assert forbidden not in attributes, forbidden
    assert "open" not in called_bare_names(tree)
    modules = imported_names(tree)
    assert "os" not in {entry.split(".")[0] for entry in modules}
    for service in ("act.core.output_paths", "act.core.settings", "act.runtime.maintenance.maintenance",
                    "act.runtime.process.subprocess_utils", "act.runtime.maintenance.cleanup_worker",
                    "act.runtime.maintenance.cleanup_state", "scripts.shared.release", "release", "act.core.config",
                    "act.core.logging_setup", "subprocess", "logging", "shutil"):
        assert not any(entry == service or entry.startswith(service + ".")
                       for entry in modules), service


def test_the_adapter_does_not_log_what_the_bridge_already_logged():
    """Phase 7's LoggerBridge owns forwarding; a second call would double every line."""
    for adapter in ADAPTERS_AND_WIDGETS:
        called = called_attributes(parse(shared_source(adapter)))
        for level in ("debug", "info", "warning", "error", "exception", "critical",
                      "getLogger", "get_logger", "forward"):
            assert level not in called, (adapter, level)
    text = (shared_source("job_ui.py")).read_text(encoding="utf-8")
    assert "LoggerBridge" in text, "it accepts one, and hands it to the stream"


@pytest.mark.parametrize("name", ALL_PLAN3_MODULES)
def test_no_module_in_this_drop_grows_a_universal_base_panel(name):
    defined = defined_names(parse(shared_source(name)))
    for shape in _FORBIDDEN_EVERYWHERE:
        assert shape not in defined, (name, shape)


def test_phase_eight_delivered_its_own_names_and_no_more():
    from act.core.importing import import_coordination, importing
    from act.core import job_reporting, jobs as job_control
    from act.ui import import_ui, job_ui, main_thread, widgets

    modules = {module.__name__.rsplit(".", 1)[-1] + ".py": module for module in (main_thread, import_ui, job_ui, widgets)}
    for owner, names in _PHASE_EIGHT_OWNERS.items():
        for delivered in names:
            assert getattr(modules[owner], delivered).__module__ == modules[owner].__name__, delivered
        if owner != WIDGETS_MODULE:
            assert set(modules[owner].__all__) >= set(names), owner

    # Drawing a job is not running one: the Tk-free modules gained none of it.
    for module in (importing, import_coordination, job_control, job_reporting):
        for foreign in ("MainThreadPump", "ImportAdapter", "JobAdapter", "LockGroup",
                        "ImportedFileList", "JobControlBar"):
            assert not hasattr(module, foreign), (module.__name__, foreign)


def test_the_adapter_uses_only_namespaced_or_native_styles():
    """Every style name it can ask for comes from the theme bundle, never a literal."""
    resolvers = []
    for adapter in ADAPTERS_AND_WIDGETS:
        tree = parse(shared_source(adapter))
        text = (shared_source(adapter)).read_text(encoding="utf-8")
        for generic in ('style="TButton"', 'style="TFrame"', 'style="TLabel"',
                        'ttk.Style(', 'style.configure(', 'style.map(', 'style.layout(',
                        'theme_use('):
            if (adapter, generic) == (WIDGETS_MODULE, 'ttk.Style('):  # one question: the font a label already draws with
                assert text.count(generic) == text.count("ttk.Style(label).lookup(") == 1
                continue
            assert generic not in text, (adapter, generic)

        styled = {
            keyword.value for node in ast.walk(tree) if isinstance(node, ast.Call)
            for keyword in node.keywords if keyword.arg == "style"
        }
        for value in styled:
            assert not isinstance(value, ast.Constant), (
                f"a literal style name {value.value!r} bypasses the theme bundle")

        # And the one helper that resolves them is the only reader of the bundle.
        resolvers += [
            (adapter, node.name) for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
            and any(isinstance(sub, ast.Constant) and sub.value == "styles"
                    for sub in ast.walk(node))
        ]
    assert resolvers == [(WIDGETS_MODULE, "style_name")], resolvers


def test_the_theme_and_the_progress_indicator_were_not_changed_for_the_adapter():
    """Reuse, not rearrangement — checked from the other side too: what the adapter draws with knows no adapter."""
    for module, names in (("ui_theme.py", ("apply_theme",)), (WIDGETS_MODULE, ("ProgressIndicator", "enable_mousewheel"))):
        tree = parse(shared_source(module))
        defined = defined_names(tree)
        for name in names:
            assert name in defined, name
        for plan3 in PLAN3_MODULE_NAMES:
            assert not any(entry.endswith(plan3) for entry in imported_names(tree)), plan3


# --------------------------------------------------------------------------- #
# The developer harness
# --------------------------------------------------------------------------- #


def test_the_manual_harness_lives_in_the_developer_tree_only():
    harness = suite_file("manual_plan3_harness.py")
    assert harness.is_file()
    assert not any(path.name == harness.name for path in UNIVERSAL.rglob("*.py"))
    assert not harness.name.startswith("test_"), "pytest must not collect it"


def test_the_manual_harness_is_registered_nowhere():
    """No launcher entry, no seventh tool, and no production import."""
    harness_name = "manual_plan3_harness"
    for path in application_python_files(UNIVERSAL):
        assert harness_name not in path.read_text(encoding="utf-8"), path
    launcher = (UNIVERSAL / "act/app/launcher.py").read_text(encoding="utf-8")
    assert "job_ui" not in launcher and "import_ui" not in launcher and harness_name not in launcher


# --------------------------------------------------------------------------- #
# Repository invariants
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", ALL_PLAN3_MODULES)
def test_the_foundation_added_no_runtime_dependency(name):
    """Standard library and this project's own shared modules. Nothing else.

    A structural version of the pinned-requirements check: a third-party import here
    would ship in ``scripts/`` and would have to be installed on a fresh machine, and
    the drop is not authorized to add one.
    """
    import sys

    for module in imported_names(parse(shared_source(name))):
        head = module.split(".")[0]
        if not head or head in {"act", "__future__"}:
            continue
        assert head in sys.stdlib_module_names, (name, module)


def test_the_version_is_untouched():
    from act.core.version import VERSION

    # v0.8.2 Phase 7 release-candidate identity (v0.8.1 is the published release).
    # This pins the application version without asserting publication.
    assert VERSION == "0.8.2"


def test_the_root_config_template_remains_absent():
    """The v0.6.0 Drop 3 contract. ``os.listdir`` because NTFS lookups are case-blind. v0.9.0 P04-E moved
    ``config.toml`` into ``files/config/``; no template is beside it there or at the root."""
    entries = os.listdir(REPO_ROOT)
    assert "config.toml" not in entries and "config-template.toml" not in entries
    assert os.listdir(REPO_ROOT / "files" / "config") == ["config.toml"]


def test_the_committed_configuration_and_requirements_are_unchanged_in_shape():
    text = (REPO_ROOT / "files" / "config" / "config.toml").read_text(encoding="utf-8")
    for key in ("base_directory", "max_sessions", "large_result_warning_threshold"):
        assert key in text
    import tomllib

    # v0.8.2 Phase 6: the base environment's pins are the base project's (env/) (scripts/requirements.txt was retired).
    project = tomllib.loads((REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8"))
    specs = list(project["project"]["dependencies"]) + list(project["dependency-groups"]["dev"])
    assert specs
    for spec in specs:
        assert "==" in spec.split(";", 1)[0], spec


def test_both_root_launchers_are_still_present():
    for launcher in ("Setup_and_Run-audiobook-creation-tool.bat",
                     "Setup_and_Run-audiobook-creation-tool.command"):
        assert (REPO_ROOT / launcher).is_file()


def test_the_current_upstream_screenshot_set_is_exact_and_unchanged():
    """Live master d2be236 replaced the old 22-image guard's source set.

    Verify the fourteen current references and committed bytes; never restore
    retired screenshots just to satisfy a stale guard. v0.8.2 Phase 7 adds, deliberately, the two real native security
    captures: Windows (a genuinely downloaded ZIP's Properties with its folder path redacted) and, from the macOS
    follow-up, macOS 27's Privacy & Security "Open Anyway" for a launcher extracted from a genuinely downloaded,
    quarantined GitHub ZIP (cropped to the Security section: no name, account or path; text metadata stripped).
    """
    import hashlib
    import subprocess

    shots = REPO_ROOT / "files" / "UI-Tool-Screenshots"
    tools = {f"{tool}-UI-({mode}).png" for tool in (
        "Cover-Image", "M4B-Converter", "M4B-Maker", "M4B-Metadata",
        "MP3-Tool", "Preferences-and-Data", "TTS-Audiobook")
        for mode in ("DARK", "LIGHT")}
    assert len(tools) == 14
    security = {"windows-unblock-zip-properties.png":
                "4d28e681da7abee0d2d2143043c576400e3036ab18e7be1626011205bec289fc",
                "macos-open-anyway.png":
                "7c51a9b521f9ad81acd80b777d71ddbcfc8f59af5123da8ca1738007c23d4328"}
    expected = tools | set(security)
    assert set(os.listdir(shots)) == expected
    for name, digest in security.items():
        assert hashlib.sha256((shots / name).read_bytes()).hexdigest() == digest
    tracked = subprocess.check_output(
        ["git", "ls-files", "--", "files/UI-Tool-Screenshots"],
        cwd=REPO_ROOT, text=True).splitlines()
    assert set(tracked) == {f"files/UI-Tool-Screenshots/{name}" for name in expected}
    for name in expected:
        committed = subprocess.check_output(
            ["git", "show", f"HEAD:files/UI-Tool-Screenshots/{name}"], cwd=REPO_ROOT)
        assert (shots / name).read_bytes() == committed


def test_only_the_five_canonical_documents_keep_their_exact_names():
    # v0.8.2 Phase 0A: Feature-Map.md joined the permanent set; active plans live in files/plans/, never here.
    md = REPO_ROOT / "md-instructions"
    entries = set(os.listdir(md))
    assert entries == {"Briefing.md", "Changelog.md", "Decisions.md", "Feature-Map.md", "Handoff.md"}


def test_the_new_modules_ship_and_the_new_tests_do_not():
    """``src/act/`` ships; ``files/`` and ``tests/`` never do. The split must stay strict."""
    for name in ALL_PLAN3_MODULES:
        assert (shared_source(name)).is_file()
    for name in ("test_importing.py", "test_job_control.py", "test_plan3_boundaries.py",
                 "test_import_traversal.py", "test_import_manager.py",
                 "test_import_coordination.py", "test_job_controller.py",
                 "test_job_run_results.py", "test_job_events_eta.py",
                 "test_job_ui.py", "manual_plan3_harness.py"):
        assert suite_file(name).is_file()
        assert not (UNIVERSAL / name).exists()
