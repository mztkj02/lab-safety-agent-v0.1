# Expansion first screen — risk_topic A (r768)

- Reviewer: `kimi-k3.1-pro`
- Role: `expansion_first_screen_risk_a`
- Task: `task-158`
- Scope: first 48 manifest-order entries with `group == "risk_topic"` and the six assigned queries.
- Actual query mix: 24 `bunsen burner laboratory`, 22 `reagent bottle laboratory`, 2 `hazardous waste laboratory`. The manifest-order cutoff occurs before the other three assigned queries.
- Status: **AI first-pass visual screen only; not gold labels, human confirmation, acceptance, or training-ready data.**

## Counts

| Metric | Result |
|---|---:|
| Images reviewed | 48 / 48 |
| Core7 `yes` | 8 |
| Core7 `partial` | 3 |
| Core7 `no` | 37 |
| Safety relevant | 48 |
| Active heat: yes / no / unclear | 11 / 32 / 5 |

### Core7 type counts

- `reagent_management`: 10 images total — 7 `yes`, 3 `partial`.
- `flammable_near_heat`: 1 (`risk_022`, active burner with loose paper on the same bench).
- Other core7 types: 0.

Core7 `yes`: `risk_022`, `risk_049`, `risk_050`, `risk_052`, `risk_053`, `risk_062`, `risk_066`, `risk_068`.

Core7 `partial`: `risk_044` (teaching/ordinary-bottle exclusion unclear), `risk_057` (cabinet/distant labels unclear), `risk_067` (historical, small/degraded labels unclear).

### Extended type counts

- `open_liquid_container`: 11
- `chemical_container_storage`: 6
- `gas_cylinder_label_wear`: 1 (`risk_019`)
- `power_strip_or_plug`, `cable_management`, `oil_container_storage`, `dirty_floor`: 0

### Non-risk observations

- `other`: 30 (primarily historical diagrams/photos, isolated equipment, or product-style views)
- `none`: 18
- `pure_obstruction`: 0
- `clutter`: 0

## Validation and limitations

- All 48 selected files were visually inspected; no selected file is missing or duplicated.
- Required per-image fields and manifest metadata were checked programmatically.
- `risk_027`, `risk_055`, `risk_056`, and `risk_066` contain non-JPEG data despite `.jpg` names; they were inspected through browser rendering or the supplied matching-extension copy without changing source data.
- `partial` denotes uncertainty requiring later review. Extended labels remain separate from the core7 gate; pure obstruction and clutter were not promoted to risk.
