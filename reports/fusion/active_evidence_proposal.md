# 主动取证原型提案（task-36）：不确定项驱动 + 硬预算（默认 off）

- 日期 2026-12-19；分支 `1218noon`，HEAD `73cd3fd`。范围：只新增 [active_evidence.py](D:\XHHinfo\projects\lab-safety-agent-v0.1\src\active_evidence.py)（236 行）、[test_active_evidence.py](D:\XHHinfo\projects\lab-safety-agent-v0.1\tests\test_active_evidence.py)（257 行）、本报告（≤120 行）。未改其它文件、未调真实 API、未碰 blind_v1、未提交 git。
- 性质：**默认 off 的原型 + 提案**；17 项单测全部离线 fake llm/evaluator，**不宣称真实模型已执行或准确率/收益已实测**。

## 1. 与 `crop_region` 死代码的关系

- 现状：`src/toolkit.py:187` 的 `_crop_region` 已实现（入参为**归一化** left/top/right/bottom，宽高各须 ≥ 画面 2%）；`src/agents.py:501` 只保留 VLM 在 `tool_requests` 主动申请的 crop_region，`agents.py:1066-1080` 在 VLM 申请时执行一次。blind_v1 `avg_tool_calls=0.0`、normal30 `0.0`，通道从未触发（引用 `architecture_radical_options.md` §1.5）。
- 本原型不改 `agents.py`/pipeline：把“是否取证”从 VLM 自选改成**规则侧确定性触发**——uncertain、低置信 confirmed/warning、证据边界/遮挡（`evidence_caveat`、`uncertainty`/`evidence` 关键词、`occluded`/`visibility`）。每个请求只带一个 finding 的 bbox；无可靠 bbox 记 `no_reliable_bbox` 不盲裁。
- 后续接线映射（本任务未做）：`request.bbox` 像素 xyxy ÷ image_size → 归一化 left/top/right/bottom，经 `toolkit._crop_region`；接线层需补 <2% 小框检查（`_crop_region` 会拒绝）。`request.question` 作定向重问，回答按 §2.3 解析成 facts 回流。

## 2. 组件与接口

```text
findings + image_size + cfg(默认 enabled=false)
  └─ plan_active_evidence() 纯函数，无模型/IO ──► requests[]（finding_ref/reason_code/bbox+zone/question/budget_key）
                                               └─ skipped[]（not_triggered/rejected/risk_type_not_allowed/no_reliable_bbox/max_requests）
run_active_evidence(findings, image, llm=None, evaluator=None, *, cfg)
  ├─ llm=None（默认）→ DRY-RUN：只返回 plan（planned 审计），不调 evaluator、facts_patch={}、findings 深拷贝不变
  └─ llm=外部/fake 执行器 → EvidenceBudget（requests/calls/tokens/timeout/retries）
       llm(request) → 仅接受约定 JSON → facts_patch（非 finding，无 status/severity）
         ├─ evaluator=None → findings 与输入逐项相等（无结论）；只留 facts_patch+审计
         ├─ evaluator(finding_copy, facts_patch) 非权威 → facts_only，不改 finding
         └─ rule_authoritative is True → apply_rule_reentry 改 finding 副本状态字段；否则/异常 fallback 原 finding
       异常/超时/非法 JSON/非法 payload/超 token → failure 审计 + 预算扣减 + 原 finding 不变
audit[]：每次 skip/planned/failure/adopt/facts_only/reentry 均含 source="active_evidence"、before/after 摘要、预算快照
```

| 接口 | 要点 |
|---|---|
| `plan_active_evidence(findings, image_size, *, cfg=None)` | 纯规划、默认 off（`enabled=false` 时 requests/skipped 均空、`reason_code="disabled"`）；不改输入；不读图 |
| `request` | `request_id`、`finding_ref{rule_id,risk_type,index}`、`reason_code`、`risk_type`、`bbox`(像素 xyxy，已按图裁剪)、`zone{bbox,space:"pixel_xyxy",source:"finding.bbox\|bbox_xyxy\|zone_bbox\|zone"}`、`image_size`、`question`、`budget_key`、`expected_json`、`source` |
| 触发 `reason_code` | `uncertain`（uncertain 状态，含高置信数字）；`low_confidence`（confirmed/warning 且 confidence<阈值且 severity 默认 high）；`occlusion`/`evidence_boundary`（遮挡/边界） |
| 跳过 `reason_code` | `not_triggered`、`rejected`、`risk_type_not_allowed`、`no_reliable_bbox`、`max_requests`；执行期还有 `max_calls`/`max_tokens`/`timeout`/`llm_error`/`invalid_json`/`invalid_payload`/`token_budget_exceeded`/`evaluator_error`/`invalid_rule_result` |
| `EvidenceBudget(...)` | 参数 `max_requests, max_calls, max_tokens, timeout_s, max_retries_per_request`（支持别名 `timeout`/`max_retries`）；`can_request/can_call/charge_request/charge_call/charge_tokens/snapshot`；纯计数，不 IO |
| `run_active_evidence(findings, image=None, llm=None, evaluator=None, *, cfg=None)` | 返回 `{source, mode:"disabled"|"dry_run"|"executed", enabled, dry_run, budget_key, plan, requests, results, patches, facts_patch, findings, audit, budget, changed}`；`image` 只取尺寸属性或 `cfg["image_size"]`，不打开/不裁像素 |
| `apply_rule_reentry(finding, evaluation)` | 仅 `evaluation["rule_authoritative"] is True` 才按规则结果改 `status/severity/confidence`（可选 `evidence/uncertainty`）并置 `needs_human_review`；校验状态/等级/置信度合法性，否则抛错由执行器 fallback；不新增 finding、不改 `rule_id/risk_type` |

**配置默认值**：`enabled=false`；`trigger_on_uncertain=true`、`trigger_on_low_confidence=true`、`trigger_on_evidence_boundary=true`（含遮挡）；`low_confidence_threshold=0.85`、`low_confidence_severities=("high",)`；`risk_types=null`；`max_requests=2`、`max_calls=4`、`max_tokens=1200`、`timeout_s=8.0`、`max_retries_per_request=1`；`sample_id=null`、`questions={}`（按风险类型可覆盖）；`image_size` 可放 cfg 或来自 `image.size`/`width,height`/`(w,h)`。

**按风险类型的定向 question**：reagent→标签可读/品名/GHS；flammable→明火/热源是否工作/距离；spill→液体还是反光/边界/通道阻塞；ppe→面部可见性/护目镜是否覆盖眼睛；food→食品/实验区；packaging→破损/暴露；container→鼓胀/变形；未知类型用通用“可见事实+不确定处”。所有 question 都要求“看不清答 unknown”。

### 2.3 LLM 与 evaluator 契约

- 仅接受：`{"facts": {非空对象}}` 或 `{"observed": true|false|"unknown", "evidence": 非空值}`（`observed=true` 时 evidence 须非空）；允许 JSON 文本/```json 代码块（可截断→`invalid_json`）。直接 `{"status":...}`、空 facts、非法 observed、非对象→`invalid_payload`，**不写 finding**。
- 失败/超时/非法：记 `failure` 审计，每次尝试扣 1 call + prompt token 估算；重试至多 `max_retries_per_request` 次且总 `max_calls` 封顶；最终 fallback 原 finding。token 取 `usage.total_tokens`/`tokens`，缺省按 JSON 约 4 字符/token 估算；响应使 tokens 超上限→`token_budget_exceeded`、拒绝采纳且不再发新调用（已发生调用不可回收，快照可略超）。
- evaluator：`evaluator(finding_copy, facts_patch)` 返回映射；`facts_patch` 为 `{finding_ref, request_id, source:"active_evidence", facts:{...}}` 或 `{..., observed, evidence}`（**不是 finding**）。仅 `rule_authoritative is True` 才经 `apply_rule_reentry` 标注原 finding 深拷贝；`evaluator` 缺失返回 None、抛错、字段非法均不改原 finding。权威改写后 `finding.active_evidence[]` 追加 `{event:"rule_reentry",source,request_id,before,after,rule_authoritative:true}`。
- 审计：`audit[]` 每条含 `event`、`source="active_evidence"`、`reason_code`、`finding_ref`、`before`/`after`（`status/severity/confidence/uncertainty`）、`budget`（max/used/remaining）、`budget_key`。
- **未接真实模型/pipeline**：未调用 `toolkit`/`crop_region`/OCR/真实 LLM，未接 `facts-bridge`/focused；`apply_rule_reentry` 是本原型内的规则结果写回助手（契约见上），不是对真实 API 或 task-35 桥接器的执行声明。
- **与 facts-bridge（task-35，已落盘未联调）的适配**：其接口为 `apply_rule_reentry(base_finding, base_facts, facts_patch, *, evaluator=evaluate_risk, allow_rule_upgrade=True)`；本原型未 import/未联调。后续 evaluator 适配器应把 `facts_patch` 交给该函数并用其返回的权威候选映射 `{rule_authoritative,status,severity,confidence,evidence,uncertainty}`；其 `allow_rule_upgrade` 与既有 second_opinion 升级拦截口径的冲突需评审（其报告 §5），本原型不宣称已兼容。

## 3. 硬预算示例与基于 189 dev 的成本边界

默认每样本硬预算：`max_requests=2`、`max_calls=4`（2 请求 × (1+1 重试)）、`max_tokens=1200`、`timeout_s=8.0/次`、`max_retries_per_request=1`。
- 最坏调用：189 样本 × 4 = **≤756 次**（若每个样本都打满预算）；tokens **≤189×1200=226,800**（若每样本打满）。耗时仅单次 timeout 约束，最坏 4×8=32 s/样本 + 解析开销；**无总时长硬上限**（建议后续加 `max_elapsed_s`）。
- 189 份 dev 既有事实（`second_opinion_trigger_shadow.md`，不重扫、非新实验）：189 报告 / 437 findings；clean 140/307/84 uncertain，normal 30/65/13，real_ehs 19/65/21。`A_uncertain_only` 命中 118（每 100 样本 62.4；1 次/触发=118 调用；每样本 cap 2=96 调用）；`B_uncertain_or_high_risk_low_conf` 126（66.7/100；cap 2=103 调用）；C/E 含 conflict/边界/任意低置信，分别为 336/355，不等于本原型默认口径。

| 口径（仅引用既有影子统计） | 命中 finding | 每 100 样本 | 1 次/触发 | 每样本 cap 2 请求数 | 每请求 1 次重试最坏 calls |
|---|---:|---:|---:|---:|---:|
| A uncertain_only（本原型默认包含） | 118 | 62.4 | 118 | 96 | ≤192 |
| B uncertain 或高风险低置信 confirmed（本原型默认接近） | 126 | 66.7 | 126 | 103 | ≤206 |

- 默认口径 ≈ A ∪ B（high）∪ 证据边界/遮挡；**边界/遮挡在 189 份报告里的触发数未由影子报告统计**，因此不能断言总请求数；A/B 的 96/103 是可用锚点，精确值需下一步 dev dry-run（只读）。真实花费还取决于模型单价与实际 usage，本报告不编造金额。
- 收益不编造：现有报告没有取证答案，无法给出 ΔTP/ΔFPR。可说的上限事实：dev 有 118 条 uncertain 可作为“可被重新审视”的候选池（不等于都能解决）；blind_v1 的 5 条 reagent FN 属“细节看不清”只作失败画像、**不得用于调参/回归**。预期需通过 dev shadow 验证：uncertain 被规则重判为 confirmed/rejected 且不增 FP、人审量、调用/token/时延。

## 4. 单测与边界

命令：`D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -m pytest tests/test_active_evidence.py -q` → **17 passed**（离线，无 API/无图片 IO）。
覆盖：默认 off 不调 llm；uncertain（含高置信数字）与遮挡/边界触发、confirmed 高置信不触发；低置信与各触发开关/risk_types/拒绝；无 bbox、命名 zone、越界/越界裁剪、归一化 zone、缺 image_size 均不盲裁；按 7 类风险类型 question 与自定义 question；budget_key/字段；max_requests；EvidenceBudget 计数/剩余/校验/别名；fake llm 成功仅产 facts_patch、无 evaluator 不改 finding、输入深拷贝不变（fake 改入参）；observed/evidence 与代码块 JSON；重试成功、重试上限、max_calls 含重试；timeout 0.05 s 硬返回与 fallback；7 种非法 JSON/payload；max_tokens 预检 skip 与响应超预算拒绝；evaluator 权威改写仅目标副本/不新增 finding/before-after 审计；evaluator 缺失/非权威/抛错/畸形规则结果 fallback；旧 `apply_rule_reentry` 契约；dry-run 不调 evaluator。
已知限制/未做：无总时长预算；planner 未过滤 <2% 小框（留给 crop 接线层）；不触发 conflict/任意 confirmed 低置信；未接真实 evaluator 适配器（task-35）、OCR 或真实 crop；未改 pipeline；未提交 git。

## 5. 下一步 A/B 验证（待 lead 批准；默认保持 off）

1. **零 API dev dry-run**：对 189 份冻结 dev 报告只读重放 `plan_active_evidence`，统计按 reason_code 的请求/跳过数与样本分布（补上本报告未知的边界/遮挡触发数），核对 A/B 锚点；不重跑 blind_v1、不改报告。
2. **dev shadow（需批准 API）**：仅在 dev（19 clear dev + 30 normal dev 等既有 dev 集）开启 `enabled=true`，接独立执行器：bbox→`crop_region`(归一化+2% 检查) / 本地 OCR → 外部模型按 `request.question` 回约定 JSON → facts_patch → facts-bridge/`evaluate_risk` 规则重入 → 仅 `rule_authoritative` 改写；默认硬预算不改。
3. **预注册指标与停止条件**：触发请求/失败/fallback 率、uncertain 率相对下降、ΔTP/ΔFP、normal dev ΔFPR、调用/token/时延、人审量与“看了哪块→槽位变化”可追溯率。建议沿用影子提案：dev 上增量 TP<2 或 ΔFP>0 即停；未过 shadow+评审不得进主线/盲测；不把本原型写进任何验收结论。

*（本任务仅上述三个文件；未调 API、未跑 blind_v1、未提交 git。）*
