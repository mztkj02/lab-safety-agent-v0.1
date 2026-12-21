# commons_245 annotation notes

- Final containers: **275**.
- Source: original `data/real_ehs_independent_holdout_r785/images/commons_245.jpg` only.
- Review: nine 3x overlapping primary tiles plus eight 5x dense-shelf/detail crops.
- No GT, overlay, merged-box file, or v3 prediction was accessed before writing the final annotations.
- Duplicate rule: IoU >= 0.5 across tiles; sources are retained on the kept box.
- Seconds below are approximate active visual-review times. Counts are source-tile associations, so overlapping tiles can both reference one final box.

| Tile | Offset xywh | Raw | Kept | Seconds | Difficulty |
|---|---:|---:|---:|---:|---|
| `tiles/tile_r1c1_x0-195_y0-159_3x.png` | [0, 0, 195, 159] | 47 | 47 | 85 | Small sepia jars; two raised bottles and the corner shelf needed separate checks. |
| `tiles/tile_r1c2_x139-361_y0-159_3x.png` | [139, 0, 222, 159] | 71 | 71 | 90 | Dense tiny necks and strong perspective on three rear shelves. |
| `tiles/tile_r1c3_x305-500_y0-159_3x.png` | [305, 0, 195, 159] | 49 | 49 | 85 | Bright labels and closely touching bottles; row-by-row separation required. |
| `tiles/tile_r2c1_x0-195_y103-291_3x.png` | [0, 103, 195, 188] | 28 | 28 | 80 | Dark small bottles, glass reflections, and exclusion of the funnel beside the bowl. |
| `tiles/tile_r2c2_x139-361_y103-291_3x.png` | [139, 103, 222, 188] | 60 | 60 | 90 | Repeated dark bottles and transparent lower-shelf glassware. |
| `tiles/tile_r2c3_x305-500_y103-291_3x.png` | [305, 103, 195, 188] | 18 | 18 | 75 | Adjacent large bottles with touching edges; books and bench hardware excluded. |
| `tiles/tile_r3c1_x0-195_y235-394_3x.png` | [0, 235, 195, 159] | 2 | 2 | 45 | Lower cabinets and floor checked; towels and wood panels are not containers. |
| `tiles/tile_r3c2_x139-361_y235-394_3x.png` | [139, 235, 222, 159] | 0 | 0 | 35 | Lower cabinets and floor checked; towels and wood panels are not containers. |
| `tiles/tile_r3c3_x305-500_y235-394_3x.png` | [305, 235, 195, 159] | 0 | 0 | 35 | Lower cabinets and floor checked; towels and wood panels are not containers. |
| `details/left_top_x25-155_y45-115_5x.png` | [25, 45, 130, 70] | 30 | 30 | 120 | Small sepia jars; two raised bottles and the corner shelf needed separate checks. |
| `details/left_bottom_x25-155_y105-175_5x.png` | [25, 105, 130, 70] | 29 | 29 | 115 | Dark small bottles, glass reflections, and exclusion of the funnel beside the bowl. |
| `details/back_top_x140-315_y55-135_5x.png` | [140, 55, 175, 80] | 76 | 76 | 150 | Dense tiny necks and strong perspective on three rear shelves. |
| `details/back_bottom_x140-315_y125-220_5x.png` | [140, 125, 175, 95] | 54 | 54 | 145 | Repeated dark bottles and transparent lower-shelf glassware. |
| `details/right_top_x305-465_y0-105_5x.png` | [305, 0, 160, 105] | 48 | 48 | 150 | Bright labels and closely touching bottles; row-by-row separation required. |
| `details/right_bottom_x305-465_y95-200_5x.png` | [305, 95, 160, 105] | 28 | 28 | 125 | Adjacent large bottles with touching edges; books and bench hardware excluded. |
| `details/counter_x145-330_y175-240_5x.png` | [145, 175, 185, 65] | 5 | 5 | 85 | Transparent glassware and a shallow round vessel; low confidence used where incomplete. |
| `details/canisters_x50-145_y245-330_5x.png` | [50, 245, 95, 85] | 2 | 2 | 35 | Two clear lidded cans; no ambiguous object added. |

## Global difficulties

- The left and rear walls contain very small, low-contrast bottles; boxes follow visible bottle extents rather than label extents.
- Several transparent vessels on the lowest rear shelf and counter have incomplete edges, so confidence is reduced.
- Funnels, lamps, books, trays, furniture, towels, and wall panels were deliberately not annotated.
