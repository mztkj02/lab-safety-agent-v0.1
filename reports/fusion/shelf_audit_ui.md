# Shelf 快通道审计 UI

## 实现

- `ui/index.html` 的 `renderRisk` 仅在 `fastpath === "shelf_visible_region"`、`label_check_complete === false`、`needs_human_review === true` 同时成立时，显示默认展开的「证据详情 · Shelf 快通道审计与人审提示」。
- 审计块明确展示：「标签检查不完整，需人工复核，不改变本次 confirmed。」并显示 `fastpath`、`label_check_complete=false`、`needs_human_review=true`、`human_review_reason`、`human_review_prompt`、`evidence_caveat`。
- 原有 severity/status 徽标及其 CSS 类保持原样；审计展示不改写 `confirmed`，也不按 `warning` / `uncertain` 过滤。
- 普通 finding 不进入该审计块，不增加 shelf 标签或审计字段。其它类型的人审标记仍沿用原有「优先复核」逻辑。

## 数据边界

本次只读消费 `RiskFinding.to_dict()` 已提供的字段，未修改 `app/`、`src/`、规则、阈值、评分或判定逻辑。`tests/test_gui.py` 覆盖字段字典访问、`from_dict` 往返、普通 finding 默认值，以及渲染门槛和提示文案的静态断言。

## 验证

- `pytest -q tests/test_gui.py`
- 提取 `<script>` 后执行 `node --check`
- `pytest -q`

## 后续可接活

1. 浏览器动态回归：注入 confirmed shelf 与普通 finding，分别断言审计块可见/不存在，并留存截图；无需改规则。
2. 真实 API 报告端到端冒烟：确认 shelf 审计字段从报告 JSON 到页面完整呈现；只读验证。
3. 如产品需要导出一致性，可单独评估服务端 Markdown 是否补充同样的审计块；不得借该任务修改判定。
