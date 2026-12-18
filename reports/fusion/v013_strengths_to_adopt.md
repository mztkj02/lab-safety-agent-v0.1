# v0.13 可吸收项评估（融合分析 B）

- 当前基线：`HEAD = d74605d`（含 12:05 的 `RISK_FORECAST_ENABLED` 可选接线）
- 对比对象：`origin/1211noon = 30c1e9e`
- 范围：只读对比 `src/risk_rules.py`、`src/agents.py`、`src/pipeline.py`
- `reports/fusion/our_features_to_preserve.md` 记录“本地必须保留项”；本报告只列 v0.13 有、当前缺或当前较弱的可吸收改动。
- **blind_v1 已冻结，未重跑、未调参。** 下文“在 blind_v1 facts 上回放”是用已保存的 `_report.json` 做只读离线失败分析，不是一次新的盲测，也不能拿来调阈值或提示词。

## 1. 结论摘要

1. **不要整文件吸收。** 两份 `risk_rules.py` 是平行实现，不是 patch 级差异。把 `origin/1211noon` 的 `risk_rules.py` 原样在 blind_v1 的 19 份已存 `risk_facts` 上回放：它会在 **17/19 张**样本上 confirmed `spill_or_obstruction`（blind_v1 的 GT 里没有 spill 标签），还会在 5 张样本上 confirmed `reagent_management`。这直接说明整体替换会重开本地已修好的 spill/obstruction FP，只能按机制 cherry-pick。
2. **对 blind_v1 的 7 个 reagent FN，唯一能靠规则侧吸收的只有 2 个：`blind_002` 和 `blind_013`。** 两者都已经有可信的 `label_precheck`（`illegible`、`label_check_complete=true`、`label_region_visible=true`、`ghs_visible=false`、confidence 0.8），当前规则仅被 **c190641 新增的“名称含未确认→confirmed 降 uncertain”身份门**拦住。v0.13 没有这道门，故回放可确认。其余 5 个 reagent FN 在已存 facts 中缺的是事实/身份/标签状态本身，v0.13 的规则门造不出来。
3. **对唯一的 flammable FN `blind_004`，v0.13 的规则侧改动也救不了。** 已存 facts 里完全没有 `heat_source` 项、没有 relations，且“白色纸张”没有 `material/kind/hazard` 可燃事实；v0.13 的 `_material_combustible_claim`、`_heat_active`、`near_heat_ok` 都无从触发（v0.13 整规则回放也没有 flammable）。只有上游 VLM 重新抽取事实才可能改变，不能用这份冻结 facts 证明。
4. **最值得吸收的非 FN 项是 v0.13 的“反 FP 证据门控”：**
   `_reagent_container_evidence`、`_fuel_like_container`、`_readable_label_conflict`、GHS/遮挡/样品瓶/水的试剂分支、`_heat_active` 正负线索、材质可燃回退、`near_heat` 紧邻简化、食物 zone/strong cues、PPE activity。它们主要改善 precision/召回语义，不会直接救上述 8 个 FN；其中和“放宽未确认试剂身份门”配合，能把后者的 FP 代价压低。
5. **v0.13 的 `_combined_prompt` 事实协议大部分仍是当前 prompt 没有的判定细则**（特别是：热源 active 的正负证据、near_heat/touching/隔挡的判定、可燃物清单、反光/污渍/挂滴/维护、PPE activity 枚举、普通眼镜）。这块值得吸收，但只能改 prompt 字段/规则并重新做 dev 评测；blind_v1 已冻结，不能因为它来调盲测。
6. **风险预测集成当前已部分落地（d74605d），但不会降低 FN。** 它只把预测写到 `report.config["risk_forecast"]`、默认关闭，不写 findings、不进入 evaluator。用 `models/risk_forecast.json` 对 8 个 FN 的已存报告只读推理：目标类概率分别为 .218/.164/.274/.345/.375/.830/.517/.017，`predicted_risks` **没有一个补中目标类**（增量阈值是 p≥0.9，且 rule_uncertain 会阻断）；所以它是排序/复核优先级功能，不是召回修复。

---

## 2. blind_v1 的 8 个 FN：逐样本可提升性

GT 分布：14 reagent + 5 flammable。最终 predicted：reagent TP 7、FN 7；flammable TP 4、FN 1。reagent FN = `blind_002, 005, 007, 008, 012, 013, 015`；flammable FN = `blind_004`。

| FN | GT | 已存 facts 的当前卡点 | v0.13 整规则离线回放 | 可吸收点 / 判断 |
|---|---|---|---|---|
| `blind_002` | reagent | 2 个 `未确认试剂`（棕色瓶，label_precheck：illegible/complete=true/region_visible=true/ghs=false/conf .8）；当前输出 uncertain，理由“容器试剂身份未确认，不能确认标签管理风险” | **reagent confirmed** | 仅因本地 `未确认` 身份降级；**可救 +1**（见 §3.1）。也会带出 v0.13 的 spill FP（整文件问题，不是这一改动的收益） |
| `blind_005` | reagent | `reagent_checks=[]`，facts items 只有“其他仪器”和“other_instrument”，没有任何试剂容器/检查 | 无 reagent | **0 规则收益**：没有候选物品；需要上游 VLM/检测重新看见容器，v0.13 gate 不会造事实 |
| `blind_007` | reagent | `乙醇`（inventory）1 个；label_precheck `readable` + `label_text=无水乙醇` + complete；没有标签异常 | 无 reagent | **0**：现有 facts 说标签可读，GT 说标签有问题——事实/标签冲突；v0.13 的门只会更保守，不会变 confirmed |
| `blind_008` | reagent | 1 个 `未确认试剂`，label_precheck `present`、label_text `依侬`、complete；另有 focused spill confirmed | 没有 reagent 确认 | **0**：v0.13 也接受 readable/present 不报警；属于 GT 与已存“有可读标签”的冲突，不能靠该 gate 修 |
| `blind_012` | reagent | `未确认试剂` + 标签文本“娃哈哈纯净水；矿泉水”，label_precheck 可读；最终预测是 food + flammable，非 reagent | reagent 无；v0.13 仍 food_or_drink（另有 spill） | **0**：v0.13 的水豁免只会避免 open 误报，不会把水认成 reagent；该样本本身还提示 food 召回/错类风险 |
| `blind_013` | reagent | 1 个 `未确认试剂`（标签被遮盖）label_precheck illegible/complete=true/region_visible=true/ghs=false/conf .8；当前 uncertain 同样因“容器试剂身份未确认” | **reagent confirmed** | 同 `blind_002`：**可救 +1** |
| `blind_015` | reagent | facts 只有 2 个“冰箱”+2 条挂到冰箱上的 label unknown 检查；没有 reagent 项 | 无 reagent | **0**：无法 rule 确认；需感知/事实或标签问题来源，不是 v0.13 gate 能补 |
| `blind_004` | flammable | facts 只有白色纸张（source=vlm，无 material/hazard）、蓝色试管架、Kemel/奈斯勒试剂瓶；**无 heat_source 项、无 relations** | 无 flammable（只有 spill） | **0 规则收益**：`_heat_active`/`_material_combustible_claim`/`near_heat_ok` 都需先有 heat 和可燃 material 事实；只能靠上游 prompt/再感知 |

**离线回放的完整规则对照（仅作安全性证据，不作为新评测指标）：**

- 当前 `src/risk_rules.py` 在 19 份 saved facts 上：confirmed 仅 reagent 2 个样本（`blind_006`、`blind_009`）+ food 1 个样本（`blind_012`），无 confirmed spill。
- `origin/1211noon` 的整份 `risk_rules.py` 在相同 facts 上：confirmed `spill_or_obstruction` **17/19 张**（GT 0 张 spill）、reagent **5 个样本**（`blind_002/010/011/013/016`），还丢了当前规则确认的 `blind_006/009` reagent。它的旧版 spill/obstruction 规则缺本地后续加的双证据、衣物守卫等；不能直接覆盖（DS-B 报告的保留项仍是基线）。
- `blind_010/011/016` 虽然 v0.13 规则也 confirm，但它们在最终盲测里本来就是 reagent TP；不算新挽回。新增的 FN 挽回只有 `blind_002`、`blind_013`。

---

## 3. v0.13 有、当前缺/较弱的具体改动

### 3.1 风险规则证据门控（`src/risk_rules.py`）

| v0.13 位置 | 改动/作用 | 当前状态 | 对 8 FN 的作用 |
|---|---|---|---|
| `origin:398-415` `_material_combustible_claim` + `655-698` `_direct_identity` | 当 VLM source 不在信任集，但 `material=纸/纸板/塑料/织物/木` 或 kind = combustible/flammable，且 hazard 空或一致时，按 `combustible` 认证；避免“VLM 说的可燃物永远不信任” | 当前 `_direct_identity`（767-815）只有 trusted + `flammable_corroborated` 路径；`_inherently_combustible` 只在有 material/name cue 时帮 `_is_combustible`，没有 `_direct_identity` 的材料回退 | **blind_004 不改善**：其白纸没有 material/kind，且根本没有 heat source。对别的“VLM 已写 material=纸/塑料但 source=vlm”样本可提升召回 |
| `origin:325-372` `_heat_active` 正/负线索 | 用 `_HEAT_NEGATIVE_CUES`（未见火焰/未亮/未加热…）与 `_HEAT_POSITIVE_CUES`（火焰/红热/加热丝/红色旋钮+绿色指示…）校正 VLM 自报 active；active=false 但看到红热仍可视为工作；active=true 但证据否定则取 false | 当前 `_heat_active`（414-423）先直接信 `row.active`（bool），只有缺失时才少量关键词 | 当前这些 FN 里 blind_004 没有 heat 项 → 无直接救；对“加热设备 active 被误报”的其他样本是通用改善。需和 `_is_heat` 现状一起适配，不覆盖现有 heat 名称逻辑 |
| `origin:1027-1157` `_flammable_rule` | `near_heat_ok = fuel.near_heat is True && same_surface true && barrier false && active true` 时可作为 `distance_ok`（无需数值距离）；verified+near_heat+same_surface+barrier false+active true 时 confidence 最低抬到 .72；`distance_ok` 把 `near_heat` 与接触都算 | 当前（1183-1353）只允许“已验证距离/接触/bbox 紧邻”；near_heat 只在没有 relation 时用来构造 relation，不豁免距离；没有 .72 的置信度下限兜底 | 概念上能补“紧邻但没给 distance_cm”的真风险；blind_004 没有 heat/无 near_heat 事实 → 不救；全量整规则回放已显示会有其他副作用，需只移植此条并回归 |
| `origin:448-478` `_reagent_container_evidence` / `_fuel_like_container`；`origin:583-616` `_link_reagent_checks` 的门控 | 未确认试剂/样品瓶的逐容器检查，必须 evidence/observation 明确是瓶/桶/样品瓶等；普通器皿（烧杯/锥形瓶/试管/量筒/圆底烧瓶/洗瓶等）不挂；洗瓶/喷雾瓶/塑料桶等燃料类容器不进入试剂规则（储液桶/试剂桶/溶剂桶/方桶例外） | 当前 `_link_reagent_checks`（625-697）没有这套 evidence gate；`_is_reagent`（426-446）有本地玻璃器皿名单与 ChemEq “试剂瓶”后缀识别，但没有燃料类容器/容器证据 gate | **不救 FN，防 FP**；若先吸收它，可以限制“放宽未确认身份门”可能新增的玻璃器皿误报。需与当前 `_link_spatial_ghs` / `_looks_like_reagent_container` 的本地修复对齐 |
| `origin:1409-1429` `_readable_label_conflict`；`1506-1524` illegible 分支 | 同画面其他容器有可读 label_text 且文字在本容器证据中出现 → “illegible”声明确实冲突→uncertain；illegible 且 `ghs_visible=true`→uncertain；证据含“标签被手遮挡/看不到标签/未露出标签”等→uncertain | 当前没有 `_readable_label_conflict`；当前 illegible 分支（1651-1666）检查 label_text/标签 surf cue/region visible/checked，但没有 GHS、没有遮挡词、没有跨 item 可读标签冲突 | 只会把 confirmed 降 uncertain，**不会救 FN**；是 v0.13 最强的一类 FP 门控，值得单独移植 |
| `origin:1514-1537`, `1550-1581` | `样品瓶` 只在标签磨损/污损等明确 damage 时按 illegible 确认、missing 还要无 GHS 线索；`open` 分支对“蒸馏水/去离子水/纯水”rejected、标签不可辨/检查不完整时 uncertain | 当前 `_reagent_rule` 没有这些分支；且未知“未确认试剂”open 直接 uncertain（1680-1684） | 只减 FP，不救 FN |
| `origin:1432-1641` vs 当前 `1612-1618`、`1680-1684` | v0.13 的 `add_label` **没有**本地后来加的 `if status == "confirmed" and "未确认" in name → 降 uncertain`；open 也没有未知身份阻断 | 当前这两个门在 c190641 加入，专为压 reagent FP | **唯一能救 FN 的差异**：`blind_002`、`blind_013`。见 §4 的采用建议 |
| `origin:1244-1252` `_ppe_activity` + `1228-1241` 活动 cues；`origin:494-527` 食物 strong cues/zone fallback；`LAB_ZONES` 扩充 | PPE 按画面活动区分；食物对手持/靠近口部、保温杯等给强线索；zone 非标准区回退 scene_zone | 当前部分已有不同实现：`_ppe_task_context` 会读 `activity` 但 prompt 不产出该字段；`LAB_ZONES` 缺“实验台面/实验台前/操作台/工作台/通风橱/workbench/bench/fume_hood”等，`_zone_for` 无兜底 | 这 8 个 FN 不涉及；**不要为这 8 个 FN 引入**。其中 `blind_012` 当前已误报 food，扩张 food cues 可能帮倒忙 |

### 3.2 感知提示词事实协议（`src/agents.py::_combined_prompt`）

v0.13：`origin:247-337`；当前：`310-392`。当前 prompt 的**字段 schema** 类内容大多已有（extra_items、relations、spills、obstructions、ppe_precheck、reagent_checks、label_region_visible 等），但 v0.13 有大量**“怎么判定/哪些算/正负线索”**的细则，是当前 prompt 没有的。关键缺失（已在当前文件搜索确认无对应原文）：

- **热源**：`名称写设备名（不要用乙醇/酒精等燃料名当热源）`；active 的正线索（火焰、红热、加热丝、指示灯亮、红色旋钮/绿色指示）与负线索（断电/未点燃/面板全暗才 false）。当前只要求 `kind=heat_source` + `active=true/false`，没有判定标准。
- **可燃物/材质**：扩展清单（纸巾、纸箱、纸板、塑料袋、抹布、塑料桶、塑料量筒、塑料洗瓶、喷雾瓶、酒精喷壶、**实验记录本**等）；即使身份不明也写 `kind=combustible/flammable`、`material=纸/纸板/塑料/织物/木`、`hazard_class=combustible`；只有 OCR/登记表/人工已确认才写 `flammable`。
- **空间关系**：同台面无间隔、紧邻/紧贴/底数厘米/旁边要 `near_heat=true`；`touch/directly_adjacent=true` 时设 `distance_verified=true, distance_cm=0`；`protective_barrier=true` 只限**完全封闭**的金属/防火隔板/防护屏，玻璃罩/通风橱/开放口不算。当前有 relation 字段但无这些判定标准；blind_004 之所以无 heat、无 relation，可能正是这里需要上游改善。
- **洒漏**：亮面瓷砖/水磨石上的窗光亮带/倒影/砖缝清晰且无液滴要 `reflection_only=true, liquid_visible=false`；**污渍/水渍/油渍**按 liquid 上报；滴定/冷凝/玻璃装置出口的局部挂滴不作为地面洒漏；`maintenance` 只在有人正在清理时 true，**警示牌/警示锥不算 maintenance**；门帘/隔断/屏风不算 obstruction。
- **PPE**：`activity` 枚举（recording_data/microscope/instrument_operation/biosafety_cabinet/cleaning/handling_chemicals/discussion/drinking_eating/observing/other）；`holding_reagent`、`bare_arms`；只有真正倾倒/移液/滴定等才 chemical_handling=true；普通近视镜 `goggles=false + ordinary_glasses=true`；黑色/蓝色一次性手套都算手套。当前 prompt 无 `activity`/`ordinary_glasses` 等字样（当前 `_ppe_task_context` 只是读 activity 作为后备，但 prompt 从未让模型输出它）。
- **食物**：带盖吸管杯/不锈钢带把手杯/保温杯/搅拌杯/饮料瓶/香蕉/饼干等扩展；**被手持、靠近口部、放实验台也按食品饮料上报，不要标“未确认试剂”**。当前 prompt 已有部分食品名，但没有手持/靠近口部规则。
- **试剂检查**：明确列出“只给试剂瓶/样品瓶/棕色瓶/广口瓶/塑料瓶/溶剂桶/试剂桶/方桶/储液桶生成 reagent_checks”；禁止给烧杯/锥形瓶/试管/量筒/圆底烧瓶/容量瓶/培养皿/玻璃装置/洗瓶/喷雾瓶/喷壶/塑料桶/废液桶生成；`label_text` 只填清晰完整文字；GHS 可见（红框感叹号/骷髅/腐蚀）要 true。当前 prompt 有较简版“只检查明确装有化学试剂的容器…”但无完整排除清单和 GHS 判定。

**对 8 个 FN 的意义：**
- `blind_004` 的 saved facts 里无热源、白纸无 material。若这些 prompt 细则让 VLM 下次正确写 `heat_source`（烤箱/加热板等）及纸张 material，它可能从“规则无候选”变成“可规则确认”；但这是**上游重抽取假设**，不是已存 facts 的既得收益，且不能再跑 blind_v1 证明。应在新的 dev 集/blind_v2 上验证，不要写样本特判。
- 对 reagent FN，prompt 的“只给真正试剂容器生成 checks / 标签文字只填清晰文字”可望减少 FP；它不能保证救 `blind_005`（当前根本没看见容器）或 `blind_007/008/012`（当前 facts 是 readable/标签文本）。**7 个 reagent FN 中 rule 可救仍只有 2 个**。
- 移植时保留当前本地已有字段：`label_region_visible`、`task_type/chemical_handling`、当前 PPE 防护规则等；v0.13 的 activity/ordinary_glasses 与本地 task_type 语义重叠，需做兼容映射而不是双写冲突。建议逐条 cherry-pick、每块开关，先 shadow，不改 blind_v1。

### 3.3 风险预测/管道集成（`src/pipeline.py`）

- v0.13：`origin:215-245` 在构造 report 后、`_save_report` 前调用 `RiskForecaster.forecast(report.to_dict())`，保存到 **顶层 `report.risk_forecast`**；`origin:762-787` 会在 Markdown 输出“风险预测（概率排序 / 复核优先级）”；受 `flags["use_risk_forecast"]` 控制，默认 True，捕获异常不破坏主报告。
- 当前：**d74605d 已加入可选接线**（`src/pipeline.py` 当前 254-261 行）：`RISK_FORECAST_ENABLED=1` 时才运行，写入 `report.config["risk_forecast"]`，异常写 `config["risk_forecast_error"]`，默认关闭。没有顶层的 `report.risk_forecast`（`models.py` 该字段仍在但空），Markdown 也没有 forecast 段。
- **评估：** forecast 只输出 `probabilities/predicted_risks/overall_score/top_risks/drivers/recommendations`，不修改 `findings` 或 `status`；`evaluate.load_predictions` 只读 `findings`。因此它**不会降低 recall/FN**，把集成补得再完整也一样。
- 只读用当前 `models/risk_forecast.json` 对 blind_v1 的已存报告预测（不是重跑）：

| FN | GT | 目标类概率 | predicted_risks 是否含目标 |
|---|---|---:|---|
| `blind_002` | reagent | 0.218 | 否 |
| `blind_005` | reagent | 0.164 | 否 |
| `blind_007` | reagent | 0.274 | 否 |
| `blind_008` | reagent | 0.345 | 否（只 predicted spill） |
| `blind_012` | reagent | 0.375 | 否（predicted food+flammable） |
| `blind_013` | reagent | 0.830 | 否（rule_uncertain 阻断；也 <0.9） |
| `blind_015` | reagent | 0.517 | 否（<0.9） |
| `blind_004` | flammable | 0.017 | 否 |

- 结论：风险预测值得保留作**排序、复核优先级、驱动因素**；若要与 v0.13 对齐，最低成本是保留 d74605d 的 opt-in 接线，之后再把 forecast 从 config 迁/复制到 `report.risk_forecast` 并加 Markdown 渲染即可。**优先级低于 FN 修复**，不能拿它当 blind_v1 FN 的补救。

---

## 4. 吸收建议（按价值/风险比排序）

### P0（仅有直接 FN 收益的方案，须条件化）

1. **有条件地放宽“未确认试剂”身份门，而不是直接删掉 c190641 的整个安全门。**
   - 现状：`src/risk_rules.py:1612-1618` 在 `add_label` 里只要 `name` 含“未确认”就把所有 confirmed 降 uncertain；`1680-1684` open 分支同样。c190641 加它是为了压 reagent FP；不能直回 v0.13。
   - 目标：对已具备 **可信 `label_precheck` + `label_check_complete=true` + `label_region_visible=true` + `ghs_visible=false` + confidence≥0.7 + 明确容器证据** 的未确认试剂，允许“标签无法辨认/缺失” confirmed；只放宽这一类，不恢复未知液体的 `open` 确认。`blind_002` 与 `blind_013` 正好 satisfy 这些当前已存在的 label gates，只被身份门挡住。
   - 先在本地 dev 的 facts 上做只读回放：**仅去掉 label 身份门**（先不动其他）在 140 个 final dev 报告上会多 1 个 normal sample `risk_068` 的 reagent confirmed；其余无新增。说明放宽会有代价，必须与下面 P0-2 的容器 gate 组合，并加回归/阈值。
2. **把 v0.13 的容器证据 gate 作为身份放宽的前置条件一起移植：**
   `_reagent_container_evidence`（未确认试剂/样品瓶的 evidence 必须是瓶/桶/样品瓶） + `_fuel_like_container`（洗瓶/喷雾瓶/塑料桶等不当试剂，除非明确储液桶/试剂桶） + `_link_reagent_checks` 的对应过滤。它可以补回“普通玻璃器皿里装液体被当未确认试剂”的 FP 保护；否则单删身份门的 precision 风险太大。当前 `_looks_like_reagent_container`/`_link_reagent_checks` 与 v0.13 的写法不同，不能整函数覆盖，需逐条合并后跑现有 tests/test_risk_rules.py 与 focused/integration。
   - 这两项落地后合理预期：blind_v1 reagent FN **7→5**（挽回 002/013），同时避免重开旧 FP。不要把它宣称为整体验收通过；仍是离线评估，不是新 blind 结果。

### P1（通用召回/精度价值，不直接救这 8 个 FN）

3. **flammable 证据门控（只 cherry-pick，别整重写）：**
   - `_heat_active` 的 `_HEAT_POSITIVE_CUES/_HEAT_NEGATIVE_CUES` 校正 self-reported active；
   - `_material_combustible_claim` 的材质回退（置于 current `_direct_identity` 的 trusted 分支之后，仅补缺失 hazard/material，不能绕 trusted 的液体身份）；
   - `near_heat_ok`（near_heat + same_surface + barrier false + active true）缺距离兜底，以及 .72 置信度下限。
   - 这些对 blind_004 的 saved facts 无效（没有 heat/无 material），但可能帮 blind_v2/其它样本。移植后必须重跑 `tests/test_risk_rules.py` 等（当前 813 passed/2 xfailed 基线）。
4. **反 FP 试剂门控：** `_readable_label_conflict`、illegible 的 GHS/遮挡、样品瓶 damage 条件、水 open 豁免、`_fuel_like_container`。它们只在当前基础上降 uncertain/rejected，不是召回项；建议单独一块、单独回归，避免和 P0 混在一起无法归因。
5. **Prompt 事实协议：** 只吸收 §3.2 中“判定细则”；先保留当前 schema 和本地字段，逐条加并 shadow. 这是最有可能改善 blind_004 的上游感知改动，但没有 blind_v1 反事实证据，只能在新 dev 验证；**绝对不要重跑 blind_v1 调 prompt**。
6. **风险预测：** 保留 d74605d opt-in；若要做成 v0.13 的展示形态，再把 `report.config["risk_forecast"]` 对齐顶层 `report.risk_forecast` + Markdown。无 FN 收益，可延后。

### P2（这 8 FN 不相关；不要为 blind_v1 动）

- v0.13 的 `_ppe_activity` 全套 + `activity/ordinary_glasses` prompt、food strong cue/zone 扩展、`LAB_ZONES` 扩充：对 reagent/flammable FN 无帮助。`blind_012` 已是 food FP，扩 food 召回需先看 FP。
- **不要**把 v0.13 的 `_spill_rule`/整 `risk_rules.py` 抄过来：blind_v1 上已复现 17/19 spill confirmed 的回归；current 的 local 障碍物双证据/衣物守卫/bbox 等（DS-B 报告）必须保留。

---

## 5. 证据/复现

- 对比：`git diff origin/1211noon HEAD -- src/risk_rules.py src/agents.py src/pipeline.py`；当前 HEAD `d74605d`（pipeline 在本次分析期间新增 `RISK_FORECAST_ENABLED` 可选接线，见 `git show d74605d`）。
- blind_v1 标签：`reports/risk_parallel/real_ehs_blind_v1_labels.csv`；报告：`reports/risk_parallel/real_ehs_blind_v1/multi/*_report.json`；指标：`.../metrics.json`（19张，7 reagent FN +1 flammable FN）。
- 离线回放：对每份 `report["config"]["risk_facts"][0]["facts"]` 分别调用当前 `risk_rules.evaluate_risk` 与 `git show origin/1211noon:src/risk_rules.py` 的模块内 `evaluate_risk`；仅用于失败分析。逐类计数：当前 confirmed reagent 2、food 1、spill 0；v0.13 confirmed spill 27 条（17 样本）、reagent 11 条（5 样本）、food 2 条（1 样本）；`origin` 还丢失当前 `blind_006/009` reagent。
- forecast 只读诊断：`RiskForecaster.load("models/risk_forecast.json").forecast(report)` 对 8 个 FN 的报告；上表概率为 `probabilities[target]`，`predicted_risks` 均不含目标。forecast 默认未启用（d74605d 之前已默认无），不影响原预测。
- 无主代码改动；本报告是唯一新增文件。
