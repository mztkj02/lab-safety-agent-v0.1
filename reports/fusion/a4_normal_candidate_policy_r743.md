# A4 normal30 正常 FP 候选语义诊断与离线门控回放（r743，零 API，post-hoc dev）

- generated_at: `2026-12-19T11:04:33Z`｜task-72｜schema `a4-normal-candidate-policy-r743.v1`
- 输入：A4 normal30 独立视觉 raw（30 执行→28 HTTP200 有效，`commons_054/055` HTTP400 跳过）＋ A4 independent dev8 raw（4 来源正例 + 4 正常，同模型/同 prompt）＋ GLM dev shadow raw（8 帧，prior shadow，不同模型，仅敏感性参考）
- 回放：`facts_v2_guard.guard_facts_response` → `fact_candidate_gateway.gate_fact_candidates(cfg={'enabled': True})` → `abstention_confidence_gate.apply_confidence_and_abstention(min_candidate_confidence=0.7)`；**全部离线零 API**，不写默认/数据/blind，不 commit。
- **口径红旗**：非盲 dev、post-hoc、n 极小（normal30=28 有效帧；正例参考各只有 4 帧；正例是来源参考标签、非用户确认/非金标；dev 参考只作方向）；**不是验收、不是 FPR 数字、不是召回率**。

## 0. 一句话结论

- **置信阈值门（A/B/E）基本无效或伤正例**：normal30 的 28 个候选槽中 **27/28 的 max_confidence ≥0.7**，22 个候选帧每帧都有 ≥1 个高置信候选；0.5–0.7 阈值 normal30 候选帧 **22→22 不变**；0.8/0.9 虽把 normal30 压到 12/11 帧，但 A4 正例帧 4→1、shadow 正例 3→1，**不可接受**。
- **最佳保守门（推荐仅进入下一轮预注册 shadow 测试）**：`reagent_management` 需绑定对象至少有一个被记录的 label 状态（label 非空，即 illegible/readable/absent）`F_reagent_label_nonempty` → normal30 **候选帧 22/28→14/28（−8；50.0% 有效帧仍候选）**，**候选槽 28→19（−9）**；A4 正例 **4/4 帧、7/7 槽、ref-hit 3/4 均不变**；GLM shadow 正例 **3/4→3/4 候选帧（ehs_044 原本就 0 候选）、3/3 槽、ref-hit 1/4 不变**；dev 正常 A4 4→2 帧、shadow 4→1 帧。
- **保守门 + 每帧至多 1 候选（C_cap1）**：normal30 **14 帧 / 14 槽**（槽 28→14）；正例 A4 4/4 帧（7→4 槽，ref-hit 3/4）、shadow 3/4 帧（3→3 槽，ref-hit 1/4）均不变。
- **更软的证据词门 `F_reagent_cue`**（证据含 标签/标贴/字迹/字样/文字）：normal30 **22→15 帧（−7）、28→20 槽（−8）**；正例双参考全部保留（候选帧与 ref-hit 不变）。
- **纯槽压缩 `C_cap1`**：normal30 候选帧 22 不变、**槽 28→22（−6）**；A4 正例槽 7→4、帧 4/4 与 ref-hit 3/4 不变；shadow 不受影响。
- **最强但不可直接部署的压力测试门** `F_reagent_label_observed+F_ppe_cue`：normal30 **22→10 帧（−12）、28→12 槽（−16）**；双正例参考候选帧/ref-hit 均不变；但它丢弃 `label=absent` 的 reagent 候选（未标注试剂瓶真阳未覆盖）与缺少明确“未戴/未穿”证据的 ppe 候选（正例集中 **0 个 ppe 正例**，召回未验证）；只能作为下一轮假设。
- **被否决**：`A_max_conf>=0.8/0.9`、`E_frame_any_conf>=0.8/0.9`（杀正例）；`F_reagent_illegible`（杀 shadow ehs_003 全部 readable 的唯一候选 → 2/4 帧、ref-hit 0）；`F_reagent_not_liq`（杀 shadow 全部 3 个候选正例 → 0/4）；`F_drop_spill`/`F_only_reagent`（杀 ehs_044 的 spill 参考命中）。
- 注：normal30 的 22 个候选帧 **全部**含 `reagent_management`；因此唯一能实质降低 normal30 候选帧的语义门必须作用于 reagent_management；对 ppe/spill 的操作在这个 normal30 上只减槽不丢帧。
- **gateway reason 信号**：现有 gateway 已把 9/22 normal30 reagent 槽标为 `candidate_basis_missing:reagent_label_risk_fact`（与 R1 抑制的 9 个 reagent 槽完全重合），但 gateway 只路由 human_review、不删候选；把该 reason 直接当硬门（`G_reagent_basis_missing`）可把 normal30 压到 14 帧，却会误杀 shadow ehs_003（readable）→ shadow ref-hit 0/4，不稳健；R1 保留 readable 作为 label 依据，避开这一误杀。`G_guard_needs_human`（丢 guard 人审候选）双参考 PASS 但 normal 只 22→20 帧/26 槽。

## 1. 输入、回放与交叉核验

| 档案 | 路径（相对项目） | bytes | sha256 |
| --- | --- | ---: | --- |
| normal30_raw | `reports/fusion/a4_normal30_independent_probe_work/raw_responses.json` | 384808 | `d1e1ddca065531b4…` |
| normal30_gate_replay | `reports/fusion/a4_normal30_gate_replay.json` | 56171 | `cbdec5c357c521f7…` |
| dev_a4_raw | `reports/fusion/a4_independent_vision_dev_probe_work/raw_responses.json` | 106476 | `afdeb72ef5fbb612…` |
| dev_a4_report | `reports/fusion/a4_independent_vision_dev_probe.json` | 207565 | `493779f4fd2c3874…` |
| dev_shadow_raw | `reports/fusion/dev_prompt_guard_shadow_work/raw_responses.json` | 25792 | `dfe2bc02a87287a9…` |
| dev_shadow_report | `reports/fusion/dev_prompt_guard_shadow.json` | 26706 | `a1f648e3d423b765…` |

- 交叉核验 normal30 replay：`all_count_crosschecks_match=True`；28 行逐行对比 `before_slots/after_slots/gateway_decision/after_frame_decision` mismatch = **0**；重算 before_slots=28、after_slots=28、候选帧=22、after frame decisions={'rule_reentry_required': 11, 'human_review_required': 11, 'no_candidate': 5, 'no_candidate_with_abstention': 1}，与存档 summary 一致。
- 交叉核验 A4 dev report：候选 risk_type 集合逐帧相等 **8/8**；positive_hit_reference 重算 3 vs 存档 3；normal_candidate_frames 重算 4 vs 存档 4；`all_match=True`。
- 交叉核验 GLM shadow report：normal with_candidates 重算 4 vs 存档 4；normal candidates total 重算 4 vs 存档 4；positive hit_ref 重算 1 vs 存档 1；`all_match=True`。
- 存档 `a4_normal30_gate_replay.md` 里值得注意的 `after_slots=28 / after frame candidate 22` 与本次重算一致：现有置信门只把 1 个低置信槽从 rule_reentry 升级到 human_review，不删候选。

### 1.1 数据集与参考标签（正例参考非金标）

| tag | 说明 | 总帧 | 候选帧 before | 候选槽 before | ref-hit 帧 before |
| --- | --- | ---: | ---: | ---: | ---: |
| normal30 | A4 normal30 (Command Code DeepSeek V4.1 Flash, B1f prompt; user-confirmed normal, non-blind dev) | 28 | 22 | 28 | 0 |
| pos-A4(prior) | dev positives / A4 independent (Command Code DeepSeek V4.1 Flash; 4 ehs_* source-reference positives, same prompt/model as normal30) | 4 | 4 | 7 | 3 |
| pos-shadow(GLM) | dev positives / GLM shadow (GLM-4V-Flash B1f; 4 ehs_* source-reference positives; prior shadow, different model; sensitivity only) | 4 | 3 | 3 | 1 |
| dev-norm-A4 | dev normals / A4 independent (commons_006/016/021/042; separate run, same model/prompt; overlapping images with normal30) | 4 | 4 | 6 | 0 |
| dev-norm-shadow | dev normals / GLM shadow (commons_006/016/021/042; prior shadow run, different model; overlapping images with normal30) | 4 | 4 | 4 | 0 |

- **normal30**：用户最终判定 30 张全为正常（normal30_secondopinion_labels.csv，非盲 dev）；有效 28 帧（`commons_054/055` HTTP400 失败跳过）。候选帧率口径统一为 **/28 有效帧**（正文若写 /30 需另注：22/30=73.3% 执行帧）。
- **正例参考（4 帧，来源标签、非用户确认/非金标）**：`ehs_003_nefu_20240914_p03_004`→['reagent_management']；`ehs_028_nefu_20250929_p03_003`→['flammable_near_heat']；`ehs_014_nefu_20240914_p04_018`→['food_or_drink']；`ehs_044_bucea_2025_p06_022`→['spill_or_obstruction']。
- **ref-hit** 定义：存活候选里至少有一个 `risk_type` ∈ 该帧来源参考 risk_type 集合。A4 prior before=3/4（ehs_028 只出 reagent，参考是 flammable_near_heat → 不算 hit）；GLM shadow before=1/4（仅 ehs_003 命中；ehs_044 参考 spill 但 shadow 无候选）。
- dev 正常 4 帧（commons_006/016/021/042）与 normal30 图像重叠但是**另一次模型运行**，仅辅助看方向，不是独立测试集。

## 2. 候选特征分布（槽级）

### 2.1 risk_type / 置信度 / label 状态

| tag | 槽 | risk_type | max_conf 分布(槽) | max_conf min/med/max | ≥0.7 | ≥0.8 | ≥0.9 | labels（绑定对象） |
| --- | ---: | --- | --- | --- | ---: | ---: | ---: | --- |
| normal30 | 28 | reagent_management:22, ppe_missing:4, spill_or_obstruction:2 | 0.5:1, 0.7:15, 0.8:1, 0.9:11 | 0.5/0.7/0.9 | 27 | 12 | 11 | illegible:16, absent:11, readable:2, blank:54 |
| pos-A4(prior) | 7 | reagent_management:3, spill_or_obstruction:3, food_or_drink:1 | 0.5:3, 0.7:3, 0.9:1 | 0.5/0.7/0.9 | 4 | 1 | 1 | illegible:16, readable:1, blank:2 |
| pos-shadow(GLM) | 3 | reagent_management:3 | 0.7:2, 0.9:1 | 0.7/0.7/0.9 | 3 | 1 | 1 | readable:6, illegible:4 |
| dev-norm-A4 | 6 | reagent_management:4, ppe_missing:1, spill_or_obstruction:1 | 0.5:1, 0.7:2, 0.9:3 | 0.5/0.8/0.9 | 5 | 3 | 3 | illegible:2, blank:23 |
| dev-norm-shadow | 4 | reagent_management:4 | 0.9:4 | 0.9/0.9/0.9 | 4 | 4 | 4 | absent:3, illegible:1, blank:10 |

### 2.2 label 依据 / flags / 多候选帧

| tag | 槽 | label 非空槽 | illegible 槽 | absent 槽 | readable 槽 | 证据 label cue 槽 | 严格 cue 槽 | liq 槽 | comb 槽 | 多候选帧数（帧→槽数） | after 决策槽 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| normal30 | 28 | 13 | 9 | 5 | 1 | 14 | 13 | 13 | 2 | 2:2, 3:2 | rule_reentry_required:15, human_review:13 |
| pos-A4(prior) | 7 | 5 | 5 | 0 | 1 | 5 | 5 | 0 | 1 | 2:1, 3:1 | human_review:5, rule_reentry_required:2 |
| pos-shadow(GLM) | 3 | 3 | 2 | 0 | 1 | 3 | 3 | 3 | 0 | 0 | rule_reentry_required:2, human_review:1 |
| dev-norm-A4 | 6 | 2 | 2 | 0 | 0 | 2 | 2 | 3 | 1 | 2:2 | human_review:5, rule_reentry_required:1 |
| dev-norm-shadow | 4 | 1 | 1 | 1 | 0 | 1 | 1 | 3 | 0 | 0 | human_review:4 |

- normal30 候选槽：`reagent_management` 22 + `ppe_missing` 4 + `spill_or_obstruction` 2 = 28；绑定对象类别：container 38、glassware 34、equipment 4、person 4、paper_textile 2、furniture 1（槽级按绑定对象计；详见 JSON `feature_distributions`）。
- **关键对比**：normal30 reagent 槽 22 个中：**9 槽含 illegible**（005/011/035/044/045/046/049/051/067）；**5 槽含 absent**（006/031/042/064 仅 absent，046 同时含 illegible）；**9 槽全 blank**（016/021/037/047/061/066/068/069/071）；label 非空槽 13/22（illegible 9 + 仅 absent 4）。证据含 label cue 的槽 14/22（严格 cue 13/22，差在 068 的“字样”）。A4 prior 正例 reagent 3 槽全部含 illegible/readable 且证据含 cue；shadow 正例 3 槽全部 label 非空且 cue（其中 ehs_003 全 readable + liq）。**confidence 几乎不可分**：normal30 槽 max_conf=0.7 有 15 个、0.9 有 11 个、0.8 有 1 个、0.5 有 1 个；正例 A4 槽 0.5/0.7/0.9 都有。
- normal30 的 4 个 ppe 候选槽证据：006「中央女生穿白大褂持试管」、016「一人坐于后方桌前」、011「右侧边缘可见人员躯干与裙装」、035「蓝衣人员未戴手套护目镜」；只有 035 含明确“未戴…手套/护目镜”缺失词。**正例参考里 0 个 ppe 正例**，任何 ppe 门都无法在本 dev 上验证召回。
- **gateway decision reasons 特征（重要）**：normal30 28 槽中 **12 槽** 带任意 gateway `reasons`：`candidate_basis_missing:reagent_label_risk_fact` 9（016/021/037/047/061/066/068/069/071，**恰好等于 R1 抑制的 9 个 reagent 槽**）、`candidate_basis_missing:spill_or_obstruction_fact` 2（016/011 的 spill）、`guard_needs_human_review` 2（042/066，066 已在 9 槽内）、`guard_violations:confidence_offanchor` 2（042/066）；其余 16 槽 gateway reasons 为空（其中 011 reagent 0.5 的 after 新增 `candidate_supported_only_by_low_confidence` 1 槽）。正例 A4 7 槽中仅 2 个 spill 槽带 spill basis_missing（ehs_014/ehs_044），3 个低置信槽 after 新增 low-confidence reason；shadow 正例 3 槽中 ehs_003（全 readable）带 reagent basis_missing 1 槽。gateway 语义依据见 `src/fact_candidate_gateway.py::_semantic_basis_reasons`（reagent 的 risk_labels={absent, illegible, back_or_occluded}）；现有 gateway 只把 basis_missing 候选路由到 human_review、不抑制，硬过滤该 reason 的 gate 回放见 §4.3。
- normal30 的 `after` 决策槽：rule_reentry_required 15、human_review 13（before 16/12）；`after` 新增 reason 仅 011 reagent 的 `candidate_supported_only_by_low_confidence`（rule→human）。逐槽决策/original decision/gateway reason 见 JSON `candidate_roster`。

### 2.3 normal30 候选帧逐帧 brief（22 帧；完整证据文本见 JSON `candidate_roster`）

| sample | after frame decision | candidates（risk_type; max_conf; bound labels; label cue; liq） |
| --- | --- | --- |
| `commons_006` | rule_reentry_required | ppe_missing(c=0.9; lab=[∅:1]; cue=N; liq=N)；reagent_management(c=0.7; lab=[absent:5]; cue=Y; liq=Y) |
| `commons_016` | human_review_required | ppe_missing(c=0.7; lab=[∅:1]; cue=N; liq=N)；reagent_management(c=0.7; lab=[∅:1]; cue=N; liq=N)；spill_or_obstruction(c=0.7; lab=[∅:1]; cue=N; liq=N) |
| `commons_021` | human_review_required | reagent_management(c=0.9; lab=[∅:5]; cue=N; liq=Y) |
| `commons_042` | human_review_required | reagent_management(c=0.8; lab=[absent:3, ∅:5]; cue=Y; liq=Y) |
| `commons_005` | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:4]; cue=Y; liq=N) |
| `commons_011` | human_review_required | ppe_missing(c=0.7; lab=[∅:1]; cue=N; liq=N)；reagent_management(c=0.5; lab=[illegible:2, ∅:1]; cue=Y; liq=N)；spill_or_obstruction(c=0.9; lab=[∅:2]; cue=N; liq=N) |
| `commons_031` | rule_reentry_required | reagent_management(c=0.7; lab=[absent:1]; cue=Y; liq=N) |
| `commons_035` | rule_reentry_required | ppe_missing(c=0.9; lab=[∅:1]; cue=N; liq=N)；reagent_management(c=0.7; lab=[illegible:4, ∅:1]; cue=Y; liq=Y) |
| `commons_037` | human_review_required | reagent_management(c=0.9; lab=[∅:6]; cue=N; liq=N) |
| `commons_044` | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:1, ∅:2]; cue=Y; liq=Y) |
| `commons_045` | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:1, ∅:1]; cue=Y; liq=N) |
| `commons_046` | rule_reentry_required | reagent_management(c=0.7; lab=[absent:1, illegible:1, ∅:1]; cue=Y; liq=Y) |
| `commons_047` | human_review_required | reagent_management(c=0.7; lab=[∅:2]; cue=N; liq=Y) |
| `commons_049` | rule_reentry_required | reagent_management(c=0.7; lab=[readable:2, illegible:1]; cue=Y; liq=Y) |
| `commons_051` | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:1, ∅:1]; cue=Y; liq=Y) |
| `commons_061` | human_review_required | reagent_management(c=0.9; lab=[∅:9]; cue=N; liq=Y) |
| `commons_064` | rule_reentry_required | reagent_management(c=0.9; lab=[absent:1]; cue=Y; liq=N) |
| `commons_066` | human_review_required | reagent_management(c=0.9; lab=[∅:6]; cue=N; liq=Y) |
| `commons_067` | rule_reentry_required | reagent_management(c=0.9; lab=[illegible:1]; cue=Y; liq=Y) |
| `commons_068` | human_review_required | reagent_management(c=0.9; lab=[∅:2]; cue=Y; liq=N) |
| `commons_069` | human_review_required | reagent_management(c=0.7; lab=[∅:2]; cue=N; liq=Y) |
| `commons_071` | human_review_required | reagent_management(c=0.9; lab=[∅:2]; cue=N; liq=N) |

### 2.4 正例候选槽 brief（A4 prior / GLM shadow）

| tag | sample | 参考 risk_type | after decision | candidate brief |
| --- | --- | --- | --- | --- |
| pos-A4(prior) | `ehs_003_nefu_20240914_p03_004` | ['reagent_management'] | rule_reentry_required | reagent_management(c=0.9; lab=[illegible:10, readable:1]; cue=Y; liq=N) |
| pos-A4(prior) | `ehs_003_nefu_20240914_p03_004` | ['reagent_management'] | human_review | spill_or_obstruction(c=0.5; lab=[∅:1]; cue=N; liq=N) |
| pos-A4(prior) | `ehs_028_nefu_20250929_p03_003` | ['flammable_near_heat'] | human_review | reagent_management(c=0.5; lab=[illegible:1]; cue=Y; liq=N) |
| pos-A4(prior) | `ehs_014_nefu_20240914_p04_018` | ['food_or_drink'] | human_review | reagent_management(c=0.5; lab=[illegible:1]; cue=Y; liq=N) |
| pos-A4(prior) | `ehs_014_nefu_20240914_p04_018` | ['food_or_drink'] | rule_reentry_required | food_or_drink(c=0.7; lab=[illegible:1]; cue=Y; liq=N) |
| pos-A4(prior) | `ehs_014_nefu_20240914_p04_018` | ['food_or_drink'] | human_review | spill_or_obstruction(c=0.7; lab=[∅:1]; cue=N; liq=N) |
| pos-A4(prior) | `ehs_044_bucea_2025_p06_022` | ['spill_or_obstruction'] | human_review | spill_or_obstruction(c=0.7; lab=[illegible:3]; cue=Y; liq=N) |
| pos-shadow(GLM) | `ehs_003_nefu_20240914_p03_004` | ['reagent_management'] | human_review | reagent_management(c=0.9; lab=[readable:6]; cue=Y; liq=Y) |
| pos-shadow(GLM) | `ehs_028_nefu_20250929_p03_003` | ['flammable_near_heat'] | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:2]; cue=Y; liq=Y) |
| pos-shadow(GLM) | `ehs_014_nefu_20240914_p04_018` | ['food_or_drink'] | rule_reentry_required | reagent_management(c=0.7; lab=[illegible:2]; cue=Y; liq=Y) |

## 3. 门控定义（原子）

| 原子 | 含义 |
| --- | --- |
| `A_t` | slot 级：保留 `max_confidence >= t` 的候选（所有 risk_type） |
| `B_reagent_t` | slot 级：`reagent_management` 仅当 `max_confidence >= t` 才保留；其他 risk_type 不受影响 |
| `C_cap1` | frame 级：每帧只保留 `max_confidence` 最高的 1 个候选（并列保留原 gateway 顺序靠前者） |
| `D_existing` | identity 基线：现有 guard/gateway + confidence/abstention（只升级低置信候选，不删候选） |
| `D_drop_low07` | slot 级：丢弃 `max_confidence < 0.7` 候选（把现有“升级”改成“丢弃”的对照） |
| `E_frame_t` | frame 级：若帧内没有任何候选 `max_confidence >= t`，丢弃整帧候选 |
| `F_ppe_cue` | `ppe_missing` 仅当绑定对象证据同时含“未戴/没戴/未穿/缺少/未配备…”缺失词 AND “手套/护目镜/口罩/防护/白大褂…”物品词 |
| `F_reagent_cue` | `reagent_management` 仅当绑定对象证据含 label 词（标签/标贴/字迹/字样/文字） |
| `F_reagent_cue_strict` | 上者严格版（标签/标贴/字迹） |
| `F_reagent_label_nonempty` | `reagent_management` 仅当 ≥1 绑定对象 `label != ''`（illegible/readable/absent 任一被记录）；**R1 推荐** |
| `F_reagent_label_observed` | `reagent_management` 仅当 ≥1 绑定对象 `label ∈ {illegible, readable}`（丢弃 absent 与 blank） |
| `F_reagent_illegible` | `reagent_management` 仅当 ≥1 绑定对象 `label == illegible` |
| `F_reagent_illegible_or_absent` | `reagent_management` 仅当 ≥1 绑定对象 `label ∈ {illegible, absent}` |
| `F_reagent_container_label_nonempty / _observed` | 同 label_nonempty / label_observed，但限定绑定对象 category ∈ {container, glassware} |
| `F_reagent_cat_container` | `reagent_management` 仅当 ≥1 绑定对象 category ∈ {container, glassware} |
| `F_reagent_not_liq` | `reagent_management` 若任一绑定对象带 liq flag 则丢 |
| `F_drop_ppe / F_drop_spill / F_only_reagent` | 按 risk_type 整体丢弃：只丢 ppe / 只丢 spill / 只保留 reagent |
| `G_reagent_basis_missing` | `reagent_management` 若 gateway reasons 含 `candidate_basis_missing:reagent_label_risk_fact` 则丢（现有 gateway 语义依据：绑定对象无 label ∈ {absent, illegible, back_or_occluded}） |
| `G_any_basis_missing` | 任一候选若 gateway reasons 含任意 `candidate_basis_missing:*` 则丢（reagent + spill 等） |
| `G_guard_needs_human` | 任一候选若 gateway reasons 含 `guard_needs_human_review` 则丢 |
| `G_reagent_basis_or_guard_human` | G_reagent_basis_missing ∪ G_guard_needs_human |

- 组合：`atom+C_cap1` = 先按 atom 过滤再每帧留最高分 1 个；`atom+F_ppe_cue` = 同时应用两个 slot 门。全部 51 个 gate 的原子展开见 JSON `gates[].steps`。

## 4. 离线回放结果（核心表）

**表注**：before 基准 — normal30：候选帧 **22/28**、槽 **28**；Pos-A4：候选帧 **4/4**、槽 **7/7**、ref-hit **3/4**；Pos-shadow：候选帧 **3/4**（ehs_044 无候选）、槽 **3**、ref-hit **1/4**。`pos guard`=PASS 定义：Pos-A4 候选帧与 ref-hit 均不低于 before，且 Pos-shadow 候选帧与 ref-hit 均不低于 before。**PASS 只表示“在这 4+4 张 dev 正例上没有掉候选/掉参考命中”，不等于召回或验收。**

### 4.1 A–E 置信/帧/槽/风险类型门（Lead 指定家族）

| gate | normal30 候选帧 after (Δ) | normal30 槽 after (Δ) | Pos-A4 帧 /4 | Pos-A4 槽 /7 | Pos-A4 ref-hit /4 | Pos-sh 帧 /4 | Pos-sh 槽 /3 | Pos-sh ref-hit /4 | pos guard |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `A_max_conf>=0.5` | 22/28 (+0) | 28/28 (+0) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `A_max_conf>=0.6` | 22/28 (+0) | 27/28 (-1) | 3/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `A_max_conf>=0.7` | 22/28 (+0) | 27/28 (-1) | 3/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `A_max_conf>=0.8` | 12/28 (-10) | 12/28 (-16) | 1/4 | 1/7 | 1/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `A_max_conf>=0.9` | 11/28 (-11) | 11/28 (-17) | 1/4 | 1/7 | 1/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `B_reagent_max_conf>=0.5` | 22/28 (+0) | 28/28 (+0) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `B_reagent_max_conf>=0.6` | 22/28 (+0) | 27/28 (-1) | 3/4 | 5/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `B_reagent_max_conf>=0.7` | 22/28 (+0) | 27/28 (-1) | 3/4 | 5/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `B_reagent_max_conf>=0.8` | 13/28 (-9) | 15/28 (-13) | 3/4 | 5/7 | 3/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `B_reagent_max_conf>=0.9` | 12/28 (-10) | 14/28 (-14) | 3/4 | 5/7 | 3/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `E_frame_any_conf>=0.5` | 22/28 (+0) | 28/28 (+0) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `E_frame_any_conf>=0.6` | 22/28 (+0) | 28/28 (+0) | 3/4 | 6/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `E_frame_any_conf>=0.7` | 22/28 (+0) | 28/28 (+0) | 3/4 | 6/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `E_frame_any_conf>=0.8` | 12/28 (-10) | 16/28 (-12) | 1/4 | 2/7 | 1/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `E_frame_any_conf>=0.9` | 11/28 (-11) | 15/28 (-13) | 1/4 | 2/7 | 1/4 | 1/4 | 1/3 | 1/4 | FAIL |
| `C_cap1` | 22/28 (+0) | 22/28 (-6) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `D_existing` | 22/28 (+0) | 28/28 (+0) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `D_drop_low07` | 22/28 (+0) | 27/28 (-1) | 3/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `F_drop_ppe` | 22/28 (+0) | 24/28 (-4) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_drop_spill` | 22/28 (+0) | 26/28 (-2) | 3/4 | 4/7 | 2/4 | 3/4 | 3/3 | 1/4 | FAIL |
| `F_only_reagent` | 22/28 (+0) | 22/28 (-6) | 3/4 | 3/7 | 1/4 | 3/4 | 3/3 | 1/4 | FAIL |

- **A 阈值**：`0.5/0.6/0.7` normal30 候选帧 22→22（0 减帧），仅 0.6/0.7 减 1 槽（011 reagent 0.5 被丢，但 011 仍由 ppe 0.7、spill 0.9 保住帧）；0.8 → 12 帧/12 槽但 Pos-A4 4→1、ref-hit 3→1，Pos-shadow 3→1。0.9 → normal 11 帧但同样杀正例。**不可用**。
- **B reagent 专用阈值**：0.5 无效；0.6/0.7 仅 normal 槽 28→27、帧 22 不变且 Pos-A4 掉 ehs_028 帧（4→3）、槽 7→5（仅 reagent 槽被丢，spill 0.5 保留）；0.8 → normal 22→13 帧，Pos-A4 仍 3/4 & ref-hit 3/4（因 ehs_028 的 reagent 0.5 本就不是参考命中），**但 Pos-shadow 只剩 1/4 帧**（ehs_028 0.7 & ehs_014 0.7 被丢；ehs_044 本来无候选）→ 模型敏感、不可靠；0.9 → normal 12 帧，shadow 1/4。
- **E 帧级高置信要求**：0.5–0.7 normal 无变化（22 帧全有 ≥0.7 候选）；0.8/0.9 normal 12/11 帧但 Pos-A4 4→1、Pos-shadow 3→1。**不可用**。
- **C_cap1**：normal 槽 28→22（−6）、帧 22 不变；Pos-A4 槽 7→4、帧 4/4、ref-hit 3/4 不变；shadow 3/4 帧/3 槽/ref-hit 1 不变；dev 正常 A4 4 帧 6→4 槽、shadow 不变。**只省槽不降帧，可安全叠加**（在这一小样本上）。
- **D_existing / D_drop_low07**：现有 gate 不删候选（slot 28/28）；把 <0.7 直接丢弃只减 1 个 normal 槽（011 reagent）且丢 ehs_028 唯一正例帧（4→3），与 A_0.7 等价。
- **按 risk_type 整体丢**：`drop_ppe` normal 槽 −4 但帧 0 降（4 个 ppe 帧都有 reagent/其他候选）；`drop_spill` 帧 0 降但杀 ehs_044 唯一候选（Pos-A4 4→3、ref-hit 3→2）；`only_reagent` normal 槽 −6 帧 0 降但 Pos-A4 4→3、ref-hit 3→1（ehs_014 的 food_or_drink 参考命中也被丢）。因此都不能单独用。

### 4.2 语义/label-basis 门 F_* 与组合

| gate | normal30 候选帧 after (Δ) | normal30 槽 after (Δ) | Pos-A4 帧 /4 | Pos-A4 槽 /7 | Pos-A4 ref-hit /4 | Pos-sh 帧 /4 | Pos-sh 槽 /3 | Pos-sh ref-hit /4 | pos guard |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `F_ppe_cue` | 22/28 (+0) | 25/28 (-3) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue` | 15/28 (-7) | 20/28 (-8) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue_strict` | 14/28 (-8) | 19/28 (-9) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_nonempty` | 14/28 (-8) | 19/28 (-9) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_observed` | 11/28 (-11) | 15/28 (-13) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_illegible` | 11/28 (-11) | 15/28 (-13) | 4/4 | 7/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `F_reagent_illegible_or_absent` | 14/28 (-8) | 19/28 (-9) | 4/4 | 7/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `F_reagent_container_label_nonempty` | 14/28 (-8) | 19/28 (-9) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_container_observed` | 11/28 (-11) | 15/28 (-13) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cat_container` | 22/28 (+0) | 27/28 (-1) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_not_liq` | 11/28 (-11) | 15/28 (-13) | 4/4 | 7/7 | 3/4 | 0/4 | 0/3 | 0/4 | FAIL |
| `F_reagent_cue+C_cap1` | 15/28 (-7) | 15/28 (-13) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue+F_ppe_cue` | 15/28 (-7) | 17/28 (-11) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue+F_ppe_cue+C_cap1` | 15/28 (-7) | 15/28 (-13) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue_strict+C_cap1` | 14/28 (-8) | 14/28 (-14) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue_strict+F_ppe_cue` | 14/28 (-8) | 16/28 (-12) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_cue_strict+F_ppe_cue+C_cap1` | 14/28 (-8) | 14/28 (-14) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_nonempty+C_cap1` | 14/28 (-8) | 14/28 (-14) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_nonempty+F_ppe_cue` | 14/28 (-8) | 16/28 (-12) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_nonempty+F_ppe_cue+C_cap1` | 14/28 (-8) | 14/28 (-14) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_observed+C_cap1` | 11/28 (-11) | 11/28 (-17) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_observed+F_ppe_cue` | 10/28 (-12) | 12/28 (-16) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_label_observed+F_ppe_cue+C_cap1` | 10/28 (-12) | 10/28 (-18) | 4/4 | 4/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `F_reagent_illegible+C_cap1` | 11/28 (-11) | 11/28 (-17) | 4/4 | 4/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `F_reagent_illegible+F_ppe_cue` | 10/28 (-12) | 12/28 (-16) | 4/4 | 7/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `F_reagent_illegible+F_ppe_cue+C_cap1` | 10/28 (-12) | 10/28 (-18) | 4/4 | 4/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |

- **label-basis 三档**（只作用 `reagent_management`，其他 risk_type 原样保留）：`F_reagent_cue`（15 帧/20 槽）→ `F_reagent_cue_strict` 与 `F_reagent_label_nonempty`（均 14 帧/19 槽）→ `F_reagent_label_observed`（11 帧/15 槽）→ `F_reagent_illegible`（11 帧/15 槽，但 shadow 掉 ehs_003，双参考不通过）。
- `F_reagent_label_nonempty` 丢弃的 8 个 normal30 帧：`commons_021/037/047/061/066/068/069/071`（全部绑定对象 label=blank；另 016 的 reagent 槽被丢但帧由 ppe/spill 保住）；存活 14 帧：`commons_006/016/005/011/031/035/042/044/045/046/049/051/064/067`。
- `F_reagent_cue` 额外保留 `commons_068`（证据“印300ml字样”含“字样”），故 15 帧。`F_reagent_label_observed` 在非空基础上又砍掉 absent-only 的 006/031/042/064（006 由 ppe 保住，其余 3 帧整帧丢失），normal 22→11。
- `F_reagent_illegible`：normal 帧 11/28；Pos-A4 仍 4/4 ref3（ehs_003/028/014 都含 illegible），但 **shadow ehs_003 全 readable → 唯一候选被丢 → shadow 2/4 帧、ref-hit 0/4** → 双参考不通过。
- `F_reagent_not_liq`：normal 22→11，但 **shadow 3 个候选正例全部带 liq flag → 0/4**；A4 prior 正例恰好无 liq flag → 特征本身受模型/prompt 影响大 → 不可用。
- `F_ppe_cue`：normal 槽 28→25（只留 035；006 的“穿白大褂”无缺失词、016/011 无缺失词被丢），帧 22 不变；正例不受影响（无 ppe 正例）；因 0 ppe 正例，召回未验证。
- `F_reagent_cat_container`：normal 只丢 016 reagent（furniture 绑定），帧不变（016 仍有 ppe/spill）；几乎无收益。
- 组合看：`F_reagent_label_observed+F_ppe_cue`（10 帧/12 槽）与 +`C_cap1`（10 帧/10 槽）是“双参考不杀正例”下 normal30 降幅最大的；但它砍 absent 与 ppe 缺证据槽，正例覆盖盲区大，只能 stress test。

### 4.3 gateway reason 门回放（现有语义依据信号）

| gate | normal30 候选帧 after (Δ) | normal30 槽 after (Δ) | Pos-A4 帧 /4 | Pos-A4 槽 /7 | Pos-A4 ref-hit /4 | Pos-sh 帧 /4 | Pos-sh 槽 /3 | Pos-sh ref-hit /4 | pos guard |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `G_reagent_basis_missing` | 14/28 (-8) | 19/28 (-9) | 4/4 | 7/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `G_any_basis_missing` | 14/28 (-8) | 17/28 (-11) | 3/4 | 5/7 | 2/4 | 2/4 | 2/3 | 0/4 | FAIL |
| `G_guard_needs_human` | 20/28 (-2) | 26/28 (-2) | 4/4 | 7/7 | 3/4 | 3/4 | 3/3 | 1/4 | PASS |
| `G_reagent_basis_or_guard_human` | 13/28 (-9) | 18/28 (-10) | 4/4 | 7/7 | 3/4 | 2/4 | 2/3 | 0/4 | FAIL |

- **现有 gateway 已经标出 9/22 normal30 reagent 槽** `candidate_basis_missing:reagent_label_risk_fact`（源：`_semantic_basis_reasons` 要求绑定对象 label ∈ {absent, illegible, back_or_occluded}）。这 9 槽与 R1 `F_reagent_label_nonempty` 抑制的 9 个 reagent 槽**完全一致**（016/021/037/047/061/066/068/069/071）。但 gateway 只把它路由到 human_review、**仍保留候选**（normal30 22 帧/28 槽不变，只是 rule→human），所以此前置信/abstention 回放看不到候选帧减少。
- 若把该 reason 直接当硬门 `G_reagent_basis_missing`：normal30 22→14 帧、28→19 槽，Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 不变；**但 Pos-shadow 的 ehs_003 reagent 全 readable，也被标 basis_missing → shadow 只剩 2/4 候选帧、ref-hit 0/4** → 双参考不通过、跨模型不稳健。本数据上它与 `F_reagent_illegible_or_absent` 结果一致（gateway 认 absent/illegible/back_or_occluded，后者只认 absent/illegible；本批无 back_or_occluded 绑定）。
- `G_any_basis_missing`：normal 14 帧/17 槽，但 Pos-A4 的 ehs_044 spill 候选带 spill basis_missing → 丢唯一候选与 spill 参考命中（4→3 帧、ref-hit 3→2；Pos-shadow 也 2/4 帧、ref-hit 0）→ 否决。
- `G_guard_needs_human`：normal **22→20 帧、28→26 槽**（只丢 042、066 两个 single-candidate 帧），Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 与 Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 均不变（PASS）；降幅小，可作为“带轻微格式违规/guard 人审候选先人审或降优先级”的辅助门。`G_reagent_basis_or_guard_human`：normal 13 帧/18 槽，但 Pos-shadow 2/4、ref-hit 0 → 不通过。
- **教训**：现有 gateway reason 是强信号，但不能简单硬过滤；R1 的 `label != ''` 条件（多保留 readable 作为依据）恰好避开 shadow ehs_003 的误杀，同时仍压掉 normal30 的 9 个 basis_missing reagent 槽。

### 4.4 PASS 门中的 Pareto 短名单（按 normal30 候选帧升序；均双参考正例不掉）

| gate | normal30 帧 after/28 | normal30 槽 after/28 | Pos-A4 帧/槽/refhit | Pos-shadow 帧/槽/refhit | dev-norm A4 帧/槽 | dev-norm shadow 帧/槽 |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| `F_reagent_label_observed+F_ppe_cue+C_cap1` | 10 | 10 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 1/6 | 1/4 / 1/4 |
| `F_reagent_label_observed+F_ppe_cue` | 10 | 12 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_label_observed+C_cap1` | 11 | 11 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_container_observed` | 11 | 15 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 3/6 | 1/4 / 1/4 |
| `F_reagent_label_observed` | 11 | 15 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 3/6 | 1/4 / 1/4 |
| `F_reagent_cue_strict+C_cap1` | 14 | 14 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_cue_strict+F_ppe_cue+C_cap1` | 14 | 14 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 1/6 | 1/4 / 1/4 |
| `F_reagent_label_nonempty+C_cap1` | 14 | 14 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_label_nonempty+F_ppe_cue+C_cap1` | 14 | 14 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 1/6 | 1/4 / 1/4 |
| `F_reagent_cue_strict+F_ppe_cue` | 14 | 16 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_label_nonempty+F_ppe_cue` | 14 | 16 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_container_label_nonempty` | 14 | 19 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 3/6 | 1/4 / 1/4 |
| `F_reagent_cue_strict` | 14 | 19 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 3/6 | 1/4 / 1/4 |
| `F_reagent_label_nonempty` | 14 | 19 | 4/4 / 7/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 3/6 | 1/4 / 1/4 |
| `F_reagent_cue+C_cap1` | 15 | 15 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 2/4 / 2/6 | 1/4 / 1/4 |
| `F_reagent_cue+F_ppe_cue+C_cap1` | 15 | 15 | 4/4 / 4/7 / 3/4 | 3/4 / 3/3 / 1/4 | 1/4 / 1/6 | 1/4 / 1/4 |

- 共 23 个非恒等门通过双参考正例 guard（含各类变为恒等的重复阈值）；上表前 16 个按 normal30 候选帧/槽排序。完整 51 门结果见 JSON `gates`。

## 5. 推荐（仅作为下一轮预注册 shadow 假设；不部署、不改默认）

### 5.1 主推荐 R1：`F_reagent_label_nonempty`（+ 可选 `C_cap1`）

- 规则：`reagent_management` 候选必须至少绑定一个 guard `label != ''` 的对象（illegible/readable/absent 任一被记录）。不作用 ppe/spill。
- normal30：候选帧 **22/28→14/28（−8；50.0% 有效帧仍有候选；按执行 30 帧=14/30=46.7%）**，候选槽 **28→19（−9）**；抑制槽：reagent 9 个（016/021/037/047/061/066/068/069/071）；丢弃整帧 8 个（021/037/047/061/066/068/069/071）。
- 正例：Pos-A4 **候选帧 4/4→4/4、槽 7→7、ref-hit 3/4→3/4**；Pos-shadow **候选帧 3/4→3/4（before 也是 3/4）、槽 3→3、ref-hit 1/4→1/4**。dev 正常 A4 4→2 帧（006 靠 ppe、016 靠 spill 保住；021/042 被丢）；dev 正常 shadow 4→1 帧（仅 006 有 absent/illegible 标签存活）。
- 配 `C_cap1`：normal30 **14 帧 / 14 槽**；Pos-A4 4/4 帧（7→4 槽，ref-hit 3/4）、Pos-shadow 3/4 帧（3→3 槽，ref-hit 1/4）均不变；dev-norm A4 2 帧/2 槽、shadow 1 帧/1 槽。
- 为什么选它：它是**结构化字段**规则，不依赖中文关键词表；双参考正例没有掉任何候选帧/参考命中；在“不丢 absent、不丢 ppe”的保守门里降帧最多。
- 风险：如果模型输出了容器但没填 `label` 字段（即使证据里提到标签），会被误抑制；对真正“无标签试剂瓶”正例（label=absent）目前没有已确认正例可验证。

### 5.2 软替代：`F_reagent_cue`（证据词门）

- normal30 **22→15 帧（−7）、28→20 槽（−8）**；Pos-A4 4/4 帧、7/7 槽、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 不变。
- 相比 R1 多保留 `commons_068`（“印300ml字样”含“字样”）；若担心结构化 label 字段漏填，可把宽 cue 词表作为更保守的替代，但关键词表对措辞更敏感。

### 5.3 纯槽压缩：`C_cap1`（可叠加）

- normal30 候选帧 **22 不变**、槽 **28→22（−6；每候选帧 1 槽）**；Pos-A4 帧 4/4、槽 7→4、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3→3 槽、ref-hit 1/4 不变。
- 不解决“正常图有候选”，但降低每帧候选/复核槽数；在 R1 上叠加得到 14 帧/14 槽。

### 5.4 压力测试（不推荐部署）：`F_reagent_label_observed+F_ppe_cue`

- normal30 **22→10 帧（−12；10/28=35.7%）、28→12 槽（−16）**；+cap1 → 10 帧/10 槽。Pos-A4 4/4 帧、7→7 槽、ref-hit 3/4 不变；Pos-shadow 3/4 帧、3/3 槽、ref-hit 1/4 不变；dev-norm A4 4→1 帧、shadow 4→1 帧。
- 代价：丢弃 absent 标 label 的 reagent 槽（006/031/042/064）与 ppe 无缺失证据槽（006/016/011）；当前正例参考 0 个 ppe 正例、0 个 absent-label 确认正例 → **召回盲区大**，只能作为下一轮有足够 ppe/无标签正例后的候选假设。

### 5.5 明确否决的 gate（表见 §4）

- `A_max_conf>=0.8`：normal30 帧 22→12 但正例塌缩：Pos-A4 4→1（ref-hit 3→1）、Pos-shadow 3→1（ref-hit 1）；A4 prior 的 ehs_028/ehs_014/ehs_044 全部掉。
- `A_max_conf>=0.9`：normal30 22→11；Pos-A4 4→1、Pos-shadow 3→1；同样灾难性掉正例。
- `E_frame_any_conf>=0.8`：normal 22→12 但 Pos-A4 4→1、Pos-shadow 3→1。
- `B_reagent_max_conf>=0.8`：normal 22→13；Pos-A4 仍 3/4、ref-hit 3（ehs_028 的 reagent 0.5 本就不是参考命中），但 Pos-shadow 掉 2/3 候选正例（ehs_028 与 ehs_014 的 0.7）→ 1/4 帧；模型/prompt 敏感、不稳健。
- `F_reagent_illegible`：normal 22→11；Pos-A4 仍 4/4 ref3，但 Pos-shadow 的 ehs_003（全 readable、0.9）唯一候选被丢 → 2/4 帧 / ref-hit 0；杀掉 shadow 的一个来源参考 reagent 正例。
- `F_reagent_not_liq`：normal 22→11；Pos-shadow 全部 3 个候选正例都带 liq flag → 0/4；A4 prior 正例恰好无 liq flag，说明该 flag 用法随模型/prompt 变动 → reject。
- `F_drop_spill`：丢掉 ehs_044_bucea 唯一的 spill 候选（A4 prior 的 ref-hit spill）→ 帧 4→3、ref-hit 3→2；shadow 不受影响。
- `F_only_reagent`：丢掉 ehs_044 的 spill 参考命中与 ehs_014 的 food_or_drink 参考命中（只剩非参考的 reagent）→ A4 prior 帧 4→3、ref-hit 3→1。
- `G_reagent_basis_missing`：normal 22→14 帧 / 28→19 槽且 Pos-A4 4/4 ref3，但 shadow ehs_003 的 reagent 也被 gateway 标了 basis_missing（readable）→ shadow 只剩 2/4 候选帧、ref-hit 0/4；把现有 gateway reason 直接当硬门会杀 shadow 参考命中 → 不稳健。
- `G_any_basis_missing`：normal 22→14 帧 / 28→17 槽，但 Pos-A4 的 ehs_044 spill 候选也带 spill basis_missing → 丢唯一候选与 spill 参考命中（帧 4→3、ref-hit 3→2）→ reject。

## 6. 下一步预注册测试设计（建议，本次未执行）

1. Freeze gate code/definitions and this script hash; do not retune cues/thresholds on the evaluation set.
2. Primary hypotheses: (R1) reagent_management requires >=1 bound object with a recorded label state (F_reagent_label_nonempty), optionally + C_cap1; secondary (R1b) strict label-cue in bound evidence; exploratory only (R2) F_reagent_label_observed + F_ppe_cue.
3. Primary endpoints: normal candidate-frame rate (frames with >=1 candidate / valid frames) and candidate slots per frame; positive any-candidate frame retention and reference-risk-type hit retention; report raw counts and Wilson 95% CIs.
4. Non-inferiority guard: pre-set margin, e.g. retain all positive reference hits and >=90% of positive frames (any-candidate); with 4 positives the CI is too wide to establish non-inferiority, so n>=20-30 positives (>=2-3 per risk type) is required.
5. Sample needed: fresh normal frames >=60-100 (not the normal30/dev8 images; include out-of-distribution normal labs, clean glassware, unlabeled glassware, people doing non-hazardous work) and positives covering reagent (incl. label-absent/unlabeled reagent bottles), ppe_missing (0 in current positive refs), spill/obstruction, flammable_near_heat, food_or_drink, packaging_damage, container_bulging; source-label confirmation for positives is a prerequisite (current positives are source labels only, not gold).
6. Run blind or independently adjudicated; keep normal30/dev8 only as dev diagnostics; never report these numbers as acceptance.
7. Shadow-only implementation: every suppressed candidate must emit a machine-readable suppression reason (e.g. reagent_no_label_basis / ppe_no_missing_cue) and remain in audit counts; do NOT silently convert a frame to no_candidate; existing guard/gateway fail-closed and abstention semantics unchanged; no default/config change without separate user approval.

**次级分析**：
- Compare A4-prior vs GLM-shadow sensitivity for every atom; reject any atom whose positive retention differs qualitatively across model prompts (observed for F_reagent_illegible, F_reagent_not_liq, B_reagent_max_conf>=0.8).
- Prompt-side follow-up: normal30 reagent candidates are mostly colored-liquid glassware or unlabeled equipment; clarify the reagent_management definition (missing/illegible labels on reagent containers vs all liquid containers) in a prompt A/B with frozen gate as held-out.
- If R1 passes, test R2 atoms (label_observed / ppe_cue) only as a separate preregistered round after adequate ppe-positive and absent-label-positive coverage.

## 7. 限制与边界（必须读）

1. normal30: 30 executed, 28 valid (commons_054/055 HTTP400 skipped); 22/28 valid frames have >=1 candidate; 28 slots = reagent_management 22 + ppe_missing 4 + spill_or_obstruction 2. These are user-confirmed normal (non-blind dev) from the project labels; candidate frames are relative to that user-confirmed normal status, not a blind FPR.
2. Positive references: only 4 frames each (A4 prior / GLM shadow), source-reference labels only (not gold, not user-confirmed); A4 prior refs: ehs_003 reagent_management, ehs_028 flammable_near_heat, ehs_014 food_or_drink, ehs_044 spill_or_obstruction. No ppe_missing positive, no label-absent/unlabeled-reagent positive, no packaging_damage/container_bulging positive. Positive retention is therefore not recall.
3. All gates were chosen after inspecting the same normal30/dev8 data: post-hoc, multiple comparisons, tiny n; no statistical significance / no CI-based non-inferiority claim. Do not report as acceptance or FPR improvement.
4. Cue gates use hand-written Chinese cue lists (标签/标贴/字迹/字样/文字 etc.) that are prompt/language/model sensitive; GLM shadow vs A4 prior already shows label/flag distribution shifts (e.g. shadow ehs_003 reagent has all readable labels + liq flags; A4 prior same frame has illegible/readable with no liq flags).
5. C_cap1 reduces slots only, not candidate-frame count; frame-level candidate presence remains 22/28 before any frame gate.
6. Confidence thresholds alone (A/B/E): 0.5-0.7 do not reduce normal30 candidate frames because 27/28 slots are >=0.7 and all 22 frames retain >=1 high-confidence candidate; >=0.8/0.9 reduce normal but collapse positive dev candidates (A4 prior 4->1, shadow 3->1) -> rejected.
7. F_reagent_label_nonempty drops 8 normal30 candidate frames (commons_021/037/047/061/066/068/069/071) where all bound objects had blank label state; same 14-frame count as strict cue gate. It relies on the structured label field, so a model that omits label fields but mentions labels in evidence would be suppressed; the less aggressive F_reagent_cue keeps #068 (字样 evidence) and gives 15 frames.
8. Gate simulation only removes candidates; it does not construct new frame decisions/abstentions. Any shadow implementation must log suppressed candidates with reasons and preserve guard fail-closed/abstention behavior; no default change in this task.
9. normal30 vs dev-norm A4 are different runs of the same 4 commons_006/016/021/042 images (prompt/model same, run variance changes candidate sets), so dev-norm counts are auxiliary only, not an independent test set.
10. Gateway reasons already carry signal: 9/22 normal30 reagent slots carry candidate_basis_missing:reagent_label_risk_fact (existing gateway semantic basis = no bound object label in {absent, illegible, back_or_occluded}); those 9 slots are exactly the 9 reagent slots suppressed by F_reagent_label_nonempty. The gateway only adds a reason and routes to human_review; it does not remove candidates. Hard-filtering on that reason (G_reagent_basis_missing) gives normal30 14/28 frames but fails Pos-shadow ehs_003 (readable reagent, ref-hit) -> 2/4 frames / ref-hit 0; not robust across model prompts. 11/22 normal30 slots also include 2 spill basis_missing; 2 normal slots have guard_needs_human_review + confidence_offanchor (042, 066); after gate adds candidate_supported_only_by_low_confidence on 1 normal slot (011 reagent 0.5).
11. No API calls, no changes to src/, default config, labels, blind sets, inputs or git; only the two declared report outputs + this script are written.

---
- 脚本：`scripts/a4_normal_candidate_policy_r743.py`（零 API；`python -X utf8 scripts/a4_normal_candidate_policy_r743.py` 可复现 JSON/MD；仅写本报告与 JSON）。
- JSON 字段：`datasets`, `crosschecks`, `feature_distributions`, `candidate_roster`（全部 48 个候选槽含证据文本）, `frame_roster`（44 帧）, `gates`（51 个门逐数据集 before/after/lost/suppressed）, `recommendations`, `next_preregistered_test`, `caveats`。
