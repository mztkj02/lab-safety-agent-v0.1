# R3 源码逐行复审 · src-llm

- 审查员：r3-src-llm（独立只读）
- 基线：`31b872a`（branch `1221night`，HEAD；四个文件工作区 == HEAD 无改动）
- 范围：`src/llm.py`、`src/dispatcher_llm_r884.py`、`src/model_dispatcher_r880.py`、`src/model_roles.py`
- 方法：`read` 工具 offset/limit 逐行全读 + 调用链只读核对 + 独立离线探针（内存/系统临时目录，未改 `src/`、`app/`、`ui/`、`tests/`、`configs/`）
- 结论：**P0=0 / P1=0 / P2=5 / P3=6（共 11 条）**

## 0. 覆盖与指纹（审计时）

| 文件 | 行数 | SHA256(12) | 覆盖 |
|---|---:|---|---|
| `src/llm.py` | 1258 | `BF75C4CB5E9D` | 1–1258 全读，无跳段 |
| `src/dispatcher_llm_r884.py` | 1310 | `000F0FCDB9D7` | 1–1310 全读，无跳段 |
| `src/model_dispatcher_r880.py` | 1627 | `E54B40CEF9E9` | 1–1627 全读，无跳段 |
| `src/model_roles.py` | 1788 | `F80C5DBB52F8` | 1–1788 全读，无跳段 |

合计 **5983/5983 行**。`git hash-object` 四个文件均等于 `HEAD:<path>`。

基线测试（未改代码）：

```
.venv\Scripts\python.exe -m pytest -q tests\test_llm_retry.py tests\test_llm_error_decode.py ^
  tests\test_llm_r896_fixes.py tests\test_p2_llm_r896.py tests\test_dispatcher_r880.py ^
  tests\test_dispatcher_r896_local_only_fix.py tests\test_model_roles.py tests\test_wiring_mainpath_r884.py
=> 464 passed in 22.35s
```

探针：`reports/fusion/qa/reaudit3/probes/repro_r3_src_llm.py`
输出：`reports/fusion/qa/reaudit3/probes/repro_r3_src_llm.out.txt`
运行：`$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe reports\fusion\qa\reaudit3\probes\repro_r3_src_llm.py`
（探针内的 P1..P11 与本文 R3-LLM-01..11 一一对应；只写临时目录/内存。）

## 1. 结论总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---:|
| R3-LLM-01 | P2 | BUG / 可用性 | `complete_json` 文本调用被 `_tune_client` 压到 1 次尝试，400→去 `response_format` 的降级重试失效 | `src/dispatcher_llm_r884.py:811-819`；`src/model_dispatcher_r880.py:353-360`；`src/llm.py:873,911-916` | 确认（探针） |
| R3-LLM-02 | P2 | SECURITY | `validate_llm_settings` 接受远程 `http://` base_url：API Key 以明文 Authorization 发往公网端点 | `src/llm.py:69-123`（无 https/远程 http 校验）；`app/server.py:1428-1485` 的 `validate_llm_base_url` 也放行 | 确认（探针） |
| R3-LLM-03 | P2 | SECURITY | `model_roles` 角色 base_url 允许远程 `http://`：`review.secondary` 明文发送环境变量凭据与图片 | `src/model_roles.py:422-424`；`src/dispatcher_llm_r884.py:1073-1084`；`src/model_dispatcher_r880.py:1303-1353` | 确认（探针） |
| R3-LLM-04 | P2 | POLICY / 隐私 | `policy=local_first` + `model_policy=cheap` 时健康 `ok` 的云端排在 `unknown` 的本机前，首调即外发 | `src/model_dispatcher_r880.py:1039-1041`（对照 985-989, 861-866） | 确认（探针） |
| R3-LLM-11 | P2 | SECURITY | `build_backends_from_registry` 的 `kind=api` 远程 `http://` 不拒：调度器在 auto/api_only 明文发 Key 与图片 | `src/model_dispatcher_r880.py:1448-1467`；`:1348-1353`；对照 `:1003-1010` 只在 local_only 校验 host | 确认（探针） |
| R3-LLM-05 | P3 | BUG / 长期运行 | `_capture_client_usage` 每次多图调用再包一层 `client._post`，同线程同 client 约 997 层后 `RecursionError` | `src/dispatcher_llm_r884.py:414-433, 733-736` | 确认（探针） |
| R3-LLM-06 | P3 | DATA / 计费 | usage 只有 `total_tokens` 时被 `_norm_usage` 整体丢弃：`usage_log` 空、花费台账未记 | `src/dispatcher_llm_r884.py:382-411, 739-748` | 确认（探针） |
| R3-LLM-07 | P3 | BUG / 配置健壮性 | `llm_config.json` 是合法 JSON 但非对象（`[]`/`null`/字符串）→ `load_llm_settings` 抛未捕获 `AttributeError` | `src/llm.py:136-143, 69-71` | 确认（探针） |
| R3-LLM-08 | P3 | BUG / 可用性 | `_is_intranet_host` 不认 `::1` / `0.0.0.0` / `localhost.` → 本机端点走系统代理 | `src/llm.py:254-285, 311-320` | 确认（探针） |
| R3-LLM-09 | P3 | AUDIT | `_pick_image` 匹配不到 `source_image` 时静默回退 `paths[0]`：shadow 复核看错帧 | `src/dispatcher_llm_r884.py:1113-1125, 1209-1210` | 确认（探针） |
| R3-LLM-10 | P3 | BUG / 输入 | `validate_llm_settings` 用 `bool()` 解析 `override_env`：字符串 `"false"` 被当 `True` | `src/llm.py:99` | 确认（探针） |

---

## 2. 逐条详情

### R3-LLM-01 · P2 · BUG / 可用性 — `complete_json` 文本调用被 `_tune_client` 压到 1 次尝试，400 降级重试失效

**位置**：`src/dispatcher_llm_r884.py:811-819`（`complete_json` 非 Anthropic 分支 `client._post(..., response_format=True)`）；`src/model_dispatcher_r880.py:353-360`（`_tune_client` 设 `max_retries=0`、`rate_limit_retries=-1`）；`src/llm.py:873, 911-916`（`max_attempts` 公式、400 分支 `response_format=False; continue`）。

**触发**：启用可选文本 LLM（`strategy.agents.analysis.use_llm=true` 或 `review.use_llm=true`），候选为 OpenAI 兼容端点且不支持 `response_format: json_object`（返回 HTTP 400）。`DispatcherLLM.complete_json` 取 `backend.make_client()`（经 `_tune_client`），`max_attempts = max(0+1,2)+(-1) = 1`。`_post` 里 400 分支把 `response_format` 置 False 后 `continue`，但 `while attempt < 1` 已不成立，循环退出并抛 `RuntimeError("调用模型失败（已重试 1 次）：HTTP 400 ...")` → 记为该候选失败 → 下一个候选或 `LLMCallError` → `analysis_errors` / human_review。

**影响**：视觉路径 `OpenAICompatBackend.invoke` 显式传 `response_format=False`，不受影响；**只有 `complete_json` 文本路径**（analysis/review 文本、self_evolution 等）会「一次 400 就整候选失败」。`llm.py` 的 400 降级是明确设计（`tests/test_llm_retry.py:8` 也钉了），但经调度器调用的文本 client 永远走不到降级分支。默认策略 `analysis.use_llm=false`、`review.use_llm=false`，属 opt-in 路径，故 P2。

**复现**（探针 P1）：用 `_open_url` 假实现，凡 payload 含 `response_format` 就抛 HTTP 400、否则返回合法 `choices`。
```
dispatcher_complete_json_calls(response_format present per HTTP): [True]
dispatcher_complete_json_error: LLMCallError: 文本模型调用失败（task=complete_json；1 个候选均失败；fallback=human_review）；首错：RuntimeError: 调用模型失败（已重试 1 次）：HTTP 400: {"error":"response_format not supported"}
control_untuned_calls: [True, False]     # 未经 _tune_client 的同一个客户端类，降级成功
dispatcher_succeeded: False
```

**最小修法**：任选其一并加回归：
(a) `complete_json` 捕获带 `HTTP 400` 的 `RuntimeError` 后显式去掉 `response_format` 再 `_post` 一次；
(b) `llm._post` 的 400 降级分支不消耗 attempt（该分支 `continue` 前 `attempt -= 1`，仅 response_format 从 True→False 时）；
(c) `_tune_client` 对文本调用保留 2 次尝试（不推荐：会让 429 也原地重试）。
测试：假 `_open_url` 对含 `response_format` 的请求返回 400、无则 200，断言 `DispatcherLLM.complete_json` 成功且 HTTP 次数为 2。

---

### R3-LLM-02 · P2 · SECURITY — `validate_llm_settings` 接受远程 `http://` base_url，API Key 明文发公网

**位置**：`src/llm.py:69-123`（`validate_llm_settings` 只做 `urlparse` 的 scheme ∈ {http,https} 检查，没有远程 http 拒绝；`base_url` 原样返回）；对照 `app/server.py:1428-1485` 的 `validate_llm_base_url` 只拦私网/回环，**远程 http 同样放行**；`src/llm.py:877-886` 的 `Authorization: Bearer <api_key>` 走 `_open_url` 明文 http。

**触发**：在「模型设置」保存或 `/api/settings/test` 提交 `base_url=http://api.example.com/v1` + API Key（或环境变量 Key），`validate_llm_settings` 通过、`validate_llm_base_url` 通过 → 之后 `_post` 向该 http 地址发 `Authorization: Bearer` 与图片 base64。与 `model_profiles_r888.validate_base_url:264-265`、`model_gateway._is_insecure_remote_url` 的「远程 http 一律拒（会明文发送 API Key 与图片）」口径不一致。

**影响**：API Key 与图片在链路上明文传输（同网段可嗅探/中间人可读）。`validate_llm_settings` 是 GUI 保存、连接测试、环境变量覆盖、`build_vision_llm` 的公共入口；`model_profiles` 那条路已经拒绝远程 http，主设置这条漏了。

**复现**（探针 P10）：
```
validate_llm_settings base_url accepted: http://api.example.com/v1
server.validate_llm_base_url accepted: http://api.example.com/v1
```

**最小修法**：在 `validate_llm_settings`（及 `server.validate_llm_base_url`）加与 `model_profiles._is_insecure_remote_url` 同款判断：`scheme == "http"` 且 host 非回环/非本机 → `ValueError("远程 http 会明文发送 API Key 与图片；请改用 https://")`；本机/内网显式放行的既有开关（`SAFETY_ALLOW_PRIVATE_LLM` 等）保持不变。测试：`http://api.example.com/v1` 拒绝，`http://127.0.0.1:11434/v1`（既有开关下）仍可。

---

### R3-LLM-03 · P2 · SECURITY — `model_roles` 角色 base_url 允许远程 `http://`，`review.secondary` 明文发凭据/图片

**位置**：`src/model_roles.py:422-424`（`_base_url_field` 只校验 `parts.scheme.lower() in ("http","https")`，无远程 http 拒绝）；`src/dispatcher_llm_r884.py:1073-1084`（`_get_backend` 把 `credential_ref` 解析出的 key 交给 `backend_from_llm_settings`）；`src/model_dispatcher_r880.py:1303-1353`（`backend_from_llm_settings` 无 http 校验）。

**触发**：`strategy.agents.roles` 中 `review.secondary` enabled，`base_url="http://api.review.example.com/v1"`（非 loopback），`credential_ref` 指向已设置的环境变量。`load_role_config` 校验通过（`enabled=True, errors=[]`）→ `build_model_role_runtime` → `SecondaryReviewRuntime._get_backend()` → `OpenAICompatBackend(base_url=http://..., api_key=...)`；第一次 `review()` 的 `call_vision` → `client._post` → urllib 以 http 明文发送 `Authorization: Bearer <key>` + base64 图片。

**影响**：环境变量里的 API Key 与待复核图片明文过网。`model_profiles` 对档案远程 http 已拒绝（`validate_base_url:264-265`），`model_gateway.add_user_model` 也拒；新接的 role 配置路径漏了同样的门。opt-in（默认无 `agents.roles`），但属于凭据外泄面。

**复现**（探针 P5）：
```
enabled: True errors: []
base_url accepted: http://api.review.example.com/v1
runtime backend: OpenAICompatBackend base_url: http://api.review.example.com/v1 key_configured: True
```

**最小修法**：`model_roles._base_url_field` 对 `scheme=="http"` 且 host 非 `localhost/127.0.0.1/::1` 报 `insecure_remote_base_url` 错误（`_normalize_entry` 会 fail-closed 成 disabled）；或在 `dispatcher_llm_r884.SecondaryReviewRuntime._get_backend` 构造前复用 `model_profiles.validate_base_url`。加测试：远程 http → `registry.errors` 非空 / `build_model_role_runtime` 抛 `ModelRoleConfigError`。

---

### R3-LLM-04 · P2 · POLICY / 隐私 — `local_first` + `model_policy=cheap`：健康 ok 的云端排在 unknown 的本机前

**位置**：`src/model_dispatcher_r880.py:1039-1041`（cheap 的排序键 `(health_rank, cost_rank, tier, order)`，`tier` 被排到最后）；对照 `:985-989` 的 `_tier`、`:861-866` 的 `_POLICY_HINTS["local_first"]`（“先试本机模型（省钱、不出网），不行再退到云端 API”）。

**触发**：`Dispatcher(policy="local_first", model_policy="cheap")`，候选含本机后端（`health="unknown"`，如默认的 LocalBackend/本地 settings）与云端 api 后端（`health="ok"`，例如 registry `last_health.status="ok"`）。`health_rank` 0<1 先决，`tier` 只在后面比 → cloud 被选中。
（`tests/test_p2_audit_model_r896.py:552-620` 只覆盖 `local_only`+cheap 与 `local_first`+quality，**没有** `local_first`+cheap。）

**影响**：用户同时选 `local_first`（隐私策略）和 `cheap`（偏好）时，首调就把图片发到云端，即使本机可用，违背 local_first 的“不出网”承诺；策略提示与真实顺序相反。

**复现**（探针 P8）：
```
selected order: ['cloud', 'local']
local.health: unknown cloud.health: ok
auto-preference order: ['local', 'cloud']     # 同后端、model_policy=auto
```

**最小修法**：cheap 的排序键改为 `(tier, health_rank, cost_rank, order)`（`tier` 仅在 `auto` 下恒 0，不影响既有 cheap 语义），或对 `local_first` 明确禁止 cheap 跨层重排；同步 `_POLICY_HINTS`。加测试：上述后端组合 local_first+cheap 仍 local 在前。

---

### R3-LLM-11 · P2 · SECURITY — `build_backends_from_registry` 的 `kind=api` 远程 `http://` 不拒，auto/api_only 明文发 Key 与图片

**位置**：`src/model_dispatcher_r880.py:1448-1467`（`kind == "api"` 分支直接以 `baseURL` 造 `AnthropicBackend`/`OpenAICompatBackend`，无 scheme/host 校验）；`:1348-1353`（`backend_from_llm_settings` 同样直接造 OpenAICompatBackend）；对照 `:1003-1010` 的 host 校验只在 `local_only` 分支生效。

**触发**：`configs/model_registry.json` 里已有（或手工写入）一条 `{"kind":"api","baseURL":"http://api.example.com/v1","apiKeyEnv":"R3KEY","model":"m","capabilities":["vision"],"enabled":true}`，环境变量 `R3KEY` 有值。`build_backends_from_registry(..., policy="auto"|"api_only")` 会把它构造成 `OpenAICompatBackend` 且 `key_configured()==True`；`Dispatcher.candidates()` 在 auto/api_only 下选中 → `call_vision` → urllib http 明文发 `Authorization: Bearer` + 图片。`model_gateway.add_user_model` 已拒绝新增远程 http，但**历史 registry 条目**（R896-PF-02 交接文档 `FIX_PROFILES_r896.md:77` 明确点名要 dispatcher 兜底）没有在 dispatcher 侧被拦。

**影响**：与 R3-LLM-02/03 同一类：API Key 与图片明文过网。`auto`/`api_only` 是默认策略，且 `local_only` 的 host 检查在这里不生效（该分支不拒远程 http，只是 `kind=api` 不被 local_only 选中）。已有真实 registry 条目可能中招。

**复现**（探针 P11）：
```
built: [('httpapi', 'OpenAICompatBackend', 'http://api.example.com/v1', True)]
skipped: []
candidates auto: ['httpapi']
```

**最小修法**：把远程 http 策略抽成共享 helper（`model_profiles.validate_base_url` 同款），在 `build_backends_from_registry` 的 `kind=api`（及 `local_endpoint` 的 baseURL）和 `backend_from_llm_settings` 构造前统一校验；远程 http 直接 skip 并在 `notes["skipped"]` 写原因（`local_endpoint` 若 baseURL 非本机也 skip）。与 R3-LLM-02/03 一起修，测试：远程 http registry 条目 → 不在 `backends`/`candidates`；https 仍可用。

---

### R3-LLM-05 · P3 · BUG / 长期运行 — `_capture_client_usage` 每次多图调用再包一层 `_post`，约 997 层后 `RecursionError`

**位置**：`src/dispatcher_llm_r884.py:414-433`（每次调用都 `post = client._post` 再 `client._post = _wrapped`，无“已包”标记）；调用点 `:733-736`（每次多图直连都调 `_capture_client_usage(client, usage_sink)`）。

**触发**：同一线程反复使用同一 backend 的缓存 client 做多图直连（`len(paths)>1`）。`VisionBackend` 的 client 是线程局部缓存（`model_dispatcher_r880.py:437-444`），`PipelinePool` 会复用 pipeline/llm；每次 `_direct_multi_image` 都再套一层。包装层递归调用旧 `_post`，每层多 2 个栈帧。

**影响**：约 997 次多图直连后，该 client 的**任何** `_post`（含之后的单图 dispatch）都抛 `RecursionError` → 被 `_direct_multi_image` 折成 `LLMCallError` → human_review；每层闭包还持有旧 sink，逐次泄漏。默认 `app.run(threaded=True)` 每请求新线程时不累积；但批量脚本、固定线程池、复用同线程的 WSGI 部署会中。故 P3。

**复现**（探针 P2）：对同一个假 client 循环 `_capture_client_usage(c, {}); c._post()` → `wraps_before_failure: 997 error: RecursionError`。

**最小修法**：只包一次。在 client 上放 `_r884_usage_sink` 属性，首次包 `_wrapped` 时让它读 `client._r884_usage_sink`（每次调用只改 sink 引用），或 `if getattr(client, "_r884_usage_wrapped", False): return`。加测试：连续调用 2000 次不增层、不 `RecursionError`。

---

### R3-LLM-06 · P3 · DATA / 计费 — usage 只有 `total_tokens` 时被整体丢弃，花费台账漏记

**位置**：`src/dispatcher_llm_r884.py:382-401`（`if prompt is None and completion is None: return {}`；`if p == 0 and c == 0: return {}`）；`:404-411`（`_attempt_usage` 两次 `_norm_usage` 仍为 `{}`）；`:739-748`（usage 为空则不 `_record_usage`）。

**触发**：OpenAI 兼容网关只回 `usage: {"total_tokens": 100}`（无 `prompt_tokens`/`completion_tokens`），或 Anthropic 只给 total。`_usage_from_raw` 得 `{"total_tokens":100}` → `_norm_usage` 因 prompt/completion 均 None 返回 `{}` → `_attempt_usage` 仍 `{}` → `usage_rows` 空 → 不写 `routing_log["usage"]`，`usage_log=[]`。

**影响**：调用已计费但 `routing_summary()["usage"]` 全 0、`calls_with_usage=0`；server 的 `_r893_attach_online_cost` 看到无记录 → `est_cost_usd=null`，记成“没有 token usage”，花费台账/预算记账缺失（不是记为 0）。

**复现**（探针 P3）：
```
_norm_usage({total_tokens: 100}): {}
_attempt_usage({usage:{total_tokens:100}}): {}
routing usage: {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0, 'calls_with_usage': 0, 'calls': 1} usage_log: []
```

**最小修法**：`_norm_usage` 在 prompt/completion 都为 None 时若 `total_tokens` 为正数，返回 `{"prompt_tokens":0,"completion_tokens":0,"total_tokens":t}`（并保留 `p==0 and c==0` 的早退只在 total 也为 0 时）；`_attempt_usage` 也直接接受 total-only。加测试。

---

### R3-LLM-07 · P3 · BUG / 配置健壮性 — 合法 JSON 但非对象的 `llm_config.json` 让 `load_llm_settings` 抛未捕获 `AttributeError`

**位置**：`src/llm.py:136-143`（`json.loads` 后 `validate_llm_settings(raw_payload)`，`except` 只捕 `(OSError, ValueError, TypeError)`）；`:69-71`（`data.get(key)`）。

**触发**：`configs/llm_config.json` 内容是合法 JSON 但不是对象：`[]`、`null`、`"abc"`、`123`（手工编辑/写坏/旧工具写错）。`json.loads` 成功 → `validate_llm_settings` 调 `data.get` → `AttributeError`，不在 except 三元组内 → `load_llm_settings` 直接抛。同文件的 JSON 语法错误本有兜底（`except` 回默认），此形态没有。

**影响**：`_llm_settings()` / `describe_backend()` / `get_llm()` 等调用者全崩：`GET /api/settings` 500、pipeline 构造失败。一个本应回默认/报可读错误的配置损坏变成未捕获异常。

**复现**（探针 P7，临时 `project_root`）：
```
'[]': RAISED AttributeError: 'list' object has no attribute 'get'
'null': RAISED AttributeError: 'NoneType' object has no attribute 'get'
'"abc"': RAISED AttributeError: 'str' object has no attribute 'get'
```

**最小修法**：`validate_llm_settings` 入口加 `if not isinstance(data, dict): raise ValueError("模型设置必须是 JSON 对象")`（`load_llm_settings` 的 `except ValueError` 会兜住），或在 `load_llm_settings` 的 except 元组加 `AttributeError`。加测试：非对象 JSON → 回默认、不抛。

---

### R3-LLM-08 · P3 · BUG / 可用性 — `_is_intranet_host` 不认 `::1` / `0.0.0.0` / `localhost.`，本机端点走系统代理

**位置**：`src/llm.py:254-285`（只认 `localhost`、`10.`、`192.168.`、`127.`、`172.16-31.`、`SAFETY_LLM_DIRECT_HOSTS`）；`:311-320`（`_http_opener` 依其决定是否加 `ProxyHandler({})`）。

**触发**：模型 base_url 为 `http://[::1]:11434/v1`（或 `http://0.0.0.0:11434/v1`、`http://localhost.:11434/v1`），且系统/环境配了 `HTTP(S)_PROXY`。`urlparse(...).hostname` 得 `::1` → `_is_intranet_host` False → 不加 `ProxyHandler({})` → urllib 默认代理走系统代理。

**影响**：本机 IPv6/未指定地址端点被送进代理：连接失败（或把 Authorization 交给系统代理）。而 `model_dispatcher_r880._is_local_url` 与 gateway 都把 `::1`/`0.0.0.0` 判本机，`local_only` 会选中它 → 策略允许但请求实际走代理。可用性 bug（并可能向代理泄露请求头）。

**复现**（探针 P4）：
```
'127.0.0.1': True
'localhost': True
'::1': False
'0.0.0.0': False
'localhost.': False
```

**最小修法**：与 `model_dispatcher_r880._is_local_url` 同口径：`host = host.lower().strip("[]").rstrip(".")`；`ipaddress.ip_address(host)` 判 `is_loopback or is_unspecified`（`::1`、`0.0.0.0` 即 True）；其余保留前缀逻辑。加测试。

---

### R3-LLM-09 · P3 · AUDIT — `_pick_image` 匹配不到 `source_image` 时静默回退 `paths[0]`，shadow 复核看错帧

**位置**：`src/dispatcher_llm_r884.py:1113-1125`（`_pick_image` 最后 `return paths[0]`）；`:1209-1210`（`review` 用其返回值；只有返回 `None`/不存在才 `skipped="no_image"`）。

**触发**：`triggered` 里某个 finding 的 `source_image` 是空串（部分规则/合成 finding 无该字段），或文件名不在 `image_paths`（帧已清理/改名/是裁剪图），而 `image_paths` 有多帧（视频）。`_pick_image` 先按名字找，找不到就返回 `paths[0]`。

**影响**：把第一帧当证据去问“该 finding 是否成立”；`evaluate_second_opinion` 的回答被写进 `report.config.model_roles` 的 shadow evaluation，产生看似针对该 finding、实则针对错图的 reject/uncertain 结论。`applied=False` 不改 findings，但审计结论误导人审。

**复现**（探针 P6）：`source_image="missing_frame.jpg"`，`image_paths=[a.jpg, b.jpg]` → `picked: a.jpg`。

**最小修法**：若 `triggered` 中有任何非空 `source_image` 且全匹配不到 → 返回 `None`（review 走 no_image 跳过）；只有所有 `source_image` 都为空时才考虑 `paths[0]`（或也跳过）。加测试：多帧 + 不匹配 → `no_image`。

---

### R3-LLM-10 · P3 · BUG / 输入 — `validate_llm_settings` 用 `bool()` 解析 `override_env`：字符串 `"false"` 被当 `True`

**位置**：`src/llm.py:99`：`settings["override_env"] = bool(data.get("override_env", False))`。

**触发**：JSON 请求体/表单/第三方客户端传 `"override_env": "false"`（或 `"0"`）。`bool("false") is True` → `load_llm_settings:147` 的 `if not saved.get("override_env")` 分支被跳过 → 不再用 `SAFETY_LLM_*` 环境变量覆盖，改用保存的 config（可能旧 key/base_url/model）。

**影响**：本意让环境变量生效的提交，反而把 config 的（旧）配置盖到环境变量上；与 `model_gateway` 已修的同款 `bool("false")`（R2-SM-11）口径不一致。GUI 正常发布尔时不受影响；仅手写/第三方客户端字符串布尔。

**复现**（探针 P9）：
```
override_env='false' -> True
```

**最小修法**：严格布尔解析（复用 `model_profiles._as_bool`：`True/False`、0/1、`"true"/"false"` 白名单，其余 `ValueError`）。加测试：`"false"` → False、非法值 → 400。

---

## 3. 与 R2 的关系（已记录，不重报）

- R2 的 `src-llm` 报告因限流未产出（`R2_CLOSURE_r896.md:11-13`），故本轮补读；`reaudit2_src-models.md` 只提到 `llm.py` / `dispatcher_llm_r884.py` / `model_dispatcher_r880.py` 的少量片段，无结论。`model_roles.py` 在 R2 的 `src-models` 已全读，其发现仍适用、不重报。
- **R2-SM-06 / R2-SM-07（model_roles `CallBudget`）仍在**（`R2_CLOSURE` 未列修复）：半开探测被报 `circuit_open`（`begin_call` 先置 `circuit_open=False` 再按 `_half_open_probe and _in_flight>0` 拒）；`max_total_failures` 跳闸后 `reset_circuit()` 不清 `total_failures`、下一次失败立即重开。本轮只确认仍存在，**不计新条目**。
- R2-SM-01（gateway `route(policy="local_only")` 只信 kind）与 dispatcher 的 `candidates()` local_only host 检查是两处；未重复。R2-EXP-07（temperature 报告口径）涉及 `llm.py:1049-1053`，未重复。R2-SM-11（`enabled="false"`）是 `model_gateway.add_user_model`，本轮 R3-LLM-10 是同型问题的新位置（`llm.py:99 override_env`）。
- R896-PF-02（远程 http）当时只修了 `model_profiles` / `model_gateway`；`FIX_PROFILES_r896.md:77` 的交接明确把「历史 registry 远程 http」留给 dispatcher 兜底。本轮实测 dispatcher 仍未拒（R3-LLM-11），`llm.validate_llm_settings` 与 `model_roles` 两条入口也仍放行（R3-LLM-02/03）。属同一策略缺口在三个新入口的残留，不是 R2 已记录项的重报。
- R2 未修 P2/P3 名单（`R2_CLOSURE §4`）不在本报告范围，未复核。

## 4. 未计数观察（真实但影响小/已钉口径，供 lead 取舍）

1. **`calls_with_usage` 按 attempt 计**：一次降级成功（2 attempts 均有 usage）时 `usage_log` 2 条、`calls_with_usage=2` 而 `calls=1`；server `_r893_attach_online_cost` 的 `calls_without_usage = max(0, calls - len(records))` 被夹成 0。`tests/test_p2_audit_model_r896.py:513` 已断言 `calls_with_usage==2`，属被测试钉住的口径，只记录。
2. **Anthropic 缓存 token 未计**：`_norm_usage` 只取 input/output，不含 `cache_read_input_tokens`/`cache_creation_input_tokens`；成本可能低估（若 provider 回这些字段）。
3. **`LocalBackend.probe`**（`model_dispatcher_r880.py:1502` 附近）用 `urllib.request.urlopen` 而非 `_http_opener`，有系统代理时本机探活可能失败；只在 `include_discovered_local` 路径被调用，影响小。
4. **Anthropic 图片 MIME 默认**：`_anthropic_image_payload` 对未知扩展名 `or "image/jpeg"`，若文件实际是 BMP/扩展名错配，会带错 `media_type` 发 Anthropic → 400；正常 jpg/png/webp/gif 路径不受影响。
5. **`_tune_client` 固定 timeout**：client 线程局部缓存后，运行期改 `SAFETY_LLM_TIMEOUT` 不会更新已缓存 client 的 timeout。
6. **`LAST_LLM_FALLBACK_REASON`**（`llm.py:1180` 起）是进程级全局、无生产消费者；并发 `get_llm()` 可互相覆盖该字符串（只影响调试信息）。

---

*本轮未修改任何生产代码；只新增本报告与 `probes/repro_r3_src_llm.py` / `.out.txt`。*
