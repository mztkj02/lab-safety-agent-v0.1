# 1218noon post-release update notes

Base release tag: `v0.1.0-week1-20261218` at 6e26ab2 (1211noon-opt). Branch `1218noon` contains post-release fixes; **not** the tagged archive unless a new tag is created.

## What changed after the tag

- Reagent conflict normalization for slash labels (`present/readable`, `missing/detached`) — `79782e4`; dev replay normal confirmed FP 7→7, positive target 9→9.
- Default-off narrow exemption `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION` — `186978a`. Opt-in only; all of trusted `label_precheck` + complete/all_sides + region visible + GHS false + conf≥0.7 + container evidence + not fuel-like must hold. Not validated on new blind data.
- Open/sealed unconfirmed reagent findings no longer swallowed — `f860eb2` / `cb2bee8`; decision B documents `env on + open + all narrow conditions = RR-REAGENT-LABEL-001 confirmed` as expected previously swallowed legal confirmation. Default-off gives `RR-REAGENT-OPEN-001 uncertain`.
- Orphan reagent checks reuse the same slash-status normalization (`present/readable` no longer misread as negative) — `a3b7ace`; 140 dev facts changed=0.
- Optional `RISK_FORECAST_ENABLED` (default off) appends `report.risk_forecast` / `config.risk_forecast` after report build; skips simulated; errors go to `config.risk_forecast_error`; not acceptance-tested.
- GUI: client-side 64MB/type validation, stale-file reset, inline aria-live errors, busy state, friendly offline/413 messages — `ca9fc18`, `dd9776d`, `06db569`, `653ccaf`.
- GUI review follow-up — removed nested live region, suffix-only MIME validation matching the server, split format hint from selected-file status — `8f381bb`, `4b37cec`. New `tests/test_risk_forecast_integration.py` covers default-off / simulated / optional success / error fallback.
- blind_v2: 105/105 outstanding disputes adjudicated by Kimi Code vision third pass (provisional yes 89 / partial 36 / no 22 after merging with the 42 first=second agreements). **Not gold**, authorization pending, freeze forbidden; 25 hard disagreements listed for human review.
- Teammate LabScope GUI merge — `65c90c2`; invalid uploads preserve the prior report (`4f4534f`). Media/YOLO image sources are constrained to `reports/uploads`, and event detail survives refresh (`4229046`).
- LabScope drag/drop and keyboard focus fixes — `81ad30f`; real browser `DragEvent`, focus restoration, invalid-upload retention, 390px overflow checks (`e423f21`). Upload and example-image compatibility review found no product blocker.
- Media/frame hardening — `4229046` restricts original images to uploads; task-6 additionally rejects frames-root junctions, file symlinks and unsafe frame names while preserving valid frames. File-symlink cases skip locally due to Windows privilege (`task-7` pending privileged validation).
- shelf fast-path audit fields implemented (task-11): `fastpath`, `label_check_complete=false`, `needs_human_review=true`, stable reason/caveat and `deterministic_rules` audit chain, propagated through RiskFinding/agents/arbitration; decision unchanged on 189 dev reports (only ehs_023 gains audit). Storage sidecar design (task-12) is design-only; shelf retirement remains on hold.
- Shelf audit UI (task-14): only the strict shelf-fastpath triple condition displays the human-review audit block; ordinary findings unchanged. Real browser smoke confirms the audit block and all existing upload/drop/focus behavior.
- Storage sidecar adapter (task-13): pure-function schema/tri-state/ID validation, additive fact conversion and summary; default shadow/off, no production hook. 43 adapter tests; not a storage cutover.
- Storage adapter boundary hardening (task-15 follow-up): `observation_to_fact` now requires `image_sha256/source_image/image_size` and reuses `_normalize_observation` for single/list forms, rejects duplicate IDs, explicit-None ambiguity, untrusted source/check_type and unknown zone. 53 sidecar tests; no storage production hook.
- Adapter semantic hardening (task-18): rejects unknown-area/N-A locations and blank source_image, canonicalizes numeric bbox IDs, and rejects undeclared observation fields. 64 sidecar tests.
- Model settings override fix: explicit `override_env` lets users opt into GUI settings over environment variables (default remains env-first), with a Kimi Code preset and honest effective-source messaging. 17 settings tests; no real config or key changed.
- P0 arbitration fixes: focused_review now emits only uncertain second-opinion findings with audit (never direct confirmed); R1/R2 are explicitly enabled and unified in config/module/pipeline; evidence-rule downgrades write back arbitration, rule_status, confidence, needs_human_review and the config.rule_findings snapshot. 189 dev shadow shows zero R1/R2 hits on final findings.
- Settings Key guard: blank/`********` placeholder keys cannot move an old saved key to a new base_url and are not sent to a new endpoint; env keys are never copied into saved config; explicit new key is required to change endpoints. 37 GUI tests.
- PipelinePool cache key now includes the effective LLM settings digest (provider/base_url/model/image_format/key hash/override_env); changing settings retires old pipelines immediately (in-flight requests finish before disposal) instead of reusing stale LLM up to 300s. 16 runtime tests.
- GUI a11y/touch: visible focus ring for the focusable result panel, no auto-scroll jump on mobile Tab, larger “换一组”/help touch targets. The final UI keeps the original desktop/mobile first-screen pixel hashes and passes real browser upload/drop/focus smoke.
- Post-arbitration audit writeback: evidence_recheck, ppe_zoom rule reentry/second opinion, goggles veto and temporal fusion transient downgrade/persistence bonus now write `arbitration` source/before/after/reason; default decisions unchanged.
- Next-swarm artifacts (task-25..34): model roles registry + budget/independence (295 tests), shadow-only second-opinion engine (17 tests), 189-dev trigger shadow, real glm-4v-flash vision canary Gate A 2/2 PASS (2 synthetic images only), storage precheck pilot (3 real EHS photos -> 3 valid sidecars, 0 shadow candidates, unsigned manifest; 189 still 0), radical architecture/prompt/failure-data proposals, sanitized GPT evolution inputs. Overall NO-GO / shelf HOLD / blind_v2 pending unchanged. See `reports/fusion/swarm_round651_summary.md`.
- Residual-recall prototypes (task-35/36): facts-only rule-reentry bridge (`apply_rule_reentry`; only risk_rules RR-* + evidence_chain candidates can upgrade; model-supplied status/severity/confidence rejected; 7 tests) and uncertainty-driven active-evidence planner/budget (`plan_active_evidence` / `EvidenceBudget` / `run_active_evidence`; default off/dry-run; no bbox -> no blind crop; fake-LLM budgets/timeouts/invalid JSON fallback; 17 tests). Neither is wired into pipeline; no claim of ΔTP/ΔFPR.
- Active-evidence zero-API dev dry-run: 189 reports / 437 findings -> 30 requests on 22 samples (uncertain 28, evidence_boundary 2; reagent 26, flammable 4); skipped: no_reliable_bbox 105, max_requests 9, not_triggered 75, rejected 218; all 189 image sizes readable. Bottleneck is missing reliable bbox/zone, not budget; planning counts only, no ΔTP/ΔFPR. See `reports/fusion/active_evidence_dev_dry_run.md`.
- Geometry gap follow-up: exact `instance_id -> facts.items bbox` enrichment yields 0 extra requests; the 105 `no_reliable_bbox` are 96 with no numeric bbox at all (PPE 59, spill 32, reagent 4, flammable 1) and 9 reagent boxes numerically present but **entirely outside actual image bounds** (e.g. 500x285 image with `[480,320,550,400]`) = upstream coordinate-space/scaling bug to fix in perception, not guessable. `src/evidence_geometry.py` + 13 tests. Team protocol audit script (`scripts/team_claim_audit.py`): round652 onward 7 compliant, 8 claimed-not-completed (failed/429, Lead took over), 2 misattributed `user` task-34 messages flagged.
- VLM bbox bounds probe (zero API, 189 reports): 362 VLM boxes, 186 (51.4%) outside true image bounds; x range 0..1920, y 0..1080, 90th percentile x=550/y=500; mixed image sizes so no single rescale factor is safe. Upstream perception coordinates must be bounded/normalized; do not blind-rescale existing boxes.
- Bbox fail-closed fix (round657): `lab_items._normalize_bbox` now returns `[], []` for out-of-frame pixel boxes instead of clamping into plausible-looking 0..1 norm while keeping invalid raw; in-frame/normalized inputs unchanged. New `tests/test_lab_items_bbox_fail_closed.py` (7 tests); full suite **1400 passed / 2 skipped / 2 xfailed**. Evidence hygiene only, no recall claim; existing reports unchanged.
- Prompt A/B synthetic pilot (task-38, run3 main, 4 images x 2 arms, glm-4v-flash raw chat, NOT full pipeline): total 32 HTTP attempts/35 budget (24x200; 8x400 all from diagnostic B1b max_tokens=4096 rejected by service cap 1024), 0x429/0 timeout. A parse_ok 4/4, median 2.99s, 8029 tokens; B1 facts-v2 parse_ok 3/4 (dense reagent image deterministically truncated at 1024 completion tokens), median 20.26s, 13524 tokens (+68%). B1 3/3 parseable frames had 7/7 class_checks, zero dangling ids/bbox/confidence violations, and zero false positives on both normal controls (A false-flagged confuse_03); positives 1/2 both arms (B1 unassessable on truncated one). Direction promising but must compact output form/split before expansion; pilot only, not accuracy/AB acceptance. See `reports/fusion/prompt_ab_pilot.md`.
- Gateway error-body decoding fix (round658): `_decode_error_body` now tries strict UTF-8 then GB18030 then UTF-16 (BOM) before lossy fallback, so Chinese 400 bodies are readable instead of mojibake; 5 tests, full regression **1405 passed / 2 skipped / 2 xfailed**. No change to model calls/retry semantics.
- Compact prompt B1c pilot (task-39, same 4 synthetic images, glm-4v-flash temp0 raw chat, 12 HTTP attempts total incl. smoke, all 200, 0 429): two full rounds each **4/4 parse_ok/strict JSON, 0 finish_reason=length**, completion peak 277 tokens (vs original B1 truncation at 1024 on dense reagent image), median ~5-7s (B1 20.3s), single-round ~10.1k tokens (B1 13.5k, -25%); positives 2/2 hit, both normal controls 0/2 flagged (informational, not accuracy). Tradeoffs: approx_bbox removed; evidence gaps `ev_missing=8` remain (need parse-side fallback); dense real images may still hit cap -> retain truncation guard. See `reports/fusion/prompt_ab_compact_pilot.md`.
- Facts-v2 output guard (round659): `src/facts_v2_guard.py` fail-closed parser for compact B1c/B1d and full facts-v2. `finish_reason=length`/empty/bad JSON never becomes normal (status truncated/parse_failed, needs_human_review); empty inventory forces checked_not_found -> unable_to_check; dangling object ids dropped / all-dangling -> unable_to_check; unbound candidates flagged; missing ev on flagged objects -> evidence_missing/weak candidate; invalid normalized bb dropped; leaked finding/status/confirmed fields not emitted. 13 tests; real replay of 8 B1c responses all parsed ok and flagged ev_missing 5+3 per round. Not wired to pipeline; see `reports/fusion/facts_v2_guard.md`.
- Compact B1d pilot with normalized bb (task-40, 4 synthetic images, 8 HTTP all 200, 0 429): two rounds each **4/4 parse_ok/strict JSON, 0 truncation**, completion peak 397 tokens (still ~627 under 1024 cap), median 6.5-6.9s, single-round 10.7k tokens; **13/13 objects have present+legal 0..1 bb (100%)**, positives 2/2, normal controls 0/2 (informational; format legality != localization accuracy, no bbox gold); ev_missing rose 8->12, so guard/demotion still needed. See `reports/fusion/prompt_ab_compact_bb_pilot.md`.
- B1d bb overlay spot-check + guard replay (round661): 8/8 real B1d outputs parsed ok by guard but all `needs_human_review=True`; all risk candidates are unbound (`binding_missing`) and ev_missing=12/round. Lead single-reviewer visual check of round2's 13 legal boxes: about **6 well on object, 4 partial/loose (e.g. reagent boxes cover lower body and miss top label bands), 3 clearly off-target/empty (metal stand, wall/window, table/plastic marked as objects)**. Format legality 100% != localization accuracy; bb may seed padded active-evidence crops only, never be evidence. See `reports/fusion/prompt_ab_compact_bb_pilot_spotcheck.md`.
- B1e compact facts + evidence + binding pilot (task-41, 4 synthetic images x 2 rounds, 8 HTTP all 200, 0 429): both rounds **4/4 parse_ok, 0 truncation**, ev_missing **12->0**, bare candidates 0 / binding legality 1.0, bb 13/13 legal, class_checks 7/7, positives 2/2; completion peak 555 (<1024), total ~11.3k, median 7.5-7.8s. **Regression: normal controls FP 0/2->1/2 (confuse_02 stably flagged reagent candidate)** -- forcing evidence/binding makes the model more eager; candidate != conclusion, must pass guard/review/refusal. Pilot only, not accuracy. See `reports/fusion/prompt_ab_compact_bb_evidence_pilot.md`.
- Architecture feasibility prototypes landed (night shift, all default off / pure code / no API, not wired to pipeline):
  - **A4** `src/claim_disagreement.py` + 17 tests: aligns two models' slot claims; differences become uncertain/needs_human_review (no voting/high-confidence pick); only_a/only_b not confirmation; facts-v2 adapter; independence note via model_roles. `reports/fusion/claim_disagreement_prototype.md`.
  - **A5** `src/selective_escalation.py` + 24 tests: pure-code Tier0->Tier1->Tier2/active-evidence->Tier3 routing, LLM never picks models; empty findings still need Tier1; Tier2 triggered only by A-E uncertainty; gates budget_calls/escalation_rate/abstain_rate/circuit -> abstain or Tier3 audit; 189-dev read-only cost exemplar reproduces shadow A-E totals (B 126 findings / 103 cap2 calls), no savings claim. `reports/fusion/selective_escalation_prototype.md`.
  - **A8** `src/human_triage.py` + 16 tests: ranks uncertain/warning/low-confidence/evidence-boundary/conflict findings into human queue with score breakdown + hard max_items; dedupe; redacted hints; verdict writeback events (applied=False); 189-dev dry-run 437 findings -> 358 candidates (81.9%), 168/189 reports nonempty, default max20 no truncation; not accuracy. `reports/fusion/human_triage_prototype.md`.
- B1e truthfulness audit + stronger guard (round663): `facts_v2_guard` now checks ev actually supports declared label/flags (`_unsupported_properties` -> `evidence_property_mismatch`, candidate `weak_evidence`, needs_human_review); 13->16 tests. Replay of 8 real B1e outputs: 8/8 parse, **7/8 needs_human_review**, 5/8 candidate weak; reagent label:illegible evs only say "liquid", heat flag on OFF device; only flammable_r1 passes. B1e overlay visual: boxes still loose; flammable o2 claims beaker/flame but box lands on empty bench right of tube; reagent o5 on bottle neck says beaker; normal confuse_02 gets weak reagent candidates. Full regression **1478 passed / 2 skipped / 2 xfailed**. See `reports/fusion/b1e_evidence_guard_audit.md`.
- Night-shift second batch (all default off / pure code / no cloud API, not wired):
  - **A1 adapter** `src/facts_v2_rule_adapter.py` + 14 tests: guard-normalized B1e facts -> risk_rules facts_patch -> `apply_rule_reentry`; excludes evidence_missing/unsupported/dangling; source `second_opinion_vlm` deliberately NOT in trusted label-precheck allowlist; synthetic untrusted reagent label rule returns only **uncertain** and bridge falls back (no upgrade/bypass). B1e 8-response replay: guard ok 8/8, needs_human 7/8, candidate_weak 5/8, only 2 heat objects passed into patch, rule candidates 0 / applied 0 (outcomes all_candidates_excluded 4, no_rule_candidate 2, no_guard_candidates 2). Existing trust gate rejects second-opinion label confirmation until a reviewed trusted-source/rule policy exists. See `reports/fusion/facts_v2_rule_adapter.md`.
  - **A3 local container recall baseline** `scripts/a3_container_recall_baseline.py` + JSON/MD: real EHS dev 6 images (non-blind) + 4 synth; RapidOCR 10/10, COCO yolo11n proxy 10/10, lab_items_yolo only 5/10 due 1.2-1.6GB memory guard. On real EHS, lab_items_yolo finds only 2 container boxes total (in ehs_033, .51/.62), **0 heat-source active detections in 10 images**, 1 dubious safety_shower on ehs_027; known reagent bottles in ehs_001/005/017 are missed; OCR reagent keyword hits 0/10. CPU inference cheap (load 1.2s, lab 0.11-1.6s/img, peak RSS ~810MB) but weight quality/domain mismatch and lack of container/heat bbox+active labels are blockers; zero API candidate generator only after real labels. See `reports/fusion/a3_container_recall_baseline.md`.
  - **A7 risk ledger v0** `src/risk_ledger.py` + 23 tests: default-off SQLite/in-memory ledger; strict two-lane policy (ledger_registered_facts prior-only vs visible_image_evidence; conclusion fields rejected; usable_for_confirmation=False); TTL expiry -> stale/prior_usable False without deletion; unknown never fabricated; conflict detection without overwrite; version history/rollback/delete-restore; persistence; no PII raw storage. Lead implemented after ledger-v0 agent context failure. See `reports/fusion/risk_ledger_prototype.md`.
- B1f evidence-wording pilot + guard parse-side demotion (round664): B1f 8 HTTP all 200, both rounds 4/4 parse/0 truncation, ev_missing 0, binding 1.0, bb 13/13 legal, completion peak 572 (<1024), positives 2/2; normal-control FP remained 1/2. Guard same-harness B1e->B1f: evidence_property_mismatch 19->13, candidate_weak 5->3, needs_human_frames 7/8->5/8, clean 1/8->3/8. Residual: label:absent evs still only say "bottle full of liquid", and confuse_02 candidate is semantically wrong but schema-consistent so guard marks clean -> must go to arbitration/triage. Guard now **demotes unsupported claims**: unsupported label -> "", unsupported flag removed from flags; original kept as claimed_label/claimed_flags + unsupported_properties for audit. B1e replay demoted labels 17/19, B1f 12/18, flags 2/24 each. See `reports/fusion/b1f_guard_demotion_audit.md`.
- A3 rerun attempt at 05:23 blocked: whole-machine available memory 1.23GB < 1.6GB guard, all lanes skipped; original 10-image run JSON restored from backup and no artifacts overwritten. Lab lane completion (5/10 + ehs_037) deferred to a free-memory window.
- B1g guard-in-the-loop self-correction pilot (task-49, 4 correction HTTP all 200/0 truncation, only mismatch>0 B1f frames; no baseline rerun): pre->post same enhanced guard over 8 frames: **evidence_property_mismatch 13->9 (-31%), candidate_weak 3->2, needs_human_frames 5->4, clean_frames 3->4**, 0 frames worsened, 0 new parse/trunc; but only 1/4 corrected frames actually fixed (reagent_r2 4->0), 3/4 re-emitted prior wording; normal-control semantic FP stayed 2/4 both before/after. Deterministic protection is guard clearing unsupported attrs + human routing, not the self-correct round. Not wired. See `reports/fusion/prompt_ab_guard_in_loop_pilot.md`.
- Semantic-FP candidate gateway + A1 trust-policy review + real non-blind dev shadow (round666):
  - `src/fact_candidate_gateway.py` + 17 tests (default off): guard->A5/A8/A4 candidate outlet; ANY path confirmed=0; guard failure->abstain; weak/binding/unsupported/violations/needs_human/A4 disagreement->human_review; even strong candidates only rule_reentry_required/verification_required. B1f/B1g replay: human_review 8 / rule_reentry_required 4; confuse_02 semantic FP only rule_reentry/human, positives also not confirmed; A5 route/a8 queue/a4 facts adapter called read-only with fallback. See `reports/fusion/fact_candidate_gateway_shadow.md`.
  - `reports/fusion/a1_trust_gate_policy_review.md`: uncertain is design (second_opinion_vlm not in TRUSTED_LABEL_SOURCES; second_opinion_review only downgrades; allow_rule_upgrade False); A1 applied0 has 3 layers (guard evidence gate, trust gate, missing structured identity/distance). Options B (uncertain->A5/A8 human feedback, zero rule change, immediate) + A (restricted second-opinion trusted source with independence+guard+per-container evidence+raw response logging, shadow gated) + D (second-opinion proposes crop->local OCR->existing trusted ocr_label rule recompute); C (relax/direct confirmed) forbidden due semantic FP risk. Five policy decisions need user; no rule/config changed.
  - Real non-blind dev B1f shadow (8 images: 4 real_ehs_clear_verified dev positives + 4 normal30; 8 HTTP all 200, 0 429/downgrade/truncation; prompt identical to task-48): **8/8 parse_ok/strict JSON/cls_ok; completion max 688 <1024; median 7.25s; 14159 tokens; bb 29/29 legal; guard human 3/8, mismatch 10, weak candidates 2**. Candidate results: positives hit reference risk type **1/4**; normal controls with any candidate **4/4 (100% frame candidate rate, all reagent_management)**; two normal frames guard-clean yet still flagged reagent (semantic FP). Therefore B1f is parse-robust on real dev but NOT ready to scale / not FPR acceptance; stop expansion, route candidates through A5/A8/A4 human path; only 8 non-blind dev images, references non-gold. See `reports/fusion/dev_prompt_guard_shadow.md`.
- Candidate semantic-basis gate added to `src/fact_candidate_gateway.py` (17->20 tests): a candidate needs risk-relevant visible facts on bound objects (reagent_management requires label absent/illegible/back_or_occluded, flammable requires heat+comb, spill/ppe/food/packaging analogous); mere "glassware contains liquid" is `candidate_basis_missing` -> human_review. Real dev replay: 4 normal candidates all human_review (commons_016/021 previously guard-clean now flagged basis_missing); ehs_003 positive reagent -> human; ehs_028/014 -> rule_reentry_required only; ehs_044 no candidate; confirmed still 0. Full regression **1535 passed / 2 skipped / 2 xfailed**.
- B1h candidate-semantic-constraints dev pilot (task-53, same 8 non-blind dev images as task-52, 8 HTTP all 200/0 400/0 truncation, completion max 787 <1024, median 6.94s, 17,276 tokens): normal candidates **4/4 -> 0/4** but **NOT a win**: all 28 cls slots became `checked_not_found` (0 `unable_to_check`), positive reference hit **1/4 -> 0/4**, mismatch worsened 10->15, candidate_weak 2->1, needs_human 3->4; 2 positive frames still made reagent candidates using many `label` claims (ehs_014/044 ref food/spill) -> over-constraint/claim-stuffing, FP vs silent FN indistinguishable. Gateway confirmed=0, human 1 / rule_reentry 1 / no_candidate 6. **Prompt defect disclosed**: a `# 构造说明` comment line leaked into the actually sent B1h prompt (real sha `cf0a708452b54956`, 3263 chars, not design draft 535a4a3c...); JSON stores actual sent prompt + defect note; results are observation with prompt defect, not clean attribution. Do NOT scale B1h; need cleaner v2 + positive exemplars/conflict reference calibration. See `reports/fusion/dev_b1h_candidate_basis_pilot.md`.
- A3 labeling denominator prep: `scripts/make_a3_labeling_template.py` generated **45-row blank scene template** + blank object-level template from non-blind `data/real_ehs_curated` (only image dims prefilled; **no labels fabricated/gold**), plus `reports/fusion/a3_labeling_schema.md` (field definitions, container/heat/active/label visibility criteria, double-label/adjudication/no-blind protocol). Immediately usable for container/heat recall denominator once human labels filled; no annotation has been filled by AI.
- Candidate category-consistency gate (round667): `fact_candidate_gateway` now rejects reagent_management label-risk facts carried only by non-container objects (e.g. paper_textile tissue roll) as `candidate_category_mismatch:reagent_label_not_on_container` -> human_review; container+paper with container label risk still only rule_reentry_required, never confirmed. Gateway tests 20->22; full regression **1537 passed / 2 skipped / 2 xfailed**. No pipeline wiring.
- Prompt-perturbation disagreement diagnostic (zero API, same 8 non-blind dev images, B1f vs B1h, same glm-4v-flash -> NOT independent models): candidate set changed on **7/8** frames; all 8 frames differ on `cls:reagent_management`; A4 slot comparison: 260 slots, agree 131, differ 34, only_a 42, only_b 53, unmatched 95 -> slot disagreement rate **13.08%**; per-frame rates 12.9%-82.6%. Shows candidate/tri-state decisions are highly prompt-sensitive; routing to uncertain/human (A4/A5/A8) is appropriate; perturbation is not independent evidence. See `reports/fusion/prompt_perturbation_disagreement.md`.
- Night-shift repo safety audit (3221176..5d1d99b, 79 files): **0 changes** to configs/, blind_v1/v2 paths, models/, .env, src/agents.py, src/pipeline.py, src/risk_rules.py, src/focused_review.py, and prior night-baseline prototype modules; only new default-off modules/tests/scripts/reports + fail-closed guard. 73 text files + 2 UTF-16 console logs secret-pattern scan: 0 hits; 4 binary PNG overlays excluded. git diff --check clean. See `reports/fusion/night_shift_repo_safety_audit.md`.
- A3 baseline lab-lane completed **10/10** (round671): zero-API rerun with env `A3_MIN_AVAIL_GB=1.0` (default still 1.6) when avail≈2.23GB; blocks=0, all three lanes 10/10; real EHS lab results unchanged (ehs_001/005/017/037 zero boxes; ehs_027 safety_shower .714 suspect FP; ehs_033 two flasks; heat/active 0), synth adds vessel/biosafety detections; OCR reagent keyword 0/10. Conclusion unchanged: lab_items_yolo insufficient for real-EHS container/heat evidence; need human bbox/active labels. See addendum in `reports/fusion/a3_container_recall_baseline.md`.
- A3 evaluation harness (`scripts/a3_eval_container_recall.py` + 3 tests; `reports/fusion/a3_container_recall_eval.json`): reads human-filled scene-count labels joined to baseline lab/COCO-proxy detections, computes coarse count-level container/heat TP/FP/FN/precision/recall/F1; active heat not evaluated (baseline lacks active output). Blank labels -> **status `no_labels`, metrics=null** (never fabricates GT/metrics); prohibited AI auto-labeling. Currently `no_labels` (45 blank rows/0 labeled). Not bbox IoU.
- A3 labeling contact sheets (`scripts/make_a3_contact_sheets.py`; `reports/fusion/a3_labeling_contact_sheets/a3_contact_01..03.png`, 3 sheets x 15 images 5x3, index #01-#45 + filename + size; visual inspection done; blank labels not prefilled). See `a3_labeling_schema.md`; full regression **1540 passed / 2 skipped / 2 xfailed**.
- Final acceptance Gap Register snapshot (`reports/fusion/acceptance_gap_register.md`): per-criterion evidence/status/gaps/next steps. Overall **NO-GO**; only ChemEq25 25-class mAP50 0.9859 and single-case streaming harness 9.711 FPS are passed subgoals; blind_v1 42.11% miss FAIL; real-risk miss<10% unproven; complete real-time/evidence/rollback not accepted; data/gold/authorization/GPT blocked.
- Task-7 symlink privileged validation environment check: **BLOCKED_ENVIRONMENT** -- no WSL installed (`wsl --status`) and current token lacks SeCreateSymbolicLinkPrivilege (`whoami /priv`), so file symlink creation yields WinError 1314; did not run the two skip tests as non-skip, did not modify tests or substitute junctions. Recorded in `reports/fusion/frames_symlink_privileged_validation.md`; task-7 description updated; remains pending for Linux/macOS/privileged Windows.
- A3 alternate local weights probe (round675; zero API, same 10 non-blind images, default conf, 2 extra weights, blocks=[]): **chemeq25_yolo11n.pt** 7 boxes total, real EHS: ehs001 test_tube .342, ehs033 separatory_funnel .529, ehs037 test_tube_holder .54/.34, ehs005/017/027 0 boxes, heat/active 0 (still low recall); **heinsight_chemical.pt** 27 boxes all chemical-phase classes (Empty/Homo/Hetero/Residue/Solid), not a container/heat object detector. Neither is a silver bullet; A3 still needs human container/heat/active labels + domain training/open-vocab. See `reports/fusion/a3_extra_weights_probe.md`.
- A3 confidence sweep probe (round676; zero API, same 10 non-blind images, conf .25/.15/.10): **lab_items_yolo** boxes 9->10->13, nonempty stays 5/10; added only low-conf .226/.121 detections on ehs_033 + water_bath .108 on synth; ehs005/017 still 0, heat 0. **chemeq25** boxes 7->8->12, nonempty 5->5->7/10; at .10 adds ehs001 precision_balance .18/conical_flask .125/nessler_reagent_bottle .114, ehs027 burette_stand .125 (suspect FP), synth measuring_cylinder .129; ehs005/017 still 0, heat 0. Lowering confidence does not rescue real-EHS misses; need labels/domain training, no threshold tuning claim. See `reports/fusion/a3_conf_sweep_probe.md`.
- Dev reference-label provenance audit (round677) **corrects earlier wording**: `normal30_secondopinion_labels.csv` has 30 rows all `risk_type=normal` / `evidence=用户确认正常` / notes "用户最终判定C001-C024/C025-C048全部正常" -> the 4 normal shadow frames are **user-confirmed normal**; old mainline confirmed ppe/food on commons_006 and spill on commons_016 are old-pipeline false alarms, not label conflict. Hence B1f's 4/4 reagent candidates on those normal frames are **4 candidate-level false alarms against user-confirmed normal**. The 4 positive dev shadow references (`real_ehs_clear_verified_labels.csv`) all say "图内可验证；来源标签待用户确认" -> source labels not user-confirmed/gold; positive hit 1/4 or 0/4 is directional only, not true recall/miss proof. See `reports/fusion/dev_reference_label_provenance_audit.md`; wakeup brief corrected.
- Independent ChemEq25 test recheck (round683; read-only, existing weights, no training/tuning/split changes; CPU Ultralytics 8.4.226): **full clean test 445 images -> P .9493 / R .9635 / mAP@50 0.98585 / mAP50-95 .68554** (15.5s, ~28 ms/img inference); **nodup test 396 images -> P .9491 / R .9621 / mAP@50 0.98625 / mAP50-95 .68152** (13.4s). Reproduces original report 0.9859 / 0.9863 (nodup diff 0.00005) -> detector subgoal evidence independently confirmed on local test split; still ONLY 25-class equipment detection, NOT overall 90-class/risk acceptance. See `reports/fusion/chemeq25_independent_test_recheck.md`.
- Independent streaming fixed2 benchmark rerun (round684; same `data/web_video/video_ppe_persist.mp4`, `models/yolo11n.pt`, realtime/default queue2/slow settings; output copied under `reports/fusion/streaming_fixed2_recheck/`, original untouched): **status passed**, 113 processed/120 produced, **9.464 FPS**, p50 24.69ms, p95 **31.10ms**, drop 5.8%, events 1, validation PASS, target_1fps_met true. Original was 116 processed, 9.711 FPS, p95 29.67ms, drop3.3%; differences ~2-6% due CPU realtime scheduling/drop noise, **≥1 FPS reproduced**. Same caveats unchanged: one case, benchmark GT PPE labels, YOLO only person boxes, slow VLM/OCR/chemical paths simulated, sensor fusion unavailable -> NOT full real-risk-chain acceptance.
- Rollback drill (round686; detached git worktree at pre-night baseline 3221176, removed afterwards) **NOT fully green**: 1378 passed / 1 failed / 3 skipped / 2 xfailed. Only failure `tests/test_experience_dataset.py::test_manifest_matches_files`: `dataset/experience.json` worktree LF size 86025 != manifest bytes 87677 (main working tree has uncommitted CRLF version 87677, so main passes 1540 but a clean LF checkout per `.gitattributes eol=lf` fails). Pre-existing repo line-ending/manifest portability issue, not caused by night code; cannot claim rollback all-green until manifest/EOL normalization fixed and re-drilled. Worktree removed; no dataset/tests changed. See `reports/fusion/night_shift_rollback_drill.md`.
- EOL/manifest fix + second clean-worktree drill (round687): normalized `dataset/experience.json`/`experience_prompt.md` to canonical LF via existing `scripts/normalize_dataset_eol.py`; refreshed manifest bytes/sha (`86025/6d3675ab7f7dd462`, `14514/8b45c7492f522369`); made script write manifest as LF bytes; **main full 1540 passed/2 skipped/2 xfailed; `--check` idempotent no changes**; commit `470780b` (git diff content only manifest+script; data files match index LF). **Fresh clean worktree at HEAD 470780b: 1501 passed / 3 skipped / 2 xfailed, exit 0** -> current HEAD clean checkout green. Difference from main 1540 = 39 tests in **untracked legacy `tests/test_reagent_storage_rules.py` (+ untracked src)** absent from clean checkout, not failures; worktree had 3 skipped vs main2. Old baseline 3221176 clean checkout still has the historical manifest failure unless including this fix; production-level rollback switch not drilled. See `reports/fusion/night_shift_rollback_drill.md`.
- Track missing storage dependencies + final clean-worktree drill (round688): `a69ca1a` tracked `src/reagent_storage_rules.py` (sha256 `78d255ff5401e916...` matching storage pilot report) + `tests/test_reagent_storage_rules.py` (38 passed); `5849d92` tracked `scripts/storage_additive_shadow.py` + `reports/fusion/storage_additive_shadow.json/.md` + `storage_provenance_design.md` (secret scan 0; these are imported by the tracked storage pilot/tests and were missing from clean checkouts). **Fresh clean worktree at HEAD 5849d92: 1539 passed / 3 skipped / 2 xfailed, exit 0**; main at same time: 1540 passed / 2 skipped / 2 xfailed; total collected tests 1542 both (clean checkout has 1 extra skip, not failure). Tracked-test coverage now matches main; old baseline 3221176 still needs these fixes; production deployment switch/rollback drill not done.
- Tracked-Python import closure audit (round689, static AST): 356 parsable tracked Python files -> **0 local imports resolving only to untracked modules**; remaining 7 untracked `.py` are standalone data-prep/A3/eval utilities not imported by tracked code (build_chemeq25_clean, collect_targeted_data, eval_ds_single_call, eval_focused_ds_review, fetch_chemeq25_labels, probe_real_ehs_reagent, validate_chemeq25). Confirms clean-checkout local-import completeness after round688 fixes; does not cover runtime untracked data/models/GUI or symlink env. See `reports/fusion/night_shift_tracked_import_audit.md`.
- Provenance scripts tracked (round689 follow-up): those 7 scripts are referenced by tracked `run_manifest.json` files (including blind_v1 run manifest script lists; did NOT read labels/rerun blind) -> inspected (59,656 bytes, secret hits 0, no `real_ehs_blind_v1` path), committed unchanged in `65c8ece`. Clean-checkout provenance code now complete for tracked manifests; tests unaffected. See audit addendum.
- ChemEq25 split independence audit (round691, read-only manifest + dirs): manifest 4517 images, 4517 unique SHA256, **0 exact duplicate groups, 0 cross-split exact duplicates**; splits train **3179** / valid **893** / test **445**, actual images & labels counts match exactly; test annotations 690, nodup test dir 396 images; errors empty. Supports independence/reproducibility of the 25-class mAP@50 0.9859 subgoal; near-duplicate exclusion (49/445, dHash) is per old report and our nodup396 recheck still 0.98625; not overall/90-class/end-to-end acceptance. See `reports/fusion/chemeq25_split_independence_audit.md`.
- ChemEq25 dHash near-duplicate independent recheck (round692; same algorithm as tracked audit, 6.98s): test 445 -> min dHash <=2:12, <=5:**49**, <=8:86, <=16:162; kept >5 = **396**; kept filenames set **exactly equals** `data/chemeq25_v3_clean_test_nodup/images` (396), nodup_equals_keep_gt5=true; counts match old `near_duplicate_audit.json` exactly (old_counts equal; no overwrite of old audit). Together with round683 nodup396 mAP@50 0.98625 and round691 exact-SHA split audit -> 25-class detector subgoal evidence chain (manifest exact SHA + dHash near-dup exclusion + independent recompute) complete; still not overall acceptance. See `chemeq25_dhash_recheck.json` and audit addendum.
- User awake decisions (~11:40): A1 trust policy **2 allowed** (B+D immediately; A gated; C forbidden), independent vision provider via cheap relay **3 allowed**, prompt clean v2 **4 allowed** (still needs positive source label confirmation), A3 45-image manual labeling **1.B chosen** (contact sheets/template sent); GPT evolution report deferred to later GPT generation. Then first **A4 real independent-vision dev probe** (round701; NON-BLIND same 8 dev frames + same B1f prompt; Command Code relay `deepseek/deepseek-v4.1-flash`, temperature0, no max_tokens): first 8 HTTP attempts all 403 Cloudflare1010 due urllib UA (archived, 0 model output/tokens); with `User-Agent: python-requests/2.34.2` re-run **8/8 HTTP200, 8/8 parse, 8/8 strict_json, 0 truncation**, median **33.96s**, prompt10,934/completion27,694/total **38,628 tokens** (completion max4,337). Candidates on 8/8 frames (13 total): 4 user-confirmed normal -> **4/4 candidate FPs** (same problem); 4 positive source-label refs (non-gold) -> **3/4 hit** vs GLM B1f 1/4 (ehs028 missed flammable); gateway shadow: 7 rule_reentry_required / 6 human_review, **confirmed_findings=0, confirmed_emitted=false**. vs GLM B1f candidate sets equal 3/8, changed5/8; slot disagreement **13.82%** (differ63/only_a22/only_b249/unmatched271). Directional small-dev only; not acceptance; no blind_v1 touched; no default/pipeline change. See `a4_independent_vision_dev_probe.md` + gateway JSON.
- A1-D prototype implemented (round702; `src/crop_ocr_reentry.py` + **13 tests passed**; `a1_d_crop_ocr_reentry_prototype.md`): second-opinion crop request -> bounds-validated original-image crop -> caller local OCR reader -> only readable text (>=0.70, placeholders/low-conf rejected) becomes append-only `ocr` fact source `ocr_label` -> `apply_rule_reentry` -> deterministic risk rules. **Default shadow `allow_rule_upgrade=False`**: synthetic heat/fuel rules recompute `RR-FLAMMABLE-HEAT-001 confirmed/high` but NOT adopted (`applied=False`, `rule_upgrade_disabled`), base finding stays uncertain; explicit allow-upgrade test adopts with arbitration audit; no interpreter -> OCR text alone leaves rule uncertain (no guessed chemistry). Fail-closed on empty OCR (never infers missing label), low-conf/placeholder, timeout/error, out-of-bounds/inverted bbox, unknown item, max_crops, missing image; input facts/finding unchanged. Prototype only (fake OCR in unit tests; real RapidOCR crop end-to-end not yet run); default off/not wired; no blind touched.
- User A3 manual labels **#01–#15** received via WeChat, recorded verbatim in `a3_labeling_user_replies.md` + `a3_labeling_filled.csv` (45 rows; #16–#45 blank). No guessing: many/非常多 -> container_count_gt=unknown; #04 one equipment unclear whether container -> unknown; #06 "4（？）" -> unknown; #15 "人無遮擋" note only; numeric container rows7, unknown7, one blank; heat/active/label recorded as provided. **Evaluator bug fixed**: A3 baseline only ran 10 images; old `_scores` treated labeled images absent from baseline as pred0 -> FN. Now non-overlap images skip + `images_not_in_baseline`; added test -> `tests/test_a3_container_eval.py` 4 passed. Partial evaluation (`a3_container_recall_eval_partial.json`) overlaps only #01/#05: container numeric overlap only ehs001 gt8, lab pred0 -> FN8, COCO proxy pred2 -> TP2/FN6; heat gt0 for both -> uninformative; active heat not evaluated. **n=1 not an A3 recall conclusion**; need user labels #16–#45 + baseline rerun across identified images. Full regression **1554 passed / 2 skipped / 2 xfailed**. See `a3_human_label_progress.md`.
- A1-D real RapidOCR crop feasibility probe (round704; zero API, non-blind A4 8 frames; all 44 unique risk-bound object crops from A4 independent guard inventory): **only 1/44 crops had readable lines** (ehs003 o6, 75x119px: `碳酸` .987 / `CaC` .839; 2 lines), **43/44 no readable OCR text**; ~55s total (~1.25s/crop). The single readable object's VLM claim was already `label=readable, evidence=手写碳酸钙CaCO3标签可读` -> no new contradiction/facts from OCR; **0 new readable labels / no OCR-derived identity-hazard fact**. Therefore A1-D currently has no real material/yield evidence on A4 candidate boxes; would need high-res or label-focused zoom crops; do NOT expand or wire default. Prototype still shadow-only/off; no blind_v1; not accuracy. See `a1_d_real_ocr_crop_probe.md` + prototype addendum.
- A4 second-opinion gateway replay (round705; zero API, same 8 non-blind dev frames; `a4_second_opinion_gateway_replay.json/.md`): single GLM 7 candidates (human5/reentry2; ehs044 no_candidate); single independent 13 (reentry7/human6); **GLM primary + independent second**: still 7 candidates, decisions unchanged, second_used 7 frames, **independent-only candidate types surfaced 0/6** (gap: second_guard only marks divergence on primary candidates; no union); **IND primary + GLM second**: 13 candidates, rule_reentry4/**human_review9** (A4 divergence moved 3 candidates to human: ehs003 spill, ehs014 food, commons006 ppe); all four directions **confirmed_findings=0/confirmed_emitted=false**. Need explicit union or independent primary to surface independent-only candidates; do not claim adding second_guard improves recall. Shadow/directional only; defaults unchanged; no blind.
- A4 candidate-union option implemented (round706; **default off**: `DEFAULT_CFG['a4_candidate_union']=False`, existing behavior unchanged): when enabled + second guard status=ok, primary candidates gated as before; second-only candidates evaluated with second guard's own inventory/class_checks, A4 divergence or unverified second-only -> human_review (never reentry/confirmed); invalid second ignored for A4/union (fixes divergence regression); invalid primary still abstains; inputs untouched. `tests/test_fact_candidate_gateway.py` **22->27 passed** (5 union tests). Real 8-frame replay with union (`GLM primary + IND second, union on`): **13 candidates = human_review 11 / rule_reentry 2** (primary 7 candidates unchanged; **independent-only candidate types surfaced 6/6**, all human); confirmed0 invariant holds; contrast independent primary (reentry4/human9). Union closes the lost-candidate gap safely but adds only human-review candidates, not automated recall/accuracy; report updated. A3 user clarified “非常多/很多” ≈ screen 10+ estimated: recorded in notes for #02/#05/#07/#12/#13, numeric still unknown (estimate not exact GT). See `a4_second_opinion_gateway_replay.md` + `a3_human_label_progress.md`.
- A2 real active-evidence mini pilot (round707; non-blind 2 bound candidate crops; cheap relay Command Code deepseek-v4.1-flash; **facts-only evaluator=None => changed=False, no rule reentry**): 2/2 executed, with_facts_patch=2, audit=adopt, no errors; total **1747 tokens**; commons016 reagent crop (160x56, llm4.8s, 782 tok) -> label_status=illegible conf.90, evidence “机械臂/设备遮挡、标签无法辨认” (still supports label risk; does not resolve user-confirmed-normal FP); ehs044 spill crop (78x130, llm10.2s, 965 tok) -> “纸箱堆叠、标签文字不可辨、未见液体泄漏、阻塞通道裁剪图无法判断” conf.78. **Gaps recorded**: (1) one generic label schema misused for spill -> need risk-type-specific fact schema; (2) active_evidence internal budget tokens 194/199 vs actual API usage 782/965 due raw-string callback not returning usage (next callback should return parsed mapping+usage). n=2 non-blind dev, no GT/accuracy/yield claim; no defaults touched; no blind. See `a2_active_evidence_dev_pilot.md`.
- A2 pilot v2 fixed gaps + clean-worktree check (round708): archived v1; risk-type-specific facts schema (reagent label fields; spill liquid_or_spill_visible/obstruction_visible/blocks_path) and callback returns parsed mapping+usage. Rerun same 2 non-blind crops: **2/2 executed, 2/2 facts_patch, no errors, changed=False, total1596 tokens** (llm6.48s/5.40s). commons016 reagent: label_status=illegible conf.85 (still supports label risk, does not resolve user-normal FP); ehs044 spill: **liquid_or_spill_visible=false, obstruction_visible=true, blocks_path=unknown conf.85**, evidence “堆叠纸箱，未见液体，视野受限无法判断阻塞通道”. Budget tokens now 914/985 vs actual API total764/832 (conservative overcount ~150 from estimated prompt + usage total; no order-of-magnitude undercount). Still facts-only/no evaluator/no GT/no default/blind; proves chain/schema only, not A2 yield. **Clean worktree at HEAD d5ecb3b (after A4 union gateway code): 1558 passed / 3 skipped / 2 xfailed exit0**; main 1559 passed/2 skipped; total1561 both.
- A3 real human-labeled partial scene-count eval (round709; zero API; 13 images #01–#03/#05–#14 with numeric container or heat labels; lanes same default conf, env A3_MIN_AVAIL_GB=1.0, blocks=0; new `a3_labeled_lanes_13.json` / `a3_labeled_scene_eval_15.json/.md`, script `a3_labeled_lane_eval.py`): **container n=7 numeric rows**: `lab_items_yolo` TP3/FP0/FN28 -> P1.0/**R0.0968 (9.68%)**/F1 .1765 (ehs003 3/16; ehs001/010/014 zero; three zero-gt correct); `yolo11n COCO proxy` TP18/FP0/FN13 -> P1.0/**R0.5806 (58.06%)**/F1 .7347 (ehs001 2/8, ehs003 13/16, ehs014 3/4; ehs010 0/3). **heat n=13 numeric rows** (positive ehs006/008/010 each1): lab_items TP0/FP0/**FN3 -> R0.0** (all 3 heat sources missed; 10 zero-gt correct); active heat has no baseline output -> not evaluated. **Scene count-level coarse only, not bbox IoU; n=7/13 partial, user single-labeled non-blind dev #01–#15; not full 45/A3 acceptance**; previous n=1 baseline-only partial superseded for reference. No thresholds/training/blind touched. See `a3_human_label_progress.md`.
- User WeChat adjudication for **bv2_0027** (“buildv20027選第二個ai的回答”): row first=partial/second=no/kimi=yes → recorded **second pass=no**, risk_type empty, human_evidence_visual=“药品柜内瓶装试剂有标签且摆放较整齐（用户微信选第二AI/second pass回答的表述）”, reviewer=user-wechat, reviewed_at 2026-12-19 12:51 +08:00; raw reply appended `human_reply_log.md`. Hard25 now **25/25 human rows filled**; no-label remains **10/22** (top10 done, 12 P2 pending). Only human columns edited; read-only first/second/kimi unchanged; **authorization still pending, not frozen, non-gold**; task-1/task-2 completed on board, new task-54 for 12 P2.
- Clean prompt v2 FP-only pilot (round712; user-approved; **only 4 user-confirmed normal images commons006/016/021/042**, Command Code `deepseek/deepseek-v4.1-flash`; prompt 3312 chars/sha16 62fe5d87b0d046b9, B1F+B1h constraints without leaked comment + self-consistent example; pre-registered continue<=1/4 candidates, stop>1/4): **4/4 HTTP200, 4/4 parse, 4/4 strict_json, 0 truncation**; completion max6653; total **26,552 tokens**; median **54.9s/image**. Normal **candidate frames 4/4 -> 2/4** (commons006/016 still ppe_missing+reagent_management; commons021/042 no candidates, with ppe/reagent=unable_to_check rather than false checked_not_found); 4 candidates total. Pre-registered **go_no_go=stop_no_expansion** (>1/4) → **no positive test, no expansion, no FPR/accuracy claim**, no default replacement; raw responses in `prompt_clean_v2_normal_fp_pilot_work`. See report.
- A3 human labels completed **#16–#45** (user WeChat): filled **45/45 rows**; 37 numeric container rows (7 approximate ≈ rows flagged `approx_user_wechat` & notes) / 7 unknown / 1 blank (#15); 43 numeric heat rows; active heat true only #43 (and #08 earlier), others false. Raw lines in `a3_labeling_user_replies.md`. **A3 43-image local lane eval (env A3_MIN_AVAIL_GB=1.0, blocks=0)**: container n=37 (GT sum incl≈): `lab_items_yolo` **TP12/FP2/FN229 → P0.8571/R0.0498/F1 0.0941**; COCO proxy **TP86/FP1/FN155 → P0.9885/R0.3568/F1 0.5244**; heat n=43 (GT positive 10): lab **TP0/FP0/FN10 → R0.0**; active heat still not evaluated. Scene-count coarse only, not bbox IoU; approximate GT limits; non-blind dev single-label, not acceptance. Artifacts `a3_labeled_lanes_43.json`, `a3_labeled_scene_eval_45.json/.md`; old 13-image partial `_13/_15` preserved. See `a3_human_label_progress.md`.
- No-label P2 **#11–#22** user statuses recorded: no 11 / partial 6 / yes 5 (top10 earlier yes2/partial4/no4 → total no_label **22/22 human_visual_status: yes5/partial6/no11**); human_risk_type/evidence only where user provided; 5 yes/partial rows missing detail (bv2_0088, bv2_0033, bv2_0012, bv2_0030, bv2_0144) left blank (no AI backfill). Hard25 25/25 + no_label 22/22 → unique human-covered **43/147**. **0097 cross-table conflict discovered**: hard25=no vs no_label=partial; excluded as `conflict_pending`.
- Blind_v2 freeze per user WeChat “nolabel再發給我一次，buildv2可以先凍結” + readiness audit: **strict protocol frozen_labels/freeze_manifest are 0 eligible rows** (source authorization 147/147 pending_permission; human coverage 43/147; 7 yes/partial rows lack human type/evidence; 0097 conflict; 104 provisional-only never human-reviewed) → **did NOT fabricate protocol gold artifacts**. Created versioned **internal-only snapshot** `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override/` (147 rows snapshot_labels.csv, snapshot_manifest.json, AUTHORIZATION_DECISION.md, README, SHA256SUMS) via `scripts/build_blind_v2_snapshot.py`: human merged status counts **no26/partial7/yes9/conflict_pending1**, provisional-only104, merged yes96/partial24/no26/conflict1; `is_gold=false`, `blind_metric_eligible=false`, `public_release_allowed=false`, `source_authorization` 147 pending; `human_detail_missing`7; `model_run_count=0`. Snapshot is internal versioned freeze only; strict gold freeze pending. Audit report `blindv2_human_review_readiness.md`; human reply log updated; user confirmation “确认吧确认吧” recorded for pending confirmations (4 dev positive source labels as dev reference only, not gold; 0097 still conflict_pending).
- Swarm round713: 8 tasks/teammates in flight (task55 A2 rule evaluator, task56 A4 union adversarial review, task57 A3 label ingest CLI [reassigned after first agent context-drop], task58 clean-v2 postmortem, task59 A3/A4 partial stats CI, task60 blind_v2 readiness DONE, task61 A3 full45 error analysis, task62 A4 normal30 independent probe via commandcode). Lead will review/commit their artifacts; not all included in this commit.
- Final acceptance Gap Register refreshed to 12:45 snapshot (`acceptance_gap_register.md`): incorporates user approvals (A1 B+D/A gated/C off, independent provider cheap relay, clean v2 pending positive source labels), A3 #01–#15 partial real human-labeled metrics (container lab R9.68%/COCO proxy R58.06%/heat R0%; n=7/13 partial), A4 independent real run/union results, A1-D real OCR negative, A2 v2 pilot facts-only, 1559 main / clean worktree d5ecb3b 1558 exit0, updated blockers/next steps. Overall NO-GO unchanged.
- B1f->A1 adapter zero-API replay addendum committed (6a24849): applied=0 on all 8 B1f frames; reagent_r1 produced items+reagent_checks but rule candidate was not adoptable (untrusted second_opinion_vlm trust gate); no upgrade.
- blind_v2 human-review inputs: hard-disagreement contact sheet (`2ab038e`), blank review template (`62a32b9`), and prioritized provisional-no miss-review queue (`b28fb32`). These are **not** gold or new blind results.
- Full regression at last run: main **1559 passed / 2 skipped / 2 xfailed**; clean worktree at HEAD `d5ecb3b` **1558 passed / 3 skipped / 2 xfailed exit0** (total collected1561 both); A3 labels/43-image eval, no-label fills, blind_v2 internal snapshot add data/scripts/reports only, no src/tests changes; swarm agent code/tests to be integrated next.

## Rollback

1. Disable opt-in flags: unset `RISK_FORECAST_ENABLED`, `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`.
2. To return to tagged week-1 artifact: `git checkout v0.1.0-week1-20261218` and use the tagged release zip / manifest; 1218noon is a separate branch with extra fixes.
3. Do not use blind_v1 to tune; it remains frozen FAIL (42.11% miss). blind_v2 provisional labels must not be used as gold until human review + authorization.


## Swarm round713（13:00–13:45，用户授权Command Code额度+keepawake；多同事并行，Lead逐项复跑/提交）

- 用户微信指令：“nolabel再發給我一次，buildv2可以先凍結”；“确认吧确认吧…全部走command code…效率至上”。4张dev正例来源标签按用户确认记为**dev参考正例（仍非盲测金标）**；0097跨表冲突仍conflict_pending（不替用户选）。
- **A3 45/45 人工标注完成**：37容器数值图（含7≈近似）/43热源数值图；43图local lanes blocks0。**容器 lab_items TP12/FP2/FN229 P.8571/R4.98%/F1.0941**（GT=241=12+229；旧误写243已修正）；**COCO proxy TP86/FP1/FN155 P.9885/R35.68%/F1.5244**；**热源 lab TP0/FP0/FN10 R0%**；active heat未评测。Lead补算全量CI addendum：lab image-cluster bootstrap95 [1.42,8.76]%; COCO [21.30,55.15]%; 热源two-sided CP95 [0,30.85]%；排除7行≈后lab5.77%(6/104)、COCO49.04%(51/104)、热源0%(0/6)。场景计数粗评、含≈GT、非bbox IoU/非验收。报告 `a3_full45_error_analysis.md`：lab仅5/26正例图命中，35/23两图占38%GT；映射非根因；下一步真实EHS对象级bbox+域微调/热源专项/open-vocab试点，别继续降阈值。
- **A2 rules evaluator prototype (task55, a2-rule-evaluator2接手)**: `src/active_evidence_rule_evaluator.py` + `tests/test_active_evidence_rule_evaluator.py` **41/41**（+active_evidence17/17=58）；严格shadow/only rules authoritative/no direct write/fail-closed；合成测试，无真实API收益；报告 `a2_rule_evaluator_prototype.md`.
- **A4 union adversarial fix (task56)**: `tests/test_a4_union_review.py` **244 tests**（原15 strict xfail全部转正式通过）；修复 `src/fact_candidate_gateway.py` BUG1 `_merge_cfg`布尔解析、BUG2 `_usable_second`要求status ok+class_checks非空合法、BUG3 risk_candidates严格list[str]去重否则fail-closed、BUG4 `_enforce`幂等/账目/禁止字段；271 passed（+既有gateway27）；387关联测试；A4 replay totals不变、union13候选=human11/reentry2、confirmed0。残余边界见 `a4_union_adversarial_review.md`（未知/大小写risk_type等）。
- **A3 label ingest CLI (task57, a3-label-ingest2接手)**: `scripts/record_a3_user_labels.py` + `tests/test_a3_record_user_labels.py` **48 passed**；dry-run默认/--apply/--overwrite；不猜=未知/近似注记；报告 `a3_label_ingest_tool.md`.
- **Guard confidence+abstention prototype (task63)**: `src/abstention_confidence_gate.py`, `tests/test_abstention_confidence_gate.py` **26 passed**, `scripts/guard_abstention_replay.py` zero-API回放20帧：clean v2候选槽 **4R/0H→1R/3H**（3个仅conf0.5对象支撑→human_review；006 ppe conf0.9保留reentry）；021/042→`no_candidate_with_abstention`（不再静默正常）；A4独立B1f 13槽 **7R/6H→3R/10H**；GLM B1f 7槽不变+ehs044 guard-flagged；**confirmed_findings=0/confirmed_true=0/禁止decision=0, invariants20/20真**。只读回放不改gateway/default；报告 `guard_abstention_confidence_replay.md`.
- **clean v2 postmortem (task58)**: 维持stop_no_expansion；4/4→2/4候选帧中，1个policy边界(006 ppe)+3个low-conf(0.5)槽；021/042无候选是弃权（unable），非核清；未测正例，不能宣称FPR/召回保持。报告 `prompt_clean_v2_postmortem.md`.
- **A3/A4 stats CI (task59)**: 初版主审为旧n7/13（报告 `a3_a4_partial_ci_review.md`，保留历史）；Lead以全量n37/43补 `a3_full45_ci_addendum.md`（见上）；不把多容器图当独立样本。
- **blind_v2 readiness (task60) + internal snapshot**: 严格协议gold0行合格；已封内部版本化快照 `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override/`（147行/`is_gold=false`/`blind_metric_eligible=false`/`public_release_allowed=false`；human statuses no26/partial7/yes9/conflict1；merged yes96/partial24/no26/conflict1；detail_missing7；source auth147 pending；model_run0）；未创建协议frozen_labels/freeze_manifest。审计 `blindv2_human_review_readiness.md`；授权记录 `AUTHORIZATION_DECISION.md`；`human_reply_log.md`更新。
- **A4 independent normal30 probe (task62 takeover by Lead)**: pilot 5/5 HTTP200/parse、**5/5用户确认正常图全有候选**（8候选槽；gateway rule4/human4、confirmed0；tokens22,029；5/5 parse0截断）；full stage后台续跑剩余25张中（截至本轮14/30无429）；非盲dev、用户确认正常、单次temp0，不能宣称FPR验收。脚本 `scripts/a4_normal30_independent_probe.py`（由原同事写，Lead续跑）；报告待full完成后生成。
- **回归**：主树全量 **1918 passed / 2 skipped / 2 xfailed**（含上述新增41+48+244+26=359 tests）；**干净worktree HEAD `b5dcab7`：1917 passed / 3 skipped / 2 xfailed，exit0**（总收集1920一致；纯测试代码/配置回滚全绿）。所有新模块默认off/未接主pipeline；不碰blind_v1/blind_v2运行；未改权重；新增Command Code同事仅做上述零API/评估任务。


## 13:50 终局补充：A4 normal30扩大评估 & swarm全部收工
- **A4独立视觉 normal30（Command Code DeepSeek V4.1 Flash，同B1f提示）全量完成**（`a4_normal30_independent_probe.json/.md`；30/30执行、28 HTTP200/parse、**2帧HTTP400逻辑失败→abstain** commons054/055；0截断；总tokens **122,432**，中位39.1s、p95 65.1s、总时长19m；HTTP尝试33/45、429=0）：**用户确认正常30图中22帧出候选**（22/28可解析=78.6%；候选槽28：reagent_management22、ppe_missing4、spill_or_obstruction2）；gateway槽 **rule_reentry_required16 / human_review12**；**confirmed_findings=0、confirmed_emitted_any=false、inputs_modified=false、second_model_used=false**；guard人审4帧(042/054/055/066)；2帧violation(042/066 confidence_offanchor×4)。**结论：独立视觉在此正常dev集候选FP方向严重，不能当FPR/验收；2失败按abstain不混入。**
- **swarm全部收工**：running=0、task board无in_progress。完成 tasks 55-63：A2 evaluator(41 tests)、A4 union对抗+修复(244 tests、fix4 bug；271总)、A3 ingest CLI(48)、clean-v2 postmortem、stats CI(初版+Lead全量CI附页)、blindv2 readiness+内部快照、A3 45图错误分析、A4 normal30评估、guard置信门/abstention(26 tests/replay20帧)。3个原同事因上下文耗尽掉线（a2-rule-evaluator/a3-label-ingest/a4-normal30-probe）均由后继a2-rule-evaluator2/a3-label-ingest2/Lead接手完成，产物已入库；审计中其旧身份仍标noncompliant（历史事实，不掩盖）。
- **最新回归**：主树 **1918 passed / 2 skipped / 2 xfailed**；干净worktree HEAD `b5dcab7` **1917 passed / 3 skipped / 2 xfailed exit0**（总计1920一致）；之后仅新增A4 normal30脚本/报告(无tests/src变更)。**整体仍NO-GO**：真实风险漏报<10%未达/无新盲测，blind_v2只是一版内部非金标快照，不能当最终验收；A3真实人工部分指标远低于90%/不漏报<10%。


## 14:20–14:25 零样本二路：chemeq25全43图 + YOLO-World开放词表（均NO-GO；宽泛prompt为post-hoc线索）
- **chemeq25全43图**（本地models/chemeq25_yolo11n.pt，默认conf0.25/imgsz640/CPU；实测类名酒精灯为 alcohol_lamp 不是 Spirit_Lamp；17容器/1热源）：容器单lane TP6/FP2/FN235 → P.75/R2.49%；与lab_items联合乐观TP18=7.47%、保守TP16=6.64%；热源0/10；**NO-GO**（关闭直推lane）。报告 `a3_chemeq25_full43_probe.md`。
- **YOLO-World v2 small开放词表**（yolov8s-worldv2.pt 25.9MB经gh-proxy下载到仓外tmp；sha`9b2c17ab…`；本地CPU、conf0.25/imgsz640；43图总推理2.6s）：预注册prompt（reagent bottle/glass bottle/chemical bottle/beaker/flask/test tube/graduated cylinder + 4 heat）→容器 **TP1/FP0/FN240 R0.41%**；热源 **TP2/FP0/FN8 R20%**（hot plate@#06、alcohol lamp@#39）；**NO-GO**。
- **Post-hoc prompt敏感性（仅诊断，不替换预注册NO-GO；跨类IoU0.5 NMS）**：宽泛prompt `bottle/jar/vial/beaker/flask/test tube/cylinder+heat` →容器 **TP60/FP2/FN181 R24.9%**；`lab_terms`（storage bottle/bottle/jar/beaker/flask等）→ **TP64/FP4/FN177 P94.1%/R26.56%/F1.412**，anyhit18/26，零容器GT仅1图1框；buckets 1–3=38.5%、4–10=25.0%、>10=25.2%；热源仍2/10。**generic "bottle"远比"reagent/glass bottle"强**（0.41%→26.6%）→prompt措辞敏感，但仍是post-hoc调prompt（dev标签选prompt），不能当Go。
- **union诊断（无框去重）**：lab_items+COCO proxy+YW(lab_terms) 容器 乐观TP130/241=53.9%（上限高估），保守TP92/241=38.2%；仍<Go线60%。normal30上YW lab_terms容器检出15/30帧、热源3/30（normal无容器GT，不能叫FPR；仅观测）。报告 `a3_openvocab_world_probe.md` + `a3_openvocab_world_prompt_sensitivity.json`。
- 结论：三条零样本路线均未达Go；继续推进真实EHS对象级bbox标注+域微调/热源专项（若要再测开放词表，下一轮应框级融合/更大模型/独立holdout，不能用本次dev标签选prompt后的数字宣称收益）。no src/tests changes（主树1918/干净1917验证保持）。


## 14:25–14:35 YOLO-World v2 更大模型（m/l）post-hoc扩试 — 仍NO-GO，关闭零样本路线
- 下载到仓外tmp：`yolov8m-worldv2.pt` 57,233,192B sha`b614d33a…`；`yolov8l-worldv2.6`? 实际`yolov8l-worldv2.pt` 94,224,632B sha`276b618c…`（均gh-proxy，未入库权重）。
- 43图同评估（conf0.25/imgsz640/CPU；NMS IoU0.5；post-hoc prompt sets；非预注册/非验收）：**m:lab_terms容器 TP71/FP6/FN170 R29.46% anyhit18/26，buckets 38.5/30.4/27.7，零GT0框；热源0/10**；m:broad R26.56%。**l:lab_terms容器 TP85/FP4/FN156 R35.27%，anyhit22/26，buckets 46.2/39.3/32.1，零GT0框；热源1/10(hot plate)**；l:broad R29.88%。均**NO-GO**（R<60%，4–10桶<50%，热源<5/10）。
- Post-hoc联合（无框去重；lab+COCO+YW large）：**l:lab_terms 乐观TP140/241=58.09%、保守TP99/241=41.08%，anyhit保守22/26**；m 乐观53.53%/保守38.59%；仍<60% Go线。**结论：零样本单模型/大模型/联合作最佳界仍不达标→关闭开放词表直推路线**，不再继续prompt/模型刷dev；下一步必须真实EHS对象级bbox标注+域微调/热源专项（或仅以独立holdout重开）。
- 报告 `a3_openvocab_world_large_probe.md` + json（含逐图框dets，可作后续bbox提案/框级融合输入）；脚本 `scripts/a3_openvocab_world_large_probe.py`。无src/tests变化。


## 14:40 框级容器proposal ensemble + 对象级bbox人审小表（Lead本地零API）
- 三模型框并集：COCO代理(yolo11n bottle/cup/wine glass) + lab_items容器组 + YOLO-World v2 large lab_terms；conf0.25/imgsz640/CPU；跨源贪心NMS IoU0.5。容器37图：pred127，**TP114/FP13/FN127 → P89.8%/R47.3%/F1.6196**，anyhit22/26；零GT 2图2框；桶 1–3=57.7%、4–10=46.4%、>10=45.9%。首次超过单lane（COCO35.68%、YW l35.27%、lab4.98%），但**仍<Go线R60%/4–10桶50%**；无bbox GT、FP为pred-gt差、可能含重复框→非mAP/非验收；不调阈值/不训练/不碰blind。
- 生成 `a3_bbox_proposals.json/.md`（逐图框坐标/来源/编号）与 `a3_bbox_mini_sheet_01.png`（2×2：#19 gt2/2框、#28 gt3/3框、#41 gt3/2框、#45 gt2/4框；黄框编号），**已发用户确认哪些编号是容器/不是或重复/漏几个**；`a3_bbox_mini_sheet_01.md`记录映射+待用户回复。未确认前不当对象级GT/不用于训练。


## 14:35–14:40 热源开放词表专项（YOLO-World l）— 零样本热源停
- 只保留热源prompt（4组：broad alcohol lamp/spirit lamp/burner/flame/fire/hot plate/heating mantle；specific lit alcohol lamp/blue flame/…；lab alcohol burner/heating plate/water bath…；objects 10词）；l模型 conf0.25/imgsz640/CPU/跨类NMS0.5；43热源数值图GT10/8正例。
- 4组均 **TP1/10、anyhit1/8、pred仅1（#06 hot plate conf0.29–0.34）、零热源FP0/35**；#08/#10/#33/#34/#35/#39/#43全部0框（#43 3热源全漏）。**远<Go线5/10→停止热源零样本prompt路线**；不能当active heat/温控风险证据。
- 报告 `a3_openvocab_heat_prompts_probe.md/.json`。下一步热源专项标注/微调；未碰blind/默认/训练。


## 14:40–14:45 框级ensemble NMS阈值敏感性（post-hoc，不改主0.5）
- 原始框已入库 `a3_bbox_proposals.json`（含每图raw_boxes/三源）；NMS IoU阈值扫描：0.3 R45.64%、0.4 46.47%、**0.5主 47.30%**、0.6 48.13%、0.7 48.96%、**0.8 50.62%**（P89.05/F1.6455/anyhit22/26，buckets 61.5/50.0/49.1，零GT2图2框）；0.8仍<容器R60% Go线；高阈值保留更多重叠框（可能同物重复），且无bbox GT验证，不能据此改默认/宣称验收。主结果0.5不变；下一步仍需对象级bbox GT/微调。


## 14:50–15:00 更强COCO proxy + 全teacher框池 → 容器Go三项首次满足（post-hoc dev）
- 下载仓外tmp：`coco_yolo11s.pt`19,313,732B sha`85a76fe8…`、`coco_yolo11m.pt`40,684,120B sha`d5ffc1a6…`、`coco_yolo11l.pt`51,387,343B sha`9ebd0e09…`（gh-proxy；未入库权重）。
- COCO proxy单lane（43图，37容器GT241）：**nano R35.68%/P98.85/零GT0**；**s TP116/FP3/FN125 P97.48%/R48.13%/F1.6444/anyhit19/26/零GT0**；m R40.66%；l R36.93%。COCO四模型n+s+m+l合并NMS0.5：TP141/FP6/FN100 P95.92%/R58.51%/F1.7268/零GT0/桶50.0/41.1/66.0（容器R仍略<60）。
- **V2 teacher pool = COCO n/s/m/l + YW l/m（lab_terms+broad；排除lab_items）**，NMS0.5：**TP151/FP19/FN90 P88.82%/R62.66%/F1.7348；anyhit23/26；零GT FP0图0框；桶1–3=65.38%、4–10=50.0%、>10=66.67%**。**容器Go三项（R≥60、4–10≥50、零GT≤1）首次全部满足**；但heat仍0–1/10、sampled box validity≥80%未验证、无bbox GT/post-hoc dev → **只有容器子项部分Go，整体NO-GO/非验收**。加回lab_items→R63.9但零GT2图2框（#20/#38 lab FP）→排除。
- V2小表 `a3_bbox_mini_sheet_02_v2.png`（#14 4框/gt4、#19 2/2、#28 2/3、#42 4/5；绿色编号候选框）已发用户确认哪些是容器/重复/漏几个，替代上一张；`a3_bbox_mini_sheet_02_v2.md`记录。用户确认前不当对象级GT/不用于训练/不宣称mAP。
- 文件：`a3_coco_large_proxy_probe.py/.json/.md`、`a3_bbox_proposals_v2.json/.md`、`a3_coco_large_proxy_subset_ablation.json`、`a3_bbox_extended_teacher_sweep.json`。无src/tests/默认改动；主树1918/干净1917回归保持。


## 15:00–15:10 热源低置信诊断与低阈值扫描（YW l；post-hoc dev，不改默认）
- 8热源正例图 conf0.01诊断：lab_items heat 11类全无框；chemeq only #39 alcohol_lamp0.022；YW l H4 10热源词有信号（#06 hot plate0.355、#33 alcohol lamp0.133、#39 hot plate0.168/alcohol lamp0.081、#43 alcohol lamp0.091、#10 heating mantle0.053、#35 alcohol lamp0.048；#08/#34近0）。
- 全43图离线阈值扫描（conf0.01缓存，跨类NMS0.5；GT10/8正例）：**0.02 TP7/10 R70% anyhit7/8 pred25 zeroHeatFP9图12框**；0.03 TP6/10 R60% zeroHeatFP5/6；**0.05 TP5/10 R50% anyhit5/8 pred11 zeroHeatFP4/5**；0.08 TP4/10 zeroHeatFP3/3；**0.10 TP3/10 R30% anyhit3/8 pred4 zeroHeatFP1/1**；0.15 TP2/10 FP0；0.25 TP1/10 FP0。
- 说明：低阈值确有热源信号，但高召回伴随大量零热源误报；0.10精度高但R30%。仅post-hoc dev、非验收/未改默认；下一步只能做“低阈值候选→安全门/人审/第二意见复核”试点或热源专项标注/微调。报告 `a3_openvocab_heat_lowconf_sweep.md/.json` + `a3_heat_lowconf_diagnostic.json`。


## 15:10–15:20 热源低阈值候选 → 独立VLM裁切复核 pilot（Command Code；非盲dev）
- 候选：YW l H4 conf0.05/跨类NMS0.5 on 43图 → 11框（5正例图：#06/#10/#33/#39×2/#43；4零热源图5框：#14×2/#26/#28/#45）。扩边30%裁切，VLM `deepseek/deepseek-v4.1-flash` 只看裁切、不告诉检测器类别，输出 heat_source_visible true/false/unclear。
- 结果：**11/11调用ok、11/11 parse、0截断；true0/false6/unclear5；tokens7,784；中位5.6s/图**。**false6 =全部5个零热源误报框 + 正例#33**；unclear5=#06/#10/#39×2/#43（全部正例图）。原始候选5/10→**auto_true_or_unclear(人审路由)4/10，零热源FP4→0图0框；auto_true=0**。
- 结论：VLM安全门能清掉全部零热源误报，但也误杀1个正例且无法自动确认任何热源；候选/人审召回4/10<热源Go线5/10，auto0。只作shadow/人审分诊可行性证据，**不改默认/不当验收**；active heat user true仅#08/#43，本轮仅#43 unclear命中、#08未命中→active heat仍不可靠。报告 `heat_lowconf_vlm_verifier_pilot.md/.json` + work/crops/raw；零API以外的模型服务调用已记录，Key未写。


## 15:20–15:30 V2多模型proposal ensemble 的CPU延迟/FPS硬约束审查（10图）
- 10张代表性A3图(#01–#10)；ultralytics CPU conf0.25/imgsz640；模型预加载后纯predict；顺序；不含解码/guard/gateway/rules/IO；非完整流式基准。
- 单模型：COCO n mean45.6ms(21.9FPS)、s 78.9ms(12.7)、m 180.6ms(5.5)、l 238.5ms(4.2)、YW l 359.2ms(2.8)；**V2池(n+s+m+l+YW l)顺序 mean903ms/median857/p95934 → 1.11 FPS（检测only）**；COCO四模型 mean543.6ms=1.84FPS。
- **结论**：V2检测单独仅勉强≥1FPS、无余量；加取图/解码/guard/gateway/规则/视频IO大概率<1FPS → **V2只能离线/异步proposal或按需复核，不能作≥1FPS监控流默认/不能宣称流式验收**。流式主线仍用轻量单模型（既有streaming证据9.46FPS独立旧测，不在本轮重跑）；若继续，需测并行/降模型组合或只把V2用于异步triage。报告 `a3_v2_ensemble_fps_benchmark.md/.json`。


## 15:30–15:40 V2并行推理小试 — 并行不救FPS，固定离线/异步
- 同进程ThreadPool 5模型并行（torch4线程/模型；10图）：**mean1152.5ms/median963.9/p951484.5 → 0.868FPS**；同条件下顺序 mean899.2ms/median893.4/p95978.9 →1.112FPS。并行更慢（CPU线程超订/竞争），顺序/并行都只有~1.1FPS检测only无全链余量→V2固定离线/异步proposal，不可作≥1FPS流式默认/验收；全流式未测。报告 `a3_v2_parallel_fps_benchmark.md/.json` + script `a3_v2_parallel_fps_benchmark.py`。


## 15:40–15:55 轻量容器ensemble（COCO-s+YW-s）— 首个兼顾FPS的容器候选
- 同37容器GT图（post-hoc dev）、conf.25/imgsz640/CPU、NMS0.5：**COCO-s单lane R48.13%/P97.48/F1.6444/anyhit19/26/零GT0，延迟78.9ms→12.7FPS**；**COCO n+s R52.28%/P97.67/F1.6811/零GT0/anyhit19，估计124.5ms→8.0FPS**；**COCO n+s+YW-s(lab_terms) R54.36%/P94.24/F1.6895/anyhit19/零GT1图1框，估计219.6ms→4.55FPS**；YW-s单lane R26.56%。
- 对比V2（R62.66但1.1FPS检测only）低~8pp，但**检测延迟足以支持流式**，远优于现流式COCO nano代理R35.68；仍<60% R/4–10桶42.86<50% Go线、零GT1/1、无bbox GT/post-hoc dev →非验收。下一步建议：把COCO n+s(或+YW-s)作为**流式影子容器lane**跑现有streaming benchmark验证全链≥1FPS，再决定是否替换/并行；不改默认前先影子。报告 `a3_lightweight_ensemble_probe.md` + json。无src/tests/default变更。


## 15:55–16:10 真实项目视频×真实YOLO全链流式影子benchmark（nano vs COCO-s）
- 输入真实 `data/web_video/video_spill_persist.mp4`；`scripts/benchmark_streaming.py --video ... --detector yolo --weights <abs> --max-frames 90`；real-time；真实Ultralytics detector+ByteTrack+rules+fusion+slow路径模拟。
- **nano baseline**：processed78/90、dropped12(13.3%)、analysis_fps **8.72**、lat p50 33.2/p95 42.8ms、validation全true、benchmark_passed true。**COCO-s**：processed83/90、dropped7(7.8%)、analysis_fps **9.24**、lat p50 77.1/p95 131.4ms、validation全true、benchmark_passed true。
- 两者全链≥1FPS（~9×余量）；COCO-s单帧较慢但本run丢帧更少/处理更多（短run抖动，不宣称普遍更快）。A3 COCO-s容器R48.13%/P97.48/零GT0 vs nano35.68% → **COCO-s可作流式容器proxy替换/并行影子候选；仍<60% R等Go线、无bbox验证→非验收，不改默认**。限制：仅1段视频90帧、sensor fusion unavailable、slow模拟、benchmark不测精度。
- 发现：`benchmark_streaming.py --synthetic --detector yolo`的synthetic分支忽略真实yolo（输出detector unavailable/FAIl；非FPS失败），真实YOLO须用--video项目视频路径；记录不改主脚本。
- 报告 `streaming_coco_s_shadow_r723.md` + `reports/streaming/benchmark_video_{nano,coco_s}_r723/` + logs。


## 16:10–16:25 真实YOLO全链影子：COCO-s vs nano 在另2段真实视频复验
- food_transient（rc724）：nano processed85/90 drop5(5.6%) fps9.50 p50 36.1/p95 46.8ms；COCO-s processed84 drop6(6.7%) fps9.35 p50 72.5/p95113.7ms。ppe_persist：nano85/drop5/fps9.49 p5034.6/p9546.7ms；COCO-s84/drop6/fps9.34 p5068.1/p9596.0ms；两者**validation全true、benchmark_passed、各出1个GT PPE事件**。
- 3视频合计270帧：nano处理248/掉22/FPS8.72–9.50；COCO-s处理251/掉19/FPS9.24–9.35；均全链≥1FPS（~9×余量）。COCO-s单帧~2×但仍余量很大；不宣称普遍更快/更少掉帧。**COCO-s已过3真实视频全链影子＋A3容器R48.13/P97.48/零GT0 vs nano35.68 → 流式容器替换候选**；仍<60%R/4–10桶30.4%、无bbox验证、sensor fusion unavailable→非验收、未改默认。报告 `streaming_coco_s_shadow_r724.md/json` + benchmark dirs/logs。


## 16:25–16:45 COCO-s imgsz敏感性 + @960全链影子
- 单模型COCO-s 37GT图：**640 R48.13/P97.48 zeroGT0 median74.1ms；960 TP135/FP4/FN106 R56.02%/P97.12/F1.7105/zeroGT0/anyhit18，median189.2 mean191.5ms→5.22FPS检测；1280 R51.04%（反降）**。桶960：42.3/28.6/67.9（>10桶大升）。轻量并集：s960+COCO-n640 2模型 R59.75/P95.36/zeroGT0/anyhit19；+YW-s640(lab) R61.83/P93.13/zeroGT1图1框/buckets46.2/41.1/71.7；4–10桶仍<50、post-hoc无bbox验证。
- **COCO-s@960全链真实视频（2视频，90帧real-time）**：spill processed49/drop41=45.6%/fps5.31/p50306.7ms；ppe processed53/drop37=41.1%/fps5.82/p50306.1ms；均validation全true、benchmark_passed、ppe事件1。→仍≥1FPS但**掉帧41–46%**远差于@640（84–85帧/约6%/9.3FPS）；→**960仅离线/低采样/异步高精度候选**（R56.0/P97.1/零GT0），**流式操作最佳仍COCO-s@640**（R48.1,drops~6%,9.3FPS）；两者均非Go/非验收/不改默认。报告 `a3_coco_s_imgsz_probe.md/json`、`streaming_coco_s960_shadow_r725.md` + benchmark目录/logs。


## 16:45–17:00 V2 proposal框语义 AI 预审（24框；非人工金标）
- 固定seed20261219从V2容器proposal池（37GT图170框）抽24框；裁切+黄框；CommandCode deepseek-v4.1-flash只看图判is_lab_container；**AI预审≠人工validity/非验收**。24/24调用/parse、tokens17,765、中位7.8s。
- 结果 **true12 / false2 / unclear10**：清晰可判14框中valid12/14=**85.7%**（≥80%但n仅14）；**全体24框valid仅50%**（unclear10/24=41.7%，密集小瓶低清为主）。false例：#19 b1（卡通玻璃罐→AI判非实验容器）、#42 b2（保温壶/水壶→false）。
- 结论：**不能宣称“sampled box validity≥80%”**（严格eligible分母不足/unclear多）；AI预审只提示清晰框大多正确，仍必须用户bbox确认（V2小表#14/#19/#28/#42）才能定对象级GT。V2容器计数Go三子项保持，但heat/validity/独立验证未达→整体NO-GO；不训练/不改默认/不宣称mAP。报告 `v2_bbox_semantic_ai_audit.md/.json` + work/crops（24框）。


## 16:50–17:15 单模型COCO-s 重叠切块推理（2×2/3×3）— 容器Go三项再次满足（post-hoc dev）
- 37容器GT图(GT241,7≈)；COCO-s conf0.25/imgsz640/CPU；2×2/3×3 tile overlap10%映射回原图+跨类NMS0.5；**无bbox GT/非验收/不改默认**。
- full@640：R48.13%/P97.48/F1.6444/anyhit19/零GT0，median68.8ms。**tiles2×2：TP148/FP27/FN93 P84.57%/R61.41%/F1.7115/anyhit20/零GT0，buckets46.15/41.07/71.07，median285ms/p95379ms**。**tiles3×3：TP161/FP33/FN80 P82.99%/R66.8%/F1.7402/anyhit21/零GT1图1框，buckets42.31/35.71/81.76，median603ms/p95697ms**。
- **union full+2×2：TP161/FP32/FN80 → P83.42%/R66.8%/F1.7419/anyhit21/26，零GT0/0，buckets57.69/50.0/74.21 → 容器Go三项满足！**单模型+切块（无多模型ensemble），延迟估~354ms(2.8FPS检测) → 离线/异步或慢路径高精度候选。**union full+3×3：TP185/FP41/FN56 P81.86%/R76.76%/F1.7923/anyhit21/26，零GT1图1框，buckets57.69/50.0/89.31，延迟估~650ms(1.5FPS检测only) → 离线高精度候选**。
- 结论：切块是单模型提召回的大杠杆（R48→61/67/77%）；高精度选项延迟较高，不宜默认快流；**流式默认操作最佳仍COCO-s@640（9.3FPS/drop~6%/R48.1）**；切块可作异步/低采样/慢路径。validity仍需bbox确认；post-hoc dev非验收。报告 `a3_coco_s_tiled_probe.md/.json`（含各config逐图框/union重建）。


## 17:15–17:35 切块COCO-s (full+2×2) 全链影子 — 精度最高但掉帧72%
- `scripts/benchmark_streaming_tiled.py` 只包装detector（不改主benchmark/default）：每帧全图+4 tiles(重叠10%)→回映+NMS0.5→同链ByteTrack/rules/fusion/slow；2真实视频90帧real-time。
- spill：processed25/90、drop65(72.2%)、fps2.66、p50489.3/p95572.3ms；ppe：processed26、drop64(71.1%)、fps2.78、p50486.4/p95555.3ms；均validation全true、benchmark_passed、ppe事件2。
- 结论：**≥1FPS/validation过，但drop71–72%严重**；full+2×2 dev R66.8/P83.42/零GT0 → 只作**离线/低采样/异步高精度候选或慢路径**，不能流式默认；@640(9.3FPS/drop~6%/R48.1)仍是操作最佳、@960(5.3–5.8FPS/drop41–46%/R56.0)折中。均非验收/不改默认。报告 `streaming_tiled2x2_shadow_r728.md/json` + benchmark dirs/logs。


## 17:15–17:45 伪框蒸馏训练 pilot（COCO-s→单类container学生；26训练/11留出dev）— 负结果
- 教师=V2提案框（伪标签，非人工框）；学生从COCO-s预训练微调：40 epoch目标，CPU imgsz640 batch8 seed0 deterministic，patience20；实际**21 epoch早停**（best epoch1 saved），训练333.7s；学生推理mean87.8/median80.9ms（n11）。数据集/权重在tmp不commit。
- 留出11张（8正例/3零，GT容器58，按GT桶分层每4取1）：
  - **学生**：TP52/FP122/FN6，P**29.89%**/R**89.66%**/F1 .4483，anyhit8/8，**零GT FP3/3**，pred174（严重过检；训练伪框val mAP50 .525但用户场景计数一塌糊涂）
  - **COCO-s@640基线**：TP32/FP0/FN26，P100%/R55.17%/F1 .7111，anyhit6/8，零GT0/3
  - **V2教师**：TP43/FP7/FN15，P86.0%/R74.14%/F1 .7963，anyhit6/8，零GT0/3
- **结论：伪框小样本蒸馏无收益/精度崩坏（过检+零GT全误），不采纳学生；基线COCO-s仍更稳；不改默认/不进pipeline。** 限制：伪标签非人工、n=11单split、post-hoc dev、非验收；训练不能弥补对象级标签质量/数量不足。报告 `container_distill_pilot.md/json`+script。无src/tests默认改动。


## 17:45–17:55 蒸馏学生置信阈值诊断（留出11张；post-hoc）
- best.pt conf0.01缓存离线阈值：conf0.25 P29.9/R89.7/F1.448/零GT3/3（前报）；**conf0.6 P77.1/R63.8/F1.698/anyhit8/8/零GT1/3；conf0.7 P85.7/R51.7/F1.645/零GT0/3**；conf0.5 P65.1/R70.7/F1.678/零GT1/3。
- 对比：COCO-s基线 P100/R55.2/F1.711/anyhit6/8/零GT0；V2教师 P86/R74.1/F1.796/anyhit6/8/零GT0。**学生最佳F1仍略低于基线**，且阈值0.6是在留出11张上post-hoc选；**结论维持：学生不采纳/蒸馏无明确收益**，不改默认。报告 `container_distill_conf_sweep.md/json` + `container_distill_pilot`。


## 17:45–18:00 round731 收口：干净worktree复验 + 阶段简报
- 最新HEAD `e0f8757` 干净worktree全量：**1917 passed / 3 skipped / 2 xfailed, exit0**（54.2s）→ 提交历史可复现可回滚（无脏文件依赖）；主树full曾1918 passed/2 skipped/2 xfailed（新增仅scripts/reports，无tests/src改动）。
- 新增 `reports/fusion/round731_status_brief.md`：一页汇总当前最佳证据（A3 45/45、容器R最高76.76%切块等）、FPS/掉帧取舍、所有负结果/护栏、盲测/blind_v2边界、阻塞与下一步。**整体仍NO-GO**；未达验收/未mark complete。


## 17:55–18:10 V2框AI预审：10个unclear上采样2.5×重审
- 对24框预审中unclear10框做2.5×Lanczos上采样（JPEG）同prompt重问CommandCode V4.1 Flash：10/10 ok parse；新结果true1(#16 b8)、false1(#41 b2粉红塑料袋)、unclear8。
- 合并24框：**true13 / false3 / unclear8** → 清晰可判16框valid **13/16=81.25%**（≥80%）；**全体24框valid 13/24=54.17%**（8仍低清unclear）。→仍**不能宣称“validity≥80%”全eligible**；AI预审≠人审；必须用户bbox确认V2小表。V2容器计数Go三子项保持，heat/validity/独立验证未达→整体NO-GO；不训练/不改默认。
- 产物 `v2_bbox_upscale_followup.py` + `v2_bbox_semantic_upscale_followup.json/.md` + work/upscaled（10 jpg）；原 `v2_bbox_semantic_ai_audit`不变（无人工金标）。


## 18:10–18:30 对象级bbox人工确认自动录入工具（round733）
- 新增 `scripts/record_bbox_confirmations.py` + `tests/test_record_bbox_confirmations.py` **13 passed** + `a3_bbox_confirmation_tool.md`：解析微信式编号回复（1、2是/1-3是/不是/重复/不确定/全部是/漏N个），只记明确人工确认；未提及提案列unspecified、越界invalid、冲突conflicts、无法解析unparsed→needs_review；漏报数量与之前GT容器数一致性校验（相等complete/不等count_mismatch）；默认dry-run、--apply写 `a3_bbox_human_confirmations.json`、已有#需--overwrite；不改提案/GT/训练/默认。
- dry-run真实提案样例：#19“1、2是”→confirmed[1,2]；#28“1、2是，漏1个”→complete（2+1=3）；#42“1,2,3是,4不是,漏1个”→3+1≠5 flagged needs_review；未apply任何示例。测试13+全量回归 **1931 passed / 2 skipped / 2 xfailed**（新增13 tests；50.37s）。
- 等用户V2 bbox小表回复后直接 `--text/--text-file --apply` 落人工确认记录，再进入对象级GT/微调；仍非gold/非验收。


## 18:30–18:45 COCO-s单模型多尺度框并集（离线）+ 真实EHS对象框资产盘点
- 仓内真实EHS资产盘点：`data/real_ehs_curated`45图、`real_ehs_upc_2025`21、`blind_v2`147候选、`blind_v1`19（禁跑）；**无真实EHS对象级bbox标注可复用**（仅scene计数labels/无框）；因此对象GT仍必须来自人工bbox确认。
- 用已有COCO-s@640/960/1280逐图框离线NMS0.5并集（无新推理；post-hoc dev，非验收）：640+960 TP143/FP5/FN98 P96.62%/R59.34%/F1.7352 anyhit19/zeroGT0；960+1280 R60.58/P94.19/F1.7374/zeroGT0；**640+960+1280 TP152/FP9/FN89 P94.41%/R63.07%/F1.7562/anyhit19/零GT0，buckets46.15/33.93/76.10**。
- 结论：多尺度单模型并集R63.07/P94.41优于切块full+2x2(P83.4)且0误出，但4–10桶33.9<50、检测延迟~3×（估~554ms→1.8FPS检测only）→仅离线高精度候选，不作流式默认；@640仍操作最佳。报告 `a3_coco_s_multiscale_union_probe.md/json`。


## 18:45–19:00 A4 normal30 × guard置信门/abstention 回放（零API）
- 输入A4独立视觉normal30 raw（30执行、28 HTTP200/parse有效，commons054/055失败跳过）；replay guard→gateway(enabled)→apply_confidence_and_abstention(min_conf0.7)；用户确认正常30，非盲/非验收。
- before：候选槽28（rule16/human12）、候选帧22（rule帧13/human帧11）、guard needs_human2。after：候选槽28（rule15/human13）、**候选帧仍22**（rule帧13/human帧11不变）、frame decisions rule11/human11/no_candidate5/abstention1；仅**1个lowconf候选槽升级human**；abstention_classes4（1帧#048 reagent unable→no_candidate_with_abstention）；confirmed0。
- 结论：**与4张pilot（3/4低conf）不同，normal30候选多为高置信→置信门基本不减少正常候选帧（22→22）；只加弃权上报和1槽人审**。护栏有用（不静默unable/低conf→人审）但**不能解决A4 normal30语义FP**；需提示词/风险定义/更广数据；不宣称FPR改善/验收。报告 `a4_normal30_gate_replay.json/.md`。


## 16:30（user reply）V2 bbox小表首轮人工回复已逐字记录；4项计数/口径待确认
- 用户微信原文（四张按V2小表阅读顺序#14/#19/#28/#42）：第一张“1、2、4是保温杯，3的话应该是一个袋子吧”；第二张“我不确定这东西它到底算不算容器”；第三张“确实它确实是两个罐子”；第四张“你标的也是对的”。
- 记录到 `a3_bbox_human_confirmations.json` + `a3_bbox_user_replies.md`（逐字）：#14 3袋子不算，1,2,4保温杯暂按容器确认（implied3 vs 旧GT4 → 待定改GT3或漏1）；#19 两框暂unclear待定；#28 两框=两个罐子暂确认（implied2 vs 旧GT3 → 待定改GT2或漏1）；#42 四框全对暂确认（implied4 vs 旧GT5 → 待定改GT4或漏1）。**未改A3计数CSV；4项待用户一句clarify。**
- goal经用户回复已 resume active（revision37）；不是验收/不是gold；需clarify后写入对象级GT。


## 16:30–16:45 V2首轮bbox人工回复阶段统计 + 下一批小表预备
- 首轮4图12框：确认9（#14 1,2,4保温杯暂按容器；#28 1,2罐子；#42 1-4）、拒绝1（#14 b3袋子）、unclear2（#19两框）；清晰判断valid 9/10=**90%**；全12框valid 9/12=**75%**。**n小/保温杯口径未定/#19待定/三处旧GT计数差1 → 不能当validity≥80% Go/验收**；A3计数CSV未改。
- 预生成下一张V2第二批bbox小表 `a3_bbox_mini_sheet_03.png`（#18 2框/旧GT3、#34 3框/GT3≈、#41 4框/GT3、#45 5框/GT2；绿框编号）+md，**待首轮4问澄清后再发**，不催。报告 `a3_bbox_human_first_pass.json/.md`。


## 16:40–16:50 YW l热源prompts × 切块（2×2/3×3）— 仍远<Go线，热源零样本路线停
- 43热源数值图GT10/8正例；YW l H4十热源词；conf.25/imgsz640/CPU；tile overlap10%回映+NMS0.5；post-hoc dev/非验收。
- full TP1/10（仅#06 hot plate）、零热源FP0，med338ms。**tiles2×2 TP2/10（#06 hot plate0.539、#43 hot plate0.39）**、零热源FP0/35、P100%、R20%，med1377ms→0.73FPS；tiles3×3 TP0/10、零热源FP1/35、med3135ms。
- 结论：切块对热源无实质提升（2/10≪5/10）、延迟高；**零样本/prompt/切块热源路线全停**；只能人工热源/active heat框+专项微调。报告 `a3_yw_l_heat_tiled_probe.md/json`。


## 16:50–17:00 已有热源模型×2×2切块（lab_items / chemeq25）— 仍0/10
- 43热源GT10；conf.25/imgsz640/CPU；tiles2×2 overlap10%回映+NMS0.5；post-hoc dev/非验收。
- `lab_items_yolo` 2×2切块：TP0/10、零热源FP0，30.7s；`chemeq25` alcohol_lamp 2×2切块：TP0/10、零热源FP0，6.2s。均0框。
- 结论：**热源全部零样本/切块/低阈值/复核路线均失败（最高2/10）→只等人工热源/active heat框+专项微调**，不再做零样本热源。报告 `a3_heat_tiled_existing_models_probe.md/json`。


## 16:45 第二批V2 bbox小表已发用户
- 已发 `a3_bbox_mini_sheet_03.png`（#18 2框/旧GT3；#34 3框/GT3≈多宫格图；#41 4框/GT3；#45 5框/GT2），要求按每编号回“是/不是容器”+漏几个，不用描述物体；首轮4问仍待回。


## 17:04–17:20 用户语音澄清落盘：#18/#41/#45计数、#14/#19/#28/#42确认、0097=v2.1、下一批图、swarm重启
- 用户语音原话转写已记 `a3_bbox_user_replies.md`/`a3_labeling_user_replies.md`。最终A3容器计数更新：**#14 4→3（保温杯算容器；1,2,4确认，3袋不算）、#19 2→1（两框只算一个塑料罐；1/2号待定）、#28 3→2（两罐子）、#42 5→4（4框全对）、#18 3→2（两框都是）、#41 3→4（1,2,4容器；2不是袋子、3窗户不算；另算漏1个）、#45 2→5（五框全对）、#34=3不变**；新容器GT合计 **240**（旧241）；#19 object框号仍待用户定；#41 missing1计入GT4；A3计数CSV已改并逐项注notes。
- **#0097用户最终按no-label partial**：human_review_hard25 0097改为partial、risk_type=spill_or_obstruction、evidence=“生物安全柜工作面有棕色残留和杂物（用户微信按no-label二审）”，覆盖早间hard25=no（first/second/kimi只读列保留）；no_label行保持partial。冲突裁决日志 `human_reply_log.md`。
- 新内部快照 **v2.1** `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override_r2/`（旧v2.0保留）：147行、human no26/partial8/yes9、merged yes96/partial25/no26、conflicts0、detail_missing7、source授权147 pending、is_gold=false/blind_metric_eligible=false；生成脚本已加--snapshot-id/--version。
- 已发/生成：#45放大带框图 `a3_bbox_45_review.png`（用户要求；17:10已发）；#19/#41补充图 `a3_bbox_19_41_review.png`（已发）。
- 用户要求继续自动化/swarm：已创建task66–69并拉起4个Command Code同事（A3新GT240重算、人工记录/v2.1只读审计、sheet04预生成、其他架构测试简报）；goal resumed active（rev39）。


## 17:20–17:40 用户补齐7条human type/证据 → human_detail_missing=0；内部快照v2.2；bbox人工小评估
- 用户微信回复7条（原文逐字记 `human_reply_log.md`）：bv2_0088 other/灰气瓶蓝推车墙边；bv2_0033 reagent_management/玻璃门柜瓶罐盒装物黄帽；bv2_0012 other/墙面有限空间告知牌+禁止擅入；bv2_0030 other/告示下关闭灰金属电气箱；bv2_0144 other/墙面智能水泵控制器屏亮；bv2_0019 other/墙角两气瓶一蓝推车+纸箱警示；bv2_0041 reagent_management/人员打开黄色危化品安全柜+墙安全警示。已填两表human_risk_type/evidence/reviewer/time，状态保留yes/partial；`a3_optional7_filled.csv`；detail missing→**0**。
- 新内部快照 **v2.2** `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override_r3/`：147行；human no26/partial8/yes9；merged yes96/partial25/no26；conflicts0；**detail_missing0**；source授权147 pending；is_gold=false/blind_metric_eligible=false；旧v2.0/v2.1保留。
- #19最终确认塑料罐=2号：confirmed[2]/rejected[1]/GT1；8图bbox确认闭环（#14=3/#19=1/#28=2/#42=4/#18=2/#34=3/#41=4含missing1/#45=5；容器GT合计240）。**8图人工bbox小评估**：26提案框confirm23/reject3/unclear0 → precision **23/26=88.46%**；GT合计24/8图（含#41 missing1）→ proposal框recall **23/24=95.83%**；#41漏的1无框计FN。报告 `a3_bbox_human_eval_first8.md/json`。**限制：8图为特选短名单非随机、n小、非mAP/非独立test→不能宣称Go validity/验收；但为人工框pilot正向证据。**
- bbox审计同事已收最新终局更新继续核对v2.2/两表/确认JSON；其他swarm同事在跑新GT240重算、sheet04、架构简报。


## 17:40–18:00 A3新GT240 reconciled重算 + sheet04 + 架构简报 + v2.3审计修正
- **a3-reconcile-eval**（task66）完成 `a3_reconciled_eval_r741.py/.json/.md`：新容器GT **240**（旧241，7图改动：14 4→3,18 3→2,19 2→1,28 3→2,41 3→4,42 5→4,45 2→5；37数值行/26正图/11零GT图不变）。**所有旧GT241容器数字作废，以该表为准；仍post-hoc dev场景计数粗评、无bbox GT/非验收**。
  - **V2 bbox proposals：TP153/FP17/FN87 → P90.00%/R63.75%/F1.7463，anyhit23/26，零GT0/0；桶66.67/55.0/66.67**（容器三门槛过；旧62.66）。
  - **切块full+2×2：TP161/FP32/FN79 → P83.42%/R67.08%/F1.7436/anyhit21/零GT0；桶57.14/51.67/74.21**；**full+3×3：TP186/FP40/FN54 → P82.30%/R77.50%/F1.7983/anyhit21/零GT1图1框；桶57.14/53.33/89.31**；tiles2×2+3×3 union R78.75/P68.48/零GT1。
  - COCO-s@640：TP118/FP1/FN122 → **P99.16%/R49.17%/F1.6574**/anyhit19/零GT0；@960 R57.08%/P98.56/F1.7230/零GT0；COCO nano R36.25/P100；多尺度640+960+1280 **R64.17%/P95.65/F1.7681/零GT0**但4–10桶36.67<50；多尺度960+1280 R61.67/P95.48/零GT0。
  - 静态关：容器三门槛通过：V2、tiled full+2x2、full+3x3、tiles2x2+3x3、V2等；热源/validity/独立test仍不满足→非验收。
- **next-bbox-sheet**（task68）完成 `a3_bbox_mini_sheet_04.png/.md` + `scripts/make_bbox_sheet04_r741.py`：#25(7框/GT2),#37(1/4),#36(1/7),#22(5/9)，全非≈/14框/≤8；已审核并**已发用户（可选下一批）**。
- **arch-tests-brief**（task69）完成 `alternative_architectures_tests_summary.md`（24KB）：归纳A4/A4-union、guard gate、A2、A1-D、开放词表/COCO/切块/蒸馏/热源/流式全链；明确标注旧GT241口径+新GT240 reconciled取代。
- **bbox-audit-r741**（task67）完成 `bbox_reply_audit_r741.md`：数据层PASS；文档FAIL（r3旧文案）→新建v2.3(r4) corrected（`v20261219_provisional_human_override_r4`；human_detail_missing0/conflicts0/source auth pending/is_gold=false；旧版保留）+ `ERRATA_v2.2_v2.3.md`；清理confirmations旧字段/首轮历史标记/#19终局notes/#34注释；提交`ee1ea00`。


## 18:00 arch-tests-brief 终版：GT240 reconciled纳入架构简报
- `alternative_architectures_tests_summary.md`已从旧GT241初稿更新为GT240 reconciled值（V2 R63.75/P90.00；切块full+2x2 R67.08/P83.42/零GT0；full+3x3 R77.50/P82.30/F1.7983/零GT1；COCO-s640 R49.17/P99.16；COCO-s960 R57.08/P98.56；多尺度64.17但4-10桶36.67<50）；未重算的chemeq/YW m,l/预注册s/COCO m,l/蒸馏学生逐项标旧GT241历史；纳入8图bbox人工小评估与blind_v2 v2.2/0097口径。整体仍NO-GO；提交该更新版。


## 18:00–18:10 切块COCO-s batch vs顺序延迟小试（round742）
- 10代表性A3图；COCO-s@640 CPU；full+4tiles(重叠10%)：顺序5次predict mean250.5ms/median248.5/p95292.9→3.99FPS检测；batch(list5) mean312.7/median307/p95333.7→3.2FPS（更慢）；full单图54ms→18.5FPS。
- 结论：batch不救tiled延迟，保持顺序/离线；全链tiled full+2x2 2.7FPS/drop72%仍主要全链+调度开销；仅异步/离线高精度。报告 `a3_tiled_batch_latency_probe.*`。


## 18:10–18:20 用户批准4天加强/无人值守目标 + sheet04回复落盘 + 8/8 super swarm
- 用户微信：sheet04：**#25 1–7全容器/漏0→GT2→7；#37 1不是/漏4→GT4一致；#22 1–5全容器/漏4→9=GT9一致；#36 1是/漏0→隐含1 vs旧GT7差6→pending（改GT1还是漏6？CSV未改）**；**新容器GT合计245**（GT240 + #25 +5；#36暂按旧7）；#36待用户一句clarification。
- 用户批准：**按六步做4天加强、目标无人值守自动安全员、文件大小不限、不要偷懒**。已把六步拆成8个并行任务（task70–77）并拉起8个Command Code同事，8/8满员；全部keepawake、独立写范围、不git commit；Lead汇总/审计/最终提交。
  * task70 object-gt-r743：对象级人工GT v1（12图40提案→36确认/4拒绝/0unclear；precision90%）+最新GT245场景指标重算。
  * task71 container-surpilot：人工确认框监督微调容器学生（hold-images val，对象级IoU0.5 mAP/P/R vs COCO-s基线；真实训练，CPU）。
  * task72 a4-fp-policy：A4 normal30正常FP语义/策略诊断与可证伪门（零API）。
  * task73 dualpath-r743：快慢双路异步原型（快路COCO-s640+异步高精度切块，真实视频，慢不拖快）。
  * task74 sheet05-r743：高召回候选（V2+tiled full+2x2 union）bbox小表05预生成（不发用户待审）。
  * task75 heat-worksheet：8张热源正例图热源/active人工框标注工作表（零API）。
  * task76 autonomy-shadow：端到端自主风险影子pipeline（orchestrator+≥8 tests+回放；never confirmed；默认off）。
  * task77 data-scout-r743：本地/开放数据与热源/容器数据侦察（4天增广清单；轻网络，不大下载）。


## 18:24 用户终局：#36漏6个 → GT7一致；12图人工bbox闭环
- #36：确认1号+漏6=7，与旧GT7一致；A3容器GT合计保持**245**；全部bbox确认/计数pending清零（12图：#14,#19,#28,#42,#18,#34,#41,#45,#25,#37,#36,#22）。
- 12图人工bbox小计：提案框40 → 确认36 / 拒绝4 / unclear0；**precision 36/40=90.0%**；GT合计51（含漏15：#41 1,#37 4,#36 6,#22 4）→**确认框recall 36/51=70.59%**；特选含难例(#36/#37/#22)、非随机/非bbox IoU mAP/非Go验收。产物 `a3_bbox_human_eval_first12.json`；object-gt-r743/container-surpilot已通知终局。


## 18:40–18:50 热源/active人工框标注表完成并发用户（task-75；round744）
- `heat_review_sheet_r743.png/.md/.json` + `scripts/make_heat_review_sheet_r743.py`：8张A3热源正例图（#06,#08,#10,#33,#34,#35,#39,#43；GT热源10；active仅#08/#43），单张1640×2778 2列×4行；绿框=YW-l候选(非GT，conf≥0.03，11候选：#06 2,#08 0,#10 1,#33 1,#34 0,#35 3,#39 2,#43 2；below-threshold14条只记录未画)；#08/#34模型0框→请用户直接描述方位+物名。候选含hot plate .539(#06)、.39(#43)、alcohol lamp .133(#33)、.168(#39)等；lab_items/chemeq25 tiles均0。表md含8行回复模板：`#图号：热源1=候选/方位+物名；active=是/否；总数=N`。已发用户（可选/热源专项），未训练/未调阈值/未改默认/未改CSV。


## 18:40–18:55 人工确认框监督微调pilot：负结果，不采用（task-71；round744）
- val人工框：#25(7)+#22(5)+#45(5)+#14(3)=**20框/4图**（#22另报漏4未标框不计FN单列）；train=7图16框（#36仅确认box1）；#37排除；12图终局确认36+漏15=51。
- 训练：COCO-s初始化YOLO11s单类container；40ep/640/batch8/seed0/CPU；human-only151s，human+pseudo426s；权重/数据D:\XHHinfo	mp\container_supervised_r743。
- 结果（贪心IoU≥.5；P/R/F1 conf≥.25）：COCO-s@640基线 TP12/FP1(0dup)/FN8 P.9231 R.60 F1.7273 **mAP50.8942**；YOLO11n基线 TP13/FP0/FN7 P1.0 R.65 F1.7879 mAP50.8186；**human-only学生 TP14/FP493(7dup)/FN6 P.0276 R.70 F1.0531 mAP50.0499（严重过检507框/4图；阈值扫描最佳F1.0825@.70；last塌缩0）**；**human+pseudo学生 TP9/FP12/FN11 P.4286 R.45 F1.439 mAP50.5441**；均远低基线。
- 结论：**小样本human-only/pseudo微调不敌COCO-s基线，负结果不采用；不改默认/权重/阈值/pipeline/blind**。需更多独立人工确认图+补漏框+多seed/独立test再谈。文件 `container_supervised_pilot.py/.json/.md`。


## 18:55–19:05 对象级人工GT v1 + GT245最新场景指标（task-70；round744）
- `a3_object_gt_v1.json/.md` + `a3_object_gt_r743.py`：12图（8+sheet04）40提案→**确认36/拒绝4/unclear0**；missing 15（#41 1,#37 4,#36 6,#22 4）；**GT合计51**；precision **36/40=90.0%**；proposal框 recall **36/51=70.59%**（无框missing计FN；无bbox IoU）；#36终局confirmed1+missing6=GT7；#25 GT7；#22 GT9；#37 GT4。仍特选非随机/无IoU/非验收。
- **GT245最新场景计数**（`a3_reconciled_eval_gt245_r743.*`；旧GT240/241全部作废）：仅#25 2→7（+5）；26方法/21独立；anyhit与零GT FP不变。
  * 最高F1：tiled.union.full+tiles3x3 **TP188/FP38/FN57 P83.19% R76.73% F1.7983**（零GT1）。
  * 最高R：tiled.union.tiles2x2+tiles3x3 R77.96%/P69.20%/F1.7332（191/85/54；零GT1）。
  * **V2框池：TP158/FP12/FN87 P92.94% / R64.49% / F1.7614**（anyhit?零GT0；较GT240 F1+1.51pp）。
  * 切块full+2×2：TP163/FP30/FN82 P84.46%/R66.53%/F1.7443/零GT0；full+3×3 above。
  * COCO-s@640：TP118/FP1/FN127 P99.16% / R48.16% / F1.6484；@960 137/2/108 F1.7135；@1280 125/3/120 F1.6702；多尺度640+960+1280 156/5/89 P96.89%/R63.67%/F1.7685；lab_items R4.90%；COCO nano P100%/R35.51%。
  * 容器三门槛仍过：V2、tiled full+2x2、full+3x3、tiles2x2+3x3；heat/validity/独立test未过→非验收。
- 空出1slot已开task81对象级IoU评估（GT框36 vs 各模型框；非独立，V2循环自证；missing无坐标）。


## 19:00–19:10 快慢双路异步原型实测（task-73；round744）
- `scripts/dual_path_async_prototype.py` + `dual_path_async_prototype.json/.md`（原型/影子基准；非默认runtime；无accuracy声称）：3段真视频（spill/ppe/food各12s·120帧·10fps，按源PTS实时喂帧；COCO-s@640 CPU）。
- 快路：fast-only与dual-async均**120/120处理、0丢帧、FPS 10.036–10.047**；dual_async三视频≥1FPS/≥90%baseline/不低处理/不增丢率=true。诚实代价：detect p50基线42–49ms→双路57–59ms（+8–16ms/+17–38%并发代价；仍<100ms帧间隔、不丢帧）；原型快路只读帧+检测，与r724整链9.3FPS/drop~6%口径不同。
- 慢路（worker：full+2×2切块COCO-s顺序；每1.0s+场景变化触发）：三视频各**提交21/completed21/dropped0/timeout0/failed0/槽忙拒0；源时间覆盖100%（12/12 tick±0.5s；union窗口100%；max gap1.0s）**；慢detect p50 318.79/335.42/328.52ms；排队p50 1.58–2.19ms。隔离：快路10线程HIGH，慢路独立spawn进程内专用线程8线程BELOW_NORMAL；快路仅非阻塞发布latest-only共享槽(memcpy≤1.01ms)；join只在快路结束后，730–824ms不计入fast FPS；slow_worker_alive_at_fast_end=true。
- burst（interval0.2s,spill）：提交60/completed35/**latest-wins覆盖丢25**/coverage58.33%；快路120/120/0drop/10.026FPS。timeout注入(budget.08s)：提交21/timeout21/completed0/**回退21**/coverage0%；快路120/120/0drop/10.035FPS。证据链slow_evidence共119条（常规63+burst35+timeout21带fallback；frame/pts/触发/scene_diff/各tile检出与耗时/原图框+source_tile provenance/union NMS50/worker时间；invariants全true）。
- 限制：原型/影子；COCO-s proxy无accuracy/验收；快路不含tracking/rules/gateway/传感器/慢VLM；3段12s短素材单run同机共享；timeout在tile间非抢占；coverage为调度时间覆盖非风险召回。


## 18:55–19:05 开放/本地数据侦察（task-77；data-scout-r743）
- 报告 `data_scout_r743.md/.json`（44KB/110KB）；tmp证据 `D:\XHHinfo\tmp\datascout_r743`；未动default/blind，无验收声称。
- **本地90类数据找到**：`D:\XHHinfo\datasets\lab-yolo\unified_v*`：v3=90类/17,425标签/37,513框；v13_clean_weak2=23,166框；models/lab_items_yolo.pt=runs\lab_yolo26m_v3\weights\best.pt（SHA256 6E192BCF..），meta指v3_balanced已不在盘但有v3。ChemEq25已在族内：v3含3,138 train图/4,675框；v13仅1,146/1,620→丢弃1,992图/3,055框（alcohol_lamp+133、conical_flask+211、test_tube+104、beaker+104、reagent_bottle+126等；CC BY4.0；回加前抽查标签）。
- **热源真实缺口**：v13 heat_core仅260框/195图：alcohol_lamp218、bunsen2、heating_mantle12、hot_plate14、muffle10、oven2、water_bath1、vacuum_oven1；无flame；augmentation_candidates accept356图1876框基本容器，热源仅alcohol_lamp1框。容器族36类21,233框（vessel泛类8,730=37.7%）；重点应放真实EHS45+21人工框。
- **开放可下**：ISFire-4 Zenodo23597694 CC BY4.0 157.4MB 7,370图/11,010框（YOLO,indoor fire/smoke 4类；HEAD200）；Vertex-Test/FireSmoke Apache2.0 ~1.1GB；HB1204/PPE_Detection CC BY4.0 256MB 3,089图 Gloves/Goggles/NO-*；LabPics CC0 7.17GB masks低优先；rabahdev fire-smoke-yolov8n AGPL 6.2MB已下并验证{0:smoke,1:fire}，零样本45 curated→6图检出、21 UPC→3图报fire含0.75 clutter/0.595 bottle_no_label无GT疑似误报→不可靠。Roboflow化学装置/玻璃器皿/PPE数据集Cloudflare403/API401需账号（chem-apparatus 1356图CC BY4.0等仅候选）。spill/food无可用框。
- Top5 4天：①ChemEq25回加/过采样v13丢弃clean子集（零下载）；②ISFire-4→新flame类；③42张rare-heat 4–6×人工审核增广+硬负例+heat_review人工框；④HB1204 PPE Gloves/Goggles/NO-*；⑤Vertex-Test FireSmoke二源+rabahdev仅内部试探。空位已开task83热源专项训练pilot（先本地heat_core+ChemEq25回加）。


## 19:05–19:15 端到端自主影子pipeline（task-76；autonomy-shadow2）
- 4新文件：`src/autonomous_risk_shadow.py`（纯函数orchestrator，shadow-only，deepcopy入参，白名单候选+证据/审计，fail-closed，confirmed恒false）、`tests/test_autonomous_risk_shadow.py`（**43 passed**）、`scripts/autonomous_risk_shadow_demo.py`（零API回放，stdout JSON不写盘）、`reports/fusion/autonomous_risk_shadow.md`。
- 回放4个raw：记录50→处理**48帧**（跳过a4_normal30 HTTP400 commons054/055）；帧级 **auto_candidate13 / human_review_required27 / no_candidate_with_abstention3 / no_candidate5**；候选52（auto21/human31）；数据集：clean_v2 4帧(0/2/2/0)、a4_normal30 28(11/11/1/5)、a4_dev8(0/8/0/0)、dev_prompt8(2/6/0/0)。**confirmed_findings合计0、auto_confirm_allowed违规0、errors0、fail_closed_frames0**。
- 回放发现待决策：9帧带abstention class；其中2帧按优先级为auto_candidate但同时带弃权类（commons005 ppe_missing、commons035 container_bulging）→生产化前定策略；1帧gate no_candidate_guard_flagged(ehs044)保守转人审。shadow-only/非默认/非验收；下一步接双路结果/人审/账本。


## 19:10–19:25 V2×切块融合探针（task-78；GT245；零API）
- `scripts/v2_tiled_fusion_probe_r744.py` + `v2_tiled_fusion_probe_r744.json/.md`：
  * **零GT0最佳：`supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only` → TP194/FP27/FN51 P87.78% / R79.18% / F1.8326；零GT0；容器Go3 PASS**（GT245）。比V2(P92.94/R64.49)、full+3x3(R76.73/P83.19)、full+2x2(R66.53/P84.46)更均衡。
  * **最高F1：`prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all` → 206/42/39 P83.06% / R84.08% / F1.8357；零GT1/1**。
  * R≥70且P≥90且零GT0未找到；全部post-hoc dev、场景计数粗评(TP=min(gt,pred))、无bbox IoU/mAP、非验收。**仍非默认**；已开task85固化proposal池+稳健性审计。


## 19:00–19:15 A4 normal30 FP策略诊断（task-72；a4-fp-policy2）+ sheet06预生成（task-79；sheet06-r744）
- **A4 FP门控**（`a4_normal_candidate_policy_r743.py/.json/.md`；51门；零API；post-hoc）：
  * 现状normal30 28有效帧：22候选帧/28槽（reagent22/ppe4/spill2）。**R1 `F_reagent_label_nonempty`（reagent候选→绑定对象至少1个记录label状态非空）**：normal30候选帧**22→14（−8）**、槽28→19（−9）；Pos-A4（4来源参考帧）帧4/4、槽7/7、ref-hit3/4**不变**；Pos-shadow帧3/4、槽3/3、ref-hit1/4**不变**。R1+C_cap1：normal14帧/14槽；Pos-A4槽4/7；shadow不变。软证据词门F_reagent_cue：15帧/20槽；仅C_cap1：22帧/22槽（不降帧）。
  * 置信阈值0.5–0.7对normal30无减少（27/28槽max_conf≥.7）；0.8/0.9把正例压到1/4不可接受。gateway已有`candidate_basis_missing:reagent_label_risk_fact` 9/22正常reagent槽与R1抑制9槽一致，但硬过滤会误杀shadow ehs_003(readable)→2/4帧ref-hit0，跨模型不稳健。压力门`label_observed+ppe_cue`：10/28帧/12槽但会丢absent-label reagent及无“未戴/未穿”证据ppe，不部署。
  * 建议：**R1（可+C_cap1）作为下一轮预注册shadow-only主假设**；先扩独立normal至60–100张、补ppe正例与absent-label reagent正例到20–30，再验证；当前小样本post-hoc/dev reference非金标、非验收、不改default。
- **bbox小表06**（`a3_bbox_mini_sheet_06.png/.md` + `make_bbox_sheet06_r744.py`）：按Lead决定13框：#17≈(6框/GT10≈)、#05(3/unknown)、#06(2/unknown)、#12(2/unknown)；排除确认12图+sheet05待回4图；#17框1/6近重复IoU.4913、框5窄13.8px；#05框2/3局部重叠IoU.1767；已审核并**发用户**（可选；#05/#06/#12请从0标）。


## 19:15–19:30 7类风险端到端能力/缺口矩阵（task-80；risk-matrix-r744）
- `risk_type_capability_matrix_r744.md/.json`（49KB/35KB）：7类（ppe_missing, reagent_management, flammable_near_heat, food_or_drink, spill_or_obstruction, packaging_damage, container_bulging）均**无端到端漏报<10%达标证据、无独立盲金标、无一类可自动确认；整体NO-GO**。
- 容器仅定位enabler（非风险验收）：融合最新最高F1 prio full>tiles3x3>V2 iou.4 cut none all 206/42/39 P83.06 R84.08 F1.8357 anyhit24零GT1/1；零GT0最佳 supp V2+tiles3x3 iou.4 cut.3 tile_only 194/27/51 P87.78 R79.18 F1.8326 anyhit23零GT0 Go3 PASS；R≥70&P≥90&零GT0=0类；769配置同dev搜索易过拟合需独立holdout；post-hoc/场景计数/无bbox GT/非验收。
- 热源P0第一：GT10/8正例/35零热源，active仅#08/#43；lab_items0/10、chemeq0/10、YW-l1/10、YW-l2x2 2/10、低阈值@.05 TP5但FP4图5框、VLM auto-true0；无人工热源框。
- A4正常FP：normal30 22/30帧/28槽(reagent22,ppe4,spill2)；confirmed0设计不变式；R1 reagent_label_nonempty 22→14帧/28→19槽且Pos-A4 4/4帧7/7槽hit3/4不变（post-hoc小dev假设需预注册新独立集normal≥60–100+正例≥20–30）；G_reagent_basis_missing杀shadow ehs_003不稳健；F_reagent_cue 15帧/20槽；不能宣称FPR改善。
- 其余5类：PPE仅流式ppe1事件smoke+A4候选；spill/food normal30 2槽/0槽、流式0事件、A4来源命中1/1(非金标)；packaging_damage/container_bulging normal30 0候选无实测仅规则/schema；均无per-risk人工标签/召回/FPR。人工GT覆盖：risk_types_gt空45/45；容器37行GT245；热源43行GT10；对象GTv1 12图36/40确认missing15 precision90.00% recall70.59%（计数级非IoU）。自主影子pipeline 43tests 48帧 auto13/human27/abstain3/none5 confirmed0 errors0。
- 4天优先级：P0①热源人工框+≥30正例/30–45框+专项微调 ②对象框扩至40–60图/120–200框+多seed微调（human-only/pseudo学生均负；不采用）③快慢双路+证据账本（双路原型快路10.04–10.05FPS/0drop、慢路21/21覆盖100%、p50 +8–16ms；整链r724 9.24–9.35FPS/drop≈7%）；P1 A4语义FP门+预注册正例/正常测试+其他风险数据；P2 blind_v2授权/104 provisional复核/双标/冻结gold+rollout/rollback。空位已开task88回滚/全量回归/证据链审计。


## 19:20–19:35 对象级IoU评估（task-81；object-iou-r744；零API）
- `scripts/a3_object_iou_eval_r744.py` + `a3_object_iou_eval_r744.json/.md`（35KB md）：GT=object GT v1 36个confirmed框（11图有确认；12图=36confirmed+4rejected+15missing无坐标；#37确认0框）；预测=既有逐图全部框类无关单类；贪心一对一IoU≥.5（conf降序）；AP50=单类COCO101点；missing15不进IoU GT仅单列。16行/12去重核心方法。
- **V2循环自证上限**：v2_proposals TP36/FP4/FN0 P90.0% R100% F1.947 **AP50 .9685**（4 FP恰为4个人工拒绝框 #14b3/#19b1/#41b3/#37b1 IoU1.0）——不是独立精度。
- **非V2最佳**：F1→`ms_union_640_960` TP21/FP2/FN15 P91.3%/R58.3%/F1.712/AP50 .575；AP50→`ms_union_640_960_1280` .577（TP21/FP3/FN15 P87.5%/R58.3%）；TP最多→`tiled_union_full_2x2` TP24/FP16/FN12 P60.0%/R66.7%/F1.632/AP50 .493；`coco_s_640` TP20/FP2/FN16 P90.9%/R55.6%/F1.690/AP50 .544（2个FP恰是人工拒绝框#14b3袋子、#41b3窗户）；coco_s_960 TP19/FP1 P95%/R52.8%; coco_s_1280 TP12/FP1 R33.3%（#28全2/#42全4/#41全3漏）。
- **R@51 sensitivity**（把15个无坐标missing当FN）：非V2最高 tiled_union_full_2x2 24/51=47.1%，coco_s_640 39.2%，V2上限70.6%。
- 可检出性：7/36框被12/12法全命中；11/36框0/12命中（storage bottle6,cup3,bottle2；V2 conf .257–.5575含#25b4 .5575/#45b5 .5331/#42b2 .5145）；4框仅切块系命中（#14b4,#19b2,#22b5 2x2系；#42b3 3x3系）；#36仅V2命中b1；#22 640 4/5、full+2x2 5/5；#42 640 1/4、960 0/4；#41 640/960 1/3、1280 0/3。非V2 94FP中重复仅2、命中拒绝框16、近邻GT[.25,.5)36、其它40。
- **边界**：tiny n=36、12图人工选定非随机、GT框=人工接受的V2提案坐标未重画→V2循环自证/其他模型同源参考框比较、missing15无坐标、无独立/blind、单类AP非mAP；post-hoc dev，**不得宣称独立mAP≥90/Go/验收/自动确认**。已开task89定位15个missing容器候选表（#41/#37/#36/#22）并补满8/8。


## 19:35–19:45 容器微调第二轮（切块教师伪框+人工框；task-82）— 仍负结果
- `scripts/container_supervised_pilot2.py` + `container_supervised_pilot2.json/.md`（不采用/不改默认；权重/数据tmp/container_supervised_r744）。
- 同val人工20框/4图(#25,#22,#45,#14；#22 missing4灵敏度.5833)：COCO-s基线12/1/8 P.9231/R.60/F1.7273 mAP50.8942；YOLO11n基线13/0/7 P1.0/R.65/F1.7879 mAP50.8186；**A best.pt TP14/FP34(2dup)/FN6 P.2917/R.70/F1.4118 mAP50.5719**（预测48框；last.pt 4/0/16 P1.0/R.20/F1.3333 mAP.5535）；B与A逐项同。vs COCO-s ΔmAP50−.3223/ΔP−.6314/FP+33明显过检；vs上轮human+pseudo(.5441/P.4286/F1.439/FP12) mAP+0.0278但P/F1更差/FP更多→不构成整体改进。阈值扫描最佳F1仅.6286@.5，仍<COCO-s最佳.8571。
- train29图/169框：人工7图16框(覆盖教师)+切块教师伪框11图153框(full+2x2 union conf≥.25 NMS.5，与probe pred193一致)+11张gt=0且教师0框背景负例；#37排除；unknownGT8图不造假。2并行CPU run各30ep/640/batch8/seed0；A 695.5s、B691.7s。
- **口径坑**：Ultralytics optimizer='auto'忽略请求lr0；A/B实际均AdamW lr=.002（nc=1），两条曲线/指标全同→A≡B同配置重复，不是lr对比（有效独立配置1）。上轮亦auto同族；下轮须显式optimizer+核results.csv lr。
- 结论：**negative不采用**；小样本human/pseudo微调仍不敌COCO-s；继续扩独立人工确认图+补missing框+多seed/显式optimizer消融。空位已开task90风险口径提案并spawn。


## 19:25–19:35 融合池固化+稳健性（task-85；fusion-robust-r744）与回滚/回归审计（task-88；rollback-audit-r744）
- **task-85** `scripts/build_fused_bbox_proposals_r744.py`, `scripts/fusion_robustness_r744.py`, `reports/fusion/a3_bbox_proposals_fused_r744.json`, `fusion_robustness_r744.json/.md`：最佳零GT0配置固化37图**221框**（V2 170+tiles3x3新增51），逐图pred/指标与探针一致：**TP194/FP27/FN51 P87.78%/R79.18%/F1.8326/zeroGT0/anyhit23**；比V2-only ΔTP+36/ΔFP+15/ΔFN−36/ΔF1+.0712；比full+3x3 ΔTP+6/ΔFP−11/ΔF1+.0384。Bootstrap B2000 seed0 95%CI：P[78.67,95.03]%、R[67.02,90.68]%、F1[.7506,.8896]；对V2 ΔR+13.53pp CI[+2.22,+24.63] P>0=.9985；ΔF1+.0648 CI[-.0285,+.1760] P>0=.8585（不显著优于V2）；对full+3x3 ΔF1 CI跨0；对full+2x2 ΔF1+.0886 CI[+.0207,+.1633]更明确。**仅下一轮候选池/待独立holdout；post-hoc/场景计数/非验收/不改默认**。
- **task-88** `rollback_regression_audit_r744.md/.json`：工作树全量pytest **1974 passed/2 skipped/2 xfailed（exit0，95.3s）**；HEAD clean worktree **1973 passed/3 skipped/2 xfailed（exit0，94.6s）**；差1条为clean无models/yolo11n.pt导致skip，非代码问题。回滚：旧commit b5dcab7/e0f8757/43d7a48有效，临时worktree实际回退b5dcab7成功smoke 26 passed，文件级restore往返成功。工作树352 tracked modified全部在reports/，349仅行尾，3份fusion报告有内容变化（需Lead复核）；关键未提交产物已陆续提交。**测试通过≠模型精度/验收**。


## 19:30–19:40 DSH崩溃后恢复：PPE pilot部分结果（task-84，HOLD）+ 融合/回滚已提交 + 重派5替身
- DSH 19:31左右卡死；恢复后mem可用7.0GB、无高残留；8同事中已交产物完整保留（融合/回滚已提交59f3e77）。
- **PPE/HB1204 pilot（task-84）**：脚本+报告已渲染（`ppe_data_pilot_r744.py/.json/.md`；部分完成，HOLD）。数据：HB1204/PPE_Detection CC BY4.0，Hf commit4d3c001e…，实际下载3086图/3086标签/**24885框/11类**（Boots/Gloves/Goggles/Hardhat/NO-Gloves/NO-Goggles/NO-Hardhat/NO-Safety Vest/None/Person/Safety Vest）；0空标签/0格式错/0越界；576×576RGB；1组md5重复；**1275源stem→3086图（905×3增强兄弟+369×1+1×2），naive按文件80/20会泄漏，已按源stem分组split（新train/val）**。训练被DSH崩溃中断（training_status=running；已有部分 sub16模型eval_result：val613图，mAP50 .0201/mAP50-95 .0057/P@.25 .0344/R.0114→极低；非最终模型）；报告HOLD、工地域非EHS、非验收、不改默认/权重留tmp。
- heat-specialist训练同被中断：仅完成数据准备（v13 heat_core train191框/140图；ChemEq+133；config A540/B673 train；内部val150；泄漏检查），epoch1验证时被杀无权重/无eval；重派`heat-recover-r745`写诚实partial报告。
- 重派短替身恢复缺失（DSH崩溃使原同事中断）：heat-recover-r745(task83 partial)、heat-ingest3-r745(task86 tests/report)、isfire-r745(task87 from tmp zip/extracted)、missing-box2-r745(task89)、riskdef2-r745(task90)。


## 19:45–20:05 恢复批成果：热源回复工具57 tests、missing定位覆盖低、热源pilot中断判定、7类风险定义提案
- **task-86 热源回复解析录入工具**：`scripts/record_heat_annotations.py`（941行；修1行多候选引用偏移bug）+`tests/test_record_heat_annotations.py` **57 passed** + `reports/fusion/heat_annotation_ingest_tool.md`；默认dry-run/--apply写`a3_heat_human_confirmations.json`/覆盖保护/冲突/计数对账；合成测试未apply真实。等用户热源回复即可用。
- **task-89 missing定位**：`scripts/make_missing_bbox_sheet_r744.py`+`a3_missing_bbox_sheet_01.png/.md`+`missing_box_localizer_r744.json`。高召回池V2+tiled(full/2x2/3x3)+fused，排除确认/拒绝，NMS.5：49→排除34→剩15→NMS后**11候选**：#41缺1→1独立候选(tiles3x3 wine glass .2568)；#37缺4→1独立候选(tiny bottle .2710)；#36缺6→**0新候选**；#22缺4→9候选但9/9面积84%–100%落在已确认瓶内(IoU.215–.498)→likely duplicate局部框无独立新物体。**至少13/15 missing无独立候选**→漏报对象基本不在现有proposal池，需用户描述方位/物名或重画；未发用户（可选）。
- **task-83 热源pilot恢复**：`reports/fusion/heat_specialist_pilot_r744.json/.md`（partial/interrupted；**INCOMPLETE_ABORTED_NO_VALID_HEAT_DETECTOR**）。数据：v13 heat_core train-only140图/191框(alcohol_lamp154,其余7类37框)+ChemEq25 v3新增133图/133框(alcohol_lamp)；A 540train/150val，B 673train/150val；负例池8206抽400；A3泄漏检查basename/SHA/dHash全0同场景（唯一dHash≤8 #34 vs ctg图经像素/目检排除）。真实训练19:28:43启动：实际yolo11n fallback/epochs14/batch8/640/CPU/threads12/AdamW lr.002（auto忽略lr0）；A到epoch1 train68/68后val1/10、B train62/85时被DSH崩溃杀；**0/14完成、无权重/results/A-B eval**。1-epoch bench复评A3 43图：yolo11s每图300框max_conf1.0→TP10/FP12890/F1.001549/零热源35/35图10500框；yolo11n每图40–105框→@.5 TP10/FP2652/F1.007485/零热源35/35图2163框；TP10是Σmin(gt,pred)被喷框饱和假象，不是检测成功。判定中断无有效热源检测器；不采用不改默认；未重训。下一步若批准：显式optimizer+lr、epoch/时间预算、checkpoint/resume、退化守卫；rare7类补样。
- **task-90 7类风险定义提案**：`risk_definition_proposal_r744.md/.json`（53KB/45KB）；7类全部**0/7可自动确认**，每类给定义草案/触发/排除/灰区→人审/证据。7条用户拍板见§文末：1 PPE三件套 vs 化学操作必需/006式；2 标签只算近看不可辨+非教学展示 vs 含远距/柜内；3 active仅明火/通电/发热指示（刚熄→人审）vs 刚熄也算；4 food实验区任何可辨 vs 已开封/暴露；5 spill仅液态滩/泄漏+阻挡 vs 陈旧/棕色残留也算；6 packaging破裂+无菌屏障/内容暴露 vs 受潮胀压皱也算；7 bulging任何明显鼓胀/变形 vs 仅试剂瓶 vs 仅鼓胀（commons035 auto+abstain是否整帧降人审）。需用户回复如1A..7A；非验收。


## 20:00–20:10 ISFire-4数据预备（task-87；isfire-r745）+ 无人值守上线/回滚/值班runbook（task-92；rollout-runbook-r745）
- **ISFire-4预备**（`scripts/isfire_prep_r744.py`+`isfire_prep_r744.md/.json`）：Zenodo23597694 CC BY4.0（zip内无LICENSE，需署名）；实测minimal包**5,004图/7,511框**（不是描述7,370图/11,010框；需完整版另取HF shahriar-5/ISFire-4）；SHA256 f4dc0e5c.../MD5 b4ea85...与meta一致；全部640×640；4类 black smoke/blue fire/white-gray smoke/yellow-orange fire；split train3094图4802框、valid1262/1734、test648/975；zip/解压一致；泄漏/重复审计（与A3/heat_core；跨split近邻风险）已写；**未训练、未改默认/blind、非验收**；建议作为flame/smoke补充分子，域差距大，需A3热源框评测。
- **无人值守runbook**（`unattended_rollout_runbook_r745.md/.json`，计划草案未上线/未批准/非验收）：当前唯一可推荐**Phase0 shadow默认关闭**；Phase1 canary需先补齐独立证据+值班/回滚演练；Phase2 limited autonomous当前**0/7类合格**；Phase3无资格。包括分阶段入口/出口、停止/回滚阈值、架构快慢双路+证据账本、回滚配置/模型/数据/代码+演练、on-call告警分级/人审SLA/升级/降级（worker timeout fallback/latest-wins/sensor unavailable）、P0-P2映射、法律/隐私/许可caveat；明确所有阈值SLA均为待审批建议初值，无用户承诺被推断。


## 20:10–20:20 sheet07预生成（task-93；sheet07-r745）+ Kimi视觉复核启动
- `scripts/make_bbox_sheet07_r745.py`+`a3_bbox_mini_sheet_07.png/.md`：V2f融合池#26(11框/GT5≈)、#16(17/GT12)、#24(17/GT12)、#03(17/GT16)共62框=52 V2+10 tile-only；其中8个tile-only完全落在V2框内、1个大部分重叠、仅1个独立零重叠(#24框17底缘.3052)→不等于10个新容器；框太多未发用户（作为后续难例/Kimi复核池）。
- 用户授权：**Kimi K3.1 Pro识别图像强；需要识别的可交它复核，能出可靠结果不用发用户**。已建task94-96并首次spawn（route前缀重复报错，立即改model=`kimi-k3.1-pro`重试）：kimi-bbox-r746(bbox小表05/06)、kimi-heat-r746(8图热源/active/总数)、kimi-missing-r746(missing15候选真伪/重复/漏报方位)。要求必须read_image看图，不确定写unclear，输出标`kimi-k3.1-pro` AI复核；非人工金标；高置信一致才采纳，冲突/不确定仍报告。


## 20:15–20:30 用户确认7条风险口径；KimiCode视觉复核首果（热源）；可调policy profile开建
- **用户微信确认**（原文记 `risk_definition_user_confirmed_r746.md/json`）：1A+**006正常**，且**1的口径要允许用户自己调节，之后六条也是**；2A+柜内清晰可见无标签瓶**算**；3B+**时间限制15s**（刚熄仍烫≤15s算active）；4B+食品在试剂柜归**management(reagent_management)**；5A；6A+**胀袋归container_bulging**；7A。已记7类config输入；未明确灰区默认保守人审（空包装/仅食品包装；commons035 auto+abstention整帧人审；近热源≤50cm默认可调）。**A4 R1 `F_reagent_label_nonempty` 与2A冲突→deprecated/需改v2**（近看清晰label absent/illegible算风险；远距/柜内看不清→human_review）；已通知a4-prereg2改写。已建task97可调policy profile并spawn。
- **KimiCode heat视觉复核**（task-95；`kimicode-heat-r746`，`kimi_vision_review_heat_r746.md/json`）：真读联系表+8原图；逐图热源总数与原GT一致（合计10）；**6个真热源未被旧候选框住**；#06左上电热板/电炉（①锅具区域②炉体同装置）；#08中央带金属网托盘方形电炉（active**unclear**：焦痕不能证明当前加热；原GT active=true→分歧）；#10白色玻璃门烘箱/干燥箱（非heating mantle；候选①对应设备但不加热）；#33右侧分图箱式加热炉（候选①为电脑边缘误检）；#34右下压力蒸汽灭菌器（无候选）；#35前景圆形电热板/搅拌器类（①②③均不成立；active否；总数1暂定low）；#39中下白色加热套/圆形电热器（①对应；②红灯泡误）；#43左蓝烘箱+右侧双工位加热装置（候选②阀组误；左烘箱yes/右工位yes/左工位unclear；active left oven yes/right station yes/left station unclear；总数3 med）。AI复核非人工金标，不改CSV/默认；原GT/active不改；#08/#43 active灰区需时序/人审（用户3B 15s窗口更需跟踪）。


## 20:28 Kimi missing复核落盘修复
- #36按Kimi高置信.96采纳GT7→5/missing4；A3 GT合计**243**；首次CSV写失败（多余reviewer列+先清空）已从f433aec^恢复45行并正确更新；确认JSON已在前commit。AI复核非人工金标；用户授权。


## 20:30–20:45 KimiCode bbox05/06/07复核（task-94）+ A4预注册addendum（task-91）
- **Kimi bbox复核**（`kimi_vision_review_bbox_r746.md/json`；实际read_image 3联系表+12原图；87框yes/no/unclear=87/0/0、去重76独立、10重复组、漏约70含下限）：高/中置信且与旧GT一致并写入confirmations为`ai_reviewed_kimi_match`：**#32（1号氮钢瓶yes high，漏右灰钢瓶→总2）、#40（2金色硬盒med，漏2→4）、#01（2白瓶high，漏6→8）、#39（7框全yes med，漏≈5→≈12）、#17（6框yes但1/6同瓶重复→独立5，漏≈5→≈10）**；A3容器计数不变（仍GT243；旧240/241/245历史）。
  * 未采纳/低置信/歧义仅记notes不改GT：#05（≥33 low）、#06（总4保守med，旧unknown不改）、#12（≥12 low）、#26（≈14 low）、#16（独立10 vs GT12 med）、#24（AI20 vs GT12 med，含底缘3截断瓶+门后4金盖瓶口径）、#03（独立15 vs GT16，差额无法定位，不凑数）。AI复核非人工金标；用户授权可靠结果不必发用户。
- **A4预注册更新版**（`a4_r1_preregistration_r745.md/.json`；a4-prereg2-r745；task91已完成）：§0-A记录用户7条口径；**R1 `F_reagent_label_nonempty` 与2A冲突→DEPRECATED/REQUIRES REDESIGN**；原H1/H2/dry-run仅历史post-hoc对照（normal30 22/28帧28槽→R1 14/28帧19槽；Pos-A4 4/4帧、ref-hit3/4不变；Pos-shadow3/4帧、1/4refhit不变；McNemar p=.00390625；verdict NOT_VALIDATED；failed gates not_dry_run/sample sizes/coverage）；v2 reagent gate草案（近看label缺失/脱落/破损/不可辨且非普通器皿/教学展示→保留候选/进规则；柜内清晰无标签瓶也算；远距/柜内模糊→human_review不算风险不自动抑制）；独立数据仍需normal≥60–100/positive≥20–30、coverage按v2重设冻结；脚本仅base/baseline别名最小补丁；非验收。


## 20:35–20:50 KimiCode热源bbox弱标签（task-98；kimicode-heatbbox-r746）+ XQC-SWARM仓库评估
- `kimi_heat_bboxes_r746.json/.md` + `kimi_heat_bbox_overlay_r746.png`（2800×4320，2列×4行目检）：真读工作表+8原图，给**原图像素bbox**（all in bounds, non-degenerate）：#06 [84,51,191,96] high（左上电热板）；#08 [52,67,203,228] high（中央带网托盘方形电炉，active unclear）；#10 [23,135,222,322] high（白色烘箱/干燥箱）；#33 [798,24,1035,360] high（右侧分图箱式加热炉）；#34 [624,306,730,431] med（右下压力蒸汽灭菌器）；#35 [201,374,269,431] low（左侧分图前景圆形电热板/搅拌器，类别暂定）；#39 [62,187,132,241] med（中下白色加热套/圆电热器）；#43 H1 [44,130,164,284] high（左蓝烘箱）、H2 [324,190,375,338] med、H3 [369,190,415,338] med（右侧双工位加热装置两位）。8图10热源=1+1+1+1+1+1+1+3=10；多面板图用整幅原图坐标。**AI弱标签非人工GT**；不改CSV/默认/blind/不训练/未commit(此条Lead提交)；用途：热源对象级评测/若用于训练须防A3评测泄漏（仅8张评测图，不可入训练）。
- 用户问XQC-SWARM仓库：`malonehedges/XQC-SWARM` parse（gh-proxy）为3.8KB提示词技能包（README49B+SKILL.md3.7KB），2026-12-12创建、1 commit、94 stars/1 fork、无license/无release/无代码测试；内容为xQc术语（swarm it/硬swarm→并行子agent、文件归属、Lead整合、机器吃力降并发；giga cook→实现+试坏case；Astra'd强制Astra；overcooked取消；proof更新；handoff）。建议：不当框架/依赖、不因无license原文抄；可借“按资源动态降并发、proof、handoff/overcooked”原则；同主题工程化可另查christinezh00/swarm-it（未验证）。


## 20:35–20:45 用户可调风险口径profile落地（task-97；riskpolicy-r746）
- `config/risk_policy_r746.json` + `src/risk_policy_profile.py` + `tests/test_risk_policy_profile.py` **73 passed**（29函数/73参数化）+ `reports/fusion/risk_policy_profile_r746.md`。
- 7类rule全部`user_editable=true`/`all_user_tunable=true`；逐参数`param_sources`区分user_confirmed_2026-12-19 vs default_assumption（50cm、空包装、commons035默认等标注可调）。关键：case_006=normal；reagent近看缺失/破损/不可辨算、远距/柜内看不清→human_review、柜内清晰无标签瓶算；active_option=B、residual_heat_active_window_s=15（0–300）；food仅opened/consumed/exposed，试剂柜食品→reagent_management；puffy_bag_risk_type=container_bulging；R1 F_reagent_label_nonempty仅存在`deprecated_rules` status=deprecated_contradicts_user_2A，不可作risk_type。默认effective_policy_hash=b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e（sha256 canonical，不含时间戳/revision）。Override实测：set_param flammable_near_heat Residual window15→30→p2=30/p仍15/revision+1/user_modified=true/save-reload保留；hash e674ffa7...；PPE只需手套、006→risk示例/CLI可用。**wired_into_default_pipeline=false**；未接rules/A4 gate；15s窗口待状态机；不是验收/无自动确认验证。


## 20:40–21:00 KimiCode真实EHS 45图7类风险AI视觉复核（task-99；kimicode-riskaudit-r746）
- `kimi_risk_type_audit_r746.md/json`：覆盖**45/45图、315项类型判定**；真读5张contact sheets+39原图；按用户确认7条口径；**AI视觉复核，非人工金标/非验收**；未改CSV/默认/blind/gold；无训练。
- **yes共19项/17图**：ppe_missing1、reagent_management8、flammable_near_heat5、food_or_drink3、spill_or_obstruction0、packaging_damage0、container_bulging2。重点图：热源/可燃物 #04,#10,#33,#34,#43；无标签/不可辨 #03,#06,#13,#33,#35,#36,#39,#45；食品 #18,#41,#42；严重变形 #27,#29。active_heat：yes5图、unclear6、no34。
- **与A3热源差异**：#10/#33/#34 原active=false但Kimi见通电指示→yes；#08原true静帧保守unclear；#04热源字段空白、#20 heat=0但见高温设备线索。**#21/#44有纸箱通道/出口阻挡但无液体泄漏，严格5A未判yes→建议增加纯obstruction类别/口径（用户可调）**。
- 用途：首份真实EHS多风险类型AI复核，可用于A4/端到端覆盖、下一轮补标/复核与policy gate校准；不得当gold/验收；原A3 CSV未改（GT243）。


## 20:50–21:05 KimiCode normal30按用户7条口径复核（task-100；kimicode-normal30-r747）
- `kimi_normal30_policy_review_r747.md/json`：真读4张3×3 contact sheets覆盖30帧+22候选原图+放大图；054/055 HTTP400无raw，看转换PNG保持abstain不计入22/28；AI复核非人工金标/非验收/非FPR召回证据。
- **A4 22候选帧→按用户口径：any_true_risk 4（006 reagent；035 PPE；044 reagent；046 reagent）/ normal_or_false_alarm 12（021,031,037,042,051,061,064,066,067,068,069,071）/ human_review_unclear 6（005,011,016,045,047,049）**。槽：reagent22→yes3/no12/unclear7；PPE4→yes1(035)/no3；spill2→no2；合计 yes4/no17/unclear7。
- 4个true与用户原`normal_confirmed`冲突→**不覆盖用户标签，单列需user裁决/口径例外**：006 PPE按1A正常，但右侧柜内清晰无标签试剂瓶按2A仍算reagent；035台前操作蓝衣非白大褂/无护目镜（手套有，A4证据“未戴手套”不准确）→PPE yes；044近景蓝盖无标签试剂/储存瓶；046橙盖红框空白标签。其余12误报主因：普通玻璃器皿/教学展示（021/031/037/042/061/064/066/067/068/069/071等）、标本管/产品展示;6人审：远距/暗光/柜内/裁切标签不清 or 时间状态不明。
- 门控建议：reagent v2近景+清晰标签/上下文；远距/裁切/柜内→对象级人审（不静默丢）；普通玻璃器皿/教学展示排除；PPE hands-on三件套+exemptions/006；spill需液体AND阻挡；**不用纯置信度门**（高置信仍误报如021/061/066/068/071）。下轮需新鲜独立正常+覆盖七类正例盲测；本批仅post-hoc假设。


## 21:10–21:25 热源专项第二轮（task-101；negative）+ 可执行shadow policy gate（task-102；57 tests）
- **热源第二轮**（`heat_specialist_pilot2_r747.py/.json/.md`；单进程configA yolo11n，显式AdamW lr0=.001，6/6 epochs，wall594.8s，threads8/workers2，A3未入训练；Kimi热源bbox AI弱框诊断）：
  * 内部val mAP50曲线：0.4104→0.2201→0.3374→0.6882→**0.8460**→0.7982（max .8460，判定学到内部域信号）。
  * **A3 43热源图（8正/35零，GT10）规定conf sweep .1–.5：全部零预测（TP0/FP0/FN10；clean-but-empty不是高精度）**；正图最大conf .0347(#08)，零热源图最大conf .0656(#38)；Kimi弱框IoU诊断@≥.1 TP0/FN10。
  * 低阈值post-hoc诊断（低于规定sweep，不改结论）：conf.01 TP6/10但FP85、零热源误报22/35图；conf.02 TP1/10、zeroheatFP11/35；conf≥.035 TP0；无同时TP≥5且零热源FP图≤1工作点。
  * **verdict negative**：内部val会学但A3域不迁移/过拟合内部v13 val；不采用/不改默认/阈值/blind/CSV；best权重留tmp。证据说明A3域热源专项仍需更多真实EHS热源框/域适应。
- **可执行shadow policy gate**（`src/risk_policy_gate.py` + `tests/test_risk_policy_gate.py` **57 passed** + `reports/fusion/risk_policy_gate_r747.md`；零API；读config/risk_policy_r746.json；wired default=false）：7类可调判定，risk_candidate/human_review/suppressed + reasons/evidence_used/policy_hash/audit；confirmed_findings恒0/never mutate/fail-closed；实现PPE 1A+006 normal+豁免、reagent 2A（近看缺/破/不可辨+非普通/教学豁免；柜内清晰无标签算；远距/柜内不清→人审）、active3B（heat_active或residual age≤15s；+独立明确易燃物+同台≤50cm+无隔挡）、food4B（opened/consumed/exposed；密封不算；试剂柜→reagent_management路由）、spill5A（液体+阻挡→risk；仅其一/未知→human保留；旧渍/棕色残留→human）、packaging6A（破裂+屏障破坏/内容暴露；puffy→container_bulging路由；皱/陈旧/仅标签/外盒→suppressed）、bulging7A（明显鼓胀/严重变形→risk；轻微凹陷/褶皱→suppressed；遮挡→human）；override15→30实测改变决策且原policy不变。**口径歧义**：5A config文案“或”vs Kimi/任务按“液体AND阻挡”→本gate保守仅两者皆备才risk_candidate，单条件→human_review；待用户确认；纯阻挡#21/#44建议新类别。仅合成测试，未接真实流/默认/非验收。


## 21:30–21:45 Kimi 45图风险审计→结构化AI风险标签v1（Lead补做task-105；ai-risklabels-r748上下文爆）
- `scripts/build_ai_risk_labels_r748.py`+`a3_ai_risk_labels_v1.json/.md`：45图逐图 ai_risk_types_yes/partial/unable、evidence、active_heat、A3容器/热源/active对照、review_flags；明确AI非人工金标/非risk_types_gt/非验收；不改CSV/gold。yes19项/17图（PPE1/reagent8/heat5/food3/spill0/pkg0/bulging2）；partial：PPE3/reagent9/heat3/food6/bulging1；active yes5/unclear6/no34。建议复核：AI active=yes vs A3 false #10/#33/#34；A3 true vs AI unclear #08；热源元数据 #04/#20；纯阻挡#21/#44新类；#27/#29严重变形不改容器计数；AI yes reagent #03/#06/#13/#33/#35/#36/#39/#45与food #18/#41/#42。


## 21:30–21:50 GT243/对象GT v2（task-103；gt243-objgt-r748）+ policy gate接A4（task-104；Lead补做adapter）
- **对象GT v2**（`a3_object_gt_v2_r748.py/.json/.md`）：24确认记录=17采用（12 human +5 Kimi AI-reviewed：#32/#40/#01/#39/#17）+7条notes不采纳；**58提案→唯一接受53/拒绝4/重复1；missing32（human13+Kimi19）；GT85（human49+Kimi36；旧83→85）；precision剔重53/57=92.98%（含重53/58=91.38%）；recall53/85=62.35%**；human-only 12图：确认36/拒4/缺13/GT49 P90%/R73.47%；Kimi-only5图：确认17/缺19/GT36 P100%(剔重)/R47.22%；#40 V2无提案用sheet05 tiled框；#17 box6重复；Kimi非人工金标/非随机/V2循环/只确认框身份非IoU mAP/非验收。
- **GT243场景重算**（`a3_reconciled_eval_gt243_r748.py/.json/.md`；37数值图243=#36 5/#25 7；GT245→243仅#36-2；17方法全部TPΔ0/FPΔ0/FN−2→R/F1仅分母升）：V2 158/12/85 P92.94%/R65.02%/F1.7651；切块full+2x2 163/30/80 F1.7477；**full+3x3 188/38/55 P83.19%/R77.37%/F1.8017最高F1**；2x2+3x3 191/85/52 P69.20%/R78.60%/F1.7360；ms640+960+1280 156/5/87 P96.89%/R64.20%/F1.7723；COCO-s640 118/1/125 P99.16%/R48.56%/F1.6519；COCO nano 87/0/156 P100%/R35.80%；lab 12/2/231 R4.94%；fused extra 194/27/49 P87.78%/R79.84%/F1.8362（extra非核心/非验收）。容器-only门槛通过集合不变(V2,full+2x2,full+3x3,2x2+3x3)；post-hoc dev场景计数粗评/无bbox GT/非验收；旧GT245/241/240作废。
- **policy gate × A4**（`scripts/policy_gate_on_a4_r748.py` + `policy_gate_on_a4_r748.json/.md`；shadow Only；文本规则启发映射，缺字段留空→human）：
  * normal30 28槽（22帧）→**risk_candidate4/human_review8/suppressed16**；frame-level: risk_candidate4/human_review8/suppressed10? (see json)；与Kimi normal30参考22候选帧**一致20/22=90.91%**：Kimi any_true_risk4→gate risk_candidate4全中；Kimi误报12→gate suppressed10+human_review2（067/071保守人审）；Kimi human_review6→gate human_review6。按类型：PPE 4→1risk/3suppressed；reagent22→3risk/8human/11suppressed；spill2→2suppressed。
  * 其他tags（无Kimi对照）：pos_a4 7槽→0 risk/6 human/1 suppressed；norm_a4 6→0/3/3；pos_sh3→0/3/0；norm_sh4→1/1/2。**pos_a4正例参考几乎全落人审→映射字段缺失/过保守，不能当召回gate，不可部署**；需结构化证据提取/预注册独立测试。non-default/非验收/非FPR/非召回证据。


### 21:50 修正：adapter agg frames_by_decision按tag过滤
- 之前`frames_by_decision`跨tag混算(37帧)；已修脚本重跑。normal30 22候选帧 frame-level：按json `gate_by_tag.normal30.frames_by_decision`（risk/human/suppressed）；slots risk4/human8/suppressed16与Kimi一致20/22不变。


## 21:50–22:00 KimiCode missing bbox定位A：human12图 missing13（task-106；kimicode-missbbox-human-r749）
- `kimi_missing_bboxes_human12_r749.json/.md` + `kimi_missing_bbox_overlay_human12_r749.png`（1640×1300，2×2；read_image原图+overlay目检；13框原图边界内/非退化/无重复）：**AI弱标签非人工GT/非bbox验收**，不硬改GT。
- #41：M1 [5,187,70,237] low/unclear（左下白桌皱缩透明物，可能软包装非杯/容器；missing1未像素独立确认）；#37：M1红盖大透明壶[117,53,217,137] high/yes、M2小黄液瓶[218,79,254,140] high/yes、M3极小小瓶[122,82,142,112] med/unclear、M4前景宽浅绿边玻璃碗碟[90,109,239,170] med/unclear（4数依赖小瓶与碗碟容器口径）；#36：M1左端[32,0,202,301]、M2左中[190,71,311,297]、M3中央[304,62,480,293]、M4右中带柄[472,83,598,289]均high/yes（5只壶视觉强，旧总7偏高2）；#22：M1后排左蓝盖白瓶[118,54,181,140] med/yes、M2中白罗纹盖[248,69,316,158] high/yes、M3右带柄大透明壶[318,68,410,184] high/yes、M4最右红盖透明瓶[386,93,432,176] med/yes（下缘估计；5确认+4后排=9）。共13框=8 high/4 med/1 low；3 unclear容器属性。用于训练/更强用途需人工或独立复核；下一步Kimi5图missing19（B路）在跑。


## 21:55–22:05 KimiCode missing bbox定位B：Kimi5图 missing19（task-107；kimicode-missbbox-kimi5-r749）
- `kimi_missing_bboxes_kimi5_r749.json/.md` + `kimi_missing_bbox_overlay_kimi5_r749.png`（原图+overlay已read_image目检；19框边界内/非退化/无重复）；**AI弱标签非人工GT/非bbox验收**；不改GT/CSV。
- #32（1）：M1 [150,68,219,401] high/yes 右侧灰钢瓶。#40（2）：M1 [391,190,429,222], M2 [433,190,480,221] 均**low/unclear**（可能包装/前盒局部；不能确认两独立容器）。#01（6）：M1 [48,183,92,289] med/yes, M2 [84,220,137,323] high/yes, M3 [112,183,157,273] med/yes, M4 [143,188,183,298] low/unclear, M5 [169,211,211,322] high/yes, M6 [190,184,228,319] low/unclear（可能M5袋壁/瓶缘重复）。#39（5）：M1 [177,67,207,135] high/yes, M2 [119,84,163,122] med/yes, M3 [50,115,99,183] med/yes, M4 [151,155,201,202] med/yes, M5 [134,150,165,183] low/unclear。#17（5）：M1 [181,163,204,269] low/unclear, M2 [227,174,258,283] med/yes, M3 [281,166,317,280] high/yes, M4 [120,118,151,165] med/yes, M5 [336,0,360,45] low/unclear；C6为C1重复未另计。
- 汇总19框：high5/med7/low7；容器yes12/unclear7。两路human13+Kimi19=32 missing框均有AI估计（human路8high/4med/1low,3unclear；Kimi路5high/7med/7low,12yes/7unclear）→可用于AI弱标注对象GT候选，但含多unclear/低置信（#40两框、#01 M4/M6、#17 M1/M5、#39 M5等），不得当人工GT/验收；训练前需人工或独立复核。


## 22:05–22:15 热活动15s余热状态机（task-108；Lead补做，heatstate-r749上下文爆）
- `src/heat_activity_state.py` + `tests/test_heat_activity_state.py` **17 passed** + `reports/fusion/heat_activity_state_r749.md`。
- 实现用户3B：可见热指示（heat_observed/active_indicator/heat_active任一True）→active并刷新last_heat_seen；最后指示后明确熄灭/无热：age≤15s→active(residual)；>15s→inactive；新热指示重置。无信号/坏时间戳/倒退/异常→unclear fail-closed；不自动清空/确认。窗口读policy(15可调0–300)，set_param 15→30实测inactive→active；to_gate_fields→policy_gate (active heat/ residual≤15窗口 / inactive / unclear→human)；集成测试：余热+独立明确易燃物同台≤50cm无隔挡→risk_candidate；>15s→suppressed；unknown→human_review。单轨状态机/未接默认/未在真实视频校准/非验收。


## 22:05–22:15 全量回归/clean worktree/回滚审计（task-109；regression-r749）
- `regression_audit_r749.md/.json`：工作树最新HEAD `79896c7` **2178 passed / 2 skipped / 2 xfailed / 0 failed**（42.80s，含heatstate17；首次834143d 2161 passed）；clean worktree `79896c7` **2177 passed / 3 skipped / 2 xfailed**（39.67s；唯一差异clean缺ignored models/yolo11n.pt→多1skip）；新增247 tests全过(73+57+57+43+17)无既有行为回归。
- 未提交清单快照355M+604??（src/tests/configs/docs无未提交；主要是reports历史/数据/tmp/工具产物；具体清单在JSON）。
- 回滚：b5dcab7/e0f8757/43d7a48均有效且HEAD祖先；43d7a48临时worktree smoke 73 passed（collect基线1935 vs最新2182）；文件级restore往返成功；临时worktree已安全移除；主工作区未被reset/clean。
- **快照哈希问题**：主工作树v2.0–v2.3 SHA256SUMS 16/16通过，但clean checkout因.gitattributes eol=lf将md/csv CRLF转LF→12/16不匹配（仅换行差异）；旧快照不改，需新建canonical LF版本或ERRATA/规范化（已开task112）。
- 测试通过≠模型精度/验收/盲测；本次无推理/精度结论。


## 22:15–22:35 KimiCode结构化A4证据字段（task-113；kimicode-a4fields-r750）
- `kimi_a4_structured_fields_r750.json/.md`：非normal30的**20槽/15帧**（pos_a4 7/4、norm_a4 6/4、pos_sh 3/3、norm_sh 4/4）；read_image实看8张唯一原图；93字段均带evidence_sentence+confidence，**13个未知保留null**（label_state6/ordinary_glassware7；null≠否）；reviewer kimi-k3.1-pro, user_authorized=true, ai_review_not_human_gold=true, not_acceptance=true。
- 视觉参考：**risk 2 / human_review 9 / no_risk 9**；pos_a4 7槽=risk1/human4/no_risk2（ehs003 reagent近景柜内多瓶illegible→risk；ehs014 food闭合→no_risk；ehs014桌面插线板spill→no_risk；ehs003旧干渍/ehs028远距/ehs014试剂身份不清/ehs044纯纸箱挡门→human）；norm_a4 no_risk5/human1；pos_sh risk1/human2；norm_sh no_risk2/human2。
- **Lead独立重放**：20槽structured_fields直接喂`risk_policy_gate.evaluate_candidate`→**risk_candidate2/human_review9/suppressed9，与Kimi视觉参考20/20一致、0 mismatch**；无输入mutation；policy hash b3a9d448…（agent offline crosscheck同20/20）。
- 对比启发式adapter（pos_a4 0risk/6human/1suppress）→结构化证据后pos_a4 risk1/human4/no_risk2，说明瓶颈是证据字段非gate逻辑；但4个pos_a4参考帧仅ehs003 reagent自动risk，其余3帧落human（未误杀/未自动升级；纯阻挡#ehs044仍human→5A歧义/新类）；同dev post-hoc AI复核非gold/非FPR召回验收/非盲测。


## 00:20–00:35 对象GT v3 AI弱标注版（task-111；Lead补做，objgt-v3-r750上下文爆无文件）
- `scripts/a3_object_gt_v3_ai_boxes.py` + `a3_object_gt_v3_ai_boxes.json/.md`：合并 `a3_object_gt_v2.json` + Kimi两路missing bbox。
- **17图；53确认框（human-WeChat36 + Kimi AI-reviewed确认17）+ 32 Kimi AI估计missing框 = 85框**；逐图合计=GT85全部一致；v2/CSV/GT243未改。
- AI估计框质量：high13/med11/low8；container_certainty yes22/unclear10；**需人工/独立复核10个**（low或unclear）：#41 AI-M1、#37 AI-M3/M4、#40 AI-M1/M2、#01 AI-M4/M6、#39 AI-M5、#17 AI-M1/M5。质量层：confirmed53 / ai_high_yes13 / ai_med_yes9 / ai_needs_human_review10。
- 重叠诊断IoU>0.05共35对（仅提示，不自动合并/删除；含confirmed-confirmed与AI-confirmed投影重叠如#22 AI-M1 vs 确认3 IoU.226、#36 AI-M4 vs 确认1 .136；可能前后遮挡/重复需复核）。
- 用法：confirmed_only=17图/53框（仍含Kimi确认17、V2提案接受循环、非随机，仅dev）；ai_box_complete=17图/85框**仅弱预训练/候选生成/补标候选**；**禁止称人工GT、禁止独立test/mAP≥90%/漏报<10%验收**；32 AI框需人工或独立复核，尤其10个low/unclear；不改gold/blind/source auth/非验收。


## 00:20–00:45 KimiCode blind_v2 provisional-only AI复核 A/B（task-114/115；104条第0–69）
- `kimi_blindv2_provisional_review_r750_partA.json/.md`（35图，bv2_0002–0053，逐张read_image）：**yes4/partial10/no21**；risk_type counts reagent5, flammable_near_heat2, food2, spill5；与provisional状态一致6/35、冲突29。明确yes：bv2_0002暴露食物、bv2_0016干燥箱近纸箱（Kimi判flammable_near_heat，provisional为spill）、bv2_0024地面积液、bv2_0049无标签液体容器；灰区如bv2_0013/0020/0021/0053液体vs旧渍、bv2_0018热源活性/易燃不明、0038/0050远距标签不可核。
- `partB.json/.md`（35图，bv2_0054–0096）：**yes5/partial17/no13**；risk_type reagent7, spill16；与provisional一致8/35、不一致27。
- A+B合计70图：**yes9/partial27/no34**；与provisional状态一致14/70（20%）——**provisional模型标签明显偏松；不能当gold/验收**。均为Kimi AI内部复核，非人工金标/非gold/不改snapshot/授权状态（source auth pending/is_gold=false）。
- C组（bv2_0097–0140? 34条）仍在写（暂28条，缺bv2_0141–0147中6条）未提交；待完成后合并分析。


## 00:20–00:40 blind_v2内部快照canonical LF新版本r5（task-112；snapshot-v24-r750）
- 新快照 `reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/`（7文件；snapshot id blind_v2_v20261220_lf_canonical_r5; version 2026-12-20.5；147行×28列；全LF 0 CRLF）；报告 `blind_v2_snapshot_lf_canonical_r750.md/.json`。
- 与r4/v2.3语义完全一致：CSV仅CRLF→LF（保留BOM；86752→86604B，差148B=148行尾；147行每字段相等）；manifest counts/flags/ auth等与r4一致；human43/no26/partial8/yes9; merged yes96/partial25/no26; conflicts0; source auth147 pending; is_gold=false/eval eligible=false；不是新标注轮/不是复审/不是新授权/不是gold。
- 可移植校验：SHA256SUMS 6项（不含自身，其bytes500/sha e2f42c…记报告）；主工作树6/6 OK；临时clean worktree（detached HEAD e3e5b48）复制r5后6/6 OK（staging+checkout重新检出仍6/6、全部i/lf w/lf）；旧r4同clean仅1/4通过（3项CRLF→LF），复现回归审计12/16结论；旧21快照文件SHA/bytes/mtime全部未改。
- 限制：仍内部非金标、source授权147 pending、is_gold=false、evaluation_eligible=false、blind_metric_eligible=false、非验收；本次不修改授权/gold/默认指针。


## 00:40–00:55 KimiCode blind_v2 provisional-only AI复核 C + 104合并（task-116；kimicode-blindv2-c-r750）
- C组34图（bv2_0098–0147）：**yes3/partial16/no15**；与provisional一致5/34；明确yes：bv2_0109、bv2_0111（试剂标签缺失/不可辨→reagent）、bv2_0139（水果开放暴露→food_or_drink）；冲突：11张纯阻挡无液体未判yes、0120/0123液体新旧不明、0142热源active/易燃无法核实、密封饮料按4B no。
- 合并 `kimi_blindv2_provisional_review_r750_combined.json/.md`（A35+B35+C34=104，exact cover）：
  * **Kimi yes 12 / partial 43 / no 49**；与provisional状态一致19/104=18.3%。
  * 混淆：provisional yes 87→Kimi yes11/partial35/no41；provisional partial 17→Kimi yes1/partial8/no8。**provisional模型标签极松（87 yes vs Kimi12 yes），不能当gold/验收**。
  * Kimi yes类型：reagent_management8、food_or_drink2、flammable_near_heat1、spill_or_obstruction1；active_heat yes1/unclear3/no100。
  * yes IDs：bv2_0002,0016,0024,0049,0054,0055,0060,0091,0095,0109,0111,0139。partial43/no49明细在JSON。
  * 仍Kimi AI内部复核非人工金标/非gold/非验收/非盲测指标；snapshot r4/r5未改（source auth147 pending/is_gold=false）；104条仍缺人工复核/仲裁；建议作为补标线索或另存AI内部快照候选，不直接写gold/blind。


## 00:25–00:45 端到端shadow orchestrator v2（task-110；orchestrator-v2-r750）+快照r5提交后复验
- `src/autonomous_risk_orchestrator.py`（57KB）+ `tests/test_autonomous_risk_orchestrator.py` **43 passed**（Lead独立复跑0.25s；相关批233 passed）+ `reports/fusion/autonomous_risk_orchestrator_r750.md`：ShadowRiskOrchestrator(policy=None, window_s=None, debounce_frames=2) 输入**已结构化逐帧记录**（timestamp/frame_id/camera_id/track_id/candidates+gate字段/evidence + optional heat_observation）；每(camera,track) HeatActivityState→flammable候选补齐/冲突保守human；policy gate→每候选risk/human/suppressed；帧级human>risk>suppressed>no_candidate；连续risk≥debounce_frames→alert_candidate_after_debounce（仅待人工确认告警候选，不是confirmed）；human_review_queue；append-only哈希链账本(prev_hash+sha256 canonical, verify_ledger/tamper检测, rollback_to仅截账本)；fail-closed；confirmed_findings恒0/auto_confirm_allowed=false/auto_confirm=false/wired_default=false；policy override15→30测试；无输入mutation。
- 限制：输入为结构化候选非原始像素；检测/证据抽取未接；未接默认/runtime/存储；合成测试非真实视频/非验收；单轨候选/无跨轨融合；无自动处置。下一步接Kimi/A4结构化证据+真实视频回放+人审接口。
- **快照r5提交后复验**（`blind_v2_snapshot_lf_canonical_r750.md/.json` rev2）：Lead提交a9286f3后全新clean worktree直接检出含r5提交→git status r5 0行、7文件i/lf w/lf attr/text eol=lf、SHA6/6、147行/计数同r4；旧快照0改动；报告addendum已提交。


## 00:40–00:55 KimiCode normal30 28候选槽结构化gate字段（task-117；kimicode-normal30fields-r751）
- `kimi_normal30_structured_fields_r751.json/.md`：normal30 28槽/22帧；22张原图均read_image+5张放大；每槽original_bound_evidence、structured_fields、逐字段evidence/confidence、verdict、r747对照；字段值134、null16（label_state11/ordinary_glassware3/present_ppe1/scene_mode1；12槽含null）。
- **槽级 risk4/human_review7/no_risk17；帧级 risk4/human6/no12**；risk帧=commons_006/035/044/046；与r747槽级**28/28一致、0冲突**。关键修正：046不是完全空白标签而是浅淡不可辨字迹→illegible（仍risk）；035实际戴gloves，PPE风险=缺lab_coat+goggles。
- **Lead独立重放**：28槽structured_fields直接喂`risk_policy_gate.evaluate_candidate`→**risk_candidate4/human_review7/suppressed17，28/28一致、0 mismatch**，policy hash b3a9d448…；无mutation。
- 006/035/044/046 risk仍与原用户normal_confirmed口径冲突，**不覆盖用户标签**、单列待裁决；AI同dev post-hoc复核非gold/非FPR召回验收；未改A4/标签/default/blind。
- 至此48槽结构化证据齐全：dev20槽（task-113：risk2/human9/no9）+normal30 28槽（risk4/human7/no17）；orchestrator回放同事已通知并入。


## 00:45–01:05 Kimi结构化证据→shadow orchestrator回放（task-119；Lead补做，orchestrator-replay-r751上下文爆无文件）
- `scripts/replay_orchestrator_structured_r751.py` + `orchestrator_structured_replay_r751.json/.md`：输入dev20槽/15帧（kimi_a4_structured_fields_r750）+ normal30 28槽/22帧（kimi_normal30_structured_fields_r751），48槽/37帧，按tag+sample分组；静态帧每sample一帧、无heat_observation、不伪造15s时序。
- **槽级：risk_candidate6 / human_review16 / suppressed26 = 参考48/48一致**（dev20 20/20：2/9/9；normal30 28/28：4/7/17）；**帧级同优先级rollup一致37/37**（dev20 15/15；normal30 22/22）。
- **保守优先级说明**：orchestrator帧级 human_review > risk_candidate > suppressed；混合帧（pos_a4 ehs003、normal30 035=PPE risk+reagent human）整帧落human，因此“只要任一risk就算risk”口径下 dev参考2帧risk→orchestrator1、normal30参考4→3（非漏报/非错报证据；是保守策略选择）。
- human_review_queue=16；alerts_triggered=0（静态单帧无连续帧→防抖不触发；43+17单测覆盖防抖/热时序）；ledger记录37/37 verify=True（哈希链）；dev head fee463…、normal head 1a2332…；policy hash b3a9d448…；无mutation。
- 仅组件连通/AI证据一致性；同dev post-hoc AI非gold/非FPR召回/非真实视频/非验收/未接默认。

## 00:45–01:00 Kimi 45图AI yes风险对象bbox弱标签（task-120；kimicode-riskbbox-r751）
- `kimi_risk_type_bboxes_r751.json/.md` + 5 overlay png（01–05）：17张原图read_image+12处4倍放大；19/19 AI yes findings有bbox、unclear0；**45个bbox对象**=PPE1/reagent24/flammable_near_heat14/food4/container_bulging2（spill0/packaging0）。
- 例：#04 heat_source[108,25,375,285]high+nearby_flammable木托盘[90,263,368,335]high；#10 heat[20,140,221,324]+纸张+纸箱；#18 exposed_food袋[322,57,425,216]high；#27严重变形纸箱[126,244,180,331]med；#03/#06/#13/#33/#35/#39等瓶体框。
- **AI估算弱标签，非人工GT/非bbox验收**；#33/#35/#39小图/遮挡框低置信需人工复核；仅供弱监督/证据定位/复核，不作独立测试集；不改A3/标签/default/blind/gold。


## 00:50–01:10 blind_v2 AI复核内部候选快照r6（task-118；Lead补做，snapshot-r6-r751上下文爆无文件）
- 新目录 `reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_review_candidate_r6/`（7文件；147行×44列；原r5 28列值全部保留不变；全LF；SHA6/6）；r5/r4未改；报告 `blind_v2_kimi_ai_snapshot_candidate_r6.md/.json`；脚本 `scripts/build_blind_v2_kimi_ai_snapshot_r6_r751.py`。
- 43 human行原标签/证据/来源不动，human_reviewed=True；104 provisional-only行新增 `kimi_ai_visual_status`等（Kimi AI：yes12/partial43/no49；yes-only类型 reagent8/food2/heat1/spill1；active heat yes1/unclear3/no100），human_reviewed=False；merged_v6：yes21/partial51/no75；origin human_wechat43/kimi_ai_visual_review104。
- provisional vs Kimi AI状态一致19/104、**冲突85/104**（原provisional列保留；kimi_ai_provisional_status_conflict标记；未人工仲裁）。
- **仍非gold/非验收**：is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible全False；source authorization147/147 pending；public_release_allowed=false/protocol_frozen_labels=false/model_run_count=0；无frozen_labels/freeze_manifest；104仍未人工复核；不替代r5；不能用于盲测指标/验收/称人工gold。用途：内部工程测试/人审优先队列（partial43+冲突85）/AI证据审计/差异分析。


## 01:00–01:15 容器微调pilot v3（task-122；container-pilot-v3-r752爆上下文只留probe→Lead低内存补跑）
- `scripts/container_pilot_v3_r752.py` + `container_pilot_v3_r752.json/.md`：单进程CPU threads4/workers0/batch2/imgsz512/yolo11n init/AdamW lr0.001/epochs≤20 patience5；启动前RAM1.68GB free（≥1.0阈值）；实际跑11 epochs（早停；结果csv），22.6s；RAM end1.91GB。
- 数据：train=human_only_12图**人工确认框36**；val=Kimi-reviewed 5图（#32,#40,#01,#39,#17）**Kimi AI复核确认框17**（AI复核接受V2提案；循环/非随机/非人工GT/非独立）。
- **结果（val 5图17框）：mAP50 0.3473 / mAP50-95 0.1662 / P 0.1121 / R 0.5882**（高召回低精确；最终epoch掉到mAP50 .1678；best权重tmp runs/v3_n512_b2/weights/best.pt）；**诊断性负结果，不采用/不改默认/阈值/blind**；与旧pilot2（val20 human框、COCO-s .8942）不可直接比较，本轮无同val baseline；非验收，需更多人工对象框+独立test。


## 00:55–01:20 Kimi盲评43张partial二轮+104合并；orchestrator补丁44 tests；回归r752
- **Kimi partial二轮**（task-121；kimicode-blindv2-partial-r752）：43/43首轮partial原图+3x放大（0068另4x裁剪）→**二轮yes5/partial9/no29**（解决34：partial→yes5/→no29；仍partial9）。二轮yes：bv2_0013、0022、0047、0090、0142；仍partial：0018、0037、0038、0050、0068、0100、0101、0115、0123。`kimi_blindv2_partial_secondpass_r752.json/.md`。
- **二轮合并** `kimi_blindv2_secondpass_combined_r752.json/.md`：104张最终AI标签 **yes17 / partial9 / no78**（首轮yes12+二轮5；首轮no49+二轮29；partial9仍留）；最终yes类型 reagent12/food2/spill2/heat1；active heat no100/yes1/unclear3；仍Kimi AI非人工gold/非验收/不改r6/授权/gold；r6首轮快照保持不动（未建r7）；9仍partial+冲突需人工仲裁。
- **orchestrator post-commit补丁**（orchestrator-v2-r750后续改动）：verify_ledger接受EvidenceLedger对象、EntryLedger __getitem__/__iter__、window override整数归一、candidates别名、verify()/ingest_frame()别名、+1测试；Lead复跑 **44 passed**；`autonomous_risk_orchestrator_r750.md`同步更新。
- **回归r752**（task-123；regression-r752；HEAD 59f454b）：工作树全量 **2222 passed/2 skipped/2 xfailed/0 failed**（32.77s；含orchestrator工作树44 vs clean43——补丁提交前快照）；clean HEAD **2220 passed/3 skipped/2 xfailed/0 failed**（30.92s；差1新测试+1 ignored yolo skip）；r6 SHA6/6、r5 6/6、旧r1–r4各4/4（合计28/28）；r6 147行×44列 flags全false；旧快照git diff0；回滚旧稳定点有效，43d7a48 smoke73 passed、collect1935；replay脚本clean HEAD exit0且输出与提交一致48/48槽、37/37帧；三个临时worktree已移除。报告 `regression_audit_r752.md/.json`。测试通过≠模型精度/验收。


## 01:10–01:25 KimiCode审计 real_ehs_upc_2025 21图（task-125；kimicode-upc-audit-r752）
- `kimi_upc2025_risk_audit_r752.json/.md`：21/21 PNG read_image（11张放大）；**yes6 / partial2 / no13**；yes IDs 01,04,09,15,18,19；7类中仅 `reagent_management`命中8（6 yes +2 partial，含yes/partial计数），其余6类0；active heat unclear2(04,06)/no19。
- **out-of-scope 隐患**（不计入用户7类）：杂物/内务8、线缆管理7、物料/化学品桶存放6、插排/插头5、通道阻挡3、敞口液体1、气瓶标签磨损1、油桶存放1、地面脏1（按图片数，可多选）。边界：12纯阻挡无液体→7类no；06均密封饮品→no；21实际有商品标签且密封→与文件名bottle_no_label冲突→no；17台账缺失单图不可确认。
- **启示**：UPC池很多通用EHS隐患（插排/线缆/杂物/油污/地面）不在用户7类口径内→规则/数据需明确是否扩类或仅人审；本轮AI复核非人工金标/非gold/非验收；不改数据/default/blind；仅扩AI风险线索池（非独立test）。


## 01:15–01:30 blind_v2 AI二轮最终内部候选快照r7（task-124；snapshot-r7-r752）+回归r752刷新
- 新目录 `reports/real_ehs_blind_v2_snapshots/v20261220_kimi_ai_secondpass_candidate_r7/`（7文件LF；SHA6/6）；报告 `blind_v2_kimi_ai_secondpass_snapshot_candidate_r7.md/.json`；**r6/r5/r4未改**。
- 147行×62列：r6原44列**值全部保留不变**（含原r5 28列/provisional/首轮AI列）；43 human行原样；追加18列 `kimi_ai_final_*` / resolution / conflict / merged v7。
- 104最终Kimi AI标签：**yes17 / partial9 / no78**（yes类型 reagent12/food2/spill2/heat1）；merged_v7（human43+Kimi104）：**yes26 / partial17 / no104**；origin human_wechat43/kimi_ai_visual_review_r750_r752 104；resolution first_pass_decided61/second_pass34/still_partial9；human_reviewed True43/False104。
- 仍**非gold/非验收/非新授权**：is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible全False；source auth147/147 pending；public false/protocol false；9仍partial+provisional冲突需人工；不能用于盲测指标/验收/称人工gold。
- **回归r752刷新**（regression-r752最终版；HEAD b8dbe3d）：工作树 **2222 passed/2 skipped/2 xfailed/0 failed**（38.17s wall39.19；orchestrator44）；clean detached同HEAD **2221 passed/3 skipped/2 xfailed**（32.76s；差1=ignored yolo11n.pt仅在主树）；12回滚/里程碑commit有效；43d7a48 worktree smoke73/collect1935；replay在最终HEAD临时worktree exit0且输出与提交diff0（48/48槽37/37帧）；r6 6/6、r5 6/6、旧r1–r4各4/4=28/28；r6 147×44/r5 147×28 LF；旧6目录diff0。r7新目录在审计后出现不在其范围；未单独重跑a723895（只新增docs）。tests pass≠精度/验收。


## 01:25–01:40 KimiCode commons未审计30图风险审计（task-127；kimicode-commons30-r754）
- `kimi_commons_unused30_risk_audit_r754.json/.md`：排除normal30 30张后，从341图未审池均匀抽30张（`unused[::10][:30]`；30/30 read_image；5张PNG伪jpg经tmp副本；commons_312另读裁剪）。
- **yes1 / partial0 / no29**；唯一yes `commons_312`（生物安全柜前动手：蓝色短袖polo无白大褂，眼镜+蓝手套可见→PPE缺lab_coat，高置信；注意“眼镜”是否等同护目镜需人审确认）；ppe_missing=1，其余6类0；out-of-scope：cables1(commons_292)、clutter1(commons_312)；active heat unclear2(commons_184,231；无独立明确易燃物，未判flammable_near_heat)。
- 仍AI复核非人工金标/非gold/非验收/非独立test；不改数据/default/blind/gold；仅扩AI风险标签池（多为正常commons图→说明common池正样本稀少）。


## 01:30–01:50 KimiCode UPC21图 容器+热源bbox弱标注（task-126；kimicode-upc-objbox-r754）
- `kimi_upc2025_container_heat_bboxes_r754.json/.md` + 3 overlay png（1–9/10–18/19–21）：21/21 PNG（实际JPEG字节；tmp转真PNG读取，未改源图）read_image；**177容器 + 6热源 = 183对象**；confidence high47/med101/low35；certainty yes105/unclear78；0张零对象、17张零热源；热源位于05(low/unclear烤箱候选)、06(H1 med yes,H2/H3 high yes)、10(H1 med yes)、13(H1 med yes)。
- 含密集图备注（01 9容器箱内、03 16容器杂物密集低置信等）；bbox全在边界内/非退化；overlay已目检。**AI弱标签，非人工GT/非bbox验收**；未改A3/object GT/data/default/blind/gold；只可弱监督/候选/复核；unclear78/low35需人工；不用于独立test/验收。


## 01:40–01:55 容器微调pilot v4（human12 + UPC21 AI弱框 → Kimi5 val；诊断；Lead）
- `scripts/container_pilot_v4_r755.py` + `container_pilot_v4_r755.json/.md`：同v3配置 yolo11n/AdamW lr0.001/batch2/imgsz512/workers0/threads4；train=human_only_12人工36框 + real_ehs_upc_2025 Kimi容器框（certainty=yes & confidence high/med）100框/20图 → **32图136框**；val=Kimi5 17框（同v3，AI复核/V2循环非独立）；RAM start3.66→end3.28GB；elapsed25.6s，7 epochs早停。
- **结果：mAP50 0.2216 / mAP50-95 0.1389 / P 0.4806 / R 0.2941**；对比v3（human12 only：mAP50 .3473/P.1121/R.5882）→ **mAP50更低、P大幅提高、R大幅下降**（F1约.365 vs v3约.188）；混入UPC AI弱框致更保守、偏精确但召回掉，mAP更差，**诊断性负结果/不稳健，不采用/不改默认**；需要更多真实人工EHS对象框+独立验证。


## 01:45–02:00 Kimi二次复核对象GT 10个low/unclear missing框（task-128；kimicode-missingbox-review-r755）
- `kimi_missing_bbox_lowconf_review_r755.json/.md`：10/10候选看原图+4x裁剪+邻框关系；**keep1**（#37 AI-M4 浅盘/碗实体存在但容器口径仍unclear）、**adjust1**（#17 AI-M1→[180,177,207,270], med/yes）、**remove6**（#41 M1；#37 M3；#40 M1/M2；#01 M6；#17 M5；理由：软包装袋/大壶局部重复/confirmed金盒顶部重复/瓶侧重复/架体设备误检）、**uncertain2**（#01 M4、#39 M5）。
- 复核后confidence high6/med2/low2；certainty yes1/unclear9（仅#17 AI-M1为yes；remove的high表示删除建议置信，不是正样本置信）。
- **影响（仅AI二轮建议，不自动改）**：v3的32个AI missing框中6个可能过计→若采纳AI建议missing32→26、总框85→79（GT243/对象GT v2/CSV/v3均未改）；#37碗是否容器、#01 M4/#39 M5仍unclear；仍需人工/独立复核。仍AI二次复核非人工金标/非验收；不改GT/v3/CSV/default/blind/gold。


## 01:50–02:10 Kimi盲审 blind_v2 human43 vs 用户人工标签（task-129/130；kimicode-human43-blind-a/b-r756）
- `kimi_blindv2_human43_review_r756_partA/B.json/.md`：43张human-labeled blind_v2图（A22+B21），只给ID清单+图像+用户7口径；reviewer声明未读snapshot/labels/r6/r7；逐张read_image。Kimi盲审：A yes3/partial2/no17；B yes3/partial3/no15；合计yes6/partial5/no32；risk类型 reagent8/spill3（含partial）。
- 对照r5 human43：**状态一致26/43=60.5%，Cohen's κ=0.21（弱）**；混淆human no→Kimi no21/partial3/yes2；human partial→no5/partial2/yes1；human yes9→Kimi yes3/no6。二值human yes vs Kimi yes：TP3/FP3/FN6/P.50/R.333/F1.40。
- **关键拆解**：human yes9中**5条是`other`（不在7类）**：0011/0012/0029/0030/0144；7类内human yes仅4条：0107(heat)、0118(spill)、0126(reagent)、0138(reagent)；Kimi命中2条（0126/0138），**漏0107/0118**；另有Kimi判yes但human非yes 3条：0027(human no→reagent)、0041(partial→reagent)、0094(no→reagent)；Kimi还把human yes other的0011判为reagent。7类内scope（n38）人yes vs Kimi yes：TP2/FP3/FN2/TN31 P.40/R.50/F1.444。
- **结论**：Kimi是有效AI复核/初筛/补标线索，但**不能替代人工gold/验收**（一致率60.5%、κ.21；漏heat/spill）；先前“Kimi可替用户过目”应收窄为“AI复核+保留人审”。分歧部分来自口径（human yes other不在7类）与human标签可能早于r746细化；需用户裁决历史human标签/是否重标；不覆盖human/不改gold。报告 `kimi_blindv2_human43_blind_vs_human_r756.json/.md`。

- 02:10 待决策清单已更新：Kimi盲审vs human43仅60.5%一致/κ.21→Kimi不能替代人工gold，只能AI复核/初筛；human标签含other/out-of-scope需用户裁决。


## 02:00–02:15 human43×Kimi盲审17条分歧仲裁表（task-132；adjudication-r757）
- `blind_v2_human43_adjudication_r757.csv/.md`（CSV18行×22列=17状态分歧+FOCUS 0011）；只列证据不改标签/gold；r5/r7 human字段0差异。
- 17分歧：**P1 human_yes_kimi_no 6**（0107 heat、0118 spill为7类内被漏；0012/0029/0030/0144为human other）；**P2 human_no_kimi_yes 2**（0027、0094，Kimi多报reagent）；P3：human_partial_kimi_no 5（0003/0019/0025/0032/0088）、human_no_kimi_partial 3（0014/0114/0132）、human_partial_kimi_yes 1（0041，多报reagent）；FOCUS 0011 human yes other↔Kimi yes reagent（状态同、类型/口径不同）。
- 7类内human yes4（0107/0118/0126/0138）：Kimi中2（126/138）漏2（107/118）；Kimi在human no/partial多报yes3（0027/0094/0041）；human yes other5（0011/0012/0029/0030/0144）。
- 仲裁规则：仅用户/授权人工看原图决定最终status/risk_type/other；写回只通过新版本快照保留r5/r7/历史；不覆盖human_*、不自动改gold/授权/默认；Kimi仅AI初筛/补标/二审辅助，不能替代human gold。


## 02:05–02:20 双路异步延长soak+故障注入（task-131；soak-r757爆上下文→Lead补跑）
- `scripts/dualpath_soak_r757.py` + `dualpath_soak_r757.json/.md`：3段真实项目视频各循环3遍≈36s/360帧（tmp循环，不是新独立数据）；现成 `dual_path_async_prototype.py`（CPU COCO-s/yolo11s proxy；快路每帧+异步慢路full+2×2/1s+场景；burst0.2s；timeout注入0.08s）；RAM约3.0GB空闲，无并行训练；elapsed310.7s，8 runs。
- **快路全部 10.01–10.015 FPS、360/360处理、0 drop（8/8 runs）**；正常dual_async三视频：slow提交/完成均61/61、timeout0/failed0/覆盖丢0、源时间覆盖100%、slow detect p50 296.94–305.13ms、无任务在fast结束后残留；fast p50 51.16–52.61ms。
- **burst压力**（spill36s）：fast 10.011FPS/360/0drop；slow提交180→完成122，被覆盖丢58（latest-wins），覆盖67.78%，快路无实质退化；**timeout注入**：fast10.015/360/0drop；slow61提交→0完成/61超时/61回退，覆盖0%，快路保持。
- 与12s基线结论一致（10.04FPS/0drop、61? 原12s normal21/21覆盖率100%）；延长3倍未见退化。**仍原型/影子：非默认/非24h/非真实多路摄像头/非精度验收；缺RSS内存泄漏/真实RTSP/告警送达/独立mAP**。


## 02:25–02:45 告警送达/值班升级状态机原型（task-133；alert-escalation-r758爆→Lead补做）
- `src/alert_escalation.py` + `tests/test_alert_escalation.py` **13 passed** + `reports/fusion/alert_escalation_r758.md`；零网络/零真实微信（RecordingNotifier内存mock）。
- 去重key(camera,track,risk_type)；pending_ack→reminded(30s)→escalated(120s)→acknowledged→resolved（resolve需先ack）；max_reminders/间隔可配；resolved后重现新alert；时钟回退fail-closed；sender失败重试(默认3)+失败审计；哈希链审计verify/tamper检测；永不自动确认/confirmed0/auto_false；非alert/畸形帧安全。
- 仅原型：mock非真实送达/无真实值班表/SLA阈值未验证/未接默认或持久化；下一步接正式通知渠道+值班演练+evidence store。


## 02:25–02:50 证据账本+人审队列持久化原型（task-134；evidence-store-r758爆→Lead补做）
- `src/shadow_evidence_store.py` + `tests/test_shadow_evidence_store.py` **13 passed** + `reports/fusion/shadow_evidence_store_r758.md`。
- 本地JSONL：ledger.jsonl（orchestrator条目校验/幂等/verify/tamper/删行重排检测）、human_review_queue.jsonl（pending_human_review归一pending保留original_status）、human_review_events.jsonl（人工pending/in_review/closed事件append-only）、store_audit.jsonl哈希链、quarantine/、rollback_backups/。
- torn tail→隔离+重写有效prefix+verify；中段损坏fail-closed；rollback_to prefix+完整备份+审计；append_run/append_frame_result/export/mark状态；mark必须reviewer且仅允许三状态；confirmed恒False/不自动确认；审计链verify/tamper。
- 仅本地单写者原型；未接默认/真实存储/多机/加密；非验收。

- **02:50 全量回归（alert/store后）**：`pytest -q` **2248 passed, 2 skipped, 2 xfailed, 0 failed**（34.51s）；新增alert13+store13无回归。


## 02:45–03:00 shadow端到端闭环回放（task-135；e2e-shadow-r759爆→Lead补做）
- `scripts/shadow_e2e_loop_r759.py` + `tests/test_shadow_e2e_loop_r759.py` **4 passed** + `reports/fusion/shadow_e2e_loop_r759.json/.md`。
- 输入：Kimi normal30 commons_006 reagent结构化风险候选（label missing/visible/cabinet等），**同一候选t=0,1,2重复3帧仅用于防抖接线演示**；t=10放缺证据PPE→human。orchestrator帧决策：[risk,risk,risk,human_review]；第2帧alert_triggered=True→ALERT-0001。
- mock告警：tick31 reminder；tick121 reminder+escalation→status escalated；ack125→acknowledged；resolve130→resolved；tick200无事件；notifications_sent3（2 reminder+1 escalation，均mock_only）；confirmed0/auto False；manager audit verify True。
- 持久化：append_run ledger4/queue1；二次append幂等；新store实例verify_ledger True（n4）、audit verify True；queue→in_review→closed（reviewer human-A；confirmed仍False/不自动确认）；rollback_to(1)→kept2+backup、verify True；store audit True。
- 仅**组件接线/证据链闭环**：合成重复帧非真实视频/非准确率；mock非真实送达/无值班；同dev Kimi AI非gold；未接默认/非验收。下一步真实视频候选+真实通知/值班演练+人审UI+独立验收。

- **02:45 全量回归（e2e后）**：`pytest -q` **2252 passed, 2 skipped, 2 xfailed, 0 failed**（31.86s）。


## 02:45–03:05 最终验证与进度记分卡（r760）
- clean worktree@HEAD beb613c全量 **2251 passed/3 skipped/2 xfailed**（34.66s；工作树2252/2skip，差ignored yolo模型1skip）；r5/r6/r7 SHA均6/6；临时worktree已移除；HEAD beb613c。
- `progress_scorecard_r760.md`：硬验收仍不过（独立mAP≥90未达/端到端漏报<10未达/≥1FPS仅原型影子/自动确认0）；六步粗评约48%，硬验收约20–25%；Kimi盲审human43一致60.5%/κ.21→不能替代human gold；待用户决策清单见pending_user_decisions_r754。


## 03:02–03:20 用户r761五项决定 + 模型共识金标启动
- 用户原话：①“可以新增，不算risk吧”；②“扩吧，杂物除外”；③“按新的算”；④“走kimi把…列出事实，再由3个不同的模型判定，两个模型一样…传给第三个模型…若一致可直接金标，三个都不一致再走人工复核”；⑤“我愿意”。goal已resume。
- 执行口径 `user_decisions_r761.md`：新增pure_obstruction观察类不计risk；扩7扩展风险类（power_strip_or_plug/cable_management/chemical_container_storage/oil_container_storage/dirty_floor/gas_cylinder_label_wear/open_liquid_container），杂物clutter除外；normal30 006/035/044/046按新口径risk并保留历史；blind_v2 104走Kimi事实→3不同模型（Qwen3.8-Flash/MiniMax-M4/GLM-5.4）→两票一致交第三个复判→一致金标/否则人审；用户愿意人工确认10 low/unclear框。
- 已整理 `kimi_facts_blindv2_104_r761.json`（104条Kimi视觉事实：首轮+43条二轮证据，去掉Kimi verdict/risk_types/provisional标签），作为3裁判独立输入；3裁判任务已开。
- 并行任务：extended_hazard_policy_r761（扩展口径+≥15 tests）、a4_normal30_policy_labels_r761（四帧改risk+指标）、missing_lowconf_review_sheet_r761（A1–A10人工确认单图）。


## 03:05–03:20 10个low/unclear missing框人工确认图（task-138；missingbox-sheet-r761）
- `missing_lowconf_review_sheet_r761.png`（2000×3680，2列×5行，3.05MB；已发用户微信）+ `.md/.json` + `scripts/make_missing_lowconf_review_sheet_r761.py`。
- A1–A10固定映射：#41 AI-M1= A1；#37 AI-M3=A2、AI-M4=A3；#40 AI-M1=A4、AI-M2=A5；#01 AI-M4=A6、AI-M6=A7；#39 AI-M5=A8；#17 AI-M1=A9、AI-M5=A10；每格原图crop放大+绿原框+编号+contact/box_id+原conf；PNG**不含AI二轮建议**（r755参考只在MD/JSON单独字段，未应用）；read_image目检可读/框对齐；10/10框在crop内；不改GT/v3。
- 等用户回复 A1留/删/调… → Lead另起新版本记录（保留历史、不直接改v3）。


## 03:10–03:30 扩展危害口径r761（task-136；policyext-r761）
- `config/extended_hazards_r761.json` + `src/extended_hazard_policy.py` + `tests/test_extended_hazard_policy.py` **109 passed**（Lead复跑extended+core gate=166 passed）+ `reports/fusion/extended_hazard_policy_r761.md`。
- 7个扩展风险类：power_strip_or_plug、cable_management、chemical_container_storage、oil_container_storage、dirty_floor、gas_cylinder_label_wear、open_liquid_container（明确危害→risk_candidate/counts_as_risk true；明确正常→suppressed；缺证据/灰区/冲突/异常→human_review fail-closed）。
- `pure_obstruction`：恒observation、counts_as_risk=false/observation_only=true（用户r761：新增但不计risk）；`clutter_or_housekeeping`在excluded_categories，恒suppressed/non-risk（杂物除外）。核心7类r746未改、不自动并入核心指标；默认policy hash 73874174…；可调override不mutate；confirmed0。


## 03:10–03:35 normal30四帧按新口径改risk（task-137；normal30labels-r761）
- `scripts/a4_normal30_policy_labels_r761.py` + `a4_normal30_policy_labels_r761.json/.md`；label_basis=user_wechat_2026-12-20_r761；30帧：risk4(006 reagent/035 ppe缺labcoat+goggles/044 reagent/046 reagent-illegible)/normal24/invalid2(054/055)；原normal_confirmed历史全保留；旧raw/报告未改。
- valid28：TP4+FP12(021,031,037,042,051,061,064,066,067,068,069,071)+human_review_pending6(005,011,016,045,047,049)+TN6(041,048,070,075,076,077)。**A4候选精确率4/22=18.18%（含人审待定）或4/16=25.00%（剔人审）；recall4/4=100%（仅同dev）；自动覆盖4/28=14.29%；误报仍12/16已裁候选=75%。** → 新口径下normal30不再全normal，A4 normal FP问题未解；非验收。


## 03:25–03:45 blind_v2 模型共识金标候选快照r761（用户r761决策#4落盘）
- 新目录 `reports/real_ehs_blind_v2_snapshots/v20261220_model_consensus_gold_r761/`（7文件LF；SHA6/6；147行×39列；r5原28列/human43行值不变）；报告 `blind_v2_model_consensus_gold_snapshot_r761.md/.json`；脚本 build_blind_v2_model_consensus_gold_snapshot_r761.py。
- 逐行 gold_label：**True145/147 = human_wechat43 + model_consensus102；False2 = bv2_0091、bv2_0142（全不一致按用户r761转人工复核）**。gold_status（含human43）：yes24/no99/partial22/human_review_required2。
- 共识102：gold_basis=user_authorized_3model_consensus_r761（非人工双标gold；Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4 + 第三模型GLM101/Qwen1复判）；no73/yes15/partial14；yes类型reagent10/food2/spill2/heat1。
- **整体is_gold=false/blind_metric_eligible=false/public_release_allowed=false**：2行未金标+source authorization147pending；不是完整冻结金标集/不对外；gold partial14仍灰；facts无PPE穿戴描述→ppe_missing=0输入盲区；r5/r6/r7未改。
- 2条人审：bv2_0091（Qwen no / DeepSeek yes reagent / GLM partial reagent）；bv2_0142（Qwen partial heat+reagent / DeepSeek partial heat / GLM yes reagent）。

- **03:45 全量回归（r761后）**：`pytest -q` **2361 passed, 2 skipped, 2 xfailed, 0 failed**（33.89s）。

- **03:55 r761 clean验证**：clean worktree@e0f523d全量 **2360 passed/3 skipped/2 xfailed**（33.26s；工作树2361/2skip差ignored yolo模型1skip）；r5/r6/r7/r761 SHA均6/6。

- **04:00 扩展口径套UPC21**：extended_hazard_on_upc21_r763.json/md；原out-of-scope 33次观察→扩展风险22次/12图（插排5/线缆7/化学品桶6/油桶1/地面1/气瓶标签1/敞口液体1）；pure_obstruction观察3次不计risk；杂物8次excluded；未映射0；仅映射非新gate/非验收。

- **04:00 r763 scorecard**：progress_scorecard_r763.md 更新（六步~55%，硬验收~20–25%；r761落地；等A1–A10）。


## 03:39–04:05 用户A1–A10人工确认落库（r764）
- 用户原话：“只有3和6是独立容器，其余不是框的不是容器就是某个较大容器的一部分”。→ keep **A3=#37 AI-M4浅盘**、**A6=#01 AI-M4**；remove8：A1,A2,A4,A5,A7,A8,A9,A10。见 `user_decisions_r764_boxes.md`、`a3_lowconf_human_confirmation_r764.json`。
- **A3容器GT 243→235**：`a3_labeling_filled.csv` 备份 `a3_labeling_filled_r763_backup.csv`(原243)；仅改6行container_count_gt/status：#41 4→3、#37 4→3、#40 4→2、#01 8→7、#39 12→11、#17 10→8；37数值行sum235；45行14列不变。
- **对象GT v4 `a3_object_gt_v4.json/.md`**：17图；确认独立容器**55**=原确认53(human36+Kimi17)+用户确认AI框A3/A6 2（bbox仍Kimi AI估计，非人画框）；未复核AI缺框22；用户否决8；**总77**。旧对象GT85/v3/GT243保留历史；未改Kimi/AI bbox坐标。
- `scripts/a3_object_gt_v4_user_boxes_r764.py`（Lead补：objgt-v4-r764爆上下文未落盘）；GT235指标重算另开gt235-eval-r764。


## 04:05–04:20 GT235场景指标重算（r764；Lead补，gt235-eval爆）
- `scripts/a3_reconciled_eval_gt235_r764.py` + `a3_reconciled_eval_gt235_r764.json/.md`；复用旧GT243保存的逐图预测重建（无推理/训练）；17方法；每方法TP+FN=235核验。
- 关键：**tiled full+3x3 TP188/FP38/FN47 P83.19% R80.00% F1.8156**（核心F1最优；ΔTP0/FP0/FN-8）；**V2 157/13/78 P92.35% R66.81% F1.7753**（一例TP→FP，Δ-1/+1/-7）；ms640+960+1280 156/5/79 P96.89 R66.38；tiled 2x2+3x3 191/85/44 R81.28；COCO-s640 118/1/117 P99.16 R50.21；COCO nano 87/0/148 R37.02；fused extra 193/28/42 P87.33 R82.13 F1.8465（extra非核心）。
- 仍post-hoc dev/无bbox mAP/无独立test/非验收；GT243旧报告保留；硬验收NO-GO不变。
- `wakeup_requests_r765.md`：醒来待填清单（R1更多真实图/独立test+许可；R2 Batch B 22框+热源框；R3 H1/H2人审；R5来源授权；R6共识金标内部评测确认）。


## 04:20–04:30 容器微调pilot v5（r764确认框；诊断，不采用）
- `scripts/container_pilot_v5_r764.py` + `container_pilot_v5_r764.json/.md`；train=human12确认框37（人工36+r764确认A3）；val=Kimi5确认框18（Kimi复核17+r764确认A6）；yolo11n/20epoch/CPU/batch2/imgsz512/threads4；17.8s；RAM3.44→2.87GB。
- **mAP50 .3513 / mAP50-95 .1791 / P .127 / R .6111** vs v3 .3473/.1389/.1121/.5882：仅微升；极小样本、验证含Kimi复核/提案循环、非独立/非人工gold → **诊断only、不采用、不改默认、非验收**；仍无mAP≥90。

- **04:30 progress_scorecard_r765.md**：六步~57%、硬验收~20–25%；GT235/pilot v5/wakeup清单/waiting user R1–R6。


## 04:30–04:45 醒来确认材料（r765；Lead补：remaining22/blindreview2子agent均未落盘）
- Batch B：`missing_remaining22_review_sheet_B1_B11_r765.png`、`..._B12_B22_r765.png`（各1800×4070；B1–B22=剩余22 AI缺框；7图：#37 2,#22 4,#36 4,#32 1,#01 4,#39 4,#17 3）；`missing_remaining22_review_sheet_r765.md/.json`；脚本 `scripts/make_missing_remaining22_review_sheet_r765.py`；PNG无AI置信/建议；read_image目检通过。
- H1/H2人审：`blind_v2_human_review_2_r765.png`（1500×1790；H1=bv2_0091 Qwen no/DeepSeek yes试剂/GLM partial试剂；H2=bv2_0142 Qwen partial热+试剂/DeepSeek partial热/GLM yes试剂）+ `.md/.json` + `scripts/make_blind_v2_human_review_2_r765.py`；Kimi事实+三模型分歧+请你裁yes/partial/no+类型；read_image目检通过。
- 醒来清单 `wakeup_requests_r765.md`：R1更多真实图/独立test+许可（最重要）；R2 Batch B+热源；R3 H1/H2；R5来源授权；R6共识金标内部评测确认；R4 partial14可选。待发用户微信（3图）。

- **04:50 热源/active可选确认表**：`heat_review_sheet_T1_T10_r765.png`（1800×2868；8图/10个Kimi弱框T1–T10；无旧GT/置信/active；绿框=Kimi候选）；+md/json+脚本；read_image目检；将发用户微信（可选，优先级低于Batch B/H1H2）。


## 05:10–05:35 用户r766/r767裁定落库：对象GT v5(70全确认)/A3 GT228/热源9/金标147
- **Batch B裁定**：keep B1,B3,B4,B5,B7,B8,B9,B10,B11,B12,B13,B15,B18,B19,B22（15）；remove B2,B6,B14,B16,B17,B20,B21（7）。`a3_lowconf_human_confirmation_r767.json`。
- **A3容器GT 235→228**：CSV backup `a3_labeling_filled_r765_backup.csv`；改5行：#37 3→2、#22 9→8、#01 7→6、#39 11→9、#17 8→6（**#22以v4=9为准→8**；先前口头4→3更正）；37数值行sum228。
- **对象GT v5 `a3_object_gt_v5.json/.md`**：17图 **70=原确认53（人画36+Kimi复核17）+用户确认AI框17（A3,A6+B15）**；未复核AI=0；累计否决15（A8+B7）；总GT70（v4 77-7）；bbox不变、provenance混合；旧v4/GT235保留。
- **GT228场景指标** `a3_reconciled_eval_gt228_r766.json/.md`：核心最优 tiled full+3x3 TP187/FP39/FN41 P82.74/R82.02/F1.8238（ΔTP-1/FP+1/FN-6）；V2 157/13/71 P92.35/R68.86/F1.7889；ms 640+960+1280 P96.89/R?；fused extra 192/29/36 P86.88/R84.21/F1.8552（extra非核心）；仍post-hoc dev/无独立test/非验收。
- **热源GT v2** `a3_heat_gt_v2_human_r766.json/.md`：用户“这十个全部是热源；T9+T10同一仪器拆开合并”→**8图9热源**（#43 T8+merged T9+T10 union [324,190,415,338]；#43 3→2；CSV heat总10→9）；T1–T8确认；bbox仍Kimi估计；**active用户未答→沿用旧CSV（仅#08/#43 true），flag未确认，待用户确认**。
- **H1/H2用户裁决**：H1=bv2_0091 **partial / reagent_management**（临时锥形瓶/烧杯配置完无标签；类型Lead据语境推断）；H2=bv2_0142 **no / []**（桶内未知仅警告）。新快照 `v20261220_gold_r766`：**147/147 gold_label**（human_wechat45=原43+H1/H2；模型共识102）；gold_status yes24/partial23/no100；人审0；用户r766“4.可以”→**internal_eval_eligible=True/internal_blind_metric_eligible=True**；但is_gold=false/external_acceptance=false/public=false/source auth147pending；旧r761未改(SHA保持)；报告 `blind_v2_gold_after_human_r766.json/.md`。
- **数据收集**：两路数据scout（Wikimedia/Openverse）超时无落盘；Lead将自行写Wikimedia API采集脚本。


## 05:35–05:55 数据扩展pool（用户r766“你搜集数据能力不是比我厉害吗”）
- 两路子agent数据scout（Wikimedia/Openverse）超时无落盘；Wikimedia API 429/搜索too busy；Openverse卡住→改用**本地已有但未用的开放许可Commons候选池**（reports/commons_lab_*/metadata.json，含title/page/license/artist/query）。
- `scripts/build_expansion_pool_r766.py` + `data/real_ehs_expansion_r766/manifest.csv|json` + `reports/fusion/real_ehs_expansion_r766.json/.md`：**605张唯一开放许可未用真实EHS候选**（lab_general339/incident118/risk_topic148）；许可 PD205、CC BY-SA4.0 143、CC BY2.0 67、CC BY4.0 53、CC BY-SA3.0 49、CC0 37…；全部open；与已用池hash重叠0；池内重复53剔除；许可不合规3剔除。主题：chemical splash/spill/acid/mercury/fire/containers open、Bunsen/reagent bottle/chemical storage/hazardous waste/PPE/fume hood/gas cylinder/autoclave/glassware等。
- 边界：**尚未风险标注/人工复核**，非gold/非独立test；需AI筛+模型共识/人工确认，按来源/主题留出独立holdout且不进训练；开放许可≠可任意再发布（核对署名/SA）；非验收；旧数据未动。
- 行动：下一步从605中选高相关候选做Kimi首筛+独立test holdout；用户无需找图，仅授权内部研究/公开前核对条款。

- **06:05 容器pilot v6**：对象GT v5全70确认框；train human12 45框、val Kimi5 25框；mAP50 **.306**/mAP50-95 .1863/P.077/R.577；vs v5 .3513/.1791/.127/.611（mAP50↓、mAP50-95↑）→仍小样本非独立非验收，不采用。

- **06:20 Kimi扩展池首筛**：199/199（incident118+risk高危81；剩余406未筛）；**core7 yes17/partial6/no176**（yes类型 ppe7/food2/heat1/reagent7；partial ppe3/reagent3）；safety_relevant119；active yes22/unclear9；扩展观察24图（open_liquid13、chemical_storage10、dirty_floor4、cable1、gas_label1）；**core7阳性23图**待3模型共识。仅Kimi单次AI首筛，非gold；incident多为清理/表演场景/试剂含产品图，需共识/人审。


## 06:00–06:30 扩展池23阳性·三模型共识（r768）
- 3裁判 Qwen3.8-Flash（yes4/partial8/no11）、DeepSeek-V4.1-Flash（yes5/partial11/no7；commandcode超时→deepseek-account替换）、GLM-5.4（yes6/partial11/no6）。预合并：全同13、DS+GLM6、Qwen+DS3、Qwen+GLM1、全不同0；23条全部第三模型复判（Qwen6/DS1/GLM16），Qwen6/6、DS1/1、GLM14/16同意；**2不一致→人审：risk_066（pair partial试剂 vs GLM yes试剂：标签破损但主名可读）、risk_104（pair yes PPE vs GLM partial：006式白大褂+持试管）**。
- **21/23金标候选：yes4/partial11/no6**；**in-scope仅7**（yes4：risk_022 heat、risk_049/068 reagent、risk_074 PPE；partial3：risk_044/052/057 reagent）；**out-of-scope14**（清理队/舞台/历史照片/产品静物；partial8+no6）。`expansion_consensus_gold_r768.json/.md` + `data/real_ehs_expansion_r766/consensus_labels_r768.csv`。
- 边界：AI共识非人工gold；Kimi首筛阳性非随机；out-of-scope不计范围内阳性；2人审；独立test种子in-scope仅7→远不够，剩余406张继续筛；不验收。


## 06:35–07:05 扩展池batch2 Kimi首筛（393图）+37张topup
- 7组393图全覆盖：lab_chem_glass59（yes1/partial6）、lab_gas_storage53（0/1）、lab_fume_chemist58（**12/11**）、lab_research_chrom54（1/5）、lab_autoclave_equip54（0/2）、lab_incubator_biosafety_fire48（2/2）+part2 13（0/0）、risk_ppe40（1/3）+part2 14（0/3）。
- **batch2合计：core7 yes17 / partial33 / no343 → 阳性50图**；类型 reagent25、ppe23、heat3；扩展观察 open_liquid20、chem_storage13、cable12、gas_label3、dirty_floor1；active yes13；safety_relevant90。
- 5组Kimi Code正常；risk_ppe/incubator中途Kimi 429，剩余27图（PPE14+inc13）由Lead读contact sheet补筛（协议注明低置信；PPE partial3=risk_154/163/164；inc13全no；305/306火焰训练out-of-scope）。`expansion_screen_protocol_r769.md`、`expansion_audit_*_r769*`、`expansion_audit_summary_r769.json/.md`。
- 累计：605池已筛 **592/605**；阳性共73图（batch1 23 + batch2 50）；剩13未筛（fume hood lab9+biosafety4）。下一步：batch2 50阳性送3模型共识→扩展金标/人审；in-scope增量待算。仅AI首筛非gold/非验收。

- **07:05–07:20 batch2 50阳性·3裁判**：Qwen yes7/partial25/no18（agent报错但JSON50完整）；DeepSeek yes18/partial23/no9；GLM-5.4 yes13/partial31/no6（原50爆→保留前10+part2 20+part3 20合并；part2尾多余}由Lead修复）。预合并：全同30、DS+GLM12、Qwen+DS4、Qwen+GLM2、全不同2（commons_095,commons_112→人审）；剩48第三复判已开（Qwen12/DS2/GLM17+17）。


## 07:10–07:30 batch2 50阳性·第三复判（限流收口）
- 第三票：DeepSeek-V4.1-Flash(deepseek-account) 2/2同意（commons_101 partial reagent；commons_167 partial PPE）→**gold候选2**；全不同2→**人审**（commons_095、commons_112）；**pending第三复判46**（Qwen第三12、GLM第三34）因全局HTTP429（Kimi Code/同济Kimi/SenseNova/智谱GLM-5.4/CommandCode Qwen/同济Qwen3.8-Flash-Next/同济GLM-5.3均429；原Qwen50裁判报错但JSON完整；GLM50拆10+20+20合并成功）。`expansion_b2_consensus_partial_r769.json/.md`。
- pending不是gold也不是人审；保留两票结论（pair status yes15/partial23/no8），限流恢复后补第三票即可定稿。batch2 in-scope新增gold2（commons_101试剂、commons_167 PPE）；累计in-scope gold：batch1 7 + batch2 2 =9（另batch2 pending可能有更多）。
- 累计605池已筛592/605；阳性73；已共识gold：batch1 21（in-scope7、out-of-scope14）+batch2 2（in-scope2）+2人审；batch2 pending46待补。

- **07:15 扩展共识总账r769 + scorecard r770**：阳性73→gold23（in-scope9/out-of-scope14）、人审4、pending46（rate limit）；CSV `independent_candidates_r769.csv`；六步~60%/硬验收~20–25%；NO-GO。


## 07:40–08:00 扩展池batch2第三票完成&总账r771
- 第三票：DeepSeek(deepseek-account)2/2同意；Qwen3.8-Flash重试12条（11同意，**risk_164分歧**：Qwen yes ppe vs pair partial ppe→人审）；GLM-5.4 zhipu持续429→**MiniMax M3.1 Flash(CommandCode)替补34/34全同意**（模型替换审计在报告）。
- **batch2最终：gold47/50；人审3**（commons_095、commons_112全不同；risk_164第三票分歧）；gold状态 yes15/partial24/no8；in-scope40/out-of-scope7。
- **两批总账r771**：阳性73→**gold68（in-scope47：yes19/partial25/no3；out-of-scope21）；人审5；pending0**。in-scope yes类型：PPE15、试剂3、热源1。`expansion_consensus_status_r771.json/.md`、`data/real_ehs_expansion_r766/independent_candidates_r771.csv`。
- 独立test候选种子：**47 in-scope gold +5人审**（此前9）；仍来自高危主题首筛阳性（非随机）、偏PPE/试剂；尚未冻结holdout；非验收；无独立mAP/漏报证据。旧r769/r770保留。


## 08:00–08:20 扩展池605/605筛完 + 独立holdout冻结r772
- 剩余13张（fume hood lab9+biosafety4）Lead读contact sheet：yes0/partial1（risk_210 biosafety cabinet操作疑似缺实验服/护目镜，低置信）/no12；扩展阳性0。
- **605/605全部首筛完成：yes34/partial40/no531 → 阳性74**（batch1 23+batch2 50+risk_210 1）；`expansion_audit_remaining13_r772.json/.md`、`expansion_audit_all605_summary_r772.json`。
- **独立test候选holdout冻结**：`data/real_ehs_independent_holdout_r772/` **53张**（47 in-scope共识金标yes19/partial25/no3 +5人审 +1 pending risk_210）；manifest.json/csv+hash+README；**禁止训练/微调/调参**；非验收就绪。
- 总账r772：gold68（in-scope47/out-of-scope21）；人审5（risk_066,risk_104,commons_095,commons_112,risk_164）；pending1（risk_210）；`expansion_consensus_status_r772.json/.md`、`data/real_ehs_expansion_r766/independent_candidates_r772.csv`。
- 仍：47 in-scope gold来自高危主题首筛阳性（非随机、偏PPE/试剂）；6条未决（5人审+1pending）；无模型在holdout盲测；非人工双标；来源授权pending；无独立mAP/漏报证据；NO-GO。

- **08:30 扩展6条人工裁决图**：`expansion_human_review_6_r773.png`（1800×2038；Q1=risk_066、Q2=risk_104、Q3=commons_095、Q4=commons_112、Q5=risk_164、Q6=risk_210）+md/json+脚本；已发用户微信，等Q1–Q6回复后补齐扩展共识/holdout（53→53全标签）。read_image目检通过。


## 08:35–08:50 holdout独立性审计 → r773干净47张（移除6张dev重叠）
- 审计r772 holdout53发现6张已在开发期使用：**commons_005/011/045/047** 在A4 normal30（r747/r761）；**commons_112/312** 在commons30审计（r754）→不是独立候选。
- 新建 `data/real_ehs_independent_holdout_r773/` **47张=42 in-scope gold（yes16/partial23/no3）+4人审+1 pending（risk_210）**；6张dev重叠移出仅作dev；旧r772标SUPERSEDED保留。
- 独立性检查：holdout47 vs 已用训练池hash重叠**0**；vs A4 normal30/commons30 id重叠**0**；`expansion_consensus_status_r773.json/.md`、`independent_candidates_r773.csv`。
- 仍非验收就绪：42AI共识非人工双标、4人审+1pending、非随机偏PPE/试剂、无盲测、来源授权pending。Q1–Q6人工裁决图已发用户（含commons_112 dev重叠项，仍可裁但只用于dev共识）。

- **09:00 holdout缺口分析r773/记分卡r774**：42金标覆盖PPE17/试剂20/热源3；食品/泄漏/包装/胀气全0→7类只覆盖3类，不能整体验收；需定向采集4类+更多热源/真实教学场景。


## 12:20–13:00 用户r773：Q1–Q6全no + PPE默认豁免 + GUI高危开关
- Q1 risk_066 no；Q2 risk_104/Q3 commons_095/Q4 commons_112 PPE豁免→no；Q5 risk_164/Q6 risk_210 →no（没问题）；扩展74阳性全部gold：**状态 no44/partial26/yes4；in-scope53（yes4/partial20/no29）；out-of-scope21**；PPE豁免24行（in-scope20）→in-scope类型仅热源3、试剂22（食品/泄漏/包装/胀气仍0）。
- **PPE新policy**：默认豁免；GUI主表单加 **“此时为高危实验”**开关（默认关），只有勾选才要求PPE全套；`config/ppe_exemption_policy_r773.json`+`src/ppe_exemption_policy.py`+`tests/test_ppe_exemption_policy.py`25 passed+`tests/test_gui_high_risk_ppe_r773.py`3 passed（server集成）；`app/server.py`在报告/事件入库前应用豁免（`ppe_exempted_findings`/summary重算），`ui/index.html`提交`high_risk_experiment`；更新a11y基线与2个旧PPE期望测试。
- **holdout r774=47**：42AI共识+5用户裁决（Q1/Q2/Q3/Q5/Q6全no；commons_112 dev重叠不在holdout）；标签完整：yes4/partial18/no25；类型热源3/试剂20；仍禁止训练/非验收/未盲测。旧r772/r773标SUPERSEDED保留。
- 热源active沿用旧值；H1=bv2_0091仍partial试剂非热源（T1–T10才是热源）。外部采集继续；子智能体统一CommandCode高速DeepSeek。


## 13:00–13:50 外部采集r775（CommandCode高速DS）与首筛
- heat路50张（A活性热源31+B教学场景19；开放许可；去重0）：Lead首筛 **yes1（extheat_015 甲苯蒸馏）+partial7（004/007/013/016/017/029/034）+no42**；out_of_scope2（历史照）；PPE按r773豁免。8条仅首筛候选，待共识，不写gold/holdout。
- missing4类（食品/泄漏阻挡/包装破损/容器胀气）：3轮102张（generic/分类/实验室词）全部非实验室/out-of-scope→有效0；不纳入605池、不计阴性；4类仍0覆盖；raw本地保留不提交。
- 新池 `data/real_ehs_expansion_r775/`；报告 `real_ehs_expansion_r775_summary.*`、`..._heat_screen.*`、`..._missing_attempts.*`；holdout仍r774（47，yes4/partial18/no25）。仍非验收。

- **13:58 heat8 DS第二票**：yes0/partial3（004,013,015）/no5；与Lead严格同意2/8（004,013 partial heat→两票partial待第三票；其余6条分歧）；**gold=0**；不写holdout；`real_ehs_expansion_r775_heat_adjudication.json/.md`。

- **14:10 A4 normal30按r773重算**：035 PPE-only→normal；参考risk3（006/044/046）/normal25；A4候选22不变；**TP3/FP13/人审6/TN6/FN0；P 13.64%（剔人审18.75%）；R100%**。PPE豁免不解决A4 FP（候选主要reagent误报），反而略降（r761 P18.18%）。`a4_normal30_policy_labels_r773.json/.md`；旧r761保留。

- **14:20 A4 FP诊断**：13/13 FP的reagent槽 ordinary_glassware=true（Kimi判no_risk）；3/3 TP为false+label missing/illegible+clearly_visible。提议`a4_reagent_slot_guard_v0`；normal30 post-hoc replay **TP3/FP0/人审7/TN18/FN0**（自动P100%,R100%）。**dev post-hoc、非独立、未改生产**；`a4_fp_guard_analysis_r773.*`。

- **14:30 heat8三票**：Lead yes1/partial7；DS-CC yes0/partial3；DS-acct yes0/partial3（两DS 8/8一致；第三票披露grep误见摘录→折价）。**004/013三会话partial heat但全DS系+盲态瑕疵→不写gold**；015+5条→人审/非DS第三家族；**gold=0**；`..._threevote_adjudication.*`。

- **14:45 heat8 Kimi Code第四票**：Kimi yes5/partial3/no0（013/016/029 yes但无core7类型）；风险类型：004 reagent_management、015 partial reagent_management、034 flammable_near_heat；与DS两票/Lead不一致→**8/8全部人审，gold=0**；`..._fourvote_adjudication.*`；Kimi K3.1 Pro（非中转）已启用。

- **15:05 r776 Kimi Code采集**：10候选（spill8=1NIH真实汞泄漏+7 CDC学校科学教室演练帧；packaging2=EPA破碎汞温度计；food/bulging0）。Lead首筛 **yes0/partial6（spill4:001,003,004,005；packaging2:009,010）/no4**；6条仅首筛候选待共识；gold0；holdout不变；`real_ehs_expansion_r776_*`。

- **15:25 r776 Kimi Code第二票**：yes1（extkimi_009 packaging）/partial5/no0；与Lead 0/6严格一致→6条全部人审、gold0；生成并微信发送`r776_human_review_6.png`（R1–R6）；等用户回复。

- **15:40 待人工队列r776**：14条（heat8+r776 R1–R6）；scorecard r776；gold仍74/holdout r774；food/bulging仍0；等用户裁R1–R6。

- **15:45 r777 用户R1–R6落库**：R1 partial仅spill、R5 yes仅packaging、R6 partial仅packaging、R2–R4 no→r776 gold6（yes1/partial2/no3）；**holdout r777=53**（42AI+11用户；yes5/partial20/no28；类型热源3、试剂20、spill1、packaging2）；扩展gold80（in-scope59/out-of-scope21）；覆盖4类正例，food/bulging仍0。

- **16:40 r777 holdout来源/许可审计**：53（42AI+11用户）；新6张=3 EPA+3 CDC；页面无明示PD/reuse声明→仅PD推定/内部研究，公开前需确认；`r777_holdout_provenance_license_audit.*`。用户“继续加油”→按覆盖缺口降级继续（food/bulging abstain）。

- **16:50 A4 guard原型r778**：`src/a4_reagent_guard.py`+11 tests passed（含normal30重放TP3/FP0/人审7/TN18）；**未接生产**、dev后验；`a4_reagent_guard_prototype_r778.md`。

- **17:10 coverage-gap降级接线**：`config/risk_coverage_policy_r778.json`+`src/risk_coverage_policy.py`；server /api/analyze在PPE后标 food_or_drink/container_bulging/unknown→coverage_gap/auto_decision_allowed=false/needs_human_review=true（不删finding；summary同步）；5 tests passed；全量**2405 passed/2skip/2xf**。

- **17:15 scorecard r778**：holdout r777=53（yes5/partial20/no28；热源3/试剂20/spill1/packaging2）；gold80；food/bulging abstain；A4 guard原型；许可审计；全量2405 passed；NO-GO。

- **17:40 holdout r777支持度/验收边界r779**：53=25阳性（yes5/partial20）+28no；试剂20/热源3/spill1/packaging2；food/bulging abstain；无独立bbox→mAP≥90仍测不了；NO-GO。`holdout_r777_support_and_acceptance_r779.*`。

- **18:00 holdout r777评分器r779**：`scripts/evaluate_holdout_r777.py`（per-type P/R、conservative/auto-only miss、gap auto违规、support<5警告、mAP不在此算）+8 tests passed；`holdout_r777_scoring_protocol_r779.md`+`predictions_template.csv`；尚无模型预测。

- **18:15 A4 guard第二dev集r750**：14 reagent槽与Kimi r750视觉判定**14/14一致**（risk2→risk、human7→human、no_risk5→drop）；新增test；仍非独立/未接生产。

- **18:30 r777玩具基线**：all_reagent hits20/25 miss20% P0.3774 FP28；all_abstain/all_no_risk miss100%；评分器闭环验证（非模型/非验收）。

- **18:15 heat8 E1–E8人工裁决图**：`heat8_human_review_r780.png`（E1 004,E2 007,E3 013,E4 015,E5 016,E6 017,E7 029,E8 034）+md/json/script；已微信发用户；回一行或保持pending。


## 18:15–18:50 用户r781：heat8全no + 实验器皿无标签人道口径
- heat8 E1–E8全no（E8 Kimi曾判heat，用户按“没什么问题”记no；可纠正）；pending清零。
- 新policy：实验中锥形瓶/烧杯/试管等无标签正常→不算reagent；`config/labware_label_policy_r781.json`+`src/labware_label_policy.py`+33 tests；holdout r777 reagent20审计：risk_052/068→no；8 review_needed（gold不变）；10 storage保留；reagent 20→18；blind_v2 reagent待审。
- **holdout r781=61**（42 AI+19用户；yes4/partial19/no38；热源3/试剂18/spill1/packaging2）；gold总88（in-scope67）；human pending0；food/bulging abstain；NO-GO。

- **19:05 独立bbox pilot r782**：holdout r781 15图；3路Kimi Code出**94框（71 container+23 heat_source，14 uncertain）**；Lead叠图核对基本贴合；`independent_bbox_pilot_r782/`（partA/B/C、merged、overlays、overlay_sheet1-3）；**AI预标注非GT/非验收**，待用户/人工确认；仍无独立mAP。

- **19:08 partB两遍交叉检查**：原B vs B2各20框，IoU≥0.5匹配19/20，平均IoU0.926；034九罐9/9；`partB_crosscheck_r782.*`、`partB_boxes_b2.json`。仍AI草稿。

- **19:20 r783 Kimi数据集侦察**：8张开放真实实验室候选（EPA真实事故照5+LabShield3）；Lead首筛 **8/8 partial**：spill4、packaging2、**food2（餐具杯盘在化学品下方/水槽边，非实际吃喝）**；首次food灰区候选；bulging0；gold0；`real_ehs_expansion_r783_*`。

- **19:40 r783 EPA扩采15**：首筛partial6/no9（spill5:002,004,006,007,011；packaging2:001,002）；仅004/007/011直接汞珠；其余响应/采样no；003仅带标汞瓶→no。合并r783：**23候选=partial14（spill9、packaging4、food2）+no9**；无yes/bulging；gold0；`real_ehs_expansion_r783_epa_extra*`、`..._combined_summary`。

- **19:50 r783优先10条裁决图**：`r783_human_review_10.png`（F1餐盘上方化学品/F2水槽边杯盘/S1液渍/S2-S4汞珠/S5架上汞珠/P1缺口烧杯/P2碎瓶/P3破玻璃器皿）+md/json/script；已备好，等用户解锁后连同bbox3张叠图一起发。

- **20:00 r784 LabShield扩采24**：首筛24/24 partial（packaging18/spill6；低置信标注支持）；约3套摆拍场景微调（A通风橱10/B水槽10/C4），近重复多不能当独立场景；food/bulging0；gold0；`real_ehs_expansion_r784_*`。

- **20:20 r783两票对照**：Kimi第二票原始yes6/partial4/no0，有效core7阳性6/10；与Lead严格一致仅1/10（S3 epaextra_007 partial spill）；其余9条分歧→人审；gold0。`real_ehs_expansion_r783_two_vote_adjudication.*`、`..._kimi_secondopinion.*`。

- **20:40 容器pilot v6探索性评估（r782 bbox pilot）**：15张独立holdout r781图、71个Kimi预标注container框（**非人工GT**）→ **AP50=0.1873**；recall最高49/71=69.0%；conf≥0.25预测3279个仅49TP（P1.49%、FP3230）；远低于mAP≥90（dev val mAP50 .306）。**非验收**；`container_pilot_v6_on_independent_bbox_pilot_r782.*`。


## 20:55–21:10 用户r783：bbox确认 + r783 priority10裁定
- 用户“bbox可以”→Kimi预标注94框转为**用户确认的独立bbox GT pilot r785**（15图；71容器+23热源；uncertain14未计入；AI预标注非人画；pilot only）。
- 用户r783：F1/F2 no；S1–S5 partial仅spill；P1–P3 partial仅packaging→r783 gold10（partial8/no2；spill5、packaging3）；**food_or_drink仍0**；r783剩4条partial pending+9 Lead-no。
- **holdout r785=71**（42 AI+29用户；yes4/partial27/no40；热源3、试剂18、spill6、packaging5）；扩展gold98（in-scope77）；human pending28（r7834+r784 LabShield24）。
- **容器pilot v6在用户确认bbox GT r785上 AP50=0.1873**（recall最高69%，conf.25 P1.49%）→远低于90；非验收；NO-GO。


## 21:20 用户战略质询 + 旧训练集清理
- 用户问“真的比之前好吗/有意义吗/太小/旧训练集没用的清理/小模型不行可改用大模型”。
- 结论：评估质量变诚实（新来源独立pilot揭示真实AP50 .1873；旧高数字是小dev虚高），但模型能力未变好；必须转为VLM主路+扩真标注，别继续小模型刷mAP。
- 旧训练集清理：删722.9MB（chemeq25 raw/旧clean/nodup/augmentation/targeted）；只留chemeq25_v3_clean 139.4MB作旧辅助预训练；旧权重暂留（旧测试引用）。
- 已开4路Kimi Code扩标holdout r785剩余56张→独立bbox test 15→71。

- **21:40 lab-yolo 178GB清理（用户授权）**：逻辑删除161.35GB；**D盘实际空闲53.5→172.6GB（+119.1GB，硬链接共享块；逻辑≠实际）**；留raw9.67G+v12/v13 clean各2.69G+external/weights/expert小集约16.8G；src/tests零引用；仅作辅助预训练，非GT。`lab_yolo_cleanup_r786.*`。本轮仓库+大池实际释放~119.8GB（逻辑~162.1GB）。

- **22:05 VLM主路盲评r787首基线**：Kimi K3.1 Pro直接风险判断，r785 71张盲评→**保守漏报21/31=67.7%**，auto-only13/23=56.5%；命中10；spill5/6、heat2/3好；reagent3/18、packaging0/5差。漏因：abstain8（保守算漏）、旧r746口径导致packaging0/5、多标签漏、reagent no过多。`vlm_mainpath_baseline_r787/`。下一步VLM v2新口径（r783碎玻璃器皿=partial packaging等）。

- **21:35 GUI×自进化审计修补 r790**：修promote绕过统计闸门（无gate→不许晋升）、新增/api/rollback+GUI回滚、/api/versions加details（闸门/审批人/可晋升/可回滚）、反馈补reviewer、恢复高危提示文案；72+16 tests passed；报告gui_selfevolution_audit_r790.md。剩余DIY缺口：GUI无“跑开发集闸门”按钮、经验包/知识库/阈值/撤销未暴露。

- **22:05 VLM v2 DeepSeek盲评 r792**：新口径（r783等）+多标签+partial可auto，71张盲评→**保守漏报12/31=38.7%**（Kimi v1 67.7%）；命中19/31；**阴性自动误报18/40=45%**（reagent FP11/heat FP6/spill FP7）；packaging 4/5、spill5/6、heat2/3 recall；gap违规0。仍远<10%漏报、误报高。`vlm_mainpath_v2_r788/ds_score_r785.*`。
- **22:10 扩训**：下载LabShield剩余**140张**head_rgbd（Apache-2.0，D盘）→Wave4 7批；Wave3 5批（30 heat+60高线索Commons）在标；Wave4 b01-03已开。StageA epoch3/10。

- **23:0x StageB/StageC + VLM bbox结果**：
  * StageB(335图/3100框, 20ep,196s): pilot15容器AP50 **.2199**、热源 **.1373**、mAP .1786；训练域(clean335)mAP50 .773（容器.79/热源.756）→严重过拟合/域偏。
  * StageC(去LabShield真实域175图,35ep,194s): 容器 .2178、热源 .1776、mAP .1977 →去LabShield未救回容器。
  * StageA对比: pilot容器.2025/热源0；扩71图AI框 StageB容器.2559/热源.0729。
  * **VLM bbox（DeepSeek直接标框pilot15）**：91框(69c+22h) vs GT94(71c+23h)；**容器AP50 .5461、热源 .3636、mAP .4548**——当前最好；TP40/71、12/23；匹配IoU均值.784/.871。失误主因口径：GT热源含火焰/三脚架整套，VLM只框机身（extheat_034 9v9 TP0、risk_022 1v1 TP0）；commons_092试管GT逐支细框VLM偏移/多画。已开DeepSeek v2按GT口径重标（热源整套含火焰/支架，容器紧贴、试管逐支），等融合。

- **23:05 VLM bbox三路融合 pilot15 首次过80%（探索性）**：DeepSeek三遍（v3容器专项+v2+v1）；容器=v3主+v2*.6+v1*.6（IoU≥.5去重）；热源=v2主+v1*.7。**容器AP50 69.23%（TP53/71，R74.7%）、热源AP50 95.65%（TP22/23）、2类mAP50 82.44%**。`vlm_bbox_pilot15_r798/ensemble_*`。**边界：pilot仅15图（你确认的Kimi预标注框）；融合权重在同pilot上选→偏乐观，不是独立验收；大模型VLM路线非YOLO mAP；硬验收仍NO-GO。** 另：YOLO StageB/C best容器.2199/热源.1776（远低）。GUI修3问题（v0.13回滚拦截、首开版本页加载、test_server_api恢复+3新测试93pass/2skip）。

- **00:06 56张独立确认（AI GT）**：VLM v3 容器 AP50 **.3366**（TP180/439，R41%，preds567）vs pilot15 v3 .648 / 融合 .8244 → **pilot15 82.44% 没站住，今晚未稳定达标**。主因：56张含大量密集历史货架/药柜（commons_293 GT81、245 GT39、095 GT24），v3把太小/失焦/遮挡架瓶留uncertain不框→召回崩；去commons_293 .3957、去LabShield .280。56 GT为Kimi AI框未用户确认。详见 vlm_bbox_expand56_r800/independent_confirmation_r806.md；评测 scripts/eval_vlm_bbox_expand56_r800.py。
