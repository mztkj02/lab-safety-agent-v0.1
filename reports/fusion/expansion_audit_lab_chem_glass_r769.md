# Expansion AI first screen — lab_chem_glass (r769)

**AI first screen only; not gold, not human review, not acceptance.** Selection: `group=lab_general`, queries `chemistry laboratory` (30) and `laboratory glassware` (29), 59/59 images reviewed.

## Summary

| Metric | Count |
|---|---:|
| Reviewed | 59 |
| Core7 yes | 1 |
| Core7 partial | 6 |
| Core7 no | 52 |
| Extended-positive images | 12 |
| Safety-relevant images | 13 |
| `active_heat=yes` | 0 |

## Core7 positive / partial

| ID | Status | Type | Visible basis / gray area |
|---|---|---|---|
| commons_072 | yes | ppe_missing | Bare hand directly holds an NMR sample tube; no glove is visible. |
| commons_005 | partial | reagent_management | Crowded reagent bottles; several labels are small, turned away, or obscured. |
| commons_010 | partial | reagent_management | Historical laboratory photograph with many distant bottles and unreadable labels. |
| commons_011 | partial | reagent_management | Bottles on rear worktops have labels too small or distant to read. |
| commons_085 | partial | reagent_management | Vintage cabinet display with yellowed or obscured bottle labels behind glass. |
| commons_087 | partial | reagent_management | Vintage cabinet bottles have aged, faint, or partly hidden labels. |
| commons_088 | partial | reagent_management | Some vintage bottle labels are faded, small, or turned away. |

## Extended-positive images

- `chemical_container_storage`: commons_005, commons_006, commons_010, commons_011, commons_084, commons_085, commons_087, commons_088.
- `cable_management`: commons_011.
- `open_liquid_container`: commons_021, commons_061, commons_066, commons_068.
- Extended-positive total: **12 images** (commons_011 has two extended types).

## Limitations

- Labels are conservative image-level screening labels from visible evidence; distance, reflections, cropping, and low resolution limit label/PPE/heat assessment.
- Exterior views, architectural plaques, public atria, historical illustrations/photographs, product-style still lifes, and vintage cabinet displays are marked out of scope where applicable; visible hazards are still recorded without extrapolation.
- `commons_069` has `active_heat=unclear`: distillation equipment is visible, but no powered-on state or heat indicator is discernible.
- Six format-mismatched `.jpg` files were reviewed through the protocol's pre-converted PNGs: commons_060, commons_062, commons_063, commons_065, commons_073, commons_074.
- Per-image file, query, license, evidence, confidence, and notes are in the companion JSON.
