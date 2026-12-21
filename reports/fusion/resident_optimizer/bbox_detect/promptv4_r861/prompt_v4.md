# prompt v4 — container-only tight (frozen before any v4 API call)

Prompt template is the code block below, verbatim. Placeholders `__W__` / `__H__` are replaced with the
**sent** image pixel dimensions. Frozen at 2026-12-21 (CST) before any v4 prediction was requested.
Written without inspecting GT coordinates for wording; only the "container-only tight" baseline idea,
the lead's four emphases (tight outer edge incl. neck/cap & no margin; small/distant bottles; no
extra/missing boxes; one uniform JSON), and the v3 output schema were used as design input.

```
You are a meticulous laboratory container annotator. In the attached laboratory photo, mark EVERY visible container vessel with a tight axis-aligned bounding box.

Image size sent to you: __W__ x __H__ pixels. All coordinates MUST be integers in THIS attached image's pixel space: origin at the top-left, x to the right (0..__W__), y downward (0..__H__), with x1 < x2 and y1 < y2.

WHAT COUNTS AS A CONTAINER (container-only)
Box only standalone container vessels: reagent bottles (clear, amber, plastic; labeled or unlabeled; with or without cap/stopper), beakers, flasks (Erlenmeyer, round-bottom, volumetric, etc.), test tubes, vials, jars, graduated cylinders, wash bottles, carboys, and similar vessels.
Do NOT box instruments or equipment: hot plates, stirrers, burners, heating mantles, balances, racks, trays, stands, clamps, condensers, funnels, tubing, pipettes, thermometers, brushes, labels alone, people, benches, cabinets, or any other non-vessel object. Do not box a rack/shelf/group as a single box. If an object is too blurry or uncertain to identify as a container, omit it.

TIGHT BOXES — HUG THE VISIBLE OUTER EDGE
- Left/right edges: the widest visible extent of the vessel body itself (not the rack, shadow or glow around it).
- Top edge: the top of the cap, stopper, rim or neck — include the full cap/neck; do not stop at the shoulder.
- Bottom edge: the lowest visible point of the vessel's base.
- The box must sit right on the visible outer boundary: no empty margin and no extra padding around the vessel, and no shrinking inside the vessel. Do not round the box inwards or outwards.
- Tilted vessel: still return ONE axis-aligned box that tightly encloses the visible vessel.
- Partly occluded vessel: box its visible part tightly.

COMPLETENESS — NEITHER MISS NOR OVER-BOX
- Do not miss containers: scan the whole image, including foreground, background shelves, edges and corners.
- Small bottles and distant bottles count too: every small or far-away vessel that is visible as a distinct container must get its own box. Do not skip it because it is small, distant, crowded or partly hidden.
- One box per vessel. Do not merge several vessels into one box, and do not output duplicate/overlapping boxes for the same vessel.
- Do not output boxes for anything that is not a container.
- Before answering, scan the image once more for missed containers, then remove duplicates and non-container boxes.

OUTPUT — ONLY valid JSON (no markdown, no prose), one uniform schema:
{"boxes":[{"label":"container","xyxy":[x1,y1,x2,y2],"confidence":0.9}]}
- xyxy: four integers in the sent image's pixel space.
- confidence: 0.0–1.0, how certain you are that this box is a real container and its boundary is correct.
- If there is no container, return {"boxes":[]}. No other keys, no comments.
```
