# 7类风险端到端能力/缺口矩阵（r744；面向“无人值守安全员”4天冲刺）

- 生成时间：2026-12-19（Asia/Shanghai；r744 快照，含 `a4_normal_candidate_policy_r743`、`autonomous_risk_shadow`、`data_scout_r743`、`v2_tiled_fusion_probe_r744`）；角色：`risk-matrix-r744`；任务：task-80。快照时并行在跑、尚未落入本报告的：task-81 对象级 IoU、task-82 容器微调第二轮、task-83 热源专项训练 pilot、task-84 PPE/HB1204 pilot；它们落地后应另补证据，不纳入本表数字。
- 范围：**只读盘点 + 新报告**；零 API、零模型推理、零训练、未改数据/默认/blind、未 git commit/push。仅写本文件与同名 `.json`。
- 一句话：**7 类风险没有一类有“端到端漏报<10%”的达标证据；没有独立盲金标；没有一类可以自动确认，整体仍 NO-GO。** 唯一有较强 post-hoc 数字的是“容器计数 proposal”（不是风险成立），唯一有直接人工计数分母的是热源（GT=10，但零样本最高仅 2/10）；其余 5 类主要是 A4 VLM 候选、规则卡/护栏原型、流式事件 smoke 和正常图候选，**没有 per-risk 人工正例、召回率或 FPR**。

---

## 1. 结论速览（先看）

1. **人工标签覆盖极窄**：A3 `a3_labeling_filled.csv` 45 行中，`risk_types_gt` 为空 **45/45**；有数值的只有 `container_count_gt`（37 行，GT=245）与 `heat_source_count_gt`（43 行，GT=10；8 正例图/35 零热源图）；`active_heat_visible=true` 仅 #08、#43（合计 4 个热源）。`label_region_visible_for_containers` 是容器标签区域可见性（some 20 / none 15 / all 8 / 空 2），**不是风险类型标签**。
2. **容器（作为试剂/膨胀等风险的定位 enabler）有新 GT245 post-hoc dev 数字；task-78 V2×切块融合进一步刷新最佳值**：769 配置/121 等价类搜索后，全体最高 F1 `prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all` = TP206/FP42/FN39，P83.06%，R84.08%，F1 .8357，anyhit24/26，零GT 1图/1框；零GT=0 中最高 F1 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only` = TP194/FP27/FN51，P87.78%，R79.18%，F1 .8326，anyhit23/26，零GT 0/0，Go3 PASS；但 **R≥70 且 P≥90 且零GT=0：0 个等价类，未找到**。基线仍可引用：V2 R64.49%/P92.94%；tiled full+2×2 R66.53%/P84.46%；full+3×3 R76.73%/P83.19%；tiles2×2+3×3 R77.96%/P69.20%；COCO-s@640 R48.16%/P99.16%。**这些是场景计数粗评、post-hoc 非盲 dev（769 配置在同一 dev 搜索，易过拟合）、非 bbox IoU/mAP、非验收；旧 GT241/GT240 已作废，不能混用。**
3. **热源是最大短板**：高置信路线 lab_items 0/10、chemeq25 0/10、YW-l 1/10、YW-l 2×2 2/10；低阈值 YW-l@0.05 TP5/10 但零热源 FP 4 图/5 框；VLM 复核 11 候选 true0/false6/unclear5，auto-true0。**目前只能人审分诊，不能自动确认；必须先有热源/active 人工框，再专项微调。**
4. **A4 独立视觉不是准确率**：normal30 用户确认正常图中 **22/30 帧出候选**（28 槽：reagent 22 / ppe 4 / spill 2），gateway rule16/human12、confirmed0；clean v2 正常 4 图候选 4/4→2/4，但 0/4 真正核清（2 帧靠 unable 弃权），按预注册 `stop_no_expansion` 停止。A4 dev8 正例来源标签命中 3/4，只是**来源标签、非金标**，不能当召回。
5. **护栏已做但不等于风险成立**：guard/gateway/union 的 `confirmed_findings=0` 是设计不变式，不是“没有误报”；置信门只把低置信/ unable/ 分歧候选升人审，normal30 回放候选帧仍 22→22，高置信语义 FP 照旧。`a4_normal_candidate_policy_r743` 进一步显示 normal30 的 28 个候选槽 **27/28 的 max_confidence≥0.7**，0.5–0.7 阈值完全无效（22→22 帧），0.8/0.9 阈值虽压到 12/11 帧却把 A4 正例 4→1、shadow 正例 3→1（不可接受）；目前**唯一可进的保守语义门**是 `reagent_management` 需绑定对象有记录 label 状态（`F_reagent_label_nonempty`）：normal30 22→14 帧、28→19 槽，A4 正例 4/4 帧、7/7 槽、ref-hit 3/4 不变；这是 post-hoc 小 dev 假设，需预注册测试，不是 FPR 改善。
6. **自主影子 pipeline 只是路由**：`autonomous_risk_shadow` 43 tests pass；48 帧回放 frame auto_candidate 13 / human_review_required 27 / no_candidate_with_abstention 3 / no_candidate 5；候选 52 = auto 21 / human 31；confirmed=0、auto_confirm_allowed 从未 True、errors0。**auto_candidate 仅是影子路由标签，不是确认/准确率**；normal30 中 11 帧 auto + 11 帧 human + 1 帧 abst，clean v2 0 auto / 2 human / 2 abst；两帧 auto 与 abstention class 并存（commons_005 ppe、commons_035 container_bulging）待 Lead 定策略。
7. **其余风险类型几乎未验**：PPE/spill/food 只有流式事件 smoke（ppe 视频 1 event，spill/food 0 event；事件数不是精度）与 A4 候选；packaging_damage/container_bulging 在 normal30 中 0 候选，连正例候选都未实测，只有规则卡/A4 schema。**不要写“已覆盖/已通过”。**
8. **4天现实目标**：先消除 P0 的“无热源框、无足够对象框、无快慢路接线/证据链”，再补 A4 语义 FP 门与其他风险数据；**4 天内无法把 7 类都验收**，目标是拿到可决策的 dev 证据与 Go/NO-GO 结论，而不是硬凑达标。

---

## 2. 7类风险端到端能力/缺口矩阵（主表）

图例：能力等级 L0=仅原型/未测；L1=候选可演示（shadow，必须人审/规则重入，非验收）；L2=可自动确认（**当前无任何一类**；也未被授权）。`能否自动确认`一律 **否**。

| risk_type | 现有候选/检测来源 | 规则/证据/护栏 | 人工标注/验证证据 | 最佳证据数字（现行口径；非验收） | 当前能力等级 | 能否自动确认 | 距离 Go 的缺口 / 4天优先级 |
|---|---|---|---|---|---|---|---|
| `ppe_missing` | 90类 lab_items 含 PPE 类别（v13 数据：gloves 44框/29图、goggles 46/34、lab_coat 75/33、face_shield 10、respirator 24；v10 ChemistEye 共有 671 PPE 框/566 图，仅数据覆盖，非真实EHS评测）；COCO 代理/person；流式 `video_ppe_persist`；A4 VLM ppe 候选 | `RR-PPE-MISSING-001`；guard/gateway 候选走 `rule_reentry_required`/`human_review`；`confirmed_findings=0`；A2 规则评估器有 ppe_checks 白名单但无真实 ppe facts 试点 | 无 per-risk 人工正例/负例标签（A3 `risk_types_gt` 0/45）；仅 normal30 30 张用户确认正常图与 A4 正常候选作反向证据；blind_v2 仅 provisional；无 PPE 正例视频事件金标 | 流式 ppe 视频（90 帧，nano 与 COCO-s 各 1 事件，`project_ground_truth_events=true`、validation/passed 全 true）——**事件 smoke，非准确率**；A4 normal30 ppe candidate 4 帧/4 槽（在用户确认正常图上）；clean v2 正常 2/4 候选帧中含 ppe（006/016）；无 recall/precision | **L0 仅原型**（候选可展示） | 否（无自动确认；仅候选→人审/规则重入） | 缺：①真实EHS PPE 正/负例人工标签（当前 v10/v13 只是源域框）；②正例召回与正常图误报均未测；③风险定义未定（006 的 “未戴护目镜/手套” conf0.9 被用户判 normal）。**P1**：补真实EHS PPE 数据 + 预注册 dev（外部 HB1204 仅作候选数据源，需批准/许可核查，不直接当实验室域）。 |
| `reagent_management` | 容器 proposal 族（COCO-s@640 / V2 框池 / tiled union / 多尺度 / lab_items / YW 后验）**只能定位容器/试剂瓶，不等于试剂管理风险**；A4 VLM reagent 候选（normal30 22 帧/22 槽）；A1-D crop→OCR 仅证明链路（44 裁图 1 可读、0 新事实） | 4 张规则卡：`RR-REAGENT-LABEL-001`、`RR-REAGENT-OPEN-001`、`RR-REAGENT-COSTORAGE-001`、`RR-REAGENT-PLACEMENT-001`；A2 active-evidence→rule evaluator 原型（41 测试 + active_evidence 17=58 通过，默认 off/shadow）；A2 真实 2/2 facts、changed=False；guard/gateway/union 仅候选→人审；`confirmed_findings=0` 不变式 | 无 per-risk 人工标签；容器计数 GT245 与对象框 GT v1 是**容器计数/身份**，不是试剂风险；A3 仅 `label_region_visible_for_containers`（some20/none15/all8/空2）可作为标签可见性线索，非风险金标；A4 dev8 来源标签命中 3/4 为跨类合计（reagent 命中 ehs_003），非金标 | A3 **GT245 post-hoc dev 容器计数（含 task-78 V2×切块融合）**：全体最高 F1 `prio::full>tiles3x3>V2::iou=0.4::cut=none::all` 206/42/39，P83.06%/R84.08%/F1 .8357，anyhit24，零GT1/1；零GT=0 最佳 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only` 194/27/51，P87.78%/R79.18%/F1 .8326，anyhit23，零GT0/0；零GT0偏P `scope=all` 187/23/58，P89.05%/R76.33%/F1 .8220；最接近P≥90 `sym::full+tiles3x3::iou=0.4::cut=0.3` 170/17/75，P90.91%/R69.39%/F1 .7870，零GT0 但 R<70 且4–10桶46.27%<50，Go3 FAIL；**R≥70&P≥90&零GT0=0类（未找到）**。基线：COCO-s@640 R48.16%/P99.16%/F1 .6484；V2 R64.49%/P92.94%/F1 .7614；tiled union full+3×3 R76.73%/P83.19%/F1 .7983；tiles2×2+3×3 R77.96%/P69.20%；union full+2×2 R66.53%/P84.46%；ms 640+960+1280 R63.67%/P96.89%；零GT FP 对 COCO-s/V2/ms/full+2×2/fusion零GT0候选为 0/0，full+3×3及最高F1融合为 1/1。**均是容器计数粗评，不是试剂风险准确率**；769配置/121等价类在同一 dev 搜索，非预注册、需独立 holdout。A4 normal30 reagent 22/30 帧候选（用户确认正常）；clean v2 2/4 候选帧（006/016 仍 reagent，021/042 为 unable），0/4 核清 | **L1 候选可演示（shadow，弱）** | 否（候选/规则重入/人审；不自动） | 缺：①容器 proposal≠试剂管理；②正常图 reagent 候选高（22/30 帧）；③试剂“标签模糊是分辨率还是真实问题”的风险定义/证据门未定；④无 per-risk human GT/独立test。**P0**：在 GT245 基础上扩人工对象框 + 多 seed 微调（先解决容器定位）；**P1** 接 A4 语义 FP 门与预注册测试。 |
| `flammable_near_heat` | lab_items 90类（v13 `heat_core` 260 框/195 图：alcohol_lamp 218/153；rare：hot_plate 14、heating_mantle 12、bunsen_burner 2、muffle_furnace 10、oven 2、water_bath 1、vacuum_oven 1）；chemeq25 Spirit_Lamp 242 框/242 图；YW v2 s/m/l prompt/低阈值/切块；VLM 裁切复核；`heat_review_sheet_r743` 11 个 YW-l 候选（**非 GT**） | `RR-FLAMMABLE-HEAT-001`；guard/gateway；VLM 复核只作人审路由；无 auto-true；A2 规则评估器对热源无真实结构化 facts 试点 | `heat_source_count_gt` 43 行数值，GT=10（8 正例图/35 零热源图）；`active_heat_visible=true` 仅 #08、#43（共 4 个热源）；GT=10 不受容器 GT 修订影响；**无人工热源 bbox/active 对象标注**；r743 工作表 8 图/GT10 已备/已发，待用户回填 | 高置信：lab_items 0/10、chemeq25 0/10、YW-l 1/10；切块 YW-l 2×2 **TP2/10**（零热源 FP0）、3×3 0/10+1 FP；YW-l 低阈值 @0.05 **TP5/10（R50%）但零热源 FP 4 图/5 框**，@0.10 TP3/10 FP1 图，@0.02 TP7/10 但 FP 9 图/12 框；VLM 复核 11 候选 true0/false6/unclear5 → 人审路由 4/10、auto-true0、零热源 FP0。全部 <5/10 高精度线或靠低阈值换召回 | **L0 仅原型（人审分诊）** | 否（auto-true0；只能 shadow 人审） | 缺：①无人工热源框/active 对象 GT（仅 8 图/10 个计数，active 仅 2 图）；②真实域热源数据稀少（rare heat 42 框/42 图；alcohol_lamp 占 84%）；③零样本/prompt/低阈值/切块路线全部 NO-GO；④VLM 不能 auto-true。**P0（最高）**：先做人工热源/active 框 + 专项微调（见 §4 P0-1）。 |
| `food_or_drink` | 90类无 food 类别、无可用 food 对象框；无专用检测器；仅 A4 VLM 候选；流式 `video_food_transient`（仅事件 smoke） | `RR-FOOD-LAB-001`；guard/gateway；A2 evaluator 只能通用 facts（无真实 food pilot）；无自动确认 | 无 per-risk 人工标签（A3 0/45）；A4 dev8 `ehs_014` 的 food_or_drink 为**来源标签**命中（非用户确认金标）；无独立人工正例/负例集 | A4 dev8 4 张正例来源标签合计命中 3/4（含 ehs_014 food；non-gold）；流式 food 视频 90 帧 **0 events**（nano/COCO-s；非准确率）；A4 normal30 0 food 候选槽；无 recall/precision | **L0 仅原型** | 否 | 缺：①food 定义/风险边界；②无数据（90类无 food 框，需新建真实EHS标注）；③无正例视频事件/独立test；④A4 单类来源标签仅 1 个示例。**P1**：补定义+真实EHS标注/预注册 pilot。 |
| `spill_or_obstruction` | 90类无 spill/obstruction 类别；legacy `data/detect/labels` 有 35 个 spill 框但**图像缺失/未验证**；无专用检测器；A4 VLM spill 候选；A2 facts-only 原型；流式 `video_spill_persist` | `RR-SPILL-LIQUID-001`、`RR-SPILL-OBSTRUCTION-001`；A2 rule evaluator 对 compact spill 有结构化分支（仅 41 合成测试；默认 off/shadow）；A2 真实 2/2 crops facts 但 `changed=False`（ehs_044：`liquid_or_spill_visible=false, obstruction_visible=true, blocks_path=unknown`）；guard/gateway 仅候选 | 无 per-risk 人工标签（A3 0/45）；A4 dev8 `ehs_044` spill 为来源标签命中（1/1 来源标签；另 ehs_003/ehs_014 有额外 spill 候选）；A4 normal30 spill 2 帧/2 槽（用户确认正常图，commons_011/016）；无独立人工正例/负例 | A4 dev8 ehs_044 来源标签命中（non-gold）；A4 normal30 spill 2/30 帧候选（用户确认正常）；流式 spill 视频 90 帧 **0 events**（nano/COCO-s；非准确率）；A2 2/2 executed、facts_patch/adopt、changed=False；无 recall/precision | **L0 仅原型** | 否 | 缺：①无真实 spill/obstruction 数据与人工标签（legacy 不可用）；②A2 facts 不能自证、规则仅合成测试；③无正例视频事件；④A1-D OCR 44 裁图 1 可读、0 新事实，不提供新料。**P1**：真实EHS spill/obstruction 标注 + 预注册 dev；A2 只 shadow。 |
| `packaging_damage` | 无专用检测器/数据盒；仅 A4 VLM 候选 schema 与规则卡；A1-D 标签 OCR 1/44 可读、0 新事实（无包装收益证据） | `RR-PACKAGE-DAMAGE-001`；guard/gateway；无真实结构化 facts; rule evaluator 仅合成测试 | 无 per-risk 人工标签（A3 0/45）；A4 dev8 的 4 个正例来源标签中无 packaging；A4 normal30 0 候选；blind_v2 仅 provisional | **无实测**：normal30 0/30 帧；A4 dev8 无该类正例；无 recall/precision；仅 41 合成规则测试通过（非安全指标） | **L0 仅原型（接口/规则卡，未实测）** | 否 | 缺：①风险定义与边界（破损/受潮/标签?）；②无任何正/负例数据或标注；③无模型/候选实测。**P2**：先定义+小样本标注；4天内不占 P0 预算。 |
| `container_bulging` | 无鼓胀专用检测器/数据；容器 proposal 族（COCO-s/V2/tiled）只定位容器，不能判鼓胀；A4 VLM 候选 schema；无正例实测 | `RR-CONTAINER-BULGING-001`；guard/gateway；无真实 facts；rule evaluator 仅合成测试 | 无 per-risk 人工标签（A3 0/45）；容器计数 GT245 + 对象框 GT v1（12图）仅定位/计数，不是鼓胀 Ground Truth；A4 dev8 正例来源标签无 container_bulging；normal30 0 候选 | 容器对象 GT v1：12 图 40 提案→确认36/拒绝4，missing15，precision 36/40=90.00%，recall 36/51=70.59%（**计数级，非 bbox IoU**）；但 **鼓胀风险本身 0 实测**；normal30 0/30 候选；无 recall/precision | **L0 仅原型（仅定位 enabler，无鼓胀判别）** | 否 | 缺：①鼓胀定义与视觉线索；②无鼓胀正/负例人工标注/数据；③容器定位≠鼓胀；④对象框紧致度/IoU 未标。**P2**：定义+数据先行；可复用容器框但不得当鼓胀验收。 |

> 表内“最佳证据数字”全部是**方向性/dev/原型证据**；不要把它们和验收指标（独立 test mAP50/准确率≥90%、端到端漏报<10%）混写。
>
> 7 类共同上层：`autonomous_risk_shadow` 影子编排行（43 tests；48 帧回放 auto_candidate13/human27/abstain3/no_candidate5；confirmed0、auto_confirm_allowed 恒 False；auto_candidate≠确认），详见 §3/§5。所有 `confirmed_findings=0` 都是设计不变式；没有一类的 `auto_candidate` 获准当自动 finding。

---

## 3. 人工标注/验证证据盘点（为什么说“容器/热源以外几乎未验”）

| 证据集 | 规模/内容 | 能支持什么 | 不能支持什么 |
|---|---|---|---|
| A3 45 图（`a3_labeling_filled.csv`） | 45/45 行；`container_count_gt` 37 数值行（GT245；26 正图/11 零GT图；7 行≈）；`heat_source_count_gt` 43 数值行（GT10；8 正例图/35 零图）；`active_heat_visible=true` 仅 #08/#43（4 热源）；`label_region_visible_for_containers` some20/none15/all8/blank2；`risk_types_gt` 空 45/45；状态 single_user 22 / partial 8 / bbox_reconciled 8 / approx 7 | **容器计数**与**热源计数**、active 可见性、容器标签区域可见性；GT245 可为 post-hoc dev 计数评估 | 不是 7 类风险标签；不是 bbox IoU/mAP；不是双标/盲测/验收；是单标（部分）非盲 dev；不能把 `label_region` 当 reagent 风险标签；7 行≈不可精确当金标。 |
| V2×切块融合探针（`v2_tiled_fusion_probe_r744.md/.json`，task-78） | GT245 37 数值行；769 配置（14 symmetric 池+18 priority order+7 supplement+raw；IoU .4/.5/.6；conf cutoff none/.2/.25/.3；priority/supplement 再分 scope all/tile_only）；121 等价类；Go3 通过 100 类；零GT0且R≥70 57 类；零GT0且P≥90 10 类；**R≥70&P≥90&零GT0 = 0 类** | 容器 proposal 零GT0/高F1 新候选：`supp::V2+tiles3x3::iou=0.4::cut=0.3::tile_only` 194/27/51 P87.78 R79.18 F1 .8326 zeroGT0/0 Go3 PASS；`prio::full>tiles3x3>V2::iou=0.4::cut=none::all` 206/42/39 P83.06 R84.08 F1 .8357 zeroGT1/1 anyhit24；`supp::...scope=all` 187/23/58 P89.05 R76.33 F1 .8220 zeroGT0 anyhit21；最接近P≥90 `sym::full+tiles3x3::iou=0.4::cut=0.3` 170/17/75 P90.91 R69.39 F1 .7870 zeroGT0 但R<70&4-10桶46.27<50 Go3 FAIL；最高R 213/110/32 P65.94 R86.94 zeroGT1 | post-hoc dev、场景计数粗评、无bbox GT/无IoU mAP/非验收；**769配置同dev搜索=易过拟合，未预注册，需独立holdout**；tiles3x3是主要增益，full/2x2低置信补框主要增FP；零GT0最佳漏#10/#40/#43；F1最佳零GT单框在#38；不改默认。 |
| A3 对象框 GT v1（`a3_object_gt_v1.json/.md`） | 12 图（特选非随机）：40 提案框→确认 36 / 拒绝 4 / unclear 0；missing 15（#41 1、#37 4、#36 6、#22 4）；GT51=36+15；precision 90.00%、recall 70.59%（计数级） | 容器对象身份/位置人工确认；训练/评估的**起始**对象框；GT245 可复核 | 只有 12 图、36 确认框（train 7图/16框；val 4图/20框）；missing 无框，不是 IoU/紧致度标注；不是全量 validity≥80%；不是验收；不能支撑 7 类风险。 |
| 容器监督微调 pilot（`container_supervised_pilot.md`） | 12 图人工框；单 seed；human-only 与 human+pseudo 两臂；val 4 图/20 确认框 | **负结果证据**：human-only 学生 val mAP50 0.0499（P0.0276/R0.70/FP493），伪框学生 mAP50 0.5441；均远低于 COCO-s 基线 0.8942（P92.31/R60.00/F1 .7273） | 不能当改进/候选；样本极小、单 seed、best 在同一 val 选（乐观偏差）；human+pseudo 混入 178 个 V2 伪框非 GT；说明 4 天需更多人工框+多 seed，不能靠单次微调“交差”。 |
| A4 独立视觉（`a4_independent_vision_dev_probe.md` / `a4_normal30_independent_probe.md` / `prompt_clean_v2_postmortem.md`） | dev8：4 正例（来源标签待用户确认）+4 normal；normal30：30/30 执行、28 parse（2 HTTP400→abstain）；clean v2：4 张用户确认 normal，预注册 FP-only pilot | A4 有真实分歧信号；normal30 暴露高正常候选；可作为风险语义/FP 门分析集 | 非盲 dev/shadow；无正例金标；不是 FPR/召回/漏报验收；A4 正例命中 3/4 是来源标签；normal30 不能外推线上 FPR；clean v2 2/4 不是 FP 改善（2 帧为 unable 弃权），0/4 核清。 |
| A4 normal30 语义门诊断（`a4_normal_candidate_policy_r743.md/.json`，r743 新） | normal30 有效 28 帧（22 候选帧/28 槽：27/28 槽 max_conf≥0.7；22 候选帧全含 reagent）；A4 正例参考 4 帧/7 槽；GLM shadow 4 帧/3 槽；post-hoc 离线回放 | normal30 的 FP 是**语义/可见性**问题，不是置信度问题；0.5–0.7 置信门无效（22→22），0.8/0.9 杀正例（4→1、shadow 3→1）；`F_reagent_label_nonempty` 保守门 normal30 22→14 帧/28→19 槽，且 A4 正例 4/4 帧、7/7 槽、ref-hit 3/4 不变；软替代 `F_reagent_cue` normal30 22→15帧/28→20槽，双正例候选帧/槽/ref-hit全不变；`G_reagent_basis_missing`（gateway已带reason但只转human不删候选）normal30 14帧/19槽却杀shadow ehs_003→shadow2/4、ref0，不稳健；`F_reagent_illegible`、`F_reagent_not_liq`、`F_drop_spill`/`F_only_reagent`、`G_any_basis_missing` 均杀正例（详见报告） | 非盲 post-hoc 小 dev，不是预注册测试/FPR/召回；normal30 22 候选帧全含 reagent，能实质降帧的语义门必须作用于 reagent；任何 ppe 门在本 dev 无正例可验；强门只能作下一轮假设，不能直接部署；需新独立集建议 normal≥60–100 + 正例≥20–30（覆盖 ppe/无标签 reagent）预注册；抑制需 shadow-only 并记录 reason，不静默 no_candidate。 |
| 自主风险影子 pipeline（`autonomous_risk_shadow.md`，task-76） | `run_autonomous_risk_shadow` shadow-only；43 tests pass；4 个既有 raw 存档 50 条→处理 48 帧；frame auto_candidate 13 / human_review_required 27 / abstention 3 / no_candidate 5；候选 52=auto21/human31；clean v2 auto0/human2/abst2；normal30 auto11/human11/abst1/none5；confirmed0、auto_confirm_allowed violations0、errors0；1 帧 gate `no_candidate_guard_flagged`→human | 影子编排/路由/审计可跑；auto_candidate 是“可进快路预筛/后续核验”的影子标签；fail-closed/不改入参/禁止字段零泄漏；2 帧 auto 同时带 abstention class 已保留 | 不是默认链路、不写 finding/账本、非验收；auto_candidate 不是正确性/确认；normal30 仍有 22 帧非 clean（11 auto+11 human）；auto+abstention 冲突策略未定；HTTP400 2 帧跳过，分母 48≠50；43 tests 非安全指标。 |
| 流式全链影子（`streaming_coco_s_shadow_r723/r724` + `streaming_tiled2x2_shadow_r728`） | 3 段项目真实视频（spill/food/ppe）各 90 帧、real-time；COCO-s@640 处理 251/270、drop19≈7.0%、9.24–9.35 FPS；nano 248/270、8.72–9.50 FPS；@960 处理 49/53、drop41–46%；tiled full+2×2 2.66–2.78 FPS、drop71–72% | 操作/延迟 smoke：快路候选 COCO-s@640；高精度路线应异步；事件 smoke（ppe 1 事件） | sensor provider unavailable、slow VLM/OCR/chemical 为模拟 sleep、不测检测精度；3×90 帧短 run；事件数不是准确率；不证明≥1FPS 完整真实链；不改默认、非验收。 |
| 快慢双路异步原型（`dual_path_async_prototype.md`，r743 新） | 3 视频×120 帧/10fps：fast-only 10.04–10.05 FPS/120 帧/drop0；dual 快路 10.04–10.05 FPS/drop0；慢路 21/21 完成、覆盖 100%、detect p50 318.79/335.42/328.52ms；burst 60 提交/35 完成/25 被覆盖丢；timeout 21/21 回退；证据 119 条；全程快路 p50 42–49→57–59ms（+8–16ms） | 原型/影子调度与证据链可行；快路不等慢路；timeout 回退 | **不是默认 runtime、不是精度/验收**；快路只含读帧+检测（不含 tracker/rules/gateway/VLM/传感器）；3×12s 短素材、单次 run；p50 有 +17–38% 并发代价；原型自定阈值；不能和 r724 整链数字直接比。 |
| 规则/护栏/证据链测试 | A2 rule evaluator 41+active 17=58 测试；gateway 244 对抗 +27=271 测试，关联 10 文件 387；A4 union 8 帧：13 候选=human11/reentry2、confirmed0；guard 置信门 20 帧回放：clean v2 4R/0H→1R/3H、021/042→no_candidate_with_abstention、A4 IND 7R/6H→3R/10H、normal30 候选帧 22→22、rule 16→15、human 12→13、1 abstention；20/20 帧 confirmed0、输入未改 | 安全边界/回归/可审计性：低置信升人审、unable 弃权上报、union 仅把人审队列补齐、confirmed 永不发出 | 不是准确率/FPR 收益；normal30 回放 22→22 说明高置信语义 FP 未解；guard ok/needs_human=0 不等于风险成立；confirmed=0 是设计不变式。 |
| blind_v2 内部快照 | 147 行；human no26/partial8/yes9；merged yes96/partial25/no26；**104 provisional-only**；source 授权 147 pending；`is_gold=false`、`blind_metric_eligible=false`；未冻结、未运行 blind | 可作为待审内部快照/流程输入 | **不能当盲测金标/验收结果**；不能生成 frozen labels/run blind 指标；blind_v1 已冻结 FAIL（19 图 TP11/FP5/FN8，漏报 42.11%），不可重跑/调参。 |
| 90类/源域数据（`data_scout_r743.json` 等） | v13 clean weak2：90类、train 8,346/16,419 框；PPE 199 框/130 图；heat_core 260 框/195 图；ChemEq25 25类独立 test mAP50 0.9859 等 | 数据可用性/域内子目标/训练来源盘点；PPE/heat 数据量有限；源域模型强 | 不是真实EHS测试；真实域迁移低（旧GT241口径 chemeq25 容器 R2.49%、热源0/10，未在r741重算）；90类训练数据不在仓内（unified_v* 位于 D:\XHHinfo\datasets）；spill/food 无可用框；不能拿训练集/旧泄漏指标充数。 |

**关键口径**：
- **容器 GT245 评估**：37 数值行、26 正图/11 零GT图；TP=min(pred,gt)、FP=max(0,pred-gt)、FN=max(gt-pred)、micro 求和；**不是 bbox IoU/mAP**。在 769 配置/121 等价类后，最高 F1 206/42/39（P.8306/R.8408/F1 .8357，零GT1/1，anyhit24）与零GT0 最佳 194/27/51（P.8778/R.7918/F1 .8326，零GT0/0，anyhit23）；**R≥70&P≥90&零GT0 不存在**。仍 post-hoc dev、单标/含≈、非盲、同 dev 搜索、无独立 test；不能当验收。旧 GT241/GT240 数字已作废（r741/r743 重算）；`#36` 终局漏6→GT7、GT245（CSV 仍7），GT240→GT245 仅 #25 2→7。
- **热源 GT=10**：43 图数值（8 正例/35 零热源），当前值不随容器修订改变；`#08` active 1、`#43` active 3（合计4 active 热源）；工作表候选框 11 个是 YW-l 模型候选（非 GT）。
- **A4 normal30**：22/30 帧候选（占已执行 73.3%），28 槽 reagent22/ppe4/spill2；HTTP ok 28/30、parse 28/30、2 HTTP400→abstain；tokens 122,432、中位 39.1s；gateway rule16/human12、confirmed0。**是用户确认正常 dev 上的候选，不是线上 FPR。**
- **A4 dev8**：8/8 parse，13 候选，正常 4/4 有候选；正例来源标签命中 3/4（ehs_003 reagent、ehs_014 food、ehs_044 spill；ehs_028 参考 flammable 未命中，返回 reagent）；4 正例来源标签待用户确认，**不是金标**。clean v2：4 正常图 4/4→2/4 候选帧、槽 6→4，但 0/4 真正核清；按预注册停止。
- **无 measured 端到端漏报**：blind_v1 冻结 FAIL（漏报 42.11%）；blind_v2 未授权/未冻结/未运行；所有 A4/A2/流式数字都是 dev/shadow/prototype；不得写“漏报<10% 达标”。

---

## 4. 4天 P0/P1/P2 行动清单（给“无人值守安全员”排序）

> 排序原则：**P0 = 4天内不做就无法判断 Go/NO-GO 的关键路径；P1 = 能显著提升可信度/降 FP 或补齐其他风险类型；P2 = 验收与上线前置，越早启动越好但按 P2 编排（授权在用户/来源方，不占算法工时）。** 所有训练只对 dev 训练集/开发者可见标注；**blind_v1 不重跑不调参；blind_v2 未冻结前不用于选模/调参**。

### P0（D1–D3，阻塞 Go 的关键路径）

**P0-1 热源人工框 + 热源专项微调（第一优先；对应 `flammable_near_heat`）**
- D1：用 `heat_review_sheet_r743`（8 张正例图、原GT=10、active=#08/#43、11 个 YW-l 候选仅参考）回收**人工热源/active 框**；将 GT10 从“计数”升级为“对象框+active”标注；同时补至少约 **30 张热源正例图 / 30–45 个热源框**（验收建议的下限）和零热源 hard negatives（A3 35 张零热源图 + curated normal）。
- 并行状态：task-83 `heat-specialist` 在本快照时已接活（先查 A3 泄漏/数据布局→heat_source 数据集→CPU 微调 1–2 配置→A3 43 图 conf sweep）；**本表尚未纳入其结果**，落地后以其报告为准。
- D1–D2：数据组装：v13 `heat_core` 260 框/195 图（alcohol_lamp 218/153；rare 42 框/42 图）；ChemEq25 `Spirit_Lamp` 242 框/242 图可作 `alcohol_lamp` 补充（注意：ChemEq25 是 90类族源，需先核对与 v13 去重/泄漏）；rare-heat 光/几何增广只做人工验收后子集；外部 ISFire-4 火焰/烟（Zenodo CC BY 4.0，157MB）仅作有条件数据源，若引入需用户批准与独立 `flame` 类/过滤方案，且先确认不混类；加入零热源负例。
- D2–D3：训练/消融**热源专项**（从 v13 90类或单独热源头初始化；固定 seed、早停、与 v13/YW-l 同预算对比）；在 held-out A3 热源 dev（8 正图/35 零图，GT10）+ 人工热源框上评估：报告 TP/10、零热源图/框 FP、active heat 命中（#08/#43）、mAP50（如有人工框）；**目标 >5/10 且 FP 可控**，否则如实报 NO-GO，不降阈值/不 prompt-only 刷 dev。
- 禁止：继续 YOLO-World prompt-only/低阈值/切块/zero-shot 刷分；VLM auto-true；把 `heat_review` 候选当选框；在 blind_v2 上调参。

**P0-2 人工对象框扩容 + 容器多 seed 微调（对应容器 proposal / reagent enabler）**
- 现状：`a3_object_gt_v1` 仅 12 图、40 提案→36 确认/4 拒绝、missing15，precision 90.00%、recall 70.59%（计数级，无 IoU）；`container_supervised_pilot` human-only 单 seed 失败（mAP50 0.0499，P0.0276，R0.70，FP493；COCO-s 基线 mAP50 0.8942 / P92.31 / R60.00 / F1 .7273）；human+pseudo 0.5441 仍远低。
- D1：扩大人工 bbox 标注批次（目标约 **40–60 图、120–200 个确认对象框**，参考 data_scout 估计；优先 real_ehs_curated/upc 的富框/困难图，覆盖 4–10 桶与零GT 图）；补**框紧致度/IoU**或至少复核框边界（现只确认“是不是容器”）；保留独立 holdout 图（按图划分）。
- D2–D3：用人工框（可加 COCO 预训练初始化）做 **多 seed（≥3）容器微调/消融**，对比 COCO-s@640 与 V2/切块；报告 val mAP50、P/R/F1、FP 框数、A3 GT245 计数（post-hoc dev）。**不把伪框蒸馏、单 seed human-only、pseudo 臂当候选**（已有负结果）；若多 seed 仍不能超过 COCO-s 0.8942 基线或 FP 不可控，停止微调、保留 COCO-s/ V2 作为 shadow，并说明需更多标注。
- 并行状态：task-81 对象级 IoU 评估、task-82 容器微调第二轮（切块高召回教师伪框+人工框，同 val 20 框）在本快照时已接活，**结果未纳入本表**；task-82 若落地应检查是否仍为单 seed/小 val、是否真提升并单独标注“未验收”。
- 目标：把“容器定位”从 COCO proxy 的 48–77% 计数提升到**验收前可复现的 mAP50/validity 证据**；但不把容器 proposal 直接称 reagent risk 达标。

**P0-3 快慢双路异步 + 证据账本（对应流式操作与可审计）**
- 现状：双路原型（3×120 帧/10fps；快路 10.04–10.05 FPS、120/120、drop0；慢路 21/21、覆盖100%、p50 318–335ms；burst 60→35/丢25；timeout 21/21 回退；119 条证据；全程 p50 +8–16ms）只证明调度/证据链原型，非默认 runtime；r724 整链 9.24–9.35 FPS/251/270/drop19≈7.0%（3×90 帧；sensor unavailable、slow 模拟）。**两套数字不能直接对比。**
- D1–D2：将快路（COCO-s@640）+ 异步高精度慢路（tiled union/V2）冻结为 shadow；接**每帧证据账本**：快路框/类别/帧号/PTS、慢路 job provenance（frame/pts/trigger/tile/原图坐标/NMS）、同帧快路 fallback、timeout/失败/覆盖丢弃、调度与推理耗时；明确 `fast_result` 永不等待 slow；保留 latest-wins 丢弃与 timeout 回退语义。
- D2–D4：扩展到更多/更长真实视频（不只 3×12s/3×90 帧）、回归测试、负载/优先级隔离、rollback flag；用特征开关默认 off，记录 shadow→canary→rollback 演练；**不宣称生产 SLA/完整真实链≥1FPS**，除非整链 sensor/OCR/VLM 实际接入并测得。
- 验收口径：快路处理率/丢帧/FPS、慢路覆盖率和回退正确性、证据链可追溯；精度另立（容器/热源/风险 not here）。

### P1（D2–D4，降正常图语义 FP 与补其他风险类型）

**P1-1 A4 FP 语义门 + 预注册测试（对应 reagent/ppe/spill 正常图高候选）**
- 根因已定位（`prompt_clean_v2_postmortem`）：clean v2 4 个候选槽中 **3 个仅由 conf0.5 对象支撑**（006 reagent、016 ppe、016 reagent）；guard 不检查 `conf`/像素大小/可见性；gateway 见“标签/字迹/模糊”“person+护目镜/手套”即放行 → 4 槽全 `rule_reentry_required`、0 human。006 ppe 是 **conf0.9 的可见事实**（未戴护目镜/手套）但用户判 normal → 风险定义/政策边界冲突，**prompt-only 无法压掉**。
- D1–D2：请用户澄清风险语义：普通教学/实验场景是否要求护目镜/手套？500px 图看不清标签 vs 标签真实模糊/缺失如何算？把“看不清→unable_to_check”与“可见违规→规则重入”分开；对 006/016/021/042 的 normal 判定写成可检验政策；同时确认 4 张 dev 正例来源标签（非金标）。
- D2–D3：实现**语义 FP 门原型**（shadow）：低置信/仅形状颜色；对象尺寸过小/距离远；label 不可辨来自分辨率而非真实缺失；污染证据/证据与属性不符；规则结果与用户 normal 定义冲突；unable 作为“未核清”而非静默 through；gateway 消费 abstention（当前 `no_candidate` 不会因 unable 升级，已知）。与 guard/union 协同，保留 confirmed=0 不变式。
- D3–D4：**预注册测试**（同时含正例与正常图，固定集/固定阈值，先写 stop/continue 规则；normal-only 如 clean v2 只是 FP-only）；报告候选帧、候选槽、人审负载、正例来源命中/任何正例损失，不使用“FPR 降低”表述直到盲测。**禁止再 prompt-only 扩样/同一 4 图刷分**（clean v2 已 `stop_no_expansion`）；guard 置信门不再单独宣称治 FP（normal30 回放 22→22）。
- 现有最优线索（`a4_normal_candidate_policy_r743`，仅 post-hoc dev）：置信度阈值门均不可行（0.5–0.7 无效；0.8/0.9 杀正例）；**仅进入下一轮预注册 shadow 测试**的保守门：`F_reagent_label_nonempty`（reagent 绑定对象至少有一个被记录的 label 状态）normal30 22→14 帧、28→19 槽，A4 正例 4/4 帧、7/7 槽、ref-hit 3/4 不变；加 `C_cap1`（每帧至多1候选）normal30 14 帧/14 槽、正例 4/4 帧（7→4 槽）、ref-hit3/4；软替代 `F_reagent_cue`（证据含标签/标贴/字迹/字样/文字）normal30 22→15 帧/28→20 槽且双正例候选帧/槽/ref-hit 全不变；更强 `F_reagent_label_observed+F_ppe_cue` 22→10 帧/28→12 槽，但丢 `label=absent` 试剂候选与无明确“未戴/未穿”的 ppe 候选（**0 个 ppe 正例，召回未验**），只能作假设。**否决**：`G_reagent_basis_missing`（gateway 现仅转 human 不删候选）虽 normal30→14 帧/19 槽，却杀 shadow ehs_003(readable)→shadow 2/4、ref0，不稳健；`F_reagent_illegible`、`F_reagent_not_liq`、`F_drop_spill`/`F_only_reagent`、`G_any_basis_missing` 均杀正例。**所有门都需新独立集（建议 normal≥60–100 + 正例≥20–30，覆盖 ppe/无标签 reagent）预注册测试，不能直接改默认；抑制需 shadow-only 并记录 reason，不静默 no_candidate。**

**P1-2 其他风险类型数据（ppe / spill / food / packaging / container_bulging）**
- D1–D2：按优先级补真实EHS标签：**PPE**（先定义“缺护目镜/手套/实验服”等；v13 仅 199 框/130 图，v10 ChemistEye 671 框/566 图；外部 HB1204/PPE_Detection CC BY 4.0 256MB、3,089 图，仅条件候选，需用户/许可批准并核查域差）；**spill/obstruction**（90类无框；legacy 35 spill 框图像缺失/未验证，不可用；需新建真实EHS标注/正例视频）；**food_or_drink**（90类无 food；需定义与标注）；**packaging_damage**（无框/无候选实测，先定义破损/受潮/标签？再小样本标注）；**container_bulging**（无数据；先定义鼓胀视觉线索；容器框只作定位起点）。
- 并行状态：task-84 `ppe-pilot` 在本快照时已接活（HB1204 下载→标签抽查→80/20→CPU 微调；≥300 train 图、≤20 epoch），**结果未纳入本表**；即便落地也只是工地域 PPE 数据 pilot，不等于实验室真实 EHS 验证。
- D3–D4：每类做**极小预注册 pilot**（10–30 图/视频），只测“候选可发现 + 人工核验一致性”，不把 A4 来源标签/候选当召回/FPR；无数据时写清“未测”，不填数字。
- 数据纪律：A3 45 图只是 dev 计数，不是 7 类风险标注；real_ehs_curated 45 图可用于新标注；不混入 blind_v1/v2；旧 detect labels 仅作线索；没有可用 spill/food 本地框。

### P2（D3–D4/并行前置，验收与上线）

**P2-1 blind_v2 授权 + 104 provisional 复核 + 双标/仲裁 + 冻结金标**
- 现状：147 行内部快照，human no26/partial8/yes9；merged yes96/partial25/no26；**104 provisional-only**；source 授权 147 pending；is_gold=false/blind_metric_eligible=false；7 detail missing 已补齐至 0（v2.2），但**仍非金标**；未运行 blind_v2。
- 动作：D1 就启动授权（用户/来源方）；逐条复核 104 provisional（缺 human type/evidence 的补录；冲突如 0097 已按 no-label partial 落盘）；对独立样本做**双标 + 仲裁 + QC**（不能单标）；生成版本化 frozen labels/manifest 仅在所有条件满足后；**冻结前禁止用 blind_v2 选模/调参/评测**；blind_v1 冻结 FAIL 42.11% 不重跑。若 4 天内无法完成授权/冻结，最终只能报 dev 证据与 NO-GO，不能报盲测。

**P2-2 上线/回滚/部署（仅 Go 之后；当前不做“可上线”宣称）**
- 当前：默认 off，新模块未接主线；无生产部署/feature-flag 切换/回滚演练；无线上默认权重变更。已有 1917–1931 tests 全绿（工程回归，不是安全指标）。
- 动作（D4 起准备）：feature flag 默认 off + shadow→canary→rollback 演练；保留旧配置/旧权重与回退脚本；灰度/监控（候选量、人审队列、confirmed=0、延迟/丢帧/超时）；human-in-the-loop 路由（绝不自动 confirmed）；审计证据账本接 A7 原型；验收仍需独立 clean test（mAP50/准确率≥90%）与端到端漏报<10% 的盲测证据，当前均未具备。
- 根因门：不解决热源（≤2/10）、对象框/validity、A4 正常 FP、blind 金标，任何部署都只能是 shadow/人审辅助，不是“无人值守安全员”。

### 4天日程（建议排期，按天合并交付）

| 天 | P0 | P1 | P2/里程碑 |
|---|---|---|---|
| **D1** | 热源人工框回收 + 数据组装（GT10→对象框；补≥30正例图）；对象框扩容标注启动/协议；双路原型冻结 shadow + 证据账本 schema | 用户澄清风险语义 + 4 正例来源标签确认；A4 FP 错误分类复核；其他风险数据盘点（PPE/Spill/Food/包装/鼓胀） | blind_v2 授权启动；104 provisional 复核启动；冻结 dev test 划分 |
| **D2** | 热源专项微调 v1 + 消融；容器多 seed 微调 v1（人工框；无伪框）；双路多视频/证据链接线 | A4 语义 FP 门原型（shadow）；PPE/Spill/Food 标注方案 + 小样本 pilot；packaging/bulging 定义 | blind_v2 双标/仲裁排期；不碰 blind 做选模 |
| **D3** | 热源迭代/止损判断（是否>5/10且FP可控）；容器 v2/基线对比（是否超 COCO-s mAP50 .8942/FP可控）；双路负载/timeout/回退测试 | A4 预注册测试（正例+正常）；其他风险 pilot 结果；不达标就写未测 | blind_v2 冻结检查；rollback flag/测试 |
| **D4** | 汇总：容器/热源/双路 dev 证据与 NO-GO/条件 Go 判断 | A4 门/其他风险证据汇总（非验收） | blind_v2 若未冻结→明确不报盲测；Go/NO-GO 评审；shadow→canary→rollback 演练计划（不做上线） |

---

## 5. 能说 / 不能说（答辩与对外口径）

### 能说（有证据，但必须带限定词）
- **容器 proposal 方向有可复现进展**（A3 GT245，post-hoc 非盲 dev，场景计数粗评）：task-78 V2×切块融合 769 配置/121 等价类中，全体最高 F1 `prio::full>tiles3x3>V2::iou=0.4::cut=none::scope=all` 206/42/39（P83.06%、R84.08%、F1 .8357、anyhit24、零GT1/1）；零GT=0 最佳 `supp::V2+tiles3x3::iou=0.4::cut=0.3::scope=tile_only` 194/27/51（P87.78%、R79.18%、F1 .8326、anyhit23、零GT0/0）；次选零GT0偏P `scope=all` 187/23/58（P89.05%、R76.33%、F1 .8220、anyhit21、零GT0）；`sym::full+tiles3x3::iou=0.4::cut=0.3` 170/17/75（P90.91%、R69.39%、零GT0）但R<70且4–10桶46.27%<50，Go3 FAIL；最高R 213/110/32（P65.94%、R86.94%、零GT1/1）。基线：COCO-s@640 R48.16%/P99.16/零GT0；V2 R64.49%/P92.94/零GT0；full+2×2 R66.53%/P84.46/零GT0；full+3×3 R76.73%/P83.19/零GT1/1。**R≥70&P≥90&零GT0=0 类（未找到）**；所有数字仅 post-hoc dev/场景计数/无bbox GT，769 配置同 dev 搜索需独立holdout，不是验收。
- **对象级人工框已有 12 图起点**：40 提案→36 确认/4 拒绝、missing15；precision 90.00%、recall 70.59%（计数级，非 IoU）；可作后续训练/评估起点，不能外推全量 validity≥80%。
- **热源有直接人工 GT=10（8正例/35零热源）**；但零样本/高置信路线最高 2/10，低阈值 TP5/10 伴随 FP；只能人审分诊，不能自动确认。
- **A4 独立视觉有真实分歧信号**；normal30 暴露 22/30 正常图候选、clean v2 2/4 normal 候选帧（0/4 真正核清）；这可作为“正常图语义 FP 高”的负面证据，不是 FPR/准确率，也不能说“独立模型更准”。
- **A4 正常图候选有语义门线索（仅 post-hoc dev）**：normal30 27/28 槽 max_conf≥0.7，置信门不行；`F_reagent_label_nonempty` 可把 normal30 从 22→14 帧、28→19 槽且 A4 正例 4/4 帧与 ref-hit3/4 不变；更强门 22→10 帧但丢 `label=absent` 与 ppe cue（0 ppe 正例），只是假设。非 FPR 改善，需预注册。
- **自主影子 pipeline 可跑（shadow-only）**：43 tests；48 帧回放 auto_candidate 13 / human 27 / abstain3 / none5；52 候选 auto21/human31；confirmed0、errors0；auto_candidate 只作影子路由、不是确认；2 帧 auto+abstention 策略待定。
- **护栏行为已做回归**：244+27=271 gateway 对抗测试、41+17=58 rule 测试；union 13 候选=human11/reentry2；guard 置信门把低置信/ unable/ 分歧升人审；20/20 confirmed0、输入未改；normal30 候选帧 22→22（如实说明未治高置信 FP）。
- **流式操作 smoke**：COCO-s@640 3×90 帧全链影子 9.24–9.35 FPS、251/270、drop≈7.0%、validation/passed 全 true；双路原型快路 10.04–10.05 FPS/120帧/drop0、慢路 21/21 覆盖100%、超时回退正确；均为原型/影子，sensor 不可用、slow 模拟、不是精度/验收。
- **容器微调负结果**：单 seed human-only mAP50 .0499（P2.76/R70/FP493）远低 COCO-s 基线 .8942（P92.31/R60/F1 .7273）；human+pseudo .5441 仍低；说明当前不能用小样本单 seed 微调替代基线。

### 不能说（明确禁区）
- ❌ 不能说整体或任一风险类型“已达 Go / 通过验收 / 可上线 / 可自动确认”；目前无 L2，全部只能 shadow/人审/规则重入，`confirmed_findings` 恒 0 是设计不变式。
- ❌ 不能说“端到端风险条件漏报<10% 达标”：无独立盲金标；blind_v1 冻结 FAIL（漏报42.11%）；blind_v2 未授权/未冻结/未运行；A4/A2/流式均非端到端验收。
- ❌ 不能说 A4 “FPR 降低/召回提升/漏报<10%”：A4 normal30 是用户确认正常 dev 上的候选帧（22/30），不是线上 FPR；dev8 命中 3/4 是来源标签（待用户确认、非金标）、无正例分母/无置信区间；clean v2 4/4→2/4 中 2 帧只是 unable 弃权，0/4 核清，按预注册停止，不能当 FP 改善。
- ❌ 不能说 `confirmed=0` 等于“无误报”：它是 gateway 不变式；A4 normal30 28 槽→gateway rule16/human12、confirmed0，但候选本身在正常图上大量出现；guard 仅升级低置信，normal30 回放仍 22 候选帧。
- ❌ 不能把 A3 GT245 容器数字或 task-78 融合探针当 mAP/bbox IoU/准确率/独立test/验收；GT240/GT241 旧数已作废，不得混用；769 配置/121 等价类是在同一 GT245 dev 上 post-hoc 搜索、非预注册、易过拟合（R≥70&P≥90&零GT0 仍 0 类）；Go3 PASS 仅容器三项子门槛、非整体验收；对象 GT v1（12图，36/40确认，missing15）只计数级、特选、非随机、无独立/无框紧致度，不能称全量 validity≥80%；7 行≈、单标、非盲 dev 是明确限制。
- ❌ 不能把热源低阈值 TP5/10、TP7/10 当可用：@0.05 FP4图5框、@0.02 FP9图12框；VLM 复核 auto-true0；高置信仅 0–2/10；只能人审分诊，不能自动。
- ❌ 不能把容器学生 human-only mAP50 .0499 / human+pseudo .5441 当改进/候选/可部署；也不能把 V2 伪框教师蒸馏（F1 .698<基线 .711，旧GT241口径未重算）当收益。
- ❌ 不能把 `streaming_coco_s_shadow` / `dual_path_async_prototype` 的 FPS 当完整真实链实时性/验收：sensors unavailable、slow 模拟、短视频/单次 run；双路快路只含读帧+检测，p50 有 +8–16ms 代价（+17–38%），不能对齐 r724 整链 9.3FPS；原型判定阈值非 SLA；事件 smoke 不是检测精度。
- ❌ 不能把 `autonomous_risk_shadow` 的 `auto_candidate`（13 帧/21 候选）当“自动确认/准确率”；它是 shadow 路由标签，confirmed0、auto_confirm_allowed=False、未接默认、不写 finding；normal30 仍有 11 auto+11 human 非 clean；43 tests 非安全指标。
- ❌ 不能把 `F_reagent_label_nonempty` 等语义门回放的 22→14 帧 / 28→19 槽当“FPR 降低/验收”：是 post-hoc 非盲小 dev（normal30=28 有效帧、正例来源标签仅 4 帧）；强门 22→10 会丢 `label=absent` 与 ppe 线索、0 ppe 正例；需预注册正例+正常测试，不能直接改默认。
- ❌ 不能把 90类/ChemEq25 源域指标当真实EHS泛化：ChemEq25 25类独立test mAP50 .9859 仅域内子目标；真实EHS容器旧GT241口径 R2.49%（未在r741重算）、热源0/10；v13 PPE 199框/130图、heat_core 260框/195图只是训练数据盘点，非真实域评估；旧90类 .9161 旧划分不可用。
- ❌ 不能把 blind_v2 147 行 provisional 快照（is_gold=false/blind_metric_eligible=false/源授权147 pending/104 provisional-only）当盲测金标或结论；blind_v1 不得重跑/调参。
- ❌ 不能把规则 58 测试、gateway 271 测试、20/20 confirmed0、A2 2/2 facts changed=False、A1-D OCR 1/44可读/0新事实 当安全指标或收益；它们只证明链路/fail-closed/回归边界。
- ❌ 不能对 packaging_damage/container_bulging 编造任何 recall/precision/FPR；normal30 0 候选、无正例、无人工标签——只能写“未测/仅规则卡与接口”。

---

## 6. 主要证据文件索引（均在 `reports/fusion/`）

- 总览/验收差距：`round731_status_brief.md`、`acceptance_gap_register.md`、`alternative_architectures_tests_summary.md`
- 容器 GT/对象 GT：`a3_reconciled_eval_gt245_r743.md/.json`（当前 GT245）、`v2_tiled_fusion_probe_r744.md/.json`（task-78 融合探针）、`a3_object_gt_v1.md/.json`、`a3_labeling_filled.csv`、`container_supervised_pilot.md/.json`
- 热源：`heat_review_sheet_r743.md/.json/.png`；历史热源探针见 `alternative_architectures_tests_summary.md` §1 #8 与 `round731_status_brief.md`
- A4：`a4_independent_vision_dev_probe.md`、`a4_normal30_independent_probe.md`、`prompt_clean_v2_postmortem.md`、`a4_normal_candidate_policy_r743.md/.json`
- 护栏/规则：`a4_union_adversarial_review.md`、`guard_abstention_confidence_replay.md`、`a2_rule_evaluator_prototype.md`、`a2_active_evidence_dev_pilot.md`
- 自主影子/证据链：`autonomous_risk_shadow.md`；证据账本/双路：`dual_path_async_prototype.md/.json`
- 流式/双路：`streaming_coco_s_shadow_r723.md`、`streaming_coco_s_shadow_r724.md/.json`、`streaming_tiled2x2_shadow_r728.md`、`dual_path_async_prototype.md/.json`
- 数据/源域盘点：`data_scout_r743.md/.json`（任务77；只读盘点）；`a3_labeling_filled.csv`、`a3_object_gt_v1.json`
- 本轮只写：`risk_type_capability_matrix_r744.md`、`risk_type_capability_matrix_r744.json`
