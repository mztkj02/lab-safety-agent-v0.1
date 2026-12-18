# Teammate v0.13 fusion status

- Teammate branch: `origin/1211noon`, latest `30c1e9e` (2026-12-18 11:13:15 +0800).
- Safe merge landed: new `risk_forecast.py`, `calibration.py`, `evolution_v2.py`, forecast model, scripts and evidence. Core `risk_rules.py` / `agents.py` / `strategy_current.json` kept our verified branch after direct replacement caused 123 test failures (documented in reports; raw full failure log was not archived).
- Optional fusion at a08097a: `RISK_FORECAST_ENABLED=1` appends `report.risk_forecast` and `config.risk_forecast` after the normal report; skips simulated LLM; exceptions go to `config.risk_forecast_error`; default remains disabled. Existing findings/fields are unchanged. **This optional path has not been acceptance-tested; do not present risk forecast as validated.** No 813-test run exercised RISK_FORECAST_ENABLED. No Markdown forecast section is rendered yet; only JSON.
- `rule_confirmed` in forecast is a broad display label that can include final confirmed findings, not a strict rule-provenance audit. It must not be treated as a safety gate.
- A/B common dev result (n=19/30, single run, already-iterated dev sets) is directional engineering evidence only; see `AB_MEASUREMENTS.md` for denominators, failure counts, confounds and caveats.
- Current regression: 813 passed, 2 xfailed (default path; no optional-forecast test).
- Kimi Code reviews saved as `kimi_risk_rules.md`, `kimi_agents.md`, `kimi_pipeline.md`, `kimi_code_cross_review.md`; recommended feature-by-feature porting with switches and shadow A/B, not whole-file replacement.
- Open-fix decision B (2026-12-18, f860eb2/cb2bee8): default-off open fix adds only `RR-REAGENT-OPEN-001 uncertain`. With `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION=1` and every narrow-exemption condition met on an `open=True` unconfirmed item, `RR-REAGENT-LABEL-001 confirmed` is an expected, previously-swallowed legal label confirmation, not widening. No extra confirmed outside the exemption; 842 passed.
