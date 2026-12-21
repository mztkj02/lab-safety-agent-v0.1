# P2 SERVER FINAL INTEGRATIONS — r896

日期：2026-12-22（Asia/Shanghai）；执行：audit-server-4；**未 commit、未重启、未改 ui/index.html、未动其它 owner 的 src 文件**。
范围：`app/server.py` + 相关 tests + 本报告/测试输出。

## 0. 结果

| 项 | 状态 | 关键改动 |
|---|---|---|
| PT-04 server | fixed（server 已接；UI 选择器仍待 ui1） | `/api/analyze` 接可选 `template_id` 并传 `PIPELINE_POOL.analyze`；`PromptTemplateError→400`；`/api/prompt_templates.pipeline_wired=true` + 新 note |
| PF-06 server | fixed（server 已接；UI 文案待 ui1） | `/api/feedback-tuning/draft` 改 `ft.build_orchestrator_llm_call(project_root, profile_id=...)`；None→400 `feedback_tuning_provider_unavailable`；结果带安全 `provider`；preview 仍 `llm_call=None` |
| PF-03 crash window | fixed | `/api/settings` 写盘前用 `secret_store_r896.protect_secret(..., account="llm_config")`；`.tmp`/最终文件都不落明文；读路径/旧明文迁移不变 |
| 清除已保存 API Key | fixed（server；UI 按钮待 ui1） | 新增 `POST /api/settings/clear_api_key` 与 `DELETE /api/settings/api_key`；幂等、不回显 Key；`has_saved_key` 标识；env/模型 profile 不受影响 |
| UI1-02 retention（原审计） | 未做（不在本轮 credential 端点范围） | 原始 UI1-02 是 `retention_days` 自动清理；此前 UI round2 已按「如实说明+复制手动命令」处置。本批按 lead 括号里的明确需求实现的是 **UI2-09 清除已保存 API key**。若还要自动清理 API，另一独立任务 |

**新增测试**：`tests/test_server_final_integrations_r896.py` **4 passed in 4.22s**。
**最终相关回归**：34 个相关测试文件 **608 passed, 2 skipped in 95.85s, exit 0**（含新 4 条；输出 `reports/fusion/qa/p2_tests_server_final_integrations_r896.txt`）。
**红→绿**：临时禁用四块接线/加密/清除路由后同一新测试 **4 failed in 2.95s**（PT-04 provenance 缺失、PF-06 400、PF-03 明文、clear 路由 405）；恢复后 **4 passed**。红基线原文追加在测试输出文件末尾。

## 1. PT-04 server

- `api_analyze` 在现有表单字段后读取 `template_id`（也兼容 JSON 请求体的 `template_id`）；空/未传 = 原 strategy 提示词。
- 仅当 `template_id` 非空才把 `template_id` 加入 `app.config["PIPELINE_POOL"].analyze(...)` kwargs（`PipelinePool.analyze` 的 `**pipeline_kwargs` 会传给构造器并参与缓存 key）；未传时不加 kwarg，旧池 fake 完全兼容。
- 新增 `except prompt_templates.PromptTemplateError`（在 `ValueError` 之前，因为它是 ValueError 子类）→ 400 `error_payload("bad_request", "提示词模板不可用：…")`。
- 不接受/不读取请求里的 `prompt_template_path`；响应无该字段、无绝对路径。
- `GET /api/prompt_templates`：`pipeline_wired` 由 false 改 true；note 改为说明 `/api/analyze` 可传 `template_id`，未传仍用 `configs/strategy_current.json`。UI 选择器/提示文案属 ui1；本线不改 ui。
- 旧测试 `tests/test_prompt_presets_r868.py` 中 `pipeline_wired is False` 断言按新契约改 `True`（未删断言）。
- 新测试 `test_pt04_analyze_accepts_template_id_and_reports_provenance`：复制并持久 user risk 模板 → multipart `/api/analyze`（PPE 样例图，mock=true）→ `config.prompt_template.id/version/sha256` 与模板一致，响应不含 `prompt_template_path` 或绝对模板路径；missing template→400；不带 `template_id`→200 且无 `prompt_template` key。

## 2. PF-06 server

- `_r896_tuning_options` 允许 JSON 的 `profile_id`（字符串、≤120、无控制字符）并返回 `profile_id`；未知字段白名单加 `profile_id`；`min_n/max_n` 校验不变。
- `api_feedback_tuning_draft` 删去旧的 `_llm_settings → build_vision_llm` 直连路径，改：
  `llm_call, provider_info = ft.build_orchestrator_llm_call(project_root, profile_id=options.get("profile_id"))`。
- `llm_call is None` → 400 `feedback_tuning_provider_unavailable`（附安全 provider_info/reason），**不会**回退旧直连 provider；构造异常也 400；成功时把 `provider_info`（不含 Key）写入结果 `provider`（`_r896_tuning_sanitize` 继续脱敏），`applied=False/pending_confirmation=True` 保持；preview 仍 `llm_call=None`。
- 旧 FB-09 测试按 PF-06 新契约更新为注入 orchestrator builder（fake、不联网）：`tests/test_fix_fb09_backend_r896.py` 1 条 success 测试 + 1 条 no-provider 测试显式 builder；`tests/test_p1_fb09_e2e_r896.py` 两条 roundtrip 用 `_patch_orchestrator` fake builder，不再 monkeypatch `load_llm_settings`/`build_vision_llm`。测试断言的 pending/applied=False/no-write 等行为未放宽。
- 新测试 `test_pf06_feedback_draft_uses_orchestrator_profile_and_none_is_400`：真实 `mp.add_profile(... tasks="orchestrator")` → fake `mp.build_llm_callable` 记录 profile → `/api/feedback-tuning/draft` 200、`provider.profile_id=orch-test/status=ready`、fake client 被调用 1 次、Key 不回显；不存在/无资格 profile→400 provider_unavailable 且不多调模型。

## 3. PF-03 crash window（写盘即密文）

- 在 `api_settings_save` 组装好 `settings` 后、写 `.tmp` 前：若 `api_key` 非空，`from secret_store_r896 import protect_secret` → `protect_secret(key, account="llm_config")`。写盘的 `_disk_settings` 的 `api_key` 已是 `dpapi:v1:…`（Windows CurrentUser；非 Windows keyring fallback 同 secret_store 语义）。
- 若加密后端不可用：不写明文——日志只记异常类名，接口 400「安全存储不可用，未能加密保存 API Key；未写入配置」。
- 读取 `load_llm_settings/validate_llm_settings` 仍用同 account 解密；`llm._migrate_plaintext_llm_config_key` 的旧明文迁移和 `.bak`（旧迁移写 backup 时 `api_key=""`）未改、仍兼容；本路径不创建包含旧 Key 的 `.bak`。
- 新测试 `test_pf03_settings_save_writes_encrypted_key_from_first_disk_write`：为避免旧 server 在响应里触发读路径迁移“掩盖”明文窗口，测试 monkeypatch `llm._migrate_plaintext_llm_config_key` 为 no-op。POST `/api/settings` 后立即读 `llm_config.json`：无明文 marker；`looks_like_protected_secret` 为真；`unprotect_secret(..., account="llm_config")==secret`；`.tmp` 不存在或也无明文；GET `/api/settings` only 掩码且 `has_api_key/has_saved_key` 正确。红基线（临时把加密块关掉）该测试失败 → 恢复后通过。
- 已有 `test_gui.py::_disk_api_key` 辅助函数本就把 disk 值当密文解密，相关 34 文件回归通过。

## 4. 清除已保存 API Key 端点（UI2-09；lead 项“UI1-02”文字所指）

- 原审计 UI1-02 实为 `retention_days` 自动清理；本批按 lead 的明确括号要求实现 **UI2-09「清除已保存 API Key」**。未实现自动删除历史记录/上传文件（且 UI round2 已明确采用「保留天数如实说明 + 手动复制命令」边界）；如需要 retention API 请另派，避免混同“安全清凭据”与“删除用户数据”。
- 新路由（同一 handler）：
  - `POST /api/settings/clear_api_key`
  - `DELETE /api/settings/api_key`
- handler 行为：只读/只写 `configs/llm_config.json` 的 `api_key` → 置空（保留 provider/base_url/model/override_env 等全部字段）；文件不存在/已为空幂等 `cleared:false`；文件损坏→500 不覆盖；写用 `.json.tmp` 原子替换，写前 chmod 600（若可用）；响应仅 `ok/cleared/had_saved_key/settings`，**不回显 Key**。
- `api_settings_get` 与 save 返回的 settings 新增 `has_saved_key: bool`（现有 `has_api_key` 仍表示“实际生效”，可能是 env Key；`key_source` 仍保留）。清完后（无 env）`has_api_key=false, has_saved_key=false, api_key=""`；有 env 时 `has_api_key` 仍 true 且 `key_source=env`，不会误删/误报已保存。
- **不碰**模型档案/provider 各自 Key（档案已有 `PATCH /api/profiles/<id>` `{clear_key:true}`），不删其它数据，不 unset 环境变量。
- 新测试 `test_ui2_09_clear_saved_api_key_post_delete_safe_idempotent_and_reconfigurable`：API 保存 → disk 密文 → `POST clear` 200/cleared/had；响应与 GET 均无明文、`has_saved_key/has_api_key=false`、disk `api_key=""` 且 provider/model/base_url 保留；env Key 场景 `has_saved_key=false` 但 `has_api_key=true,key_source=env`，再次 clear 幂等 `cleared:false`；可再次保存新 Key，`DELETE` alias 清除成功、无 Key 回显。
- UI 需要接：设置页「清除已保存 Key」按钮（二次确认）→ 调上述端点 → 重新 `GET /api/settings` 用 `has_saved_key`/`has_api_key` 刷新 placeholder/状态；profile 已有按钮不动。UI 未改。

## 5. 测试与回归原始输出

- `tests/test_server_final_integrations_r896.py` 新 4 条：**4 passed in 4.22s**；红基线 **4 failed in 2.95s**（临时禁用接线，原始见 `p2_tests_server_final_integrations_r896.txt` 末尾）。
- 相关回归命令（34 文件，含新测试 + prior server P2 + GUI + PT04 + FB09 + pagination/stream 等）：**608 passed, 2 skipped in 95.85s, exit 0**，原始输出 `reports/fusion/qa/p2_tests_server_final_integrations_r896.txt`（UTF-8，未设 PYTHONIOENCODING）。
- `python -m py_compile app/server.py tests/test_server_final_integrations_r896.py ...` 通过；`git diff --check -- app/server.py ...` exit 0。
- 本轮修改（仅此）：`app/server.py`；`tests/test_server_final_integrations_r896.py`（新）；旧测试按新契约更新：`tests/test_prompt_presets_r868.py`（pipeline_wired false→true）、`tests/test_fix_fb09_backend_r896.py` / `tests/test_p1_fb09_e2e_r896.py`（注入 orchestrator builder）；`reports/fusion/qa/P2_SERVER_FINAL_INTEGRATIONS_r896.md`、`reports/fusion/qa/p2_tests_server_final_integrations_r896.txt`。未改 ui、未改其它 src、未 commit、未重启。

## 6. 残余 / 给其他 owner

1. **UI 待接**：PT-04 模板选择器（把选中 template_id 加进 `/api/analyze` form）与 pipeline_wired true 文案；PF-06 模型档案「统筹调度 AI」文案/真实消费（server 已接）；清除已保存 Key 按钮（新端点 + `has_saved_key`）。本线未改 ui/index.html。
2. **自动清理（原 UI1-02 retention）**：本轮未做；若需 `retention_days` 自动清理 API/启动任务，需单独任务（涉及删 reports/uploads/事件，不在本轮“清凭据”范围）。
3. **PF-06**：旧 FB-09 测试已按新契约更新；若想同时保留旧 llm_config 直连 fallback，需产品重新决策（本轮按 audit-feedback 要求 None→400 safe，未保留）。
4. **安全审计广播（audit-evidence）**：`/api/alerts` 原样读 alerts.jsonl 的篡改校验不在本批；已记录待接 `verify_alert_bindings`/`verify_evidence(alert_state_dir=...)`，本轮未动。
5. **PF-03**：`.bak` 旧明文迁移仍由 llm.py 既有逻辑处理；本批 API 保存路径不产 Key 备份。跨 Windows 用户 DPAPI 不可解是既定边界。
