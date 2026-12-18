# A5 选择性升级级联路由原型（task-42 · 默认 off · 纯代码）

- 日期：2026-12-19 ｜ 分支 `1218noon` ｜ 作者：escalation-router
- 代码：`src/selective_escalation.py`(239 行) ｜ 测试：`tests/test_selective_escalation.py`(198 行，**24 项全绿**)
- 范围：**零 API、零模型调用、零网络**；只读复用 `reports/fusion/second_opinion_trigger_shadow.json` 的实算触发数。
  未改 pipeline/config，未碰 blind_v1，未提交 git。**这不是准确率结论，也不是"省了多少钱"**，只是路由与成本的可行性推演。

## 机制图（LLM 不选模型，规则/预算选）

```
样本(+已有 findings / 调用记录) + EscalationConfig
        │
   ┌────▼─────────────────────────────┐ Tier0 规则/轻量筛：纯代码，不调 VLM
   │ Tier0  finding_reasons() 打 reason│   高召回、允许误报；**无候选 ≠ 安全**
   └────┬─────────────────────────────┘   （空 findings → no_candidates_needs_tier1）
        │ 命中口径 A–E?                     分析失败 → analysis_error（不得静默 normal）
   ┌────▼─────────────┐  已有 findings/成功记录 → 记「复用」，不计增量成本
   │ Tier1  主 VLM    │  否则计划补跑（补跑同样吃预算）
   └────┬─────────────┘
        │ hits>0 ?
   ┌────▼──────────────────────┐ Tier2 贵模型/主动取证：每样本 ≤ max_calls_per_sample
   │ Tier2  uncertain / 高风险低 │ 受三重闸门：预算 / 升级率 / 连续失败熔断
   │ 置信 / 证据边界 / Agent 冲突│ 被挡 → abstain（不是 normal）
   └────┬──────────────────────┘
        │ needs_human_review / 熔断 / 弃权配额满
   ┌────▼──────────────┐
   │ Tier3  人审       │ 产出：每样本 tiers 路径 + 每 finding reason_codes + calls/tokens/cost 估算
   └───────────────────┘
```

## 默认 off 与兼容

`EscalationConfig.enabled=False`（默认）时 `route_sample` 返回 `tiers=[] / escalate=False / reason_codes=["disabled"] / 成本 0`，
`run_cascade` 汇总 `planned_calls=0.0`。即：**并入现有代码等于 no-op**，任何调用方不改行为。

## 参数

| 参数 | 默认 | 作用 |
|---|---|---|
| `enabled` | `False` | 总开关（off = no-op） |
| `trigger_policy` | `"B"` | Tier2 口径，沿用 task-27 shadow A–E 定义 |
| `low_confidence` / `high_severities` / `boundary_markers` | 0.85 / `("high",)` / 证据边界关键词 | Tier0 reason 判定阈值 |
| `max_calls_per_sample` | 2 | 每样本 Tier2 增量调用上限 |
| `max_escalation_rate` | 0.35 | 允许被升级到 Tier2 的**样本占比**（不约束人审） |
| `max_abstain_rate` | 0.20 | 允许 abstain 的样本占比，超出即转 Tier3 人审 |
| `budget_calls` | 200 | 全局模型调用预算（Tier1 补跑 + Tier2 都计数） |
| `failure_threshold` | 3 | 连续失败次数 → 熔断打开 |
| `tier1_when_no_candidates` | `True` | 空 findings 仍要求跑 Tier1 |
| `cost` | tier1 1call/1600tok/w1；tier2 1call/3200tok/**w3** | 成本画像（可换真单价） |

reason_codes：`uncertain_status`、`high_risk_low_conf`、`agent_conflict`、`evidence_boundary`、
`low_confidence`、`needs_human_review`、`no_candidates_needs_tier1`、`analysis_error`、`report_conflict`、
`budget_exceeded`、`escalation_rate_cap`、`abstain_quota_full`、`circuit_open`、`disabled`。
接口：`route_sample(sample, cfg, *, budget_left, breaker_open, escalation_quota, abstain_quota)`、
`run_cascade(samples, cfg, *, dry_run=True)`（`CascadeResult.summary()` 出 rates / planned_calls / tokens / by_reason）、
`shadow_dev_dry_run(policy=...)`、`EscalationConfig.from_dict`。输入兼容 dict 报告与 `RiskFinding` 对象。

## 189 dev 只读推演（可复跑：`python src/selective_escalation.py`）

**成本上界**（Tier1 视为已跑，仅计 Tier2 增量；`max_calls_per_sample=2`）——逐列与 task-27 表一致：

| 口径 | 触发 finding | 有触发的样本 | 增量调用 | tokens | cost units | 超默认升级率上限(0.35)? |
|---|---:|---:|---:|---:|---:|---|
| A uncertain_only | 118 | 66 | 96 | 307,200 | 288.0 | 否（0.349） |
| B +高风险低置信 | 126 | 71 | 103 | 329,600 | 309.0 | 是（0.376） |
| C +冲突/证据边界 | 336 | 163 | 239 | 764,800 | 717.0 | 是（0.862） |
| D +任意低置信 confirmed | 134 | 76 | 111 | 355,200 | 333.0 | 是（0.402） |
| E 宽松上界 | 355 | 167 | 252 | 806,400 | 756.0 | 是（0.884） |

**闸门推演**（把上表的逐样本触发 finding 数喂进 `run_cascade`，189 样本，cost 权重如上）：

| 配置 | Tier2 升级样本 | abstain | Tier3 人审 | 计划调用 | tokens | 主导 reason |
|---|---:|---:|---:|---:|---:|---|
| B / budget 200 | 64 | 18 | 0 | 200 | 468,800 | `budget_exceeded`×18 |
| B / budget 150 | 52 | 37 | 22 | 150 | 355,200 | `budget_exceeded`×59 |
| B / budget 60 | 17 | 37 | 100 | 60 | 136,000 | `abstain_quota_full`×100 |
| C / budget 200 | 66 | 37 | 60 | 122 | 348,800 | `escalation_rate_cap`×97 |
| E / budget 150 | 66 | 37 | 64 | 119 | 345,600 | `escalation_rate_cap`×101 |

- 计数自洽：abstain 上限 = `int(0.20×189)=37`，升级率上限 = `int(0.35×189)=66`，预算 200/150/60 均被打满后靠 abstain/人审收尾；**没有任何样本被静默判 normal**。
- **推演伪样本的已知偏差**：只还原了「该口径命中的 finding」，没还原同一报告里的 confirmed/rejected finding，
  所以 `no_candidates_needs_tier1`（123/118/26/22）偏高——真实接线上 Tier1 多数是「复用」而非补跑。成本上界表不受此影响。

## 失败模式（必须记住的三条）

1. **Tier0 漏检**：Tier0 是规则筛，召回靠"宁可多报"。它把 `uncertainty/evidence_caveat` 关键词、`analysis_severity != severity`
   当证据边界/冲突；措辞变了（新关键词、英文改写）就漏。故 Tier0 只做**加法**（决定谁升级），永远不做**减法**（判安全）。
2. **弃权上限与人审积压**：`max_abstain_rate` 一满，样本全倒进 Tier3。上表 budget=60 时 100/189 进人审——
   **预算不是越紧越好，得按人审容量反推**；原型只出计数，没算人审耗时。
3. **路由非 LLM 决定**：tier 选择完全由 `reason_codes + 配额 + 预算` 得出（`test_routing_is_deterministic_and_llm_free`
   断言两次运行逐字段相等、配置内无任何 callable）。好处是可审计可复跑，坏处是规则写歪了就系统性偏，且 `max_*` 参数**未经真实 A/B 校准**。

## 未接的 pipeline 边界（本原型刻意不碰）

- **无执行器**：`run_cascade(dry_run=False)` 仍返回 `executed=False`。真正调 Tier2/取证要接 `src/llm.py` /
  `src/model_roles.py`（含 provider 独立性判定），本模块只出计划。
- 未接 `src/pipeline.py` / `src/agents.py` / `src/second_opinion_review.py`：`trigger_policy` 与
  `should_trigger` 目前各算各的，需一次性对齐成同一份口径，避免两处阈值漂移。
- 未读真实报告目录（只读 shadow JSON）：`budget_calls`/`cost` 是**设计估算单位**，不是账单；真 token 数需接 usage 记录。
- 未接 GUI/事件库分诊队列（task-43 A8 的 `human_triage`）：Tier3 出口目前只是 `tiers=["tier3"]` + reason。
- 与 task-44 A4 `claim_disagreement` 的 `agent_conflict` 同源但独立实现：分歧→uncertain→Tier2 的接线待两边对齐。

## 后续可接活清单

1. **B 口径 + dev shadow A/B**（需 lead 预注册停止条件）：真实跑 Tier2，测增量 TP / ΔFPR / 时延；本原型只证明"花得起多少调用"。
2. **参数校准**：用真实 usage 日志替换 `cost` 权重，回归 `max_escalation_rate` / `budget_calls` 到 FPR–成本曲线上的点。
3. **口径统一**：把 `POLICY_CODES` 与 `second_opinion_review.should_trigger` 合成单一来源（含 `disagreement` 新字段）。
4. **执行器与熔断真实化**：接 `llm.py` 调用记录 → 回写 `call_log` → 熔断从"读历史"升级为"运行时状态机"。
5. **出口接线**：Tier3 计划写入 A8 分诊队列；Tier2 结果只产 facts/verdict，**不得直出 confirmed**。
6. **Tier0 词典化**：把 `boundary_markers`/`high_severities` 移进 `rules/` 规则卡，随规则版本走，避免硬编码措辞。
