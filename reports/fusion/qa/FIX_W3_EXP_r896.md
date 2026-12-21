# FIX_W3_EXP_r896 — W3-EXP-01..05 修复报告

- 日期：2026-12-21
- 范围：W3-EXP-01（P0）+ W3-EXP-02/03/04/05（P1）
- 改动文件：`src/experience_dataset.py`、`src/experience_eval.py`、`src/experience_ablation.py`、`src/experiment_fewshot.py`、`src/evolution_v2.py`；新增 `tests/test_fix_w3_exp_r896.py`
- 未改 app/ui/其它 src，未 commit、未重启、未删数据、未联网/调模型
- 对应审计：`code_audit_r896_w3_exp.md / .json`（W3-EXP-01..05）

## 改动一览

| ID | 级别 | 文件 | 修复 |
|---|---|---|---|
| W3-EXP-01 | P0 | `src/experience_dataset.py:821-822` | `record_correction()` 写盘前按 test 集 id 调 `check_no_leakage()`，与 `build()` 同口径；泄漏则抛 `RuntimeError`，不写 experience.json |
| W3-EXP-02 | P1 | `src/experiment_fewshot.py` render_markdown | 去掉写死的样本量/结论/消融数字：正常数、噪声尺子、token 均值模型数、消融零样本 acc、9.1 结论、9.2 局限全部从 payload 现算；顺带修掉消融循环变量 `fs` 覆盖 `payload["fewshot"]` 的遮蔽 bug（改 `zs_cell/fs_cell`） |
| W3-EXP-03 | P1 | `src/experience_eval.py:227` | `missed` 改为 `(not r.get("ok")) or r["pred"] == "normal"`：失败的风险样本与 accuracy/per_class recall 一样算漏报；同步修正 miss_rate 指标说明 |
| W3-EXP-04 | P1 | `src/experience_ablation.py:72,103,145` | 消融渲染改 `compact=False`；`full` 改用 `prompt_block_full`（有 fallback）。16 条教训全进 full，`no_misclass` 真正去掉 6 条 misclassification |
| W3-EXP-05 | P1 | `src/evolution_v2.py:27-34,60-80` | `_read_reports` 改为复用 `evaluate._iter_report_data`：rglob 递归、优先 `report.sample_id`、`normalize_sample_id` 同口径（web_/时间戳前缀）、重复 id 报错；`_normalize_sample_id` 委托 evaluate 的实现 |

## 逐条说明

### W3-EXP-01（P0）record_correction 绕过 check_no_leakage

- 修法：`record_correction()` 在 `experience = build_experience(root)` 之后、写 `experience.json` 之前加：

  ```python
  test_ids = {item["sample_id"] for item in _load_labels(root, "test")}
  check_no_leakage(experience, test_ids)
  ```

- 效果：带 test `report_sample_id` 的纠错 case 让 `build_experience` 的 lesson `sample_ids` 出现 test id → `RuntimeError`，任何 experience/prompt/sft 文件都不会被写。人工复核调用方 `human_review_loop.py:411` 本来就用 try/except 包着 `record_correction`，会把异常记到 `dataset_error`；CLI `main.py dataset --sync` 会显式报错而不是静默污染。
- 测试：`test_w3_exp_01_record_correction_rejects_test_leak`（tmp 根，test case → raises 且 experience.json 不存在）；`test_w3_exp_01_record_correction_dev_case_still_works`（dev case 正常写入，防“一刀切”）。

### W3-EXP-02（P1）few-shot 报告写死

`render_markdown` 里以下字面量全部改为从 payload 计算：

- `normal_records` 从任一 mode 的 rows 的 `gold == "normal"` 现算；噪声尺子写 `{total_records}` / `{normal_records}`（原 `N_TOTAL=43/N_NORMAL=25` 不再用于报告）。
- 指标说明的 `25/43`、`六类`（改用 `len(meta["labels"])`）与 “0.930 / 0.943 ...” 结论段 → 每个模型按本次各 mode 的 `accuracy, macro_f1` 求最高者，逐模型输出；C−B 的 Δacc/CI/verdict 从 `payload["comparisons"]` 取。
- 消融段 `GLM 出现 0.814 / 0.837 / 0.861` → 从 `ablations[].models[].zero_shot.accuracy` 现算；“三个批次” → `len(ablations)`。
- 局限段 `43 张 / 25 张 normal / 1~3 张漂移 / Qwen 图像 token` → 用 `total_records`、`normal_records`、`reproducibility`、`usage_avg.image_tokens==0` 现算；选例套数改为 `len(FEWSHOT_SETS)`；去掉了绑定 `eval_test_zs_002/023` 的旧例子。
- “四种方式”“43 张图”“两次模型 × 43 张”“六类平均”等表头/叙述改为本次 mode 数/模型数/记录数。
- 另修了一个因 9.1 使用 `fs` 才暴露的旧遮蔽：8.5 消融循环里 `zs, fs = cell[...]` 会把 `fs = payload["fewshot"]` 覆盖成 dict，导致 `fs['set']` KeyError；已改名 `zs_cell, fs_cell`。

测试：`test_w3_exp_02_render_markdown_uses_payload_not_43_constants` 用 total=10 normal=6 的合成 payload 调 `render_markdown`，断言输出有 “测试集 10 张里 normal 占 6 张”、不含 “43 张 / 0.930 / 0.907 / 0.814 / 0.837 / 0.861”、含消融的 0.611/0.722 且结论为 “本次 acc 最高的是 D 混合”。同时离线加载现有 `reports/fewshot/fewshot_raw.json` 与 smoke payload 各渲染一次，均成功：主结果结论变成按模型现算（GLM→B 0.907，Qwen→C 0.930），smoke 不再出现「43 张」。

### W3-EXP-03（P1）miss_rate 不把失败风险样本算漏报

- `score()` 原：`missed = [r for r in risk_rows if r["pred"] == "normal"]`；失败行 `pred == ""` 被跳过（accuracy 却算错、per_class recall 也把失败算 FN）。
- 改为：`missed = [r for r in risk_rows if (not r.get("ok")) or r["pred"] == "normal"]`，`missed_ids` 同步包含失败风险样本。
- `render_markdown` 的指标说明改为「真风险未被正确识别（判 normal 或调用失败）的比例」。
- 测试：`test_w3_exp_03_miss_rate_counts_failed_risk_as_missed` —— 4 行中 1 条风险 `ok=False`、1 条风险漏成 normal，断言 miss_rate=2/3、missed_ids={r1,r3}、accuracy=1/2。
- 影响：重算口径后 `reports/experience_eval/eval_20261204_144822_recomputed.json`（旧产物未重写）中 Qwen3.8-Flash-Next zero_shot 的 miss_rate 应变为 2/18=0.1111（旧 0.0556）；下次 `recompute()` 会按新口径生成 `_recomputed` 文件。未改旧数据。

### W3-EXP-04（P1）消融 full 被 compact 截断

- `_render_with_lessons` / `_render_stripped` 的 `render_prompt_block(..., compact=True)` → `compact=False`；`build_variants["full"]` 由 `experience["prompt_block"]`（compact，只含前 8 条教训）改为 `experience.get("prompt_block_full") or experience["prompt_block"]`。
- 结果：full 含全部 16 条教训，`no_misclass` 含 10 条，`min_support_3` 5 条，`fp_only` 5 条；meta 的 lessons 计数（原本按 len(lessons) 写的 16/10）现在与实际渲染一致。调整后各变体的负样本/锚点也按非 compact 的全量渲染（这正是“full/梯队”的应有语义）。
- 测试：`test_w3_exp_04_ablation_full_is_not_truncated_compact_block` 断言 `build_variants(exp)["full"] == exp["prompt_block_full"]`、16 条 lesson 标题都在 full，且 no_misclass 中 misclassification 标题全不在、其它标题都在。

### W3-EXP-05（P1）evolution_v2 读报告返回 0 / id 口径不一致

- 删除自写的非递归 `glob("*_report.json")` + 文件名取 id，改为 `for _path, report, sid in _iter_report_data(reports_dir): out[sid] = report`（`_iter_report_data` 来自 `src.evaluate`）。因此：`rglob` 递归子目录；优先 `data["sample_id"]`；`normalize_sample_id` 同时剥 `web_` 与 `YYYYMMDD_HHMMSS_`；重复 sample_id 抛 `ValueError`（与 evaluate.load_predictions 一致）；坏 JSON 也不再静默吞。
- `_normalize_sample_id` 保留（仍先剥 `_report` 后缀），随后委托 `evaluate.normalize_sample_id`。
- 测试：`test_w3_exp_05_read_reports_recursive_and_normalized` 在 tmp 建 `reports/multi/n1_report.json`、`reports/sessions/s1/20261221_140426_812753_n2_report.json`（sample_id 字段）、`reports/multi/20261221_140426_c_report.json`（无 sample_id，走文件名归一），断言 `_read_reports(reports)` == {sample_a, sample_b, c}。对真实 `reports/iter_baseline_1218` 的 probe 同期由 0 → 43（与 evaluate.load_predictions 一致）。

## 验证结果

| 项目 | 结果 |
|---|---|
| 新回归 `tests/test_fix_w3_exp_r896.py` 修前（git HEAD 9ad232a 的 src 临时副本） | **5 failed, 1 passed in 0.49s**（1 passed = dev-case 正向守卫） |
| 新回归修后 | **6 passed in 0.64s** |
| 相关回归（新测试 + test_experience_dataset + test_iter_forecast_evolution + test_statistics） | **54 passed, 3 warnings in 0.48s**（warnings 为既有 numpy trapz deprecation） |
| `py_compile` 5 src + 新测试 | exit 0 |
| 真实 payload 冒烟（不调模型） | fewshot_raw.json / fewshot_raw_smoke.json 均能 render；smoke 不再写「43 张」 |

原始输出：`reports/fusion/qa/fix_w3_exp_r896_pytest.txt`（含修前 5 failed 的完整片段、修后 54 passed）。

复现环境：修前副本在 `D:\XHHinfo\tmp\w3_exp_prefix`（`git archive HEAD src` + 当前体验数据 + 新测试）；修后为当前工作树。

## 未包含在本修复任务（审计其余条目，原样保留）

W3-EXP-06（manifest 不更新）、07（stratified_limit 数量）、08（experience_eval 写死 43/6类）、09（_macro_f1 写死 5 类/失败口径）、10（few-shot bootstrap 丢失败行）、11（_verdict 只看 accuracy CI）、12（image_available 缺失）。
另：W3-EXP-05 的修复使 evolution_v2 与 evaluate 的读取口径一致，但 audit 里的 09 只修了读取，不含 `_macro_f1` 口径本身。

## 差异规模

`git diff --stat`（5 个 src）：105 insertions, 56 deletions；新增测试文件 1 个（6 用例）。未 commit。
