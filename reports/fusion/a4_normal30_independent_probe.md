# A4 独立视觉 normal30 扩大评估（Command Code DeepSeek V4.1 Flash，非盲 dev）

- 生成时间（UTC）：2026-12-19T05:49:31+00:00；schema `a4-normal30-independent-probe-v1`。
- **边界**：本报告是**非盲 dev** 方向性探针——30 张均为 `normal30_secondopinion_labels.csv` 中**用户确认正常**的 dev 图（split=`clean_real_normal`，用户最终判定 C001-C024 / C025-C048 全部正常）；同一 B1f 提示词，Command Code `deepseek/deepseek-v4.1-flash`，temperature 0，单次运行。
- **不是** blind_v1/blind_v2、**不是**验收/准确率/FPR 结论；无正例帧，不能估计召回/漏报；不改变默认配置/规则/权重/源码；未 git commit/push。
- 报告中的 normal candidate frame 只表示该模型在该批用户确认正常 dev 图上**产生了 guard 候选**，不等于经核实的误报，不能外推为线上 FPR。

## 1. 运行设置与状态

- 后端：provider `commandcode`，base_url `https://api.commandcode.ai/provider/v1`，model `deepseek/deepseek-v4.1-flash`，image `data_uri`，User-Agent `python-requests/2.34.2`。
- 请求：temperature `0`，response_format `json_object`，**不发 max_tokens**（`max_tokens_sent=False`），timeout 180s，直连无代理 opener。
- 重试：仅 429/5xx/网络错误最多额外 2 次（backoff [2.0, 8.0]s，Retry-After 上限 20.0s）；HTTP400 允许一次 response_format 降级；预算 30 逻辑调用 / 45 HTTP。
- 提示词：`scripts/prompt_ab_compact_bb_evidence_f_pilot.py:PROMPT_B1F`，2329 字，sha256_16 `778738facd9ae5d6`，与 prior dev probe 一致 = **True**；7 类 risk_types：ppe_missing, reagent_management, flammable_near_heat, food_or_drink, spill_or_obstruction, packaging_damage, container_bulging。
- 凭据：来自 `COMMANDCODE_API_KEY`（Windows 用户环境变量，source=`process_env`），仅内存读取，未打印、未落盘（`key_present=True`，`key_written_to_disk=False`）。
- 网关：`{"enabled": true, "a4_enabled": true, "a4_candidate_union": false, "second_guard_result": null}`，second_guard_result=None；**仅 shadow 回放**，`DEFAULT_CFG.enabled=false` 保持不变；不修改 gateway/guard/策略。
- **运行状态**：`complete_30_of_30_with_failed_frames`；已执行 **30/30** 帧；HTTP 尝试 **33/45**；剩余 0 帧。
- pilot 门槛：`ok=True`（5/5 pilot frames: HTTP 200 + strict JSON parse + guard status ok + no truncation）；本轮 pilot 已执行 5/5，HTTP ok 5、parse_ok 5、strict_json 5、guard_ok 5、truncated 0；failed=—；reason=`ok`。
- 停止状态：`stopped=False`；`stopped_reason=None`。停止规则：失败帧≥5、连续失败≥3、HTTP 429 尝试≥6、连续以 429 结束的帧≥3，或预算耗尽。

## 2. 汇总指标

- **normal candidate frames**：**22/30** 已执行帧（占已执行 0.7333；标签总数 30，写作 22/30）；无候选帧 8；候选槽 **28**；每帧候选数分布 `{"0": 8, "1": 18, "2": 2, "3": 2}`。
- 候选类型（帧数）：`{"ppe_missing": 4, "reagent_management": 22, "flammable_near_heat": 0, "food_or_drink": 0, "spill_or_obstruction": 2, "packaging_damage": 0, "container_bulging": 0}`；候选类型（槽数）：`{"ppe_missing": 4, "reagent_management": 22, "flammable_near_heat": 0, "food_or_drink": 0, "spill_or_obstruction": 2, "packaging_damage": 0, "container_bulging": 0}`；出现类型：ppe_missing, reagent_management, spill_or_obstruction。
- 候选绑定对象引用总数：83；弱证据候选槽 0；含悬空对象引用候选槽 0。
- **HTTP/解析**：HTTP ok 28/30；HTTP 状态分布 `{"200": 28, "400": 4, "network_error": 1}`；parse_ok **28/30**；strict_json 28；parse_failures 2；truncated **0**；重试 3 次（3 个逻辑调用有重试），429 尝试 0，5xx 尝试 0，response_format 降级尝试 2。
- **guard/人审**：guard status `{"ok": 28, "empty_response": 2}`，reason `{"ok": 26, "ok_with_flags": 2, "empty_response": 2}`；guard ok 28/30；needs_human **4**（['commons_042', 'commons_054', 'commons_055', 'commons_066']）；含 violation 帧 2（['commons_042', 'commons_066']）；violation 累计 `{"confidence_offanchor": 4}`。
- **Tokens**：prompt 38227，completion 84205，total **122432**（usage 帧 28；均/帧 `{"prompt_tokens": 1365.2, "completion_tokens": 3007.3, "total_tokens": 4372.6}`）；completion max **5556**（commons_035），min 420，mean 3007.3；hidden reasoning tokens 69234（占 completion 82.22%）。
- **延迟（HTTP ok 帧）**：n=28，mean 39594.6ms，median 39087.0ms，min 7245.0ms，max 79029.0ms，p95 65069.0ms；上中位 39351.0ms；全执行帧（含失败）`{"n": 30, "mean": 37211.5, "median": 37782.0, "min": 3044.0, "max": 79029.0, "p95": 65069.0, "upper_median": 38823.0}`；HTTP 单次尝试延迟 `{"n": 33, "mean": 33767.6, "median": 31944.0, "min": 1289.0, "max": 79029.0, "p95": 65069.0, "upper_median": 31944.0}`。耗时含网络与服务端排队/重试等待。
- **Gateway 不变式**：confirmed_findings 合计 **0**（max 0）；confirmed_emitted_any **False**；任一候选 confirmed=true **False**；inputs_modified_any **False**；`gateway_invariant_confirmed_zero=**True**`；`second_model_used_any=False`。

### Tokens 与延迟明细

| 项目 | 值 |
|---|---|
| prompt_tokens 合计 | 38227 |
| completion_tokens 合计 | 84205 |
| total_tokens 合计 | 122432 |
| completion max / 样本 | 5556 / commons_035 |
| completion mean / min | 3007.3 / 420 |
| hidden reasoning tokens（占 completion） | 69234（82.22%） |
| latency mean / median | 39594.6ms / 39087.0ms |
| latency min / max | 7245.0ms / 79029.0ms |
| latency p95 / upper median | 65069.0ms / 39351.0ms |

## 3. 逐图结果（按 CSV 顺序）

| sample | pilot | HTTP | 尝试 | parse | strict | finish | compl | ms | 候选 | 槽 | guard | violations | human | cls C/N/U/M | gateway 帧决策 | gateway 候选决策 |
|---|---|---|---:|---|---|---|---:|---:|---|---:|---|---|---|---|---|---|
| commons_005 | Y | 200 | 1 | Y | Y | stop | 3717 | 44127 | reagent_management | 1 | ok/ok | — | N | C1/N5/U1/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_006 | Y | 200 | 1 | Y | Y | stop | 3114 | 36741 | ppe_missing,reagent_management | 2 | ok/ok | — | N | C2/N5/U0/M0 | candidates_processed | ppe_missing:rule_reentry_required; reagent_management:rule_reentry_required |
| commons_011 | N | 200 | 1 | Y | Y | stop | 4343 | 50444 | ppe_missing,reagent_management,spill_or_obstruction | 3 | ok/ok | — | N | C3/N4/U0/M0 | candidates_processed | ppe_missing:rule_reentry_required; reagent_management:rule_reentry_required; spill_or_obstruction:human_review |
| commons_016 | Y | 200 | 1 | Y | Y | stop | 2381 | 26962 | ppe_missing,reagent_management,spill_or_obstruction | 3 | ok/ok | — | N | C3/N3/U1/M0 | candidates_processed | ppe_missing:rule_reentry_required; reagent_management:human_review; spill_or_obstruction:human_review |
| commons_021 | Y | 200 | 1 | Y | Y | stop | 4077 | 49234 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_031 | N | 200 | 1 | Y | Y | stop | 2007 | 26765 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_035 | N | 200 | 1 | Y | Y | stop | 5556 | 65069 | ppe_missing,reagent_management | 2 | ok/ok | — | N | C2/N4/U1/M0 | candidates_processed | ppe_missing:rule_reentry_required; reagent_management:rule_reentry_required |
| commons_037 | N | 200 | 1 | Y | Y | stop | 4259 | 55401 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_041 | N | 200 | 1 | Y | Y | stop | 1690 | 20188 | — | 0 | ok/ok | — | N | C0/N7/U0/M0 | no_candidate | — |
| commons_042 | Y | 200 | 1 | Y | Y | stop | 1919 | 22195 | reagent_management | 1 | ok/ok_with_flags | confidence_offanchor=2 | Y | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_044 | N | 200 | 1 | Y | Y | stop | 4179 | 51319 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_045 | N | 200 | 1 | Y | Y | stop | 5012 | 57202 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_046 | N | 200 | 1 | Y | Y | stop | 3526 | 38823 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_047 | N | 200 | 1 | Y | Y | stop | 5078 | 62629 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_048 | N | 200 | 1 | Y | Y | stop | 3238 | 43427 | — | 0 | ok/ok | — | N | C0/N6/U1/M0 | no_candidate | — |
| commons_049 | N | 200 | 1 | Y | Y | stop | 4333 | 53266 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_051 | N | 200 | 1 | Y | Y | stop | 1525 | 21670 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_054 | N | 400 | 2 | N | N | None | None | 3044 | — | 0 | empty_response/empty_response | — | Y | C0/N0/U0/M7 | abstain | — |
| commons_055 | N | 400 | 2 | N | N | None | None | 4650 | — | 0 | empty_response/empty_response | — | Y | C0/N0/U0/M7 | abstain | — |
| commons_061 | N | 200 | 1 | Y | Y | stop | 4622 | 55043 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_064 | N | 200 | 1 | Y | Y | stop | 420 | 7245 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_066 | N | 200 | 1 | Y | Y | stop | 1068 | 13736 | reagent_management | 1 | ok/ok_with_flags | confidence_offanchor=2 | Y | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_067 | N | 200 | 1 | Y | Y | stop | 1937 | 23127 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:rule_reentry_required |
| commons_068 | N | 200 | 1 | Y | Y | stop | 2646 | 31945 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_069 | N | 200 | 1 | Y | Y | stop | 3164 | 39351 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_070 | N | 200 | 1 | Y | Y | stop | 2441 | 31271 | — | 0 | ok/ok | — | N | C0/N7/U0/M0 | no_candidate | — |
| commons_071 | N | 200 | 1 | Y | Y | stop | 1480 | 18376 | reagent_management | 1 | ok/ok | — | N | C1/N6/U0/M0 | candidates_processed | reagent_management:human_review |
| commons_075 | N | 200 | 2 | Y | Y | stop | 1670 | 35755 | — | 0 | ok/ok | — | N | C0/N7/U0/M0 | no_candidate | — |
| commons_076 | N | 200 | 1 | Y | Y | stop | 3678 | 48310 | — | 0 | ok/ok | — | N | C0/N7/U0/M0 | no_candidate | — |
| commons_077 | N | 200 | 1 | Y | Y | stop | 1125 | 79029 | — | 0 | ok/ok | — | N | C0/N7/U0/M0 | no_candidate | — |

### class_checks 三态逐图（C=候选对象，N=checked_not_found，U=unable_to_check，M=缺失）

> 单元格 `C:oX,oY` 为候选绑定的对象 id；`N` 仅表示模型自称已检查且未发现，不是人工核清；`U` 表示模型自称看不清/无法检查；`M` 为 guard 未拿到该类型检查（解析/截断/失败）。

| sample | ppe_missing | reagent_management | flammable_near_heat | food_or_drink | spill_or_obstruction | packaging_damage | container_bulging |
|---|---|---|---|---|---|---|---|
| commons_005 | U | C:o1,o2,o3,o7 | N | N | N | N | N |
| commons_006 | C:o1 | C:o3,o4,o5,o6,o8 | N | N | N | N | N |
| commons_011 | C:o12 | C:o1,o2,o3 | N | N | C:o7,o6 | N | N |
| commons_016 | C:o7 | C:o5 | N | N | C:o4 | N | U |
| commons_021 | N | C:o2,o3,o4,o5,o6 | N | N | N | N | N |
| commons_031 | N | C:o2 | N | N | N | N | N |
| commons_035 | C:o1 | C:o2,o7,o8,o9,o10 | N | N | N | N | U |
| commons_037 | N | C:o1,o2,o3,o4,o5,o6 | N | N | N | N | N |
| commons_041 | N | N | N | N | N | N | N |
| commons_042 | N | C:o3,o4,o5,o6,o7,o8,o9,o10 | N | N | N | N | N |
| commons_044 | N | C:o1,o2,o3 | N | N | N | N | N |
| commons_045 | N | C:o1,o6 | N | N | N | N | N |
| commons_046 | N | C:o5,o6,o12 | N | N | N | N | N |
| commons_047 | N | C:o9,o11 | N | N | N | N | N |
| commons_048 | N | U | N | N | N | N | N |
| commons_049 | N | C:o2,o4,o6 | N | N | N | N | N |
| commons_051 | N | C:o1,o4 | N | N | N | N | N |
| commons_054 | M | M | M | M | M | M | M |
| commons_055 | M | M | M | M | M | M | M |
| commons_061 | N | C:o1,o2,o3,o4,o5,o6,o7,o8,o9 | N | N | N | N | N |
| commons_064 | N | C:o1 | N | N | N | N | N |
| commons_066 | N | C:o1,o2,o3,o4,o5,o6 | N | N | N | N | N |
| commons_067 | N | C:o4 | N | N | N | N | N |
| commons_068 | N | C:o2,o9 | N | N | N | N | N |
| commons_069 | N | C:o3,o7 | N | N | N | N | N |
| commons_070 | N | N | N | N | N | N | N |
| commons_071 | N | C:o5,o6 | N | N | N | N | N |
| commons_075 | N | N | N | N | N | N | N |
| commons_076 | N | N | N | N | N | N | N |
| commons_077 | N | N | N | N | N | N | N |

### 候选明细（候选槽 → 绑定对象 / gateway）

| sample | risk_type | 绑定对象 ids | valid ids | dangling ids | weak_evidence | gateway decision | gateway reasons |
|---|---|---|---|---|---|---|---|
| commons_005 | reagent_management | o1,o2,o3,o7 | o1,o2,o3,o7 | — | N | rule_reentry_required | — |
| commons_006 | ppe_missing | o1 | o1 | — | N | rule_reentry_required | — |
| commons_006 | reagent_management | o3,o4,o5,o6,o8 | o3,o4,o5,o6,o8 | — | N | rule_reentry_required | — |
| commons_011 | ppe_missing | o12 | o12 | — | N | rule_reentry_required | — |
| commons_011 | reagent_management | o1,o2,o3 | o1,o2,o3 | — | N | rule_reentry_required | — |
| commons_011 | spill_or_obstruction | o7,o6 | o7,o6 | — | N | human_review | candidate_basis_missing:spill_or_obstruction_fact |
| commons_016 | ppe_missing | o7 | o7 | — | N | rule_reentry_required | — |
| commons_016 | reagent_management | o5 | o5 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_016 | spill_or_obstruction | o4 | o4 | — | N | human_review | candidate_basis_missing:spill_or_obstruction_fact |
| commons_021 | reagent_management | o2,o3,o4,o5,o6 | o2,o3,o4,o5,o6 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_031 | reagent_management | o2 | o2 | — | N | rule_reentry_required | — |
| commons_035 | ppe_missing | o1 | o1 | — | N | rule_reentry_required | — |
| commons_035 | reagent_management | o2,o7,o8,o9,o10 | o2,o7,o8,o9,o10 | — | N | rule_reentry_required | — |
| commons_037 | reagent_management | o1,o2,o3,o4,o5,o6 | o1,o2,o3,o4,o5,o6 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_042 | reagent_management | o3,o4,o5,o6,o7,o8,o9,o10 | o3,o4,o5,o6,o7,o8,o9,o10 | — | N | human_review | guard_needs_human_review, guard_violations:confidence_offanchor |
| commons_044 | reagent_management | o1,o2,o3 | o1,o2,o3 | — | N | rule_reentry_required | — |
| commons_045 | reagent_management | o1,o6 | o1,o6 | — | N | rule_reentry_required | — |
| commons_046 | reagent_management | o5,o6,o12 | o5,o6,o12 | — | N | rule_reentry_required | — |
| commons_047 | reagent_management | o9,o11 | o9,o11 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_049 | reagent_management | o2,o4,o6 | o2,o4,o6 | — | N | rule_reentry_required | — |
| commons_051 | reagent_management | o1,o4 | o1,o4 | — | N | rule_reentry_required | — |
| commons_061 | reagent_management | o1,o2,o3,o4,o5,o6,o7,o8,o9 | o1,o2,o3,o4,o5,o6,o7,o8,o9 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_064 | reagent_management | o1 | o1 | — | N | rule_reentry_required | — |
| commons_066 | reagent_management | o1,o2,o3,o4,o5,o6 | o1,o2,o3,o4,o5,o6 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact, guard_needs_human_review, guard_violations:confidence_offanchor |
| commons_067 | reagent_management | o4 | o4 | — | N | rule_reentry_required | — |
| commons_068 | reagent_management | o2,o9 | o2,o9 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_069 | reagent_management | o3,o7 | o3,o7 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |
| commons_071 | reagent_management | o5,o6 | o5,o6 | — | N | human_review | candidate_basis_missing:reagent_label_risk_fact |

## 4. Gateway 决策（shadow replay；confirmed=0 不变式）

- 回放配置：`{"enabled": true, "a4_enabled": true, "a4_candidate_union": false, "second_guard_result": null}`；输入=本轮独立模型 guard，无 second guard、无候选并集。**仅 shadow 回放**；`DEFAULT_CFG` 未改（`enabled=false`），不修改 src/gateway/guard/默认配置。
- 帧级 gateway decision：`{"candidates_processed": 22, "no_candidate": 6, "abstain": 2}`（`no_candidate`=guard ok 且无候选；`abstain`=guard 非 ok；`candidates_processed`=有候选进入逐候选路由）。
- 候选级 decision：`{"rule_reentry_required": 16, "human_review": 12}`；候选总数 28；reason 累计 `{"candidate_basis_missing:spill_or_obstruction_fact": 2, "candidate_basis_missing:reagent_label_risk_fact": 9, "guard_needs_human_review": 2, "guard_violations:confidence_offanchor": 2}`。
- **confirmed_findings 合计 0 / max 0**；`confirmed_emitted_any=False`；任一候选 `confirmed=true=False`；`inputs_modified_any=False`；**确认不变式通过 = True**。
- 解读：gateway 仅把候选路由到 `rule_reentry_required` / `human_review` / `blocked`，永不直接 confirmed；`confirmed=0` 是设计不变式，不是“模型没有误报”的证据。`rule_reentry_required` 也不等于风险成立。

## 5. class_checks 三态汇总

| risk_type | candidate_objects 帧 | 候选槽 | 绑定对象引用 | checked_not_found 帧 | unable_to_check 帧 | missing 帧 |
|---|---:|---:|---:|---:|---:|---:|
| ppe_missing | 4 | 4 | 4 | 23 | 1 | 2 |
| reagent_management | 22 | 22 | 76 | 5 | 1 | 2 |
| flammable_near_heat | 0 | 0 | 0 | 28 | 0 | 2 |
| food_or_drink | 0 | 0 | 0 | 28 | 0 | 2 |
| spill_or_obstruction | 2 | 2 | 3 | 26 | 0 | 2 |
| packaging_damage | 0 | 0 | 0 | 28 | 0 | 2 |
| container_bulging | 0 | 0 | 0 | 26 | 2 | 2 |
| **合计（30 帧×7 类）** | **28** | **28** | **83** | **164** | **4** | **14** |

- 全部 7 类均为 `checked_not_found` 的帧：**5/30**（['commons_041', 'commons_070', 'commons_075', 'commons_076', 'commons_077']）；至少一类 `unable_to_check` 的帧：4（['commons_005', 'commons_016', 'commons_035', 'commons_048']）；至少一类 `checked_not_found` 的帧：28；含缺失 class_check 的帧：2（['commons_054', 'commons_055']）。
- 三态均为**模型自述的检查状态**：`checked_not_found` 只表示模型声称看到了且该类未成立，不是人工核清，也不是“这张图无风险”的已验证结论；`unable_to_check` 不等于正常；`candidate_objects` 只是模型候选，须经 guard/gateway/下游复核，永不直接 confirmed。

## 6. 与 prior dev probe 的 4 帧子集对比（006/016/021/042）

- 对比来源：`reports/fusion/a4_independent_vision_dev_probe.json` 中 4 张 normal 帧（prior 共 8 帧：4 张来源标签正例 + 4 张用户确认正常；只比较这 4 张 normal）。
- 同提示词校验：prior 2329 字 / sha `778738facd9ae5d6` vs 本轮 2329 字 / sha `778738facd9ae5d6`，**一致=True**；同 model/provider/temperature/no-max_tokens；prior timeout 120s、预算 8逻辑/12HTTP；本轮 timeout 180s、预算 30/45。
- **候选帧**：prior **4/4** vs 本轮 **4/4**（已对比 4/4）；候选槽 prior 6 → 本轮 7；候选集合相同的帧 3/4；变化帧 1/4。
- guard status 变化帧 0；needs_human 变化帧 1；class_check 状态格变化 1/28；同状态但绑定对象变化格 6；gateway 候选决策集合相同的帧 2/4；prior gateway confirmed_findings 合计 0、confirmed_emitted_any False。

| sample | prior 候选 | 本轮候选 | 集合相同 | 槽 prior→本轮 | guard prior→本轮 | human prior→本轮 | 状态变化类 | 绑定对象变化类 |
|---|---|---|---|---|---|---|---|---|
| commons_006 | ppe_missing,reagent_management | ppe_missing,reagent_management | 是 | 2→2 | ok/ok→ok/ok | N→N | — | ppe_missing,reagent_management |
| commons_016 | reagent_management,spill_or_obstruction | ppe_missing,reagent_management,spill_or_obstruction | 否 | 2→3 | ok/ok→ok/ok | N→N | ppe_missing | reagent_management,spill_or_obstruction |
| commons_021 | reagent_management | reagent_management | 是 | 1→1 | ok/ok→ok/ok | N→N | — | reagent_management |
| commons_042 | reagent_management | reagent_management | 是 | 1→1 | ok/ok→ok/ok_with_flags | N→Y | — | reagent_management |

候选绑定对象 / 状态变化明细（prior → 本轮）：
- commons_006 `ppe_missing`：candidate_objects [o6,o12] → candidate_objects [o1]
- commons_006 `reagent_management`：candidate_objects [o2,o3,o4,o5] → candidate_objects [o3,o4,o5,o6,o8]
- commons_016 `ppe_missing`：unable_to_check [—] → candidate_objects [o7]
- commons_016 `reagent_management`：candidate_objects [o2] → candidate_objects [o5]
- commons_016 `spill_or_obstruction`：candidate_objects [o1] → candidate_objects [o4]
- commons_021 `reagent_management`：candidate_objects [o3,o4,o5,o6,o7,o8,o9,o10] → candidate_objects [o2,o3,o4,o5,o6]
- commons_042 `reagent_management`：candidate_objects [o2,o3,o4,o5,o6,o7,o8,o9,o10] → candidate_objects [o3,o4,o5,o6,o7,o8,o9,o10]

- prior gateway 候选决策（由 prior guard 零 API 重算，single independent guard）：`{"commons_006": {"ppe_missing": "rule_reentry_required", "reagent_management": "human_review"}, "commons_016": {"reagent_management": "rule_reentry_required", "spill_or_obstruction": "human_review"}, "commons_021": {"reagent_management": "human_review"}, "commons_042": {"reagent_management": "human_review"}}`
- 本轮 gateway 候选决策：`{"commons_006": {"ppe_missing": "rule_reentry_required", "reagent_management": "rule_reentry_required"}, "commons_016": {"ppe_missing": "rule_reentry_required", "reagent_management": "human_review", "spill_or_obstruction": "human_review"}, "commons_021": {"reagent_management": "human_review"}, "commons_042": {"reagent_management": "human_review"}}`

**对比解读边界**：这 4 帧是同一批非盲 dev 帧的重复测量，不是独立留出集；prior 与本轮 timeout/预算略不同，且 relay/模型在 temp=0 下也不保证逐字节确定；因此差异只能描述为“本轮相对 prior 的方向性变化”，不能归因为模型升级/退化或用于验收。prior normal 4/4 有候选、本轮子集候选帧/槽如上；两轮都没有 confirmed findings（gateway 不变式）。

## 7. 边界、caveats 与不可声称项

1. **非盲 dev only**：30 张均为既有 normal30 标签中用户确认正常（clean_real_normal）的 dev 图，非金标盲测；不是 blind_v1/v2；不触碰 blind 数据。
2. **不能宣称 FPR/准确率/验收**：normal candidate frame 只是该模型+提示词在该批 dev 图上的方向性候选计数；候选尚未经人工逐条复核，可能来自 policy 边界、弱依据、距离/标签不清等；n=30 单次 temp0 运行，无重复、无置信区间、无正例/召回对照，不可外推线上分布。
3. **不是与旧方案/其他模型的对照胜负**：本轮只跑一个模型、一个 prompt、一个 arm（无 GLM/clean v2 同批对照）；prior 4 帧仅为同模型历史重复测量，不能推出“更好/更差”。
4. **guard/gateway 的边界**：guard 校验结构/措辞/证据一致性，不验证像素内容；gateway 仅做保守路由（candidates → human/reentry/blocked），永不 confirmed；`confirmed_findings=0` 是设计不变式，不能当作“无误报/正确”的证明。gateway `enabled=true` 仅用于本报告的 shadow 回放，默认配置未改。
5. **class_checks 三态是模型自述**：`checked_not_found` 不是人工核清；`unable_to_check` 不是正常；`missing` 出现在解析失败/截断帧。候选绑定对象/弱证据计数用于方向性观察，不构成风险认定。
6. **成本与延迟**：tokens 含 hidden reasoning（completion_tokens 包含 reasoning_tokens）；耗时含网络、重试 backoff 与服务端排队；失败/截断帧的 usage 可能缺失或为空，tokens 合计只覆盖有 usage 的帧。
7. **无默认改动**：未改任务/规则/权重/源码/配置；未 git commit/push；只写本任务约定产物路径。B1f 提示词原样 import，sha 与 prior 一致。

## 8. 产物与复现

- 主 JSON：`reports/fusion/a4_normal30_independent_probe.json`；本报告：`reports/fusion/a4_normal30_independent_probe.md`。
- 工作目录 `reports/fusion/a4_normal30_independent_probe_work/`：`state.json`（可恢复状态/参数/停止规则）、`raw_responses.json`（30/30 帧原始 content/parsed/guard/gateway，已执行帧全量）、`http_log.json`（33 次 HTTP 尝试：HTTP 号/状态/错误摘要/延迟/重试等待，无 headers/key）、`run.log`（逐帧与里程碑日志）。
- 复现（PowerShell，Key 只从 Windows 用户环境变量注入进程，不打印）：
```powershell
$env:COMMANDCODE_API_KEY = [Environment]::GetEnvironmentVariable('COMMANDCODE_API_KEY','User')
$py = 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py scripts/a4_normal30_independent_probe.py --stage pilot   # 5 张 pilot + 门槛报告
& $py scripts/a4_normal30_independent_probe.py --stage full    # 校验 pilot 门槛后续跑余 25 张
& $py scripts/a4_normal30_independent_probe.py --stage report  # 零 API 重建 JSON/MD
```
- 脚本亦可直接读取 Windows 用户环境变量（winreg）而不依赖已存在的进程 env；任何路径都不写 key。

## 附录：summary JSON

```json
{
  "normal_frames_labeled": 30,
  "normal_frames_evaluated": 30,
  "logical_calls": 30,
  "logical_budget": 30,
  "http_attempts": 33,
  "http_budget": 45,
  "http_by_status": {
    "200": 28,
    "400": 4,
    "network_error": 1
  },
  "http_429_attempts": 0,
  "http_5xx_attempts": 0,
  "http_retries_total": 3,
  "http_logical_calls_with_retry": 3,
  "http_downgrade_attempts": 2,
  "http_attempt_latency_ms": {
    "n": 33,
    "mean": 33767.6,
    "median": 31944.0,
    "min": 1289.0,
    "max": 79029.0,
    "p95": 65069.0,
    "upper_median": 31944.0
  },
  "http_ok_frames": 28,
  "frame_ok": 28,
  "logical_failed_frames": 2,
  "parse_ok": 28,
  "strict_json": 28,
  "parse_failures": 2,
  "truncated": 0,
  "truncated_ids": [],
  "guard_status_counts": {
    "ok": 28,
    "empty_response": 2
  },
  "guard_reason_counts": {
    "ok": 26,
    "ok_with_flags": 2,
    "empty_response": 2
  },
  "guard_ok_frames": 28,
  "needs_human": 4,
  "needs_human_sample_ids": [
    "commons_042",
    "commons_054",
    "commons_055",
    "commons_066"
  ],
  "violation_totals": {
    "confidence_offanchor": 4
  },
  "samples_with_violations": 2,
  "violation_sample_ids": [
    "commons_042",
    "commons_066"
  ],
  "completion_max": 5556,
  "completion_max_sample_id": "commons_035",
  "completion_min": 420,
  "completion_mean": 3007.3,
  "usage_frames": 28,
  "tokens": {
    "prompt_tokens": 38227,
    "completion_tokens": 84205,
    "total_tokens": 122432
  },
  "tokens_per_usage_frame_mean": {
    "prompt_tokens": 1365.2,
    "completion_tokens": 3007.3,
    "total_tokens": 4372.6
  },
  "reasoning_tokens_total": 69234,
  "reasoning_share_of_completion": 0.8222,
  "latency_ms": {
    "n": 28,
    "mean": 39594.6,
    "median": 39087.0,
    "min": 7245.0,
    "max": 79029.0,
    "p95": 65069.0,
    "upper_median": 39351.0
  },
  "latency_ms_all_executed": {
    "n": 30,
    "mean": 37211.5,
    "median": 37782.0,
    "min": 3044.0,
    "max": 79029.0,
    "p95": 65069.0,
    "upper_median": 38823.0
  },
  "normal_candidate_frames": 22,
  "normal_non_candidate_frames": 8,
  "candidate_frame_rate_evaluated": 0.7333,
  "candidate_frames_over_30": "22/30",
  "candidate_frame_ids": [
    "commons_005",
    "commons_006",
    "commons_011",
    "commons_016",
    "commons_021",
    "commons_031",
    "commons_035",
    "commons_037",
    "commons_042",
    "commons_044",
    "commons_045",
    "commons_046",
    "commons_047",
    "commons_049",
    "commons_051",
    "commons_061",
    "commons_064",
    "commons_066",
    "commons_067",
    "commons_068",
    "commons_069",
    "commons_071"
  ],
  "non_candidate_frame_ids": [
    "commons_041",
    "commons_048",
    "commons_054",
    "commons_055",
    "commons_070",
    "commons_075",
    "commons_076",
    "commons_077"
  ],
  "candidate_slot_count": 28,
  "candidate_slots_per_frame": {
    "0": 8,
    "1": 18,
    "2": 2,
    "3": 2
  },
  "candidate_type_frame_counts": {
    "ppe_missing": 4,
    "reagent_management": 22,
    "flammable_near_heat": 0,
    "food_or_drink": 0,
    "spill_or_obstruction": 2,
    "packaging_damage": 0,
    "container_bulging": 0
  },
  "candidate_type_slot_counts": {
    "ppe_missing": 4,
    "reagent_management": 22,
    "flammable_near_heat": 0,
    "food_or_drink": 0,
    "spill_or_obstruction": 2,
    "packaging_damage": 0,
    "container_bulging": 0
  },
  "candidate_types_observed": [
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction"
  ],
  "candidate_bound_object_refs_total": 83,
  "candidate_slots_weak_evidence": 0,
  "candidate_slots_with_dangling_refs": 0,
  "class_state_totals": {
    "candidate_objects": 28,
    "checked_not_found": 164,
    "unable_to_check": 4,
    "missing": 14
  },
  "class_by_risk_type": {
    "ppe_missing": {
      "candidate_objects": 4,
      "checked_not_found": 23,
      "unable_to_check": 1,
      "missing": 2
    },
    "reagent_management": {
      "candidate_objects": 22,
      "checked_not_found": 5,
      "unable_to_check": 1,
      "missing": 2
    },
    "flammable_near_heat": {
      "candidate_objects": 0,
      "checked_not_found": 28,
      "unable_to_check": 0,
      "missing": 2
    },
    "food_or_drink": {
      "candidate_objects": 0,
      "checked_not_found": 28,
      "unable_to_check": 0,
      "missing": 2
    },
    "spill_or_obstruction": {
      "candidate_objects": 2,
      "checked_not_found": 26,
      "unable_to_check": 0,
      "missing": 2
    },
    "packaging_damage": {
      "candidate_objects": 0,
      "checked_not_found": 28,
      "unable_to_check": 0,
      "missing": 2
    },
    "container_bulging": {
      "candidate_objects": 0,
      "checked_not_found": 26,
      "unable_to_check": 2,
      "missing": 2
    }
  },
  "class_bound_object_refs_by_type": {
    "ppe_missing": 4,
    "reagent_management": 76,
    "flammable_near_heat": 0,
    "food_or_drink": 0,
    "spill_or_obstruction": 3,
    "packaging_damage": 0,
    "container_bulging": 0
  },
  "class_bound_object_refs_total": 83,
  "all_checked_not_found_frames": 5,
  "all_checked_not_found_ids": [
    "commons_041",
    "commons_070",
    "commons_075",
    "commons_076",
    "commons_077"
  ],
  "any_unable_to_check_frames": 4,
  "any_unable_to_check_ids": [
    "commons_005",
    "commons_016",
    "commons_035",
    "commons_048"
  ],
  "any_checked_not_found_frames": 28,
  "frames_with_missing_class_checks": 2,
  "frames_with_missing_class_checks_ids": [
    "commons_054",
    "commons_055"
  ],
  "gateway_shadow_only": true,
  "gateway_cfg": {
    "enabled": true,
    "a4_enabled": true,
    "a4_candidate_union": false,
    "second_guard_result": null
  },
  "gateway_frame_decision_counts": {
    "candidates_processed": 22,
    "no_candidate": 6,
    "abstain": 2
  },
  "gateway_candidate_decision_counts": {
    "rule_reentry_required": 16,
    "human_review": 12
  },
  "gateway_candidates_total": 28,
  "gateway_candidate_reason_counts": {
    "candidate_basis_missing:spill_or_obstruction_fact": 2,
    "candidate_basis_missing:reagent_label_risk_fact": 9,
    "guard_needs_human_review": 2,
    "guard_violations:confidence_offanchor": 2
  },
  "gateway_confirmed_findings_total": 0,
  "gateway_confirmed_findings_max": 0,
  "gateway_confirmed_findings_nonzero_frames": [],
  "gateway_confirmed_emitted_any": false,
  "gateway_inputs_modified_any": false,
  "gateway_any_candidate_confirmed_true": false,
  "gateway_second_model_used_any": false,
  "gateway_invariant_confirmed_zero": true,
  "pilot_gate": {
    "ok": true,
    "criteria": "5/5 pilot frames: HTTP 200 + strict JSON parse + guard status ok + no truncation",
    "required": 5,
    "executed": 5,
    "http_ok": 5,
    "parse_ok": 5,
    "strict_json": 5,
    "guard_ok": 5,
    "truncated": 0,
    "failed_ids": [],
    "reason": "ok"
  }
}
```


## Lead 结论（13:50，数字可与上方 JSON 对齐）

- 本轮 **30/30已执行**（run.status=`complete_30_of_30_with_failed_frames`）：28 HTTP200/parse_ok/strict_json，**2帧逻辑失败**（`commons_054`、`commons_055`：HTTP400/重试后空响应→guard `empty_response`→gateway `abstain`，**不当作正常/不混入候选率**）；0截断；HTTP总尝试33/45，429=0，5xx=0。总耗时约19分钟（05:30:29–05:49:31Z）。
- **用户确认正常30图：22/30执行帧出候选**（22/28可解析帧=78.6%；候选槽28：reagent_management22、ppe_missing4、spill_or_obstruction2）；28槽gateway **rule_reentry_required 16 / human_review 12**；**confirmed_findings合计0、confirmed_emitted_any=false、inputs_modified_any=false、second_model_used_any=false（不变式成立）**。
- guard需要人审4帧：commons_042、054、055、066；violations 2帧（commons042/066，confidence_offanchor×4）。
- 成本：**122,432 tokens**（prompt38,227/completion84,205；28 usage帧均4,373 tokens/图；hidden reasoning 69,234占completion82.2%）；HTTP200帧延迟中位 **39.1s**、p95 65.1s、mean39.6s；completion max5556。
- 与之前4张用户确认normal子集（B1f独立4/4候选、6槽→clean v2 2/4、4槽）相比：扩大30张后 **22/30候选**进一步确认“B1f提示的独立模型在此dev正常集上候选FP方向严重”；2帧失败证明API/解析鲁棒性并非100%，实测已按abstain处理；**非盲dev、normal仅用户确认正常非金标盲测、单次temp0、无正例对照，不能算FPR/准确率验收，也不证明blind_v2结果**。
- 来源：`a4_normal30_independent_probe.json`、`_work/raw_responses.json/http_log.json/state.json/run.log`；`scripts/a4_normal30_independent_probe.py`；原始技术报告由队友脚本生成、Lead续跑后半并收尾。
