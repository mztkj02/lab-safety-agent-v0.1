# Kimi Code k3.1-pro code audit (2026-12-18)

Three files audited concurrently via Kimi Code direct API (`k3.1-pro`): `kimi_audit_pipeline.md`, `kimi_audit_rules.md`, `kimi_audit_server.md`.

## Applied

- Pipeline: forecast result is now JSON-validated (`json.dumps(... allow_nan=False)`) before assignment; unserializable results fall back to `config.risk_forecast_error` and the main report still saves. Regression added; full tests 850 passed before shelf audit work.

## Investigated, not blindly applied

- Rules #3 shelf fast-confirm: reproduced that `placement=shelf`, visible region, GHS false, conf .95, `label_check_complete=false` can confirm. Shadow disabling the branch on 189 reports: 140 clean dev changed 0; real EHS clear final2 lost 1 TP `ehs_023_nefu_20250708_p04_016`. So the shortcut is currently load-bearing for a real dev TP; do NOT delete without a review decision balancing evidence completeness vs recall. Logged in `shelf_fastpath_shadow.json`.
- Rules #1 orphan adoption mixed-source groups: probe returns `reagent_management uncertain` (0.49) under current code, not Kimi's claimed confirmed. Not reproduced as a conflict-confirmation bug; left as observation only, no code change. Rules #2 missing/illegible merge order not yet verified.
- Server #1 backslash traversal claim: on Windows `Path('..\\\\..\\\\evil.jpg').name` returns `evil.jpg` (verified), so that specific claim does not reproduce. Server #2/#3 not yet verified.

No blind_v1 rerun. No thresholds tuned.
