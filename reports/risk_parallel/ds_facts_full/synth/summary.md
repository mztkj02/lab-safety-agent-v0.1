# Synth 逐图结构化事实 summary（ds_facts_full/synth）

## 0. 交付、范围、方法、校验

- 交付目录：`reports/risk_parallel/ds_facts_full/synth/`，**25** 个 `<sample_id>.json`，本文件为 `summary.md`。旧 `reports/risk_parallel/ds_facts/` 未改，未改任何核心代码。
- **数量核对**：`data/web_labels_test_v2.csv` 共 43 行，`file_path` 以 `data/synth/` 开头的样本恰为 **25** 行（不是口头的“约 22 张”）。构成：`confuse` 8、`flammable_near_heat` 3、`food_or_drink` 3、`ppe_missing` 4、`reagent_management` 3、`spill_or_obstruction` 4。
- 方法：25 张原图全部用 `read_image` 逐张看过；对 `synth_confuse_08`（蓝盖瓶标签）、`synth_confuse_10`（地面反光/疑似液膜）、`synth_ppe_missing_02`（人物与视窗内双手）、`synth_spill_or_obstruction_05`（通道）另做了局部裁剪放大核对。没有用检测器框，也没有借用 GLM/VLM 文本。
- 其中 18 张本次新写；7 张与旧 `ds_facts` 重叠，逐张复核后沿用（`flammable_near_heat_02/03/04`、`food_or_drink_05`、`ppe_missing_03`、`reagent_management_02`、`spill_or_obstruction_02`）。沿用时只做了三处机械统一：①补 `source_image`；②`food_or_drink_05` 原关系里的 `distance_cm=0`、`distance_verified=true` 改为 `null`/`false`（保留 `touching=true`、`directly_adjacent=true`，接触仍由规则按零距离处理）；③`spill_or_obstruction_02` 原 3 条 `obstruction` 行的独立 id 指向 `items` 里已有实物 id（`cardboard_pile`、`beige_crates`、`trolley`），评估结果不变。
- 每个 JSON：`scene_description, items, extra_items=[], relations, ppe_checks, reagent_checks, spills, obstructions, scene_zone, zones`，另附 `sample_id, image, source_image, image_size_wh, annotation_source`。
- **校验已通过（项目 `.venv`）**：25/25 可 `json.load`；CSV 的 25 个 synth id 与文件名集合完全一致；必需字段齐全；25/25 `extra_items=[]`；每个文件 `items` 内 id 唯一；所有 `relations.left_id/right_id`、`reagent_checks.item_id` 均存在；所有 `spills`/`obstructions` 的 id 也指向 `items` 中对象；`bbox_norm_xyxy`（可选，主要为关键物体手量）均满足 `0<=x1<x2<=1, 0<=y1<y2<=1`；`evaluate_risk(facts)` 25/25 正常返回。
- **距离口径**：25 个 JSON 的所有 relation 一律 `distance_cm=null`、`distance_verified=false`（无标尺，不编造厘米数）；`directly_adjacent=true` 只表示肉眼紧邻，`touching=true` 只用于确实接触（food_05 的烧杯坐在电热板盘面上）。
- **身份口径**：没有猜具体化学品名。`reagent_checks` 只给真实试剂瓶/溶剂桶，未给烧杯、试管、容量瓶、杯子或背景模糊塑料瓶编标签预检；普通塑料瓶、保温杯旁仪器、桌面试剂瓶等没有饮料证据的都不写 `drink/food`。唯一两个食品饮料是 `food_or_drink_03` 的不锈钢保温杯（有饮水盖）和 `food_or_drink_04` 的珍珠奶茶杯；`food_or_drink_05` 沿用的 drink_cup 本身有举杯饮用动作。
- “confirmed / uncertain / rejected”均为 `src/risk_rules.evaluate_risk` 直接复跑结果，不是重标定，也不是改金标。

### 0.1 总表（CSV 标签 → 目视事实 → evaluate_risk 复跑）

| 样本 | CSV risk_type/severity | 关键目视发现 | evaluate_risk 复跑 |
|---|---|---|---|
| synth_confuse_04 | normal/normal | 亮面瓷砖上长条顶灯反光 + 斜向窗框阴影，干燥无液滩 | spill **rejected** ×1 |
| synth_confuse_07 | normal/normal | 白大褂、护目镜规范（带子绕头、镜片盖眼）；**双手裸、无手套**，正持移液管操作 | ppe **confirmed high** ×1（仅手套缺） |
| synth_confuse_08 | normal/normal | 烧杯已盖玻璃表面皿；蓝盖试剂瓶标签正面可读；白药匙洁净 | 0 finding |
| synth_confuse_09 | normal/normal | VELP 电热板屏全暗/无亮灯，`active=false`；纸单在右前侧有空隙 | flammable **rejected** ×1 |
| synth_confuse_10 | normal/normal | 斜向强光下大片波纹状亮纹似水膜又似瓷砖镜面反光，**无法排除液体** | spill **uncertain** ×1（0.45） |
| synth_confuse_11 | normal/normal | 玻璃试剂瓶**无盖敞口**，内有透明液体；标签背向但正面 GHS 感叹号可见 | reagent **confirmed medium** ×1（OPEN） |
| synth_confuse_12 | normal/normal | 拥挤但 9 只试剂瓶全部拧紧、BIO BASIC 标签完整可读；试管空、无敞口 | 0 finding |
| synth_confuse_14 | normal/normal | 折叠凳+带盖白桶靠墙角收纳；左侧通行走道、门口畅通 | obstruction **rejected** ×1 |
| synth_flammable_near_heat_02 | flammable_near_heat/high | 筒口有明火的玻璃量筒（热源）紧邻大卷纸巾（纸可燃）；另敞口玻璃瓶白残留 | flammable **confirmed high** ×1（0.85） |
| synth_flammable_near_heat_03 | flammable_near_heat/high | 加热套（绿指示灯亮、active）紧邻塑料量筒、塑料洗瓶、纸巾 | flammable **confirmed high** ×3 |
| synth_flammable_near_heat_04 | flammable_near_heat/high | 玻璃罩内点燃的蜡烛；罩外右同台面纸堆、抹布、带盖塑料桶 | flammable **confirmed high** ×3 |
| synth_food_or_drink_03 | food_or_drink/low | 盖合的灰色饮水盖不锈钢保温杯在实验台上，旁有仪器/记录本 | food **confirmed low** ×1（0.96） |
| synth_food_or_drink_04 | food_or_drink/low | 透明塑料杯珍珠奶茶+粗吸管，可见黑色珍珠；**杯口无盖**（sealed=false） | food **confirmed medium** ×1（0.97） |
| synth_food_or_drink_05 | food_or_drink/low | 白大褂女性举白色敞口杯到嘴边饮用；未戴护目镜/手套，有电热板和烧杯 | food **confirmed medium** ×1 + ppe **confirmed medium** ×1 |
| synth_ppe_missing_02 | ppe_missing/medium | 女生米色针织衫、男生灰卫衣白帽：均无护目镜/手套/实验服；视窗内另见裸手 | ppe **confirmed high** ×1（女）+ **medium** ×1（男）+ **uncertain** ×1（仅手，conf .60） |
| synth_ppe_missing_03 | ppe_missing/medium | 俯拍只有裸手/前臂操作，两只（组）手均无手套；脸/身体不入镜→goggles/coat=null | ppe **confirmed high** ×2 |
| synth_ppe_missing_05 | ppe_missing/medium | 黑短袖男生清晰可见，无护目镜、手套、实验服，右手持移液器在开窗通风橱前 | ppe **confirmed high** ×1 |
| synth_ppe_missing_06 | ppe_missing/medium | 两男坐谈：灰卫衣持玻璃搅拌棒、白 T 恤侧脸；均无护目镜/手套/实验服 | ppe **confirmed medium** ×2 |
| synth_reagent_management_02 | reagent_management/medium | 试剂架 6 只旧瓶：2 张残损标签字迹不可辨、2 只可见面无标签、2 只被遮挡未知 | reagent **confirmed medium** ×4 + **uncertain** ×2 |
| synth_reagent_management_04 | reagent_management/medium | 白塑料瓶只有撕破泛黄手写旧胶带（字迹不可读）；小玻璃瓶完全无标签 | reagent **confirmed medium** ×2（illegible + missing） |
| synth_reagent_management_05 | reagent_management/medium | 大塑料溶剂桶敞口缺盖、无标签；右侧小玻璃烧杯也敞口无标签（烧杯不作试剂检查） | reagent **confirmed medium** ×1（OPEN+LABEL） |
| synth_spill_or_obstruction_01 | spill_or_obstruction/medium | 金属桌腿/圆凳旁地砖上一大滩透明液体，边界清楚、强反光，非倒影；无警示/吸附 | spill **confirmed medium** ×1（0.96） |
| synth_spill_or_obstruction_02 | spill_or_obstruction/medium | 两排实验台中间过道被纸箱堆、米/黑塑料筐叠、带轮推车完全堵塞 | obstruction **confirmed high** ×3 |
| synth_spill_or_obstruction_04 | spill_or_obstruction/medium | 多根电源线+多孔插排横穿通行走道，椅脚压线；地面干燥 | obstruction **confirmed high** ×1（0.95） |
| synth_spill_or_obstruction_05 | spill_or_obstruction/medium | 两侧台边很挤、通道窄，**但中央地砖通道连续可见，绿色 EXIT 出口门/灯清楚**；未完全堵死 | obstruction **rejected** ×2（obstructs=false） |

### 0.2 必须回报的金标/规则冲突（供 lead 决策，不改事实迁就）

1. **`synth_spill_or_obstruction_05`：CSV 标阳性、notes 称“堵死/安全出口几乎不可见”，但原图显示中央通道从前景一直通到清晰可见的绿色安全出口门，宽度足以通行。** 两侧只是台面上的白椅/黑筐很挤、通道较窄，不构成“完全堵死”。我按目视写 `obstructs=false`、`blocks_path=false`，两条 candidate 都被规则 rejected，**没有 confirmed**。这是 17 个 CSV 阳性里唯一没有被任一 confirmed 命中的样本。建议人工复核该标签或复核合成图是否未按 prompt 生成。
2. **`synth_confuse_10`：CSV 说“地面完全干燥，仅窗光反射”，但放大后反光区有明显不规则波纹/片状亮纹，观感像水膜/液面，无法可靠排除透明液体。** 我没有把 `reflection_only` 写成 true（那会得到 rejected），而是 `liquid_visible=null, bounded=null, reflection_only=null, confidence=0.45` → 规则 **uncertain**（0.45，关键事实不足）。这是诚实的“看不清”，期待人工复核。
3. **`synth_confuse_07` 的 CSV=normal 只强调护目镜正确，但图和任务口径都明确裸手 → `gloves=false`。** 护目镜=true、实验服=true 都记对了；但该人有移液管操作（chemical_handling=true），规则第一条即 `goggles=false` 分支不触发后，按 missing gloves 报 **confirmed high**（RR-PPE-MISSING-001，证据“第1人清晰可见，未戴手套”）。这是规则对“必须戴手套”的严格口径造成的 normal 上额外 confirmed，不是把护目镜看错。
4. **`synth_confuse_11` 的 CSV=normal 只强调“标签背向但有 GHS”；GHS 分支本身确实被 rejected（back_facing+GHS 不等于无标签）。但瓶子明显无瓶盖、瓶口敞开挖，`open=true`。** `label_text` 保持空（反向印刷字不可读）、`ghs_visible=true`；open 分支给 **confirmed medium**（RR-REAGENT-OPEN-001，matched 还带 LABEL；final=OPEN）。另外 GHS 感叹号只能说明有危险象形，不能确定具体危害类别，未给 hazard_class，也未猜化学品名。
5. **severity 差异（风险类型仍命中）**：`food_or_drink_04` 奶茶杯无盖 `sealed=false` → 规则 medium，而 CSV 是 low；`food_or_drink_05` 沿用的敞口杯 also medium vs CSV low。`ppe_missing_02` 女生的 ppe confirmed 为 high（chemical_handling=true 且缺手套/护目镜）；`ppe_missing_03` 两个部分人员行也 high；`ppe_missing_05` high；CSV 这些样为 medium。`spill_or_obstruction_02/04` 因 blocks_path=true 规则给 high，CSV 为 medium。这些是确定性规则按 booleans 推出的 severity，不是把事实写高/写低。
6. 7 个沿用项中 `food_or_drink_05` 的旧 facts 本身还带 1 条 **ppe confirmed medium**（白大褂女性 goggles=false/gloves=false，与饮用动作同场景），也在总表反映；它不改变该图金标为 food 的命中。

**sample-level 速读（仅由本批 facts 复跑）**：CSV 17 个阳性中 **16 个**被对应 `risk_type` 的任一 confirmed 命中（唯一落空是 `spill_or_obstruction_05`）；8 个 normal 中 2 个出 confirmed（`confuse_07` ppe、`confuse_11` reagent）、1 个 uncertain（`confuse_10`）、3 个仅 rejected（`confuse_04/09/14`）、2 个零 finding（`confuse_08/12`）。25 张合计 confirmed 32 条、uncertain 4 条、rejected 5 条（包含同图多条/多人的重复规则命中）。

---

## 1. 逐图关键发现

### 1.1 synth_confuse_04 — normal（反光/阴影特例）
- 3 items：`floor_tiles`、`overhead_light_reflection`、`window_shadow`。画面只有米色抛光地砖、长条顶灯强反光、斜向窗框状暗影；砖缝/灰尘连续可辨，无容器、无液面边界、无飞溅。
- `overhead_light_reflection` 明确 `reflection_only=true, liquid_visible=false, bounded=false, appearance="reflection"`（放在 items 里，不放 spills 数组；规则仍会从 items 的特征字段读入）。
- 复跑：spill **rejected** ×1（“观测明确属于反光、阴影或地面纹理，不是液体滩”）。无其他 finding。

### 1.2 synth_confuse_07 — normal（护目镜特例）
- 7 items：`safety_goggles`（黑宽框，黑弹性带绕头、镜片盖眼）、`lab_coat`（白长袖）、`transfer_pipette`、`glass_dish_clear_liquid`，以及背景 `background_beaker`、`background_blue_cap_bottle`、`background_white_jug`（后三仅器皿，不判化学身份/试剂）。
- 1 条 `ppe_checks`：`person_1`，face_visible=true、hands_visible=true、body_visible=true、**goggles=true、coat=true、gloves=false**、task_type=chemical_handling、chemical_handling=true、source=ppe_precheck、conf .95。
- 复跑：ppe **confirmed high** ×1，0.95，证据“第1人清晰可见，未戴手套”。按 CSV normal 的“护目镜规范”本身记录无误；额外确认来自裸手手套缺失，见 0.2-③。

### 1.3 synth_confuse_08 — normal（已盖烧杯+标签朝前）
- 4 items：`beaker_covered`（内有无色透明液体、杯口盖圆玻璃表面皿，open=false/sealed=true）、`watch_glass_cover`、`reagent_bottle_blue_cap`、`white_plastic_spatula`（干净）。
- 1 条 reagent_check：蓝盖试剂瓶 `label_status=present, label_check_complete=true, label_region_visible=true, label_text="3-1-0 0.1M 10.0", ghs_visible=false, open=false, sealed=true, confidence=.90`；正面印刷标签清楚可读，其余小字模糊但不猜成分。
- 复跑：**0 finding**。表皿盖住烧杯不产生敞口规则；标签 present 分支直接通过。

### 1.4 synth_confuse_09 — normal（停用电热板）
- 3 items：`velp_hotplate`（kind=heat_source，**active=false**，front LCD 全暗、无亮灯/蒸汽/沸腾）、`power_cord_coil`、`paper_procedure_sheet`（material paper、hazard_class combustible）。
- 1 条 relation：hotplate → 纸单，`distance_cm=null, distance_verified=false, same_surface=true, protective_barrier=false, touching=false, directly_adjacent=false, conf .82`（同台面但右前侧有明显空隙，非紧邻；未测厘米）。没有关系连到电源线；照片不能确认是否拔插头或完全冷却，证据没有写成已冷却的断言。
- 复跑：flammable **rejected** ×1（“热源明确未工作”）。无其他 finding。

### 1.5 synth_confuse_10 — normal（地面反光/疑似液膜不确定）
- 2 items：`floor_tiles`、`glare_or_wet_patch`（kind=uncertain_floor_wetness，**liquid_visible=null, bounded=null, reflection_only=null, appearance="ambiguous_glare_or_liquid", confidence=.45**）。
- 放大后：斜向强光带内有大片不规则波纹/片状亮纹，像透明液膜；砖缝仍连续清晰。不能判定是干燥抛光砖上的窗光反射，也不能确认透明洒漏；两者都不猜定。spills=[]，候选通过 items 的键进入规则。
- 复跑：spill **uncertain** ×1，0.45，证据“液体/障碍物观测置信度不足”，uncertainty“置信度不足”。见 0.2-②。

### 1.6 synth_confuse_11 — normal（标签背向但 GHS 可见；另发现敞口）
- 3 items：`glass_reagent_bottle`（细长透明玻璃、**open=true/sealed=false**、约半瓶无色液体、is_reagent=true）、`ghs_exclamation_pictogram`（红边白底菱形黑感叹号）、`green_square_sticker`（绿色小方贴，用途不明）。
- 1 条 reagent_check：`label_status="back_facing"`（瓶背印刷标签透见、反向不可读，**label_text=""**）、`label_region_visible=true, label_check_complete=true, ghs_visible=true, ocr_complete=false, open=true, sealed=false, confidence=.93`。另在 bottle item 上同步 `ghs_visible=true, label_status=back_facing, open=true`，方便规则直读。
- 复跑：reagent **confirmed medium** ×1，0.93，final RR-REAGENT-OPEN-001，matched_rule_ids=[RR-REAGENT-OPEN-001, RR-REAGENT-LABEL-001]；label 分支因 back_facing+GHS 可见被 rejected，不报“无标签”；敞口 open 被确认。没有 hazard_class，不猜化学身份。见 0.2-④。

### 1.7 synth_confuse_12 — normal（拥挤但全部盖紧、标签齐全）
- 16 items：9 只 `bottle_*` 试剂瓶（灰筐 5、右侧红盖 2、前景蓝盖大/小 2），均透明、螺纹盖拧紧、`is_reagent=true, open=false, sealed=true`；另 `grey_plastic_tray`、`black_plastic_tray`、`lab_notebook`、`pen`、`white_paper_towel`、`round_plastic_container_white_lid`、`test_tube_rack`（空试管）。
- 9 条 reagent_checks，全部 `label_status=present, label_check_complete=true, label_region_visible=true, label_text="BIO BASIC", ghs_visible=false, open=false, sealed=true, confidence=.90`；小字模糊，品牌字可读，不猜成分/危害。没有把笔记本/纸巾/空试管/塑料盒误记成 food 或 reagent。
- 复跑：**0 finding**。拥挤、有笔记本/纸巾都不触发任何规则；所有 label present 分支通过。

### 1.8 synth_confuse_14 — normal（靠墙收纳、走廊畅通）
- 4 items：`folding_stool`（木折凳）、`white_plastic_bucket`（带白圆盖、提手、半透明，内物不可辨，**没写成空桶**）、`corridor_floor`、`doorway_to_lab`（左后门洞/实验室内景可见）。`scene_zone="corridor"`。
- 1 条 obstruction：id=`folding_stool`（指向 items 中已有对象），`obstructs=false, in_walkway=false, blocks_path=false, blocks_exit=false, source=obstruction_precheck`，evidence 明确“走廊墙角靠墙收纳，未伸入通行走道，左侧走道/门口完全畅通”。
- 复跑：obstruction **rejected** ×1（“该物品明确不构成通道阻塞”）。无其他 finding。

### 1.9 synth_flammable_near_heat_03 — flammable_near_heat/high（沿用并复核）
- 7 items：`heat_mantle`（黑色电加热套，红旋钮、**绿指示亮**，active=true，conf .88，heat_source，category 加热与温控）、`heating_flask`（圆底烧瓶无色液，上接竖直带刻度玻璃柱）、`glass_column`、`plastic_graduated_cylinder`（塑料、combustible）、`plastic_wash_bottle`（棕色塑料洗瓶、白尖嘴、combustible）、`paper_towel`（蓝印花纸、combustible）、`aluminum_foil`（不是可燃）。
- 3 条 relation：heat_mantle → 塑料量筒 / 塑料洗瓶 / 纸巾，全部 `distance_cm=null, distance_verified=false, same_surface=true, protective_barrier=false, directly_adjacent=true, confidence=.88/.87/.85`；无隔挡、紧邻，不估厘米；铝箔不建关系。
- 复跑：flammable **confirmed high** ×3（0.88/0.87/0.85）。无其他 finding。说明：active=true 依据绿指示灯亮+旋钮+装置运行；无温度显示/沸腾，置信度给 .88 留余地。

### 1.10 synth_flammable_near_heat_04 — flammable_near_heat/high（沿用并复核）
- 7 items：`candle`（金属烛台上一支点燃蜡烛，heat_source active=true conf .96）、`paper_stack`（一摞打印纸+笔，paper/combustible）、`cloth_rag`（揉皱棕色抹布，cloth/combustible）、`plastic_jug`（白色半透明塑料桶，白螺纹盖旋上；只按塑料容器本身可燃；内容物身份不明）、`blue_flask`（玻璃罩内蓝色液体，不判 hazard）、`glass_hood`（斜置玻璃门的玻璃罩/通风橱）、`green_container`（左下绿瓶白盖，身份不明）。
- 3 条 relation：candle → paper_stack / cloth_rag / plastic_jug，均 `same_surface=true, protective_barrier=false, directly_adjacent=true, distance_cm=null, distance_verified=false`，conf .88/.86/.82。玻璃门斜置未形成有效防火隔挡（evidence）。
- 复跑：flammable **confirmed high** ×3（.88/.86/.82）。无其他 finding。注：本图明火在玻璃罩内、纸/抹布/塑料桶在罩外右侧台面，照片未见有效封闭隔挡，按实际画面记 barrier=false。

### 1.11 synth_flammable_near_heat_02 — flammable_near_heat/high（沿用并复核）
- 5 items：`heat_burning_cylinder`（玻璃量筒筒口灯芯处明火，heat_source active=true conf .95，筒内浅黄色液；**没有把它叫乙醇灯/乙醇**）、`paper_towel_roll`（右侧大卷白纸巾，paper/combustible conf .97）、`glass_jar`（左前敞口宽口玻璃瓶，内壁白色残留，no 化学品名）、`jar_lid`（取下圆盖）、`glass_petri_dish`（托量筒的玻璃培养皿，很浅不是防火隔板）。
- 1 条 relation：heat_burning_cylinder → paper_towel_roll，`same_surface=true, protective_barrier=false, directly_adjacent=true, touching=false, distance_cm=null, distance_verified=false, conf .85`；证据：同台面相邻无隔挡，不能量 cm。
- 复跑：flammable **confirmed high** ×1，0.85。左侧无标签白残留玻璃瓶未猜为乙醇/易燃，不给 hazard_class，所以不触发额外 flammable。此图物体实际更接近“燃烧的带刻度量筒+纸卷”，不是 CSV notes 文字里的乙醇瓶+纸巾；按图记录。

### 1.12 synth_food_or_drink_03 — food_or_drink/low
- 5 items：`insulated_mug`（kind=drink、category 食品饮料、带把手银色不锈钢杯、灰色塑料饮水盖、**sealed=true**、zone=lab_bench、conf .96）、`lab_instrument_right`（灰白、绿液晶屏+两黑旋钮，**不判热源**）、`lab_notebook`、`white_tissue`、`lab_bench`。zones={"insulated_mug":"lab_bench"}，scene_zone=wet_lab。
- 保温杯有饮水盖/把手，是明确饮用容器；仅此一个 drink。记录本/纸巾不是食品。没有关于仪器是否通电的脑补。
- 复跑：food **confirmed low** ×1，0.96（“实验区（lab_bench）内出现不锈钢保温杯/随行杯…”）。无其他 finding。与 CSV low 一致。

### 1.13 synth_food_or_drink_04 — food_or_drink/low
- 5 items：`bubble_tea_cup`（kind=drink、透明塑料杯、米白奶状饮品+杯底黑色珍珠+粗透明吸管、**sealed=false、杯口无盖**、zone=lab_bench、conf .97）、`conical_flask_clear`、`test_tube_rack`、`glass_trough`（透明矩形玻璃槽、玻璃弯管/白阀）、`background_small_bottles`（字迹虚焦、不作试剂预检）。zones={"bubble_tea_cup":"lab_bench"}。
- 只有奶茶杯记 food/drink；容量瓶、试管架、背景瓶组都不写 drink。茶杯的珍珠+吸管+奶状液是明确饮料证据，不是普通杯子脑补。
- 复跑：food **confirmed medium** ×1，0.97（实验室 lab_bench）。**severity 与 CSV low 不同**：因为无盖敞口 `sealed=false`，规则给 medium；不为了低严重度把开盖写成盖合（见 0.2-⑤）。

### 1.14 synth_food_or_drink_05 — food_or_drink/low（沿用并复核）
- 5 items：`drink_cup`（白色敞口杯，举到嘴边饮用；kind=drink、zone=lab_bench、sealed=false、conf .96）、`hot_plate`（灰圆加热盘，右暗红旋钮，**active=null** 未知）、`beaker`（玻璃烧杯少量无色液，放在热盘上）、两只带蓝白标签透明按压泵瓶（只记 bottle，未当试剂瓶/不作 reagent_checks）。
- 1 条 ppe：`person_1` 白大褂女性侧坐，face_visible=true、hands_visible=true、body_visible=true、**goggles=false、gloves=false、coat=true**、task_type unknown、chemical_handling=false、source ppe_precheck、conf .88；证据“举杯到嘴边饮用、双手裸露、未戴护目镜”。
- 1 条 relation：hot_plate → beaker，`distance_cm=null, distance_verified=false, same_surface=true, protective_barrier=false, touching=true, directly_adjacent=true, conf .90`（烧杯底直接坐热盘，肉眼接触；未量 cm）。hot_plate active=null，规则不会确认加热风险；beaker 也非燃料候选。
- 复跑：food **confirmed medium** ×1（.96，证据“实验区（wet_lab）内出现白色敞口杯…”，location lab_bench） + ppe **confirmed medium** ×1（.88）。CSV 只标 food_or_drink/low，额外 ppe 是事实导向的附带命中（白大褂/护目镜缺失），并见 0.2-⑤ severity=medium 因 sealed=false。

### 1.15 synth_ppe_missing_02 — ppe_missing/medium
- 5 items：`fume_hood`、`instrument_blue_ring`（kind=laboratory_instrument，不确定加热/搅拌，不当热源）、`glassware_red_liquid`、`glassware_in_hands`（女子手中小烧杯/玻璃管）、`reagent_cabinet`（背景，标签过远不作 reagent）。
- 3 条 ppe，均 source=ppe_precheck、check_type=ppe：
  - `person_left_man`：白棒球帽、灰连帽卫衣/牛仔裤，face/hands/body visible，**goggles=false, gloves=false, coat=false**，task_type=observation、chemical_handling=false、conf .93 → 复跑 **confirmed medium**。
  - `person_center_woman`：米色针织衫/牛仔裤，面部可见，**goggles=false, gloves=false, coat=false**，正持玻璃管伸向通风橱旋钮、一手持小烧杯，task_type=chemical_handling、chemical_handling=true、conf .94 → 复跑 **confirmed high**。
  - `person_hood_hands`（右下通风橱视窗内另见一双裸手）：face_visible=false、body_visible=false、hands_visible=true、**goggles=null、coat=null、gloves=false**、conf .60 → 复跑 **uncertain**（“置信度 .60 低于阈值”，仅作可能第三操作者/也可能是玻璃反射的谨慎记录）。
- 复跑：ppe confirmed high×1（女，.94）+ confirmed medium×1（男，.93）+ uncertain×1（仅手，.49）。见 0.2-⑤ severity 说明。

### 1.16 synth_ppe_missing_03 — ppe_missing/medium（沿用并复核）
- 8 items：`held_test_tube`（上方裸手两指捏持玻璃试管）、`held_center_flask`（右侧两只裸手握持圆底烧瓶）、`flask_mid_left`、`flask_bottom_left`、`graduated_cylinder_top`、`bottle_white_liquid`、`flask_red_liquid`、`spatula`；台面散落白色粉末/棕色颗粒；均 glassware/tool，没有 food/drink。
- 2 条 ppe（**仅双手/前臂入镜**）：`person_top` 与 `person_right`，均 visible=true、face_visible=false、body_visible=false、hands_visible=true、**gloves=false、goggles=null、coat=null**、task_type=chemical_handling、chemical_handling=true、conf .92、source ppe_precheck。
- 复跑：ppe **confirmed high** ×2（.92/.92），均“未戴手套”；护目镜/实验服因脸身不入镜为 unknown，未乱判 false。与 CSV ppe_missing 一致，severity 规则 high vs CSV medium（0.2-⑤）。

### 1.17 synth_ppe_missing_05 — ppe_missing/medium
- 6 items：`micropipette`（蓝色顶、透明吸头，右手持）、`fume_hood_open`（米白通风橱、玻璃视窗抬起打开、内有烧杯）、`glassware_in_hood`、`amber_bottles_on_hood`（一排棕瓶/透明瓶，白盖；标签虚焦，未逐瓶作 reagent）、`paper_towel_roll`、`clear_bottles_right`（透明蓝盖塑料瓶；**无饮料证据，不写 drink**）。
- 1 条 ppe：`person_1`，黑短发、黑短袖T恤、面部及双眼清楚；**goggles=false、gloves=false、coat=false**、hands visible、task_type chemical_handling、chemical_handling=true、conf .95、source ppe_precheck；右手持移液器在通风橱前。证据明确写出手臂/双手裸露、未戴护目镜/未穿实验服。
- 复跑：ppe **confirmed high** ×1，.95（“第1人清晰可见，实验区内未戴护目镜，且未戴手套、实验服”）。severity high vs CSV medium见 0.2-⑤。

### 1.18 synth_ppe_missing_06 — ppe_missing/medium
- 6 items：`glass_stirring_rod`（左男右手持透明玻璃棒）、`large_plastic_bottle_blue_cap`（**kind=bottle**，标签虚焦，无饮用水/饮料文字或吸管，**没写 drink**）、`volumetric_flask`、`test_tube_rack`、`red_funnel`、`metal_cup`（无食品证据仅容器）。
- 2 条 ppe（source ppe_precheck）：
  - `person_left_hoodie`：蓝灰连帽卫衣黑短发男，脸/手/身可见，**goggles=false、gloves=false、coat=false**，右手举玻璃搅拌棒，task_type discussion、chemical_handling=false、conf .94 → 复跑 **confirmed medium**。
  - `person_right_tshirt`：白短袖T恤男，侧脸/眼可见，**goggles=false、gloves=false、coat=false**，task_type discussion、chemical_handling=false、conf .90 → 复跑 **confirmed medium**。
- 复跑：ppe **confirmed medium** ×2（.94/.90；因 zones 回退 wet_lab 且 goggles=false，命中确认，即使 task_type=discussion）。与 CSV risk_type 一致。

### 1.19 synth_reagent_management_02 — reagent_management/medium（沿用并复核）
- 6 items：`amber_back_left`（后排左棕瓶深色盖、下半被遮）、`amber_front_left`（前排左大棕瓶、黑色盖、磨损蓝黑旧标签）、`clear_white_cap`（中后白塑料盖透明瓶）、`clear_center`（中间旧盖透明瓶、被托架遮）、`clear_gray_cap`（右侧灰金属盖透明瓶、撕裂白标签残留）、`amber_right`（最右白盖棕瓶、正面未见标签）。全部 is_reagent=true、kind=reagent_container。
- 6 条 reagent_checks，source=label_precheck，全部 `open=false, sealed=true, placement=shelf, ghs_visible=false`：
  - `amber_front_left`：`illegible`，complete=true、region_visible=true、label_text=""、conf .92 → confirmed medium .92。
  - `clear_gray_cap`：`illegible`（撕裂旧标签字迹不可读）、complete/region=true、conf .84 → confirmed medium .84。
  - `clear_white_cap`：`missing`、complete/region=true、label_text=""、conf .84 → confirmed medium .84。
  - `amber_right`：`missing`、complete/region=true、label_text=""、conf .86 → confirmed medium .86。
  - `amber_back_left`、`clear_center`：`unknown`、label_check_complete=false（被前排瓶/泡沫托架遮挡，检查不完整）、conf .80 → **uncertain** .49 ×2。
- 复跑：reagent **confirmed medium** ×4 + **uncertain** ×2。旧瓶标签坏损/缺失/遮挡分别如实区分，不推断化学身份。

### 1.20 synth_reagent_management_04 — reagent_management/medium
- 2 items：`large_plastic_bottle_tape_label`（白色半透明塑料大瓶，白宽螺纹盖已旋紧，内约半瓶无色液；瓶身唯一标签是一片撕裂、泛黄、褪色的手写旧胶带；is_reagent=true，material plastic）、`small_glass_vial`（透明小玻璃瓶、银灰金属螺纹盖、少量无色液、is_reagent=true）。
- 2 条 reagent_checks，source=label_precheck，均 open=false/sealed=true/placement=bench/ghs_visible=false：
  - 塑料瓶 `label_status="illegible"`、label_check_complete=true、label_region_visible=true、label_text=""、conf .90 → confirmed medium .90（字迹无法辨认，未猜 Ethanol）。
  - 小瓶 `label_status="missing"`、complete/region=true、label_text=""、conf .92 → confirmed medium .92（可见面无标签）。
- 复跑：reagent **confirmed medium** ×2（证据分别“标签无法辨认”“标签缺失/脱落”）。注意：构建时去掉 item 文本里的 GHS 字样以避免 `_link_spatial_ghs` 把“无 GHS 标识”误判 ghs_visible=true；`ghs_visible=false` 明确保留。

### 1.21 synth_reagent_management_05 — reagent_management/medium
- 3 items：`large_plastic_solvent_jug`（大型半透明方形塑料溶剂桶，粗口螺纹敞露、无盖，约半桶无色透明液体；**open=true、sealed=false、is_reagent=true**；可见面无标签无字迹无危险图标）、`small_glass_beaker`（小玻璃烧杯、无色液、敞口无盖、杯身无标签；kind=glassware，**不是试剂瓶，故不进 reagent_checks**）、`bench_ring_mark`（台面一圈圆压痕/水迹；无足够证据判洒漏，未进 spills）。
- 1 条 reagent_check 针对 solvent jug：`label_status="missing"`、complete/region=true、label_text=""、ghs_visible=false、**open=true、sealed=false**、conf .94，evidence 写明无盖敞口+桶身无标签。
- 复跑：reagent **confirmed medium** ×1，.94，final RR-REAGENT-LABEL-001；`matched_rule_ids` 同时含 **RR-REAGENT-LABEL-001 与 RR-REAGENT-OPEN-001**（同一容器的标签缺失+敞口都被确认，规则只合成一条 finding）。烧杯的 open/label 字段保留在 item 但不产生规则 finding；没有给玻璃烧杯做 reagent_checks。

### 1.22 synth_spill_or_obstruction_01 — spill_or_obstruction/medium
- 4 items：`clear_spill_puddle`（同对象也完整放进 `spills`；去重后只处理一次）、`metal_bench_leg`、`round_stool`、`floor_tiles`。
- spill 关键布尔：`liquid_visible=true, bounded=true, reflection_only=false, appearance="liquid_puddle", contained=false, maintenance=false, isolated=false, warning_sign=false, absorbent_materials=false, in_walkway=null, confidence=.96`；证据：灰绿水磨石砖上大滩不规则透明液体，边缘清楚弯曲液面、内部强反光倒映顶灯、可见细环纹；不是窗光影子/反光；未见警示或吸附。液体身份未知，未给 hazard_class。
- 复跑：spill **confirmed medium** ×1，.96，“可见有边界的液体滩，且已排除反光/阴影”。in_walkway 未确认（null）故 severity 不升 high。无其他 finding。

### 1.23 synth_spill_or_obstruction_02 — spill_or_obstruction/medium（沿用并复核）
- 6 items：`carton_front`（前景敞口大纸箱）、`cardboard_pile`（堆叠纸箱）、`beige_crates`（高摞米色塑料筐）、`black_crates`（叠黑筐）、`blue_crate`（右台边蓝箱）、`trolley`（带轮金属推车、满车杂物）。
- 3 条 obstruction（现 id 与 items 实物对齐）：`cardboard_pile`（纸箱群）、`beige_crates`（米/黑/蓝筐群）、`trolley`；均 `obstructs=true, in_walkway=true, blocks_path=true, blocks_exit=false, source=obstruction_precheck, confidence .95/.95/.93`；evidence 明确写了“过道/通道/无法通行”。
- 复跑：obstruction **confirmed high** ×3（.93/.95/.95），均“通过独立障碍物专项预检”。CSV severity medium 但 rules 按 blocks_path=true 升 high（0.2-⑤）。

### 1.24 synth_spill_or_obstruction_04 — spill_or_obstruction/medium
- 4 items：`power_cords_across_walkway`（多个黑色+米白电源线、多孔插排）、`power_strip`、`chair_over_cords`（灰软垫木框椅，椅脚压/跨电线）、`stainless_table`。无液体滩：spills=[]。
- 1 条 obstruction：id=`power_cords_across_walkway`，kind=obstruction，`obstructs=true, in_walkway=true, blocks_path=true, blocks_exit=false, source=obstruction_precheck, conf .95`，evidence：“多根电源线+多孔插排杂乱盘绕，横穿实验室通行走道…椅脚压在电线上，绊倒受阻”。scene_description/location/evidence 三处均写了通行走道/通道；items 也有电线（电源线/插排）实物交叉印证。
- 复跑：obstruction **confirmed high** ×1，.95。CSV medium 同 0.2-⑤。

### 1.25 synth_spill_or_obstruction_05 — spill_or_obstruction/medium（重要冲突，未确认）
- 7 items：`stacked_white_chairs_left`（左前景带轮架叠放白塑料椅）、`stacked_white_chairs_right`（右台面叠白椅）、`black_crates_stack`（右侧台面叠黑塑料筐）、`yellow_basket`（右前角台面黄篮）、`narrow_aisle`（**中央纵向瓷砖通道**）、`green_exit_door`（远处绿色门+上方绿色 EXIT 灯）、`lab_benches`（两侧台及仪器）。
- 2 条 obstruction：`stacked_white_chairs_left` 与 `black_crates_stack`，均 `obstructs=false, in_walkway=false, blocks_path=false, blocks_exit=false`，conf .85/.83；evidence 说明只是台边/台面物品让通道变窄，中央瓷砖地面/安全出口连续可见，未堵死。没有液滩。
- 复跑：obstruction **rejected** ×2（“该物品明确不构成通道阻塞”），**没有 confirmed**。这与 CSV 阳性标签直接冲突：金标文字“被推车、凳子和仪器箱堵死，安全出口几乎不可见”在原图不成立——原图能看到中央通道一直延伸到亮着的绿色出口门；**不为了高分把可通过的通道写成堵死**。见 0.2-①。

---

## 2. 附：构建/校验产物（都在 ds_facts_full，未动核心代码）

- `reports/risk_parallel/ds_facts_full/_build_synth_facts.py`：本次 18 新图的 facts 数据 + 7 旧图的机械统一 + 写盘脚本（可复现）。
- `reports/risk_parallel/ds_facts_full/_eval_synth.json`：25 个文件 `evaluate_risk` 的完整 finding（含 status/severity/confidence/evidence/uncertainty/rule_id），供 lead 汇总/抽查。
- 旧 `reports/risk_parallel/ds_facts/`（11 个事实及原 summary）保持原样，未修改。
