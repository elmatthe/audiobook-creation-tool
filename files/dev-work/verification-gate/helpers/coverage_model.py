"""The one coverage inventory, read and held to account (plan section 7). Pure functions over coverage.json and a run's real results.

Four things are kept apart, because a 100% figure on one proves nothing about the next: what was inventoried and reviewed, what is mapped
to a meaningful verification, what was actually satisfied in this run, and optional line coverage. A mapping that names a dead test, an
unknown scenario or a kind of evidence the target cannot give stops a clean run, and a unit test cannot stand in for a native or real-media
requirement.

Verification kinds come in two groups. Routine kinds are what the routine gate itself runs and must satisfy: ``behavior`` (an exact pytest
id), ``native`` and ``media`` (a registered journey that gives that layer), ``control`` (a journey that is a negative control of the gate)
and ``discovery`` (live surface discovery). Release kinds are never satisfied by a routine run, so they keep ``release_ready`` false and stay
visible without failing it: ``qualification`` (a named expensive scenario), ``owner`` (a check only the owner can make) and ``planned`` (a
required behaviour that is missing or known broken, tied to an open issue in the ledger and a later phase). None of them can be written in
place of routine evidence for something the routine gate can check, and none can be approved by an agent.

Schema 2 adds what makes the inventory maintainable: the reviewed index of every discovered surface (static and live), a review stamp per
application source file so a change cannot pass without its mapping being looked at again, the issue ledger, and the feature-map documents
each tool is described in. ``helpers/inventory.py`` gathers those facts from disk; everything here judges them.

Satisfaction is judged per platform (v0.9.0 P04-B/C-R5-B1). A routine item is inapplicable on a platform only where the policy says so
explicitly (``platform_exclusions``); every other item is satisfied only by a pass. Release accountability still needs each platform's
applicable evidence on the same source.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from helpers import surface_discovery

ROUTINE_KINDS = ("behavior", "native", "media", "control", "discovery")
RELEASE_KINDS = ("qualification", "owner", "planned")
KINDS = ROUTINE_KINDS + RELEASE_KINDS
SCENARIO_KINDS = ("native", "media", "control", "discovery")
SIX_TOOLS = ("tts-audiobook", "mp3-tool", "m4b-converter", "m4b-maker", "m4b-metadata-editor", "cover-image")
EXCEPTION_FIELDS = ("approved_by", "scope", "reason", "compensating_check", "review_trigger", "release")
ID_PATTERN = re.compile(r"^ACT\.(TTS|MP3|CONVERTER|MAKER|METADATA|COVER|LAUNCHER|SHARED|SETUP|GATE)(\.[A-Z0-9]+(-[A-Z0-9]+)*)+$")
#: Anything in a feature-map document that looks like a feature id; each must be a real one.
ID_MENTION = re.compile(r"\bACT\.[A-Z][A-Z0-9]*(?:\.[A-Z0-9]+(?:-[A-Z0-9]+)*)+\b")
#: An exact test id in prose would be a second, drifting copy of the mapping.
#: v0.9.0 P04-D: a test id is its repository path below tests/, in an area folder (tests/core/test_x.py::t).
TEST_ID_MENTION = re.compile(r"tests/(?:[A-Za-z0-9_\-]+/)*test_[A-Za-z0-9_]+\.py::")
TEST_ID = re.compile(r"^tests/(?:[A-Za-z0-9_\-]+/)*test_[A-Za-z0-9_.\-]+\.py::[^\s]+$")
#: The last phase completed against the inventory; a planned gap belongs to a later one. Phase 4 built the inventory;
#: v0.7.2 Phase 5 closed its gaps, so none may still claim Phase 5.
INVENTORY_PHASE = 5


@dataclass
class CoverageResult:
    problems: list[str] = field(default_factory=list)
    features: list[dict] = field(default_factory=list)
    inventoried: int = 0
    required: int = 0
    mapped_required: int = 0
    satisfied_required: int = 0
    release_satisfied_required: int = 0
    unsatisfied: list[str] = field(default_factory=list)
    unmapped_required: list[str] = field(default_factory=list)
    release_pending: dict[str, list[str]] = field(default_factory=dict)
    inventory_reviewed: bool = False
    surfaces: dict = field(default_factory=dict)
    issues_open: int = 0
    #: v0.9.0 P04-B/C-R5-B1: the platform judged, the required features with no routine item applicable on it, how many routine items of
    #: required features the policy declares inapplicable there, and each such feature's policy basis.
    platform: str | None = None
    platform_inapplicable: list[str] = field(default_factory=list)
    inapplicable_items: int = 0
    platform_exclusions: dict[str, list[str]] = field(default_factory=dict)

    def record(self) -> dict:
        return {"inventory_reviewed": self.inventory_reviewed, "inventoried": self.inventoried, "required": self.required,
                "mapped_required": self.mapped_required, "satisfied_required": self.satisfied_required,
                "release_satisfied_required": self.release_satisfied_required, "line_coverage": "not collected",
                "unsatisfied": self.unsatisfied, "unmapped_required": self.unmapped_required,
                "release_pending": self.release_pending, "surfaces": self.surfaces, "issues_open": self.issues_open,
                "platform": self.platform, "platform_inapplicable": self.platform_inapplicable,
                "inapplicable_items": self.inapplicable_items, "platform_exclusions": self.platform_exclusions,
                "problems": self.problems}


def verifications_of(feature: dict) -> list[dict]:
    verification = feature.get("verification") or {}
    return list(verification.get("all_of", []))


def routine_of(feature: dict) -> list[dict]:
    return [item for item in verifications_of(feature) if item.get("kind") in ROUTINE_KINDS]


def _open_issues(coverage: dict) -> dict[str, dict]:
    return {issue.get("id"): issue for issue in coverage.get("issues", []) if issue.get("status") == "open"}


def problems_in_inventory(coverage: dict, *, scenarios: dict[str, dict], collected: set[str] | None = None, disk_check=None,
                          required_tools=SIX_TOOLS, qualification_scenarios=(), test_check=None, symbol_check=None) -> list[str]:
    """What is wrong with the mapping itself, whatever any run did.

    ``scenarios`` maps each registered journey to the layers it gives. ``collected`` is this run's exact node ids, when the whole suite was
    collected; ``test_check`` resolves a test id against the test source without collecting (None when it resolves). ``disk_check`` and
    ``symbol_check`` say whether a path, and a symbol in it, exist.
    """
    problems: list[str] = []
    features = coverage.get("features", [])
    ids = {feature.get("id") for feature in features}
    schema = coverage.get("schema_version", 1)
    tools = coverage.get("tools", {})
    open_issues = _open_issues(coverage)
    seen_tools = {feature.get("tool") for feature in features if routine_of(feature)}
    missing_tools = [tool for tool in required_tools if tool not in seen_tools]
    if missing_tools:
        problems.append(f"no feature maps these tools at all: {missing_tools}")
    for feature in features:
        identity = feature.get("id")
        if schema >= 2:
            if not ID_PATTERN.match(str(identity)):
                problems.append(f"{identity!r} is not a feature id (ACT.<FAMILY>.<NAME>, uppercase)")
            if feature.get("tool") not in tools:
                problems.append(f"{identity}: tool {feature.get('tool')!r} is not one of the inventory's tools")
            if not feature.get("source"):
                problems.append(f"{identity}: names no source; every feature is somewhere in the code")
        if feature.get("release_required") and not verifications_of(feature) and not feature.get("exceptions"):
            problems.append(f"{identity} is required and maps to nothing")
        for item in verifications_of(feature):
            problems += _verification_problems(identity, item, scenarios=scenarios, collected=collected, test_check=test_check,
                                               qualification_scenarios=qualification_scenarios, open_issues=open_issues, schema=schema)
        for exception in feature.get("exceptions", []):
            absent = [name for name in EXCEPTION_FIELDS if not exception.get(name)]
            if absent:
                problems.append(f"{identity}: an exception without {absent}")
            elif str(exception.get("approved_by")).strip().lower() != "owner":
                problems.append(f"{identity}: an exception not approved by the owner; agents cannot reduce required coverage")
            elif schema >= 2 and not exception.get("approval_evidence"):
                problems.append(f"{identity}: an owner exception must cite where the owner approved it (approval_evidence)")
        if disk_check is not None:
            for source in feature.get("source", []):
                if not disk_check(source["path"]):
                    problems.append(f"{identity} names source {source['path']}, which does not exist")
                elif symbol_check is not None:
                    for symbol in source.get("symbols", []):
                        if not symbol_check(source["path"], symbol):
                            problems.append(f"{identity} names symbol {symbol} in {source['path']}, which does not exist")
            for selector in feature.get("selection", []):
                if not disk_check(selector):
                    problems.append(f"{identity} selects {selector}, which does not exist")
        for journey in feature.get("journeys", []):
            if scenarios and journey not in scenarios:
                problems.append(f"{identity}: dead journey id {journey}")
    if schema >= 2:
        problems += _surface_problems(coverage, ids)
        problems += _issue_problems(coverage, ids)
        problems += _journey_mapping_problems(features, scenarios)
    return problems


def _verification_problems(identity, item: dict, *, scenarios, collected, test_check, qualification_scenarios, open_issues, schema) -> list[str]:
    kind = item.get("kind")
    if kind not in KINDS or (schema < 2 and kind not in ("behavior", "native", "media")):
        return [f"{identity}: unknown verification kind {kind!r}"]
    if kind == "behavior":
        test = item.get("test", "")
        found = []
        if "::" not in test:
            found.append(f"{identity}: {test!r} is not an exact test id; a module or glob proves nothing")
        elif collected is not None and test not in collected:
            found.append(f"{identity}: dead test id {test}")
        elif test_check is not None and (reason := test_check(test)):
            found.append(f"{identity}: dead test id {test} ({reason})")
        if item.get("scenario"):
            found.append(f"{identity}: a behavior entry names a scenario")
        return found
    if kind in SCENARIO_KINDS:
        scenario_id = item.get("scenario")
        if not scenario_id or item.get("test"):
            return [f"{identity}: a {kind} requirement needs a scenario; a test cannot stand in for it"]
        scenario = scenarios.get(scenario_id)
        if scenario is None:
            return [f"{identity}: dead scenario id {scenario_id}"]
        if scenario.get("layers") is not None and kind not in scenario.get("layers", []):
            return [f"{identity}: scenario {scenario_id} does not give {kind} evidence, only {scenario.get('layers')}"]
        return []
    if kind == "qualification":
        if item.get("scenario") not in qualification_scenarios:
            return [f"{identity}: unknown qualification scenario {item.get('scenario')!r}; known {list(qualification_scenarios)}"]
        return []
    if kind == "owner":
        return [] if item.get("check") and item.get("detail") else [f"{identity}: an owner check needs a check name and what the owner does"]
    # planned: a gap that stays visible until a later phase replaces it with real evidence.
    found = []
    if not item.get("gap"):
        found.append(f"{identity}: a planned entry must say what is missing")
    phase = item.get("phase")
    if not isinstance(phase, int) or phase <= INVENTORY_PHASE:
        found.append(f"{identity}: a planned entry belongs to a later phase than {INVENTORY_PHASE}, not {phase!r}")
    if item.get("issue") not in open_issues:
        found.append(f"{identity}: a planned entry must name an open issue in the ledger, not {item.get('issue')!r}")
    return found


def _surface_problems(coverage: dict, ids: set) -> list[str]:
    problems = []
    surfaces = coverage.get("surfaces", {})
    for key, feature in surfaces.get("static", {}).items():
        if feature not in ids:
            problems.append(f"static surface {key} maps to {feature!r}, which is no feature (a dangling id)")
    for scope, index in surfaces.get("live", {}).items():
        for key, feature in index.items():
            if feature not in ids:
                problems.append(f"live surface {scope}:{key} maps to {feature!r}, which is no feature (a dangling id)")
    return problems


def _issue_problems(coverage: dict, ids: set) -> list[str]:
    problems = []
    seen = set()
    for issue in coverage.get("issues", []):
        identity = issue.get("id")
        if not re.match(r"^ACT72-\d{3}$", str(identity)) or identity in seen:
            problems.append(f"issue {identity!r}: ids are ACT72-nnn and unique")
        seen.add(identity)
        if issue.get("status") not in ("open", "closed"):
            problems.append(f"issue {identity}: status must be open or closed")
        for feature in issue.get("features", []):
            if feature not in ids:
                problems.append(f"issue {identity} names {feature!r}, which is no feature (a dangling id)")
    return problems


def _journey_mapping_problems(features: list[dict], scenarios: dict[str, dict]) -> list[str]:
    """A registered required journey that no feature maps is a workflow outside the inventory."""
    mapped = {item.get("scenario") for feature in features for item in verifications_of(feature)}
    mapped |= {journey for feature in features for journey in feature.get("journeys", [])}
    return [f"a registered journey no feature maps: {scenario}" for scenario, facts in sorted(scenarios.items())
            if facts.get("required", True) and scenario not in mapped]


def discovery_problems(coverage: dict, *, static_found: dict | None, source_paths: list[str] | None,
                       documents: dict[str, str | None] | None, readme: str | None = None) -> list[str]:
    """The inventory held against what is really there: discovered surfaces, unmapped source, and the documents that describe it.

    ``static_found`` is static discovery's result (key -> Surface); ``source_paths`` every application source
    file; ``documents`` the text of each feature-map document by path (None when the file is missing); ``readme`` the map's README.
    """
    problems: list[str] = []
    features = coverage.get("features", [])
    ids = {feature.get("id") for feature in features}
    if static_found is not None:
        problems += surface_discovery.compare_static(coverage.get("surfaces", {}).get("static", {}), static_found)
    if source_paths is not None:
        problems += unmapped_source_problems(coverage, source_paths)
    if documents is not None:
        tools = coverage.get("tools", {})
        for tool, facts in sorted(tools.items()):
            document = facts.get("document")
            text = documents.get(document)
            if text is None:
                problems.append(f"tool {tool}: its feature-map document {document} does not exist")
                continue
            for feature in features:
                if feature.get("tool") == tool and f"`{feature['id']}`" not in text:
                    problems.append(f"{feature['id']} is not described in {document}")
        for document, text in sorted(documents.items()):
            if text is None:
                continue
            for mention in sorted(set(ID_MENTION.findall(text)) - ids):
                problems.append(f"{document} mentions {mention}, which is no feature (a dangling id)")
            if TEST_ID_MENTION.search(text):
                problems.append(f"{document} names an exact test id; the mapping lives only in coverage.json")
        if readme is not None:
            for document in sorted({facts.get("document") for facts in tools.values()}):
                if document and document.rsplit("/", 1)[-1] not in readme:
                    problems.append(f"the feature-map README does not list {document}")
    return problems


def unmapped_source_problems(coverage: dict, paths) -> list[str]:
    """Each application source file named by at least one feature, so nothing the application does is outside the inventory.

    v0.9.0 P01-A retired the per-file review stamps (``source_review`` and ``inventory.py restamp``): a stamp recorded a digest,
    not a review, and every production edit forced a restamp. What the stamps also guarded stays checked: a source or symbol a
    feature names must exist (``problems_in_inventory``), and every application source file must be named by a feature (here)."""
    named = {source.get("path") for feature in coverage.get("features", []) for source in feature.get("source", [])}
    return [f"{path}: no feature names this source file, so what it does is outside the inventory"
            for path in sorted(paths) if path not in named]


PLATFORM_EXCLUSION_KEYS = ("rules", "nodes")


def platform_exclusion_problems(policy: dict) -> list[str]:
    """What is wrong with verification.json's ``coverage.platform_exclusive`` (v0.9.0 P04-B/C-R5-B1).

    Per platform, ``rules`` lists skip rules of that platform which are platform-exclusive; each must exist there and name its exact
    node ids, which are the items it makes inapplicable. ``nodes`` maps a single exact test id to a pattern-only skip rule of that
    platform (one without node ids), which cannot name the item itself. Nothing else is accepted, so nothing can be implied.
    """
    declared = (policy.get("coverage") or {}).get("platform_exclusive")
    if declared is None:
        return []
    if not isinstance(declared, dict):
        return ["coverage.platform_exclusive must map platforms to their explicit exclusions"]
    problems: list[str] = []
    skip_policy = policy.get("skip_policy") or {}
    for platform, block in declared.items():
        if platform == "about":
            continue
        where = f"coverage.platform_exclusive.{platform}"
        if platform not in skip_policy:
            problems.append(f"{where}: {platform!r} has no skip policy")
            continue
        if not isinstance(block, dict) or set(block) - set(PLATFORM_EXCLUSION_KEYS):
            problems.append(f"{where}: only {list(PLATFORM_EXCLUSION_KEYS)} are known")
            continue
        rules = {rule.get("id"): rule for rule in skip_policy[platform]}
        listed = block.get("rules", [])
        if not isinstance(listed, list) or len(set(map(str, listed))) != len(listed):
            problems.append(f"{where}.rules must be a list of unique skip rule ids")
            listed = []
        for rule_id in listed:
            if not isinstance(rule_id, str):  # R5-A4: a list or object would reach the membership test below and raise
                problems.append(f"{where}.rules: {rule_id!r} is not a skip rule id string")
            elif rule_id not in rules:
                problems.append(f"{where}.rules: {rule_id!r} is no {platform} skip rule")
            elif not rules[rule_id].get("nodeids"):
                problems.append(f"{where}.rules: {rule_id} names no exact node ids; map its items one by one under nodes")
        nodes = block.get("nodes", {})
        if not isinstance(nodes, dict):
            problems.append(f"{where}.nodes must map exact test ids to a {platform} skip rule")
            nodes = {}
        for node, rule_id in nodes.items():
            if not TEST_ID.match(str(node)):
                problems.append(f"{where}.nodes: {node!r} is not an exact test id")
            elif not isinstance(rule_id, str):
                problems.append(f"{where}.nodes: {node} names {rule_id!r}, which is not a skip rule id string")
            elif rule_id not in rules:
                problems.append(f"{where}.nodes: {node} names {rule_id!r}, which is no {platform} skip rule")
            elif rules[rule_id].get("nodeids"):
                problems.append(f"{where}.nodes: {node}: {rule_id} names exact node ids; list the rule under rules instead")
    return problems


def platform_exclusions(policy: dict, platform: str) -> dict:
    """The routine items the policy itself declares inapplicable on ``platform``, each with its policy basis (v0.9.0 P04-B/C-R5-B1).

    A test is inapplicable only when ``coverage.platform_exclusive`` names its platform-exclusive skip rule; a journey only when that
    platform's acceptance map classes it ``not-applicable`` (``acceptance.darwin_map``; Windows has no such map, so every journey applies
    there). Nothing is inferred from a reason text, a generic approved skip, a missing node, a runtime refusal or a deferral: such an item
    stays applicable and unsatisfied unless it passed.
    """
    block = ((policy.get("coverage") or {}).get("platform_exclusive") or {}).get(platform) or {}
    rules = {rule.get("id"): rule for rule in (policy.get("skip_policy") or {}).get(platform, [])}
    tests: dict[str, str] = {}
    for rule_id in block.get("rules", []):
        for node in rules.get(rule_id, {}).get("nodeids") or []:
            tests[node] = f"skip_policy.{platform}:{rule_id}"
    for node, rule_id in (block.get("nodes") or {}).items():
        tests[node] = f"skip_policy.{platform}:{rule_id}"
    scenarios: dict[str, str] = {}
    if platform == "darwin":
        for scenario, entry in ((policy.get("acceptance") or {}).get("darwin_map") or {}).items():
            if isinstance(entry, dict) and entry.get("class") == "not-applicable":
                scenarios[scenario] = f"acceptance.darwin_map:{entry.get('reason_id')}"
    return {"platform": platform, "tests": tests, "scenarios": scenarios}


def evaluate(coverage: dict, *, scenarios: dict[str, dict], passed_tests: set[str] | None, passed_scenarios: set[str],
             collected: set[str] | None = None, disk_check=None, required_tools=SIX_TOOLS, qualification_scenarios=(),
             test_check=None, symbol_check=None, exclusions: dict | None = None) -> CoverageResult:
    """Everything above, plus what this run really satisfied. A selection that left something out reports it unsatisfied, never satisfied.

    ``exclusions`` (``platform_exclusions``) names the routine items the policy declares inapplicable on this run's platform. Such an item
    earns nothing and asks nothing. Every other routine item is satisfied only by a pass here: a failure, a skip of any other kind and a
    missing result leave it unsatisfied. A feature is satisfied when at least one routine item applies and every applicable item passed.
    A feature none of whose routine items applies is platform-inapplicable: neither satisfied nor unsatisfied here, and owed by the other
    platform's full run of the same source.
    """
    excluded_tests = (exclusions or {}).get("tests", {})
    excluded_scenarios = (exclusions or {}).get("scenarios", {})
    result = CoverageResult(inventory_reviewed=bool(coverage.get("inventory_reviewed")), platform=(exclusions or {}).get("platform"))
    result.problems = problems_in_inventory(coverage, scenarios=scenarios, collected=collected, disk_check=disk_check,
                                            required_tools=required_tools, qualification_scenarios=qualification_scenarios,
                                            test_check=test_check, symbol_check=symbol_check)
    features = coverage.get("features", [])
    result.inventoried = len(features)
    result.issues_open = len(_open_issues(coverage))
    surfaces = coverage.get("surfaces", {})
    result.surfaces = {"static": len(surfaces.get("static", {})), "live": sum(len(index) for index in surfaces.get("live", {}).values())}
    for feature in features:
        verifications = verifications_of(feature)
        routine = [item for item in verifications if item.get("kind") in ROUTINE_KINDS]
        pending = [item for item in verifications if item.get("kind") in RELEASE_KINDS]
        row = {"id": feature.get("id"), "tool": feature.get("tool"), "required": bool(feature.get("release_required")), "verifications": []}
        applicable: list[bool] = []
        bases: list[str] = []
        for item in verifications:
            kind = item.get("kind")
            basis = (excluded_tests.get(item.get("test")) if kind == "behavior" else
                     excluded_scenarios.get(item.get("scenario")) if kind in SCENARIO_KINDS else None)
            if basis:
                done = False  # inapplicable here: it earns nothing, whatever it did
            elif kind == "behavior":
                done = passed_tests is not None and item.get("test") in passed_tests
            elif kind in SCENARIO_KINDS:
                done = item.get("scenario") in passed_scenarios
            else:
                done = False  # never by a routine run
            row["verifications"].append({**item, "satisfied": done, **({"inapplicable": basis} if basis else {})})
            if kind in ROUTINE_KINDS:
                if basis:
                    bases.append(basis)
                else:
                    applicable.append(done)
        satisfied = bool(applicable) and all(applicable)
        inapplicable_here = bool(routine) and not applicable
        row["satisfied"] = satisfied
        row["platform_inapplicable"] = inapplicable_here
        row["excluded"] = sorted(set(bases))
        row["pending"] = [_pending_label(item) for item in pending]
        result.features.append(row)
        if not feature.get("release_required"):
            continue
        result.required += 1
        if routine:
            result.mapped_required += 1
        else:
            result.unmapped_required.append(str(feature.get("id")))
        if bases:
            result.inapplicable_items += len(bases)
            result.platform_exclusions[str(feature.get("id"))] = sorted(set(bases))
        if satisfied:
            result.satisfied_required += 1
            if not pending:
                result.release_satisfied_required += 1
        elif inapplicable_here:
            result.platform_inapplicable.append(str(feature.get("id")))
        elif routine:
            result.unsatisfied.append(str(feature.get("id")))
        for item in pending:
            waiting = result.release_pending.setdefault(item.get("kind"), [])
            if str(feature.get("id")) not in waiting:  # features, not entries: one feature may need two owner checks
                waiting.append(str(feature.get("id")))
    return result


def _pending_label(item: dict) -> str:
    kind = item.get("kind")
    if kind == "qualification":
        return f"qualification:{item.get('scenario')}"
    if kind == "owner":
        return f"owner:{item.get('check')}"
    return f"planned:{item.get('issue')} (phase {item.get('phase')})"


def report_lines(result: CoverageResult) -> list[str]:
    lines = ["# Coverage", "",
             "These measures are separate on purpose. Mapped proves only that the registered inventory's entries have a target. Satisfied proves what ran here. "
             "Release-pending evidence (qualification, owner checks, planned gaps) is never satisfied by a routine run.", "",
             f"- Inventory reviewed: **{result.inventory_reviewed}** ({result.inventoried} features registered; "
             f"{result.surfaces.get('static', 0)} static and {result.surfaces.get('live', 0)} live surfaces indexed; {result.issues_open} open issues)",
             f"- Required entries mapped: **{result.mapped_required} of {result.required}**",
             f"- Required verifications satisfied in this run: **{result.satisfied_required} of {result.required}**",
             f"- Required entries with nothing release-pending, satisfied here: **{result.release_satisfied_required} of {result.required}**",
             "- Line coverage: not collected", ""]
    if result.platform:
        lines[-1:-1] = [f"- Platform judged: **{result.platform}**. Routine items of required entries the policy declares inapplicable here: "
                        f"**{result.inapplicable_items}** in {len(result.platform_exclusions)} entries; required entries with no routine item "
                        f"applicable here: **{len(result.platform_inapplicable)}** (never credited here: the other platform's full run of the "
                        "same source owes them)"]
    if result.problems:
        lines += ["## Problems", "", *[f"- {problem}" for problem in result.problems], ""]
    if result.unsatisfied:
        lines += ["## Required, not satisfied in this run", "",
                  "Shown whether or not this run's acceptance passed; only a full run whose acceptance passed is held to it.", "",
                  *[f"- `{item}`" for item in result.unsatisfied], ""]
    if result.platform_exclusions:
        lines += [f"## Not applicable on {result.platform}, by explicit policy", ""]
        for item, bases in sorted(result.platform_exclusions.items()):
            state = "no routine item applies here" if item in result.platform_inapplicable else "its other routine items apply"
            lines.append(f"- `{item}`: {state}; basis {', '.join(bases)}")
        lines.append("")
    if result.unmapped_required:
        lines += ["## Required, with no routine evidence at all", "", *[f"- `{item}`" for item in result.unmapped_required], ""]
    if result.release_pending:
        lines += ["## Release-pending", ""]
        for kind, items in sorted(result.release_pending.items()):
            lines.append(f"- {kind}: {len(items)} feature(s): " + ", ".join(f"`{item}`" for item in items))
        lines.append("")
    lines += ["## Features", "", "| Feature | Tool | Required | Satisfied here | Verifications | Pending |", "|---|---|---|---|---|---|"]
    for row in result.features:
        evidence = ", ".join(f"{item.get('kind')}:{item.get('scenario') or item.get('test')}{_evidence_note(item, result.platform)}"
                             for item in row["verifications"] if item.get("kind") in ROUTINE_KINDS) or "none mapped"
        satisfied = f"not applicable on {result.platform}" if row.get("platform_inapplicable") else row["satisfied"]
        lines.append(f"| `{row['id']}` | {row['tool']} | {row['required']} | {satisfied} | {evidence} | {'; '.join(row['pending'])} |")
    return lines


def _evidence_note(item: dict, platform: str | None) -> str:
    if item.get("inapplicable"):
        return f" (not applicable on {platform}: {item['inapplicable']})"
    return "" if item["satisfied"] else " (not here)"
