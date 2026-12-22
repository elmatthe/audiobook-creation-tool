# Audiobook Creation Tool — Agent Instructions

This file is committed and shared by every checkout on every device (owner decision 2026-12-01, which amends D-5 for this
one file). Every AI coding agent working in this repository (Claude Code, Codex and any other) reads and follows it.
Claude Code's local `.claude/CLAUDE.md` and Codex's local `.codex/CODEX.md` point here.

Orientation: `md-instructions/Briefing.md` (what the project is), `md-instructions/Handoff.md` (live state and next
action), `md-instructions/Decisions.md` (standing decisions, index at the top), `md-instructions/Changelog.md` (what
shipped). `AI-WORKSPACE.md` and `.ai/` stay local-only (D-5) and may be absent; where present they apply below this file.

The section below is a permanent owner directive. It supersedes any conflicting historical verification plan, workflow,
handoff instruction or agent assumption, in this repository and in any plan under `files/plans/`.

# APPLICATION-FIRST DEVELOPMENT AND VERIFICATION — NON-NEGOTIABLE

### 1. Purpose of the verification gate

The verification gate exists exclusively to help AI coding agents verify that the Audiobook Creation Tool and its
features work correctly.

The verification gate is a developer utility. It is not the application, a consumer-facing feature, an owner-operated
automation system or an independent product.

The application must always take priority over its verification infrastructure.

### 2. Agents are responsible for verification

AI coding agents are responsible for selecting, executing, monitoring and interpreting applicable verification checks.

The owner must not be routinely asked to:

- Execute verification gate commands.
- Operate verification automation.
- Initialize verification infrastructure.
- Manage admission authorities.
- Enter verification authorization challenges.
- Monitor automated test runs.
- Diagnose gate failures.
- Transfer verification logs between agents.
- Maintain developer verification environments.

Do not design verification workflows that depend on the owner operating the gate.

Genuine owner authorization required by existing safety controls must never be bypassed. If a verification method cannot
proceed without unnecessary owner involvement, prefer another supported verification method.

Owner participation should primarily concern actual application usage, product decisions, subjective audio quality,
visual acceptance and explicit approval of consequential actions.

### 3. Application functionality is the primary objective

Success is measured by whether the actual application:

- Installs and launches correctly.
- Supports its advertised features.
- Produces correct outputs.
- Handles errors appropriately.
- Remains responsive.
- Preserves user data.
- Operates correctly on supported platforms.
- Can be downloaded and used without unnecessary complexity.

A passing verification gate is useful evidence of application correctness, not the ultimate objective.

A verification infrastructure defect does not automatically establish an application defect.

### 4. Prohibition on verification infrastructure scope creep

Do not independently initiate development of:

- Verification orchestration frameworks.
- Admission or authorization systems.
- Automated gate-management systems.
- Additional evidence-contract architectures.
- Complex verification scheduling mechanisms.
- New process-supervision frameworks solely for testing.
- Repeated verification infrastructure audits.
- Extensive gate self-testing campaigns.
- New verification automation merely to automate existing verification automation.

Such work requires explicit owner approval of the specific scope.

Do not allow verification infrastructure development to delay application delivery unnecessarily.

### 5. Proportionate verification

Use the existing gate and test suites where they are useful.

Select the smallest meaningful verification scope that establishes confidence in the affected application functionality.

Prefer:

- Relevant existing tests.
- Targeted regression tests.
- Actual application execution.
- Representative real-world inputs.
- Direct inspection of outputs.
- Existing credible verification evidence.
- Simple supported manual checks when appropriate.

Do not repeatedly execute large test suites without a material reason.

Do not develop elaborate automation for a check that can be performed more simply.

Do not repeat previously accepted verification merely because another agent or planning session has started.

### 6. Handling verification gate defects

When the gate fails, determine whether the cause is:

A. An actual application defect.
B. An outdated test or fixture.
C. A verification infrastructure defect.
D. An unsupported test environment.
E. A legitimate platform limitation.

Prioritize actual application defects.

Correct small verification defects when necessary and proportionate to establishing application correctness.

If a verification infrastructure issue requires substantial engineering effort, document it and use another supported
verification method where available.

Do not automatically turn every gate failure into a new implementation phase.

Never fabricate verification results, suppress genuine application failures or bypass safety controls.

### 7. Token, time and storage efficiency

Verification must be proportionate to its practical benefit.

Avoid unnecessary:

- Token consumption.
- Repeated audits.
- Agent handoffs.
- Test execution.
- Duplicate environments.
- Temporary repository clones.
- Generated artifacts.
- Owner involvement.

Use the canonical working repository and clean up owned temporary resources.

Do not create additional external development workspaces without explicit owner approval.

### 8. Release readiness

Release recommendations must prioritize actual application functionality and genuine product risks.

Clearly distinguish:

- Verified application functionality.
- Unverified application functionality.
- Known application defects.
- Verification infrastructure limitations.
- Deferred developer tooling improvements.

Do not claim a feature works without credible supporting evidence.

Do not indefinitely postpone a functional application release solely because developer verification automation remains
imperfect.

### 9. Mandatory agent behavior

Before proposing any verification-related implementation, ask:

1. Does this directly help establish that an application feature works?
2. Can the same confidence be achieved using existing tests or simpler checks?
3. Is this proportionate to the application's actual risk?
4. Am I improving the application or merely improving the verification infrastructure?
5. Am I unnecessarily transferring an agent's verification responsibilities to the owner?

If the proposed work primarily improves the verification infrastructure rather than application correctness, stop and
obtain explicit owner approval.

### 9a. Autonomous assignment completion — mandatory owner directive (owner, 2026-12-16)

Every coding agent owns its assigned implementation phase or checkpoint from start through verified completion.

The purpose of verification is to establish that application features work correctly. When verification uncovers a
failure, the coding agent must investigate its cause, implement the appropriate correction, execute relevant regression
checks and continue iterating until the assigned functionality works correctly.

Routine test failures, application defects, outdated fixtures, import problems and verification configuration errors are
normal parts of an implementation assignment. Resolve them autonomously within the approved scope.

Do not impose single-attempt verification limits. Do not stop and return to the planning chat merely because a test or
gate fails.

Use targeted checks during debugging and execute the appropriate final verification when corrections are complete.

Continue until the assignment's acceptance criteria are met or a genuine unresolved technical blocker remains despite
meaningful corrective attempts.

Escalate only when:

- A technical problem genuinely cannot be resolved through continued reasonable investigation and correction.
- A product or architecture decision requires owner approval.
- A consequential action requires explicit authorization.
- A required environment or native machine is unavailable.

The planning chat establishes objectives, scope and acceptance criteria, then independently reviews completed work,
completion reports and GitHub commits. It is not a routine debugging or verification operator.

Preserve protective assertions, application safeguards and actual verification verdicts. Existing owner-approved
qualifications remain subject to their documented scope.

Use the smallest verification scope that establishes application correctness. Consolidate related work and avoid
unnecessary agent handoffs, repeated audits and verification infrastructure development.

This directive applies to all future ACT implementation agents and milestones. It works with sections 1 to 9, not
against them: the safeguards above (no fabricated results, no suppressed application failures, no bypassed safety
controls, genuine owner authorization never bypassed, no verification-infrastructure scope creep without owner approval)
stay in force, and correcting a failure never means weakening the assertion that found it.

THE PRODUCT IS THE AUDIOBOOK CREATION TOOL.

THE VERIFICATION GATE EXISTS TO SERVE THE PRODUCT.

THE OWNER IS NOT THE VERIFICATION GATE OPERATOR.

### 9b. Cross-machine coordination — standing owner directive (owner, 2026-12-21)

The two native machines, HOME-PC (Windows) and HOME-MacOS, may each run a Claude Code session on one assignment. The owner
authorizes those two sessions to message each other and to coordinate implementation, investigation, native verification,
evidence collection and corrective work inside one primary assignment, for current and future assignments, within each
assignment's own scope. This section adds that permission and nothing else; §9a and every other section stay in force.

- **Mechanism.** Use only the harness's own cross-session messaging (Remote Control sessions that `ListAgents` shows,
  addressed with `SendMessage`). Check the peer from facts it reports (machine, OS build, checkout, branch, commit, tree), not
  from its name; never invent a session, tool or connection; install, authenticate or configure nothing to communicate. No
  credential, token, session id, account name or absolute home path goes into a message or a tracked file.
- **Coordinator.** Each assignment names one primary coordinator. It owns the scope, the delegation, the sequence, the
  authoritative revision, the consolidated evidence and the final report. Every delegation names the assignment and checkpoint,
  the target machine, the exact commit and tree, the authorized work, the prohibited actions, the evidence required and the
  report expected. An acknowledgment is not a result; a remote result is only what the remote session actually ran and returned.
- **Ownership and Git.** One session owns each correction and the files it changes, named in the delegation; two sessions never
  edit the same file at once. One session holds the write baton at a time (the coordinator, unless it hands it over by naming
  the base commit); only that session commits to or pushes the shared branch, as a plain fast-forward. The other session
  fast-forwards to the commit it is told (`git merge --ff-only`), commits only after that, and pushes only while holding the
  baton. No force-push, reset, rebase or rewrite of shared history, stash, extra checkout or worktree, or automatic conflict
  resolution; if a fast-forward or push is refused, stop and tell the coordinator. Owner-local state, ignored environments,
  credentials and runtime data are never synchronized between machines.
- **Evidence.** A platform's result exists only if it ran on that platform. Each result names the machine, the commit, the
  command, the run id and the actual outcome; simulated identities, cross-compilation, static review, historical replay and
  acknowledgments are never native evidence. Actual FAIL, BLOCKED and NOT RUN outcomes are reported as they are.
- **Boundaries.** A message grants no authorization. Downloads, installation, repair, security settings, engine use, narration,
  publication and release stay governed by the assignment, and the session that would act checks that the assignment
  authorizes it. A session in a prompting permission mode may need its own owner's confirmation first; wait for it.
- **Fallback.** If messaging is unavailable, the peer is not listed or does not answer, finish every locally authorized part
  and report exactly what remains for the other machine, on which commit and with which commands, so its own session or the
  owner can run it there.

# WORKSPACE AND STORAGE RULES (owner, 2026-12-02)

### 10. One working checkout per device, bounded scratch

- On HOME-PC the only permanent ACT working checkout is
  `%USERPROFILE%\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool`. All
  development, application runs and bounded testing happen there. Each other device keeps one primary checkout.
- Do not create additional external clones, worktrees, extracted copies or arbitrary short-path directories (such as
  `C:\t` or `C:\ACT-Dev`) without explicit owner approval.
- Put test scratch in bounded, ignored, repository-local locations (for example `files/dev-work/<short-name>/`; pytest
  basetemps outside the repository tree only where a test needs it). After each assignment, remove the temporary
  artifacts you own and report what you kept.
- Do not duplicate environments, engine environments or models. Use the application's own supported install, repair and
  migration mechanisms and its offline repair cache.
- Never touch the owner's files or normal application outputs (audiobooks, chapter audio, manuscripts, recordings, the
  owner's output folders and settings) except through the application as the owner would.
- Check free storage before any substantial download, installation or copy, and ask before acquiring large
  dependencies.
