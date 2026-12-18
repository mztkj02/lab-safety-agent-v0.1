# 孤儿 reagent_checks 的 slash 状态归一化复核

日期：2026-12-18
复核人：DS-A
基线：`HEAD = ee70392`
对象：工作区未提交 diff，`src/risk_rules.py` +7/-1、`tests/test_risk_rules.py` +27。

## 结论

**通过，可提交。** 这次 diff 只在 `_adopt_orphan_reagent_checks()` 里、进入 negative/positive 判定之前，把 `label_status` 的 slash 组合归一化；没有改孤儿 adoption 的任何其它条件，纯 negative 的孤立 group 仍会被升格；140 final dev facts 的 `evaluate_risk` 输出与基线逐样本完全一致（0 changed）。

## Diff 逐行

`src/risk_rules.py:785-791`：

```python
statuses = {
    {
        "present/readable": "present", "readable/present": "present",
        "missing/detached": "missing", "detached/missing": "missing",
    }.get(_norm(row.get("label_status")), _norm(row.get("label_status")))
    for row in group
}
```

- 只这一处改动；随后原有 `if not (statuses & negative...) continue` → `if statuses & positive... continue` → trusted source / placement / pseudo 构造等全部保持不变。
- 归一化后 `present/readable` 能被 positive 集合捕获、`missing/detached` 能被 negative 集合捕获；混合 group（present/readable + missing/detached）现在会因 positive+negative 同时出现而 **不再被错误升格**。
- 纯 negative 的孤立 group（`missing/detached`、`detached/missing`）仍命中 negative；不被 positive 阻挡，仍会 adopt 且保留原 `label_status` 串，下游 `_reagent_rule` 的自身归一化会处理它。没有改变 negative 升格路径。
- 未改其它函数/规则、未改 narrow_exempt、未改开关或阈值；没有样本特判（新增测试仅用合成 facts）。

`tests/test_risk_rules.py` 新增 2 条回归：
- `test_orphan_adoption_does_not_treat_slash_positive_as_negative`：`present/readable` + `missing/detached` 混合孤立组 → `_adopt_orphan_reagent_checks([], rows) == []`。
- `test_orphan_adoption_still_accepts_negative_slash_status`：仅 `missing/detached` →仍升格 1 项，id=`bottle_1`、label_status 保持 `missing/detached`。

## 独立验证

- `pytest -k orphan_adoption`：2 passed（我独立运行）。
- `tests/test_risk_rules.py`：**176 passed**（我独立运行）。
- 全量 `pytest tests`：**844 passed, 2 xfailed, 3 warnings in 15.93s**（我独立运行）。
- 140 份 final dev facts（`reports/risk_parallel/clean_synthetic_dev_eval_final/multi/*_report.json`）：`git show HEAD:src/risk_rules.py` 基线 vs 当前工作区，`evaluate_risk` 的 **full findings 逐样本完全一致（changed=0）**；confirmed 集合无变化，normal confirmed FP 保持 7、positive target 9；无新增/丢失 confirmed。即该改动在现有 dev facts 上为 no-op（140 中无触发该混合状态的孤立组）。
- `git diff --numstat` 只有 `src/risk_rules.py 7/1`、`tests/test_risk_rules.py 27/0`；DS-A 未改代码，只写本复核报告。

## 备注

- 这次只修“孤儿 group”的判断；前面已修好的 `_link_reagent_checks` 冲突归一化、默认 off narrow_exempt、open flush 修复均未被改动（diff 中无对应 hunk）。
- 这处修复不改变孤儿 negative 的升格条件：source 仍必须 trusted、placement 仍限 shelf/cabinet 等、不存在正面/冲突反证，均原样。

签署：DS-A（2026-12-18）
