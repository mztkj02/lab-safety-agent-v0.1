# 实验室风险识别系统 · 阶段现状与验收差距简报（2026-12-19 round731）

## 0. 结论（先看）
- **整体仍 NO-GO**：尚未达到“干净独立 test 的 YOLO mAP@50/准确率≥90% + 端到端风险条件漏报率<10%”；已有真实EHS人工标注仍只是**非盲dev、场景计数粗评、单标/含≈近似**，不能当mAP/验收。
- **可回滚/可复现**：最新HEAD `e0f8757`；干净worktree全量 **1917 passed / 3 skipped / 2 xfailed, exit0**（54.2s）；主树full曾1918 passed/2 skipped/2 xfailed；新增模块默认off/未接主pipeline；不碰blind_v1；blind_v2只是一版内部非金标快照。
- **最大进展（post-hoc dev）**：容器proposal从lab_items **R4.98%** → COCO-s@640 **48.13%** → COCO-s@960 **56.02%** → 全图+2×2切块 **66.8%（P83.42%，零GT0）** → 全图+3×3切块 **76.76%（P81.86%，零GT1框）**；但准确度↑伴随FPS/掉帧代价；流式操作最佳是COCO-s@640（3真实视频~9.3FPS，drop~6%，validation/passed）。
- **最大短板**：热源（lab/COCO/零样本大模型均0–1/10；低阈值YW l 0.05 TP5/10但零热源FP4/35；VLM复核后交人审4/10、auto-true0）；对象框validity未人审（AI预审：清晰14框valid85.7%，全体24框仅50%，unclear41.7%）；端到端风险漏报未达/未测；A4独立视觉normal30 22/30帧仍出候选（28槽）不能当FPR；blind_v2非金标。

## 1. A3 人工标注（45/45；非盲dev场景计数粗评；含7行≈近似）
- 标注：45/45行；容器数值37行（GT=241，≈GT137行占56.8%）；热源数值43行（GT=10）；#04/#15等仍空/unknown；非双标、非盲测、非验收。
- 容器（TP=min(pred,gt)，非bbox IoU）：
  | 方法 | TP/FP/FN | P | R | F1 | 备注 |
  |---|---|---:|---:|---:|---|
  | lab_items_yolo | 12/2/229 | 85.7% | **4.98%** | .094 | 旧基线 |
  | COCO proxy nano | 86/1/155 | 98.85% | 35.68% | .524 | 无bbox保存 |
  | **COCO-s@640** | 116/3/125 | **97.48%** | **48.13%** | .644 | 单模型，流式候选 |
  | **V2框池** COCO n/s/m/l + YW l/m（无lab） | 151/19/90 | 88.82% | 62.66% | .735 | NMS0.5；零GT0 |
  | **COCO-s 全图+2×2切块** | 161/32/80 | 83.42% | **66.8%** | .742 | 零GT0；buckets57.7/50/74.2，容器Go三子项满足（post-hoc） |
  | **COCO-s 全图+3×3切块** | 185/41/56 | 81.86% | **76.76%** | .792 | 零GT1；buckets57.7/50/89.3 |
  | COCO-s@960（单） | 135/4/106 | 97.12% | 56.02% | .711 | 桶42.3/28.6/67.9 |
- 热源：lab_items 0/10、COCO proxy未计热源、chemeq25 0/10、YW l高conf 1/10；YW l热源prompt低阈值0.05→TP5/10 R50但零热源FP4/35；0.10→TP3/10、零热源FP1/35；VLM裁切复核：11候选 true0/false6/unclear5→交人审4/10、auto-true0、零热源FP0；#08 active heat漏,#43 unclear。
- 错误分析：lab_items仅5/26正例图命中；#35(≈55)+#23(≈37)两图占38%GT；类别映射不是根因→真实EHS域少框/密集小目标/热源定义；下一步对象级bbox+域微调/热源专项，停止降阈值/纯计数。

## 2. 准确度-延迟取舍（真实视频全链影子benchmark；sensor fusion unavailable、slow模拟、不测精度）
| 方案 | A3容器R（post-hoc dev） | 全链FPS | 掉帧 | 定位 |
|---|---:|---:|---:|---|
| COCO-s@640 | 48.13% | **9.24–9.35（3视频）** | ~5.6–6.7% | **流式操作最佳/替换候选** |
| COCO-s@960 | 56.02% | 5.31–5.82（2视频） | 41.1–45.6% | 低采样率折中 |
| COCO-s 全图+2×2切块 | 66.8% | 2.66–2.78（2视频） | 71.1–72.2% | 离线/异步高精度/慢路径候选 |
| V2多模型框池 | 62.66% | 检测only 1.11；全链未测 | — | 仅离线/异步proposal |
- 容器Go子项（R≥60、4–10桶≥50、零GT≤1）在V2池、切块full+2×2、full+3×3下post-hoc满足；**但validity≥80%未人审、heat<5/10、不是独立test**→整体Go不成立。
- 高精度方案掉帧严重（@960 41–46%；切块71–72%）；trace/benchmark_passed不设drop门槛，不能把passed当“流式可用”充分证据；默认需继续COCO-s@640或异步架构（未改默认）。

## 3. 其他真实试验/护栏（均非验收/默认未接）
- A4独立视觉normal30：30/30执行、28 parse、2 HTTP400失败→abstain；**22/30正常帧出候选（28槽 reagent22/ppe4/spill2）**，gateway rule16/human12、confirmed0；tokens122,432；→B1f提示正常FP严重。clean v2 FP-only 4/4→2/4后按预注册停止，不扩正例。
- 网关修复4 bug+244对抗测试全过；guard置信门/abstention回放：clean v2候选槽4R/0H→1R/3H；021/042→no_candidate_with_abstention；A4 IND 7R/6H→3R/10H；GLM不变+ehs044 guard flagged；confirmed0不变式20/20；仅shadow。
- A2 rules evaluator 41 tests（+active_evidence17=58）严格shadow；A3微信标注录入CLI 48 tests。
- 蒸馏负结果：V2伪框→COCO-s单类学生（26train/11heldout，21epoch早停333.7s）：conf0.25 P29.9/R89.7/F1.448/零GT3/3；最佳阈值0.6 P77.1/R63.8/F1.698/零GT1/3 < 基线COCO-s P100/R55.2/F1.711/零GT0；学生拒绝。
- 开放词表：YW s/m/l prompt敏感性；generic bottle比narrow prompt强；但单模型/联合/热源专项均未达Go；未继续刷dev。
- blind_v2：硬25 25/25+no-label 22/22状态；去重人工覆盖43/147；**内部非金标快照** `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override/`（147行；is_gold=false、blind_metric_eligible=false、source授权147 pending；0097冲突conflict_pending；104 provisional-only；7 detail missing）；严格协议gold frozen0行合格；**未运行blind_v2**。
- AI框语义预审（24框抽检，非人审）：true12/false2/unclear10；清晰14框valid85.7%，全体24框valid50%，unclear41.7%；**不能宣称validity≥80%**；需用户人工bbox确认。

## 4. 当前阻塞/需要用户
1. **V2 bbox小表4图（#14/#19/#28/#42 绿框编号）确认**：哪些编号是容器/不是或重复/漏几个（微信回即可）→ 才能形成第一份人工对象框，用于真mAP评估/训练。**已发V2表**，至今未收到回复。
2. **0097一句确认**：hard25=no vs no-label=partial；当前`conflict_pending`排除；回“按hard25 no”或“按no-label partial”。
3. 5条no-label yes/partial缺human risk_type/evidence（bv2_0088/0033/0012/0030/0144）与hard25 partial 0019/0041缺type；补齐才可谈严格正例冻结。
4. 热源/对象级新标注（≥30正例图/≥30–45热源框起步）或授权更多数据采集；源授权仍pending。
5. blind_v2 source授权/双标/仲裁/独立holdout；开盲测前不能以当前快照当金标。

## 5. 下一步（按优先级）
1. 拿到V2 bbox确认→人工对象GT（先4图，再逐批扩大）；未确认前不训练/不宣称mAP。
2. 若要在流式改善：保持COCO-s@640快路，tiled/ensemble只进**异步/低采样/慢路径**；另测多段视频+全量tests后才谈默认切换与回滚方案。
3. 热源专项人工标注+微调（当前零样本/复核都<Go）；不要继续prompt-only或dev阈值刷分。
4. 独立holdout/盲测前：授权/双标/仲裁/QC；blind_v1绝不重跑/不读。
5. GPT详细演进报告：等GPT恢复/用户启动时使用脱敏时间线素材（task-30）。
