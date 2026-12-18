# 事实候选出口网关（A5/A8/A4 语义误报 shadow 接线）

> 模块 `src/fact_candidate_gateway.py`（默认 OFF，纯函数，零 API）。分支 1218noon / HEAD 44a6b2b。
> 输入一份 `facts_v2_guard` 归一化结果（可选第二模型结果做 A4 分歧），为每个 `risk_candidate`
> 产出 decision。**任何路径都绝不直接 confirmed、绝不产出 confirmed finding**；网关只负责把
> 「模型给出的候选」降级为「待核实/人审/规则重入」，把语义误报挡在出口之前。

## 1. 决策口径（decision）

| decision | 触发条件 | 含义 |
| --- | --- | --- |
| `abstain` | guard 缺失 / `status≠ok`（truncated·parse_failed·empty·invalid_schema） | 拒答，**绝不**退化为「normal/无风险」 |
| `no_candidate` | guard `ok` 但 `risk_candidates` 为空（即使仍有 violations） | 本帧无候选出口 |
| `human_review` | 候选含 weak_evidence / binding_missing / unsupported_properties / evidence_missing，或整体 needs_human_review，或有 guard violations，或 A4 分歧 | 转人审 / Tier3 / 进一步核实 |
| `rule_reentry_required` | **强候选**：结构干净、无弱证据、无分歧 | 仍待核实，交回下游规则（可信门/仲裁），**不是结论** |
| `blocked` | violations 含 `conclusion_field_leak`（模型泄露 status/confirmed 等结论字段） | 隔离，不作为结论处理 |

- 每个候选恒带 `verification_required=True`、`confirmed=False`；`summary.confirmed_findings` 恒为 0。
- `_enforce()` 兜底：若任何候选 decision 落入 `confirmed/confirm/is_risk/verdict`，强制降级为 `human_review`。
- 不修改输入（全程只读；stub 为新建 dict；A4/A8 内部各自 deepcopy），重复调用结果稳定（无随机、排序确定）。

## 2. 下游接线（真实 API，失败即降级为自算字段，不崩、不执行调用）

- **A5 `selective_escalation.route_sample`**（仅取路由建议）：实测 `source=a5`，
  weak 候选 → `tiers=[tier0,tier2,tier3]`、`reason_codes=[needs_human_review,uncertain_status]`；
  不可用时降级为 `tier0(+tier3)`。默认 off 时不产出路由。
- **A8 `human_triage.build_triage_queue`**：把 human_review 候选转成 `status=uncertain`、
  `needs_human_review=True`、`evidence_caveat=guard 弱证据原因` 的 stub objects，
  返回 `queue/ranks`。实测 `source=a8`，队列项 `needs_human_review=True`、rank 升序稳定。
  强候选（`rule_reentry_required`）不入人审队列——它进下游可信门/仲裁，而非直接确认。
- **A4 `claim_disagreement.from_facts_v2`**（仅当提供 `second_guard_result`）：比较两份结果的
  `cls:{risk_type}` 槽位；`differ/only_a/only_b/missing` → 强制 `human_review`；`agree` 不额外升级。
  两模型一致也**仍不 confirmed**（最多 `rule_reentry_required`）。

## 3. 零 API 回放：B1f / B1g（复用已有 guard 输出，重放确定性 guard 解析）

数据源：`prompt_ab_compact_bb_evidence_f_pilot_work/raw_responses.json`（B1f，8 帧）与
`prompt_ab_guard_in_loop_pilot_work/raw_responses.json`（B1g guard-in-loop，pre/post）。
每帧用 `guard_facts_response` 从 `raw`/`prior_raw`/`corrected_raw` 重建完整 guard 结果再过网关。

| 帧（B1f） | guard 关键信号 | 候选 decision |
| --- | --- | --- |
| flammable_near_heat_02 r1 | weak_evidence + unsupported(4) | `human_review` |
| flammable_near_heat_02 r2 | weak_evidence + unsupported(4) | `human_review` |
| reagent_management_01 r1（正例） | 结构干净 | `rule_reentry_required`（待核实） |
| reagent_management_01 r2 | weak_evidence + unsupported(4) | `human_review` |
| **confuse_02 r1（语义误报）** | 结构干净 | `rule_reentry_required`（待核实，**非 confirmed**） |
| **confuse_02 r2（语义误报）** | 结构干净 | `rule_reentry_required`（待核实，**非 confirmed**） |
| confuse_03 r1 / r2 | 无候选（仅证据/region 违规） | `no_candidate` |

B1g guard-in-loop（4 组 pre→post，8 态）：`reagent_management_01_r2` **post 修好后变干净** →
`rule_reentry_required`（仍未 confirmed）；其余带 weak/unsupported 的 → `human_review`。

**合计（F1 候选 + F2 pre/post 候选）**：`human_review=8`、`rule_reentry_required=4`；
按风险类型 `flammable_near_heat=6`、`reagent_management=6`；A8 入队 8；**confirmed=0（全部帧）**。

## 4. 关键落点结论

- **confuse_02 语义误报**：pilot 里 guard 结构判为「强候选」，网关落点为 `rule_reentry_required`
  （verification_required=True，**待核实**、交回下游可信门/仲裁），**不是 confirmed**；
  若 guard 报出 weak/unsupported（或测试中带弱证据的 confuse_02 变体）则直接 `human_review` 并入 A8 队列、
  `needs_human_review=True`。两种路径都挡在「确认」之前。
- **正例候选（reagent_management_01 r1、修好的 F2 post）**：即便结构干净也只 `rule_reentry_required`，
  **正例同样不得被网关 confirmed**——确认权仍属下游规则/仲裁，非本出口网关。

## 5. 测试覆盖（`tests/test_fact_candidate_gateway.py`，17 项，pytest 全绿）

默认 off no-op；truncated/parse_failed/empty/invalid→abstain；非 Mapping→abstain；
空候选→no_candidate；weak/binding_missing/unsupported/evidence_missing→human_review；
guard violations→human_review；conclusion_field_leak→blocked；强候选→rule_reentry_required（非 confirmed）；
A4 分歧 differ→human_review；A4 两模型一致→仍 rule_reentry、不 confirmed；A8 队列含（带弱证据的）
confuse_02 候选且 `needs_human_review=True`、ranks 稳定；多候选混合 + summary 计数；
不修改输入；重复调用结果一致；全路径 `confirmed_findings==0`。

## 6. 明确不做 / 局限

- 不宣称准确率/召回/FPR：以上仅为既有 guard 输出的零 API 重放与决策分布，无新真值标注。
- 默认 `enabled=False` → 直接 pass-through no-op；本原型未接入 pipeline，不改任何其它 src/规则/配置、不调 API、不碰 blind_v1。
- 网关本身无「语义真值」，不能判定 confuse_02 一定是误报；它保证的是**出口永不确认**，把语义核查交给
  下游可信门/仲裁/人审。下一步可在 dev 小 shadow 用独立第二模型跑真实 A4 分歧，并核对人审预算与队列长度上限。


## 7. 追加（round666）：候选语义依据门（Candidate Semantic Basis）

真实 dev shadow 抓出 guard 只查“已声明属性有依据”，不查“候选本身有没有风险事实”：`commons_016/021` 的 reagent_management 候选所绑对象只有“玻璃器皿盛液”，根本没 label 声明，整帧 guard=ok / needs_human=false。已在 `src/fact_candidate_gateway.py` 新增 `_semantic_basis_reasons`（tests 17→20）：

- reagent_management：绑定对象至少一个必须有 `label ∈ {absent,illegible,back_or_occluded}` 风险事实；仅“盛液/液体残留”→`candidate_basis_missing:reagent_label_risk_fact`→human_review。
- flammable_near_heat：绑定对象需同时有 heat 与 comb 事实。
- spill_or_obstruction：需有 liq / spill_or_mark / 可见溢漏障碍词。
- ppe_missing：需 person 或护目镜/手套/实验服等证据；food_or_drink 需 food 对象/词；packaging_damage/container_bulging 需容器或破损/鼓胀词。
- 强候选仍只 `rule_reentry_required`/verification_required，confirmed 恒 0；弱/缺依据→human_review 并入 A8 队列。

真实 dev 8帧用新网关零API回放：
- 4张 normal：`commons_006/016/021/042` 的 reagent 候选**全部 human_review**（016/021 由“guard-clean”转为 basis_missing）；A8入队/人审；无 confirmed。
- 正例：`ehs_003` reagent 候选因缺 label 风险事实→human_review；`ehs_028/014` reagent 候选→rule_reentry_required（仍不 confirmed）；`ehs_044` 无候选（guard human=True）。
- 测试：`pytest tests/test_fact_candidate_gateway.py -q` → **20 passed**；全量回归见 POST_RELEASE。
- 边界：语义依据门是粗规则，覆盖有限、可能把正例漏判成 human（保守方向）；不替代下游规则/仲裁/人审；没有准确率/召回数字。


## 8. 追加（round667）：候选类型↔绑定对象类别一致性门

B1h 回执指出模型会给 `paper_textile`（卫生纸卷）贴 `label:absent/illegible` 凑 reagent 候选。`src/fact_candidate_gateway.py` 新增 `_category_consistency_reasons`：
- reagent_management：如果绑定对象里有 label 风险声明，但**没有任何 container/glassware 对象**承担该风险（只有 paper_textile/equipment 等），标 `candidate_category_mismatch:reagent_label_not_on_container` → human_review，绝不当强候选。
- 只要至少一个 container/glassware 有 label 风险，类别门通过；仍只会 `rule_reentry_required` 或因其它弱信号 human_review，永不 confirmed。
- 测试 `tests/test_fact_candidate_gateway.py` **20→22 passed**（新增：只绑纸卷 label→human；container+纸卷都有 label 风险→reentry 且无类别 mismatch）。
- 与语义依据门合起来：候选必须①有对应风险事实（label/heat+comb/spill/person/food/damage）②事实在合理对象类别上③证据自洽无弱信号；仍然任何路径 confirmed=0、由下游规则/仲裁/人审决定。
- 全量回归见 POST_RELEASE；未接 pipeline。
