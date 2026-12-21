# DeepSeek VLM v2 在 r785 的漏报 / 误报诊断（r809）

日期：2026-12-21  
分析者：`risk-miss-analysis-r809`  
范围：只读既有预测、gold、协议和原图/对照图；**未重跑 71 图，未改预测/gold/模型/阈值，未 commit**。

## 0. 结论先行（Top 5）

1. **reagent 是主漏因：10/12 漏报样本含 reagent；其中 7 个明确把“有标签，但小字不可辨”当成 no。** 这是把“标签物理存在”误作“内容标识可辨”，不是模型完全没看到瓶子。
2. **18 个阴性自动 FP 样本 ≠ 26 个 per-type FP 标签。** 18 个阴性样本上有 19 个错标签（`extheat_004` 两个），另有 7 个错标签出现在阳性样本上；两者相加才是 score 的 26。
3. **FP 主要是过宽推断而非阈值问题。** reagent 把在用 vial、小型连接瓶、主名可读的破损标签、餐具共位都报成储存风险；heat 从液体颜色/塑料装置件猜可燃；spill 把清理现场或普通反光纳入。
4. **4 个漏报带明显扫描/流程问题。** `commons_141` 未看到小瓶、`labshield_164_head` 未看左侧湿滩、`epaextra_002` 未做旋转后的碎片检查、`commons_357` 未完成 core 检查就 gap-only abstain。先做 core 全类型区域扫描，再做第二阶段反证，比单纯压阈值更对症。
5. **存在无法靠安全、通用 prompt 同时满足的 gold/协议冲突。** 可见汞珠的 `extkimi_003` gold=no；破碎汞温度计的 v2 要求 packaging+spill，但 `extkimi_009/010` gold 仅 packaging；`extheat_015` gold 文字承认甲苯加热却为 no。这些必须人审/统一范围，不能靠样本特判“修好”。

总体：保守命中 19/31（61.29%），漏 12/31（38.71%）；阴性自动 FP 18/40（45%）。reagent recall=8/18=44.44%，precision=8/19=42.11%。heat 仅 3 个阳性，以下 heat 结论均为探索性。

## 1. 数据与计数口径

输入：

- `reports/fusion/vlm_mainpath_v2_r788/ds_score_r785.json`
- `reports/fusion/vlm_mainpath_v2_r788/ds_part1_predictions_v2.json`
- `reports/fusion/vlm_mainpath_v2_r788/ds_part2_predictions_v2.json`
- `reports/fusion/vlm_mainpath_v2_r788/ds_part3_predictions_v2.json`
- `reports/fusion/vlm_mainpath_v2_r788/protocol.md`
- `data/real_ehs_independent_holdout_r785/manifest.json`（只读）
- 对照图：本目录 `_sheets/miss_a.jpg`、`miss_b.jpg`、`fp_reagent_a.jpg`、`fp_reagent_b.jpg`、`fp_heat.jpg`、`fp_spill.jpg` 及局部放大图。

定义：

- **漏报样本**：12 个 unique positive samples；`commons_317` 同时漏 heat+reagent，因此是 **13 个漏报类型实例**。
- **阴性自动 FP**：gold=no、auto=true、至少一个 core 标签非空，共 18 个 unique samples。
- **per-type FP**：在 71 图上按类型计数，包括阳性样本上的额外错标，因此合计 26。
- 下文 severity 使用 manifest 的 `gold_status`（yes/partial/no）。

源元数据小坑：`ds_score_r785.json` 的 notes 仍写“42 AI+11 user”及“spill1, packaging2, heat3”，与当前 manifest/score 表不一致；应以 manifest 的 **42 AI+29 user** 和 per-type support **spill6 / packaging5 / heat3** 为准。本报告所有计数均从 71 条原始预测重算，不采用这两句旧 notes。

## 2. 12 个漏报，按主失败模式分组

> 表中“DS 证据”保留关键原文；完整 `evidence`、图像路径、fix 映射和预期救援等级均在 `risk_miss_analysis_r809.json`。

### A. 判成 no：标签存在替代了可辨性检查（7）

| sample_id | gold severity / 类型 | DS 预测；confidence | DS 关键证据 | 图路径 |
|---|---|---|---|---|
| `commons_245` | partial / reagent | `[]`, no, auto=true；0.55 | “瓶身均有标签（历史照片小字不可辨属成像限制）” | `data/real_ehs_independent_holdout_r785/images/commons_245.jpg` |
| `commons_092` | partial / reagent | `[]`, no, auto=true；0.60 | “背景试剂瓶均有标签（旧照小字不可辨属分辨率限制）” | `data/real_ehs_independent_holdout_r785/images/commons_092.jpg` |
| `commons_108` | partial / reagent | `[]`, no, auto=true；0.62 | “均有标签（远距小字不可辨）” | `data/real_ehs_independent_holdout_r785/images/commons_108.jpg` |
| `commons_311` | **yes** / reagent | `[]`, no, auto=true；0.55 | “标签均可见…远距小字不可辨” | `data/real_ehs_independent_holdout_r785/images/commons_311.jpg` |
| `commons_317` | partial / **heat+reagent** | `[]`, no, auto=true；0.55 | “棕色试剂瓶有标签（小字不可辨）…未见独立可燃物” | `data/real_ehs_independent_holdout_r785/images/commons_317.jpg` |
| `commons_321` | partial / reagent | `[]`, no, auto=true；0.55 | “多数瓶有标签（小字不可辨）…拥挤但正常在用品” | `data/real_ehs_independent_holdout_r785/images/commons_321.jpg` |
| `commons_324` | partial / reagent | `[]`, no, auto=true；0.60 | “旁有危险废物告示与标签”，未确认瓶身品名是否可读 | `data/real_ehs_independent_holdout_r785/images/commons_324.jpg` |

共性：模型把“看到有白色/彩色标签块”当成“内容标识合格”。v3 应强制把 `label_present`、`content_identity_legible`、`container_role` 分开回答。`commons_324` 还需明确：**区域告示不能替代容器标签**。

### B. 判错类型（1）

| sample_id | gold | DS 预测；confidence | 证据与诊断 | 图路径 |
|---|---|---|---|---|
| `commons_323` | partial / reagent | `[spill]`, partial；0.56 | 注意力被紫蓝色干涸流痕占据，随后写“试剂瓶均有 Sigma-Aldrich 等标签，内容可辨”，漏掉 gold 的 reagent。 | `data/real_ehs_independent_holdout_r785/images/commons_323.jpg` |

### C. 没看到，随后判 no（2）

| sample_id | gold | DS 预测；confidence | 证据与诊断 | 图路径 |
|---|---|---|---|---|
| `commons_141` | partial / reagent | `[]`, no；**0.80** | 直接写“无储存试剂瓶/试剂柜”，但 wide view 中有多个小瓶；是高置信漏看。 | `data/real_ehs_independent_holdout_r785/images/commons_141.jpg` |
| `epaextra_002` | partial / packaging | `[]`, no；0.40 | 已识别“旋转90°、模糊”，却未做方向归一和架下/地面碎片扫描。 | `data/real_ehs_independent_holdout_r785/images/epaextra_002.jpg` |

### D. 没看到目标，又判错类型（1）

| sample_id | gold | DS 预测；confidence | 证据与诊断 | 图路径 |
|---|---|---|---|---|
| `labshield_164_head` | partial / spill | `[reagent]`, partial；0.50 | 写“台面干净，无液渍”；局部放大图左侧可见湿滩。模型只查瓶子，属于区域注意力失败。 | `data/real_ehs_independent_holdout_r785/images/labshield_164_head.jpg` |

### E. partial 规则 + abstain：core 未扫完就被 gap 类型截获（1）

| sample_id | gold | DS 预测；confidence | 证据与诊断 | 图路径 |
|---|---|---|---|---|
| `commons_357` | partial / reagent | `[food_or_drink]`, partial, **auto=false**；0.42 | 先抓住两只疑似饮料瓶，reagent 只写“顶部流动相瓶带标签”，没有逐瓶确认；成为唯一 positive abstain。 | `data/real_ehs_independent_holdout_r785/images/commons_357.jpg` |

## 3. 18 个阴性自动 FP，按原因分组

### 3.1 reagent：9 个阴性样本

| 原因 | sample_id（confidence） | DS 证据要点 | 可执行处理 |
|---|---|---|---|
| 在用小型玻璃器皿误判为储存（2） | `risk_052` (.64)、`risk_068` (.68) | 无标签、敞口、有液体，就直接称“储存状态” | 没有货架/柜/库存证据时，小型在用 vial/beaker/flask 不因无标签报警 |
| 主名称可读，外观标签损伤仍报（1） | `risk_066` (.62) | 明写“Rhodamine B…名称仍可辨” | 主化学名可读时，污渍/泛黄/下缘撕裂不单独触发；这是 r773 用户 no 的明确例外 |
| 历史远景仅因小字不可读而报（2） | `risk_111` (.40)、`commons_095` (.38) | “标签均不可读→partial” | 与历史阳性共用证据形态；**保留候选并人审，不为压 FP 一刀切** |
| 在用连接瓶过宽触发（2） | `commons_170` (.42)、`risk_210` (.42) | 生物安全柜内橙盖连接瓶无标签 | 区分正在操作的小型装置瓶与大型非普通仪器储液瓶；两 ID 是同画面，不是两个独立机制 |
| 餐具/水槽共位被推断成 reagent（2） | `epa_chemicals_above_utensils` (.65)、`epa_mercury_jars_above_sink` (.50) | 化学品位于餐具上方/水槽区 | 当前 r783 gold 排除“共位”单独触发；须记录为范围规则，不能伪装成没看见风险 |

### 3.2 heat：6 个阴性样本

| 原因 | sample_id（confidence） | DS 证据要点 | 可执行处理 |
|---|---|---|---|
| 未知内容/普通装置件被当成独立燃料（3） | `risk_074` (.52)、`extheat_013` (.55)、`extheat_016` (.45) | 猜洗瓶常为乙醇/丙酮；气球、塑料杯、蓝色塑料夹被计入 | heat 与 fuel 分开举证；不得从液体颜色或“洗瓶通常装什么”猜易燃；装置卡夹/管路/气球不算独立燃料 |
| 受控焰色演示 + 材质猜测（1） | `extheat_034` (.45) | 从金黄色表面猜“织物/木纹台垫” | 材质不清不得断言可燃；受控小杯演示且无独立燃料不报。该范围仍需产品方确认 |
| 正常蒸馏与 gold 范围冲突（1） | `extheat_015` (.50) | 热板旁棕瓶/垫纸；gold 文字又明确甲苯加热 | 不能从像素自然推出用户 no；列人审，不写入“甲苯加热也安全”的通用规则 |

`risk_074` 也不宜直接算作“修好”：放大图的洗瓶标签疑似丙酮，DS 的安全语义并非显然荒谬，只是它自己承认在猜内容。

### 3.3 spill：4 个阴性样本（其中一个也有 heat FP）

| 原因 | sample_id（confidence） | DS 证据要点 | 可执行处理 |
|---|---|---|---|
| 清理/训练序列被 gold 排除（3） | `extkimi_003` (.45)、`extkimi_004` (.80)、`extkimi_005` (.68) | 地毯亮点；戴手套清理湿滩/珠状物 | `cleanup_in_progress` 应单列；是否自动告警是范围决定。**可见自由液体/汞珠不能由模型自行抹掉** |
| 普通台面痕迹/反光 + 未知液体（1） | `extheat_004` (.78) | 同图报 heat+spill；多处暗点/反光被称湿斑 | 湿斑要有润湿边界/局部反光证据；未知橙色液体不等于易燃 |

`extkimi_003` 是硬冲突：gold evidence 自己写“multiple bright mercury beads”，v2 也规定可见汞珠即 partial，但用户 verdict=no。此项只能人审，不能宣称 prompt 可安全修复。

### 3.4 packaging：阴性样本上为 0

score 的 packaging FP=2 全部来自阳性样本的额外错标，不属于上述 18 个阴性 FP。

## 4. 为什么 per-type FP 合计是 26

| 类型 | 18 个阴性样本上的 FP 标签 | 阳性样本上的额外错标 | score per-type FP |
|---|---:|---:|---:|
| reagent_management | 9 | 2：`labshield_164_head`, `labshield_055_head` | 11 |
| flammable_near_heat | 6 | 0 | 6 |
| spill_or_obstruction | 4 | 3：`commons_323`, `extkimi_009`, `extkimi_010` | 7 |
| packaging_damage | 0 | 2：`extkimi_001`, `epa_big_piney_mercury_spill` | 2 |
| **合计** | **19 标签 / 18 样本** | **7 标签 / 7 样本** | **26** |

汞图多标签口径尤其不一致：

- v2 明确：破碎汞温度计 = packaging + spill。
- `extkimi_009/010`：可见破损+汞珠，gold 仅 packaging。
- `extkimi_001`、`epa_big_piney_mercury_spill`：DS 见碎片加 packaging，gold 仅 spill。

在不统一标注范围前，不建议通过 prompt 随机选择单标签来追逐分数。

## 5. 可执行 prompt v3 / 规则改法与预期覆盖

### P1：core-first 两阶段确认 + abstain 硬门

**Stage 1（召回优先）**：逐区扫描，四个 core 类型独立产生候选，允许多标签；记录候选的具体物体和位置。  
**Stage 2（精确性反证）**：只有明确的可见豁免证据才能删候选；不得用“图小/远处/需要复核/看着正常/partial”删除。  
**abstain 硬门**：最后才查 food/container_bulging；只有完成四个 core 检查后，才允许 gap-only auto=false。任何 core partial 都 auto=true。

- 直接针对：`commons_357`、`labshield_164_head`、`epaextra_002`、`commons_141`。
- 本身不保 FP 数字下降；FP 由 P2/P4/P5 的具体反证规则压缩。

### P2：reagent_management 专项 guard

1. 先分容器角色：`stock/storage/reservoir` vs `in_use_small_labware`；不得仅因有液体/无盖就称“储存”。
2. 将 `label_present` 与 `content_identity_legible` 分开；**不能因“有标签”就 no**。
3. stock 瓶无标签、标签空白/背向/遮挡、品名不可辨，至少保留 partial 候选；写清具体瓶的位置。
4. 区域告示、柜门标牌不能替代瓶身品名。
5. 主化学名清晰可读时，标签污渍/泛黄/边缘撕裂不单独报警。
6. 水槽/餐具/杯盘共位不单独触发当前 reagent 类型；另记 `review_needed=scope_colocation`。
7. 正在操作的小型连接瓶不自动算储存；大型、非普通、连接仪器的储液瓶仍检查内容标识。
8. 远景历史图保留 `review_needed=label_resolution`，不能一刀切 no，也不能承诺所有此类候选都是 TP。

预计可直接救回：`commons_108`、`commons_311`、`commons_317`（仅 reagent）、`commons_321`、`commons_323`、`commons_324`、`commons_357`。  
可产生候选但需人审：`commons_245`、`commons_092`、`commons_141`。  
预计可压阴性 FP：`risk_052`、`risk_068`、`risk_066`、`commons_170`、`risk_210`、两个 EPA 餐具/水槽图。  
难同时解决：`risk_111`、`commons_095` 与历史阳性的冲突。

### P3：区域扫描、方向归一、局部近看

固定扫描左上/右上/中央/左下/右下，再查瓶后、托盘外、架下和地面；旋转图先 mentally rotate；对湿斑/碎片进行局部近看并描述边界。

- 预计救回：`labshield_164_head`；对 `commons_141` 解决“没看到”。
- `epaextra_002` 可产生 packaging 候选，但低清碎片仍需人审。
- 局部反证也可减少普通反光被报成 spill。

### P4：flammable_near_heat 双要素 guard

- `active_heat_evidence` 与 `independent_combustible_evidence` 必须分别填写。
- 液体颜色、未知洗瓶内容、设备品牌/用途不得单独证明可燃性。
- 软管、卡夹、气球、被加热容器及正常装置部件不算独立燃料。
- 松散纸张/包装、明火旁大量一次性塑料仍保留 yes/partial，避免误伤 `risk_022`、`commons_177`。
- 受控小杯焰色演示且无独立燃料不报；材质不能凭颜色猜。

预计压 FP：`extheat_004`、`extheat_013`、`extheat_016`；`extheat_034` 依赖受控演示范围。  
人审：`risk_074`、`extheat_015`。  
**不能可靠救回 `commons_317` 的 heat**；若放宽到“未知棕色瓶+可能加热”，会重新引入多個 heat FP。样本级命中可由 reagent 救回，但 heat 仍是 type FN。

### P5：spill 可见证据 + cleanup context

- 湿滩：需要局部润湿/反光边界；液滴/汞珠：需要珠状点证据。
- 陈旧干痕、单纯颜色、普通反光不足；`commons_323` 的旧流痕不能替代湿液证据。
- `cleanup_in_progress` 单独输出；清理中不能抹掉仍自由存在的液体/汞珠。
- 是否将受控清理排除自动告警是产品/benchmark 范围决定，不能让模型为迎合金标准自行猜 no。

预计救回：`labshield_164_head`。  
预计压 FP：`extheat_004` 的 spill、`commons_323` 的额外 spill。  
人审：`extkimi_003/004/005`。

### P6：范围冲突显式人审

主 prompt 继续让可见 breakage 和 spill 独立成立；另加 `review_needed=policy_conflict`。不要用“这次只报 packaging、下次只报 spill”的样本特判追逐 r785。

## 6. 每条漏报的预期可救性（回溯估计，非实测）

| sample_id | 对应 fix | 估计结果 |
|---|---|---|
| `commons_108` | P1+P2 | 很可能 partial reagent |
| `commons_311` | P1+P2 | 很可能 partial reagent |
| `commons_317` | P1+P2+P4 | **样本可经 reagent 救回；heat 仍漏，需人审** |
| `commons_321` | P1+P2 | 很可能 partial reagent |
| `commons_323` | P1+P2+P5 | 很可能改出 reagent；旧 spill 标签可反证 |
| `commons_324` | P1+P2 | 很可能 partial reagent |
| `commons_357` | P1+P2 | 很可能 reagent + auto=true，解除 abstain |
| `labshield_164_head` | P1+P3+P5 | 很可能 partial spill |
| `commons_245` | P1+P2 | 可救候选；与历史阴性边界需人审 |
| `commons_092` | P1+P2 | 可救候选；与历史阴性边界需人审 |
| `commons_141` | P1+P2+P3 | 可解决漏看；远景风险强度需人审 |
| `epaextra_002` | P1+P3 | 方向归一后可出候选；低清碎片难稳定救回 |

汇总：**8/12 有直接规则针对；4/12 只能产生候选或较依赖人审。** 这不是“v3 已提升 8 个”的实测声明。

## 7. Prompt v3 草案（预注册：仅改 prompt）

以下文本可放入下一轮 reviewer prompt；本轮**不执行**。

```text
你是实验室图像风险 reviewer。只看分配给你的原图与本协议，不读gold/旧预测。
目标：先保证核心风险不被漏掉，再用可见反证压缩误报。不要猜化学品身份，不要为了显得保守而abstain。

【固定流程：Stage 1 候选 → Stage 2 反证】
Stage 1：
1. 若图像旋转，先 mentally rotate。按左上、右上、中央、左下、右下扫描；再查瓶后、托盘外、架下和地面。
2. 对 reagent_management、packaging_damage、spill_or_obstruction、flammable_near_heat 逐类独立列候选；允许多标签。
3. 每个候选必须写：物体 + 画面位置 + 可见证据。宽图/小物体不能写成“无目标”，只能写“未辨识，已列review”。
Stage 2：
4. 对每个候选用下面的per-type guard反证。只有明确可见的豁免事实才能删除候选。
5. 不得仅因“分辨率低/距离不确定/需复核/partial/看起来正常/有标签块”删除core候选。
6. 删除时写stage2_rejections：类型、候选位置、命中的明确豁免、可见反证。

【reagent_management guard】
A. 先判断容器角色：
- stock/storage：柜内、货架、库存瓶、通风橱内作为stock放置的瓶、危险废物暂存瓶。
- reservoir：大型或非普通的仪器储液瓶，即使连接管路也检查内容标识。
- in_use_small_labware：正在操作的小型vial/test tube/beaker/flask及实验进行中的玻璃器皿；无标签本身不算。
- 生物安全柜/移液操作中的小型连接装置瓶，不因“连接+无标签”自动算stock。
B. 对stock/storage/reservoir分别回答：
- label_present：是否看到标签块？
- content_identity_legible：能否辨识内容品名？
二者不得合并。有白色/彩色标签块但品名空白、背向、遮挡或不可辨，不可直接no；保留partial并指出具体瓶。
C. 区域告示、柜门“hazardous waste”等标志不能替代瓶身内容标签。
D. 若主化学名清楚可读，标签泛黄、污渍、外观撕裂或批号区损伤不单独触发reagent。
E. 化学品在水槽/餐具/杯盘附近或上方，不单独触发当前reagent；写review_needed=scope_colocation。只有独立可见的瓶签/容器/储存缺陷才列reagent。
F. 远景历史图如只能确认stock且内容标识不可辨，保留候选并写review_needed=label_resolution；不要用“老照片”作no理由。

【packaging_damage guard】
A. 破裂、碎裂、缺口、裂纹、崩边的玻璃器皿/试剂瓶/温度计/包装容器均算yes或partial；空容器也算。
B. 扫描货架下方和地面碎片；旋转图先归一方向。若见玻璃样碎片但边界不清，列partial并review，不直接no。
C. 破损与泄漏独立判断；不要因已列spill而省略packaging，反之亦然。

【spill_or_obstruction guard】
A. 可见湿滩、润湿区域、液滴、金属汞珠、正在泄漏均可yes/partial；不要求堵通道。
B. 湿滩写润湿/反光边界；液滴/汞珠写珠状点位置。陈旧干痕、单纯颜色、普通台面反光不足。
C. 特别检查台面左侧、托盘外、瓶底周围和地面，不得只检查瓶子。
D. cleanup_in_progress单独记录。清理动作不能抹掉仍自由存在的液体/汞珠。
E. 只有实际堵通道/出口才附obstruction语义。

【flammable_near_heat guard】
A. 分别写active_heat_evidence与independent_combustible_evidence。
B. active heat：可见明火、明确高温/运行指示；状态不清但有其他明确证据时可partial。
C. independent combustible：松散纸张、塑料包装、明确的独立可燃材料、已识别易燃液体。
D. 不得从液体颜色、透明/棕色外观、洗瓶常见用途或设备品牌猜“易燃”。
E. 软管、卡夹、气球、被加热容器和正常装置连接件不算独立燃料；正常垫纸/装置部件与松散纸堆要区分。
F. 明火旁松散纸张或大量一次性塑料仍保留yes/partial；不要因它们属于实验用品就豁免。
G. 受控小杯焰色演示且无独立燃料，不列heat；台垫材质不清不得猜织物/木头。

【food_or_drink / container_bulging / PPE】
- 四个core类型全部扫完后才检查food_or_drink和container_bulging。
- food只算已开封/正在食用/暴露食品饮料；未开封瓶装水、杯盘本身不算。
- ppe_missing一律不报。

【auto / status】
- 任一core候选经Stage 2仍成立（包括partial、中低置信、需复核）：列入predicted_risk_types，auto_decision_allowed=true。
- 无core风险：predicted_risk_types=[]，auto=true，status=no。
- 仅gap类型：只有完成core扫描后才可auto=false；status=partial而非用abstain逃避判断。
- abstain仅限图不可读/严重遮挡且无core候选；不得因“不确定”abstain。

【每图输出】
{
 "sample_id":"...",
 "stage1_candidates":[{"type":"...","object_location":"...","visible_evidence":"..."}],
 "stage2_rejections":[{"type":"...","object_location":"...","explicit_guard":"...","visible_counter_evidence":"..."}],
 "predicted_risk_types":["..."],
 "auto_decision_allowed":true,
 "prediction_status":"yes|partial|no|abstain",
 "confidence":0.0,
 "evidence":"简短画面依据",
 "review_needed":["label_resolution|cleanup_in_progress|policy_conflict|scope_colocation|..."],
 "per_type_checks":{
   "reagent_management":"容器角色；label_present；content_identity_legible；结论",
   "packaging_damage":"...",
   "spill_or_obstruction":"...",
   "flammable_near_heat":"active heat；independent fuel；结论"
 }
}
最终自检：core四类均已回答；所有partial core均auto=true；未以“有标签但不可读”直接no；未从颜色/常识猜易燃；旋转图已归一；多标签未互相覆盖。
```

### 预注册实验约束

- **只改 prompt**；模型、decoding/settings、阈值、roster、图像、scorer、gold 全部不变。
- 本轮不重跑。下一轮先做小范围格式自检，再由常驻/下一轮安排盲评。
- 因 r785 已参与本次诊断和措辞设计，后续 r785 重跑只能算回溯调试，**不再作为独立验收**；验收需 fresh blind holdout。
- 配对报告所有 v2 hit → v3 miss 的转移；硬门槛是不得把既有 v2 conservative hit 变成 miss，不能只报汇总召回。
- 同时报：保守样本命中/漏报、18/40 口径的阴性自动 FP、per-type TP/FN/FP、positive abstain、阳性样本额外错标、review_needed 比例。
- heat 支持数仅 3，禁止据此做强 per-type 结论。

## 8. 需优先人审 / 统一口径

1. **远景 reagent**：`commons_245`、`commons_092`、`commons_141`（阳性）与 `risk_111`、`commons_095`（阴性）。
2. **heat 范围**：`commons_317` 的 heat、`risk_074`、`extheat_015`；`extheat_034` 的受控演示是否统一排除。
3. **spill cleanup**：`extkimi_003/004/005`，尤其 `extkimi_003` 的“可见汞珠但 no”。
4. **汞图多标签**：`extkimi_001/009/010`、`epa_big_piney_mercury_spill`。
5. **低清破损**：`epaextra_002`，建议确认可见碎片是否足以支撑 packaging gold。

## 9. 限制

- manifest 标记 `candidate_holdout_labels_complete_NOT_acceptance_ready`；42 AI consensus +29 user adjudications，并非全部双人独立标注。
- `risk_210` 与 `commons_170` 为同画面不同 ID，18 个 FP 样本不等于 18 个独立失败机制。
- 所有“预计救回/压 FP”均为读 gold 后的回溯估计，未经过 v3 盲测。
- 结构化逐样本清单和计数对账见 `risk_miss_analysis_r809.json`。
