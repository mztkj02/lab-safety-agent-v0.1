# r896 代码审查：model_dispatcher_r880.py / model_roles.py

- 日期：2026-12-21（Asia/Shanghai）
- 审查员：audit-model（独立代码审查员）
- 范围：`src/model_dispatcher_r880.py` **L1–1328 全量逐行**；`src/model_roles.py` **L1–1711 全量逐行**
- 方法：`read` 分段顺序通读（每次 280–300 行）；跨文件只读调用方/测试；可疑处用 `D:\XHHinfo\tmp\audit_model_repro.py`、`audit_model_repro2.py` 做只读最小复现
- 基线：`.venv\Scripts\python.exe -m pytest tests\test_dispatcher_r880.py tests\test_model_roles.py -q` → **343 passed in 5.36s**
- 约束遵守：未改 `app/src/ui/tests`，未联网调模型，未读 `.env`，未打印 key，未 commit，未删数据。仅新增本次要求的两个报告文件（另加两个 `D:\XHHinfo\tmp\` 复现脚本）。
- 结论摘要：**18 条；P0=0，P1=2，P2=16**（BUG 7 / DESIGN 5 / SECURITY 4 / MISSING 2）。准确率分数不在本次范围。
- 审查后补充（22:24）：收到 audit-profiles 的广播后，复核本文件 `_is_local_url`，新增 **R896-MD-13**（与 audit-profiles PF-01 同一事实，应合并去重）。

## 总表

| ID | 级别 | 类型 | 标题（一句） | 位置 | 信心 | 备注 |
|---|---|---|---|---|---|---|
| R896-MD-01 | P1 | SECURITY | `local_only` 只信 `kind == local`、不校验 base_url host，被标为 local 的远端端点会收到图片 | `src/model_dispatcher_r880.py:808-810, 587-605, 1169-1174` | 确认 | 隐私承诺失效 |
| R896-MD-02 | P2 | BUG | bytes 图片一律写 `.jpg` 临时文件，PNG/WebP bytes 被标成 `image/jpeg` | `src/model_dispatcher_r880.py:221-225, 522-524, 576-579` | 确认 | OpenAI data URI / Anthropic media_type 都不符 |
| R896-MD-03 | P2 | BUG | 台账坏行不健壮：合法 JSON 非对象/非 UTF-8 让 read/verify/append 抛异常 | `src/model_dispatcher_r880.py:659, 686-692, 700-704` | 确认 | 违背“坏行不抛” |
| R896-MD-04 | P2 | BUG | `Dispatcher.describe()` 含后端对象，JSON 序列化抛 TypeError | `src/model_dispatcher_r880.py:994-1007` | 确认 | 文档称给 UI 用 |
| R896-MD-05 | P2 | BUG | 自定义后端返回残缺 dict 时 `dispatch_vision` 抛 KeyError，违背“永不抛” | `src/model_dispatcher_r880.py:860-892` | 确认 | 只在第三方后端 |
| R896-MD-06 | P2 | DESIGN | 调度失败不回写 health、无短熔断：坏候选在整批任务里每次都被先撞 | `src/model_dispatcher_r880.py:860-898` | 确认 | 与“健康排序”承诺有落差 |
| R896-MD-07 | P2 | DESIGN | registry 的 `last_health` 被丢弃，构造出的后端全是 `health="unknown"` → 健康排除/排序实际失效 | `src/model_dispatcher_r880.py:1159, 1167, 1172, 812-820` | 确认 | 生产候选均受此影响 |
| R896-MD-08 | P2 | DESIGN | 单候选没有同后端重试/退避，429 或超时一次即 human_review；注释却说“重试策略归调度器” | `src/model_dispatcher_r880.py:131, 482-483, 860-898` | 确认 | 单模型场景主路径 |
| R896-MD-09 | P2 | BUG | 缓存的 client 被并发线程共享，每次调用在对象上改 `max_tokens`/`reasoning_effort` → 串限 | `src/model_dispatcher_r880.py:380, 492-518, 534-537, 803` | 确认 | 多线程 `AdaptivePool` 路径 |
| R896-MD-10 | P2 | BUG | `require_key=True` 只作用于 registry 分支，`include_llm_settings=True` 会塞入无 key 的 settings 后端 | `src/model_dispatcher_r880.py:1113-1128, 1150-1153` | 确认 | 消耗尝试预算 |
| R896-MD-11 | P2 | SECURITY | 台账哈希链无密钥、无外部锚点：删尾/整链重算后 `verify_ledger` 仍报 ok | `src/model_dispatcher_r880.py:157-160, 669, 696-714` | 确认 | “防篡改”仅防误改 |
| R896-MD-12 | P2 | SECURITY | **r883 仍存在**：默认 ledger 仍在 QA 目录且未 gitignore，落 `text_preview` 前 200 字与绝对路径；异常 error 未擦 | `src/model_dispatcher_r880.py:121, 982, 985-989, 1006` | 确认 | 旧 P2-12 残留 |
| R896-MD-13 | P2 | SECURITY | `_is_local_url` 用 `host.startswith("127.")`：`127.evil.example` 被判本机 → `backend_from_llm_settings` 造 LocalBackend → `local_only` 选中 | `src/model_dispatcher_r880.py:1015-1020, 1063-1067, 808-810` | 确认 | 与 audit-profiles PF-01 同一事实，应合并 |
| R896-MR-01 | P1 | MISSING | `model_roles` 整套角色/预算治理未接任何运行时：配置 `agents.roles` 的 `enabled=true` 无效果、无提示 | `src/model_roles.py:1-9, 25-27` | 确认 | 已在旧实现报告声明“未接 pipeline” |
| R896-MR-02 | P2 | DESIGN | `CallBudget.begin_call` 不预留预估 token、无锁：并发/流水两次 begin 就能批过 120/100 | `src/model_roles.py:1469-1505` | 确认 | 超支在回执阶段才暴露 |
| R896-MR-03 | P2 | BUG | 失败回执里 `per_call_token_cap_exceeded=True`，但统计计数器不增加 | `src/model_roles.py:1461-1463, 1524-1532` | 确认 | 审计数字自相矛盾 |
| R896-MR-04 | P2 | MISSING | 熔断没有冷却/半开：打开后只能手动 `reset_circuit()`；实现报告却宣称有“冷却” | `src/model_roles.py:1421-1429, 1611-1617` | 确认 | 与 `model_roles_registry.md:13` 不符 |
| R896-MR-05 | P2 | DESIGN | `record_success/failure/timeout` 不校验是否经过 `begin_call`，可 0 准入成功、同一准入可回执两次 | `src/model_roles.py:1509-1518, 1583-1587, 1611-1617` | 确认 | 预算可被绕过/重复计数 |

## 详情

### R896-MD-01 · P1 · SECURITY · `local_only` 只信 `kind`：远端地址可被当“本机”收到图片

- **位置**：`src/model_dispatcher_r880.py:808-810`（过滤），`587-605`（LocalBackend 构造），`1169-1174`（registry `local_endpoint` 直接采用任意 `baseURL`）
- **证据原文**：
  - `if self.policy == "local_only" and backend.kind != "local":` / `reasons.append("policy=local_only 排除云端后端（照片不外发）")`（808-809）
  - `_POLICY_HINTS["local_only"] = "只在本机模型上跑，照片不出本机（隐私优先）；……"`（723）
  - `LocalBackend.__init__`: `kwargs.setdefault("base_url", self.DEFAULT_BASE_URL)`（600），之后 `super().__init__(...)` 接受任意 `base_url`（369）
  - `elif kind == "local_endpoint": backend = LocalBackend(entry_id, model, base_url=base_url or LocalBackend.DEFAULT_BASE_URL, ...)`（1169-1174）
- **触发条件**：任一 `LocalBackend` 的 `base_url` 是局域网/公网地址（例如 `LocalBackend("l","m",base_url="https://example.invalid/v1")`）；或 registry 中 `kind="local_endpoint"` 的条目填了远端 `baseURL`（`model_gateway.add_user_model` 只校验是合法 http(s) URL，不限制 host）。随后 `Dispatcher(..., policy="local_only")`。
- **复现**：`candidates()["selected"]` 为 `['l']`，`describe_policy("local_only")` 仍称“只在本机模型上跑，照片不出本机”；打桩 `call_vision` 后 `dispatch_vision` 返回 `ok=True, model_used='l', called=1`。
- **影响**：用户显式选了隐私优先策略，图片（base64 原图）仍可发到远端；`local_only` 的“照片不外发”保证只依赖一个可由配置/调用方决定的 `kind` 标签，不是事实校验。隐私承诺失效。
- **修法**：在 `candidates()` 对 `local_only` 额外校验 `_is_local_url(backend.base_url)`（loopback 才可入）；`build_backends_from_registry` 对 `local_endpoint` 的 `baseURL` 做同样限制/标记；`LocalBackend` 不接受非本机 host（或构造时显式报错）；`describe` 只对通过校验的后端宣称“不出本机”。
- **测试建议**：`LocalBackend(base_url="https://remote")` + `local_only` 必须被排除或抛配置错；registry `local_endpoint` + 远端 URL 同上；loopback 与 LAN IP 各一例；另测 `auto` 下仍允许（仅不再承诺本机）。
- **信心**：确认（有最小复现）。

### R896-MD-02 · P2 · BUG · bytes 图片一律 `.jpg`，PNG/WebP bytes 被错误标注 MIME

- **位置**：`src/model_dispatcher_r880.py:221-225`（`tempfile.mkstemp(..., suffix=".jpg")`），`522-524`（`mimetypes.guess_type(path.name)` → data URI），`576-579`（Anthropic 由 `_anthropic_image_payload(path)` 同理由后缀判类型）
- **证据原文**：`fd, name = tempfile.mkstemp(prefix="dispatcher_r880_", suffix=".jpg")`（221）；`mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"`（522）；`url = b64 if image_format == "base64" else f"data:{mime};base64,{b64}"`（524）。
- **触发条件**：`dispatch_vision(task, image=<PNG/WebP/GIF bytes>, ...)`，走 OpenAI 兼容 data-URI 或 Anthropic 后端。
- **复现**：PNG 文件头 bytes 传入后，OpenAI 请求的 image_url 以 `data:image/jpeg;base64,iVBORw0KG...` 开头；Anthropic block 的 `source.media_type` 为 `image/jpeg`。
- **影响**：Anthropic 要求 `media_type` 与实际图片一致，可能直接 400 拒绝；OpenAI 兼容端点也会收到错误 MIME，部分端点按 MIME 处理会失败。`as_image_path` 本地文件路径不受影响（只影响 bytes 入参，正文档明确支持 bytes）。
- **修法**：按 magic bytes 嗅探真实格式（PNG/JPEG/GIF/WebP，必要时 Pillow），以正确后缀写临时文件；或让后端直接拿 `(bytes, mime)`，不再依赖临时文件名。
- **测试建议**：PNG/JPEG/WebP bytes 走 OpenAI 与 Anthropic 两个后端，断言 data URI/media_type 与实际字节一致；非法 bytes 走 `config`/`unknown` 错误而不是被标成 jpeg。
- **信心**：确认（有最小复现）。

### R896-MD-03 · P2 · BUG · 台账坏行处理不健壮：合法 JSON 非对象/非 UTF-8 让 read/verify/append 抛异常

- **位置**：`src/model_dispatcher_r880.py:686-692`（`read_ledger`）、`659`（`append_ledger` 读尾 hash）、`700-704`（`verify_ledger`）
- **证据原文**：`out.append(json.loads(line))`（690，未检查是否为 dict）；`prev_hash = str(json.loads(line).get("hash") or _GENESIS)`（659）；`read_ledger` 文档 `坏行跳过并记 _broken，不抛`（681）。
- **触发条件**：台账中某行是合法 JSON 但不是对象（如 `[]`、`"x"`、`123`），或文件包含非 UTF-8 字节。
- **复现**：写 `[]\n` 后 `read_ledger` 返回 `[[]]`；`verify_ledger` 抛 `AttributeError: 'list' object has no attribute 'get'`；`append_ledger` 同样抛 AttributeError；写 `\xff\xfe` 后 `read_ledger` 抛 UnicodeDecodeError。
- **影响**：一行损坏/被编辑就能让 `verify_ledger` 崩溃、后续 ledger append 全部失败（`_write_ledger` 吞掉后只返回 ok=False，调度继续但台账静默停写）；与“坏行跳过不抛”的契约不符。
- **修法**：`read_text` 捕获 `UnicodeDecodeError`（`errors="replace"` 或按行二进制解码并记 `_broken`）；对所有解析结果做 `isinstance(..., dict)` 检查并记 `_broken`；`append_ledger` 读到坏尾时应报错/回退到“需修复”，不要悄悄从 `_GENESIS` 重新起链；`verify_ledger` 返回结构化失败而不是抛。
- **测试建议**：`[]` 行 / `"x"` 行 / 非 UTF-8 行分别测 read_ledger 不抛、verify 返回 ok=False+broken_at、append 行为明确；正常 JSONL 回归。
- **信心**：确认（有最小复现）。

### R896-MD-04 · P2 · BUG · `Dispatcher.describe()` 含后端对象，JSON 序列化抛 TypeError

- **位置**：`src/model_dispatcher_r880.py:994-1007`（`describe()` 返回 `"candidates": plan["selected"]`）
- **证据原文**：`"candidates": plan["selected"],` `"order": [b.name for b in plan["selected"]]`（1003-1004）；函数 docstring 位于 `# --- 给 UI ---`（993）。`plan["selected"]` 是 `VisionBackend` 实例（823）。
- **触发条件**：任何调用方 `json.dumps(dispatcher.describe())` 或把返回值放进 HTTP JSON 响应。
- **复现**：`json.dumps(d.describe())` → `TypeError: Object of type OpenAICompatBackend is not JSON serializable`。
- **影响**：API 自称为 UI 提供的描述块无法直接 JSON 化；一旦有人接 UI 会在序列化处崩/需临时补 default。现有测试只断言 dict 键，不覆盖 JSON 化。
- **修法**：`"candidates"` 改成 `[b.name for b in ...]` 或 `[b.describe() for b in ...]`；若保留对象，另提供 `to_json_dict()`。`order` 已给 names。
- **测试建议**：`json.dumps(dispatcher.describe())` 必须成功；断言 `candidates` 的元素是字符串/JSON dict。
- **信心**：确认（有最小复现）。

### R896-MD-05 · P2 · BUG · 自定义后端返回残缺 dict 时 `dispatch_vision` 抛 KeyError

- **位置**：`src/model_dispatcher_r880.py:860-892`（直接 `attempt["backend"]` 等访问）；契约见 16-17、340-343
- **证据原文**：`"backend": attempt["backend"], "kind": attempt["kind"], "model": attempt["model"], "ok": bool(attempt["ok"]), ... "error": attempt["error"]`（881-891）。文档：`dispatch_vision 永远返回 dict`（16）、`永远返回 dict（不抛）`（340）。
- **触发条件**：注入的 `VisionBackend` 子类/mock 只返回 `{"ok": False, "error": "boom"}`、`None` 或非 dict；`call_vision` 正常返回，不会进 except。
- **复现**：自定义子类返回 `{"ok": False, "error": "boom"}` → `dispatch_vision` 抛 `KeyError: 'backend'`。
- **影响**：调度边界“永不抛”失效；一个不守约的第三方/测试后端可让整个分析请求 500。
- **修法**：attempt 归一化只用 `.get(...)` + 默认值，并在 `try` 内包住整段；非 Mapping 结果当 `unknown` 失败处理。
- **测试建议**：残缺 dict / None / 非 Mapping 的 fake 后端各测一次，断言返回 `ok=False, fallback=human_review` 且不抛。
- **信心**：确认（有最小复现）。

### R896-MD-06 · P2 · DESIGN · 调度失败不回写 health、无短熔断：坏候选在整批任务里每次都被先撞

- **位置**：`src/model_dispatcher_r880.py:860-898`（`for backend in ordered` 只调一次，失败后只 append attempt，不改 `backend.health`、无连续失败计数）
- **证据原文**：候选排除依赖 `if backend.health in UNUSABLE_HEALTH:`（812），排序用 `health_rank = 0 if backend.health == "ok" else 1`（818）；`dispatch_vision` 循环里没有任何 health 回写。`probe()` 只在 `LocalBackend` 上，且只被 `include_discovered_local` 调（1203）。
- **触发条件**：候选 A `health="ok"` 但此刻 429/超时/挂掉；批量 job 用同一个 `Dispatcher` 连续 `dispatch_vision`（`build_dispatcher_analyze_fn` + `AdaptivePool` 的设计用法）。
- **复现**：`_ScriptedBackend(health="ok")` 失败一次后，`b.health` 仍为 `"ok"`，`candidates()["selected"]` 仍含它；第二次 dispatch 仍先选它。
- **影响**：坏主候选在每个样本上重复消耗一次 timeout（默认 120s）或 429 后，才轮到第二候选；批量任务延迟放大、可能把 `max_attempts=2` 的预算耗在半死候选上。没有短期熔断/降级窗口。
- **修法**：在 dispatch 返回后按错误类型更新 `backend.health`（或 per-backend 连续失败计数 + 时间窗），有界 TTL 后恢复；至少把 dispatch 级熔断状态保存在 Dispatcher 里；`candidates()` 的 docstring 明示“health 为最近一次 probe 快照”。
- **测试建议**：失败一次后同 Dispatcher 第二次 dispatch 不再优先该候选（或计数器+1）；成功一次后清零；时间窗过期恢复；并发下计数一致。
- **信心**：确认（有最小复现）。

### R896-MD-07 · P2 · DESIGN · registry 的 `last_health` 被丢弃，构造出的后端全是 `health="unknown"` → 健康排除/排序实际失效

- **位置**：`src/model_dispatcher_r880.py:1159, 1167, 1172`（API/Anthropic/Local 构造均 `health="unknown"`），`812-820`（健康排除与排序依赖 backend.health）
- **证据原文**：`health="unknown", note=str(entry.get("display_name") or "")`（1159、1167、1172）；`if backend.health in UNUSABLE_HEALTH: reasons.append(...)`（812-813）。registry 自带 `last_health.status`，但 build 只取 `enabled/capabilities/kind/model/baseURL/apiKeyEnv` 等，从没读 `last_health`。
- **触发条件**：`build_backends_from_registry`（或 `dispatcher_llm_r884.build_candidate_backends` → 同一个 helper）构造候选。registry 中某条 `last_health.status="down"/"needs_key"/"unreachable"` 或 `"ok"`。
- **复现**：当前 registry 的 `deepseek_vlm.last_health.status="needs_key"`；传入 `env={"COMMANDCODE_API_KEY":"dummy"}` 后 `build_backends_from_registry` 返回 `[('deepseek_vlm','unknown','paid_api')]`——无法区分 down 与 ok。
- **影响**：`candidates()` 中“健康排除（不选 down）”与“ok 先于 unknown”的规则在生产构造路径下永远是空操作：已探明挂掉/缺 key 的条目仍排进候选（缺 key 仅由 require_key 兜底），坏端点会被真调。预览里看到的“按健康排序”也就失去意义。
- **修法**：build 时读 `entry.get("last_health")` 的 `status`，映射到 `VALID_HEALTH`（考虑 `checked_at` 是否过期）；或者 build 后调用 probe 更新；让 `require_key` 与 health 两条逻辑不重复。
- **测试建议**：构造含 `last_health.status="down"` 的 registry → 后端 health 为 down 且 `candidates()["excluded"]` 有原因；`"ok"` 与 `"unknown"` 同层级排序前；过期快照回退 unknown。
- **信心**：确认（有最小复现）。

### R896-MD-08 · P2 · DESIGN · 单候选没有同后端重试/退避，429 或超时一次即 human_review；注释却说“重试策略归调度器”

- **位置**：`src/model_dispatcher_r880.py:131`（`RETRYABLE_KINDS`），`482-483`（docstring），`860-898`（loop）
- **证据原文**：`RETRYABLE_KINDS = ("rate_limit", "timeout", "http", "network", "empty", "parse", "unknown")`（131）；`但把两个重试开关关到 0：**重试策略归调度器**（换候选比原地重试快，尤其 429 的原退避 6 次能睡几分钟，会把单次判定拖死）`（482-483）。但 `for backend in ordered` 每个 backend 只调用一次 `backend.call_vision`，失败后没有任何退避/再试。
- **触发条件**：只有一个候选（单模型是最常见配置，`demo_single_model_mode()` 也以此为例），或所有候选都被 `max_attempts` 限制；第一次返回 429/timeout/空正文。
- **复现**：`_ScriptedBackend` 脚本 `[fail rate_limit, ok]`，`Dispatcher([b], policy="api_only", max_attempts=2).dispatch_vision(...)` → `ok=False, attempts=1, calls=1, fallback=human_review`。
- **影响**：可恢复的瞬时错误直接落到人工复核；`demo_single_model_mode()` 甚至把“单次失败即人审”固化为通过条件。所谓“重试归调度器”实际没有实现重试，只是换候选；单候选时等于零重试。文档/行为误导。
- **修法**：对 `RETRYABLE_KINDS` 在同一后端做有限次重试（可 `max_retries` 参数、指数退避+抖动，尤其 429 用 `Retry-After`）；把 attempt 级和候选级预算分开，或在注释/hint 明确“不重试，失败即人审”，并同步 demo/文档。
- **测试建议**：单候选 fail→ok 的脚本应第二次调用才成功；429 的退避次数上限；非重试类 auth/config 不重试；`max_attempts` 语义（候选数 vs 尝试数）写进测试。
- **信心**：确认（有最小复现）。

### R896-MD-09 · P2 · BUG · 缓存 client 被并发共享，每调在对象上改 `max_tokens`/`reasoning_effort` → 串限

- **位置**：`src/model_dispatcher_r880.py:380`（`_client_obj`）、`492-518`（`make_client` 缓存，无锁）、`534-537`（`if max_tokens: client.max_tokens = int(max_tokens)`；`client.reasoning_effort = ...`）、`540`（`client._post`）
- **证据原文**：`if self._client_obj is not None: return self._client_obj`（493-494）；`if max_tokens: client.max_tokens = int(max_tokens)`（534-535）；`if self.reasoning_effort is not None: client.reasoning_effort = str(...)`（536-537）。`dispatch_vision(..., max_tokens=...)` 是每调用入参（839），`AdaptivePool` 并发 `dispatch_vision` 是设计用法（636 注释）。
- **触发条件**：两个线程共用同一 `Dispatcher`/同一后端，分别以不同 `max_tokens`（或不同后端 `reasoning_effort`）并发调用。
- **复现**：fake client 的 `_post` 里用 Barrier 汇合两个线程，打印实际读到 `self.max_tokens`：请求 `[11,22]`，实际两次发送都是 `11`。
- **影响**：并发下某次请求拿到别次的上限/思考档位，可能被截断/超预算；`_client_obj` 的懒初始化本身也无锁（可能造两个 client 再丢一个，`_count_call` 也非原子）。在逐帧批量调度开启多线程时会偶发。
- **修法**：不在共享 client 上写 per-call 字段——把 `max_tokens`/`reasoning_effort` 作为 `_post` 参数传，或每次调用建独立 client（或 thread-local client）；`make_client` 用锁做双检。至少对共享可变状态加锁。
- **测试建议**：Barrier 双线程不同 max_tokens 断言各自请求体里的值正确；多线程 `_client_obj` 只创建一次；并发调用 usage/calls 计数保守。
- **信心**：确认（有最小复现）。

### R896-MD-10 · P2 · BUG · `require_key=True` 只作用于 registry 分支，`include_llm_settings=True` 会塞入无 key 的 settings 后端

- **位置**：`src/model_dispatcher_r880.py:1113-1128`（settings 后端无条件 append），`1150-1153`（仅 registry 分支检查 `require_key`）
- **证据原文**：`settings_backend = backend_from_llm_settings(...)`（1115-1118）；`if settings_backend is not None: backends.append(settings_backend) ...`（1124-1128）；registry 分支才有 `if require_key and not key: skipped.append(...); continue`（1151-1153）。`backend_from_llm_settings` 对无 key 的远程 settings 只返回 backend（不会 None：model 非空即返回，1051-1073）。
- **触发条件**：`build_backends_from_registry(..., include_llm_settings=True, require_key=True, llm_settings={"model":"m","provider":"openai","base_url":"https://...","api_key":""}, env={})`。
- **复现**：返回 `backends=[('settings_llm','api',False)]`，`Dispatcher(backends, policy='api_only').candidates()['selected']` 含 `settings_llm`。
- **影响**：明明要求“无 key 跳过”，缺 key 的 settings 候选仍排在最前并消耗 `max_attempts` 的尝试预算，第一次失败 `config` 后才轮下一候选；`dispatcher_llm_r884.build_candidate_backends` 自己补了 `settings_usable` 检查（229-235），但本 helper 的直接调用者（文档建议的接线方式）没有。
- **修法**：在 append 前对 settings_backend 同样执行 `require_key and kind != "local" and not key_configured()` 的跳过/备注；或把 `require_key` 检查下沉到 `backend_from_llm_settings`。
- **测试建议**：include_llm_settings=True + 无 key 的远程 settings 必须 skipped（带原因）；有 key 仍 prepend 并去重；local settings 始终保留。
- **信心**：确认（有最小复现）。

### R896-MD-11 · P2 · SECURITY · 台账哈希链无密钥、无锚点：删尾/整链重算后 `verify_ledger` 仍 ok

- **位置**：`src/model_dispatcher_r880.py:157-160`（`_GENESIS`）、`669`（`entry["hash"] = _sha256(prev_hash + "|" + _canonical(body))`）、`696-714`（`verify_ledger` 从 `_GENESIS` 起自证）
- **证据原文**：`entry["hash"] = _sha256(prev_hash + "|" + _canonical(body))`（669）；`prev = _GENESIS` … `recomputed = _sha256(prev + "|" + _canonical(body))`（699-710）。全文件没有 secret/HMAC、没有链头/长度外部锚点。
- **触发条件**：任何能写台账文件的人/进程。
- **复现**：写 3 条后删末行 → `verify_ledger` 返回 `{'ok': True, 'entries': 2, ...}`；把唯一一条的 `verdict` 改成 `"safe"` 并以 `_sha256(_GENESIS+"|"+_canonical(body))` 重算 hash → verify 仍 ok，读取值已是 `safe`（原属内容可任意改）。
- **影响**：文档 `防篡改/断链可验`（631）被高估：只防“手改某行不重算”的误改，不能防删除尾部或整链重写，不能作为安全证据。
- **修法**：用 HMAC-SHA256（密钥仅存受保护配置/环境变量）；或把每条的 hash/计数定期写入不可改的外部锚点；至少在导出/报告里写明“tamper-evident only, not tamper-proof”，并让 `verify_ledger` 对比外部预期长度/尾 hash。
- **测试建议**：删尾、改中段、整链重算三种攻击各一例，明确预期（目前均会通过，修后至少删尾有锚点可查）；HMAC 密钥轮换测试。
- **信心**：确认（有最小复现）。

### R896-MD-12 · P2 · SECURITY · **r883 仍存在**：ledger 默认落 QA 目录未 gitignore，带 `text_preview` 与绝对路径；账本错误不擦

- **位置**：`src/model_dispatcher_r880.py:121`（`LEDGER_PATH = ROOT / "reports" / "fusion" / "qa" / "dispatcher_ledger_r880.jsonl"`）、`982`（`"text_preview": (text or "")[:200]`）、`985-989`（`_write_ledger` 的 except 里 `f"{type(exc).__name__}: {exc}"` 没走 `_scrub`）、`1006`（`"ledger": str(self.ledger_path)`）
- **证据原文**：`LEDGER_PATH = ROOT / "reports" / "fusion" / "qa" / "dispatcher_ledger_r880.jsonl"`（121）；`"text_preview": (text or "")[:200]`（982）；`return {"ok": False, "path": str(self.ledger_path), "error": f"{type(exc).__name__}: {exc}"[:200]}`（989）。`.gitignore` 未命中该路径（`git check-ignore -v ...` 输出为空）。
- **触发条件**：通过 `Dispatcher(ledger_path=...)` 或环境变量 `SAFETY_DISPATCH_LEDGER` 开启台账（server 侧 `dispatcher_llm_r884.py:457-458` 会读该环境变量）。默认不写，故属可选路径。
- **影响**：模型输出前 200 字（可能含样本细节/判定结果）落进 `reports/fusion/qa/` 并可能被提交；`describe()` 暴露本机绝对路径；`_write_ledger` 如果因不可序列化/OS 错误抛异常，错误串未做 key 擦除（虽 `_scrub` 已覆盖正常 append 的 body 与 call_vision error，444、985）。属于 r883 P2-12 尚未完全闭环的部分。
- **修法**：`LEDGER_PATH` 改 `tmp/` 或 `.gitignore` 加 `reports/fusion/qa/dispatcher_ledger*.jsonl`；`text_preview` 改长度+hash（或默认不落正文，显式 opt-in）；`describe()` 用相对路径；except 的 error 也 `_scrub(..., self._secrets())`。
- **测试建议**：开启台账后断言记录无正文片段/无绝对路径；`.gitignore` 规则生效；异常 error 中注入假 key 不出现在返回值。
- **信心**：确认（r883 旧审计残留，已核对当前代码与 gitignore）。

### R896-MD-13 · P2 · SECURITY · `_is_local_url` 用 `host.startswith("127.")`：`127.evil.example` 被判本机 → LocalBackend → `local_only` 选中

- **位置**：`src/model_dispatcher_r880.py:1015-1020`（`_is_local_url`）、`1063-1067`（settings 命中即 LocalBackend）、`808-810`（local_only 只看 kind）。**与 audit-profiles PF-01 是同一事实的两个文件副本，应合并去重。**
- **证据原文**：`return host in _LOCAL_HOSTS or host.startswith("127.")`（1020）。`host` 来自 `urlsplit(...).hostname`，只是域名文本；`if _is_local_url(base_url): return LocalBackend(...)`（1063-1067），`LocalBackend.kind = "local"`（596）。
- **触发条件**：`load_llm_settings()` / `backend_from_llm_settings(settings)` 的 `base_url` host 以 `127.` 开头的任意公网域名（例如 `http://127.evil.example/v1`；同样命中 `127.0.0.1.evil.com`），然后 `local_only` 或 `local_first`。
- **复现**（`python -c`，只读）：`md._is_local_url('http://127.evil.example/v1')` → `True`；`backend_from_llm_settings({...'base_url':u,...})` → `LocalBackend`（kind=`local`）；`Dispatcher([b], policy='local_only').candidates()['selected']` → `['settings_llm']`。
- **影响**：和 MD-01 同一个隐私后果，但根因更直接：不用改 `kind`，只靠一个以 `127.` 开头、实际 DNS 指向公网的 host 就能绕过 `_is_local_url` 分类，使 settings 被当作本机后端进入 local_only，照片发到远端。修 MD-01 时若继续调用这个 helper，洞仍在。
- **修法**：host 只能严格等于 `127.0.0.1` / `localhost` / `::1`，或 `ipaddress.ip_address(host).is_loopback`（`is_private` 也不等于 loopback，不能混用）；不要用字符串前缀。补 `re.fullmatch(r'127(?:\.\d{1,3}){3}', host)` 且每段 ≤255 也不够，优先 `ipaddress`。与 audit-profiles 那处一起修。
- **测试建议**：表驱动：`127.0.0.1`、`localhost`、`::1` 为 True；`127.evil.example`、`127.0.0.1.evil.com`、`127.0.0.1@evil.com`（urlsplit 的 hostname 是 evil.com，应 False）、`127.0.0.2`（loopback 但保留是否允许要定口径）各一例；`backend_from_llm_settings` 对恶意 host 必须回退 OpenAICompatBackend 而不是 LocalBackend；`local_only` 不得选中。
- **信心**：确认（已用最小 python 复现）。

### R896-MR-01 · P1 · MISSING · `model_roles` 整套角色/预算治理未接运行时；配置 `agents.roles` 无效果、无提示

- **位置**：`src/model_roles.py:1-9`（模块声明），`25-27`（字段说明）；全库 grep：`load_role_config / validate_roles_config / CallBudget / assess_independence` 的调用只在 `tests/test_model_roles.py`（以及 `src/claim_disagreement.py` 只有 `assess_independence` 的 lazy 可选 import，没有调用方传 `use_model_roles=True`）。`app/server.py:5054` 的 `payload["model_roles"] = {"bbox56": "recognition", "risk71": "risk"}` 是无关字段（bbox56/risk71 是内部识别角色，不是本模块）。
- **证据原文**：`"""模型角色注册表、独立性校验与调用预算治理（默认 off，不接主流程）。`（1）；`当前默认策略 configs/strategy_current.json 没有 agents.roles，因此注册表里所有模型角色都是 disabled，现有主流程行为不变。`（8-9）；`尚未接 pipeline：没有任何实际模型调用经过 CallBudget/roles`（旧报告 `reports/fusion/model_roles_registry.md:24`）。
- **触发条件**：用户在 strategy/`agents.roles` 配置 `enabled: true`、`budget`、`review.secondary` 等，期望第二意见/角色限流/熔断生效。
- **影响**：配置完全被忽略，不会报错、不会告警、也没有任何 UI 显示“未接”；用户会误以为独立第二意见/预算治理已生效（严重功能缺失+误导）。`strategy.agents.roles` 的 schema 也没在策略保存/自进化时校验，拼错也不提示。
- **修法**：接入 `review.secondary` 执行器与 LLM 客户端（先 shadow、默认 off），每次真调用走 `CallBudget.begin_call/record_*`；或在本轮不做时，至少在 GUI/策略校验读取 `agents.roles` 并明确显示“not wired / ignored”，不要让 enabled=true 静默无效果。
- **测试建议**：端到端：启用 `review.secondary` + 异源凭据 → 实际发出第二次调用且预算受限；未接时 `validate_roles_config` 给出 warning；strategy 保存/加载拒绝（或告警）未接线的 enabled 角色。
- **信心**：确认（grep 全库仅 tests 引用，旧实现报告自己也声明未接）。
- **备注**：这是已声明的后续任务，不是秘密 bug；按“该有但没有”列入 MISSING。

### R896-MR-02 · P2 · DESIGN · `CallBudget.begin_call` 不预留预估 token、无锁：并发/流水两次 begin 就能批过 120/100

- **位置**：`src/model_roles.py:1469-1505`（`begin_call` 的 token 预检 1482-1483，然后只加 `per_sample_calls`/`calls_allowed`/`_in_flight`，不记 estimated_tokens；全文无 `threading`/`Lock`）
- **证据原文**：`if self.tokens_used >= self.max_total_tokens or self.tokens_used + estimated_tokens > self.max_total_tokens: return self._reject(sample_id, "token_budget_exhausted")`（1482-1483）；之后 `self.per_sample_calls[...] += 1; self.calls_allowed += 1; self._in_flight += 1`（1485-1487）。`tokens_used` 只在 `_add_tokens`（回执）里增加（1364-1369）。
- **触发条件**：两次 `begin_call(same_sample, estimated_tokens=60)` 在第一次 `record_*` 之前（并行线程，或先连续准入再回执的流水实现）；`max_total_tokens=100`。
- **复现**：`d1.allowed=True, d2.allowed=True`（合计预估 120 > 100）；随后 `record_success` 两次：第一次 ok，第二次 `token_budget_exhausted`，`tokens_used=120`——钱已花出去才在回执里判超。
- **影响**：并发下多个调用可以同时获准并实际产生消耗，token 预算被突破最多约 (并发数-1)*单次量；账本没有锁，计数/事件也可能竞态。当前未接线（见 MR-01），但一旦按设计接多线程第二意见/批量，这是预算治理失效。
- **修法**：`begin_call` 里为 `estimated_tokens` 做预留（`reserved_tokens += estimated_tokens`，回执时释放并结算实际）；并发路径加 `threading.Lock`（或用 `RLock` 包住 begin/record/stats）；或者在文档明确仅单线程使用并在集成处串行化。
- **测试建议**：两线程同时 begin(60) 在 total=100 下只能一个 allowed；回执释放预留后第三个才能进；`record_success` 实际 > 预估时正确补差/记账；并发统计总和不变量。
- **信心**：确认（有最小复现，单线程两次 begin 即可）。

### R896-MR-03 · P2 · BUG · 失败回执里 `per_call_token_cap_exceeded=True`，但统计计数器不增加

- **位置**：`src/model_roles.py:1461-1463`（`_failure_outcome` 设置 outcome 标志），`1524-1532`（只有 `record_success` 分支 `self.per_call_cap_exceeded_count += 1`）
- **证据原文**：`per_call_token_cap_exceeded=(self.per_call_max_tokens is not None and tokens > self.per_call_max_tokens)`（1461-1463）；`if self.per_call_max_tokens is not None and tokens > self.per_call_max_tokens: self.per_call_cap_exceeded_count += 1; return self._failure_outcome(..., reason="per_call_token_cap_exceeded", ...)`（1524-1532）。
- **触发条件**：`begin_call` 后 `record_failure(sample_id, reason="http_500", tokens=20)`，而 `per_call_max_tokens=10`（或 `record_timeout(tokens=20)` 同）。
- **复现**：`outcome.per_call_token_cap_exceeded == True`，但 `stats()["degradation"]["call_token_cap_exceeded_count"] == 0`，`failures_by_reason` 只有 `{'http_500': 1}`。
- **影响**：同一份审计数据里“这次调用超了单次 token 上限”与“超限计数=0”自相矛盾，报告/QA 统计少报超限。仅计数层不一致，不改变 ok/fallback。
- **修法**：在 `_failure_outcome` 里当 `tokens > per_call_max_tokens` 时也递增 `per_call_cap_exceeded_count`（`record_success` 的 cap 分支不再重复加），或统一把计数放到 `_add_tokens`/一个结算函数。
- **测试建议**：`record_failure`/`record_timeout` 各带超 cap tokens 一次，断言计数器加一、`per_call_token_cap_exceeded=True`；`record_success` 超 cap 仍只加一次。
- **信心**：确认（有最小复现）。

### R896-MR-04 · P2 · MISSING · 熔断没有冷却/半开：打开后只能手动 `reset_circuit()`；实现报告称有“冷却”

- **位置**：`src/model_roles.py:1421-1429`（`circuit_open = True`），`1611-1617`（唯一清除入口 `reset_circuit`）；类里没有任何时间戳/冷却字段
- **证据原文**：`if consecutive_hit or total_hit: self.circuit_open = True; self.circuit_open_count += 1; opened = True`（1426-1429）；`def reset_circuit(self) -> bool: """手动复位熔断（半开由接入层控制）；返回复位前是否处于打开状态。"""`（1611-1612）。旧实现报告 `reports/fusion/model_roles_registry.md:13` 写 “连续失败熔断/冷却与降级计数”。
- **触发条件**：连续失败达到 `max_consecutive_failures` 或 `total_failures` 达到 `max_total_failures`；随后没有任何人调 `reset_circuit()`。
- **影响**：一次短暂的 provider 抖动会让该角色在本进程生命周期内永久 `circuit_open`，所有后续 `begin_call` 都返回 `circuit_open` + 降级；没有“等 N 秒后半开试一次”的能力，和“冷却”描述不符。由于未接线（MR-01）现在只是库行为，但接入后就是实际功能缺口。
- **修法**：增加 `cooldown_s`/`opened_at`，`begin_call` 在冷却到期后允许一个半开探测（或自动 reset 连续失败计数但保留 total）；`reset_circuit` 保留手动入口；报告文字与实现对齐。
- **测试建议**：打开熔断→冷却前拒绝→冷却后一次 half-open 成功关闭/失败立即重开；时间用可注入 clock 测试。
- **信心**：确认（代码路径与报告文字核对）。

### R896-MR-05 · P2 · DESIGN · `record_success/failure/timeout` 不校验是否经过 `begin_call`，可 0 准入成功、同一准入回执两次

- **位置**：`src/model_roles.py:1509-1518`（`record_success` 只做参数校验后无条件 `calls_recorded += 1; if _in_flight > 0: _in_flight -= 1; _add_tokens(tokens)`），`1583-1587`（`record_failure` 同），`1595-1609`（`record_timeout` 委托）。
- **证据原文**：`self.calls_recorded += 1; if self._in_flight > 0: self._in_flight -= 1; self._add_tokens(tokens)`（1515-1518）；没有 `if self._in_flight <= 0: reject`，也没有 per-sample 已准入数。
- **触发条件**：集成代码漏调 `begin_call`（或异常路径提前回执后又正常回执），或同一准入调用 `record_*` 两次。
- **复现**：新建 `CallBudget(max_total_calls=2, max_total_tokens=100)` 后直接 `record_success("s", tokens=10, elapsed_s=0.1)` → `ok=True`，`calls_allowed=0, calls_recorded=1, tokens_used=10`。`begin_call` 一次后连续两次 `record_success` → 两次都 ok，`tokens_used=20, calls_recorded=2`，但只获准/扣过一次调用。
- **影响**：预算准入形同虚设：调用方可以绕过 per-sample/total call 限额；重复回执导致 usage/失败计数比真实调用翻倍（审计失真）。只有在正确按文档顺序调用时安全，但库没有强制。
- **修法**：`record_*` 先检查 `_in_flight > 0`（并做 per-sample pending 计数），否则抛 ValueError/返回结构化拒绝而非记成功；回执按 admission id 一一对应；异常路径用 try/finally 保证只结算一次。
- **测试建议**：无 begin 的 record_success/ failure/timeout 被拒绝且不改统计；同一 admission 第二次回执被拒绝；并发回执计数正确。
- **信心**：确认（有最小复现）。

## 旧审计复核（不重复已修）

- **r883 P2-11（append_ledger 并发断链）已修**：当前 `_LEDGER_LOCK`（634-637）用 `threading.Lock` 包住“读尾 hash→算→append+flush+fsync”（647-677）。不重复报；并发 append 的测试本次未另写，仅静态确认加锁范围正确。
- **r883 P2-12（dispatcher 错误/ledger 擦 key）部分已修**：`call_vision` 的 error 已过 `_scrub`（444），`_write_ledger` body 已过 `_scrub_obj`（985）；**残留**见 R896-MD-12（`text_preview`、QA 目录未 ignore、`describe()` 绝对路径、except 错误串未擦）。
- **r883 “build_backends_from_registry 用 `is_anthropic_endpoint(None, base_url)` 忽略 entry producer”**：registry schema 当前没有 provider 字段，以 base_url 判断 Anthropic 协议是唯一可用信号；不单列缺陷（仅保留观察）。
- 旧审计关于 “model_dispatcher 尚未接 server” 的背景已变化：server 只在 route preview 里 import `Dispatcher`（`app/server.py:3329` 起），实际 analyze 走 `dispatcher_llm_r884` 构造；`model_roles` 仍未接（MR-01）。

## 已读行号范围 / 未覆盖

### 全量逐行已读
- `src/model_dispatcher_r880.py`：L1–L1328（read 分段 1-300、301-600、601-900、901-1200、1201-1328；本次实际文件 1328 行）
- `src/model_roles.py`：L1–L1711（read 分段 1-280、281-560、561-840、841-1120、1121-1400、1401-1711；本次实际文件 1711 行）

### 为取证跨文件只读（非全量）
- `src/llm.py`：694-843（OpenAI 客户端 `_post`/`_content`）、882-955（Anthropic 构造/`_post`）、`_anthropic_image_payload`、`_count_call`、`_positive_int` 相关片段（grep/上下文）
- `src/dispatcher_llm_r884.py`：180-366（build_candidate_backends）、430-600（DispatcherLLM 调用路径）、800-830（ledger 环境变量）
- `src/job_runtime_r882.py`：1420-1527（build_dispatcher_analyze_fn；AdaptivePool 设计用法）
- `tests/test_model_roles.py`：1-1395 只读了 1396-2209（CallBudget 测试）；`tests/test_dispatcher_r880.py` 仅看测试名与关键断言（未逐行）
- `app/server.py`：3329-3384 相关 route_preview 片段（grep 上下文）
- `reports/fusion/qa/AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`：grep 命中 `model_dispatcher|model_roles|r880|ledger` 的段落
- `reports/fusion/model_roles_registry.md`：全文 33 行

### 未覆盖 / 局限
- 没有审 `src/llm.py`、`dispatcher_llm_r884.py`、`model_gateway.py`、`model_profiles_r888.py` 的全部行；仅按调用关系取证，别的文件里的 bug 留给各自审查员。
- 没跑真实网络/模型调用；所有后端调用均为 fake/scripted。没跑全量 pytest（只跑上述两个测试文件 343 passed）。
- 没审 UI 实际路由/策略保存界面；MR-01 “无提示”的 UI 面只按后端代码与 grep 判定。
- 没审 `.env`、没打印任何 key，因此“运行时 `.env` 是否启用了 `SAFETY_DISPATCH_LEDGER`”未确认（只按代码默认与读取点判定）。
- 没对 `adaptive concurrency` 的所有路径复现（MD-09 只复现共享 client 的 max_tokens 串值；`_client_obj` 初始化竞态为静态推断，未复现）。
- r883 之外的旧审计不重复；准确率指标不在范围。

## 复现脚本

- `D:\XHHinfo\tmp\audit_model_repro.py`：覆盖 MD-01～MD-10（local_only 远端、ledger 坏行、bytes MIME、describe JSON、残缺后端、cap 计数、预算超批、单候选无重试、health 不回写、client 竞态）
- `D:\XHHinfo\tmp\audit_model_repro2.py`：覆盖 MD-10（include_llm_settings 无 key）、MD-11（删尾/重算 hash 仍 verify ok）
- MR-03/MR-05 的复现为单行 `python -c`（见上文）；MR-04 为静态代码+报告文字核对。
- R896-MD-13 的复现为单行 `python -c`（见上文，`_is_local_url` → LocalBackend → local_only selected）。

> 说明：本次没有修改 app/src/ui/tests，没有提交、没有删除任何数据；以上均基于 2026-12-21 的当前工作树。
