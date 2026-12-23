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
found by the test functions it defined, not by its file name alone (v0.9.0 P07-C), and is *resolved* only function by function (v0.9.0 P07-B):
a successor that keeps the function's body (verified), a recorded retirement in ``coverage.json`` (retired), or a reviewed feature route
that still has tests; a name, alone, only finds candidates, which run. What nothing accounts for is a ``deleted-test`` gap, so a partial
relocation is a truthful partial selection, never COMPLETE. A rename never discharges what the old path was for when it changes what the
file is (``classification``) or is only statically checked. Gaps keep the safe checks that were found; they are never turned into
"every test".
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass, field, replace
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
#: v0.9.0 P07-B (C-R1): a function name is how a deleted test is *found*, not proof that it moved. A same-named function in a
#: current module corroborates it only when it keeps this share of the old body (the Dice coefficient of the two bodies' AST
#: tokens: 9,958 of the 9,967 test functions the real P04-D relocation moved keep at least 0.9; two unrelated functions of today's
#: suite reach 0.7 once in 2,900 pairs). A same name with another body is an unresolved responsibility, not a successor.
SAME_TEST = 0.7
#: The same, in the module Git's own rename detection paired the deleted one with: two independent corroborations (the file's content,
#: then the function's name and half its body). The real P04-D relocation edited 37 guard tests as it moved them, all in the paired
#: module, mostly at 0.6 to 0.69 (their path literals were repointed); a name over less than half the body is a different test.
SAME_TEST_PAIRED = 0.5
#: ``coverage.json`` ``macos.census_reconciliation`` categories that record a test as authorized to retire (its product or its
#: installer route is gone). The one place a retirement is recorded; the others (renamed, parameters changed, unresolved) are not.
RETIRING = ("retired-product", "retired-installer-or-migration")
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


def _test_functions(source: str | None):
    """Every ``test_*`` function (top level, in a class or nested) of a Python module's text; None when there is no readable text."""
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    return [node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")]


def defined_tests(source: str | None) -> frozenset[str] | None:
    """The names of the test functions (top level or in a class) a Python module defines, from its text, or None when there is no
    readable text. A module's test functions are what identifies it when its path changes."""
    functions = _test_functions(source)
    return None if functions is None else frozenset(node.name for node in functions)


def _body_tokens(function) -> Counter:
    """What a test function does, as a multiset of AST tokens: node kinds, the names, attributes and arguments it uses and its
    literals (cut short). The docstring is left out (it says what the test is for, not what it does), and so are the decorators and
    the signature, so a test moved into a class or given another fixture keeps its body."""
    body = list(function.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    tokens: Counter = Counter()
    for statement in body:
        for node in ast.walk(statement):
            kind = type(node).__name__
            if isinstance(node, ast.Name):
                kind += ":" + node.id
            elif isinstance(node, ast.Attribute):
                kind += "." + node.attr
            elif isinstance(node, ast.arg):
                kind += ":" + node.arg
            elif isinstance(node, ast.Constant):
                kind += "=" + repr(node.value)[:24]
            tokens[kind] += 1
    return tokens


def defined_bodies(source: str | None) -> dict[str, Counter] | None:
    """``{test function name: the tokens of its body}`` of a module's text (a name defined twice in it is the sum of both), or None
    when there is no readable text (v0.9.0 P07-B)."""
    functions = _test_functions(source)
    if functions is None:
        return None
    found: dict[str, Counter] = {}
    for function in functions:
        found.setdefault(function.name, Counter()).update(_body_tokens(function))
    return found


def body_similarity(first: Counter, second: Counter) -> float:
    """The share two test bodies have in common, 0 to 1 (the Dice coefficient of their token multisets); two empty bodies are one."""
    total = sum(first.values()) + sum(second.values())
    return 2 * sum((first & second).values()) / total if total else 1.0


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


@dataclass
class Correspondence:
    """What became of the test functions of a deleted test module (v0.9.0 P07-B). Kept apart, never merged into one verdict:

    * ``verified``: a current module defines the function and keeps at least ``SAME_TEST`` of its body (a name alone is not this);
    * ``retired``: ``coverage.json`` records the function as authorized to retire (``RETIRING``), with its category;
    * ``unresolved``: nothing accounts for it, with why (no successor, or the same name over another body);
    * ``modules``: the current modules that carry any of the names. They exist and run, corroborated or not.

    ``paired`` and ``uncompared`` are the cases where no function could be compared (the old text could not be read, or defined no
    test): ``paired`` is the current test module Git's own rename detection paired the old path with (credible corroboration);
    ``uncompared`` says why only the module name was left (discovery, never evidence), which keeps the responsibility unresolved."""

    modules: list[str] = field(default_factory=list)
    verified: dict[str, str] = field(default_factory=dict)
    retired: dict[str, str] = field(default_factory=dict)
    unresolved: dict[str, str] = field(default_factory=dict)
    total: int = 0
    paired: str | None = None
    uncompared: str = ""

    @property
    def resolved(self) -> bool:
        """Every responsibility is accounted for (verified, retired or Git-paired); nothing is left to a name."""
        return not self.unresolved and not self.uncompared

    def summary(self) -> str:
        if self.paired:
            return f"Git paired it with {self.paired} by content (its test functions were not compared)"
        if self.uncompared:
            return self.uncompared
        parts = [f"{len(self.verified)} of its {self.total} test function(s) verified (a successor of the same name keeps its body)"]
        if self.retired:
            parts.append(f"{len(self.retired)} retired by a record in coverage.json")
        if self.unresolved:
            shown = "; ".join(f"{name} ({why})" for name, why in list(self.unresolved.items())[:4])
            parts.append(f"{len(self.unresolved)} unresolved: {shown}" + (" ..." if len(self.unresolved) > 4 else ""))
        return ", ".join(parts)


def recorded_retirements(coverage: dict) -> dict[str, dict[str, str]]:
    """``{test module: {function: category}}`` of every test ``coverage.json`` records as authorized to retire
    (``macos.census_reconciliation`` entries of a ``RETIRING`` category). The ids there are node ids; a parametrization and a class are
    not part of the function. The one place a retirement is recorded: a deleted test that is not here and has no successor is unresolved."""
    found: dict[str, dict[str, str]] = {}
    for entry in coverage.get("macos", {}).get("census_reconciliation", {}).get("entries", []):
        if entry.get("category") not in RETIRING:
            continue
        module, _, node = str(entry.get("id", "")).partition("::")
        function = node.rsplit("::", 1)[-1].split("[", 1)[0]
        if module and function:
            found.setdefault(module, {})[function] = entry["category"]
    return found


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
        self._bodies: dict[str, dict[str, Counter]] = {}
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

    def test_bodies(self, test: str) -> dict[str, Counter]:
        """The token bodies of the test functions a current test module defines (:func:`defined_bodies`), parsed once, and only for
        a module a deleted test's function names point to."""
        if test not in self._bodies:
            try:
                self._bodies[test] = defined_bodies(self.inventory.read_text(test)) or {}
            except (OSError, repo_files.UnsafePath):
                self._bodies[test] = {}
        return self._bodies[test]

    def relocated_tests(self, path: str, old_source: str | None = None, *, paired: str | None = None,
                        retired: dict[str, str] | None = None) -> Correspondence:
        """What became of a deleted test module's test functions (v0.9.0 P07-B; before it a name alone moved a test).

        With the module's text as Git held it (``old_source``) each of its test functions is accounted for, one by one: *verified*
        when a current module defines a function of that name and keeps at least ``SAME_TEST`` of its body; *retired* when
        ``retired`` (``coverage.json``'s recorded retirements of this module, ``{function: category}``) names it; *unresolved*
        otherwise (no successor, or the same name over another body). A name that more than ``GENERIC_TEST_NAME`` modules define
        says nothing and is no successor. The current modules that carry any of the names are returned either way (``modules``):
        they exist and run, so a partial relocation is selected truthfully and says what is missing.

        Without the old text, or when it defined no test function, nothing can be compared: the module name only finds candidates
        (a name is not evidence), unless Git's own comparison of the content paired the old path with a current test module
        (``paired``, a rename Git detected), which is the one credible corroboration left."""
        old = defined_bodies(old_source)
        if not old:
            if paired in self.tests:
                return Correspondence(paired=paired)
            why = "its text could not be read from Git" if old is None else "it defined no test function"
            name = path.rsplit("/", 1)[-1]
            return Correspondence(modules=[test for test in self.tests if test.rsplit("/", 1)[-1] == name and test != path],
                                  uncompared=f"{why}, so only its module name is left, and a name is not evidence that it moved")
        carriers = self._carriers()
        found = Correspondence(total=len(old))
        modules: set[str] = set()

        def account(function: str, holders: list[str], absent: str) -> None:
            modules.update(holders)
            scores = [(body_similarity(old[function], self.test_bodies(holder).get(function, Counter())), holder) for holder in holders]
            kept = [(score, holder) for score, holder in scores if score >= (SAME_TEST_PAIRED if holder == paired else SAME_TEST)]
            if kept:
                found.verified[function] = max(kept)[1]
            elif retired and function in retired:
                found.retired[function] = retired[function]
            elif holders:
                found.unresolved[function] = (f"the name exists in {len(holders)} module(s), but none keeps {SAME_TEST:.0%} of the body"
                                              + (f" ({SAME_TEST_PAIRED:.0%} in the module Git paired it with)" if paired in holders else "")
                                              + f" (best {max(scores)[0]:.0%})")
            else:
                found.unresolved[function] = absent

        generic = [function for function in old if len(carriers.get(function, ())) > GENERIC_TEST_NAME]
        for function in old:
            if function not in generic:
                account(function, sorted(carriers.get(function, set()) - {path}), "no successor")
        # A name many modules define (``test_it``, and the per-tool preparation tests that share theirs) says nothing by itself, and a
        # trivial body would match anywhere. It counts only in a module that already carries part of this one by names that identify
        # it (the same module, moved), and then its body must still be kept.
        anchors = set(found.verified.values())
        for function in generic:
            account(function, sorted(carriers.get(function, set()) & anchors), "a name too many modules define is no evidence")
        found.modules = sorted(modules)
        return found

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
    #: v0.9.0 P07-B: the one credible corroboration left for a deleted test whose text Git cannot give (a rename Git itself detected)
    #: and the one place a retirement is recorded (coverage.json), both read once.
    context = DeletedTestContext(renames={change.old_path: change.path for change in changes.changes
                                          if change.status == "R" and change.old_path},
                                 retirements=recorded_retirements(coverage))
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
        _route_one(path, gone, rules, by_source, features, index, routing, budget, native_platform, policy, old_source, context)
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
    # found the move and the new path has routes, the old side is that move, not a second unresolved path, but only when the move
    # keeps what the file is (v0.9.0 P07-B, C-R2): a move into another classification (production source to a test helper, source
    # to a document) changes what the file is responsible for, and a destination that is only statically checked cannot discharge a
    # behavioral obligation. A deleted test's own functions are accounted for one by one in ``_route_one`` and are never cleared here.
    for change in changes.changes:
        old, new = change.old_path, change.path
        if (change.status != "R" or not old or not index.inventory.is_file(new) or index.inventory.exists(old)):
            continue
        kinds = {item.split(" ", 1)[0] for item in routing.routes.get(new, ())}
        if not kinds & {"test", "check"}:
            continue
        open_gaps = [gap for gap in routing.gaps if gap.subject == old and gap.kind == "unmapped"]
        if not open_gaps:
            continue
        before, after = classification(old), classification(new)
        if before != after:
            why = f"it moves from {before} to {after}, which changes what it is responsible for"
        elif before != "static" and "test" not in kinds:
            why = "its new path is only statically checked, which cannot stand in for the behavior of code"
        else:
            for gap in open_gaps:
                routing.gaps.remove(gap)
                routing.routes[old].remove(f"gap {gap.kind}")
            routing.routes[old].append(f"renamed to {new}; see its test routes" if "test" in kinds
                                       else f"renamed to {new}; see its static checks")
            continue
        for gap in open_gaps:
            routing.gaps[routing.gaps.index(gap)] = replace(
                gap, reason=gap.reason + f" (renamed to {new}, but {why}: the new path's routes do not discharge it)")
        routing.routes[old].append(f"renamed to {new}, but {why}; the gap stays")
    return routing


@dataclass(frozen=True)
class DeletedTestContext:
    """What a deleted test module is judged against besides the code tree: the renames Git itself detected (old path to new) and the
    retirements ``coverage.json`` records (``recorded_retirements``)."""

    renames: dict = field(default_factory=dict)
    retirements: dict = field(default_factory=dict)


def classification(path: str) -> str:
    """What a path is for routing: ``test`` (a test module), ``test-support`` (other Python of the suite), ``gate`` (the gate's own
    Python), ``dev-tool``, ``production`` (``scripts/`` and ``src/``) or ``static`` (documents, configuration and the rest). A rename
    that changes it is not the same file moved (v0.9.0 P07-B)."""
    if not path.endswith(".py"):
        return "static"
    if path.startswith((TEST_PREFIX, *LEGACY_TEST_PREFIXES)):
        return "test" if path.rsplit("/", 1)[-1].startswith("test_") else "test-support"
    if path.startswith(GATE_PREFIX):
        return "gate"
    if path.startswith("files/dev-tools/"):
        return "dev-tool"
    return "production" if path.startswith(("scripts/", "src/")) else "static"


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
               routing: Routing, budget: int, native: str, policy: dict, old_source=None,
               context: DeletedTestContext | None = None) -> None:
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
        _route_deleted_test(path, all_features, index, routing, old_source, context or DeletedTestContext())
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


def _route_deleted_test(path: str, all_features: list[dict], index: ReverseIndex, routing: Routing, old_source,
                        context: DeletedTestContext) -> None:
    """A deleted test never satisfies its own obligation. Its test functions are accounted for one by one (v0.9.0 P07-B, C-R1):
    *verified* where a current module keeps the function's body, *retired* where ``coverage.json`` records the retirement,
    *carried* where a reviewed feature that names the module still has other reviewed tests, *unresolved* otherwise. Every current
    module that carries any of its names runs (a truthful partial selection), and so do the surviving reviewed tests of its
    features; only an unresolved responsibility keeps the plan INCOMPLETE, and it is named. A function name or a module name finds
    candidates and is never evidence of its own; Git's rename detection is, where the text cannot be read."""
    found = index.relocated_tests(path, old_source(path) if old_source is not None else None, paired=context.renames.get(path),
                                  retired=context.retirements.get(path))
    if found.paired:
        routing.routes.setdefault(path, []).append(f"renamed to {found.paired}; see its test routes")
    if found.modules:
        routing.select(path, found.modules, f"the current test module(s) that carry its test names ({found.summary()})")
    surviving = sorted({test for feature in _features_naming(path, all_features) for test in _feature_tests(feature)
                        if test.split("::", 1)[0] != path and index.inventory.is_file(test.split("::", 1)[0])})
    if surviving:
        routing.select(path, surviving, "the surviving tests of the features the deleted test verified")
    if found.resolved or surviving:
        return  # accounted for: by its own functions, a Git rename, a recorded retirement or the reviewed feature mapping
    routing.gap(path, "a deleted test whose responsibility is not accounted for: " + found.summary()
                + ("; the modules that carry its names run, but a name is not evidence" if found.modules else "; no surviving test "
                   "or feature route covers what it verified")
                + ". A moved function needs a successor that keeps its body, a retired one a record in coverage.json "
                  "(macos.census_reconciliation), a feature route its reviewed mapping", "deleted-test")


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
