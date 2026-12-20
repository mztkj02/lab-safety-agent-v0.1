# r775-B 外部采集报告：活性热源 + 真实教学实验室动手场景（Wikimedia Commons 开放许可候选）

- **任务**：task-196（ext-scout-heat-r775）；生成时间：2026-12-20T13:26:17+08:00（Asia/Shanghai）
- **状态**：candidates only，待 Kimi 视觉复核 + 多模型共识；**不是 gold、不是验收、未打风险标签**。
- **交付量**：manifest **50** 张（目标 35–50 张真实照片）；其中 `image_kind=real_photo` **50** 张 → **达到 35–50 真实照片目标**
- **image_kind**：real_photo=50
- **类别**：A_active_heat=31, B_teaching_scene=19
- **许可族**：CC0=4, CC BY-SA=25, CC BY=14, Public domain=7
- **实际许可**：CC BY-SA 4.0=23, CC BY 2.0=9, Public domain=7, CC BY 4.0=4, CC0=4, CC BY-SA 3.0=2, CC BY 2.5=1

## 1. 检索与采集（真实证据）

- API：`https://commons.wikimedia.org/w/api.php`；`generator=search`, `gsrnamespace=6`, `gsrlimit=50`, `iiprop=url|size|mime|extmetadata`, `iiurlwidth=1024`；带学术研究用 User-Agent。
- 节流：API 请求最小间隔 2.0s + 下载间隔 1.2s；遇到 HTTP 429 / 5xx / JSON `cirrussearch-too-busy-error` 时按 [5, 8, 12, 16, 22, 30, 40, 50, 60, 60, 60, 60] 秒退避重试（带抖动）。
- 查询：primary 15 条（题面原样）成功 15/15；补充同主题 17 条成功 16/17；合计成功 31/32。
- 返回页数合计 1491；API 重试事件：cirrussearch-too-busy 49 次、HTTP 429 7 次、其他 1 次；发生重试的查询 21 条。
- 搜索原始命中常见大量 PDF/书页/DPLA/插画（mime 非 bitmap 被筛掉）；q15 仅 9 条返回。补充查询仅用于补足稀疏轴（lit Bunsen、reflux、flame test、alcohol/spirit burner、student hands-on/PPE），主/补在表中分列；q31 失败原因 urlparamnormal 见限制。

## 2. 按 query 计数

| qidx | 类型 | 类别 | query | API状态 | 返回页 | 尝试 | 筛后合格 | 预览下载 | 最终交付 |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| 1 | primary | A_active_heat | Bunsen burner laboratory | ok | 50 | 3 | 18 | 14 | 4 |
| 2 | primary | A_active_heat | lit Bunsen burner | ok | 50 | 1 | 0 | 0 | 0 |
| 3 | primary | A_active_heat | hot plate laboratory | ok | 50 | 2 | 8 | 7 | 2 |
| 4 | primary | A_active_heat | heating mantle laboratory | ok | 50 | 1 | 11 | 8 | 4 |
| 5 | primary | A_active_heat | alcohol lamp laboratory | ok | 50 | 5 | 2 | 2 | 2 |
| 6 | primary | A_active_heat | spirit burner laboratory | ok | 50 | 2 | 1 | 1 | 0 |
| 7 | primary | A_active_heat | reflux apparatus laboratory | ok | 50 | 1 | 1 | 1 | 1 |
| 8 | primary | A_active_heat | distillation apparatus laboratory | ok | 50 | 2 | 20 | 11 | 4 |
| 9 | primary | A_active_heat | water bath laboratory | ok | 50 | 1 | 14 | 9 | 3 |
| 10 | primary | A_active_heat | flame test laboratory | ok | 50 | 7 | 4 | 4 | 1 |
| 11 | primary | B_teaching_scene | chemistry laboratory students | ok | 50 | 1 | 11 | 9 | 4 |
| 12 | primary | B_teaching_scene | teaching laboratory students | ok | 50 | 1 | 0 | 0 | 0 |
| 13 | primary | B_teaching_scene | students pipetting laboratory | ok | 50 | 3 | 1 | 1 | 1 |
| 14 | primary | B_teaching_scene | undergraduate chemistry lab | ok | 50 | 5 | 25 | 12 | 4 |
| 15 | primary | B_teaching_scene | lab coat safety goggles gloves students laboratory | ok | 9 | 3 | 0 | 0 | 0 |
| 16 | supp | A_active_heat | Bunsen burner flame | ok | 50 | 1 | 14 | 5 | 2 |
| 17 | supp | A_active_heat | Bunsen burner heating flask | ok | 50 | 6 | 0 | 0 | 0 |
| 18 | supp | A_active_heat | reflux apparatus | ok | 50 | 4 | 4 | 4 | 1 |
| 19 | supp | A_active_heat | reflux condenser laboratory | ok | 50 | 1 | 1 | 1 | 0 |
| 20 | supp | A_active_heat | flame test chemistry | ok | 50 | 2 | 22 | 8 | 5 |
| 21 | supp | A_active_heat | alcohol lamp | ok | 50 | 7 | 20 | 6 | 2 |
| 22 | supp | A_active_heat | spirit burner | ok | 50 | 3 | 26 | 0 | 0 |
| 23 | supp | B_teaching_scene | chemistry students experiment | ok | 50 | 1 | 4 | 4 | 2 |
| 24 | supp | B_teaching_scene | high school chemistry laboratory students | ok | 50 | 3 | 1 | 1 | 0 |
| 25 | supp | B_teaching_scene | students pipetting | ok | 50 | 1 | 3 | 3 | 1 |
| 26 | supp | B_teaching_scene | chemistry students safety goggles | ok | 32 | 5 | 0 | 0 | 0 |
| 27 | supp | B_teaching_scene | students in laboratory coats | ok | 50 | 2 | 4 | 4 | 1 |
| 28 | supp | B_teaching_scene | undergraduate chemistry laboratory | ok | 50 | 1 | 1 | 1 | 0 |
| 29 | supp | B_teaching_scene | university chemistry lab students | ok | 50 | 3 | 13 | 8 | 2 |
| 30 | supp | B_teaching_scene | science laboratory students | ok | 50 | 5 | 7 | 7 | 4 |
| 31 | supp | B_teaching_scene | lab coat safety goggles | failed | 0 | 3 | 0 | 0 | 0 |
| 32 | supp | B_teaching_scene | students chemistry laboratory practical | ok | 50 | 2 | 0 | 0 | 0 |

## 3. 许可 / 类别 / 主题 / 图像类型

- **许可（manifest）**：CC BY-SA 4.0: 23；CC BY 2.0: 9；Public domain: 7；CC BY 4.0: 4；CC0: 4；CC BY-SA 3.0: 2；CC BY 2.5: 1
- **类别（manifest）**：A_active_heat: 31；B_teaching_scene: 19
- **topic（manifest）**：chem_lab_students: 6；flame_test: 6；undergrad_chem: 6；alcohol_lamp: 4；bunsen_burner: 4；distillation: 4；heating_mantle: 4；teaching_lab: 4；water_bath: 3；hot_plate: 2；lit_bunsen: 2；reflux_apparatus: 2；students_pipetting: 2；ppe_students: 1
- **image_kind（manifest）**：real_photo: 50
- 接受的许可族仅 CC0 / Public domain / CC BY / CC BY-SA；NC、ND、unknown、No restrictions、FAL、缺失许可一律拒绝。

## 4. 去重（sha256 + 同源）

- 基线：`data/` 下（排除 `data/real_ehs_expansion_r775`）现有图像 **16130** 个文件、去重后 **6703** 个 sha256；另纳入 r766 manifest.json + r772/r773/r774 holdout manifest.json 及 CSV 的 sha256 值；基线唯一 sha256 合计 **6703**。
- 跳过重复：**同源 title/page 匹配现有池 19 条**（旧池缩略图 500px、本池 1024px 级，字节 sha256 不同，必须同源去重）；**字节级 sha256 重复 0 条**（含池内重复）。
- 去重明细见 `duplicates.csv`（字段 dup_kind / matched_source / sha256）；筛选拒绝见 `rejected.csv`；下载失败见 `failed_downloads.json`。
- 同源跳过示例：File:Mechero Bunsen.jpg；File:Tube condenser.png；File:Bunsen Burner Heating Various Materials.jpg；File:Bunsen Burner Heating Test Tubes.jpg；File:Bunsen burner 1.jpg；File:Bunsen Burner Heating Porcelain Dish.jpg；File:Bunsen Burner Heating Liquid in Beaker.jpg；File:Bunsen Burner Heating Evaporating Dish.jpg；File:Bunsen Burner Heating Beaker with Watchglass.jpg；File:Bunsen Burner Heating Beaker with Thermometer.jpg；File:Bunsen Burner Wire Spheres Evaporating Dish.jpg；File:Bunsen Burner Heating Test Tube and Titration.jpg

## 5. 筛选 / 预览 / 视觉复核

- 全部查询去重后唯一 Commons 文件 **1161** 个；预筛后合格候选 **236** 个；从合格候选中下载预览缩略图 **131** 张（per-query 配额截断，未预览的仍保留在 `screening.json` 的 eligible 里可供后续扩展）。
- 预筛拒绝原因（前筛，含重复计数）：mime_not_bitmap_photo: 698；title_illustration_or_archival: 100；too_small: 48；off_topic_title: 32；license_not_allowed: 28。
- 视觉复核：对 **131** 张预览做了一次 contact sheet 人工目检（reviewer: ext-scout-heat-r775 (contact-sheet visual pass by DeepSeek agent)；method: Manual inspection of 131 preview thumbnails on 11 contact sheets (review_sheets/sheet_01..11.jpg); one provisional pass, not Kimi and not multi-model consensus.）；reviewed=131, kept=50, rejected=81；保留中 image_kind=real_photo=50。
- 目检淘汰分类（非配额）：selection_trim=32；off_topic_or_not_relevant=22；product=11；illustration=10；near_duplicate=6。其中 product/illustration 被单独标记并在 `rejected.csv` / `visual_review.csv` 记录，不进入 manifest。
- 被排除的 product/illustration 示例：P009 Bunsenbrenner (10).jpg（isolated Bunsen burner on white, c）；P016 Hot plate.jpg（studio hot plate product shot）；P017 Hot plate with magnetic stirrer 01.jpg（hotplate stirrers and pipette stan）；P021 Hot plate2.jpg（Stuart hot plate on white product ）；P032 Laboratory spirit lamp.jpg（isolated laboratory spirit lamp wi）；P039 Distillation.JPG（isolated glass distillation appara）；P041 Distillation apparatus.jpg（isolated glass distillation bridge）；P047 Digital laboratory water bath.jpg（digital water bath studio product ）；P001 SimplifieradBunsenbrännare.png（labelled schematic diagram of Buns）；P002 Bunsen Burner Thistle Funnel Boiling Flask （historical line drawing on aged pa）
- 近重复/次优帧示例：P042 Distillation setup 2.JPG；P063 Students in a chemistry class conductin；P069 Turner Lab, Chemistry Department (87893；P071 Turner Lab, Chemistry Department (87892；P072 Turner Lab, Chemistry Department (87893；P074 Turner Lab, Chemistry Department (87826
- 预览/复核拒绝原因（含目检淘汰与配额）：mime_not_bitmap_photo: 698；title_illustration_or_archival: 100；too_small: 48；off_topic_title: 32；visual_review_reject:selection_trim: 32；license_not_allowed: 28；visual_review_reject:off_topic_or_not_relevant: 22；source_duplicate_existing_pool: 19；visual_review_reject:product: 11；visual_review_reject:illustration: 10；visual_review_reject:near_duplicate: 6。
- 下载失败 0 条。
- 目检记录：131 preview thumbnails reviewed on 11 contact sheets; 50 kept as provisional candidates (all image_kind=real_photo), 81 rejected.；Rejected 49 at first visual pass: 11 product/studio shots, 10 illustrations/diagrams/archival plates, 6 near-duplicates/suboptimal repeats, 22 off-topic/not-hands-on (e.g. clothespin, museum display, building exterior, empty rooms, outdoor/field or document still life).；A further 32 real photos were trimmed only to respect the 50-item cap and keep A/B balance (31 active-heat vs 19 teaching-scene items); they remain real photos in preview_index/staging and are listed as selection_trim in rejected.csv.；Final 50: 31 A_active_heat (active flames, hot plate, heating mantle, reflux, distillation, water bath, flame tests, alcohol/spirit lamp) and 19 B_teaching_scene (modern and historical real lab/student hands-on/PPE photos).；Several PD titles such as the Bunsen Burner Heating ... series are historical line drawings, not photos; water-bath studio shots and isolated burners were classified product and excluded.；Historical real photos of teaching/flame demos are kept as real_photo where they are genuine photographs; Kimi/consensus may decide to drop archival items.

## 6. 交付物

- 脚本（可复现）：`scripts/scout_expansion_r775_heat.py`
- 清单 CSV：`data/real_ehs_expansion_r775/heat/manifest.csv`
- 清单 JSON：`data/real_ehs_expansion_r775/heat/manifest.json`
- 图片目录：`data/real_ehs_expansion_r775/heat/images/ （extheat_001…）`
- 去重明细：`data/real_ehs_expansion_r775/heat/duplicates.csv`
- 拒绝明细：`data/real_ehs_expansion_r775/heat/rejected.csv`
- 下载失败：`data/real_ehs_expansion_r775/heat/failed_downloads.json`
- 预览索引：`data/real_ehs_expansion_r775/heat/preview_index.json`
- 目检判定：`data/real_ehs_expansion_r775/heat/visual_review.json`
- 目检判定 CSV：`data/real_ehs_expansion_r775/heat/visual_review.csv`
- 筛后全量候选：`data/real_ehs_expansion_r775/heat/screening.json`
- 基线哈希：`data/real_ehs_expansion_r775/heat/baseline_hashes.json`
- 搜索缓存：`data/real_ehs_expansion_r775/heat/search_cache/`
- contact sheets：`data/real_ehs_expansion_r775/heat/review_sheets/`
- 本报告 JSON：`reports/fusion/real_ehs_expansion_r775_heat.json`

## 7. 限制（必须读）

- 候选（candidates）而非金标：没有风险标签，未经 Kimi 视觉复核与多模型共识，不构成验收，不可当训练金标/独立测试集。
- image_kind 由 scout 对 contact sheet 的一次轻量人工目检给出（provisional），可能存在误判；risk_hint_from_title 仅是标题关键词提示，不是视觉事实。
- 部分热源候选是仪器/装置特写而非‘起火/加热中’的动作场景；是否属于‘活性热源’需 Kimi/共识按统一标准判定。
- 补充了同主题检索（见 supplementary_queries）；primary 15 条查询已按原样执行，但 lit Bunsen burner、reflux apparatus laboratory、flame test laboratory、alcohol lamp laboratory、spirit burner laboratory 原始命中大量 PDF/插画/无关物，有效真实照片主要来自补充检索与少数主查询。
- 去重同时做 sha256（字节级，对全部 data/ 现有图像 + r766 manifest + r772-774 holdout manifest）与同源 title/page 去重：旧池缩略图多为 500px、本池为 1024px 级缩略图，字节哈希无法捕获同源不同分辨率，故同源命中也计为 dup 并记录。
- 下载的是 Wikimedia 1024px 级缩略图（API 返回的 thumburl，部分桶为 1280px），不是原图；本地保留仅作内部候选审查，不得公开再分发原图，使用须逐项遵守署名/许可。
- 所有候选仅 CC0 / Public domain / CC BY / CC BY-SA；已拒绝 NC/ND/unknown/No restrictions/FAL 等。许可信息取自 Commons extmetadata，未逐项打开许可模板核验，正式使用前需复核。
- 未做 CLIP/去重感知哈希或内容重复近邻检测；同源去重以 title/page 精确匹配现有池 manifest/metadata。
- 补充查询 q31 `lab coat safety goggles` 一次失败（API 错误 urlparamnormal，重试 3 次后放弃）；15/15 主查询与其余 16/17 补充查询成功，该失败不影响交付量。
- `risk_hint_from_title` 对标题未含热源关键词的候选（如 A lab apparatus、Wiki2103975 等）会写 no explicit cue；这是字段命名所限（只读标题），不代表图像无热源，最终以 Kimi 视觉证据为准。

## 8. 下一步建议

- 先由 Kimi 对 `manifest.csv` 的 35–50 张逐张做视觉筛查（核实是否真是 laboratory / active heat / teaching hands-on scene，以及标题风险提示是否成立），记录 evidence；再由多模型共识决定去留与风险类型。
- 若需扩量，`screening.json` 里还有未预览的合格候选（特别是补充查询命中）；可调高 `PREVIEW_CAPS` 重跑 `--stage download` 后继续目检。
- 正式发布任何图片前逐项核对 Commons 页面许可、署名（author）与许可 URL；不发布原图。
