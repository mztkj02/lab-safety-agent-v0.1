# EPA extra real school/teaching-lab incident candidates

Task `task-208`; curated 2026-12-20. **15 candidates**, all new by exact SHA-256.

## Counts by source

| EPA site | Candidates |
|---|---:|
| Big Piney Mercury Spill (site 8452) | 3 |
| Mercury Spill in Lead, SD (site 15895) | 12 |

## Counts by risk (multi-label)

| Risk hint | Images |
|---|---:|
| `food_or_drink` | 1 |
| `packaging_damage` | 2 |
| `spill_or_obstruction` | 13 |

Multi-label counts sum to more than 15. There are 5 direct incident photos and 10 incident-response/monitoring photos. Only `epaextra_004`, `epaextra_007`, and `epaextra_011` are direct mercury-bead close-ups.

## Acquisition and dedupe

- Indexed 72 photo pages: Big Piney 31; Lead SD 41 at crawl time (the assignment estimated 40).
- Skipped the five assigned pre-existing counters; downloaded 66 of the remaining 67.
- The sole error was counter 183639, a non-lab school work-area map with an unescaped `%` in its filename.
- Exact SHA-256 checks used a 16,734-image existing-data size index; no existing or within-batch duplicates were found.
- 51 downloaded images were not retained because they lacked a genuine lab/teaching-workshop context or showed only generic rooms, halls, homes, or outdoor response.

## License

All rows use: US EPA public domain unless otherwise specified (17 USC 105), provisional; no page-specific restriction observed. See https://www.epa.gov/web-policies-and-procedures/epa-disclaimers. EPA's disclaimer notes that individual documents may have different copyright conditions; no selected photo page displayed a separate restriction.

## Limitations

- AI visual review only; these are candidates, not gold labels. Human EHS review is required before training or evaluation use.
- EPA public-domain status is provisional under 17 USC 105. EPA notes that individual documents can carry different copyright conditions; no page-specific restriction was observed on the selected photo pages.
- Only epaextra_004, epaextra_007 and epaextra_011 are direct mercury-bead close-ups. Monitoring, cleanup and clearance frames document real incident response but do not necessarily show mercury.
- Art Room, Pottery Room and Welding Shop are retained as school teaching-studio/workshop contexts. Ordinary classrooms, kitchens/cafeterias, hallways, homes and outdoor-only frames were excluded.
- Deduplication used exact SHA-256 against same-byte-size existing data images and within the curated batch; it is not a perceptual near-duplicate guarantee.
- Counter 183639 (a school active-work-area map, not a laboratory candidate) failed because its filename contains an unescaped percent sign; this does not reduce the usable candidate count.

## Curated rows

| ID | Site / counter | Risk | Category |
|---|---|---|---|
| `epaextra_001` | 8452 / 183594 | `packaging_damage` | unsealed_bags_of_mercury_contaminated_lab_materials |
| `epaextra_002` | 8452 / 183616 | `spill_or_obstruction\|packaging_damage` | shattered_mercury_bottle_in_school_lab_storage |
| `epaextra_003` | 8452 / 183726 | `food_or_drink` | mercury_container_stored_above_lab_eating_utensils |
| `epaextra_004` | 15895 / 408735 | `spill_or_obstruction` | mercury_beads_under_art_room_desks |
| `epaextra_005` | 15895 / 408736 | `spill_or_obstruction` | mercury_vapor_screening_art_room |
| `epaextra_006` | 15895 / 408737 | `spill_or_obstruction` | mercury_spill_response_under_art_room_desks |
| `epaextra_007` | 15895 / 408738 | `spill_or_obstruction` | micro_mercury_beads_art_room_floor |
| `epaextra_008` | 15895 / 408739 | `spill_or_obstruction` | mercury_spill_response_chemistry_storage_room |
| `epaextra_009` | 15895 / 408740 | `spill_or_obstruction` | initial_mercury_vapor_reading_chemistry_lab |
| `epaextra_010` | 15895 / 408742 | `spill_or_obstruction` | mercury_response_pottery_room |
| `epaextra_011` | 15895 / 409211 | `spill_or_obstruction` | mercury_beads_on_welding_shop_workbench |
| `epaextra_012` | 15895 / 409347 | `spill_or_obstruction` | mercury_contaminated_workbench_cleanup |
| `epaextra_013` | 15895 / 409348 | `spill_or_obstruction` | welding_shop_post_spill_screening |
| `epaextra_014` | 15895 / 409391 | `spill_or_obstruction` | art_room_clearance_monitoring_after_mercury_spill |
| `epaextra_015` | 15895 / 409404 | `spill_or_obstruction` | welding_shop_clearance_monitoring_after_mercury_spill |

Files: `data/real_ehs_expansion_r783/epa_extra/manifest.json`, `manifest.csv`, and `images/epaextra_001.jpg` through `epaextra_015.jpg`. Reproduction/crawl script: `scripts/scout_expansion_r783_epa_extra.py`.
