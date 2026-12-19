# 进度记分卡 r774（2026-12-20 09:00 +08:00）

- **整体 NO-GO**；独立test mAP≥90/漏报<10仍无证据；六步粗评约 **62%**，硬验收约 **20–25%**。
- 用户决定：r761五项、r764 A1–A10、r766 Batch B/H1H2、r767热源均已落地；active沿用旧值未再确认；H1类型Lead推断试剂管理。

## 已落地
- A3容器GT **228**；对象GT v5 **70全确认**（原53+用户确认AI框17；未复核AI0；否决15）；热源GT v2 **9**（T9+T10合并；#43 2；active旧值继承）。
- blind_v2 gold r766 **147/147 gold_label**（human45+共识102）；yes24/partial23/no100；internal_eval_eligible；is_gold=false/public=false/source auth pending。
- GT228场景：核心最优 tiled full+3x3 187/39/41 P.8274 R.8202 F1.8238；V2 157/13/71 P.9235 R.6886；fused extra 192/29/36 F1.8552；无独立test。
- 容器pilot v6（全70框）mAP50 .306/map50-95 .1863/P.077/R.5772；不采用（非独立非验收）。
- **数据扩展总账r771**：605开放许可未用候选；筛 **592/605**；阳性 **73** → **gold 68（in-scope 47：yes19/partial25/no3；out-of-scope 21）；人审 5；pending 0**。
  - in-scope gold 47 = batch1 7 + batch2 40；yes类型 PPE15、试剂3、热源1；out-of-scope多为清理队/舞台/历史照/产品静物。
  - batch2第三票：DS2/2、Qwen11/12、**MiniMax M3.1 Flash替GLM-5.4 34/34**（zhipu429，审计记录）；人审5：risk_066、risk_104、commons_095、commons_112、risk_164。
  - 独立test候选种子：**47 in-scope gold +5人审**（非随机、偏PPE/试剂）；holdout未冻结；旧r769/r770保留。
- 全量回归2361 passed/2skip/2xf（无代码改动后仍）；快照SHA均6/6。

## 下一步
1) 用47 in-scope gold+5人审冻结**新来源独立候选池**（不进训练）；还远不够做验收（且非随机）。
2) 补独立对象bbox/热源有效检测器；mAP≥90/漏报<10仍0。
3) 来源授权147 pending；gold非人工双标；A4 FP未解；用户确认active/H1类型。


## r772–r774 增补
- 605/605扩展池首筛完成；阳性74→gold68（in-scope47/out-of-scope21）、人审5、pending1（risk_210）。
- holdout r772（53）审计发现6张dev重叠→移出；**干净holdout r773=47（42 in-scope gold+4人审+1 pending）**；hash/dev id重叠0；非验收就绪。
- **覆盖缺口**：42金标仅PPE17/试剂20/热源3；食品/泄漏阻挡/包装破损/容器胀气=0；7类只覆盖3类→不能整体验收（`holdout_gap_analysis_r773.md`）。
- 下一步：定向补4类缺口+更多热源+真实教学场景；等用户Q1–Q6裁决/active/H1类型确认/来源授权。
