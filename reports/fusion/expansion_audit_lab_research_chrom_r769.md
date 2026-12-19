# Expansion first screen — lab_research_chrom r769

- **Role:** `expansion_first_screen_lab_research_chrom`
- **Task:** `task-170`
- **Reviewer:** `kimi-k3.1-pro`
- **Status:** AI first screen only; **not gold, not human review, not acceptance**.
- **Selection:** `group=lab_general`; `query ∈ {research laboratory, chromatography laboratory}`.
- **Coverage:** 54/54 manifest items reviewed; no missing, extra, or duplicate IDs.

## Summary

| Query | Reviewed | Core7 yes | Core7 partial | Core7 no | Extended-positive | Safety-relevant |
|---|---:|---:|---:|---:|---:|---:|
| research laboratory | 28 | 0 | 1 | 27 | 0 | 1 |
| chromatography laboratory | 26 | 1 | 4 | 21 | 9 | 12 |
| **Total** | **54** | **1** | **5** | **48** | **9** | **13** |

`active_heat=yes`: **0**.

## Core7 positives

### Yes

| ID | Core7 risk | Visible evidence |
|---|---|---|
| `commons_356` | `ppe_missing` | Person actively using a chromatography column wears a lab coat and goggles but handles the setup with bare hands. Open glassware is present below the column. |

### Partial / human-review gray areas

| ID | Candidate risk | Reason |
|---|---|---|
| `commons_141` | `reagent_management` | Several small laboratory bottles are too distant to verify labels. |
| `commons_345` | `reagent_management` | Clear blue-capped FPLC bottles have labels absent from view or too small to verify. |
| `commons_353` | `reagent_management` | Bottles on a shelf and in a wall cabinet are too distant or obscured for label assessment. |
| `commons_355` | `reagent_management` | Bottle labels around the instrument row cannot be verified; seated computer work was not scored as PPE missing. |
| `commons_357` | `reagent_management` | A front bottle has no label visible from this angle and writing on other bottles is illegible. |

## Extended-risk positives

| ID | Extended risk(s) |
|---|---|
| `commons_340` | `open_liquid_container` |
| `commons_343` | `open_liquid_container` |
| `commons_346` | `cable_management` |
| `commons_347` | `cable_management` |
| `commons_355` | `cable_management` |
| `commons_356` | `open_liquid_container` |
| `commons_360` | `open_liquid_container` |
| `commons_361` | `open_liquid_container` |
| `commons_363` | `open_liquid_container` |

## Limitations

- Many `research laboratory` results are building exteriors, aerial photographs, signs, logos, or historical campus photographs rather than hands-on laboratory scenes. Several chromatography results are diagrams, product-style glassware photographs, or result-only close-ups; these were marked `other_out_of_scope` and hazards were not extrapolated.
- Partial reagent findings indicate uncertain or unreadable labels, not confirmed labeling violations. Open chromatography reservoirs and test tubes were recorded as visible extended-risk cues without claiming that the procedure itself was improper.
- Seven original `.jpg` files had format/extension mismatches and were reviewed through the protocol's preconverted PNGs: `commons_123`, `commons_138`, `commons_139`, `commons_337`, `commons_344`, `commons_357`, and `commons_358`.
- Low resolution, cropping, occlusion, and collage layouts limit fine-grained assessment. No active heating, spill-and-obstruction, food/drink, packaging damage, or container bulging was asserted from ambiguous views.
