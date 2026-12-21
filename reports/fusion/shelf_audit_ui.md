# Shelf 快通道审计 UI

## 实现

- `ui/index.html` 的 `renderRisk` 仅在 `fastpath === "shelf_visible_region"`、`label_check_complete === false`、`needs_human_review === true` 同时成立时，显示默认展开的「证据详情 · Shelf 快通道审计与人审提示」。
- 审计块明确展示：「标签检查不完整，需人工复核，不改变本次 confirmed。」并显示 `fastpath`、`label_check_complete=false`、`needs_human_review=true`、`human_review_reason`、`human_review_prompt`、`evidence_caveat`。
- 原有 severity/status 徽标及其 CSS 类保持原样；审计展示不改写 `confirmed`，也不按 `warning` / `uncertain` 过滤。
- 普通 finding 不进入该审计块，不增加 shelf 标签或审计字段。其它类型的人审标记仍沿用原有「优先复核」逻辑。

## 数据边界

本次只读消费 `RiskFinding.to_dict()` 已提供的字段，未修改 `app/`、`src/`、规则、阈值、评分或判定逻辑。`tests/test_gui.py` 覆盖字段字典访问、`from_dict` 往返、普通 finding 默认值，以及渲染门槛和提示文案的静态断言。

## 验证结果

- `.venv\Scripts\python.exe -m pytest -q tests/test_gui.py`：**14 passed**（1.06s）。
- 提取 `<script>` 后执行 `node --check`：**通过**。
- `.venv\Scripts\python.exe -m pytest -q`：**900 passed, 2 skipped, 2 xfailed**（60.02s）；仅有 3 条既有的 NumPy `trapz` 弃用警告。
- lead 使用真实浏览器运行 `labscope_behavior_smoke.mjs` 复验：`shelfAuditShown=true`、`normalFindingHasNoShelfAudit=true`，其它行为回归全部通过。
- `git diff --check`：通过；未提交 Git。

## 后续可接活

1. 真实 API 报告端到端冒烟：确认 shelf 审计字段从实际报告 JSON 到页面完整呈现；只读验证，无需改规则。
2. 如产品需要导出一致性，可单独评估服务端 Markdown 是否补充同样的审计块；不得借该任务修改判定。
3. 窄屏与键盘可访问性复核：检查默认展开的详情块及长字段换行；若发现问题，另开限定范围的 UI 修复。
