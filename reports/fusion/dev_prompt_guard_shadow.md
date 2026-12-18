# task-52 真实非盲 dev：B1f 提示词 FPR/解析 shadow（8 图）

- 2026-12-18T22:05:22Z｜1218noon 44a6b2b｜glm-4v-flash temp0 / json_object / **未发 max_tokens**（服务端默认 1024 上限）/ timeout 90s / base64
- 提示词：scripts/prompt_ab_compact_bb_evidence_f_pilot.py:PROMPT_B1F（导入复用，未改写）；2329 字，sha 778738facd9ae5d6，与 task-48 存档逐字一致 = **True**
- Guard：src/facts_v2_guard.guard_facts_response (facts-v2-guard-v1, 只读回放)（每条真实输出实时回放；参考来源逐图见 JSON 的 reference_source）

## 一句话结论
- **解析**：真实 dev **8/8 parse_ok**、strict_json 8/8、截断 **0 帧**、completion 峰值 688、cls 七类齐全 8/8 → 紧凑单行形态在真实图上未退化（1024 未触顶）。
- **正常对照**（4 张）：有候选 **4/4**（帧级候选率 1.0）、候选类共 4 个、绑定合法 4/4；commons_006→reagent_management
commons_016→reagent_management
commons_021→reagent_management
commons_042→reagent_management。
- **Guard**：needs_human **3/8**、clean accepted 5/8、ev mismatch 10、candidate weak 2、missing_class_check 0、dangling 0；正例命中参考 1/4（informational 粗比，非准确率）。

## 逐图
| sample | 组 | 参考(非金标) | HTTP | parse | finish | compl | ms | inv | bb合法 | 候选 | 绑定合法 | guard status/reason | violations | human |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management | 200 | Y | stop | 688 | 9835 | 6 | 6/6 | reagent_management | 1/1 | ok/ok | 无 | N |
| ehs_028_nefu_20250929_p03_003 | positive | flammable_near_heat | 200 | Y | stop | 294 | 4474 | 2 | 2/2 | reagent_management | 1/1 | ok/ok | 无 | N |
| ehs_014_nefu_20240914_p04_018 | positive | food_or_drink | 200 | Y | stop | 293 | 4386 | 2 | 2/2 | reagent_management | 1/1 | ok/ok | 无 | N |
| ehs_044_bucea_2025_p06_022 | positive | spill_or_obstruction | 200 | Y | stop | 367 | 6947 | 3 | 3/3 | — | 0/0 | ok/ok_with_flags | evidence_property_mismatchx3 | Y |
| commons_006 | normal | normal | 200 | Y | stop | 461 | 10890 | 4 | 4/4 | reagent_management | 1/1 | ok/ok_with_flags | evidence_property_mismatchx4,candidate_weak_evidencex1 weak=reagent_management | Y |
| commons_016 | normal | normal | 200 | Y | stop | 346 | 6549 | 3 | 3/3 | reagent_management | 1/1 | ok/ok | 无 | N |
| commons_021 | normal | normal | 200 | Y | stop | 532 | 11337 | 5 | 5/5 | reagent_management | 1/1 | ok/ok | 无 | N |
| commons_042 | normal | normal | 200 | Y | stop | 460 | 7250 | 4 | 4/4 | reagent_management | 1/1 | ok/ok_with_flags | evidence_property_mismatchx3,candidate_weak_evidencex1 weak=reagent_management | Y |

## 与合成 4 图 B1f pilot（task-48）对比
| 指标 | 合成 pilot | 本次真实 dev |
| --- | --- | --- |
| parse_ok | 4/4 | 8/8 |
| 截断帧 | 0 | 0 |
| completion 峰值 | 466 | 688 |
| 延迟中位 ms | 7680 | 7250 |
| total tokens | 12079 | 14159 |
| guard needs_human | 3 | 3 |
| ev mismatch | 8 | 10 |
| 正常对照有候选 | 1/2 | 4/4 |

## HTTP / tokens / 延迟账
- 逻辑调用 8 / HTTP 尝试 8（预算 12）；状态分布 {"200": 8}；response_format 降级 0 次；图片共 254.4 KB（base64 不落盘）。
- tokens：prompt 10718 / completion 3441 / total 14159；延迟中位 7250ms、最大 11337ms；每图明细见 JSON samples[]。
- bb：对象 29 个，带框 29（覆盖率 1.0），合法 29（占带框 1.0）；ev 超长 0；选图替换 {"positive": [], "normal": []}。

## 局限（务必读）
1. **8 图非盲 dev**：图与参考均来自本项目历史 dev 产物，模型可能见过同源内容，不能外推到 blind；未跑 blind_v1、未改 src/config、未提交 git。
2. **样本极小**：4 张正常对照的候选率置信区间很宽，只看方向，**不是 FPR 数字、不是准确率**；参考取 dev 报告 confirmed 结论 + labels csv（备注『图内可验证；来源标签待用户确认』），**非金标**。
3. **口径边界**：除 HTTP400 降级外无重试；guard 只读回放，其 needs_human 含轻微格式违规（region 离表、置信非锚点），不等于模型判错风险。

## 下一步建议
- 扩样：正常对照补到 ≥20 张（同 normal30 非盲 dev 池）才能粗估候选率；正例按 7 类各补 2–3 张覆盖 ppe/bulging/packaging。
- 提示词：若 mismatch 仍高，只改 ev 措辞示范（不动结构与调用参数），并继续逐字存档比对，避免口径漂移。
- 停止条件：若真实 dev 上出现截断或全帧 needs_human，先修形态再谈扩样；任何 blind_v1 结论需另行授权，本次结果不作验收依据。


## 补注（round677/678）：参考标签来源按 `dev_reference_label_provenance_audit.md` 修正

- 4张 normal30 参考：`normal30_secondopinion_labels.csv` 30行全为 `risk_type=normal / evidence=用户确认正常`（用户最终判定 C001-C024/C025-C048 全部正常）→ **用户确认正常**，不是“参考冲突/非金标”；旧 normal30 报告在 commons_006（ppe/food confirmed）、commons_016（spill confirmed×2）是旧管线误报。
- 4张 real_ehs_clear_verified 正例参考：`real_ehs_clear_verified_labels.csv` 的 notes 均“图内可验证；来源标签待用户确认” → 来源标签、非用户确认/非金标；正例命中只是 informational 方向，不能当真实召回/漏报结论。
- 因此 B1f 在4张正常对照的4/4 reagent 候选=相对用户确认正常的4个候选级假阳性；B1h正常0/4更贴合但不代表质量提升（正例0/4、28槽全checked_not_found、prompt含缺陷）。
