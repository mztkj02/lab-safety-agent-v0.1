# r840 预注册：把冻结的 gated zoom 流水线**原样**应用到 fresh60（无 gold，只报描述统计）

- 日期：2026-12-21 10:20（Asia/Shanghai）
- 动机：r833–r839 的 gated zoom 只在 r785（已参与设计）上验过。要往独立验收走，需要在一个**没参与任何设计**的集合上把同一套冻结流程跑一遍，
  先把「应用记录 + 描述统计 + 待 GT 的预测文件」备好；fresh60 目前**没有 risk gold**，所以本轮**不出任何漏报/召回分数**。
- 输入（只读，不改别人的文件）：
  - 图/清单：`data/real_ehs_fresh_test_r801/manifest.json` 60 张（fresh_001..fresh_060；与 r785 sha 交集 0，许可干净）。
  - 两套 DS 盲评预测（别的流程 r835 产出，`reports/fusion/fresh60_r835/risk_v31_part{1,2,3}.json`、`risk_v32_part{1,2,3}.json`；60/60 完整，模型=DS V4.1 Flash latest，v3.1/v3.2 prompt）。
  - 本轮不改这些预测，也不改 fresh60 的任何文件。
- 冻结流水线（不改任何参数/措辞/阈值）：
  1. union = v3.1∪v3.2 类型并集；status（原 status 回填口径，同 r830）：任一 yes→yes；否则有类型→partial；否则 no。规则先在 r785 的 `v312_union_predictions_r785_statusfilled.csv` 上复算一致才允许用于 fresh60。
  2. `zoom_recheck_r833.py --outdir fresh60_zoom_r840 --manifest data/real_ehs_fresh_test_r801/manifest.json`：3×3 重叠切片（0.4W×0.4H 居中步长）、LANCZOS 最长边 1024、q90；复核 prompt = r833 的 `PROMPT` 逐字；模型 DS V4.1 Flash latest、reasoning_effort=off、temperature=0、max_tokens=700；60 张×9 = 540 次调用，10 workers。
  3. r834 闸门：**union 非空** → `final_types = union_types ∪ zoom_flags`（zoom_flags = any-tile spill_or_obstruction / packaging_damage suspect）；**union 为空** → 不并回，只记 `zoom_review_note` 建议人审。
- 本轮只报（不设「成功」阈值，因为无 gold）：
  - union 预测计数（阳性数、各类型计数、status 分布）与 r835 summary（阳性 29/60，reagent20/packaging5/heat4/spill2）核对；
  - zoom 逐类 flag 数（spill / packaging）、被 gate 并回的样本与新增类型、被 gate 挡下仅 review 的样本；
  - 与 r785 的 flag 率粗略对照（r785 spill flag any-tile 11/71，packaging 1/71 与 1/71–2/71 两跑）；只作描述，不做显著性/不调参；
  - 产出：`fresh60_zoom_r840/predictions_r785style_final_fresh60.csv`（列 sample_id, union_types, zoom_added, predicted_risk_types, auto_decision_allowed, prediction_status, zoom_review_note）待未来 GT 出来后用 `evaluate_holdout_r777.score` 口径打分。
- 铁律：fresh60 仍**不是 GT / 不是验收集**；本轮不得写「独立验证通过 / 达标 / 漏报 x%」等字样。若某 flag 率与 r785 差异大，只记录，下一轮再议。
- 产物：本文件、`fresh60_zoom_r840_score.py`、`fresh60_zoom_r840/`（tiles/results/run_stats/报告）、`fresh60_zoom_r840/report_r840.md`。
