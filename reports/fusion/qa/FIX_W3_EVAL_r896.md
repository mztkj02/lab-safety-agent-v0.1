# FIX_W3_EVAL_r896 — 修 W3-EV-01..10（10 个 P1）

- 修复人：`audit-w3-eval`（子 agent）
- 时间：2026-12-22 00:10 +08:00（Asia/Shanghai）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；Python：`.venv\Scripts\python.exe`
- 范围：`src/calibration.py`、`src/toolkit.py`、`src/abstention_confidence_gate.py`、`src/external_agreement.py`、`src/evaluate.py` + 新增 `tests/test_fix_w3_eval_r896.py`。
- 纪律：未改 app/ui/其他 src；未 commit；未重启；未联网调模型；未打印 .env/key；未删数据。临时只读材料在 `D:\XHHinfo\tmp`。
- 结论：**W3-EV-01..10 全部修复**；新测试 **16 passed**，相关测试 **473 passed**（2 个既有 DeprecationWarning，非本次变更）。
- 原始回归输出：`reports/fusion/qa/fix_w3_eval_r896_pytest.txt`（473 passed in 14.24s）。

## 一、先红后绿

1. 先写 `tests/test_fix_w3_eval_r896.py`（对应 01..10 的复现断言），在**未改源码前**跑：
   - `15 failed, 1 warning in 0.72s`（原始输出暂存 `D:\XHHinfo\tmp\fix_w3_eval_red.txt`）。
   - 其中 09 的参数化 3 例、09b run_mode、08b render_report 等均各自失败；说明不是“用测试自证新实现”。
2. 修完源码后再跑同一文件：`16 passed, 2 warnings in 0.44s`（追加 1 条 08c 覆盖新增的 paired Δκ CI helper）。
3. 相关文件回归：`473 passed, 2 warnings in 14.24s`，命令与输出见本节开头文件。
4. 额外只读真实目录 smoke：`state` 见 §四；未修改这些报告。

## 二、逐项修复

| ID | 修了什么 | 新测试 |
|---|---|---|
| W3-EV-01 | `calibration._load_run` 改用 `evaluate._iter_report_data`：递归读 `reports/sessions/<id>/`；sample_id 以报告内字段为准，坏 JSON / 重复归一 ID 显式失败（不再 `except: continue`）。 | `test_w3_ev_01_load_run_reads_nested_report_dirs` |
| W3-EV-02 | `evaluate_calibration` 以 `labels` 为权威总体 join reports；缺报告、失败报告、labels 外报告分别计数并输出 ID；`_per_type_correct` 不再给无标签/abstain 报告赋 truth；`compare_runs` 增加 `label_samples` / `missing_in_a` / `missing_in_b` / `excluded_unlabeled_reports` 诊断。 | `test_w3_ev_02_calibration_uses_label_population_and_reports_exclusions` |
| W3-EV-03 | `_sample_confidence` 遇到非空 `analysis_errors` 返回 `None`；`evaluate_calibration` 剔除并计入 `failed_samples` / `failed_sample_ids`，不再把失败/空报告当 100% 置信打出 ECE=0/Brier=0。 | `test_w3_ev_03_failed_report_is_not_confidence_one_and_is_excluded` |
| W3-EV-04 | `toolkit._detect_objects` 读取 `detector.error`：空检测且 error 非空时返回 `ok=False`、`summary='实验室 YOLO 执行失败'` 并带 error/weights 原始信息；真正空检测才说“未发现”。 | `test_w3_ev_04_toolkit_yolo_failure_is_not_ok_zero_detections` |
| W3-EV-05 | 置信门新增 `decision=no_candidate 且 candidates 非空` 分支：全部候选按 gateway mismatch 进入 fail-closed（非 human 的候选强制 human），并补齐 guard 提到但 gateway 漏掉的候选；不再落入 Gate 2 clean。 | `test_w3_ev_05_gateway_no_candidate_with_candidates_must_not_return_clean` |
| W3-EV-06 | 候选帧最终判决并入 `guard_nh` 与 `active_viol`：任一人审标志 → `frame_decision=F_HUMAN`、`human_review_required=True`（保留 guard_violations/guard_needs_human_review reasons）。 | `test_w3_ev_06_guard_needs_human_is_not_ignored_on_reentry_candidate`、`test_w3_ev_06b_guard_violations_is_not_ignored_on_reentry_candidate` |
| W3-EV-07 | `gw candidates` 的 risk_type 集合与 `guard.risk_candidates` 全等校验：多出/缺少/改名候选统一进入 fail-closed；非 human 的 gateway 候选带 `REASON_GATEWAY_MISMATCH`，漏掉的 guard 候选由 `_guard_conservative_specs` 补成 human（保留已有 a4/low-confidence 理由）。 | `test_w3_ev_07_gateway_candidate_must_match_guard_risk_candidates` |
| W3-EV-08 | 新增 `paired_kappa_delta_ci`（同一批图、两条件共用重采样，返回 Δκ 的 95% CI）和 `build_interpretation`：只有配对差 CI 下限 >0 才说“更趋一致”，CI 跨 0/不可用明确“不足以判断”；`main` 写入 `comparison.delta_kappa_ci`；`render_report` 不再把两个边际 CI 重叠说成“噪声内”。 | `test_w3_ev_08_external_interpretation_needs_delta_ci_not_point_delta`、`test_w3_ev_08b_external_report_does_not_equate_ci_overlap_with_noise`、`test_w3_ev_08c_paired_delta_kappa_ci_is_paired_and_deterministic` |
| W3-EV-09 | `run_mode` 校验模型 `risk_type` 必须属于 `RISK_TYPES`，否则记 `errors[id]='invalid risk_type: ...'` 且不写入 preds；`fleiss_kappa` 删除 `or True` 空过滤，要求所有行票数一致且标签在 categories 中，否则 `ValueError`（bootstrap 复用同一校验）。 | `test_w3_ev_09_fleiss_kappa_rejects_ragged_or_unknown_ratings`（3 参数化例）、`test_w3_ev_09b_run_mode_does_not_store_invalid_risk_type` |
| W3-EV-10 | `evaluate.load_predictions` 先处理 `status=rejected`：驳回条目（含拼错 risk_type）只进 `rejected`；`_prediction_sets` 不再把 rejected 并入 invalid/FP；`rejected_findings` 现在也计入被驳回的错拼条目。 | `test_w3_ev_10_rejected_non_whitelist_is_not_invalid_or_false_positive` |

### 关键语义说明（避免误读）

- **W3-EV-01 / 26**：`_load_run` 现在和 `evaluate.load_predictions` 一样以报告内 `sample_id` 为准，并递归。真实 `reports/sessions` 中存在两个 session 归一后同为 `acetone potassium permanganate spill` 的报告；新行为是显式 `ValueError`（evaluate 原本也如此），不再静默后写覆盖。
- **W3-EV-02**：`sample_count` 现在是“有报告且非失败、参与校准的 labels 样本数”；`label_samples = sample_count + missing_samples + failed_samples`（不含单独计数的 `abstain_label_samples`），另外 `ignored_report_samples` 是 reports 多出来的部分。旧调用方若只读 `sample_count` 会发现它更小——这是把过去静默丢掉的部分显式化，不是新样本丢失。
- **W3-EV-03**：`analysis_errors` 非空 → `_sample_confidence=None`，校准剔除并单列。`findings=[]` 且无 `analysis_errors` 的干净报告仍按既有契约返回 1.0（这是“空分析”与“干净结论”的区别，未改旧契约；如果后续要改需另立口径）。
- **W3-EV-05/06/07**：现在“候选集合不一致”在正常候选路径也会触发；被 mismatch 强制改成 human 的候选带 `REASON_GATEWAY_MISMATCH`，且可能新增门自己补的 guard-only 候选（数量会比旧版多），但不会产生 confirmed / 不会把 human/blocked 降级。
- **W3-EV-08**：外部一致性主解读现在依赖配对差 CI；旧报告（无 `comparison` 字段）重新渲染时会显示“未提供可用的配对差”，不会再用旧点差宣称“确实编码”。需要重跑 `external_agreement.py` 才得到新 `comparison` 数值；本轮按要求未联网调用模型、未重跑实验。
- **W3-EV-10**：rejected 不再是 invalid，也不再是正常样本 FP；这是按旧审计“人工驳回不是系统结论”的口径，不改 confirmed/uncertain 的 invalid 规则（旧测试 `test_unknown_types_go_to_invalid_bucket_not_new_classes` 保持通过）。

## 三、附带修复的 P2（与 P1 同路径，不额外扩大范围）

- **W3-EV-24**（calibration 把 abstain 标签当风险正例）：`evaluate_calibration` 以 `evaluate.ABSTAIN` 排除并输出 `abstain_label_samples` / `abstain_label_ids`；`_per_type_correct` 与 `compare_runs` 也跳过 abstain。这样 calibration 与 evaluate 的样本口径一致。
- **W3-EV-26**（_load_run 静默吞坏 JSON / 重名覆盖）：改用 `_iter_report_data` 后坏 JSON 和归一后重复 ID 都 fail loud。
- 其余 P2（W3-EV-11..23、25、27、28 等）**未动**；其中 08/09/27 涉及的 external_agreement 只修了与 08/09 相关的部分，CLI `--models ""`、`--limit -1` 校验未做。

## 四、只读 smoke 与结果

- 真实目录（只读）：

  - `reports/iter_v13_1218`：递归 43 个报告，`sample_count=43, label_samples=43, missing=0, failed=0, ignored=0, ece=0.4002, brier=0.3462`。
  - `reports/final_risk_eval`：`label_samples=43, sample_count=42, missing=0, failed=1, ignored=0, ece=0.3952, brier=0.4227`（旧版会读 0 份/NaN，或把失败当满分）。
  - `reports/sessions`：因 session 重复 sample_id 现在显式 `ValueError`（不静默覆盖；与 evaluate 一致）。
  - `compare_runs(iter_v13_1218, final_risk_eval, web_labels_test.csv)`：`n=43, label_samples=43, missing_in_a=0, missing_in_b=0, excluded_unlabeled_reports=0`。
- 相关回归 `473 passed, 2 warnings in 14.24s`（命令：`python -m pytest` 选中所有含 `evaluate/calibration/external_agreement/toolkit` 引用的测试文件 + 新测试）。
- 全量 `pytest tests -q` 额外跑了一次（结果仅作参考；并行其他 agent 在改）：`3690 passed, 2 skipped, 2 xfailed, 7 failed in 156.23s`。7 个红均为本范围外：6 个 `test_fix_w3_lab_r896.py`（W3-LAB-06/08/09，属 lab agent 的仍在改清单）+ 1 个 `test_video_analyzer_r876.py::test_cli_mock_end_to_end`（子进程 stdout 捕获为 None / GBK reader thread，属既有无关 flake）。本范围相关 473 全绿。
- 未跑任何真实外部一致性模型调用；`paired_kappa_delta_ci` 用合成数据验证确定性/完整性（`test_w3_ev_08c...`）。

## 五、修改文件 / 测试文件

- `src/calibration.py`：`_load_run` (≈210)、`_sample_confidence` (≈218)、`evaluate_calibration` (≈248)、`_per_type_correct` (≈307)、`compare_runs` (≈322) 及 diagnostics。
- `src/toolkit.py`：`_detect_objects` 的 detector error 判定（≈335-350）。
- `src/abstention_confidence_gate.py`：候选匹配/补候选/fail-closed 分支（≈462-555）。
- `src/external_agreement.py`：`run_mode` label 校验 (≈149)、`fleiss_kappa` 行校验 (≈172)、`paired_kappa_delta_ci` (≈296)、`build_interpretation` (≈335)、main comparison/payload、render CI 文案。
- `src/evaluate.py`：`load_predictions` rejected 优先 (≈134)、`_prediction_sets` invalid 口径 (≈189)。
- 新增 `tests/test_fix_w3_eval_r896.py`（16 tests）。

## 六、残余 / 风险

1. 原始 18 项 P2 中仅顺带修了 W3-EV-24/26，其余 16 项未处理（见报告 `code_audit_r896_w3_eval.md`）；本轮严格按 lead 指定的 10 个 P1 修，不把它们误标为“全清”。
2. `paired_kappa_delta_ci` 会增加 external_agreement 的运行时间（每条件一次已有 marginal bootstrap + 新增一次配对 bootstrap；n=324 时量级为数千次纯 Python κ 计算），本轮未做性能基准。
3. 旧的 `external_*.json` 报告没有 `comparison` 字段；重新渲染会保守显示“未提供配对差”，不会自动回填旧结论。
4. 如果 `reports/sessions` 的重复 sample_id 是预期多 session 记录，调用 calibration 前需要选择一份或让 API 支持 session key；当前 fail loud 只是消除旧版“后写覆盖”的静默数据错。
