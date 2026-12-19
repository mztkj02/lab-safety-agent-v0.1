# A4 R1 门控预注册验证协议（r745）

**`F_reagent_label_nonempty`（R1）与 `R1+C_cap1` 在独立 normal / positive 集上的冻结验证方案，以及现有 post-hoc dev 数据的 dry-run 校验**

> **状态（先读）**：本文件是**预注册协议（历史 r745-prereg-v1）**，独立新数据**尚未到位、尚未执行验证**。文中的 dry-run 只使用已经被看过的 `normal30` / `pos4`（post-hoc dev），其 verdict 被脚本强制为 **`NOT_VALIDATED`**，**不是验证结果、不是验收、不是 FPR 改善证据**。
>
> **2026-12-19 晚用户已拍板 7 条风险口径；其中 2A 与原 R1 直接冲突。因此原 R1 `F_reagent_label_nonempty` 标记为 `DEPRECATED / REQUIRES REDESIGN`，不得作为主假设部署或宣称已验证；原 H1/H2 与 §7 数字仅作历史 post-hoc 对照，不适用于 2A。当前方向改为 §0-A 的 v2 reagent gate 草案（未实现、未评分、未定稿预注册）。**

| 项目 | 内容 |
|---|---|
| 协议版本 | `r745-prereg-v1`（2026-12-19，Asia/Shanghai）+ 2026-12-19 晚用户 7 条口径 addendum（§0-A）；**R1 已 deprecated/requires redesign** |
| 任务 | task-91：A4 R1 gate 预注册验证协议 + 可执行评分脚本（独立数据未到前 dry-run 校验） |
| 编写 | `a4-prereg2-r745`（CommandCode replacement；原脚本作者已写脚本后退出） |
| 评分脚本 | `scripts/a4_r1_prereg_eval.py`，SHA256 `7b3de244b5cda9039460db3132a279d94b252ba3b038828f9c21e297e1fad40f`（含 §5.3 记录的预锁定最小补丁） |
| 门控定义来源 | `scripts/a4_normal_candidate_policy_r743.py`，SHA256 `9d4bb3f24c712da62bdb51f08ade2d679945e18d072dc154ea79f6d4630a558d` |
| 门控来源报告/数据 | `reports/fusion/a4_normal_candidate_policy_r743.md` / `.json`；JSON SHA256 `c11b4ad75323a8e785d188e9230528a42ffdd3e21dad106cd1a0ea5d6d4c0f8c` |
| Dry-run 输出 JSON | `reports/fusion/a4_r1_preregistration_r745.json`，schema `a4-r1-prereg-eval-v1`，原样脚本输出 SHA256 `3f4d8371cb72f41f57df16dbcf46a63157fe4c77019009810044416eba056f21`；随后追加了 `preregistration_update_r745` 状态注记（见 §0-A，不改变任何评估数字），追加后文件 SHA256 见 §6.1/§9.2（post-hoc dry-run，`verdict=NOT_VALIDATED`） |
| 范围/纪律 | 零 API；评分脚本只读输入，只写 `--output` 指定的一处；不改数据/默认/blind；不 git commit/push；不产生任何上线或验收承诺 |

---

## 0-A. 重大更新（2026-12-19 晚）：用户 7 条风险口径与 2A 冲突 → R1 deprecated，v2 reagent gate 草案

> **本节优先于后文所有原 R1 假设/阈值/验证通过表述。** 用户刚拍板 7 条风险口径；以下为 Lead 消息记录的拍板结果，**全部规则用户可调**（未来用户可再改；以用户最新指示/Lead 风险定义台账为准）。本节不改任何数据/default/blind/代码。

### 0-A.1 用户拍板的 7 条口径（记录原文要点）

| 编号 | 用户拍板（含补充） | 与 A4/R1 的关系 |
|---|---|---|
| **1A + 006 正常** | PPE：台前动手要求“白大褂+护目镜+手套”三件套（短时进入/参观/仅办公/示教豁免）；**`commons_006` 式（白大褂+持试管、未戴护目镜/手套）判正常**。 | 与 R1 无直接关系；但 PPE 正例/正常口径按此，不得把 006 式当 ppe 正例。 |
| **2A + 柜内清晰可见无标签瓶也算** | 试剂标签：只算**近看可见的标签缺失/脱落/破损/字迹不可辨 + 非普通器皿/教学展示**；**远距/柜内看不清 → `human_review`（人审），不算违规**；补充：**柜内清晰可见的无标签瓶也算**。 | **与 R1 直接冲突**（见 0-A.2）；R1 不得部署。 |
| **3B + 刚熄 ≤15s** | 明火/近热源：**刚熄 ≤15s 仍烫也算 active**（3B；用户补充 ≤15s）；基础口径：只有“active 热源 + 独立且身份明确易燃物 + 同台面 ≤50cm/无隔挡”才算，仅热源/未知液体不算风险。 | 影响 future positive/negative 标注；刚熄 ≤15s 的图不能按旧口径当无热源负例。 |
| **4B + 试剂柜食品归 reagent_management** | 食品饮料：只算**已开封/正在食用/暴露**的；补充：**试剂柜内的食品归 `reagent_management`**（不归 `food_or_drink`）。 | 影响风险类型归属；试剂柜食品应按 `reagent_management` 计，不按旧 food 口径。 |
| **5A** | 洒漏/阻挡：只算**可见液体滩/正在泄漏**（反光/阴影/纹理/接液盘内除外）+ **明确阻挡通道/出口**；陈旧干渍、生物安全柜棕色残留只人审不算。 | 影响 spill 正负例口径；不得把陈旧干渍/棕色残留当 spill 正例。 |
| **6A + 胀袋归 container_bulging** | 包装破损：只算“**包装破裂 + 无菌屏障破坏或内容物暴露**”；压皱/陈旧/仅标签坏不算，外盒破内包装完好不算；补充：**胀袋（完整包装鼓胀）归 `container_bulging`**。 | 影响 packaging_damage / container_bulging 的标签归属；不得把胀袋归 packaging_damage。 |
| **7A** | 鼓包：任何容器/密封包装**明显鼓胀或严重变形**都算；轻微凹陷、软包装自然褶皱不算；看不清 → 人审；`commons_035` 式（auto+abstention 并存）整帧降人审。 | 影响 container_bulging 正例/人审口径；不得把轻微凹陷当鼓包。 |

### 0-A.2 为什么 R1 与 2A 直接冲突（R1 = `DEPRECATED / REQUIRES REDESIGN`）

- 用户 **2A** 明确：**近看可见的标签缺失/脱落/破损/字迹不可辨 + 非普通器皿/教学展示 → 算风险，可保留候选并进入规则/人审流程**；且**柜内清晰可见的无标签瓶也算**；只有**远距/柜内看不清**才转 `human_review`，不算违规。
- 原 **R1 `F_reagent_label_nonempty`** 的定义是：`reagent_management` 候选只有“至少一个绑定对象的**记录 label 状态非空**（`illegible`/`readable`/`absent`）”才保留，否则**删除候选**。Lead 纪要指出 R1 以 label 非空为前提、会压掉 label absent/illegible 类候选：在本评分脚本语义下，若 `absent`/`illegible` 被记录则 R1 保留；但当模型/流水线把近看可见的无标签/字迹不可辨瓶记为 `bound_labels=[""]`（未记录 label 状态）时，R1 删除的正是 2A 要求保留并进规则的候选。更重要的是，即使记录非空时 R1 保留，它依据的也是“记录非空”，而不是 2A 的“**近看可见标签缺失/不可辨 + 非普通器皿/教学展示**（远距/模糊转人审）”条件，也无法表达“普通器皿/教学展示不算”“柜内清晰算、模糊转人审”“≤15s 刚熄 active”“胀袋归 bulging”等口径。因此无论按 Lead 纪要的“压掉 label absent/illegible”概括，还是按脚本逐字语义，R1 都与 2A 直接冲突、不可部署。
- 因此 **R1 与用户 2A 的方向直接冲突，不能作为主假设，不能部署；原 H1/H2、阈值、`R1+C_cap1` 只能作为历史 post-hoc 对照，不能宣称 R1 validated，也不能在独立数据上跑出 PASS 后按 R1 上线。** `F_reagent_illegible` 等旧门控亦不可复活替代；任何“label 不可读/缺失就压候选”的门控都与 2A 冲突。
- 本协议 §1–§9 中所有“H1/H2 成功/验证通过”表述，均须理解为**历史 R1 协议的记录**，已被本节 supersede；当前不存在可执行的 R1 确认性验证。§7 dry-run 数字保留作历史 post-hoc 对照，**不适用 2A**。

### 0-A.3 v2 reagent gate 草案（仅草案；未实现、未评分、未冻结预注册）

> 以下为按用户最新口径重设计的**草案**，供 Lead/用户拍板后再写可执行规格/评分器；当前没有 v2 代码、没有 v2 dry-run、没有任何验证结论。

目标：把“reagent 标签问题”从 R1 的“按记录 label 非空才保留（抑制候选）”改成**按 2A 可见事实分流的保留/路由门**：

1. **近看可见 label 缺失/脱落/破损/字迹不可辨，且非普通玻璃器皿/教学展示** → **保留候选 / 进入规则与后续裁决流程**（不得像 R1 那样因记录为空而抑制；具体自动/人审分级由 v2 规则卡与预注册决定）。
2. **柜内清晰可见的无标签瓶** → 按用户 2A 补充，**算 label 缺失风险候选，保留并进入规则**（同第 1 条；需有“柜内清晰可见”的可见事实/证据字段）。
3. **label 状态不可见**（远距、柜内模糊、反光、遮挡、角度背向等）→ **`human_review` / `unable_to_check`**，不算风险、也不算 normal，**不自动抑制候选、不自动判正常**；输出机器可读原因。
4. **label 可读/完整、普通器皿、教学展示** → 不因 label 触发 reagent 风险；按其他规则/正常处理，不得用 R1 式的“label 非空”当风险证据。
5. **风险类型归属按 4B/6A 更新**：试剂柜内食品归 `reagent_management`；完整包装胀袋归 `container_bulging`；其他类型按 §0-A.1 的 1A/3B/5A/6A/7A 执行。
6. 实现形态（草案）：**保留候选 + 机器可读分流原因 + 审计计数**（如 `near_view_label_defect_keep` / `label_state_unviewable_human_review` / `readable_label_no_label_risk` 等，命名待冻结）；不得静默把帧变 no_candidate；不改变现有 guard/gateway fail-closed 与 abstention 语义；无用户审批不得改默认/配置。
7. **数据量要求仍不变**：独立 normal **≥60–100**、独立 positive **≥20–30**，仍要求新采集、与 `normal30`/`dev8` 不重叠、盲法/独立复核与一次性锁定；但 positive 覆盖层须按 v2 重新设计并冻结，至少覆盖：近看可见 label 缺失/破损/不可辨的试剂容器（含柜内清晰无标签瓶）、label 不可见（远距/模糊 → 人审）层、label 可读/普通器皿/教学展示对照、`ppe`（1A/006 口径）、`spill`（5A）、`packaging_damage`（6A）、`container_bulging`（含胀袋，6A/7A）、试剂柜食品归 `reagent_management`（4B）、明火/近热源含刚熄 ≤15s（3B）；具体 strata 名/最低计数需在 v2 预注册中冻结，**当前脚本 `REQUIRED_COVERAGE={ppe,absent_label_reagent,spill}` 不为 v2 的覆盖设计**。
8. **R1 评分器/JSON 的定位**：`scripts/a4_r1_prereg_eval.py` 与 `a4_r1_preregistration_r745.json` 仅作为 R1/R1+C_cap1 的**历史 post-hoc 评估器/历史数字**保留；**不适用于 2A，不得用来评价 v2，也不得据其输出声称 R1 验证或 2A 合规**。JSON 已追加 `preregistration_update_r745` 状态注记（不改原评估字段）；后续 v2 需另写规格、评分器并重新预注册。

### 0-A.4 当前结论（更新后）

- **R1 status：`DEPRECATED / REQUIRES REDESIGN`**（与用户 2A 冲突）；原 H1/H2、阈值、dry-run 数字保留为历史 post-hoc 记录，**不适用 2A**，**不得 claim R1 validated / accepted / deployable**。
- **v2 reagent gate：草案阶段**（§0-A.3），未实现、未预注册定稿、未评分；独立数据要求仍为 normal ≥60–100 / positive ≥20–30，尚未到位，无任何验证结论。
- 底层 dry-run 事实未变：正常30 R1 22→14 帧/28→19 槽、R1+C_cap1 14/14 等仅是 post-hoc 历史数字；其 `NOT_VALIDATED` 也说明它不能作验证；现在更要附加“不适用 2A”的标签。

---

## 0. 一句话结论

- **（历史 R1 协议；已被 §0-A 的 2026-12-19 晚用户 2A 决定 supersede：R1 `DEPRECATED / REQUIRES REDESIGN`，下列 H1/H2 不再作为主假设，不得作为部署或验证通过依据；保留原文仅为审计历史。）**
- **主假设 H1（primary）**：在独立 normal 帧上，`R1 = F_reagent_label_nonempty` 相对基线 `D_existing` **候选帧率相对下降 ≥30%**（且配对精确 McNemar 单侧 `p<0.05`）、**候选槽/帧相对下降 ≥20%**；同时独立 positive 集上**参考风险命中帧（ref-hit）下降 ≤5pp 且精确 McNemar 危害检验单侧 `p>0.05`**，ref-hit 槽下降 ≤5pp/100 帧，any-candidate 帧下降 ≤5pp/100 帧且危害检验不显著，误杀率上升 ≤5pp；并且全部有效性/质量门通过。
- **次要假设 H2（secondary only）**：`R1+C_cap1` 满足与 H1 相同的候选帧与 positive 护栏标准，且 normal 候选槽/帧相对下降 **≥40%**；仅在 H1 PASS 后按层级 gatekeeping 解释（否则 `NOT_TESTED`），不拆 α、不额外做显著性检验。
- **数据要求**：独立 normal ≥60 有效帧（最低硬门；目标 80–100），独立 positive ≥20 有效帧（最低硬门；目标 30），且 positive 覆盖 `ppe`、`absent_label_reagent`、`spill` 各 ≥3 帧（`coverage_tags` 必须提供）；两集 ID 不相交、无重复、与 `normal30`/`dev8` 不重叠、不可用率 ≤10%。
- **当前 dry-run（post-hoc，非验证）**：`normal30` baseline 候选帧 **22/28**、槽 **28** → R1 **14/28** 帧、**19** 槽 → R1+C_cap1 **14/28** 帧、**14** 槽；`Pos-A4` 三臂 keep **4/4** 帧、**3/4** ref-hit 不变（槽 7→7→4）；`Pos-shadow` 三臂 keep **3/4** 帧、**3** 槽、**1/4** ref-hit 不变。脚本 verdict 为 `NOT_VALIDATED`（dry-run、样本量不足、positive coverage 缺失），`criteria_met_descriptively=true` 只是描述性符合，**不能读作 PASS**。详见 §7。

---

## 1. 研究问题、冻结的门控与假设

### 1.1 背景与问题（仅基于 r743 的 post-hoc 证据）

r743 在 `normal30`（30 执行、28 HTTP200 有效）上看到：22/28 有效帧至少有一个候选，共 28 个候选槽，其中 `reagent_management` 22 槽。许多正常帧的 reagent 候选来自有色液体玻璃器皿或缺少可记录标签依据的容器；但该观察本身是在同一批 `normal30` 上做出的，所有门控选择均为 **post-hoc、多重比较、小样本**，不能作为验证或 FPR 改善结论（r743 报告已明确这一点）。因此需要：

> **研究问题**：在新采集的独立 normal 帧上，R1（仅保留“至少有一个绑定对象被记录了非空 label 状态”的 `reagent_management` 候选，其余风险类型不动）能否在不损害独立正例参考风险覆盖/候选保留的前提下，降低候选帧与候选槽负担？

R1 的语义边界（冻结，评测时不再改）：

- 仅作用于 `risk_type == "reagent_management"`；`ppe_missing`、`spill_or_obstruction`、`flammable_near_heat`、`food_or_drink`、`packaging_damage`、`container_bulging` 等其余风险类型**完全不动**。
- 对 `reagent_management` 候选，检查其绑定对象的被记录 label 状态 `bound_labels`；只要 **至少一个** 绑定对象的 label `!= ""` 就保留。
- 允许并计为“非空”的 label 状态：`illegible`、`readable`、`absent`（`absent` 是**已记录的缺失状态**，因此算非空、被保留；这是 R1 与“丢弃 absent/不可读”类门控的关键区别）；仅当所有绑定对象 label 都是空字符串 `""`（没有任何被记录的状态）时丢弃该候选。
- 该判定使用**流水线记录的 label 状态**，不是人工看图重新判定，也不是模型隐藏真值；人工复核仅作为质量审计/诊断，不回写 gate 输入。

### 1.2 三个冻结臂（arms）

| arm key | 名称/定义 | 说明 |
|---|---|---|
| `baseline` | `D_existing`：`facts_v2_guard` → `fact_candidate_gateway(enabled)` → `abstention_confidence_gate(min_candidate_confidence=0.7)` | 与 r743 回放完全一致的既有基线；保留基线后的全部候选 |
| `r1` | `R1 = F_reagent_label_nonempty` | 在 baseline 候选上：reagent 候选仅当 `any(bound_label != "")` 保留；其他风险类型候选全部保留 |
| `r1_cap1` | `R1 + C_cap1` | 先应用 R1，再每帧至多保留 1 个候选：取 `max_confidence` 最高者；并列时保留原 gateway 顺序靠前者 |

评分脚本对 `--normal-jsonl` / `--positive-jsonl` 的输入可直接复用 r743 policy JSON（按 `--normal-tag` / `--positive-tag` 取对应 roster 的候选特征），也可输入原始模型响应 `raw`（此时脚本调用门控定义文件中的 `run_pipeline` 重新生成 baseline 后候选特征），或输入现成的候选特征 JSONL/JSON。

### 1.3 假设与明确成功阈值

> **历史状态声明**：本节 H1/H2 为原 R1 预注册方案（`r745-prereg-v1`）。2026-12-19 晚用户拍板 2A 后，R1 与 2A 直接冲突，已 `DEPRECATED / REQUIRES REDESIGN`；以下阈值与判定仅作为**历史 R1 post-hoc 对照与脚本复现说明**保留，不适用于 2A，也不得作为当前部署/验证通过依据。当前方向见 §0-A.3 的 v2 reagent gate 草案（未实现、未预注册）。

#### H1（primary，唯一携带确认性 α 的假设）：`R1` vs `baseline`，独立集

H1 为**合取成功标准**：以下所有条件同时满足才记 `PASS`；任一失败记 `FAIL`；任一有效性门失败或 dry-run 记 `NOT_VALIDATED`（见 §4、§5）。

| # | 指标 | H1 成功条件（冻结阈值） | 脚本 check key |
|---|---|---|---|
| 1 | normal 候选帧率相对下降 | `1 - arm_rate/base_rate ≥ 0.30`（≥30%） | `normal_candidate_frame_relative_reduction_ge_30pct` |
| 2 | normal 候选帧配对精确 McNemar（下降方向） | 单侧 `p < 0.05`；`n10 = base=1, arm=0`，`n01 = base=0, arm=1`，`p = P(X ≥ n10 ∣ X~Bin(n10+n01, 0.5))` | `normal_frame_reduction_mcnemar_one_sided_p_lt_0.05` |
| 3 | normal 候选槽/帧相对下降 | `1 - arm_slots/base_slots ≥ 0.20`（≥20%） | `normal_slot_relative_reduction_ge_20pct` |
| 4 | positive ref-hit 帧下降 | `100*(base_refhit_rate - arm_refhit_rate) ≤ 5 pp` | `positive_refhit_frame_drop_le_5pp` |
| 5 | positive ref-hit 帧危害 McNemar | 单侧“危害方向” `p > 0.05`（即 `P(X ≥ n10_loss ∣ Bin(n10_loss+n01_loss,0.5))` 不显著；无损失时 `p=1.0`） | `positive_refhit_frame_harm_mcnemar_one_sided_p_gt_0.05` |
| 6 | positive ref-hit 槽下降 | `100*(base_refhit_slots_per_frame - arm_refhit_slots_per_frame) ≤ 5 pp/100 positive frames` | `positive_refhit_slot_drop_le_5pp_per_100_positive_frames` |
| 7 | positive any-candidate 帧下降 | `100*(base_anycand_rate - arm_anycand_rate) ≤ 5 pp` | `positive_anycandidate_frame_drop_le_5pp` |
| 8 | positive any-candidate 帧危害 McNemar | 单侧危害 `p > 0.05` | `positive_anycandidate_frame_harm_mcnemar_one_sided_p_gt_0.05` |
| 9 | positive 误杀率上升 | `100*killed_frames / baseline_candidate_positive_frames ≤ 5 pp` | `positive_miskill_rate_increase_le_5pp` |
| V | 有效性/质量门 | §4 全部 11 项通过，且非 dry-run | `validity_gates.all_pass == true` |

> “相对下降 ≥30%”阈值与“positive ref-hit 下降 ≤5pp”是本协议冻结的**实际显著性/安全边际**；精确 McNemar 的 α 只施加在 normal 候选帧主终点，以及 positive 的伤害护栏上。槽下降、bootstrap CI 是预注册的**合取判据/描述统计**，不另做显著性检验。

#### H2（secondary，层级 gatekeeping）：`R1+C_cap1` vs `baseline`，独立集

- 与 H1 相同的 1、2 号候选帧判据（相对下降 ≥30% 且单侧 McNemar `p<0.05`）；
- normal 候选槽/帧相对下降改为 **≥40%**（check key `normal_slot_relative_reduction_ge_40pct`）；
- 与 H1 相同的 4–9 号 positive 护栏判据；
- §4 全部有效性门通过。
- **仅在 H1 为 `PASS` 时才可确认性解释 H2**（`H1 PASS → H2 PASS/FAIL`；`H1 FAIL → H2 NOT_TESTED`；有效性门失败 → `H1/H2 NOT_VALIDATED`）。不拆 α、不增加其他终点；H2 不是新的独立发现。

#### Verdict 判定（脚本实现）

| 情形 | H1 verdict | H2 verdict | 报告顶层 `verdict` |
|---|---|---|---|
| 任一有效性门失败 **或** `--dry-run` | `NOT_VALIDATED` | `NOT_VALIDATED` | `NOT_VALIDATED` |
| 有效性全过；H1 全部 9 个 check 通过 | `PASS` | 若 H2 全部 check 通过则 `PASS`，否则 `FAIL` | `PASS` |
| 有效性全过；H1 任一 check 失败 | `FAIL` | `NOT_TESTED`（H2 不确认性解释） | `FAIL` |

注意：输出 JSON 中的 `criteria.*.criteria_met_descriptively` 只是“该臂的 9 个数值/护栏 check 是否都满足”，**即使 verdict 为 `NOT_VALIDATED` 也可能为 `true`**（dry-run 正是如此）。报告时必须同时引用 `verdict` 与 `validity_gates.failed_gates`，禁止把描述性符合写成验证 PASS。

### 1.4 主要指标、定义与区间

| 指标 | 定义（脚本字段） | 统计/区间 |
|---|---|---|
| 有效帧 | 排除后进入分析的帧：HTTP 200、`guard_status=ok`、可归一化、positive 有 reference 与 coverage | 记录 attempted / valid / unavailable / duplicates / unreferenced |
| normal candidate-frame rate | `k = #帧至少 1 个候选`；`rate = k/n_valid` | 报告比例、Wilson 95% CI、精确 Clopper–Pearson 95% CI |
| normal candidate slots | `s = Σ 每帧候选数`；`slots_per_frame = s/n`；`slots_per_100_frames = 100*s/n` | 报告计数、每帧、每 100 帧、差异与相对下降 |
| positive candidate frames / slots | 同义于 surviving candidates in positive frames | 报告计数与每帧 |
| positive ref-hit frame | 帧至少有一个候选的 `risk_type ∈ reference_risk_types`；`refhit_frames/n` | 报告帧数/率；`refhit_slots` 为命中参考类型的候选槽数 |
| positive ref-hit slots | 命中参考类型的候选槽总数；`refhit_slots_per_frame`、`per_100_frames` | 报告计数、每帧、每 100 帧、相对下降、drop pp |
| positive any-candidate frame | positive 帧中应用 arm 后仍有 ≥1 个候选的帧比例 | 与 baseline 的差（pp）及危害 McNemar |
| miskill（误杀） | baseline 有候选而 arm 后无候选的 positive 帧数 / baseline 有候选的 positive 帧数；baseline 误杀率定义为 0 | `killed_frames`、`mis_kill_rate_arm`、`mis_kill_rate_increase_pp` |
| 相对下降 | `1 - arm_rate/base_rate`（或槽 `1 - arm_slots/base_slots`） | 点估计；bootstrap 95% CI **仅描述性** |
| 差异 CI | 帧级配对 percentile bootstrap：`B=5000`，`seed=20261219`，同一重采样索引贯穿所有 arms；取 2.5/97.5 百分位 | `normal.bootstrap.*`、`positive.bootstrap.*`；**不用于 pass/fail** |
| 精确 McNemar | 配对二值向量：`n11,n10(base1 arm0),n01(base0 arm1),n00`；`p_one_sided_greater = P(X≥n10 ∣ X~Bin(n10+n01,0.5))` | normal 用于下降证据（要求 `<.05`）；positive 用于危害证据（要求 `>.05`） |
| unavailable / unable / abstain | 系统级：HTTP status != 200、guard_status != ok、pipeline 异常等导致无有效帧；在线下门控之前测量，R1 不改变它 | 每集 unavailable/attempted ≤10%；注意它**不等于**删除候选后的系统 abstain 状态，后者未重新推导（见 §8） |
| 人审负担（代理） | 存活候选槽数/帧、每 100 帧（候选槽越少→下游人审/规则重入负担越小） | 仅代理，非实际人审队列重算 |

---

## 2. 数据要求、纳入/排除、标签与仲裁、一次锁定

### 2.1 数据硬要求

| 数据集 | 最低（脚本硬门） | 目标/建议 | 要求 |
|---|---|---|---|
| 独立 normal | **≥60 有效帧**（`sample_size_normal_ge_60`） | 80–100 有效帧 | 全新采集、与 `normal30`/`dev8` 图像与 ID 不重叠；来源/策展确认无目标风险；建议包含分布外正常场景：干净玻璃器皿、无标签玻璃器皿、人员非危险作业、普通 Lab 台面、非试剂容器等 |
| 独立 positive | **≥20 有效帧**（`sample_size_positive_ge_20`） | 30 有效帧 | 全新采集、与 `normal30`/`dev8` 不重叠；每条有可核验 reference risk types 与 `coverage_tags`；**必须覆盖** `ppe` ≥3 帧、`absent_label_reagent` ≥3 帧、`spill` ≥3 帧 |
| positive 其他建议覆盖（非脚本硬门，但影响解释） | — | 尽可能各 ≥2–3 帧 | `flammable_near_heat`、`food_or_drink`、`packaging_damage`、`container_bulging`；`reagent_management` 中 label 为 `readable` / `illegible` 的阳性；以及 `spill_or_obstruction` 的阳性（脚本 coverage 用 `spill` 标签） |
| 两集关系 | `no_normal_positive_overlap`：ID 交集为空；`no_duplicate_sample_ids` | 图像内容也需去重 | normal 与 positive ID 集合不相交；各自无重复 sample_id；同一 raw 响应文件 hash/内容不得同时进入两集 |
| 可用性 | 两集 unavailable/attempted ≤10% | — | attempted = valid + unavailable（脚本口径）；HTTP 400/异常等计入；若 >10% 则整个数据集 `NOT_VALIDATED`，不得只保留“成功”子集 |

> 当前 r743 dev 正例只有 4 帧/臂（A4 prior 与 GLM shadow），且是 source-reference 并非金标；没有 `ppe_missing` 正例、没有 absent-label reagent 正例、没有 packaging/bulging 正例。这正是为什么必须新采集 ≥20–30 正例、覆盖 ppe/absent-label reagent/spill 并做独立复核。

### 2.2 纳入标准（inclusion）

1. 数据在**协议与脚本 hash 锁定之后**新采集/新运行；帧属于预定义来源批次，不在 `normal30`、`dev8`、也不在 r743 任何回放/候选集合中。
2. 帧有稳定 `sample_id`（来源+帧/图 ID），并保存源图像/响应 provenance（来源、采集日期、模型/prompt 版本、raw response 或候选特征生成脚本版本）。
3. normal 帧：来源/用户/独立标注确认 **不含** 目标风险类型（`reference_risk_types=[]`）；不把模型自己的“无候选”当作 normal 标签。
4. positive 帧：参考风险类型至少 1 个，且全部在冻结的 `RISK_TYPES` 内；每条 positive 有 **reference 标签来源** 与 **coverage 标签**（`coverage_tags` 非空且覆盖层计数达标）。
5. 每条记录满足脚本输入形式之一（§6.3）：原始 `raw` 响应（`http_status=200`，`finish_reason` 默认 stop）或现成 baseline 候选特征（每候选含 `risk_type`、`max_confidence`、`bound_labels`），候选特征必须来源于冻结的 baseline 流水线。
6. 标签/仲裁在揭盲前完成并锁定；所有排除决定及原因在分析前写入数据清单。

### 2.3 排除标准（exclusion，分析前统一执行并计数报告）

- 与 `normal30` / `dev8` 任一帧 `sample_id` 或图像 hash/感知去重命中（重合即排除；不得“换 ID 重用”）。
- normal 与 positive ID 重叠（`no_normal_positive_overlap` 失败）；同一集内重复 `sample_id`（后续重复被脚本 `duplicates` 记录并丢弃；任何重复即使 gate 名单里也可能导致 `no_duplicate_sample_ids` 失败）。
- `http_status != 200`、`guard_status` 非 `ok`、`finish_reason` 非 stop 且按 fail-closed 处理、raw 缺失/空、pipeline 抛异常（计入 `unavailable`，不当作有效帧；>10% 使整个数据集无效）。
- positive 的 reference 缺失、空、或全部为未知类型（`unreferenced`；`positive_reference_complete` 失败）；positive 缺 `coverage_tags` 或覆盖层不足（`positive_coverage` 失败）。
- 候选特征非法：`risk_type` 不在 `RISK_TYPES`；`max_confidence` 非数值或不在 [0,1]；`bound_labels` 不是列表；label 不在允许集合 `("", "illegible", "readable", "absent")`。脚本会把这类帧计入 `unavailable`（`invalid_candidate_features:*`）。
- 标签仲裁未解决、来源记录与图像矛盾且无法裁决、图像损坏/不可判读的帧：在锁定前排除并记录。
- **禁止**：揭盲后因结果不理想而追加排除、重标、换阈值、换 coverage 或换风险类型。任何这类操作都是方案偏离（§5.3），只能作为探索性结果并在新数据上重做。

### 2.4 标签、参考标准与仲裁

| 对象 | 规则 |
|---|---|
| positive reference risk types | **来源参考（source-reference）** 优先：从 case/source 记录复制，不由模型输出倒推；在揭盲前冻结。若使用人工复核：≥2 名独立标注者，在**不看模型候选/不看 arm 输出**的条件下分别标注每帧的参考风险类型集合（可多标签）与 coverage 标签；分歧由预先指定的第三人/资深仲裁者裁决；记录原始一致率及（如可行）Cohen's κ。最终锁定版本用于评分；锁定后不得改动。 |
| normal 参考 | 来源/策展的“正常”断言 + 独立复核（至少 1 名不看模型输出者确认无目标风险）；若复核发现疑似风险，在揭盲前按预案排除或转 positive 并记录，不得带病纳入。严禁把“模型没报”当作 normal 金标。 |
| `coverage_tags` | 每条 positive 必须标注其覆盖层；至少 `ppe`、`absent_label_reagent`、`spill`；标签名按脚本 `REQUIRED_COVERAGE` 的精确字符串记录（可同时多标签）；一个帧可属于多个 strata。当前 r743 policy JSON 的 frame_roster **没有** `coverage_tags`，所以 dry-run 的 `positive_coverage` 失败（见 §7.5）；新数据必须补上。 |
| 候选 bound label 状态 | 评分直接使用冻结 baseline 流水线记录/派生的 `bound_labels`（raw 由 `run_pipeline` 产生；候选特征须带同一来源的 `bound_labels`）。人工复核 label 状态只作质量审计（建议抽 ≥20% 帧，报告与流水线一致率），不改 gate 输入；分歧记录为质量限制，不在同批数据上重训/改 cue。 |
| 参考命中（ref-hit） | 存活候选的 `risk_type` 与参考集合有交集即该帧 ref-hit；`refhit_slots` 统计命中参考类型的存活槽数。引用多标签时用集合交。 |
| 盲法/揭盲 | 标注/仲裁阶段不看模型输出与门控统计；数据清单、参考、coverage、排除规则锁定后，一次性运行评分脚本揭晓。分析者不得在锁定前看 positive 的 arm 结果。 |

> 诚实边界：若新数据仍只有 source-reference、没有独立仲裁，则只能记为“source-reference 验证”，不能称金标/临床级 ground truth；`PASS` 仍只是该参考标准下的预注册验证结论。

### 2.5 数据划分与一次性锁定（one-time lock）

- **单一批次、单一研究集**：normal 与 positive 为两个互斥队列，来自新采集；`normal30` / `dev8` 仅作 dev/dry-run，**永不进入**确认性分析，也不用于调 R1 阈值/cue/coverage。
- 锁定前完成：① 协议 md 定稿并冻结（本文件）；② 脚本 + 门控定义代码 hash（§6.1）；③ 数据 manifest：每文件路径、SHA256、帧 ID 列表、参考标签、coverage tags、排除清单、来源/采集时间、标注者/仲裁信息；④ 预先登记最终分析仅运行一次、固定 `--bootstrap 5000 --seed 20261219`。
- 锁定动作：把协议、脚本、数据 manifest/数据只读归档（或记录 SHA256 到独立锁定记录/时间戳），记录锁定时间；锁定后任何变更 = 方案修订（§5.3）。**不得**只挑部分帧、看结果后再分层/换指标。
- 一次揭盲/一次分析：对锁定数据只跑一次确认性评分；中间不看 p 值/CI 决定是否继续；若运行失败（技术错误），只允许修复不改变语义的 I/O/格式问题，并在报告中记录，不得重跑选“好看”的结果。若需修改任何 gate/阈值/指标/coverage/排除规则，必须升版本并在**全新的独立数据**上重做。

---

## 3. 样本量、功效与精确检验设计

### 3.1 主终点：精确 McNemar 设计敏感性（非当前数据的推断）

主检验是 normal 候选帧配对二值终点的**精确单侧 McNemar**：在 `b` 对不一致帧中，`X=n10`（baseline=1→arm=0）在 H0 下 `~Bin(n10+n01, 0.5)`；`p_greater=P(X≥n10)` 为下降证据。下面是**设计阶段**在给定基线候选帧率 `p0`、R1 后候选帧率 `p1` 下的解析功效示例（单侧 α=0.05；按精确二项式枚举，非脚本输出、非当前 dry-run 推断）：

| 假设基线率 p0 | 假设 R1 后 p1 | 相对下降 | n=60 功效 | n=80 功效 | n=100 功效 |
|---:|---:|---:|---:|---:|---:|
| 0.786（≈normal30 post-hoc） | 0.500 | 36.4% | 0.934 | 0.980 | 0.994 |
| 0.786 | 0.550 | 30.0%（阈值线） | 0.829 | 0.921 | 0.964 |
| 0.600 | 0.420 | 30.0% | 0.565 | 0.688 | 0.780 |
| 0.500 | 0.350 | 30.0% | 0.440 | 0.551 | 0.643 |
| 0.500 | 0.300 | 40.0% | 0.666 | 0.789 | 0.869 |

解读（设计决策依据）：

- `n=60` 的最低硬门只在 baseline 候选帧率较高（~0.79，接近 post-hoc normal30）且真实下降约 30%+ 时才有约 0.83–0.93 功效；若新独立集基线更低（如 0.5–0.6）则 `n=60` 功效不足（<0.7），`n=100` 仍有限（0.64–0.78）。因此**目标 80–100 帧**，并设置 `baseline_assay_sensitivity_normal_candidate_frame_rate_ge_30pct`：若 baseline 正常候选帧率 <30%，说明该批数据/基线“检测灵敏度”太低，不能据此声称 R1 有价值，直接 `NOT_VALIDATED`。
- 上述功效是设计参考，不进入脚本 pass/fail；实际结论以锁定数据的精确 McNemar 与预注册阈值为准。
- 两阶段（先固定 H1 单侧 α=0.05 的精确检验，再以 H2 作为 gatekept secondary）**不做 α 分割**；若未来想增加其他终点/亚组，必须另立新预注册，不能在本数据上追加。

### 3.2 positive 护栏：小样本精确界与“非劣性”边界

- `n_positive=20–30` 是 R1 护栏的最低/目标量级；脚本**不是**做 formal non-inferiority 检验，而是 harm screen：ref-hit 帧/槽及 any-candidate 帧的下降不得超过 5pp，且配对精确 McNemar 危害方向不得显著（单侧 p>0.05），误杀率不得超过 5pp。
- 小样本的诚实边界：即使 0 个损失，二项精确上界也远宽于 5pp。以 0/n 为例：n=20 时两侧 95% Clopper–Pearson 上界约 **16.84%**（单侧约 13.91%）；n=25 两侧约 13.72%；n=30 两侧约 **11.57%**（单侧约 9.50%）。因此本协议**不能证明**“真实损失 ≤5pp”，只能说“在 n≥20–30 下没有观察到超过 5pp 的下降且危害检验不显著”。PASS 的解释必须带这句话。
- 这也是 positive 护栏阈值取 5pp（宽松于 formal NI 的 5pp 证明要求）并要求报告原始分子/分母、Wilson/CP 区间、逐帧损失明细的原因。若新数据出现任何 ref-hit 丢失，报告中必须列出 `sample_id`、参考类型、丢失候选与 label 依据。

### 3.3 精确/区间方法汇总

- 比例区间：Wilson 95%（`_wilson`）与精确 Clopper–Pearson 95%（`_clopper_pearson`，Beta 分位数值反演）；均报告。
- 配对检验：精确 McNemar（二项尾概率；不使用卡方近似）；主 normal 下降证据与 positive 危害 screen 都只用精确 p 值。
- 差异/相对下降区间：帧级配对 percentile bootstrap（5000 次、seed 20261219、同重采样索引同臂配对）；用于展示不确定性，**不用于判 PASS/FAIL**。样本极小（如 n=4）时区间退化（如 [0,0]），不可解释为无风险。
- 显著性判据仅：H1 normal 候选帧单侧精确 McNemar `p<0.05`；positive 两个危害 McNemar 单侧 `p>0.05`；其余为预注册合取阈值/描述统计。

---

## 4. 有效性/质量门（validity gates）与评分逻辑

脚本 `_validity_gates()` 在每次评估时检查以下 11 项；**全部通过**才允许进入 PASS/FAIL 判定；任一失败或 `--dry-run` → H1/H2 均 `NOT_VALIDATED`。

| gate key | 通过条件 | 当前 dry-run（normal30, pos_a4） |
|---|---|---|
| `not_dry_run` | 非 `--dry-run` | **FAIL**（dry-run 强制不是验证） |
| `sample_size_normal_ge_60` | `n_normal_valid ≥ 60` | **FAIL**（28） |
| `sample_size_positive_ge_20` | `n_positive_valid ≥ 20` | **FAIL**（4） |
| `positive_reference_complete` | positive `unreferenced` 行数 = 0 | PASS（0） |
| `positive_coverage` | 无缺失 `coverage_tags` 行，且计数 `ppe≥3`、`absent_label_reagent≥3`、`spill≥3` | **FAIL**（0 tags；4 行缺失；policy JSON 无 coverage 字段） |
| `no_normal_positive_overlap` | normal 与 positive sample_id 交集为空 | PASS |
| `no_duplicate_sample_ids` | 两集 `duplicates` 均为空 | PASS |
| `unavailable_rate_normal_le_10pct` | `unavailable/attempted ≤ 0.10` | PASS（0/28） |
| `unavailable_rate_positive_le_10pct` | `unavailable/attempted ≤ 0.10` | PASS（0/4） |
| `baseline_assay_sensitivity_normal_candidate_frame_rate_ge_30pct` | baseline candidate-frame rate ≥ 0.30 | PASS（0.785714） |
| `baseline_assay_sensitivity_positive_refhit_rate_ge_50pct` | baseline ref-hit frame rate ≥ 0.50 | PASS（0.75；但 pos_sh 0.25 → **FAIL**） |

补充：

- `unavailable` 来源：HTTP status 非 200、guard_status 非 ok、raw pipeline 异常、非法候选特征等；`attempted = valid + unavailable`（不含被去重/未引用过滤掉的行）。
- 对 positive 的 coverage，脚本要求**每条** positive 行都有非空 `coverage_tags`（缺失任意一条即 `rows_missing_coverage_tags` 非空而失败），并且 `ppe/absent_label_reagent/spill` 三个层计数均 ≥3。
- `positive_reference_complete` 失败时，未引用行不进入有效 positive 分母（被跳过），同时 gate 置失败，整体 `NOT_VALIDATED`。
- 有效性门与 effect/guard criteria 是两阶段：先 gates，后 criteria；输出 JSON 两者都保留，便于审计。

---

## 5. 停止规则、成功/失败阈值与偏差声明

### 5.1 停止规则（预注册，不得选择性继续）

1. **锁定前/运行前停止（NOT_VALIDATED）**：出现任一情形则不进行确认性解释，报告 `NOT_VALIDATED` 并停止本轮：未完成 hash 锁定；数据非新独立（含 normal30/dev8）；`--dry-run`；样本量不足（normal<60 或 positive<20）；coverage 不足/缺失；positive reference 不完整；ID 重叠/重复；不可用率 >10%；baseline assay sensitivity 不达标；标签尚未仲裁锁定。此时不得宣称 PASS；如要补救只能新采集数据/新版本重锁，**不能**对同批锁定数据换排除规则或调阈值后重跑。
2. **一次性分析、无 optional stopping**：锁定后只做一次确认性评分；不看 interim p/CI；不因结果“差一点”而追加样本、延长、换 seed、换 bootstrap 次数或换终点。任何重复运行仅允许为不改变语义的技术复现，并在报告中说明；以锁定后首次完整运行为准。
3. **安全性立即停止（H1/H2 FAIL）**：任一 positive 护栏不通过（ref-hit 帧下降 >5pp、ref-hit 槽下降 >5pp/100 帧、any-candidate 帧下降 >5pp、对应危害 McNemar 单侧 p≤0.05、误杀率上升 >5pp）→ H1 `FAIL`，立即停止该门控的确认性推进；**不得**转向 H2 或挑子集“挽救”。
4. **H1 失败即停止次级解释**：H1 FAIL → H2 `NOT_TESTED`；H1 PASS 才看 H2；H2 FAIL 表示 `R1+C_cap1` 未获确认性支持，但 H1（R1）仍可按协议报告 PASS，两者不得混写。
5. **成功也仅到“验证通过”为止**：H1 PASS（以及可选 H2 PASS）只表示在锁定独立集上满足预注册阈值；**不是**上线/验收/默认变更；任何产品化动作（shadow-only 实现、配置、默认、用户可见）仍需单独审批。若需后续迭代/调参，必须重新预注册、用新数据，不得复用本轮锁定集。

### 5.2 阈值一览（与脚本 `THRESH` 一致）

| 参数（脚本 `THRESH` key） | 值 | 用途 |
|---|---:|---|
| `normal_frame_relative_reduction_min` | 0.30 | H1/H2 normal 候选帧相对下降 ≥30% |
| `normal_slot_relative_reduction_min_h1` | 0.20 | H1 normal 候选槽相对下降 ≥20% |
| `normal_slot_relative_reduction_min_h2` | 0.40 | H2 normal 候选槽相对下降 ≥40% |
| `positive_refhit_frame_drop_max_pp` | 5.0 | positive ref-hit 帧下降 ≤5pp |
| `positive_refhit_slot_drop_max_pp` | 5.0 | positive ref-hit 槽下降 ≤5pp/100 帧 |
| `positive_anycandidate_frame_drop_max_pp` | 5.0 | positive any-candidate 帧下降 ≤5pp |
| `positive_miskill_rate_increase_max_pp` | 5.0 | positive 误杀率上升 ≤5pp |
| `unavailable_rate_max` | 0.10 | 两集不可用率 ≤10% |
| `baseline_normal_candidate_frame_rate_min` | 0.30 | baseline normal 候选帧率 ≥30%（assay sensitivity） |
| `baseline_positive_refhit_rate_min` | 0.50 | baseline positive ref-hit 帧率 ≥50%（assay sensitivity） |
| `alpha_one_sided` | 0.05 | 主终点与危害 McNemar 单侧 α |

### 5.3 预注册偏差声明与当前实施补丁

- **预注册偏差声明**：R1、H1/H2、阈值、coverage 三层与护栏指标都是基于 r743 已看过的 `normal30`/`pos4` post-hoc 结果设计的；因此这些设定本身带有 post-hoc 选择偏差/研究者自由度风险，只能通过**冻结 + 新独立数据 + 一次锁定分析**来获得确认性证据。当前 dry-run 仍然使用同一批已看过数据，**不提供**任何独立证据、不能估计泛化 FPR、不能当作验证。凡本协议未预先指定的分析（其他 gate、子组、不同阈值、不同模型/prompt、改变 coverage 定义）均为探索性，不得作为确认性结论。
- **预锁定实施补丁（非协议语义变更）**：首次 dry-run 执行时，脚本在 `a4_r1_prereg_eval.py::_frame_rows()` 处出现 `KeyError: 'baseline'`（normal 行用 `base` 键，而 `evaluate/_bootstrap` 按 arm 名取 `baseline`）；补齐 normal 行的 `baseline` 别名后，继续执行又出现 `KeyError: 'base'`（positive 行由 `for arm in ARMS` 生成 `baseline`，而 helper 读 `base`）。做了两处**仅增加别名键**的最小补丁：normal 行同时写 `base` 与 `baseline`；positive 行在循环后 `row["base"] = row["baseline"]`。**未改变**任何 gate 定义、阈值、指标公式、输入归一化、结果字段或判定逻辑；补丁后 `python -m py_compile` 通过，dry-run 在 §7 与已知 post-hoc 数字逐项一致。该补丁发生在独立数据到位前，属于预锁定实现修复，脚本新 hash 已在本文件首部登记；不是结果驱动的阈值变更。
- **其他偏差**：目前无。后续若对已锁定协议/脚本/数据/仲裁/coverage/排除规则做任何修改：必须在揭盲前升版本并重新冻结；若发生在揭盲后，必须在结果报告中作为 deviation 明确列出（时间、原因、影响），该结果不得作为本轮确认性验证；涉及数据/default/blind 的改动一律禁止或需单独审批。
- **dry-run 不是偏差分析，是开发自检**：它验证脚本可执行、数字与 r743 一致、dry-run 强制 `NOT_VALIDATED`、JSON 输出与 gate 机制正常；不进入确认性推断。

---

## 6. 评分脚本、输入格式与可复现执行

### 6.1 文件与 hash 清单

| 文件 | SHA256 | 说明 |
|---|---|---|
| `scripts/a4_r1_prereg_eval.py` | `7b3de244b5cda9039460db3132a279d94b252ba3b038828f9c21e297e1fad40f` | 本协议评分器（含 §5.3 预锁定别名补丁）；`--help` 可查 CLI |
| `scripts/a4_normal_candidate_policy_r743.py` | `9d4bb3f24c712da62bdb51f08ade2d679945e18d072dc154ea79f6d4630a558d` | 门控定义源（`run_pipeline`、`LABEL_NONEMPTY`、`REAGENT`、`RISK_TYPES`、`CONF_THRESHOLD=0.7`）；脚本 import 它 |
| `reports/fusion/a4_normal_candidate_policy_r743.json` | `c11b4ad75323a8e785d188e9230528a42ffdd3e21dad106cd1a0ea5d6d4c0f8c` | dry-run 输入（r743 policy JSON；`normal30` 28 帧、`pos_a4` 4 帧、`pos_sh` 4 帧） |
| `reports/fusion/a4_r1_preregistration_r745.json` | 原样脚本输出 `3f4d8371cb72f41f57df16dbcf46a63157fe4c77019009810044416eba056f21`；追加 `preregistration_update_r745` 注记后 `a0fd39b18024d1fb9d76d818fb7272c58aea06a288a484f043b6f41fa0eea63a` | 本次 R1 dry-run 主输出（pos_a4；`verdict=NOT_VALIDATED`；schema `a4-r1-prereg-eval-v1`；生成于 `2026-12-19T12:06:38Z`）。追加注记只记录用户 7 条口径/R1 deprecated/v2 草案，不改评估语义；JSON 为**历史 R1 数字，不适用 2A** |
| `reports/fusion/a4_r1_preregistration_r745.md` | 本文件（自身 hash 记录在交接/最终消息中） | 预注册协议 + dry-run 校验报告 |
| `reports/fusion/a4_normal_candidate_policy_r743.md` | — | r743 post-hoc 背景报告（只读引用，未改） |

> 评分器运行时的 `study.evaluator_sha256` 与 `study.gate_definition_sha256` 会记录实际 hash；确认性运行后应核对与锁定清单一致。输出 JSON 还记录输入文件路径/SHA256、`thresholds`、`validity_gates`、各臂与比较、bootstrap、`criteria`、`multiplicity`、`limitations`。

### 6.2 命令示例

**A. 原 R1 协议的未来独立数据确认性运行示例（尚未执行；历史用途）**

> **注意**：R1 已因用户 2A 冲突而 `DEPRECATED / REQUIRES REDESIGN`；以下命令仅展示若将来仅作历史 R1 对照/脚本复现时如何跑，**不得作为当前 2A 下的验证/部署运行**。v2 reagent gate 需要另写规格、评分器并重新预注册，不能用本脚本/本节阈值直接评价。

```bash
cd D:/XHHinfo/projects/lab-safety-agent-v0.1
python scripts/a4_r1_prereg_eval.py \
  --normal-jsonl <LOCKED_NORMAL.jsonl> \
  --positive-jsonl <LOCKED_POSITIVE.jsonl> \
  --positive-refs <LOCKED_POSITIVE_REFS.json> \
  --normal-tag normal30 --positive-tag pos_a4 \
  --bootstrap 5000 --seed 20261219 \
  --output reports/fusion/a4_r1_prereg_validation_result_r745.json \
  --summary
```

- 说明：`--normal-tag`/`--positive-tag` 仅当输入是 policy JSON 时生效；JSONL/JSON 记录统一以 `reference_risk_types` 字段为准（或用 `--positive-refs` 补 reference）。`--output` 路径为示例，确认性运行时应写入新的、锁定命名的结果文件，**不要覆盖**本次 dry-run 的 `a4_r1_preregistration_r745.json`。
- 脚本对完成的评估（含 PASS/FAIL/NOT_VALIDATED）正常退出码为 0，verdict 以输出 JSON 的 `verdict` / `verdict_reason` 为准；输入错误/参数错误才会非零退出。确认性运行前先用 `--dry-run` 在临时副本上做一次 I/O 冒烟（永远 `NOT_VALIDATED`），不得以冒烟替代锁定运行。

**B. 本次 dry-run（已执行；post-hoc，不是验证）**

```bash
python scripts/a4_r1_prereg_eval.py \
  --normal-jsonl reports/fusion/a4_normal_candidate_policy_r743.json \
  --positive-jsonl reports/fusion/a4_normal_candidate_policy_r743.json \
  --normal-tag normal30 --positive-tag pos_a4 \
  --dry-run --bootstrap 5000 --seed 20261219 --summary \
  --output reports/fusion/a4_r1_preregistration_r745.json

# 敏感性：GLM shadow 正例（pos_sh；只跑摘要，未另存仓库文件）
python scripts/a4_r1_prereg_eval.py \
  --normal-jsonl reports/fusion/a4_normal_candidate_policy_r743.json \
  --positive-jsonl reports/fusion/a4_normal_candidate_policy_r743.json \
  --normal-tag normal30 --positive-tag pos_sh \
  --dry-run --bootstrap 5000 --seed 20261219 --summary
```

**C. 合成小测试（零 API、临时目录；仅验证 JSONL/coverage/非 dry-run 路径，不是证据）**

- 构造 60 条 normal（均 `reagent_management`、`bound_labels=[""]`、`max_confidence=0.8`）与 20 条 positive（`reference_risk_types=["reagent_management"]`、`coverage_tags` 按 `ppe`/`absent_label_reagent`/`spill` 轮转各覆盖约 7 帧、候选 `bound_labels=["readable"]`）；结果：`--dry-run` 时 `NOT_VALIDATED`、唯一失败门 `not_dry_run`；去掉 `--dry-run` 时 `PASS`（H1/H2 均 PASS）。说明 JSONL 输入、coverage 门、非 dry-run 判定分支可执行；这些合成数字**不构成任何真实证据**，未写入仓库。

### 6.3 输入格式（脚本 docstring 的精确契约）

**形式 1：raw 响应（优先；若 `raw` 非空则忽略候选特征）**

```json
{"sample_id": "x", "raw": "<model response text>", "http_status": 200,
 "finish_reason": "stop", "reference_risk_types": ["..."],
 "coverage_tags": ["ppe"]}
```

- `raw` 非空时脚本用 `run_pipeline({"raw": ..., "finish_reason": ...})` 重放 baseline；**没有** `http_status` 默认 200，没有 `finish_reason` 默认 `"stop"`（与 r743 一致）；`guard_status` 默认 `ok`；pipeline 异常/guard 非 ok → `unavailable`（fail-closed，不计为有效帧）。

**形式 2：现成 baseline 后候选特征（JSONL/JSON archive；字段 `candidates` / `candidate_features` / `after_candidates` 任一）**

```json
{"sample_id": "x", "http_status": 200,
 "reference_risk_types": ["reagent_management"],
 "coverage_tags": ["absent_label_reagent"],
 "candidates": [
   {"risk_type": "reagent_management", "max_confidence": 0.7,
    "bound_labels": ["", "illegible"]},
   {"risk_type": "ppe_missing", "max_confidence": 0.9, "bound_labels": [""]}
 ]}
```

- 候选字段：`risk_type` ∈ `RISK_TYPES`；`max_confidence`（或 `confidence`）∈[0,1] 数值；`bound_labels` 允许 `""`、`illegible`、`readable`、`absent`（也支持 `bound_objects` 的 `label` 或 `any_label_nonempty` 简写，见脚本 `_normalize_candidates`）；不允许未知 label/风险类型。
- 候选特征应直接来自冻结 baseline `guard→gateway→abstention(≥0.7)` 的 after 候选；脚本不再对候选特征重跑 baseline，因此必须保留产生它的流水线版本/provenance，防止把“改过的候选”混入。

**形式 3：policy JSON（r743 结构：`candidate_roster` + `frame_roster`）**

- 脚本按 `--normal-tag` / `--positive-tag` 取 `frame_roster` 中 `tag` 等于该值的帧，并从 `candidate_roster` 按同 tag + `sample_id` 拼候选；`reference_risk_types` 取 `frame_roster` 的对应字段。当前 `normal30` 28 帧、`pos_a4` 4 帧、`pos_sh` 4 帧；r743 frame roster **不含 coverage_tags**，故只适合 dry-run，不可用作独立确认性输入。

**reference / coverage 约定**

- positive 的 reference：优先用行内 `reference_risk_types`（或 `reference`），否则从 `--positive-refs` 读取；支持三类结构：`{"positive_references": {sid: [...] 或 {reference_risk_types: [...]}}}`、probe report 的 `samples[group="positive"]`、普通 `sid→list` mapping（见 `_load_refs_map`）。只保留 `RISK_TYPES` 内类型；空/缺失 → `unreferenced`。
- normal 行内的 reference 会被忽略（normal 不作为 positive 评分）；positive 必须带 `coverage_tags`（或 `coverage`）且非空，覆盖层计数满足 §4。
- 每条记录应有稳定 `sample_id`；缺失时脚本会生成 `__row_i__`，确认性数据**禁止**依赖自动生成 ID。

### 6.4 输出与判定解读

- `verdict` ∈ `PASS` / `FAIL` / `NOT_VALIDATED`；`mode.label` 在 dry-run 时为 `POST_HOC_DRY_RUN_NOT_VALIDATION`，否则为 `PREREGISTERED_EVALUATION_IF_ALL_VALIDITY_GATES_PASS`。
- `criteria.H1_primary_R1_vs_baseline` 与 `criteria.H2_secondary_R1_C_cap1_vs_baseline` 各有 `verdict`、`reason`、`checks`（逐条 observed/threshold/pass）、`failed_checks`、`criteria_met_descriptively`。
- `normal.arms` / `positive.arms` 给出三臂点数与 Wilson/CP；`comparisons` 给出相对下降/drop pp/精确 McNemar；`bootstrap` 给出配对 CI；`validity_gates` 给出逐门与 `failed_gates`；`multiplicity`、`limitations` 随 JSON 一并输出。
- 解读纪律：先看 `mode.dry_run` 与 `validity_gates.all_pass`；若 `verdict=NOT_VALIDATED` 或 `dry_run=true`，不得写“验证通过/PASS/有效/验收”。即使 `verdict=PASS`，也仅限“独立锁定集、协议定义参考标准下的预注册验证”，不是产品验收或临床/监管结论。

---

## 7. Dry-run 校验（post-hoc dev；非验证、非验收；历史 R1 对照，不适用 2A）

> **标签固定**：本节所有结果均为 `POST_HOC_DRY_RUN_NOT_VALIDATION`，输入是 r743 已经看过的 `normal30` 与 `pos4`（A4 prior `pos_a4`、GLM shadow `pos_sh`）；脚本强制 `verdict=NOT_VALIDATED`。这里只验证评分脚本可执行、输出结构完整、数字与 r743 已知 post-hoc 一致。**不得**引用为独立验证、验收或 FPR 改善。**且 R1 已因用户 2A 冲突而 deprecated；以下全部为历史 R1 数字，不适用 2A，不能作为当前规则方向的验证或部署依据（见 §0-A）。**

### 7.1 运行设置与输入

- normal：`reports/fusion/a4_normal_candidate_policy_r743.json`，tag `normal30`：attempted 28、valid 28、unavailable 0、duplicates 0；baseline candidate frames 22。
- positive（主）：同 JSON，tag `pos_a4`（A4 prior）：attempted 4、valid 4、unavailable 0、`unreferenced_rows=[]`、duplicates 0；references 来自 frame_roster（4 帧 source-reference：`reagent_management`、`flammable_near_heat`、`food_or_drink`、`spill_or_obstruction`）；`coverage_tags` 缺失（r743 policy JSON 无此字段）。
- positive（敏感性）：同 JSON，tag `pos_sh`（GLM shadow，另一模型 prior）：attempted 4、valid 4、unavailable 0、未引用 0；`coverage_tags` 缺失；baseline 仅 3 个候选帧、1 个 ref-hit。
- 参数：`--bootstrap 5000 --seed 20261219`；`--dry-run`；主输出保存 `reports/fusion/a4_r1_preregistration_r745.json`；`pos_sh` 输出仅到临时目录摘要/JSON，不写仓库。
- 输入 SHA256：`c11b4ad75323a8e785d188e9230528a42ffdd3e21dad106cd1a0ea5d6d4c0f8c`；脚本 SHA256：`7b3de244b5cda9039460db3132a279d94b252ba3b038828f9c21e297e1fad40f`；门控定义 SHA256：`9d4bb3f24c712da62bdb51f08ade2d679945e18d072dc154ea79f6d4630a558d`。

### 7.2 normal30 结果（三臂）

| arm | candidate frames | candidate-frame rate | slots | slots/frame | slots/100 frames | 候选帧相对下降 | 候选槽相对下降 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline`（D_existing） | **22/28** | 0.785714（78.57%） | **28** | 1.000000 | 100.0 | — | — |
| `r1`（F_reagent_label_nonempty） | **14/28** | 0.500000（50.00%） | **19** | 0.678571 | 67.857143 | **36.36%**（−8 帧） | **32.14%**（−9 槽） |
| `r1_cap1`（R1+C_cap1） | **14/28** | 0.500000（50.00%） | **14** | 0.500000 | 50.0 | **36.36%**（−8 帧） | **50.00%**（−14 槽） |

- 配对精确 McNemar（normal 候选帧，baseline→arm）：`n11=14, n10=8, n01=0, n00=6, discordant=8`；`p_one_sided_greater = 0.00390625`（`<0.05`），`p_two_sided_exact = 0.0078125`。R1 与 R1+C_cap1 的帧级 0/1 向量相同（cap1 不改变“是否至少有一个候选”），故两者帧检验相同。
- 比例区间（描述性）：baseline candidate-frame 78.57%，Wilson 95% [60.46%, 89.79%]，精确 CP 95% [59.05%, 91.70%]；R1/R1+C_cap1 50.00%，Wilson 95% [32.63%, 67.37%]，CP 95% [30.65%, 69.35%]。
- 配对 bootstrap 95%（5000 次；**仅描述性，不参与阈值判定**）：
  - R1：candidate-frame rate diff 95% CI [−0.464286, −0.142857]；候选帧相对下降 95% CI [0.166667, 0.576923]（16.67%–57.69%）；slots/frame diff [−0.5, −0.142857]；候选槽相对下降 [0.157854, 0.521739]（15.79%–52.17%）。
  - R1+C_cap1：candidate-frame rate diff [−0.464286, −0.142857]；候选帧相对下降 [0.166667, 0.576923]；slots/frame diff [−0.75, −0.285714]；候选槽相对下降 [0.333333, 0.655172]（33.33%–65.52%）。
  - 注意 n=28 下 CI 较宽，且区间是描述性的；PASS 判定只用上表点估计 + 精确 McNemar + 固定阈值。

### 7.3 Pos-A4（A4 prior）结果（三臂）

| arm | candidate frames | candidate slots | ref-hit frames | ref-hit slots | ref-hit slots/frame | ref-hit 帧 drop | ref-hit 槽 drop /100 帧 | any-cand 帧 drop | 误杀率（↑） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `baseline` | **4/4** | **7** | **3/4** | **3** | 0.750000 | — | — | — | 0（分母 4） |
| `r1` | **4/4** | **7** | **3/4** | **3** | 0.750000 | **0.0 pp** | **0.0 pp** | **0.0 pp** | **0.0 pp**（killed 0/4） |
| `r1_cap1` | **4/4** | **4** | **3/4** | **3** | 0.750000 | **0.0 pp** | **0.0 pp** | **0.0 pp** | **0.0 pp**（killed 0/4） |

- 精确 McNemar（ref-hit 帧；baseline→arm）：`n11=3, n10=0, n01=0, n00=1, discordant=0`；`p_one_sided_greater=1.0`（无损失）。any-candidate 帧：baseline 与 arm 均为 4/4 候选帧，`n11=4, n10=0, n01=0, n00=0, discordant=0`，`p_one_sided_greater=1.0`。误杀率：baseline 候选帧 4，killed 0，arm/基线均为 0。
- 结论：在 A4 prior 这 4 帧上 R1 与 R1+C_cap1 均保持 4/4 候选帧、3/4 ref-hit、3 个 ref-hit 槽；R1 槽 7→7，R1+C_cap1 槽 7→4（仅压缩非命中/多余槽，命中槽数保持 3）。bootstrap 差异 CI 均为退化的 [0,0]（n=4 无信息量，**不可**解释为“证明无损”）。
- 解释边界：只有 4 帧、source-reference 非金标，且 ehs_044 本来 baseline 就无候选（3/4 命中率上限）；不能称召回/非劣性/验收。

### 7.4 Pos-shadow（GLM shadow）敏感性结果（三臂）

| arm | candidate frames | candidate slots | ref-hit frames | ref-hit slots | ref-hit slots/frame |
|---|---:|---:|---:|---:|---:|
| `baseline` | **3/4** | **3** | **1/4** | **1** | 0.25 |
| `r1` | **3/4** | **3** | **1/4** | **1** | 0.25 |
| `r1_cap1` | **3/4** | **3** | **1/4** | **1** | 0.25 |

- 三臂均无变化（候选帧 3/4→3/4→3/4，槽 3→3→3，ref-hit 1/4→1/4→1/4，hit 槽 1→1→1，killed 0）。R1/R1+C_cap1 均非劣于 baseline 的这 4 帧。
- `pos_sh` 的 validity gates 额外失败 `baseline_assay_sensitivity_positive_refhit_rate_ge_50pct`（observed 0.25 < 0.50）；且同样缺 coverage、样本量不足、dry-run。其 verdict 也是 `NOT_VALIDATED`。pos_sh 是 GLM-4V-Flash 另一模型 prior，仅作跨模型敏感性参考，不是独立验证；不同模型/ prompt 的 label/flag 分布已显示差异，R1 的泛化需独立数据另验。

### 7.5 有效性门与 verdict 的实际输出

主输出（pos_a4）`verdict = "NOT_VALIDATED"`，`verdict_reason = "validity/data gates failed: not_dry_run, sample_size_normal_ge_60, sample_size_positive_ge_20, positive_coverage"`。

| gate | pos_a4 结果 | pos_sh 结果 |
|---|---|---|
| `not_dry_run` | FAIL（强制） | FAIL（强制） |
| `sample_size_normal_ge_60` | FAIL（28） | FAIL（28） |
| `sample_size_positive_ge_20` | FAIL（4） | FAIL（4） |
| `positive_reference_complete` | PASS（0 unreferenced） | PASS（0） |
| `positive_coverage` | FAIL（required `{ppe:3, absent_label_reagent:3, spill:3}`；observed `{}`；4 行缺 tags） | FAIL（同；4 行缺 tags） |
| `no_normal_positive_overlap` | PASS（交集 `[]`） | PASS |
| `no_duplicate_sample_ids` | PASS（两集 duplicates `[]`） | PASS |
| `unavailable_rate_normal_le_10pct` | PASS（0/28） | PASS（0/28） |
| `unavailable_rate_positive_le_10pct` | PASS（0/4） | PASS（0/4） |
| `baseline_assay_sensitivity_normal_candidate_frame_rate_ge_30pct` | PASS（0.785714 ≥ 0.30） | PASS（0.785714） |
| `baseline_assay_sensitivity_positive_refhit_rate_ge_50pct` | PASS（0.75 ≥ 0.50） | **FAIL**（0.25 < 0.50） |

- 主输出 `criteria.H1_primary_R1_vs_baseline.verdict = "NOT_VALIDATED"`、`criteria.H2_secondary_R1_C_cap1_vs_baseline.verdict = "NOT_VALIDATED"`；两者 `criteria_met_descriptively=true`、`n_checks=9`、`failed_checks=[]`。`pos_sh` 同样 H1/H2 `NOT_VALIDATED` 且 `criteria_met_descriptively=true`、`failed_checks=[]`。
- 关键解读：**`criteria_met_descriptively=true` ≠ PASS**。因为 `validity_gates.all_pass=false`（dry-run、样本量、coverage 失败），verdict 被正确强制为 `NOT_VALIDATED`；这与脚本设计及 §1.3 判定表一致。任何把 dry-run 的 9/9 描述性符合写成“R1 验证通过”的表述都是错误的。
- 输出 `multiplicity` 字段记录：primary = H1 R1 vs baseline 单侧 α=.05 normal-frame exact McNemar + positive guard；secondary = H2 仅 H1 PASS 后层级 gatekeeping，不拆 α；其他指标 descriptive/co-primary 不另做显著性检验。`limitations`：离线候选门控、不重推 frame decision/human routing/abstain；人审负担代理；positive 护栏非正式 NI（0/30 损失 CP 上界 11.6%）；bootstrap 描述性、无 optional stopping；当前 dry-run 为 post-hoc 不能 PASS。

### 7.6 与已知 post-hoc 结果的逐项核对

| 已知 r743 post-hoc 数字 | 本次 dry-run 脚本输出 | 一致？ |
|---|---|---|
| normal30 候选帧 22→14（baseline→R1） | baseline 22/28 → R1 14/28 | ✅ |
| normal30 候选槽 28→19（baseline→R1） | baseline 28 → R1 19 | ✅ |
| Pos-A4 候选帧 4/4、槽 7/7、ref-hit 3/4 不变 | baseline/R1 均 4/4、7、3/4；R1+C_cap1 4/4、4、3/4 | ✅ |
| Pos-shadow 候选帧 3/4、槽 3/3、ref-hit 1/4 不变 | 三臂均 3/4、3、1/4 | ✅ |
| R1+C_cap1 normal 14/14（帧/槽） | R1+C_cap1 14/28 帧、14 槽 | ✅ |
| R1+C_cap1 Pos-A4 槽 4/7（ref-hit 3/4 不变） | R1+C_cap1 槽 4、ref-hit 3/4、hit slots 3 | ✅ |
| dry-run 是 post-hoc、不算验证 | `mode.label=POST_HOC_DRY_RUN_NOT_VALIDATION`，`verdict=NOT_VALIDATED`，failed gates 列入 | ✅ |

> 该表确认的是“评分器在现有 post-hoc 数据上复现了 r743 的已知数字”，**不是**独立数据验证；本节所有数字仍属于 post-hoc dry-run。

---

## 8. 解释边界、限制与“什么才算验证通过”

### 8.1 当前明确限制（必须随任何引用一起说明）

0. **用户 2A 冲突 → R1 不可当前使用（2026-12-19 晚更新，优先于以下历史 R1 限制）**：用户拍板的 2A 要求近看可见 label 缺失/破损/不可辨（非普通器皿/教学展示，含柜内清晰无标签瓶）**保候选/进规则**、远距/模糊转人审；原 R1 按记录 label 非空保留/否则删除，与 2A 直接冲突。R1 已 `DEPRECATED / REQUIRES REDESIGN`；原 H1/H2、阈值、dry-run 数字仅为历史 post-hoc 对照，不适用 2A，不得宣称 R1 validated/deployable；当前只有 v2 草案（未实现/未评分/未冻结预注册），见 §0-A。以下 1–8 为原 R1 历史限制，仍成立但只针对历史 R1。
1. **无独立数据**：截至目前没有新采集/锁定的独立 normal 或 positive 数据；`normal30`、`dev8` 正例（A4 prior / GLM shadow）均为已经看过的 post-hoc/dev 数据；本轮 dry-run 结果 `NOT_VALIDATED`。不得说“已独立验证”“FPR 已降低”“R1 已通过验收/可上线”。
2. **小样本与偏差**：normal30 仅 28 有效帧（30 执行，`commons_054/055` HTTP400 跳过），post-hoc 22/28 候选；正例仅 4 帧/臂，source-reference 非金标、非盲法；无 `ppe_missing`、无 absent-label reagent、无 packaging_damage/container_bulging 正例；不同模型（A4 prior vs GLM shadow）label 分布已有差异。因此当前数字不能估计泛化 FPR、召回、CI 的精度有限。
3. **coverage 缺口**：r743 policy JSON 的 `frame_roster` 无 `coverage_tags`，dry-run 的 `positive_coverage` 失败；未来独立 positive 必须显式提供 `coverage_tags`（`ppe` / `absent_label_reagent` / `spill` 各 ≥3），否则即使其他数字好也只能 `NOT_VALIDATED`。
4. **离线候选门控范围**：脚本只评估候选层的删除（R1/R1+C_cap1）；**没有**重新推导删除后的帧级决策（`rule_reentry_required` / `human_review` 路由）、abstention 状态或最终输出。人审负担只是存活候选槽数的代理；`unavailable/abstain` 是 guard/HTTP 系统级（在离线 gate 之前），R1 不改变它，不能拿它当作删除候选后系统 abstain 率。
5. **positive 护栏非正式 NI**：n=20–30 时 0 损失 95% CP 上界约 11.6%–16.8%（两侧；n=30 约 11.57%），远宽于 5pp；PASS 仅表示“未观察到 >5pp 下降且危害 McNemar 不显著”，不是证明了 ≤5pp 无损。若出现损失，应列明具体帧/参考类型/候选依据。
6. **R1 语义与 label 质量依赖**：R1 只按记录 label 状态过滤；`absent` 被保留；若模型/流水线 `bound_labels` 记录错误、prompt/语言/模型版本变化，空 label 的分布会变，R1 效果可能变。dry-run 不核验人工视觉 truth；建议确认性数据抽审 label 记录一致率并报告，但不得用抽审结果在同一数据上调 gate。
7. **post-hoc 阈值选择**：R1、H1/H2、阈值与 coverage 定义均受 r743 数据启发；冻结 + 新数据一次性确认才可减偏，但仍不是预注册之外其他终点（例如其他 gate/prompt、多模型、亚组）的证据。
8. **启动/部署边界**：即使未来 H1 PASS，也只是该预注册验证通过；是否 shadow-only 实现、是否改默认/配置、用户可见输出、是否用于生产，都需另行审批；不得自动改默认/blind/数据。

### 8.2 什么才算“验证通过”（确认性运行，尚未发生）

> **已被 §0-A supersede**：以下为**原 R1 协议**的验证通过条件，仅作历史记录；R1 与用户 2A 冲突、已 deprecated，即使未来按此跑出 PASS 也不能作为当前 2A 下的验证/部署依据，不得 claim R1 validated。当前需按 v2 reagent gate 重新写规格/评分器/预注册；以下清单不得用于 v2。

只有同时满足以下，才可在报告中写“独立锁定集上按 r745 预注册协议 H1 PASS（及/或 H2 PASS）”：

- [ ] 新独立数据集已按 §2 采集并**在揭盲前锁定**：与 normal30/dev8 无重叠、normal≥60（目标 80–100）、positive≥20（目标 30）、`ppe`/`absent_label_reagent`/`spill` 各≥3、reference 完整、无重复/重叠、不可用率 ≤10%；带完整 provenance、标签/仲裁记录与 `.sha256` 清单；
- [ ] 协议、评分脚本、门控定义、数据 manifest 的 hash 在锁定记录中一致，且确认性运行**不是** `--dry-run`；一次性运行 `--bootstrap 5000 --seed 20261219`（或预登记参数）；
- [ ] `validity_gates.all_pass == true`，且 `not_dry_run` 通过；baseline assay sensitivity 两门均通过（normal candidate-frame ≥30%、positive ref-hit ≥50%）；
- [ ] H1 的 9 个 check 全部 `pass=true`（normal 候选帧相对下降 ≥30%、精确 McNemar 单侧 p<0.05、normal 槽下降 ≥20%、positive ref-hit 帧/槽下降 ≤5pp、any-candidate 帧下降 ≤5pp、两项危害 McNemar p>0.05、误杀率上升 ≤5pp），`verdict="PASS"`；
- [ ] 若解释 H2：H1 必须 PASS，且 R1+C_cap1 满足帧/护栏 + normal 槽下降 ≥40%，`H2 verdict="PASS"`；否则只报 H1 PASS、H2 FAIL/NOT_TESTED；
- [ ] 报告随附原始计数、率及 Wilson/CP 95% CI、bootstrap 描述性 CI、精确 McNemar 表（`n11/n10/n01/n00`）、`failed_gates` 空、逐帧损失（如有）、数据锁定/偏差记录；并明确写入 §8.1 的所有边界（尤其 positive 护栏非正式 NI、离线门控、非验收）。

> 若任一有效性门失败：只能报告 `NOT_VALIDATED` + 具体失败门；若 H1 任一 effect/guard check 失败：`FAIL`，不得用“描述性看起来不错”改判。**dry-run 永远不是通过。**

---

## 9. 预注册锁定清单与交接

### 9.1 当前进度（截至本报告）

- [x] 冻结原 R1 门控/阈值/协议（本文件 md；**2026-12-19 晚已依用户 2A 追加 §0-A：R1 deprecated/requires redesign，原 H1/H2 仅历史**）
- [x] 可执行评分脚本 + 预锁定别名补丁 + `py_compile` 通过；`--help` 可见 §6 参数
- [x] 现有 `normal30` + `pos_a4`（以及 `pos_sh` 敏感性）dry-run：数字与 r743 已知 post-hoc 逐项一致；主 JSON 已保存；verdict 强制 `NOT_VALIDATED`；**保留为历史 R1 post-hoc 数字，不适用 2A**
- [x] 合成 JSONL/coverage/非 dry-run 路径冒烟（临时目录，不写仓库；仅验证执行路径，不是证据）
- [x] 记录用户 7 条口径（1A+006、2A+柜内清晰无标瓶、3B+刚熄≤15s、4B+试剂柜食品归 reagent_management、5A、6A+胀袋归 container_bulging、7A；全规则用户可调）→ §0-A；确认 R1 与 2A 冲突 → **R1 `DEPRECATED / REQUIRES REDESIGN`**，不 claim validated
- [ ] **v2 reagent gate 可执行规格 + 评分器 + 预注册定稿**（§0-A.3 仅草案；未实现、未评分；v2 覆盖层/阈值/停止线需重新设计并冻结）
- [ ] 新独立 normal ≥60–100 数据采集、锁清单（**待数据到位；数据量要求不变**）
- [ ] 新独立 positive ≥20–30 数据、仲裁 reference、按 v2 重设 `coverage_tags`（含近看 label 缺陷/柜内清晰无标签/不可见人审/readable 对照/ppe/spill/胀袋归 bulging 等）（**待数据到位**）
- [ ] 揭盲前 hash 锁定（v2 协议+评分器+门控+数据）与单次确认性运行（**待 v2 定稿和数据到位；不能复用本轮 R1 脚本/阈值作为当前验证**）
- [ ] 确认性结果报告（**未执行**；本轮没有任何 PASS/FAIL 的独立结论，R1 方向已 deprecated）

### 9.2 交付文件

| 文件 | 性质 | 说明 |
|---|---|---|
| `reports/fusion/a4_r1_preregistration_r745.md` | 新文件（本文件） | 预注册协议（§1–§6、§8–§9）+ §0-A 用户 7 条口径更新（R1 deprecated，v2 草案）+ 历史 R1 dry-run 校验（§7）+ 偏差/限定 |
| `reports/fusion/a4_r1_preregistration_r745.json` | 新文件（dry-run 输出 + 状态注记） | 脚本 `--dry-run` 实跑 JSON；schema `a4-r1-prereg-eval-v1`；原样输出 SHA256 `3f4d8371cb72f41f57df16dbcf46a63157fe4c77019009810044416eba056f21`，追加 `preregistration_update_r745` 后 `a0fd39b18024d1fb9d76d818fb7272c58aea06a288a484f043b6f41fa0eea63a`；**post-hoc, NOT_VALIDATED，历史 R1 数字，不适用 2A**，不是验证结果 |
| `scripts/a4_r1_prereg_eval.py` | 新文件（含上述 §5.3 两处别名补丁） | 零 API、只读输入、只写 `--output`；支持 raw/policy/特征 JSONL；§6.2 可复现；当前 SHA256 `7b3de244b5cda9039460db3132a279d94b252ba3b038828f9c21e297e1fad40f` |

- 未改：数据文件、default/配置、blind、既有 `a4_normal_candidate_policy_r743.*`、其他报告/脚本（含门控定义脚本/评分脚本语义未在 2A 更新中改动）；未 git commit/push；未调用任何 API。**2A 更新只改本报告 md 与在 JSON 追加状态注记，未改 `scripts/a4_r1_prereg_eval.py`**；原 R1 脚本/JSON 仅作历史对照，不适用 2A。
- 交接要点：① 用户 7 条口径与 2A 冲突见 §0-A：**R1 `DEPRECATED / REQUIRES REDESIGN`，不能作为主假设/部署，不 claim R1 validated；原 H1/H2/阈值仅历史；v2 reagent gate 仅草案（近看 label 缺失/破损/不可辨且非普通器皿/教学展示 → 保留候选/进规则；柜内清晰无标签瓶也算；远距/柜内模糊 → human_review；不得压掉 absent/illegible）**；② 数据量要求不变：独立 normal ≥60–100、positive ≥20–30，须新采集、与 normal30/dev8 不重叠、盲法/独立复核、一次锁定，按 v2 重设覆盖层；③ 历史 R1 dry-run 关键数字（仅历史、不适用 2A）：normal 22/28→14/28、28→19 槽，R1+C_cap1 14/28、14 槽；Pos-A4 4/4、7→7→4 槽、3/4 ref-hit 不变；Pos-shadow 3/4、3、1/4 不变；verdict `NOT_VALIDATED`，failed gates = `not_dry_run, sample_size_normal_ge_60, sample_size_positive_ge_20, positive_coverage`（pos_sh 另加 `baseline_assay_sensitivity_positive_refhit_rate_ge_50pct`）；④ 不要用 R1 脚本/阈值评价 2A 或 v2；v2 需另写规格/评分器并重新预注册；⑤ 当前独立数据未到，**无任何验收/上线结论**。
