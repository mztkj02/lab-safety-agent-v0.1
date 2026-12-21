# P2_FIX_audit-w3-exp_r896 — W3-EXP-06..12 清零

- 日期：2026-12-22；owner：audit-w3-exp
- 来源：`reports/fusion/qa/P2_TRIAGE_r896.md` → `## audit-w3-exp`（7 条）
- 写范围：`src/experience_eval.py`、`src/experience_dataset.py`、`src/evolution_v2.py`、`src/experiment_fewshot.py` + `tests/test_p2_w3_exp_r896.py`
- W3-EXP-09 未改 `src/evaluate.py`（audit-w3-eval 的文件）；只改 `evolution_v2.py`
- 结论：**7/7 fixed**（先红测试后最小修），另附 1 条同文件额外修复；无 already_fixed（P2 前状态均已核实仍存在）、无 wontfix、无 handoff
- 未 commit，未改其它 owner 文件

## 状态总表

| ID | 级别 | 状态 | 处理 | 改动 |
|---|---|---|---|---|
| W3-EXP-06 | P2 | **fixed** | red→fix | `src/experience_dataset.py` |
| W3-EXP-07 | P2 | **fixed** | red→fix | `src/experience_eval.py` |
| W3-EXP-08 | P2 | **fixed** | red→fix | `src/experience_eval.py` |
| W3-EXP-09 | P2 | **fixed** | red→fix | `src/evolution_v2.py` |
| W3-EXP-10 | P2 | **fixed** | red→fix | `src/experiment_fewshot.py` |
| W3-EXP-11 | P2 | **fixed** | red→fix | `src/experience_eval.py` |
| W3-EXP-12 | P2 | **fixed** | red→fix | `src/experience_dataset.py` |

## 逐条

### W3-EXP-06 — fixed — record_correction 不更新 manifest.json

- **改动文件**：`src/experience_dataset.py`；src/experience_dataset.py:695-777 (_count_jsonl/_write_manifest), 826 (build), 839-884 (record_correction)
- **修法**：把 build() 里的 manifest 组装/写盘抽成共用 _write_manifest(root, experience, dev, test, overlap, counts)（_count_jsonl 仅供 record_correction 数 eval 条数）；build() 继续调它；record_correction() 在写完 experience/prompt/sft/corrections 后补写 eval_test.jsonl 并调 _write_manifest，使 5 个文件的 sha256/bytes/records、built_at、splits、counts、sources 全部刷新。
- **修前证据**：修前 probe（tmp 根）：record_correction 后 manifest 的 experience.json sha256=6d3675ab7f7dd462，实际文件=641a20659a069131；built_at=2026-12-16 02:25:23，experience.meta.built_at=2026-12-21 22:50:29。新测试 test_w3_exp_06_record_correction_refreshes_manifest 修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_06_record_correction_refreshes_manifest`
- **回归**：tests/test_experience_dataset.py::test_manifest_matches_files 通过（实际仓库 manifest 未改，测试只读）；tmp 根 build→record_correction→manifest==files 断言通过。

### W3-EXP-07 — fixed — stratified_limit 不保证数量

- **改动文件**：`src/experience_eval.py`；src/experience_eval.py:76-123
- **修法**：stratified_limit 改为精确配额：k=min(limit,len(records))；k<=类别数 时取最大的 k 个类各 1 条；否则每类先 1 条，剩余按 (类大小/(当前配额+1)) 贪心（最大除数法）分给仍有余量的类；最后 picked[:k]。总数严格 == min(limit,len(records))，limit<类别数时不可能覆盖全部类（文档已写明）。
- **修前证据**：修前 probe：limit 1→6、2→6、3→6、4→6、5→6、16→15、20→19（43 条 eval_test）。修后新测试对 limits 1,2,3,4,5,6,10,15,16,20,42 断言 len==limit 且覆盖类别数==min(limit,6)，0/超大 limit 返回全集（同一对象）。修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_07_stratified_limit_returns_exact_count`

### W3-EXP-08 — fixed — experience_eval.render_markdown 写死 43/6 类

- **改动文件**：`src/experience_eval.py`；src/experience_eval.py:355-372, 428-432
- **修法**：render_markdown 从 result.modes[*].metrics 的 total 与 per_class（support>0）现算 _total/_classes；指标说明的「6 类」改为「{len(_classes)} 个有金标准样本的类别」；失败分母句改为「分母恒为 {_total}」；✱ 图例里的「43 张图里多对 2 张就是 +0.046」改为「{_total} 张图里多对 2 张就是 {2/_total:+.3f}」；无 total 时用「各条件分母见总表」。
- **修前证据**：修前 render_markdown 输出字面量「全部 6 类」「分母恒为 43」「43 张图里多对 2 张就是 +0.046」。新测试用 total=10、2 个类的合成 payload 断言不含「43 张」「全部 6 类」，含「分母恒为 10」「10 张图里」；修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_08_render_markdown_uses_actual_total_and_class_count`
- **回归**：对现有 reports/experience_eval/eval_20261204_144822_recomputed.json 离线 render_markdown 成功（4194 字符，分母句输出「分母恒为 43」符合其 total=43）。

### W3-EXP-09 — fixed — evolution_v2._macro_f1 写死 5 类 / 失败报告照算

- **改动文件**：`src/evolution_v2.py`；src/evolution_v2.py:27-43, 220-243, 264-283
- **修法**：evolution_v2.RISK_TYPES 改为 `list(EVAL_RISK_TYPES)`（import src.evaluate.RISK_TYPES，7 类，含 packaging_damage/container_bulging）；_macro_f1 只平均有金标准支持的类别；paired_gate 对 failed/缺失报告把 preds 置空（与 evaluate_run 跳过 failed 的语义一致，真风险自计 FN、正常失败不记 FP）。未改 evaluate.py。
- **修前证据**：修前 probe：src.evaluate.RISK_TYPES 是 7 元组而 evolution_v2.RISK_TYPES 只有 5 个；新测试用 labels={p1: packaging_damage}（A/B 都报对）时旧 _macro_f1 只看 5 类 → a_macro_f1=0.0，应=1.0（evaluate_run 的 macro f1=1.0）；另 failed 报告带 confirmed finding 时旧 _macro_f1 把 failed 当 TP，应=0.0。修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_09_macro_f1_covers_new_whitelist_classes_and_failed`；`tests/test_p2_w3_exp_r896.py::test_w3_exp_09_gate_accuracy_does_not_require_predicting_normal`
- **额外**：同文件额外修复（非 06..12 原条目，但属 09 的『与 evaluate_run 口径一致』）：paired_gate 的 truth=load_labels[…] 含 'normal'，原代码用 a_pos==truth 判样本级正确，导致 25 个 normal 样本永远算错（43 张里 baseline 只 8 张正确，应为 22；候选 16→39；McNemar b_only 8→17，p 0.007812→1.5e-05）。已改为 truth - {'normal'}，新增测试断言 normal 样本判对。

### W3-EXP-10 — fixed — few-shot 配对 bootstrap 先丢失败行

- **改动文件**：`src/experiment_fewshot.py`；src/experiment_fewshot.py:323-352, 435-442, 911-935
- **修法**：build_comparisons 的 rows_a/rows_b/rows_c 4 处都去掉 `if r['ok']` 过滤，所有 id 都进 bootstrap，与表内 score() 的分母一致（经验包 eval score 的 accuracy 已把失败算错）。同时 metric_value 的 accuracy/macro_f1 tp 加 ok 判定、miss_rate 改为 `(not r.get('ok')) or pred=='normal'`（与 experience_eval.score 的失败口径一致）；run_model 里 accuracy_strict 的过时注释改正。
- **修前证据**：修前合成 4 行（1 条风险 ok=False）：build_comparisons 的 observed Δacc=0.3333（ok-only 3 条），全量正确口径应为 0.5（0.5→1.0）。新测试断言 accuracy[0]==0.5 且 metric_value miss_rate==1.0；修前 FAILED。现有 fewshot 主结果 0 failures，不受影响（重跑后数值不变）。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_10_build_comparisons_keeps_failed_rows`

### W3-EXP-11 — fixed — _verdict 只看 accuracy CI，安全优先分支不可达

- **改动文件**：`src/experience_eval.py`；src/experience_eval.py:417-418, 524-585
- **修法**：_verdict 新增 mc_p/alpha 可选参数；把 d_miss>1.5*miss_step 的漏报警告移到显著性门槛之前（CI 跨 0 也会警告，不再被吞）；显著性 = accuracy CI 不含 0 OR McNemar p<alpha；render_markdown 传入 mc_p=mc['p_value']；三种正面/负面文案的「CI 不含 0」改「统计显著」。不传 mc_p 时保持旧行为（CI 跨 0 → 噪声内）。
- **修前证据**：修前：与图例「CI 不含 0，或 McNemar p<0.05」不符，_verdict 的 significant 仅 `ci_lo>0 or ci_hi<0`；d_miss 检查在 if not significant: return 之后。新测试：CI 跨 0+mc_p=0.01 不得返回「噪声内」；CI 跨 0+d_miss=0.12 必须含「漏报」；无 mc 且 CI 跨 0 仍「噪声内」；修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_11_verdict_honours_mcnemar_and_safety_first`
- **回归**：tests/test_statistics.py 原 3 条 _verdict 口径测试全过（CE 跨 0 大 delta → 噪声内；d_miss 恶化 → 漏报；显著改善 → 受益）。

### W3-EXP-12 — fixed — build_correction_records 缺 image_available / input_path

- **改动文件**：`src/experience_dataset.py`；src/experience_dataset.py:132-143, 644-668
- **修法**：_load_cases 保留 input_path（strip）；build_correction_records 每条输出 `input_path` 与 `image_available`（bool：input_path 非空且 Path(input_path).is_file()，OSError 视 False）。
- **修前证据**：修前 probe：dataset/corrections.jsonl 55 条中 image_available=0 个、input_path=0 个；_load_cases 根本不留 input_path。修后当前 memory/cases.json 55 条 → image_available True 35 / False 20（按原绝对路径 is_file() 判定）。新测试断言字段存在、与 Path.is_file 一致、True/False 都有；修前 FAILED。
- **测试**：`tests/test_p2_w3_exp_r896.py::test_w3_exp_12_correction_records_image_available_and_path`

## 测试结果

| 阶段 | 命令 | 结果 |
|---|---|---|
| 修前（写代码前先跑新测试） | `.venv\Scripts\python.exe -m pytest tests\test_p2_w3_exp_r896.py -q` | **7 failed in 0.34s** |
| 修后（新测试） | 同上 | **8 passed in 0.26s**（7 条原测试 + 1 条额外 normal-truth 测试） |
| 相关回归（5 文件） | `pytest tests\test_p2_w3_exp_r896.py tests\test_fix_w3_exp_r896.py tests\test_experience_dataset.py tests\test_iter_forecast_evolution.py tests\test_statistics.py -q` | **62 passed, 3 warnings in 0.55s** |
| 编译 | `python -m py_compile` 4 个 src + 新测试 | exit 0 |

原始输出：`reports/fusion/qa/p2_tests_audit-w3-exp.txt`（含修前 7 failed 的完整片段 + 修后 8 passed + 62 passed）。

## 额外修复（不属于 7 条，但在 W3-EXP-09 同一个函数口径内）

`paired_gate` 的样本级正确判定用 `a_pos == truth`，而 `evaluate.load_labels` 把 normal 也放进 truth：25 个 normal 样本永远不可能被模型「预测为 normal」→ 永远算错。已改为 `truth - {'normal'}` 并新增测试 `test_w3_exp_09_gate_accuracy_does_not_require_predicting_normal`。真实数据(43)：baseline correct 8→22、candidate 16→39；McNemar a_only=0 / b_only 8→17、p 0.007812→1.5e-05；`passed` 仍为 True（a_macro 0.3213、b_macro 0.891、delta 0.5697 不变）。

## 影响 / 数据说明

- 现有生成产物（experience_eval / fewshot raw / evolution report）未重写；下次运行/重算会体现新口径（例如 Qwen3.8-Flash-Next zero_shot miss_rate 0.0556→0.1111；fewshot 主结果 0 失败不受影响）。
- `dataset/experience_eval...` 与 `dataset/experience.json` 本身未改；测试只在 tmp 根写。
- 改动合计（相对 HEAD）：4 个 src 约 +186/-103 行 + 新增 tests/test_p2_w3_exp_r896.py（8 用例）。
