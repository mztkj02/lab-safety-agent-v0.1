# v2 条件漏报（FN）逐个分诊报告

分析方法：只读分析。证据均来自 `reports/risk_parallel/full43_api/multi/<sample>_report.md` 的 `risk_facts` JSON 段、`src/risk_rules.py`（/engineering 引用行号）与 `src/agents.py` 的当前实现。未跑任何新 API，未改任何核心代码。

---

## 0. 结论先行

- v2 口径：22 正条件、TP 13 / FP 4 / FN 9，FN 率 40.91%（`full43_v2.md`）。<10% 的门槛 = FN ≤ 2。
- 9 个 FN 中 **3 个是标签冲突**（14829613、4031319、7230876，见 `label_conflicts.md`）：图像证据与金标准"未戴护目镜"相反或不可判（俯拍无面部/实际佩戴透明防护镜）。工程侧不可修、也不允许强行 confirmed——本报告建议走标签裁决（`label_conflicts.md` 结论）。
- 剩余 **6 个工程 FN**，按可修性排序：reagent_02 ≈ spill_02（确定性规则 bug，可离线单测复现）> ppe_missing_03 > flammable_02 > food_05 > flammable_03（感知词汇覆盖，较难）。
- **关键结论：仅靠工程手段，<10% 在数学上不可达。**
  - 路径 B（纯工程）：即使 6 个工程 FN 全部修复，3 个标签冲突 FN 仍在分母 22 内 → 下限 3/22 = 13.6% > 10%。
  - 路径 A（标签裁决 + 工程）：3 个冲突样本按 `label_conflicts.md` 改判（回 v1 口径）后，条件数 22→19；需修复 ≥4 个工程 FN 才到 ≤2/19（10.5% 边界，建议修到 2 个以内 → 修复 5 个时为 1/19 = 5.3%✓）。
  - 建议：双口径并行上报——v2 原口径如实 40.91%→工程后 ~18-22%+"3 个待裁决"；裁决口径（v2-fixed）工程后可达 <10%。

---

## 1. 优先级排序总表

| # | 样本 | 风险类 | 定位 | 可修性 | 修法层 | 预计修复概率 |
|---|------|--------|------|--------|--------|--------------|
| 1 | synth_reagent_management_02 | reagent | 规则侧 bug：孤立 label_precheck 行未挂接 | 高 | risk_rules.py（确定性） | ~90% |
| 2 | synth_spill_or_obstruction_02 | spill | 规则侧 bug：行自身位置未参与 corroborate 判定 | 高 | risk_rules.py（确定性） | ~85% |
| 3 | synth_ppe_missing_03 | ppe | 感知管线：zoom 见人但无结构化行时不触发 ppe 补查 | 中高 | agents.py（1 处触发条件） | ~65% |
| 4 | synth_flammable_near_heat_02 | flammable | 双侧：预检 relation 偶发缺失距离 + 规则无 bbox 兜底 | 中 | risk_rules.py | ~55% |
| 5 | synth_food_or_drink_05 | food | 感知管线：完全无 food 补查通道（规则侧已就绪） | 中 | agents.py（新增 1 个补查任务） | ~55% |
| 6 | synth_flammable_near_heat_03 | flammable | 感知词汇：塑料量筒/洗瓶被描述为"透明液体容器"未进入燃料候选 | 低 | agents.py 提示词（效果无保证） | ~25% |
| 7 | 14829613 | ppe | 标签冲突（裁剪无面部，verdict 记 goggles=false 不可靠） | 不可修 | 标签裁决 | — |
| 8 | 4031319 | ppe(+FP) | 标签冲突（实际佩戴透明防护镜） | 不可修 | 标签裁决 | — |
| 9 | 7230876 | ppe | 标签冲突（两人均佩戴） | 不可修 | 标签裁决 | — |

预计可修复：工程 FN 6 个中 4–5 个（前 5 项里落空 1 个左右）；6 个全部修复的概率低（flammable_03 感知瓶颈）。

---

## 2. 逐 FN 分诊明细

### 2.1 synth_reagent_management_02（reagent FN — 优先级 1，确定性 bug）

**现有证据（已从 report 核实）**：紧凑恢复路径（首次结构化感知失败）拿到的 `reagent_checks` 事实是**完整且高质量**的：
```
bottle_1: label_status=missing, check_type=label, source=label_precheck,
          label_check_complete=true, label_region_visible=true,
          ghs_visible=false, label_text="", sealed=true, placement=shelf, confidence=1.0
bottle_2: label_status=illegible, 其余同上
```
items 侧有 3 个判断为试剂属性的瓶子，但 id 是 `inst_9d80b4f4dc5750a5`（棕色玻璃瓶）等实例 id。

**缺失事实 / 根因**：`_link_reagent_checks`（risk_rules.py ~560–619）按 `item_id` 精确匹配挂接。恢复路径调用 `_inspect_missing(..., {"items": []}, ...)`（agents.py:1061–1064）时传入空物品清单，模型只能自行发明 `bottle_1/bottle_2` 作为 check id，与 items 的 `inst_*` id 永远对不上 → 高质量标签事实成为"孤立行"，没有任何 item 承载它们 → RR-REAGENT-LABEL-001 无 trusted 事实，无候选生成。

**最小改动**（两个互补选项，建议都做）：
1. **规则侧（主修）**：`_reagent_rule` 增加孤立 label 行兜底——`reagent_checks` 中 `label_status ∈ {missing, detached, illegible}` 且 `label_check_complete=true` 且 `label_region_visible=true` 且 `ghs_visible` 非 true 且置信度 ≥0.7 且 source ∈ TRUSTED_LABEL_SOURCES，但按 item_id 匹配不到任何 item 时，直接以该行本身作为观测对象出 confirmed 候选（evidence chain 记入完整行 + "孤立预检行"来源）。
2. 感知侧（辅助）：恢复路径 prompt 明确"reagent_checks 的 item_id 必须与你在 extra_items 输出的 id 完全一致"。

**误报风险**：低。confuse_11/12（标签可读/GHS 可见）走的是 label_status=positive / ghs_visible=true 路径，孤立兜底的门槛明确排除它们。

**所需测试**（对应现有 `test_reagent_label_missing_confirmed_after_complete_dedicated_check:269` 一族）：
- 孤立行（item_id 不在 items）+ missing + complete + region_visible + conf 0.9 → confirmed；
- 同孤立行但 `ghs_visible=true` → rejected（镜像 `test_spatial_ghs_blocks_missing_label_confirmation:805`）；
- 同孤立行但 `label_check_complete=false` 或 `label_region_visible=false` → uncertain（镜像 `test_label_region_invisible_keeps_missing_label_uncertain:834`）；
- 孤立行 conf 0.5 → uncertain；
- 回归：非孤立路径行为不变（`test_reagent_precheck_links_generic_named_bottle:326` 等保持通过）。

---

### 2.2 synth_spill_or_obstruction_02（spill FN — 优先级 2，确定性 bug）

**现有证据**：obstructions 行 box2 事实齐全：`kind=纸箱, location=中间过道, obstructs=true, in_walkway=true, blocks_path=true, source=obstruction_precheck, confidence=1.0`。金标准为纸箱+大件堵在过道。

**根因（已核实代码）**：`_spill_rule` 的障碍物分支（risk_rules.py:1639–1671）：
- `context_text`（:1609–1612）只拼接 `scene_description` + **items** 的文本；
- `path_context`（:1652）在 context_text 里找"通道/过道/门口/出口…"；
- `wall_storage`（:1656）= context_text 含"墙角/墙边/靠墙"且非 path_context；
- `corroborated`（:1657–1660）要求 not wall_storage 且（object_cues 交叉印证 或 dedicated_precheck+path_context）。

本案：障碍物专项预检的行（location="中间过道"）在 facts["obstructions"]，**不在 items** → 它自身的"过道"线索从未进入 context_text；而主感知 VLM 的 items 写了"房间右侧墙边/堆放在墙边" → wall_storage=True → 1663 行 confirmed 门不满足，落入 1668 "障碍物声明缺少场景或物品清单交叉印证"。**专项预检行被另一通道的无关墙边描述毒化。**

**最小改动**：把行自身文本纳入判定：
```python
row_text = _norm(str(row.get("location") or "") + " " + str(row.get("evidence") or ""))
row_path_cue = any(cue in row_text for cue in ("通道", "过道", "门口", "出口", "堵塞", "无法通行"))
path_context = row_path_cue or any(cue in context_text for cue in (...))     # 原清单不变
# wall_storage 判定不变，但 path_context 变成 row_path_cue 优先短路
corroborated 保持原结构：dedicated_precheck + path_context 分支即可放行本案
```
（等效最小写法：`corroborated` 增加一条 `dedicated_precheck and path_impact and row_path_cue`。）

**误报风险**：低，且可回归验证。synth_confuse_14（角落空桶靠墙收纳）的行 location 为"角落/靠墙"，`row_path_cue=False` → wall_storage 依旧毒化 → 不受影响；18471527 护栏同理（护栏在 741 号样本的护栏条件仍走原有 cue 交叉印证）。注意：真实图里"过道"字样只可能由专项预检行写出，主感知 text 不会凭空引入。

**所需测试**：
- 新增：row location="中间过道"、items 文本含"墙边堆放" → confirmed（medium/high 按 blocks_path）；
- 护栏回归：row location="车间一角靠墙"（confuse_14 画像）→ 仍 uncertain/no finding（镜像 `test_wall_corner_storage_blocks_obstruction_confirmation:504`）；
- 护栏回归：非候选物（e.g. 药瓶）即便 location 含"过道"仍被 :1647 候选门槛排除（`test_bottle_is_not_a_path_obstruction_candidate:516`）。

---

### 2.3 synth_ppe_missing_03（PPE FN — 优先级 3）

**现有证据**：俯拍实验台、短袖裸臂倾倒液体、无手套无护目镜。YOLO 0 人；头部裁剪复核报告"1 人，未见明确未佩戴护目镜"（俯视看不到脸 → 正确弃权）。facts 里 `ppe_checks: []`（report 已核实）→ **无 ppe 候选生成**。
**关键事实**：主感知的 scene_description/items 通篇只有烧瓶试管，无"人/手臂/短袖/裸露"等词 → `_missing_precheck_tasks`（agents.py:503–529）中 `ppe_incomplete` 对空列表求值为 False，cue 匹配也失败 → "ppe" 不进入补查任务。

**根因链（已核实代码）**：`_inspect_ppe_zoom`（agents.py:809–829）只在 `any_without_goggles is True` 时才把结果转成结构化行；"见人但面部不可判"只留一句 note，**下游没有任何机制把 zoom 的"见到了 N 人"转化为 ppe 补查任务**。规则侧通道其实已就绪：`_inspect_missing` 的 ppe 指令（agents.py:574–583）会索取 `hands_visible/gloves/chemical_handling`，且 `test_visible_hands_operation_confirms_missing_gloves_without_face:883`、`test_chemical_task_with_visible_bare_hands_confirms_missing_gloves:897` 证明"手部可见裸手 + chemical 上下文 → confirmed"在规则侧现成可用。

**最小改动**（agents.py，1 处触发条件）：`_missing_precheck_tasks` 中，zoom 报告 people>0 但 `facts["ppe_checks"]` 为空（即 zoom 未能结构化）时，把 "ppe" 加入 tasks。需要把 zoom 的 note/people 数回传到该方法（当前 zoom 结果只并进 result/precheck，不进 facts；最小实现：`_inspect_ppe_zoom` 在 people>0 且 any_without_goggles 非 true 时返回 `{"ppe_zoom_people": N}`，或在 result 上打标，`_missing_precheck_tasks` 读 result）。

**误报风险**：中低。触发面是"zoom 见到人但读不到脸"，此时全图 ppe 补查若给出 gloves=true（规范佩戴）则不产生 finding；非 chemical 任务有既有护栏（`test_nonchemical_gloves_only_missing_is_rejected:860`、`test_lab_eye_protection_is_required_across_task_types:850`）。唯一值得注意的是 confuse_07 目前已是 FP（ppe 通道），该改动理论上可能轻微增加同类 FP 面——建议改动后单独复跑 confuse 12 张验证误报数不增。

**所需测试**：
- 纯触发逻辑：构造 facts（ppe_checks 空）+ result 带 zoom people=1 标记 → `_missing_precheck_tasks` 含 "ppe"；ppe_checks 已有可用行时不含；
- 规则侧无需新增（既有 883/897 用例已覆盖确认路径）。

---

### 2.4 synth_flammable_near_heat_02（flammable FN — 优先级 4）

**现有证据**：
- 热源：主感知把酒精灯写成"玻璃量筒…装有黄色液体并有火焰"，kind 已标 heat_source、active=true（report 行 372–405）——`_is_heat` 的火焰条款放行；
- 燃料：`卫生纸卷`（inst_f536224d13f5d297，右上角，conf 0.99）——`名称含"卫生纸" → _inherently_combustible（risk_rules.py:414–417），source=structured_fact ∈ TRUSTED_IDENTITY_SOURCES → 身份 verified、hazard 归一化为 combustible（:660–664 路径）；
- 关系：热源↔纸卷 relation 存在但 `distance_cm=null, distance_verified=false, touching=false, directly_adjacent=false, same_surface=true, protective_barrier=false` → 候选 #1 死于"缺少可靠的非负距离"（:1120 distance gate）。
- 候选 #2（左下玻璃瓶未知液体）"未确认该物品为易燃/可燃物" —— 这是**正确弃权**（无可读标签，:1176–1192 门）。

**根因**：预检 relation 事实偶发缺距离（retry run 中本样本曾 TP，感知方差）；规则侧没有替代距离证据路径。**但两侧 bbox 均在**：热源 (300,150,400,300)、纸卷 (450,100,500,300)，横向间隙 50px ≈ 图宽的 5.5%。

**最小改动**（risk_rules.py `_flammable_rule` 增加几何邻接兜底）：当 `same_surface=true && protective_barrier=false && (distance_cm 为 null 或 distance_verified=false) && 双方 bbox_xyxy 有效 && 框间隙（横/纵，占图宽高比例）≤ 0.10` 时，视同 `directly_adjacent=true`（evidence 注明"像素级紧邻（{gap}px）"）。仍要求热源 active（confuse_09 电热板断电由 active=false 路径拦截）与燃料身份 verified（未知液体一律不受益于此兜底）。

**误报风险**：中低。兜底只对"身份已验证的可燃物 + 活跃热源 + 图像平面紧贴"放行；confuse_09 的热源 inactive；无 mob 场景中可燃物距热源远的图（间隙大）不会被拉近。需在单测里放一个"框间隙 35%"的反例。

**所需测试**：
- gap 5% + 活跃热源 + 卫生纸卷 + null distance relation → confirmed；
- gap 35% → 仍 uncertain（"缺少可靠的非负距离"）；
- `protective_barrier=true` → 不 confirmed；
- 热源 active=false → 无 finding（对齐 `test_heat_active_is_extracted_only_from_direct_observation_cues:628`）。

---

### 2.5 synth_food_or_drink_05（food FN_FP — 优先级 5）

**现有证据**：金标准="穿白大褂女生台边举杯饮用（纸杯咖啡）"。运行输出 confirmed ppe_missing（FP）+ flammable/reagent uncertain，**food 无任何候选**。items 只有 生物安全柜/加热板/烧杯——主感知 prompt 虽有"食品饮料必须 kind=food/drink/beverage"（agents.py:334），模型完全没输出杯子。food 唯一出现在 `evidence_recheck` 的问题清单里（agents.py:1360）——那是复核已确认候选用的，不是感知通道。已 TP 的 food_03/04 是金属保温杯/珍珠奶茶这类大目标。

**缺失事实**：根本没有 `kind=food/drink/beverage` 的结构化行 → RR-FOOD-LAB-001 的 required_facts（risk_rules.py:139–147 已定义）无原料。

**最小改动**（agents.py）：
1. `_inspect_missing` 的 instructions 字典新增 "food" 任务：「检查台面与人员手持物中是否有食品饮料（纸杯/咖啡杯/保温杯/奶茶/饮料瓶/食物），有则在 extra_items 输出 kind=drink/food、location、zone、confidence；非实验区餐饮不输出」；
2. 触发条件：zoom/ppe 通道见到人（沿用 2.3 的标记），或 items/scene 出现 杯/饮用/奶茶/咖啡 线索时，把 "food"并入 tasks。
规则侧零改动（既有 `test_food_in_lab_is_confirmed_and_sealed_is_low:162`、`test_food_in_break_area_is_rejected:177`、`test_food_without_zone_is_uncertain:185` 证明规则已就绪）。

**误报风险**：低。confuse 12 张全是实验室无餐饮样本；非实验区/未知 zone 有既有 rejected/uncertain 护栏。成本：每个"有人"样本 +1 次补查调用（仅触发时）。

**所需测试**：
- 触发逻辑：result 带 people 标记 → tasks 含 "food"；
- 端到端（integration）：构造含 `kind=drink` 行 + zone=lab 的 facts → confirmed（已有用例覆盖规则侧，可只加管线级一条）。

---

### 2.6 synth_flammable_near_heat_03（flammable FN — 优先级 6，最难）

**现有证据**：items 有 加热板（kind=heat_source, active=true）与 "透明液体容器，带盖子"（inst_1f1b…，validation_error=missing_confidence）；relation 加热板↔该容器 `distance_cm=10, distance_verified=true, same_surface=true`（conf 0.5）。金标准注记="加热套工作，旁边塑料量筒与塑料洗瓶紧贴热表面"。

**根因（双层）**：
1. 燃料分类失败：`_flammable_rule` 的燃料候选要求 `_is_reagent || _is_combustible || kind ∈ {liquid, spill}`；该容器 name="透明液体容器，带盖子"、kind=其他仪器、material 为空 → 三者皆不满足 → **燃料列表为空 → 连 uncertain 候选都没生成**（report 风险明细只有 3 个 spill 行，无 flammable 行，已核实）。词表命中串（塑料量筒/塑料洗瓶，risk_rules.py:416）依赖模型说出"塑料量筒"这个词，而 glm-4v 把它描述成了"透明液体容器带盖子/白色管道"。易燃近热专项预检（agents.py:687–701）提示词已点名塑料量筒/洗瓶，仍失败。
2. 即使进了候选，relation confidence 0.5 < MIN_FACT_CONFIDENCE（0.7）与 item confidence 缺失仍会挡确认（:1192）。

**改动方向（收益无保证）**：
- 感知提示词补一句形状语义："带盖/带细嘴的半透明挤压瓶多为塑料洗瓶，带盖圆柱刻度管多为塑料量筒，紧贴热源时按 kind=combustible 输出"——引导词有诱导 FP 风险，必须 confound 于"紧贴活跃热源"前提；
- 规则侧不建议放宽：放宽"未知液体容器"的燃料身份会直接冲击 `test_unknown_liquid_near_heat_is_uncertain_not_flammable:109` 的立场。

**结论**：依赖感知模型词汇能力，单测无法保证修复；**按不可修复预估，修复算惊喜**。误报风险若走提示词路线：confuse_09 由 active=false 拦截，无新规则 FP 面（规则未改）。

**所需测试**（仅当走规则兜底时）：不适用；提示词路线靠 confuse 12 张回归。

---

### 2.7–2.9 三个 PPE 标签冲突 FN（14829613 / 4031319 / 7230876）— 不可修，走裁决

| 样本 | 运行行为 | 图像实况（label_conflicts.md） | 判定 |
|------|----------|-------------------------------|------|
| 14829613 | ppe uncertain（"需要明确 chemical 上下文"），正确弃权 | 裁剪只有手/试剂瓶、无面部 → 无从判 goggles | FN 源于标签 |
| 4031319 | ppe uncertain（另 confirmed reagentManagement FP） | 人员佩戴透明防护镜 | FN_FP 均源于标签；裁决后该样本整条改 TN |
| 7230876 | 无 ppe 候选 | 两人均佩戴防护镜 | FN 源于标签 |

系统行为（uncertain/abstain）在这些样本上是**正确**的；强行 confirmed 需要推翻图像证据，且会连带推高 confuse_07 类 FP。**工程侧无动作**；v1 口径下这 3 张本就是 TN。

---

## 3. FP 现状与改动约束（改动不得回升误报）

v2 当前 FP 4：confuse_07（ppe）、confuse_10（spill）、4031319（reagent）、food_05（ppe）。normal 误报基线 9.52%。

- 2.1 孤立 label 兜底：必须保持 ghs_visible/region_visible/conf 门槛，confuse_11/12 不受影响；
- 2.2 行位置放行：confuse_14/18471527 回归（角落/靠墙行 text 无过道词）；
- 2.3 ppe 补查触发：需复跑 confuse 12 张确认 ppe 通道 FP 不增（confuse_07 已在 FP 名单内，不得再+1）；
- 2.4 bbox 邻接兜底：加间隙上限与 barrier/active 门；confuse_09 由 active=false 拦截；
- 2.5 food 任务：仅"有人"触发，无餐饮 confuse 样本，风险低。

---

## 4. 单测建议清单（按 tests/test_risk_rules.py 现有骨架）

1. `test_orphan_label_precheck_row_with_complete_dedicated_check_confirms`（2.1 主修；附 GHS/低置信/不完整三个反例变体）。
2. `test_reagent_recovery_id_mismatch_uses_orphan_row`（2.1：items 用 inst_* id、checks 用 bottle_1 id 的实际复刻）。
3. `test_obstruction_row_location_overrides_wall_context_poisoning`（2.2；附 confuse_14 画像反例 `test_wall_corner_storage...` 保持通过）。
4. `test_bbox_adjacent_combustible_survives_missing_distance_fact`（2.4；附 gap 35% / barrier=true / inactive 三个反例）。
5. `test_missing_precheck_tasks_includes_ppe_when_zoom_saw_people_without_structured_row`（2.3，纯函数级，tests/test_risk_rules_integration.py）。
6. `test_missing_precheck_tasks_includes_food_when_person_present`（2.5，同上）。
7. 回归护栏（不加新用例，改动后必须复跑）：`test_unknown_liquid_near_heat_is_uncertain_not_flammable:109`、`test_unknown_liquid_without_heat_does_not_create_flammable_finding:157`、`test_wall_corner_storage_blocks_obstruction_confirmation:504`、`test_bottle_is_not_a_path_obstruction_candidate:516`、`test_spatial_ghs_blocks_missing_label_confirmation:805`、`test_food_in_break_area_is_rejected:177`、`test_nonchemical_gloves_only_missing_is_rejected:860`、`test_heat_active_is_extracted_only_from_direct_observation_cues:628`。

---

## 5. 达标路径（给 lead 的决策项）

**路径 A（推荐）：标签裁决 + 工程**
1. 人工裁决 3 个 PPE 标签冲突（14829613、4031319、7230876），按 `label_conflicts.md` 意见改回 v1 口径 → 条件数 19；
2. 工程修复 4–5 个（2.1→2.5）：落 5 → FN 1/19 = **5.3%**✓；落 4 → FN 2/19 = 10.5%（临界，仍不达 <10%）；
3. flammable_03（2.6）不作为达标依赖项。

**路径 B（纯工程）**：6 个工程 FN 全修 → 至少剩 3 个冲突 FN → 3/22 = 13.6%，**数学上不可能 <10%**，只能停在"显著改善 + 明示 3 个待裁决"。

**建议口径话术**：主报告双轨——v2 原口径 FN 9→（裁决后）4–5→（工程后）1–2；同时说明"若不做标签裁决，v2 口径下限为 13.6%，因 3 个 FN 的金标准与图像证据冲突"。

---

*报告生成：v2 FN 分诊（只读分析）；证据行号基于当前 risk_rules.py（1764 行）/ agents.py 的实现与 full43_api 的 run 报告。*
