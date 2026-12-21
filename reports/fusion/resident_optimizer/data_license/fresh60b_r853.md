# fresh60b r853 — NEW untouched open-license lab image pool (Wikimedia Commons categories)

- Generated: 2026-12-21T11:59:21+08:00 (Asia/Shanghai)
- Pool: `data/real_ehs_fresh_test_r853/` — `images/` (60 jpg) + `manifest.json`; work files under `_work/`
- Script: `data/real_ehs_fresh_test_r853/_work/scout_r853.py`; verification: `_work/verify.json`
- **Status: currently UNTOUCHED, NOT annotated, NO gold, NO risk labels, NO model predictions.**
- **Before any use: pre-register and freeze the prediction protocol (model, prompts, params, thresholds, metrics) FIRST; do not look at results and then tune. No post-hoc parameter search on this pool.**
- This is a NEW isolated set (fresh60b). r801 fresh60 is **dirty / no longer blind** (r848); its files were not reused or modified. r785 / r786 / r801 files were not modified.

## Headline

- **Images: 60 / 60** (target 60 met), all `freshb_001.jpg`…`freshb_060.jpg`.
- **By query group**: container=52, heat_source=8
- **By license family**: CC BY-SA=32, CC BY=11, Public domain=10, CC0=7
- **By exact license**: CC BY-SA 4.0=24, Public domain=10, CC0=7, CC BY-SA 3.0=6, CC BY 2.0=5, CC BY 4.0=5, CC BY 3.0=1, CC BY-SA 2.0=1, CC BY-SA 2.0 fr=1
- **By Commons category (query)**: Laboratory glassware=10; Erlenmeyer flasks=7; Graduated cylinders=4; Test tubes=10; Round-bottom flasks=2; Chemistry laboratories=3; Fume hoods=4; Titration=2; Petri dishes=4; Reagents=2; Glassware=2; Analytical chemistry=2; Bunsen burners=1; Flame test=2; Laboratory ovens=2; Teclu burners=1; Drying ovens=1; Autoclaves=1
- **SHA256 intersection with r785 = 0; r786 = 0; r801 = 0; union = 0** (all 0 required)
- **SHA256 intersection with the full exclusion index (all existing images under data/+reports/) = 0**
- **Recompute check**: 60/60 files present, unique sha256=60, unique titles=60, unique pages=60; sha256/bytes/dims errors=0 → **PASS**
- **Dimensions (actual downloaded pixels)**: 1280x960×12, 1280x853×8, 1280x1920×6, 1280x1707×5, 1280x720×4, 1280x852×2, 1280x854×2, 1280x1883×1, 1167x1991×1, 998x622×1, 963x1280×1, 1280x942×1, 1024x683×1, 1280x863×1, 1280x834×1, 1280x849×1, 754x1065×1, 1280x937×1, 1280x928×1, 1280x1164×1, 1280x995×1, 1280x719×1, 1280x605×1, 1280x1792×1, 1280x1408×1, 1280x1469×1, 1280x1234×1, 1280x768×1
- **Bytes**: min=57657, median=203851, max=1781038, total=15.9 MB

## Why a new set (r848 context)

r848 found that fresh60 (r801) had already been used 07:32–10:28 for bbox/risk model predictions and parameter sweeps, so it is **no longer clean/blind** (exploratory only, not GT, not acceptance). This r853 pool is a freshly collected, separate 60-image set, intended for a future **zero-tuning pre-registered** evaluation. r853 was not used for any prediction, annotation, tuning or threshold choice.

## Collection method

- At scout time (2026-12-21 ~11:10–12:00 +08) Commons `generator=search` returned `cirrussearch-too-busy-error` on repeated probes, so this pool was collected through the **Commons API category listing**: `action=query&generator=categorymembers&gcmtitle=Category:<name>&gcmtype=file&gcmnamespace=6&gcmlimit=50&prop=imageinfo&iiprop=url|size|mime|extmetadata&iiurlwidth=1024&format=json&formatversion=2`, following `continue`, with a descriptive User-Agent, ~2.6 s API pacing and retry/backoff on 429/5xx/non-JSON.
- Categories queried (27): c01 Laboratory glassware (container); c02 Erlenmeyer flasks (container); c03 Volumetric flasks (container); c04 Graduated cylinders (container); c05 Test tubes (container); c06 Round-bottom flasks (container); c07 Chemistry laboratories (container); c08 Fume hoods (container); c09 Titration (container); c10 Distillation apparatus (container); c11 Pipettes (container); c12 Petri dishes (container); c13 Analytical chemistry (container); c14 Reagents (container); c15 Glassware (container); c20 Bunsen burners (heat_source); c21 Heating mantles (heat_source); c22 Hot plates (heat_source); c23 Laboratory ovens (heat_source); c24 Muffle furnaces (heat_source); c25 Flame test (heat_source); c26 Teclu burners (heat_source); c27 Meker-Fisher burners (heat_source); c28 Drying ovens (heat_source); c29 Autoclaves (heat_source); c30 Calorimeters (heat_source); c31 Burners (heat_source)
- License filter: only **CC0 / Public domain / CC BY / CC BY-SA**; NC / ND rejected; other licenses (GFDL etc.) rejected.
- Bitmap only (`image/jpeg|png|webp`), original min side >= 480, long side >= 800, aspect <= 4.5; title-level diagram/illustration/artifact and off-topic filters.
- Thumbnails requested at `iiurlwidth=1024`; Wikimedia buckets returned 1024 or 1280 px on the long side. Saved bytes are the actual download; non-JPEG formats converted to RGB JPEG (q=94).
- **Screening**: unique titles returned=2675; eligible after license/size/title/exclusion screen=1633; rejected=644 (original_too_small=386, mime_not_bitmap_jpeg_png_webp=149, title_illustration_or_artifact=32, license_not_allowed=44, off_topic_title=33); source title/page duplicates vs existing corpus=398.
- **Download stage**: staged=156; post-download rejected=0 (none); failures=36.

## Exclusion / freshness evidence

Exclusion index built immediately before search over **every image file under `data/` and `reports/`** (SHA256, excluding only this new r853 pool) and **every JSON under `data/` and `reports/`** (sha256 / title / page fields):

- image files hashed: **11087**; JSON files scanned: **6343** (unreadable: 21)
- unique SHA256: **12701**; unique Commons titles: **3297**; unique Commons page keys: **3164**

| reference set (explicit) | manifest items | unique sha256 | intersection with r853 |
| --- | ---: | ---: | ---: |
| r785 holdout manifest (`data/real_ehs_independent_holdout_r785/manifest.json`) | 71 | 71 | — |
| r785 bbox pilot (`data/real_ehs_independent_bbox_pilot_r785/bbox_gt.json`) | 15 | 15 | — |
| r786 merged boxes (`reports/fusion/independent_bbox_expand_r786/merged_boxes_r786.json`) | 56 | 56 | — |
| r801 fresh60 manifest (`data/real_ehs_fresh_test_r801/manifest.json`) | 60 | 60 | — |

Explicit SHA sets (manifest sha256 fields + sha256 of referenced image files): r785=71, r786=56, r801=60; **all intersections with r853 = 0** (see `_work/verify.json`).

- Every candidate was excluded if its normalized Commons **title or page URL** appeared in any existing manifest/pool (same file at another thumbnail width), and every downloaded file was re-checked by **SHA256** against the exclusion index and against other staged downloads.
- Internal index: `_work/exclusion_index.json`; verify output: `_work/verify.json`.

## Visual review & selection

- Downloaded 156 candidates into `_work/staging/`, built 4×4 contact sheets (`_work/contact_sheets/sheet_*.jpg`) and did one light visual review; selected **60** real lab photos, preferring benches/glassware/reagent containers with multiple vessels, plus heat-source scenes (Bunsen burner / crucible flame / Teclu burner / drying oven / muffle furnace / autoclave).
- A second small download pass (`extra`) added 19 candidates for `Distillation apparatus` / `Analytical chemistry` / thin container categories after the first pass surfaced mostly 19th-century engravings or upload-side HTTP 429 failures; those extra candidates are included in the staged total above.
- Dropped candidates were off-topic objects, single-product/white-background shots, diagrams/illustrations, historical scenes, empty rooms, or heat close-ups without lab context. Selection was only for **scene relevance**, no boxes, no labels, no model predictions.
- No bounding boxes / risk labels / gold exist for this pool. `width`/`height` = actual downloaded pixels (bbox coordinate space); `original_width`/`original_height` = Commons-reported source dimensions.

## Final items

| sample_id | group | category | license | dims | bytes | title |
| --- | --- | --- | --- | --- | ---: | --- |
| freshb_001 | container | Laboratory glassware | CC BY-SA 3.0 | 1280x852 | 107948 | File:FZU ChemLab PJachimova 7.jpg |
| freshb_002 | container | Laboratory glassware | CC BY-SA 3.0 | 1280x852 | 126091 | File:FZU ChemLab PJachimova 8.jpg |
| freshb_003 | container | Laboratory glassware | CC BY-SA 4.0 | 1280x1883 | 458134 | File:Stalagmometer setup.jpg |
| freshb_004 | container | Laboratory glassware | CC BY-SA 4.0 | 1280x720 | 203851 | File:Test tubes in biochemistry lab.jpg |
| freshb_005 | container | Laboratory glassware | CC BY 4.0 | 1280x720 | 206730 | File:Колбы.jpg |
| freshb_006 | container | Laboratory glassware | CC BY-SA 4.0 | 1280x960 | 148358 | File:Lab APL 2.jpg |
| freshb_007 | container | Erlenmeyer flasks | Public domain | 1167x1991 | 1781038 | File:20150320-OSEC-LSC-0080 (16299658674).jpg |
| freshb_008 | container | Erlenmeyer flasks | CC BY 2.0 | 1280x854 | 132628 | File:Scientist prepares samples in laboratory using various tools and equipment.jpg |
| freshb_009 | container | Erlenmeyer flasks | CC BY-SA 4.0 | 1280x960 | 184179 | File:Conical flask in chemistry lab.jpg |
| freshb_010 | container | Erlenmeyer flasks | CC BY-SA 4.0 | 998x622 | 134700 | File:Erlenmeyer flask ben.jpg |
| freshb_011 | container | Erlenmeyer flasks | CC BY-SA 4.0 | 963x1280 | 71313 | File:In-Vitro Nutrient Agar Growth Media Flask.jpg |
| freshb_012 | container | Graduated cylinders | CC0 | 1280x854 | 196557 | File:Pile of graduated cylinders.jpg |
| freshb_013 | container | Graduated cylinders | CC BY-SA 4.0 | 1280x942 | 243752 | File:Laboratory graduated cylinders for volumes measurements (milliliters).jpg |
| freshb_014 | container | Graduated cylinders | CC BY-SA 4.0 | 1024x683 | 92763 | File:Chemical compounds.jpg |
| freshb_015 | container | Graduated cylinders | CC BY-SA 4.0 | 1280x960 | 274328 | File:Lab APL 4.jpg |
| freshb_016 | container | Test tubes | CC BY-SA 4.0 | 1280x863 | 257460 | File:Test tubes in a laboratory.jpg |
| freshb_017 | container | Test tubes | CC0 | 1280x1920 | 358142 | File:Test tubes containing chemicals.jpg |
| freshb_018 | container | Test tubes | CC0 | 1280x1707 | 401110 | File:Lab Samples.jpg |
| freshb_019 | container | Test tubes | CC BY-SA 4.0 | 1280x960 | 186053 | File:Chemical components.JPG |
| freshb_020 | container | Test tubes | CC BY 3.0 | 1280x834 | 200387 | File:CSIRO ScienceImage 11474 Vials.jpg |
| freshb_021 | container | Test tubes | CC BY 4.0 | 1280x720 | 214529 | File:Broth nutrient medium in the test tubes placed in the incubator.jpg |
| freshb_022 | container | Test tubes | Public domain | 1280x1920 | 503592 | File:Test tubes (2).jpg |
| freshb_023 | container | Round-bottom flasks | CC BY-SA 2.0 fr | 1280x960 | 276953 | File:Verrerie-p1030896.jpg |
| freshb_024 | container | Round-bottom flasks | CC0 | 1280x1920 | 429356 | File:Laboratory experiments.jpg |
| freshb_025 | container | Chemistry laboratories | CC BY-SA 4.0 | 1280x853 | 196597 | File:ChemistryLabIITBhilai.jpg |
| freshb_026 | container | Chemistry laboratories | CC BY-SA 2.0 | 1280x849 | 133457 | File:IAEA Clean Lab (06410395) (5113735444).jpg |
| freshb_027 | container | Chemistry laboratories | CC BY-SA 4.0 | 754x1065 | 147192 | File:-chemistry lab -conical -droplet -liquid testing.jpg |
| freshb_028 | container | Fume hoods | CC BY 2.0 | 1280x937 | 385115 | File:Synthesis (37523784492).jpg |
| freshb_029 | container | Fume hoods | Public domain | 1280x928 | 145506 | File:U.S. Customs and Border Protection Laboratories and Scientific Services Assistant Commissioner Larry (Dave) Fluty at the new Forward Operating Laboratory (FOL) at John F. Kennedy Airport in Queens, New York on January 29, 2024 - 7.jpg |
| freshb_030 | container | Fume hoods | CC BY 2.0 | 1280x960 | 178427 | File:Solid Phase Extraction Vacuum Manifold.jpg |
| freshb_031 | container | Fume hoods | Public domain | 1280x853 | 157500 | File:Working at Biological Safety Cabinet (6166411754).jpg |
| freshb_032 | container | Titration | CC BY-SA 3.0 | 1280x1164 | 329231 | File:Tombstone courthouse assay lab.jpg |
| freshb_033 | container | Titration | CC BY-SA 4.0 | 1280x995 | 277070 | File:Set of automatic titrators for wine analysis, in CAFIA laboratory, Czech Republic.png |
| freshb_034 | container | Petri dishes | Public domain | 1280x853 | 152296 | File:Petri dish.jpg |
| freshb_035 | container | Petri dishes | CC BY-SA 4.0 | 1280x1707 | 367429 | File:Microbial cultures fridge.JPG |
| freshb_036 | container | Petri dishes | CC BY-SA 3.0 | 1280x853 | 198865 | File:Petri tassid laboris.jpg |
| freshb_037 | container | Petri dishes | CC0 | 1280x960 | 346640 | File:Petri Dish or Culture Plate containing agar medium used for stool culture.jpg |
| freshb_038 | container | Reagents | CC0 | 1280x719 | 111085 | File:PEG-400 Reagent for Cosmetic Synthesis.jpg |
| freshb_039 | container | Reagents | CC BY-SA 4.0 | 1280x960 | 308828 | File:Stain and Reagents for Clinical Parasitology Laboratory.jpg |
| freshb_040 | container | Glassware | CC BY-SA 4.0 | 1280x1920 | 131247 | File:Glass Objects and Bottles Illuminated by Intense Color 03.jpg |
| freshb_041 | container | Glassware | CC BY-SA 4.0 | 1280x1920 | 138162 | File:Glass Objects and Bottles Illuminated by Intense Color 06.jpg |
| freshb_042 | container | Analytical chemistry | CC BY 4.0 | 1280x1707 | 300271 | File:Preparing samples for analysis.jpg |
| freshb_043 | container | Analytical chemistry | CC BY 2.0 | 1280x853 | 118816 | File:Ground Water Samples (08010613) (45919103994).jpg |
| freshb_044 | container | Laboratory glassware | CC BY 4.0 | 1280x853 | 96021 | File:Рефракция в химической колбе.jpg |
| freshb_045 | container | Laboratory glassware | Public domain | 1280x853 | 155786 | File:Inside the DMPK Lab (46016679775).jpg |
| freshb_046 | container | Test tubes | CC BY 4.0 | 1280x720 | 203023 | File:Lab daily colours.jpg |
| freshb_047 | container | Test tubes | CC BY-SA 4.0 | 1280x960 | 195306 | File:Reacciones de identificación de distintos elementos químicos.jpg |
| freshb_048 | container | Laboratory glassware | CC BY-SA 4.0 | 1280x605 | 69116 | File:Kühler1.jpg |
| freshb_049 | container | Erlenmeyer flasks | CC BY-SA 3.0 | 1280x1792 | 159979 | File:Bubble bottle 250ml 1.jpg |
| freshb_050 | container | Laboratory glassware | CC BY-SA 4.0 | 1280x960 | 57657 | File:Petriho misky.jpg |
| freshb_051 | container | Erlenmeyer flasks | CC0 | 1280x1707 | 443884 | File:Erlenmayerova baňka po skončení pokusu.jpg |
| freshb_052 | container | Test tubes | Public domain | 1280x853 | 208741 | File:Azt.jpg |
| freshb_053 | heat_source | Bunsen burners | CC BY-SA 4.0 | 1280x1707 | 256599 | File:Science picture.jpg |
| freshb_054 | heat_source | Flame test | CC BY-SA 4.0 | 1280x1920 | 396554 | File:A Student Conducting the Chemical Experiment using Crucible.jpg |
| freshb_055 | heat_source | Flame test | Public domain | 1280x960 | 217580 | File:Copper flame test.JPG |
| freshb_056 | heat_source | Laboratory ovens | Public domain | 1280x1408 | 363932 | File:Muffle oven 2.jpg |
| freshb_057 | heat_source | Laboratory ovens | CC BY-SA 3.0 | 1280x1469 | 486628 | File:Muffle furnace.jpg |
| freshb_058 | heat_source | Teclu burners | CC BY 2.0 | 1280x960 | 355000 | File:Tecla burner (5749639120).jpg |
| freshb_059 | heat_source | Drying ovens | Public domain | 1280x1234 | 278093 | File:Drying owen 1.jpg |
| freshb_060 | heat_source | Autoclaves | CC BY-SA 4.0 | 1280x768 | 679038 | File:2540EAP-B-L.jpg |

## License attribution (per item; keep with any reuse)

| sample_id | license | artist | page |
| --- | --- | --- | --- |
| freshb_001 | CC BY-SA 3.0 | Akademie věd České republiky / Czech Academy of Sciences (Pavlína Jáchimová) | https://commons.wikimedia.org/wiki/File:FZU_ChemLab_PJachimova_7.jpg |
| freshb_002 | CC BY-SA 3.0 | Akademie věd České republiky / Czech Academy of Sciences (Pavlína Jáchimová) | https://commons.wikimedia.org/wiki/File:FZU_ChemLab_PJachimova_8.jpg |
| freshb_003 | CC BY-SA 4.0 | ECTran71 | https://commons.wikimedia.org/wiki/File:Stalagmometer_setup.jpg |
| freshb_004 | CC BY-SA 4.0 | Kateryna Kot | https://commons.wikimedia.org/wiki/File:Test_tubes_in_biochemistry_lab.jpg |
| freshb_005 | CC BY 4.0 | РТУ МИРЭА- "Российский технологический университет" | https://commons.wikimedia.org/wiki/File:%D0%9A%D0%BE%D0%BB%D0%B1%D1%8B.jpg |
| freshb_006 | CC BY-SA 4.0 | RusdianaDablang | https://commons.wikimedia.org/wiki/File:Lab_APL_2.jpg |
| freshb_007 | Public domain | U.S. Department of Agriculture Lance Cheung/Multimedia PhotoJournalist/USDA/Lance Cheung | https://commons.wikimedia.org/wiki/File:20150320-OSEC-LSC-0080_(16299658674).jpg |
| freshb_008 | CC BY 2.0 | Shixart1985 | https://commons.wikimedia.org/wiki/File:Scientist_prepares_samples_in_laboratory_using_various_tools_and_equipment.jpg |
| freshb_009 | CC BY-SA 4.0 | Akshaya govindasamy | https://commons.wikimedia.org/wiki/File:Conical_flask_in_chemistry_lab.jpg |
| freshb_010 | CC BY-SA 4.0 | Maytouch L. | https://commons.wikimedia.org/wiki/File:Erlenmeyer_flask_ben.jpg |
| freshb_011 | CC BY-SA 4.0 | RupamInsilico | https://commons.wikimedia.org/wiki/File:In-Vitro_Nutrient_Agar_Growth_Media_Flask.jpg |
| freshb_012 | CC0 | chuttersnap chuttersnap | https://commons.wikimedia.org/wiki/File:Pile_of_graduated_cylinders.jpg |
| freshb_013 | CC BY-SA 4.0 | Albarubescens | https://commons.wikimedia.org/wiki/File:Laboratory_graduated_cylinders_for_volumes_measurements_(milliliters).jpg |
| freshb_014 | CC BY-SA 4.0 | Horia Varlan | https://commons.wikimedia.org/wiki/File:Chemical_compounds.jpg |
| freshb_015 | CC BY-SA 4.0 | RusdianaDablang | https://commons.wikimedia.org/wiki/File:Lab_APL_4.jpg |
| freshb_016 | CC BY-SA 4.0 | Sarka Na kopci | https://commons.wikimedia.org/wiki/File:Test_tubes_in_a_laboratory.jpg |
| freshb_017 | CC0 | Jahra Tasfia Reza | https://commons.wikimedia.org/wiki/File:Test_tubes_containing_chemicals.jpg |
| freshb_018 | CC0 | Tziaraa | https://commons.wikimedia.org/wiki/File:Lab_Samples.jpg |
| freshb_019 | CC BY-SA 4.0 | Aizhan9610 | https://commons.wikimedia.org/wiki/File:Chemical_components.JPG |
| freshb_020 | CC BY 3.0 | division, CSIRO | https://commons.wikimedia.org/wiki/File:CSIRO_ScienceImage_11474_Vials.jpg |
| freshb_021 | CC BY 4.0 | syed sajidul islam | https://commons.wikimedia.org/wiki/File:Broth_nutrient_medium_in_the_test_tubes_placed_in_the_incubator.jpg |
| freshb_022 | Public domain | Linda Bartlett (Photographer) | https://commons.wikimedia.org/wiki/File:Test_tubes_(2).jpg |
| freshb_023 | CC BY-SA 2.0 fr | Rama | https://commons.wikimedia.org/wiki/File:Verrerie-p1030896.jpg |
| freshb_024 | CC0 | Jahra Tasfia Reza | https://commons.wikimedia.org/wiki/File:Laboratory_experiments.jpg |
| freshb_025 | CC BY-SA 4.0 | BruceWayne1621 | https://commons.wikimedia.org/wiki/File:ChemistryLabIITBhilai.jpg |
| freshb_026 | CC BY-SA 2.0 | IAEA Imagebank | https://commons.wikimedia.org/wiki/File:IAEA_Clean_Lab_(06410395)_(5113735444).jpg |
| freshb_027 | CC BY-SA 4.0 | Govindaraj Mahalakshmi | https://commons.wikimedia.org/wiki/File:-chemistry_lab_-conical_-droplet_-liquid_testing.jpg |
| freshb_028 | CC BY 2.0 | Maximilian Paradiz from Amsterdam, Netherlands | https://commons.wikimedia.org/wiki/File:Synthesis_(37523784492).jpg |
| freshb_029 | Public domain | CBP Photography | https://commons.wikimedia.org/wiki/File:U.S._Customs_and_Border_Protection_Laboratories_and_Scientific_Services_Assistant_Commissioner_Larry_(Dave)_Fluty_at_the_new_Forward_Operating_Laboratory_(FOL)_at_John_F._Kennedy_Airport_in_Queens,_New_York_on_January_29,_2024_-_7.jpg |
| freshb_030 | CC BY 2.0 | larsjuh | https://commons.wikimedia.org/wiki/File:Solid_Phase_Extraction_Vacuum_Manifold.jpg |
| freshb_031 | Public domain | USFWSmidwest | https://commons.wikimedia.org/wiki/File:Working_at_Biological_Safety_Cabinet_(6166411754).jpg |
| freshb_032 | CC BY-SA 3.0 | The original uploader was Pretzelpaws at English Wikipedia . | https://commons.wikimedia.org/wiki/File:Tombstone_courthouse_assay_lab.jpg |
| freshb_033 | CC BY-SA 4.0 | Sarka Na kopci | https://commons.wikimedia.org/wiki/File:Set_of_automatic_titrators_for_wine_analysis,_in_CAFIA_laboratory,_Czech_Republic.png |
| freshb_034 | Public domain | Linda Bartlett (Photographer) | https://commons.wikimedia.org/wiki/File:Petri_dish.jpg |
| freshb_035 | CC BY-SA 4.0 | Retama | https://commons.wikimedia.org/wiki/File:Microbial_cultures_fridge.JPG |
| freshb_036 | CC BY-SA 3.0 | Anna Loskutova | https://commons.wikimedia.org/wiki/File:Petri_tassid_laboris.jpg |
| freshb_037 | CC0 | Frankincense Diala | https://commons.wikimedia.org/wiki/File:Petri_Dish_or_Culture_Plate_containing_agar_medium_used_for_stool_culture.jpg |
| freshb_038 | CC0 | Serhii Tsykunkov | https://commons.wikimedia.org/wiki/File:PEG-400_Reagent_for_Cosmetic_Synthesis.jpg |
| freshb_039 | CC BY-SA 4.0 | Ajay Kumar Chaurasiya | https://commons.wikimedia.org/wiki/File:Stain_and_Reagents_for_Clinical_Parasitology_Laboratory.jpg |
| freshb_040 | CC BY-SA 4.0 | A S M Jobaer | https://commons.wikimedia.org/wiki/File:Glass_Objects_and_Bottles_Illuminated_by_Intense_Color_03.jpg |
| freshb_041 | CC BY-SA 4.0 | A S M Jobaer | https://commons.wikimedia.org/wiki/File:Glass_Objects_and_Bottles_Illuminated_by_Intense_Color_06.jpg |
| freshb_042 | CC BY 4.0 | Nazekkama | https://commons.wikimedia.org/wiki/File:Preparing_samples_for_analysis.jpg |
| freshb_043 | CC BY 2.0 | IAEA Imagebank | https://commons.wikimedia.org/wiki/File:Ground_Water_Samples_(08010613)_(45919103994).jpg |
| freshb_044 | CC BY 4.0 | РТУ МИРЭА- "Российский технологический университет" | https://commons.wikimedia.org/wiki/File:%D0%A0%D0%B5%D1%84%D1%80%D0%B0%D0%BA%D1%86%D0%B8%D1%8F_%D0%B2_%D1%85%D0%B8%D0%BC%D0%B8%D1%87%D0%B5%D1%81%D0%BA%D0%BE%D0%B9_%D0%BA%D0%BE%D0%BB%D0%B1%D0%B5.jpg |
| freshb_045 | Public domain | National Center for Advancing Translational Sciences from Bethesda, MD | https://commons.wikimedia.org/wiki/File:Inside_the_DMPK_Lab_(46016679775).jpg |
| freshb_046 | CC BY 4.0 | Monica Villoslada Valbuena | https://commons.wikimedia.org/wiki/File:Lab_daily_colours.jpg |
| freshb_047 | CC BY-SA 4.0 | Marbrna15 | https://commons.wikimedia.org/wiki/File:Reacciones_de_identificaci%C3%B3n_de_distintos_elementos_qu%C3%ADmicos.jpg |
| freshb_048 | CC BY-SA 4.0 | Hannes Grobe | https://commons.wikimedia.org/wiki/File:K%C3%BChler1.jpg |
| freshb_049 | CC BY-SA 3.0 | real name: Nadina Wiórkiewicz pl.wiki: Nadine90 commons: Nadine90 | https://commons.wikimedia.org/wiki/File:Bubble_bottle_250ml_1.jpg |
| freshb_050 | CC BY-SA 4.0 | Milda 444 | https://commons.wikimedia.org/wiki/File:Petriho_misky.jpg |
| freshb_051 | CC0 | Teryy.x | https://commons.wikimedia.org/wiki/File:Erlenmayerova_ba%C5%88ka_po_skon%C4%8Den%C3%AD_pokusu.jpg |
| freshb_052 | Public domain | John Crawford (Photographer) | https://commons.wikimedia.org/wiki/File:Azt.jpg |
| freshb_053 | CC BY-SA 4.0 | Dan1203 | https://commons.wikimedia.org/wiki/File:Science_picture.jpg |
| freshb_054 | CC BY-SA 4.0 | Sparktour | https://commons.wikimedia.org/wiki/File:A_Student_Conducting_the_Chemical_Experiment_using_Crucible.jpg |
| freshb_055 | Public domain | Chemicalinterest | https://commons.wikimedia.org/wiki/File:Copper_flame_test.JPG |
| freshb_056 | Public domain | Karelj | https://commons.wikimedia.org/wiki/File:Muffle_oven_2.jpg |
| freshb_057 | CC BY-SA 3.0 | Cjp24 | https://commons.wikimedia.org/wiki/File:Muffle_furnace.jpg |
| freshb_058 | CC BY 2.0 | Jason Woodhead | https://commons.wikimedia.org/wiki/File:Tecla_burner_(5749639120).jpg |
| freshb_059 | Public domain | Karelj | https://commons.wikimedia.org/wiki/File:Drying_owen_1.jpg |
| freshb_060 | CC BY-SA 4.0 | Evaporation Expert | https://commons.wikimedia.org/wiki/File:2540EAP-B-L.jpg |

## Limits

- Freshness is proven against the local corpus snapshot at scout time (every image under `data/`+`reports/` and every JSON title/page/sha field), not against any future dataset version or external collection.
- Licenses read from Commons `extmetadata` at search time; no independent legal review. CC BY / CC BY-SA require attribution and share-alike compliance; CC0 / PD have fewer conditions. Thumbnails are local research copies, not for redistribution.
- Title-level screening is heuristic; visual review is a single light pass, not double annotation. Container/heat presence and image quality per item are not gold labels.
- Spill scenes were not targeted (no usable Commons spill category; search was busy); the set is container-heavy with a heat_source share. No claim that every image contains exactly one hazard.
- Pool is **untouched / not annotated**; do not treat any future model output on it as ground truth, and do not reuse it for tuning before the frozen pre-registered evaluation.
