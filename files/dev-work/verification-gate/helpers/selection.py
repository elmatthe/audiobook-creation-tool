"""Turning a request into tests: ``--test`` selectors, and the routing of a changed-file set (v0.8.2 Phase 1A-1).

A selector is a test identity, never a command fragment: it names a module under ``tests/`` (an area folder, v0.9.0 P04-D) and optionally a node in
it, and nothing else gets through.

Changed routing (:func:`route_changes`) never widens to the whole suite and never quietly selects less. Each changed path
is routed by its kind -- a changed test, a test helper or suite-wide infrastructure, Python source through the reverse
import closure (``helpers/import_closure.py`` ``Closures``, built once per snapshot) and the reviewed feature-to-source
mapping, documents and configuration through the policy's static checks and routes -- and every path that cannot be
routed completely becomes a selection gap that keeps the changed scope from being complete: no route, a reverse closure
over the policy budget that no reviewed feature test answers, a parse failure, a deleted test, a dynamic or platform
obligation. A production source (``src/act``) runs its reviewed feature tests and the test modules that import it themselves
(one hop, within the budget: the whole reverse closure reaches 197 or more of the 330 test modules from every module and
discriminates nothing), and owes the regression of each tool it serves, by its ``--component`` id (v0.9.0 P07-A, P07-C). A deleted test is
found by the test functions it defined, not by its file name alone (v0.9.0 P07-C). Gaps keep the safe checks that were found;
they are never turned into "every test".
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

from helpers import repo_files
from helpers.execution_plan import Entry

#: v0.9.0 P04-D: a test module lives in an area folder below tests/ (tests/core/test_x.py, tests/features/mp3/test_y.py);
#: each folder name is plain (no dots, so no ``.``/``..`` component), and the module part is matched as before.
_SELECTOR = re.compile(r"^tests/(?:[A-Za-z0-9_\-]+/)*test_[A-Za-z0-9_.\-]+\.py(::[^\x00-\x1f;&|<>`$\"']+)?$")
TEST_PREFIX = "tests/"
GATE_PREFIX = "files/dev-work/verification-gate/"
#: Where changed Python is routed through the import closure and the feature mapping. ``src/`` (the ``act`` package, v0.9.0
#: P04-A) is production source like ``scripts/``: a module there no test reaches and no feature maps is an ``unmapped`` gap.
PYTHON_ROOTS = ("scripts/", "src/", TEST_PREFIX, GATE_PREFIX, "files/dev-tools/")
#: v0.9.0 P07-C: the application's own source. Its tests are the reviewed feature tests plus the test modules that import the module
#: themselves (one hop): the transitive closure reaches 197 or more of the 330 test modules (median 317) from every ``src/act`` module and discriminates nothing,
#: while 157 of 166 modules are imported by 40 or fewer (median 11) and 161 have a reviewed test among their importers.
PRODUCTION_ROOTS = ("src/",)
#: A test function name that more than this many current modules define is no evidence that a module moved (``test_it``).
GENERIC_TEST_NAME = 3
#: Where the suite lived before v0.9.0 P04-D. A deleted module there is routed to the test of the same name below ``tests/``
#: (a diff against a base older than P04-D still shows these paths).
LEGACY_TEST_PREFIXES = ("files/tests/",)


class SelectorError(ValueError):
    """A ``--test`` value that is not a test identity."""


def parse_selector(raw: str) -> str:
    """The normalized selector. The file part is normalized -- a backslash and ``/`` alike, ``./`` and empty components dropped
    (Phase 1A-1 R1, H4) -- and the node id is taken as written. Its canonical on-disk spelling is established at resolution
    (``execution_plan.canonical_selector``), against the checkout's no-follow inventory."""
    path, separator, node = raw.partition("::")
    normalized = repo_files.normalize(path) if path == path.strip() else None
    candidate = (normalized or "") + separator + node
    if normalized is None or candidate != candidate.strip() or not _SELECTOR.match(candidate) or ".." in path:
        raise SelectorError(f"{raw!r} is not a test identity (expected tests/<area>/test_<name>.py or "
                            "tests/<area>/test_<name>.py::<node>)")
    return candidate


def module_name(selector: str) -> str:
    return selector.split("::", 1)[0].rsplit("/", 1)[-1]


def in_suite_order(selectors) -> list[str]:
    """Selectors by module name, as the suite itself runs: tests here are sensitive to import order."""
    return sorted(dict.fromkeys(selectors), key=lambda item: (module_name(item), item))


def defined_tests(source: str | None) -> frozenset[str] | None:
    """The names of the test functions (top level or in a class) a Python module defines, from its text, or None when there is no
    readable text. A module's test functions are what identifies it when its path changes."""
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    return frozenset(node.name for node in ast.walk(tree)
                     if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"))


def matches(path: str, entry: str) -> bool:
    """An exact path, or a directory entry (ending in ``/``) at a path-component boundary."""
    return path.startswith(entry) if entry.endswith("/") else path == entry


def journeys_for_changes(paths, routes: dict, known: list[str]) -> list[str]:
    """The native and real-media journeys a change reaches through ``acceptance.journey_routes``. Since Phase 1A-1 these are
    suggested native obligations of a changed plan, never journeys it runs. An id the policy no longer knows is dropped."""
    chosen: list[str] = []
    for path in sorted(paths):
        for prefix, scenarios in routes.items():
            if path == prefix or path.startswith(prefix):
                chosen.extend(known if scenarios == "all" else scenarios)
    known_set = set(known)
    return [item for item in dict.fromkeys(chosen) if item in known_set]


# --------------------------------------------------------------------------- #
#  Reverse dependencies, built once per snapshot
# --------------------------------------------------------------------------- #
class ReverseIndex:
    """Which test modules reach a file through their static import closure. Every test module's closure is computed once
    (``Closures`` memoises each file's edges), and the reverse map is built once from those closures."""

    def __init__(self, root: Path, closures) -> None:
        self.root = Path(root)
        self.closures = closures
        #: The one no-follow inventory of the snapshot, shared with the closures and the classifier (R1, C1).
        self.inventory = getattr(closures, "inventory", None) or repo_files.Inventory(self.root)
        # v0.9.0 P04-D: every test module below tests/, in its area folder (rglob; tests/ itself held them all before).
        self.tests = sorted(path.relative_to(self.root).as_posix() for path in (self.root / TEST_PREFIX).rglob("test_*.py"))
        self.reach: dict[str, set[str]] = {}
        self.closure_of: dict[str, set[str]] = {}
        #: v0.9.0 P07-C: file -> the test modules that import it themselves (one hop of the same edges the closures follow).
        self.direct: dict[str, set[str]] = {}
        self._names: dict[str, frozenset[str]] = {}
        self._carried: dict[str, set[str]] | None = None
        for test in self.tests:
            files = closures.closure([test])
            self.closure_of[test] = files
            for path in files:
                self.reach.setdefault(path, set()).add(test)
            for path in closures.edges(test):
                self.direct.setdefault(path, set()).add(test)

    def consumers(self, path: str) -> set[str]:
        return set(self.reach.get(path, set())) - {path}

    def importers(self, path: str) -> set[str]:
        """The test modules that import ``path`` themselves, not through another module: the correspondence of a production
        module with the tests written against it. A hub imported by most of the suite has many; a leaf a handful."""
        return set(self.direct.get(path, set())) - {path}

    def consumers_of_missing(self, path: str) -> set[str]:
        """Tests reaching a module that no longer exists: by the dotted names their closures import (resolved or not) and
        by literal file names, so a deleted or renamed-away module still finds who used it."""
        stem = path.rsplit("/", 1)[-1].removesuffix(".py")
        dotted = set()
        for root in PYTHON_ROOTS:
            if path.startswith(root):
                relative = path[len(root):].removesuffix(".py").removesuffix("/__init__")
                dotted.add(relative.replace("/", "."))
        dotted.add(stem)
        found = set()
        for test, files in self.closure_of.items():
            for name in (test, *files):
                imported = self.closures.names.get(name, set())
                if any(item == d or item.endswith("." + d) or item.startswith(d + ".") for item in imported for d in dotted):
                    found.add(test)
                    break
        return found

    def test_names(self, test: str) -> frozenset[str]:
        """The test functions a current test module defines, read once and only when a deleted test asks."""
        if test not in self._names:
            try:
                self._names[test] = defined_tests(self.inventory.read_text(test)) or frozenset()
            except (OSError, repo_files.UnsafePath):
                self._names[test] = frozenset()
        return self._names[test]

    def _carriers(self) -> dict[str, set[str]]:
        """Test function name -> the current test modules that define it (every module is read once, on the first deleted test)."""
        if self._carried is None:
            self._carried = {}
            for test in self.tests:
                for name in self.test_names(test):
                    self._carried.setdefault(name, set()).add(test)
        return self._carried

    def relocated_tests(self, path: str, old_names: frozenset[str] | None = None) -> tuple[list[str], str]:
        """Where a deleted test module went, and how that is known. Identity is the test functions: with the deleted module's
        (``old_names``, read from Git) its successors are the current modules that define some of them, whatever they are now
        called (a move, a rename, a split across modules). A name that more than ``GENERIC_TEST_NAME`` modules define says nothing
        about identity and does not count. A module that merely shares the old module's name, and carries none of its tests, is
        another test, not its successor. Without the old text (None), or when it defined no test function, only the name is left,
        and the reason says it was not compared."""
        name = path.rsplit("/", 1)[-1]
        if not old_names:
            return ([test for test in self.tests if test.rsplit("/", 1)[-1] == name and test != path],
                    "the same module name; its test functions could not be compared")
        carriers = self._carriers()
        found = {test for old in old_names if len(carriers.get(old, ())) <= GENERIC_TEST_NAME for test in carriers.get(old, ())}
        return sorted(found - {path}), "carries its test functions"

    def ambiguous_edges(self) -> list[tuple[str, str, tuple[str, ...], set[str]]]:
        """Phase 1A-1 R2 (C4): every ambiguous import edge whose importer some test reaches (or is a test), with its
        candidates and everything reachable through them: ``(importer, dotted name, candidates, reached through them)``."""
        found = []
        for (importer, dotted), candidates in sorted(getattr(self.closures, "ambiguous_candidates", {}).items()):
            if importer not in self.reach and importer not in self.closure_of:
                continue  # no test reaches it: which candidate it loads decides nothing a selection runs
            found.append((importer, dotted, candidates, set(self.closures.closure(list(candidates)))))
        return found

    def unparsed_tests(self) -> list[str]:
        return sorted(name for name in self.closures.unparsed if name.startswith(TEST_PREFIX))

    def uncertain_helpers(self) -> list[str]:
        """Files outside ``tests/`` that some test reaches but whose own imports are unknown: unparsed, or not read
        because they are linked or irregular (R1, C4). A changed source those tests might reach through them cannot be
        routed completely."""
        unknown = set(self.closures.unparsed) | set(getattr(self.closures, "unsafe", ()))
        return sorted(name for name in unknown if not name.startswith(TEST_PREFIX)
                      and (name in self.reach or any(name in files for files in self.closure_of.values())))


@dataclass
class Routing:
    """A changed plan's selection: what runs, which static checks apply, what is owed, what is not resolved."""

    relevant: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    static_checks: list[str] = field(default_factory=list)
    reasons: list[tuple[str, str]] = field(default_factory=list)
    obligations: list[Entry] = field(default_factory=list)
    gaps: list[Entry] = field(default_factory=list)
    change: dict = field(default_factory=dict)
    routes: dict[str, list[str]] = field(default_factory=dict)
    #: v0.9.0 P07-C: what was selected only because it imports a changed production module (``derived``), and what was selected for
    #: any other reason (``firm``: the test itself changed, a policy route, a reviewed feature test). A derived test that cannot
    #: run here (heavyweight) stays a named qualification obligation; it is not a selection gap, because nothing about it changed.
    derived: set[str] = field(default_factory=set)
    firm: set[str] = field(default_factory=set)

    def record(self) -> dict:
        return {**self.change, "routed": dict(self.routes), "static_checks": list(self.static_checks)}

    def exempt_from_withheld_gap(self) -> set[str]:
        return self.derived - self.firm

    def select(self, path: str, tests, why: str, *, derived: bool = False) -> None:
        for test in tests:
            (self.derived if derived else self.firm).add(test)
            if test not in self.tests:
                self.tests.append(test)
            self.reasons.append((test, f"{path}: {why}"))
        self.routes.setdefault(path, []).extend(f"test {test}" for test in tests)

    def check(self, path: str, checks, why: str) -> None:
        for check in checks:
            if check not in self.static_checks:
                self.static_checks.append(check)
            self.reasons.append((check, f"{path}: {why}"))
        self.routes.setdefault(path, []).extend(f"check {check}" for check in checks)

    def gap(self, path: str, reason: str, kind: str = "unresolved") -> None:
        self.gaps.append(Entry(path, reason, kind))
        self.routes.setdefault(path, []).append(f"gap {kind}")

    def owe(self, subject: str, reason: str, kind: str) -> None:
        if not any(item.subject == subject and item.kind == kind for item in self.obligations):
            self.obligations.append(Entry(subject, reason, kind))


def regression_component(policy: dict, tool: str) -> str | None:
    """The ``--mode regression --component`` id that runs exactly one tool's feature tests (policy ``regression.components``),
    or None. Features name their tool as ``coverage.json`` does (``mp3-tool``); the command takes the component's own id
    (``mp3``), so an obligation must be spelled with the latter or nobody can run it."""
    components = policy.get("regression", {}).get("components", {})
    exact = [name for name, spec in components.items() if list(spec.get("tools", [])) == [tool]]
    return exact[0] if len(exact) == 1 else None


def _first(policy_map: dict, path: str):
    return next((value for key, value in policy_map.items() if matches(path, key)), None)


def route_changes(changes, policy: dict, coverage: dict, index: ReverseIndex, *, native_platform: str,
                  known_journeys: list[str], old_source=None) -> Routing:
    """Route a :class:`helpers.git_changes.ChangeSet`. Pure apart from reading the index it is given and, for a deleted test,
    ``old_source`` (``path -> text or None``, the module as Git held it: ``git_changes.old_source_reader``)."""
    rules = policy.get("changed", {})
    budget = int(rules.get("max_routed_modules", 40))
    routing = Routing(change=changes.record())
    for violation in changes.violations:
        routing.gap("local-only", violation, "policy-violation")
    for problem in changes.problems:
        routing.gap(problem.split(":", 1)[0], problem, "unreadable")
    features = coverage.get("features", [])
    by_source: dict[str, list[dict]] = {}
    for feature in features:
        for source in feature.get("source", []):
            by_source.setdefault(source.get("path", ""), []).append(feature)
    for test in index.unparsed_tests():
        routing.gap(test, "this test module could not be parsed, so what it depends on is unknown", "unparsed")
    uncertain = index.uncertain_helpers()
    ambiguous = index.ambiguous_edges()
    dynamic = sorted(getattr(index.closures, "dynamic", ()))
    if dynamic:
        routing.routes.setdefault("dynamic-imports", []).append(f"{len(dynamic)} file(s) import a computed name; their "
                                                                 "targets are covered only by explicit routes and mappings")
    for path in changes.paths():
        routing.relevant.append(path)
        kind = index.inventory.classify(path)
        if kind in (repo_files.LINK, repo_files.INSIDE_LINK, repo_files.UNSUPPORTED, repo_files.AMBIGUOUS,
                    repo_files.OUTSIDE):
            routing.gap(path, f"a {kind} path: never followed or read, so it cannot be routed", "unsafe")
            continue
        # The working tree decides what runs (R1, C3): a path deleted in the index but present again is routed as present.
        gone = not index.inventory.exists(path)
        _route_one(path, gone, rules, by_source, features, index, routing, budget, native_platform, policy, old_source)
        if path.endswith(".py") and path.startswith(PYTHON_ROOTS) and not path.startswith(TEST_PREFIX):
            for helper in uncertain:
                if helper != path:
                    routing.gap(path, f"the import closure through {helper} is unknown (unparsed or not followed): a test "
                                      "reaching this source through it cannot be found", "unparsed")
        for importer, dotted, candidates, through in ambiguous:
            if path == importer or path in candidates or path in through:
                routing.gap(path, f"{importer} imports {dotted!r}, which resolves to {len(candidates)} files ({', '.join(candidates)}): "
                                  "which one a test loads is not known statically, so this change cannot be routed completely",
                            "ambiguous")
        for journey in journeys_for_changes([path], policy.get("acceptance", {}).get("journey_routes", {}), known_journeys):
            routing.owe(f"journey:{journey}", f"{path}: suggested native journey (qualification or full)", "native")
    # Both sides of a move still route independently, and the old path, gone, can have no consumer or route of its own. When Git
    # found the move and the new path has routes (tests or static checks), the old side is that move, not a second unresolved
    # path. A move whose new path has none keeps both gaps.
    for change in changes.changes:
        old, new = change.old_path, change.path
        if (change.status != "R" or not old or not index.inventory.is_file(new) or index.inventory.exists(old)):
            continue
        kinds = {item.split(" ", 1)[0] for item in routing.routes.get(new, ())}
        if not kinds & {"test", "check"}:
            continue
        cleared = [gap for gap in routing.gaps if gap.subject == old and gap.kind in ("unmapped", "deleted-test")]
        for gap in cleared:
            routing.gaps.remove(gap)
            routing.routes[old].remove(f"gap {gap.kind}")
        if cleared:
            routing.routes[old].append(f"renamed to {new}; see its test routes" if "test" in kinds
                                       else f"renamed to {new}; see its static checks")
    return routing


def _feature_tests(feature: dict) -> list[str]:
    tests = list(feature.get("selection", []))
    tests += [item["test"] for item in (feature.get("verification") or {}).get("all_of", [])
              if item.get("kind") == "behavior" and item.get("test")]
    return list(dict.fromkeys(tests))


def _platform_obligation(path: str, features: list[dict], native: str, routing: Routing) -> None:
    parts = set(re.split(r"[/_.\-]", path.lower()))
    targets = set()
    if "macos" in parts or "darwin" in parts:
        targets.add("macos")
    if "windows" in parts or "win32" in parts:
        targets.add("windows")
    for feature in features:
        targets.update(feature.get("applicability", {}).get("platforms", []))
    for target in sorted(targets - {native}):
        routing.owe(f"platform:{target}", f"{path}: needs native {target} verification; a {native} result cannot discharge it",
                    "platform")


def _route_one(path: str, gone: bool, rules: dict, by_source: dict, all_features: list[dict], index: ReverseIndex,
               routing: Routing, budget: int, native: str, policy: dict, old_source=None) -> None:
    features = by_source.get(path, [])
    routed = _first(rules.get("routes", {}), path)
    static = _first(rules.get("static", {}), path)
    owed = _first(rules.get("obligations", {}), path)
    if static:
        routing.check(path, static, "static check route")
    if owed:
        routing.owe(f"{owed.get('kind', 'archive')}:{path}", f"{path}: {owed.get('why', '')}", owed.get("kind", "archive"))
    if routed:
        routing.select(path, routed, "policy route")
    _platform_obligation(path, features, native, routing)
    suite_wide = _first(rules.get("suite_wide", {}), path)
    is_test_module = path.endswith(".py") and path.rsplit("/", 1)[-1].startswith("test_")
    if is_test_module and path.startswith(TEST_PREFIX) and not gone:
        routing.select(path, [path], "a changed test")
        return
    if is_test_module and gone and path.startswith((TEST_PREFIX, *LEGACY_TEST_PREFIXES)):
        # A deleted test never satisfies its own obligation: route where it went (the current module that carries its test
        # functions; the same module name alone when its text cannot be read), what it verified, or report the gap. A module
        # with its name but none of its tests is another test, not this one's successor (v0.9.0 P07-C).
        old = defined_tests(old_source(path)) if old_source is not None else None
        relocated, how = index.relocated_tests(path, old)
        if relocated:
            carried = set().union(*(index.test_names(test) for test in relocated)) & (old or set())
            lost = len(old - carried) if old else 0
            routing.select(path, relocated, f"the current test module that {how} (relocated)"
                           + (f"; {lost} of its {len(old)} test function(s) have no successor" if lost else ""))
            return
        surviving = sorted({test for feature in _features_naming(path, all_features) for test in _feature_tests(feature)
                            if test.split("::", 1)[0] != path and index.inventory.is_file(test.split("::", 1)[0])})
        if surviving:
            routing.select(path, surviving, "the surviving tests of the features the deleted test verified")
        else:
            routing.gap(path, "a deleted test: no surviving test or feature route covers what it verified", "deleted-test")
        return
    if suite_wide is not None:
        routing.select(path, suite_wide, "representative controls for suite-wide test infrastructure")
        routing.gap(path, "suite-wide test infrastructure: every test depends on it; representative controls are selected and "
                          "a broader regression run is owed", "over-budget")
        return
    if path.endswith(".py") and path.startswith(PYTHON_ROOTS):
        if path in index.closures.unparsed:
            routing.gap(path, "it could not be parsed, so its consumers are unknown", "unparsed")
        production = path.startswith(PRODUCTION_ROOTS)
        # A production module is reached by the tests that import it themselves; the rest of the graph is dense and says nothing.
        consumers = (index.consumers_of_missing(path) if gone else index.importers(path) if production
                     else index.consumers(path))
        named = sorted({test for feature in features for test in _feature_tests(feature)})
        mapped = [test for test in named if index.inventory.is_file(test.split("::", 1)[0])]
        for test in named:
            if test not in mapped:  # R1, C4: a mapped test identity that is gone is a gap, never silently dropped
                routing.gap(test, f"{path}: the reviewed feature mapping names a test module that does not exist", "missing")
        if mapped:
            routing.select(path, mapped, "the reviewed feature mapping of this source")
        if production:
            _route_production(path, gone, features, mapped, bool(routed), consumers, routing, budget, policy)
            return
        if len(consumers) > budget:
            why = (f"{len(consumers)} test modules reach it, over the {budget}-module budget: the reviewed feature tests of "
                   "this source are selected and run, and the dependents are owed through the component regression")
            owed = _owe_components(routing, path, features, policy, why)
            if mapped and owed:
                # The path is resolved: its reviewed tests run and what they cannot reach is a named, runnable obligation.
                return
            routing.gap(path, why if mapped else
                        f"{len(consumers)} test modules reach it, over the {budget}-module budget, and no reviewed feature "
                        "test names it: nothing can be selected for it", "over-budget")
            return
        if consumers:
            routing.select(path, sorted(consumers), "reverse import closure" + (" of the deleted module" if gone else ""))
            return
        if not (mapped or routed):
            # A static check (config, documents) never stands in for the behaviour of Python source (R1, C4).
            routing.gap(path, ("a deleted module that no test imported" if gone else "no test reaches this source "
                               "(dynamic import, subprocess target or untested)"), "unmapped")
        return
    if not (routed or static or owed):
        routing.gap(path, "no policy route covers this path", "unmapped")


def _route_production(path: str, gone: bool, features: list[dict], mapped: list[str], routed: bool, importers: set[str],
                      routing: Routing, budget: int, policy: dict) -> None:
    """The tests and obligations of a changed ``src/act`` module (v0.9.0 P07-C), beside the reviewed feature tests already selected.

    * The test modules that import it themselves run, up to the budget. A hub imported by more (the launcher, the job and output
      layers, the process and FFmpeg utilities) runs only its reviewed feature tests: nobody wrote those importers against it.
    * What depends on it through other modules is owed through the regression component of each tool its features belong to
      (``component:<id>``, a command that exists), never run and never dropped.
    * Unknown stays visible: a module no reviewed feature names is an ``unmapped`` gap even when tests import it (its component
      cannot be named), and one that no feature names and too many tests import is ``over-budget``. Nothing resolves by a name."""
    over = len(importers) > budget
    selected = bool(mapped or routed)
    if importers and not over:
        routing.select(path, sorted(importers), "the test modules that import it" + (" (by the names a deleted module had)" if gone else " themselves"),
                       derived=True)
        selected = True
    if over:
        why = (f"{len(importers)} test modules import it, over the {budget}-module budget: the reviewed feature tests of this source "
               "are selected and run, and the dependents are owed through the component regression")
    else:
        why = (f"the {len(importers)} test module(s) that import it run with its reviewed feature tests; what depends on it through "
               "other modules is owed through the component regression")
    owed = _owe_components(routing, path, features, policy, why) if features else False
    if features and selected and owed:
        return  # resolved: its tests run, and what they cannot reach is a named, runnable obligation
    if not features:
        if not routed:
            routing.gap(path, (f"{len(importers)} test modules import it, over the {budget}-module budget, and no reviewed feature "
                               "test names it: nothing can be selected for it" if over else
                               ("a deleted module that no test imported" if gone and not importers else
                                "no reviewed feature names it, so its component regression cannot be named"
                                + (f" (the {len(importers)} test module(s) that import it run)" if importers else
                                   "; no test imports it (dynamic import, subprocess target or untested)"))),
                        "over-budget" if over else "unmapped")
        return
    if over:
        routing.gap(path, why if mapped else
                    f"{len(importers)} test modules import it, over the {budget}-module budget, and no reviewed feature "
                    "test names it: nothing can be selected for it", "over-budget")


def _owe_components(routing: Routing, path: str, features: list[dict], policy: dict, why: str) -> bool:
    """Owe the regression of each tool the source's features belong to, by the component id ``--component`` takes. False
    (and a gap for each such tool) when a tool has no component of its own, so an obligation is never unrunnable."""
    complete = True
    for tool in dict.fromkeys(feature.get("tool") for feature in features):
        component = regression_component(policy, str(tool))
        if component is None:
            routing.gap(path, f"no regression component names the tool {tool!r}, so its regression cannot be run", "unmapped")
            complete = False
            continue
        routing.owe(f"component:{component}", f"{path}: {why}", "regression")
    return complete and bool(features)


def _features_naming(test: str, features: list[dict]) -> list[dict]:
    return [feature for feature in features if any(item.split("::", 1)[0] == test for item in _feature_tests(feature))]
