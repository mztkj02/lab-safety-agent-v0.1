# commons_095 annotation notes

- Final containers: **106** (before IoU deduplication: 106).
- Source: original `data/real_ehs_independent_holdout_r785/images/commons_095.jpg` only.
- Review: nine 3x overlapping primary tiles plus eight 5x detail crops.
- No GT, overlay, merged-box file, or v3 prediction was accessed before writing the final annotations.
- Duplicate rule: IoU >= 0.5 across tiles; sources are retained on the kept box.
- Seconds below are approximate active visual-review times. Counts are source-tile associations, so overlapping tiles can both reference one final box.

| Tile | Offset xywh | Raw | Kept | Seconds | Difficulty |
|---|---:|---:|---:|---:|---|
| `tiles/tile_r1c1_x0-195_y0-153_3x.png` | [0, 0, 195, 153] | 0 | 0 | 45 | Mostly architecture; only clearly visible upper rack glassware retained. |
| `tiles/tile_r1c2_x139-361_y0-153_3x.png` | [139, 0, 222, 153] | 16 | 16 | 70 | Many tiny cabinet jars; framed picture, lamp, and occluding people excluded. |
| `tiles/tile_r1c3_x305-500_y0-153_3x.png` | [305, 0, 195, 153] | 6 | 6 | 80 | Two large transparent carboys and overlapping stoppered glass bottles. |
| `tiles/tile_r2c1_x0-195_y97-277_3x.png` | [0, 97, 195, 180] | 21 | 21 | 100 | Reflective glass, two large bottles, small adjacent jars, and the test-tube rack. |
| `tiles/tile_r2c2_x139-361_y97-277_3x.png` | [139, 97, 222, 180] | 43 | 43 | 90 | Many tiny cabinet jars; framed picture, lamp, and occluding people excluded. |
| `tiles/tile_r2c3_x305-500_y97-277_3x.png` | [305, 97, 195, 180] | 20 | 20 | 105 | Dense glass tubing; only vessel bodies included, not stands or connecting rods. |
| `tiles/tile_r3c1_x0-195_y221-374_3x.png` | [0, 221, 195, 153] | 0 | 0 | 30 | Lower cabinets, clothing, and floor checked; no container added. |
| `tiles/tile_r3c2_x139-361_y221-374_3x.png` | [139, 221, 222, 153] | 0 | 0 | 30 | Lower cabinets, clothing, and floor checked; no container added. |
| `tiles/tile_r3c3_x305-500_y221-374_3x.png` | [305, 221, 195, 153] | 0 | 0 | 35 | Lower cabinets, clothing, and floor checked; no container added. |
| `details/left_bench_x0-145_y125-245_5x.png` | [0, 125, 145, 120] | 7 | 7 | 125 | Reflective glass, two large bottles, small adjacent jars, and the test-tube rack. |
| `details/left_rack_x20-115_y125-185_5x.png` | [20, 125, 95, 60] | 7 | 7 | 85 | Narrow graduated vessels and bases; rack wood and support rods excluded. |
| `details/back_cabinet_x200-310_y90-205_5x.png` | [200, 90, 110, 115] | 41 | 41 | 145 | Many tiny cabinet jars; framed picture, lamp, and occluding people excluded. |
| `details/right_carboys_x330-445_y75-180_5x.png` | [330, 75, 115, 105] | 10 | 10 | 105 | Two large transparent carboys and overlapping stoppered glass bottles. |
| `details/right_bench_x305-455_y145-240_5x.png` | [305, 145, 150, 95] | 15 | 15 | 135 | Dense glass tubing; only vessel bodies included, not stands or connecting rods. |
| `details/hands_left_x105-160_y150-225_5x.png` | [105, 150, 55, 75] | 7 | 7 | 55 | Hands occlude the tubes and held object; only visible vessel extents annotated. |
| `details/hands_right_x295-350_y175-230_5x.png` | [295, 175, 55, 55] | 1 | 1 | 45 | Small held tube/vessel partly hidden by the hand; reduced confidence. |
| `details/top_back_x250-350_y85-130_5x.png` | [250, 85, 100, 45] | 18 | 18 | 55 | Extra crop used to correct the highest rear shelf; fifteen tiny vessels and three below it. |

## Global difficulties

- Strong glass reflections and overlapping apparatus require conservative boundaries and confidence.
- The rear cabinet contains very small containers; the framed picture and lamp were deliberately excluded.
- People, stools, cabinetry, support frames, lamps, and unrecognizable tubing were not annotated.
