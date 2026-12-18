"""Turning a request into tests: ``--test`` selectors, and the routing of a changed-file set (v0.8.2 Phase 1A-1).

A selector is a test identity, never a command fragment: it names a module under ``tests/`` (an area folder, v0.9.0 P04-D) and optionally a node in
it, and nothing else gets through.

Changed routing (:func:`route_changes`) never widens to the whole suite and never quietly selects less. Each changed path
is routed by its kind -- a changed test, a test helper or suite-wide infrastructure, Python source through the reverse
import closure (``helpers/import_closure.py`` ``Closures``, built once per snapshot) and the reviewed feature-to-source
mapping, documents and configuration through the policy's static checks and routes -- and every path that cannot be
routed completely becomes a selection gap that keeps the changed scope from being complete: no route, a reverse closure
over the policy budget that no reviewed feature test answers, a parse failure, a deleted test, a dynamic or platform
obligation. A source over the budget that does have reviewed feature tests (every ``src/act`` module: the import graph is
dense) runs them and owes the regression of each tool it serves, by its ``--component`` id (v0.9.0 P07-A). Gaps keep the
safe checks that were found; they are never turned into "every test".
"""

from __future__ import annotations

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
        for test in self.tests:
            files = closures.closure([test])
            self.closure_of[test] = files
            for path in files:
                self.reach.setdefault(path, set()).add(test)

    def consumers(self, path: str) -> set[str]:
        return set(self.reach.get(path, set())) - {path}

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

    def relocated_tests(self, path: str) -> list[str]:
        """The current test modules with the basename of a deleted test: where it went when it was moved, or renamed with its
        folder, without Git recognising the move."""
        name = path.rsplit("/", 1)[-1]
        return [test for test in self.tests if test.rsplit("/", 1)[-1] == name and test != path]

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

    def record(self) -> dict:
        return {**self.change, "routed": dict(self.routes), "static_checks": list(self.static_checks)}

    def select(self, path: str, tests, why: str) -> None:
        for test in tests:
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
                  known_journeys: list[str]) -> Routing:
    """Route a :class:`helpers.git_changes.ChangeSet`. Pure apart from reading the index it is given."""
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
        _route_one(path, gone, rules, by_source, features, index, routing, budget, native_platform, policy)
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
               routing: Routing, budget: int, native: str, policy: dict) -> None:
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
        # A deleted test never satisfies its own obligation: route where it went (the same module name below tests/), what it
        # verified, or report the gap.
        relocated = index.relocated_tests(path)
        if relocated:
            routing.select(path, relocated, "the same test module under its current place (relocated)")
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
        consumers = index.consumers_of_missing(path) if gone else index.consumers(path)
        named = sorted({test for feature in features for test in _feature_tests(feature)})
        mapped = [test for test in named if index.inventory.is_file(test.split("::", 1)[0])]
        for test in named:
            if test not in mapped:  # R1, C4: a mapped test identity that is gone is a gap, never silently dropped
                routing.gap(test, f"{path}: the reviewed feature mapping names a test module that does not exist", "missing")
        if mapped:
            routing.select(path, mapped, "the reviewed feature mapping of this source")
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
