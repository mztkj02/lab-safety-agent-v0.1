# Expansion incident B — AI first screen (r768)

Reviewer: `kimi-k3.1-pro`; role: `expansion_first_screen_incident_b`.

**AI first-pass screening only; not gold labels or acceptance.**

Reviewed 59/59 assigned images.

- core7: yes 1; partial 1; no 57
- safety relevant: 28; not safety relevant: 31
- active heat: yes 9; no 47; unclear 3
- core7 types: {"ppe_missing":2}
- extended types: {"open_liquid_container":1}
- non-risk observations: {"pure_obstruction":0,"clutter":1,"other":29,"none":29}

Rules applied: r746 core7 plus r761 extended; pure obstruction and clutter are non-risk observations, spill requires liquid plus blockage, and flammable_near_heat requires both active heat and nearby flammable material. Uncertain core findings are partial; no hazard is inferred from the search query alone.

## First-screen candidates

- `incident_114`: core7 yes — `ppe_missing`; fire performer beside a large fireball without clearly visible heat/face/eye protection.
- `incident_063`: core7 partial — `ppe_missing`; historical fire illustration, so PPE applicability is uncertain.
- `incident_083`: extended candidate — `open_liquid_container`; open-neck receiving vessel beneath a tanker fitting, contents unknown.

## Source-format note

`incident_076` and `incident_120` had PNG bytes under `.jpg` filenames. Their true PNG copies in `D:/XHHinfo/tmp/incident_fix_r768/` were visually reviewed; JSON retains the original manifest paths and sample IDs.
