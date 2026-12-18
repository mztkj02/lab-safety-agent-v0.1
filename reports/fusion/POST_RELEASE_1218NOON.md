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
- blind_v2 human-review inputs: hard-disagreement contact sheet (`2ab038e`), blank review template (`62a32b9`), and prioritized provisional-no miss-review queue (`b28fb32`). These are **not** gold or new blind results.
- Full regression at last run: **1356 passed / 2 skipped / 2 xfailed** (includes forecast serialization fallback regression, shelf audit, storage sidecar boundary, model settings, Key guard, pool cache, GUI a11y, post-arbitration audit, model roles and second-opinion engine tests).

## Rollback

1. Disable opt-in flags: unset `RISK_FORECAST_ENABLED`, `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION`.
2. To return to tagged week-1 artifact: `git checkout v0.1.0-week1-20261218` and use the tagged release zip / manifest; 1218noon is a separate branch with extra fixes.
3. Do not use blind_v1 to tune; it remains frozen FAIL (42.11% miss). blind_v2 provisional labels must not be used as gold until human review + authorization.
