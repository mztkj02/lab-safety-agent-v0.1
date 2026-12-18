# ChemEq25 expert router 接入审计

审计时间：2026-12-18（只读审计；未改主代码）

## 0. 审计对象与证据

| 对象 | 说明 |
|---|---|
| `models/chemeq25_yolo11n.pt` | YOLO11n，25 类，sha256 前 16 位 `9B916806871C1441` |
| `models/lab_items_yolo.expert_router_chemeq25.json` | sha256 前 16 位 `4873533A8A345C13` |
| `models/lab_items_yolo.pt` | base90，90 类，sha256 前 16 位 `6E192BCFF74B2AF0` |
| `reports/risk_parallel/real_ehs_clear_verified_labels.csv` | 19 张真实 EHS 清晰集（sha256 前 16 位 `3C0EA4039F1E42B8`） |
| `reports/chemeq25_router_audit/detections.json` | 本次 19 张 × 两种单模型 / combined 的原始框、阈值后输出与配置快照 |
| `reports/chemeq25_router_audit/summary.json` | 汇总统计 |

19 张的风险标签分布：`food_or_drink` 9、`reagent_management` 4、`flammable_near_heat` 3、`ppe_missing` 2、`spill_or_obstruction` 1。

**限制：** 这 19 张只有风险类型/文字标签，**没有器材级 bbox ground truth**。下面的“检测差异”是数量、类别、置信度与覆盖面的差异，**不是 precision / recall**，不能据此断言哪个框是 TP/FP。

---

## 1. 结论摘要

1. **名字表完整，taxonomy 消费不完整。** 模型输出 names、router 的 `chemeq25.classes`、base90 的 90 类三者对照：25 个名字与顺序完全一致，25/25 都在 base90 类集合中，没有漏字或重名。但是进入 `LabItemRecognizer._canonical_instrument()` 的现有精确查找时，只有 **2/25** 能映射（`beaker→烧杯`、`pipette→移液管`）；另有 `reagent_bottle` 走 `_yolo_items` 的特殊分支变为 `未确认试剂/试剂`，合计只有 **3/25** 走通；其余 **22/25** 变成 `name=label, category=其他仪器`。
2. **根因是分隔符 + 缺词，不是 JSON 写错。** taxonomy 里的英文别名多为 `conical flask`、`alcohol lamp`、`test tube`（空格），模型输出为 `conical_flask`、`alcohol_lamp`、`test_tube`（下划线）。仅做 `_`/`-`→空格的规范化，就能从 2/25 提到 **13/25**；剩下的 12 个（`calorimeter`、`funnel`、`glass_rod`、`measuring_cylinder`、`nessler_reagent_bottle`、`mortar_pestle`、`precision_balance`、`reagent_bottle`、`round_bottom_flask_2_neck`、`round_bottom_flask_3_neck`、`test_tube_holder`、`volumetric_pipette`）是 taxonomy 本身缺词/缺别名或只有特殊路径。
3. **风险规则几乎消费不到 ChemEq25。** 现在 `alcohol_lamp` 因映射失败且 category=其他仪器，`_is_heat` 为 False；规范映射到 `酒精灯/加热与温控` 后才会是 True，但 YOLO 类别本身不带“是否点燃/工作”，`_heat_active` 仍为 None，只能当候选线索，不能直接 confirmed。`wash_bottle` 即使映射为“洗瓶”，也没有 material/hazard 可燃物事实，`_is_combustible` 为 False。`reagent_bottle` 只可变成“未确认试剂”候选，不能凭 YOLO 确认标签问题。25 类中没有 food/drink、PPE、纸箱/障碍物/液体、包装或鼓胀类；对 9 张 food、2 张 PPE、1 张 spill 的 19 张清晰集，**ChemEq25 无法直接提供这些风险的证据**。
4. **现在的 “combined” 是并集 ensemble，不是互斥的 expert router。** base90 的 `classes` 仍包含全部 25 个重叠类；`_detect_expert` 会把两个分支的框都送进 `_postprocess`，做阈值/同类 NMS。19 张实测：base90 5 框 + chemeq25 8 框 = combined **13 框，严格可加，无框被 NMS 丢弃**。我额外算的诊断版“互斥替换”（base90 去掉 25 个重叠类 + chemeq25）是 12 框，**会丢掉 `ehs_028` 的 base `beaker`（0.576）**。若按 `selection_metric` 的“base90 for PPE/person plus ChemEq25 expert”字面理解，应当从 base90 排掉重叠类并改口径；若接受并集，就应改名/注释为 ensemble。
5. **19 张上 chemeq25 没有带来风险相关的新证据。** 阈值后 chemeq25 的 8 个框只有 4 类：`precision_balance`×3、`test_tube_holder`×2、`burette_stand`×2、`weighing_bottle`×1；没有 heat/reagent/food/PPE。`alcohol_lamp` 原始最高只有 0.198（阈值 0.45），`reagent_bottle` 最高 0.060、`nessler_reagent_bottle` 0.056（都远低于默认 0.25），不能靠它们支撑 `flammable_near_heat` / `reagent_management`。它只在 4 张 food 图上多出 `precision_balance`/`test_tube_holder`/`burette_stand` 等器材框，这些类别不是 food 证据，不能降低 food 漏报。
6. **阈值不要把 base 的逐类表直接继承后用“降阈值”解决。** 现行 `models/lab_items_yolo.thresholds.json` 截掉了 chemeq25 中 3 个本可高于 default 0.25 的框：`test_tube_holder` 0.340<0.43（ehs_037）、`conical_flask` 0.259<0.39（ehs_041）、`burette_stand` 0.286<0.34（ehs_042）——**三个都在 food 图上**，降低了也不产生风险收益。应在 ChemEq25 的 val/test 或有人工 bbox 的真实集上按类重标；不要在 19 张上事后拍阈值。
7. **接入默认状态：未启用。** `DEFAULT_EXPERT_CONFIG_PATH` / CPU 默认仍是旧的 `expert_router.json` / `expert_router_cpu.json`；要用这个新配置必须显式设 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1` + `SAFETY_LAB_YOLO_EXPERT_CONFIG=...chemeq25.json`。JSON 里的 `default_conf`、`selection_metric` 目前代码不参与计算；实际阈值取自 `lab_items_yolo.thresholds.json`。

---

## 2. 25 类到现有 taxonomy 的映射审计

### 2.1 名称一致性：通过

- 模型运行时 `YOLO(...).names` 是 25 个名字：`beaker, buchner_funnel, burette_stand, calorimeter, conical_flask, funnel, glass_rod, measuring_cylinder, mechanical_balance, nessler_reagent_bottle, pipette, mortar_pestle, precision_balance, reagent_bottle, round_bottom_flask, round_bottom_flask_2_neck, round_bottom_flask_3_neck, separatory_funnel, alcohol_lamp, test_tube_holder, test_tube, volumetric_flask, volumetric_pipette, wash_bottle, weighing_bottle`。
- `expert_router_chemeq25.json.branches.chemeq25.classes` 与模型 names **逐项同序一致**；`branches.base90.classes` 与 `models/lab_items_yolo.data.yaml` 的 90 类 **逐项同序一致**；25/25 是 base90 的子集；无重复。
- 所以“25 类映射到 base90 名字空间”是完整的；问题在下一层 `knowledge/lab_items_taxonomy.json` 的别名/概念表能否消费这些名字。

### 2.2 当前运行时的实际映射

`src/lab_items.py` 的 `_yolo_items()`：

- 先用 `_norm(label)` 在 `_instrument_map` 精确查 `name`/aliases；`_norm` 只压缩空白并小写，不把 `_` 变空格。
- 先特判 `reagent_container_labels`（含 `reagent_bottle`）→ `未确认试剂 / 试剂`。
- 查不到则 `name=label, category="其他仪器"`。

| 结果 | 数量 | 类 |
|---|---:|---|
| 现在能 canonical 映射 | 2 | `beaker→烧杯`、`pipette→移液管` |
| 现在走特殊试剂容器分支 | 1 | `reagent_bottle → 未确认试剂 / 试剂` |
| 现在落为 `其他仪器` | 22 | 其余所有 25 类中的 22 个 |
| 仅做 `_`/`-`→空格规范化后能 canonical | 13 | 上面 2 个 + `buchner_funnel→布氏漏斗`、`burette_stand→滴定台`、`conical_flask→锥形瓶`、`mechanical_balance→机械天平`、`round_bottom_flask→圆底烧瓶`、`separatory_funnel→分液漏斗`、`alcohol_lamp→酒精灯`、`test_tube→试管`、`volumetric_flask→容量瓶`、`wash_bottle→洗瓶`、`weighing_bottle→称量瓶` |
| 规范化后仍无 taxonomy 对应 | 12 | `calorimeter`、`funnel`、`glass_rod`、`measuring_cylinder`、`nessler_reagent_bottle`、`mortar_pestle`、`precision_balance`、`reagent_bottle`（只有特殊路径）、`round_bottom_flask_2_neck`、`round_bottom_flask_3_neck`、`test_tube_holder`、`volumetric_pipette` |

补充：

- `measuring_cylinder` 的 taxonomy 已有“量筒”，但别名是 `graduated cylinder`，不是模型名；加别名即可，不必新增器材。
- `volumetric_pipette` 是继续映射到现有“移液管/移液枪”还是另立类别需要产品口径确认；`precision_balance` 与现有“分析天平/电子天平/机械天平”也没有直接别名。
- `glass_rod`、`mortar_pestle`、`test_tube_holder`、`calorimeter`、`funnel`（通用漏斗）在现有 123 个 instruments 中没有合适条目；`round_bottom_flask_2_neck/3_neck` 只有单颈圆底烧瓶；`nessler_reagent_bottle`/`reagent_bottle` 无普通“试剂瓶”条目（后者只靠代码特殊分支）。
- 这些别名缺口对 base90 也部分存在（base90 只有 15/90 能精确命中；例如 `narrow_mouth_bottle`、`screw_top_glass_bottle` 也落为其他仪器），所以是已有 taxonomy 技术债，但新模型接入把它放大。

### 2.3 风险规则消费检查

构建 YOLO 产生的 item（`name`、`category="其他仪器"`、`evidence="YOLO 检测到 <label>"`）后调用 `risk_rules` 的相关谓词：

| 风险 | 规则需要的对象/事实 | ChemEq25 能提供什么（当前） | 结论 |
|---|---|---|---|
| `flammable_near_heat` | `_is_heat`：heat 名称/类别 + `_heat_active`；`_is_combustible` 的 hazard/material；同台面、distance、barrier | 只有 `alcohol_lamp` 是热源类。当前映射失败 → `_is_heat=False`；规范化映射到“酒精灯/加热与温控”后 `_is_heat=True`，但 `_heat_active=None`（类别不说明是否点燃/工作），最多是 uncertain 候选。`wash_bottle` 即使规范成“洗瓶”，`_is_combustible` 仍 False（无 material/hazard）。25 类不含 `hot_plate`、`heating_mantle`、`bunsen_burner`、`oven`、`water_bath`、`muffle_furnace` | 当前 0 直接输入；修映射后也只多酒精灯候选，不能凭类别 confirmed |
| `reagent_management` | `_is_reagent` / reagent check（标签状态、GHS、完成度、区域等信任事实） | `reagent_bottle` 走特殊分支 → 未确认试剂/试剂，只是候选；`nessler_reagent_bottle` 未特判、未映射；`wash_bottle`/`weighing_bottle` 不被 `_is_reagent` 认。本集 4 张 reagent 图中只有 2 张有框，且无试剂标签/身份信息 | 不能凭 YOLO 确认；只能当“这里有未知试剂容器”的提示 |
| `food_or_drink` | `_is_food` + 实验区 + 非食用实验样本 | **25 类没有 food/drink 任何类**；4 张 food 图的框都是 `precision_balance`、`test_tube_holder`、`burette_stand`，不是食物证据 | 无助；需 VLM 或补食物类别 |
| `ppe_missing` | `ppe_checks` 的 people/gloves/goggles/coat 等 | 25 类无 PPE/人；本集 2 张 ppe 图两模型均 0 框 | 不适用；保留 base90/其他分支 + 结构化 PPE 预检 |
| `spill_or_obstruction` | 液体滩或障碍物 | 25 类无液体、纸箱、推车、障碍物；1 张 spill 图两模型均 0 框 | 无助 |
| `packaging_damage` / `container_bulging` | 包装/容器完整性状态 | 25 类只有器材，没有包装或状态类别 | 无助 |

**小结：** 模型 25 类的名字表“齐”，但它到 taxonomy 的**字符串桥**只走通 3/25；对 rules 真正需要的危险对象，只有 `alcohol_lamp` 和 `reagent_bottle` 有点可能，且都只能作为候选/需要额外事实。

---

## 3. 19 张真实 EHS 清晰集上的检测差异

### 3.1 口径

- 两个模型各运行一次 `predict(conf=0.05, imgsz=640, verbose=False)`（与专家分支一致：CPU，无 augment），保存原始框（`raw_base90`、`raw_chemeq25`）。
- 之后完全复用 `LabYoloDetector._postprocess`：按 `models/lab_items_yolo.thresholds.json` 的逐类阈值过滤 → 同类 IoU≥0.5 NMS → `vessel` 泛类抑制。`review_queue=False`，未写队列。
- `base90` / `chemeq25` 为单模型加同一阈值后输出。
- `combined_union` = 两分支原始框并在一起送 `_postprocess`，这正是当前新 router 配置在 `_detect_expert` 下的行为。并用实际 `LabYoloDetector.detect()`（`SAFETY_LAB_YOLO_EXPERT_ROUTER=1` + 新 config）对 19 张交叉验证，**mismatch = 0**。
- `combined_exclusive` 只是诊断版：把 base90 中属于 ChemEq25 的 25 个标签过滤掉，再和 chemeq25 合并，用来看“如果真要做互斥专家替换会怎样”。它不是当前 config 的实测运行结果。

### 3.2 总量

| 口径 | 原始框数（conf≥.05） | 原始有框图数 | 阈值后框数 | 阈值后有框图数 | 阈值后类别数 | 阈值后平均置信度 |
|---|---:|---:|---:|---:|---:|---:|
| base90 | 56 | 8/19 | **5** | **3/19** | 3 | 0.585 |
| chemeq25 | 31 | 12/19 | **8** | **7/19** | 4 | 0.431 |
| combined_union（当前配置） | 87（56+31） | — | **13** | **9/19** | 7 | 0.491 |
| combined_exclusive（诊断） | — | — | 12 | 8/19 | 6 | 0.483 |

- 阈值后 base90：`screw_top_glass_bottle`×3（ehs_003）、`beaker`×1（ehs_028）、`narrow_mouth_bottle`×1（ehs_035）。
- 阈值后 chemeq25：`precision_balance`×3（ehs_004、ehs_023、ehs_039）、`test_tube_holder`×2（ehs_018、ehs_037）、`burette_stand`×2（ehs_023、ehs_041）、`weighing_bottle`×1（ehs_003）。
- 阈值后 combined_union = 上述 5+8=13，类别并集 7，无一个框被合并/丢弃。
- `combined_exclusive` 比 union 少 1 个：ehs_028 的 base `beaker`（0.576，`beaker` 属于 25 个重叠类而这次 chemeq25 没报它）。
- 原始同类重叠仅见 ehs_036 的 `measuring_cylinder`（base 两个低分框 .0746/.0716、chemeq .2152），均在阈值下，不影响阈值后结果。

### 3.3 按风险类型的“有框图片数”

> 这里只说明检测器在这张图上**有没有框**，不代表框支持了该风险；特别是 food 图上的器材框不能作为 food 证据。

| 风险类型（图数） | base90 | chemeq25 | combined_union |
|---|---:|---:|---:|
| `reagent_management`（4） | 2（ehs_003、ehs_035） | 2（ehs_003、ehs_023） | 3（ehs_003、ehs_023、ehs_035） |
| `flammable_near_heat`（3） | 1（ehs_028，beaker） | 1（ehs_004，precision_balance） | 2（ehs_004、ehs_028） |
| `ppe_missing`（2） | 0 | 0 | 0 |
| `food_or_drink`（9） | 0 | 4（ehs_018、ehs_037、ehs_039、ehs_041；都是器材类） | 4（同左） |
| `spill_or_obstruction`（1） | 0 | 0 | 0 |

### 3.4 逐图有框明细（阈值后，括号内为置信度）

| 样本（短） | 风险标签 | base90 | chemeq25 | combined_union | 备注 |
|---|---|---|---|---|---|
| ehs_003 | reagent_management | screw_top_glass_bottle×3 (.822/.563/.289) | weighing_bottle (.553) | base + weighing_bottle | ChemEq25 唯一有试剂管理相关图的容器框“称量瓶” |
| ehs_004 | flammable_near_heat | — | precision_balance (.267) | precision_balance | 新分支在高温设备图上报的是 precision_balance，非热源/可燃物 |
| ehs_018 | food_or_drink | — | test_tube_holder (.591) | test_tube_holder | food 图，器材不是 food 证据 |
| ehs_023 | reagent_management | — | burette_stand (.373), precision_balance (.277) | 同左 | 两个器材框，ChemEq25 增强到该图 |
| ehs_028 | flammable_near_heat | beaker (.576) | — | beaker | exclusive 会丢此 base 框（beaker 是重叠类） |
| ehs_035 | reagent_management | narrow_mouth_bottle (.675) | — | narrow_mouth_bottle | base 唯一抓到的瓶类；ChemEq25 没有 |
| ehs_037 | food_or_drink | — | test_tube_holder (.540) | test_tube_holder | food 图；`test_tube_holder` .340 被 .43 阈值截掉 |
| ehs_039 | food_or_drink | — | precision_balance (.395) | precision_balance | food 图 |
| ehs_041 | food_or_drink | — | burette_stand (.456) | burette_stand | food 图；`conical_flask` .259 被 .39 阈值截掉 |
| ehs_042 | food_or_drink | — | — | — | 有 raw 框但被阈值全部截掉（`burette_stand` .286<.34） |
| 其余 9 张（ehs_005/008/014/015/017/019/036/040/044） | ppe×2、flam×1、food×4、reagent×1、spill×1 | — | — | — | 均无阈值后框；ehs_036 raw 有 4+2 个，但全部低于阈值 |

完整逐框置信度/坐标：`reports/chemeq25_router_audit/detections.json`。

### 3.5 阈值分析

- 原始→阈值后：base90 56→5（丢 51 个低分框），chemeq25 31→8（丢 23 个）。这是运行口径的“低分噪声大”，不是 25 类的 accuracy 指标；但与模型自测 mAP 很高并不矛盾（训练域 vs 真实 EHS 分布显著不同）。
- 现行逐类阈值来自 base90；与新 25 类继承后，**高于 default .25 但被类阈值截掉**的 chemeq25 框有 3 个：
  - `test_tube_holder` 0.340 < 0.43（ehs_037，food）
  - `conical_flask` 0.259 < 0.39（ehs_041，food）
  - `burette_stand` 0.286 < 0.34（ehs_042，food）

  三个都在 food 图，降阈只会增加器材噪音，不会增加 food 证据；同口径下 base90 也把 3 个 `narrow_mouth_bottle`（.427/.343/.289 < .47，均在 ehs_035 这张 reagent 图）截掉。可见**阈值表对数量影响很大，但不能仅凭这张 19 张风险集决定**。
- `alcohol_lamp` 原始最大 0.198（ehs_003）/0.063，阈值 0.45 → 0/2 通过；要“让它出热源”需降到 ≤.20，幅度大且它仍是“类别=酒精灯”而非“正在工作”，`_heat_active` 不会因此变成 True。**不建议为了 19 张强行降到 .20。**
- 结论：**先不要改阈值。** 应在 ChemEq25 自带 val/test 或人工标注 bbox 的真实 EHS 子集上，按类算 P/R/F1 后设独立基准（最好分支独立阈值）。当前 router 代码对所有分支共用同一个 `LabYoloDetector.thresholds`，没有 branch-specific threshold 字段；如需，是后续配置/代码改造。

---

## 4. 建议（按优先级）

### P0 — 接线口径先修，否则“专家接入”名不副实

1. **补 taxonomy 桥（只改 taxonomy JSON 或 `_canonical_instrument` 的规范化，不动规则）。**
   - 最小：在 `knowledge/lab_items_taxonomy.json` 给已有中文器材补模型用的下划线别名（13/25 中规范化后才命中的 11 个：`buchner_funnel`、`burette_stand`、`conical_flask`、`mechanical_balance`、`round_bottom_flask`、`separatory_funnel`、`alcohol_lamp`、`test_tube`、`volumetric_flask`、`wash_bottle`、`weighing_bottle`）；或在查找前把 `_`/`-` 视为空格。改动后必须逐一跑 25 个标签的回归断言。
   - 兜底：为 `calorimeter`、`funnel`（通用）、`glass_rod`、`measuring_cylinder`（已有“量筒”只缺别名）、`nessler_reagent_bottle`、`mortar_pestle`、`precision_balance`、`round_bottom_flask_2_neck/3_neck`、`test_tube_holder`、`volumetric_pipette` 补齐义词/类别；`reagent_bottle` 可继续保留特殊分支（不要猜试剂名）。
   - 回归重点：改完之前 `alcohol_lamp` 的 `_is_heat` 为 False；改完之后为 True 但 `_heat_active=None`，必须再结合火焰/工作证据才可进入 confirmed；`wash_bottle` 不应仅凭类别被当作可燃物。
2. **明确 router 是 union 还是 exclusive。** 当前 base90 分支含全部 90 类（与 chemeq25 的 25 个全部重叠），所以现在是两模型并集、推理成本约两倍；`selection_metric` 的字面描述与实际不符。若要做“base90 管其余 + ChemEq25 专家”，应把 base90.classes 缩成 65 个非重叠类或加路由优先级；若接受并集，请把配置说明改清楚，并告知 19 张上 `combined_exclusive` 会丢 ehs_028 的 beaker。当前默认配置未开此新 config，务必保留显式启用。

### P1 — 风险覆盖：ChemEq25 不是风险检测器，别期望它降这 19 张的漏报

- 这 19 张的风险结构是 food 9/19、reagent 4/19、flammable 3/19、PPE 2/19、spill 1/19。ChemEq25 只有器具类：**没有 food/drink、person/PPE、paper/cardboard/box、液体、包装/鼓胀类**；热源只有 `alcohol_lamp`，没有 `hot_plate`、`heating_mantle`、`bunsen_burner`、`oven`、`water_bath`、`muffle_furnace`。如果目标是“检测支撑风险：food/PPE/spill/flammable”，需要补的是这些类别/数据（或继续依赖 VLM/base90）；不要为了这 19 张给 ChemEq25 硬加 food 类名而既无训练数据又冒充检出。
- 仅把它定位为“ChemEq25 器材专家（补 base90 的器材覆盖）”是合理的；但先修上述 taxonomy 桥，否则 7 张 chemeq25 有框图的框对 rule 只是 `其他仪器` 噪声。
- 对 `reagent_management`：即使把 `reagent_bottle`/`nessler_reagent_bottle` 映射成“未确认试剂”，YOLO 也只有容器位置这一项，无法给 label_status、GHS、label_check_complete 等确认标签问题必需的事实；不要允许它们绕过规则的信任来源限制。
- 对 flammability：`alcohol_lamp` 类名只说明器材类型，不说明已点燃；需要 VLM/火焰证据提供 active，再谈 `_flammable_rule` 的距离/同台面/隔挡等关系。单靠检测框不能 confirmed。

### P1 — 阈值：不要全局降，单独校准分支/类别

- 现状阈值表最初服务 base90，直接套在 ChemEq25 上：31 个 raw 框中 8 个通过 .25+类阈值，3 个在 .25 以上但被类阈值（test_tube_holder .43、conical_flask .39、burette_stand .34）截掉，且 3 个都在 food 图；把默认 .25 统一放开并不会带来风险收益。
- 建议先在 ChemEq25 自带 val/test（或有 bbox 的真实集）算逐类 P/R/F1，再决定是否调整；若必须调整，建议支持 branch-specific threshold，对不同分支用不同表；不要用 19 张风险标签调阈值。
- 另：router JSON 的 `default_conf`/`selection_metric` 当前未被 `LabYoloDetector` 读取，实际 default 仍是 `lab_items_yolo.thresholds.json` 的 .25（恰好一致，但配置字段是装饰）。若想让它生效，需要另行接线或删掉以免误以为已生效。

### P2 — 验证缺口

- 本次 19 张只有风险类型，无器材级 GT，因此无法给出 ChemEq25 `precision/recall`，只能给出框数/类别/覆盖差异。要回答“加 ChemEq25 有没有净收益”，需在真实 EHS 上做器材级标注或至少抽检并标 bbox，再计算 `base90` vs `chemeq25` vs `combined` 的 per-class AP/框精度。
- 推荐后续：不要只看 mAP；在 19 张规模上先看 `alcohol_lamp`/`reagent_bottle` 的阈值与真值；当前最大原始 `alcohol_lamp` .198，要在 .45 阈值下检出几乎不可能。若未来映射修好，可观察它的低分框是否为正，但不要用这批 unlabeled 数据直接改阈值。

---

## 5. 可复现口径

- `YOLO(base/cq).predict(path, conf=0.05, imgsz=640, verbose=False)` 保存 raw 框（`detections.json`）。
- 单分支：`LabYoloDetector(weights=base/chemeq, review_queue=False, overrides={}).detect(path)`，已与保存的阈值后输出 19/19 一致；本审计的阈值后结果复用同一 `_postprocess` 算法（阈值 → 同类 IoU≥0.5 NMS → vessel 抑制）。
- 新 router：`SAFETY_LAB_YOLO_EXPERT_ROUTER=1` + `SAFETY_LAB_YOLO_EXPERT_CONFIG=...models/lab_items_yolo.expert_router_chemeq25.json`，实际 `LabYoloDetector.detect()` 输出与 `combined_union` 在 19/19 张上 label/confidence/bbox 完全一致（`expert_crosscheck_mismatch=0`）。
- `combined_exclusive` 为诊断：base90 raw 中过滤掉 25 个 `chemeq25.classes` 后再与 chemeq25 raw 合并、同一 `_postprocess`；不是当前 config 的运行结果。

**未修改任何主代码（`src/`、模型权重、router JSON 均未动）；仅新增本报告的 `reports/chemeq25_router_audit/` 证据文件。**
