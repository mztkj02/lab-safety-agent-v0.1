# 别的架构测试结果简报（给用户 / 答辩用）

- 证据窗口：round712–735（2026-12-19，Asia/Shanghai）；只读汇总仓内既有报告/JSON，零 API、未改数据/默认/权重/盲测。
- 一句话回答：**别的架构都试过一轮，整体仍未达 Go**。容器 proposal 路线有真实进展（旧 GT241 口径下 R 从 lab_items 4.98% → COCO-s@640 48.13% → V2 框池 62.66% → 切块全图+2×2 66.8% → 全图+3×3 76.76%），但全部是 **post-hoc 非盲 dev、场景计数粗评、无 bbox GT、非验收**；流式唯一操作最佳是 **COCO-s@640（3 真实视频 9.24–9.35 FPS、251/270 处理、掉≈7%、validation/passed）**。A4 独立视觉、A2 主动取证、A1-D OCR、零样本开放词表、蒸馏学生、热源各路线均未证明收益；**热源 ≤2/10、端到端风险漏报没有达标证据、对象框 validity 不能宣称 ≥80%**。

> **⚠️ 口径警告（A3 容器 GT 正在从 241 → 240 重算）**
> 用户语音最终澄清新容器 GT=**240**（#14 4→3、#19 2→1、#28 3→2、#42 5→4、#18 3→2、#41 3→4、#45 2→5、#34=3；37 个数值行不变；`a3_labeling_filled.csv` 当前数值行求和=240）。**本文所有 A3 容器 R/P/F1/桶/零 GT 数字仍是旧 GT241 口径**（37 图，含 7 行 ≈ 近似）。`a3_reconciled_eval_r741`（task-66）尚在重算、截至本报告写入时未落盘；**新口径数字发布前不得把本文旧数当新结论，发布后以 reconciled 文件替换本表**。热源 GT=10（43 图）不受本次容器修订影响。

---

## 1. 总表（架构 / 试了什么 / 最好结果 / 证据 / 定位 / 是否达 Go）

| # | 架构/路线 | 试了什么 | 最好结果（A3 容器默认旧 GT241；另注明除外） | 证据（本目录） | 定位 | 达 Go？ |
|---|---|---|---|---|---|---|
| 1 | **A3 基线 lane**：lab_items / COCO proxy nano / chemeq25 | 已有权重直接推理 43 图（容器 37 图、热源 43 图）；场景计数粗评 | lab_items 容器 TP12/FP2/FN229，P85.71% **R4.98%**；COCO proxy nano R35.68%；chemeq25 容器 TP6/FP2/FN235，**R2.49%**（与 lab 联合保守 6.64% / 乐观 7.47%）；热源 lab 0/10、chemeq 0/10。chemeq25 在其 25 类**独立 test** mAP@50=0.9859（P.949/R.963），只是域内子目标 | `a3_labeled_scene_eval_45.md`、`a3_container_recall_baseline.md`、`a3_chemeq25_full43_probe.md` | 基线 + 域不匹配证据；“域内强”≠“真实 EHS 可用” | **NO**（R 远低、热源 0） |
| 2 | **零样本开放词表 YOLO-World v2（s/m/l）** | 预注册 lab 词表；post-hoc `lab_terms`/`broad_bottle`/短词表；热源 4 套 prompt；与 COCO/lab 联合上界 | 预注册 s 容器 **R0.41%**（TP1/FN240）、热源 2/10；post-hoc s `lab_terms` R26.56%；m `lab_terms` R29.46%；l `lab_terms` **R35.27%**（TP85/FP4/FN156，P95.51%，anyhit22/26；热源 1/10）；联合乐观 58.09% / 保守 41.08%（l），仍 <60% Go 线；全部 NO-GO | `a3_openvocab_world_probe.md`、`a3_openvocab_world_large_probe.md`、`a3_openvocab_heat_prompts_probe.md` | 零样本直推**关闭**；prompt 敏感性大、dev 选 prompt 只算 post-hoc 诊断 | **NO** |
| 3 | **COCO proxy 单模型 s/m/l** | COCO 预训练 bottle/cup/wine glass 作容器代理；@640 s/m/l；s @960/@1280 | s@640 **R48.13%**/P97.48/零GT0（TP116/FP3/FN125）；@960 **R56.02%**/P97.12/零GT0（135/4/106）；@1280 R51.04%；m@640 R40.66%；l@640 R36.93% → **更大不等于更好** | `a3_coco_s_imgsz_probe.md`、`a3_coco_large_proxy_probe.md` | 轻量流式候选；@640 为流式快路；@960 折中 | **NO**（R<60；@640/960 4–10 桶 30.4/28.6%<50） |
| 4 | **轻量 ensemble（COCO n+s / +YW-s）** | 2–3 个轻量模型跨源 NMS0.5；纯 predict 延迟估计 | COCO n+s：R52.28%/P97.67/零GT0，估 8.0 FPS；+YW-s(lab)：R54.36%/P94.24/零GT1图1框，估 4.55 FPS；均 <60% 且 4–10 桶 <50% | `a3_lightweight_ensemble_probe.md` | 流式影子候选（全链未测，不直接换默认） | **NO** |
| 5 | **V2 多模型框池**（COCO n/s/m/l + YW l/m，排除 lab_items） | 6 个 teacher 框跨源 NMS0.5；10 图 CPU 延迟；顺序 vs ThreadPool 并行 | **R62.66%**/P88.82%/F1.7348（TP151/FP19/FN90），anyhit23/26，**零GT0**；桶 65.38/50.0/66.67% → 旧 GT 下容器 Go 三个数值子项满足；但检测 only 顺序 mean 903ms≈**1.11 FPS**，ThreadPool 5 模型 mean1152ms≈0.868 FPS（更慢）；全链未测 | `a3_bbox_proposals_v2.md`、`a3_v2_ensemble_fps_benchmark.md`、`a3_v2_parallel_fps_benchmark.md` | **仅离线/异步高精度 proposal**；不可作流式默认 | **仅容器子项（post-hoc 旧 GT）；整体 NO** |
| 6 | **COCO-s 切块 / 多尺度并集** | full+2×2、full+3×3 切块（overlap10%，回映+NMS0.5）；640+960+1280 框并集；切块全链影子 | union **full+2×2：R66.8%/P83.42%/F1.7419/零GT0**、桶 57.69/50/74.21（TP161/FP32/FN80）；union **full+3×3：R76.76%/P81.86%/F1.7923/零GT1**（185/41/56）、桶 57.69/50/89.31；多尺度 R63.07%/P94.41/零GT0，但 4–10 桶 **33.9%<50**；检测估算 ~354/650/554ms | `a3_coco_s_tiled_probe.md`、`a3_coco_s_multiscale_union_probe.md`、`streaming_tiled2x2_shadow_r728.md`、`POST_RELEASE_1218NOON.md` | 离线/低采样/异步高精度/慢路径；**流式：full+2×2 仅 2.66–2.78 FPS、掉 71–72%** | **2×2/3×3 仅容器子项（post-hoc 旧 GT）；整体/流式 NO** |
| 7 | **蒸馏学生**（V2 伪框→COCO-s 单类学生） | 26 train / 11 heldout（GT58），40 epoch 上限、21 epoch 早停 333.7s；conf 扫描 | 学生 conf0.25：P29.9/R89.7/F1.448/零GT3图3框；最佳阈值 0.6：P77.1/R63.8/**F1.698**/零GT1图3框；基线 COCO-s：P100/R55.2/**F1.711**/零GT0；V2 教师 F1.796 → **学生拒绝** | `container_distill_pilot.md`、`container_distill_conf_sweep.md` | 负结果；伪标签小样本蒸馏无收益，回退基线 | **NO** |
| 8 | **热源专项**（YW l prompt / 低阈值 / 切块 / VLM 复核 / lab_items、chemeq tiled） | 4 套热源 prompt；conf 0.02–0.25 扫描；2×2/3×3 切块；11 候选裁切交独立 VLM | 高置信：YW l 1/10、lab 0/10、chemeq 0/10；切块最好 **YW l 2×2 TP2/10**（零热源 FP0，med1.38s），3×3 0/10+1FP，lab/chemeq 2×2 均 0/10 → **全部 ≤2/10**。低阈值 0.05 达 TP5/10 R50%，但零热源 FP4图5框；0.10 TP3/10 FP1；0.02 TP7/10 但 FP9图12框。VLM 复核 11 候选：**true0/false6/unclear5**，全零热源 5 框被清掉但正例 #33 也 false；人审路由 4/10、auto-true0、零热源FP0 | `a3_openvocab_heat_prompts_probe.md`、`a3_openvocab_heat_lowconf_sweep.md`、`a3_yw_l_heat_tiled_probe.md`、`a3_heat_tiled_existing_models_probe.md`、`heat_lowconf_vlm_verifier_pilot.md` | 零样本/prompt/低阈值/切块**全停**；仅可 shadow/人审分诊；需人工热源/active 框 + 微调 | **NO**（<5/10） |
| 9 | **A4 独立视觉第二意见**（Command Code DeepSeek V4.1 Flash，同 B1f prompt） | dev8（4 正例+4 正常）；normal30 扩大；clean v2 4 正常图 FP-only pilot | dev8：8/8 HTTP200/parse/0 截断，13 候选，正常 4/4 候选，正例来源命中 3/4（GLM 1/4），38,628 tokens、中位 34.0s。**normal30：30/30 执行，28 parse，2 帧（commons_054/055）HTTP400→empty→abstain；22/30 出候选（22/28 可解析=78.6%），28 槽（reagent22/ppe4/spill2）→ gateway rule16/human12，confirmed0；122,432 tokens、中位 39.1s**。clean v2：4/4 parse，正常候选 **4/4→2/4**、槽 6→4（006/016 仍候选；021/042 unable），**按预注册 stop_no_expansion，不扩正例** | `a4_independent_vision_dev_probe.md`、`a4_normal30_independent_probe.md`、`prompt_clean_v2_normal_fp_pilot.md` | 第二意见/分歧信号（shadow）；**换独立模型/改 prompt 不能单独解决正常 FP** | **NO**（正常 FP 22/30；clean v2 仍 2/4；非盲） |
| 10 | **A4 第二意见网关 union + guard 置信门/弃权** | A4 分歧/union 路由；4 类网关边界 bug 修复；20 帧 guard 回放；normal30 门控回放 | 修复 4 类 bug（字符串 false 配置、空/非法 second、畸形 `risk_candidates`、`_enforce` 幂等/账目）；**244 新对抗测试 +27 既有 gateway =271 pass**（10 文件 387 pass）；8 帧回放 **union 13 候选 = human11/reentry2、confirmed0**（second-only 永不 reentry）。guard 回放：clean v2 槽 4R/0H→**1R/3H**，021/042→`no_candidate_with_abstention`，人审 required 0/4→4/4；A4 IND 13 槽 7R/6H→**3R/10H**；GLM 7 槽 5H/2R 不变 + ehs_044 `no_candidate_guard_flagged`；**normal30 回放：候选帧 22→22、rule 槽 16→15/human 12→13、仅 1 低 conf 升级、1 abstention（#048 reagent unable；5 帧 no_candidate）、after 帧决策 rule11/human_review11/abstention1（需人审 12/28）、confirmed0**；20/20 帧 confirmed0、输入不变 | `a4_union_adversarial_review.md`、`a4_second_opinion_gateway_replay.md`、`guard_abstention_confidence_replay.md`、`a4_normal30_gate_replay.md` | **安全护栏/shadow-only**：低置信升人审、unable 上报弃权、union 把第二模型独有候选送人审；**不解决高置信语义 FP** | **—（护栏，不是准确率）；不改变 NO-GO** |
| 11 | **A2 facts-only 主动取证 + rule evaluator** | 2 个 A4 候选对象裁图→relay 模型只输出可见事实；v2 按 risk_type 专用 schema；`evaluator=None`；确定性 rule evaluator 原型 | 2/2 executed、2/2 facts_patch、audit=adopt、**changed=False**；总 tokens **1,596**，llm 6.48s/5.40s；commons_016 仍答标签不可辨，ehs_044 得 `liquid_or_spill_visible=false, obstruction_visible=true, blocks_path=unknown`；rule evaluator **41 tests**（+active_evidence 17=58）全过，默认 off/shadow；**无真实 finding 改变/无收益** | `a2_active_evidence_dev_pilot.md`、`a2_rule_evaluator_prototype.md` | 只证明链路/facts schema/预算边界；收益待可信事实规则重算 + 预注册评测 | **NO** |
| 12 | **A1-D crop→OCR→受信 ocr_label 重入** | 原型 13 tests；真实 RapidOCR 跑 A4 8 图全部 44 个 risk-bound 对象裁图 | **1/44 可读**（仅 ehs_003 o6，75×119：`碳酸` 0.987 / `CaC` 0.839，2 行），其余 43/44 无可读行；总 55s；**0 新事实**（该对象 VLM 原已标 label=readable，读出与 VLM 一致）；无“VLM 说不可读→OCR 读出”的反证 | `a1_d_crop_ocr_reentry_prototype.md`、`a1_d_real_ocr_crop_probe.md` | 停原型；继续需高倍 zoom 标签 crop / 更高清源图，非整瓶 bb | **NO** |
| 13 | **流式全链（真实项目视频影子 benchmark）** | 3 段真实视频×90 帧 real-time：真实 YOLO+ByteTrack+rules+fusion（sensors unavailable）+slow 模拟；nano vs COCO-s@640/@960/切块 | **COCO-s@640：9.24–9.35 FPS（3 视频）、处理 251/270、掉 19（6.7/6.7/7.8%，合计≈7.0%）、validation 全 true / passed**；nano 8.72–9.50 FPS、处理248/270、掉22。@960：5.31–5.82 FPS、处理49/53 of 90、掉41.1–45.6%。tiled full+2×2：2.66–2.78 FPS、处理25/26 of 90、掉71.1–72.2% | `streaming_coco_s_shadow_r723.md`、`…r724.md/json`、`streaming_coco_s960_shadow_r725.md`、`streaming_tiled2x2_shadow_r728.md` | **@640 = 流式操作最佳/替换候选（影子）**；@960/切块只作异步/低采样；sensor 融合不可用、slow 为模拟、不测精度 | **≥1FPS benchmark PASS；非端到端验收、未改默认** |

> 小口径注：round731 简报把 COCO-s@640 掉帧写成 “~5.6–6.7%”，那是沿用 nano 的区间；按 `streaming_coco_s_shadow_r724.json` 逐视频为 6.7%/6.7%/7.8%，合计 19/270≈7.0%。以 JSON 为准。

---

## 2. 关键负结果（为什么还不能说“换架构就行”）

1. **正常图语义 FP 不是换独立模型/改 prompt 能单独解决的。** A4 同 B1f prompt 的独立模型在用户确认正常的 30 图里仍有 **22/30 帧出候选（28 槽，reagent 22/ppe 4/spill 2）**；4 图 clean v2 也仅从 4/4→2/4，按预注册 `stop_no_expansion` 停止，不扩正例。guard 置信门回放后候选帧仍 **22→22**、rule 槽仅 16→15（只 1 个 low-conf 升级），说明剩下的多是**高置信语义 FP**。
2. **`confirmed=0` 是设计不变式，不是“无误报”。** A4/union/guard 全部 20/20 帧 confirmed0、无禁止 decision、输入不变；候选只路由到 `human_review` / `rule_reentry_required` / `blocked`，永不直接 confirmed。`rule_reentry_required` 不等于风险成立。
3. **A2 facts-only 没有真实 finding 改变；A1-D OCR 没有新原料。** A2 2/2 出 facts 但 `changed=False`、`evaluator=None`，rule evaluator 只是 41 条合成测试的 shadow 原型；A1-D 44 crop 仅 1 个可读且是 VLM 原已判可读的对象，0 新事实，43/44 无字 → 都不足以宣称召回/FPR 收益。
4. **零样本/更大模型并不更好。** YOLO-World v2 从小→大：容器 post-hoc 最好 26.56%→29.46%→35.27%（仍 <60%）；COCO proxy 恰好相反：s 48.13% > m 40.66% > l 36.93%；chemeq25 域内独立 test mAP50 0.9859，但真实 EHS 容器 R2.49%、与 lab 联合保守也仅 6.64%（预注册 Go 线 R≥15% 未过），热源 0/10。**是真实域差距，不是类别映射或阈值能救。**
5. **热源全路线 ≤2/10。** 高置信 YW l 1/10、lab/chemeq 0/10；切块最好 2/10（YW l 2×2；3×3 更差 0/10+1FP，lab/chemeq 2×2 0/10）。低阈值 0.05 能 TP5/10 R50%，但零热源 FP4 图 5 框；0.10 TP3/10 FP1；VLM 复核 11 候选 true0/false6/unclear5，auto-true0，人审路由 4/10、零热源 FP0。**只能人审分诊，不能自动确认；低阈值是用误报换召回。**
6. **准确度↑伴随严重延迟/掉帧。** 检测 only：COCO-s@640 78.9ms/12.68 FPS、@960 191.5ms/5.22 FPS、V2 6-teacher 902.8ms/1.11 FPS（ThreadPool 0.868 FPS，并行更慢）、多尺度约 1.8 FPS、切块 full+2×2 约 354ms 检测/全链 2.66–2.78 FPS 掉 71–72%、full+3×3 约 650ms 检测。全链只有 @640 同时保住 9.24–9.35 FPS 与 ~7% 掉帧。
7. **蒸馏学生被拒绝。** V2 伪框训练 COCO-s：conf0.25 P29.9/R89.7/F1.448/零GT3图；最佳阈值 0.6 F1.698 < 基线 F1.711（P100/R55.2/零GT0）；混淆/FP 代价高，小样本伪标签无收益。
8. **没有对象级 GT，validity 不能宣称 ≥80%。** AI 语义预审 24 框：true12/false2/unclear10 → 仅清晰子集 14 框 valid85.7%，**全体 24 框 valid50%、unclear41.7%**；上采样重审 merged true13/false3/unclear8 → 清晰16框81.25%、**全体54.17%**。**人工 bbox 终局（8 图，`bbox_reply_audit_r741.md` 审计 PASS）：26 提案框 → accepted 23 / rejected 3 / unclear 0 / missing 1（#41）；precision 23/26=88.46%、recall 23/24=95.83%（#19 经 17:22 确认=2 号）；仍非全量对象 validity 验收**。此前首轮 4 图 12 框 9真/1拒/2不确定（清晰10框90%、全12框75%）已被终局取代（superseded，勿再引用）；且 bbox 又推动容器计数修订（GT241→240）。

---

## 3. 能说 / 不能说（答辩口径）

### 能说（有证据支撑，注意限定词）
- **容器 proposal 方向有真实、可复现的进展（post-hoc 非盲 dev、旧 GT241）**：lab_items R4.98% → COCO-s@640 48.13%（P97.48、零GT0）→ @960 56.02% → V2 框池 62.66% → full+2×2 66.8% → full+3×3 76.76%。其中 V2 框池、full+2×2、full+3×3 在旧 GT 下满足容器 Go 三个数值子项（R≥60%、4–10 桶≥50%、零GT≤1），**仅子项、post-hoc、待新 GT 复核**。
- **流式快路有操作证据**：真实项目视频 3 段×90 帧全链影子，COCO-s@640 **9.24–9.35 FPS、251/270 处理、掉帧约7%、validation/passed**；相比现 nano（R35.68%）可作流式容器代理的替换/并行候选（仍应影子验证，不直接改默认）。
- **A4 独立视觉有“分歧信号”价值但非准确率**：dev8 正例来源命中 3/4（GLM 1/4），同时正常 4/4 仍出候选；normal30 22/30 候选帧、28 槽；clean v2 4/4→2/4 后按预注册停止。能证明的是“独立 provider 有真实分歧、可作第二意见信号”，不能证明更准。
- **护栏原型的边界行为已验证**：guard 置信门把低置信候选升人审、对 unable 上报弃权；union 能把第二模型独有候选送人审（8 帧：13 候选=11H/2R，confirmed0）；20/20 帧 confirmed0、输入未被修改、原 human/blocked 零降级；244 新对抗测试 +27 gateway=271 通过，4 类边界 bug 有回归。
- **A2 / A1-D 证明了链路和 fail-closed 边界**：A2 2/2 facts、1,596 tokens；A1-D 1/44 可读、0 新事实、OCR 空不推导“标签缺失”；默认 off、未接主线。
- **chemeq25 的域内能力是真实的**：25 类独立 test mAP@50 0.9859（P.949/R.963，mAP50-95 .686）；但真实 EHS 迁移 R2.49%，说明瓶颈是域/目标尺寸/密集遮挡，不是类别映射。
- **热源只能人审分诊**：低阈值/切块/ VLM 复核都 <5/10，auto-true0；唯一亮点是 VLM 复核能把全部零热源 FP（5框）清掉、人审路由召回4/10（零热源FP0），可作 shadow 人审队列，不能自动确认。

### 不能说（明确禁区）
- **不能说任何架构“已达 Go / 通过验收 / 可替换默认 / 可上线”**：整体 **NO-GO**；A3 45 图是单标、非盲 dev、场景计数粗评（TP=min(pred,gt)）、37 图容器且 7 行≈、无 bbox IoU/mAP；A4/A2/A1-D 均非盲小 pilot。
- **不能用 A4/A2/A1-D 宣称准确率、FPR 降低、召回提升或端到端漏报 <10%**：它们只出候选/事实，A2 `changed=False`、A1-D 0 新事实；clean v2“4/4→2/4”不是 FPR 改善（021/042 是 unable 弃权，不是核清；006/016 仍候选）。
- **不能说 `confirmed=0` = 没有误报**：它是 gateway 不变式（设计上永不直接确认）。
- **不能说 guard 置信门治好了正常 FP / A4 更准**：normal30 回放候选帧 22→22，仅 1 个低置信升级，高置信语义 FP 照旧；A4 vs GLM 不能比“谁更准”。
- **不能说零样本 YW / chemeq25 / 热源低阈值或切块路线可用**：预注册/全部 NO-GO；低阈值是误报换召回，VLM auto-true0。
- **不能说 V2 框池 / 切块 / 多尺度可作流式默认**：V2 检测 only 1.11 FPS（并行 0.868）；@960 掉 41–46%；切块 2.66–2.78 FPS 掉 71–72%；多尺度 4–10 桶 33.9%<50 且约 1.8 FPS 检测。
- **不能说对象框 validity≥80%**：全量对象 validity 未人审完；AI 预审全体 24 框仅 50%（重审 54.17%），仅清晰子集 81–86%；8 图人工 bbox 终局 precision 88.46%/recall 95.83% 只覆盖 8 图，不能外推为全量 validity≥80%，第二批尚未发。
- **不能引用 blind_v2 作为盲测结果**：未运行，只有内部非金标快照（`is_gold=false`、源授权 pending、human 覆盖 43/147）；blind_v1 冻结 FAIL（漏报42.11%）不可重跑/调参。
- **不能把旧 GT241 数字当新 GT240 结论**：reconciled 发布前所有容器数字只标“旧口径”。

---

## 4. 推荐可落地的下一步（按优先级）

1. **流式走“快路 + 异步高精度”双层**：保持 **COCO-s@640 快路**（影子 9.24–9.35 FPS/掉≈7%）；把 **V2 框池 / full+2×2 / full+3×3 / 多尺度**只放进异步或低采样高精度复检（对快路候选做二次确认），不占实时帧预算。默认切换前需多段视频、全量 tests、回滚演练与审核；`benchmark_passed` 不等于流式验收。
2. **热源：停 prompt-only / 零样本 / 降阈值 / 切块 / VLM auto-true**。先补人工**热源/active heat 对象框**（建议 ≥30 正例图、≥30–45 框起步），再做真实 EHS 热源域微调或专项检测器；热源不解决，容器子项再好整体 Go 也不成立。
3. **尽快形成人工对象级 bbox GT**：8 图已确认/审计（26 提案框 accepted23/rejected3/missing1；precision 88.46%、recall 95.83%）；下一批小表待发。人工框是算真 mAP、validity、以及对象级错误分析的唯一前提；AI 预审仅作预筛，不能替代人审。
4. **A4 / clean v2 暂停扩样，先澄清风险语义与政策边界**：为什么用户确认正常图仍出 reagent/ppe 高置信候选；若继续，只把独立 provider 作 gated 第二意见/分歧→人审，guard/abstention 作 shadow 人审队列（不上默认）。A2 / A1-D 保持原型默认 off，除非拿到高倍 zoom 标签 crop 或可信 facts→规则重算并有预注册评测。
5. **用 `a3_reconciled_eval_r741` 重算全部 A3 容器指标（GT240）**，替换本表旧数并复核容器子项是否仍满足（V2/full+2×2/full+3×3 可能变动）；新数出来前对用户/答辩只报“旧 GT241 口径、待替换”。
6. **盲测与授权**：先解 blind_v2 的授权/双标/仲裁/QC（0097 已按 no-label partial 落盘；快照 r3/v2.2 仍 `is_gold=false`、源授权 pending、147 行内部快照）；未冻结前不跑、不称验收；blind_v1 不重跑、不调参。

---

## 5. 口径 / 证据边界速查

- **A3 容器**：45 图人工标注中 37 图为容器数值（GT=旧241；7 行≈近似标 approx_user_wechat；#17/#23/#26/#33/#34/#35/#39）。热源 43 图 GT=10（8 正例图、35 零热源图）。计数口径：逐图 TP=min(pred,gt)、FP=max(pred-gt,0)、FN=max(gt-pred,0)，再 micro 求和；不是 bbox mAP、不验定位。
- **新 GT240**：用户语音（17:20 前后）最终澄清 #14=3、#19=1、#28=2、#42=4、#18=2、#41=4（漏1计入）、#45=5、#34=3；`a3_labeling_filled.csv` 当前数值行和=240。`a3_reconciled_eval_r741` 尚未落盘，**待发布后以它为准**。
- **A4/A2/A1-D**：非盲 dev / shadow；A4 来源正例标签待用户确认，不是金标；prompt 为 B1f（2329字）或 clean v2（3312字）；单次 temp0，无重复/置信区间；A4 normal30 只有正常图、无正例，不能估召回/漏报。
- **流式 benchmark**：3 段项目真实短视频各 90 帧；真实 Ultralytics + ByteTrack + rules；sensor provider 未注入（sensor fusion unavailable）、slow VLM/OCR/chemical 为模拟 sleep；不测检测精度；事件数不等于检测准确率。
- **均未改默认/权重/配置/主线**；A4 union/gateway、guard 置信门、A2 evaluator、A1-D 均默认 off 或 shadow；未 git commit/push；未碰 blind_v1/v2；blind_v2 仅内部非金标快照。
- **产品/答辩对外一句话**：*“容器候选在真实 EHS 开发集上已从 5% 提到 60–77%（旧 GT、post-hoc、场景计数），流式快路 COCO-s@640 有 ~9.3 FPS / ~7% 掉帧的真实视频影子证据；但热源仍 ≤2/10、对象级 GT/validity 未完成、端到端风险漏报未达标，整体仍是 NO-GO。”*

---

## 6. 主要证据索引

| 主题 | 文件（`reports/fusion/`） |
|---|---|
| 阶段总览 | `round731_status_brief.md`、`acceptance_gap_register.md` |
| A4 独立视觉 | `a4_independent_vision_dev_probe.md`、`a4_normal30_independent_probe.md`、`prompt_clean_v2_normal_fp_pilot.md` |
| 网关 / 护栏 | `a4_union_adversarial_review.md`、`a4_second_opinion_gateway_replay.md`、`guard_abstention_confidence_replay.md`、`a4_normal30_gate_replay.md` |
| A2 / A1-D | `a2_active_evidence_dev_pilot.md`、`a2_rule_evaluator_prototype.md`、`a1_d_real_ocr_crop_probe.md`、`a1_d_crop_ocr_reentry_prototype.md` |
| 开放词表 / chemeq25 | `a3_openvocab_world_probe.md`、`a3_openvocab_world_large_probe.md`、`a3_openvocab_heat_prompts_probe.md`、`a3_chemeq25_full43_probe.md` |
| 容器 proposal / 切块 / 多尺度 / V2 | `a3_coco_s_imgsz_probe.md`、`a3_coco_large_proxy_probe.md`、`a3_coco_s_tiled_probe.md`、`a3_coco_s_multiscale_union_probe.md`、`a3_lightweight_ensemble_probe.md`、`a3_bbox_proposals_v2.md`、`a3_v2_ensemble_fps_benchmark.md`、`a3_v2_parallel_fps_benchmark.md` |
| 蒸馏 / 热源 | `container_distill_pilot.md`、`container_distill_conf_sweep.md`、`a3_openvocab_heat_lowconf_sweep.md`、`a3_yw_l_heat_tiled_probe.md`、`a3_heat_tiled_existing_models_probe.md`、`heat_lowconf_vlm_verifier_pilot.md` |
| 流式全链 | `streaming_coco_s_shadow_r723.md`、`streaming_coco_s_shadow_r724.md/json`、`streaming_coco_s960_shadow_r725.md`、`streaming_tiled2x2_shadow_r728.md` |
| 标注/GT 与审计 | `a3_labeling_filled.csv`、`a3_bbox_human_confirmations.json`、`a3_bbox_user_replies.md`、`bbox_reply_audit_r741.md`、`a3_full45_ci_addendum.md`、`a3_full45_error_analysis.md` |
| 待更新（新 GT240） | `a3_reconciled_eval_r741.json/.md`（task-66；截至写入时未落盘） |
