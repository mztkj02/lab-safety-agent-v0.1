# r777 Kimi other-risk scout report

## Result

- **6 downloadable candidates**, all `food_or_drink`; 6 original JPEGs, manifest CSV/JSON, dimensions and SHA-256 included.
- **0 verified open-license `container_bulging` images** accepted. One exact ANL laboratory bulging-lid incident is retained as reference-only because its reuse license is unresolved.
- No NC/ND, private, clearly copyrighted, generic battery, cafe/food-testing, or industrial-drum padding was included.

## Candidate breakdown

| ID | Risk | Scene | Size | License |
|---|---|---|---:|---|
| other_001 | food_or_drink | Researcher drinking coffee beside a robotic arm | 3466x5192 | Pexels License |
| other_002 | food_or_drink | A Robot Holding a Wine (8439085) | 3466x5192 | Pexels License |
| other_003 | food_or_drink | A Robot Holding a Wine (8439083) | 5192x3466 | Pexels License |
| other_004 | food_or_drink | Scientist reading while a robot serves coffee (8439077) | 3466x5192 | Pexels License |
| other_005 | food_or_drink | Man reading while a robotic arm holds a coffee cup (8439174) | 5192x3466 | Pexels License |
| other_006 | food_or_drink | A Robot Holding a Wine (8439094) | 5192x3466 | Pexels License |

All six are by **Pavel Danilyuk** and depict open drinks beside robotic arms. One shows active drinking, three show filled wine glasses, and two show coffee-mug handoff/holding. They are staged same-session stock photographs; teaching-lab status is not independently verified, and near-duplicate diversity is limited.

Pexels license: https://www.pexels.com/license/ (free use/modification, but not CC0; standalone redistribution and other restrictions apply).

## Exact container_bulging lead (reference only)

- ANL lesson 2017-ANL-013 / JLab 1028: https://misportal.jlab.org/ll/lessons/1028/print
- Direct PDF: https://misportal.jlab.org/ll/lessons/1028/show_attachment_content?attachment_id=4999
- Local PDF: `data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid.pdf`
- Extracted photo: `data/real_ehs_expansion_r777/other/source_docs/anl_bulging_lid_p1_Im0.jpg` (280x378).
- The document explicitly describes a sealed 1 L HCl jar generating hydrogen and a noticeable bulging lid. The photo caption is **After Jar Pressure Relief**, so visible deformation may be subtle. No explicit image public-domain/reuse statement was found; do not promote to training data without rights review.

## Exclusions and limitations

- Roboflow `swollen-battery`: dataset-level CC BY 4.0 appears in search results, but per-image provenance and clear electronics/teaching-lab context were not verified; excluded.
- EPA Trex/Oats Road bulging drums: genuine chemical-container hazards but industrial/non-lab and, for Oats Road, third-party-provided; excluded rather than padding.
- NARA/GetArchive Marshak radiosodium drinking photo: possible specific copyright/use restriction and UC digital-image interest; excluded.
- Global dedupe and gold/consensus labeling were not performed. Manifest candidates are scout-visual-pass only.
- No git commit was made.

## Files

- `data/real_ehs_expansion_r777/other/manifest.json`
- `data/real_ehs_expansion_r777/other/manifest.csv`
- `data/real_ehs_expansion_r777/other/images/other_001.jpeg` ... `other_006.jpeg`
- `reports/fusion/real_ehs_expansion_r777_kimi_other.json`
- `reports/fusion/real_ehs_expansion_r777_kimi_other.md`
