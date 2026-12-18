# facts-v2 / B1c 输出守卫（round659）

- 日期：2026-12-19；基线 `1218noon @ 59441df`
- 文件：`src/facts_v2_guard.py`、`tests/test_facts_v2_guard.py`；**纯函数、未接主 pipeline、无 API/网络**。

## 解决什么

B1c pilot 证明压缩 facts 能在 1024 补全 token 内稳定输出，但还有三个进链前必须堵的洞：

1. **截断/解析失败不能被静默当作“无风险/normal”**：`finish_reason=length`、空响应、非法 JSON → `status=truncated|empty_response|parse_failed`，`parse_ok=false`、`risk_candidates=[]`、`needs_human_review=true`，绝不读半截 JSON 当正常。
2. **三态/空清单自相矛盾**：`inv` 为空却填 `checked_not_found`（“查过没有”）→ 强制改 `unable_to_check` 并记违规/需人审；缺类、非法 state → `unable_to_check`。
3. **弱证据/悬空引用/越界 bb**：`candidate_objects:oX` 引用不存在 id → 丢弃悬空并记违规；只剩悬空则降 `unable_to_check`；无 id 的 candidate（B1c 常见）标 `binding_missing`；flags/label 无 `ev` → `evidence_missing` 并把引用它的候选标 `weak_evidence`；`bb` 不在 0≤x1<x2≤1 或越界 → 丢弃并记违规；模型在顶层塞 `findings/status/confirmed` 等结论字段 → 不进入返回结构并记 `conclusion_field_leak`。

## 支持格式

- 压缩 B1c：`{"inv":[{id,region,category,flags,label,ev,conf,bb?}],"cls":{risk_type:"candidate_objects[:o1,o2]|checked_not_found|unable_to_check"}}`
- 完整 facts-v2：`inventory`（含 `attrs` / `approx_bbox` / `confidence`）与 `class_checks`（dict 或 list）。
- 输出：`{schema,parse_ok,complete,accepted,status,reason,inventory,class_checks,risk_candidates,needs_human_review,violations}`；顶层不保留模型原始结论字段。

## 测试与真实回放

- `pytest tests/test_facts_v2_guard.py -q`：**13 passed**（截断即使文本看似合法也拒收、空/坏 JSON、有效 B1c、无 id 候选、悬空 id、空 inventory、缺/非法状态、缺证据弱候选、bb 合法/越界、完整 facts-v2、结论字段泄漏、围栏 JSON/置信锚点/region、flags+label）。
- 真实 B1c 8 条响应回放（两轮×4图）：**8/8 status=ok、解析成功**；候选 `flammable_near_heat`×2、`reagent_management`×2；`confuse_03` 两轮无候选且无需人审；`confuse_02` 无候选但触发 evidence_missing 3/轮→需人审；`reagent_management` 触发 evidence_missing 5/轮→需人审。与 pilot 的 `ev_missing=8/轮` 一致。

## 边界 / 下一步

- 未接 `SafetyAnalysisPipeline`，不改变任何现有输出/默认配置；未跑真实新模型调用以外的实验。
- 该守卫只负责“安全解析/降级”，不是准确率；不会把 B1c 输出直接变成风险 finding——后续仍需 facts-only 规则回灌/仲裁。
- 真实密集图可能仍会触发 `length`：调用层应把 `status=truncated` 当协议失败并可拆分/重试（有预算），**禁止**走 normal。
- 下一步：B1d 回补 compact `bb`；把守卫接入新感知执行器（默认 off/shadow）；synth 全量 pilot 前先用守卫统计接受率/违规率。

## 后续可接活

1. 把 `guard_facts_response` 接进 B1c/B1d 的结果评估脚本，输出 `accepted/truncated/needs_human_review` 汇总。
2. 在有预算的调用层加“length → 拆分/重试一次”策略，但失败仍计入分母。
3. 为 `ev_missing` 做解析侧降级展示（weak_candidate → 人审队列），不送规则 direct confirm。

## 追加：证据-属性匹配（round663）

真实 B1e 回放发现“ev 非空 ≠ ev 支撑声明”（label:illegible 的 ev 只写“瓶内有液体”、heat 的 ev 写设备 OFF）。已新增 `_unsupported_properties` + `violations.evidence_property_mismatch`：label/flags 与 ev 关键词不匹配 → 对象 `unsupported_properties`、引用它的 candidate `weak_evidence=True`、整体 `needs_human_review=True`。测试由 13→**16 passed**；B1e 8 条真响应回放 8/8 可解析、7/8 触发人审、5/8 候选 weak。详见 `reports/fusion/b1e_evidence_guard_audit.md`；关键词启发式不是语义证明，只用于降级不用于确认。
