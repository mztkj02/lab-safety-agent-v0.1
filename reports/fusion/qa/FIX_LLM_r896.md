# FIX_LLM_r896 — LLM-01/02/03/04 + PT-01 修复报告

- 修复人：`audit-llm`
- 时间：2026-12-21 22:25–22:42 +08:00
- 范围：`src/llm.py`、`src/dispatcher_llm_r884.py`、`src/prompt_templates.py` + 测试
- **未改** `src/model_dispatcher_r880.py`（audit-model 的 local_only host 校验由该 owner 修）、`app/server.py`（audit-server-4 独占）；未 commit、未重启、未删数据、未发真实模型请求。
- 原始 pytest 输出：`reports/fusion/qa/fix_llm_r896_pytest.txt`（前段 RED，后段 GREEN；共 291 行）
- 新增回归：`tests/test_llm_r896_fixes.py`（16 个 case，修前 12 failed / 4 passed → 修后 16 passed）

## 1. 结果总表

| ID | 等级 | 原问题 | 修复 | 关键位置 | 状态 |
|---|---|---|---|---|---:|---|
| LLM-01 | P1 | 复用同一 Pipeline 后 routing/usage/fallback 串入后续报告并重复记账 | `routing_summary()` 改为“本轮窗口”：默认消费清空，pipeline 每次 analyze 末调用一次即只取本轮；累计 `calls` 仍保留 | `src/dispatcher_llm_r884.py:509-557` | 已修 |
| LLM-02 | P1 | `extract_json` 有多个 JSON 围栏块时取第一个，与文档（取最后一个）相反 | 围栏块按倒序进入候选 | `src/llm.py:335-336` | 已修 |
| LLM-03 | P1 | 多图直连绕过 `local_only`，用 settings 的云端模型 | 多图只取 Dispatcher 策略/健康筛选后的首个后端，用 `backend.make_client()`；无候选 fail closed | `src/dispatcher_llm_r884.py:649-704` | 已修 |
| LLM-04 | P1 | 非法 policy 静默回退 `auto`（云端优先） | 非空非法 `normalize_policy` 直接 `ValueError`；仅空/缺省用 auto | `src/dispatcher_llm_r884.py:117-124` | 已修 |
| PT-01 | P1 | 新建同名用户模板静默覆盖旧模板，UI 仍报成功 | 新建（无 `template_id`）同名 → `PromptTemplateError`，不写盘/不覆盖；显式 `template_id` 才允许更新；copy 显式 name 同样拒绝覆盖 | `src/prompt_templates.py:383-389` 等 | 已修 |

**未修（不在这轮指派内）**：LLM-05（错误体/适配器旁路密钥回显）、LLM-06（跨源 302 鉴权头）、LLM-07（失败 attempt usage 丢失）、LLM-08（build_vision_llm 忽略 settings）、LLM-09（Anthropic 显式覆盖/位置参数残留）、LLM-10（get_llm 构造异常吞成 Mock）、PT-02/03/04。原始审计报告 `code_audit_r896_llm.md/.json` 仍保留这些条目与快照行号。

## 2. 逐项改法

### LLM-01 — routing_summary 改为按轮消费

- 原实现：`routing_logs`、`usage_log`、`_usage_totals` 在 `DispatcherLLM` 生命周期内只追加；`routing_summary()` 每次返回全量。`PipelinePool` 复用同一 `SafetyAnalysisPipeline`/`DispatcherLLM`，所以第 2 份报告带第 1 份的 calls/usage/failed/fallback，server 还会把整段 `usage_log` 重复记入 cost ledger。
- 修复：`routing_summary(self, *, consume: bool = True)` 在锁内对 `routing_logs`、`usage_log`、`_usage_totals`、`_model_used`、`_fallback_used` 取本轮快照，随后（默认）清空这些“本轮窗口”。`self.calls` **不清零**，pipeline 的 `model_calls = calls - calls_before` 仍为累计差值语义。`fallback_used` 的快照用重置前的标志，`failed_calls`/`route` 只来自本轮 `routing_logs`。
- 为何无需改 pipeline：`src/pipeline.py:241` 只在构建报告时调用一次 `routing_summary()`；当前仓库没有其它生产调用点（server 只消费 `report.config.dispatch`）。`consume=False` 供只读查看，不切窗口。
- 测试：`test_routing_summary_is_per_run_and_resets_sticky_fallback`（第一次 primary 429→backup 成功，summary `fallback_used=True`、37 tokens；消费后第二次 primary 成功，`fallback_used=False`、`attempts_total=1`、15 tokens）、`test_routing_summary_without_new_call_is_empty`（无新调用时返回 0 而非旧数据）。
- 风险/使用注意：**`routing_summary()` 现在是会改变窗口的读取**（默认 consume）。以后若新增 UI“查看路由”之类调用，必须 `consume=False`，否则会把当前报告窗口取走。
- 行为边界：修复前新测试红；修复后 231 个相关测试含 `test_wiring_mainpath_r884` / `test_profiles_wiring_r893` 的 usage/server 集成全过。

### LLM-02 — extract_json 多围栏取最后一个

- 改法：`candidates = [m.group(1) for m in reversed(list(JSON_BLOCK_RE.finditer(text)))]`（原来正序）。之后仍是整段 text、再倒序配平对象，行为保持。
- 测试：`test_extract_json_prefers_last_fenced_block`：示例块 `{"example":1}` 在前、正式 `{"findings":[...]}` 在后 → 返回 findings 对象（修前红为 example）。

### LLM-03 — 多图按策略命中后端，禁止回 settings 云端

- 新增 `_pick_multi_image_backend()`：调用 `self.dispatcher.candidates()`，取 `selected[0]`；若异常或无候选抛 `RuntimeError`（被 `_direct_multi_image` 统一转 `LLMCallError`，最终 `fallback=human_review`），不读 settings 另起云端连接。
- `_build_direct_client()` 改为 `return self._pick_multi_image_backend().make_client()`。通过 backend 的 client 会沿用其 provider/base_url/api_key/超时、`_tune_client`（单次预算）和 Host 校验；不再直接构造 `OpenAICompatibleVisionLLM(settings=...)` / `AnthropicVisionLLM(settings=...)`。
- `_direct_multi_image` 日志的 `chosen`/`model` 改为实际选中的 backend name/model；仍只尝试一个（不降级、不重试），`mode=direct_multi_image`。无候选时 `chosen=None`、`candidates=["settings_llm"]` 仅作错误日志占位，不会发起调用。
- 测试：
  - `test_multi_image_local_only_uses_allowed_local_backend`：settings=cloud、backends=[cloud,local]、policy=local_only、两张图；用 `dl.OpenAICompatibleVisionLLM` 假构造器断言未被调用，local client 收到 (2 paths, perception)，summary chosen=local、model_used=local-m。
  - `test_multi_image_local_only_without_local_candidate_fails_closed`：仅 cloud + policy=local_only → `LLMCallError`，cloud client 未构造、cloud.make_client 未调用。
- 兼容：现有 `test_wiring_mainpath_r884::test_dispatcher_llm_multi_image_marks_direct_multi_image`、`test_profiles_wiring::usage` 仍用 monkeypatch `_build_direct_client` 的无参形式，能过；所有 8 个相关文件 231 passed。
- 注意：audit-model 已把 `local_only` 的 local kind 加上 loopback base_url 校验（`src/model_dispatcher_r880.py`）；本测试里的 local 假 backend 因此设置 `base_url=http://127.0.0.1:11434/v1`，符合新的安全契约。

### LLM-04 — 非法 policy 拒绝，不静默放宽

- `normalize_policy` 新逻辑：
  - 空/None/空白 → `auto`（只有“没设置”才默认）；
  - 大小写/首尾空白归一化后合法 → 合法值；
  - 非空且不在 `VALID_POLICIES` → `ValueError(f"未知 policy ...；支持：...")`。
- 覆盖调用点：`build_candidate_backends`、`DispatcherLLM.__init__` 都走同一个 `normalize_policy`，因此非法 env / 非法显式参数都在构造阶段 fail closed；`Dispatcher` 也不再收到被伪装成 auto 的值。
- 测试：4 个非法值参数化（`local-only` / `local_olny` / `cloud-first` / `local`）→ `normalize_policy` 与 `DispatcherLLM` 均抛 ValueError；`None/""/"   "` → auto；非法 `SAFETY_MODEL_DISPATCH_POLICY=local-only` → 构造抛错。
- 说明（跨条目影响）：LLM-10 本轮未修——`get_llm()` 的 `except Exception` 仍可能把这一 ValueError 吞成 `MockLLM`。因此在 `/api/analyze` 路径，非法 policy 会得到 mock 报告（**不会**再把真实照片送去云端），但用户只看到 mock，原因不会透出。建议后续按 LLM-10 把 fallback_reason 暴露并将旧直连作为回退；本轮不改 LLM-10 以守交付边界。

### PT-01 — 新建同名拒绝，不静默覆盖

- `prompt_templates._upsert_user`：`template_id is None` 时，在 `users` 中按 `_name_key` 匹配（`NFKC`、去首尾空白、压缩/转小写，与原有规则一致）；同名不再赋给 `existing`，而是抛：
  `PromptTemplateError("已有同名模板「<旧名>」，请换一个名称；如要修改原模板请传它的 template_id")`。
  此时尚未改 store / 未调用 `_atomic_write`，磁盘、`.bak` 均不变。
- `template_id is not None` 的更新路径保持：查目标、拒绝内置/不存在/与其它用户模板同名；**显式带 id 的同名自身更新仍成功**并返回 `created=False`。
- `copy_builtin_to_user(name="已有同名")` 也复用 `_upsert_user`（template_id=None） → 同样抛同名错误，不覆盖旧用户模板；自动起名（原名（副本）、副本 2…）仍用 `_next_copy_name`，不受影响。
- 文档同步：模块 docstring、`save_user_template`、`copy_builtin_to_user` 的“同名覆盖”语义改为“同名新建拒绝，仅 template_id 更新”。
- server 契约：**不需要改 app/server.py**。`api_prompt_templates_save` 已捕获 `PromptTemplateError` → 400 `{ok:false,error:"已有同名..."}`；`/copy` 也捕获 `PromptTemplateError` → 400。audit-server-4 已确认不碰 `prompt_templates.py` / `test_prompt_presets_r868.py` 并知道本条契约。未改 server。
- 测试（新）：`test_new_same_name_template_is_rejected_without_overwriting`（含空白/大小写；字节不变、正文/数量不变）、`test_explicit_template_id_still_updates_same_name_self`、`test_explicit_copy_name_conflict_does_not_overwrite`。
- 旧测试同步（**6 个**原本断言“同名覆盖”这一旧契约的用例，按新契约改写，不是放宽断言）：
  `test_new_same_name_is_rejected_ignoring_case_and_extra_spaces`、`test_chinese_name_gets_safe_user_slug_and_rejects_duplicate`、`test_user_template_count_limit`（限额满时同名新建也不能借覆盖绕过；显式 id 仍可更新）、`test_copy_with_explicit_name_conflict_is_rejected`、`test_api_post_create_update_and_persist`（同名无 id → 400，原正文保留；带 id 更新仍 200）、`test_api_copy_with_explicit_name_conflict_is_400`。
- `tests/test_prompt_presets_r868.py` 最终 **51 passed**。

## 3. Red → Green 原始输出

`reports/fusion/qa/fix_llm_r896_pytest.txt` 包含：

1. **RED（修前）**：`tests/test_llm_r896_fixes.py` → `12 failed, 4 passed in 0.37s`（失败项见文件 270-282 行；包含 LLM-01 窗口未清、LLM-02 example、LLM-03 cloud 构造、LLM-04 未抛、PT-01 未抛）。
2. **GREEN（修后 + 相关回归）**：
   ```
   tests\test_llm_r896_fixes.py
   tests\test_prompt_presets_r868.py
   tests\test_wiring_mainpath_r884.py
   tests\test_profiles_wiring_r893.py
   tests\test_anthropic_support_r873.py
   tests\test_safety_agent.py
   tests\test_dispatcher_r880.py
   tests\test_dispatcher_r896_local_only_fix.py
   → 231 passed in 20.10s
   ```
   GREEN 之前还单独跑过新文件 `tests/test_llm_r896_fixes.py`：`16 passed in 0.11s`（输出在 `D:\XHHinfo\tmp\fix_llm_r896_newtests_green.txt`，不另作交付）。

- 运行参数：`python -B -m pytest ... -q --color=no -p no:cacheprovider --basetemp <tmp>`；未写 `.pytest_cache`、未写 repo pycache。
- 原始 RED 说明（如实记录）：第一次红灯运行时，LLM-03 用例只 monkeypatch 了 `llm` 模块里的 `OpenAICompatibleVisionLLM`，而 `dispatcher_llm_r884` 导入时已绑定同名别名，旧实现因此对 `https://cloud.invalid/v1` 发起了一次 DNS 解析（Errno 11001，随后 2 次重试失败）。使用假 key，未到达真实模型服务；测试随即同时 patch `dl.OpenAICompatibleVisionLLM` 与 `llm.OpenAICompatibleVisionLLM` 重跑，交付的 RED 输出为修正后的运行（12 failed/4 passed，0.37s），不会再尝试网络。此后未发起任何真实模型请求。
- 未跑全量 pytest（并发工作树有其他 owner 正在改文件）；本次范围相关 8 文件 231 passed，足以覆盖本修复接线。

## 4. 改动清单 / 快照

| 文件 | 改动 | 新 SHA256（全） |
|---|---|---|
| `src/llm.py` | 仅 extract_json 围栏倒序 + 注释 | `d81b59c5e499fc4d376320c74c68d0f47fc8bd5025adaf2dd6819e42d3f0b6fc` |
| `src/dispatcher_llm_r884.py` | normalize_policy 严格、routing_summary 按轮消费、多图走策略后端/fail closed、doc | `f860608bd1da383be40f43f97cdb5eb49a1cb06d23288f24f7394ac808f6008e` |
| `src/prompt_templates.py` | 新建同名拒绝；仅 template_id 更新；copy 同名冲突拒绝；docs | `017ff44f370604d68104a0dc0a55750227b990214630668c8651aaf4babdf6c6` |
| `tests/test_llm_r896_fixes.py` | 新增 16 项回归 | `94b598ae9f3aef1b057cad5a5e23b19ecfc54f685b49db62ca079a51d9544ab5` |
| `tests/test_prompt_presets_r868.py` | 6 处旧同名覆盖断言改新契约 | `3438741769b3befcec08f3e8ea9e997d336ec7d0ef5dfd8f148532b3d5a5792d` |

- 行号提醒：原审计 `code_audit_r896_llm.md/json` 以修前快照（`llm.py` 1063 行等）记录；修改后行号有变化（`llm.py:335-336`，`dispatcher_llm_r884.py:117-124,509-557,649-704`，`prompt_templates.py:383-389` 等），评审以本报告和当前文件为准。
- `git diff --check`（对三个 tracked 文件）通过；`dispatcher_llm_r884.py` 与 `tests/test_llm_r896_fixes.py` 是 untracked（项目既有状态），未 commit。
