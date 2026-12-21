# FIX_FB09_BACKEND_R896 — feedback_tuning 后端 API + 独立 opt-in 开关

- 修复人：audit-feedback
- 日期：2026-12-22
- 输入：FB-09（feedback_tuning 全模块未接 UI/API/运行入口）与本轮 lead 的后端范围指令
- 范围：`app/server.py`（本轮独占，仅加只读 preview / draft 两个路由与 helper）、`src/preferences_r885.py`、`configs/ux_preferences.json`（为保持 shipped-配置=默认值既有测试而同步的新默认字段与 note）、`tests/test_fix_fb09_backend_r896.py`（新增 7 条）、`tests/test_prefs_cost_r885.py`（默认字段集合断言同步）
- 未改：`ui/index.html`（由后续 UI 接手，见「UI 最小契约」）、prompt/threshold/策略配置均未改；未 commit / 未重启 / 未删数据 / 未打印 key；无真实模型调用（测试用 fake LLM）
- 过程：先写回归，修前 **7 failed in 1.14s**（见 `D:\XHHinfo\tmp\fb09_backend_prefix_fail.txt`）→ 最小修 → **315 passed, 2 skipped in 28.65s**（exit 0，原始输出 `reports/fusion/qa/fix_fb09_backend_r896_pytest.txt`）

## 改法

### 1. 独立 prefs 开关（默认 off）

`src/preferences_r885.py`：
- `DEFAULTS` 增 `"feedback_tuning_optin": False`（带注释：独立同意；`accuracy_optin` 只用于本机准确率，不能启用本模块）。
- `_BOOL_KEYS` 加 `feedback_tuning_optin`（布尔校验/字符串规范化沿用现有机制）。

`configs/ux_preferences.json`：
- 增 `"feedback_tuning_optin": false` 与 `_notes.feedback_tuning_optin` 说明；`updated_at` 同步。既有的 `test_shipped_config_matches_defaults_and_has_notes` 要求 shipped 配置与 DEFAULTS/PREF_KEYS/_notes 对齐，因此该配置同步是必要的；`tests/test_prefs_cost_r885.py` 的字段集合断言也同步加入新键。
- 结果：`GET /api/preferences` 会带回 `feedback_tuning_optin:false`；`POST /api/preferences {"patch":{"feedback_tuning_optin":true}}` 成功；`/reset` 回 false。`accuracy_optin=true` 且 `feedback_tuning_optin=false` 仍为 disabled。

### 2. 只读 GET `/api/feedback-tuning/preview`

`app/server.py:5215` 起新增 helper，`:5274` 路由：

- Query（可选）：`min_n`（整数 1..10000，默认 10）、`max_n`（整数 0..100，默认 6）。**非法 query 返回 400** `error_code=invalid_feedback_tuning_request`（如 `min_n=0/abc/1.5`、`max_n=-1/101`）。
- `opt-in=false`：**200**，`{"ok":true,"enabled":false,"status":"not_enabled", ...}`；沿用 `run_tuning` 的 disabled 结果（不读反馈/不读 prompt/不调模型/不写），并补齐 `stats:{}`、`exemplars:{positive:[],negative:[]}`、`threshold_suggestions:[]`、`warnings:[]`、`preview_only:true`、`draft_endpoint`。
- `opt-in=true`：调用 `feedback_tuning_r891.run_tuning(project_root, prefs=prefs_doc, llm_call=None, write=False)`，返回其 `stats/exemplars/threshold_suggestions/warnings/optin/n_feedback/...`；把 `ai` 固定为 `{"skipped":true,"reason":"preview_only"}`，并去掉「未接入统筹调度AI」那条 warning，避免与独立 draft 路由矛盾。
- 永远不构造 provider、不调用模型；测试用 `monkeypatch llm.build_vision_llm = raise` 验证；`write=False`，测试对全项目所有文件做 sha 快照，preview 前后一致。
- 响应经 `_r896_tuning_sanitize`：递归删除名字匹配 `api_key|authorization|secret|password|credential|access_token|refresh_token|bearer` 的字段，并把项目根绝对路径替换为 `.`。测试内放入 dummy key `sk-FAKE-r896-preview-secret`，断言响应文本不含它、也不含临时根绝对路径。

### 3. POST `/api/feedback-tuning/draft`

`app/server.py:5314` 路由：

- Body 只接受 `{}` 或 `{"min_n":int,"max_n":int}`；非 JSON 对象、未知字段（如 `prompt_text`、`write`、`apply`）、布尔/字符串/越界数值一律 **400** `error_code=invalid_feedback_tuning_request`。未知字段校验先于 opt-in/provider，坏输入总会明确 400。
- `feedback_tuning_optin` 不生效（含只有 `accuracy_optin=true` 的情况）→ **403** `{"ok":false,"error_code":"feedback_tuning_not_enabled","enabled":false,"optin":{...}}`；不读反馈/不调模型。
- 显式 opt-in 但 `_llm_settings()` 无 `api_key`（或构造 provider 失败）→ **400** `error_code=feedback_tuning_provider_unavailable`，不构造/不调用模型。
- 有 opt-in + provider：`build_vision_llm(settings)` 的 `complete_json(system, user)` 作为 `llm_call` 传给 `run_tuning(..., write=False)`。provider 是当前保存的 LLM 设置（与环境变量口径一致）；不做 dispatcher/视觉模型池的自动调度。
- 成功 **200**：`{"ok":true, ...run_tuning 结果...,"applied":false,"pending_confirmation":true,"preview_only":false}`。`run_tuning` 内的 `ai_prompt_draft` 仍会做注入预检、schema、阈值只能收紧、quote 校验等；模型输出不合法时是 200 + `ai.skipped:true` + `ai.rationale` + `ai.validation_errors`（不抛 500，UI 必须展示 reason）；异常为 500 且只回 `type(err).__name__`，不回模型原文/key。
- **不自动应用**：不写 prompt/threshold/strategy/ux_preferences，不调用 promote，不写任何 tuning JSON（`write=False`）。测试对全项目文件做 sha 快照，draft 前后一致；并断言 `applied=false`、`pending_confirmation=true`。
- fake provider 测试返回 `{"proposals": [], "no_change_reason": "证据不足，暂不建议改动。"}` 走通 200；断言恰好 1 次 `complete_json` 调用，响应不含 dummy key/项目绝对路径。
- 响应同样过 `_r896_tuning_sanitize`。

## 测试

新增 `tests/test_fix_fb09_backend_r896.py`（7 条，全部用 Flask test_client + 临时项目；无网络）：

1. `test_fb09_preferences_has_independent_default_off_toggle` — 默认 false、POST 开启、GET 回读、reset 回 false。
2. `test_fb09_preview_disabled_by_default_and_accuracy_optin_is_not_consent` — disabled 200 + `not_enabled`；monkeypatch `_load_feedback_with_diag` 证明不读反馈；`accuracy_optin=true` 单独不生效；draft 403。
3. `test_fb09_preview_enabled_is_read_only_and_sanitized` — enabled 200 有 `stats/exemplars/threshold_suggestions/warnings`，`n_records==12`；`ai=preview_only`；不构造模型；dummy key/根路径不出现；全项目 sha 不变。
4. `test_fb09_preview_rejects_bad_params_with_400` — 5 种坏 query 各 400 + `invalid_feedback_tuning_request`。
5. `test_fb09_draft_rejects_bad_input_with_400` — 非 JSON、8 种坏/越界/未知 body 各 400。
6. `test_fb09_draft_requires_configured_provider_without_calling_model` — opt-in 开但无 key → 400 `feedback_tuning_provider_unavailable`、不构造模型。
7. `test_fb09_draft_with_optin_and_provider_returns_pending_draft_and_never_writes` — fake LLM 1 次调用；200；`applied=false`、`pending_confirmation=true`、`ai.skipped=false`；响应脱敏；全项目 sha 不变。

修前（在实现偏好字段/路由之前运行）：**7 failed in 1.14s**（全部 404/缺字段）。修后：`7 passed in 1.09s`；整合回归最终输出：

```text
315 passed, 2 skipped in 28.65s
```

（包含 test_fix_fb09_backend_r896、test_feedback_tuning_r891、test_fix_feedback_r896、test_prefs_cost_r885、test_fix_prefs_r896、test_gui_controls_r855、test_ui_click_fixes_r866、test_fix_ct01_budget_r896、test_server_api、test_gui、test_accuracy_estimator_r890、test_reviewloop_fix_r841、test_selfevo_api_r791、test_cleanroom_r864；原始输出见 `reports/fusion/qa/fix_fb09_backend_r896_pytest.txt`）

## UI 集成需要的最小契约（本轮不做 UI 卡片）

- **偏好开关**：`GET /api/preferences` → `prefs.feedback_tuning_optin`（bool，默认 false）；`POST /api/preferences {"patch":{"feedback_tuning_optin":true}}` 开/关；`POST /api/preferences/reset` 回 false。**不要**用 `accuracy_optin` 代替；两者独立文案。建议 checkbox 文案：「允许本地反馈调优读取复核记录并交给已配置的模型生成待确认草案（默认关；不自动应用）」。
- **只读预览**：`GET /api/feedback-tuning/preview`（可选 query `min_n=10&max_n=6`，一般不用传）→ 200
  - 必有：`ok:true`、`enabled`（bool）、`status`（`not_enabled` | `ok` | `no_feedback`）、`optin`（`{feedback_tuning_optin, accuracy_optin, effective, llm_allowed, rule, ...}`）、`stats`、`exemplars:{positive:[...],negative:[...]}`、`threshold_suggestions:[...]`、`warnings:[...]`、`preview_only:true`、`draft_endpoint:"/api/feedback-tuning/draft"`、`local_only:true`、`applied:false`。
  - enabled 还有：`n_feedback`、`feedback_diagnostics`、`exemplar_block`、`prompt_with_exemplars`、`prompt_source`、`note`、`generated_at`、`ai:{skipped:true,reason:"preview_only"}`。
  - 每条 exemplar 的字段：`sample_id,predicted_types,action,corrected_types,source,at,origin,human_reviewed` —— UI 必须把 `human_reviewed=false`/`origin=auto_case` 显示为「自动回路（非人审）」，不要写成人工复核；`warnings` 原样展示（含 n<10 / 自动案例警示）。
  - 400：`error_code=invalid_feedback_tuning_request`（min_n/max_n 不合法）。
- **生成待确认草案**：`POST /api/feedback-tuning/draft`，JSON body `{}` 或 `{"min_n":10,"max_n":6}`（不要传 prompt_text/write/apply）
  - 200：`ok:true`、`enabled:true`、`applied:false`、`pending_confirmation:true`、`preview_only:false`、`proposals`（数组；每项为待人审建议）、`rationale`、`ai`（`skipped`、`reason`/`rationale`、`validation_errors`、`injection_suspected` 等）、`warnings`、`stats`、`exemplars`、`threshold_suggestions`。
  - 若 `ai.skipped` 为 true，显示 `ai.reason`/`ai.rationale`/`ai.validation_errors`，不要当成功提案；`proposals` 始终有待确认标签，**没有自动应用按钮**。
  - 403：`error_code=feedback_tuning_not_enabled`（UI 引导去开独立开关）。
  - 400：`error_code=feedback_tuning_provider_unavailable`（去模型设置配 API Key）或 `invalid_feedback_tuning_request`。
  - 500：`feedback_tuning_draft_failed` / `feedback_tuning_preview_failed`（只展示 `error`，不要展示原始异常）。
- UI 后续：设置页独立开关 + `feedback_tuning` 卡片（只在开关 true 时启用预览；草案按钮点击才 POST）；本轮未改 `ui/index.html`。

## 残留 / 备注

- `docs/FEEDBACK_TUNING_r891.md` 的旧 opt-in 回退表/§10 文字和旧 `reports` 快照仍是修 FB-02 前的口径，未在本轮范围改动，建议文档 owner 同步（本轮只按后端契约实现）。
- 调用 provider 未接 cost_tracker/预算门（本轮范围是 opt-in 同意 + API 接线）；如果要求每次文本 LLM 调用也受单次预算门，需后续跟 CT-01 共用 tracker。
- 没有 `write=True` 落盘入口；草案只存在于响应内，未保存为文件（`pending_confirmation=true` 是响应标记，不是持久化的草案）。后续若持久化，需要另立文件/确认流并避免自动生效。
- `feedback_tuning_r891.py` 本轮未改；其 FB-01/FB-02 修复见 `FIX_FEEDBACK_R896.md`。

---

## 追加（2026-12-22 03:xx）：FB-09 真实 Flask 往返补验

- 已补 `tests/test_p1_fb09_e2e_r896.py` 2 条：真实 `create_app(root).test_client()` 全链（`GET/POST /api/preferences` 开 `feedback_tuning_optin` → 真实 `/api/events/<id>/change-type` 复核 → 真实 `POST /api/feedback` → `GET /api/feedback-tuning/preview?min_n=1` → `POST /api/feedback-tuning/draft` fake provider）以及 ephemeral `werkzeug` Flask HTTP server + `urllib` 真 HTTP 版；均为 **2 passed in 1.20s**。
- 结果：draft 200、`applied=False`、`pending_confirmation=True`、`ai.skipped=False`、1 条 `P1` 提案、fake LLM 恰 1 次；draft 前后整个 temp root sha256 快照相同，`strategy_current`/rules/prompt_templates/feedback_optimizer 配置无变化；`configs/llm_profile` 未被读取（空 store）。
- 本轮无 src 改动（未发现 feedback_tuning 后端 bug）。**仍存在的缺口仍是 PF-06 server 接线**：当前 `api_feedback_tuning_draft` 还走旧 `_llm_settings` / `build_vision_llm`，不调用 `build_orchestrator_llm_call`；e2e 只替换了旧 provider client 为 fake，不联网。PF-06 最小 patch 见 `P2_FIX_audit-feedback_r896.md` §PF-06。
- 新报告：`reports/fusion/qa/FIX_FB09_E2E_r896.md`；原始输出：`reports/fusion/qa/fix_fb09_e2e_r896_pytest.txt`（316 passed, 2 skipped in 33.64s，exit 0）。未 commit / 未重启。
