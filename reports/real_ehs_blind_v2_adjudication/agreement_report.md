# blind_v2 双标一致率报告（未仲裁）

- samples: 147
- three-class exact: 42/147 = 28.6%
- binary positive (partial counted positive): 79/147 = 53.7%
- both positive: 79, risk_type exact among both positive: 57/79 = 72.2%
- disagreements: 105

## Status pair counts

| first \ second | yes | partial | no |
|---|---:|---:|---:|
| yes | 39 | 36 | 50 |
| partial | 1 | 3 | 17 |
| no | 0 | 1 | 0 |

## Boundary

- This is agreement only, not arbitration and not a freeze.
- Second-pass annotator saw aggregate first-pass statistics before locking (see pre_annotation_audit.json); this limits independence.
- Every source image is official-page public but has no open license: authorization_status = pending_permission, freeze_eligible = false.
- No risk model has been run on this candidate set. Do not call it a blind test result yet.
