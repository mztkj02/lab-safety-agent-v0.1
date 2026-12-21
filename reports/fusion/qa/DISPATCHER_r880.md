# 统一模型调度器 r880：把「路由预览」变成「真派活 + 失败降级 + 记录」

> 模块：`src/model_dispatcher_r880.py`（1314 行）· 单测：`tests/test_dispatcher_r880.py`（47 passed，~5s，全部假后端、零网络）
> 真调证据：`reports/fusion/qa/dispatcher_r880_smoke.json`（本机 Ollama + 智谱 API 各真调）· pytest 输出：`reports/fusion/qa/dispatcher_r880_pytest.txt`
> 边界：**只新增这 3 类文件**，未改 `app/server.py`、`ui/index.html`、`src/llm.py`、`src/model_gateway.py`，未 commit。

## 0. 结论（先看这 5 行）

1. **调度器通了**：`Dispatcher.dispatch_vision()` 按策略逐个真调后端，成功即返回；失败（429/timeout/http/network/empty/parse）换下一个候选；全失败返回 `ok=False, fallback="human_review"`，**不抛异常、不静默丢**。`routing_log` 逐次留痕，可 append 到 prev_hash→hash 的 JSONL 台账。
2. **单测 47 passed**（0 failed；~5s；`tests/test_dispatcher_r880.py`）。
3. **真调通了**：以 `OpenAICompatBackend` 调智谱 `glm-4v-flash`（项目 .env 现役 key，OpenAI 兼容协议）成功——纯文本 0.85s / JSON 模式 1.51s / 317 tokens；`LocalBackend` 调本机 Ollama `qwen2.5vl:3b` 成功（冷启 7.1s，热 0.05–0.08s）；真实降级演练：第 1 个候选连接被拒（`error_kind=network`，2.04s）→ 第 2 个本机模型接管成功，`fallback_used=True`。**CommandCode DS latest 未真调**：`COMMANDCODE_API_KEY` 在进程环境与 `.dsh/.credentials.yaml` 里都没有（r878 也报同一缺口），不造假。
4. **只配 1 个 API / 1 个视觉模型，照样叫调度**：单模型时候选=1、预算=1；成功就是 `attempts=1 / fallback_used=False`；429 就是 `attempts=[{error_kind:"rate_limit"}] → human_review`。调度 = 选路 + 预算 + 超时边界 + 失败分类 + 人审兜底 + 留痕，不是"多模型投票"。见 §5。
5. **接线进展**：`src/dispatcher_llm_r884.py`（r884，另一成员）已把 `DispatcherLLM(BaseLLM)` 接进 `llm.py` 的默认入口（`SAFETY_MODEL_DISPATCH=0` 可回退）；本报告写作时用**真实配置**跑通端到端：`build_dispatcher_llm()` → 候选 `['settings_llm']`（glm-4v-flash，**当前生产就是单模型**）→ `analyze_image` 1.18s 成功，`attempts_total=1, fallback_used=False`（`dispatcher_r880_r884_e2e.json`）。`server.py` / `ui/index.html` 仍未改（按分工留给下一步）；r881 说的「失败被吞成 0 findings→0 事件」要在 server 侧把 `LLMCallError` 转成人审才算真正闭环，见 §8。

---

## 1. 缺口回顾：route() 只是「预览」

| | `model_gateway.route()`（r816） | `model_dispatcher_r880`（本模块） |
|---|---|---|
| 回答的问题 | 「**如果**要调，候选顺序是什么、为什么」 | 「**现在**真调谁、成了没、失败换谁、全败怎么办」 |
| 网络 | 不发请求（只读 `last_health` 快照） | 真发 `call_vision`（可注入 mock） |
| 失败 | 无失败概念 | 8 类 `error_kind` + 换候选 + 人审兜底 |
| 留痕 | 返回 reasons 列表 | `routing_log` + 哈希链 JSONL 台账 |
| 单模型 | 能排 1 个候选 | 候选=1 照跑；失败转人审（有单测 + demo） |
| 谁在用 | 仅 `/api/gateway_status` 预览（r881 审计） | 仅 tests（**待 r884/接线**） |

`flow_integration/flow_fallback_r839.py` 验证过 fallback，但那是集成脚本里的本地逻辑，没进主链——本模块把它变成 `src/` 里可 import、可单测、可被 server 调用的执行层。

## 2. 架构（三层）

```
                 ┌────────────────────────── Dispatcher ──────────────────────────┐
 task, image ──► │ 1) candidates(): policy 过滤 → 排序(策略层级>健康>成本>注册顺序) → 预算 min(N, max_attempts)
 prompt          │ 2) for backend in 预算内: backend.call_vision()  ──► ok? 返回
                 │ 3) 全失败 → {ok:False, fallback:"human_review", reason, attempts}
                 │ 4) routing_log（每步）→ 可选 append_ledger(hash 链 JSONL)
                 └───────────────┬───────────────────────────┬────────────────────┘
                                 │                           │
                 ┌───────────────▼───────────────┐  ┌────────▼──────────────┐
                 │ VisionBackend（统一 call_vision）│  │ Ledger                │
                 │ · OpenAICompatBackend          │  │ prev_hash → hash      │
                 │ · AnthropicBackend             │  │ verify_ledger() 复算  │
                 │ · LocalBackend (Ollama)        │  └───────────────────────┘
                 └───────────────┬───────────────┘
                                 │ 复用 src/llm.py
             OpenAICompatibleVisionLLM / AnthropicVisionLLM（鉴权、代理绕行、错误解码）
```

- `VisionBackend.call_vision(image, prompt, max_tokens=None, expect_json=False)` 是**唯一**对外调用口：永远返回 dict、`latency_s` 含 HTTP 往返 + 解析、`error_kind` 归类、`usage` 归一。
- `image` 接受 **路径（str/Path）或 bytes**（bytes 落临时文件、结束即删）。
- 后端可注入：`Dispatcher` 的 `backends` 是 `VisionBackend` 列表；测试用 `_ScriptedBackend` 回放；生产用三个真后端。
- **不落判定**：不写 findings、不动阈值，风险判定仍归 pipeline / rules / 人审。

## 3. 三类后端 & 错误分类

| 后端 | 协议 | 构造要点 | 真调状态 |
|---|---|---|---|
| `OpenAICompatBackend` | OpenAI `/chat/completions`：OpenAI / 智谱 / Kimi / CommandCode / Ollama… | `name, model, base_url, api_key|api_key_env, timeout, max_tokens, reasoning_effort, image_format` | ✅ 智谱 glm-4v-flash 真调通 |
| `AnthropicBackend` | Anthropic Messages（`AnthropicVisionLLM`，`x-api-key`） | 同上；`base_url` 默认 `https://api.anthropic.com/v1` | 仅 fake-client 单测（无 key）；r880 未真调 |
| `LocalBackend` | Ollama OpenAI 兼容 `127.0.0.1:11434/v1` | `model`（如 `qwen2.5vl:3b`）；`api_key` 默认 `"ollama"` 占位；**强制 `image_format="data_uri"`**；`probe()` 只 `GET /models` | ✅ qwen2.5vl:3b 真调通 |

**关键实现细节（都是真调踩出来的，见 §6）**

- `OpenAICompatBackend` 复用 `llm.py` 的客户端（鉴权、`_no_proxy_opener`、错误体解码、响应解析），但把 `_post` 的两个重试开关关掉，并调 `_tune_client()`：
  - `client.timeout = 后端 timeout`（否则被 `.env` 的 `SAFETY_LLM_TIMEOUT=90` 覆盖）；
  - `client.rate_limit_retries = -1`（客户端公式 `max(max_retries+1,2)+rate_limit_retries` 有 "至少 2 次" 的下限；`-1` 后实际只发 1 次）。
  - 理由：**重试/换候选归调度器**；一次超时要尽快让位，而不是原地再等一个 timeout。
- `OpenAICompatBackend` 请求不走 `response_format=json_object`（避免不支持该参数的国内端点 400 再降级重发）；`expect_json=True` 时由调度器用 `extract_json` 判 `parse`。
- `OpenAICompatBackend.make_client()` 若发现 `llm.py` 把实例透明切成了 `AnthropicVisionLLM`（base_url 命中 anthropic），直接报 `config` 错误提示改用 `AnthropicBackend`，而不是谜之 `TypeError`。
- `LocalBackend` 的 `image_format` 固定 `data_uri`（Ollama `/v1` 实测：data URI 成功，裸 base64 → 400 `invalid image input`）。

**`error_kind` 表**（`classify_error(exc)`，只看异常消息**首行**；`llm.py` 在超时/429 异常末尾追加的「若是 429，说明…」提示不参与判断）：

| error_kind | 含义 | 例子 | 换候选有用？ |
|---|---|---|---|
| `rate_limit` | 429/配额 | `HTTP 429: ...` | 有用（换模型/等配额） |
| `timeout` | 超时 | `timed out`、`TimeoutError` | 有用（换更快的） |
| `http` | 其它 4xx/5xx | `HTTP 502`、`HTTP 400 invalid image input` | 有时 |
| `network` | 连接被拒/不可达 | `WinError 10061`、`urlopen error` | 有用（本地兜底） |
| `auth` | 401/403/鉴权失败 | `API 鉴权失败（401）` | 基本没用（照样按顺序试完预算） |
| `config` | 缺 key / 图片不存在 / 协议不匹配 | `缺少 API Key：...` | 没用 |
| `empty` | 返回空正文（reasoning 吃光 max_tokens / 截断） | `模型返回为空` | 有时 |
| `parse` | `expect_json=True` 但正文不可解析 | `无法从模型返回中解析 JSON` | 有时 |
| `unknown` | 兜底 | — | — |

## 4. Dispatcher 语义

```python
Dispatcher(backends, policy="auto"|"local_only"|"api_only"|"local_first",
           max_attempts=2, *, ledger_path=None, require_vision=True, ledger_meta=None)
    .dispatch_vision(task, image, prompt, *, max_tokens=None, expect_json=False) -> dict   # 永不抛
    .candidates() -> {"selected": [backend...], "excluded": [{backend,kind,model,reasons}], "budget"}
    .describe()   -> {"policy", "policy_hint", "order", "backends", "excluded", "budget", "ledger", ...}  # UI 用
describe_policy(policy) -> str ; available_policies() -> [{"policy","hint"}]
```

**策略（`describe_policy` 一句人话，直接给 UI）**

| policy | 顺序 | 人话 |
|---|---|---|
| `auto`（默认） | 先 API 层级 → 再本机 | 先试云端 API（通常最准），失败按顺序换下一个，最后一个云端不行再退到本机模型；全都不行转人工复核。 |
| `local_only` | 仅 local | 只在本机模型上跑，照片不出本机（隐私优先）；本机失败直接转人工复核。 |
| `api_only` | 仅 api | 只调用云端 API，失败按顺序换下一个 API；全都不行转人工复核。 |
| `local_first` | 先本机 → 再 API | 先试本机模型（省钱、不出网），不行再退到云端 API；全都不行转人工复核。 |

**候选排序**：`(策略层级, 健康 ok 先于 unknown, 成本 free_local<free_api<paid_api, 注册顺序)`；`health ∈ {"down","unreachable","needs_key","missing_weights"}` 直接排除并写 `excluded[].reasons`。
> 与 `model_gateway.route()` 的差异：route() 把 health 排最前（它主路写死 API、只看上轮探测快照）。调度器把**策略层级**放最前——「auto=云端主路」的人话必须与实际顺序一致；否则刚探活成功的本机模型会抢在云端前（真调时踩到，已改 + 单测 `test_policy_tier_beats_health_probe`）。健康只用于排除 + 同层级内排序。

**`max_attempts` = 候选个数预算**（不是单后端重试）：`budget = min(len(selected), max_attempts)`；默认 2 = 最多换 1 个候选。`max_attempts=None` → 试完全部候选。`max_attempts=1` 时只碰第一个。

**返回（成功）**

```json
{"ok": true, "text": "...", "data": {...}|null, "model_used": "zhipu_glm4v_flash", "backend_kind_used": "api",
 "attempts": [{"backend","kind","model","ok","latency_s","error_kind","error_kind_zh","error"}],
 "fallback_used": true|false, "fallback": null, "reason": "第 2 个候选成功（前 1 个失败后降级）",
 "usage": {...}, "latency_s": 0.69, "routing_log": {...}}
```

**返回（全失败）**：`ok=False, text="", data=None, model_used=None, fallback="human_review", reason="N 个候选全部失败（rate_limit/timeout），转人工复核", attempts 含每步 error_kind`。无候选：`reason="无可用候选（共 K 个后端，全部被策略/健康条件排除），转人工复核"` / `"未配置任何后端，转人工复核"`。
异常安全：后端自己抛异常 → 被 dispatcher 捕获并折叠成 attempt（`test_dispatch_does_not_propagate_backend_exception`）；候选计算异常、台账写失败都不影响返回；缺失图片 → `config` → 人审。

**`routing_log`（每步都记）**：`schema, ts(+08:00), task, policy, policy_hint, candidates, excluded, attempt_budget, attempts, tried, error_kinds, chosen, reason, fallback_used, fallback, total_latency_s, text_chars`（+ 启用台账时 `ledger:{ok,path,hash,prev_hash,ts}`）。

**安全（r883 审计的 P2）**：`error` 文本与台账在落盘/返回前用 `_scrub` 擦掉各后端解析到的 key 值（≥6 字符）；新增回归 `test_error_text_and_ledger_scrub_echoed_key`（上游 401 回显 key → 输出/台账里是 `***`）。`describe()` 只显示 `key_env` / `key_configured`，不回显 key。**台账默认关闭**（`ledger_path=None`），不会默认往 `reports/` 写文件；启用时建议写 `tmp/` 或先把路径加进 `.gitignore`（`reports/fusion/qa/*.jsonl` 目前未被 ignore）。

## 5. 单模型 / 单 API 场景怎么工作（重点）

**结论：能调度，且走的是同一条代码路径。** 多模型只是让候选列表变长；调度器的职责在候选=1 时一条不少：

| 单模型时发生什么 | 调度器做什么 | 证据 |
|---|---|---|
| 调通了 | `attempts=1, ok=True, model_used=唯一后端, fallback_used=False, reason="首个候选即成功"`，**不会**因为"只有一个候选"而判失败/标 fallback | `demo_single_model_mode().scenario_ok=True`；真调 `dispatch_single_local_only` 成功 |
| 429 / timeout / 空正文 | 记 `attempts[{error_kind, latency_s, error}]` → `ok=False, fallback="human_review", reason="1 个候选全部失败（rate_limit），转人工复核"`，**不抛、不静默丢** | `scenario_fail=True`；单测 `test_dispatch_single_candidate_success_and_failure` |
| 该不该重试 | 单后端只发 1 次请求（见 §3 `_tune_client`），失败立即交人审/交上层；要重试由上层显式再 dispatch 或加候选 | 单测 `..._honors_timeout_and_single_attempt` |
| 事后追责 | `routing_log` 写清：唯一候选是谁、试没试、error_kind 是啥、多久、为什么人审 | `routing_log` 单测 + 真调 JSON |
| UI 文案 | `describe_policy("api_only")` / `available_policies()` 给一句人话；`describe()` 给候选/排除/预算 | 单测 `test_describe_policy_every_policy_and_unknown` |

`demo_single_model_mode()`（模块内，零网络）实际输出：

```
single_backend_success: ok=True, model_used="only_api", attempts=1, fallback_used=False, reason="首个候选即成功"
single_backend_429:     ok=False, fallback="human_review", attempts=1, error_kind="rate_limit",
                        reason="1 个候选全部失败（rate_limit），转人工复核"
passed=True
```

**当前真实配置就是单模型**：`build_dispatcher_llm()`（r884 适配器）→ `dispatcher.backends == ['settings_llm']`，`policy=auto`，`max_attempts=2`；端到端 `analyze_image(...)` 真调 glm-4v-flash 1.18s 成功，`stats = {ok:true, model_used:"settings_llm", calls:1, attempts_total:1, fallback_used:false, candidate_order:["settings_llm"]}`。即：**生产上此刻走的就是「单模型调度」**——候选 1 个，预算 2（用不完），成功即用；若它 429/超时，会带 `error_kind` 抛 `LLMCallError`（r884）→ 上层应转人审。

所以回答用户那句质问：**「只配了 1 个 API/1 个视觉模型，统筹调度不是空壳」**——它省掉了"多模型比选"，但保留了执行层的全部骨架：候选/策略、预算、超时、失败分类、人审兜底、留痕。**真正让它不空的是接线**（§8）：把 `analyze` 的视觉调用从"直接调 llm 然后吞错"改成走 `Dispatcher.dispatch_vision()`，并在 `ok=False` 时产生人审事件。

## 6. 真调证据（`dispatcher_r880_smoke.json`，最终一轮 17:55:35–17:55:51）

图像：`data/commons_lab_candidates/commons_002.jpg`（500×375，实验室照片）缩到长边 640 → 59,339 bytes。提示词：「这张图里有没有明显的实验室安全隐患？只回一句中文，不要 JSON。」

| 调用 | 后端 | 结果 | latency | 备注 |
|---|---|---|---|---|
| 直调 | OpenAICompat → 智谱 `glm-4v-flash`（.env key，`image_format=base64`） | ok，`"没有明显的安全隐患。"` | **0.853s** | 311 prompt + 6 completion = 317 tokens |
| 直调 JSON | 同上，`expect_json=True` | ok，`{"risk_type":"none","evidence":"图片中没有明显的安全隐患"}` | **1.509s** | 正文是 ```json 围栏，extract_json 正常解析 |
| 直调 | LocalBackend → Ollama `qwen2.5vl:3b`（data_uri） | ok，`"没有"` | **7.114s**（冷；热 0.05–0.08s） | 1073 prompt + 2 completion；`probe()` 0.033s |
| 调度 auto（2 候选） | `[zhipu_glm4v_flash, ollama_qwen25vl]` | ok，首个即成功，`fallback_used=False` | 0.698s | 候选顺序 = API→本地 |
| 调度 auto 降级 | `[dead_api(127.0.0.1:9), ollama_qwen25vl]` | 第 1 个 `network` 失败 → 第 2 个本机成功，`fallback_used=True`，`error_kinds=["network","ok"]` | 2.118s（失败 2.04s） | 真实连接被拒 → 真降级 |
| 调度 local_only 单候选 | `[ollama_qwen25vl]` | ok，`attempts=1` | 0.054s（热） | 单模型真调 |
| 台账 | `tmp/dispatcher_r880/dispatcher_ledger_r880_smoke.jsonl` | 2 条，`verify_ledger → {"ok":true,"entries":2}` | — | 失败/人审记录也留痕 |
| **端到端（r884 适配器）** | `build_dispatcher_llm()` → `DispatcherLLM.analyze_image`（候选 `['settings_llm']`，glm-4v-flash） | ok，`{"risk_type":"none","evidence":"图片中没有明显的安全隐患"}` | **1.181s** | `attempts_total=1, fallback_used=False`；`dispatcher_r880_r884_e2e.json` |

**CommandCode DS latest**：`COMMANDCODE_API_KEY` 不在进程环境、不在 `.dsh/.credentials.yaml`（里面只有 ARK_API_KEY）、仓库 `.env` 也没有 → 未真调。key 到位后可直接：

```powershell
$env:COMMANDCODE_API_KEY = "<key>"
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); import model_dispatcher_r880 as md; b=md.OpenAICompatBackend('commandcode_ds','deepseek/deepseek-v4.1-flash',base_url='https://api.commandcode.ai/provider/v1',api_key_env='COMMANDCODE_API_KEY',reasoning_effort='none',timeout=60); print(b.call_vision('data/commons_lab_candidates/commons_002.jpg','一句话描述这张实验室照片，不要 JSON'))"
```

### 真调抓出并已修的 5 个问题（都有回归测试）

| # | 现象（实测） | 根因 | 修法 |
|---|---|---|---|
| B1 | Ollama 400 `invalid image input`（0.44s） | 项目 `.env` 的 `SAFETY_LLM_IMAGE_FORMAT=base64` 是给智谱的，被 Ollama 后端继承；Ollama `/v1` 只吃 data URI | `LocalBackend` 默认 `image_format="data_uri"`；`test_local_backend_forces_data_uri_even_if_client_defaults_to_base64` |
| B2 | 一次 timeout 花了 **181.88s** | ① `llm.py` 用 `SAFETY_LLM_TIMEOUT=90` 覆盖了后端 `timeout=180`；② 客户端重试下限 2 次（`max(max_retries+1,2)`）→ 2×90s | `_tune_client()`：写回 `timeout`、`rate_limit_retries=-1` → 只发 1 次；`..._honors_timeout_and_single_attempt`（断言 `client.timeout==7`、错误文案 `已重试 1 次`、`error_kind=network`） |
| B3 | 超时 / 连接被拒被判成 `rate_limit` | `llm.py` 在异常末尾追加「若是 429，说明…」，旧分类器全文找 `"429"` 命中提示语 | `classify_error` 只看**首行**；先 timeout/network 再 429；`HTTP 400` 归 `http`；`test_classify_error_ignores_llm_append_hint_...` |
| B4 | auto 下刚 `probe()` 成功（ok）的本地模型排到了云端 API 前面 | 排序把 health 放 tier 之前 | 排序改 `(策略层级, 健康, 成本, 注册顺序)`；`test_policy_tier_beats_health_probe` |
| B5 | r883：错误文本/台账可能带出上游回显的 key | 未擦除 | `_scrub`/`_scrub_obj` + `test_error_text_and_ledger_scrub_echoed_key` |

## 7. 台账（hash 链 JSONL）

- `append_ledger(record, path=None)`：`prev_hash` = 上一条 `hash`（首条 `"0"*64`）；`hash = sha256(prev_hash + "|" + canonical(record_without_hash))`；追加一行（单行 JSON）。回填 `ts`（+08:00）/`prev_hash`/`hash`。
- `verify_ledger(path)` → `{"ok", "entries", "broken_at", "reason"}`：逐条复算 hash + 检查 `prev_hash` 是否接上；改一个字段/删一行/坏 JSON 都能定位。
- 记录内容：`kind:"dispatch", task, policy, candidates, excluded, attempts, chosen, reason, fallback, fallback_used, total_latency_s, text_chars, text_preview(≤200 字), meta, ts, prev_hash, hash`。**不存整图/base64、不存整段正文、不存 key**。
- 默认 `ledger_path=None`（不写）；`LEDGER_PATH = reports/fusion/qa/dispatcher_ledger_r880.jsonl` 只是约定落点。写失败只在 `routing_log.ledger` 里记 `ok:false`，不影响判定结果。
- 局限：追加不是并发安全的（假设单写者/单进程）；hash 无密钥，只防误改与断链，不是对抗性防伪；不校验语义真伪。

## 8. 怎么接 server.py（下一步，本次**未改**）

**最小接线（对应 r881 §5 的 P0/P1）**

1. **适配器**（r884 `src/dispatcher_llm_r884.py`，**已存在且本报告实测可用**）：`DispatcherLLM(BaseLLM)` 包 `Dispatcher`；`llm.get_llm()` 默认已走它（`SAFETY_MODEL_DISPATCH=0` 回退），`build_dispatcher_llm()` 用真实 settings 建出 `['settings_llm']` 候选。下面 1–6 是它已做/待 server 侧做的对齐说明：
   - 候选：`backends, notes = build_backends_from_registry(registry=None, include_llm_settings=True, timeout=..., reasoning_effort="none")` —— 把 `llm.load_llm_settings()` 的现役模型（glm-4v-flash，不在 registry）插到第 1 个候选，registry 里的 enabled 视觉项（deepseek_vlm，无 key 会被 `require_key` 跳过）排后，去重。也可单独用 `backend_from_llm_settings()`。
   - `analyze_image(prompt, image_path, task)` → `r = self.dispatcher.dispatch_vision("risk", image_path, prompt, max_tokens=..., expect_json=True)`；成功返回 `r["data"]`；`r["ok"] is False` → 抛 `RuntimeError(f"model_unavailable:{r['reason']}")` 或返回带 `human_review` 的结构（**不要当 0 findings 吞掉**，r881 P0）。
   - `is_simulated()` False；`complete_json` 同理走文本或另路。
   - 线程安全注意：`Dispatcher` 本身无共享可变状态；但 `backend._client_obj` 是复用的，`invoke` 每次会写 `client.max_tokens/reasoning_effort`（OpenAI）——并发且每次 max_tokens 不同的场景请给每 worker 一个后端实例，或加锁。r882 的 `build_dispatcher_analyze_fn(r880)` 已用脚本后端做过 8 帧集成（8/8 ok）。
2. **`app/server.py` 模型设置区**：加 `policy` 字段（存在既有 GUI 设置/preferences，默认 `auto`），选项与文案直接取 `available_policies()` / `describe_policy(policy)`。
3. **`/api/gateway_status`**（已有 route 预览）：新增 `dispatch` 快照 = `Dispatcher(backends, policy).describe()`（`order`、`excluded`、`budget`、`policy_hint`、`backends[].key_configured`），让「路由预览」和「真派活顺序」同源；UI 路由卡片的 `auto/local_only` 两套旧预览可保留，但把 `dispatch.order` 作为「实际会调」。
4. **`/api/analyze` 调用点**：改用 `DispatcherLLM`；把 `routing_log`（去掉 `policy_hint` 可省）随结果落 `events`/报告的可选字段 `dispatch`（不含 key）；`ok=False` → 生成 `human_review` 待办 + `analysis_errors`（r881：GUI 现在不显示 analysis_errors）。
5. **台账**：初期不启用（默认 None）；要审计就传 `ledger_path=ROOT/"tmp"/"dispatcher_ledger_r880.jsonl"`（或把 `reports/fusion/qa/dispatcher_ledger_r880.jsonl` 加进 `.gitignore` 再启用）。
6. **r882 JobRuntime** 在线后：每帧 analyze fn 用同一个 Dispatcher（policy 来自设置）；调度器的 `attempts/error_kind` 可直接喂 `FrameResult` 的失败原因与 `progress`。

**接线验收建议**：① 只配 glm 时 analyze 成功且 result 带 `routing_log.chosen=settings_llm`；② 把 `SAFETY_LLM_API_KEY` 改错 → analyze 返回人审而不是 0 findings；③ 设置 `policy=local_only` 后云端零请求（可断网验证）；④ `dispatch.order` 与 route 预览一致（含 glm 在列）。

## 9. 局限（如实）

- **串行降级，不做并发/批量**：并发属 r882 `job_runtime`（ReorderBuffer + AdaptivePool）；本模块一次 `dispatch_vision` 只串行试候选。并发调用需注意 §8 的 client 属性共享。
- **重试策略极简**：每后端 1 次、无退避、无熔断/冷却/健康记忆。429 换候选而非等配额；若全部候选同时 429 → 人审。需要"同模型等 3 秒重试"要上层再加。
- **健康不自动探**：`Dispatcher` 不主动 `probe()`；`health` 默认 `unknown`（可用），要排除需调用方设 `backend.health='down'/'needs_key'`（`LocalBackend.probe()` 会写 health）。未复用 `model_gateway.check_health`（避免重复造/网络副作用）。
- **排序较 route() 简单**：没用 `tested / tested_accuracy / weight_for_fusion` 信号（留给 registry 侧）；成本只有 `cost_tier` 三档，没接 r885 `model_prices`。
- **不评质量**：成功 = 有非空正文（`expect_json` 时还要可解析）。模型答错/幻觉/bbox 不准不归调度器；"多模型一致性"也需上层做。
- **Anthropic 仅单测**（无 key）；**CommandCode 未真调**（无 key）；除 glm-4v-flash 与 qwen2.5vl:3b 外的模型未验证。
- **本机 3B 模型慢**：qwen2.5vl:3b 一张 500px 图冷启 7.1s、此前 GPU 被占时单次 80.9s；默认 `timeout=120` 尚可，批量请用 r878 建议并发或换 qwen3-vl:8b（未测）。图片越大越慢（prompt_tokens 1073 vs 智谱 311）。
- **错误分类基于异常文本**（llm.py 的 `RuntimeError` 风格）；llm.py 若改文案，测试会先红。
- **key 擦除**只覆盖本 dispatcher 后端解析到的 key 值（≥6 字符）；部分回显/编码回显不保证命中——是纵深防御，不是万能。
- **台账**：单写者假设；hash 无密钥；`verify_ledger` 需显式调用（未在 dispatch 里自动验链）。
- **`policy="local_first"` 未在真调里跑**（单测覆盖排序/执行）；`auto/api_only/local_only` 真调过。

## 10. 文件、复现、测试清单

新增/改动文件：

| 文件 | 说明 |
|---|---|
| `src/model_dispatcher_r880.py` | 新模块（1314 行）：3 后端 + Dispatcher + 策略人话 + settings/registry 构建 + 台账 + `demo_single_model_mode()` |
| `tests/test_dispatcher_r880.py` | 47 tests（754 行），全 fake backend，零网络、零费用 |
| `reports/fusion/qa/DISPATCHER_r880.md` | 本报告 |
| `reports/fusion/qa/dispatcher_r880_smoke.json` | 真调证据（最终轮） |
| `reports/fusion/qa/dispatcher_r880_r884_e2e.json` | 经 r884 `DispatcherLLM` 适配器的端到端真调证据（单候选 `settings_llm`） |
| `reports/fusion/qa/dispatcher_r880_pytest.txt` | pytest 输出 |
| `tmp/dispatcher_r880_smoke.py`、`tmp/dispatcher_r880_r884_e2e.py`、`tmp/dispatcher_r880/` | 冒烟脚本与产物（未跟踪，可删） |

复现：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests\test_dispatcher_r880.py -q --no-header   # 47 passed
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'src'); import model_dispatcher_r880 as md; print(md.demo_single_model_mode()['passed'])"
.\.venv\Scripts\python.exe tmp\dispatcher_r880_smoke.py    # 真调：智谱 + 本机 Ollama，~15s（模型热时）
.\.venv\Scripts\python.exe tmp\dispatcher_r880_r884_e2e.py  # 经 r884 适配器的端到端真调（1 次 glm-4v-flash）
```

连带回归：`pytest tests/test_job_runtime_r882.py tests/test_dispatcher_r880.py -q` → **85 passed**（r882 的 8 帧集成用脚本后端调本模块）；`import dispatcher_llm_r884` + `build_dispatcher_llm()` 正常。

单测覆盖（47）：

- 策略文案（1）：四个 policy 都有一句人话；未知 policy 不抛只提示。
- 后端（16）：缺 key→`config`、OpenAI 请求形状/usage/`response_format=False`/max_tokens/reasoning 透传、`image_format=base64` 与 `data_uri`、Anthropic 图片块+max_tokens、错误分类表、llm.py 追加提示不被误判、`_tune_client` 超时+单次尝试、空正文、缺图、bytes 图片、`LocalBackend` 默认（data_uri）+ 回归、`classify_error` 表、key 不回显、错误/台账擦 key。
- 调度（17）：首试成功、429→第二成功、全失败→人审、预算 `max_attempts=1` 不碰后两个、单候选成功/失败、空后端、后端抛异常不外泄、缺图不抛、策略过滤（local_only/api_only）、auto 顺序、local_first 顺序、down 排除+理由、ok 先于 unknown、策略层级压过探活、非法 policy 抛 ValueError、`describe()` 形状。
- 留痕（5）：`routing_log` 全字段、哈希链追加+复算（prev_hash 接上、首条 genesis）、篡改定位、写失败不影响返回、台账无 key。
- `expect_json`（2）：不可解析→`parse`→换候选；纯文本模式接受散文。
- 构建（5）：缺 key 跳过 + 理由、Anthropic/Local 识别、真实 registry 不抛、`backend_from_llm_settings` 三协议、`include_llm_settings` 置顶+去重。
- 单模型演算（1）：`demo_single_model_mode().passed is True`。
