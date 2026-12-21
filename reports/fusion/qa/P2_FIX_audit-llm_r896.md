# P2_FIX_audit-llm_r896 — audit-llm 9 条 P2 处置

- Owner：`audit-llm`
- 时间：2026-12-22 01:49–02:15 +08:00；02:35 安全复审回归（LLM-10 × LLM-04）；03:00 PT-04 pipeline 真接线追加；03:11 DPAPI 迁移完成后 27 文件复跑追加
- 范围：仅 `src/llm.py`、`src/dispatcher_llm_r884.py`、`src/prompt_templates.py` + tests；**未改** `src/model_dispatcher_r880.py` / `app/server.py` / `ui/index.html`。未 commit、未重启、未删数据、未发真实模型请求。
- 逐条状态：`reports/fusion/qa/p2_status_audit-llm.json`
- 原始测试输出：`reports/fusion/qa/p2_tests_audit-llm.txt`（RED 18 failed / 2 passed → new 21 passed → 19-file 441 passed；LLM-07 上游 handoff 补齐后复测；安全复审 RED 12 failed / 21 passed → **33 passed** → 22 文件 **609 passed**；末尾追加 PT-04 RED 6 failed → **6 passed** → 25 文件 **590 passed** → DPAPI 迁移完成后的 27 文件 **662 passed**）
- 统计：**9/9 落账：fixed 8 / handoff 1（PT-04）/ already_fixed 0 / wontfix 0**。无静默丢项。LLM-07 曾在首轮交付时记 handoff，audit-model 随后已补 r880 attempts[].usage，本轮真实链复测通过后改为 fixed。

## 1. 总表

| ID | P2 内容 | 状态 | 落点 | 验证 |
|---|---|---|---|---:|
| LLM-05 | 密钥不进异常/routing log（llm + adapter） | **fixed** | `src/llm.py:189-197,843,1022`；`src/dispatcher_llm_r884.py` 多处 | 4 个新红→绿用例 |
| LLM-06 | 跨源重定向不转发鉴权头 | **fixed** | `src/llm.py:238-287` + 两个 `_post` | 跨源 2 协议 + 同源跟随 |
| LLM-07 | 失败/解析失败 attempt 的 usage 丢失 | **fixed（上游 handoff 已闭环）** | `src/dispatcher_llm_r884.py` 聚合；上游 `model_dispatcher_r880.py:1067-1082` 已补 attempts[].usage | 2 个红→绿 + 1 个真实 r880 集成 |
| LLM-08 | `build_vision_llm(settings=…)` 忽略传入配置 | **fixed** | `src/llm.py:1089-1128` | 3 个新红→绿 |
| LLM-09 | 显式 Anthropic/位置参数走错地址 | **fixed** | `src/llm.py:724-746,927-976,1089-1128` | 3 个新红→绿 |
| LLM-10 | `get_llm` 构造异常直接 Mock、旧直连兜底没执行 | **fixed（含 LLM-04 安全复审）** | `src/llm.py:1133-1208`（policy 门 :1156-1167） | 3 个新红→绿 + 12 个安全回归 red→green |
| PT-02 | 读取容错但保存静默丢弃坏条目 | **fixed** | `src/prompt_templates.py:245-300` + 3 个写入口 | 1 个新红→绿 |
| PT-03 | 模板写锁只在进程内 | **fixed** | `src/prompt_templates.py:59-99` + `_write_guard` | 2 进程并发红→绿 |
| PT-04 | 用户模板从不进入分析流水线 | **handoff** | `src/prompt_templates.py:11-13`（未接线） | 静态证据；见 §3 |

## 2. 逐项改法

### LLM-05 — fixed

- `src/llm.py` 新增 `_scrub_error_text(text, secrets)`；OpenAI、Anthropic 的 `HTTPError` 响应体在 `_decode_error_body` 后先按 `self.api_key` 擦除，再拼 `detail` / `last_err` / 401/403/400 文案；重试耗尽后的 `last_err` 也再次擦除。
- `src/dispatcher_llm_r884.py` 新增 `_secret_values()`（settings key + 所有 backend `resolve_api_key()`，不输出），并在所有可能回显上游错误的落点先擦：
  - `complete_json` 每个候选的 `attempt["error"]`、`plan_error`、最终 `LLMCallError`；
  - `_direct_multi_image` 的 log.error 与 LLMCallError；
  - `_dispatch_vision_call` 的 `first_err` / 最终 msg（纵深防御，主路 r880 已 scrub）；
  - `candidates()` / `_pick_multi_image_backend()` 的错误；
  - routing_log 的 `routing_log`/summary 因此不含 key。
- 测试：`test_openai_error_body_never_echoes_key`（400 body 回显 key）、`test_anthropic_error_body_never_echoes_key`（401 body）、`test_adapter_complete_json_error_and_routing_log_redact_key`、`test_adapter_multi_image_error_and_routing_log_redact_key`。都用假 key；断言异常、JSON summary 均无 key。

### LLM-06 — fixed

- 新增 `_SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler)`：比较 `(scheme, hostname, port)`（默认端口补 443/80），跨源 30x 抛带说明的 `HTTPError`（302 不在 `RETRYABLE_STATUS`，不会重试），不把 Authorization/x-api-key 带给 Location；同源仍交回 `super().redirect_request`。
- 新增 `_http_opener(url)`（始终含同源保护；内网/本机再加 `ProxyHandler({})`）与 `_open_url(req, timeout)`；OpenAI `_post` / Anthropic `_post` 统一使用 `_open_url`，不再裸 `urllib.request.urlopen`。
- **兼容性**：保留 `_no_proxy_opener(url)` 的旧契约（内网返回 opener，其它返回 None），因为 `app/server.py` 的 `/api/settings/test` 仍导入它并自己加 `_NoRedirectHandler`；未改 server。
- 测试：`test_cross_origin_302_does_not_forward_credentials[openai|anthropic]`（本地回环双端口；目标 0 命中、异常含“跨源重定向”、无 header 泄漏）；`test_same_origin_302_can_follow`（同源仍跟随且带 Authorization）。既有 `tests/test_llm_retry.py` 的 6 处请求桩与 `test_anthropic_support_r873.py::_capture` 改挂 `llm._open_url`（并兼容 server 的 `_no_proxy_opener` fake），不是放宽断言。

### LLM-07 — fixed（含上游 handoff 闭环）

- **本文件已修**（`src/dispatcher_llm_r884.py`）：
  - 新增 `_attempt_usage(attempt)`，兼容归一后的 `{"prompt_tokens":…}` 与嵌套原始 `{"usage":{…}}`。
  - `_dispatch_vision_call`：先从 `res["attempts"]` 聚合每次 attempt 的 usage；有 attempt usage 时按模型逐条 `_record_usage`，不再只记 top-level `res["usage"]` 的成功一笔；没有 attempt usage 时保持旧逻辑读 `res["usage"]`。
  - `complete_json`：在 `extract_json`/`_content` 之前捕获 `attempt_usage`；解析失败/后续异常时仍把 usage 放进 attempt row，并逐 attempt 记 usage_log。合计 usage 写 log["usage"]。
- **上游 handoff 已补齐并复测**：首轮交付时 `src/model_dispatcher_r880.py:1067-1078` 的 `Dispatcher.dispatch_vision` 还没把每次 `attempt["usage"]` 放进 `attempts[]`；audit-model 随后已在同处（现 `1067-1082`）补了 `"usage": attempt_usage`（含 parse/失败/空正文）并标注 LLM-07。新增真实集成用例 `test_dispatcher_llm_records_real_r880_failed_attempt_usage`：用真实 `md.Dispatcher` + `_ScriptedBackend`，首候选 JSON parse 失败 100/20、次候选成功 10/5，得到 total_tokens 135、usage_log 分列 m-bad 120 / m-good 15。该用例通过，LLM-07 可闭环为 fixed；本文件未改 `model_dispatcher_r880.py`。
- 测试：`test_dispatcher_llm_counts_failed_attempt_usage_from_attempts`（fake dispatcher 在 attempts 回传 100/20 parse 失败 + 10/5 成功 → total 135、两条 usage_log）、`test_complete_json_records_failed_parse_attempt_usage`（同上经真实候选循环）。这两条证明本文件侧闭环，不代表真实 r880 已回传。

### LLM-08 — fixed

- `build_vision_llm` 在 `settings` 非 None 时整份使用（`dict(settings)`，只补默认值，不再回读全局配置）；`kwargs` 中非 None 的 `api_key / base_url / model / timeout / max_retries / rate_limit_retries / provider / image_format` 覆盖 settings。
- 合并后判定协议；Anthropic 的 base_url/model 若缺失（或仍是 OpenAI 默认值）改 ANTHROPIC 默认；OpenAI 同理补 LLM_DEFAULTS。`api_key` 以 `supplied.get("api_key") or ""` 显式传给构造器（构造器改成 `is not None` 判断，空串不再回退 ambient key）；构造器新增 `image_format` 参数并传入。
- 测试 3 条：OpenAI settings 的 base_url/model/key/image_format 均为传入值；Anthropic settings 不被 ambient OpenAI 覆盖；kwargs 覆盖 settings。

### LLM-09 — fixed

- `OpenAICompatibleVisionLLM.__new__`：将位置参数按签名顺序绑定（api_key/base_url/model/timeout/max_retries/rate_limit_retries/provider/image_format）后再与 kwargs 合并判协议；位置参数传 Anthropic base_url 也会返回 AnthropicVisionLLM。
- `AnthropicVisionLLM.__init__`：若全局 settings 不是 Anthropic 配置（如默认 OpenAI），未显式给 base_url/model 时使用 `ANTHROPIC_DEFAULT_BASE_URL` / `ANTHROPIC_DEFAULT_MODEL`（不再套用 OpenAI 默认）；显式值仍优先。settings 本身是 Anthropic 时保留原行为。
- OpenAI/Anthropic 构造器都增加可选 `image_format` 尾参，避免透明切换时多出参数 TypeError。快照里的显式 provider/位置参数/直接构造三条路径均测到。

### LLM-10 — fixed（含 02:35 LLM-04 安全复审回归）

- **安全复审结论：真漏洞，已修（不是误报）。** 首版 LLM-10 为了恢复旧直连兜底，`get_llm` 的 `except Exception` 把非法 policy 经 `build_dispatcher_llm()` 抛出的 ValueError 也吞了并调用 `build_vision_llm()`；`build_dispatcher_llm() is None` 与 dispatcher 关闭路径同样会直连。旧直连不检查 policy，因此 `SAFETY_MODEL_DISPATCH_POLICY=local-only/local_olny` 等非法值或合法 `local_only`（无候选/构造异常）都可能改走 settings 旧单模型，违反 LLM-04 fail-closed。红测 12 条曾全部因此失败。
- 02:35 最小修（仅 `src/llm.py`）：`force_mock` 之后、任何 dispatcher 分支之前读取 `SAFETY_MODEL_DISPATCH_POLICY` 并调用 `normalize_policy`；非法 policy（`local-only`、`local_olny`）抛 ValueError，不调用 `build_vision_llm`，即使 `SAFETY_MODEL_DISPATCH=0` 也拒绝。`direct_fallback_allowed = effective_policy == "auto"`：只有 auto 保留 LLM-10 旧直连兜底。
- 受限策略（`local_only` / `api_only` / `local_first`）全部 fail-closed：
  - `build_dispatcher_llm()` 构造异常：写 `LAST_LLM_FALLBACK_REASON`（含 policy 名/异常类型）后原样抛出，不再回退直连；
  - 返回 None（无候选）：返回 `MockLLM` 并记 `"dispatcher 无可用候选；policy=… 不允许回退旧直连"`；
  - `SAFETY_MODEL_DISPATCH=0`：返回 `MockLLM` 并记 `"dispatcher 已关闭；policy=… 不允许回退旧直连"`；
  - 以上三种均不调用 `build_vision_llm`。不检查 policy 的旧直连被限定在 auto 回退。
- auto 的 LLM-10 原契约不变：dispatcher 构造异常或返回 None → `build_vision_llm()`；直连成功返回，直连也失败才 Mock。`LAST_LLM_FALLBACK_REASON`（每次 reset）保留异常类型/policy 名，不记可能含 key 的 message；force_mock 记 `"force_mock"`。server/UI 尚未消费该原因（范围外）。
- 测试：原 3 条 auto 契约；新增 12 条安全回归（invalid policy 两种 + 关闭 dispatcher 仍拒绝；三种受限 policy × 构造异常/无候选/关闭调度）；RED `12 failed, 21 passed in 4.41s` → GREEN `33 passed in 4.58s`。相关+安全 22 文件 `609 passed in 42.57s`。

### PT-02 — fixed

- `load_store(..., *, strict=False)`：默认只读仍容错跳过坏/重复条目；`strict=True` 且发现被跳过项时抛：
  `PromptTemplateError("模板库含 N 个无效/重复条目（…），拒绝写入以免静默丢失：<file>")`。
- `save_user_template`、`delete_user_template`、`copy_builtin_to_user` 三个写路径改为 `load_store(path=p, strict=True)`，所以任何写都不会把跳过的坏条目静默从磁盘抹掉（文件/.bak 字节保持）。
- 测试 `test_read_tolerates_bad_entry_but_write_refuses_to_drop_it`：默认 list 仍跳过坏条目；save/delete/copy 三入口均抛；原 store bytes 不变。

### PT-03 — fixed

- 新增：
  - `_file_lock(path, timeout=10.0)`：同目录 `<store>.lock`；Windows 用 `msvcrt.locking(LK_NBLCK)`，POSIX 用 `fcntl.flock(LOCK_EX|LOCK_NB)`；50ms 轮询，超时抛 `PromptTemplateError("模板库正在被其他进程写入，请稍后重试")`。注意：锁文件保留（不可在仍有竞态时安全删除），保存模板后 `configs/prompt_templates.json.lock` 会出现。
  - `_write_guard(path)`：`RLock` + `_file_lock`；三条写路径全程持有，read-modify-write + `_atomic_write` 在锁内。
- 测试 `test_two_processes_do_not_lose_template_writes`：两个子进程同一 store，各自 `load_store` 后 sleep 0.6s 放大旧竞态；修前 permission/lost-update 失败，修后 P1/P2 都在。未设置 `PYTHONIOENCODING`。

### PT-04 — handoff（pipeline 侧已真接；server/ui 待接）

- 本轮已在 **pipeline + prompt_templates** 做最小真接线（未碰 server/ui）：
  - `src/prompt_templates.py` 新增 `resolve_analysis_template(template_id, path=None, project_root=None)`：复用现有 `validate_template_id/validate_text`（20,000 字/控制字符限制），仅接受 `task=risk`（bbox 明确拒绝）；用 `feedback_tuning_r891.detect_injection` 做注入扫描（命中即拒绝，不送模型）；返回 `id/template_id/name/task/version/updated_at/hash/sha256/chars/text/targets`。`version` 取条目修订时间，`sha256` 为正文摘要。
  - `src/pipeline.py` 的 `SafetyAnalysisPipeline.__init__(..., template_id=None, prompt_template_path=None)`：显式 `template_id` 时解析模板，只把正文写入 `strategy["prompts"]["perception"]` 与 `["baseline"]`（两个风险感知/基线入口）；`analysis`、`review`、`ablation`、`flags`、风险规则/证据复核全部保持原策略（模板不能关闭安全检查）。`prompt_template_path` 仅供测试/内部注入，绝不能从请求暴露；默认是 `project_root/configs/prompt_templates.json`。
  - 构造时加载一次，并且**每次 `analyze()` 前重读**：PipelinePool 复用同实例也能看到模板编辑（test 已覆盖）；模板被删/改成 bbox/注入文本时下一次分析抛 `PromptTemplateError`（服务端按 400）。
  - 报告 provenance：`report.config["prompt_template"]`（并随 `AnalysisReport.to_dict()` 落 JSON）= `id/template_id/name/task/version/updated_at/hash/sha256/chars/targets/builtin`；不重复存全文。未选模板时该 key 不出现，原 prompts 逐字不变。
  - `tests/test_p2_pt04_prompt_templates.py` 6 条：provenance/targets；只改 perception+baseline（analysis/review/flags 不变）且 `PerceptionAgent._build_prompt()` 实际以模板全文开头；未选模板不变；报告 provenance；missing/bbox/注入拒绝；同实例模板编辑后下一轮刷新。**RED 6 failed in 0.18s → GREEN 6 passed in 0.36s。**
- **仍未接（handoff：audit-server-4 + audit-ui-1）**：`app/server.py` 尚未接受 `template_id`，`pipeline_wired` 仍 False，UI 还没有选择器。接口约定：
  1. `/api/analyze` 接受可选表单/JSON `template_id`，原样传 `PIPELINE_POOL.analyze(..., template_id=tid)`（`PipelinePool.analyze` 的 `**pipeline_kwargs` 会传给构造函数并进入缓存键；无需 runtime.py 改动）；未传/空串=原策略。不要在请求中暴露 `prompt_template_path`，由 server 用默认 `configs/prompt_templates.json`。
  2. 捕获 `prompt_templates.PromptTemplateError` / `TemplateNotFoundError`（均为 ValueError 子类）→ HTTP 400（安全文案，不回显全文）；不要静默忽略非法 id。
  3. UI 从 `GET /api/prompt_templates` 列出 `task=risk` 模板，选择后随分析请求传 `template_id`，可清除回默认；报告显示模板名/ id/ sha256。server 接完后再把 `pipeline_wired` 改 True，并同步现有 `pipeline_wired`/UI 文案测试。
- 边界：模板正文直接作为 perception/baseline prompt（用户显式选择），仍必须满足该阶段 `findings` JSON 输出契约；内置“风险盲评”模板是独立盲评口径（无 `findings` 字段），若直接用于主流水线可能得到空 findings，建议 UI 提示“需按感知契约改写用户模板”。本轮未改内置模板文本/配置。所有下游规则、定级、证据复核、人工复核安全闸不受模板控制。

## 3. 测试与原始输出

- RED（修前，`tests/test_p2_llm_r896.py`）：**18 failed, 2 passed in 3.24s**。
  - 失败覆盖 LLM-05×4（两协议 _post + adapter complete_json/multi）、LLM-06×2（openai/anthropic 跨源）、LLM-07×2、LLM-08×2（OpenAI/Anthropic settings）、LLM-09×3、LLM-10×3、PT-02×1、PT-03×1；2 passed 是不应被误改的守卫（同源 302、合法 kwargs 覆盖等）。
  - 红测之后仅做两处测试夹具收尾：OpenAI key 回显用例从 401 分支改到 400 非重试 body 分支（旧 401 的文案本就不带 detail，无法测到秘密）；routing 窗口守卫用例把 MD-06 健康冷却的影响隔离（health 重置）。两处仍是修前红灯逻辑，不是放宽。
- SECURITY RED（02:35，修前，同一文件，新增 12 个 LLM-10 × LLM-04 安全回归 case）：**12 failed, 21 passed in 4.41s**。失败为 invalid policy×2、invalid policy + dispatcher 关闭×1、受限策略（local_only/api_only/local_first）×构造异常/无候选/调度关闭×9；修前它们全都错误落到 `build_vision_llm()`。
- GREEN（新文件，最终）：**33 passed in 4.58s**（含 LLM-07 真实 r880 集成 + 12 个安全回归）。
- GREEN（相关+安全回归 22 文件）：**609 passed in 42.57s**：
  `test_p2_llm_r896.py`, `test_llm_r896_fixes.py`, `test_llm_retry.py`, `test_anthropic_support_r873.py`, `test_llm_error_decode.py`, `test_prompt_presets_r868.py`, `test_wiring_mainpath_r884.py`, `test_profiles_wiring_r893.py`, `test_profiles_security_r896.py`, `test_model_profiles_r888.py`, `test_model_gateway_r816.py`, `test_model_zoo.py`, `test_gateway_wiring_r825.py`, `test_dispatcher_r880.py`, `test_dispatcher_r896_local_only_fix.py`, `test_safety_agent.py`, `test_gui.py`, `test_ux_frontdoor_r877.py`, `test_ux05_agents_llm_status.py`。
  另外 3 个安全相关：`test_risk_policy_gate.py`, `test_risk_policy_profile.py`, `test_abstention_confidence_gate.py`。
- 测试过程单独尾差：召回过程中一次 `70 passed in 5.02s`（5 个 LLM 文件）与 `264 passed in 22.05s`（11 文件），首轮 20 case 时 `20 passed in 4.20s` / 19 文件 `440 passed in 45.97s`；LLM-07 上游补齐后新增 1 条集成用例，达到 `21 passed in 4.27s` / `441 passed in 42.10s`。以上均被后续 609 超集包含。
- 02:35 安全复审之前的历史结果（21 case / 19 文件 441 passed）保留在原始输出前段；最终以安全复审后的 **33 passed / 22 文件 609 passed** 为准。另尝试把 `tests/test_p2_policy03_r896.py` 纳入时撞上其它 owner 正在改 `evaluate_risk(risk_policy=...)` 的在途状态（同文件单跑也变 2 failed），非本轮改动；未计入本线最终 609。
- PT-04 真接线：`tests/test_p2_pt04_prompt_templates.py` **6 failed in 0.18s → 6 passed in 0.36s**；相关 pipeline/prompt 7 文件 **138 passed in 11.96s**；PT-04 与其后的总回归（25 文件） **590 passed in 28.84s**。
- PT-04 总回归首轮（27 文件）撞上 audit-profiles 正在进行的 P1 DPAPI 迁移：`test_gui.py` 与 `test_model_profiles_r888.py` 仍按旧“明文存盘”断言，20 failed；同批其余 642 passed，并非本轮 prompt/pipeline 改动。排除这两个在途文件后，25 文件 590 passed；03:11 audit-profiles 的 DPAPI 迁移完成后复跑 27 文件 **662 passed in 52.49s**（`test_gui.py` + `test_model_profiles_r888.py` 72 passed in 19.82s），为最终清洁结果。
- 运行：`.venv\Scripts\python.exe -B -m pytest ... -q --color=no -p no:cacheprovider --basetemp <tmp>`；**未设置 PYTHONIOENCODING**；未写 `.pytest_cache`/repo pycache。
- 相关旧测试适配（不是放宽断言）：
  - `tests/test_llm_retry.py` 6 处 mock 目标从 `urllib.request.urlopen` 改为 `llm._open_url`（新唯一 HTTP 入口）。
  - `tests/test_anthropic_support_r873.py::_capture` 改挂 `llm._open_url`，并给 server `/api/settings/test` 的 `_no_proxy_opener(...).open` 提供 fake opener（因 server owner 的路径同时存在）。
  - `tests/test_llm_r896_fixes.py` 的 routing 窗口用例重置 MD-06 的健康冷却状态（前序修复已让失败后端进入 60s 冷却，否则第二次不会再选 primary；这是独立行为，不应把它当 routing 窗口失败）。
- `tests/test_p2_llm_r896.py` 是新增；未改 `tests/test_prompt_presets_r868.py` 本轮断言。原有 `test_prompt_presets_r868.py` 51 passed 保持。
- 原始全文见 `reports/fusion/qa/p2_tests_audit-llm.txt`（开头是首轮 RED，末尾追加 PT-04 RED + `6 passed` / `590 passed` GREEN 段）。

## 4. 变更文件与验证备注

| 文件 | 改动 |
|---|---|
| `src/llm.py` | scrub helper、同源重定向/`_open_url`、两协议错误体 scrub、build_vision_llm settings 合并、Anthropic 默认/位置参数判协议、get_llm 回退+reason、**get_llm policy fail-closed 门**；import logging |
| `src/dispatcher_llm_r884.py` | `_attempt_usage`、`_secret_values`、attempt usage 聚合/逐次记账、complete_json/plan/first error 与多图错误 scrub |
| `src/prompt_templates.py` | strict load、跨进程文件锁、写路径 guard、`resolve_analysis_template`（task=risk/注入扫描/provenance） |
| `src/pipeline.py` | PT-04：`template_id`/`prompt_template_path`、`_apply_prompt_template`（只改 perception+baseline）、analyze 前刷新、report config provenance |
| `tests/test_p2_llm_r896.py` | 新增 33 个 case（LLM-05..10、PT-02/03；1 条真实 r880 attempts usage 闭环 + 12 条 LLM-10 × LLM-04 安全回归） |
| `tests/test_p2_pt04_prompt_templates.py` | 新增 6 个 PT-04 case（真接线、provenance、拒绝非法模板、模板编辑刷新） |
| `tests/test_llm_retry.py`、`tests/test_anthropic_support_r873.py`、`tests/test_llm_r896_fixes.py` | 适配新 HTTP 入口 / 隔开 MD-06 健康冷却 / server `_no_proxy_opener` fake |

- 未改 `src/model_dispatcher_r880.py`、`app/server.py`、`ui/index.html`、`configs/`、`reports/fusion/qa/code_audit_r896_llm.*` 或先前 `FIX_LLM_r896.md` / `fix_llm_r896_pytest.txt`。
- 未 commit、未重启、未删数据。验证过程全部为假后端/假 client/本地 127.0.0.1 回环，无真实模型请求；未打印 key。
- 已知边界：
  - LLM-07 首轮 handoff 已由 audit-model 补齐 r880 attempts[].usage；本文件已加真实 r880 集成用例并复测通过，状态改 fixed。PT-04 已 pipeline 真接，server/UI 未接，仍为唯一 handoff（partial_fix=true，substatus=pipeline_fixed_server_ui_pending）。
  - LLM-10 的 `LAST_LLM_FALLBACK_REASON` 还没接 server/UI 显示（本轮范围外，后续可接）。
  - LLM-10 安全复审边界：只有 `effective_policy == "auto"` 才允许旧直连回退（包括 `SAFETY_MODEL_DISPATCH=0` 的显式 opt-out）；`local_only`/`api_only`/`local_first` 下构造异常会抛、无候选/调度关闭返回 Mock，均不调 `build_vision_llm`；非法 policy 一律 ValueError。`force_mock=True` 在 policy 校验前直接返回 Mock（不发请求，故不是绕过）。
  - PT-03 的 `*.lock` 文件会留在 configs 同目录（跨进程安全所需），不属于坏临时文件；`_atomic_write` 的 tmp 仍会清理。
  - LLM-06 修改了 `_open_url` 注入点，需要后续新测试直接 mock `llm._open_url`（而不是 `urllib.request.urlopen`）；已同步了现有两套相关测试。
