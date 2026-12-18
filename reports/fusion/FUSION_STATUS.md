# Teammate v0.13 fusion status

- Teammate branch: `origin/1211noon`, latest `30c1e9e` (2026-12-18 11:13:15 +0800).
- Safe merge landed: new `risk_forecast.py`, `calibration.py`, `evolution_v2.py`, forecast model, scripts and evidence. Core `risk_rules.py` / `agents.py` / `strategy_current.json` kept our verified branch after direct replacement caused 123 test failures.
- Optional fusion: setting `RISK_FORECAST_ENABLED=1` appends `config.risk_forecast` after the normal report is built; default remains disabled, existing fields are unchanged, failures are caught in `config.risk_forecast_error`.
- Current regression: 813 passed, 2 xfailed.
- Kimi Code reviews saved as `kimi_risk_rules.md`, `kimi_agents.md`, `kimi_pipeline.md`; recommended feature-by-feature porting with switches and shadow A/B, not whole-file replacement.
