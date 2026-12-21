# Fresh untouched test pool r806 — 60 open-license Wikimedia lab images

- Generated: 2026-12-21T00:02:29+08:00 (Asia/Shanghai); operator: `fresh-testset-r806` (resident data-license lane)
- Pool: `data/real_ehs_fresh_test_r801/` → `images/fresh_001.jpg … fresh_060.jpg` + `manifest.json`
- Status: **fresh candidate pool for bbox/risk testing — NOT annotated, no gold boxes, no risk labels, NOT yet a blind benchmark**
- Source of images: r801 scout staging (Wikimedia Commons API). No new network requests were made in r806; 76 already-staged candidates were integrity-checked, visually reviewed and finalised to 60.
- Do not use for training, threshold/weight tuning, prompt/model selection. Test-only until a separately pre-registered annotation + human confirmation wave is completed.

## 1. Counts

- **Final images: 60** (60 unique Commons files; 60 unique SHA256; 60 unique titles/pages; manifest `n=60`; all IDs sequential `fresh_001…fresh_060`)
- **Total size**: 18.52 MB (min 101308 B, median 289379 B, max 930098 B)
- **By license family**: CC BY-SA=30, CC BY=22, CC0=5, Public domain=3
- **By exact license**: CC BY-SA 4.0=19, CC BY 2.0=13, CC BY 4.0=7, CC BY-SA 3.0=7, CC0=5, CC BY-SA 2.0=3, Public domain=3, CC BY 1.0=1, CC BY 2.5=1, CC BY-SA 2.5=1
- **By query group**: container=52, heat_source=8  (heat group = q08 Bunsen burner, q09 hot plate, q10 heating mantle, q11 alcohol lamp; water-bath q12 is grouped under container)
- **By query**: reagent bottle=10; beaker laboratory=9; laboratory glassware=8; volumetric flask=8; chemistry laboratory bench=6; test tubes rack laboratory=6; Bunsen burner=4; water bath laboratory=3; alcohol lamp=2; fume hood chemicals=2; heating mantle=1; hot plate laboratory=1
- **Resolution (actual saved px)**: 56/60 are 1280 px wide; the other four are 800×600, 720×902, 1074×1366 and 1024×1570. All files are ≥ 800 px on the long side and ≥ 480 px on the short side. Images are JPEG as saved by the r801 downloader (non-JPEG sources were converted to RGB JPEG there).
- **Heat/container coverage**: 52 container-group images (benches, fume hood, reagent bottles, glassware, beakers, volumetric flasks, tube racks, lab technicians) + 8 heat_source-group images (4 Bunsen-burner scenes incl. 3 open flames, 1 magnetic hot-plate stirrer with beaker, 1 heating mantle, 2 alcohol-lamp flames), plus 3 water-bath images (q12) and a solvothermal hot-plate synthesis setup among the container group.

### License note (important)

The r801 scout script defined the open-license allow-list as **CC0 / Public domain / CC BY / CC BY-SA**, rejecting NC/ND and other licences (GFDL etc.). The staged pool was screened with that rule; r806 kept it. Result: **30 CC BY-SA + 30 non-SA (22 CC BY, 5 CC0, 3 Public domain)**; all are open licences, no NC/ND anywhere.

- If the intended definition is strictly *permissive-only* (CC0/PD/CC BY, no ShareAlike), then the **30 non-SA items are a ready subset** (all in this manifest; filter `license_family != "CC BY-SA"`). Reaching 60 without SA would require supplementing from the 364 unscreened-for-quality eligible candidates or new Commons queries; only ~10–15 of the unstaged non-SA candidates looked usable from titles (q9/q10/q11 unstaged results are mostly unrelated photos), so it was not done here to avoid degrading scene relevance. Flag to lead if SA must be excluded.
- CC BY / CC BY-SA items require attribution (artist + page + licence URL recorded per item), a licence link and change indication if redistributed; CC BY-SA additionally requires ShareAlike. Public-domain items: see the artist/page field for the Commons PD rationale; no independent legal review. Thumbnails are local research copies.

## 2. Files

| path | content |
| --- | --- |
| `data/real_ehs_fresh_test_r801/images/fresh_001.jpg … fresh_060.jpg` | 60 selected images (JPEG, verified on disk) |
| `data/real_ehs_fresh_test_r801/manifest.json` | authoritative manifest: `source`, `n=60`, counts, exclusion audit, notes, `items[]` |
| `data/real_ehs_fresh_test_r801/_scout/staging.json` + `staging/` | r801 intermediates: 76 staged candidates + per-item API metadata |
| `data/real_ehs_fresh_test_r801/_scout/exclusion_index.json` | r801 exclusion snapshot (built 2026-12-20T23:22:02+08:00) |
| `data/real_ehs_fresh_test_r801/_scout/exclusion_refresh_r806.json` | r806 re-scan metadata at finalize time |
| `data/real_ehs_fresh_test_r801/_scout/selection_r806.json` | selected indices ↔ sample_id + 16 excluded items with reasons |
| `data/real_ehs_fresh_test_r801/_scout/contact_sheets/selected_sheet_1..3.jpg` | visual-review contact sheets of the selected 60 (5×4 each) |
| `data/real_ehs_fresh_test_r801/_work/` | r806 working scripts (`finalize.py`, `verify_and_sheets.py`, `make_report.py`, `sheets.py`, …) and pre-selection review sheets |

`manifest.json` item fields: `sample_id, image, title, query, license, artist, page, sha256, bytes, width, height` (same 11 fields as heat2, same order) plus `license_family, license_url, query_group, original_width, original_height, description, other_queries, staging_index, staging_file` for provenance/audit. `image` is repo-relative; `width/height` are the actual saved pixels (bbox coordinate space); `original_width/original_height` come from Commons API.

## 3. Freshness / exclusion evidence

- **r806 re-scan at finalize time** (2026-12-20 ~23:58, 17.3 s): hashed **8383** image files under `data/` + `reports/` (own pool excluded) and scanned **4856** JSON files (**18** unreadable) for `sha256/sha256_hex/image_sha256`, Commons `title/file_title`, `page/page_url/descriptionurl/file_page`, and explicit image paths.
  → unique SHA256 **10758**, unique titles **2354**, unique page keys **2221**.
- **Result for the 60 selected**: 60/60 `sha256` absent; 60/60 normalized Commons title absent; 60/60 page URL absent; 60 unique SHAs; copy bytes identical to staging.
- Also absent from the earlier r801 snapshot (2026-12-20T23:22:02+08:00; 8369 images / 4772 JSON / 10744 unique SHA / 2354 titles / 2221 pages; includes required manifests r785 holdout, r785 bbox pilot, r786 expand56 merged boxes, r789 clean pool, r784 labshield_extra, r795 heat2 and 808 r789 wave batch files).
- Because SHA256 is checked on the exact 1024/1280-px thumbnail bytes, title/page exclusion covers the same Commons file at any other thumbnail size. Exclusion scope is the local corpus at finalize time, not any future version.
- Selection used only visual topic/scene judgement (one reviewer pass), **no model outputs, no annotations, no labels**.

## 4. Selection from the 76 staged candidates

- r801 screening (12 queries, 2 pages each): 956 unique titles returned → 440 eligible after licence/title/dimension screen (rejects: original_too_small=86, mime_not_bitmap_jpeg_png_webp=8, license_not_allowed=119, title_illustration_or_artifact=83, off_topic_title=16, extreme_aspect=1).
- r801 staged 76 (container 64, heat_source 12); all 76 passed r806 integrity checks (files present, SHA256 matches staging.json, no exclusion hits).
- r806 visually reviewed all 76 via 5×4 contact sheets; **kept 60**, dropped 16:

| staging # | staging_file | title | reason dropped |
| ---: | --- | --- | --- |
| 2 | q01_p61171406.jpg | File:Greek laboratory glassware.png | drawing/illustration of Greek glassware |
| 6 | q01_p52587527.jpg | File:LaboratoryGlassware.jpg | collage of four product shots (not a single real scene) |
| 21 | q03_p127644037.jpg | File:Thomas Edison's work bench in the Chemistry Lab at the time of his service in the Naval Consulting Board. (935a78a7cd504574ac4595e87773093e).jpg | historic B&W Edison work-bench photo |
| 25 | q03_p127503728.jpg | File:Alwin Mittash and Otto Hahn in a laboratory - DPLA - 9a04b5cb7282e8efa65c3c249dbacb08.jpg | historic B&W two-chemist photo (no clear container/heat subject) |
| 36 | q04_p729558.jpg | File:Volumetric flask.jpg | single volumetric flask against wall gradient (studio-like) |
| 37 | q04_p1135093.jpg | File:Volumetric flask hg.jpg | single volumetric flask on blue gradient (studio-like) |
| 41 | q05_p191334812.jpg | File:Test Tubes Beaker Evaporating Dish.jpg | line drawing of test tubes / mortar |
| 55 | q06_p18691874.jpg | File:Metal tube rack-laboratory 1.jpg | test-tube rack product shot on plain white background |
| 56 | q06_p18691875.jpg | File:Metal tube rack-laboratory 2.jpg | test-tube rack product shot on plain white background |
| 57 | q06_p18691990.jpg | File:Plastic tube rack-laboratory.jpg | plastic test-tube rack product shot on gradient |
| 58 | q06_p45212056.jpg | File:Plastic Test Tube Rack.JPG | plastic test-tube rack product shot on white background |
| 61 | q07_p203609782.jpg | File:VSCHT Building B Courtyard Technologies C.jpg | building courtyard — off-topic |
| 62 | q08_p7340436.jpg | File:Bunsen burner nozzle.jpg | Bunsen burner nozzle macro, no flame or lab scene |
| 65 | q08_p97256860.jpg | File:Old British cast iron and brass Bunsen burner (22748772582).jpg | old cast-iron burner standing on wood (object shot) |
| 66 | q08_p36376436.jpg | File:Negretti & Zambra; Catalogue. Bunsen burners. circa 1880 Wellcome M0018180.jpg | 1880 burner catalogue illustration — not a photo |
| 69 | q08_p118289347.jpg | File:Teclu Burner in museum.png | Teclu burner museum object |

- Kept candidates favour real lab scenes with containers and/or heat sources (benches, fume hood, reagent shelves, glassware sets, tube racks with technicians, flames, hot plate, mantle, water baths). A few labelled single reagent bottles and single beakers were kept as container examples. No item was chosen for its model score — no model was run on the pool.

## 5. Integrity checks (r806, after writing)

- `images/` contains exactly 60 files `fresh_001.jpg … fresh_060.jpg`; no extras.
- For all 60: recomputed SHA256 == manifest `sha256`; byte length == `bytes`; Pillow decoded size == `width×height`; `sample_id` sequential; `title/license/artist/page/query` non-empty; `page` is a `https://commons.wikimedia.org/wiki/File:...` URL.
- Manifest: `n=60`, `len(items)=60`, license counters consistent with the table below.
- Result: **0 errors**.

## 6. Next steps (annotation / use)

1. **Do not train/tune on this pool.** It is unlabelled and must stay untouched for evaluation; freeze `manifest.json` SHA before any use.
2. **Bbox annotation wave (separate owner, pre-registered protocol):** annotate hazard-relevant objects (containers/reagent bottles, heat sources/open flames, glassware, PPE, spills, etc.) in the actual 1280/1024-px coordinate space; use 3–5×4 contact sheets `_scout/contact_sheets/selected_sheet_*.jpg` for review; record annotator, date, tool/version, per-box label + provenance.
3. **Human confirmation:** overlay boxes, user/resident confirms each image (accept / edit / drop); only confirmed boxes become gold. Track drop rate and replace dropped items from the remaining 16 staging items or new scout wave if needed.
4. **Pre-register scoring** (IoU rule, label set, per-image inclusion, metric, handling of missing boxes) before looking at any model output on this pool; then run once, report raw + exclusions.
5. **License follow-up:** for external release of anything derived from this pool, attach artist/page/licence URL per item, mark CC BY-SA items (30) for ShareAlike, and do a separate licence audit (this note is provenance, not legal advice).
6. Optional cleanup: `_work/inspect*.py` etc. are scratch only; `_scout/` can be kept for audit. Nothing was committed.

## 7. All 60 items

| sample_id | query | license | dims | bytes | title |
| --- | --- | --- | --- | ---: | --- |
| fresh_001 | laboratory glassware | CC BY 2.0 | 1280x853 | 165835 | File:Radiochemistry Laboratory (02010663) (49836260338).jpg |
| fresh_002 | laboratory glassware | CC BY-SA 4.0 | 1280x853 | 146060 | File:Test tubes in rack.jpg |
| fresh_003 | laboratory glassware | Public domain | 1280x960 | 332262 | File:Finnish customs laboratory equipment.JPG |
| fresh_004 | laboratory glassware | CC BY 2.0 | 1280x862 | 300558 | File:Laboratory Glassware.jpg |
| fresh_005 | laboratory glassware | CC BY 4.0 | 1280x960 | 172546 | File:Laboratory glassware of WWTP Pechea, Romania.jpg |
| fresh_006 | laboratory glassware | CC BY-SA 4.0 | 1280x2214 | 547899 | File:Likens-Nickerson apparatus.jpg |
| fresh_007 | laboratory glassware | CC BY-SA 4.0 | 1280x2180 | 696741 | File:Vigreux column lab.jpg |
| fresh_008 | laboratory glassware | CC BY 2.0 | 800x600 | 136072 | File:Glassware (1393778254).jpg |
| fresh_009 | reagent bottle | CC BY-SA 4.0 | 1280x960 | 130695 | File:Equipments and Reagents used for the Blue Bottle Experiment.jpg |
| fresh_010 | reagent bottle | CC0 | 1280x1707 | 490679 | File:VSCHT Building B FPBT Lab No2 B.jpg |
| fresh_011 | reagent bottle | CC BY 2.0 | 1280x960 | 215424 | File:Preparing reagents (16537243877).jpg |
| fresh_012 | reagent bottle | CC BY-SA 4.0 | 1280x1792 | 279324 | File:Chempur reagents.jpg |
| fresh_013 | reagent bottle | CC BY-SA 4.0 | 1280x961 | 176783 | File:Bottle containing benzaldehyde.jpg |
| fresh_014 | reagent bottle | CC BY-SA 4.0 | 1280x1430 | 253895 | File:Bottle of decanoyl chloride.jpg |
| fresh_015 | reagent bottle | CC BY 4.0 | 1280x1088 | 230026 | File:Dinitrosalicylic acid reagent.jpg |
| fresh_016 | reagent bottle | CC BY 4.0 | 1280x2041 | 355215 | File:Uranyl nitrate reagent.jpg |
| fresh_017 | reagent bottle | CC BY 4.0 | 1280x1124 | 295638 | File:Uranyl acetate reagent.jpg |
| fresh_018 | reagent bottle | CC BY 4.0 | 1280x2243 | 336356 | File:Hydrobromic Acid reagent.jpg |
| fresh_019 | chemistry laboratory bench | CC BY-SA 3.0 | 1280x883 | 282211 | File:Chemistry laboratory.jpg |
| fresh_020 | chemistry laboratory bench | CC BY-SA 3.0 | 1280x1132 | 313047 | File:Chemistry laboratory3.jpg |
| fresh_021 | chemistry laboratory bench | CC BY 1.0 | 1280x960 | 258249 | File:Lab bench.jpg |
| fresh_022 | chemistry laboratory bench | CC BY-SA 2.0 | 1280x960 | 206842 | File:General Chemistry, Detail (3965123516).jpg |
| fresh_023 | chemistry laboratory bench | CC BY-SA 3.0 | 1280x844 | 310109 | File:Paillasse chimie.jpg |
| fresh_024 | chemistry laboratory bench | CC BY-SA 2.0 | 1280x960 | 235209 | File:Balance and Analysis Room (3964359533).jpg |
| fresh_025 | volumetric flask | CC BY-SA 4.0 | 1280x960 | 192346 | File:MUIC Lab Drying Rack 2.jpg |
| fresh_026 | volumetric flask | CC0 | 1280x1707 | 340164 | File:Laboratory apparatus 01.jpg |
| fresh_027 | volumetric flask | CC BY 4.0 | 1280x1285 | 354990 | File:Solution of CuSO4 in a volumetric flask and KMnO4 in his container.jpg |
| fresh_028 | volumetric flask | CC BY-SA 4.0 | 720x902 | 125900 | File:Solutions in lab.jpg |
| fresh_029 | volumetric flask | CC BY-SA 3.0 | 1280x853 | 280585 | File:Chemicals in the Environment.jpg |
| fresh_030 | volumetric flask | CC BY-SA 4.0 | 1280x1707 | 323638 | File:Beautiful of Chemistry.jpg |
| fresh_031 | volumetric flask | Public domain | 1280x960 | 216195 | File:Aqua regia in Davenport Laboratories.jpg |
| fresh_032 | volumetric flask | CC BY-SA 2.5 | 1280x848 | 272338 | File:Volumetric flasks.jpg |
| fresh_033 | beaker laboratory | CC BY 2.0 | 1280x853 | 140121 | File:Radiochemistry Laboratory (02010664) (49836803596).jpg |
| fresh_034 | beaker laboratory | CC0 | 1280x1707 | 345469 | File:A laboratory apparatus 13.jpg |
| fresh_035 | beaker laboratory | CC BY-SA 4.0 | 1280x1707 | 495036 | File:A laboratory beaker.jpg |
| fresh_036 | beaker laboratory | CC BY-SA 4.0 | 1280x1707 | 477303 | File:A laboratory beaker 1.jpg |
| fresh_037 | beaker laboratory | CC BY 2.0 | 1280x853 | 101308 | File:Graduated Cylinders and Beaker filled with Chemical Compounds.jpg |
| fresh_038 | beaker laboratory | CC BY 2.5 | 1074x1366 | 260170 | File:Laboratory beaker.jpg |
| fresh_039 | beaker laboratory | CC BY-SA 2.0 | 1280x1280 | 322617 | File:Beaker with chemicals.jpg |
| fresh_040 | beaker laboratory | CC BY-SA 3.0 | 1280x1925 | 617939 | File:Bottles and beakers cabinet in MPI-CBG.jpg |
| fresh_041 | beaker laboratory | CC BY-SA 4.0 | 1280x1707 | 347823 | File:Cylinder vs Beaker.jpg |
| fresh_042 | test tubes rack laboratory | CC0 | 1280x1707 | 374662 | File:A laboratory apparatus for holding test tubes.jpg |
| fresh_043 | test tubes rack laboratory | Public domain | 1280x1912 | 363676 | File:U.S. Air Force Staff Sgt. Thomas C. Sullivan Jr., a laboratory technician assigned to the 319th Medical Support Squadron, places a medical sample into a test tube rack at the medical laboratory on Grand Forks 130522-F-JB669-061.jpg |
| fresh_044 | test tubes rack laboratory | CC BY 2.0 | 1280x1918 | 246714 | File:Close-up of a lab technitian putting a test tube with ink and water solution on a rack.jpg |
| fresh_045 | test tubes rack laboratory | CC BY 2.0 | 1280x1918 | 227751 | File:Top view of a lab technitian putting a test tube with ink and water solution on a rack.jpg |
| fresh_046 | test tubes rack laboratory | CC BY 2.0 | 1280x1918 | 258266 | File:Close-up of a test tube rack in front of a chemistry book with microscope in a blurry background.jpg |
| fresh_047 | test tubes rack laboratory | CC BY 2.0 | 1280x1918 | 362401 | File:Lab technitian putting a test tube on the rack.jpg |
| fresh_048 | fume hood chemicals | CC BY 4.0 | 1280x853 | 221054 | File:Lab view.jpg |
| fresh_049 | fume hood chemicals | CC0 | 1280x1707 | 495032 | File:Lanthanide nanoparticle solvothermal synthesis apparatus.png |
| fresh_050 | Bunsen burner | CC BY-SA 4.0 | 1280x960 | 136833 | File:MUIC Bunsen burner.jpg |
| fresh_051 | Bunsen burner | CC BY 2.0 | 1280x1926 | 314698 | File:Kingsway School - Science - Bunsen Burner (5703402489).jpg |
| fresh_052 | Bunsen burner | CC BY 2.0 | 1280x1707 | 417018 | File:Precision scientific three jet Bunsen beside fisher meker burner (25946684413).jpg |
| fresh_053 | Bunsen burner | CC BY 2.0 | 1280x1707 | 323671 | File:GERMAN BUNSEN (6131554051).jpg |
| fresh_054 | hot plate laboratory | CC BY-SA 3.0 | 1280x1707 | 289379 | File:Magnetic Stirrer.JPG |
| fresh_055 | heating mantle | CC BY-SA 4.0 | 1280x576 | 185017 | File:5litre heating mantle.jpg |
| fresh_056 | alcohol lamp | CC BY-SA 4.0 | 1280x1920 | 434377 | File:Пирохимическая реакция на катион Ca2+.JPG |
| fresh_057 | alcohol lamp | CC BY-SA 4.0 | 1280x1920 | 411061 | File:Пирохимическая реакция на катион Na+.JPG |
| fresh_058 | water bath laboratory | CC BY-SA 3.0 | 1024x1570 | 930098 | File:Extraktion1b.jpg |
| fresh_059 | water bath laboratory | CC BY-SA 4.0 | 1280x960 | 246428 | File:வாட்டர் பாத்.jpg |
| fresh_060 | water bath laboratory | CC BY-SA 4.0 | 1280x857 | 195283 | File:Wiki21039739.jpg |

## 8. Limits

- Freshness is relative to the local `data/`+`reports/` corpus snapshot at 2026-12-20 ~23:58 (+08:00), not a global uniqueness guarantee against external collections.
- Licence metadata is as returned by Commons `extmetadata` at scout time (2026-12-20 23:2x–23:35); not independently verified against the live file page at finalize time.
- Visual review was one light pass on thumbnails; some kept items are still object/product-like (single reagent bottles, single beakers, a rack on plain background). Heat scenes are relatively few (8 in heat_source group; 3 water baths and 1 solvothermal hot-plate setup in container group).
- **No annotations yet.** Do not present this pool as a labelled/gold/blind test set until the annotation + human confirmation in §6 is done.
