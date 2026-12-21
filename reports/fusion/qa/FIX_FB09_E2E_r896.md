# FIX_FB09_E2E_r896 — FB-09 真实 Flask 端到端补验（P1 残余）

- 执行：audit-feedback；日期：2026-12-22（Asia/Shanghai）
- 输入：lead「FB-09 未验部分：UI 只用 Node 桩验证，未起 Flask 真往返」；参考 `FIX_FB09_BACKEND_r896.md`、`FIX_FEEDBACK_R896.md`、`tests/test_fix_fb09_backend_r896.py`
- 写范围：仅新增 `tests/test_p1_fb09_e2e_r896.py`、本报告、`fix_fb09_e2e_r896_pytest.txt`，并在 `FIX_FB09_BACKEND_r896.md` 末尾追加指针。**本轮无 src 改动**（没有发现 feedback_tuning 的后端 bug；未改 `app/server.py` / `ui/index.html`）；未 commit / 未重启 / 未删数据。
- 结果：**2 passed in 1.20s**（test_client + 真实临时 HTTP server）；相关回归 **316 passed, 2 skipped in 33.64s**（exit 0；未设 PYTHONIOENCODING），原始输出 `reports/fusion/qa/fix_fb09_e2e_r896_pytest.txt`。
- 结论：真实 Flask `create_app(root).test_client()` 的完整往返已通过：**prefs 默认 false → POST 设置 true → 真实提交 review（change-type）→ 真实 POST /api/feedback → GET preview → POST draft（fake provider/llm_call）→ `applied=False` 且无任何文件/策略/规则改动**。未发现需要改 `src/feedback_tuning_r891.py` 的 bug。

## 1) 真实 Flask test_client 端到端（主验收）

测试：`tests/test_p1_fb09_e2e_r896.py::test_p1_fb09_real_flask_roundtrip_prefs_feedback_review_draft_no_apply`

临时项目：复制真实 `configs/strategy_current.json`、`rules/lab_safety_rules.json`、`configs/ux_preferences.json`、`configs/prompt_templates.json`、`configs/feedback_optimizer_r891.json` 等；写一份真实格式的 `reports/sessions/s1/s1_report.json`（含 `reagent_management` finding）；`configs/llm_profiles.json` 为空档案（不使用真实 profile store，不读真实 key）。`app = server.create_app(root)`，`app.test_client()`，**不 mock fetch/Node，不 patch 路由**。

步骤与实际断言：

1. **默认 off**：`GET /api/preferences` → 200，`prefs.feedback_tuning_optin is False`；此时 `POST /api/feedback-tuning/draft {"min_n":1}` → **403** `feedback_tuning_not_enabled`。
2. **打开开关（只走 UI 同款 API）**：`POST /api/preferences {"patch":{"feedback_tuning_optin":true}}` → 200，回读 true。
3. **提交复核**：`GET /api/events/review-queue?limit=100`（真实 `event_store.sync_reports` 从报告导事件）→ 取 `event_id`；`POST /api/events/{event_id}/change-type`（reviewer=`e2e-reviewer`、correct_risk_type=`food_or_drink`、review_note）→ 200，`self_evolution.ok=True`、`created_case=True`、`created_draft=True`。
4. **提交反馈**：`POST /api/feedback`（sample_id=s1、original=reagent_management、correct_risk_type=normal、note、reviewer、review_id=`rev_e2e_fb09_manual_1`）→ 200，`feedback_id` 以 `fb_` 开头，`ledger.ok=True`。
5. **预览**：`GET /api/feedback-tuning/preview?min_n=1` → 200、`enabled=True`、`preview_only=True`、`applied=False`、`ai == {"skipped": true, "reason": "preview_only"}`；
   `stats.n_records >= 2`、`stats.human_reviewed >= 2`、`per_type.reagent_management.n >= 2`（证明真实 review+feedback 已汇入同一条反馈统计链），取 exemplar sample id 为证据。
6. **生成 prompt 草案**：仅替换 provider 客户端（`server_mod.load_llm_settings` 返回假 settings、`llm.build_vision_llm` 返回 fake LLM；其 `complete_json` 只记录 `(system,user)` 并返回一条合法 prompt_clause 提案，不发任何网络请求）；`POST /api/feedback-tuning/draft {"min_n":1,"max_n":2}` → 200：
   - `ok=True`、`enabled=True`、`applied=False`、`pending_confirmation=True`、`preview_only=False`、`ai.skipped=False`、`ai.validation_errors=[]`；
   - `proposals` 恰 1 条 `P1`；fake `complete_json` 恰被调用 1 次，且 user prompt 含 `evidence_case_id`；
   - 响应文本不含 dummy key、不含 tmp 绝对路径。
7. **不自动改策略/不写盘**：在 draft 前对临时项目整个 root 做 sha256 快照；draft 返回后 `_snapshot(root)` **完全等于** before_draft（不含任何新文件/修改）；`versions/strategy_v*.json` 列表前后相同；`configs/strategy_current.json`、`rules/lab_safety_rules.json`、`configs/prompt_templates.json`、`configs/feedback_optimizer_r891.json` 的字节在步骤 2 前与全部步骤后相同。`/api/versions` 在 draft 前仍可正常读取。

（说明：步骤 3/4 按既有产品设计会生成 pending 策略草案文件并写 memory/cases、review ledger；这些在 draft 前的快照里已包含。draft 本身不新增任何版本，`applied=False`、current 不变。）

## 2) 真实临时 HTTP server（额外更佳验收）

测试：`tests/test_p1_fb09_e2e_r896.py::test_p1_fb09_real_http_server_preferences_feedback_draft_roundtrip`

- 用 `werkzeug.serving.make_server("127.0.0.1", 0, app, threaded=True)` 起真实临时 Flask HTTP 服务（ephemeral port），由后台线程 `serve_forever` 服务，使用 `urllib.request` 真 HTTP 调用（不是 test_client）。
- 流程：真实 `GET /api/preferences`（default false）→ 真实 `POST /api/preferences` 开 `feedback_tuning_optin=true` → 真实 `POST /api/feedback`（manual，`review_id=rev_e2e_fb09_http_1`）→ 真实 `POST /api/feedback-tuning/draft {"min_n":1}`（fake provider 同上）。
- 断言：draft 200、`applied=False`、`pending_confirmation=True`、`ai.skipped=False`、`proposals[0].id=="P1"`、fake LLM 1 次；draft 前后整个 root sha 快照相同、`strategy_current` 字节相同。`finally` 里 `shutdown()+server_close()+join`。
- 与主验收互证：不仅 `test_client`，真实 HTTP 请求也走通 Flask 路由层（无网络外联；仅本机 loopback）。

## 3) 真实阻塞 / server 接线结论（控制方未改）

- **本轮没有发现 `src/feedback_tuning_r891.py` 的后端 bug**：opt-in（独立 `feedback_tuning_optin`，`accuracy_optin` 不代替）、review/feedback 写入、preview、draft、validation、draft-only 在真实 Flask 路径均通过。无须修改 `src/feedback_tuning_r891.py` / `app/server.py`。
- **仍存在的 server 接线缺口（属于 PF-06，不是 FB-09 后端 bug）**：当前 `app/server.py` 的 `api_feedback_tuning_draft` 仍走旧 `_llm_settings()` / `llm_config.json` api_key 检查 / `llm.build_vision_llm(settings)`（约 5988-6013，现文件行号），**没有调用** `feedback_tuning_r891.build_orchestrator_llm_call`，因此模型档案里勾“统筹调度 AI”本身仍不会成为 `/api/feedback-tuning/draft` 的 provider。本轮 e2e 因此只能替换旧 `build_vision_llm` 才能得到 **fake llm_call**；这验证的是 feedback tuning 真实 Flask 链（opt-in→反馈→draft→不应用），并**不能**宣称 orchestrator profile 选择已端到端生效。
- PF-06 的最小 server patch（把旧 `_llm_settings`/`build_vision_llm` 预检替换为 `llm_call, provider = ft.build_orchestrator_llm_call(project_root)`；None→400；把 llm_call 传给 `run_tuning`；preview 保持 `llm_call=None`；可选把 provider 写回响应）已写在 `P2_FIX_audit-feedback_r896.md` §PF-06，交接 audit-server-4。UI 提示文案待 audit-ui-1。
- 未做浏览器 UI 点击/JS 层测试（本轮验收是 Flask HTTP/API 真实往返，符合「不得只 mock fetch/Node 桩」）；界面层若需 e2e 可另在 Playwright/浏览器 owner 补。

## 4) 文件与命令

新增：

- `tests/test_p1_fb09_e2e_r896.py`（2 条：真实 test_client；真实 ephemeral HTTP）
- `reports/fusion/qa/FIX_FB09_E2E_r896.md`（本报告）
- `reports/fusion/qa/fix_fb09_e2e_r896_pytest.txt`（raw pytest 输出）

修改：

- `reports/fusion/qa/FIX_FB09_BACKEND_r896.md` 追加本 e2e 报告指针（不改既有结论）。
- 无 src / server / ui 改动。

验证命令（cwd 仓库根，未设 PYTHONIOENCODING）：

```text
.\.venv\Scripts\python.exe -X utf8 -m pytest tests\test_p1_fb09_e2e_r896.py -q
# 2 passed in 1.20s (exit 0)

.\.venv\Scripts\python.exe -X utf8 -m pytest tests\test_p1_fb09_e2e_r896.py tests\test_fix_fb09_backend_r896.py tests\test_feedback_tuning_r891.py tests\test_fix_feedback_r896.py tests\test_fix_feedback_p2_r896.py tests\test_p2_pf06_feedback_orchestrator.py tests\test_reviewloop_fix_r841.py tests\test_selfevo_api_r791.py tests\test_ui_click_fixes_r866.py tests\test_gui_controls_r855.py tests\test_prefs_cost_r885.py tests\test_fix_prefs_r896.py tests\test_server_api.py tests\test_gui.py tests\test_accuracy_estimator_r890.py tests\test_fix_ct01_budget_r896.py -q
# 316 passed, 2 skipped in 33.64s (exit 0)
```
