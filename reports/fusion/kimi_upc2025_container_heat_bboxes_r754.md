# UPC 2025 container + heat-source bbox weak labels (Kimi r754)

> **AI-estimated weak labels, not human ground truth and not bbox acceptance.** These are visual candidates for weak supervision/review only; do not use as training or acceptance labels without independent human verification. No A3/object GT, data/default/blind/gold files were edited.

- Reviewer: `kimi-k3.1-pro` (`kimicode-upc-objbox-r754`)
- Images reviewed: **21**; coordinates are **original-pixel `xyxy`**.
- Containers: **177**; heat sources: **6**; total objects: **183**.
- Confidence: high **47**, med **101**, low **35**.
- Certainty: yes **105**, unclear **78**.
- Images with zero objects: **0**; images with zero heat sources: **17**.
- The source `.png` files actually contain JPEG bytes; exact-pixel temporary true-PNG conversions were read for compatibility. No source pixels were edited.

## Per-image counts

| Image | Containers | Heat sources | High / med / low | Certain yes / unclear | Notes |
|---|---:|---:|---:|---:|---|
| 01_chem_not_classified.png | 9 | 0 | 4 / 4 / 1 | 6 / 3 | Dense reagent group inside a large open cardboard box; small front bottle and rear containers partly occluded. Two large jerry cans touch top border. |
| 02_power_strip.png | 2 | 0 | 1 / 1 / 0 | 1 / 1 | Plastic basin is clear; open cardboard box behind the strips is partly occluded. Power strips and cables are not heat sources. |
| 03_clutter.png | 16 | 0 | 2 / 9 / 5 | 8 / 8 | Very small source and dense clutter. Large boxes are outlined; tiny bench bottles and partially hidden containers are low/med and unclear. No definite active heating device. |
| 04_open_reagent.png | 4 | 0 | 1 / 3 / 0 | 3 / 1 | Central uncapped dark reagent bottle is clear. Glass vessels at rear/left are partly cropped or occluded. Right device appears to be a balance, not a heat source. |
| 05_power_strip.png | 8 | 1 | 1 / 5 / 3 | 4 / 5 | Cluttered floor with occluded boxes and small containers. White appliance at upper left is only a possible oven/heating device, hence low/unclear. |
| 06_food.png | 7 | 3 | 4 / 5 / 1 | 8 / 2 | Two rear bench ovens/sterilizers and foreground electric kettle are visible. Small desk containers are partly occluded; rear equipment functions inferred from oven-like doors. |
| 07_waste_reagent.png | 13 | 0 | 6 / 4 / 3 | 7 / 6 | Multiple waste-liquid buckets and jerry cans; rear shelf containers and right-edge barrel are cropped. Fixed sinks are excluded. |
| 08_power_strip.png | 2 | 0 | 1 / 0 / 1 | 1 / 1 | Large cardboard box under bench crossed by cables; second box partly visible at right edge. No definite heat source. |
| 09_liquid_no_label.png | 4 | 0 | 4 / 0 / 0 | 4 / 0 | Four clear liquid jugs with red caps. Loose caps in foreground are not separate containers. |
| 10_bottle_no_name.png | 18 | 1 | 2 / 15 / 2 | 10 / 9 | Dense shelving with many small bottles; bottom objects are clipped by image border. Red/black electric hotplate-like device on middle shelf included as heat source. |
| 11_gas_cylinder.png | 2 | 0 | 2 / 0 / 0 | 2 / 0 | Two upright compressed-gas cylinders with regulators; cylinder bodies outlined including valves, excluding separate gauges where possible. |
| 12_passage_blocked.png | 5 | 0 | 1 / 4 / 0 | 4 / 1 | Blue jerry can sits in a spill tray; stacked rear boxes and red extinguisher are visible. Gray metal equipment box excluded as equipment. |
| 13_power_strip.png | 2 | 1 | 0 / 3 / 0 | 3 / 0 | Black microwave-like oven at left is cropped. Two small clear counter vessels are visible; tiny background items omitted. |
| 14_messy_desk.png | 6 | 0 | 0 / 3 / 3 | 2 / 4 | Very low resolution and dense glassware. Only larger distinguishable vessels outlined; small yellow canister and wash bottle remain unclear. No definite heat source. |
| 15_too_much_oil.png | 29 | 0 | 7 / 19 / 3 | 21 / 8 | Dense array of oil/chemical drums and bottles. Many objects overlap or touch borders; boxes are original-pixel estimates. Equipment pumps under shelf excluded. |
| 16_clutter.png | 8 | 0 | 2 / 4 / 2 | 4 / 4 | Storage cases and open cardboard boxes around chair/equipment. Large stainless tank is treated as a container candidate, not a proven heat source. |
| 17_no_inventory.png | 13 | 0 | 3 / 7 / 3 | 5 / 8 | Containers behind reflective cabinet glass. Larger bottles and boxes outlined; reflections and occlusion make several top/bottom items unclear. |
| 18_dirty_floor.png | 10 | 0 | 1 / 7 / 2 | 4 / 6 | Four overlapping white jerry cans in a row; rear cans are partly occluded. Desk and background boxes/bins included where distinguishable. |
| 19_bottle_no_label.png | 15 | 0 | 3 / 7 / 5 | 5 / 10 | Multiple overlapping white jerry cans below bench and boxes above/foreground. Left and bottom objects touch borders; no definite heat source. |
| 20_strip_desk.png | 1 | 0 | 0 / 0 / 1 | 0 / 1 | Only a narrow black/green can-like container at lower left; identity unclear. Large white appliance appears to be air-conditioning/dehumidification equipment, not annotated as heat. |
| 21_bottle_no_label.png | 3 | 0 | 2 / 1 / 0 | 3 / 0 | Two large clear water jugs in foreground and one translucent storage bin with light lid behind them. Background stacked flat items omitted as ambiguous. |

## Aggregate breakdown

| Kind | High | Med | Low | Certain yes | Unclear |
|---|---:|---:|---:|---:|---:|
| Containers | 45 | 98 | 34 | 100 | 77 |
| Heat sources | 2 | 3 | 1 | 5 | 1 |

## Caveats

1. Boxes are AI visual estimates from original images and enlarged temporary crops; they are not human-verified GT.
2. Low-resolution, dense, reflective, occluded and border-touching objects are marked `low`/`med` and/or `unclear`; ambiguous tiny objects were omitted rather than padded.
3. Heat-source labels include only visible oven/hotplate/kettle-like devices; one oven-like candidate in image 05 is explicitly `low`/`unclear`. Power strips alone were not labeled as heat sources.
4. These files provide weak-supervision candidates only. **Do not edit A3/object GT from them; do not use them directly for training or acceptance.**
5. Overlay sheets are visual QA aids, not acceptance evidence.

## Overlays

- `kimi_upc2025_container_heat_overlay_r754_1.png` — images 01–09
- `kimi_upc2025_container_heat_overlay_r754_2.png` — images 10–18
- `kimi_upc2025_container_heat_overlay_r754_3.png` — images 19–21
