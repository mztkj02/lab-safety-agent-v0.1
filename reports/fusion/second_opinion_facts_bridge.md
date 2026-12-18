# second_opinion_facts_bridge：focused/第二意见 facts-only 规则重入桥接器（task-35）

- 分支 `1218noon` / HEAD `73cd3fd`；只写 3 个文件，未提交 git，未调 API，未碰 blind_v1。
- 状态：**已实现、shadow_only、未接 pipeline**；全部用例为合成/离线数据。
- 行数预算：`src/second_opinion_facts_bridge.py` 259/260 行，`tests/test_second_opinion_facts_bridge.py` 259/260 行，本报告 ≤120 行。

## 1. 核心口径：“不升级”指模型不得直出/升级，规则权威判定可以 confirmed

- 模型只能提交**结构化 facts**，不能直写 finding 的 `status/severity/confidence/risk_type/rule_id/evidence_chain/...`；任何此类顶层字段都整包拒收，nested 行内同名字段同样拒收。
- 唯一判定者是 `risk_rules.evaluate_risk`（或注入的 `evaluator`）：把 `base_facts + facts_patch` 深拷贝合并后重新跑规则，取**同一 `risk_type`** 的规则 finding 作为候选。
- `rule_authoritative` 定义：`rule_id` 为 `RR-*` 且非空 `evidence_chain`（每项为 mapping）；另需满足质量门和 `RULE_CARDS` 一致性（见 §3）。
- 只有 `rule_authoritative` 且质量合格的 `confirmed`/`warning` 候选、且不弱于原结论时，才采纳为规则升级（如 `uncertain → confirmed`、`severity high`、`confidence` 提高）；`reason` 与审计写明 `source="second_opinion:rule_reentry"` 和 `rule_id`。
- **只升级/刷新，不弱化**：规则重入仍 `uncertain`/`rejected`、候选更弱、或无权威候选/质量不足 → 返回原 finding 副本不变 + fallback 审计，绝不直接造 confirmed。
- 桥接器不修改 `base_finding`/`base_facts`/`facts_patch`；`evaluator` 只收到合并后 facts 的深拷贝。

## 2. 接口

```python
apply_rule_reentry(base_finding, base_facts, facts_patch, *,
                   evaluator=evaluate_risk, allow_rule_upgrade=True) -> dict
```

- `base_finding`: `RiskFinding` 或映射（映射经 `RiskFinding.from_dict` 转副本）；`base_facts`: 映射；`facts_patch`: 映射（模型第二意见的结构化 facts）。
- `evaluator`: 默认 `risk_rules.evaluate_risk`；签名 `evaluator(merged_facts) -> list[dict]`。
- `allow_rule_upgrade`: 仅 `True`（严格 `is True`）允许升级；`False` 时升级候选也回退（`rule_upgrade_disabled`），同强度证据刷新仍可采纳。

返回：

```python
{
  "mode": "shadow_only",
  "applied": True | False,
  "finding": RiskFinding 副本,          # applied 时为新结论；fallback 时与原 finding 完全相等
  "rule_finding": { ... },              # 选中的同 risk_type 规则候选深拷贝；无候选时省略
  "audit": {
    "source": "second_opinion:rule_reentry", "rule_id": "RR-...",
    "before": {status, severity, confidence, rule_id, rule_status, review_verdict, needs_human_review, uncertainty},
    "after": 同上快照, "reason": "...",
    "facts_patch_keys": ["ppe_checks"], "rule_authoritative": True|False, "applied": True|False,
    "added_fact_keys": [...], "upgrade": True|False   # 仅 applied=True 时附加
  },
  "blocked_reasons": ["..."]            # 仅 fallback/no-change 时出现；applied 输出不含该键
}
```

采纳后新 finding：
- 更新 `status/severity/confidence/rule_id/rule_status/evidence/uncertainty/recommendation/location/needs_human_review/rule_ids`。
- `evidence_chain` = 原链在前 + RR 规则链（精确去重并集），原条目与规则条目均保留；`rule_facts` = 合并后的新 facts。
- 原 `arbitration` 深拷贝保留全部既有键；若已有 `post_arbitration`，先转存到 `prior_post_arbitration`，再写新 `post_arbitration`（含 `source/action/rule_id/before/after/reason/needs_human_review`）。
- 追加 `arbitration["second_opinion_rule_reentry"]`（与返回 audit 同源，含 before/after/applied/blocked_reasons）；`arbitration["input"]` 缺省时补原 finding 输入快照。不覆盖原 `selected_source/reason/review_opinion`，不重写 `review_verdict`（仅 before/after 对照）。
- fallback：finding 是完全相等的深拷贝（状态、evidence_chain、arbitration 均不动），审计只出现在返回的 `audit`/`blocked_reasons`。

## 3. facts 白名单与安全门（按执行顺序）

1. **输入**：`base_facts` 非映射 → `invalid_base_facts`；`evaluator` 不可调用 → `evaluator_not_callable`；`facts_patch` 非映射 → `facts_patch_not_mapping`；空 patch → `empty_facts_patch`。
2. **顶层白名单**（risk_rules 认可）：
   - 列表：`items, ocr, inventory, relations, distances, chemical_equalities, ppe_checks, reagent_checks, reagent_prechecks, spills, obstructions, package_checks, container_checks`
   - 预检查（列表，或 `{"people":[...]}` / `{"containers":[...]}`）：`ppe_precheck, reagent_precheck`
   - 映射：`zones`；标量：`scene_zone, scene_description, source_image, reagent_rechecked`
   - 未知/危险顶层字段（如 `status, severity, confidence, risk_type, rule_id, verdict, evidence_chain, unknown_key`）→ `invalid_field:<key>`，**整包拒收**；即使同时带了能促成 confirmed 的合法 facts 也不采纳。
3. **嵌套写结论字段禁止**：递归扫描 patch 内所有对象，出现 `status, severity, risk_type, rule_id, rule_ids, matched_rule_ids, verdict, evidence_chain, recommendation, needs_human_review, arbitration, review_verdict, rule_status, applied` → `forbidden_nested_field:<key>[i].<field>` 整包拒收。行内 `confidence/evidence/visible/goggles` 等规则事实保留（`confidence` 是规则消费的结构化事实，不是 finding 自报结论）。
4. **append-only 合并 / 防覆盖 / 幂等**：
   - 合并前 `deepcopy(base_facts)`；列表新行追加；与基准完全相同的行去重不重复 append。
   - 同 id（`id/item_id/person_id/container_id/check_id` 值相同）或同关系对（`left_id|right_id`）但内容不同 → `id_collision:<key>:<id>` / `patch_conflict:<key>:<id>`（含 patch 内自冲突）拒收。
   - `zones` 已有键改值 → `zone_override:<key>`；标量已有非空/已存在值不同 → `scalar_override:<key>`；`reagent_rechecked` 已有值不同同样拒收。
   - 没有任何新事实（空 patch/全重复）→ `patch_no_new_facts`，不把旧事实当“新证据”重入。
   - 同一 finding/输入重复调用结果确定且不改原对象；已应用 finding + 已合并 facts 再投同一 patch 返回 `patch_no_new_facts` 且不重复 append。
5. **evaluator 调用**：异常全部回退——`TimeoutError` → `evaluator_timeout`；其它 `Exception` → `evaluator_error`；返回非 `list/tuple` → `evaluator_non_list`；无同 `risk_type` 候选 → `no_rule_candidate`。
6. **候选质量/权威门**：同 `risk_type`；`rule_id` 匹配 `^RR-[A-Z0-9][A-Z0-9-]*$`；`evidence_chain` 非空且全为 mapping；`rule_id` 在 `RULE_CARDS` 且卡内 `risk_type` 一致（否则 `unknown_rule_id` / `rule_card_risk_type_mismatch`）；`status ∈ {confirmed, warning}`（否则 `status_not_adoptable:<s>`）；`severity ∈ {low, medium, high}`；`confidence` 为数值且在 [0,1]；`confirmed` 额外要求 `confidence >= MIN_FACT_CONFIDENCE`（0.7，否则 `low_confidence`）；`evidence` 非空。多候选取 `(status rank, severity rank, confidence, len(chain))` 最强。
7. **强度门**：候选在 `status/severity/confidence` 任一维度弱于原 finding → `rule_candidate_weaker`；任一维度更强 → `upgrade`，若 `allow_rule_upgrade is not True` → `rule_upgrade_disabled`；完全一致 → `rule_candidate_no_change`。
8. **兜底**：以上任何失败都返回原 finding 相等副本，`applied=False`；`audit.rule_authoritative` 记录同 risk_type 候选是否满足 RR-*+chain 形状（质量不足如 `unknown_rule_id` 时可能为 True 但 `applied=False`）；`before == after`，绝不合成结论。

## 4. 测试结果

命令：`.venv\Scripts\python.exe -m pytest tests/test_second_opinion_facts_bridge.py -q`

结果：**7 passed**（首次含冷启动 0.23s，复跑 0.05s；7 个用例全部合成、离线；夹具用真实 `risk_rules.evaluate_risk`，部分用例注入 stub evaluator；未调 API/blind）。

| 用例 | 覆盖 |
| --- | --- |
| `test_confirmed_upgrade_is_rule_authoritative_and_preserves_audit` | 真实规则：原 PPE uncertain(0.4) + 新 `ppe_checks` 事实（experiment bench/chemical_handling/visible/goggles false/confidence 0.95）→ 规则 confirmed high 0.95；断言 `rule_authoritative`、audit source/rule_id/before/after、原 evidence_chain 与 RR 链保留、arbitration 保留+prior_post_arbitration、append 合并、原对象不变、重复调用一致 |
| `test_model_direct_status_fields_are_rejected_even_with_useful_facts` | 直写 `status/severity/confidence/risk_type/unknown_key`（含“合法 facts + status”整包）→ 拒收；行内 `status` → `forbidden_nested_field`；finding 不变 |
| `test_rule_reentry_still_uncertain_or_rejected_never_changes` | 新事实仍 uncertain（conf 0.5）→ 不改；rejected（zone office）→ 不改；stub 仅返回 rejected → 不改 |
| `test_dangerous_patch_cannot_overwrite_downgrade_or_duplicate_old_facts` | 同 id 覆盖原 item → `id_collision`；`scene_zone`/`zones` 降级 → `scalar_override`/`zone_override`；旧事实重复 → `patch_no_new_facts`；patch 内 id 冲突 → `patch_conflict` |
| `test_evaluator_exception_and_non_rule_candidates_fallback` | evaluator 抛 RuntimeError/TimeoutError/返回 dict/[]/异 risk_type/模型自写 `MODEL-OPINION` 无 chain/未知 `RR-FAKE-999` → 全 fallback 原 finding；spy 验证 evaluator 拿到 merged 深拷贝且篡改不污染 base |
| `test_deepcopy_idempotence_and_upgrade_switch` | 篡改输出副本不影响输入；输出嵌套对象不与输入共享；已应用 finding+已合并 facts 重放 → `patch_no_new_facts` 不重复 append；已升级 finding 重放 → `rule_candidate_no_change`；`allow_rule_upgrade=False` → `rule_upgrade_disabled` 且 `rule_finding` 仍为 confirmed 规则候选 |
| `test_flammable_identity_gate_rescued_by_inventory_fact_only` | 合成 RR-FLAMMABLE-HEAT-001：原 uncertain（vlm 身份未核实、fuel 带 `inventory_id`）；patch 仅追加 `inventory` 登记事实（乙醇/flammable/0.95）→ 真实规则 confirmed high 0.9；`facts_patch_keys=["inventory"]`；空 inventory 不重入。**代表样例仅覆盖结构，不等于 4TP/8FN 实测** |

## 5. 边界与未做（重要）

- **未接 pipeline**：未修改 `pipeline.py`、`second_opinion_review.py` 或任何既有文件；默认开关/调用方接线均未做，评审通过前只可 shadow 调用。
- **与现有 facts_evaluator 回调的口径冲突**：`second_opinion_review.evaluate_second_opinion` 目前的 `facts_evaluator` 会把任何 status 升级（含规则候选 `uncertain→confirmed`）记为 `upgrade_blocked`。本桥接器是**独立后置层**，不能不加说明地直接塞进该回调；接入时需评审选择：①作为仲裁/第二意见之后的独立规则重入层并与 `second_opinion` 审计合并，或②经批准扩展回调口径（仅允许带 RR-*/chain 的规则候选升级）。本任务未改它。
- **仅 shadow_only、未在真实 blind/盲测运行**：未碰 blind_v1、不调参、无 API 调用；不宣称召回/F1/4TP/8FN 实测改善。flammable 用例只是合成结构覆盖，“2/13 身份门”代表的是机制可行性，不是数据结论。
- **只升级/刷新，不降级**：规则重入判 uncertain/rejected/更弱时保持原 finding；纠正既有 confirmed 的降级不属本模块，仍归现有仲裁/证据规则/第二意见降级路径。
- **事实可信度边界**：桥接器防的是模型直写结论与覆盖旧 facts，不验证模型所给结构化 facts 的真实性；若模型谎报高 confidence/可见性，规则仍可能确认——需上游来源/独立性/取证校验（可与 active-evidence 任务衔接）。规则消费的结构化 confidence 被接受，不等于允许模型自报 finding 的 confidence 直写。
- **append-only 的固有限制**：不能覆盖/删除原 facts；只有新事实能产生同 risk_type 更强 RR 候选时才生效。修正旧事实须走上游重采/人工，而非 patch 覆盖；无 id 的重复观察由规则各自评估，多候选取最强。
- 审计保留一层原 `post_arbitration` 到 `prior_post_arbitration`；不重写 `review_verdict`；`rule_facts` 换成合并后新 facts（原 base 对象不变）。`fallback` 时不在 finding.arbitration 追加记录，审计由调用方落盘返回的 `audit`。

## 6. 下一步可接活清单（建议，均未做）

1. **接入评审**：确定桥接器在 pipeline 中的位置（仲裁+第二意见后、报告落盘前），加默认 off 的配置开关与调用约定；不直接改默认行为。
2. **契约统一**：与 `second_opinion_review` 的 `facts_evaluator` 升级拦截口径对齐，评审后决定独立后置层还是回调扩展；补 `second_opinion` 审计与 `second_opinion_rule_reentry` 并存的集成测试。
3. **合成样例补齐**：reagent_checks 标签门、relations 距离门、spills/obstructions、ppe_precheck 映射形态；补 rule_card risk_type 不一致、空 evidence_chain、scalar/zones override、重复重放等边界。
4. **离线回放评估（非 blind）**：经 lead 授权后在已有人工标注 dev set 上统计桥接前后 uncertain→confirmed 救回数与新增误报；不碰 blind_v1、不调参。
5. **代码评审/清理**：为满足 ≤260 行做了紧凑写法（如分号合行），可评审可读性；若放宽行数可拆出校验/候选选择内部 helper。
6. **任务板**：由 lead 评审后决定是否派发 pipeline 接线、回调口径、离线回放三项后续任务。
