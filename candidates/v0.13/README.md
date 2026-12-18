# Candidate v0.13 core (backup, not active)

Source: `origin/1211noon` commit `30c1e9e` (teammate release v0.13).
Also preserved as local branch `backup/teammate-v0.13-core` and tag `candidate-v0.13`.

This snapshot contains the teammate's `risk_rules.py`, `agents.py`, `pipeline.py` and `strategy_current.json` exactly as in that branch. It is **not** wired into the current `1211noon-opt` default and must not be used as default until a common A/B benchmark passes.

Direct whole-core replacement was tested on 1211noon-opt and caused 123 test failures, so current default keeps the verified stable core and exposes only optional `RISK_FORECAST_ENABLED=1` post-processing.
