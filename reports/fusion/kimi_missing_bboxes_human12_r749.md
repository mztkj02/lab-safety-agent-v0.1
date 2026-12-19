# Kimi missing-container bbox estimates — human12 (#41/#37/#36/#22)

**Reviewer:** `kimi-k3.1-pro` · **Output:** 13 original-image pixel boxes · **Status:** AI-estimated weak labels, **not human GT**.

I opened all four original JPEGs with `read_image` and prioritized their visible object boundaries. The prior Kimi review and candidate sheet were used only as references. Coordinates below are `xyxy` in original-image pixels.

> **Caveat:** These are not human-drawn/confirmed boxes and are **not bbox GT acceptance**. They are annotation candidates only. A human or independent reviewer must verify them before training, evaluation, GT reconciliation, or other stronger use.

## Summary

| Image | Original size | Confirmed | Missing reported | AI boxes | Main uncertainty |
|---|---:|---:|---:|---:|---|
| #41 | 195×347 | 3 | 1 | 1 | Sole candidate may be a bag/wrapper, not a container |
| #37 | 394×257 | 0 | 4 | 4 | Tiny bottle is occluded; shallow dish taxonomy is unresolved |
| #36 | 693×520 | 1 | 4 | 4 | Strong visual support; historical total 7 appears 2 too high |
| #22 | 554×347 | 5 | 4 | 4 | Rear objects are partly occluded; lower box edges are estimated |
| **Total** | — | **9** | **13** | **13** | 8 high / 4 med / 1 low; 3 unclear container status |

## #41 — `ehs_041_nefu_20250429_p05_017.jpeg`

| ID | Description / position | `bbox_xyxy` | Confidence | Container certainty |
|---|---|---:|---|---|
| M1 | Crumpled transparent object on lower-left white table, below yellow chair and left of orange round object; possible crushed cup but also flexible packaging | `[5,187,70,237]` | **low** | **unclear** |

**Caveat:** The reported missing one is not independently confirmed by the pixels. No reliable rim, neck, or stem is visible. M1 retains the most plausible separate candidate without calling it a confirmed container.

## #37 — `ehs_037_upc_mechatronic_2025_p02_008.jpeg`

| ID | Description / position | `bbox_xyxy` | Confidence | Container certainty |
|---|---|---:|---|---|
| M1 | Large red-cap transparent storage/water jug, center-left behind green-rimmed dish | `[117,53,217,137]` | **high** | yes |
| M2 | Small yellow-liquid bottle with green/yellow label, immediately right of jug | `[218,79,254,140]` | **high** | yes |
| M3 | Tiny upright bottle-like object at large jug's front-left edge | `[122,82,142,112]` | **med** | **unclear** |
| M4 | Wide shallow transparent green-rim bowl/dish in foreground | `[90,109,239,170]` | **med** | **unclear** |

**Caveat:** Four locations reconcile the report only if M3 is accepted as a separate container and the shallow M4 dish is in taxonomy. Otherwise the reported four is too high for the visually supported target set. The previously rejected back-right object is not revived.

## #36 — `ehs_036_shu_2023_06_p04_006.jpeg`

| ID | Description / position | `bbox_xyxy` | Confidence | Container certainty |
|---|---|---:|---|---|
| M1 | Leftmost large white rectangular jerrycan; neck/cap touches top edge | `[32,0,202,301]` | **high** | yes |
| M2 | Second white rectangular jerrycan, left-center | `[190,71,311,297]` | **high** | yes |
| M3 | Broad central white jug with rounded shoulder | `[304,62,480,293]` | **high** | yes |
| M4 | Right-center translucent jerrycan with molded handle, left of confirmed far-right jug | `[472,83,598,289]` | **high** | yes |

**Visual count:** Five distinct large jugs total = 4 missing + 1 confirmed. The historical user total of 7 appears two too high; molded ribs, handles, and overlapping edges must not be split into extra objects. Current `missing_reported=4` is supported.

## #22 — `ehs_022_nefu_20250708_p04_015.jpeg`

| ID | Description / position | `bbox_xyxy` | Confidence | Container certainty |
|---|---|---:|---|---|
| M1 | Rear white bottle/jar with dark-blue cap, behind confirmed left blue-cap bottle | `[118,54,181,140]` | **med** | yes |
| M2 | Rear tall white jar/bottle with pale ribbed cap, back-center | `[248,69,316,158]` | **high** | yes |
| M3 | Large rear translucent jug with molded handle, back-right | `[318,68,410,184]` | **high** | yes |
| M4 | Rear far-right clear bottle with small red cap, behind confirmed red-cap white bottle | `[386,93,432,176]` | **med** | yes |

**Visual count:** Five confirmed front bottles + four rear containers = nine. Occlusion makes the rear lower boundaries approximate. Prior green candidates 1–9 are local/duplicate detections of confirmed front bottles, not independent missing objects.

## Overlay and validation

Overlay: `kimi_missing_bbox_overlay_human12_r749.png` (1640×1300 RGB, 2×2; confirmed boxes pale yellow, missing boxes bright colors, IDs/confidence/description labels).

Validation completed: all 13 boxes are within their original image bounds, non-degenerate, and unique within each image; source dimensions match the JSON; overlay reopened successfully and was visually inspected with `read_image`.
