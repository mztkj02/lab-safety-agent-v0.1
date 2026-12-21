# FIX_MR01_r896：model_roles 接进真实运行时（review.secondary shadow + CallBudget）

- 日期：2026-12-21（Asia/Shanghai）
- 修复员：audit-model
- 原审计条目：**R896-MR-01（P1 MISSING）**：`model_roles` 整套角色/预算治理未接任何运行时，`agents.roles.enabled=true` 静默无效。
- 范围：`src/dispatcher_llm_r884.py`、`src/pipeline.py`、`tests/test_fix_mr01_r896.py`。`src/model_roles.py` **未改**（保持纯数据/纯函数，不读环境变量、不落盘）；**未动** `app/server.py`、`ui/index.html`、`model_dispatcher_r880.py`（其他人正在改）及 `src/dispatcher_llm_r884.py` 之外的 LLM 文件。未 commit / 未重启 / 未删数据 / 未联网调模型 / 未打印 key。

## 做了什么：从“纯库”变成“默认 off 的真执行路径”

### 1) `src/dispatcher_llm_r884.py` 新增（约 L859 起）

- `MODEL_ROLE_RUNTIME_SCHEMA = "model-role-r896-v1"`
- `ModelRoleConfigError(ValueError)`
- `resolve_role_credential(credential_ref, env=None)`：接线层约定 **`credential_ref` 是环境变量名或 `env:NAME`**（`model_roles.py` 自己仍不认识环境变量）。只返回内存中的值；找不到返回空串，不打印、不入 audit。
- `build_model_role_runtime`：
  1. 用 `model_roles.load_role_config(strategy, credential_resolver=...)` 读取 `strategy["agents"]["roles"]`；
  2. `registry.errors` 非空 → 抛 `ModelRoleConfigError`，消息含 code/role/field（例如 `credential_unavailable` / `invalid_max_calls`），**启动即报错，不再静默 disabled**；
  3. `enabled` 角色不属于 `review.secondary`（即 `perception.primary` / `review.focused`）→ 抛 `ModelRoleConfigError`，明确列出“尚未接入运行时的角色”；
  4. 无 enabled 角色（含默认策略无 `agents.roles`）→ 返回 `None`，**默认行为完全不变**；
  5. `review.secondary.enabled=true` 且通过校验 → 返回 `SecondaryReviewRuntime`（内含 `CallBudget.from_role` 账本）。
- `SecondaryReviewRuntime.review(sample_id, findings, image_paths)`：
  - 触发：`should_trigger(finding, {"enabled": True})`（默认即 `status == "uncertain"`）；跳过 `analysis_failed` 伪 finding；
  - 无触发/无图/后端不可用 → 不发请求（审计写 `skipped`）；**不消耗**预算准入；
  - 真调：`begin_call(sample_id)` → 构造视觉后端（`backend_from_llm_settings`：按 provider/base_url 支持 OpenAI 兼容 / Anthropic / local；用 role 的 `timeout_s`/`max_tokens`）→ `backend.call_vision(image, prompt, max_tokens=role.max_tokens, expect_json=True)`；
  - 回执：成功 `record_success(tokens=usage_total, elapsed_s=latency_s)`；失败 `record_failure(reason=error_kind, ...)`；**预算/失败/超时都走 `CallBudget`**；
  - 评估：把 `{"answers": [{"verdict": "confirm|downgrade|reject|uncertain", "reason": "..."}]}` 交给现有 `second_opinion_review.evaluate_second_opinion`（用触发 finding 子集、等长 answers 序列），只取 `counts`/精简 `evaluations` 写审计；
  - **shadow only**：`mode="shadow_only"`, `applied=False`, `evaluation.applied_to_report=False`，**不把 `evaluation["findings"]` 写回**，不修改传入的 `RiskFinding`（测试已断言 `to_dict()` 前后完全相等、`arbitration` 无 `second_opinion`）。
  - 独立性 fail-closed：用 `RoleRegistry.independence_report()` 的 `independent_evidence_allowed`；`perception.primary` 未接时它必为 False（`primary_role_not_wired_or_not_enabled`）。不会把非独立结论称为“独立验证”。
  - 审计 schema 字段：`schema, role="review.secondary", wired=true, mode="shadow_only", applied=false, candidate_count, triggered, independence, budget, decision, call{attempted,ok,backend,model,error_kind,latency_s,usage,tokens}, outcome, evaluation{counts,evaluations,...}, skipped`。**不含 prompt 正文、不含 key、不含模型原始正文**。

### 2) `src/pipeline.py`

- `__init__`（`L63-64`）：`from dispatcher_llm_r884 import build_model_role_runtime` → `self.model_role_runtime = build_model_role_runtime(self.strategy)`。
  - 默认策略无 `agents.roles` → `None`；启了未接线角色/配置错/凭据引用不可解析 → **构造 pipeline 时抛 `ModelRoleConfigError`**（启动校验，不再静默）。
- `analyze()`（`L229-252, 291-292`）：
  - 在 `analysis_failed` 兜底之后、构造 `AnalysisReport` 之前调用 `role_runtime.review(sample_id, merged, image_paths)`；
  - 审计写入 `report.config["model_roles"]`（默认 `None` 时**不写这个键**，报告结构不变）；
  - 影子调用异常被捕获写入 `error`，不拖垮主分析；
  - 本轮真正发出的 secondary 调用（`call.attempted=True`）计入 `report.model_calls`（+1），避免成本统计少算；`dispatch` 的 usage 仍只反映主 LLM。
- 未改 `model_roles.py`（MR-02～05 等旧问题不在本轮范围，保留）。

## 回归测试（新建 `tests/test_fix_mr01_r896.py`，11 条）

- 默认策略（无 roles / 空 roles / 当前 `configs/strategy_current.json`）→ `build_model_role_runtime ... = None`；
- enabled `review.secondary` 构造 runtime + `CallBudget` 初始 0；
- missing credential → `ModelRoleConfigError` 含 `credential`，且不打印 fake key；
- invalid config（`max_calls=0`）→ `ModelRoleConfigError`；
- enabled 未接线角色（`perception.primary`）→ `ModelRoleConfigError` 明确角色名与“尚未接入”；
- 真调 fake backend：只对 uncertain 触发、`expect_json=True`、`max_tokens=256`、prompt 含 triggered 的 risk_type 且不含 confirmed 的、`CallBudget.calls_allowed/recorded==1`、`tokens_used==30`、原 findings 完全不变、审计 `wired/shadow_only/applied=False`；
- 总调用预算 `max_calls=1`：第二次 review 不再发 LLM 调用，`decision.allowed=False`、`skipped="budget_denied"`；
- 无可触发 finding：0 次 LLM 调用、`budget.calls_allowed==0`；
- `pipeline.analyze` 端到端（force_mock=True + fake role backend + monkeypatch `_analyze_frame`）：`report.config["model_roles"]` 存在且审计正确、fake 被调 1 次、budget 记账、`report.model_calls==1`（主 mock 0 + role 1）、报告 finding 未被 shadow 改写；
- `credential_ref` 两种解析形式（裸环境变量名 / `env:NAME`）与缺失返回空。

### 执行结果

- 本轮测试文件首次执行：9 条里 3 条失败（新 helper 用了 `json` 但模块未 import），补 `import json` 后 9 passed；随后补默认策略/凭据解析 2 条，新测试共 11 条，在最终宽回归中全部通过。
- 宽回归（原始输出：`reports\fusion\qa\fix_mr01_r896_pytest.txt`）：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_fix_mr01_r896.py tests\test_model_roles.py tests\test_dispatcher_r880.py tests\test_dispatcher_r896_local_only_fix.py tests\test_wiring_mainpath_r884.py tests\test_pipeline_fixes_r896.py tests\test_safety_agent.py tests\test_llm_r896_fixes.py tests\test_llm_retry.py tests\test_llm_error_decode.py tests\test_speed_pipeline.py tests\test_profiles_wiring_r893.py tests\test_model_profiles_r888.py tests\test_profiles_security_r896.py tests\test_model_gateway_r816.py tests\test_job_runtime_r882.py -q --no-header -p no:cacheprovider --color=no
```

- **640 passed in 33.22s**（exit 0）。

### 顺序说明（如实）

本轮先把 helper/接线写进源码再落回归文件，**没有保存“旧代码红灯”的原文**。红灯的等价依据是旧 `dispatcher_llm_r884.py` 没有 `build_model_role_runtime`/`SecondaryReviewRuntime`，新测试在旧代码上会 ImportError/AttributeError；新测试首次跑确实有 3 条失败（缺 `json` import 的实现错误），已修。若必须要有历史红灯原件，需要另做旧版本对照，本轮未做。

## 残余 / 明确没做的

1. **完整接线只到 `review.secondary` shadow**：`perception.primary` 实际接管主 VLM 未做、`review.focused` 执行器未做；这两个 enabled 会在 pipeline 启动时抛 `ModelRoleConfigError`（不再静默，但不是可用功能）。
2. **独立性恒为 false**：由于 `perception.primary` 无法 enabled，`independent_evidence_allowed` 为 False，`review.secondary` 只能做“非独立 shadow”，不能使用“独立第二意见”权威语义；实际升级/confirm 也因 shadow 不会改报告。
3. **触发口径**：只接 `should_trigger({"enabled": True})` 默认（status=uncertain）；未接 `trigger_on_conflict` / `evidence_boundary` / `low_confidence_threshold`，也未从 strategy 读取第二意见触发配置（`agents.roles` 白名单无此字段）。
4. **一次 review 一张图**：同一批 triggered finding 合并成一次调用，图片按首个 triggered finding 的 `source_image` 文件名匹配 image_paths，否则第一张；**未做逐 finding 帧/多图重定位**；视频多帧证据可能不完整。
5. **usage 未进 server 的 `dispatch` cost_tracker**：`report.config["model_roles"].call.usage` 与 budget 已记录、`model_calls` 已 +1；但 server 侧把 `routing_summary()["usage"]` 记入成本台账的路径未动（server 本轮不在范围）。成本台账可能少算 secondary 的 token。
6. **`credential_ref` 只支持环境变量**（裸变量名或 `env:NAME`）；没有任何 keyring/file/加密存储解析；`model_roles` 原来的显式 secret 字段 fail-closed 仍在。
7. **`CallBudget` 既有问题未修**（MR-02 无预留/无锁、MR-03 计数、MR-04 无冷却、MR-05 无 begin guard）：本轮的 runtime 每次 `review` 单线程顺序调用，所以不会触发这些潜在问题；如果将来并发/多重试会暴露。
8. 旧 `code_audit_r896_model.json/md` 仍把 MR-01 记为未接（审查时点）；本文件是修复记录，未改旧审计报告。
9. 未做任何 UI/策略 schema 校验/启动日志（`app/server.py`、`ui/index.html` 本轮禁止改）。

## 产物

- `reports\fusion\qa\FIX_MR01_r896.md`（本文件）
- `reports\fusion\qa\fix_mr01_r896_pytest.txt`（宽回归 640 passed 原文）
- 新测试：`tests\test_fix_mr01_r896.py`
- 修改：`src\dispatcher_llm_r884.py`（新增 runtime/helper，`import json`）、`src\pipeline.py`（init + analyze 接线 + `model_calls` 计入）

---

## 追加（2026-12-22 02:51）：P1 MR-01 最终收尾 — perception.primary 边界与 independence 不变量

- 复核当前代码：`pipeline.__init__` 仍由 `build_model_role_runtime(strategy)` 建 `SecondaryReviewRuntime`；无 roles → `None`；`pipeline.analyze` 在 try/except 里调用 `role_runtime.review(...)` 只写 `report.config["model_roles"]`。SO-03 的 shadow 接线在最新代码仍成立，本轮未改 `pipeline.py`。
- 结论：**不把 perception.primary 接成 shadow reviewer**，保留启用它时的 loud `ModelRoleConfigError`。理由（不是注释借口，builder + runtime 双 guard + 新测试锁住）：
  1. `perception.primary` 的角色定义是**主感知 VLM**；当前主报告 finding 来自既有 `self.llm`（`get_llm()`/`DispatcherLLM`），不是 `agents.roles` 的 primary。把 primary 配成 shadow reviewer 既没有执行主感知、也不代表主报告来源；用它的元数据给 review.secondary 发“独立证据”许可会是错误证明。
  2. `RoleRegistry.independence_report()` 的五因子 distinct 只是**配置元数据**。本轮实测：primary+review 五个因子全不同时，registry 层会给出 `independent_evidence_allowed=True`（这是既有库语义，保持）；但 builder 必须在此之前拒绝 primary enabled，所以生产入口不可能拿这份许可当独立证据。若为了让 independence 变 true 而放行 primary，却从不执行 primary，就是“把没跑过的模型当独立来源”，违反 fail-closed。
  3. 真正接 primary 主感知意味着让它的输出成为权威主报告（prompt/输出 schema/多图/预算/超时故障/主 verdict 都会变），与本次“只写 shadow、不改主 report verdict”的安全约束冲突，不是最小改动。
- 代码改动（只改 2 个 src + 新测试；未改 server/ui/pipeline）：
  - `src/dispatcher_llm_r884.py:983-1012`：`build_model_role_runtime` docstring 明确 primary 是主感知角色、不是 shadow reviewer、不能据此宣称独立；错误消息保留 `perception.primary`/`尚未接入`，新增“只支持 review.secondary 的 shadow；perception.primary 是主感知角色，不能当 shadow reviewer 或据此宣称独立”。
  - `src/dispatcher_llm_r884.py:1056-1061,1090-1111`：`SecondaryReviewRuntime` 加 `_primary_source_wired = False`（当前没有任何 primary 执行器）；`_independence` 在未接 primary 时强制 `allowed=False` 并补 `primary_role_not_wired_or_not_enabled`；若某 future 路径声称 allowed 但 reasons 为空 → 降级并加 `independence_reasons_missing`；false 且 reasons 空 → `independence_not_established`。**独立=True 只有 `_primary_source_wired=True` 且非空 reasons 才成立**（当前生产路径恒 False）。
  - `src/model_roles.py:843-848`：`independent_evidence_allowed` 额外要求 `assessed["reasons"]` 非空（不能只凭布尔）；`assess_independence` 1110-1116 区补防御（独立但无理由→False+`independence_reasons_missing`）。同源/缺元的既有 false 语义不变（同 provider/endpoint_host/model_family/credential_ref/independence_group 任一相同仍 false）。
- 新测试 `tests/test_p1_mr01_final_r896.py`（7 个用例，含参数化）：
  - `test_mr01_final_default_off_never_constructs_runtime`：默认无 roles 不构造任何 runtime（用会炸的假 SecondaryReviewRuntime 锁住）；
  - `test_mr01_final_enabled_primary_is_rejected_before_runtime_or_backend`（primary 单独 / primary+secondary 两组）：`ModelRoleConfigError`，信息含 primary 不是 shadow reviewer/不能宣称独立，且 SecondaryReviewRuntime 从未构造（→无调用）；
  - `test_mr01_final_metadata_independence_is_not_usable_while_primary_unwired`：registry 元数据 distinct 且 reasons 非空（库语义）；但 builder 拒绝 primary enabled，生产拿不到该许可；
  - `test_mr01_final_runtime_independence_false_with_nonempty_reasons_without_primary`：无 primary/仅有独立元数据时 runtime `independent=False` 且 `reasons` 非空、含 `primary_role_not_wired_or_not_enabled`；
  - `test_mr01_final_independence_true_requires_nonempty_reasons_and_wired_primary_source`：用 fake registry/内部 `_primary_source_wired` 单测守卫——未接 primary 即使 report allowed 也 False；模拟接上后 allowed+非空 reasons 才 True；allowed 但 reasons 空 → False+`independence_reasons_missing`；false+reasons 空 → `independence_not_established`；
  - `test_mr01_final_shadow_backend_exception_fails_open_without_changing_finding`：真实 `SecondaryReviewRuntime.review` 的 backend 抛 RuntimeError → 不抛，call attempted=False ok、outcome 失败记账 `calls_recorded=1/failed_calls=1`、evaluation `applied_to_report=False`、原 finding `to_dict()` 完全不变、arbitration 无 `second_opinion`。
- 既有护栏复跑（不重复造）：`test_fix_mr01_r896.py` 11（默认 off、budget、finding 不变、pipeline 审计、异常挂接）；`test_p2_so03_wiring_r896.py` 3（默认 off 0 次调用、开启 shadow 不改结论、runtime 抛异常主链仍产出报告）。
- 回归：`test_p1_mr01_final_r896.py` + `test_fix_mr01_r896.py` + `test_p2_so03_wiring_r896.py` + `test_model_roles.py` + `test_p2_review_fixes_r896.py` + `test_review_fix_r896.py` + `test_second_opinion_review.py` + `test_p2_llm_r896.py` + `test_dispatcher_r880.py` + `test_pipeline_fixes_r896.py` + `test_p2_audit_model_r896.py` → **480 passed in 10.52s**（未设 PYTHONIOENCODING，exit 0）；原始输出追加在 `reports\fusion\qa\fix_mr01_r896_pytest.txt` 末尾。
- 残余（明确保留，不能再写成“已全部解决”）：`perception.primary` 主感知执行器仍未接；`review.focused` 仍未接；`review.secondary` 在生产 runtime 中只能是非独立 shadow（`independence=false` + 理由），不能获得独立证据/升级权威；这是有意的安全 fail-closed，而不是待修的隐藏 false。若要真正独立，下一步需要“primary 实跑并成为主报告来源”与成本/故障/输出契约的单独设计（非本轮改动）。
