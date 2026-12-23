# ACT v0.9.0 — Architecture and Codebase Simplification (master implementation plan)

Status: **P00, P01 and P02 accepted (P01 QUALIFIED PASS, its full gate stays a recorded FAIL; P02-A to P02-C accepted
with qualifications; P02-D QUALIFIED PASS / ACCEPTED and overall P02 QUALIFIED PASS / ACCEPTED, as recorded in the P03-A
assignment, 2026-12-05). Overall accepted milestone progress: 40%. P03-A (central environment path authority and
manifest relocation) done 2026-12-06 and accepted (16.29). P03-B (stage-0 tooling and launchers) done 2026-12-06 (16.31),
reviewed FAIL / HOLD on one macOS stage-0 defect (P03-B-F01); P03-B-R1 corrected it (16.33); P03-B QUALIFIED PASS /
ACCEPTED, P03-B-R1 PASS / ACCEPTED. P03-C (environments into `env/`) done 2026-12-06 (16.35), QUALIFIED PASS / ACCEPTED.
P03-D Windows (native acceptance and the canonical checkout's rebuild in `env/`) done 2026-12-06 (16.37), QUALIFIED PASS /
ACCEPTED (recorded by P03-D macOS). P03-D macOS (native Apple Silicon acceptance and the canonical Mac checkout's rebuild
in `env/`) done 2026-12-07 (16.39), QUALIFIED PASS / ACCEPTED; its verification correction P03-D-R1 done 2026-12-07
(16.41), QUALIFIED PASS / ACCEPTED. **Overall P03 QUALIFIED PASS / ACCEPTED; P03 progress 100%** (the planner's review,
recorded by PRE-P04-R1). PRE-P04-R1 (historical verification contract correction) done 2026-12-08 (16.43), QUALIFIED
PASS / ACCEPTED (recorded by PRE-P04-WIN). PRE-P04-WIN (native Windows regression closeout) done 2026-12-08 (16.45),
QUALIFIED PASS / ACCEPTED (recorded by P04-A). P04-A (package skeleton and process-entry contract) done 2026-12-08
(16.47): the Windows skip ceiling corrected (56 to 58), `src/act` with the script-entry prologue, `src/act` verified
beside `scripts/`; QUALIFIED PASS / ACCEPTED (recorded by D-90-1-R1). **P04 progress 16.7%** (A of A–F). D-90-1: the
owner chose Option A in principle, approving no specific removal; its replacement coverage (E1–E5, 16.49) is QUALIFIED
PASS as additive Windows coverage. D-90-1-R1 (native macOS evidence and equivalence closure) done 2026-12-08 (16.51),
nothing retired; not yet reviewed.**

**Latest status, 2026-12-23 (final acceptance): planning ACCEPTED P09-E, and P09 and ACT v0.9.0 WITH QUALIFICATIONS. Overall accepted implementation 100%, P00 to P09 100%; the release is published (16.95).** Before that, the same day (P09-E delivered): **v0.9.0 is integrated into `master` (merge `12a2ad42`), the accepted pair is promoted locally on both machines (16.91 C) and both archives are on GitHub's release `v0.9.0`, published on 2026-12-23 at 15:40:51 UTC (16.93); planning accepted E0 to E4.** Before that, the same day (E0 to E4 delivered): **planning ACCEPTED P09 A to D WITH QUALIFICATIONS (overall 90%, P09 80%); the six OmniVoice previews are made and published on the working branch; the integration into `master` (E5) and the local promotion (E6) wait for the owner's separate authorization (16.89); nothing is merged, tagged or released.** Before that, the same day (P09 A to D delivered): **the v0.9.0 candidate archives are built from `ec2df9af`; each was installed, used, damaged and repaired from its extracted archive, the Windows one on HOME-PC and the macOS one on HOME-MacOS, there after the two earlier candidates (16.87); overall accepted progress stays 90% and P09 0% until planning reviews it; P09-E is not authorized and nothing is merged, tagged or released.** Before that, 2026-12-22 (P09 A to D assigned): **planning independently ACCEPTED P08-E and the complete P08 milestone WITH QUALIFICATIONS (overall accepted progress 90%; P06 to P08 100%; P09 0%). P09-A to P09-D, the final release preparation, are authorized and under way (16.85); P09-E is not authorized and nothing is merged, tagged or released.** The older status lines below are history.

**Latest status, 2026-12-22 (P08-E assigned): planning independently ACCEPTED P08-D WITH QUALIFICATIONS (overall accepted progress 80%; P06 100%; P07 100%; P08 80%, four of five checkpoints). The owner accepted Q20 and the unmeasured Edge speed, approved the first-run estimate wording and kept the legacy OmniVoice proof for v0.9.0 (16.83). P08-E, the final regression and closeout, is under way; P09 is not authorized and nothing is merged, tagged or released.** The older status lines below are history.

**Latest status, 2026-12-22 (P08-D): planning independently ACCEPTED P08-C WITH QUALIFICATIONS (overall accepted progress 80%; P06 100%; P07 100%; P08 60%, three of five checkpoints). P08-D, the coordinated native performance comparison, is done on both machines and awaits independent review (16.81); it is not self-accepted, so those figures do not move. No application or verification file changed. No unintended regression was found and the absolute requirements hold; one reproducible regression is established and stays open for the owner (Q20): the M4B Converter is slower than v0.8.2 by the per-output length check P06-D added. P08-E and P09 are not authorized.**

**Latest status, 2026-12-22 (P08-C closeout): P08-C is done on both machines and awaits independent review (16.77, 16.79); it is not self-accepted, so the accepted figures do not move (overall 80%; P08 40%). The macOS full gate on the final revision `35f8c0b8` passes; HOME-PC's Windows record (C1c, W3, W4, W5 and the targeted verification) is in 16.79. P08-D, P08-E and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-21 (P08-C, macOS part): P08-C, native macOS acceptance and coordinated Windows verification, is done on HOME-MacOS as far as the macOS part goes and awaits independent review (16.77); it is not self-accepted, so the accepted figures do not move (overall 80%; P08 40%). The shared corrections (the package-size sum, Kokoro's start-check wording) are published, the three engines narrated natively on macOS, the four macOS qualifications pass, and the macOS full gate is a recorded FAIL (one stale first-run pin, corrected; four Windows-only skips the policy does not name, awaiting the owner, Q18). The Windows work (OmniVoice narration, edge-low-memory, the T5 correction and the final m4b-scaling) did not run: the HOME-PC session needs its own owner's confirmation and a quieter machine. P08-D, P08-E and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-20 (P08-B): planning independently ACCEPTED WITH QUALIFICATIONS P08-A and every earlier milestone, P00 to P07 (overall accepted progress 80%; P06 100%; P07 100%; P08 20%). P08-B, native Windows application acceptance, is done on HOME-PC and awaits independent review (16.75); it is not self-accepted, so the accepted figures do not move. P08-C to P08-E and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-19 (P07-F): P07-E is independently ACCEPTED WITH QUALIFICATIONS (overall accepted progress 70%; P07 accepted checkpoint progress 83.3%, five of six). P07-F, the final developer-experience closeout (the Windows confirmation of P07-D, repository cleanliness and an agent-navigation review), is done on HOME-PC and awaits independent review (16.71); it is not self-accepted, so the accepted figures do not move and P07 is not closed. P08 and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-19 (P07-E): P07-A, P07-B, P07-C and P07-D are independently ACCEPTED WITH QUALIFICATIONS (overall accepted progress 70%; P07 accepted checkpoint progress 66.7%, four of six) and P07-B's native macOS confirmation is complete. P07-E, historical evidence and resource organization, is done on HOME-MacOS and awaits independent review (16.69); it is not self-accepted, so the accepted figures do not move. P07-F, P08 and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-18 (P07-D): P07-A, P07-B and P07-C are independently ACCEPTED WITH QUALIFICATIONS (overall accepted progress 70%; P07 accepted checkpoint progress 50%). P07-D, the canonical documentation consolidation with P07-B's consolidated native macOS confirmation, is done on HOME-MacOS and awaits independent review (16.67); it is not self-accepted, so the accepted figures do not move. P07-E, P07-F, P08 and P09 are not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-18 (P07-B): P07-A is ACCEPTED WITH QUALIFICATIONS (overall 70%, P07 accepted checkpoint progress 16.7%) and its native macOS confirmation was done in P07-C (16.63). P07-B (a pinned, developer-only Ruff with one
conservative configuration, and the consolidated correction of P07-C's deleted and renamed test reconciliation, C-R1 and C-R2) is done on Windows and awaits independent review (16.65); it is not self-accepted, so the accepted figures do not move. P07-D to F, P08 and P09 are not authorized. The
paragraph below is the status before that.**

**Latest status, 2026-12-18 (P07-A): P06 is ACCEPTED WITH QUALIFICATIONS (100%, planning's final independent acceptance after the two native closeouts, recorded by the P07-A
assignment); overall accepted progress 70%; P07 is authorized and its first checkpoint, P07-A (verification gate simplification and canonical changed-file routing), is done and awaits
independent review (16.61); P07-B is not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-18 (P06 closeout, native Windows): P06-A to P06-F ACCEPTED WITH QUALIFICATIONS (P06's six implementation checkpoints 100%); P06-F's native macOS
confirmation and P06-CLOSEOUT-MAC ACCEPTED WITH QUALIFICATIONS (the macOS full gate `0bd7`, PASS on `6ddc6ec`); overall 60%. The Windows full gate `e5dc` on `f31376c` is FAIL for
the documented restricted `tts.kokoro-local` journey alone (16,067 passed, 0 failed, 55 of 56 journeys, 267 of 267 features); no source, test or gate changed. P06 awaits its final
planning acceptance (section 12, P06); P07 is not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-18 (P06-F): P06-E ACCEPTED WITH QUALIFICATIONS (its native Windows confirmation done in P06-F); overall 60%, P06 83.3% (5 of 6
accepted). P06-F is done and awaits independent review (section 12, P06); P06 is not closed and P07 is not authorized. The paragraph below is the
status before that.**

**Latest status, 2026-12-18 (P06-E): P06-D ACCEPTED WITH QUALIFICATIONS (its native macOS confirmation done in P06-E's E2); P06-C's Windows
confirmation accepted and complete; overall 60%, P06 66.7% (4 of 6). P06-E is done and awaits independent review (section 12, P06); P06-F is not
authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-17 (P06-D): P06-C ACCEPTED WITH QUALIFICATIONS (its native Windows confirmation owed; done in P06-D's D1); overall 60%,
P06 50% (3 of 6). P06-D is done and awaits independent review (section 12, P06); P06-E is not authorized. The paragraph below is the status
before that.**

**Latest status, 2026-12-17 (P06-C): P06-B ACCEPTED WITH QUALIFICATIONS; overall 60%, P06 33.3% (2 of 6). P06-C is done and awaits
independent review (section 12, P06); P06-D is not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-17 (P06-B): P06-A ACCEPTED WITH QUALIFICATIONS; overall 60%, P06 16.7% (1 of 6). P06-B is done and awaits
independent review (section 12, P06); P06-C is not authorized. The paragraph below is the status before that.**

**Latest status, 2026-12-17 (P06-A): P05 ACCEPTED WITH QUALIFICATIONS; overall 60%, P05 100%, P06 0%. P06-A is done and awaits
independent review (section 12, P06); P06-B is not authorized. The paragraph below is the status before that.**

**Status on 2026-12-17 (the paragraph above is the record up to D-90-1-R1): P04 ACCEPTED WITH QUALIFICATIONS (100%), overall
50%; P05's six checkpoints 6 of 6 ACCEPTED WITH QUALIFICATIONS, and P05 itself awaits its final planning review after the
native macOS closeout (section 12, P05). Next: that review; P06 is not started and not authorized.**

| | |
|---|---|
| Baseline | `master` `bcd9061c0829c985d125af1ebfb03db95e88f865` (documents only since application code `2aadeaa`); release `v0.8.2`, tag at `7f7ffc900ab5af6f8543accb2aee06228e97c5f6`, published 2026-12-02 |
| Working branch | `0.9.0` (from `bcd9061`); `0.8.2` and the published release are preserved |
| Authority | Owner's six architecture planning batches and the P00 assignment (2026-12-02); root `AGENTS.md` (Application-First, workspace rules) |
| Prepared by | Claude Code on HOME-PC, 2026-12-02, from read-only inspection of the v0.8.2 source |
| Owner of this file | The v0.9.0 implementation; it replaces `files/plans/Developer-Experience-Upgrade.md` as the active plan (that plan was moved by P07-E to `files/documentation-history/plans/`) |

Decisions and Handoff entries that this plan cites by date or checkpoint name before P07-D (2026-12-18) are in the archives named in `Decisions.md` §5; the live documents hold only the current layer. `files/documentation-history/README.md` indexes every retained historical record; a path cited in an older section of this file is the path as it was then.

How to use this plan: read sections 1-3 once; then go straight to the checkpoint you are executing (section 12) and its
acceptance (section 13). The inventories (sections 5-9) are the evidence each checkpoint relies on. Line numbers cite the
`bcd9061` tree and will drift as work proceeds; search by name.

---

## 1. Approved requirements and scope

v0.9.0 is a **major structural refactor and application simplification**, not a feature expansion and not a rewrite.

Required outcomes (owner, 2026-12-02):

1. Remove **Chatterbox Turbo** and **Qwen3-TTS** completely (Qwen3 CustomVoice and the Qwen3 cloned voices included).
2. Retain **Edge**, **Kokoro** and **OmniVoice** (with its six cloned voices).
3. Preserve all six tools: TTS Audiobook, M4B Converter, MP3 Tool, M4B Maker, Cover Image, M4B Metadata Editor.
4. Preserve the GUI design, workflows, output behaviour, narration settings and every retained function.
5. No material regression in performance, responsiveness, startup, processing speed, cancellation, memory or stability.
6. A professionally organized, feature-oriented Python codebase (`src/act/`).
7. A minimal repository root that keeps conventional `src/` and `tests/`.
8. All Python infrastructure and dependency projects under `env/`.
9. Simpler installation, repair and historical-compatibility logic.
10. A repository future AI coding agents can navigate, understand, maintain and extend easily.
11. Proven dead code, unnecessary dependencies, duplication and unjustified abstractions removed.
12. Simpler developer verification and documentation, application safety not weakened.

The user-facing experience stays v0.8.2's, minus the retired engines, their voices and their install options.
**No new application features.** Narrow corrections to genuine application defects are allowed in later checkpoints.

Explicitly deferred (not in v0.9.0 unless the owner asks): M4B Maker metadata prefilling; M4B Metadata Editor artwork
optimization; macOS continuous M4B route qualification (the 17 deferred Darwin proofs); new engines or voices; other
operating systems; major verification infrastructure development.

## 2. Superseded historical requirements

Older v0.8.2 documents and decisions say otherwise in the places below. **For v0.9.0 the newer owner decisions govern.**
The historical entries stay in `Decisions.md` (append-only); the v0.9.0 entry there records the supersession.

| Historical requirement | Where it was recorded | v0.9.0 rule |
|---|---|---|
| Migrating existing installations (v0.8.1/v0.8.2) must stay possible; "keep independent engine installation, repair **and migration**" | Decisions 2026-12-02 "v0.9.0 scope" (items 8 and Why); Decisions 2026-11-28 Phase 6; Briefing §5 "Nested layout", "Migration, recovery and cleanup" | **Fresh installation only.** v0.9.0 needs a fresh install directory and fresh runtime data. No automated migration from earlier releases, no automatic cleanup of retired-engine environments or models in earlier installations, no production migration code kept only for v0.8.2 compatibility |
| The earlier interpreter (`files/runtime-data/python`), nested `.venv/engines/*`, sibling `.venv-qwen3`/`.venv-omnivoice` and set-aside folders stay supported as migration capability until a person removes them; "Remove Earlier-Version Files…" offers them | Decisions 2026-11-28 Phase 6, 2026-11-29 Phase 6 macOS acceptance, 2026-10-25 P04C; Briefing §5 | Retired with migration (P02) |
| Setup and repair are **offline first** from the repair cache; downloads only after a cache miss; mandatory offline repair qualification; strict Windows OS-enforced offline boundary, AppContainer feasibility, 9B-1F-B2 deferred "to v0.9.0" | Decisions 2026-11-27 Phase 3B/4 (A4/D-8), 2026-11-29 Phase 9B-1F, 2026-11-30 AppContainer deferral, 2026-12-01 Revision 46; Briefing §5, §8 | **Mandatory offline setup and repair are withdrawn.** Internet may be required for managed Python, uv, packages, repairs and models. Healthy installs still launch offline; installed Kokoro/OmniVoice and the offline tools still work offline; Edge needs internet. Useful caching stays; offline-repair qualification machinery is retired, not carried into v0.9.0 |
| "The main application environment is always `.venv/` directly inside the application root" (fixed requirement) | Decisions 2026-11-25 Pre-Phase 1A; Briefing §9 | The base environment is `env/.venv/`; engine environments `env/.venv-engines/<engine>/` |
| The base `pyproject.toml`/`uv.lock` at the repository root; engine projects in `scripts/tts/engines/<engine>/` | Decisions 2026-11-27 Phase 4, 5A-5D | Authoritative manifests and locks live **inside `env/`**: `env/pyproject.toml`, `env/uv.lock`, `env/projects/{kokoro,omnivoice}/` |
| Recovery after deletion of the whole environment area must be possible | (Earlier planning discussion) | **Withdrawn.** Deleting all of `env/` deletes the permanent manifests too; restore from Git or the original distribution. No duplicate manifests or recovery bundles |
| `scripts/` is the single import root; packages imported as `shared`, `tts`, `mp3`, `m4b`, `artwork` | Briefing §4; `scripts/README.md` | Production code in `src/act/`, imported as `act.*`; `scripts/` eliminated |
| Tests in `files/tests/`; `pytest.ini` at the root | Briefing §4, §8; `pytest.ini` | Tests in root `tests/` with `tests/pytest.ini` and `tests/conftest.py` |
| `config.toml` at the root; `dist/` at the root | Briefing §4, §6 | `files/config/config.toml`; `files/releases/` (historical archives preserved byte for byte) |
| `[development] developer_mode` (reference-transcript tools) | Decisions 2026-10-24 | It exists only for the Qwen3 clone-transcript workflow; it is retired with Qwen3 (P01). An old key in a user's config falls into the existing "unknown key, mentioned once" path |
| Heavyweight admission, qualification scenarios (`fresh-windows`, `optional-engines`, `fresh-macos`, …), Phase 9 contracts, evidence ledger | Decisions 2026-11-25 … 2026-12-01 (verification gate entries); `GATE.md` | Retired as obsolete verification infrastructure (P01-A, P07); routine checks and meaningful production safety tests stay |
| Windows offers five engines (34 voices), macOS three (20 voices) | Decisions 2026-11-16; Briefing §3 | Both platforms offer Edge, Kokoro, OmniVoice (**20 voices**: Edge 5, Kokoro 9, OmniVoice 6). OmniVoice keeps its own hardware readiness (NVIDIA GPU on Windows; MPS/CPU on Apple Silicon) |
| Active plan `files/plans/Developer-Experience-Upgrade.md` (Revision 20) | Briefing §11, §14 | Historical (its v0.8.2 work is done); archived in P07 (moved by P07-E, 2026-12-19, to `files/documentation-history/plans/Developer-Experience-Upgrade.md`). This file is the active plan |

Not superseded (still binding): Application-First (`AGENTS.md`); workspace and storage rules (`AGENTS.md` §10, one
canonical HOME-PC checkout); every dependency exactly pinned; Tkinter/ttk only; no AI co-author trailers; acquisition only
from pinned identities under explicit consent; voice identity is (backend, voice_id); sources never modified; outputs
published whole-or-nothing; nothing silently overwritten; a Tk object is touched only on the main thread; Windows starts
the app on the venv's `python.exe` (never `pythonw.exe`); the release is one exact commit's Git blobs, deterministic.

`AGENTS.md` §10 still says "Use the application's own supported install, repair **and migration** mechanisms and its
**offline repair cache**." That wording becomes stale when P02 lands. `AGENTS.md` is a committed owner directive, so P00
does not edit it; the owner should approve a one-line amendment at P02 (section 15, D-90-5).

## 3. Machine and agent strategy

- **HOME-PC** (Windows 11, administrator) is the implementation machine: the canonical checkout only (`AGENTS.md` §10).
- **HOME-MacOS** (Apple Silicon) gives native macOS acceptance at platform-sensitive checkpoints: P03-D, P04-F, P08-C
  and P09. An approved, bounded **Mac storage inventory/consolidation** happens on the Mac before substantial Mac work.
  HOME-PC never cleans the Mac remotely.
- Linux and Intel macOS are not release targets. Windows evidence is never macOS evidence.
- **Claude Code is the primary implementation agent** (corrected in P01-A, owner instruction 2026-12-02). Codex is used
  only where it offers a meaningful advantage for a specific task. There are no percentages, quotas or tracking of agent
  share, and no automatic Codex reviews. Routine work on efficient models; frontier models for short, difficult,
  high-leverage investigations (examples: the import-root contract in P04-A, bootstrap decomposition in P05-B, the
  OmniVoice Smart App Control investigation in P08-A).
- Read-only fan-out agents are fine for inventories. No parallel agents edit the same files.
- The owner is **not** the verification operator. The owner is asked only for product decisions, subjective audio
  quality, visual acceptance and consent to consequential actions (downloads, deleting data, merge, publication).

**Running-application rule.** The owner launches the application from the canonical checkout. Before any checkpoint that
moves, deletes or rewrites files the running app uses (P01 onward, especially P03 and P04), check that no ACT process
runs from this checkout (window title and the process's command line); if one does, wait or ask. Never stop it.

---

## 4. Final proposed directory architecture

```
Audiobook-Creation-Tool/
  src/
    act/                          production code (section 6); the only import root, imported as act.*
  tests/
    pytest.ini                    explicit config (rootdir = tests/); cache_dir inside tests/ (ignored)
    conftest.py
    support/                      non-test helpers (tk_gate, routine guard, stand-ins, output guard, ...)
    golden/                       speech goldens and other committed fixtures
    app/ core/ media/ runtime/ ui/
    features/{tts,mp3,m4b_converter,m4b_maker,m4b_metadata,cover_image}/
  env/
    pyproject.toml  uv.lock       the base environment's project and lock (tracked)
    projects/
      kokoro/{pyproject.toml,uv.lock}        tracked
      omnivoice/{pyproject.toml,uv.lock}     tracked
    .venv/                        base environment (ignored)
    .venv-engines/{kokoro,omnivoice}/        independent engine environments (ignored)
    python/                       uv-managed CPython 3.12.15 (ignored)
    uv/                           pinned uv 0.13.10 and its confined home/scratch (ignored)
    cache/                        uv package cache and the verified Python archive mirror (ignored)
  files/
    config/config.toml            shipped defaults (tracked; the GUI never writes it)
    runtime-data/                 settings.json, logs, models, nltk/spaCy data, locks (ignored)
    bin/                          portable FFmpeg (ignored)
    releases/                     built ZIPs: candidates/, AudiobookTool-<tag>/, historical archives (ignored)
    dev-tools/                    developer-only tools incl. release.py, generate_voice_samples.py, verify.py
    dev-work/                     ignored scratch; tracked feature-map/ until P07 folds it into Feature-Map.md
    plans/  documentation-history/  release-history/  Archives/
    voice-previews/  UI-Tool-Screenshots/   tracked developer and README assets
    temp/  run-temp/  test-files/ ...       existing ignored working folders, unchanged
  md-instructions/                Briefing, Handoff, Feature-Map, Decisions, Changelog (exactly five)
  Setup_and_Run-audiobook-creation-tool.bat
  Setup_and_Run-audiobook-creation-tool.command
  AGENTS.md  README.md  LICENSE  .gitignore  .gitattributes
  (local-only, never tracked: AI-WORKSPACE.md, CLAUDE.md, .ai/, .claude/, .codex/)
```

Generated folders appear only when needed. Every generated `env/` component is ignored **individually**
(`env/.venv/`, `env/.venv-engines/`, `env/python/`, `env/uv/`, `env/cache/`, plus `env/.venv.replaced*/` and
`env/.venv.discarded*/` for the current-version repair transaction); the manifests and locks are never ignored.

Refinements to the supplied tree (section 11 explains each): reference recordings move to `src/act/resources/`;
`env/cache/` also holds uv's verified Python archive mirror; `tests/support/` holds test helpers; module-owned data
(speech JSON, the OmniVoice model manifest, `python-downloads.json`) stays beside the module that reads it.

---

## 5. Source inventory findings (v0.8.2, `bcd9061`)

Scale: `scripts/` holds 172 tracked files, about 115,600 lines (locks included). `files/tests/` holds 381 tracked files
(343 `test_*.py`, 25 helpers, 12 speech goldens, 1 `conftest.py`). The gate (`files/dev-work/verification-gate/`) holds
about 83 tracked files; `coverage.json` alone is 35,536 lines.

### 5.1 Entry points and process starts

| Process | Today | Notes for v0.9.0 |
|---|---|---|
| Windows launcher | `Setup_and_Run-audiobook-creation-tool.bat`: fast path `.venv\Scripts\python.exe scripts\shared\bootstrap.py --venv-check`, then `--launch-only` (exit 3 = repair); stage 0 `scripts\shared\bootstrap_host.ps1 -OutFile files\temp\bootstrap\selected-python.txt`, fallback `bootstrap_host_fallback.cmd`; then `"%PYCMD%" bootstrap.py [--repair-venv]` | Paths change in P03 (env) and P04 (src) |
| macOS launcher | `.command`: App Translocation guard `[ ! -d "$HERE/scripts" ]` (l.35); `.venv/bin/python scripts/shared/bootstrap.py --launch-only`; `nohup … scripts/shared/close_terminal.py`; stage 0 `bootstrap_host_macos.sh --out-file` | The translocation guard must test a folder that still exists (`src/act`) |
| Stage 0 | `bootstrap_host.ps1` (`$Repo = $PSScriptRoot\..\..`), `.cmd` (`cd /d %~dp0..\..`), `.sh` (`$SELF_DIR/../..`); each hardcodes `files\runtime-data\uv`, `uvc`, `scripts\shared\python-downloads.json`; pins (uv 0.13.10, CPython 3.12.15+20261009, SHA-256s) duplicated in all three and held equal by `test_bootstrap_host*.py` | Depth and literals change in P03/P04 |
| GUI | `bootstrap.launch_gui` (`shared/bootstrap.py` ~l.3453): `Popen([venv_python, scripts/launcher.py], cwd=scripts)`; `launcher.py` inserts its folder into `sys.path`, then `importlib.import_module(spec.module)` for the six `TOOLS` (`tts.epub2tts_gui`, `m4b.converter.m4b_converter`, `mp3.mp3_tool`, `m4b.maker.m4b_maker`, `artwork.cover_resizer`, `m4b.metadata.m4b_metadata_editor`) | String module names and `"tts.voice_registry"` / `"tts.local_engine_host"` string compares (l.206, l.1092) change together |
| Optional-setup worker | `optional_setup_protocol.worker_launch` (~l.1118): `[.venv python, -E, -s, -m, tts.optional_setup_worker, …]`, `cwd=scripts` (finds `tts` via cwd) | |
| Local-engine worker (Kokoro) | `local_engine_host._worker_argv`: `[engine python, -I, -B, local_engine_worker.py, kokoro]`; worker inserts `parents[1]`; `ENVIRONMENT_MODULES` imported by name | Runs inside the engine venv, which does **not** contain `act`; `-I` ignores cwd/PYTHONPATH |
| OmniVoice worker | `omnivoice_synth` (~l.339): `[python, -I, omnivoice_worker.py, job.json]`; stdlib only, no app imports | Moves as a script file |
| Cleanup coordinator | `cleanup_state.spawn_coordinator`: `[base python, cleanup_worker.py, --run, …]`; `cleanup_worker.repository_root()` checks the marker `scripts/shared/cleanup_worker.py` | Marker and catalog change together (safety check) |
| POSIX lifeline/guardian | `child_ownership.python_argv` prefixes `child_entry.py` (runpy `run_module`/`run_path`); `child_guardian.py`, `child_launch.py` via `-I` | Sibling-file paths from `__file__` |
| Probes | `optional_setup_health.run_probe` (`-E -s -c`, `cwd=scripts`); bootstrap `KOKORO_SUBPROCESS_PREAMBLE`/`_KOKORO_PROOF` embed `sys.path.insert(0, SCRIPTS_DIR)` in `-c` source; `long_paths.py --probe` | String-embedded imports must be rewritten with the package rename |
| Developer tools | `shared/release.py`, `tts/generate_voice_samples.py` (the two `DEVELOPER_ONLY_SCRIPTS`), `shared/uv_runner.py lock` | Move to `files/dev-tools/` (P04-E) |

`sys.path` is manipulated in 17 production places (`launcher.py`, every tool panel, `batch_convert.py`,
`epub2tts_edge.py`, `local_engine_worker.py`, `bootstrap.py`, `cleanup_worker.py`, `nltk_store.py`, `uv_runner.py`,
`release.py`, `child_entry.py`, `generate_voice_samples.py`) and in `files/tests/conftest.py`, `guarded_pytest.py` and
about 80 test modules.

### 5.2 Path authorities and duplicates

Intended authorities: `shared/paths.py` (repository paths), `shared/uv_runner.py` (uv home, managed Python, cache,
mirror, `.venv`, `.venv-engines`, `check_target`), `shared/engine_env.py` (engine project/env/set-aside),
`tts/engines/registry.py` (engine table, `project="scripts/tts/engines/<k>"`), `shared/app_python.py`.

Independent duplicates that P03/P05 must fold into one authority:
- `bootstrap.py` l.55-72 re-derives `REPO_ROOT`, `RESOURCES_DIR`, `LOGS_DIR`, `BIN_DIR`, `PYPROJECT_FILE`, `UV_LOCK_FILE`,
  `VENV_DIR`, `LAUNCHER` (it must run before the venv exists, so it avoids `shared.paths`).
- `ffmpeg_health.py` l.77-83 and `ffmpeg_portable.py` l.49-55 (`parent.parent.parent`).
- `cleanup_state.py` (`default_repo_root`, `STATE_DIR_PARTS`, `APP_BASE_PYTHON_PARTS`), `cleanup_worker.py` (marker).
- `optional_setup_protocol.py` (`EXCHANGE_DIR`, `main_venv`, `APP_PYTHON_PARTS`, POSIX `.venv/bin` link-chain checks
  l.903-1075), `venv_integrity.py` (`APP_PYTHON_PARTS`), `engine_lease.py` (`runtime-data/qwen3`, `/omnivoice`).
- `kokoro_env.py`, `nltk_store.py`, `spacy_store.py`, `maintenance.py` (`CATALOG`, `PROTECTED_RELATIVE` naming `scripts`,
  `files/tests`, `config.toml`), `long_paths.py` (probe folder), `omnivoice_runtime.py` (`runtime_dir`, `parent_venv_dir`,
  `engine_venv_dir`, receipts, `set_aside_root`, `wheel_cache_dir`).
- **Marker walk-ups for a folder holding both `scripts/` and `files/`**: `kokoro_synth.py` l.32-38, `chatterbox_synth.py`
  l.62-66, `qwen3_runtime.repo_root` l.124-129. They silently fall back to `parents[2]` and will be wrong once `scripts/`
  is gone; `omnivoice_runtime.repo_root` and `model_assets` delegate to `qwen3_runtime.repo_root`.
- The Hugging Face cache path `files/runtime-data/models/huggingface` is computed in seven places
  (`bootstrap._configure_hf_cache`, `launcher._configure_hf_cache`, `kokoro_synth`, `chatterbox_synth`,
  `optional_setup_health.probe_environment`, `model_assets.hf_hub_root`, `chatterbox_env`).
- `config.DEFAULT_ENTRY_POINT = "scripts/launcher.py"` and `config.toml` `entry_point` are validated as an existing file
  (`config.project_entry_point`).

### 5.3 Layering

- Eight `shared/` modules import `tts`: `bootstrap`, `engine_env`, `engine_policy`, `optional_setup_protocol`,
  `release`, `venv_layout` (`tts.engines.registry`), `optional_setup_client` (`tts.optional_setup`) and
  `optional_setup_protocol` (`tts.qwen3_process`, until P01-B moved it to `shared/process_containment.py`). The engine registry is stdlib-only provisioning data; it belongs to
  `act.runtime`, which removes the inversion.
- Tool packages never import `tts` (a test pins it): `mp3`, `m4b`, `artwork` import only `shared` and `artwork`.
  M4B tools share `m4b/*.py`; Maker and Editor share `artwork/m4b_artwork*.py`; MP3 shares `artwork/mp3_artwork.py`.

### 5.4 Mixed-responsibility modules (largest first)

`shared/bootstrap.py` 5,035 (stage-1 setup, repair, launch, Kokoro/Chatterbox migration, long paths, first-run UI glue,
legacy layouts); `tts/epub2tts_gui.py` 4,615 (panel, queue, dispatch to every engine, Qwen3/Chatterbox setup UI);
`artwork/cover_resizer.py` 4,052 (panel, browser, planning, processing); `mp3/mp3_tool.py` 3,469; `shared/job_control.py`
2,969; `shared/job_ui.py` 2,956; `shared/child_ownership.py` 2,820; `m4b/metadata/m4b_metadata_editor.py` 2,796;
`m4b/maker/m4b_maker.py` 2,769; `m4b/converter/m4b_converter.py` 2,704; `shared/importing.py` 2,372;
`tts/omnivoice_runtime.py` 1,844 (includes nested/legacy/set-aside layouts); `tts/qwen3_runtime.py` 1,653 (shared
helpers mixed with Qwen3); `shared/optional_setup_protocol.py` 1,506. Decomposition is justified only where
responsibilities are genuinely mixed (bootstrap, the TTS panel, the qwen3 infrastructure modules, cover_resizer); size
alone is not a reason (no arbitrary file-size limits).

### 5.5 Bundled production assets and runtime data

Located from `__file__` (move with their module): `shared/python-downloads.json` (but stage 0 hardcodes its path),
`tts/omnivoice_manifest.json` (also named as a repo-relative string in `registry.OMNIVOICE.model_manifest`),
`tts/data/clone_references.json`, `tts/speech/data/{glossary.default,lexicon,modes,units}.json`,
`tts/data/bundled_clone_transcripts.json` (Qwen3 only). Repo-relative: the reference recordings
`files/Cloned-Voice-Uploads/<Engine>/*.wav` (`voice_registry.REFERENCE_DIRECTORY`, `clone_references.Entry.parts`) and
the engine projects. No icons or images are read by production code. `files/voice-previews/` and
`files/UI-Tool-Screenshots/` are developer/README assets, never read by the app (README images use commit-pinned URLs,
so moving files does not break them). `files/Dockerfile` is the upstream epub2tts Dockerfile, unreferenced and stale.

### 5.6 Release packaging (`shared/release.py`, 738 lines, developer-only)

Builds from Git blobs of one commit (never the working tree). `ROOT_FILES = (README.md, config.toml, LICENSE,
pyproject.toml, uv.lock)`; `PACKAGED_TREE = "scripts"`; `VERSION_FILE = scripts/shared/version.py`; 18 exact
`REFERENCE_ASSETS` WAVs; `ENGINE_PROJECT_FILES` from the registry; `DEVELOPER_ONLY_SCRIPTS` = `release.py`,
`generate_voice_samples.py`; never-packaged environment folder names from `registry.TABLES.environment_folders`;
`.bat`/`.cmd` written CRLF and the build refuses unless `.gitattributes` says so; `_refuse_developer_mode` on the
`config.toml` blob; `DIST_DIR = REPO_ROOT/"dist"`, candidates in `dist/candidates/<tag>-<commit12>/`, `promote` to
`dist/AudiobookTool-<tag>/` by one non-replacing rename. Tests: `test_release_packaging.py` (1,865 lines),
`test_release_installer.py` (484).

### 5.7 Verification tooling dependencies

- `pytest.ini`: `addopts = --disable-plugin-autoload`, `testpaths = files/tests`, `norecursedirs` = pytest defaults plus
  `dev-work runtime-data Archives` (they hold historical test copies; collecting from the root once gave 158 import
  mismatches). Pinned by `test_dev_work_isolation.py`.
- `files/tests/conftest.py` (1,240 lines): inserts `scripts/` into `sys.path`; installs `routine_effects` (which loads
  `files/dev-work/verification-gate/helpers/routine_context.py` **by path** — tests depend on the gate folder),
  `cache_sandbox`, `gate_session_probe`; collection reconciliation; production-state write guard (fingerprints real
  `.venv`, receipts, settings, logs, `files/bin`, Qwen3/OmniVoice environments); autouse `_no_real_provisioning`,
  `_no_real_qwen3_install` (imports Qwen3 modules — breaks when they go), `_no_real_long_path_change`.
- `verify.py` (3,189 lines) hardcodes `scripts`, `files/tests`, `pytest.ini`, `config.toml`, root `pyproject.toml`,
  `coverage.json`, `verification.json` (11 `required_self_tests`), `guarded_groups.json`, `files/dev-work/feature-map/`,
  the active plan path, and `scripts/tts/engines/{chatterbox,qwen3}/` in its `locks` group. `coverage.json` carries a
  per-source-file review stamp for every application file, so every source move or edit needs restamping.

### 5.8 Shared infrastructure hidden in `qwen3_*` modules (critical)

These four modules carry code OmniVoice, Kokoro's host and the setup pipeline need. **Deleting them wholesale breaks
retained features.** They are split first (P01-B).

**Done in P01-B (2026-12-03):** the shared content now lives in `shared/process_containment.py` (all of
`qwen3_process.py`), `tts/runtime_support.py`, `tts/setup_support.py` and `tts/local_synthesis.py`, with its tests
(section 16.3). The table below is the record of where it was.

| Module | Shared content | Retained consumers |
|---|---|---|
| `tts/qwen3_process.py` (639) | `ProcessJob` (Windows Job Object), `spawn`, `end_group`, `leader_exited`, `hand_over`, `release`, `kill_tree`, `end_unadmitted`, `JobEnd`, `ContainmentUnavailable` | `omnivoice_synth.py:66`, `local_engine_host.py:343,426,674` (Kokoro), `optional_setup_protocol.py:1162`, gate `qualification/common.py:185` |
| `tts/qwen3_runtime.py` (1,653) | `repo_root`, `FileLock`, `MachineGuard` (OmniVoice subclasses it), `GpuInfo`/`detect_gpu`, `format_bytes`, `sha256_file`, `scrubbed_path`, `shown_path`, `is_link`, `remove_entry`, `check_relative_name`, `setup_lock_path` | `omnivoice_runtime.py:71`, `omnivoice_setup.py:58`, `model_assets.py:37`, `optional_setup*.py`, `voice_install.py`, `epub2tts_gui.py`, `record_access.py`, `engine_lease.py`, `bootstrap.py` |
| `tts/qwen3_setup.py` (1,376) | `download_file`, `run_command`, `InstallLock`, `SetupCancelled`, `SetupError`, `free_bytes`, `hub_url`, `DISK_MARGIN_BYTES`, `Progress`, `_check_cancel` | `omnivoice_setup.py:59`, `optional_setup_acquire.py`, `optional_setup_health.py`, `optional_setup.py` |
| `tts/qwen3_synth.py` (948) | The engine-neutral planner, assembly, encode and publication: `plan_chunks`, `assemble`, `encode_mp3`, `publish_mp3`, `validate_chunk_audio`, `parse_event`, `Chunk`, `AssemblyError`, `chunk_source_spans` | `omnivoice_synth.py:67` (`_local`), `epub2tts_gui.py`, `generate_voice_samples.py` |

Tests named `test_qwen3_process.py`, `test_qwen3_lifecycle_locks.py`, and parts of `test_qwen3_runtime.py`,
`test_qwen3_setup.py`, `test_qwen3_synth.py`, `test_qwen3_environment_layout.py` protect this shared code and must be
split and kept, not deleted. `files/tests/job_kernel_standin.py` (the Windows kernel stand-in for `ProcessJob`) stays.

---

## 6. Source-grounded relocation and ownership map

Legend: **R** retain (move as is), **M** relocate with mechanical import edits, **D** decompose, **C** consolidate into
another module, **X** retire (confirmed dead or retired-engine-only), **I** investigate before removal. "→" gives the
target under `src/act/`. Phase = when it happens.

### 6.1 Application shell — `act/`, `act/app/`

| Source | Action | Target | Phase |
|---|---|---|---|
| `scripts/launcher.py` (1,195) | M, then D | `app/launcher.py` (window, sidebar, `TOOLS`, navigation); process start-up (HF cache env, no-window guard, signal and fatal-diagnostic set-up) stays (P05-F: one caller each and one order, stated in `main()`; no `app/startup.py`); `act/__main__.py` is the GUI entry | P04, P05-F |
| `shared/version.py` | M | `act/__init__.py` exposes `__version__` from `core/version.py` (one source) | P04 |

### 6.2 `act/core/` — jobs, settings, importing, workspace, paths

| Source | Action | Target |
|---|---|---|
| `shared/paths.py`, `config.py`, `settings.py`, `logging_setup.py`, `version.py` | M (P04), C (P05-A: one path authority) | `core/paths.py`, `core/config.py`, `core/settings.py`, `core/logging_setup.py`, `core/version.py` |
| `shared/cancellation.py`, `job_control.py` | M | `core/cancellation.py`, `core/jobs.py` (D in P05-C: `core/job_reporting.py`) |
| `shared/importing.py`, `import_coordination.py`, `source_readback.py` | M | `core/importing/` (three modules) |
| `shared/book_workspace.py` | M | `core/book_workspace.py` |
| `shared/output_paths.py`, `numbering.py`, `work_area.py` | M | `core/output_paths.py`, `core/numbering.py`, `core/work_area.py` |
| `media/m4b/staging.py`, `preparation.py` (from `m4b/` in P04) | M (P05-D) | `core/staging.py`, `core/preparation.py`: filesystem ownership and a hand-off, no media (§6.3's open question, decided) |
| the link rule (`output_paths._is_link`, `maintenance._is_link`, the importer's borrowing from `runtime`) | C (P05-D) | `core/links.py` (`is_link`); `act.core` imports nothing from `act.runtime` |
| `m4b/m4b_numbering.py` (compatibility re-export of `shared/numbering.py`) | X | callers import `core.numbering` (P04) |

### 6.3 `act/media/` — FFmpeg, metadata, artwork, M4B processing

| Source | Action | Target |
|---|---|---|
| `shared/ffmpeg_health.py`, `ffmpeg_portable.py`, `ffmpeg_utils.py`, `macho.py` | M; P05-A removes their private root derivation | `media/ffmpeg/` (`health.py`, `portable.py`, `utils.py`, `macho.py`) |
| `shared/metadata.py`, `image_capabilities.py` | M, D (P05-E) | `media/metadata.py` (values and their FFmpeg spelling), `media/m4b/tags.py`, `media/m4b/chapter_titles.py`; `media/image_capabilities.py` |
| `artwork/m4b_artwork.py`, `artwork/mp3_artwork.py` | M, D (P05-E) | `media/artwork/images.py` (loading, shared), `media/artwork/m4b.py` and `media/artwork/mp3.py` (one writer per container) |
| `m4b/m4b_probe.py`, `m4b_commands.py`, `m4b_execution.py`, `m4b_continuous.py`, `m4b_chapters.py`, `m4b_nero.py`, `m4b_naming.py`, `m4b_winaudio.py` | M, D (P05-E) | `media/m4b/`; `media` imports no feature: the facts a probe reports are `media/m4b/source.py`, the Converter's segment transaction `features/m4b_converter/processing.py` (from `execution.py`, which keeps the FFmpeg child). After P05-E only the Converter uses the probe, commands, chapters, Nero, naming, continuous and Windows-decoder modules; P06-D decides whether they move into it. P06-D: `naming`, `commands` and `continuous` moved (Converter policy); `probe`, `source`, `chapters`, `nero`, `execution` and `winaudio` stay (format facts and process primitives; `chapters` also serves the Maker and the Metadata Editor through `chapter_titles`) |
| `m4b/m4b_staging.py`, `m4b_preparation.py` | M, I | `media/m4b/staging.py`, `media/m4b/preparation.py` (P04); P05-D decided they belong in `core` (§6.2): `core/staging.py`, `core/preparation.py` |
| `tts/ffmpeg_watch.py`, `tts/disk_assembly.py`, `tts/audio_tail.py` | R in TTS (Edge/narration-specific) | `features/tts/audio/` |

### 6.4 `act/runtime/` — bootstrap, provisioning, environments, processes, maintenance

| Source | Action | Target | Phase |
|---|---|---|---|
| `shared/bootstrap.py` (5,035) | X (retired-engine and migration parts, P01/P02), M (P04), D (P05-B) | `runtime/bootstrap/` — candidate split: `launch.py` (fast path, `--venv-check`, `--launch-only`, GUI start), `base_env.py` (sync, health, receipts, import proof), `repair.py` (`VenvReplacement`, interrupted-repair recovery), `first_run.py` (first-run window glue), `engines.py` (Kokoro readiness at launch), `__main__.py` (CLI); exact split decided by P05-B | P01-P05 |
| `shared/bootstrap_host.ps1`, `bootstrap_host_fallback.cmd`, `bootstrap_host_macos.sh`, `python-downloads.json` | M; literals re-pointed to `env/` (P03) | `runtime/stage0/` | P03, P04 |
| `shared/uv_runner.py`, `engine_env.py`, `kokoro_env.py`, `venv_integrity.py`, `app_python.py` | M; `app_python` shrinks to the managed resolver (P02) | `runtime/env/` (`uv.py`, `engine_env.py`, `kokoro_env.py`, `integrity.py`, `python.py`) | P02-P04 |
| `tts/engines/registry.py` | M (fixes the `shared`→`tts` inversion) | `runtime/engines.py` | P04 (P01 trims it) |
| `shared/venv_layout.py` (322) | X after nested/sibling retirement, keeping only what the current repair transaction needs (I) | folded into `runtime/env/` or removed | P02 |
| `shared/legacy_cleanup.py` (406) | X | — (with the "Remove Earlier-Version Files…" control; D-90-2) | P02 |
| `shared/engine_lease.py` (303) | D (P01-E: Qwen3-centred lock folder → engine-neutral `files/runtime-data/locks/`) then M | `runtime/env/leases.py` | P01, P04 |
| `shared/record_access.py` | M | `runtime/env/records.py` | P04 |
| `shared/process_containment.py` (was `tts/qwen3_process.py`; C done in P01-B) | M | `runtime/process/job.py` (Job Object, spawn, end/kill) | P01, P04 |
| `shared/child_ownership.py`, `child_entry.py`, `child_guardian.py`, `child_launch.py`, `subprocess_utils.py` | M | `runtime/process/` (`ownership.py`, `entry.py`, `guardian.py`, `launch_gate.py`, `subprocess_utils.py`) | P04 |
| `shared/close_terminal.py` | M | `runtime/macos/close_terminal.py` (the `.command` names it) | P04 |
| `shared/long_paths.py`, `espeak_data.py`, `nltk_store.py`, `spacy_store.py` | M; long-path limits re-measured | `runtime/long_paths.py`, `runtime/assets/{espeak_data,nltk_store,spacy_store}.py` | P03, P04 |
| `shared/maintenance.py`, `cleanup_state.py`, `cleanup_worker.py` (Clear Downloaded Data) | M; catalog, protected list and marker change together | `runtime/maintenance/` | P04 |
| `shared/optional_setup_protocol.py`, `optional_setup_client.py`; `tts/optional_setup.py`, `optional_setup_acquire.py`, `optional_setup_health.py`, `optional_setup_lifecycle.py`, `optional_setup_worker.py` | X Qwen3/Chatterbox parts (P01); M | `runtime/setup/` (`protocol.py`, `client.py`, `planner.py`, `acquire.py`, `health.py`, `lifecycle.py`, `worker.py`) | P01, P04 |
| `tts/model_assets.py` | X Chatterbox parts; M | `runtime/setup/model_assets.py` | P01, P04 |
| `tts/runtime_support.py`, `tts/setup_support.py` (the shared parts of `qwen3_runtime.py`, `qwen3_setup.py`; C done in P01-B) | M (P04) | `runtime/support.py` (FileLock, MachineGuard base, GPU probe, hashing, PATH scrub, display/link helpers), `runtime/setup/downloads.py` (download_file, run_command, SetupCancelled/SetupError, free_bytes, Progress) | P01, P04 |
| `shared/engine_policy.py` | M (becomes trivial; I: fold into `runtime/engines.py` if nothing platform-specific remains) | `runtime/engines.py` | P01, P04 |
| `shared/release.py` | M to developer tools | `files/dev-tools/release.py` (imports `act` via an explicit `src` path) | P04 |

Names are provisional where marked "candidate"; the implementing checkpoint refines them from the code and records the
final names in the Feature Map.

### 6.5 `act/ui/` — reusable GUI

| Source | Action | Target |
|---|---|---|
| `shared/appearance.py`, `ui_theme.py` | M, D (P05-F) | `ui/appearance.py` (every control's look), `ui/theme.py` (the launcher's shell), `ui/widgets.py` (small window helpers) |
| `shared/job_ui.py` (2,956), `book_workspace_ui.py` | M, D (P05-F) | `ui/main_thread.py` (the guard and the one pump), `ui/import_ui.py`, `ui/job_ui.py`, `ui/book_workspace_ui.py` |
| the output displays' registry in `core/output_paths.py` | D (P05-F) | `ui/destination_hints.py` |
| `shared/preferences_ui.py` | M (loses the Earlier-Version control in P02) | `ui/preferences.py` |
| `shared/optional_setup_panel.py` | M | `ui/setup_panel.py` (used by first run and Install & Continue) |
| `artwork/m4b_artwork_ui.py` | M | `ui/artwork_picker.py` (Maker and Editor) |

### 6.6 `act/features/`

| Feature | Sources | Target |
|---|---|---|
| `cover_image/` (P06 pilot) | `artwork/cover_resizer.py` (4,052) | `features/cover_image/panel.py` + split of browser/planning/processing where P06-A shows clear seams |
| `mp3/` | `mp3/mp3_tool.py`, `mp3_workflow.py`, `mp3_plan.py`, `mp3_processing.py` | `features/mp3/{panel,workflow,plan,processing}.py` |
| `m4b_converter/` | `m4b/converter/{m4b_converter,m4b_plan,m4b_destinations,m4b_metadata}.py` | `features/m4b_converter/{panel,plan,destinations,metadata}.py` |
| `m4b_maker/` | `m4b/maker/{m4b_maker,_workflow,_plan,_batch,_processing}.py` | `features/m4b_maker/{panel,workflow,plan,batch,processing}.py` |
| `m4b_metadata/` | `m4b/metadata/{m4b_metadata_editor,_workflow,_plan,_batch,_processing}.py` | `features/m4b_metadata/{panel,workflow,plan,batch,processing}.py` |
| `tts/` | `tts/epub2tts_gui.py` (4,615; P06-F: panel, plan, preparation, dispatch, worker), `voice_registry.py`, `voice_install.py`, `output_names.py`, `publication.py`, `worker_limits.py`, `pdf_extractor.py`, `speech/` (+`data/`) | `features/tts/` (`panel.py` keeps the GPL provenance notice of `epub2tts_gui`), `voices.py`, `voice_install.py`, `output_names.py`, `publication.py`, `worker_limits.py`, `pdf_extractor.py`, `speech/` |
| `tts/` Edge | `batch_convert.py`, `edge_failures.py`, `edge_requests.py`, `epub2tts_edge/` | `features/tts/edge/` |
| `tts/` local engines | `kokoro_synth.py`, `local_engine_host.py`, `local_engine_worker.py`, `omnivoice_runtime.py`, `omnivoice_synth.py`, `omnivoice_setup.py`, `omnivoice_worker.py`, `omnivoice_manifest.json`, `clone_references.py`, `data/clone_references.json`; `local_synthesis.py` (the shared part of `qwen3_synth.py`, P01-B) | `features/tts/engines/` (`kokoro.py`, `local_host.py`, `local_worker.py`, `omnivoice/{runtime,synth,setup,worker}.py` + `manifest.json`, `clone_references.py` + `clone_references.json`, `local_synthesis.py`) |
| Reference recordings | `files/Cloned-Voice-Uploads/OmniVoice/*.wav` (6, tracked by exact name) | `act/resources/voices/omnivoice/` (shipped inside `src/`; the release allowlist then needs no separate asset list) |
| Developer-only TTS | `tts/generate_voice_samples.py`, `tts/quality_corpus.py` (I: also used by tests and dev tools) | `files/dev-tools/` (P04-E); `quality_corpus` moves with whichever side still needs it |

### 6.7 Retire list (confirmed vs. to investigate)

**Confirmed dead / retired-engine-only (X):** `shared/chatterbox_env.py`, `tts/chatterbox_synth.py`,
`tts/qwen3_worker.py`, `qwen3_wheels.py`, `qwen3_clone_setup.py`, `qwen3_clone_setup_ui.py`, `qwen3_install_ui.py`,
`qwen3_models.json`, `tts/data/bundled_clone_transcripts.json`, `tts/engines/{chatterbox,qwen3}/` (projects and locks),
the Qwen3-only remainder of `qwen3_runtime.py`/`qwen3_setup.py`/`qwen3_synth.py` after P01-B, `files/Cloned-Voice-Uploads/
{Chatterbox,Qwen3}/` (12 WAVs), 14 retired voice previews, the Qwen3/Chatterbox dev tools (section 7.4),
`shared/legacy_cleanup.py` (P02), the `scripts/Universal` stale-layout notice (`bootstrap.py` ~l.4746-4810,
`launcher.present_startup_notice`), `m4b/m4b_numbering.py`, `files/Dockerfile`.

**Investigate before removal (I):** `shared/venv_layout.py` (what survives once nested/sibling layouts go);
`shared/engine_policy.py` (anything platform-specific left?); `tts/audio_tail.py` comment about the Qwen3 Aiden burst
(is the policy itself engine-neutral? keep unless proven Qwen3-only); `quality_corpus.STRUCTURAL_STRESS_CHATTERBOX`;
speech golden corpora `.jsonl` entries naming the retired routes; `files/dev-tools/omnivoice_p1*.py` (a historical
OmniVoice Phase 1 tool that imports Qwen3 modules: archive or delete); `files/codex-summary-for-remote-access/`
(historical: move to `files/documentation-history/` in P07); the owner's untracked `scripts/project-status.py`
(owner's file; D-90-4).

---

## 7. Engine removal inventory and boundaries

### 7.1 What goes

- **Qwen3-TTS**: 8 voices (CustomVoice Aiden and Ryan; cloned Female 1-2, Male 1-4), components `qwen3-customvoice` and
  `qwen3-base`, `.venv-engines/qwen3`, models `files/runtime-data/models/qwen3-tts` (in new installs), the clone
  transcript bundle and its developer workflow, `developer_mode`, the Qwen3 machine guard name, the CUDA install of its
  torch 2.10.0+cu128.
- **Chatterbox Turbo**: 6 cloned voices, component `chatterbox`, `.venv-engines/chatterbox`, its model set
  (`model_assets.CHATTERBOX_*`), its install-depth rule (`long_paths.CHATTERBOX_*`, `chatterbox_env.install_depth_problem`),
  the move-out-of-base migration, the local-worker adapter (`local_engine_worker.ChatterboxAdapter`).
- About 3,700 lines of exclusive production modules (`chatterbox_env`, `chatterbox_synth`, `qwen3_worker`,
  `qwen3_wheels`, `qwen3_clone_setup(_ui)`, `qwen3_install_ui`) plus the Qwen3-only remainder of the four `qwen3_*`
  infrastructure modules and the branches in about 30 mixed files; 33 test modules named for the retired engines (about
  18,800 lines), of which six protect shared infrastructure and are split rather than deleted; 15 developer tools; 12
  reference WAVs; 14 voice previews; 10 `coverage.json` feature ids.

### 7.2 What stays (boundary)

- **OmniVoice's clone mechanism**: `clone_references.py` and `clone_references.json` trimmed to the 6 `omnivoice`
  entries (`load()` requires `len(entries) == len(voice_registry.VOICE_REFERENCES)`, both shrink 18 → 6; drop
  `TEXT_ELSEWHERE`); the 6 OmniVoice WAVs.
- **The CUDA 12.8 index** (OmniVoice's torch 2.8.0+cu128). **The one-machine GPU mutex** (`MachineGuard` base; OmniVoice's
  `AudiobookCreationTool-OmniVoice-ModelGuard-v1`). **The setup lock every optional install takes** (re-homed in P01-E).
- Kokoro's local-engine worker, Job Object and runtime-use lock; Edge's concurrency.
- The shared containment, download and synthesis-assembly code (section 5.8), under neutral names.

### 7.3 Mixed production files to edit (P01-C/D/E)

`tts/engines/registry.py` (QWEN3/CHATTERBOX definitions; nested/sibling fields), `shared/engine_policy.py`,
`tts/voice_registry.py` (rows, presets, group labels, `REFERENCE_FOLDERS`/`REFERENCE_RECORDINGS`/`VOICE_REFERENCES`),
`tts/voice_install.py`, `tts/local_engine_host.py` (`WORKER_EVERYWHERE`, `isolation_enabled`), `tts/local_engine_worker.py`,
`tts/model_assets.py`, `tts/optional_setup*.py`, `shared/optional_setup_protocol.py` (5 → 2 components: Kokoro,
OmniVoice), `shared/optional_setup_client.py`, `shared/bootstrap.py` (Chatterbox suite ~l.1522-1686, Qwen3 lease wording
~l.2059-2129, first-run notes, `_check_chatterbox_engine`), `shared/venv_layout.py`, `shared/engine_lease.py`,
`shared/maintenance.py`/`cleanup_worker.py`/`preferences_ui.py` (wording and lease), `shared/long_paths.py`,
`shared/release.py` (18 → 6 WAVs; `_refuse_developer_mode`), `shared/config.py` and `config.toml` (`developer_mode`),
`tts/epub2tts_gui.py` (Qwen3 setup row and disclosure, Chatterbox status, `convert_with_qwen3`/`convert_with_chatterbox`,
`ITEM_STOP_S`, `voice_readiness`; the layout is measured against the Qwen3 disclosure — ACT72-058 — so layout tests need
care), `tts/generate_voice_samples.py`, `tts/worker_limits.py`, `tts/speech/profiles.py`, `speech/glossary.py`,
`speech/data/modes.json`, `tts/quality_corpus.py`, `scripts/launcher.py` (`WINDOWS_TTS_DESCRIPTION` names only Kokoro,
Chatterbox and Qwen3 — after removal one description, "Edge TTS or the local Kokoro and OmniVoice voices", serves both
platforms), READMEs, `.gitignore` (reference-WAV allowlist, `.venv-qwen3` lines), `.gitattributes` (the
`scripts/tts/data/*.json` LF rule follows the move).

The base `pyproject.toml`/`uv.lock` contain **no** retired-engine-only dependencies (Phase 5C/5D already moved them out);
only a comment changes. Engine locks for Qwen3/Chatterbox go with their projects.

### 7.4 Tests, developer tools, gate

- **Delete (exclusive)**: `test_chatterbox_*` (17), `chatterbox_wheel.py`, `test_qwen3_{calm_harness,clone_setup,gui,
  install_ui,nested_adoption,packaging,transcript_review,uv_project,worker}.py`, `test_qwen_evaluation.py`,
  `test_bundled_clone_transcripts.py`, `test_clone_transcript_{bundle,extract}.py`, goldens `golden/speech/{chatterbox,
  qwen3}.json` (plus their `MANIFEST.json`/`g1-verdicts.json` entries).
- **Split and keep**: `test_qwen3_process.py`, `test_qwen3_lifecycle_locks.py`, `test_qwen3_runtime.py`,
  `test_qwen3_setup.py`, `test_qwen3_synth.py`, `test_qwen3_environment_layout.py` (renamed with the shared modules).
- **Edit (mixed)**: about 100 modules mention the retired engines (largest: `test_engine_policy`, `test_voice_labels`,
  `test_voice_previews`, `test_optional_tts_setup`, `test_optional_setup_acquisition`, `test_omnivoice_layout`,
  `test_tts_voice_states_layout`, `test_tts_final_tail`, `test_clone_references`, `test_reference_directory`,
  `test_cleanup_engine_lease`, `test_suite_isolation`, `test_release_packaging`, `test_release_installer`,
  `test_long_paths`, `test_layout_canary`, `test_dependency_locks`, `test_developer_mode` (mostly retired)); `conftest.py`
  (`_no_real_qwen3_install`, `chatterbox_in_process_worker`, Qwen3 guarded paths); `routine_effects.MODEL_LIBRARIES`.
- **Dev tools to delete**: `chatterbox_colon_matrix.py`, `clone_transcript_{bundle,extract}.py`,
  `qwen3_calm_{experiment,venv_tools,worker}.py`, `qwen3_transcript_review.py`, `qwen_eval_*` (8 files).
  **Edit**: `voice_previews.py`, `speech_ab.py`, `speech_characterization.py`, `omnivoice_p4_acceptance.py`,
  `engine_python.py`, `macos_p4a_omnivoice*.py`.
- **Gate**: 10 retired `coverage.json` features; `qualification/optional_engines.py` (half of it), `journeys/setup.py`
  `CHOICES`, `journeys/inventory.py` engine families, `helpers/scenario_semantics.py`, `verification.json` skip rules.
  Most of this is retired outright in P01-A rather than edited (section 10).

### 7.5 Invalid and retired voice identifiers

The selected voice is **not persisted** across sessions (`epub2tts_gui.py` initialises it from `default_voice_label()`;
`settings.json` holds directory memory only; `config.toml` has no voice key). Voice identities appear in a run's frozen
snapshot, output names, `batch_convert.py --speaker` (Edge only) and developer files. Today
`epub2tts_gui._on_voice_selected` (~l.1968) **substitutes the default voice**, with a log line, for a voice whose engine
is not offered (the macOS stale-selection case); `get_voice()` returns `None` for an unknown label and Start refuses an
unavailable voice (`test_tts_preparation::test_a_voice_made_unavailable_while_preparing_stops_the_run_before_synthesis`).

P01 rule: an unknown or retired voice identity (label or `(backend, voice_id)`) is **refused with a clear message at
Start and at any entry point that accepts one; never substituted**. After removal every registered engine is offered on
both platforms, so the substitution branch becomes unreachable and is removed rather than kept as a silent fallback.
`engine_policy.is_offered`/`not_offered_message` must tolerate an unregistered key (P01-E checks it). A regression test
covers a retired identity (for example `("qwen3", "qwen3-aiden")`) being refused. P01 does **not** add cleanup of
retired engines in earlier installs (owner policy, section 2).

---

## 8. Environment and installation architecture

### 8.1 Target layout and ownership

| Path | Holds | Owned by | Tracked |
|---|---|---|---|
| `env/pyproject.toml`, `env/uv.lock` | Base environment project (29 Windows / 28 macOS packages; `package = false`; pytest in the `dev` group) | Developers | yes |
| `env/projects/kokoro/`, `env/projects/omnivoice/` | Engine projects and locks (Kokoro 99/97 packages; OmniVoice 88 Windows with torch 2.8.0+cu128, 86 macOS) | Developers | yes |
| `env/.venv/` | Base environment, built by `uv sync --locked` of `env/` | bootstrap | no |
| `env/.venv-engines/<engine>/` | Kokoro and OmniVoice environments (`UV_PROJECT_ENVIRONMENT` pointed here); never inside the base environment | engine installers | no |
| `env/python/` | uv-managed CPython 3.12.15 (`UV_PYTHON_INSTALL_DIR`) | stage 0 | no |
| `env/uv/` | pinned `uv(.exe)`, its confined home (`home/`), scratch (`t/`) | stage 0 / `uv_runner` | no |
| `env/cache/` | uv package cache `env/cache/uv` (`UV_CACHE_DIR`) and, beside it, the verified Python archive mirror `env/cache/mirror` (P03-B, 16.31: never inside the package cache, which `uv cache prune` empties of anything not uv's own) | `uv_runner` | no |
| `files/runtime-data/` | settings, logs, models (Kokoro, OmniVoice, spaCy, NLTK, HF hub), locks, maintenance state | app | no |
| `files/bin/` | portable FFmpeg | app | no |

Rules carried forward: no system Python; explicit download consent; pinned identities and hashes; independent base,
Kokoro and OmniVoice environments with independent install and targeted repair; receipts only after the RECORD check and
the import/engine proof; current-version interruption recovery (`VenvReplacement`: `.venv.replaced`/`.venv.discarded`
under `env/`); engine runtime-use locks; healthy installs launch offline; installed environments are **not** assumed
portable when their location or interpreter home changes (the existing foreign-base-Python check and repair route stay).

*Superseded by P02-B-R2 and P02-C (16.19, 16.25): an environment is this copy's only when its ownership record names that
very folder. A moved or copied app folder is refused, not repaired. P03 carries that rule to the `env/` paths.*

### 8.2 What P02 retires and what stays

| Retire (P02) | Keep |
|---|---|
| Legacy interpreter `files/runtime-data/python` (`app_python.LEGACY_*`, `bootstrap.LEGACY_APP_PYTHON`, `optional_setup_protocol.APP_PYTHON_PARTS`, `venv_integrity.APP_PYTHON_PARTS`, `cleanup_state.app_base_python` legacy branch) | Managed-interpreter resolver and `owner_of_home` (copied-folder detection, `venv_integrity.foreign_base_python`) |
| pip-era recognition (`assess_venv_health` "legacy-environment", `in_place_sync_problem` legacy parts, requirements-state migration) | `uv_runner.built_by_uv` as a "built by this app" check |
| Move Kokoro/Chatterbox out of an earlier base (`migrate_kokoro_out_of_base`, `_move_engines_out_of_base`, `kokoro_env.base_carries_kokoro`) | Kokoro's current build, repair, kept spaCy wheel install and runtime lock |
| Nested `.venv/engines/*`, sibling `.venv-omnivoice`/`.venv-qwen3`, set-aside retirement (`venv_layout` engines concept, `registry` `nested_environment`/`sibling_environment`/`legacy_environments`, `omnivoice_runtime` nested/legacy receipts and `assess_legacy`, `omnivoice_setup.retire_nested`/`retire_legacy`, `engine_env.retire`, `bootstrap._carry_held_environments`) | `omnivoice_runtime.venv_dir()` returning the canonical path; OmniVoice adopt/repair of its own environment; a foreign folder at the engine path handled safely (I: retire to set-aside vs. refuse — P02-C decides, never delete unknown data) |
| `legacy_cleanup.py` and Preferences' "Remove Earlier-Version Files…" (D-90-2) | Clear Downloaded Data (closed four-id catalog, post-exit helper) |
| Mandatory offline-first gating: offline sync before consent, `OFFLINE_MISSING_MARKERS` as a gate, kept-wheel-only paths, "repair needs the cache" logic | The package cache as an efficiency (online sync uses it), consent before every download, offline launch of a healthy install |
| `scripts/Universal` stale-layout notice | — |

### 8.3 Unresolved technical questions (P03 resolves them by experiment, not assumption)

1. **uv project discovery with nested projects.** `env/projects/kokoro/pyproject.toml` sits below `env/pyproject.toml`.
   uv treats a parent as a workspace root only when it declares `[tool.uv.workspace]`, which the base project does not;
   P03-A confirms with `uv lock --check` on all three projects (offline) and `uv sync --locked --dry-run` that each
   project resolves independently and the locks are unchanged after the move.
   *Answered by P03-A (16.29): all three `uv lock --check` pass offline with an explicit project, and
   `uv sync --locked --dry-run` resolves each with its own confined environment; no workspace is formed (the base
   project declares none); locks byte-identical.*
2. **Lock identity.** Moving a `pyproject.toml`/`uv.lock` pair changes `uv_runner.lock_identity`/receipt identity inputs
   if they include paths; receipts must change only where intended (fresh installs rebuild anyway).
   *Answered by P03-A (16.29): the identity is the two files' contents plus the uv version, never a path, so nothing
   changed.*
3. **Path depth.** `env\` adds 4 characters to every environment path; managed Python moves from
   `files\runtime-data\uv\python` to `env\python` (shorter). The empirical constants (`bootstrap.DEEPEST_FILE_CHARS` 172,
   `DEEPEST_NATIVE_LIBRARY_CHARS` 136, OmniVoice 176/140, duplicated in `long_paths.py` and `omnivoice_runtime.py`) are
   re-measured on real installs, and README's path-length section updated.
   *P03-B part (16.31): the deepest file of a real stage-0 `env\python` install is 145 characters below the app folder
   (164 at the old place); the cache prefix is 10 characters shorter (arithmetic). The environments' constants are
   unchanged because the environments did not move; their re-measurement and README stay with P03-C/P03-D.*
   *P03-C (16.35): the environments' constants carry exactly the four characters of `env\` (base 176/140, OmniVoice
   180/144; folder limits 83/119 and 79/115), provisional: no fresh install exists at the new places, so P03-D measures and
   replaces them. README updated with a provisional note.*
   *Answered by P03-D (16.37): measured on two real Windows installs at the `env/` places (a fresh extracted candidate and
   the rebuilt canonical checkout, identical): Kokoro 170/139 (file/native), OmniVoice 173/140, base 124/124, managed
   Python 146/76, models 142. Base constants 177/143 (folder limits 82/116), OmniVoice 180/144 (79/115) as measured plus
   the historical +7/+4; README updated. macOS has no path-length rule.* *P03-D macOS (16.39): a fresh macOS install in a
   folder of 118 characters with spaces and parentheses installed and ran all three engines; the Windows constants were not
   changed.*
4. **Stage-0 result file.** Windows writes a root-relative interpreter path, macOS an absolute one; both move to
   `env/python/…`. Keep `files/temp/bootstrap/selected-python.txt` (ignored scratch) unless P03 finds a reason to move it.
   *Answered by P03-B (16.31): kept there. Windows writes `env\python\cpython-3.12.15-windows-x86_64-none\python.exe`,
   relative (verified natively through PowerShell and the CMD fallback); macOS the absolute
   `<app>/env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12` (static and simulated).*
5. **macOS optional-setup interpreter-chain check** (`optional_setup_protocol._venv_link_problem`) hardcodes `.venv/bin`
   and the managed path; it must follow, or the setup worker refuses to run on a Mac.
   *P03-B (16.31): the managed path follows through `app_python.managed` (now `env/python/<key>/bin/python3.12`) with no
   code change; `.venv/bin` comes from `env_paths.base_env` and moves in P03-C. Native macOS confirmation at P03-D.*
   *P03-C (16.35): it follows `env_paths.base_env` to `env/.venv/bin` with no change to the chain check; proved here only by
   path tests (the POSIX chain tests skip on Windows); native macOS at P03-D.*
   *Answered natively by P03-D macOS (16.39): on Apple Silicon the production `interpreter_problem` accepted uv's absolute
   link, the `-m venv` two-link chain and the base's own `python3` redirect, and refused the minor-version folder route,
   dangling, another copy's and the system's Python, a loop, a relative path with a folder, an unexpected link name, a
   linked or group-writable `bin` and a `pyvenv.cfg` home through the minor link (13/13 as expected); a real fresh install
   and the canonical checkout ran OmniVoice's and Kokoro's setup workers through it. No code change.*
6. **The owner's canonical checkout transition.** It holds a 14 GB v0.8.1-era `.venv` (with nested Qwen3/OmniVoice),
   `.venv-engines/{chatterbox,kokoro}` (4.1 GB), `files/runtime-data/uv` (229 MB), `uvc` (2.2 GB) and 11 GB of models
   (including `qwen3-tts`). v0.9.0 builds fresh environments in `env/`; the old folders are no longer used. Deleting them,
   and the Qwen3 models, is the owner's decision (D-90-3); check free space before building `env/` (Kokoro about 2 GB,
   OmniVoice about 3.7 GB download on Windows).

---

## 9. Protected application behaviour and regression inventory

### 9.1 Protected behaviour (must not regress)

Everything in the Feature Map except the retired engines, in particular: the 3,282-track / 13-book MP3 workload and MP3
preparation responsiveness; large M4B Maker workloads; background preparation with a responsive Tk loop; every
metadata, artwork and chapter-boundary behaviour; existing narration voices, timing presets and speech preparation;
Pause, Resume, Cancel and Retry Failed; process containment and shutdown; source preservation; safe output reservation
and publication; M4B metadata editing without re-encoding; Cover Image; Windows and macOS UI behaviour (920x600 /
1024x800 fit, Aqua roles, Dark mode); the accepted v0.8.2 corrections A–D, APP-1 and APP-2.

### 9.2 Key protective tests (keep, relocate with their subject, never weaken)

| Area | Tests (module::test) |
|---|---|
| 13-book MP3 workload | `test_mp3_preparation.py::test_the_owners_13_book_workload_stays_responsive_and_freezes_exactly_what_was_entered[write_id3_tags/combine_mp3s]`, `::test_cancel_while_the_owners_13_book_workload_is_prepared_starts_nothing[...]` (press < 0.5 s, Tk gap < 1.0 s, 3,282 tracks frozen, one run reserved, sources unchanged) |
| Preparation responsiveness | `test_mp3_preparation.py` (heartbeat, cancel/close during preparation, repeated presses, failed/unstartable workers); `test_mp3_adoption_lifecycle.py`; `test_mp3_cp1_remediation.py`; `test_import_readback.py` (20,000 Books, 6,000-row Select All); `test_m4b_preparation.py` (records `press_ms`, `max_gap_ms`, `p95_gap_ms`); `test_cover_preparation.py` |
| Tk discipline | `test_tk_teardown_on_main_thread.py`, `test_tk_finalisation.py`, `test_root_lifetime.py`, the main-thread checks in `test_cover_browser.py`, `test_cover_jobs.py` |
| Jobs | `test_job_control.py`, `test_job_controller.py`, `test_cancel_semantics.py`, `test_book_retry.py`, `test_m4b_retry.py`, `test_mp3_hardening.py`, `test_book_numbering.py`, `test_ffmpeg_cancel.py`, `test_metadata_remux_cancel.py`, `test_edge_cli_m4b_interrupt.py`, `test_cover_cancel_publication.py` |
| Containment and shutdown | `test_child_ownership.py` (kx4, kx7, kx9 spawn allowlist, orderly shutdown, guardian loss), `test_normal_exit_group_retirement.py`, `test_synthesis_worker_group_retirement.py`, `test_close_stops_media_children.py`, `test_first_run_setup_close.py`, `test_first_run_setup_ownership.py`, `test_dialog_containment.py`, `test_no_window_guard.py`, `test_qwen3_process.py` (shared, renamed), `test_local_engine_worker.py` |
| Source preservation | `test_import_coordination.py::test_an_import_never_modifies_a_source_file`, `test_book_run_snapshot.py`, `test_m4b_execution.py::test_a_source_is_never_modified`, `test_cover_source_side.py`, `test_book_workspace.py` |
| Output safety | `test_output_paths.py`, `test_m4b_destinations.py`, `test_edge_publication.py`, `test_cover_jobs.py`, `test_m4b_publication_order.py`, `test_*_staging_release.py`, `test_tool_output_integration.py`, `test_destination_planner_scaling.py`, `output_guard.py` |
| Metadata, artwork, chapters | `test_m4b_chapter_boundaries.py`, `_chapter_validation`, `_chapter_probe`, `_chapter_remux_timescale`, `test_m4b_artwork*.py`, `test_mp3_artwork.py`, `test_mp3_metadata_precedence.py`, `test_mp3_write_id3.py`, `test_shared_metadata.py`, `test_m4b_metadata.py`, `test_m4b_nero_*` |
| Edit without re-encode | `test_m4b_metadata_processing.py` (unchanged chapters never remux; stream copy; artwork only when frozen; failures publish nothing) |
| Narration | `test_speech_*` (pipeline, characterization goldens for Edge/Kokoro/OmniVoice, g1, normalize, document, glossary), `test_tts_preparation.py`, `test_tts_importing.py` (timing presets), `test_tts_jobs.py`, `test_tts_final_tail.py`, `test_kokoro_*`, `test_omnivoice_*`, `test_edge_*`, `test_worker_limits.py`, `test_low_memory.py`, `test_voice_labels.py`, `test_voice_previews.py` |
| Install and launch | `test_bootstrap_*`, `test_uv_provisioning.py`, `test_dependency_locks.py`, `test_venv_integrity.py`, `test_venv_recovery.py`, `test_launch_self_heal.py`, `test_launch_crash_detection.py`, `test_first_run_*`, `test_engine_env.py`, `test_kokoro_env.py`, `test_omnivoice_setup.py`, `test_ffmpeg_health.py`, `test_ffmpeg_portable.py`, `test_long_paths.py`, `test_optional_tts_setup.py` (rewritten for two components) |
| Packaging | `test_release_packaging.py`, `test_release_installer.py` |
| Structure guards (rewritten for the new layout, kept) | `test_application_source_boundary.py`, `test_layout_canary.py`, `test_repository_contract.py`, `test_dev_work_isolation.py`, `test_plan3_boundaries.py`, `test_plan6_boundaries.py`, `test_epub_retirement.py` (the "no EPUB, no bare ffmpeg" scans), `test_ffmpeg_runtime_trust.py`, `test_suite_isolation.py`, `test_routine_guard.py` |

Known gap (recorded, not a P00 action): there is no pytest equivalent of the MP3 13-book workload for a 1,000-file M4B
Maker run; the M4B scaling evidence lives in the gate's `scaling/` scenario. P08 uses a representative real Maker run.

### 9.3 Representative application checks per phase

| After | Agent-run application checks (HOME-PC unless noted) |
|---|---|
| P01 | Launch from the `.bat`; TTS voice list shows exactly 20 voices in Edge/Kokoro/OmniVoice groups; Edge and Kokoro short narrations (decode, duration, speech); setup panel offers Kokoro and OmniVoice only; a retired voice identity refused; all six tools open; Quit clean |
| P02 | Targeted repair of the base and of Kokoro; interrupted repair recovered; healthy install launches with the network unavailable; consent prompt before a download |
| P03 | Fresh first run from a bounded ignored extracted copy (consented downloads; owner approves the size), Kokoro install, OmniVoice install where the GPU allows, independent engine repair, offline launch; same on HOME-MacOS |
| P04 | Both launchers start the app from `src/act`; all six tools; Edge/Kokoro narration; a deterministic candidate ZIP builds in `files/releases/candidates/` and its member list matches the new allowlist; HOME-MacOS launch and a narration |
| P05/P06 | Per refactored area: the module's tests, then the tool exercised in the app with representative inputs (13-book MP3 import and Write ID3 cancel; a Maker build; a Converter split; an Editor save; a Cover batch; a narration with Pause/Resume/Cancel/Retry) |
| P08 | Full native acceptance on Windows and macOS from the candidate; performance comparison (section 13.3) |
| P09 | Fresh install from the final extracted ZIPs on both platforms |

### 9.4 Obsolete verification requirements to retire

Heavyweight admission (`helpers/admission.py`, `posix_stage.py`, `posix_hold.py`, `--admission-*`,
`routine_effects.admitted/require`, `test_heavyweight_admission.py`); qualification scenarios and their semantics
(`qualification/*`, `helpers/scenario_semantics.py`, `derive_expectation.py`, `candidate_source.py`,
`runstore.exact_scenario_problems`, `test_windows_qualification_adapters.py`, `test_scenario_semantics.py`); offline
repair qualification (`fresh_copy --offline`, `fresh_windows`); retired-engine gate content; the evidence ledger
(`helpers/evidence_ledger.py`, `--evidence`, `LEGACY_EVIDENCE_ROOT`); the guarded runner (`guarded_pytest.py`,
`guarded_groups.json`, `test_p05b_isolation.py`); `coverage.json`'s per-source-file review stamps; gate self-test
campaigns (`test_verification_gate_contract.py` 4,202 lines, `test_execution_plan.py`, `test_verify_evidence.py`,
`test_verify_guarded.py`, `test_verification_coverage.py`, `test_surface_discovery.py`, `test_gate_scratch_exception.py`,
`test_native_acceptance.py`, `test_real_media_acceptance.py`, `test_hardening_matrix.py`, `test_final_acceptance_harness.py`,
`test_macos_p1b_gate.py`, `test_macos_p1b_closeout_gate.py`). Native GUI journeys, adapters and the `m4b-scaling`
scenario: retire recommended (D-90-1).

---

## 10. Verification infrastructure retirement boundaries

Principle (`AGENTS.md`): the gate serves the product; do not port tooling that is destined for removal.

| Keep (routine, agent-run) | Retire |
|---|---|
| pytest with explicit config, plugin autoload disabled, collection protection (historical workspaces, runtime data, archived source copies, `env/`) | Everything in section 9.4 |
| A small routine guard in `conftest.py`: no non-loopback network, no real model loads, no desktop hand-offs, no writes to real runtime state, no real provisioning (today `routine_effects.py` + the production-state guard) — inlined into `tests/support/`, no dependency on the gate folder | `coverage.json` (35,536 lines) as an authority; `verification.json` beyond the quick checks |
| `quick` static checks: five permanent documents, doc links, JSON validity, `uv lock --check` on every project, config/version agreement, import smoke | `qualification`, `full`, `regression --component`, `--plan` scheduling, admission |
| Focused runs (`pytest -c tests/pytest.ini tests/<path>`) and a changed-files selection by the source-to-test correspondence: the import, one hop (a `src/act` module's reviewed feature tests plus the test modules that import it, and the regression component it owes; 16.63 D). The planned name convention (`src/act/x/y.py` ↔ `tests/x/test_y*.py`) holds for 18 of 166 modules and is not the rule | Reverse-import routing machinery if the correspondence makes it unnecessary |
| Ruff (developer-only, pinned in the `dev` group, conservative rules, no mass reformat) | |
| Supervised execution with a deadline and child cleanup, if kept small (`winproc.run_supervised`) | Session probes and JUnit reconciliation beyond what pytest already reports (I: keep only if cheap) |

Timing: P01-A retires the admission/qualification/scenario/evidence/guarded-runner/coverage-stamp machinery **before**
engine removal so none of it is edited for retired engines; P04 relocates only what is kept; P07 finishes the minimal gate
(`files/dev-tools/verify.py` or plain documented commands, whichever is simpler) and Ruff.

P01-A outcome (2026-12-02): admission, the evidence ledger, the guarded runner, the review stamps and the three
installation qualifications (fresh-windows, optional-engines, fresh-macos) with their contracts were retired. The
`qualification` and `full` modes, `coverage.json` (feature ids still route focused and changed runs) and the native
journeys/scaling stayed, because D-90-1 is not authorized; this table's right column is otherwise still the P07 target.

**P07-C correction (2026-12-18, 16.63 D).** The source and test correspondence in the Keep column (`src/act/x/y.py` and `tests/x/test_y*.py`) holds for 18 of 166 modules and is not the rule; the rule that holds is the import, one hop (a module's tests are the reviewed feature tests plus the test modules that import it), with the regression component owed for what reaches it through others. The reverse-import row's conditional retirement is assessed in 16.63 G: ready for production source, not for gate, test-support and developer-tool Python.

**P07-D outcome (2026-12-18, 16.67).** The correspondence row above now states the accepted one-hop rule instead of the name convention; the reverse-import row is as 16.63 G and Decisions Q10 leave it. `media/ffmpeg/macho`, genuinely tested by `test_macos_foundation.py`, is mapped and left the guard's exception table; the other three modules with an unnamed importer test are not (their importers only list the path). D-90-6 was decided and implemented in P04-F5, not pending.

**P07-B outcome (2026-12-18, 16.65).** The Ruff row is done as written: pinned (`ruff==0.17.8`) in the `dev` group only, one configuration in `[tool.ruff]` of `env/pyproject.toml`, one documented command, a conservative rule set, no reformat. A deleted or renamed test is now resolved function by function (16.65 B): a file name or a function name finds candidates, only a similar body verifies a successor, and what has none stays an explicit unresolved responsibility, never a silent success.

---

## 11. Refinements to the supplied architecture (with reasons)

1. **Shared code inside `qwen3_*` modules is split out first (P01-B).** Without it engine removal breaks OmniVoice,
   Kokoro's host and the setup pipeline (section 5.8).
2. **Verification retirement starts in P01-A, not P07.** `coverage.json` review stamps, qualification adapters and
   admission would otherwise need edits for every engine-removal and relocation change; owner direction is to retire
   tooling as early as safely practical. P07 still completes the developer-experience work.
3. **The engine registry moves to `act/runtime/engines.py`.** It is provisioning data that `shared` (future `core`/
   `runtime`) already imports; placing it under `features/tts` would keep the inversion.
4. **M4B shared processing lives in `act/media/m4b/`.** Converter, Maker and Editor share eleven modules; a separate
   `features/m4b_common` would be a feature that is not a tool.
5. **Reference recordings move into `act/resources/voices/omnivoice/`;** other data stays beside its reading module.
   The release then ships `src/act` whole, and the separate WAV allowlist disappears; module-owned JSON does not need a
   resources package.
6. **`env/cache/` also holds uv's verified Python archive mirror** (today `files/runtime-data/uv/mirror`), keeping
   `env/uv/` for the uv binary and its confined home. *P03-B refinement (16.31): as `env/cache/mirror`, a sibling
   of uv's package cache `env/cache/uv`, because `uv cache prune` deletes unknown top-level entries of its own folder.*
7. **`tests/support/`** holds the 25 non-test helpers so `tests/` mirrors `src/act` cleanly.
8. **Process entry contract (P04-A).** Every process entry (GUI, bootstrap, cleanup coordinator, setup worker, Kokoro
   worker, OmniVoice worker, guardian/launch gate, long-path probe) runs as a script file with one small standard-library
   prologue that puts `src/` on `sys.path`, then imports `act.*` absolutely. This keeps today's proven `-I` worker
   semantics inside engine environments that do not contain `act`, works before the base environment exists, and needs
   no installed package, `.pth` file or `PYTHONPATH`. `python -m act` from `src/` remains available to developers.
   String-embedded `-c` probes become small script entries.
9. **The Feature Map becomes the navigation authority** (feature → source → tests) once `coverage.json` is retired; the
   detailed maps under `files/dev-work/feature-map/` fold into it in P07 (shorter, current only).
10. **Phase order kept** (P01 → P09) with two dependency refinements: P01-A (verification diet) and P01-B (shared
    infrastructure extraction) open P01.

No material architectural decision has been changed silently; the items needing the owner are in section 15.

---

## 12. Bounded implementation checkpoints

Each checkpoint is a commit (or a short series) on `0.9.0` that leaves the app runnable and its retained tests passing.
Production code changes only from P01-B on. One mechanical concern per commit (moves are not mixed with logic changes;
formatting is never mixed with behaviour).

**Every checkpoint leaves ACT runnable (P01-A correction).** A knowingly broken intermediate state is never committed.
Changes that cannot be separated without breaking the app (environment manifests and the code that finds them, imports
and the modules they name, worker scripts and the string module names that start them, resources and the code that
loads them, launchers and the stage-0 files they run) land together in one atomic checkpoint, even when that makes it
larger. In particular P03-A to P03-C may land as one checkpoint if a manifest move and its consumers cannot be split, and
P04-B and P04-C (module moves, workers, resources and data) land as one atomic checkpoint. Where a split is used, each
part is proved to launch before it is committed.

### P00 — Architecture preparation (DONE 2026-12-02)

A orientation (master fast-forwarded to `bcd9061`; branch `0.9.0`), B inventory, C relocation map, D regression
inventory, E this plan and the permanent documents.

### P01 — Retired-engine removal

- **P01-A Verification diet (tooling only) — DONE 2026-12-02** (section 16 records what was retired, kept and measured).
  Retired: heavyweight admission, the fresh-windows/optional-engines/fresh-macos qualifications with their exact and
  semantic contracts and offline-repair arms, the evidence ledger, the guarded runner, `coverage.json`'s review stamps,
  their self-tests, flags and policy blocks. Kept (D-90-1 not authorized): native journeys, adapters, the acceptance
  runner, `m4b-scaling` and `edge-low-memory`, the macOS scenarios and the scaling reference digests; `qualification` and
  `full` modes stay for them. The routine guard still loads the gate's active `helpers/routine_context.py` (not obsolete;
  P04-D/P07 move it with the tests). `helpers/execution_plan.py` and `pytest_reports.partition_problems` still carry the
  now-empty guarded-group split, inert, for P07 to excise.
- **Baseline capture — DONE 2026-12-02 with P01-A** on unchanged v0.8.2 application code (`files/dev-work/v0.9.0-baseline/`,
  ignored; summary in section 16 and Handoff). What could not be measured economically is listed there with the
  checkpoint that resolves it. macOS baseline evidence is required on HOME-MacOS before refactored macOS performance is
  qualified (P04-F at the latest, before P08-C).
- **P01-B Extract shared infrastructure (no behaviour change) — DONE 2026-12-03** (section 16.3; homes
  `shared/process_containment.py`, `tts/runtime_support.py`, `tts/setup_support.py`, `tts/local_synthesis.py`).
  `qwen3_process` → neutral containment module;
  `qwen3_runtime`/`qwen3_setup` shared helpers → neutral support/download modules; `qwen3_synth` engine-neutral planner/
  assembly → `local_synthesis`; repoint OmniVoice, Kokoro host, setup pipeline, gate leftovers; split the tests. Names
  are final-ish (they land in `runtime/` and `features/tts/engines/` in P04).
- **P01-C Remove Qwen3 — DONE 2026-12-03** (section 16.5) (CustomVoice and clones): registry entry, voices, presets, GUI setup row/disclosure and
  `convert_with_qwen3`, setup components and acquisition, clone transcript bundle and developer workflow,
  `developer_mode` (config key, `config.py`, release check, tests), models manifest, engine project, tests, dev tools,
  previews, reference WAVs, docs. **In the same checkpoint** every Qwen3 voice identity (label or `(backend, voice_id)`)
  is refused with a clear message at Start and at every entry point that accepts one, never substituted, with its
  regression test (section 7.5) — the refusal is not deferred to P01-E.
- **P01-D Remove Chatterbox Turbo — DONE 2026-12-04** (section 16.7): `chatterbox_env`, `chatterbox_synth`, worker adapter, bootstrap suite and migration,
  depth rule, model assets, setup component, engine project, tests, dev tools, previews, reference WAVs, docs. **In the
  same checkpoint** every Chatterbox voice identity is refused the same way, with its regression test (section 7.5).
- **P01-E Simplify what remains — DONE 2026-12-04** (section 16.9): registry/policy/voice registry (20 voices, both platforms), setup choices (Kokoro,
  OmniVoice), engine lease re-homed (`files/runtime-data/locks/`), maintenance/cleanup/preferences wording, launcher TTS
  description, `local_engine_host` dead branches, `clone_references` 18 → 6, release allowlist 18 → 6 WAVs,
  `.gitignore`/`.gitattributes`, the unknown-voice rule of section 7.5 made general (any unregistered identity, and the
  now-unreachable substitution branch removed; the retired engines' identities are already refused since P01-C/P01-D),
  Feature Map/README text.

### P02 — Installation simplification

- **P02-A Retire cross-version migration** (section 8.2 left column), the Earlier-Version control (D-90-2) and the
  `scripts/Universal` notice.
- **P02-B Retire mandatory offline-first gating**; downloads with consent; cache kept as an efficiency.
- **P02-C Simplify current-version setup and targeted repair** (DONE 2026-12-05: 16.25): base repair, Kokoro repair, OmniVoice repair, interrupted
  repair recovery; foreign/unknown folder handling at an environment path (never delete unknown data).
- **P02-D Retire obsolete tests and requirements** for the removed paths; amend `AGENTS.md` §10 wording if approved
  (D-90-5). (DONE 2026-12-05: 16.27; D-90-5 not approved, `AGENTS.md` unchanged.)

### P03 — Environment consolidation

- **P03-A One environment path authority** (stdlib-only, importable before any venv) used by bootstrap, `uv_runner`,
  `engine_env`, `app_python`, `kokoro_env`, OmniVoice runtime, maintenance, optional setup; move the manifests and locks
  to `env/` and `env/projects/<engine>/` with `git mv`, locks unchanged (`uv lock --check`); answer 8.3 questions 1-2.
  **Done 2026-12-06 (16.29); reviewed: QUALIFIED PASS / ACCEPTED.**
- **P03-B Stage 0 and launchers**: `env/uv`, `env/python`, `env/cache` in `.ps1`, `.cmd`, `.sh`, `.bat`, `.command`;
  pins still held equal by their tests. **Done 2026-12-06 (16.31; the package cache `env/cache/uv` and the mirror
  `env/cache/mirror` are siblings); reviewed FAIL / HOLD on P03-B-F01, corrected by P03-B-R1 (16.33); P03-B-R1 PASS /
  ACCEPTED, P03-B QUALIFIED PASS / ACCEPTED (recorded by P03-C).**
- **P03-C Environments**: `env/.venv`, `env/.venv-engines/{kokoro,omnivoice}`, `check_target`, repair transaction folders
  under `env/`, the macOS interpreter-chain check, long-path constants re-measured, per-component `.gitignore`.
  **Done 2026-12-06 (16.35): a path-authority change only, nothing moved on disk; the long-path constants are provisional
  (+4) until P03-D measures. Reviewed: QUALIFIED PASS / ACCEPTED (recorded by P03-D).**
- **P03-D Acceptance**: fresh first run, independent installs and repairs, offline launch (section 9.3), Windows then
  HOME-MacOS. Owner consents to the download sizes; the extracted copy goes in one bounded ignored location and is removed
  afterwards. The canonical checkout is rebuilt in `env/`; old folders left for D-90-3.
  **Windows part done 2026-12-06 (16.37): fresh install, all three engines, offline use, independent repairs, recovery and
  refusals natively; depths measured; canonical rebuilt in `env/` and developer commands moved to `env/.venv`; awaits
  review. Native macOS part not started (HOME-MacOS, separately).** **Windows reviewed QUALIFIED PASS / ACCEPTED (recorded
  by P03-D macOS).** **macOS part done 2026-12-07 (16.39): fresh install from an extracted candidate through the `.command`,
  all three engines (OmniVoice on MPS), offline use under a deny-network sandbox, independent repairs, interrupted- and
  failed-repair recovery, refusals and Clear Downloaded Data natively; the detached-process cleanup corrected in
  `test_first_run_setup_ownership.py`; canonical Mac checkout rebuilt in `env/` with the developer profile; awaits review.**
  **macOS reviewed QUALIFIED PASS for native application acceptance; P03 held for P03-D-R1 (recorded by P03-D-R1). P03-D-R1
  done 2026-12-07 (16.41): the cleanup test's stand-ins and four Darwin skip-policy entries corrected; awaits review.**
  **P03-D macOS, P03-D-R1 and overall P03 reviewed QUALIFIED PASS / ACCEPTED (recorded by PRE-P04-R1, 2026-12-08).**
  **Windows regression of P03-D-R1 and PRE-P04-R1 done 2026-12-08 (PRE-P04-WIN, 16.45): 0 failed; a stale Windows skip
  ceiling from P03-C found, correction proposed.** **PRE-P04-WIN reviewed QUALIFIED PASS / ACCEPTED (recorded by P04-A,
  which applied the ceiling correction).**

### P04 — Repository and package restructuring

- **P04-A Entry contract and skeleton**: `src/act/` packages with `__init__.py`; the script-entry prologue (refinement
  8); `act/__main__.py`; prove under `-I` that a worker entry inside an engine environment imports what it needs.
  **Done 2026-12-08 (16.47): the approved package tree with docstring-only initializers; the prologue in
  `act/__main__.py` (which refuses, exit 2, until P04-B/P04-C); proved on the managed, base, Kokoro and OmniVoice
  interpreters and on the managed Python with no `env/`; `src/act` in the inventory, closure, routing and guards; `src`
  protected from cleanup. Awaits review; P04-B waits for D-90-1.**
- **P04-B Mechanical relocation** of production modules per section 6 with `git mv` (history kept), one scripted import
  rewrite (`shared.`/`tts.`/`mp3.`/`m4b.`/`artwork.` → `act.…`), string module names (`TOOLS`, `WORKER_MODULE`,
  `ENVIRONMENT_MODULES`, registry installer/worker strings, `launcher` string compares), `parents[N]` depths, marker
  walk-ups replaced by the path authority. No logic change.
- **P04-C Workers, resources and data**: worker scripts, stage-0 files, `python-downloads.json`, JSON data,
  `act/resources/voices/omnivoice/`, `.gitattributes` path rules.
- **P04-D Tests**: `git mv files/tests tests` into the mirrored layout; `tests/pytest.ini` (`testpaths`, `norecursedirs`
  incl. `env`, plugin autoload disabled, `cache_dir`), `conftest.py` path set-up, root derivations in about 170 modules
  (`parents[2]`), structure guards rewritten.
- **P04-E Configuration and tools**: `config.toml` → `files/config/` (`config.py`, `entry_point` value and validation);
  `release.py` and `generate_voice_samples.py` → `files/dev-tools/`; packager rewritten for `src/act` + `env/`
  manifests + `files/config/config.toml`; `dist/` → `files/releases/` (`git`-untracked; moved with byte checks, historical
  archives untouched); local-only `Map-Repo-Structure.bat` → `files/dev-tools/`, `REPO-STRUCTURE.md` → `files/dev-work/`;
  `files/Dockerfile` removed.
- **P04-F Cleanup and acceptance**: delete `scripts/`, transitional shims and compatibility re-exports; HOME-PC and
  HOME-MacOS launch and narration; candidate ZIP build check.

### P05 — Shared service refactoring (one area per checkpoint; behaviour unchanged)

A paths, settings, configuration (one authority; remove the duplicates of section 5.2); B bootstrap and runtime
provisioning (decompose `runtime/bootstrap`); C jobs, cancellation and process ownership; D importing, Book workspace and
output services; E media, metadata, artwork, FFmpeg; F reusable GUI and appearance.

**P05-A DONE 2026-12-16 (Claude Code, HOME-PC, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-A").** One authority for the app's own places (`act.core.paths`), the environments' interpreter
spelled once (`env_paths.interpreter`), Windows' limits once (`long_paths`). The depth item below is resolved: Windows'
loader refuses a native library loaded by a full path of 251 or more characters (measured; the same boundary as
16.23's probe), so the long-path folder limits are 107 (app) and 106 (OmniVoice), and the rule and the live probe
agree. P05-B is next; the macOS exit delay below stays with P05-C.

**P05-B DONE 2026-12-16 (Claude Code, HOME-PC, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-B").** `runtime/bootstrap/` is eleven modules in one dependency direction: `common`, `ownership`,
`processes`, `dialogs`, `base_env`, `optional_engines`, `ffmpeg_repair`, `repair`, `launch`, `first_run`, `cli`
(`__main__.py` keeps the prologue). §6.4's candidates hold, with three shared foundations and two helpers added and
`engines.py` named `optional_engines.py`. Code moved verbatim; behaviour unchanged. P05-C is next.

**P05-C DONE 2026-12-16 (Claude Code, HOME-MacOS, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-C").** `core/jobs.py` was split once, where it already had a seam: the run and its controller stay,
reporting is `core/job_reporting.py`. Process ownership kept. The exit delay below was an unnecessary wait, corrected
(1.36 s to 0.34 s); P04-F27's Tk collection observation was a real defect, corrected. P05-D is next.

**P05-D DONE 2026-12-16 (Claude Code, HOME-PC, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-D").** Reviewed first: P05-A, P05-B and P05-C ACCEPTED WITH QUALIFICATIONS (overall 50%, P05 50%).
Staging and publication of a staged output, and the preparation hand-off, are core services (`core/staging.py`,
`core/preparation.py`); the per-output pattern stays the two M4B engines' and is not generalised; FFmpeg and media naming
stay in `media`. One link rule (`core/links.py`) for outputs, importing and cleanup, so `act.core` no longer reaches
`act.runtime`. The MP3 Tool's second staging removal and the dormant `paths.next_output_dir` / `avoid_input_overwrite`
removed. Importing, the Book workspace, numbering and work areas reviewed and left as they are; the destination-hint
registry (Tk variables in `output_paths`) is left to P05-F. Behaviour unchanged. P05-E is next (not started).

**P05-E DONE 2026-12-16 (Claude Code, HOME-MacOS, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-E").** Reviewed first: P05-D ACCEPTED WITH QUALIFICATIONS (overall 50%, P05 66.7%). `act.media`
imports no feature; `metadata.py` is three modules, artwork loading one module under two container writers, the Converter's
segment transaction is its feature's `processing.py`. FFmpeg health, acquisition and use keep their three modules. A media
read stopped by Cancel is a Cancel (three macOS defects corrected). No FFmpeg command, output, readiness rule or pinned
binary changed. P05-F is next (not started).

**P05-F DONE 2026-12-16 (Claude Code, HOME-PC, branch `feature/p05-shared-services`; see Handoff and Decisions
2026-12-16 "v0.9.0 P05-F").** Reviewed first: P05-E ACCEPTED WITH QUALIFICATIONS (overall 50%, P05 83.3%). The output
displays left `core/output_paths.py` for `ui/destination_hints.py` and end with their panel. `job_ui.py` is three modules
(`main_thread`, `import_ui`, `job_ui`) over `ui/widgets.py`, one direction; `ui/theme.py` is the launcher's shell, and the
unused Windows control catalogue is gone. §6.1's conditional `app/startup.py` was not made: start-up is one order with one
caller. The carried observations are resolved: the interpreter-exit messages were the retained displays meeting the test
harness's finaliser (corrected), and the first MP3 press's 13 to 16 ms is one interpreter collection (left). Behaviour
unchanged. On Windows the full gate on `6d59bc6` passed 15,673 tests with 0 failed, 267 of 267 features and 55 of 56
journeys; its verdict is FAIL for the Kokoro journey's documented refusal. P05 waits for its planning review and the native
macOS confirmation; P06 is not started.

**P05 final macOS closeout DONE 2026-12-17 (Claude Code, HOME-MacOS, branch `feature/p05-shared-services`; see Handoff and
Decisions 2026-12-17).** Reviewed first: P05-F ACCEPTED WITH QUALIFICATIONS (6 of 6 checkpoints; overall 50%), and the Windows
closeout accepted narrowly: `1ec2` and its Kokoro journey stay FAIL, P08 decides for release. The macOS full gate on `b6f56eb`
PASSES (`1b32`: 15,847 passed, 476 policy skips, 0 failed, 49 of 49 applicable journeys, 267 of 267 features), and so does
`macos-close-during-work` (`fc43`). No application, test or gate change was needed, so nothing is owed on Windows for it. P05
awaits its final planning review; P06 is not started.

Historical: what P02-B-R2 recorded for P05 to examine (16.21 and 16.23), as it was then. Both are resolved, the exit delay by
P05-C (1.36 s to 0.34 s) and the depth rule by P05-A (107 and 106, agreeing with the live probe). On macOS a bootstrap process spends about 1.1 s at exit in the
child-ownership shutdown (P05-C; since `9c727c7`, not R2's), which delays the `.command`'s return, not the window.
Windows showed no such delay (a whole `--venv-check` process took about 0.32 s). P05-A/B also: the depth rule
(`install_path_problem`) admits up to 123 characters with long paths on, while the live probe on HOME-PC refused 115 and
above (16.23).

### P06 — Feature-by-feature refactoring

A Cover Image (pilot: establishes the feature package pattern and its tests' layout); B MP3 Tool; C M4B Maker; D M4B
Converter; E M4B Metadata Editor; F TTS Audiobook (panel vs. queue/dispatch; engines). Each: remove proven dead code and
unjustified abstractions inside the feature, keep algorithms that work, run the feature's tests and exercise it in the app.
P06-D also reviews the Converter's 3 % output-length drift guard (`m4b_converter/processing.py`'s `DRIFT_TOLERANCE`, 0.03): a proportional
allowance of the shape FIX-MP3-01 replaced in the MP3 Tool (16.15), there for a different job (arbitrary input codecs).
Recorded for P06 by P02-B-R2 (16.19); unchanged until then.

**P06-A DONE 2026-12-17 (Claude Code, HOME-PC, branch `feature/p06-feature-refactoring`; awaiting review).** Cover Image is five modules:
`plan.py` 260, `processing.py` 407, `browser_model.py` 381, `browser.py` 874 and `panel.py` 2,137 lines (one `panel.py` of 4,037 before). `plan`, `processing` and `browser_model` load no Tk; `browser.py` is the one named module beside a panel that uses `act.ui`; Cover's
preparation copy is the shared service. Behaviour, pictures and widget tree identical; `cover` and `shared` regressions and the four Cover
journeys PASS; no full gate, no macOS run. For P06-B to P06-F: keep the direction and the package guards, split only at clear seams.

**P06-B DONE 2026-12-17 (Claude Code, HOME-PC, branch `feature/p06b-mp3-refactoring`; awaiting review).** The MP3 Tool is six modules:
`workflow.py` 845, `plan.py` 719, `processing.py` 1,516, `attempt.py` 326, `artwork_control.py` 142 and `panel.py` 2,969 lines (`panel.py` 3,479 before). New: `attempt.py` (the run's worker, no Tk) and `artwork_control.py`; the preparation hand-off is the shared service;
`workflow`, `plan` and `processing` are unchanged, so FIX-MP3-01's timing rules did not move. Outputs, dialogs and widget tree
identical; `mp3` and `shared` regressions and the five MP3 journeys (with the launcher layout and live-surface ones) PASS; no full gate, no macOS run.

**P06-C DONE 2026-12-17 (Claude Code, HOME-MacOS, branch `feature/p06c-m4b-maker-refactoring`; awaiting review).** The M4B Maker is six modules:
`workflow.py` 542, `plan.py` 470, `processing.py` 823, `batch.py` 602, `preparation.py` 167 and `panel.py` 2,655 lines (`panel.py` 2,791 before). New:
`preparation.py` (the worker side of a Build, no Tk); `TOOL_KEY` has one owner. Outputs, dialogs and widget tree identical; `maker`, `shared`,
`cover`, `mp3`, `converter` and `metadata` regressions, 20 journeys, the macOS close-during-work scenario, the root `.command` and a real-input Maker
session PASS on macOS (P06-A's and P06-B's macOS follow-ups included); no full gate; implementation `ffb13b5`. For P06-D: keep the direction and the
package guards, split only at clear seams.

**P06-D DONE 2026-12-17 (Claude Code, HOME-PC, branch `feature/p06d-m4b-converter-refactoring`; awaiting review).** The Converter's worker
side is `worker.py` 880 lines (`ConversionWorker`; no Tk; the one module that reserves the run folder) and `panel.py` is 1,856 lines (2,694
before). `naming.py`, `commands.py` and `continuous.py` moved from `act.media.m4b` into the feature; the segment times are
`act.media.m4b.chapters`'. The 3 % drift guard is replaced (Decisions 2026-12-17 "v0.9.0 P06-D", ACT72-083): preflight refuses a file whose
audio stops before its declared end, FFmpeg's own decoder runs strict (`-max_error_rate 0`), and each output is measured by decoding it
against what the plan froze from the source (2,048 source samples once and once more per minute short, that and 0.5 s long). Sound sources
convert to the same bytes (40 of 40 runs, 151 files); damaged sources published in 13 of 36 runs before and in none after. `m4b` and `shared`
regressions, ten journeys, `close-during-work` (with P06-C's owed Windows confirmation) and the root `.bat` PASS on Windows; implementation
`328c16f` and `10448c4`; no full gate, no macOS run: strict decoding, the tail read and the length check owe native macOS confirmation. For
P06-E: keep the direction and the package guards, split only at clear seams.

**P06-E DONE 2026-12-18 (Claude Code, Sonnet 5.5, HOME-MacOS, branch `feature/p06e-m4b-metadata-refactoring`; awaiting review).** The M4B Metadata
Editor is six modules: `workflow.py` 672, `plan.py` 409, `processing.py` 520, `batch.py` 583, `preparation.py` 116 (new: the worker side of an
action press, no Tk; the one module that reserves its run folder) and `panel.py` 2,727 lines (2,818 before). `TOOL_KEY` and the action labels have
one owner (`plan.py`); the source read-back stays in the panel. Outputs, dialogs and widget tree identical to the start source (26 outputs, 16
views); a defect the verification found is corrected in its own commit: Remove Series Numbering failed books whose series name is only
album-implied (Decisions 2026-12-18). P06-D's native macOS confirmation is done (228 of 228 checks of a real-window matrix on the seeking route,
a real xHE-AAC book through `aac_at`, ten journeys, `close-during-work`): no Converter defect (one stale macOS-only guard test repointed). `m4b` and `shared` regressions, the Editor's
journeys, `macos-close-during-work`, the root `.command` and a real mouse-and-keyboard session PASS on macOS; no full gate; implementation `48940da`,
`1cc2132` and `48740af`. For P06-F: keep the direction and the package guards, split only at clear seams.

**P06-F DONE 2026-12-18 (Claude Code, Sonnet 5.5, HOME-PC, branch `feature/p06f-tts-refactoring`; awaiting review).** The TTS Audiobook's panel is five
modules: `panel.py` 2,721 lines (4,221 before), `plan.py` 383 (the frozen run options and the destination planner), `preparation.py` 165 (the worker side
of a Start, no Tk, the one module that reserves its run folder), `dispatch.py` 212 (which engine converts one item) and `worker.py` 802 (one attempt's
pool, its reporting and its settlement); a Start prepares through the shared `act.core.preparation`, whose private TTS copy is gone. No engine, voice,
publication, cancel, pause, retry or settings change; no shared production code changed. The stand-in drive's ten scenarios are identical at the start and
the end; real Kokoro and OmniVoice narration at ordinary integrity succeed; `tts` + `shared` regression, `close-during-work` and 14 of 15 journeys PASS
and `tts.kokoro-local` stays the documented restricted-Windows FAIL (engine-lock refusal at Low integrity). P06-E's native Windows confirmation is done.
Owed: P06-F's native macOS confirmation, then one P06 closeout review; implementation `8f043cf`.

**P06 CLOSEOUT DONE 2026-12-18 (Claude Code, Sonnet 5.5; macOS on HOME-MacOS, branch `feature/p06-closeout-macos`; Windows on HOME-PC, branch `feature/p06-closeout-windows`; awaiting the
final P06 review).** macOS: P06-F's native confirmation and the full gate (`0bd7`, PASS on `6ddc6ec`: 16,717 collected, 16,241 passed, 476 policy skips, 0 failed, 49 of 49 applicable
journeys, 267 of 267 features) after one test-only correction (three macOS-only tests patched the TTS panel for a constant now in `worker.py`); one verification session of that assignment
made unauthorised live Edge requests (disclosed; every native session that Starts a run is now network-sandboxed). Windows: the full gate (`e5dc` on `f31376c`: 16,714 collected, 16,067
passed, 647 policy skips, 0 failed, 55 of 56 journeys, 267 of 267 features) is FAIL for the documented restricted `tts.kokoro-local` journey alone, not waived; no source, test or gate
changed, so the two platforms' gates ran the same application source and tests. A first Windows attempt (`f856`) was stopped when another project's GUI session shared the desktop.
Owed to later phases, not to P06: the restricted Kokoro release disposition, the Windows OmniVoice Smart App Control investigation and P08's other native qualifications, P07's
verification simplification and the historical census mismatches, the six deferred OmniVoice previews, the owner's listening and visual acceptance, ACT72-082 and the extracted-copy
synthesis, final-source packaging and any release promotion (P09).


### P07 — Developer experience consolidation

A finish the minimal gate and retire the rest; B Ruff (pinned, conservative config, developer command, no mass
reformat); C source/test correspondence and collection protections final; D documentation consolidation (Briefing
current architecture, Handoff concise, Feature Map as navigation, Decisions active-only index with history links,
Changelog user-visible); E historical resources and evidence organized (`files/documentation-history/`,
`files/release-history/`, archived plans incl. `Developer-Experience-Upgrade.md`); F repository cleanliness and an
agent-navigation review.

Carried from P04 (owner, P04-F26): canonical changed verification and the changed-routing improvements.

P07-A, P07-C, P07-B, P07-D and P07-E (16.61, 16.63, 16.65, 16.67, 16.69) are done and independently accepted with qualifications; P07-F (the Windows confirmation, repository cleanliness and the agent-navigation review, 16.71) is independently accepted with qualifications too, and planning accepted the complete P07 milestone with qualifications on 2026-12-19 (P07 100%; overall accepted progress 80%).

P07-A (2026-12-18, 16.61) is done: the inert guarded-group split is gone, the routine guard is self-contained in `tests/support/`, and `changed` routing is canonical; nothing in the
D-90-1 family was retired (its consolidated owner-decision list is 16.61 E). (When P07-A was written B to F were not begun; B to F are since done and accepted with qualifications.)

### P08 — Compatibility and regression closeout

A bounded OmniVoice Windows Smart App Control investigation (section 14, R3); B native Windows application acceptance;
C native Apple Silicon macOS acceptance; D performance comparison against the P01 baseline; E correct confirmed
regressions, document remaining limits.

Carried from P04 (owner, P04-F26), each a separate qualification: Windows `m4b-scaling`, Windows `edge-low-memory`, Windows
`close-during-work`, `macos-native-dialogs`, `macos-kx10`, `macos-visual`. Also review the release disposition of the narrow
Windows `tts.kokoro-local` exception. ACT72-082 and the owner's listening and visual approval stay pre-release obligations.

P08-A (the Smart App Control investigation, the restricted Kokoro assessment, the download-consent and clone-proof preparation and the P08-B scope) was independently accepted with qualifications; P08-B (native Windows application acceptance) was independently accepted with qualifications; P08-C (native macOS acceptance and coordinated Windows verification) was independently accepted with qualifications (16.77, 16.79); P08-D (the performance comparison) was independently accepted with qualifications (16.81); P08-E and the complete P08 milestone were independently accepted with qualifications on 2026-12-22 (16.83, 16.85).

### P09 — Release preparation

A VERSION 0.9.0 (code, `env/pyproject.toml`, config); B deterministic Windows/macOS ZIPs from one commit with a closed
allowlist (`src/act`, `env` manifests and locks, `files/config/config.toml`, the platform launcher, README, LICENSE) and
archive integrity; C fresh-install acceptance from the final extracted ZIPs on both platforms; D README, Changelog,
release notes, final review; E integration into `master`, tag and publication only with separate owner authorization.

README work recorded by P02-D for P09 D (the body still describes v0.8.2): "Do not move an app folder…" (a v0.9.0 copy
that was moved or copied is refused, not repaired; Qwen3 is gone), the update path that extracts over a v0.8.1 or later
copy (v0.9.0 is installed in a new, empty folder), the Remove Earlier-Version Files… entry (removed), the retired engines'
rows and the v0.8.2 download names.

### 12.1 Checkpoint dependencies

```
P00 → P01-A → P01-B → P01-C ─┐
                     P01-D ──┴→ P01-E → P02-A → P02-B → P02-C → P02-D
P02 → P03-A → P03-B → P03-C → P03-D (Windows, then Mac)
P03 → P04-A → P04-B → P04-C → P04-D → P04-E → P04-F (Mac launch)
P04 → P05-A → P05-B ; P05-A → P05-C, P05-D, P05-E, P05-F (any order after A)
P05 → P06-A (pilot) → P06-B … P06-F
P06 → P07 ; P08-A may run any time after P03 (it touches only OmniVoice's lock/environment)
P07 → P08-B..E → P09
```

Why this order: unwanted functionality is gone before retained code is moved (P01 before P03/P04); installation is
simplified before its paths move (P02 before P03); environments move while code still has its known layout (P03 before
P04), so each step has one kind of risk; shared services are refactored before the features that use them.

---

## 13. Acceptance criteria

### 13.1 Every checkpoint

- The app launches from the platform launcher on HOME-PC; the checkpoint's representative application checks
  (section 9.3) pass and are reported with what ran, where and the result (PASS/FAIL/BLOCKED/NOT RUN).
- The tests of every touched area pass, plus the structure guards; a full run of the retained suite once per phase on a
  committed candidate (not per commit).
- No retained protective test weakened, skipped or deleted to get a pass; tests of removed functionality are removed
  with it.
- Feature Map, Handoff and (where a decision was made) Decisions updated in the same checkpoint.
- No owner-local file, runtime data or protected path touched; own scratch removed.

### 13.2 Phase-specific

| Phase | Done when |
|---|---|
| P01 | No `qwen`/`chatterbox` reference remains in `scripts/` except deliberate history notes; voice list 20; setup offers 2 components; retired identity refused; OmniVoice and Kokoro tests (incl. the split shared-infra tests) pass; Edge and Kokoro narrate |
| P02 | No legacy-interpreter, nested, sibling, set-aside or pip-era code path remains; base/Kokoro/OmniVoice repair and interrupted-repair recovery pass; offline launch of a healthy install passes |
| P03 | All Python infrastructure under `env/`; manifests and locks tracked and unchanged in content; fresh install and independent repairs pass on Windows and macOS; long-path limits re-measured and documented |
| P04 | Root holds only the approved entries; `scripts/` gone; all imports `act.*`; tests in `tests/`; candidate ZIP builds deterministically with the new allowlist; both platforms launch |
| P05/P06 | Each area's tests pass and the tool behaves as in v0.8.2 in the app; no duplicate path authority remains; measurable responsiveness unchanged |
| P07 | Minimal gate documented in a few commands; Ruff runs clean on its conservative rule set; Briefing/Handoff readable in minutes; history archived with provenance |
| P08 | Windows and macOS native acceptance pass; performance preserved or improved against the P01 baseline, any regression corrected or disclosed (13.3); SAC outcome documented |

### 13.3 Performance policy (corrected in P01-A, owner instruction 2026-12-02)

**v0.9.0 preserves or improves performance.** It never trades performance away for structure. Compared with the P01
baseline (`files/dev-work/v0.9.0-baseline/`) on the same machine and the same workload:

- **Absolute requirements stay absolute**: the 13-book / 3,282-track MP3 test returns from the preparation button in
  under 0.5 s and no Tk gap reaches 1 s; Cancel is acknowledged promptly and leaves nothing running; narration speed
  (RTF), media throughput, warm launch, idle memory, storage use and stability are no worse.
- **Any threshold is a trigger for investigation, never an allowance.** A measured difference beyond normal run-to-run
  variability is investigated. Variability is told apart from a regression by repeating the measurement (cheap
  measurements at least three times, the same conditions, a quiet machine); a difference that reproduces is a regression.
- **A reproducible regression is corrected.** One that cannot be corrected within its checkpoint is disclosed to the
  owner with its measured impact and cause, and stays open; it is never accepted silently or re-labelled as tolerance.
- No invented allowances and no benchmarking framework: the existing measurements (section 16's baseline table) are
  repeated the same way.

### 13.4 Final release acceptance

- Both ZIPs built deterministically from one commit, members exactly the closed allowlist, no environments, caches,
  models, settings, agent configuration, tests or historical material; archive hashes recorded in a manifest.
- From the final extracted ZIPs, on HOME-PC and HOME-MacOS: first run with consent, Edge narration, Kokoro install and
  narration, OmniVoice install and narration where the hardware and Smart App Control allow (else the documented
  limitation), all six tools with representative inputs, Pause/Resume/Cancel/Retry Failed, Quit and relaunch, offline
  relaunch.
- No Git and no system Python needed to run after extraction.
- Owner listening/visual acceptance where subjective; separate owner authorization for merge, tag and publication.

---

## 14. Risks and mitigations

| # | Risk | Mitigation |
|---|---|---|
| R1 | Deleting Qwen3 modules breaks OmniVoice/Kokoro (shared code) | P01-B extraction first, with the split tests green before any deletion |
| R2 | Import-root changes break workers that run under `-I` in engine environments, or bootstrap before the venv exists | P04-A contract proved first on a real Kokoro worker and a pre-venv bootstrap; string module names changed in the same commit as the moves |
| R3 | OmniVoice cannot start under Windows Smart App Control (torch 2.8.0's unsigned `torch\lib\shm.dll`, WinError 4551, HOME-PC 2026-12-02) | P08-A bounded investigation. Lead: on the same machine and day Qwen3's torch 2.10.0+cu128 and Kokoro's torch 2.6.0 environments ran under SAC enforce, so a different torch build may pass SAC's reputation check. Any torch change needs OmniVoice compatibility evidence and a justified relock; never disable SAC or weaken security; if no trusted solution exists, keep and document the limitation |
| R4 | Path depth grows by 4 characters under `env\` and breaks deep installs | Re-measure constants (P03-C); README limits updated; the long-path offer unchanged. *P03-C: constants raised by exactly 4 (provisional); a folder extracted twice into Downloads (86 characters) now needs long paths; P03-D measures a fresh install*. *P03-D: measured on two real installs (16.37); base 177/143 (folder limits 82/116), OmniVoice 180/144 (79/115)* |
| R5 | The running owner app is disturbed by file moves | Running-application rule (section 3) |
| R6 | Layout tests calibrated against the Qwen3 disclosure (ACT72-058) fail after removal | P01-E re-measures the TTS panel at 920x600 and 1024x800 on both themes; a UI that fits is the criterion, not the old numbers |
| R7 | Mass import rewrite hides a behaviour change | Mechanical commits only, scripted, reviewed by diff statistics; tests unchanged in that commit except paths |
| R8 | Retiring gate machinery loses a real safety check | Section 10 keeps the routine guard and production-state protection; each retired module is checked for a production-safety assertion before removal |
| R9 | Fresh-install policy surprises existing users | README and release notes say "install fresh; keep or delete your old folder after saving your files" |
| R10 | Storage: fresh `env/` beside the old environments in the canonical checkout | Check free space first; old folders removed only with owner approval (D-90-3) |
| R11 | Line-ending churn in documents (mixed CRLF blobs) | Check each blob's bytes; Decisions/Changelog edited by byte splice and staged unfiltered |
| R12 | macOS divergence noticed late | Mac launch checks at P03-D and P04-F, not only at P08 |

---

## 15. Owner decisions and open items

| Id | Question | Recommendation | Needed by |
|---|---|---|---|
| D-90-1 | Native GUI journeys (`journeys/`, `adapters/`, `acceptance_runner.py`), the `m4b-scaling` scenario and their baselines: port to the new layout or retire? | Retire. Acceptance is agent-driven actual application use plus the retained pytest suite; archive `scaling/reference.json` digests for P08's representative Converter comparison. **P01-A (2026-12-02): not authorized for unrestricted retirement; all of it was preserved unchanged** (journeys, adapters, runner, large-workload coverage, `m4b-scaling` and its reference digests); separating their valuable assertions from orchestration waits for an owner decision. **D-90-1 implementation (2026-12-08, 16.49): the owner approved the coverage review; replacement coverage E1–E5 built and mapped beside the journeys (Windows evidence); nothing retired; the retain/replace/retire matrix in 16.49 awaits review and the owner's retirement decision**. **Reviewed (recorded by D-90-1-R1): Option A chosen in principle (retire orchestration selectively, keep meaningful coverage); E1–E5 QUALIFIED PASS as additive Windows coverage; no removal approved. D-90-1-R1 (16.51) closed the review's gaps and added native macOS evidence; its assertion-level matrix awaits review and specific removal authorization**. **P07-A (2026-12-18, 16.61 E): the remaining candidates are one consolidated owner-decision list; nothing retired** | Before P04-B (the planner let it wait through P04-A, which moves no module; recorded by P04-A, 16.47) |
| D-90-2 | Preferences & Data "Remove Earlier-Version Files…" exists only for migration. Remove the control with migration? | Remove (consistent with fresh install; a visible but retired-feature change). **APPROVED by the owner 2026-12-04, Option A:** the control and its exclusive implementation removed; existing local files untouched. Done in P02-A (16.11) | P02-A |
| D-90-3 | The canonical checkout's old `.venv` (14 GB), `.venv-engines/{chatterbox,kokoro}` (4.1 GB), `files/runtime-data/uv`, `uvc` (2.2 GB) and Qwen3 models: delete after `env/` works? | Yes, after P03-D passes, listed with sizes, only with explicit approval. **P03-D Windows (16.37): exact inventory presented (31,627 MiB, about 33.2 GB, of candidates, VS Code's isort server still runs on the old `.venv`); nothing deleted; PENDING the owner's explicit decision. P03-D macOS (16.39): Mac inventory presented (4,205 MiB of environment, tooling and cache candidates, plus 135 GiB logical of earlier development copies in `files/dev-work`, eight of them registered Git worktrees); the old `.venv` is still the agent shell's PATH Python only; nothing deleted; PENDING** | P03-D (owner) |
| D-90-4 | The owner's untracked `scripts/project-status.py`: where should it live when `scripts/` disappears? | `files/dev-tools/project-status.py` (left untracked unless the owner says otherwise) | P04-E |
| D-90-5 | Amend `AGENTS.md` §10 ("…install, repair and migration mechanisms and its offline repair cache") to the v0.9.0 policy | Approve a one-line amendment. **Recorded 2026-12-04 (P02-A) and scheduled for P02-D. PENDING after P02-D:** submitting that assignment was not approval, so `AGENTS.md` is unchanged. Proposed sentence (P02-D assignment): "Use the application's own supported installation and current-version repair mechanisms, preserve useful package and model caches, and obtain the required consent before downloads or other resource-changing operations." The same amendment could add `Feature-Map.md`, `GATE.md` and the history index to the orientation paragraph at the top of `AGENTS.md`, which names four of the five documents (P07-F; not applied). | Owner |
| D-90-6 | `test_r3_privacy.py::test_r3_a_sealed_historical_run_still_reads_back_and_its_own_identity_is_current` reads a sealed v0.8.2 run folder that no longer exists, so it skips; on Windows no rule excuses that skip and a full gate fails on it. Retire the test, or keep it failing the gate? | Retire that one test: it checks the integrity of historical evidence only, and the reading and identity mechanisms keep synthetic tests. Never recreate the folder. Opened by P02-D. **DECIDED by the owner 2026-12-14 (retire) and implemented in P04-F5 (`5987c8ec`): the test no longer exists and `test_macos_p1b_gate.py` asserts that no node named `sealed_historical_run` remains; the "still pending" statements of 16.61 E, 16.63 H and earlier Handoff lines were stale (corrected in 16.67); independently confirmed by planning as decided and completed when it accepted P07-D (2026-12-19)** | Owner, before the next full gate (done) |

Still pending from v0.8.2 (unchanged by P00): D-2 external scratch, D-3 ACL-locked folders, D-4 the owner's
uncommitted plan/release-history archiving (the current owner-local deletions and `files/plans/archived-plans/` are D-4's
work and are never absorbed into an agent commit).

---

## 16. Checkpoint outcomes (P01-A to P02-D) and next action

### 16.1 P01-A outcome (DONE 2026-12-02, HOME-PC, Claude Code)

Production code, launchers, `config.toml`, `pyproject.toml` and every `uv.lock` are unchanged (zero diff against
`bcd9061`). The Decisions entry of 2026-12-02 ("v0.9.0 P01-A verification diet") records each retirement and its reason.

- **Retired:** heavyweight admission (`helpers/admission.py`, `posix_stage.py`, `posix_hold.py`, `--admission-*`);
  the fresh-windows, optional-engines and fresh-macos qualifications with their exact and semantic contracts,
  offline-repair arms and derived expectations (`qualification/fresh_windows.py`, `fresh_copy.py`, `optional_engines.py`,
  `fresh_macos_procedure.md`, `helpers/scenario_semantics.py`, `derive_expectation.py`, `candidate_source.py`, the
  offline-boundary block of `qualification/common.py`); the evidence ledger (`--evidence`; its import-closure class
  survives as `helpers/import_closure.py`); the guarded runner (`guarded_pytest.py`, `guarded_groups.json`, the
  `guarded` stage; its production tests moved verbatim to `test_record_access.py` and `test_write_tripwire.py`);
  `coverage.json`'s per-file review stamps and `inventory.py restamp`; the self-tests of only those
  (`test_heavyweight_admission.py`, `test_p05b_isolation.py`, `test_verify_guarded.py`, `test_scenario_semantics.py`,
  `test_windows_qualification_adapters.py`, `qualification_evidence.py`) and their policy blocks, flags and skip rules.
- **Deviations from the scope this section first set out (owner's P01-A assignment overrides it):** `qualification/`,
  the `qualification` and `full` modes, the journeys and the scaling scenario were **kept** (D-90-1 not authorized);
  `routine_effects.py` still loads the gate's active `routine_context.py` and keeps `admitted()`, now node-scoped to a
  full run's declared effects instead of an admission (making it self-contained moves with the tests in P04-D/P07);
  `coverage.json` and `inventory.py check` stay (they still prove every application source file is mapped).
- **Kept:** the routine guard and its protections, collection boundaries, plugin-autoload restriction, supervised
  execution and child cleanup, real-media correctness, privacy and candidate identity, release-integrity and publication
  checks, cancellation and process safety, quick/focused/changed/regression runs, the native journeys, adapters and
  acceptance runner, `m4b-scaling` with `scaling/reference.json`, `edge-low-memory` and the three macOS scenarios.
- **New open coverage issue ACT72-082:** the 23 retired qualification entries of 22 features (real installation,
  repair, local-engine synthesis) are owed by native Application-First checks of an extracted copy in P03-D, P08 and P09.
- **Baseline:** `files/dev-work/v0.9.0-baseline/README.md` (ignored) holds the method, environment, load condition and
  raw output. Windows, unchanged v0.8.2 code, the owner's ACT running jobs (17-28 % CPU before each run), medians over
  three runs (worst in brackets):

  | Workload | Press ms | Max Tk gap ms | Other |
  |---|---|---|---|
  | 13-book / 3,282-track MP3, Write ID3 tags (9 samples) | 1.45 (2.12) | 34.5 (40.5) | adoption 3.96 s; assignment correct; cancel ack 0.020 s after adoption, 0.012 s during preparation |
  | 13-book MP3, Combine MP3s (9) | 1.19 (1.80) | 33.3 (35.5) | adoption 3.84 s; same checks pass |
  | M4B Maker, 5,000 entries | 1.81 (2.21) | 29.4 (29.6) | adoption 0.89 s |
  | M4B Editor save, 5,000 entries | 2.07 (2.13) | 65.9 (82.7) | p95 22.5 ms; adoption 4.81 s |
  | Cover, 5,000 entries | 37.42 (38.59) | 109.1 (109.3) | p95 32.4 ms; adoption 5.38 s |
  | TTS preparation, 2,341 entries + cancel | 14.54 (20.00) | 32.2 (35.0) | cancel to idle 0.13 s |

  *(Correction, 2026-12-22, P08-D, 16.81 B: the Cover and TTS labels in this table are swapped. "Cover, 5,000 entries" is TTS 5,000, and "TTS preparation, 2,341 entries + cancel" is Cover 2,341 with Cancel. The figures are as recorded.)*

  The 13-book MP3 meets the absolute requirements by a wide margin. Not measured in P01-A, with the checkpoint that
  resolves each: warm launch, Edge and Kokoro short-text narration and idle memory (the owner's ACT was running jobs
  from the checkout; capture before P01-B's first production commit, which is equally valid because production is
  unchanged; Phase 8 HOME-PC figures are the interim reference: warm launch 1.3 s, Kokoro warm RTF 0.084); large M4B
  scaling (no large media run; `scaling/reference.json` digests preserved for P08's comparison); OmniVoice (not
  measured, unsupported runs avoided); macOS (required on HOME-MacOS by P04-F, before P08-C).

### 16.2 P01-B: extract shared infrastructure (no behaviour change) — DONE 2026-12-03 (outcome: 16.3)

On branch `0.9.0`, HOME-PC, Claude Code, after the planning/review agent has reviewed P01-A:

1. Check no ACT process runs from the checkout (never terminate the owner's). If the owner's app is idle, capture the
   outstanding Windows baseline items of 16.1 (warm launch, Edge/Kokoro short-text narration, idle memory, GUI and
   workers stated) **before** the first production edit, into `files/dev-work/v0.9.0-baseline/`.
2. Move the shared content listed in section 5.8 out of the four `qwen3_*` modules into engine-neutral modules under
   `scripts/` (final homes come in P04): `qwen3_process` containment (`ProcessJob`, `spawn`, `end_group`,
   `leader_exited`, `hand_over`, `release`, `kill_tree`, `end_unadmitted`, `JobEnd`, `ContainmentUnavailable`);
   `qwen3_runtime` support (`repo_root`, `FileLock`, `MachineGuard`, `GpuInfo`/`detect_gpu`, `format_bytes`,
   `sha256_file`, `scrubbed_path`, `shown_path`, `is_link`, `remove_entry`, `check_relative_name`, `setup_lock_path`);
   `qwen3_setup` download/setup support (`download_file`, `run_command`, `InstallLock`, `SetupCancelled`, `SetupError`,
   `free_bytes`, `hub_url`, `DISK_MARGIN_BYTES`, `Progress`, `_check_cancel`); `qwen3_synth`'s engine-neutral planner,
   assembly, encode and publication → `local_synthesis` (`plan_chunks`, `assemble`, `encode_mp3`, `publish_mp3`,
   `validate_chunk_audio`, `parse_event`, `Chunk`, `AssemblyError`, `chunk_source_spans`). Code moves verbatim; the
   `qwen3_*` modules keep only Qwen3-specific code and import the neutral modules (they are deleted in P01-C).
3. Repoint every retained consumer: OmniVoice (`omnivoice_runtime`, `omnivoice_setup`, `omnivoice_synth`,
   `omnivoice_worker`), the Kokoro host (`local_engine_host`), the setup pipeline (`optional_setup*`,
   `optional_setup_protocol`, `voice_install`, `model_assets`), `epub2tts_gui`, `generate_voice_samples`, `registry`,
   `voice_registry`, `shared/bootstrap`, `shared/engine_lease`, `shared/record_access`, `shared/venv_layout`; the gate
   leftovers (`qualification/common.py` `run_owned`, `journeys/tts.py`); test support (`conftest.py`,
   `job_kernel_standin.py`, `macos_gui_driver.py`, `test_write_tripwire.py`); and the retained developer tools that
   import the shared parts (`omnivoice_*`, `macos_p4a_omnivoice*`, `speech_*`, `voice_previews.py`).
4. Split the tests of section 7.4 "Split and keep" so the shared code's tests follow it under neutral names and the
   Qwen3-only remainder stays with Qwen3 (deleted in P01-C). Repoint test monkeypatch targets to the new module where the
   code now lives; never weaken an assertion. Update `coverage.json` sources and test ids, `verification.json` routes,
   and the Feature Map.
5. Verify: quick mode; focused runs of every moved and repointed area (process containment, locks, setup and download,
   synthesis planner/assembly/publication, OmniVoice, Kokoro host, setup pipeline); a real Kokoro short-text narration
   and a real MP3 publication in the application (Application-First); compare against the P01-A baseline under the
   section 13.3 policy. No macOS claims from Windows runs.
6. Update Handoff, Decisions (if a decision was made), Feature Map; commit; push `0.9.0`; stop for review.

Not in P01-B: removing Qwen3 or Chatterbox (P01-C, P01-D), refusing their voice identities, dependency changes,
renaming into `src/act/` (P04), any behaviour change.

### 16.3 P01-B outcome (DONE 2026-12-03, HOME-PC, Claude Code)

Code commit `724a209` (production, tests and gate data) plus a documents commit. **No behaviour change**: no dependency,
lock, launcher, `config.toml`, environment, voice, GUI or engine-dispatch change. Decisions: 2026-12-03 "v0.9.0 P01-B
shared infrastructure extracted".

| Was | Now (temporary home; P04 moves it into `src/act/`) | Responsibilities |
|---|---|---|
| `tts/qwen3_process.py` (whole module, `git mv`) | `shared/process_containment.py` | Job Object / process-group containment: `ProcessJob`, `spawn`, `end_group`, `leader_exited`, `hand_over`, `release`, `kill_tree`, `end_unadmitted`, `JobEnd`, `ContainmentUnavailable` |
| neutral half of `tts/qwen3_runtime.py` | `tts/runtime_support.py` | `repo_root`, `FileLock`, the `MachineGuard` mechanism (base class; Qwen3 and OmniVoice subclass it under their unchanged names), `GpuInfo`/`detect_gpu`, `format_bytes`, `sha256_file`, `scrubbed_path`, `shown_path`, `is_link`, `remove_entry`, `check_relative_name`, `setup_lock_path`, `EngineUnavailable` |
| neutral half of `tts/qwen3_setup.py` | `tts/setup_support.py` | `download_file` (consent, hash, resume, cancel), `run_command`, `InstallLock`, `SetupError`, `SetupCancelled`, `free_bytes`, `hub_url`, `DISK_MARGIN_BYTES`, `_check_cancel` (`Progress`, listed in 16.2, stayed in `qwen3_setup`: only Qwen3's installer and `optional_setup_acquire._acquire_qwen` use it) |
| neutral half of `tts/qwen3_synth.py` | `tts/local_synthesis.py` | `plan_chunks`, `chunk_source_spans`, `Chunk`, `assemble`, `AssemblyError`, `validate_chunk_audio`, `encode_mp3`, `publish_mp3`, `parse_event`, `SynthesisFailed` |

- **Independence:** none of the four imports `tts.qwen3*` or `chatterbox*`, directly or transitively (static import
  graph, and a live import of each with those modules blocked; negative control confirmed); no circular import; each
  imports alone. `Qwen3Unavailable is runtime_support.EngineUnavailable` and `Qwen3Failed is
  local_synthesis.SynthesisFailed`; no function is re-exported from a Qwen3 module, so a stale monkeypatch fails loudly.
- **Identities kept:** `files/runtime-data/qwen3/setup.lock`, `inference.lock`, `engine.lock`; guard names
  `AudiobookCreationTool-Qwen3-ModelGuard-v1` and `AudiobookCreationTool-OmniVoice-ModelGuard-v1`; download consent,
  hash, resume and cancel; publication. Disclosed wording changes (log-only or chained cause): Decisions 2026-12-03.
- **Consumers repointed:** OmniVoice (`omnivoice_runtime`, `omnivoice_setup`, `omnivoice_synth`, `omnivoice_worker`),
  the Kokoro host (`local_engine_host`), the setup pipeline (`optional_setup`, `optional_setup_acquire`,
  `optional_setup_health`, `optional_setup_worker`, `shared/optional_setup_protocol`), `voice_install`, `model_assets`,
  `epub2tts_gui`, `shared/bootstrap`, `shared/engine_lease`, the Qwen3 modules themselves, the gate's
  `qualification/common.py` and `journeys/tts.py`, `conftest.py` and the retained developer tools. `generate_voice_samples`,
  `registry`, `voice_registry`, `shared/record_access` and `shared/venv_layout` needed no change (they import none of the
  moved names).
- **Tests:** the shared tests of the six "split and keep" files moved verbatim under neutral names
  (`test_process_containment`, `test_runtime_support`, `test_setup_support`, `test_local_synthesis`,
  `test_engine_lease_locks`, `test_venv_layout_nested`); every monkeypatch target follows the code; conftest gained
  `_no_real_setup_command` (refuses a real install command at `tts.setup_support.run_command`). Qwen3-identity assertions
  keep their Qwen3 originals until P01-C, with base-class twins; no assertion was weakened. `coverage.json`,
  `verification.json` and the Feature Map follow.
- **P01-A obligations:** the effect-grant inheritance defect was confirmed (a granted session's children, a nested pytest
  included, inherited `ACT_VERIFY_GRANTED_EFFECTS`) and fixed (`routine_effects.install` pops it; mutation-checked test).
  The two runtime-data teardown errors did not recur with ACT idle (P01-A's 28 modules: 0 such errors), so they were the
  owner's app writing. The two real-app root-lifetime checks passed through an agent-run direct pytest with
  `ACT_VERIFY_GRANTED_EFFECTS=native-desktop,real-app-launch` (3 passed). Committed-tree doc links: 0 broken. **Carried
  forward:** bounded cleanup of `test_first_run_setup_ownership.py`'s `start_new_session=True` processes (including an
  interrupted or abruptly ended run) is owed before the next native macOS full run; it is not verified on Windows.
- **Verification (Windows, HOME-PC, agent-run, ACT idle):** focused 84 modules plus `test_qwen_evaluation` and
  `test_omnivoice_phase1` on `724a209`: 5,257 passed, 275 skipped, 0 failed, 0 errors (Qwen3's modules included);
  Chatterbox and engine dispatch (the 17 `test_chatterbox_*` modules, `test_engine_registry`, `test_tts_preparation`):
  684 passed, 0 failed, 0 skipped; a lock-watch plugin saw no test take a real `files/runtime-data` lock.
  Quick mode: FAIL on `doc-links` only (the owner's unstaged deletions); all other checks PASS. `inventory.py check`: 0
  problems, 280 features. **Application-First** (acceptance runner, token `p01b-724a209`):
  `launcher.six-tools-at-three-sizes` PASS, `mp3.write-id3-then-combine` PASS, `tts.kokoro-local` **FAIL
  (environmental)**: the journey's app is born Low integrity and cannot open the medium-labelled
  `files/runtime-data/kokoro/engine.lock` that an earlier medium-integrity run created on 2026-12-02 (inert probe: Low
  `PermissionError`, medium control acquires; the code path is unchanged by P01-B). Real Kokoro narration through the
  production `kokoro_file_to_mp3` and real worker succeeded in the bench (4 files in each of 9 rounds on `724a209`). NOT RUN: a gate full run
  (required at P01 phase closeout), macOS.
- **Performance (section 13.3), Windows, ACT idle** (`files/dev-work/v0.9.0-baseline/README.md`, P01-B section):

  | Measure | Before (`dc774c9`, 17:13) | After (`724a209`, two runs) |
  |---|---|---|
  | Warm launch to window | 1.127 s (rounds 2-3: 1.10) | 1.105 s; 1.095 s |
  | GUI idle working set / private | 47.0 / 28.8 MB | 44.9 / 28.9 MB; 44.9 / 28.8 MB |
  | Edge narration RTF | 0.0262 | 0.0249; 0.0247 |
  | Kokoro cold file | 23.7 s | 25.4 s; 25.1 s |
  | Kokoro warm RTF | 0.0847 | 0.0928; 0.0921 |
  | Kokoro worker idle private | 3,486 MB | 3,488 MB; 3,481 MB |

  The Kokoro step reproduced, so it was investigated: every module on Kokoro's path is byte-identical to `dc774c9`, and
  an in-place interleaved A/B (worktree `scripts/` switched between `dc774c9` and `724a209`, 3 pairs, then restored and
  checked) measured warm RTF 0.0939 (0.0938-0.0944) for the code before P01-B and 0.0950 (0.0943-0.0951) after, cold
  files 26.2 s and 26.1 s. The old code is as slow now as the new: the step was the machine's state, not the extraction;
  the ≈1 % residual is within single-file spread and one pair reversed it. Re-measured at the P01 phase closeout.
  The preparation probes were compared the same way (worktree `scripts/` and `files/tests/` switched; 3 pairs): the
  13-book MP3 press 1.36 → 1.05 ms (Write ID3) and 1.37 → 1.41 ms (Combine), max Tk gap 29.2 → 25.7 and 29.4 → 26.4 ms;
  M4B, Cover and TTS preparation differ in both directions inside each arm's spread (largest: Cover n=5000 26.56 → 27.23
  ms); assignment, reservation and Cancel identical; every run 20 passed, 0 errors. No regression attributable to P01-B.

### 16.4 P01-C: remove Qwen3 — DONE 2026-12-03 (outcome: 16.5)

On branch `0.9.0`, HOME-PC, Claude Code, after the planning/review agent has reviewed P01-B. Scope as P01-C in section
12 and 7.3/7.4, with these boundaries learned in P01-B:

1. **Delete** `tts/qwen3_runtime.py`, `qwen3_setup.py`, `qwen3_synth.py`, `qwen3_worker.py`, `qwen3_wheels.py`,
   `qwen3_clone_setup.py`, `qwen3_clone_setup_ui.py`, `qwen3_install_ui.py`, the Qwen3 engine project and models
   manifest, and the Qwen3-only tests and dev tools of 7.4. Nothing retained may import them; the neutral modules of 16.3
   already do not.
2. **Move first, then delete:** 13 retained test modules import helpers from `test_qwen3_*` files:
   `test_cleanup_engine_lease`, `test_developer_mode`, `test_engine_env`, `test_engine_policy`, `test_omnivoice_gui`,
   `test_omnivoice_layout`, `test_omnivoice_reference`, `test_omnivoice_setup`, `test_optional_setup_acquisition`,
   `test_optional_tts_setup`, `test_tts_output_names`, `test_venv_recovery`, `test_write_tripwire`
   (`test_bundled_clone_transcripts` goes with Qwen3). Where the helper already lives in a neutral module and the Qwen3
   file only re-imports it (`make_junction`, `Hub`, `opener`, `no_sleep`, `ALL_FREE`, `wait_free`), repoint the
   import; move every other still-needed helper (for example `sandbox`, `make_uv_engine`, `make_managed_python`,
   `make_engine_project`, `held_by_another_process`, `FakeRunner`, `Qwen3Stub`, `panel_kwargs`, `select`) into a neutral
   test module, or drop the test with a reason, before the Qwen3 test files go. The macOS GUI driver's setup stand-in
   (`files/tests/macos_gui_driver.py`) still imports `tts.qwen3_setup`, unused since P01-B: drop it with Qwen3.
3. **Trim, with a disclosed wording change:** `setup_support.InstallLock` still checks Qwen3's `inference.lock` and
   `engine.lock` and keeps the released Windows Qwen3 wording; the download User-Agent is `ACT-Qwen3-Setup`. Both lose
   Qwen3 in P01-C (record the new words in Decisions).
4. **Tests that need a non-Qwen3 subject:** `test_qwen3_lifecycle_locks`'s repair-around-engine tests (keep them against
   OmniVoice or drop them with a reason), `test_venv_layout_nested` (built on `venv_layout.NESTED_QWEN3`/`LEGACY_QWEN3`),
   the Qwen3-worded busy/denied guard tests (the base-class twins in `test_runtime_support` stay).
5. **conftest:** remove `_no_real_qwen3_install` (only the Qwen3 guard rename is left in it); keep
   `_no_real_setup_command`.
6. **Leave for later checkpoints:** the setup lock's place `files/runtime-data/qwen3/setup.lock` (re-homed in P01-E with
   the engine lease); `test_local_synthesis`'s assembly test that uses the preset `chatterbox-female-1` (P01-D).
7. **Refuse every Qwen3 voice identity** at Start and at every entry point that accepts one, with its regression test
   (section 7.5), in the same checkpoint.

### 16.5 P01-C outcome (DONE 2026-12-03, HOME-PC, Claude Code)

One code commit (production, tests, gate data, developer tools) plus a documents commit. Decisions: 2026-12-03 "v0.9.0
P01-C Qwen3-TTS removed completely" (every changed wording, old → new). Chatterbox Turbo is untouched (P01-D).

- **Removed:** the eight Qwen3 voices and both components; `tts/qwen3_runtime`, `qwen3_setup`, `qwen3_synth`,
  `qwen3_worker`, `qwen3_wheels`, `qwen3_clone_setup`, `qwen3_clone_setup_ui`, `qwen3_install_ui`, `qwen3_models.json`,
  the engine project `tts/engines/qwen3/` (pyproject and lock), `tts/data/bundled_clone_transcripts.json`, the six Qwen3
  reference WAVs and eight previews, the Qwen3 speech route and mode-table row, `convert_with_qwen3` and the panel's Qwen3
  setup row and disclosure (with the compact-layout logic that existed only for it), `developer_mode` (`[development]`,
  `DevelopmentConfig`, the release check), 20 Qwen3-only test modules plus `golden/speech/qwen3.json`, 14 developer
  tools. `scripts/`: 63 files, 12 deleted, +503/−7,667 lines; `files/tests`: 112 files, +3,188/−17,698.
- **Retained, unchanged in behaviour:** Edge, Kokoro, Chatterbox Turbo and OmniVoice voices, labels, identities, order,
  presets and narration; Steffan the default; all six tools; the neutral modules of 16.3; the 12 clone references
  (6 OmniVoice, 6 Chatterbox); base `pyproject.toml`/`uv.lock` and every retained engine lock (no relock, no upgrade).
- **Refusal (section 7.5), in this checkpoint:** `voice_registry.RETIRED_VOICES` (eight labels and
  `(backend, voice_id)` pairs), `engine_policy.RETIRED_ENGINE_NAMES`/`RETIRED_COMPONENT_ENGINES`. Start refuses a
  removed voice by name before anything is reserved, installed, downloaded or synthesised; a selection naming one selects
  nothing; Retry Failed and a frozen run of the engine fail before any item; the per-item dispatch refuses any
  unregistered non-Edge backend instead of falling through to Edge (mutation-checked: control passes, the mutant without
  the guard fails); setup requests and the acquirer refuse both components as removed; no registered row may reuse a
  removed identity or label. Win32 and Darwin are both parametrized in the tests.
- **Locks:** `InstallLock` takes the process lock and `setup.lock` only; `EnvironmentLease` takes `setup.lock`, then
  OmniVoice's two, all or none, fail-closed, links refused. Qwen3's own `inference.lock`/`engine.lock` are neither taken
  nor checked (a test holds them in another process and both still succeed). `setup.lock` stays in
  `files/runtime-data/qwen3/` until P01-E. Download User-Agent `ACT-Setup`.
- **Tests:** helpers moved to `files/tests/engine_test_support.py` and `tts_panel_support.py` before the Qwen3 files
  went; repair-around-engine, lease and nested-layout tests re-based on OmniVoice; conftest `_no_real_qwen3_install` and
  the `developer_mode` fixture removed, `_no_real_setup_command` kept; button inventory 147 → 138. `coverage.json`
  (273 features), `verification.json` (dead entries, Darwin ceilings, the renamed
  `windows-engine-stand-ins-and-named-mutex` rule) and the Feature Map follow.
- **Transitional Qwen3 references kept, each with its removal point:** the setup lock's folder (P01-E); `venv_layout`'s
  earlier Qwen3 environment paths, `legacy_cleanup`'s keys and conftest's guards on leftover owner data (P02); the
  retired-identity tables and their negative tests (permanent); history and provenance comments.
- **Verification (Windows, HOME-PC, agent-run, not independent; ACT idle):** see Handoff "Verification and Evidence" →
  P01-C. Full retained suite: 15,392 passed, 626 skipped, 6 failed, 2 errors. Two failures were P01-C misses (stale
  34-voice pins) and were fixed and re-run. Four are not P01-C's: the release-packaging untracked-file check (passes only
  once committed; PASS on `3c3afc4`), the base `uv.lock` working copy carrying CRLF (owner checkout state since
  2026-12-02), and two tests left stale by `2aadeaa` (empty run folders released). The 2 errors are the designed
  refusal of the real-app root-lifetime nodes outside a full run. Native journeys found two gate-data misses (the live
  index still listed `qwen3_details_btn`; the first-run journey's selection vector had five entries); both fixed and
  re-run PASS.
- **Performance (section 13.3), Windows, ACT idle** (P01-B's bench unchanged, label `p01c-wt`, 3 rounds on the P01-C
  working tree, commit headroom 18.0 GB; raw output `files/dev-work/v0.9.0-baseline/p01b/p01c-wt/`, ignored):

  | Measure | P01-B (`724a209`; in-place A/B in brackets) | P01-C (3 rounds) |
  |---|---|---|
  | Warm launch to window | 1.105 s; 1.095 s | 1.103 / 1.099 / 1.097 s |
  | GUI idle working set / private | 44.9 / 28.9 MB; 44.9 / 28.8 MB | 45.0/28.8, 44.7/28.6, 45.1/29.1 MB |
  | Edge narration RTF | 0.0249; 0.0247 | 0.0241 / 0.0574 / 0.0236 |
  | Kokoro cold file | 25.4 s; 25.1 s (26.1-26.2 s) | 27.5 / 26.3 / 25.7 s |
  | Kokoro warm RTF | 0.0928; 0.0921 (0.0950) | 0.0949 / 0.0946 / 0.0937 |
  | Kokoro worker idle private | 3,488 MB; 3,481 MB | 3,488 / 3,485 / 3,485 MB |

  Launch, idle memory and Kokoro's worker are unchanged. Edge is faster in two rounds; round 2's 0.0574 is a single slow
  response from the online service (same bytes, same text), not the code. Kokoro's warm RTF and cold file sit at P01-B's
  own in-place A/B level, inside this machine's known session drift (Handoff P01-B), and were not A/B'd in place again.
  No regression attributable to P01-C. Representative narration: all 12 Kokoro files and 3 Edge files published through
  the production `kokoro_file_to_mp3` and `convert_single_pdf`.

### 16.6 P01-D: remove Chatterbox Turbo — DONE 2026-12-04 (outcome: 16.7)

On branch `0.9.0`, HOME-PC, Claude Code, after the planning/review agent has reviewed P01-C. Scope as P01-D in section
12 and 7.1/7.3/7.4, with these boundaries learned in P01-C. (Correction made in P01-D: the environment module is
`scripts/shared/chatterbox_env.py`, not `tts/chatterbox_env.py`; item 5's full retained-suite run was replaced by the
owner's P01-D assignment with proportionate verification, the full run being owed at P01-E.)

1. **Delete** `shared/chatterbox_env.py`, `tts/chatterbox_synth.py`, `local_engine_worker.ChatterboxAdapter`, the
   bootstrap Chatterbox suite, its move-out-of-base migration and `_check_chatterbox_engine`, the install-depth rule
   (`long_paths.CHATTERBOX_*`, `chatterbox_env.install_depth_problem`), `model_assets.CHATTERBOX_*`, the `chatterbox`
   setup component, the engine project `tts/engines/chatterbox/` (pyproject and lock, no other project relocked), the six
   Chatterbox reference WAVs and six previews, `golden/speech/chatterbox.json`, the 17 `test_chatterbox_*` modules and
   `chatterbox_wheel.py`, `chatterbox_colon_matrix.py`, and conftest's `chatterbox_in_process_worker`.
2. **Refuse in the same checkpoint**: add the six Chatterbox labels and `(backend, voice_id)` pairs to
   `voice_registry.RETIRED_VOICES`, `chatterbox` to `engine_policy.RETIRED_ENGINE_NAMES` and
   `RETIRED_COMPONENT_ENGINES`. P01-C's refusal tests are table-driven (`test_engine_policy`, `test_voice_labels` §11):
   extend their tables and the exact-table assertion (8 → 14) rather than writing new mechanisms.
3. **Coherence that must move with the deletion** (each would otherwise break packaging or a count): the release
   allowlist and `.gitignore` 12 → 6 WAVs; `clone_references.json` 12 → 6 entries and `VOICE_REFERENCES`; the first-run
   choices to Kokoro and OmniVoice (`bootstrap`, `journeys/setup.py` `CHOICES` **and** its hard-coded selection vector,
   which P01-C's native journey caught); `coverage.json` `surfaces.live` and static entries for Chatterbox controls;
   `journeys/inventory.py` `MACOS_NOT_OFFERED`; the corpus `engines` lists and `MANIFEST.json` (keep
   `g1-verdicts.json` whole, filter by engine as P01-C did); `test_local_synthesis`'s `chatterbox-female-1` assembly test
   re-based on an OmniVoice preset; voice-count pins (`test_tts_jobs`, `test_tts_importing`, the button inventory).
   After P01-D both platforms offer the same 20 voices; leave the now-uniform policy's simplification to P01-E.
4. **Keep:** `setup.lock` in `files/runtime-data/qwen3/` (P01-E), OmniVoice's locks and guard, Kokoro's runtime-use
   lock, the neutral modules of 16.3, `venv_layout`'s earlier-environment paths and the conftest guards on leftover
   owner data (P02).
5. **Verify** as P01-C did, plus the two checks that only native journeys catch: `inventory.live-surfaces` and
   `setup.first-run-choices-and-cancel`. Run the full retained suite (count pins live outside the edited modules).
6. **Not in P01-D:** P01-E's general unknown-identity rule, lease re-homing, policy simplification and `clone_references`
   `TEXT_ELSEWHERE`; the two stale `2aadeaa` tests and the OmniVoice 920x600 message overflow (Handoff Open Issues) unless
   separately authorized.

### 16.7 P01-D outcome (DONE 2026-12-04, HOME-PC, Claude Code)

Code commit `5d2717a` (production, tests, gate data, developer tools, package READMEs) plus a documents commit.
Decisions: 2026-12-04 "v0.9.0 P01-D Chatterbox Turbo removed completely" (every changed wording, old → new).

- **Removed:** the six Chatterbox voices and the `chatterbox` component; `shared/chatterbox_env.py` (16.6 named it
  `tts/`), `tts/chatterbox_synth.py`, `local_engine_worker.ChatterboxAdapter`, the bootstrap's Chatterbox check, self-heal
  and move out of an earlier `.venv`, `long_paths.CHATTERBOX_*`, `model_assets.CHATTERBOX_*`, its health probe and
  acquisition, the engine project `tts/engines/chatterbox/` (no retained project relocked or upgraded), the six reference
  WAVs and six previews, the speech route and mode row, `golden/speech/chatterbox.json`, the
  `--chatterbox-eval`/`--chatterbox-candidates` sample modes, `chatterbox_colon_matrix.py`, the 17 `test_chatterbox_*`
  modules and `chatterbox_wheel.py`. `scripts/`: 44 files, 4 deleted, +304/−5,125 lines; `files/tests`: 96 files,
  +2,657/−10,763.
- **Result:** Windows and macOS both offer exactly 3 engines and 20 voices (Edge 5, Kokoro 9, OmniVoice 6); first-run
  choices Kokoro (checked) and OmniVoice (unchecked) on both; Steffan the default; all six tools; retained voices,
  identities, order, presets and narration unchanged. Clone references, release allowlist and `.gitignore`: 6 (OmniVoice).
- **Refusal (section 7.5), in this checkpoint:** `RETIRED_VOICES` 8 → 14, `chatterbox` in `RETIRED_ENGINE_NAMES`,
  `RETIRED_COMPONENT_ENGINES` and the glossary's `RETIRED_ENGINE_IDS`. P01-C's table-driven tests now cover all 14
  identities (labels and pairs, win32 and darwin): Start, selection, Retry Failed, a frozen run, dispatch, setup
  requests, the acquirer, health, Install & Continue and registry reuse.
- **Platform wording asked of the platform.** Four places chose the Mac's wording by comparing engine lists
  (`optional_setup._mac_roster`, `launcher.tts_description`, `maintenance.catalog_for`,
  `preferences_ui.repair_confirm_text`); with equal lists that would have given Windows the Mac's words. Each now compares
  the platform (mutation-checked). The per-platform machinery itself is untouched and proved on a hypothetical roster
  (`omnivoice_not_on_mac` fixture) until P01-E.
- **Tests.** Shared assertions were re-based on Edge, Kokoro or OmniVoice, never dropped; an independent audit of the 17
  deleted modules found shared invariants held only there, now in `test_voice_roster`, `test_voice_samples`,
  `test_bootstrap_base_setup`, `test_omnivoice_gui` (Start-time availability recheck, unimportable or unreadable engine,
  TXT handed over as it stands, startup import isolation, panel structure guards) and `test_kokoro_timing_wiring`
  (Kokoro's 3,000-character ceiling). `coverage.json`: 270 features (the three Chatterbox features removed);
  `verification.json`: the 60-node `chatterbox-not-offered-on-macos` rule removed, `local-engine-windows-only` 5 → 4.
- **Transitional Chatterbox references kept, each with its removal point:** `legacy_cleanup.ENGINE_KEYS` and conftest's
  `PRODUCTION_WRITE_ROOTS` entry for `Chatterbox-Voice-Uploads` (P02); `quality_corpus.STRUCTURAL_STRESS_CHATTERBOX`
  (keys retained goldens; rename with the goldens if ever wanted); the retired-identity tables and their negative tests
  (permanent); `g1-verdicts.json` history; provenance comments.
- **Verification (Windows, HOME-PC, agent-run, not independent; ACT idle):** Handoff "Verification and Evidence" →
  P01-D. Proportionate, not the full suite (owed at P01-E): collection 15,403 tests, 0 errors; one consolidated focused
  run of the 108 edited modules and gate/source readers, 7,268 passed, 215 skipped, 1 failed (the release untracked-file
  check, PASS on `5d2717a`); nine supporting modules 206 passed; native journeys `inventory.live-surfaces`,
  `setup.first-run-choices-and-cancel`, `launcher.six-tools-at-three-sizes`, `tts.edge-replay-direct-file` PASS; quick
  gate PASS except the carried `doc-links`.
- **Performance (section 13.3), Windows, ACT idle** (P01-B's bench, label `p01d-wt`, 3 rounds, commit headroom 15.2-15.4
  GB; `files/dev-work/v0.9.0-baseline/p01b/p01d-wt/`, ignored):

  | Measure | P01-C (3 rounds) | P01-D (3 rounds) |
  |---|---|---|
  | Warm launch to window | 1.103 / 1.099 / 1.097 s | 1.107 / 1.106 / 1.070 s |
  | GUI idle working set / private | 45.0/28.8, 44.7/28.6, 45.1/29.1 MB | 46.9/28.9, 47.0/29.0, 47.2/29.4 MB |
  | Edge narration RTF | 0.0241 / 0.0574 / 0.0236 | 0.0279 / 0.1137 / 0.0239 |
  | Kokoro cold file | 27.5 / 26.3 / 25.7 s | 24.2 / 23.5 / 24.1 s |
  | Kokoro warm RTF | 0.0949 / 0.0946 / 0.0937 | 0.0845 / 0.0827 / 0.0825 |
  | Kokoro worker idle private | 3,488 / 3,485 / 3,485 MB | 3,487 / 3,486 / 3,486 MB |

  Launch, private memory and Kokoro's worker are unchanged; the GUI's working set is about 2 MB higher with the same
  private bytes (page-cache residency, within this machine's session drift; not A/B'd). Kokoro is faster, inside the
  known 10-15 % session drift (Kokoro's path is byte-identical apart from the removed adapter). Edge round 2 is a single
  slow response from the online service (same bytes). No regression attributable to P01-D. Representative narration:
  12 Kokoro files and 3 Edge files published through the production `kokoro_file_to_mp3` and `convert_single_pdf`.

### 16.8 P01-E: simplify what remains — DONE 2026-12-04 (outcome: 16.9)

On branch `0.9.0`, HOME-PC, Claude Code, after the planning/review agent has reviewed P01-D. Scope as P01-E in section 12,
updated by P01-C and P01-D (the clone-reference list and the release allowlist are already 6; the retired identities are
already refused):

1. **Uniform engine policy.** Both platforms offer the same engines, so retire the per-platform rosters in
   `engine_policy` (`MACOS_ENGINES` versus `ENGINES`, `is_offered`/`component_offered` platform branches,
   `not_offered_message`'s "not available on this platform" path), the restored-selection substitution to the default
   for an unoffered engine, the sample helper's NOT OFFERED path (`_refused`), and the wording branches P01-D re-pointed at
   the platform (`optional_setup._mac_roster`, `launcher.tts_description`, `maintenance.catalog_for`,
   `preferences_ui.repair_confirm_text`) where the two texts can become one without a GUI change. The test fixture
   `omnivoice_not_on_mac` and the tests that use it go with that machinery. Platform differences that are real (OmniVoice
   needs an NVIDIA GPU on Windows; Apple Silicon on a Mac; Job Object versus process group) stay.
2. **Section 7.5's general rule:** any unregistered identity (not only the 14 retired ones) is refused at Start and every
   entry point, and the now-unreachable substitution branch is removed. Include `voice_install.models_status`, which
   answers `(True, "")` for any backend other than Kokoro (harmless today: dispatch, policy and `component_for` refuse
   first).
3. **Re-home the setup lock** from `files/runtime-data/qwen3/setup.lock` to `files/runtime-data/locks/` for every holder
   (`runtime_support`, `setup_support.InstallLock`, `engine_lease.EnvironmentLease`), with the owner's existing lock file
   left where it is (never deleted or relabelled).
4. **Dead branches:** `local_engine_host` (`WORKER_EVERYWHERE` is Kokoro alone; the per-engine host branches) and the
   maintenance/cleanup/preferences wording. (`clone_references`' `TEXT_ELSEWHERE`, named in 16.6, no longer exists: every
   entry carries its own transcript since P01-C.)
5. **Repository text:** `.gitignore`/`.gitattributes` entries that only served the removed engines (keep the leftover-
   folder ignores while P02 keeps owner-data guards), the Feature Map and detailed maps' remaining stale statements, the
   README body (still v0.8.2 by design until release; its Chatterbox and Qwen3 rows and path-length column).
6. **Owed verification:** the full retained suite once (P01-D ran proportionate checks only); decide the two stale
   `2aadeaa` tests and the `tts.kokoro-local` Low-integrity lock finding (Handoff Open Issues) before the P01 closeout
   gate run.
7. **Not in P01-E:** P02's migration/owner-data retirement (`legacy_cleanup` keys, conftest guards), GUI redesign (the
   OmniVoice 920x600 message overflow stays with P06), dependency upgrades or relocks.

### 16.9 P01-E outcome (DONE 2026-12-04, HOME-PC, Claude Code)

Code commits `83b0df2` (production, tests, gate data, developer tools; 46 files, +860/−884; `scripts/` 19 files,
+287/−364) and `49ee829` (one test and the gate's coverage map, found by the full gate run), plus a documents commit.
Decisions: 2026-12-04 "v0.9.0 P01-E retained-engine consolidation" (every changed wording, old → new).

- **Result:** Windows and macOS offer exactly 3 engines and 20 voices (Edge 5, Kokoro 9, OmniVoice 6) from one roster;
  Steffan the default for a new session; first-run choices Kokoro (checked) and OmniVoice (unchecked); all six tools,
  GUI, voice identities, labels, order, presets, narration, references and transcripts unchanged.
- **1. One engine policy.** `engine_policy` keeps the registry's roster only: `MACOS_ENGINES`, `offered_engines`,
  `platform_name`, every `platform=` argument, the registry's per-engine `platforms` and `Tables.macos_engines` are gone
  (`registry.PLATFORMS` names the two supported platforms). Removed with them: the panel's default-voice substitution,
  Start's unreachable engine check, the setup plan's `_not_offered` state and component filter, the sample helper's
  `_refused`/NOT OFFERED path, `offered_voices`/`offered_labels`, and the `omnivoice_not_on_mac` and
  `windows_engine_policy` fixtures. Platform wording that was one text twice is one text (launcher line, setup note); the
  maintenance and repair texts became the one true on both platforms (Decisions lists the three visible changes).
  Kept: OmniVoice's NVIDIA/Apple Silicon checks and wording (asked of `current_platform()`), Job Objects versus process
  groups, each engine's environment, install, repair and states.
- **2. Section 7.5 made general.** `voice_registry.voice_refusal`/`require_voice`/`UnregisteredVoice` on the existing
  identity authority (no second registry) distinguish a registered voice, a retired voice, an unknown voice id of a
  registered engine and an unknown engine; `engine_policy.component_refusal_message` and a strict
  `require_component_offered` distinguish a registered component, a retired or unknown one and an engine that is not a
  component (Edge). Applied at Retry Failed and the worker's `execute` (both asked only the engine), model status (no
  longer `(True, "")` for every non-Kokoro backend), Install & Continue, the sample dispatch, `canonical_selection`, the
  acquirer and `batch_convert` (a label no longer lets any speaker through). Table-driven tests on win32 and darwin
  inputs prove that no reservation, install, download, synthesis or selection change happens; six mutants (Retry and
  the worker asking only the engine, model status answering `(True, "")`, the component fallback, the install locks on
  the old folder, a label letting any speaker through) each fail a test, with passing controls.
- **3. The setup lock** is `files/runtime-data/locks/setup.lock` for every holder at once (`engine_lease.setup_lock_dir`
  the one definition; `runtime_support.setup_lock_path` derives from it): no fallback, no migration; contention across
  processes (install against lease, both ways), path agreement, unsafe-link refusal and partial cleanup tested. The
  owner's `files/runtime-data/qwen3/` lock files are untouched (dated 2026-11-18); `files/runtime-data/locks/` does not
  exist in the owner's checkout yet (created on first use).
- **4./5. Dead branches and repository text.** `local_engine_host.isolation_enabled`/`WORKER_EVERYWHERE` (no caller)
  removed; `.gitignore`'s remaining Qwen3/Chatterbox entries are all owner-data protection (kept for P02);
  `.gitattributes` needed no change; Feature Map, both detailed maps, Briefing and the README notice updated.
- **6. Findings.** The two stale `2aadeaa` tests expect the released empty-folder release (v0.8.2 closeout C) and keep
  their other assertions; the base `uv.lock` test reads the committed blob (LF) and compares the working copy apart from
  line endings (nothing relocked); `tts.kokoro-local` stays a recorded FAIL (Low integrity cannot check the owner's
  Medium-labelled Kokoro `engine.lock`; the app refuses, nothing changed) with a separate normal-integrity Kokoro check
  through the real launcher and panel PASS; concurrency: every heavyweight run was serial; layout: the current OmniVoice
  states, including the longest (243 characters), fit at 920x600 (three states added to the layout test); only the two
  historical-migration messages overflow (P02/P06); doc-links: the committed trees are checked separately, the owner's
  unstaged deletions left as they are.
- **Acceptance (Windows, HOME-PC, agent-run, not independent).** Full gate on `83b0df2` (`2026-12-04_114332_full_2849`):
  FAIL — 4 pytest failures (`test_sentence_data`: a worker test without a voice id) and 52 dead coverage ids
  (parametrized tests named bare; 29 of them from earlier phases); both fixed in `49ee829`. Full gate on `49ee829`
  (`2026-12-04_130937_full_6a8e`): pytest **PASS** 14,895 passed, 626 skipped, 0 failed (15,521 collected, all 312
  modules); coverage-inventory **PASS**; coverage **PASS** 267 of 267; deps, docs, docnames, config, cleanup, tree,
  self-tests **PASS**; acceptance 55 PASS, 1 FAIL (`tts.kokoro-local`, above); skips FAIL (two environmental:
  `num2words` not installed; the sealed `e12e` run no longer in outputs); visual baselines and the qualifications
  `m4b-scaling` and `edge-low-memory` **NOT RUN** (no M4B or Edge code changed). OmniVoice synthesis **NOT RUN**. Native
  macOS acceptance **NOT RUN** (darwin inputs are tests on Windows only).
- **Performance (section 13.3), Windows, ACT idle** (P01-B's bench, label `p01e-49ee829`, 3 rounds; the production code
  is `83b0df2`'s; `files/dev-work/v0.9.0-baseline/p01b/p01e-49ee829/`, ignored). Median (worst):

  | Measure | P01 baseline `pre-dc774c9` | P01-D `p01d-wt` | P01-E `p01e-49ee829` |
  |---|---|---|---|
  | Warm launch to window | 1.127 (4.332) s | 1.106 (1.107) s | 1.120 (1.145) s |
  | GUI idle working set / private | 47.0 / 28.8 MB | 47.0 / 29.0 MB | 46.9 / 28.8 MB |
  | Edge narration RTF | 0.0262 (0.1963) | 0.0279 (0.1137) | 0.0263 (0.1468) |
  | Kokoro cold file | 23.7 (28.3) s | 24.1 (24.2) s | 23.7 (23.7) s |
  | Kokoro warm RTF | 0.0847 | 0.0827 | 0.0830 |
  | Kokoro worker idle private | 3,486 MB | 3,486 MB | 3,486 MB |
  | MP3 13 books / 3,282 tracks: press, largest Tk gap | 1.46 (2.09) ms, 43.2 ms | — | 1.41 (1.76) ms, 35.3 ms |

  Every measure is within the machine's session drift of the baseline; the MP3 absolute requirements (press < 0.5 s, no
  Tk gap of 1 s or more) hold with a wide margin, and every preparation probe (editor, maker, folder imports) matches or
  beats P01-A's. Edge's worst round is one slow response from the online service (same bytes). No regression.

### 16.10 P02-A: retire cross-version migration — DONE 2026-12-04 (outcome: 16.11)

STOP for the planning/review agent's review of P01-E and of P01 as a whole. Then, on branch `0.9.0`, P02-A as section 12:
retire cross-version migration (section 8.2 left column) and the `scripts/Universal` notice. **D-90-2** (remove
Preferences & Data's "Remove Earlier-Version Files…" with migration) is the owner's decision P02-A needs first; D-90-1,
D-90-3 to D-90-5 stay as listed in section 15. Carry into P02: `legacy_cleanup.ENGINE_KEYS`, conftest's write guards on
leftover owner data, `.gitignore`'s protective Qwen3/Chatterbox entries and the two historical-migration messages that
overflow at 920x600 (with P06). Owed outside P01: native macOS acceptance of P01-C to P01-E, OmniVoice synthesis, the
`tts.kokoro-local` journey at a containment that can check the owner's lock, the two environmental skips.

### 16.11 P02-A outcome (DONE 2026-12-04, HOME-PC, Claude Code)

P01-E and P01 were reviewed by the planning/review agent: **QUALIFIED PASS** (the P01 full gate stays a recorded FAIL:
`tts.kokoro-local` and two environmental skips; the qualifications in 16.10 carry forward). Owner decision **D-90-2
approved 2026-12-04, Option A**: Remove Earlier-Version Files… and its exclusive implementation removed; existing local
files untouched. Code commit `932bb28`, plus a documents commit. Decisions: 2026-12-04 "v0.9.0 P02-A cross-version
migration retired".

- **Retired (section 8.2 left column).** Historical interpreter discovery (`app_python.LEGACY_PARTS`/`legacy`/
  `legacy_home`/`own_homes`/`app_env_base`, `bootstrap.LEGACY_APP_PYTHON`, both `APP_PYTHON_PARTS`, `cleanup_state`'s
  legacy branch). pip-era recognition (`assess_venv_health`'s "legacy-environment", the Mac `venv_creation_cut_short`
  rule, `in_place_sync_problem`'s legacy wording; the requirements-state stamp had no reader left). The moves out of an
  earlier base (`migrate_kokoro_out_of_base`, `_move_engines_out_of_base`, `kokoro_env.base_carries_kokoro`, the launch
  path's Kokoro move). Historical engine layouts (`venv_layout`'s Qwen3 and OmniVoice nested/sibling constants and
  `omnivoice_layouts`, `registry`'s `nested_environment`/`sibling_environment`/`legacy_environments`, OmniVoice's nested
  and sibling receipts, assessment, messages and notes, `omnivoice_setup.retire_nested`/`retire_legacy`/`discard_wheels`,
  the setup plan's move/kept notes, `bootstrap._carry_held_environments`). `shared/legacy_cleanup.py` and the
  Preferences control (D-90-2). The `scripts/Universal` notice (`_scan_stale_layout`, `stale_layout_*`,
  `ACT_STARTUP_NOTICE`, `LauncherApp.present_startup_notice`); no directory deleted.
- **Kept (section 8.2 right column).** Managed Python and `owner_of_home` (managed homes only, another copy's included),
  `venv_integrity.foreign_base_python`; targeted in-place repair and `VenvReplacement` (`.venv.replaced`/`.venv.discarded`);
  `uv_runner.built_by_uv`; the setup lock `files/runtime-data/locks/setup.lock`, the runtime locks, OmniVoice's
  inference/engine locks and GPU guard; Clear Downloaded Data; `.gitignore`'s protective entries and conftest's write
  guards; `omnivoice_runtime.venv_dir()` returns the canonical path only. **Deviation from the 8.2 table:**
  `engine_env.retire` is kept, because the current Kokoro and OmniVoice builds use it to set aside a foreign or broken
  environment found at the engine's own current place (`foreign-<key>-*`, never a deletion); whether that becomes a
  refusal is P02-C's foreign-folder decision.
- **Fail closed, never migrate.** `bootstrap.environment_unowned` (a readable `pyvenv.cfg` without uv's line; a missing
  one is not evidence) gives `unowned-environment`; `bootstrap.replacement_refusal` refuses replacing a `.venv` that is
  unowned or holds anything under `engines/` (`venv_layout.holds_environments`: any entry, a file, a link, an unreadable
  folder), asked before anything is renamed by the repair (after the targeted in-place repair) and by first-run setup;
  the message is `REPLACE_REFUSED` + the reason + `FRESH_INSTALL_ADVICE`. `_restore_venv` and `_discard_venv_aside` never
  delete an environment holding anything under `engines/`; recovery restores a lone aside whole and leaves both folders
  untouched (and unreported) when either holds such data. OmniVoice runs only from `.venv-engines/omnivoice`; its proof's
  other environments are `.venv` and every other registered engine's.
- **Consequences.** An earlier version's folder is no longer upgraded in place (fresh install). Preferences & Data has
  two Downloaded-data controls (137 classified buttons). On a copy whose only OmniVoice engine is an earlier one the six
  voices are unavailable until OmniVoice is installed. On HOME-PC: `.venv` (uv-built, holding `engines/omnivoice` and
  `engines/qwen3`) launches, but a rebuild of it is refused; OmniVoice assesses as not installed (its only engine is the
  nested one); nothing of the owner's was changed.
- **Tests and coverage.** Removed with their subject: `test_legacy_cleanup.py` (the whole module), section 7 of
  `test_omnivoice_layout.py` and every test that proved a migration (interpreter recognition, pip-era rebuild, Kokoro
  move, engines carried, nested/sibling adoption and retirement, the leftover-folder notice, the Preferences control).
  Re-based on the current version, never dropped: the layout, recovery, setup, launcher, self-heal, integrity, uv
  provisioning, button-role and Preferences tests now prove that an earlier version's interpreter, engines and receipts
  are never used, read, rewritten, moved or deleted (byte-identical after an install, a failed or cancelled install and
  a repair, at both earlier places), that a repair, first-run setup and a rollback refuse a `.venv` holding anything
  under `engines/` (each engine, an unknown folder, a stray file, a junction, an `engines` that is a file) or one uv did
  not build, that an interrupted repair holding such folders is left exactly as it is (aside, candidate, both; proved or
  not), and that a junction under `engines/` is never followed. `coverage.json`: `ACT.SETUP.EARLIER-VERSION-CLEANUP`, its
  two surfaces and its macOS entry removed; nine features' contracts, symbols and tests updated with exact collected
  parametrized ids (269 features, `inventory.py check` 0 problems). `verification.json`: two darwin rules re-pointed at
  renamed and new Windows-only tests (`windows-filesystem-mechanics` 42 → 46). Collection 15,487 tests (P01-E 15,521).
  A mutant making `bootstrap.replacement_refusal` allow everything failed 10 of its 38 tests (no-change control passed).
  Full gate on `932bb28` (`2026-12-04_180441_full_86f5`): pytest **PASS** 14,862 passed, 625 skipped, 0 failed; coverage
  266 of 266; FAIL only on P01's recorded `tts.kokoro-local` and the two environmental skips; visual baselines and the
  qualifications `m4b-scaling` and `edge-low-memory` **NOT RUN**. Pre-existing, not changed: two dead darwin ids in
  `windows-filesystem-mechanics` (`test_cleanup_engine_lease`'s "the lock folder is a junction…" pair, renamed in P01-E).
- **Acceptance (Windows, HOME-PC, agent-run, not independent).** Real launcher, offline, the existing environments, nothing
  installed or downloaded: warm launch through the `.bat`'s fast path (3 rounds, below) and a Kokoro narration through
  the TTS panel's own Add Files, voice list and Start: **PASS** (20 voices listed; SUCCEEDED in 6.1 s; one MP3 5.29 s,
  24 kHz mono, 160 kbit/s; exit 0; source unchanged; no worker left). Gate journeys: 55 of 56 PASS, including all six
  tools, Preferences' Clear Downloaded Data, first-run choices (Kokoro checked, OmniVoice unchecked) and the live
  surface inventory (Preferences has no Earlier-Version button). Retained: 3 engines, 20 voices (Edge 5, Kokoro 9,
  OmniVoice 6), Steffan default, the 14 retired identities and every unregistered identity refused, strict components,
  the six OmniVoice references and transcripts unchanged (no reference file touched), `uv lock --check` for the 3
  projects and release packaging PASS. **OmniVoice:** not exercised -- on HOME-PC its only engine is the nested
  `.venv/engines/omnivoice`, which this version never uses (**expected retirement**, not a defect); synthesis **NOT RUN**
  (no installation authorized; the Smart App Control limitation stays as recorded). Darwin-parametrized tests ran on
  Windows only: **not** native macOS acceptance (NOT RUN).
- **Performance (section 13.3).** Windows, ACT idle (P01-B's bench, label `p02a-932bb28`, 3 rounds on the
  committed code; `files/dev-work/v0.9.0-baseline/p01b/p02a-932bb28/`, ignored; CPU 2-13 % before each round). Median
  (worst):

  | Measure | P01-E `p01e-49ee829` | P02-A `p02a-932bb28` |
  |---|---|---|
  | Warm launch to window (the `.bat`'s fast path) | 1.120 (1.145) s | 1.112 (1.115) s |
  | `--venv-check` | 0.315 s | 0.306 s |
  | GUI idle working set / private | 46.9 / 28.8 MB | 46.8 / 28.8 MB |
  | Edge narration RTF | 0.0263 (0.1468) | 0.0250 (0.0299) |
  | Kokoro cold file | 23.7 (23.7) s | 24.2 (26.3) s |
  | Kokoro warm RTF | 0.0830 | 0.0857 |
  | Kokoro worker idle private | 3,486 MB | 3,486 MB |
  | MP3 13 books / 3,282 tracks: press, largest Tk gap | 1.41 (1.76) ms, 35.3 ms | 1.32 (2.01) ms, 37.2 ms |

  The start-up path P02-A changed (`--venv-check`, the launch) is as fast or faster; Kokoro's cold and warm figures
  are within the machine's session drift (P01-B measured 25.4 s and 0.0928 on byte-identical code) and nothing on
  Kokoro's synthesis path changed. The preparation probes (`run_prep_probe.py`, 3 runs, 20 passed each) were run once
  more than the assignment asked (the MP3/M4B/Cover/TTS preparation code is unchanged): every press stays at 1-27 ms
  and every Tk gap under 0.1 s, as in P01-E. No regression, nothing attributable.

### 16.12 P02-B: retire mandatory offline-first gating — DONE 2026-12-04 (outcome: 16.13)

STOP for the planning/review agent's review of P02-A. Then, on branch `0.9.0`, P02-B as section 12: retire mandatory
offline-first gating (section 8.2: offline sync before consent, `OFFLINE_MISSING_MARKERS` as a gate, kept-wheel-only
paths, "repair needs the cache"); downloads only with consent; the package cache kept as an efficiency; a healthy install
still launches offline. P02-C (current-version setup and targeted repair, including the foreign-folder policy at an
engine's own path and whether `engine_env.retire` stays) and P02-D (obsolete tests and requirements; D-90-5, the
`AGENTS.md` §10 wording) follow. D-90-1, D-90-3 and D-90-4 stay as listed in section 15. Owed outside P02-A: native macOS
acceptance (P01-C to P02-A; darwin-parametrized tests ran only on Windows), OmniVoice synthesis, the `tts.kokoro-local`
journey at a containment that can check the owner's lock, the two environmental skips.

### 16.13 P02-B outcome (DONE 2026-12-04, HOME-PC, Claude Code)

P02-A was reviewed by the planning/review agent: **QUALIFIED PASS** (its full gate stays a recorded FAIL), with one
source-level unknown-folder safety finding, closed here first. Code commit `6d5b110`, plus a documents commit. Decisions:
2026-12-04 "v0.9.0 P02-B mandatory offline-first installation gating retired".

- **Safety finding (reproduced, then fixed narrowly).** `environment_unowned()` treated a `.venv` with no readable
  `pyvenv.cfg` as "no evidence either way", so a repair or first-run setup could set an arbitrary folder aside and delete
  it after a successful rebuild; the health check ran its `python.exe` first; recovery's restore and discard and the
  `.venv.discarded` cleanup had the same gap. Reproduced on `a226625` with synthetic folders and a sentinel (all five
  paths deleted it). Now ownership is positive evidence only (`bootstrap.ownership_problem`: uv's line in a readable
  `pyvenv.cfg` of a folder that is no link, or an empty folder), judged before any interpreter runs; such a folder is
  refused with `UNPROVEN_ENVIRONMENT_DETAIL` (delete it yourself if it holds nothing you need); recovery keeps it; an
  in-transaction rollback still removes the candidate it made (`candidate_is_ours`); every deletion removes `pyvenv.cfg`
  last (`_delete_environment`). Historical `engines/` protection, current recovery, leases and link safeguards unchanged.
  Residual for P02-C: the launchers start bootstrap on `.venv`'s own interpreter before that check (the launch itself).
- **Retired (section 8.2: offline sync before consent, the markers as a gate, "repair needs the cache").** The offline
  trial in `bootstrap.sync_base_packages` and `engine_env.sync_from_cache`; `uv_runner.OFFLINE_MISSING_MARKERS`,
  `engine_env.offline_miss`, `bootstrap._OFFLINE_MISSING_MARKERS`, `engine_env.Result.needs_download`, the `ask_download`
  callable (now `downloads: bool`); wording promising offline repairs. **Kept-wheel-only path:** none required code -- the
  Kokoro build reuses the verified kept wheel and the voice setup's spaCy unit already acquires it with consent when
  missing or damaged; only the wording that made it sound required changed.
- **Base install and repair.** Ask first (`_ask_download_consent`; first-run setup's Begin is the consent); `repair_venv`
  asks before any package is touched or anything set aside (`REPAIR_DOWNLOAD_WHY`), a No changes nothing
  (`DOWNLOAD_DECLINED`), a refused replacement asks nothing; then one `uv sync --locked` reuses the repair cache and
  downloads only the rest; a failed sync is reported, never retried online; damaged cached files are cleaned only after
  consent. A healthy environment never syncs at launch.
- **Kokoro.** Install & Continue: one online locked sync through the shared cache under the plan's consent (validation,
  claim, replay protection, component scope, estimates, disk checks, cancellation, runtime lock, proof and receipt order
  unchanged). Launch self-heal: offline only, never downloads; failure points to Install & Continue.
- **Unchanged on purpose.** OmniVoice (no package cache by policy; consented, verified, resumable acquisition) and stage 0
  (verified archive mirror; CPython 3.12.15, uv 0.13.10); the spaCy offline/no-index/no-deps/hash install of a verified
  local file; `uv venv` offline; `uv cache prune`; every offline runtime proof and worker; Clear Downloaded Data.
- **Tests.** Retired: the offline-trial tests (the base "cache lacks a file asks" pair, Kokoro's "cache miss" test,
  `offline_miss`). Rewritten: consented sync once online, a No runs nothing, failures never retried, damaged files
  refreshed only with consent, launch builds offline, a repair asks before anything changes (in place and rebuild). Added:
  the unknown-folder regressions with sentinels (repair, first-run setup, recovery restore/discard, leftover, junction,
  empty folder, cfg-last deletion, in-transaction rollback); `conftest._no_real_download_question`. Coverage by exact
  collected ids; one darwin skip-rule id added (`windows-filesystem-mechanics`, 47).
- **Verification (bounded; no full gate, as assigned).** Collection 15,516, every coverage id collected. Final focused
  pytest on `6d5b110`: 3,520 tests over 66 modules, 3,280 passed, 240 skipped, 0 failed. The gate's focused mode on the
  four affected features: PASS (`2026-12-04_201511_focused_4456`). Mutants: 4 of 4 caught, control passed. Real healthy
  launch under an audit hook with dead proxies: 0 network attempts, no uv started. Real Kokoro narration through the TTS
  panel, offline: PASS (20 voices, SUCCEEDED, one MP3, 0 network attempts). Native journeys NOT RUN (full gate only);
  OmniVoice synthesis NOT RUN; native macOS NOT RUN. Darwin-parametrized tests ran on Windows only.
- **Performance (section 13.3).** Windows, ACT idle, P01-B's `launch_round` alone (only the start-up path changed), label
  `p02b-6d5b110`, 3 rounds on the committed code (`files/dev-work/v0.9.0-baseline/p01b/p02b-6d5b110/`, ignored; CPU 2-8 %
  before each round). Median (worst):

  | Measure | P02-A `p02a-932bb28` | P02-B `p02b-6d5b110` |
  |---|---|---|
  | Warm launch to window (the `.bat`'s fast path) | 1.112 (1.115) s | 1.073 (1.107) s |
  | `--venv-check` | 0.306 s | 0.308 (0.319) s |
  | GUI idle working set / private | 46.8 / 28.8 MB | 44.7 / 28.8 MB |

  The healthy start-up path gained one file read (the ownership check) and starts no new process; no package-manager
  work or network access at launch. Narration, media and the MP3/M4B benchmarks were not repeated (nothing on those paths
  changed). No regression.

### 16.14 Next action — P02-C: simplify current-version setup and targeted repair (PAUSED 2026-12-04, see 16.15)

**Paused by owner assignment (2026-12-04):** P02-B's review held final acceptance on residual ownership gaps, and an MP3
timing report came in. Two corrective checkpoints come first, each committed on its own: FIX-MP3-01 (16.15) and P02-B-R1
(16.16). Then STOP for the planning/review agent's review; P02-C starts only after that review accepts them.

STOP for the planning/review agent's review of P02-B. Then, on branch `0.9.0`, P02-C as section 12: base repair, Kokoro
repair, OmniVoice repair and interrupted-repair recovery simplified; the foreign/unknown-folder policy at an engine's own
path (set aside vs. refuse; whether `engine_env.retire` stays; never delete unknown data); the launchers' start of
bootstrap on `.venv`'s own interpreter before its ownership check; `_restore_venv`'s transient-`WinError` retry; the
rollback message that says only "see the log"; a `.venv.replaced` holding engines kept indefinitely. P02-D (obsolete
tests and requirements; the two stale darwin skip-rule ids; D-90-5) follows. D-90-1, D-90-3 and D-90-4 stay as listed in
section 15. Owed outside P02-B: native macOS acceptance (P01-C to P02-B), OmniVoice synthesis, the native journeys and
the `tts.kokoro-local` journey at a containment that can check the owner's lock, the two environmental skips.

### 16.15 FIX-MP3-01 outcome — MP3 timing investigation (DONE 2026-12-04, HOME-PC, Claude Code)

Owner report (released v0.8.2): individual chapters seemed to play past iTunes' clock; in Windows Media Player the
50-chapter combined MP3 showed Chapter 1 ending at 16:42, not the sheet's 15:59.020. Decisions: 2026-12-04 "v0.9.0
FIX-MP3-01 MP3 timing". Raw evidence (per file, per boundary) stays in `files/dev-work/fix-mp3-01/` (ignored).

- **Inventory (read-only, pinned FFmpeg 9.0.1).** 200 individual MP3s, 4 combined MP3s, 4 TXT sheets; all 204 MP3s
  fully decoded and structure-scanned (one mmap pass each: SHA-256, ID3, Info/Xing/LAME, physical frame count). All:
  MPEG-1 Layer III 44.1 kHz joint stereo VBR, `Lavc63.1.` LAME tag (delay 576), Xing frames and bytes equal to the
  physical count, no TLEN, no anomalies or trailing bytes; decoded samples equal frames x 1152 - delay - padding. The
  individual files carry exactly the Write ID3 whitelist (made 2026-11-21); the Books are FAST outputs of run
  `mp3-run-002434` (2026-12-02; per-Book "trying FAST" events and no Safe fallback in the session log; mtimes match).
  Signed Time 0 (every sheet length equals its source's decoded length). Original TTS files and settings: not recoverable.
- **Per Book** (boundaries: start, middle and end of every chapter, 150 per Book, found by normalised cross-correlation
  in one sequential decode; seek: FFmpeg default vs. Xing table at 60 s, 10 %, 50 %, 90 %):

  | Book | Source sum (decoded) | TXT total | Reported (ffprobe) | Decoded total | Boundaries | Largest boundary error | Xing-table seek error | Notes |
  |---|---|---|---|---|---|---|---|---|
  | 1-50 | 42,181.410499 s | 11:43:01.410 | 42,181.410499 s | 42,181.410499 s | 50 (150 points) | 0 samples | -150 to 0 s | TOC step 164.8 s |
  | 51-100 | 41,782.521111 s | 11:36:22.521 | same | 41,782.521111 s | 50 (150) | 0 samples | -44 to +72 s | TOC step 163.2 s |
  | 101-150 | 47,321.480091 s | 13:08:41.480 | same | 47,321.480091 s | 50 (150) | 0 samples | -10 to +69 s | TOC step 184.8 s |
  | 151-200 | 48,643.161111 s | 13:30:43.161 | same | 48,643.161882 s | 50 (150) | 0 samples | -111 to +130 s | +34 samples of silence at the end |

  Pattern: no drift of any kind (constant, proportional, cumulative or local); every TXT start within its 0.5 ms
  rounding of the real boundary; FFmpeg's default seek exact at every probe; the Xing table's error depends on position.
- **Chapter 1/2 (Book 1, sequential decode from 0, no input seek):** Chapter 2 begins at decoded sample 42,292,782 =
  959.020000 s (NCC 0.9997, runner-up 0.10), exactly the sheet's 15:59.020; Chapter 1 shows no drift at 0, 4, 8, 12 min
  and its end. At that boundary a byte-proportional clock would read 16:03.7 and an inverse-TOC clock 17:02.7, so
  uninterrupted playback does not explain 16:42; a seek through the Xing table does (aimed at about 15:27, it resumes at
  about 14:44 of audio, and the clock then reads 16:42 when Chapter 2 starts). Inference: Windows Media Player and iTunes
  were not run (owner software and libraries untouched); the iTunes individual-file symptom is not explained by the
  files (their headers, frames and decoded lengths all agree) and is not reproduced.
- **Root cause.** No ACT defect in TTS output, Combine, metadata or the sheets for the reported symptoms. Confirmed,
  separate validation weaknesses, corrected: the per-track 2 % and combined 2 % + 50 ms-per-track allowances; Combine
  never compared a prepared constituent with its source plus Time; nothing checked a published Info/Xing length against
  the audio; `seconds_to_hms` could write `MM:60.000`. Allowances are now one MPEG frame of the file (plus one sample and
  1 us per constituent for a Book) -- every legitimate difference measured is smaller (529-sample decoder delay of a
  headerless source's stream copy, a trim ending inside a frame, one sample of resampling); FAST and Safe joins are
  sample-exact for eleven source shapes. Not changed: encoding, CBR, TLEN, seek tables, chapter frames, the M4B
  Converter's own 3 % drift guard (a different guard; noted for review).
- **Verification.** New tests in `test_mp3_duration_authority.py` (30 collected ids): marker-located boundaries for
  FAST and Safe at Time 0/+0.25/-0.2, a 64-minute Book (starts past the hour), codec quanta that must still publish,
  the one-frame allowance both ways, a 1.5 % loss, lost constituent audio, audio inserted at a join, misstated headers
  (track and Book), and the minute/hour carry. Red on the unchanged code (9), green after; 5 mutants all caught, control
  passed. Formatting: 7.7 million values identical to the old function except 36 carries. Focused direct pytest (all 20
  `test_mp3_*` modules, FFmpeg cancel, publication cancel, tool output, source boundary, Plan 3/6 boundaries,
  cross-tool, coverage, close, cancel semantics, real-media acceptance): 1,395 tests, 1,372 passed, 23 skipped (macOS-only
  and symlink-privilege skips), 0 failed. `inventory.py check` 0 problems. Gate on the code commit `48612d5`: focused
  (`ACT.MP3.COMBINE`, `-WRITE-ID3`, `-UNREADABLE`, `-TIME-DELTA`) PASS, 283 passed, 0 skips
  (`2026-12-04_214729_focused_c77f`; journeys `mp3.write-id3-then-combine` and `mp3.unreadable-track` NOT RUN, full run
  only); quick FAIL on `doc-links` only -- every broken link targets one of the two plan files the owner deleted locally
  (`ACT-v0.8.2-Phase9A-Review.md`, `ACT-v0.8.2-Application-Closeout.md`; the recorded owner-local obligation), all other
  quick checks PASS (`2026-12-04_214651_quick_bcec`).
- **Real data.** Released vs corrected code on owner chapters 1-3 (engine A/B, two interleaved rounds): identical PCM and
  sheets, every one of 223,636,392 samples equal to the owner's own Book 1 prefix, 13.9 s vs 13.8 s (no regression;
  memory not measured -- the change adds one read of a frame header). The real MP3 Tool panel with real worker threads
  (owner chapters imported read-only through Add Files): FAST +0.5 s with Book artwork, -0.25 s across the 50/51 seam,
  a damaged Book that published nothing until Retry Failed, Safe, and Cancel during the FAST encode (idle in 0.02 s,
  nothing published, staging gone); every published boundary 0 samples from its sheet, headers coherent. All 208 owner
  files byte-identical (SHA-256, size, mtime) at the end. Not run: TTS engines (not on this path), OmniVoice, native
  macOS, Windows Media Player, iTunes, the full gate.
- **Owner.** Nothing needs regenerating or rebuilding. Optional 2-minute test: play combined Book 1 from 00:00 at 1x with
  crossfade off and no seeking; Chapter 2 should begin at 15:59. Then seek to about 15:27 and note whether the clock
  runs ahead of the audio.

### 16.16 P02-B-R1, then STOP — P02-B-R1 DONE 2026-12-04 (outcome: 16.17)

P02-B-R1 (bounded installation ownership safety correction: uv provenance is not ACT ownership; restore-side ownership
of an aside; the launchers' execution of `.venv`'s interpreter before ownership is shown), committed separately. Then
STOP for the planning/review agent's review of FIX-MP3-01, P02-B and P02-B-R1. P02-C, P02-D and P03 do not start until
that review accepts them.

### 16.17 P02-B-R1 outcome — installation ownership safety correction (DONE 2026-12-04, HOME-PC, Claude Code)

P02-B's review held final acceptance on residual ownership gaps (A-D below). Code commit `f21209c` (production, Windows
launcher, tests, gate data, setup feature map), plus a documents commit. Decisions: 2026-12-04 "v0.9.0 P02-B-R1
installation ownership".

- **A. uv provenance is not ACT ownership -- fixed.** `bootstrap.ownership_problem` accepted any `pyvenv.cfg` with a
  `uv =` line (another program's uv environment, another copy's, a hand-edited one). Owned now means: a folder and
  `pyvenv.cfg` that are no links, exactly one `uv` line with this copy's pinned uv (`uv_runner.UV_VERSION`, 0.13.10) and
  exactly one `home` naming this copy's exact managed CPython 3.12.15 (`uv_runner.home_problem`); an empty folder still
  counts (nothing to lose). Anything else uv built is refused with `FOREIGN_ENVIRONMENT_DETAIL` (never run, synced, set
  aside or deleted; "delete `.venv` yourself if it holds nothing you need"). `in_place_sync_problem` now uses the same
  authority. Limit, documented: file evidence only, so a `pyvenv.cfg` deliberately copied from this copy's own environment
  cannot be told apart. `engine_env`'s own `built_by_uv` uses (engine folders, not `.venv`) are left for P02-C's
  engine-folder policy.
- **Compatibility consequence (for review).** Until now a copied app folder's `.venv` (its `home` names the original's
  Python; v0.7.0 D1) and this copy's own `.venv` after the folder was moved were rebuilt automatically; both are now
  refused with that guidance, and so would every `.venv` be after a future change of the uv pin (P02-C must handle a pin
  change before one is made). The two D1 tests were renamed and rewritten to the refusal (`test_venv_integrity.py`).
  `assess_venv_health`'s `foreign-python` and `interpreter-mismatch` branches are now unreachable; left in place with a
  comment for a later cleanup. The README's v0.8.2 text ("the next launch has to repair them" after a move) needs
  rewriting at release.
- **B. Restore-side ownership -- fixed.** `_restore_venv` restored a `.venv.replaced` by its name, and
  `candidate_is_ours` let a rollback delete `.venv` even after it had become a link. Now an aside that is a link or not
  this copy's own is never restored, discarded or run and never decides anything about `.venv` (recovery and an
  in-transaction rollback keep both and log why); `candidate_is_ours` never vouches for a `.venv` or `pyvenv.cfg` that is a
  link; `_delete_environment` deletes nothing through a link.
- **C. Launchers -- Windows fixed, macOS open.** Windows: `--venv-check` runs on the app's own managed Python
  (`files\runtime-data\uv\python\cpython-*-windows-x86_64-none\python.exe`; on HOME-PC the exact versioned folder, the
  minor-version junction is enumerated first and overwritten), so bootstrap judges `.venv` from its files before anything
  in it runs; without that Python the launcher takes the repair route, which prepares it (stage 0). `--launch-only` still
  runs on `.venv`'s interpreter, only after bootstrap judged it this copy's own. **macOS: not fixed.**
  `Setup_and_Run-audiobook-creation-tool.command` still starts `.venv/bin/python bootstrap.py --launch-only` first, so a
  `.venv` this copy did not build has its interpreter, and any `.pth` file in its site-packages, run once before bootstrap
  refuses it; nothing is deleted or replaced. Not changed here because it cannot be verified natively on HOME-PC. Bounded
  next action: the same order on macOS (check on the managed `bin/python3.12`), verified on a Mac.
- **D. Consent messaging -- fixed.** A repair first finishes an interrupted earlier repair (puts a set-aside environment
  back, removes a leftover) and only then asks to download; a No then said "nothing was changed".
  `recover_interrupted_replacement` now returns what it completed; a No after such a recovery says what it finished
  (`DOWNLOAD_DECLINED_AFTER_RECOVERY`), otherwise `DOWNLOAD_DECLINED` as before; the advice classifier recognises both
  (`download_was_declined`).
- **E. Verification (bounded; no full gate, as assigned).** Tests: 53 collected ids added (51 new, 2 renamed) in
  `test_venv_recovery.py` and `test_venv_integrity.py`: six kinds of uv environment this copy did not build (another
  program's, another copy's, uv without a version, another uv version, a marker-only cfg, two `home` lines) refused by
  repair and first-run setup with a sentinel left intact; this copy's own and a half-deleted one still owned; unknown and
  linked asides never restored, discarded, run or allowed to cost `.venv`; a genuine interrupted repair still put back;
  rollback through a link; the Windows launcher's order with stand-in interpreters that record what ran; the declined
  messages. Red-before: the committed tests against the pre-R1 code: 51 of the 53 fail (the 2 that pass are the controls
  that must not change). Mutants: 7 of 7 caught (control 51 passed). `inventory.py check` 0 problems, 269 features. Final
  direct pytest on `f21209c` (33 setup modules): 1,910 tests, 1,857 passed, 53 skipped (macOS-only, POSIX-only, symlink
  privilege, an archive not downloaded here), 0 failed. Gate focused on `f21209c` (`ACT.SETUP.VENV-HEALTH`,
  `-VENV-REPAIR`, `-LAUNCH`, `-DEPENDENCY-LOCK`): PASS, 812 passed, 41 skipped within policy, tree unchanged
  (`2026-12-04_220906_focused_5368`). Native journeys, native macOS, the macOS launcher: NOT RUN.
- **Real environment (HOME-PC, read-only beyond an ordinary launch).** The owner's `.venv` is owned under the new rule
  (pinned uv, exact managed home); its rebuild stays refused for the P02-A reason (it holds `engines/`). The new `.bat`
  fast path, run as a decision-only copy, chose the exact managed Python and "launch". `--venv-check` under an audit hook:
  0 network events. Startup cost, scratch copies of the launcher at `ae5e4fc` and at `f21209c` (only `cd` changed),
  window polled while the launcher runs: `--venv-check` median 0.279 s on `.venv`'s Python vs 0.273 s on the managed one
  (9 each, interleaved). Warm launch to the window, first in a fixed old-then-new order: 1.096 vs 1.124 s (5 each; +28
  ms). Repeated, as section 13.3 requires, with the order rotated and the change split in two: old 1.118 s, new 1.096 s,
  the lookup alone 1.105 s, the interpreter switch alone 1.102 s (medians of 5; all runs within 1.08-1.13 s). The +28 ms
  did not reproduce (an order effect): no regression. The launcher itself returns at about 2.24 s in both versions, with
  the window already open; 3 launches through the real `.bat` also opened it. Every window was closed by WM_CLOSE and its
  process exited; `settings.json`, `environment-profile.json` and `ffmpeg-state.json` were byte-identical afterwards.

### 16.18 Next action — STOP for review (reviewed: findings A-K, P02-B-R2 assigned; outcome 16.19)

STOP for the planning/review agent's review of FIX-MP3-01 (16.15), P02-B (16.13) and P02-B-R1 (16.17). P02-C, P02-D and
P03 do not start until that review accepts them. When P02-C starts, 16.14's list applies, with the launcher item reduced
to the macOS `.command` (16.17 C) and two additions: the handling of a uv pin change under the stricter ownership rule,
and the unreachable `foreign-python`/`interpreter-mismatch` health branches.

The review (the Codex Astra investigation, relayed by the owner) confirmed eleven findings against P02-B-R1 (A-K, listed
in 16.19) and assigned P02-B-R2: one external ownership record, the transaction extended around it, recovery acting only
on recorded folders, and both launchers on the app's own exact managed Python. Not P02-C.

### 16.19 P02-B-R2 outcome — environment ownership, recovery and launcher correction (DONE 2026-12-05, HOME-PC, Claude Code)

Code commit `4d7970f` (production, both launchers, both stage-0 helpers, tests, gate data), plus a documents commit.
Decisions: 2026-12-05 "v0.9.0 P02-B-R2 environment ownership record".

| Finding | Was | Now |
|---|---|---|
| A | a byte-for-byte copy of `pyvenv.cfg` passed ownership | ownership is the record only: the folder's identity at its place |
| B | a `Scripts` junction redirected the interpreter | no link on the way; Windows: the recorded interpreter file; macOS: uv's link chain to this copy's `python3.12` |
| C | `.venv.replaced` restored, `.venv.discarded` deleted by name | only a recorded transaction's folders, found by identity |
| D | a restore never looked for `engines/` in what it moved | checked on both sides of every move and deletion |
| E | the candidate was a Boolean; the retry deleted whatever was at `.venv` | an identity, checked before every probe, sync, retry, restore and deletion |
| F | a partial deletion then a No said "Nothing was changed" | recovery reports a partial deletion; the No says what it finished |
| G | the Windows wildcard could pick 3.13.1 | exactly `cpython-3.12.15-windows-x86_64-none`, its `BUILD` stamp, cmd link checks |
| H | the macOS launcher ran `.venv/bin/python` first | `--launch-only` and `close_terminal.py` on the managed `bin/python3.12` |
| I | `venv_is_valid()` ran an unowned interpreter | every child that would run it passes the execution gate first |
| J | an unrelated aside made a healthy launch a repair | only a recorded, settleable transaction is unfinished |
| K | an empty folder passed ownership | an empty folder is no evidence |

- **The record.** `files/runtime-data/base-environment.json`, schema 1: installation folder, `.venv`, the environment's
  directory identity (`[file id, birth time ns]`; volume compared at use), its interpreter file identity on Windows, and a
  pending `create`/`replace`/`discard` by identity. Atomic replace; strict read (64 KB, no duplicate keys or NaN, no link
  on the way, coherent pending shapes, no folder named twice); fail closed. Identity measured on HOME-PC (pinned Python,
  NTFS): stable across renames and processes, new after delete-and-recreate. uv 0.13.10 measured offline in scratch: `uv
  venv` into the reserved empty folder and `uv sync` keep it; over a non-empty folder `uv venv` refuses with nothing
  changed.
- **Five decisions** kept apart: ownership (record), compatibility (uv pin: `tools-changed`, launchable, rebuilt with
  consent), interpreter eligibility, health, recovery authorization. Ownership survives damage; execution does not.
- **No adoption.** No existing folder is ever recorded. The canonical HOME-PC `.venv` has no record: a launch from that
  checkout is refused (verified read-only: `--venv-check` on the managed Python, exit 3, the unrecorded-folder reason).
- **Transaction.** Reserve (`.venv.candidate-<token>`, exclusive `mkdir`) -> record -> publish at `.venv` -> uv in place ->
  identity re-checked -> interpreter recorded; previous environment kept until packages, RECORD, imports and health pass
  (first-run setup too); commit records the discard first; rollback checks both identities and `engines/` before anything
  changes. Locks, leases, consent, cancellation, cache reuse and the targeted in-place repair are unchanged.
- **Launchers and stage 0.** As in the table (G, H); no PowerShell on a healthy Windows launch; both check the places
  stage 0 writes before it runs; both stage-0 helpers refuse to work through a link (exit 3).
- **Verification (bounded; no full gate, as assigned).** Tests: section P of `test_venv_recovery.py` and new launcher tests; 77 required ids added to `coverage.json` and 4 renamed (no dead id from this work; the 20 older dead ids in historical sections are untouched); the affected modules read the record through `files/tests/ownership_support.py`. Red-before, the new and changed ids against `d55ac46`'s production files (every byte restored): 13 fail on assertions (launchers, stage 0, contracts), 67 cannot start because the old module lacks the interfaces they drive (not counted as behavioural red), 1 passes on both (the control: a folder name with spaces and parentheses launches), 5 macOS-only skip. Behavioural reproduction through what both versions share: findings A-F and I-K reproduce on `d55ac46` (10 of 10) and none with P02-B-R2; G and H are the launcher tests above. Mutants (control 419 passed): 12 of 12 caught. Crash points: both sides of all 10 repair and 4 first-run changes settle once by the record (the previous environment back before the commit record, the proved new one from it on; nothing left over but the disclosed empty reservation). `inventory.py check` 0 problems, 269 features; source boundary, deletion allowlist, layout canary, macOS skip rules and coverage tests pass. Direct pytest on the code tree (62 setup modules): 3,535 tests, 3,313 passed, 222 skipped (platform and fixture reasons within policy), 0 failed, counted from JUnit (one later guard fix in `test_launch_self_heal.py` passed on its own and in the gate). Gate focused on `4d7970f` (`ACT.SETUP.VENV-HEALTH`, `-VENV-REPAIR`, `-LAUNCH`, `-DEPENDENCY-LOCK`): PASS, 884 passed, 46 skipped within policy, all 309 requested items executed, tree unchanged (`2026-12-05_002646_focused_8493`). Performance, offline: importing bootstrap 78.6 ms before vs 78.5 ms after (medians of 15, interleaved); the decision's new checks 0.9 ms (`execution_problem`) and 1.4 ms (`assess_venv_health` without its probe); the Windows launcher to its two bootstrap starts 65 -> 78 ms (+13 ms of cmd link checks; medians of 12, interleaved, stand-in bootstrap); 0 network events. Real checkout, read-only: `--venv-check` on the managed Python 5 times: exit 3 (unrecorded `.venv`), 0 network events, no record written, nothing changed outside the logs (66 ms in-process). Warm launch to the window: NOT MEASURED (it needs an environment this copy recorded: adopting the owner's or building a duplicate, both excluded). NOT RUN: full gate, native journeys, native macOS.
- **Limits.** The canonical HOME-PC checkout's `.venv` has no record, so the app launched from that checkout is refused (owner decision, with D-90-3; never adopted). A process killed between reserving the new folder and recording it leaves an empty `.venv.candidate-<token>` (never used or deleted). Windows drives that cannot identify folders (FAT, exFAT) make or change no environment. Any reparse point on the way counts as a link (cloud-file placeholders not examined). A deleted or damaged record makes this copy refuse its own `.venv` (fail closed). Native macOS: NOT RUN (the 5 link-chain tests skip on Windows; the `.command` and macOS stage 0 were checked by `bash -n` and text tests). README's move/copy text is stale until release. Left for P02-C: the optional-engine foreign-folder policy, the unreachable `foreign-python`/`interpreter-mismatch` branches, `engine_env`'s `built_by_uv`.

### 16.20 Next action — STOP for review (native macOS qualification assigned and done: 16.21)

STOP for the planning/review agent's review of P02-B-R2 (16.19), with FIX-MP3-01, P02-B and P02-B-R1 still awaiting it.
P02-C, P02-D and P03 do not start until that review accepts them. When P02-C starts, 16.14's list applies, without the
macOS `.command` item (done here) and without the uv pin change (now compatibility, 16.19), plus: the optional-engine
foreign-folder policy, the unreachable `foreign-python`/`interpreter-mismatch` branches, `engine_env`'s `built_by_uv`, and
how the canonical HOME-PC checkout's unrecorded `.venv` is to be handled (owner decision; never adopted by an agent).

### 16.21 P02-B-R2 native macOS qualification (DONE 2026-12-05, HOME-MacOS, Claude Code)

HOME-MacOS: macOS 27.0.1 (26A434), Apple Silicon (arm64, no Rosetta), APFS; the pinned CPython 3.12.15 (PBS 20261009) and
uv 0.13.10. Commits `d2a733d` (the two review findings, their tests, `coverage.json`, the setup feature map) and `954c5c4`
(test-only native portability), plus a documents commit. Decisions: 2026-12-05 "v0.9.0 P02-B-R2 native macOS
qualification". Recommended: **QUALIFIED PASS** (the open items below).

- **Review findings (both reproduced red first, fixed).** (A) `_record_problem` used `pending["operation"]` as a key, so
  an array or object there raised `TypeError` out of `ownership_problem` instead of refusing; any operation that is not
  text is now "malformed". The related fields were audited: every other field is type-checked before it is used; the one
  other directly reachable exception was the JSON reader's `RecursionError` for a record nested about 30,000 deep (60 KB,
  under the 64 KB limit), now "cannot be read". (B) `_write_record` ran `mkdir(parents=True)` before its link checks:
  with `files/` a link and `runtime-data/` missing, `runtime-data/` was made inside the link's target before the refusal
  (a sentinel folder showed it). Now `files/` and `runtime-data/` are judged before each is made, one at a time, all
  three places are judged again just before the rename that publishes the record, and the temporary file is never
  deleted through a link. 7 new required ids: 6 red on `3306d13` for the intended reasons (`TypeError` x2,
  `RecursionError`, the folder made through the link, a record published through a folder swapped for a link mid-write,
  the direct type test), 1 control (`runtime-data` itself a link) green on both.
- **Native test portability (test-only; failures HOME-PC could not see).** Two `test_venv_recovery.py` assertions read
  `Scripts/python.exe` bytes where macOS has uv's link (failed natively on `3306d13`; now compare the link or the bytes);
  `test_release_packaging.py::test_packaged_macos_launcher_routes_bootstrap_exit_code` (2 ids) gave its stand-in managed
  Python no uv `BUILD` stamp, so the R2 `.command` rightly sent it to repair (the stand-in now has the stamp);
  `test_a_linked_lock_folder_refuses_the_repair_and_nothing_is_created_behind_it` (2 ids) skipped on macOS with no
  darwin rule since P01-C and now runs there with a symbolic link. No assertion weakened; skip policy untouched.
- **APFS directory identity (production code; fixtures in the ignored `files/dev-work/p2r2m`): 23 of 23.** Identity is
  `[st_ino, int(st_birthtime * 1e9)]` (3.12 has no `st_birthtime_ns` on macOS; the float birth time has sub-microsecond
  resolution and converts identically in every process); `st_dev` is compared with the installation folder's at use.
  Two renames keep it; three independent processes agree; delete-and-recreate gives a new inode and birth time
  (consecutive folders got increasing inodes: APFS does not reuse them); a link to the very recorded folder, an APFS
  image mounted at `.venv` (`st_dev` 16777239 vs 16777233) and a `.venv` redirected to another volume are refused; the
  identity survives an unmount and remount of an APFS volume, also read by a new process; copies by `cp -R`, `cp -c -R`
  (APFS clone) and `ditto` and a moved installation are refused by the root binding (moved back: owned again); four
  unknown folders are not owned and are untouched. Other file systems were not examined.
- **Real uv lifecycle (a disposable copy, `files/dev-work/p2r2m/A (1), & b`, from `d2a733d`; removed afterwards).**
  Real stage 0 from the verified local archives (2.2 s); the repair cache, FFmpeg and sentence data APFS-cloned from the
  canonical checkout (no download, no new physical copy); every run in a deny-network sandbox; a 20 ms observer logged
  every record version and folder identity. First-run setup (`bootstrap.py --headless`, 7.8 s): the reservation recorded
  as pending `create`, published at `.venv`; `uv venv` and `uv sync` kept the reserved identity to the end; the record
  committed by the production lifecycle. `.venv/bin/python` is uv's one absolute link to this copy's exact
  `cpython-3.12.15-macos-aarch64-none/bin/python3.12` (not through uv's `cpython-3.12-...` minor link) and is accepted
  (`samefile` with the app's Python); `--venv-check` 0, healthy. Genuine replacement (interpreter link removed; the
  real `repair_venv`, consent pre-answered Yes): the previous environment kept at `.venv.replaced` under a pending
  `replace` until packages, RECORD, imports and health passed (4.7 s), then the discard recorded before the rename and
  deletion. Failed replacement (cache hidden; uv's fetch refused by the sandbox, "Operation not permitted"): candidate
  removed, previous restored and recorded. Crash (SIGKILL of the repair's whole process group mid-sync, no uv left):
  `--venv-check` 3 ("an earlier environment repair did not finish"); recovery removed the candidate and put the previous
  back; a second recovery returned "" and changed nothing (folders, inodes and record identical). Healthy beside unknown
  `.venv.replaced`, `.venv.discarded` and `.venv.candidate-*`: 0, all untouched. Copied (APFS clone) and moved copies:
  exit 3 (moved or copied), nothing changed; moved back: 0. This is real-transaction qualification of the base
  environment, not full application installation acceptance (no voice installs, no stage-0 download, no Tk consent).
- **Interpreter eligibility (real bootstrap; inert sentinel targets that leave a marker if run).** Wrong target,
  dangling target, linked `bin`, unrecorded (record moved away), byte-copied foreign `.venv`: `--launch-only` and
  `--venv-check` 3, the sentinel never ran. The default entry (`bootstrap.py`, no arguments) with the wrong target opened
  the first-run window (Begin Setup / Cancel) without running it; Cancel (a real click): exit 2, `.venv` unchanged.
- **`.command` (the committed file under `/bin/bash`, inert recording shims, fixture paths with spaces, parentheses, a
  comma and an ampersand): 24 of 24.** Healthy: only the pinned `python3.12 --launch-only`, then `close_terminal.py`;
  3.12.14, 3.12.16 and 3.13.1 folders beside it never run; the pinned folder missing, its `BUILD` wrong or missing, its
  `python3.12` not executable or of the wrong architecture (an x86_64 slice: 126 without Rosetta) go to stage 0 and the
  repair route; a link at `files`, `runtime-data`, `uv/python`, the pinned folder, its `bin`, `python3.12` or `BUILD` is
  refused with nothing run; `--launch-only` 3, 126 or 127 repairs, 1 or 2 keeps the window with "The app window did not
  start"; a dangling `.venv/bin/python` still launches; no `.venv` runs first-time setup; stage 0's 2 and 3 give their
  messages; no `scripts/` beside it (translocation) gives the help. `.venv/bin/python` and Pythons on PATH never ran.
- **Finder/Terminal and performance (the real window; one recorded `.venv`; `open` of the `.command`, the LaunchServices
  route of a double-click; interleaved with pre-R2 `d55ac46`'s launcher and scripts, 6 measured each after a warm-up).**
  Time to the window: median R2 1,529 ms (1,487-1,569) vs pre-R2 1,510 ms (1,473-1,643), within run-to-run spread. Every
  launch: the initiating Terminal window closed by itself (about 4.7 s), a pre-existing witness Terminal window stayed,
  no termination prompt, the GUI detached (ppid 1, its own group, no tty) and alive, nothing abandoned. In process:
  `ownership_record` 0.044 ms, `ownership_problem` 0.059 ms, `interpreter_problem` 0.203 ms, `execution_problem`
  0.262 ms; `assess_venv_health` with its probe 232 ms. The healthy `--launch-only` (audit hook): the guardian, 2 `.venv`
  interpreter probes (after the gate), 3 FFmpeg checks, the GUI; 0 socket connects; the GUI then 10 s with 0 DNS lookups
  or connects. Observation, not R2's (unchanged since `9c727c7`): a bootstrap process spends about 1.1 s at exit in the
  child-ownership shutdown (`--venv-check` 1.37 s wall, 0.29 s in `main`, pre-R2 the same), which delays the
  `.command`'s return, not the window.
- **Canonical HOME-MacOS checkout (read-only).** Its existing `.venv` has no record and is refused (`--venv-check` 3,
  unrecorded), no record written, nothing changed but the log: the same owner decision as HOME-PC (with D-90-3).
- **Gate** (focused: `ACT.SETUP.VENV-HEALTH`, `-VENV-REPAIR`, `-LAUNCH`, `-DEPENDENCY-LOCK`, `-MACOS-LAUNCH`; run with
  the existing dev interpreter `files/dev-work/p9r48/c/.venv`, pinned 3.12.15 and pytest 9.1.1, as a test interpreter
  only). On `d2a733d`: FAIL (`2026-12-05_095250_focused_8fea`: the 2 packaging failures and 3 unexpected skips above). On
  `954c5c4`: pytest PASS, 1,162 passed, 44 skipped, all 326 requested items executed, tree unchanged; FAIL on `skips`
  for one id, `test_venv_recovery.py::test_a_real_open_handle_in_the_previous_environment_keeps_it_whole_and_is_reported`
  ("an open handle only blocks a rename on Windows"), genuinely Windows-only and named by no darwin rule since P01-C
  (`2026-12-05_095652_focused_623a`); adding it to a darwin rule is the owner's. The 5 macOS link-chain ids ran and passed.
  `inventory.py check` 0 problems (269 features); coverage, source-boundary and canary tests 68 passed.
- **Not run:** full gate, full pytest, native journeys, voice installs, stage-0 downloads, a real quarantined download
  (Gatekeeper; the translocation branch ran through the missing-`scripts/` case), the repair's Tk consent dialog on macOS
  (unit tests only), a real restart (optional: `files/dev-work/p2r2m/tools/reboot_check.py`, fixture prepared; the APFS
  remount exercised the on-disk mechanism). Still owed on Windows: a real uv-made environment through the transaction.

### 16.22 Next action — STOP for review

STOP for the planning/review agent's review of P02-B-R2 with its native macOS qualification (16.19, 16.21). P02-C, P02-D
and P03 do not start until it is accepted. Final P02-B acceptance also needs: the owner's decision on the open-handle
test's darwin skip rule (so a macOS focused gate over `ACT.SETUP.VENV-REPAIR` can pass); the Windows real uv transaction
qualification (as 16.21 did natively on macOS); the owner's decision on the canonical checkouts' unrecorded `.venv` (with
D-90-3; never an agent's adoption); optionally the restart check.

### 16.23 P02-B-R2 native Windows qualification (DONE 2026-12-05, HOME-PC, Claude Code)

HOME-PC (Windows 11 Pro 26300, NTFS, standard token), pinned CPython 3.12.15 (PBS 20261009) and uv 0.13.10, from
`d37f4bf`. Recommended: **QUALIFIED PASS**. Commits `910901d` (macOS skip rule and its test) and `6e0307d` (one test's
Windows portability) plus a documents commit. **No production code changed; no application defect found.**

- **macOS skip rule (owner-authorized).** Its own darwin rule `venv-previous-environment-open-handle-windows-only`: one
  node id, the anchored reason, max 1. `test_macos_p1b_gate.py` pins it (red before the rule, 37 passed with it): the
  recorded skip is accepted on darwin only; another or suffixed id, another reason or a second skip fails. This is policy
  validation through the gate's own matcher, **not** a native macOS gate run; `2026-12-05_095652_focused_623a` stays FAIL.
- **Disposable copy.** `git archive` of the committed code at `dist/r2` (110 characters, ignored), with the app's pinned
  uv, the verified Python archive, the sentence data and only the base lock's 34 cache entries (287 MB at the start,
  621 MB at the end); FFmpeg as installed on this PC. Network denied: the proxy variables pointed at a refusing, logging
  loopback proxy, and an audit hook in the copy's own managed Python refused and logged any non-loopback connect or
  lookup and logged every rename and deletion of an environment folder with the record as it was just before. This is
  proxy and in-process denial, not an operating-system firewall. Removed afterwards.
- **First creation (real).** Stage 0 from the local archive (2.9 s, no question); `bootstrap.py --headless` (8.5 s):
  reservation made exclusively, recorded as pending `create`, published at `.venv`; `uv venv` and `uv sync --locked`
  (35 resolved, 29 installed) kept the reserved identity; interpreter identity recorded; RECORD and import proofs passed;
  `--venv-check` 0. The record matched an independent process's reading of the folder and interpreter. 0 network attempts.
- **Replacement (real, through the `.bat`).** Damage: `pyvenv.cfg` deleted. The real consent dialog was shown and
  answered **by automation** (not a person's acceptance); nothing had changed while it was open. Order observed: pending
  `replace` recorded -> `.venv` renamed to `.venv.replaced` -> new folder reserved, recorded, published -> uv ->
  interpreter recorded -> sync, RECORD, imports, health -> discard recorded -> renamed `.venv.discarded` -> deleted ->
  record cleared. New folder and interpreter identity; an unknown `.venv.candidate-*` untouched; the app opened.
- **Failed replacement.** Previous environment still launchable (made to read uv 0.13.9), the cached `numpy` hidden: uv's
  fetch was refused at the proxy (4 attempts), the candidate was deleted while still recorded, the previous folder and
  interpreter identity came back with its sentinel, the record named it again, and the app opened with the notice that
  the environment could not be rebuilt and the previous one was put back.
- **Interruption and recovery.** The `.bat`'s own process tree was killed during real `uv sync` (5 of 29 distributions
  present when issued, 19 afterwards): coherent pending `replace` naming both identities, `.venv.replaced` whole, no
  process of the copy left; the owner's processes were not touched. Next start: `--venv-check` 3; recovery (reached
  through the `.bat`, the download question answered No) removed the candidate, put the previous environment back and
  said so; a second run changed nothing ("Nothing was changed", record byte-identical). A following repair succeeded.
- **Identity and eligibility (NTFS, the real uv-made environment).** Kept across renames and read the same by a separate
  process; two successive copies of the folder got different ids. Refused, state unchanged, no spawn of any `.venv`
  program: a foreign folder with a byte-identical `pyvenv.cfg`; an inert text file as `Scripts/python.exe`; a `Scripts`
  junction to the very same recorded files. Healthy beside unknown `.venv.replaced`, `.venv.discarded` and candidate
  folders: launched normally, all untouched.
- **Launcher.** ShellExecute of the `.bat` and, once, `explorer.exe` on it (neither is a mouse double-click): the exact
  managed `cpython-3.12.15-windows-x86_64-none` interpreter, the hidden hand-off, one app window, no console window left,
  message round trips under 0.1 ms, only the venv launcher and its interpreter running, closing left no process. Healthy
  startup: 0 network attempts. (The proxy also logged the driving PowerShell 7 shell's own telemetry; attributed by
  process id, not the app.)
- **Startup time (warm, ShellExecute of the `.bat` to the window, same copy and environment, alternated with pre-R2
  `d55ac46`).** Medians of 14: **1,874 ms against 1,814 ms** (+60 ms, about 3 %; ranges overlap). A separate instrumented
  run of 10 each: window 1,898 vs 1,850 ms; about 26 ms of it before `--venv-check` starts (the `.bat`'s link and `BUILD`
  checks), about 14 ms in the hidden process (the added gates), about 14 ms in unchanged GUI code (noise). So the safety
  checks have a small real cost: startup is not strictly preserved. Left for the planner. Not comparable with
  P02-B-R1's 1.1 s figures (another environment and method).
- **Test defect found and corrected (`6e0307d`).** The macOS-added
  `test_a_record_folder_turned_into_a_link_while_it_is_written_is_not_published_through_it` renamed `files/` while the
  record's temporary file was open, which Windows refuses (`WinError 5`), so the guard was never reached there. It now
  swaps once that file is closed; the control passes, and with the writer's second judgement removed it fails. Not yet
  run on macOS in this form.
- **Gate focused** (`ACT.SETUP.VENV-HEALTH`, `-VENV-REPAIR`, `-LAUNCH`, `-DEPENDENCY-LOCK`):
  `2026-12-05_113619_focused_f305` on `910901d` **FAIL** (the test above: 890 passed, 1 failed, 46 skipped);
  `2026-12-05_113909_focused_2fea` on `6e0307d` **PASS** (937 collected, 891 passed, 46 skipped within policy, 316/316
  requested items, tree unchanged). Its JUnit shows the Windows open-handle test and all seven macOS-added ids passed.
  The packaged macOS launcher's 2 ids, outside that selection, passed directly. `inventory.py check`: 0 problems, 269
  features.
- **Observation, unchanged by this checkpoint.** In folders of 115 characters and more the live long-path probe refused
  setup (a native library at root + 136 would not load) and installed nothing, although `install_path_problem` admits up
  to 123; 114 and less passed. Recorded for P05.
- **Agent error, disclosed.** A broken path in a driver script once ran the canonical checkout's stage 0 instead of the
  copy's. It took its already-proved early exit: the only write was the app's scratch
  `files/temp/bootstrap/selected-python.txt` (the same text the launcher writes on a repair). Runtime data, uv, Python and
  `.venv` unchanged; the driver was then made to fail closed.
- **Not run:** full gate, full pytest, native journeys, the first-run window (setup ran `--headless`), voice installs,
  optional engines, synthesis, real downloads, a machine restart, FAT/exFAT/ReFS or cloud placeholders, a person's answer
  to any dialog, native macOS.
- **Canonical checkout.** `.venv` never adopted, launched as the app, moved or deleted (pytest ran in it as before); no
  record written; owner's local changes, untracked files, MP3 evidence, models and caches untouched.


### 16.24 Next action — STOP for review

STOP for the planning/review agent's review of P02-B-R2 with both native qualifications (16.19, 16.21, 16.23); P02-C,
P02-D and P03 do not start until it is accepted. Then P02-C resumes as 16.14 and 16.20 list. Carried: a native macOS run
of the corrected record-folder test and of the skip rule (at the next appropriate macOS checkpoint, not a run of its own);
the startup cost in 16.23 (planner's call); the canonical checkouts' unrecorded `.venv` (owner, with D-90-3, at P03; never
an agent's adoption); full native installation, local-engine installation and synthesis at P03-D/P08/P09.

### 16.25 P02-C outcome — current-version setup and targeted repair (DONE 2026-12-05, HOME-PC, Claude Code)

**Starting state (recorded from the assignment).** P02-B: independently ACCEPTED WITH QUALIFICATIONS. FIX-MP3-01 and
P02-B-R2: accepted. Real base-environment lifecycles qualified on both systems. P02 50 % complete. Qualifications carried,
not reopened: the +60 ms Windows warm launch is accepted, not a regression allowance; the macOS bootstrap exit delay and
the Windows depth rule against the live long-path probe belong to P05; the macOS open-handle skip rule and the corrected
record-folder test need native confirmation at the next Mac checkpoint. Start `815e1bb`.

**Commits.** `74eacb0` (code, tests, gate data), `e955127` (one coverage id), then the documents commit.

**Repair paths found.** Base: `bootstrap` (health, in-place package repair, recorded replacement, recovery). Kokoro:
`kokoro_env` + `engine_env.build_from_cache` (launch self-heal offline; Install & Continue under consent). OmniVoice:
`omnivoice_setup.build_engine`/`adopt_engine`/`remove_own_engine` (consent only). Consumers of the removed pieces:
`engine_env.retire` (the Kokoro and OmniVoice builds), `uv_runner.built_by_uv` (engine identity and "may I delete it").

**Foreign-folder policy (owner-authorized): preserve and refuse.** An engine's environment is this copy's only when
`files/runtime-data/<engine>/environment.json` records that very folder (`schema, role, engine, root, name, environment`
= file id and birth time, `written_at`). Anything else at `.venv-engines/<engine>` -- an unrecorded folder (empty, another
program's or copy's environment, one built before this change), a copy of its own folder and receipts, a damaged record,
a moved app folder, a file, a link on the way -- is never run, synced, adopted, moved, renamed or deleted. Install,
repair, the launch check, the planner and the voice list refuse it before any uv command or download, and say to move the
folder out of the app's folder and keep it. A folder the person has moved away is simply absent: the next install makes
the app's own.

**Authorities and records** (identity and record mechanics shared, `shared/env_ownership.py`, standard library only):

| Environment | Record | Authority | Interrupted work |
|---|---|---|---|
| `.venv` | `files/runtime-data/base-environment.json` (unchanged) | `bootstrap` | recorded transaction, previous environment kept until the replacement is proved (unchanged) |
| Kokoro, OmniVoice | `files/runtime-data/<engine>/environment.json` (new) | `engine_env` | none recorded: the folder is reserved, recorded, renamed into place, then filled by `uv venv`, so it is this copy's from the start and is finished or rebuilt |

No transaction was copied to the engines: an engine environment holds nothing of the person's and is rebuilt from the
cache, so there is nothing to keep until a replacement is proved. A removal drops the receipt first and keeps the folder's
identity if it stops part-way. No engine interpreter file identity is recorded (the existing choice for
`uv python install --reinstall`); a linked `pyvenv.cfg`, `Scripts` folder or foreign interpreter link is refused. P03 can
move a record with its engine: it names the environment's registry path, which a relocation rewrites.

**`engine_env.retire`: removed**, with the set-aside folders' creation and OmniVoice's own mover and adoption of folders
it had not made. No legitimate owned-environment recovery needed a rename. `built_by_uv` remains only a health check
inside `identity_problem`, after ownership; it is never evidence of ownership.

**Removed (reachability checked first).** `foreign-python` and `interpreter-mismatch` health branches (the ownership gate
and `interpreter_problem` already decide both), `venv_integrity.foreign_base_python`/`app_python_owner`/`pyvenv_home`,
`app_python.owner_of_home`, `bootstrap.environment_unowned` and a dead interpreter check, `engine_env.set_aside_dir`,
OmniVoice's set-aside root, rename retry (moved to `env_ownership.rename_new`) and install-origin values.
`incompatible-python`/`no-tk` were left: not proved unreachable. `_restore_venv`'s retry item of 16.14 was already closed
by P02-B-R2. Messages: a rollback that could not be undone now names where the previous environment is and says not to
delete it; an aside holding `engines/` that blocks a replacement now has its own explanation.

**Preserved.** The base record schema and transaction, intent ordering, identity revalidation, `engines/` protection,
bounded retries; engine-specific manifests, locks, consent, platform and GPU rules, runtime and install locks, workers,
model integrity, cancel/retry, Kokoro's offline-only launch repair, Install & Continue's consent; targeted repair (a
healthy-enough own environment is synced in place; only an unusable one is made again). Rosters unchanged.

**Compatibility change.** Engine environments built before this change have no record and are refused, including ones
earlier v0.9.0 development builds made (and HOME-PC's canonical `.venv-engines/kokoro`). A moved or copied app folder's
engines are refused instead of being rebuilt, as its `.venv` already is since P02-B-R2. v0.8.2 users are unaffected
(v0.9.0 is a fresh installation).

**Verification (no full gate, as assigned).**
- Red first: 33 sentinel tests on the previous code, 25 failed (it accepted or rebuilt over foreign, empty and unknown
  folders, ran their interpreter at launch, moved them aside, adopted them, deleted a replacement of an unfinished
  install). All pass now, with positive controls (own damage, interrupted builds, independence, install after the person
  moves a folder).
- Direct pytest on the 110 affected modules before the commit: 6,328 tests, 5,930 passed, 398 skipped, 0 failed. After
  it, two skipped link cases in `test_engine_env.py` were made to run (32 passed). Release installer and packaging on
  `74eacb0`: 236 passed. Collection 15,724. `inventory.py check` 0 problems.
- Gate focused on six setup features: `2026-12-05_140201_focused_d885` on `74eacb0` **FAIL** (1,364 passed, 86 skipped; one
  coverage entry named a renamed parameter id); `2026-12-05_140629_focused_907a` on `e955127` **PASS** (1,364 passed, 86
  skipped, 396 scope items). The documents commit adds only a docstring clause to code after that run.
- Native, real, disposable copy `dist/p2cq` (copied pinned uv 0.13.10 and CPython 3.12.15, `UV_OFFLINE`, no package):
  21 of 21 checks. Real `uv venv` filled the recorded folder and kept its identity (Kokoro and OmniVoice); the offline
  `uv sync` failed as expected and the retry synced the same folder; owned damage rebuilt; a byte copy and another real
  uv environment refused with no uv command and unchanged bytes, ids and times; launch check, voice list and planner
  gave the refusal; install after the person moved the folder; owner environments unchanged. Copy removed.

**Performance.** On that copy: `ownership_problem` median 0.35 ms (p95 0.53), `kokoro_env.assess` 1.44 ms (p95 2.10).
No earlier figure for the same structure and no launch re-measurement, so no change in startup is claimed; the
obligation stays with P03/P05. No cheap redundancy was removed.

**Code size** (`scripts/`, `815e1bb`..`e955127`): +517 / -461 lines. The removals are largely offset by the engine
ownership authority and its messages; this checkpoint simplifies behaviour more than it shrinks the code.

**Not run / owed.** Full gate and retained suite; MP3/M4B workloads; mutation campaigns; real Kokoro or OmniVoice package
installs, model downloads and synthesis (P03-D/P08/P09; stand-ins and a package-less real environment do not qualify
them); the refusal text seen in the app's own windows (the functions that produce it ran for real, no window was
driven); native macOS for all of P02-C (`test_engine_ownership.py` and the Windows-only `test_engine_env.py` have never
run on a Mac) together with the two carried Mac items; the two stale darwin skip-rule ids (P02-D).

**Limits.** A process killed between reserving an engine folder and recording it leaves an empty
`<engine>.candidate-<token>` (never used or deleted). Windows drives that cannot identify folders make no engine
environment. A lost or damaged engine record makes the copy refuse its own engine (fail closed). Earlier set-aside
folders under `files/runtime-data` are left where they are.

### 16.26 Next action — STOP for review

STOP for the planning/review agent's review of P02-C. P02-D (obsolete tests and requirements for the removed paths, the
two stale darwin skip-rule ids, D-90-5) does not start before it. D-90-3 stays deferred to P03.

### 16.27 P02-D outcome — installation phase closeout (DONE 2026-12-05, HOME-PC, Claude Code)

Agent-run, not independently reviewed. Recommended: P02-D **QUALIFIED PASS**; P02 **QUALIFIED PASS**. Starting commit
`1279777`; commits `178a0c2` (verification data), `bc9f9eb` (one layout defect) and a documents commit.

**Retirement.** No installation test or requirement was retired: P02-A to P02-C had already rewritten the setup tests
with their own changes, and what still names a removed path is a protection or a "stays retired" guard. One dead
reference was removed: a macOS-only assertion called `venv_integrity._key`, deleted by P02-C, and would have failed on
the next Mac run.

**Verification data.**
- The two stale darwin ids were replaced by the four ids that are collected (P01-C `3c3afc4` split the case); that rule's
  maximum went 51 to 53.
- P02-C changed two skip rules only: darwin `windows-filesystem-mechanics` 52 to 51 and
  `windows-engine-stand-ins-and-named-mutex` 21 to 34. The 34 are all 32 `test_engine_env.py` tests (Windows-shaped
  fixtures) and 2 named-mutex tests; all collect. The 33 cross-platform tests of `test_engine_ownership.py` are in no
  darwin rule. `local-fixture-absent` darwin 4 to 8 was v0.8.2 `c5bdef8`, not P02-C.
- Real-engine verification is **not reachable in any gate mode**: the OmniVoice clone proof and the 12 real-Kokoro macOS
  tests are decided at collection and skip even in a full run with the real-engine grant (`2026-12-04_180441_full_86f5`).
  Their reasons, patterns and `GATE.md` now say so. Native synthesis is owed at P03-D, P08 and P09.
- The sealed e12e test is kept unchanged and not excused on Windows (owner decision D-90-6).

**Application defect (introduced by P02-C, fixed in `bc9f9eb`).** At the 920x600 minimum, the refused-engine-folder text
in the TTS status line pushed Start, Pause, Resume, Cancel, Retry and the output controls off screen (all four messages
for Kokoro, three for OmniVoice). The messages are shorter; 8 test cases hold them on screen (7 failed before the fix).
Policy and behaviour are unchanged.

**Installation behaviour closed by P02** (assertions retained): fresh installation; no adoption or migration; unknown
environment folders preserved and refused; ownership records for the base and each engine; each environment repaired
independently to the current version; consent before an install or repair that may need the internet; a healthy install
launches offline; no download without consent; no automatic deletion or moving of unknown folders.

**Verification.**
- Collection 15,732. `inventory.py check` 0 problems, 269 features.
- Gate focused, all 32 `ACT.SETUP.*` and `ACT.TTS.SETUP.*` features: `2026-12-05_145837_focused_f63c` on `178a0c2`
  **FAIL** (2,930 passed, 220 skipped, 1 failed: the defect above); `2026-12-05_151204_focused_3441` on `bc9f9eb`
  **PASS** (2,939 passed, 220 skipped, 838 scope items).
- Whole retained suite, direct pytest with no effect granted, on `bc9f9eb`: 15,100 passed, 630 skipped, 0 failed, 2
  real-window `test_root_lifetime.py` arms deselected. Judged afterwards against the Windows skip policy, 628 skips are
  within their rules and **2 are not**: the e12e test (D-90-6) and
  `test_the_verbalizer_agrees_with_num2words_where_installed` (`num2words` is not installed here; not installed without
  permission). A Windows full gate in this checkout would fail on them.
- Gate quick on the documents commit `85ab145`: `2026-12-05_162322_quick_b51a` **FAIL** on `doc-links` only. In this
  working tree `Briefing.md` links to `files/plans/ACT-v0.8.2-Phase9A-Review.md`, one of the owner's unstaged
  deletions; the file is in the committed tree. The other checks passed, `deps`, `coverage-inventory` and `tree` among
  them.

**Evidence kinds.** Native Windows: the runs above. Simulated: darwin skip-rule matching was judged on Windows. Source
inspection: skip-rule history, real-engine reachability. Native macOS: none.

**Not run / owed.** Full gate (it drives the real mouse and keyboard through 56 journeys on the owner's desktop, against a
checkout whose `.venv` is refused); journeys; MP3/M4B workloads; real package installs, model downloads and synthesis;
the refusal text in a real app launch; native macOS, carrying to P03-D the corrected record-folder test, the Windows-only
open-handle rule and the engine ownership paths (the link cases for engine record folders are Windows-only).

**Performance.** Not measured. The warm-startup cost from P02-B-R2 (about 60 ms) and P02-C's unmeasured cost stay with
P03/P05 under 13.3.

**Owner-local.** `.venv` and engine environments, records, models, caches, retired-engine resources, settings, locks,
`.gitignore`, the archived and deleted documents and untracked files were not touched.

### 16.28 Next action — STOP for review

STOP for the planning/review agent's review of P02-D and of P02 as a whole. If both are accepted, the next assignment is
**P03-A** (section 12). It is not started.

*Review recorded 2026-12-05 (from the P03-A assignment): P02-D QUALIFIED PASS / ACCEPTED; overall P02 QUALIFIED PASS /
ACCEPTED; P03-A started (16.29).*

### 16.29 P03-A outcome — central environment path authority and manifest relocation (DONE 2026-12-06, HOME-PC, Claude Code)

Recorded from the P03-A assignment (2026-12-05): P02-D **QUALIFIED PASS / ACCEPTED**; overall P02 **QUALIFIED PASS /
ACCEPTED**; P00, P01 and P02 accepted; P03-A active; overall accepted milestone progress **30%**. Historical verdicts are
kept: the P01 and P02-A full gates remain FAIL; the P02-D focused gate `2026-12-05_151204_focused_3441` passed; the P02-D
direct retained suite (15,100 passed, 630 skipped, 0 failed, two deselected; its raw log and XML were removed, so it is
agent-reported and was not independently reproduced); the P02-D full gate was NOT RUN; the P02-D quick gate failed on
owner-local documentation links; native engine installation and synthesis, and the performance qualifications, stay owed.
P02 verification was not rerun.

Start `6dbafa6` (the expected HEAD). Code commit `43a2a4e` plus documents commits; pushed to `origin/0.9.0`.

**The authority.** `scripts/shared/env_paths.py`: standard library only (`re`, `pathlib`), imports nothing of the app,
never touches the filesystem, so the bootstrap can import it before any environment exists. It holds the file names
(`pyproject.toml`, `uv.lock`, `PROJECT_FILES`), `BASE_PROJECT = "env"` and `ENGINE_PROJECTS = "env/projects"`, the engine
name rule, and path functions: `base_project`, `engine_project`, `engine_project_relative`, `project_files_relative`,
`base_env`, `engine_envs_dir`, `engine_env`, and the tooling places `runtime_dir`, `uv_home`, `python_install_dir`,
`mirror_dir`, `cache_dir`, `scratch_root`, `confined_dir`. Pins, the uv executable and the managed interpreter stay in
`uv_runner`. Whether a folder is this copy's stays with `env_ownership`, the bootstrap and `engine_env`; link safety with
`venv_layout`; which project a uv call may aim at an environment with `uv_runner.check_target`. No ownership, health,
install, transaction or deletion logic was added.

**Duplicates removed or delegated.** `uv_runner` (`_ENGINE_NAME`, all folder names and `project_dir`, `base_env`,
`engine_env`, `cache_dir`, `scratch_root`, `confined_dir` now delegate), `engine_env` (base project key), `registry`
(environment folders and the `project=` of each engine), `bootstrap` (`PYPROJECT_FILE`, `UV_LOCK_FILE`, `VENV_DIR`),
`maintenance`, `optional_setup_protocol`, `preferences_ui`, `omnivoice_runtime`, `omnivoice_setup`, `kokoro_env`,
`optional_setup`, `release`. An AST guard in `test_env_paths.py` fails if any other module spells these places.
`app_python` already resolved the interpreter through `uv_runner`, so it needed no change.

**Relocation inventory (`git mv`, R100, byte for byte; no pin, group or lock change).**

| From | To | SHA-256 (git blob, LF) |
|---|---|---|
| `pyproject.toml` | `env/pyproject.toml` | `7b2202a03a491cda…` |
| `uv.lock` | `env/uv.lock` | `687c5af1fb3c30bf…` |
| `scripts/tts/engines/kokoro/pyproject.toml` | `env/projects/kokoro/pyproject.toml` | `7ef0984658398…` |
| `scripts/tts/engines/kokoro/uv.lock` | `env/projects/kokoro/uv.lock` | `ec2efdb1bfb322b9…` |
| `scripts/tts/engines/omnivoice/pyproject.toml` | `env/projects/omnivoice/pyproject.toml` | `c020f2f797e61e79…` |
| `scripts/tts/engines/omnivoice/uv.lock` | `env/projects/omnivoice/uv.lock` | `e78537168b74b842…` |

Hashes of the working-tree bytes (CRLF), the LF-normalised bytes and the git blobs were identical before and after
(`files/dev-work/p03a/evidence/hashes-*.txt`, ignored; the full values are in the Handoff). Nothing is left at a retired
place, and nothing falls back to one. Release archives carry the six files byte-equal to the blobs.

**How consumers resolve project and environment.** Every uv command names its project and its environment
independently: `--project <project dir>` plus `UV_PROJECT_ENVIRONMENT=<env dir>`, never the working directory.
`uv_runner.check_target` now accepts an environment only with its own project (base environment with `env/`, an engine's
with `env/projects/<engine>`), and leaving the project out means the base project, so an engine environment without its
project is refused, never given the base. `sync_command` defaults to `project_dir(root)` (it was the repository root).
The developer `uv` passthrough sets `UV_PROJECT` and `UV_PROJECT_ENVIRONMENT` and refuses `--project` and `--directory`.
`cache_download_bytes` reads the base lock through `project_dir(root, BASE_KEY)`. Optional-setup consent source strings
now name `env/projects/<engine>/uv.lock` (compared within one build; not persisted). Release packaging names the six files
in `PROJECT_FILES`, reads them from the commit, orders them after the root files, and refuses a missing or untracked one;
the engine manifests used to ship through the `scripts/` walk.

**§8.3 question 1 (answered by experiment).** Offline, with the production command builders, the pinned uv 0.13.10 on
managed CPython 3.12.15, a scratch cache, scratch targets that did not exist, and the working directory outside every
project (first on an application-shaped scratch copy before the move, then on an extraction of the real committed release
archive after it; no owner environment was used):

| Operation (`--offline --no-python-downloads --no-config`) | Project | `UV_PROJECT_ENVIRONMENT` | Exit |
|---|---|---|---|
| `uv lock --check` | `env/` | unset | 0 (35 packages) |
| `uv lock --check` | `env/projects/kokoro` | unset | 0 (100) |
| `uv lock --check` | `env/projects/omnivoice` | unset | 0 (91) |
| `uv sync --locked --dry-run --no-dev` | `env/` | `<scratch>/.venv` | 0 (29 installs, edge-tts 7.3.1) |
| `uv sync --locked --dry-run --group dev` | `env/` | `<scratch>/.venv` | 0 (34, pytest 9.1.1) |
| `uv sync --locked --dry-run --no-dev` | `env/projects/kokoro` | `<scratch>/.venv-engines/kokoro` | 0 (99, kokoro 0.9.4, torch 2.6.0) |
| `uv sync --locked --dry-run --no-dev` | `env/projects/omnivoice` | `<scratch>/.venv-engines/omnivoice` | 0 (88, omnivoice 0.2.1, torch 2.8.0+cu128) |

Each project resolves independently, the locks were byte-identical afterwards, and no environment, `env/.venv` or
engine-project `.venv` was created. Controls (before the move): without `UV_PROJECT_ENVIRONMENT` uv would create
`<project>/.venv`, which is why every call sets it; editing the Kokoro manifest fails only the Kokoro check (exit 1);
a parent that declared `[tool.uv.workspace]` would change how a nested project is read (Kokoro check exit 1), and the base
project declares none. Nothing was installed, downloaded or re-locked, and no uv operation touched an owner environment.
Evidence: `files/dev-work/p03a/evidence/discovery-*.txt` (ignored; the commands and results are above).

**§8.3 question 2.** `lock_identity` is `{pyproject_sha256, uv_lock_sha256, uv}`: the CRLF-normalised bytes of the two
files and the uv version, with no path. `engine_env.requirements_fingerprint` hashes contents only. So no identity input
changed and no receipt is trusted or invalidated because a manifest moved; trust still needs the external ownership
record and the folder's filesystem identity. `test_env_paths.py` holds a case per project that the identity depends on the
two files alone. The only intentional text change is the optional-setup consent source strings above. No ownership record,
receipt or owner environment was read, written or invalidated.

**Verification.** Evidence kinds: native Windows direct pytest and gate; isolated scratch uv; no native macOS, so every
macOS statement is path-construction simulation (`PurePosixPath`) and the darwin skip rules.
- New `files/tests/test_env_paths.py`: 61 tests (collected ids listed in `coverage.json`): stdlib-only import under
  `-I -S`, no app import, Windows and POSIX path construction, bad engine names, the three real projects, no duplicate at
  a retired place, the AST single-source guard, the 3×3 project and environment pairing, refusal of an engine environment
  without its project, missing, directory and linked manifests, `env/` and `env/projects` junction or symlink refusal,
  content-only identity, the developer passthrough, and cleanup protection.
- 26 existing test files and 4 gate files were updated to the new places with no assertion weakened; the three guard
  tests that forbid application imports (`registry`, the pre-venv planning path, the packager) now allow only
  `shared.env_paths`, and name it. One test's expectation (`--project` is `env/`) changed.
- Collection **15,797** (15,732 before; +61 new, +4 parametrized cases). `inventory.py check`: 0 problems, 269 features;
  the three coverage ids that named old places were renamed; 31 older dead ids in `coverage.json` (Qwen3 and the
  OmniVoice layout history) are not P03-A's and were left.
- Direct pytest, 123 affected modules, on `43a2a4e`: 5,198 passed, 493 skipped, 38 failed. All 38 are
  `test_omnivoice_synth.py`: the owner's v0.8.2 copy held the machine-wide OmniVoice model lock during the whole session
  (a conversion running from `Desktop/AudiobookTool-Windows-v0.8.2`). With a private guard name from a scratch plugin
  (no repository change, the owner's mutex untouched) that module is 93 passed, 7 skipped. That second result is an
  isolated check, not a gate. Release packaging, installer, stage-0, archived-path, macOS p5 and coverage modules pass.
- Gate focused (the affected setup, installation, packaging and engine-setup features plus 19 whole modules):
  `2026-12-06_005612_focused_7297` on `43a2a4e` **PASS**: 3,015 passed, 123 skipped, 549 scope items executed, 0
  withheld, tree unchanged, 4 obligations pending (three native journeys, one owner check).
- Gate quick on the documents commit `96690dd`: `2026-12-06_014133_quick_49b3` **FAIL** on `doc-links` only: in this
  working tree `Briefing.md` links to `files/plans/ACT-v0.8.2-Phase9A-Review.md` and `ACT-v0.8.2-Application-Closeout.md`,
  two of the owner's unstaged deletions (both are in the committed tree), the same failure as P02-D's quick run. The other
  checks passed, among them `deps` (3 uv projects exactly pinned, every lock matches its project: `uv lock --check`,
  offline, on the real `env/` manifests), `coverage-inventory` and `tree`.
- Release: both archives built from the committed state into an ignored scratch folder (174 members each; the six
  manifests under `env/`, none at a retired place, no environment member) and the extraction was used for the post-move
  uv checks.

**Defects found and corrected.** `kokoro_env.py` iterated `env_paths.PROJECT_FILES` without importing it (found by the
first affected run, fixed before the commit). The first affected run also hung once for hours with no CPU (the process was
stopped; a verbose rerun completed, cause not found). Three guard tests and one expectation needed the intentional
changes above; `coverage.json` ids and the two READMEs followed.

**Deviations and assumptions.** (1) `release.py` now imports `shared.env_paths` (stdlib only), a deliberate exception to
"the packager imports only the registry", recorded in its test. (2) Comments inside the three `pyproject.toml` files and
the `purpose` text of `scripts/tts/omnivoice_manifest.json` still name the old paths; editing them would change bytes or
the model source identity, so they are stale text only. (3) Stage 0 and the launchers hold no manifest reference and were
not changed. (4) `.gitignore` and `AGENTS.md` were not changed. (5) The owner's `Setup_and_Run` repair dialog was open at
the start (its canonical `.venv` is refused since P02-B-R2); the owner closed it; nothing was changed.

**Not moved (unchanged until their checkpoints).** `.venv`, `.venv-engines/<engine>`, `files/runtime-data/uv` (uv,
managed Python, mirror, scratch, confined home), `files/runtime-data/uvc` (cache), ownership records, runtime data, the
stage-0 scripts and launchers, `scripts/`, `files/tests/`, `src/`.

**Not run.** Full gate; native macOS; GUI journeys; real engine installs, downloads or synthesis; MP3/M4B workloads; the
quick gate before the documents commit.

**Performance.** No measurement. The change adds one tiny standard-library import (`env_paths`) to modules that were
already loaded and no scan, process or network step; no startup claim is made.

**Owner resources.** Not touched: `.venv`, `.venv-engines`, nested and retired engine environments, the Qwen3 and
Chatterbox models and environments, ownership records, managed Python and uv, caches, locks, settings, outputs, the
Reverend Insanity reference dataset, `.gitignore`, deleted documentation, untracked files and `project-status.py`. The
owner's running v0.8.2 app and its worker processes were never stopped. Scratch: `files/dev-work/p03a` (ignored,
about 25 MB, partly removed at closeout); compact evidence extracted into this section and the Handoff.

**Carried obligations (unchanged, recorded):** D-90-5 (AGENTS.md amendment, owner approval pending), D-90-6 (sealed e12e
test, owner approval pending), the missing `num2words` oracle, the Windows Kokoro Low-integrity journey limitation,
native macOS engine ownership verification, the corrected Mac record-folder regression and the Windows-only open-handle
rule, native macOS detached-process cleanup, ACT72-082, real-engine test reachability (including the obsolete OmniVoice
developer-tool project and environment path), real engine installs and synthesis at P03-D, P08 and P09, the Windows
startup performance qualification, the released-v0.8.2 macOS baseline, path-length remeasurement in later P03, the Mac
bootstrap exit delay and the Windows path-limit inconsistency, D-90-3, the deferred M4B duration guard review, and the
README release reconciliation at P09.

### 16.30 Next action — STOP for review (reviewed: P03-A QUALIFIED PASS / ACCEPTED; P03-B assigned and done, 16.31)

STOP for the planning/review agent's independent review of P03-A. P03-B (stage 0 and launchers, then managed Python, uv
and the cache) and P03-C (environments) are not started; P03-B can begin once P03-A is accepted, because every place it
moves already comes from `env_paths.py` and the stage-0 scripts are untouched.

### 16.31 P03-B outcome — stage-0 tooling and launcher consolidation (DONE 2026-12-06, HOME-PC, Claude Code)

Recorded from the P03-B assignment (2026-12-06): P03-A **QUALIFIED PASS / ACCEPTED** (independent review); P00, P01, P02
and P03-A accepted; P03 25%; overall accepted milestone progress **30%**. Historical verdicts are kept: the P01 and P02-A
full gates remain FAIL; the P03-A focused gate `2026-12-06_005612_focused_7297` remains PASS; its direct affected-area run
remains FAIL (38 `test_omnivoice_synth.py` failures under the machine-wide OmniVoice guard held by the owner's v0.8.2
conversion; 93 passed and 7 skipped with a private guard name, an isolated check, not a gate); its quick gate remains FAIL
on owner-local documentation links.

Start `eb8dd6b` (the expected HEAD, equal to `origin/0.9.0`). Code commit `d9bceb9`, test-fixture commit `9afd0f9`, plus
documents commits; pushed to `origin/0.9.0`.

**Tooling places (all from `scripts/shared/env_paths.py`).**

| What | Before (unused now, left as it is) | P03-B |
|---|---|---|
| pinned uv 0.13.10 | `files/runtime-data/uv/uv(.exe)` | `env/uv/uv(.exe)` |
| uv's confined home, per-operation scratch | `files/runtime-data/uv/home`, `…/uv/t` | `env/uv/home`, `env/uv/t` |
| managed CPython 3.12.15 (`UV_PYTHON_INSTALL_DIR`) | `files/runtime-data/uv/python` | `env/python` |
| uv package cache (`UV_CACHE_DIR`) | `files/runtime-data/uvc` | `env/cache/uv` |
| verified interpreter archive (uv `--mirror`) | `files/runtime-data/uv/mirror` | `env/cache/mirror` |

New authority names: `PYTHON_INSTALL`, `UV_HOME`, `CACHE`, `PACKAGE_CACHE`, `MIRROR`, `SCRATCH`, `CONFINED`,
`GENERATED_TOOLING`, `TOOLING_FOLDERS`, `cache_root()`, `tooling_folders()`. `env_paths.runtime_dir` and its
`uv_runner` alias (no caller) were removed. The environments (`.venv`, `.venv-engines/<engine>`), replacement transaction
folders, ownership records, models, settings, logs, locks and receipts did not move (P03-C).

**Cache and mirror: the one refinement (§11 item 6).** The approved layout put the mirror inside `env/cache`. Experiment
(pinned uv 0.13.10, offline, `--no-config`, a scratch cache; no owner cache touched): with `UV_CACHE_DIR=<c>` and a
sentinel at `<c>/mirror/20261009/x.tar.gz`, `uv cache prune` reported "Removed 1 file (9B)" and the mirror was gone; with
`UV_CACHE_DIR=<c>/uv`, prune, `uv cache clean torch numpy` and a second prune (which did remove an unknown bucket inside
`<c>/uv`) left `<c>/mirror` and another sibling byte-identical. ACT prunes after every successful base sync, so the mirror
must not be inside uv's cache folder. Smallest fix: the package cache is `env/cache/uv` and the mirror `env/cache/mirror`,
siblings under `env/cache`; no duplicate cache or mirror, no fallback. `cache_clean_command` still refuses an empty
package list (never the whole cache). Evidence: `files/dev-work/p03b/ev/cache-prune.txt` (ignored).

**Python consumers.** `uv_runner` delegates every place to `env_paths` (unchanged delegation); new
`uv_runner.tooling_problem(root)`: `Operation.__enter__` (every uv process of the app, the setup, the engine installers and
the developer commands) now refuses with `TargetRefused` **before creating anything** when `env/`, `env/python`, `env/uv`,
`env/uv/t`, `env/uv/home`, `env/cache`, `env/cache/uv` or `env/cache/mirror` is a link (it used to create the scratch
folder first and check after). `bootstrap.APP_PYTHON`, `app_python.managed`, `cleanup_state.APP_BASE_PYTHON_PARTS`,
`optional_setup_protocol.app_python` (the macOS interpreter-chain check), `engine_env`, `kokoro_env`, the OmniVoice units
and `optional_setup_acquire` follow through the resolver with no edit beyond comments: the macOS chain now ends at
`env/python/<key>/bin/python3.12` while `.venv/bin` stays until P03-C (path construction and AST checks only; native macOS
at P03-D). Exact version, `BUILD` and `sys.version` identity checks are unchanged. The gate's first-run journey helper
(`MANAGED_PYTHON_ROOT`) follows.

**Windows stage 0 and launcher.** `bootstrap_host.ps1`: `$UvHome=env\uv`, `$PyInstallDir=env\python`,
`$CacheDir=env\cache\uv`, `$MirrorDir=env\cache\mirror`; `Get-LinkedPart` checks `files`, `files\temp`,
`files\temp\bootstrap`, `env`, `env\cache`, `env\cache\uv`, `env\cache\mirror`, `env\cache\mirror\20261009` (new: the folder
the archive is written into), `env\uv`, `env\uv\uv.exe`, `env\uv\t`, `env\uv\home`, `env\python`, the pinned folder, its
`python.exe` and `-OutFile`. `bootstrap_host_fallback.cmd`: the same variables (`UVHOME`, `PYINSTALL`, `CACHEDIR`,
`MIRROR`); it has no link check of its own because the launcher's runs before either stage 0, over the same list plus the
result file. `Setup_and_Run-audiobook-creation-tool.bat`: `APP_PY_HOME=env\python\cpython-3.12.15-windows-x86_64-none`;
the healthy path checks `env`, `env\python`, the pinned folder, its `python.exe` and `BUILD` (the old `files…uv` ancestors
are no longer on the way); still cmd only, no PowerShell, no new process. Pins, URLs, sizes, SHA-256, `BUILD`,
`sys.version`, consent, verified reuse, verify-before-use, exit codes 0/2/3, the hidden-console handoff and containment are
unchanged. Messages name `env\uv` / `env\python` / "its env folder".

**macOS stage 0 and launcher.** `bootstrap_host_macos.sh`: `ENV_DIR`, `UV_HOME=env/uv`, `PY_INSTALL=env/python`,
`CACHE_ROOT=env/cache`, `UV_CACHE=env/cache/uv`, `MIRROR=env/cache/mirror`; `linked_part` the same places as Windows (with
`uv`, `bin` and `bin/python3.12`); `UV_CACHE_DIR="$UV_CACHE"`; staging and stale-leftover recovery stay inside
`env/uv` and `files/temp/bootstrap`. `Setup_and_Run-audiobook-creation-tool.command`:
`MANAGED_HOME=env/python/cpython-3.12.15-macos-aarch64-none`; the healthy path checks `env`, `env/python`, the pinned folder,
`bin`, `python3.12` and `BUILD`; the first-run list matches stage 0 plus the result file. bash 3.2 constructs unchanged;
`bash -n` passes for both files (Git Bash 5.2 on HOME-PC; not a native run). Translocation, the detached launch, Terminal
closure, uv's interpreter link and supervision are untouched.

**§8.3 question 4 — the selected interpreter.** Kept at `files/temp/bootstrap/selected-python.txt` (no reason to move it).
Windows writes `env\python\cpython-3.12.15-windows-x86_64-none\python.exe`, relative to the app folder in ASCII, which the
launcher runs from that folder (verified natively below, through PowerShell and through the CMD fallback). macOS writes the
absolute `<app>/env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12` (`REPO` is `pwd -P`), which the `.command`
reads and runs (static and simulated only).

**§8.3 question 5.** `optional_setup_protocol._venv_link_problem` follows `app_python.managed` (now under `env/python`)
and still hardcodes `.venv/bin` through `env_paths.base_env`, which P03-C moves. No code change was needed; native macOS
confirmation at P03-D.

**§8.3 question 3 — path depth (P03-B part).** Measured on a disposable Windows install made by the real stage 0 (below):
the deepest file under `env\python` is 145 characters below the app folder
(`env\python\cpython-3.12.15-windows-x86_64-none\Lib\site-packages\pip\_internal\resolution\resolvelib\__pycache__\found_candidates.cpython-312.pyc`),
against 164 measured at the old place. The package cache prefix is 10 characters shorter (`env\cache\uv\` vs
`files\runtime-data\uvc\`; arithmetic only: 171 measured before, so about 161; nothing in the app's Python opens it), the
scratch 15 shorter, the mirror 12. `bootstrap.DEEPEST_FILE_CHARS` (172) and `DEEPEST_NATIVE_LIBRARY_CHARS` (136) and
OmniVoice's (176/140) are set by the environments, which did not move: unchanged. Their re-measurement and README's
path-length section belong to P03-C/P03-D.

**Ignore rules.** `.gitignore` gains `/env/python/`, `/env/uv/`, `/env/cache/` (never `env/` itself). The owner's unstaged
hunk (the `files/livid-lady-test-files/` lines) was not staged, committed or reverted: the commit's `.gitignore` is HEAD
plus only these five lines (staged from a separate blob). The six manifests and locks stay tracked and unignored (test).

**Packaging.** The closed allowlist is unchanged; `release.py` needed no change (it never walks `env/`, and ignored files
cannot be in a commit). Tests: every member under `env/` is one of the six files, none under `env/python/`, `env/uv/` or
`env/cache/`, none under `runtime-data/`. Release and installer tests on the committed `d9bceb9`: 272 passed (with
`test_env_tooling.py`).

**Manifests and locks.** Unchanged blobs from `eb8dd6b` to `d9bceb9`; SHA-256 of the blob bytes equal P03-A's table
(`7b2202a0…`, `687c5af1…`, `7ef09846…`, `ec2efdb1…`, `c020f2f7…`, `e7853716…`).

**Developer passthrough (bounded review of P03-A's `--engine`).** The project and the environment both come from one
validated key (registry), so it cannot pair an unrelated project with an environment; `--project`/`--directory` stay
refused. Confirmed defect: it did not check its target, so `uv --engine kokoro -- sync` would have run uv through a linked
`.venv-engines` (or `.venv`) into somebody else's folder. Fix: `_main` calls `uv_runner.check_target` before running and
exits 2 with "Refused: …" (tests: three link cases and a missing lock). Not changed (flagged, Minor): an unknown or
non-engine `--engine` value ends in a Python traceback instead of a message (fails closed; nothing runs). Ownership records
are not consulted for this explicit developer command (as for the base since v0.8.2). Arbitrary uv subcommands were not
audited (out of scope). No passthrough command was run against the canonical environments.

**Verification.** Evidence kinds: native Windows (pytest, gate, real stage 0 in disposable copies); simulated or static
(macOS paths, shell text, `bash -n`); NOT RUN (native macOS, full gate, real engine installs, synthesis).
- New `files/tests/test_env_tooling.py`, 34 tests: the authority's places and the sibling cache/mirror; every uv setting a
  process receives; no application module, stage 0 or launcher names an earlier version's tool place in code; the exact
  link-check lists of PowerShell stage 0, the BAT (fast path and first run), macOS stage 0 and the `.command` (fast path and
  first run), each derived from the authority; the variables each stage 0 uses; the pins (exact values) held by all of
  them; the selected-interpreter convention on both platforms; a uv operation refusing each of eight linked tooling
  folders with the foreign sentinel unchanged, and its own scratch made and removed otherwise; the pinned uv through a
  linked `env/uv` refused; the passthrough; the ignore rules; release members.
- Updated with no assertion weakened: `test_env_paths`, `test_uv_provisioning`, `test_bootstrap_host`,
  `test_bootstrap_host_macos`, `test_venv_recovery` (new `env-folder` junction case), `test_bootstrap_python_selection`,
  `test_venv_integrity` (adds the earlier managed place as refused), `test_macos_p5_first_run_choices` (likewise),
  `test_omnivoice_reference`, `test_release_packaging`, `test_macos_foundation`, `engine_test_support`; docstrings in
  `test_tk_proof`, `test_first_run_contract`, `test_cleanup_worker`. The session guard (`conftest.py`) now watches the
  real `env/uv` and `env/cache` (they left `files/runtime-data`, which it watched); `env/python` is not watched yet (once
  the developer environment runs on it its first-import bytecode needs the same excusal: P03-D).
- Mutation check with a control (`files/dev-work/p03b/ev/mutants.txt`): control 90 passed; nine mutants (mirror inside the
  cache, a dropped PowerShell/BAT/bash/`.command` link place, the CMD cache at the mirror's parent, the old result path, no
  tooling check in `Operation`, no passthrough target check) each failed 1-9 tests; the tree was restored byte for byte.
- Collection **15,832** (15,797 + 34 + 1). `inventory.py check`: 0 problems, 269 features (`runtime_dir` dropped from
  `ACT.SETUP.APP-PYTHON`; 35 new coverage ids; contracts updated). The darwin rule `windows-launch-layout` names the new
  Windows-only id (max 27).
- Direct pytest on the affected modules (one bounded rerun after the fixes): 1,021 passed, 41 skipped; meta and coverage
  modules 370 passed; release and installer on the commit 272 passed.
- `test_verification_gate_contract.py`: the first run had 56 failures and 28 errors, all "No module named expat":
  Smart App Control (enforcing on HOME-PC) transiently refused `pyexpat.pyd` of the interpreter the developer `.venv` runs
  on (CodeIntegrity events at the time; the byte-identical file in the fresh `env\python` install loaded). Minutes later
  the same import succeeded three times and the module passed whole (313 passed). Environmental (class D), no repository
  change. The application imports no XML parser.
- Gate focused (installation/tooling: `ACT.SETUP.APP-PYTHON`, `LAUNCH`, `DEPENDENCY-LOCK`, `PACKAGING`, `FIRST-RUN`,
  `VENV-REPAIR`, `REPAIR` plus 21 modules) on `d9bceb9`: `2026-12-06_123357_focused_a11a` **FAIL** on `skips` only: pytest 1,817 passed, 84 skipped, 0 failed (1,901
  collected), every one of 480 requested scope items executed, cleanup, error mode and tree PASS, `coverage-inventory`
  PASS, 3 obligations pending (two native first-run journeys, one owner check). The unexpected skip is
  `test_tk_proof.py::test_stage_zero_rejects_a_python_whose_tk_cannot_initialise`: it copies the checkout's own pinned uv
  and managed Python, which now come from `env/`, which this checkout has not got until P03-D (class D, an environment
  limitation; no skip rule was added and nothing falls back to the old place). Run against the real stage-0 install in
  `dist/p3a` through a scratch plugin (no repository change) it exposed a fixture defect (below); after the fix it
  passed (`files/dev-work/p03b/ev/tk-proof-isolated.txt`). The gate was not rerun: it would skip the same test here.
- Bounded affected rerun after the fixture fixes (`9afd0f9`): every module using the stand-ins (17) plus `test_tk_proof`:
  1,303 passed, 102 skipped; a sweep of the 11 remaining modules that name the tooling layout: 409 passed, 15 skipped; a
  further 12 setup and engine modules: 958 passed before the second fix, its one failure the defect below.
- Native Windows, real stage 0 in disposable copies under ignored `dist/` (each seeded with read-only copies of the
  verified uv.exe and Python archive this machine already held; nothing downloaded; a stub `bootstrap.py` recording its
  interpreter; `files/dev-work/p03b/ev/native-stage0.txt`): first run through the real BAT → link checks → PowerShell
  stage 0 (no question, no download: verified local archive reused) → uv installed `env\python` (3.1 s) → result
  `env\python\cpython-3.12.15-windows-x86_64-none\python.exe` → bootstrap ran on exactly that interpreter; uv's minor-version
  junction present; `env\cache\{mirror,uv}`, `env\uv\{t,uv.exe}` only; nothing under `files\runtime-data`. Warm fast path
  ×10: exit 0, `--venv-check` and `--launch-only` on `env\python`'s interpreter, no PowerShell. Stage 0 rerun on the healthy
  install: exit 0, no install. CMD fallback alone: exit 0 (2.9 s), the same relative result, its interpreter reports the
  pinned `sys.version`. A junction at `env\cache`: the launcher refused (exit 1) before stage 0, stage 0 itself refused
  (exit 3), the foreign folder unchanged. The historical uv.exe and archive were unchanged (hash and mtime).

**Performance.** Warm Windows fast path, interleaved A/B in disposable copies with the same stub and interpreter bytes
(n=20 each): HEAD's launcher (`files\runtime-data\uv\python`) median 107 ms (mean 108), P03-B's (`env\python`) median
104 ms (mean 108): no measurable change (the healthy path checks five places instead of seven). Only the launcher plus two
interpreter starts were measured, not the real bootstrap or the window; no comparative startup claim beyond that. The
P02-B-R2 +60 ms Windows startup qualification and the macOS bootstrap-exit delay are carried.

**Defects found and corrected.** (1) Confirmed: the developer passthrough did not check its target (above). (2) The uv
scratch was created before its link check (now refused first). (3) Stage 0 did not check the archive's build folder
(`mirror\20261009`) for a link (now does, everywhere). All with tests. (4) Test fixture: the real stage-0 Tk test
copied `uv.exe` into a folder it never made (uv and the Python no longer share one); it would have failed on any checkout
with `env/` tooling. (5) Test fixture: the optional-setup sandbox had `files/runtime-data` only through the old stand-in
path, so a refused install's exchange parents showed as a change. Both fixed in `9afd0f9`, no production change.

**Deviations.** The sibling cache/mirror split (`env/cache/uv`, `env/cache/mirror`) refines the approved `env/cache/`
(both stay in it). `GATE.md` notes that the canonical checkout's quick-gate `deps` check reports the pinned uv missing
until P03-D builds `env/uv` (it never falls back to the old uv).

**Historical resources (preserved, unused).** `files/runtime-data/uv`, `uvc` and `python`, `.venv`, `.venv-engines`, the
nested environments, models and locks were not moved, adopted, renamed, changed or deleted (D-90-3 not approved). The
disposable copies only read the uv.exe and archive.

**Not run.** Full gate; quick gate (its `deps` check needs `env/uv`, absent here until P03-D); native macOS; GUI journeys;
real engine installs, downloads or synthesis; OmniVoice synthesis tests (the owner's v0.8.2 app was running).

**Owner resources.** The owner's running v0.8.2 app and its processes were never stopped or inspected; its OmniVoice guard
was not touched. Not touched: settings, outputs, models, the Reverend Insanity reference dataset, `files/run-temp/`,
`scripts/project-status.py`, the owner's deleted plans and release-history files, the `.gitignore` hunk.

**Carried obligations.** Everything listed at the end of 16.29, plus: native macOS stage 0 and `.command` on the `env/`
places, the session guard for `env/python`, the `--engine` traceback (Minor), and the canonical checkout's `env/` tooling
(P03-D, with consent).

### 16.32 Next action — STOP for review (reviewed: P03-B FAIL / HOLD on P03-B-F01; P03-B-R1 done, 16.33)

STOP for the planning/review agent's independent review of P03-B. P03-C (environments into `env/`, transaction folders,
`check_target`, the macOS chain's `.venv/bin`, long-path re-measurement) and P03-D are not started. P03-C can begin once
P03-B is accepted: every place it moves already comes from `env_paths.py`, and the tooling it depends on is in place.

### 16.33 P03-B-R1 outcome — macOS stage-0 export correction (DONE 2026-12-06, HOME-PC, Claude Code)

Recorded from the P03-B-R1 assignment (2026-12-06): the independent review of P03-B through GitHub returned **FAIL /
HOLD** pending one confirmed production correction (P03-B-F01, HIGH); P03-B is substantially implemented but not
accepted; P03-A remains accepted. The P03-B focused gate `2026-12-06_123357_focused_a11a` keeps its **FAIL** verdict
(unexpected skip only; 1,817 passed, 0 failed). The review counted **42** unique changed files between `eb8dd6b` and
`3b9cb32`; P03-B's completion report said 44 (a reporting error; `git diff --name-only eb8dd6b 3b9cb32` lists 42).

Start `3b9cb32` (equal to `origin/0.9.0`). Fix and test commit `8d77261`, plus a documents commit; pushed to
`origin/0.9.0`.

**P03-B-F01 (HIGH, confirmed, introduced by P03-B).** In `scripts/shared/bootstrap_host_macos.sh`, the export before
`uv python install` read `UV_CACHE_DIR="$UV_CACHE"UV_PYTHON_INSTALL_DIR="$PY_INSTALL"` — no space between the two
assignments (at `eb8dd6b` the line had one; P03-B's path edit dropped it). Bash joins adjacent quoted and unquoted text into
one word, so this was a single assignment: `UV_CACHE_DIR` received `<cache>UV_PYTHON_INSTALL_DIR=<python>` and
`UV_PYTHON_INSTALL_DIR` was never set. Stage 0 unsets every inherited `UV_*` first, so nothing outside could supply it:
on a Mac, uv would have used a malformed cache folder and installed the managed Python into its default user location
instead of `env/python`, so the first run (and a repair) could not have produced the interpreter stage 0 then verifies.
- *Why `bash -n` passed:* the statement is valid syntax; it just means something else.
- *Why the test passed:* `test_the_launchers_and_stage_zeros_name_the_authority_s_variables[darwin]` checked the two
  substrings `UV_CACHE_DIR="$UV_CACHE"` and `UV_PYTHON_INSTALL_DIR="$PY_INSTALL"` independently; both occur inside the
  joined word.

**Correction.** One character: the space is restored. The rest of the export block was checked word by word (no other
joined assignment); the matching Windows assignments (`bootstrap_host.ps1` hashtable entries, the CMD fallback's separate
`set` lines) were checked and left unchanged. Pins, places, hashes, consent, link checks and launcher behaviour unchanged;
the cache and mirror stay siblings (`env/cache/uv`, `env/cache/mirror`).

**Regression tests (`files/tests/test_env_tooling.py`).**
- Portable, no shell needed: `test_the_macos_stage_zero_exports_each_uv_setting_as_its_own_assignment` joins the export's
  line continuations, splits it into words by POSIX quoting rules (`shlex`, standard library), and requires every word to
  be one `NAME=value` with the exact expected map of all 18 settings, no name twice and no value containing another
  setting's `NAME=`. The joined word fails it (the `UV_CACHE_DIR` value is wrong and `UV_PYTHON_INSTALL_DIR` is missing).
  The two substring checks in the darwin case of the existing test are replaced by the same exact-assignment lookup.
- Behavioural: `test_the_macos_stage_zero_export_reaches_a_child_process_with_each_value_intact` has a real bash evaluate
  the published statement in isolation (fixture places with spaces, `/app folder/...`; inherited `UV_*` removed; no
  stage 0, no uv, nothing downloaded), then `exec`s a child bash that reports each setting; `UV_CACHE_DIR` must be exactly
  the cache, `UV_PYTHON_INSTALL_DIR` exactly the Python place, and all 18 must match. It uses the same working-bash search
  as `test_release_packaging` (Git for Windows' bash first, never the WSL stub) and skips only where no bash runs, so the
  portable test above never depends on bash being installed.
- Two coverage ids added (`ACT.SETUP.APP-PYTHON` area, beside the test they extend); no skip rule, no exemption.

**Verification (native Windows; bash = Git for Windows 5.2, not a Mac).**
- Red first, against the published defective line: the darwin case of the existing test, the portable test and the
  behavioural test failed (bash reported `UV_CACHE_DIR=/app folder/env/cache/uvUV_PYTHON_INSTALL_DIR=/app folder/env/python`);
  the win32 case passed. After the fix: 4 passed (`files/dev-work/p03b/ev/r1-red-before.txt`, `r1-green-after.txt`).
- Mutation check with a control (`files/dev-work/p03b/ev/r1-mutation.txt`): control 4 passed; the separator removed again
  3 failed; another pair joined (`UV_TOOL_DIR`+`UV_TOOL_BIN_DIR`) 2 failed; the script restored byte for byte (SHA-256
  checked) to the corrected code.
- `bash -n` on the corrected script: OK (syntax only; the semantic proof is the behavioural test).
- Bounded direct run: `test_env_tooling.py` (36 passed, 0 skipped), `test_bootstrap_host_macos.py`,
  `test_macos_foundation.py`, `test_venv_recovery.py`: 405 passed, 42 skipped (all existing Windows-host skips: native
  macOS only, POSIX process probe, symbolic-link privilege, not-downloaded archives). Collection **15,834** (15,832 + 2).
  `inventory.py check`: 0 problems, 269 features. Manifests and locks unchanged.
- Not run (as assigned): native macOS, the full gate, a repeat focused gate (it would skip the same Tk test here), release
  builds, stage-0 installs, performance.

**Owner resources.** As in 16.31: the running v0.8.2 app, its OmniVoice guard, historical tooling, environments, models,
settings, outputs, the Reverend Insanity dataset, the owner's deletions, untracked files and `.gitignore` hunk untouched.

**Carried.** All of 16.31's carried items. Native macOS stage-0 and `.command` acceptance remains owed at P03-D; this
correction is proved on Windows by bash itself and by text, not on a Mac.

### 16.34 Next action — STOP for review (reviewed: P03-B-R1 PASS / ACCEPTED, P03-B QUALIFIED PASS / ACCEPTED; P03-C assigned and done, 16.35)

STOP for the planning/review agent's independent review of P03-B-R1. P03-B is not marked accepted here. P03-C and P03-D are
not started; P03-C can begin once P03-B is independently accepted.

### 16.35 P03-C outcome — generated environments into `env/` (DONE 2026-12-06, HOME-PC, Claude Code)

Recorded from the P03-C assignment (2026-12-06): P03-B-R1 **PASS / ACCEPTED** (P03-B-F01 resolved); P03-B **QUALIFIED
PASS / ACCEPTED**; P03-A accepted; accepted P03 progress 50%; overall accepted milestone progress 30%. The P03-B focused
gate `2026-12-06_123357_focused_a11a` keeps its **FAIL** verdict; reported local test execution remains agent-reported;
native macOS acceptance is owed at P03-D. P03-C authorized; P03-D not authorized.

Start `185c5e6`. One code-and-tests commit plus a documents commit, pushed to `origin/0.9.0`.

**Places (path authority only: nothing was moved, adopted, rebuilt or deleted on disk).** `env_paths.BASE_ENV` is
`env/.venv` and `env_paths.ENGINE_ENVS` `env/.venv-engines` (Kokoro and OmniVoice below it); the base repair's transaction
folders follow the environment (`env/.venv.candidate-<token>`, `env/.venv.replaced`, `env/.venv.discarded`). Bootstrap,
`uv_runner.check_target`, `engine_env`, `kokoro_env`, the registry, the OmniVoice runtime and setup, maintenance, optional
setup, cleanup and preferences read them from `env_paths` (still standard library only, paths only; no generic framework).
The top-level `.venv`, `.venv-engines` and their transaction folders are no longer valid targets and are never recovered,
cleaned, adopted or migrated. The tooling layout (`env/python`, `env/uv`, `env/uv/t`, `env/uv/home`, `env/cache/uv`,
`env/cache/mirror`) and every pin are unchanged.

**Ownership and recovery.** The records stay where they are (`files/runtime-data/base-environment.json`,
`files/runtime-data/<engine>/environment.json`) and nothing rewrites them. The base record's `root` is still the folder the
environment stands in, now `<app>/env`, so a record written before P03-C (root `<app>`) reads as a moved installation's:
never evidence, recovery acts on nothing, and only this copy's own new environment replaces it (the existing moved-copy
contract). An engine record names the registry place, so one naming `.venv-engines/<engine>` is a moved engine's: refused
and never removed. The canonical HOME-PC checkout has none of these records. *Found by design analysis and fixed before
commit:* the engine lease, the identity anchor and the link check were anchored at the environment's parent folder; under
`env/` that would have moved the locks every install, repair and OmniVoice user of the copy shares to
`env/files/runtime-data/locks`. They are anchored at the app folder; `env` reached through a link makes
`directory_identity` answer nothing and stops `create` before it reserves anything (new message).

**Cleanup.** Clear Downloaded Data's environment item targets exactly `env/.venv`. `env` itself, `env/pyproject.toml`,
`env/uv.lock`, `env/projects`, `env/python`, `env/uv`, `env/cache` and `env/.venv-engines` are protected
(`maintenance.PROTECTED_RELATIVE`); the catalogue stays the closed four items; Remove Earlier-Version Files stays retired.

**Launchers.** The `.bat` goes to first-run setup unless `env\.venv\Scripts\python.exe` exists; the `.command` looks for
`env/.venv/bin/python`. Native BAT copies: only an earlier top-level `.venv` → first-run setup; `env\.venv` → this copy's
check and repair route; `env` reached through a junction → refused.

**Windows path depth: provisional, not measured.** The constants carry exactly the four characters of `env\`: base
`DEEPEST_FILE_CHARS` 176 (was 172) and `DEEPEST_NATIVE_LIBRARY_CHARS` 140 (136); OmniVoice 180/144 (176/140), in
`bootstrap`, `long_paths` and `omnivoice_runtime`; folder limits base 83/119 (87/123) and OmniVoice 79/115 (83/119); UTF-16
counting unchanged. A read-only cross-check of the historical environments already on HOME-PC, with `env\` prefixed: Kokoro
170/139, OmniVoice (its earlier nested place has the same length) 173/140, the base repair's transaction folders at most
170: all within. Consequence: a copy extracted twice into Downloads
(`C:\Users\JohnSmith\Downloads\AudiobookTool-Windows-v0.7.0\AudiobookTool-Windows-v0.7.0`, 86 characters) now needs
Windows long paths, which the first-run window offers. README's table carries the new limits with a provisional note.
**P03-D must re-measure on a fresh install at the new places and replace these numbers.**

**Developer paths and guards.** `.gitignore` adds `/env/.venv/`, `/env/.venv-engines/`, `/env/.venv.candidate-*/`,
`/env/.venv.replaced*/` and `/env/.venv.discarded*/` (never `env/` itself; the top-level rules stay for earlier folders).
The test session guard watches `env`, the base environment's marker, stamp, receipt and proofs and the engines' markers and
receipts at their `env/` places, and `env/python` (excusing only the managed interpreter's own standard-library bytecode
below `Lib`, by its own cache tag); `env` is a production write root. A new autouse guard fails any test that takes the
real checkout's environment lease (it found fixtures that pointed only `VENV_DIR` at a temporary folder). The release
allowlist is unchanged and closed. Gate helpers and journeys follow the new places; nothing of D-90-1 retired.

**Verification (HOME-PC, Windows; agent-reported).**
- New `files/tests/test_env_environments.py` (76 tests): the path contract, both launchers (static, and the real `.bat`
  natively), project pairing, earlier, nearby and linked places refused, create, record, recovery and full replacement
  under `env`, earlier base and engine records, the lease anchor, cleanup targets and one real removal, ignore rules, the
  session guard and the bytecode excusal. 31 existing test modules, `conftest.py` and one helper updated (places,
  fixtures, boundary tables shifted by four); no assertion weakened, no skip rule or exemption added.
- The whole test tree on the working tree except `test_omnivoice_synth.py`: 15,169 passed, 628 skipped, 17 failed, 2 errors
  (70 min). The 16 OmniVoice cases of `test_tts_final_tail.py` were refused by the machine-wide OmniVoice guard the owner's
  running v0.8.2 conversion holds; isolated rerun of that module and `test_omnivoice_synth.py` with a private guard name:
  197 passed, 7 skipped. `test_root_lifetime.py` (2 errors) is refused by design outside a full gate. The 17th failure is
  pre-existing (below). After the last edits: the coverage meta-modules, suite isolation and the new module, 855 passed,
  1 skipped.
- Mutation check with a control (control 261 passed): 11 mutants, all caught -- the base and the engines back at the top,
  identity and `create` ignoring a linked `env`, the lease anchored under `env`, the cleanup protections removed, the old
  place in the `.bat` and the `.command`, the candidate ignore rule removed, OmniVoice's depth reverted, and the bytecode
  excusal widened to the whole interpreter. That last one survived at first and exposed a missing case (cached bytecode
  outside `Lib`), now added. Every file restored byte for byte (SHA-256).
- Collection 15,917 (15,834 + 83). `inventory.py check`: 0 problems, 269 features; 25 parametrized coverage ids renamed to
  their exact new ids; five features list the new module.
- The six manifests and locks are byte-identical to `185c5e6`; pins unchanged; `AGENTS.md` unchanged.
- Not run: the full gate (not assigned); a focused gate (it would fail again on the one unexpected skip P03-B's did, the
  real stage-0 Tk test, which needs this checkout's own `env/` tooling, absent until P03-D); the quick gate (`deps` needs
  `env/uv`); native macOS; real installs, downloads or synthesis; performance.
- Isolation note: before the lease guard existed, two early runs of the in-progress suite may have taken and released the
  real checkout's lock files in `files/runtime-data/locks`. Nothing else was written there, and the owner's v0.8.2 app is a
  separate folder.

**Pre-existing defect found, not fixed (out of scope; Minor).** `test_plan6_boundaries.py::test_the_packager_walks_exactly_one_tree_and_it_is_not_files`
pins the packager's one listing as `_tree_entries(repo_root, commit, [*named, PACKAGED_TREE])`; P03-A (`43a2a4e`) added
`*ENGINE_PROJECT_FILES` to that call, so the test has failed since then and would fail the next full gate. The packaging
itself is correct (the six files are shipped and tested); only the pin is stale.

**Owner resources.** The running v0.8.2 app and its processes were never stopped or inspected and its OmniVoice guard was
not touched. Not moved, adopted, recreated, deleted or modified: the top-level `.venv` and `.venv-engines`, the nested and
retired Qwen3 and Chatterbox environments, the historical managed Python and uv, caches, settings, logs, runtime records,
models, outputs, the Reverend Insanity reference dataset, transaction folders, `files/run-temp/`,
`scripts/project-status.py`, the owner's deleted plans and release-history files, `files/plans/archived-plans/` and the
`.gitignore` hunk.

**Carried to P03-D.** A fresh install at the `env/` places with consent (the canonical checkout rebuilt in `env/`; the old
folders left for D-90-3); the depth constants and README re-measured; native macOS (`.command`, the optional-setup chain
check on `env/.venv/bin`, stage 0); the stale packager pin above, for the planner; plus every item carried by 16.31 and
16.33.

### 16.36 Next action — STOP for review (reviewed: P03-C QUALIFIED PASS / ACCEPTED; P03-D Windows assigned and done, 16.37)

STOP for the planning/review agent's independent review of P03-C. P03-C is not self-accepted; accepted P03 progress stays
50%. P03-D is not started.

### 16.37 P03-D Windows outcome — native acceptance and canonical environment transition (DONE 2026-12-06, HOME-PC, Claude Code)

Recorded from the P03-D assignment (2026-12-06): the independent review accepted **P03-A QUALIFIED PASS**, **P03-B QUALIFIED
PASS**, **P03-B-R1 PASS** and **P03-C QUALIFIED PASS / ACCEPTED**; accepted P03 progress **75%**; overall accepted milestone
progress **30%**; the reviewer verified the remote HEAD, both P03-C commits, 85 changed files, path authority, ownership and
transactions, the lease anchor, cleanup protections, session guards, documents and protected refs; local execution counts and
resource claims stay agent-reported. P03-D Windows authorized; native macOS follows separately; P04 not authorized.

Start `f0a55c2`. Commits: `7134719` (Step B: two stale packaging pins, the `--engine` message), `f7b7eff` (measured depth
constants, developer commands on `env/.venv`), plus a documents commit. Evidence kinds are marked: **native** (real
application, real installs, real downloads on HOME-PC, Windows 11 Pro 26300, RTX 5070, SAC enforcing, long paths on),
**test** (pytest/gate), **inspection**, **reused**.

**Consent and storage (Step A).** Free 260 GB at the start; root 102 characters; long paths on (no consent needed). Sizes
read from the locks: uv + Python 62 MB, base 54 MB, Kokoro 352 MB + model 327 MB + spaCy 13 MB, OmniVoice 3,663 MB + model
3,267 MB. On Windows uv copies its cache into each environment (`link_mode="copy"`). The owner approved (2026-12-06):
everything in one throwaway copy (about 7.8 GB), then the canonical rebuild with base, dev, Kokoro and OmniVoice (about
4.1 GB, models reused); asked again before a real OmniVoice repair, the owner approved its 3.7 GB re-download. No other
download happened. The copy was removed before the canonical rebuild, so two complete installs never coexisted.

**Step B (committed `7134719`).** `test_plan6_boundaries.py::test_the_packager_walks_exactly_one_tree_and_it_is_not_files`
pins the real listing `[*named, *ENGINE_PROJECT_FILES, PACKAGED_TREE]` and the six exact `env/` files (production
unchanged). A second stale stand-in was found by running the packaging tests: `test_release_packaging.py::
test_packaged_macos_launcher_routes_bootstrap_exit_code` (2 cases) still put the base at the top-level `.venv`; it now
uses `env/.venv` (the `.command` has since P03-C). `uv_runner` passthrough: an unknown, base or retired `--engine` key
prints a sentence and exits 2 (6 new cases; nothing ran before either). The `env/python` session guard (added in P03-C)
was exercised for real on the new interpreter: every run below ended without a guard failure.

**Fresh install (Steps C and D, native, from a candidate pair built by `release.py build` from `7134719` into a scratch
dist, extracted at `dist\p3`, 110 characters).** Candidate: 174 members per ZIP; `env/` contributes exactly the six
manifests and locks, git-blob-identical to the commit; six OmniVoice reference WAVs; no environment, cache, model,
setting, test or agent file. ShellExecute of the `.bat`: the stage-0 PowerShell dialog asked before downloading uv 0.13.10
(about 16 MB) and Python 3.12.15 (about 46 MB) -- nothing was downloaded while it was open; after Yes, stage 0 finished in
about 13 s and `files\temp\bootstrap\selected-python.txt` holds `env\python\cpython-3.12.15-windows-x86_64-none\python.exe`
(relative). Layout created: `env/python` (with uv's minor-version junction), `env/uv/uv.exe`, `env/cache/uv`,
`env/cache/mirror/20261009/<archive>`. The archive kept in the mirror matches the pinned SHA-256 and size (46,352,482
bytes, checked again in the canonical checkout) and `uv.exe` the pinned program digest. The first-run window (Tk) showed
Kokoro checked and OmniVoice unchecked; Begin Setup: long paths "checked in a new process and working"; base `env/.venv`
built in about 17 s (35 resolved); the external record `files/runtime-data/base-environment.json` names root `<app>\env`,
name `.venv`, directory and interpreter identities. Review screen before any download (Kokoro 677.9 MB); Kokoro installed
and proved offline in about 2 minutes; record `files/runtime-data/kokoro/environment.json` names `env/.venv-engines/kokoro`.
The app opened (TTS panel; 20 voices: 5 Edge, 9 Kokoro, 6 OmniVoice, scrolled natively; Steffan the default); window
messages answered in under 0.3 ms; Quit left no process and no console; relaunch through the healthy fast path started no
PowerShell. All six tools opened. Narration through the real panel and file dialog, synthetic text, scratch output folder
set through the copy's own `config` before launch:
- Edge (Steffan): 22.60 s MP3, decodes fully, mean -19.7 dB, 2.4 s of pauses over 0.6 s.
- Kokoro (Heart): 20.94 s, decodes fully, mean -26.0 dB; 0 non-loopback TCP connections by the copy's processes during it.
- OmniVoice: installed through Install & Continue (review: 6.9 GB, licences shown; 88 packages, "no package files are kept
  afterwards"; about 11.8 minutes); **"Installed and checked"** including the production proof that starts it on the GPU
  and loads its model offline -- the torch `shm.dll` Smart App Control block (R3, P08-A) did **not** occur here; Male 2
  narrated 22.91 s (mean -19.3 dB) in about 13 s.
- Unknown and retired voices: refused by the production registry run in the copy's installed environment (inspection-level
  execution, not a GUI route; v0.9.0 persists no voice choice): Qwen3 named as removed in v0.9.0, unknown engines and voice
  ids refused, nothing started.

**Offline (native, partial denial).** The copy's own managed Python got an audit hook (disposable copy only) that refuses
and logs every non-loopback connect or lookup, and the `.bat` ran with HTTP(S)_PROXY on a refusing loopback port. Healthy
launch to the window 2.08 s with 0 network attempts; Kokoro (20.94 s) and OmniVoice (Female 2, 23.92 s) narrated with 0
attempts; control: Edge was refused (3 lookups of `speech.platform.bing.com` logged) and the app said so and offered Retry
Failed. In-process and proxy denial, not an OS firewall.

**Repair, recovery and refusals (Step E, native, disposable copy; identities read with the app's
`env_ownership.directory_identity`).**
- Kokoro: one engine file removed; the run failed with "the Kokoro voice engine's environment may be damaged ... start it
  again with Setup_and_Run"; the next start repaired it in place from the copy's package cache (no download), proved it,
  and Kokoro narrated again. Base and OmniVoice identities, receipts and records unchanged.
- OmniVoice (owner-approved 3.7 GB): one engine file removed; the run failed naming the missing module; Install & Continue
  offered "Repair - download 3.7 GB" (model kept); the engine folder was replaced (new identity and record), checked, and
  narrated byte-identical audio to the earlier run (SHA-256 `858c2dfa...`). Base and Kokoro unchanged.
- Base (Preferences > Repair App Environment, then the `.bat`): consent asked first; order logged by the audit hook:
  pending `replace` recorded -> `env\.venv` -> `env\.venv.replaced` -> `env\.venv.candidate-<token>` reserved, recorded,
  published -> discard recorded -> `.venv.discarded` -> deleted -> record cleared; 0 network attempts; `env\.venv-engines`,
  Kokoro and OmniVoice untouched (identities, receipts, records).
- Interrupted replacement: the `.bat`'s own process tree killed mid-sync (18 site-packages entries): record pending
  `replace` with both identities, `.venv.replaced` whole, no copy process or console left. Next start: the recorded
  candidate deleted, the previous environment renamed back, record cleared ("Restored the previous environment; nothing
  was lost"); the scheduled repair then asked to download, answered No; the app opened with limits and said why.
- Failed replacement: numpy's cache entries hidden and the network denied; uv's fetch refused; candidate deleted while
  recorded, previous identity back, record names it, app opened with limits, repair retried on the next start (it then
  succeeded with the cache restored).
- Refused, nothing changed or deleted (0 filesystem events logged): the base record pointing at a moved copy ("This copy
  of the app's folder was moved, copied or renamed ..."); the base record absent ("not the one this copy of the app made");
  a repair while an unrecorded `env\.venv.replaced` stood in its way (kept). A healthy launch beside unknown
  `.venv.candidate-0badf00d`, `.venv.replaced`, `.venv.discarded` and `.venv-engines\kokoro.candidate-12345678` left all
  four untouched (sentinel hashes). `env\python` made a junction: the `.bat` refused with its link message and exit 1,
  nothing started.
- Clear Downloaded Data (environment item): after the app exited only `env\.venv` was removed (187.3 MB); the six
  manifests and locks (hashes), `env\python`, `env\uv`, `env\cache` and both engine environments (file counts, identities)
  unchanged; the next start ran first-run setup, rebuilt the base, and found Kokoro "already installed and working - nothing
  to download".
Not run natively: a foreign environment at an engine's own place, an `env` junction as a whole (P03-C ran it natively on
copies), a killed engine install.

**Windows path depth (Step F, native measurement, two installs, identical; `files/dev-work/p03d/tools/depth.py`, the
app's own UTF-16 count, below the app folder with the separator).** Base `env\.venv` 124/124 (file/native, OpenBLAS; user and
dev profile), Kokoro 170/139 (a transformers `.pyc` / OpenBLAS), OmniVoice 173/140 (a transformers `.pyc` / a scikit-learn
extension), managed Python 146/76 (a pip `.pyc` it never imports), models 142, `env\cache\uv` 159/137 (only uv touches it,
outside the budget as before); base repair folders 133 and 135; engine candidates are renamed into place while empty.
Constants (`f7b7eff`): base `DEEPEST_FILE_CHARS` 177 and `DEEPEST_NATIVE_LIBRARY_CHARS` 143 (Kokoro 170 + 7, 139 + 4, the
margins the limits have always carried; the provisional 140 would have left a native margin of 1), folder limits 82/116
(were 83/119); OmniVoice 180/144 stand as measured (173 + 7, 140 + 4; limits 79/115). The long-path offer and its
fresh-process proof are unchanged. README's development note and table, tests and coverage ids follow (one P03-C coverage
id named `[119-...]` twice; the block now matches the collection). A folder extracted twice into Downloads (86) needs long
paths; the canonical checkout (102) is within 116 and 115.

**Canonical checkout (Step G, native).** Same supported route: the root `.bat` (no `env\.venv`) -> stage-0 consent ->
`env/python`, `env/uv` -> first-run window with OmniVoice ticked as well (so nothing narrated into the owner's output
folder) -> base built (about 20 s; dev profile from the owner's explicit 2026-12-02 choice: pytest 9.1.1) -> review 4.0 GB
(Kokoro engine 333.2 MB, spaCy 0 bytes, OmniVoice 3.7 GB; models reused from `files/runtime-data`) -> both installed and
checked in about 8 minutes -> the app opened on the owner's last tool (M4B Metadata) in the owner's theme, settings kept ->
Quit clean. `env\.venv\pyvenv.cfg` home is `env\python\cpython-3.12.15-windows-x86_64-none` (BUILD 20261009, exact
`sys.version`); `uv lock --check --offline` passes on all three projects; `uv sync --locked --offline --dry-run`: base (with
`dev`) and OmniVoice "Would make no changes", Kokoro differs only by the spaCy model installed from the kept wheel by design.
Nothing old was moved, copied, adopted or reused: the top-level `.venv`, `.venv-engines`, `files/runtime-data/uv`, `uvc`,
`python`, `python-packages` and models are as they were (VS Code's isort server still runs on the old `.venv`). The
CMD stage-0 fallback ran for real against the installed tooling (accepted in 191 ms, the same relative result; its download
path was proved natively in P03-B, reused). `env` now holds 12.2 GB.

**Developer transition.** Developer verification runs on `env\.venv\Scripts\python.exe`. `GATE.md`, `verify.py`'s usage,
the scaling README and three macOS dev tools name it. Consumers inspected: the gate uses `sys.executable` (no hidden
fallback); `conftest.py`'s top-level `.venv`/`.venv-engines` entries are deliberate protections of earlier folders (kept);
remaining test mentions are docstrings or negative assertions; `test_kokoro_voices.py`'s usage line is a historical
one-shot harness (left); production comments naming `.venv/bin` describe the environment's own layout.

**Verification (test, on `env/.venv`).** Packaging and boundaries before the switch (old interpreter): 479 passed and the
2 stale macOS-launcher cases failed, then passed once corrected;
depth/packaging set 501 passed, 1 skipped; `test_tk_proof.py` 15 passed, 0 skipped -- **the real stage-0 Tk regression ran**
on this checkout's own `env` tooling; two focused batches 591 passed / 6 skipped and 634 passed / 1 skipped (symlink
privilege, pre-existing); collection **15,921** (15,917 + 6 - 2); `inventory.py check` 0 problems, 269 features. Gates on
`f7b7eff`: quick `2026-12-06_222052_quick_85cc` **FAIL** only on `doc-links` (the owner's deleted plan and release-history
documents; `deps` now PASS: all three locks offline); focused `2026-12-06_222118_focused_1c9b` **PASS** (10 modules, 868
passed, 1 skip within policy). Not run: the full gate (not assigned); `test_root_lifetime.py` (full-gate admission only);
the whole tree; native journeys. Historical gate verdicts unchanged. Carried: num2words developer oracle (no authorized
dependency route; nothing installed or relocked); D-90-6 and the missing sealed-evidence test (nothing fabricated).

**Performance (native, same machine; method of the P01-B harness, adapted only to the `env/` paths and to count only this
root's windows; `files/dev-work/p03d/bench/`).** Canonical on `env/` (3 rounds, background CPU 9-20%): warm launch to the
window 1.196 / 1.073 / 1.099 s (P01-B 1.10-1.13), GUI idle 44.6 MB working set / 28.7 MB private (45-47 / 28.8), Kokoro warm
RTF 0.094 (A/B 0.094-0.095), cold file 26.2-27.6 s (P01-B 23.7-26.2 across sessions; the fresh copy 25.3-26.7 an hour
earlier: within the documented session drift, not investigated further), worker 3.47 GB; Edge RTF 0.021-0.17 (the online
service, as before). The fresh copy first showed 1.45 s and 548 MB private: an A/B in that copy (2 x 2 rounds) traced it to
the start tool, not to `env/` -- starting on the MP3 tool gives 1.09-1.14 s and 29 MB, starting on TTS 1.40-1.50 s and
548 MB, because the TTS panel imports `epub2tts_edge` -> `nltk` -> numpy, whose OpenBLAS commits a buffer per thread. That
import chain is unchanged since v0.8.2 (a fresh install always starts on TTS): a pre-existing product observation for the
planner, not a P03 regression. `.bat` ShellExecute to window in the copy: 1.516 s (MP3 start, median of 7) and 1.806 s (TTS
start, median of 5) against P02-B-R2's 1,874 / 1,814 ms (another copy and day: indicative only; the 60 ms qualification is
not reproduced here). MP3 responsiveness campaigns not repeated (code paths unchanged).

**D-90-3 inventory (Step I; nothing deleted).** Sizes in MiB (`du`), 2026-12-06 after the canonical rebuild:

| Path | MiB | Belongs to | Evidence | In use now | New install needs it | If deleted | Assessment |
|---|---|---|---|---|---|---|---|
| `.venv` (base part about 208) | 13,605 | v0.8.1-v0.8.2 dev base (uv 0.13.10, dev profile, home `files\runtime-data\uv\python`) | receipt `.act-environment.json` | **yes: VS Code's isort server** (`.venv\Scripts\python.exe`) | no | isort in VS Code stops until its interpreter is set to `env\.venv` | safe after switching VS Code |
| `.venv\engines\omnivoice` (inside `.venv`) | 8,066 | v0.8.1 nested OmniVoice (home `files\runtime-data\python`) | pyvenv.cfg; no receipt | no | no | none for the app | safe (with `.venv`) |
| `.venv\engines\qwen3` (inside `.venv`) | 5,331 | retired Qwen3 engine | pyvenv.cfg | no | no | none | safe (with `.venv`) |
| `.venv-engines\kokoro` | 1,952 | v0.8.2 Kokoro (uv 0.13.10) | receipt (engine kokoro) | no | no | none | safe |
| `.venv-engines\chatterbox` | 2,153 | retired Chatterbox Turbo | receipt (engine chatterbox) | no | no | none | safe |
| `files\runtime-data\uv` (uv.exe 31, python 153, mirror 44) | 229 | v0.8.2-P03-A managed tooling | the old `.venv`'s pyvenv home | **yes: VS Code's isort server** (its interpreter) | no (`env\uv`, `env\python`) | the old `.venv` stops working | safe together with `.venv` |
| `files\runtime-data\uvc` | 2,191 | v0.8.2 uv package cache | uv cache layout | no | no (`env\cache\uv`) | none (no automatic migration) | safe |
| `files\runtime-data\python` | 154 | v0.7-v0.8.1 legacy interpreter | base of the nested engines above | no | no | the nested engines stop working | safe with `.venv` |
| `files\runtime-data\python-packages` | 505 | v0.7-era pip wheel store (torch 2.6, chatterbox ...) | no source reference left | no | no | none | safe |
| `files\runtime-data\models\qwen3-tts` | 7,990 | retired Qwen3 models | folder name | no | no | none | safe |
| `models\huggingface\hub\models--ResembleAI--chatterbox-turbo` + its `models\verified` record | 2,849 | retired Chatterbox Turbo model | verified record | no | no | none | safe |
| `files\runtime-data\qwen3`, `files\runtime-data\chatterbox` | under 1 | retired engines' locks and state | names | no | no | none | safe |
| `files\runtime-data\omnivoice\engine-receipt.json`, `failures.jsonl`, `last-failure.txt` | under 1 | v0.8.1 OmniVoice receipt and failure history | dates (Nov 18-22) | no | no | diagnostic history lost | uncertain (owner's history) |

Total of the rows above: 31,627 MiB (about 33.2 GB). **Protected, not candidates:** `env\` (12.2 GB, the new install),
`files\runtime-data\models\huggingface\hub\models--hexgrad--Kokoro-82M`, `models\spacy`, `models\verified\hexgrad...`,
`files\runtime-data\omnivoice\models` (3.1 GB; current models the new install uses), settings, logs, locks,
`optional-setup`, `nltk_data`, the new records, `files\run-temp\`, the owner's outputs and the MP3 reference dataset.
Outside the repository: `%LOCALAPPDATA%\pip` exists (not ACT's; not inspected); no `%LOCALAPPDATA%\uv`. D-90-3 needs the
owner's explicit decision; successful installation is not authorization.

**Owner resources and scratch.** The owner's v0.8.2 app (separate folder) and its processes were never stopped, inspected
beyond its process path, or touched; its OmniVoice guard was not touched (before each OmniVoice run the GPU showed no other
load: about 1.3 GB used, 0-2%; commit headroom 10-11.6 GB, above the 8 GB floor). Untouched: the `.gitignore` hunk, deleted plans and release-history files, `files/plans/archived-plans/`,
the HOME-PC cleanup note, `files/run-temp/`, `scripts/project-status.py`, all historical environments, tooling, caches and
models, owner outputs and the reference dataset. `AGENTS.md`, the six manifests and locks and every pin unchanged.
Removed after use (owned): `dist\p3` (15.4 GB) and `dist\p3z` (candidate build); `dist\` is back to its earlier contents.
Kept, ignored: `files/dev-work/p03d/` (2.1 MB: tools, screenshots, depth JSON, bench results, the copy's logs and records,
narration hashes). Owner-visible side effects: the app's own settings/log writes of normal canonical launches; the Windows file
dialog used to add the synthetic inputs may have recorded their folder in `HKCU\...\ComDlg32` (not checked, not cleared).

**Remaining for native macOS (HOME-MacOS, separately).** Stage 0 and the `.command` at the `env/` places with consent;
fresh install from an extracted candidate; Kokoro and OmniVoice (mps/cpu) install and narration; independent repairs,
interrupted-repair recovery and refusals; the optional-setup interpreter chain on `env/.venv/bin`; offline launch; the
canonical Mac checkout's rebuild in `env/` and its own D-90-3-style inventory (on the Mac, by the Mac agent); the carried
P02-B-R2 record-folder test and darwin skip rule; the P03-B-R1 bash regression tests natively.

### 16.38 Next action — STOP for review (reviewed: P03-D Windows QUALIFIED PASS / ACCEPTED; P03-D macOS assigned and done, 16.39)

STOP for the planning/review agent's independent review of P03-D Windows. Not self-accepted: accepted P03 progress stays
75%, overall 30%. P03 is not complete before native macOS acceptance; P04 is not authorized. Owner decisions open: D-90-3
(inventory above), D-90-1, D-90-5, D-90-6; the num2words oracle route; the TTS-start numpy observation (planner).

### 16.39 P03-D macOS outcome — native Apple Silicon acceptance and canonical Mac transition (DONE 2026-12-07, HOME-MacOS, Claude Code)

Recorded from the P03-D macOS assignment (2026-12-07): the independent review accepted **P03-D Windows QUALIFIED PASS /
ACCEPTED** (its three commits, 24 changed files, source, documents, ancestry and protected refs verified through GitHub; local
execution stays agent-reported; qualifications: partial network isolation, outstanding native refusal scenarios, historical
performance qualifications and the quick gate's `doc-links` failure), with P03-A, P03-B, P03-C QUALIFIED PASS and P03-B-R1 PASS
already accepted. Accepted P03 progress **75%**, overall **30%**. P03-D macOS authorized; P04 not authorized.

Start `fa443a8` (the checkout fast-forwarded from `d37f4bf`; the owner's 9 deletions and 4 untracked items kept). Machine:
HOME-MacOS, Apple M4 Pro, 24 GiB, macOS 27.0.1 (26A434), Darwin 27.0.0 arm64, about 529 GB free. Test commit `c0d8098` (five test
files) plus a documents commit; no application source changed. Evidence kinds: **native** (real application, real installs
and downloads on this Mac), **test** (pytest/gate), **inspection**, **reused**. Evidence (ignored, 13 MB):
`files/dev-work/p03dm/` (tools, 60 screenshots, environment snapshots and transaction watches, the copy's logs and records,
three MP3s, network logs, gate summaries).

**Consent (native).** Asked before any download: a fresh extracted copy with both engines (about 4.1 GB), the canonical
rebuild (about 0.5 GB) and one OmniVoice repair re-download (about 247 MB); all three approved.

**Section 5: detached-process cleanup (test, native).** `test_first_run_setup_ownership.py` started its sentinel, `DRIVER`
and `WINDOW_DRIVER` with `start_new_session=True` and nothing bound them to pytest's life: a SIGKILL of pytest during the
window test left 8 identified processes running (ended by pid plus start time, nothing else signalled). They now start
through `start_detached`, which runs them under the existing `scripts/shared/child_entry.py` lifeline
(`child_ownership.LIFELINE_ENV`): the child holds the read end, an autouse fixture closes the write end after each test, and
on EOF the child ends its own process group. A static test holds that the module has exactly one `start_new_session` and
three `start_detached` calls. Afterwards SIGKILL during the window test, SIGKILL during the `DRIVER` test and SIGINT each
left **0** survivors; the module passes 24/24, 0 skipped (115 s). Its `app_copy` fixture also built the stale top-level
`.venv` (16 failures and 1 error since P03-C); it now builds `env/.venv`. **Not guaranteed:** a pytest that hangs while still
alive holds the lifeline open; then the sentinel (600 s) and `DRIVER` (120 s) end on their own bounds and `WINDOW_DRIVER`
lasts until pytest ends.

**Candidate (native).** Built from `fa443a8` by the supported packager: 174 members; `env/` holds exactly the six manifests
and locks, blob-identical to Git; the `.command` is 0755; no forbidden member (macOS ZIP sha256 `1467a732…`).

**Fresh install (native).** Extracted into `files/dev-work/p03dm/A (1) b` (118 characters, spaces and parentheses) and
opened by `open` on the `.command`. Stage 0 asked consent before any acquisition and took 4.7 s: archive sha256 `83dcb047…`
(25,165,569 bytes) and uv `4ff271e4…` as pinned, uv 0.13.10, `BUILD` 20261009, CPython 3.12.15 arm64; Tk initialised;
`selected-python.txt` holds the absolute `<copy>/env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12`. The
layout is exactly `env/{pyproject.toml,uv.lock,projects/{kokoro,omnivoice},python,uv,cache/{uv,mirror},.venv,.venv-engines/{kokoro,omnivoice}}`;
the package cache and the archive mirror are siblings. First-run window: Kokoro checked, OmniVoice unchecked. Base 28
packages (RECORD verified); Kokoro review 518.1 MB, "Installed and checked". The app opened on TTS with Steffan; Quit 0.20 s;
a healthy relaunch reached the window in 1.75 s with no stage 0 and no acquisition, and its Terminal window closed itself (the
first-run route leaves Terminal at "[Process completed]", pre-existing). All six tools opened. Registry: 20 voices, Edge 5,
Kokoro 9, OmniVoice 6; the native combobox lists all 20; Qwen3, Chatterbox, an unknown Kokoro voice and an unknown engine are
refused.

**Narration (native; 63-word synthetic text; every MP3 decodes with 0 errors).** Edge Steffan 22.41 s (-20.2 dB); Kokoro
Heart 21.39 s (-26.3 dB, 8.1 s cold); OmniVoice installed from the app by Install & Continue (review 3.5 GB, about 8.4 min,
"Installed and checked", device **mps, "Apple M4 Pro GPU (MPS)"**), Male 2 22.51 s (-20.0 dB).

**Offline (native, bounded).** The copy's launcher ran under `sandbox-exec` with a deny-network profile (kernel denial for
that process tree only; DNS still resolves through the system's IPC, so this is process-tree isolation, not a machine
offline), plus an audit hook in the copy's managed Python logging every non-loopback connect or lookup. Launch to window
1.97 s with 0 attempts; Kokoro 21.39 s with 0 attempts; OmniVoice Female 2 23.56 s with 0 attempts. Control: Edge made 3
lookups and 18 connects, all refused; the app said to use Retry Failed and published nothing.

**Interpreter chain (native).** `env/.venv/bin/python` is uv's absolute link to this copy's
`env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12`; `pyvenv.cfg` home is that `bin`. The production
`optional_setup_protocol.interpreter_problem`, run on APFS clones of the copy's Python: 13/13 as expected (8.3 Q5). Both
engine setup workers passed it for real.

**Independent repairs and recovery (native; a snapshot of identities, file counts and record hashes before and after
each).** Kokoro: `model.py` removed; the run failed "may be damaged… start it again"; the next offline start repaired it in
place from the cache with 0 network attempts; only Kokoro's receipt changed; narration again 21.39 s. OmniVoice:
`models/omnivoice.py` removed; the run failed (ModuleNotFoundError); the repair dialog offered 246.7 MB and took 36 s; only
OmniVoice's identity, record and receipt changed; the MP3 was byte-identical to the earlier one (`053f3c9b`). Base
(Preferences > Repair App Environment, then the `.command`): Tk consent, then pending replace recorded, candidate published,
the previous environment discarded, the marker cleared, in 9 s with 0 attempts; both engines untouched. **Interrupted:** the
process killed right after `env/.venv.replaced` was set aside; `--venv-check` exit 3; the `.command` took the first-run
route, Begin Setup said "Restored the previous environment; nothing was lost" and completed the requested repair.
**Failed replacement:** cache hidden and network denied; uv failed (EPERM); the candidate was removed and the previous
environment restored and recorded.

**Refusals (native).** A moved base record: `--venv-check` and `--launch-only` exit 3, the `.command` shows the refusal and
exits 1, nothing changed; a missing base record refused. An unrecorded Kokoro environment: "not made by this copy", the app
launched and the folder was untouched; a moved OmniVoice record refused; a linked engine folder refused. `env/python` as a
link and `env` as a link: the `.command` refused (exit 1). Unknown `env/.venv.candidate-0badf00d`, `.venv.replaced`,
`.venv.discarded` and `kokoro.candidate-12345678` stayed through a healthy launch, a repair (refused: "not a folder this copy
recorded"), Clear Downloaded Data and the rebuild. Inert sentinels in a top-level `.venv`, `.venv-engines` and
`.venv.replaced` were never run, adopted or removed. **Clear Downloaded Data** (four-item catalog) removed exactly
`env/.venv`; manifests, `python`, `uv`, `cache`, both engines and the sentinels identical; the next first run said Kokoro
was already installed and working, nothing to download. The 6.8 GB copy was removed afterwards (owned).

**Carried obligations.**
- **A. P02-C engine ownership — PASS.** `test_engine_ownership.py` 33 passed natively; `test_engine_env.py`'s 32 tests skip
  under the existing exact darwin rule (Windows-shaped stand-ins, within policy); the real refusals above.
- **B. Record-folder regression — PASS.** `test_venv_recovery.py::test_a_record_folder_turned_into_a_link_while_it_is_written_is_not_published_through_it`
  passed natively; `test_engine_ownership`'s link cases passed; `test_engine_env`'s record-folder link cases skip within the
  rule above.
- **C. Open-handle darwin rule — PASS.** `venv-previous-environment-open-handle-windows-only` matched exactly its one node id;
  nothing widened.
- **D. Stage-0 tooling relocation — PASS.** The real fresh stage 0 above; `test_env_tooling.py` 42 passed.
- **E. P03-B-R1 Bash regression — PASS.** `test_bootstrap_host_macos.py` 32 passed under native bash (it asserts
  `UV_CACHE_DIR` == `env/cache/uv` and `UV_PYTHON_INSTALL_DIR` == `env/python` exactly); the real stage 0 in a path with
  spaces made both places. Before this the module failed 31 tests on a Mac: P03-B gave its `App` fixture an attribute `env`
  that shadowed its `env()` method (renamed `tools`), plus two stale paths.
- **F. Generated layout and interpreter chain — PASS.** Layout, chain and 13 cases above; `test_env_environments.py` 73
  passed (3 unexpected skips, below).
- **G. Launcher and Terminal closure — PASS.** Healthy launches close their Terminal; refusals exit 1 with a dialog; quit
  0.18-0.20 s.
- **H. Detached-process cleanup — PASS** with the disclosed hang limit (section 5 above).

**Canonical Mac transition (native).** Stage 0 reused the verified archives in `files/temp/bootstrap` (no download); then
first-run setup with both engines (review 420.1 MB, about 70 s, models reused) and `bootstrap.py --profile dev` (Tk
consent; pytest 9.1.1). `env/.venv/bin/python` is the developer interpreter (3.12.15, `BUILD` 20261009, pyvenv home the
`env/python` managed `bin`); `environment-profile.json` says `dev`. Offline lock checks: base 35, Kokoro 100, OmniVoice 91
packages, all pass; sync dry-runs: base (dev) and OmniVoice no changes, Kokoro only the spaCy wheel (by design). The real
`.command` opened the owner's TTS tool in Dark theme. Nothing old was moved, copied, adopted or run: fingerprints of `.venv`,
`.venv-engines`, `files/runtime-data/{uv,uvc,python,python-packages,qwen3}`, `nltk_data` and `files/bin` unchanged; owner
settings identical; `config.toml` and settings restored byte for byte after the performance runs. Stale operational paths:
none; the `.venv-omnivoice` mentions are the historical `omnivoice_p1` harness and test protections (left).

**Test-portability corrections (test only).** Besides `test_first_run_setup_ownership.py` and
`test_bootstrap_host_macos.py`: `test_optional_tts_setup.py` pins `REPO_ROOT` to its sandbox (a proof write aimed at the
real checkout) and, off Windows, stands in NTFS for P02-C's volume check (12 Windows-simulation failures), and follows the
base Python to `env/python`; `test_engine_policy.py` copies the committed OmniVoice project into its Mac sandbox;
`test_optional_setup_acquisition.py` expects P02-C's stricter interpreter wording. The fixture importers: 809 passed, 6
skipped.

**Verification (test, on `env/.venv`).** Focused gate #1 `2026-12-07_185244_focused_ef18` **FAIL** (13 failed, 1,499 passed,
83 skipped, 4 unexpected skips); after the corrections focused #2 `2026-12-07_191053_focused_a595` **FAIL**: 1 failed
(`test_cleanup_engine_lease.py::test_the_engine_beside_the_environment_is_never_reached_and_stays_in_use`:
`engine_test_support`'s Windows-shaped stand-ins do not pass P02-C's interpreter identity check on a Mac; disclosed, not
fixed), 2,130 passed, 84 skipped, of which **4 unexpected** (Windows-only, no darwin rule; owner decision):
`test_cleanup_engine_lease` junction `[env/.venv]` and three `test_env_environments` "cmd.exe is needed" cases (earlier
version's `.venv`, `env` place repair, `env` link). The gate withholds `test_first_run_setup_ownership`'s native-desktop
case, so that module ran directly (24 passed). (P03-D-R1, 16.41: `900d` ran before the commits, on `fa443a8` with the
changes uncommitted; `2026-12-07_193216_quick_8301`, **PASS**, ran on the final commit `6eb51ed` and is the run the
completion report named.) Quick gate `2026-12-07_192055_quick_900d` **PASS** (every check, including
`doc-links` and `deps`). `test_tk_proof.py` 15 cases, 2 skipped within policy (Windows PowerShell); the real stage-0 Tk proof
and the real-uv offline test ran. Collection **15,925**; `inventory.py check` 0 problems, 269 features. Not run: the full
gate (not assigned); the whole tree; Windows. Historical gate verdicts unchanged.

**Performance (native, canonical; Dark theme; owner's settings restored afterwards; polling adds about 0.1-0.2 s).** Warm
launch to window starting on TTS 2.12 / 1.88 / 1.77 s (RSS 188 MB, footprint 96 MB); starting on the MP3 tool 2.19 / 1.72 /
1.78 s (143 MB, 57 MB): the TTS panel's `epub2tts_edge` -> `nltk` -> numpy chain costs about 39 MB footprint here (about 519
MB private on HOME-PC; carried to P05/P06-A as an investigation). Quit 0.18-0.20 s; Terminal closed itself. Comparable: v0.8.2
Phase 8 warm launch 1.4 s, P02-B-R2 median 1,529 ms (other copies and days; indicative only). Kokoro (canonical) cold 7.80 s,
warm 1.84 / 1.84 s for 21.39 s of audio (RTF about 0.086 end to end; Phase 8 measured 0.065 by another method), worker
footprint 2.22 GB, quit with a warm worker 1.73 s. Bootstrap `--venv-check` wall 1.38-1.40 s against main 0.30-0.31 s: the
about 1.08 s exit delay matches P02-B-R2 (carried to P05-C). A released-v0.8.2 baseline was not practical with the
resources here; the P04-F/P08-C obligation stands. Windows depth constants unchanged.

**Mac D-90-3 inventory (nothing deleted).** MiB (`du`), 2026-12-07 after the canonical rebuild:

| Path | MiB | Belongs to | Evidence | In use now | New install needs it | If deleted | Assessment |
|---|---|---|---|---|---|---|---|
| `.venv` (base part about 172) | 1,434 | v0.8.1-v0.8.2 dev base (user profile, home `files/runtime-data/uv/python`) | receipt, `pyvenv.cfg` | only as the agent shell's PATH `python` | no | that PATH entry stops working | safe |
| `.venv/engines/omnivoice` (inside `.venv`) | 1,262 | v0.8.1 nested OmniVoice (home `files/runtime-data/python`) | `pyvenv.cfg` | no | no | none | safe (with `.venv`) |
| `.venv-engines/kokoro` | 977 | v0.8.2 Kokoro (uv 0.13.10) | receipt | no | no | none | safe |
| `files/runtime-data/uv` | 126 | v0.8.2-P03-A managed tooling | the old `.venv`'s home | through the old `.venv` only | no | the old `.venv` stops working | safe with `.venv` |
| `files/runtime-data/uvc` | 1,249 | v0.8.2 uv package cache | uv cache layout | no | no (`env/cache/uv`) | none | safe |
| `files/runtime-data/python` | 75 | legacy interpreter | base of the nested OmniVoice | no | no | the nested OmniVoice stops | safe with `.venv` |
| `files/runtime-data/python-packages` | 344 | v0.7-era macosx_arm64 wheel store (Nov 15) | file names | no | no | none | safe |
| `files/runtime-data/qwen3` | under 1 | retired engine's state | name | no | no | none | safe |
| `files/runtime-data/omnivoice/engine-receipt.json`, `files/runtime-data/kokoro/engine.lock` | under 1 | v0.8.1 receipt; earlier lock | dates, names | no | no | history lost | uncertain |
| `files/dev-work/*` earlier copies (macos-p1a 56,014; macos-p1b 32,794; p9r48 21,993; macos-p5-closeout 9,670; worktrees 6,124; omnivoice-feasibility 4,724; uv-3b 1,388; smaller ones) | about 135,229 logical | earlier phases' development copies and acceptance evidence | folder names; `git worktree list` holds 8 detached worktrees under `files/dev-work/worktrees` | no (uv-3b's `dl` holds the verified stage-0 archives; p9r48 was the interim test interpreter) | no | evidence and the archive copies lost; worktrees need `git worktree remove` | uncertain (owner's evidence; APFS clones make the logical size larger than the space freed) |

Environment, tooling and cache candidates total 4,205 MiB (the `files/dev-work` row is separate and counted logically).
Some `ACT-permits` folders inside `files/dev-work` are unreadable to this user (not measured). **Protected, not candidates:**
`env/` (about 3.4 GB), `files/runtime-data/models` (329), `omnivoice/models` (3,117), prompts, settings, logs, locks, the
profile and records, `files/bin`, `files/temp/bootstrap`, `dist/` (release history), owner outputs. Outside the repository
(not ACT's; not inspected): `~/.cache/uv`, `~/Library/Caches/pip`, `~/.cache/huggingface`. D-90-3 needs the owner's explicit
decision.

**Observations (pre-existing, not changed).** Launch notices open after `launch_gui`, so on macOS they sit behind the app
window and the bootstrap and `.command` wait until one is dismissed; Clear Downloaded Data shows "(at least)" on macOS
because venv links are not followed; the Install & Continue dialog's heading renders dark on dark; an interruption before
any candidate exists shows the welcome window (by design).

**Owner resources and scratch.** Untouched: the owner's deletions and untracked files, every historical environment,
tooling, cache, model and output. `AGENTS.md`, the six manifests and locks and every pin unchanged. Removed after use
(owned): the fresh copy (6.8 GB), its chain fixture, `dist` build and outputs, and the pytest basetemps.

### 16.40 Next action — STOP for review (reviewed: P03-D macOS QUALIFIED PASS for native application acceptance; P03 held for P03-D-R1, done, 16.41)

STOP for the planning/review agent's independent review of P03-D macOS and P03's closeout. Not self-accepted: accepted P03
progress stays 75%, overall 30%; P04 is not authorized. Owner decisions open: D-90-3 (both inventories), D-90-1, D-90-5,
D-90-6; darwin rules (or fixes) for the 4 unexpected skips and the cleanup-lease stand-in failure; the num2words oracle
route; the TTS-start numpy observation (P05/P06-A).

### 16.41 P03-D-R1 outcome — macOS verification closeout (DONE 2026-12-07, HOME-MacOS, Claude Code)

Recorded from the P03-D-R1 assignment (2026-12-07): the independent review gave **P03-D macOS QUALIFIED PASS for native
application acceptance** and held **P03 overall** pending this correction. Accepted P03 progress **75%**, overall **30%**;
P04 not authorized. Start `6eb51ed`; commits `3964956` (stand-ins, test, skip policy), `a186e31` (policy self-test pin)
and a documents commit. No application source, dependency, pin, lock or `AGENTS.md` change. The P03-D macOS focused gate
`2026-12-07_191053_focused_a595` stays a recorded **FAIL**.

**Root cause (fixture, not application).** `engine_test_support.make_managed_python` and `make_uv_engine` wrote Windows'
layout on every host: `env/python/cpython-3.12.15-windows-x86_64-none/python.exe` and a `pyvenv.cfg` `home` naming that
folder. On a Mac `engine_env.identity_problem` expects `cpython-3.12.15-macos-aarch64-none/bin` and rightly refused ("it
runs on ..., not on this copy's managed Python"). The canonical Mac install has the expected layout (`home` = the
managed `bin`, `bin/python` an absolute link to `python3.12`, `BUILD` 20261009).

**Correction (test only).** Both helpers take a `platform`, default `"win32"`, so every other consumer builds the same
bytes (compared before and after on this Mac, with `sys.platform` as it is and answering Windows). With `sys.platform`
they build the host's managed Python, `BUILD`, uv program and `pyvenv.cfg`, and off Windows the interpreter is uv's link
to the managed Python. The failing test passes `sys.platform`, keeps every assertion, writes the genuine ownership record,
and additionally proves the interpreter link is unchanged (`snapshot` reads through links). `identity_problem`, ownership
and the interpreter checks are not mocked; no skip or xfail. New control
`test_that_engine_is_refused_on_a_foreign_or_redirected_interpreter`: another copy's `home`, a link to another copy's
Python (off Windows) and a linked interpreter folder are each refused. Three in-memory weakenings of `identity_problem`
(no `home` check, any link trusted, no folder-link check) each fail it; the unweakened control passes.

**Darwin skip policy (`verification.json`).** `windows-filesystem-mechanics`: the leased-item junction id follows P03-C's
rename, `[.venv]` to `[env/.venv]`, ceiling unchanged (53). `windows-cmd-shell`: the three
`test_env_environments.py` launcher tests (real `.bat` through cmd.exe, skipped "cmd.exe is needed") added by exact id,
ceiling 2 to 5. Patterns and every other rule unchanged. With the gate's own matcher: the four skips were unexpected under
the old policy and match under the new one; other nodes with the same reasons, the retired id, a listed node with another
reason and a sixth cmd event stay unexpected. All 488 Darwin node ids collect. One consequence outside the two files named
by the assignment: `test_macos_p1b_gate.py` pins that ceiling, and its number moved from 2 to 5.

**Verification (`env/.venv/bin/python`).**
- Focused gate at P03-D's 21 selectors, `2026-12-07_202654_focused_5e86` (on `3964956`) **PASS**: 2,216 collected,
  2,132 passed, **0 failed**, 84 skipped, **0 unexpected**; owned processes none remaining. (`a186e31` changes one module
  outside this scope.)
- The helpers' other consumers and the policy self-tests (10 modules), `2026-12-07_204031_focused_af82` (on `a186e31`)
  **FAIL**: 689 collected, 557 passed, 129 skipped (all within policy), **3 failed, pre-existing**:
  `test_verification_gate_contract.py` `test_phase_8_gate_routes_an_inert_runners_blocked_verdict` (two cases) and
  `test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict` read `child["doubts"]` off Windows, which P01-A
  (`dc774c9`) removed from the stage record (`winproc.ChildResult.record`). A stale gate self-test, outside this
  assignment; not changed. Earlier runs of this set: `2026-12-07_203150_focused_da42` (4 failed: these and the ceiling pin
  before it was updated) and `2026-12-07_203627_focused_2a4a` (before a whitespace amend of the pin commit; same result as
  `af82`).
- Quick gate `2026-12-07_204703_quick_9378` **PASS**, with these documents in the tree (all but this identifier). A run
  on the final documents commit can only be named after it exists: it is in the completion report and under `outputs/`.
- Collection **15,926** (15,925 plus the control); `inventory.py check` 0 problems, 269 features; `coverage.json`
  unchanged. No process left by the runs.
- Not run: the full gate; **Windows (NOT RUN)** for the changed helpers, their consumers, the cleanup lease module and the
  new control's Windows branch; no installation, download, narration, performance measurement or rebuild repeated (P03-D's
  evidence stands).

**Carried qualifications and obligations (unchanged).** Network isolation evidence is bounded (process-tree denial on the
Mac, DNS still resolves; partial denial on Windows); no released-v0.8.2 Mac performance baseline (P04-F/P08-C); a pytest
that hangs alive can keep its detached children until their own bounds; Windows native refusals not performed (a foreign
environment at an engine's own place, a whole-`env` junction in P03-D, a killed engine install); the pre-existing Mac UI
observations (16.39); the TTS-start numpy memory investigation (P05/P06-A); the bootstrap exit delay (P05-C); D-90-1,
D-90-3, D-90-5, D-90-6 and the num2words oracle, none decided here.

### 16.42 Next action — STOP for review (reviewed: P03-D-R1 and overall P03 QUALIFIED PASS / ACCEPTED; PRE-P04-R1 assigned and done, 16.43)

STOP for the planning/review agent's independent review of P03-D-R1 and P03's closeout. Not self-accepted: accepted P03
progress stays 75%, overall 30%; P04 is not authorized. Open: D-90-3 (both inventories), D-90-1, D-90-5, D-90-6, the
num2words oracle route, the TTS-start numpy observation, and whether to correct the three stale `doubts` assertions.

### 16.43 PRE-P04-R1 outcome — historical verification contract correction (DONE 2026-12-08, HOME-MacOS, Claude Code)

**Accepted (recorded from the PRE-P04-R1 assignment, the planner's independent review).** P03-D macOS **QUALIFIED PASS /
ACCEPTED**; P03-D-R1 **QUALIFIED PASS / ACCEPTED**; **overall P03 QUALIFIED PASS / ACCEPTED**. P03 progress **100%**,
overall accepted v0.9.0 progress **40%**. P03 rests on its native acceptance and its matching focused scope
(`2026-12-07_202654_focused_5e86` PASS); the three further self-test failures were P01-A test debt, not P03 regressions.
P04 implementation is **not** authorized. Every earlier gate verdict stands, including the FAIL runs
`2026-12-07_191053_focused_a595`, `..._203150_focused_da42`, `..._203627_focused_2a4a` and `..._204031_focused_af82`.
P03-D-R1's quick gate on its final commit `9d56d14`, `2026-12-07_204725_quick_8899`, is **PASS** (checked against its
evidence: no cleanup violation).

Start `9d56d14`; commits `607860a` (the test) and a documents commit. No application source, gate code or policy,
dependency, manifest, lock or pin change.

**Cause.** Before P01-A, `winproc.ChildResult.record()` added `posix` and `doubts` only for an admitted POSIX stage.
P01-A (`dc774c9`) retired admission and both keys. `_assert_owned_blocked_scenario` in
`test_verification_gate_contract.py`, shared by three cases, still read `child["doubts"]` off Windows (`KeyError`).

**Correction (one assertion).** It now asserts, on both platforms, that the serialized stage record has neither `posix`
nor `doubts`. Every other assertion is unchanged. The internal `ChildResult.doubts`, `clean` and
`verify.judge_cleanup` are untouched, so a doubt on the object still fails the run's `cleanup` check. No other test reads
either serialized key.

**Controls.** Temporary mutants of the synthetic tree's own copy of the gate, each failing all three cases: `doubts`
serialized again; `posix` serialized again; a doubt on the result object only (the run exits 1, not 2). The module's own
verdict-propagation fault control passes.

**Verification (`env/.venv/bin/python`).**
- The three cases failed before the change and pass after it; the whole module: 217 passed, 96 skipped (Windows-only).
- The 10-module supplemental selection, `2026-12-08_063648_focused_ebc2` (on `607860a`) **PASS**: 689 collected, 560
  passed, **0 failed**, 129 skipped, **0 unexpected**; the gate reports no cleanup violation.
- Quick `2026-12-08_064057_quick_4521` (on `607860a`) **PASS**; with these documents in the tree: `2026-12-08_064415_quick_2f59` **PASS** (all but this
  identifier).
- Collection **15,926**; `inventory.py check` 0 problems, 269 features; `coverage.json` unchanged.
- Not run: the full gate, the 21-module P03-D selection (no application code or fixture changed), Windows, any
  installation, download or rebuild.

**New finding (older, test-only, not changed).** One orphaned process was seen after `ebc2`.
`test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass` kills its gate while the inert stand-in runner
sleeps 120 s (the sleeping runner dates from v0.8.2). On macOS that runner leads its own process group, so it is orphaned
(parent 1) until its sleep ends, and the outer gate does not see it (`cleanup` PASS). Reproduced by running that test
alone; the reproduction's process was ended by hand, and none remains. By the code, Windows' kill-on-close job ends it
(not run). So "no survivors" is true of what the gate owns, not of this one bounded stand-in, and 16.41's "No process
left by the runs" was too broad: `af82` ran this module too.

**Stale tooling guidance.** The local `.claude/CLAUDE.md` tells agents to draft fixtures with
`files/dev/qwen_worker.py`, which does not exist. Not restored; neither `AGENTS.md` nor `CLAUDE.md` changed.

**Remaining qualifications and obligations (carried).** Windows regression runs for P03-D-R1 and PRE-P04-R1 (below);
bounded network-isolation evidence; no released-v0.8.2 Mac performance baseline (P04-F/P08-C); a pytest that hangs alive
can keep its detached children until their own bounds; Windows native refusals not performed (a foreign environment at an
engine's own place, a whole-`env` junction in P03-D, a killed engine install); the pre-existing Mac UI observations
(16.39); the TTS-start numpy memory investigation (P05/P06-A); the bootstrap exit delay (P05-C). Undecided: D-90-1,
D-90-3, D-90-5, D-90-6 and the num2words oracle.

**Windows regression recommended (HOME-PC, before P04-A edits).** One focused gate over the 11 importers of
`engine_test_support.py` (`test_cleanup_engine_lease`, `test_engine_env`, `test_engine_lease_locks`, `test_kokoro_env`,
`test_kokoro_health`, `test_kokoro_journey_applicability`, `test_omnivoice_reference`, `test_omnivoice_setup`,
`test_optional_setup_acquisition`, `test_optional_tts_setup`, `test_venv_recovery`) plus `test_macos_p1b_gate` and
`test_verification_gate_contract` (its new absence assertion has never run on Windows).

**P04-A readiness (assessment only; nothing implemented or moved).**
- *First deliverable* (section 12, section 11 refinement 8, R2): the `src/act/` packages with `__init__.py`,
  `act/__main__.py`, one standard-library script-entry prologue that puts `src/` on `sys.path`, and proof of it from an
  engine environment's interpreter under `-I` and from the managed Python before `env/.venv` exists. No module moves.
- *Blind spot to close in the same checkpoint:* `helpers/inventory.py`, `surface_discovery.py`, `import_closure.py` and
  `selection.py`, and the guards `test_application_source_boundary.py`, `test_layout_canary.py` and
  `test_repository_contract.py`, look at `scripts/` by name, so `src/act/` would be unchecked.
- *Import contract:* `-I` leaves the script's own folder off `sys.path` (seen on this Mac's base, Kokoro and OmniVoice
  interpreters), so the prologue must find `src/` from `__file__`, and a depth count breaks when P04-B moves the file.
  Every `__init__.py` on a bootstrap import chain must stay standard-library only, with no eager re-exports. No module
  or distribution named `act` is installed in the three environments, and `src/` is not ignored by Git.
- *Sequencing:* the packager ships `scripts/` only (`PACKAGED_TREE`), so no production entry may need `src/` in P04-A,
  and a ZIP cannot be built correctly between P04-B and P04-E. `maintenance.PROTECTED_RELATIVE` names `scripts`; add
  `src` by P04-B.
- *Decisions:* none blocks P04-A. Section 15 says D-90-1 is needed "before P04"; P04-A leaves the journeys alone, but
  P04-B breaks their paths (10 files under `journeys/`, `adapters/` and `scaling/` reach into `scripts/`), so the planner
  should confirm that it may wait until then. D-90-6 and the num2words oracle are needed before the next Windows full
  gate (section 13.1 asks one per phase); D-90-4 by P04-E.
- *Approval needed:* P04-A itself, including the small root additions to the gate helpers and guards above
  (`AGENTS.md` section 4). No download is needed. Section 3 makes HOME-PC the implementation machine.

### 16.44 Next action — STOP for review (reviewed: PRE-P04-R1 QUALIFIED PASS / ACCEPTED; PRE-P04-WIN assigned and done, 16.45)

STOP for the planning/review agent's independent review of PRE-P04-R1 and the P04-A readiness assessment. P04
implementation is not authorized. Accepted progress: P03 100%, overall 40%.

### 16.45 PRE-P04-WIN outcome — native Windows regression closeout (DONE 2026-12-08, HOME-PC, Claude Code)

**Accepted (recorded from the PRE-P04-WIN assignment, the planner's independent review of `607860a` and `6dedb38` on
GitHub).** **PRE-P04-R1 QUALIFIED PASS / ACCEPTED**; its one-assertion test correction is accepted without reopening P03.
Accepted progress unchanged: P03 **100%**, P04 **0%**, overall **40%**. The final macOS quick gate on `6dedb38`,
`2026-12-08_064435_quick_1526`, is **PASS, agent-reported** (HOME-MacOS; not executed here). The macOS stand-in runner
orphan (16.43) is qualified: the planner confirmed the source-level risk; it is pre-existing, test-only, unrelated to
PRE-P04-R1, and **deferred to the D-90-1 decision boundary**. Every earlier gate verdict stands.

Start and tested HEAD `6dedb38`; one documents commit. No application source, test, gate code, policy, manifest, lock
or pin change. Interpreter `env\.venv\Scripts\python.exe`.

**Windows regression gate.** `verify.py --mode focused` with the 13 modules by path (the 11 importers of
`engine_test_support.py`, `test_macos_p1b_gate.py`, `test_verification_gate_contract.py`); plan COMPLETE: 14 selectors
(13 plus the guard), 0 withheld, 0 gaps. Run `2026-12-08_154240_focused_ce75` on `6dedb38`: **RESULT FAIL, on `skips`
only.** pytest 1,328 collected: **1,244 passed, 0 failed, 84 skipped**; `requested-scope` (13 of 13), `cleanup`,
`process-ownership`, `error-mode-held`, `coverage-inventory` and `tree` PASS.
- Ran and passed on Windows: P03-D-R1's platform-aware stand-ins (`test_cleanup_engine_lease.py` with the host's
  layout, and every other consumer at the default `"win32"`); the new control
  `test_that_engine_is_refused_on_a_foreign_or_redirected_interpreter` (Windows branches: foreign `home` and the
  junctioned interpreter folder; the link case is POSIX-only by design); the Darwin policy self-tests, including
  `test_every_darwin_rule_is_exact_from_the_revision_51_whole_partition_inventory` (the `windows-cmd-shell` 5 pin);
  the three BLOCKED-verdict cases (`test_phase_8_gate_routes_an_inert_runners_blocked_verdict` x2,
  `test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict`) with the absence of `posix` and `doubts` asserted
  for the first time on Windows.
- **The 84 skips** all carry policy reasons: `posix-venv-interpreter-links` 58, `posix-process-groups-p5a` 18,
  `macos-interpreter-link-chain-needs-symlinks` 5, `posix-fcntl-simulation`, `no-symlink-privilege` and
  `windows-real-symlink-privilege-not-held` 1 each. **2 are over a ceiling** (`posix-venv-interpreter-links` allows
  56); no other skip is unexpected.
- **Cause (P03-C, not P03-D-R1 or PRE-P04-R1).** Against the last Windows run of that module,
  `2026-12-06_005612_focused_7297` (P03-A, 56, PASS): 13 skipped ids were renamed by P03-B/P03-C's path moves and 2 are
  new, both added by P03-C `36e543f` to `test_optional_tts_setup.py` as POSIX-only (`@POSIX_ONLY`) parameters:
  `test_a_redirected_folder_or_base_python_is_refused[env]` and
  `test_a_tampered_pyvenv_cfg_is_refused[executable = <root>/env/.venv/bin/python3.12-pyvenv.cfg executable]`. On
  Windows they skip with the rule's exact reason, correctly; only the Windows ceiling was not raised, because no
  Windows gate ran that module between P03-A and now (it is not skipped on macOS). Neither P03-D-R1 nor PRE-P04-R1
  touched either skipping module (`git diff 6eb51ed 6dedb38` on both is empty).
- **Not corrected (skip-rule changes not authorized).** Proposed for review: `posix-venv-interpreter-links` `max` 56 to
  58, its `why` naming P03-C's two cases. Nothing Windows ran before is skipped by it. Until then every Windows gate
  that includes `test_optional_tts_setup.py`, and the next Windows full gate, FAILs `skips`.

**Synthetic qualification runner cleanup (Windows).** An independent poller (outside the repository, ~0.3-1 s
sampling of every `python*` process whose command line names `verify.py` or `qualify.py`) ran through `ce75`: no
`qualify.py` process lived longer than 7.6 s, and none outlived its gate. Because that sampling could not tie a runner
to the test, `test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass` was then run alone,
`2026-12-08_155304_focused_92b6` **PASS** (14 passed, cleanup PASS), with the poller kept on for 146 s after the gate
ended (past the runner's 120 s sleep). The test asserts the runner started (its marker file). The inner gate (venv
launcher and interpreter) was seen killed at about 15:53:12.3; **no `qualify.py` process was ever seen**, during the
run or in the following 146 s, and a live-process query 6 s after the gate ended found none. On Windows the killed
gate's runner therefore ended at once, not after 120 s. **Limitations:** the runner's whole life was shorter than one
sample, so its end is shown by absence, not by an observed exit; the evidence cannot say which job ended it (the
gate's kill-on-close job or the venv launcher's own job, which also ends its child). Nothing was killed by hand; no
test-owned process remained.

**Verification of the documents commit.** Quick gate, collection and `inventory.py check` on the final HEAD: in the
completion report (a run on that commit can only be named after it exists).

**P04-A readiness.** The Windows results add **no blocker** to P04-A's entry contract and package skeleton: every
P03-D-R1 and PRE-P04-R1 case passes natively, and the skip-ceiling finding is a policy number, not a defect in what
P04-A touches. It must be decided before the next Windows full gate (section 13.1), alongside D-90-6 and the num2words
oracle. Carried planner decisions: D-90-1 is still the owner's; it may wait through P04-A (no production module moves)
but must be resolved before P04-B; no legacy verification orchestration is retired; P04-A brings `src/act/` into the
inventory, selection, import-closure and structural guards; P04-B and P04-C land together wherever separating them
would leave ACT broken; packaging compatibility is handled when production files move, and no invalid candidate ZIP is
built silently. Every other owner decision stays pending (D-90-3, D-90-5, D-90-6, the num2words oracle).

**Remaining qualifications (carried).** The macOS stand-in orphan (deferred to D-90-1); bounded network-isolation
evidence; no released-v0.8.2 Mac performance baseline (P04-F/P08-C); a pytest that hangs alive can keep its detached
children until their own bounds; Windows native refusals not performed (16.43); the Mac UI observations (16.39); the
TTS-start numpy memory investigation (P05/P06-A); the bootstrap exit delay (P05-C).

### 16.46 Next action — STOP for review (reviewed: PRE-P04-WIN QUALIFIED PASS / ACCEPTED, the ceiling correction approved; P04-A assigned and done, 16.47)

STOP for the planning/review agent's independent review of PRE-P04-WIN, including the proposed
`posix-venv-interpreter-links` ceiling correction (56 to 58). Not self-accepted. P04-A is not started or authorized.
Accepted progress: P03 100%, P04 0%, overall 40%.

### 16.47 P04-A outcome — package skeleton and process-entry contract (DONE 2026-12-08, HOME-PC, Claude Code)

**Accepted (recorded from the P04-A assignment, the planner's independent review).** **PRE-P04-WIN QUALIFIED PASS /
ACCEPTED** (the planner verified the remote HEAD, the documents-only commit, the protected refs and P03-C's parameters
behind the stale ceiling; the Windows results stay agent-reported). Accepted progress unchanged: P03 **100%**, P04 **0%**,
overall **40%**, until P04-A is reviewed. Every earlier verdict stands: `2026-12-08_154240_focused_ce75` FAIL (skips) and
the quick `2026-12-08_155802_quick_1523` FAIL (doc-links on the owner-local deletions). P03 is not reopened.

Start `9b61e2f`; commits `2a0c6ec` (Step A), `5ed1d0b` (the package, the entry contract and the dual-tree verification),
`597944c` (the new feature's macOS standing, after the focused gate's one failure) and a documents commit. No manifest, lock, pin, `AGENTS.md`, launcher, stage-0 file, `config.toml` or release-packager
change; nothing moved. Interpreter `env\.venv\Scripts\python.exe`.

**Step A — Windows skip ceiling (`2a0c6ec`, its own commit).** `verification.json` `skip_policy.win32`
`posix-venv-interpreter-links`: `max` 56 to **58**, the `why` naming P03-C's two parameters; the anchored reason pattern,
every other rule, the Darwin policy, the markers and the tests unchanged (checked: the whole file equal apart from that
rule's two fields). Exact ids from the current source and `ce75`'s JUnit: 58 = 56 in `test_optional_tts_setup.py` + 2 in
`test_optional_setup_acquisition.py`; P03-C's two are `test_a_redirected_folder_or_base_python_is_refused[env]` (the
`"env"` parameter added to that `@POSIX_ONLY` list) and
`test_a_tampered_pyvenv_cfg_is_refused[executable = <root>/env/.venv/bin/python3.12-pyvenv.cfg executable]` (P03-C
rewrote the executable case for `env/.venv` and kept the earlier place `<root>/.venv/bin/python3.12` as a second case:
the new node id is the `env/.venv` one). Controls through the gate's own `pytest_reports.skip_policy_problems` on `ce75`'s
84 real skips: old policy 1 problem (58 over 56); new policy 0; a 59th matching skip 1 problem (59 over 58); an unrelated
reason 1 (unexpected); a near-miss reason with one extra character 1 (the pattern stays anchored). Bounded focused gate
`2026-12-08_171531_focused_0483` on `2a0c6ec` **PASS**: `test_optional_tts_setup.py`, `test_optional_setup_acquisition.py`,
`test_macos_p1b_gate.py` and the policy self-test `test_a_skip_the_policy_names_passes_only_within_its_limit` (plus the
guard): 396 collected, **318 passed, 0 failed, 78 skipped, all within policy** (`posix-venv-interpreter-links` 58,
`posix-process-groups-p5a` 18, `no-symlink-privilege` 1, `windows-real-symlink-privilege-not-held` 1). PRE-P04-WIN's other
1,244 passes were reused, not repeated.

**Step B — package skeleton (`5ed1d0b`).** `src/act/` with `__init__.py`, `__main__.py` and the approved packages of
sections 4 and 6: `app`, `core` (`importing`), `media` (`ffmpeg`, `artwork`, `m4b`), `runtime` (`bootstrap`, `env`,
`process`, `macos`, `assets`, `maintenance`, `setup`), `ui`, `resources`, `features` (`tts` with `audio`, `edge`,
`engines`, `engines/omnivoice`, `speech`; `mp3`, `m4b_converter`, `m4b_maker`, `m4b_metadata`, `cover_image`): 31 files.
Every `__init__.py` is a docstring and nothing else (no import, no state, no `__version__`: the one version authority
stays `scripts/shared/version.py` and becomes `act/core/version.py` in P04-B). Data folders (`resources/voices/omnivoice`,
`runtime/stage0`, `features/tts/speech/data`) appear with their files in P04-C (Git keeps no empty folder).
`source_probe.PACKAGE_TOP_LEVEL` fixes what may stand at the top of `src/act`.

**Step C — the script-entry prologue (`src/act/__main__.py`, between its two marker comments).** Standard library only
(`sys`, `pathlib`). It walks the entry file's own resolved parents to the nearest folder named `act` that holds
`__init__.py` and stands in a folder named `src` (no `parents[N]`: an entry may sit at any depth, and the folder it
finds always contains the entry, so it is that copy's own tree, never an ancestor's or the working directory's); refuses
with exit status 1 and a message when there is none; sets `sys.path` to that `src/` followed by every earlier entry that
is not inside the package (Python's script-folder entry is dropped, so nothing in the package is importable by a bare
name); imports `act` and refuses (exit 1) unless `act.__file__` is that `src/act/__init__.py`. No working directory,
`PYTHONPATH`, shell, `site`, installed package, `.pth`, editable install, system Python, root `.venv` or base environment
is consulted; `-I` and `-B` are untouched. No generic shim: entries import `act.*` absolutely, and a bare import of a
package folder fails. **How later entries use it:** each process entry that P04-B/P04-C moves into the package (the
bootstrap, the cleanup coordinator, the optional-setup worker, the Kokoro worker, the OmniVoice worker, the guardian and
launch gate, the long-path probe, and probes that are `-c` strings today) begins with the same block, copied exactly
after its docstring and `from __future__`, is added to `source_probe.PROCESS_ENTRIES`, and is never imported as a module;
`test_every_process_entry_begins_with_the_identical_prologue` holds every listed entry statement-for-statement equal.

**Step D — `act/__main__.py` now.** It is the package entry contract only: `python -m act` from `src/` (no `-I`; under
`-I` Python itself never puts the working directory on the path) and the file run as a script both run the prologue and
then **refuse with exit status 2**, naming the two `Setup_and_Run` launchers; nothing else starts and nothing is
written. There is no delegation to `scripts/launcher.py` and no second start-up path; the `.bat`, the `.command`,
`config.toml`'s `entry_point` and the bootstrap's `launch_gui` still use `scripts/launcher.py` unchanged. **Fully active in
P04-B/P04-C:** when the launcher moves to `act/app/`, `main()`'s body starts the window, the bootstrap starts this file as
a script (with the prologue), `entry_point` and the launchers change with it, and the release packager ships `src/act` in
the same atomic checkpoint.

**Step E — isolated and pre-environment imports (actual execution, HOME-PC).** Interpreters were classified by the app's
own checks before running: managed CPython `env\python\cpython-3.12.15-windows-x86_64-none\python.exe`
(`uv_runner.managed_python`, `BUILD` 20261009 = the pin), base `env\.venv\Scripts\python.exe`
(`bootstrap.execution_problem()` empty), Kokoro `env\.venv-engines\kokoro\Scripts\python.exe` and OmniVoice
`env\.venv-engines\omnivoice\Scripts\python.exe` (`engine_env.identity_problem()` empty). In none is `act` installed
(`find_spec('act')` None under `-I`). Probes (the real prologue preceded by an audit hook) at the top of the package and
three packages deep in a disposable copy `…\engine probe (A b)\src\act` with no `env/`, run with `-I -B` from an unrelated
folder: on all four interpreters exit 0; `act` is the copy's own; `src` first on `sys.path`; no package folder on the path;
only standard-library modules added (27, all `pathlib`'s); **0** write, network, process, removal or registry events;
about 0.04-0.05 s each. The real `src\act\__main__.py` under each: exit 2 with the message. The real `src\` unchanged
(no bytecode); the copy removed. Routine tests repeat A-F and H on the base and managed interpreters every run
(`test_process_entry_contract.py`, 18): working directory elsewhere, a conflicting `PYTHONPATH` and a decoy `act` in the
working directory (with and without `-I`; the decoy, which would create a marker file, is never imported), the managed
Python with `-I -S -B` and no `env/` at all (H), refusals of a copy without `src/act/__init__.py` (even with a decoy on
`PYTHONPATH`), of entries in `scripts/`, in a bare `src/` and in an `act` package outside `src` (`lib/act`), and of an
`act` already imported from elsewhere. Mutants of the prologue (fixed `parents[1]`; package folders kept on the path; no
identity check; any `act` folder rather than `src/act`; `src` appended rather than first; the working directory instead of
the file), each caught with an unmutated control. **Not proved here:** native macOS (owed at P04-F; under `-I` the Mac's
interpreters also leave the script folder off the path, 16.43); the Kokoro and OmniVoice proofs are this agent-run probe
(optional per checkout, so not a routine test). No model loaded, no synthesis, nothing downloaded or installed.

**Step F — dual-tree verification (`5ed1d0b`).** During P04 the application's Python source is both `scripts/` (the
registry, owner-local files still excluded) and the whole `src/act` (production only, read whole, so a module nobody
reviewed is caught by the inventory instead of left out): `source_probe.package_python_files` and
`production_python_files`, the one definition the others call (no second inventory).
- `surface_discovery.application_files` and `inventory.source_files` (also `src/act`'s launch-path scripts) read it, so
  `inventory.py check` requires every `src/act` file to be named by a feature: the new **`ACT.LAUNCHER.PROCESS-ENTRY`**
  (31 sources, 29 exact behaviour ids, release-required, no native or media kind), described in `shared-workflows.md`.
- `import_closure.ROOTS` gains `src` (`act.x.y` resolves to `src/act/x/y.py`); `selection.PYTHON_ROOTS` gains `src/`.
- `verify.py`: `src` in the candidate fingerprint's untracked scopes and in the `source` digest class.
- The whole-tree guards read both trees: bare FFmpeg spawns, `have_ffmpeg`, `shutil.which("ffmpeg")`, FFmpeg
  provisioning (`test_ffmpeg_runtime_trust.py`), removed dependencies and the archive on `sys.path`
  (`test_epub_retirement.py`), with syntax errors surfacing through them. The other whole-tree scans of
  `application_python_files` (about 30 modules) still read `scripts/` only; each moves to `production_python_files` when its
  subject moves in P04-B.
- `test_application_source_boundary.py`: the tracked and untracked `src/` tree must match the approved layout (only
  `src/act`; approved top-level parts; no nested `act` or `src`; every folder holding Python is a package); legacy
  `scripts/` fixtures unchanged (a tree without `src/` reads as before).
- `test_layout_canary.py`: until the move, no `scripts/` module imports `act`, neither launcher nor stage 0 names `src`,
  and the packager ships `scripts` only.
- `test_repository_contract.py`, `selection` budgets, AST structural checks, the routine guard and the production-state
  guards: unchanged (inspected; nothing in them needed `src`). The quick gate's `import-smoke` was deliberately not
  extended (its synthetic trees carry no `src/`); the routine tests import `act` on real interpreters instead.

**New-source negative controls (synthetic trees and the real tree).** In synthetic `src/act` trees: a bare FFmpeg
command, `import lxml` and invalid syntax in a package module each fail the real guards (a clean package passes, the
control); paths outside the boundary (`src/helper.py`, `src/tools/`, `src/act_extra/`, `src/act/helper.py`,
`src/act/plugins/`, a nested `act`, a folder with no `__init__.py`) are each reported, with a clean control. Real tree:
`inventory.py check` reported exactly the 31 unmapped `src/act` files before the mapping, 0 after; a planted
`src/act/core/planted_probe.py` gave 1 problem, removed again. Changed routing (synthetic): a package module reached
through absolute `act.*` imports routes to its test (two hops) and a deleted one still finds it; a mapped module routes to
its feature tests; an unmapped or added one is an `unmapped` gap (never ignored, never widened); a package module that
does not parse makes routing through it an `unparsed` gap; `scripts/` routing unchanged; owner-local paths stay excluded
(the existing local-only tests). Mutants caught with controls: the probe reading `scripts/` only, each guard reading
`scripts/` only, an unapproved top-level part, the closure without `src`, routing without `src/`.

**Changed-selection evidence (real commit).** `verify.py --mode changed --base 2a0c6ec --plan`: INCOMPLETE as designed:
every `src/act` sub-package marker routes to `ACT.LAUNCHER.PROCESS-ENTRY`'s tests; `src/act/__init__.py` and
`__main__.py` (with `source_probe.py` and `maintenance.py`) are `over-budget` gaps with a launcher/setup regression owed,
because 40+ test modules import `source_probe`, whose `PROCESS_ENTRIES` names `act/__main__.py` (the closure counts a
named file as an edge, conservatively). Recorded, not worked around; the reviewed feature tests are still selected.

**Step G — packaging and cleanup.** The packager is unchanged (`PACKAGED_TREE = "scripts"`): its own `release.select` for
`5ed1d0b` gives **174 members per platform, identical to `9b61e2f`'s**, no `src/` member, and in `env/` only the six
manifests and locks (read-only, no archive written). `test_release_packaging.py` and `test_release_installer.py` passed
(they build both archives of HEAD in a temporary folder). **Cleanup:** `src` added to `maintenance.PROTECTED_RELATIVE`
(red first: a catalogue target widened to `src` or `src/act` was authorized; now refused, "src is protected"), with
`test_the_package_source_tree_is_never_a_cleanup_target[src|src/act|src/act/resources]` under
`ACT.SETUP.CLEAR-DOWNLOADED-DATA.SAFETY`. Not moved: `config.toml`, `dist/`, developer tools, the test tree.

**Step H — application check.** Actual execution, HOME-PC, canonical checkout, no ACT process running beforehand (another project's Python processes ran concurrently and were told apart by command line). `Setup_and_Run-audiobook-creation-tool.bat` started by ShellExecute, as a double-click does, twice: the window opened in 1.45 s and 1.37 s on the owner's saved tool (M4B Metadata, "ready"), with the six tools in the rail (screenshot). At idle exactly two processes belonged to this checkout, `env\.venv\Scripts\python.exe scripts\launcher.py` and the managed CPython it starts on `scripts\launcher.py`, and the window had no child process: no setup, uv, download or other warm-path subprocess. WM_CLOSE: the window's process exited in 0.08 s and 0.07 s, and nothing of this checkout remained 5 s later. `settings.json` unchanged (every key; the check never writes it), and the environments' markers, the engine list, uv's package cache and the models unchanged. Not run: narration and tool workflows (no application code path changed), a performance comparison (two samples, a different timing method from the baseline's). The owner's v0.8.2 application was not running.

**Step I — verification.** All on HOME-PC with `env\.venv\Scripts\python.exe`.
- Before committing, direct pytest over the 19 affected modules: 1,707 passed, 0 failed, 1 skipped.
- Focused gate `2026-12-08_174126_focused_33ba` on `5ed1d0b` (43 modules by path, from the changed plan's 40 selectors plus the affected guards, and 14 `test_r3_privacy.py` nodes, leaving out D-90-6's sealed-run test; plan COMPLETE, 0 withheld, 0 gaps): **FAIL**. 2,933 collected, **2,879 passed, 1 failed**, 53 skipped all within policy; cleanup, process ownership, coverage inventory and tree PASS. The failure was this checkpoint's: `test_macos_p1b_gate.py::test_every_feature_has_exactly_one_macos_standing_derived_from_the_census` (MAC-027), because the new feature had no entry in `coverage.json`'s `macos` block. Corrected in `597944c` the way that block documents for a feature added after the census (pending, P7, its source named; native macOS owed at P04-F). The run stays a recorded FAIL.
- Bounded focused gate `2026-12-08_175322_focused_b6ed` on `597944c` (`test_macos_p1b_gate.py`, `test_verification_coverage.py`, `test_process_entry_contract.py`, `test_application_source_boundary.py`, `test_layout_canary.py`): **PASS**, 134 passed, 0 skipped; `33ba`'s other 2,879 passes reused (only the `macos` block changed).
- Quick gate `2026-12-08_175502_quick_33e2` on `597944c`: **FAIL on `doc-links` only**, the owner-local deletions of `files/plans/ACT-v0.8.2-Application-Closeout.md` and `ACT-v0.8.2-Phase9A-Review.md` (never restored); docnames, docs, json-validity, deps (`uv lock --check` offline, three projects), config, import-smoke, cleanup, coverage-inventory and tree PASS.
- Collection **15,960** (PRE-P04-WIN 15,923; +37: 18 entry-contract, 10 boundary, 1 canary, 3 cleanup, 5 routing tests). `inventory.py check` **0 problems, 270 features**.
- Not run: the full gate (owed once per phase before P04 closes; D-90-6 and the num2words oracle first), native macOS, journeys, installation, synthesis. Manifests, locks, pins, `AGENTS.md`, launchers, stage 0 and `config.toml` byte-identical to `9b61e2f`; `master` `cf2ab5b`, `0.8.2` `e5433d0` and `v0.8.2` (`7f7ffc9`) unchanged.

**Remaining limitations and obligations.** Native macOS execution of the entry contract and the dual-tree guards (P04-F;
nothing here is macOS evidence). The full gate owed once per phase before P04 closes, after D-90-6 and the num2words
oracle are decided. P04-B obligations: D-90-1 first; the ten journey/adapter/scaling files that reach into `scripts/`;
`act.__version__` from `core/version.py`; every whole-tree `application_python_files` scan moves to
`production_python_files` with its subject; each moved process entry gets the prologue and its `PROCESS_ENTRIES` entry;
`routine_context.LAUNCH_ROOTS` names `src/act/__main__.py` (real app launch) and the moved bootstrap; the layout canary
of this checkpoint is inverted; P04-B and P04-C land together with the launchers, `entry_point` and the packager (ship
`src/act`), so no candidate ZIP is ever built from a broken intermediate state. Carried: the macOS stand-in orphan
(D-90-1), bounded network-isolation evidence, the released-v0.8.2 Mac baseline (P04-F/P08-C), Windows native refusals not
performed (16.43), the Mac UI observations, the TTS-start numpy memory (P05/P06-A), the bootstrap exit delay (P05-C).
Pending decisions: D-90-1 (before P04-B), D-90-3, D-90-4 (P04-E), D-90-5, D-90-6 and the num2words oracle (before the next
Windows full gate).

### 16.48 Next action — STOP for review

STOP for the planning/review agent's independent review of P04-A and for the owner's D-90-1 decision; P04-B is not
authorized. Not self-accepted. Accepted progress: P03 100%, P04 0%, overall 40%.

### 16.49 D-90-1 outcome — replacement coverage before retirement (DONE 2026-12-08, HOME-PC, Claude Code)

**Assignment.** The owner approved the D-90-1 coverage review (extractions E1–E5) and assigned their implementation
before any retirement: keep every journey, adapter, qualification scenario and baseline through this checkpoint (P04-B/C
is a later assignment); no full gate, download or environment rebuild. Start `6bdd512`; commits `ddc5b71` (tests,
coverage, skip rule, feature-map prose) plus a documents commit. Nothing under `scripts/` changed; no journey, adapter,
runner, qualification scenario, scaling file or baseline was edited or removed.

**E1–E5 (Windows evidence, HOME-PC, `env\.venv\Scripts\python.exe`).** Each has one targeted negative control (a mutant
applied by a scratch pytest plugin at setup, never a tree edit) and an unchanged-code run.

| | Node(s) | Asserts | Negative control | Result |
|---|---|---|---|---|
| E1 | `test_close_during_work.py` `[converter-plain]`, `[converter-forced]`, `[maker-plain]`, `[maker-forced]` (native-desktop, real-app-launch; withheld from routine gates, run by a driver that calls the module's own functions) | A real disposable ACT, started suspended in a kill-on-close Job (no breakaway), is sent WM_CLOSE once its state is RUNNING and an FFmpeg has encoded for 3 s: exit 0 within 60 s, no Tcl/fatal marker, no dialog, no owned FFmpeg alive 1.5 s later (Job members by identity, image and creation time, not a process group), nothing published under a final name, guaranteed cleanup confirmed on every path. Forced arm: the two accidental root holders emptied and a full collection run on a worker thread after `main()` returns. | `test_with_the_apps_stops_bypassed_the_observer_finds_the_ffmpeg_left_behind` (Maker): both application stops removed (`stop_media_children`, `cancellable`), the observer must find the encode left behind and the cleanup must end it. Routine: `test_the_observer_finds_an_owned_process_that_outlived_its_detaching_parent_and_ends_it` (a DETACHED_PROCESS child whose parent exited). | 4/4 PASS: exit 0 in 0.09–0.17 s, the FFmpeg seen 3.03 s, no survivor, nothing published, nothing under `.work`; forced arms: one full collection on the worker, no unraisable, the root still held by the application. Control PASS: the Maker encode (pid 7012) survived, was found and ended. Routine node PASS (3 of 3 runs). |
| E2 | `test_tts_worker_concurrency.py::test_cancel_pressed_with_requests_in_flight_settles_in_time_asks_nothing_more_and_publishes_nothing` | Real TTS panel, fake Edge service (0.3 s per request), 2 files × 40 sentences, 2 workers: Cancel pressed through the panel's button with at least 2 requests in flight; CANCELLED within 5 s; no request for 1.5 s after; fewer than all 80 asked; no destination and no MP3 outside `.work`. | `e2-engine-never-hears-cancel` (the run's `cancel_check` always False): FAIL, never CANCELLED. | PASS |
| E3 | `...::test_pause_pressed_mid_file_stops_at_the_file_boundary_and_resume_publishes_both` | Direct route, 1 worker, 2 files (12 and 6 sentences): Pause pressed after the first request; PAUSED; the active file publishes all 12 requests, the queued file makes none, nothing for 1 s; Resume reaches SUCCEEDED with 6 distinct requests; both outputs are MP3 (ffprobe codec) longer than 0.5 s. | `e3-pause-press-lost` (`TtsPanel.pause` does nothing): FAIL, never PAUSED. | PASS |
| E4 | `test_metadata_panel_branches.py::test_declining_remove_series_numbering_starts_nothing_reserves_nothing_and_writes_nothing` | Three imported books; No to "Remove series numbering?": asked once, not running, IDLE, no reservation, no run folder, no worker, no plan, the output base empty, every source byte-identical. | `e4-ignore-the-answer`: FAIL ("no run folder was reserved": it reserved `m4b_metadata`). | PASS |
| E5 | `test_launcher_smoke.py::test_a_converter_run_keeps_going_while_another_tool_is_shown_and_publishes_every_chapter` | Real launcher and Converter, a real 3-chapter M4B split; the second chapter's encode is held while Cover Image is shown (Converter container unpacked, still RUNNING) and the Converter shown again (same container and panel); SUCCEEDED with the three MP3s of about 2.0 s each and three encodes. | `e5-switch-tears-down-the-panel` (switching destroys the panel left): FAIL (TclError). | PASS |

Measured while building E1 (Windows, recorded in the Converter and Maker feature maps): a split chapter's encoder reads
its PCM from the application through a pipe, so it reaches end of input and ends with the application even with both
stops removed; no survivor control is possible there without changing the product, so the control is the Maker's. The
Maker's first FFmpeg steps are ~1 s duration measurements; the readiness bar (3 s of one FFmpeg) puts the close inside
the encode. No production defect was found.

**Coverage.** `coverage.json` maps the nodes beside the existing journey evidence (all journeys kept): E2
`ACT.TTS.CANCEL.NATIVE`; E3 `ACT.TTS.PAUSE.NATIVE`; E4 `ACT.METADATA.DECLINED`; E5 `ACT.LAUNCHER.SWITCH-DURING-WORK`; E1
`ACT.CONVERTER.CLOSE-DURING-WORK` (converter arms), `ACT.MAKER.CLOSE-DURING-BUILD` (maker arms),
`ACT.SHARED.CLOSE-DURING-WORK` (all four), `ACT.GATE.SHUTDOWN-CONTROLS` (the control and the routine observer node).
`verification.json`'s darwin rule `windows-process-and-job-mechanics` admits the six E1 ids (108 to 114, reason
"Windows Job Object containment"); no census or historical macOS standing was edited.

**Gaps reconciled (no retirement).**
- *Other close-during-work cases:* E1 covers the Converter and Maker only. TTS, MP3, Metadata and Cover close and
  forced-landing journeys keep their native evidence (routine partials: every panel reaches close,
  `test_close_stops_media_children.py`; `test_tk_teardown_on_main_thread.py`; `test_root_lifetime.py`'s heavy nodes).
  `shutdown.close-during-folder-scan` stays (routine partials `test_job_ui.py::test_closing_during_an_active_scan_is_quiet_and_final`,
  `test_import_coordination.py::test_closing_while_a_worker_is_active_cancels_and_joins_it`, in-process only).
- *Converter typed quality through encoding:* MISSING as a pytest assertion. The pieces exist (the frozen options,
  `test_m4b_commands.py`'s `-q:a` mapping), but only `converter.whole-book-replace-metadata` checks that a typed quality reaches
  the encoded file (bit rate below 160 kbit/s).
- *Late-chapter Cancel time bound:* MISSING at the journey's budget.
  `test_m4b_continuous.py::test_cancel_during_a_late_chapter_reaps_both_processes_and_keeps_the_finished_book` asserts
  settlement under 10 s; the 5 s budget is asserted only by `converter.cancel-during-encode`.
- *N1 (layout, wheel, relaunch):* not built. Equivalent evidence stays the journeys `launcher.six-tools-at-three-sizes`
  (physical clicks at 920×600, 1024×720, 1400×900, controls wholly on screen, the minimum size against a smaller request),
  `maker.wheel-over-a-long-book` and `mp3.typed-values-survive-first-import` (real wheel events; the MP3 Summary log), and
  `launcher.settings-survive-relaunch` (real relaunch from the isolated settings file, size not carried). Routine partials:
  default-size layout tests, wheel binding tests, in-memory `last_tool` restore.
- *m4b-scaling:* kept runnable with `reference.json`, `recipe.py` and `README.md` until a reviewed plan covers every
  budget and the pinned digests (`test_m4b_continuous.py` reads `scaling/reference.json` for the qualified builds).
- *edge-low-memory:* kept until real Edge under a real memory limit is covered.
- *macos-native-dialogs, macos-visual, macos-kx10:* kept pending explicit dispositions; N3 addresses kx10 only.
- *Synthetic-runner orphan:* `test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass` kept pending review
  of its interrupted-qualification contract; the existing evidence stands (macOS orphan, PRE-P04-R1; none on Windows,
  `2026-12-08_155304_focused_92b6`); not reproduced.

**P04-B/C dependency map (what must land with the source move and the packager).**
- `helpers/inventory.py` (the coverage inventory, run by every gate and `inventory.py check`) loads
  `acceptance_runner.py` by path for the scenario registry; the runner imports `journeys.common`; the journeys import the
  platform adapters; `adapters/macos/app_session.py` puts `scripts/shared` on `sys.path` and imports `child_ownership`,
  and `adapters/macos/app_launcher.py` imports `shared.child_ownership` after the portable launcher puts `scripts/` on the
  path. Moving `scripts/shared` breaks the inventory check unless both adapter imports move in the same commit.
- `verify.py` imports from `IMPORT_ROOT` (`scripts`): `tts.engines.registry` (deps, l. 221), `shared.uv_runner` (deps,
  l. 281), `shared.config` and `shared.version.VERSION` (config, ll. 409–410); they move with the modules.
- `helpers/routine_context.LAUNCH_ROOTS` names `scripts/launcher.py` (real app launch); it gains `src/act/__main__.py` and
  the moved bootstrap.
- `test_close_during_work.py`'s child and E5 import `launcher`, `shared.*` and the Converter/Maker modules from
  `scripts/`; the journeys' cleanup and first-run helpers and `qualification/*` read `scripts/` paths; the ten
  journey/adapter/scaling files of 16.47 stay the list to change.
- `test_m4b_continuous.py` reads `scaling/reference.json`; the scaling folder stays until its own disposition.
- The packager ships `src/act` in the same change as the launchers and `entry_point` (16.47), so no candidate ZIP is built
  from an intermediate state.

**OmniVoice previews (separate pre-merge deliverable).** Recorded as owed before v0.9.0 merges, not part of this
checkpoint: the weights' and tokenizer's terms, the publication and consent basis for the six bundled voices, and the
owner's listening check remain outstanding.

**Retain / replace / retire (revised; nothing retired in this checkpoint).**

| Infrastructure | Disposition |
|---|---|
| `shutdown.converter-close-during-work`, `-forced-landing`; `shutdown.maker-close-during-work`, `-forced-landing` | Replaceable on Windows by E1; retained until a native macOS counterpart or an explicit macOS disposition |
| `control.act-orphan-seen-without-the-stop` | Replaceable by E1's control and routine observer node; retained with the above |
| `tts.cancel-during-narration`, `tts.pause-at-file-boundary`, `metadata.confirmation-declined`, `launcher.switch-tools-during-work` | Replaceable by E2, E3, E4, E5 (in-process, real panels); retained this checkpoint |
| TTS, MP3, Metadata, Cover close and forced-landing; `shutdown.close-during-folder-scan`; `control.forced-landing-sees-the-crash`, `control.act-crash-seen-with-the-root-released` | Retain (no replacement) |
| `converter.whole-book-replace-metadata` (typed quality), `converter.cancel-during-encode` (5 s) | Retain; the two missing assertions above are owed first |
| `launcher.six-tools-at-three-sizes`, `launcher.settings-survive-relaunch`, `maker.wheel-over-a-long-book`, `mp3.typed-values-survive-first-import` | Retain until N1 |
| `m4b-scaling` with `reference.json`, `recipe.py`, `README.md` | Retain (reviewed budget and digest plan first) |
| `edge-low-memory` | Retain (real Edge under a real memory limit first) |
| `macos-native-dialogs`, `macos-visual`, `macos-kx10` | Retain pending dispositions (N3: kx10 only) |
| `acceptance_runner.py`, `adapters/`, `journeys/` (the remaining scenarios), the synthetic-runner orphan test | Retain (consumers above; orphan pending review) |

**Verification.** All on HOME-PC with `env\.venv\Scripts\python.exe`.
- Direct pytest before committing over the four changed test modules and the meta-guards (`test_macos_p1b_gate.py`,
  `test_verification_coverage.py`, `test_routine_guard.py`, `test_execution_plan.py`,
  `test_verification_gate_contract.py`), the five heavy E1 nodes deselected: 635 passed, 0 failed. Run directly, the
  heavy nodes are refused by the routine guard, as declared.
- E1 heavy arms through the scratch driver (the module's own `close_during_work`, `closing_problems` and
  `control_problems`) on the committed test code: converter-plain, converter-forced, maker-plain, maker-forced and the
  Maker control all PASS. Earlier attempts recorded and corrected: a 30-minute mono book split in 2.4 s before any FFmpeg
  had worked a second (inputs lengthened, readiness loop ends on a terminal state); a close timed on a Maker measurement
  step and the Converter's pipe-bound encoder made the first control FAIL (readiness 3 s; control Maker-only).
- Negative controls: E2–E5 mutants each FAIL as stated above; E1's control as stated above.
- Changed-mode plan against `6bdd512`: COMPLETE (14 selectors, 0 withheld, 0 gaps; the heavy E1 nodes left out by the
  planner).
- Focused gate `2026-12-08_201839_focused_e3ef` on `ddc5b71` (the changed plan's 13 selectors plus
  `test_macos_p1b_gate.py`, `test_routine_guard.py`, `test_execution_plan.py`; plan COMPLETE, 0 withheld): **PASS**,
  932 passed, 0 skipped; cleanup, process ownership, coverage inventory and tree PASS.
- Quick gate `2026-12-08_202825_quick_f5b2` on `ddc5b71`: **FAIL on `doc-links` only**, the owner-local deletions of
  `files/plans/ACT-v0.8.2-Phase9A-Review.md` and `ACT-v0.8.2-Application-Closeout.md` (never restored); docnames, docs,
  json-validity, deps (`uv lock --check` offline, three projects), config, import-smoke, cleanup, coverage-inventory and
  tree PASS.
- Collection **15,970** (P04-A 15,960; +10: six E1, two E2/E3, one E4, one E5). `inventory.py check` **0 problems,
  270 features**.

**Not run.** The full gate, native macOS, the journeys, installation, synthesis, downloads, environment rebuilds.
HOME-MacOS owes, for macOS evidence: a focused gate over the changed modules on the Mac, which must show E2–E5 passing
natively and the six E1 ids skipped under `windows-process-and-job-mechanics` and nothing else; and a native macOS close
proof for the Converter and Maker (POSIX containment, `test_macos_p1b_gui_containment.py`'s pattern) before the Windows
E1 arms can stand for both platforms. Nothing here is macOS evidence. `master`, `0.8.2` and `v0.8.2` unchanged.

### 16.50 Next action — STOP for review

STOP for the planning/review agent's independent review of D-90-1's replacement coverage and for the owner's retirement
decision; P04-B is not authorized. Not self-accepted. Accepted progress: P03 100%, P04 0%, overall 40%. (Reviewed since: 16.51.)

### 16.51 D-90-1-R1 outcome — native macOS replacement verification and equivalence closure (DONE 2026-12-08, HOME-MacOS, Claude Code)

**Accepted (recorded from the D-90-1-R1 assignment, the planner's independent review).** **P04-A QUALIFIED PASS /
ACCEPTED**; accepted progress P03 **100%**, P04 **16.7%** (P04-A of A–F; B–F pending), overall **40%**. **D-90-1: the
owner chose Option A** (selectively retire orchestration while preserving meaningful coverage); that approves no specific
removal. **D-90-1 E1–E5 QUALIFIED PASS as additive Windows coverage**; no journey or infrastructure retirement approved.
The "P04 0%" lines of 16.47–16.50 are the state when they were written.

**Assignment.** Native macOS evidence for E1–E5, the review's replacement-assertion gaps closed, a repeatable way to run
the heavy E1 nodes, nothing retired. Start `0d58fcc`; commits `fa5f7f8` (tests, scenario, coverage, feature-map prose),
`3200183` (the runner's held-lease verdict) plus a documents commit. **Nothing under `scripts/` or `src/` changed**; no
journey, adapter, runner, qualification scenario, scaling file or baseline was removed or edited;
`files/tests/routine_effects.py` is byte-identical. Interpreter `env/.venv/bin/python` (CPython 3.12.15, Tk 9.0.4,
pytest 9.1.1), adopted FFmpeg/FFprobe 9.0.1, macOS 27.0.1. Nothing installed, downloaded or rebuilt. Baseline at
`0d58fcc` before any edit: E2–E5 4 passed, the six E1 ids skipped.

**The review's findings, closed.**
- *E2 (B1).* Two gaps, not one: the test judged requests only after CANCELLED, and its fake replaced `run_edgespeak`,
  the function holding production's per-attempt Cancel check, so it counted calls rather than requests. It now replaces
  `edge_tts.Communicate` (the journey's own seam), records each request's start with a monotonic time, holds both files
  inside a request, presses Cancel, lets one held request answer successfully and leaves the other for production to
  abandon, and judges "no further request" **from the press**. 5 s, 1.5 s and no-publication unchanged. Control:
  `test_a_request_opened_while_cancelling_is_seen_even_though_the_run_ends_cancelled` (one request opened while
  cancelling: CANCELLED in time, quiet afterwards, nothing published, and the request is seen). Also a deaf-Cancel mutant
  (never CANCELLED). 25 of 25 repeats passed.
- *E4 (B2).* Unsaved edits of each kind (a shared value, Book 1's title, Book 2's title and chapter titles, Book 2
  showing) are typed first; the workspace, observation store, Book numbers, position, every shown field, chapter box and
  readbacks must be equal before and after the No, and Book 1 keeps its edit. Control: a decline that quietly clears one
  field passes every earlier assertion and fails the comparison.
- *E5 (B3).* The shell's own rail control (macOS: the sidebar label's `<Button-1>`; elsewhere the rail button) on a
  **mapped** window (Tk 9 on Aqua delivers no generated pointer event to an unmapped one); real viewability of the shown
  and hidden panel; the run is released **while hidden** and must publish chapter 2, reach chapter 3 and move its progress
  display; back on the same panel it is still RUNNING; three outputs checked as MP3 of 2 s. Mutants caught: switching
  pauses the run; the control does nothing; the old panel is not hidden; progress stops redrawing while hidden. 12 of 12
  repeats passed.

**Found and not changed (for review).** A registered contract of `ACT.TTS.CANCEL.NATIVE` is "No further request is made
after the click". `run_edgespeak` reads the Cancel latch and then creates the request without holding it, so a thread
caught between the two by the click opens that one request. Reproduced deterministically (latch set right after the
first look: one request started afterwards, abandoned after 0.26 s, `ConversionCancelled`, no clip left). E2 presses
only when no thread can be there, so it proves "no request that was not already being issued". The journey never
asserted anything between click and settlement. No code or contract was changed: accept the wording as meaning that, or
order the check with the request (an application change).

**E1 on macOS — `files/tests/test_macos_close_during_work.py`.** It shares the Windows module's disposable application,
inputs, results and judgements (`_CHILD`, `make_inputs`, `Closed`, `read_results`, `closing_problems`,
`control_problems`); every new behaviour of the shared child is switched by a config key only macOS sets, except the
control arm's third line, which replaces a function that returns `None` on Windows anyway.
- *Ownership and identity:* the application runs in its own session with its own containment; the observer owns a process
  by a per-run token in the environment the kernel recorded (inherited whatever session, group or parent it ends up
  with), or by having seen it as a child or group member of an owned process (Apple platform binaries hide their
  environment), and identifies it by pid and kernel start time. Only such an identity is signalled. A lifeline pipe ends
  the application if its test process goes (checked once: ended 0.06 s after its owner was SIGKILLed).
- *Close:* `plain` and `forced` run the red button's command inside the process (as the macOS journeys do); the two quit
  nodes have macOS deliver an application Quit from outside (`NSRunningApplication.terminate`, no Accessibility grant),
  arriving as menu Quit / Cmd+Q. Neither is a physical click.
- *Results (final run, `3200183`):* converter and Maker × red button plain, red button forced, macOS Quit: exit 0 in
  1.15–1.22 s, closed 3.0–3.1 s into one encode, no owned process left, nothing published, nothing under `.work`; forced
  arms: one full collection on the `forced-landing` worker in 0.002–0.003 s, no unraisable Tk call, root held by the
  application. Control (Maker, both stops **and** containment removed): the encode survived as a child of `launchd`, was
  found and then ended (cleanup held 1, none left).
- *Observer's own control (routine, no application):* a parent starts a Python child and `/bin/sleep` in sessions of
  their own and exits; its process group is then empty; the observer holds both and ends them; an unowned bystander is
  not signalled. A group-only observer mutant and a token-only mutant each fail it.
- *Limits:* a process that hides its environment and loses its parent between two looks (0.1 s) would be missed (ACT's
  FFmpeg does not hide it); the control is the Maker's only (16.49: the Converter's encoder is pipe-bound; not re-measured
  on macOS); if the test process is killed **during the control**, containment is off and that one encode runs to its own
  end. No macOS replacement shows the forced arm can see the `Tcl_AsyncDelete` crash: that stays with the retained
  `control.forced-landing-sees-the-crash` and `control.act-crash-seen-with-the-root-released`.

**Heavy-test execution (both platforms).** New qualification scenarios `close-during-work` (Windows, 5 nodes) and
`macos-close-during-work` (7 nodes), run by `qualification/close_during_work.py` (GATE.md "Closing the application during
work"):
`verify.py --mode qualification [--platform macos] --scenario <name>`.
The runner runs exactly the policy's `pytest_nodes` as a pytest session of this checkout (same `conftest.py`, routine
guard and production-state guard); **`verify.py` alone sets the grant**, on that stage, as it does for a full run's pytest
stage, and `routine_effects.admitted` still admits each node only what its own module declares. Admission: refused under
routine verification; BLOCKED without the grant (run directly: `outputs/d901r1-control-nogrant`, exit 2), without a
logged-in desktop, or while another native run holds the desktop lease. Evidence: one check per node id, JUnit, log and
each arm's `facts.json`, status, stderr and forced record. The plan line `activation` still prints "owner authorization
required for every run", older wording than GATE.md's "deliberate agent run"; unchanged here.
`test_routine_guard.py::test_every_node_a_scenario_runs_is_a_declared_heavy_node_of_exactly_that_scenarios_effects`
holds the node list to the modules' declarations. Scenario-name pins updated in three gate self-test files.
Windows skip policy: new exact rule `native-macos-close-during-work` (8 ids), **not yet observed on Windows**.

**Retirement matrix, assertion level (nothing removed).** "J" = journey. Windows evidence is 16.49's (`ddc5b71`) and
predates this checkpoint's edits; none of it was rerun here.

| | E1 close during work | E2 Cancel | E3 Pause | E4 Declined | E5 Switch |
|---|---|---|---|---|---|
| Original | `shutdown.{converter,maker}-close-during-work` and `-forced-landing`; `control.act-orphan-seen-without-the-stop` | `tts.cancel-during-narration` | `tts.pause-at-file-boundary` | `metadata.confirmation-declined` | `launcher.switch-tools-during-work` |
| J assertions | RUNNING and FFmpeg busy at close; exit, status 0, no window, no owned process, no fatal; macOS no off-thread Tk call; forced: collection on a worker, root held by the app, no Tk call, < 5 s; Maker publishes nothing; control: clean exit and the orphan seen | RUNNING with ≥ 2 requests made; CANCELLED ≤ 5 s; no request 1.5 s after settling; no MP3; clean close; screenshot | Pause on screen and enabled; PAUSED; exactly one MP3; queued file asks nothing; 1.0 s quiet; SUCCEEDED; two MP3s (codec and container); clean close | asked in a real dialog; IDLE; no `.m4b` written; clean close | RUNNING; other tool viewable; run RUNNING or SUCCEEDED while hidden; SUCCEEDED; four chapters, MP3, ~900 s; clean close |
| Replacement nodes | W: `test_close_during_work.py::` `test_closing_the_app_during_real_work_...[converter\|maker × plain\|forced]`, `test_with_the_apps_stops_bypassed_...`. M: `test_macos_close_during_work.py::` `test_closing_the_mac_app_...[same four]`, `test_a_quit_delivered_by_macos_...[converter\|maker]`, `test_with_the_mac_apps_stops_and_containment_bypassed_...` | `test_tts_worker_concurrency.py::test_cancel_pressed_with_requests_in_flight_...`, `::test_a_request_opened_while_cancelling_...` | `::test_pause_pressed_mid_file_...` (unchanged) | `test_metadata_panel_branches.py::test_declining_remove_series_numbering_...`, `::test_a_decline_that_quietly_drops_...` | `test_launcher_smoke.py::test_a_converter_run_keeps_going_...` |
| Windows evidence | 16.49: 4/4 and control PASS (scratch driver); the new scenario path is unrun | 16.49: earlier, weaker E2 PASS; the strengthened test is unrun | 16.49 PASS | 16.49: earlier E4 PASS; strengthened unrun | 16.49: earlier E5 PASS; strengthened unrun |
| macOS evidence | 7/7 through the gate (`..._212647_qualification_6027`) | PASS natively | PASS natively | PASS natively | PASS natively |
| Interaction | real app and FFmpeg; buttons invoked, chooser a seam; close: W `WM_CLOSE` from outside, M red-button command inside or OS Quit | synthetic (button `invoke`), real panel, runner and engine; fake network client | synthetic; fake one level higher (`run_edgespeak`) | synthetic; confirmation seam | synthetic pointer event on a mapped window; chooser a seam |
| Beyond the J | identity-based survivors incl. orphans; nothing published for the Converter too; macOS Quit entry | no request from the press; one answered, one abandoned | request counts per file | unsaved edits and page unchanged | progress and a chapter published while hidden |
| Negative controls | stops-bypassed (both platforms); observer orphan node | request-while-cancelling; deaf-Cancel mutant | lost-press mutant (16.49) | dropped-edit control; ignore-the-answer mutant | four mutants |
| Admission | scenario or full run | routine | routine | routine | routine |
| Unique to the J | physical Alt+F4, clicks and real file dialogs (W); macOS: whole-run off-thread Tk audit (MAC-032), dialog-title contract, pictures; explicit "no window" | physical click (W), pictures, clean close after a cancelled run | physical click, control drawn on screen, MP3 container check, clean close after, pictures | real message box (W), pictures, clean close after | physical click and real file dialog (W), long book, clean close after, pictures |
| Recommended status | **Retirement-eligible after** the Windows scenario run and the reviewer accepting the unique list; forced-landing arms only while a crash control is retained | **Replaced in-process; retire only if** the unique list is accepted and the Windows run passes | **Retain** until the reviewer accepts the unique list (no change here) | **Retirement-eligible after** a Windows run, accepting the real-box loss | **Retirement-eligible after** a Windows run, accepting the unique list |

`control.act-orphan-seen-without-the-stop` is eligible only together with the Converter and Maker close arms.
On macOS the journeys' own interaction is synthetic too (in-process driver, stand-in dialogs), and every journey's
"clean close" there also carries the off-thread Tk audit; no replacement has that audit.

**Kept runnable and mapped (unchanged).** All journeys, adapters and `acceptance_runner.py`; TTS, MP3, Metadata and Cover
close and forced landing; `shutdown.close-during-folder-scan` and the crash controls;
`converter.whole-book-replace-metadata` (typed quality, still no pytest assertion) and `converter.cancel-during-encode`
(5 s bound, likewise); the N1 journeys (sizes, wheel, relaunch); `m4b-scaling` with `reference.json`, `recipe.py`,
`README.md` and the baselines; `edge-low-memory`; `macos-native-dialogs`, `macos-visual`, `macos-kx10`;
`test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass` (its macOS orphan seen again in the focused run:
a stand-in `qualify.py` under `launchd`, which ended on its own).

**P04-B/C dependency map — additions to 16.49's.**
- `qualification/close_during_work.py` is a new consumer of `adapters/{macos,windows}/native_input.py`
  (`desktop_status`, `DesktopLease`, `DesktopUnavailable`) and of `qualification/common.py` (whose `code_digest` and
  `SCRIPTS` name `scripts/`). Retiring adapters needs the lease kept or moved.
- `test_macos_close_during_work.py` imports `shared.child_ownership` and `shared.child_guardian` (including private
  `_all_pids`, `_environment`, `_has_exited`) and, through the shared child, `launcher.LauncherApp._on_close` and
  `subprocess_utils.enable_containment`.
- E2 patches `tts.epub2tts_edge.epub2tts_edge` (`edge_tts.Communicate`, `run_edgespeak`).
- The heavy node ids are named in `verification.json` (`pytest_nodes`, `pass_requires`, the Windows rule's `nodeids`): a
  moved or renamed module must change them in the same commit.

**Verification (HOME-MacOS, agent-run, sequential; evidence in `files/dev-work/verification-gate/outputs/`).**

| Run | Commit | Result |
|---|---|---|
| `2026-12-08_210822_qualification_a95f` | uncommitted tree on `0d58fcc` | PASS 7/7; development run, not formal evidence |
| `2026-12-08_211700_qualification_a3f2` | `fa5f7f8` | PASS 7/7 |
| `2026-12-08_211817_focused_8191` (38 selectors: the changed plan's 35 plus child ownership, macOS containment, close-stops-media) | `fa5f7f8` | **PASS**: 1,885 collected, 1,735 passed, 0 failed, 150 skipped within policy, 0 withheld, 438 s |
| `2026-12-08_212555_quick_62f6` | `fa5f7f8` | PASS |
| `2026-12-08_212632_qualification_227d` (desktop lease deliberately held) | `fa5f7f8` | **FAIL** — the defect `3200183` fixes; kept |
| `2026-12-08_212639_qualification_387b` (lease held) | `3200183` | BLOCKED, as intended |
| `2026-12-08_212647_qualification_6027` | `3200183` | **PASS**, 11 checks, 7 runs |
| `2026-12-08_212749_focused_4055` (the guards that read the runner) | `3200183` | PASS: 283 passed, 9 skipped within policy |
| `2026-12-08_212823_quick_ba31` | `3200183` | PASS |

Changed plan against `0d58fcc`: COMPLETE (35 selectors, 2 static checks, 0 withheld, 0 gaps; 8 obligations: two journeys,
the Windows platform and the five heavy functions). Collection 15,984 on macOS; `inventory.py check` 0 problems, 270
features. **Skips:** the six Windows E1 ids skip only under `windows-process-and-job-mechanics`, each named by id (their
real macOS skips judged by the gate's own `skip_policy_problems`; an unnamed id and an altered reason each refused). The
focused run's 150: 26 `windows-process-and-job-mechanics` (the routine E1 observer node, 12 close-stops-media, 13 Media
Foundation), 104 `windows-gate-harness`, 9 `windows-dialog-containment`, 5 `windows-design-shell`, 3
`windows-filesystem-mechanics`, 1 `local-fixture-absent`, 1 `work-area-recovery-windows-only`, 1
`work-area-process-creation-time-windows-only`.

**Not run.** The full gate, the journeys, `test_macos_p1b_gui_containment.py` (declared heavy, not part of this scenario;
nothing it covers changed), acquisition, installation, real synthesis, environment rebuilds, anything on Windows.

**Windows follow-up owed (HOME-PC).** (1) `verify.py --mode qualification --scenario close-during-work`, its first run
through this path, on the edited shared module. (2) A focused run of the changed modules (`test_close_during_work.py`'s
routine node, `test_tts_worker_concurrency.py`, `test_metadata_panel_branches.py`, `test_launcher_smoke.py`,
`test_macos_close_during_work.py`, `test_routine_guard.py`, `test_verification_gate_contract.py`,
`test_verify_evidence.py`, `test_macos_p1b_gate.py`), which also observes the new Windows skip rule. E5's rail control and
viewability on the Windows shell are unproved until then.

**Preserved.** Owner-local deletions and untracked entries untouched; settings, logs, historical environments, `env`'s
tooling (one standard-library bytecode cache added by first import, which the production guard excuses), worktrees, old
gate scratch and evidence as found; no output under Downloads. `master`, `0.8.2` and `v0.8.2` unchanged. OmniVoice voice
previews remain a separate pre-merge deliverable; none generated or published.

### 16.52 Next action — STOP for review

STOP for the planning/review agent's independent review of D-90-1-R1; no retirement is authorized and P04-B/C are not
authorized. Not self-accepted. Accepted progress: P03 100%, P04 16.7%, overall 40%. (Reviewed since: 16.53.)

### 16.53 D-90-1-R2 outcome — Windows verification and the Edge Cancel/request-admission correction (DONE 2026-12-08, HOME-PC, Claude Code)

**Accepted (recorded from the D-90-1-R2 assignment, the planner's independent review).** **D-90-1-R1 QUALIFIED PASS as
additive native macOS replacement coverage**; **P04-A accepted**; accepted progress P03 **100%**, P04 **16.7%** (P04-A of
A–F), overall **40%**. No specific retirement is authorized: no journey, adapter, qualification scenario or verification
infrastructure was removed here.

**Assignment.** Verify R1 natively on Windows; correct the Edge Cancel/request-admission race (16.51); close the
Converter's two missing assertions (16.49); check the close-during-work runner's lifecycle and correct stale admission
wording; reconcile the retirement matrix. P04-B/C not begun. Start `e637590`; commits `b91a81c` (the Edge correction and
its regression tests), `2dce26b` (the Converter's two assertions), `c76b61c` (wording; the runner keeps its arms'
records on a timeout) plus a documents commit. Interpreter `env\.venv\Scripts\python.exe` (CPython 3.12.15, Tk 8.6.15,
pytest 9.1.1); FFmpeg and FFprobe 9.0.1 (the proved pair of `files/runtime-data/ffmpeg-state.json`). Nothing installed,
downloaded or rebuilt. **Cross-platform production change:** `scripts/tts/edge_requests.py`,
`scripts/tts/epub2tts_edge/epub2tts_edge.py`, `scripts/tts/batch_convert.py`: native macOS verification owed (below).

**A. Windows baseline at `e637590`, before any edit.**
- `close-during-work` through the gate, its first Windows run on this path: `2026-12-08_221103_qualification_6022`
  **FAIL**, kept. All five node checks PASS (converter-plain 6.6 s, converter-forced 4.0 s, maker-plain 7.3 s,
  maker-forced 7.3 s, the stops-bypassed control 10.4 s), the session check PASS (exit 0, exactly the policy's five
  nodes), process ownership and cleanup PASS, this checkout's settings and logs unchanged, no file-manager window. The
  one failing check: "containment: the owner's default output tree is unchanged" (3,328 files before, 3,330 after).
  Cause (environment, category D): the owner's released v0.8.2 copy, outside this checkout, was narrating an Edge
  audiobook into `Downloads\Audiobook-Creation-Tool-Outputs`; two of its chunk files were created at 22:11:06 and
  22:11:40, inside the 39 s run (names and times read; nothing opened or touched; the owner's process left alone).
- Focused `2026-12-08_221318_focused_c197` over the nine modules (the two close modules narrowed to their routine
  nodes, since a routine plan withholds the heavy ones): **PASS**, 595 passed, 0 failed, 1 skipped (the macOS observer
  node under `native-macos-close-during-work`), 513 s. The strengthened E2 and its request-while-cancelling control,
  E3, E4 and its dropped-edit control, and E5 (the shell's rail control on a mapped window, progress and a chapter
  published while hidden) pass on Windows.
- The Windows rule `native-macos-close-during-work`, first observed: `test_macos_close_during_work.py` run directly on
  Windows, 8 skipped, judged by the gate's own `skip_policy_problems` against the win32 policy: 0 problems, tally 8. An
  unnamed id, an altered reason and a ninth event are each refused.

**B. The Edge Cancel/request-admission race (16.51) — corrected.**
- *Words.* A request is **admitted** when its client is created (`edge_tts.Communicate(...)`: validation and text
  splitting, no I/O). It reaches the **network** later, when `run_request`'s own event loop runs `communicate.save`
  (name lookup, connect, WebSocket). A Cancel **arrives** when `JobController.request_cancel` records it
  (`cancel_pending`) and is **accepted** when the run's latch is set (`cancel_check`).
- *Root cause.* `run_edgespeak` looked at the latch, then created the client, with nothing ordering the two against the
  latch; a Cancel accepted in between let that request be admitted after it, and the request was abandoned at its next
  look (0.25 s). The folder route's `chunk_to_mp3` created its client with no look of its own. A look also cannot see a
  Cancel that has arrived and is waiting to latch behind another counted start (an FFmpeg spawn of the same run).
- *Correction (`b91a81c`).* `tts/edge_requests.admitted(cancel_check)`: with a controller's bound check (every Cancel
  button hands one over), the client is created inside `JobController.starting()`, the counted start FFmpeg's spawns have
  used since v0.8.x P5-H-R1. A Cancel that has arrived, latched or waiting, refuses it (`ConversionCancelled`, nothing
  created, the chunk or clip path removed as for an abandoned request); a Cancel arriving during it latches when it ends.
  Both routes, every attempt and retry (each goes through it). A bare check keeps its last look. No lock is held across
  I/O or any wait; counted starts run side by side, so requests are not serialized; the Tk thread's `request_cancel` waits
  only for client creations already under way (the boundary's existing contract for spawns); no new dependency, no
  other engine touched.
- *The linearization boundary.* "No further request after the click" holds at the latch: from the instant the click's
  Cancel is accepted, no request is admitted. A request whose admission was under way when the click arrived is
  admitted first, the latch follows it, and that request then reaches the service and is abandoned within the existing
  bound (next look 0.25 s, stop 1 s). Events the Tk loop dispatched before the button's command, and packets already
  sent, are not taken back. The contract text is unchanged; the feature map states this boundary.
- *Deterministic reproduction* (`test_cancel_semantics.py`, real `JobController`, real `run_edgespeak`/`chunk_to_mp3`,
  `run_request` and `await_unless_cancelled`; only `edge_tts.Communicate` faked). The fake client, inside its own
  creation, starts the click on another thread (as the Tk thread makes it) and waits, bounded, until the click has
  arrived; it then records whether the run had accepted it. No sleep decides the order.
  `test_a_cancel_arriving_while_a_request_is_admitted_is_accepted_after_it_and_no_request_follows[direct-first-request|direct-retry|folder-first-request]`
  and `test_a_cancel_that_has_arrived_refuses_a_new_request_before_it_has_latched[direct|folder]`. **Red on `e637590`:
  5 failed** (`files/run-temp` evidence: requests 1, 2 and the folder's 1 created after the latch; with a Cancel waiting
  to latch, both routes made their request and returned normally). **Green on `b91a81c`: 5 passed.** Negative controls
  (scratch plugin, no tree edit; no-change control 5 passed): an admission that ends before the client is created, 3
  failed (the arrived-Cancel cases rightly still pass); a bare look, 5 failed.
- *Regression (direct, on the correction):* the 22 modules that reach the Edge request paths (`test_cancel_semantics`,
  `test_edge_direct_concurrency`, `test_tts_worker_concurrency`, `test_edge_failures`, `test_edge_publication`,
  `test_edge_narration_integrity`, `test_edge_direct_pcm_assembly`, `test_assembly_on_disk`, `test_low_memory`,
  `test_tts_final_tail`, `test_tts_jobs`, `test_tts_importing`, `test_epub_retirement`, `test_macos_p5h_r1_assembly`,
  `test_edge_tts_pin`, `test_plan3_boundaries`, `test_application_source_boundary`, `test_edge_cli_m4b_interrupt`,
  `test_speech_pipeline`, `test_mp3_finalization`, `test_ffmpeg_runtime_trust`, `test_job_control`): **1,527 passed, 0
  failed, 18 skipped** (`test_macos_p5h_r1_assembly`'s macOS-only cases), 689 s. That includes E2 (two requests in flight
  together, CANCELLED within 5 s, 1.5 s quiet, nothing published), its control (a request opened while cancelling is
  still seen), E3's pause and resume, eight workers making no request after the latch, retries and back-offs, the
  refusing-request bound and the low-memory gate.

**C. The Converter's two assertions (`2dce26b`, `test_m4b_converter_journey_equivalents.py`, additive).** Real panel,
its real worker, real FFmpeg; the journeys' own books built and validated by the gate's media builders
(`media_fixtures.FixtureSet`, pinned toolchain).
- *C1, typed quality (`converter.whole-book-replace-metadata`).* Replace with three typed values, quality 5 typed into
  the spinbox, one MP3: decoded audio equals the whole source (oracle interval), 15.691 s ± 0.08, the typed tags. Measured
  (FFprobe, deterministic): **51,956 bit/s at 5, 78,524 bit/s at the default 2**, so the journey's criterion (< 160 kbit/s)
  holds but cannot tell a typed value from an ignored one on its own mono book: with the typed value ignored the file is
  78,524 bit/s and still passes it. The test keeps the journey's criterion and adds the one that discriminates: typed at
  most 0.80 of the default on the same audio (measured 0.66), and a smaller file. Controls: typed value ignored by the
  command builder (78,524 = 78,524) FAIL; a drifted default (5 = 5) FAIL. FFmpeg's encoder writes 0 in the Xing quality
  field, so the bit rate is the evidence. The journey itself is unchanged; its weak criterion is recorded (E, below).
- *C2, late-chapter Cancel at 5 s (`converter.cancel-during-encode`).* The worker on its own thread as in the
  application; once the interrupted book's first chapter is published and an encoder is working on a later chapter, the
  run's own Cancel control is invoked on the Tk thread; CANCELLED within **5 s of the click**, every FFmpeg of the run
  reaped by then, the finished book's two chapters kept and valid (MP3, durations ± 0.06 s), nothing of the interrupted
  book left (staged or published), sources unchanged. `[production]`: the journey's books on production's route, which
  is the seeking route (measured: "too little to gain"), the late chapter one of 900 s. `[continuous]`: the route forced as
  `test_m4b_continuous` forces it; the journey's looped long book is refused by that route ("timestamps not proven: a
  packet of 2032 samples"), so this case uses `test_m4b_continuous`'s recipe with four 90 s chapters, decoder and encoder
  both running at the click (on a build the route is not qualified for, the seeking fallback is asserted instead, no
  skip). Measured: CANCELLED at most **0.11 s** after the click on both routes (10 of 10 module runs; `[continuous]` 20 of
  20 after the fix below). Controls: a stop delayed 6 s ("CANCELLED 6.05 s after the click") FAIL on both; an ignored
  Cancel (never CANCELLED) FAIL on both. Found while building it: waiting for "any FFmpeg" let the click land between two
  chapters on the continuous route (its decoder runs throughout); the readiness now waits for an encoder. The journey's
  own predicate has that weakness, harmless on the seeking route it actually takes. `test_m4b_continuous.py`'s 10 s test
  is unchanged.

**D. The close-during-work runner and the admission wording (`c76b61c`).**
- *Confirmed as built:* routine admission refuses the scenario (`_refuse_under_routine`, `routine_context`); started
  directly without the gate's grant it is BLOCKED (Windows `outputs/d901r2-control-nogrant`, exit 2; macOS R1's
  `d901r1-control-nogrant`); `verify.py` grants `native-desktop,real-app-launch` to that stage alone and
  `routine_effects.admitted` still admits each node only what its own module declares (`test_routine_guard`'s
  scenario-node test); a desktop lease held by another process is BLOCKED (Windows `270e`; macOS R1's `387b`);
  a session that times out (the runner's 30-minute bound) or is interrupted is FAIL (the runner's `finish` and the gate's
  `judge_scenario`, which only ever lowers a verdict; the session check needs exit 0 and exactly the policy's nodes); the
  runner signals nothing itself: the tests end only their own Job members by identity, and the gate's own Job and cleanup
  check cover the tree. The owner's running v0.8.2 copy was untouched by every run here.
- *Corrected:* each arm's `facts.json`, status, stderr and forced record were kept only when the pytest session returned;
  on a timeout they went with the scratch. Kept now on every path (scratch proof with a simulated `TimeoutExpired`, the
  desktop faked: the committed runner FAIL with nothing kept; the corrected one FAIL with the arm's records,
  `outputs/d901r2-timeout-proof-old` and `-new`). No permanent self-test added (AGENTS.md §4).
- *Wording only, no admission change:* `routine_effects` named only a full run as the grant; it now names both sessions
  the gate grants. The plan's activation for `--mode full` and `--mode qualification --scenario` said "owner
  authorization required for every run" (pre-P01-A); it now says GATE.md's "a deliberate agent run on a quiet machine"
  (`execution_plan.DELIBERATE_RUN`; `test_execution_plan` pins it). The journey-set reason no longer calls the full run
  unimplemented. GATE.md notes the timeout evidence.
- *macOS synthetic-runner orphan (not resolved here).* Contract of
  `test_verification_gate_contract.py::test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass`: a gate
  killed while its stand-in runner works (`["sleep", 120]`) leaves INCOMPLETE and no `results.json`. On POSIX the gate
  starts every stage child in its own session (`winproc.run_supervised`, `start_new_session=True`) and a SIGKILLed gate
  has no lifeline to it, so the runner is reparented to launchd and lives out its 120 s; on Windows the kill-on-close Job
  ends it (PRE-P04-WIN saw none). Narrow remediation, owed natively on HOME-MacOS: the stand-in recipe
  (`files/tests/routine_recipes/scenario_runner.py`, reviewed bytes) records its own pid and start time in a step, and the
  test's `finally`, after its assertions, ends that one process group by identity; the contract is unchanged. A Windows
  result does not resolve it.

**E. Retirement matrix at assertion level (nothing removed; supersedes 16.51's for E1–E5 and adds the Converter rows).**
"W" Windows, "M" macOS, "J" journey.

| | E1 close during work | E2 Cancel | E3 Pause | E4 Declined | E5 Switch | C1 Typed quality | C2 Late Cancel |
|---|---|---|---|---|---|---|---|
| Original J | `shutdown.{converter,maker}-close-during-work`, `-forced-landing`; `control.act-orphan-seen-without-the-stop` | `tts.cancel-during-narration` | `tts.pause-at-file-boundary` | `metadata.confirmation-declined` | `launcher.switch-tools-during-work` | `converter.whole-book-replace-metadata` | `converter.cancel-during-encode` |
| Proven replacement assertions | real app and FFmpeg; exit 0, no fatal, no owned survivor by identity, nothing published, forced arm's collection on a worker; control finds the orphan | CANCELLED ≤ 5 s; no request admitted after the latch (now on both routes, deterministic); 1.5 s quiet; nothing published; ≥ 2 in flight | PAUSED at the file boundary; queued file silent; two MP3s (codec, duration) | asked once; nothing reserved, written or changed; unsaved edits kept | rail control on a mapped window; progress and a chapter published while hidden; same panel | typed value reaches the encoded file (bit rate vs default, same audio); tags; whole-source audio | CANCELLED ≤ 5 s from the control's command; all FFmpeg reaped by then; finished book valid; interrupted book gone; both routes |
| W evidence | `6022` and `b241`: 5/5 node checks PASS each; both verdicts FAIL on the owner's concurrent output only; a clean verdict owed | `c197` PASS; `d7dc`; regression above | `c197`, `d7dc` PASS | `c197`, `d7dc` PASS | `c197`, `d7dc` PASS | `d7dc`; 30/30 | `d7dc`; 30/30 |
| M evidence | R1 7/7 (`6027`) | R1 PASS (before `b91a81c`) | R1 PASS | R1 PASS | R1 PASS | not run | not run |
| Physical vs synthetic | W: `WM_CLOSE` from outside; M: red button's command or an OS Quit. No physical click | button `invoke` (synthetic) | synthetic | synthetic; confirmation seam | synthetic event, mapped window | typed into the real widgets; no file dialog | button `invoke` on the Tk thread |
| Real dialog vs stand-in | no dialog expected | none | none | **stand-in** for the message box | chooser a seam | **stand-in** chooser | chooser a seam |
| Whole-run off-thread Tk audit (M journeys' MAC-032) | no | no | no | no | no | no | no |
| Clean shutdown after the workflow | E1 is itself the close | no | no | no | no | no | no |
| Crash-detection controls | the forced arms; the `Tcl_AsyncDelete` controls stay journeys | — | — | — | — | — | — |
| Screenshots | diagnostic only in the J; not a behavioural requirement anywhere | same | same | same | same | same | same |
| Heavy execution | scenario (W `close-during-work`, M `macos-close-during-work`) | routine | routine | routine | routine | routine (real FFmpeg) | routine (real FFmpeg) |
| Still unique to the J | physical Alt+F4/clicks and file dialogs (W); M: off-thread Tk audit; explicit "no window" | physical click; clean close after a cancelled run; real Edge only in `edge-low-memory` | control drawn on screen; clean close after | the real message box (W) | physical click; real file dialog; long book; clean close after | physical typing and click; real file dialog; clean close | physical click; clean close after a cancelled run |
| Recommendation | retirement-eligible once the reviewer accepts the unique list and one clean W scenario verdict exists (forced arms only while a crash control is retained) | eligible with the unique list accepted; needs native macOS rerun of the Edge change | retain until the unique list is accepted | eligible, accepting the real-box loss | eligible, accepting the unique list | **eligible**, accepting the J's unique list; the J's own 160 kbit/s criterion is shown not to discriminate | **eligible**, accepting the unique list |

**Smallest retained native acceptance surface (recommendation, not authorization).** One consolidated native smoke per
platform, run inside the existing full run rather than a new framework, that keeps only what no in-process test can
prove: launch through the real launcher, one physical click and one real file dialog per tool, one real message box,
close by the platform's own close path with the clean-shutdown checks (exit status, no window, no owned survivor, no
fatal Tk marker, and on macOS the whole-run off-thread Tk audit), and the two crash controls
(`control.forced-landing-sees-the-crash`, `control.act-crash-seen-with-the-root-released`). Kept separately: N1
(layout, wheel, relaunch), `m4b-scaling` with its reference files, `edge-low-memory`, `macos-native-dialogs`,
`macos-visual`, `macos-kx10`, the folder-scan close, and the other tools' close and forced-landing journeys until their
own replacements. Screenshots stay diagnostic evidence. Each removal still needs its own reviewed authorization.

**F. Verification (HOME-PC, agent-run, sequential; evidence under `files/dev-work/verification-gate/outputs/`, the direct
runs' JUnit and logs in `outputs/d901r2-direct-evidence/`).**

| Run | Commit | Result |
|---|---|---|
| `2026-12-08_221103_qualification_6022` | `e637590` | **FAIL** (kept): 5/5 node checks and the session PASS; the owner's default output tree +2, the owner's own conversion (A) |
| `2026-12-08_221318_focused_c197` (the nine R1 modules) | `e637590` | **PASS**: 595 passed, 0 failed, 1 skipped within policy, 513 s |
| Direct: `test_macos_close_during_work.py` on Windows, judged by `skip_policy_problems` | `e637590` | 8 skipped under `native-macos-close-during-work`, 0 problems; three controls refused |
| Direct: the five admission cases on the old production code | `e637590` | 5 **failed**, as the reproduction must |
| Direct: the five cases on the correction; two mutants and a no-change control | `b91a81c` | 5 passed; mutants 3 and 5 failed; control 5 passed |
| Direct: the 22 Edge-path modules | `b91a81c` | 1,527 passed, 0 failed, 18 skipped (macOS-only), 689 s |
| Direct: `test_m4b_converter_journey_equivalents.py`, ten runs; four controls; `[continuous]` ten more | `2dce26b` | 30/30 passed; each control failed its target; 10/10 |
| Direct: `test_execution_plan`, `test_routine_guard`, `test_verification_coverage`, `test_application_source_boundary`, `test_macos_p1b_gate`, `test_verify_evidence`, `test_plan3_boundaries`, `test_edge_tts_pin` | `c76b61c` tree | 552 passed, 0 failed |
| Scratch: the runner on a simulated timeout, committed vs corrected | `c76b61c` | both FAIL; arms' records kept 0 vs 2 |
| Changed plan against `e637590` | `c76b61c` | INCOMPLETE: 63 selectors, 2 static checks, 0 withheld, 14 obligations (journeys, macOS, the `tts` and `shared` regressions), 4 over-budget gaps |
| `2026-12-08_225528_focused_d7dc` (the changed plan's 63 selectors, the E1–E5 modules' routine nodes, `test_m4b_continuous`, `test_job_control`, `test_converter_panel_branches`: 70; plan COMPLETE, 0 withheld) | `c76b61c` | **FAIL on `skips` only**: 3,335 passed, **0 failed**, 54 skipped, of which one unexpected: `test_r3_privacy.py`'s sealed `e12e` run is gone from `outputs/` (GATE.md; owner decision D-90-6, pending; not excused); 1,406 s |
| Collection | `c76b61c` | **15,989** (D-90-1 15,970; R1 +11; R2 +8) |
| `inventory.py check` | `c76b61c` | 0 problems, 270 features |
| `2026-12-08_231948_quick_b9e7` | `c76b61c` | **FAIL on `doc-links` only**: links to the owner-deleted `ACT-v0.8.2-Phase9A-Review.md` and `ACT-v0.8.2-Application-Closeout.md`; every other check PASS |
| `2026-12-08_232156_qualification_270e` (another process holding the desktop lease) | `c76b61c` | **BLOCKED**, as intended |
| The runner started directly, no grant (`outputs/d901r2-control-nogrant`) | `c76b61c` | **BLOCKED**, exit 2 |
| `2026-12-08_232207_qualification_b241` | `c76b61c` | **FAIL** (kept): 5/5 node checks and the session PASS, 30 evidence files kept; the owner's tree +1, the owner's `chunk_020.mp3` created at 23:22:17 inside the 23:22:06–45 run |

A clean Windows `close-during-work` verdict is still owed: it needs the owner's conversion to be idle (the containment
check reads the owner's default output tree whoever writes it). Its five node checks have passed on both `e637590` and
`c76b61c`.

**Not run.** The full gate, the journeys, the `tts`/`shared` regression components the changed plan owes (205 modules;
the Edge paths' 22 modules ran directly instead, A–C above), real Edge synthesis, installation, downloads, environment
rebuilds, anything on macOS. **HOME-MacOS owes:** a focused run of `test_cancel_semantics.py`,
`test_tts_worker_concurrency.py`, `test_edge_direct_concurrency.py`, `test_edge_failures.py`, `test_low_memory.py` and
`test_m4b_converter_journey_equivalents.py` on the Edge correction (cross-platform production change) and the new
Converter module (its `[continuous]` case asserts the seeking fallback on the deferred build); and the synthetic-runner
orphan remediation (D). Nothing here is macOS evidence.

**Preserved.** Every journey, adapter, `acceptance_runner.py`, qualification scenario, scaling file, baseline and the
orphan test; owner-local deletions and untracked entries, `.gitignore`'s local edit, settings, logs, historical
environments, worktrees, models and old evidence as found; the owner's running v0.8.2 copy untouched. `master`, `0.8.2`
and the tags unchanged. OmniVoice previews remain a separate pre-merge deliverable; none generated or published.

### 16.54 Next action — STOP for review

STOP for the planning/review agent's independent review of D-90-1-R2; no retirement is authorized and P04-B/C are not
authorized. Not self-accepted. Accepted progress: P03 100%, P04 16.7%, overall 40%. (Reviewed since: 16.55.)

### 16.55 D-90-1-R3 outcome — native macOS regression and verification lifecycle closeout (DONE 2026-12-09, HOME-MacOS, Claude Code)

**Accepted (recorded from the D-90-1-R3 assignment, the planner's independent review).** **D-90-1-R2 QUALIFIED PASS** for
its implementation, with verification qualifications: the Edge request-admission correction and the two Converter
assertion additions accepted at implementation-review level; the historical Windows gate FAIL results and the incomplete
changed-mode verification stay outstanding. **P04-A accepted.** Accepted progress P03 **100%**, P04 **16.7%** (P04-A of
A–F), overall **40%**. No specific journey or infrastructure retirement is authorized; P04-B/C is not authorized.

**Assignment.** Verify R2 natively on HOME-MacOS; correct the recurring interrupted-qualification synthetic-runner orphan;
close the qualification evidence-retention gap; produce the final actionable retain/replace/port matrix. Start
`245cadb`; commits `ae67e65` (the gate-kill tests' orphan and its control) and `2c2e776` (evidence retention, GATE.md) plus a documents commit. **Nothing under `scripts/` or `src/` changed.** Interpreter
`env/.venv/bin/python` (CPython 3.12.15, Tk 9.0.4, pytest 9.1.1); FFmpeg/FFprobe 9.0.1 (Riedl build, the proved pair of
`files/runtime-data/ffmpeg-state.json`); macOS 27.0.1. Nothing installed, downloaded or rebuilt.

**B. Native macOS R2 regression (on `245cadb`, before any edit).**
- *The six modules* (`test_cancel_semantics`, `test_tts_worker_concurrency`, `test_edge_direct_concurrency`,
  `test_edge_failures`, `test_low_memory`, `test_m4b_converter_journey_equivalents`), direct: **323 passed, 0 failed, 29
  skipped** (Windows-only: 28 in `test_low_memory`, 27 Job Object cases and "what Windows reports"; 1 recovery case in
  `test_tts_worker_concurrency`), 122.6 s. Focused `3de5` repeats them under the gate.
- *B1, Edge admission.* The five cases pass natively
  (`test_a_cancel_arriving_while_a_request_is_admitted_is_accepted_after_it_and_no_request_follows[direct-first-request|direct-retry|folder-first-request]`,
  `test_a_cancel_that_has_arrived_refuses_a_new_request_before_it_has_latched[direct|folder]`). Negative controls (scratch
  plugin, no tree edit): the counted start ending before the client is created, **3 failed** (the arrived-Cancel cases
  rightly pass); a bare look on every route (the bound controller lost), **5 failed**; no change, 5 passed. E2 (Cancel with
  requests in flight: CANCELLED ≤ 5 s, 1.5 s quiet from the press, nothing published), its request-while-cancelling
  control, E3 (Pause at the file boundary, Resume publishes both), eight workers making no request after the latch,
  retries, back-offs and the low-memory gate pass. *Lost-controller inspection:* every in-run Edge client is created in
  `batch_convert.chunk_to_mp3` (folder: `synthesize_chunk_mp3` passes no check, so `ffmpeg_watch.current_cancel_check()`)
  or `run_edgespeak` (direct: `parallel_edgespeak`'s executor threads, a copied context); both read the check
  `ffmpeg_watch.controlled(self.cancel_check)` installs, `JobController.cancel_check` itself; no lambda, partial or
  closure wraps it. Observed natively: a probe through those two production entry points saw `admitted` receive the
  controller's own bound method on both routes (3 of 3 admissions), and every admission E2's real panel made (8) took the
  controller branch. `starting()` lets its lock go before its body, and the body is the client's construction only, so
  no lock is held across the network. The one other creation site, `tts/generate_voice_samples.py`, is a dev QA script
  outside any run.
- *B2, typed quality (real FFmpeg).* Typed 5: **51,930 bit/s**, 101,855 bytes; default 2: **78,538 bit/s**, 154,043
  bytes; ratio **0.661** (limit 0.80). Both MP3 in an MP3 container, mono 44.1 kHz, 15.691 s (fixture 15.691 s ± 0.08),
  decoded audio equal to the whole source, tags replaced as typed; the source unchanged. (Windows: 51,956 / 78,524.)
  Control: the typed value ignored by the command builder gives 78,538 = 78,538 and the comparison **fails**.
- *B3, late-chapter Cancel at 5 s.* `[production]` CANCELLED **0.105 s** after the click, `[continuous]` **0.121 s**; at
  each click a seeking encoder was working on the interrupted book's second chapter (its first published); 4 FFmpeg
  started, none alive at CANCELLED; the finished book's two chapters valid; nothing of the interrupted book left; sources
  unchanged. **This Mac's FFmpeg build is not qualified for the continuous route** (`m4b_continuous.build_refusal()`:
  "FFmpeg build e6aa4f98402b/0d8e15ffcfb2 is not qualified for this route"), so `[continuous]` took the seeking fallback
  and asserted it: no native continuous-route proof here. Control: the stop reaching the run 6 s after the click,
  "CANCELLED 6.12 s / 6.11 s after the click", **both fail**.

**C. The interrupted-qualification orphan — reproduced, explained, corrected.**
- *Reproduction (`245cadb`).* `test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass` and its sibling
  `test_killing_the_gate_kills_its_tree_and_leaves_an_incomplete_run[pytest]` both pass, then two processes live on with
  parent 1 (launchd), each leading its own group: the stand-in `qualify.py` (the gate's log: "qualification-m4b-scaling
  child started, pid 63856, ownership process-group") and the inner `test_waits.py` pytest (pid 63898, "pytest child
  started"). Seen at +0, 30, 60 and 90 s; gone by +125 s on their own.
- *Cause.* On POSIX the gate starts every stage child as the leader of a session of its own (`winproc._start`,
  `start_new_session=True`). `run_supervised` stops that tree on any exception, so SIGINT (KeyboardInterrupt) leaves
  nothing; SIGKILL cannot be handled and the gate has no lifeline, so the session is orphaned. Neither test ended what
  it caused: the qualification test did nothing; the sibling SIGKILLed only the grandchild, by a bare pid read from a file.
  On Windows the kill-on-close Job ends the tree. This is the tests' own lifecycle defect.
- *A broader gate characteristic, reported, not changed.* Characterised with a scratch plugin that stops the gate with
  another signal: **SIGINT: no orphan; SIGTERM and SIGHUP: the same orphan as SIGKILL** (Python's default action ends the
  gate without running its tree stop). A real `m4b-scaling` or `close-during-work` stage would keep working after a
  terminal is closed or the gate is sent SIGTERM. Not changed here (gate infrastructure; AGENTS.md §4): a reviewed choice
  for the planner (e.g. SIGTERM/SIGHUP raised as an interruption in `verify.py`). Reproduction kept (scratch plugin
  `r3_gate_signal.py` and its log, `files/dev-work/d901r3/`).
- *Correction (test lifecycle only; the reviewed recipe bytes, the gate and the contract unchanged).* While the gate is
  alive, `_stage_child_of` identifies its stage child by the gate's own log line (`<stage> child started, pid N, ownership
  process-group`), requires that it still leads its own group and started no earlier than the gate, and records its pid
  and kernel start time (`child_ownership.process_start_time`; the gate, its parent, has not reaped it, so the pid is not
  yet reusable). After the interrupted run is judged, an outer `finally` calls `_end_identified`: SIGKILL to that group
  only through `child_ownership.signal_if_same` (identity read again right before), a process that no longer leads a
  group signalled alone, a start-time mismatch never signalled; then a bounded wait (15 s) until it is gone or a zombie.
  The sibling's grandchild is recorded the same way; its bare-pid `os.kill` is gone. Windows: no identity, nothing
  signalled (the Job ends the tree), its assertion unchanged. The contract is unchanged: INCOMPLETE, no `results.json`,
  `--status` exit 3 with and without `--require-current`, though the stand-in was set to report PASS.
- *Control (routine, POSIX; Windows asserts the no-identity path):*
  `test_ending_what_a_killed_gate_left_signals_only_the_identified_process_and_the_group_it_leads`: an owned session leader
  and the child in its group end together; a bystander whose recorded start time is off by 1 µs (a reused pid) is not
  signalled and survives; a process with its own identity that shares this test's group is ended alone (the test itself,
  in that group, survives). Its first version failed on its own zombie (an unreaped child keeps its start time); the wait
  now counts a zombie as ended; that failing run also showed its `finally` leaves nothing behind.
- *After:* the three tests 5 of 5 runs passed, **no survivor** after any run (+0, +5, +30 s checked on the first).

**D. Qualification evidence retention (`qualification/close_during_work.py`).** R2 kept each arm's records on every path,
but a copy `OSError` was logged and the scratch then removed, losing what had not been copied. Now each record is copied
on its own (one failure does not stop the others); any failure names the record and why in `progress.log`, and the
runner's own scratch (`tempfile.mkdtemp` under the stage's temp) is then **retained**, its path logged; the gate's own
rule decides the rest (kept after any run that is not a PASS; removed after a PASS). The normal path is unchanged; the
verdict is never changed by it; nothing it did not create is removed. GATE.md says so. Scratch control (desktop, lease
and session faked; one arm's `stderr.txt` copy fails): committed runner, 5 kept, scratch removed, **the record lost**;
corrected, 5 kept, the failure and the retained scratch named, **the record still on disk**; corrected normal path, 6
kept, scratch removed; checks identical in all three. The runner's lifecycle changed, so the native scenario ran on `2c2e776`: `2026-12-09_000107_qualification_c6f9` **PASS**, all seven admitted nodes attributed by node id, the session exactly the policy's nodes, 42 records kept (six per arm), the runner's scratch removed on the normal path, the owner's default output tree unchanged; admission intact: a held desktop lease BLOCKED (`764a`), the runner without the gate's grant BLOCKED (exit 2).

**E. Verification (HOME-MacOS, agent-run, sequential; gate evidence under `files/dev-work/verification-gate/outputs/`,
direct runs and controls under the ignored `files/dev-work/d901r3/`).**

| Run | Commit | Result |
|---|---|---|
| Direct: the six R2 modules | `245cadb` | **323 passed, 0 failed**, 29 skipped (Windows-only), 122.6 s |
| Direct: the five admission cases; two mutants; no change | `245cadb` | 5 passed; mutants **3** and **5 failed**; no change 5 passed |
| Direct: admission branch observed (`test_tts_worker_concurrency`, `test_edge_direct_concurrency`); production entry-point probe | `245cadb` | 87 passed, 1 skipped; 8/8 E2 and 3/3 probe admissions on the controller branch |
| Direct: the Converter module instrumented; ignored-quality and 6 s-stop controls | `245cadb` | 3 passed (B2, B3); ignored quality **1 failed**; 6 s stop **2 failed** |
| Direct: the two gate-kill tests, unchanged | `245cadb` | 2 passed; **two orphans** under launchd for 90+ s, gone by +125 s |
| Scratch: the gate stopped by SIGINT, SIGTERM, SIGHUP | `245cadb` | SIGINT clean; SIGTERM and SIGHUP **orphan** (mine, ended by identity) |
| Direct: the corrected tests and the control | tree of `ae67e65` | first control run **FAILED** on its own zombie (corrected); then 5 of 5 runs, 3 passed each, no survivor |
| Scratch: the copy-failure control, committed vs corrected | tree of `2c2e776` | record lost vs record retained; normal path unchanged; checks identical |
| Direct: `test_verification_gate_contract`, `test_routine_guard`, `test_execution_plan`, `test_verify_evidence`, `test_verification_coverage`, `test_macos_p1b_gate` | tree of `2c2e776` (before a blank-line edit) | **541 passed, 0 failed**, 96 skipped (Windows), no survivor of the contract module |
| `2026-12-09_000107_qualification_c6f9` | `2c2e776` | **PASS**: 7/7 nodes by id, 11 checks, 42 records kept, runner scratch removed, the owner's tree unchanged |
| `2026-12-09_000228_qualification_764a` (desktop lease held by another process) | `2c2e776` | **BLOCKED**, as intended |
| The runner started directly, no grant (`outputs/d901r3-control-nogrant`) | `2c2e776` | **BLOCKED**, exit 2 |
| Changed plan against `245cadb` | `2c2e776` | COMPLETE: 9 selectors, `doc-links`, 0 withheld, 0 gaps; 1 obligation (Windows, raised by an owner-local untracked plan) |
| `2026-12-09_000325_focused_497a` (18 modules) | `2c2e776` | **FAIL on `tree` only** (kept): I edited two documents during the run; pytest 1,025 passed, 0 failed |
| `2026-12-09_000955_focused_3de5` (the same 18: the plan's 9, the six R2 modules, `test_routine_guard`, `test_execution_plan`, `test_macos_p1b_gate`) | `2c2e776` | **PASS**: 1,025 passed, 0 failed, 135 skipped within policy, 343 s; cleanup, skips, coverage inventory, tree PASS |
| Collection | `2c2e776` | **15,993** on macOS (R1 15,984; R2 +8; R3 +1) |
| `inventory.py check` | `2c2e776` | 0 problems, 270 features |
| `2026-12-09_001739_quick_65f2` | `15a8fbb` (the documents commit) | **PASS**, every check, `doc-links` included (the owner-deleted plans that fail R2's Windows quick gate are a HOME-PC-local condition) |

The focused run's 135 skips are Windows-only by their policy rules (55 benchmark Job Objects, 40 Windows behaviour, 27
Job Objects, 7 a Windows desktop, 6 singles); none unexpected. **Not run.** The full gate, the journeys, the `tts`/`shared`
regression components, real Edge synthesis, installation, downloads, environment rebuilds, anything on Windows.

**Regression closure owed (not satisfied here).** The changed plan against R2's base `e637590` owes the `tts` and
`shared` regression components (macOS plan: `tts` 134 selectors in 98 modules, `shared` 94 in 83, together **205
selectors in 158 modules**, 4 heavy E1 ids withheld), native Windows verification, and suggested native journeys. This
checkpoint ran the six R2 modules natively and the gate's focused selection; that does not discharge either component
on either platform, and macOS results do not discharge Windows. Recommendation (proportional): one deliberate
`verify.py --mode regression --component tts` per platform on a quiet machine before P04-B moves any `tts` module (it
also serves as P04-B's pre-move baseline; Windows only once the owner's v0.8.2 narration is idle); `shared` folded into
the P04-B/C pre-move baseline (the source move changes every `shared` import anyway, so one before/after comparison
covers both); no full gate solely for this.

**F. Final D-90-1 disposition (assertion level; supersedes 16.53 E for the candidates; nothing removed or authorized).**
"Retirement-eligible" means a reviewer may authorize that one removal once the listed conditions hold; "retain" means keep
runnable and mapped; "port" means the retained infrastructure moves with the P04-B/C source relocation (16.49 and 16.51
dependency maps).

| Journey (exact id) | Replacement ids | Windows evidence | Native macOS evidence | Remaining unique assertions | Recommendation | Owner/reviewer decision |
|---|---|---|---|---|---|---|
| `shutdown.converter-close-during-work`, `shutdown.maker-close-during-work` | W scenario `close-during-work`: `test_close_during_work.py::test_closing_the_app_during_real_work_exits_cleanly_reaps_ffmpeg_and_publishes_nothing[converter-plain\|maker-plain]`; M scenario `macos-close-during-work`: `test_macos_close_during_work.py::test_closing_the_mac_app_...[converter-plain\|maker-plain]`, `::test_a_quit_delivered_by_macos_...[converter\|maker]` | `6022`, `b241`: 5/5 node checks PASS, both verdicts FAIL on the owner's concurrent output; **a clean verdict is owed** | R1 `6027` PASS 7/7; R3 `c6f9` 7/7 on `2c2e776` | W physical Alt+F4 and real file dialogs; M whole-run off-thread Tk audit (MAC-032); explicit "no window" | **Retirement-eligible after** one clean W verdict, **with** the clean-close checks and the macOS off-thread Tk audit ported into the retained native smoke | accept the loss of the physical close; approve the smoke's scope |
| `shutdown.converter-close-forced-landing`, `shutdown.maker-close-forced-landing` | the same scenarios' `[converter-forced\|maker-forced]` nodes | as above | as above | as above, plus the end-to-end crash detection the forced arms rely on | **Retirement-eligible only while** `control.forced-landing-sees-the-crash` and `control.act-crash-seen-with-the-root-released` are retained | as above |
| `control.act-orphan-seen-without-the-stop` | `test_close_during_work.py::test_with_the_apps_stops_bypassed_...`; `test_macos_close_during_work.py::test_with_the_mac_apps_stops_and_containment_bypassed_...`; routine observer nodes | in `6022`/`b241` (PASS) | R1 `6027`; R3 `c6f9` 7/7 on `2c2e776` | none beyond the close arms' | **Retirement-eligible together with** the close arms, never alone | — |
| `tts.cancel-during-narration` | `test_tts_worker_concurrency.py::test_cancel_pressed_with_requests_in_flight_...`, `::test_a_request_opened_while_cancelling_...`; `test_cancel_semantics.py`'s five admission cases | `c197`, `d7dc` PASS (`d7dc` on the correction) | **R3: PASS on the correction** (direct 323/0; focused `3de5`) | physical click; clean close after a cancelled run; macOS off-thread Tk audit; real Edge only in `edge-low-memory` | **Retirement-eligible after** the clean close and the off-thread audit are in the smoke | accept the unique list |
| `tts.pause-at-file-boundary` | `::test_pause_pressed_mid_file_...` | `c197`, `d7dc` PASS | R1, R3 PASS | control drawn on screen; clean close after | **Retain** (planning direction: kept runnable and mapped) | — |
| `metadata.confirmation-declined` | `test_metadata_panel_branches.py::test_declining_remove_series_numbering_...`, `::test_a_decline_that_quietly_drops_...` | `c197`, `d7dc` PASS | R1 PASS | **the real message box** (W; on M the journey's dialog is a stand-in too) | **Retain until** one real message box is ported into the smoke; then eligible | is the stand-in enough? |
| `launcher.switch-tools-during-work` | `test_launcher_smoke.py::test_a_converter_run_keeps_going_...` | `c197`, `d7dc` PASS | R1 PASS | physical click; real file dialog; long book; clean close | **Retirement-eligible after** the smoke carries one physical click and one real file dialog | accept the long-book loss |
| `converter.whole-book-replace-metadata` | `test_m4b_converter_journey_equivalents.py::test_a_typed_quality_reaches_the_encoded_whole_book_...` | `d7dc`; 30/30 | **R3 PASS + ignored-quality control** | physical typing and click; real file dialog; clean close | **Retirement-eligible** (the replacement discriminates where the journey's 160 kbit/s cannot) with the smoke's dialog and close | accept the unique list |
| `converter.cancel-during-encode` | `::test_cancel_clicked_while_a_late_chapter_encodes_...[production\|continuous]` | `d7dc`; 30/30 (continuous route qualified there) | **R3 PASS, 0.11/0.12 s + 6 s-stop control**; continuous = seeking fallback on this build | physical click; clean close after a cancelled run; native continuous-route proof on macOS | **Retirement-eligible** with the smoke's close; the macOS continuous route stays with `m4b-scaling`'s qualification | accept the unique list |

**Retain and port (not candidates; keep runnable and mapped; move with P04-B/C).** TTS, MP3, Metadata and Cover close and
forced-landing journeys; `shutdown.close-during-folder-scan`; `control.forced-landing-sees-the-crash`,
`control.act-crash-seen-with-the-root-released`; N1 (`launcher.six-tools-at-three-sizes`,
`launcher.settings-survive-relaunch`, `maker.wheel-over-a-long-book`, `mp3.typed-values-survive-first-import`);
`m4b-scaling` with `reference.json`, `recipe.py`, `README.md`; `edge-low-memory`; `macos-native-dialogs`, `macos-visual`,
`macos-kx10`; every journey, adapter and `acceptance_runner.py`; the qualification scenarios and runners
(`close_during_work.py` uses `adapters/*/native_input.py`'s lease); the interrupted-qualification test as corrected;
historical baselines and evidence. Screenshots stay supporting evidence only.

**Smallest retained native smoke (for a later assignment; not built here).** The 16.53 recommendation stands, narrowed by
this matrix to what the candidates above still need: per platform, launch through the real launcher, one physical click
and one real file dialog, one real message box, a clean close after a cancelled run (exit status, no window, no owned
survivor, no fatal Tk marker, and on macOS the whole-run off-thread Tk audit), the two crash controls; on the existing
acceptance runner and adapters, inside the existing full run. Each retirement above then needs its own authorization.

**G. Outstanding (not resolved from macOS).** (1) A clean Windows `close-during-work` verdict once the owner's v0.8.2
narration is idle. (2) The `tts`/`shared` regression closure (above), both platforms. (3) D-90-6: the missing sealed
`e12e` evidence (`test_r3_privacy.py`'s unexpected skip; never fabricated, never excused). (4) The developer num2words
oracle obligation. (5) The owner-local missing documentation links (quick gate `doc-links`). (6) The POSIX gate's
SIGTERM/SIGHUP interruption gap (C), a reviewed choice. OmniVoice voice previews remain a separate pre-merge deliverable;
none generated or published. Historical environment, worktree and scratch deletion stay unauthorized.

**Preserved.** Every journey, adapter, `acceptance_runner.py`, qualification scenario, scaling file, baseline and
historical evidence; the owner-local deletions and untracked entries; settings, logs, historical environments,
worktrees, models, caches and earlier scratch (`$TMPDIR/act-gate` 1d5c and 35a4 untouched). `master`, `0.8.2` and
`v0.8.2` unchanged.

### 16.56 Next action — STOP for review

STOP for the planning/review agent's independent review of D-90-1-R3; no retirement is authorized and P04-B/C are not
authorized. Not self-accepted. Accepted progress: P03 100%, P04 16.7%, overall 40%. (Reviewed since: 16.57.)

### 16.57 D-90-1-R4 outcome — Windows closeout and pre-migration baseline (DONE 2026-12-09, HOME-PC, Claude Code)

**Accepted (recorded from the D-90-1-R4 assignment, the planner's independent review).** **D-90-1-R3 QUALIFIED PASS**: R2's
Edge Cancel correction verified on native macOS, the Converter's typed-quality and late-chapter Cancel assertions, the
synthetic interrupted-gate orphan correction, and the close scenario's evidence-copy handling, with one limitation (the
gate could remove a retained scratch after an otherwise passing run; investigated in C below). The remote HEAD and the
three protected references were verified by the reviewer. The macOS continuous-route Converter case took its seeking
fallback, so it is not native continuous-route proof; the historical `497a` focused FAIL stands. Accepted progress
**unchanged**: overall **40%**; P00–P03 **100%**; P04-A accepted, P04 **16.7%** (P04-B–F pending); P05–P09 pending. D-90-1
is preparatory and moves no percentage. No retirement is authorized; P04-B/C is not authorized.

**Assignment.** Complete the outstanding native Windows verification for D-90-1, take the Windows `tts` regression
baseline before P04-B, investigate the evidence-retention limitation, assess D-90-6, the num2words oracle and the
owner-local doc links, reconcile the matrix with Windows results and hand P04-B/C its constraints. Start `c160d17` (local
fast-forwarded from `245cadb`; the owner-local deletions, `.gitignore` edit and untracked entries untouched); code commit
`3254ec4` plus a documents commit. Interpreter `env\.venv\Scripts\python.exe` (CPython 3.12.15, Tk 8.6.15, pytest 9.1.1);
FFmpeg/FFprobe 9.0.1 (the proved pair of `files/runtime-data/ffmpeg-state.json`); Windows 11 Pro build 26300 (updated to
26300.10248 at the 00:32 reboot the same night). Nothing installed, downloaded or rebuilt. **Nothing under `scripts/` or
`src/` changed.**

**A. Machine-idle preflight.** No Python, FFmpeg or FFprobe process ran; no ACT window was open (only the owner's
editor); the owner's default output tree was last written 2026-12-08 04:46 (3,282 files, names and times only, nothing
opened); neither restart key was set; 283 GB free, commit charge 20.6/40.6 GB. Checked again before each native run. The
owner's released v0.8.2 copy wrote nothing during any run (no file modified since the first run started).

**B. Native Windows `close-during-work` — the first clean verdict.** `2026-12-09_063428_qualification_a796` **PASS** on
`c160d17`: converter-plain 7.2 s, converter-forced 4.0 s, maker-plain 8.6 s, maker-forced 8.5 s, the stops-bypassed control
11.1 s; the session check (exit 0, exactly the policy's five nodes); containment 3/3 (the owner's tree 3,282 before and
after; settings and logs unchanged; no file-manager window); `scenario-evidence` (identity names HEAD; 9 checks, 5 runs);
process ownership by Job, cleanup PASS (no owned process remained); tree unchanged; 30 records kept (six per arm); the
gate's scratch removed on the PASS. Per arm (`facts.json`): every app exited 0 within 0.06–0.17 s of `WM_CLOSE`, no
survivor, no FFmpeg alive after, nothing published, empty standard error; the forced arms' collection ran on a worker
with the root still held by the application; the control found its FFmpeg survivor (pid 4852) and the test's own Job
cleanup ended it (held 2, active after 0). No unrelated process was signalled. After the correction in C (which touches
this runner), the scenario was run again: `2026-12-09_072433_qualification_6874` **PASS** on `3254ec4`, the same nine
checks, 30 records, the owner's tree unchanged. The earlier Windows verdicts `6022` and `b241` stay FAIL (16.53).

**C. The evidence-retention limitation — a confirmed loss path, corrected (`3254ec4`).**
- *Trace.* The runner's scratch is `tempfile.mkdtemp` under the stage's `TEMP`, which `GateRun.stage_env` places at
  `<gate scratch root>/q/t`; `GateRun.remove_temp` removes the whole gate scratch root after a PASS. R3 retained the
  runner's scratch on a copy failure but left the verdict unchanged.
- *Synthetic fixture* (`files/dev-work/d901r4/r4_evidence_trace.py`, kept, ignored): the real `close_during_work.run` in
  the real `Scenario.finish`, then the gate's real `judge_scenario`, `scenario_evidence_problems` and
  `GateRun.remove_temp`; faked only the desktop and lease (no window), the pytest session (writes the arms' records and a
  JUnit, starts nothing), one record's copy (`PermissionError`), the owner-tree readings, and the gate scratch root (a
  folder in the session's scratch). Evidence: `outputs/d901r4-{before,after}-{A,B,C}`.

| Case | Committed R3 runner | Corrected runner |
|---|---|---|
| A: copy failure, a node failed | scenario FAIL, gate FAIL; 29 of 30 kept; scratch retained and still there after the gate; record recoverable | the same, plus the evidence check (10 checks) |
| B: copy failure, every node passed | **scenario PASS, gate PASS; 29 of 30 kept; the gate removed the retained scratch: the record is lost** | scenario FAIL on "evidence: every arm's record was kept", gate FAIL; 29 kept; scratch and record still on disk |
| C: no failure (control) | PASS, 9 checks, 30 kept, scratch removed | identical: the same nine check names, 30 kept, scratch removed |

- *Correction.* The runner's evidence handling moved into `settle_evidence()`; when any record is not kept it adds the
  failing check `evidence: every arm's record was kept` (`EVIDENCE_CHECK`), so the gate's existing rule (scratch kept
  after any run that is not a PASS) keeps it. A run whose records were all kept gets no new check; gate finalization is
  unchanged; a verdict is only ever lowered. `pass_requires` is unaffected (its names and the `containment:` family are
  unchanged; the check minimum is 9). GATE.md says so. This amends R3's "the verdict is never changed by evidence
  handling" (Decisions 2026-12-09 R3 (4)) for this one case.
- *Regression test* (routine, platform-neutral, no desktop, grant or pytest session):
  `test_verification_gate_contract.py::test_a_close_record_that_could_not_be_copied_keeps_its_scratch_and_the_run_cannot_pass[every-record-copied|a-record-not-copied]`
  (records copied but audio never; the held record on disk; the check FAIL; path and scratch in `progress.log`; and
  `judge_scenario` lowers even a runner's own PASS holding that check). 2 passed. Negative controls (scratch plugin
  `files/dev-work/d901r4/r4mutant.py`, no tree edit): no change 2 passed; R3's behaviour, the check with the scratch
  removed, and the check recorded as a PASS each **failed** the `a-record-not-copied` case (1 failed, 1 passed each).

**D. Native Windows verification of R3's corrections.** Focused over the changed plan's ten modules (below), plus
`test_routine_guard`, `test_execution_plan`, `test_macos_p1b_gate` and the two close modules' routine observer nodes (15
selectors, 0 withheld):
- `2026-12-09_065929_focused_3c29` **FAIL** (kept): 831 passed, **0 failed**, 1 skipped within policy, **1 error** at the
  last test's teardown: `conftest`'s session guard found the real `env/cache` changed. Cause (environment, not the change):
  `test_verify_evidence.py::test_the_real_non_pytest_gates_are_recorded_exactly_as_they_report` runs the real `deps`
  check, `uv lock --check --offline` through `uv_runner` with `UV_CACHE_DIR` = the real `env/cache`; on an
  interpreter-cache miss uv writes `env/cache/uv/interpreter-v6/<bucket>/<hash>.msgpack`. Two entries (for `env/.venv` and
  `env/python`) were written at 07:08:52, during that test (from the JUnit durations), in a new bucket (`bdf64fc6…`; the
  existing one `681671c6…` is from 2026-12-06). Reproduced with the pinned uv 0.13.10 against an empty cache: it writes the
  same bucket and file. The miss followed the overnight OS update (KB5135566, build 26300.10248, reboot 00:32);
  that uv keys the bucket on the OS build is inference. A direct rerun of the module with the entries present wrote
  nothing (106 passed). The `deps` docstring's "nothing written" does not hold on a cache miss. Not changed here (a
  test/guard interaction; a reviewed scope).
- `2026-12-09_071300_focused_4776` (the same 15 selectors) **PASS**: 831 passed, 0 failed, 1 skipped within policy
  (`native-macos-close-during-work`), 623 s; cleanup, requested-scope, skips, coverage-inventory and tree PASS.
- On Windows: the gate-kill tests keep the Job assertion and signal nothing
  (`test_killing_the_gate_kills_its_tree_and_leaves_an_incomplete_run[pytest]`); the interrupted qualification is
  INCOMPLETE with no `results.json`, `--status` exit 3 with and without `--require-current`
  (`test_a_qualification_stopped_part_way_is_incomplete_and_never_a_pass`); R3's POSIX identity control takes its Windows
  branch (`_end_identified(None)`, nothing signalled); a runner's PASS without exit 0 reads FAIL; a stalled or timed-out
  child is a failure; the marker-back and result-gone cases are INCOMPLETE. No Python, FFmpeg or uv process remained after
  the run.

**E. Windows `tts` regression baseline (pre-P04-B; not a full gate, not migration acceptance).** `verify.py --mode
regression --component tts` (the supported syntax, plan printed first: COMPLETE, **134 selectors in 98 modules** (37 of
them node-level), 0 static checks, 0 withheld, 0 gaps, 19 obligations): `2026-12-09_063604_regression_0f5d` on `c160d17`
(clean tree apart from the owner-local entries, which the fingerprint excludes), 1,191 s. **FAIL on `skips` only**:
pytest **5,396 passed, 0 failed, 0 errors**, 289 skipped of 5,685 collected and executed, 1 warning (pydub's `audioop`
deprecation). Skips: **288 within their win32 rules** (POSIX containment 88, venv interpreter links 58, Aqua geometry 48,
POSIX synthesis-worker groups 44, macOS P2 local engine 21, POSIX process groups 18, `fcntl` simulation 8, symlink
privilege 3) and **1 unexpected**: `test_speech_normalize.py::test_the_verbalizer_agrees_with_num2words_where_installed`
(G below). cleanup, requested-scope (1,070 items executed), error-mode-held (4 drifts of a non-critical flag repaired,
first in `test_assembly_on_disk`), coverage-inventory and tree PASS. Not run (its 19 obligations): the journeys
`tts.edge-replay-direct-file`, `tts.edge-replay-folder-mixed`, `tts.service-failure-then-retry`,
`tts.cancel-during-narration`, `tts.pause-at-file-boundary`, `tts.pdf-without-text`,
`launcher.six-tools-at-three-sizes`, `shutdown.tts-close-during-work`, `shutdown.tts-close-forced-landing`,
`tts.kokoro-local`; the `edge-low-memory` scenario; the owner listening checks (Edge direct and folder, final tail,
speech prep, Kokoro, OmniVoice) and the TTS visual baselines; `test_omnivoice_phase1.py::test_real_clone_proof`.
- *Reconciliation with the 205-selector obligation (16.55 E).* The changed plan against `e637590` owed `tts` (134
  selectors, 98 modules) and `shared` (94, 83); union **205 selectors in 158 modules** (Windows plans agree). This run
  executed all of `tts`'s 134, and with them 23 of `shared`'s 94. **Owed for the shared baseline: 71 `shared` selectors
  in 60 modules** (list in the run's plan; reproducible with `--mode regression --component shared --plan`), plus the
  `shared` plan's 4 withheld E1 nodes (`test_close_during_work.py`'s four close arms), which the native scenario `a796`/`6874`
  ran. The `tts` component is satisfied on Windows at test level (0 failed) but its gate verdict is FAIL on the num2words
  skip; macOS `tts` and both platforms' `shared` are still owed.

**F. Changed plan, collection, inventory.** `--mode changed --base c160d17 --plan` on `3254ec4`: COMPLETE, 10 selectors
(`test_application_source_boundary`, `test_dev_work_isolation`, `test_gate_scratch_exception`, `test_native_acceptance`,
`test_real_media_acceptance`, `test_repository_contract`, `test_surface_discovery`, `test_verification_coverage`,
`test_verification_gate_contract`, `test_verify_evidence`), `doc-links`, 0 withheld, 0 gaps; one obligation (macOS),
raised by the owner-local deleted v0.8.0 macOS plan. Collection **15,992** on Windows (R2 15,989; R3 +1; R4 +2).
`inventory.py check`: 0 problems, 270 features.

**G. Owner decisions and prerequisites (assessed, nothing decided or changed).**
- *SIGTERM/SIGHUP (P04-E obligation).* On POSIX a gate stopped by SIGTERM or SIGHUP (catchable; Python's default action
  ends the gate without its tree stop) leaves its stage's session running; SIGINT is clean (KeyboardInterrupt reaches
  `run_supervised`'s stop). SIGKILL cannot be caught by any design: only a lifeline (the child watching its parent) or the
  killer could end the tree. R3's fixture cleanup is test lifecycle only (the tests end what they caused) and closes
  none of this. Recorded as a P04-E verification-tooling obligation: handle SIGTERM/SIGHUP as an interruption in
  `verify.py` (a reviewed choice); SIGKILL stays a documented limitation. Windows is unaffected (kill-on-close Job).
- *D-90-6 (sealed e12e).* The test is
  `test_r3_privacy.py::test_r3_a_sealed_historical_run_still_reads_back_and_its_own_identity_is_current` (added `ac762cf`,
  v0.8.2 Phase 1A-1 R3, 2026-11-27). It reads `outputs/*_e12e` (a sealed v0.8.2-era run), requires it to read back valid,
  `exact` against its own recorded identity, `stale` with a privacy violation injected, and unchanged on disk. The folder
  is in none of the permitted places: `outputs/` (69 entries before this checkpoint's runs, oldest 2026-11-13), `%TEMP%\act-gate` owner records,
  `files/Archives`, `files/release-history`; `C:\ACT-Dev` and `C:\t` no longer exist. Inference: the run lived in the
  retired `C:\ACT-Dev` checkout, removed in the 2026-12-02 consolidation. Consequence: on Windows its skip has no rule, so
  every full gate and any regression selecting it fails `skips`; the reading and identity mechanisms keep synthetic tests.
  Options: (a) retire this one test (the plan's recommendation); (b) keep it failing a Windows full gate; (c) an exact
  win32 skip rule naming it (an excuse the earlier decision declined). Never recreated, fabricated or replaced by a new run.
- *num2words oracle.* `test_speech_normalize.py::test_the_verbalizer_agrees_with_num2words_where_installed`
  (`importorskip`; developer oracle, decision D5: never a runtime dependency). `num2words` is not in `env/.venv` and not in
  `env/pyproject.toml`'s `dev` group (pytest only). macOS excuses it by an exact rule (`optional-analysis-library-absent`,
  max 1); **win32 has no rule**, so it is the one unexpected skip of `0f5d` and fails every Windows full gate. Precise
  prerequisite, before the next Windows full gate: an owner choice of (a) an exact win32 rule mirroring darwin's (no
  download; recommended as the smaller change), (b) `num2words==<pinned>` in the `dev` group, relocked, with a consented
  offline-capable sync (download, lock digests in `test_dependency_locks`), or (c) retiring the oracle comparison (the
  module's own cases pin the verbalizer). Nothing installed or changed.
- *Owner-local documentation links.* The owner's unstaged deletions (13 plans, 5 release-history files) remain; recorded by
  the final quick gate (H). The committed tree is unaffected (R3's macOS quick `65f2` PASS on every check).

**H. Verification (HOME-PC, agent-run, sequential; evidence under `files/dev-work/verification-gate/outputs/`).**

| Run | Commit | Result |
|---|---|---|
| `2026-12-09_063428_qualification_a796` | `c160d17` | **PASS**: 5/5 nodes, 9 checks, 30 records; the owner's tree unchanged |
| `2026-12-09_063604_regression_0f5d` (`tts`) | `c160d17` | **FAIL on `skips` only**: 5,396 passed, 0 failed, 289 skipped (288 within rules, 1 num2words), 1,191 s |
| Synthetic trace A/B/C, committed runner | `c160d17` tree | B: PASS and the record lost; A recoverable; C normal |
| Direct: the new test; no change and three mutants | `3254ec4` tree | 2 passed; mutants each 1 failed; no change 2 passed |
| Synthetic trace A/B/C, corrected runner | `3254ec4` tree | B: FAIL, record on disk; C identical to before |
| `2026-12-09_065929_focused_3c29` (15 selectors) | `3254ec4` | **FAIL** (kept): 831 passed, 0 failed, 1 teardown error (the real `env/cache` written by uv; D) |
| Direct: `test_verify_evidence.py` (diagnosis) | `3254ec4` | 106 passed; `env/cache` unchanged |
| `2026-12-09_071300_focused_4776` (the same 15) | `3254ec4` | **PASS**: 831 passed, 0 failed, 1 skipped within policy |
| `2026-12-09_072433_qualification_6874` | `3254ec4` | **PASS**: 5/5 nodes, 9 checks, 30 records; the owner's tree unchanged |
| Changed plan against `c160d17` | `3254ec4` | COMPLETE: 10 selectors, `doc-links`, 0 withheld, 0 gaps; 1 obligation (owner-local) |
| Collection; `inventory.py check` | `3254ec4` | 15,992; 0 problems, 270 features |
| `2026-12-09_072934_quick_8a28` | `65346a9` (the documents commit) | **FAIL on `doc-links` only**: links from `Briefing.md` and `Changelog.md` to the owner-deleted `ACT-v0.8.2-Phase9A-Review.md` and `ACT-v0.8.2-Application-Closeout.md` (both in the committed tree; the same pair as R2's `b9e7`); every other check PASS, `deps` included |

`4776` is the same selection as `3c29`, rerun after its environmental cause was identified; it does not erase `3c29`. **Not
run:** the full gate; the journeys; the `shared` regression component; macOS anything; real Edge synthesis; installation,
downloads, environment rebuilds; the consolidated native smoke (not built).

**I. Retain/replace/port disposition (16.55 F, reconciled with Windows; nothing removed or authorized).**

| Journey | Windows replacement evidence | macOS replacement evidence | Still unique to the journey | Recommendation (unchanged unless noted) |
|---|---|---|---|---|
| `shutdown.{converter,maker}-close-during-work` | **`a796`, `6874` PASS** (the clean verdict 16.55 required; `6022`/`b241` stay FAIL) | R1 `6027`, R3 `c6f9` | W physical Alt+F4 and real dialogs; M off-thread Tk audit; "no window" | Retirement-eligible once the clean-close checks and the macOS audit are in the native smoke (the W verdict condition is now met) |
| `shutdown.{converter,maker}-close-forced-landing` | `a796`, `6874` forced arms PASS | as above | crash detection end to end | Eligible only while both crash controls are retained |
| `control.act-orphan-seen-without-the-stop` | `a796`, `6874` control PASS (survivor found and ended) | as above | — | Only together with the close arms |
| `tts.cancel-during-narration` | `c197`, `d7dc`; **`0f5d` (`tts` regression, 0 failed)** | R3 PASS | physical click; clean close after; macOS audit; real Edge only in `edge-low-memory` | Eligible after the smoke carries the clean close and audit |
| `tts.pause-at-file-boundary` | `c197`, `d7dc`, `0f5d` | R1, R3 | control drawn; clean close | **Retain** |
| `metadata.confirmation-declined` | `c197`, `d7dc` | R1 | the real message box | **Retain** until the smoke carries one real box |
| `launcher.switch-tools-during-work` | `c197`, `d7dc` | R1 | physical click; real file dialog; long book; clean close | Eligible after the smoke |
| `converter.whole-book-replace-metadata` | `d7dc`, 30/30 | R3 + control | physical input; real dialog; clean close | Eligible with the smoke |
| `converter.cancel-during-encode` | `d7dc`, 30/30, **continuous route qualified on Windows** | R3, seeking fallback (no native continuous proof) | physical click; clean close; macOS continuous route | Eligible with the smoke; macOS continuous route stays with `m4b-scaling` |

Physical input, real dialogs and native clean shutdown are demonstrated only by the journeys (no replacement drives a
physical click, a real file dialog or a real message box; Windows closes by `WM_CLOSE` from outside). The macOS off-thread
Tk audit (MAC-032) exists only in the macOS journeys. The crash controls (`control.forced-landing-sees-the-crash`,
`control.act-crash-seen-with-the-root-released`) are required while any forced-landing journey is retired. Unrun: native
continuous-route proof on macOS; real Edge outside `edge-low-memory`. **Retain and port (unchanged from 16.55):**
`tts.pause-at-file-boundary`; `metadata.confirmation-declined`; the TTS, MP3, Metadata and Cover close and forced-landing
journeys; `shutdown.close-during-folder-scan`; both crash controls; N1 (`launcher.six-tools-at-three-sizes`,
`launcher.settings-survive-relaunch`, `maker.wheel-over-a-long-book`, `mp3.typed-values-survive-first-import`);
`m4b-scaling` with `reference.json`, `recipe.py`, `README.md` and its baselines; `edge-low-memory`;
`macos-native-dialogs`, `macos-visual`, `macos-kx10`; the interrupted-qualification contract tests; `acceptance_runner.py`
and every adapter, journey and qualification runner.

**J. P04-B/C migration handoff (constraints; nothing moved).**
1. *Live gate imports from `scripts/` (the gate puts `scripts/` on `sys.path`; listed per file, read 2026-12-09).*
   `verify.py`: `tts.engines.registry`, `shared.uv_runner` (`deps`), `shared.config`, `shared.version.VERSION`.
   `qualification/common.py`: `shared.process_containment`, `ffmpeg_health`, `paths`, `config`, `output_paths`,
   `subprocess_utils`. `qualification/panel_run.py`: `shared.ffmpeg_utils`, `subprocess_utils`, `job_control`;
   `tts.batch_convert`, `tts.epub`, `tts.worker_limits`. `scaling/bench_run.py`: `shared.paths`, `ffmpeg_utils`, `config`,
   `output_paths`, `subprocess_utils`; `scaling/qualify.py`: `shared.ffmpeg_utils`. `journeys/tts.py`: `shared.kokoro_env`;
   `tts.model_assets`, `tts.runtime_support`. `helpers/cleanup_journey.py`: `shared.cleanup_state`, `maintenance`,
   `paths`; `helpers/first_run_journey.py`: `shared.bootstrap`, `engine_policy`. `adapters/windows/app_launcher.py`:
   `launcher`; `shared.ffmpeg_health`, `paths`, `subprocess_utils`, `import_coordination`, `appearance`, `output_paths`;
   `adapters/windows/setup_launcher.py`: `shared.bootstrap`, `long_paths`; `adapters/macos/app_launcher.py`: `launcher`;
   `shared.child_ownership`, `appearance`, `subprocess_utils`; `adapters/macos/setup_launcher.py`: `shared.bootstrap`.
   `scripts/` path text (no import) in `helpers/import_closure.py`, `helpers/inventory.py`, `helpers/surface_discovery.py`,
   `journeys/setup.py`, `scaling/common.py`, `adapters/macos/app_session.py`. Each must resolve after the move (from
   `src/act` or by a shim the plan approves), with the gate's own tests run before and after.
2. *`acceptance_runner.py` and the adapters.* The runner imports no application module itself: it loads
   `journeys.common`, `helpers.media_fixtures`/`media_oracle`/`scratch`/`routine_context` and the platform's
   `adapters/{windows,macos}/containment` and `native_input`; the adapters' `app_launcher` imports `launcher` and the
   `shared` modules above to start the app. `close_during_work.py` uses `native_input`'s `DesktopLease` and
   `desktop_status`. The macOS adapters (`app_session`, `app_launcher`, `setup_launcher`) carry their own `scripts/` paths.
3. *Runtime entry points and launcher coordination.* `scripts/launcher.py`, `scripts/shared/bootstrap.py`, the host
   scripts and both `Setup_and_Run` launchers are each a protected entry (P04-A prologue; `python -m act` refuses until
   P04-B/C); the test `test_close_during_work.py`'s child imports `launcher` and `shared` from `config["scripts"]`.
4. *Resources and worker paths.* Worker programs started by path (the TTS/OmniVoice/Kokoro workers, the M4B and FFmpeg
   helpers), `shared/paths.py` and `env_paths.py` roots, resources and `files/runtime-data` must keep resolving from
   both the source tree and a packaged copy; `release.py`'s packaged-file list follows.
5. *`src/act` packaging.* The P04-A prologue finds `src/` from each entry's own file; no version constant in `src/act`;
   release packaging must include the moved modules (`release.py` refuses untracked or uncommitted packaged files).
6. *`routine_context.LAUNCH_ROOTS`.* Keyed by path text: `scripts/launcher.py` (`real-app-launch`),
   `scripts/shared/bootstrap.py`, `bootstrap_host.ps1`, `bootstrap_host_macos.sh` (`install`),
   `scripts/shared/release.py` (`release-build`), plus the gate's own roots. A moved entry needs its new path here, or
   it stops being refused under routine verification.
7. *Coverage and source scans.* `coverage.json`, `inventory.py` (every application source file mapped to a feature),
   `surface_discovery`, `import_closure`, `test_application_source_boundary`, `test_plan3_boundaries` and the subject-
   specific source scans read `scripts/` (and `src/act` since P04-A) by path; the feature maps cite `scripts/` paths.
8. *Baselines owed around the move.* Windows `tts` baseline: `0f5d` (above). Owed: the `shared` baseline (71 selectors
   in 60 modules on Windows, both platforms), macOS `tts`; one before/after comparison per platform with the move.
9. *Separate pre-merge deliverable.* OmniVoice six-voice previews: recorded, not generated or published here.

**Preserved.** Every journey, adapter, `acceptance_runner.py`, qualification scenario and runner, scaling file, baseline
and historical evidence (the FAIL `3c29`, `0f5d`, `6022`, `b241`, `497a` kept); the owner-local deletions, `.gitignore`
edit and untracked entries (`files/plans/archived-plans/`, `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`,
`files/run-temp/`, `scripts/project-status.py`); settings, environments, models, caches (the two uv entries uv itself
wrote are left as written), worktrees and earlier scratch. Kept from this checkpoint: `files/dev-work/d901r4/` (the trace
and the mutant plugin), `outputs/d901r4-{before,after}-{A,B,C}` (about 0.5 MB); `0f5d`'s gate scratch
(`%TEMP%\act-gate\c85c`, kept by the gate's rule after a non-PASS). Removed: this checkpoint's direct-run basetemps under
`files/run-temp/` (about 26 MB). `master` `cf2ab5b`, `0.8.2` `e5433d0` and `v0.8.2` (`7f7ffc9`) unchanged.

### 16.58 Next action — STOP for review

STOP for the planning/review agent's independent review of D-90-1-R4; no retirement is authorized and P04-B/C are not
authorized. Not self-accepted. Accepted progress unchanged: overall 40%, P00–P03 100%, P04 16.7% (P04-A). (Reviewed since:
16.59.)

### 16.59 D-90-1-R5 outcome — macOS pre-migration baseline and final closeout (DONE 2026-12-09, HOME-MacOS, Claude Code)

**Accepted (recorded from the D-90-1-R5 assignment, the planner's independent review).** **D-90-1-R4 QUALIFIED PASS**
(`3254ec4`, `65346a9`, `dcf5b42`; remote HEAD `dcf5b42` verified by the reviewer): a close-scenario run cannot be PASS when
an available arm record could not be copied and retained; the gate's existing keep-on-failure rule preserves the uncopied
record; normal runs keep their previous checks; no gate-finalization redesign; Windows Job Object behaviour unchanged. The
reviewer explicitly accepts the amendment to R3's evidence policy (Decisions 2026-12-09 R4 (2)). R4's Windows results are
recorded as reported (a796 and 6874 PASS; 0f5d FAIL on one num2words skip, 5,396 passed, 0 failed, 289 skipped; 3c29 FAIL
on the uv cache write the session guard caught; 4776 PASS, 831 passed; 8a28 FAIL on owner-local `doc-links` only; changed
plan COMPLETE; collection 15,992; inventory 270 features, 0 problems); every unsuccessful outcome stays recorded. **The
native Windows close-during-work requirement is satisfied.** Accepted progress **unchanged**: overall **40%**; P00–P03
**100%**; P04-A accepted, P04 **16.7%** (P04-B–F pending); P05–P09 pending. D-90-1 is preparatory and moves no percentage.

**Assignment.** Verify R4's correction natively on macOS, take the macOS `tts` and remaining `shared` regression
baselines, reconcile the 205-selector obligation across platforms, give the final assertion-level retain/replace/port
disposition and a precise P04-B/C handoff; no P04-B/C, no retirement. Start `dcf5b42` (local fast-forwarded from
`c160d17`; the incoming commits touched none of the owner-local paths). **No code commit: nothing under `scripts/`, `src/`,
`files/tests/` or the gate changed**; one documents commit. Interpreter `env/.venv/bin/python` (CPython 3.12.15, Tk 9.0.4,
pytest 9.1.1); FFmpeg/FFprobe 9.0.1 (`/opt/homebrew/bin`, the Riedl pair of R3); macOS 27.0.1 (26A434), arm64, 14 cores,
24 GiB, 519 GiB free. Nothing installed, downloaded or rebuilt.

**A. Preflight.** Local, remote and the protected references as the assignment states (`master` `cf2ab5b`, `0.8.2`
`e5433d0`, `v0.8.2` → `7f7ffc9`). Owner-local entries present and untouched: nine tracked deletions (four v0.7.x plans,
three v0.3.1 release-history files, two v0.6.6 proof JSONs) and the untracked `files/plans/archived-plans/`,
`files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/`, `scripts/project-status.py` (no `.gitignore`
edit on this machine). The bootstrap archives in `files/temp/bootstrap/` present. No ACT, Python test, FFmpeg or gate
process ran; older gate scratch `$TMPDIR/act-gate/1d5c` and `35a4` present (kept). Background load not stopped (the
owner's): VS Code's Pylance helper at about one core throughout (VS Code replaced that helper itself at about 08:42,
pid 3311 → 12268; the gate signals only processes it owns) and `mediaanalysisd` briefly; load 1.4–3.0 on 14 cores.

**B. R4's correction on native macOS.**
- *Committed routine test* `test_verification_gate_contract.py::test_a_close_record_that_could_not_be_copied_keeps_its_scratch_and_the_run_cannot_pass[every-record-copied|a-record-not-copied]`,
  direct: **2 passed**; again inside focused `f6a0` (below).
- *Synthetic integration control* (the routine test does not run the gate's own scratch finalization nor a copy failure
  beside a failing node): `files/dev-work/d901r5/r5_evidence_control.py` (ignored) runs the **real**
  `close_during_work.run` inside the **real** `Scenario.finish`, then the gate's **real** `judge_scenario`,
  `scenario_evidence_problems` (the policy's `pass_requires`) and `GateRun.remove_temp`; the runner's `mkdtemp` lands in
  the stage's TEMP inside a gate scratch root, as `stage_env` places it. Faked only: the desktop and lease (no window),
  the pytest session (writes two arms' records and a JUnit of the policy's seven nodes, starts nothing), one record's copy
  (`PermissionError`), the owner-tree readers, and the scratch root's parent (inside the control's folder). Every case
  also plants another run's scratch root and an unrelated folder beside it.

| Case | Committed runner (`dcf5b42`) | R3 mutant (`2c2e776` handling, no check) |
|---|---|---|
| A every record copied, every node passed | PASS, 11 checks (unchanged), 12/12 kept, runner and gate scratch removed | identical |
| B one record not copied, every node passed | **FAIL** on "evidence: every arm's record was kept"; 11 kept; the record's path and the retained scratch in `progress.log`; **gate scratch kept, the record on disk** | **PASS; gate scratch removed; the record lost** |
| C one record not copied, a node failed | FAIL (node, session, evidence); 11 kept; gate scratch kept, record on disk | FAIL; record on disk |
| D every record copied, a node failed | FAIL (node, session); 12 kept; runner scratch removed; gate scratch kept by its rule | identical |

  In every case and both variants the other run's scratch and the unrelated folder survived. Evidence:
  `files/dev-work/d901r5/control-after/`, `control-mutant-r3/`.
- *Focused* `2026-12-09_084739_focused_f6a0` **PASS** on `dcf5b42`: R4's Windows focused selection on macOS (its
  committed changed plan's ten modules plus `test_routine_guard`, `test_execution_plan`, `test_macos_p1b_gate`; 13
  selectors): 830 executed, **724 passed, 0 failed**, 106 skipped within rules (`windows-gate-harness` 104/104,
  `windows-filesystem-mechanics` 2/53), 240 s; cleanup, skips, coverage inventory, tree PASS. After it, no gate-kill
  survivor (`pytest-of-`, `qualify.py`, `test_waits` none), and `env/cache/uv/interpreter-v6` unchanged (one bucket of
  2026-12-07): R4's uv cache-miss write did not recur here.

**C. Native macOS close qualification.** `verify.py --mode qualification --platform macos --scenario
macos-close-during-work` (the supported invocation, plan printed first: COMPLETE, effects `native-desktop`,
`real-app-launch`): `2026-12-09_081612_qualification_4c38` **PASS** on `dcf5b42`, 62 s: process ownership by group,
cleanup PASS, the scenario 11 checks / 7 runs, `scenario-evidence` PASS (identity names HEAD, every `pass_requires` name),
tree unchanged; **42 records kept** (six per arm), the gate's scratch removed on the PASS. Per arm (`facts.json`):

| Arm | Node | Exit | Exit after close | FFmpeg seen / alive after | Survivors | Published | Notes |
|---|---|---|---|---|---|---|---|
| Converter plain | `[converter-plain]` | 0 | 1.16 s | 1 / 0 | none | nothing | stderr empty |
| Converter forced | `[converter-forced]` | 0 | 1.21 s | 1 / 0 | none | nothing | collection on a worker 0.003 s, root still held by the application |
| Maker plain | `[maker-plain]` | 0 | 1.14 s | 4 / 0 | none | nothing | |
| Maker forced | `[maker-forced]` | 0 | 1.16 s | 4 / 0 | none | nothing | collection on a worker 0.002 s, root held |
| Quit from macOS, Converter | `test_a_quit_delivered_by_macos...[converter]` | 0 | 1.26 s | 1 / 0 | none | nothing | |
| Quit from macOS, Maker | `...[maker]` | 0 | 1.21 s | 4 / 0 | none | nothing | |
| Stops and containment bypassed (control) | `test_with_the_mac_apps_stops_and_containment_bypassed...` | 0 | 0.08 s | 4 / **1** | **FFmpeg pid 4243, parent launchd** | temporaries only | the observer found it; the test's cleanup ended it (held 1, active after 0) |

No console or stderr tail in any arm (no fatal Tk marker); every arm's cleanup `terminated`, `not_ended` empty. Containment
3/3 (the owner's default output tree: 0 files before and after on this Mac; settings and logs unchanged; no Finder
window). The desktop lease was taken and released through `native_input.DesktopLease`; no held-lease or no-grant control
was repeated (R3's `764a` and `d901r3-control-nogrant` stand; the admission code is unchanged since).

**D. macOS `tts` regression baseline.** `verify.py --mode regression --platform macos --component tts` (plan: COMPLETE,
**134 selectors in 98 modules**, 37 node-level, 0 static checks, 0 withheld, 0 gaps, 19 obligations):
`2026-12-09_081739_regression_0d43` **PASS** on `dcf5b42` (tree clean apart from the owner-local entries, which the
fingerprint excludes), 1,007 s. pytest **5,685 collected and executed, 5,511 passed, 0 failed, 0 errors, 174 skipped**;
requested scope 1,070 items, all executed; cleanup, skips, coverage inventory (270 features), tree PASS. Skips, every one
within its darwin rule: `windows-process-and-job-mechanics` 81/114, `work-area-recovery-windows-only` 35/36,
`windows-engine-stand-ins-and-named-mutex` **34/34**, `below-the-aqua-minimum` 10/32, `windows-filesystem-mechanics`
7/53, `local-engine-windows-only` **4/4**, `windows-design-shell` 2/30, `optional-analysis-library-absent` **1/1** (exactly
`test_speech_normalize.py::test_the_verbalizer_agrees_with_num2words_where_installed`, "could not import 'num2words'";
`num2words` is absent from `env/.venv`, not installed). Three rules sit at their ceilings; none was changed. No unexpected
skip. Points of attention: the five Edge admission cases and the two other `admitted` cases (7 passed);
`test_cancel_semantics` 93 passed; `test_tts_worker_concurrency` 73 passed, 1 skipped (the Windows recovery case), E2,
its request-while-cancelling control and E3 among them; `test_edge_direct_concurrency` 14 passed;
`test_edge_failures` 61 passed; `test_low_memory` 79 passed, 28 skipped (Windows Job Objects); pause/resume-named cases
163 passed, 1 skipped; local engines `test_local_engine_worker` 49 passed, 4 skipped (`local-engine-windows-only`),
`test_omnivoice_synth` 100 passed, the Kokoro modules passed. Not run (the 19 obligations, as on Windows): journeys
`tts.edge-replay-direct-file`, `tts.edge-replay-folder-mixed`, `tts.service-failure-then-retry`,
`tts.cancel-during-narration`, `tts.pause-at-file-boundary`, `tts.pdf-without-text`, `launcher.six-tools-at-three-sizes`,
`shutdown.tts-close-during-work`, `shutdown.tts-close-forced-landing`, `tts.kokoro-local`; `edge-low-memory`; owner checks
`ACT.TTS.DIRECT`, `.FOLDER`, `.FINAL-TAIL`, `.SPEECH-PREP`, `.LAYOUT`, `.ENGINE.KOKORO`, `.ENGINE.OMNIVOICE`;
`test_omnivoice_phase1.py::test_real_clone_proof`. **The macOS PASS says nothing about Windows: `0f5d` stays FAIL on the
num2words skip, which win32 has no rule for.**

**E. macOS `shared` regression baseline.** The regression mode takes only `--component`; the 71 outstanding selectors
could be run only by hand-subtracting them into a focused run, which the assignment rules out, so the complete supported
component ran (its 23 overlapping selectors repeat the `tts` run's). Plan: COMPLETE, **94 selectors in 83 modules** (15
node-level), 0 static checks, **4 withheld**, 0 gaps, 34 obligations; byte-identical selector list to the preflight plan.
`2026-12-09_083439_regression_b356` **PASS** on `dcf5b42`, 731 s: pytest **4,467 collected and executed, 4,374 passed, 0
failed, 0 errors, 93 skipped**, all within darwin rules (`windows-process-and-job-mechanics` 36/114,
`below-the-aqua-minimum` 23/32, `windows-design-shell` 20/30, `windows-filesystem-mechanics` 12/53,
`case-insensitive-filesystem` **2/2**); requested scope 423 items, all executed; cleanup, coverage inventory, tree PASS.
By selector group: the **71 shared-only selectors (60 modules): 3,620 tests, 3,565 passed, 55 skipped, 0 failed**; the 23
overlapping: 847 tests, 809 passed, 38 skipped, 0 failed. Since R2's base `e637590` the only selected module that changed
is `test_cancel_semantics.py` (in both components); the application change since then is R2's `scripts/tts` Edge
correction, inside both runs' tree. Withheld: the four Windows `test_close_during_work.py` close arms (effects
`native-desktop`, `real-app-launch`), covered natively on Windows by `a796`/`6874`; on macOS their counterparts are the
`macos-close-during-work` nodes, run by `4c38` on the same HEAD. Obligations not run: 23 native journeys (the six tools'
close and forced-landing pairs, `close-during-folder-scan`, `tts.pause-at-file-boundary`, `converter.cancel-during-encode`,
`tts.service-failure-then-retry`, `mp3.typed-values-survive-first-import`, `cover.letterbox-numbered-run`,
`tts.edge-replay-folder-mixed`, `metadata.confirmation-declined`, `launcher.settings-survive-relaunch`,
`maker.wheel-over-a-long-book`, `maker.build-with-chapters-and-artwork`, `metadata.save-tags-then-clear`,
`inventory.live-surfaces`); owner visual checks `ACT.SHARED.APPEARANCE`, `ACT.SHARED.BUTTON-ROLES`; heavyweight nodes:
the three `test_macos_close_during_work.py` functions (**discharged on macOS by `4c38`**), the two `test_close_during_work.py`
functions (Windows; `a796`/`6874`), and **the two `test_root_lifetime.py` heavy functions
(`test_with_the_accidental_holders_emptied_the_application_still_holds_its_root`,
`test_the_negative_control_crashes_once_the_application_holder_is_gone_too`), which no scenario names: owed on both
platforms, run only by a full gate.**

**F. Cross-platform reconciliation of the 205-selector obligation** (the changed plan against `e637590`: `tts` 134 in 98
modules ∪ `shared` 94 in 83 = **205 selectors in 158 modules**, 23 shared; recomputed from today's plans, identical).

| Part | macOS | Windows |
|---|---|---|
| `tts` 134 selectors | **`0d43` PASS** (0 failed) | `0f5d`: 0 failed, gate **FAIL** (num2words skip) |
| 23 overlapping selectors | `0d43` and `b356` (0 failed) | `0f5d` (0 failed) |
| 71 `shared`-only selectors (60 modules) | **`b356` PASS** (3,620 tests, 0 failed) | **owed** (P04-B's first step) |
| 4 withheld Windows close nodes | not applicable (macOS counterpart: `4c38`) | `a796`, `6874` PASS |
| 3 macOS heavy close functions | `4c38` PASS | not applicable |
| 2 `test_root_lifetime` heavy functions | **owed** (full gate only) | **owed** (full gate only) |
| Journeys, `edge-low-memory`, owner checks, `test_real_clone_proof` | not run | not run |

**On macOS the 205-selector test obligation is discharged (0 failed, both gate verdicts PASS).** On Windows the `shared`
baseline (71 selectors in 60 modules) remains and is a P04-B pre-move requirement; `0f5d`'s FAIL stands until the num2words
decision. The whole obligation is not satisfied on both platforms.

**G. Changed plan, collection, inventory.** `--mode changed --base c160d17 --plan` on `dcf5b42` (with the owner-local
working tree): COMPLETE, 12 selectors, `doc-links`, `docnames`, `docs`, 0 withheld, 0 gaps, one obligation (Windows,
raised by an owner-local untracked plan under `archived-plans/`). It differs from R4's Windows plan (10 selectors) only through each
machine's owner-local entries (here `test_epub_retirement`, `test_plan3_boundaries`, `test_speech_g1` and the three
document checks; R4's `test_dev_work_isolation` is not selected here), so `f6a0` ran R4's ten plus its three. Collection **15,995** on macOS (R3
15,993; R4 +2). `inventory.py check`: **0 problems, 270 features**. After the documents commit: H (quick and changed).

**H. Verification (HOME-MacOS, agent-run, sequential; gate evidence under `files/dev-work/verification-gate/outputs/`,
controls under the ignored `files/dev-work/d901r5/`).**

| Run | Commit | Result |
|---|---|---|
| Direct: the R4 routine test | `dcf5b42` | 2 passed |
| Synthetic control A–D, committed runner | `dcf5b42` tree | A PASS, scratch removed; B, C FAIL with the record on disk and the gate scratch kept; D normal failure; bystanders survive |
| Synthetic control A–D, R3 mutant | `dcf5b42` tree + mutant | **B PASS and the record lost** (the control discriminates) |
| `2026-12-09_081612_qualification_4c38` | `dcf5b42` | **PASS**: 7/7 nodes, 11 checks, 42 records, scratch removed |
| `2026-12-09_081739_regression_0d43` (`tts`) | `dcf5b42` | **PASS**: 5,511 passed, 0 failed, 174 skipped within rules, 1,007 s |
| `2026-12-09_083439_regression_b356` (`shared`) | `dcf5b42` | **PASS**: 4,374 passed, 0 failed, 93 skipped within rules, 731 s |
| `2026-12-09_084739_focused_f6a0` (13 selectors) | `dcf5b42` | **PASS**: 724 passed, 0 failed, 106 skipped within rules, 240 s |
| Changed plan against `c160d17`; collection; inventory | `dcf5b42` | COMPLETE (G); 15,995; 0 problems, 270 features |
| `2026-12-09_085605_quick_149d` | `2ec83a5` (the documents commit) | **PASS**, every check, `doc-links` and `deps` included |
| `2026-12-09_085626_changed_745b` (against `dcf5b42`: 6 selectors, `doc-links`, `docnames`, `docs`) | `2ec83a5` | **PASS**: 501 passed, 0 failed, 0 skipped; one obligation (Windows, owner-local) |

No run of this checkpoint failed. Earlier FAIL, BLOCKED and INCOMPLETE results (`0f5d`, `3c29`, `8a28`, `497a`, `6022`,
`b241`, `227d` and the rest) stand. **Not run:** the full gate; any journey; `edge-low-memory`, `m4b-scaling` and the other
macOS scenarios; real Edge synthesis; owner listening or visual checks; the two `test_root_lifetime` heavy functions;
anything on Windows; installation, downloads, environment rebuilds; the consolidated native smoke (not built).

**I. Final assertion-level disposition (16.55 F and 16.57 I reconciled with this checkpoint; nothing removed or
authorized).** "Retirement-eligible" means a reviewer may authorize that one removal once its conditions hold; "retain"
keeps it runnable and mapped; "port" moves it with P04-B/C. Every journey stays registered and runnable.

| Item | Original assertion (journey) | Replacement coverage | Native Windows evidence | Native macOS evidence | Negative controls | Unique to the journey | Remaining qualifications | Recommendation |
|---|---|---|---|---|---|---|---|---|
| E1 close, Converter and Maker | `shutdown.{converter,maker}-close-during-work`: the real app closed by a person while really working exits cleanly, reaps FFmpeg, publishes nothing | W `close-during-work` (`test_close_during_work.py` `[converter-plain\|maker-plain]`); M `macos-close-during-work` (`[converter-plain\|maker-plain]`, Quit from macOS `[converter\|maker]`) | `a796`, `6874` PASS (`6022`/`b241` FAIL kept) | R1 `6027`, R3 `c6f9`, **R5 `4c38`** PASS | the stops-bypassed control in every run; R1 lease-held `227d`/`387b` | W physical Alt+F4, real file dialogs; M whole-run off-thread Tk audit (MAC-032); "no window" | the native smoke (16.55 F) not built | Retirement-eligible once the smoke carries the clean-close checks and the macOS off-thread audit; port the scenarios |
| E1 forced landing | `shutdown.{converter,maker}-close-forced-landing` | the same scenarios' `-forced` nodes | `a796`, `6874` | `c6f9`, **`4c38`** (collection on a worker, root held) | as above | end-to-end crash detection | both crash controls must stay | Eligible only while `control.forced-landing-sees-the-crash` and `control.act-crash-seen-with-the-root-released` are retained |
| E1 control | `control.act-orphan-seen-without-the-stop` | the scenarios' bypassed-stops nodes; routine observer nodes (run in `b356`) | `a796`, `6874` (survivor found, ended) | `c6f9`, **`4c38`** (pid 4243 found, ended) | it is the control | — | — | Only together with the close arms |
| E2 Cancel | `tts.cancel-during-narration` | `test_tts_worker_concurrency.py::test_cancel_pressed_with_requests_in_flight_...`, `::test_a_request_opened_while_cancelling_...`; the five admission cases | `c197`, `d7dc`, `0f5d` (0 failed) | R1, R3 direct + `3de5`; **R5 `0d43`** | request-while-cancelling; deaf-Cancel mutant (R1); admission mutants (R2/R3: 3 and 5 failed) | physical click; clean close after a cancelled run; macOS audit; real Edge only in `edge-low-memory` | smoke | Eligible after the smoke carries the clean close and the audit |
| E3 Pause | `tts.pause-at-file-boundary` | `::test_pause_pressed_mid_file_...` | `c197`, `d7dc`, `0f5d` | R1, R3; **R5 `0d43`** | lost-press mutant (16.49) | control drawn on screen; clean close | — | **Retain** (planning direction) |
| E4 Declined | `metadata.confirmation-declined` | `test_metadata_panel_branches.py::test_declining_remove_series_numbering_...`, `::test_a_decline_that_quietly_drops_...` | `c197`, `d7dc` | R1 focused `8191` on `fa5f7f8`; sources unchanged since (`git diff fa5f7f8 dcf5b42` empty for `scripts/shared`, `m4b`, `artwork`, `launcher.py`, `src` and the module) | dropped-edit control; ignore-the-answer mutant (R1) | **the real message box** | smoke with one real box | **Retain** until the smoke carries one real message box |
| E5 Switch | `launcher.switch-tools-during-work` | `test_launcher_smoke.py::test_a_converter_run_keeps_going_...` | `c197`, `d7dc` | R1 `8191`; sources unchanged since | four mutants (R1) | physical click; real file dialog; long book; clean close | smoke | Eligible after the smoke carries one physical click and one real file dialog |
| C1 typed quality | `converter.whole-book-replace-metadata` | `test_m4b_converter_journey_equivalents.py::test_a_typed_quality_reaches_the_encoded_whole_book_...` | `d7dc` (30/30) | R3 (51,930 vs 78,538 bit/s) and `3de5`; sources unchanged since `2c2e776` | ignored-quality mutant fails | physical typing and click; real dialog; clean close | smoke | Eligible with the smoke's dialog and close |
| C2 late Cancel | `converter.cancel-during-encode` | `::test_cancel_clicked_while_a_late_chapter_encodes_...[production\|continuous]` | `d7dc`; continuous route qualified on Windows | R3 0.105/0.121 s, `3de5`; **`[continuous]` = seeking fallback (this FFmpeg build not qualified)** | 6 s-stop mutant fails | physical click; clean close; **native macOS continuous-route proof** | the macOS continuous route stays with `m4b-scaling`'s qualification; FFmpeg not replaced | Eligible with the smoke's close; continuous route carried forward |

**D-90-1 closeout direction (proposed; awaiting review).** Replacement coverage is implemented and demonstrated on both
platforms (Windows R2/R4; macOS R1/R3/R5); every journey's unique coverage is preserved by keeping the journey; still-live
verification consumers are retained and ported in P04-B/C; any retirement is a later, separate authorization; no
original coverage was deleted. Physical input, real file dialogs, real message boxes, native clean shutdown and the macOS
off-thread Tk audit remain demonstrated **only** by the journeys. **Retain and port (unchanged):** every original
journey; `tts.pause-at-file-boundary`; `metadata.confirmation-declined`; the TTS, MP3, Metadata and Cover close and
forced-landing journeys; `shutdown.close-during-folder-scan`; `control.forced-landing-sees-the-crash`,
`control.act-crash-seen-with-the-root-released`; N1 (`launcher.six-tools-at-three-sizes`, `launcher.settings-survive-relaunch`,
`maker.wheel-over-a-long-book`, `mp3.typed-values-survive-first-import`); `m4b-scaling` with `reference.json`, `recipe.py`,
`README.md` and its baselines; `edge-low-memory`; `macos-native-dialogs`, `macos-visual`, `macos-kx10`; the
interrupted-qualification contract tests; `acceptance_runner.py` and every adapter, journey, qualification runner and
coverage mapping. The consolidated native smoke is not built here.

**J. P04-B/C migration handoff (16.57 J verified against `dcf5b42` and corrected; nothing moved).**
1. *Corrections to 16.57 J's import list* (`grep` of the gate, `outputs/` excluded): `qualification/panel_run.py` imports
   `tts.batch_convert`, `tts.epub2tts_gui`, `tts.worker_limits` and `tts.epub2tts_edge.epub2tts_edge` (16.57 named
   `tts.epub`); `scaling/bench_run.py` also imports `m4b.m4b_continuous`, `m4b.m4b_execution`, `m4b.m4b_probe`,
   `m4b.converter.m4b_converter`, `m4b.converter.m4b_metadata`, `m4b.converter.m4b_plan`, and `scaling/qualify.py`
   `m4b.m4b_continuous`; `qualification/macos_kx10.py` imports bare `child_ownership` (the macOS session puts
   `scripts/shared` on `sys.path`). `scripts/` path text also in `helpers/routine_context.py` (`LAUNCH_ROOTS`),
   `helpers/selection.py` (`PYTHON_ROOTS`), `qualification/common.py` (`SCRIPTS`, `code_digest`'s roots, identity's
   `dirty` paths), `qualification/edge_low_memory.py` and `qualification/macos_kx10.py`, besides 16.57 J's six. The rest of
   16.57 J 1–7 holds as written.
2. *Destinations (section 6).* `scripts/launcher.py` → `act/app/launcher.py` (GUI entry `act/__main__.py`);
   `shared/{paths,config,settings,logging_setup,version,cancellation,job_control,importing,import_coordination,source_readback,book_workspace,output_paths,numbering,work_area}`
   → `act/core/…`; `shared/ffmpeg_*`, `macho`, `metadata`, `image_capabilities`, `artwork/*`, `m4b/m4b_*` → `act/media/…`;
   `shared/bootstrap*`, `uv_runner`, `engine_env`, `kokoro_env`, `venv_integrity`, `app_python`, `engine_lease`,
   `record_access`, `process_containment`, `child_*`, `subprocess_utils`, `close_terminal`, `long_paths`, asset stores,
   `maintenance`/`cleanup_*`, `optional_setup_*`, `tts/model_assets`, `runtime_support`, `setup_support`,
   `tts/engines/registry`, `engine_policy` → `act/runtime/…`; `appearance`, `ui_theme`, `job_ui`, `book_workspace_ui`,
   `preferences_ui`, `optional_setup_panel`, `m4b_artwork_ui` → `act/ui/…`; the tools → `act/features/{cover_image,mp3,
   m4b_converter,m4b_maker,m4b_metadata,tts}/…` (Edge under `features/tts/edge/`, local engines under
   `features/tts/engines/`); `shared/release.py` → `files/dev-tools/` (P04-E); `m4b/m4b_numbering.py` retired (callers
   import `core.numbering`).
3. *Must land atomically (one commit, the P04-B+C checkpoint of section 12).* (a) the module moves, the scripted import
   rewrite, string module names (`TOOLS`, `WORKER_MODULE`, `ENVIRONMENT_MODULES`, registry installer/worker strings,
   `launcher` compares) and `parents[N]` depths; (b) worker scripts started by path and the strings naming them, with
   `paths.py`/`env_paths.py` roots and resource loading (`act/resources/voices/omnivoice/`), `python-downloads.json`,
   JSON data, `.gitattributes` rules; (c) both `Setup_and_Run` launchers, the host scripts and stage 0, with the P04-A
   prologue's `src/` discovery and `python -m act` enabled; (d) the gate's own consumers: `verify.py`
   (`tts.engines.registry`, `shared.uv_runner`, `shared.config`, `shared.version`), `qualification/{common,panel_run,
   macos_kx10,edge_low_memory}.py`, `scaling/{bench_run,qualify,common}.py`, `journeys/{tts,setup}.py`,
   `helpers/{cleanup_journey,first_run_journey,import_closure,inventory,surface_discovery,selection,routine_context}.py`,
   `adapters/{windows,macos}/{app_launcher,setup_launcher}.py`, `adapters/macos/app_session.py`;
   (e) `routine_context.LAUNCH_ROOTS` gains the moved `launcher`, `bootstrap`, `bootstrap_host*`, `release` paths (or the
   moved entries stop being refused under routine verification); (f) `coverage.json` and the source inventory
   (`inventory.py restamp`/mapping of every moved file), `surface_discovery`, `import_closure`,
   `test_application_source_boundary`, `test_plan3_boundaries` and the subject-specific source scans, so `inventory.py
   check` and every gate keep 0 problems; (g) `verification.json`'s node ids (`pytest_nodes`, `pass_requires`, skip-rule
   `nodeids`) for any test module renamed or moved (P04-D moves tests; P04-B/C should not); (h) `maintenance.PROTECTED_RELATIVE`
   keeps protecting `src` (and `scripts` while it exists). The packager (`release.py`, P04-E) must not build a candidate ZIP
   from an intermediate state; `maintenance` and `release.py` refuse untracked packaged files.
4. *Retained test and qualification consumers to keep green across the move:* `test_close_during_work.py` (its child imports
   `launcher` and `shared` from `config["scripts"]`), `test_macos_close_during_work.py` (`shared.child_ownership`,
   `shared.child_guardian` privates, `launcher.LauncherApp._on_close`, `subprocess_utils.enable_containment`), E2's patch
   target `tts.epub2tts_edge.epub2tts_edge`, `test_m4b_continuous.py` (`scaling/reference.json`), the interrupted-
   qualification contract tests, `acceptance_runner.py` (by path from `inventory.py`) with the adapters and journeys, and
   every qualification runner.
5. *Recommended first P04-B scope (section 12: P04-B and P04-C land as one atomic checkpoint).* Step 0, before any move:
   the **Windows `shared` regression baseline** (`verify.py --mode regression --component shared` on HOME-PC, quiet
   machine; the 71 owed selectors) and an owner decision on num2words if a clean Windows `tts` verdict is wanted as the
   pre-move reference (else compare `0f5d` by id). Then one checkpoint: `git mv` of every production module per section 6
   with (a)–(h) above in the same commit, no logic change, no compatibility wrappers beyond those section 6 already plans
   (the `m4b_numbering` re-export is retired, not kept); prove launch on both platforms from the moved tree before commit;
   after the move, rerun per platform the same `tts` and `shared` components and `macos-close-during-work`/`close-during-work`
   and compare by node id with `0d43`/`b356`/`4c38` (macOS) and `0f5d`/the new `shared`/`6874` (Windows); a changed
   collection count must be explained by renamed ids only. Tests stay in `files/tests` until P04-D.

**K. Outstanding owner decisions and carry-forward (nothing decided or implemented here).** D-90-6 (the sealed `e12e`
evidence is gone; recommended: selective retirement of `test_r3_privacy.py::test_r3_a_sealed_historical_run_still_reads_back_and_its_own_identity_is_current`
once its unique coverage is accounted for; test, docs and evidence unchanged; never recreated); num2words (recommended: an
exact win32 rule mirroring darwin's `optional-analysis-library-absent`; policy, dependencies and manifests unchanged; a
prerequisite for the next Windows full gate); the POSIX gate's SIGTERM/SIGHUP handling (P04-E; SIGKILL a documented
limit; R3's fixture cleanup is test lifecycle only); uv's interpreter-cache write into the real `env/cache` on a cache miss
in the routine `deps` test (P04-E unless it blocks; the session guard unchanged; not reproduced on this Mac today);
historical resource deletion and gate-scratch cleanup (unauthorized; R4's Windows `c85c` and this Mac's `1d5c`/`35a4`
kept); D-90-4 (`scripts/project-status.py`); D-90-5 (`AGENTS.md` wording); Windows foreign-engine, whole-env junction and
interrupted engine-install checks; Windows Smart App Control / OmniVoice DLL risk (P08-A); the released-v0.8.2 macOS
performance baseline; native macOS UI and startup-performance observations; the qualified offline-operation results;
**the native macOS continuous-route limitation** (this FFmpeg build is not qualified; nothing forced, upgraded or
replaced); the two `test_root_lifetime` heavy functions (full gate); the consolidated native smoke (a later assignment).
OmniVoice six-voice previews remain a separate pre-merge deliverable; none generated or published.

**Preserved.** Every journey, adapter, `acceptance_runner.py`, qualification scenario and runner, scaling file, baseline
and historical evidence; R3's `files/dev-work/d901r3/` and R4's records; the owner-local deletions and untracked entries;
settings, environments, models, caches (`env/cache` unchanged), worktrees, the owner's audiobook sources and outputs (not
opened), earlier scratch (`$TMPDIR/act-gate/1d5c`, `35a4`). Kept from this checkpoint (ignored): `files/dev-work/d901r5/`
(plans, the control, its mutant and outputs). The gate's four runs removed their own scratch on PASS. `master` `cf2ab5b`,
`0.8.2` `e5433d0` and `v0.8.2` (`7f7ffc9`) unchanged.

### 16.60 Next action — STOP for final closeout review

STOP for the planning/review agent's independent final closeout review of D-90-1 (R5 proposes the disposition in 16.59 I;
not self-accepted). No retirement is authorized; P04-B/C are not authorized. Accepted progress unchanged: overall 40%,
P00–P03 100%, P04 16.7% (P04-A).

### 16.61 P07-A outcome — verification gate simplification and canonical changed-file routing (DONE 2026-12-18, HOME-PC, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` confirmed at startup, reasoning effort High as assigned) on HOME-PC, branch `feature/p07-developer-experience` (from `a905c4a`, tree `d53f7f07`). Four code commits
(`45cfced`, `c64c2c8`, `bb33fb8`, `5a22ba4`; tree `7492c64e`; no application source, so no `src/` file, changed) and one documents commit. Agent-run; no sub-agent; nothing installed, authenticated, configured,
downloaded or acquired; no live Edge, model or security-setting action; no native journey run or needed. Not self-accepted.

**A. Recorded from planning.** P06 ACCEPTED WITH QUALIFICATIONS (100%): macOS full gate `0bd7` PASS on `6ddc6ec` (16,717 collected, 16,241 passed, 476 skipped, 0 failed, 49 of 49 journeys, 267 of 267); Windows full gate
`e5dc` on `f31376c` FAIL on the one restricted `tts.kokoro-local` journey only (16,714 collected, 16,067 passed, 647 skipped, 0 failed, 55 of 56 journeys, 267 of 267), accepted for P06's milestone and not waived for release (P08
decides); the interrupted `f856` stays INCOMPLETE; both gates tested the same application source and tests; P06 owes no further native verification. Overall 70%; P07 0% accepted.

**B. Baseline (A1).** The starting commit, tree and the fifteen protected references matched; the environment was healthy (`env/.venv`, Python 3.12.15, pytest 9.1.1), no Python process and no other project's GUI session on the desktop, 173 GB
free; collection 16,714 (the accepted figure); the owner-local state (18 deleted tracked files, `.gitignore`, `scripts/`, `files/plans/archived-plans/`, `files/run-temp/`) recorded and never staged. Classification of what the gate holds: active
safeguards (the routine guard, collection protection, the selector, source-identity and cleanup checks); active native obligations (journeys, qualification scenarios); useful utilities (`inventory.py`, `release.py`); inert remnants (the
guarded-group split, a legacy launch root, stale routes); duplicate infrastructure (the routine marker contract kept in the gate folder though the suite's own guard consults it); historical readers (the quick-plan reader of sealed
records); retirement candidates needing an owner (E below).

**C. Implemented (A2, A3), each with the safeguards it must keep.**

| Change | Why it was safe | Safeguards kept |
|---|---|---|
| The guarded-group split removed from `execution_plan.py`, the pytest partition report and `verify.py` (commit `45cfced`) | `guarded_pytest.py` and `guarded_groups.json` were retired in P01-A; the map was always empty | complete ordinary selection, selector validation, duplicate and overlap detection, collection completeness, missing-module and node detection, requested-scope reconciliation; the quick-plan reader still reads a sealed `guarded: {}` and still refuses a populated map |
| `routine_context.py` moved from the gate's `helpers/` to `tests/support/` beside `routine_effects.py` (`c64c2c8`); 18 loaders updated together | one authority, and the suite no longer reaches into the gate folder (section 10) | the marker contract, `refuse_under_routine`, every heavyweight entrypoint's refusal; new test resolves all 18 loaders against the real tree (a wrong depth in two loaders fails it) |
| Three dead functions (`git_changes.require_untracked_private` and `admit_index`, `verify.coverage_problems`), `RUNNER_SUPPORT`, the legacy launch root `scripts/shared/release`, the `gate_controls` rule, the unread `no_selection` key, 22 stale `scripts/*` routes, the root `config.toml` route and a `Cloned-Voice-Uploads` route (`c64c2c8`, `bb33fb8`, `5a22ba4`) | no reference in any tracked Python, JSON or Markdown file; each belonged to retired admission, the v0.7.2 seed check or the pre-v0.9.0 layout | `inventory.py check` (which replaced `coverage_problems`), the layout canary (one `scripts/` directory route replaces the 22), the policy guard that every routed path exists |
| Canonical `changed` routing (`bb33fb8`) | reverse-import reaching no longer discriminates (317 of 330 test modules reach `src/act` through the launcher and string-named hubs; even without them 90 or more reach a leaf source), so every source change was INCOMPLETE (`over-budget`) | see D |

**D. Canonical changed-file routing, before and after** (the cases are in `files/dev-work/p07a/baseline/routing-*.json`; each is a real plan of the router over a synthetic change of the real tree).

| Change | Before | After |
|---|---|---|
| a TTS, MP3, core, shared-media or deleted application source | INCOMPLETE, gap `over-budget`, one component named by a tool id no component carried (`mp3-tool`) | COMPLETE: its reviewed feature tests run and its component regression is owed as an obligation (`component:tts`, `mp3`, `shared`; core owes cover, maker, metadata, mp3 and tts) |
| a moved source (rename) | INCOMPLETE | COMPLETE; the old side clears when the new side routes |
| a relocated test at its old `files/tests/` path, or its rename | INCOMPLETE, `unmapped` | COMPLETE: it routes to the same-named module under `tests/` |
| a legacy `scripts/` source | INCOMPLETE, `unmapped` | COMPLETE: the layout canary |
| an unknown path, an unknown Python module | INCOMPLETE, `unmapped` | INCOMPLETE, `unmapped` (a visible gap, never a PASS; unchanged) |
| `tests/support/`, `tests/conftest.py`, `tests/pytest.ini` | INCOMPLETE (pytest.ini COMPLETE with four controls) | INCOMPLETE, `over-budget`: suite-wide infrastructure selects representative controls and owes a broader regression, all three alike |
| config, env manifests, docs only, gate source, policy, coverage, a changed test | COMPLETE | COMPLETE (unchanged) |

The router now keeps four things apart: executable tests, static checks, native and qualification obligations, and gaps. A tool without a regression component of its own is a gap, not a guess; a test guard holds that every coverage tool
maps to exactly one component. For the candidate itself, `changed --base a905c4a` is INCOMPLETE by design (three gaps: `tests/support/routine_context.py` and `routine_effects.py`, which are suite-wide, and one withheld heavyweight native
test; 42 selectors, 2 static checks, 64 obligations). **The 37 historical census ids** (the frozen v0.8.x `macos.features.*.failing` lists in `coverage.json`) are exactly the ids that no longer resolve, none missing coverage:
10 Qwen3 and Chatterbox layout tests (removed by P01-C), 1 parametrization renamed with the OmniVoice conversion environment, 6 long-path boundary parametrizations whose numbers moved, 17 `omnivoice_layout` and 3 `omnivoice_setup` tests
(removed with the cross-version migration and the pre-uv installer by v0.8.2 Phase 5B, P02-A and P02-C). Recorded, not edited: `coverage.json` is history and the file's reshaping is P07-C. **OmniVoice `test_real_clone_proof`** is skipped
at collection by `skipif(not admitted("real-engine"))`, a constant true at import in every mode, so even a granted full run never executes it; it is the only node of an otherwise complete module listed as a qualification obligation.
Left as it is: a test-time skip would load a multi-gigabyte model in a full gate through `files/dev-tools/omnivoice_p1.py`, which still names the retired `.venv-omnivoice` layout, and would widen engine use. For P08 (retire the stale tool or
update it, then decide the test).

**Verification of the committed candidate `5a22ba4`** (agent-run; no tree change during any run): collection 16,714 to 16,720, the same unique ids after the last commit (16 removed: the guarded-group-only tests and one superseded
over-budget test; 22 added: routing, loader and reader tests); `inventory.py check` 0 problems, 270 features, 267 required, no required test id removed (the only ids that do not resolve are the 37 above); `regression --component gate`
`2026-12-18_151216_regression_4292` PASS (832 passed, 1 skipped, 118 of 118 scope items executed); the 42 reviewed selectors of the candidate's own changed plan, `focused` `2026-12-18_152504_focused_c8a5` PASS (2,287 passed, 60 skipped each
within its rule, 0 failed); earlier targeted runs of the verification, repository and routing modules passed (one failure in a 1,706-test run came from a repository-local pytest basetemp and passes outside the repository; one meta-guard
failure from a raw `rglob` in the new loader test was fixed in the test). `quick` `2026-12-18_151141_quick_87ad`: FAIL on `doc-links` alone, the owner's deleted files (the committed tree: 81 relative links, 0 broken; the working tree: 43
broken, every one to `ACT-v0.8.2-Phase9A-Review.md` or `ACT-v0.8.2-Application-Closeout.md`; nothing restored or weakened). Negative controls, each mutated, shown to fail, restored byte-identical, with a no-change control: a wrong parent
index in two loaders, a stale route with a missing target, one component serving two tools.

**E. Retained, and the consolidated owner-decision list (nothing below is retired or authorized; every item stays registered, mapped and runnable).** Recommendation key: retain / replace / retire.

| # | Mechanism | What it uniquely establishes | Replacement evidence | Recommendation | Authorization needed |
|---|---|---|---|---|---|
| 1 | Native journeys, `adapters/{windows,macos}`, `acceptance_runner.py` | physical input, real file dialogs and message boxes, native clean shutdown, macOS off-thread Tk audit; crash controls | E1 to E5 scenario tests (Windows and macOS evidence, 16.49 to 16.59) | retain now; later replace with the smallest native acceptance surface (one consolidated smoke carrying a clean close, one real message box, one physical click, one real file dialog and the macOS audit); retire only the journeys 16.59 I marks eligible, after the smoke exists | the owner's approval of the smoke's scope and of each named removal |
| 2 | Qualification scenarios and runners: `m4b-scaling` with its reference digests, `edge-low-memory`, `close-during-work`, `macos-native-dialogs`, `macos-visual`, `macos-kx10`, `macos-close-during-work`, the interrupted-qualification contract tests | the large Converter workload, the macOS continuous-route proof, low-memory Edge, native dialogs, visual and KX-10 behaviour | none for the large workload and the macOS continuous route | retain through P08 (the Converter comparison needs the digests); decide after P08's performance comparison | the owner, after P08 |
| 3 | Gate modes `qualification`, `full`, `regression --component`, `--plan` | they produced every P06 acceptance verdict | none | retain; section 10's retire column stays a target for after the release acceptance (P08, P09) | the owner, after that acceptance |
| 4 | `coverage.json` (270 features, 267 required) and `verification.json` beyond `quick` | the product-feature ledger the full gate judges | none | retain; P07-C reduces what they must name; whether `coverage.json` stays the authority is the owner's | the owner |
| 5 | Reverse-import routing (`helpers/import_closure.py`, `selection.ReverseIndex`) | nothing discriminating: nearly every test module reaches a source file through the launcher and string-named hubs; routing now rests on reviewed feature tests, the budget and component obligations | the source and test correspondence (P07-C) | retire after P07-C proves the correspondence (the plan already approves this conditional retirement) | none beyond confirming the condition |
| 6 | Gate self-test campaigns (section 9.4's list) | the retained gate's own behaviour | none | retire only with the mechanism each tests; retained while it exists | with its mechanism |
| 7 | D-90-6: `test_r3_a_sealed_historical_run_still_reads_back_and_its_own_identity_is_current` | the integrity of a sealed historical run that no longer exists (it skips; a Windows full gate counts that skip) | synthetic reading and identity tests | retire that one test | the owner (still pending) |
| 8 | OmniVoice `test_real_clone_proof` and `files/dev-tools/omnivoice_p1.py` | a real clone proof the retired layout can no longer run | none | P08: retire the stale tool or update it, then decide the test | the owner, with the engine-use decision |

**F. Remaining P07 work (none begun).** P07-B: Ruff, pinned and conservative, a developer command, no mass reformat (it adds a development dependency and updates its lock). P07-C: the final source and test correspondence and
collection protection, the census reshaping, and the retirement in E5. P07-D: the canonical documents consolidated (Briefing, Handoff, Feature Map, Decisions, Changelog). P07-E: historical resources and evidence organized. P07-F:
repository cleanliness and an agent-navigation review.

**G. Preserved, and what is owed.** The fifteen protected references were verified unchanged before the work and again before publication; `settings.json`, the archives (Windows `6efbe6c8…1ad5`, macOS `4196d74f…586a`, manifest
`2e0c72ab…6d88`), historical `dist/` archives, the packaging allowlist and the OmniVoice clone-reference identities were not touched; the owner-local Git state is unchanged (the 18 deleted tracked files, `.gitignore`, `scripts/`,
`files/plans/archived-plans/`, `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/`); the owner's v0.8.2 application and the other project's session were left alone. **Native macOS confirmation owed (bounded; no GUI
campaign):** on the Mac, `regression --component gate` and the same 42 selectors run as one `focused` request (the list is `files/dev-work/p07a/baseline/focused-args.txt`); they hold the Darwin-only tests that skip here
(`test_macos_p5_first_run_choices`, `test_macos_p5_clear_downloaded_data`, `test_macos_p5_platform_exception`, `test_macos_p1b_gate`, `test_macos_p1b_closeout_gate`, `test_macos_p1b_visual_remediation`). The macOS adapters and
runners load the guard from its new place, proven here by the loader test only; the next macOS native run confirms them at run time. Evidence: `files/dev-work/p07a/` (ignored).

### 16.62 Next action — STOP for independent review of P07-A

STOP for planning's independent review of P07-A (not self-accepted). Overall accepted progress stays 70%; P07 0% accepted until reviewed. Recommended next, if accepted: P07-B (Ruff), which is independent of the rest; P07-C may
equally go first and is where E5 and the census reshaping land. Nothing is merged, tagged or released; P07-B and P08 are not authorized.


### 16.63 P07-C outcome — source and test correspondence, the 37 census ids and collection protection (DONE 2026-12-18, HOME-MacOS, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` confirmed at startup, reasoning effort High as assigned) on HOME-MacOS (Apple M4 Pro), branch `feature/p07-developer-experience` from `012c267b` (tree `e9d0a012…`; switched to in place, no worktree or
checkout created). Three code commits (`9f0ef0a6`, `2e67c0d0`, `ef99cf92`; tree `0e5ae13c3eab3ebe1b7b4b45e40631a6c509cab8`) and one documents commit. Agent-run; no sub-agent; nothing installed, authenticated, configured or acquired; no live Edge request, model or engine
action, no security-setting change, no native journey or GUI campaign. Not self-accepted; overall accepted progress stays 70% and P07's accepted checkpoint progress 16.7%.

**A. Recorded from planning.** P07-A was independently ACCEPTED WITH QUALIFICATIONS (overall 70%; P07 16.7%). P07-C ran before P07-B because it completes the correspondence and collection work P07-A deferred; P07-B, P07-D to F, P08 and P09 are pending and no release promotion is authorized.

**B. Native macOS confirmation of P07-A (C1), on `012c267`.** `regression --component gate` `2026-12-18_183407_regression_67cc` PASS (717 passed, 116 skipped each within its Darwin rule, 0 failed; Windows: 832 passed, 1 skipped, the same 833). The original
`focused-args.txt` is ignored HOME-PC evidence and is not on this machine, so the selection was reconstructed with the canonical planner from the authoritative identities (base `a905c4a`, candidate `5a22ba4`, the candidate's own diff): **42 selectors, 2 static checks, 64
obligations, 3 gaps, 1 withheld**, the same counts Windows reported; the selector list itself could not be compared byte for byte (the Windows list is not here), and the six named Darwin-only modules are in it. Planned against `012c267` (HEAD, which adds the documents commit) the same request
is 44 selectors and 4 static checks: the two extra selectors (`test_plan3_boundaries`, `test_speech_g1`) and `docnames`/`docs` come from that documents commit alone. The 42 as one `focused` request `2026-12-18_183914_focused_791f` **PASS**: 2,212 passed, 138 skipped each within its rule,
0 failed, 42 of 42 scope items executed, and the six Darwin-only modules ran in full (`test_macos_p5_first_run_choices` 87, `test_macos_p5_clear_downloaded_data` 22, `test_macos_p5_platform_exception` 22, `test_macos_p1b_gate` 39, `test_macos_p1b_closeout_gate` 41,
`test_macos_p1b_visual_remediation` 50 passed). Mac collects 2,350 for these selectors where Windows collected 2,347; the same 3 appear in the whole suite (Mac 16,717, Windows 16,714 at the P06 closeout) and predate P07; their node ids were not established without the Windows list.
**The relocated routine guard works on macOS at run time**, beyond the static loader test: started as programs under the routine marker, the macOS `control_target`, the three Windows adapters, six qualification runners, `scaling/qualify` and `recipe`, `release.py`, `generate_voice_samples.py` and three manual
harnesses refuse with the routine status through the new `tests/support/routine_context.py`, and the two macOS adapters that read their configuration at import (`app_launcher`, `setup_launcher`) refuse the same way once given one (19 of the 35 entrypoints the policy marks `refused`). The rest are not loader
failures: the contract (`test_every_refused_entrypoint_guards_itself_before_it_does_anything`) exempts obsolete tools and developer tools that do not guard in `__main__` (a few ran their read-only body: a process listing, a corpus check; nothing was written), `macos_gui_driver.py` reads more configuration at import than a
dummy supplies, and `calibrate.py` and `bench_run.py` are Windows job-object programs that fail at their own `ctypes.WinDLL` import before any guard. A first sweep that started them with no arguments is what showed this; no entrypoint was run past its guard.

**C. The 37 historical census ids (C2).** Established independently, not from P07-A's report: the 80 distinct ids of the `failing` lists of `macos.features.*` were resolved against the 16,723 node ids the gate collects on macOS at `012c267`; exactly **37** resolve to nothing (10 in
`test_tts_voice_states_layout`, 17 in `test_omnivoice_layout`, 3 in `test_omnivoice_setup`, 6 in `test_long_paths`, 1 in `test_cleanup_engine_lease`), as P07-A counted. Each was traced in Git to the commit that ended it and to what, if anything, asserts the same thing now. The census, its lists and
its verdicts are not edited; `coverage.json` gains `macos.census_reconciliation` (a pure addition: 497 lines added, 0 removed, features, ids and `release_required` untouched).

| Disposition | Count | What it is | Ended by |
|---|---|---|---|
| retired product | 10 | the Qwen3 hardware disclosure and its compact/full layouts, the `qwen3-*` and `chatterbox-*` voice states | P01-C `3c3afc43`, P01-D `5d2717a9`; the same invariants are asserted for every current voice state (`test_every_voice_state_at_the_minimum_keeps_the_split_layout_the_floors_and_every_action`, the tallest-section resize test, the OmniVoice installed-or-missing test) |
| retired installer or migration | 15 | nested `.venv/engines/omnivoice` and the `.venv-omnivoice` sibling: building, migrating, retiring, set-aside, the pip-era "another spelling of the base python" | v0.8.2 Phase 5B `9cd16e81` (pip to uv), P02-A `932bb284` (cross-version migration retired); earlier engines are asserted untouched and byte-identical instead |
| renamed | 5 | the uv fresh install, the repair that rebuilds ("builds it again", "builds a fresh one"), the engine-named conversion label | `9cd16e81`, `74eacb00` (P02-C), `3c3afc43`; same assertion under the new name |
| parameters changed | 6 | long-path rows 84, 87, 88, 119, 120, 123 | P03-C `36e543f8` rewrote them, P03-D `f7b7efff` measured, P05-A `fa9d59e4` corrected; the same function asserts the same boundary at 80, 82, 83, 106, 107 (the four-row offer band became three, so 119 and 120 share a row) |
| **unresolved** | **1** | `test_the_byte_budget_stops_a_download_larger_than_was_confirmed` | `9cd16e81`. The consent's byte budget still bounds what the app's own opener fetches (model files, the approved spaCy wheel; three counterparts in `test_release_installer.py`), but uv fetches the engine's locked packages itself (`acquire.py`: "the opener serves the model files only"), so nothing and no test bounds those downloads by the consent. Whether the requirement stands for engine packages (the hash-pinned lock as the bound) is a product decision, not made here |

A guard (`test_every_census_id_that_no_longer_resolves_is_reconciled_once_and_its_counterpart_exists`) holds that each of the 37 is reconciled exactly once, every named counterpart exists, an entry whose function reappears is stale, and the unresolved entry stays visible.

**D. The correspondence (C3).** The plan's section 10 names `src/act/x/y.py` and `tests/x/test_y*.py`; measured on the real tree, that holds for **18 of 166** production modules and cannot be the rule. What holds is the import. From every production module the whole reverse closure reaches 197 or more of the 330 test modules (median 317; none within the 40-module
budget), so it discriminates nothing and P07-A already ran only reviewed tests there. **One hop** discriminates: a module is imported by 11 test modules at the median (157 of 166 within the budget; nine hubs over it: `app/launcher`, `core/jobs`, `core/output_paths`, `core/importing/importing`, `core/book_workspace`, `core/cancellation`, `core/config`, `media/ffmpeg/utils`, `runtime/process/subprocess_utils`), and 161 of 166 have a
reviewed feature test among their importers. Before P07-C a change to `core/paths.py` ran two modules and never `tests/core/test_paths_authority.py` (no feature names it; 33 of the 330 test modules are named by no feature, component, route or guard). The router now takes, for `src/act`:

1. the reviewed feature tests that name it (unchanged), plus the test modules that import it themselves, within the budget (a hub runs its reviewed tests only);
2. an obligation `component:<id>` for each tool it serves, always (what reaches it through other modules is owed, never dropped);
3. a gap when no reviewed feature names it, even if tests import it (`unmapped`; `over-budget` when too many import it and none is reviewed), and when a tool has no component of its own;
4. a heavyweight test reached only because it imports a changed module is the qualification obligation the classifier already names, not a gap; a test that itself changed and cannot run here is still a gap.

A deleted test is identified by the **test functions it defined** (read from Git objects, HEAD then the merge base; `git_changes.old_source_reader`): the current modules that define them, wherever they are and whatever they are called, run; a same-named module that carries none of them is not its successor; a name more than three modules define is no evidence;
how many functions have no successor is stated. Where Git's text cannot be read only the name is left and the plan says it was not compared. Moved sources keep their responsibility through the old side (Git's rename) and stay visible as `unmapped` until `coverage.json` names the new path. Static checks, obligations,
executable tests and gaps stay four separate lists. **Proof on the real tree** (new guards): every production module has reviewed tests that exist and one of them imports it, except five programs or modules reached through others (`local_worker`, `macho`, `close_terminal`, `process/entry`, `process/launch_gate`: listed, with why, and exact); and every test module is
selectable by some change. Four of those five have importer tests the reviewed mapping does not name (recommended for P07-D, not changed: coverage authority).

**E. Actual changed-mode execution.** A comment-only edit to `src/act/media/ffmpeg/macho.py` (no behaviour; saved bytes restored in a `finally`, checked identical) through the canonical `verify.py --mode changed`: plan COMPLETE (9 selectors, 1 static check, 3 obligations, 0 gaps: `platform:windows`, `component:setup`, `journey:inventory.live-surfaces`); the run `2026-12-18_192131_changed_d6af`
**PASS for the changed selection only** (434 passed, 1 skipped, 17 of 17 scope items executed, "NOT full acceptance"), with the three obligations reported NOT RUN, never discharged. A first run on `2e67c0d` selected `test_execution_plan.py` too, because the guard's table spelled production paths as `.py` strings, which the router reads as imports; fixed in `ef99cf92`.

**F. Collection and verification (C4), on the committed candidate `ef99cf92`.** Collection 16,723 (`012c267`, baseline `2026-12-18_185113_full_4f18`) to **16,734** (`…192033_full_1ed4`, partition PASS, 330 of 330 modules, unique ids): 12 added (7 routing and identity tests, 3 real-tree guards, the renamed one-hop test, the census guard), 1 removed (the two-hop test
renamed because its meaning changed; no feature, policy or document names it). All 3,679 reviewed feature test ids are still collected; `inventory.py check` 0 problems, 270 features, 267 required. Runs: `regression --component gate` `2026-12-18_191541_regression_6811` PASS (727 passed, 116 skipped within rule, 118 of 118 scope items); `quick` `…192039_quick_cb82` PASS (doc-links 81 relative links,
0 broken, committed and working tree alike on this machine; P07-A's 43 broken links were the Windows machine's different local deletions); `focused` over the four changed and guard modules `…192048_focused_2329` PASS (309 passed, 0 skipped). No full native gate was run. `test_real_clone_proof` and its P08 disposition are unchanged. **Negative controls** (each mutated, shown to fail, restored byte-identical by SHA-256, with a
no-change control): identity by file name only, a generic function name counting, production routed through the closure again, the budget not stopping a hub, a derived heavyweight test becoming a gap, an exception removed from or a stale one added to the exact table, a reconciliation entry without a note, a counterpart that does not exist, an entry removed.

**G. Reverse-import routing, assessed against the proven correspondence (nothing retired).** *Dependencies:* `selection.ReverseIndex` (the whole closure per test, now also one hop; `consumers`, `importers`, `consumers_of_missing`, the ambiguous, unparsed and uncertain-helper gap detectors), `effects.Classifier` and `unclassified_boundaries` (a test inherits the heavyweight declarations of what its closure reaches), `verify.plan_context` (built once per
plan). *Retained value:* production source none (0 of 166 within the budget; replaced by reviewed tests, one hop and components); but the closure still routes **58 of 68 gate files, 13 of 25 test-support helpers and 9 of 18 developer tools** within the budget (29 gate files have no one-hop importer, only transitive ones), finds the consumers of a deleted module, and holds the gap detectors for unparsed, linked, ambiguous and dynamic imports
(26 files import a computed name; the others report 0 today). *Replacement readiness:* ready for `src/act`, already so in routing; **not ready** for gate, test-support and developer-tool Python, for deleted-module consumers or the gap detectors, and `Closures` itself must stay while the effect classifier uses it. The plan's conditional retirement (section 10) is therefore *narrowing*, not removal, and is not done: it needs the owner's decision.

**H. Retained and not decided.** D-90-1 mechanisms, native journeys, adapters, qualification scenarios and runners, the `qualification`, `full` and `regression` modes and `coverage.json` as the ledger stay (plan 16.61 E unchanged; items 5 and 6 are now assessed above, not retired). Owner or planning decisions that remain: the one unresolved requirement (C), narrowing the closure (G), D-90-6, P08's clone-proof and Converter comparison, and the
E-list. Limitations: the 3-test Mac/Windows collection difference is not traced to node ids; the focused list was reconstructed, not compared with Windows'; the macOS GUI and visual native evidence is unchanged and not re-run.

### 16.64 Next action — STOP for independent review of P07-C

STOP for planning's independent review of P07-C (not self-accepted). Overall accepted progress stays 70%; P07 accepted checkpoint progress stays 16.7% until reviewed. Recommended next: P07-B (Ruff), independent of everything here; the documents consolidation (P07-D) should take the reviewed-mapping additions and the plan's section 10 correction. Nothing is merged, tagged or released; P07-B and P08 are not authorized.

### 16.65 P07-B outcome — conservative Ruff tooling and the consolidated P07-C correction (DONE 2026-12-18, HOME-PC, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` confirmed at startup, reasoning effort High as assigned) on HOME-PC (Windows 11 10.0.26300; the computer's name is `ELIJAHMATTHEW`), branch `feature/p07-developer-experience` from `a2eca587` (tree `acd2a95b…`). The canonical checkout was four commits behind its remote and was fast-forwarded in place (no overlap with the owner's local changes); no other checkout or worktree was
created. Four code commits (`5812192`, `4589693`, `9227f3d`, `1628760`; tree `3a3606d3009547cacf543f0129633af444345f91`) and one documents commit. Agent-run; no sub-agent, no alternative model; no live Edge request, no model or engine acquisition, no security-setting change, no GUI campaign and no full native gate. Capabilities available and used: the Context7 connector (one resolve and three documentation queries, for Ruff's
configuration, rule selection and versioning), the `superpowers:verification-before-completion` skill, and the shell and file tools; read-only HTTPS GETs of PyPI's JSON and Ruff's upstream CHANGELOG chose the version. Not self-accepted; overall accepted progress stays 70% and P07's accepted checkpoint progress 16.7%.

**A. Recorded from planning.** P07-A was independently ACCEPTED WITH QUALIFICATIONS (overall 70%; P07 16.7%), its owed native macOS confirmation was done by P07-C (16.63 B), and planning's review of P07-C found two defects in its deleted and renamed test reconciliation, **C-R1** and **C-R2**, while keeping the rest of P07-C (the one-hop correspondence, the 37-id census reconciliation, the macOS confirmation, the collection
protections). P07-B was authorized with that correction folded in. P07-D to F, P08 and P09 are not authorized.

**B. The correction (C-R1, C-R2).** *C-R1, partial relocation.* P07-C identified a deleted test module by the test functions it defined and ran every current module that defined any of them; a module that carried only some of them was treated as the successor and the plan was COMPLETE with no gap, although the others had no successor. *C-R2, rename responsibility.* A rename was allowed to clear the old path's `unmapped` gap whatever the new path
was, so a move that changed what the file is (a test that became production code, a gate helper that became a test) discharged a behavioural obligation by a destination-only static check. Changed in `selection.py` (and its description in `GATE.md`), with no change to `execution_plan.py`, `git_changes.py`, `verify.py`, the journeys, adapters, scenarios or `coverage.json`:
1. **Function by function.** Each function the deleted module defined is resolved by itself, and the plan says which of three it is: *verified* (a surviving function whose body is similar: a token-level Dice coefficient of at least 0.7 over the function's syntax tree, 0.5 when Git's own rename detection paired the module, which is the one credible corroboration when the old text is unreadable), *retired* (the two retirement dispositions recorded in `coverage.json` `macos.census_reconciliation`: `retired-product` and `retired-installer-or-migration`) or
*unresolved*. A file name or a function name only finds candidates and is never evidence of equivalence; a generic name (more than three modules define it) counts only in a module that already verified a non-generic function of the same file. A reviewed feature mapping that still names a deleted module keeps its surviving tests running, and the gap `deleted-test` is
raised, when something is unresolved and no reviewed feature test of the module survives, and says how many functions have no successor. Surviving tests keep being selected whatever is unresolved.
2. **A rename keeps what the file is.** `selection.classification(path)` (test, test-support, gate, developer tool, production, static) decides: a rename clears the old path's `unmapped` gap only when the classification is the same, and, for code, only through tests; a `deleted-test` gap is never cleared by the rename post-loop; the frozen `Entry` is replaced, not mutated.
3. **One-hop production routing, collection protections, the 37 reconciliation entries, the census data and verdicts, the unresolved OmniVoice requirement and `test_real_clone_proof` are untouched** (no entry edited; `coverage.json` has no diff).

*Calibration on real history (read-only).* The 321 test modules Git renamed in this repository's history hold 9,967 test functions: **9,930 verified, 27 with no successor, 10 below half a body**. A single 0.7 threshold left 37 edited-in-the-move tests unresolved, which is why a Git-paired module takes 0.5; a faithfully moved real module with two generic-named functions out of 15 is why the anchor rule exists. The canonical planner over the P04-D move range (`changed --base 3e1bc6d~1 --plan`)
is INCOMPLETE as it should be: 23 `deleted-test` gaps, 26 `unmapped`, 22 `over-budget`, 7 withheld, the rest of the 321 renamed modules resolved. *Proof:* `tests/verification/test_execution_plan.py` gained positive and negative cases for every rule above, run through the canonical planner (158 passed at the first run, more with the later additions), and the changed-mode run in F executed a plan built by it; **nine mutants** of the new rules were each killed, with a no-change control, and `selection.py` was restored byte-identical by SHA-256.

**C. Windows confirmation of P07-C's correspondence work.** The one-hop routing, the 37-id guard and the real-tree guards ran on Windows (`test_execution_plan`, the repository contracts, `regression --component gate`) and pass. One defect appeared only on Windows and is fixed: P07-C's `test_the_old_text_of_a_deleted_module_is_read_from_git_objects_only` used the shared `write()` helper, which writes CRLF on Windows, and compared the result to an LF string; it now writes the exact bytes. No application defect was found.

**D. Ruff.** **`ruff==0.17.8`** (released 2026-12-17; the latest stable at selection, chosen against Ruff's own policy that a minor is breaking and a patch is a bug fix, so the pin is exact). Source: PyPI through the existing uv-managed dev workflow; wheels in the lock for `win_amd64` and `macosx_11_0_arm64` plus the sdist, each with its hash. Installed only into the existing owned dev environment `env/.venv` (`env/.venv/Scripts/ruff.exe`, 27,386,672 bytes, SHA-256
`0391f88796936e274b9bd441e96ee71339d7cf55f7528c310d432ea3a6d1d59e`); no global Ruff. It is in the `dev` dependency group of `env/pyproject.toml` beside `pytest`, not a production dependency.
- **One configuration authority:** the `[tool.ruff]` and `[tool.ruff.lint]` tables of `env/pyproject.toml`; no second config file and no `.gitignore` change. `target-version = "py312"`, `force-exclude = true`, `extend-exclude = ["./env", "./dist", "./files/run-temp", "./scripts"]` (anchored: a first version with a bare `env` matched `src/act/runtime/env` at any depth and silently skipped eleven production modules; found by counting the linted files, fixed, and guarded by a test), `cache-dir = "env/cache/ruff"`.
- **Rules (by code, because Ruff 0.17.7 renamed 196 rule names):** `E9`, `E711`, `E712`, `E713`, `E714`, `E721`, `E722`, `F402`, `F403`, `F404`, `F406`, `F407`, `F50`, `F52`, `F60`, `F63`, `F7`, `F82`, `PLE`, `B`; ignored inside `B`: `B007 B008 B009 B010 B017 B023 B039 B904 B905`. Syntax errors, undefined names, misused comparisons and formatting strings, real Pylint errors and the Bugbear set that finds real defects; nothing that is style.
- **Command** (repository root; macOS `env/.venv/bin/ruff`): `env\.venv\Scripts\ruff.exe check --config env/pyproject.toml src tests files/dev-tools files/dev-work/verification-gate`. `--config` is required (nothing above those folders configures Ruff, and it keeps a user-level file from applying). It lints **638 of 638** tracked Python files (a guard compares the targets with `git ls-files`) and exits 0, "All checks passed!". `ruff --version` is 0.17.8.
- **The first gate found sixteen defects, all cleared with no behaviour change** (`4589693`): ten F821 on a missing import or an unquoted annotation (`SetupLog` in `base_env.py`, `TimingSample` in `tts/panel.py`, and three test modules: `Path`, `queue` and a quoted `VenvReplacement` annotation), three F821 on a name bound by `except ... as exc` that a callback uses after the handler (the callback runs synchronously inside `finish()`, so they are annotated `# noqa: F821 - ...`, not changed), one `B018` and one `F402` in tests (annotated with the reason), and one zero-width space in a docstring (`PLE2515`); a malformed `# noqa:` comment Ruff warned about was corrected as well. Existing meaningful `noqa` are untouched.
- **Backlog, reported and not hidden** (the same command with Ruff's default set, `E4 E7 E9 F`, and with Bugbear's ignored codes, no cache, on the committed tree): default set **2,299** (F811 1,649, all test-fixture parameters shadowing a fixture; E402 435; F401 159; E741 25; F841 22; F541 3; E702 3; E401 2; E731 1); the ignored Bugbear codes **239** (B905 118, B023 65, B017 30, B007 11, B008 4, B009 4, B904 4, B010 2, B039 1). None is fixed here (no mass reformat, no indiscriminate auto-fix); a later phase ratchets one code at a time (I).
- **Detects representative defects** (checked on probe files in the ignored evidence folder; the tracked files unchanged by SHA-256): B006, F821, E722, E711, F601, F631, F507, B018, B012 and a syntax error. Guards (`tests/runtime/test_uv_provisioning.py` section H) hold the pin, the single authority, the selection, the anchored excludes, that every tracked Python file is linted and that the command is documented; seven mutants were killed with a control.

**E. Dependencies, lock and profiles.** `env/pyproject.toml` dev group `["pytest==9.1.1", "ruff==0.17.8"]`; `env/uv.lock` +15/−1, **only ruff added** (both wheels, the sdist, their hashes); every other package version and artifact identity is unchanged (compared to a copy taken before). CPython 3.12.15 and uv 0.13.10 are preserved; nothing was upgraded, repaired or reinstalled except the one dev dependency. The production side is proved separate: the qualified base sets in `test_dependency_locks.py` are unchanged and a new guard
(parametrized for both platforms) holds that the user profile installs no developer tool and the dev group adds exactly `pytest` and `ruff`; a real uv dry run showed `--no-dev` would remove exactly pytest, iniconfig, packaging, pluggy, pygments and ruff, and `--group dev` "Would make no changes". Packaging, setup and bootstrap code are unchanged. The sync asked the app's own download consent, which the assignment's B2 authorized and was answered through its own function; the profile record's `chosen_at` stamp that each sync rewrites was restored byte-identical.

**F. Verification (Windows, HOME-PC).** Broad runs on `9227f3d` and the final contract runs on `1628760` (the only later change is the anchored exclude and its guard).
- `quick`: `2026-12-18_210426_quick_fada` (`9227f3d`) and `…220053_quick_f31c` (`1628760`): every check PASS (`deps`: 3 uv projects exactly pinned, every `uv.lock` matches; `config`; `import-smoke`; `coverage-inventory` 270 features) except **`doc-links`, which fails only on the owner's local deletions** (committed tree: 81 relative links, 0 broken; working tree: 43 broken, every one to `ACT-v0.8.2-Application-Closeout.md` or `ACT-v0.8.2-Phase9A-Review.md`); nothing was restored or weakened.
- `changed --base a2eca58`: plan COMPLETE (137 selectors, 1,178 scope items, 2 static checks, 1 withheld heavyweight test, 18 obligations NOT RUN, 0 gaps); executed `2026-12-18_210515_changed_2de0` on `9227f3d`: **7,165 passed, 358 skipped (within policy), 0 failed**, 1,178 of 1,178 scope items; `deps` PASS; `doc-links` FAIL (the owner's deletions), so the run's verdict is FAIL for that reason alone. The obligations include `qualification:env/pyproject.toml` and `qualification:env/uv.lock` ("setup and repair qualification owed, both platforms"), `platform:macos`, `component:tts` and `component:setup`: disclosed, not run.
- `regression --component gate` `…214157_regression_9221` (`9227f3d`): **852 passed, 1 skipped, 118 of 118**, PASS.
- Collection: `full --collect-only` `…215157_full_ff1f` (`9227f3d`) 16,748 and `…220525_full_2eec` (`1628760`) **16,749 tests, 330 of 330 modules** (the Windows baseline at `a2eca58` is 16,731 by derivation: macOS's 16,734 less the 3 that Windows collected fewer at P06's closeout); (+17 at `9227f3d`: 20 test functions added, 4 renamed away, one extra parametrized node; +1 at `1628760`). `inventory.py check`: 0 problems, 270 features, 267 required, 3,679 reviewed test names, none naming a removed function.
- Focused contracts (repository tests, `test_macos_foundation`, env tooling, lock tests, `test_uv_provisioning`, plus `test_execution_plan` last): `…215533_focused_3e90` 558 passed, 5 skipped; final `…220108_focused_5aed` on `1628760` **717 passed, 5 skipped, 0 failed**.
- Preservation: files changed since `a2eca58` are only those named above; `coverage.json`, `verification.json`, `verify.py`, `execution_plan.py`, `git_changes.py`, the journeys, adapters, qualification, engines, `files/dev-tools`, `env/projects` and the OmniVoice reference test are byte-identical; `test_real_clone_proof` is referenced 7 times before and after; the owner's deleted plans, `scripts/`, `files/plans/archived-plans/`, `ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/` and `.gitignore` are as found.

**G. Native macOS confirmation still owed (bounded; no GUI campaign).** On the Mac: install the dev profile (`python src/act/runtime/bootstrap/__main__.py --profile dev`, which installs the `macosx_11_0_arm64` wheel from the lock); `env/.venv/bin/ruff --version` is 0.17.8 and the documented command exits 0 over the same 638 files; `quick` (`deps`, `uv lock --check`); `regression --component gate`; and `focused` over `test_execution_plan`, `test_uv_provisioning`, `test_dependency_locks`, `test_macos_foundation`, the repository contracts, the bootstrap and TTS tests of the three production modules whose findings were cleared, and the six test modules edited. The manifest's "setup and repair qualification" obligations are disclosed and not run; the user-profile package set is proved unchanged by the guards, which is what they would re-check.

**H. Retained, decided by no one here.** Every D-90-1 mechanism (journeys, adapters, `acceptance_runner.py`, qualification scenarios and runners, the `qualification`, `full` and `regression` modes, `coverage.json` as the ledger), the reverse-import index (16.63 G: narrowing, not removal, owner's decision) and the gate's self-test campaigns are untouched. **Still unresolved and not touched:** `test_the_byte_budget_stops_a_download_larger_than_was_confirmed`, the OmniVoice download-consent requirement (uv fetches the engine's locked packages itself, so nothing bounds them by the consent), a product decision for P08. OmniVoice acquisition, `test_real_clone_proof`
and `files/dev-tools/omnivoice_p1.py` are as they were. Limitations: the broad runs are on `9227f3d` and the final delta (the anchored exclude and its guard) is covered by the 717-test focused run, the quick check and the collection, not by a second broad run; the Windows collection baseline is derived; the real-history calibration is read-only and on this repository's own history; the cached Ruff folder and the session's scratch were removed after confirming they held only this assignment's files.

**I. Recommended P07-D scope.** Documentation consolidation as 16.61 F and 16.63 H describe: Briefing, Handoff, Feature Map as navigation, Decisions active-only and Changelog user-visible; the reviewed-mapping additions (the four modules from 16.63 D whose importer tests the mapping does not name) and the plan's section 10 correction taken as the P07-C and P07-B notes already state them; a first Ruff ratchet that is deliberately small (F811 for test-fixture parameters needs a per-file policy, then F401, E741, F841, then the Bugbear codes one at a
time, each with its own review) only if planning wants it in P07-D rather than a later phase; and the owner decisions above gathered in one list.

### 16.66 Next action — STOP for independent review of P07-B

STOP for planning's independent review of P07-B (not self-accepted). Overall accepted progress stays 70%; P07 accepted checkpoint progress stays 16.7% until reviewed. The native macOS confirmation in 16.65 G is owed and bounded. Recommended next, if accepted: the macOS confirmation, then P07-D (16.65 I). Nothing is merged, tagged or released; P07-D to F, P08 and P09 are not authorized.

### 16.67 P07-D outcome — canonical documentation consolidation and the consolidated native macOS confirmation (DONE 2026-12-18, HOME-MacOS, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` confirmed at startup; the assignment named reasoning effort High and the session's own `/model` line reported `xhigh`, which is recorded here as found) on HOME-MacOS (Apple M4 Pro, macOS 27.0.1), branch `feature/p07-developer-experience`
from `93caf1d2` (tree `285c2dd9…`). The canonical checkout's branch was at `a2eca587`, four commits behind its remote, and was fast-forwarded in place (no overlap with the owner's local changes); no other checkout or worktree was created. Two commits: the code, mapping and archive
commit `4d822fcb` (tree `d75dc6f5…`) and one documents commit. Agent-run; no sub-agent, no alternative model, no escalation. Capabilities available: the shell and file tools, the `superpowers` skills (`verification-before-completion` was used), connectors for GitHub, Vercel, Figma,
Chrome, Playwright, Claude Docs and others (none relevant to a local documents consolidation; none used), and four MCP servers that failed to connect. No live Edge request, no model or engine action, no security-setting change, no GUI campaign, no full native gate, nothing
authenticated or configured. One development dependency was installed under the assignment's own authorization. Not self-accepted; overall accepted progress stays 70% and P07's accepted checkpoint progress 50%.

**A. Recorded from planning.** P07-A, P07-B and P07-C are independently ACCEPTED WITH QUALIFICATIONS (overall 70%, P07 50%). P07-B's bounded native macOS confirmation (16.65 G) is consolidated here. P07-D is authorized; P07-E, P07-F, P08 and P09 are not, and no release promotion is.

**B. Native macOS confirmation of P07-B (16.65 G).** (1) *Install.* The app's own dev-profile command, run offline as a dry run first, would change exactly one package, `ruff==0.17.8`. It was then run through the app's own `bootstrap --profile dev` code path with the download question answered in the process (the assignment's
authorization; no window): 9.1 MiB downloaded, "Installed 1 package", every installed file matched its RECORD, every required package imported. `env/.venv/bin/ruff` is a Mach-O arm64 executable, 22,279,440 bytes, SHA-256 `9c6dfc86…8ff35`. The profile record's `chosen_at` stamp, which the command rewrites, was restored byte-identical. A before-and-after
listing of `files/runtime-data` and `env` (154,152 files): 25 added (Ruff's files and uv cache entries), 5 changed (the app's three environment receipts, the profile record, the setup log), none removed. (2) `ruff --version` is **0.17.8**. (3) The documented command exits **0**, "All checks passed!", over **638 of 638** tracked Python files
(`--show-files` against `git ls-files`: none missed, no extras on this machine). (4) *Production profile unchanged:* the installed set differs from the baseline by `ruff==0.17.8` alone (33 to 34 distributions); `env/pyproject.toml` and `env/uv.lock` are byte-identical; a user-profile dry run would remove exactly pytest, iniconfig, packaging, pluggy,
pygments and ruff; the dev profile reports "Would make no changes". CPython 3.12.15 and uv 0.13.10 are preserved. (5) `quick` `2026-12-18_224225_quick_2b53` PASS (`deps`: 3 uv projects exactly pinned, every `uv.lock` matches by `uv lock --check --offline`). (6) `regression --component gate` `…224246_regression_7ea5` PASS: 853 tests, **737 passed, 116 skipped each within
its Darwin rule, 0 failed**, 118 of 118 scope items. (7) `focused` `…224943_focused_f992` PASS: 87 test modules, 5,369 tests, **5,213 passed, 156 skipped within rule, 0 failed**: `test_execution_plan`, `test_uv_provisioning`, `test_dependency_locks`, `test_macos_foundation`, `tests/repository`, the bootstrap, TTS and FFmpeg-portable tests the planner routes for the four edited
application files, and the six edited test modules. The six Ruff guards of `test_uv_provisioning` section H ran (not skipped) against the native binary and passed. `test_macos_p2_kokoro_real.py`, which the planner also routes, is a real-engine test the gate withholds and is listed as its qualification obligation: not run. (8) The manifest's setup and repair qualification
(`qualification:env/pyproject.toml`, `qualification:env/uv.lock`) is **not executed** and stays disclosed (Decisions Q8); what it would re-check, the user-profile package set, is item (4).

**C. Inventory (D1).** The five documents held 2.18 MB: Handoff 986,398 bytes (8,745 lines; 107 per-checkpoint blocks and four more sections of per-phase "open issues", "pending decisions", "evidence" and "checkpoints"), Decisions 964,706 (an index of 68 KB over 201 dated entries, 119 of its index lines under "Documents, Git and process", mostly the acceptance chain), Changelog 131,259
(its v0.9.0 section 549 lines of operational reports), Briefing 71,964 (status chronologies in §1 and §11, a retired-verification history in §8), Feature Map 25,092 (204 lines of checkpoint notes). Findings: *duplicated current state*, the same checkpoint told in the Handoff, Decisions, Changelog, Feature Map and the plan; *stale navigation*, **180 of the Handoff's 361
repository paths and 107 of Decisions' 266 no longer exist** (`scripts/…`, `files/tests/…`, engine projects, vanished evidence folders), against 10 of 103 in the Briefing; *stale architecture*, the Decisions index still listed Qwen3 and Chatterbox environments, the `scripts/` import root, the root `.venv` and the pip era as governing; *superseded instructions*, among them the Changelog's `IMPLEMENTATION_PLAN.md`
convention and the local `.claude/CLAUDE.md` (it names `scripts/`, wrong-case document names, a `qwen_worker.py` that does not exist and the v0.5.0 commit rule; owner-local, not edited); *misleading statements*: **D-90-6 listed as pending** (16.61 E row 7, 16.63 H, the Handoff, plan §15) although the owner approved and P04-F5 (`5987c8ec`) implemented it and the test is gone; the P07-B Changelog's "no
application file changed"; the Ruff guard's name; "awaiting review" on accepted checkpoints. Important qualifications scattered across 2 MB: now Decisions §3.

**D. Consolidation (D2).** Superseded text is kept word for word under `files/documentation-history/` (DOC-1; two tests read the Decisions record as `Decisions.md` plus `decisions/*.md`, and both still pass): the old Decisions, Handoff, Briefing and Feature Map are the **same Git blobs** as at `93caf1d2`, the Decisions copy registered through plumbing so its two CRLF lines are not
normalized, and the Changelog's v0.9.0 section is an exact byte range of the old file. No pre-existing historical resource was moved or deleted (P07-E). Live: **Handoff 11,145 bytes** (snapshot, the one open list, what was last proved, environment and owner-local state, where the history is); **Decisions 34,515** (who decides; controlling decisions A to F; Q1 to Q15 open
qualifications and owner decisions; the older text that no longer applies and the rule that wins; where the history is; the P07-D entry); **Briefing 56,564** (status and §11 now current and short, §8's retired history gone, responsibilities of the five documents in §9, retired-engine and migration limits removed from §12); **Feature Map 8,519** (tool, source, map, component and
counts, the source-to-test rule, the detailed maps); **Changelog 97,019** (the v0.9.0 section an 8 KB summary with its release status, released sections untouched, the retained head's index and stale convention corrected; CRLF lines preserved exactly). Each file's responsibility is `Briefing.md` §9.

**E. Correspondence, the reviewed mapping and the corrections (D3).** The plan's section 10 row now states the accepted one-hop rule (the name convention holds for 18 of 166 modules). Of the four production modules whose importer tests no feature named: **`media/ffmpeg/macho` is genuinely tested** by two functions of `test_macos_foundation.py`, so `ACT.SETUP.FFMPEG.HEALTH` now *selects* that module (one line in `coverage.json`; routing, not
satisfaction: no `verification` entry added) and `macho` left the real-tree guard's exact exception table; **`local_worker`, `close_terminal` and `launch_gate`** are named only as a path string in a file inventory, a launcher-command check and an entrypoint table, which the router reads as an import edge but which tests nothing, so nothing is mapped and the table says why. A before-and-after route of a change to
`macho.py` shows the same six test modules selected and no gap either way: the router already ran that test as an importer, the mapping makes it a reviewed test (5 to 6), so **no routing defect and no lost responsibility was found and no routing rule changed**. 270 features, 267 required, the 37 reconciliation entries, every reviewed test id and one-hop routing, effect-classification dependencies and collection protections
are unchanged; an AST comparison of the test tree finds 10,186 test functions at both ends, one renamed. The reviewed-feature fallback qualification of P07-C (Decisions Q12) is carried and the documents no longer present a reviewed test as proof that every old assertion survives. **Corrections:** the P07-B Changelog's statement is corrected in the live Changelog (four application files changed by lint annotations,
comments and documentation: an import added in `bootstrap/base_env.py`, one name added to an import in `tts/panel.py`, an inline `noqa` in `tts/panel.py` and `tts/worker.py`, one zero-width character removed from a docstring in `ffmpeg/portable.py`; no intentional behaviour change); the Ruff inclusion guard `…_and_nothing_untracked` is renamed `…_and_nothing_outside_the_four_folders` with its docstring and GATE.md saying what it holds
(every tracked Python file is linted, nothing outside the four target folders is, an untracked file inside them is linted too), no assertion changed and the Ruff configuration untouched; D-90-6 is shown decided and done (Decisions Q11, plan §15). 16.61 E row 7 and 16.63 H are left as recorded and corrected here.

**F. The one list (D4).** Handoff §3 carries it (P07-B and P07-C qualifications, the confirmation, the manifest qualification, the D-90-1 candidates, the remaining reverse-import dependencies, D-90-6 as decided, the restricted Kokoro disposition, the OmniVoice download-consent requirement and clone proof and previews, P08's native and performance work, P09's obligations); Decisions §3 holds the scope of each. Nothing was authorized, retired or released.

**G. Verification (D4).** On the code commit `4d822fcb`: collection `…230728_full_1496` **16,752 tests in 330 of 330 modules** (the 16,734 of P07-C plus P07-B's 18; unchanged by P07-D); `regression --component gate` `…231746_regression_37f8` PASS (853 tests, 737 passed, 116 skipped, 0 failed, 118 of 118); `focused` `…232343_focused_9dfb` PASS (14 modules and `tests/repository`, 1,738 tests, 1,640 passed, 98 skipped, 0 failed).
**A first regression attempt, `…230736_regression_8380`, FAILED three tests (`test_a_signalled_gate_stops_its_tree_…[SIGINT]`, `test_an_interrupted_run_stops_its_child_…`, `test_a_signal_arriving_while_the_tree_is_stopped_…[SIGINT]`): I had started it as a background job from a non-interactive shell, which makes the job inherit an ignored SIGINT, so a gate that is sent Ctrl-C never sees it. That is not a gate or application defect (the SIGTERM
variants and the same tests pass in the foreground, and on `93caf1d2`); the failed record is kept and nothing was weakened.** On the documents: `quick` `…233059_quick_4ce7` PASS (`docnames` 5 exact files, `docs`, `doc-links` every relative link of 7 documents resolves, `deps`, `config`, `import-smoke`, `coverage-inventory` 270 features); 654 tests that read the documents pass (`tests/repository`, `test_plan3_boundaries`, the two tests that read the Decisions record);
`inventory.py check` 0 problems, 270 features; a scan of repository paths in the live documents now finds **1 of 26 missing in the Handoff** (the deliberate `qwen_worker.py` note), 6 of 44 in Decisions (placeholders and the older-text table), 9 of 97 in the Briefing and 17 of 42 in the Changelog (retained released sections); every dated citation in Decisions names a real heading of the archive; every count the documents state (270 and 267, per-tool counts, the nine hubs, 166
production and 330 test modules, 18 name matches, budget 40, 638 files, the dev pins, 37 entries) was recomputed from the source. Document links: this Mac has no live link to its nine locally deleted files, so `doc-links` passes here as before and on the committed tree; HOME-PC's working tree, where the Phase 9A review and the Application Closeout are deleted, keeps its failing verdict (GATE.md's five links and Decisions' references remain, as real evidence references;
the Briefing's four were retired-verification history now in the archive); nothing was restored and no check changed. **Limitations:** no Windows run of P07-D (the code change is one rename, one table entry and one `selection` line); no full native gate; the manifest qualification; the archived copies' relative links are as written for `md-instructions/`.

**H. Preserved, and cleaned.** The fifteen protected references were recorded from the remote at the start and compared at the end; the accepted P07-A, P07-B and P07-C commits are in the branch's ancestry; the owner's nine local deletions, untracked `scripts/`, `files/plans/archived-plans/`, `ACT-v0.8.0-HOME-PC-Cleanup.md` and `files/run-temp/` are byte-identical to the start (before-and-after status compared); `settings.json`, the archives, `dist/`, the packaging allowlist and the clone-reference identities were not
touched; the other project's session on this Mac was left alone. Evidence: `files/dev-work/p07d/` (ignored): `evidence/` and `tools/`. Removed after confirming ownership and that nothing had a link out: three gate scratch folders (`0641`, `b850`, `c91a`, 1.5 GiB; their owner records name my own terminated runs, and they held only pytest's own in-folder `current` links), the Ruff cache `env/cache/ruff`, the pytest basetemps and my drafts. Kept: the gate's run records under `outputs/` and `files/dev-work/p07d/evidence` and `tools`. Found and left, not mine: two abandoned gate scratch folders from 2026-12-07 (`1d5c` and `35a4`, 5.5 GiB, from P03-D macOS runs) in the temporary folder's `act-gate`; they belong to P07-E and P07-F's cleanliness review.

**I. Recommended next.** Planning's review of P07-D, then **P07-E** (historical resources and evidence organized, with the five archive files of D in view) and **P07-F**; the open list is Handoff §3.

### 16.68 Next action — STOP for independent review of P07-D

STOP for planning's independent review of P07-D (not self-accepted). Overall accepted progress stays 70%; P07 accepted checkpoint progress stays 50% until reviewed. P07-E, P07-F, P08 and P09 are not begun and nothing is merged, tagged or released.

### 16.69 P07-E outcome — historical evidence and resource organization (DONE 2026-12-19, HOME-MacOS, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` confirmed at startup; the assignment named reasoning effort High and the session's `/model` line still reported `xhigh`, recorded as found) on HOME-MacOS (Apple M4 Pro, macOS 27.0.1), branch `feature/p07-developer-experience` from `7f6b9370` (tree `47aa74b2…`),
canonical checkout only, no extra checkout or worktree; agent-run, no sub-agent, no alternative model, no escalation. Capabilities installed and visible: the shell and file tools, the `superpowers` skills and the other plugin skill sets, connectors for GitHub, Vercel, Claude Docs, Chrome, Playwright and others, and four MCP servers that failed to connect; used: the shell and file tools
(the dedicated file-writing tool once, for the index, against the session's preference for the shell) and `superpowers:verification-before-completion`; nothing installed, authenticated or configured. No live Edge request, no model or engine action, no dependency installation, no security-setting change, no external agent-memory or auto-memory write, no full native gate, no GUI campaign.
Not self-accepted; overall accepted progress stays 70% and P07's accepted checkpoint progress 66.7%.

**A. Recorded from planning.** P07-D is independently ACCEPTED WITH QUALIFICATIONS and P07-B's bounded native macOS Ruff confirmation is complete (overall 70%; P07 66.7%, four of six: A to D). D-90-6 is independently confirmed as decided and completed (P04-F5, `5987c8ec`). P07-E is authorized; P07-F, P08 and P09 are not, and no release promotion is. The owner's local deletions, `files/plans/archived-plans/`,
`scripts/project-status.py` (D-90-4) and the owner-local `.claude/CLAUDE.md` stay as they are; D-90-3 to D-90-5 and D-2 to D-4 stay pending; the two abandoned `act-gate` scratch folders are inventory candidates only.

**B. Baseline and inventory (E0).** Start: HEAD `7f6b9370dd5b…`, tree `47aa74b22351…`, equal to `origin/feature/p07-developer-experience`; 30 remote references recorded (15 protected: `0.9.0`, `master`, `0.8.2`, tags `v0.8.1` and `v0.8.2`, `feature/p04-bc-candidate`, `feature/p05-shared-services`, `feature/p06-feature-refactoring`, `feature/p06b-mp3-refactoring`, `feature/p06c-m4b-maker-refactoring`, `feature/p06d-m4b-converter-refactoring`, `feature/p06e-m4b-metadata-refactoring`,
`feature/p06f-tts-refactoring`, `feature/p06-closeout-macos`, `feature/p06-closeout-windows`); owner-local state: nine deleted tracked files (four plans, five release-history files), untracked `scripts/`, `files/plans/archived-plans/` (three plan copies), `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md` and `files/run-temp/`; eight registered detached worktrees under `files/dev-work/worktrees`.

| Root | Tracked (committed) | On disk here | What it is |
|---|---|---|---|
| `files/documentation-history/` | 9 files, 3,106,651 bytes (no index) | 3.0 MiB | the nine DOC-1 archives of the five documents |
| `files/release-history/` | 9 files, 239,815 bytes | 60 KiB (4 tracked present, 5 absent, 1 untracked local record) | release acceptance records, the README release notes archive, v0.3.1 reports, v0.6.6 package proofs |
| `files/plans/` | 22 files, 2,122,177 bytes | 2.2 MiB (11 documents and 7 example files present, 4 absent) plus the untracked `archived-plans/` | the active v0.9.0 plan and ten historical plans |
| `files/dev-work/` | 92 files, 3,738,064 bytes: `verification-gate/` 77, `feature-map/` 9, `phase9-remote-review/` 6 | 134.07 GiB allocated in 132 top-level entries | the gate and maps (tracked); 129 ignored checkpoint folders, scratch and copies |
| `files/codex-summary-for-remote-access/` | 3 files, 51,624 bytes | 56 KiB | published review summaries |
| `files/releases/`, `dist/` | none (ignored) | 47.3 MiB (five v0.8.2 candidate folders, 15 files); 26.8 MiB (16 historical archives and the v0.8.2 folder) | candidate and release archives, protected |

*Dependencies on historical paths* (`tools/refscan.py` over the 750 tracked text files, and a search of tests, the gate and the ledgers): the gate's `docs` routing and `verification.json` name the three history roots (`files/plans/`, `files/release-history/`, `files/documentation-history/`); `test_verification_gate_contract.py` classifies `files/dev-work/phase9-remote-review/*.md` as history; `coverage.json` cites `ACT-v0.7.3-Owner-Acceptance.md`, `ACT-v0.7.2-Phase7A-…` and the
`phase9-remote-review` reports by path; `test_long_paths.py` reads the README release-notes archive; `GATE.md` links the Phase 9A review and the Application Closeout; two tests read `files/documentation-history/decisions/*.md`; the docstrings of six tests, a gate helper's comment and one coverage entry cite evidence folders under `files/dev-work/`. `Developer-Experience-Upgrade.md` is read by nothing: its only references are plain-text names in `Briefing.md`, `Decisions.md`, `Handoff.md`,
this plan, three plans and one codex summary, and synthetic names in `test_repository_contract.py`. *Logical against physical storage:* allocated blocks against apparent size differ by under 4% for the largest trees (`macos-p1a` 56,014 against 54,209 MiB; `macos-p1b` 32,793 against 31,246; `p9r48` 21,993 against 22,973, the reverse, whose cause was not investigated); a hard-link scan of 2,777,563 files in those three found 582 with more than one link, so hard links explain none of it;
APFS clone sharing, which could make the space freed smaller than the allocated sum, cannot be established by `du` or `stat` and is not claimed (16.39 said the same). The `ACT-permits-*` folders under `p9r48` and `macos-p5-closeout` are unreadable to this user and were not measured. No private listening pack, manuscript, recording or clone transcript was opened; only folder names and sizes were read.

**C. Organization (E1).** (1) **One index:** `files/documentation-history/README.md` (reuses `Decisions.md` §5's convention, adds no document to `md-instructions/`): reading rules; each of the nine archives with its source commit and path, whether it is a whole blob or an exact range, and its **cutoff**; every plan and release-history record with its type, status and what fixes it in place; the tracked review folders; the classes of local evidence; the known limits.
(2) **The cutoff of the `…P07-C` names:** the four P07-D archives hold the record through `93caf1d2` with P07-A, P07-B and P07-C included (P07-C was accepted before P07-B), the Changelog archive's `P07-B` being its newest entry; **no rename**, because P07-D's accepted commit messages, 16.67 and the live documents cite the names and a rename would orphan them. (3) **One move:** `files/plans/Developer-Experience-Upgrade.md` to
`files/documentation-history/plans/Developer-Experience-Upgrade.md` (`git mv`; Git blob `42d61980…` before and after; section 12 names it for P07's archive; its first line still says "Active implementation plan" and its 42 relative links assume `files/plans/`, which the index records instead of rewriting them). (4) **Not moved, each with its reason in the index (section 7):** everything read by path by a test, the gate, a ledger or `GATE.md`; the Phase 9A review and
the Application Closeout (linked, and absent from HOME-PC's tree, where a rename could make a pull report a conflict); the four plans and five release-history files the owner deleted locally; the v0.6.6 proofs and v0.3.1 reports; the three uv-feasibility files with their examples (a relative reference); the plans whose names already say what they are. `files/dev-work/phase9-remote-review/`, `files/codex-summary-for-remote-access/` and
`files/dev-work/feature-map/` stay (pinned; the last is current, not history). The three history roots the gate routes as documentation are the only places history lives.

**D. Classification and cleanup candidates (E2).** *Classes* (`tools/classify_devwork.py`, `evidence/devwork-classification.tsv`): **A** current verification inputs, the tracked gate and maps (2 top-level entries, 1.60 GiB with `outputs/`); **B** retained or release-relevant evidence: 190 of the gate's 265 run folders (at the start) are cited by a document or this plan (1.21 GiB; the id match is a heuristic), the five candidate folders, `dist/`, `scaling/reference.json`, the six OmniVoice reference
identities (`src/act/resources/voices/omnivoice/`, 6 files, unchanged); **C** useful historical evidence, 81 top-level entries (121.80 GiB allocated) cited by a document, this plan, a test or the ledger, including the P06 Windows FAIL and macOS PASS records, the P07-D background-launch FAIL (`…230736_regression_8380`) and its foreground PASS (`…231746_regression_37f8`), the accepted P04 to P07-D runs and the 37-entry census reconciliation; **D** apparently reproducible
generated material (below); **E** owner-local or protected, 2 top-level entries (10.59 GiB: the eight registered worktrees and `omnivoice-feasibility`, which holds the owner's listening pack and the OmniVoice model) plus `scripts/`, `files/run-temp/`, `archived-plans/`, the deletions, `files/Archives/`, `files/test-for-manual-listen-elmatthe/`, `files/test-files/` (6.6 GiB), `files/runtime-data/`, `files/bin/`, `files/temp/`, `dist/` and `files/releases/`; **F** unknown, 15 entries (0.08 GiB: `ac1`, `ac3`, `ac4`,
`act070-cleanup`, `act070-d14`, `act070-integration`, `act070-portability`, `act071-rem3`, `manual-fresh-install`, `p04bc-r4`, `p04bc-r5a`, `p9r42`, `r5a1`, `r5a4` and `local-model-worker-template.py`: no tracked reference to their paths). The gate's `outputs/` holds 265 run folders, **1.59 GiB, under the 2 GiB soft budget**; GATE.md's seven-day rule would leave only 35 uncited folders (0.14 GiB) eligible, and **nothing is proposed or removed**.

**Cleanup candidates, none authorized, nothing removed.** Ownership of all but K1: ignored folders of the canonical checkout, created by earlier assignments under the owner's one-checkout rule; the owner's explicit decision (D-90-3) is required. Sizes are allocated.

| # | Path | Size | Why a candidate | Dependencies | Regeneration | Risk |
|---|---|---|---|---|---|---|
| K1 | the system temporary folder's `act-gate/35a4` and `1d5c` | 4,924.9 and 714.5 MiB (170,329 and 42,216 files) | abandoned scratch of the 2026-12-07 focused runs `a595` and `ef18`; the owner records say both processes ended (`verify.py --audit-scratch`) | none cited; failed-run diagnostics are meant to be in repository evidence | not needed (scratch) | low; the gate's approved scratch exception covers identified ACT scratch; unreadable `ACT-permits-*` folders may need the owner |
| K2 | `files/dev-work/macos-p1a/`: the 11 `perfile-*/tmp`, `pytest-tmp`, `d3r/proof8`, `d3r/journey-out` | 40.42 + 5.14 + 5.78 + 1.04 = 52.38 GiB | pytest base directories and run output of the P1A per-file census (2026-11-15) | the sibling logs, xml and summaries stay; the plan's D-90-3 table names the folder | by re-running the census (hours); the summaries are the evidence | low to medium (D-90-3) |
| K3 | `files/dev-work/macos-p1b/`: the six `perfile-*/tmp` and the 15 `closeout/pt-*` | 28.04 + 3.75 = 31.79 GiB | the same, for P1B | `coverage.json` cites `perfile-p1b-final/summary-overlay.json` and `tools/macos_feature_map.py`: both stay | as K2 | low to medium |
| K4 | `files/dev-work/p9r48/c.tmp` | 18.28 GiB | pytest and `act-gate` bases of the Phase 9 re-verifications `r51` to `r53` (the interim test interpreter's temp) | `p9r48/c` (3.17 GiB, the candidate copy the Application Closeout names) stays | by re-running | low to medium |
| K5 | `files/dev-work/macos-p5-closeout/tests/*` | 5.39 GiB | comparison base directories (`base-docs` 3.2 GiB, `before35`, `after35`, …) | two tests' docstrings cite the folder and `p5h-r1`; those stay | by re-running | low to medium |
| K6 | development interpreters and caches: `macos-p1a/devvenv`, `omnivoice-feasibility/venv` and `wheels`, `uv-3b/cache` | 1.48 + 1.23 + 0.23 + 1.19 = 4.14 GiB | earlier environments the application's own `env/` replaced | `uv-3b/dl` (verified stage-0 archives) and `uv-3b/python` stay | by the app's own bootstrap and uv (a model download needs consent) | low; the D-90-3 "earlier environments" class |
| K7 | `files/tests/__pycache__` | 47 MiB (429 stale `.pyc`) | bytecode of the pre-P04-D test location; no tracked file lives under `files/tests/` | none | none needed | none |
| K8 | `files/dev-work/pytest-numba-*` (27), the `-tmp` folders of `p05b-stage4b1` to `4b3b`, `verification-gate/__pycache__`, `.DS_Store` | about 3.2 MiB | empty or generated | none | automatic | none |

Not candidates: the registered worktrees (5.98 GiB; removal is `git worktree remove`, D-90-3), `omnivoice-feasibility/model` (3.04 GiB) and its listening pack, `uv-3b/dl`, `p9r48/c`, every cited evidence folder, the gate's `outputs/`, the owner-local resources and the protected archives. The classes D candidates total about 112 GiB allocated (K2 to K6), which is the largest part of the 134 GiB, and whether the space freed would be smaller depends on APFS clones.

**E. Documentation follow-through (E3).** Recorded: planning's acceptance of P07-D, the native macOS Ruff confirmation, the figures 70% and 66.7%, D-90-6 as independently confirmed (§15, Decisions Q11). Corrected: (1) the archive cutoff and what the archived links assume (the index; `Decisions.md` §4 and §5); (2) the Ruff inclusion wording, narrowed in GATE.md, the guard's docstring, the Changelog and Decisions §4: every tracked Python file is included, and which further files inside the four folders are linted is Ruff's decision under its own
defaults, which include respecting `.gitignore` (P07-D's text, and 16.67 E, said an untracked or ignored file there "is linted like any other"; **measured 2026-12-19: the documented command lists exactly the 638 tracked files and does not list the 1,242 ignored Python files under the gate's `outputs/`**; 16.67 is left as recorded); (3) the stale live statements: the status paragraph, the P07 paragraph of section 12 ("B to F are not begun"), the Briefing,
Handoff, Changelog and Decisions status lines; (4) Q16 keeps P07-D's operational qualifications (the High against `xhigh` discrepancy; the two auto-memory notes written at the end of P07-D, which planning treats as unauthorized and which were neither altered nor deleted here); (5) the SIGINT lesson of P07-D is in GATE.md and the memory rule in Decisions §2 F, instead of in an agent's memory. Retained: the P07-C narrower reviewed-feature fallback (Q12), exactly the five canonical
documents, the manifest qualification for P08 and P09 (Q8, not waived), the Windows confirmation of P07-D's small code change as a narrow P07-F obligation (Q16 d). No historical record was edited to match the present, and no correspondence redesign was made.

**F. Verification (E4).** On the wording-only code commit `f80e697e` (tree `82526776…`): the documented Ruff command exits 0, "All checks passed!"; `focused` `2026-12-19_002340_focused_bfc4` over `test_uv_provisioning.py` PASS (91 passed, 1 skipped within rule). On the documents, run on that commit with the documents in the working tree: `quick` `…002931_quick_0c2c` PASS (`docnames` exactly five files, `docs`, `doc-links` every relative link of 7 documents resolves, `deps` 3 uv projects exactly pinned, `config`, `import-smoke`, `coverage-inventory` 270 features); `focused` `…002953_focused_75b9` PASS over the 12 modules that read the documents, the history roots, the Decisions record, the release-history archive and the Ruff guard (the four `tests/repository` modules, `test_plan3_boundaries`, `test_epub_retirement`, `test_speech_g1`, `test_verification_gate_contract`, `test_verify_evidence`, `test_long_paths`, `test_uv_provisioning`, `test_dev_work_isolation`): 1,487 tests, **1,384 passed, 103 skipped each within its policy rule, 0 failed**; `inventory.py check` 0 problems, 270 features. **Feature register:** `coverage.json` is byte-identical to `7f6b9370` (270 unique features, 267 `release_required`, 37 census reconciliation entries), and so are `verification.json`, `verify.py`, `env/` and `src/`; the test tree differs from the start by one docstring. **Provenance** (`tools/provenance_check.sh`, on the staged tree): the four whole-file archives are the same Git blobs as `93caf1d2`'s documents (`b78b463a…`, `599bcf04…`, `f1283e6c…`, `b272e35b…`); the Changelog archive is the exact byte range 2382 to 45568 (lines 32 to 581) of `93caf1d2`'s Changelog; the four DOC-1 archives of 2026-11-27 and the moved plan are the same blobs as at the start (the older archives are exact chunk by chunk against `dabb02d3`: 105 of 106, 83 of 85, 13 of 14 and 23 of 24, the others being DOC-1's own headers); the live Changelog's released sections (from `[0.8.2]` to the end, 85,691 bytes) are byte-identical and its 112 CRLF lines intact. **Links:** 30 relative links in the seven documents and the index resolve, in the working tree and in the staged tree (which is the committed tree); the moved plan's 42 relative links resolve at its old location and not at the new one, by design. After the final text was set, `quick` `…003845_quick_5f90` PASS and `focused` `…003900_focused_26f1` PASS (the repository contract, `test_plan3_boundaries` and the two tests that read the Decisions record: 535 passed, 0 skipped, 0 failed). No gate was started as a background job. The post-commit `quick` is in the completion report.

**G. Preserved.** The 30 remote references (15 protected) were identical to the start before publication (`ls-remote`; the post-publication comparison is in the completion report); the accepted P07-A to P07-D commits (`a2eca587`, `012c267b`, `5a22ba42`, `ef99cf92`, `93caf1d2`, `4d822fcb`, `7f6b9370`) are in the branch's ancestry; the owner's nine deletions, untracked `scripts/`, `files/plans/archived-plans/`, `ACT-v0.8.0-HOME-PC-Cleanup.md` and `files/run-temp/` are identical to the start (status compared; no file under `files/run-temp/` is newer than the start); `AGENTS.md` (§9a), `.claude/CLAUDE.md`, `AI-WORKSPACE.md`, `env/pyproject.toml` and `env/uv.lock` (so the Ruff configuration, pin and lock, and the CPython and uv pins), `coverage.json`, `verification.json`, `verify.py`, `src/act` (so the OmniVoice reference identities, the M4B scaling digests and the application's behaviour), `dist/`, `files/releases/`, `files/Archives/`, settings and every environment are unchanged; D-90-1's boundaries, D-90-3 to D-90-5 and D-2 to D-4 are untouched; the P06 Windows FAIL and macOS PASS, the P07-D background-launch FAIL and its foreground PASS, the 37-entry reconciliation and the accepted evidence folders were not edited. **Cleaned:** nothing outside `files/dev-work/p07e/` (the bounded evidence and tools, under 1 MiB, kept); the gate's records of this assignment's runs stay in `outputs/`; no scratch was left in the system temporary folder (`--audit-scratch` still lists only the two abandoned folders of K1).

**H. Limits.** No Windows run of P07-D's or P07-E's changes (documents, a docstring and one rename of a plan; the Windows confirmation of P07-D is P07-F's); no full gate, journey or GUI campaign; the manifest qualification not run; `doc-links` does not read the index (the check is fixed to seven documents, and extending it is verification-infrastructure work that needs the owner's approval, `AGENTS.md` §4), so its links were checked by a read-only script and are inline paths where they point at a file an owner may have deleted;
HOME-PC's deletions are not visible from here, so a pull there may report a conflict if it has deleted `Developer-Experience-Upgrade.md`; the relative links of the moved plan are not repaired; the id-citation count for the gate's run folders is a heuristic.

**I. Recommended bounded P07-F scope** (repository cleanliness and an agent-navigation review; not authorized). (1) The narrow Windows confirmation of P07-D's code change (one test, one table entry, one `selection` line) with `quick` and the three affected focused modules. (2) A cold-start navigation check: from `AGENTS.md` and the five documents alone, can a new agent find the current state, the one open list, the active plan, the history index and the gate's commands without reading an archive; correct any stale pointer it finds. (3) Present
K1 to K8 and the D-90-3 environments to the owner as one decision with the sizes above, and execute only the subset authorized (K7 and K8 are the obvious first). (4) The recommended refresh of the owner-local `.claude/CLAUDE.md` (it names `scripts/` for program code, `DECISIONS.md` and `handoff.md` in the wrong case, a `files/dev/qwen_worker.py` that does not exist and the v0.5.0 one-commit-per-drop rule; the replacement is two lines pointing at `AGENTS.md`), recorded for the owner's separate
authorization. (5) Nothing else: no gate or verification-framework work, no moves beyond what the owner authorizes, no D-90-1 retirement.

### 16.70 Next action — STOP for independent review of P07-E

STOP for planning's independent review of P07-E (not self-accepted). Overall accepted progress stays 70%; P07 accepted checkpoint progress stays 66.7% until reviewed. P07-F, P08 and P09 are not begun and nothing is merged, tagged or released.

### 16.71 P07-F outcome — the final developer-experience closeout (DONE 2026-12-19, HOME-PC, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` as the session's own model line states; the assignment named reasoning effort High and the harness showed a numeric effort setting of 30 that names no level, recorded as found and not reconciled) on HOME-PC (Windows 11 Pro 10.0.26300), branch `feature/p07-developer-experience`
from `5d56c67e` (tree `6210e496…`), canonical checkout only, no extra checkout or worktree; agent-run, no sub-agent, no alternative model, no escalation. Capabilities installed and visible: the shell and file tools, the `superpowers`, `agent-skills` and other plugin skill sets, connectors for GitHub, Vercel, Claude Docs, Chrome, Playwright, Context7, Stitch and others, and two MCP servers that failed to connect (Asana, Definite);
used: the shell and file tools, `agent-skills:documentation-and-adrs` and `superpowers:verification-before-completion`; nothing installed, authenticated or configured. No live Edge request, no model or engine action, no dependency installation, no security-setting change, no external agent-memory or auto-memory write, no full native gate, no GUI campaign. `AGENTS.md` §9a applied: the assignment was owned to completion and nothing stopped for a routine decision.
Not self-accepted; overall accepted progress stays 70% and P07's accepted checkpoint progress 83.3% until reviewed.

**A. Recorded from planning.** P07-E is independently ACCEPTED WITH QUALIFICATIONS (overall 70%; P07 83.3%, five of six: A to E). P07-B's native macOS confirmation is complete and D-90-6 is decided and done. P07-F is authorized; P08, P09 and any release promotion are not. The owner's deletions, `files/plans/archived-plans/`, `scripts/project-status.py` (D-90-4), the owner-local `.claude/CLAUDE.md`, `AGENTS.md` (D-90-5) and D-90-3, D-2 to D-4 stay as they are.

**B. Baseline and transfer (F0).** Start: local `93caf1d2` (P07-D's starting snapshot), remote `5d56c67e` (four commits ahead, none behind). The 15 protected references were recorded from `ls-remote` before any change (`0.9.0` `45785a38`, `master` `cf2ab5b0`, `0.8.2` `e5433d08`, tags `v0.8.1` `6a7be752` and `v0.8.2` `7f7ffc90`, `feature/p04-bc-candidate` `0cd41c7b`, `feature/p05-shared-services` `2d84ad97`,
`feature/p06-feature-refactoring` `45466b82`, `p06b-mp3-refactoring` `e1e6ab00`, `p06c-m4b-maker-refactoring` `1a031b00`, `p06d-m4b-converter-refactoring` `a1f0bffb`, `p06e-m4b-metadata-refactoring` `d59ee7d6`, `p06f-tts-refactoring` `37a45b55`, `p06-closeout-macos` `f31376ca`, `p06-closeout-windows` `a905c4a0`). Owner-local state before: 18 deleted tracked files (the 17 below and `files/plans/Developer-Experience-Upgrade.md`), a local `.gitignore` edit and the untracked `files/plans/archived-plans/` (twelve plan copies), `ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/` and `scripts/`.
The 17 paths P07-D and P07-E changed were each checked against that state: only the old path of the moved plan overlapped (a local deletion matching the commit's deletion); no added path existed locally. `git merge --ff-only` therefore completed with no conflict, no stash, no reset and no restoration; HEAD `5d56c67e`, tree `6210e496…`, the starting tree the assignment reported. After it the owner's other 17 deletions, the `.gitignore` edit and the untracked set were identical.
Environment confirmed from the manifests and the tools: CPython 3.12.15, pytest 9.1.1, Ruff 0.17.8 (`env/pyproject.toml`, `env/uv.lock`), uv 0.13.10 (`env/uv/uv.exe`); free storage 187.7 GB; no Python, FFmpeg or ACT process was running and no other project's GUI session was on the desktop.

**C. Windows confirmation (F2).** *Ruff:* `env\.venv\Scripts\ruff.exe --version` is 0.17.8; the documented command exits 0, "All checks passed!", and `--show-files` lists 638 files, the set equal to `git ls-files '*.py'` (none missed, none extra). *`quick`* `2026-12-19_103551_quick_1f10` on `5d56c67e`: every check PASS (`docnames` five files, `docs`, `deps` 3 uv projects exactly pinned and every `uv.lock` matches, `config`, `import-smoke`, `json-validity`, `coverage-inventory` 270 features) except **`doc-links` FAIL**: 18 link occurrences in `Changelog.md`, `Decisions.md` and `GATE.md` (5 distinct source and target pairs) point at `ACT-v0.8.2-Phase9A-Review.md` and `ACT-v0.8.2-Application-Closeout.md`, which the owner deleted locally; an independent resolver over the gate's seven sources
finds **0 broken links against the committed tree** (the 18 only in the working tree). Nothing was restored and no check changed; the FAIL stands as the actual verdict (Decisions Q17 c). *`focused`* `2026-12-19_103645_focused_d3e1` (`test_uv_provisioning`, `test_macos_foundation`, `test_execution_plan`, `test_dependency_locks`, and the source-boundary guard the planner adds): PASS, **313 passed, 5 skipped within rule, 0 failed** in 32.7 s. The five skips are the macOS-only tests of `test_macos_foundation.py` (Mach-O and codesign, bash 3.2 stage 0, POSIX process ids, the Riedl ZIPs, APFS case folding): not applicable on Windows, including the two functions that make `media/ffmpeg/macho` genuinely tested, which P07-D confirmed natively on macOS.
Executed and passing: the six Ruff guards of section H (the pin, the one configuration, the installed release, the command over the tracked tree, the renamed inclusion guard `…_and_nothing_outside_the_four_folders`, the representative defects); the correspondence guard `test_the_real_source_and_test_correspondence_holds_for_every_production_module` with its exception table lacking `macho`; `test_every_tracked_application_module_is_covered_on_the_real_tree`; the lock contracts (`…the_dev_group_adds_exactly_ruff_and_pytest[win32]` and `[darwin]`, `…every_uv_project_is_exactly_pinned_and_hash_locked`). `coverage.json` names `test_macos_foundation.py` in `ACT.SETUP.FFMPEG.HEALTH`'s selection. `helpers/inventory.py check`: 0 problems, 270 features; read from `coverage.json`: 270 unique ids, 267 release-required, 37 `macos.census_reconciliation` entries. `coverage.json`, `verification.json`, `verify.py`, `env/pyproject.toml`, `env/uv.lock`, `AGENTS.md` and `src/` have an empty diff against `5d56c67e`. Not run, by the assignment: a full gate, a journey, a GUI or real-engine test, P08's scenarios, the manifest qualification (Q8).

**D. Cold-start navigation review (F1).** From `AGENTS.md`, then `Handoff.md`, `Briefing.md`, `Decisions.md` §1 to §4 and `Feature-Map.md`, a new agent finds: (1) the six tools and requirements, `Briefing.md` §1 to §3; (2) the accepted status, `Handoff.md` §1; (3) the active plan, `Briefing.md` §11 and §14, `GATE.md`'s first lines; (4) the one open list, `Handoff.md` §3, with each Q-number's scope in `Decisions.md` §3; (5) source, test and environment paths, `Briefing.md` §4; (6) commands and components, `GATE.md` "Commands" and `Feature-Map.md` §1 (its eleven components equal `verification.json` `regression.components`); (7) Ruff, `GATE.md` and `Briefing.md` §4; (8) feature ids and the feature-to-test rule, `Feature-Map.md` §2 and `coverage.json`; (9) history, `files/documentation-history/README.md` through `Decisions.md` §5; (10) ownership, cleanup and release limits, `Decisions.md` §1 and §2 F, `Briefing.md` §10, `Handoff.md` §1 and §5. `md-instructions/` holds exactly the five documents (tracked and on disk).
Defects found by using the documents and corrected (documents only): the Briefing's §13 held a regex artifact (`\1`) where the archived text reads "Release lineage: v0.6.6 (2026-09-30)"; its layout block listed the ignored, private `Cloned-Voice-Uploads/` as tracked, omitted `codex-summary-for-remote-access/` and lost its indentation at `dist/`; the status and §11 said P07-E awaited review and §9 called the local instruction files fresh; the Handoff gave macOS commands only and the Mac's owner-local state (it now gives both platforms and HOME-PC's); GATE.md's three "Known limitations" bullets on the environment places said HOME-PC had no `env/` and ran the old top-level `.venv`; `Decisions.md` and the Changelog said P07-E awaited review.
*P07-E's four review findings:* the index now says the `93caf1d2` cutoff belongs to the five P07-D archives and that the four older DOC-1 archives hold the period their rows name (source `dabb02d3`); "the seven phases" became the roadmap P00 to P09; a commit-pinned reference to the superseded plan at its original path was added to the index and to `Decisions.md` §5 (`git show 93caf1d2:files/plans/Developer-Experience-Upgrade.md` or its GitHub blob URL; verified: the blob there is `42d61980…`, identical to the relocated file's, and its 42 relative links, 39 to `ACT-v0.8.2-Phase9A-Review.md` and 3 to `../../md-instructions/Decisions.md`, resolve in that tree); the moved plan's own text and links were not touched.
*The owner-local instruction files* (read, not edited): HOME-PC's `.claude/CLAUDE.md` and `.codex/CODEX.md` were refreshed 2026-12-02 and already say to follow `AGENTS.md`; what is stale is the layout sentence ("Program code lives in `scripts/`; dev-only assets and tests are in `files/`", pytest "in `.venv`"), a read order of four documents (no `Feature-Map.md`) and "index at the top" of `Decisions.md`. The Mac's copies carry the older defects P07-E listed. The minimal refresh is in `Handoff.md` §5 and Decisions Q17 and was not applied. `AGENTS.md`'s own orientation paragraph names four of the five documents; the correction belongs with D-90-5 and was not applied.

**E. Repository cleanliness (F3).** 787 tracked files: `src/` 212, all under `src/act/` (196 Python), `tests/` 367 (with `tests/pytest.ini` and `conftest.py`), `env/` 6 (`pyproject.toml`, `uv.lock`, the Kokoro and OmniVoice projects), `files/` 190 (`config/config.toml`, `dev-tools/` 21, `dev-work/` 92, `documentation-history/` 11, `plans/` 21, `release-history/` 9, `codex-summary-for-remote-access/` 3, the screenshots and voice previews), `md-instructions/` the five documents, the root `README.md`, `LICENSE`, `AGENTS.md`, `.gitattributes`, `.gitignore` and the two launchers; no tracked file under `scripts/`.
The committed `.gitignore` holds `.venv/`, `.python_runtime/`, `__pycache__/`, `*.pyc`, `*.pyo`, `dist/`, `build/` and `*.spec`. Six tracked historical reports under `files/dev-work/phase9-remote-review/` match the `files/dev-work/*` ignore rule (they were added deliberately and a test classifies them as history, index section 5); no other tracked file matches an ignore rule. On HOME-PC the root `.venv`, `.venv-engines` and `.pytest_cache` are earlier ignored environments and caches (D-90-3, plan 16.37); the app and the gate use `env/.venv`. One Windows cleanup candidate was encountered: 114 earlier gate scratch folders from 2026-12-02 to 2026-12-18 in the system temporary folder's `act-gate` (H), not this assignment's, unmeasured and not removed. No large recursive storage scan was made.

**F. Objective by objective (P07 A to F).** *A (finish the minimal gate and retire the rest):* the guarded-group split is gone, the routine guard is self-contained in `tests/support/`, `changed` routing is canonical; the retirement of verification mechanisms is **not done by design**: D-90-1 is Option A in principle with nothing authorized (Q9). *B (Ruff):* `ruff==0.17.8` in the `dev` group only, one configuration, one command, a conservative rule set that passes on all 638 tracked files, a test that fails if a tracked file falls outside the four folders, no reformat; a recorded backlog (2,299 default-set findings, 239 ignored Bugbear) is a ratchet, not a defect. *C (correspondence and collection protection):* the one-hop import rule, reviewed feature tests, component obligations and gaps; a deleted test is resolved function by function; 37 census ids reconciled; the reverse-import closure remains for gate, test-support and developer-tool Python (Q10), the reviewed-feature fallback is narrower than proof (Q12), three importer tests only list a path (Q13), a 3-test collection difference is untraced (Q14). *D (documentation):* five current-only documents with one responsibility each, the superseded text word for word in the history root; P07-F fixed what a cold start still got wrong. *E (history and evidence):* one index, one move, a classified inventory of local evidence with its candidates, none authorized. *F (this checkpoint):* the Windows confirmation, the cleanliness review and the navigation review, with the owner-local residue named and not touched.
**All six original objectives are met as scoped; none of the accepted qualifications was removed.** The genuinely remaining P07 qualifications are Q9 to Q17 (`Decisions.md` §3): they are the owner's or P08's and block nothing in P07.

**G. Preserved.** The 15 protected references were identical to the start before publication (`ls-remote`; the post-publication comparison is in the completion report); the accepted P07 commits `a2eca587`, `012c267b`, `5a22ba42`, `ef99cf92`, `93caf1d2`, `4d822fcb`, `7f6b9370`, `f80e697e` and `5d56c67e` are in the branch's ancestry; no application source, test logic, ledger, gate, environment manifest or lock changed; the P06 Windows FAIL and macOS PASS, the P07-D background-launch FAIL and its foreground PASS, the nine archive blobs and the 37-entry reconciliation are as accepted; D-90-1's boundaries, D-90-3 to D-90-5 and D-2 to D-4, `AGENTS.md`, `AI-WORKSPACE.md`, `.claude/CLAUDE.md`, `scripts/` and every owner-local path are untouched.

**H. Verification of the documents.** With the P07-F documents in the working tree: `quick` `2026-12-19_104931_quick_eeaa` and `focused` `2026-12-19_105001_focused_d68f` over the P07-E reading set (`tests/repository/` four modules, `test_plan3_boundaries`, `test_epub_retirement`, `test_speech_g1`, `test_verification_gate_contract`, `test_verify_evidence`, `test_long_paths`, `test_uv_provisioning`, `test_dev_work_isolation`) plus `test_dependency_locks` and `test_execution_plan`: `quick` FAIL on `doc-links` alone, the same five pairs of links to the owner's two deleted plans (the final text resolves with 0 broken links against the committed tree), every other check PASS; `focused` PASS, **14 modules, 1,666 passed, 0 skipped, 0 failed**, `requested-scope` 14 of 14, the tree unchanged during the run, in 14 min 16 s (its one warning is `pydub`'s `audioop` deprecation notice). The harness moved that foreground command to the background at its ten-minute tool limit; the gate itself ran to completion under its Job Object, and its three signal tests (the ones a POSIX background launch fails, P07-D) passed. With the run ids above written into the documents, `quick` `…110620_quick_22f0` (the same single FAIL) and `focused` `…110639_focused_f762` (`tests/repository/` four modules, `test_plan3_boundaries`, `test_epub_retirement`, `test_speech_g1` and `test_long_paths`: 959 passed, 0 skipped, 0 failed) ran again on the final text; each `quick` left a 233-byte gate scratch folder in the system temporary folder's `act-gate`, which was removed after its owner record named this assignment's run (three in all: `a8b3`, `bf5a`, `d957`). `%TEMP%\act-gate` also holds 114 earlier scratch folders from 2026-12-02 to 2026-12-18 (not this assignment's, left as found; their size is unmeasured because `verify.py --audit-scratch` did not finish in fifteen minutes and was stopped): a Windows counterpart of K1 for the owner. `inventory.py check` and the link resolver were rerun on the final text (0 problems, 270 features; 0 broken against the committed tree). The post-commit `quick` is in the completion report. The gate was started in the foreground each time.

**I. Limits.** No Windows run beyond the bounded set above; no full gate, journey, GUI, real engine or installation; the manifest qualification not run; the macOS-only tests of `test_macos_foundation.py` were not applicable; `doc-links` does not read the history index (extending it needs the owner's approval, `AGENTS.md` §4); the K1 to K8 inventory is HOME-MacOS's and was not repeated.

**J. Remaining obligations by destination.** *Owner (optional, any time):* K1 to K8 and D-90-3 (with HOME-PC's earlier environments and its 114 earlier gate scratch folders), D-90-4, D-90-5 (with `AGENTS.md`'s orientation line), the `.claude/CLAUDE.md` and `.codex/CODEX.md` refresh, D-2 to D-4, the two P07-D operational qualifications (Q16 a, b), the D-90-1 retirements (Q9). *P08:* the restricted Windows `tts.kokoro-local` release disposition (Q1); the OmniVoice Smart App Control investigation (Q4); native Windows and Apple Silicon acceptance with their compatibility and performance work and the carried qualifications `m4b-scaling`, `edge-low-memory`, `close-during-work`, `macos-native-dialogs`, `macos-kx10`, `macos-visual` (Q5);
the OmniVoice package download-consent requirement (Q2); the stale `test_real_clone_proof` and `omnivoice_p1.py` and the six deferred previews, which stay separately controlled (Q3). *P08 and P09, as applicable:* the manifest setup and repair qualification (Q8); fresh production installation and release-relevant environment evidence. *P09 and the owner:* final extracted-copy installation and synthesis on both platforms, the owner's listening (`listen-kokoro`) and visual approval, ACT72-082, deterministic packaging and the README, and the owner's explicit release authorization.

**K. Recommended P08 entry scope** (not authorized). After planning accepts P07-F and the P07 milestone: (1) the owner's two quick decisions that shape P08, the Kokoro release disposition (Q1) and the OmniVoice consent policy (Q2); (2) A, the bounded Smart App Control investigation on Windows, with the download consent and commit-headroom rules of `AGENTS.md` §10; (3) B and C, native application acceptance by actual use on Windows and on the Mac, with the first full native gates since the P06 closeout (a full gate is a supervised, foreground agent run on an idle desktop) and the carried scenarios; (4) D, the performance comparison against the P01 baseline; (5) E, corrections to confirmed regressions only; the manifest qualification when an environment manifest changes. P09 stays closed until P08 is accepted.

### 16.72 Next action — STOP for independent review of P07-F

STOP for planning's independent review of P07-F and of the P07 milestone (not self-accepted). Overall accepted progress stays 70%; P07 accepted checkpoint progress stays 83.3% until reviewed. P08 and P09 are not begun and nothing is merged, tagged or released.

### 16.73 P08-A outcome — Windows compatibility investigation and native acceptance preparation (DONE 2026-12-19, HOME-PC, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` as the session's own model line states; the assignment named reasoning effort High and the harness setting reads 30, which names no level: recorded as found and not reconciled, as in 16.71) on HOME-PC (Windows 11 Pro 10.0.26300, RTX 5070, Smart App Control **enforce**), branch `feature/p08-compatibility-regression` from `d654fe6d` (tree `fbe549fd…`), canonical checkout only, no extra checkout or worktree; agent-run, no sub-agent, no alternative model, no escalation. Capabilities installed and visible: the shell, PowerShell and file tools; the `superpowers`, `agent-skills` and other plugin skill sets; connectors for GitHub, Vercel, Claude Docs, Chrome, Playwright, Context7, Stitch and others; one MCP server that failed to connect (`plugin:data:definite`).
Used: the shell, PowerShell and file tools (PowerShell only for read-only operating-system readings), `superpowers:verification-before-completion`, and the tool loader once, to stop a command of my own. Context7 was not used: no library question arose (what is said of torch, uv and the locks is read from this repository's pinned locks, the installed packages' metadata and the source) and no dependency change is proposed. Nothing was installed, authenticated or configured.
No live Edge request, no model, engine or package download, no synthesis, no clone-reference use, no preview, no security-setting change, no external agent-memory or auto-memory write, no full native gate, no GUI campaign. The one native engine action was an import-only load of the installed OmniVoice engine's torch, twice (C). `AGENTS.md` §9a applied: the assignment was owned to completion and nothing stopped for a routine decision.
Not self-accepted; overall accepted progress stays 80% and P08 0% until planning reviews it.

**A. Recorded from planning.** P07-F, the complete P07 milestone and P00 to P06 are independently ACCEPTED WITH QUALIFICATIONS: overall accepted progress 80%, P06 100%, P07 100%, P08 0%. The assignment names no new qualification: the standing ones are `Decisions.md` §3 (Q1 to Q17), and none is discharged, waived or retired by this record. Planning's P07 phase comparison: 19 commits ahead of P06, none behind, 62 changed files; P07-F changed seven Markdown files only. The accepted inventory is 270 unique feature ids, 267 release-required and 37 census reconciliation entries; the 15 protected references were verified independently. P07-D's Windows confirmation, P07-B's macOS confirmation and D-90-6 are discharged. P08-A is authorized; P08-B to P08-E, P09 and any release promotion are not.

**B. Baseline (A0).** Start `d654fe6de3f22235a0959a1d5718525827a23556`, tree `fbe549fdfb3a3b12f4a663872f0ffe1b2f2ba96f`, on `feature/p07-developer-experience`, which stays there; `git switch -c feature/p08-compatibility-regression` from it changed nothing in the working tree. The 15 protected references (`ls-remote`, before any change) equal the values recorded in 16.71 B (`0.9.0` `45785a38`, `master` `cf2ab5b0`, `0.8.2` `e5433d08`, tags `v0.8.1` `6a7be752` and `v0.8.2` `7f7ffc90`, `feature/p04-bc-candidate` `0cd41c7b`, `feature/p05-shared-services` `2d84ad97`, `p06-feature-refactoring` `45466b82`, `p06b-mp3-refactoring` `e1e6ab00`, `p06c-m4b-maker-refactoring` `1a031b00`, `p06d-m4b-converter-refactoring` `a1f0bffb`, `p06e-m4b-metadata-refactoring` `d59ee7d6`, `p06f-tts-refactoring` `37a45b55`, `p06-closeout-macos` `f31376ca`, `p06-closeout-windows` `a905c4a0`), and `feature/p07-developer-experience` is `d654fe6d`.
Owner-local state at the start, identical at every later comparison: 22 `git status` lines (17 deleted tracked files, the local `.gitignore` edit, and the untracked `files/plans/archived-plans/` (12 files), `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/` (598 files, 12.5 MiB) and `scripts/` (169 files)).
Environment, read from the manifests and the tools: CPython 3.12.15, pytest 9.1.1, Ruff 0.17.8, uv 0.13.10; the OmniVoice engine holds omnivoice 0.2.1, torch and torchaudio 2.8.0+cu128, transformers 5.3.0, numpy 2.4.3, the Kokoro engine kokoro 0.9.4, torch 2.6.0, transformers 5.2.0, numpy 1.26.4. Free storage 187 GB of 1.9 TB; memory 31 GB, of which 7.6 GB physical and 5.7 GB of the 40.6 GB commit limit were free at the start, with another project's verification gate running and VS Code open: not a state for a full gate or a model load, and none was started.
Read through the app's own supported, read-only interface (`assess_engine()`: a folder listing and two small files, no process, no import): OmniVoice is `ready | ok` (install receipt `installed`, `probe_ok` true, the 3.27 GB model present and recorded), and its six approved references are `ok`.

**C. A1 — OmniVoice under Smart App Control (Q4, R3).**
*Historical, not re-derived.* 2026-12-02, in the throwaway `C:\ACT-Dev` copy of v0.8.2: Install & Continue built the 88 packages, then SAC (enforce) blocked torch 2.8.0's unsigned `torch\lib\shm.dll` (WinError 4551; Code Integrity events 3077 and 3118); the app retried, then said so plainly (v0.8.2 Application Closeout, Windows limitations). Those events are not in the retained log (below).
*Established by later evidence on this machine.* (1) P03-D (2026-12-06, 16.37), canonical path, SAC enforcing: Install & Continue built the same locked engine (88 packages, about 11.8 minutes), "Installed and checked", including the production proof that starts it on the GPU and loads its model offline ("the torch `shm.dll` Smart App Control block did not occur here"); Male 2 narrated 22.91 s and Female 2 23.92 s, and a repair rebuild (owner-approved, 3.7 GB) narrated byte-identical audio. The install receipt (`probe_ok` true, torch 2.8.0+cu128, RTX 5070, model load 2.43 s) is dated 2026-12-06 21:59 local.
(2) **Native today (2026-12-19, this assignment).** SAC is enforce (`VerifiedAndReputablePolicyState` 1). An import-only load of the installed engine's torch, with the engine's own interpreter (`-I -B`, offline; no device or model initialised, nothing written), succeeded (11:35, 6.8 s; again 11:54, 1.4 s). In the same process `shm.dll`, `torch_cpu.dll`, `c10.dll` and `torch_cuda.dll` are loaded from `env\.venv-engines\omnivoice\…\torch\lib`. `shm.dll` is unsigned (Authenticode `NotSigned`, 15,360 bytes, SHA-256 `1F92BA64…D413EE`; 26 of the 37 DLLs in `torch\lib` are unsigned), so it is the file class SAC refused on 2026-12-02, loading. Windows logged no Code Integrity event during either check, the three gate runs or since.
(3) The retained Code Integrity log (934 records, 2026-12-06 12:21 to 2026-12-18 19:49; it begins after the incident) holds 254 events that name this checkout (127 each of ids 3033 and 3077). **None names a file of `env\.venv-engines\omnivoice`.** The files they name are `pyexpat.pyd` of the managed CPython (2026-12-06, 79 pairs; 2026-12-16, one), `libheif-….dll` in `env\.venv` (2026-12-11, 44), Kokoro's spaCy `doc.cp312-win_amd64.pyd` (2026-12-11 and 2026-12-14, two) and one spaCy extension of a throwaway copy under `dist\p3` (2026-12-06): first-load refusals of other components, not of OmniVoice.
*Item 1, verdict.* The reported limitation (WinError 4551 on torch's unsigned `shm.dll`) **does not currently apply to the installed OmniVoice environment on HOME-PC**: the same pinned wheel set installed, was proved and narrated on 2026-12-06, and its torch loads today under the same SAC enforce. Why 2026-12-02 failed is **unexplained and not reproduced**: the Closeout's candidate explanation (the file gaining reputation) is not established by anything readable here (reputation is Microsoft's cloud verdict and is not exposed), and no run here could tell a transient first-load evaluation from a persistent verdict. The limitation is therefore **not retired**: it remains a platform risk for another computer, another SAC state or a fresh copy, and a fresh Windows installation (P08-B, P09-C) is the next place to observe it.
*Items 2 and 3, detection, communication and safe refusal* (source, tests and a synthetic drive of the real setup code with a stand-in runner; no engine). The installer proves a new engine with the worker's own probe and retries only SAC's first-load refusal, up to 8 times, saying "Windows is checking the new engine files (Smart App Control); trying again...". A refusal is never held against the environment (`speaks_against_environment` is false for it: nothing is recorded as rejected, no rebuild is offered), and at a conversion the same holds (`failure_needs_rebuild` is false, stage `import` with Windows' own words, no "look damaged" note). Nothing is deleted: after eight synthetic refusals the engine folder and its `created` receipt stay, the verified model stays, the next plan offers a repair, and a later retry that Windows allows ran `sync` and `probe` once more and reached `ready`. What the person reads: "The download did not complete: OmniVoice — Six Cloned Voices: The OmniVoice voice engine did not pass its check: ImportError: DLL load failed: An Application Control policy has blocked this file.."; the next plan calls the engine `incomplete`. Windows' own words are kept, so the cause is stated and the state is safe; the imprecisions are F1 to F3 in H (a Minor and Suggestions, not defects of state or refusal).
*Items 4 and 5, remediation.* No remediation is needed on this machine, and none inside the app exists for a computer where SAC refuses: the retry and the safe keep are the whole of what ACT can do (switching SAC off, or waiting for a file's reputation, is the operating system's business and outside ACT; the README and its test refuse to suggest disabling it). A different torch build is the only dependency-level candidate (R3's lead) and **none is proposed**: nothing currently fails, and Kokoro's torch 2.6.0 loading says nothing about OmniVoice. Were one proposed, it would owe: *provenance and support:* PyTorch's own wheel index (the two torch wheels come from `download-r2.pytorch.org` today, the other 86 packages from `files.pythonhosted.org`); *OmniVoice's requirement:* upstream omnivoice 0.2.1 declares `torch>=2.4`, `torchaudio>=2.4` and `transformers>=5.3.0`, while ACT's lock is upstream's own set (2.8.0, `+cu128` from the explicit CUDA 12.8 index on Windows), so any other build needs compatibility evidence the repository does not hold; *dependency and lock impact:* `env/projects/omnivoice/uv.lock` (88 packages, every hash) re-locked for torch, torchaudio and what they pull, on both platforms, with the manifest obligations of Q8; *consent, storage and resources:* a new 3.66 GB engine download under a fresh consent, 8.3 GB installed and as much again temporarily (the app's own estimates; 187 GB free); *verification:* the lock and parity guards, the OmniVoice setup, synthesis and layout suites, a real install and narration on both platforms and a SAC check on a fresh copy; *remaining uncertainty:* whether a build passes SAC is empirical per file and per computer. It needs the owner's explicit authorization.

**D. A2 — the restricted Windows Kokoro journey (Q1).** Two contracts, kept apart. *Restricted:* the journey's application is started at Low integrity (`adapters/windows/containment.py`, `app_session.py`) so its file dialogs cannot write the owner's history. `files/runtime-data/kokoro/engine.lock` was created at 2026-12-02 08:53:56 by an ordinary (Medium) process; today it, its folder and `runtime-data` carry no mandatory integrity label (`icacls`), so Windows' default no-write-up rule refuses a Low process that opens it for writing, and the application, correctly and safely, ends in `EngineBusy: whether the Kokoro voice engine is in use could not be checked (Permission denied); nothing was changed`. Full runs `c8e8` and `2cf1` held the journey's PASS before that lock existed; every Windows full gate since FAILs it (`e5dc` on `f31376c`: 16,067 passed, 0 failed, 55 of 56 journeys, 267 of 267 features). *Ordinary:* Kokoro narrates at ordinary integrity from the same checkout and lock file (P01-B, P01-E, P02-A, P04-F2, P04-F20's bounded final-source narration with its exception assessment, and P03-D on 2026-12-06: Heart 20.94 s, offline); the Kokoro lock, refusal and self-heal tests pass today (`…114846_focused_69e7` and `…115001_focused_abd3`, G).
*Classification.* A **documented unsupported-execution-context limitation of the restricted verification journey, not a current supported-product regression**: the refusal is the application's own safe behaviour, the ordinary contract holds, and the cause is unchanged since P01-B. What is **not** established is that the journey can pass in any copy that an ordinary process ever installed or used (every real installation creates its lock at Medium integrity), so the FAIL recurs in every Windows full gate on such a copy. No ordinary narration was repeated (planning's F23: none required), nothing was relabelled, and no lock, label, containment, applicability rule or verdict was touched; the journey was neither run, marked PASS, retired nor waived.
*The exact owner decision that remains.* The release disposition of that one FAIL, which planning recommends taking after P08-B's ordinary native evidence: **(1)** keep the journey and its recorded FAIL as a restricted-context limitation and accept, as the release evidence for Kokoro on Windows, ordinary-integrity narration of the final candidate (P08-B's acceptance and P09-C's fresh extracted copy) under a recorded, scoped release exception that never calls the journey PASS; **(2)** require the journey to be valid for an ordinary installation, which means approving a change to the gate's containment, the lock's label or the lock code (none is recommended: each reworks a protective control, and this assignment does not authorize it); **(3)** treat the FAIL as release-blocking.

**E. A3 — the OmniVoice download-consent requirement (Q2).**
*The contract today.* Before any resource-changing step a plan lists each unit's download, disk and temporary figures, each with a basis (`exact`, `manifest`, `approximate`, `at least`, `unknown`), and the licences and hardware terms; consent covers exactly those units and the plan's known download total, and is spent once. For OmniVoice on Windows the plan discloses **3,663,315,198 bytes for the engine's 88 packages** (basis `manifest`, shown without "about") and **3,267,467,171 for the model**, 6.93 GB in all, and 8.35 GB installed with as much again temporarily (`approximate`). (i) *App-controlled downloads* (the model): fetched only through the app's opener, only from the pinned-commit URLs, each file accepted at its exact approved size and SHA-256, never written past its size (`_fetch_into` stops at one byte over), all charged to one shared byte budget fixed by the consent (`Budget(consent.download_bytes)`). (ii) *The engine's packages* are fetched by **uv itself** (`uv sync --locked --no-dev --no-cache --no-python-downloads`, no inherited `UV_*`, wheels only, no source builds): each artifact's identity is its SHA-256 in `uv.lock`, then every installed file is checked against its RECORD and the listing against the pins. uv's transfer **does not pass the opener, is not charged to the budget and has no byte cap.**
*Do the estimate and the runtime agree?* For the set, yes. A read-only audit, no network (`files/dev-work/p08a/tools/audit_lock_vs_installed.py`): the 88 artifacts the app expects uv to choose are all `https`, all carry a SHA-256 in the lock and none is a source archive; they come from `files.pythonhosted.org` (86) and `download-r2.pytorch.org` (2); their sizes sum to the disclosed figure by an independent addition; and all 88 distributions uv actually installed in the real environment carry the wheel tags of the file the app chose (0 mismatches, none missing, none extra). Two limits: the torch and torchaudio wheels (3,461,384,651 and 4,673,203 bytes, 94.5 % of the figure) are not sized by the lock (the CUDA index publishes none) and come from a table measured at v0.8.1 (the file is fixed by its hash, but its size could not be re-measured without a network request); and an unfinished install's retry (state `incomplete`) discloses the full figure while the in-place sync is documented to fetch only what is missing (F3).
*Independently demonstrated defects that do not need the choice:* **none.** In particular the budget's slack for a plan that includes the engine (it counts the engine's packages although only model bytes pass the opener) cannot let a model file grow, because the per-file size and hash bound holds regardless. **Q2 stays unresolved**: it is neither retired nor called fulfilled, and `coverage.json` (the one unresolved of the 37) is unchanged.
*The two choices.* **A. An accurately disclosed package-download estimate.** The requirement becomes: show the engine's package download honestly, then prove identity. Scope: label the engine unit's figure as what it is (the lock's total, checked by hash, not capped by the app) rather than `manifest`; correct the `incomplete` retry's figure to the packages actually missing, or label it an upper bound; keep consent, per-artifact integrity and the enforceable budget for the app's own downloads; replace the unresolved requirement by tests that pin "the disclosed total equals the lock's total for the platform, every artifact is https and hashed, none is a source archive" (the audit above, as a guard over both platforms' locks) and the retry's figure; record the owner's decision in `coverage.json`. Small (planner wording and figure, tests, one ledger entry, documents); Windows and macOS through the shared planner. Verification: the planner, consent and setup suites, the new guards, `inventory.py check`, focused and changed runs, no download; P08-B and P09-C then compare the disclosed figure with a real install on a fresh copy. Trade-off: the app states a transfer it does not enforce, and the protection against a wrong artifact is the lock's hash and not a byte cap.
**B. An enforceable cumulative transfer maximum.** A hard cap on uv's own transfer equal to the consent's figure. It needs one of: a metering path for uv's traffic (a local proxy or a download hook: new install-path code with TLS tunnelling and its own failure modes on both platforms); the app fetching the 88 wheels itself through the opener and installing them offline (the v0.8.0 to v0.8.1 design that v0.8.2 Phase 5B replaced by uv; the app keeps no package cache by approved decisions A4 and D-8, so it would also need about 3.7 GB of temporary space and a package store); or a watchdog on uv's process tree that stops it at the cap (approximate, and it leaves a partial state to clear). Verification would need simulated-index tests, a cancel and resume matrix, real 3.7 GB installs on both platforms under a fresh consent (P08-B, P09-C) and the manifest qualification (Q8). Trade-off: a stronger bound on what the lock already pins, at the price of the largest install-path change since P02 and new ways for a healthy install to fail. Planning recommends **A**; this assessment agrees, because the lock already fixes every artifact's identity and size, and B's extra protection (a server sending more than the lock says) was not tested against uv's own behaviour here.

**F. A4 — OmniVoice qualification readiness (Q3).**
*What exists.* `tests/verification/test_omnivoice_phase1.py::test_real_clone_proof` carries `skipif(not routine_effects.admitted("real-engine"))`, decided when the module is imported, where nothing is admitted: no gate mode and no direct run executes it (`Decisions.md` §2 E item 7; GATE.md). Asked for with its module, the gate withholds it (a plan for the whole module is INCOMPLETE: "declares real-engine"). It calls `p1.prove(...)` of `files/dev-tools/omnivoice_p1.py` (1,026 lines, the v0.8.0 Phase 1 tool: `plan`, `fetch`, `create-env`, `verify-env`, `excerpt`, `prove`), whose `Layout` still names the sibling `.venv-omnivoice` built from pip wheels under `files/runtime-data/omnivoice/wheels`, whose protected-state fingerprints still name the retired `.venv` and `scripts/requirements.txt`, and whose `prove` first calls `canonical_reference`, which **always refuses** (`Phase1Error`, "removed with Qwen3-TTS"): the clone recording and transcript it proved against left with Qwen3-TTS in P01-C. An existing test pins that refusal (`test_the_proof_reference_is_refused_since_its_recording_and_transcript_were_removed`) and passes. So the test could not pass if it ran, whatever its skip, and the stale path navigation is not its only blocker.
*What the mechanism verifies today.* Offline contracts of the Phase 1 tools (pins, hash lock, path safety, excerpt arithmetic, audibility, the audit hook), not a live OmniVoice. Live OmniVoice evidence comes from the application: Windows P03-D (2026-12-06: Male 2, Female 2, byte-identical after repair), macOS (OmniVoice on MPS) in P03-D macOS and P04-F, and the six approved references verified `ok` by the app's own `reference_status` today.
*Can the helper be corrected narrowly?* **No, and it was not changed.** Retargeting `Layout` at `env/.venv-engines/omnivoice` would make `create-env` and `fetch` write into the engine's place, which the application refuses to share (the ownership record names only what the installer made; a foreign or sibling environment is preserved and refused, P02-C); the proof such a path would serve is retired by design; and `plan`, `fetch`, `create-env` and `verify-env` duplicate the production installer. A path edit would add no protection the tests do not already hold, and no proportionate verification could prove it, because its only real use needs the clone reference that no longer exists. Enabling the test by removing its authorization, readiness or applicability control was not considered.
*The remaining legitimate decision (Q3, and Q9 item 7; the owner's).* Retire `test_real_clone_proof` and `omnivoice_p1.py` (recommended once P08-B has real OmniVoice narration evidence; a D-90-1 candidate, never done without the owner), or replace them by a bounded real-engine acceptance of the six voices through the application in P08-B and P08-C. The evidence either needs: one real narration per platform with SAC enforce, and an engine-use decision (OmniVoice holds a machine-wide model guard and its locks, so the owner's own ACT must not be converting). The six previews stay deferred and separately controlled: none was generated. The six reference WAVs are the same Git blobs as `HEAD` (Female 1 `1622bc52`, Female 2 `f2c4e4e9`, Male 1 `b7a17836`, Male 2 `76cc0043`, Male 3 `9b42c5ed`, Male 4 `7b93d5bf`), `reference_status` is `ok` for each (reference SHA-256 `438329e6…`, `909a0ea7…`, `77533853…`, `0b291843…`, `5dc34276…`, `31d7305c…`), and no transcript was opened.

**G. A5 — verification.** No application source, test, ledger, gate, manifest or lock changed, so no mutation or red-green control applies; the protective assertions (a SAC refusal rejects nothing, a foreign environment is refused, the engine locks, the spent consent, the byte budget) were run unchanged. All three gate runs started in the foreground on `d654fe6d`, each with its tree unchanged during the run, `cleanup` PASS and every skip within its rule.
`focused` `2026-12-19_114637_focused_ecc1` (`test_omnivoice_setup`, `test_omnivoice_synth`, `test_omnivoice_layout`, `test_omnivoice_uv_project`, `test_release_installer` and the one phase-1 refusal node): **295 passed, 7 skipped, 0 failed** in 85 s, `requested-scope` 6 of 6; the 7 are macOS simulations that need POSIX `fcntl`. It holds the SAC retry and never-reject tests, ownership, the spent consent, the three budget tests of the Q2 entry and the conversion-time SAC tests. The plan came first: asked for as a whole module, `test_omnivoice_phase1.py` makes the plan INCOMPLETE by design (its real-engine node is withheld), so only its refusal node was named. `focused` `…114846_focused_69e7` (`test_local_engine_worker`, `test_kokoro_pipeline_cache`, `test_kokoro_health`): 93 passed, 21 skipped (macOS-only: the POSIX local-engine worker), 0 failed. `focused` `…115001_focused_abd3` (`test_engine_lease_locks`, `test_kokoro_env`): 63 passed, 0 skipped.
*Scratch and one slip.* Two throwaway synthetic probes of the real setup code (the first star-imported a test module and so ran all of it too) were untracked and deleted; a malformed command started an interactive system-Python session that hung, which I stopped by its task id (nothing was written). Evidence: `files/dev-work/p08a/` (ignored: `tools/` the read-only scripts, `evidence/` the readings and outputs); the gate's own run folders are in `outputs/`.
*After the documents* (the state the commit holds): see the completion report; the run ids are written into the Handoff.

**H. Findings, classified (what was and was not changed).** No defect of safe refusal or of readiness state was found, so no application code changed. Three findings are flagged for the owner, not touched (the standing rule: Minors and Suggestions wait for review; each also touches shared user-facing text or the Q2 surface): **F1 (Minor, cosmetic)** the shared acquisition wrapper adds a full stop to a detail that already ends with one ("…blocked this file.."); **F2 (Suggestion)** the same wrapper says "The download did not complete" for a failure that is the start check after a complete download, the cause being in the quoted Windows sentence; **F3 (Suggestion, belongs to Q2 option A)** the `incomplete` state ("not installed completely") covers both an interrupted install and an installed but unproved engine by design (the `created` receipt says "complete but unproved"), and its repair plan discloses the full 3.66 GB although the in-place sync fetches only what is missing. A narrow correction of F1 and F2 (wrapper wording) and of F3 (the figure) can be made on the owner's word, with tests for the SAC refusal text and the retry's figure.

**I. Preserved.** The 15 protected references and `feature/p07-developer-experience` (`d654fe6d`); the P06 verdicts (macOS PASS; Windows FAIL on the restricted Kokoro journey only) and Windows full gate `e5dc`; every D-90-1 mechanism and P07's routing and collection protections; 270 unique features, 267 release-required, 37 reconciliation entries and `coverage.json`, `verification.json`, `verify.py`, `env/pyproject.toml`, `env/uv.lock`, `env/projects/*` and `src/` (empty diff against `d654fe6d`); `AGENTS.md`, `AI-WORKSPACE.md`, the local `.claude/CLAUDE.md` and `.codex/CODEX.md`; the six OmniVoice references and previews; the owner's 17 deletions, `.gitignore` edit, `scripts/`, `files/plans/archived-plans/`, `files/run-temp/` and the two auto-memory notes of Q16; no environment, lock, model, preview or setting was touched.

**J. Limits.** The Dec 2 refusal was not reproduced and its cause is unknown; today's check is an import-only load, not the app's proof (no GPU, no model, no synthesis); the Code Integrity log begins after the incident; the 3.46 GB torch wheel's size is from a table that was not re-measured; uv's behaviour on an oversized response was not tested; no ordinary Kokoro or OmniVoice narration, journey, GUI run, full gate, manifest qualification or installation was run; `quick`'s `doc-links` FAILs on this working tree only because of the owner's two deleted plans (Q17 c), and the committed tree is checked separately by the resolver; macOS was not touched.

**K. Proposed bounded P08-B scope (Windows native acceptance; not authorized).** *Start gate:* no other project's GUI session on the desktop (another project's gate was running during P08-A), commit headroom and the pending-restart state read first, the owner's ACT closed and no OmniVoice conversion running, SAC state recorded. *Run:* (1) the first full Windows gate since P06 (`--mode full`, foreground, on a committed candidate), expected to FAIL on the one restricted `tts.kokoro-local` journey (Q1) and nothing else (`e5dc`: 16,067 passed, 55 of 56 journeys), with `doc-links` expected to FAIL on this working tree only; (2) the carried Windows qualifications, all three applicable: `close-during-work` (native desktop, no network, five nodes), `m4b-scaling` (about three hours, no network, never routine) and `edge-low-memory` (needs `--network online-edge`: a few hundred short real Edge requests, so the authorization must name it); (3) ordinary-integrity acceptance by actual use, as the owner would: the six tools with representative inputs, Edge (online), Kokoro (offline) and one OmniVoice narration with SAC enforce (**this observes Q4 again on this machine**: if SAC refuses, report it unchanged and use no workaround), Pause, Resume, Cancel and Retry Failed, Quit and relaunch, offline relaunch; no preview generated. *Decisions the owner or planning should take first or alongside:* Q1's disposition (so the expected FAIL is read correctly), Q3's engine-use authorization for the OmniVoice narration, Q2's A or B only if P08 is to implement it. *Not in P08-B:* macOS (P08-C: `macos-native-dialogs`, `macos-kx10`, `macos-visual`), the performance comparison (P08-D; the P01 baseline is on this machine under `files/dev-work/v0.9.0-baseline/`), corrections (P08-E), and every P09 obligation (the manifest setup and repair qualification Q8 where a manifest changes, ACT72-082, listening and visual acceptance, fresh extracted-copy installs, README, VERSION, deterministic ZIPs).

### 16.74 Next action — STOP for independent review of P08-A

STOP for planning's independent review of P08-A (not self-accepted). Overall accepted progress stays 80% and P08 stays 0% until reviewed. P08-B to P08-E and P09 are not begun and nothing is merged, tagged or released.

### 16.75 P08-B outcome — native Windows application acceptance (DONE 2026-12-20, HOME-PC, Claude Code)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5` as the session's own model line states; the assignment named reasoning effort High and the harness setting reads 30, which names no level: recorded as found and not reconciled, as in 16.71 and 16.73) on HOME-PC (Windows 11 Pro 10.0.26300, RTX 5070, Smart App Control **enforce**), branch `feature/p08-compatibility-regression` from `145ef97c` (P08-A; tree prefix `fdca04649b30`), canonical checkout only, no extra checkout or worktree; agent-run, no sub-agent, no alternative model, no escalation. Capabilities installed and visible: the shell, PowerShell and file tools; the `superpowers`, `agent-skills` and other plugin skill sets; connectors for GitHub, Vercel, Claude Docs, Chrome, Playwright, Context7, Stitch and others; one MCP server that failed to connect (`plugin:data:definite`).
Used: the shell, PowerShell and file tools, `superpowers:verification-before-completion`, the question tool once (to ask the owner how to share the desktop; the owner answered that they would pause the other project), and the tool loader once, to stop background commands of my own by task id. Context7 was not used: no library question arose (what is said of uv and the locks is read from this repository's pinned locks and the source) and no dependency changed. Nothing was installed, authenticated or configured. No external agent-memory or auto-memory write. `AGENTS.md` 9a applied: the assignment was owned to verified completion, defects and defective fixtures found on the way were corrected and retested, and nothing stopped for a routine decision.
Not self-accepted. Planning accepted P08-A with qualifications (overall accepted progress 80%, P08 20%); those figures do not move until planning reviews this.

**A. Recorded from planning and the owner (the assignment and its confirmed decisions).** P08-A is independently ACCEPTED WITH QUALIFICATIONS: overall 80%, P06 100%, P07 100%, P08 20%. **Q1:** the restricted Kokoro release disposition is deferred until planning has reviewed the ordinary-integrity evidence; the restricted journey and its FAIL are preserved, never marked PASS or waived. **Q2:** option A is approved: an accurately disclosed package-download estimate, including P08-A's F3, with consent, hash pinning, the app-managed byte budget, per-file size and SHA, the uv architecture and every lock preserved, no uv cap implied, the historical unresolved entry reconciled truthfully and the original failing identity and verdict preserved. **Q3:** supported native replacement evidence through the app's own narration path; `omnivoice_p1.py` and `test_real_clone_proof` are neither retired, deleted nor retargeted. Authorized: bounded offline narration with the installed Kokoro and OmniVoice, live Edge for acceptance and for the `edge-low-memory` qualification (`--network online-edge`), and the F1 and F2 communication corrections. Not authorized: Smart App Control or integrity changes, a change to an engine lock or to containment, any package, engine or model acquisition, a fresh install, an unrelated repair, preview generation, historical cleanup, release promotion, P08-C to P08-E and P09.

**B. Baseline and readiness (B0).** Start `145ef97c5143ee0a5bed72ad3b8938d9d471c4c3`; the 15 protected references and `feature/p07-developer-experience` (`d654fe6d`) were compared with `ls-remote` at the start and are compared again at the end (K). Owner-local state at the start and at every later look: 22 `git status` lines (17 deleted tracked files, the local `.gitignore` edit and the untracked `files/plans/archived-plans/`, `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/` and `scripts/`), never reset, cleaned, restored or staged. Smart App Control read as `enforce` at the start of every ordinary run (each report records it) and before the gate runs; no reboot pending; OmniVoice `assess_engine()` is `ready`; the Code Integrity log holds **no** event from 2026-12-19 14:00 onward, across every ordinary run, the full gate and the qualifications. The other project's GUI gate was running on the desktop when the assignment began: the owner paused it, and the desktop stayed quiet from about 14:37 (a recorder of the foreground window, kept in the ignored evidence, shows this assignment's windows and, each time one of them closed, focus returning to that project's browser tab, whose title never changed from "87.5%"; no other project's GUI test ran during a native run). The owner did not free Docker/WSL, the browsers or the editor, so free memory stayed low: commit headroom was 6.2 to 7.3 GB in the early readings (15:00 to 17:12) and 4.5 to 5.6 GB in the 629 recorded between 18:37 and 02:31, of a 41.5 GB limit, and never reached 8 GB; free physical memory was 7.2 to 8.8 GB of 31.8 GB. That decides the limits in D and F. Free storage was 187 GB at P08-A's start and 161 GB at 18:38 on 2026-12-19, before this assignment's scratch was removed (J).

**C. B1 — the narrow corrections (commit `6e9f19ee10efe9f9cbeaeb827046b29b3eb45250`, tree `6f18275c5ab3417e9df9a75e2221671a958a0025`; 12 files, +341 and -40; author the maintainer, no trailers).**
*Q2 option A, F3.* The OmniVoice engine's 88 locked packages (3,663,315,198 bytes on Windows; 246,737,206 on macOS) are fetched by uv, which the app neither counts nor caps. The plan now says so: the engine unit's figure has the new basis `at-most`, shown "at most" (never a floor: a sum with an unknown part takes its floor from the other parts only), or `approximate` where it was `manifest`; the generic "upstream repositories this app does not pin" note no longer covers the uv-managed units; the disclosure carries one paragraph stating that uv downloads those packages itself, that each is checked against the lock's SHA-256, and that the app's byte budget, per-file size and SHA-256 bound only the model files it fetches itself; the `incomplete` ("not installed completely") note says that repairing completes it in place, that uv downloads only the packages that are missing and that the figure is at most the one shown. `UV_MANAGED_UNITS` names the two engines; `WheelSizes` reads the lock's sizes (86 stated, 197,257,344 bytes, and the two measured torch wheels, 3,466,057,854 bytes). The consent still fixes the total the app's own downloads may not exceed (`Budget(consent.download_bytes)`), and every approved per-file size and SHA-256 is unchanged.
*F1, F2 (OmniVoice only).* The shared acquisition wrapper ends a detail once (no doubled full stop, `_sentence`), and `AcquisitionReport.stage` lets a start check that fails after a complete install say "The files are in place, but the start check did not pass: ..." where a failed download says "The download did not complete: ...". Kokoro's own start-check failure still says "download did not complete": the assignment named F2 for OmniVoice, so it is **flagged, not changed** (below).
*Ledger.* `coverage.json`'s one unresolved census entry (`test_the_byte_budget_stops_a_download_larger_than_was_confirmed`) keeps its id, features, `ended_in`, original category (`unresolved`) and verbatim original note, and takes the category `redefined-by-owner-decision` with the decision's text and eight current counterparts; `test_macos_p1b_gate.py` now requires zero unresolved entries and exactly one redefined one that keeps its original identity. The original failing identity and every historical verdict are preserved.
*Tests and controls.* Nine new tests (six in `test_omnivoice_setup.py`, two in `test_optional_tts_setup.py`, one both-platform lock guard in `test_omnivoice_uv_project.py`) and the existing pins moved to the new bases by decision. **Eleven mutations** applied to the live files (the planner's basis, the retry basis, the note dropped, the client paragraph dropped, the "at most" prefix dropped, a ceiling taken as a floor, a doubled stop, the wrong stage wording, an untagged check failure, a measured size taken as stated) were each caught; the no-change control passed (14 tests); the files were restored byte for byte (hash-checked). Ruff 0.17.8 "All checks passed!"; `inventory.py check` 0 problems, 270 features. On the committed candidate: `focused` `2026-12-19_125810_focused_387d` 491 passed, 0 failed; `regression --component tts` `2026-12-19_130256_regression_4e8b` 5,554 passed, 289 skipped within rule, 0 failed. (A first `changed --base HEAD` on the uncommitted tree, `…123846_changed_77bb`, failed 161 packaging tests because the packager refuses an uncommitted `src`: a property of the gate, not a defect; the committed candidate passes.)

**D. B2 — ordinary-integrity native acceptance (Q1's evidence; Q3's replacement).** *Method.* `files/dev-work/p08b/tools/ordinary.py` (ignored) runs the registered journeys and four scenarios of its own through the real application started as an ordinary (Medium integrity) process: it neutralizes the restricted containment (`label_low`, `spawn_low`, `require_low`) in its own process only, asserts and records that every process of every run was Medium, and writes its own `report.json` marked "ORDINARY-INTEGRITY native run (not a gate verdict)"; it never writes to a gate report. Real input, real windows, real FFmpeg; the application's runtime data was identical before and after every run; no Code Integrity event. *Disclosed side effect:* an ordinary process's file dialogs record recent locations in the current user's common-dialog history (the restricted journeys exist to avoid this); the runs added 61 values across five runs (6, 27, 18, 5 and 5), read before and after, **not removed** (removal is cleanup the owner did not authorize).
*Each of the six tools, accepted by use (all PASS, `files/dev-work/p08b/evidence/`).* Cover (`smoke1`, `tools1`): `corrupt-image`, `letterbox-numbered-run`, `center-crop`, `replace-confirmation`. MP3 Tool (`tools1`): `write-id3-then-combine`, `typed-values-survive-first-import`, `unreadable-track`. M4B Maker (`tools1`): `build-with-chapters-and-artwork`, `unreadable-track`, `wheel-over-a-long-book`. M4B Converter (`tools1`): `split-by-chapter`, `whole-book-replace-metadata`, `corrupt-source`, `cancel-during-encode`. M4B Metadata Editor (`tools1`): `save-tags-then-clear`, `confirmation-declined`, `unreadable-file`. TTS (`tts-lifecycle`): `edge-replay-direct-file`, `edge-replay-folder-mixed`, `pause-at-file-boundary`, `cancel-during-narration`, `service-failure-then-retry`, `pdf-without-text`. Launcher (`tts-lifecycle`): `settings-survive-relaunch`, `six-tools-at-three-sizes`, `switch-tools-during-work`; closing during work for all six tools (`tts`, `converter`, `mp3`, `maker`, `metadata`, `cover`) and during a folder scan; `inventory.live-surfaces`. And `p08b.relaunch-offline` (`engines1`): two launches, 20 voices, Steffan the default, no non-loopback connection, both exits clean.
*Real narration, offline Kokoro (ordinary integrity, separate from the restricted journey).* `tts.kokoro-local` at Medium integrity (`engines1`): PASS in 11.8 s, one MP3 ("Second Story-Kokoro Female (Default) - Heart (en-US).mp3", 5.29 s, 160 kbit/s at 24 kHz, RMS 0.0448). `p08b.kokoro-ordinary` (`engines2`, the lighthouse passage, voice Heart): 7.55 s, RMS 0.048, 97.5% of the energy below 4 kHz, and Windows' own speech recogniser, as an objective reading and **not** a judgement of voice quality, recovered 52% of the words in order ("The lighthouse keeper climbed the spiral stairs at dusk..." read back as "...claimed a spiral stairs and ask you a great lamp and C answered with a slouch silver Glasow"). The owner's listening (`listen-kokoro`) stays P09.
*Real narration, live Edge.* `p08b.edge-live` (`engines1`, then `engines2`; voice Steffan, a few short real requests): PASS, 8.42 s, RMS 0.0924, recogniser recall 69.6%.
*Real narration, offline OmniVoice: **not run, blocked by resources.*** The scenario (`p08b.omnivoice-real`, voice Male 2, SAC enforce) requires at least 8 GB of commit headroom, as the assignment's own resource floor says (preferably 10), and no other OmniVoice worker (the engine needs about 8.5 GB more at its peak). Commit headroom never reached 8 GB at any reading between 15:00 and 02:49 (7.3 GB at best, 5.9 GB at the last), so it was not started: below the floor it risks the owner's other programs, and nothing in the assignment authorizes closing them or changing the paging file. OmniVoice is `ready`; SAC was enforce throughout; **no OmniVoice narration, and therefore no new observation of Smart App Control against OmniVoice's torch, was made in P08-B** (P08-A's import-only load stands). This is a retained obligation (K), not a pass.

**E. B3 — the first native Windows full gate since P06.** *Attempt 1* `2026-12-19_151119_full_d847` on `6e9f19ee`: 55 of 56 journeys, then the pytest stage stalled for its whole limit: the main thread inside `DirectoryWatch.stop()` of the gate's own staging census (`CloseHandle`), the watcher thread in a synchronous `ReadDirectoryChangesW` (the faulthandler dump is in that run's `logs/pytest.log`). `CancelIoEx` cancels only a read pending at that moment; asked while the watcher was between two reads it found none, the watcher then issued a read nothing would end, and closing the handle under it blocked for good. A rare timing race of the gate, absent from `e5dc`, not a defect of the application and not caused by B1. Corrected (`e182958770da1c777c342aa39e97353b5a138229`, tree `5a5550a106512db263a428a26b7b1f20490a2b27`): `stop()` asks again every 50 ms until the watcher has ended (at most 10 s) and never closes a handle a watcher is still blocked in. `test_a_directory_watch_that_is_stopped_between_two_reads_still_ends` holds the watcher between two reads and stops the watch in the gap: red with the old `stop()` (it fails after its 30 s wait), green with the new one; the whole module then passed (`focused` `…170507_focused_b7ae`, 353 passed).
*Attempt 2* `2026-12-19_171217_full_4b26` on `e182958` (the foreground, tree unchanged during the run, exit status 1): **FAIL on `tts.kokoro-local` alone.** 16,761 tests collected in 330 of 330 modules (`e5dc`: 16,714), **16,114 passed, 647 skipped (each within its rule, the same as `e5dc`), 0 failed**, pytest 1 h 08 min; **55 of 56 journeys**; **267 of 267 required entries mapped and satisfied**; `inventory`, `coverage-inventory`, `self-tests`, `deps`, `docs`, `docnames`, `config`, `cleanup`, `partition` and `tree` PASS; `visual-baselines` NOT RUN (0 approved, 89 candidates: the owner's); the three qualification scenarios stayed pending in that run (F). The one FAIL has the same reason and the same two failed checks ("the run ended", "one MP3") as `e5dc`: `IndexError: list index out of range`, the application's log naming `EngineBusy ... (Permission denied)` on the Medium-created `engine.lock` (16.73 D). 47 more tests than P06, all passing. Four non-critical error-mode drifts were repaired at a test boundary, as the gate records.

**F. The carried qualifications.** *`close-during-work`:* **PASS** `2026-12-19_182704_qualification_d8ca` on `e182958` (9 checks, 5 runs; the last earlier PASS was `…082800_qualification_356c` on `8f043cfa`).
*`edge-low-memory`* (live Edge under `--network online-edge`): attempt 1 `…182748_qualification_0704` **FAILED all six runs in half a second**: `qualification/panel_run.py`, the child that runs the real TTS panel and watches it, replaced `gui.convert_with_edge_engine`, a name that left the panel for `act.features.tts.dispatch` in the P06-F split, so every run died with an `AttributeError` before a request was sent (no qualification had run since the split). Corrected (`4addf403423bf7d16a5ef7d4090b92bcf5509d7c`, tree `47742c4e65a7c51bd61d252bdb91cc8b0f05ff77`) with `test_the_edge_qualification_child_replaces_only_names_the_application_still_has` (red: it names `act.features.tts.panel.convert_with_edge_engine`; green). Attempt 2 `…183001_qualification_88bd` on `4addf40`: **59 of 61 checks PASS** (eight files, then a folder of six, narrated by live Edge with every request answered, every published MP3 whole, Cancel during synthesis and during finalization, Pause then Cancel, the low-memory run under a real per-process limit, containment), **2 FAIL**: "overlap-8: eight files were really in flight at once" (peak 3) and "folder-mixed: the folder's files ran side by side" (peak 1). The cause is read in the run's own log: the application's memory governor held the pool to 3 and to 1 worker ("Worker limit: memory (8.1 GB free, 7.8 GB kept for Windows and other programs...)", free physical memory was 8.1 and 7.9 GB on a computer that keeps a quarter of its memory in reserve); it needs about 8.3 GB or more free at the start of the run. That is the product behaving as designed on a desktop with 23 GB in use, **not a regression and not a weakened check**: the checks stand unchanged, the qualification is **not passed, and stays owed** on this computer with more free memory (K). One more attempt was considered at 02:40 and not made: free memory was 8.2 GB, below what the run needs, and each attempt sends a few hundred live requests.
*`m4b-scaling`* (about 2 h 45 min each, the last of three): attempt 1 `…183805_qualification_4d70` (on `4addf40`) ended after 2 h 13 min in an uncaught `FileNotFoundError` in its first Cancel case: since the v0.8.2 application closeout a cancelled run that kept nothing removes its own empty run folder, and the harness's `common.remove_outputs` asked `rmtree` to delete it. Corrected (`bbe100aa32fe467b29cf0a766872e694ceef4c6d`, tree `599650aac3b24e59dde9c048f16d5fe50745ca77`; `test_a_scaling_run_whose_folder_the_application_gave_back_is_removed_without_error`, red with the same exception). Attempt 2 `…205522_qualification_f90a` (on `bbe100a`) made all 207 runs and failed 15 of 90 checks: 12 from one cause (the encoder kill never fired: since P06-D the Converter decodes every produced file once more to measure it, `bench_run.classify` counted that pass as an audio pass, so the 50th "audio pass" was a measurement that had already ended, `killed []`) and the three T5 checks below. Corrected (`c704386327dc5a1b596054bdb46fb520c090dac6`, tree `afeb495ed9599f748ede5e830f869bedd332e1a4`; `test_the_benchmark_tells_a_measurement_pass_from_an_audio_pass`, red with the old classifier). Attempt 3 `…234214_qualification_afaf` (on `c704386`, 2 h 49 min): **79 of the 79 required checks present, 76 PASS, 3 FAIL**; every other check stands: T1 2.43x wall and 2.42x CPU on the 6 h 48 min book (need 2.0x), T1b 2.85x and 4.06x on the 1,000-chapter book (need 1.8x and 2.0x), T2 (15), T3 (6), T4 (9) and T5 on two of the three books, T6 (83 continuous runs, worst heartbeat p99 0.015 s against 0.25 s), T7 (Cancel settled in 0.31 s and 0.74 s, limit 2.0 s, nothing alive, nothing left), T8 (**30 of 30 outputs byte-equal to the pinned production references**, so the P04 and P06-D refactors did not change a produced byte), the encoder and decoder faults with Retry Failed, Pause and Resume, and containment (the owner's Downloads tree unchanged).
*The three T5 FAILs* (the 12 h 24 min book, all three of its one-decode runs): "the seeking route's own runs staged different media peaks [69479281, 69479282]: not an exact figure". T5 compares what the application stages with no allowance, so two identical seeking runs one byte apart make it refuse. The peak's composition shows a 470-byte file beside the two 34.7 MB chapter files; a measured ordinary decode of a 34.6 MB MP3 with the Converter's own command (`decoded_length_argv`, the P06-D length check) writes an FFmpeg `-progress` record of 470 to 629 bytes that varies from identical run to identical run (629, 629, 629, 629, 470, 628 bytes), so that record, staged as media, is the source of the jitter (the same book failed the same check, by two bytes the other way, in attempt 2). Nothing was changed: the budgets are the owner's, `qualify.py`'s own header states the cost of the literal comparison ("such a result is a FAIL of this scenario and is reported as one, never run again until it passes"), and the cause is a deliberate P06-D design (a progress record in a file of its own). Attempts 2 and 3 were each run for a fixture defect found in the previous one, not to obtain a pass; all three are reported. **`m4b-scaling` is therefore FAIL on T5 of one book, with every other check and the byte-equality of every output holding:** the owner decides whether the exactness stays, tolerates FFmpeg's progress record, or the Converter stages it where the census does not count it (K).

**G. Defects and findings.** *Corrected, all in the verification infrastructure and each with a red-then-green control (none in application behaviour beyond B1):* (1) the staging census's `DirectoryWatch.stop()` race (E); (2) the edge qualification child's stale wrap target (F); (3) `remove_outputs` crashing on a folder the application already gave back (F); (4) the benchmark counting the P06-D measurement as an audio pass (F). *Flagged for the owner, not touched (Minor and Suggestion):* **Minor** T5's exactness is fragile for the 12-hour book because of FFmpeg's progress record (F); **Minor** Kokoro's own start-check failure still says "download did not complete" (F2 was named for OmniVoice); **Suggestion** `figure_text` now prefixes "at least" too, so an existing "at least" figure reads "at least ..." where it read bare: truthful, but a visible wording change on every platform; **Suggestion** `edge-low-memory`'s first two checks depend on free physical memory and the scenario declares no precondition for it (a quarter of the memory is the application's reserve: a `preflight` that says "needs about 8.5 GB free" would make the BLOCKED case honest); **Suggestion** the ordinary-integrity journeys write the user's common-dialog history, so an owner-run ordinary acceptance should be a conscious act (P09). **Critical:** none found in the application.

**H. Q1 to Q3: disposition and successor evidence.** *Q1:* unchanged, as decided: the journey, its applicability, the locks, the containment and its FAIL are preserved (full gate `4b26` repeats `e5dc`'s failure exactly); the ordinary-integrity evidence planning asked for is in D: the same tool path at Medium integrity narrates with Kokoro (journey PASS, a recognisable passage) and with live Edge, and the other 55 journeys pass restricted. The disposition remains the owner's, after planning's review. *Q2:* option A implemented (C); the one unresolved census entry is now `redefined-by-owner-decision` and nothing is unresolved; verified by the unit pins, the lock guard on both platforms, the mutation set and the gates; a real fresh install under the new wording is P09-C's. *Q3:* `omnivoice_p1.py` and `test_real_clone_proof` are untouched; the successor evidence through the app's narration path exists for Kokoro (ordinary) and live Edge and is **owed for OmniVoice** (D). The six reference WAVs and the deferred previews are untouched.

**I. Preserved.** The 15 protected references and `feature/p07-developer-experience`; the P06 verdicts and `e5dc`; every D-90-1 mechanism; 270 unique features, 267 release-required; `verification.json`, every gate budget, threshold and count, `env/pyproject.toml`, `env/uv.lock`, `env/projects/*` and every engine lock; Smart App Control, integrity labels and containment; the app's byte budget, per-file size and SHA-256, consent and uv architecture; the six OmniVoice references and previews; the owner's 17 deletions, `.gitignore` edit, `scripts/`, `files/plans/archived-plans/`, `files/run-temp/` (22 status lines throughout); no deleted plan was restored and `doc-links` was not changed. No new checkout or worktree, no package, engine or model acquisition, no preview, no live Edge beyond the authorized scenarios.

**J. Limits and operational deviations.** OmniVoice was not narrated (resources); `edge-low-memory` and `m4b-scaling` are not PASS (F); the visual baselines were not compared (the owner's); only Windows ran, so macOS confirmation of B1 and of the verification corrections (all Windows-only or platform-neutral) is owed in P08-C; the recogniser reading is an objective proxy, not listening; the ordinary runs wrote 61 dialog-history values (D); a first `changed` run on an uncommitted tree failed on the packager's own refusal (C); one `--audit-scratch` was stopped by task id after it did not finish (it scans 114 earlier folders); the harness moves a foreground command to the background after ten minutes (the gate runs themselves finished; each was held to its result). Scratch removed at the end, each by its exact path after its owner record named my run and its process was gone: seven gate scratch folders (17 GB; the two full-gate ones 8.6 GB each), the m4b fixture cache (567 MB, created by these runs), the ordinary runner's work folders (518 MB) and my pytest basetemps; the ignored evidence (`files/dev-work/p08b/evidence/` and the gate's `outputs/`) is kept.

**K. Remaining obligations (for P08-C to P09, none begun).** (1) **OmniVoice narration** through the application, SAC enforce, Male 2 and one more approved voice, when at least 8 GB of commit headroom is free and no OmniVoice worker runs (`env/.venv/Scripts/python.exe -B files/dev-work/p08b/tools/ordinary.py --name omni --only p08b.omnivoice-real`, ignored tooling kept for it); P09-C's fresh copy is the other place to observe Smart App Control. (2) **`edge-low-memory`** on a computer with about 9 GB or more of free physical memory (`verify.py --mode qualification --scenario edge-low-memory --network online-edge`); no other check of it fails. (3) **`m4b-scaling`'s T5 on the 12 h 24 min book:** the owner's decision on the exactness (G); the rest of the scenario passes. (4) Q1's disposition after planning's review; the six previews; the owner's listening and visual acceptance (P09); `macos-native-dialogs`, `macos-kx10`, `macos-visual` and macOS confirmation (P08-C); the manifest qualification (Q8). (5) The progress figures stay 80% and 20% until planning reviews P08-B.

**L. Verification map.** Gate runs, all in the foreground on committed candidates with the tree unchanged: `focused` `…125810_focused_387d`, `regression --component tts` `…130256_regression_4e8b`, `focused` `…170507_focused_b7ae`; full gates `…151119_full_d847` (FAIL, the watch race) and `…171217_full_4b26` (FAIL, the restricted journey alone); qualifications `…182704_qualification_d8ca` (PASS), `…182748_qualification_0704`, `…183001_qualification_88bd`, `…183805_qualification_4d70`, `…205522_qualification_f90a`, `…234214_qualification_afaf` (FAIL, as in F). The ordinary-integrity runs are `files/dev-work/p08b/evidence/{smoke1,tools1,tts-lifecycle,engines1,engines2}` (39 scenario results, all PASS) and the readings `headroom.jsonl` and `fgwatch.jsonl`. The commits are `6e9f19ee`, `e182958`, `4addf40`, `bbe100a` and `c704386`, then the documents. Final tree and documents: `quick` `2026-12-20_025518_quick_a820` with the documents in the working tree (every check PASS but `doc-links`, which fails on the owner's two deleted plans alone: an independent resolver finds 0 broken links among the 24 relative links of the edited documents against the committed tree and the same 18 unresolved occurrences, all in `Changelog.md`, in the working tree), and, on the committed documents, `changed --base 145ef97c` `2026-12-20_025601_changed_8cd1`: **4,334 passed, 222 skipped within rule, 0 failed** (417 scope items executed, tree unchanged), FAIL on `doc-links` alone for the same reason.

### 16.76 Next action — STOP for independent review of P08-B

STOP for planning's independent review of P08-B (not self-accepted). Overall accepted progress stays 80% and P08 stays 20% until reviewed. P08-C to P08-E and P09 are not begun, and nothing is merged, tagged or released. Recommended next, once planning has reviewed P08-B: the owner's decision on Q1's disposition and on `m4b-scaling`'s T5; then P08-C (macOS native acceptance and the owed macOS confirmation), with the OmniVoice narration and the `edge-low-memory` qualification re-run on a quieter computer as soon as one has the memory.

### 16.77 P08-C outcome — native macOS acceptance and coordinated Windows verification (macOS part DONE 2026-12-21, HOME-MacOS, Claude Code; the HOME-PC part is NOT RUN)

Claude Code (Sonnet 5.5, `claude-sonnet-5-5`; the session's own `/effort` command reported `xhigh` and the harness setting reads 30, which names no level: recorded as found and not reconciled, as in 16.71; the assignment recommended High) on HOME-MacOS (Apple M4 Pro, macOS 27.0.1, 24 GiB, native arm64 interpreter), the **primary coordinator** of P08-C, branch `feature/p08-compatibility-regression` from `3f71a86d` (tree `98b89929…`), canonical checkout only, no extra checkout or worktree, no sub-agent. HOME-PC's session (`claude-sonnet-5-5`, reasoning-effort setting 30, no named level, by its own report) is the coordinated Windows session.
Used: the shell and file tools; the skills `superpowers:executing-plans` and `superpowers:test-driven-development`; the harness's cross-session messaging (`ListAgents`, `SendMessage`) and its tool loader. No MCP connector was used (the GitHub MCP server failed to connect at the start and was not needed); nothing was installed, authenticated or configured; no external agent-memory write.
Not self-accepted: overall accepted progress stays 80% and P08 stays 40% (P08-A and P08-B accepted with qualifications) until planning reviews this. **P08-C is completed only in its macOS part:** the coordinated Windows work (C4, C5) has not run, because the HOME-PC session, correctly, would not start delegated work on a peer message until its own owner confirmed the delegation, and its machine was below the memory floors (C). The owner's decision on the macOS skip rules (F) is also open.

**A. Recorded from the owner (the P08-C assignment).** *Q1:* a narrowly scoped conditional release exception for the restricted Windows Kokoro journey, as a release disposition and not a verification verdict: the journey, the actual FAIL and the full-gate FAIL `4b26`, all historical verdicts, the engine locks, ownership and containment, and Windows' security settings are preserved; the journey is not suppressed, skipped, relabelled or removed; the exception is never represented as a successful restricted run; ordinary Windows Kokoro operation stays verified, and **final ordinary-integrity Kokoro narration from the extracted P09 release candidate is mandatory before release acceptance**; it waives no unrelated failure. *Q2:* option A stays controlling; the estimate aggregation issue is corrected (D). *Q3:* supported native application narration evidence first; the stale `omnivoice_p1.py` and `test_real_clone_proof` are not retired or retargeted here. *T5:* a bounded correction of **proven** FFmpeg progress-record variability, retaining complete staging measurements and the media protections, with no arbitrary tolerance, no blanket diagnostic exclusion, no removal of genuine media, no suppression of a genuine storage regression and no retrospective conversion of a historical FAIL (I). *Narration:* bounded offline Kokoro and OmniVoice (installed) and live Edge on macOS; P08-B's Windows authorization (offline narration, live Edge, `edge-low-memory`) remains; no package, engine or model acquisition and no preview. *Standing coordination authorization:* the HOME-PC and HOME-MacOS sessions may message each other and coordinate one assignment; HOME-MacOS is the primary coordinator (`AGENTS.md` 9b, B).

**B. Baseline (C0).** HOME-MacOS: `3f71a86d198ae27d396d9b322380e8db1512a5d6`, tree `98b89929a4dcbb5f7ee26bf5acc52b7bbb66ca34`, created locally from `origin/feature/p08-compatibility-regression` (the checkout had been on the P07 branch, one commit behind its remote; `d654fe6d` and `5d56c67e` are ancestors); owner-local state exactly as P08-B records for this Mac (nine deleted tracked files; untracked `scripts/`, `files/plans/archived-plans/`, `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, `files/run-temp/`), unchanged to the end. CPython 3.12.15, uv 0.13.10, Ruff 0.17.8, pytest 9.1.1 (equal to the pins in `env/pyproject.toml`); 505 GiB free; memory 60 to 63% free; no ACT, Python or FFmpeg process; `assess_engine()` for OmniVoice `ready | ok` with the six references `ok`, Kokoro `ready`, torch not imported by these reads. HOME-PC, read-only, by its own report: the same `HEAD` and tree, 22 status lines as P08-B (17 deletions, the `.gitignore` edit, four untracked paths), the same three tool versions, Smart App Control enforce (`VerifiedAndReputablePolicyState` 1), newest Code Integrity event 2026-12-18 19:49, OmniVoice and Kokoro `ready`, no gate, qualification or Python process; **8.18 GB free physical memory and 5.56 GB of commit headroom**, with Docker Desktop and WSL, Chrome, the editor and Discord running: below the OmniVoice floor (8 GB commit) and the `edge-low-memory` need (about 9 GB free). The 15 protected references were not touched by anything here.

**C. Communication (assignment 3.1 to 3.3), as it actually worked.** `ListAgents` listed three peers of this session: HOME-PC's ACT session ("ACT v0.9.0 - Windows", a Remote Control session) and two sessions of another project (Novel-Tool, never contacted). The session's identity was **checked from the facts it returned and not from its name**: the same `HEAD` and tree, Windows build 26300, the same 17 deletions and four untracked paths, the same tool versions, SAC state and engine readiness P08-B recorded. `SendMessage` delivered; replies arrive as cross-session messages. **Limitations:** a send reports delivery and not that the peer read or accepted it; Remote Control alone provides no agent-to-agent messaging (the harness's `SendMessage` over `ListAgents` does); the peer runs in a prompting permission mode and **declined to start any delegated work until its own owner confirmed it in its own session** (right, and recorded as a limit and not a fault); it withholds computer, account and path names because the repository is public. Delegations sent (each naming assignment, checkpoint, machine, exact revision, authorized and prohibited work, evidence and report; the owner's authorization text was quoted verbatim for the owner to confirm): the read-only baseline (answered); **W1** read-only T5 provenance from the retained P08-B evidence and a controlled FFmpeg reproduction, **W2** HOME-PC owns the T5 correction (files `scaling/staging.py`, `qualify.py`, `bench_run.py`, `common.py` and the T5 and staging parts of `test_verification_gate_contract.py`), **W3** the OmniVoice narration, **W4** `edge-low-memory`, **W5** the final `m4b-scaling`; and the C1c Windows targeted checks on the published revision. **State at the end of this record: HOME-PC has run none of them** (it holds, its `HEAD` is still `3f71a86d`); the exact commands and preconditions are in 16.77 L. The write baton is held by HOME-MacOS; HOME-PC may push only when told "baton yours" with a base commit (`AGENTS.md` 9b).

**D. C1 — the shared corrections (commits `e339454b`, `836b5959`, `548f9f0d`; all pushed as plain fast-forwards).**
*C1a, the figure sum (`act.runtime.setup.protocol.add_figures`).* It took the weakest basis by order, so an estimate added to a ceiling read **"at most"** (the estimated part could be more) and a ceiling added to a floor read "at least" the two added. Now: exact and manifest parts stay exact; exact, manifest and ceiling parts stay a ceiling; **any estimate with nothing unsized or floored is an estimate** (a ceiling counts at its ceiling, so the estimate errs toward more); any unknown part or floor makes the known parts (estimates included, **as the unknown-part rule has always been and is unchanged**) a floor, and a ceiling adds nothing to a floor; nothing known is unknown. The order of parts never matters. The callers were read first: `Plan.total` is the only one; **consent bytes, the acquisition fingerprint, the app's byte budget and the disk check read the units' own figures and the disk and temporary totals (whose parts are never ceilings or floors), not this claim**, and a test on a real plan that mixes Kokoro's install estimate with OmniVoice's repair ceiling pins that (the total reads "about", the consent's bytes equal the units' sum, the fingerprint is the same whatever the total's claim, `acq.budget.limit == consent.download_bytes`). The repair note now says the figure is **an estimated ceiling**: the estimated size of all the locked packages, the most the repair could need, **not a guaranteed limit on what uv transfers, which the app neither counts nor stops**; its basis and bytes are unchanged. Tests: seven new aggregation tests (exact plus exact, exact plus estimate, estimate plus ceiling, estimate plus floor, compatible and incompatible directional bounds, unknown, and a property test over every combination of up to three of the six kinds in every order), two for the repair wording and the mixed plan, one existing pin changed on purpose (estimate plus ceiling used to assert the defect). **Red then green:** the four tests that pin the defect failed on the old function for the right reason, and the mixed-plan test failed with the old function reapplied from a saved patch (no stash) and passed after, the file restored byte for byte (hash-checked).
*C1b, Kokoro's start check.* `engine_env.Result` already says `installed=True` when only the engine's own check failed or could not finish; the acquisition ignored it, so the person read "The download did not complete: …installed but did not prove to work". It now raises `StartCheckFailed` (a subclass of `AcquisitionError`), the report names the stage, and the person reads "The files are in place, but the start check did not pass: …", the wording OmniVoice has had since P08-B; a failed install still reads as a download that did not complete (three-case test, red for the two installed cases). Acquisition, recovery and what is fetched are unchanged.
*C1c, on macOS.* Ruff 0.17.8 "All checks passed!", its 638 files equal the 638 tracked Python files; `inventory.py check` 0 problems, 270 features; `focused` `2026-12-21_210530_focused_41ee` on `548f9f0d` (38 modules: the setup, planner, lifecycle, acquisition, OmniVoice, Kokoro, lock, release-installer and repository-contract tests): **2,436 collected, 2,385 passed, 51 skipped within rule, 0 failed**; the repository-contract, release-packaging and privacy modules that read `AGENTS.md` (361 tests) pass. Natively on this Mac, the OmniVoice package-size disclosure (a read-only plan): 86 packages all sized by the lock (246,737,206 bytes, none from the measured table), basis `approximate`, "Total download: about 3.5 GB" with the 3,267,467,171-byte model, and the uv note present. **Not run: the Windows C1c checks** (C).

**E. C2 and C2a — native macOS acceptance by use, and the three engines.** The six tools were exercised through the application's own entrypoints by the gate's native journeys (the real application process, its in-process Tk driver, real FFmpeg, representative assignment-owned inputs, the pinned media oracle), in the full gate (F): Cover Image (letterbox, crop, a corrupt image, the replace confirmation), MP3 Tool (write ID3 then combine, typed values surviving the first import, an unreadable track), M4B Maker (chapters, tags and artwork byte for byte, an unreadable track, the wheel over a long book), M4B Converter (split by chapter, whole book with replaced metadata, a corrupt source, Cancel during an encode), M4B Metadata Editor (save then clear, a declined confirmation, an unreadable file), TTS (direct file, folder, Pause at a file boundary, Cancel in flight, a service failure then Retry Failed, a PDF without text), the launcher (six tools at three sizes, settings across a relaunch, switching tools during work) and closing during work for every tool; **48 of the 49 applicable journeys PASS** (F). The Converter's seeking-only operation (D11c), the source-tail, strict-decoding and decoded-length protections, and the series semantics are held by their own test modules in the same gate (0 failed). *Native narration, through the real TTS panel with the engine and voice read back before Start, one click on Start, one MP3 published and decoded by the pinned FFmpeg, runtime data and the owner's default outputs unchanged, no dialog-history value added, a sampler of the application's process group counting non-loopback sockets twice a second* (ignored runner `files/dev-work/p08c/tools/narration.py`, evidence `files/dev-work/p08c/evidence/narration/`):

| Engine and voice | Run | Elapsed (Start to SUCCEEDED) | Output | Network |
|---|---|---|---|---|
| Kokoro, "Kokoro Female (Default) - Heart (en-US)", offline | `k1` | 6.74 s | 5.29 s decoded = container, 24 kHz, 160 kbit/s, RMS 0.0448, SHA-256 `eb222eb4…` | 13 samples, 0 non-loopback |
| OmniVoice, "OmniVoice - Male 2", installed engine, offline | `o1`, `o2` | 22.97 s, 18.42 s | 5.87 s decoded = container, 24 kHz, 160 kbit/s, RMS 0.0883, SHA-256 `b93218dc…` in **both** runs (the app's fixed per-chunk seeds) | 43 and 34 samples, 0 non-loopback |
| Edge, "Edge Male - Steffan (en-US)", live | `e1` | 3.85 s | 5.55 s decoded = container, 160 kbit/s, RMS 0.0971, SHA-256 `285fda93…` | 8 samples, **6 of them on port 443** |

The OmniVoice run's own panel log (`o2`): "OmniVoice device: the Mac's GPU (MPS, float32) (the default)", "running on the Mac's GPU: Apple M4 Pro GPU (MPS), float32 (model 1.25 s, clone prompt cache in 0.0 s)", chunk 1 of 2.7 s of audio in 6.88 s and chunk 2 of 2.47 s in 6.545 s, "peak -5.20 dBFS", and the published file. **This is the supported application-based Q3 replacement evidence for macOS: one approved voice (Male 2), so it does not show that all six OmniVoice voices run; the six references, their transcripts and hashes were not touched; no preview was generated; the stale `omnivoice_p1.py` was not executed or retargeted and `test_real_clone_proof` was not retired.** Edge's live reach doubles as the positive control that the sampler sees network traffic. A fourth scenario, an offline relaunch (`r1`: two launches, 20 voices each, **Steffan the default**, Edge, Kokoro and OmniVoice voices listed, no non-loopback connection, both exits clean with status 0, no window or process left), mirrors P08-B's. The owner's listening and visual approval stay owed (P09).

**F. C3 — the first native macOS full gate since P06 (FAIL, for two reasons that were not application defects; one fixed, one the owner's).** `2026-12-21_212054_full_b2eb` on `548f9f0d` (tree `d7ac1654…`, unchanged during the run, 3,965 s, in the background with SIGINT at its default, which was checked first): **16,779 collected and executed, 16,299 passed, 0 failed, 0 errors, 480 skipped**; 56 journeys registered: **48 PASS, 1 FAIL, 7 not applicable** (the P06 baseline `0bd7`: 16,717 collected, 16,241 passed, 476 skipped, 49 of 49 applicable journeys, the same 7 not applicable); 267 of 267 required entries mapped, 265 satisfied (the two unsatisfied, `ACT.SETUP.FIRST-RUN` and `ACT.SETUP.FIRST-RUN.CANCEL`, depend on the failed journey); `partition`, `deps`, `docs`, `docnames`, `config`, `cleanup`, `inventory`, `coverage-inventory`, `self-tests` and `tree` PASS; `visual-baselines` NOT RUN (0 approved, 88 candidates: the owner's). **Differences from the P06 baseline, explained by the node ids:** +79 collected and −17 removed (net +62): `test_execution_plan` +40 and −17, `test_omnivoice_setup` +9, `test_optional_tts_setup` +9, `test_uv_provisioning` +6, the gate-contract module +4, `test_optional_setup_acquisition` +3 and ten more in five modules (the work of P07 and P08-B and this assignment's twelve new tests; the complete node-id difference is kept in `files/dev-work/p08c/evidence/collection-diff-0bd7-b2eb.json`); +58 passed; **+4 skipped, which is the failing check below**; 0 failed both times; the journey and feature differences are the one failure below.
*Failure 1, the application is right and the pin was stale (corrected).* `setup.first-run-choices-and-cancel` held the first-run window to "OmniVoice — Six Cloned Voices (up to 3.5 GB)"; since P08-B's Q2 option A the window says **"up to about 3.5 GB"**. The number is the one the owner approved in P4C (246.7 MB of locked packages plus the 3.27 GB model); only the word "about" is new. The macOS roster helper (`helpers/first_run_journey.py`: "a change to an estimate is a deliberate edit here, with the owner's approval"; Q2 option A is that approval of the wording), the journey's check label, the helper's unit-test fixtures and the real-Tk wrap-margin test's estimates now carry it, and a new test makes the old exact wording a finding, so the journey judges the word as well as the number (commit `ba85c8e4`, fixture only, no application code). **Red then green** (three tests red against the stale helper). **The journey passes natively: 44 checks, 0 failed** (`files/dev-work/p08c/evidence/journey-first-run/`); `changed --base 548f9f0d` `2026-12-21_223012_changed_ef76` on `ba85c8e4`: 1,981 collected, 1,840 passed, 141 skipped, **0 failed**, `doc-links` PASS, 35 of 35 scope items. P08-B could not have seen this: the roster is judged only by the macOS journey.
*Failure 2, four skips the policy does not name (open; the owner's).* `test_the_benchmark_tells_a_measurement_pass_from_an_audio_pass`, `test_a_scaling_run_whose_folder_the_application_gave_back_is_removed_without_error`, `test_a_directory_watch_that_is_stopped_between_two_reads_still_ends` and `test_the_edge_qualification_child_replaces_only_names_the_application_still_has` are the four Windows-only tests P08-B added; each is marked `WINDOWS_ONLY` ("Windows behaviour") and skips on macOS, which is correct, but the macOS rule `windows-gate-harness` in `verification.json` (104 node ids, `max` 104) lists none of them, so the gate calls them unexpected skips and `skips` FAILs (the same four fail it in `ef76`). The fix is exact and small (the four node ids, `max` 108, a pinned-guard update) **but it is a change to canonical verification policy, which the assignment forbids "to obtain a PASS" and `Decisions.md` §2 E item 2 forbids as a ceiling raised in a verification-only checkpoint, so it was not made** (the permission classifier also declined an attempt, and no other route was taken). The owner decides (Decisions Q18); the T5 correction adds more Windows-only tests that will need the same decision. **The macOS full gate is therefore a recorded FAIL; with the pins corrected, its only remaining failing check is `skips`.** It was not rerun (a second full gate would repeat the same finding; `AGENTS.md` §5); if the owner authorizes the rule edit, one full gate on the final revision is the way to a PASS.

**G. C3a — the macOS qualifications, rerun because the retained evidence predates P05, P06 and P08** (macos-native-dialogs, macos-kx10 and macos-visual last passed on 2026-12-12 at `205d2043` on the P04 candidate; macos-close-during-work on 2026-12-18 at `6ddc6ec`). All on `548f9f0d`, tree unchanged, process ownership clean: `macos-native-dialogs` `2026-12-21_211649_qualification_b695` **PASS, 133 checks, 5 runs**; `macos-kx10` `…211719_qualification_5035` **PASS, 31 checks, 1 run**; `macos-visual` `…211733_qualification_a38c` **PASS, 186 checks, 10 runs** (automated screenshots: **not** the owner's visual approval); `macos-close-during-work` `…211944_qualification_b42e` **PASS, 11 checks, 7 runs**. The counts equal the retained runs'. D11b (no cross-process macOS temporary-work-area recovery of unverifiable material) and D11c (the macOS Converter is seeking-only) were preserved and not reopened.

**H. C4, Windows — NOT RUN.** *C4a, the OmniVoice narration:* not started; HOME-PC's headroom was 5.56 GB against the 8 GB floor and its owner had not confirmed the delegation; **SAC observed against OmniVoice's torch remains not observed since P08-A's import-only load**; Q3's Windows replacement evidence and Q4 stay owed. *C4b, `edge-low-memory`:* not started (8.18 GB free against about 9 GB; the historical 59 of 61, `…183001_qualification_88bd`, stands, and the governor and the checks are unchanged). *C4c, Q1:* recorded in Decisions; the restricted journey was not rerun, as the assignment says.

**I. C5, the T5 correction — provenance read from source; implementation, tests and the Windows qualification NOT done (owned by HOME-PC, W1 and W2).** What the source establishes (a static reading of this checkout, **not** retained-evidence provenance, which HOME-PC's W1 owes): `act.features.m4b_converter.processing.decoded_seconds` makes the length measurement's progress record with `output_paths.temporary_sibling(path, suffix=".progress")` (an owned `.act-tmp-` file beside the output) and FFmpeg itself writes it through `-progress <file>`; the staging census (`scaling/staging.py`) calls a file diagnostics only when a run handed it to a child as that child's output sink (`diagnostics_sink`, by volume identity, never by name), and this file is never a child's stdout or stderr, so **the census counts it as media**. That is consistent with FFmpeg's `-progress` blocks of about 157 bytes each, one per stats period (0.5 s by default) and one at the end, so the file's length would follow the number of blocks (timing) and the length of the last speed text: 470 bytes is three blocks and 629 four (P08-B measured 629, 629, 629, 629, 470 and 628). This is arithmetic on P08-B's recorded sizes, **not yet a measurement**; it would explain the one-byte difference of the two media peaks (69,479,281 and 69,479,282), and why T5, which compares the seeking route's runs for exact equality, refuses it. W1 owes the proof. No output byte, publication or cancellation behaviour is implicated (30 of 30 outputs byte-equal in P08-B). The correction wanted is a verification-side one: a third class in the census (a progress record, recognised by the harness seeing `-progress <path>` in a child it started, not by a name pattern), raw accounting kept for media, diagnostics and progress records, the compared media and staged-without-progress figures exact, and the progress record bounded by its own structure; negative controls for extra media, an unexpected file, unaccounted diagnostic growth, a misclassified file, missing measurements, a genuine output difference and invalid cancellation or publication. **None of it exists yet.** The tests of that harness skip on macOS ("the benchmark harness accounts through Windows Job Objects"), so only HOME-PC can run them.

**J. Defects found and corrected here.** One verification fixture (F, failure 1) and two application wordings (D, C1a and C1b); the figure aggregation is a presentation-semantics correction, not a change to what is consented, fetched or enforced. **No application defect was found by the native acceptance.** Flagged, not changed (Minor): `Plan` notes for the pre-venv estimate still say "These are the most each choice could cost" although its uv-managed units are estimates (`planner._assemble`, pinned by a test); the `verification.json` description of the macOS first-run map entry still says "up to 3.5 GB"; the `changed` plan reports `AGENTS.md` as "unmapped: no policy route", so an edit to it can be verified only by the modules that read it.

**K. Preserved.** The 15 protected references and `feature/p07-developer-experience`; 270 features, 267 release-required, the 37 reconciliation entries; `verification.json`, `coverage.json`, `env/pyproject.toml`, `env/uv.lock`, `env/projects/*` and every engine lock (empty diff against `3f71a86d`); every consent, budget and per-file size and SHA-256 control; the six OmniVoice references and previews; the owner's nine deletions, `scripts/`, `files/plans/archived-plans/`, `files/run-temp/` and the cleanup note (the same `git status` throughout); D11b, D11c, D-90-1's boundaries; the historical verdicts (`0bd7`, `e5dc`, `4b26`, `88bd`, `afaf`) as recorded. Scratch: the gate's scratch folders of this assignment's runs and my pytest base folders are removed after their records named this assignment's runs; the ignored evidence is kept (`files/dev-work/p08c/`).

**L. Remaining, and exactly what each needs.** (1) **The owner's confirmation in the HOME-PC session** of the P08-C delegation (the authorization text was sent for that purpose) **and free memory there** (Docker Desktop and WSL, browsers and the editor): at least 8 GB of commit headroom, preferably 10, for the OmniVoice narration, about 9 GB of free physical memory for `edge-low-memory`. (2) HOME-PC, in order: fast-forward to the published tip (`git merge --ff-only`), the C1c checks (Ruff, inventory, the 38-module focused gate), W1 (T5 provenance), W2 (the T5 design note, implementation, negative controls, a focused run of the changed module, `baton yours` push), W3 (`env\.venv\Scripts\python.exe -B files/dev-work/p08b/tools/ordinary.py --name omni --only p08b.omnivoice-real`), W4 (`verify.py --mode qualification --scenario edge-low-memory --network online-edge`), W5 (the complete `m4b-scaling` on the final T5 revision, about 2 h 50 min). (3) **The owner's decision on the macOS skip rules (Q18)**, then one macOS full gate on the final revision. (4) The owner's Q1 exception is recorded; the extracted-copy ordinary Kokoro narration is P09-C's. (5) Not begun, as instructed: P08-D (performance against the P01 baseline), P08-E (final regression and closeout), the manifest setup and repair qualification (Q8), P09 (packaging, extracted-copy validation, listening, visual approval, release).

**M. Verification map (macOS; all on committed candidates with the tree unchanged).** `focused` `2026-12-21_210530_focused_41ee` (`548f9f0d`); qualifications `…211649_qualification_b695`, `…211719_qualification_5035`, `…211733_qualification_a38c`, `…211944_qualification_b42e`; full gate `…212054_full_b2eb` (FAIL, F); `changed` `…223012_changed_ef76` (`ba85c8e4`; FAIL on `skips` alone); native runs `k1`, `o1`, `o2`, `e1`, `r1` and the first-run journey (`files/dev-work/p08c/evidence/`). The commits are `e339454b`, `836b5959`, `548f9f0d` and `ba85c8e4`, then the documents.

### 16.78 Next action — STOP for independent review of P08-C (macOS part), with the Windows part owed

STOP for planning's independent review of P08-C (not self-accepted); overall accepted progress stays 80% and P08 stays 40% until reviewed. **Not complete, and not claimed:** the Windows OmniVoice narration, `edge-low-memory`, the T5 correction and the final `m4b-scaling`, which need the owner in the HOME-PC session and a quieter computer (16.77 L), and the macOS full gate, which needs the owner's decision on four skip rules (Q18). P08-D, P08-E and P09 are not begun and nothing is merged, tagged or released.

### 16.79 P08-C closeout — the two shared corrections, the raw-total guard, Q18, the Windows record and the final macOS full gate (DONE 2026-12-22, HOME-MacOS primary, HOME-PC coordinated)

Claude Code. The HOME-MacOS session reported the model `claude-sonnet-5-5` on 2026-12-21 and reports `claude-sonnet-5-6` for this closeout; both are recorded as found. Used: the shell and file tools, the `superpowers:test-driven-development` skill, the harness's cross-session messaging, and one fresh-context agent that reviewed the diff read-only. No plugin or MCP server was installed or configured.

**Not self-accepted.** Overall accepted progress stays 80% and P08 stays 40% until planning reviews this record. This record replaces 16.78's next action and completes what 16.77 L left owed.

**A. Recorded from the owner (2026-12-22, the "Complete the Existing P08-C Assignment" direction).** Planning verified `f5ed3082` and `279de73b` and accepted, with qualifications: C1c, W1 (the T5 provenance), W2 (the bounded progress-record correction), W3 (the reported Windows OmniVoice narration), W4 and W5, keeping W5 `…c4fa` on `f5ed3082`. The owner authorized (1) the figure and disclosure corrections, including estimates presented as guaranteed lower bounds and the "most each choice could cost" wording, and (2) Q18. Planning asked that missing or inconsistent raw staging totals be refused, sampled zero included, and that the failed T5 smoke run be retained as a qualification with no tolerance and no broader exclusion.

**B. T5, the progress-record correction (W1 and W2; HOME-PC's commits, reviewed on HOME-MacOS).** A progress record is a file a child was handed as its `-progress` target (registered before the child starts), whose content is FFmpeg's `-progress` grammar (`scaling/progress_record.py`; a partial tail only as a prefix), and no larger than the blocks a child of that lifetime can write; size and content come from one read. Anything else is counted as media and listed as `progress_unproven`, which fails T5. Peaks are independent: genuine media, compared (media and diagnostics), progress bytes and records, raw total. T5 holds compared and media to the byte and the record count to the seeking route's. Commits `f5ed3082` (git tree `7eebef1d…`) and `279de73b` (one unused test constant; no harness change). On HOME-MacOS `changed --base 3431e3e7` `2026-12-22_000313_changed_a608` on `f5ed3082`: 702 collected, 590 passed, 112 skipped, 0 failed, FAIL on the six unnamed skips alone (F). HOME-PC's focused `2026-12-21_235340_focused_f7e4`: 724 passed, 0 skipped. **W1's identities (HOME-PC):** the retained P08-B runs `2026-12-19_234214_qualification_afaf` (head `c7043863`) and `…205522_qualification_f90a` (head `bbe100aa`), `T5:long12_24` 186, 187 and 190, whose media peaks exceeded the genuine 69,478,812 bytes by 469 or 470; a controlled run of the pinned FFmpeg 9.0.1 with the Converter's `decoded_length_argv` (56 three-block records of 466 to 470 bytes, mostly 470; two-block records 310 to 313), kept in HOME-PC's `files/dev-work/p08c/evidence/w1/`; and the real `decoded_seconds()` under the real census before the fix, which classed a 310-byte `.progress` record as media. The committed equivalent is `test_the_real_measurement_pass_leaves_a_proven_progress_record`.

**C. The Windows record (HOME-PC's reports; its evidence is ignored on HOME-PC and was not read from HOME-MacOS).**

| Item | Run | Tested | Result |
|---|---|---|---|
| C1c | `focused` `2026-12-21_232141_focused_d823` | `3431e3e7` | PASS: 38 modules, 2,433 cases, 2,317 passed, 116 skipped within policy, 0 failed; inventory 270; Ruff 0.17.8 passed (638 files) |
| W3 | `omni1`, `omni2` (scenario `p08b.omnivoice-real`, ordinary integrity; the runner's records say "not a gate verdict") | `3431e3e7` (the records name no commit; the reflog's timing places both there) | PASS 21/21 each |
| W4 | `edge-low-memory` `2026-12-21_231542_qualification_9feb` | `3431e3e7` | PASS: 61 checks, 6 runs, none failing |
| W5 | `m4b-scaling` `2026-12-22_000224_qualification_c4fa` | `f5ed3082` | PASS: 79 checks, 207 runs, none failing, 9,552.9 s; tree unchanged; no owned process left; 14,276 progress targets, 0 unproven |

W3, the retained OmniVoice evidence: the installed app-owned engine, voice "OmniVoice - Male 2" (`omnivoice-male-2`), its 8.885 s 44.1 kHz reference used whole, 32 steps, pipeline revision 1, no preview. Device as the application reported it (`omni2`; `omni1` did not capture the detail log): the GPU, NVIDIA GeForce RTX 5070 (model 1.71 s, clone prompt cache 0.0 s). Commit free, start to after: 8,288 to 8,679 MB and 8,440 to 8,521 MB; physical free 9,283 to 9,739 MB and 9,419 to 9,511 MB (above the 8 GB floor, below the preferred 10). Video memory of 12,227 MiB: before 1,792 and 1,821; highest sample 6,796 and 4,163; last 1,820 and 1,826. Output, identical in both: MP3, 24 kHz mono, 160 kbit/s, 7.56 s, 152,684 bytes, RMS 0.1001 (about -20.0 dBFS), peak 0.572, SHA-256 `7ec59d92edb899ca…`; the Windows recogniser read back 18 of 23 words. Elapsed: `omni1` 37.3 s for the scenario (27.6 s click to finished screenshot, an upper bound); `omni2` 14.5 s, the application's log Running to Finished 7.156 s, chunk synthesis 1.386 s. Smart App Control enforcing before and after both; Code Integrity 0 events in both windows (the log reaches back to 2026-12-06). No new dialog-history entry.

**D. The figure sum and the disclosure (commit `cd69d8a9`).** `add_figures` still counted an estimate into an "at least" whenever a part was unsized or floored (estimate 5 with floor 20 read "at least 25"; estimate 5 with an unknown read "at least 5"), and an estimate guarantees no least. Such a sum is now `partial-estimate`, read "about N plus an unknown amount", with every sized part's bytes, so the disk and temporary totals the disk check reads keep the bytes they had. The pre-venv note no longer says "the most each choice could cost": it says nothing is assumed to be on the computer and that figures marked "about" are estimates, not limits. A choice whose sized parts add to zero beside an unsized one no longer reads "nothing to download". Consent, the acquisition fingerprint, the byte budget, the disk check, per-file size and SHA-256, ownership and the locks are unchanged and pinned by tests. **Reach:** all nine roster voices have approved sizes, so no plan this version ships has an unsized part; and no window renders the plan's notes. Red then green. Six existing assertions expected the old result and were changed for that reason (in `test_optional_tts_setup.py`: the kinds-of-figure test, the estimate-and-floor test, one floor-and-ceiling line, the every-combination test, the unpinned-voice test and the pre-venv note).

**E. The raw staging totals.** Confirmed on the published judge before any change: with the 0.5 s sampler at 0, `staging_problems` accepted a raw total that was absent, `None`, 0, below the compared figure or 10^9, absent diagnostics, and every byte figure 0. The narrow guard `progress_record.totals_problems` requires all six peak figures as counts, bounds compared and total by their parts exactly (true of every reading by construction), refuses progress bytes in no file, and refuses no staged media in a run that published outputs. No tolerance and no exclusion. A portable test covers it on both platforms; the wiring is asserted inside an existing Windows test, so no skip id was added for it. **W5's PASS came from the judge without this guard.** HOME-PC then applied the published function to the 207 retained records: 207 checked, none refused, and its planted faults were refused. That re-judges the records; it is not a rerun. W5's code identity is `f5ed3082`'s and not the final revision's (`cd69d8a9` changed files inside it: the judge and the setup modules). No rerun was made: the guard can only add refusals over recorded figures, the census that measures is unchanged, and the Converter does not execute the changed setup code.

**F. Q18.** The six ids, confirmed as collected on macOS (no parametrization, each skipping as "Windows behaviour", each using a harness module that does not load on macOS: `winjob`, `common`, `staging`, `bench_run` and `qualify` all raise on `ctypes.WinDLL`): the three P08-B tests of the benchmark's measurement pass, the removed folder and the stopped directory watch, and the three T5 tests of counting records apart, the census's progress record and the real measurement pass. `windows-gate-harness` 104 to 110, pinned by a new test that also holds the portable grammar, totals and Edge instrumentation tests owed on macOS. The first-run journey's description in `verification.json` now states the current "up to about 3.5 GB". **Three ids from P08-B, not the four of 16.77** (which recorded four Windows-only tests and `max` 108, right when written): `f5ed3082` removed the Windows-only mark from the Edge instrumentation test, which needs nothing from Windows; it now runs and passes on macOS and is not excused.

**G. Review.** The fresh-context review found nothing Critical. Two Minor findings were fixed (the guard accepted progress bytes in no file; the inventory's setup contracts still said "upper bound"). One Important finding is **not changed and is the owner's**: the first-run window writes "(up to about 3.5 GB)" and "(up to about 518.1 MB)", and its welcome says "their exact downloads are shown for your review". "Up to" reads as a maximum on an estimate; both are the approved first-run wording, the journeys pin the first, and this direction treated it as current.

**H. Verification.** HOME-MacOS: Ruff 0.17.8 passed; `inventory.py check` 0 problems; `changed --base HEAD` `2026-12-22_080030_changed_c174` and, after the two review fixes, `…081219_changed_a9d3`, each PASS (2,708 collected, 2,544 passed, 164 skipped within policy, 0 failed). **The first full gate, on `cd69d8a9`, FAILED on one test:** `2026-12-22_082413_full_8888`: 16,789 collected, 16,306 passed, 1 failed, 482 skipped within policy; 49 journeys PASS and 7 not applicable; 267 of 267 features satisfied; no other check FAIL; the four macOS qualification obligations and the visual baselines NOT RUN, as that mode leaves them. The failing test, `test_guardian_loss_fails_closed_then_a_new_guardian_contains_the_next_program`, reported that the driver never wrote its `LOST` line. **Cause, in the test:** its driver read `o.child(first)` after the child had exited, and the owner removes a reaped child from its ledger, so the read could return nothing and the driver died with its stderr discarded. Reproduced in 4 of 150 runs as written and 5 of 5 with the read delayed (`AttributeError`), while the product's own `containment_held` reported the loss in 5 of 5: the loss detection and its evidence were correct. **Fix (test only, commit `35f8c0b8`):** the driver takes the record while the child runs and reads the same flag from it; 150 of 150 and 5 of 5 after, and a planted loss that marks no child still fails the test. **The full gate on the final revision `35f8c0b8`:** `2026-12-22_093541_full_68a7` **PASS**: 16,789 collected, 16,307 passed, 0 failed, 482 skipped within policy; 49 journeys PASS and 7 not applicable; 267 of 267 features satisfied; no check FAIL, the tree unchanged; NOT RUN by this mode: the four macOS qualification obligations and the visual baselines; release-pending: owner 20 features, qualification 6. **HOME-PC, on `cd69d8a9`:** HOME-PC reports Ruff passed (639 listed, 639 tracked) and `changed --base 279de73b` `2026-12-22_082508_changed_169a` **FAIL on `doc-links` alone**: six links in `Changelog.md` to two documents that are locally deleted on HOME-PC and present in the commit (Q17); 2,730 cases, 2,595 passed, 135 skipped within policy, 0 failed. NOT RUN there, as the mode leaves them pending: the two control journeys, the macOS platform, the `setup` and `tts` component regressions and the first-run force-quit test. A `focused` run `…083816_focused_ac2f` for the four C1c modules the selection left out passed (549, 0 skipped: 519 in those four and 30 in the gate's standing source-boundary test), so all 38 C1c modules have run on `cd69d8a9`. The six Q18 tests ran and passed on Windows. **Retained macOS evidence:** the four qualifications and the native narrations of `548f9f0d` stand: the later application changes are the setup disclosure's text and one basis of its sum, which none of those scenarios reads.

**I. Retained qualifications.** (1) **A variation of 1 to 3 bytes between identical runs in T5's compared figure.** HOME-PC's rehearsal `qualify.py --smoke --rehearse resources` of 2026-12-21 (`outputs/p08c-t5-smoke`, 827.1 s, status SMOKE, never a PASS; HEAD `3431e3e7` with the then-uncommitted T5 changes, code digest `bc535b59…` equal to W5's, so the same application and harness bytes as `f5ed3082`) failed `T5:scale100:tput-scale100-002` and `-003`: 107,129 against the seeking route's largest 107,128 (its runs read 107,127 and 107,128). The media peak (92,520) and the diagnostics peak (14,609) were the same in all four runs; only the sum of media and diagnostics **at one moment** differed (92,518 with 14,609; 92,520 with 14,608; 92,520 with 14,609 in the two failing runs). The mechanism is not established. HOME-PC first described this as FFmpeg's diagnostics text differing by 1 to 2 bytes and then corrected it; the direction of 2026-12-22 carried the first description. **W5 shows the variation too, outside what T5 compares** (HOME-PC, from the run records): none of its nine T5 comparisons met it (in `long6_48`, `long12_24` and `scale1000` each figure equals the seeking route's largest and the seeking runs agree), but 11 groups of runs with the same book, case, mode, route and media peak (`t2-above` and `stall`) differ in the compared figure by 1 to 3 bytes, for example 107,190, 107,191 and 107,193 (`scale100`, `t2-above`) and 423,709, 423,711 and 423,712 (`small20_9000`, `t2-above`). T5 has no allowance, nothing fixed the variation, and a later run can fail on it; it is outside the T5 authorization. (2) W5 judged without the totals guard (E). (3) W3's records name no commit and `omni1` no device line. (4) The restricted Windows Kokoro journey (Q1), the clone proof and previews (Q3) and the manifest qualification (Q8), unchanged. (5) The first-run "up to about" wording (G).

**J. Preserved and reconciled.** The sixteen protected references equal their recorded values (`ls-remote`); the six environment manifests and locks are unchanged since `3f71a86d`; 270 features, 267 release-required, 37 reconciliation entries (no entry, count or id changed; two contract sentences reworded); the Mac's owner-local state is the starting one (nine local deletions and four untracked entries). HOME-PC verified at `cd69d8a9` (tree `ae5037af…`; it ran nothing on `35f8c0b8`) and then fast-forwarded cleanly to `ca54a3b3` (tree `8a8f8794…`); it reports its owner-local state (one modified tracked file, 17 local deletions, four untracked entries, nothing staged) the same before and after, the six manifests and locks unchanged, inventory 0 problems with 270 features, and the same sixteen protected references. It checked this record's Windows statements against its evidence, not the Mac's results or the 267 and 37 counts. (Confirmed afterwards, 2026-12-22: HOME-PC read 270 features, 267 release-required IDs and 37 reconciliation entries in `coverage.json` at `0bd6a555`.) No merge, tag, release, dependency, security, model or legacy-proof change.

### 16.80 Next action — STOP for independent review of P08-C

Planning reviews 16.77 and 16.79. Owner's to decide: the first-run "up to about" wording (16.79 G). Not begun: P08-D (performance against the P01 baseline), P08-E, Q8 and P09.

### 16.81 P08-D outcome — coordinated native performance comparison (DONE 2026-12-22, HOME-PC primary, HOME-MacOS coordinated)

Claude Code. Both sessions report the model `claude-sonnet-5-6`; the assignment recommended Sonnet 5.5 and High effort. HOME-MacOS reports effort `xhigh`; HOME-PC's harness setting reads `effortLevel: high`. Recorded as found. No tracked application or verification file changed: P08-D is documents only.

**Not self-accepted.** Accepted progress is as planning set it in the P08-D assignment: overall 80%, P08 60%, **P08-C ACCEPTED WITH QUALIFICATIONS** (three of five checkpoints). P08-D awaits review. This record replaces 16.80's next action.

**A. Verdict.** No unintended product regression was found on either machine, and the absolute requirements hold by a wide margin. The two machines do not support the same claim: Windows has a predecessor for most measures; on macOS only warm launch has a comparable one and Kokoro an indicative one, so idle memory, preparation, responsiveness and cancellation there are present values within the absolute limits, not shown to be preserved (G). **One reproducible regression is established, has a known cause and stays open for the owner:** the M4B Converter's media throughput is lower than v0.8.2's because every output is now decoded once more to check its length (P06-D). E.

**B. Baselines and method.** `files/dev-work/v0.9.0-baseline/` holds three Windows measurement states, and they are not alike: P01-A (2026-12-02, v0.8.2 code, **owner's ACT running jobs**, 17 to 28% CPU); P01-B `pre-dc774c9` (12-03, same code, **idle**); and P01-B's in-place A/B, whose old arm is v0.8.2's code measured idle in the same window as its successor. Comparisons below use the idle states. P08-D repeated the same harnesses, adapted to the current paths (`env/`, `src/act`, the managed Python the `.bat` now uses, only this checkout's windows), with the Edge request left out and `settings.json` compared around each launch; the ignored copies are in `files/dev-work/p08d/harness/`. The three measured preparation tests, and every helper they use apart from imports, are the baseline revision's; the test harness's audit hooks are the same for the events these probes raise. P01 recorded **no media throughput**. The one predecessor with the same method is the v0.7.2 Phase 7B Converter qualification (2026-11-10, this PC, the same generated books and the same FFmpeg binary, `57c56e369d5b…`), published in the archived Phase 7A design record. macOS has **no P01 record**; its launch and Kokoro observations of 2026-11-29 are of v0.8.2 candidate `65c022c`, which differs from the release in 24 files under `scripts/` and in the launchers, 21 of them Python modules.

**Two faults in the historical record, found now.** (1) **P01's table (16.1) has the Cover and TTS preparation labels swapped:** `CP4MEASURE` is the TTS panel and `CP5MEASURE` the Cover panel. Its "Cover, 5,000 entries" is TTS 5,000, and its "TTS 2,341 + cancel" is Cover 2,341 with Cancel. So no Cover 5,000 case and no TTS preparation-cancel figure had ever existed; both are now measured as present values with no predecessor. Found by the HOME-MacOS session; HOME-PC had first copied P01's mapping and retracted it. (2) The baseline records do not say which tool the launched window started on, which affects launch time and memory.

**C. Windows (HOME-PC, AMD Ryzen 7 9800X3D, 31 GB, RTX 5070, CPython 3.12.15, FFmpeg 9.0.1, Smart App Control enforcing, `0bd6a555`).** Median (worst).

| Measure | P01 idle (`pre-dc774c9`; A/B old arm) | Now | Class |
|---|---|---|---|
| Warm launch to window | 1.127 s (rounds 2-3: 1.127, 1.072) | 1.073 (1.093) s, 9 rounds, range 1.046-1.093 | B: preserved |
| First launch of the session (one reading) | 4.33 s | 5.86 s | C: one reading each, disk and scanner state unknown |
| GUI idle working set / private | 47.0 / 28.8 MB | 42.7 / 26.4 MB, 10 rounds, private 26.3-26.6 | B: preserved; lower, but not claimed as a gain (start tool not recorded) |
| Kokoro cold file | 23.7 (28.3) s; A/B old 26.2 s | 25.45 (25.89) s | B: preserved |
| Kokoro warm RTF | 0.0847; **A/B old 0.0939** | 0.0937 (0.0948); rounds 0.0948, 0.0937, 0.0929 | B: preserved within observed variability (F) |
| Kokoro worker idle private | 3,486 MB; A/B old 3,473-3,485 | 3,484 MB | B: preserved |
| Edge narration RTF | 0.0262 | **Not measured:** no live Edge request is authorized for P08-D | D |
| OmniVoice | none (P01 recorded none) | retained P08-C: 7.156 s run to finished for 7.56 s of audio | D |

The Kokoro input is byte-identical to the baseline's (SHA-256 `391c46682d397bcb…`, 2,531 characters) and every output is 142.2 s and 2,844,524 bytes, as then. The Kokoro lock's names and versions are unchanged. The worker and engine modules differ by renames, the removal of Chatterbox, start-up path set-up and one added readiness refusal; the synthesis itself is unchanged. The settings file was byte-identical after each of the 10 launches.

*Preparation and cancellation.* Press ms and largest Tk gap ms, median (worst), 3 runs (13-book: 9 per action). The limits are 500 ms and 1,000 ms.

| Case | Press, A/B old | Press, now | Gap, A/B old | Gap, now | Adoption or end s, A/B old → now |
|---|---|---|---|---|---|
| MP3 13 books / 3,282 tracks, Write ID3 | 1.36 (2.06) | 1.18 (1.71) | 29.2 (37.9) | 28.8 (34.4) | 3.36 → 3.22 |
| MP3 13 books, Combine | 1.37 (1.91) | 1.07 (1.71) | 29.4 (34.0) | 31.4 (35.6) | 3.35 → 3.23 |
| M4B Maker 2,341 | 1.87 (2.27) | 1.72 (2.53) | 22.5 (24.7) | 22.4 (22.4) | 0.41 → 0.29 |
| M4B Maker 250 books | 4.39 (4.43) | 4.21 (4.41) | 23.6 (23.8) | 24.3 (25.3) | 0.29 → 0.29 |
| M4B Maker 5,000 | 1.89 (1.99) | 1.54 (1.61) | 25.7 (29.5) | 24.5 (29.5) | 0.65 → 0.65 |
| M4B Maker custom 2,341 | 2.31 (2.76) | 1.57 (1.92) | 22.8 (26.3) | 22.7 (25.7) | 0.41 → 0.28 |
| Metadata Editor save 250 | 1.73 (2.42) | 1.94 (2.21) | 22.3 (28.2) | 22.3 (22.6) | 0.23 → 0.23 |
| Metadata Editor save 2,341 | 1.80 (2.20) | 2.02 (2.05) | 39.3 (42.7) | 44.2 (48.5) | 2.00 → 1.88 |
| Metadata Editor save 5,000 | 2.02 (2.06) | 2.20 (2.35) | 47.3 (62.4) | 60.1 (64.7), 11 runs | 4.24 → 3.98 |
| Metadata Editor remove 2,341 | 2.18 (2.42) | 1.75 (2.06) | 42.8 (44.9) | 40.1 (44.6) | 1.88 → 1.87 |
| TTS 2,341 direct | 14.17 (14.37) | 14.87 (27.17) | 63.8 (78.2) | 47.6 (58.2) | 2.11 → 1.92 |
| TTS 2,341 folder | 13.47 (13.61) | 13.00 (13.78) | 50.6 (55.9) | 56.1 (77.0) | 3.38 → 3.19 |
| TTS 5,000 | 26.56 (26.83) | 28.04 (28.28) | 95.3 (97.3) | 76.5 (77.1) | 4.55 → 4.12 |
| Cover 2,341 direct | 11.71 (11.86) | 12.25 (12.26) | 47.5 (48.1) | 46.6 (52.7) | 1.20 → 0.97 |
| Cover 2,341 folder | 12.95 (13.71) | 12.10 (12.15) | 56.4 (61.2) | 51.9 (66.3) | 1.69 → 1.55 |
| Cover 2,341 + Cancel | 11.65 (11.72) | 12.27 (13.29) | 32.1 (34.3) | 31.6 (32.0) | 0.31 → 0.31; idle after Cancel 0.139 → 0.140 |
| Cover 5,000 (no predecessor) | — | 24.8 (25.2) | — | 72.8 (110.2) | 2.11 |
| Cover 5,000 + Cancel (no predecessor) | — | 25.8 (26.3) | — | 41.4 (43.1) | idle after Cancel 0.117 |
| TTS 2,341, Cancel while preparing (no predecessor) | — | 15.9 (16.4) | — | 32.1 (32.4) | idle after Cancel 0.124 |

In all 18 13-book samples the assignment was correct, one run was reserved, Cancel after adoption was acknowledged in 0.019 s and during preparation in 0.012 s (both as at P01-B), nothing started and the empty run was released. The TTS Cancel cases started no conversion, left no run folder and no thread.

**D. Converter and media.** Retained W5 (`…000224_qualification_c4fa`, `f5ed3082`, medians of 3) against the v0.7.2 publication; the later raw-total validation of its records was not a rerun.

| Book, route | Wall s, v0.7.2 → W5 | CPU s | of which the new measure pass, wall (added) |
|---|---|---|---|
| 6 h / 48 chapters, seeking | 287.2 → 384.0 | 387.2 → 518.5 | 16.2 s (+4.4%) |
| 6 h / 48, one decode | 132.9 → 163.8 | 170.2 → 220.2 | 16.1 s (+10.9%) |
| 1,000 chapters, seeking | 444.1 → 602.4 | 529.1 → 701.7 | 35.0 s (+6.2%) |
| 1,000 chapters, one decode | 154.3 → 210.5 | 140.7 → 178.7 | 33.5 s (+18.9%) |
| 12 h / 24 chapters, seeking | 401.4 → 517.7 | 521.3 → 684.8 | 29.8 s (+6.1%) |
| 12 h / 24, one decode | 254.4 → 306.0 | 327.7 → 417.3 | 29.8 s (+10.8%) |

The gap is far larger than the measure pass, so it was tested in one session (`files/dev-work/p08d/bench/converter-ab-1/`): all 48 chapters of the 6 h book, rebuilt to its pinned SHA-256, each run back to back with the command the application's own `commands.segment_argv` builds (plain tag arguments, no cover pass) and with the same command without `-max_error_rate 0`, which is how v0.8.2 and v0.7.2 built it. **357.3 s with, 357.5 s without (CPU 482 and 480), all 48 outputs byte-identical**, and W5's own segment passes read 356.6 to 357.1 s. So on the seeking route, the one tested, the decode and encode work is not slower because of the application: **this PC now runs the v0.7.2 command at least 24% slower than it did then** (the passes alone take longer than v0.7.2's whole run). The cause of that drift is not established and nothing was changed to look for it. The one-decode route was not timed side by side; its decoder and encoder argument lists are v0.8.2's (read, not measured). The comparison with v0.7.2 is therefore class C for wall and CPU; the command A/B is class A.

The rest of W5 against v0.7.2: Cancel settled in 0.249 → 0.182 s (6 h), 0.747 → 0.787 s (500 chapters) and 0.252 → 0.250 s (seeking control); worst heartbeat p99 0.015 → 0.016 s; audio held 610,968 / 532,728 / 605,656 bytes, identical; disk writes 853 / 220 / 1,704 MB, identical; job peak commit 221 / 131 / 372 MB against 226 / 266 / 374; every output equal to its pinned reference; faults and Pause passed. The MP3 Tool already decoded its outputs in full at v0.8.2, and FIX-MP3-01's own A/B read 13.9 and 13.8 s. Retained journey times of 12-04 and 12-19 (class C: fixed waits, two weeks apart) total 319.3 and 334.3 s over 55 common journeys. The largest difference, tool switching during work (14.6 → 16.8 s), is a conversion of exactly one hour of audio that now runs the measure pass, with byte-identical outputs. The next, Converter cancel during encode (7.5 → 8.4 s), also has identical outputs but only 5 s of output audio, so the measure pass does not account for it; it was not broken down.

**E. The open regression (Q20).** Since P06-D the Converter decodes each published output once before it is committed (`processing.decoded_seconds`). Measured in one session: Windows 15.8 s for the 6 h book's 48 outputs against 357.5 s of encode passes (+4.4%); macOS 13.8 to 14.1 s, 5.0 to 5.2% of encode plus measure. On the faster one-decode route (Windows only) it is +11 to +19%. It is about 2.6 s per hour of audio on HOME-PC. It is **not** run-to-run variability and is not called one. It was **not corrected:** the check is what stops a damaged or cut-short book being published as complete (ACT72-083), a cheaper check would weaken it, and overlapping it with the next encode changes the publication transaction (ordering, Cancel, Retry and the staged-storage contract T5 holds), which needs a decision. P06-D was accepted without a recorded speed figure; this is that figure.

**F. Differences investigated, none attributed to the application.** *Kokoro warm RTF 0.0847 → 0.0937:* v0.8.2's code itself measured 0.0939 in P01-B's in-place A/B, equivalent code has read 0.083 to 0.095 across sessions, and the locked engine and its code path are unchanged. *Editor save 5,000 gap 47.3 → 60.1 ms:* 11 current readings span 44.7 to 64.7 ms; in P01-B's A/B the old arm read 46.6, 47.3 and 62.4 and the new arm, **with byte-identical M4B code**, 56.2, 62.6 and 67.1. *The +20 to +36% wall (+27 to +34% CPU) against v0.7.2:* D. *Journey totals:* D. *Edge:* no comparison was made; a static reading finds no change to chunking, concurrency or retry since v0.8.2, which is not a measurement.

**G. macOS (HOME-MacOS's report; Apple M4 Pro, 24 GiB, macOS 27.0.1, CPython 3.12.15 arm64, FFmpeg 9.0.1 martin-riedl, `0bd6a555`; raw evidence on that machine).**

| Measure | Predecessor | Now | Class |
|---|---|---|---|
| Launch to window, `--launch-only`, starting on TTS | `65c022c`: 1.401 (1.360-1.415) s | 1.415 (1.434) s, 9 readings 1.376-1.434 | B: preserved within spread |
| `.command` relaunch | none | 1.532 s (first 1.897) | D |
| Idle RSS / footprint | none (mid-v0.9.0: 95-96 MB footprint) | 179-181 MiB / 91-92 MB | D |
| Quit | none | 0.149-0.176 s | D |
| Kokoro, the baseline's input | `65c022c`, different text: RTF 0.0647, cold 12.7-16.3 s | cold 12.23 s median (14.46, 12.23, 12.17); warm RTF 0.0624 (worst 0.0632); worker footprint 2.98-3.38 GB | C |
| Preparation, 14 tracked cases | none | every press under 12.2 ms, every gap under 50.9 ms | D |
| MP3 13 books, both actions | none | press 0.93 / 0.92 ms (worst 11.33, each process's first), gap worst 31.5 ms, adoption 0.69 s, all checks true | D |
| Cover 5,000; with Cancel; TTS Cancel while preparing | none | press 18.5, 18.7, 7.4 ms; idle after Cancel 0.132 and 0.066 s; nothing started | D |
| Converter, 48 chapters, strict / lenient, 3 passes | none | 256.3-258.9 / 256.0-258.0 s, 144 of 144 outputs identical | A for the flag |
| Converter through the real panel (1 run, 3 cancels) | none | 284.3 s, 48 MP3s; cancel to idle 0.12-0.21 s, gap worst 32.6 ms, no FFmpeg left | D |

macOS's seeking-only Converter (D11c) and D11b were not touched.

**H. Not measured, incomparable or unchanged.** Live Edge (D: needs a new authorization). OmniVoice speed against a predecessor (none exists; the retained P08-C narrations stand). MP3 Tool and M4B Maker media throughput apart from journey times (C). The released-v0.8.2 macOS baseline stays missing. **Month-long comparisons on HOME-PC are unreliable on their own:** the drift in D is as large as any effect sought, so a later comparison needs a same-session control. **Q19 is unchanged:** no T5 run was made, no contract changed. The P08-C Windows obligations not run (two control journeys, the `setup` and `tts` component regressions, the first-run force-quit test) are **not discharged**: no source changed, so they stay with P08-E's phase-wide regression.

**I. Preserved.** 270 features, 267 release-required, 37 reconciliation entries, `inventory.py check` 0 problems; every recorded remote ref other than the working branch unchanged, the sixteen protected ones among them; the environment manifests, locks and clone-reference record unchanged since `3f71a86d`; owner-local state on both machines as at the start; no live Edge request, download, install, security change, preview, merge, tag or release. Temporary probe files were placed under `tests/` for their runs only and removed. Ignored evidence: `files/dev-work/p08d/` on each machine.

### 16.82 Next action — STOP for independent review of P08-D

Planning reviews 16.81. The owner's to decide: **Q20**, the Converter's length-check cost (accept it, or authorize a design that overlaps it with the next encode), and, as before, the first-run "up to about" wording (16.79 G) and whether P08-D's missing Edge figure warrants a bounded live benchmark. Not begun: P08-E, Q8 and P09.

### 16.83 P08-E — coordinated native final regression and phase-wide closeout (assigned 2026-12-22; HOME-PC primary, HOME-MacOS coordinated)

**A. Recorded from planning and the owner.** P08-D is independently ACCEPTED WITH QUALIFICATIONS: overall 80%, P08 80% (four of five checkpoints).
The qualifications and the owner's four decisions (Q20 accepted; Edge speed unmeasured accepted; the first-run wording approved; Q3 retained;
Q19 unchanged) are `Decisions.md`, the 2026-12-22 P08-E entry. Starting commit `5f5a95b5ac8f4c0ccd2938ee35fd46d9d0f0e77e`, tree
`151c3695e06c58d3b9c6a89151fc6dd040567704`, confirmed against Git on both machines.

**B. First-run wording (commit `28b060fb`, tree `5ae06332…`).** The window writes "(about N)" for each optional download,
never "(up to about N)", and its welcome says "Estimated download sizes are shown for your review" instead of "Their exact
downloads are shown for your review". The numbers, engine choices and defaults, consent amount and fingerprint, plan
identities, per-file size and SHA-256, byte budget, disk check, locks, the refusal to download before consent and the
ownership and repair protections are unchanged. **The figures differ by platform and one template writes both:** macOS shows
about 518.1 MB (Kokoro) and about 3.5 GB (OmniVoice), the figures the approval quotes; Windows shows about 677.9 MB and about
6.9 GB, and the same words apply there. Red before green: 8 unit cases, 3 helper cases and the two wording checks of
`setup.first-run-choices-and-cancel` (22 of 24) failed on the old text; then 254 tests passed (3 skipped), the journey passed
24 of 24 and `setup.first-run-refuses-a-folder-too-deep` 25 of 25 on HOME-PC, and on HOME-MacOS the journey passed 44 of 44
and `focused` `2026-12-22_130748_focused_d1c6` 308 tests. No Begin Setup was pressed and nothing was acquired. One defect of
this change was found and corrected before the commit: `changed` `2026-12-22_124834_changed_87f6` **FAILED** (2 tests and
`coverage-inventory`) because the static inventory keys a widget by its text expression; the key was renamed, and `focused`
`2026-12-22_130510_focused_b2d1` passed (305 passed, 3 skipped; 270 features).

**C. The Windows obligations left by `2026-12-22_082508_changed_169a`.**

| Obligation | What ran | Result |
|---|---|---|
| `journey:control.unmapped-live-control-is-caught` | the Windows acceptance runner on `28b060fb` (13:07 on 2026-12-22, records under `files/dev-work/p08e/controls/`), and the final full gate | PASS, 7 of 7 checks in both |
| `journey:inventory.live-surfaces` | the same | PASS, 15 of 15 checks in both |
| `platform:macos` | the macOS full gate on the final revision | PASS (E2 below) |
| `component:setup`, `component:tts` | D below | PASS |
| the first-run force-quit test, `tests/runtime/test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper` | **POSIX only: it skips on Windows.** It ran in the macOS full gate on the final revision | **NOT APPLICABLE** on Windows; PASSED on macOS (1.984 s) |

Windows contains the first-run worker with a Job Object (`KILL_ON_JOB_CLOSE`), and **no Windows test force-kills the process
that holds it**. One bounded observation was made with an ignored script (`files/dev-work/p08e/force-quit/`, not a gate
test): the real `first_run.run_with_gui` on a disposable copy, its window process ended with `TerminateProcess`; all nine
watched processes (window, worker, the worker's child, pip, helper, launchers) were gone within 5 s and an unrelated process
survived. The negative control, the same worker without the job, left 7 running. All were stopped by identity.

**D. Component regressions and Ruff (on `28b060fb`).**

| Machine | Run | Result |
|---|---|---|
| HOME-PC | `regression --component setup` `2026-12-22_130744_regression_e569` | PASS: 3,179 passed, 242 skipped, 0 failed |
| HOME-PC | `regression --component tts` `2026-12-22_131550_regression_b40a` | PASS: 5,571 passed, 289 skipped, 0 failed |
| HOME-MacOS | `regression --component setup` `2026-12-22_130935_regression_947e` | PASS: 3,340 passed, 84 skipped, 0 failed |

Ruff 0.17.8 passed on both. The documents of the opening record: `changed` `2026-12-22_133526_changed_670b`, 607 passed,
**FAIL on `doc-links` alone**. The documents of this record, on `c5178bca`: `changed` `2026-12-22_164755_changed_15ff`,
607 passed, **FAIL on `doc-links` alone** (all 18 broken links point at two plans the owner deleted locally; none is
unresolved against the committed tree).

**E. The first pair of full gates, on `ab18752d` (tree `a2f65592…`), and the defect they found.** macOS
`2026-12-22_133734_full_7acd` **PASS** (16,309 passed, 482 skipped, 0 failed). HOME-PC `2026-12-22_133733_full_2694`
**FAIL**: the restricted `tts.kokoro-local` journey (Q1) **and one test**,
`test_both_routes_write_the_same_bytes_in_every_metadata_mode[strip]` (1 failed, 16,140 passed, 647 skipped; 55 of 56
journeys). One of its two routes converted only the first of two books.

*Cause, in the application (P06-D).* `_audio_tail` (`src/act/media/m4b/probe.py`) asks FFprobe for the audio packets near a
book's declared end and reads an empty list as audio missing. **HOME-PC's FFprobe 9.0.1 sometimes answers for a whole file with
exit 0, `"packets": []` and nothing on stderr**: reproduced in the failing test (1 short run in 259) and with the application's own
command on the same complete file (2 of 12,744 reads). The Converter then refused a complete book as cut short
("at least 5.000s of the book is missing"). The check came with P06-D, so v0.8.2 does not have it and no released version
did. Why FFprobe answers so is not established.

*Fix and protection.* An answer that stops short of the declared duration is read once more and the further end decides; a
second read that does not read leaves the first. A packet either read lists is in the file, so a real truncation, which
answers the same twice, is still refused; a whole book is still read once. Red then green: with a short first answer the
old code refused a complete book (2 cases) and read a cut one once (3 cases). Six tests added, with stand-in FFprobe answers; 115 passed
in the integrity and probe modules. With the real FFprobe the fixed function returned 12,842 results from 12,845 calls, 3
of them empty, and would have refused nothing. The Converter's per-output length check, the strict decoding and the frozen source expectations are unchanged.
The route's packet scan already treats a short listing safely (it requires every declared sample, else it seeks).
**What the fix does not cover:** two short answers in a row would still refuse a complete book. That was not seen (the
three empty answers the fixed function met were each followed by a complete one, and the command loop's two were 509
reads apart), which does not show that consecutive answers are independent.
`changed` `2026-12-22_152113_changed_ba6a` (the fix on `ab18752d`): 1,811 passed, 62 skipped, 0 failed;
`coverage-inventory` PASS; **FAIL on `doc-links` alone** (18 links, all to two locally deleted plans, none unresolved
against the committed tree). Committed and pushed as `c5178bca` (tree `84ca0097…`), which both final gates tested. On
HOME-MacOS, 72,000 reads of two complete books with its managed FFprobe 9.0.1 gave no empty or short answer: the
behaviour was **not reproduced on macOS**, which is not a statement that it cannot happen there.

**E2. The final full native gates.**

| Machine | Run | Verdict | Tests | Journeys | Features |
|---|---|---|---|---|---|
| HOME-PC | `2026-12-22_152934_full_b631` | **FAIL** | 16,794 collected and executed: 16,147 passed, 647 skipped, 0 failed | 56 selected: 55 PASS, 1 FAIL | 267 of 267 |
| HOME-MacOS | `2026-12-22_152728_full_9b19` | **PASS** | 16,797 collected and executed: 16,315 passed, 482 skipped, 0 failed | 56 selected: 49 PASS, 7 NOT APPLICABLE | 267 of 267 |

**The one Windows failure is Q1 and is left as a FAIL:** `tts.kokoro-local` on HOME-PC's restricted desktop. The
application log reports `EngineBusy: whether the Kokoro voice engine is in use could not be checked (Permission denied);
nothing was changed`, the same line as in `…133733_full_2694`; the journey's `IndexError` is it finding no MP3
afterwards. Nothing was suppressed, skipped or relabelled. Every other check the mode requires passed, with the tree
unchanged (gate digest `a2bcf138…`). Against `…2694` on `ab18752d`: the six new tests are added and pass, the failed
test passes in all three modes, no test was removed, and the 647 skips differ only by the scratch folder's name inside
ten messages. `setup.first-run-choices-and-cancel` 24 of 24 and `setup.first-run-refuses-a-folder-too-deep` 25 of 25.
**NOT RUN:** the three qualification obligations and the visual baselines (0 approved, 89 candidates). The full mode
has no `doc-links` check (Q17 is met in the `changed` runs). **Recommendation to planning, not a verdict:** accept the
Windows result as QUALIFIED; the run's own verdict stays FAIL.

**The macOS PASS does not cover E's failure:** the failing test, in all three of its modes, is skipped on macOS
(`m4b-continuous-darwin-build-deferred`), as in the earlier runs; on macOS the fix is exercised by its six tests and by
the seeking route only. Against the macOS baseline `2026-12-22_093541_full_68a7` on `35f8c0b8` (16,789 collected, 16,307
passed, 482 skipped) the total is 8 higher: the two wording tests and the six added with E's fix, all passing; no test
was removed or changed outcome. The 7 NOT APPLICABLE journeys are the 6 `control.*` journeys of the Windows input
harness and `setup.first-run-refuses-a-folder-too-deep`; `setup.first-run-choices-and-cancel` passed 44 of 44. Left as that mode leaves them on macOS: the four macOS qualification obligations and the visual
baselines **NOT RUN**. **Q18:** `windows-gate-harness` 110 ids of `max` 110; no skip policy changed.

**F. P08 by objective** (section 12, P08).

| Objective | Where it stands | Still open |
|---|---|---|
| A. OmniVoice and Smart App Control | P08-A: the limitation does not currently apply (16.73); OmniVoice narrated on HOME-PC at P08-C's closeout (`omni1`, `omni2`; not gate verdicts) | A fresh installation under Smart App Control (P09) |
| B. Native Windows acceptance | P08-B (16.75) and P08-C's closeout (16.79): the six tools at ordinary integrity; `close-during-work`, `edge-low-memory` and `m4b-scaling` PASS; the final full gate (E2) | Q1's release disposition; Q19 |
| C. Native Apple Silicon acceptance | P08-C (16.77, 16.79): the six tools and the engines; `macos-native-dialogs`, `macos-kx10`, `macos-visual` and `macos-close-during-work` PASS; the final full gate PASS (E2) | The owner's listening and visual approval (`macos-visual` is automated pictures, not that approval) |
| D. Performance against v0.7.2 and v0.8.2 | P08-D (16.81): measured and compared; Q20 and the unmeasured Edge speed accepted by the owner | No predecessor for OmniVoice speed or a macOS v0.8.2 baseline |
| E. Correct confirmed regressions, document limits | This checkpoint: one confirmed defect corrected (E), the wording (B), the limits (G to I) | Planning's review |

The disposition of the `tts.kokoro-local` exception is unchanged: not waived, and Q1's ordinary-integrity run from the
final extracted candidate is owed to P09. ACT72-082 and the owner's listening and visual approval stay pre-release
obligations.

**G. Retained evidence, not rerun.** Application source that differs since each tested revision is stated; a retained result
is evidence for its own revision, not for this one.

| Evidence | Tested | `src` changed since | What it does not cover |
|---|---|---|---|
| Windows `m4b-scaling` `…000224_qualification_c4fa`, PASS, 207 runs | `f5ed3082` | `first_run.py`; setup `client`, `planner`, `protocol` | No Converter source changed. The judge gained the totals guard afterwards; the retained records were re-judged, not rerun |
| Windows `edge-low-memory` `…231542_qualification_9feb`, PASS, 61 checks | `3431e3e7` | the same | No TTS panel or governor source changed. Live Edge was not authorized here |
| Windows `close-during-work` `…182704_qualification_d8ca`, PASS | `e182958` | the same and setup `acquire` | No tool's closing path changed |
| Windows OmniVoice narrations `omni1`, `omni2` | `3431e3e7` | as `…c4fa` | No engine source changed; the records name no commit |
| Windows ordinary-integrity Kokoro and Edge narrations (P08-B) | P08-B's commits | as `close-during-work` | No engine source changed |
| The four macOS qualifications and native narrations (P08-C) | `548f9f0d` | as `…c4fa` | None of those scenarios reads the setup disclosure |
| P08-D's measurements | `0bd6a555` | `first_run.py` (text) | No measured path changed |

Since each of these, `src/act/media/m4b/probe.py` also differs (E: one confirming read when a tail answer is short). It
runs while a book is examined, before anything is staged, and a whole book is read once as before. **Corrected by planning's
review (recorded in 16.85):** this said the probe is not on the path `…c4fa` or P08-D measured. It is:
`scaling/bench_run.py` wraps `m4b_probe.probe_source`, records its time (`probe_s`) and measures the operation from
`panel.start_convert()`. Neither was rerun in P08-E; W5 stays evidence for `f5ed3082` and does not establish the final revision's scaling. No other Converter, TTS, engine or memory source differs from the revision of
any of these. The T5 rehearsal `outputs/p08c-t5-smoke`
stays a **FAIL** of 1 to 3 bytes (Q19), W5 stays a PASS, and the re-judging of W5's records stays a third, separate piece of
evidence.

**H. Q8, the manifest setup and repair qualification: NOT RUN, carried to P09.** Corroboration only, never discharge: the six
environment manifests and locks are unchanged since `3f71a86d`; `default-groups` is empty and the lock guard holds that the
user profile installs no developer tool and that the `dev` group adds exactly Ruff and pytest; the guards and the setup
tests passed in the runs above. **What P09 owes, on Windows x64 and on Apple Silicon separately:** from an extracted
candidate with no environment, a consented production setup with the pinned uv and CPython and the locked packages (the
downloads the setup plan lists, which need the owner's consent), a check that the installed production environment holds no
`dev` package, then a repair of a deliberately damaged copy of that environment.

**I. P09 obligations (none started, none authorized).** Version and release identity; deterministic Windows and macOS ZIPs
from one commit; allowlist and hashes; a fresh extracted-copy installation and launch on both; Q8 (H); ACT72-082's
extracted-copy local-engine synthesis; Q1's ordinary-integrity Kokoro run from the final extracted candidate; the Windows
Smart App Control observations of a fresh installation; OmniVoice installation, readiness and narration; the owner's
listening and visual approval; and a separate authorization for promotion and publication.

**J. Preserved.** 270 features, 267 of them release-required, the 37 census reconciliation entries and every feature id are as at
`5f5a95b5` (`inventory.py check`: 0 problems); in `coverage.json` only the widget key that B renames changed. Of 47
remote refs only the working branch moved, so the 16 protected refs are as recorded. `5f5a95b5`, `3f71a86d`, `35f8c0b8`,
`7b011ddd`, `c3736d29`, `28b060fb` and `ab18752d` are ancestors of `c5178bca`. The six environment manifests and locks,
the OmniVoice clone references (`clone_references.json`), `files/dev-tools/omnivoice_p1.py` and
`tests/verification/test_omnivoice_phase1.py` are unchanged since `3f71a86d`. Historical verdicts stand as recorded.
Owner-local state is as it was on both machines (HOME-PC: 1 modified, 17 deleted, 4 untracked; HOME-MacOS: 9 deleted,
4 untracked; nothing staged).

**K. Tools, coordination and limits.** HOME-PC (coordinator and write baton) and HOME-MacOS (worker), both `claude-sonnet-5-6` at effort `xhigh`,
coordinated by messages in both directions that named checkpoint, commit, tree, ownership, authorized and prohibited
actions and the evidence required. Only HOME-PC committed and pushed. Used: the test-driven-development,
systematic-debugging and verification-before-completion skills, cross-session messaging and the repository's gate. No
MCP server was used; one configured connector (`plugin:data:definite`) fails to connect and was not needed. Limits met:
the harness stopped a 180-repeat diagnostic for low system memory after 259 records; one malformed shell command opened
an interactive Python, which the agent that started it stopped; HOME-MacOS still holds about 22 GiB of scratch from its
P08-C runs, untouched (its figures: 11.8 GiB in two failed-run folders of the gate's temporary root and about 9.9 GiB of
older working folders in a session's temporary scratch); deleting them is the owner's decision.

**Not self-accepted.** Overall accepted progress stays 80% and P08 80% until planning reviews this record.

### 16.84 Next action — STOP for independent review of P08-E (reviewed 2026-12-22: ACCEPTED WITH QUALIFICATIONS, 16.85)

Planning reviews 16.83. Neither P08-E nor the complete P08 milestone is accepted, and P09 is not started or authorized. No
merge, tag, release or publication is authorized.

### 16.85 P09 A to D — coordinated final release preparation (assigned 2026-12-22; HOME-PC primary, HOME-MacOS coordinated)

**A. Recorded from planning.** P08-E and the complete P08 milestone are independently ACCEPTED WITH QUALIFICATIONS: **overall 90%, P08 100%, P09 0%**.
P09-A to P09-D are authorized; **P09-E (integration, tag, promotion, publication) is not.** The final P08-E verdicts stay as the gates recorded
them on `c5178bca`: Windows `2026-12-22_152934_full_b631` **FAIL** on Q1 alone (16,794 collected, 16,147 passed, 647 skipped within policy, 0 failed
tests, 55 of 56 journeys, 267 of 267 features); macOS `2026-12-22_152728_full_9b19` **PASS** (16,797 collected, 16,315 passed, 482 skipped
within policy, 0 failed, 49 of 49 applicable journeys, 267 of 267 features). *Retained Converter limitation:* a short end-of-audio answer is confirmed once;
two such answers in a row could still refuse a complete book; why FFprobe answers so is unexplained; no performance or integrity tolerance is
approved. *Planning's correction of 16.83 G:* the changed probe **is** on the path `m4b-scaling` times (corrected there), so W5 (`…000224_qualification_c4fa`
on `f5ed3082`) stays valid evidence for its own revision and does not establish the final revision's scaling: P09-C reruns it.
Starting commit `3fb725f6020fd3cc07dbdc7380839922f484d514`, tree `8113caf81ba97861c4918bafaecf2839c71ab56b`, confirmed on both machines.

**B. Version identity (P09-A).** `VERSION` in `src/act/core/version.py` is the one authority; `env/pyproject.toml`, `files/config/config.toml` and the
base lock's own entry state the same `0.9.0`, held equal by tests; the archive names, the candidate folder and the tag form are derived from the
committed `VERSION`. *The lock:* `uv lock --check --offline` with the pinned uv 0.13.10 refused the lock once the project said 0.9.0, so its metadata had to
follow. An offline re-lock refused too (Ruff's index metadata is not in the package cache) and changed nothing; an online one would have resolved again
against the live index, so the project's own `version` line was set by hand, one line, and the pinned uv's offline check then accepted all three
locks. The 35 locked packages, their versions, hashes, sizes and markers are identical to `3fb725f6`'s (compared as parsed data); the two engine projects are untouched.

**C. The packaged README (P09-A4).** Rewritten where it described v0.8.2: a fresh installation in a new, empty folder and never over an earlier version;
an earlier version left as it is; 20 voices from three engines on both platforms, Steffan the default; the retired engines named once, as retired; the
`env/` layout; the path limits 82/107 and 79/106; download and disk figures from the planner, called estimates; repair and offline use as they work now; the
Smart App Control and Converter limits. It says it was written before publication and sends the reader to the Releases page, so it claims no
publication and is not wrong after one. New tests hold each of these; eleven failed on the old text first. *Not changed, for the owner:* the question
before a repair of the base still names "about 500 MB at most" (350 MB on a Mac) although the base packages are about 54 MB (51 MB):
it overstates, and says "at most" of a transfer uv makes and nothing caps (`src/act/runtime/bootstrap/dialogs.py`).

### 16.86 Next action — P09-B and P09-C (done: 16.87)

Build the candidate pair from the committed revision, qualify it, then STOP for independent review. No merge, tag, upload, promotion or publication is authorized.

### 16.87 P09-B and P09-C outcome — the candidate archives and their qualification (delivered 2026-12-23; not self-accepted)

**A. The candidates.** Three pairs were built, each with `release.py build` from one pushed commit, twice byte-identical on HOME-PC and once more on
HOME-MacOS with the same SHA-256; `promote` was never run. A pair is replaced, never relabelled, when a packaged byte changes; evidence belongs to the commit it was taken on.

| | Source commit (tree) | Why it was replaced |
|---|---|---|
| 1 | `59b70ce3316dda6e3a32bfe4b98015565e7a3510` (`9761a15d…`) | F5, found on the installed Mac copy |
| 2 | `05af7f3617ec21b172ca3c4cb026426af92779cb` (`6f11b38f…`) | F8, found on the installed Mac copy; F9 and F10 with it |
| **3, the candidate** | **`ec2df9af2f3859a1c9e5d3dec45639d28efd1441`** (`a0fe0cea678e72c00b45cb111da4e6c671bb414f`) | |

The candidate's archives, in the ignored `files/releases/candidates/v0.9.0-ec2df9af2f38/`, unpromoted and not uploaded then (later the same day: 16.91):

| Archive | Members | Bytes | SHA-256 |
|---|---|---|---|
| `AudiobookTool-Windows-v0.9.0.zip` | 222 | 5,004,593 | `2068c8de8263010a18df7805a19482e1c7b26d349d78b47902037b0acff282bc` |
| `AudiobookTool-MacOS-v0.9.0.zip` | 222 | 5,005,112 | `e5cc1d6e939c1ff3e600e7fabcbc8bb8d478aacceb1d707f2282ac132c3f22f7` |

Toolchain: CPython 3.12.15, zlib 1.3.2 on HOME-PC. A check that uses only git and `zipfile` (not `release.py`) found every member to be the commit's committed bytes, two of the
Windows ZIP with the packager's CRLF, the closed allowlist, one launcher per platform, six reference recordings, and nothing else. *HOME-PC only:* an editor holds new ZIPs open for a few
seconds and the build's last rename can be refused (WinError 5), so the pair was built outside the workspace and put in place with `release.py`'s own no-replace
rename. A bounded wait in `release.py` is a suggestion for planning, not made.

**B. Defects found on installed copies, corrected with a test that failed first.**
- **F5 (macOS).** "Install & Continue" and "OmniVoice licence terms" were near-black on dark grey on a Mac in Dark mode while the app is Light: both took the theme's
  colours without asking macOS for the matching window. In v0.8.2 too. `05af7f36`.
- **F8 (macOS).** The licence window opened from the modal "Install & Continue" ignored its Close and Open buttons and the wheel, because it did not take that window's grab. In
  v0.8.2 too. It now holds the grab while it is on screen and gives it back when minimised or closed. On Windows only one case was wrong: a minimised licence window was not brought back. `ec2df9af`.
- **F9, F10.** A full stop was missing in the OmniVoice review note (Q2's substance is unchanged), and importing one file said "Added 1 files." `ec2df9af`.

*Found and recorded, not changed* (none stops the product; for planning and the owner): **F4** damage to a Kokoro package other than kokoro, soundfile and scipy is noticed by a failed
narration, not at launch; the next start repairs it. **F6** the Summary cuts a long reason, which for a damaged voice engine (Kokoro or OmniVoice) loses the sentence that says what to do; the log keeps it and, seen on Windows, the Detailed page.
For OmniVoice pressing Start again offers the repair (seen on both systems); for Kokoro the app's next start makes it. **F7** (macOS) a crash in the moment between a new environment's folder and its interpreter shows
the first-time setup again; Begin Setup recovers and downloads nothing (Cancel there would, as read in the launcher and not run, wrongly say that nothing is installed). **F11** (Windows) uv copies there, so Kokoro's kept package files take about 1.6 GB that the README's "about 2.3 GB" leaves
out and the review calls temporary; v0.8.2 says the same; setup checks for enough space including them.
**F12** a rebuild of the base environment does not check whether the app is open. The app says twice to close it first (Preferences & Data, Repair App Environment). On the Mac a second start had
opened the app while the first waited at its question; after Yes the environment was replaced under the open app in about 5 s, and that app still opened the six tools and made a Kokoro
narration. A narration or first import during the swap was not tested, and Windows was not tried; v0.8.2 has no such check either (read). **F13** (seen on the Mac) stopping OmniVoice during work
can each time leave a folder of about 8 KB in the app's own `files/runtime-data/omnivoice/tmp`: code that PyTorch generates, no book text or audio; nothing removes it before the app folder is deleted. The
tags v0.8.0 to v0.8.2 use the same folder. Also the base repair question's stale ceiling (16.85 C), a notice that says twice that a repair was not made, no
scrollbar in the licence window, and a first-time setup that opens dark on a Dark Mac and turns Light at the review.

**C. Gates and scaling.** Each native, on the commit named.

| Commit | Windows full gate | macOS full gate (its session's report) | Windows `m4b-scaling` |
|---|---|---|---|
| `59b70ce3` | `2026-12-22_172948_full_bfd8` **FAIL** on Q1 alone (16,801; 16,154 passed, 647 skipped, 0 failed) | `…173208_full_bffb` **PASS** (16,804; 16,322 passed, 482 skipped) | `…184820_qualification_e119`: stopped by the agent after 41 checks, **no verdict** |
| `05af7f36` | `…203242_full_447a` **FAIL** on Q1 alone (16,803; 16,156 passed, 647 skipped, 0 failed) | `…203515_full_bcb7` **PASS** (16,806; 16,324 passed, 482 skipped) | `…214840_qualification_c0b4` **PASS**, 79 of 79 checks, 207 runs |
| **`ec2df9af`** | `2026-12-23_014834_full_b566` **FAIL** on Q1 alone (16,806; 16,159 passed, 647 skipped, 0 failed; 55 of 56 journeys; 267 of 267 features) | `2026-12-23_005957_full_bb0b` **PASS** (16,809; 16,327 passed, 482 skipped, 0 failed; 49 of 49 applicable journeys; 267 of 267 features) | `2026-12-23_030311_qualification_e958` **PASS**, 79 of 79 checks, 207 runs |

Compared by test id, each pair of gates on both machines differs only by the tests added in between (all passed) and, once, one test id that carries a source line number. The Windows failure is the same in all three: the restricted application may not open Kokoro's lock (`EngineBusy … Permission denied`), the same two checks fail. Q17: `doc-links` fails only in `quick` and `changed` runs of HOME-PC's working tree (the owner's local deletions). Q18: exactly 110 ids, maximum 110. **Q19:** no allowance was
made and none was needed: on `ec2df9af` all nine exact T5 comparisons are equal (17,407,343, 215,936 and 69,484,778 bytes, three each); on `05af7f36` eight were equal and one was a byte below.
Budgets on `ec2df9af`: T1 2.34x wall and 2.39x CPU (2.0x needed); T1b 2.80x wall (1.8x) and 3.89x CPU (2.0x); Cancel settled in 0.31 s and 0.68 s (2.0 s allowed). W5 stays evidence of `f5ed3082` alone.

**D. HOME-PC: the extracted Windows ZIP, installed as a user would** (`ec2df9af`, 2026-12-23; the owner approved the installation, the downloads, the damage and repairs inside the copy, and at most two
live Edge attempts). An empty, disposable folder in the checkout (105 characters; the limit is 107 and 106). Started from the real `.bat` with a PATH of Windows' own folders and an empty local-data folder: no Python, Git, uv or FFmpeg to be found.

| What | Result |
|---|---|
| Identity | ZIP hash checked before extraction; 222 of 222 files equal the archive and the commit, before the installation and after everything below |
| Consent (Q8) | "No" at the first question: nothing downloaded. Cancel in the setup window: no environment. Both engines ticked: the review shows 677.9 MB and 6.9 GB, and installs only after Install Selected Components |
| Installation (Q8) | uv 0.13.10, CPython 3.12.15, the app's own FFmpeg 9.0.1; 29, 100 and 88 packages at their locked versions, **no developer tool**; every interpreter and import path inside the copy; engines proved, OmniVoice on the graphics card. About 16 minutes in all |
| **Kokoro at ordinary integrity (Q1's condition)** | **Met:** by hand in the `.bat`-started app (Medium integrity) and in two measured runs; Heart, 7.54 s, 52% of the words read back by Windows' recogniser |
| OmniVoice (Q4) | Male 2 on an RTX 5070, 7.56 s of sound in 1.27 s, 78% read back. **Smart App Control enforced throughout, 0 Code Integrity events** from extraction to the end |
| Live Edge | Steffan, one synthetic passage, first attempt, 74% read back; no second attempt |
| Six tools, control and exit | 33 of 33 native journeys at ordinary integrity in 34 app sessions, each the copy's own code and interpreter: the six tools at three window sizes and with real media, Pause, Resume, Cancel, Retry Failed (Edge replayed), tool switching during work, closing during work in all six |
| Settings, quit, relaunch | Tool and Dark appearance kept; quit 0.3 s; the window back in 1.5 to 1.9 s |
| Offline | Every connection refused inside the copy's own Python: two launches, Kokoro and OmniVoice narrations, three repairs; the app attempted **none** |
| Base repair | One damaged package: "No" changed nothing and the app opened with a notice; "Yes" reinstalled that package alone from kept files, window after 4.6 s |
| Interrupted base repair | The launcher's processes ended halfway: the next start put the previous environment back first, then rebuilt. A second start beside it was refused by the lock and opened the kept environment |
| Kokoro repair | A missing `soundfile.py` repaired at launch (27 s); a missing file inside spaCy found by the narration and repaired by the next start (37 s, F4) |
| OmniVoice repair | A missing file inside `transformers`: narration failed, nothing published, Install & Continue downloaded the engine's packages again (about 7 min) and went on with the narration; the 3.3 GB model was kept |
| Preservation | Five foreign files planted in the copy stayed as they were; after each repair the other environments' identities, receipts and records were unchanged. **Outside the copy: 0 added, 0 removed, 0 changed** in the checkout's environments and data, the owner's v0.8.2 app, the user-level Python, uv, pip and model caches, the output folder and 140 registry keys |
| Force-quit | Every process of the copy ended in 0.2 s; one small `act-kokoro-worker-temp` folder stayed in the temporary folder, the known limit |

The app's own figures add up to about 11.6 GB of downloads, with the OmniVoice packages fetched twice; the transfer was not measured. The offline block and the damage were test instruments, removed or repaired afterwards.
The journeys ran through a wrapper and are **not a gate verdict**.

**E. HOME-MacOS: the extracted macOS ZIP** (its session's reports). Three installations through the real `.command`, each with the owner's
approval; the third, **of the candidate `ec2df9af`**, was approved and done on 2026-12-23, after this section was first published. The second copy differs from the candidate by F8, F9 and F10 alone
(three source files: the licence window, one sentence of the setup review, one import message; no manifest, lock, installation or repair logic), the first also by F5 (one line in each of two windows).

| What | `59b70ce3` installed | `05af7f36` installed | `ec2df9af` |
|---|---|---|---|
| Archive identity | 222 of 222 files | 222 of 222 files | 222 of 222 files, before the installation and at the end; both archives rebuilt there, same SHA-256 |
| Consent; fresh production installation with both engines, no developer tool | PASS (No and Cancel tried) | PASS (28, 98 and 86 packages) | **PASS** (No and Cancel tried; 28, 98 and 86 packages at their locked versions; base about 12 s, both voices about 113 s) |
| Kokoro and OmniVoice narrations; quit; relaunch | PASS | PASS (21.79 s and 22.77 s of sound; window after 1.9 s and 1.6 s) | **PASS** (Kokoro Heart 21.79 s and 10.44 s, OmniVoice Male 2 22.77 s and 10.86 s, Female 1 21.47 s; window after 1.9 s and 1.6 s) |
| Offline launch and narrations, with a per-process network block | PASS | PASS, 0 connections | **PASS**, 0 outside connections; the block was shown to refuse one |
| Six tools, Pause, Resume, Cancel, Retry by hand | PASS | NOT RUN | **PASS**; quitting during a narration too; every source file unchanged |
| 15 native journeys through a wrapper (no gate verdict) | 15 of 15 | 15 of 15 | 15 of 15, Edge from recorded speech; in the full gate, from the checkout, 49 of 49 |
| Live Edge | PASS, one passage | NOT RUN (not authorized) | **NOT RUN** (not authorized) |
| Repairs from kept files, 0 connections | Base; Kokoro visible and deep; interrupted twice | Base; Kokoro visible | **PASS**: base (No changed nothing; Yes in place, 4 s); Kokoro visible (16.5 s) and deep (14.9 s, F4); interrupted twice |
| OmniVoice repair, which goes online | NOT RUN | NOT RUN | **PASS**: a missing file inside `transformers`; the narration failed and published nothing; Install & Continue offered 246.7 MB (at most 264 MB arrived), kept the model, and the narration then ran |
| Outside the copy | 0 added, removed, changed | 0 added, removed, changed | 0 added, removed, changed |
| The defect found | F5 **FAIL** (F6, F7 recorded) | F5 PASS; F8 **FAIL** | **F5 PASS and F8 PASS in the installed copy**, by hand with real mouse input: F8 over Install & Continue and in the real setup window; the licence window's Open buttons **NOT RUN** as a check |

*On the candidate too.* No developer tool, and every interpreter, import path and link inside the copy; 6,952 MiB on disk. All interfaces together received at most 4,225 MB while the voices installed
(other programs included). Setup was killed while the new environment was empty, and the terminal closed with 10 of 28 packages in: in both cases the previous environment was put back first and the
rebuild finished later, without a connection: after the kill once Begin Setup was pressed (F7), after the closed terminal one start later, because a foreign folder stood in the way. A second start beside a waiting one was refused, changed nothing and opened the app with limits. Five marker files, and two foreign folders under names a repair
uses, were never touched by the app; the repair refused to go on past the one in its way and named it. *An accident, reported by its session:* one automated click pressed an Open button and showed the public OmniVoice
model page in the owner's browser; no other click was on an Open button, and no live Edge request was made.

NOT RUN on any commit there: a restart or power loss during a repair (only a killed setup process and a closed terminal were tried), Gatekeeper and App Translocation, a network that is really off, the app in Dark on a Mac in Light mode.

**F. Retained qualifications** (historical; valid for their own commits, not rerun). What has changed since them in `src/act` is P08-E's two corrections, the version identity, F5, F8, F9 and F10.
`edge-low-memory` `…231542_qualification_9feb` (memory governor and Edge requests: untouched). `close-during-work` `2026-12-19_182704_qualification_d8ca`: supplemented by D's six closes on the installed copy.
macOS native dialogs `b695`, KX10 `5035`, visual `a38c` and close-during-work `b42e` on `548f9f0d`: the licence and install windows changed since, and F5 and F8 were checked natively for them, on the installed candidate too. The P08-B and
P08-C narrations and P08-D's comparison stand as recorded; Q20 stays the owner's accepted cost.

**G. Not run, and limits.** SmartScreen and Gatekeeper on a really downloaded ZIP (the candidates were never downloaded and carry no mark); a standard Windows account; another PC, graphics card, Mac or system version; a network that is really off; the legacy
OmniVoice clone proof and the six previews (Q3, owner). `qualification:env/pyproject.toml` and `qualification:env/uv.lock` have no runnable scenario; D and E, both on the candidate, are the real installation and repair they ask for (Q8). A fuller Converter limit stays: two empty end-of-audio
answers in a row would still refuse a complete book.

**H. The owner's judgement.** Asked on 2026-12-23 and **answered with the P09-E assignment: the owner approves the listening and the visual evidence of both systems (16.89 A).** It was asked about: five Windows voice samples (Kokoro Heart and George, OmniVoice Male 2 and Female 1, Edge Steffan) and pictures of
the six tools in Light and Dark; the Mac's own samples, five from the `59b70ce3` copy and three from the candidate's (Kokoro Heart, OmniVoice Male 2 and Female 1), and its F5 pictures. The speech recogniser's figures in D show that words were spoken, not that they sound right.

**I. Preservation, checked at the end.** Compared with `3fb725f6` by identity, not only by count: the same 270 feature ids in the same order, the same 267 release-required ids, the same 37 census reconciliation entries; one entry changed
(`ACT.SETUP.OPTIONAL-VOICES`: one contract and one test added for F8, nothing removed) and two interface bindings were added; `inventory.py check` 0 problems. `verification.json` and `verify.py` are unchanged. Of the 31 remote branches and tags only the
working branch moved, so the 16 protected refs are as recorded; every earlier P08 anchor is an ancestor. `env/pyproject.toml` and `env/uv.lock` differ in the version line alone; the four engine files, the six OmniVoice references, `clone_references.json`,
`omnivoice_p1.py` and `test_omnivoice_phase1.py` are unchanged since `3f71a86d`. HOME-PC: one worktree, no stash, nothing staged, owner-local state as at the start (1 modified, 17 deleted, 4 untracked). HOME-MacOS, after the third installation: no tracked file changed, owner-local state as at its start (9 deleted, 4 untracked); eight old detached worktrees of 2026-11-15 and 16 inside its ignored development folder are not P09's and were left alone; the P08-C leftovers (about 22 GiB) are untouched.
Kept for the owner's word: the disposable installed copies (HOME-PC one, about 17 GB; HOME-MacOS three, one of each candidate, about 7.3 GB each) and the three candidate pairs; on HOME-MacOS also about 2.4 GB of P09 test scratch that its session names and has not removed.

**J. Work record.** HOME-PC held the write baton throughout; HOME-MacOS changed no tracked file. Commits: `2c0784cc` (identity, README), `1f3fbb96` (opening record), `59b70ce3` (two tests), `05af7f36` (F5), `ec2df9af` (F8 to F10), `e626a015`
and `840d0e3e` (this record), and the commit that adds the third macOS installation to it. Models: `claude-opus-5-6` at effort `xhigh` in both sessions, as they report. Used: the systematic-debugging, test-driven-development and verification-before-completion skills (on HOME-MacOS as guidance loaded earlier, with executing-plans), cross-session messaging, the
repository's gate and ignored local drivers; no MCP server. Evidence: the ignored `files/dev-work/p09/` on HOME-PC, `p09/`, `p9b/` and `p9c/` (one per candidate) on HOME-MacOS, and each gate's `outputs/`.

**Not self-accepted.** Overall accepted progress stays 90% and P09 0% until planning reviews this record.

### 16.88 Next action — STOP for independent review of P09 A to D (reviewed 2026-12-23: ACCEPTED WITH QUALIFICATIONS, 16.89)

Planning reviews 16.87 and the candidate `ec2df9af`. P09-E (merge, tag, promotion, upload, publication) is not started and not authorized; v0.9.0 is not released.

### 16.89 P09-E — the OmniVoice previews, the release notes, and what waits for the owner (E0 to E4 delivered 2026-12-23; accepted by planning the same day, 16.91)

**A. Recorded from planning and the owner (the P09-E assignment, 2026-12-23).** P09 A to D are independently **ACCEPTED WITH QUALIFICATIONS**: overall 90%, P00 to P08 accepted with their
qualifications, **P09 80%**; P09-E is outstanding. **The owner approves** (in that assignment, given in the HOME-PC session) the listening evidence and the visual evidence of Windows and macOS; **F4, F6, F7, F11, F12, F13 and the base repair question's
wording as documented v0.9.0 qualifications**, their correction deferred and disclosed in the release notes; and the generation and repository publication of the six OmniVoice previews, which replaces
their deferral alone (Q3). *Discharged:* Q8 on both machines (16.87 D, E). *Met:* the condition of the owner's Q1 exception (16.87 D). *Kept as recorded:* the final gates on `ec2df9af`, Windows
`2026-12-23_014834_full_b566` **FAIL** on Q1's restricted journey alone and macOS `2026-12-23_005957_full_bb0b` **PASS**; `m4b-scaling` `2026-12-23_030311_qualification_e958` **PASS** (79 of 79, 207 runs);
Q17's `doc-links` failures; Q19, open, with no tolerance; Q20, the accepted cost; and every earlier FAIL and stopped run. *Not authorized without a separate word of the owner:* the merge into `master` (E5) and
the local promotion (E6). *Not authorized at all:* a tag, a GitHub release or draft, an asset upload, a move of `0.9.0`, a live Edge request, an acquisition.

**B. The preview generator (E1).** `files/dev-tools/voice_previews.py` covers the whole registry (20 voices). An OmniVoice preview is one call of the application's own `omnivoice_file_to_mp3`: its availability
answer, engine locks, managed environment, contained worker, the voice's one approved recording and transcript, and its fixed seeds; only the pauses are set to zero, as for every preview, and the
`encoder` argument keeps the WAV the application would encode, so no MP3 is ever decoded back. `src/act` is unchanged. The owner's decision is a record of its own (`omnivoice_decision`, 2026-12-23);
the 2026-10-20 decision and listening review are untouched and the page says that review does not cover these six. *Stricter than before:* an unregistered voice id is refused before any engine runs; a voice is never
sent to an engine the registry does not give it; an OmniVoice record must name the engine, model revision, the voice's own reference (by hash), the application commit and the file size, or nothing is published; a
preview is not made while `src/act` has uncommitted changes. Tests first (27 failed and 15 could not start on the old tool). Two assertions gave way to the owner's decision: the six "To Be Added" rows without a record,
and the rule that the packaged README and the gallery's download links name the same commit (now: the README's is one fixed commit and the gallery names none).

**C. The six previews (E2).** Made on HOME-PC on 2026-12-23, first attempt each, by the installed engine: omnivoice 0.2.1, `k2-fsa/OmniVoice` at `c5fdb5ccb189668d56333f77ba2629f4cd7535f4`, pipeline revision 1,
torch 2.8.0+cu128 on an NVIDIA GeForce RTX 5070; application commit `ec2df9af`. All are 24 kHz mono 16-bit PCM WAV; no sample at full scale; 120 ms of quiet before the first sound.

| Voice (file `<id>.wav`) | Bytes | Duration | Peak / RMS | Words read back | SHA-256 |
|---|---|---|---|---|---|
| `omnivoice-female-1` | 440,380 | 9.174 s | -2.3 / -18.9 dBFS | 29 of 34 | `c6b6bb39c300b1ef0ec4c5edec68b55de0e63839a3ad736f261cc5e72c6eb71f` |
| `omnivoice-female-2` | 509,474 | 10.613 s | -3.7 / -21.6 dBFS | 29 of 34 | `eff52581a262704799ff618532eccda0d40e5f0b87de8dce3ee1816b4852f90b` |
| `omnivoice-male-1` | 595,936 | 12.414 s | -0.5 / -17.3 dBFS | 30 of 34 | `bb80351b4fffbf2a00a01c793366a6a8f726394ef314d8b54cb173ab23c4e1e9` |
| `omnivoice-male-2` | 476,764 | 9.932 s | -3.8 / -18.9 dBFS | 29 of 34 | `f540731425dfccebe5f0e4923f56fa9149d4b9ade6854a58dfdd58033a927f2d` |
| `omnivoice-male-3` | 576,836 | 12.017 s | -1.3 / -18.6 dBFS | 29 of 34 | `dcf08fbd1773ffada403834c9a73e5c1aef1f796c46e4ce0e27ace969d4d0df7` |
| `omnivoice-male-4` | 510,362 | 10.632 s | -2.3 / -20.5 dBFS | 30 of 34 | `7cc66cd5c9952d25186a6eaccf15555cd0cb89f8da7704ee0ba34b85e068f840` |

*Read back* is Windows' own recogniser on a temporary copy with lowered pitch or tempo (it is weak on higher voices); it heard the sentence from "Welcome" to "tomorrow" in all six, missing words such as "calm"
(heard as "column"); the published Kokoro Heart preview gives 30 of 34 the same way. No half-second piece of any preview matches its reference recording (highest correlation 0.63; a copied piece gives 1.00). **Nobody has listened to these six: the
owner's approval in A does not cover them.** The 14 earlier previews and the six reference recordings are byte-identical to before; no Edge or Kokoro preview was made again, nothing was downloaded.

**D. The gallery (E3).** 20 rows, 20 previews, no placeholder. Each link is relative, `<file>.wav?raw=true`: GitHub resolves it on the branch, tag or commit the page is read from and answers with the
file itself, so the links hold after an integration into `master` too. Before, all named `f7963c31`, which predates the six files. *Limit, for the owner:* the packaged `README.md` was written before this: it says the OmniVoice voices "have no samples yet" and
links the gallery at that old commit. It is part of both accepted archives, so it was not changed; the release notes say it.

**E. The candidate (E4).** `ec2df9af` stays the packaged source and both archives stay as they are (16.87 A). Every change of P09-E is a document, a developer tool, a test or a gallery file, none of which a release ships; a new test builds both archives with
the gallery's files committed beside the application and finds none of them inside. The release notes carry the approvals, the deferred corrections and the conditions not tested.

**F. Verification (HOME-PC, over the preview work before its commit).** `focused` `2026-12-23_090512_focused_f278` (12 modules) **PASS**: 835 passed, 6 skipped within policy, 0 failed; `focused` `2026-12-23_090509_focused_bdea` (`test_release_packaging.py`)
**PASS**: 321 passed, 0 failed. `changed` `2026-12-23_090429_changed_4c9a`: **NOT RUN**, it has no route for the gallery's files and refused to plan; the gate was not changed for it. The 20 links, followed from GitHub's own page of the working branch,
all gave the WAV with its recorded hash. **HOME-MacOS**, on `6e87e7f9` (its session's report): `focused` `2026-12-23_091341_focused_c98c` **PASS** (290 passed), `focused` `2026-12-23_091412_focused_fb05` (`test_release_packaging.py`) **PASS** (324 passed), `quick`
`2026-12-23_091558_quick_e5ec` **PASS**; the 20 WAVs, the six references and both archives have their recorded hashes; it confirmed the table in C, except the words read back, with its own script. Ruff clean; `inventory.py check` 0 problems, 270 features. No full gate, installation or scaling run was repeated: no packaged byte changed.

**G. Prepared for E5 and E6, not done.** `master` (`cf2ab5b0`) has one commit this branch does not: the owner's deletion of the three files in `files/codex-summary-for-remote-access/`. A merge computed in memory has no conflict and differs from this branch by
that deletion alone; every packaged path equals `ec2df9af`. The two have diverged, so an ordinary merge commit is needed. Nothing needs the three files; `GATE.md`, `files/documentation-history/README.md` and `Briefing.md` mentioned the folder as present (corrected just before the merge, 16.91); `verify.py` names it as a path prefix of its `docs` class, which does no harm without the folder. E6 is `release.py promote files/releases/candidates/v0.9.0-ec2df9af2f38 --commit ec2df9af2f3859a1c9e5d3dec45639d28efd1441`, into `files/releases/AudiobookTool-v0.9.0/`, which does not exist yet.

**Not self-accepted.** Overall accepted progress stays 90% and P09 80% until planning reviews this record.

### 16.90 Next action — the owner's word on E5 and E6 (given 2026-12-23: 16.91)

E5 (merge into `master`) and E6 (local promotion) each need the owner's explicit authorization. A tag, a GitHub release and an upload are not part of P09-E and are not authorized; v0.9.0 is not released.

### 16.91 P09-E5 and E6 outcome — integrated into `master`, promoted, attached to the draft release (2026-12-23; accepted by planning the same day, 16.95)

**A. Recorded from planning and the owner.** Planning independently reviewed E0 to E4: it retrieved the six OmniVoice previews from GitHub, recomputed their hashes, verified their formats and **accepted the 20 of 20 gallery**. **The owner authorized E5 and E6.** The
message's assignment text said to leave the existing draft release untouched and to upload nothing; the owner's own line after it asks for the two ZIPs to be attached to exactly that draft and for it to stay a draft. The later, specific line was followed: two files were attached
and nothing else in the draft was changed. Not authorized and not done: a tag, publication, a move of `0.9.0` or another protected ref, a change of the archives, a storage cleanup.

**B. Integration (E5).** `master` was at `cf2ab5b0f0bd40d899725b720e9b92047e6f648a`, the merge base `bcd9061c`, with that one commit of its own (the owner's deletion of `files/codex-summary-for-remote-access/`). `c665e1a4` on the working branch corrected the plan's attribution of the
macOS check and three mentions of that folder. The merge commit is **`12a2ad4201358e77967b0259ed36ff980cc3f879`** (tree `1a588247c4c8a2999f315eb58caf5fe1623f22b0`; parents `cf2ab5b0`, `c665e1a4`; Elijah Matthew, no trailers): no conflict, both histories kept, and its only
difference from the working branch is that deletion. It was made and checked locally, then pushed as a fast-forward to `master` and to `feature/p08-compatibility-regression`. Every packaged path equals `ec2df9af`; all 222 members of each accepted archive equal the merge's own files.
All 20 preview links, followed from GitHub's page of `master`, give the WAV with its recorded hash. `0.9.0` (`45785a38`) and every other branch and tag did not move.

**C. Promotion (E6).** *HOME-PC:* `release.py promote … --commit ec2df9af2f3859a1c9e5d3dec45639d28efd1441` moved the original pair to the ignored `files/releases/AudiobookTool-v0.9.0/`; both ZIPs and the manifest (SHA-256 `f25178d8…`, source `ec2df9af`, tree `a0fe0cea`) are byte-identical to
before. The other seven candidate folders are unchanged. *HOME-MacOS* (reported by its session, 2026-12-23 15:59 UTC, after the owner's authorization there): **PASS**, the same command and target folder at `db750894`; the same two hashes, 222 members each without a CRC error; names, sizes, hashes and modification times as before the move. Its manifest (1,088 bytes, SHA-256 `2e23d2da…`) differs in the `toolchain` block alone, because each machine built its own pair. Its other candidates are unchanged.

| Archive | Bytes | SHA-256 |
|---|---|---|
| `AudiobookTool-Windows-v0.9.0.zip` | 5,004,593 | `2068c8de8263010a18df7805a19482e1c7b26d349d78b47902037b0acff282bc` |
| `AudiobookTool-MacOS-v0.9.0.zip` | 5,005,112 | `e5cc1d6e939c1ff3e600e7fabcbc8bb8d478aacceb1d707f2282ac132c3f22f7` |

**D. The draft release.** The owner's draft for `v0.9.0` (target `master`) had no file. Both promoted ZIPs are attached; GitHub's digests and the files downloaded again equal the table. Compared field by field, only its files and its change time differ: title, notes, tag name and target are the
owner's, it is still a draft, and no tag exists.

**E. Verification.** `changed` `2026-12-23_092729_changed_24cc` on the corrections: 957 passed, 0 failed, **FAIL** on `doc-links` alone (Q17). On the merged tree: `tests/repository` without the packaging module 107 passed, the preview and label tests 198 passed, `quick` **FAIL** on `doc-links`
alone (Q17); in the committed tree none of the 31 relative links of nine documents is broken. No full gate, installation, narration or scaling run: no packaged byte changed. Every earlier verdict and qualification stays as recorded (Q1's FAIL, Q17, Q19 open, Q20).

### 16.92 Next action — the owner publishes, or not (published 2026-12-23: 16.93)

Publishing the draft is the owner's step. GitHub then creates the tag `v0.9.0` on the tip of `master` at that moment. After a publication: date the release notes and the Changelog heading, and correct the documents that call v0.8.2 the published release. Open and the owner's: the opinion of the six new
previews, the disposable installed copies (16.87 I), and when the deferred corrections (16.89 A) are made. Accepted progress is planning's to advance.

### 16.93 After the integration — v0.9.0 is published, and 13 merged branches are gone from GitHub (2026-12-23; observed and recorded, done by neither agent session)

**A. The publication.** **v0.9.0 is published** (2026-12-23, 15:40:51 UTC, stable, latest; tag `v0.9.0` at `40e20ac8`): the owner's draft release was published under the owner's GitHub account, by neither agent session; publishing was the step the owner had kept for themselves. Release: https://github.com/elmatthe/audiobook-creation-tool/releases/tag/v0.9.0. Read from GitHub afterwards: title and notes are the draft's; the tag names
`40e20ac81adfae6b7d2817f102cc1b0adf66ac53`, then the tip of `master`; both files, downloaded from their public addresses, have the hashes in 16.91 C. That tagged commit still calls v0.9.0 unpublished, because it was written before; the packaged files are not affected.

**B. The branches.** Between 15:38:12 and 15:38:26 UTC, after the merge and before the publication, 13 branches were deleted on GitHub under the owner's account, one at a time: `0.8.2` (`e5433d08`), `0.9.0` (`45785a38`), `feature/p04-bc-candidate` (`0cd41c7b`), `feature/p05-shared-services` (`2d84ad97`), `feature/p06-feature-refactoring`
(`45466b82`), `feature/p06b-mp3-refactoring` (`e1e6ab00`), `feature/p06c-m4b-maker-refactoring` (`1a031b00`), `feature/p06d-m4b-converter-refactoring` (`a1f0bffb`), `feature/p06e-m4b-metadata-refactoring` (`d59ee7d6`), `feature/p06f-tts-refactoring` (`37a45b55`), `feature/p06-closeout-macos` (`f31376ca`),
`feature/p06-closeout-windows` (`a905c4a0`) and `feature/p07-developer-experience` (`d654fe6d`). Neither agent session did it; the owner was asked. Every one of these commits is contained in `master`, so none is lost, and every earlier tag is unchanged. Nothing was restored. 16.91 B, which says that no other branch moved, is true of the merge itself.

### 16.94 Next action (reviewed 2026-12-23: ACCEPTED, 16.95)

*Open:* planning's independent review of E5 and E6; the closeout is not self-accepted. *The owner's:* the opinion of the six new previews, the branches in 16.93 B, the disposable installed copies (16.87 I), and when the deferred corrections (16.89 A) are made. Accepted progress is planning's to advance.

### 16.95 Final acceptance — P09 and ACT v0.9.0 accepted with qualifications (planning, 2026-12-23)

**A. Planning's verdict, recorded.** P09-E5: **ACCEPTED**. P09-E6: **ACCEPTED**. Complete P09-E: **ACCEPTED**. Complete P09: **ACCEPTED WITH QUALIFICATIONS**. Complete ACT v0.9.0: **ACCEPTED WITH QUALIFICATIONS**. Overall accepted implementation **100%**; P00 to P09 **100%**; release publication **complete**. Reviewed closeout commit: `c5503295a36317628652b4a7c4bb1f5167c069a8`. This is a qualified acceptance and not an unqualified verification PASS.

**B. Identities.** Tag `v0.9.0` at `40e20ac81adfae6b7d2817f102cc1b0adf66ac53`; archive source `ec2df9af2f3859a1c9e5d3dec45639d28efd1441`; merge into `master` `12a2ad4201358e77967b0259ed36ff980cc3f879`; both archives as in the table of 16.91 C, 222 members each, promoted on both machines to `files/releases/AudiobookTool-v0.9.0/`.

**C. What rests on what.** *Verified on GitHub, by reading it:* the commits and refs, the merge, tag `v0.9.0`, the published release and the SHA-256 of both of its files (planning reviewed the completion reports and the commits; HOME-PC's session read the refs and downloaded both files). *Reported by the native agents, not independently verified:* what exists on the two machines alone, that is the promoted folders, each machine's manifest, the 222 members per archive, the CRC checks and the state of each checkout.

**D. Kept without alteration.** macOS full gate `2026-12-23_005957_full_bb0b` **PASS**; Windows full gate `2026-12-23_014834_full_b566` **FAIL** (the owner's Q1 exception); Windows `m4b-scaling` `2026-12-23_030311_qualification_e958` **PASS**; Q17's `doc-links` **FAIL**; Q19, open; Q20, the accepted performance trade-off; every other qualification and disposition; every NOT RUN, skipped and excluded scenario; the deferred corrections of 16.89 A; the retained legacy OmniVoice proof mechanisms (Q3). Only planning's review, the last part of Q6, is discharged.

**E. The owner's, none of it blocking.** Listening to the six new OmniVoice previews, which are published and which the owner has not listened to; whether the 13 branch deletions of 16.93 B were theirs (no authorization is inferred, nothing is restored and nothing more is deleted); the disposable installed copies (16.87 I); when the deferred corrections are made. No further implementation is assigned.
