# Audiobook Creation Tool — v0.8.2 Developer Experience Upgrade

> Active implementation plan. Authoritative location since v0.8.2 Phase 0A: `files/plans/Developer-Experience-Upgrade.md` (moved from `md-instructions/`; no other active copy exists).
> **Revision 51 (2026-12-01, complete macOS partition remediation, Claude Code):** The whole macOS partition was run for the first time on a uv-built candidate (17,377 nodes) and every failure classified: 5 defects corrected (the TTS outline roles on Aqua; maximize, where by owner decision a larger Mac window never shrinks a list and TTS keeps its split arrangement; the first-run journey's base Python, now production's pinned one; a dev tool's refusal reason), 17 stale fixtures corrected, 7 Windows-minimum layout assertions made platform-aware, 3 routine-sandbox artifacts and 2 unreproduced one-offs recorded. Every Darwin skip rule is now exact (node ids, verified counts, 550 events, five new rules). Independently reviewed (all notes taken). [Disposition](ACT-v0.8.2-Phase9A-Review.md#complete-macos-partition-remediation-revision-51-claude-code-2026-12-01)
> **Revision 50 (2026-12-01, admission closeout and native macOS acceptance, Claude Code):** The Revision 49 cleanup-budget correction is independently accepted with its native controls reproduced (RED 6.84 s on the Revision 48 helpers, GREEN, R49-M1..M3 killed, the prototype unchanged), closing the A5-M implementation review. By owner decision (A) the `tts.kokoro-local` applicability probe now asks the candidate's own managed Kokoro environment and pinned model through the production readiness checks, in an isolated child; the darwin judge is unchanged. By owner decision (B) the exact win32 rule `a5m-posix-stage-darwin-only` (29 node IDs) lets the Windows manifest run the admission module whole. Natively, the owner's first `--admission-init` exposed a POSIX lock-before-create defect, corrected (POSIX creates, then locks; independently accepted), and a census showed the full macOS partition exceeds the Darwin skip policy, so the admitted full run awaits an owner policy decision. [Disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-admission-closeout-and-native-macos-acceptance-revision-50-claude-code-2026-12-01)
> **Revision 49 (2026-12-01, final admission review and release-scope closeout, Claude Code):** The Revision 48 corrections are independently accepted and their native controls reproduced (the two recovery REDs needed a faithful function-level substitution). The POSIX cleanup-budget overrun was reproduced and corrected by one shared monotonic cleanup deadline inside the admitted reserve (agent-verified; needs independent review). By owner decision macOS continuous-route FFmpeg build qualification and its 17 real-media proofs move to v0.9.0 under an exact Darwin rule; production and Windows are unchanged. The owner's 3,282-track, 13-book MP3 shape is a required HOME-PC acceptance. HOME-PC keeps one canonical repository after merge. The Darwin-only admission tests need an owner-approved win32 skip rule before the Windows full run. [Disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-final-admission-review-and-release-scope-closeout-revision-49-claude-code-2026-12-01)
> **Revision 48 (2026-12-01, independent A5-M review, Claude Code only):** Revision 47 is independently reviewed and its native prototype reproduced. Three integrity gaps were reproduced natively and corrected. An unreadable process observation is now unknown, never an end or an absence. Interrupted recovery takes its own census from the stage's coalition and boot, which are recorded before launch. A recycled session number is never owned. The POSIX contract is `act-admission-posix/2`. The guarded-report and OmniVoice fixtures are corrected. The corrections await a fresh-Claude review; production admission, native qualification and real full verification remain NOT RUN. The Windows manifest is committed. The M4B decision is owed. Post-merge HOME-PC storage cleanup is a separate assignment. [Review](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-a5-m-independent-review-and-corrections-revision-48-claude-code-2026-12-01)
> **Revision 47 (2026-12-01, macOS A5-M ownership handoff):** The Revision 46 false clean is reproduced and eliminated for admitted POSIX stages: a held stage session, a pre-effect reservation/registration/acknowledgement handoff for intentional detachments, identity-only cleanup and a coalition census whose doubts keep the attempt unresolved. A5-M is integrated under the POSIX contract `act-admission-posix/1` and agent-verified, awaiting independent review; production admission is not initialized. The ten macOS synthetic fixture cases (and their whole synthetic qualification family) pass through a declared host routing that leaves production platforms unchanged. [Disposition, manifests and native route](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-a5-m-ownership-handoff-and-synthetic-routing-revision-47-claude-code-2026-12-01-for-codexs-independent-review)
> **Revision 46 (2026-12-01, accelerated release closeout):** Windows strict offline boundary, B2, AppContainer feasibility and dependent proof move to v0.9.0 by owner decision. Both named scenarios stay BLOCKED. Independent review closes 9A-04 at tested desktop scope and accepts the exact Darwin rule. A5-M's native filesystem primitives passed, but detached-process cleanup is unproved through supported heavyweight paths. macOS admission stays BLOCKED. [Disposition and release manifest](ACT-v0.8.2-Phase9A-Review.md#phase-9-accelerated-release-closeout-and-macos-admission-revision-46)
> **Revision 45 (2026-12-01, macOS Darwin confirmation and native 9A-04 investigation):** The exact Darwin work-area rule is confirmed natively (focused PASS with exactly its two skips). The native No-only consent investigation did not reproduce 9A-04 in the tested configuration: the real dialog was fully inside the work area, the owner's No returned False and was cached, and nothing was downloaded. No production change. Closure awaits planning and independent review. [Disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-darwin-confirmation-and-native-9a-04-consent-investigation-revision-45)
> **Revision 44 (2026-12-01, Windows routine closeout):** Codex independently accepts the 24 Revision 43 fixture corrections. The consolidated HOME-PC regression passed at routine scope. The exact Darwin work-area skip policy awaits its three-node native Mac confirmation during the next authorized assignment. Finding 9A-03 remains OPEN for 17 M4B continuous-route proofs and native first-run force quit. [Windows disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-routine-closeout-revision-44)
> **Revision 43 (2026-12-01, Phase 9 macOS routine fixture completion):** Codex's spaCy ownership correction (`43f1d08`) is independently accepted at macOS routine scope, with no material defect and no production change. All 24 residual cases pass after test-only corrections (`88f8904`), completing the identified routine fixture campaign at macOS implementation scope; it awaits Codex's independent review and the consolidated 16-module HOME-PC regression (NOT RUN). Finding 9A-03 remains OPEN (17 M4B continuous-route proofs, native force quit). See [the disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-completion-and-independent-spacy-review-revision-43).
> **Revision 42 (2026-12-01, independent macOS routine review):** Revision 41's 98 original fixture corrections are independently accepted at macOS routine scope. The exact adjacent census supports 174 additional passes and 24 residual cases. Under the owner's Option B, the spaCy acquisition unit checks Kokoro interpreter ownership before wheel acquisition and before uv under its runtime lock. The two original cases pass on macOS. The new production guard awaits separate independent review and the exact HOME-PC follow-up. Finding 9A-03 remains OPEN. See [the disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-disposition-and-spacy-ownership-revision-42).
> **Revision 41 (2026-12-01, Phase 9 macOS routine fixture campaign, agent-verified, awaiting Codex's independent review):** On HOME-MacOS, 98 of the 100 remaining routine cases are corrected in tests alone (`8604707`; no production, policy or skip change): the Windows-simulating sandbox now meets Windows-only native seams with host-backed or host-answered stand-ins, and the cold-import, path-shape and retry-policy fixtures are scoped to what they test. The two spaCy interpreter-link variants are BLOCKED and return to planning (their pre-5C contract has no equivalent at the current spaCy unit). The adjacent census found 198 further macOS failures in seven sandbox-consumer modules that the ledger never listed; 174 now pass, 24 return to planning. 9A-03 remains OPEN. HOME-PC follow-up is NOT RUN. See [the disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-campaign-revision-41-claude-code-2026-12-01-for-codexs-independent-review).
> **Revision 40 (2026-12-01, Windows-native follow-up):** The exact HOME-PC regression independently accepts Revision 38 at Windows routine scope. All 399 nodes were accounted for, with 271 passes and 128 approved skips. Finding 9A-05 remains closed at native macOS routine scope, and 9A-03 remains open. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real full verification remain NOT RUN. See [the Windows disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-native-follow-up-revision-40).
> **Revision 39 (2026-12-01, Phase 9 macOS independent review):** Revision 38 is independently accepted at bounded macOS routine scope. Finding 9A-05 closes at native routine scope. Finding 9A-03 remains open with 100 routine cases, 17 M4B continuous-route proofs and one native desktop test. HOME-PC is NOT RUN. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real full verification remain NOT RUN. Return to planning for the exact Windows control and remaining macOS assignments.
> **Revision 38 (2026-11-30, Phase 9 macOS routine remediation):** The owner approved portable Zig for the later Windows AppContainer feasibility attempt and deferred that attempt (no isolated network peer). It is not done, and the Windows offline requirements are unchanged. On HOME-MacOS, finding 9A-03's dialog-containment collection error, the uv-era own-base fixture debt (110 cases) and two portable contract drifts were reproduced and corrected in tests and policy (`5932fd0`; no production source changed). The owner approved an exact nine-node darwin skip rule. 9A-05's stderr regression passed natively. 100 Windows-simulation cases, 17 M4B real-media proofs and one desktop test remain open with exact manifests. 9A-03 is not marked resolved. Both Windows scenarios and macOS heavyweight admission remain BLOCKED. See section 9.
> **Revision 37 (2026-11-30, Phase 9B-2):** The owner-approved test-contract correction closes Phase 9B-2 and independently accepts 9A-07 at Windows source and inert-verification scope. Routine stand-ins verify scenario routing and evidence. Separate real-runner refusal checks cover all four scenario entrypoints. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real full verification remain NOT RUN. The production admission authority is uninitialized. See section 9.
> **Revision 36 (2026-11-30, Phase 9B-2):** Independent review corrected defects in heavyweight admission and verified the Windows mechanism with inert controls. Phase 9B-2 and 9A-07 remain open for planning because the two withheld full-run nodes expect real runners in synthetic fixtures to produce scenario verdicts. Those runners refuse before effects. The production control directory is uninitialized. Both Windows scenarios and macOS admission remain BLOCKED. Native qualification is NOT RUN. See section 9.

> **Revision 35 (2026-11-30, Phase 9B-2):** reduced heavyweight admission (A5-W, A6-R; finding 9A-07) is implemented (agent-verified with routine and native inert evidence, awaiting Codex's independent verification; 9A-07 is not marked resolved): one owner-supervised console authorization admits exactly one exactly bound attempt under the machine-wide lock and protected control directory, consumed at admission and never refunded, with stages bound to their own jobs, budgets, honest terminal records and manual recovery. No heavyweight attempt was made. Both Windows scenarios remain BLOCKED, macOS admission is BLOCKED (A5-M) and native qualification is NOT RUN. See section 9.
> **Revision 34 (2026-11-30, independent Phase 9B-1U):** B1, C1 and A1/C1 accepted at source and routine scope after bounded corrections. The current contracts are fresh-windows/4 and optional-engines/4. Close Phase 9B-1 and return for planning review of reduced heavyweight admission. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN. See section 9.
> **Revision 33 (2026-11-30, Phase 9B-1U):** qualification contract closure is implemented (agent-verified with routine evidence, awaiting Codex's re-verification): the operation job's release is the kernel's answer and a refused launch reports its own cleanup (`fresh-windows/3`); receipts and model records reached by the qualification's readiness probes are read held, once; the optional-engines expectation is complete, derived in isolation from the candidate's committed source and checked with the candidate's drift before launch (`optional-engines/3`). 9B-1F-B2 and the boundary lifecycle stay outstanding; both scenarios BLOCKED. See section 9.
> **Revision 32 (2026-11-30, independent Phase 9B-1T):** Acceptance withheld over operation release evidence, path-based qualification receipt reads, and candidate derivation provenance and completeness before launch. The original stale-PID route is removed, held content reads passed replacement controls, and both acceptance paths reject the original substituted asset record. Both Windows scenarios remain BLOCKED. Native qualification is NOT RUN. See the [independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1t-independent-re-verification).
> **Revision 31 (2026-11-30, Phase 9B-1T):** ownership and candidate identity corrections are implemented (agent-verified with routine evidence, awaiting Codex's re-verification): the qualification's intended sync runs in an operation Job Object owned before it executes and the scoped stop acts only on that proved ownership; protected readings hold every folder they walk; optional-engines evidence is anchored to an expectation the gate derives from the exact candidate and binds to the run (`fresh-windows/2`, `optional-engines/2`). 9B-1F-B2 and the boundary lifecycle stay outstanding; both scenarios BLOCKED. See section 9.
> **Revision 30 (2026-11-30, independent Phase 9B-1S):** Source and routine baseline acceptance withheld over scoped stop ownership and optional-engine protected file identity and path integrity. Scenario C and the quick reader passed bounded re-verification. Both native scenarios remain BLOCKED. See the [independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1s-independent-re-verification).
> **Revision 29 (2026-11-30, Phase 9B-1S):** semantic qualification integrity is implemented (agent-verified with routine evidence, awaiting Codex's re-verification): both acceptance paths judge what the retained facts say, operation-bound stop attribution, the intended cache miss and state-aware recovery, protected paths and both content readings retained, and the quick-mode retained reader. 9B-1F-B2 and the boundary lifecycle stay outstanding; both scenarios BLOCKED. See section 9.
> **Revision 28 (2026-11-29, independent Phase 9B-1F):** Source and routine baseline acceptance withheld. Records the remaining evidence and offline launch defects, approved AppContainer feasibility direction and protected-content scope, and the reduced 9A-07 admission boundary. See section 9.

> **Revision 27 (2026-11-29, Phase 9B-1F):** the final Windows qualification adapter remediation is implemented (agent-verified with routine evidence, awaiting Codex's re-verification): exact scenario verdicts, same-operation stop attribution, offline arms BLOCKED until an approved per-run boundary exists, Scenario C routing and recovery, optional-engine prerequisites and content integrity. Recorded under section 9, Phase 9B-1F. No requirement changes.
> **Revision 26 (2026-11-29, independent Phase 9B-1 re-verification).** The Windows worker and bounded adapter corrections passed routine controls. Exact verdict evidence, interrupted sync attribution, offline enforcement and recovery routing require planning disposition before native qualification. See the [independent record](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1-independent-re-verification).
> **Revision 24 (2026-11-29, Phase 9A):** owner decisions, exact-ID darwin skip, independent findings and the planning-review stop are recorded under section 9.
> **Revision 25 (2026-11-29, Phase 9B-1):** the Windows remediation of independent findings 9A-01, 9A-06 and 9A-02 is implemented (agent-verified with routine inert evidence, awaiting Codex's re-verification); recorded under section 9, Phase 9B-1. No requirement changes.
> Requirements finalized 2026-11-25 after eight scoping batches (40 approved decisions).
> **Revision 2 (2026-11-25): repository-grounded readiness review by Claude Code** (pre-Phase 0, planning only). Revision 2 corrects baseline facts, adds file touchpoints, prerequisites, transitional-state rules, failure modes and exit criteria, and moves unresolved feasibility questions into named checkpoint experiments. It does not overturn any owner-approved decision; alternatives that would are listed under "Owner decisions" for explicit approval.
> **Revision 3 (2026-11-25, Phase 0A): the planning chat's independent review corrections**, applied by Claude Code: D-5 resolved (local-only AI Workspace), D-7 resolved (v0.8.1 published), the plan-location convention (`files/plans/`), the canonical-workspace facts, transitional distribution compatibility (every migration checkpoint keeps the distribution builder working), a genuine A1 comparison in Phase 3, Decisions/Changelog readability in Phase 0B, and the Revision 2 test-reporting record. All 40 approved decisions and later owner requirements stand except where Revision 3 states that it supersedes them.
> **Revision 4 (2026-11-25, Pre-Phase 1A): owner decisions recorded.** D-1 approved (`C:\ACT-Dev`), A5 and A6 approved in principle, DOC-1 (Phase 2 historical documentation archival) approved, and the fixed requirement that the main application environment is always `.venv/` directly inside the ACT application root; Phase 3's A1 comparison concerns independent engine environments only. Revision 4 also records the Phase 0B independent-review corrections. Nothing else changes.
> **Revision 6 (2026-11-27): verification simplification by owner directive.** The universal routine envelope of Revision 5 amendments R1-R3 is retired; Phase 1A is closed by one consolidated simplification checkpoint (routine 1A-3 folded in), 1A-2 is reduced and deferred until a heavyweight run needs it, and 1B's release-only parts move off the critical path. The record and the checkpoint dispositions are in "Verification simplification (Revision 6)" below Phase 1A; where this revision and an earlier one disagree on verification, Revision 6 governs. Product objectives and every application requirement are unchanged.
> **Phase 2 completed (2026-11-27):** classified repository cleanup and DOC-1 archival, agent-verified; the record and the Phase 3A starting requirements are under Phase 2. No revision of requirements.
> **Phase 3A completed (2026-11-27):** Windows uv feasibility on HOME-PC, agent-verified; the record is under Phase 3 and the full report is `files/plans/ACT-v0.8.2-Phase3A-Windows-uv-Feasibility.md`. A1, A2, A4/D-8 and the uv pin await the owner; nothing in production changed. No revision of requirements.
> **Revision 7 (2026-11-27, Phase 3B): owner approvals of the Phase 3A proposals recorded, and native macOS feasibility completed on HOME-MacOS** (agent-verified). Approved: uv 0.13.10 (subject to native macOS compatibility: proved); A2 (exact pinned CPython/PBS build through ACT-owned download metadata); A1 (independent sibling engine environments `ACT_ROOT/.venv-engines/<engine>/`, the base stays `ACT_ROOT/.venv/`; the engine part of the 2026-11-13 nested layout is superseded); A4/D-8 (Windows `copy`, base repair cache retained, no persistent Qwen3/OmniVoice package cache by default; macOS `clone` subject to native proof: proved); bytecode compiled at install; the Windows OmniVoice installation proof moves to 5B; native macOS feasibility before Phase 4 (done). Offline-repair limits for engines whose artifacts are not retained stay documented. The 3B record is under Phase 3; the report is `files/plans/ACT-v0.8.2-Phase3B-macOS-uv-Feasibility.md`. Phase 4 is next.

> **Revision 8 (2026-11-27, Phase 4): production uv-based base provisioning implemented** (agent-verified on Windows). The owner approved
> D-6 (a contained `curl.exe`/`certutil`/`tar.exe` fallback, no PATH Python) in the Phase 4 prompt. The record is under Phase 4.
> **Revision 9 (2026-11-27, Phase 4 native macOS acceptance on HOME-MacOS):** the macOS verification procedure ran (agent-run, owner-supervised
> app launch, not independent): every step PASS after five small corrections (the moved-copy launcher route, the test guard's macOS stdlib
> bytecode, a person's download answer asked once, and two message fixes), D1-D3 confirmed natively, the census gap closed. The temporary
> procedure file was retired after its results were recorded (Phase 4 record, `Handoff.md`). **Phase 4 is complete; next is Phase 5A on
> HOME-PC**, after the small Windows regression the macOS corrections owe (Handoff).
> **Revision 10 (2026-11-27, Phase 5A on HOME-PC; agent-verified, not independently reviewed):** the owed Windows regression ran; the D-6
> cold fallback was proved (one defect fixed); the engine registry and shared engine provisioning were built and Qwen3 moved to uv in
> `.venv-engines/qwen3` with its earlier engine kept working until the new one is proved. No requirement changed. The record is under 5A;
> **next is Phase 5B (OmniVoice)** on its own prompt, after the owner reviews 5A.
> **Revision 11 (2026-11-28, Phase 5B on HOME-PC; agent-verified, not independently reviewed):** OmniVoice moved to uv in
> `.venv-engines/omnivoice` from its own locked project (exact v0.8.1 parity: 88 Windows and 86 macOS artifacts), the model manifest
> now holds the model only, and an earlier engine is kept working until the new one is proved. No requirement changed. The record is
> under 5B; **next is the combined native macOS acceptance of 5A and 5B on HOME-MacOS** (Handoff), then 5C on its own prompt.
> **Revision 12 (2026-11-28, combined native macOS acceptance of 5A and 5B on HOME-MacOS; agent-run, one owner-supervised launch,
> not independently reviewed):** the 5A regression ran (no production defect; four test-portability defects of 5A/5B corrected: seven failing ids and 19 unexpected skips;
> the pre-existing Windows-only test debt accounted by id against 930ade9); OmniVoice installed natively through the production
> `build_engine` (86/86, clone, bytecode, no cache), cancelled once, proved with the real model load on MPS float32, one real
> synthesis smoke, a damaged file found and a repair completed; the earlier nested engine kept working and was retired whole; one
> macOS ZIP built and inspected. No requirement or production code changed. The record is under 5B; **next is Phase 5C (Kokoro) on
> HOME-PC** on its own prompt.
> **Revision 13 (2026-11-28, Phase 5C on HOME-PC; agent-verified on Windows, not independently reviewed):** Kokoro moved to uv in
> `.venv-engines/kokoro` from its own locked project (exact v0.8.1 parity: 99 Windows / 97 macOS packages, A3) through the app's shared
> package cache; spaCy's English model follows it; Kokoro left the base; the worker is Kokoro's only route on every platform, with
> Windows Job-Object Cancel (D17 superseded for Kokoro); the gate's `deps` check moved to `uv lock --check` (the frozen-parity seam's
> criterion met). No requirement changed. The record is under 5C; **next is Phase 5D (Chatterbox) on HOME-PC**, then one combined native
> macOS acceptance of 5C and 5D.
> **Revision 14 (2026-11-28, Phase 5D on HOME-PC; agent-verified on Windows, not independently reviewed):** the approved 5C corrections
> landed (a Kokoro worker takes the runtime-use lock before it loads or admits anything; the spaCy install holds it too); Chatterbox
> Turbo moved to uv in `.venv-engines/chatterbox` from its own locked project (exact v0.8.1 parity: 113 Windows packages, A3; Windows
> only) through the app's shared package cache; Chatterbox left the base (32 pins, 98 packages per platform; 29 Windows / 28 macOS
> packages remain); the worker is Chatterbox's only route, with Windows Job-Object Cancel (D17 superseded for Chatterbox); its
> environment has its own install-depth rule. No requirement changed. The record is under 5D; **next is one combined native macOS
> acceptance of 5C and 5D on HOME-MacOS** (Handoff checklist), then Phase 6 on its own prompt.
> **Revision 15 (2026-11-28, combined native macOS acceptance of 5C and 5D on HOME-MacOS; agent-run, one launch with the owner
> away from the screen, not independently reviewed):** no production defect. Natively: the reduced 28-package base from a macOS ZIP of
> `e8f0f02`; Kokoro through the production acquirer (97 packages plus spaCy's English model, clone, offline from the cache, proved,
> receipt); the migration from a `710d2a1` base; repairs; the runtime locks; real Kokoro on CPU float32 with Cancel ending the worker's
> process group in 0.11 s; Chatterbox refused and never offered; Qwen3 refused. Corrected: four stale or POSIX-only test defects of
> 5C/5D and the macOS Kokoro size (now measured). Five Windows-only test bodies skip under reasons the darwin policy does not name: left
> out of the selection, the policy unchanged (owner decision, Handoff). The record is under 5D; **next is Phase 6 on HOME-PC** on its
> own prompt.
> **Revision 16 (2026-11-28, Phase 6 on HOME-PC; agent-verified on Windows, not independently reviewed):** the pip era is retired (the
> v0.8.1 package lists and their generator, every pip path, the never-wired v3 optional-setup stack by owner decision); each
> `pyproject.toml` + `uv.lock` is the only package list and the app reads versions, files and sizes from the locks. A person can remove
> what earlier versions left behind (Preferences & Data, listed with sizes, removed only after a Yes, under the environment lease). A
> native migration rehearsal from a genuine v0.8.1 install found and fixed three defects (a repair now moves Kokoro and Chatterbox out
> before it replaces their base; Kokoro's eSpeak data from a Windows folder with a non-ASCII name; a stale eSpeak link after a move).
> The earlier interpreter, nested and sibling engines and the v0.8.1 recognition stay as migration capability (Decisions). No
> requirement changed. The record is under 6; **next is the native macOS acceptance of Phase 6 on HOME-MacOS** (Handoff checklist),
> then Phase 7 on its own prompt.
> **Revision 17 (2026-11-29, native macOS acceptance of Phase 6 on HOME-MacOS; agent-run, GUI steps agent-observed, not owner-observed,
> not independently reviewed):** every step of the Handoff checklist ran natively in disposable roots. Both planning-review findings were
> confirmed and corrected: the earlier interpreter's retirement now fails closed on an incomplete or unreadable inventory and protects a
> recoverable `.venv.replaced`'s engines, and off Windows a Python layout's own file links no longer keep it (a Mac could never retire
> it); the eSpeak temporary fallback is named for its installation. The refused-repair wording and a developer-tool defect
> (`speech_ab.py probe`) were corrected. No requirement changed. The record is under 6; **next is Phase 7** on HOME-PC on its own
> prompt, which first runs the small Windows regression this acceptance owes (Handoff).
> **Revision 18 (2026-11-29, Phase 7 on HOME-PC; agent-verified on Windows, not independently reviewed):** the Windows regression the
> Phase 6 macOS acceptance owed passed (gate and native). VERSION is 0.8.2 (D-7; a metadata-only re-lock, no dependency moved).
> `release.py` packages one exact commit's Git blobs, never the working tree, deterministically (byte-identical repeat builds and LF or
> CRLF checkouts on one toolchain), stages the pair in `dist/candidates/<tag>-<commit[:12]>/` with a manifest and promotes it whole by
> one rename, never overwriting. The README is a user guide with native, narrowly scoped unblock guidance and a real Windows screenshot
> (the macOS one is pending natively); its verification history moved to `files/release-history/`. No requirement changed. The record is
> under 7; **next is the native macOS follow-up of Phase 7 on HOME-MacOS** (Handoff checklist), then Phase 8 on its own prompt.
> **Revision 19 (2026-11-29, native macOS follow-up of Phase 7 on HOME-MacOS; agent-run, Gatekeeper steps owner-performed, not
> independently reviewed):** both planning-review findings were confirmed natively and corrected (`27bcb48`): the publishing rename
> refuses any existing destination in the same system call (macOS `renamex_np` with `RENAME_EXCL`; Windows' rename; refused on any
> other platform), so an empty folder appearing after the check is no longer replaced; members colliding by a folder prefix (a file
> where another needs a folder, or one folder spelled two ways, by case or Unicode form) stop the build. A macOS-only fixture defect
> (28 of 221 packaging tests failing on pristine `5f4898a`) was corrected. The macOS-built pair of the same packaged content is
> byte-identical to the Windows-built one (zlib 1.2.12 versus 1.3.2); the real "Open Anyway" screenshot (`d0b04d6`) and the README's
> native corrections (`db7fd29`) landed. No requirement changed. The record is under 7; **next is Phase 8** on its own prompt (its
> Windows start runs the changed packaging tests natively; Handoff).
> **Revision 20 (2026-11-29, the Windows part of Phase 8 on HOME-PC; agent-run, the owner's consent and security steps performed by
> the owner, not independently reviewed):** the packaging regression Revision 19 owed passed natively (every occupant and no-replace
> case through Windows' rename). With the owner's approval the first-run window's stale "about 2.5 GB" became the base download read
> from the root lock per platform and the planner's installed figure (`3d21386`). Each expensive or native scenario ran in disposable
> roots on its own owner authorization: setup and launch against released v0.8.1; a browser-downloaded source ZIP set up and used
> through the GUI (deferred Kokoro install and synthesis); the persistent-write audit and folder uninstall; a Qwen3 model load and
> one-sentence synthesis from an engine built offline; an OmniVoice install, synthesis, damage, consented repair and identical
> re-synthesis. Long paths off and a standard user are BLOCKED; heavyweight admission (reduced 1A-2) was not needed. No requirement
> changed. The record and the evidence matrix are under 8; **next is the native macOS part of Phase 8 on HOME-MacOS** (Handoff
> checklist), then Phase 9 on its own prompt.
> **Revision 21 (2026-11-29, the native macOS part of Phase 8 on HOME-MacOS; agent-run, the owner present at the Mac and authorizing
> each scenario, not independently reviewed):** the owed size-correction regression passed natively; the three planning-review
> findings were corrected with the owner's authorization (`65c022c`): each local-engine worker's temporary files go with it (the
> phonemizer's eSpeak library copies stayed behind on macOS too), the README's Smart App Control wording, and the first-run window's
> packages-only size wording. Setup and launch, the base imports and Kokoro throughput were measured against released v0.8.1; a GUI
> journey from the candidate's release ZIP with real downloads (Cancel, Begin with no voice, Install & Continue for Kokoro, one
> conversion); the persistent-write audit and folder uninstall; a concurrent launch, a read-only copy and a disk-full disk image.
> OmniVoice's earlier macOS repair proof is reused (owner decision). Phase 8's macOS part is complete; Phase 8 as a whole still owes a
> short native Windows regression of `65c022c` and its BLOCKED Windows rows. No requirement changed. Record and matrix under 8.
> **Revision 22 (2026-11-29, the final Windows follow-up of Phase 8 on HOME-PC; agent-run under the owner's eight explicit
> authorizations, not independently reviewed):** the owed native Windows regression of `65c022c` passed (the `e81a` focused selection,
> reconstructed with its Windows bodies, and quick). With the owner's approval three macOS minors were corrected (`6fd54b7`, its
> inventory mapping `9f26032`): a read-only app folder now stops with a plain message instead of a traceback; the first-run Cancel says
> truthfully what is and is not installed, in both launchers, with the exit-code contract unchanged; the README names the two empty
> temporary roots. Natively the worker temporary-folder correction proved incomplete on Windows -- a Cancel left the folder with four
> eSpeak copies, because the Job Object reported no active process while the worker's interpreter was still ending -- and it was
> corrected at that cause (`86ebf7d`: the host waits for every member process of the worker's job before removing the folder, and
> keeps the folder when one is not confirmed ended). Then proved natively: Kokoro Cancel mid-chunk, warm reuse and the app's close, from
> an ASCII and a non-ASCII folder (the fallback link still in `%TEMP%`), the same for Chatterbox; Kokoro throughput equal to released
> v0.8.1; a concurrent launch, a read-only copy, an unwritable output folder and an FFmpeg download. Long paths off stayed BLOCKED (the
> UAC prompt was not approved). No requirement changed. Record and matrix under 8; Phase 8 owes only a short native macOS regression of
> `6fd54b7` and the owner's BLOCKED and acceptance items; **next is Phase 9 on its own prompt** (Handoff).
> **Revision 23 (2026-11-29, Phase 8 final macOS regression and closeout on HOME-MacOS; agent-run, the owner at the Mac for the
> desktop steps, not independently reviewed):** the owed regression of `6fd54b7` ran. The first-run Cancel passed natively. The
> read-only dialog appeared with the right words but hung off the left edge of the screen; corrected for macOS (`2c46e45`) and proved
> natively. The planning review's Windows Job Object finding on `86ebf7d` is recorded for Phase 9, not changed. Phase 8's remaining
> obligations are restated in one current table under 8. No requirement changed. **Phase 8 development is done; next is Phase 9 on its
> own prompt.** Not release-ready.
> **Revision 5 amendment R1 (2026-11-25):** Phase 1A-1 failed independent review; the R1 remediation corrected its contracts without changing this architecture (record under 1A-1).
> **Revision 5 amendment R3 (2026-11-27):** the R2 remediation failed its independent review; R3 corrected six bounded groups (startup and launch admission, synthetic outputs and stage 0, independent accounting and explained stops, privacy, the Qwen3 selfcheck, documentation) without changing this architecture (record under 1A-1).
> **Revision 5 amendment R2 (2026-11-26):** the R1 remediation failed its independent review; after a compatibility discovery and planning stop, the owner decided D-R2-1 to D-R2-5 and R2 corrected the remaining contracts without changing this architecture (record under 1A-1).
>
> **Revision 5 (2026-11-25, Phase 1A-1): the Phase 1A architecture spike reviewed; Phase 1A decomposed.** The spike's verdict (READY WITH CONDITIONS; a sanitized historical copy is `files/plans/ASTRA-ARCHITECTURE-SPIKE-VERDICT.md`, which is historical investigation, not implementation evidence) is accepted with four owner decisions recorded below: **A5-W** (Windows machine-wide lock), **A5-M** (macOS lock location), **A6-R** (single-attempt authorization) and **ENTRY** (classification of verification entrypoints). Phase 1A becomes three bounded checkpoints: **1A-1** explicit execution plans, changed selection and routine capability classification; **1A-2** heavyweight admission; **1A-3** execution integration of the plan-only modes. Phase 1B is unchanged. The fixed `.venv` invariant is restated: the main application environment is always `.venv/` directly in the ACT application root, and `C:\ACT-Dev` is a development location only. Where the spike report and this plan differ, this plan governs. All 40 approved decisions and later owner requirements stand.
> Repository: https://github.com/elmatthe/audiobook-creation-tool
> Working branch: `0.8.2`; inspected baseline: `56c83cfe2d959a1ddbe03147c3d26664cc5b9f89` (equal to `origin/0.8.2` at review time).
> Integration destination: `master` (actual default branch, not `main`). No merge, tag, release or branch rename authorized.
> Lead implementation: Claude Code CLI. Independent final reviewer: Codex CLI. Planning/checkpoint reviewer: ChatGPT. Owner grants heavyweight-run and final integration approval separately.

## Goal

Deliver a reproducible, entirely folder-contained uv-based ACT with independently provisioned heavyweight TTS engines, a substantially cheaper and more reliable agent verification workflow, concise user and developer documentation, and safe automatic development-artifact lifecycle management, while preserving the existing double-click setup/use experience and all currently supported application behaviour. Complete native Windows and Apple Silicon macOS qualification and independent review before recommending the candidate for explicit owner merge approval.

## Scope

### In

1. **Developer workflow:** adopt the canonical AI Workspace conventions; reconcile the old documentation contract; compact Briefing and Handoff; provide explicit agent instructions, stable feature maps and one source of truth per fact.
2. **Verification:** keep the existing gate entrypoint, simplify its implementation and metadata, introduce six proportional modes, automatic selection/evidence, explicit heavyweight authorization and resumable release qualification. Preserve meaningful tests, containment and honest results.
3. **Packaging:** pinned local uv and managed CPython 3.12, separate locked projects for base and four local engines, repository-local shared cache, native platform profiles, optional developer groups, offline-first health/repair, recoverable legacy migration, relocation and path-length handling.
4. **Engine modularity:** explicit engine registry, shared subprocess lifecycle and model-management primitives, existing optional selection/first-use setup and engine-specific synthesis contracts.
5. **User documentation and release builder:** concise README with real OS security guidance and screenshots; extend the existing committed-source packaging builder and make it deterministic; support both GitHub source ZIP and official release ZIP; preserve all historical Windows/macOS archives in root `dist/`.
6. **Repository hygiene:** classify existing development files, remove proven obsolete artifacts, keep valuable evidence and runtime data, enforce safe bounded cleanup and retention during agent work.
7. **Qualification:** measured before/after performance, native platform tests, final Codex independent bug hunt, scoped remediation, evidence reconciliation and an explicit readiness verdict.

### Out

- Removing or deprecating Qwen3 or Chatterbox Turbo in v0.8.2. Their intended removal in v0.9.0 is a separate task; v0.8.2 remains a reference for adding/removing engines, preserved in Git and local distributions.
- New voices/models, unrelated engine upgrades, synthesis or GUI redesign, changed audio settings/defaults, new operating-system/accelerator support claims, changing output or job semantics, cloud/provider additions, auto-updaters or installers that modify global system configuration.
- uv workspaces, a single shared dependency resolution across incompatible engines, dynamic third-party plugin discovery, persistent HTTP engine servers, global caches, global PATH changes, system Python modification, administrator elevation for normal setup, alternative packaging frameworks without a separately approved architectural change.
- Deleting user files, runtime data, published archives, protected `files/Archives/`, unique required evidence, active agent work or unknown local artifacts; rewriting Git history; merging, tagging, publishing or deploying without explicit approval.
- The open v0.8.2 product items already on `0.8.2` (Shadow Slave regenerated chapters awaiting owner listening; their independent review) are preserved and carried forward, not re-done by this plan.

## Verified baseline (Revision 2 review, 2026-11-25)

Read-only inspection of `56c83cf` and the local machine (HOME-PC). Each fact cites where it was established; later checkpoints must re-check rather than trust these numbers blindly.

### Git and workspace

- `origin/0.8.2` = `56c83cf`; `origin/master` = `6a7be75`; tag `v0.8.1` (lightweight) is an ancestor of `0.8.2`. The primary checkout is on branch `0.8.1` at `f7a0b51` with uncommitted owner work (below); `0.8.2` is checked out in the worktree `files/dev-work/wt082` (absolute root 123 characters; the primary checkout's root is 102).
- `scripts/shared/version.py:11` still says `VERSION = "0.8.1"`; Changelog says `[0.8.1] - unreleased` and Handoff says the v0.8.1 tag/release was not done, although the tag exists. Docs are stale on v0.8.1 publication state (GitHub release not checked: no network use in the review). **D-7 resolved (Revision 3):** the planning chat independently verified the official GitHub release `v0.8.1` (https://github.com/elmatthe/audiobook-creation-tool/releases/tag/v0.8.1), published `2026-11-21T05:45:50Z` with both assets `AudiobookTool-Windows-v0.8.1.zip` and `AudiobookTool-MacOS-v0.8.1.zip`; Phase 0B corrects the stale statements.
- Owner's uncommitted work in the primary checkout (branch `0.8.1`): 12 tracked `files/plans/*` deleted (byte-identical copies in ignored `files/Archives/old-md-instruction-drops/` or new untracked `files/plans/archived-plans/`); 5 tracked `files/release-history/*` deleted with **no local copy** (Git history only); new untracked `files/release-history/ACT-v0.8.0-HOME-PC-Cleanup.md`, two failed-chapter logs, `scripts/project-status.py` (owner's read-only status script; parses a Handoff `## Execution Snapshot` heading with `- **Key:** value` lines) and `.ai/`. Decisions (2026-11 P00B entry, "Known local-only items stay as found") makes `.ai/`, `scripts/project-status.py` and `files/run-temp/` untracked, unignored and unstaged **by owner decision**.
- About 14.5 GB of earlier agent scratch exists **outside** the repository under `C:\t\` (`a82` 3.8 GB short-path qualification clone with its own `.venv`, `d4` 4.4 GB, `f1` 6.2 GB, smaller folders). The short clone `C:\t\a82` was used for the latest Windows full and focused gates because nested worktrees fail path-depth and link checks. Its approval status as a containment exception is not recorded in the permanent docs.
- 613 "Permission denied" entries under the primary checkout (Codex-ACL-locked pytest/recovery folders in `files/dev-work/` and `files/run-temp/`) cannot be listed, sized or removed without owner-run `takeown`/`icacls`.

### Workspace conventions

- **Corrected in Revision 3.** The **owner-supplied canonical `AI-WORKSPACE.md`** (the version given to the planning chat) defines root `AGENTS.md`, a root `CLAUDE.md` Claude Code adapter, `.ai/VERIFICATION.md`, `.ai/WORKFLOWS.md`, `.ai/LAYOUT.md`, `.ai/AGENT-ROUTING.md`, `.ai/BOOTSTRAP.md`, `.ai/ENVIRONMENT.md`, `.ai/MCP.md`, and five permanent project documents including `Feature-Map.md`. Revision 2 described parts of that structure as absent because it read an **older local template** instead: the copy byte-identical (SHA-256 prefix `bd91c654e279`, 13,255 B) in all eight local projects and in the newest local template set (`vibe-coding-files-updated-(2026-10-14)`), which has a `.claude/CLAUDE.md` adapter, four documents, four `.ai/` guides and no `VERIFICATION.md`/`WORKFLOWS.md`/`LAYOUT.md`. Phase 0A searched the machine and found **no local copy of the owner-supplied version**; it adopted no canonical file from the older template and fabricated none (see the Phase 0A record below).
- Privacy history, unchanged: `AI-WORKSPACE.md` has been gitignored since 2026-07-08 for privacy; `.claude/` and `.codex/` are ignored (`d3443fe`/`e7cecd1`); P00B left `.ai/` untracked by decision. D-5 (resolved below) keeps every workspace file local-only.
- ACT's existing local files: the primary checkout's untracked `.ai/` is an older set (`AGENTS.md`, `BOOTSTRAP.md`, `ENVIRONMENT.md`, `MCP.md`); its `.claude/CLAUDE.md` is stale (names the retired gate path, lowercase/uppercase document aliases and a `files/dev/qwen_worker.py` delegation rule whose script no longer exists).
- ACT overrides the canonical document convention where it differs: `md-instructions/` holds exactly the five permanent documents and nothing else; active plans live in `files/plans/` (owner decision, Phase 0A).

### Documentation contract (old exact-four)

- Enforced in code by: `verify.py:157-164` `CANONICAL_DOCS` + `check_doc_names` (:422-466, any extra entry fails `docnames`); `files/tests/test_repository_contract.py` (`test_only_the_four_canonical_files_are_in_the_documentation_directory`, `test_only_the_four_canonical_documents_are_tracked`); `files/tests/test_plan3_boundaries.py:1876` (`os.listdir == 4 names`); and four-document fixtures in `files/tests/test_verification_gate_contract.py:74-76` and `files/tests/test_verify_evidence.py` (`check_doc_names` callers). Prose in `Briefing.md:8-17` and a Decisions entry ("the four-document contract … is unchanged").
- **Consequence for the Revision 2 checkpoint (resolved in Phase 0A):** committing this plan at `md-instructions/Developer-Experience-Upgrade.md` (owner-mandated path for that review) made the `docnames` gate check and the three exact-four tests fail. Phase 0A replaced the contract (five permanent documents, nothing else in `md-instructions/`) and moved the plan to `files/plans/`. Plans never go in `md-instructions/` again.
- Tests that read doc **content** and constrain compaction: `test_chatterbox_selected_tuning.py:300-304` (`"Tay-mar"` was required in Handoff.md, where it lived only deep in history; since Phase 0B it is required in Decisions.md), `test_speech_g1.py:77-81` (comparison strings in Decisions), `test_epub_retirement.py:917-938` (Changelog/Decisions phrases), `verify.py` `check_docs` (Changelog version entry, de-templated Briefing). README text pinned by `test_long_paths.py:984-1040` (~25 phrases incl. the Windows path-length section and "v0.8.1 is the current release") and `test_epub_retirement.py:770-790`.
- Sizes: Handoff 2.71 MB / 27,293 lines (175 checkpoint blocks, ≥93 % historical); Decisions 1.12 MB (append-only, newest on top, ordering breaks near the end); Changelog 355 KB; Briefing 199 KB. Handoff/Decisions/Briefing blobs have **mixed CRLF/LF** endings; the Edit tool and plain `git add` have previously caused whole-file churn. Edit them by byte-level splice and stage with `git hash-object -w --no-filters` + `git update-index --cacheinfo`; check `git diff --numstat`.
- Feature maps: 9 tracked files under `files/dev-work/feature-map/` (~337 KB, LF). The location is wired into the gate (`helpers/inventory.py:37` `FEATURE_MAP_DIR`; `coverage.json` `tools[*].document`; `coverage_model.py:238-259` id/README cross-checks; `test_dev_work_isolation.py:121`). `coverage.json` is the authoritative machine mapping; the Markdown maps hold prose and feature IDs only.

### Verification gate

- `files/dev-work/verification-gate/verify.py`: 2,234 lines; `MODES = ("focused","changed","full","qualification")` (:148) — no quick/regression. Flags: `--mode --test --feature --journey --base --platform --scenario --network --preflight-only --collect-only --label --status [--require-current] --audit-scratch --evidence`. The gate tree has 75 tracked files, ~18 k lines of helpers/adapters/journeys/qualification/scaling.
- `full` is described as routine in the module docstring (:17-20), CLI epilog (:2121) and `select()` profile (:1046).
- **Routine modes already reach the GUI.** `--feature` appends the feature's native journeys (:1056-1066). `changed` routes changed paths to journeys via `verification.json` `acceptance.journey_routes` (any `scripts/` change pulls `inventory.live-surfaces`), and its conservative fallback (`changed-conservative-full`, triggered by any `scripts/shared/` change, requirements, conftest, guard modules, unmapped paths, or a `scripts/*.py` whose stem no test mentions) runs **all 56 journeys** plus the whole suite (:1093-1123, `helpers/selection.py:48-102`). Changed diffs merge-base(`origin/master`) against the working tree; untracked files count only in four scopes; renames are delete+add; unresolvable base exits 64 NOT RUN.
- Inventory: `coverage.json` 1.38 MB — 284 features, 164 per-file SHA-256 `source_review` stamps (manual `inventory.py restamp`), 2,431 distinct pytest node IDs (683 parametrized), 158 journey references. `inventory.problems()` must be empty for full/changed (`coverage.require_reviewed_inventory`), and `test_verification_coverage.py::test_the_real_inventory_is_reviewed_and_has_no_problems` (in `changed.always` and `required_self_tests`) fails any run that includes it on a stale stamp.
- Policy: `verification.json` (77.7 KB) — stage timeouts (pytest 14,400 s; qualification 28,800 s), inventory minimums (ordinary ≥13,000), 27 win32 + 12 darwin skip rules (`{id, pattern, max, why}`; any unmatched skip, over-max rule, xfail or xpass fails), 55 required + 1 optional journeys, 9 required self-tests.
- Guards: `files/tests/guarded_pytest.py` (audit-hook Popen allowlist with 8 SHA-256-pinned process sites — one is a numpy site-packages file, so a missing/different numpy fails `guarded-specification`; network guard; `write_tripwire.py`). Runstore: `outputs/<date>_<mode>_<rand>/` with sealed `results.json`, statuses PASS/FAIL/BLOCKED/NOT RUN/NOT APPLICABLE; scratch under `%TEMP%\act-gate` — an **owner-approved exception (2026-11-06, `verify.py:108-110`)**, the "previously approved narrowly scoped test scratch exception" preserved by §3. The gate's preflight checks pytest against the requirements pin (`verify.py` ~937-941) and the gate-contract fixtures copy `scripts/requirements*.txt`; both must follow the dev-group move in Phase 4. Evidence ledger (`--evidence`) already computes static-import dependency closure with "PREVIOUSLY PASS - NOT AFFECTED"/"NEEDS RERUN".
- **No owner-consent mechanism and no interprocess lock exist in code**; "authorized" exists only in prose.
- Measured cost: full gates 5,486–7,094 s (1.5–2 h), ~17,800 tests collected (345 test files, ~10,900 functions). Recurring full-gate failures were administrative: dead/renamed node IDs, stale structural pins and source stamps, skip-policy mismatches (229 problems in one run), desktop interference, worktree environment (junction `.venv`, missing NLTK data, path depth: 22 guarded cases fail "cwd exceeds Windows bound" in `wt082`), cross-platform collection (`winreg`). v0.8.2 checkpoints 1-6 bypassed the gate with direct pytest.
- `pytest.ini` has no markers/addopts/basetemp; the gate supplies basetemp/cache/faulthandler on the command line.

### Packaging and engines

- Python is **already python-build-standalone** (the build uv installs): CPython 3.12.15, PBS tag 20261009, hash-pinned per platform, acquired by `scripts/shared/bootstrap_host.ps1:42-50` / `bootstrap_host_macos.sh:51-60` into `files/runtime-data/python`, proved with ssl/venv/ensurepip/Tk probes. Tk: Windows 8.6 (DLLs bundled), macOS Aqua Tcl/Tk 9.0.4. `bootstrap.py:116-130` still accepts 3.11-3.12.
- `.bat:115-121`: if PowerShell cannot run, it **falls back to `py`/`python` from PATH**; `bootstrap.py:2709-2732` / `base_packages.py:320` allow an **unhashed `pip install -r requirements.txt`** on Windows for an interpreter the lock does not describe (macOS refuses).
- Base env (`.venv`, both platforms): `scripts/requirements.txt` + `requirements-lock-windows-py312.txt` (170) / `-macos-arm64-py312.txt` (169), installed via verified local store `files/runtime-data/python-packages` (`base_packages.py:300-318`, `--require-hashes --no-index --no-build-isolation`), lock generated by `files/dev-tools/lock_base_requirements.py`. It contains **Kokoro 0.9.4 and Chatterbox-tts 0.1.7 on both platforms** (macOS ships Chatterbox and gradio although it never offers Chatterbox), torch/torchaudio 2.6.0 (PyPI, CPU on Windows), numpy 1.26.4, transformers 5.2.0, spacy 3.8.16, gradio 6.8.0, diffusers 0.29.0, numba 0.68.0 and **pytest 9.1.1 shipped to users**. Smart App Control holds srsly 2.5.3 and scikit-learn 1.9.0; setuptools 80.9.0 is held for `pkg_resources`. Two sdist-only packages (antlr4-python3-runtime 4.9.3, docopt 0.6.2) build with `--no-build-isolation` today. `bootstrap.REQUIRED_IMPORTS` includes `chatterbox`. The GUI process itself imports numpy and soundfile.
- Already isolated (owner decision 2026-11-13 "unified `.venv` layout": ONE top-level `.venv` holding independent envs): Qwen3 `.venv/engines/qwen3` (Windows only; `qwen3-requirements.txt` 89 hashed pins, torch 2.10.0+cu128 from the PyTorch index; `qwen3-artifacts.json` ~3.07 GB; stale `.venv-qwen3` header) and OmniVoice `.venv/engines/omnivoice` (`tts/omnivoice_manifest.json` mixes the package set — Windows 88 wheels torch 2.8.0+cu128, macOS 86 PyPI wheels — with the model set; records upstream's `uv.lock` hash). Both are created by `<base python> -I -m venv` and installed by pip `--no-index --require-hashes --no-deps --only-binary=:all:`; each env's `pyvenv.cfg` `home` is `files/runtime-data/python`, and that path is hard-coded in several consumers (`optional_setup_protocol.APP_PYTHON_PARTS` :886, `qwen3_runtime.app_base_python` :183, `omnivoice_runtime` ~:1011, `venv_integrity` :41, `cleanup_state` ~:585). Legacy siblings `.venv-qwen3`/`.venv-omnivoice` are still recognised for set-aside migration.
- Runtime: on **Windows, Kokoro and Chatterbox run in-process** in the GUI/batch process (decision D17 in the tracked v0.8.0 macOS plan; Cancel between chunks). On macOS Kokoro runs in the preemptible `tts/local_engine_worker.py` (JSON-lines stdin, `@@EVENT` stdout, `.npy` PCM, warm across files, process-group kill) using the base interpreter. Qwen3 (one subprocess per file) and OmniVoice (one worker per 48-chunk batch on CUDA/CPU, 16 on MPS) use job-file + `@@EVENT` protocols, Job Objects/`taskkill /T` on Windows, `engine_lease` locks.
- No registry: engine identity is spread across `shared/engine_policy.py`, `tts/voice_registry.py`, `shared/optional_setup_protocol.py`, `bootstrap.WINDOWS_OPTIONAL_CHOICES`, `local_engine_host.ENGINE_NAMES`, `shared/venv_layout.py`, `shared/release.py`; engine names appear in 31-56 production files each (OmniVoice in 29 files outside its own modules).
- Voices: Edge 5, Kokoro 9, Qwen3 8, Chatterbox 6, OmniVoice 6 (Windows 34, macOS 20); 18 tracked clone WAVs. Qwen3 Windows-only with CPU fallback; OmniVoice Windows NVIDIA/CUDA float16 only, macOS MPS or CPU float32; Chatterbox cuda→mps→cpu (Windows-only offering).
- Non-pip assets that must follow their engine: spaCy `en_core_web_sm` 3.8.0 (installed into the app env by optional setup), NLTK `punkt_tab` (`files/runtime-data/nltk_data`), eSpeak NG data from `espeakng-loader` plus a path-shortening link (`shared/espeak_data.py`), Hugging Face snapshots in `files/runtime-data/models`.
- FFmpeg: verified acquisition exists (Windows Gyan 9.0.1 zip, macOS Martin Riedl builds with seven proofs; `shared/ffmpeg_portable.py`), but on Windows the runtime **prefers an existing `files/bin` → app-portable → PATH → WinGet → brew** FFmpeg proved by execution (`ffmpeg_health.py:323-327`); HOME-PC production uses WinGet FFmpeg and has no `files/bin`.
- Path depth (relative to app root; production root 102 chars): deepest file base 154 / Qwen3 164 / OmniVoice 168; deepest native DLL 119 / 131 / 135. OmniVoice installation is refused where the app folder exceeds 119 characters (83 with long paths off). A `.venv/engines/chatterbox` env is estimated to reach ~173 (above today's 172 `DEEPEST_FILE_CHARS`). Production sizes: base `.venv` 2.5 GB, Qwen3 env 5.3 GB, OmniVoice env 7.9 GB, models 11 GB, `python-packages` 505 MB.
- `scripts/shared/release.py`: `dist/AudiobookTool-{Windows,MacOS}-v{VERSION}.zip`; root files README/config.toml/LICENSE + per-OS launcher (0755) + 18 named clone WAVs + all git-tracked `scripts/` files; refuses dirty tree/untracked root files/developer `config.toml`; publishes both archives or neither, never overwrites. **Not deterministic** (`ZipInfo.from_file` keeps mtimes; reads working-tree bytes, so EOLs depend on the checkout).
- `dist/` (primary checkout): Windows+MacOS pairs for v0.1.0-v0.1.3, v0.3.1, v0.3.2, v0.5.0, v0.5.1, v0.8.1; no v0.2.x, v0.4.x, v0.5.2+, v0.6.x, v0.7.x, v0.8.0 (recorded as removed 2026-11-14 as confirmed GitHub release assets); a stale `SHA256SUMS.txt` lists only absent v0.6.6 archives.
- A 2026-10-31 ADR explicitly listed "pip-tools or uv for the lock" as **Not chosen**; the uv adoption needs a superseding Decisions entry (Phase 3).

### uv facts checked against current upstream documentation

- `uv python install` **registers interpreters in the Windows registry (PEP 514) by default** — a global write. Disable with `--no-registry` / `UV_PYTHON_INSTALL_REGISTRY=0` (and evaluate `UV_PYTHON_NO_REGISTRY` for discovery). It also places executables in a bin directory unless `--no-bin` / `UV_PYTHON_INSTALL_BIN=0`.
- Default `link-mode` is `hardlink` on Windows and `clone` (copy-on-write) on macOS; `symlink` is discouraged; `copy` is available (`UV_LINK_MODE`).
- PyTorch: per-project explicit indexes (`[[tool.uv.index]] explicit = true`) selected through `[tool.uv.sources]` with `marker` (platform) or `extra` (accelerator profile, with `[tool.uv] conflicts`). macOS has no CUDA builds.
- Python discovery also reads PATH and (Windows) the registry/Microsoft Store unless restricted (`python-preference = only-managed`, `UV_PYTHON_DOWNLOADS`, explicit `--python`). Exact flags must be re-checked against the pinned uv version's CLI help in Phase 3.

## Constraints

### 1. Source authority and baseline

Git is authoritative. Read-only orientation precedes changes. Recheck branch/HEAD and local dirty state; do not reset or discard work. Obtain the canonical workspace files from the owner's supplied copy/template; the local copies identified above are candidates — confirm in Phase 0 that they match the owner's supplied canonical copy before adopting; do not invent an alleged canonical copy. Keep project-specific rules out of the shared workspace document. The planning-chat workflow governs review/prompt cadence; it need not become a redundant runtime file.

Baseline `56c83cf` is a daily-use checkpoint: OmniVoice silent chunks containing words now retry with further deterministic seeds (up to 24 renderings, initial seed unchanged). Its focused PASS (1,032 passed, 78 named skips), real-engine recovery of four chapters and neighbouring output parity are reported historical results, not fresh independent verification. Preserve that fix and all prior v0.8.2 scaling/data-safety work; do not replace existing pending acceptance with a new claim. The four regenerated MP3s (ignored, `wt082/files/dev-work/v082-fc/r1-failed4/mp3/`) are owner-listening evidence and are protected. v0.8.1 is the released baseline/rollback. Scope generic workspace references to `main` via ACT-specific instructions, not a branch rename.

### 2. Agent execution and Git discipline

One bounded checkpoint at a time. At each: orient and inspect current implementation; establish changed-area test scope; register any feature change and meaningful regression tests; implement; run cheapest adequate automated checks; record actual results, failures, skips, blockers and pending native evidence; clean own disposable artifacts; update Handoff and relevant permanent docs; stage reviewed paths only; commit and push `0.8.2`; report exact SHA, remote push, paths, test commands/counts/status, evidence, cleanup and next action. Stop at the checkpoint for planning-chat GitHub review. Do not start a subsequent phase without its prompt. Do not require owner reapproval for routine safe in-scope coding. If a material architectural conflict, missing permission, new tool/provider install, destructive operation beyond the classified scope, or owner-only acceptance is needed, report the precise issue and continue safe independent work where possible. Do not install plugins or MCPs automatically; check/use already installed relevant tools only when useful and permitted. No repository edits by planning chat. No bypass of harness controls/hooks. No force pushes, history rewriting or merging into `master`. Commits carry no AI co-author trailer (existing owner ADR); the maintainer is sole author.

Working location (**D-1 approved 2026-11-25**): all real-environment work happens in the permanent short-path clone `C:\ACT-Dev` (branch `0.8.2`, its own real root `.venv/`, no linked environment). This is an explicit exception to the earlier repository-location restriction and a development location only: production code, launchers, packaging and user documentation never depend on it, and ACT users can extract ACT anywhere. Project work, dependencies, environments and disposable artifacts otherwise stay inside that checkout, subject to the previously approved narrowly scoped scratch exceptions (`%TEMP%\act-gate`). The old nested worktree `files/dev-work/wt082` (123-character root, no `.venv`) is preserved as found, still holds protected local evidence, and is not used for runs; retiring it belongs to a later approved cleanup. **Fixed requirement:** the main application virtual environment is always `.venv/` directly inside the ACT application root, in development checkouts, GitHub source ZIPs and official release ZIPs, on both platforms, with no hard-coded dependency on `C:\ACT-Dev`; that location is not open for redesign.

### 3. User-facing invariants and supported platforms

Both GitHub source ZIP (no `.git`) and official Windows/macOS release ZIP must bootstrap through their existing `Setup_and_Run-audiobook-creation-tool.bat` / `.command`, even without installed Python, pip, uv, Git or developer tooling. Preserve the existing first-run wizard: Kokoro checked by default, other supported optional selections unchecked, two Qwen3 voice selections share one environment, review/consent before downloading components, Skip and Cancel behave as before, deferred Install & Continue resumes only after successful readiness. Edge remains online; local narration stays offline after setup. Preserve voices, references, model revisions/licences, speech preparation, seed/retry behaviour, Pause/Resume/Cancel/Retry, logs, outputs, atomic publication, process ownership, non-destructive originals and all non-TTS tools. No added UI workflow or exposed package-management complexity; intended visible difference is faster setup/repair/launch.

Intended, owner-approved consequences that must be stated in Changelog and README when they land: (a) user installs no longer contain pytest or other developer packages; (b) on Windows, Kokoro (and Chatterbox) inference moves from the GUI process into an isolated worker, which supersedes D17 and makes Cancel preemptive instead of between chunks; (c) a default install no longer carries Chatterbox/gradio/diffusers in the base environment (macOS loses packages it never used).

Current roster (verified above; re-verify before implementing):

| Platform | Base | Isolated local engines | Boundaries |
|---|---|---|---|
| Windows x64 | ACT + Edge TTS | Kokoro (9 voices), Chatterbox Turbo (6), Qwen3 (8, shared env for both selections), OmniVoice (6) | Preserve each existing CPU/GPU contract: Kokoro/Chatterbox CPU torch today; Qwen3 CUDA with CPU fallback; OmniVoice NVIDIA CUDA float16 only. Do not infer support from dependency resolution. |
| Apple Silicon macOS | ACT + Edge TTS | Kokoro, OmniVoice | No Intel, no Qwen3, no Chatterbox; OmniVoice MPS or CPU float32. |

No expansion of support merely because a wheel exists. Keep runtime source and packaged assets within ACT; no persistent external Python, uv, FFmpeg, package/model cache or telemetry configuration. Preserve existing deliberate external user output destinations, the explicitly authorized optional Windows long-path setting, and previously approved narrowly scoped scratch exceptions until reviewed; do not silently expand exceptions. FFmpeg: preserve today's discovery order (including execution-proved PATH/WinGet FFmpeg on Windows) unless the owner approves a change; the plan does not newly force a bundled copy. Respect per-machine permissions (CSPW-PC standard user — not a deployment target, its old Phase 9 is waived, never "passed"; HOME-PC Windows and HOME-MacOS Apple Silicon for native evidence). No external writes except already approved or explicit consent, necessary OS-managed ephemeral activity and deliberate user outputs; test for unexpected persistent writes **including the Windows registry (uv PEP 514 registration) and uv's default user data/config/cache directories**. Network only with existing setup consent or approved test scope.

Normal update/uninstall: close ACT, preserve desired outputs/preferences if applicable, delete the whole old application folder, download/extract the new release and launch. No updater or migration requirement for normal users. Support safe in-place legacy migration as a secondary path for existing installs/dev checkouts; not a promise that arbitrary copying over a dirty directory is safe. Folder relocation recovery must not rely on moving a venv's absolute paths unchanged.

### 4. Target environment and engine architecture

Illustrative tracked paths (Phase 3 fixes the smallest compatible layout; nothing below is committed yet):

```text
audiobook-creation-tool/
  pyproject.toml               # base runtime + explicit optional dev group
  uv.lock
  .python-version              # exact 3.12 patch if Phase 3 shows it helps; never auto-upgraded
  scripts/
    shared/                    # bootstrap, uv provisioning, lifecycle primitives
    tts/
      engines/                 # per-engine package: definition + uv project
        registry.py            # small explicit list of engine definitions
        kokoro/pyproject.toml + uv.lock
        chatterbox/pyproject.toml + uv.lock
        qwen3/pyproject.toml + uv.lock
        omnivoice/pyproject.toml + uv.lock
  .venv/                       # ignored; base environment (FIXED requirement: always directly in the application root)
    engines/<engine>/          # ignored; independent engine environments (nested vs sibling placement: Phase 3 decision A1)
  files/runtime-data/          # ignored; uv binary, managed Python, uv cache, receipts, models, nltk_data
  files/bin/                   # ignored; optional app-portable FFmpeg (unchanged role)
  dist/                        # ignored, protected local archive history
```

Independent uv projects, not `[tool.uv.workspace]`; one lockfile per independent dependency tree, one shared repo-local cache. Platform markers and explicit trusted package indexes/source pins for accelerator builds (PyTorch CPU/CUDA/macOS as supported); no uncontrolled fallback to a different index or to source builds (sdists allowed only where named and pinned, see Phase 3 experiment 3). Keep current pins/model identity unless a proven compatibility reason requires a minimal reviewed change: **the first lock for each project must be a parity translation of today's verified pin set**, with any difference listed and justified. Choose exact uv and CPython 3.12 patch/build from verified upstream releases after feasibility checks; verify the downloaded uv archive with a pinned digest, pinned source and safe extraction; verify Python provenance and native Tkinter support (real Tk startup and packaging behaviour). No default reliance on system Python/pip/uv (this retires the `.bat` PATH-Python fallback and the unhashed Windows pip route; Phase 4 replaces the PowerShell-blocked path with built-in `curl.exe`/`tar.exe` + hash check, or reports it as a documented limitation). The managed interpreter lives outside `.venv`, so repair never destroys the running repair interpreter. Preserve existing FFmpeg pair validation and verified acquisition; non-Python artifacts are not uv dependencies. Model weights, licences, voice references, fixed hashes/revisions, NLTK/spaCy/eSpeak data require explicit management; do not delete model-integrity manifests because wheel manifests are retired (split `omnivoice_manifest.json` into package and model parts first).

Every uv invocation goes through **one** ACT wrapper (`scripts/shared/uv_runner.py`, name provisional) that: passes an explicit `--project`/`--directory`; sets an absolute, validated `UV_PROJECT_ENVIRONMENT`; sets repo-local `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`, `UV_PYTHON_BIN_DIR`/`UV_PYTHON_INSTALL_BIN=0`, `UV_PYTHON_INSTALL_REGISTRY=0` (plus the no-registry-discovery setting if the pinned version supports it), `UV_TOOL_DIR`, temp dirs and `UV_NO_CONFIG`/`--no-config`; pins the Python request to the managed install (`python-preference = only-managed` or explicit `--python`); clears inherited `VIRTUAL_ENV`, `PYTHONPATH`, `PYTHONHOME`, `UV_*`, `PIP_*`, index and proxy-redirect settings it does not own; sets `UV_LINK_MODE` explicitly; and uses `uv sync --locked` (`--frozen` only where Phase 3 proves equivalence) with explicit `--no-dev`/`--group dev`, `--no-python-downloads` on normal launches and `--offline` when the cache is expected to be complete. No opportunistic re-lock, self-update, resolution or `uv run` auto-sync on healthy launches. No pip fallback or parallel legacy route after migration. Developers use documented explicit lock/add/sync commands (also through the wrapper). The launcher preserves an intentional developer profile (receipt records the profile) rather than stripping installed pytest on every launch. Production/source ZIP defaults to no dev group. A dependency project must not discover a parent project or sync the wrong environment (Phase 3 proves it with nested projects present).

Link mode: do not use symlinks. Windows' default hardlink shares in-place corruption between cache and every environment; default to `copy` on Windows unless Phase 3 demonstrates isolation/repair with hardlinks, and to `clone` on macOS (APFS copy-on-write). Measure physical disk usage (do not double-count hardlinks). Never modify uv internal cache files; use supported invalidation/refresh, protect active environments, preserve unaffected cached packages. No unsafe trust of cached legacy wheel/model bytes; reuse only verified compatible artifacts via supported mechanisms. Incomplete/corrupt offline cache → accurate actionable BLOCKED status, not silent networking, success stamp or unbounded retries. Ask before downloads; keep existing model consent/licence handling and per-platform capability flags.

Engine definitions own identity, dependency project, supported platforms/accelerators, model manifest/terms, voice metadata/readiness, worker adapter and tests. A small explicit registry wires them together and becomes the single source: the scattered tables (`engine_policy`, `voice_registry` backends, `optional_setup_protocol.COMPONENTS`, `bootstrap.WINDOWS_OPTIONAL_CHOICES`, `local_engine_host.ENGINE_NAMES`, `venv_layout` constants, `release` exclusions) are derived from the registry, never maintained as a parallel copy. Common provisioning, download verification, atomic publication, model cache and worker lifecycle primitives are shared where materially beneficial; do not generalize dissimilar model semantics into a framework. Isolated workers import their own dependency tree, communicate via the existing proven bounded protocols (`@@EVENT` lines; JSON-lines or job file), and receive validated job data; no importing heavyweight libraries from base, no accidental cross-env import, no server. **Reuse `tts/local_engine_worker.py` (already the macOS Kokoro worker) as the Kokoro and Chatterbox worker on both platforms** rather than writing a new one. Preserve process-tree cancellation, ownership, progress, log semantics, resource lifetime and offline guards; measure overhead of moving Kokoro/Chatterbox out of process (worker start, model warm reuse across files, long batch throughput, deterministic outputs where the contract requires). No new production global state. Prove a future removal/addition with a static/reference-based or disposable test, not by deleting live engines. Document minimal registration/dependency update steps in `scripts/tts/README.md`.

Repair: distinguish lock identity, interpreter identity, profile, actual health (real imports/native library/accelerator) and model readiness; inexpensive warm-launch fast path; receipts written only after sync and health checks; periodic/on-demand damage detection with bounded checks (reuse today's `.import-proof.json` 7-day cadence and `venv_integrity` RECORD presence check where they still apply); no success just because uv exited 0 or `uv.lock` matches. Detect missing interpreter, deleted/partial `.venv`, engine-only damage, version drift, stale receipts, native imports and cache faults. Prefer targeted cached reinstall; if the base env must be rebuilt, protect nested engine paths (see Phase 3 decision A1). Hold installation and runtime-use locks (`shared/engine_lease.py` and the install locks already in use) across migration/repair; never modify an active worker environment. Journal/rollback or recoverable set-aside for legacy/repair: construct at the final path, restore the previous working env at its original path on failure, prove the final interpreter path and receipts; preserve model/runtime data outside `.venv`. Recover interruptions/cancellation, competing launches, permissions, disk exhaustion and failed rename/cleanup. Keep recoverable legacy state until the replacement is proven, then clean only owned superseded copies under retention (reuse the existing `files/runtime-data/<engine>/set-aside/` + `RETIRED-READ-ME.txt` convention). No hidden permanent duplication of GBs. Relocation detects obsolete absolute paths and recreates invalid environments from cache, preserves models/prefs, and never reaches back into the old folder. Re-measure path depth including the uv cache (`archive-v0/<id>/…`), uv temp and nested envs; enforce actual Windows UTF-16 limits and filesystem/permissions before large downloads (extend `shared/long_paths.py`, `omnivoice_runtime.install_depth_problem` and `bootstrap` depth rules rather than adding new ones); optional long-path change only via existing explicit consent and fresh-process proof. Check Windows off/on, Unicode, spaces, case, path boundary, macOS relocation/quarantine and symlink/junction containment; document actual limitations.

### 5. Verification design (mandatory)

> **Revision 6 (2026-11-27):** the routine-envelope requirements of Revision 5 and its amendments are superseded by the practical contract in "Verification simplification (Revision 6)" below Phase 1A; the mode table here stands, with quick, changed, regression and focused `--feature` executing.

Keep `files/dev-work/verification-gate/verify.py` as the stable entrypoint and its useful `--status`, `--evidence`, `--preflight-only`, `--collect-only` controls; simplify internals; no parallel competing runner. Replace every policy that treats `full` as routine or lets routine modes reach the GUI (docstring, epilog, `select()` profile, `--feature` journey extension, `acceptance.journey_routes` use in changed, `changed-conservative-full`, `require_reviewed_inventory` for changed), including repository instructions, tests and helper policy. Keep existing evidence readable as legacy without upgrading it to current PASS.

| Mode | Default scope | Initial performance target (measure/tune, not guarantee) | Native input / expensive work |
|---|---|---|---|
| quick | Static/config/docs/lock checks + small smoke (doc names, links, JSON/TOML validity, lock freshness, import smoke) | <30 s | Never |
| focused | Explicit `--test`/module/`--feature` selectors + applicable safety guards; `--feature` lists its journeys as suggested obligations only | seconds–3 min | Never |
| changed | Checkpoint diff + routed tests and guards; unresolved routes → selection gap | 1–10 min | Never |
| regression | Explicit wider affected components/integration (named component sets) | 5–30 min | Never |
| qualification | One named native/real-engine/install/scaling scenario or journey set | scenario-specific | Owner authorization for expensive or desktop-owning runs |
| full | Complete release-candidate suite, native journeys, policy/inventory validation and evidence | measured (baseline 1.5–2 h) | Explicit release authorization |

No automatic escalation to full/native from routine modes. Native journeys move behind `qualification`/`full`; `--journey` becomes a qualification selector. Changed defaults to HEAD vs working tree (staged, unstaged, relevant untracked anywhere outside ignored roots); explicit `--base <rev>` covers committed checkpoints and branch-wide review with documented semantics (`<rev>...HEAD` plus working tree); detect renames (`--find-renames`), deletions, config/lock/test/guard changes, zero changes and unmapped new code. Owner-declared local-only paths that stay untracked and unignored by decision (`.ai/` until tracked, `scripts/project-status.py`, `files/run-temp/`) are listed in `verification.json` as excluded from selection, so they never create a permanent selection gap; any other untracked path counts. A post-commit checkpoint/CI run must explicitly select its predecessor/base or a recorded diff; an empty selection is NOT RUN, never PASS. Route by stable component/module/marker/feature selectors and a conservative dependency map (start from `helpers/evidence_ledger.py`'s static import closure rather than the current stem-word grep), with broad affected regression checks for shared changes; unresolved mapping → clear selection gap, scoped evidence only, no complete changed PASS until resolved. Agents may resolve routes or explicitly choose defensible broader non-GUI tests within budgets. Do not simply run every test on uncertainty; no false PASS by excluding unknown paths. Preflight prints selected tests/guards, affected scope, estimated cost (from recorded prior timings), missing prerequisites, expected side effects and budget. Configurable wall/idle budget with explicit extension; timeout/interrupted/partial/zero-tests never passes. Static-only tasks may legitimately pass static scope, not application verification.

Heavy/desktop authorization is enforced at every relevant entrypoint (`verify.py` qualification/full, `acceptance_runner.py`, `qualification/*`, `scaling/*`), not merely prose. Design owner-issued scoped consent (mode/scenario, platform, candidate identity, expiry, one-run or scoped remediation permission). Trust boundary, stated honestly: an agent with shell access can technically write any file, so a CLI flag or file cannot *prove* a human approved; the mechanism makes accidental/automatic heavy runs impossible and deliberate bypass a visible policy violation (agents are forbidden by `AGENTS.md` from minting consent). Fail closed without authorization or an available/unlocked desktop. An interprocess lock prevents simultaneous heavyweight runs across agents/checkouts on one machine without persistent global artifacts (Phase 1A decision A5). Lightweight runs may coexist only if proven isolated. Preserve the process guard, external write/network/model restrictions, protected data, cleanup, report/JUnit consistency, real executed counts, unexpected skip/xfail integrity, platform separation and evidence hashes. No mouse/keyboard, cold downloads, real GPU model loads or long scalability tests in routine tiers. Do not weaken guards to pass tests; update guarded pins/safety specifications by reviewed contract (e.g. the numpy site-packages process-site pin must follow the environment change deliberately in Phase 4/5C), separate intentional security-policy changes from volatile generated data.

Lean hybrid inventory: track stable feature IDs, component mappings, meaningful selectors (module paths, `::name` without parameters, markers), declared gaps/release requirements and stable guard policy. Remove the 164 per-file `source_review` stamps and the 2,431 tracked node IDs (683 parametrized) from the routine contract; derive file hashes, collection, IDs, execution, partition and coverage reports automatically into ignored run outputs. Preserve feature-to-test and native-scenario traceability, missing meaningful mapping detection, test deletion/rename detection and release-required coverage obligations. Never auto-certify human review or rewrite tracked inventories as a side effect of verification. Global inventory freshness: advisory in development (scope gaps still not PASS), mandatory for release. Prefer simple deterministic formats and existing evidence helpers. Reason-based skip/xfail policy (stable capability/platform reason categories; policy-expected vs unexplained; unexpected skip/xfail or required-check omission fails; XPASS explicit; unavailable mandatory capability → BLOCKED/NOT RUN). Negative controls for skipped-all, empty selector, dropped test, unexpected skips/xfails, corrupt reports, guard failure, altered identity, routing gaps and false evidence reuse.

Evidence automatically records run ID, command/scope/mode, platform/interpreter/accelerator and lock/profile identity, candidate HEAD/tree (including relevant dirty/untracked files), relevant source/test/policy/guard/fixture/config/environment hashes, actual collection and execution, results and artifacts. Concise machine-readable result + human summary; no routine `agent-review.md`. Statuses PASS, FAIL, BLOCKED, NOT RUN, NOT APPLICABLE; distinguish evidence reuse from new execution and from owner approval. Run identity is immutable (today's sealed `results.json`); prior failing or stale runs are never rewritten. Reuse requires demonstrated dependency/identity compatibility for the specific check. Unknown dependency invalidates conservatively. Never reuse Windows evidence for macOS. Preserve or compact artifacts only when retained claims remain independently checkable. Independent review is not a test pass; a test pass is not release approval.

#### Incremental release-candidate requalification (owner-approved)

1. Freeze and identify an initial committed candidate. Run the cheap mandatory release preflight **before** any expensive stage: full selection/collection consistency, current inventory, config and lock consistency, environment/capabilities, disk space, authorization, policy, test metadata and prerequisites. Fail closed before expensive execution if prerequisites are invalid.
2. Execute all required initial release stages on their native platform under explicit authorization, with immutable stage records and a full run verdict. Store passing stage/check evidence even if another stage fails, labelled with its scope; a failed run itself is never a canonical PASS, and evidence from failed containment, inconsistent reports, missing identity or incomplete execution is not trustworthy. Preserve separate qualification scenarios and manual requirements.
3. If a narrowly scoped defect/administrative check fails, fix it, commit, compute the exact candidate diff and evidence impact (source and transitive dependencies, tests/fixtures, lock/environment/profile, guard/policy, selection, packaging, native journeys and scenario dependencies). Rerun failed checks, the defect's regression and all invalidated checks; include both OSes if a shared change affects both. For metadata-only changes, prove the actual test/guard obligations did not change before carrying behavioural evidence. If a stage was not reached, run it; never reuse FAIL/BLOCKED/NOT RUN as PASS. Revalidate final required collection/inventory and aggregate integrity. No mandatory full repeat solely because the SHA changed.
4. A change that affects shared setup/process/safety, evidence validity, the dependency tree, broad behaviour or unknown impact may invalidate many/all stages; require the appropriate broader rerun and authorization. Any global run-integrity failure invalidates the evidence it undermines. Fail closed if evidence is missing or scope cannot be established. Build on `helpers/evidence_ledger.py`; test deliberate tampering and false carry-forward.
5. Produce a final candidate-specific reconciled release manifest/report: required check → newly passed run or validated reused passing stage, original candidate/run identity, justification and dependency match, invalidated checks and reruns, platform, limitations, manual results and independent verdict. All mandatory items satisfied (or an explicitly owner-accepted documented non-material limitation; never present a waiver as PASS). Label `REQUALIFIED / PASS (composite evidence)` distinctly from `PASS (single full run)`. No rerun of an unchanged full suite just to acquire a fresh PASS label. After any later change, repeat impact validation; a docs-only closeout may carry evidence forward only after proving packaged/documented obligations unaffected (note: `README.md` is packaged, so README edits invalidate archive evidence). Historical runs remain immutable; readiness depends on complete current candidate evidence, not one run's exit code.

### 6. Documentation and hygiene rules

Adopt the canonical workspace and relevant `.ai/` guides from the owner-supplied canonical copy; `AGENTS.md` holds ACT-specific mode/authorization/cleanup/branch policy and the documentation overrides (`md-instructions/` five permanent documents; plans in `files/plans/`; `master` replaces `main`; gate path); the root `CLAUDE.md` is the thin Claude Code adapter (imports `AGENTS.md` and `AI-WORKSPACE.md`) unless a demonstrated compatibility problem requires another location. `.ai/VERIFICATION.md` stays general verification guidance and defers to `files/dev-work/verification-gate/GATE.md`, the authoritative ACT policy and command reference; neither duplicates the other.

**D-5 resolved (Revision 3; supersedes Revision 2's tracking recommendation): the AI Workspace is local-only.** The repository is public, and the owner does not authorize any workspace file to become publicly accessible through GitHub history or the eventual merge into `master`; pushing them temporarily and deleting them later would violate that. `AI-WORKSPACE.md`, `AGENTS.md`, root `CLAUDE.md`, `.ai/` and `.claude/` are gitignored and are never staged, committed or pushed, not even in a temporary commit; no public review branch carries them; no history rewrite or force-push. Local settings, credentials, private paths and machine detail stay local. When the planning chat needs to review them, the agent prepares a compact, sanitized, local-only bundle under `files/run-temp/` and reports its path; it is never committed or uploaded automatically, and no duplicate permanent copy is kept for review. Tracked documentation may describe the public development contracts, verification policies and architecture, never private workspace content. The application and its automated tests never require a workspace file: two kinds of checkout exist and both must work — a **fresh public application checkout** (Git clone, GitHub source ZIP or release ZIP: no workspace files; everything runs and every test that does not need a real environment can run) and an **AI Workspace-enabled local development checkout** (the same tree plus the local-only files, which only steer agents).

`md-instructions/` holds exactly five permanent exact-case documents (`Briefing.md`, `Handoff.md`, `Feature-Map.md`, `Decisions.md`, `Changelog.md`) and nothing else: case-sensitive real-entry checks, no case-variant aliases, no missing document, no extra or non-file entry. ACT location convention (overrides the generic workspace convention that places temporary plans in `md-instructions/`): `md-instructions/` the five permanent documents; `files/plans/` active implementation plans; `files/Archives/` protected historical archives (local-only); `files/release-history/` durable release qualification records; `dist/` protected historical distribution archives. Feature-Map.md indexes the detailed maps (which stay at `files/dev-work/feature-map/`, where the gate reads them) without duplicating content. Handoff readable in about one minute, structured as an `## Execution Snapshot` with `- **Key:** value` lines (compatible with the owner's `scripts/project-status.py`), in progress, next exact action, blockers, open issues and a short recent log; Briefing holds current architecture/constraints. Historical detail is preserved by Git: compaction records the last pre-compaction commit so `git show <sha>:md-instructions/Handoff.md` recovers the full history; durable facts move to the appropriate permanent doc first. Decisions stays append-only and Changelog keeps release history; Phase 0B also assesses their selective readability (Revision 3), preferring an index and a safe archival convention over a destructive rewrite, and preserving lasting architectural decisions, the append-only decision history, meaningful release history, unique evidence and open issues. Doc-content tests (`Tay-mar`, Decisions/Changelog phrases) are retargeted to where the fact durably lives, never deleted to make compaction pass. GATE.md (`files/dev-work/verification-gate/GATE.md`) is the authoritative ACT CLI/modes/evidence/cleanup policy.

README user-first: concise download/extract, Windows/macOS unblock, launcher and first-run choices, basic features/outputs, supported hardware and licence/model limits, updates/uninstall, troubleshooting and technical links. Source and release ZIP paths both documented. No qualification history in README (move "Release verification" and "Earlier" sections to `files/release-history/`); link evidence and state support limitations accurately. README tests (`test_long_paths.py`, `test_epub_retirement.py`) are updated deliberately with the rewrite. Windows (none today): trusted archive Properties > Unblock before extraction when available, narrowly scoped `Unblock-File -LiteralPath` example with correct quoting, extracted launcher fallback if needed, distinguish MOTW/SmartScreen from Smart App Control and other policy blocks, no broad security disablement. macOS (exists, verify current OS wording): Privacy & Security > Open Anyway, scoped `xattr -d com.apple.quarantine` for the exact trusted launcher, no recursive quarantine stripping or global Gatekeeper disablement; verify `.command` executable permission after extraction from both ZIP kinds (GitHub source ZIPs do not reliably preserve the executable bit — Phase 7 must test and document the actual behaviour). Capture real, redacted native screenshots (`files/UI-Tool-Screenshots/windows-unblock-zip-properties.png`, `macos-open-anyway.png`; existing PNGs are byte-pinned by `test_plan3_boundaries`); no fabricated screenshots or broken image links; use explicit tracked placeholder text until native captures exist and complete them before final qualification. Release README image/doc references must resolve in the release ZIP (which does not contain `files/`) or link valid public URLs; do not accidentally ship all development screenshots/maps.

Cleanup permanent rule: every agent cleans its own disposable work at checkpoint/stop, keeps only useful artifacts, reports retained/removed and actual reclaimed space. One-time classified audit of tracked and ignored files, sizes, references, unique evidence, active claims and release/runtime boundaries. Delete only demonstrably obsolete in-scope tracked files through normal reviewed commits, and known disposable local run artifacts under owner-approved policy; no blanket `git clean`/reset/history rewrite, no user files or unknown paths. Protected roots: `dist/`, `files/Archives/`, `.git/`, runtime models/caches/venvs/Python/FFmpeg (`.venv/`, `files/runtime-data/`, `files/bin/`), user data/outputs, `files/test-files/` (owner fixtures), `files/test-for-manual-listen-*`, uncommitted unrelated work, **active Git worktrees (`files/dev-work/wt082` holds the active branch and pending listening evidence)**, active other-agent scratch and required release/evidence/benchmarks. Never follow symlinks/junctions/reparse points or delete outside the allowed root; validate identity/ownership, protect locks/live processes and races; fail closed for unknown artifacts and for unreadable (ACL-locked) folders. Scope-specific cleanup only, no blind recursive delete by name/age. Repository-contained scratch (`files/run-temp/`, etc.) and reviewed existing exceptions only. Configurable retention with dry-run, disk-space preflight and measured freed bytes: immediately remove owned successful-run heavy scratch when safe; keep compact machine-readable summaries and unique failure diagnostics, release evidence and active investigation artifacts; prune superseded redundant heavy outputs by age and disk budget, protect latest applicable evidence and active runs, and maintain referenced evidence validity. Native installation/test copies and temporary packages/models are explicitly owned and removed after evidence collection. Initial defaults to validate in Phase 2 (with documented owner exceptions): successful heavy logs/scratch removed once summarized if not needed for evidence; keep 10 recent compact development runs per platform and applicable reusable evidence; retain unresolved failure diagnostics until resolved; resolved redundant heavy outputs eligible after 7 days; soft 2 GiB budget for disposable verification outputs (never protected evidence/runtime data). If no safe reclaimable space, report/block expensive work instead of deleting more. `dist/` stays ignored and protected, no overwrite; missing old archives are inventoried/reported, never downloaded or fabricated. Deleting tracked old artifacts reduces checkout clutter, not Git history size. Before deleting any tracked historical plan, move still-cited decisions (e.g. D17 lives in the tracked v0.8.0 macOS plan) into Decisions.md or link the Git blob.

## Transitional-state rules (apply to Phases 3-6)

The repository must stay launchable and verifiable at every pushed checkpoint.

1. **One production route per environment at a time.** Each environment (base, then each engine) switches from pip to uv in exactly one checkpoint; until then its legacy installer stays the production route and keeps working. The only permitted dual state is "already-migrated environments use uv, not-yet-migrated ones use their legacy installer", tracked in a table in Handoff.
2. **Legacy interpreter stays until nothing references it — for existing and fresh installs.** Existing engine envs' `pyvenv.cfg` `home` points to `files/runtime-data/python`, and the not-yet-migrated engine installers resolve the base interpreter through hard-coded consumers (`APP_PYTHON_PARTS`, `app_base_python()`, `omnivoice_runtime`, `venv_integrity`, `cleanup_state`). Phases 4-5 must not delete, move or replace that interpreter for existing installs, **and must guarantee a fresh source/release ZIP still gets a valid interpreter for every not-yet-migrated engine** (either the legacy acquisition still runs for those engines, or those consumers are pointed at the uv-managed interpreter through one resolver introduced in Phase 4). Phase 6 retires the legacy interpreter only after every environment has been rebuilt on the uv-managed interpreter (or Phase 3 decision A2 keeps it as the managed interpreter).
3. **Profiles are explicit.** Every v0.8.1 install contains pytest (it is in both base locks), so its presence cannot identify a developer checkout. Migration assigns the profile from an explicit rule recorded in the receipt (default `user`; `dev` only through an explicit developer command or marker, never inferred from installed packages), and normal launches preserve the recorded profile.
4. **Base keeps Kokoro and Chatterbox until 5C/5D.** Phase 4's base project is a parity translation of today's base lock (including Kokoro/Chatterbox/torch 2.6.0 stacks, excluding pytest which moves to the dev group); 5C and 5D remove them from base in the same checkpoint that installs the isolated replacement and switches the runtime route.
5. **Verification keeps running.** The gate's own dependencies (pytest et al.) must be available through the dev profile from Phase 4 on, with one source of truth for the gate's pytest pin; every checkpoint that changes the environment proves `verify.py --mode quick` and a focused selection run on the new environment before it is pushed.
6. **Owner production install is never the test subject.** Migration experiments use disposable copies; the owner's primary checkout (branch `0.8.1`, daily use) is untouched until the owner chooses to switch. Keep baseline/current production safe.
7. **Seams have deletion criteria.** Every temporary compatibility seam is listed in Handoff with the checkpoint that removes it; Phase 6 fails its exit criteria if any seam remains.
8. **Every pushed checkpoint can still produce a usable distribution (Revision 3).** `scripts/shared/release.py` packages an explicit root allowlist (README, `config.toml`, LICENSE, the launchers, the clone WAVs, tracked `scripts/`), which today has no `pyproject.toml` or `uv.lock`. Every migration checkpoint that introduces a file the runtime or a dependency project requires also updates the **minimum** distribution-builder contract and its packaging tests (`files/tests/test_release_packaging.py`) in that same checkpoint: Phase 4 packages the root base `pyproject.toml` and `uv.lock`; 5A-5D each package their engine's dependency project and lockfile; Phase 6 removes retired files from the allowlist. A checkpoint whose archive would lack a required file is not done. Broader deterministic archive generation and final distribution qualification stay in Phase 7 and Phases 8-9.

## Architecture decision records to settle (approaches and recommendations)

These are genuine design choices the approved requirements leave open. Each names the checkpoint that decides it on evidence; the recommendation is the default unless the experiment fails or the owner chooses otherwise. Items marked **owner** conflict with an earlier owner decision if the alternative is taken.

- **A1 — Engine environment layout under a uv-managed base (Phase 3 measures; the owner decides).** uv deletes and recreates a project environment it judges incompatible (e.g. interpreter change), which would take `.venv/engines/*` with it. **Revision 3: neither architecture is assumed proven, and no recommendation stands before the evidence.** Phase 3 genuinely compares (1) nested `.venv/engines/<engine>` environments, with journaled protection during base-environment recreation (the wrapper checks interpreter/identity first and, when a base rebuild is needed, moves `.venv/engines` aside by same-volume rename under the install lock, rebuilds, and renames it back to the identical path, journaled for crash recovery), against (2) independent sibling engine environments (e.g. `.venv-engines/<engine>`) that structurally avoid base-repair coupling. Each is measured for path depth (deepest file and native library, long paths off/on), repair complexity, rollback requirements, physical disk usage and reliability under injected interruption, and uv's actual behaviour on interpreter mismatch, `--exact` sync and foreign directories inside the env is demonstrated. **Scope (Pre-Phase 1A):** A1 concerns only where the *independent engine environments* live (nested under `.venv/engines/<engine>` versus siblings). The main application environment is always `.venv/` directly inside the ACT application root (fixed requirement; not open for redesign). The 2026-11-13 unified-layout decision for the engines stands until the owner approves otherwise: the Phase 3 report presents the evidence and a recommendation for owner approval and never silently overturns it. (A third option, `files/runtime-data/envs/<engine>`, adds about 20 path characters on already-tight depths and is out unless the measurements say otherwise.) **Owner decision (Revision 7, 2026-11-27): APPROVED (2), independent siblings `ACT_ROOT/.venv-engines/<engine>/`; the engine portion of the 2026-11-13 unified-layout decision is superseded; the base stays `ACT_ROOT/.venv/`.** Evidence: uv deletes the whole base `.venv`, nested engines included, when it recreates it (Windows 3A, macOS 3B); siblings survive, also with an engine process running.
- **A2 — Who acquires CPython (Phase 3).** (A, recommended, matches the approved "uv-managed CPython") `uv python install <exact 3.12 patch+build>` into `files/runtime-data/` with registry and bin installation disabled and downloads otherwise disabled; uv verifies the download against its embedded checksums; ACT records and re-checks the interpreter identity. (B, fallback) keep ACT's existing hash-pinned PBS acquisition (the same build family) and point uv at it with downloads disabled — zero interpreter migration and existing engine `home` paths stay valid, but bespoke acquisition code remains. Choose B only if A fails the registry/no-global, Tk, path-depth or offline-repair proofs; report it as a deviation. **Owner decision (Revision 7, 2026-11-27): APPROVED A, preserving the exact existing pinned CPython 3.12.15 + PBS 20261009 build through ACT-owned download metadata** (`--python-downloads-json-url`), proved on Windows (byte-identical) and macOS (identical except uv's two install-time macOS patches, `libpython3.12.dylib` install name and `_sysconfigdata`; Phase 3B report §2).
- **A3 — Kokoro/Chatterbox stacks after isolation (Phase 3 measures; 5C/5D implement).** Today they share one Chatterbox-driven stack (torch 2.6.0, numpy 1.26.4, transformers 5.2.0); Kokoro has never been qualified on anything else. (A, recommended, approved) two independent projects that both start from the exact current pins — no requalification of Kokoro's stack in v0.8.2, independent evolution later, clean Chatterbox removal in v0.9.0; disk cost is a second torch CPU stack only for users who select Chatterbox. (B) one shared legacy-stack project for both — less disk, but contradicts "separate projects" and complicates v0.9.0 removal. (C) leave Chatterbox in base — out of approved scope.
- **A4 — Link mode and cache retention (Phase 3; owner accepts the disk cost, D-8).** Windows `copy` unless hardlink isolation/repair is demonstrated; macOS `clone`. `copy` plus an offline-first cache keeps a second physical copy of every installed package set (Qwen3 env 5.3 GB, OmniVoice 7.9 GB today), which conflicts with "no hidden permanent duplication of GBs" unless it is visible and bounded. Phase 3 measures physical disk for each mode and proposes a cache retention rule (e.g. keep only artifacts referenced by current locks; prune superseded ones) so the owner can choose between disk cost and offline repair depth. **Owner decision (Revision 7, 2026-11-27): APPROVED Windows `copy`, the base repair cache retained, no persistent Qwen3/OmniVoice package cache by default (those engines repair by a consented re-download), macOS `clone` subject to native proof — proved in Phase 3B (warm install 0.56 s and 18 MiB physical, in-place damage isolated from the cache, offline repair 0.10 s). `hardlink` is never used.**
- **A5 — Machine-wide heavyweight lock without persistent global artifacts (Phase 1A).** Windows: a named kernel mutex in the `Global\` namespace with an explicit security descriptor (a `Local\` mutex is per logon session); fail closed on access-denied (e.g. low-integrity or sandboxed agent processes) and test it across Claude Code and Codex processes. macOS: `flock` on a file in the per-user `$TMPDIR` — a small file outside the repository that persists until OS cleanup, so it needs explicit owner approval as an exception (D-1/D-2 report) or an alternative kernel-held primitive. Prove stale-holder recovery. **Approved in principle (Pre-Phase 1A, 2026-11-25):** native OS-backed heavyweight verification locking: a Windows named kernel mutex with appropriate machine-wide semantics; the macOS equivalent is evaluated in the Phase 1A architecture spike. Any new persistent external lock artifact or location needs separate owner approval. Implementation is not authorized until the spike is reviewed.
  - **A5-W (Revision 5, owner decision): Windows.** The heavyweight lock is a native, machine-wide OS primitive (a named kernel object with machine-wide semantics). Its durable recovery records live in one protected control directory inside the development checkout `C:\ACT-Dev` (a development location; production never depends on it). One authority is shared by every checkout on the machine; any failure to create, open or verify the lock or its control records fails closed; there is **no checkout-local fallback**. The object name, security descriptor, control-directory layout and stale-holder recovery are defined and implemented in Phase 1A-2. Phase 1A-1 creates no production control store.
  - **A5-M (Revision 5, owner decision): macOS.** The lock lives in a shared, developer-only location in a stable machine-common domain, adopted only after a native proof on HOME-MacOS and the owner's approval of that exact location. A per-checkout or per-user location is not machine-wide and does not satisfy A5. Until the proof and approval exist, heavyweight verification on macOS stays blocked.
- **A6 — Consent record (Phase 1A).** Recommended: an owner-run `verify.py authorize …` that requires an interactive console confirmation, writes a scoped record (mode/scenario, platform, candidate SHA+tree, expiry, run budget) under ignored gate outputs, and is consumed/expired by the run; agents are forbidden by `AGENTS.md` from running it. Document the trust boundary. **Approved in principle (Pre-Phase 1A, 2026-11-25):** owner-issued, scoped heavyweight-verification authorization records bound to candidate identity, platform, permitted scope, expiry and execution budget; consumption, concurrency and trust-boundary semantics are defined in the Phase 1A architecture spike. Implementation is not authorized until the spike is reviewed.
  - **A6-R (Revision 5, owner decision): single-attempt semantics.** One authorization admits exactly one execution attempt of its named scope on its platform and candidate, before its expiry and within its budget. It is consumed when the attempt is admitted and is never refunded by a failure, an interruption or a crash; a retry needs a new authorization. Agents never mint one. Implemented in Phase 1A-2.

## Owner decisions

Genuine decisions; each lists when it is needed. Everything else is delegated engineering judgement within the approved requirements.

- **D-1 Implementation/verification location: APPROVED (Pre-Phase 1A, 2026-11-25): `C:\ACT-Dev`.** A dedicated short-path Git clone with its own real root `.venv/`: an explicit exception to the earlier repository-location restriction and a development location only (§2). The earlier options (a named clone under `C:\t\`, switching the primary checkout, docs-only in `wt082`) are superseded; `C:\t\a82` stays until D-2.
- **D-2 External scratch under `C:\t\` (~14.5 GB) — needed by Phase 2.** Classify and remove owned disposable folders (`d1-d4`, `f1`, `fc`, `pytest-of-*`, `guardian.bak`) after confirming no unique evidence; keep or retire `a82` per D-1.
- **D-3 ACL-locked folders — needed by Phase 2.** They can only be reclaimed by an owner-run `takeown`/`icacls` (administrator). Leave them and report, or authorize a scripted owner-run reclamation.
- **D-4 The owner's uncommitted plan/release-history archiving on `0.8.1` — needed by Phase 2.** Adopt it on `0.8.2` (delete the 12 duplicated plans after moving cited decisions; decide whether the 5 release-history files without a local copy are deleted from the tree — they stay in Git history), or keep them tracked.
- **D-5 Workspace tracking — RESOLVED (Phase 0A): local-only.** The owner approved adopting the canonical AI Workspace after a privacy review but not making any of its files public. `AI-WORKSPACE.md`, `AGENTS.md`, root `CLAUDE.md`, `.ai/` and `.claude/` are gitignored and never staged, committed or pushed (§6). Revision 2's recommendation to track them is superseded.
- **D-6 Windows PowerShell-blocked fallback — APPROVED (2026-11-27, Phase 4 prompt) and implemented in Phase 4:** a contained `curl.exe`/`certutil`/`tar.exe` fallback with pinned hashes; no PATH Python.
- **D-7 v0.8.1 publication state — RESOLVED (Phase 0A); version bump in Phase 7.** v0.8.1 is published on GitHub (2026-11-21T05:45:50Z, both official assets; see the Git baseline). Phase 0B corrects the stale release statements; `VERSION` becomes `0.8.2` only in Phase 7, never in 0A/0B.
- **D-8 Disk cost vs offline repair depth — APPROVED (Revision 7, 2026-11-27)** with A4 above: base repair cache retained; no persistent Qwen3/OmniVoice package cache by default. Optional, open: a retained OmniVoice cache on macOS, where clone makes it cheap (Phase 3B report §12).
- **DOC-1 Classified historical documentation archival: APPROVED (Pre-Phase 1A, 2026-11-25), performed in Phase 2.** Exactly five permanent documents stay in `md-instructions/`. Authoritative historical Decisions and Changelog entries are preserved in tracked per-era documents under `files/documentation-history/decisions/` and `files/documentation-history/changelog/`, keeping indexes, links and meaningful historical evidence; protected local-only `files/Archives/` stays separate. Nothing is archived before Phase 2.
- **ENTRY Verification entrypoints: DECIDED (Revision 5, Phase 1A-1).** Every executable verification entrypoint (a `__main__` block under the gate, `files/dev-tools` or the test helpers) is classified in `verification.json` `entrypoints` as active, maintained or obsolete (plus bounded fixtures and support tools), with its routine disposition (refused, data-only, bounded) and declared effects; automatic discovery fails a new unclassified entrypoint. Active and maintained heavyweight roots refuse routine starts (1A-1) and gain admission in 1A-2; obsolete entrypoints are refused and are Phase 2 removal candidates.
- **Base environment location: FIXED REQUIREMENT (Pre-Phase 1A).** The main application virtual environment is always `.venv/` directly inside the ACT application root (development checkouts, GitHub source ZIPs, official release ZIPs, both operating systems); no hard-coded dependence on `C:\ACT-Dev` in production code, launchers, packaging or user documentation. Phase 3 A1 concerns independent engine environments only.

## Checkpoints

Every checkpoint follows §2. Each is separately reviewed; sub-checkpoints are intentional bounded stops. No full/native/expensive qualification during routine phases without separate owner authorization. Before changing dependencies or test infrastructure, capture representative baseline evidence (v0.8.1 and/or current v0.8.2) without modifying production installations. A blocked native measurement is recorded, not treated as passing. Checkpoints give **Prerequisites**, **Touchpoints** (indicative, re-verify), **Work**, **Verify**, **Exit criteria** and **Report** items where they add something beyond §2; where a field is omitted, §2 and the checkpoint's Verify list are the whole requirement, and the report always includes §2's standard items.

### 0A — Documentation contract, canonical workspace and interim verification rule

- **Prerequisites:** this plan reviewed by the planning chat; D-5 answered (resolved: local-only).
- **Touchpoints:** local-only (never tracked) `AGENTS.md`, root `CLAUDE.md`, `AI-WORKSPACE.md`, `.ai/*`; `.gitignore`; `files/dev-work/verification-gate/verify.py` (`CANONICAL_DOCS`, `check_doc_names`, docstring/epilog wording only); `files/tests/test_repository_contract.py`; `files/tests/test_plan3_boundaries.py:1876`; the document fixture in `files/tests/test_verification_gate_contract.py:74-76` (`files/tests/test_verify_evidence.py` only records the real `docnames` answer); new `md-instructions/Feature-Map.md`; new `files/dev-work/verification-gate/GATE.md`; this plan moved to `files/plans/`; Briefing's contract paragraph; Decisions (superseding entries).
- **Work (one commit, so the contract is never red again):**
  1. Replace the exact-four contract with exactly five permanent exact-case documents and nothing else in `md-instructions/` in every enforcer and fixture; move this plan to `files/plans/` with a tracked rename; create `md-instructions/Feature-Map.md`: an index of the nine maps (one line each), stating that `coverage.json` is the ID authority and the detailed maps stay at `files/dev-work/feature-map/`. Tests: exact-case names, case-only aliases rejected, a missing permanent doc rejected, extra and non-file entries rejected, a plan in `md-instructions/` rejected with a pointer to `files/plans/`, plans in `files/plans/` accepted, the Feature-Map index matching the maps folder, and the local-only workspace paths ignored and untracked (works in a fresh clone).
  2. Adopt the workspace per D-5, local-only: confirm local copies against the owner-supplied canonical version before adopting any; never fabricate a canonical file or substitute an older template. ACT-specific `AGENTS.md` (`master`, five documents and `files/plans/`, interim verification rule, authorization, cleanup, CRLF splice procedure, location rule — "pending D-1" until decided — and no co-author trailers) and the thin root `CLAUDE.md` adapter; preserve any unique owner rule of an existing `.claude/CLAUDE.md` and avoid competing active entrypoints; ignore precisely these paths; record the superseding Decisions entries.
  3. **Interim verification rule (in force immediately, before gate code changes)** in `GATE.md` (authoritative) and the local `AGENTS.md`: never run `--mode full`, `--mode qualification`, `--mode changed`, `--mode focused --feature` or `--journey` (any mode) during ordinary implementation; use `--mode focused --test …` with explicitly named selectors, or a safe direct targeted pytest run **with the guards**: the repository's conftest guards active, guarded groups only through `files/tests/guarded_pytest.py` (via the gate), a short repository-contained basetemp, and the gate (with its approved `%TEMP%\act-gate` root) for modules that build nested git repositories. Document actual current command capabilities, limitations and costs.
  4. Inventory every instruction/call site that encourages full runs and every consumer of the old contract; record them in GATE.md for Phase 1A.
- **Verify:** focused runs of the contract tests and affected gate self-tests (`test_repository_contract`, `test_plan3_boundaries` doc test, `test_verification_gate_contract` doc fixtures, `test_verify_evidence` doc-name cases); link/format check of new docs; staged-file privacy check. No journeys, no full, no installs.
- **Exit criteria:** contract checks green with this plan in `files/plans/`; no workspace file staged or in the candidate tree; a fresh agent can orient from `AGENTS.md` alone.
- **Record (Phase 0A, 2026-11-25).** The owner-supplied canonical `AI-WORKSPACE.md` was not found on this machine (every local copy is the older `bd91c654e279` template; no `VERIFICATION.md`, `WORKFLOWS.md` or `LAYOUT.md` exists anywhere locally). Adopted local-only in the `0.8.2` development checkout: an ACT-specific `AGENTS.md` (self-sufficient) and a thin root `CLAUDE.md`. Not adopted, pending the owner's canonical copy: `AI-WORKSPACE.md`, the `.ai/` guides and `.ai/VERIFICATION.md` (until then `AGENTS.md` links `GATE.md` directly). Results, blockers and the next action are in Handoff.

### 0B — Handoff and Briefing compaction; Decisions and Changelog readability

- **Prerequisites:** 0A pushed; D-7 resolved (v0.8.1 published 2026-11-21).
- **Touchpoints:** `md-instructions/Handoff.md`, `Briefing.md`, `Decisions.md` and `Changelog.md` (readability assessment; Changelog's v0.8.1 status), `files/tests/test_chatterbox_selected_tuning.py:300`, `test_speech_g1.py:77-81`, `test_epub_retirement.py:917-938` (only if a fact they pin moves), `verify.py` `check_docs` expectations.
- **Decisions and Changelog (Revision 3).** Assess their selective readability as well (Decisions 1.12 MB append-only, newest on top with ordering that breaks near the end; Changelog 355 KB). Prefer a selective index (for example the standing decisions an agent must know, linked to their dated entries) and a safe archival convention over a destructive rewrite. Preserve lasting architectural decisions, the append-only decision history, meaningful release history, unique evidence and open issues. Propose any archival split for review rather than performing it unasked.
- **Work:** extract the complete open-item list from the current Handoff/Briefing first (Shadow Slave listening + independent review; Windows full-gate FAIL/BLOCKED causes and evidence paths; macOS pending P7 features; v0.8.1 owner-qualification items; macOS 0.8.0+macos.1 owner gates; scalability backlog; `Tay-mar` requirement; any other open/pending/blocked line), then rewrite Handoff as an `## Execution Snapshot` (`- **Key:** value` lines) + in progress + next action + blockers + open issues + short log, and Briefing as current architecture/constraints; durable facts move to Decisions/Changelog/Feature-Map first; both record the pre-compaction commit for `git show` recovery. Correct the v0.8.1 release statements per D-7. Retarget doc-content tests to where each fact durably lives. The rewritten files use one consistent line ending (LF, as `* text=auto` normalizes) and the whole-file diff is expected and stated; the numstat "no churn" check applies to splices into the unrewritten mixed-ending docs (Decisions, Changelog).
- **Verify:** the open-item list diffed against the new docs (every item present or explicitly closed with a reason); doc-content tests; `check_docs`; `scripts/project-status.py` (owner's local script) parses the snapshot if present, read-only.
- **Exit criteria:** Handoff readable in about one minute; nothing open lost; report the pre-compaction SHA, before/after sizes and the open-item diff.
- **Record (Phase 0B, 2026-11-25).** Pre-compaction commit `85462005bc203e6b33fd975e2709fe3d9014b7b3` (`git show <sha>:md-instructions/Handoff.md` and `Briefing.md` recover the originals). Handoff and Briefing were rewritten (LF); Decisions and Changelog gained navigation indexes by splice only. The `Tay-mar` requirement moved to a Decisions entry and `test_chatterbox_selected_tuning.py` now reads Decisions.md (it also asserts the entry still says the requirement is not solved); D17 is recorded in Decisions; v0.8.1 is recorded as published. The preservation ledger and results are in Handoff; an archival split of Decisions and Changelog is proposed to the planning chat, not performed.

### Pre-1A — Permanent development checkout, workspace preparation and baseline verification (2026-11-25)

- **Prerequisites:** 0A and 0B reviewed by the planning chat with carry-forward items; D-1 approved.
- **Work:** create the separate clone `C:\ACT-Dev` on `0.8.2`; adopt the local-only workspace files; provision the root `.venv/` through ACT's current, hash-locked architecture (no uv, no Phase 3/4 change); run the outstanding Phase 0A baseline (`test_verification_gate_contract.py`, `test_verify_evidence.py`) through the gate; record the approved decisions. No application, launcher, dependency, gate or test change.
- **Record (Pre-Phase 1A, 2026-11-25).** Clone of the GitHub origin, single branch `0.8.2` at `a86538b`, upstream `origin/0.8.2`, 10-character root. The base environment was provisioned offline from verified local stores of the owner's primary checkout (read-only copy): the managed interpreter (CPython 3.12.15, python-build-standalone 20261009; the whole tree hashes identically in the primary checkout, the earlier-verified `C:\t\a82` and the new copy), the 170 hash-locked wheels (all present for the Windows lock; pip checks every hash with `--require-hashes --no-index`), the spaCy model and the NLTK data, then `bootstrap.py --headless` (86 s, no network, no model download): a real `.venv/` of 172 distributions, `pyvenv.cfg` home `C:\ACT-Dev\files\runtime-data\python`, Tk 8.6.15 starts, no link or junction, deepest relative path 154 characters. Baseline `verify.py --mode focused --test files/tests/test_verification_gate_contract.py --test files/tests/test_verify_evidence.py`: preflight PASS (guarded specification and numpy pin unchanged, no drift), collection PASS, execution PASS: 411 passed (299 gate-contract + 99 evidence + 13 of the source-boundary guard the gate adds), 0 failed, 0 skipped, no journeys, 353 s, run `2026-11-25_163611_focused_8f89`; this closes the Phase 0A NOT RUN item. Agent-reported, not independent. The canonical `AI-WORKSPACE.md` and `.ai/` guides are still not on the machine (workspace adoption stays PARTIAL; the ACT-specific `AGENTS.md` and thin `CLAUDE.md` were adopted, updated for D-1).
- **Phase 0B independent-review corrections carried forward.** The Decisions index is a navigation aid, not a mechanism that automatically supersedes unlisted decisions. Outstanding historical defects are reassessed for release relevance during the final independent review. The unignored `files/run-temp/` staging hazard and the DOC-1 archival requirement are recorded for Phase 2.

### 1A — Proportional gate selection, modes and execution control (Revision 5: delivered as 1A-1, 1A-2 and 1A-3, below; the interim heavyweight restrictions in GATE.md stay in force until 1A-2 and 1A-3 replace them)

- **Prerequisites:** Phase 0B pushed on `0.8.2`; D-1 decided and provisioned (`C:\ACT-Dev`, Pre-Phase 1A, baseline PASS); A5/A6 approved in principle, their semantics defined by the Phase 1A architecture spike before any implementation.
- **Touchpoints:** `verify.py` (`MODES`, `select()`, `_sequence`, CLI, run order), `helpers/selection.py`, `verification.json` (`focused`, `changed`, `acceptance.journey_routes`, stage timeouts), `acceptance_runner.py`, `qualification/*.py` and `scaling/*.py` entry guards, `helpers/runstore.py` (statuses/budgets), new consent + lock helper module, `GATE.md`, `AGENTS.md`, tests `test_verification_gate_contract.py` (188 test functions, 3,093 lines), `test_native_acceptance.py`, `test_verify_guarded.py`, `test_macos_p1b_gate.py`, `test_suite_isolation.py`.
- **Work:** add `quick` and `regression`; remove GUI routing from focused/changed (journeys become displayed obligations); remove `changed-conservative-full` (gap → selection gap status); HEAD-vs-working-tree default with `--base`, rename detection, untracked everywhere outside ignored roots; route through the evidence ledger's import closure; preflight scope/estimate/budget output; wall/idle budgets with explicit extension; consent (A6) and machine lock (A5) enforced at every heavy entrypoint; stable exit codes; clear errors for removed behaviours. Keep guard and cleanup semantics. Update GATE.md, AGENTS.md (drop the interim "never changed" rule once safe) and tests in the same commit.
- **Verify:** gate self-tests for six modes; staged/unstaged/untracked/deletion/rename selection; explicit base; zero changes → NOT RUN; unknown routes → gap; heavy mode denied without consent, expired/mismatched consent denied; lock contention, stale lock, crash recovery; timeout/interrupt; a simulated acceptance runner proving routine modes never reach it. Representative small real runs with timings (quick, focused, changed on a small diff). No live GUI.
- **Exit criteria:** routine modes cannot start journeys, qualification or full by any path; documented timings; old callers get clear errors.

#### 1A-1 — Explicit execution plans, changed selection and routine capability classification (Revision 5)

- **Work:** one immutable, validated execution plan per request (`helpers/execution_plan.py`), validated again at the execution boundary; six-mode contracts (quick, focused, changed, regression, qualification, full) with only `full` naming the release partition; the old focused `--journey` refused with a migration message; Git changed-file selection (`helpers/git_changes.py`) and routing through the reverse import closure (`helpers/selection.py`), with selection gaps instead of widening; routine capability classification (`helpers/effects.py`, sparse `ACT_EFFECTS` declarations at real boundaries, `effects.reviewed_bounded`, the ENTRY table with automatic discovery) and the runtime envelope (`files/tests/routine_effects.py`, `files/tests/routine_pytest.py`, `conftest.py`, `helpers/routine_context.py`); qualification and full keep the interim owner-authorization rule; quick, changed, regression, focused `--feature` and qualification `--journey` resolve and print their plans only.
- **Not in 1A-1:** an authorization store or real grants, the machine lock, durable recovery, process-tree delegation, run-wide deadlines, the final evidence schema, incremental requalification, the lean inventory, a skip-policy redesign, historical cleanup, uv or dependency changes, application changes.
- **Record (Phase 1A-1, 2026-11-25).** Commit, verification runs, counts, timings, compatibility seams with their removal criteria, and limitations are in Handoff; GATE.md is the current command and policy reference.
- **Revision 5, amendment R1 (2026-11-25): 1A-1 independent review FAIL and its remediation.** The independent review of 1A-1 confirmed eleven findings; the architecture of Revision 5 (A5-W, A5-M, A6-R, ENTRY, the 1A-1/1A-2/1A-3 split) is unchanged and remains the basis. Corrected contracts: (H1) location is never evidence of a synthetic execution: a heavyweight entrypoint refuses in this checkout, another checkout or a copy, and the one exception is a reviewed synthetic gate fixture (a declared disposable tree in the session's owned disposable root whose runners are declared stand-ins); (H2) the routine child-launch contract judges the program actually started, its arguments, working directory and environment (nested pytest only through the bootstrap, shells by what they run, replacement environments must keep the envelope, unreviewed native programs refused); (H3) both pytest runners take one common early envelope before pytest is imported, with operation checks for network, model-weight reads, native input, desktop hand-off and the gate's own heavyweight callables; raw pytest is not a supported verification invocation; (H4) selectors are canonical repository identities (case, separators, links) before classification and guarded routing; (M1) the requested module or node is the scope (mixed-module semantics A to E in GATE.md); (M2) refusal accounting fails closed (stage-owned initialized ledgers, one record per cooperating process, a missing, empty, incomplete or malformed ledger is never clean); (M3) admission re-resolves the plan from the authoritative request and compares; (C1 to C4) one contained no-follow inventory, case-aware local-only privacy with index inspection, staged deletion with recreation, dependency uncertainty as gaps, and a byte-binding diagnostic candidate identity. 1A-2 and 1A-3 obligations are unchanged; the record and verification evidence are in Handoff.
- **Revision 5, amendment R2 (2026-11-26): the R1 independent review FAIL and its remediation.** The independent review of the R1 remediation confirmed eight findings: H1/R1-02 (synthetic fixture trust accepted a modified or historical real backend), H2/R1-01 (Python and shell children inherited the markers without effective restrictions), H3 (child and synthetic operation boundaries), M1/R1-05 (a test silently dropped in collection let its module pass), M2/R1-03 (a missing first child record made the obligation vanish), M2/R1-04 (malformed ledger rows raised or were ignored), C2 (private-path privacy only after reads) and C4 (ambiguous import edges were not gaps); H4, M3, C1 and C3 stay closed. The first R2 attempt ended in a **compatibility discovery and planning stop** (reported BLOCKED, nothing committed): the corrected child contract broke reviewed fixtures and measurements whose treatment was an owner decision. The owner's continuation decided: **D-R2-1** explained termination -- a required participant may end without its own end record only when its pre-launch reservation expected that lifecycle, it initialized its accounting, its owner recorded the stop's intent and action for its own identity before the outcome was independently observed, mechanism and outcome agree, its descendants are reconciled and nothing unexpected was refused; a kill request alone, a post-hoc explanation or a child that never initialized is never explained, no graceful end record is manufactured, and interrupted gate evidence stays incomplete; **D-R2-2** exact reviewed bounded startup profiles for the tk_proof `sitecustomize` measurements (production timeout path, interpreter, bytes, `PYTHONPATH`, disposable paths and expected hang bound, parent-side evidence), the qwen3_environment_layout controls preserved, ordinary imports through the bootstrap, arbitrary `PYTHONPATH`/`PYTHONHOME`/`PYTHONSTARTUP`/`sitecustomize`/`usercustomize` and startup hooks unapproved; **D-R2-3** one exact profile for the `-I -S` pre-venv footprint probe, run unchanged; **D-R2-4** an exact native profile for the Low-integrity `CreateProcessAsUserW` launches (no lowered labels, no widened ledger permissions, unreviewed ctypes process creation refused), multiprocessing `spawn` children through the bootstrap with spawn semantics kept, and recipe-based cmd/PowerShell/bash fixtures with no arbitrary shell text, stdin programs, expansions, chains or encoded commands; **D-R2-5** one bounded affected-suite routine compatibility campaign from a finite manifest (10 minutes per focused batch, 45 minutes aggregate, one sequential pass, disk checked between batches, never a full gate or sweep). Corrected contracts: (H1) synthetic fixtures are positive recipes (`act-synthetic-fixture/2`: each stand-in exactly a reviewed recipe's bytes in this checkout, with closed-vocabulary data); (H2) one side-effect-free launch decision -- refuse, bootstrap through `files/tests/routine_child.py`, or an exact reviewed profile (`files/tests/routine_fixtures.py`) -- prepared through a verification-only wrapper of the pinned CPython 3.12 `Popen._execute_child`; (H3) the gate binds each stage's runner to a launch it reserved; (M1) the probe's initial collection inventory must equal what ran plus what was deselected; (M2) effect-ledger format 3 with exclusive pre-launch reservations, spawn and observation rows, explained stops and a total reader; (C2) the local-only rule applies before any file is read or written as evidence; (C4) an ambiguous dotted import is a gap. The implemented R2 then stopped BLOCKED in self-verification (the first campaign exhausted its budget at 16 of 19 batches, and the real v3 guarded stages failed because their scrubbed worker environments dropped the routine marker); nothing was committed. The owner then decided: **D-R2-6** replace R1's raw-pytest `bypass-bootstrap` case with a refusal-before-execution control (an execution sentinel, a positive control through the bootstrap) and keep the gate-level missing-session invariant; **D-R2-7** exact reviewed worker network-guard measurement profiles for the OmniVoice modules, the worker's own guard deciding first and an independent fail-safe still refusing real network; **D-R2-8** exact reviewed bounded stand-ins for fast cancellation (implemented as an inert-program profile run unchanged; an effect-capable child that never initialized stays a failure); **D-R2-9** the scrubbed guarded workers keep their six-name environment under exact profiles (implemented for the v3 supervisor fake worker, the read-only planning worker and the planning bridge worker, each with its own stricter isolation; no generic marker restoration); **D-R2-10** one further bounded campaign (at most 120 minutes in up to three 40-minute segments, 10 minutes per batch, at least 10 GiB free before a segment) replacing the exhausted one. The recovery also corrected the accounting it exposed, each with positive and negative controls (Decisions (11)): exact per-test `routine_stop` markers for the deliberate stops of effect-capable children; an exit racing a participant's own end record, a leaf or descendant of a stopped tree, and a stop made after a worker had ended are accounted only with explained-stop evidence; kill-on-close Job closes are recorded (`close-job`) and Job membership (`contained`) lets an explained stop of a holder account what its Job ended; the gate keeps the session role only for the reviewed fake-pytest recipe, which writes the M1 inventory; a Git failure in the evidence map's privacy check no longer crashes a run. **D-R2-10 result (2026-11-27):** after a gate pilot on this tree, the campaign resolved all 17 manifest batches and five named control runs of both real guarded groups in three segments (74 of 120 minutes; the second segment first waited on disk space the owner released). Each batch's pytest, routine-effects and cleanup passed except: batch 3, whose requested-scope check failed on a manual Kokoro script the manifest wrongly requested (corrected by `verification.json` `inventory.modules_without_tests`; the FAIL stays in the record); batch 9, whose skip policy failed on a Qwen3 test skipped for want of a Qwen3 environment (pre-existing, environment-only, not waived); and batch 12, whose routine-effects found the deliberate Tcl_AsyncDelete crash test of `test_tk_finalisation.py` without its exact `routine_stop("native-crash", codes=(0x80000003,))` marker -- fixed, with a marker-off control, and its rerun on the fixed candidate PASSES. 1A-2 and 1A-3 obligations are unchanged and 1A-2 stays on hold until the owner releases it; the record and verification evidence are in Handoff.
- **Revision 5, amendment R3 (2026-11-27): the R2 independent review FAIL and its bounded remediation.** The independent Codex review of R2 (b96c36f; sanitized summary `files/codex-summary-for-remote-access/ACT-v0.8.2-Phase-1A-1-R2-independent-review.md`) returned FAIL; the planning chat accepted it. R3 corrected six groups without changing this architecture (the plan, GateRun, stage supervisor, routine bootstrap, positive recipes, Inventory, session probe, ledger format 3 and sealed evidence are reused): **R3-01** one startup check for every Python launch (nested runners included; the user site judged too), `routine_pytest.py` imports nothing from the working directory, its folder or PYTHONPATH before its bootstrap and a nested runner's PYTHONPATH is restored only after its envelope, the inert profile needs a trusted import path, and the final admission compares executable, complete arguments, working directory, environment values and the reviewed profile with what was prepared; **R3-02** a synthetic recipe is admitted on its actual command (destinations inside its fixture tree without links, plain identifiers, exact options), the gate's operation check is given the exact supervised command, stage 0 runs only as a disposable copy with nothing to prove before consent but a proved disposable state, and cmd/bash startup and helper resolution are bound (macOS proof pending); **R3-03** every completed reserved launch needs its reserving parent's own spawn and exactly one terminal observation, an explained stop is one successful action bound to the owned process, its chronology and its exact code (a kill-on-close Job close leaves 0), a taskkill is recorded from its actual result, descendants are accounted only after the proved stop by its writer, and lifecycle expectations reach only the opening thread and the threads it starts; **R3-04** privacy fails closed before any read (mandatory local-only policy, no-follow reads and blob ids from contained bytes, names before content and rename detection only without private sides, filtered historical maps, withheld Git stderr and argv, no CURRENT over a privacy problem); **R3-05** the exact read-only Qwen3 selfcheck regains its bounded profile (the installed-library proof is an owner-deferred environment obligation, not a skip-policy waiver); **R3-06** Briefing and Handoff align with GATE.md. **R3 result (2026-11-27, agent-run, not independent):** a gate pilot (3879, 93ce, 2eed, a481) passed; the owner-authorized R3 campaign (every R2 campaign batch plus the new privacy module, three 40-minute segments, 4,488 of 7,200 s) ran 24 of 25 batches: 22 PASS, and two FAIL kept in the record (the R3-02 bindings refused two reviewed forms, the packaged macOS launcher's Git-bash shim PATH and D-R2-2's stage-0 Tk measurement; both re-admitted exactly with controls, and their reruns PASS on the fixed candidate). R2's batch 3 (Kokoro manifest error) and batch 9 (the one environment-blocked Qwen3 node, excluded and kept as the obligation) both PASS as corrected. The guarded control holding `test_optional_setup_tk_harness_v3.py`, `test_spacy_consumer.py` and `test_p05b_isolation.py` did not fit the third segment and was NOT executed in R3. 1A-2 stays on hold.

#### 1A-2 — Heavyweight admission (Revision 5)

- **Work:** the machine-wide lock (A5-W; A5-M only after its native proof and the owner's approval), single-attempt authorization records (A6-R), admission enforced at every active and maintained heavyweight entrypoint (ENTRY) and delegated from a live coordinator to its process tree, stale-holder and crash recovery, run-wide deadlines; an authorized full run's stages admitted for their declared effects.
- **Verify:** heavy modes denied without consent; expired, mismatched or consumed consent denied; lock contention across checkouts, stale lock and crash recovery; a crashed first run's surviving descendants block a second checkout; the evidence reader rejects a PASS that lacks requested work, a required guard, cleanup or authorization evidence.

#### 1A-3 — Execution integration of the plan-only modes (Revision 5)

- **Work:** execution and evidence for quick, changed, regression, focused `--feature` and qualification `--journey`; preflight scope, estimated cost and budgets; wall and idle budgets with explicit extension; remove the plan-only seams; representative small real runs with timings (quick, focused, changed on a small diff).

### Verification simplification (Revision 6, 2026-11-27) — Phase 1A consolidated

- **Owner directive.** Stop over-engineering the verification system and return to application development. Two of eighteen checkpoints were complete, Phase 1A-1 had failed four independent reviews (1A-1, R1, R2, R3), and the R-series had consumed disproportionate time, tokens and compute. The owner delegated the evaluation and implementation of the read-only simplification investigation (`files/codex-summary-for-remote-access/ACT-v0.8.2-Verification-Simplification-Investigation.md`, Codex, report commit `ec3343b`) to this checkpoint, within the boundaries of the directive. R4 is not implemented. The R1, R2 and R3 FAIL verdicts stand in the record.
- **Why the previous approach was disproportionate.** It designed against an adversarial test suite instead of trusted repository tests and cooperating agents: every Python child was intercepted (a wrapper of CPython's private `Popen._execute_child`, thread and multiprocessing patching), rebootstrapped through `routine_child.py`, reserved before it existed, accounted in per-process ledgers and reconciled with "explained stops"; every legitimate fixture command needed an exact reviewed profile (`routine_fixtures.py`). The campaign that qualified R3 ran 24 batches in 75 minutes over 26,902 launch entries, and two of its failures were the envelope refusing legitimate fixtures (a Git Bash launcher shim and a Tk startup measurement). Each review found new edge cases in the accounting rather than application risk. A Python update or a changed fixture command would have required revalidating every profile.
- **The revised practical verification contract (replaces Revision 5's routine-envelope requirements; GATE.md is authoritative).** Standard pytest, started by the gate as `python -u -s -m pytest` in a scrubbed environment (no PYTHONPATH, startup or user-site code, opt-ins or pytest overrides). Explicit execution plans with intelligent affected-test selection (`changed` through Git and the reverse import closure; gaps instead of widening), static checks, explicit test classifications (`ACT_EFFECTS`, the entrypoint table, guarded membership). Stage-level supervision (deadline, stall limit, kill-on-close Job or process group, survivors reported). A PASS needs the stage's exit, JUnit, the session probe and the requested scope to agree, plus clean cleanup and an unchanged tree. A small routine guard in every pytest process: the routine marker inherited by every ordinary child, opt-ins scrubbed, non-loopback network, real model-weight reads, native input and desktop hand-offs refused in-process, refusals failing their test even when caught. The heavyweight entrypoints check the marker themselves. The guarded runner keeps its own stronger process, write, network and lifetime guards. Candidate identity, privacy before reads (D-5) and concise evidence per run. Heavyweight work (full, qualification scenarios, journeys, real engines, installs, downloads, benchmarks, release builds) only with the owner's authorization for the named run.
- **Removed.** `files/tests/routine_child.py`, `routine_fixtures.py`, `routine_pytest.py`; the launch interception, child bootstrap, thread and multiprocessing patching, launch reservations, per-child effect ledgers, explained-stop accounting and exact fixture profiles in `routine_effects.py` (rewritten as the small guard) and `helpers/routine_context.py` (reduced to the marker, entrypoint checks and the synthetic fixture declaration); the gate's stage ledgers, `bind_stage`, `settle_stage`, `check_routine_effects` and the `routine-effects` check; the guarded runner's stacked envelope and ledger verdict; the `routine_stop` markers in application tests; and the infrastructure-only tests of those mechanisms (`test_routine_accounting.py`, `test_routine_effects.py`, the gate-contract ledger-damage and bootstrap-bypass cases). Three application tests that had been bent around the envelope returned to their pre-1A-1 form.
- **Retained.** The plan, selection, admission and requested-scope machinery of 1A-1 (`execution_plan`, `selection`, `git_changes`, `repo_files`, `effects`), the session probe with its collection reconciliation, stage supervision, privacy before reads, candidate identity, historical readers (legacy and ledger-era runs stay readable under their original rules), the guarded groups and their runner, and the entrypoint self-checks.
- **Added (small, each justified).** `files/tests/test_routine_guard.py` (five tests: marker, scrub, swallowed refusal, in-process refusals, synthetic exception, real gate refusal, entrypoint self-guards) replaces the two retired infrastructure suites for the retained guarantees. Three quick checks that `verification.json` already promised but `verify.py` never implemented (`doc-links`, `json-validity`, `import-smoke`, about 70 lines), because quick now executes.
- **R3 findings.** R3-01 (relative PYTHONPATH at direct startup): corrected for the gate (the stage interpreter starts from a scrubbed environment) and superseded for the direct helper, which is retired; a direct run is a developer check, not evidence. R3-02 (linked journey output): corrected at the writer (the scripted acceptance stand-in creates journey folders exclusively under a non-linked evidence folder, plain identifiers only). R3-03 (terminal row without pid or outcome): superseded; the per-child ledger and its PASS claim are removed together, and the stage is judged by its actual pid, exit, session and cleanup. R3-04 (`.codex/` missing from D-5): corrected. R3-05 (Qwen3 selfcheck cache destinations): superseded; the routine selfcheck exception is retired, and the installed-library proof stays a named environment obligation (offline, every cache and config destination disposable). R3-06 (stale Handoff status): corrected. Evidence finding (a published report made `other_digest` stale): corrected; review summaries and GATE.md are the `docs` digest class.
- **Explicit dispositions of the R3 open obligations.** The omitted guarded control (`test_optional_setup_tk_harness_v3.py`, `test_spacy_consumer.py`, `test_p05b_isolation.py`, NOT RUN in R3) was executed on the simplified guarded runner in run `2026-11-27_114450_focused_629b`: v3-planning 83 passed (the same 83 cases as R2's `fdcf`), with `test_optional_setup_supervisor_v3.py` for v3-supervisor 75 passed, under the owner's authorization of offline synthetic fixture installations in disposable test environments; PASS on the simplified runner (it does not retroactively pass R3). The Qwen3 installed-library proof: OUTSTANDING, owner-deferred environment obligation; it needs the pinned Qwen3 environment and the Base model's `generation_config.json`, which this checkpoint did not install or download. Native macOS verification of the R2/R3 envelopes: SUPERSEDED with the envelopes; native macOS verification of the simplified routine path (marker inheritance, stage process groups, case-sensitive routing) is OUTSTANDING and joins Phase 3B's native work.
- **Phase 1A-2, reduced and deferred.** No authorization store, delegated grants, SQLite issuance or automatic crash recovery. When the first genuinely needed heavyweight run arrives: one owner-supervised attempt naming scope, candidate, platform, effects and budget; serialization across checkouts by an OS lock; manual resolution after a timeout or interruption; never killing by image name. A5-W, A5-M and A6-R stay approved in principle and are implemented only to that reduced extent. Until then the interim rule (owner authorization per named run) governs, and full and journey execution stay unavailable where serialization or ownership is unproved.
- **Phase 1A-3, consolidated.** Its routine part is delivered here: quick, focused `--feature`, changed and regression execute through the same dispatcher. Not delivered: `qualification --journey` execution (stays plan-only until a heavyweight run needs it), preflight cost estimates and budgets with explicit extension (the existing per-stage deadlines are the budget).
- **Phase 1B, split.** Delivered here, the small part truthful reporting needs: documentation (GATE.md, review summaries, plans) never invalidates executable evidence; routine evidence never qualifies a different commit automatically. Moved off the critical path: the lean inventory, stable-selector migration of `coverage.json`, `source_review` stamp removal and the reason-category skip policy go to Phase 2's hygiene (as touched; no bulk conversion), and release requalification and evidence reuse go to Phase 8/9 where a release needs them.
- **Checkpoint record (honest progress).** Completed: 0A, 0B (and the Pre-1A preparation, not counted). Phase 1A: completed by this consolidated checkpoint as simplified (1A-1's retained parts and routine 1A-3), agent-verified, not independently reviewed; 1A-1's own review history is FAIL x4 and is not rewritten. Deferred: 1A-2 (reduced), the non-routine parts of 1A-3. Split: 1B (truthful-reporting part done here; the rest deferred as above). Outstanding: 2, 3A, 3B, 4, 5A, 5B, 5C, 5D, 6, 7, 8, 9.
- **Revised roadmap.** Phase 2 (classified repository hygiene, dry-run first, protected and undecided material left alone; it absorbs the touched-as-needed part of 1B) → Phase 3A Windows uv feasibility and 3B native macOS proof (owner-authorized where they install or download) → Phase 4 locked base provisioning (after both, or an explicit macOS deferral) → Phases 5A-5D engine isolation in roadmap order (Qwen3, OmniVoice, Kokoro, Chatterbox) → 6, 7, 8, 9 unchanged. The root `.venv`, the existing regression contracts and VERSION 0.8.1 stay. The gate adds no prerequisite to these product phases beyond the checks their work uses.
- **Verification of this checkpoint (agent-run, not independent; within the owner's 20-minute budget).** Gate runs in `C:\ACT-Dev` on HEAD `ec3343b` plus the working changes: `2026-11-27_113829_quick_88e9` quick PASS (the seven static checks and the import smoke, 12 s); `2026-11-27_113901_focused_f2c6` FAIL, kept in the record (28 modules: the gate's own modules, `test_routine_guard.py`, and representative application modules whose `routine_stop` markers were removed or which start children -- Qwen3 process, runtime, setup, synth, lifecycle locks and nested adoption, TTS work area, M4B continuous, media children, launch crash detection, cleanup engine lease, Tk finalisation, first-run setup close, optional TTS setup, OmniVoice synth, the M4B metadata plan; 1,480 passed, 87 policy-named skips, 7 failed, all in `test_launcher_isolation.py`, whose disposable checkout copy lacked the new guard module; the fixture was fixed and the module passed 7/7); `2026-11-27_114445_focused_4df7` NOT RUN (the whole gate-contract module holds two declared heavyweight nodes, so the plan was INCOMPLETE and ran nothing, as designed); `2026-11-27_114450_focused_629b` PASS (the omitted guarded control plus v3-supervisor: v3-planning 83, v3-supervisor 75, ordinary guards 13, requested scope and cleanup PASS, 286 s); `2026-11-27_115000_focused_8cb2` FAIL, kept in the record (169 routine gate-contract functions and the launcher module: 319 passed, 16 failed -- the hardened acceptance stand-in refused the evidence folder the gate expects the runner to create, and a changed run was still held to the reviewed-inventory check; both fixed: the stand-in creates its evidence folder exclusively under a non-linked parent, and the inventory check is required only in full runs); `2026-11-27_115909_focused_67c3` PASS on the final tree (the 16 failed functions: 29 passed, requested scope 16/16, cleanup PASS). Direct developer checks: `test_routine_guard.py` 5 passed; edited contract cases 14 passed; launcher module 7 passed. Aggregate verification wall time about 1,210 s (marginally over the 20-minute budget). NOT RUN by design: full, qualification, journeys, real engines, installs, downloads, the whole suite, any R1-R3 campaign replay, a mutation control of the guard (budget). Evidence limits: the passing modules of `f2c6` and the 319 passes of `8cb2` ran on trees that differ from the final one only in the two test-fixture fixes and the one-line inventory requiredness change; only `67c3` (and `629b` for the guarded control, before those two fixes) are on or next to the final candidate.

### 1B — Lean inventory, evidence and release requalification

- **Prerequisites:** 1A pushed. If the diff exceeds a reviewable size, split at a natural seam (1B-1 inventory/skip policy; 1B-2 evidence/requalification) as an intentional stop.
- **Touchpoints:** `coverage.json` (→ lean form), `helpers/inventory.py`, `helpers/coverage_model.py`, `helpers/pytest_reports.py` (skip policy), `helpers/evidence_ledger.py`, `helpers/runstore.py`, `verification.json` (`coverage`, `inventory`, `skip_policy`, `required_self_tests`), feature-map docs (ID checks), tests `test_verification_coverage.py`, `test_verify_evidence.py`, `test_surface_discovery.py`, `test_macos_p1b_gate.py`, `test_macos_p1b_closeout_gate.py`, `test_macos_p5_*`.
- **Work:** migrate 284 features' mappings to stable selectors (module, `::name` without parameters, markers) with an automated migration report proving every former node ID is still covered by a selector (no obligation lost); delete `source_review` stamps and `restamp`; derive volatile metadata into run outputs; reason-category skip policy (map the 27+12 rules); remove the stale-inventory trip from routine runs (release keeps it mandatory); release preflight; immutable stage records and the requalification reconciliation of §5; legacy evidence read as legacy.
- **Verify:** positive/negative fixtures listed in §5 (test removal/param change, unexpected skip/xfail, missing required scenario, empty/fabricated result, changed dependency/guard/fixture/lock/OS, tamper, interrupted run, metadata-only carry-forward, small-fix targeted rerun, shared-change broad invalidation, failed-run stage integrity); simulated full + requalification without native execution; measured focused/changed times vs baseline. No false current PASS on legacy evidence.
- **Exit criteria:** no hand-maintained hashes or parametrized node IDs in tracked metadata; route-migration report shows zero lost obligations; `coverage.json` size and tracked line count reported before/after.
- **Report:** route migration coverage, intentional contract changes, actual timings and any missing evidence.

### 2 — Artifact lifecycle and classified historical cleanup

- **Prerequisites:** 1B pushed; D-2, D-3, D-4 answered (or the checkpoint proceeds with those items reported, untouched).
- **Touchpoints:** new cleanup/retention module (extend `helpers/scratch.py` / `--audit-scratch` rather than a parallel tool), `verification.json` retention settings, tracked historical folders (`files/plans/`, `files/release-history/`, `files/dev-work/phase9-remote-review/`, obsolete `files/dev-tools/*` experiments), `.gitignore`, Decisions/Briefing for retention policy, `dist/SHA256SUMS.txt` (report only).
- **Work:** dry-run classified inventory (tracked + ignored + external `C:\t\`) with size, references, owner, class (runtime / user / protected evidence / disposable / unknown / unreadable); move still-cited facts (e.g. D17) before deleting tracked plans; apply only safe classified removals; implement bounded retention in the gate runner (own-run scratch removal, retention by count/age/budget, protection of latest applicable evidence and active runs, refusal on links/reparse points/unreadable dirs). Old regression tests are retired only when obsolete or duplicated, with rationale and retained coverage. **DOC-1 (approved):** archive classified historical Decisions and Changelog entries into per-era tracked documents (`files/documentation-history/decisions/`, `files/documentation-history/changelog/`), five permanent documents unchanged in number, indexes and links kept. **Staging hazard to resolve (Phase 0B review):** `files/run-temp/` is untracked and unignored by an earlier owner decision, so a careless `git add` stages review bundles and ledgers; Phase 2 decides its treatment with the owner.
- **Verify:** sandbox fixtures: symlink/junction escapes, active-run and other-agent claims, protected `dist/`/`Archives`/runtime/`test-files`/active worktree, unknown/untracked data, evidence references, concurrent cleanup, failure cleanup, disk budget; measured reclaimed bytes and tracked deletions; no blanket delete.
- **Exit criteria:** keep/remove/unknown summary with sizes; retention thresholds documented in GATE.md; nothing protected or unknown removed.
- **Phase 2 record (2026-11-27, agent-verified, not independently reviewed; proportionate scope by owner directive).** Dry-run inventory first, then only clearly obsolete tracked material.
  - *DOC-1 done:* Decisions entries dated before 2026-11-13 and Changelog sections from `[0.7.3]` down moved byte for byte, in original order, to `files/documentation-history/decisions/` (`Decisions-v0.6.7-to-v0.7.3.md`, with the eight late-appended entries at its end; `Decisions-v0.5.0-to-v0.6.6.md`) and `files/documentation-history/changelog/` (`Changelog-v0.6.7-to-v0.7.3.md`, `Changelog-v0.1.0-to-v0.6.6.md`); reassembly reproduces the `dabb02d` blobs exactly. `Decisions.md` 1.17 MB to about 0.47 MB, `Changelog.md` 358 KB to about 50 KB; five permanent documents; indexes and links updated (doc-links PASS). `test_speech_g1` and `test_epub_retirement` read the whole Decisions record (mutation control: both fail without the archive). The gate classifies `files/documentation-history/` as documentation (`DIGEST_CLASSES`, `changed.no_selection`, `changed.static`, the retired-path history exemption).
  - *Removed (tracked, kept in Git history):* `files/dev-tools/macos_p2_kokoro_assets.py`, `macos_p4b_omnivoice_install_qa.py`, `macos_p4b_omnivoice_setup.py`, `omnivoice_p2_smoke.py` (nothing imports them) with their entrypoint rows; eight completed plans byte-identical to owner-held copies (`ACT-PLAN_01-PROMPT.txt`, `ACT-v0.6.7-Plan-01-Qwen3-TTS-Evaluation-and-Conditional-Integration.md`, `ACT-v0.6.7-Plan-01-CP6-Qwen3-Integration-Addendum.md`, `ACT-v0.6.7-Plan-01B-Text-Pipeline-and-Script-Layout.md`, `ACT-v0.7.0-Final-Release-QA-Remediation-Implementation-Plan.md`, `ACT-v0.7.0-P05B-Stage4C-Isolation.md`, `ACT-v0.7.1-Edge-Multi-File-Workers-Plan.md`, `ACT-v0.7.2-Windows-Hardening-Feature-Map-and-Verification-Gate-Implementation-Plan.md`). Local: six empty `files/dev-work/pytest-numba-*` folders (killed test sessions' leftovers; 0 bytes).
  - *Retained with a reason:* the other 13 entrypoints classified obsolete (imported by the maintained `macos_p4b_omnivoice_qualify.py` or `clone_transcript_bundle.py`, or by tests that run production code); the P05B Stage 4B-2/4B-3A/4B-3B plans (contracts linked from `scripts/shared/README.md`, `scripts/tts/README.md`); the v0.7.2 Phase 7A plan (the m4b-scaling qualification record, cited by `coverage.json` issue 11 and the Converter map); the v0.8.0 and v0.8.1 plans (D17 and later citations), the spike verdict, `files/dev-work/phase9-remote-review/` (v0.7.2 review record), `files/codex-summary-for-remote-access/`, all of `files/release-history/` (five have no local copy: D-4).
  - *Retention:* written rules applied by hand (GATE.md "Retention and cleanup"); the bounded retention module in the gate runner proposed under "Work" above is not built (owner directive: no cleanup service, no retention framework, no automatic deletion of history). Stable selectors and the lean inventory: nothing touched needed them, so no `coverage.json` change.
  - *Owner-dependent, untouched:* D-2 `C:\t\` about 24.5 GB (`q82bt` 10 GB, `f1` 6.2 GB, `d4` 4.4 GB, `a82` 3.8 GB with uncommitted changes, small folders); D-3 at least 486 unreadable directories in the primary checkout; D-4 the primary checkout's uncommitted archiving and `.gitignore` edit; `files/run-temp/` stays untracked and unignored (recommendation: one `.gitignore` line); `%TEMP%\act-gate` two abandoned folders of about 0 MiB.
  - *Space:* tracked tree about 0.56 MB smaller (557,602 bytes) (the eight plans and four programs; the archive moves bytes, it does not remove them). Physical disk reclaimed: none of significance (six empty folders); Git history size unchanged.
  - *Verification:* quick PASS and a named focused run PASS (Handoff, Verification and Evidence); `changed` was INCOMPLETE by design and replaced by named tests.
- **Phase 3A starting requirements (prepared in Phase 2; nothing installed or downloaded).**
  - *Baseline:* python-build-standalone CPython 3.12.15, tag 20261009, hash-pinned in `scripts/shared/bootstrap_host.ps1` (`$PyVersion`, `$BuildTag`) and `bootstrap_host_macos.sh`, at `files/runtime-data/python` (154 MB). Base locks `scripts/requirements-lock-windows-py312.txt` (170 packages, SHA-256) and `requirements-lock-macos-arm64-py312.txt` (169) from `scripts/requirements.txt` via `files/dev-tools/lock_base_requirements.py`; Qwen3 `scripts/qwen3-requirements.txt` (hashed pins, torch 2.10.0+cu128) and `scripts/qwen3-artifacts.json`; OmniVoice `scripts/tts/omnivoice_manifest.json` (packages and models mixed). `C:\ACT-Dev\.venv` holds 172 distributions from the verified store.
  - *Touchpoints to read:* `Setup_and_Run-audiobook-creation-tool.bat` (PATH-Python fallback) and `.command`, `scripts/shared/bootstrap_host.ps1`, `bootstrap_host_macos.sh`, `bootstrap.py` (`REQUIRED_IMPORTS`, the unhashed Windows route), `base_packages.py`, `venv_layout.py`, `venv_integrity.py`, `long_paths.py`, `espeak_data.py`, `spacy_store.py`, `nltk_store.py`, `release.py`, `scripts/tts/qwen3_setup.py`, `qwen3_packages.py`, `qwen3_package_manifest.py`, `omnivoice_setup.py`.
  - *uv:* not present on HOME-PC (not on PATH; no `~\.local\bin\uv.exe`, `%LOCALAPPDATA%\uv`, `%APPDATA%\uv`, `~\.cargo\bin\uv.exe`; not in `C:\ACT-Dev\.venv`).
  - *Disposable prototype location:* `C:\ACT-Dev\files\dev-work\uv-3a\` (ignored by `files/dev-work/*`, inside the D-1 checkout, short root) with its own `bin/`, uv cache, managed-Python install dir, temp and prototype projects; never `files/run-temp/` (unignored) and never the production checkout (mtime/hash check before and after).
  - *Needs separate owner authorization:* downloading the pinned uv release archive; `uv python install` of a managed CPython 3.12; parity-lock resolution and wheel downloads (base from PyPI, about 0.5 GB; Qwen3 cu128 and OmniVoice cu128 torch stacks from the PyTorch index, several GB each); the SAC/MOTW run of uv, the managed Python and venv launchers from a MOTW-tagged ZIP; a real Tk window start; any install into an environment. Free space on C: was 35 GB at Phase 2; the D-2 decision (about 24.5 GB) is the main headroom.
  - *Reusable verified caches:* only the base store `files/runtime-data/python-packages` (505 MB, SHA-256-verified against the Windows lock; also present in the production checkout). Experiment 5 must prove whether uv can use it through a supported mechanism (for example `--find-links` with `--no-index` and hashes). No Qwen3 or OmniVoice wheel cache is retained (production `files/runtime-data/omnivoice/cache/wheels` is empty), so their parity locks need fresh downloads; models (11 GB) are not uv's concern.

### 3 — uv feasibility and target packaging contracts (3A Windows on HOME-PC; 3B macOS on HOME-MacOS)

- **Prerequisites:** 2 pushed; D-1 location available; owner authorization for the prototype downloads (uv archive, managed CPython, wheel sets into a disposable cache); HOME-MacOS session for 3B. 3A may complete and stop before 3B; Phase 4 does not start until 3B reports (or the owner accepts a documented macOS deferral).
- **Touchpoints (read; prototypes only in disposable contained folders):** launchers, `bootstrap_host.ps1`/`_macos.sh`, `bootstrap.py`, `base_packages.py`, both base locks, `lock_base_requirements.py`, `qwen3_*` package modules, `omnivoice_setup.py`/manifest, `venv_layout.py`, `venv_integrity.py`, `long_paths.py`, `espeak_data.py`, `spacy_store.py`, `nltk_store.py`, `release.py`.
- **Experiments (each records commands, versions, results, limits):**
  1. Pin uv: choose exact version, archive digest and source; prove extraction safety; record CLI help for every flag the wrapper uses.
  2. Managed Python (A2): install exact 3.12 patch/build repo-locally and record its exact install path (uv uses a versioned subfolder, not today's `files/runtime-data/python`); prove no registry keys (before/after `HKCU\Software\Python`), no bin links, no user config/data/cache dirs written; real Tk window start; ssl/venv probes; offline reinstall from cache.
  3. Parity locks: translate base (Windows/macOS), Qwen3, OmniVoice, and candidate Kokoro/Chatterbox projects from today's pins; diff resolved versions/hashes against current locks; prove explicit PyTorch indexes (CPU, cu128 at both existing torch versions, macOS PyPI) and markers; SAC-held pins unchanged; sdists (antlr4, docopt; Qwen3 sox derivative wheel) handled without uncontrolled builds.
  4. Isolation: nested projects with the root project present do not discover the parent; `UV_PROJECT_ENVIRONMENT` targets only the named env; `--locked`/`--frozen`/`--offline`/`--no-dev` behaviour; dev profile preserved.
  5. Cache: link modes (A4) with corruption injection and recovery; physical disk usage; partial/corrupt/offline cache states → BLOCKED; whether legacy verified wheels (`python-packages`, Qwen3/OmniVoice wheel caches) can seed uv's cache through a supported mechanism — if not, quantify the one-time re-download for migrated installs (expected multi-GB; it needs consent wording).
  6. A1 (Revision 3, a genuine comparison of independent engine environment placement only; the main `.venv/` is fixed): uv's behaviour on interpreter mismatch, foreign directories in the env, and `--exact`; prototype both (1) nested `.venv/engines/` environments with the journaled aside-and-restore protocol and (2) independent sibling engine environments; measure path depth, repair complexity, rollback requirements, physical disk usage and reliability under injected interruption for each.
  7. Path depth: deepest file/native per env including the uv cache and temp, Chatterbox env (~173 estimate), with long paths off/on; update the limit constants plan.
  8. Relocation: copy a prototype install to a new path; detect stale absolute paths; recreate from cache offline.
  9. Smart App Control / Mark of the Web (Windows): from an extracted, MOTW-tagged ZIP with SAC enabled on HOME-PC, run `uv.exe`, the uv-managed `python.exe`/`pythonw.exe`, uv-created venv launchers and console-script trampolines (e.g. `pytest.exe`); SAC already forced the srsly/scikit-learn holds and blocked a dev `pythonw` in v0.8.0. Define the fallback (e.g. invoke `python -m <module>` instead of trampolines) before Phase 4.
  10. macOS (3B): items 1-8 on HOME-MacOS, plus Aqua Tk 9.0.4 equivalence, MPS torch, quarantine on the downloaded uv/Python, `.command` permissions.
- **Verify:** focused prototype tests, lock reproducibility/source validation, no wrong env/global writes, small cached sync and native Tk proof per machine, containment/rollback simulation; production install untouched (mtime/hash check).
- **Exit criteria:** A2 and A4 decided with evidence (A4's disk cost put to the owner as D-8); A1's measured comparison and recommendation presented for owner approval (the one-`.venv` decision stands until the owner approves a change); the SAC/MOTW fallback defined; superseding Decisions entry for the 2026-10-31 "uv not chosen" ADR; exact uv/Python/index/flag choices recorded; a go/no-go per environment. If fundamental feasibility fails, report the blocker and the minimal alternative for review instead of reverting to bespoke pip.
- **Phase 3A record (2026-11-27, Windows, HOME-PC, agent-verified, not independently reviewed).** Report: `files/plans/ACT-v0.8.2-Phase3A-Windows-uv-Feasibility.md`; example project definitions and the Python download pin: `files/plans/phase3a-uv-examples/`; raw artifacts stay in the ignored `files/dev-work/uv-3a/`. Smart App Control enforcing, long paths on (not changed).
  - *Results:* A (uv pin, managed Python) PASS; B (parity) PASS; C (A1 isolation) PASS with a decisive finding; D (cache, offline repair) PASS with findings; E (SAC/MOTW, relocation) PASS, long paths off computed only. Go: base, Kokoro, Chatterbox, Qwen3; OmniVoice go on lock parity, installation proof owed.
  - *Pins found:* uv 0.13.10 (`uv-x86_64-pc-windows-msvc.zip`, SHA-256 `297b3881…8683`, Authenticode-valid). A2 outcome A: `uv python install 3.12.15` with an ACT-owned `--python-downloads-json-url` entry naming today's PBS 20261009 `install_only` archive (SHA-256 `194c8f0d…b93b`) installs an interpreter byte-identical to today's (uv's own catalog would pick 20261021 `install_only_stripped`); no registry, PATH, bin or user-directory writes; Tk window, ssl, venv proved; offline restore from the archive cache (`--offline`) or a `file://` mirror.
  - *Parity:* one base `uv.lock` for Windows and macOS matches all 170/169 locked artifacts by version and SHA-256 (pytest to a `dev` group); Qwen3 89/89 (cu128 explicit index; `sox` = ACT's commit-pinned wheel); OmniVoice 88/88 and 86/86; Kokoro 99/99 plus the spaCy model; Chatterbox 113/113. Base and Qwen3 installed and import-proved (Qwen3 sees CUDA 12.8); OmniVoice installation NOT RUN.
  - *A1 evidence:* uv removes the whole `.venv` when it recreates the base (missing interpreter, relocation, Python change), which deletes nested `.venv/engines/*`; sibling `.venv-engines/<engine>` survive; depth and disk are identical; an aside-rename of nested engines succeeds even while a worker runs. Recommendation for the owner: siblings.
  - *A4/D-8 evidence:* hardlinks share in-place damage with the cache and make offline repair impossible for it; copy repairs offline. Recommendation for the owner: copy, the base cache kept (about 2 GiB), GPU engines installed with `--no-cache`.
  - *Phase 4 requirements found:* uv does not detect modified files, missing files or a dist-info without RECORD (an interrupted sync left two such packages while `uv sync --check` reported no changes), so receipts follow a csv RECORD check (which must count a missing RECORD as damage) and real imports; `UV_PYTHON_CACHE_DIR` is per-operation scratch (a refused archive stays there and blocks reinstalls); every uv call passes `--project` (a subfolder without a project selects the parent); environment paths are validated; `--compile-bytecode`; the deepest path rises to 175 (uv cache, cu128 torch header) against today's 172 limit; the uv-owned `cpython-3.12-…` junction must be tolerated.
  - *Owed:* Phase 3B on HOME-MacOS (or an owner-approved deferral) — done, below; OmniVoice installation proof on Windows — moved to 5B by the owner; long paths off; a second Windows machine.
- **Phase 3B record (2026-11-27, macOS, HOME-MacOS, Apple M4 Pro, macOS 27.0.1, agent-verified, not independently reviewed).** Report: `files/plans/ACT-v0.8.2-Phase3B-macOS-uv-Feasibility.md`; the macOS Python download pin is `files/plans/phase3a-uv-examples/python-downloads-macos.json` (the three Phase 3A project definitions were used unchanged); raw artifacts stay in the ignored `files/dev-work/uv-3b/`.
  - *Results:* uv pin and quarantine PASS; managed CPython PASS with one documented difference; parity and installation PASS; APFS clone PASS (recommended and approved); A1, relocation and launcher PASS; native simplified gate PASS with one native gate defect (D1). Go: base, Kokoro, OmniVoice on macOS. **Phase 4: GO.**
  - *Pins found:* uv 0.13.10 `uv-aarch64-apple-darwin.tar.gz` (SHA-256 `e419bf07…958d`; Developer ID signed and notarized; a quarantined copy runs). The ACT-owned pin installs the `bootstrap_host_macos.sh` archive (SHA-256 `83dcb047…75b8`); uv patches `libpython3.12.dylib`'s install name and `_sysconfigdata` at install, every other file is byte-identical to today's interpreter; Aqua Tk 9.0.4 window, ssl, venv, offline restore from a `file://` mirror (0.38 s); no user, PATH or system writes (14/14 locations unchanged).
  - *Parity and installation:* base 169/169, OmniVoice 86/86, Kokoro 97/97 + the spaCy model, by version and SHA-256; base (cold 9.8 s), OmniVoice (`--no-cache`, 9.7 s) and Kokoro (warm, 3.6 s) installed with imports 20/20, 8/8, 10/10 and MPS available in each. No model loads, no synthesis.
  - *Clone evidence:* warm clone 0.56 s / 18 MiB physical against copy 8.78 s / 1,220 MiB; in-place damage isolated from the cache in clone and copy (hardlink control shared it); offline repair 0.10 s; an interrupted clone reinstall left two packages without RECORD that `uv sync --check` and an ordinary sync missed and the RECORD check caught.
  - *Phase 4 requirements found (in addition to 3A's):* always pass `--python 3.12.15` (an explicit interpreter path or `==3.12.*` records uv's minor-version link, and an environment so created is later accepted without recreation); interpreter identity = archive SHA-256 + `BUILD` + `sys.version`, never a tree hash; refresh the absolute minor-version symlink and the patched sysconfig with an offline `python install --reinstall` after relocation; delete the per-operation Python cache scratch; never transfer an interpreter through a quarantining path (a quarantined copy hangs under Gatekeeper); quote paths (spaces).
  - *Gate:* marker inheritance, stall/timeout supervision, canonical routing on case-insensitive APFS and stage/JUnit reporting pass natively. D1: on Darwin an exiting process group answers EPERM, so `winproc.run_supervised` reports a false survivor or `_stop_tree` raises; smallest correction recorded in the report §7, owed before Phase 4 relies on macOS gate cleanup. D2: an exit-code test assumes the Windows-only `m4b-scaling` scenario (test portability).

### 4 — Base bootstrap and locked application provisioning

- **Prerequisites:** 3A+3B decisions (recorded, Revision 7); D-6 decided (still open); the gate's D1 correction (Phase 3B report §7) before macOS gate cleanup results are relied on. The carried requirements are the Phase 3B report §11.
- **Touchpoints:** `Setup_and_Run-*.bat`/`.command`, `bootstrap_host.ps1`/`_macos.sh` (uv + Python acquisition), `bootstrap.py` (venv-check fast path, `REQUIRED_IMPORTS`, launch-only, repair), new `uv_runner.py` wrapper, new root `pyproject.toml` + `uv.lock`, `venv_integrity.py`/receipts, `base_packages.py` (route switch); every resolver of the app's base interpreter (`optional_setup_protocol.APP_PYTHON_PARTS`, `qwen3_runtime.app_base_python`, `omnivoice_runtime`, `venv_integrity`, `cleanup_state`) behind one resolver; `guarded_groups.json` process-site pins (numpy path); `verify.py` interpreter/dependency preflight (pytest pin source) and the gate-contract fixtures that copy `scripts/requirements*.txt`; tests: bootstrap host, requirements-state/health, path/repair, wizard and release-contract tests.
- **Work:** zero-CLI base setup and repair through the wrapper: host acquisition/verification of uv and the managed Python, base parity project (incl. Kokoro/Chatterbox until 5C/5D; pytest → dev group), receipts (lock identity + interpreter identity + profile per transitional rule 3 + health proof), offline-first sync/reinstall, consent/logs, FFmpeg and non-Python assets unchanged, exit codes, interruption recovery, legacy base detection with set-aside/restore, the owner-approved A1 layout's base-rebuild protocol. Engine installers keep their legacy route (transitional rule 1) and get a valid interpreter on existing and fresh installs (rule 2). Distribution (transitional rule 8): `release.py`'s minimum allowlist and `test_release_packaging.py` package the root `pyproject.toml` and `uv.lock` in this same checkpoint.
- **Verify:** focused adapted tests; controlled disposable cold/cached/missing/corrupt/no-network/cancel/profile runs as authorized, including a fresh source-ZIP copy that then installs a not-yet-migrated engine through its legacy route; no global writes (registry, user dirs); warm fast path timing; no dev stripping; `verify.py --mode quick` + focused run on the new env (rule 5).
- **Exit criteria:** base env provisioned only by uv; legacy engines still install (fresh and existing) and run; rebuilding or migrating the base leaves the engine environments intact (hash/mtime check of a disposable engine environment in the approved A1 layout); an archive built from the checkpoint contains the base project and lockfile; seams listed with deletion criteria. Do not claim source/release readiness.
- **Record (Revision 8, 2026-11-27, HOME-PC; agent-verified, not independently reviewed).** D-6 approved by the owner and implemented
  (`scripts/shared/bootstrap_host_fallback.cmd`). New: `scripts/shared/uv_runner.py` (the one uv wrapper), `scripts/shared/app_python.py`
  (the one base-interpreter resolver, transitional rule 2), `scripts/shared/python-downloads.json` (ACT's download metadata), root
  `pyproject.toml` + `uv.lock` (parity: 171 lock entries, the project itself included, every artifact with its SHA-256; pytest only in the `dev` group, the gate's single pin),
  `files/tests/test_uv_provisioning.py`. Changed: both stage 0 scripts and launchers (pinned uv + managed CPython 3.12.15 in
  `files/runtime-data/uv`, proved at its final place, relative ASCII path, minor-link refresh after a move), `bootstrap.py` (uv-only base
  install and repair, offline-first repair cache `files/runtime-data/uvc`, consent on the main thread, receipts after a direct RECORD check
  and real imports, in-place targeted repair, legacy rebuild through the set-aside transaction), `venv_integrity.py` (RECORD parsing; a
  missing RECORD is damage), the five resolver consumers, `release.py` (ships `pyproject.toml` and `uv.lock`), the gate (pytest pin source,
  D1-D3). **Exit criteria on Windows: met** (base env only by uv; legacy engine route proved on the fresh and the legacy layout; migration
  and rebuild leave a disposable engine and the legacy interpreter byte- and mtime-identical; the test archive carries the base project and
  lock; seams with removal criteria in `Handoff.md`). Real-run defects found and fixed:
  stage 0 garbled a Unicode folder name (pre-existing), uv's real offline-miss wording, `--refresh-package` reused a damaged unpacked archive
  (now `uv cache clean <package>` after consent), the test guard's stdlib-bytecode exception missed the managed interpreter. Evidence:
  `Handoff.md` "Verification and Evidence", Phase 4.
- **Record, macOS (Revision 9, 2026-11-27, HOME-MacOS, Apple Silicon; agent-run, one owner-supervised app launch, not independent).**
  Candidate `7a45222` plus this checkpoint's corrections. The temporary procedure (`ACT-v0.8.2-Phase4-macOS-Verification.md`, now retired)
  ran in disposable copies under `files/dev-work/p4m/` (folders `Livres été`, `Moved été`, a legacy-shaped copy, a new dev clone, a
  distribution extract): cold consented stage 0 (pinned uv and CPython 3.12.15 downloaded and verified, 6.0 s; Tk 9.0.4 aqua, OpenSSL 3.5.9,
  no quarantine), cold user-profile setup 44.4 s, warm stage 0 0.3-0.4 s, the real launcher's window (owner-supervised), APFS clone,
  offline targeted repair, damaged-cache recovery with consent, offline relocation, interrupted-repair recovery, legacy v0.8.1 migration with
  a rolled-back failure, the legacy engine and interpreter byte- and mtime-identical, the legacy OmniVoice interpreter resolution before and
  after migration, no global writes, a complete distribution archive that installs offline, and the gate from a new uv dev environment.
  **Exit criteria on macOS: met.** Native defects found and fixed: the `.command` sent a moved copy (its `.venv/bin/python` is uv's absolute
  link, left dangling) through first-time setup instead of the repair; the test guard did not excuse the macOS managed interpreter's own
  first-import stdlib bytecode (a new uv dev environment failed every gate run that starts its base interpreter); a repair asked the same
  download question twice; plus the Windows-reported minor findings (rebuild wording, headless Tk summary, `--` passthrough, the import retry).
  Census: `ACT.GATE.ROUTINE-EFFECTS` given its native macOS standing, `ACT.GATE.SCRATCH` corrected to native (D3). Owed: a small Windows
  regression on HOME-PC (Handoff). Phase 4 is complete; Phase 5A is next.

### 5A — Engine registry and shared provisioning/worker foundations; migrate Qwen3

- **Touchpoints:** new `scripts/tts/engines/registry.py` and per-engine definitions; consumers `engine_policy.py`, `voice_registry.py`, `optional_setup_protocol.py`, `bootstrap.WINDOWS_OPTIONAL_CHOICES`, `local_engine_host.py`, `venv_layout.py`, `release.py`; Qwen3: `qwen3_setup.py`, `qwen3_packages.py`, `qwen3_wheels.py`, `qwen3_package_manifest.py`, `qwen3-requirements.txt`, `qwen3-artifacts.json`, `qwen3_models.json` (kept), `qwen3_runtime.py`, `qwen3_process.py`.
- **Work:** registry as the single source, existing tables derived from it (no duplicated constants); shared engine-env provisioning via the wrapper; Qwen3 uv project (Windows-only, cu128 torch 2.10.0 parity) replacing its pip route; separate package manifest from model integrity; preserve the two Qwen3 choices sharing one env, Windows-only gating, CPU fallback, legacy sibling set-aside; package the Qwen3 dependency project and lockfile (transitional rule 8).
- **Verify:** registry/selection, lock/platform/health, optional/deferred install and repair, process/cancel/skip, model hashes/offline, representative synthesis and existing Qwen3 tests (real engine only when separately authorized); prove no cross-env contamination; a disposable "add/remove engine" registry test. Record engine-specific differences and remaining legacy paths.
- **Record (Revision 10, 2026-11-27, HOME-PC, `C:\ACT-Dev`; agent-verified, not independently reviewed).**
  - *Owed Phase 4 Windows regression (unmodified candidate 930ade9):* quick `2026-11-27_212433_quick_7029` PASS; focused (the 14 named
    modules) `…_212451_focused_e345` PASS (744 passed, 55 policy skips, 14/14); `regression --component setup` `…_212608_regression_183c`
    FAIL, kept as evidence: ordinary 2,918 passed / 217 skipped and v3-supervisor 75 passed, but v3-planning 33 failed (a pre-existing
    harness defect: the controlled read-only context refused uv's `pyvenv.cfg` shape since Phase 4; fixed in 5A) and the tree and
    coverage-inventory checks failed because this phase's first edits landed during the run. No application defect.
  - *D-6 cold fallback (disposable fresh start, `curl.exe`/`certutil`/`tar.exe`, explicit consent, no Python or PowerShell):* the first run
    downloaded and verified uv, then got a 404 for the CPython archive: `call :fetch ... "%PY_URL%"` re-expanded the URL's `%2B`. Fixed
    (the URL is passed by variable name and expanded with `!%~1!`; two regression tests, one proving cmd's real behaviour); the one bounded
    re-test PASSED (both downloads verified, the interpreter proved at its final place).
  - *Built:* `scripts/tts/engines/registry.py` (five `EngineDefinition`s; seven consumers derive their tables, values unchanged);
    `scripts/shared/engine_env.py` (through `uv_runner` only); the Qwen3 project `scripts/tts/engines/qwen3/` (89/89 parity, lock 90
    entries); `qwen3_setup` installs only through uv (`uv venv` + `uv sync --locked --no-dev --no-cache --compile-bytecode --link-mode
    copy`), records last, retires the nested engine to `files/runtime-data/qwen3/set-aside/`; `qwen3_runtime` selects the engine in use
    (new once installed to the end, else the earlier one); Check and repair adds a read-only RECORD check; the packager ships the engine
    project; uv operations record their owner and a killed one's scratch is cleared by the next Qwen3 install (found by the native
    interruption run: 422 MB of partial downloads were left behind).
  - *Native proof (disposable root `files/run-temp/n5`: a copy of `scripts/`, the managed CPython and uv, a stand-in `.venv`, and a legacy
    nested engine made as v0.8.1 made one, without its 89 packages):* two production installs killed mid-download (20-21 s in; fresh and
    re-sync paths): the legacy engine byte-identical and still in use, status ok, the new folder recorded `created`, no receipt, repair
    offered. Then the one authorized full install, through Check and repair: 351.5 s (download 4 m 32 s, install 18.5 s, 13,813 files
    compiled 6.7 s, RECORD check about 19 s, probe about 27 s); the engine in use, identity, receipt and RECORD clean; 89/89 installed
    distributions equal to the reviewed manifest by version and wheel tag; imports, CUDA 12.8 on the RTX 5070 and a CUDA kernel from the
    engine's own interpreter, no app `.venv` on its path; the nested engine moved whole (digest identical) beside its note; the app's
    `.venv` unchanged; no package cache, the killed operation's scratch cleared; 5.46 GB on disk. Read-only damage detection: a deleted
    `pydub/playback.py` found (rebuild, 3.1 GB stated), clean after restore. The Qwen3 library proof
    (`test_qwen3_calm_harness.py::test_the_real_library_merges_…`) PASSED against this engine and the owner's hash-verified Base
    `generation_config.json` (read only; copied into the disposable root). No model download, no model load, no synthesis.
  - *Verification:* the new modules and every adapted one pass directly; a direct sweep of the suite (9,815 tests) found the
    adaptations still owed (fixed) and two pre-existing direct-run failures; a targeted re-sweep after the last changes (103 modules,
    5,402 tests): only those two. Gate, about 12.5 minutes: quick `2026-11-27_235253_quick_4c1e` PASS; changed plan INCOMPLETE by
    design (suite-wide `conftest.py`, sources over budget, five unrouted paths); focused `2026-11-27_235425_focused_6188` PASS (26 key
    modules and the v3-planning and v3-supervisor guarded groups: 1,783 + 294 + 75 passed, 92 policy-named skips).
  - *Exit criteria on Windows: met.* Legacy paths kept on purpose (seams with removal criteria in `Handoff.md`): the sealed-package
    seam's pip route into the nested place (Phase 6); support for an earlier nested or `.venv-qwen3` engine; the nested carry protocol
    (OmniVoice until 5B); `qwen3-requirements.txt`/`qwen3-artifacts.json` as parity references. The native macOS regression of the
    shared changes ran in the combined acceptance (Revision 12, record under 5B). Owed: an authorized real Qwen3 synthesis smoke on
    the new environment; independent review.

### 5B — Migrate OmniVoice

- **Touchpoints:** `omnivoice_setup.py`, `omnivoice_manifest.json` (split package/model), `omnivoice_runtime.py` (depth rule), `omnivoice_worker.py`, `omnivoice_synth.py`.
- **Work/verify:** independent locked project on Windows NVIDIA (torch 2.8.0+cu128 parity) and macOS (PyPI torch 2.8.0) profiles; clone prompts, offline guard, fixed model/voice references and the 24-rendering silent-chunk retry unchanged; focused setup/runtime/worker/synthesis/seed/cancel/repair/licence tests incl. letterless pause and cancellation; dependency conflict checks and model integrity; authorized real synthesis parity as needed; macOS deferred accurately if unavailable. No model update. Package its dependency project and lockfile (transitional rule 8).
- **Record (Revision 11, 2026-11-28, HOME-PC, `C:\ACT-Dev`; agent-verified, not independently reviewed).**
  - *Built:* `scripts/tts/engines/omnivoice/` (`pyproject.toml` + `uv.lock`, 91 entries: a virtual `no-build` project for `win32/AMD64`
    and `darwin/arm64`, every v0.8.1 version a constraint, torch/torchaudio 2.8.0+cu128 only from the explicit CUDA 12.8 index by a
    `win32` source marker, the plain PyPI 2.8.0 on a Mac); `omnivoice_manifest.json` version 2 (model and licences only) and
    `omnivoice_packages.json` (the v0.8.1 sets, moved unchanged: the lock's parity reference, the download size, the pins an earlier
    engine is judged by). The registry places OmniVoice `engine` with its project; `omnivoice_setup` installs only through
    `engine_env`/`uv_runner` (`uv venv` + `uv sync --locked --no-dev --no-cache --compile-bytecode`, copy on Windows, clone on macOS),
    RECORD-checks every installed file, runs the worker's existing probe and writes the environment receipt and, last,
    `uv-engine-receipt.json` (v3); the pip route, its wheel fetcher and base-interpreter probe are removed. `omnivoice_runtime` selects
    the engine in use (the new one once installed to the end, else an earlier nested one; a damaged new engine stays in use and is
    offered for repair); `retire_nested` moves the nested engine whole to `set-aside/nested-omnivoice-*` once the new one is proved; a
    repair deletes only an environment this app built. The planner, acquirer, worker isolation (an earlier nested engine's own
    paths stay its own), synthesis repair note, packager comments, the test session's guarded paths and the planning bridge's read-only
    source list follow. Models, voices, prompts, generation, seeds, the 24-rendering retry, letterless pauses, Pause/Resume/Cancel/Retry,
    the offline guard, batching, logging and process ownership are unchanged.
  - *Parity:* `test_omnivoice_uv_project.py` derives what the lock installs per platform (marker-evaluated graph, standard tag order;
    macOS 15 arm64) and holds it equal to the v0.8.1 sets by name, version, file and SHA-256: 88/88 Windows, 86/86 macOS; mutation
    control: one changed hash, one changed version, a dropped Windows-only package and a changed Mac torch file each fail it.
  - *Native proof (disposable root `files/run-temp/p5b/n`: a copy of `scripts/`, the managed CPython and uv, a stand-in app `.venv`, a
    stand-in nested engine and `.venv-omnivoice`; no model; removed afterwards):* the production `build_engine` under `InstallLock` with
    `qwen3_setup.run_command`, cancelled 62.8 s in (about 1.05 GB downloaded): receipt `created`, the earlier engine still the one in use,
    stand-ins byte-identical, uv scratch cleared, disk back to its start. Then to the end, re-syncing in place: 374 s (88 packages
    downloaded and prepared in 5 m 23 s, installed in 18.5 s, 13,171 files compiled in 6.2 s, RECORD check about 19 s); 8.33 GB, 42,452
    files, 88 distributions equal to the v0.8.1 set by version and wheel tag, no pip, torch DLLs copies (link count 1); peak extra disk
    16.49 GB (environment 8.33 + uv scratch 8.05; free never below 18.7 GB). Identity, listing and RECORD clean; in the engine's own
    interpreter the worker's version and isolation checks clean, imports in 36.9 s (first load), torch 2.8.0+cu128, CUDA 12.8 on the
    RTX 5070, a float16 kernel = 2048, the base the managed CPython, no model load. `record_proved` from that result, then the nested
    stand-in and the sibling moved whole (hashes equal), the app's `.venv` unchanged, the engine ready and in use. One changed
    `omnivoice/__init__.py` found by the RECORD check (the cheap readiness check does not see it, by design); the conversion's rejection
    recorded, repair mode, this app's own engine removed and `uv venv` made again, cancelled 47 s in (about 0.5 GB): `created`, repair
    offered again. Deepest file and native library 168 and 135 characters below the copy, equal to the released depth constants.
  - *Verification:* direct runs of the new and adapted modules (`test_omnivoice_layout.py` 87, `test_omnivoice_setup.py` 64,
    `test_omnivoice_uv_project.py` 12, `test_omnivoice_reference.py` and `test_uv_provisioning.py` 96 + 1 platform skip,
    `test_engine_env.py` 19) and a 15-module triage (1,030 passed, 82 skipped; one stale pin fixed); a closure smoke of the planning
    bridge's sources; coverage ids compared with the collected ids (none dead). Gate: quick `2026-11-28_055033_quick_5849` PASS (10 s);
    focused `2026-11-28_055057_focused_4b80` over 18 modules FAIL (263 s; kept as evidence): 1,222 passed, 83 skipped, 3 failed and
    49 errors, all in `test_release_packaging.py` (the packager refused the four new engine project files while still untracked) and
    `test_layout_canary.py` (the tts README named the parity test relative to the repository root); guarded v3-planning 85 passed;
    every other check PASS. With the files staged and the path corrected, focused `2026-11-28_055553_focused_28e7` over those two
    modules PASS (187 passed, 100 s); the final quick gate on the staged candidate (committed unchanged as 9cd16e8),
    `2026-11-28_060145_quick_7239`, PASS. Aggregate verification about 12 minutes (direct runs about 6, gate runs about 6.5).
  - *Distribution:* `release.py` in a disposable LF clone of 9cd16e8 (`core.autocrlf=false`, `core.eol=lf`,
    under `files/run-temp/p5b/ac`, removed afterwards): the Windows and macOS ZIPs, 215 entries and 12.3 MiB each, both carrying
    `scripts/tts/engines/{qwen3,omnivoice}/{pyproject.toml,uv.lock}`, `omnivoice_manifest.json` and `omnivoice_packages.json`
    byte-identical to the commit; no `.venv*`, cache, runtime data, tests, wheels or weights; no CRLF text member. SHA-256 Windows
    `ebfb054d…a3`, macOS `37759658…51`. Not published; VERSION 0.8.1.
  - *Combined native macOS acceptance of 5A and 5B (Revision 12, 2026-11-28, HOME-MacOS, M4 Pro, 24 GiB, macOS 27; candidate
    `6f08bee` plus the test corrections below; agent-run, one owner-supervised launch, not independently reviewed).* **A+C** (one
    focused request, 22 modules): `2026-11-28_093403_focused_9578` FAIL, kept (1,276 passed, 138 failed, 81 errors, 47 skipped; 267 s).
    By id against a clone of 930ade9: 179 failing ids are identical there; 31 more are 5B's renamed successors in the same category
    (tests that ask as Windows through the `_system` seam and then reach `winreg`, `msvcrt` or `_winapi`); one is environmental
    (`test_the_app_python_location_agrees_with_setup_and_the_integrity_check` fails in any checkout whose `.venv` is still the v0.8.1
    one); one passed alone (`test_a_supervised_step_cancelled_is_stopped_reaped_and_forgotten`); seven ids and the 19 unexpected skips
    were four 5A/5B test-portability defects, corrected: the Qwen3 sync test now asks Windows' command (Qwen3 installs only there; macOS correctly uses `clone`), the
    `packages_sha256` pin holds each platform's identity (the Mac's `3d98081ba232…` equals a real v0.8.1 Mac receipt), two reference
    tests judge the Windows-shaped sandbox as Windows (`sys.platform`), and `test_engine_env.py`'s skip reason was false since 5B
    (corrected; its 19 skips named by the darwin `qwen3-windows-only` rule, max 27). Quick `…_093143_quick_ac8f` and
    `…_094528_quick_4562` PASS; focused `…_094537_focused_3c81` PASS (29 passed, 19 policy-named skips, scope 6/6); the rule change
    moved `test_macos_p1b_gate.py`'s pin of it (8 to 27, and the new reason), focused `…_101529_focused_a31e` PASS (41 passed, 19
    policy-named skips) and the final quick `…_101543_quick_46f9` PASS. No production
    defect. **B, native** (disposable copy extracted from the D ZIP; stage 0 offline from the pinned archives in 2.4 s; base set up in
    about 37 s, offline from a clone of the 3B uv cache): a v0.8.1 nested engine (an APFS clone of the owner's, re-pointed at a clone of
    the legacy interpreter, with a SYNTHETIC version-2 receipt copied from the owner's real one and labelled so) READY and in use, and
    a `.venv-omnivoice` stand-in. The production `build_engine` under `InstallLock` with `qwen3_setup.run_command`: cancelled 1.3 s in
    (about 131 MB in uv's scratch): receipt `created`, scratch cleared, the earlier engine still in use, stand-ins hash-identical; then
    to the end, re-syncing in place: 12.3 s (`Prepared 86 packages in 4.35s`, `Installed 86 packages in 411ms`, `Bytecode compiled
    13136 files in 3.23s`, RECORD about 2.7 s), the earlier engine imported torch and omnivoice and ran an MPS kernel during the
    sync. 86/86 by name and version (torch's `WHEEL` tag differs from its file name exactly as in the v0.8.1 engine; its RECORD hashes
    equal that engine's except two path-bearing launchers), no pip, no hard link, 41,856 files, 1.21 GB logical, about 1.26 GiB
    physical, peak uv scratch 0.93 GB, deepest file 190 and native library 148 characters below the copy (the depth rule is
    Windows-only). Identity, listing and RECORD clean; no-load proof in the engine's own `-I` interpreter: version and isolation
    problems none, imports 15.1 s cold, torch/torchaudio 2.8.0, omnivoice 0.2.1, arm64, base the managed CPython, float32 kernels on
    MPS and on the CPU = 2048. The model (an APFS clone of the owner's) verified against the manifest through `acquire_model` with
    an opener that refuses any download (0 bytes). **The production `prove` with the real offline model load**: MPS float32, load
    1.88 s, worker 5.05 s, footprint 2,967 MiB, `network_attempts` 0, no socket seen; `record_proved`, then the nested engine and the
    sibling moved whole (content hashes equal), the app's `.venv` unchanged. **Synthesis smoke** (owner-authorized) through
    `omnivoice_synth.omnivoice_file_to_mp3`, OmniVoice Male 1, "The audiobook creation tool is working correctly.": the new engine's
    interpreter, MPS float32 by default, model 2.41 s, clone prompt built from the shipped reference in 2.09 s (its identity inputs
    equal the owner's v0.8.1 prompt's; its bytes differ), one chunk, 2.95 s of audio in 8.9 s, 18.5 s in all; the MP3 decodes (24
    kHz mono), RMS -16.9 dBFS, peak 0.877, 79% of 20 ms frames above -40 dBFS; no worker, job folder or held lock left; no socket.
    Not claimed: perceptual quality, word coverage or synthesis parity. **Damage and repair**: a changed `omnivoice/__init__.py`
    found by the RECORD check (the cheap check still says ready, by design); the rejection recorded through `reject_ready_engine`;
    the repair removed only this app's own engine and rebuilt it, 14.6 s, RECORD clean, proved again with the model load (load 2.34 s)
    and recorded ready; set-aside, model and base hash-identical. **D**: one owner-supervised launch of the copy with `open`: its own
    `.venv` ran `launcher.py` (process path and its own logs), started 11 s after `open` (first launch after setup: the one-time
    Kokoro proof); the owner saw exactly Edge, Kokoro and OmniVoice offered, OmniVoice ready, no Qwen3 or Chatterbox, and closed the
    window after a reminder (the process then exited by itself; it was never signalled). `release.py` in
    a disposable LF clone of `6f08bee`: the macOS ZIP (SHA-256 `172a98bf…a1`, 215 members, 12.3 MiB) carries the six engine and
    manifest files byte-identical to the commit, the base project, stage 0 and a `0755` launcher; no `.venv*`, cache, runtime data,
    tests, private file or weights; no CRLF text member (the Windows ZIP was also built by that route and removed with the clone).
    Downloads: OmniVoice packages about 0.62 GB (131 MB + 247 MB + 247 MB), FFmpeg about 54 MB, NLTK 4.3 MB; no model, no Qwen3
    package, no base package, no uv or Python. Every protected location (the owner's `.venv`, nested engine, runtime stores, legacy
    interpreter, default uv/pip/HF/torch folders) identical before and after (two stdlib bytecode files the agent's own helper wrote
    into the legacy interpreter were removed). Routine verification about 7 minutes. Owed on Windows (HOME-PC): a direct run of the
    five changed test modules (`test_qwen3_uv_project.py`, `test_omnivoice_setup.py`, `test_omnivoice_reference.py`,
    `test_engine_env.py`, `test_macos_p1b_gate.py`); no production code changed.
  - *Exit criteria on Windows and macOS: met.* Owed: a model load and real synthesis on the new environment on Windows (owner
    authorization); independent review. Legacy paths kept on purpose (Handoff seams): support for
    an earlier nested or sibling engine, `omnivoice_packages.json`, the `nested` placement, the carry protocol (Phase 6).

### 5C — Isolate Kokoro

- **Touchpoints:** `kokoro_synth.py`, `local_engine_host.py` (`isolation_enabled` becomes all-platform for Kokoro; supersede D17 in Decisions), `local_engine_worker.py`, `model_assets.py`, `spacy_store.py`/`spacy_consumer.py` and optional setup's `en_core_web_sm` placement, `espeak_data.py`, base `pyproject.toml` (remove Kokoro stack), `bootstrap.REQUIRED_IMPORTS`.
- **Work:** Kokoro project (exact current pins, A3), worker on both platforms using the Kokoro env interpreter, spaCy/eSpeak assets follow the engine; default selection unchanged; Edge/base work with no Kokoro installed; package its dependency project and lockfile (transitional rule 8).
- **Verify:** Kokoro setup/health/voice/timing/pipeline/golden tests; worker protocol/cancellation (now preemptive on Windows); optional/default/deferred setup; Windows/macOS profiles; cold/warm/large-batch overhead measured as authorized and compared with in-process baseline; no regression hidden by mock-only claims. Retain actual output contracts.
- **Record (Revision 13, 2026-11-28, HOME-PC, `C:\ACT-Dev` from `710d2a1`; agent-verified, not independently reviewed).**
  - *Initial regression (prompt section 3, before any change):* the five modules 5B owed on Windows, 167 passed, 1 skipped by its own
    reason, 0 failed (32 s).
  - *Project and parity:* `scripts/tts/engines/kokoro/` (virtual; environments win32/AMD64 and darwin/arm64; every closure package
    pinned as a constraint; setuptools 80.9.0 hash-pinned as the build constraint, `require-build-hashes`); locked with
    `uv_runner.py lock --engine kokoro` (100 entries). `test_kokoro_uv_project.py` walks the lock as an installer would (markers, extras,
    best wheel by tag order, the two sdist-only releases): 99 Windows / 97 macOS 15 arm64 packages, identical by version, file name and
    SHA-256 to the frozen v0.8.1 hash locks; a mutation control (changed hash, extra package) is caught. spaCy's English model is not in
    the lock. The registry places Kokoro at `.venv-engines/kokoro` (installer `shared.kokoro_env`, worker `tts.local_engine_worker`);
    `release.ENGINE_PROJECT_FILES` derives the two Kokoro project files from it.
  - *Base:* 12 direct pins and 40 packages (Kokoro-only by the lock graph) removed; the 127 Windows / 126 macOS left unchanged (re-lock:
    0 changed, 0 added, 40 removed); real import relationships checked (no application module outside the worker imports a removed
    distribution; `espeak_data`'s lazy loader runs in the worker). `REQUIRED_IMPORTS` never named Kokoro. The base `uv.lock` plus the
    Kokoro `uv.lock` name exactly the 170 frozen releases (`test_base_packages.py`).
  - *Provisioning (`shared/kokoro_env.py`, standard library only, reusing `engine_env`/`uv_runner`/`venv_integrity`, no new wrapper):*
    `assess` (absent / ready by receipt / not ready); `build` (refused while the runtime-use lock is held; receipt invalidated first; this
    copy's own uv-built environment that no longer fits is deleted, anything else retired to set-aside; `uv venv`; `uv sync --locked`
    from the shared cache offline first, online only with the caller's consent; the RECORD ladder: reinstall from the cache, then `uv
    cache clean` + fetch with consent; the kept spaCy wheel by `uv pip install`; the proof in the engine's interpreter, repeated up to
    three times only on an Application Control refusal; receipt last). Callers: the launcher (migration before the base sync, offline
    self-heal of a not-ready environment, the released proof record and targeted repair now bound to the Kokoro lock and interpreter),
    Install & Continue / Check and repair (the `kokoro-engine` unit, download allowed by the confirmed plan, cancellable through the
    contained runner).
  - *Runtime:* `local_engine_host.isolation_enabled` is true for Kokoro on every platform; `kokoro_synth` has no in-process route; the host
    starts the worker from `kokoro_env.python` (a host on another interpreter is replaced); Windows spawns through
    `qwen3_process.spawn(require_job=True)` and ends a worker by terminating its job; the worker holds
    `files/runtime-data/kokoro/engine.lock`. The stand-in worker tests now run on Windows too (Job Object membership, Cancel mid-chunk
    ending the worker and its own child within the 2 s bound while a process outside the job survives, lock release, the next request a
    new worker, a cancelled file publishing nothing).
  - *Disk and downloads:* before larger operations 22 GB free (floor 15 GB kept; lowest 17 GB); the disposable copy hard-linked
    `C:\ACT-Dev`'s uv runtime and package cache (no extra space, nothing modified) and copied only the 317 MB model. Downloads: none
    (every sync offline from the cache; no model weights). Sizes: Kokoro environment 1,945,543,243 bytes (38,257 files), base
    2,240,177,133 bytes (46,700 files); Kokoro's deepest file 165 and deepest native library 134 characters below the copy, inside the
    base's budget (172/136), so no new depth constant.
  - *Native proofs, measurements, repairs:* Handoff, Verification and Evidence (Phase 5C). In short: migration Kokoro 52.4 s then base
    29.4 s, an offline full rebuild after the prune 38.6 s; real Kokoro in process / in the worker: load 5.68 / 5.07 s, first audio 1.87 /
    1.78 s, warm 1.00 / 0.98 s, RTF 0.091 / 0.091, a file 7.4-7.5 s both (identical MP3 size and duration), Cancel 14.06 / 0.058 s; repairs
    of a damaged package (18.5 s), a missing receipt (15.7 s) and a cancelled consented install (retry 34.0 s); a build refused while a
    worker runs.
  - *Gate:* `verify.py`'s `deps` check now holds every uv project to exact pins and runs `uv lock --check --offline` with the copy's own
    uv (`verification.json` `deps.uv_lock_check`; the synthetic contract fixture sets it false). Coverage: the new feature
    `ACT.TTS.SETUP.KOKORO-ENVIRONMENT`, the Kokoro and spaCy features updated, the edited sources restamped (`inventory.py check`: 0
    problems). Gate runs on the candidate tree (focused, named selections): `2026-11-28_120756_focused_de01` FAIL found two real
    defects, corrected (the `tts` README path of `kokoro_env.py`; the new feature's missing macOS standing, now `pending` P7), and 268
    guarded v3-planning failures that were this phase's own artifact (the disposable copy's hard links gave `C:\ACT-Dev`'s managed
    CPython a second link, which the planning bridge refuses; cleared when the copy was removed); `2026-11-28_122044_focused_4d44` on
    the final tree: every check PASS (pytest 250, v3-planning 459, v3-supervisor 75) except `skips` (the real Kokoro proof test skips:
    `C:\ACT-Dev` has no Kokoro environment; owner decision, Handoff). Routine verification time: about 25 minutes of direct runs (one
    direct run of the 10-minute gate-contract module was a mistake) plus 5.8 and 18.7 minutes of gate (the guarded v3-planning group
    alone takes 17.7 minutes when it passes), about 50 minutes in all, well over the 10-15 minute target; installs and synthesis
    measured separately (about 6 minutes).
  - *Distribution:* one disposable Windows archive built by `release.py`'s own `_package` from an LF worktree of `f47e8b3` (12.9 MB,
    218 members) and inspected: the base, Kokoro, Qwen3 and OmniVoice projects and locks present (with `shared/kokoro_env.py`); no
    environment, cache, model, test or evidence; every member identical to the commit's LF checkout; VERSION 0.8.1. Worktree and ZIP
    removed. Quick gate `2026-11-28_124044_quick_af2e` PASS on the commit's tree.
  - *Exit criteria on Windows: met, except the gate's one environment-only skip (owner decision, Handoff).* Owed: native macOS acceptance (Handoff checklist; recommended with 5D's); independent review. Seams
    and limitations: Handoff.

### 5D — Isolate Chatterbox Turbo

- **Touchpoints:** `chatterbox_synth.py`, worker adapter, `model_assets.py` (Chatterbox entry), base `pyproject.toml` (remove chatterbox/gradio/diffusers et al. on both platforms), `REQUIRED_IMPORTS`, path-depth constants for the new env.
- **Work/verify:** Windows-only project/worker, same six voices/references and model contracts; existing Chatterbox bootstrap/requirements/boundaries/chunking/longform/tuning/silence/cancel/integration tests; lock/profile checks; optional install and repair; authorized real-engine parity/throughput. No macOS offering. Removal path modular without removing the engine. Package its dependency project and lockfile (transitional rule 8).
- **Record (Revision 14, 2026-11-28, HOME-PC, `C:\ACT-Dev` from `0c3e649`; agent-verified on Windows, not independently reviewed).**
  - *5C corrections (prompt section 3):* `engine_lease.take_runtime_lock` (the existing `FileLock`, a short wait for a lock Windows
    releases asynchronously, busy and unavailable kept distinct) is the one acquisition; `kokoro_env.hold_runtime_lock` and its
    Chatterbox twin use it. The worker takes its engine's lock before it creates the adapter (nothing loads, nothing is admitted); a
    busy or unreadable lock is a `lock` error event and exit 3, which the host reports as `EngineBusy` (never "damaged", no repair
    suggested) after ending that worker; the build holds the same lock; `_acquire_spacy` holds it around its `uv pip install` (no
    nested acquisition). Six new tests (a second worker refused, then running once the first ends; a worker refused during a build; a
    build refused during worker use; release lets the next operation run; an unreadable lock reported; the spaCy install refused while
    a worker runs); the mutation control (the worker without the lock) fails them. Kokoro's offline install in `C:\ACT-Dev` through
    the production route: 40.2 s, 100 packages, nothing downloaded, receipt current, 1,945,298,660 bytes; the real proof test ran
    through the gate, `2026-11-28_131449_focused_5d91` PASS (14 passed, 0 skipped, 26 s). The 5C gate FAIL stays in the record.
  - *Project and parity:* `scripts/tts/engines/chatterbox/` (virtual; `environments` Windows x64 only; 15 direct pins and every one of
    the 113 closure packages as a constraint; setuptools 80.9.0 hash-pinned as the build constraint, `require-build-hashes`; uv 0.13.10,
    managed Python only, no downloads of Python). Locked with `uv_runner.py lock --engine chatterbox`: offline locking could not read
    `spacy-pkuseg`'s metadata, so the lock ran online under the prompt's pinned-acquisition clause (metadata only, 0.6 s, the cache grew
    6.9 KB, no package file downloaded). `test_chatterbox_uv_project.py` walks the lock as an installer would: exactly 113 packages,
    identical by version, file and SHA-256 to the frozen v0.8.1 Windows lock (torch 2.6.0 the PyPI CPU wheel, antlr4 the one sdist); a
    mutation control (a changed hash, an extra package) is caught. The registry places Chatterbox at `.venv-engines/chatterbox`
    (installer `shared.chatterbox_env`); `release.ENGINE_PROJECT_FILES` derives its two project files.
  - *Base reduction:* 32 direct pins and 96 lock entries removed (98 packages on each platform: 127 to 29 on Windows, 126 to 28 on an
    Apple Silicon Mac; 130 to 34 lock entries with the dev group); every remaining version and hash unchanged (re-locked offline,
    compared entry by entry). Every removed package is in Chatterbox's closure, scipy, setuptools, scikit-learn and srsly included: an
    AST import census of the application found no base consumer (the app imports PIL, aiohttp/edge-tts, fitz, mutagen, nltk, numpy,
    pillow-heif, pydub, soundfile, tqdm). The base, Kokoro and Chatterbox locks together still name exactly the 170 frozen releases (34
    base, 40 Kokoro-only, 53 Chatterbox-only, 43 in both engines). `REQUIRED_IMPORTS` loses `chatterbox` and gains `numpy` and
    `soundfile` (which the app imports directly and Chatterbox's import used to prove). The base launches with no local engine: the
    `C:\ACT-Dev` dev `.venv` re-synced through `bootstrap.py --profile dev` (96 uninstalled in 4.2 s, nothing downloaded): 130 to 34
    distributions, 2,243,825,332 to 209,376,306 bytes (46,964 to 4,469 files); a user-profile base measured 2,242,685,496 to
    196,527,688 bytes (46,743 to 3,495 files).
  - *Provisioning (`shared/chatterbox_env.py`, standard library only):* Kokoro's build steps moved unchanged into
    `engine_env.build_from_cache` (offline-first sync from the shared cache, a download only with consent, the RECORD ladder, the
    bounded proof, the receipt last); both engines use it. `assess`, `build` (refused where Chatterbox is not offered, where the copy is
    too deep, or while the runtime-use lock is held), `model_present` (sizes only), the targeted repair set (chatterbox-tts,
    resemble-perth, setuptools). Callers: the launcher (the move out of an earlier `.venv` before the base sync -- only where the model is
    present, since v0.8.1 installed Chatterbox's packages into every Windows base; the offline self-heal of a not-ready environment; a
    healthy launch never runs the torch-importing proof) and the voice setup (the `chatterbox-engine` unit -- dependency readiness --
    ahead of the model unit; Install & Continue and Check and repair; busy while a worker runs).
  - *Runtime:* `ChatterboxAdapter` in `local_engine_worker.py` calls the released functions unchanged (`_get_model`, `load_conditionals`,
    `_synthesize_chunk`, the evaluation's plain `generate`); `isolation_enabled` is true for Chatterbox; `chatterbox_synth` has no
    in-process route (one seam, `_worker_renderer`); the parent keeps preparation, chunking, pauses, assembly, the one encode and
    publication; the PCM is held to 24 kHz (a model answering at another rate fails the file).
  - *Path depth:* the environment's deepest native library is 139 characters below the app's folder and its deepest file 174, past the
    base's budget (136/172); like OmniVoice's, its own rule (143/178 with a margin: a folder of 116 or fewer with long paths, 81 without)
    applies only to its install, before anything is touched; the planner shows the component unsupported with that reason. The base is
    now 120/120.
  - *Measurements (disposable root, CPU float32: the PyPI CPU torch v0.8.1 shipped; the RTX 5070 is not used; same voice, texts and
    production settings; conditionals removed first):* in process (`0c3e649`) / worker: model load 16.16 / 9.67 s (worker start to hello
    0.23 s), voice conditioning cold 13.31 / 9.05 s, first audio 12.12 / 12.50 s, warm 13.1-13.6 / 10.5-12.7 s, real-time factor 1.288 /
    1.142, a three-chunk file 43.4-44.5 / 37.5-43.3 s (MP3s 24 kHz mono, decodable, 32-37 s), **Cancel 2 s into a file 19.60 / 0.034
    s**, nothing published either way; the cancelled worker's process gone and an unrelated process alive; the next run a new worker
    (11.1 s); another voice on the warm worker 0.57 s; an engine switch released the worker, its lock and scratch in 0.6 s. Sampling is
    stochastic, so durations differ; no perceptual claim. The real-wheel contract tests (`test_chatterbox_tuning.py`,
    `test_chatterbox_colon_a6.py`, `test_chatterbox_colon_integration.py`, `test_chatterbox_punc_norm_evidence.py`, now asking the
    engine's interpreter through `files/tests/chatterbox_wheel.py`) passed against that environment: 84 passed, 0 skipped.
  - *Migration and repair (disposable root built by copies, no links; candidate over a v0.8.1-shaped base with the model):* the move
    46.6 s (113 packages offline, proved, receipt), the base sync 9.9 s (127 to 29), an offline targeted repair after it 17.9 s; a damaged
    `chatterbox/tts_turbo.py` found by the RECORD check and reinstalled through Install & Continue's route 29.7 s; a missing receipt made
    whole by the launch check 17.2 s; a consented install cancelled 6 s into the sync (no receipt, lock free), retried 38.7 s (only the
    last package left); a build refused in 0.02 s while a real worker held the environment (receipt unchanged), 20.7 s after its release.
    The package cache was unchanged throughout (36,408 files, 2,194,305,904 bytes): nothing downloaded. Chatterbox environment:
    2,140,068,418 bytes (45,231 files, no hard links; allocated about 2.25 GB, estimated from 4 KiB clusters).
  - *Disk and downloads:* lowest free space observed 22 GiB (preference 15 GiB kept); disposable roots and basetemps removed (41 GiB free
    at the end). Downloads: the Chatterbox lock's metadata only (above).
  - *Verification (proportional):* details and the time spent are under Handoff, Verification and Evidence; it went well over the 10-15
    minute target (one over-broad direct run was stopped after 8 minutes).
  - *Distribution:* one disposable Windows archive built by `release.py`'s own `_package` from an LF worktree of `22e4516` (12.9 MB,
    221 members; 5C's had 218) and inspected: the base and all four engine projects and locks present (with `shared/chatterbox_env.py`);
    no environment, cache, model, test or evidence; every member identical to the commit's LF checkout; VERSION 0.8.1. Worktree and ZIP
    removed. Gates: focused `2026-11-28_142526_focused_dc98` PASS on the final code and tests; quick `2026-11-28_142725_quick_613a` PASS
    on the commit's tree.
  - *Exit criteria on Windows: met, except that `C:\ACT-Dev` has no Chatterbox environment, so the real-wheel contract tests skip there
    (owner decision, Handoff).* Owed: the combined native macOS acceptance of 5C and 5D (Handoff checklist; done, below); independent review.
- **Combined native macOS acceptance of 5C and 5D (Revision 15, 2026-11-28, HOME-MacOS: M4 Pro, arm64, macOS 27.0.1; candidate
  `e8f0f02` fast-forwarded into the owner's checkout, the owner's uncommitted work and every protected location identical before and
  after; agent-run, not independently reviewed).** Evidence (ignored, local): `files/dev-work/p5cd/ev/`.
  - *Route:* one macOS ZIP built by `release.py` in a disposable LF clone (12,948,115 bytes, 221 members, SHA-256 `0f20527b...2ae5`;
    base, Qwen3, OmniVoice, Kokoro and Chatterbox projects and locks, `LICENSE`, the 18 reference recordings; no environment, cache,
    model, test or evidence; every member identical to the commit; LF; the two executable bits; VERSION 0.8.1) and extracted into a
    disposable root. Its uv cache, FFmpeg 9.0.1, NLTK data and the verified Kokoro model are APFS clones of verified local copies (the
    3B uv cache, the owner's store; never hard links). Stage 0 offline from the pinned archives (uv 0.13.10, CPython 3.12.15 build
    20261009) in 2.5 s. Every helper ran with `-B` or `/usr/bin/python3 -I -B`.
  - *Reduced base (user profile):* headless setup 8.1 s, offline: **28 packages** (as expected), RECORD clean, 172,312,168 bytes, 3,454
    files, no hard link; no torch, Kokoro, spaCy, transformers, Chatterbox, scipy or OmniVoice importable; the app modules import none
    of them. Dev profile later (offline, network denied): 33 distributions in 3.0 s. Offered: Edge, Kokoro, OmniVoice; first-run
    choices Kokoro and OmniVoice; Chatterbox and Qwen3 refused by `require_offered` and Chatterbox's build refused before any uv command
    or file. Warm launch preparation (three samples): stage 0's check 0.35 s plus the launcher's preparation 0.38 s. One consented Edge
    smoke through the app's own Edge job (two short synthetic requests: a title and one sentence): published in 2.8 s, MP3 24 kHz mono
    4.34 s, mean -21.0 dB.
  - *Kokoro (production acquirer, `RealAcquirer.acquire` on the production plan and its consent):* 22.2 s in all: `uv venv`, 97
    packages installed offline from the cache in 0.38 s, 12,204 files compiled, RECORD clean, the proof in the engine's interpreter,
    the receipt; then the consented spaCy wheel (12,806,118 bytes, SHA-256 checked, kept in the store) installed into the engine. 98
    distributions, every version equal to the frozen v0.8.1 macOS pins (torch 2.6.0, kokoro and misaki 0.9.4, spaCy 3.8.16,
    en_core_web_sm 3.8.0, numpy 1.26.4, transformers 5.2.0, espeakng-loader 0.2.4, phonemizer-fork 3.3.2); interpreter the managed
    CPython; identity and receipt clean; the plan afterwards ready, nothing to acquire. **Size: 931,446,674 bytes, 38,275 files** (1.03 GB
    allocated; free space fell 0.32 GB, the rest shared with the cache): `kokoro_env.ENVIRONMENT_BYTES_MACOS` now 935,000,000 (was the
    1.0 GB estimate). Dependency proof 4.1 s (English model yes; `weights` reads no, the known refs-layout wording).
  - *Real Kokoro (`af_heart`, the production worker route, CPU float32 as before, 10 threads; synthetic texts of 231, 1,215 and 2,855
    characters, since the Windows measurement texts are not on this Mac):* worker start and load 6.4 s (load 6.06 s, footprint 1.3 GB);
    first audio 0.89 s for 13.7 s of audio (real-time factor 0.065); warm 0.79 s (0.058); 1,215 characters 4.18 s for 67.7 s (0.062);
    one file through `kokoro_file_to_mp3` 4.1 s (MP3 24 kHz mono, 67.38 s, -26.2 dB) on the same worker; the worker is
    `.venv-engines/kokoro/bin/python` in its own process group. **Cancel 1.0 s into the 2,855-character chunk: the run raised and the
    worker's process group was gone in 0.107 s**, no output, an unrelated process alive, the lock free; the next request a new worker
    (load 3.97 s). Release ended the group and freed the lock. No quality, word-coverage or parity claim.
  - *Runtime locks (real worker):* while it ran, the lock was refused, a build was refused with no uv command and the receipt kept, and
    a second worker was refused as `EngineBusy` (busy, not damaged) while the first kept serving; with the lock held as a build holds
    it, a worker was refused as `EngineBusy`; after release a worker ran. The spaCy install, natively in the migration root: refused
    while the lock was held (nothing run), held the lock while uv installed, released it.
  - *Migration (disposable root from `710d2a1`: its base, 166 locked packages with Kokoro, torch, chatterbox-tts, gradio and
    diffusers, 1.46 GB, built offline in 36.7 s; then the candidate's archive laid over it and the launcher's own path run):* 29.7 s:
    Kokoro moved first (offline, 97 packages and spaCy from the kept wheel, proved), then the base sync removed 139 distributions
    (28 left), the cache prune ran; no Chatterbox environment was built; the model and the kept wheel byte-identical. With the network
    denied by a sandbox profile: the environment deleted and rebuilt by `rebuild_kokoro_engine` in 21.8 s; a missing receipt made whole
    by the launch in 6.0 s; a damaged `misaki/__init__.py` (found by the RECORD check and the real proof; the cheap launch check trusts
    its recorded proof by design) made a real conversion fail with nothing published, which forgot the record, and the next launch
    repaired it in 12.4 s (four packages from the cache), the file's hash restored, RECORD and proof clean.
  - *Launch (owner-approved `open` of the copy's `.command`):* the copy's own `launcher.py` on its own `.venv`; its log: environment
    healthy, FFmpeg verified, Kokoro health-check ok; the app process loaded no engine library. **The owner was away from the screen**,
    so the window's engine list was not observed (the same list is proven above from the app's code); the app was ended by a macOS
    Quit request to its exact pid at the owner's approval, and nothing of the copy remained.
  - *Gate (disposable checkout: the copy turned into a clean `e8f0f02` checkout, dev profile):* quick `2026-11-28_185904_quick_cde1`
    PASS; focused `2026-11-28_185952_focused_357e` **FAIL, kept** (731 executed: 688 passed, 37 failed, 6 skipped, 5 unexpected).
    Classified: two `test_kokoro_health.py` tests stale since 5D (the base no longer holds srsly or scipy), the POSIX-only parent-flow
    parity test (5C: the in-process route's monkeypatch outlived it), the real-installation planning test (a receipt-vouched Kokoro is
    ready by design since 5C) -- all corrected; 32 `test_optional_setup_acquisition.py` ids that ask as Windows (`msvcrt`), 31 of them
    identical on a `6f08bee` worktree (direct, 24 s) and one new 5D test in the same Windows-shaped fixture (its behaviour proved
    natively above); five Windows-only bodies skipping by their own reasons. On the corrected tree: focused
    `2026-11-28_190617_focused_004d` **PASS** (175 requested selectors: ten modules whole plus named functions of the other four; 694
    executed, 693 passed, one policy-named skip; the real Kokoro proof passed against the real environment in 8.5 s; 55 s) and quick
    `2026-11-28_190717_quick_f936` PASS. Excluded by function: `test_optional_tts_setup.py` 48 functions (the 87 documented ids),
    `test_optional_setup_acquisition.py` 29 functions (the 32 ids), the five Windows-only bodies. Routine verification about 4 minutes.
  - *Downloads:* the spaCy wheel (12.8 MB) and the two Edge requests; no package, Python, uv, model, FFmpeg or NLTK download. Free space
    never below about 515 GiB at the points measured; the disposable roots and this session's failed-run gate scratch (`act-gate/f6e5`) removed (1.34 GiB physical).
  - *Owed on Windows at the start of Phase 6:* focused `test_kokoro_health.py`, `test_kokoro_env.py`, `test_local_engine_worker.py` and
    `test_optional_tts_setup.py::test_planning_the_real_installation_is_read_only_offline_and_never_claims_unproved_health` on
    `C:\ACT-Dev` (which has a Kokoro environment).

### 6 — End-to-end migration, recovery and legacy retirement

- **Touchpoints:** remove `scripts/requirements.txt`, both `requirements-lock-*.txt`, `files/dev-tools/lock_base_requirements.py`, pip paths in `base_packages.py`/`qwen3_packages.py`/`qwen3_wheels.py`/`omnivoice_setup.py`, the legacy interpreter (rule 2) and legacy store `python-packages` (after migration proof, via set-aside/retention); keep model manifests; `release.py` already ships every `pyproject.toml`/`uv.lock` (added checkpoint by checkpoint, transitional rule 8): here it stops shipping the retired files; gate dependency/config/package checks to uv.
- **Work:** one user setup/repair path; consolidate duplicate package-provisioning code; review legacy fallback removal and every path named in guarded specifications (`guarded_groups.json` process sites); recoverable pre-uv migration of a v0.8.1 install (profile per transitional rule 3); interrupted install, base parent repair with nested-engine preservation, cache corruption/partial cache, relocation and path limits; developer update/add/remove workflow documented and proven; no heavy imports in base (static check).
- **Verify:** targeted setup/repair/recovery and cross-engine regression incl. competing launch/runtime locks, offline/no consent, all choices, missing/corrupt cache, partial migration rollback, Unicode/spaces/path limits, profile isolation, non-TTS tools; no silent global config/network changes. Real expensive scenarios deferred to authorized qualification.
- **Exit criteria:** no pip installer, stale lock generator or open seam remains; report surviving model assets, migration/recovery state and removed files.
- **Record (Revision 16, 2026-11-28, HOME-PC, `C:\ACT-Dev` from `fdd0790`; agent-verified on Windows, not independently reviewed).**
  Commits `ae11c7f` (retirement, consented cleanup, fixes), `e6199bf` (engines moved out before a repair), `677b622` and `911ac8f`
  (Kokoro's eSpeak data under a non-ASCII folder; a stale link) and the closeout. Owner decisions taken at the start: the `C:\ACT-Dev`
  Chatterbox environment built offline only (Option A); the narrow darwin skip rule `local-engine-windows-only` (at most five skips,
  two exact reasons); the whole v3 optional-setup stack retired; native work limited to a migration rehearsal and one distribution
  build.
  - **Owed regression (prompt section 3):** on `fdd0790`, focused `2026-11-28_203054_focused_1b06` PASS (86 collected: 65 passed, 21
    skipped under policy-named reasons) and, after Option A, `2026-11-28_203814_focused_77ea` PASS (97 passed, the Chatterbox
    real-wheel tests included).
  - **Retired (sections 4-5; 48 files deleted, 6 added, about 23,100 lines removed):** `scripts/requirements.txt`, both v0.8.1 hash
    locks, `shared/base_packages.py`, `files/dev-tools/lock_base_requirements.py`, `scripts/qwen3-requirements.txt`,
    `scripts/qwen3-artifacts.json`, `scripts/tts/omnivoice_packages.json`, the pip paths (`tts/qwen3_packages.py`,
    `qwen3_package_manifest.py`, `qwen3_engine_authority.py`, `spacy_consumer.py`, `optional_setup_authority.py`), the v3 stack (19
    modules, 22 suites, seven coverage features, the `v3-supervisor` guarded group; `v3-planning` keeps its name for
    `test_p05b_isolation.py`), the gate's `deps.uv_lock_check` switch, the registry's unused nested placement and the bootstrap's
    candidate walk around the one app Python. The app reads versions, files and download sizes from the locks
    (`shared/engine_env.py`, a standard-library reader held to an independent walk); `files/tests/test_dependency_locks.py` pins what
    every lock installs (count and digest per platform) and that no engine package is in the base. The v0.8.1 figures are unchanged
    (Qwen3 3,074,017,943 bytes; OmniVoice 3,663,315,198 on Windows and 246,737,206 on a Mac). Kept: model manifests and metadata,
    the D-6 fallback and `bootstrap_host_fallback.cmd`, the four local-engine worker routes, Cancel and model settings.
  - **Kept by design as migration capability (Decisions):** the earlier interpreter `files/runtime-data/python` (named only for an
    environment that still runs on it), earlier nested and sibling engines with their carry and retirement, and the recognition and
    migration of a v0.8.1 `.venv`: published v0.8.1 copies hold all three. Every seam of the Handoff table is resolved (removed,
    offered by the consented cleanup, or reclassified so); the table with each disposition is in Handoff.
  - **Setup and repair (section 6):** one route for both. Found by the rehearsal and fixed (`e6199bf`): a v0.8.1 `.venv` is judged
    repairable, so the launcher repaired it before the launch path's move of Kokoro and Chatterbox out of the base ran, and the rebuilt
    base no longer carried them. `repair_venv` now makes that move first, from the files kept on the computer, before it takes the
    environment lease; a move that cannot be made now never stops the repair.
  - **Consented cleanup (section 8):** `scripts/shared/legacy_cleanup.py` and Remove Earlier-Version Files… on the Downloaded data card
    of Preferences & Data (feature `ACT.SETUP.EARLIER-VERSION-CLEANUP`). Fixed places only (the v0.8.1 stores, the earlier wheel stores,
    app-made set-asides, unowned uv scratch older than a day, the earlier interpreter once nothing names it); one question with sizes;
    removal re-surveys under the environment lease; never through a link; models, voices, settings and audio never. The button makes
    147 controls (Appendix A's 146 plus one, red like Clear Downloaded Data): owner acknowledgment owed.
  - **Developer tools and messages (section 9):** Kokoro and Chatterbox dev-tool steps rerun under the engine's interpreter
    (`files/dev-tools/engine_python.py`); messages a Mac shows use its separator (`venv_layout.shown`); the Kokoro proof's weights fact
    reads the app's verified store; the first-run long-path page and proof cover Chatterbox Turbo's depth; an unreadable lock size no
    longer aborts an install uv could finish.
  - **Developer workflow (section 10):** `scripts/README.md` "Updating, adding or removing a package"; demonstrated on a scratch copy of
    the root project: `uv lock --check` fails after a pin is removed, `uv lock` removes the package, adding it back re-locks
    byte-identical to the committed lock. One pytest pin: the root `dev` group (`verify.py` `_pinned_pytest`).
  - **Native migration rehearsal (sections 7 and 11; owner-authorized; disposable copies under `files/run-temp/p6r`, removed; evidence
    `C:\ACT-Dev\files\run-temp\p6ev\reh-a` and `reh-b`).** A genuine v0.8.1 install (tag `v0.8.1` archive, its own headless setup on
    its own interpreter from its own store: 172 packages) under a folder named `Ä b`, the candidate extracted over it as a person
    extracts a release, stage 0, the launcher sequence; downloads declined throughout and an unreachable proxy. Copied, never linked:
    the Kokoro and Chatterbox models from the owner's checkout (read only), `C:\ACT-Dev`'s uv cache as a stand-in for an earlier
    consented download. Synthetic and labelled: a nested Qwen3 folder naming the earlier interpreter.
    - Copy A: no cache: the repair rolled back, nothing downloaded, the base kept, one warning; interrupted at 8 s: no receipt, base
      intact; complete: base rebuilt on the managed Python (29 packages), the nested engine carried, settings and models unchanged;
      Kokoro failed its proof here (the eSpeak defect), fixed by `677b622`, then ready offline in 17 s; consented cleanup: the 528.7 MB
      v0.8.1 store removed through the removal a Yes runs, the interpreter kept while the nested engine named it, then offered and removed (153.6 MB) and
      the base still healthy; a deleted installed file: found by the RECORD check and reinstalled in place offline (4 s,
      byte-identical); a corrupt cached file: the reinstall still mismatched, a download was needed and declined, the previous
      environment was restored and the app opened with one warning (Kokoro unaffected); the cache restored: healed in 4 s; a
      competing install holding the environment lease: the repair refused with nothing changed and the app opened with a notice, then
      healed once released; moved to `Ö c moved`: the base rebuilt offline (65 s), Kokoro rebuilt for the new folder and proved, the
      eSpeak link that the move left dangling replaced (`911ac8f`); the explicit dev profile through `bootstrap.py --profile dev`
      (5 packages, 2.8 s offline), kept by the next launch.
    - Copy B (both models present): one launch, offline, 115 s: Kokoro and then Chatterbox Turbo moved into their own proved
      environments before the base was replaced; both ready, neither in the base, both models byte-identical, no warning.
  - **Verification (section 12):** a direct targeted run of 63 modules (3,598 passed, 104 skipped, 4 failed: a stale 5D engine-env check, the cleanup guard not yet naming `legacy_cleanup.py`, and two junction cases broken since 5C by sandbox stand-ins, all corrected) and focused re-runs of what changed; the eSpeak fixes mutation-controlled (the new tests fail
    on the earlier code, a darwin control passes on both); the final focused gate on `911ac8f` focused `2026-11-28_220907_focused_0ee3` **PASS** (64 requested modules: the direct run's 63 less `test_omnivoice_phase1.py`, whose real-engine node would be withheld, plus `test_espeak_data.py` and the guarded `test_p05b_isolation.py`; 3,664 executed, 3,561 passed, 103 policy-named skips, the guarded group 10 of 10, requested scope complete, tree unchanged; 427 s; `test_omnivoice_phase1.py` run directly: 76 passed, that node deselected); quick quick `2026-11-28_221628_quick_c9a2` **PASS** (`deps`: five uv projects, every lock checked offline).
  - **Distribution (section 13):** one Windows ZIP built by `release._package_os("Windows")` from an LF clone (`core.autocrlf=false`, `--no-hardlinks`) of `911ac8f` (the closeout commit changes no shipped file): `AudiobookTool-Windows-v0.8.1.zip`, 197 entries, 12,786,001 bytes, SHA-256 `402bc14ac7b5679b5f18a5e0290de4cbd6bd2a626e2b6f9a105c63aed5e450bf`; the builder's own validation passed; no retired file; every engine's `pyproject.toml`/`uv.lock`, `legacy_cleanup.py` and the D-6 fallback present; no test, developer or document folder; text files LF, the launcher `.bat` CRLF. The clone and the ZIP were deleted; nothing was published (inspection: `files/run-temp/p6ev/dist-inspection.json`).
  - **Exit criteria (section 15):** no pip installer, stale lock generator or open seam remains; surviving model assets, migration and
    recovery state and removed files are reported above and in Handoff. The real-engine, Qwen3/OmniVoice synthesis and full-gate
    scenarios stay deferred to authorized qualification (Phase 8-9). **macOS:** accepted natively (Revision 17, below).
  - **Limitations and observations (none blocks Phase 7):** where the cache lacks a voice engine's packages, a migrated Kokoro or
    Chatterbox waits for Install & Continue (a download needs consent; the earlier engine's files stay until then); a launch attempts
    an offline Kokoro build up to three times when it cannot finish; a refused repair's notice always adds "connect to the internet",
    which does not fit a refusal caused by a running install (Minor, flagged for the owner; corrected in the macOS acceptance, below); the Windows eSpeak fix links through
    the temporary folder when the install folder's name is not ASCII (a user name that is not ASCII leaves Kokoro unavailable, as
    before).
  - **Native macOS acceptance (Revision 17, 2026-11-29, HOME-MacOS, M4 Pro, macOS 27.0.1; `45c140f` fast-forwarded; corrections
    `fe635b3` and `2d3b8c0`; agent-run, not independently reviewed).** All in disposable roots under `files/run-temp/p6m/` (removed;
    evidence `files/dev-work/p6m/ev/`); the owner's checkout and its legacy `.venv`/interpreter only read (150,854 protected entries
    identical before and after); nothing downloaded (a verified spaCy wheel already on disk cloned in).
    - *Planning review finding A (confirmed by fixtures and natively, corrected in `fe635b3`):* `legacy_cleanup` offered the earlier
      interpreter when `.venv-engines` could not be listed (or listed but not searched), when an existing `pyvenv.cfg` could not be read,
      and when a recoverable `.venv.replaced` still held an engine on it. An unread place now makes the inventory incomplete: the
      interpreter is kept with the place named, the check repeats under the environment lease, unrelated items stay offered; a
      `pyvenv.cfg` naming no home counts as unknown. On a Mac the interpreter (10 internal file links such as `bin/python3 ->
      python3.12`) and every app-retired environment (`bin/python`) were never offered: off Windows a file link inside a candidate is
      now removed as a name, never followed (`shutil.rmtree` unlinks it; the retry never `chmod`s through a link); a link to a folder, a
      junction, any Windows reparse point and anything reached through a link still keep the candidate. Tests: an unreadable inventory,
      an unreadable or home-less `pyvenv.cfg`, eligibility decided again under the lease, live references incl. `.venv.replaced/engines`,
      removal once references are gone with link targets unchanged, folder links never followed (POSIX symlink / Windows junction; the
      earlier Windows-only test now runs everywhere), the retry; each failed on `45c140f`.
    - *Planning review finding B (confirmed natively with two installations, corrected in `fe635b3`):* the shared temporary root
      `act-espeak-ng` let a second installation re-point the first's link. The root is now `act-espeak-ng-<10 hex digits of the
      installation's runtime-data path>` (ASCII, short; both eSpeak limits still checked): a copy or a moved installation gets its own;
      a stale link under the same name is still replaced; a real folder is never touched. A moved installation's earlier folder (one
      link) stays in the temporary folder, dangling and harmless (Decisions).
    - *Also corrected:* a repair refused by another install, repair or voice of this copy now says to start again once that has
      finished (only other failures mention the internet); `speech_ab.py probe` stopped with `NameError: ROOT` on every platform before
      it could reroute (`2d3b8c0`; its test now checks the name exists); on a Mac the Chatterbox dev tool says Chatterbox Turbo is not
      available instead of asking for an install.
    - *Checklist, natively:* lock reader (OmniVoice 86 files / 246,737,206 bytes, no unsized file; Kokoro 97 = installed; base 28 / 33;
      five lock checks clean); messages with `/`; Remove Earlier-Version Files… in Light and Dark at the 810x444 minimum, its question,
      No (nothing changed) and Yes (exactly the two stand-ins, 77.2 MB) through the real app (agent-observed); the earlier interpreter
      kept while a real environment ran on it, then removed (73.9 MB) once none did; a requested repair of a `710d2a1`-era base moved
      Kokoro first (35.3 s offline, no Chatterbox environment, models byte-identical) and the reduced base launched; Kokoro proved under
      `Ä b` and, past the buffer, through a per-installation temporary root (a path short enough to need no link: fixture tests only); the proof's weights and the self-heal wording; Chatterbox
      and Qwen3 refused on a Mac before any package or model step; dev tools routed to Kokoro's interpreter; competing lease: cleanup and
      repair refused with nothing changed.
    - *Gate:* quick `2026-11-29_001550_quick_3af8` PASS; focused `2026-11-29_001559_focused_1d0e` FAIL kept (18 pre-existing
      `test_long_paths.py` ids, identical on `fdd0790`); focused `2026-11-29_001835_focused_4d70` PASS on `fe635b3`, the skip rule on
      its five bodies `2026-11-29_002007_focused_4083` PASS, focused `2026-11-29_005705_focused_8e07` PASS on `2d3b8c0` (215 selectors,
      exclusions by function in Handoff); quick `2026-11-29_010343_quick_635c` PASS. About 5 minutes of routine verification in all.
    - *Distribution:* one macOS ZIP from a clean LF worktree of `2d3b8c0` (197 members, SHA-256 `c6e7c4e2...e580`): complete and clean
      (Handoff); deleted, nothing published.
    - *Owed on Windows (start of Phase 7):* the four changed test modules through the gate on `C:\ACT-Dev`, and natively the
      per-installation temporary root through a junction and one consented cleanup with a junction-holding candidate kept (Handoff).

### 7 — User documentation and deterministic distributions

- **Touchpoints:** `README.md` (+ its pinning tests `test_long_paths.py:984-1040`, `test_epub_retirement.py:770-790`), `scripts/shared/release.py`, `scripts/shared/version.py` (`0.8.2`, D-7) with `test_repository_contract.py::test_the_application_version_is_unchanged` and the ~20 test modules that mention `0.8.1`, Changelog/Briefing/Feature-Map sync, `files/UI-Tool-Screenshots/` with `test_plan3_boundaries.py::test_the_current_upstream_screenshot_set_is_exact_and_unchanged` (exactly 14 names today; the two unblock screenshots change that contract deliberately), `test_release_packaging.py`.
- **Work:** concise README + real native unblock guides; release builder: read file bytes from the committed tree (`git` blobs) rather than the working tree (removes EOL dependence on the checkout), fixed `date_time`, stable ordering and permissions, explicit allowlist including all `pyproject.toml`/`uv.lock` files, required runtime assets and licence notices, no environments/caches/weights/dev files/secrets/nested archives; distinct candidate staging under `dist/` with atomic promotion of the exact qualified pair; never overwrite. Validate the GitHub source ZIP path (no `.git`, executable bit behaviour). Remove or regenerate the stale `dist/SHA256SUMS.txt` only with owner agreement.
- **Verify:** packaging tests incl. missing lock, unexpected file, dirty tree, existing destination/no overwrite, interrupted pair publication, deterministic repeat from the same commit (byte-identical on the same toolchain/platform; document any toolchain/platform compression differences), source/extracted ZIP structure, traversal/unsafe links; doc links and commands; native screenshots redacted. No tag/publish.
- **Record (Revision 18, 2026-11-29, HOME-PC, `C:\ACT-Dev` from `5859c86`; commits `9c30a77` (screenshot, README history) and
  `c62d99a` (packager, VERSION, README, tests); agent-verified on Windows, not independently reviewed).**
  - *Owed regression (Phase 6 macOS acceptance):* focused `2026-11-29_011846_focused_4597` PASS on `5859c86` (the four modules, 98
    passed, no skip, 14 s). Natively, in a disposable copy under `files/run-temp/p7n/Ä b` (uv, the managed Python and the caches copied,
    never linked): Kokoro rebuilt offline (44.9 s, spaCy from the kept wheel) and proved (4.7 s) through `%TEMP%\act-espeak-ng-cb78ea16e0`
    (the in-installation root does not fit); a stand-in earlier `%TEMP%\act-espeak-ng` (made only after checking none existed) byte-identical
    before and after; one consented cleanup through `legacy_cleanup` (survey, question, removal) removed a stand-in `python-packages` store
    (12.4 KB) and kept `pip-cache`, which held a junction ("reached through a link"); the junction's external target unchanged. Links were
    removed before their folders; nothing was left in the temporary folder.
  - *VERSION 0.8.2 (D-7):* `version.py`, `config.toml`, the root `pyproject.toml` and the root package's own entry in `uv.lock` (an offline
    re-lock changed that one line; every dependency, version and hash unchanged; `uv lock --check` clean on all five projects). The
    genuine current-version pins moved (eight test modules); historical 0.8.1 references stay.
  - *Packager (`scripts/shared/release.py`, rewritten):* HEAD resolved once; members are that commit's Git blobs (`ls-tree`, `cat-file
    --batch`); the one transformation is the checkout form `.gitattributes` declares for `*.bat`/`*.cmd` (CRLF), and a commit that stops
    declaring it is refused. Fixed order (root files, launcher, references, then `scripts/` in Git's order), one timestamp (1980-02-01),
    Unix modes 0755 (launchers, Git-executable files) / 0644, DEFLATE level 9, UTF-8 names, no directory entries, extras or comment.
    Refused: uncommitted changes in the packaged scope, a missing required file, lock or engine project, links and submodules, unsafe,
    traversing, reserved or case-colliding names, anything under `scripts/` that must never ship, `developer_mode = true`. Untracked
    files never ship. `build` writes `dist/candidates/.building-*`, checks both archives member by member against the commit, writes
    `manifest.json` (commit, tree, version, names, sizes, SHA-256, member counts, ZIP settings, toolchain) and renames to
    `dist/candidates/<tag>-<commit[:12]>`; `promote` re-checks it and renames the whole folder to `dist/AudiobookTool-<tag>/` (both or
    neither; an existing release folder or flat same-version archive refuses it; nothing else in `dist/` touched). Byte identity is
    claimed per toolchain (Python, zlib), recorded in the manifest; another zlib may compress differently.
  - *Tests:* `test_release_packaging.py` (221 tests) covers every refusal, determinism, LF/CRLF independence, interrupted and racing
    builds and promotions, identity tampering, the untouched `SHA256SUMS.txt`, the README's images, downloads and security guidance, the
    source ZIP and that no application module runs Git; README pins in `test_long_paths.py`, the screenshot contract in
    `test_plan3_boundaries.py` (14 tool screenshots byte-unchanged, one security screenshot pinned by SHA-256, `macos-open-anyway.png`
    absent until captured). Mutation check with a control: five mutants (no CRLF rule, working-tree bytes, no dirty check, no occupancy
    check, no hash check) each failed its tests; the control passed (26 s).
  - *README:* a user guide (what ACT does, computers, voices and their measured download and disk sizes from the registry and the
    planner, model licences, download by release or source ZIP, unblock/extract/start on Windows and macOS, path length, first run,
    updating, repair, removing data and earlier-version files, uninstall, voice samples, links). The verification history moved verbatim
    to `files/release-history/ACT-README-Release-History-v0.7.3-to-v0.8.1.md`. Images are pinned public URLs of committed screenshots, so
    the README renders from either distribution.
  - *Screenshot:* `windows-unblock-zip-properties.png` (419x516) captured by PrintWindow from the real Properties dialog of the
    owner-approved GitHub source ZIP download (Mark of the Web ZoneId=3); the Location box redacted; no other window, name or path.
  - *Source ZIP:* the GitHub branch download (29,807,003 bytes) equals a local `git archive` (`core.eol=lf`) member for member: 842
    entries in one order, identical bytes and commit comment; only the stored times differ (local time versus UTC). No `.git`;
    `Setup_and_Run-audiobook-creation-tool.command` and `bootstrap_host_macos.sh` carry 0755. Extracted under a path with a space, the
    launch path's `--venv-check` found its folder. Evidence level: a real browser download on Windows; macOS extraction and the exec bit
    are owed natively.
  - *Disposable release pair (the real CLI, `files/run-temp/p7dist/`, deleted):* candidate `v0.8.2-c62d99aa3d47`;
    `AudiobookTool-Windows-v0.8.2.zip` 12,775,148 bytes, SHA-256 `96cff6bb9754af221735c37cb38fceac30adf4b90d87de839ede2b428c6331e6`;
    `AudiobookTool-MacOS-v0.8.2.zip` 12,775,863 bytes, SHA-256 `2a2b135da2739aa95f1c9fc6bc4cec2602aeba24d5cd7ac46ad1aa46907a478d`; 197
    members each; CPython 3.12.15, zlib 1.3.2, Git 2.53.0.windows.2, win32 AMD64. Two builds in `C:\ACT-Dev`, one from an LF clone and one
    from a CRLF clone: identical archives and manifests. Inspected independently against the commit: every member equals its blob (CRLF
    only in the two batch files), 18 reference WAVs, 8 engine project files, `VERSION = "0.8.2"`, `developer_mode = false`, one timestamp,
    modes 0644/0755, nothing forbidden. Promoted inside the disposable dist: exactly the qualified bytes; a second promotion refused. The
    extracted Windows archive's `--venv-check` ran with no Git on PATH and found its folder. The owner's `dist/` was only listed.
  - *`dist/SHA256SUMS.txt`:* stale (only the two v0.6.6 archives, which are no longer in `dist/`); untouched; proposal in Handoff.
  - *Gate:* focused `2026-11-29_020448_focused_d005` PASS on `c62d99a` (346 passed, no skip, 122 s); quick
    `2026-11-29_020758_quick_65b8` PASS (12.7 s). About 11 minutes of routine verification in all (direct, mutation and gate).
  - *Owed natively on macOS (Handoff checklist):* Open Anyway wording and screenshot, source and release ZIP extraction and the exec bit,
    a native deterministic build and comparison, the macOS archive's inspection and launch at 0.8.2, and the owner's visual acceptance.
    Done in the macOS follow-up below, except the owner's visual acceptance.
  - **Native macOS follow-up (Revision 19, 2026-11-29, HOME-MacOS, M4 Pro, macOS 27.0.1; from `5f4898a`, fast-forwarded; commits
    `27bcb48` (corrections), `d0b04d6` (screenshot), `db7fd29` (README); agent-run, the Gatekeeper steps performed by the owner at the
    Mac, not independently reviewed).** All work in a disposable LF clone `files/run-temp/p7m/d` with its own offline uv dev environment
    (33 packages, 8.4 s) and disposable roots beside it (removed; evidence `files/dev-work/p7m/ev/`); the owner's checkout was only
    fast-forwarded and its protected locations compared before and after (Handoff).
    - *Planning review finding A (confirmed natively, corrected):* on macOS `rename(2)` replaced an empty destination folder (its inode
      changed; a non-empty one: `ENOTEMPTY`), and on `5f4898a` both `build_candidate()` and `promote()` published over an empty folder that
      appeared after their check. Both now publish through `release.rename_no_replace()`: Windows' `os.rename` (`MoveFileExW` without
      `MOVEFILE_REPLACE_EXISTING`, unchanged), macOS `renamex_np(..., RENAME_EXCL)` through `ctypes` (`EEXIST` in the same call), and a
      refusal on any other platform (none is supported). After the fix the same native experiment was refused with `EEXIST`, the racer
      kept its inode and the candidate stayed complete. Regressions: a folder, an empty folder, a file and (POSIX) a dangling link
      appearing during a build, just before a promotion's rename and at the rename itself; a free-name move keeps the folder's inode;
      the unsupported-platform refusal. The interrupted-promotion test now interrupts the new function.
    - *Planning review finding B (confirmed natively, corrected):* the unfixed packager wrote `scripts/Example` beside
      `scripts/example/module.py` (and an NFC file beside an NFD folder); on this case- and normalization-insensitive APFS volume `ditto
      -x -k` exited 1 and `unzip` 2/50 and the module never extracted. `select()` now compares every folder on a member's path as well
      (NFC, case-folded, as before): a file where another member needs a folder, or one folder spelled two ways, stops the build like
      the same file twice. Regressions: both orders by case and by Unicode form, three two-spelling cases, an NFC/NFD file pair, names
      that only look alike accepted, and the real archives checked for prefix collisions.
    - *Mutation check with a control:* plain `os.rename` on macOS failed exactly the three empty-folder cases; removing the folder
      comparison failed all seven collision cases; the control passed. (A refined Unicode caseless key was dropped: no test told it
      apart, so the existing key stays.)
    - *Found and corrected (test only):* the packaging fixture marked the launcher and `host.sh` executable in the index only; on a Mac
      (`core.filemode`) that read as an uncommitted change, so 28 of the 221 tests failed on pristine `5f4898a` (27 refused builds, one
      `commit -a` that committed the mode away). The working-tree files are now executable too. 242 tests pass on macOS (239 ids on
      Windows: no link case).
    - *Same-content builds (`27bcb48`; packaged scope identical to `c62d99a`):* two builds from the LF clone and one from a CRLF clone
      (`core.autocrlf=true`): identical archives and manifests, and **byte-identical to the Windows-built pair** of Revision 18
      (`AudiobookTool-Windows-v0.8.2.zip` 12,775,148 bytes `96cff6bb…31e6`, `AudiobookTool-MacOS-v0.8.2.zip` 12,775,863 bytes
      `2a2b135d…478d`, 197 members each) although the toolchains differ (macOS: CPython 3.12.15, zlib 1.2.12, Apple Git 2.54.0, darwin
      arm64). About 1.9 s per build.
    - *Changed-content builds (`db7fd29`; only `README.md` differs, member for member):* two builds identical: Windows 12,775,521 bytes
      `6614a581f2b37f587c5821b63b4e97199cf4f08362cf92a881c57e42e0346e7f`, macOS 12,776,236 bytes
      `0e3814639ac94cd383a38320436d548560cad9a848c4ec10b007120d46c58e64`, 197 members each.
    - *Inspection (independent of `release.py`), promotion, extraction, launch:* every member equals its blob (CRLF only in the batch
      files), modes 0644 / 0755 (launcher and `bootstrap_host_macos.sh`), one timestamp, 18 WAVs, 8 engine project files, `VERSION =
      "0.8.2"`, `developer_mode = false`, CRCs and manifest correct. Promoted in a disposable dist (0.06 s, exactly the qualified bytes);
      refused over an existing release folder, a pre-existing empty folder (kept, same inode) and a wrong `--commit`. Extracted by
      `ditto` and by Archive Utility (LaunchServices, as a double-click): identical, 197 files, folder `AudiobookTool-MacOS-v0.8.2`,
      launcher 0755, no `.git`. A pristine extraction's launcher (pty, network denied, a logging `git` stub first on PATH) asked once
      for uv and Python and, declined, downloaded and wrote nothing (exit 2). An extraction prepared offline (stage 0 from the pinned
      archives, the cache cloned, headless setup) launched through the launcher's fast path: healthy, FFmpeg verified, the window
      "Audiobook Creation Tool" up, quit by its exact pid (owner-approved); `git` never called; its version identity 0.8.2 (the window
      shows none).
    - *GitHub source ZIP (owner-approved Chrome download, 29,856,782 bytes, SHA-256 `e89bcb8f…86c8`, branch `0.8.2` at `5f4898a`,
      `com.apple.quarantine` `0081;…;Chrome`):* Archive Utility extracted 791 files, every one quarantined, equal to `git archive` of
      `5f4898a`; GitHub stores the launcher and `bootstrap_host_macos.sh` as Unix 0755 entries (the rest as FAT entries) and Archive
      Utility kept 0755.
    - *Gatekeeper on macOS 27.0.1 (owner at the Mac):* the first open showed "“Setup_and_Run-audiobook-creation-tool.command” Not
      Opened" / "Apple could not verify “Setup_and_Run-audiobook-creation-tool.command” is free of malware that may harm your Mac or
      compromise your privacy." with **Move to Trash** (default) and **Done** (the owner's own screenshot; XProtect logged
      `LSRiskCategoryUnsafeExecutable`). System Settings › Privacy & Security › Security: "Allow applications from: App Store & Known
      Developers"; "“Setup_and_…ol.command” was blocked to protect your Mac." with **Open Anyway**; the owner clicked it and
      authenticated, and the launcher started in Terminal at once (owner-observed); a later open ran directly (owner-observed). The
      owner removed the mark from one launcher with the README's `xattr` line: it ran with every other file still quarantined. Without
      the exec bit Terminal said the file "could not be executed because you do not have appropriate access privileges" (captured; the
      alert predated the controlled repeat, so its cause is inferred) and the command Terminal runs failed with `zsh: permission
      denied` (exit 126); the README's `chmod +x` line made it run. Apple's Mac User Guide (mh40616), support article 102445 and the
      macOS Sequoia developer news (6 Aug 2024: Control-click no longer overrides Gatekeeper) agree with the README.
    - *Screenshot:* `files/UI-Tool-Screenshots/macos-open-anyway.png` (950x380, 54,934 bytes, SHA-256 `7c51a9b5…4328`), captured by
      `screencapture -l` from System Settings (owner-approved), cropped to the Security section (no name, account or path), EXIF/XMP
      removed; pinned in `test_plan3_boundaries.py`; the 15 earlier screenshots unchanged.
    - *README (`db7fd29`):* v0.8.2 is said to be unpublished (v0.8.1 the newest release); the macOS steps carry the observed wording,
      the shortened name in Settings, "within about an hour", that the launcher starts at once and the choice is remembered, and the
      linked screenshot; the `chmod` note names the real message and no longer blames the GitHub ZIP; the Mac FFmpeg size (about 0.05 GB
      download, 0.13 GB disk); a repair with missing or damaged kept package files asks before downloading (at most about 350 MB on a
      Mac, 500 MB on Windows) and changes nothing on a No; the eSpeak temporary link also follows a very long path. Checked natively and
      unchanged: 20 Mac voices from three engines; Kokoro 518,057,135 / 1,282,173,907 bytes and OmniVoice 3,514,204,377 / 4,488,570,845
      bytes from the app's own planner (about 0.5 / 1.3 and 3.5 / 4.5 GB); the base packages 196,527,688 bytes (about 0.2 GB).
    - *Gate:* focused `2026-11-29_081139_focused_0a59` **PASS** on `db7fd29` (22 scope items: `test_release_packaging.py`,
      `test_dependency_locks.py`, `test_config.py`, `test_application_source_boundary.py` and `test_verification_coverage.py` whole, the
      README nodes of `test_long_paths.py` and `test_epub_retirement.py`, the screenshot and version nodes of `test_plan3_boundaries.py`,
      the eight version pins; 406 passed, no skip, 72 s); quick `2026-11-29_081254_quick_a982` **PASS** (7.4 s). About 7 minutes of
      routine verification in all (direct, mutation and gate).
    - *Observed, not changed (owner):* the first-run window on a Mac still says the private Python environment and its packages are
      "about 2.5 GB" (`bootstrap.py`; about 0.2 GB since 5C/5D); a candidate folder is created 0700 (`mkdtemp`), so a promoted release
      folder is owner-only on POSIX; Translocation (README step 2) was not seen: a quarantined launcher outside Downloads ran in place.
    - *Owed on Windows (start of Phase 8):* `test_release_packaging.py` through the gate on Windows (the new occupant cases go through
      `os.rename` there; not run natively on Windows yet).

### 8 — Performance and native qualification readiness (Windows + macOS)

- **Prerequisites:** owner authorization per scenario (expensive/desktop/network); D-1 location; HOME-PC and HOME-MacOS sessions.
- **Work:** measured before/after on isolated copies: released v0.8.1 vs candidate on the same hardware/settings/cache states/engines/network; distinguish download vs local install vs native import time, physical disk, warm launch, repair, deferred engine install, dev workflow (quick/focused/changed timings vs the 1.5-2 h full baseline), artifact disk usage; repeat counts and variability; no invented percentage target. Then the acceptance matrix below. Expect materially reduced routine verification time and maintenance and faster setup/repair, with no material warm-launch/engine-throughput regression (Kokoro worker overhead is the main risk); otherwise explain the bottleneck and fix or seek explicit acceptance. Use HOME-PC and HOME-MacOS; transfer between machines via committed checkpoints and Handoff, with no unapproved external scratch (D-1 defines the approved exception, if any); do not substitute Windows simulation for macOS. Automate everything feasible; involve the owner only for subjective listening, actual OS consent/security dialogs or unavailable hardware. Keep baseline/current production safe.
- **Verify/exit:** acceptance matrix; exact commit, platform, engine versions and evidence recorded; if a machine or permission is missing, report BLOCKED and stop the readiness claim. Plan the final full preflight and authorization separately.
- **Record, Windows (Revision 20, 2026-11-29, HOME-PC: Windows 11 Pro 26300, RTX 5070 12 GB (capability 12.0), Smart App Control
  enforcing; `C:\ACT-Dev` fast-forwarded from `5f4898a` to the start `ce77787`; commit `3d21386`; agent-run, the owner's consent and
  security steps performed by the owner; not independently reviewed).** Evidence, ignored and kept: `C:\ACT-Dev\files\run-temp\p8ev\`
  (105 files, 1.36 MB: the disposable drivers, JSON and logs per scenario, GUI screenshots, the MP3s). Every scenario ran in a disposable
  root under `files/run-temp/` built from the candidate's committed files; the owner's checkout, environments, models, caches, audio,
  archives and earlier evidence were read only (models and caches copied after their hashes were checked, never hard-linked).
  - *Owed packaging regression:* focused `2026-11-29_083119_focused_5967` **PASS** on `ce77787` (`test_release_packaging.py` whole: 252
    passed, no skip, 128 s). The occupant cases (a folder, an empty folder, a file appearing during a build, at promotion and at the
    rename) and `rename_no_replace` ran natively through Windows' `os.rename`, all passing.
  - *First-run size correction (owner-approved; `3d21386`):* the welcome text now says "about 53.5 MB to download, about 196.5 MB once
    installed" on Windows and 51.1 MB / 196.5 MB on macOS (`bootstrap.welcome_text(base_packages_estimate())`). The download is summed
    from the root `uv.lock` by the existing lock reader (`engine_env.lock_download_bytes` with a read-only `BASE_KEY` that no engine step
    accepts); the installed size is the planner's one `BASE_PACKAGES_INSTALLED_BYTES`; an unreadable lock leaves the download out, never
    guessed. No second size table, no new fixed estimate. Tests: `test_dependency_locks.py` (both platforms against an independent walk
    of the lock, the read-only key, the unreadable lock), `test_optional_tts_setup.py` (a stand-in root lock), `test_sentence_data.py`
    (the rendered welcome text); a mutation check with a control (fixed text, unknown download, no base project: 3, 3 and 6 failures;
    control 26 passed). Gate: focused `2026-11-29_090031_focused_6c23` **FAIL**, kept (1 failed: `test_sentence_data` read the moved text
    from `run_with_gui`'s source; the test now reads the rendered text), then focused `2026-11-29_090148_focused_79ff` **PASS** (9 scope
    items, 429 passed, 74 policy-named skips, 48 s; `--status --require-current` reports it exact for `3d21386`). The changed-mode plan
    for this diff was INCOMPLETE (component regressions of setup and tts-audiobook over budget) and was not run; those regressions stay
    owed. The window was observed natively in the GUI journey below.
  - *Setup and launch against released v0.8.1* (three disposable copies of each Windows ZIP on this machine, set up headless with warm
    local inputs copied in: v0.8.1 its Python and wheels, the candidate uv, Python, the repair cache and NLTK): base setup 6.9-7.1 s plus
    stage 0 3.2 s, against 90.3-98.1 s; `.venv` 196.3 MB (3,489 files) against 2,490.5 MB; `--venv-check` 0.25-0.52 s on both; the base
    imports 0.36-0.38 s warm (0.64-0.66 s first) against 1.05-1.09 s (1.08-1.66 s); launch to the main window 1.33-1.34 s warm (1.69 s
    first) against 1.97-1.99 s (12.86 s first). No regression found in what was measured.
  - *Source ZIP through the GUI (owner-authorized):* Chrome downloaded the GitHub source ZIP of `3d21386` (29.9 MB, Zone.Identifier
    ZoneId=3); its members equal `git archive` of that commit after line-ending normalisation. Smart App Control refused the marked
    `setup_and_run.bat` outright (CodeIntegrity event 3118); after the owner unblocked the ZIP (the README's path) the extracted copy ran.
    Stage 0 asked and, on Yes, fetched uv and Python (about 62 MB, about 8 s); the first-run window showed the defaults (Kokoro ticked,
    the other choices unticked, the OmniVoice licence note) and the corrected size line; Cancel installed nothing and closed the window
    and console; after a relaunch, Begin with no voice set up the base with real downloads (53.5 MB plus 4.3 MB of NLTK data, 12 s); the
    app opened; a conversion with Kokoro chosen offered Install & Continue, reviewed and downloaded Kokoro (677.9 MB, about 110 s), proved
    it and produced the MP3. FFmpeg: the machine's existing WinGet FFmpeg 9.0.1 was found and verified (no FFmpeg download exercised).
  - *Persistent writes and folder uninstall:* snapshots before and after every run (PEP 514 and uninstall registry keys, the user
    PATH, user uv/pip/Python folders, the profile and `%TEMP%`'s top level): no registry, PATH or profile-folder change. One leftover:
    the Kokoro worker's phonemizer copies `espeak-ng.dll` (419 KB) into a new `%TEMP%\tmp*` folder per process and it survived the app's
    exit and the folder's deletion (**finding, Minor**, not changed); eleven such folders from earlier phases' runs (2026-11-28) were
    left untouched. Deleting the folder removed everything else.
  - *Qwen3 (owner-authorized, offline from a local cache):* root `files/run-temp/q8` with verified copies of the uv cache (93,818 files,
    9.25 GB) and the CustomVoice model (11 files, 4.52 GB). The production optional-setup worker route (plan, consent, install) built
    `.venv-engines/qwen3` from that cache (89 packages, nothing downloaded, 74.0 s with its start check). Model load 4.16 s on `cuda:0`
    (torch 2.10.0+cu128, CUDA 12.8, transformers 4.57.3, qwen-tts 0.1.1, Python 3.12.15; flash-attn absent, the manual PyTorch path).
    One synthetic sentence in Ryan through the production worker: 6.72 s of audio generated in 9.38 s, 16.3 s end to end, MP3 135,884
    bytes (24 kHz mono, `e0c4faec…ca2eb`, peak 8,507, not silent). Commit headroom 12.25 GB before, 3.91 GB lowest. Two earlier attempts
    did not publish because the stand-in root lacked the base setup's FFmpeg record (a driver gap, closed by running
    `ffmpeg_health.establish`; not a product failure). No quality claim.
  - *OmniVoice (owner-authorized: install, synthesis and repair; never concurrent with Qwen3):* root `files/run-temp/o8` (base set up
    offline; the model a verified copy, 3.3 GB, so the plan disclosed 0 bytes for it). Install through the worker route with consent:
    3,663,315,198 bytes downloaded (88 packages, no package cache by design), 407.2 s. Synthesis in Male 1 on CUDA fp16 (model 1.58 s,
    clone prompt 0.34 s, 6.74 s of audio in 1.21 s, 7.8 s end to end, MP3 136,364 bytes `7cce2137…ec6c`). One installed file
    (`omnivoice/__init__.py`) was then altered: the next synthesis stopped in 1.3 s with the repair instruction, the engine assessed
    broken, and the planner offered Repair with a 3.7 GB disclosure; the consented repair (399.0 s, a second full download: a
    consented-download repair, not a cached-resource recovery, because OmniVoice keeps no package cache) left it ready, and the same
    sentence gave a byte-identical MP3. This completes the native Windows repair 5B cancelled at 47 s. Commit headroom fell from 8.87 GB
    to 0.34 GB during the first synthesis (2.35 GB the second time); nothing failed.
  - *BLOCKED:* long paths off (two 80- and 100-character roots prepared with long paths on, `lp/`; the owner cancelled both UAC prompts
    for the setting and chose BLOCKED); a standard-user account (none on HOME-PC).
  - *Not run:* first-run installs of Chatterbox and Qwen3 from the window; Edge and Chatterbox native synthesis; Kokoro throughput
    against v0.8.1 (the plan's main engine-throughput risk); disk full, read-only folders and permissions; a concurrent second launch;
    the non-TTS tools natively; an official ZIP from a real release (none published); the full gate. Routine developer timings this
    phase: focused 48-128 s, quick about 12 s, against the 1.5-2 h full baseline; about 4.5 minutes of gate time in all.
  - *Heavyweight admission:* no authorized run needed the gate's heavyweight path (each native proof ran from a disposable driver on the
    production route, serialized by hand, under the engines' own locks), so the reduced 1A-2 stays unbuilt and GATE.md's interim rule
    stays in force.
  - *Downloads:* the source ZIP 29.9 MB; stage 0 about 62 MB; base 53.5 MB and NLTK 4.3 MB; Kokoro 677.9 MB; OmniVoice 3.66 GB twice;
    Qwen3 and model weights none. Nothing installed globally. Docker Desktop and WSL were stopped with the owner's permission before
    the Qwen3 run (memory headroom) and left stopped.
  - *Cleanup:* every disposable root removed (about 52 GB, Qwen3's 19.6 GB and OmniVoice's 14.2 GB included); free space on C: 99.0 GB
    afterwards; the evidence folder kept.
  - *Evidence matrix (Windows; macOS rows stay owed, Handoff):*

    | Matrix row | Earlier Windows evidence | Still valid? | Phase 8 Windows (`3d21386`; kind) | Remaining on Windows |
    |---|---|---|---|---|
    | Official release ZIP and GitHub source ZIP | Phase 7 pair (`c62d99a`) and source ZIP (`5859c86`), `--venv-check` only | Archive bytes changed; launch path unchanged | Candidate Windows ZIP set up headless 3x; source ZIP browser-downloaded, unblocked by the owner, set up with real downloads and used (real) | An official ZIP from a real release; a release ZIP double-clicked from Explorer |
    | First-run defaults, Skip, Cancel, all choices | Journeys on 87dd2bf (before Phases 4-7) | No | Defaults, the corrected size, Cancel, Begin with no voice (real, GUI) | Every-choice install from the window (Chatterbox, Qwen3) |
    | Deferred install and engine repair | 5C/5D function-level; 5B OmniVoice repair cancelled | Partly | Kokoro via the GUI's Install & Continue; Qwen3 offline and OmniVoice install and completed repair through the worker route (real) | Chatterbox deferred install; Qwen3/OmniVoice from the GUI itself |
    | Legacy v0.8.1 migration | Phase 6 rehearsal from a genuine v0.8.1 install; Phase 7 re-check | Yes | Reused | The consented re-download path (tests only) |
    | Deleted root `.venv` / engine env | 5C Kokoro offline rebuild; Phase 6 base rebuild after a move | Yes | Reused | Deleting the Chatterbox, Qwen3 or OmniVoice environment |
    | Damaged Python, dependency, native library, model, cache | 5A-5D and Phase 6 repairs; corrupt cache declined | Yes | OmniVoice damaged file: refused, assessed broken, consented repair, proved, identical output (real) | Damaged interpreter, native DLL, model file |
    | Offline complete/incomplete cache | Phase 6: rollback, decline, heal | Yes | Qwen3 built offline from a verified cache copy; the source ZIP's offline-first miss, then consented sync (real) | A consented download after an incomplete cache, natively |
    | Interrupt, cancel, competing launch | 5A-5D kills and Cancel; Phase 6 interrupt and lease | Yes | Reused; Cancel in the first-run window (real) | A truly concurrent second launch |
    | Relocation, spaces/Unicode, long paths | Phase 6 `Ä b` to `Ö c moved`; Phase 7 eSpeak non-ASCII | Yes | Long paths off BLOCKED (owner) | Long paths off (owner-run) |
    | Disk full, permissions, read-only, quarantine | none | - | Mark of the Web and Smart App Control: the marked launcher refused, the README's unblock path works (real) | Disk full, read-only folder, permissions |
    | Real engine and non-TTS regression | Kokoro/Chatterbox worker synthesis (5C/5D); Qwen3/OmniVoice CUDA probes | Kokoro: eSpeak commits since | Kokoro (GUI), Qwen3 and OmniVoice synthesis on CUDA (real; no quality claim) | Edge, Chatterbox; the non-TTS tools; Kokoro throughput against v0.8.1 |
    | No global installation / folder uninstall | Phase 4 audit | Partly | Audit across every run: no registry, PATH or profile change; the eSpeak temporary DLL finding (real) | Standard user (BLOCKED) |
    | Dev profile and package changes | Phase 4/5D/6 re-syncs; quick gates check five locks | Yes | Reused; every lock unchanged | - |
    | Release evidence and archives | Phase 7 (`c62d99a`; macOS `db7fd29`) | No | `3d21386` pair built (Windows `a3a7fa66…e97c`, macOS `5b2002d8…3c60`, 197 members; disposable) | The final candidate's pair at Phase 9 |

- **Record, macOS (Revision 21, 2026-11-29, HOME-MacOS: Apple M4 Pro, 24 GiB, macOS 27.0.1; the primary checkout fast-forwarded from
  `ce77787` to the start `0b19bea`, then to `65c022c`; agent-run, the owner at the Mac authorizing each scenario and answering one OS
  dialog; not independently reviewed).** Evidence, ignored and kept: `files/dev-work/p8m/ev/` (109 MB: drivers, gate runs, JSON per
  scenario, screenshots, the journey MP3). Every scenario ran in disposable roots under `files/run-temp/p8m/` (removed afterwards, 26 GB
  logical) built from committed files or genuine ZIPs; local inputs were APFS clones (`cp -c`) of verified copies, never hard links;
  scripted setup ran under `sandbox-exec` with outbound network denied unless a real download was the point. The owner's checkout,
  `.venv`, models, caches, audio, `dist/` and uncommitted work: 155,520 entries identical by SHA-256, mode and time before and after.
  - *Owed size-correction regression:* focused `2026-11-29_114735_focused_1686` **FAIL**, kept (238 passed, 5 failed, 81 errors: all 47
    failing functions inside the 48 `test_optional_tts_setup.py` functions documented as Mac test debt at 5C/5D -- a fixture that
    clones the base Python into the pre-Phase-4 legacy folder, and `msvcrt`); with those functions left out by name, focused
    `2026-11-29_114936_focused_000f` **PASS** (96 scope items, 237 passed, 2 policy-named skips) and quick `2026-11-29_114957_quick_a79f`
    **PASS** on `0b19bea`. Natively the darwin root lock sums 28 artifacts (`macosx_11_0_arm64` and `any` wheels only) to 51,139,633
    bytes, the installed set equals the lock plus the dev group, and `engine_env.BASE_KEY` is refused by `env_dir`, `env_python`,
    `check` and `definition`. The real window showed "about 51.1 MB to download, about 196.5 MB once installed" (an estimate of the
    packages; the measured `.venv` is 172 MB).
  - *Planning-review findings (owner-authorized; `65c022c`):* **A** -- confirmed natively on macOS: a Kokoro worker ended by Cancel
    (idle or mid-chunk) or by the app exiting with it warm left two `tmp*/libespeak-ng.dylib` copies (504,168 bytes each) and torch's
    `_remote_module_non_scriptable.py`; an orderly release left nothing (phonemizer-fork 3.3.2 removes its copy through
    `weakref.finalize` only at a normal exit; Windows removes it only `atexit`, and a Job Object kill gives neither). Correction: the
    host gives each worker a temporary folder of its own (`act-<engine>-worker-temp-*` in the app's temp folder, named in `TMPDIR`,
    `TEMP` and `TMP`) and removes that folder alone once the worker is confirmed ended; the launcher's teardown releases a warm worker
    (an exit request, then its end) before the containment's shutdown; the installation's eSpeak fallback link stays in the app's temp
    folder (`ACT_APP_TEMP_DIR`). Tests: five new in `test_local_engine_worker.py` (Cancel, kill, close, worker reuse, the fallback link,
    the app's orderly end; an unrelated `tmp*` folder survives), a mutation check with a control (four mutations caught). Native, real
    Kokoro, before/after: five scenarios left 2 copies per ended worker before, nothing after; in the GUI journey the warm worker's
    folder held both copies and was gone 2 s after the app quit. **B** -- README: with Smart App Control on, Windows may refuse the
    marked launcher outright, with no prompt; removing the download mark does not override Smart App Control (pinned in
    `test_release_packaging.py`). **C** -- the window says the figures are "the packages alone" and names (without sizing) the Python,
    the package tool, the repair copy and the audio tools; it fits the window natively. Gate on `65c022c`: focused
    `2026-11-29_120633_focused_0a52` **FAIL**, kept (1 failure: a test pinned the bare word "release" in `launcher.py`, now an exact
    import check proved by three planted imports; 7 errors: the same fixture debt in three `test_normal_exit_group_retirement.py`
    functions, identical on pristine `0b19bea`); focused `2026-11-29_121300_focused_e81a` **PASS** (17 modules and 22 functions, 39 scope
    items, 677 passed, 22 policy-named skips) and quick `2026-11-29_121747_quick_5287` **PASS**. `test_macos_p2_kokoro_real.py` was
    withheld by the gate (declared real-engine) and proved instead by the native drivers; the changed-mode plan was INCOMPLETE (four
    sources over the 40-module budget) and was not run.
  - *Setup and launch against released v0.8.1* (the genuine `AudiobookTool-MacOS-v0.8.1.zip`, 12,680,618 bytes, SHA-256 equal to the
    release's `016af73e…a3b1`, and the candidate's own macOS ZIP of `65c022c`, `ce18edcb…2e1e`; three `ditto` extractions each, the same
    local Python archive for both stage 0s, v0.8.1's verified wheel store, the candidate's uv cache; network denied): stage 0
    1.48-1.83 s against 1.93-1.95 s; base setup **56.6-60.0 s against 7.9-8.2 s**; `.venv` **1,478.3 MB (53,433 files) against 172.3 MB
    (3,454 files)**; one more copy cost about 1.74 GB of free space against about 0.20 GB (the candidate's `.venv` largely APFS clones of
    its cache); `--venv-check` 1.41-1.48 s against 1.39-1.40 s; required base imports 2.96-4.60 s (v0.8.1's list includes `chatterbox`,
    installed in its Mac base) against 0.21-0.35 s, the six common modules about 0.83 s against 0.21 s warm; launch to the application
    window, first 10.2/16.4/12.9 s against 1.6-1.9 s, warm 2.15-2.19 s against 1.36-1.42 s. No regression in what was measured.
  - *Kokoro throughput against v0.8.1* (the same 2,535-character synthetic text, `af_heart`, speed 1.0, CPU float32 on both; three
    alternating rounds, each a new process converting the text four times through `kokoro_file_to_mp3`; 145.7 s of audio each): cold
    file 13.2-15.9 s against 12.7-16.3 s (worker load 3.7-6.4 s against 3.3-4.7 s); warm RTF mean 0.0648 (0.0625-0.0685) against 0.0653
    (0.0629-0.0719), +0.8 %, inside the spread. A seeded request gives sample-identical PCM on both versions (3,505,200 float32 samples,
    `d9acd675…`); production requests are unseeded, so files differ run to run on both. No material regression; no perceptual or
    long-form claim.
  - *GUI journey (owner-authorized, real downloads, agent-driven clicks, agent-observed):* a fresh `ditto` extraction of the candidate's
    release ZIP with only the verified Kokoro model and the spaCy wheel cloned in. Stage 0 asked and fetched uv and Python; the first-run
    window: Kokoro ticked, OmniVoice unticked with its licence note, Qwen3 and Chatterbox not offered, the corrected text unclipped;
    Cancel installed nothing (no `.venv`, an empty cache); Begin with no voice installed the base (28 packages, 1.4 s), its own FFmpeg
    9.0.1 (the machine's Homebrew FFmpeg was not used; signature and architecture checked) and the NLTK data, and opened the app within
    12 s; a Kokoro voice offered Install & Continue, whose review said 173.3 MB to download, 950.2 MB on disk, the model 0 bytes;
    installed, proved, Continue, and the conversion published a 54.0 s MP3 (24 kHz mono, mean -26.3 dB) 16 s later. Fresh sizes: `.venv`
    172 MB, repair cache 141 MB, uv and Python 124 MB, FFmpeg 126 MB, Kokoro environment 978 MB.
  - *Persistent writes and folder uninstall:* snapshots of `~/Library` (Application Support, Caches, Preferences, Saved Application
    State, Python, Logs), `~/.cache`, `~/.local`, `~/.config`, the shell profiles and `$TMPDIR` before the journey, after it and after
    deleting the copy's folder (2.5 GB, no link out of it): no ACT write outside the folder; only system daemons' files and the Open
    panel's recents (from the Add Files dialog) changed. Outside the folder the app keeps only two small roots in `$TMPDIR` by design,
    `act-tts/` and `ACT-permits-<uid>/` (empty after an orderly end; finding, Minor). Earlier phases' test runs left 179 permit folders,
    15 `act-tts` workspaces and gate scratch there (untouched).
  - *Further native rows (owner-authorized):* a concurrent second launch of one copy opened a second, independent window (both healthy,
    no repair; engine use stays serialized by the runtime locks); a read-only copy failed safely with an unhandled `PermissionError`
    traceback from the session log (finding, Minor, unchanged since v0.8.1); a 260 MB disk image filled during base setup: the sync
    failed cleanly, no receipt was written, and after the image was enlarged the next launch repaired offline first, asked before
    downloading (the owner answered Yes on a dialog that had opened on another desktop), fetched only the 4 missing packages and
    launched. Image detached and deleted; the host disk was never filled.
  - *Reused:* OmniVoice on MPS (5A/5B: install, float32 load, synthesis, a damaged file refused and a consented-download repair with 19
    package downloads, proved again; since then only the retired package list and lock-read sizes changed, checked in Phase 7; owner
    decision); Edge synthesis (5C/5D `edge-smoke.mp3`; the Edge route unchanged since `e8f0f02`); Gatekeeper, quarantine and the source
    ZIP (Phase 7, no launcher change since); migration and relocation (Phase 6).
  - *Downloads:* the v0.8.1 ZIP 12.7 MB; the journey's uv and Python (about 40 MB), base 51 MB, NLTK 4.3 MB, FFmpeg about 54 MB and
    Kokoro 173.3 MB; the disk-full scenario's partial base, 4 packages and FFmpeg again (about 0.1 GB); about 0.46 GB in all; no model
    weights. Routine verification about 13 minutes in all (gate runs 641 s plus direct runs).
  - *Evidence matrix (macOS; the Windows table above is unchanged):*

    | Matrix row | Earlier macOS evidence | Still valid? | Phase 8 macOS (`65c022c`; kind) | Remaining on macOS |
    |---|---|---|---|---|
    | Official release ZIP and GitHub source ZIP | Phase 7 (`db7fd29`): Archive Utility and `ditto`, quarantine, Open Anyway, source ZIP | Yes (no launcher change) | Candidate ZIP extracted 4x, set up and launched; v0.8.1's genuine ZIP 3x (real) | An official ZIP from a real release (Phase 9) |
    | First-run defaults, Skip, Cancel, all choices | 5A/5B launch (owner-supervised) | Partly | Defaults, the corrected text, Cancel, Begin with no voice (real, GUI) | OmniVoice ticked from the window |
    | Deferred install and engine repair | 5C Kokoro and 5A/5B OmniVoice repair | Yes | Kokoro through Install & Continue with a real download, proved, conversion (real, GUI) | - |
    | Legacy v0.8.1 migration | Phase 6 rehearsal | Yes | Reused | - |
    | Deleted root `.venv` / engine env | 5C, Phase 6 | Yes | Reused; the disk-full copy rebuilt from a failed base (real) | - |
    | Damaged Python, dependency, native library, model, cache | 5A/5B, Phase 6 | Yes | Reused | - |
    | Offline complete/incomplete cache | Phase 6 | Yes | Every copy offline from verified local inputs; an incomplete cache after disk full: offline first, then consent (real) | - |
    | Interrupt, cancel, competing launch | 5A-5D, P5-I | Yes | Concurrent second launch (two independent windows); Cancel in the first-run window (real) | - |
    | Relocation, spaces/Unicode, long paths | Phase 6 `Ä b` | Yes | Long paths N/A | - |
    | Disk full, permissions, read-only, quarantine | Phase 7 quarantine | Yes | Disk full on a disk image (safe, recovered); a read-only copy (safe, raw traceback: Minor) (real) | - |
    | Real engine and non-TTS regression | 5A/5B OmniVoice MPS; 5C/5D Kokoro, Edge | Yes | Kokoro synthesis and throughput against v0.8.1 (real) | The non-TTS tools natively (Phase 9 journeys) |
    | No global installation / folder uninstall | Phase 4 audit | Partly | Audit and uninstall: no ACT write outside the folder but two small `$TMPDIR` roots (real) | A standard user (none on HOME-MacOS) |
    | Dev profile and package changes | Phase 4-6 | Yes | Reused; the dev sync of the gate clone offline | - |
    | Release evidence and archives | Phase 7 (`db7fd29`) | No | `65c022c` pair built (Windows `cc927495…72a0`, macOS `ce18edcb…2e1e`; disposable) | The final candidate's pair (Phase 9) |

  - *Owed after the macOS part:* on Windows, a short native regression of `65c022c` (the focused selection of `e81a` with its Windows
    bodies; Kokoro Cancel and the app's close leaving no `%TEMP%\tmp*\espeak-ng.dll`; Kokoro from a non-ASCII folder with the fallback
    link still in `%TEMP%`), plus the Windows rows still NOT RUN or BLOCKED in the table above; on both platforms the component
    regressions the changed-mode plan named (over budget), the non-TTS tools natively and the full gate (Phase 9).
- **Record, Windows follow-up (Revision 22, 2026-11-29, HOME-PC as above; `C:\ACT-Dev` fast-forwarded to the start `42a9859`; commits
  `6fd54b7`, `9f26032`, `86ebf7d`; agent-run under the owner's eight explicit authorizations (Decisions 2026-11-29 Phase 8 Windows
  follow-up), not independently reviewed).** Evidence, ignored and kept: `C:\ACT-Dev\files\run-temp\p8w\` (101 MB, most of it the
  benchmark's MP3s and the gzipped integrity snapshots: the drivers, JSON and logs per scenario, screenshots, the mutation results). Every
  scenario ran in disposable roots under `files/run-temp/w8/` and `lp8/` (removed afterwards, about 44 GB), each extracted from a
  candidate ZIP that `release.py build` made from the commit's Git blobs into a disposable dist (Windows `cc927495…72a0` for `42a9859`,
  `5ad3fa64…de5c` for `9f26032`, `220192c4…2ce8` for `86ebf7d`), or from the genuine v0.8.1 Windows ZIP (read from the owner's
  `dist/`, `3f5d377a…91ba1`, the published asset's hash). Local inputs (uv and its Python archive, the package cache, NLTK, the spaCy
  wheel) were copied, never hard-linked, and the environments were built offline from them (uv checks every package against the
  lock's hashes, the app its RECORD); the Kokoro and Chatterbox model copies were checked file by file against their start hashes and
  for hard links.
  Protected resources were snapshotted before and after (the owner's checkout with every entry's size and time and its Git status,
  `dist/` and `SHA256SUMS.txt` and both local-engine models by SHA-256, `C:\t\` and `%TEMP%\act-gate` top levels, the eleven
  historical `%TEMP%\tmp*` eSpeak folders with their files, the copy sources): identical, apart from this session's own gate scratch,
  which was removed.
  - *Owed regression of `65c022c`:* the `e81a` selector file is local to HOME-MacOS and was not available here, so the selection was
    reconstructed from the Handoff's checklist as 18 whole modules (`test_local_engine_worker.py`, `test_normal_exit_group_retirement.py`,
    `test_synthesis_worker_group_retirement.py`, `test_tts_worker_concurrency.py`, `test_worker_limits.py`, `test_cancel_semantics.py`,
    `test_espeak_data.py`, `test_long_paths.py`, `test_dependency_locks.py`, `test_first_run_contract.py`,
    `test_first_run_wrap_margin.py`, `test_bootstrap_setup_dialog_fit.py`, `test_sentence_data.py`, `test_release_packaging.py`,
    `test_launcher_smoke.py`, `test_close_stops_media_children.py`, `test_verification_coverage.py`,
    `test_application_source_boundary.py`): worker lifecycle, Windows cancellation and retirement, normal-exit group retirement,
    the eSpeak path and fallback, the first-run size disclosure, the README's security contracts, the packaging import boundary.
    Focused `2026-11-29_135330_focused_70a1` **PASS** on `42a9859` (1,016 collected, 915 passed, 101 policy-named skips, 254 s; the
    four `test_windows_*` bodies of `test_local_engine_worker.py` ran). Differences from `e81a`, as far as they can be stated without
    its file: whole modules here where the Mac named 22 functions; no macOS exclusion carried (the three
    `test_normal_exit_group_retirement.py` functions the Mac left out ran and skipped by policy as POSIX-only); the Mac's exact module
    list could not be compared. Quick `2026-11-29_151038_quick_3dce` **PASS** on `86ebf7d` (9 s; the five uv projects' locks check).
  - *Owner-approved corrections (`6fd54b7`; inventory mapping `9f26032`):* **A** -- an app folder that cannot be written to: the
    launcher's session log is its first write there, and its `EACCES`/`EPERM`/`EROFS` now ends the launch with one dialog and the same
    words on stderr (the folder, why the app needs it, "move the whole app folder to a place you can write to", the system's own reason)
    and exit 1; any other failure is raised as before; `bootstrap.launch_gui` makes the log folder inside its `try` and names the launch
    log only when it exists. **B** -- the first-run Cancel: the `.bat` said "Nothing was installed" though stage 0's Python was already
    in the folder; the `.command` had no branch for exit 2 and printed the failure text with a log folder that did not exist. Both now
    say the app and its voices were not installed and the app's own Python stays for next time, and name no log folder; the exit
    statuses are unchanged (`.bat` 0, `.command` 2). **C** -- the README's uninstall line names the empty `act-tts` (and, on a Mac,
    `ACT-permits-<uid>`) folders; no removal machinery. **D** -- the Smart App Control wording of `65c022c` is unchanged; the owner has
    not yet recorded acceptance. Tests: `test_launcher_smoke.py`, `test_launch_crash_detection.py`, `test_bootstrap_setup_cancel.py`;
    mutation check with a control (five mutants caught: 7, 1, 1, 3 and 1 failures; control 80 passed). Gate: focused
    `2026-11-29_141309_focused_8c0d` **FAIL**, kept (1,102 passed; the inventory test found the new dialog an unmapped surface), focused
    `2026-11-29_141703_focused_071d` **PASS** on `9f26032` (20 scope items, 1,103 passed, no skip, 187 s). Native, before (`42a9859`)
    and after (`86ebf7d`): a copy denied writes for the user by one inherited deny entry (write data, append, write attributes and
    extended attributes, delete child; removed afterwards) -- before, the window died with a `PermissionError` traceback in its launch
    output and the console named a launch log the folder could not hold; after, the dialog above (screenshot) and exit 1. Cancel in the
    real first-run window: before "Setup cancelled. Nothing was installed."; after the three truthful lines.
  - *The worker's temporary folder on Windows (finding, corrected; `86ebf7d`):* with `9f26032` a Kokoro Cancel mid-chunk ended the
    worker's three processes at once, but its `act-kokoro-worker-temp-*` folder stayed with four `tmp*\espeak-ng.dll` copies (Windows'
    phonemizer makes four per worker, the Mac two); warm conversions and the app's close removed theirs. Cause, established before any
    change: the venv's `python.exe` is a launcher whose interpreter child sits in the same Job Object; after `TerminateJobObject` the job
    already reported no active process while the interpreter's handle was not yet signalled, its DLLs still mapped, so the host's removal
    ran too early and failed. Correction: the host opens every member process of the worker's job (`ProcessJob.member_handles`, from
    the job's process list, each checked to be in the job) before terminating it, then waits for each within the reap bound
    (`qwen3_process.wait_members_ended`); the folder is removed only when every member is confirmed ended and is otherwise kept and
    noted (`temp-kept`), never reported removed; macOS (process groups) is unchanged. Tests: the stub worker now loads a real DLL copy
    from its temporary folder on Windows, so a premature removal fails there (the existing temporary-folder tests failed 3 of 3 runs
    before the correction and passed 5 of 5 after); three new cases (all ended, none recorded, one still ending); mutation check with a control (no
    member wait: 3 failures; removal regardless: 1; control 42 passed). Gate: focused `2026-11-29_145901_focused_92f5` **PASS** on
    `86ebf7d` (16 modules: the worker, Qwen3-process, cancellation, retirement, concurrency, Kokoro and Chatterbox pipeline, coverage
    and source-boundary modules; 795 collected, 694 passed, 101 policy-named skips, 191 s). The rest of the changed-mode plan (37 modules
    named; two sources over budget) stays with Phase 9.
  - *Native worker proof after the correction* (`86ebf7d`, real Kokoro `af_heart` on CPU, the production conversion function, an
    unrelated sentinel folder planted in `%TEMP%`): Cancel 3.0 s into a long chunk ended the conversion 0.11 s later; the launcher,
    its interpreter and their console host were gone, no process held `espeak-ng.dll`, the worker's folder (four copies during the chunk)
    was removed. Two warm conversions (420 and 380 characters) ran in one worker (one start, the same folder; 8.1 s with a 4.6 s cold
    load, then 2.9 s) and published their MP3s; the app's close took 0.42 s and left nothing. In every run: no new `%TEMP%\tmp*` folder
    with `espeak-ng.dll`, the eleven historical ones unchanged, the sentinel kept, no `act-kokoro-worker-temp-*` left (only the folder
    from the pre-correction Cancel, removed by hand after the proof). The same from a copy in `files/run-temp/w8/Ä ñ 文` (base set up
    offline in 7.0 s, Kokoro built offline in 48 s): Cancel ended 0.08 s after the request, warm reuse and close as above, and the
    installation's eSpeak fallback link is `%TEMP%\act-espeak-ng-0c78dc5748\espeak-ng-data`, a junction to that copy's own
    `espeak-ng-data` (made by the worker when absent, reused when present). Chatterbox (the verified model copied, 2.99 GB; its
    environment built offline in 55 s): Cancel 3.0 s into a chunk ended 0.12 s later, its worker folder removed; two warm conversions
    (50.4 s cold, 31.9 s warm) and a 0.74 s close removed it too; Chatterbox makes no eSpeak copy. In a GUI journey from the
    `86ebf7d` copy a Kokoro conversion published its MP3 in 7.2 s, the warm worker's folder held its four copies, and closing the window
    ended every process of the copy within 0.78 s and removed the folder. A driver that calls the conversion outside the app's work
    area also leaves the host's empty `act-<engine>-worker-*` scratch folder when it exits without the host's orderly close (four,
    this session's, removed); the app's conversions use their work area and its close calls that orderly close.
  - *Kokoro throughput against released v0.8.1* (the genuine ZIP set up offline, 76.2 s, `.venv` 2.49 GB; the `86ebf7d` copy; the same
    2,531-character synthetic text, `af_heart`, speed 1.0, CPU float32; three alternating rounds, each a new process converting the text
    four times; 142.2 s of audio per file; no model download): cold file 23.6-25.0 s against 23.3-25.5 s (load 5.2-5.7 s in-process
    against 4.7-6.4 s in the worker); warm RTF mean **0.0839 (0.0823-0.0849) against 0.0838 (0.0827-0.0850)**, inside the spread. No
    regression from the worker on Windows; no quality or long-form claim.
  - *Further native rows (owner-authorized, disposable copies):* a concurrent second launch of one copy opened a second, independent
    window (both healthy; engine use stays serialized by the runtime locks); an output folder the user could not write to gave the
    dialog "the folder for this tool could not be created: <path>" and wrote nothing (observation: terse, lower-case wording; not
    changed); with the machine's WinGet FFmpeg removed from that copy's `PATH`, base setup found no usable FFmpeg and downloaded the app's
    own verified build (`ffmpeg-9.0.1-full_build.zip`, about 239 MB, 35 s) into the copy, nothing outside it.
  - *BLOCKED:* long paths off. Three roots were prepared with long paths on (80, 85 and 100 characters, against the app's 87 and 123
    limits) and an owner-supervised supervisor script that records the original `LongPathsEnabled`, sets 0, waits while the three launches
    run and restores the exact value in a `finally` block; the UAC prompt was cancelled (14:56), the supervisor never ran, an abort file was written
    and `LongPathsEnabled` is 1, as before. A standard-user account: none (creating one is not authorized).
  - *Not run:* Edge synthesis (network not authorized for it); first-run installs of Chatterbox and Qwen3 from the window; disk full;
    the non-TTS tools natively; Qwen3 and OmniVoice (not repeated, by instruction); the full gate. Routine verification: about 13.6
    minutes of gate time (`70a1`, `8c0d`, `071d`, `92f5`, `3dce`) plus about 3 minutes of direct and mutation runs -- above the 10-15
    minute aim, because the worker finding needed its own correction and focused run.
  - *Findings and observations (not changed):* in the folder named `Ä ñ 文` uv 0.13.10 reported "Bytecode compiled 1268 files" in
    0.18 s (0.94 s in an ASCII folder), but after the runs the base `.venv` held 448 `.pyc` files against 1,268 in the ASCII copy, and
    the Kokoro environment 3,450 against 12,220: uv's install-time bytecode was not kept there (Minor; cause not established; the app
    ran, Python compiling what it imports). The output-folder wording above. Windows' Kokoro worker makes four eSpeak copies.
  - *Downloads:* FFmpeg about 239 MB (authorized); nothing else -- no model weights, no packages, no tools.
  - *Evidence matrix (Windows follow-up; it updates the Windows table above, whose other cells stand):*

    | Matrix row | Phase 8 Windows (`3d21386`) | Follow-up (`86ebf7d` unless named; kind) | Remaining on Windows |
    |---|---|---|---|
    | Official release ZIP and GitHub source ZIP | Candidate ZIP headless 3x; the source ZIP through the GUI | Candidate ZIPs of `42a9859`, `9f26032` and `86ebf7d` built from Git blobs; 11 disposable copies extracted from them; the genuine v0.8.1 ZIP (real) | An official ZIP from a real release |
    | First-run defaults, Skip, Cancel, all choices | Defaults, Cancel, Begin with no voice | Cancel before and after its wording correction (real, GUI) | Every-choice install from the window (Chatterbox, Qwen3) |
    | Deferred install and engine repair | Kokoro via the GUI; Qwen3, OmniVoice | Kokoro and Chatterbox environments built offline through the production rebuild; FFmpeg absent: the app's own build downloaded and verified (real) | Chatterbox deferred install from the GUI |
    | Interrupt, cancel, competing launch | Reused; first-run Cancel | Kokoro and Chatterbox Cancel mid-chunk with every worker process confirmed ended and the folder removed; a concurrent second launch (real) | - |
    | Relocation, spaces/Unicode, long paths | Long paths off BLOCKED | Kokoro from `Ä ñ 文`, fallback link in `%TEMP%` (real); long paths off BLOCKED again (UAC not approved) | Long paths off (owner) |
    | Disk full, permissions, read-only, quarantine | Mark of the Web and Smart App Control | A read-only app folder (traceback before, plain dialog after); an unwritable output folder (dialog, nothing written) (real) | Disk full |
    | Real engine and non-TTS regression | Kokoro (GUI), Qwen3, OmniVoice | Kokoro throughput equal to v0.8.1; Chatterbox synthesis (real; no quality claim) | Edge; the non-TTS tools |
    | No global installation / folder uninstall | Audit; the eSpeak finding | No new `%TEMP%\tmp*` eSpeak copy in any run; worker folders removed; the README names the two empty roots (real) | A standard user (BLOCKED) |
    | Release evidence and archives | `3d21386` pair (disposable) | Three disposable pairs (above) | The final candidate's pair (Phase 9) |

  - *Phase 8 exit status:* done on both platforms for every scenario that could run, except a short native macOS regression of
    `6fd54b7` (the `.command`'s Cancel branch and the read-only dialog on a Mac; `86ebf7d` changes Windows-only paths) and the owner's
    items: long paths off and a standard user (BLOCKED), acceptance of the Smart App Control wording. Transferred to Phase 9's final
    qualification: the component regressions over the changed-mode budget, Edge, the non-TTS tools natively, disk full on Windows, an
    official release ZIP, and the full gate. Not release-ready.

- **Record, final macOS regression (Revision 23, 2026-11-29, HOME-MacOS: Apple M4 Pro, macOS 27.0.1; the primary checkout
  fast-forwarded from `42a9859` to the start `6c6d0a5`, the owner's uncommitted work identical; commit `2c46e45`; agent-run, the owner
  authorizing the desktop steps, at the Mac; not independently reviewed).** Evidence, ignored and kept: `files/dev-work/p8f/ev/`.
  Disposable work under `files/run-temp/p8f/` (a gate clone with its own offline dev environment; installations extracted from the
  commit's committed bytes with `git archive`, no release packaging; local inputs APFS clones, no hard link), removed afterwards.
  - *Gate on `6c6d0a5`:* the exact Handoff selection, focused `2026-11-29_154026_focused_df8a` **FAIL**, kept (174 collected, 155
    passed, 0 failed, 19 skipped; the `skips` check refused 10 of them). Nine skips are policy-named (`windows-design-shell` 5,
    `local-engine-windows-only` 4). The other 10 are `test_launch_crash_detection.py`'s fresh-windows qualification ids (7 functions
    behind one fixture of `10a2fc4`, 2026-11-18, no darwin rule): historical; the module run alone on `42a9859` skips the same 10.
    With that module named by its 18 other functions, focused `2026-11-29_154335_focused_8571` **PASS** (22 scope items, 155 passed,
    9 policy-named skips) and quick `2026-11-29_154429_quick_72bc` **PASS**. Skip policy unchanged.
  - *First-run Cancel (real `.command`, real window, agent-clicked):* in a pseudo-terminal with outbound network denied, and again
    through `open` into Terminal.app: "Setup cancelled. The app and its voices were not installed." / "The app's own Python, prepared
    in the step before, stays in this folder for next time." / "Double-click this file again whenever you are ready to set the app
    up." Exit status **2**; no failure text, no log folder named, no `.venv`, `.venv-engines` or `files/runtime-data/logs`; only
    stage 0's Python (kept), an empty model-cache folder and compiled bytecode; no process left.
  - *Read-only installation (`chmod -R a-w` on a disposable set-up copy):* the `.command` printed the new words, no traceback, no log
    path; the Aqua alert said the folder, why, "move the whole app folder to a place you can write to, for example your Desktop or
    Documents folder" and "Permission denied". **Defect (confirmed by the owner's eyes):** the alert's left edge was at x = -155 on a
    1512-point screen, hiding the start of every line. Cause, established by four probe variants: `_show_startup_error` passed
    `parent=` a withdrawn, never-placed 200x200 Tk root, and Aqua centres a parented alert on its parent. **Correction (`2c46e45`):**
    no `parent` on macOS (Tk centres it on the screen); Windows keeps the call proved there. Test first (the darwin case failed, the
    win32 control passed), its coverage entry and stamp. Gate on `2c46e45`: focused `2026-11-29_155203_focused_59a8` **FAIL**, kept
    (156 passed, 1 failed: `test_library_output_never_reaches_the_protocol`, a pre-existing race of 2026-11-16 -- it reads the
    worker's stderr before the separate stderr reader need have run; 40 of 40 isolated passes, and a temporary delay in that reader
    alone reproduces the failure), then the same selection focused `2026-11-29_155649_focused_61dd` **PASS** (157 passed, 9
    policy-named skips) and quick `2026-11-29_155257_quick_04db` **PASS**. The changed-mode plan for `2c46e45` is INCOMPLETE
    (`launcher.py` over the 40-module budget; 208 selectors) and was not run.
    Natively after it, on a fresh read-only copy: the alert at x = 496 (centred), **whole and centred by the owner's observation**,
    who clicked OK; the window process exit status **1**; no traceback; no write inside the copy (46,563 entries identical). Through
    `open`, the alert is centred too (agent-observed). Both read-only copies' recorded modes were restored (0 mismatches, symlink modes included),
    and the first then launched normally, wrote its session log and quit by exact pid.
  - *Observed, not changed (owner decisions):* (a) the launch watches the window for 1.5 s, so with the alert still open the
    `.command` exits **0** and its Terminal window closes; no message claims success, the alert carries the truth, but the launcher's
    status does not. Before `6fd54b7` a Mac's Terminal stayed open saying the window did not start. (b) The download-consent question
    `_ask_download_consent` (`scripts/shared/bootstrap.py`, since `7a45222`) builds its dialog the same parented way: probably off
    screen on a Mac too; not measured, not changed.
  - *Integrity:* protected resources (162,300 entries: the checkout's `.venv`, `files/runtime-data`, `files/bin`, `files/temp`,
    `files/output`, earlier evidence, `files/run-temp/`, `dist/`, the owner's untracked files) compared before and after (Handoff).
  - *Downloads:* none. *Verification:* about 4 minutes of gate time (seven runs, 229 s, plus the closeout quick `2026-11-29_161149_quick_5e08` PASS) plus short direct
    classification, RED/GREEN and race runs. *Capabilities:* shell, file and question tools; the verification, systematic-debugging
    and test-driven-development skills; `sandbox-exec`, `osascript`, window-only `screencapture`; no MCP server or subagent.
- **Carried to Phase 9: independent Codex review finding (planning review of `86ebf7d`; Windows only; not changed, not examined from
  a Mac).** `ProcessJob.member_handles()` (`scripts/tts/qwen3_process.py:158-184`) may return an empty or incomplete list: a failed
  job query returns `[]` (:163, :172), a failed `OpenProcess` is skipped as "already gone" (:176-178) and unconfirmed membership drops
  the process (:180-183). `WorkerHost._end_job` (`scripts/tts/local_engine_host.py:640-658`, which also suppresses `OSError` and
  `AttributeError` around the call) records an empty list as `None`, and `_retired` (:679) removes the temporary folder whenever
  `act_members_ended` is not `False`; a partial list that ends in time records `True`. So incomplete enumeration can permit removal
  (`_remove_temp`, :353, errors ignored) without complete termination evidence. Membership changing between the enumeration (:643) and
  `job.terminate()` (:645) also needs review. The native Windows successes recorded above stand for what they observed. **Required
  follow-up:** bounded verification of complete membership evidence, conservative retention on uncertainty, and a native Windows
  regression if a fix is made.
- **Phase 8 status now (supersedes the "Remaining" and "NOT RUN" cells of the earlier tables and lists, which stay as history):**

  | Matrix row | Windows | macOS | Still unproved |
  |---|---|---|---|
  | Official release ZIP and source ZIP | Candidate ZIPs from Git blobs; source ZIP through the GUI | Candidate ZIP and source ZIP, quarantine, Open Anyway | The final candidate's ZIPs before publication; the public downloads only after an authorized publication |
  | First-run defaults, Skip, Cancel, choices | Defaults, Cancel, Begin with no voice | Same; Cancel re-proved (this record) | Chatterbox and Qwen3 installed from the window (Windows); OmniVoice ticked from the window (Mac) |
  | Deferred install and engine repair | Kokoro (GUI); Qwen3, OmniVoice (worker route); FFmpeg download | Kokoro (GUI); 5C and OmniVoice repairs | Chatterbox, Qwen3, OmniVoice deferred install from the GUI (Windows) |
  | Legacy v0.8.1 migration | Phase 6 rehearsal | Phase 6 | A consented re-download natively |
  | Deleted environments | Kokoro, base | Kokoro, base | Deleting the Chatterbox, Qwen3 or OmniVoice environment |
  | Damaged installation or cache | OmniVoice damaged file | 5A/5B, Phase 6 | A damaged interpreter, native library or model file (Windows) |
  | Offline complete and incomplete cache | Complete cache offline | Complete and incomplete (disk full) | A consented download after an incomplete cache (Windows) |
  | Interrupt, cancel, competing launch | Done, concurrent launch included | Done, concurrent launch included | - |
  | Relocation, Unicode, long paths | `Ä ñ 文` Kokoro | Phase 6 | Long paths off (**BLOCKED**, owner); the non-ASCII bytecode observation |
  | Disk full, permissions, read-only, quarantine | Read-only, unwritable output, Mark of the Web | Disk full, read-only, quarantine | Disk full (Windows) |
  | Real engines and non-TTS tools | Kokoro, Chatterbox, Qwen3, OmniVoice; Kokoro throughput equal to v0.8.1 | Kokoro and throughput, OmniVoice, Edge (5C/5D) | Edge (Windows; Mac only reused); the non-TTS tools natively (both) |
  | No global installation, folder uninstall | Audit | Audit | A standard user (**BLOCKED** on Windows; none on the Mac either) |
  | Release evidence and archives | Disposable pairs | Disposable pairs | The final candidate's pair, identities and qualification |

  Also outstanding for final qualification: the component regressions the changed-mode plans named over budget (setup and
  tts-audiobook for `3d21386`, `65c022c`, `86ebf7d`, `2c46e45`); the withheld heavyweight tests (`test_macos_p2_kokoro_real.py`; the
  Windows application arms of `test_root_lifetime.py` and the first-run force-quit test), which need the reduced Phase 1A-2 admission;
  a Windows run of `launcher.py` as changed by `2c46e45` (its Windows call is unchanged and pinned by test; not run on Windows); the
  full gate on both platforms; the final independent review.

### 9 — Final independent Codex review, remediation and release qualification

Start a fresh Codex context at the exact pushed candidate, in the D-1-approved location (not a deep worktree; record where Codex writes its own session data). Claude Code may assist in a parallel terminal, but one exclusive writer and one heavyweight runner per machine (the A5 lock enforces the latter). Codex inspects the diff vs baseline/released branch, architecture, locks/source provenance, packaging and user setup, containment/repair/rollback, cross-engine and existing behaviour, docs/hygiene, verification false-pass cases, selection/evidence reuse and test integrity; verifies actual test results, not agent prose; adds adversarial focused regression tests where useful. Findings include severity, reproducible evidence, root cause, affected paths/contracts, proposed fix/verification, platform/impact. Codex fixes small well-bounded defects directly, verifies, cleans, commits/pushes `0.8.2`. Major/high-risk or cross-contract refactors (shared architecture, dependency boundary, migration, safety, evidence integrity) are delegated to Claude via explicit Handoff ownership; Codex independently re-verifies and does not silently implement them. No concurrent overlapping writes, no stale-branch overwrite (fetch and compare before every push), no two heavy runs, no automatic publication. Reorient after each pushed remediation. Obtain owner consent for final heavy runs; cheap preflight first; run the full initial release verification on both native platforms and required qualification scenarios, or use already-valid candidate-specific stage evidence within the approved protocol. Final full release scope must all be executed/passed or be an explicitly identified limitation, never replaced by routine focused evidence. Small defects use incremental requalification, not an automatic full restart. Rebuild/revalidate only affected distributions/evidence. Produce `agent-review.md` (final independent verdict) and a compact release-history qualification record with explicit pending/manual/accepted limitations; record/plan cleanup must not change packaged bytes without revalidation. Move lasting plan facts into permanent docs or tests, retire this completed plan per the approved archival policy at closeout, commit/push and reconcile final identity. **Verify:** full required release scope, native qualifications, independently reverified fixes, final archives hash/member/extraction, clean working branch and hygiene. Report READY FOR OWNER APPROVAL only when Done criteria are satisfied; otherwise FAIL/BLOCKED with the exact next action. Never merge/tag/publish.
- **Entry requirements (Revision 23):** its own owner prompt; the pushed `0.8.2` tip, fetched and compared first; a fresh Codex context
  in `C:\ACT-Dev` (D-1) on HOME-PC; the carried Job Object finding (record under 8) among its review items; the current table and
  list under 8 as the qualification backlog; owner authorization for each heavyweight run, and the reduced 1A-2 admission before the
  withheld heavyweight tests can pass; the owner's decisions in `Handoff.md` taken or left recorded as limitations. Candidate release
  ZIPs are qualified before publication; verifying publicly downloadable assets can only follow an authorized publication.

#### Phase 9A — Independent review and owner dispositions

**Checkpoint:** Phase 9A finalized from `b4944c8` on Windows. Stop for planning review of the committed [authoritative Phase 9B handoff](ACT-v0.8.2-Phase9A-Review.md#phase-9a-finalization-and-authoritative-phase-9b-handoff) before implementation or qualification.

- **Accepted:** Revised Smart App Control wording, **Remove Earlier-Version Files…** as the 147th control, retaining earlier-version migration and the existing output-folder error wording as a minor UX limitation.
- **Bounded authority:** Permit a darwin skip only for independently verified Windows-only IDs. Pin the IDs, exact reason and platform in policy regressions. The ten `fresh-windows` harness cases have that rule and Windows focused evidence. Other macOS fixture and collection debt remains open. Investigate the macOS download-consent position and correct it only if native clipping is confirmed under scenario-specific authorization.
- **Subject to review:** The macOS launcher may return early while the startup alert is open. The Windows non-ASCII bytecode discrepancy is provisionally accepted with cause unresolved. Reopen either if material correctness, security or reliability evidence emerges.
- **Accepted limitations:** Windows long paths disabled and standard-user operation on each platform are **UNVERIFIED**. Retain the declined UAC result and keep system settings and accounts as found. D-2 through D-4 resources and pending records stay preserved until after qualification.
- **Before later qualification:** Review and assign the Windows Job Object remediation and the stale `fresh-windows` harness update, with focused controls for each. Prepare a scenario-specific macOS consent check and separate the hidden-root and visible repair-dialog paths. Reconcile the Mac fixture and collection backlog and confirm access to the required clean-machine scenario. Keep the Phase 8 backlog and evidence classifications. Re-evaluate the reduced heavyweight admission before any gated run that needs it.
- **Authorization:** Final heavyweight verification, full gates, unapproved real-engine synthesis, installation or network downloads, final release-pair construction or promotion, merge, tag, release, publication and historical storage cleanup remain outside this checkpoint. [Owner decisions](../../md-instructions/Decisions.md#2026-11-29--v082-phase-9a-owner-decisions-and-qualification-boundaries)

#### Phase 9B-1 — Windows remediation of 9A-01, 9A-06 and 9A-02 (Revision 25)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `eef84a2` by Claude Code, agent-verified with routine inert evidence only; awaiting Codex's independent re-verification. Commits: Group B `9465b86` (9A-02, production worker retirement), Group A `4da0c86` (9A-01 and 9A-06, the Windows qualification adapters), and this record. Dispositions, design choices for planning review and the exact native verification owed: [Phase 9A review, Phase 9B-1 implementation dispositions](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1-implementation-dispositions-claude-code-2026-11-29-for-codexs-independent-re-verification).

- **9A-02:** `ProcessJob.capture_members` / `end_and_confirm` and `WorkerHost._end_job` / `_settle_temp` / `WorkerCleanup`: a worker is reported ended, and its folder removed, only on complete, identity-checked proof within one bound; anything else is `GROUP_REMAINING` and kept, with the removal's own result recorded. POSIX removal rule unchanged.
- **9A-01:** `fresh_windows.py` / `fresh_copy.py` use the packager's supported interfaces, an independent commit-derived archive audit, the copy-resolved stage 0 interpreter, uv-era seeds, enforced offline arms and a stop of the copy's own base uv sync through the production stop; `pass_requires` 60 checks / 11 runs.
- **9A-06:** `optional_engines.py` qualifies and fingerprints the engine environment the application selects (this version's `.venv-engines/<engine>`, ready by its own check); an earlier version's engine is BLOCKED; `pass_requires` 78 checks.
- **Verification:** focused `ec5f` (Group B) and `beea` (Group A) PASS, the Group B runs `0596` and `5a41` kept as FAIL on pre-existing Phase 7 test debt (named in the review), quick `119e` PASS on the records; 35 and 66 new routine cases, RED against the original code, 16 and 35 one-change mutants each killed with a passing no-change control. About 16 minutes of formal routine gate time in all (`beea` 9.3 min, mostly the gate-contract module the policy change touches); the over-budget changed-mode selection stays outstanding for final qualification.
- **Not done here (unchanged scope):** 9A-07 reduced heavyweight admission (Phase 9B-2), 9A-03 macOS fixtures, 9A-04 macOS consent dialog, 9A-05 stderr race; every native, full or qualification run; release archives.
- **Phase 9B-2 prerequisites:** planning review of this checkpoint and Codex's re-verification of 9A-01/9A-02/9A-06 (re-planned if it finds defects); the reviewed 9A-07 scope (one owner-authorized attempt, the Windows machine-wide lock and its recovery record in D-1, the macOS lock location approval); the three pre-existing Phase 7 test-debt failures triaged so routine selections around `release.py` and Qwen3 packaging can pass; then the named native runs, each with its own authorization.

#### Phase 9B-1 independent re-verification (Revision 26)

- Codex accepted the 9A-02 source/routine correction after adding lifetime accounting, capturing identities before orderly exit and guaranteeing Job Object release after a launcher-wait error. The native Windows regression is owed.
- Codex accepted the migrated Windows package, managed interpreter seed and sibling-engine selection within their routine test scope. The adapter work is blocked from native qualification by incomplete PASS validation, same-operation stop proof, offline enforcement and Scenario C recovery routing. The optional-engine inventory proves relative names and sizes. Exact model readiness and any byte-integrity claim require separate evidence.
- The three historical test defects and the adjacent stage-zero packaging test were repaired. The stderr observation race has a deterministic control. Native macOS re-verification remains owed. Original and independent FAIL records stay in the ledger.
- Planning reviews the [independent record and its Phase 9B-2 prerequisites](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1-independent-re-verification) before assigning Claude Code the outstanding adapter changes and reduced admission. The grouped Windows native runs, comprehensive macOS debt and final release qualification remain pending.

#### Phase 9B-1F — final Windows qualification adapter remediation (Revision 27)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `3ef5d88` by Claude Code, agent-verified with routine evidence; awaiting Codex's independent re-verification. Commits: Group A `0954817` (exact scenario verdicts and retained evidence), Group B `038eb27` (interrupted-sync attribution, offline enforcement, Scenario C), Group C `a108a94` (optional-engine prerequisites and content integrity), and this record. Dispositions, the owner authorization needed, the native hash scope and the interfaces Phase 9B-2 must bind: [Phase 9A review, Phase 9B-1F implementation dispositions](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1f-implementation-dispositions-claude-code-2026-11-29-for-codexs-independent-re-verification).

- **Verdicts:** `fresh-windows` and `optional-engines` are judged by exact contracts (named checks and child runs, result fields, identity sections, conditional entries only with their condition) through one validator for the gate and for retained evidence; earlier PASS records stay authentic and qualify nothing now.
- **Stop:** the production stop can be scoped to the observed `Popen` (`request_setup_stop(only=, record=)`; existing callers unchanged); the outcome is named from durable identity and the production record; what a step left is judged from its Job Object's accounting, with no process-list scan.
- **Offline:** offline arms add refusals of direct acquisition, standing consent and loopback forwarding; a per-run boundary that binds native descendants is required and **none is approved**, so both scenarios are BLOCKED before they start anything. The owner authorization this needs is in the review.
- **Scenario C:** the intended package-cache miss, a classified leftover state, the launcher's own route and a recovery proved by every readiness proof; the launch-path child is contract-conditional.
- **Optional engines:** the panel's own readiness for the six voices, the exact pinned files from the production contracts, full SHA-256 before and after (damage BLOCKED), structural inventory kept separate; native scope 38 files, 11.53 GiB per reading.
- **Verification:** focused `23e8`, `a1ad`, `647f` PASS (`6a03`, `3745` kept FAIL), quick `639b` PASS; RED for each group, 11, 16 and 12 one-change mutants killed with passing no-change controls. About 22 minutes of formal routine gate time, nearly all in the two broad focused runs that failed on record issues (9.3 and 9.3 min).
- **Not done here (unchanged scope):** 9A-07 admission (Phase 9B-2), 9A-03, 9A-04, 9A-05; every native, full or qualification run; release archives; any security or networking change.

#### Phase 9B-1F independent disposition (Revision 28)

Phase 9B-1F is **not independently acceptable as the source and routine-verification baseline**. The count-padding fault is corrected and the focused gates confirm the exact-name and ordinary child-outcome checks. Bounded corrections cover malformed verdict fields, archive binding and a linked evidence root. The gate and retained reader still accept material contradictions in fresh Windows and optional-engine records. The stop verdict still credits some unrelated exits, the native desktop branch bypasses the offline wrapper, and the cache-miss and optional protected-path/after-reading proof have specific follow-ups. Keep 9A-02 accepted at source and routine scope. [Independent findings, controls and implementation ownership](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1f-independent-re-verification)

The owner approves the direction for one subsequently assigned inert, non-elevated AppContainer feasibility attempt. Windows Firewall and Windows Filtering Platform implementations are rejected for v0.8.2. Retain strict native offline enforcement for both scenarios. Approved direction, authorization to execute, verified enforcement and completed native qualification are separate checkpoints. Both scenarios remain **BLOCKED** and native execution remains **NOT RUN**.

The owner approves the proposed 38-file protected-content scope for a future separately authorized run. Confirm the exact inventory against the selected six voices and candidate, read it twice using full SHA-256 (11.53 GiB per reading, 23.06 GiB total before the separately inventoried Chatterbox conditionals cache), and report missing, unreadable or changed files. The independent review read declarations and reference blob sizes only.

A separately approved Phase 9B-2 inert admission implementation can proceed with the two blocked scenarios. Use reduced 9A-07 and bind candidate SHA/tree, policy and plan, exact scenario, platform, effects, network, owned child scope, wall/stall budgets and the future offline proof under one owner authorization and a verified machine-wide lock. Retain honest terminal and unresolved-cleanup evidence and manual recovery. Preserve separate macOS machine-common lock location approval. Stop at planning review before any implementation, feasibility execution or full/native qualification.

#### Phase 9B-1S — semantic qualification integrity (Revision 29)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `ff3994b` by Claude Code, agent-verified with routine evidence; awaiting Codex's independent re-verification. Commits: B1 `594d1dc` (operation-bound scoped stop), A1 and B3 `12a3dca` (semantic validation in both acceptance paths; Scenario C's cache miss and recovery), C1 `ad92376` (protected paths and both content readings), quick reader `2e32fcf`, and this record. Dispositions, the acceptance-contract matrix and the evidence: [Phase 9A review, Phase 9B-1S implementation dispositions](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1s-implementation-dispositions-claude-code-2026-11-30-for-codexs-independent-re-verification).

- **Semantic validation (A1):** each exact contract names a semantic identity (`fresh-windows/1`, `optional-engines/1`); the one validator applies `helpers/scenario_semantics.py` -- pure predicates the runners share -- to the retained facts when the gate first judges a scenario and when the public reader judges sealed evidence. Contradictions, unjudged checks, unknown identities and malformed facts refuse; Revision 27 PASS records stay historical and ineligible.
- **Stop (B1):** a stop scoped to one observed operation terminates it through the held handle with `SCOPED_STOP_EXIT_CODE`, after finding and holding everything below it, and records the termination; the interruption is credited only when identity, request and outcome agree, else the outcome is named (unresolved, never accepted). Unscoped callers unchanged.
- **Scenario C (B3):** production's own cache-miss diagnosis of that base sync and the refused question bound to it, in order, with no online sync anywhere; the next start judged by the state it found (unproved files are importable and still unfinished), the launcher's route by the runner's own observation, and recovery to a ready environment by every proof.
- **Optional engines (C1):** every protected path walked from the application folder following no reparse point; each reading of the very file walked; both complete readings, the separate conditionals inventory before and after, and receipt digests and locks retained in `identity.json`.
- **Quick reader:** a sealed quick PASS reads PASS only on its own sealed static-check evidence; every other mode still needs executed tests.
- **Verification:** focused `aba6` PASS on the committed candidate (510 tests) and `b681` PASS (`26ab` RED and `3bdb` FAIL kept), quick `24a0` PASS and read back PASS; 24 one-change mutants killed with a passing no-change control; formal gate time about 3.0 minutes (177.6 s over these five runs).
- **Outstanding, unchanged scope:** 9B-1F-B2 (the desktop launch outside `OfflineBoundary.wrap`) and the boundary lifecycle; the AppContainer feasibility attempt; Phase 9B-2 (reduced 9A-07 admission); every native, full or qualification run; release archives; any security or networking change.

#### Phase 9B-1S independent disposition (Revision 30)

The original semantic contradictions are refused. Independent checks reproduced and corrected an incomplete archive project pair set, inconsistent stop results, an unbound Scenario C command or consent and an incomplete quick plan. Toolhelp-derived descendant ownership, independent production pin and lock anchoring, and protected path replacement remain material defects. See the [independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1s-independent-re-verification).

Return to planning and keep both native scenarios BLOCKED and native qualification NOT RUN. The conditional Phase 9B-2 recommendation is withheld. Reduced admission is a separate inert-testable design. B2, the native offline boundary lifecycle and the separately authorized AppContainer feasibility attempt remain prerequisites to affected native execution. The macOS machine-common lock location still needs owner approval.

#### Phase 9B-1T — ownership and candidate identity corrections (Revision 31)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `e7c503f` by Claude Code, agent-verified with routine evidence; awaiting Codex's independent re-verification. Commits: B1 `5412638` (operation-owned launch and stop), C1 `dd950a6` (held protected access) with its mutation follow-up `9eebaa4` (tests only), A1/C1 `64e1182` (the candidate's own assets), and this record. Dispositions, guarantees and evidence: [Phase 9A review, Phase 9B-1T implementation disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1t-implementation-disposition-claude-code-2026-11-30-for-codexs-independent-re-verification).

- **Stop ownership (B1):** the intended base sync is created suspended, placed in an operation Job Object that permits no breakaway, proved a member and only then resumed (`fresh_copy.launch_owned` through `bootstrap._pip(launch=)`); the scoped stop terminates the held root with `SCOPED_STOP_EXIT_CODE` and the operation job, and nothing else; ownership it cannot prove is unresolved, with no process-list route and no `taskkill /T` fallback. `fresh-windows/2` requires the proved ownership, the job's termination, its own empty accounting and its release, each judged apart from the outer job's end-of-step accounting.
- **Protected access (C1):** every folder from the volume's root to the file is held (no delete sharing on Windows, `openat` elsewhere) while the file is opened no-follow in it and read through that one descriptor; model files, references, the conditionals inventory and cache, receipts and verification records alike. Equal readings show the same content at two moments, not continuous immutability.
- **Candidate assets (A1/C1):** the gate derives the six voices, 38 pins, engine environments, receipts, locks and model records from the exact candidate's production metadata before the scenario starts, only from a tree that is exactly its commit, binds them to HEAD, tree, policy and semantic identity, and records them with the sealed contract; `optional-engines/2` compares every observation with them in both acceptance paths. `optional-engines/1` and `fresh-windows/1` records stay as sealed and ineligible.
- **Verification:** RED reproductions of all three defects on the starting code; 14 one-change mutants (13 killed at first; the survivor led to `9eebaa4` and is then killed) with a passing no-change control; the focused and quick gates on the final records commit, read back with `--require-current` (run ids in the completion report).
- **Outstanding, unchanged scope:** 9B-1F-B2 and the boundary lifecycle; the AppContainer feasibility attempt; Phase 9B-2 (reduced 9A-07 admission); every native, full or qualification run; release archives; any security or networking change.

#### Phase 9B-1T independent disposition (Revision 32)

The [independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1t-independent-re-verification) confirmed the original corrections under bounded controls and withheld source and routine acceptance over three remaining gaps. Verify Job Object release using the kernel result and require coherent interruption and cleanup evidence. Keep receipt and model-record reads used by the qualification within held access. Prove the executing derivation source and require a complete, candidate-bound expectation before scenario execution. Return to planning on those obligations. Phase 9B-2 entry remains pending. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN.

#### Phase 9B-1U — qualification contract closure (Revision 33)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `39f5788` by Claude Code, agent-verified with routine evidence; awaiting Codex's independent re-verification. Commits: B1 `5c33375` (checked release and refusal cleanup), C1 `19189f6` (held record access through readiness), A1/C1 `9601f1d` (complete, isolated, pre-launch expectation) with its mutation follow-up `20d5042` (tests only), and this record. Dispositions, guarantees, limits and evidence: [Phase 9A review, Phase 9B-1U implementation disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1u-implementation-disposition-claude-code-2026-11-30-for-codexs-independent-re-verification).

- **Operation release (B1):** `CloseHandle`'s answer decides the release (FALSE keeps the handle and is recorded unresolved); a refused launch kills, waits for and reaps its suspended process, reads the job's accounting and checks its release, naming every failure; a runner without the owned-launch seam is never invoked. `fresh-windows/3` rejects incomplete or contradictory job evidence.
- **Held records (C1):** `shared.record_access` gives the production record readers one scoped read; the qualification supplies its held reader around its readiness probes, and the receipts' digest, lock and verdict come from one held read. Production reads are unchanged.
- **Expectation (A1/C1):** extracted blob by blob from the candidate's Git tree into owned scratch and derived there under `-I -S -B` with an empty bytecode prefix; the driver's report proves every module, read and open; the effective policy must be the committed one. Before launch the shared validator requires complete content and a proved derivation, then the candidate is checked for drift; otherwise BLOCKED. `optional-engines/2` and older records stay as sealed and ineligible.
- **Verification:** RED on the starting code for all three; direct sweeps; adversarial and positive controls in disposable repositories and one native positive control of the committed candidate; 12 one-change mutants, all killed against a passing control; the focused and quick gates on the final records commit, read back with `--require-current` (run ids in the completion report).
- **Outstanding, unchanged scope:** 9B-1F-B2 and the boundary lifecycle; the AppContainer feasibility attempt; Phase 9B-2 (reduced 9A-07 admission); every native, full or qualification run; release archives; any security or networking change.

#### Phase 9B-1U independent closeout (Revision 34)

The [independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9b-1u-independent-closeout) accepts B1, C1 and A1/C1 at source and routine scope. Refusal cleanup requires empty operation-job accounting and checked release. The qualification records failed initialization cleanup and preserves the owner on failed release or watcher timeout. Protected readiness requires current model records, bounds small record access and leaves reference content to the held full readings. The candidate derivation checks the driver and metadata bytes actually consumed. The current contracts are fresh-windows/4 and optional-engines/4. Versions 1 through 3 retain their original readers and are ineligible for current qualification.

Close Phase 9B-1. Return for planning review of Phase 9B-2 reduced heavyweight admission. The B2 desktop route and offline boundary lifecycle remain due. AppContainer feasibility and the macOS machine-common lock require their separate owner authorizations. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN.


Historical evidence on Revision 34: the Phase 9B-1 final formal gates on `5692880` were focused `2026-11-30_145339_focused_a094` (353 passed, 56.578 s) and quick `2026-11-30_145440_quick_13cb` (10.234 s), both read back `exact` with `--require-current`.

#### Phase 9B-2 — reduced heavyweight admission (Revision 35)

**Checkpoint:** implemented on HOME-PC (`C:\ACT-Dev`, `0.8.2`) from `5692880` by Claude Code, agent-verified with routine and native inert evidence; awaiting Codex's independent verification. Finding 9A-07 is not marked resolved. Commits: `866e665` (two defects already present at the start: the unclassified expectation driver and two `GATE.md` links the synthetic trees cannot resolve), `8ce6418` (the admission, `helpers/admission.py`, contract `act-admission/1`) and this record. Design, limits and evidence: [Phase 9A review, Phase 9B-2 implementation disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9b-2-implementation-disposition-claude-code-2026-11-30-for-codexs-independent-verification).

- **Authorization (A6-R):** `--mode full` and `--mode qualification --scenario` display the bound identity (clean candidate, fingerprint, policy and plan digests, platform, mode and scope, scenario contract and expectation, effects, network, stages with entrypoints, nodes, starts and budgets) and read `ADMIT <challenge>` at a real console within 10 minutes; nothing is consumed before the answer. The identity is re-resolved before consumption and any change refuses.
- **Serialization (A5-W):** the verified machine-wide mutex `Global\ACT-Dev-Heavyweight-Admission-1` (protected descriptor, global kernel name, owner and access list checked on every open; busy, denied, squatted or unverifiable refuses) and the protected control directory `C:\ACT-Dev\files\dev-work\heavyweight-admission`, created only by `verify.py --admission-init`. An unresolved earlier attempt blocks.
- **Single use:** consumption is the exclusive creation of the attempt's sealed record; nothing is refunded.
- **Stages:** each is recorded before it starts and runs in its own named kill-on-close job; outside routine verification the gate's roots and operations proceed only inside their admitted stage's job, record, entrypoint, effect and deadline; an admitted full run's pytest stage admits its declared nodes.
- **Records and recovery:** the terminal record (`closed` with verified cleanup, else `unresolved`) follows the sealed results and precedes the lock's release; an interruption records `interrupted`, a crash leaves `running`; `verify.py --admission-recover` proves each stage job gone or empty first. Sealed results carry `act-admission/1`, which `--status --require-current` requires for a current full or qualification PASS.
- **Verification:** RED on the starting code (direct roots and imported operations ran outside routine; the starting gate ran a scenario and a full run without admission); 48 native inert admission tests and 15 gate-contract nodes; 10 one-change mutants, all killed against a passing control; an inert native proof of the production lock from two checkouts; the focused and quick gates on this record's commit, read back with `--require-current` (run ids in the completion report).
- **Outstanding:** the owner's one-time `--admission-init`; 9B-1F-B2 and the boundary lifecycle; the AppContainer feasibility attempt; A5-M for macOS; every native, full or qualification run, each only with the owner's authorization for that run.

#### Phase 9B-2 independent disposition (Revision 36)

The Windows source and inert controls support the corrected owner interaction, single-use consumption, machine-wide mutex, protected authority, owned stage and child scope, execution budgets, terminal evidence and conservative manual recovery. The [independent disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9b-2-independent-disposition) records the reproductions, corrections and evidence. Current heavyweight evidence requires act-admission/2. Phase 9B-1 stands under fresh-windows/4, optional-engines/4 and optional-engines-assets/1.

Phase 9B-2 and 9A-07 return to planning. The two withheld full-run nodes keep their original assertions. Their synthetic fixtures refuse real work before the runner-produced verdicts those assertions require. The smallest remaining correction is an owner-approved change to the two tests, using reviewed stand-ins to test verdict routing and retaining a separate refused-real-runner check. Both Windows scenarios remain BLOCKED on the separate offline boundary obligations. A5-M still needs native proof and owner location approval. Native qualification is NOT RUN and the production control directory is uninitialized.

#### Phase 9B-2 test-contract closure (Revision 37)

**CLOSED at Windows source and inert-verification scope.** Finding 9A-07 is independently accepted at that scope. The owner authorized replacing the two previously withheld test contracts. All six routine routing cases verify the owned runner's actual arguments and retained BLOCKED result. Separate checks verify the gate and each copied real runner refuse before effects. Generic routing uses a fixture-only counts contract. Independent expectation, admitted execution and current evidence retain the production act-admission/2, fresh-windows/4, optional-engines/4 and optional-engines-assets/1 rules. [Independent test-contract closure](ACT-v0.8.2-Phase9A-Review.md#phase-9b-2-test-contract-closure)

Planning next reviews the separately scoped inert AppContainer feasibility assignment. Both named Windows scenarios remain BLOCKED on the offline boundary obligations, including B2. macOS heavyweight admission remains BLOCKED pending A5-M. Native qualification and real full verification remain NOT RUN. Production admission is uninitialized.

#### Phase 9 macOS routine remediation (Revision 38)

**Owner scheduling decision.** Portable Zig is approved as the compiler for the later inert Windows AppContainer feasibility attempt. That attempt is deferred until an isolated network peer exists. Nothing was downloaded or attempted, and the Windows offline-boundary requirements are unchanged. [Decision](../../md-instructions/Decisions.md#2026-11-30--v082-phase-9-macos-remediation-appcontainer-deferral-portable-zig-the-offline-verification-clone-and-the-dialog-containment-skip-rule)

**macOS remediation (agent-run, awaiting Codex's independent review; 9A-03 not marked resolved).** HOME-MacOS, from `c780fe4`. Reproduction ran in an owner-approved offline clone with its own uv dev environment, built from verified local stores with the network denied. The corrections are in `5932fd0`, and no production source changed:

- The dialog-containment module imports its Windows adapter only on Windows and marks its nine Windows-native tests. Its two portable checks run on macOS. The owner approved the exact-ID darwin rule `windows-dialog-containment`, which `test_macos_p1b_gate.py` pins.
- The `own_base_python` fixture places a fresh copy's base CPython where production resolves it (`shared.app_python.managed`). This clears 81 errors and 4 failures in `test_optional_tts_setup.py`, 7 errors in `test_normal_exit_group_retirement.py` and 17 of 18 errors in `test_first_run_setup_ownership.py`. The 18th is a desktop test the gate withholds. The legacy-literal cases name the same base.
- Two contracts had drifted on every platform: the pre-venv allowlist lacked `shared.record_access` (9B-1U), and `ACT.GATE.ADMISSION` (9B-2) had no macOS standing.
- 9A-05's stderr regression passed natively (11 of 11).
- The exact remaining debt, the historical census, the HOME-PC follow-up manifest and the proposed 9A-04 and A5-M assignments are in the [Phase 9A review](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-remediation-disposition-claude-code-2026-11-30-for-codexs-independent-review).

Still open: 100 Windows-simulation cases (70 functions), the 17 M4B continuous-route real-media proofs (FFmpeg build qualification, heavyweight), the withheld first-run force-quit desktop test, 9A-04 and A5-M. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real full verification remain NOT RUN.

#### Phase 9 macOS independent review (Revision 39)

**ACCEPTED AT BOUNDED SCOPE.** The independent review reconciled the 451 focused nodes and 24 approved skips with the original records, policy and Git candidate. The uv-managed fixture changes account for 109 passing baseline cases and one withheld desktop case. The retained quick gate passed in the offline verification clone. The legacy primary environment's dependency-check failure is preserved. The original in-clone readbacks said exact. The retained evidence reads as historical PASS after removal of the clone.

Finding 9A-05 is closed at native macOS routine scope. Finding 9A-03 is open. The exact HOME-PC selection and 100-case macOS manifest, evidence limits, the No-only 9A-04 proposal, and the A5-M owner decision are recorded together. [Independent review](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39)

Return to planning before assigning the Windows control, remaining routine families or native work. The 17 M4B continuous-route proofs require build qualification. The separate force-quit test requires native desktop authorization. Both Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real full verification remain NOT RUN. Production admission remains uninitialized and the AppContainer attempt remains deferred.

#### Phase 9 Windows-native follow-up (Revision 40)

The exact 23-selector HOME-PC run independently accepts the Revision 38 corrections at Windows routine scope. The
formal gate accounted for 399 nodes with 271 passes and 128 approved skips. See the
[Windows disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-native-follow-up-revision-40).

Return to planning for the 100 remaining macOS routine fixture cases across 70 functions. Findings 9A-03 and 9A-04
stay open. The 17 M4B continuous-route real-media proofs, native first-run force-quit test, A5-M, the deferred
Windows AppContainer feasibility experiment, and Windows offline-boundary integration and B2 remain due. Finding
9A-05 stays closed at native macOS routine scope. Both named Windows scenarios and macOS heavyweight admission
remain BLOCKED. Windows production admission remains uninitialized. Native qualification and real full verification
remain NOT RUN.

#### Phase 9 macOS routine fixture campaign (Revision 41)

Agent-verified on HOME-MacOS, awaiting Codex's independent review. 98 of the 100 cases pass after test-only corrections
(`8604707`); the two `test_the_spacy_step_runs_pip_only_from_this_copys_venv_link` variants are BLOCKED for a planning
decision (rewrite to the current architecture, a unit-level identity guard in production, or retirement). No node
identity changed, no skip or policy changed, and no case of the adjacent 19-module census went from pass to fail. The
census also found 198 unlisted macOS failures in seven sandbox-consumer modules; 174 pass now and 24 return to
planning. See the [disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-campaign-revision-41-claude-code-2026-12-01-for-codexs-independent-review).

Return to planning for the independent Codex review, the exact HOME-PC regression recorded there, the two blocked
spaCy cases and the 24 out-of-manifest cases. 9A-03 stays OPEN (with the 17 M4B continuous-route proofs and the native
force-quit test). 9A-04, A5-M, the deferred AppContainer experiment, and Windows offline-boundary integration and B2
remain due. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. Native qualification and real
full verification remain NOT RUN.

#### Phase 9 macOS independent disposition and spaCy ownership (Revision 42)

The 98 original fixture corrections now have independent macOS routine acceptance. The 19-module comparison
contains 1,364 unchanged node IDs and 272 fail-to-pass transitions, including 174 outside the original manifest.
The retained focused run includes six of those 174. It covers the 98 original passes with 92 literal original
selectors and 53 adjacent selectors. Both spaCy cases now pass under the owner's Option B using the existing IDs.
This completes the bounded 100-case implementation milestone. Codex's production change is agent-verified and
awaits independent source review and execution of the 16-module HOME-PC manifest. The [Revision 42 disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-disposition-and-spacy-ownership-revision-42)
contains the exact 24 residual IDs and the Windows-native obligations.

Finding 9A-03 stays OPEN. The 17 M4B continuous-route real-media proofs, native first-run force quit, 9A-04,
A5-M, deferred AppContainer feasibility, and Windows offline-boundary integration and B2 remain separate.
Both Windows scenarios and macOS heavyweight admission stay BLOCKED. Windows production admission remains
uninitialized. Native qualification and real full verification remain NOT RUN. Return to planning.

#### Phase 9 macOS routine fixture completion and independent spaCy review (Revision 43)

Codex's `43f1d08` is independently accepted at macOS routine scope. Independent controls used a Kokoro environment built by
the pinned uv, plus one clone-only mutation; no material defect was found and production is unchanged. All 24 residual IDs
pass after test-only corrections in `88f8904`. The 10-module consumer comparison has no pass-to-fail case, no skip change
and no identity change. The identified routine fixture campaign is complete at macOS implementation scope. It awaits
Codex's independent review and the consolidated 16-module HOME-PC regression covering Revisions 41-43, which is NOT RUN
and adds no selector. The [Revision 43 disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-completion-and-independent-spacy-review-revision-43)
holds the family accounting, the Windows expectations, the release-critical-path table and a read-only
personal-use pre-release recommendation.

Finding 9A-03 stays OPEN for the 17 M4B continuous-route real-media proofs and the native first-run force quit. 9A-04,
A5-M, deferred AppContainer feasibility, Windows offline-boundary integration and B2, Phase 9C and final qualification
remain. Both Windows scenarios and macOS heavyweight admission stay BLOCKED. Windows production admission remains
uninitialized. Native qualification and real full verification remain NOT RUN. Return to planning.

#### Phase 9 Windows routine closeout (Revision 44)

The identified fixture campaign has reached cross-platform routine acceptance. HOME-PC passed 1,179 nodes with
79 approved skips, including passes for all 24 residual nodes and the seven new spaCy acquisition cases.
The exact two-node Darwin policy correction remains due for native Mac confirmation with the next authorized
macOS assignment. The historical unmodified macOS gate retains its FAIL. [Windows disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-routine-closeout-revision-44)

Findings 9A-03 and 9A-04 remain open. Follow the native prerequisites in the disposition before Phase 9C,
final admitted qualification and release readiness. Return to planning.

#### Phase 9 macOS Darwin confirmation and native 9A-04 investigation (Revision 45)

HOME-MacOS confirmed the exact Darwin work-area rule: focused `2026-12-01_135456_focused_9a22` passed with exactly
its two approved skips. The bounded No-only experiment ran the real `_ask_download_consent` on the main thread of a
managed-runtime offline clone (Tk 9.0.4), with outbound IP denied and setup tripwires armed. With the desktop Space
current, the dialog was fully inside the work area and usable. The owner's No returned False, which was logged and
cached, and the second call raised no prompt. Nothing was downloaded or written. 9A-04 was not reproduced and needs
no production change. Closure awaits planning and independent review. Two earlier attempts with VS Code in a
full-screen Space showed the dialog opening unseen on the desktop Space, which is recorded as an observation.
[Disposition](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-darwin-confirmation-and-native-9a-04-consent-investigation-revision-45)

Finding 9A-03 remains open for the 17 M4B proofs and native force quit. The owner's A5-M decision (same-UID
limitation versus a root-controlled parent) is next. Return to planning.

#### Phase 9 accelerated release closeout and macOS admission (Revision 46)

The v0.8.2 release scope defers Windows OS-enforced offline-boundary feasibility and implementation, AppContainer
(the isolated peer and portable Zig prerequisite included), boundary lifecycle integration, desktop-route B2 and the
strict proofs they enable. The production paths, refusal checks and both Windows BLOCKED scenario outcomes stand.
Use the permanent [owner decision](../../md-instructions/Decisions.md#2026-12-01--v082-revision-46-release-scope-and-a5-m-authority)
to resume the deferred work in v0.9.0. Definitive source and acceptance references are recorded there.

Revision 45's native consent and exact Darwin evidence are independently accepted. Close 9A-04 at the tested desktop
scope. Keep the full-screen Spaces observation, the ACT72-076 limitation and the historical Revision 43 FAIL.
The 298-case routine campaign retains cross-platform acceptance. The approved A5-M location passed the native inert
filesystem tests. Detached process accounting prevents integration and needs planning review. macOS heavyweight
admission stays BLOCKED. The force-quit node and the 17 M4B proofs still hold 9A-03 open. No qualification ran.
[Detailed disposition and remaining platform selections](ACT-v0.8.2-Phase9A-Review.md#phase-9-accelerated-release-closeout-and-macos-admission-revision-46)

#### Phase 9 macOS A5-M ownership handoff (Revision 47)

An admitted POSIX stage now starts held in its own session and is released only after its identity is durably recorded.
Intentional separate-session children go through a pre-effect reservation, registration and acknowledgement handoff.
The stage's end is accounted by identity, with a coalition census, and any doubt keeps the attempt unresolved
(`helpers/posix_stage.py`). A5-M runs under its own POSIX evidence contract, and Windows keeps `act-admission/2`. The
native inert prototype, the integrated controls and six mutation controls passed. A5-M awaits Codex's independent
review. The owner's `--admission-init` and every admitted native run follow that review. The synthetic Windows-scenario
fixtures route on the host through a declared synthetic fixture, and the production platforms are unchanged. 9A-03
stays open. [Disposition and manifests](ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-a5-m-ownership-handoff-and-synthetic-routing-revision-47-claude-code-2026-12-01-for-codexs-independent-review)

## Native acceptance matrix

Run on both Windows and Apple Silicon macOS unless marked N/A; only platform-supported engines. Disposable installations and repeatable procedures; automated wherever feasible, actual evidence on the native machine. Group scenarios to avoid redundant downloads while keeping cold vs warm distinctions. Expensive/native/desktop runs require owner authorization; no global security changes or real destructive tests without consent.

| Scenario | Required evidence |
|---|---|
| Official release ZIP and GitHub source ZIP | Each extracts and double-clicks successfully without Git/system Python/uv; valid launcher permissions and assets |
| First-run defaults, Skip, Cancel, all supported choices | Kokoro default; others optional; Qwen3 shared component; review/licence/consent; no unselected downloads |
| Deferred install and existing engine repair | Install & Continue starts only after readiness; cancel/skip starts nothing; correct interpreter |
| Legacy v0.8.1 migration | Preserve models/prefs/outputs, recoverable prior env, consent shown for any re-download, no duplicate long-term GBs; failed/interrupted migration recovers |
| Deleted root `.venv` and individual engine env | Recreate from local cache when complete; preserve unaffected models/engine readiness or accurately restore them; nested engines preserved or accurately restored |
| Damaged installed Python/dependency/native library/model and cache | Detect; targeted bounded repair; invalid receipts not accepted; cache corruption cannot silently poison healthy engines |
| Offline complete and incomplete cache | Repair reuses sufficient verified artifacts. Incomplete cache takes the actionable refusal path without unauthorized acquisition or false readiness. The strict Windows native descendant egress proofs are deferred to v0.9.0 and their scenario outcomes remain BLOCKED. |
| Interrupt/cancel/competing launch | Owned process tree stopped, no partial success, lock/recovery and atomic publication correct; Kokoro/Chatterbox Cancel preemptive in the worker |
| Relocation, paths with spaces/Unicode, long paths | Recreate invalid absolute paths; Windows UTF-16 boundary on/off (N/A on macOS); no silent external fallback |
| Disk full, permissions, read-only/quarantine | Preflight/fail safely, preserve existing good data; real OS settings only with consent; verified GUI/security guides |
| Real supported engine and non-TTS regression | Native synthesis, correct voices/settings/accelerators, deterministic cases where required, Pause/Cancel/Retry/output safety, all other tools |
| No global installation / folder uninstall | Audit actual persistent writes (files, Windows registry incl. PEP 514 keys, user uv/pip dirs, macOS `~/Library`); folder deletion removes ACT components, not intentional external outputs or OS settings |
| Dev profile and package changes | Explicit locked group sync; user launches don't remove intentional dev dependencies; a migrated v0.8.1 user install becomes the `user` profile (pytest presence is not a dev signal); production ZIP excludes dev packages; no lock drift |
| Release evidence/archives | Both archive hashes, deterministic rebuild and extraction tested for the final candidate; every required native/automated result identifiable |

## Done when

- All checkpoint work reviewed, intended changes committed and pushed to `0.8.2`; final Git SHA and archive SHA-256 recorded. No unauthorized merge/tag/publication, no unrelated work lost.
- Canonical workspace installed and ACT-specific rules/docs consistent; five permanent docs and temporary plan policy enforced without the old four-file prohibition. Handoff current and concise, Feature Map accurate, decisions/change history retained, lasting plan facts moved into permanent docs or tests and this plan retired per the approved archival policy at completion.
- Six verification modes operate proportionally; routine verification cannot silently trigger desktop/full/expensive work; measured improvement in routine duration/maintenance; no hand-restamping of hashes/node IDs; stable mapping and safety checks preserved; failure/blocked/skip statuses truthful; evidence and requalification tested against false passes. No unrequested heavyweight or overlapping native runs.
- uv-based runtime fully repository-contained (no registry/user-dir writes), pinned verified executable/Python/locks, explicit supported platform/accelerator profiles, separate heavyweight envs, shared cache and reliable offline-first targeted repair/migration/relocation; all existing engine families supported on the same platforms with the same behaviour, no active legacy pip installers or open transitional seams. No user-visible workflow regression; measured setup/repair/launch and engine performance recorded; meaningful regressions resolved or explicitly accepted if non-material.
- Concise README with accurate platform/security guidance, real native screenshots and safe optional commands; both source ZIP and official Windows/macOS distributions validated and deterministic. All locally existing versions preserved in root `dist/`; builder cannot silently overwrite or leak development/runtime data. Final archives and evidence refer to the final candidate. Missing historical archives reported, not fabricated.
- Classified historical cleanup and automated retention verified; no deletion of protected/unknown/active material; reclaimed space and retained evidence reported; no Git history rewrite.
- Native Windows and Apple Silicon macOS application matrix and all in-scope qualifications satisfied with trustworthy current candidate evidence. The strict Windows boundary-dependent qualifications are the explicit Revision 46 limitation, with both scenario verdicts BLOCKED and no implication of a complete qualification PASS. Initial full gate(s) explicitly authorized; small remediation uses validated affected-check reruns and stage reconciliation. Single-run vs composite evidence clearly distinguished. No unverified platform claim. Owner-only listening/security/hardware steps completed or explicitly documented as pending/blocking.
- Fresh Codex independent review complete; all critical/high findings, material regressions, supported-platform packaging failures and verification/safety integrity defects resolved and independently reverified; lower-risk limitations documented and owner-accepted where required. No agent self-approval substituted for independent review. `agent-review.md` and release-history record complete; final evidence manifest lists new/reused/invalidated results, native platforms, archive hashes and limitations.
- Final verdict `READY FOR OWNER APPROVAL` only if all above are satisfied; otherwise explicit FAIL/BLOCKED and next action. Stop for separate explicit owner authorization to merge into `master` (and separately for tag/publication). Phase 9C reconciles the stabilized candidate in one review using the Revision 46 manifest, the final deterministic archive and extraction proofs, and the owner acceptance record.

## Requirement traceability

| Requirement area | Implemented in | Proven in |
|---|---|---|
| Local-only canonical workspace (D-5), AGENTS/root CLAUDE adapter, `.ai/`, five-doc contract, `files/plans/` location | 0A | 0A (contract and privacy tests), 9 |
| Feature-Map index | 0A | 0A, 9 |
| Handoff/Briefing compaction without loss | 0B | 0B (open-item diff), 9 |
| Interim no-full/no-changed rule | 0A | 0A |
| Six modes, no GUI escalation, changed semantics, budgets | 1A | 1A, 8 (timings) |
| Consent + machine lock at every heavy entrypoint | 1A | 1A, 9 |
| Lean inventory, skip policy, evidence, requalification | 1B | 1B, 9 |
| Cleanup policy, retention, classified removal | 2 (+ every checkpoint's own cleanup) | 2, 9 |
| uv/Python pin, no global writes, link mode, layout (A1-A4) | 3 decides; 4-6 implement | 3, 6, 8 |
| Base provisioning, receipts, repair, dev profile | 4 | 4, 6, 8 |
| Engine registry, shared provisioning/worker, add/remove proof | 5A | 5A, 6 |
| Qwen3 / OmniVoice / Kokoro / Chatterbox isolation | 5A / 5B / 5C / 5D | same + 8 |
| Legacy migration, relocation, path limits, retirement of pip | 6 | 6, 8 |
| README, unblock guides, screenshots, deterministic builder, `dist/` protection | 7 | 7, 8, 9 |
| Performance before/after | baseline before 1A/3/4; 8 | 8 |
| Native matrix, independent review, readiness verdict | 8, 9 | 9 |

## Reference and unresolved implementation risks

Primary sources inspected at baseline: [branch](https://github.com/elmatthe/audiobook-creation-tool/tree/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89), [bootstrap](https://github.com/elmatthe/audiobook-creation-tool/blob/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89/scripts/shared/bootstrap.py), [verify.py](https://github.com/elmatthe/audiobook-creation-tool/blob/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89/files/dev-work/verification-gate/verify.py), [release.py](https://github.com/elmatthe/audiobook-creation-tool/blob/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89/scripts/shared/release.py), [repository contract tests](https://github.com/elmatthe/audiobook-creation-tool/blob/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89/files/tests/test_repository_contract.py), [README](https://github.com/elmatthe/audiobook-creation-tool/blob/56c83cfe2d959a1ddbe03147c3d26664cc5b9f89/README.md); owner-provided AI Workspace and planning workflow. uv references: [workspaces](https://docs.astral.sh/uv/concepts/projects/workspaces/), [project configuration](https://docs.astral.sh/uv/concepts/projects/config/), [storage](https://docs.astral.sh/uv/reference/storage/), [sync](https://docs.astral.sh/uv/concepts/projects/sync/), [cache](https://docs.astral.sh/uv/concepts/cache/), [settings](https://docs.astral.sh/uv/reference/settings/), [environment variables](https://docs.astral.sh/uv/reference/environment/), [Python versions](https://docs.astral.sh/uv/concepts/python-versions/), [PyTorch integration](https://docs.astral.sh/uv/guides/integration/pytorch/). Check the pinned version's docs and CLI help before choosing exact flags.

This plan is an approved requirements synthesis plus a repository-grounded readiness review, not proof of implementation feasibility. Remaining unknowns and where they resolve: fresh-install interpreter for not-yet-migrated engines (4, transitional rule 2); Smart App Control/MOTW behaviour of uv, managed Python and trampolines (3 exp. 9); uv recreation behaviour vs nested envs (3, A1); registry/no-global proof of managed Python (3, A2); legacy wheel reuse vs multi-GB re-download for migrated installs (3 exp. 5; consent wording in 6); Kokoro worker overhead on Windows vs in-process (3 estimate, 5C/8 measured); Chatterbox env path depth (3 exp. 7); sdist handling (3 exp. 3); exact consent/lock primitives (1A, A5/A6); GitHub source ZIP executable bit on macOS (7); retention thresholds (2); macOS feasibility (3B) — Phase 4 waits for it or an owner-accepted deferral. Resolve via the bounded checkpoints and disclose any material deviation; do not assume success or quietly weaken scope. Reporting record (corrected in Revision 3): the Revision 2 review performed no builds, installs, cleanup or application runs. Besides read-only inspection and documentation consistency checks, it ran three documentation-contract tests before committing the plan and observed 2 failed and 1 passed (`test_only_the_four_canonical_files_are_in_the_documentation_directory` and `test_plan3_boundaries.py::test_only_the_four_canonical_documents_keep_their_exact_names` failed; `test_only_the_four_canonical_documents_are_tracked` passed because the plan was not yet tracked). That the tracked-files test would also fail once the plan was committed, and that `verify.py docnames` would fail, were predictions, not observed results. No independent execution or verification of those tests occurred. Phase 0A replaced all four checks.
