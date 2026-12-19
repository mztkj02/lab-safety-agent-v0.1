# Kimi K3.1 Pro visual review — missing containers (#41, #37, #36, #22)

**Reviewer:** `kimi-k3.1-pro` · **User authorization:** yes · **Status:** AI visual review, **not human gold**.

I actually opened `reports/fusion/a3_missing_bbox_sheet_01.png` and each original JPEG with `read_image`. Coordinates below are approximate original-image `xyxy` pixels unless a candidate box is quoted. No GT, CSV, default, blind file, or source image was changed.

## Per-image result

| # | Confirmed / reported missing | Green candidates accepted | Rejected as independent missing | Unclear | Likely duplicates | Suggested total | Confidence |
|---|---|---|---|---|---|---:|---:|
| 41 | 3 / 1 | — | — | 1 | — | **4 provisional** | **0.38 low** |
| 37 | 0 / 4 | **1** | — | — | — | **4 conditional** | **0.52 medium-low** |
| 36 | 1 / 6 | — | — | — | — | **5** | **0.96 high** |
| 22 | 5 / 4 | — | **1–9** | — | **1–9** | **9** | **0.90 high** |

The suggested totals sum to **22**, versus the old/reported **24**. The entire two-object difference is #36. The #41 total remains user-report-dependent, and #37 depends on container taxonomy; neither is a firm visual confirmation.

## Green-candidate decisions

| Image / candidate | Container-like? | Independent missing? | Visual decision and evidence |
|---|---|---|---|
| #41 green 1 | **Unclear** | **Unclear** | Crumpled transparent flexible-looking material on the lower-left table beside a small orange round object. No dependable bottle neck, cup rim, or wine-glass stem. It may be a plastic bag/wrapper. It is separate from confirmed objects, but should not be accepted as a wine glass. |
| #37 green 1 | **Yes, probable tiny bottle** | **Yes, moderate confidence** | Very small upright bottle-like object at the front-left edge of the large clear jug. Its tiny size and occlusion prevent high confidence. |
| #22 green 1 | Yes | **No** | Upper part of confirmed V2#1, the clear orange-label white-cap bottle. |
| #22 green 2 | Yes | **No** | Lower-right part of confirmed V2#2, the central blue-gray bottle. |
| #22 green 3 | Yes | **No** | Lower body/label of confirmed V2#1. |
| #22 green 4 | Yes | **No** | Lower-left body/label of confirmed V2#2. |
| #22 green 5 | Yes | **No** | Tiny bottom fragment of confirmed V2#1. |
| #22 green 6 | Yes | **No** | Lower body of confirmed V2#4, the center-right white black-cap bottle. |
| #22 green 7 | Yes | **No** | Bottom fragment of confirmed V2#2. |
| #22 green 8 | Yes | **No** | Narrow left strip of confirmed V2#1. |
| #22 green 9 | Yes | **No** | Central body/label crop of confirmed V2#1, not another occluded bottle. |

For #22, “rejected” means **rejected as a new independent missing object**, not that the underlying confirmed bottle is a non-container.

## Estimated missing-object locations

### #41 — `ehs_041_nefu_20250429_p05_017.jpeg`

| Object | Position | Estimated `xyxy` | Certainty |
|---|---|---|---|
| Transparent crumpled object, possibly a crushed cup/bottle but possibly flexible packaging | Lower-left white table, below the yellow chair and beside the orange round object | `[5.2,187.7,69.3,235.9]` (green 1) | **Unresolved** |

Only the three confirmed containers are visually definite. Total **4** is retained provisionally because the user reported one missing; green 1 needs a human/higher-resolution check.

### #37 — `ehs_037_upc_mechatronic_2025_p02_008.jpeg`

| Object | Position | Estimated `xyxy` | Certainty |
|---|---|---|---|
| Large clear water/storage jug, red cap and red-white lower band | Center-left, behind the green-rimmed dish | `[119,54,215,133]` | High that it is a container |
| Small yellow-liquid bottle with green/yellow label | Center, immediately right of the large jug | `[219,81,254,132]` | High |
| Tiny clear bottle-like object | Front-left edge of the large jug | `[123.2,83.1,140.9,110.9]` (green 1) | Medium |
| Shallow transparent green-rimmed bowl/dish | Foreground center-left, in front of the large jug | `[89,110,238,169]` | **Taxonomy unclear** |

The reported total **4** is plausible **only if the shallow dish counts as a container**. Otherwise the fourth object remains unresolved. The clear bottle-like object at back-right was previously rejected and is not counted; this review does not overturn that human rejection.

### #36 — `ehs_036_shu_2023_06_p04_006.jpeg`

This is a single shelf scene, **not a multi-panel image**. I see **five distinct large plastic jugs total**: the four below plus the already confirmed narrow far-right jug.

| Missing object | Position | Estimated `xyxy` |
|---|---|---|
| Leftmost large white rectangular jerrycan | Top shelf, far left | `[28,0,202,300]` |
| Second large white rectangular jerrycan | Top shelf, left-center | `[188,72,311,297]` |
| Broad white jug with rounded shoulder | Top shelf, center | `[301,60,480,292]` |
| Translucent handled jerrycan | Top shelf, right-center | `[473,83,598,287]` |

**Suggested total 5 = confirmed 1 + missing 4.** The old total **7** appears two too high. Vertical molded ribs, handles, and overlapping edges are not extra containers.

### #22 — `ehs_022_nefu_20250708_p04_015.jpeg`

The four missing objects are the partly occluded rear containers, not any green candidate:

| Missing object | Position | Estimated `xyxy` |
|---|---|---|
| Rear white bottle/jar with dark-blue cap | Back-left, behind confirmed left blue-cap bottle | `[119,55,181,139]` |
| Tall rear white jar/bottle with pale ribbed cap | Back-center, behind orange-label and central blue-gray bottles | `[249,70,316,157]` |
| Large translucent rear jug with molded handle | Back-right, behind confirmed black/red-cap white bottles | `[318,68,408,183]` |
| Partly occluded clear red-cap bottle | Rear far-right, just behind/right of the large handled jug | `[386,94,430,174]` |

**Suggested total 9 = confirmed 5 + missing 4.** The rear boxes are approximate because only caps, shoulders, and partial bodies are visible.

## Recommended use

- Accept **#37 green 1** only as a moderate-confidence AI suggestion.
- Keep **#41 green 1 unresolved**, not confirmed and not silently deleted.
- Treat all **#22 green 1–9** as duplicate/local detections of confirmed bottles.
- Revisit **#36 legacy GT=7**: visual evidence strongly supports **5**, so the old GT is inconsistent with visible object boundaries.
- A human reviewer remains necessary before changing gold labels.
