# Expansion first screen — risk_topic B (r768)

- Reviewer: `kimi-k3.1-pro`; role: `expansion_first_screen_risk_b`.
- **AI first-pass vision screen only; not gold labels, human adjudication, acceptance, or performance evidence.**
- Selection: manifest `group == "risk_topic"`, six assigned queries, manifest order, skip first 48 and take the remainder. The manifest contains **81** matching items, so this slice contains **33**, not the approximate 47 in the task title.
- Rules: core 7 per r746; extended 7 per r761. Pure obstruction is observation-only/non-risk; clutter/housekeeping is excluded. Active heat alone does not establish `flammable_near_heat`.

## Summary

| Measure | Count |
|---|---:|
| Reviewed | 33 |
| Core7 `yes` | 3 |
| Core7 `partial` | 0 |
| Core7 `no` | 30 |
| Extended-risk positive | 0 |
| Safety-relevant | 25 |
| Active heat `yes` / `no` / `unclear` | 1 / 32 / 0 |
| Non-risk observation `pure_obstruction` / `clutter` / `other` / none | 0 / 0 / 28 / 5 |

### Core7 positives

| sample_id | Type | First-screen basis |
|---|---|---|
| `risk_074` | `ppe_missing` | Active pouring into a laboratory waste funnel with an ungloved hand; ordinary eyeglasses rather than clear safety goggles. |
| `risk_101` | `ppe_missing` | Hands-on glassware procedure in a lab coat with bare hands and no safety goggles. |
| `risk_104` | `ppe_missing` | Students in lab coats and eye protection handle test tubes/glassware with bare hands. |

No image received an extended-risk label. `risk_094` has `active_heat=yes` because a large smoke plume indicates ongoing outdoor burning, but it does not meet the core requirement for active heat plus a distinct identifiable flammable on the same bench within the specified spatial relation.

## Review notes

- `risk_099` shows an open sharps container with needles inside, but no overfill, rupture, or loose sharps outside the receptacle; an open-sharps condition is not one of the seven r761 extended categories.
- `risk_092` shows closed drums around process equipment, but the wide view does not establish contents, labeling status, leakage, or improper storage; no extended label was assigned.
- `risk_104.jpg` contains WebP bytes despite its `.jpg` suffix. After the direct reader rejected the extension/format mismatch, a temporary extension-matched copy was visually reviewed and deleted; the source image was not modified.
- Per-image evidence, confidence, notes, license, query, and all labels are in `expansion_audit_risk_b_r768.json`.
