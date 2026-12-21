# P2_FIX_audit-model_r896 — audit-model 16 条 P2 收尾

- 日期：2026-12-22（Asia/Shanghai）
- 修复员：audit-model
- 依据：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-model — 16 条`
- 写范围：仅 `src/model_dispatcher_r880.py`、`src/model_roles.py` + `tests/test_p2_audit_model_r896.py`（新回归）；**未动** app/server.py、ui/index.html、src/llm.py、src/dispatcher_llm_r884.py、src/pipeline.py、model_gateway.py 等其它 owner 文件；未 commit / 未重启 / 未删数据 / 未联网调模型 / 未打印 key；pytest **未设** `PYTHONIOENCODING`。
- 结论：**16/16 逐条落账：fixed 14，already_fixed 1，wontfix 1，handoff 0，静默丢弃 0。**

## 总表

| ID | 状态 | 一句话 | 关键位置 | 回归 |
|---|---|---|---|---|
| R896-MD-02 | fixed | bytes 按 magic bytes 取后缀（PNG→.png、WebP→.webp…），Windows 补 mimetypes webp；data URI/media_type 不再一律 jpeg | dispatcher `:219-255, 75` | `test_md02_bytes_image_suffix_and_data_uri_use_real_mime` |
| R896-MD-03 | fixed | ledger 坏行转 `_broken` 不抛；verify 结构化失败；append 遇坏尾拒绝追加不悄起重链 | dispatcher `:704-760, 783-826` | `test_md03_ledger_bad_rows_are_reported_not_raised` |
| R896-MD-04 | fixed | `describe()` 的 `candidates` 只留名字，详情放 `candidate_details`；可 `json.dumps` | dispatcher `:1200-1210` | `test_md04_describe_is_json_serializable_and_keeps_details` |
| R896-MD-05 | fixed | 残缺/non-dict 自定义后端返回归一为 `ok=False/unknown`，不再 KeyError | dispatcher `:1043-1088` | `test_md05_partial_or_bad_backend_return_never_raises` |
| R896-MD-06 | fixed | 调度失败回写 `backend.health=down` + 60s 冷却；到期恢复/再探，成功标 ok；`failure_cooldown_s=0` 关闭健康回写 | dispatcher `:887-940, 1086-1088, 943-944` | `test_md06_failed_backend_gets_down_and_short_circuits_until_cooldown` |
| R896-MD-07 | fixed | `build_backends_from_registry` 消费 `last_health.status`（VALID_HEALTH → health），down 被 excluded、ok 排在 unknown 前 | dispatcher `:1332-1341, 1397/1405/1410` | `test_md07_registry_last_health_is_used_for_exclusion_and_ranking` |
| R896-MD-08 | **wontfix** | 有意 fail-fast：每候选只调一次、不原地退避；已澄清 `_tune_client` 误导注释；未改语义 | dispatcher `:332, 861-870` | `test_md08_single_candidate_fail_fast_is_documented_behavior`（守卫） |
| R896-MD-09 | fixed | client 缓存改 thread-local；并发线程不再共享可变 `max_tokens`/`reasoning_effort` | dispatcher `:409-421, 535-560, 597-615` | `test_md09_concurrent_threads_do_not_share_mutable_client_max_tokens` |
| R896-MD-10 | fixed | `include_llm_settings` 的无 key 远程 settings 后端在 `require_key=True` 下跳过并写 skipped；local 不跳 | dispatcher `:1350-1368` | `test_md10_include_llm_settings_respects_require_key` |
| R896-MD-11 | fixed | 可选 `SAFETY_DISPATCH_LEDGER_HMAC_KEY` 签链（hash_alg=hmac-sha256）；`verify_ledger` 支持 `expected_entries/expected_hash` 外部锚点；新增 `ledger_anchor` | dispatcher `:683-702, 783-831` | `test_md11_hmac_chain_and_external_anchor` |
| R896-MD-12 | fixed | 默认 ledger 移 `tmp/`（gitignore `/tmp*/`）；`text_preview`→`text_sha256`；describe/ledger 只回相对/文件名；`_write_ledger` error 走 `_scrub` | dispatcher `:131, 1157-1199` | `test_md12_ledger_default_tmp_no_text_preview_display_path_and_error_scrub` |
| R896-MD-13 | already_fixed | 前序 fix-model-r896 已修：`_is_local_url` 改 `ipaddress.is_loopback/unspecified`，local_only 校验 base_url；本轮复测 | dispatcher `:1024-1044` | `test_dispatcher_r896_local_only_fix.py` + 本轮 `test_md13...` |
| R896-MR-02 | fixed | `CallBudget` 全方法 RLock；`begin_call` 预留 estimated tokens（reserved+pending），第二次 begin(60)/100 被拒；stats/audit 增 reservations/cooldown_s | roles `:1233-1244, 1302-1306, 1497-1545, 1724-1746` | `test_mr02_estimates_reserve_tokens_and_overcommit_is_rejected`; `test_mr02_concurrent_begin_record_is_serialized` |
| R896-MR-03 | fixed | per-call cap 计数移入 `_failure_outcome`，失败回执 flag=True 时计数器也 +1；成功路径仍只 +1 | roles `:1444-1456, 1580-1588` | `test_mr03_failure_receipt_counts_per_call_token_cap_exceeded` |
| R896-MR-04 | fixed | `cooldown_s=30` + `_circuit_opened_at` + `_maybe_half_open`：到期放一次半开探测，失败立即重开、成功清零；手动 reset 清状态 | roles `:1302-1306, 1497-1505, 1454-1460, 1640-1661` | `test_mr04_circuit_cooldown_half_open_then_reopen_or_success` |
| R896-MR-05 | fixed | 回执先 `_take_admission`：无对应 sample 准入抛 ValueError 且不记统计；同一准入不能回执两次 | roles `:1507-1518, 1554-1560, 1630-1636` | `test_mr05_receipts_require_matching_admission_and_reject_double_receipt` |

## 改法细节

### MD-02 · bytes 图片 MIME

- 新增 `_image_suffix_for_bytes(data)`：PNG magic `\x89PNG\r\n\x1a\n`→`.png`；JPEG→`.jpg`；GIF87a/89a→`.gif`；`RIFF....WEBP`→`.webp`；`BM`→`.bmp`；TIFF→`.tif`；未知默认 `.jpg`。
- `as_image_path` 的 `mkstemp` 后缀改为嗅探结果。
- 额外补 `mimetypes.add_type("image/webp", ".webp")`（本机 Windows `guess_type('x.webp')` 返回 None，会导致 data URI 仍回退 image/jpeg；同时 `llm._anthropic_image_payload` 也用 mimetypes，所以一并在本文件注册）。
- 测试同时断言 OpenAI data URI 为 `data:image/png;base64,` 与 Anthropic `source.media_type == image/png`。

### MD-03 · ledger 坏行

- `read_ledger` 先 `read_bytes`、按 `\n` 切（保留物理行号），`_decode_ledger_entry` 捕获 `UnicodeDecodeError`/`JSONDecodeError`/非 dict，返回 `{"_broken": True, "_line": n, "_reason": "invalid_utf8|invalid_json|not_object", "_raw": ...}`；读 OSError 返回 `_broken/read_error`（不抛）。
- `verify_ledger` 对 `_broken` 返回 `ok=False, broken_at=index, reason=第 n 行…`；`hash_alg` 未知/缺 HMAC 密钥也结构化失败，不 crash。
- `append_ledger` 读尾：尾行非 UTF-8/非法 JSON/非对象 → `ValueError("台账尾行损坏/不是 JSON 对象，拒绝追加")`，不写文件、不改 hash；正常行为照旧。**此项会让以前“坏尾仍可 append”的行为改为显式失败。**

### MD-04 · describe JSON

- `candidates: [b.name ...]`，`candidate_details: [b.describe()...]`，`order` 不变。
- 未改 `DispatcherLLM.candidates()` 的 dict 结构（那是别的 owner 文件）。

### MD-05 · 残缺后端返回

- 循环里把 `attempt` 归一：非 Mapping → `{"ok": False, "error_kind": "unknown", ...}`；`ok` 用 `attempt.get("ok")`；`error_kind/error_kind_zh/error/latency/backend/kind/model/text/data/usage` 全部 `.get` 默认。
- `error` 一律 `_scrub(str(error), self._secrets())[:500]`（顺带修自定义后端 error 回显 key 的边界）。
- 成功时 `text/data/usage` 仅当类型合适才用；失败不 break（仍按候选顺序）。

### MD-06 · health 回写与短熔断

- `Dispatcher.__init__` 新参数 `failure_threshold: int = 1`, `failure_cooldown_s: float = 60.0`（`<=0` 代表关闭这套健康回写/短熔断，保持旧排序语义；`test_llm_r896_fixes.py` 用 0）。
- `_record_backend_failure`: 连续失败计数达标 → 记 `_health_restore[id]=(backend, previous_health, until)`、`backend.health="down"`。
- `_restore_expired_health` 在 `candidates()` 入口：到期恢复 previous health 并清栈；`_record_backend_success` 清状态并标 `"ok"`。
- 这样批量任务首个 429/超时后，下一帧候选会跳过该后端（冷却内），到期后再探；不再每次都先撞坏候选。
- 状态是 Dispatcher 实例内、进程内；别的 Dispatcher 实例/重启不共享。

### MD-07 · registry last_health

- 局部 helper `_registry_health(entry)`：`last_health` 为 Mapping 且 `status.lower()` 在 `VALID_HEALTH` 才采用；否则 `"unknown"`。三处构造（Anthropic/OpenAI/Local）均改用。
- `Dispatcher.candidates()` 现有的 UNUSABLE_HEALTH 排除与 health_rank 因此真正生效：down 被 excluded、ok 先于 unknown。
- 说明：`last_health` 是 registry 快照，可能过期；本轮没有做 checked_at 过期判定（若需要可后续加）。

### MD-08 · wontfix 理由（不静默）

- `Dispatcher` 文档本来就把 `max_attempts` 定义为候选数预算（不是单后端重试次数）；`_tune_client` 关掉 `llm.py` 的 retry 是为了超时尽快让位，单候选直接 human_review 是防拖死的人的确定性选择，不是代码失灵。
- 仅改 `_tune_client` 的误导段落（原“重试策略归调度器”改为“调度器不做同后端重试/退避，每候选一次，fail-fast”），使其与代码/`Dispatcher` 文档一致。没有自行加退避（会改变 429/超时语义、重新引入长睡和大量既有断言变更）。如产品要重试，应单独立项加 `retry_per_candidate`/`Retry-After` 并更新预算口径。
- 测试 `test_md08_single_candidate_fail_fast_is_documented_behavior` 守卫当前设计。

### MD-09 · client 缓存并发

- `VisionBackend.__init__`：`self._client_local = threading.local()` + `_cached_client()`/`_cache_client()`；`_client_obj` 保留仅兼容，不再读写。
- `OpenAICompatBackend.make_client` / `AnthropicBackend.make_client` 改用 `_cached_client()`/`_cache_client()`。
- 每线程独立 client，因此 `invoke` 对 `client.max_tokens`/`reasoning_effort` 的写入不再串到另一线程；同一线程仍是原缓存语义（`test_openai_compat_backend_honors_timeout_and_single_attempt` 通过）。

### MD-10 · require_key × settings

- `include_llm_settings` 分支 append 前：若 `require_key=True` 且 `settings_backend.kind != "local"`，用 `settings_backend.resolve_api_key(env)` 看是否有 key；无 → `skipped.append({"id": "settings_llm", "reason": "settings 当前模型无 API key（require_key=True 先跳过）"})` 且不 append。
- local settings（loopback）不受 require_key 影响；有 key 的 settings 照旧插最前并参与 (base_url,model) 去重。

### MD-11 · HMAC + 外部锚点

- 新环境变量 `SAFETY_DISPATCH_LEDGER_HMAC_KEY`（可选；不设则新条目 `hash_alg="sha256"`，旧链还能验）。
- `append_ledger` 写 `hash_alg` 到 body 并纳入 hash，再用 `_ledger_digest`：sha256 / hmac-sha256。
- `verify_ledger(path, expected_entries=None, expected_hash=None)`：复算按每条的 hash_alg；hmac 条目缺密钥 → 失败；末尾对比外部锚点（条数/尾 hash）。
- 新 `ledger_anchor(path)` → `{"entries": N, "hash": 最后 hash}`，调用方可另存（例如报告/外层清单）再传回 verify。
- 仍不是“绝对防删尾”：没有外部锚点就仍只 tamper-evident；要防删尾必须存锚点。这一点写进 docstring 和本报告。

### MD-12 · ledger 落点/隐私

- `LEDGER_PATH = ROOT / "tmp" / "dispatcher_ledger_r880.jsonl"`（.gitignore `/tmp*/` 已确认忽略该路径；未改 .gitignore）。
- `_write_ledger` body：删 `text_preview`，改 `text_sha256 = _sha256(text)[:16]` + 已有 `text_chars`；正常情况下仍只存调度审计，不存正文。
- 新 `_ledger_display_path()`：路径在 ROOT 下给相对 POSIX，仓外只给文件名；`describe()["ledger"]` 与 `_write_ledger` 返回的 `path` 都用它；`routing_log["ledger"]["path"]` 不泄露绝对路径。
- `_write_ledger` except 的 error 现在 `_scrub(... self._secrets())[:200]`。
- 未动 `.gitignore`、未删旧 QA 目录下已存在 ledger（不删数据）。

### MD-13 · already_fixed

- 前序 fix-model-r896 已把 `_is_local_url` 改为 `ipaddress` loopback/unspecified、candidates local_only 校验 base_url、LocalBackend 空 base_url 归一。本轮未改逻辑；新文件 `test_p2_audit_model_r896.py` 增加 `test_md13_already_fixed_spoofed_127_host_is_not_local` 复测。
- **未重复改**，只给证据链接：`tests/test_dispatcher_r896_local_only_fix.py`（25 passed）与上方测试。

### MR-02 · CallBudget 预留与锁

- `import threading/time`, `_budget_locked`（RLock）；`begin_call`, `record_success`, `record_failure`, `record_timeout`, `reset_circuit`, `stats`, `audit_fragment`, `snapshot` 全部加 decorator。`record_timeout` → `record_failure` RLock 可重入。
- 字段：`_reserved_tokens`, `_pending_estimates: Dict[str,List[int]]`, `_lock`。
- `begin_call` 预检：`tokens_used >= max_total_tokens or tokens_used + reserved + estimated > max_total_tokens` → reject `token_budget_exhausted`；通过后 `_reserved_tokens += estimated`，该 sample 的 pending 队列 append estimate。
- 回执 `_take_admission` 弹出一条 estimate、减 reserved/`_in_flight`。`remaining_tokens` 仍维持原口径 `max_total - tokens_used`（未把 reserved 算进 CallDecision，避免破坏既有 contract/断言）；真实可用由 admissions 用 reserved 判断。`stats()["reservations"]` 明示当前预留。
- 限界：若调用方 `estimated_tokens=0`，token 仍无法前置预留，只能在回执 `_add_tokens` 后抓到超限（这是 estimate 接口的固有限制，已记录）。

### MR-03 · 失败 cap 计数

- `_failure_outcome` 计算 `cap_exceeded = per_call_max_tokens is not None and tokens > per_call_max_tokens`，为真就 `per_call_cap_exceeded_count += 1`，并以同一布尔填 `CallOutcome.per_call_token_cap_exceeded`。
- `record_success` 的 per-call 分支删除原来的单独 `+=1`，避免成功超限双计；timeout 且 tokens 超 cap 时现在也计数（与 flag 对齐）。

### MR-04 · 冷却/半开

- 构造参数 `cooldown_s: float = 30.0`（`from_role` 也可传/默认 30）；`_nonneg_seconds` 校验。`_circuit_opened_at` 在 `_failure_outcome` 开路时 `time.monotonic()`。
- `begin_call` 开头 `_maybe_half_open()`：若 circuit_open 且距 opened_at ≥ cooldown_s → `circuit_open=False`, `_half_open_probe=True`, `consecutive_failures=0`，发 `circuit_half_open` 事件；半开期间若还有 in_flight 则 `_reject(...,"circuit_open")`，只放一个探测。
- 探测失败：`_failure_outcome` 见到 `_half_open_probe` → 立即 `circuit_open=True`、`circuit_open_count += 1`、重新记 opened_at。成功：`_half_open_probe=False`，consecutive_failures 已清零。
- `reset_circuit` 清 opened_at/_half_open_probe；`stats()["cooldown_s"]` 暴露（未改 `limits/circuit/usage` 的既有键值）。
- 既有 `max_consecutive_failures`/循环测试仍通过（默认 30s 内立即 begin 仍被拒）。

### MR-05 · 回执必须有准入

- `_take_admission(sample_id, action)`：无 `_pending_estimates[sample_id]` → `ValueError("no admitted call ... call begin_call first")`，不修改 calls/tokens/统计。
- `record_success`/`record_failure` 先 `_take_admission` 再 `calls_recorded +=1`、`_add_tokens`；`record_timeout` 转给 `record_failure` 同样受约束。回执一次弹一次，第二次抛错。
- 有效参数校验仍先做（避免无效参数误消耗准入）；非法调用不改变统计的既有测试保持。

## 验证

- 新回归：`tests/test_p2_audit_model_r896.py`，**19 条 passed in 0.24s**（含 MD-02..MD-13 与 MR-02..05，MD-08 为设计守卫）。
- 既有：`tests/test_model_roles.py` 295 passed（未因 RLock/预留/回执 guard 改动失败）。
- **宽回归 17 个文件**（原始输出 `reports\fusion\qa\p2_tests_audit-model.txt`，pytest 未设 PYTHONIOENCODING）：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_p2_audit_model_r896.py tests\test_model_roles.py tests\test_dispatcher_r880.py tests\test_dispatcher_r896_local_only_fix.py tests\test_fix_mr01_r896.py tests\test_wiring_mainpath_r884.py tests\test_pipeline_fixes_r896.py tests\test_safety_agent.py tests\test_llm_r896_fixes.py tests\test_llm_retry.py tests\test_llm_error_decode.py tests\test_speed_pipeline.py tests\test_profiles_wiring_r893.py tests\test_model_profiles_r888.py tests\test_profiles_security_r896.py tests\test_model_gateway_r816.py tests\test_job_runtime_r882.py -q --no-header -p no:cacheprovider --color=no
```

- **659 passed in 38.05s**（exit 0）。

### “先红后修”顺序说明（如实）

- 本轮先按 P2_TRIAGE 做了源码修复、后写 `test_p2_audit_model_r896.py`；没有保存“旧代码下新测试红灯”的独立原文（不冒充有）。**修复前最小复现证据**来自审查阶段（2026-12-21）的 `D:\XHHinfo\tmp\audit_model_repro.py` / `audit_model_repro2.py` 及 `code_audit_r896_model.md`（例：PNG bytes 被标 `data:image/jpeg;base64,...`、ledger `[]` 触发 AttributeError、`json.dumps(describe())` TypeError、残缺后端 KeyError、dispatch 失败后 health 仍 ok、并发 max_tokens `[11,11]`、require_key 下 settings_llm 仍入选、删尾后 verify 仍 True 等）。
- 新测试首次跑出现 4 条测试自身错误（把 `CallOutcome` 当 dict 下标、Windows `.webp` mimetype 为 None）：已改测试访问属性并补 mimetypes 注册；之后 `19 passed`。
- 宽回归第一次跑出现 7 条 related 失败：1 条因为 `tests/test_llm_r896_fixes.py` 用 `failure_cooldown_s=0` 期望关闭短熔断（已把 0 明确为关闭健康回写，复测通过）；6 条 `test_llm_retry.py` 当时受 audit-llm 正在改 `src/llm.py` 影响（未动其文件），重跑通过。最终 659 passed。

## 影响 / 边界（不静默）

- **MD-06** 默认开启短熔断（60s 阈值 1 次）：一次失败后 60 秒内同一 Dispatcher 的下一次候选会跳过该后端；需要旧行为的调用方可传 `failure_cooldown_s=0`（测试 `test_llm_r896_fixes.py` 已这样传）。成功调用会把 health 标 `ok`，可能改变同批后续排序（是预期修复）。
- **MD-07** 直接读 registry 的 `last_health` 快照；过期的 `needs_key`/`down` 可能仍排除（本轮未做 checked_at 过期重探）。
- **MD-08** 不改 fail-fast；如要重试需产品/预算口径另定（未做）。
- **MD-11** 默认不设 HMAC 密钥，仍可与旧台账兼容；要防重算需设 `SAFETY_DISPATCH_LEDGER_HMAC_KEY`，要防删尾还需把 `ledger_anchor()` 另存外部再传 `expected_entries/expected_hash`。两者都**没有**由代码自动永久保存锚点。
- **MD-12** 旧台账文件不会自动迁移；默认路径变 `tmp/`，已有 `reports/fusion/qa/dispatcher_ledger_r880.jsonl` 不删除。没有改 .gitignore。/  `text_preview` 字段被移除，无代码消费者（全库 grep src/app/ui 无命中）。
- **MR-02** token 预留基于调用方传入的 `estimated_tokens`；默认 0 时不预留、只能在回执后判超。并发锁仅进程内（RLock），不跨进程；`remaining_tokens` 仍为未扣 reserved 的旧口径。
- **MR-04** 冷却/半开为进程内账本（无跨进程状态）；默认 cooldown 30s。manual `reset_circuit` 不受冷却限制。
- **MR-05** 现在不 `begin_call` 直接 `record_*` 会抛 `ValueError`（API 更严格）；这是有意的 fail-closed，调用方应先 begin。
- 未改源码外的任何 owner 文件；未处理其它 owner 的 P2。

## 文件清单

- 修改：`src/model_dispatcher_r880.py`（MD-02..07、09..12；MD-08 仅澄清注释；未改 MD-13 逻辑）
- 修改：`src/model_roles.py`（MR-02..05）
- 新增：`tests/test_p2_audit_model_r896.py`
- 产出：`reports/fusion/qa/p2_status_audit-model.json`、`reports/fusion/qa/P2_FIX_audit-model_r896.md`、`reports/fusion/qa/p2_tests_audit-model.txt`
- 既有（未改）：`tests/test_dispatcher_r896_local_only_fix.py`、`tests/test_fix_mr01_r896.py` 等作为回归。

---

## 追加（2026-12-22 02:18）：LLM-07 上游 handoff — attempts[] 摘要补 usage

- 来源：audit-llm 在 `p2_status_audit-llm.json` 的 LLM-07 `handoff`：`src/dispatcher_llm_r884.py` 的 `_attempt_usage` 已能从 attempt 摘要取 usage 并逐条 `_record_usage`，但上游 `src/model_dispatcher_r880.py` 的 attempts[] 摘要没带 usage，真实单图路径拿不到失败尝试的用量。
- 范围：只改 `src/model_dispatcher_r880.py` + `tests/test_p2_audit_model_r896.py`；未改 `dispatcher_llm_r884.py`/`llm.py`（audit-llm 已修其本文件侧）。
- 改法：`dispatch_vision` 在 attempts.append 前对 `attempt.get("usage")` 做 `dict(...) if Mapping else {}`，并把 **`"usage": attempt_usage`** 写入每条 attempts 摘要（包括失败 parse/空正文和异常路径；异常/非 Mapping 后端为 `{}` 键）；成功路径的 `result.usage` 仍取 chosen 那次、逻辑不变。下游 `_attempt_usage` 用 `_norm_usage` 把原始 prompt/completion 或 input/output 统一为 prompt/completion/total 后按模型 `_record_usage`；`routing_summary()["usage"]` 的合计与 `usage_log` 逐条都含失败尝试。
- 先红后绿：先把 3 条新测试写进 `tests/test_p2_audit_model_r896.py`，未改源码时 `pytest tests\test_p2_audit_model_r896.py -q` → **3 failed, 19 passed in 1.34s**（失败：失败尝试 attempts 无 usage 键；DispatcherLLM usage 只合计成功那笔 10/5/15，缺失败 100/20/120；异常 attempt 无 usage 键）。加 usage 后新文件 22 passed。
- 关键测试：
  - `test_llm07_attempts_summary_carries_usage_for_failed_and_successful_tries`：mixed failed(parse, usage 100/20)+success(10/5) → attempts[0].usage 与 attempts[1].usage 都在，routing_log.except 同样带 usage，result.usage 仍只 chosen 的 10/5；
  - `test_llm07_dispatcher_llm_accumulates_failed_parse_attempt_usage`：真实 `Dispatcher` + `DispatcherLLM` 端到端 → `routing_summary().usage` prompt 110 / completion 25 / total 135，`usage_log` 为 `[("m-bad",120),("m-good",15)]`，`calls_with_usage==2`；
  - `test_llm07_exception_attempt_summary_still_has_usage_dict`：call_vision 抛异常 → attempts[0]["usage"] == {}（键存在，不抛）。
- 回归（原始输出追加在 `p2_tests_audit-model.txt` 末尾）：`tests/test_p2_audit_model_r896.py`（22）、`tests/test_p2_llm_r896.py`（20，含 LLM-07 两条）及此前 17 个相关文件，最终 **682 passed in 40.35s**（exit 0）。
- 边界：usage 是各 backend 自己返回的字段（`VisionBackend.call_vision` 在 invoke 抛异常前拿不到 usage → `{}`）；nothing fabricated/estimated。`p2_status_audit-model.json` 已追加 LLM-07 `status="fixed"`（共 17 条，原 16 条状态不变）。

---

## 追加（2026-12-22 02:29）：PREFS-14 上游 handoff — model_policy 真正影响候选选择

- 来源：`p2_status_audit-prefs.json` 的 PREFS-14 `handoff`：`preferences_r885` 的 `model_policy` 无人消费，`_notes` 却称由调度层解释，设置静默无效。audit-prefs 本轮已完成，允许 model/调度 owner 为闭环做最小改动。
- 改动文件：`src/model_dispatcher_r880.py`、`tests/test_p2_audit_model_r896.py`、`configs/ux_preferences.json`（仅 `_notes.model_policy` 文案，**未改** `DEFAULTS`、`preferences_r885.py` 或 ui；`model_policy` 仍默认 `auto`）。
- 新增消费者：
  - `MODEL_POLICIES = ("auto", "cheap", "quality")`；`normalize_model_policy(value)`（大小写/空白归一，其它值→auto）；`load_model_policy_preference()`（懒 import `preferences_r885`，`prefs.load()`；缺文件/坏 JSON/非法值/任何异常→auto；**fail-open**，不抛）。
  - `Dispatcher.__init__(..., model_policy: str | None = None)`：未传=从 preferences 读取；显式传参优先（便于 dispatcher_llm/测试注入）。`candidates()` 开头会重读 preferences（未显式传参时），所以缓存 pipeline 里长存的旧 Dispatcher 也能感知设置修改；`Dispatcher.model_policy` 与 `describe()["model_policy"]` 反映当前生效值，`routing_log["model_policy"]` 也记录。
  - 排序：原键 `(tier, health_rank, cost_rank, order)` 在 **auto** 下逐项不变；policy 的硬约束（local_only/api_only/local_first/local_only 回环校验）仍先过滤；health 不可用/down 仍排除。
    - **cheap**：`(health_rank, cost_rank, tier, order)` → 健康优先，然后成本档 `free_local(0) → free_api(1) → paid_api(2) → 未知(3)`，同成本再按 locality 层级；可用时比 auto 更早用免费本机/免费 API（可越过 auto 的云端主路）。
    - **quality**：`(tier, health_rank, quality_rank, order)` → 保留 locality 策略层级（不会用 quality 覆盖 local_first / local_only / api_only）；同层健康优先，再 paid_api 高档优先、free_api、free_local、未知 cost_tier 最后（**不会因取负把未知档误排第一**）。当前后端无独立质量分，成本档只是保守代理，**不代表准确率保证**——已写入 config note。
- 先红后绿：先加 3 条 PREFS-14 测试（未改源码时 `pytest tests\test_p2_audit_model_r896.py -q` → **3 failed, 22 passed in 0.64s**；缺 `load_model_policy_preference` 且 cheap/quality 不改变选择）。实现后新文件 **25 passed in 0.44s**。
- 关键测试（`tests/test_p2_audit_model_r896.py:552/578/605`）：
  - `test_prefs14_model_policy_changes_candidate_order_cheap_quality_auto`：真实写临时 `ux_preferences.json`（monkeypatch `preferences_r885.DEFAULT_PATH`）→ auto `[free_api,paid,local]`；cheap `[local,free_api,paid]`；quality `[paid,free_api,local]`；同一 long-lived `live` Dispatcher 在文件改后 `candidates()` 也立即按 cheap/quality 排序；显式 `model_policy="cheap"` 覆盖 preferences。
  - `test_prefs14_missing_or_invalid_preferences_fail_open_to_auto`：缺文件、非法值 `turbo-unknown`、坏 JSON、显式非法值均→ auto 原选路，不崩。
  - `test_prefs14_policy_tier_still_bound_local_only_and_quality_keeps_tier`：`local_only` 仍只选中回环 local；`local_first + quality` 仍 local 先于 API（只同层 paid 优先）。
- 回归（原始输出追加在 `p2_tests_audit-model.txt`）：新文件 25 + prefs 两套（`test_prefs_cost_r885.py`、`test_p2_prefs_r896.py`）+ 之前 18 个相关文件，**777 passed in 47.92s**（exit 0，未设 PYTHONIOENCODING）。
- `p2_status_audit-model.json` 已追加 PREFS-14 `status="fixed"`（共 18 条；原 17 条不变）。未 commit、未重启、未改 ui。
- 边界/取舍：quality 的“质量”只能代理（无模型质量评分）；cheap 会让 auto 下本机免费后端早于云端（用户显式选了省钱的偏好）；model_policy 每次 candidates 重读 preferences 有很小文件 I/O（约 2.7KB 本地 JSON，可接受）；显式构造参数则固定不重读。未知/非法 model_policy 一律 auto，不阻止原选路。

---

## 追加（2026-12-22 02:51）：P1 MR-01 最终收尾（不在 P2 计数内）

- 复核当前代码后**不把 perception.primary 接成 shadow reviewer**：它是主感知角色，当前主报告来自既有 `self.llm`，从未执行 primary 的情况下不能拿它的元数据给 review.secondary 发独立证据许可。真正接 primary 主感知会改变主 verdict 契约，与“只 shadow”冲突。
- 改动：`src/dispatcher_llm_r884.py` 的 builder 错误信息/docstring 明确 primary 非 shadow reviewer；`SecondaryReviewRuntime` 加 `_primary_source_wired=False`，`_independence` 未接 primary 恒 False 并补 `primary_role_not_wired_or_not_enabled`，allowed 需非空 reasons，缺失时补 `independence_reasons_missing`/`independence_not_established`；`src/model_roles.py` 的 `independent_evidence_allowed` 额外要求非空 reasons。新 `tests/test_p1_mr01_final_r896.py` 7 用例锁默认 off/primary 拒绝无 runtime/同模型与无理由不得独立/异常 fail-open 且 finding 不变。
- 回归 11 相关文件 **480 passed in 10.52s**（未设 PYTHONIOENCODING）；原始输出 `fix_mr01_r896_pytest.txt`；完整记录见 `FIX_MR01_r896.md` 追加节。`p2_status_audit-model.json` 仍 18 条（MR-01 是 P1，不混入 P2 计数）。
