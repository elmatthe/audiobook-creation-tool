# Audiobook Creation Tool — Handoff

Current state only, rewritten by P07-D (2026-12-18). It is not a log: each checkpoint's own report, verdicts, run ids and evidence (P03 to P07-C) are word for word in
`files/documentation-history/handoff/Handoff-v0.9.0-P03-to-P07-C.md`, one block per checkpoint, newest first. What the project is: `Briefing.md`; what governs, why and what is
still open: `Decisions.md`; what shipped: `Changelog.md`; where a feature, its source and its tests are: `Feature-Map.md`.

## 1. Snapshot

| | |
|---|---|
| Updated | 2026-12-18, Claude Code (Sonnet 5.5, `claude-sonnet-5-5`) on HOME-MacOS (Apple M4 Pro, macOS 27.0.1), assignment P07-D |
| Branch | `feature/p07-developer-experience`, pushed to `origin`. Read the commit with `git rev-parse HEAD` (a document cannot hold its own commit). P07-D started from `93caf1d2` (tree `285c2dd9…`). |
| Accepted progress | Overall **70%** (P00 to P06 accepted; P06 100%). P07 **50%** (A, B and C independently ACCEPTED WITH QUALIFICATIONS: 3 of 6 checkpoints). |
| Awaiting review | **P07-D** (documents consolidation, with P07-B's bounded native macOS confirmation): done, **not self-accepted**; the figures above do not move until planning reviews it. |
| Not authorized | P07-E, P07-F, P08 and P09; any merge into `master`, tag, release or publication. |
| Release state | v0.8.2 is the published release (tag `v0.8.2` at `7f7ffc9`). v0.9.0 is unreleased; the shipped identity is still 0.8.2 until P09 A. |

## 2. Next action

**STOP for planning's independent review of P07-D.** Recommended next, if it is accepted: **P07-E**, historical resources and evidence organized (`files/documentation-history/`, to which P07-D added five archive files
(three of them in new folders) by the DOC-1 convention; `files/release-history/`; the archived plans including `files/plans/Developer-Experience-Upgrade.md`; the bounded evidence folders under `files/dev-work/`), then P07-F (repository
cleanliness and an agent-navigation review). P07-E keeps the owner's local deletions and `files/plans/archived-plans/` as they are (D-4 is the owner's own work).

## 3. The one open list

Each line says what is open, whose it is and when. The scope and evidence of each qualification is `Decisions.md` §3 (Q-numbers). Nothing here is authorized, retired or waived by being listed.

**P07 (verification and documents)**
1. **P07-D review** (planning). Its record is plan 16.67.
2. **P07-B's native macOS confirmation: done in P07-D**, awaiting acceptance: Ruff 0.17.8 runs natively, the documented command exits 0 over all 638 tracked Python files, the production profile is unchanged (plan 16.67 B).
3. **Manifest qualification, not run (Q8):** `qualification:env/pyproject.toml` and `qualification:env/uv.lock` ("setup and repair qualification owed, both platforms") for the Ruff dev pin, disclosed since P07-B. The dependency-lock guards hold what it would re-check.
4. **Windows confirmation of P07-D's small code change** (one test renamed, one exact table entry removed, one `selection` line added): bounded and optional; nothing in it is platform-specific. Planning's call.
5. **Held qualifications (Q12, Q13, Q14):** the reviewed-feature fallback for a deleted test accounts by feature, not by assertion; three importer tests only list a path; a 3-test Mac/Windows collection difference is untraced.
6. **Reverse-import dependencies remain (Q10):** gate, test-support and developer-tool Python is still routed through the closure; narrowing, not removal, needs the owner.
7. **D-90-1 retirement candidates (Q9):** none authorized or done. **D-90-6 is not open (Q11):** decided and implemented in P04-F5; earlier "still pending" lines were stale.

**Owner decisions pending (Q15):** D-90-3 (old environments and models in the canonical checkouts), D-90-4 (`scripts/project-status.py`), D-90-5 (the `AGENTS.md` §10 wording), and v0.8.2's D-2, D-3, D-4.

**P08 (compatibility and regression closeout)**
8. The restricted Windows `tts.kokoro-local` journey's **release disposition** (Q1): FAIL in every Windows full gate, not waived.
9. The **OmniVoice download-consent requirement** (Q2): uv fetches the engine's packages outside the consent's byte budget; a product decision.
10. The **OmniVoice clone proof and the six deferred previews** (Q3): `test_real_clone_proof` never executes; `files/dev-tools/omnivoice_p1.py` is stale.
11. The OmniVoice Windows Smart App Control investigation (Q4); native Windows and Apple Silicon acceptance, the performance comparison against P01, and the carried qualifications `m4b-scaling`, `edge-low-memory`, `close-during-work`, `macos-native-dialogs`, `macos-kx10`, `macos-visual` (Q5).

**P09 (release preparation) and the owner (Q6, Q7):** no full native gate has run since the P06 closeout; final extracted-copy installation on both platforms, the owner's listening (`listen-kokoro`) and visual acceptance, ACT72-082,
the README, VERSION 0.9.0, deterministic ZIPs; integration, tag and publication only with separate owner authorization.

## 4. What was last proved, and where

| Where | What | Result |
|---|---|---|
| macOS, P07-D, on `93caf1d2` (before P07-D's changes) | `quick` `2026-12-18_224225_quick_2b53`; `regression --component gate` `…224246_regression_7ea5` (853 tests); `focused` `…224943_focused_f992` (87 modules, 5,369 tests: test_execution_plan, test_uv_provisioning, test_dependency_locks, test_macos_foundation, tests/repository, the bootstrap, TTS and FFmpeg-portable tests of the four edited sources, the six edited tests) | PASS; 737 and 5,213 passed, 116 and 156 skipped each within its Darwin rule, 0 failed; `deps`: 3 uv projects exactly pinned, every `uv.lock` matches |
| macOS, P07-D, on the candidate | On the code commit `4d822fcb`: collection `…230728_full_1496` (`--collect-only`); `regression --component gate` `…231746_regression_37f8` (853 tests); `focused` `…232343_focused_9dfb` (14 modules and `tests/repository`: test_uv_provisioning, test_execution_plan, the verification-coverage and surface tests, the lock, foundation, FFmpeg and venv-integrity tests, the gate contract, the two tests that read the Decisions record). The documents were then checked by `quick` (`docnames`, `docs`, `doc-links`), the repository tests, `inventory.py check` and path, citation and fact scripts (plan 16.67 G) | PASS: 16,752 collected in 330 of 330 modules; 737 passed, 0 failed; 1,640 passed, 98 skipped within rule, 0 failed. **Kept:** `…230736_regression_8380` FAILED three SIGINT gate-signal tests because I started it as a background job (it inherits an ignored SIGINT); the same run passes in the foreground |
| Windows, P07-B, on `9227f3d` and `1628760` | `changed --base a2eca58` 7,165 passed, 358 skipped; `regression --component gate` 852 passed; focused contracts 717 passed; collection 16,749 in 330 modules; `quick` fails only `doc-links`, on the owner's local deletions | as recorded (plan 16.65 F) |
| macOS, P07-C, on `012c267` to `ef99cf92` | `regression --component gate` 717 and 727 passed; P07-A's 42 reconstructed selectors 2,212 passed; changed-mode execution of a comment-only `macho.py` edit | PASS |
| Both, P06 closeout, on `6ddc6ec` and `f31376c` | **Full gates.** macOS `0bd7` 16,241 passed, 476 skipped, 0 failed, 49 of 49 journeys, 267 of 267 features. Windows `e5dc` 16,067 passed, 647 skipped, 0 failed, 55 of 56 journeys, 267 of 267 | macOS PASS; Windows FAIL on the one restricted journey (Q1) |

Not re-run since the P06 closeout: any full gate, any journey, the GUI and visual campaigns, native synthesis. Nothing was released, merged or tagged.

## 5. Environment, checkout and owner-local state

- **Checkout:** the one canonical checkout of each device (`AGENTS.md` §10). On this Mac `env/.venv` is the developer interpreter (CPython 3.12.15, pytest 9.1.1, Ruff 0.17.8 installed by P07-D under the owner's authorization), uv 0.13.10 is `env/uv/uv`,
  the profile is `dev`; call `env/.venv/bin/python` by path (the shell's PATH `python3` is the owner's earlier interpreter; use `/usr/bin/python3 -I` for scratch helpers).
- **Commands** (repository root, macOS): `env/.venv/bin/python files/dev-work/verification-gate/verify.py --mode quick|focused|changed|regression …` (`--plan` first); lint
  `env/.venv/bin/ruff check --config env/pyproject.toml src tests files/dev-tools files/dev-work/verification-gate`; the base environment and profile `python src/act/runtime/bootstrap/__main__.py --profile dev`.
  A native gate or journey run starts only when no other session's GUI tests are running on the desktop; another project's non-GUI pytest may share the machine and is left alone.
- **Owner-local state, never staged, restored or cleaned:** on this Mac nine deleted tracked files (four plans under `files/plans/`, three `v0.3.1` reports and two `v0.6.6` package proofs under `files/release-history/`), untracked `scripts/`,
  `files/plans/archived-plans/`, `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md` and `files/run-temp/`; on HOME-PC the owner's deletions differ and include the v0.8.2 Phase 9A review and Application Closeout. `doc-links` therefore
  passes here (no live document links to a Mac deletion) and fails on HOME-PC's working tree, as before (GATE.md and `Decisions.md` §5 keep links to those two files); the committed tree has no broken link.
- **Local-only instruction files are stale and were not edited** (`.claude/CLAUDE.md`, gitignored): they send an agent to `scripts/` for program code (it is `src/act/`), to `md-instructions/DECISIONS.md` and `handoff.md` (exact case is required:
  `Decisions.md`, `Handoff.md`), to a `files/dev/qwen_worker.py` that does not exist, and to the v0.5.0 one-commit-per-drop rule (v0.5.0 only). `AGENTS.md` §10 still names "migration mechanisms and its offline repair cache" (D-90-5, pending).
- **Scratch found and left (not P07-D's):** two abandoned gate scratch folders from 2026-12-07 (`1d5c`, `35a4`; runs `ef18` and `a595`; 5.5 GiB) in the system temporary folder's `act-gate`; `verify.py --audit-scratch` lists them. P07-D removed its own three (1.5 GiB) and the Ruff cache.
- **Protected references** (unchanged by P07-D; the P07-A, P07-B and P07-C commits are in the branch's ancestry): `0.9.0`, `master`, `0.8.2`, tags `v0.8.1` and `v0.8.2`, `feature/p04-bc-candidate`, `feature/p05-shared-services`,
  `feature/p06-feature-refactoring`, `feature/p06b-mp3-refactoring`, `feature/p06c-m4b-maker-refactoring`, `feature/p06d-m4b-converter-refactoring`, `feature/p06e-m4b-metadata-refactoring`, `feature/p06f-tts-refactoring`,
  `feature/p06-closeout-macos`, `feature/p06-closeout-windows`. Historical candidate archives, `dist/`, the packaging allowlist, the clone-reference identities and the settings were not touched.
- **Evidence (ignored):** `files/dev-work/p07d/` (this assignment: `evidence/` run records and diffs, `tools/` the small scripts); earlier `p07a`, `p07b`, `p07c` and the gate's `outputs/`. Each is bounded; P07-E organizes them.

## 6. Where the history is

`Decisions.md` §5 maps every kind of record to its place: the decision entries (2026-11-13 to P07-C), the checkpoint reports (P03 to P07-C), the changelog entries, the feature-map notes, the old Briefing, the plan's outcome sections 16.1 to 16.67
(P04 to P06 are in the plan's section 12 and in the Handoff archive) and `files/release-history/`. The commit before the consolidation is `93caf1d2`.
