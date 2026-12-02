# ACT v0.8.2 Phase 9A independent review

> **Superseded workflow (owner directive, 2026-12-01).** The permanent Application-First rule in the root `AGENTS.md` overrides every
> owner-operated gate step in this plan (`--admission-init`, the admitted full runs, the admitted scenarios and their console
> challenges) and every proposed verification-infrastructure revision, including Revision 52. Agents run verification;
> v0.8.2 closes on application acceptance. The sections below are kept as history. See `md-instructions/Decisions.md`,
> "Application-First".

**Checkpoint disposition:** Ready for planning review. Release qualification is **BLOCKED** pending the remedies and required evidence below. This is the initial Phase 9A record. The final independent verdict and release evidence manifest are pending.

**Identity and scope:** Codex reviewed the Phase 8 closeout at `b4944c8b732aa297428cb15a9c56a16f28921767` on Windows in the D-1 checkout. The published v0.8.1 tag served as the comparison baseline for the changed-area inventory. This checkpoint reviewed specific release and verification paths, the carried Windows worker finding, and the issues covered by the owner's Phase 9 decisions. Native Phase 8 results were evidence inputs. The macOS run records cited by Handoff are on the Mac and were unavailable to inspect directly here. No full acceptance, exhaustive diff approval or candidate qualification is claimed.

**Implementation status (added by Claude Code after Phase 9B-1, 2026-11-29):** 9A-01, 9A-02 and 9A-06 are implemented and await Codex's independent re-verification; none is marked resolved here. See [Phase 9B-1 implementation dispositions](#phase-9b-1-implementation-dispositions-claude-code-2026-11-29-for-codexs-independent-re-verification). The findings below are unchanged.

## Findings for planning review

| ID and severity | Evidence and impact | Remediation and verification |
|---|---|---|
| 9A-01 · High · Windows fresh-install qualification blocked | [The runner](../dev-work/verification-gate/qualification/fresh_windows.py#L492) requires the retired `scripts/requirements.txt` and returns BLOCKED before packaging when it is missing. [Its packaging path](../dev-work/verification-gate/qualification/fresh_windows.py#L195) calls three removed private functions. Its seed list and stop-during-pip proof also belong to the previous installation route. The old adapter unit tests can stay green while the real scenario is unrunnable. The static probe confirmed these mismatches on the candidate. | Update the harness against the artifact identity and uv-era installer contracts. Preserve real interrupted-setup and offline-repair evidence, package/member identity, owned process cleanup and honest prerequisite outcomes. First exercise the new contract with inert focused controls. Run the real scenario only under separate authorization. Keep the accepted standard-user limitation distinct from the existing non-elevated process check. |
| 9A-02 · High · Windows worker termination proof | [Member enumeration](../../scripts/tts/qwen3_process.py#L158) can return an empty or partial list when the query, handle open or membership proof fails. [The worker host](../../scripts/tts/local_engine_host.py#L631) treats a missing list as unknown and a signalled subset as complete. An isolated probe of the current host methods called temporary-folder removal and returned `GROUP_ENDED` for raised-query, empty and partial-list cases. Even the unsignalled-handle control reported `GROUP_ENDED` after the launcher exited, although it retained the folder. The probe used stand-ins and touched no real process or directory. | Establish a conservative, bounded proof of complete retirement, including membership changes between capture and termination and uncertainty about job termination. Hold the temporary folder and surface unconfirmed retirement when the proof is missing. Cover empty, partial, race, timeout and confirmed-success paths with synthetic controls. Require a native Windows cancellation and cleanup regression before closing the finding. |
| 9A-03 · Qualification blocker · macOS collection and fixture debt | [The Windows dialog-containment module](../tests/test_dialog_containment.py#L24) has a platform mark but imports the Windows containment adapter at collection. That adapter imports `winreg` before a mark can operate. Handoff records other historical Windows-only, media and fixture failures on macOS and a flaky stderr test. This checkpoint confirmed the containment import chain in source. | Track the exact remaining failures and collection errors. Review platform applicability case by case, provide native counterparts or fixture corrections where applicable, and keep failures visible until proved resolved. The Phase 9A skip exception covers only the ten nodes below. |
| 9A-04 · Open investigation · macOS download consent | [The main-thread consent branch](../../scripts/shared/bootstrap.py#L679) withdraws an unpositioned Tk root and supplies it as the parent to `askyesno`, the same parent arrangement as the startup alert before `2c46e45`. The repair-thread route separately queues consent to an existing repair window. The earlier native startup screenshot observation establishes clipping for the startup error only. | With scenario-specific desktop authorization, exercise the hidden-root branch in a disposable macOS session and answer **No**, with no package download or installation. Capture placement and the decline result. If clipped, limit the correction to the confirmed path and check centring, decline, fallback and unchanged Windows behavior. |

## Exact darwin skip scope and verification

The Windows probe `2026-11-29_141703_focused_071d/reports/pytest-probe.jsonl` contains passing call records for all ten exact node IDs. Cross-checking [the fixture and test bodies](../tests/test_launch_crash_detection.py#L363) established their applicability. One asserts Windows' console creation flag and interpreter name. The next three check the Windows venv process tree, interpreter image path and owned Tk HWND. The four parameter cases reject a production window, owned popup, other window class and out-of-copy descendant. The last two check deepest-first termination and Windows access-denied handling. The shared fixture skips before the Windows runner import on macOS. The synthetic ownership helpers are exercisable without a desktop and their assertions concern that Windows runner. Native macOS launch behavior is a separate obligation.

The [policy](../dev-work/verification-gate/verification.json) requires the ten canonical probe IDs and the exact reason `the fresh-windows qualification is Windows-only` on darwin. The [regression](../tests/test_macos_p1b_gate.py) pins all ten IDs, the reason, platform and ceiling. It rejects an unrelated function, module or parameter, altered reasons and counts above ten. Windows still executes the ten contracts.

- RED `2026-11-29_162221_focused_a98f` on Windows. 13 passed and the new check failed because the rule was absent.
- GREEN `2026-11-29_162304_focused_1115` on Windows. 74 passed, zero skips, process cleanup and requested scope passed. Command: `python -B files/dev-work/verification-gate/verify.py --mode focused --test files/tests/test_macos_p1b_gate.py --test files/tests/test_launch_crash_detection.py --label p9a-skip-green`.
- QUICK `2026-11-29_162652_quick_5699` on Windows. PASS for document paths, policy and config, all five offline lock checks, imports and cleanup. Command: `python -B files/dev-work/verification-gate/verify.py --mode quick --label p9a-checkpoint`.
- The native macOS placement check and post-change macOS gate remain **NOT RUN**. The native Mac Phase 8 report `df8a` stays a historical FAIL. No historical results were rewritten.

## Owner dispositions and review

- The owner accepted the revised Smart App Control wording, **Remove Earlier-Version Files…** as control 147, retained earlier-version migration and the output-folder message as a minor UX limitation.
- The startup-status limitation stands on available evidence. [Bootstrap](../../scripts/shared/bootstrap.py#L3318) observes the detached child for 1.5 seconds. A child showing a blocking alert can outlive that window, so the command returns 0 before the GUI exits 1. Phase 8 recorded that the alert remained visible and actionable. The status indicates survival through the startup observation window. Subsequent automation would need stronger readiness evidence. This review found no material defect in the supported desktop flow.
- Provisional acceptance of the Windows bytecode discrepancy stands. The Unicode setup log records a 1,268-file compile message, and the Unicode Kokoro engine log records a successful rebuild, proof and ready state. Phase 8 reports fewer retained `.pyc` files in that copy after the scenario. The original isolated environments were removed, so the inventory was not independently recounted. Bytecode cache counts alone establish neither missing source nor a failed import or integrity check. Cause remains unresolved and the evidence does not attribute the discrepancy to uv.
- Windows long-path-disabled operation and standard-user operation on Windows and macOS are **UNVERIFIED**. Preserve the declined UAC outcome and existing settings and accounts. D-2 through D-4 historical storage housekeeping is deferred through release qualification. Preserve the associated resources and pending records.
- The owner authorized the exact-ID skip and the bounded macOS consent investigation. Final heavyweight verification, full gates, unapproved real-engine synthesis or installation and downloads, final release-pair construction or promotion, merge, tag, release, publication and historical cleanup remain outside the checkpoint. [Owner decisions](../../md-instructions/Decisions.md#2026-11-29--v082-phase-9a-owner-decisions-and-qualification-boundaries)


## Phase 9A finalization and authoritative Phase 9B handoff

Planning accepted the findings as the basis for preparing remediation. This checkpoint adds source inspection and assignments. Phase 9B implementation and all native qualification remain pending. Base and initially fetched origin/0.8.2: `b4944c8b732aa297428cb15a9c56a16f28921767`.

### Independent audit coverage

| Workstream from plan §9 | Actual inspection and verification | Open evidence or question |
|---|---|---|
| Baseline diff, architecture and dependency provenance | Compared the changed-area inventory from the published `v0.8.1` tag to the Phase 8 tip. Read the production setup, uv command, path, registry and lock-identity interfaces relevant to the runner. The quick gate checked five exact-pinned projects with offline lock checks. | The checkpoint did not compare every resolved artifact to the released baseline, independently audit every upstream provenance assertion, or approve all 386 changed paths. Carry full provenance, platform selection and package/model parity into the final review. |
| Packaging, launch and user setup | Inspected `release.py` selection and validation, the Windows launch and stage-zero path handoff, `fresh_windows.py`, `fresh_copy.py`, the macOS procedure and adjacent qualification contracts. Read Phase 7/8 package and launch records and the Windows launcher probe. Confirmed 9A-01 and 9A-06 in source. | No new ZIP, cold install or desktop run. Final candidate byte identity, extraction and clean native procedure are owed. |
| Containment, repair, rollback and cross-engine behavior | Traced Job Object handle acquisition, retirement, Cancel reporting and directory cleanup. Reproduced 9A-02 with isolated stand-ins. Traced base repair/receipt and managed interpreter interfaces consumed by the qualification helpers. Read Unicode setup and Kokoro ready-state logs and the Phase 8 macOS observations. | No native regression of the worker failure paths, migration/rollback stress campaign, synthesis or cross-engine throughput comparison here. Native records on the Mac and the original disposable Unicode environment inventory are unavailable on HOME-PC. |
| Verification integrity, false passes, selection and evidence reuse | Read the policy loader, probe node IDs, skip matcher, plan resolution and re-admission, scenario verdict requirements, routine marker/operation guards, and run interruption paths. Compared retained Windows probe and result files. Ran RED/GREEN and quick checks in the original pass. Reviewed historic failed selections and the current incomplete admission boundary. | 9A-03 and 9A-07 remain open. A candidate-specific full evidence reconciliation and adversarial admission/reuse checks are owed. Native macOS JUnit/probe and screenshots were unavailable. |
| Documentation, privacy and owner boundaries | Read the complete tracked Phase 9A diff and its new review file. Reconciled all 11 decisions against the owner's instruction. The only other untracked root is existing `files/run-temp/`, excluded from staging. The quick gate verified the five-document, links and config contracts. | Review remains scoped. Protected areas were left alone and staged paths are audited explicitly. This is not an independent content-hash comparison of the historical protected resources. |

### Windows qualification adapters (9A-01 and 9A-06)

**Scope and entrypoints.** Keep `verify.py --mode qualification --scenario fresh-windows --network online-setup`, `verification.json` scenario and `pass_requires`, `GateRun.check_scenario` and `qualification/common.py` verdict/recording contract. The runner's `main` and `body` invokes `Fresh` and supervises `fresh_copy.py --out ... --copy ... --mode install|repair|status|tools|next-start`. That helper is internal to this scenario. All incompatibilities below are source-confirmed unless identified as validation owed. Existing launcher tests cover flag/ownership helpers. The gate-contract tests plant synthetic verdicts and enforce completeness, but neither set runs this production packaging or installation path.

| Affected symbols | Old assumption and evidence | Current contract and required regression |
|---|---|---|
| `qualification/fresh_windows.py:body`, `Fresh.package` | `body` returns BLOCKED on missing `scripts/requirements.txt`. The package member loop also requires that retired file. Root and engine `pyproject.toml` / `uv.lock` are now authoritative. | Use the committed root and engine project/lock set and qualified launcher assets from the packager selection. Inert preflight accepts the current layout and rejects a missing lock/project. Do not reintroduce the requirements file. |
| `Fresh.package` | `release._uncommitted_changes()`, `_write_archive("Windows", archive)` and `_validate_archive(archive, written, launcher)` are absent. The static probe compared all three call names with definitions in `scripts/shared/release.py`. | Use `uncommitted_changes(repo_root)` where a clean-input check is necessary, `select(repo_root, commit, os_names)` with `write_archive` / `validate_archive`, or `build_archives(repo_root, commit, out_dir, os_names=...)` if appropriate. Bind to the authorized candidate SHA and the exact later release artifact hash. Keep output in owned evidence. Test wrong commit/hash, invalid member and clean output redirection with stand-ins. |
| `Fresh.package`, `Fresh.first` | `FORBIDDEN` rejects any `engines` path segment, including shipped `scripts/tts/engines`. The top-level whitelist/extraction set omits `LICENSE`, `pyproject.toml` and `uv.lock`. Version is pinned to `0.7.2` and the recording count to six. The current packager declares five root files plus the platform launcher, engine locks and 18 exact reference WAVs. | Compare with the current commit-derived member set, path/mode/hash contract, `committed_version`, config and `REFERENCE_ASSETS`. Reject leaked environments, caches, development and untracked material, extra files and mismatched versions. Derive fixture expectations from the sanctioned archive contract rather than weakening per-member validation. |
| `Fresh.stage_zero` | `-OutFile` is still supported, but `bootstrap_host.ps1` writes a checkout-relative managed Python path. `Path(chosen).resolve()` currently resolves against the gate runner's working directory and returns the raw name to the child. The current bootstrap-host test already identifies the relative handoff. | Resolve the relative output against the extracted copy, enforce copy ownership and the production managed interpreter contract (`app_python.managed` / `is_own_base`), and pass the validated absolute path. Test a relative result under different working directories, spaces/Unicode, missing result and escape. Exercise Stage 0 only under the named native authorization. |
| `Fresh.first`, `Fresh.second`, `Fresh.third`, `SEEDS` | A counts pip wheels under `files/runtime-data/python-packages`. B/C seed or execute the former `files/runtime-data/python/python.exe`. B copies a pip store and C copies just the old interpreter. A's offline repair proof can never establish current cache sufficiency with that count. | Use `uv_runner.uv_exe`, `mirror_archive`, `managed_python`, `cache_dir` and their copy-local paths. B seeds only verified reusable Stage 0 inputs, base uv cache, FFmpeg and sentence data as applicable, with no transplanted venv/receipts or outward links. C provisions the Stage 0 prerequisites and deliberately withholds the package cache needed for the intended failure. Assert owned cache/import/receipt evidence and actual offline repair, not a count of cache entries. Account for no cache, partial cache and relocations. |
| `Fresh.second`, `fresh_copy.py:main` stop watcher | `--stop-after-pip`, `pip_pid` and `told_a_running_pip` name the retired installer. The mechanism is **still present**: `bootstrap._uv` invokes `_pip` and `request_setup_stop` reads `_RUNNING_PIP`. The current watcher can select any command in that slot and assume it is the intended install step. A fixed delay may miss a fast sync. | Reuse production stop/ownership. Identify the specific base uv sync at a deterministic observed boundary within the owned setup process, with a bounded wait. Verify identity, stop request, observed outcome, no ready receipt, descendants ended and offline retry. Use synthetic positive and negative controls for wrong command, already-ended child, missing stop evidence and timeout. Keep actual uv/GUI execution independently authorized. |
| `Fresh.first`, `Fresh.third`, `fresh_copy.py:main` status and next-start | Status inventories old `.venv/engines` and legacy Qwen3, omits `.venv-engines`; A's required backend list omits OmniVoice. C assumes creation of a runnable venv and probes constituent setup functions rather than proving the normal launcher path. `run_setup`, `repair_venv`, `assess_venv_health`, `requirements_are_current`, `ensure_requirements_current` and `prove_required_imports` still exist. Their names are not migration defects. C's intermediate-state and UI assumptions require a native check. | Use engine registry and current runtime paths, pin all supported optional voices absent without their packages/models at first run, and preserve A repair and B/C recovery distinctions. For C judge actual missing/partial state, honest refusal and later health via the production path; explicitly distinguish headless checks from a desktop launch. Verify no unauthorized traffic in offline arms using an approved containment boundary. Proxy variables by themselves are not network-denial evidence. Never grant stage zero or download consent to an offline arm. Review named checks/records in `pass_requires` with negative and positive controls for missing steps/evidence and incorrect verdict. |
| `qualification/optional_engines.py:ENGINES, body` (9A-06) | Prerequisite and fingerprint hard-code `.venv/engines/qwen3/Scripts/python.exe` and its parent. A current sibling-only Qwen3 install can be reported missing, and an old directory can be fingerprinted instead of the live one. Kokoro/Chatterbox preflight only names models/reference files, so add the applicable current readiness checks when adapting. | Derive installed interpreter and fingerprint targets from `tts.engines.registry`, `uv_runner.engine_env`, and current per-engine readiness APIs. Use inert layouts for sibling-only/legacy-only or damaged installations with no model load. Keep the Windows scenario's reviewed engine/sample scope. Any real closure run needs separate owner approval. |

Adjacent inspection: `edge_low_memory.py` and `panel_run.py` drive the real panel via scenario-local inputs/output, and do not call the removed release methods, seed the old Python/wheel paths or use the pip-stop seam. The macOS `macos_native_dialogs.py`, `macos_visual.py`, `macos_kx10.py` and shared `macos_common.py` do not use `fresh_copy.py` or these Windows hard-coded interfaces. `fresh-macos` has no executable runner. Its signed REAL CLEAN procedure remains mandatory and is independently pending. Preflight the procedure against the current stage-zero, repair and consent flow before that run, including candidate quarantine handling and the current interpreter layout. No Windows adapter fix qualifies macOS.

### Windows Job Object retirement integrity (9A-02)

The minimal reproduction used AST-extracted `WorkerHost._end_job` / `_retired` with a fake terminated venv launcher (`wait` returns 1), finished readers, a stubbed handle waiter and a recorder for `_remove_temp`. There were no real process operations or file removals. Inputs and observed outcomes:

| `job.member_handles()` | Wait result | `act_members_ended` | Reported group | Removal attempted |
|---|---|---|---|---|
| raises `OSError` | unused | `None` | `GROUP_ENDED` | yes |
| `[]` | unused | `None` | `GROUP_ENDED` | yes |
| one handle, standing in for an incomplete snapshot | signalled | `True` | `GROUP_ENDED` | yes |
| one handle | unsignalled | `False` | `GROUP_ENDED` | no |

To reproduce in a regression, call those two production methods with the above stand-ins, record cleanup calls and assert the conservative outcome. Reproduce each lower-level enumeration loss with stubbed kernel calls in `ProcessJob.member_handles`: failed query, advertised count greater than returned count or buffer, failed `OpenProcess`, and failed/false `IsProcessInJob`. The baseline code returns `[]` on query failure, caps the reported list at 64 and silently drops handles it cannot prove. `ProcessJob.terminate` ignores the Win32 Boolean result. Current accounting alone cannot prove that a process has finished releasing resources. The higher-level probe injects incomplete snapshots and cannot establish OS-specific behavior.

Small correction: distinguish a proved complete snapshot (including genuinely proven empty) from incomplete/unavailable evidence. Hold identity-checked wait handles for every relevant job member, close each on every exit path, use one bounded budget and treat `WAIT_FAILED` separately from a timeout. Establish completeness across the enumeration-to-termination interval using reliable job-scoped observations and checked termination status. If membership can have changed and the final proof cannot account for it, retain the owned directory and report unconfirmed retirement. A failed process open is unresolved unless actual OS evidence proves that exact process ended. Keep kill-on-close as ownership protection and confirm its outcome separately. No global process scan or search by image name. Report termination proof, retention and the result of the exact directory removal separately, including a failed removal after confirmed termination. Never report a clean Cancel from a leader exit alone.

Regressions: full and truly empty controls, query failure, overflow/truncation and changing membership, open or membership proof failure, termination failure, timeout/failed wait, complete versus partial signalled snapshots, one-time handle closure even on errors, repeated end requests/use of the original worker result, and confirmed termination followed by refusal to remove that one directory. Extend `test_local_engine_worker.py` and the existing Job Object tests around `qwen3_process`. Preserve POSIX behavior and the Windows worker reuse/cancel contract. Required native Windows follow-up: under an authorized contained run, exercise a warm reused worker, Cancel during work with the real venv launcher and an owned descendant holding a temp file, observe the identities and each exit before the exact worker directory is removed, ensure the cancelled output is absent and a new worker can start. Keep a bystander process and directory unchanged. Use controlled fault injection for the uncertainty and deletion-refusal arms. Any actual desktop or engine run needs its own approval.

### macOS verification debt ledger

The report of 60+ failures and 17 media errors is historical shorthand. Keep the raw macOS probe/JUnit, exact IDs, current file revisions and baseline comparison as prerequisites to classifying any remaining aggregate. Windows does not have the Mac-only evidence directories. No test ID was inferred from counts.

| Family / identity | Classification and proposed resolution | Native check owed |
|---|---|---|
| `files/tests/test_dialog_containment.py` collection error | One module collection ID, before any test node exists. Historical Windows adapter imports `winreg` unconditionally at collection. Win32 low-integrity tests are genuinely Windows-only. Inspect portable pure assertions individually when adjusting import boundaries. Hook only the platform-dependent imports/tests, preserve their Windows assertions and the separate macOS native isolation contract. An additional skip allowance requires its own reviewed exact scope. | Collect the module on macOS, prove covered portable assertions still execute and Windows contents still execute on Windows. |
| `test_launch_crash_detection.py` ten exact fixture IDs | Historical unrecognized skip reason in `df8a`. Windows runner contracts, separately pinned in the policy regression. No other fixture debt is covered. | Same module on HOME-MacOS, ten exact accepted skips and remaining nodes executed with no unexpected skip. |
| `test_local_engine_worker.py` four `test_windows_*` bodies and `test_chatterbox_env.py::test_its_own_depth_rule_is_stricter_than_the_app_s_and_spares_a_ready_environment` | Earlier v0.8.2 Windows-only policy gap, already handled by the earlier `local-engine-windows-only` rule (Mac `4083`). No new exclusions. | Confirm current focused policy and exercise the POSIX counterpart when testing worker changes. |
| `test_long_paths.py`, 3 functions / 18 cases (`1d0e`); `test_omnivoice_layout.py` / `test_venv_recovery.py`, 35 functions | Historical before Phase 6. Windows path simulation and OS imports (`winreg`, `msvcrt`, `_winapi`) or forced Windows behavior. The summary records module-level counts, not the exact failing IDs. Host-independent path/transaction tests deserve explicit platform-shaped test inputs and real Mac counterparts. Only native Windows API checks are candidates for narrowly reviewed platform classification. | Recover the exact case manifest from Phase 6/5A–5B Mac evidence, run those portable cases and native macOS repair/recovery subsets, and verify Windows-only controls on Windows. |
| `test_optional_tts_setup.py` (48 functions / 87 documented IDs; `1686`: 5 failures and 81 errors, 47 functions) and `test_optional_setup_acquisition.py` (29 functions / 32 IDs) | Portable fixture and simulation debt, including `own_base_python` legacy location and Windows lock import. 31 acquisition cases were identical on the earlier 5C baseline. The 5D addition is `test_optional_setup_acquisition.py::test_the_spacy_install_holds_the_kokoro_runtime_lock_and_is_refused_while_a_worker_runs`; native behavior was reported proved. Exact remaining IDs require Mac evidence. Update host-appropriate managed interpreter and lock fixtures, retain native POSIX assertions and isolate explicitly Windows-only mechanics. | Re-run named Mac cases against repaired fixtures and compare IDs to retained FAILs. |
| `test_normal_exit_group_retirement.py` inherited own-base fixture | First-run window and optional setup paths use a shared legacy-layout fixture. Source identifies the three affected test functions as candidates: `test_an_optional_setup_whose_pip_exits_normally_succeeds_and_leaves_nothing_running`, `test_an_optional_setup_whose_pip_cannot_be_proved_ended_fails_once_and_says_why`, `test_the_first_run_window_completes_a_check_and_install_whose_pip_leaves_a_helper_on_its_output`. Confirm exact failing parameters with the Mac selection, historically identical on `0b19bea`. This is POSIX fixture debt. | Run the confirmed repaired POSIX cases with the appropriate routine or authorized desktop boundary. Preserve the original termination assertions. |
| `test_local_engine_worker.py::test_library_output_never_reaches_the_protocol` (9A-05 · Low) | Unresolved historical race. The test checks `host._stderr` immediately after receiving a protocol result; the stderr reader is a distinct thread. Mac `59a8` failed, `61dd` passed. A delayed reader reproduced it in Phase 8. The current assertion still has no synchronization. | Add a bounded event/condition triggered after the actual append, or close and join the owned reader if preserving the assertion's intent. Gate the reader deterministically in a regression and release it explicitly. Assert stderr contains noise and protocol still yields valid PCM. No sleeps or retries. Verify on HOME-MacOS with the existing POSIX stub. |
| Historic M4B/FFmpeg and other aggregate fixture debt | Historical media preflight errors and fixture debt, not a platform waiver. Raw node IDs, build fingerprints and attribution on the current image are unavailable here. The exact census remains open. | Recover the native logs and qualify the actual FFmpeg capabilities required by those routes. Rerun affected named tests before any full qualification. |

### Reduced heavyweight admission (9A-07)

This is a deferred qualification prerequisite. `GATE.md` and the Revision 6 amendment define the reduced scope. `helpers/execution_plan.py::admit` re-resolves selection, not permission. `verify.py::main` resolves the plan and calls `_execute_run`; `GateRun.check_scenario` and `run_acceptance` call the routine boundary before starting stage-owned subprocesses. `helpers/routine_context.py` refuses cooperating routine launches, and `files/tests/routine_effects.py::admitted` currently returns False. Stage supervision and interrupted records already exist. The Windows native-input mutex and macOS desktop lease guard adapter activity only, and do not serialize all heavyweight runs. Inspect their primitives for reuse where applicable, without applying the desktop lease as the machine-wide authority.

- One owner-supervised attempt. Resolve and display exact clean candidate SHA/tree, policy/plan identity, platform, named mode/scenario or expressly selected heavyweight nodes/effects, network permission and wall/stall budget. Accept one interactive owner authorization for that exact attempt at the orchestrator. Reject mismatch, unavailable identity, non-interactive/unapproved entry and expiration. Consume it at admission after securing the lock. Failure, rejection after admission, interruption and crash require fresh authorization for another attempt. Do not add a grant store, environment opt-in or delegated authorization.
- Serialize at the OS level across checkouts before starting work. Windows A5-W needs one verified machine-wide named kernel object and protected recovery record in the approved D-1 checkout. No per-checkout fallback. macOS A5-M needs a safe machine-common lock location, owner approval of the exact location and a native cross-checkout proof. Keep macOS heavyweight starts blocked until that proof and approval. Hold exclusivity through child cleanup and terminal evidence, including explicit interrupted or unresolved cleanup states.
- Keep the admission decision in the existing gate and its reviewed stage-start boundary. Cover full, named qualification, release-required withheld heavyweight nodes and native acceptance when actually launched; `--plan`, data readers, and ordinary focused modes retain their behavior. Heavy roots and child helpers must not acquire authority by unsetting the routine marker or direct invocation. Bind only the specific owned stage/child to the gate's attempt. Preserve declared synthetic stand-ins and refusal of real work in routine sessions.
- Write candidate/scope/start, admitted attempt, owned identity, exit, interruption/timeout and cleanup evidence using the current run store and supervisor. Retain incomplete evidence and owned scratch after interruption. Recover manually with verified ownership and termination state, never by process name, and refuse a new run while recovery is unresolved. Preserve older sealed results.
- Test through targeted nodes in `test_execution_plan.py`, `test_verification_gate_contract.py` and `test_verify_evidence.py` using inert stage sentinels. Cover positive one-shot and negative wrong SHA/tree/scope/effects/network/platform, no-authorization/busy or unavailable lock, cross-checkout and cross-process contention, interrupted/stale records, timeout, no replay, no out-of-scope child and no false PASS. Native lock proofs use inert contenders on both platforms after any needed lock-location approval. Real heavyweight launch still needs run-specific approval.

Keep admission as a separate implementation/review checkpoint from the runner migration. The runner can be implemented and tested with inert controls first. Both the reviewed runner and reviewed admission are dependencies of the actual named fresh installation run. Neither one grants its authorization.

### Prioritized assignment and acceptance order

| Priority / finding | Implementer and exact boundaries | Acceptance / dependency / authorization |
|---|---|---|
| P0 / 9A-01 High | Claude Code. `qualification/fresh_windows.py`, `fresh_copy.py`, relevant scenario policy and focused tests. Adapt the Windows runner per the table. | Focused stand-ins exercise A/repair/B/C routing, archive contract, stop/recovery and verdict completeness. Codex independently verifies. Native HOME-PC follows 9A-07, exact candidate/ZIP and specific setup/network/desktop authorization. |
| P0 / 9A-02 High | Claude Code. `scripts/tts/qwen3_process.py`, `local_engine_host.py`, focused Windows worker and Job Object contracts. | Complete proof or explicit uncertainty, correct diagnostics and conservative cleanup, adversarial controls above. Codex re-verifies. Native HOME-PC requires a separate owned cancellation/cleanup scenario approval and applicable admission. |
| P0 / 9A-07 qualification prerequisite | Claude Code once scope is reviewed. `verify.py`, `helpers/execution_plan.py`, `routine_context.py`, existing supervisor/run store and targeted gate contracts. | Prove the reduced one-attempt serialization and failure record with inert controls. Mac machine-common location proof and approval separately. Review before real application. |
| P1 / 9A-03 qualification blocker and 9A-05 Low | Claude Code for cross-contract fixtures and collection, Codex for the isolated stderr test when assigned. Files and proof obligations in macOS debt ledger. | Recover raw Mac records first. Exact IDs and baseline attribution, portable cases genuinely execute, Mac narrow rechecks and Windows positive controls. Desktop/effect checks require separate approvals. |
| P1 / 9A-06 qualification blocker | Claude Code, adjacent `optional_engines.py` only and focused fixture coverage. | Sibling environments and fingerprints correct. Independent review. Windows native engine evidence depends on 9A-07 and separate approval. |
| P2 / 9A-04 suspected | Codex review and bounded correction only after confirmation. `scripts/shared/bootstrap.py::_ask_download_consent`, separately compare `show_repair_dialog`. | With specific owner consent on HOME-MacOS, use a disposable candidate copy and a non-installing entry to the real Tk consent call, deny outbound network, capture screen/work area, dialog bounds and actual text/buttons on the hidden-root route, select **No**, record false/declined with no writes/download, and compare to a consent prompt whose existing repair parent is visible. If clipped, correct only the confirmed branch, repeat the native No experiment and run a standalone Windows call-contract control. |

Codex independently re-verifies the implementation checkpoints and assesses final test and release integrity after the patch set is stable. Native tests, old failures and blocked scenarios remain in the ledger. The accepted early launcher status and provisional Unicode bytecode outcome stand. Long-path-disabled Windows and standard-user operation on either platform stay UNVERIFIED. Historical D-2 through D-4 housekeeping and all associated resources stay pending.

### Verification retained at finalization

| Windows record | Evidence and elapsed time |
|---|---|
| `2026-11-29_141703_focused_071d` | 187.25 s, historical Phase 8 focused PASS. Read the actual probe for the ten exact passing Windows IDs. |
| `2026-11-29_162221_focused_a98f` | 12.328 s, RED. New policy test alone plus required guards, 13 passed and one failed on absent rule. |
| `2026-11-29_162304_focused_1115` | 23.36 s (pytest 13.43 s), GREEN. `test_macos_p1b_gate.py` and `test_launch_crash_detection.py`, 74 passed, zero skips. The approved policy code and test selection are byte-identical to this run's relevant inputs. |
| `2026-11-29_162652_quick_5699` | 8.297 s, PASS on the initial records. Finalization changes only documentation. This is bounded evidence reuse, with fresh link/diff and policy checks for the finalized record. |

The changed production/gate-wide selection is not presumed within routine budget. The prior over-budget Phase 8 component and withheld heavyweight obligations stay open. No changed-mode execution, full gate, native experiment or release artifact build is part of finalization. Preserve raw logs locally. Tools used were the existing PowerShell/Git/Python environment, local evidence, focused and quick gate, and applicable local documentation, planning, code review, debugging, Git and TDD guidance. GitHub read-only metadata was used during the original orientation. No new capability or agent was installed or delegated.

## Phase 9B-1 implementation dispositions (Claude Code, 2026-11-29; for Codex's independent re-verification)

Added after the findings above, which stand as written. Nothing here marks a finding independently resolved: each is **implemented, awaiting Codex's re-verification**, with its native evidence still owed. Start `eef84a21b7894a85f090fbdeb70092ca1b30b85a`; HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. 9A-03, 9A-04, 9A-05 and 9A-07 were not touched.

| Finding | Commit | Disposition | What it does not establish |
|---|---|---|---|
| 9A-02 Windows Job Object retirement integrity | `9465b86` (Group B) | Implemented. `ProcessJob.capture_members` returns a `Membership` that is complete only when the id query succeeded, the job's assigned count equals the ids listed and fits one reading, every listed process was opened, proved a member (`IsProcessInJob`) and none joined while it was read (`TotalProcesses` unchanged). `ProcessJob.end_and_confirm(deadline)` always terminates and checks `TerminateJobObject`'s result, waits for every held member within one shared budget (`WAIT_FAILED` kept apart from a timeout), reads the members again after termination so a process that joined in between is opened, proved and waited for (one that joined and cannot be found is unaccounted), requires no active process afterwards, never raises and closes every handle it opened exactly once. `WorkerHost._end_job` reports `GROUP_ENDED` only on that proof plus the reaped launcher, else `GROUP_REMAINING` (the existing unresolved-retirement route); `WorkerCleanup` records termination proof, retention, the removal attempt and its result separately; a failed removal after a confirmed end is `temp-remove-failed`, never cleanup. `member_handles` and `wait_members_ended` are replaced. | No native run of the changed retirement. The 86ebf7d native evidence is not reused. |
| 9A-01 Windows fresh-install qualification runner | `4da0c86` (Group A) | Implemented in `qualification/fresh_windows.py` and `fresh_copy.py` per the adapter table above; details in the Group A commit and `files/tests/test_windows_qualification_adapters.py`. Retired interfaces replaced: `release._uncommitted_changes` → `uncommitted_changes`; `_write_archive` / `_validate_archive` → `select` + `write_archive` + `validate_archive`; `scripts/requirements.txt` → the root and registry engine `pyproject.toml`/`uv.lock` set; `--stop-after-pip` → `--stop-at-base-sync`; the pip-wheel and legacy-interpreter seeds → `uv_runner.uv_exe`, `mirror_archive`, `managed_python_home`, `cache_dir`. `pass_requires` raised to 60 checks / 11 runs. | No archive of a release candidate, no stage 0, setup, stop, repair, offline recovery or desktop launch was run. The scenario is not PASS. |
| 9A-06 Windows optional-engine qualification adapter | `4da0c86` (Group A) | Implemented in `qualification/optional_engines.py`: each engine is the environment the application selects (`kokoro_env`/`chatterbox_env` `env_dir` and `assess`, `qwen3_runtime.venv_dir`, `venv_python`, `environment_status`), required to be this version's `.venv-engines/<engine>`, ready and with its interpreter; an earlier version's engine is BLOCKED; the selected environments are fingerprinted. Engines, voices and samples unchanged; `pass_requires` 78 checks (two more `installed ` fingerprints). | No engine, model or synthesis was run. |

**Design choices for planning review.**
- *Archive binding (9A-01).* The runner builds its own deterministic Windows archive of the exact HEAD it qualifies, with the packager's interfaces, into its run evidence (never `dist/`), and records its SHA-256, member count, tree and toolchain in `identity.json` beside the HEAD. When this commit's candidate pair exists (`dist/candidates/<tag>-<commit12>`, read only through `release.verify_pair`), the archive must be byte-identical to the candidate's Windows archive (a check); otherwise the SHA-256 is logged for the release qualification to compare. No release archive was built in this checkpoint.
- *Independence of the audit.* The expected member set is derived from `git ls-tree`/`cat-file` of the commit with its own checkout rule, and what may never ship is refused by rules of its own even when the expectation is faulty. A routine test shows the two derivations agree on the checked-out commit.
- *Network denial in offline arms.* The child's audit hook (`common.no_network`), refused consent and the refusal of any uv command without `--offline` are the denial; proxy variables are one more layer. No OS firewall rule was added (that would be a security-policy change).
- *Stop identity.* The stop is asked through `bootstrap.request_setup_stop` only once `bootstrap._RUNNING_PIP` is the exact base sync command `is_base_sync` named and the OS process list shows it as setup's own child; no production name changed.
- *Earlier-version engines (9A-06).* A legacy-only Qwen3 the app would still run is BLOCKED rather than qualified, because it is not v0.8.2's engine.

**Newly found pre-existing failures (not fixed; Phase 7 test debt, outside 9B-1).** `test_qwen3_packaging.py` cannot be collected (imports `commit_everything`, removed by `c62d99a`); `test_epub_retirement.py::test_no_archived_path_appears_in_the_built_release_file_list` reads the removed `release._is_excluded`; `test_macos_p1b_containment.py::test_kx9_every_direct_spawn_is_the_ownership_helper_a_routed_wrapper_or_named` does not list the `release.toolchain` spawn. Focused runs `0596` and `5a41` that hit them are kept as FAIL.

**Native verification owed.** 9A-02: under an authorized contained run, a warm reused worker; Cancel during real work with the real venv launcher and an owned interpreter descendant holding a temporary file; identities and each exit observed before the exact worker folder is removed; no cancelled output; a new worker starts; an unrelated bystander process and folder unchanged; controlled fault injection for the uncertainty and refused-removal arms. 9A-01: the named `fresh-windows` run (A, repair, B, C) on the exact candidate after 9A-07 and the owner's setup, network and desktop authorization. 9A-06: the `optional-engines` run on HOME-PC's installed sibling engines after 9A-07 and approval.

**Routine evidence (HOME-PC; formal gate runs kept in `files/dev-work/verification-gate/outputs/`).**

| Run | Scope and result | Elapsed |
|---|---|---|
| `2026-11-29_165952_focused_0596` | Group B, FAIL kept: collection error in `test_qwen3_packaging.py` (pre-existing, above); nothing executed. | 13.6 s |
| `2026-11-29_170139_focused_5a41` | Group B, FAIL kept: 1339 passed, 2 failed (the two pre-existing `release`-internals tests above), 243 skipped. | 188.9 s |
| `2026-11-29_170651_focused_ec5f` | Group B, PASS: 21 modules, 1082 passed, 225 skips within policy. | 173.7 s |
| `2026-11-29_173606_focused_beea` | Group A, PASS: 12 modules with the gate-contract module by its 169 routine nodes; 822 passed, 48 skips within policy (none in the new module). Its two declared heavyweight nodes (the synthetic-tree scenario BLOCKED test and the m4b-scaling one) are qualification obligations, not run. | 559.5 s |
| `2026-11-29_174837_quick_119e` | The checkpoint records, PASS: the five documents, links, policy JSON, five exactly pinned uv projects with offline lock checks, config, import smoke and the coverage inventory. Only this run's id was written into the records after it. | 10.1 s |

Direct targeted runs before the formal ones: Group B 35 new cases (RED against the original code: 34 of 35 fail, the four independent rows on `group='ended'`; 16 one-change mutants each killed, no-change control 35 of 35); Group A 66 new cases (RED against the committed runners: 65 of 66 fail, the one pass being the gate mechanism under the old policy; 35 one-change mutants each killed after one added negative case, no-change control 66 of 66). The quick gate and the formal focused runs are the only gate executions; no changed-mode, full or qualification run, native experiment or release archive build was made. The over-budget changed-mode selection stays outstanding for final qualification.

## Phase 9B-1 independent re-verification

**Disposition.** The Windows worker source correction and its routine Windows controls are acceptable. The Windows runner migrations, archive checks, seed identity and selected sibling-engine preflight are acceptable within their measured scope. Phase 9B-1 as a whole is **not yet acceptable as the source and routine-verification baseline for native qualification**. The shared scenario verdict validator, the identity and outcome of the interrupted sync, and the offline and recovery contracts still require planning disposition. The native scenarios remain **NOT RUN**. The original findings and implementation records above retain their historic status.

**Identity.** The D-1 Windows checkout and a fresh fetch of origin/0.8.2 both started at `c8e5a96cbfff196db123f0ac30aa35affc17587c`. `eef84a21b7894a85f090fbdeb70092ca1b30b85a` is its ancestor through `9465b864bc69f32ce04272869aa6fa3dc499f092` and `4da0c861b73dbec291d6a2b066d7d522af60c52f`, in that order. The tracked tree and index were clean. The existing untracked `files/run-temp/` tree was present. The daily-use checkout was left in place. This review compared the complete 21-path remediation diff and inspected the deployed paths, assertions and retained records. It did not perform the remaining comprehensive v0.8.1-to-v0.8.2 review.

### 9A-02 Windows worker retirement

- The four original failure shapes now report unresolved retirement and retain the worker directory. The formal focused run drove the real `WorkerHost._reap_quietly`, `_end_job`, `_retired` and `_settle_temp` paths on a stand-in launcher and production `ProcessJob`. The kernel stand-in supplies ctypes query outputs, handle operations and wait codes. It does not make the retirement or cleanup decision. Independent controls covered a failed or raised query, advertised empty or truncated list, partial signalled list, unsignalled handle, duplicate PID, open and membership failures, PID reuse outside the job, membership growth, failed termination, `WAIT_FAILED` and shared timeout budget. They also covered one close per acquired handle, repeated end requests, an unreaped or failed launcher wait, a missing job, retained directories, a refused deletion after confirmed termination and the unrelated bystander.
- Microsoft describes the PID list as current association and `TotalProcesses` as a lifetime count. A lifetime total can include associations that failed a limit, so equality with the distinct held identities is a deliberately conservative requirement. `TerminateJobObject` applies to currently associated processes and acts like `TerminateProcess` for each member. Process termination can wait for I/O and a process handle provides the documented signalled endpoint. Holding a process handle also prevents reuse of its PID. The documentation supplies no resource-release barrier for a previously unobserved member solely through the PID list or `ActiveProcesses`. It also supplies no affirmative guarantee about the narrow interval between the last capture and final accounting. A synthetic final count increase with zero active members and a synthetic historical shortfall both passed the reviewed candidate. They establish missing proof in the algorithm. No OS timing window or exploit was reproduced. [Job object accounting](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information) · [Process ID list](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_process_id_list) · [TerminateJobObject](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-terminatejobobject) · [TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess) · [Process identity lifetime](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_information)
- Five new source controls were RED. The final accounting now reconciles the lifetime count with distinct held identities and the previous observation. A duplicate PID within one snapshot is incomplete. The launcher-wait exception previously skipped `release`. Retirement now calls it in a `finally` and reports uncertainty. Kill-on-close remains an ownership backstop. The first conservative patch retained folders in two normal orderly Windows stub cases because it waited for the launcher before capturing membership. The end path now holds the identities before sending exit or EOF. Those normal controls, warm reuse, cancellation, bystander preservation and unresolved reporting passed after the correction. An unproved end also detaches and retains the host's separate fallback chunk folder. The POSIX capture and retirement route has no behavioral change from this correction and still needs the native macOS rerun.
- Later native Windows experiment after exact authorization and reviewed admission. In a disposable candidate run on the real sibling environment, warm and reuse the actual venv-launched worker, then cancel during an in-flight chunk while an owned descendant holds a test file open in that worker's temporary directory. Record job member PID and creation identity, the actual launcher and interpreter images, stop and individual process-handle signalling times, launcher reap, deletion timing and the worker's Cancel status. Measure the 2 s Cancel bound, including the shared 1.5 s job/launcher wait budget and the bounded output drain. Confirm the cancelled output is absent, a new worker starts and succeeds, and an unrelated process and directory survive. Add orderly warm release and contained uncertainty/deletion-refusal controls, with distinct reporting for retained folders and failed deletion after confirmed termination. Preserve evidence if ownership or release cannot be proved. The `86ebf7d` native evidence covers that older implementation only.

### 9A-01 Windows fresh-install qualification

| Area | Independently checked or corrected | Remaining qualification or correction |
|---|---|---|
| Archive | The current runner uses `release.resolve_commit`, `uncommitted_changes`, `select`, `write_archive` and `validate_archive`. It holds packaged tracked inputs to HEAD and derives member bytes and modes independently from Git's tree and blobs. Separate rules reject forbidden folders, file types and extra paths. The runner validates the three version declarations, developer mode, Windows launcher CRLF and regular executable mode, the root and engine project/lock members and 18 approved WAVs. Quick checked all five locks offline. The original independent audit accepted a duplicated byte-identical member. It now rejects duplicates, case aliases and traversal components, uses the independent exact recording list, and refuses to extract after failed audits. A trusted existing candidate must agree on commit, Git tree, version and actual Windows archive SHA-256. The binding controls use synthetic files only. | The real named candidate was absent in D-1. Later record the actual archive SHA-256 and compare the eventual Windows release archive to it even when the runner originally deferred binding. A mismatch requires investigation and appropriate requalification. The runner checks lock membership and bytes. Lock consistency is separately covered by the five offline checks. |
| Stage zero and seeding | Relative answers resolve against the extracted copy and must name its managed interpreter. Spaces, Unicode, other interpreters, a link inside the copy and malformed answers were challenged. Absolute traversal normalized back to the expected path and a missing closing quote were accepted before the bounded correction. Reparse points now fail within the copy. B/C originally logged a BUILD value without validating it, and C did not require the copied mirror hash. Both now require pinned uv and mirror bytes, the exact BUILD stamp, the interpreter at the contained path, its full runtime version and the headless standard-library probe before setup uses it. Copying rejects reparse sources and destinations. Wrong/missing stamps, wrong full version and failed child exit are inert controls. | Native stage zero must still prove the actual managed interpreter and Tk. Verify the actual A-to-B/C inputs, B's cache sufficiency, and C's lack of package cache, FFmpeg, sentence data, environment and readiness. Stage zero does not run for the offline arms. |
| Offline | The copy hook refuses audited non-loopback Python connect/sendto and external `getaddrinfo`. A controlled `sys.audit` probe demonstrated those refusals, and allowed loopback, wildcard bind and the legacy resolver event without performing socket operations. The consent seam returns No for bootstrap download requests, while `RunnerSeam` rejects uv commands without its offline CLI flag or environment setting. uv's flag is its own process behavior. Python, native imports, separate executable calls, child interpreters and descendants do not share an enforceable network boundary. `Fresh.env` gives an isolated profile/PATH and points proxy-aware callers at loopback. `venv_check` and FFmpeg executable probes run separately. Production Windows disables the package-manager route. Portable FFmpeg can call urllib directly through the loopback proxy without invoking the bootstrap consent seam. A missing FFmpeg in C can therefore attempt a connection without a corresponding hook entry. | Claude Code should bind a later approved, per-run offline environment that denies egress for A-repair, B and C-offline and provides no forwarding loopback proxy. Prove it with inert parent/native-child controls before those arms. The named C online recovery gets only its separately declared setup network allowance. If planning instead accepts in-process checks for this scenario, explicitly refuse and record portable FFmpeg acquisition and any uncovered native download path in the offline copy, and narrow the claim. The current checkpoint did not change any security settings. [Python audit-hook scope](https://docs.python.org/3.12/library/sys.html#sys.addaudithook) · [uv CLI offline mode](https://docs.astral.sh/uv/reference/cli/) |
| Interrupted base sync | The watcher matches the full registered command of a copy-owned locked base sync, excluding an engine project or scoped repair. The result now names the exact executable, project and environment and refuses to request stop for a process that has ended or lacks ownership evidence. Selected stand-ins exercise wrong program/project/environment/command, an already-ended or unseen child, missing production stop answer, wrong runner code, late answer, reported descendants and false readiness. The synthetic registry swap observed PID 9001 and routed the stop to 9002 through the mutable slot. The current production setup ordinarily runs one synchronous package operation at a time. The swap establishes an attribution gap in the seam, without evidence of native PID reuse. In production a process can also exit between the poll in `request_setup_stop` and the poll in `_end_owned_pip`. The stop latch alone can give `PIP_STOPPED` without proving termination was caused by that request. The point-in-time descendant scan follows parent PIDs and treats a failed initial enumeration as empty. A descendant may also outlive an intervening parent between snapshots. | Claude Code should use the existing tracked `Popen`/handle and scope the stop to the same operation while checking registration. Record the actual termination outcome and durable identities of its descendants, with explicit unknown and already-exited outcomes. Treat failed snapshots, ended-before-stop, a changed registration and incomplete retirement as unproved. Keep normal setup names and existing Windows ownership. Later witness the actual locked sync while running, force the stop, capture its quoted outcome and process-tree retirement, and prove no readiness followed by successful offline retry. |
| Scenario C | Production first creates and validates `.venv` with a separate uv command before it reaches package reconciliation. A runnable interpreter is consequently expected if that prerequisite succeeded and the intended package-cache miss was reached. It is not guaranteed for all failed setup transactions. The runner currently returns early if the interpreter fails to run, and its headless next-start branch omits the launcher's earlier handoff when the environment is absent or unusable. Presence of imports alone cannot establish readiness. | Claude Code should record the observed failure stage/reason and classify absent, partial/nonrunnable, runnable with missing packages, and complete files without receipt/import proof. For absent or nonrunnable state, prove safe restart/repair through the appropriate production handoff. For a usable incomplete environment, prove honest offline refusal and consented reconciliation on restart. Treat safe early refusal as a product outcome distinct from the intended cache-miss scenario. Withhold a qualification PASS until both the intended failure and actual recovery are observed. Check readiness and import proof after recovery, and report explicitly whether sentence data is still deferred. |
| Verdict | `Fresh.act` now checks exit 0, completion, mode, offline flag, copy, app root and interpreter, and refuses conflicting records. Individual stop/receipt helpers reject missing evidence. The runner still assembles its verdict from checks it wrote. The gate verifies outer exit/status, minimum check/run counts, family prefixes and HEAD. At 60/11 and 78/6, a fabricated record of repeated prefix names, duplicate child labels, nonzero timed-out children and an identity file lacking scenario passed the real shared evidence validator for each scenario. This control did not launch a scenario or produce a sealed PASS. | Claude Code should replace count-only families for both scenarios with exact unique required checks and exact child labels, allow only explicitly conditional extras, and reconcile child terminal state, exit, result/identity artifacts and verdict claims. Require exact scenario, platform, candidate/tree and Windows archive identity. Apply the same requirements at the gate and when accepting retained evidence. Cover duplicates, missing or foreign names, failed or missing results and contradictory status using named routine gate controls. Keep the two withheld nodes excluded. |

### 9A-06 Optional Windows engines

The observed selector uses the application readiness contracts for Kokoro, Chatterbox Turbo and Qwen3. Engine identity and receipts tie the sibling environment to this copy's pinned managed Python and engine lock. The adapter confirms that the selected interpreter exists and fingerprints the selected path. With only an earlier Qwen3 environment, the app may use it for migration and the scenario is BLOCKED. An admitted environment stays in its own location and the scenario never repairs it. No voice or text/sample scope changed. The six voices remain Kokoro Heart and George, Chatterbox Female 1 and Male 3, and Qwen3 Ryan and Male 2. Inert controls exercised absent, unready, missing interpreter, legacy-only, and ready siblings beside legacy. The runner now refuses a successful sample claim from a child that exited nonzero.

The missing-model preflight tests directory existence. A present but empty or incomplete tree can reach the panel and fail with its own missing-asset diagnostics. The existing preflight proves location, configured home and receipt, with an interpreter file present. Native runtime identity and exact image selection still need evidence. Before a native attempt, use the production voice-readiness/asset checks for the six exact voices and record the selected executable, exact model/reference files and device for each run. Qualify genuine missing prerequisites as BLOCKED. The six fingerprint roots are models, the three selected environments, Chatterbox conditionals and the cloned references. The existing inventory compares relative names and sizes while ignoring `.pyc` and `.lock`. A same-length replacement took the same digest in an isolated control. The check now names what it measures. To claim unchanged bytes, independently hash the exact files used by the six cases and any protected cache writes under review, comparing the full SHA-256 and exposing read failures before and after. A whole-tree claim requires coverage of every included file. Keep the sample decoding, chunking, one-worker, timing and memory records, and owner listening obligation pending. The panel hook has the same process-only network limit as above. Native six-sample qualification requires separately approved offline enforcement and no repair or installation.

### Historical tests and 9A-05

The Phase 7 packaging migration `c62d99a` removed the test helper `commit_everything` and production `release._is_excluded`. Qwen3 now checks the real committed selection and exercises synthetic archives. Force-committed runtime artefacts outside scope stay absent. Environment content committed inside `scripts/` is refused by the packager. The EPUB retirement test checks both actual platform selections and a tracked synthetic retired path. The stage-zero test exposed the same obsolete helper and now checks that its bootstrap assets ship and downloaded files stay out. The KX9 inventory accounts for `release.toolchain` specifically. Git's `--version` command is developer packaging and qualification metadata, outside the application's contained path. Source and callers were checked before adding the entry.

The bounded correction commits are `6a656bfea2608850de9d3dd39cbeb202f47f596c` (historical packaging/containment tests and stderr observation), `0954d4f3ae371445468bdddbd581267d3d5a38eb` (Windows worker retirement), and `5567123e5e6d973e6ce72591eb4c62b4ea4f5015` (adapter inputs and records, including the stage-zero packaging test). The final focused run and the source quick run have the same scoped tree digest.

The noise stub logs both native fd-1 and Python stdout chatter during synthesis. The test holds the actual stderr reader's append with events, receives exact float32 PCM, then releases the reader and waits for the append. It checks that the real protocol parser never received chatter. This deterministically reproduced the timing gap in the original immediate assertion and verified the correction through the real Windows stub; the test's production host/worker channels stay in use. The POSIX test now uses the same seam. Native macOS re-verification remains owed.

### Routine evidence and protected resources

The earlier formal records were read directly. Group B logged a collection error in `0596` and 2 failed, 1,339 passed, 243 skips in `5a41`, which also had unexpected skips. `ec5f` passed with 1,082 passed and 225 policy skips in 173.704 s. Group A `beea` passed with 822 passed and 48 policy skips in 559.547 s. Quick `119e` and `219b` passed in 10.110 and 10.015 s. The results identify their historical working trees, including in-scope uncommitted changes. They are not sealed results on the starting or final review commit. The retained no-change mutation controls reported 35/35 and 66/66. Group B's retained RED is 34/35 and the 16 mutants are killed. Group A's reported RED is 65/66 and the retained mutation batch leaves C02 alive until the final single rerun kills it with the explicit wrong-project/unchanged-environment assertion. The mutation harnesses inject changes into the loaded production modules and record the asserting node. The review inspected the records and independently ran targeted controls, without repeating the batches. The retained Group A RED total is reported evidence, with no separate raw aggregate RED log identified in the retained folder.

| Independent formal run | Result | Gate elapsed |
|---|---|---:|
| `2026-11-29_181256_focused_662f` | FAIL. Qwen3 collection error. | 10.859 s |
| `2026-11-29_181424_focused_e0d7` | FAIL. Both other historical nodes failed, 13 passed. | 13.297 s |
| `2026-11-29_181550_focused_ae1b` | FAIL. Initial fixture staging included deliberate untracked contaminants and the stderr stimulus waited before synthesis. 30 failed, 28 passed. | 50.141 s |
| `2026-11-29_181737_focused_cd8c` | PASS. All three assigned repairs and delayed stderr control, 58 passed. | 41.421 s |
| `2026-11-29_181932_focused_6b8f` | FAIL. Five new Job Object cases failed on the reviewed source, 13 passed. | 12.093 s |
| `2026-11-29_182141_focused_4398` | FAIL. First conservative patch exposed two orderly Windows close regressions, 80 passed, 21 policy skips. | 26.375 s |
| `2026-11-29_182348_focused_0d7b` | PASS. Windows worker and adapters with named gate verdict controls, 167 passed, 21 policy skips. | 31.156 s |
| `2026-11-29_182940_focused_db97` | PASS. Bounded adapter changes and Job Object regression, 174 passed, 21 policy skips. | 51.265 s |
| `2026-11-29_183132_focused_8c40` | FAIL. Stage-zero packaging helper defect, 13 passed. | 11.922 s |
| `2026-11-29_183230_focused_9175` | PASS. Final worker, adapter, stage-zero packaging and named verdict controls, 176 passed, 21 policy skips. | 51.547 s |
| `2026-11-29_183549_quick_5fe7` | PASS. Five canonical documents, relative links, policy/config, five offline lock checks, import smoke and process cleanup. | 8.235 s |

The final selections used the D-1 interpreter and the formal gate. The exact withheld names remain `test_a_phase_8_scenario_is_blocked_without_its_network_grant_or_the_application` and `test_the_m4b_scaling_scenario_runs_its_runner_and_is_blocked_without_the_application` in `test_verification_gate_contract.py`. Their declared effects were not run. All historical FAIL, BLOCKED and NOT RUN results remain in place. None of the runs started an engine, performed a real fresh setup or used a desktop. D-5 files, models, environments, audio, caches, dist, historical scratch and the D-2 through D-4 deferred resources were outside edit scope. No real distributable release pair was built.

The retained implementation evidence's own before/after inventories measured names, sizes and mtimes. The independent comparison checked SHA-256 on 156 specifically reviewed retained evidence files from the first independent inventory through the post-change comparison, with unchanged metadata for the inspected protected root entries. This was not a recursive content audit of the protected resources. Failed-run scratch and sealed evidence were retained under the existing policy. The new raw input/output and sanitized evidence are local and unstaged. Tools used were PowerShell, Git and the existing Python/pytest environment, formal gate and local evidence, plus official Microsoft, Python and uv documentation. The agent applied its installed skills for review, debugging, tests, Git and documentation. Connector discovery was read-only.

### Phase 9B-2 entry and final review obligations

Send this checkpoint to planning first. Assign the bounded follow-ups in the table to Claude Code under explicit implementation scope, with Codex re-verification. In particular, the shared PASS validation and actual stop attribution must be settled before admitting real fresh-Windows or optional-engine qualification. Admission can be developed and tested with inert stages after planning approval. It does not make an unqualified scenario ready.

1. Use the reduced 9A-07 design in the existing gate, plan, run store and supervisor. One owner-supervised interactive authorization displays and binds the exact clean candidate SHA and Git tree, resolved policy and plan, actual platform, named scenario or node scope, explicit effects, network permission and wall/stall budgets. Acquire the verified machine-wide lock first and consume that approval once at admission. Refuse mismatch, expiration, missing or replayed authorization, busy/unverified lock, and direct heavyweight roots or helpers lacking the owned stage binding. Keep plans, ordinary modes and synthetic fixtures usable.
2. On Windows use one consistently named `Global\` kernel mutex with an explicit security descriptor and a protected recovery-record directory **inside the approved `C:\ACT-Dev` checkout**. A5-W leaves the exact mutex name, ACL and subdirectory to the implementation review. Prove the same mutex and record are seen from separate checkouts and the intended agent/process contexts. Refuse unavailable lock or records, unsafe control paths and abandoned ownership with unresolved evidence. A checkout-local fallback fails the contract. Hold the mutex through terminal evidence and child cleanup. [Windows kernel namespaces](https://learn.microsoft.com/en-us/windows/win32/termserv/kernel-object-namespaces)
3. On macOS obtain owner approval for the exact stable, machine-common protected lock location and prove exclusion across separate checkouts on HOME-MacOS, including crash/abandonment. Per-user temporary storage and the existing desktop lease do not give machine-wide admission. Keep native heavyweight starts blocked on that platform until the proof and approval exist.
4. Retain admitted scope, deadlines, child identities and stage outcomes, with honest terminal, interrupted, timed-out and unresolved-cleanup records. Manual recovery must verify exact ownership and termination and preserve evidence. A later attempt needs a fresh owner authorization. Exercise contention, identity/scope/network/effect mismatch, direct entry, timeouts, orphaned ownership, interrupted evidence and replay with inert sentinels before a native qualification request.

Still owed are the separately authorized Windows worker, fresh-install and optional-engine experiments, native macOS stderr re-verification, 9A-03 exact fixture and collection reconciliation, the approved-scoped 9A-04 macOS consent placement test, and clean native macOS qualification. The complete released-baseline diff, dependency and provenance review, end-to-end native matrix, the over-budget changed/component checks, the withheld heavyweight nodes, full verification, candidate archive identities and final release-evidence reconciliation remain comprehensive review work. Earlier launcher status and the provisional Windows Unicode bytecode disposition remain as recorded. Long-path-disabled Windows and standard-user operation on either platform remain UNVERIFIED. The next action is planning review.

## Phase 9B-1F implementation dispositions (Claude Code, 2026-11-29; for Codex's independent re-verification)

Added after the independent record above, which stands as written. Nothing here marks a finding independently resolved: each follow-up is **implemented, awaiting Codex's re-verification**, and both native scenarios remain **NOT RUN** (now BLOCKED by design, below). Start `3ef5d8804ef1f03d082d627f687ba19b2fb2c63f`; HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. The accepted 9A-02 worker correction and the corrected historical tests were not changed; 9A-03, 9A-04, 9A-05 and 9A-07 were not touched; Phase 9B-2 was not begun.

| Assigned follow-up | Commit | Disposition | What it does not establish |
|---|---|---|---|
| Shared scenario verdict and retained evidence | `0954817` (Group A) | `pass_requires.exact` for `fresh-windows` and `optional-engines`: every check by name (no count or prefix acceptance), every child run by label with the result fields it must show, the platform and the identity sections. One validator, `runstore.exact_scenario_problems`, serves the gate (`verify.scenario_evidence_problems`, given `scenario_context`: HEAD, Git tree, policy SHA-256, platform) and the retained-evidence reader (only over sealed files, and only with the gate's own `scenario-evidence` check). It refuses duplicate, missing, foreign or failed checks; duplicate, missing, foreign or unsafe labels; a child that timed out, exited nonzero or left no readable result; a result contradicting its contract; another scenario, platform, HEAD, tree or policy; and a Windows archive not under `package/`, not rehashing to its record, or of another commit or tree. A product refusal recorded by a child that ended cleanly (C's offline setup) is valid evidence. Conditional entries are present exactly when their condition holds. `qualification_eligibility` keeps a PASS sealed without, or under another, exact contract as an authentic historical record that qualifies nothing now (evidence ledger and `--status --require-current`). The reproduced fabricated verdict is refused for both scenarios. | No scenario was run; no sealed PASS exists under the new contracts. |
| Interrupted base-sync attribution | `038eb27` (Group B) | `bootstrap.request_setup_stop(only=, record=)` may be scoped to the one `Popen` the caller observed; a pip registered in its place is never ended (the latch still stands), and `record` receives what was found and what ending the tree reported (`_end_owned_pip` returns it). The child reads the observed process's durable identity through its held handle (`process_identity`: id and creation time), asks the production stop for that operation only, reads the identity again with the exit status from the same handle, and `stop_outcome` names every outcome: `unobserved`, `ownership-unknown`, `ended-before-stop`, `not-delivered`, `changed-registration`, `exited-independently`, `termination-failed`, `termination-unconfirmed`, `completed`, `not-reported-stopped` or `terminated`; only the last credits the interruption. Every step is a job-owned child (`qwen3_process.spawn(require_job=True)`); what outlived it is read from the Job Object's own accounting (`common.owned_tree`), never from a process list (the child's Toolhelp scan was removed). The registration swap, an independent exit at the boundary, a failed termination, an unreadable or changed identity, a latch-only answer, a descendant outliving its parent, unresolved retirement, failed accounting and false readiness are each refused by name. | No real `uv sync` was stopped. The per-run Job accounting was proved natively only on trivial children (below). |
| Offline enforcement | `038eb27` (Group B) | In each offline child: the audit hook refuses every connection and lookup except loopback IPC to the child's own listeners (a loopback service of another process, the forwarding-proxy route, is refused; `common.offline_refusal` is the pure decision); download questions are refused and setup's standing consent (`run_setup`'s `allow_downloads(True)`) is never taken; uv must run offline; the portable FFmpeg archive, the Mac FFmpeg route, a package manager's FFmpeg and the sentence data are refused before any connection and recorded (`AcquisitionSeam`); the proxy settings name an unresolvable host and are recorded. These bind cooperating code only. The contract for the rest, `common.OfflineBoundary` (`prove` with the controls `parent`, `native-child`, `loopback-forwarder` aimed only at TEST-NET-1 or the parent's own listener; `wrap` to start a child inside it), has **no approved mechanism**: `common.offline_boundary()` answers none, and `fresh-windows` is BLOCKED before it packages or downloads anything. Offline arms (A's repair, B, C's offline steps and the offline probes) run only inside a proved boundary and never with consent; the online arms are A-install and C-next-start-online only. | No egress denial exists or was tried. No firewall, security policy, account, global setting or isolation software was changed or installed. |
| Scenario C recovery | `038eb27` (Group B) | C credits only the intended failure (the copy's offline base sync reached and failed, the download question then asked and refused, no online sync, setup failed); an earlier safe refusal is named as such. The state left is classified (`absent`, `nonrunnable`, `missing-packages`, `unproved-files`, `ready`; files alone are never ready), and the next start follows the launcher's own route from its own inputs (`launcher_route`: no `.venv\Scripts\python.exe` is a first run, a `--venv-check` that is not 0 or does not start is a repair, 0 is the launch path), headless. C-tools runs, and is required by the contract, only on the launch path (`conditional_runs` with a result condition on C-offline's `environment.route`). Recovery is proved by the managed interpreter, current lock, receipt and import proof, user profile, a `ready` classification and the launcher's own check; sentence data is stated as in place or deferred. | No real C run. |
| Optional-engine prerequisites and content integrity | `a108a94` (Group C) | Sibling selection, the legacy BLOCKED rule and the six-sample scope are unchanged. The six voices are resolved through the voice registry and asked of the panel's own `epub2tts_gui.voice_readiness` with its own seams. The exact files each voice loads come from the production contracts (`tts.model_assets` for Kokoro and Chatterbox Turbo, the Qwen3 manifest, `chatterbox_synth` and `qwen3_runtime` for the references), with Chatterbox's conditionals cache protected by its own content. A missing, linked, irregular or resized file or a refused voice is BLOCKED by name; then the samples need the proved per-run boundary (none: BLOCKED) and run inside it. Each protected file is read in full and held to its pinned SHA-256 before the run (damage BLOCKED) and again after it (one check per engine), separate from the structural inventory, which now names unreadable entries. `identity.json` records the boundary proof, the prerequisites (engine, interpreter, readiness answer, files, receipts) and every protected reading, and the contract requires each. | No engine, model load or synthesis was run, and nothing was hashed natively. |

**Found during implementation.** A native control (`test_a_descendant_that_outlives_its_parent_is_counted_by_the_real_job_and_ended`) showed that a trivial job-owned child's job still counts one active member the moment the child has exited (Windows' console host, ending a moment later), and that `ProcessJob.end_and_confirm`, the 9A-02 proof that holds every member, can never confirm once earlier members have exited (its lifetime count exceeds the members still held). `owned_tree` therefore lets the job empty by itself within a recorded 5 s settle bound, then ends anything left with `TerminateJobObject` and proves the job empty from the same accounting; a process still active after the bound fails the step even once ended. The accepted 9A-02 worker path is unchanged.

**Owner authorization this needs before any native offline arm.** One per-run egress denial that binds a native process and its descendants, proved by the three inert controls before each scenario. The candidate on HOME-PC: a per-run Windows AppContainer without network capabilities (`CreateAppContainerProfile` per run under a run-unique name; read and execute grants only on the run's own scratch copy; children started into it with its security capabilities; `DeleteAppContainerProfile` and the grants removed at the end). It changes this account's configuration while it exists (a profile and its `HKCU` mapping; a `%LOCALAPPDATA%\Packages` folder, which a crash can leave behind), needs no elevation, and may stop a setup step that needs access outside the copy; that would need its own design. The alternatives (a Windows Filtering Platform filter or a firewall rule) need elevation or change machine-wide policy. The owner decides whether any of them may be built and tried; until then both scenarios stay BLOCKED. Separately: whether the optional-engine samples may instead rest on the application's own offline contracts (narrowing the claim) is the owner's and planning's decision, not taken here.

**Native hash scope (optional-engines, from the contracts).** 38 protected files, 11.53 GiB per full reading: Kokoro 0.31 GiB (4 files), Chatterbox Turbo 2.78 GiB (9), Qwen3 Base 4.23 GiB (11) and CustomVoice 4.21 GiB (11), three references 2.2 MiB; plus the conditionals cache. Two readings per run (23.06 GiB). SHA-256 measured on HOME-PC at 2.39 GiB/s in memory, so about 5 s of hashing per reading; the disk read dominates and was not measured (no model was read).

**Interfaces Phase 9B-2 must bind.** The admission binds the exact candidate SHA and Git tree and the resolved policy SHA-256 that `verify.scenario_context` hands the validator (the scenario's `identity.json` must name the same); the scenario name and its recorded exact contract (`results.json` `qualification.contract`); the network grant `--network online-setup` for fresh-windows's two online arms only; the offline boundary's identity and proof (`identity.json` `offline_boundary`) once one is approved; and the budgets of the job-owned children (`common.TREE_SETTLE_S`, `TREE_END_BOUND_S`, each step's timeout). A run admitted under another contract, tree or policy is historical evidence only (`qualification_eligibility`).

**Routine evidence (HOME-PC; formal runs in `files/dev-work/verification-gate/outputs/`).**

| Run | Scope and result | Elapsed |
|---|---|---:|
| `2026-11-29_191008_focused_6a03` | Group A, FAIL kept: 1 failed, 1081 passed, 1 skipped; the failure was the quick-mode synthetic tree failing doc-links on the relative link 3ef5d88 added to GATE.md (corrected to a path). | 560.1 s |
| `2026-11-29_192032_focused_23e8` | Group A, PASS: 16 passed after the correction. | 17.2 s |
| `2026-11-29_194629_focused_3745` | Group B, FAIL kept: 2 failed, 1202 passed, 53 skips within policy; the two coverage tests and the inventory found `bootstrap.py`'s source review stale. Restamped after reviewing its ACT.SETUP.FIRST-RUN.CANCEL mapping. | 555.0 s |
| `2026-11-29_195641_focused_a1ad` | Group B, PASS: 227 passed, inventory reviewed. | 44.0 s |
| `2026-11-29_200313_focused_647f` | Group C, PASS: 459 passed, 0 skips. | 99.3 s |
| `2026-11-29_200836_quick_639b` | The records, PASS. Only this run's id was written into the records after it. | 8.5 s |

Direct runs before the formal ones: RED Group A 61 failed on the old validator; Group B 88 failed / 64 passed (adapters and setup close) and 11 failed (gate contract on HEAD's validator); Group C 24 failed / 141 passed. One-change mutants: Group A 11, Group B 16, Group C 12, each killed, with passing no-change controls (78, 153 and 160 tests). The gate-contract module was run by named routine nodes only; the withheld `test_a_phase_8_scenario_is_blocked_without_its_network_grant_or_the_application` and `test_the_m4b_scaling_scenario_runs_its_runner_and_is_blocked_without_the_application` were not run. The darwin skip rule is unchanged and no skip allowance was added. All historical FAIL, BLOCKED and NOT RUN results remain. No full gate, qualification, engine run, model load, download, install, network experiment, security change or release build was made. Tools: PowerShell/Git Bash, Git, the checkout's Python and pytest, the formal gate; the superpowers test-driven-development skill; no MCP connector, subagent or web source.

## Phase 9B-1F independent re-verification

**Disposition.** Phase 9B-1F is **not independently acceptable as the source and routine-verification baseline for native Windows qualification**. The original count-padding fault is corrected. Material contradictions can still produce PASS for both scenarios, the interrupted-sync proof can credit an unrelated exit, and the native desktop launch bypasses the offline wrapper. The missing native boundary is a separate operational prerequisite. Both scenarios remain **BLOCKED**, with native execution **NOT RUN**. The accepted 9A-02 Windows voice-worker source and routine disposition stands.

**Identity.** HOME-PC, D-1 development checkout, branch `0.8.2`. Freshly fetched `origin/0.8.2` matched starting HEAD `90b1f838535f0e24f8f33ba8118eaded7420a686` and Git tree `cc36725d23395915c19437b4f1a41b1fa05963cd`. Verified origin was `https://github.com/elmatthe/audiobook-creation-tool.git`. Tracked files and index were clean at entry. The existing disposable root was untracked. The linear ancestry from `3ef5d8804ef1f03d082d627f687ba19b2fb2c63f` was `0954817837a8c1423af183eeb817e6eb9942f8ee`, `038eb278ff8dc25a94d79bbefbc9643e8aa25248`, `a108a944f8ef56c396285985025f0354e144ad95` and the Revision 27 record. This section covers that remediation and the bounded gate fix in this review commit.

### Group A — Verdicts and retained evidence

The independent fixture exercised the baseline policy and validator from Git, then the current policy and both public evidence paths. For each scenario it repeated check families to meet the old counts, repeated a single child label with `ended: timeout` and `exit: 7`, and supplied only HEAD in the identity. Baseline accepted both. The current validator rejected both. The 154-test selection independently exercised exact names and labels, missing/malformed child result files, foreign checks and runs, bad outcomes and nonzero exits, wrong scenario/platform/HEAD/tree/policy, archive path/hash/binding, both C route branches and correct expected product refusal from a cleanly exited child. Earlier or different contracts remain readable as historical evidence and ineligible under the current policy.

- **9B-1F-A1 · High · The gate and retained reader accept contradictory evidence.** For `fresh-windows`, give all required names and minimally allowed result fields, then give `B-stop` `stop.outcome: exited-independently` and `readiness.receipt: true` / `import_proof: true` and its run `tree.confirmed: false` / `left_running: 1`. The acceptance validator returned no problem. For `optional-engines`, put one wrong/unready voice and a stale receipt in `prerequisites` and a single changed file with a non-digest in `protected`. Give the first child `finished: true`, `state: SUCCEEDED`, `succeeded: 1`, `failed: 1`, `outputs: []`, and a network attempt. The validator returned no problem. Sealing those inert directories via the normal artifact hashes and result seal, with clean outer stage and named PASS checks, made the public retained reader return PASS for both. This uses contradictions inside the same records, without assuming a forged production identity or changing any historical record. The existing positive tests intentionally accept placeholder optional identity objects. `optional_engines.body` retains only the first full reading. The second is reduced to check text, so a reviewer cannot independently compare full per-file pairs from retained evidence. `fresh_windows.Fresh.package` writes `package/package.json`, but the gate checks the archive bytes and the identity copy of the metadata without comparing that separate artifact. [Shared validator](../dev-work/verification-gate/helpers/runstore.py#L633) · [Exact contracts](../dev-work/verification-gate/verification.json) · [Optional engine record generation](../dev-work/verification-gate/qualification/optional_engines.py)
- **Bounded correction.** A list-valued check name, object-valued label or object-valued verdict status previously raised `TypeError` for both scenarios. An integer `candidate_binding.matched: 1` passed when its conditional check was absent. A junction nested inside the scenario folder was refused, while a junction used as the scenario folder itself was read. The fix validates scalar names and counts, requires explicit Boolean true or null for candidate binding, reads verdicts through the same contained path check, and reports malformed or unreadable retained evidence as INVALID. The inert Windows junction controls used two owned scratch locations. The first post-fix run caught a compatibility error mapping an invalid scenario status to a retained result. The final fix preserves its recorded FAIL. The code leaves both material contradictory-record reproductions above open.

### Group B — Stop attribution, qualification ownership, offline paths and C recovery

- **Scoped stop.** `request_setup_stop(only=, record=)` captures the registered `Popen` under `_PIP_LOCK` and compares object identity. The held Windows handle pins the observed process identity. The registration-swap control left the replacement alone. Already ended, changed registration, missed/failed delivery, termination failure, changed creation identity, successful latch alone and wrong production runner status were exercised through the focused stand-ins. The unscoped caller passed and the existing stop latch behavior remains. `_pip` can return `PIP_STOPPED` because the latch is set after reaping, even when the operation ended independently.
- **9B-1F-B1 · High · The outcome can still credit an unrelated exit.** A stop record with matching `{pid:10, created:20}` observations, `production.end: "taskkill ended the tree"`, exit `23` and `PIP_STOPPED` returned `terminated`. The same function returned `terminated` with the creation identity absent on both sides and with `production.pid: 11` contradicting the observed PID. The actual identity reader supplies creation time when its Win32 calls succeed, so the latter controls establish weak reading of the evidence. Separately, native `taskkill /PID <owned pid> /T /F` returned 0 against an inert owned Python, its process handle reported exit 1 and the same creation identity, and an unrelated inert bystander survived. That observation supplies no causal guarantee for every nonzero exit, nor a contract that exit 1 is unique to this action. Windows `TerminateProcess` initiates asynchronous termination with a caller-supplied exit code, and a process can also exit on its own. The smallest correction needs explicit operation-bound termination evidence with a verified outcome from the held handle and independent descendant cleanup evidence. Evaluate a deliberately distinguishable termination result on an exact owned process or operation job, preserve ordinary stop callers, and retain unresolved attribution if the OS record cannot separate the outcomes. No real uv sync ran. [Outcome reader](../dev-work/verification-gate/qualification/fresh_copy.py#L120) · [Production stop](../../scripts/shared/bootstrap.py#L2926) · [TerminateProcess semantics](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess)
- **Qualification jobs.** `Fresh.act` starts each recorded step suspended and assigns it to the required job before resume. Failed accounting is unresolved. The native inert gate test proved a descendant is still counted after its parent exits, and that the runner ends it after the settling interval. The ordinary no-descendant control returned empty without termination. The stand-ins proved rejection of outliving members even after successful termination, failed termination and unreadable accounting. `run_owned` releases the job in `finally` after a successful spawn and uses kill-on-close as a backstop. The 5-second settling period and 15-second termination wait are bounded polling, with 20 ms polling granularity. The seeded interpreter probe, external `--venv-check`, Stage 0, desktop launch and optional panel samples use other launch paths under the outer gate job, so they do not have per-case `owned_tree` proof. Keep the two ownership lifetimes explicit. Active member accounting proves the observed activity state. It does not prove release of every resource. A failed scratch removal, open handle or failed profile deletion needs its own unresolved record and manual recovery before another admitted attempt. The production voice-worker retirement proof is a separate contract. [Owned step](../dev-work/verification-gate/qualification/fresh_windows.py#L790) · [Job accounting](../dev-work/verification-gate/qualification/common.py#L133) · [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)
- **9B-1F-B2 · High · The desktop branch bypasses strict offline containment.** The consenting acquisition arms are A first setup (including Stage 0) and C online recovery. Routine tests and source establish refused consent, standing download permission, non-offline uv, portable/package-manager FFmpeg, sentence data, external audited sockets and foreign loopback forwarding for cooperating setup code. The optional panel has its own audit/installation guards and requires the proposed boundary wrapper for native descendants. `Fresh.launch_and_close` passes offline proxy values to a direct `Popen` outside `OfflineBoundary.wrap`. This is executable source even though `offline_boundary()` currently returns none and prevents scenario entry. Include this actual Windows window process, its child interpreter and their descendants in the boundary-backed launch and ownership proof. Test routing with inert starts and preserve the existing owned HWND selection. The seed and external `--venv-check` do call the wrapper. Resolve all real offline launch paths before any native scenario. [Desktop launch](../dev-work/verification-gate/qualification/fresh_windows.py) · [Boundary interface](../dev-work/verification-gate/qualification/common.py#L433)
- **9B-1F-B3 · C cache-miss evidence and recovery.** The real batch file checks whether `.venv/Scripts/python.exe` exists, runs production `--venv-check` if it does and routes to first-run, repair or launch-only. The batch launch path also has a subsequent repair exit route. The headless probe uses `environment_facts`, the actual `--venv-check` in a separate bound process when present, and the corresponding production setup, repair or reconciliation functions. Routine controls distinguish absent, nonrunnable, runnable/missing packages, unproved files and full readiness. An early safe refusal cannot pass the intended experiment. The independent negative record placed `answer: -37` on an offline base sync and followed it with unrelated declined consent. `cache_miss_problems` accepted it, including an added online base sync event before the offline one. Production `sync_base_packages` itself uses recognized uv cache diagnostics before asking for this consent. Retain and match that specific diagnostic and consent transition, and check the whole event sequence. The next-start checks currently insist on absent packages before and after the offline attempt, even for `unproved-files` with importable packages. Judge the classified state and missing readiness proof independently of package presence. C-tools applies only on launch-only. C's headless checks establish no desktop launch and report sentence data ready or deferred. No real C experiment ran. [Production batch launcher](../../Setup_and_Run-audiobook-creation-tool.bat) · [Cache miss check](../dev-work/verification-gate/qualification/fresh_windows.py#L614) · [Production sync and consent](../../scripts/shared/bootstrap.py#L772)

### Group C — Optional-engine prerequisites and protected content

Routine checks exercised sibling and legacy-only selection, environment readiness and the production receipt/lock paths, registry and panel readiness, pinned model manifests and references, shared-file deduplication, absent/irregular/unreadable files, conditionals and same-size replacement. Reading the production manifest declarations and Git blob sizes independently gave Kokoro 4 model/voice files, Chatterbox Turbo 9 model files, Qwen3 Base/CustomVoice 22 model files and 3 references, for **38 files and 12,382,615,842 bytes (11.5322 GiB)** per pass, before any Chatterbox conditionals. Two passes total **24,765,231,684 bytes (23.0644 GiB)** plus the cache. The reviewed voices were Kokoro Heart/George, Chatterbox Female 1/Male 3 and Qwen3 Ryan/Male 2. This was a declaration and Git metadata calculation, with no reads of installed model weights.

**9B-1F-C1 · Protected paths and durable proof.** An inert file under an in-root junction passed `content_identity` and was hashed through that junction. The prerequisite and content readers check only the leaf for links/junctions. Require a no-reparse walk from the agreed root for each protected path and report any inaccessible component, including conditionals inventory failures. The same-size test confirms why a name/size inventory is separate from full SHA-256. Require exact voice-to-file coverage, production pin/receipt identities and matching complete before/after maps, with separate inventories for unpinned cache content and structural environment evidence. The engine readiness answers themselves report current receipt status, but `receipts` does not retain an engine receipt digest despite its docstring. Each retained sample must agree with its engine and voice, its recorded result and its output. These durable evidence requirements are part of A1. The live runner refuses damage and has no automatic repair path. It remains blocked before full content readings and synthesis. [Optional-engine prerequisites and content readers](../dev-work/verification-gate/qualification/optional_engines.py#L216)

**Implementation ownership for planning.** Assign A1 and the durable C1 evidence contract to Claude Code in the existing policy, scenario writers and shared reader, with Codex independently checking both initial and retained acceptance. Use the same checks on retained facts and explicit contract version/current eligibility. Preserve prior seals and avoid a new verifier or signing system. Assign B1 and B3 to Claude Code for an exact stop-outcome and cache-miss proof in the existing bootstrap and qualification seams. Review the stop design before editing shared production code. Assign B2 and the boundary lifecycle to a later developer-qualification checkpoint after inert feasibility and planning review. Include the Group C link/ACL-safe path checks in that runner's follow-up, with inert tests. No 9A-02 reassignment.

### Approved direction and exact proposed AppContainer feasibility attempt

The owner approves the direction for one later inert Windows AppContainer attempt under the existing user with disposable resources, no elevation, no protected-resource grants and no production integration. Windows Firewall and Windows Filtering Platform rule implementations are rejected for v0.8.2. Both scenarios retain strict native process and descendant denial. The owner also approves the eventual 38-file content-hash scope and applicable Chatterbox cache. Execution of the feasibility attempt and of any actual qualification run requires a later assignment. AppContainer compatibility and effective denial on HOME-PC remain unverified.

- **Profile and process.** Reserve one random name `ACT-QA-9F-<32 lowercase hex digits>`. Record name and derived SID before creation. Use `DeriveAppContainerSidFromAppContainerName`, `CreateAppContainerProfile` with an empty capability list, and `DeleteAppContainerProfile` in the same existing user context. Refuse an existing profile or `E_ACCESSDENIED`. Microsoft documents current-user folders with restricted ACLs and a per-user/per-app registry store, with no documented elevation requirement for the current-user path. Record the actual OS-created data path via `GetAppContainerFolderPath` and registry store via `GetAppContainerRegistryLocation` from the inert process. A Packages subtree and per-user SID mapping are expected on this platform. The APIs do not guarantee a fixed registry pathname. Record presence before and after by the exact SID/profile identity and use the APIs for removal. The only optional marker writes are in that generated store and approved scratch. Release SID/path buffers according to their API and close registry and process handles before deletion. [Microsoft profile creation](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-createappcontainerprofile) · [Profile deletion](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-deleteappcontainerprofile) · [App data path](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-getappcontainerfolderpath) · [Registry store](https://learn.microsoft.com/en-us/windows/win32/api/userenv/nf-userenv-getappcontainerregistrylocation)
- **Launch and ACLs.** Use `STARTUPINFOEXW`, the Win32 attribute-list APIs and `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` with the package SID and zero capabilities. Create the inert parent suspended, assign it to a kill-on-close job with breakaway disabled, then resume. Inspect parent and native child/grandchild tokens via `OpenProcessToken` / `GetTokenInformation` for AppContainer, SID, integrity and capabilities. Verify job membership and same SID after ordinary child creation. Prevent inherited sockets, tokens and broad handle inheritance. Keep the executable and test input in one new no-link `files/run-temp/ac9f-<12 hex>/input` and grant that package SID only read/execute/traverse there. Use the profile's own storage for its writes or a dedicated `work` subdirectory with narrowly scoped SID Modify and a low-integrity label on that subdirectory alone, if needed and verifiable without elevation. Keep `evidence` host-writable only. Stop if ancestor rights or broad grants would be needed. Check an untouched disposable sentinel outside the grants. [Microsoft AppContainer launch](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer) · [Process attributes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute) · [Mandatory integrity](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control)
- **Network proof.** Use an already available, owner-controlled, isolated non-Internet peer with a nonce listener over an existing lab link. Use a same-host loopback-only fixture relay that forwards only that nonce to the peer. Use identical inert native Winsock probes with unrestricted positive controls immediately before and after the restricted attempts. The unrestricted parent and native descendant must actually connect and exchange the nonce directly and through the relay. The restricted parent and descendant must produce OS denial to the same reachable endpoints and the listeners/relay must record no restricted delivery. Cover IPv4 and IPv6 paths that the host could use. Pair applicable datagram probes with listener observations as well. A missing route, timeout alone, unreachable documentation address or unavailable positive control is inconclusive. Read loopback exemption state for the new SID without changing it. Refuse any exemption, ambient proxy, socket or broker route that would undermine the tested boundary. Use fixture-only addresses and payloads. [Microsoft network isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) · [Loopback behavior](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/troubleshooting-uwp-firewall) · [Read-only loopback configuration API](https://learn.microsoft.com/en-us/windows/win32/api/netfw/nf-netfw-networkisolationgetappcontainerconfig)
- **Budget and recovery.** One profile, one restricted job, one unrestricted peer listener and one local fixture relay. Allow 5 minutes wall time, including a reserved 60 seconds for cleanup, with 30 seconds without progress, a 3-second deadline per connection and 15 seconds after requesting job termination. Abort on missing prerequisites or failed positive controls, unexpected connectivity or SID/capability/membership, unowned paths, unavailable native proof, UAC prompt, or any need for security-policy or protected-directory changes. Terminate only the recorded owned job/processes, wait on held handles, close the relay and peer listener, close registry/file handles, delete the profile, verify profile directory and registry effects are gone, and remove the exact owned ACL fixture. Record all effects, results, timestamps and cleanup. If interrupted or uncertain, keep the ownership record, refuse reuse, verify PID plus creation identity before acting, and repeat same-user profile deletion only after handles close. Never remove a same-named unrelated profile or manually delete unrelated registry or filesystem entries. Return unresolved cleanup to the owner.
- **Compatibility and lifecycle.** The inert attempt establishes only the tested token, process, scratch and network behavior. Probe uv's cache, temporary file, executable and child semantics later with inert or help/version calls under explicit scope. Managed Python needs loader, stdlib/Tcl paths and its venv redirector. FFmpeg needs binary/DLL access, temporary output and descendants where applicable. Tk needs desktop, GUI and cross-integrity window/message compatibility, including the close path. CUDA needs device/driver/DLL access and nested worker processes. None of those product paths is established by inert sockets. Test composition with the outer and per-step Windows Jobs, console helpers and kill-on-close. `OfflineBoundary.prove/wrap` can describe a probe and a trusted launcher command. It lacks explicit setup/close, owned profile/scratch lifecycle and unresolved cleanup, and does not ensure every native entry uses the same launch mechanism. Extend its lifetime minimally in developer qualification code only, with cleanup held by the gate and bound to admission. Treat compatibility requiring broad ACLs, special network capabilities or changes to the production app as unsuitable and return to planning.
- **Disconnected-host alternative.** An owner-supervised, demonstrably disconnected host could support a narrower claim of no external link during documented offline intervals if all uplinks, tunnels and forwarding routes were independently accounted for. It leaves same-host IPC and loopback connections available and offers no per-process OS denial. It cannot substitute for the currently approved strict contracts. No disconnection or network experiment occurred here.

### Phase 9B-2 boundary

Planning may approve a separate inert 9A-07 admission implementation while both offline-dependent scenarios remain BLOCKED. Resolve and display the exact clean candidate SHA and Git tree, effective policy and resolved plan identity, exact scenario contract, platform, effects and network grants, exact owned stage/child scope, and wall/stall budgets. Acquire the verified machine-wide OS lock before consuming one interactive owner authorization. Reject missing, mismatched, expired and replayed grants, direct heavyweight starts and unresolved prior cleanup. Hold the lock through terminal evidence and cleanup, with explicit interrupted/uncertain records and manual recovery by verified ownership. Windows A5-W uses one cross-checkout named kernel object and the recovery record under D-1. The macOS A5-M location still needs separate owner approval and native machine-common cross-checkout proof. The future boundary identity, paired proof and lifecycle join the same admission, with no second authorization store. No Phase 9B-2 code or heavy admission was started.

### Verification and protection

| Run | Independent result | Gate elapsed |
|---|---|---:|
| `2026-11-29_202424_focused_fac3` | PASS, 16 tests. Named synthetic quick/link test and two coverage stamp tests before broader selection. | 30.172 s |
| `2026-11-29_202532_focused_7772` | PASS, 154 tests, 38 named selectors, zero skips. Exact gate/retention, process identity and owned job, offline refusal, C routing, sibling/legacy, pin and content controls. | 23.656 s |
| `2026-11-29_202811_focused_35fe` | RED, 8 failed and 13 passed, zero skips. Malformed fields, archive binding and scenario-root junction. | 14.734 s |
| `2026-11-29_202933_focused_2e99` | FAIL, 47 passed and 1 failed, zero skips. First correction disagreed with the retained FAIL rule. | 19.641 s |
| `2026-11-29_203049_focused_8ac7` | GREEN, 48 passed, 10 named selectors, zero skips. New regressions, original fabricated records, retention agreement and historical PASS/FAIL. | 19.812 s |

Checkpoint quick `2026-11-29_203705_quick_f5da` passed all static checks in 8.813 s, including five offline uv locks and document links. A final committed-tree quick run is retained under the independent review label.

The independent probes ran in 0.357 and 0.346 seconds and removed their own scratch, including the inert junction. The pin and Git reference-size census took 0.211 seconds. The retained implementation records showed `6a03` FAIL (1081 passed, 1 failed, 1 skip, 560.063 s), `23e8` PASS (16, 17.219 s), `3745` FAIL (1202 passed, 2 failed, 53 skips, 555.047 s), `a1ad` PASS (227, 43.953 s), `647f` PASS (459, 99.266 s), and static quick executions `639b` and `0c6f` PASS (8.500 and 8.625 s). The failures named the synthetic GATE.md link and the coverage tests with a stale bootstrap stamp. The current normalized bootstrap stamp matched `coverage.json` and `fac3` reproduced both corrections. Both FAILs are preserved. The public retained reader has a pre-existing quick-mode bookkeeping issue: it reports the static records as INVALID for zero executed pytest nodes even though quick deliberately runs no pytest. The recorded quick executions and their static checks are preserved. No quick-only reader change was made.

The implementation's 61, 88/11 and 24 RED failures and the 39 one-change mutations (11/16/12, passing controls 78/153/160) are agent-reported. The accessible prior `p9b` mutation files refer to earlier 9B-1 controls. No separate raw 9B-1F mutation batch was located in the inspected retained scratch. Independent RED/GREEN and adversarial results above carry their own scope. The gate-contract module ran by named routine nodes only. The two documented heavyweight nodes are still withheld. The darwin skip policy is byte-identical to the starting candidate.

Protection checks sampled development and primary checkout resource-root metadata and compared retained evidence by its seals and the seven exact results-file SHA-256 values. The resource checks are metadata only, without model or owner-file content hashing. No owner resources or protected prior scratch were used for probes. The separate primary checkout, D-2 through D-4, D-5 private material and historical records remain preserved. Capability discovery inspected the available skill and connector inventory. Actual tools were PowerShell, Git, rg, the checkout's Python/pytest and formal gate, and built-in web retrieval of Microsoft documentation. Applied local agent-skills, code-review, Git workflow, source-driven development, debugging, test-driven development and documentation/ADR guidance. No new capability was installed, enabled or authenticated.

Stop for planning review of A1/B1/B2/B3/C1, the separately assigned inert feasibility attempt and reduced admission. The fresh scenario, six-sample optional scenario and native content readings remain unexecuted. Native Windows worker cancellation, separately scoped macOS work, broader release verification and final release evidence remain owed under their existing authorizations.

## Phase 9B-1S implementation dispositions (Claude Code, 2026-11-30; for Codex's independent re-verification)

Added after the independent record above, which stands as written. Nothing here marks a finding resolved: each correction is **implemented, awaiting Codex's re-verification**. Both native scenarios remain **BLOCKED** (no approved per-run offline boundary) and native execution **NOT RUN**. Start `ff3994b15f81b4c7b3d15d85a763a74f17f918a5` (= `origin/0.8.2` at entry); HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. Commits, each reviewable alone: `594d1dc` (B1), `12a3dca` (A1 and B3), `ad92376` (C1), `2e32fcf` (quick reader) and this record. 9B-1F-B2 (the desktop launch's direct `Popen` outside `OfflineBoundary.wrap`) and the boundary lifecycle were not changed: they remain an **outstanding obligation** before any native offline arm. 9A-02 (accepted), 9A-03, 9A-04, 9A-05 and 9A-07 were not touched; Phase 9B-2 was not begun.

| Finding | Commit | Disposition | What it does not establish |
|---|---|---|---|
| 9B-1F-B1 stop attribution | `594d1dc` | A stop scoped to one observed operation (`request_setup_stop(only=, record=)`; every unscoped caller unchanged) now, on Windows, finds everything below that operation and holds it open, terminates the operation itself through the handle setup holds with `bootstrap.SCOPED_STOP_EXIT_CODE` (`0x41435453`, "ACTS"), looks again for what it started, and ends each held process through its own handle (`_terminate_observed`, `_held_descendants`). It records `termination` (`requested`, `exit_code`, `ok`, `error`), `children` and `end`; never that the tree is gone. Windows reports exactly the code it was given and refuses (ERROR_ACCESS_DENIED) to terminate a process that already exited, which keeps its own code. `stop_outcome` (now `scenario_semantics.stop_outcome`) credits `terminated` only when the observed identity is complete (pid and creation time), the same before and after, owned by setup, the production stop found that very registration with the same pid running, made the operation-bound termination with the scoped code, it succeeded, the held handle reports that code, and the runner answered `PIP_STOPPED`. Otherwise it names why: `unobserved`, `ownership-unknown`, `ended-before-stop`, `not-delivered`, `changed-registration`, `target-mismatch`, `exited-independently`, `termination-not-requested`, `unexpected-termination-code`, `termination-unconfirmed`, `completed`, `termination-failed`, `attribution-unresolved` or `not-reported-stopped`; the record's own `outcome` label is re-derived and a disagreement refuses. Codex's counterexamples are controls: exit 23 under a reported termination (`attribution-unresolved`), an exit 23 or 0 before the stop (Windows refuses; `exited-independently`/`completed`), creation identity absent on both sides (`ownership-unknown`) and production pid 11 against observed 10 (`target-mismatch`). | No real `uv sync` was stopped. Found natively with inert children: a venv `python.exe` launcher's own job ends its interpreter when the launcher is terminated, orphaning what that interpreter started, which is why everything below is found and held before the termination. A process whose parent ended before it was found is not found; the qualification's job accounting remains the proof that nothing outlived the step. |
| 9B-1F-A1 contradictory evidence | `12a3dca` | Each exact contract names a semantic identity (`"semantics": "fresh-windows/1"` / `"optional-engines/1"`); `runstore.exact_scenario_problems` then applies `helpers/scenario_semantics.validate` (pure, standard library) to the retained facts, in both acceptance paths: the gate's first judgement (`verify.scenario_evidence_problems`) and the public reader of sealed evidence (`read_run_status`, over files the seal covers only). Every claim is derived again from the children's records, the runner's recorded observations (check facts), the archive, the samples, the source texts and `identity.json`; the runners judge with the same predicates. A contradiction refuses the PASS whatever its label says; a check no semantic rule judges refuses it; an unknown semantic identity or malformed facts are controlled diagnostics. The Revision 27 structural contracts are unchanged; a PASS sealed under them (no semantic identity) stays historical, readable as sealed, and is not eligible for the current candidate. The positive fixtures are complete, consistent records in the runners' own schema (`files/tests/qualification_evidence.py`), held to the real seams' shapes. | No scenario ran; no sealed PASS exists under the new contracts. |
| 9B-1F-B3 cache miss and consent | `12a3dca` | The runner's seams record ordered events (`seq`); each uv command carries production's own reading of its output (`cache_miss`: the marker of `bootstrap._OFFLINE_MISSING_MARKERS` and the line); each download question names the uv command it followed (`after_uv`). C credits the intended failure only when no base sync that could go online was started or asked for anywhere, the first offline base sync failed with a positive uv exit status and production recognized a cache miss in that command's own output, the very next event is the question that miss leads to (bound to that sync, refused), no other base sync followed, nothing was agreed to, and setup failed unfinished. Codex's `-37` plus unrelated-consent record and an online sync before the offline one are refused. | No real C run. |
| 9B-1F-B3 state-aware recovery | `12a3dca` | The next start is judged by the state it found (`next_start_problems`): its reading's state and route are re-derived from its own facts; package presence must agree with the classified state (present only for `unproved-files`, which still is no finished installation), and missing readiness is judged separately. The route must be the launcher's for that state, run on the environment's Python only on the launch path; the runner's own observation of the launcher's inputs (interpreter present, external `--venv-check`) must route the same way, before the offline start and before the recovery. Recovery must reconcile with every package present, imports proved and a `ready` environment, and the final status is ready by every proof (managed interpreter, lock, receipt, import proof, profile, the launcher's own check). C-tools is required exactly on the launch path; sentence data ready or deferred; headless only. The launch path's later repair exit (`--launch-only` exit 3) is decided by the same production functions as `--venv-check`, so an environment whose check answers 0 is not handed back there. | No real C run; no desktop launch of C. |
| 9B-1F-C1 protected paths and content | `ad92376` | Every protected path is walked from the application folder without following any reparse point (`venv_layout.unsafe_component`; an unreadable component counts as one), and a path outside the folder, missing or irregular is named (`path_problem`) — before prerequisites, before and after the run. Each reading hashes the bytes of the very file the walk saw, through one handle whose identity must match it. Chatterbox's conditionals cache is listed by its own no-link inventory before and after (`conditionals_inventory`), apart from the pinned files. `identity.json` `protected` keeps both complete readings of every pinned file (path, engine, role, voices, pinned size and SHA-256, before, after; a read error in place of a reading) and the cache's inventory and readings before and after; the engine receipts with their own SHA-256, the lock they were installed for and the current lock, read before and after; the structural inventory before and after. The semantic contract requires the 38 pinned files, exact voice-to-file coverage, both readings equal to each other and to the pin, and a complete cache inventory both times. | No model was read or hashed; the 38-file, 12,382,615,842-byte scope per reading is from the contracts. |
| Quick-mode retained reader | `2e32fcf` | A sealed quick PASS reads PASS only on its own evidence (`runstore._quick_problems`): the sealed `selection.json` is a quick plan of known static checks selecting no test, journey or scenario; each static check is one required PASS; pytest, guarded and acceptance are NOT APPLICABLE; nothing was collected or executed; source identity and tree passed. No blanket allowance: focused, changed and regression PASS records that executed nothing still read INVALID. The retained quick records `0c6f`, `f5da` and `df1f` now read PASS (`f5da` read INVALID before). | Reader only; no quick run's own behaviour changed. |

### Acceptance-contract matrix

One predicate per claim, the same in the runner, the gate's first judgement and the reader of sealed evidence (`helpers/scenario_semantics.py`).

| Scenario: claim | Retained facts it reads | Rule | Refused, for example, when |
|---|---|---|---|
| fresh-windows: authority | `identity.json` elevated, network, scratch | `_fw_authority` | elevated; another grant |
| fresh-windows: the archive | `identity.json` archive, `package/package.json`, the package check's facts, the archive bytes | `_fw_package` | any two descriptions differ; bytes, members, version, developer mode, recordings, launcher mode or projects disagree with the bytes |
| every child | its result's copy, app root, interpreter, mode; its owned tree; the offline record | `_fw_runs`, `offline_problems`, `tree_problems` | another copy or interpreter; an error or refusal; a tree not proved empty; an offline record missing events, consent or refusals; an online step outside A-install and C-next-start-online |
| stage 0 and seeds | stage 0's interpreter and exit; seeded items and proofs | `_fw_stage_zero_and_seeds` | an interpreter outside the copy's managed folder; C seeded with more than stage 0's outputs; a step not on the seeded interpreter |
| A install, status, tools, window | install environment and readiness; status imports, FFmpeg, cache, voices, engines; tools record; window facts | `_fw_first`, `_fw_tools`, `environment_problems`, `readiness_problems` | an environment not ready by its own facts; any optional engine present; a tool missing or an output written; the window not the copy's |
| repair | victim facts, uv commands, consent, environment, readiness | `_fw_repair` | no offline sync succeeded; a download asked; not ready |
| B stop | the stop record, production's termination record, identities before and after, exit status, runner answer, owned tree, readiness | `stop_outcome`, `stop_problems` | anything but `terminated` (named); setup not ended as stopped within 20 s; readiness published |
| B retry | uv commands, consent, environment, readiness | `_fw_second` | no offline base sync completed; a download asked; not ready |
| C failure | ordered events with production's diagnosis and the question's `after_uv`; outcome, readiness, environment | `cache_miss_problems` | an unrelated exit or question; any online base sync; a retry; an early refusal (named as such) |
| C state and route | the failed setup's environment facts; the runner's own launcher inputs | `environment_problems`, `route_problems` | a state or route its facts do not give; the runner's `--venv-check` disagreeing with the child's |
| C next starts | each start's readings before and after, route, interpreter, events | `next_start_problems` | packages present contradicting the state; an offline start recorded current; a recovery not ready, unconsented or on the wrong interpreter |
| C final | status readiness, environment, the launcher's check | `_fw_third` | not ready by every proof |
| containment | each containment check's before/after facts | `_containment` | a changed digest; more file-manager windows |
| optional-engines: prerequisites | voices (engine, registry, readiness, files), receipts (problem, digest, lock, current lock), receipts after, engines | `_oe_prerequisites` | another engine or an unready voice; a file count not the contract's; a stale or changed receipt |
| optional-engines: samples | each child's result, the kept sample's bytes, the source text, `measured.json` | `_oe_samples` and the audio predicates | success with a failure; no or another MP3; a length, speech or ending outside bounds; a download; a measurement not of this MP3 |
| optional-engines: whole run | measured samples, structural inventories before/after, the `protected` record | `_oe_whole`, `protected_problems` | an engine unmeasured; an inventory changed or unreadable; a pinned file changed, unpinned, unread or not covering its voices; the cache's files or content changed, or its inventory incomplete before or after |
| both: coverage | every check in the verdict | `validate` | a check no rule judges |

### Controls and evidence

- **RED.** A1: focused `2026-11-30_063313_focused_26ab` FAIL kept (4 failed, 17 passed): `ff3994b`'s validator accepted both of Codex's contradictory records live and the public reader read both sealed records PASS, while the complete-evidence controls passed. B1: 6 of the new scoped-stop tests failed directly on `ff3994b`'s stop (3 unchanged tests passed). Quick reader: the retained `f5da` read INVALID ("PASS with no executed tests"); 18 of the 22 new controls failed directly before the change. The runner, seam and C1 controls were written beside the code; the one-change mutants below show that each discriminates.
- **GREEN, direct.** `test_scenario_semantics.py` 151 passed; `test_quick_run_reader.py` 22; `test_windows_qualification_adapters.py` 178; the scoped-stop tests in `test_first_run_setup_close.py` 10.
- **Each commit alone.** `12a3dca` and `ad92376` were extracted with `git archive` into disposable folders: the coverage inventory reported 0 problems at each, and the semantic, adapter and setup-close modules passed 336 and 343 tests; the one failure at each was `test_the_independent_expectation_and_the_packager_agree_on_this_commit`, which packages the checked-out commit and refuses an extract that has no `.git`. `optional-engines/1` (from `12a3dca`) requires the `protected` layout its runner writes only from `ad92376`; the scenario is BLOCKED and never ran, so no record exists under that pairing.
- **Mutation controls.** 24 one-change mutants (A1 4, B1 and B3 11, C1 6, quick reader 3), each killed by its targeted tests and restored byte for byte (hash-checked), with a passing no-change control (195 tests, 10.8 s); 144 s in all. Raw outputs are retained locally and never committed: `files/run-temp/s1m/` (`report.json`, one output per mutant, `control.txt`, the harness).
- **Scope rules.** The gate-contract module ran only through the gate, by named nodes; the withheld heavyweight nodes `test_a_phase_8_scenario_is_blocked_without_its_network_grant_or_the_application` and `test_the_m4b_scaling_scenario_runs_its_runner_and_is_blocked_without_the_application` were not run. The darwin skip rule is unchanged and no skip allowance was added. Every historical PASS, FAIL, BLOCKED and NOT RUN record is unchanged.

**Formal routine runs (HOME-PC; `files/dev-work/verification-gate/outputs/`).**

| Run | Scope and result | Elapsed |
|---|---|---:|
| `2026-11-30_063313_focused_26ab` | A1 RED on `ff3994b`'s validator: 4 failed, 17 passed. | 15.0 s |
| `2026-11-30_070527_focused_3bdb` | FAIL kept: 509 passed, 1 failed. The `archive-missing-file` damage control was undone by the evidence builder rewriting the archive; the control now removes the member from the builder's list too. | 62.9 s |
| `2026-11-30_070718_focused_b681` | PASS: 32 tests after that correction. | 15.4 s |
| `2026-11-30_072138_focused_aba6` | PASS on the committed candidate `2e32fcf`: 510 passed, 0 skips, every one of the 32 requested selectors executed. Read back PASS; with `--require-current` only its `policy_digest` is stale, because this record edits the feature maps, which belong to that digest class. | 68.8 s |
| `2026-11-30_072610_quick_24a0` | Quick on these records, PASS, read back PASS by `verify.py --status`. Only this run's id was written into the records after it. | 15.5 s |

Formal gate time about 3.0 minutes (177.6 s over these five runs); the mutants took 144 s and the two intermediate-commit checks 52 s, within the assignment's routine budget.

**Protection and cleanup.** Tests and probes used disposable folders under `files/run-temp/` and pytest's own temporary roots; the inert process-tree test started only stand-in Python processes it owned, and its junctions lived in its own temporary folder. No real installation, repair, package acquisition, `uv sync` interruption, engine synthesis, model load, model-file hashing, AppContainer, network experiment, firewall or security-policy change, elevation, account, heavyweight admission, full gate, release archive, promotion, merge, tag or publication. The primary checkout, D-2 to D-4, D-5 private material, environments, caches, models, audio, archives and historical evidence were not modified. Capabilities used: PowerShell and Git Bash, Git, the checkout's Python and pytest, the formal gate; the superpowers test-driven-development skill; one built-in web-fetch subagent reading Microsoft Learn's TerminateProcess and GetExitCodeProcess pages. No MCP connector or new capability was installed, enabled or authenticated.

### Phase 9B-2 entry

Compatible with the reduced admission design: the semantic identity is part of each exact contract, so it is inside the resolved policy SHA-256 and the recorded `qualification.contract` an admission binds; a run admitted under another contract stays historical (`qualification_eligibility`). No new authorization store, signing or verifier was added. The admission's owned child scope gains nothing: the scoped stop acts only on processes the step itself started, and the step's job accounting still proves the tree. Still required before any native offline arm: 9B-1F-B2 and the boundary lifecycle, then the separately authorized AppContainer feasibility attempt and the reduced 9A-07 admission. Phase 9B-1S stops here.


## Phase 9B-1S independent re-verification

**Disposition.** The assigned source and routine-verification baseline is **not independently acceptable**. The original fresh-Windows and optional-engine contradictions are refused, Scenario C passes its headless controls after the bounded corrections, and the quick reader is corrected. The optional-engine acceptance paths still accept a substituted protected asset set, the protected reader can cross a replacement junction, and the scoped production stop lacks proof of descendant ownership. Both native scenarios remain **BLOCKED** and native qualification is **NOT RUN**. The accepted 9A-02 voice-worker disposition stands.

**Candidate.** HOME-PC, D-1 checkout, branch `0.8.2`, initial commit `9d60c2f713680196873d4deff86a3b83f5f89c5f`, Git tree `87259be24202687ecbc9a5006bdd105e89397ecf`. Tracked files and index were clean. The existing scratch root was untracked. The configured and independently advertised origin was `https://github.com/elmatthe/audiobook-creation-tool.git`, branch `0.8.2` at that commit. The linear ancestry from `ff3994b15f81b4c7b3d15d85a763a74f17f918a5` contains all five expected maintainer-authored commits in order. The implementation diff does not change the accepted production voice-worker code or the Darwin skip policy.

### A1 and B1

The same semantic validator is reached by `verify.scenario_evidence_problems` and by the retained reader after checking the seal. Both refused the fresh-Windows fixture with all required names and a B-stop that exited independently, a surviving descendant with unresolved termination, and readiness receipt and import proof already published. Both also refused the optional-engine fixture with the wrong, unready voice, stale receipt, invalid protected digest, SUCCEEDED and failed work, missing output, and a network attempt. The live paths reported semantic problems and the sealed records returned INVALID. Complete inert records returned PASS. The Revision 27 contract retained its historical verdict and failed current eligibility. Named controls covered metadata agreement, child identity and ownership, authority, setup and repair readiness, sample outputs and measurements, containment, unknown semantic identities, unjudged required checks, and malformed records.

- **A1 · Independently reproduced routine defect.** A consistently regenerated inert archive omitted entire engine project/lock pairs and both paths accepted it. The correction requires each of the four Windows engine project/lock pairs. The runner's separate Git-blob audit remains the independent source check for the actual archive. The shared reader verifies the archive hash, HEAD, tree, binding, and consistency of the three metadata descriptions. C1's independent production-anchor gap below still blocks A1.
- **B1 · Attribution.** The operation's held handle and its creation identity, matching registration and PID, attempted termination with `0x41435453`, successful delivery, the held handle's exit code, and the actual `PIP_STOPPED` runner result must agree. The original exit 23, absent creation identity, wrong PID, changed registration, independent completion, unconfirmed or failed termination, surviving descendants, and false readiness were refused. The additional bounded correction rejects the same arbitrary value in both runner answer fields, a successful termination with a recorded error, and negative production delivery. The unscoped setup-stop path was exercised with its existing routine control.
- **B1 · Confirmed source defect.** `_held_descendants` selects a child PID from a Toolhelp snapshot, then opens that PID, then compares only its creation time with the held parent's. The held parent prevents reuse of its own PID. The snapshot supplies no held child handle or child creation identity. If the snapshotted child has exited and its object has been released before `OpenProcess`, the API can return a later process. Its later creation time passes the comparison and the code can send termination through that unrelated handle. There is also no check of membership in the operation's or qualification's Job Object. No native PID reuse or unrelated termination was induced or observed. [Windows snapshot entry](https://learn.microsoft.com/en-us/windows/win32/api/tlhelp32/ns-tlhelp32-processentry32w) · [Microsoft on PID reuse](https://devblogs.microsoft.com/oldnewthing/20110107-00/?p=11803%2F) · [Windows termination contract](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess)
- Snapshot or child-open failure is indistinguishable from successful enumeration with fewer children. The snapshot handle closes in its own finally block, but an exception between the initial scan and the loop, or while handling one child, can leak other acquired handles. Scoped failure also falls back to the unscoped PID-based `taskkill /T`. Holding the root handle protects the root's identity and does not prove the fallback's descendant ownership. The outer qualification Job is assigned before the setup child runs and counts end-of-step members independently. A survivor or unreadable accounting fails the step, even when job cleanup later succeeds. This does not authorize the snapshot or cover an unrelated process outside the Job. The smallest reliable change is operation-owned Windows containment established before the sync can create a child, with termination limited to a held root and proved job membership, unconditional handle cleanup, and explicit unresolved evidence on any failure. Preserve unscoped cancellation and the voice-worker implementation. [Windows nested Job Objects](https://learn.microsoft.com/windows/win32/procthread/nested-jobs)

### B3

**Acceptable at routine scope with the bounded corrections.** Production checks the offline base sync output for its cache-miss markers before asking the packages question. The seam records that command, its own diagnosis, and the question's position. Both acceptance paths refused the original `-37` plus unrelated declined question, with separate diagnostics. Controls refused earlier online sync, unrelated failure, wrong diagnosis, wrong or reordered consent, early refusal, an additional sync, and false readiness. The review also closed false PASS paths for a base label on a wrong subcommand or project, a different adjacent question, disagreement between the event stream and the uv command list, and a subsequent sync without the base label.

Source comparison used the actual batch launcher and bootstrap. Missing interpreter routes to first-run. An interpreter which fails the preliminary check routes to repair. The passing check and the launch-only repair hand-back use the same initial unfinished-replacement and environment-health decisions, including the better-interpreter check for incompatible Python and missing Tk. This agreement is conditional on the state remaining stable between invocations. The headless fixtures exercised absent, nonrunnable, missing-packages and unproved-files states, including importable packages without proof. The recovered state needs actual readiness facts and the final launcher check. C-tools is conditional on the launch route; sentence data may be ready or explicitly deferred. This is evidence for the headless constituents. Native Scenario C remains unexecuted.

### C1

**Independently reproduced routine defects.** The runner's production manifest and registry lookup lists the six expected voices and their genuine 38 pins. With Git blob lengths for the three shipped references, the metadata census is **12,382,615,842 bytes per reading and 24,765,231,684 bytes across both readings**, plus the separately inventoried Chatterbox conditionals. The runner records both readings, per-file associations, digests, sizes or read errors, receipt digests and locks, and independent cache and structural inventories. Direct prerequisites and the shared record checks refuse many individual contradictions.

- **Independent production anchor missing.** With stock production identities as an inert positive control, substitute a same-count Chatterbox reference set, swap the voice associations, change a registry ID, set both readings and the claimed pin to an alternative SHA-256, and change both recorded Qwen3 lock identities to an unrelated lock. The initial validator reported zero problems and the sealed reader returned PASS. The branches know the six display labels, role counts and the count of 38, and compare the remaining claims only within the record. Candidate HEAD/tree/policy checks do not compare these fields with the candidate's source. Derive the expected paths, voice IDs and associations, pin sizes/hashes and lock identities from the exact candidate's production metadata, independently of the observation record, and bind that expectation to the accepted contract for the live and retained paths. Existing manifests and registry provide the necessary inputs. This requires coordinated candidate and retained-evidence wiring.
- **Replacement between traversal and reading.** Static ancestor junctions and a leaf reparse point were refused, as were an unreadable component, an irregular leaf and a mismatched held-file ID. An inert test changed a validated parent to a junction pointing outside its disposable application root, between `path_problem` and `_read_held`. The later `lstat` and `fstat` agreed on the newly redirected file, and the reader returned its SHA-256. Both paths and the target were disposable. Hold the trusted root and each regular ancestor while opening and judging the no-follow leaf handle. `shared.work_area._pin_chain` shows the existing Windows directory-handle pattern. Apply the same containment when inventorying conditionals and directly reading receipt/marker paths that contribute to the proof.

### Quick retained reader and verification

**Acceptable after correction.** A record sealed with only the `docs` check and matching bookkeeping passed before the correction. The reader now requires the fixed ordered static plan and all its required PASS checks. The previously retained `0c6f`, `f5da` and `df1f` read PASS. `d29c` read exact-current at starting HEAD. Legitimate zero pytest, no journeys or scenario, source and tree checks, artifact seal and cleanup were checked. Focused, changed and regression still require executed tests.

Retained implementation evidence by public readback: `26ab` FAIL (4 failed, 17 passed, 14.953 s), `3bdb` FAIL (1 failed, 509 passed, 62.859 s), `b681` PASS (32, 15.360 s), `aba6` PASS (510, zero skips, 68.813 s), `24a0` quick PASS (15.500 s), and `d29c` quick PASS (14.422 s). `aba6` is at `2e32fcfe07e7153d63266233a75f86b76fba4375` and returned stale on `--require-current` solely for `policy_digest`. The 9d60c2f record commit changed the detailed feature maps under the policy digest class alongside the docs.

Independent exact starting-candidate runs were `eae6` focused PASS (221 passed, zero skips, 24.141 s) and `eb68` quick PASS (zero pytest, 9.969 s), gate tree digest `77dad50b972bb9840ce55ade316d60bbd799fb7faa80c5c927fc2e8411a2e8e6`. The preliminary inventory check reported 0 problems across 281 features and the quick run passed doc links and source stamps. Independent `f8ac` retained the expected RED (9 failed, 13 passed, 12.953 s). `228c` verified the first three bounded fixes (230 passed, zero skips, 24.766 s). The archive omission was separately reproduced through both paths before its regression was added. Re-verification on the final committed review candidate uses the formal focused and quick runs labeled `9b1s-independent-final`.

All 24 raw mutation outputs, `report.json`, the unmodified control, and harness were inspected. The reported mutants failed their selected assertions and reported restored bytes (144 s total). The control passed 195 tests (10.8 s). Four representative changes were independently repeated in memory in 0.266 s: removing semantic validation, removing the consent link, bypassing held-file identity and ignoring quick counts. Each switched the relevant negative control from refusal to acceptance. The harness was not rerun in place. The independently composed evidence and inert junction controls took 0.657 s. Their scratch was removed. Named routine gate-contract nodes ran without the two withheld heavyweight nodes. Historical FAIL, BLOCKED and NOT RUN evidence was preserved.

PowerShell, Git, the existing checkout Python and pytest, the ACT gate and inventory checker, the installed review, Git, documentation and test-driven-development skills, and Microsoft Learn and Microsoft engineering documentation were used. Connected capabilities were inventoried without installing, enabling or authenticating any. No real models, caches, audio or environments were modified. No actual model content was read. Only read-only Git/reference metadata, approved routine processes and disposable fixtures were used. No unrelated process was targeted, including the pre-existing process identified by the owner. The full gate, released-baseline audit and native qualification remain outside the review. The semantic module's size is a nonblocking maintainability observation. The rules remain organized by concrete scenario and a broad refactor is unwarranted.

### Planning and Phase 9B-2 entry

Return to planning with the three material source issues above. Withhold the Phase 9B-2 entry recommendation on this baseline. The reduced admission design is compatible in principle with the existing candidate SHA/tree, policy and resolved plan, semantic contract, named platform/effects/network authority, owned stage and child scope, and wall/stall budgets. Its separate checkpoint still owes the machine-wide OS lock, one owner-supervised attempt, terminal and unresolved-cleanup records, and manual recovery after interruption. Preserve the macOS machine-common lock-location proof and owner approval. Admission can be written and tested with inert controls under a separate assignment while both native scenarios remain BLOCKED. 9B-1F-B2, the native offline boundary lifecycle, and the separately authorized AppContainer feasibility work remain prerequisites to the affected native runs. Native macOS fixture/collection work and the consent-placement experiment remain deferred. No release readiness is established. Stop at planning review.

## Phase 9B-1T implementation disposition (Claude Code, 2026-11-30; for Codex's independent re-verification)

Added after the independent record above, which stands as written. Nothing here marks a finding resolved: each correction is **implemented, awaiting Codex's re-verification**. Both native scenarios remain **BLOCKED** (no approved per-run offline boundary) and native qualification is **NOT RUN**. Start `e7c503f1fd19281bc49fe60ec3ea9cf3a524dd0c` (tree `cde501d9cc567bcfba52aea646b1602402691d46`, equal to `origin/0.8.2` at entry); HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. Commits, each reviewable alone: `5412638` (B1), `dd950a6` (C1, held access), `64e1182` (A1/C1, the candidate's own assets), `9eebaa4` (C1 mutation follow-up, tests only) and this record. 9B-1F-B2 (the desktop launch outside `OfflineBoundary.wrap`) and the native offline boundary lifecycle were not changed and remain an **outstanding obligation** before any native offline arm. The accepted 9A-02 voice-worker retirement, unscoped setup cancellation and the POSIX paths were not changed; Phase 9B-2 was not begun.

| Finding | Commit | Disposition | What it does not establish |
|---|---|---|---|
| 9B-1S B1 descendant ownership | `5412638` | The Toolhelp snapshot, `OpenProcess` by PID and creation-time comparison are gone (`_held_descendants`, `_end_held`, `_release_handle` removed; an AST test pins that no process-list route remains). The qualification's intended base sync is now started by `fresh_copy.launch_owned` through one new keyword of `bootstrap._pip` (`launch=`, Windows non-contained branch only; refused where setup itself contains its children; every other caller unchanged; `bootstrap` imports nothing new and no TTS module). `launch_owned` makes the operation's own Job Object (`KILL_ON_JOB_CLOSE`), refuses one whose limits allow breakaway (`BREAKAWAY_OK` or `SILENT_BREAKAWAY_OK`), creates the process `CREATE_SUSPENDED`, assigns it, proves membership with `IsProcessInJob`, and only then resumes it; any failure ends the never-resumed process, closes the job and raises `OwnershipUnavailable`, which the runner records (the stop is then unresolved). The operation job nests inside the outer qualification job. `request_setup_stop(only=proc)` on Windows terminates only when that job is present and Windows confirms the held root is its member: `TerminateProcess` through the held handle with `0x41435453`, then `TerminateJobObject` on the operation job, which reaches only members the OS established. Unproved ownership (no job, not a member, membership unreadable) terminates nothing, falls back to nothing (no `taskkill /T`) and returns False; termination errors and exceptions are recorded, never raised. The runner reads the operation job's own accounting after a bounded settle and closes it in `finally` (recorded, including a failed close). `fresh-windows/2` requires ownership proved before execution, production's owned record, the job terminated, its accounting reading zero active after the settle, and its release (`stop_outcome` gains `ownership-unproved`; `operation_job_problems`). Interruption attribution, operation-job termination, the outer job's end-of-step accounting, resource release and scratch cleanup stay separate claims; zero `ActiveProcesses` is never read as resources released. | No real `uv sync` was interrupted. Native evidence used inert Python children only. Job membership does not prove that every resource was released, and a process outside the job (a service or broker the step asked for) is outside its reach. |
| 9B-1S C1 replacement between traversal and reading | `dd950a6`, `9eebaa4` | Every protected reading and listing holds what it walks. Each folder from the volume's root down -- the application folder among them -- is opened without following it, judged by its own handle (a real folder, no reparse point) and kept open while what is below it is opened: on Windows without delete sharing (`shared.work_area._pin_chain`'s pattern and handle primitives, with no anchor followed, so an application folder reached through a link anywhere above it is refused too); elsewhere relative to the held parent (`openat`). The file is looked at in its held folder, opened there without following it (on Windows shared for reading only: no writer and no deletion while it is read), must be that same file and a regular one, and is read and hashed through that one descriptor. A link, junction or unreadable component, a missing or irregular file, a replacement between the look and the open, or an error while reading is a named problem, never a digest; every handle is released on every path. This covers the pinned model files and references, the Chatterbox conditionals inventory (each subfolder held before it is entered) and its readings, the engine receipts (their digest, and the lock parsed from the very bytes hashed with `engine_env.read_receipt`'s own validity rule) and the model verification records. No permission or ACL is changed. | A reading proves what one reading read: the file inside the application at that moment. Two equal readings show the same content at two moments, not that it never changed between them. No real model was read or hashed. |
| 9B-1S A1/C1 independent production anchor | `64e1182` | Before the scenario starts, and only from a working tree that is exactly its commit (no tracked file changed or deleted, no untracked file in the code scopes), the gate runs the runner's own derivation in a process of its own (`optional_engines.py --expected-assets`): the voice registry, the Kokoro and Chatterbox model pins, the reference pins, the Qwen3 model manifest, the engine registry's environments and each engine project's lock identity give the six voices (registry ids and exact files), the 38 pinned files (engine, role, voices, pinned size and SHA-256), each engine's environment, interpreter, receipt path and lock, and the four model verification records' paths. The gate binds the answer to the run's HEAD, Git tree, policy digest and semantic identity with the canonical SHA-256 of its assets, records it with the contract it seals (`qualification.contract.expectation`), and never starts the scenario without one (BLOCKED). The contract is `optional-engines/2` with `"expectation": "optional-engines-assets/1"`; the initial validator and the sealed reader both require the gate's bound expectation (never anything in the scenario's `identity.json`), and `expected_asset_problems` compares every observed identity with it exactly, naming each mismatch. `optional-engines/1` records are read exactly as sealed and are ineligible for the current candidate; no old record is revalidated against today's manifests and no historical source is executed. No signing, database, second manifest or rule language was added. | The derivation's own correctness is the candidate's production metadata: a candidate whose own contracts are wrong is anchored to its own contracts. No scenario ran and no PASS exists under the new contracts. |

**Guarantees, as built.** The scoped stop acts only on the held root and on members Windows itself put in the operation's job, and establishes that membership before the sync executes; ownership it cannot prove is recorded as unresolved, never acted on. Protected readings cannot be redirected by replacing a held folder (Windows refuses the rename; elsewhere the read stays relative to the held folder) and never hash a redirected out-of-root file. Optional-engines acceptance is anchored to an expectation that the gate, not the run, derived from the exact candidate and bound to it.

**Native measurements (HOME-PC, inert children).** A process placed directly in the operation job cannot break away (`CreateProcess` with `CREATE_BREAKAWAY_FROM_JOB` refused, error 5). A venv `python.exe` launcher nests a job of its own that permits breakaway, but a child breaking away from it stays a member of the operation job and ends with it. The outer qualification job's lifetime accounting counted the whole tree. A grandchild that outlived its intermediate parent was ended by the operation job's termination; a sentinel the test started outside that job survived. The derivation run as the gate runs it opened nothing below the installed models, caches, engine environments or reference recordings and imported no engine package (an audit-hook test); it imports `numpy`, `soundfile` and `pydub` through `tts.chatterbox_synth`, as the runner already did. Census from the contracts and Git blob sizes: 12,380,271,978 pinned bytes plus 962,226 + 661,544 + 720,094 for the three references, 12,382,615,842 bytes per reading.

### Controls and evidence

- **RED.** B1: a stand-in kernel reproduced Codex's PID-reuse route on the starting code: a stale snapshot entry (PID 5555, parent 9001) opened as an unrelated handle whose later creation time passed the comparison, and the scoped stop terminated it (`files/run-temp/t1/red/repro_stale_pid.out.txt`); the new tests failed on the starting code (production stop 10, qualification adapters 22, semantics 8). C1 (held access): the starting reader returned the outside file's SHA-256 after the ancestor junction swap; 8 new tests failed. A1/C1: Codex's substituted record on the starting code, initial validator 0 problems and sealed reader PASS, with the stock control also accepted (`repro_substituted_assets.before.txt`); after `64e1182`, 9 named problems in both paths, sealed INVALID, stock control still PASS (`.after.txt`). Group C's unit tests were written beside its code; the reproduction and the mutants below are its RED.
- **GREEN, direct.** B1: 421 passed (16 pre-existing POSIX-only skips in `test_child_ownership.py`), wider sweep 811 passed. C1: adapters 207, sweep 412. A1/C1: `test_scenario_semantics.py` 209, sweep 774 passed (the same 16 skips), the named gate-contract exact-evidence nodes 103 and scenario and qualification nodes 124 (the two withheld heavyweight nodes excluded). Coverage inventory 0 problems (281 features); every coverage test id collected (dead ids 0).
- **Mutation controls.** 14 one-change mutants (B1 5, C1 4, A1/C1 5) against a passing no-change control (146 tests, 9.4 s); every restore hash-checked. 13 were killed by their targeted tests. One survived: giving the held folders delete sharing left the held-ancestor test passing, because it replaced only a higher ancestor, which the held folder inside it also pins. `9eebaa4` adds the leaf's own folder to that test, and the mutant is then killed. Raw outputs (never committed): `files/run-temp/t1/mutants/` (`summary.json`, one output per mutant, `control.txt`, `B3-held-folder-shares-delete.strengthened.txt`) and the harness `files/run-temp/t1/mutate.py`; about 35 s in all.
- **Scope rules.** The gate-contract module ran by named nodes only; the withheld heavyweight nodes `test_a_phase_8_scenario_is_blocked_without_its_network_grant_or_the_application` and `test_the_m4b_scaling_scenario_runs_its_runner_and_is_blocked_without_the_application` were not run. The Darwin skip policy is unchanged and every new test runs on every platform (no new skip). Every historical PASS, FAIL, BLOCKED and NOT RUN record is unchanged.
- **Formal gates.** The focused and quick gates run on this record's commit, the exact final candidate, and are read back with `--status --require-current`. Their run ids are reported with the completion report and are not written back, so the records stay exact-current.

**Protection and cleanup.** Tests and probes used disposable folders under `files/run-temp/t1/` and pytest's own temporary roots; the native process-tree tests started and ended only inert Python processes they owned, and their junctions lived in their own temporary folders. No real setup or repair, `uv sync` interruption, engine synthesis, model load, model reading or hashing, download, installation, AppContainer, network experiment, elevation, security-policy or ACL change, heavyweight admission, full gate, release archive, promotion, merge, tag, release or history rewrite. No pre-existing or unrelated process was targeted, including the one the owner reported. The primary checkout, D-2 to D-4, D-5 private material, environments, caches, models, audio, archives and historical evidence were not modified. Capabilities used: PowerShell and Git Bash, Git, the checkout's Python and pytest, the gate and its inventory checker, and the superpowers test-driven-development skill. No MCP connector or new capability was installed, enabled or authenticated.

### Phase 9B-2 entry

Compatible with the reduced admission design: the expectation kind and both semantic identities are part of each exact contract, so they are inside the resolved policy SHA-256 and the recorded `qualification.contract` an admission binds, and the bound expectation is recorded beside that contract. The operation job adds nothing to an admission's owned child scope beyond the step's own process tree, which the outer job's accounting still proves. Still required before any native offline arm: 9B-1F-B2 and the boundary lifecycle, then the separately authorized AppContainer feasibility attempt and the reduced 9A-07 admission. Phase 9B-1T stops here.

## Phase 9B-1T independent re-verification

**Disposition.** The three assigned corrections are **not independently accepted as a source and routine-verification baseline**. The original stale-PID termination route is removed, the held content reader passed the replacement controls, and both acceptance paths reject the original substituted asset record. Independent fault probes exposed remaining violations in release evidence, receipt reads, and pre-execution expectation authority. Both Windows scenarios remain **BLOCKED**. Native qualification is **NOT RUN**.

**Candidate.** HOME-PC, D-1 checkout, branch `0.8.2`, start `c7cd4e3058d77938954157645615a87678c0eb82`, Git tree `4fdc9a79e97c2e1ff4ee798559b25aa10d65895d`. The fetched and advertised branch matched. The linear range after `e7c503f1fd19281bc49fe60ec3ea9cf3a524dd0c` contains `5412638`, `dd950a6`, `64e1182`, `9eebaa4` and `c7cd4e3`, all with the maintainer as sole author and committer. Twenty tracked paths changed across those commits. The tracked worktree and index were clean at entry. The untracked scratch root was pre-existing. Production worker retirement, the accepted Scenario C and quick-reader behavior, the accepted packaging and containment corrections, stderr synchronization, and the Darwin skip rule stand at their previous scope.

### B1 · Scoped stop and operation release

The retained stale-PID stand-in shows a termination delivered to unrelated synthetic handle 555. The current scoped path contains no Toolhelp traversal, PID-based child open, parent and creation-time ownership inference, or unscoped `taskkill /T` fallback. The intended runner uses a dedicated kill-on-close Job Object, creates the operation suspended, assigns it, checks kernel membership, and resumes it. The production stop uses the held root and the job after confirming membership. The exact observed registration, PID and creation identity, successful held-handle termination with `0x41435453`, matching exit, and `PIP_STOPPED` attribution passed routine controls. Ordinary unscoped cancellation passed its control. The POSIX production path was preserved by source comparison.

The independent focus repeated bounded native Windows Python controls for nesting, assignment refusal before execution, termination of a grandchild after its intermediate parent exited, and preservation of a test-owned sentinel outside the operation job. Retained evidence showed a direct child request that tried to break away failed with error 5. A child using the venv launcher could be created with that flag and still belonged to the operation job. Both ended with the job. Windows nests jobs with membership inherited down the hierarchy when the immediate job forbids breakaway, and the outer job accounts for nested processes. [Microsoft: Nested Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs)

- **Confirmed source and routine defect.** `OperationJob.close` delegates to `ProcessJob.close`, which discards the Win32 `CloseHandle` return value and clears its reference. An inert kernel returning zero yielded a normal return and a forgotten handle. `RunnerSeam._release_operation` would record that as `closed: true`. The existing regression substitutes a method that raises and misses a false kernel return. `operation_job_problems` also returned no diagnostics for success flags accompanied by a nonzero job termination error, a release error, and accounting with only `active: 0`.
- **Confirmed source gap on refusal.** `_end_unstarted` drops a kill or wait error on the assumption that closing the operation job will end its member. This does not establish cleanup after an assignment failure. The outer qualification job is a separate cleanup boundary. The compatibility branch in `RunnerSeam._pip` also calls the old runner without a launcher when its signature lacks the seam. The current candidate's runner has the seam. The compatibility path still contradicts the fail-closed contract.
- **Smallest correction.** Check the real close result in the qualification adapter, report suspended-process cleanup independently of launch refusal, refuse to call a runner without the owned-launch seam, and make the shared `fresh-windows/2` rule reject incomplete or contradictory job results. Preserve the accepted voice-worker implementation. Keep attribution, operation-job termination and accounting, outer-job accounting, handle release, and scratch cleanup as distinct facts. Native failure of a real Windows close was not induced.

### C1 · Held protected paths

The original retained junction control returned the outside disposable file's SHA-256 (`c4b4bc46d66395ae40792d29dbd4e9b3f2a3af9aac53c30d3eaeb8fc610b7096`). The independent current-code controls refused the same post-walk junction and exercised attempted replacement of both a higher ancestor and the leaf's own folder during the held read. The higher-ancestor case can benefit from the handle to its child directory. The strengthened mutant allowed the immediate parent to be renamed, and the immediate-parent assertion failed. The unmodified reader refused both placements.

The Windows walk begins at the volume root, checks each directory's held attributes for reparse points, and omits delete sharing until the file read ends. The leaf is opened no-follow, checked for the same file identity, and read and hashed through a single descriptor. POSIX resolves beneath held descriptors by source inspection. Routine controls covered static reparse points, errors during traversal and reading, file identity mismatch, release of acquired handles on read error, and cache listing diagnostics. Held content access covers pinned models and references, conditionals, and the digests of receipts and verification records. Two equal full readings establish what was read at those two times. Structural inventories record names and sizes. [Microsoft: CreateFileW sharing and open flags](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)

- **Confirmed source and routine defect.** `receipts` derives its digest and lock from the held bytes, then independently calls `engine_env.receipt_problem`, which opens that receipt again by path using `read_receipt`. A stand-in paired a held digest with a call trace of the second read. That path is invoked even when a protected receipt is unsafe. The existing junction regression asserts refusal of the digest and lock, leaving the path-based readiness read unobserved. The scenario's earlier production readiness checks also have their own path-based receipt and verification-record readers. This remains a protected access gap even when the eventual verdict would refuse the missing digest.
- **Smallest correction.** Make the qualification's receipt validity and lock derive from one contained read and a shared payload validator. Audit the protected receipt and record reads reached by the qualification's production readiness probes and pass the same held access into those probes. Add a disposable access-observation control which fails on an ordinary fallback read, including when the held read refuses. No real installed model or reference content was opened by the independent probes.

### A1/C1 · Candidate-bound expectation

The original retained record used substituted Chatterbox references and voice associations, the wrong registry ID, consistent false pin/readings, and a different Qwen3 lock. The baseline initial validator reported zero problems and its public sealed reader returned PASS. The corrected retained reproduction reported nine candidate-identity mismatches and sealed INVALID. Its stock inert control passed both paths. The independent current selection repeated the substituted-record rejection and the stock and sealed positive controls. The shared validator also rejected wrong bound HEAD, tree, policy, semantics, kind, and digest, wrong assets and interpreter identities, and incomplete readings. The scenario's identity cannot replace the expectation in the gate's contract. Both `/1` contracts stay readable under their historical semantics and are ineligible under current policy. No historical source was run.

An independently audited metadata-only derivation returned the six intended voices and 38 pins. The model sizes sum to 12,380,271,978 bytes. The three committed reference blobs have lengths 962,226, 661,544 and 720,094 bytes, for **12,382,615,842 bytes per reading** and **24,765,231,684 bytes for both**. The Chatterbox conditionals are separate. The derivation matched production voice, asset, engine, interpreter-path, lock, receipt and four model-record metadata. The audit observed no protected open or listing, subprocess launch, network activity or real engine import. The expected interpreter paths are production metadata for the candidate's own environments. The observed interpreter and receipt identities still have to agree with them.

- **Confirmed source and routine defect.** `candidate_expectation` accepts `{"assets":{"schema":"optional-engines-assets/1"}}` as a usable response and computes its digest. The independent stand-in observed this result. `check_scenario` gates its launch only on `unavailable`. This incomplete derivation therefore permits execution, though semantic acceptance subsequently rejects the record.
- **Confirmed source gap.** The derivation uses the initial fingerprint for the dirty-tree decision. The Git tree is looked up from the initial SHA and the raw policy file digest is read from the working tree, while the child executes the live runner and its imports. No fresh source identity is established at that boundary or checked after derivation before launch. The end-of-run fingerprint catches persistent drift after the scenario has already run. The stage scrubs selected Python variables, but `-B` disables writing bytecode, and Python startup and reads of cached or ignored importable files are outside the starting check. The independent standby fingerprint probe observed no fresh identity call. No source substitution on the live checkout was attempted.
- **Smallest correction.** Prove the source and effective policy used by the derivation belong to the admitted candidate, verify that identity at the execution boundary, and validate the complete expectation before the scenario may start. An isolated candidate source for derivation or verified import origins and bytes can provide the proof. Preserve the same sealed contract and the historical reader. Canonical hashing of the answer establishes consistency of the recorded answer. The answer's digest alone supplies no source provenance.

### Evidence and planning

The implementation records `2026-11-30_114044_focused_6cf6` (607 passed, 16 policy skips, 58.500 s) and `2026-11-30_114151_quick_070a` (PASS, 9.532 s) were produced at the starting SHA. The public reader returned PASS and exact currentness for both at entry. The independent initial focused gate `2026-11-30_115351_focused_fd2d` passed 193 tests, with zero skips, in 25.593 s. Preliminary doc links resolved and the reviewed inventory showed 0 problems across 281 features. The compact formal selection uses named gate-contract nodes and excludes the two withheld heavyweight nodes. Final focused and quick runs are identified in the completion report so their sealed identity remains current.

Inspected the red and green records, design notes, extraction and audit evidence, mutation harness, 14 raw mutant results, and the unchanged control. Thirteen mutants failed initially. The delete-sharing mutant passed the higher-ancestor case, then failed the strengthened immediate-parent case with one failure and one pass. The unchanged control passed 146 tests (7.93 s pytest, 9.4 s elapsed). Restoration is reported by the supplied harness. The independent review repeated critical current-code controls and retained the original counterexample outputs as implementation evidence. It made no source corrections. Historical results and raw evidence were preserved.

Return to planning for these specific source obligations before accepting Phase 9B-1T and entering Phase 9B-2. The reduced admission design can bind the exact candidate SHA and tree, effective policy and resolved plan, semantic contract and applicable asset expectation, platform and named scope, effects and network permissions, owned stage and child execution, and wall and stall budgets. It still requires one owner-supervised attempt, the machine-wide OS lock, one-use permission, terminal and unresolved-cleanup evidence, and manual recovery. The operation job sits within the stage's ownership and supplies no admission authority. The future offline boundary belongs in the same authorization and ownership lifecycle. Inert admission controls can precede separately authorized AppContainer feasibility. Preserve owner approval and native exclusion proof for the macOS machine-common lock, followed by applicable offline integration and B2, macOS fixture and collection work, consent placement, the released-baseline review and native qualification.

PowerShell, Git, the checkout interpreter and pytest, the ACT gate and inventory tools, installed review, Git and documentation skills, and Microsoft Learn were used. Installed connected capabilities were inventoried without changes. The review used disposable gate scratch, retained evidence, metadata, Git blob lengths and tests with owned inert processes. The reported pre-existing process was not targeted. The primary checkout, private material, historical records, environments, models, caches, audio and archives were preserved. Both scenarios remain **BLOCKED** and native qualification is **NOT RUN**.

## Phase 9B-1U implementation disposition (Claude Code, 2026-11-30; for Codex's independent re-verification)

Added after the independent record above, which stands as written. Nothing here marks a finding resolved: each correction is **implemented, awaiting Codex's re-verification**. Both Windows scenarios remain **BLOCKED** and native qualification is **NOT RUN**. Start `39f57884cdf857f5b94185a2fae5b4e73f89b91e` (tree `ea7543561113b446b8db59e6769786702716e50d`, equal to `origin/0.8.2` at entry); HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. Commits, each reviewable alone: `5c33375` (B1), `19189f6` (C1), `9601f1d` (A1/C1), `20d5042` (A1/C1 mutation follow-up, tests only) and this record. 9B-1F-B2 and the native offline boundary lifecycle were not changed and remain outstanding. The unscoped Stop, the POSIX paths and the accepted 9A-02 voice-worker retirement were not changed. Phase 9B-2 was not begun.

**Versioning.** `fresh-windows/3` and `optional-engines/3` are the current contracts. `/1` and `/2` records are read exactly as sealed by their own unchanged rules and are ineligible to qualify the current candidate (`runstore.qualification_eligibility`, unchanged). No sealed `/2` record exists. The expectation kind stays `optional-engines-assets/1`: the assets' shape is unchanged; completeness is a rule of the `/3` contract, and the derivation is recorded beside the assets, so the assets' digest is unchanged.

| Finding | Commit | Remaining defect and reproduction | Correction | What it does not establish |
|---|---|---|---|---|
| 9B-1T B1 operation release and refusal cleanup | `5c33375` | `OperationJob.close` discarded `CloseHandle`'s answer: with the kernel returning FALSE, close returned normally, the handle was forgotten and the seam recorded `closed: true`. `operation_job_problems` accepted success beside a job error, `closed` beside a close error, `active: 0` without lifetime accounting, `ever: 0` and a negative settle. A refused launch recorded no cleanup of its suspended process. A runner without the owned-launch seam was still asked to run the intended `uv sync` (`files/run-temp/u1/red/repro_b1.out.txt`). | `OperationJob.close` reads the kernel's answer: FALSE raises `ReleaseFailed` and keeps the handle; `release_record` states `checked`, `ok`, `error` (and the handle kept). A refused launch reports its own cleanup apart from the refusal (`_refusal_cleanup`): the held process is killed, waited for (15 s) and reaped; the job's accounting is read and its release checked; each kill, wait, accounting and release failure is named under `unresolved`, and `complete` is true only when nothing is. `OwnershipUnavailable.cleanup` carries it (another exception gets it as a note), so both the refusal and the cleanup errors survive. Closing the job is never assumed to end a non-member, and the outer qualification job stays a separate boundary. A runner without the seam is never invoked (no `Popen`, `taskkill /T`, PID or unscoped fallback): the stop records `not_started` and the step is refused. After any start, the watcher is stopped and joined (5 s) and the release, answer or error, exit code and identity are recorded even when the runner raises. `fresh-windows/3` (`operation_job_problems(complete=True)`) requires no termination error beside success, typed and bounded accounting with lifetime `ever` (1 to 4096) and a positive settle bound, a checked successful release with no close error, and an empty `unresolved` list. | A real kernel `CloseHandle` failure was not induced natively: a proxy returns the kernel's FALSE shape around a real Windows job. A kept handle keeps the job alive until the gate process ends. Scratch is still removed only on PASS, which unresolved cleanup can never be. |
| 9B-1T C1 path reads of protected records | `19189f6` | The qualification's readiness probes read receipts and model records by path: `engine_environments` and the panel's voice readiness opened them ordinarily, and `receipts()` read each receipt held and then again by path through `engine_env.receipt_problem`, also after the held read refused it (`repro_c1.out.txt`: a junctioned Kokoro environment still produced an ordinary receipt open). | New stdlib module `scripts/shared/record_access.py`: one `read_bytes` for these records, the ordinary path read unless a caller supplies a reader for a block (`reading_through`, a context variable restored on exit; inside the block only that reader runs and its refusal is the record's unreadability, never followed by a path read). `engine_env` separates parsing and validation from reading (`parse_receipt`, `receipt_payload_problem`; `read_receipt` and `receipt_problem` compose them and answer as before); `model_assets._record` and `qwen3_runtime.model_status` read through `record_access`. The qualification runs `engine_environments` and `voice_readiness_problems` inside `held_records(root)`, whose reader is `held_record_reader` (`path_problem` as the cheap first look, then `_read_held` at most 1 MiB; a missing record is `FileNotFoundError`, every other refusal `RecordRefused`). `receipts()` reads each receipt once, held, and derives its digest, payload, lock and the application's own verdict from those bytes. Production callers supply no reader, so the application reads exactly as before; no global monkeypatch, no rewrite of other file access. | Not routed through held access (review targets): model-file readiness (sizes, and a hash where no record vouches), Qwen3 `state.json`, `pyvenv.cfg` and the managed interpreter's build stamp, the transcriber marker, and `fresh_copy.engine_state`'s receipt check (fresh-windows scope). A thread started inside the block does not inherit the reader. A held reading proves the bytes of that reading. |
| 9B-1T A1/C1 derivation provenance and completeness | `9601f1d`, `20d5042` | `candidate_expectation` accepted `{"assets": {"schema": "optional-engines-assets/1"}}` with a digest, and `check_scenario` would have launched on it. The derivation ran the working tree's runner (`python -B optional_engines.py --expected-assets` in the checkout), so an untracked or ignored module, stale bytecode, an unrelated origin or startup injection could supply it; no identity was taken again at the boundary (`repro_a1.out.txt`). | **Derivation.** `verify.candidate_expectation` holds the effective policy to the candidate's committed policy (parsed), extracts the derivation's scopes (`scripts`, the qualification runners, the gate's helpers: 211 files at `9601f1d`) blob by blob from the candidate's Git tree into the gate's own scratch (`helpers/candidate_source.py`: regular files only, every blob id checked, read-only, then exactly the manifest), and runs the extracted `helpers/derive_expectation.py` there: `-I -S -B -X pycache_prefix=<an empty folder>`, the gate's own site-packages named explicitly, an empty working folder. The driver refuses every bytecode read and records each candidate source compiled with its blob id, every file opened and folder listed, every third-party import (origin and version), every effect (process, network, file or folder change) and every library loaded through `ctypes`. `candidate_source.report_problems` holds the report to the manifest: executed and read files are the candidate's blobs; every module, import-path entry and opened path is the candidate's, the interpreter's own library (not its site-packages) or a named site-packages; a module named like the candidate's comes from it; no effect; only bare system library names; the bytecode prefix still empty; the extracted folder still exactly the manifest. The record carries its `derivation` (source, tree, file count, manifest digest, committed policy digest, isolation, executed count, third-party account, `proved`). **Before launch.** `check_scenario` applies `runstore.expectation_problems`, the rule every reader of the sealed record applies, which for `PROVED_EXPECTATIONS` also requires complete content (`expectation_content_problems`: the six voices with engine, registry id and exact files; 38 pins at canonical relative paths with role, size, SHA-256 and two-way voice references; each engine's environment, interpreter, receipt path and lock; the four model records; nothing missing, duplicated or unexpected) and a proved derivation (`derivation_problems`). It then checks drift (`candidate_drift`: a fresh fingerprint, HEAD, tree, policy file digest and parsed policy). Any failure is BLOCKED and the runner is never supervised. | The expectation is the candidate's own production metadata: a candidate whose contracts are wrong is anchored to them. The gate's interpreter and its site-packages are trusted (numpy 1.26.4, soundfile 0.13.1, cffi 2.1.1, pydub; origins checked, versions recorded, bytes not pinned). Native code opening files directly is outside Python's audit events. The drift check is one moment before launch; later change is the run's own evidence's and the closing fingerprint's concern. The scenario itself still runs the working tree, which the drift check binds to the commit at launch. No scenario ran and no PASS exists under `/3`. |

**Guarantees, as built.** The operation job's release is the kernel's answer, and a refused launch's cleanup is evidence of its own, never inferred from the refusal or from the outer job. Inside the qualification, every receipt and model record its readiness probes reach is read held, once, and judged by the application's own rule on those bytes. The optional-engines expectation is complete, comes from the candidate's committed source alone, is checked before the scenario could start, and the candidate is checked again for drift at that boundary.

### Controls and evidence

- **RED.** B1: the reproduction above, and 23 of the new B1 tests failed on the starting code (`red/B1-pytest-red.txt`). C1: the reproduction's access trace (ordinary opens in all three paths). A1/C1: the reproduction above, and 82 tests of `test_scenario_semantics.py` failed on the starting gate code, restored afterwards byte for byte against recorded hashes (`red/A1-pytest-red.txt`).
- **GREEN, direct.** B1 targeted 466 passed. C1 sweep 1,083 passed, 4 skipped. A1/C1 sweep 683 passed; `test_scenario_semantics.py` 289. Coverage inventory 0 problems (281 features); every coverage test id of the changed modules collected (dead ids 0). A preliminary focused gate before this record: 1,013 passed, 16 policy skips, 0 withheld.
- **Adversarial and positive controls (A1/C1).** Real derivations in disposable repositories: the committed answer survives a dirty tracked module, untracked and ignored shadow packages, stale bytecode stamped as the module's own, a substituted live runner, and PYTHONPATH, sitecustomize, usercustomize and startup injection; each trap is first shown live in an ordinary reading. Tampering with the extracted source (module replaced, shadow package, planted bytecode, driver replaced) is never proved. Runners that read the live checkout, write, start a process, or cannot answer are refused; so are an unusable report, a field named twice and fabricated provenance; the policy must be the committed one. The real candidate committed into a disposable repository derives six voices, 38 pins (35 models, 12,380,271,978 bytes; 3 references pinned by content) and no completeness problem, equal to the checkout's own reading. 29 completeness and 8 provenance damages are refused live and sealed; an `optional-engines/2` record reads PASS as sealed and is ineligible. A native positive control derived the committed candidate at `9601f1d` exactly as `check_scenario` does: proved, 1.0 s, 35 candidate modules executed, no expectation problem, no drift (`native-derive/summary.json`).
- **Mutation controls.** 12 one-change mutants (B1 2, C1 2, A1/C1 8) against a no-change control (11 selections, all passing); all 12 killed; every restore hash-checked (`mutants/results.json`). The driver's bytecode refusal, removed, is also refused by 12 gate-level derivation tests (the attempted read appears as an outside open); `20d5042` adds a direct driver test with valid, stamped bytecode. Its first commit message wrongly said that mutant survived the gate-level tests; it was corrected before push.
- **Scope rules.** The gate-contract module ran by named nodes only; the two withheld heavyweight nodes were not run. The Darwin skip policy is unchanged; no new skip. Every historical record is unchanged.
- **Formal gates.** The focused and quick gates run on this record's commit and are read back with `--status --require-current`. Their run ids are in the completion report and are not written back.

**Evidence (never committed).** `files/run-temp/u1/`: `red/`, `green/`, `mutants/`, `native-derive/`, `probes/`, `impl-b1/`, `impl-a1/`, `tools/`, `design.md`.

**Protection and processes.** Only disposable folders under `files/run-temp/u1/`, pytest's temporary roots and the gate's own scratch were written. Native tests started and ended only inert Python processes they owned; no process was targeted by a historical PID. No real setup, `uv sync`, install, synthesis, model or reference reading or hashing, network, elevation, firewall, WFP or ACL change, AppContainer, heavyweight admission, full or qualification run, release, merge or tag. The primary checkout, private material, environments, caches, models, audio, archives and historical evidence were not modified. Capabilities: PowerShell and Git Bash, Git, the checkout's Python and pytest, the gate and its inventory checker, and the superpowers test-driven-development skill. No connector or capability was installed, enabled or authenticated.

**Review targets.** B1: `fresh_copy.OperationJob.close`, `release_record`, `_refusal_cleanup`, `launch_owned`, `RunnerSeam._pip`, `_launch`, `_release_operation`; `scenario_semantics.operation_job_problems`. C1: `shared/record_access.py`, `engine_env.parse_receipt` and `receipt_payload_problem`, `model_assets._record`, `qwen3_runtime.model_status`, `optional_engines.held_record_reader`, `held_records`, `receipts`, and the reads listed as out of scope above. A1/C1: `helpers/candidate_source.py`, `helpers/derive_expectation.py`, `verify.candidate_expectation`, `candidate_drift`, `GateRun.check_scenario`, `runstore.expectation_problems`, `scenario_semantics.expectation_content_problems` and `derivation_problems`.

### Phase 9B-2 entry

Compatible with the reduced admission design: both semantic identities and the expectation kind are inside each exact contract, so inside the resolved policy digest and the recorded `qualification.contract`; the derivation record sits beside the bound expectation in that contract; extraction and derivation use the run's own owned scratch. Still required before any native offline arm: 9B-1F-B2 and the boundary lifecycle, the separately authorized AppContainer feasibility attempt and the reduced 9A-07 admission. Phase 9B-1U stops here.

## Phase 9B-1U independent closeout

**Disposition.** B1, C1 and A1/C1 are independently accepted at source and routine scope after the bounded corrections below. Close Phase 9B-1 and return for planning review of Phase 9B-2 reduced heavyweight admission. Both Windows scenarios remain **BLOCKED**. Native final qualification is **NOT RUN**. The separate B2 desktop route, offline boundary lifecycle, AppContainer feasibility and native macOS obligations remain due.

**Starting candidate.** The fetched and advertised branch 0.8.2 matched 72715ada61c87236c0537f05acc0c9924351553d and the Git tree was 1c600b7f6b3d8a133ce45337c32202f854331390. The tracked worktree and index were clean. The linear range after 39f5788 held exactly 5c33375, 19189f6, 9601f1d, 20d5042 and 72715ad, all with the maintainer as sole author and committer. It changed 25 tracked paths. The mutation follow-up changed a test and its coverage mapping, and the last commit changed only records and maps.

### B1 · Operation ownership, release and cleanup

The kernel-interface control returned FALSE for CloseHandle and the operation reported a checked failure with the original handle. A succeeding kernel response established closure. The assignment, membership and resume refusal cases use the original suspended process and never resume it unowned. Kill and wait failures remain separately visible. A runner without the owned-launch seam is refused before invocation. The scoped stop uses the registered Popen, held process handle and confirmed Job Object membership. PID-snapshot and taskkill fallbacks are confined to other production paths. The independent native inert controls exercised Job Object nesting, refusal before execution and descendant cleanup with a separate owned sentinel. They distinguished the operation job from the qualification job.

The refusal path had reported completion after a failed accounting call and with an active process still counted. Both cases now remain unresolved even when the release succeeds. A Job Object acquired before a failed initialization uses the qualification's checked cleanup callback. The stand-ins exercised a FALSE initialization result and an exception from configuration, each with both release outcomes. A refused release retains the operation object, handle and kernel interface for the lifetime of the scenario process. The diagnostic number supplies no authority to retry a failed close. A watcher that misses its join bound retains the operation owner and keeps its private observations out of the terminal record. A late watcher completion cannot turn the result into a successful stop or run concurrently with handle closure. The accepted worker retirement, ordinary Stop and POSIX behavior keep their existing paths and defaults.

### C1 · Held records and qualification readiness

Independent controls confirmed the same held bytes supply each receipt's digest, payload, lock and application verdict. A refusal causes no ordinary receipt or record read. Disposable Windows junctions and the intercepted replacement cases covered the leaf, its immediate parent and a higher ancestor. The outside sentinel content stayed unread. The reader restores the prior context on normal and exceptional exit. The protected readiness calls in this scenario run synchronously in that context.

Missing, stale, malformed and refused verification records reached the ordinary model file hash during prerequisites on the starting code. The qualification now requires a current held record to conclude readiness. A current record works without hashing and production retains its ordinary fallback. The panel readiness path had also called the ordinary reference hashes on a cache miss or clone check. Qualification passes a structural reference check and proves content in the first and second held full readings. Inert replacement references passed the structural check and failed the held content comparison. The production reference paths still compare the recordings with their pins. The protected small-record limit now refuses files already over 1 MiB before content access, with at most one additional byte checked for growth. An oversized inert file formerly reached the full read loop. Receipt and model-record evidence use the same limit.

Qwen3 state.json is the install completion record used in readiness and now uses the same scoped reader. pyvenv.cfg and the managed interpreter BUILD stamp still serve as environment identity metadata. Model sizes and file kinds remain structural observations. The transcriber marker is outside this six-voice readiness call path. The receipt check in fresh_copy.engine_state concerns the disposable fresh-windows copy. Context variables are scoped to the calling context and new threads do not acquire this reader automatically. These limits preserve the scope of the protected-record and model-content contract. Runtime access during future authorized synthesis is a separate obligation.

### A1/C1 · Candidate expectation and provenance

Verified the committed-policy comparison, Git blob extraction, isolated startup and bytecode refusal, import-origin checks, pre-launch drift check, and the gate's independent expectation. The original substituted-asset fixture fails live and sealed. Complete positive evidence passes both, and damaged completeness or derivation evidence blocks supervision. The gate keeps its own expectation when the scenario reports observations.

The earlier driver audited a pathname and hashed its later content. A disposable pins file containing a different value was consumed and restored before that later hash. The gate reported a proved expectation from the substituted value. The same read path serves all six engine project and lock identities, the Qwen3 model manifest and the two speech metadata tables reached during imports. The driver now reports the blob identity of the bytes actually returned for these reads. A later read cannot replace evidence of a different earlier reading. Other Python opens under the candidate that cannot be bound to consumed bytes are refused. The gate supplies the committed driver bytes over stdin, and the isolated interpreter hashes the same bytes it compiles. A temporary substitution of the extracted driver did not execute. The gate still checks the extracted tree at the end. Isolation uses the gate interpreter and its explicitly named trusted site-packages with origin checks. Python audit evidence describes observed interpreter activity. The drift check establishes identity at its pre-launch observation. Native I/O and continuous immutability remain outside those guarantees.

The committed metadata scope is six voices and 38 pins. Git blob sizes for the three references and pinned model metadata give 12,380,271,978 model bytes and 12,382,615,842 bytes for one complete reading, or 24,765,231,684 for two. Chatterbox conditionals are recorded separately. The independent derivation uses source and metadata only.

### Sealed evidence and verification

Current acceptance uses fresh-windows/4 and optional-engines/4. Fresh-windows/4 also rejects a successful release with a retained handle or omitted error result, and a stopped operation accompanied by a launch refusal. Optional-engines/4 explicitly binds its driver and consumed metadata provenance. The expectation kind remains optional-engines-assets/1. The new proof and contradiction rules apply in both initial and retained acceptance. Inert historical controls read /1, /2 and /3 under their original rules and report them ineligible for the current qualification. No historical source was executed for readback.

At entry the public reader returned PASS and exact currentness for 2026-11-30_134127_focused_8829 and 2026-11-30_134355_quick_cf77. The focused result holds 1,013 passes and 16 policy skips. The retained implementation RED, GREEN, native metadata derivation, probe and design records were inspected. The 11 no-change mutation selections passed and the 12 mutant results reported failures and restoration. The eight recorded baseline hashes matched the starting Git blobs, two with their checkout CRLF conversion. The disclosed temporary prefix returned no directories. The independent RED 2026-11-30_142019_focused_5ad8 reproduced 11 failures with 13 passing controls. The next run 2026-11-30_142625_focused_ae37 retained five test fixture and coverage mapping failures while 555 tests passed. The corrected Windows adapter, semantic and application-boundary focused run 2026-11-30_142958_focused_fafc passed 564 tests with zero skips in 72 seconds (55.32 seconds in pytest). Inventory reported zero problems across 281 features. The required post-record focused and quick runs and exact public readbacks depend on the owner resolving the bundled reference fingerprint scope. Their IDs are reported separately so the records stay current.

Local evidence is under files/run-temp/u1, files/run-temp/uclose and the gate's outputs directory. The gate-contract module is selected by named routine nodes and both withheld heavyweight nodes remain excluded. The Darwin skip policy stands. PowerShell, Git, the checkout interpreter and pytest, the ACT gate and inventory tools, the installed Git, review, test and documentation skills, and official Microsoft and CPython documentation supported the review. Installed capability surfaces were inspected. No external connector or new capability was used for repository or evidence access.

The dedicated controls used synthetic records, disposable repositories and junctions, and owned inert processes. The gate's existing currentness fingerprint reads every tracked file, including bundled reference WAVs, and the pre-existing real-commit adapter comparison reads the shipped Git blobs. These incidental content reads occurred during the initial routine checks before the scope conflict was identified. The independent metadata derivation uses Git blob lengths for references. No installed model or untracked owner reference content was opened or hashed. The primary checkout and historical evidence were preserved. Native qualification, dependency actions, network experiments, admission and boundary implementation remain outside this closeout.

## Phase 9B-2 implementation disposition (Claude Code, 2026-11-30; for Codex's independent verification)

Added after the Phase 9B-1U independent closeout above, which stands as written. Finding 9A-07 is **implemented, awaiting Codex's independent verification**; it is not marked resolved. Both Windows scenarios remain **BLOCKED**, native qualification is **NOT RUN**, and macOS heavyweight admission is **BLOCKED** (A5-M is not approved). Start `5692880bf0ae5e4b81434aa9465018e992ca3ed9` (tree `e68c2f62280075de206eb5a86ca99edad768f1d6`, equal to `origin/0.8.2` at entry); HOME-PC, `C:\ACT-Dev`, branch `0.8.2`. Commits, each reviewable alone: `866e665` (two defects already present at the start, below), `8ce6418` (the admission) and this record. No heavyweight attempt was made, no owner authorization was minted, displayed for consent or consumed, and the production control directory was not initialized.

**Defects present at the start (`866e665`).** `helpers/derive_expectation.py` (9B-1U) was an unclassified executable entrypoint, so `test_every_executable_verification_entrypoint_is_classified` failed; it is now classified `support`, bounded, with no effects. The 9B-1U closeout added two `../../plans/` links to `GATE.md`, which the synthetic gate trees (they copy the gate folder, not the plans) report as broken in their doc-links check; both are now path text, like the earlier ones. Both surfaced in the broad GREEN run below.

### Mechanism (`8ce6418`, `helpers/admission.py`, contract `act-admission/1`)

| Part | As built | What it does not establish |
|---|---|---|
| Where | `--mode full` (after collection, before any stage) and `--mode qualification --scenario` (after the plan, the independent expectation and the drift check, before the first effect). Focused, changed, regression and quick runs need and take no admission. The existing gate, plan, supervisor and run store are reused. | Journeys outside a full run and the `--plan` modes are unchanged; nothing new runs heavyweight work. |
| Authorization (A6-R) | The gate displays the bound identity: clean HEAD and Git tree, tree fingerprint, policy and plan digests, platform, mode and scope, the scenario's contract and expectation, effects, network grant, each stage with its permitted entrypoints, pytest nodes, starts and budget, and the attempt's total deadline. It then reads `ADMIT <first six characters of the attempt id>` from a real console (`GetFileType` is a character device and `GetConsoleMode` answers; a pipe, a file, `NUL` or an agent's redirected shell refuses). Any other answer declines. Nothing is consumed before the answer. | A console proves a console, not a person: the owner's supervision of that console is the authority, as approved. |
| Exact binding | Before consumption, `execution_plan.admit` re-resolves the identity and its digest is compared with the confirmed one. A change names the changed fields and refuses (`mismatch`). A dirty tree refuses before display (`identity`). The fingerprint must equal the run's start fingerprint. Authorization expires 600 s after it is displayed, checked at the answer and again at consumption. | The binding is the candidate's identity at consumption. Later drift is the existing closing fingerprint's concern. |
| Serialization (A5-W) | `Global\ACT-Dev-Heavyweight-Admission-1` is opened with `CreateMutexExW` and an explicit descriptor `O:<user>D:P(A;;0x1f0001;;;SY)(A;;0x120001;;;<user>)(A;;RC;;;OW)`, requesting only synchronize, modify-state and read-control. `CreateMutexW` would ask for all access, which this descriptor denies. Every open is verified: kernel name `\BaseNamedObjects\...` (`NtQueryObject`, so machine-wide and not a session object), owner and access list (`GetSecurityInfo`). A held lock refuses (`busy`) with no wait. A denied, squatted (another descriptor, synchronize-only, or another kind of object) or unverifiable lock refuses with no fallback. `WAIT_ABANDONED` is recorded as `lock_abandoned`. | Windows destroys a mutex with its last handle, so a killed sole holder leaves no abandoned object. The durable record (below) is what blocks the next attempt, not the mutex. |
| Control directory | `C:\ACT-Dev\files\dev-work\heavyweight-admission` (already gitignored). It is created only by `verify.py --admission-init`, under the lock, with `CreateDirectoryW` and a protected descriptor (SYSTEM, Administrators and the user, inherited). Every use verifies that no component of its path is a link or junction, its owner and access list, and that it holds exactly `authority.json` and `attempts/`. Any other content refuses. | It was not initialized here: the owner runs `--admission-init` once at the console before the first real attempt. Its descriptor and checks were proved on synthetic control directories through the same code. |
| Consumption | Under the lock: any unresolved attempt (record `admitted`, `running`, `interrupted` or `unresolved`, or a stray `.next`) refuses. Then expiry and revalidation run, and the attempt record is created with `O_CREAT|O_EXCL` and fsync. A refusal after the lock carries the lock's facts. Nothing is refunded: an expired, interrupted or failed attempt stays consumed. | |
| Stages and budgets | Each stage is recorded `running` before it starts (`bind_stage`: scope, count and deadline enforced) and runs in its own named kill-on-close Job Object (`Local\ACT-Admission-<attempt>-<index>-<nonce>`, `winproc.run_supervised(job_name=)`; a name that already exists refuses). Children receive `ACT_ADMISSION_STAGE=<attempt>/<index>/<nonce>`. The stage end records exit code, process id, seconds, survivors and the kernel's answer to closing the job. The attempt deadline is the sum, over stages, of each stage's count times its wall, drain and twice its kill-wait bounds. | The deadline is checked when a stage starts and at each child check. The existing supervisor timeouts enforce wall time. |
| Child side | Outside routine verification, a gate-launched root (the acceptance runner, its adapters, the qualification runners and the scaling programs, judged by the calling code file) and every `check_operation` proceed only when `stage_problems` is empty. The binding must match a `running` record and stage with that nonce, permit the entrypoint (scenario children are declared in `verification.json` `"children"`) and the effect, be within both deadlines, and the process must be a member of that stage's job (`OpenJobObjectW(JOB_OBJECT_QUERY)` plus `IsProcessInJob`; nested jobs count). The gate's own operations use the attempt it holds (`held_permits`). `routine_effects.admitted` admits a declared pytest node only in an admitted full run's pytest stage. Inside routine verification nothing changed: the marker still refuses. | The check runs in the entrypoints' own bytes, like the routine guard: native code or a hostile process are outside it. On POSIX `stage_problems` always answers "no stage binding is proved on this platform (A5-M)". |
| Terminal records | `finalize` seals `results.json` with `results["admission"]` and only then writes the terminal record naming the run id and seal. The record is `closed` when every stage's cleanup was verified (no survivors, job closed), otherwise `unresolved`. The lock is released after that record, and the release is printed. KeyboardInterrupt and other exceptions write `interrupted`. A crash leaves `running`. | |
| Recovery | `verify.py --admission-recover <attempt>` (manual, under the lock) refuses while any recorded stage job still exists with members. It never acts on a process id or image name. It then asks `RECOVER <challenge>` at the console, folds stray `.next` files aside and records `recovered` with its disposition. `--admission-status` is read-only. | No automatic crash recovery and no delegated grants, as approved. |
| Evidence | Sealed results carry `act-admission/1`. `--status --require-current` (`admission.eligibility`) requires it for a full or qualification PASS, agreeing with the run and its `closed` record. A PASS sealed before this contract stays authentic and is reported ineligible as current. | |
| Synthetic authorities | Gate fixtures declare a synthetic authority: the production name plus `-synthetic-<namespace>`, a control directory inside the session's disposable roots and never at, above or below the production one, and an interaction from a closed vocabulary (`accept`, `decline`, `no-console`, `late`). Their records say `synthetic`, never `owner`. Inside routine verification the production authority is refused outright. | |

### Controls and evidence

- **RED.** Outside routine, a gate root ran directly and an imported operation returned (`red_roots.txt`). Gate RED `2026-11-30_152857_focused_7677`: the starting gate's bytes in a synthetic tree ran a qualification scenario and a full run with exit 0 and no admission. `86a9` was a harness-error FAIL and is kept.
- **GREEN.** `153142_4749` PASS (15). The broad run `153935_dbcd` FAILED and is kept: 11 failed, 1,451 passed, 1 policy skip, 707.93 s. Seven full-mode tests had planted uncommitted changes, which an attempt correctly refuses, so they now commit first, and a new dirty-tree refusal test pins this. The in-process real-checkout evidence test reached the production authority, so it now stands admission in like its other stand-ins, and production admission is refused inside routine outright. The other two failures were the defects in `866e665`. The rerun `155311_e0d5` PASS (79). `b0c8` and `2a97` FAIL are kept. New tests: `test_heavyweight_admission.py` (48, native inert controls with synthetic authorities and owned processes) and 15 `test_9b2_*` gate-contract nodes. Inventory: 0 problems, 282 features (`ACT.GATE.ADMISSION` added).
- **Mutation controls.** 10 one-change mutants (unresolved ignored, busy taken, job membership skipped, marker-cleared root runs, no revalidation, cleanup always verified, terminal run unchecked, no reparse check, imported operation free, scenario not admitted), all killed. Every no-change control passed, including gate control `0a88`; the scenario mutant ran through gate `d534`. Every restore was hash-checked.
- **Native production identity (inert, outside pytest, no record written).** From `C:\ACT-Dev` (Git Bash) and a second clone of `8ce6418` (PowerShell), both copies resolved the same production authority and opened the same object: `\BaseNamedObjects\ACT-Dev-Heavyweight-Admission-1` with the protected descriptor. While one copy held it the other was refused `busy`, and it acquired after release. With an owned holder killed while an owned keeper handle kept the object alive, the next acquire reported `abandoned: true`. A final acquire found it free. `--admission-status` from both copies reported the same uninitialized control directory. Nothing was consumed and the directory was not created.
- **Scope rules.** The gate-contract module ran by named nodes only, and the two withheld heavyweight nodes were not run. No new skip; the Darwin skip policy is unchanged. Historical records are unchanged.
- **Formal gates.** The focused and quick gates run on this record's commit and are read back with `--status --require-current`. Their run ids are in the completion report and are not written back.

**Evidence (never committed).** `files/run-temp/9b2/`: `design.md`, `red_roots.*`, `green-*.txt`, `final-args.txt`, `mutations/`, `native-prod.json`, `tools/`.

**Protection and processes.** Only `files/run-temp/9b2/`, pytest's temporary roots, the gate's own scratch and synthetic kernel objects were written. The only production object touched was the admission mutex, opened and released inertly. Native tests started and ended only inert Python processes they owned, and no process was targeted by a historical process id. No real setup, install, `uv sync`, synthesis, model or reference reading or hashing, network, elevation, firewall, WFP, AppContainer or broad ACL change, full or qualification run, release, merge or tag. Capabilities: PowerShell and Git Bash, Git, the checkout's Python and pytest, the gate and its inventory checker, and a web-fetch agent reading Microsoft Learn (CreateMutexW, kernel object namespaces, WaitForSingleObject, synchronization access rights, IsProcessInJob, CreateJobObjectW). No connector or capability was installed, enabled or authenticated.

**Review targets.** `helpers/admission.py` (`Lock.acquire` and `_verify`, `ControlStore.verify`, `consume`, `blocking`, `console_confirm`, `admit`, `Attempt.bind_stage`, `close`, `interrupt`, `stage_problems`, `recover`, `evidence_problems`, `eligibility`); `helpers/routine_context.py` (`refuse_under_routine`, `check_operation`, `ADMITTED_ROOTS`); `helpers/winproc.py` (`_Job(name)`, `job_closed`); `verify.py` (`admit_attempt`, `admitted_stages`, `declared_nodes`, `supervise`, `check_scenario`, `finalize`, `_interrupt_attempt`, `_admission_command`); `files/tests/routine_effects.admitted`; `verification.json` `"children"`.

### After Phase 9B-2

Before the first real attempt the owner runs `verify.py --admission-init` at the console. Still required before any native offline arm: 9B-1F-B2 and the boundary lifecycle, and the separately authorized AppContainer feasibility attempt. macOS needs A5-M's native proof and the owner's approval. A real full or qualification run needs the owner's explicit authorization for that run. Phase 9B-2 stops here.

## Phase 9B-2 independent disposition

**Planning review required.** The corrected Windows admission mechanism passed independent source review and inert verification for the guarantees below. Finding 9A-07 and Phase 9B-2 stay open because the two withheld full-run contracts require real scenario verdicts from synthetic fixtures. The adjacent refused-runner controls show that the routine boundary stops those runners before they can produce a verdict. Both nodes and their classifications are preserved. Automatic approval review rejected rewriting the withheld assertions under this assignment. The smallest remaining change is an owner-approved update to those contracts that exercises verdict routing with reviewed stand-ins and retains explicit refusal checks for copied real runners. A5-M, production initialization and native qualification are separate obligations.

**Entry.** HOME-PC, branch 0.8.2 in the D-1 checkout. Fetch confirmed HEAD and origin/0.8.2 at 81192707e7872d03ebcc328189f2d76683974ab3, Git tree 1257b0ee56d8c297f5149d69fb44ba5fc208db24. The three commits after 5692880 were 866e665 (entrypoint classification and copied documentation links), 8ce6418 (verification code, policy, coverage and tests), and 8119270 (plans, permanent records and gate documentation). The maintainer alone authored and committed all three. The commit messages and tracked diff showed no co-author trailers, D-5 files, protected content or unexpected permission changes. The bounded source, coverage and test corrections are in eed8a8a.

| Contract | Independent disposition |
|---|---|
| Owner interaction and identity | Reproduced expiry crossed during revalidation and a synthetic confirmation accepted as owner. Consumption now checks the exact revalidated digest and chronology at exclusive record creation. The console displays full digests, programs, scopes, network policy and budgets. The idle deadline uses monotonic polling. Confirmation kind, interaction and timestamps agree with the authority. Initialization requires an interactive input and output console. A console establishes an interactive endpoint under the cooperating-agent model. |
| Single-use consumption | Exclusive creation persists the consumed attempt before effects. Collision, decline, drift and expiry have inert negative controls. Each new attempt needs its own confirmation. |
| Machine-wide serialization and authority | Native inert contention from two Git checkouts refused a busy production mutex and reacquired after checked release. Both processes were in Windows session 3. The object resolved to the global kernel name. The control store requires the expected authority and descriptors and refuses linked, malformed or unresolved records. Native synthetic tests exercised abandonment and junctions. Retained production evidence also shows abandonment with an owned keeper handle. |
| Owned stage and child | Admission binds and checks the launched program, selections, effects, network argument and checkout. Windows assigns the suspended child to its Job Object and durably records ownership before resume. Children check live membership and scope. Two qualification child callables now refuse direct imported calls before parsing arguments. The inert full control exercised collection without admission and a declared node with its own effect. |
| Budgets | The envelope reserves drain and termination time and carries an absolute monotonic execution cap into supervision. The gate checks remaining time before resume. Held permission expires with the attempt. Native inert supervisor controls exercised deadline and stall. Necessary cleanup can continue after the execution deadline. |
| Cleanup and terminal evidence | Reproduced missing started-stage closure counting as verified and a failed native close discarding its handle. Started Windows stages require checked closure and ownership accounting. A failed terminal write retains sealed bytes, the incomplete marker, durable blocker and scratch. Terminal publication and checked mutex release precede removal of the incomplete marker. |
| Interruption, abandonment and recovery | Reproduced a success response that left a permanent stale-file blocker. Recovery now checks committed and protected pending facts and archives the verified pending record under a recognized name. The confirmation binds the attempt, observations and disposition. A crash during suspended creation remains blocking if assignment or safe refusal is unproved. Recovery uses the exact owned Job Object and never signals a recorded PID. |
| Initial and retained evidence | act-admission/2 compares the sealed selection, run identity and stage execution with the terminal attempt record, including status, cleanup and release. Both public currentness paths enforce the new requirements. Earlier records remain readable history. The accepted fresh-windows/4, optional-engines/4 and optional-engines-assets/1 contracts stand. |
| Routine compatibility | Focused and quick evidence paths take no admission. The two named withheld nodes and the Darwin skip policy are unchanged. Full-run test contract compatibility is open as described above. |

Microsoft documents separate global and per-session namespaces for Job Objects. A different session's lookup can report a session-local name missing while the original job lives. The corrected source uses globally named stage objects and rejects an unproved namespace, incompatible attempt format, unresolved creation, active job or failed observation. The namespace-aware control and native inert same-session tests cover the corrected behavior. Actual cross-session operation was NOT RUN under the existing-session restriction. [Microsoft kernel object namespaces](https://learn.microsoft.com/en-us/windows/win32/termserv/kernel-object-namespaces) [OpenJobObjectW](https://learn.microsoft.com/en-us/windows/win32/api/jobapi2/nf-jobapi2-openjobobjectw) [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)

**Evidence.** At entry the public reader returned exact PASS for 2026-11-30_160427_focused_bff5 (1,522 passed, one policy skip, 718.04 s pytest, 769.453 s gate, zero withheld) and 2026-11-30_161725_quick_2dfa (10.25 s gate). The retained design, REDs, native proof, final arguments, GREEN output and failed controls were inspected. Ten retained mutants failed, nine no-change selections passed, and each recorded restore hash matched the starting Git blob with its applicable line endings. Independent raw controls under files/run-temp/9b2-independent include red-native.json, native-contention.json and retained-mutation-audit.json. Formal development controls passed in 2026-11-30_170433_focused_9040 (82), 2026-11-30_170852_focused_a71f (99) and 2026-11-30_171316_focused_22f6 (82), and 2026-11-30_171950_focused_67cd (19). Post-record focused and quick IDs and exact readback are reported separately.

**Protection and next step.** The independently created second checkout was removed after its owned inert processes exited. The implementation evidence, historical failures and owner resources were preserved. Routine fingerprints read tracked bundled assets under standing authorization. The production control directory was never created. PowerShell, Git, the checkout interpreter and pytest, the ACT gate and inventory, installed Git, testing, debugging, code review and documentation guidance, and Microsoft Learn supported the review. No connector handled repository or evidence content. No capability was installed, enabled or authenticated. Planning must resolve the two preserved full-run tests. Both Windows scenarios remain BLOCKED on their separate offline boundaries. macOS admission remains BLOCKED pending A5-M. Native qualification is NOT RUN.

## Phase 9B-2 test-contract closure

**Closed at Windows source and inert-verification scope.** The owner approved replacing the two formerly withheld test contracts, including their classifications. The previously accepted Windows admission guarantees stand. Finding 9A-07 is independently accepted at this scope. The entry candidate was 77c67237571f61e4f1825f3f7f5f9367a0205829, tree 2e82323948275105c6a289037b777debe4574b39 on HOME-PC, branch 0.8.2 matching origin. At entry, public readback returned exact PASS for Revision 36 focused 2026-11-30_172225_focused_f1f7 and quick 2026-11-30_172636_quick_8c03. The bounded correction is in 12618ea.

The five original Phase 8 cases are now parameters of `test_phase_8_gate_routes_an_inert_runners_blocked_verdict`. Their parameter IDs stand. The M4B case is `test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict`. Both are routine. The authoritative focused plan selected them with an empty effects list and zero withheld selectors or gaps. The recipe records the runner path and argv it receives. Edge received `--network online-edge` in the named-grant case and no network argument in the other. Fresh Windows received `--network online-setup` in the named-grant case and no network argument in the other. Optional engines and M4B scaling received no network argument. The test data supplied representative BLOCKED reasons. All six runs retained the expected verdict and run evidence, exited 2, left qualification pending and verified owned-job cleanup under synthetic authority.

The fixture-only counts contract isolates generic verdict routing. The separate tests against the shipping optional-engines policy verify that missing, incomplete, unproved or drifted expectation evidence prevents supervision. Existing production prerequisite coverage remains, including the fresh Windows online-arm grant checks and optional engines' refusal before child launch or protected content when a prerequisite fails. The shipping policy, phase 9B-1 semantic identities, act-admission/2 and the Darwin skip policy stand. Native prerequisite results are owed under separately authorized qualification.

The gate checks the fixture's declared recipe, exact target and reviewed source bytes before launch. The allowlist names only the four scenario paths. The separate real-runner refusal control covers M4B scaling, Edge, fresh Windows and optional engines. It proves gate refusal before synthetic admission and a safe direct-entry refusal by each real runner before a verdict or output directory exists. The direct control reaches the optional-engines guard independently of its expectation requirement. Altered recipe bytes, real-runner substitution and an unlisted target were rejected. Fixture-only faults showed that omitted or substituted network arguments block before launch and that the retained reader rejects a gate verdict that contradicts the recipe. The working source was untouched by these fault injections.

The first focused run 2026-11-30_181548_focused_c454 is retained FAIL. Its six recipe invocations recorded the expected network arguments. A Windows venv launcher and its interpreter have distinct PIDs, so the corrected test proves native Job Object membership directly. The synthetic full cleanup control now verifies removal of the sealed scratch path after terminal publication. Focused run 2026-11-30_181759_focused_ba70 passed 44 tests with zero skips and a reviewed inventory. Raw inputs and logs remain under files/run-temp/9b2-closure and the gate outputs directory. Final formal focused and quick IDs and exact readback are reported outside this commit.

PowerShell, Git, the checkout interpreter and pytest, the ACT gate and inventory, and installed Git, testing and review guidance supported this assignment. Processes were owned and inert or exercised only the reviewed refusal-before-effects entrypoints. No genuine owner confirmation or production admission record was created. Native qualification and real full verification remain NOT RUN. Both named Windows scenarios and macOS heavyweight admission remain BLOCKED. The next step is planning review of the separately scoped inert AppContainer feasibility assignment.

## Phase 9 macOS routine remediation disposition (Claude Code, 2026-11-30; for Codex's independent review)

Added after the records above, which stand as written. **9A-03 is not marked resolved.** The corrected cases are agent-verified and await Codex's independent review. The remaining debt below is explicit. Both named Windows scenarios and macOS heavyweight admission remain **BLOCKED**, and native qualification and real full verification remain **NOT RUN**.

**Identity.** HOME-MacOS: macOS 27.0.1 (26A434), Apple Silicon (arm64), the primary macOS checkout on branch `0.8.2`. It was fast-forwarded from `b4944c8` to the expected `c780fe4bf0d2c769ea58088f797419ff5a9484a9` (tree `ad0c073fd1824c3eae2d77e63c2de216dd83f405`). The owner's nine working-tree deletions and four untracked paths were left in place, unstaged. Corrections are in `5932fd0`. This record is a separate commit.

**Owner decisions in this assignment** ([Decisions](../../md-instructions/Decisions.md#2026-11-30--v082-phase-9-macos-remediation-appcontainer-deferral-portable-zig-the-offline-verification-clone-and-the-dialog-containment-skip-rule)):

- Portable Zig is approved for the later Windows AppContainer feasibility attempt, and that attempt is deferred because no isolated network peer is available. It is not done.
- One offline disposable verification clone was approved for this assignment.
- The exact nine-node darwin rule `windows-dialog-containment` was approved.

**Environment.** The primary checkout's v0.8.1-era `.venv` (legacy interpreter, pytest 9.1.1) has no pinned uv, so the quick gate failed `deps` there (`2026-11-30_212937_quick_fd97`, FAIL, kept). Its legacy `files/runtime-data/python` also masks the uv-era fixture debt. All reproduction and gate runs used an offline LF clone built as Phase 8's was:

- verified local stores only: the uv 0.13.10 and PBS CPython 3.12.15 archives and the spaCy wheel, each equal to its source pin, plus the uv cache and the Riedl FFmpeg pair, all as APFS clones;
- stage 0 and `--profile dev` under a `sandbox-exec` profile that denies outbound network, with nothing downloaded;
- the managed CPython 3.12.15 dev environment with pytest 9.1.1.

The FFmpeg pair matches `ffmpeg_portable.py`'s pins (size, recorded SHA-256 and the `Developer ID Application: Martin Riedl (KU3N25YGLU)` signature), and `codesign --verify --strict` passes. No binary was rehashed and no model content was read.

### Historical evidence recovered

Every cited Mac record was found locally and read, not inferred from counts:

| Record | Non-pass then | Now (`c780fe4`, clone) |
|---|---|---|
| `df8a` (Phase 8 final) | 10 skips, then unrecognized: exactly the ten fresh-windows nodes | the same 10 skip under the exact rule, and everything else in the module runs |
| `59a8` / `61dd` | `test_local_engine_worker.py::test_library_output_never_reaches_the_protocol` FAIL / PASS | passes natively, 11 of 11 (below) |
| `1686` (Phase 8) | 5 failed and 81 errors in 47 `test_optional_tts_setup.py` functions | the same 81 setup errors and 4 failures (the three `python312` cases and the alias case, legacy own-base fixture), plus the Windows lock import; corrected except the lock import |
| `0a52` | 7 errors, the three named `test_normal_exit_group_retirement.py` functions (4, 2, 1 parameters) | the same 7, corrected |
| `1d0e` (Phase 6) | 18 failures, 3 `test_long_paths.py` functions | identical, deferred |
| Phase 6 direct classification | 47 failures, 35 `test_omnivoice_layout.py` / `test_venv_recovery.py` functions | 47 cases in 35 functions, identical; 11 older nested-layout functions are retired from source |
| `357e` (5C/5D) | 32 `test_optional_setup_acquisition.py` | 34 cases in 31 functions (3 functions retired, 5 order-dependent: below) |
| P1B census `abd938bd` (`macos-p1b/perfile-p1b-final/test_m4b_continuous.xml`) | **17 setup errors**: this Mac's FFmpeg build is not qualified for the continuous route | identical 17 (below) |
| `4083` | 5 `local-engine-windows-only` skips | unchanged, within policy |

The phrase "60+ failures and 17 media errors" first appears in `eef84a2` (written on Windows). No Mac record uses it. The 17 are the P1B `test_m4b_continuous.py` setup errors above.

The full-suite 5C and 5D JUnit records (about 720 failures) are dominated by modules retired since (the v3 stack, nested layouts, `test_m3_reference_b.py`). Three historically failing functions now pass: `test_local_engine_worker.py::test_the_parent_flow_is_identical_on_both_routes`, `test_macos_p1b_gate.py::test_the_five_tools_shutdown_and_behaviour_controls_are_automated_now` and `test_optional_tts_setup.py::test_planning_the_real_installation_is_read_only_offline_and_never_claims_unproved_health`.

### Current reproduction and corrections (`5932fd0`)

A direct baseline of the ten named modules at `c780fe4`: 615 passed, 101 failed, 88 errors, 35 skipped. Classified by exact ID:

| Class | Cases | Correction |
|---|---:|---|
| `test_dialog_containment.py` collection error: `adapters/windows/containment.py` imports `winreg` (and binds kernel32/advapi32) before the module mark can act | module | The adapter is imported on Windows only, and each Windows-native test is marked `windows_only`. The registry-write static scan and `history_added` run on every platform, the latter from the adapter's own source compiled alone off Windows. Every Windows assertion is unchanged. On macOS: 2 passed, 9 exact-rule skips. |
| Fixture architecture: `own_base_python` cloned the suite's base into the legacy `files/runtime-data/python`, but `proto.app_python` (production `app_env_base`) resolves a fresh copy to the uv-managed interpreter, so the fixture's own check failed | 110 | The fixture places the base at `shared.app_python.managed` (`BASE_HOME`). The literal-path cases (link escapes, redirected folders, `pyvenv.cfg` alias executables, relative `home`/`executable`, permissions, runtime-data listings) name the same base, so none passes trivially. The first-run drivers start `proto.app_python(copy)`. Cleared: `test_optional_tts_setup.py` 81 errors and 4 failures (the 2 listings and 8 literal cases among them, which surfaced once setup passed); `test_normal_exit_group_retirement.py` 7; `test_first_run_setup_ownership.py` 17 of its 18 errors (5 needed the driver change). The 18th, the desktop test, now reaches its withheld routine refusal. |
| Portable drift on every platform: `test_optional_tts_setup.py::test_the_pre_venv_planning_path_is_standard_library_only_and_process_free` (9B-1U `shared.record_access`: `contextlib`, `contextvars`, `pathlib`, `typing` only) | 1 | Added to the allowlist with its reason. |
| Portable drift on every platform: `test_macos_p1b_gate.py::test_every_feature_has_exactly_one_macos_standing_derived_from_the_census` (9B-2 `ACT.GATE.ADMISSION` had no macOS standing) | 1 | Recorded `pending` (P7) under the block's documented post-census rule, with macOS admission BLOCKED until A5-M. |

No production source changed and no coverage restamp was needed.

**Controls.**

- RED: the baseline above. The two new `test_macos_p1b_gate.py` regressions both failed on the starting policy and module.
- GREEN: the four fixture consumers gave 347 passed, with only the deferred family and the withheld desktop test left. `test_first_run_setup_ownership.py` passed 22 of 23 (the desktop test is refused by the routine guard). The p1b gate, dialog-containment and launch-crash modules gave 55 passed and 19 policy skips.
- Mutations (clone only, each restore hash-checked):
  - M2: `Retired.problem()` answering `None` for an unproved group failed exactly the two `test_an_optional_setup_whose_pip_cannot_be_proved_ended_fails_once_and_says_why` parameters, while the five normal-exit and helper cases passed. Expected retirement, unconfirmed retirement and descendant cleanup stay distinguishable.
  - M3: an only-new-keys `history_added` failed the portable test on macOS.
  - M1: muting `Owner.run_python`'s unconfirmed note survived, because those tests do not exercise that path. It is recorded, not counted.
- The quick gate on the working changes, `2026-11-30_220619_quick_cf9d`, passed (development evidence).

**Darwin skips.** The `fresh-windows-qualification-contract` rule is unchanged (ten nodes, ceiling ten). On darwin the module skips exactly those ten with the approved reason, and its other nodes execute. The new `windows-dialog-containment` rule covers exactly nine IDs with reason `Windows integrity levels` and max 9. It is darwin only, and it is the only darwin rule whose pattern matches that reason. The p1b regression pins all of this and rejects the two portable IDs, another module, an extra parameter, altered or near reasons and a tenth skip. A second test pins that the module marks exactly those nine and has no module-wide mark. No other skip allowance changed. The four `local-engine-windows-only` skips and the one Chatterbox skip are unchanged.

### 9A-05 native routine evidence

`test_local_engine_worker.py` ran on HOME-MacOS with the existing POSIX worker stand-in: 49 passed, 4 policy skips. `test_library_output_never_reaches_the_protocol` passed 10 more times in separate runs.

The test holds the real stderr reader's append on the noise with events (5 s bounds, no sleeps or retries). It asserts that exact float32 PCM arrived while the noise was still unappended, then releases the reader in `finally`, waits for the actual append and checks that the protocol parser never saw the noise. No stub process or temporary folder remained. The accepted worker architecture is unchanged.

### Remaining debt (exact manifest, not run further in this assignment)

Each case below is a host-independent test that simulates Windows: a sandbox answering `win32`, then reaching `winreg`, `msvcrt`, `_winapi` or `_overlapped`, or Windows path arithmetic. They need case-by-case review: make the simulation complete with explicit platform-shaped inputs, or narrow the case to a native Windows control under its own reviewed scope. No skip was added for them.

100 cases in 70 functions:

- `test_long_paths.py`: 18 cases in 3 functions.
- `test_omnivoice_layout.py`: 39 cases in 28 functions.
- `test_venv_recovery.py`: 8 cases in 7 functions.
- `test_optional_setup_acquisition.py`: 34 cases in 31 functions.
- `test_optional_tts_setup.py`: 1 case, `test_stage2_survivor_is_not_equivalent_when_the_lock_disappears` (`msvcrt`).

Five acquisition functions pass only after other modules have run (order dependence): `test_a_kokoro_pipeline_is_built_from_the_verified_local_files_only`, `test_a_missing_english_model_is_refused_before_misaki_could_pip_install_it`, `test_a_missing_or_wrong_kokoro_file_is_refused_not_downloaded`, `test_a_refusal_is_not_mistaken_for_a_broken_engine` and `test_chatterbox_loads_from_the_verified_pinned_folder_never_from_pretrained`.

Estimated cost: one focused session per family. A direct baseline of the five modules takes about 2 minutes on HOME-MacOS, plus Windows controls on HOME-PC.

- `test_long_paths.py`: `test_a_probe_path_is_exactly_as_long_as_asked`, `test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries`, `test_the_omnivoice_refusal_names_the_manual_way_only_where_it_would_help`
- `test_omnivoice_layout.py`: `test_a_broken_engine_is_never_preferred_over_or_hidden_behind_a_healthy_sibling`, `test_a_failed_migration_keeps_the_sibling_and_never_claims_readiness`, `test_a_fresh_install_builds_the_engine_with_uv_at_its_final_place_beside_the_app_s_environment`, `test_a_healthy_sibling_is_built_again_in_its_new_place_and_then_retired_whole`, `test_a_native_library_the_real_worker_cannot_load_makes_the_ready_engine_broken_and_offers_the_repair`, `test_a_nested_engine_that_cannot_be_moved_aside_stays_whole_and_unused_and_is_said`, `test_a_new_engine_left_half_built_beside_a_working_nested_one_never_stops_the_voices`, `test_a_qwen3_only_repair_changes_nothing_of_omnivoice`, `test_a_ready_engine_that_fails_at_use_is_recorded_broken_and_its_repair_builds_a_fresh_one`, `test_a_ready_engine_whose_recheck_fails_is_recorded_broken_so_a_repair_is_offered`, `test_a_set_aside_folder_that_is_a_link_keeps_the_sibling_and_never_fails_the_finished_install`, `test_a_sibling_that_cannot_be_moved_stays_whole_and_unused_and_the_new_engine_still_stands`, `test_a_wrong_package_version_is_broken_and_a_failed_import_proof_is_recorded_as_rejected`, `test_an_earlier_nested_engine_keeps_working_until_a_new_one_is_proved_and_is_then_retired_whole`, `test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says`, `test_an_install_lock_that_cannot_open_a_later_lock_gives_back_the_ones_it_took`, `test_an_interrupted_migration_leaves_the_sibling_untouched_and_the_retry_finishes_it`, `test_an_omnivoice_install_and_a_parent_repair_exclude_each_other_in_both_orders`, `test_an_omnivoice_only_repair_changes_nothing_of_qwen3_or_of_the_app_s_own_packages`, `test_both_present_an_unproved_engine_is_adopted_by_proof_and_only_then_is_the_sibling_retired`, `test_deleting_the_app_s_environment_leaves_the_engine_ready_and_a_deleted_engine_s_receipt_authorises_nothing`, `test_the_engine_does_not_depend_on_the_app_s_own_environment`, `test_the_model_without_the_environment_and_the_environment_without_the_model_are_each_said_and_fixed_alone`, `test_the_retired_copy_is_never_judged_an_environment_where_it_is_kept`, `test_the_sibling_is_never_retired_before_the_new_engine_is_proved`, `test_the_sibling_s_states_are_told_apart_and_none_of_them_is_ever_ready`, `test_the_worker_s_search_path_keeps_its_own_folder_and_drops_the_parent_s_and_qwen3_s`, `test_without_its_lock_uv_or_managed_python_nothing_is_downloaded_or_built`
- `test_venv_recovery.py`: `test_a_carry_refusal_that_is_not_transient_is_not_retried`, `test_a_momentary_carry_refusal_is_retried_and_the_engine_still_comes_home`, `test_a_momentary_refusal_is_retried_and_the_replacement_goes_ahead`, `test_a_refused_aside_is_a_truthful_repair_failure`, `test_a_refused_aside_leaves_the_parent_and_its_engine_exactly_where_they_were`, `test_a_refused_aside_stops_the_replacement_before_anything_is_built`, `test_a_refused_carry_keeps_the_old_folder_and_the_next_run_brings_the_engine_home`
- `test_optional_setup_acquisition.py`: `test_a_busy_component_is_refused_and_nothing_is_fetched`, `test_a_changed_file_behind_a_valid_record_is_hashed_again_and_found_damaged`, `test_a_concurrent_installer_is_refused_by_the_install_lock`, `test_a_consent_given_to_the_first_run_estimate_acquires_only_what_is_still_missing`, `test_a_cut_connection_is_resumed_and_the_whole_file_rehashed`, `test_a_disk_full_error_mid_download_fails_that_component_and_keeps_the_others_working`, `test_a_failed_optional_install_leaves_healthy_voices_and_their_files_exactly_as_they_were`, `test_a_kept_verified_wheel_is_reinstalled_without_downloading_it_again`, `test_a_kept_wheel_that_is_not_exactly_the_approved_file_is_never_used`, `test_a_kokoro_pipeline_is_built_from_the_verified_local_files_only`, `test_a_lock_is_read_without_ever_being_created`, `test_a_missing_english_model_is_refused_before_misaki_could_pip_install_it`, `test_a_missing_or_wrong_kokoro_file_is_refused_not_downloaded`, `test_a_proved_broken_local_engine_gets_no_download`, `test_a_refusal_is_not_mistaken_for_a_broken_engine`, `test_a_wheel_pip_rejects_is_a_failure_and_nothing_is_claimed`, `test_all_four_together_install_once_each_and_both_qwen3_models_in_one_installer_call`, `test_both_qwen3_models_through_the_real_installer_fetch_the_shared_files_once`, `test_cancel_during_a_transfer_keeps_the_partial_file_for_a_later_consented_resume`, `test_cancel_during_pip_ends_cancelled_and_installs_nothing`, `test_cancel_during_the_health_proof_is_one_cancelled_outcome`, `test_chatterbox_alone_fetches_exactly_the_files_turbo_loads`, `test_chatterbox_loads_from_the_verified_pinned_folder_never_from_pretrained`, `test_forged_stale_or_replayed_consent_acquires_nothing`, `test_kokoro_alone_is_fetched_at_its_pinned_commit_verified_recorded_and_proved`, `test_mixed_damaged_and_missing_files_fetch_only_those_under_repair_consent`, `test_pip_reporting_another_version_afterwards_is_not_a_success`, `test_progress_travels_through_the_worker_events`, `test_the_acquirer_checks_containment_at_each_write_not_once`, `test_the_spacy_install_holds_the_kokoro_runtime_lock_and_is_refused_while_a_worker_runs`, `test_the_spacy_step_runs_pip_only_from_this_copys_venv_link`
- `test_optional_tts_setup.py`: `test_stage2_survivor_is_not_equivalent_when_the_lock_disappears`

**M4B continuous route (the historical 17).** `test_m4b_continuous.py` is routine, and its plan is COMPLETE with no effects. It ran: 69 passed and 17 setup errors, the same IDs as the P1B census. `require_qualified_build` fails loudly, by design, because the pinned Riedl 9.0.1 build (`e6aa4f98402b/0d8e15ffcfb2`) is not in `m4b_continuous.QUALIFIED_BUILDS`. That covers 16 IDs mapped to `ACT.CONVERTER.*` features plus `test_two_copies_of_one_book_get_numbered_folders_on_the_continuous_route`.

Production keeps every book on the seeking route for an unqualified build, and that control passes. So this is neither a fixture failure nor a production defect. It is a native qualification obligation: qualifying the build through `verification-gate/scaling` is heavyweight work, excluded here and blocked on macOS by A5-M.

**Blocked desktop test.** `test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper` declares `native-desktop`. The gate withholds it, and its routine run is refused. It needs its own desktop authorization.

### Required Windows follow-up on HOME-PC (not run here; do not infer Windows behavior from these macOS runs)

Run one focused gate in `C:\ACT-Dev` on this record's commit with these selections:

- `files/tests/test_dialog_containment.py`: all 11 execute on Windows with no skip. The nine marked tests run natively and the two portable ones use the imported adapter.
- `files/tests/test_macos_p1b_gate.py`: includes the two new regressions and the census standing.
- `files/tests/test_optional_tts_setup.py`: the fixture is POSIX-only by marks, so check that the Windows outcomes and skips equal the accepted baseline, including the `record_access` allowlist case.
- `files/tests/test_first_run_setup_ownership.py` and `files/tests/test_normal_exit_group_retirement.py`: POSIX-only, so expect skips under the existing Windows rules.
- `files/tests/test_launch_crash_detection.py`: the ten fresh-windows contracts execute.

Expect no new Windows skip. Any difference from the accepted Windows baseline is a finding.

### Proposed later assignments (read-only planning output; nothing here was executed)

**9A-04, a native No-only consent investigation.** The suspected path is `scripts/shared/bootstrap.py:705-708`, the main-thread branch of `_ask_download_consent`. It creates `tkinter.Tk()`, withdraws it and passes that never-placed root as `parent=` to `messagebox.askyesno`. That is the arrangement `2c46e45` corrected for the startup alert (`launcher._show_startup_error`: no parent on darwin). The main-thread entrypoints that reach it are `bootstrap.py --profile <p>` (`_set_profile`'s in-place sync) and `--repair-venv --headless`, when the offline base sync reports missing packages (`_sync_base`, line 805). `run_setup` grants consent itself (`allow_downloads(True)`). The windowed repair asks through `_CONSENT_ASKER` with its visible root (line 4337), which is the comparison case.

Proposed experiment, with scenario-specific desktop authorization:

1. Make a disposable offline clone as above, but withhold one base package from its copied uv cache so the offline sync reports it missing.
2. Under `sandbox-exec` denying outbound network, in the owner's logged-in Aqua session, run `bootstrap.py --profile user`.
3. Capture the screen work area and the dialog's bounds (CGWindowList), its text and buttons, and a screenshot.
4. Answer **No** through Accessibility, never a click aimed by guess.
5. Record exit status and the log lines `Download declined; nothing was downloaded.` and `The packages were not installed…`, and a before/after snapshot showing no write to `.venv`, the uv cache or `files/runtime-data`.
6. Repeat on the windowed-repair route for comparison.

If the dialog is clipped, correct only that branch, as in `2c46e45`: no parent on darwin, Windows unchanged. Add a call-contract test (darwin omits the parent, Windows keeps it), rerun the native No experiment and run a standalone Windows call-contract control.

**A5-M, the macOS machine-common admission lock.** Recommendation: a developer-only control directory `/Users/Shared/ACT-Dev/heavyweight-admission`, created once by an owner-run `verify.py --admission-init` at an interactive console, without elevation.

- **Directory checks.** It is owned by the developer account, mode `0700`, and holds only `authority.json` and `attempts/`, as in A5-W. `/Users/Shared` is machine-common (root, `drwxrwxrwt`), the same for every checkout and every process of the account, and survives reboot. Its sticky bit stops other accounts renaming or removing the directory. Every use must verify by `lstat` that no path component is a link, then open with `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC` and `fstat` the descriptor: same device and inode, owner equal to `getuid()`, no group or other access. It must also verify that `/Users` and `/Users/Shared` are root-owned and `/Users/Shared` is sticky. A pre-created (squatted) name, another owner or a link refuses with no fallback.
- **Lock primitive.** `flock(LOCK_EX|LOCK_NB)` on that directory's descriptor, the same primitive the synthetic POSIX stand-in already uses. It is machine-wide for every process that opens the same inode, refuses `busy` without waiting, and releases when the holder's last descriptor closes, including after a crash. Records go through `dir_fd`-relative `O_CREAT|O_EXCL|O_NOFOLLOW` writes with `fsync`.
- **Abandonment.** As on Windows, the durable attempt record (not the lock) blocks the next attempt after a crash, until manual recovery.
- **Descendants.** POSIX has no Job Object. A stage would be bound by its process group and the group leader's start time (PID reuse), the existing `child_ownership` token in each child's environment, and the gate supervisor's group stop (Darwin's `killpg` EPERM handling, Phase 4 D1). A child that calls `setsid` can leave the group. That is a documented limitation, and the stage end must report unresolved cleanup when any token-bearing descendant survives.
- **Compatibility.** `act-admission/2` binds Windows lock facts (kernel name and descriptor). macOS needs a reviewed POSIX fact set (path, device and inode, owner and mode, `flock`) and the eligibility reader to accept it. That is a contract revision for planning, not a quiet extension.
- **Alternative.** `/Library/Application Support/ACT-Dev/heavyweight-admission` puts the parent under `root:admin 0755`, so only an administrator can create or replace the name. It needs one elevated creation, and that is a persistent system effect.
- **Rejected.** Per-user `$TMPDIR` and checkout-local paths are not machine-wide. `/tmp` is cleaned, so not durable. Named POSIX semaphores are not released on crash. The desktop lease file (`outputs/.macos-acceptance-lease`) is per checkout.
- **Prerequisites.** The owner approves the exact location (and whether elevation is acceptable). A native inert proof on HOME-MacOS shows contention from two separate checkouts, crash abandonment with a durable blocker, a symlinked or squatted directory refused, and reachability from each intended agent context: a sandboxed agent that cannot open the path must fail closed. The `act-admission` revision for POSIX lock facts is also needed.
- **Persistent effect.** One directory and its records under `/Users/Shared`.

### Verification and protection

The formal focused and quick gates run in the clone on this record's commit, and are read back with `--status --require-current`. Their IDs are reported outside this commit.

The selection is resolved and inspected first. It has 165 selectors: the 141 `test_optional_tts_setup.py` functions other than `test_stage2_survivor…`, `test_first_run_setup_ownership.py` less the declared desktop test, and `test_normal_exit_group_retirement.py`, `test_dialog_containment.py`, `test_macos_p1b_gate.py`, `test_launch_crash_detection.py` and `test_local_engine_worker.py` whole. The plan is COMPLETE, with no effects, nothing withheld, no obligations and no gaps.

About 20 minutes of direct routine runs preceded the gates. The gate runs are copied to the ignored `files/dev-work/p9m/ev/gate/` before the clone is removed, after checking that no link leaves it. The raw census, JUnit, logs and mutation records stay local in `files/dev-work/p9m/`.

A metadata-only snapshot of the protected roots was taken before and after: `.venv`, `files/runtime-data`, the earlier evidence folders, `files/bin`, `files/temp`, `files/output`, `files/release-history`, `dist` and `files/run-temp`. No content was read.

Not done: installation, download, model access, engine loading, synthesis, M4B scaling, desktop or consent dialogs, AppContainer or Zig, admission creation, elevation, network or security changes. Capabilities used: the shell, file and question tools, Git, the clone's Python, pytest and gate. No skill, subagent, MCP server or local model was used, the `files/dev/qwen_worker.py` named in `.claude/CLAUDE.md` does not exist, and nothing was installed, enabled or authenticated.

## Phase 9 macOS independent review (Revision 39)

**ACCEPTED AT BOUNDED SCOPE.** The Revision 38 corrections are independently acceptable at macOS routine scope. Finding 9A-05 is **CLOSED at native macOS routine scope**. Finding 9A-03 is **OPEN**. The HOME-PC control is **NOT RUN**. Phase 9B-1 remains CLOSED, and Phase 9B-2 and 9A-07 retain their Windows source and inert-verification acceptance. Both named Windows scenarios and macOS heavyweight admission remain **BLOCKED**. Windows production admission remains uninitialized. Native qualification and real full verification remain **NOT RUN**. The accepted evidence contracts remain `act-admission/2`, `fresh-windows/4`, `optional-engines/4` and `optional-engines-assets/1`.

### Candidate and verification evidence

Reviewed on HOME-MacOS (arm64, macOS 27.0.1 build 26A434), in the primary macOS checkout on `0.8.2`, with 504 GiB free at preflight. The fetched branch matched local HEAD `48c7f022447aa25a883d944f4fb477187de4b874` and Git tree `656e5e5486a1cfc251bbd766256caadcb67ae354`. Its first-parent chain is `c780fe4` → `5932fd0` (implementation, tree `f9e7a71`) → `48c7f02` (records). The full 13-path diff consists of four test modules, two gate policy/mapping JSON files and seven Markdown records. Both commits have maintainer authorship and committer identity, with no co-author trailers. The index started empty. The nine owner deletions match the ones captured by the initial quick run. The four untracked status entries are the archived-plans directory, the HOME-PC cleanup note, the local run-temp directory and the local project-status utility. All were preserved.

| Original run | Sealed result | Retained duration |
|---|---|---:|
| `2026-11-30_221235_focused_e2d5` | 451 collected and accounted for, 427 passed, 24 approved skips, zero failures, errors, or deselections | 288.255 s wall, 273.973 s pytest stage, 272.21 s pytest summary |
| `2026-11-30_221740_quick_76df` | Seven static checks passed, zero pytest nodes and skips by design | 6.746 s wall |
| `2026-11-30_221120_quick_9ca4` | PASS with the implementation commit and records edits in its working tree | 10.541 s wall |
| `2026-11-30_220619_quick_cf9d` | PASS on the working implementation before its commit | 10.304 s wall |
| `2026-11-30_212937_quick_fd97` | **FAIL**, the primary checkout's legacy environment lacks pinned uv | 7.020 s wall |

The retained public reader validates the seals, artifact hashes and verdicts at their retained paths as historical evidence. Original readback transcripts say `current: exact []` for both final runs while their clone existed. Independent `--require-current` readbacks from the primary checkout say `elsewhere` and return exit 3 for both. The clone path and its temporary directory are absent. Both sealed final blob maps independently match all 804 Git blobs of `48c7f02`, with stable start/end identity. The gate's SHA-256 fingerprint `1349014f8f840cea4b0dd5b1c3e4e34f1406239d0d9d4c3486ccd746004ad0d1` is a separate identity from the Git tree. The public results, inventories, starts, plans, logs, probe and JUnit were reconciled without relocating or resealing them. Revision 39 changes records only. The gate treats detailed feature maps as part of its policy fingerprint, so these Markdown changes still affect that digest. The review used read-only plan and document checks plus small local controls. It did not rebuild the environment or run a fresh focused or quick gate. No exact-current result is claimed for Revision 39.

The retained focused plan contained **164 requested scope items** (141 named optional-setup functions, 18 first-run functions and five whole modules) and **165 ordinary selectors** after adding the mandatory application-source boundary guard (13 cases). The single guarded group `v3-planning` was validated as configured, and its module was outside this selection. No effects, gaps, obligations, or withheld entries were in this resolved plan. The desktop and deferred stage-2 lock nodes were excluded at request time. The initial and final collection lists, node reports and JUnit contain the same 451 IDs. Every ordinary selector was represented. Those totals include optional TTS setup 250 pass and one skip, first-run 22 pass, normal retirement 38 pass, P1B gate 32 pass, dialog 2 pass and 9 skip, launch crash 21 pass and 10 skip, local worker 49 pass and 4 skip, and the guard's 13 pass.

The offline build script and log pin uv 0.13.10, PBS CPython 3.12.15 (20261009) and the spaCy wheel. The three recorded SHA-256 values match the committed constants. The final records identify the disposable dev `.venv` and its managed base prefix, pytest 9.1.1 and Tk 9.0.4. Stage zero and the profile/headless bootstrap were wrapped in the retained outbound-IP-deny profile, with the verified archives supplied explicitly and uv's Python mirror a local `file://` URL. The uv `Downloading` line is its local archive transfer. The app package sync used the cloned local cache, uv's clone link mode and offline resolution. The setup script's APFS copies and Git `--no-hardlinks` provide the method. An independent synthetic `cp -cR` and fixture-copy check confirmed distinct inodes, one link per test executable, a preserved relative alias, and isolated writes. Historical inode pairs, independent packet traces and the removed clone's cache state are unavailable. FFmpeg provenance is from the retained environment/pin and build records.

The two protected-resource metadata snapshots are byte-identical. They cover the listed environments, caches, historical evidence, runtime data and other protected roots by path, mode, length, mtime and link target. This comparison establishes recorded metadata equality. The final seal reports zero owned survivors, cleanup violations or unremoved scratch, and a current process executable-path check found no match for the old clone. It cannot enumerate historical short-lived processes or attribute a fully detached process with no surviving ownership identity. Raw evidence and independent audit output stay local. The review used Git, shell and system metadata tools, rg, Python standard-library AST/JSON/XML checks, the ACT reader and planner, and Apple's public Darwin API references. Installed skill and connector inventories were inspected. No optional skill, connector, subagent or local model was used for repository or evidence access.

### Source and test integrity

- **Dialog containment.** The original module-wide pytest marker could act only after import, when the adapter had already imported `winreg` and bound kernel32 and advapi32. The conditional import preserves the real adapter on Windows. AST comparison confirms all nine marked Windows bodies are unchanged, and the retained Mac run collected all eleven. The registry-write check scans the actual adapter source. The history check calls the imported function on Windows and compiles that function's top-level AST off Windows. Its annotations use standard built-ins and postponed evaluation. Its body uses its two arguments and dictionary methods. An unsupported dependency in the exercised body would fail the test, and the `history_added` test keeps separate removal/no-change and changed/new value checks. M3's only-new-keys mutant failed the latter assertion. The recorded restoration hash matches the committed adapter.
- **Darwin policy.** `fresh-windows-qualification-contract` keeps ten exact IDs and the exact reason `the fresh-windows qualification is Windows-only`. `windows-dialog-containment` has nine exact IDs and the exact reason `Windows integrity levels`. The nine marks and the two unmarked portable tests match those sets. Independent checks passed the recorded skips and rejected an unrelated module, an extra parameter variant, altered reasons including a trailing newline, a tenth dialog skip and an eleventh fresh-Windows skip. Each exact-rule event was refused under the Windows policy. The Windows policy and every other Darwin rule match the starting candidate. The remaining five skips in this focused run were four `local-engine-windows-only` worker Job Object cases and one `windows-process-and-job-mechanics` setup Job Object case. The separate Chatterbox policy skip belongs to the broader direct census.
- **Managed fixture.** `BASE_HOME` derives from `shared.app_python.managed` and `proto.app_python(root)` delegates to production's `app_env_base`. A fresh root resolves locally to the managed tree; the assertion requires the owned `python3.12` file. `venv_base` retains the Windows suite-interpreter behavior. On macOS the fixture copies the suite's managed base and runs a real isolated `-m venv --without-pip` from the copy. The retained positive links and config assertions prove the copied home and executable. Alias, same-file path escape, wrong owner, chmod, relative config and relocation controls manipulate the live chain and still test their stated refusals. Explicit legacy-layout tests retain their historical inputs. Reconciled against the starting and final JUnit, the reported footprint of 110 is 81 optional-setup errors plus four alias/venv cases, seven retirement parameters and 18 first-run setup errors. **109 of those now pass.** The final first-run parameter in that census is the separate desktop obligation. The partial fixture experiment also exposes the two runtime-data listings and eight old path literals, which the final run exercises.
- **Portable contracts.** `shared.record_access` imports only the standard library and reads through a scoped reader, without starting any process. Adding it preserves the test's import and launch tripwires. `ACT.GATE.ADMISSION` is correctly pending under P7's post-census rule. POSIX production admission still refuses until A5-M.
- **Retirement.** Both first-run drivers resolve the copy's base through `proto.app_python(app_copy)`. The seven retired-pip cases cover two windows and two output channels for successful normal exit, two unproved failures, and the first-run stand-in UI sequence with helpers holding output open. They assert owned identity/group outcome, terminal result and descendant cleanup while a sentinel survives. M2 made exactly the two unproved cases incorrectly succeed and left the five positive controls passing. M1 survived those seven. They exercise the worker-command path, while the existing `test_a_probe_whose_group_end_was_not_confirmed_is_never_a_success` separately asserts `Owner.run_python` failure status, stderr, setup log and checked exception. It passed in the final selection. The retained M1 result makes no claim about a mutation run of that control. Both recorded restoration hashes match committed source. No additional retirement regression was needed.
- **9A-05.** The POSIX stand-in module's JUnit records 49 passes and four approved skips, including the named regression. The separate repeat record has ten further passes (1.07–1.60 s each). The sealed final focused run records another pass of the same node. The production host starts separate stdout and stderr reader threads. The test's events hold the actual stderr append until the host returns an accepted float32 buffer of the expected length. The test releases the reader in `finally`, waits for a completion event emitted after the actual append, and confirms the noise never reached protocol parsing. The observation waits are five seconds, with host request bounds and fixture teardown closing the owned worker. No sleep or retry substitutes for synchronization. The native routine finding is closed on this evidence. The test uses a stand-in worker and makes no engine qualification claim.

### Remaining routine fixture campaign

The confirmed ledger contains **100 cases across 70 functions**. The baseline JUnit plus the isolated acquisition JUnit match it by exact ID. The separate comparison of the five acquisition cases proves order sensitivity. All five isolated traces fail during a cold `soundfile` import: the sandbox sets the interpreter's global `sys.platform` to Windows, soundfile cannot use its expected library path and falls into host `ctypes.util` discovery, then `shutil.which` needs a Windows API absent on Mac. The earlier module campaign warms the import graph or synth modules. The retained traces establish the cold-import seam and do not identify which earlier import is necessary. Test-local `monkeypatch.setitem` restores the fake engine modules. Tests that use cached pipeline state already reset it in the refusal case. The next checkpoint should prove a cold and reordered run in isolated processes with those fake engines in place. Scope platform answers to production's engine-policy/locking seams and place native library imports outside the simulated platform context. Avoid preloading dependencies solely to make tests pass.

| Family | Cases / functions | Proposed next control |
|---|---:|---|
| `test_long_paths.py` | 18 / 3 | Test Windows separators and UTF-16 boundaries with explicit Windows-shaped inputs. The probe length matches while separator assertions fail on POSIX, and the other two functions omit the platform answer that activates OmniVoice's limit. Keep native registry/elevation mechanics separate and inert. |
| `test_omnivoice_layout.py` | 39 / 28 | Separate missing registry/lock/process seams from Windows path comparison and search-path construction. Exercise migration, receipt, sibling rollback and health proof under local stand-ins with the actual transactional assertions. Keep native junction and lock mechanics in their existing native scope. |
| `test_venv_recovery.py` | 8 / 7 | Preserve transient versus final rename errors, carried engine identity, and rollback. Check the fixture's actual source and destination and the active host venv layout before injecting errors. Native Windows move/refusal behavior needs a positive Windows control. |
| `test_optional_setup_acquisition.py` | 34 / 31 | First isolate the five cold-import cases. Retain loopback/fake pip, guarded writes, cancellation, hashes and refusal reporting. Resolve the two legacy spaCy-link fixture paths separately, then trace downstream acquisition failures after fixing missing platform seams. |
| `test_optional_tts_setup.py` | 1 / 1 | Exercise the disappearing-lock authority rule after deliberately creating the claimed lock. Bind the lock backend to the host or use the existing lock seam. Retain the real Windows backend control. |

The evidence supports incomplete platform simulation, path/layout assumptions and import-order contamination as leading causes. Some downstream assertions still need a clean fixture to establish causality. No new production defect is established by this ledger. Review each family's fixture, preserve a discriminating RED control and run each family through the focused gate with the exact cases below. Plan each batch first and keep existing skips. Where a native Windows effect is essential, return the classification to planning before changing policy. Allow about two minutes for the retained direct-sized baseline plus separate bounded focused runs per family and the HOME-PC control. No changes to these 100 cases were made here.

### HOME-PC follow-up (NOT RUN)

Run the focused gate on the approved Revision 39 candidate in the existing HOME-PC development checkout with the following exact `--test` values. Preview using `--plan` on HOME-PC before executing. The identical selection inspected on macOS resolved COMPLETE with 23 requested items, 24 ordinary selectors including the mandatory application-source boundary guard, no guarded stage, no effects, no gaps and no withheld entries. The desktop force-quit node is omitted by name. The five whole modules are routine per the authoritative classifier, including the optional-setup lock case that needs its existing Windows mechanics.

```text
files/tests/test_dialog_containment.py
files/tests/test_macos_p1b_gate.py
files/tests/test_optional_tts_setup.py
files/tests/test_normal_exit_group_retirement.py
files/tests/test_launch_crash_detection.py
files/tests/test_first_run_setup_ownership.py::test_a_first_run_check_and_install_that_complete_leave_no_worker_or_probe_running
files/tests/test_first_run_setup_ownership.py::test_a_run_still_stopping_when_the_bound_runs_out_is_never_reported_clean
files/tests/test_first_run_setup_ownership.py::test_a_setup_process_killed_before_its_worker_starts_leaves_nothing
files/tests/test_first_run_setup_ownership.py::test_a_setup_process_killed_just_after_its_worker_exited_still_ends_the_workers_probe
files/tests/test_first_run_setup_ownership.py::test_a_setup_process_killed_or_crashed_mid_check_takes_its_worker_pip_and_helper_with_it
files/tests/test_first_run_setup_ownership.py::test_a_setup_process_killed_while_its_worker_is_starting_takes_the_worker_with_it
files/tests/test_first_run_setup_ownership.py::test_a_timed_out_first_run_step_ends_the_worker_pip_and_its_helper
files/tests/test_first_run_setup_ownership.py::test_a_worker_that_exits_leaving_a_probe_and_a_child_takes_both_with_it
files/tests/test_first_run_setup_ownership.py::test_after_the_window_closes_each_run_ends_its_own_worker_before_the_orderly_end
files/tests/test_first_run_setup_ownership.py::test_an_unconfirmed_end_under_the_first_run_owner_is_never_a_success
files/tests/test_first_run_setup_ownership.py::test_cancel_during_a_blocked_first_run_step_ends_the_worker_pip_and_its_helper
files/tests/test_first_run_setup_ownership.py::test_closing_the_first_run_window_during_a_blocked_step_ends_everything_it_started
files/tests/test_first_run_setup_ownership.py::test_once_the_window_has_closed_no_worker_can_start
files/tests/test_first_run_setup_ownership.py::test_the_app_windows_own_ownership_path_is_unchanged
files/tests/test_first_run_setup_ownership.py::test_the_first_run_owner_is_setups_own_and_the_one_the_spawn_path_uses
files/tests/test_first_run_setup_ownership.py::test_the_settle_bound_covers_a_runs_own_stop
files/tests/test_first_run_setup_ownership.py::test_the_window_owns_its_workers_before_the_first_check_and_settles_them_once_it_is_gone
files/tests/test_first_run_setup_ownership.py::test_windows_first_run_window_takes_no_new_ownership
```

Use the checkout's managed dev interpreter. Expand each line to a distinct `--test` argument for `verify.py --mode focused`. Allow roughly 5–10 minutes after planning and preflight. Expect about 399 collected including the guard, based on the 398 corresponding Mac nodes plus the Windows lock case. Windows must account for all eleven dialog tests and execute the ten fresh-Windows contracts, both new Darwin-policy regressions, the P7 standing control and the pre-venv allowlist case. The dialog module must import the real adapter and use its `history_added`; the other portable test remains a source scan. First-run expects four portable controls and 18 existing POSIX skips. Normal retirement expects two portable Windows-route controls and 36 existing POSIX skips. The optional-setup POSIX interpreter-link and group skips remain governed by the existing rules (54 and 18 expected here, plus any existing host-conditional skip whose exact reason and ID reconcile). Compare per-node outcomes and reasons with the accepted Windows baseline. Investigate any difference and require owned cleanup and the public exact-current readback for that Windows run. This review made no Windows execution claim.

### Separate macOS obligations

- **M4B.** The retained JUnit has 69 passes and the same 17 fixture setup errors as the P1B census. The synthetic unknown-build control passed. The shipped Riedl 9.0.1 pair is absent from `QUALIFIED_BUILDS`, so production declines the continuous route before scanning and uses its seeking route. That runtime fallback is correct. The 17 continuous-route real-media proofs still require separate native build qualification via the scaling route under A5-M and run-specific consent. The registry is unchanged.
- **First-run force quit.** The standalone historical attempt refused `native-desktop` before starting the driver. The formal focused run excluded that exact node. It remains BLOCKED pending separate desktop authorization.
- **9A-04.** Prefer a fresh, isolated main-thread invocation of the actual `bootstrap._ask_download_consent` in a disposable copy, with no cached answer, a fixed representative offline-cache-miss explanation and no terminal fallback. Use the real Tk prompt, outbound denial, and an owned Aqua session with explicit desktop authorization. Observe actual dialog bounds against screen work area, text/buttons and a screenshot. Select **No**, assert a false result and the decline log, and check that an immediate same-process call returns the cached false result without a second prompt. Keep process bounds, snapshot setup resources and make sync/install launch a refusal if reached. A visible-parent Tk consent comparison can be a separate control. `_set_profile` writes the selected profile before attempting reconciliation, and deliberately thinning the uv cache can still allow an offline sync or other writes. That profile-change experiment is unnecessary for the placement and decline question. Correct the darwin parent branch only if native evidence warrants it. Keep the Windows call-contract check and the optional later visible-parent comparison separate.
- **A5-M.** Recommend testing a fixed, local, machine-common authority used by exactly one approved developer UID. For the proposed `/Users/Shared/ACT-Dev/heavyweight-admission`, verify root ownership and the sticky, local parent, then the intermediate directory's ownership, mode and ACLs. Refuse a pre-created unverified name, symlinks, mount/substitution changes, writable ancestors outside the trust model and inaccessible agents. Walk components via held directory descriptors from a trusted ancestor with no-follow checks and compare canonical device/inode via the held parents at acquire, before effects, and before evidence is accepted. Never rotate or recreate the locked directory during ordinary recovery. The sticky parent protects the first component from other unprivileged UIDs after genuine provisioning; a developer-owned intermediate directory can still be replaced by that UID. A privileged, separately approved, root-owned non-writable parent gives stronger replacement resistance. An owner-only authority represents one broker UID across all checkouts. A different UID must fail closed, and a true multi-user admission requirement would need a separate broker design.
- **A5-M lifecycle.** An advisory directory `flock(LOCK_EX | LOCK_NB)` serializes cooperating openers of the same inode. Hold it in a dedicated coordinator through confirmed cleanup and terminal evidence. Prove close-on-exec, no inherited descriptors on fork/exec paths and checked release; closing one copy does not release a lock while another copy survives. Before spawn, write a durable unresolved attempt through the held directory with exclusive creation and no-follow. Publish protected terminal state atomically with file flush and directory sync, test the crash/power-loss guarantees on APFS, and use `F_FULLFSYNC` where required and supported. A lock released by a crash leaves a durable recovery blocker. Recovery requires matching boot, PID, start time and ownership records, with no group signal after leader identity becomes unprovable. Reuse the `child_ownership` lifeline/guardian and scoped tokens only where their launch, discovery and accounting contracts can be demonstrated. A process group cannot prove that escaped descendants are gone. Test controlled `setsid` descendants and incomplete process visibility. If a process can detach, strip its token or become unobservable and cleanup cannot be proved through an approved boundary, leave the attempt unresolved and fail closed. Revise and independently review admission evidence to bind POSIX lock identity, ownership and recovery without weakening the current Windows semantics. [Apple flock manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/flock.2.html), [Apple Darwin open manual source](https://github.com/apple/darwin-xnu/blob/main/bsd/man/man2/open.2), [Apple fsync manual](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html).
- **Owner decision for A5-M.** Decide whether the single developer UID and cooperating-agent model are sufficient, and whether to approve the exact sticky-parent path with its same-UID replacement limitation or separately authorize provisioning of a root-controlled parent. The recommendation is a separately authorized inert proof first. It should cover two checkout contenders, crash abandonment, replacement and squatting refusal, descriptor leakage, escaped descendants and the intended sandbox contexts. Production location approval, evidence-contract review, and one-time owner initialization would be separate decisions. No control directory was created during this review.

### Exact remaining macOS case IDs

Each heading names the file under `files/tests/`. Append `::` and each line to that file path. These are the required case identities. The planner rejects the embedded apostrophe in one OmniVoice parameter ID. For execution use the whole function selector `test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says` in place of its seven individual IDs. All seven of its current variants are already in this manifest. The resulting plan resolves 94 requested selectors plus the source boundary guard, with no other effects, gaps or withheld entries.

#### `test_long_paths.py`

```text
test_a_probe_path_is_exactly_as_long_as_asked[100]
test_a_probe_path_is_exactly_as_long_as_asked[141]
test_a_probe_path_is_exactly_as_long_as_asked[142]
test_a_probe_path_is_exactly_as_long_as_asked[143]
test_a_probe_path_is_exactly_as_long_as_asked[260]
test_a_probe_path_is_exactly_as_long_as_asked[300]
test_a_probe_path_is_exactly_as_long_as_asked[40]
test_a_probe_path_is_exactly_as_long_as_asked[41]
test_a_probe_path_is_exactly_as_long_as_asked[42]
test_a_probe_path_is_exactly_as_long_as_asked[505]
test_a_probe_path_is_exactly_as_long_as_asked[5]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[119-False-False-False-True-False]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[120-False-False-False-True-False]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[123-False-False-False-True-False]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[84-False-True-False-False-True]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[87-False-True-False-False-True]
test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries[88-False-False-False-True-False]
test_the_omnivoice_refusal_names_the_manual_way_only_where_it_would_help
```

#### `test_omnivoice_layout.py`

```text
test_a_broken_engine_is_never_preferred_over_or_hidden_behind_a_healthy_sibling
test_a_failed_migration_keeps_the_sibling_and_never_claims_readiness[proof cancelled]
test_a_failed_migration_keeps_the_sibling_and_never_claims_readiness[proof]
test_a_failed_migration_keeps_the_sibling_and_never_claims_readiness[sync]
test_a_fresh_install_builds_the_engine_with_uv_at_its_final_place_beside_the_app_s_environment
test_a_healthy_sibling_is_built_again_in_its_new_place_and_then_retired_whole
test_a_native_library_the_real_worker_cannot_load_makes_the_ready_engine_broken_and_offers_the_repair
test_a_nested_engine_that_cannot_be_moved_aside_stays_whole_and_unused_and_is_said
test_a_new_engine_left_half_built_beside_a_working_nested_one_never_stops_the_voices
test_a_qwen3_only_repair_changes_nothing_of_omnivoice
test_a_ready_engine_that_fails_at_use_is_recorded_broken_and_its_repair_builds_a_fresh_one
test_a_ready_engine_whose_recheck_fails_is_recorded_broken_so_a_repair_is_offered
test_a_set_aside_folder_that_is_a_link_keeps_the_sibling_and_never_fails_the_finished_install
test_a_sibling_that_cannot_be_moved_stays_whole_and_unused_and_the_new_engine_still_stands
test_a_wrong_package_version_is_broken_and_a_failed_import_proof_is_recorded_as_rejected
test_an_earlier_nested_engine_keeps_working_until_a_new_one_is_proved_and_is_then_retired_whole
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[another build-not the pinned build]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[another python-not on this copy's managed Python]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[managed python gone-own Python is missing]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[no interpreter-its interpreter is missing]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[no pyvenv.cfg-no readable pyvenv.cfg]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[not isolated-not isolated]
test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says[not uv-not built by uv]
test_an_install_lock_that_cannot_open_a_later_lock_gives_back_the_ones_it_took
test_an_interrupted_migration_leaves_the_sibling_untouched_and_the_retry_finishes_it
test_an_omnivoice_install_and_a_parent_repair_exclude_each_other_in_both_orders
test_an_omnivoice_only_repair_changes_nothing_of_qwen3_or_of_the_app_s_own_packages
test_both_present_an_unproved_engine_is_adopted_by_proof_and_only_then_is_the_sibling_retired
test_deleting_the_app_s_environment_leaves_the_engine_ready_and_a_deleted_engine_s_receipt_authorises_nothing
test_the_engine_does_not_depend_on_the_app_s_own_environment[no parent]
test_the_engine_does_not_depend_on_the_app_s_own_environment[pending repair]
test_the_model_without_the_environment_and_the_environment_without_the_model_are_each_said_and_fixed_alone
test_the_retired_copy_is_never_judged_an_environment_where_it_is_kept
test_the_sibling_is_never_retired_before_the_new_engine_is_proved
test_the_sibling_s_states_are_told_apart_and_none_of_them_is_ever_ready
test_the_worker_s_search_path_keeps_its_own_folder_and_drops_the_parent_s_and_qwen3_s
test_without_its_lock_uv_or_managed_python_nothing_is_downloaded_or_built[lock-package lock is missing]
test_without_its_lock_uv_or_managed_python_nothing_is_downloaded_or_built[python-package tool (uv)]
test_without_its_lock_uv_or_managed_python_nothing_is_downloaded_or_built[uv-package tool (uv)]
```

#### `test_venv_recovery.py`

```text
test_a_carry_refusal_that_is_not_transient_is_not_retried
test_a_momentary_carry_refusal_is_retried_and_the_engine_still_comes_home
test_a_momentary_refusal_is_retried_and_the_replacement_goes_ahead[32]
test_a_momentary_refusal_is_retried_and_the_replacement_goes_ahead[5]
test_a_refused_aside_is_a_truthful_repair_failure
test_a_refused_aside_leaves_the_parent_and_its_engine_exactly_where_they_were
test_a_refused_aside_stops_the_replacement_before_anything_is_built
test_a_refused_carry_keeps_the_old_folder_and_the_next_run_brings_the_engine_home
```

#### `test_optional_setup_acquisition.py`

```text
test_a_busy_component_is_refused_and_nothing_is_fetched
test_a_changed_file_behind_a_valid_record_is_hashed_again_and_found_damaged
test_a_concurrent_installer_is_refused_by_the_install_lock
test_a_consent_given_to_the_first_run_estimate_acquires_only_what_is_still_missing
test_a_cut_connection_is_resumed_and_the_whole_file_rehashed
test_a_disk_full_error_mid_download_fails_that_component_and_keeps_the_others_working
test_a_failed_optional_install_leaves_healthy_voices_and_their_files_exactly_as_they_were
test_a_kept_verified_wheel_is_reinstalled_without_downloading_it_again
test_a_kept_wheel_that_is_not_exactly_the_approved_file_is_never_used[content]
test_a_kept_wheel_that_is_not_exactly_the_approved_file_is_never_used[directory]
test_a_kept_wheel_that_is_not_exactly_the_approved_file_is_never_used[size]
test_a_kokoro_pipeline_is_built_from_the_verified_local_files_only
test_a_lock_is_read_without_ever_being_created
test_a_missing_english_model_is_refused_before_misaki_could_pip_install_it
test_a_missing_or_wrong_kokoro_file_is_refused_not_downloaded
test_a_proved_broken_local_engine_gets_no_download
test_a_refusal_is_not_mistaken_for_a_broken_engine
test_a_wheel_pip_rejects_is_a_failure_and_nothing_is_claimed
test_all_four_together_install_once_each_and_both_qwen3_models_in_one_installer_call
test_both_qwen3_models_through_the_real_installer_fetch_the_shared_files_once
test_cancel_during_a_transfer_keeps_the_partial_file_for_a_later_consented_resume
test_cancel_during_pip_ends_cancelled_and_installs_nothing
test_cancel_during_the_health_proof_is_one_cancelled_outcome
test_chatterbox_alone_fetches_exactly_the_files_turbo_loads
test_chatterbox_loads_from_the_verified_pinned_folder_never_from_pretrained
test_forged_stale_or_replayed_consent_acquires_nothing
test_kokoro_alone_is_fetched_at_its_pinned_commit_verified_recorded_and_proved
test_mixed_damaged_and_missing_files_fetch_only_those_under_repair_consent
test_pip_reporting_another_version_afterwards_is_not_a_success
test_progress_travels_through_the_worker_events
test_the_acquirer_checks_containment_at_each_write_not_once
test_the_spacy_install_holds_the_kokoro_runtime_lock_and_is_refused_while_a_worker_runs
test_the_spacy_step_runs_pip_only_from_this_copys_venv_link[another-copys-python]
test_the_spacy_step_runs_pip_only_from_this_copys_venv_link[this-copys-python]
```

#### `test_optional_tts_setup.py`

```text
test_stage2_survivor_is_not_equivalent_when_the_lock_disappears
```

Return to planning before assigning the Windows control, fixture campaign, native desktop work, or A5-M. The deferred AppContainer attempt remains a separate assignment.

## Phase 9 Windows-native follow-up (Revision 40)

**ACCEPTED at Windows routine scope.** The Revision 38 dialog-containment, managed-Python fixture and policy corrections
preserve the corresponding Windows contracts. HOME-PC ran the exact 23 selectors recorded in Revision 39 on
`e51703a6db2cef9b6eab62a7a4a72059ce7ee7c9`, Git tree `d2032ebfe18f40edeaeb4b2a558724b2af438dad`,
with the checkout's managed CPython 3.12.15 and pinned uv 0.13.10. The plan was COMPLETE with 24 ordinary selectors
including the mandatory application-source boundary guard. Guarded routing, effects, gaps, obligations and withheld
selectors were empty. The 18 named first-run functions excluded the desktop force-quit test.

| Selected module | Passed | Approved skips |
|---|---:|---:|
| Application-source boundary | 13 | 0 |
| Dialog containment | 11 | 0 |
| macOS P1B gate policy | 32 | 0 |
| Optional TTS setup | 178 | 74 |
| Normal-exit group retirement | 2 | 36 |
| Launch crash detection | 31 | 0 |
| First-run ownership | 4 | 18 |
| **Total** | **271** | **128** |

The initial focused run `2026-12-01_110106_focused_e4f1` accounted for all 399 collected nodes in the probe and JUnit,
with zero failures, errors or deselections. Its public retained readback returned `current: exact []` at Revision 39.
Candidate identity was stable. The seal and all 11 artifacts validated, the evidence blob map matched all 804 committed
files, and the Windows Job Object and run scratch were cleared. Final exact-current run IDs are reported separately
against the records commit.

All nine Windows dialog bodies and both portable checks passed. The Windows module imported the real adapter and
called its `history_added`. The registry-write source scan and existing Low-integrity fixture passed. All ten
fresh-Windows runner contracts passed with synthetic input. The exact Darwin controls accepted only their ten and nine
named skips, rejected wrong IDs, changed reasons, extra parameters and exceeded ceilings, and refused all 19 skips on
Windows. The dialog marker inventory and macOS feature-standing controls passed.

The suite-interpreter, Windows lock and `shared.record_access` pre-venv controls passed. Optional setup had 54
interpreter-link and 18 process-group skips plus the two existing account-dependent symlink skips
(`test_a_linked_message_file_is_never_read` and `test_windows_keeps_its_strict_no_link_rule_and_never_reads_a_chain`).
The first-run and normal-retirement skips matched their existing POSIX reasons. The four portable first-run controls
and both released Windows retirement-route controls passed.

The retained Windows comparison matched outcome and reason for 386 exact IDs, including all 11 dialog tests and all
ten fresh-Windows contracts. Eleven POSIX-only parameter IDs changed with the managed-base fixture across the folder
redirection, relative home or executable, permission and pyvenv.cfg controls. Each matched its historical counterpart
in `79ff` by parameter and skip reason. The two new dialog policy regressions passed. The accepted gate-contract and
admission controls in `f1f7` and `5fc7` remain historical evidence. The 282-feature inventory passed with all 278
required entries mapped. `ACT.GATE.ADMISSION` retains its Windows standing and its macOS P7 entry stays pending until
A5-M. The assignment required no fixture, policy or production code change.

9A-05 stays CLOSED at native macOS routine scope. 9A-03 stays OPEN for 100 routine cases across 70 functions, 17 M4B
continuous-route real-media proofs and the native first-run force-quit test. 9A-04, A5-M, the deferred AppContainer
feasibility experiment and Windows offline-boundary integration and B2 remain due. Both named Windows scenarios and
macOS heavyweight admission are BLOCKED. Windows production admission remains uninitialized. Native qualification and
real full verification are NOT RUN. The legacy macOS primary failure and the historical Revision 38 results remain
recorded in Revision 39. Return to planning for the remaining HOME-MacOS routine fixture checkpoint.

## Phase 9 macOS routine fixture campaign (Revision 41; Claude Code, 2026-12-01; for Codex's independent review)

**98 of the 100 cases are corrected and agent-verified. Two are BLOCKED and return to planning.** The routine fixture campaign is not complete. **9A-03 remains OPEN** for these two cases, the 17 M4B continuous-route real-media proofs and the native first-run force-quit test. 9A-05 stays CLOSED. Phase 9B-1 stays CLOSED, and Phase 9B-2 and 9A-07 keep their Windows source and inert-verification acceptance. Both named Windows scenarios and macOS heavyweight admission remain **BLOCKED**. Windows production admission remains uninitialized. Native qualification and real full verification remain **NOT RUN**. The evidence contracts are unchanged.

**Identity.** HOME-MacOS, primary macOS checkout, branch `0.8.2`, fast-forwarded from `e51703a` to the expected `316ca2094c1998f7252c0177aa9ab2dee3176cef` (tree `97e20c97538a36ee56cc3e8b04ec7ac4fe291a41`). The owner's nine deletions and four untracked entries were left in place, unstaged. Corrections are in `8604707` (tree `5dc5976`): seven test modules, no production source, no gate policy and no skip rule. This record is a separate commit.

**Environment.** The approved offline disposable clone method (`files/dev-work/p9m/tools/mkclone.sh`) was reused at a new owned, ignored location, `files/dev-work/p9f/`. It made an LF clone at `316ca20` with Git `--no-hardlinks`, and APFS `cp -c` clones of the verified local stores: uv 0.13.10, PBS CPython 3.12.15 (20261009) and the spaCy wheel, each equal to its committed SHA-256, plus the uv cache, the Riedl FFmpeg pair and the NLTK data. Stage 0 and `--profile dev`/`--headless` ran under the retained `sandbox-exec` outbound-IP-deny profile (stage 0 3 s, setup 8 s; uv's "Downloading" line is its local `file://` archive), and `--venv-check` reported healthy. Everything ran on the clone's managed CPython 3.12.15 with pytest 9.1.1, with the clone's temp folder as `TMPDIR`. The primary checkout's legacy environment was not used or repaired.

### Manifest and baseline

The committed Revision 39 manifest was extracted mechanically: 100 cases, 70 functions and 94 selectors. The per-family counts match it exactly. At `316ca20`, one cold direct process per family failed all 100 (acquisition 34, long paths 18, disappearing lock 1, venv recovery 8, OmniVoice 39; about 48 s). The `--plan` of the 94 selectors resolved COMPLETE: 95 ordinary selectors with the mandatory guard, no effects, no guarded group, nothing withheld and no gaps.

### Root causes

The sandbox (`test_qwen3_runtime.sandbox`) makes `sys.platform` answer `win32` for product policy. On a Mac host, production code then reached Windows-only native modules or Windows-shaped host operations. No production defect was found among the 98 corrected cases.

| Family | Cases | Actual cause (first and downstream) | Class |
|---|---:|---|---|
| Acquisition | 34 | Locks' Windows branch: `import msvcrt` (10 directly, and most "failed" installs through it). Then, revealed once locks worked: the loopback test opener's HTTPS handler loading Windows' certificate store (`ssl.enum_certificates`), and the Qwen3 installer's machine guard (`ctypes.WinDLL`). The five order-dependent cases: `soundfile` imported cold inside the simulation (its library search reached `shutil.which`'s Windows branch, `_winapi`), hidden when another module had imported it first. One case imported `unittest.mock` inside the simulation (asyncio's Windows loop, `_overlapped`). The two spaCy variants: below. | Incomplete simulated platform; import-order dependence; incomplete test double; legacy fixture assumption (spaCy) |
| Long paths | 18 | Two tests lacked the module's own `as_windows` policy answer, so the depth rules answered as on macOS. The probe-path test's Windows separators met a function that joins with the host's `os.path`. | Incomplete simulated platform; Windows path arithmetic |
| Disappearing lock | 1 | The claimed lock was created and disappeared as intended; the mutant's read then reached `import msvcrt`. | Incomplete simulated platform |
| Venv recovery | 8 | `bootstrap.IS_WINDOWS` was set for the whole test after the fixture had laid the venv out for this host. It also selects the venv layout (`Scripts/python.exe`) and switches on the repair's long-path preflight (real folder depth, `winreg`). The injected refusal at `os.replace` was never reached (carry attempts 0). | Incomplete simulated platform; incorrect current layout |
| OmniVoice | 39 | OmniVoice's depth rule asked about the sandbox's host temp root, reading the registry (`winreg`, 32 cases). Install-lock `msvcrt` (4). A test-body `_winapi.CreateJunction` (1). A drive-letter `PATH` entry split by the host's `os.pathsep` (1). One case depended on the first two. | Incomplete simulated platform; native Windows API expectation; host-dependent path |

### Corrections (`8604707`)

- **Shared sandbox (`test_qwen3_runtime`).** Off Windows only, the sandbox supplies an `msvcrt` whose `locking` takes the host's exclusive non-blocking `flock` on the same descriptor. It is a real OS lock with the semantics production's Windows branch relies on: one holder per open handle, even in one process, and `OSError` while held. Only byte 0, one byte, in the two modes production uses is accepted; anything else fails. `MachineGuard.acquire` answers as production does on this host (scope `none`) unless the test has steered the guard's own `_kernel32` seam, in which case the Windows branch runs against that stand-in. On Windows both are no-ops.
- **Loopback opener (`test_qwen3_setup.opener`).** `build_opener(PlainHttpOnly)`: no TLS context is built for the plain-HTTP hub, and an https URL fails the test. This also changes Windows (no certificate-store load), so it is in the HOME-PC manifest.
- **Five acquisition cases.** `kokoro_synth`/`chatterbox_synth` are imported under the real host platform (`imported_as_on_this_host`), as the app imports them. The policy answer resumes after the import. Nothing else is preloaded; fake engine modules remain `monkeypatch.setitem`, and the cached-pipeline case keeps its own cache and flag patches.
- **Cancelled transfer.** A scoped `pytest.MonkeyPatch.context()` replaces `unittest.mock.patch.object`, with the same scope.
- **Long paths.** The two depth tests take `as_windows`. The probe-path test runs `lp.path_of_length`'s own code with `ntpath` as its `os` (`windows_path_of_length`); its Windows assertions are unchanged, and the sibling wide-character test still checks the host separator.
- **Venv recovery.** `_windows_rename_retry` applies `IS_WINDOWS` only inside `_replace_retrying`, the one function that both setting aside and carrying use. Layout and preflight stay the host's. The three passing siblings that call `_move_venv_aside` directly are unchanged.
- **OmniVoice (`test_omnivoice_setup.omni`).** For this copy, the depth rule judges `C:\Audiobook-Creation-Tool` with long paths off. Any explicit folder keeps the real rule, which `test_long_paths` and the layout module's too-deep test prove on synthetic Windows folders. The set-aside link is a junction on Windows and a symlink elsewhere (`link_folder`, chosen by `os.name`; `venv_layout.is_link` refuses both). The `PATH` test uses a host folder.

No node identity changed. The old-to-new mapping is the identity for all 100 IDs.

### Results

| Family | Cases | Corrected and passing | Blocked |
|---|---:|---:|---:|
| Optional setup acquisition | 34 | 32 | 2 |
| Long paths | 18 | 18 | 0 |
| Disappearing lock | 1 | 1 | 0 |
| Venv recovery | 8 | 8 | 0 |
| OmniVoice layout | 39 | 39 | 0 |
| **Total** | **100** | **98** | **2** |

- **The five order-dependent cases.** Each passed alone in its own cold process (5 of 5). Reversed order in one process (Chatterbox first) passed 5 of 5, as did the full family selection.
- **Long paths.** All 11 probe lengths and the six boundary rows pass with Windows units and separators. The refusal's manual-way wording is checked at both OmniVoice limits.
- **Disappearing lock.** The claimed lock is written before it disappears. The `O_CREAT` mutant creates a replacement and reads it as free, and the real probe's sibling still returns "cannot tell" without creating it.
- **Venv recovery.** Transient WinError 5/32 is retried within the bounded window, and 1392 is not retried. A refused aside stops before anything is built and reports a truthful failure. A refused carry keeps the old folder and the next run brings the engine home.
- **OmniVoice.** All seven environment-identity variants pass separately. So do the migration, rollback, receipt, proof, exclusion, independent-repair and search-path cases.
- **Harness artifact, not a fixture defect.** `test_a_qwen3_only_repair_changes_nothing_of_omnivoice` asserts that no Qwen3 command contains "omnivoice". A direct-run basetemp named after the module made every path contain it. The gate's basetemp is a run-specific temp child; the case passes with a neutral name, and the test is unchanged.

**RED/GREEN and mutations** (clone only; each restore SHA-256 verified, and the clone's `scripts/` equals HEAD afterwards):

| Control | Mutation | Killed |
|---|---|---|
| M1 simulation boundary | synth import inside the Windows answer again | cold Kokoro case (`_winapi`) |
| M2 missing lock accepted | `qwen3_runtime.FileLock` never locks | busy component, lock read, install/repair exclusion (3 of 5; the concurrent-installer case is also guarded by `InstallLock`'s in-process holder, and the spaCy lock is `engine_lease`'s) |
| M2b missing lock accepted | `engine_lease.FileLock` never locks | spaCy runtime lock, install/repair exclusion (2 of 2) |
| M3 sibling retired early | `retire_legacy()` before the proof | three failed-migration variants and the interrupted migration (4 of 5; the fifth calls `retire_legacy`'s own "not proved yet" guard directly, the guard that turns M3 into a failed install) |
| M4 Windows path boundary | probe folder may be 101 characters | 6 of 11 probe lengths (the others never reach a full folder) |
| M5 depth boundary | app limit `<=` → `<` | the 123 row |
| M6 permanent refusal retried | 1392 treated as transient | non-transient carry (6 attempts, not 1) |
| M7 foreign interpreter accepted | managed-Python home check removed | the "another python" identity variant only |
| M8 lock created by the probe | `lock_held` opens with `O_CREAT` | both disappearing-lock cases |

### Adjacent census (no pass→fail)

One cold process per module, before (`316ca20`) and after the corrections, covered the five families' modules and the sandbox's other consumers: 19 modules. **No case went from pass to fail.** 272 went from fail to pass: the 98, and 174 outside the manifest.

**Discovered out-of-manifest debt.** Seven sandbox-consumer modules had **198 failures on this Mac at `316ca20`** that the Revision 39 ledger never listed. The ledger came from ten named modules: `test_qwen3_setup.py` 91, `test_omnivoice_setup.py` 45, `test_cleanup_engine_lease.py` 32, `test_qwen3_nested_adoption.py` 24, `test_qwen3_runtime.py` 3, `test_qwen3_environment_layout.py` 2 and `test_qwen3_lifecycle_locks.py` 1. The shared corrections cleared 174. **24 remain, outside this assignment**, in seven classes:

- 9: `shutil.which`'s Windows branch (`_winapi`).
- 9: the app's own Python or uv refused in repair-ordering tests.
- 2: a missing file in `test_qwen3_environment_layout.py`.
- 1: a `_winapi` junction in a test body.
- 1: a Job Object spawn (`qwen3_process`, `ctypes.WinDLL`).
- 1: a pre-venv byte estimate.
- 1: a `PATH` split.

The local ledger is `files/dev-work/p9f/ev/after/residual-out-of-manifest.txt`. They return to planning.

### Blocked: the two spaCy interpreter-link variants

`test_optional_setup_acquisition.py::test_the_spacy_step_runs_pip_only_from_this_copys_venv_link[this-copys-python]` and `[another-copys-python]` are unchanged and still fail. They encode the P4C contract (`48fb12b`): pip runs through `.venv/bin/python`, a link to this copy's own Python, and another copy's link is "refused before any download or pip". The phrase "could not be found where it belongs" no longer exists in production. Since Phase 5C (`f47e8b3`), the step installs with uv into the Kokoro engine's own environment. `uv_runner.check_target` fixes that target to this copy's `.venv-engines/kokoro`, and the environment's identity is `kokoro_env.assess`'s, judged at planning. The test is skipped on Windows, so the drift showed only on macOS.

A throwaway probe in the clone (never committed; `files/dev-work/p9f/ev/spacy-probe/`) built that environment with `-m venv` from this copy's managed base, plus a uv line. **This copy:** identity `""`, so it was installed with one uv command. **Another copy's Python:** the identity rule says it runs on the other copy's Python, but `_acquire_spacy` refuses only an absent engine, so it still downloaded the wheel and ran uv.

The consequence is narrow. In a normal install, planning marks such an engine damaged and the consented engine unit rebuilds it before the spaCy unit, and `check_target` keeps every write inside this copy. The variant's guarantee does not hold at the unit itself. For planning:

1. Rewrite both variants to the current architecture, moving the different-copy refusal to planning identity (an install whose plan rebuilds the engine).
2. Approve the smallest production guard: `_acquire_spacy` refuses before any download unless `engine_env.identity_problem(root, "kokoro")` is `""`, with this pair as its regression.
3. Retire the variants as superseded.

Each choice changes a test contract or production behavior, so none was made here.

### HOME-PC follow-up (NOT RUN; do not infer Windows behavior from these macOS runs)

Run one focused gate in the HOME-PC development checkout on this record's commit. Preview it there with `--plan` first. The identical selection, previewed with the authoritative classifier on macOS, resolved COMPLETE: 9 requested, 10 ordinary with the guard, no effects, no guarded group, nothing withheld and no gaps.

```text
files/tests/test_qwen3_runtime.py
files/tests/test_qwen3_setup.py
files/tests/test_optional_setup_acquisition.py
files/tests/test_long_paths.py
files/tests/test_venv_recovery.py
files/tests/test_omnivoice_layout.py
files/tests/test_omnivoice_setup.py
files/tests/test_optional_tts_setup.py
files/tests/test_omnivoice_reference.py
```

**Native Windows obligations.** On Windows both sandbox stand-ins are no-ops, so these cases run against the real mechanisms:

- `msvcrt` locks: busy, concurrent installer, lock read, install/repair exclusion, the disappearing lock and the spaCy runtime lock.
- The `Global\` named mutex: the Windows-only guard tests, and the steered lease-refusal pair.
- The real-handle rename and move refusals in `test_venv_recovery.py` (`test_a_running_engine_holds_its_parent_in_place_and_nothing_is_lost`, `test_a_real_handle_on_the_held_engine_keeps_it_in_the_aside_until_it_is_released`), alongside the seven changed functions, where the scoped policy equals the native one.
- The real junction in the set-aside-link case.
- The read-only registry and long-path tests.

**Behavior changed on Windows as well:**

- The loopback opener no longer builds a TLS context.
- The OmniVoice fixture judges `C:\Audiobook-Creation-Tool` with long paths off, rather than the real temp depth and registry.
- The five order-dependent cases are unchanged there (`HOST_PLATFORM` is `win32`).

Expect no new failure and no new skip. The spaCy pair keeps its existing Windows skip. Compare `test_optional_tts_setup.py` with the Revision 40 outcomes (178 passed, 74 approved skips). Compare the other modules with the accepted Windows baseline by ID and reason, and require owned cleanup and an exact-current readback.

### Verification and protection

About 12 minutes of bounded direct routine runs preceded the gates: the baseline, two census passes, five-case controls, nine mutations and the probe.

The formal records-commit runs, focused and quick, run in the clean clone and are read back with `--status --require-current`. Their IDs are reported outside this commit. The final focused selection is 145 requested selectors (146 ordinary with the guard), previewed COMPLETE with no effects, guarded group, withheld entry or gap:

- the 93 manifest selectors that exclude the blocked function, which together cover the 98 corrected cases;
- 52 adjacent positive controls:
  - the 28 other acquisition functions;
  - 6 long-path, 8 venv-recovery, 3 OmniVoice-layout and 1 optional-setup sibling;
  - two `opener` download tests;
  - the whole `test_qwen3_runtime.py`, `test_qwen3_lifecycle_locks.py`, `test_omnivoice_reference.py`, `test_kokoro_env.py` and `test_chatterbox_env.py`.

Every skip they yield matches an existing darwin rule. A separate focused run of the blocked function alone records its two current failures.

A metadata-only snapshot of the protected roots (by path, mode, length, mtime and link target, with no content read) was taken before the work; its comparison after the gates is reported outside this commit. It covers `.venv`, `files/runtime-data`, the earlier evidence folders including `p9m`, `files/bin`, `files/temp`, `files/output`, `files/release-history`, archived plans, `files/run-temp`, `dist` and the gate outputs.

Not done: installation, download, model access, engine loading, synthesis, M4B scaling, desktop or consent dialogs, AppContainer or Zig, admission creation, elevation, network or security changes, and any HOME-PC execution. Capabilities used: the shell, file and search tools, Git, the clone's Python, pytest and the gate. No skill, subagent, MCP server or local model was used. The `files/dev/qwen_worker.py` named in `.claude/CLAUDE.md` does not exist. Nothing was installed, enabled or authenticated.

## Phase 9 macOS independent disposition and spaCy ownership (Revision 42)

**Revision 41 is independently accepted for the 98 corrected cases at macOS routine scope.** The additional 174 transitions are supported by the exact 19-module census. Six also appear as passes in the sealed focused run. The 24 residual cases remain open for planning. The owner's Option B keeps interpreter ownership at the spaCy acquisition boundary. Codex reproduced the defect and checked its correction as the implementing agent. The production change requires separate independent review and a HOME-PC run. Both original spaCy IDs pass on macOS, completing the bounded 100-case implementation milestone. Finding 9A-03 remains **OPEN**.

### Candidate and retained results

HOME-MacOS started at `130e6357a676ae01aba87e4296d4fb1d7a738c34` on `0.8.2`, Git tree `f4f26dfe2240b4e331f812113a220c7062aff065`, equal to the fetched `origin/0.8.2`. The previously accepted `316ca2094c1998f7252c0177aa9ab2dee3176cef` is an ancestor through `8604707`. The complete range has seven test modules in the implementation commit and six Markdown records in the next commit. The author and committer are the maintainer, with no co-author trailers. Production source, executable gate policy, skip policy and coverage mappings are identical over that range. The primary checkout retains the nine owner deletions and four untracked entries.

| Revision 41 run | Outcome | Elapsed | Sealed artifacts |
|---|---|---:|---:|
| `2026-12-01_115635_focused_ae28` | 385 collected, 373 passed, 12 approved skips | 60.997 s | 10 |
| `2026-12-01_115746_focused_747b` | 15 collected, 13 boundary-guard passes, two original spaCy failures | 13.946 s | 941, including failed scratch |
| `2026-12-01_115802_quick_6568` | PASS, all applicable static checks passed | 6.820 s | 8 |

The public reader validated the three retained seals and inventories. Its currentness readbacks from the primary checkout report `elsewhere`. The two historical PASS runs return 3 with `--require-current`, and the historical FAIL returns 1. The original transcripts reported `exact` inside the removed clone. Every run's 804-entry blob map equals the Git blobs of `130e635`. Start/end identities agree. The gate fingerprint is `cc0490e8f862f8752e274f52546259d90ed433430f86c901956fb66c32856c7f`. Collected and initially selected nodes, probe outcomes, JUnit, stage exits, cleanup and requested scope agree. Both focused runs had zero errors or deselections and zero owned children left. `747b` remains a historical FAIL. Its retained failed-scratch copy is in its inventory.

The Revision 39 manifest has 100 exact nodes, covering 70 functions and 94 literal selectors. All 100 fail in the original family baseline. The focused plan has 145 requested selectors and 146 ordinary selectors after adding the mandatory boundary guard. A literal comparison corrects the reported partition. The 94 baseline selectors include **two** exact spaCy parameter selectors. The remaining **92** cover the **98** original passes and the difference is **53** adjacent selectors. The adjacent set includes `test_optional_tts_setup.py::test_disappearing_lock_is_never_created_by_read_only_probe`, the sibling of the original lock case. The blocked run uses one function selector for both spaCy IDs. Every one of the 145 selectors is represented in `ae28`. Its 12 skips match policy by node and reason: six Windows named-mutex cases, four Windows junction cases, one Windows open-handle rename and one Windows-only Chatterbox depth case.

### Independent 19-module comparison

Entries show pass / failure / skip. The before OmniVoice setup report is the copy of the adjacent baseline, and the final Qwen3 runtime report is in `after2`. The interim `after` Qwen3 runtime report retains two steered mutex refusal failures. They pass in `after2` and in the sealed focused gate. The final implementation's class-level seam check accounts for the difference.

| Test module | Before | After |
|---|---:|---:|
| `test_bundled_clone_transcripts.py` | 48 / 0 / 0 | 48 / 0 / 0 |
| `test_chatterbox_env.py` | 17 / 0 / 1 | 17 / 0 / 1 |
| `test_cleanup_engine_lease.py` | 12 / 32 / 7 | 41 / 3 / 7 |
| `test_engine_policy.py` | 80 / 0 / 0 | 80 / 0 / 0 |
| `test_kokoro_env.py` | 11 / 0 / 0 | 11 / 0 / 0 |
| `test_long_paths.py` | 97 / 18 / 5 | 115 / 0 / 5 |
| `test_omnivoice_layout.py` | 45 / 39 / 4 | 84 / 0 / 4 |
| `test_omnivoice_reference.py` | 44 / 0 / 0 | 44 / 0 / 0 |
| `test_omnivoice_setup.py` | 19 / 45 / 0 | 62 / 2 / 0 |
| `test_optional_acquisition_gate.py` | 3 / 0 / 0 | 3 / 0 / 0 |
| `test_optional_setup_acquisition.py` | 42 / 34 / 0 | 74 / 2 / 0 |
| `test_optional_tts_setup.py` | 250 / 1 / 1 | 251 / 0 / 1 |
| `test_p05b_isolation.py` | 10 / 0 / 0 | 10 / 0 / 0 |
| `test_qwen3_environment_layout.py` | 35 / 2 / 2 | 35 / 2 / 2 |
| `test_qwen3_lifecycle_locks.py` | 36 / 1 / 2 | 37 / 0 / 2 |
| `test_qwen3_nested_adoption.py` | 32 / 24 / 3 | 49 / 7 / 3 |
| `test_qwen3_runtime.py` | 65 / 3 / 9 | 68 / 0 / 9 |
| `test_qwen3_setup.py` | 53 / 91 / 8 | 134 / 10 / 8 |
| `test_venv_recovery.py` | 115 / 8 / 10 | 123 / 0 / 10 |
| **1,364 exact IDs** | **1,014 / 298 / 52** | **1,286 / 26 / 52** |

The JUnit ID sets match in every module. All 52 skip IDs and reasons are identical. There were zero errors and no reported deselections, additions or losses. The 272 fail-to-pass transitions split into 98 original and 174 additional. The additional transitions are 81 in Qwen3 setup, 43 in OmniVoice setup, 29 in engine cleanup, 17 in nested adoption, three in Qwen3 runtime and one in lifecycle locks. The seven-module 198-case historical failure set also included two environment-layout failures. The 26 continuing failures were the old spaCy pair and the 24 exact cases below. The remaining 168 of the 174 additional passes rely on direct census evidence for Revision 41.

### Shared fixture integrity

- The Windows file-lock adapter checks the current byte offset is zero, length is one and the mode is either nonblocking acquire or unlock. The independent control rejected wrong offset, length and mode. Separate handles and a fresh host process contended on the same file. A distinct file remained independent. Explicit unlock and close released the lock. Reusing a descriptor number gave a new handle, and using a closed descriptor raised `OSError`. Both production lock classes exercised these operations. The stand-in keeps no descriptor registry. `monkeypatch` restores the `sys.modules` entry, and the importing test module already brought in `subprocess` under the real platform. Other same-process importers can see the limited stand-in during the fixture; it supplies only the production lock API. Separate processes see their real host. Native Windows retains untouched `msvcrt`. The Mac control proves logical exclusion and release with whole-file `flock`; native byte ranges, Windows error codes and handle behavior remain Windows obligations.
- The unsteered `MachineGuard` follows the real Mac `scope = "none"` branch and releases that state without a kernel call. A steered `_kernel32` drove `Global\\` creation, acquisition and paired release and close, exactly once over repeated release. The retained targeted Windows-branch controls exercise denied, failed create, failed wait and busy paths. The lease-refusal pair proves the local lock is returned on refusal or exception. Deliberate `acquire` refusal overrides still run and native exception-release cases remain selected on Windows. These tests depend on the kernel override living for the guard's acquire and release; the test fixtures keep it in place. Windows does not receive the substitution.
- The two synth modules and cold `soundfile` load under the captured host platform. The helper's scoped monkeypatch restores the simulated platform on normal return and on an import exception. The retained five separate processes and reversed order reconcile by node ID. Fresh instrumented runs confirmed all five in independent processes and the five in reversed order, with no preloaded synth module or `soundfile` at the first call. Python keeps successful module imports in its standard cache. Platform-dependent import state is initialized as on the host. The instrumented tests refused real upstream imports, verified removal of fake engines after each case, and observed an empty restored Kokoro pipeline cache. The explicit cached-pipeline refusal uses its own temporary cache and first-load flag. The fake-engine calls proved local path dispatch. No real loader or synthesis ran.
- The loopback server is plain HTTP. `PlainHttpOnly` replaces only the HTTPS handler's construction and fails an HTTPS request before connection. Existing URL consent, pinned bytes, hash, transferred-byte and file-write checks still exercise production. The change applies on Windows too.
- The Windows path arithmetic helper uses the production function's code, globals and positional defaults, replacing only its `os` binding with `ntpath` and its separator. The production function has no closure or keyword-only defaults. Eleven length rows keep exact total, separator and component limits. Six depth rows retain the exact transitions and the adjacent wide-character rows drive host separators and UTF-16 units. Windows' real registry readings and long-path probes have separate coverage.
- Venv repair uses the actual host layout and preflight; only `_replace_retrying` sees the Windows timing policy. The injected aside refusal reaches replacement of the intended parent and stops before building. Carry refusals reach movement of the held child; transient 5/32 retry, persistent refusal stays bounded and 1392 stops immediately. Preservation, return on the next run, and rollback controls remain discriminating. Native hold-and-move cases remain required.
- `C:\Audiobook-Creation-Tool` is 26 UTF-16 units, within the default OmniVoice limit of 84. The depth helper sends explicit folder strings through the real rule. Its fixture defaults the registry answer off even for explicit folders whose caller omits `long_paths`; the too-deep test supplies explicit flags and overrides registry answers for its implicit cases. The read-only registry tests live outside that fixture. `link_folder` uses a real Windows junction or a native POSIX symlink, both rejected as links by the real product path rule. The set-aside test preserves the old environment and lets the proved replacement stand. The PATH control keeps a host system entry while excluding the unrelated app and Qwen3 environment paths.

### Mutation reconciliation

All nine old/new fragments reproduce the recorded mutated SHA-256 hashes from the committed source. Every restoration hash and Git blob matches. Retained JUnit identifies the failing assertions and controls.

| Mutation | Result and interpretation |
|---|---|
| M1 simulated platform import | 1/1 fails in cold native-library discovery with the helper removed. |
| M2 Qwen3 file lock | 3/5 fail: busy, lock read and install/repair exclusion. The in-process installer lock independently refuses one case. The spaCy case uses the other lock implementation. |
| M2b engine lease | 2/2 fail: runtime-use refusal and install/repair exclusion. |
| M3 early retirement call | 4/5 fail at outcome or proof-order assertions. The surviving control calls the unchanged retirement guard directly. The injected early call hits that guard and fails the operation, so these results do not establish what unguarded destructive retirement would do. |
| M4 path component | 6/11 fail when a folder uses the expanded limit. Five short paths never reach it. |
| M5 depth boundary | Only the 123 exact boundary row fails, as expected for `<=` changed to `<`. |
| M6 permanent rename refusal | 1/1 fails with six attempts instead of one. |
| M7 foreign Python home | 1/7 fails when the foreign environment becomes ready. Six other identity controls still pass. This mutation addresses configuration home, not a redirected executable with local metadata. |
| M8 lock creation | 2/2 fail. The direct read-only test observes `False` instead of unknown; the Stage 2 sibling detects the changed open flags before its dynamic decision. One behavioural detection and one structural detection. |

### The approved spaCy correction

Implementation `43f1d08` changes only `scripts/tts/optional_setup_acquire.py` and `files/tests/test_optional_setup_acquisition.py`.

`kokoro_env.assess` normally feeds the planning decision through shared environment identity and readiness. A bad home makes the unit damaged, and fresh-plan consent spends authority for its repair before spaCy runs. `uv_runner.check_target` constrains the installation folder and project but formerly accepted the app base or another sibling if selected through the injected path. Reading a valid `pyvenv.cfg` home also leaves the actual terminal target of a POSIX interpreter link unchecked. The existing `RealAcquirer(python=...)` parameter had no production override. The production worker uses the default acquirer. The owner approved unit-level protection as defense in depth for the normal consented lifecycle.

The real initial test fixture uses a pip-less POSIX venv constructed from a separate copy's own verified managed CPython, plus the uv metadata line, and an approved tiny wheel from loopback. Both original full node IDs are unchanged. On Revision 41, the positive control passed with the same fixture and the foreign link with a still-local `pyvenv.cfg` also fetched the wheel and reached the fake uv runner. The portable foreign-home case, the selected base environment, the same-folder alternate executable, the redirected interpreter folder and post-transfer drift also reached fake uv. The failures were the required refusal assertions. The baseline and the previously retained probe show complementary cases: the shared helper rejects the foreign configured home and accepts a valid configured home even when the actual interpreter link now resolves to the other copy.

The unit now asks `engine_env.identity_problem` before any wheel staging or download, and again under Kokoro's runtime-use lock before preparing the offline requirement and invoking uv. It accepts only the canonical Kokoro interpreter argument, checks the interpreter's parent and managed base path for redirected components, rejects linked Windows launchers, and accepts a POSIX interpreter link when its resolved executable is this copy's managed Python. A regular interpreter at the expected location follows the existing local-file convention. The same source contains a point-in-time identity and path check. It does not authenticate executable bytes, provide continuous OS containment or prevent every same-user race. Readiness receipts, download consent, target checks, offline environment, no index, no dependencies, hash, cancellation, version readback and healthy-engine preservation still follow their existing paths.

The positive case verifies a real successful identity check without a readiness receipt, the resolved managed Python, the exact Kokoro `--python` path, all four uv flags, the staged wheel and pinned hash requirement, version readback, verified kept wheel and empty staging on success. The negative case verifies the actual linked target, refusal, zero requests, zero opened acquisition front doors, zero uv commands, no staging or runtime lock and no change to the other copy. Five new portable exception cases cover foreign home, a different environment, an alternate executable in the same directory, a linked interpreter directory and identity drift after transfer. In the drift case the authorized verified wheel remains staged, no requirement or uv launch occurs, and the runtime lock is released. Two further portable tests prove the consented engine repair precedes spaCy and that the already-installed compatible-model unit returns before any effects even if environment identity is bad. That no-op merely observes metadata and makes no readiness claim.

Traced RED recorded six refusal failures and one positive pass in 6.75 seconds. Direct GREEN ran all nine new or updated case outcomes successfully in 7.15 seconds. Removing both unit-level protections left the positive case passing and failed the foreign-link, foreign-home and drift assertions in 5.06 seconds. The mutation was confined to the disposable clone and the exact original bytes were restored. Adjacent controls exercise the runtime lock during uv and its release on success and failed uv, worker refusal, verified kept-wheel reuse, corrupt kept-wheel rejection, compatible and incompatible versions, wrong installed version, repair and pre-venv planning, linked destination refusal and healthy-engine preservation. The old worker-lock test docstring promised no transfer while a worker held the lock. The actual transfer precedes the lock; its old assertions only excluded uv effects. The test now explicitly verifies the staged wheel transfer and refusal to install. Runtime lock order relative to transfer is unchanged.

### Next remediation manifest — 24 exact IDs

Keep the assertions that distinguish refused acquisition, untouched paths, contention and crash recovery. Start each family in a fresh managed disposable test environment and preview exact formal selections. The source paths below identify the code under test and the fixture dependencies. These failures have no demonstrated production defect so far.

#### Executable discovery (9)

Portable path and link contracts. Import the real `tts.qwen3_synth` with the host platform at its cold native-library boundary, then restore the simulated Qwen3 policy for `new_job_dir`, stale cleanup, lock, state, environment and failure publication. The retained trace is `soundfile → ctypes.util → shutil.which → _winapi` under the wrong platform. Use cold and reversed controls and retain the no-write and victim-preservation assertions.

```text
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[cache-worker_environment]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[jobs-new_job_dir]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[runtime-new_job_dir]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[runtime-take_lock]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[runtime-worker_environment]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[runtime-write_state]
files/tests/test_qwen3_setup.py::test_every_runtime_folder_the_app_creates_is_checked_for_links[tmp-worker_environment]
files/tests/test_qwen3_setup.py::test_the_failure_record_replaces_a_planted_link_instead_of_writing_through_it
files/tests/test_qwen3_setup.py::test_the_stale_job_cleanup_never_walks_into_a_linked_jobs_folder
```

#### Installer, repair and cleanup ordering (9)

Portable ordering and preservation with native ownership controls. Audit the synthetic child `_INSTALLER` and the `first_install` / `copy` fixtures against `qwen3_setup.install_environment`, `uv_runner` pinned uv and managed Python identity, `engine_lease` and the current sibling layout. Build the child fixture for its host and supply stand-ins inside the child rather than relying on the parent monkeypatch. Make the child reach the actual lock and prove both orders, killed-holder release and partial sibling recovery. Keep real Windows file and process obligations.

```text
files/tests/test_cleanup_engine_lease.py::test_an_engine_left_half_made_by_a_killed_installer_is_never_removed
files/tests/test_cleanup_engine_lease.py::test_cleanup_first_an_install_refuses_and_nothing_is_created_under_the_parent_being_removed
files/tests/test_cleanup_engine_lease.py::test_install_first_cleanup_leaves_the_environment_and_models_whole_and_still_clears_the_rest
files/tests/test_qwen3_nested_adoption.py::test_an_installer_that_dies_mid_creation_frees_the_repair_and_its_leftover_is_redone
files/tests/test_qwen3_nested_adoption.py::test_install_first_a_repair_refuses_until_the_engine_exists_at_its_final_path
files/tests/test_qwen3_nested_adoption.py::test_install_first_first_run_setup_refuses_the_same_way
files/tests/test_qwen3_nested_adoption.py::test_repair_first_a_new_install_refuses_and_nothing_is_created_under_the_parent_being_replaced[before recovery]
files/tests/test_qwen3_nested_adoption.py::test_repair_first_a_new_install_refuses_and_nothing_is_created_under_the_parent_being_replaced[packages being installed]
files/tests/test_qwen3_nested_adoption.py::test_repair_first_a_new_install_refuses_and_nothing_is_created_under_the_parent_being_replaced[parent set aside]
```

#### Real environment fixture paths (2)

Portable. The nested real pip-less child is built with the host layout but `run_in` asks `venv_layout.interpreter` under simulated Windows, so it tries `Scripts/python.exe`. Select the fixture interpreter from the host layout and retain the real contamination-positive and scrubbed-child checks against `qwen3_runtime.worker_environment`.

```text
files/tests/test_qwen3_environment_layout.py::test_a_pythonhome_override_is_removed_before_a_child_runs
files/tests/test_qwen3_environment_layout.py::test_an_ambient_pythonpath_leaks_the_parent_into_the_child_unless_the_worker_scrubs_it
```

#### OmniVoice junction (1)

Portable link refusal and native Windows junction proof. Follow the real host when creating the disposable link, as the existing layout fixture does. Keep `optional_setup.plan` unverified and unable to offer install, and require the target to stay empty.

```text
files/tests/test_omnivoice_setup.py::test_links_make_it_unverified_and_nothing_is_written_through_them
```

#### Cross-process installer and Job Object (1)

Split only the execution evidence as needed. `hold_in_another_process` reaches the Windows `qwen3_process` spawn under the global Windows answer and fails at `ctypes.WinDLL`. Windows must keep the real Job Object, child containment and held-lock/crash-release checks. A Mac portable counterpart can use owned host subprocess containment and actual file contention. A fake kernel success would not establish crash release.

```text
files/tests/test_qwen3_setup.py::test_an_install_in_another_process_of_this_copy_blocks_us_and_a_crash_never_leaves_it_stale
```

#### Pre-venv byte estimate (1)

Portable planner and platform-specific byte pin. `optional_setup.estimate` and `engine_env.locked_artifacts` choose the host OmniVoice lock rows. Test each platform explicitly against reviewed byte totals, retaining the manifest upper bound, no proof, no process, and unit and text checks. The retained Mac result is different from the Windows total pinned by this fixture.

```text
files/tests/test_omnivoice_setup.py::test_the_pre_venv_estimate_is_the_manifest_upper_bound_and_proves_nothing
```

#### PATH split (1)

Portable `qwen3_runtime.worker_environment` contract. A drive-letter entry under POSIX `os.pathsep` is split at the colon. Use a real host system entry and preserve positions and dropped venv/Conda/override assertions, with the Windows drive path still tested natively.

```text
files/tests/test_qwen3_nested_adoption.py::test_the_worker_environment_drops_steering_variables_and_other_environments_but_keeps_system_paths
```

### HOME-PC follow-up — NOT RUN

Preview this exact selection via repeated `--test` arguments with `--mode focused --plan` in the HOME-PC development checkout at the Revision 42 records candidate. Then run the same routine selection and read back with `--status --require-current`. The macOS classifier preview resolved 16 requested modules and 17 ordinary selectors including the boundary guard, with no effects, gaps, guarded stages or withheld entries. That preview does not establish the Windows outcomes.

```text
files/tests/test_qwen3_runtime.py
files/tests/test_qwen3_setup.py
files/tests/test_optional_setup_acquisition.py
files/tests/test_long_paths.py
files/tests/test_venv_recovery.py
files/tests/test_omnivoice_layout.py
files/tests/test_omnivoice_setup.py
files/tests/test_optional_tts_setup.py
files/tests/test_omnivoice_reference.py
files/tests/test_qwen3_lifecycle_locks.py
files/tests/test_cleanup_engine_lease.py
files/tests/test_qwen3_nested_adoption.py
files/tests/test_qwen3_environment_layout.py
files/tests/test_kokoro_env.py
files/tests/test_spacy_restore.py
files/tests/test_engine_env.py
```

- The original nine cover the actual Windows byte locks, mutex contention / crash / exception release, the plain-HTTP opener and changed OmniVoice depth fixture, real junctions, read-only registry and long-path probes, and native held-handle rename and carry controls. Native execution needs those mechanisms active on the real OS. Elevation and registry changes are outside this run.
- `test_qwen3_lifecycle_locks.py`, `test_cleanup_engine_lease.py`, `test_qwen3_nested_adoption.py` and `test_qwen3_environment_layout.py` check shared lock, cleanup and recovery ordering, cross-process crash release, real-junction refusal, and real environment layout and scrubbed subprocesses. Some use the same loopback opener or sandbox. Exercise the 24 listed nodes on their native Windows paths as applicable. A Windows pass does not close the Mac fixture debt.
- `test_kokoro_env.py`, `test_engine_env.py` and `test_spacy_restore.py` check the reused environment identity, managed build and receipt, repair and lock lifecycle, destination containment, and the separate offline kept-wheel restore entry point. The acquisition module exercises the new unit guard with native Windows paths, including the real junction directing the interpreter folder and the exact fake uv interpreter argument.
- The optional TTS setup comparison is 252 nodes against Revision 40, with 178 passes and 74 approved skips on that account: 54 interpreter links, 18 POSIX group cases and two permissions-dependent link cases. For the acquisition module compare the prior 76 IDs with the 83 current IDs. The two unchanged POSIX spaCy IDs still consume two existing interpreter-link skips. The seven added IDs are expected to run on Windows. The OmniVoice reference POSIX-`fcntl` test uses its one existing skip. Other account-dependent symlink cases retain only their existing policy reasons. Windows-native junction, mutex, Job Object and held-handle controls must be represented by actual outcomes. Require no new skip rule, clean owned-process retirement, and report count and reason changes by node.

### Local verification and remaining obligations

The approved disposable, LF, no-hardlinks clone used APFS copies of the pinned local stores. The uv 0.13.10, PBS CPython 3.12.15 build 20261009 and stage-0 kept-wheel archive hashes match the pins. Stage 0 and the offline base bootstrap ran with outbound IP denied. The routine evidence used clone pytest 9.1.1, Tk 9.0.4 and the existing loopback fixtures, with outbound access otherwise denied. Setup took 2 seconds for Stage 0 and 9 seconds for the dev profile and headless setup. Venv health passed. The clone and its temporary directory are owned by this review. The primary legacy environment was kept out of verification. The original and new evidence remain local. Capabilities used were the shell, Git, ripgrep, macOS sandbox and APFS copy, Python, pytest, uv from the local store, and the public verification gate. Installed capability names were inspected. No external agent, plugin, skill or MCP server ran this work.

Final focused verification includes the entire acquisition module, the rest of the historical focused selection, the kept-wheel restore suite, coverage inventory controls, and named pre-venv, consent and engine-lease controls. Final focused and quick results and exact-current readbacks follow the records commit and are reported separately with the candidate identity. Independent review of this new production correction and its HOME-PC follow-up remain due.

Phase 9B-1 remains closed. Phase 9B-2 and 9A-07 retain Windows source and inert acceptance, and 9A-05 retains native macOS routine closure. Both Windows scenarios and macOS heavyweight admission remain **BLOCKED**, and Windows production admission remains uninitialized. Outstanding work includes the 24 Mac fixture cases, 17 M4B continuous-route real-media proofs, native first-run force quit, 9A-04, A5-M, deferred AppContainer feasibility and Windows offline-boundary integration and B2. Portable Zig is approved for the deferred experiment only. The evidence contracts remain `act-admission/2`, `fresh-windows/4`, `optional-engines/4` and `optional-engines-assets/1`. Native qualification and real full verification remain **NOT RUN**. Return to planning.

## Phase 9 macOS routine fixture completion and independent spaCy review (Revision 43)

**Codex's spaCy correction (`43f1d08`) is independently accepted at macOS routine scope. All 24 residual cases pass after test-only corrections (`88f8904`).** The identified routine fixture campaign is complete at macOS implementation scope. It awaits Codex's independent review of `88f8904` and the consolidated HOME-PC regression below. **9A-03 remains OPEN** for the 17 M4B continuous-route real-media proofs and the native first-run force-quit test. Phase 9B-1 stays CLOSED. Phase 9B-2 and 9A-07 keep their Windows source and inert acceptance, and 9A-05 its native macOS routine closure. Both named Windows scenarios and macOS heavyweight admission remain **BLOCKED**. Windows production admission remains uninitialized. Native qualification and real full verification remain **NOT RUN**. The evidence contracts are unchanged.

**Candidate and environment.** HOME-MacOS, primary checkout, `0.8.2` at the expected `f8d1b52c6de7f84d52cf138b34e76507b6586f16` (tree `4cc16cbeda18c688c040b3f23ae3110bc1d7bc6d`). The owner's nine deletions and four untracked entries were left unstaged. The approved offline method (`mkclone.sh`, recovered from p9m, p9f and p9r42) made a new LF, `--no-hardlinks` clone under the ignored `files/dev-work/p9r43/`. The verified stores were APFS-cloned with `cp -c`, and their archive hashes equal the pins: uv 0.13.10, PBS CPython 3.12.15 (20261009), the spaCy wheel and the uv cache. Stage 0 and setup ran with outbound IP denied (3 s and 8 s), and `--venv-check` reported healthy. Routine runs used the clone's managed CPython, pytest 9.1.1 and a loopback-only sandbox profile. The legacy primary environment was not used or repaired.

### Independent verdict on `43f1d08`

**ACCEPTED at macOS routine scope.** The correction preserves the owner's Option B. `_spacy_python` asks `engine_env.identity_problem` without a readiness receipt. It accepts only the canonical `kokoro_env.python` path, which is the one uv receives. It refuses a linked interpreter folder or managed-Python path (`unsafe_component`), and a Windows launcher that is a link. It accepts a POSIX link only when its fully resolved target is this copy's resolved managed Python. The unit calls it before any staging or transfer and again under Kokoro's runtime-use lock, before the requirement is written and uv is started. The lock is released in `finally`. Exact uv flags, the hash-pinned local requirement and the version read-back are unchanged and still asserted.

Independent controls ran outside the regression tests. A Kokoro environment was built by the real pinned uv with production's `venv_command`, offline, in a separate disposable root, producing uv's absolute `bin/python` link. Fifteen of 15 cases behaved as expected (`p9r43/ev/spacy-controls.log`):

- **Accepted:** the real layout without a receipt; the explicit canonical argument; a link through this root's own minor-version link; a relative in-environment chain ending at the managed Python; the simulated Windows regular launcher.
- **Refused:** an explicit alias of the canonical path; another copy's identical Python with a still-local `pyvenv.cfg`; dangling and looping links; a `bin` folder redirected outside; the managed versioned folder redirected to another copy; a foreign configured home; a simulated Windows launcher that is a link.

The redirected managed folder passes `identity_problem` (`''`), so the unit's own base-path check is the only guard there. One clone-only mutation removed the under-lock re-check and failed only `[after-transfer]` (1 of 7 targeted cases); the source was restored by hash. The whole acquisition module passed (83 of 83).

Limits stated by the correction stand and are not expanded. It is point-in-time validation, not continuous protection, so uv's own later resolution of the link is not re-proved. A regular file at the expected interpreter location is accepted without byte authentication (control R1). The compatible already-installed model returns before identity is consulted, as a metadata-only no-op. An authorized wheel transfer can still precede a worker-lock refusal. **No material defect was found, and no production change was made.**

### The 24 cases

Every case failed cold at `f8d1b52`. The nine discovery cases pass in mixed order only after another module has imported `soundfile` (`p9r43/ev/red24.log`, `red-qwen3setup10-cold.log`). No production defect was found. Node identities are unchanged.

| Family | Cases | Cause at the original fixture | Correction (tests only) | Result and control |
|---|---:|---|---|---|
| A. Executable discovery | 9 | Cold `tts.qwen3_synth` import under the sandbox's `win32` loaded `soundfile`, reaching `shutil.which`'s Windows branch (`_winapi`) | `qwen3_synth_as_the_app_imports_it()` imports under the captured host platform, as `imported_as_on_this_host` does for the other synths; policy answers `win32` again for the code under test | 9/9 in separate cold processes and 9/9 reversed. An import observer required no preloaded `soundfile`/`qwen3_synth`, native import on `darwin`, `win32` during each call, and no engine import |
| B. Installer, repair and cleanup ordering | 9 | The fresh child installer ran as real `darwin` against a copy the sandbox built Windows-shaped, so `_uv_preconditions` refused before any lock | `_installer_argv` passes the parent's platform answer. Only when it differs from the child's own does the child supply, inside itself, the sandbox's reviewed `msvcrt` stand-in (host `flock`) and machine-guard host answer. On Windows nothing is supplied | 9/9. A child-lock no-op mutation failed 7 of 9 on the ordering assertions. The two killed-holder cases instead proved, from a separate process, `setup.lock` and `inference.lock` held while the `die` child paused, then `os._exit(3)` and all locks free |
| C. Environment fixture paths | 2 | `run_in` and `site_packages` asked the platform under the sandbox and looked for `Scripts/python.exe` in host-built venvs | `host_interpreter()` asks `venv_layout.interpreter` under the host platform. `site_packages` uses the captured host platform | 2/2 against real `bin/python` children while the worker environment answers `win32`. The contaminated `PYTHONPATH` child imports the parent marker, and the scrubbed child fails with `No module named 'parent_only_marker'`. `PYTHONHOME` contamination breaks the child (`encodings`) |
| D. OmniVoice link | 1 | A `sys.platform` branch inside the sandbox called `_winapi.CreateJunction` | The reviewed `link_folder` (moved verbatim to `test_omnivoice_setup.py`, re-imported by `test_omnivoice_layout.py` to avoid a circular import) makes a real junction on Windows and a symbolic link elsewhere; `is_link` asserted | 1/1: unverified, no install offered, target untouched |
| E. Cross-process crash release | 1 | `hold_in_another_process` reached `qwen3_process.spawn`'s Job Object branch under the sandbox (`ctypes.WinDLL`) | The holder is started and ended under the host platform: a Job Object on Windows (unchanged) and an owned POSIX process group elsewhere. The lock is not answered | 1/1. The holder had no job and a recorded start time, was killed with `-9`, and its group was confirmed gone. Holder without lock: `DID NOT RAISE`. Holder never killed: `lock_is_free()` false, then the owned holder was cleaned up |
| F. Pre-venv estimate | 1 | Only the Windows total was pinned; a Mac host read its own lock rows | Asked as `win32` and as `darwin` (`ov._system`, `_machine` arm64) against the reviewed lock totals (3,663,315,198 / 246,737,206 plus the 3,267,467,171-byte model), including disk, temp, shown text (6.9 GB / 3.5 GB), unverified readiness, upper bound and a `Popen` guard | 1/1 |
| G. PATH split | 1 | A drive-letter entry is cut at the colon by POSIX `os.pathsep` | The system entry is `/usr/bin` off Windows; Windows keeps `C:\Windows\System32` | 1/1. Positions and every removal assertion unchanged |

**Affected consumers.** One cold process per whole module covered the six changed modules, plus `test_cleanup_engine_lease.py`, `test_omnivoice_reference.py`, `test_optional_setup_acquisition.py` and `test_qwen3_lifecycle_locks.py`. They yielded 666 exact IDs, 0 failures and every skip unchanged. Compared by ID with the Revision 41 census after-state (`p9r42/ev/census-reconciled.tsv`), the 24 manifest IDs went fail→pass and nothing went pass→fail. Apart from Revision 42's seven new acquisition IDs and its two corrected spaCy IDs, no ID was gained or lost. A first `test_omnivoice_layout.py` run used a basetemp containing "omnivoice" and hit the known Revision 41 harness artifact. The neutral rerun passed 84 with 4 skips.

### Consolidated HOME-PC follow-up — NOT RUN (Revisions 41–43)

Revision 43 changes only contracts already inside the Revision 42 manifest, so no selector is added. Run this one focused selection in the HOME-PC development checkout at the Revision 43 records commit. Preview it there with `--mode focused --plan`, run it and read back with `--status --require-current`. The identical macOS preview resolved COMPLETE: 16 requested modules and 17 ordinary selectors with the guard, with no effects, withheld entries, obligations, gaps, guarded stages or journeys.

```text
files/tests/test_qwen3_runtime.py
files/tests/test_qwen3_setup.py
files/tests/test_optional_setup_acquisition.py
files/tests/test_long_paths.py
files/tests/test_venv_recovery.py
files/tests/test_omnivoice_layout.py
files/tests/test_omnivoice_setup.py
files/tests/test_optional_tts_setup.py
files/tests/test_omnivoice_reference.py
files/tests/test_qwen3_lifecycle_locks.py
files/tests/test_cleanup_engine_lease.py
files/tests/test_qwen3_nested_adoption.py
files/tests/test_qwen3_environment_layout.py
files/tests/test_kokoro_env.py
files/tests/test_spacy_restore.py
files/tests/test_engine_env.py
```

- **Revision 41 native obligations.** Real `msvcrt` byte locks, the `Global\` mutex and its steered refusals, the plain-HTTP opener, the changed OmniVoice depth fixture, real junctions, read-only registry and long-path probes, and the held-handle rename and carry controls.
- **Revision 42 native obligations.** The spaCy unit guard on Windows paths, including the real junction redirecting the interpreter folder. Acquisition has 83 IDs against the prior 76. The seven new IDs run, and the two POSIX spaCy IDs keep their existing interpreter-link skips.
- **Revision 43, Windows outcome expected unchanged** (each change resolves to its earlier native path):
  - The `qwen3_synth` import happens under `win32`, as before.
  - The child installer's policy equals its own platform, so it gets the real `msvcrt` and mutex and no stand-in.
  - The fixture interpreter is `Scripts/python.exe`.
  - `link_folder` makes a real junction.
  - The holder runs in a real Job Object.
  - The PATH control keeps its drive letter.
- **Revision 43, Windows behavior changed.** `test_the_pre_venv_estimate_is_the_manifest_upper_bound_and_proves_nothing` now also asks the Mac lock rows from the real OmniVoice `uv.lock` under a `Popen` guard. It is expected to pass. A `Popen` failure there would be new evidence about Windows planning, not a fixture defect to waive.
- **Comparison.** `test_optional_tts_setup.py` against Revision 40 (252 nodes, 178 passed, 74 approved skips: 54 interpreter-link, 18 POSIX group, 2 permissions-dependent link). Other modules against their accepted Windows baseline by ID and reason. Require no new skip rule, actual outcomes for every Windows-native junction, mutex, Job Object, rename and managed-interpreter control, clean owned-process retirement, and an exact-current readback. Report count and reason changes by node.

### Release-critical path

| Class | Remaining work | Assessment |
|---|---|---|
| A. Routine implementation and independent review | Codex's independent review of `88f8904` plus the HOME-PC selection above | One consolidated HOME-PC assignment closes the Revision 41–43 routine chain. Only then is 9A-03's routine-fixture part fully accepted. |
| A | 9A-04 No-only consent investigation | Open. Native evidence comes first, then a bounded correction and review only if the clipping is confirmed. It needs owner desktop authorization (E). |
| A | Phase 9C comprehensive independent review | Required by the plan before readiness. Run it once on a frozen candidate after the routine chain is accepted. It should reuse the accepted dispositions rather than re-audit them, re-verify only what changed since, and add the final `agent-review.md`. |
| B. Native feasibility prerequisites | A5-M machine-common admission location, inert implementation and native proof | The owner chooses the location and model first (E). Without it, macOS heavyweight admission, macOS real full verification and M4B build qualification cannot start. |
| B | Windows offline-boundary integration and B2; deferred AppContainer feasibility | AppContainer waits for an isolated network peer, and B2 and the boundary lifecycle are owed. Together they block both named Windows scenarios. |
| B | Windows production `--admission-init` | Owner-run, once, at the console. |
| C. Material qualification blockers | Both named Windows scenarios (`fresh-windows/4`, `optional-engines/4`) | BLOCKED on B. No production defect is known. |
| C | macOS heavyweight admission | BLOCKED on A5-M. |
| C | 17 M4B continuous-route proofs | A qualification obligation, not a defect. Production keeps the seeking route for the unqualified pinned Riedl 9.0.1 build, and that control passes. Closing it needs scaling build qualification (heavyweight, behind A5-M) or an owner release-scope decision (E). |
| D. Final acceptance and archive checks | Real full verification on both platforms, admitted (`act-admission/2`); the native acceptance matrix, including the first-run force-quit desktop test; the six-voice protected readings; deterministic candidate archives (build twice, hash, member and extraction checks); `agent-review.md` and the release-history record; plan retirement | Mandatory. Routine focused evidence cannot replace any of it. Small later defects use incremental requalification of affected stages. |
| E. Owner-only decisions | A5-M location and single-UID model; desktop authorization on HOME-MacOS (9A-04 and force-quit together); each heavyweight run's `ADMIT`; whether to keep M4B continuous-route qualification in v0.8.2 scope or accept the seeking-route limitation; AppContainer timing versus another approved offline boundary; final merge | Any scope change needs an explicit owner decision. None is proposed as already made. |
| F. Permitted deferrals | The Phase 9A accepted limitations (long paths disabled and standard-user operation UNVERIFIED); the subject-to-review observations (Mac launcher early return, Windows non-ASCII bytecode); the stale `dist/SHA256SUMS.txt`; the owner's uncommitted housekeeping entries | Not release-blocking unless material evidence reopens them. |

**Reusable evidence.** The independently accepted routine dispositions (Revisions 38–42, and 43 once reviewed) and the Phase 9B-1 and 9B-2 source and inert acceptances stand under `act-admission/2`, `fresh-windows/4`, `optional-engines/4` and `optional-engines-assets/1`. Earlier contract versions stay ineligible. Candidate-bound heavyweight results are valid only for the exact candidate they name. No historical suite or completed phase needs repeating. Final full scope must be executed on the final candidate or recorded as an explicit owner-accepted limitation.

**Combining without weakening review:**

1. One HOME-PC Codex assignment: review `88f8904` and run the 16-module regression.
2. One HOME-MacOS owner-authorized desktop session: 9A-04, then the force-quit test, on one disposable copy.
3. One A5-M checkpoint: inert implementation and native proof, then the M4B build qualification under that admission, if kept in scope.
4. One Windows boundary checkpoint (B2, the lifecycle and AppContainer) once the network peer exists.
5. Phase 9C on the frozen candidate, followed by one admitted final full and qualification pass per platform and the archive build.

**Fastest safe personal-use pre-release (read-only recommendation; nothing was built, installed or launched).**

1. After the HOME-PC regression is accepted, package the pushed `0.8.2` tip with `scripts/shared/release.py build` into a separate, explicitly named `--dist` folder, not the protected `dist/`.
2. Extract the macOS ZIP into a new folder outside the development checkout and any v0.8.1 installation, then start it with its `Setup_and_Run` launcher.
3. Begin with the default Kokoro engine and add optional engines through the consented panel.
4. Do not migrate the existing v0.8.1 installation. It stays the fallback, and inputs and outputs are copied in, not shared.
5. Treat the result as an unqualified pre-release. M4B uses the seeking route, consent-dialog placement is unverified, and no qualification claim attaches.

On Windows, follow the same pattern only after the HOME-PC regression. The blocked offline-boundary work concerns qualification evidence, not normal runtime.

### Verification and protection

About 5 minutes of bounded direct routine runs preceded the formal gates: the RED baseline, the cold, reversed and seam controls, the spaCy controls and mutation, and the 10-module consumer census. Clone-only mutations were restored and hash-checked. The formal focused gate (the 16-module selection above) and the quick gate run on this record's commit in the clean clone and are read back with `--status --require-current`. Their IDs are reported outside this commit. A metadata-only snapshot of the protected roots (now including p9f and p9r42) was taken before the work. Its comparison is reported with the gates.

Not done: installation, download, model access, engine loading, synthesis, M4B scaling, desktop or consent dialogs, AppContainer or Zig, admission creation, elevation, network or security changes, release archives and any HOME-PC execution. Capabilities used: the shell, file and search tools, Git, `sandbox-exec`, APFS copy, the clone's Python, pytest, uv from the local store and the public gate. Installed plugins, skills and MCP servers were inspected, but none materially applied, so none was used. No subagent or local model was used, and `files/dev/qwen_worker.py` (named in `.claude/CLAUDE.md`) does not exist. Nothing was installed, enabled or authenticated. Return to planning.

## Phase 9 Windows routine closeout (Revision 44)

**ACCEPTED at the identified cross-platform routine scope.** Codex reviewed the entire `88f8904` diff against the 24
committed residual IDs and exercised all 24 on HOME-PC. Revision 43 touches the expected six test modules. It changes
neither production source nor executable verification or skip policy. The 100 original and 198 additional identified
fixture cases have reached the established implementation and review scope. Finding 9A-03 remains OPEN for the
17 M4B continuous-route proofs and native first-run force quit. Phase 9B-1 remains CLOSED. Phase 9B-2 and 9A-07 retain
Windows source and inert acceptance. 9A-05 remains CLOSED at native macOS routine scope.

### Source disposition and native controls

- The nine Qwen3 discovery cases import the synth with the captured host platform and restore the sandbox policy
  immediately. There is no artificial dependency preload. The production link, write and stale-job paths still
  run, and the planted victim survives.
- The child installer receives the sandbox platform and only uses host stand-ins when it differs from the real
  platform. The native Windows child uses `msvcrt` byte-range locks and the Windows guard. Install-first,
  cleanup-first and repair-first results preserve partial and healthy resources. A separate synthetic same-fixture
  check saw both setup and inference ranges held before `os._exit(3)` and all ranges free afterwards.
- The crash helper's test by itself allows the spawner's fallback. A separate native check of that same helper
  captured all three Job Object members, saw real install-lock contention, confirmed each held process handle
  signaled after owned termination, and reacquired the lock. The Windows suite also passed cross-copy global named
  mutex acquisition, contention and release, real kernel name collision, and steered refusal and failure controls.
- The real child environments still demonstrate `PYTHONPATH` contamination and the scrubbed interpreter's
  isolation, and verify its prefix after removing `PYTHONHOME`. Windows keeps `Scripts/python.exe`,
  `Lib/site-packages` and the `C:\Windows\System32` PATH entry. The worker still drops unrelated environments.
- OmniVoice uses a real junction, checks unverified planning and leaves the target untouched. Windows carried-engine
  recovery after handle release, the read-only registry controls, long-path probes and managed interpreter checks
  passed. The pre-venv test asked both platforms under a process-spawn tripwire. It pinned engine artifacts at
  3,663,315,198 bytes for Windows and 246,737,206 for macOS, plus the shared 3,267,467,171-byte model, with the
  upper-bound, unverified readiness, disk, temporary-space and displayed 6.9 GB / 3.5 GB assertions intact.
- Revision 42's spaCy guard passed all seven new Windows cases. They cover a foreign configured home, wrong
  environment or executable, a real junction redirecting the interpreter directory, drift before uv with lock
  release, consented repair before spaCy, and a compatible metadata-only no-op. The existing native fake-runner
  checks pin the selected interpreter, offline uv flags, local wheel/hash requirement, readback and lock lifecycle.
  The two unchanged POSIX interpreter-link IDs keep their existing Windows skip. This evidence is from synthetic
  acquisitions with a fake uv runner.

### Windows evidence and comparison

HOME-PC fast-forwarded `C:\ACT-Dev` from `316ca209` to `705db6e`. Its dev environment used pinned uv 0.13.10,
managed CPython 3.12.15 and pytest 9.1.1. Existing scratch and the historical process were left in place.
The committed 16-module selection plus the two exact controls below resolved COMPLETE with 18 requested and
19 ordinary selectors including the application-source guard. It had zero effects, gaps, withheld selectors,
guarded stages or journeys. Focused `2026-12-01_133136_focused_63e9` passed **1,179**, with **79** approved skips
and zero failures or errors across **1,258** nodes (203.27 s elapsed, 186.92 s pytest). The final focused and quick
run IDs and public currentness are reported with the final commit.

| Test module or selected node | Collected | Passed | Skipped | Retained Windows baseline suffix |
|---|---:|---:|---:|---|
| qwen3_runtime | 77 | 77 | 0 | 8829 |
| qwen3_setup | 152 | 150 | 2 | ec5f |
| optional_setup_acquisition | 83 | 81 | 2 | 0ee3 |
| long_paths | 120 | 120 | 0 | 071d |
| venv_recovery | 133 | 133 | 0 | 071d |
| omnivoice_layout | 88 | 88 | 0 | 0ee3 |
| omnivoice_setup | 64 | 64 | 0 | 0ee3 |
| optional_tts_setup | 252 | 178 | 74 | 7d2a (Revision 40) |
| omnivoice_reference | 44 | 43 | 1 | 0ee3 |
| qwen3_lifecycle_locks | 39 | 39 | 0 | 2e4c |
| cleanup_engine_lease | 51 | 51 | 0 | 0ee3 |
| qwen3_nested_adoption | 59 | 59 | 0 | 0ee3 |
| qwen3_environment_layout | 39 | 39 | 0 | 0ee3 |
| kokoro_env | 11 | 11 | 0 | 0ee3 |
| spacy_restore | 12 | 12 | 0 | 2e4c (pre-5C) |
| engine_env | 19 | 19 | 0 | 8829 |
| uv_provisioning (one exact node) | 1 | 1 | 0 | 0ee3 |
| macos_p1b_gate (one exact node) | 1 | 1 | 0 | New policy regression |
| application_source_boundary (guard) | 13 | 13 | 0 | 7d2a |

All common IDs matched outcomes and skip reasons. Optional TTS matched all 252 Revision 40 nodes, including the
54 POSIX interpreter-link, 18 POSIX process-group and two account-dependent skips. The only new IDs in the
Revision 40-to-44 source range are the seven acquisition cases and the new policy regression. The retained spaCy
restore probe predates the Phase 5C rewrite (`f47e8b3`). Three IDs match, eight old IDs were retired or reshaped
in that earlier commit, and nine current IDs lack matching prior formal evidence here. All 12 passed now.

### Exact Darwin rule and native confirmation due

Both Windows recovery controls still invoke `uv_runner.clear_stale_scratch` through the real recovery paths and
depend on `work_area.owner_state` using `GetProcessTimes`. On Darwin, ownership remains unverifiable and the
scratch is preserved. ACT72-076 remains open. The owner-approved `work-area-process-creation-time-windows-only`
rule matches the exact reason and exactly the two IDs below with max 2. The policy test passed on Windows using
both policy tables. It accepts either event alone and both together on Darwin. It rejects other modules, parameter
variants, an altered reason and a third event on Darwin, and both events under Windows policy. The targeted RED
`2026-12-01_133033_focused_0119` remains a recorded FAIL. Both original native Windows recovery tests passed.

Claude Code reported that all 24 residual IDs passed on Mac, and that 666 nodes across ten affected consumer modules
had no pass-to-fail regression. The local HOME-MacOS artifacts under `files/dev-work/p9r43/` were unavailable for
independent inspection. The original 16-module gate `2026-12-01_130223_focused_1bee` remains a historical **FAIL**
(1,186 passed, 70 skipped, zero pytest failures, 243.8 s). Its only gate failure was the unapproved work-area skip
for the Qwen3 node below. The later `2026-12-01_130750_focused_d25a` **PASS** (1,186 passed, 69 approved skips,
237.8 s) omitted that node. Quick `2026-12-01_130623_quick_f6e0` was reported **PASS** (6.9 s).

Use one focused selection at the next authorized HOME-MacOS checkpoint. Preview it with `--plan` and read it back
with `--status <run> --require-current`. Expect the two exact skips and a passing policy regression, plus the guard.

```text
files/tests/test_qwen3_setup.py::test_a_killed_installs_partial_downloads_are_cleared_by_the_next_install
files/tests/test_uv_provisioning.py::test_only_the_scratch_of_a_provably_gone_operation_is_cleared
files/tests/test_macos_p1b_gate.py::test_work_area_skips_require_the_exact_node_and_reason_on_darwin
```

### Release handoff

9A-04 native No-only consent investigation comes next with desktop authorization. Then A5-M macOS admission,
Windows offline-boundary feasibility and B2, Phase 9C independent review, admitted native full verification and
qualification on both platforms, deterministic archives and readiness verdict, and explicit owner merge approval.
The 17 M4B proofs remain due unless the owner changes release scope. Both named Windows scenarios and macOS
heavyweight admission remain **BLOCKED**. Windows production admission remains uninitialized. Native
qualification and real full verification remain **NOT RUN**. AppContainer remains deferred. Evidence remains
under `act-admission/2`, `fresh-windows/4`, `optional-engines/4` and `optional-engines-assets/1`.

For later personal use, verify the pushed Revision 44 commit at HEAD before invoking `release.py build --dist`
with a dedicated output directory. The Windows and macOS ZIPs belong in new isolated installations with separate
inputs and outputs. Keep v0.8.1 available as a fallback. The pre-release still carries the open native limits,
including the macOS M4B seeking route and unverified No-only dialog placement.

## Phase 9 macOS Darwin confirmation and native 9A-04 consent investigation (Revision 45)

**The exact Darwin rule is CONFIRMED natively. 9A-04 is NOT REPRODUCED in the tested configuration, so no production
change was made.** Claude Code ran this on HOME-MacOS (arm64, macOS 27.0.1 build 26A434, one Aqua console session)
on 2026-12-01. Local `705db6e` fast-forwarded to the fetched `cd56a97` (tree `a22880a`). The nine owner deletions and
four untracked entries were preserved. The owned offline clone `files/dev-work/p9r45/c` at `cd56a97` was built with the
Revision 43 method in 11 s. It uses APFS clones of the verified uv 0.13.10, PBS CPython 3.12.15, the local uv cache
and the spaCy wheel, and runs every setup step under `sandbox-exec` with outbound IP denied.

### Exact Darwin confirmation

The `--plan` preview of the three Revision 44 nodes was COMPLETE: 3 requested and 4 ordinary selectors including the
application-source guard. It had no effects, guarded stages, withheld selectors or gaps. Focused
`2026-12-01_135456_focused_9a22` **PASS**. It collected 16 nodes: 14 passed (13 boundary-guard nodes and the policy
regression), and the Qwen3 and uv-provisioning recovery nodes skipped with exactly
`a process's creation time is read on Windows only (work_area)`. The `skips` check accepted both under
`work-area-process-creation-time-windows-only` (two of its two events). `--status --require-current` read the run back
as current. The Revision 43 gate `2026-12-01_130223_focused_1bee` remains a historical **FAIL**. ACT72-076 remains an
open, recorded macOS limitation.

### Source reviewed

On the main thread, `bootstrap._ask_download_consent` creates `tkinter.Tk()`, withdraws it and calls
`messagebox.askyesno(CONSENT_TITLE, question, parent=root)`, with `root.destroy()` in a `finally` block. A Tk or display
exception leaves no answer. The console asks only when stdin is a TTY. Only an answer that a person actually gave is cached
in `_DOWNLOAD_ALLOWED`, and both outcomes are logged. Worker threads never create Tk: they ask through `_CONSENT_ASKER` (the
visible `show_repair_dialog` root), or record a No that is not cached when no asker exists. This is the parent arrangement
that `2c46e45` changed for the startup alert. The existing routine controls are the three consent functions in
`test_uv_provisioning.py`.

### Native experiment

The driver and supervisor are ignored scratch tools in `files/dev-work/p9r45/tools/` and are outside the pytest
campaign. The driver is a fresh process on the clone's managed interpreter (Python 3.12.15, Tk 9.0.4, `aqua`) inside
`nonet.sb`; a TEST-NET connect returned EPERM. Its stdin is `/dev/null`, it runs on the main thread, and it starts with
`_DOWNLOAD_ALLOWED` and `_CONSENT_ASKER` both None. It imports the clone's unchanged `bootstrap.py` (SHA-256 `dfea8879…`)
and passes the production offline-cache-miss sentence as the explanation.

Tripwires: an audit hook refuses process creation, network and writes under the clone's environment, runtime and temp
folders, and refusal stubs replace the 21 setup and acquisition entrypoints. A pass-through spy records what the real
`askyesno` returns.

The supervisor owns the driver's process group. It allows 60 s for appearance and reads CoreGraphics geometry for that
exact pid, captures only that window, and permits AXPress of No only on a positively identified element. After that the
watching owner may click No. A hard limit and a reserved cleanup interval end every attempt.

| Attempt | Desktop | Observation | Answer | Outcome |
|---|---|---|---|---|
| 1 | VS Code in a full-screen Space | A 260×368 window existed but never on the active Space. AX listed no windows. | None | Ended by the reserved cleanup at 107 s. The call never returned. This is not decline evidence. |
| 2 | The same, with the owner watching | The same window at (219, 207) stayed `kCGWindowIsOnscreen` false for 225 s, and the owner saw nothing. | None | Ended by the cleanup at 228 s. |
| 3 | The owner left full screen, making the desktop Space current | The dialog was shown 0.4 s after the call, frontmost, with only the transparent Dock overlay above it. | The owner clicked No with the mouse at 6.2 s. | A genuine decline |

In all three attempts no tripwire fired, no file was written, no entrypoint was refused, the clone's metadata diff
was 0/0/0 and its Git status was clean, and the owned group was gone afterwards.

**Attempt 3.** The screen is 1512×982 pt at 2x. The work area is x 0–1512, y 33–905. The dialog occupied x 219–479,
y 207–575, entirely inside the work area. It was not centred (the screen centre is x 756) but was neither clipped nor
behind another window. The retained window image shows the whole question and both No and Yes. Yes is the default,
highlighted button. The withdrawn parent was the unmapped `200x200+34+67`. The spy saw exactly one call, which returned
False after 6.19 s. The function returned the bool `False`, set `_DOWNLOAD_ALLOWED` to False and logged one line,
`  Download declined; nothing was downloaded.`, with no Tk root alive and `_default_root` None.

The second call returned the cached False in 4 µs. The spy count stayed 1, so no prompt was shown, and nothing further
was logged. The driver exited 0. Three facts separate this No from a fallback False: the real `askyesno` returned it,
nothing raised, and stdin was not a TTY. The owner confirmed the mouse click. The supervisor's AX inspection of the
live Tk 9 alert exceeded its 20 s limit without pressing anything. The supervisor stopped on that timeout after its
cleanup and diff had run.

### Disposition

The suspected placement or clipping defect was not reproduced with the managed Tk 9.0.4 runtime on the single built-in
display with the desktop Space current. No production change was made, so no Windows control is due. Planning should
close 9A-04 at native macOS desktop scope after independent review of this record.

The limits: one display, one appearance mode and one observation. The answer came from the owner's mouse click, not
from AX. The startup alert's Phase 8 clipping was not re-tested.

A new observation is also recorded for planning, with no change made. When the launching application occupies a
full-screen Space, the dialog opens unseen on the desktop Space and the main-thread call waits without a timeout.

### Retained boundaries

`test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper` was not
run. It stays for the admitted native qualification. No download, uv sync outside clone preparation, installation,
repair, model access, synthesis, heavyweight or full verification, admission work, elevation or permission change
took place. The existing screen-capture and Accessibility grants of the VS Code host were checked by non-prompting
preflight and used unchanged.

### A5-M recommendation

The read-only metadata shows `/Users` as root:admin `0755` with no ACL and `/Users/Shared` as root:wheel `1777`
(sticky) with no ACL, both on the local APFS Data volume. `/Users/Shared/ACT-Dev` does not exist, and nothing was
created.

Keep the Revision 39 design. The location is `/Users/Shared/ACT-Dev/heavyweight-admission`, for one approved developer
UID and cooperating agents, with a machine-common fixed authority and no elevation. The design uses a descriptor-held
`flock`, durable unresolved-attempt and recovery records, and fails closed when ownership or cleanup cannot be proved.

The remaining owner decision is the same-UID limitation. Option (a) accepts that the developer-owned `ACT-Dev` can be
replaced by that same UID, and detects replacement by checking device and inode through held descriptors. Option (b)
separately authorizes elevated one-time provisioning of a root-owned, non-writable parent. **Option (a) is
recommended.** Same-UID processes are trusted cooperating agents and can already end or edit the work, so a root-owned
parent adds little. The first assignment should be an inert native proof covering two contenders, crash abandonment,
squatting and replacement refusal, descriptor leakage and escaped descendants.

### Verification

The final focused gate (the three Darwin nodes and the three consent controls: 6 requested, 7 ordinary, COMPLETE
plan) and the quick gate run on this record's commit in the clone. Both are read back with `--status
--require-current`, and their IDs are reported outside the commit. Desktop evidence is kept separately under
`files/dev-work/p9r45/ev/consent-before*/` and is not a gate result.

Capabilities used: the shell, file tools, Git, `sandbox-exec`, APFS copy, the clone's Python, pytest and uv from the
local store, the public gate, `osascript` JXA (CoreGraphics window list and System Events AX reads),
`screencapture -l` (owned window only) and owner questions. Installed plugins, skills and MCP servers were inspected,
and none applied. No subagent or local model was used; `files/dev/qwen_worker.py` does not exist.

Next: planning review of 9A-04 closure and the A5-M decision. The 17 M4B proofs, native force quit, A5-M, Windows
offline-boundary work and B2, Phase 9C and admitted native qualification remain. Both Windows scenarios and macOS
heavyweight admission remain **BLOCKED**, Windows production admission remains uninitialized, native qualification
and real full verification remain **NOT RUN**, and AppContainer remains deferred.

## Phase 9 accelerated release closeout and macOS admission (Revision 46)

**Disposition.** The owner moves Windows strict offline qualification infrastructure and its dependent proofs to
v0.9.0. The Windows scenarios stay **BLOCKED**. **9A-04 is independently closed at the tested macOS desktop scope**
and the exact Darwin rule confirmation is complete. **A5-M integration is withheld:** the native authority and
process-crash record primitives work, but the current gate cannot prove complete ownership and cleanup for detached
work on supported paths. **9A-03 remains OPEN** for native force quit and 17 M4B continuous-route proofs. 9A-05,
Phase 9B-1, and the Windows source and inert acceptance of Phase 9B-2 and 9A-07 retain their existing scope. The
298-case fixture campaign retains cross-platform acceptance. Production admission is uninitialized on Windows and
unavailable on macOS. Native qualification and real full verification remain **NOT RUN**.

### Independent Revision 45 review

The consent driver imported the production `shared.bootstrap._ask_download_consent` from the disposable
`cd56a975a6f4a542198de9950780536c03272d0a` Mac clone. The retained bootstrap hash
`dfea8879022d9db08077f51c7a006e037b3b513e73f7193f0b10851ded382ad7` matches the committed blob. Revision 45's
records commit `708bf23` changes only documentation. The clone used PBS Python 3.12.15 and Tk 9.0.4 Aqua with the
main thread, no prior answer or injected asker, and non-TTY stdin. The reviewed supervisor launched the driver in
an owned session under the outbound-denied profile. The external TEST-NET probe returned EPERM. The audit hook,
acquisition/setup refusal stubs, clone snapshots and logs show no tripwire, write, install or download.

The first two IDE-launched attempts were unanswered and ended in cleanup. Attempt 1 has the owned process,
unanswered spy call and empty AX window list. Attempt 2 also retains CoreGraphics bounds and an off-screen
window flag. Attempt 3 was on the desktop Space. CoreGraphics identifies the owned 260×368 pt dialog at (219, 207)
on the single 1512×982 pt screen, inside x 0–1512 and y 33–905. The retained 520×736 px window-only image shows the
whole question and both buttons. Revision 45 records the owner's mouse No. The supervisor issued no AXPress
in that attempt. Its AX inspection timed out after cleanup while the driver exited 0. The pass-through spy recorded
the real dialog's False after 6.19 s, and the application returned bool False, cached it and logged one decline.
The next call returned cached False with one total prompt and one log entry. The temporary Tk root was gone and
the owned group was empty. Retained protected inventories match. These are desktop observations; the gate evidence
below is separate. No new native desktop experiment ran in Revision 46.

**Known Spaces limitation.** The IDE-launched driver showed an unseen consent window while VS Code was full screen,
with the main-thread call waiting for an answer. The evidence is consistent with a Spaces or application-activation
interaction and does not establish its cause. Ordinary Finder double-click through the Terminal launcher was not
exercised under those conditions. The regular first-run setup collects its own permission and windowed repair uses
its visible owner window; the observed hidden-root branch also serves main-thread profile sync and headless repair
when consent is needed. This does not establish an ACT-specific supported-workflow defect. Leave full screen or switch
to the desktop Space to answer the dialog. Carry the observation into Phase 9C. If ordinary candidate launch or
repair reproduces a material failure, isolate the launch and consent context and assess a branch-local activation
or parent correction. The closure does not establish placement across displays, Spaces, scaling modes or launchers.

**Darwin policy accepted.** Independent sealed readback preserves the three PASS records below and the Revision 43
`2026-12-01_130223_focused_1bee` historical FAIL. The in-place Revision 45 readbacks were exact on their originating
clones. Retained copies are historical records outside their original output locations and cannot be promoted to
current evidence. The real policy, JUnit and probe agree on exactly the two events listed in
[Revision 44](#exact-darwin-rule-and-native-confirmation-due), both at
`work-area-process-creation-time-windows-only` with exact reason
`a process's creation time is read on Windows only (work_area)` and ceiling 2. No other skip occurred in either focused
run. ACT72-076 remains open because Darwin still cannot establish the stale work-area owner through that path.

| Sealed run | Candidate | Verdict |
|---|---|---|
| `2026-12-01_135456_focused_9a22` | `cd56a97` | PASS, 16 collected, 14 passed, two approved skips |
| `2026-12-01_141126_focused_a07a` | `708bf23` | PASS, 20 collected, 18 passed, two approved skips |
| `2026-12-01_141140_quick_a430` | `708bf23` | PASS, fixed quick checks, no pytest |

### A5-M native boundary and integration decision

The owner approved `/Users/Shared/ACT-Dev/heavyweight-admission` for one UID and cooperating agents. The proof used
unique owned siblings under `/Users/Shared` on local APFS. The permanent path was absent throughout. No elevation,
ACL change or login session was needed. The root-owned `/Users` (0755) and sticky `/Users/Shared` (1777) had no ACL.
The private fixture directories were developer-owned (0700). Held no-follow descriptors verified the device,
inode, ownership and mode from the trusted parent chain. Sticky behavior was established from native mode and
ownership. Cross-UID enforcement was outside the experiment.

- **Lock and context.** Independent openers with the primary and disposable checkout as their working directories
  shared one directory flock. The contender refused in about 56 ms including process startup. Closing the last
  descriptor allowed reacquisition. An exec with descriptor closing disabled at the subprocess layer still did not
  inherit the close-on-exec authority. A plain fork inherits open descriptors, and a surviving duplicate retains
  the lock. The native outbound-denied context and standard Codex shell both opened the same disposable authority
  and the latter saw it busy. Standard Codex's write sandbox does not authorize writes in `/Users/Shared`;
  restricted contexts must refuse any required operation they cannot perform. Other hosts and IDE/console variants
  were not separately exercised.
- **Refusals.** A pre-existing directory without persisted identity, wrong device/inode/UID claims, wrong mode,
  inaccessible permissions, symlink substitution and a renamed/replaced held directory refused. The mode-000 fixture
  returned EACCES and the held-parent check caught the live rename. The fixture restored only its own directory
  for cleanup. No routine repair can recreate a locked authority.
- **Process-crash records.** The synthetic unresolved record was created exclusively with no-follow before child
  spawn, flushed, and followed by directory sync. After SIGKILL the flock was available to another opener and the
  record still blocked a new attempt. The fixture refused an exclusive duplicate, symlink, oversize, malformed,
  unknown-state and wrong-nonce reads. Once the observer proved actual disposition, it flushed a terminal temp file,
  atomically renamed it and synced the directory. Darwin accepted file fsync/F_FULLFSYNC and directory fsync in
  the probe. These controls show process-crash retention, not physical power-loss behavior.
- **Ownership.** The external observer recorded exact PID/start times, groups and sessions. ACT's existing
  `shared.child_ownership.Owner` cleared a normal grandchild and a tagged `setsid` grandchild after the
  owner died. The deliberately token-free `setsid` control survived. Its record stayed unresolved until the
  observer used the previously captured identity to stop that exact owned process and confirmed its exit.
  A mismatched start time refused a signal; the unrelated harmless bystander survived all tests.
- **Gate RED.** The unchanged POSIX `winproc.run_supervised` reported the same-group survivor and cleaned it.
  For an otherwise equivalent separate session it reported `clean=True` and empty remaining/survivor lists while
  the observed child still ran. The outer observer retired only the identified test child. This is a limitation of
  the existing group supervisor, with no resulting admitted PASS. The full partition's force-quit test launches
  its window in a new session, and the macOS native adapter also opens a new session for its application target.
  Their normal in-process cleanup cannot supply independent disposition if the supervisory process dies between
  launch and registration or before its teardown. The supported launcher can also deliberately detach its GUI.
  `child_guardian` skips unavailable environment observations and Apple binaries whose recorded argument
  information omits the environment. A zero-token result alone cannot prove cleanup. These are concrete
  supported-route accounting gaps even within the approved cooperating-agent trust model.

**Smallest next design for review.** Keep the approved authority. Define the smallest explicit ownership handoff for
the existing macOS gate and intentional native-session launch sites. Use a cooperating pre-effect stage barrier,
identity-checked registrations for intentional detachments, an independent observer with bounded cleanup, and durable
unresolved state on missing registration, observer failure, or uncertain release. Bind the registration and cleanup
facts to the run seal and terminal authority record. Review every supported stage launch path for that contract,
including the native desktop and force-quit routes. Rerun only an inert prototype of these launch/cleanup handoffs
before integrating. If a supported path cannot provide independent accounting, keep that scope blocked and return
the exact route to planning. A group, an environment token or a pytest finalizer alone cannot stand in for
membership and cleanup. No system broker or per-checkout fallback is part of the approved model.

No admission or other executable source changed. `act-admission/2`, `fresh-windows/4`, `optional-engines/4` and
`optional-engines-assets/1` retain their semantics. A future POSIX contract needs explicit authority and process facts,
platform-aware validation at all writers and readers (admission, supervisor, routine context, runstore and evidence
ledger), preserved Windows /2 validation, and refusals for missing or contradictory facts on both platforms.
Never make pre-A5-M POSIX runs eligible. No Windows A5-M regression is triggered by this records-only checkpoint.
If shared code changes later, preview a Windows focused selection of `test_heavyweight_admission.py`, the
`test_9b2_*` admission-contract nodes of `test_verification_gate_contract.py`, that module's
`test_phase_8_gate_routes_an_inert_runners_blocked_verdict`,
`test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification` and
`test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict`, and run quick. Expand the prefix into exact nodes
from the reviewed diff before preview. The portable formal controls exercise existing admission mismatch, expiry,
unresolved cleanup and evidence binding. They establish no new POSIX admission.

**Separate macOS fixture blocker.** The first final focused selection included Windows scenario routing, copied
runner refusal and the terminal-write fault integration tests in `test_verification_gate_contract.py`. Ten
cases failed on macOS. Each sealed inner plan names a Windows scenario and is BLOCKED at platform selection,
so the inner run returns NOT RUN (3) before the targeted route, refusal or write fault. This is a mismatch in
the synthetic contract selection on macOS. No scenario runner started. The production selector and test bytes
match Revision 45. Keep this exact-current focused FAIL and the ten inner records. The separate portable run
does not satisfy these ten cases, including the terminal-write fault integration control. Before a real Mac
full run, review the tests sharing this fixture and give the declared synthetic routes a native test context
while preserving real wrong-platform and copied-runner refusal and the accepted Windows cases. This is a
test-fixture obligation. No new skip, production routing change or runner bypass is established here.

Native logs, inert drivers and final seals are retained under ignored `files/dev-work/p9r46/`. The native proof
used only synthetic records and harmless processes, with no ACT desktop, engine, model, heavyweight or qualification
execution.

### Application-focused release verification manifest

Run on one stabilized clean candidate. Preview every formal selection. Report exact SHA, Git tree, platform,
interpreter/toolchain, scenario or native checklist, outputs, cleanup, sealed evidence and any candidate-bound
qualifications separately. Reuse accepted behavior and native evidence only at its actual scope. Phase 8 native
Windows/macOS records and Phase 6/7 migration and packaging records are starting evidence for targeted verification,
with acceptance and candidate as indicated in [Handoff](../../md-instructions/Handoff.md). Revision 44's
`2026-12-01_133907_focused_36f8` (1,179 passed, 79 approved skips) and the accepted Mac fixture chain cover routine
behavior. Neither supplies exact-candidate runtime qualification.

| Retained requirement | Accepted or reusable evidence | Shortest new verification | Platform | Effect of Windows deferral and current limitation |
|---|---|---|---|---|
| Normal launch, first-run defaults/Skip/Cancel, optional choice and consent | Phase 8 native setup/launch observations and routine controls. Revision 45 No-only | Double-click the final fresh supported distribution. Cover Kokoro default, refusal, all supported choices, license/size and unselected units absent. Reuse first extraction for later checks. | Both | Independent application route. Entire `fresh-windows/4` still BLOCKED, Mac clean-machine proof pending. |
| Managed uv/Python, engine isolation, dependency/model integrity, locks and no unauthorized global installation | Lock pins and receipts, Phase 4–6 native setup/engine evidence, Revision 44 routine acceptance | In the same disposable roots record pinned stage 0, user/dev profile and engine interpreter/receipt/lock identity. Test one targeted package/native-library/model damage at the affected boundary. Check that access stays contained and take a persistent-write census (including Windows registry/PEP 514, global uv/pip and Mac Library paths) with no global installs. | Both | Normal integrity and consent can execute. Defer the exact six-voice boundary-sealed before/after readings and offline-only no-egress claim. |
| Migration, relocation, setup/repair, verified cache reuse and honest incomplete-cache refusal | Phase 6 native migration/repair and Revision 44 cache/lease fixture evidence | Use one disposable v0.8.1 seed and two controlled cache states. Verify prefs/assets/outputs, move through a spaces/Unicode path, remove root and one engine env, repair only the target, retain free-space/path/permission refusal evidence and side effects. A complete verified cache reuses local content. In a deliberately incomplete cache decline acquisition and confirm no readiness/partial success, then recover with separately granted consent. | Both | Supported launch/repair demonstrates application-level behavior. Windows A repair, B scoped-stop/retry and C ordered cache-miss/refusal/recovery under OS denial are deferred. Proxy/settings/manual network isolation give no equivalent proof. |
| Supported engines, consented acquisition, audiobook and chapters | Routine panel/worker/source controls and Phase 8 samples and timings (historical candidates) | Same candidate through TTS panel: Kokoro default on both, supported Chatterbox Turbo and OmniVoice on both, Qwen3 preset and clone on Windows, Edge with its authorized network. Use small representative multi-chapter input and supported voices/settings; record worker/accelerator, decoded audio, chapter boundaries, atomic publication, Pause/Cancel/Retry and listening. Do optional acquisition once per needed unit with consent. | Both, supported engines only | Functional smoke and owner listening independent. Six strict offline samples, their full protected readings and scenario PASS deferred; OmniVoice is outside that Windows six-voice recipe. |
| Ownership, interrupted/canceled or competing launch, preservation and atomic output | 9B-1/9A-02 Windows ownership scope and accepted routine Mac controls | Final full native journeys for orderly/forced shutdown, concurrency, lock/repair interruption and existing output safety. In the admitted Mac full pytest stage require the exact first-run force-quit node to execute. Confirm the owned processes ended and unrelated/previous outputs survived. | Both | Independent of Windows offline boundary. Mac currently BLOCKED on A5-M; Windows production initialization and actual runs pending. |
| Non-TTS panels, conversion and M4B | Accepted routine coverage and Phase 8 native smoke; current Mac seeking fallback control | Use full gate's actual media journeys with short disposable inputs for MP3 Tool, M4B Converter, M4B Maker, Metadata Editor and Cover Resizer. Verify audio decode, chapter/tag/cover output and safe cancellation/overwrite. Cover the Mac pinned build and the 17 continuous-route nodes below. | Both | Independent of Windows boundary. Mac build qualification requires an approved native measurement path and A5-M. |
| Deterministic official archives and GitHub source ZIP | Phase 7 builder/extraction behavior and source contracts | Final pair from one frozen commit, two independent same-toolchain builds, identical hashes/members/modes, extraction and double-click per platform, official and source ZIP with no reliance on Git/system Python/system uv. Check version/locks/assets, quarantine/MOTW instructions and exclusion of private/development/runtime files. | Both | Independent packager and user launch. Archive binding within `fresh-windows/4` remains deferred; source and official archive checks remain required. |

**Gate semantics.** `helpers/execution_plan.full_plan` runs the whole release partition and lists platform-specific
named scenarios as separate obligations. `verify.py` records them as pending in the full result. A separately invoked
qualification records its own BLOCKED scenario check or verdict, which satisfies nothing. A BLOCKED mandatory native
journey or other required in-full stage prevents that full PASS; it cannot be omitted. A full partition PASS by itself
does not satisfy a separate scenario or make the release ready. `--mode qualification --journey` is plan-only, and
focused mode declines direct heavyweight selection. The smallest current route is one complete admitted full per
platform, one run of each still-required runnable named scenario, and the signed application-specific residuals
through the normal launchers/tools. Keep those manual observations distinct from scenario evidence. No bypass via
`fresh_copy.py`, `panel_run.py` or the recipes' internal functions.

**HOME-MacOS order.**

1. Review the POSIX ownership handoff and evidence design, run the finite inert controls, and independently accept A5-M
   before owner-run `verify.py --admission-init`. Confirm native tool/desktop prerequisites without granting new system
   permissions implicitly. Resolve the synthetic Windows-scenario fixture issue above before the Mac full run. Resolve the Riedl 9.0.1 pair's continuous-route qualification before the first full when
   practicable. `m4b-scaling` is Windows-registered and its current measurement driver is Windows Job-based. Return
   to planning for the smallest Darwin build-specific equivalent with pinned fixture/reference digests, the existing
   scale budgets and measured ownership, safe interruption and output preservation. Independently accept those results
   before changing the qualified-build registry. The existing seeking fallback is valid. It does not close these proofs.
2. On the frozen candidate preview `verify.py --mode full --platform macos --plan`, then run it once with the owner
   authorizing its displayed scope at the console. Require the native acceptance matrix and
   `test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper`,
   the real Kokoro tests where applicable, and `test_omnivoice_phase1.py::test_real_clone_proof` where required.
   Reconcile all 17 prior `test_m4b_continuous.py` setup-error IDs against observed execution and PASS. If a later
   build-registration correction alone requires an affected rerun, use the exact focused node selection
   below and the existing reconciliation rules. Preserve any earlier failed stage.
3. Group the remaining native work into one desktop assignment. Preview and owner-authorize the named
   `macos-native-dialogs`, `macos-visual` and `macos-kx10` scenarios separately where the applicable exact-candidate
   evidence remains owed. Follow the signed `fresh-macos` procedure on REAL CLEAN Apple Silicon for the final
   archive. HOME-MacOS can perform the developer Mac checks but cannot supply that evidence class. Complete the
   engine and media residuals above on disposable copies and retain owner listening, visual decisions and
   candidate-named manual journey records.

The exact Mac continuous-route IDs are below. Use these node suffixes after `files/tests/test_m4b_continuous.py::`
for an affected focused rerun where eligible.

```text
test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[overlap]
test_ffmpeg_selects_by_the_half_up_rule_at_ties_and_neighbours_overlap_or_gap[gap]
test_the_packet_scan_proves_a_real_book_and_its_total
test_both_routes_write_the_same_bytes_in_every_metadata_mode[preserve]
test_both_routes_write_the_same_bytes_in_every_metadata_mode[replace]
test_both_routes_write_the_same_bytes_in_every_metadata_mode[strip]
test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[noelst]
test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[mono22k]
test_both_routes_write_the_same_bytes_for_each_qualified_stream_shape[s48k]
test_a_rate_lame_does_not_take_keeps_the_seeking_route
test_two_copies_of_one_book_get_numbered_folders_on_the_continuous_route
test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[decoder]
test_a_killed_process_fails_its_book_and_retry_repeats_it_exactly[encoder]
test_cancel_during_a_late_chapter_reaps_both_processes_and_keeps_the_finished_book
test_pause_between_chapters_then_resume_gives_the_same_bytes
test_an_occupied_destination_fails_the_book_and_foreign_files_are_left_alone
test_a_book_whose_audio_is_damaged_fails_on_the_continuous_route_without_publishing
```

**HOME-PC order.**

1. Owner initializes existing Windows admission at the D-1 console with `verify.py --admission-init`. No Windows
   code regression is owed from Revision 46. If later shared A5-M work changes the Windows admission path, run the
   focused regression above before native work. Reuse Revision 44 and Phase 9B-2 accepted scope.
2. Preview `verify.py --mode full --platform windows --plan`, then run the complete partition once with owner
   confirmation. Use its native journeys for Windows process/output, real media and setup choice coverage.
   Preview and owner-authorize `verify.py --mode qualification --scenario edge-low-memory --network online-edge`
   and `verify.py --mode qualification --scenario m4b-scaling` for still-owed candidate-bound Windows scenario
   evidence. Preserve their declared toolchain and budget prerequisites.
3. In the same assignment use the real Windows launchers and panels for the application-matrix residuals
   above, including consented clean setup and recovery, cache refusal, migration, relocation, supported
   Kokoro/Chatterbox/Qwen3/OmniVoice and all tools. Retain candidate and process/output observations with the
   actual tested coverage and owner listening. Record `fresh-windows/4` and `optional-engines/4` as BLOCKED,
   with strict evidence deferred to v0.9.0. Running them merely to repeat the same refusal is unnecessary.
   The Windows offline protections stay in force.

**Phase 9C and merge.** Use one independent review of the stabilized candidate and its actual evidence, with a
material-change diff from accepted checkpoints. Close or return release-critical failures. Prepare the final
deterministic archives early enough to run exact archive extraction and REAL CLEAN acceptance, subject to a
separate authorized assignment. Reconcile checks, approvals, archive hashes, deferred scenarios, manual owner
evidence and eligible reruns in `agent-review.md` and the release-history record. The plan's release-readiness
criteria allow the explicitly deferred Windows qualification limitation. A consumer requiring both named scenario
PASSes can expect no complete qualification PASS in v0.8.2. Any request for an automated release verdict with that
scope would need a separately reviewed release-scope contract in planning. The present gate is unchanged. Owner
decisions still include native run authorizations, the REAL CLEAN machine, subjective listening and visual
sign-off, and explicit fast-forward or other approved merge into `master`. An M4B fallback-only release requires
a separate scope decision. Tag and publication require separate authorization.

## Phase 9 macOS A5-M ownership handoff and synthetic routing (Revision 47; Claude Code, 2026-12-01; for Codex's independent review)

**Disposition.** The A5-M native ownership prototype **passed** and A5-M is **integrated, agent-verified and awaiting
independent review**. Production macOS admission is **not initialized** and nothing here authorizes it. The ten Revision 46
synthetic fixture cases reach their intended assertions and pass. The same fixture defect affected the whole synthetic
qualification family in `test_verification_gate_contract.py` on macOS (66 failed and 26 errors at `ff478a3`). The same
correction makes all 94 nodes pass. 9A-03 stays OPEN (native force quit and the 17 M4B proofs). Both Windows scenarios
stay BLOCKED. The v0.9.0 deferral is unchanged. Native qualification and real full verification remain **NOT RUN**.

### Revision 46 false clean, reproduced

The retained driver (`files/dev-work/p9r46/tools/supervisor-red.py`, log `ev/supervisor-native.log`) is confirmed. On
POSIX `winproc.run_supervised` watches only the stage's process group (`killpg(pid, 0)`). A separate-session child reported
`clean=True` with empty `owned_remaining`/`owned_survivors` while it ran (session 59781). Control A of the Revision 47
prototype repeats it on the unchanged supervisor at `ff478a3`. The same-group child was reported and ended. The
separate-session child read clean and was still alive, and the independent driver then ended it by identity. Two native
facts shaped the fix. On Darwin the parent unique id (`proc_pidinfo` flavor 17 `p_puniqueid`) is rewritten to launchd's
on re-parenting, so it cannot attribute an orphan. The resource coalition (flavor 20) and the responsible pid are
inherited across `fork` and `setsid` and differ from launchd jobs. The coalition cannot be changed without privilege.

### The ownership contract (`helpers/posix_stage.py`, `helpers/posix_hold.py`)

- **The stage.** An admitted POSIX stage starts held in a session of its own. `posix_hold.py` reads one byte from a pipe
  and then `exec`s, so the pid and kernel start time stay the same. The gate reads the identity (pid, start, group,
  session, parent), records it durably in the attempt (`stage.posix.leader`), and only then releases the stage. A
  failure before release ends it unrun (`HELD_EXIT`, `start_clean`). Its unit is the session, not the group.
- **Intentional detachments** use `admission.launch_detached`, which wraps `posix_stage.launch_detached`. The launcher
  must be a live member of the running stage. The steps are: (1) a reservation, recorded durably by the gate's observer
  before anything is created; (2) the child started held, in a new session; (3) its identity read; (4) registration,
  where the observer checks in the kernel the start time, parent equal to the reserving launcher, session, group,
  account, and that the process is still the held barrier (`KERN_PROCARGS2` shows `posix_hold.py` and the reservation
  id), then records it durably; (5) release only on that acknowledgement. Requests and acknowledgements are exclusive
  atomic files in a private per-stage registry under the run's scratch, named in the stage record. A launcher or observer
  that dies at any step leaves the held child to read end of file and exit unrun. The reservation stays unresolved.
- **Membership** (`admission.stage_problems` on POSIX) means this process's session is the running stage's (its recorded
  leader still the same process) or a registered detachment's session. The environment variable alone, a copied binding,
  another session or an ended stage proves nothing.
- **Accounting at stage end** (`StageObserver.account`). Owned processes are those in the stage session or a registered
  session, registered processes, processes seen owned earlier (kept by identity), and processes whose live parent is
  owned. They are drained, then ended one by one by identity, with start time re-read before each signal and never a
  numeric group, and only a confirmed absence counts. *Doubts* keep the attempt unresolved:
  - an owned process in an unregistered session (ended);
  - a launchd-adopted process of this account born after the stage started, in this gate's coalition, that cannot be
    attributed (never signalled);
  - a reservation without a registration;
  - a registration not confirmed ended;
  - an observer failure or an unreadable process table.

  Platform services that launchd starts for the stage (`/System/`, `/usr/libexec/`) are recorded and left alone. Before
  a stage that did not exit by itself is stopped, the observer looks once while its ancestry is still live.
- **Limits.** An unregistered double fork whose intermediate exits leaves an orphan that only the coalition census sees.
  It is a doubt and is never ended. Unrelated orphans in the same coalition during a stage (another tab of the same
  terminal or IDE) are also doubts, which fails closed. A process that leaves its coalition, or hostile same-account
  code, is outside the model. Unadmitted POSIX runs keep the process-group supervisor and claim nothing for admission.

### A5-M integration (`helpers/admission.py`, `helpers/winproc.py`, `verify.py`)

- **Authority.** The production authority on macOS is `flock:ACT-Dev-Heavyweight-Admission-1` on
  `/Users/Shared/ACT-Dev/heavyweight-admission`, anchored at `/Users/Shared`. Lock acquisition and store verification
  walk held no-follow descriptors from the anchor. For production they check root-owned `/Users` 0755 and
  `/Users/Shared` 1777, a private 0700 `ACT-Dev` and control directory of this account on one device, and the device,
  inode, owner and parent inode recorded in `authority.json` at `--admission-init`. A replaced, copied or
  never-initialized directory refuses. Release re-checks the held directory against its name and reports an unverified
  release, so the attempt stays unresolved. Synthetic authorities run the same code, and the Revision 46 POSIX stand-in
  lock is gone. Writes sync the directory, which covers a process crash but makes no power-loss claim. No production
  authority was created.
- **Lifecycle.** `bind_stage(registry=...)`, `stage_started(leader=...)` (refused without the held leader's identity),
  `posix_event` (durable reservations and registrations, under a lock shared with the observer thread), and
  `stage_ended` with the observer's accounting. A full run still has one owner authorization, exact candidate and
  checkout, exact scope and effects, non-blocking exclusion, durable consumption, no retry, bounded execution with a
  cleanup reserve, stage-specific permissions and honest terminal status. Recovery on POSIX judges the recorded leader,
  its session and every registered identity. It refuses while any is active, when a held launch or a reservation was
  never proved resolved, or when the stage ended with doubts.
- **Launch sites.** The macOS application session (`adapters/macos/app_session.py`, outside routine verification) and the
  first-run force-quit test's window (`test_first_run_setup_ownership.py`) now go through the handoff. The latter has no
  admission bypass: it still needs `routine_effects.require("native-desktop")`. `ACCEPTANCE_ROOTS` names the macOS
  adapters on macOS. The other launch sites need no handoff:
  - the containment preflight's setsid child is attached, killed and reaped inside its call;
  - the launcher's own GUI detachment and Finder opens are recorders inside the setup adapter;
  - class-A children stay children of their live owner, are owned by ancestry, and end by their lifeline.

### Evidence contract

A new POSIX contract `act-admission-posix/1` is used: attempt `act-admission-posix-attempt/1`, authority
`act-admission-posix-authority/1`. Windows keeps `act-admission/2` byte for byte in meaning.
- **Required POSIX facts.** Lock: `flock`, device, inode, uid, `abandoned: false`. Each stage carries `posix` (registry,
  leader, reservations, detached), plus the outcome's `posix` accounting and `doubts`. The run's stage ownership is
  `posix-session`.
- **Prohibited fields.** Lock `kernel_name` and `descriptor`, stage `job`, and a non-null `job_closed`.
- **Binding.** Identities must name a `darwin/...` platform. Cleanup is verified only by a complete census with no doubt,
  every reservation registered, and every durable registration confirmed ended. Execution evidence must match the
  run's `doubts` and `posix` facts.
- **Refusals.** A Windows `/2` record or evidence is refused on macOS and the reverse. No pre-Revision-47 macOS run is
  eligible: none had an admitted PASS, and every synthetic `/2` POSIX record now reads as another contract. Negative
  controls cover missing registration, substituted identity, incomplete census, an ownership doubt, a Job Object fact,
  a Windows contract and another stage ownership.

### Native inert proof (`files/dev-work/p9r47/`, harmless sleeping processes only)

`tools/prototype.py`, run on the clone's PBS CPython 3.12.15 under the routine profile, passed all 16 controls with the
unrelated sentinel surviving (`ev/prototype-4.log`):

| Control | Result |
|---|---|
| A | Revision 46 RED, as above |
| B | A registered separate-session child ran as the registered pid and was observed exiting; clean. |
| B2 | A registered child was left running: ended by identity and confirmed; not clean (remaining). |
| C | A grandchild and a separately grouped member of the session: both ended. |
| D | The Revision 46 case under the contract: a doubt, never clean, the orphan not signalled. |
| D2 | An unregistered attached child: ended, still a doubt. |
| E | The launcher died before registration: the held child ended unrun; doubt. |
| F | The launcher died after registration: the child was owned by identity, ended and confirmed. |
| G | A budget timeout. |
| N | A forced `KeyboardInterrupt` that propagated only after the registered child and the member ended. |
| H | A registration record failure. |
| I | A substituted identity. |
| J | The child died before acknowledgement. |
| K | No observer: refused, never ran. |
| L | A kill request that delivered nothing: a survivor, not clean. |
| M | A stale identity was never signalled. |

The integrated controls run the real gate. `test_9b2_a_killed_gate_…` covers observer loss: the killed gate's held
stage keeps running, so recovery refuses while the recorded leader lives. After the test ends exactly that identity,
recovery resolves the attempt with the record kept, and a new attempt is admitted. The registered and unregistered
detachment tests and the recovery tests are in `test_heavyweight_admission.py`.

### Synthetic fixture correction

The ten node IDs are recovered from the retained JUnit of `2026-12-01_143033_focused_a3a4`. They are
`test_9b2_terminal_publication_failure_keeps_run_incomplete_and_scratch`, the four
`test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[...]` cases and the five
`test_phase_8_gate_routes_an_inert_runners_blocked_verdict[...]` cases.

Formal RED at `ff478a3` in the clone (`2026-12-01_154222_focused_fce0`): FAIL, exactly these ten failed. The cause was
that `plan_context` maps the frozen `scenarios` to Windows, so each inner plan was BLOCKED before its stand-in. The
correction is that a valid synthetic fixture declaration inside routine verification may name `host_scenarios` (only the
four frozen Windows names), which `plan_context` routes on the host and records as a plan fact. The test tree declares
them off Windows. Production platform declarations, real trees, copied-runner refusal (recipe bytes in `check_operation`)
and wrong-platform refusal are unchanged. The direct copied-runner control also exposed `scaling/qualify.py` importing
its Windows `winjob` before its routine guard (exit 1, not refused). The guard now runs first, in an early `__main__`
block.

All ten reach and pass their intended assertions: actual routing, BLOCKED, exact verdict and reason, output location,
runner identity, zero effects, owned cleanup, publication and the terminal write fault. The changed A5-M expectations
are explicit:
- the stand-in's probe now has `[]` problems because it is inside its observed session;
- ownership is `posix-session`;
- the contract is POSIX's;
- the killed-gate test resolves after an identity-checked end.

### Verification (disposable offline clone `files/dev-work/p9r47/c`, uv 0.13.10, PBS CPython 3.12.15)

| Check | Result |
|---|---|
| Direct RED, 10 nodes at `ff478a3` | 10 failed |
| Synthetic-qualification family at HEAD | 66 failed, 26 errors |
| Synthetic-qualification family after the change | 94 passed, 11 Windows-only skips |
| Synthetic full and acceptance tests | 44 passed |
| `test_heavyweight_admission.py` | 76 passed, 4 Windows-only skips; HEAD baseline 1 failed (the two-checkout test's closed-stdin handshake, fixed) |
| Adjacent modules | 1,163 passed |

Pre-existing failures, unchanged at HEAD:
- `test_a_guarded_group_without_its_own_report_fails[no-report|foreign-report]`, admission correctly refusing the
  patched guarded program;
- direct-run environmental failures of `test_omnivoice_phase1.py::test_the_base_python_is_never_an_environment_or_the_app_folder`;
- the admitted-only force-quit node outside admission.

Six mutation controls were each killed and each restored byte-identically (`ev/mutations.log`):
- removing the acknowledgement barrier;
- omitting the detachment registration;
- ignoring an unresolved reservation;
- counting an unconfirmed process as ended;
- accepting a substituted identity;
- verifying cleanup despite doubts.

M4's mutated run orphaned one inert sleeper, which was ended by identity. The final formal focused and quick gates run
on the records commit, and their IDs are reported outside it.

### Independent review manifest (A5-M)

- **Diff from `ff478a3`:**
  - `helpers/posix_stage.py` and `helpers/posix_hold.py` (new);
  - `helpers/admission.py`, `helpers/winproc.py`, `helpers/routine_context.py`, `verify.py`;
  - `adapters/macos/app_session.py`, `scaling/qualify.py`, `verification.json` (the `posix_hold.py` entrypoint);
  - `files/tests/test_heavyweight_admission.py`, `files/tests/test_verification_gate_contract.py`,
    `files/tests/test_first_run_setup_ownership.py`.
- **Verify natively.** Rerun `files/dev-work/p9r47/tools/prototype.py` on HOME-MacOS. Confirm the held barrier with
  `ps`/`KERN_PROCARGS2` while a launcher waits. Check the coalition census behaviour with an unrelated orphan from
  another terminal tab, which should be a doubt and must not be signalled. Read a synthetic attempt record's POSIX
  facts. Do not accept the result on gate counts alone.
- **Remaining unsupported routes.** A real launcher GUI detachment or a LaunchServices `open` inside an admitted stage is
  outside accounting. It would read as an uncertain doubt, which stays blocked.
- **New release limitation.** A busy development session in the same coalition can make an admitted macOS attempt
  unresolved. The owner runs admitted stages on a quiet machine.
- **Planning item.** `coverage.json` verification lists have no per-platform form. `ACT.GATE.ADMISSION` therefore keeps
  Windows applicability. Its source now names `posix_stage.py`, and its contract text and macOS standing describe A5-M.
  The POSIX tests are not in its `all_of`, because they skip on Windows and would leave it unsatisfied there.

### Windows regression selection (shared code changed; NOT RUN here)

On HOME-PC, preview and run focused with:
- the whole `files/tests/test_heavyweight_admission.py`;
- `files/tests/test_gate_scratch_exception.py`;
- `files/tests/test_routine_guard.py::test_every_refused_entrypoint_guards_itself_before_it_does_anything`;
- `files/tests/test_execution_plan.py::test_every_executable_verification_entrypoint_is_classified`;
- the 34 exact `test_verification_gate_contract.py` nodes in `files/dev-work/p9r47/ev/windows-regression-gate-nodes.txt`
  (the `test_9b2_*` nodes, phase-8 and m4b-scaling routing, copied-runner, recipe-substitution, network-misroute and
  verdict-propagation nodes).

Then run quick. Expected Windows semantics are unchanged: `act-admission/2`, the Job Object, `job_closed`, no
`host_scenarios` declaration on Windows, the Windows-only tests and an unchanged `ACCEPTANCE_ROOTS`. The `qualify.py`
guard moved earlier but has the same call.

### Darwin FFmpeg recommendation (not implemented)

`m4b_continuous.QUALIFIED_BUILDS` is per-build byte identity, and the pinned Riedl 9.0.1 pair is not in it. The seeking
fallback stays correct. `scaling/bench_run.py` and `qualify.py` account through `winjob` Job Objects. The smallest Darwin
route is a build-specific qualification of the Riedl pair:
- reuse `recipe.py`, `staging.py`, `reference.json`'s pinned fixtures and digests, and the T-check structure;
- account each benchmark child through the admitted POSIX stage, replacing Job peak commit with `proc_pid_rusage`
  peak footprint and `getrusage` CPU;
- require two-route byte identity per metadata mode and stream shape on that build, plus the existing scale budgets
  re-measured on Apple Silicon;
- independently accept the results before adding the pair to `QUALIFIED_BUILDS`.

The frozen scenario sets mean this needs an owner decision: a new Darwin scenario name, or a focused build-qualification
tool outside `qualification`. The 17 continuous-route proofs stay in scope until then or until a separate deferral.

### Shortest remaining native route

1. **Codex independent review of A5-M.** Use the manifest above, with a native rerun of the prototype.
2. **Owner on HOME-MacOS.** Run `verify.py --admission-init` at the console, which creates
   `/Users/Shared/ACT-Dev/heavyweight-admission`, then `--admission-status`.
3. **Admitted macOS full run.** Preview `verify.py --mode full --platform macos --plan`, then run it once with the owner
   authorizing the scope. Require the force-quit node, the real Kokoro tests and `test_real_clone_proof` where required.
   Reconcile the 17 M4B IDs against the Darwin route decision.
4. **Native desktop assignment.** Preview and authorize `macos-native-dialogs`, `macos-visual` and `macos-kx10`. Run the
   engine and tool residuals of the Revision 46 matrix. Run `fresh-macos` on REAL CLEAN Apple Silicon for the final
   archive.
5. **HOME-PC.** Run the Windows regression selection above and quick. The owner runs `--admission-init`. Then run the
   admitted full Windows run and the Windows `edge-low-memory`/`m4b-scaling` qualifications as Revision 46 lists them.
6. **Phase 9C.** Run the independent release review, then the deterministic archive build, extraction and validation.
   Then owner sign-offs and the merge decision.

## Phase 9 macOS A5-M independent review and corrections (Revision 48; Claude Code, 2026-12-01)

**Disposition.** By owner direction the rest of v0.8.2 uses Claude Code only (no Codex checkpoint). This fresh-context
session independently reviewed Revision 47 (`ff478a3`..`1dc0699`) and reran its native evidence. The Revision 47 design
holds: held stage, pre-effect handoff, identity-only cleanup, coalition census, separate POSIX contract. Its native
controls reproduce. Three integrity gaps were reproduced natively and corrected (P48-1, P48-2, P48-3 below). The contract
is now `act-admission-posix/2`. The two guarded-report fixtures and one portable OmniVoice fixture were corrected. **The
Revision 48 corrections are agent-verified only and need the fresh-Claude review below.** Production admission stays
uninitialized on both platforms. 9A-03 stays OPEN. Native qualification and real full verification remain **NOT RUN**.
Windows strict offline work stays deferred to v0.9.0.

### Independent Revision 47 verdict

- **Source.** The diff was read in full for `posix_stage.py`, `posix_hold.py`, `admission.py`, `winproc.py`,
  `routine_context.py`, `verify.py`, `app_session.py` and `qualify.py`, with the tests. The behaviour matches the Revision 47
  record, except for the three defects below. `qualify.py`'s guard now runs before its Windows imports.
- **Native rerun** (offline disposable clone at `1dc0699`, uv 0.13.10, PBS CPython 3.12.15, routine sandbox). The
  unchanged `prototype.py` passed all 16 controls, and the unrelated sentinel survived. Control A again showed Revision
  46's false clean on the old supervisor.
- **Independent controls** (`independent.py`, a separate driver read from outside the stage):
  - **X1.** The registration's durable write was held open for 1 s. `/bin/ps` and `KERN_PROCARGS2` showed the child still
    at `posix_hold.py` with its reservation id, and no effect existed before or after the wait.
  - **X2.** The registered identity equals the kernel's at registration, and the `ps` start second matches. The program
    reported the same pid, session and parent, so it ran by `exec` as the registered process.
  - **X3.** A forged registration without a reservation was refused. A duplicate registration request is never served
    again; the launcher times out and nothing registers.
- **Mutations.** Revision 47's six retained mutations were inspected: each was killed, and restoration was
  hash-checked against the primary.
- **Verdict.** Revision 47 is accepted as reviewed, subject to the Revision 48 corrections. Its claim that unknown or
  incomplete observations keep an attempt unresolved was not true in three places.

### P48-1: an unreadable process read as ended or absent (reproduced, corrected)

The defect was in the kernel reads. `_sysctl` returned None on a failed call, and `start_time`, `_zombie` and `alive`
treated that None as "no such process". `snapshot` silently skipped any process whose `proc_pidinfo` or identity failed.
`_owned` also skipped an orphan whose coalition was unreadable.

Native facts:
- a gone pid answers `KERN_PROC_PID` with rc 0 and an empty buffer;
- a zombie answers `KERN_PROC_PID` with `SZOMB`, but `proc_pidinfo` fails with ESRCH;
- another account's processes fail `proc_pidinfo` with EPERM (294 on HOME-MacOS);
- the `kinfo_proc` uid at offset 420 matched `ps` on all 841 processes.

**RED** used live inert processes, with one native read faulted (EIO) for one pid. All four cases read falsely clean or
resolved (`doubts: []`, census `complete`):
- a registered detachment still running whose start time was unreadable: counted retired;
- a session member whose `proc_pidinfo` was unreadable: absent;
- an unregistered adopted orphan whose coalition was unreadable: not flagged;
- a live recorded leader whose start time was unreadable: recovery resolved.

**Correction** (`posix_stage.py`):
- `Unobservable` is raised on a failed read.
- `observe(identity)` returns RUNNING, EXITED (gone or a zombie), REUSED (the pid names a later process) or UNKNOWN.
- `alive` is RUNNING only. The new `retired` is EXITED or REUSED only.
- `_identify` returns None only for an established gone, zombie or other-account process. EPERM counts as another
  account only when the kinfo uid confirms it. Any other failure raises.
- `snapshot` raises rather than shorten the census. `all_pids` refuses a listing that fills its buffer.
- An adopted orphan with an unreadable coalition is uncertain.
- Every accounting wait, retirement, leader and registration check uses `retired`/`observe`.
- `signal_identity` never signals an unreadable identity.
- When the census fails, the identities already known (tracked and registered) are still ended by identity within the
  same bounds, and what remains is reported as survivors.

**GREEN:** the five P48-1 controls, including a direct four-way observation test (A–D on real processes).

### P48-2: interrupted recovery resolved despite an unregistered survivor (reproduced, corrected)

**RED.** A miniature admitted gate (the synthetic tree's own helpers, the real `run_supervised` with the held observer)
ran a stage that started a never-registered separate-session sleeper. The test killed the gate before end-of-stage
accounting, then ended the recorded leader by identity. The sleeper stayed alive and adopted. `recover()` resolved the
attempt: the recorded sessions were empty and there was no outcome.

**Correction** (`admission.py`, `winproc.py`). Each POSIX stage record now carries `coalition` (the gate's resource
coalition) and `boot` (`kern.bootsessionuuid`). Both are written at `bind_stage`, before anything launches, and
`bind_stage` refuses if either is unreadable. `_start_held` and `stage_started` refuse a held leader outside that coalition
before release. The leader's recorded kernel start is the birth boundary.

Recovery takes its own census on this boot:
- **active:** any process in the recorded sessions, or a recorded identity observed RUNNING;
- **unknown:** a recorded identity is UNKNOWN, or the table is unreadable;
- **unknown, possible unregistered descendants:** launchd-adopted processes of this account born after the leader, in
  the recorded coalition or with an unreadable coalition, platform services excepted (their pids are listed; they are
  never signalled);
- **unknown:** in this boot, unregistered reservations and recorded doubts still keep the stage unknown;
- **resolved:** a recorded boot that is not this one, because nothing survives a restart. This is the owner's provable
  exit from a doubt-blocked attempt.

**GREEN.** Recovery refuses while the descendant lives, changes nothing and signals nothing; an unrelated sentinel is
untouched. After the test ends the descendant by identity, recovery resolves with the original stage evidence. The
legitimate killed-gate control `test_9b2_a_killed_gate_…` still recovers once retirement is established.

### P48-3: a recycled session number owned and signalled (reproduced, corrected)

Ownership by session used recorded session numbers. Suppose a registered detachment's session ended during a long stage
and an unrelated process later received that pid and called `setsid`. End-of-stage accounting would then own and signal
the unrelated session.

**RED.** The registration named session S with the earlier leader's start, while an unrelated sentinel led S. The
sentinel received SIGTERM (exit −15).

**Correction.** `session_current(sid, leader_start)` treats a session as current while its recorded leader exists, or
while no process holds that pid. Darwin does not hand out a pid that is in use as a session id. Observer sessions,
reservation membership and `admission._posix_membership` use it. An unreadable answer is a census failure in
accounting and a refusal in membership.

**GREEN:** the sentinel is neither owned nor signalled.

### Adjacent handoff review (no further defect)

The following were checked and need no change:
- ordering: durable persist, then acknowledgement, then release (X1);
- kernel identity checks on registration: the child's parent is the reserving launcher and the launcher is alive;
- the held-barrier `KERN_PROCARGS2` check;
- duplicate and forged registrations (X3);
- observer thread failure and stop, which are recorded as failures;
- the reservation limit;
- terminal publication, which stays unresolved on any doubt or incomplete census.

Limitations recorded rather than changed:
- **Signal race.** `signal_identity` checks the start time and then calls `kill`. Darwin has no process descriptor, so a
  non-child's pid could be reused inside that microsecond window.
- **Cleanup reserve.** The reserve is drain + 3 × kill-wait. A stage whose processes survive SIGTERM can take up to
  6 × kill-wait (leader stop plus four accounting waits) before its outcome is written. Execution stays bounded, but this
  can exceed the attempt's displayed deadline.
- **Coalition noise.** Unrelated orphans in the gate's coalition still read as doubts, during the stage and at
  recovery. Run admitted stages from a quiet terminal. After inspection the owner may end them, or restart and recover.

### Evidence contract

`act-admission-posix/2` (attempt `act-admission-posix-attempt/2`; the authority record stays
`act-admission-posix-authority/1`).
- **New mandatory stage facts.** `posix` is exactly `registry`, `leader`, `reservations`, `detached`, `coalition` (a
  positive int) and `boot` (an uppercase UUID).
- **Cleanup binding.** Verified cleanup now also requires the outcome census's `coalition` and `boot` to equal the
  stage's.
- **Older records.** Revision 47 `/1` attempt records fail `record_problems` (format) and the stage shape check, so they
  are never read as `/2`. Their sealed run evidence reads as historical ("current acceptance requires
  act-admission-posix/2"). No pre-Revision-48 macOS run had an admitted PASS, so none becomes eligible.
- **Unchanged.** Windows `act-admission/2`, its Job Object fields and its recovery are untouched. Every changed path is
  POSIX-only, and Job Object fields still refuse on POSIX.

### Fixtures

- **Guarded report** (`test_a_guarded_group_without_its_own_report_fails`).
  - *Cause.* The retained trace and the inner results show that admission refused the patched launcher's substituted
    program before the stage started ("the actual guarded program differs from its admitted program"). That is correct
    production behaviour, so no production code changed.
  - *Fixture change.* The stand-in is now the tree's own `files/tests/guarded_pytest.py` at the admitted path,
    committed, so admission admits exactly what runs. Collection is delegated to the real runner, kept beside it.
  - *Cases.* `no-report` and `foreign-report` run as the admitted stage (a marker proves it) and fail on the report
    ("guard report …", "does not belong to this run: runner hash differs"). A third case, `substituted-program`, keeps
    the refusal: exit 2, admission BLOCKED, and the program never ran.
  - *Positive control.* A valid own report passing is `test_9b2_a_full_run_admits_its_stages_and_nothing_starts_without_it`.
- **OmniVoice base Python.** `test_the_base_python_is_never_an_environment_or_the_app_folder` also failed under the
  formal managed gate (`2026-12-01_162329_focused_9383`, FAIL), because it assumed this checkout's Windows-only
  `.venv/Scripts/python.exe`. The interpreter inside the app folder is now made in the test's own disposable app root,
  with the assertion unchanged.
- **Force-quit node.** It stays withheld: a focused plan naming its module is INCOMPLETE, with the node withheld for
  `native-desktop`.

### Synthetic host-scenario routing

Confirmed from source and controls:
- **Source.** Only `synthetic_fixture` can select hosted routing: routine context, a disposable root, not the marked
  checkout, and a declaration naming the tree. Hosted names must be a subset of the frozen four. Production
  `scenarios`/`darwin_scenarios` platforms are unchanged.
- **New direct control** (`test_routine_guard.py::test_only_a_declared_synthetic_fixture_routes_only_the_frozen_windows_scenarios_on_this_host`).
  Any other name, a malformed value, outside routine, the marked checkout or a declaration naming another tree routes
  nothing.
- **Real tree on macOS.** `--mode qualification --scenario m4b-scaling --plan` is BLOCKED with target `windows`.
- **Copied runners, recipe bytes and targets, network misroutes and inert BLOCKED evidence.** These nodes, the
  `qualify.py` guard placement node and the killed-gate node ran in the focused set below. The admission contract
  changed under them, so the 92-node synthetic family was rerun.

### Coverage

`ACT.GATE.ADMISSION` keeps Windows applicability, and its macOS standing is `pending` (P7) with an explanation, so
coverage makes no macOS claim through Windows-only tests. A macOS-applicable entry would need a census-backed macOS-block
change, which is not small. The contract and standing text now name `act-admission-posix/2` and Revision 48. POSIX
evidence is this record plus the native controls.

### Verification

All runs used the offline clone `files/dev-work/p9r48/c` (ignored local evidence under `files/dev-work/p9r48/ev`).

| Check | Result |
|---|---|
| R47 `prototype.py` at `1dc0699` / after the corrections | 16 controls + sentinel pass / pass (twice) |
| `independent.py` X1–X3 | pass (the first attempt's wrong X3 expectation retained) |
| RED P48-1 ×4, P48-2 at `1dc0699` helpers | 5 failed, each with a false clean or resolution |
| RED P48-3 | the sentinel received SIGTERM |
| `test_heavyweight_admission.py` after the corrections | 87 passed, 4 Windows-only skips |
| Mutations R48-M1..M4 (unknown counted ended; recovery ignores adopted; unreadable entry omitted; recycled session owned) | 4 killed, restored byte-identically. M1 first survived; a direct four-way test was added |
| Guarded report, directly at HEAD / after | 2 failed (admission refusal) / 3 passed |
| Formal focused iteration `2026-12-01_162815_focused_c085` (102 selectors: the 92 synthetic contract nodes, guarded-report, killed gate, admission, scratch, routing, coverage, OmniVoice) | PASS: 295 passed, 18 policy skips |

The final focused and quick runs use the records commit; their IDs are reported outside it.

### Fresh-Claude review selection (Revision 48 corrections only)

Diff `1dc0699`..the Revision 48 commit:
- `helpers/posix_stage.py`: `Unobservable`, `observe`, `retired`, `_identify`, `snapshot`, `all_pids`,
  `session_current`, `adopted_in`, `boot_session`, and the census-failure fallback in `account`;
- `helpers/admission.py`: `bind_stage` facts, the `stage_started` coalition check, `POSIX_STAGE_FACTS`, cleanup binding,
  `_posix_recovery_findings`, `_posix_membership`;
- `helpers/winproc.py`: `_start_held`'s coalition check;
- the tests in section G of `test_heavyweight_admission.py`, the guarded-report and OmniVoice fixtures, and the routing
  control.

Natively on HOME-MacOS:
1. Rebuild the clone with `files/dev-work/p9r48/tools/mkclone.sh` at the Revision 48 commit.
2. Rerun `tools/prototype.py`, `tools/independent.py` (unsandboxed, for `/bin/ps`) and `tools/mutations48.py`.
3. Run the five P48 RED tests against `1dc0699`'s helpers.

Do not repeat the Revision 47 audit.

### Consolidated Windows regression manifest (HOME-PC, Claude Code; NOT RUN here)

Preview, then run focused with these selectors, then run quick. Expected: `act-admission/2` semantics, Job Object
cleanup and recovery unchanged. The Revision 48 POSIX tests skip on Windows.

```text
--test=files/tests/test_heavyweight_admission.py
--test=files/tests/test_gate_scratch_exception.py
--test=files/tests/test_routine_guard.py::test_every_refused_entrypoint_guards_itself_before_it_does_anything
--test=files/tests/test_routine_guard.py::test_only_a_declared_synthetic_fixture_routes_only_the_frozen_windows_scenarios_on_this_host
--test=files/tests/test_execution_plan.py::test_every_executable_verification_entrypoint_is_classified
--test=files/tests/test_omnivoice_phase1.py::test_the_base_python_is_never_an_environment_or_the_app_folder
--test=files/tests/test_verification_gate_contract.py::test_a_guarded_group_without_its_own_report_fails
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[engines-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[omitted]
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[substituted]
--test=files/tests/test_verification_gate_contract.py::test_inert_blocked_evidence_exposes_a_fault_in_gate_verdict_propagation
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[edge-low-memory]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[optional-engines]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[fresh-windows]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[m4b-scaling]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[changed-recipe]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[real-runner]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[other-target]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_scenario_starts_only_inside_one_consumed_admitted_attempt_and_closes_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-effect]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-entrypoint]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[decline-declined]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[no-console-noninteractive]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[late-expired]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_full_run_admits_its_stages_and_nothing_starts_without_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_dirty_tree_is_never_admitted
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_focused_run_needs_and_takes_no_admission
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_held_lock_refuses_admission_before_anything_is_consumed
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_killed_gate_leaves_its_attempt_blocking_until_verified_manual_recovery_and_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_timeout_after_admission_is_a_closed_fail_and_the_next_start_needs_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_an_uninitialized_control_directory_refuses_admission_and_is_never_created
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_without_admission_evidence_is_historical_and_never_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_whose_attempt_record_disagrees_is_not_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_terminal_publication_failure_keeps_run_incomplete_and_scratch
--test=files/tests/test_verification_gate_contract.py::test_9b2_full_admits_only_a_declared_node_after_collection
--test=files/tests/test_verification_gate_contract.py::test_9b2_incremental_evidence_refuses_a_contradictory_terminal_status
```

The 34 node IDs from `test_9b2_*` through `test_phase_8_*` are Revision 47's retained list. The guarded-report test (its
three cases) is new, so it runs on Windows. Its collection delegation waits for the real runner and never `exec`s it,
because Windows emulates `exec` by starting another process.

### Owner-admitted macOS sequence (after acceptance; not executed here)

`$ACT` is the exact accepted candidate checkout, clean at the accepted commit. It needs the managed developer environment
(stage 0 and `bootstrap.py --profile dev`). The primary checkout's quick gate fails `deps` without
`files/runtime-data/uv`, so run from such a candidate. It also needs the real assets the admitted nodes use. Use a
quiet Terminal window: nothing else running in that terminal app's coalition. Run every command from `$ACT`; `verify.py` below stands
for `.venv/bin/python files/dev-work/verification-gate/verify.py` (written out, because zsh does not split a variable).

1. **Initialize and confirm the authority.** At the console, `verify.py --admission-init` creates
   `/Users/Shared/ACT-Dev/heavyweight-admission` once. Then `verify.py --admission-status` should read verified, with no
   blocking attempt.
2. **Preview, then run full.** `verify.py --mode full --platform macos --plan`: confirm the force-quit node is in the
   pytest stage's admitted nodes, and confirm the effects, obligations and budgets. Then `verify.py --mode full --platform macos`,
   typing the displayed challenge. Afterwards `verify.py --status <outputs/run dir> --require-current`.
3. **Native force-quit evidence.** In that run's JUnit and results, require
   `test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper` to have
   executed and passed. The stage's `posix.registered` must show the first-run window's registration retired, with
   no doubt. Reconcile the 17 M4B IDs against the decision below.
4. **Recovery after an unresolved attempt.** If an attempt ends unresolved, use `verify.py --admission-status`, inspect, then
   `verify.py --admission-recover <attempt>`. It refuses while anything recorded, or a possible unregistered descendant,
   survives. A restart resolves doubt-only attempts.
5. **Native macOS scenarios.** Separately for each scenario, `verify.py --mode qualification --scenario <s> --platform macos
   --plan`, then run it with owner confirmation, for `macos-native-dialogs`, `macos-visual` and `macos-kx10`. Run
   `fresh-macos` on REAL CLEAN Apple Silicon for the final archive.
6. **Engine and tool acceptance.** Use the normal launcher on a disposable extracted candidate, per the Revision 46
   application manifest: Kokoro, Chatterbox Turbo and OmniVoice, MP3 Tool, M4B Converter, M4B Maker, Metadata Editor
   and Cover Resizer. Owner listening and visual sign-off are recorded separately.

### M4B decision still owed

The pinned Riedl 9.0.1 pair is not in `QUALIFIED_BUILDS`. Mac uses the valid seeking fallback, and the 17 continuous-route
proofs stay in scope. The owner chooses one of two options:
- **(a) Darwin build qualification.** Use Revision 47's recommended route: a new Darwin scenario name or a focused build
  tool, POSIX-stage accounting, two-route byte identity and Apple Silicon budgets, then independent acceptance. This
  needs planning and native measurement.
- **(b) Defer the 17 proofs from v0.8.2 on macOS** (continuous route not offered on Mac). Release then needs the owner's
  exact Darwin skip rule for those 17 node IDs. The existing seeking-route controls and the M4B Converter and M4B Maker
  native journeys still run.

(b) is the shorter path to release.

### Post-merge storage cleanup (separate assignment; nothing authorized now)

After a successful merge, the canonical retained HOME-PC repository is
`C:\Users\ematthew\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool`. A separate
authorized assignment will inventory and consolidate:
- `C:\ACT-Dev` and other ACT checkouts, and old worktrees;
- disposable verification clones, test scratch and retained evidence;
- generated distribution candidates;
- duplicate environments, and ACT-specific caches and temporary installs;
- other positively identified obsolete ACT resources.

It keeps the merged canonical repository, owner data, archives, recordings, generated audiobooks, models and every
owner-designated resource. The Windows development checkout is kept until the final Windows verification is done.

### Shortest remaining path

1. Fresh-Claude review of the Revision 48 corrections, using the selection above.
2. Owner M4B decision, (a) or (b).
3. The owner-admitted macOS sequence above.
4. On HOME-PC with Claude Code: the Windows manifest above and quick, then owner `--admission-init`, the admitted
   Windows full run and the Revision 46 Windows qualifications and residuals.
5. Phase 9C independent release review, the deterministic archives and REAL CLEAN acceptance, then the owner's merge
   into `master`.
6. Then the separately authorized post-merge HOME-PC storage cleanup.

## Phase 9 final admission review and release-scope closeout (Revision 49; Claude Code, 2026-12-01)

**Disposition.** This fresh-context session independently reviewed the Revision 48 corrections (`1dc0699`..`9132bb3`)
and reran their native inert evidence. **P48-1, P48-2 and P48-3 are accepted** with no material defect. The
reported POSIX cleanup-budget discrepancy was reproduced (5.3 s of cleanup against a 3.5 s reserve) and corrected by one
shared monotonic cleanup deadline. **That correction is agent-verified only** and needs an independent review (exact diff
and controls below). The owner-approved M4B release-scope adjustment is implemented: an exact 17-node Darwin skip rule for
the deferred Riedl build only. A synthetic acceptance test for the owner's 3,282-track, 13-book MP3 workload is added. One
Windows-manifest defect was found: the Darwin-only admission tests have no win32 skip rule. The manifest now avoids it, and
the rule is an owner decision. Production admission stays uninitialized on both platforms. Native qualification and real
full verification remain **NOT RUN**. Windows strict offline work stays deferred to v0.9.0.

### Independent Revision 48 verdict

The diff `1dc0699`..`9132bb3` was read in full for `posix_stage.py`, `admission.py` and `winproc.py`, with section G of the
tests and the fixture changes. The Revision 47 audit was not repeated.

- **P48-1 (unknown is never an end).** `observe` separates RUNNING, EXITED (gone, or a zombie), REUSED (a later start
  time) and UNKNOWN (failed read or malformed identity). `retired` is EXITED or REUSED only, and `alive` is RUNNING only.
  `_identify` returns None only for an established gone, zombie or other-account process (EPERM only with the kinfo uid
  confirming another account). `snapshot` raises instead of shortening the census. `all_pids` refuses a full buffer.
  `adopted_in` keeps an unreadable coalition as uncertain. `signal_identity` never signals an unreadable or substituted
  identity. On census failure the fallback ends only tracked and registered identities, each re-checked by pid and start
  before each signal. Confirmed.
- **P48-2 (interrupted recovery).** `bind_stage` records `coalition` and `boot` before anything launches and refuses if
  either is unreadable. `_start_held` and `stage_started` refuse a held leader outside that coalition before release.
  Records are fully validated before recovery reads them (`ControlStore.read` → `record_problems` →
  `posix_stage_problems`, including the uppercase-UUID boot pattern), so a malformed recorded boot refuses and never
  proves retirement. The current boot must also read and match the pattern, or the table is not read and the state is
  unknown. On this boot recovery takes its own census:
  - a recorded identity RUNNING, or a process in a recorded session, is active;
  - an UNKNOWN identity is unknown;
  - a launchd-adopted process of this account born after the leader, in the recorded or an unreadable coalition, is
    unknown and listed (platform paths excepted);
  - an unregistered reservation and recorded doubts keep the stage unknown.

  Recovery signals nothing. Only a different valid boot resolves without a census, because nothing survives a restart.
  Confirmed.
- **P48-3 (recycled session numbers).** `session_current` treats a registered session as current only while its
  recorded leader holds the pid, or while no process holds it. `sessions()`, `_member` and `_posix_membership` use it.
  The stage's own session is protected the same way. Every registered child is a session leader at registration
  (`start_new_session=True`), so a registration cannot shadow the stage's own entry. Recovery does not use
  `session_current`, so a recycled recorded session reads as active. That is a refusal, never a signal, and it ends at
  restart. Acceptable as is.
- **Evidence compatibility.** `act-admission-posix/2` requires exactly `registry`, `leader`, `reservations`,
  `detached`, `coalition` and `boot`. Cleanup binding checks the census's coalition and boot. Revision 47 `/1` records
  fail `record_problems` and the stage shape check. Windows `act-admission/2`, its Job Object facts and recovery are
  untouched by the diff. Confirmed.

### Native inert results (HOME-MacOS; offline clone `files/dev-work/p9r48/c` at `9132bb3`, rebuilt with `mkclone.sh`)

| Control | Result |
|---|---|
| `prototype.py` (16 controls + sentinel), unchanged | PASS. Control A again shows the old supervisor's false clean; the sentinel survived |
| `independent.py` X1–X3, unsandboxed `/bin/ps` | PASS: held at `posix_hold.py` with no effect for 1 s; kernel, `ps` and program identities agree; duplicate and forged registrations refused |
| `mutations48.py` R48-M1..M4 (a copy writing to `ev49/`, so the R48 logs stay intact) | 4 of 4 killed, each restored byte-identically |
| Five P48 RED cases, whole Revision 47 helpers in the clone | 5 failed. The 3 accounting cases are a false clean (`doubts: []`). **The 2 recovery cases no longer discriminate this way**: the committed tests build `/2` records, which Revision 47 refuses before recovery runs (contract refusal; FileNotFoundError) |
| The 2 recovery cases, faithful RED (`tools/red49_recovery.py`): only Revision 47's `_posix_recovery_findings`, then also its census omission | descendant: `DID NOT RAISE Refused` with the R47 recovery alone; unreadable leader: `DID NOT RAISE Refused` with R47 recovery and the R47 census omission. The R48 census refuses the faulted read by itself. Restored and hash-checked |
| P48-3 RED, Revision 47 helpers | the sentinel received SIGTERM (exit −15) |
| `test_heavyweight_admission.py` at `9132bb3` | 87 passed, 4 Windows-only skips |

Retained under ignored `files/dev-work/p9r48/ev49/`.

### Cleanup budget (reproduced; corrected; agent-verified)

**Before.** Admission reserves `drain + 3 × kill_wait` after a stage's execution window (`bind_stage`, `bound_deadline`).
The POSIX path spent, in the worst case:
- `_account`: leader SIGTERM wait (1 kill-wait), then SIGKILL and a raise-on-timeout wait (1);
- observer close: up to 5 s;
- `StageObserver.account`: drain (exited only), SIGTERM wait (1), three SIGKILL rounds (3);
- census-failure fallback: two more waits (2).

That is up to `drain + 7 × kill_wait + 5 s` past the window. Execution itself stayed bounded, and children were already
refused protected effects past `deadline_at` (`_posix_membership`). **RED:** a leader ignoring SIGTERM, with a member whose
stop is faulted, at timeout 1.5 s, drain 0.5 s and kill-wait 1 s, took 6.81 s in all: 5.3 s of cleanup against a 3.5 s
reserve.

**Correction** (`helpers/winproc.py`, `helpers/posix_stage.py`; POSIX observer path only):
- When execution ends, `run_supervised` fixes one monotonic deadline, `_cleanup_end = min(now, execution deadline) +
  drain + 3 × kill_wait`. That is exactly the reserve admission already subtracts, so it never passes the attempt deadline.
- `_account` caps the leader's SIGTERM and SIGKILL waits and `observer.close` by it. A leader not yet reaped is no longer
  a raised `TimeoutExpired`: it is the accounting's existing "leader was not confirmed ended" doubt.
- `StageObserver.account(end=…)` caps the drain, the SIGTERM wait, every SIGKILL round and both fallback waits by the
  same deadline. Past it nothing waits; owned identities are still sent SIGKILL once, because sending never waits.
- A survivor left when the deadline has passed adds the doubt "the cleanup budget … ended before N owned process(es)
  were confirmed ended". Survivors keep their exact identities in the outcome and the stage record keeps its leader,
  sessions and registrations, so the attempt is unresolved and recovery still refuses while they live.

Windows paths (`observer is None`) and the reserve formula are unchanged, so Windows behaviour is unchanged. Terminal
evidence publication (`stage_ended`, `close`) is never gated by a deadline, so an exhausted budget can never suppress
evidence. It is small file I/O after the deadline, as on Windows. It is not part of the process-wait budget.

**GREEN:**
- `test_posix_cleanup_never_outlasts_the_admitted_reserve_and_an_exhausted_budget_is_never_clean`: within `timeout +
  reserve + 0.75 s`; the member is a survivor by identity; the budget doubt is present; never clean;
- `test_a_failed_census_still_ends_known_identities_only_within_the_shared_cleanup_deadline`: within 0.5 s + 0.5 s;
  census failed; survivor and doubt.

**Mutations** (`tools/mutations49.py`), each killed and restored byte-identically:
- R49-M1: the account waits ignore the deadline;
- R49-M2: the accounting restarts its own budget;
- R49-M3: the exhausted budget is not named.

The admission module passes after the correction (89 passed, 4 Windows-only skips). The unchanged `prototype.py` passes with
the same outcomes.

**Independent review needed (combine with the next fresh-Claude native assignment).** Review only this diff:
`helpers/winproc.py` (`_cleanup_end`, `_account`, the two `_account` calls in `run_supervised`) and
`helpers/posix_stage.py` (`StageObserver.close(timeout)`, `StageObserver.account(end=…)`), with section H of
`test_heavyweight_admission.py`. Discriminating controls:
1. the two section H tests on `9132bb3` helpers (RED: 6.81 s; `TypeError` on `end`);
2. the same tests on the new helpers;
3. `tools/mutations49.py` M1–M3;
4. `prototype.py` unchanged.

### M4B release-scope adjustment (owner-approved; exact)

- **The 17.** Recovered mechanically from the retained Mac JUnit
  `files/dev-work/macos-p1b/perfile-p1b-final/test_m4b_continuous.xml`: 86 cases, 17 errors, all "failed on setup …
  FFmpeg build e6aa4f98402b/0d8e15ffcfb2 is not qualified". The set is identical to the committed Revision 39 list.
  They are exactly the tests that take the module-scoped `books` fixture (2+1+3+3+1+1+2+1+1+1+1). That fixture is the one
  place `require_qualified_build` runs. Each needs real media produced and judged on the qualified build: the route
  itself, both-route byte identity, or build-specific FFmpeg behaviour.
- **Test side** (`files/tests/test_m4b_continuous.py`). `require_qualified_build` still runs `require_ffmpeg()` first, so a
  missing FFmpeg fails. It skips with exactly `macOS continuous-route FFmpeg build qualification is deferred to v0.9.0`
  only when all of these hold:
  - the platform is `darwin`;
  - the resolved pair's production fingerprints equal `DEFERRED_DARWIN_BUILD`, the adopted Riedl 9.0.1 arm64 pair
    (`e6aa4f98…597a`, `0d8e15ff…4caa`);
  - that pair is not in `QUALIFIED_BUILDS`.

  Any other unqualified or changed build keeps the loud failure. There is no module-level mark.
- **Policy** (`verification.json`, darwin only). Rule `m4b-continuous-darwin-build-deferred`: the exact 17 `nodeids`, a
  `\A…\Z` pattern of that reason, and `max` 17. win32 has no such rule.
- **Production.** No production change. `QUALIFIED_BUILDS` is unchanged, and the Windows continuous route is untouched.
- **New controls:**
  - `test_the_deferral_names_exactly_one_unqualified_darwin_build_and_nothing_else`: the pair is not qualified; win32,
    other pairs, half-matching, swapped and unidentified pairs all keep failing;
  - `test_the_production_check_keeps_the_deferred_darwin_build_on_the_seeking_route`: `qualify` with its production
    default `build_refusal` refuses the deferred identities and keeps the seeking route without scanning. On Darwin the
    real resolved pair must be exactly the deferred pair and be refused the same way;
  - in `test_macos_p1b_gate.py`, `test_the_m4b_continuous_deferral_excuses_exactly_its_17_nodes_once_each_on_darwin_only`
    rejects an unrelated node, an extra or new parameter variant, an altered reason, an eighteenth event and all 17
    under the Windows policy. `test_the_m4b_deferral_rule_and_module_agree_on_the_tests_that_need_the_qualified_build`
    checks that the rule's functions are exactly the `books` users and that there is no module mark.
- **Mutations:**
  - R49-M4, the deferral not Darwin-only: killed;
  - R49-M5, a changed deferred fingerprint, so the real build is no longer the deferred one: killed. The proofs fail loudly
    again ("not a qualified build") and the production check asserts the identity.
- **Direct run** (darwin, clone): the module plus three policy nodes gave 74 passed and 17 skipped, with exactly that
  reason.
- **Meaning.** The deferral turns nothing into a pass. The 17 are unexecuted on macOS, and the historical setup errors
  and qualification failures stay historical. The Converter, Maker, chapters, decode, metadata, artwork, naming,
  integrity, cancel/retry and seeking fallback stay required in the admitted native run and the tool journeys.
  **Forward work (v0.9.0):** qualify a Darwin build for the continuous route (Revision 47's recommended route); then
  remove `DEFERRED_DARWIN_BUILD` and the darwin rule together.

### Fixtures, routing and coverage

- **Guarded report.** Its three cases (`no-report`, `foreign-report`, `substituted-program`) are inside the focused
  selection below, and the substituted-program refusal is unchanged.
- **OmniVoice.** The base-interpreter fixture is in the same selection.
- **Routing.** The Windows-only scenario routing control is in the selection.
- **Coverage.** The schema is unchanged. `ACT.GATE.ADMISSION` keeps its Windows applicability and its macOS standing
  `pending`.

### Large-workspace MP3 acceptance (required HOME-PC item)

`files/tests/test_mp3_preparation.py` gains the owner's shape, as placeholders only:
- 3,282 tracks in 13 Books;
- Shared Artist and Album Artist and +3 s at each track's end (Shared `time_delta`);
- per-Book Album and artwork;
- custom Chapter Titles per Book.

The two new tests are:
- `test_the_owners_13_book_workload_stays_responsive_and_freezes_exactly_what_was_entered[write_id3_tags|combine_mp3s]`
  checks:
  - the press returns in under 0.5 s and the real Tk heartbeat gap stays under 1 s (the existing bounds, unchanged);
  - Cancel is offered throughout preparation;
  - every track is in its own Book's folder, with per-Book counts, Album, artwork, `time_delta` 3.0, the Shared values
    and the first Chapter Titles exactly as entered;
  - one reservation is made, and nothing is published after Cancel;
  - every source's size and mtime are unchanged;
- `test_cancel_while_the_owners_13_book_workload_is_prepared_starts_nothing[…]`: nothing is started, the one empty run is
  released, every Book's entered values are kept and no source is modified.

Real audio correctness stays with the existing real-media MP3 controls and the native tool journey. The owner's library is
not duplicated.

### Verification (Revision 49)

Each check uses the offline clone.

| Check | Result |
|---|---|
| Focused iteration `2026-12-01_171021_focused_0c06` (110 selectors: Revision 48's 106 plus the M4B module and three policy nodes) | PASS: 905 executed, 870 passed, 35 policy skips (18 earlier + exactly 17 under `m4b-continuous-darwin-build-deferred`); cleanup PASS |
| `test_mp3_preparation.py` directly (clone) | 19 passed, including the 4 owner-shape cases (about 3.0 s and 2.0 s each) |
| Full macOS `--plan` (read-only) | COMPLETE; see the readiness section |

The final focused and quick runs use the records commit; their IDs are reported outside it.

### Windows-manifest finding (owner decision; no policy edit made)

The admission module has 13 Darwin-only functions (19 events), with reasons `the POSIX stage (handoff|accounting|recovery)
is macOS's (A5-M)`. It also has one `skipif(WINDOWS)` function with 10 parameters, reason `POSIX accounting (Revision 47)`.
On Windows these are **29 skip events with no win32 rule**. Revision 48's manifest selector
`--test=files/tests/test_heavyweight_admission.py` would therefore FAIL `skips`, and so would a Windows full run.

The skip policy is the owner's, so it is unchanged here. The manifest below selects the 38 Windows-applicable functions of
that module by name instead.

**Owner decision (needed before the Windows full run).** Approve a win32 rule `a5m-posix-stage-darwin-only`:
- `max` 29;
- `nodeids`: the 29 IDs listed under "Proposed win32 nodeids" below;
- pattern `\A(the POSIX stage (handoff|accounting|recovery) is macOS's \(A5\-M\)|POSIX accounting \(Revision 47\))\Z`.

Alternatively, reword those reasons into an existing win32 family.

Proposed win32 `nodeids` (29, collected on HOME-MacOS):

```text
files/tests/test_heavyweight_admission.py::test_a_registered_detachment_is_inside_its_stage_and_an_unregistered_one_is_not[registered]
files/tests/test_heavyweight_admission.py::test_a_registered_detachment_is_inside_its_stage_and_an_unregistered_one_is_not[unregistered]
files/tests/test_heavyweight_admission.py::test_posix_recovery_refuses_while_a_recorded_stage_still_holds_a_process_and_never_touches_a_bystander
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[None-None]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[doubt-ownership doubts]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[census-census was not complete]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[unretired-was not confirmed ended]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[unregistered-never reached a registration]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[job-Job Object fact]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[foreign-not a POSIX stage]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[revision-47-not a POSIX stage]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[other-coalition-coalition and boot]
files/tests/test_heavyweight_admission.py::test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting[other-boot-coalition and boot]
files/tests/test_heavyweight_admission.py::test_the_pre_effect_handoff_releases_only_an_acknowledged_registered_identity
files/tests/test_heavyweight_admission.py::test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean[substituted-identity]
files/tests/test_heavyweight_admission.py::test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean[record-fails]
files/tests/test_heavyweight_admission.py::test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean[no-observer]
files/tests/test_heavyweight_admission.py::test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean[child-dies]
files/tests/test_heavyweight_admission.py::test_a_kill_request_is_never_counted_as_an_end
files/tests/test_heavyweight_admission.py::test_an_unreadable_owned_or_uncertain_process_is_never_accounted_as_ended_or_absent[kinfo]
files/tests/test_heavyweight_admission.py::test_an_unreadable_owned_or_uncertain_process_is_never_accounted_as_ended_or_absent[bsdinfo]
files/tests/test_heavyweight_admission.py::test_an_unreadable_owned_or_uncertain_process_is_never_accounted_as_ended_or_absent[coalition]
files/tests/test_heavyweight_admission.py::test_posix_recovery_never_reads_an_unreadable_recorded_leader_as_gone
files/tests/test_heavyweight_admission.py::test_interrupted_recovery_refuses_while_an_unregistered_descendant_of_the_stage_survives
files/tests/test_heavyweight_admission.py::test_posix_recovery_findings_keep_this_boots_doubts_and_resolve_only_an_earlier_boots
files/tests/test_heavyweight_admission.py::test_an_observation_tells_running_exited_reused_and_unknown_apart
files/tests/test_heavyweight_admission.py::test_a_recycled_session_number_is_never_owned_or_signalled
files/tests/test_heavyweight_admission.py::test_posix_cleanup_never_outlasts_the_admitted_reserve_and_an_exhausted_budget_is_never_clean
files/tests/test_heavyweight_admission.py::test_a_failed_census_still_ends_known_identities_only_within_the_shared_cleanup_deadline
```

### Consolidated Windows regression manifest (HOME-PC, Claude Code; NOT RUN here; supersedes Revision 48's)

Preview with `--plan`, then run focused with exactly these selectors, then run quick. Expected results:
- `act-admission/2`, Job Object cleanup and recovery unchanged;
- the 17 continuous-route proofs run and PASS on the qualified Gyan build;
- the M4B deferral tests and policy regressions PASS;
- no skip outside policy.

```text
--test=files/tests/test_heavyweight_admission.py::test_a_change_to_any_bound_field_after_authorization_is_refused_and_consumes_nothing
--test=files/tests/test_heavyweight_admission.py::test_a_changed_stage_scope_or_budget_is_a_mismatch
--test=files/tests/test_heavyweight_admission.py::test_a_child_inside_its_admitted_stage_job_is_admitted_and_the_same_binding_outside_it_is_not
--test=files/tests/test_heavyweight_admission.py::test_a_damaged_control_directory_refuses_admission
--test=files/tests/test_heavyweight_admission.py::test_a_failed_launch_stops_the_exact_child_before_releasing_the_job
--test=files/tests/test_heavyweight_admission.py::test_a_junction_on_the_control_path_refuses
--test=files/tests/test_heavyweight_admission.py::test_a_replayed_ended_late_or_finished_binding_is_refused_even_inside_a_job_of_the_same_name
--test=files/tests/test_heavyweight_admission.py::test_a_squatted_lock_name_is_refused_never_used
--test=files/tests/test_heavyweight_admission.py::test_a_stage_outside_the_admitted_scope_or_count_never_binds
--test=files/tests/test_heavyweight_admission.py::test_admission_evidence_establishes_a_current_heavyweight_pass_only_when_complete_and_agreeing
--test=files/tests/test_heavyweight_admission.py::test_an_abandoned_lock_is_seen_as_abandoned_by_a_later_holder_and_still_refused_while_an_attempt_is_unresolved
--test=files/tests/test_heavyweight_admission.py::test_an_edited_record_is_malformed_and_blocks
--test=files/tests/test_heavyweight_admission.py::test_an_inadmissible_identity_is_refused_before_anything_is_displayed
--test=files/tests/test_heavyweight_admission.py::test_an_interruption_after_consumption_but_before_any_stage_blocks_until_recovery_and_is_never_refunded
--test=files/tests/test_heavyweight_admission.py::test_attempt_budget_caps_stage_and_revokes_gate_permission
--test=files/tests/test_heavyweight_admission.py::test_clearing_the_routine_marker_gives_a_gate_root_or_an_imported_operation_no_authority
--test=files/tests/test_heavyweight_admission.py::test_confirmation_kind_interaction_and_chronology_cannot_disagree
--test=files/tests/test_heavyweight_admission.py::test_console_expires_without_receiving_an_input_event
--test=files/tests/test_heavyweight_admission.py::test_every_checkout_copy_computes_the_same_production_authority_and_the_synthetic_one_differs_only_by_its_suffix
--test=files/tests/test_heavyweight_admission.py::test_expiry_is_checked_at_exclusive_consumption_after_revalidation
--test=files/tests/test_heavyweight_admission.py::test_failed_native_close_preserves_the_job_handle
--test=files/tests/test_heavyweight_admission.py::test_global_recovery_refuses_a_local_job_and_uncertain_suspended_launch
--test=files/tests/test_heavyweight_admission.py::test_missing_malformed_or_unknown_records_block_every_later_attempt
--test=files/tests/test_heavyweight_admission.py::test_native_inert_supervision_honors_the_absolute_execution_deadline
--test=files/tests/test_heavyweight_admission.py::test_one_authorization_admits_one_attempt_whose_record_is_consumed_exclusively
--test=files/tests/test_heavyweight_admission.py::test_outside_a_declared_fixture_there_is_no_synthetic_or_checkout_local_authority
--test=files/tests/test_heavyweight_admission.py::test_pending_ownership_is_reviewed_and_preserved_without_a_permanent_block
--test=files/tests/test_heavyweight_admission.py::test_qualification_child_callable_refuses_before_parsing_or_effects
--test=files/tests/test_heavyweight_admission.py::test_recovery_of_a_resolved_or_unknown_attempt_refuses
--test=files/tests/test_heavyweight_admission.py::test_recovery_refuses_while_a_recorded_stage_job_still_holds_a_process_and_never_touches_a_bystander
--test=files/tests/test_heavyweight_admission.py::test_started_stage_missing_job_close_stays_unresolved
--test=files/tests/test_heavyweight_admission.py::test_the_console_authorization_reads_only_the_exact_challenge_from_a_real_console
--test=files/tests/test_heavyweight_admission.py::test_the_control_directory_is_created_once_explicitly_and_verified_before_every_use
--test=files/tests/test_heavyweight_admission.py::test_the_routine_guard_admits_no_declared_boundary_without_a_bound_stage
--test=files/tests/test_heavyweight_admission.py::test_this_test_process_has_no_console_so_a_production_authorization_is_refused_here
--test=files/tests/test_heavyweight_admission.py::test_two_checkout_copies_sharing_one_authority_exclude_each_other_natively
--test=files/tests/test_heavyweight_admission.py::test_under_the_routine_marker_a_root_refuses_whatever_binding_it_carries
--test=files/tests/test_heavyweight_admission.py::test_unverified_cleanup_leaves_the_attempt_unresolved
--test=files/tests/test_gate_scratch_exception.py
--test=files/tests/test_routine_guard.py::test_every_refused_entrypoint_guards_itself_before_it_does_anything
--test=files/tests/test_routine_guard.py::test_only_a_declared_synthetic_fixture_routes_only_the_frozen_windows_scenarios_on_this_host
--test=files/tests/test_execution_plan.py::test_every_executable_verification_entrypoint_is_classified
--test=files/tests/test_omnivoice_phase1.py::test_the_base_python_is_never_an_environment_or_the_app_folder
--test=files/tests/test_verification_gate_contract.py::test_a_guarded_group_without_its_own_report_fails
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[engines-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[omitted]
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[substituted]
--test=files/tests/test_verification_gate_contract.py::test_inert_blocked_evidence_exposes_a_fault_in_gate_verdict_propagation
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[edge-low-memory]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[optional-engines]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[fresh-windows]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[m4b-scaling]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[changed-recipe]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[real-runner]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[other-target]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_scenario_starts_only_inside_one_consumed_admitted_attempt_and_closes_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-effect]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-entrypoint]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[decline-declined]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[no-console-noninteractive]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[late-expired]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_full_run_admits_its_stages_and_nothing_starts_without_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_dirty_tree_is_never_admitted
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_focused_run_needs_and_takes_no_admission
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_held_lock_refuses_admission_before_anything_is_consumed
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_killed_gate_leaves_its_attempt_blocking_until_verified_manual_recovery_and_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_timeout_after_admission_is_a_closed_fail_and_the_next_start_needs_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_an_uninitialized_control_directory_refuses_admission_and_is_never_created
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_without_admission_evidence_is_historical_and_never_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_whose_attempt_record_disagrees_is_not_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_terminal_publication_failure_keeps_run_incomplete_and_scratch
--test=files/tests/test_verification_gate_contract.py::test_9b2_full_admits_only_a_declared_node_after_collection
--test=files/tests/test_verification_gate_contract.py::test_9b2_incremental_evidence_refuses_a_contradictory_terminal_status
--test=files/tests/test_m4b_continuous.py
--test=files/tests/test_macos_p1b_gate.py::test_the_m4b_continuous_deferral_excuses_exactly_its_17_nodes_once_each_on_darwin_only
--test=files/tests/test_macos_p1b_gate.py::test_the_m4b_deferral_rule_and_module_agree_on_the_tests_that_need_the_qualified_build
--test=files/tests/test_mp3_preparation.py
```

**Then, still on HOME-PC:**
- the owner-admitted Windows full run;
- the Revision 46 Windows qualifications and residuals (both strict scenarios keep their BLOCKED verdicts);
- the native MP3 acceptance: open the real MP3 Tool on the canonical repository's candidate with a disposable copy of a
  representative real Book. Confirm Write ID3 Tags and Combine MP3s on real audio with metadata, artwork, titles and +3 s.
  Do not copy the owner's whole library.

### macOS native verification readiness and owner commands (nothing executed here)

**Full-plan preview** (`--mode full --platform macos --plan`, read-only, in the synced clone): **COMPLETE** and executable.
- Effects: `native-desktop` and `real-app-launch`.
- Pytest: the whole release partition (`files/tests`), plus the guarded `v3-planning` group (`test_p05b_isolation.py`) and
  the boundary guard.
- Static checks: `deps`, `docs`, `docnames` and `config`.
- Acceptance: 56 native journeys.
- Obligations: 4 separate qualification runs (`fresh-macos`, `macos-native-dialogs`, `macos-visual`, `macos-kx10`).
- Nothing withheld and no gaps.

**Pre-run blocker found (no change made; planning decision).** `tts.kokoro-local` is in the macOS journey set and mapped
`automated`. Its applicability probe (`journeys/tts.kokoro_applicable`) looks for the `kokoro` package in the *gate's own*
interpreter. Since Phase 5C, Kokoro lives in `.venv-engines/kokoro`, so in a correctly built candidate the probe reports
NOT APPLICABLE (it does so in the clone). `helpers/acceptance_report.judge_darwin` turns an automated counterpart's NOT
APPLICABLE into **FAIL**. It has no optional handling, although the Windows judge treats `tts.kokoro-local` as the one
optional scenario. So the admitted macOS full run cannot PASS until one of these is approved:
- **(a, recommended; smallest):** `judge_darwin` accepts a policy-`optional` scenario's NOT APPLICABLE exactly as the
  Windows judge does, with its applicability evidence. Real Kokoro stays in the engine acceptance (item 12).
- **(b):** correct the probe to the candidate's `.venv-engines/kokoro` and model snapshot, and provision the candidate's
  Kokoro environment and model. This means a consented download, or an approved copy from the primary's verified store.

Either way, rerun the affected gate-contract nodes before the admitted run.

**Prerequisites** (owner-confirmed; nothing granted or created here):
- **Quiet terminal.** Run from a terminal application that has nothing else running in its coalition. Not the terminal
  or IDE that hosts Claude Code: unrelated orphans read as doubts.
- **Existing grants.** The Screen Recording and Accessibility grants the earlier macOS native runs used, for the
  terminal that runs the gate. Grant nothing new silently.
- **Admission location.** `/Users/Shared/ACT-Dev` does not exist yet; `--admission-init` creates it.
- **Free space.** About 538 GiB is free. The clone is APFS copy-on-write (about 1.8 GB apparent).

The commands below run from the primary checkout. `$SHA` is the accepted commit (Revision 49's, or a later accepted one).
`verify.py` stands for `.venv/bin/python files/dev-work/verification-gate/verify.py`, run inside the candidate.

```text
# 1. Clean accepted candidate, managed dev environment (one offline, copy-on-write clone; reviewed tool)
cd ~/Desktop/Coding_Repositories/MyProjects/MacOS/Audiobook-Creation-Tool
bash files/dev-work/p9r48/tools/mkclone.sh "$PWD/files/dev-work/p9r48/c" $SHA dev
cd files/dev-work/p9r48/c && git status --porcelain     # must print nothing; git rev-parse HEAD == $SHA
# 2. Owner, at the console: create and verify the authority (displayed challenge)
.venv/bin/python files/dev-work/verification-gate/verify.py --admission-init
# 3. Confirm: verified, no blocking attempt
.venv/bin/python files/dev-work/verification-gate/verify.py --admission-status
# 4. Preview (compare with the preview above; confirm the force-quit node is admitted)
.venv/bin/python files/dev-work/verification-gate/verify.py --mode full --platform macos --plan
# 5. Owner-admitted full run (type the displayed challenge)
.venv/bin/python files/dev-work/verification-gate/verify.py --mode full --platform macos
# 6. Exact-current retained readback
.venv/bin/python files/dev-work/verification-gate/verify.py --status files/dev-work/verification-gate/outputs/<run> --require-current
```

7. **Native first-run force-quit evidence.** In that run's JUnit and results, require
   `test_first_run_setup_ownership.py::test_force_quitting_the_first_run_window_ends_its_worker_pip_and_helper` to have
   executed and passed. The pytest stage's `posix.registered` must show the first-run window's registration
   `retired: true`, with no doubt. Exactly 17 skips must sit under `m4b-continuous-darwin-build-deferred`.
8. **Scenarios** (each separately: `--plan`, then the owner-confirmed run, then `--status … --require-current`):
   - 8 is `verify.py --mode qualification --scenario macos-native-dialogs --platform macos`;
   - 9 is the same for `macos-visual`;
   - 10 is the same for `macos-kx10`.
11. **`fresh-macos`.** This needs REAL CLEAN Apple Silicon and the final archive. **No clean-machine environment exists
    yet**, and HOME-MacOS cannot supply that evidence class.
12. **Supported engine and application-tool acceptance** (Revision 46 matrix). Use the normal launcher on the disposable
    extracted release candidate (Phase 9C):
    - Kokoro (the default), OmniVoice and Edge with its authorized network (Chatterbox Turbo and Qwen3 are not offered on
      macOS);
    - MP3 Tool, M4B Converter (seeking route on macOS), M4B Maker, Metadata Editor and Cover Resizer.

    Each needs owner consent for engine acquisition, and owner listening and visual sign-off. Phase 8 native records stay
    starting evidence only.

**Recovery, if an attempt ends unresolved.** Run `verify.py --admission-status`, inspect, then
`verify.py --admission-recover <attempt>`. It refuses while anything recorded, or a possible unregistered descendant,
survives. A restart resolves doubt-only attempts.

### Permanent HOME-PC repository rules (recorded in Briefing §9 and Decisions)

After merge, HOME-PC has exactly one ACT working repository:
`%USERPROFILE%\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool`.
- All HOME-PC ACT development happens inside it, and the application is launched only from its root.
- There are no new external development checkouts, and no abandoned temporary clones or worktrees.
- ZIP extraction checks use one bounded, ignored, repository-local test location, which is then cleaned up.
- Test evidence and scratch retention are bounded.
- Large environments or models are never duplicated without explicit authorization.
- Free space is checked before a large resource is created.
- Each assignment ends by cleaning the disposable artifacts it demonstrably owns.

### Mandatory post-merge cleanup (separate assignment; nothing authorized now)

After the merge, a separate authorized assignment does the following:
1. Update the canonical repository to the merged `master` and verify it works. Only then remove the development checkout.
2. Inventory every accessible HOME-PC drive. Identify ACT resources by contents, ownership, Git metadata and historical
   references, never by name alone (a folder named `t` is not removed for its name). The inventory includes:
   - `C:\ACT-Dev`;
   - `C:\t` and other short-path test folders;
   - abandoned arbitrary scratch;
   - old ACT worktrees and clones;
   - duplicate environments and redundant ACT caches;
   - temporary media and FFmpeg copies;
   - extracted candidates and obsolete test distributions;
   - ACT-specific OS temporary artifacts;
   - unnecessary development artifacts inside the canonical repository.
3. Preserve unique owner data, models, audiobooks, recordings, archives and important evidence.

### Shortest remaining path

1. **Planning review of this checkpoint.** If accepted, the owner approves (or rewords) the win32 A5-M skip rule.
2. **The owner-admitted macOS sequence above.** The fresh-Claude review of the cleanup-budget diff can run in the same
   session, before `--admission-init`.
3. **On HOME-PC (Claude Code only):**
   - the Windows manifest and quick;
   - owner `--admission-init`;
   - the admitted Windows full run;
   - the Revision 46 Windows qualifications and residuals;
   - the 3,282-track MP3 acceptance.
4. **Phase 9C:**
   - the independent release review;
   - the deterministic archives;
   - REAL CLEAN `fresh-macos` and the Windows clean-machine checks;
   - owner sign-offs;
   - the owner's merge into `master`.
5. **The separately authorized post-merge HOME-PC cleanup.**

## Phase 9 admission closeout and native macOS acceptance (Revision 50; Claude Code, 2026-12-01)

**Disposition.** This fresh-context session independently reviewed the Revision 49 cleanup-budget correction
(`9132bb3`..`23ff296`) and **accepts it**, which closes the A5-M implementation-review obligation. The two owner-approved
planning decisions are implemented:
- **Decision A** (option B): the `tts.kokoro-local` applicability probe now asks the candidate's own managed Kokoro
  environment and pinned model. `judge_darwin` is unchanged, and nothing is installed into the gate's `.venv`.
- **Decision B**: the exact win32 rule `a5m-posix-stage-darwin-only` (29 node IDs, `max` 29). Nothing else in the policy
  changed.

The consolidated Windows manifest now runs the admission module whole. Production admission is uninitialized at this
checkpoint. Native macOS results are recorded after it, against this exact commit.

### Independent cleanup-budget verdict (accepted)

Read in full: `helpers/winproc.py` (`_cleanup_end`, `_account`, both `_account` calls in `run_supervised`),
`helpers/posix_stage.py` (`StageObserver.close`, `StageObserver.account`), section H of
`test_heavyweight_admission.py`, and the admission reserve (`Attempt.bind_stage`).

- **One monotonic deadline.** `_cleanup_end` is `min(now, execution deadline) + drain + 3 × kill_wait`. It is computed
  once per stage end, on the normal path and on the interrupted path, and passed down as `end`.
- **Reserve.** `bind_stage` sets `execution = min(timeout, remaining − (drain + 3 × kill_wait))`, and
  `run_supervised`'s deadline is no later than `execution_end`. So `end` is never past the attempt deadline. The formula
  is the reserve's own.
- **No restarted budget.** Every wait is capped by `end`:
  - the leader's SIGTERM and SIGKILL waits (`min(kill_wait, left())`);
  - the observer join (`min(5, left())`);
  - the drain, the SIGTERM wait, each SIGKILL round (with a break once `end` has passed) and both census-failure
    fallback waits (`until(limit) = min(now + limit, end)`).

  A leader still unreaped is no longer a raised `TimeoutExpired`. It is the accounting's existing "leader was not
  confirmed ended" doubt.
- **Exhaustion is never clean.** Survivors past `end` add the budget doubt. `_posix_cleanup_problems` refuses any
  survivor and any doubt, so the attempt stays unresolved. Survivors keep their pid and start identity in the outcome.
  The stage record keeps its leader, registrations and coalition and boot facts, so recovery still refuses while they live.
- **An observer that has not stopped.** When the join times out, `close()` records "the observer thread did not stop" in
  `failures`, which `account` turns into a doubt. A registration that thread completes late is either refused
  (`posix_event` refuses once `stage_ended` has set the stage `ended`, under the attempt's `mutation` lock), or it is
  in the durable `detached` list that `_posix_cleanup_problems` checks against the outcome. Neither can produce a
  misleading clean. A zero-length join after budget exhaustion can report a doubt for a thread that was about to stop.
  That is conservative, never a false clean.
- **Evidence publication** (`stage_ended`, `Attempt.close`) is not gated by the deadline.
- **Windows** (`observer is None`) is unchanged by the diff.
- **Bound, stated accurately.** The deadline bounds the explicit waits. It does not bound the latency of an individual
  kernel, `sysctl`, `ps` or file-system call, nor the small terminal-evidence I/O after it.
- **Cosmetic note (no change).** On the interrupted path, `_account` gets `drain=0` while `end` includes `drain`, so the
  budget doubt would print "0 s drain". The bound is unaffected.

**Native controls** (HOME-MacOS; one rebuilt offline clone `files/dev-work/p9r48/c` at `23ff296`; evidence in ignored
`files/dev-work/p9r48/ev50/`, with the Revision 49 logs in `ev49/` untouched):

| Control | Result |
|---|---|
| Section H on the Revision 48 helpers (`9132bb3` `winproc.py` and `posix_stage.py` substituted, then restored clean) | RED: 2 failed. Cleanup took 6.84 s against a 5.75 s bound, and `TypeError` on `end` |
| Section H on the Revision 49 helpers | GREEN: 2 passed (5.12 s and 0.56 s) |
| R49-M1..M3 (`mutations49.py` sites; logs to `ev50`) | 3 of 3 killed, each restored byte-identically |
| `prototype.py`, unchanged | PASS: the same 18 controls with the same outcomes as `ev49/proto-after.log` (differing only in pids and ids) |

### Decision A: the Kokoro applicability probe (`journeys/tts.py`)

**Before.** `importlib.util.find_spec("kokoro")` checked the gate's own interpreter, and any non-empty
`models--hexgrad--Kokoro-82M/snapshots` folder counted. Since Phase 5C a correct candidate therefore read NOT
APPLICABLE, while a gate interpreter that held `kokoro` (or any stray snapshot) would have read applicable.

**After.**
- `kokoro_facts(root)` runs one isolated child, `sys.executable -I -B -c`, with the candidate root explicit. It imports
  only the candidate's own standard-library production modules: `shared.kokoro_env` and `tts.model_assets` (with
  `tts.qwen3_runtime` for the root).
- The child reports:
  - `kokoro_env.assess(root)`: the environment at its own location, no link, this copy's uv on the managed Python, and a
    current receipt;
  - `base_carries_kokoro(root)`;
  - `model_assets.assess` of `config.json`, `kokoro-v1_0.pth` and `voices/af_heart.pt` at the pinned commit (size and
    SHA-256, or a current verification record);
  - spaCy's English model in that environment (metadata only);
  - the module files it read, and every non-standard-library module it holds.
- `kokoro_judgement` is applicable only when the child's root and modules are the candidate's, it imported nothing
  else, and all three readiness questions say READY. It distinguishes, in its own words:
  - Kokoro only in the base `.venv` (the pre-5C layout);
  - Kokoro only in the gate's interpreter;
  - a managed environment that is not installed;
  - one that is foreign, moved, unfinished or stale (the `assess` reason);
  - each missing, damaged or unverified model file;
  - spaCy not ready;
  - an answer from another copy;
  - a probe that could not be read.
- Nothing is loaded, started, written or downloaded. The journey's real-audio assertions and its call sites are unchanged.
  The same probe now serves Windows, where the journey is optional (a correctly built Windows candidate with Kokoro
  installed now runs it instead of reading NOT APPLICABLE). The Windows confirmation is owed.

**Read-only native probes:**
- **The clone** (bare): absent, all three files missing, no foreign imports.
- **The primary checkout:** not applicable, "only in the app's own .venv" (the owner's legacy layout). Its pinned model
  files read READY through their verification record in 0.07 s. Nothing in its runtime data changed.

**Controls.**
- **Tests:** `files/tests/test_kokoro_journey_applicability.py`, 17 tests:
  - real-child cases against real production modules on a candidate-shaped copy: bare, base-only, gate-only, a foreign
    home, an unvouched folder, a link (POSIX), and partial or wrong model files;
  - fact-driven judgement cases: READY although the gate interpreter lacks `kokoro`, plus eight not-applicable variants,
    another copy's modules and an unreadable probe;
  - a static check that the probe imports only those modules and never the engine;
  - the journey's audio assertions.
- **RED:** on the Revision 49 probe, 16 of the 17 fail.
- **Mutations** (`p9r48/tools/mutations50.py`), all killed and restored byte-identically:
  - K50-M1: the gate interpreter counts;
  - K50-M2: an answer from another copy is trusted;
  - K50-M3: the model files are not required;
  - K50-M4: a not-ready environment counts.

**Supplying Kokoro to the candidate (owner approval needed; installation, no network).**
- **Engine environment.** The launcher's own offline repair, `shared.bootstrap.rebuild_kokoro_engine` →
  `kokoro_env.build(ask_download=False)`, builds `.venv-engines/kokoro` from the candidate's repair cache. That cache is
  the verified `files/dev-work/uv-3b/cache`, already holding Kokoro's locked packages; the build runs under the
  deny-network sandbox. It installs spaCy's English model from the kept, SHA-checked wheel, proves the environment in its
  own interpreter and writes the receipt last.
- **Model.** An APFS copy-on-write clone (`cp -c`, no links) of the 11 pinned files from the primary's verified store
  `files/runtime-data/models/huggingface/hub/models--hexgrad--Kokoro-82M/snapshots/f3ff3571…`. They are then judged by
  SHA-256 on use (no verification record is written). The source is unchanged, and nothing is downloaded.

### Decision B: the win32 A5-M rule

**Reconciled before editing.** Collection, markers, parameters and reasons agree:
- 93 items;
- 13 `skipif(not DARWIN)` functions (19 events) with the three A5-M reasons, plus `skipif(WINDOWS)` (10 parameters), reason
  `POSIX accounting (Revision 47)`;
- exactly the committed 29 IDs, in the same order;
- the four "Windows behaviour" skips never fire on win32.

**Added** (win32 only): `a5m-posix-stage-darwin-only`, with `max` 29, those 29 `nodeids` and the approved `\A…\Z` pattern.
No other rule or marker changed.

**Tests** (`test_macos_p1b_gate.py`):
- `test_the_a5m_windows_rule_excuses_exactly_its_29_posix_stage_events_once_each_on_windows_only` checks:
  - all 29 and a subset are accepted;
  - an unrelated node, an unexcused admission node, an extra or new parameter variant, a changed or similar reason and a
    thirtieth event are each refused;
  - all 29 are refused under the Darwin policy;
  - no other win32 rule matches the reasons (first match wins);
- `test_the_a5m_windows_rule_and_the_admission_module_agree_and_every_windows_admission_test_still_runs` checks that the
  rule's functions are exactly the module's off-Windows skips, that the Windows controls are not excused, and that there
  is no module mark.

**Mutations**, all killed and restored:
- P50-M1: the rule also on Darwin;
- P50-M2: reason only, no node IDs;
- P50-M3: ceiling 30;
- P50-M4: an unanchored pattern.

### Verification (Revision 50)

| Check | Result |
|---|---|
| Focused iteration `2026-12-01_184918_focused_e888`. Whole: admission, Kokoro applicability, p1b gate, coverage, execution plan, platform exception, p1b closeout gate, native acceptance. Plus the 2 gate-contract skip-policy nodes | PASS: 445 passed, 12 policy skips, cleanup PASS, tree unchanged |
| Coverage | `ACT.GATE.ADMISSION` contract and its macOS standing text updated (applicability unchanged); `ACT.TTS.ENGINE.KOKORO` selection gains the applicability tests; no production source changed, so no restamp |

The final focused and quick runs use the records commit; their IDs are reported outside it.

### Consolidated Windows regression manifest (HOME-PC, Claude Code; NOT RUN here; supersedes Revision 49's)

Preview with `--plan`, then run focused with exactly these 48 selectors, then quick. Revision 49's 38 by-name admission
selectors are replaced by the whole module; its other 44 selectors are kept.

Expected results:
- the admission module runs whole, with exactly 29 skips under `a5m-posix-stage-darwin-only` and every Windows admission,
  Job Object, lifecycle and recovery test executed;
- `act-admission/2` behaviour is unchanged;
- the 17 continuous-route proofs PASS on the qualified Gyan build;
- the Kokoro applicability tests PASS on Windows (first native run);
- no skip outside policy.

```text
--test=files/tests/test_heavyweight_admission.py
--test=files/tests/test_kokoro_journey_applicability.py
--test=files/tests/test_macos_p1b_gate.py::test_the_a5m_windows_rule_excuses_exactly_its_29_posix_stage_events_once_each_on_windows_only
--test=files/tests/test_macos_p1b_gate.py::test_the_a5m_windows_rule_and_the_admission_module_agree_and_every_windows_admission_test_still_runs
--test=files/tests/test_gate_scratch_exception.py
--test=files/tests/test_routine_guard.py::test_every_refused_entrypoint_guards_itself_before_it_does_anything
--test=files/tests/test_routine_guard.py::test_only_a_declared_synthetic_fixture_routes_only_the_frozen_windows_scenarios_on_this_host
--test=files/tests/test_execution_plan.py::test_every_executable_verification_entrypoint_is_classified
--test=files/tests/test_omnivoice_phase1.py::test_the_base_python_is_never_an_environment_or_the_app_folder
--test=files/tests/test_verification_gate_contract.py::test_a_guarded_group_without_its_own_report_fails
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[edge-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[engines-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-its-grant]
--test=files/tests/test_verification_gate_contract.py::test_phase_8_gate_routes_an_inert_runners_blocked_verdict[fresh-windows-without-the-application]
--test=files/tests/test_verification_gate_contract.py::test_m4b_scaling_gate_routes_an_inert_runners_blocked_verdict
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[omitted]
--test=files/tests/test_verification_gate_contract.py::test_an_inert_scenario_cannot_launch_when_the_gate_misroutes_its_network_argument[substituted]
--test=files/tests/test_verification_gate_contract.py::test_inert_blocked_evidence_exposes_a_fault_in_gate_verdict_propagation
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[edge-low-memory]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[optional-engines]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[fresh-windows]
--test=files/tests/test_verification_gate_contract.py::test_a_real_runner_copied_into_a_synthetic_tree_never_starts_inside_routine_verification[m4b-scaling]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[changed-recipe]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[real-runner]
--test=files/tests/test_verification_gate_contract.py::test_a_scenario_recipe_declaration_cannot_authorize_substituted_bytes_or_targets[other-target]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_scenario_starts_only_inside_one_consumed_admitted_attempt_and_closes_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-effect]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_stage_child_gains_only_its_own_entrypoints_and_effects[another-entrypoint]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[decline-declined]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[no-console-noninteractive]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_missing_declined_or_expired_authorization_consumes_nothing_and_starts_nothing[late-expired]
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_full_run_admits_its_stages_and_nothing_starts_without_it
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_dirty_tree_is_never_admitted
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_focused_run_needs_and_takes_no_admission
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_held_lock_refuses_admission_before_anything_is_consumed
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_killed_gate_leaves_its_attempt_blocking_until_verified_manual_recovery_and_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_timeout_after_admission_is_a_closed_fail_and_the_next_start_needs_a_new_authorization
--test=files/tests/test_verification_gate_contract.py::test_9b2_an_uninitialized_control_directory_refuses_admission_and_is_never_created
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_without_admission_evidence_is_historical_and_never_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_a_heavyweight_pass_whose_attempt_record_disagrees_is_not_current
--test=files/tests/test_verification_gate_contract.py::test_9b2_terminal_publication_failure_keeps_run_incomplete_and_scratch
--test=files/tests/test_verification_gate_contract.py::test_9b2_full_admits_only_a_declared_node_after_collection
--test=files/tests/test_verification_gate_contract.py::test_9b2_incremental_evidence_refuses_a_contradictory_terminal_status
--test=files/tests/test_m4b_continuous.py
--test=files/tests/test_macos_p1b_gate.py::test_the_m4b_continuous_deferral_excuses_exactly_its_17_nodes_once_each_on_darwin_only
--test=files/tests/test_macos_p1b_gate.py::test_the_m4b_deferral_rule_and_module_agree_on_the_tests_that_need_the_qualified_build
--test=files/tests/test_mp3_preparation.py
```

### macOS native sequence (after this commit; Revision 49's commands, candidate `files/dev-work/p9r48/c` at this commit)

1. Prerequisites:
   - the clean exact candidate;
   - the managed developer environment;
   - the pinned uv and Python;
   - the Riedl FFmpeg pair;
   - Kokoro supplied as above;
   - free space;
   - an unlocked desktop session;
   - the existing Screen Recording and Accessibility grants for the terminal that runs the gate;
   - a quiet terminal coalition (not the IDE hosting Claude Code);
   - no other verification running.
2. The owner runs `--admission-init`, then `--admission-status`.
3. The full `--plan`, reconciled against Revision 49's preview (56 journeys, 4 obligations, nothing withheld, no gaps).
4. One admitted full run, `--status --require-current`, the native force-quit node and real Kokoro evidence.
5. The three scenarios (`macos-native-dialogs`, `macos-visual`, `macos-kx10`), each previewed and separately admitted.
6. `fresh-macos` stays pending: no clean Apple Silicon environment exists.

### Native finding 1: `--admission-init` could never succeed on macOS (corrected; independently accepted)

**What happened.** The owner, at the console in a fresh Terminal.app (Screen Recording and Accessibility both granted,
checked without prompting), ran `verify.py --admission-init` on the candidate at `36e7369`. It was refused with
`(control-unverified): /Users/Shared/ACT-Dev does not exist: the admission authority is not initialized`. Nothing was
created.

**Cause.**
- The CLI took `admission.Lock` before `ControlStore.initialize()`. On Windows the lock is a named kernel mutex, so that
  order works.
- On POSIX (A5-M, Revision 47) the lock is a `flock` on the control directory itself. `_acquire_posix` requires the
  directory, and `authority.json`'s recorded identity, to exist already.
- Every test initialized through `ControlStore.initialize()` directly, so the CLI path was never exercised on POSIX.

**Correction** (`verify.py`, the POSIX branch only; Windows keeps its exact statements and order):
- `initialize()` runs first. Its existence check and exclusive `mkdir` are the serialization.
- A racing initializer's `FileExistsError` becomes the refusal `control-exists`, never a traceback, and nothing is
  replaced.
- Then the new directory is locked, verified under the lock, and released.

**Controls.**
- **Test:** `test_admission_init_itself_creates_a_verified_authority_once_and_never_replaces_it` drives the real CLI with a
  synthetic authority. It checks four things:
  - init succeeds;
  - `--admission-status` says verified;
  - a second init is refused `control-exists` and the directory is byte-identical;
  - a qualification attempt is then admitted and closed under it.
- **RED** on the old code: the owner's exact refusal. **GREEN** after the correction.
- **Mutations:** I50-M1 (lock first on POSIX) and I50-M2 (the Windows order everywhere), both killed and restored.

**Independent review** (fresh Claude reviewer, given the diff and code only): **ACCEPT WITH NOTES, nothing blocking.**
- **Diagnosis:** confirmed for both production and synthetic authorities.
- **Race:** 8 concurrent initializers produced exactly one creator. Four were refused by the existence check and three
  through the new `FileExistsError` mapping, which is therefore load-bearing.
- **Partial failure and links:** half-built and truncated directories are refused by the lock, by `verify` and by
  re-init, and a planted symlink is refused.
- **Permissions:** 0700, owned by the current user.
- **Order of checks:** the console and routine checks still run before creation.
- **Windows:** unchanged in effect.

The misleading refusal wording ("verified") was corrected after the review.

Gaps the reviewer recorded, accepted as non-blocking:
- No test covers the production-only creation branch (`/Users/Shared/ACT-Dev`, 0700 owner checks). The reviewer's scratch
  experiment exercised it, and the owner's real init does too.
- The `FileExistsError` mapping is covered only by that race experiment.
- If an attempt takes the lock between creation and verification, init reports `busy` for a valid authority.
- A half-built directory has no recovery path but manual removal.
- Opening the control directory in Finder (`.DS_Store`) would fail its exact-entries verification.

### Native finding 2: the whole-module gate-contract selection exposed a pre-existing fixture defect (corrected)

`test_quick_runs_its_static_checks_and_regression_resolves_a_bounded_plan` fails on `23ff296` and `36e7369` alike. Its
synthetic tree copies GATE.md, which has linked to the Phase 9A review since Revision 48, but not the linked file, so the
tree's `doc-links` check fails. The tree now writes a stub of that file, beside its existing stub `md-instructions`
documents. The whole gate-contract module, run directly on the clone, gives 353 passed, 96 Darwin skips and 0 failed.

### Native finding 3: the macOS full run cannot PASS under the current Darwin skip policy (owner decision; NOT RUN)

The whole-module selection also gave 108 skips under `windows-gate-harness` (`max` 95): 96 from the gate-contract
module, 8 from native acceptance and 4 from admission. A collection-only census of the whole `files/tests` partition
(17,855 items, marker skips only, judged with the gate's own `skip_policy_problems`; `ev50/partition-skip-census.txt`) found:
- `windows-process-and-job-mechanics` at 112 against `max` 111;
- 13 marker skips that no Darwin rule matches:
  - the Jack Ryan (3) and AAC-LC (1) owner-fixture opt-ins;
  - `cmd.exe is needed` (2);
  - the worker-to-Tk profiler (2);
  - the Windows shell styles (1);
  - the Windows owner-only DACL (1);
  - the macOS adapter on the app's base Python (1);
  - the xHE-AAC CAF opt-in (1);
  - one real-engine model test (1).

Runtime `pytest.skip()` calls only add to these counts: `windows-gate-harness` reads 52 by markers but at least 108 at
runtime.

The admitted full run selects the whole partition, so its `skips` check would FAIL whatever the application does. The
Darwin ceilings were measured before the Phase 9B-2 and A5-M tests were added, and the full macOS partition has never
been run through the gate. Skip policy is the owner's, and this assignment forbids new skip exceptions, so nothing was
changed and **the admitted full run was not started.**

**Owner decision needed:** a census-exact Darwin reconciliation of these rules (exact node lists where possible), or
another disposition. The separately admitted scenarios (`macos-native-dialogs`, `macos-visual`, `macos-kx10`) do not
run the partition and are not affected.

| Check (after the corrections) | Result |
|---|---|
| Focused `2026-12-01_192816_focused_3b3c` (the Revision 50 selection plus 4 gate-contract nodes) | PASS: 449 passed, 12 policy skips |

## Complete macOS partition remediation (Revision 51; Claude Code, 2026-12-01)

Owner direction: run the whole macOS `files/tests` partition before any admitted full run, classify every failure,
fix what is defective, reconcile the Darwin skip policy exactly, then present the full run. Production macOS admission
stays as initialized at `38842a9` (not initialized again). Candidate: the offline clone `files/dev-work/p9r48/c`, its
Kokoro environment and model preserved. Evidence (ignored): `files/dev-work/p9r48/ev51/`.

### Partition census (direct pytest from the candidate root, routine guard intact; nothing admitted)

- **Scope.** All 332 test modules: the 140 holding a runtime skip site (`ev51/rt`, run in the routine sandbox) and the
  other 192 (`ev51/rt2`, run as the gate's pytest stage runs, unsandboxed). The gate's six withheld live-boundary items
  were deselected, and the guarded `test_p05b_isolation.py` and the native `test_macos_p1b_gui_containment.py` and
  `test_macos_p2_kokoro_real.py` were left to the gate. Their skip events come from the collection census
  (`ev51/marker-census.json`), as the admitted run's collection decides them. Tk modules ran one per process.
- **After the corrections** every module the changes touch (123: each edited test module and each one that builds the
  TTS, Converter or Cover panels or the launcher shell) was run again on the corrected source (`ev51/fix2`). Unchanged
  modules keep their census results; the whole partition was not rerun.
- **Result.** 17,377 nodes executed across the layers (census, the affected rerun and the post-review rerun). Every remaining failure is classified below and none is open: 0 failures on the corrected source as the gate runs it. 550 skip events (523 at runtime, 27 by collection marker for the nodes routine runs never execute), every one matched by an exact Darwin rule (`ev51/final-inventory.json`, `ev51/policy-run2.txt`).

### Failure inventory and classes

Classes: A production (or maintained tool) defect; B stale platform fixture; C unsupported or misconstructed
environment; D legitimate Windows-only behaviour; E optional owner fixture; F missing required capability.

| # | Node(s) | Class | Disposition |
|---|---|---|---|
| 1 | `test_tts_appearance.py` ×2 (Toolbutton instead of the approved outline roles) | A | TTS restyle on Aqua withdrawn; roles restored |
| 2 | `test_cross_tool_consistency.py::test_maximized_grows_every_flexible_region` (TTS list 333x192 → 471x51; Converter 418x252 → 437x34; Cover trees 252x342 → 542x182) | A | owner decision: lists never shrink on macOS (below) |
| 3 | `test_macos_p5_first_run_choices.py` real-copy test (legacy `files/runtime-data/python`) | A (journey driver) | managed base Python from `.venv/pyvenv.cfg` |
| 4 | `test_clone_transcript_extract.py::test_a_review_destination_that_is_a_junction_is_refused` | A (dev tool diagnostic) | refusal held; now names the link before asking Git |
| 5 | `test_qwen3_calm_harness.py` transcript test | B | the platform refusal came first; fixture stands in the platform |
| 6 | `test_qwen3_install_ui.py` dialog wording | B | Tk 9 returns a textvariable's value from `cget("text")` |
| 7 | `test_r3_privacy.py` linked-path count | B | POSIX Git lists the symlink itself (2, Windows 1) |
| 8 | `test_r3_privacy.py` raw private argument | B | stub `Run` lacked `attempt` (since Phase 9B-2, every platform) |
| 9 | `test_verify_guarded.py` pinned sources | B | the Windows numpy site is pinned on Windows only (P1B) |
| 10 | `test_speech_characterization.py` ×4, `test_speech_pipeline.py` ×2 | B | the obsolete A0 harness stubbed routes 5C/5D removed (every platform); goldens unchanged |
| 11 | `test_windows_qualification_adapters.py` ×4 | B | `ctypes.get_last_error` is Windows'; builder separators; the Windows copy's uv |
| 12 | `test_plan6_boundaries.py` packager walk | B | Phase 7 reads committed blobs (every platform) |
| 13 | `test_macos_p5i_r3_remediation7.py` caller's grace | B | fixture race: SIGTERM before the shell's trap; now waits for it |
| 14 | `test_tts_voice_states_layout.py` ×7 | D | the compact Qwen3 disclosure is the 920x600 Windows minimum's; macOS asserts the full one, 1 keyboard test skips |
| 15 | `test_macos_p5h_r1_evidence_tools.py` KX-1 drill ×3 | C | the routine sandbox blocks setuid `/bin/ps`; pass unsandboxed as the gate runs them |
| 16 | `test_macos_p1b_containment.py::test_a_supervised_step_cancelled_is_stopped_reaped_and_forgotten` | not reproduced | failed once under concurrent load; passed in 18 later runs (quiet, repeated, CPU-loaded, and the module whole) |
| 17 | `test_macos_p1b_visual_remediation.py::test_status_and_preferences_keep_working_through_appearance_changes` | not reproduced | once in the affected rerun, a window-server capture 16 px out of register; passed in the census and in 3 later runs |
| 18 | `test_chatterbox_colon_a6.py` and three sibling modules: 60 skips "engine environment not installed" | D | macOS does not offer Chatterbox (owner decision P4C); `chatterbox_wheel.py` now says so on such a platform; the absence stays unexcused where Chatterbox is offered |

Counts: 5 class A, 17 class B, 7 class D (plus the 60 Chatterbox skips), 3 class C, 2 not reproduced. Classes E and F
hold no failure: owner fixtures and optional libraries skip, and are named below.

No failure was excused by a skip.

### Production corrections

- **TTS button roles (A).** `_compact_import_actions` and the Aqua Toolbutton loop in `_install_jobs` are removed, so
  the six import actions and the four run controls keep the outline roles the shared importer and job bar give them
  (Appendix A), as Converter and Cover already did on Aqua. Labels, keyboard behaviour, disabled and running states and
  Windows are unchanged. The narrower Aqua progress bar stays.
- **Maximize (A; owner decision "lists never shrink", then "TTS stays split on Mac").** On this Mac the maximized window
  is 1512x842 against the 1120x800 minimum, so each width-triggered switch took height from the lists. Now, on Aqua
  only:
  - TTS keeps its split arrangement at every size (`_layout_for`). Beside Activity its list is capped at
    `WIDE_LIST_ROWS`, fewer rows than the minimum window shows.
  - Converter uses the vertical workflow only when `_wide_keeps_the_list` holds.
  - Cover puts Sources on top only once its browser is at least as tall as its `columns` arrangement gives it in the
    minimum window.
  - The shared helper `ui_theme.height_in_minimum_window` gives a panel's height in its window's minimum size: the live
    height less what the window grew by. It falls back to the size asked about when the panel is not laid out or the
    window has no minimum.
  - Measured after the change: every flexible region grows from the minimum to maximized, and the cross-tool maximize
    check passes.
  - Windows choosers, measurements and every Windows-pinned test are unchanged.
- **First-run journey (A, verification driver).** The app's base Python is production's own `bootstrap.APP_PYTHON`
  (`uv_runner.managed_python`). It is read as data from the checkout's pinned `python_key` (AST, no import, no process),
  never from whatever an older `.venv` was built on, and an unreadable pin names a path that does not exist. The
  real-copy check, the four mutable-path refusals and the setup-launcher tripwire test (silently skipping since the
  legacy interpreter left) run again. The tripwire test first proves that a copy keeping the launcher's routine guard is
  refused (exit 2, nothing recorded). Only then does it run the reviewed-bounded window-less copy.
- **Transcript extraction (A, maintained dev tool).** A link in the review destination is named before Git is asked
  about ignoring, because POSIX Git refuses a path beyond a symlink. The refusal held before too, under the wrong reason.

### Fixture corrections (B), each portable and none a skip

- `test_qwen3_calm_harness.py`: the `engine_ready` stand-in also stands in the platform.
- `test_qwen3_install_ui.py`: only text a widget holds itself is collected.
- `test_r3_privacy.py`: the POSIX link count, and the stub's `attempt`.
- `test_verify_guarded.py`: the Windows numpy site is pinned on Windows only.
- `speech_characterization.py` (obsolete A0 harness): stands in only the process boundary and drives the worker's own
  `KokoroAdapter` and `ChatterboxAdapter` in-process, as conftest's `chatterbox_in_process_worker` does. The goldens are
  unchanged and still match.
- `test_windows_qualification_adapters.py`: off Windows, a stand-in last-error slot, and the Windows copy's uv. Moved
  builder paths take the host's separators.
- `test_plan6_boundaries.py`: the packager walks nothing on disk; its one listing is the root files and `scripts`.
- `test_macos_p5i_r3_remediation7.py`: the fixture announces its TERM handler before it is stopped.
- `test_m4b_preparation.py`: the Windows-only marker on the worker-to-Tk profiler is removed; it runs and passes on a
  Mac.
- `test_tts_compact_ui.py` and `test_tts_voice_states_layout.py`:
  - On Aqua they assert the split arrangement, the full Qwen3 disclosure at the minimum and the log's growth.
  - On Windows they keep asserting the wide composition and the compact disclosure.
  - One keyboard test of the compact control skips on Aqua, where that control cannot appear.

### Exact Darwin skip policy (`verification.json` `skip_policy.darwin`)

- **Shape.** Every one of the 22 rules now lists the exact node ids it matched in the inventory, and its `max` is
  their count, with no headroom.
- **Ceiling changes.**
  - `windows-gate-harness`: 95 to 108.
  - `windows-process-and-job-mechanics`: 111 to 112.
  - `windows-filesystem-mechanics`: 46 to 54.
  - `windows-launch-layout`: 18 to 15.
  - `windows-design-shell`: 29 to 30.
  - `below-the-aqua-minimum`: 33 to 34.
  - `local-fixture-absent`: 4 to 8.

  The others keep their counts, and every grown rule holds only reasons of its own Windows-only class.
- **Reasons added to existing rules.**
  - `windows-design-shell`: the shell navigation styles.
  - `windows-filesystem-mechanics`: the owner-only DACL.
  - `below-the-aqua-minimum`: the compact Qwen3 disclosure.
  - `local-fixture-absent`: Jack Ryan, the A4 listening folders and the sealed e12e run.
  - The Toolbutton alternative is removed, and `empty-parameter-set` is anchored to its exact reason.
- **New rules.**
  - `windows-cmd-shell` (2).
  - `optional-analysis-library-absent` (3): librosa and num2words, which the app does not lock.
  - `macos-xhe-owner-fixture` (2).
  - `chatterbox-not-offered-on-macos` (60).
  - `omnivoice-real-clone-opt-in` (1), decided at collection.
- **Unchanged.**
  - The 17-node M4B deferral, the dialog-containment and fresh-windows rules, and every win32 rule (compared
    structurally).
  - The rest of `verification.json`.
- **Controls** (`test_macos_p1b_gate.py`).
  - Every rule is exact, anchored and unique by node, and names tests this tree defines.
  - The new rules excuse their own nodes and reasons only.
  - Its own node twice is over the ceiling; its reason on any other node is unexpected.
  - The local-engine control uses the rule's own node ids.
- **Records.** GATE.md says every Darwin rule is exact.

### Independent review

A fresh Claude reviewer worked read-only on the uncommitted changes and returned REJECT until the policy landed, then
ACCEPT WITH NOTES. All of its notes are taken:
- The base Python comes from production's pin, not from `pyvenv.cfg`. This checkout's `.venv` still names the legacy
  interpreter, so the `pyvenv.cfg` reading failed here.
- A unit test now covers `height_in_minimum_window`, including not laid out, no minimum, below the minimum and a sweep.
- The A0 harness drives the worker's own adapters.
- The choosers' docstrings say they read the live window on macOS.
- Two test patches apply only off Windows.

On the questions put to it:
- There is no feedback loop in the layout choice: the reference does not depend on the arrangement.
- The Converter algebra is exact.
- The tripwire copy is bounded: its install, network, reveal and window are all refused or recorded.
- No assertion on Windows is weakened.

### Evidence and what is next

- **Evidence.** In `files/dev-work/p9r48/ev51/`:
  - `rt/`, `rt2/`, `fix1/`, `fix2/`, `fix3/`;
  - `final-inventory.json`, `policy-run2.txt`;
  - the tools `p9r48/tools/r51_*`.
- **Coverage.** Restamped for the four changed app sources.
- **Final checks.** The focused and quick gate runs on the candidate at this commit are reported outside it.
- **Next.** The owner's admitted full run, in Terminal.app.
