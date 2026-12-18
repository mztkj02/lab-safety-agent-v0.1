# task-53 B1h：候选语义依据硬约束 · 真实非盲 dev 8 图 pilot

- 2026-12-18T22:23:36Z｜1218noon e3e2151｜glm-4v-flash temp0 / json_object / **未发 max_tokens**（默认 1024）/ timeout 90s / base64
- 提示词：B1f（sha 778738facd9ae5d6，2329字，与 task-48/52 存档逐字一致=**True**）→ **B1h**（sha cf0a708452b54956，3263字，+934字）。仅两处改动：插入候选语义依据段 + 示例 o1 flags liq→liq,comb（让示例自身满足新 flammable 规则），其余逐字未动。
- 链路：每帧真实输出 → `facts_v2_guard.guard_facts_response` 回放 → `fact_candidate_gateway.gate_fact_candidates(enabled)` 出口判定（均只读，未改 src）。

## 一句话结论
- **正常对照候选率**：B1f 4/4（4 类全为 reagent_management、无 label 依据绑定 None 个）→ **B1h 0/4**，候选类 [] 共 0 个、零候选帧 4、绑定合法 0/0、其中**无该 risk_type 可见事实依据 0 个**。
- **正例命中参考**：B1f 1/4 → **B1h 0/4**；正例仍有候选帧 2/4，候选类 ["reagent_management"]（informational 粗比，非准确率）。
- **形态/成本**：parse 8/8、strict_json 8/8、cls 七类齐 8/8、**截断 0**、completion 峰值 787、total tokens 17276、延迟中位 6940ms → 加长 934 字**未引发截断或形态退化**。
- **Guard**：needs_human 4/8（B1f 3）、ev mismatch 15（B1f 10）、candidate weak 1；正常帧出现 label 风险对象 0/4 帧。
- **网关**：候选 2 → human_review 1、rule_reentry 1、blocked 0；帧级 decision {"candidates_processed": 2, "no_candidate": 6}；A8 队列 1 项；**confirmed_findings=0、confirmed_emitted=False**（不变式成立）；网关异常 0 帧。

## 逐图（H=guard needs_human / C=clean；据✓/✗=候选是否绑到该类可见事实依据）
| sample | 组 | 参考(非金标) | HTTP | parse | finish | compl | ms | inv | 标签风险对象 | 候选 | 语义依据 | guard/H | gateway decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ehs_003p3_004 | 正 | reagent_management | 200 | Y | stop | 655 | 12756 | 6 | 0 | 无 | — | ok/C | no_candidate {"no_candidate": 1} |
| ehs_028p3_003 | 正 | flammable_near_heat | 200 | Y | stop | 282 | 6672 | 2 | 2 | 无 | — | ok/H | no_candidate {"no_candidate": 1} |
| ehs_014p4_018 | 正 | food_or_drink | 200 | Y | stop | 787 | 14306 | 12 | 12 | reagent_management | reagent_management:据✓ | ok/H | candidates_processed {"human_review": 1} |
| ehs_044p6_022 | 正 | spill_or_obstruction | 200 | Y | stop | 286 | 6940 | 2 | 2 | reagent_management | reagent_management:据✓ | ok/C | candidates_processed {"rule_reentry_required": 1} |
| commons_006 | 常 | normal | 200 | Y | stop | 100 | 3071 | 1 | 0 | 无 | — | ok/C | no_candidate {"no_candidate": 1} |
| commons_016 | 常 | normal | 200 | Y | stop | 266 | 4294 | 2 | 0 | 无 | — | ok/H | no_candidate {"no_candidate": 1} |
| commons_021 | 常 | normal | 200 | Y | stop | 508 | 13612 | 5 | 0 | 无 | — | ok/C | no_candidate {"no_candidate": 1} |
| commons_042 | 常 | normal | 200 | Y | stop | 274 | 5426 | 2 | 0 | 无 | — | ok/H | no_candidate {"no_candidate": 1} |

## 与 task-52 B1f（同 8 图、同调用口径）对比
| 指标 | B1f(task-52) | B1h(本次) |
| --- | --- | --- |
| 正常帧有候选 | 4/4 | 0/4 |
| 正常候选类总数 | 4 | 0 |
| 正常候选无该事实依据 | None | 0 |
| 正例命中参考 | 1/4 | 0/4 |
| guard needs_human | 3 | 4 |
| guard ev mismatch | 10 | 15 |
| parse_ok | 8/8 | 8/8 |
| 截断帧 | 0 | 0 |
| completion 峰值 | 688 | 787 |
| 延迟中位 ms | 7250 | 6940 |
| total tokens | 14159 | 17276 |

正常帧 cls 三态分布 {"ppe_missing": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "reagent_management": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "flammable_near_heat": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "food_or_drink": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "spill_or_obstruction": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "packaging_damage": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "container_bulging": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}}；正例 cls 三态分布 {"ppe_missing": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "reagent_management": {"candidate_objects": 2, "checked_not_found": 2, "unable_to_check": 0, "other": 0}, "flammable_near_heat": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "food_or_drink": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "spill_or_obstruction": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "packaging_damage": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}, "container_bulging": {"candidate_objects": 0, "checked_not_found": 4, "unable_to_check": 0, "other": 0}}。

## 判定
- **抑制有效但召回存疑（不扩样）**：正常候选降到 0/4，但正例命中参考 0/4 低于 B1f 的 1/4，约束可能连带压掉真候选 → 先补正例正向示范，暂不进 blind。

## HTTP / tokens 账
- 逻辑调用 8 / HTTP 尝试 8（预算 12）；状态 {"200": 8}；response_format 降级 0 次；图片共 254.4 KB（base64 不落盘）。
- tokens：prompt 14118 / completion 3158 / total 17276；bb 对象 32、带框覆盖 1.0、合法占带框 1.0；选图替换 {"positive": [], "normal": []}。

## 局限（务必读）
1. **8 张非盲 dev**（4 ehs_clear_verified 正例 + 4 normal30 对照，复用 task-52 同图同参考），模型可能见过同源内容，不能外推 blind；未跑 blind_v1、未改 src/config、未提交 git。
2. **参考非金标**（dev 报告 confirmed + labels csv，备注『图内可验证；来源标签待用户确认』）；4 张正常对照置信区间极宽 → **不是准确率、不是 FPR 验收**，只看方向。
3. **单轮 temp0**：无法区分约束生效与随机抖动；guard/网关 needs_human 含轻微格式违规，不等于模型判错；提示词加长与示例改动同时发生，不可归因单一改动。

## 后续清单
- 方向好：同约束补正常对照 ≥20 张 + 每类正例 2–3 张 + 双轮复采测稳定性，再议网关 rule_reentry 是否可放宽。
- 正例被压低：补"确有标签问题→照样 candidate"的正向示范，而非删约束；若模型无视约束段：把依据校验完全交给网关硬拦（basis_missing 已可判 human_review）。
- blind_v1 需另行授权；本次结果不作验收依据、不据此改主线。
