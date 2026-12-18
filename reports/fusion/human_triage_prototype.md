# A8 人机协同分诊队列原型（task-43 / 默认 off / 纯代码）

- 日期：2026-12-19；分支 `1218noon`；范围：仅原型与离线验证；不改 pipeline、不调 API/模型、不碰 blind_v1、不提交 git。
- 产物：`src/human_triage.py`（239 行）、`tests/test_human_triage.py`（240 行 / 16 tests）、本报告。
- 性质：**人审队列只是「请人看什么、按什么顺序看」的排序与解释，不是风险结论、不是准确率、不是第二意见 A/B。**

## 1. 入队口径（默认 off）

- 默认 `enabled=False`：对任何输入（含 None、非法 max_items）立即返回 `enabled=False, queue=[], skipped=[]`，不报错、不校验预算。显式 `{"enabled": true}` 或 `mode="shadow"/"on"` 才工作。
- 候选 triggers（任一命中即入队，`reasons` 记录命中原因）：
  - `status=uncertain` → `status_uncertain`；`status=warning` → `status_warning`。
  - `status=confirmed` 且 `confidence < low_confidence_threshold`（默认 0.85，严格小于）→ `low_confidence`。
  - 证据边界 → `evidence_boundary`：`evidence_caveat`/`evidence_boundary`/`evidence_limit` 非空；`human_review_reason` 为 boundary 码；`arbitration`/`rule_facts` 内 boundary 标记；或 `uncertainty` 明示「证据边界」/evidence_boundary/evidence_limit。
  - 冲突 → `conflict_disagreement`：`disagreement`/`conflict`/`conflict_note`/`conflicts` 非空，或 `arbitration`（含 `review_opinion`）内含冲突键；`conflict_severity_mismatch`：`analysis_severity` 非空、非 uncertain 且 ≠ `severity`。
  - finding 自带 `needs_human_review=True` → `needs_human_review_flag`（兼容既有字段）。
- 非候选写 `skipped` 并给 `reason`：`confirmed_high_confidence`（confirmed 且 confidence≥阈值）、`status_candidate_not_reviewed`、`status_analyzed_not_reviewed`、`status_rejected`、`status_simulated_not_eligible`、`not_candidate`；不支持的数组元素 `unsupported_item`。

## 2. 排序评分（可解释、可配）

- 公式：`priority_score = severity_weight × evidence_gap × risk_type_weight × confidence_factor × trigger_multiplier`，四舍五入 4 位。
- `severity_weight`：high 3.0 / medium 2.0 / uncertain 1.5 / low 1.0（未知回退 1.0）。
- `evidence_gap = min(max, base + 各项)`：base 1.0；`status_uncertain` +0.5；`status_warning` +0.25；`evidence_boundary` +0.5；`uncertainty` 非空 +0.25；`evidence` 为空/unknown/none 等 +0.25；任一冲突 +0.5；`max=2.5`。
- `risk_type_weight` 默认：flammable_near_heat 1.5、chemical_reaction 1.4、electrical 1.3、reagent_management/ppe_missing 1.2、spill_or_obstruction 1.1、其余 1.0。
- `confidence_factor = confidence_inverse_base(1.0) + (1 - confidence)`：置信越低分越高（0→2.0，1→1.0）；`confidence` 先 clamp 到 [0,1]。
- `trigger_multiplier`：conflict ×1.3、boundary ×1.15、needs_human_review_flag ×1.1（命中才乘，可叠加）。
- 同行示例（默认权重）：high + uncertain + confidence 0.4 + 有 evidence → `3.0×1.5×1.2×1.6×1.0 = 8.64`；`score_breakdown` 保存每个因子。
- 稳定排序：`(-priority_score, source_index)`，同分按输入顺序；`rank` 从 1 重新编号。
- 同 finding 去重：显式 `finding_id`/`id` → 否则 `(risk_type, instance_id)` → 否则 `(risk_type, evidence, location, source_image)`。同组保留分数最高的候选（并列保留最早），其余 `skipped` 记 `duplicate_of:<finding_ref>`；非候选重复也指向首个。

## 3. 输出、脱敏与「不改源」

- `build_triage_queue(findings, *, max_items=None, cfg=None)`：输入可为 `RiskFinding`、finding dict、findings 列表、或带 `findings` 的 report dict。返回 `enabled, schema_version("human_triage.v1"), queue, skipped, total_findings, candidates, queued, truncated, deduplicated, budget{max_items,used,remaining}`。
- 队列项：`rank, finding_ref, risk_type, instance_id, priority_score, reasons[], needs_human_review(True), evidence_hint, redacted(True), status, severity, confidence, score_breakdown{}, source_index`。
- `redacted`/`evidence_hint`：只含脱敏元数据（风险类型、掩码后的 location/time_range/source_image、证据 present/missing）；**不回显** `evidence` / `uncertainty` 原文。手机号、邮箱、URL、≥6 位长数字、Windows/Unix 路径替换为占位符并截断；`evidence_hint` 是待核位置提示，不是证据本身。
- 全程 `copy.deepcopy` 输入；结果中每项的 `reasons`/`score_breakdown` 独立拷贝；不新增 finding、不写 report/state。

## 4. 预算与使用方式

- `max_items` 是硬预算：参数 → `cfg.max_items` → 默认 20；必须是非负 int（bool/负数/非 int 抛 ValueError）。超预算候选不挤入 `skipped`，记 `truncated = candidates - queued`；`max_items=0` 时队列为空、`budget.remaining=0`。
- 建议按单份报告调用（每报告一条队列），`max_items` 设 5–20；排序只决定先后，不自动确认/驳回任何 finding。默认不启用；显式启用如下：

```python
from human_triage import build_triage_queue, record_verdict, summarize_triage
res = build_triage_queue(findings, max_items=10, cfg={"enabled": True})  # 不传 cfg 则默认 off
print(summarize_triage(res))
event = record_verdict(res["queue"][0], "confirm", "reviewer-1", "人工复核通过", "2026-12-19T05:00:00+08:00")
# event["pending_writeback"] is True；event["applied"] is False；消费由后续写回适配器负责
```

## 5. 裁决回流与统计（只返回数据）

- `record_verdict(item, verdict, reviewer, note, at)`：allowlist = `confirm/downgrade/reject/uncertain`（confirmed/rejected/downgraded 归一）；返回 `{schema_version, event_type:"human_triage_verdict", pending_writeback:True, applied:False, finding_ref, risk_type, instance_id, verdict, reviewer, note, at, redacted}`。
- 非法输入一律 `ValueError`：非 mapping、缺 finding_ref、verdict 不在 allowlist、reviewer 空/非 str、note 非 str、at 空/bool/非 str|int|float。事件只是待回写；不改 item/finding；不持久化、不写 state。
- `summarize_triage(result)`：返回 `enabled, total_findings, candidates, queued, skipped, truncated, deduplicated, budget_max, budget_used, by_risk_type, by_status, by_reason, skipped_by_reason, needs_human_review, avg_priority_score, top_priority_score, top_ref`；对 None/空 dict 返回零值，不修改 result。

## 6. 189 dev 报告只读 dry-run（离线、零 API）

- 方法：用 `second_opinion_trigger_shadow.py` 同款三组目录（clean 140 / normal 30 / real_ehs 19 = 189 份既有 dev 报告）逐份 `json.load`；以 `{"enabled": True}` 只读调用本模块，分别看无上限（候选全量）与 `max_items=5`；**未写回任何报告、未调模型、未碰 blind_v1**。
- 规模：437 findings → **358 候选**（81.9%）；skipped 79 = `confirmed_high_confidence` 76 + 3 条 `duplicate_of:finding:0`；单报告候选均值 1.89、中位 1、最大 15、最小 0；168/189 份有 ≥1 候选，14 份 ≥5，2 份 ≥10，0 份 ≥20。

| 组 | 报告 | findings | 候选 | max_items=5 入队 | 截断 | 有候选报告 |
|---|---:|---:|---:|---:|---:|---:|
| clean | 140 | 307 | 258 | 246 | 12 | 126 |
| normal | 30 | 65 | 60 | 54 | 6 | 26 |
| real_ehs | 19 | 65 | 40 | 35 | 5 | 16 |
| 合计 | 189 | 437 | 358 | 335 | 23 | 168 |

- 预算观察：默认 `max_items=20` 在 189 份上**零截断**（358 候选全部入队）；`max_items=5` 时 335 入队、23 截断，14 份报告触顶。
- 触发原因（候选计数，可多个）：`conflict_disagreement` 218、`needs_human_review_flag` 218、`status_uncertain` 115、`low_confidence` 16、`status_warning` 9；`evidence_boundary` 与 `conflict_severity_mismatch` **在本批旧报告上 0 次**（旧报告未带 evidence_caveat，analysis_severity 基本等于 severity），二者由单测覆盖，接入前需用新字段报告重跑。
- 全局 Top-10（189 份候选汇总按分数排序，仅供观察；线上应按单份报告队列）：全部 `status=rejected, severity=uncertain, confidence=0.0`，reasons=`conflict_disagreement + needs_human_review_flag`；即本 dry-run 的高分为冲突的 rejected 项。

| 名次 | sample_id | risk_type | finding_ref | priority_score |
|---|---|---|---|---:|
| 1–2 | commons_021 | flammable_near_heat | finding:3,4 | 11.2613 |
| 3–5 | risk_202 | flammable_near_heat | finding:1,2,3 | 11.2613 |
| 6 | commons_150 | ppe_missing | finding:1 | 9.009 |
| 7–10 | risk_108 | ppe_missing | finding:5–8 | 9.009 |

- 解读边界：上述只说明「哪些 finding 会进队列及其排序」，**不是**准确率/召回率/误报率/收益。冲突项在旧 clean 组也大量触发，若直接上线会消耗人工审核量；必须先人工抽检队列可用性，再谈权重校准。本 dry-run 不构成盲测或对外结论。

## 7. 未接 pipeline / 明确不做

- 本次仅新增 3 个文件；**未修改** `pipeline.py`、`main.py`、`agents.py`、`second_opinion_review.py`、配置/规则/模型清单/任何既有报告；无 API、模型、网络或凭据打印。
- **未接 pipeline**：没有默认开启、没有影子流量入口、没有写回 `review_verdict/status/needs_human_review`、没有 UI 队列、没有持久化/数据库、没有审核员鉴权/审计日志。
- **不把队列当结论**：`needs_human_review=True` 不是风险成立；入队不是新增 finding；未来写回必须走人工裁决事件，不能把 `priority_score` 当 `confidence`，不能据此自动升级/降级。

## 8. 后续可接活清单（均需 lead 批准后再做）

1. 影子接入：在 `pipeline.py` 后处理中默认 `enabled=False` 处调用 `build_triage_queue(report, cfg=...)`，只把 `summarize_triage` 计数写影子报告，不改主报告与 verdict。
2. 校准：人工抽检本 dry-run 的 358 候选 Top-K（尤其 rejected+conflict），调 `risk_type_weights`/`trigger_multipliers` 与 `max_items`；记录审核耗时、采纳/推翻率，不宣称准确率。
3. 写回适配器：消费 `record_verdict` 事件（`applied=False` 直到真正落盘），由独立 writer 增补 finding 审阅字段/审计日志；定义幂等键、时间格式、驳回/退回语义。
4. 字段补齐：把 `evidence_caveat`、`analysis_severity`、`disagreement`、`instance_id` 纳入报告 schema 一致性检查；用新报告重跑 dry-run，确认边界/严重度冲突分支实际命中。
5. 与 A4/A5/A6 协同：`claim_disagreement` 产出的 uncertain+needs_human_review 可作本队列输入；`selective_escalation` 的 Tier3 人审可落到本队列；裁决事件统一 schema 后再接共享事件总线。
6. 测试与审计：补真实样例脱敏回归、同 finding 去重/稳定排序/预算的属性测试；接 UI 前补权限与可访问性；独立审批后才可在 blind 验证（本任务未碰 blind_v1）。

## 9. 验证与已知边界

- 命令：`.venv\Scripts\python.exe -m pytest tests/test_human_triage.py -q -p no:cacheprovider` → **16 passed**（离线 0.1–0.2s）；`python -m py_compile src/human_triage.py` 通过。
- 16 测试覆盖：默认 off 空队列不报错；uncertain/warning/低置信入队；边界/冲突/needs_human_review 入队；confirmed 高置信跳过与 0.85 严格边界；排序/同分稳定；max_items 硬预算/0/截断/非法值；同 finding 去重（优先高分候选、重复非候选）；自定义风险类型/严重度权重；评分公式/证据缺口截断；脱敏不泄原文/手机号/路径；输入深拷贝/队列项独立；裁决合法事件/别名/不改源/非法输入；统计（含 disabled）；report/RiskFinding/单 finding/非法元素输入。
- 已知边界：权重是手工启发式（未学习、未校准）；`conflict` 会纳入 rejected 冲突项（dry-run 已见）；`evidence_hint` 是元数据提示绝非证据原文；脱敏正则不是完整 DLP；未做模型评估、未接 pipeline、未提交 git。
