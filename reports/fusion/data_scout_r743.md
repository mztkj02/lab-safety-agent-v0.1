# data_scout_r743 — 本地对象框盘点 + 开放数据/权重轻量侦察（task-77）

- 日期：2026-12-19（Asia/Shanghai）
- 执行：teammate `data-scout-r743`（provider commandcode）
- 范围：只读本地盘点 + 轻量网络侦察（元数据/HEAD/小样本，不做 LLM/API 内容调用、不训练、不改 default、不碰 `blind_v1/v2`、不 git commit/push）
- 写入：仅 `reports/fusion/data_scout_r743.md`、`reports/fusion/data_scout_r743.json`（结构化同内容）+ `D:\XHHinfo\tmp\datascout_r743\*`（脚本/原始统计/1 个小权重试样）
- 声明：本报告不含任何验收/性能主张；mAP 等均为本地已有报告或上游 README 的记录，不构成本项目验收。

---

## 0. 结论速览（给 Lead）

1. **`lab_items_yolo.pt` 的 90 类训练数据不在项目仓内，但找到在 `D:\XHHinfo\datasets\lab-yolo\unified_v*`**。`models/lab_items_yolo.pt` 与 `D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v3\weights\best.pt` 逐字节相同（同 SHA256 前缀 `6E192BCFF74B2AF0`，219,953,263 B）。其 `lab_items_yolo.data.yaml`/`meta.json` 指向 `unified_v3_balanced`（**该目录已不在盘上**）；父集 `unified_v3`（90 类、17,425 标签/37,513 框）在盘，`D:\XHHinfo\datasets\lab-yolo\notes\balance_dataset.log` + `scripts\balance_dataset.py`（seed 42，`--min-instances 50 --vessel-max 3000`；train 13,044/val 3,098/test 1,074）记录了它如何从 `unified_v3` 构建，可重建（未执行）。
2. **热源是真正缺口**。最新可用的 `unified_v13_clean_weak2`（90 类，8,346/2,161/933 图，23,166 框）里 **heat_core（8 个可见热源类）仅 260 框 / 195 图**；其中 `alcohol_lamp` 218 框（84%），其余 7 类合计 **42 框 / 42 图**：`bunsen_burner` 2、`heating_mantle` 12、`hot_plate` 14、`muffle_furnace` 10、`oven` 2、`water_bath` 1、`vacuum_oven` 1。**没有 `flame` 类**。v3 的 heat_core=442 框/377 图（alcohol_lamp 406），v10=185/134，v11=254/189。
3. **现有 `data/augmentation_candidates` 不是热源增广**：520 个候选（2,424 框）中 review.csv 判定 accept 356 图/1,876 框（23 类）、reject 164 图/548 框；通过的几乎全是容器类（volumetric_flask 449、conical_flask 214、beaker 168、narrow_mouth_bottle 164、spatula 141…），**热源只有 alcohol_lamp 1 框**，无 heating_mantle/hot_plate/bunsen_burner/muffle_furnace/oven。热源增广需新做。
4. **容器不是数量问题**：v13 容器族（36 个瓶/瓶皿/量筒/漏斗/tube/vessel 及辅助托架类）共 21,233 框；去掉泛类 `vessel`（8,730 框，占 total 37.7%）后仍有 12,503 框；`bottle_expert_v1`（8 类/1,679 框）、`glassware_expert_v2`（23 类/9,709 框）也都在盘。4 天重点应是**真实 EHS 域容器框 / 标签质量 / 难例**，而非继续堆玻璃器皿。
5. **ChemEq25 已在 90 类族内但被 v13 清洗掉大部分**（图片带 `base_chemeq_` 前缀）：`unified_v3` 含 3,138 张 ChemEq25 train 图/4,675 框；`unified_v13_clean_weak2` 只留 1,146 张/1,620 框 → **v13 丢弃 1,992 张 train 图 / 3,055 框**。其中可回加最直接的热源收益：`alcohol_lamp` **+133 框**（ChemEq25 train 162 框 vs v13 保留 27 框）；容器类被丢：conical_flask +211、round_bottom_flask +174、test_tube +104、beaker +104、reagent_bottle +126、separatory_funnel +122、pipette +111 等。**零下载、零转换、CC BY 4.0**；回加前需抽查 v13 当初清洗掉它们的质量原因。
6. **PPE 也弱**：v13 的 gloves/goggles/lab_coat/face_shield/respirator 合计 199 框/130 图（goggles 46、gloves 44、lab_coat 75、face_shield 10、respirator 24）；v10（含 ChemistEye 300）有 671 框/566 图。
7. **spill / food 没有可用对象框**：本地 `data/detect/labels` 仅有 spill 35 框（bunsen burner 630、heating mantle 89，但**图已不在仓**且是未校验预标）；90 类里无 spill/food。轻量检索未找到实验室化学泄漏框数据集（Roboflow `spill_detection` 是 Water/Person/Fall，泳池/落水域）；无食物框数据集。web 风险标签里 `food_or_drink` 6 图仅图像级标签。
8. **免登录可直接下载的外部选项**（已用 HF/Zenodo API、HEAD/GET 核实）：
   - **ISFire-4**（Zenodo 23597694，**CC BY 4.0**，157.4 MB 单 zip，7,370 图/11,010 框，4 类：black smoke、blue fire、white-gray smoke、yellow-orange fire，YOLO）——热源专项最对口的“可见火焰”新类。
   - **Fire & Smoke Dataset**（Zenodo 22877126，CC BY 4.0，2.38 GB/85 文件，39,542 图/69,473 框，fire/smoke）——大而通用，备选。
   - **Vertex-Test/FireSmokeDataset**（HF，Apache-2.0，~1.1 GB，fire/smoke YOLO）；**YingjieCheng/FireSmokeDetDatasets**（Apache-2.0，2.25 GB zip，备选）。
   - **HB1204/PPE_Detection**（HF，**CC BY 4.0**，256 MB，3,089 图/3,089 标签，11 类：Gloves、Goggles、NO-Gloves、NO-Goggles、Person、Safety Vest…，工地域）——PPE 可选增广。
   - **FlyingFrog/LabPics**（HF，**CC0-1.0**，7.17 GB：Chemistry 3.92 GB/6,000 图、V1 2.96 GB/3,000 图、Medical 0.28 GB；是 **instance segmentation maps 非 YOLO 框**，需掩码→框转换；本地 LabPics Medical 并入 v11 的既有结果是负面的 → 低优先级/拉伸项）。
   - **火焰权重**：`rabahdev/fire-smoke-yolov8n`（**AGPL-3.0**，6,229,802 B，已下到 tmp 并验证 `{0:smoke,1:fire}`，D-Fire 微调，README mAP50 0.754）——仅内部试探。微试：45 张 `real_ehs_curated` 有 6 张出现 smoke/fire ≥0.25；21 张 `real_ehs_upc_2025` 有 3 张出现 fire（03_clutter 0.75、14_messy_desk 0.513、19_bottle_no_label 0.595），无 GT、疑似误报 → **零样本不可靠，不可直接用作默认**。
   - `TommyNgx/YOLOv10-Fire-and-Smoke-Detection`（Apache-2.0，64.1 MB）**gated**：hf-mirror 返回 403 “Access … is restricted … ask for access” → blocked。`mfranzon`/`Namdoji` 可下但 AGPL-3.0；`leeyunjai`/`touati-kamel` 无许可声明。
9. **Roboflow Universe 有高价值候选但本环境全被挡**：页面/`dataset/1`/下载 URL 都是 **403 Cloudflare**（“正在进行安全验证”），`api.roboflow.com/.../download` **401**；新开浏览器标签也只到“请验证您是真人”即停止（未绕验证、未注册/未用 key）。搜索索引显示的候选（**仅搜索摘要，未在页面二次核验**）：`school-cresr/chem-apparatus` 1,356 图 CC BY 4.0（含 Beaker、Bunsen Burner、Dropper、Forceps、Funnel…）；`trupti-satpute/glassware_detection` 434 图 CC BY 4.0（bottle/beaker/burette/conical flask/round bottom flask）；`paridhi/distillation-3` 100 图 CC BY 4.0（含 bunsen burner）；`project-whltk/ppe-saftey` 598 图 CC BY 4.0（Mask/Goggles/Full lab coat）；`data-science-c65ce/ppe-detection-psfbf` 11 类实验室 PPE CC BY 4.0。**需用户/有账号同事导出 YOLOv8 zip 才可用；本报告只落“可见元数据”。**
10. **零样本热源路线本地已基本证伪**（既有报告，不是本轮新试验）：`a3_openvocab_heat_lowconf_sweep.md` YOLO-World l 全图 1/10 TP（tiles2x2 2/10，0/35 零热源图 FP）；`a3_heat_tiled_existing_models_probe.md` lab_items/chemeq25 2×2 切块 0/10；`heat_lowconf_vlm_verifier_pilot.md` 11 候选 VLM 裁决 0 true/6 false/5 unclear。**4 天不应把预算押在零样本上；以回加/过采样/新框+火焰数据微调为主。**

---

## 1. 本地对象框盘点（a）

统计口径：递归扫描各 `labels` 目录的 `.txt`，按 YOLO 行 `class x y w h` 计数；框数=数字行数（`chemeq25` 原始包含 170 条 notes 所说的非标准/分割风格记录，见 `D:\XHHinfo\datasets\lab-yolo\notes\chemeq25_cald.md`；其余集未另做合法性过滤，可能含极少量异常行）。脚本：`D:\XHHinfo\tmp\datascout_r743\inventory.py`，原始统计 `inventory_raw.json`。

### 1.1 项目仓 `D:\XHHinfo\projects\lab-safety-agent-v0.1\data\` 下有框数据

| 数据集 / 路径 | 类别 | 标签文件（train/val/test） | 框数 | 许可线索 / 状态 |
|---|---:|---:|---:|---|
| `data/chemeq25/extracted/ChemEq25 (...)/ChemEq25` | 25 | 3,220 / 920 / 459 = **4,599** | **6,960**（含 170 非标准行；标准框 6,790） | **CC BY 4.0**（data.yaml；Roboflow `dip-project-cktfe/chemistry-lab-apparatus-detn` v8；Mendeley DOI 10.17632/zptphkynt6.5）；原始版 |
| `data/chemeq25_v3_clean` | 25 | 3,179 / 893 / 445 = **4,517** | **6,878** | CC BY 4.0 (derived)；**推荐用这版**；`Spirit_Lamp` **242 框/242 图**（train 162 框）；容器类约 4,628 框 |
| `data/chemeq25_v3_clean_test_nodup` | 25 | test 396 | **607** | CC BY 4.0 (derived)；近重复剔净 test；`Spirit_Lamp` 19 框/19 图；**只作评估/sanity，不当训练集** |
| `data/chemeq25_clean` | 25 | 4,517（4,442 个空文件） | **77** | ⚠ **坏集**：Metadata 匹配失败，基本全空 → 不要用；`build_chemeq25_clean.py` 的中间产物，已被 v3_clean 修复取代 |
| `data/augmentation_candidates` | 90 模式 / 23 类有框 | 520 候选 | 原始 2,424 → **accept 356 图 / 1,876 框**；reject 164 图 / 548 框 | 由 `unified_v3_balanced` train 图做光度/几何增广；`review.csv` 有逐条人工（augmentation-review）accept/reject；**容器弱类为主，热源仅 1 个 alcohol_lamp 框** |
| `data/targeted_candidates/prelabels*` | 90 模式 | 5 套：130 / 300 / 98 / 188 / 130 | 51 / 422 / 113 / 574 / 117 | 候选池 412 图（387 jpg+24 png+1 webp）；**伪标/预标，未验证，不能当 GT**；`prelabels_ds_review_v2` 含 heating_mantle 14、hot_plate 9、lab_coat 74、goggles 35、gloves 42 等（见 JSON） |
| `data/detect/labels` | 10（legacy） | 555 | **2,182** | **图已不在仓**（package_project 跳过 `data/detect/images`）；legacy 自动预标未校验。类别框数：person 367、goggles 66、gloves 138、lab coat 172、reagent bottle 414、beaker 1、flask 270、**bunsen burner 630**、**heating mantle 89**、**spill 35** → 不能直接用，除非找回原图+重新审核 |

> `augmentation_candidates` 通过集里容器类分布：volumetric_flask 449、conical_flask 214、beaker 168、narrow_mouth_bottle 164、spatula 141、screw_top_glass_bottle 92、centrifuge_tube 88、sand_core_funnel 84、round_bottom_flask 68、filter_flask 62、wide_mouth_bottle 59、pear_shaped_separatory_funnel 51…；热源类只有 alcohol_lamp 1；无任何 hot_plate/heating_mantle/bunsen/muffle/oven。

### 1.2 找到的 90 类训练数据：`D:\XHHinfo\datasets\lab-yolo\`（项目仓外）

`models/lab_items_yolo.pt`（219,953,263 B） = `runs\lab_yolo26m_v3\weights\best.pt`（SHA256 相同）。`models/lab_items_yolo.data.yaml` 的 90 个类名 = `unified_v13_clean_weak2/data.yaml` 的 90 个类（完全一致）。关键文件：`runs\lab_yolo26m_v3\args.yaml`（`data: unified_v3_balanced/data.yaml`, 80 epochs, imgsz 640）；`notes\balance_dataset.log`（class_counts/train_images 13,044）。

| 数据集（均在 `D:\XHHinfo\datasets\lab-yolo\`） | 类 | 标签文件（train/val/test） | 框数 | 备注 |
|---|---:|---:|---:|---|
| `unified_v3` | 90 | 13,253 / 3,098 / 1,074 = 17,425 | 37,513 | **`unified_v3_balanced` 的父集**；含 ChemEq25 3,138 train 图（`base_chemeq_` 前缀，4,675 框）、HeinSight、CTG、CALD、web_lab |
| `unified_v13_clean_weak2` | 90 | 8,346 / 2,161 / 933 = 11,440 | **23,166** | 最新 clean weak2；heat_core 260 框、PPE 199 框；含 ChemEq25 仅 1,146 train 图/1,620 框 |
| `unified_v12_clean_lowap` | 90 | 8,324 / 2,161 / 933 = 11,418 | 22,959 | 与 v13 相近；heat_core 260 |
| `unified_v10_chemist_eye_300` | 90 | train 8,663（本目录无 val/test） | 16,845 | 含 ChemistEye 300；PPE 更全（671 框/566 图：goggles 247、lab_coat 320、gloves 82…） |
| `unified_v11_labpics_medical` | 90 | 8,719 / 2,161 / 933 = 11,813 | 23,811 | 含 LabPics Medical 507 图/1,082 框；既有报告称并入后 val 0.5780/0.4695，**负面** |
| `unified_v4_clean` | 90 | 11,061 / 2,618 / 933 = 14,612 | 31,917 | heat_core 408 框/343 图 |
| `unified_v4_clean_strict_v2` | 90 | 8,212 / 2,161 / 933 = 11,306 | 22,729 | clean 基础之一；heat_core 254 |
| `unified_v2` | 90 | 12,886 / 3,002 / 1,076 = 16,964 | 37,004 | 合并 web_lab 前的基线 |
| `bottle_expert_v1` | 8 | 580 / 159 / 117 = 856 | 1,679 | 瓶类专家数据（dropper_bottle 24、narrow_mouth 132、nessler 51、reagent 102、screw_top 620、wash 298、weighing 53、wide_mouth 399） |
| `glassware_expert_v2` | 23 | 3,874 / 874 / 453 = 5,201 | 9,709 | 玻璃器皿专家数据 |
| `labpics_medical_yolo` | 90 模式（实际 8 类） | train 507 | 1,082 | test_tube 733、pipette 147、reagent_bottle 119、beaker 44、measuring_cylinder 19、wide_mouth_bottle 12、conical_flask 5、crystallizing_dish 3 |
| `web_lab` | 50 模式（49 类有框） | 407 / 102 = 509 | 509 | Wikimedia Commons 图 + YOLO-World 自动 1 框/图；按类分目录人工挑图（`manifest.json` 有 labeled_counts）；**自动标，弱监督** |

> 另有 `unified_v5_targeted_pseudo`、`v6_targeted_ds_review`、`v7_clean_targeted`、`v7_targeted_ds_review_v2`、`v8_targeted_ds_review_v3`、`v9_chemist_eye`、`v10_chemist_eye_300`、`v12_lowap_review` 等中间/伪标 variant（全部见 JSON；多为 train-only，不是首选训练集）。`unified_v3_balanced` **不在盘**，但可由 `notes/balance_dataset.py`（默认 `--src unified_v3 --out unified_v3_balanced --min-instances 50 --vessel-max 3000`，seed 42）重建；log 中 post-balance 计数：alcohol_lamp 287、heating_mantle 50、hot_plate 50、bunsen_burner 50、muffle_furnace 50、oven 50、water_bath 50、vacuum_oven 50 …；train 13,044/val 3,098/test 1,074。

**许可线索（整族，混合来源）**：unified 族是复合数据集，来源包括 CALD（**CC BY 4.0**）、CTG2.0（**AFL-3.0**）、ChemEq25（**CC BY 4.0**）、HeinSight4（**CC BY 4.0**）、ChemistEye（**Apache-2.0**）、LabPics（HF 卡 **CC0-1.0**）、web_lab（Wikimedia Commons 逐图 **CC BY / CC BY-SA / CC0 / PD**；`build_web_lab.py` 的 `ok_license` 是正则 `CC0|CC BY|Public domain`，**并未显式排除 CC BY-NC/ND**，只是 `sources.json` 116 条样本中恰为 CC BY-SA 68、CC BY 21、CC0 19、PD 8；509 图未全部逐图映射，再分发需逐图核对署名/ShareAlike）+ 自建/伪标。**再分发或对外声明前需按来源保留署名并逐项核对条款；混合集不能笼统说“全 CC BY”。** 原始来源大多仍在盘：`D:\XHHinfo\datasets\lab-yolo\raw\`（cald 2,246 图/5,518 XML 对象/21 类 CC BY 4.0；ctg2 train 3,028 + val 729/23 类 AFL-3.0；heinsight4 vessel dataset CC BY 4.0；chemeq25* 等），`D:\XHHinfo\datasets\lab-yolo\notes\chemeq25_cald.md`、`ctg_heinsight.md` 是许可/来源的原始笔记。

### 1.3 关键类别统计（heat / PPE / container）

定义：`heat_core` = alcohol_lamp, bunsen_burner, heating_mantle, hot_plate, muffle_furnace, oven, water_bath, vacuum_oven；`heat_broad` 另加 rotary_evaporator, calorimeter, autoclave, ultrasonic_cleaner；`ppe` = gloves, goggles, lab_coat, face_shield, respirator。

| 数据集 | total 框 | heat_core 框/图 | heat_broad 框/图 | ppe 框/图 | 说明 |
|---|---:|---:|---:|---:|---|
| `unified_v3` | 37,513 | **442 / 377** | 751 / 686 | 101 / 101 | alcohol_lamp 406 占 92% |
| `unified_v13_clean_weak2` | 23,166 | **260 / 195** | 314 / 249 | 199 / 130 | alcohol_lamp 218 占 84%；其余 42 框/42 图 |
| `unified_v10_chemist_eye_300` | 16,845 | 185 / 134 | 211 / 160 | **671 / 566** | PPE 较全（含 ChemistEye） |
| `unified_v11_labpics_medical` | 23,811 | 254 / 189 | 308 / 243 | 94 / 94 | LabPics Medical 影响已判负 |
| `unified_v4_clean` | 31,917 | 408 / 343 | 685 / 620 | 95 / 95 | v4 原始 clean |
| `unified_v4_clean_strict_v2` | 22,729 | 254 / 189 | 308 / 243 | 94 / 94 | — |

**v13 heat_core 逐类（框/图）**：alcohol_lamp 218/153；bunsen_burner 2/2；heating_mantle 12/12；hot_plate 14/14；muffle_furnace 10/10；oven 2/2；water_bath 1/1；vacuum_oven 1/1。**v3 逐类**：alcohol_lamp 406/341；bunsen_burner 2/2；heating_mantle 10/10；hot_plate 10/10；muffle_furnace 10/10；oven 2/2；water_bath 1/1；vacuum_oven 1/1。
**v13 PPE 逐类**：gloves 44/29；goggles 46/34；lab_coat 75/33；face_shield 10/10；respirator 24/24。
**container**：v13 容器族 21,233 框（含 generic `vessel` 8,730 框/3,978 图；去掉 vessel 仍 12,503 框）；v3 34,334 框（vessel 13,639）。`vessel` 是泛类，占 v13 全部框 37.7%，不建议当新类再扩。
**ChemEq25 v3_clean**：25 类总 6,878 框；`Spirit_Lamp` 242/242（train 162、test_nodup 19）；容器类约 4,628 框。**ChemEq25 被 v13 丢弃明细**（v3 中带 `base_chemeq_` 的 train 框 vs v13 保留）：conical_flask 319→108（-211）、glass_rod 265→67（-198）、calorimeter 194→8（-186）、burette_stand 219→39（-180）、round_bottom_flask 241→67（-174）、test_tube_holder 190→21（-169）、round_bottom_flask_2_neck 172→34（-138）、nessler_reagent_bottle 160→26（-134）、**alcohol_lamp 160→27（-133）**、weighing_bottle 159→28（-131）、round_bottom_flask_3_neck 171→44（-127）、reagent_bottle 177→51（-126）、separatory_funnel 225→103（-122）、mortar_pestle 169→54（-115）、pipette 171→60（-111）、beaker 275→171（-104）、test_tube 181→77（-104）、funnel 156→57（-99）、wash_bottle 137→57（-80）、volumetric_flask 156→98（-58）、buchner_funnel 167→118（-49）、volumetric_pipette 136→99（-37）；共 **-3,055 框**。

### 1.4 无对象框的图像池（不要误当有框数据）

均无 YOLO `.txt` 对象框（只统计文件存在性；未阅读/使用 blind 内容）：

| 目录 | 图像 | 说明 |
|---|---:|---|
| `data/real_ehs_curated` | 45 jpeg | 真实 EHS 图，无框；适合人工框确认（框工具已有） |
| `data/real_ehs_upc_2025` | 21 png | 真实 EHS 图，无框 |
| `data/commons_lab_candidates` | 341 jpg | Commons 候选池，无框 |
| `data/commons_lab_incident_candidates` | 118 jpg | 无框 |
| `data/commons_lab_risk_candidates` | 202 jpg | 无框 |
| `data/synthetic_risk_round2` | 43 png | 合成风险场景，无对象框 |
| `data/synth` | 49 jpg | 合成 scenes，无对象框 |
| `data/web_raw` | 35 jpg | Pexels 实拍，无对象框 |
| `data/web_video` | 3 mp4 | 视频，无对象框 |
| `data/dev` | 1 jpg | — |
| `data/real_ehs_blind_v2_candidates` | 147 | **blind 候选池，禁止用于增广/评测（仅列目录计数，未读其内容）** |

另外 `targeted_candidates/images` 有 412 图，只有预标（见 1.1）；`data/detect/labels` 555 标签图缺失。

### 1.5 本地权重清单（可复用/可对照，不新增训练）

| 路径 | 大小 | 说明 |
|---|---:|---|
| `models/lab_items_yolo.pt` | 219,953,263 B | 90 类 YOLO26m；= `runs/lab_yolo26m_v3/weights/best.pt`（SHA256 相同）；meta mAP50 .9161 / mAP50_95 .7369 / P .8909 / R .8847（模型自带 meta，非本轮验证）；training data `unified_v3_balanced` 缺失 |
| `models/chemeq25_yolo11n.pt` | 26,646,637 B | ChemEq25 25 类专家；`reports/chemeq25/yolo11n_clean/weights/best.pt` 为 26,651,235 B（大小略异，非逐字节同） |
| `models/yolo11n.pt` | 5,613,764 B | COCO 基座 |
| `models/heinsight_chemical.pt` | 52,009,878 B | 化学相分类（非框） |
| `D:\XHHinfo\datasets\lab-yolo\runs\lab_yolo26m_v13_clean_weak2_e10\weights\best.pt` | 42.2 MiB | 最新 v13 90 类 run |
| `...\runs\glassware_expert_yolo26m_v2_e10\weights\best.pt` / `bottle_expert_yolo26m_e10\weights\best.pt` | 42.0 MiB | 容器专家权重 |
| `D:\XHHinfo\tmp\yolov8s-worldv2.pt` / `yolov8m-worldv2.pt` / `yolov8l-worldv2.pt`（亦见 `D:\XHHinfo\relate-sandbox\weights\yolov8s-worldv2.pt`） | 24.7 / 54.6 / 89.9 MB | 开放词表零样本权重已在本地；既有热源零样本结果弱（见 §0.10） |
| `D:\XHHinfo\models\yolov8n.onnx` / `yolov8n.pt` | 12.85 / 6.55 MB | COCO |

---

## 2. 网络侦察：开放数据 / 预训练权重

方法：HF API 走 `hf-mirror.com`（metadata + tree 分页）；Zenodo API/HEAD；Roboflow 页面/下载端点用 requests 与 wuc 浏览器新标签各试一次；不登录、不注册、不用 API key/Token。文件大小来自 API `usedStorage`/tree/HEAD（注明“约”者可能为 usedStorage 含 LFS 元数据）。**仅零下载或 6.2 MB 小权重，无大包下载。**

### 2.1 免登录可访问 / 可直接下载（已核实）

| 候选 | URL | 许可 | 大小 | 类别 / 量 | 访问证据 & 结论 |
|---|---|---|---|---|---:|---|
| **ISFire-4** | https://zenodo.org/records/23597694 | **CC BY 4.0** | **157.4 MB**（`Dataset_v1.zip` 157,414,591 B） | 7,370 图 / 11,010 实例；4 类：black smoke、blue fire、white-gray smoke、yellow-orange fire；YOLO | Zenodo API 200 + 文件 HEAD 200；HF `shahriar-5/ISFire-4` 在 hf-mirror API 404/页面 401，**用 Zenodo**。→ **Top5 #2** |
| Fire & Smoke Dataset | https://zenodo.org/records/22877126 | CC BY 4.0 | 2.38 GB / 85 文件（images_*.tar.gz.partNN 分片） | 39,542 图 / 69,473 框（fire 36,513、smoke 32,960）；train 27,679/val 5,932/test 5,931；2 类 fire/smoke；YOLO；声称去重防泄漏 | Zenodo API 200；part00 HEAD 200；大且通用，备选 |
| **Vertex-Test/FireSmokeDataset** | https://huggingface.co/datasets/Vertex-Test/FireSmokeDataset | **Apache-2.0** | ≈1.1 GB（usedStorage） | `Data/data.yaml`: nc 2, names `['fire','smoke']`；train/val/test images；树首 1000 项即 18k files 级别 | API 200 + data.yaml GET 200 → **Top5 #5 备选火焰数据** |
| YingjieCheng/FireSmokeDetDatasets | https://huggingface.co/datasets/YingjieCheng/FireSmokeDetDatasets | Apache-2.0 | 2.25 GB（`datasets.zip`） | 仅 3 文件；类别/格式未验 | HF API 200；fallback |
| **HB1204/PPE_Detection** | https://huggingface.co/datasets/HB1204/PPE_Detection | **CC BY 4.0**（HF card + data.yaml 的 Roboflow CC BY 4.0；`himanshu-bharati/ppe_dectection-dtt4q` v4） | 256 MB；**3,089 图 / 3,089 标签**（tree 分页计） | 11 类：Boots, Gloves, Goggles, Hardhat, NO-Gloves, NO-Goggles, NO-Hardhat, NO-Safety Vest, None, Person, Safety Vest；YOLO | API 200 + data.yaml 200 → **Top5 #4（PPE，工地域）** |
| VincentGOURBIN/ppe-detection | https://huggingface.co/datasets/VincentGOURBIN/ppe-detection | CC BY 4.0 | 342 MB；3,715 图/标签 | helmet,no-helmet,no-vest,person,vest | API 200；工地安全帽/背心，**不含 goggles/gloves → 低相关** |
| Chapian/PPE_detection | https://huggingface.co/datasets/Chapian/PPE_detection | data.yaml 写 CC BY 4.0，但 HF card `license=None` | 34.6 MB；202 图/标签 | boots,gloves,hardhat,no_* ,person,vest（9 类） | API 200；许可字段不一致，小 → 低 |
| **FlyingFrog/LabPics** | https://huggingface.co/datasets/FlyingFrog/LabPics | **CC0-1.0**（HF card） | 7.17 GB 总：`LabPicsChemistry.zip` 3.92 GB（6,000 图）、`LabPicsV1.zip` 2.96 GB（3,000 图）、`LabPicsMedical.zip` 0.28 GB（2,000 图） | 8000 注释图；vessel types（Cup/Jar/Erlenmeyer/Separatory-funnel…）+ material phases + properties/relations；**实例/语义分割 map，不是 YOLO 框** | API 200；HEAD Chemistry.zip 200 content-length 3,917,445,796 B；README 200。→ **拉伸项/低优先级** |
| wangbo66/YOLOv8-SLG-dataset | https://huggingface.co/datasets/wangbo66/YOLOv8-SLG-dataset | Apache-2.0 | 3.66 GB | 24-well plate、6-well plate、Glass bowl、Square PVC container、White porcelain bowl；视频+图 | API 200；lableware 视频/图，只有 vessel 邻近类 → 低 |
| **rabahdev/fire-smoke-yolov8n** | https://huggingface.co/models/rabahdev/fire-smoke-yolov8n | **AGPL-3.0** | **6,229,802 B**（已下到 tmp；sha256 `b91633799ceb052c…`） | `{0:'smoke',1:'fire'}`（torch 读取确认）；D-Fire 微调；README mAP50 0.754 / mAP50-95 0.430 | GET 200；**内部试探/诊断仅**；微试见 §2.4 |
| mfranzon/fire-smoke-yolov8 | https://huggingface.co/models/mfranzon/fire-smoke-yolov8 | AGPL-3.0 | 6.26 MB `fire_smoke_yolov8.pt` | fire/smoke | API 200；同上 AGPL 限制 |
| Namdoji/fire-smoke-yolov8m | https://huggingface.co/models/Namdoji/fire-smoke-yolov8m | AGPL-3.0 | 52.0 MB best.pt | fire/smoke | API 200；AGPL，大一点 |

> 另有 `medyoussef/fire-smoke-hardnegatives-int8`（3.33 GB，license 未声明）不推荐；`UniDataPro/fire-and-smoke-dataset` HF API 429 未取到。

### 2.2 Roboflow Universe：高价值候选，但本环境被 Cloudflare/登录挡（**仅搜索摘要，未页面核验**）

访问实测（`school-cresr/chem-apparatus` 为例）：页面 `universe.roboflow.com/...` **403**（HTML “Just a moment…”）；`dataset/1` **403**；`dataset/1/download`、`dataset/1/download?format=yolov8` **403**；`api.roboflow.com/school-cresr/chem-apparatus/1/download?format=yolov8` **401**；wuc 新标签页只显示“正在进行安全验证/请验证您是真人”，未尝试绕过。**未登录/未注册/无 API key**。搜索摘要（Google/搜索引擎索引）如下，**未在页面复核**：

| 项目 | 摘要中的许可 / 规模 / 类别 | 价值 | 状态 |
|---|---|---|---|
| [school-cresr/chem-apparatus](https://universe.roboflow.com/school-cresr/chem-apparatus) | **CC BY 4.0**；**1,356 图**；v1（2024-04-29）；摘要列 Beaker、Bunsen Burner、Dropper、Forceps、Funnel（其余类未列全） | ⭐ 最高：容器 + **bunsen burner** 真实化学器材图 | 403/401 → blocked；需账号导出 YOLOv8 zip |
| [trupti-satpute/glassware_detection](https://universe.roboflow.com/trupti-satpute/glassware_detection) | **CC BY 4.0**；434 图；v4（2024-02-01）；bottle, beaker, burette, conical flask, round bottom flask | 容器补充；相对现有容器数据增量可能有限 | blocked |
| [paridhi/distillation-3](https://universe.roboflow.com/paridhi/distillation-3) | **CC BY 4.0**；100 图；v1；beaker, bunsen burner, condenser, conical flask, round bottom flask | 小而对口 bunsen burner | blocked |
| [project-whltk/ppe-saftey](https://universe.roboflow.com/project-whltk/ppe-saftey) | **CC BY 4.0**；598 图；v3；Mask, Goggles, Full lab coat | 实验室域 PPE（比 HB1204 更贴） | blocked |
| [data-science-c65ce/ppe-detection-psfbf](https://universe.roboflow.com/data-science-c65ce/ppe-detection-psfbf) | **CC BY 4.0**；图数未列；mask, full cover, goggle, hand gloves, head cap, lab coat, no goggle, no hand gloves, no head cap, no mark, shoe cover（11 类） | 实验室/洁净域 PPE，正+负类；优先级高 | blocked |
| [fire-detecation/fire-thermal-detection](https://universe.roboflow.com/fire-detecation/fire-thermal-detection) | **CC BY 4.0**；fire, smoke；图数未列；标题为 thermal | 热成像，lab 适配未知 | blocked |
| [tinyyolo-pzznf/microwave-fwmmb](https://universe.roboflow.com/tinyyolo-pzznf/microwave-fwmmb) | **CC BY 4.0**；person, **hotplateOff, hotplateOn**, microwaveOff, microwaveOn | 热源状态辅助（小数据）；图数未列 | blocked |
| [slipp/spill_detection](https://universe.roboflow.com/slipp/spill_detection) | CC BY 4.0；3,461 图；Water, Person, Fall | ❌ 泳池/落水域，不是化学泄漏 → **REJECT** | blocked |

### 2.3 明确 blocked / 许可不明 / 拒绝

| 项目 | 原因 |
|---|---|
| HF `TommyNgx/YOLOv10-Fire-and-Smoke-Detection`（Apache-2.0, best.pt 64.1 MB, fire/smoke） | hf-mirror 对 best.pt/config.json **403**：“Access to model … is restricted and you are not in the authorized list … ask for access.” → gated，需登录申请，blocked |
| HF `keremberke/protective-equipment-detection`（glove/goggles/mask…, 10 类，6,473/3,570/1,935 图，10.51 GB） | HF card **无 license**；太大且许可不明 → 不用于合并 |
| HF `betasecond/jimei-fire-smoke-yolo-dataset`（Fire/Smoke，~0.59 GB，树 9,594 images / 2,401 labels 不等） | **无 license 声明** + labels 不全 → 跳过 |
| HF `leeyunjai/yolo11-firedetect`（firedetect-11s.pt/11x.pt） | **无 license 声明** → 跳过 |
| HF `touati-kamel/yolov8s-forest-fire-detection`（22.5 MB） | 无 license 声明 → 跳过 |
| HF `TaMduluza/fire_detection`（MIT，300 图，CSV 注释非 YOLO，~98 MB） | 许可 OK 但需 CSV→YOLO 转换、只有 300 图、类名未全核 → 低优先 |
| `data/detect/labels` 遗留 10 类 | 图缺失 + 预标未校验 → blocked（除非找回原图并复核） |
| `data/chemeq25_clean` | 仅 77 框（4,442 空标签）→ 坏集，禁用 |
| spill / food | 本地无对象框（spill 仅 legacy 35 框无图）；Roboflow spill 为水域；未找到可用的实验室化学泄漏/食物对象框数据集 → **本轮判定无可用开放数据** |

### 2.4 小试样：`rabahdev/fire-smoke-yolov8n` 零样本（**无 GT，仅 sanity，不是评测**）

- 权重已放 `D:\XHHinfo\tmp\datascout_r743\rabahdev_fire_smoke_yolov8n_best.pt`（6.2 MB，AGPL-3.0，仅内部；未入库/未改默认）。ultralytics CPU，conf 0.25、iou 0.5、imgsz 640。
- `data/real_ehs_curated` 45 图：**6 图有检出**（图片名来自目录，非标签）：`ehs_002` smoke .509、`ehs_003` smoke .402、`ehs_012` smoke .332、`ehs_020` fire .316 + smoke .251、`ehs_034` smoke .373、`ehs_042` smoke .401。
- `data/real_ehs_upc_2025` 21 图：**3 图有检出**：`03_clutter.png` fire .75 + smoke .373 + fire .325；`14_messy_desk.png` fire .513；`19_bottle_no_label.png` fire .595。
- 解读：这些目录图像本身命名提示多是 clutter/bottle_no_label 等非火焰场景却报 fire 0.5–0.75，**假阳性风险明显**；没有 GT，无法说精度；仅说明“开放通用 fire/smoke 权重 ≠ 实验室热源/火焰可用”，不可直接进默认。完整结果 `D:\XHHinfo\tmp\datascout_r743\fire_weight_trial.json`。

---

## 3. Top-5 可执行增广选项（b）

> 置信度分解：许可/下载可得性（高/中/低）与 4 天可执行度、效果预期分开看；**效果须以基线对比/独立 dev 验证，本报告不做任何验收**。

| # | 选项 | 来源 URL / 路径 | 许可 | 大小 / 类框 | 下载核验 | 怎么用（微调/零样本） | 置信度 |
|---:|---|---|---|---|---|---|---|
| 1 | **ChemEq25 回加/过采样（v13 丢弃的 clean 子集）** | `D:\XHHinfo\projects\lab-safety-agent-v0.1\data\chemeq25_v3_clean`；源：Mendeley DOI 10.17632/zptphkynt6.5；Roboflow v8 https://universe.roboflow.com/dip-project-cktfe/chemistry-lab-apparatus-detn/dataset/8 ；Figshare 29110433 | **CC BY 4.0** | 本地 139 MB；4,517 标签/6,878 框；25 类；train 3,179/4,822；**v13 仅留 1,146 图/1,620 框 → 可回加 1,992 图/3,055 框**；含 alcohol_lamp **+133**、conical_flask +211、round_bottom_flask +174、test_tube +104、beaker +104、reagent_bottle +126… | 本地（无需下载） | 按 `build_unified.py` 的 `CHEMEQ_MAP` 重映射回 90 类；先抽查标签质量（v13 清洗或已剔除问题标签）；先加 heat/弱容器类（Spirit_Lamp→alcohol_lamp），可加 1–2× 光度增广；`test_nodup`(396 图/607 框) 作 sanity eval（不是 blind）；保持 90 类词表不加新类。 | 许可/可得 **高**；4 天可执行 **高**；增益 **中**（零下载零转换，需先抽样审） |
| 2 | **ISFire-4 → 新 `flame` 类** | https://zenodo.org/records/23597694 （`Dataset_v1.zip`） | **CC BY 4.0** | **157.4 MB**；7,370 图 / 11,010 框；4 类：black smoke、blue fire、white-gray smoke、yellow-orange fire；YOLO | Zenodo API/HEAD **200** | 下载→校验→`blue fire`+`yellow-orange fire` 合并为新 `flame`（建议 class id 90，不并入 alcohol_lamp）；`smoke` 可作独立 `smoke` 类或 hard negatives；筛 indoor/非 lab、cap ~800–1,000 火焰图（~1,000–1,500 框）+300–500 smoke/背景负例；微调 90+flame 或独立 flame 头；在 43 图 A3 heat dev 上对比基线；**没有证据前只报候选，不报验收**。 | 许可/下载 **高**；4 天可执行 **中高**；域适配 **中**（室内明火/烟，不是实验室器皿热源） |
| 3 | **本地罕见热源定向增广 + 硬负例（+ 人工热源框）** | `D:\XHHinfo\datasets\lab-yolo\unified_v13_clean_weak2\train`；`scripts/augment_weak_classes.py`；`data/augmentation_candidates` 先例（review.csv）；新人工框：`reports/fusion/heat_review_sheet_r743.png/md/json`（8 张热源正例 GT10，待用户回填） | 混合（见 1.2） | 本地；v13 heat_core 260 框/195 图；除 alcohol_lamp 外只有 **42 框/42 图**（bunsen 2、heating_mantle 12、hot_plate 14、muffle 10、oven 2、water_bath 1、vacuum_oven 1） | 本地 | 对这 42 张做 4–6× 光度/几何拷贝（rotate/flip/brightness/contrast/blur/scale；注意框同步变换），按 `augmentation_candidates` 方式人工 accept/reject；通过副本 ~120–200 框；加零热源 lab 图硬负例；等 `heat_review_sheet_r743` 用户回复后，把确认的真实热源框作为 held-in 金标小集（少量、不 replicate 成百份）。现有 augmentation_candidates 仅 1 个 alcohol_lamp → 需新做。 | 执行 **高**；增益 **中**（唯一来源少，过拟合/泄漏风险，须与基线比） |
| 4 | **HB1204/PPE_Detection → goggles/gloves 正+负** | https://huggingface.co/datasets/HB1204/PPE_Detection | **CC BY 4.0** | 256 MB；3,089 图/3,089 标签；11 类：Gloves、Goggles、NO-Gloves、NO-Goggles、Person、Safety Vest、Hardhat…；YOLO | hf-mirror API + data.yaml **200** | 选 `Gloves,Goggles,NO-Gloves,NO-Goggles`（可选 Person 做上下文）；把 Gloves→gloves、Goggles→goggles，NO-* 作负类和/或 `no_goggles/no_gloves` 辅助；工地域，须与 v13 按比例混（lab 数据保多数）、去重筛选；在 v13 val + 实验室 PPE probe 上评估；**不要把 Boots/Hardhat/Vest 混进热源/容器词表**。 | 许可/下载 **高**；4 天可执行 **中**；域适配 **中低**（工地 PPE → 实验室）；只补 PPE，不补热源/容器 |
| 5 | **Vertex-Test/FireSmokeDataset（Apache-2.0）+ rabahdev 权重（AGPL，内部试探）** | https://huggingface.co/datasets/Vertex-Test/FireSmokeDataset ；https://huggingface.co/models/rabahdev/fire-smoke-yolov8n | data **Apache-2.0**；weights **AGPL-3.0**（内部）+ 无许可权重不碰 | data ≈1.1 GB；fire/smoke YOLO（`Data/data.yaml`）；weights 6.2 MB、verified `{0:smoke,1:fire}` | yaml GET 200；weights GET 200（已下小试样）；data 仅元数据未下载 | data 作为 ISFire-4 不够时的第二火焰来源（cap/dedupe；别与 ISFire-4 重复计数）。weights 只在 43 图 heat dev / real EHS 池做 conf sweep 诊断（已有 45+21 微试）；**不要默认、不要并入 AGPL 权重**；只用于“是否值得加火焰类”的快速 sanity。 | data 许可/下载 **高**；权重 **低可靠**；执行 **中** |

**条件高价值（需人/账号导出，当前 blocked）**：Roboflow `school-cresr/chem-apparatus`（1,356 图 CC BY 4.0，Bunsen Burner 等）> `paridhi/distillation-3`（100 图，CC BY 4.0，含 bunsen burner）> `project-whltk/ppe-saftey`（598 图，Mask/Goggles/Full lab coat）或 `data-science-c65ce/ppe-detection-psfbf`（11 类 lab PPE）。若 Lead 能安排用户/同事导出 YOLOv8 zip，则 **Chem Apparatus 升为 Top1 候选**（真实化学实验场景 + bunsen burner），需要重新核对许可页/去重/映射。不能登录就不要等它，按 #1–#4 执行。

**低优先/不建议（4 天内）**：LabPics Chemistry（CC0 但有 3.9 GB、需分割→框+类映射；本地 LabPics Medical 并入 v11 为负面 → 拉伸）；Fire & Smoke Dataset（2.38 GB 通用，仅在 ISFire-4/Vertex 不够时）；VincentGOURBIN（无 goggles/gloves）；wangbo66 SLG（well plate/PVC bowl，非本类）；TaMduluza（300 图 CSV 需转）；YOLO-World 零样本热源（本地已弱，不投入）。**infeasible/blocked** 全表见 JSON `blocked_or_rejected` / `conditional_blocked_high_value`。

---

## 4. 建议 mix：heat 与 container（c）

### 4.1 热源（heat）— 4 天重点

**目标（建议，不是承诺）**：把 v13 的 heat_core 260 框/195 图提升到约 **600–800 个本地热源框**（含回加 ChemEq25 后）且让 rare 7 类从 42 框 → ~150–250 框；如 `flame` 类获批，再加 **~1,000–1,500 火焰框 + 300–500 smoke/背景负例**；全部须与 v13 基线同预算对比，不碰 val/test/blind 做训练。

| 组成 | 来源 | 估计框 | 作用 / 操作 |
|---|---|---:|---|
| v13 base | `unified_v13_clean_weak2/train`（8,346 图/16,419 框；heat_core 260 框/195 图） | 260 | 基座，不与 blind 混；heat 有框图用 WeightedRandomSampler / 轻度 1.5× 过采样（≤2×，防过拟合） |
| **ChemEq25 clean 回加** | `data/chemeq25_v3_clean` → v13 丢弃的 1,992 train 图/3,055 框；先取 heat/弱容器类 | **+133 alcohol_lamp**（162 vs 27 保留）＋其他容器 3,055 框可选 | 零下载；`CHEMEQ_MAP`；先抽样 20–30 张/标签确认质量；可 1–2× 光度增广 Spirit_Lamp 副本 |
| rare heat 增广 | v13 的 42 张非 alcohol_lamp 热源图（bunsen 2、heating_mantle 12、hot_plate 14、muffle 10、oven 2、water_bath 1、vacuum_oven 1） | 4–6× 候选 168–252 → **预计 accept ~120–200** | 用 `augment_weak_classes.py` 同款方法；框随变换同步；按 `review.csv` 方式人工接受/拒绝；alcohol_lamp 可留或 1.5× |
| `flame` 新类（条件） | ISFire-4（CC BY 4.0，157 MB）；不够时 Vertex-Test（Apache-2.0） | **~1,000–1,500 flame 框 / ~800–1,000 图** + 300–500 负例 | 独立 `flame`（class 90）+ smoke 可选；不并入 alcohol_lamp；在 43 图 A3 heat dev 上评估 before/after；如不批准新类，只做独立 flame 模块/二阶段，不改 90 类 |
| 人工真实热源框 | `heat_review_sheet_r743`（8 热源正例，GT10）用户确认后的 bbox；A3 其余 heat-positive；real EHS 热源图 | 小（~10–40 框） | 真域金标 anchor/独立诊断；**不要复制成百份**；可用于 held-out 或 held-in 小集，需 Lead 定；不碰 blind |
| 硬负例 | A3 零热源 35 图 + real_ehs_curated/upc 非热源图（无框负例） | 0（负例） | 降低 hot_plate/alcohol_lamp 误报（既有零热源 FP 9/12 @0.02 等），只作为训练负例/难负例 |

**建议日程**：D1 下载 ISFire-4（157 MB）验证格式 + 筛选室内火焰/烟子集；列出 42 张 rare-heat 图与对应标签，抽样审 v13 丢弃的 ChemEq25 标签；D2 生成/复核 rare-heat 4–6× 增广 + ChemEq25 回加/过采样 + ISFire-4 flame 子集 + 负例；拼 `v14_heat` 候选（保持 90 类或 90+flame，同一 seed/budget）；D3 与 v13 同预算训练/ablation（val + 43 图 heat dev；不看 blind）；D4 错误分析/调整，只产出候选与差距，不做验收。**条件项**：若 Roboflow Chem Apparatus 可导出，D1 优先导入它的 Bunsen Burner 类（真实场景）替换部分增广依赖。

**风险/守则**：(1) ChemEq25 回加前先检查 v13 清洗是否已标注这些问题标签；(2) 增广副本必须与原始/val/test 分开并去重，避免泄漏（尤其 ChemEq25 test_nodup 只作 eval）；(3) 不用旧 `data/detect/labels` 的 bunsen/heating mantle 预标（图缺）；(4) `flame` 是视觉明火，`alcohol_lamp` 是器材；**不要互相映射或把火焰框当热源 GT**；(5) 任何指标仅 dev/post-hoc，非验收。

### 4.2 容器（container）— 不堆数量，补真实域与弱类

- **基座**：v13 容器族 21,233 框（不含泛 `vessel` 12,503 框）；已有 `glassware_expert_v2`（23 类/9,709 框）、`bottle_expert_v1`（8 类/1,679 框）；**不建议**再全量并入 LabPics/ChemistEye/通用玻璃器皿（v10/v11 无晋升先例；LabPics Medical 并入 v11 变负）。
- **优先 1：真实 EHS 容器框** — `real_ehs_curated` 45 + `real_ehs_upc_2025` 21（目前 0 框）→ 用已有人工确认流程（e.g. `a3_bbox_mini_sheet_04/05`、确认工具 `record_bbox_confirmations.py` 等）做 30–60 张图、约 100–200 个容器/日常物框（按实际人工确认；`container-surpilot` 的 4 图/20 框只证明流程可走，不是验收）。这是对“真实 EHS 场景容器”最直接的增益，不是复制合成。
- **优先 2：ChemEq25 clean 回加（弱容器类）** — 零下载：conical_flask +211、round_bottom_flask +174、test_tube +104、beaker +104、reagent_bottle +126、separatory_funnel +122、pipette +111、nessler_reagent_bottle +134、weighing_bottle +131、round_bottom_flask_2_neck +138、3_neck +127、funnel +99、wash_bottle +80、volumetric_flask +58；先抽查质量，按 weak 类过采样；`test_nodup` 396 图/607 框作容器 sanity eval（不是 blind）。
- **条件 3：Roboflow `chem-apparatus`（1,356 图）+ `glassware_detection`（434 图）** — 只有能导出才用；类映射到 90 类、与 ChemEq25 去重/查重；否则不等。
- **拉伸（≤1 天，可选）**：LabPics Chemistry（CC0，3.9 GB，6,000 图）需要实例分割 mask→bounding box + 器皿类映射；本地 `labpics_medical_yolo` 的 507 图/1,082 框只映射 8 个容器类，且 v11 负面 → 除非前面都做完且有人工转换预算，否则不做。
- **避免**：新增容器同义词/泛类（`vessel` 已 8,730 框/37.7%）；把自动 `web_lab` 弱标签当 GT 扩展；把未审核 pseudo prelabel 直接混训；用 blind 候选做任何 train/eval。
- **PPE（若 4 天范围含）**：优先 HB1204 的 Gloves/Goggles/NO-Gloves/NO-Goggles（CC BY 4.0，3,089 图）→ remap + 比例控制 + lab PPE dev 评估；Roboflow PPE saftey（598 图 lab coat/goggles/mask，若可导出）更贴；不要用工地 hardhat/vest 冲淡本域。

### 4.3 一句话建议

**4 天最划算的组合 =（A）零下载回加/过采样 ChemEq25 clean 子集（alcohol_lamp +133、conical_flask +211、RBF +174…）+（B）42 张 rare-heat 4–6× 人工审核增广 +（C）157 MB ISFire-4 转 `flame` 新类（可选 90+flame）+（D）真实 EHS 图人工容器/热源框（heat_review_sheet 8 图 GT10 + curated 45/UPC 21）+（E）如导得到再加 Roboflow Chem Apparatus；PPE 另用 HB1204。零样本 fire/smoke 权重只做诊断；不靠零样本修热源。**

---

## 5. 证据与限制

- 本轮只读本地 + 网络元数据/小权重；**未调用任何 LLM/API 生成内容**；未训练、未改 default、未读取/比对 blind 图像、未 git 操作。
- 统计/脚本：`D:\XHHinfo\tmp\datascout_r743\inventory.py` → `inventory_raw.json`；`gen_json.py` → `reports/fusion/data_scout_r743.json`；`fire_weight_trial.json`；小权重 `rabahdev_fire_smoke_yolov8n_best.pt`（6.2 MB，AGPL，仅 tmp 内部用）。
- 数字口径：YOLO 数字行计数；`chemeq25` raw 6,960 含 170 条非标准行；`unified_v*` 的 vendor 未逐框校验；`usedStorage`/tree 分页大小为 HF API 报告；“框数估计”凡为推算均写“估计/约”。
- 网络信息局限：Roboflow 仅搜索摘要（未页面复核，403）；HF 个别集许可只取 cardData/data.yaml（可能不一致，如 Chapian）；LabPics 原始站点许可未另查（HF 卡为 cc0-1.0）；ISFire-4 的 HF 页未在 hf-mirror 同步（用 Zenodo）；HF tree 大小是 API 报告值。
- 本轮**不构成验收/性能主张**；所有既有权重指标只作上下文；任何后续训练/对比/盲测需由 Lead 另行安排并在独立协议下执行。

**主要参考链接**：ChemEq25 [Mendeley v5](https://data.mendeley.com/datasets/zptphkynt6/5) / [Roboflow v8](https://universe.roboflow.com/dip-project-cktfe/chemistry-lab-apparatus-detn/dataset/8) / [Nature Sci Data paper](https://doi.org/10.1038/s41597-025-05952-3)；[CTG2.0 Zenodo](https://zenodo.org/records/21451321)；[HeinSight4 Zenodo](https://zenodo.org/records/15605098)；[CALD Zenodo](https://zenodo.org/records/7919476)；[ChemistEye GitHub](https://github.com/FranciscoMunguiaGaleano/chemist_eye)；[LabPics HF](https://huggingface.co/datasets/FlyingFrog/LabPics)；[ISFire-4 Zenodo](https://zenodo.org/records/23597694)；[Fire & Smoke Zenodo](https://zenodo.org/records/22877126)；[Vertex FireSmoke HF](https://huggingface.co/datasets/Vertex-Test/FireSmokeDataset)；[HB1204 PPE HF](https://huggingface.co/datasets/HB1204/PPE_Detection)；[rabahdev weights](https://huggingface.co/rabahdev/fire-smoke-yolov8n)。
