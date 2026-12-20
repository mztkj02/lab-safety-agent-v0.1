# r788 人审复核队列写回闭环

## 范围与实现

- 新增 `src/human_review_loop.py`：精确待审筛选、确认/驳回/改风险类型/备注写回、前后快照审计、最新动作撤销、反馈统计。
- `app/server.py` 只做加法兼容：保留原路由、`ok/event` 字段及 `resolve` 旧行为；新增返回 `review_id`、撤销和反馈接口。
- 继续使用主事件库 `reports/events.sqlite3`。`event_reviews` 保留不可变复核历史；新表 `human_review_actions` 保存动作前后完整事件行快照及撤销关系。
- 不改 `EventStore`、`human_triage`、`RiskLedger`、`ShadowEvidenceStore`，不把 shadow JSONL 与主事件库混写，不触碰 `ui/index.html`。

## 待审队列

`GET /api/events/review-queue?limit=200`

保留 `{ok, events, count}`。每个 event 增加：

- `review_reasons`：稳定原因码；`review_reason`：优先显示 finding 的人审原因，否则为原因码摘要。
- `suggestion` / `review_suggestion`：优先使用 `human_review_prompt`、`recommendation`，否则给通用复核建议。
- `confidence`、`confidence_problem`、`evidence_chain`；原有 `evidence`、`bbox`、`finding` 不变。

入队条件为以下至少一项：`needs_human_review`、存在 `human_review_reason`、状态/决定为弃权或不确定（含 `uncertain`、`warning`、`abstain` 等）、置信度低于 **0.85**。缺失/非法置信度按低置信 fail-closed，并附 `confidence_missing` / `confidence_invalid`。

已 `rejected/resolved` 的事件不入队；已经人工确认且写回复核人的 `confirmed` 事件不因原始低置信再次入队。`note` 只追加审计，不关闭队列。`limit` 限制在 1–1000。

## 提交裁决

通用入口：

`POST /api/events/<event_id>/review`

```json
{"action":"change-types","reviewer":"张三","note":"现场核实","risk_types":["food_or_drink","spill_or_obstruction"]}
```

兼容旧入口 `POST /api/events/<event_id>/<action>`：

- `confirm`：事件与 finding 状态写为 `confirmed`。
- `reject`：事件与 finding 状态写为 `rejected`。
- `change-types`：事件写为 `confirmed`，`risk_type` 使用首个纠正类型；完整列表写入 `finding.reviewed_risk_types`。只接受 `risk_registry` 已注册类型。
- `note`：必须有非空说明；不改变事件状态，继续留在待审队列。
- `resolve`：沿用原实现，必须有 `resolution`，不在本次撤销范围内。

改类专用兼容入口：

`POST /api/events/<event_id>/change-type`

```json
{"reviewer":"张三","correct_risk_type":"food_or_drink","review_note":"原风险类型误判"}
```

同时兼容 `change-type/change-types/change_type/change_types`、`risk_type/correct_risk_type`、`risk_types/correct_risk_types`、`review_note/note`。所有裁决均要求 `reviewer`（或旧别名 `approved_by`），复核人最长 50 字符，说明最长 500 字符。

成功返回：

```json
{"ok":true,"event":{"event_id":"evt_...","status":"confirmed"},"review_id":"rev_...","action":"change-types"}
```

参数错误为 400，事件不存在为 404。事件更新、`event_reviews` 审计和快照写入在同一 `BEGIN IMMEDIATE` 事务中完成。

### 原始身份与反馈留存

机器原始 `finding.risk_type` 不改；人工结果写入事件行及 `finding.reviewed_risk_type(s)`。因此报告再次同步仍按原 finding 身份匹配，不会误报身份变化，也不会覆盖人工结论。`finding.review_verdict/reviewer/review_note/reviewed_at` 同步留存。

`GET /api/events/<event_id>` 除旧 `reviews` 外，新增 `review_actions`，提供可撤销动作的 `before/after` 快照及 `undone/undone_at/undo_review_id`。

## 撤销

`POST /api/events/<event_id>/review/undo`

```json
{"reviewer":"李四","review_id":"rev_...","note":"误操作撤销"}
```

`review_id` 可省略，默认最新一条。为避免覆盖后续人工工作，**只能撤销当前最新复核记录**；若已有后续复核/处置则返回 400。撤销在同一事务中恢复目标动作的事件前行快照、追加一条 `action=undo` 审计，并标记原动作的撤销关系；不会删除任何反馈历史。

## 反馈统计

`GET /api/review-loop/feedback?limit=1000`

返回 `{ok, records, count, summary}`。记录包含原 `event_reviews` 字段及 `undone/effective`；`summary.by_action` 统计 confirm/reject/change-types/note/resolve/undo，`summary.undone` 和 `summary.effective` 供后续准确率、复核一致性统计使用。撤销记录与原动作都保留。

## 验证

新增 `tests/test_review_loop_r788.py`，覆盖：

- needs-human-review、abstain、低置信入队与高置信排除，原因/证据/建议字段；
- 备注不关闭队列、单/多风险类型改写、确认/驳回、撤销恢复与重载持久化；
- 改类后报告重导入保留人工结论；非法类型/空复核人/空备注拒绝；禁止撤销被后续动作超越的记录；
- Flask 新旧路由、`change-type` 字段约定、400/404、审计详情、反馈统计及 legacy resolve。

实测：

```text
python -m pytest tests/test_review_loop_r788.py tests/test_events.py tests/test_human_triage.py tests/test_server_api.py tests/test_shadow_evidence_store.py tests/test_risk_ledger.py -q
105 passed, 2 skipped in 5.40s
```

本机 bundled Python 原先缺少测试依赖；实际验证时将 `pytest/flask` 隔离安装到 `D:\XHHinfo\tmp\reviewloop-r788-test-deps` 并设置 `PYTHONPATH`，未改项目依赖。

## 限制

- 本地单 SQLite、单事件最新动作撤销；不是多机共识或任意历史分支回滚。
- 复核人是请求自报的审计身份；服务仍依赖原 localhost/Host/Origin 防护，没有新增登录、RBAC 或签名。
- 反馈仅落库和汇总，不自动晋升策略、重训模型或修改金标。
- 通用 `GET /api/events?review_queue=true` 保留旧宽口径；需要上述精确触发原因与建议时使用专用 `/api/events/review-queue`。
- `resolve` 及新闭环建立前的旧复核记录保留在反馈中，但不具备可恢复快照，不能通过新 undo 接口撤销。
