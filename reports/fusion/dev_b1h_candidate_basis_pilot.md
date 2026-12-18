# task-53 B1h：候选语义依据硬约束 · 真实非盲 dev 8 图 pilot

- 2026-12-18T22:28:11Z｜1218noon af2bc7f｜glm-4v-flash temp0 / json_object / **未发 max_tokens**（默认 1024）/ timeout 90s / base64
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

## 判定与关键观察
- **不建议按现形态扩样（抑制有效，代价未定）**：正常候选 4/4 → **0/4**、网关 confirmed=0、parse 8/8 无截断；但正例参考命中 1/4 → **0/4**，且抑制是把 28 个 cls 槽全填成 checked_not_found（unable_to_check 0）+ 正例侧多贴 label 换来的：等于用未核实的"无问题"断言替换误报，FP 降低与静默 FN 在本 8 图上不可分 → 先修提示词缺陷、补 unable_to_check 与"确有标签问题照样 candidate"的正向示范，并复核冲突参考，再谈扩样/blind。
- **提示词构造缺陷（不粉饰）**：实际发出的 B1h 比设计稿多一行『# 构造说明…』——压缩补丁误落进 _BLOCK 字符串，**已随真实请求发出**：实际 sha cf0a708452b54956/3263字，设计稿 sha 535a4a3cbb5211a7/3190字。无法排除这行噪声对抑制强度的影响 → 本次只是"带缺陷提示词的观测"。
- **三态塌陷成 checked_not_found**：正常对照 4 帧 cls 槽 checked_not_found **28** 个、unable_to_check **0** 个 → 约束没教会模型"没把握就 abstain"，而是用"确实看清且无问题"顶掉候选；commons_006/016 主线旧结论曾含 food_or_drink/ppe_missing/spill_or_obstruction，本次同为 checked_not_found，8 张图**分不清真抑制还是静默漏报**（参考互相冲突、非金标）。
- **参考命中实损**：task-52 唯一命中图 ehs_003(reagent_management) 本次零候选，且 6 件对象**一个 label 都没声明** → 模型按"不提标签就不触发约束"绕行，命中 1/4 → **0/4**。
- **正例侧改靠多贴 label 凑依据**：仍 2/4 张正例 candidate reagent_management（标签风险对象占比 ehs_028 2/2、ehs_014 12/12、ehs_044 2/2），语义自查判"依据成立"、但这两张参考类型是 food_or_drink/spill_or_obstruction → 跨类误报换合规外衣过关：网关 human_review 1（ehs_014 weak_evidence+unsupported_properties）、rule_reentry 1（ehs_044）；guard ev mismatch 10→15 同源。
- **成本/形态无退化**：加长 934 字后 parse 8/8、strict_json 8/8、截断 0、completion 峰值 787（未触 1024）、total tokens 17276（B1f 14159）、延迟中位 6940ms（B1f 7250）、bb 覆盖/合法 1.0。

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


## 补注（round677/678）：参考标签来源按 `dev_reference_label_provenance_audit.md` 修正

- 4张 normal30 参考：`normal30_secondopinion_labels.csv` 30行全为 `risk_type=normal / evidence=用户确认正常`（用户最终判定 C001-C024/C025-C048 全部正常）→ **用户确认正常**，不是“参考冲突/非金标”；旧 normal30 报告在 commons_006（ppe/food confirmed）、commons_016（spill confirmed×2）是旧管线误报。
- 4张 real_ehs_clear_verified 正例参考：`real_ehs_clear_verified_labels.csv` 的 notes 均“图内可验证；来源标签待用户确认” → 来源标签、非用户确认/非金标；正例命中只是 informational 方向，不能当真实召回/漏报结论。
- 因此 B1f 在4张正常对照的4/4 reagent 候选=相对用户确认正常的4个候选级假阳性；B1h正常0/4更贴合但不代表质量提升（正例0/4、28槽全checked_not_found、prompt含缺陷）。
