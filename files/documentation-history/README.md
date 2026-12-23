# Historical records: where they are and how to read them

The one index of retained history, added by v0.9.0 P07-E (2026-12-19). It is **not current instruction**. The current state is in the five documents of `md-instructions/`
([Briefing](../../md-instructions/Briefing.md), [Handoff](../../md-instructions/Handoff.md), [Feature-Map](../../md-instructions/Feature-Map.md),
[Decisions](../../md-instructions/Decisions.md), [Changelog](../../md-instructions/Changelog.md)). Come here only to find the record behind a statement.
[Decisions §5](../../md-instructions/Decisions.md) says which record answers which question; this file says what each record is, where it came from and how far to trust it.

## 1. Reading rules

1. **A record is never rewritten.** It is moved unchanged, and this file adds the context. Where a record carries a status of its own ("Active implementation plan", "awaiting review"), that
   status describes the record's own date, not today.
2. **An archive is byte-for-byte its source.** An archive that holds a whole file has the same Git blob as the original; one that holds a section is an exact byte range of the original.
   Check with `git rev-parse HEAD:<archive>` against `git rev-parse <commit>:<original path>` (section 2 names both). The four DOC-1 archives of 2026-11-27 each begin with a header written by that
   commit (its provenance paragraph, not original text), and the Decisions archive of v0.6.7 to v0.7.3 ends one entry with that commit's note on out-of-order entries; everything else in them is original text in original order.
3. **Relative links are as written.** A link inside an archived record was written for the folder in its "Original location" column and is not maintained: resolve it from that folder, or
   from the commit named. Links inside `Decisions-v0.8.0-to-v0.9.0-P07-C.md`, `Handoff-…`, `Briefing-…`, `Feature-Map-…` and the Changelog archive were written for `md-instructions/`; links inside the
   moved plan of section 3 were written for `files/plans/`.
4. **Tracked does not mean present.** An owner's working tree may delete tracked historical files; Git still holds them. Nine tracked files are absent in the Mac owner's tree and 17 in the Windows owner's (the nine, plus
   eight more plans: sections 3 and 4 say which). Nothing here restores, moves or absorbs them.
5. **History is not loaded as context.** Do not read an archive whole: `grep -n` for the date or checkpoint (the archives are newest first) and read the block.

## 2. The five canonical documents' archives (DOC-1)

Every file below is under `files/documentation-history/`. The first column is the path inside it.

| Archive | Holds | Original location and source | Retained as, and cutoff |
|---|---|---|---|
| `decisions/Decisions-v0.5.0-to-v0.6.6.md` | Decisions entries 2026-07-06 to 2026-09-30 (v0.5.0 to v0.6.6) | `md-instructions/Decisions.md` at `dabb02d3`; archived by `b1a28d58` (v0.8.2 Phase 2, DOC-1, 2026-11-27) | Original entries (105 of 106 chunks exact; the 106th is the DOC-1 header). Superseded: the controlling decisions are carried into `Decisions.md` §2 |
| `decisions/Decisions-v0.6.7-to-v0.7.3.md` | Entries October to 12 November 2026 (v0.6.7 to v0.7.3), and eight out-of-order entries | same source and commit | Original entries (83 of 85 chunks exact; the other two are the DOC-1 header and the chunk that ends with DOC-1's out-of-order note) |
| `decisions/Decisions-v0.8.0-to-v0.9.0-P07-C.md` | 201 entries 2026-11-13 to 2026-12-18 (v0.8.0 Phase 1 to P07) with the old 68 KB index | `md-instructions/Decisions.md` at `93caf1d2` | Whole file, same blob (`b78b463a…`). **Cutoff: commit `93caf1d2`** (P07-B's documents commit, the parent of P07-D's two commits); see the note below |
| `handoff/Handoff-v0.9.0-P03-to-P07-C.md` | The Handoff's checkpoint reports P03 to P07-B with verdicts, run ids and evidence; its snapshot and open-issue sections | `md-instructions/Handoff.md` at `93caf1d2` | Whole file, same blob (`599bcf04…`); cutoff `93caf1d2`; newest block is P07-B |
| `briefing/Briefing-v0.9.0-through-P07-C.md` | The Briefing with its v0.9.0 status chronology and the retired-verification history | `md-instructions/Briefing.md` at `93caf1d2` | Whole file, same blob (`f1283e6c…`); cutoff `93caf1d2` |
| `feature-map/Feature-Map-v0.9.0-checkpoint-notes-through-P07-C.md` | Per-checkpoint feature-map notes and the detailed-map list | `md-instructions/Feature-Map.md` at `93caf1d2` | Whole file, same blob (`b272e35b…`); cutoff `93caf1d2` (P07-B changed no map, so it has no P07-B note) |
| `changelog/Changelog-v0.9.0-checkpoints-through-P07-B.md` | The `[Unreleased] — v0.9.0` section's per-checkpoint entries | `md-instructions/Changelog.md` at `93caf1d2`, bytes 2382 to 45568 (lines 32 to 581) | Exact byte range; cutoff `93caf1d2`. The live Changelog's released sections were not touched |
| `changelog/Changelog-v0.6.7-to-v0.7.3.md` | Changelog sections `[0.7.3]` down to `[0.7.0]` and the plain `[Unreleased]` block of that era | `md-instructions/Changelog.md` at `dabb02d3`; archived by `b1a28d58` | Original sections (23 of 24 chunks exact; the other is the DOC-1 header) |
| `changelog/Changelog-v0.1.0-to-v0.6.6.md` | Changelog sections v0.1.0 to v0.6.6 | same | Original sections (13 of 14 chunks exact; the other is the DOC-1 header) |

**The cutoff of the four names ending `P07-C` (and the Changelog's `P07-B`).** P07 checkpoints did not run in alphabetical order: P07-C was done and accepted before P07-B. When P07-D archived the documents, the
last commit before its consolidation was `93caf1d2`, P07-B's own documents commit, so each of the five P07-D archives above (the rows from `Decisions-v0.8.0-to-v0.9.0-P07-C.md` to `Changelog-v0.9.0-checkpoints-through-P07-B.md`) holds the record **through `93caf1d2`, P07-A, P07-B and P07-C all included**. The four older DOC-1 archives (the two Decisions and the two Changelog files of 2026-11-27) have no such cutoff: their source is `dabb02d3` and each holds the period its row names. `P07-C` in the Decisions,
Handoff, Briefing and Feature-Map names is the last checkpoint in the accepted order of record, not the end of the content; the Changelog archive says `P07-B` because that section's newest entry is P07-B's.
The names were kept because P07-D's accepted commit messages, plan 16.67 and the live documents cite them. The older record of P07-D itself and of everything after it is in the live documents and plan 16.67 onward.

## 3. Plans

| Record | Type and scope | Status | Dependencies and limits |
|---|---|---|---|
| `files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md` | The v0.9.0 architecture plan: requirements, the roadmap P00 to P09, owner decisions and every checkpoint outcome (16.1 onward) | **Authoritative, the active plan.** Stays at this path | `verify.py` and `GATE.md` name it. Sections 16.1 to 16.59 and 16.61 onward are outcome records: each is history as of its date |
| `files/documentation-history/plans/Developer-Experience-Upgrade.md` | The v0.8.2 developer-experience plan (Revisions 1 to 51, 2026-11-25 to 2026-12-01): its phases 0 to 9, from the document contract and DOC-1 to uv adoption and the Phase 9 review | **Superseded** by the v0.9.0 plan on 2026-12-02. Its first line still reads "Active implementation plan" as of its last revision | **Moved by P07-E** from `files/plans/Developer-Experience-Upgrade.md` (a rename, same blob). Its 42 relative links (39 to `ACT-v0.8.2-Phase9A-Review.md`, 3 to `../../md-instructions/Decisions.md`) were written for `files/plans/`: resolve them from there. **At its original path, pinned:** `git show 93caf1d2:files/plans/Developer-Experience-Upgrade.md`, or [on GitHub](https://github.com/elmatthe/audiobook-creation-tool/blob/93caf1d264b68410ead56af481aa76bfb6b800aa/files/plans/Developer-Experience-Upgrade.md) (`93caf1d2` is the accepted P07-D starting snapshot; the blob there is `42d61980…`, the same as here, and all 42 links resolve in that tree as written) |
| `files/plans/ACT-v0.8.2-Phase9A-Review.md` (518 KB) | The v0.8.2 independent review, Phase 9A and its 9B dispositions | Historical; its banner says the owner-operated gate workflow is superseded (2026-12-01). Supporting evidence | Linked by `GATE.md`, `Decisions.md` §5 and the released Changelog sections: stays in place |
| `files/plans/ACT-v0.8.2-Application-Closeout.md` | The v0.8.2 application closeout (2026-12-01), including the Windows limitations (OmniVoice under Smart App Control) | Historical; the record for those limitations | Linked by `Decisions.md` (Q4) and the Changelog: stays in place |
| `files/plans/ACT-v0.8.2-Phase3A-Windows-uv-Feasibility.md`, `…Phase3B-macOS-uv-Feasibility.md`, `files/plans/phase3a-uv-examples/` | The two uv feasibility reports (agent-run, not independently reviewed) and their example manifests | Historical supporting evidence; their findings are implemented in `env/` | The Phase 3B report links an example by relative path: move the folder with it |
| `files/plans/ACT-v0.8.0-MacOS-Compatibility-and-Verification-Implementation-Plan.md` | The Apple Silicon compatibility plan (2026-11-14, Revision 1 2026-11-15) | Historical: implemented in v0.8.0 to v0.8.2 | None outside the archives |
| `files/plans/ACT-v0.8.0-OmniVoice-Integration-Plan-v0.7.3-Baseline.md` | The v0.8.0 OmniVoice integration plan | Historical | None |
| `files/plans/ACT-v0.8.1-Implementation-Roadmap-DRAFT.md` | The v0.8.1 planning draft (2026-11-17), "not a request to begin implementation" | Historical draft | None outside the archives |
| `files/plans/ASTRA-ARCHITECTURE-SPIKE-VERDICT.md` | The sanitized Phase 1A architecture spike report (2026-11-25) | Historical investigation, "not implementation evidence" | Named by the moved plan and by a codex summary |
| `files/plans/P04-B-C-Migration-Handoff.md` | The P04-B/C atomic-migration handoff (2026-12-09) | Historical: P04 is accepted and done | Its link to the v0.9.0 plan is relative to `files/plans/` |
| `files/plans/ACT-v0.7.0-P05B-Stage4B2-Artifact-Foundation.md`, `…4B3A-Authority.md`, `…4B3B-Offline-Execution.md`, `ACT-v0.7.2-Phase7A-M4B-Converter-Baseline-and-Design.md` | The P05B stage contracts (v0.7.0) and the M4B Converter split baseline and design (v0.7.2 Phase 7A) | Historical. **Tracked, but absent from this Mac owner's working tree** (the owner's own archiving, D-4; the Phase 7A copy is in the untracked `files/plans/archived-plans/`) | `coverage.json` and the detailed map `m4b-converter.md` cite Phase 7A by path: do not move |

## 4. Release history (`files/release-history/`)

| Record | Type and scope | Status | Dependencies and limits |
|---|---|---|---|
| `ACT-README-Release-History-v0.7.3-to-v0.8.1.md` | The README's release notes and verification records for v0.7.3 to v0.8.1, moved verbatim from the README at `5859c860…` by v0.8.2 Phase 7 (commit `9c30a776`, 2026-11-29) | Historical; the record of what each release claimed and did not qualify | `tests/runtime/test_long_paths.py` reads it by path; `README.md` links its commit-pinned copy. Its `#…` links point into the old README |
| `ACT-v0.7.3-Owner-Acceptance.md` | The owner's PASS of v0.7.3 and the Windows packaging authorization (2026-11-12, HOME-PC) | Historical; the acceptance record | Cited by a `coverage.json` entry: do not move |
| `ACT-v0.8.0-Windows-Release-Acceptance.md` | The v0.8.0 Windows maintainer-exception acceptance (2026-11-14) | Historical; the acceptance record | Cited by the released Changelog section and the README archive |
| `ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md` | The v0.8.1 acceptance, PASS WITH LIMITATIONS (2026-11-20) | Historical; the acceptance record | Cited by the Changelog and the README archive |
| `MACOS-DEBUG-v0.3.1.md`, `MACOS-FIX-REPORT-v0.3.1.md`, `WINDOWS-RELEASE-HANDOFF-v0.3.1.md` | The v0.3.1 macOS debug plan, its fix report and the Windows release handoff (July 2026, commit `a7044d4d`) | Historical, oldest records; **tracked, absent from this Mac owner's working tree** | `MACOS-DEBUG` names `MACOS-FIX-REPORT` |
| `v0.6.6-rc-package-proof.json` (source `3bb74258`), `v0.6.6-integration-package-proof.json` (source `1e100e98`) | The v0.6.6 release-candidate and integration package proofs: archive names, sizes, SHA-256 and member lists (2026-09-30) | Historical evidence of what those archives held; **tracked, absent from this Mac owner's working tree** | The integration proof names the rc proof |
| `ACT-v0.8.0-HOME-PC-Cleanup.md` | HOME-PC's disk cleanup before the macOS transfer (2026-11-14), "local record, not committed" | **Not tracked.** Owner-local; never absorbed | |

## 5. Other tracked records

- **`files/dev-work/phase9-remote-review/`** (six reports, 2026-11-12): the v0.7.2 Phase 9 independent reviews, the remediation and the final PR-readiness record. Historical. `tests/verification/test_verification_gate_contract.py`
  classifies its top-level Markdown as history and `coverage.json` and that gate test cite the reports by path in the resolution text of the ACT72 items: they stay where they are.
- **`files/codex-summary-for-remote-access/`** (three published review summaries, 2026-11-27): the v0.8.2 Phase 1A-1 R2 and R3 independent reviews and the verification-simplification investigation. **Deleted by the owner on `master` on 2026-12-03 (`cf2ab5b0`)**, a deletion v0.9.0's integration keeps;
  the files stay readable in Git at `e5433d0`. `GATE.md` and `verify.py` still classify the path as documentation.
- **`files/dev-work/feature-map/`** is **not history**: the nine detailed maps `Feature-Map.md` points to. A test pins the exact set.

## 6. Local and ignored evidence (not in Git)

Described, not linked: these exist on one machine and are the owner's or an earlier assignment's. Nothing is removed by an agent without the owner's authorization (`GATE.md`, retention and cleanup).

| Class | What it is | Where | Rule |
|---|---|---|---|
| A. Current verification inputs | The gate, its policy and ledgers, reference digests and baselines | tracked `files/dev-work/verification-gate/` (`verify.py`, `GATE.md`, `coverage.json`, `verification.json`, `helpers/`, `journeys/`, `adapters/`, `baselines/`, `fixtures/`, `qualification/`, `scaling/` with `reference.json`) | Changed only by an assignment that owns it |
| B. Retained or release-relevant evidence | Gate run folders a document or the plan cites; candidate and release archives; the approved clone references | ignored `files/dev-work/verification-gate/outputs/`; `files/releases/candidates/`; `dist/`; `files/Archives/`; tracked `src/act/resources/voices/` (six identities in `clone_references.py`) | Kept while cited; the newest run of each mode is always kept; archives never touched |
| C. Useful historical evidence | The checkpoint folders earlier assignments left, most cited by a document, the plan or a test | ignored `files/dev-work/<checkpoint>/` | Kept while cited; unreferenced ones are reported, never removed |
| D. Reproducible generated material | Pytest base directories, numba caches, development interpreters and uv caches, stale bytecode | inside the folders above (`tmp/`, `pytest-tmp`, `pt-*`, `c.tmp`, `devvenv`, …), `files/tests/__pycache__`, the system temporary folder's `act-gate` | Cleanup candidates only, listed in plan 16.69 D; none authorized |
| E. Owner-local or protected | The owner's deletions, `scripts/`, `files/plans/archived-plans/`, `files/run-temp/`, listening packs, environments, models, registered worktrees, settings | as named | Never reset, restored, cleaned or staged (`Decisions.md` §2 F) |
| F. Unknown | Early folders no tracked file mentions, unreadable `ACT-permits-*` folders | `files/dev-work/{ac1,ac3,ac4,act070-*,…}` | Left alone and reported |

## 7. What fixes a record in place

A record that a test, the gate or a ledger reads by path stays at that path until the reader changes under an assignment that owns it: `files/release-history/ACT-README-Release-History-v0.7.3-to-v0.8.1.md`
(`test_long_paths.py`); `files/release-history/ACT-v0.7.3-Owner-Acceptance.md`, `files/plans/ACT-v0.7.2-Phase7A-M4B-Converter-Baseline-and-Design.md` and the `phase9-remote-review/` reports (`coverage.json`);
`files/dev-work/phase9-remote-review/*.md` (the history rule in `test_verification_gate_contract.py`); the three history roots `files/plans/`, `files/release-history/` and `files/documentation-history/`
(the gate's `docs` routing, `verify.py` and `verification.json`); `decisions/*.md` here (two tests read the Decisions record as `Decisions.md` plus those files); the Phase 9A review and the Application Closeout
(`GATE.md` links, which `quick`'s `doc-links` resolves). A move into any other folder would fall outside the gate's documentation routing, which names these three roots (`verify.py`, `verification.json`).

## 8. Known limits

- Nine tracked historical files are absent from the Mac owner's tree and 17 from the Windows owner's (twelve plans and the same five release-history records; sections 3 and 4). A pull that renames or changes a file an owner deleted may report a conflict for that path only: P07-F's fast-forward of P07-E's rename of `Developer-Experience-Upgrade.md` onto the Windows tree, where the owner had deleted it, completed without one.
- The relative links in the archives and in the moved plan are not repaired by design (rule 3).
- Mixed line endings: the archived Decisions has two CRLF lines and the Changelog (`-text`) 113; a plain `git add` of such a file at a new path would normalize them, so the archives were registered from the original blob.
- The older DOC-1 archives' exactness is chunk-level (the headers are DOC-1's); the newer five are whole blobs or one exact range.
