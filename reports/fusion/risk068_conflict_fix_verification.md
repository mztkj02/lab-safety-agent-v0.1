# risk_068 conflict normalization — 实施与只读回放记录

工作树：`1218noon`，修复前 HEAD `9dc0920`。未提交。仅修改 `src/risk_rules.py`（1 hunk）与
`tests/test_risk_rules.py`（1 hunk，新增 `test_reagent_label_conflict_present_vs_missing_detached`），
未动“未确认试剂身份门”。

## Diff（`_link_reagent_checks`）

```diff
             statuses = {_norm(row.get("label_status")) for row in label_checks}
+            statuses = {
+                {
+                    "present/readable": "present", "readable/present": "present",
+                    "missing/detached": "missing", "detached/missing": "missing",
+                }.get(status, status)
+                for status in statuses
+            }
             positive = bool(statuses & {"present", "readable", "clear"}) or any(
```

将斜杠组合状态归一后再参与 `positive`/`negative` 判断；`present` 与 `missing/detached`（或
`detached/missing`）同时出现时命中 `positive and negative` → `label_status="conflict"`、
`label_check_conflict=True`、`label_check_complete=False`。`_reagent_rule` 已有
`label_status == "conflict"` 分支把结果降为 uncertain，未改 `未确认试剂身份门`。

## 验证命令与结果

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py -q -k 'reagent_label_conflict_present_vs_missing_detached'
# 1 passed, 145 deselected in 0.97s

.\.venv\Scripts\python.exe -m pytest tests\test_risk_rules.py tests\test_risk_rules_integration.py tests\test_chemeq25_risk_consumption.py -q
# 211 passed in 3.61s

.\.venv\Scripts\python.exe -m pytest -q --tb=short
# 814 passed, 2 xfailed, 3 warnings in 25.68s
```

## 140 份 final dev facts 旧/新回放（只读）

- 数据：`reports/risk_parallel/clean_synthetic_dev_eval_final/multi/*_report.json` 共 140 份；
  facts = `report["config"]["risk_facts"][0]["facts"]`；旧规则 = `git show HEAD:src/risk_rules.py`，
  新规则 = 当前工作树。没有重跑 pipeline / 模型 / blind_v1。
- 全量 positive 样本：**17 → 17**，无新增/减少。
- **normal positive（normal FP，evaluator `POSITIVE_STATUSES` 口径）：7 → 7；无新增 normal FP。**
- warning 样本：1 → 1；warning normal：1 → 1。
- abstain 样本：**57 → 59（+2）**：`commons_054`、`risk_105`（均 normal）各新增 1 条
  `RR-REAGENT-LABEL-001` **uncertain**（非 confirmed / 非 warning）。
- `RR-REAGENT-LABEL-001` uncertain 条数 33 → 35；confirmed 1 → 1。
- 被 `label_check_conflict=True` 标出的样本：2 → 7；新增标出：`commons_054, risk_050, risk_068,
  risk_105, risk_217`（其中 commons_054/risk_105 是新 uncertain finding；其余状态不变）。
- `risk_068`：修复前 `label_check_conflict=None`、status uncertain（被身份门兜住）；
  修复后 `label_status="conflict"`、`label_check_conflict=True`、`label_check_complete=False`、
  status **uncertain**（conflict 分支），evidence 为“同一容器的标签预检查结果互相冲突…”，
  uncertainty 含 “present/readable 与 missing/detached/illegible 冲突，需二次复核”。
- 本次修复不触碰 `未确认` 身份门；`blind_002/013` 的 FN 不在本次改动范围。
