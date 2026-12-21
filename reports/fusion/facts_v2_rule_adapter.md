# task-45：B1e facts → guard → facts_patch → apply_rule_reentry 影子适配器（A1 原型）

- 日期：2026-12-19 · 分支 1218noon · 模式：shadow_only，默认 off，纯函数，零 API，未接 pipeline
- 产物：`src/facts_v2_rule_adapter.py`（283 行）、`tests/test_facts_v2_rule_adapter.py`（14 tests，全绿）
- 回放数据：`reports/fusion/prompt_ab_compact_bb_evidence_pilot_work/raw_responses.json` 8 条（4图×2轮，只读）

## 链路与判定纪律

```
B1e compact {inv,cls} 或原始串
  → facts_v2_guard.guard_facts_response   （归一化 + violations/needs_human）
  → build_facts_patch(risk_type)          （只收“被该类检查绑定且强证据”的对象）
  → second_opinion_facts_bridge.apply_rule_reentry(base_finding, base_facts, patch,
        evaluator=evaluate_risk, allow_rule_upgrade=False)
  → outcome / blocked_reasons / rule 摘要
```

映射规则（全部可审计，见 `run_rule_reentry_shadow` 返回）：

| guard 字段 | facts_patch 落点 | 安全语义 |
| --- | --- | --- |
| inv 对象 id | items.id=`so2_<id>`，instance_id=`<id>` | 前缀防撞 id；被桥接器 id_collision 拒收时如实 fallback |
| category | items.kind（规则行话：heat_source/paper/spill/food_or_drink…）| 未知类别→`other_object`（inert）|
| — | items.name 取中性中文类别名 | 避开 FOOD_NAMES/HEAT_NAMES/试剂词，不注入身份 |
| region / bb / conf | location / bbox_norm_xyxy / confidence | guard 已校验归一化 bbox |
| — | items.source=`second_opinion_vlm` | 不在任何 TRUSTED_* 集合，不伪装 label_precheck/structured_fact |
| ev（原文）| items.evidence / checks.evidence（截240字）| 供规则审计判读，不裁剪改写 |
| flags.liq（ev 支持）| spill 对象加 liquid_visible=True | 不写 bounded/reflection_only → 规则只可能给 uncertain |
| flags.heat/comb | 不写 active/material/hazard_class | 是否工作/可燃由规则按已有词表+证据文本判读，不自造 confirmed 触发器 |
| label（ev 支持）| reagent_checks 行 label_status | label_check_complete 恒 False；check_type=`second_opinion_vlm`（故意不落入 `_precheck_trusted` 的 {"label","reagent","ppe"} 专用预检词表）|
| cls candidate 绑定 id | binding.candidate/valid/dangling + excluded 清单 | 未绑定对象不送规则 |

排除条件（不送规则、留原因）：`evidence_missing`、`unsupported_properties:*`、悬空引用；
guard 非 ok（截断/空/解析失败）→ `guard_rejected`，evaluator 一次都不调用。

## 单元测试要点（14 条）

deepcopy/幂等（输入与 base_finding 不变）；截断与解析失败不进规则；弱候选/证据不符排除；
强证据 label+ev 正确映射（含 source/check_type/label_check_complete=False）；
多对象仅选被绑定对象；空输入 no_bound_candidates；evaluator 异常/规则 fallback；
untrusted 来源端到端 → 规则只回 RR-REAGENT-LABEL-001 **uncertain**（“标签状态来自通用 VLM…”）→ 不可采纳 → 回退原 finding；
注入权威 confirmed 行时默认 `rule_upgrade_disabled`，显式 allow 才 applied；与 base items 撞 id 整包拒收。
回归：`pytest tests/test_facts_v2_rule_adapter.py tests/test_facts_v2_guard.py tests/test_second_opinion_facts_bridge.py` → **37 passed**。

## B1e 8 条只读回放（allow_rule_upgrade=False，base_facts={}）

汇总：`guard_rejected 0/8`；outcome = `all_candidates_excluded 4` · `no_rule_candidate 2` · `no_guard_candidates 2`；
筛选后进 patch 的对象共 2 个（两条 flammable r1 各 1）；**规则返回 confirmed/uncertain 候选 0 条；applied 0 条**；
needs_human_review 7/8；candidate_weak_evidence 5/8。

| 条目 | 绑定 rt | 进patch | 结果与原因 |
| --- | --- | --- | --- |
| flammable_02_r1 | flammable_near_heat | 1（o2） | `no_rule_candidate`：只有热源对象、无燃料身份+距离/相邻关系事实，RR-FLAMMABLE-HEAT-001 未产出候选 |
| reagent_01_r1 | reagent_management | 0 | 4 个绑定对象全部 `unsupported_properties:label:illegible`（声明标签模糊但 ev 无标签/字迹线索词）→ 不送规则 |
| confuse_03_r1 | — | 0 | cls 无 candidate_objects → `no_guard_candidates`（violations 仍记 evidence_property_mismatch 1） |
| confuse_02_r1 | reagent_management | 0 | 3 个绑定对象全部证据不符（label:illegible×2、label:absent×1）排除 |
| flammable_02_r2 | flammable_near_heat | 0 | 绑定的 o2 本轮 ev 缺 label:illegible 线索 → 全部排除 |
| reagent_01_r2 | reagent_management | 0 | 5 个绑定对象全部 label:illegible 证据不符排除（weak_evidence=True） |
| confuse_03_r2 | — | 0 | 同 r1 |
| confuse_02_r2 | reagent_management | 0 | 同 r1 |

明细 JSON：`D:\XHHinfo\tmp\b1e_replay_task45.json`（本回放不改仓库任何文件）。

## 结论（不宣称准确率/召回）

1. 现有规则信任门暂不接受 second_opinion 来源：合成端到端测试显示 untrusted `second_opinion_vlm` 标签声明只会得到
   RR-REAGENT-LABEL-001 **uncertain**（“需要逐容器 label_precheck，不接受自由文本结论”），桥接器如实回退，无升级、无绕过。
   B1e 回放在这一步之前即被 guard 证据门拦住，**连 uncertain 候选都未产生**——即现有口径下第二意见无法触发任何规则确认。
2. 回放瓶颈其实在上游：6/8 条的 label 声明（illegible/absent）与 ev 文本线索词不匹配被 guard 判证据不足。
   需要评审：B1e prompt 是否要求 ev 必须含标签/字迹线索词，或 CUES 词表按 pilot 实际用语校准；二者都属口径决策，不由本适配器裁断。
3. 规则要升级还需 identity/distance/zone 等结构化事实，B1e 紧凑 schema 不提供，属预期行为而非缺陷。（r896 / EV-09 起，这 4 类不再静默返回 `no_rule_candidate`，而是显式 `adapter_unsupported_risk_type`，见文末更新。）

## 后续清单（评审后）

- 评审 A：是否为第二意见新增可信来源（如 `second_opinion_vlm` 进 TRUSTED_LABEL_SOURCES 的收紧版本，附带逐容器 zoom 复核证据）或新规则口径。
- 评审 B：B1e prompt/CUES 对齐回放中 `evidence_property_mismatch` 高频词，重跑本回放看有多少对象能进 patch。
- 用真实 A1 base_facts（含 scene_zone/zones/relations）替换本回放的 `{}`，观察 no_rule_candidate→uncertain 分布。
- 若进入 shadow 灰度：把本适配器挂到 second_opinion 批跑（默认 off 开关 + 审计字段已备），只做统计不做改判。

## r896 / EV-09 更新：不支持的 risk_type 显式失败

`build_facts_patch` 现在只对 `SUPPORTED_RISK_TYPES = {reagent_management, spill_or_obstruction, food_or_drink}` 走映射。

- `ppe_missing` / `flammable_near_heat` / `packaging_damage` / `container_bulging` 以及任何未知 risk_type：guard status 为 ok 时直接返回 `outcome='adapter_unsupported_risk_type'`、`unsupported_reason`（写明缺哪些事实）、空 patch，**不调用 evaluator**。`run_rule_reentry_shadow` 也透传 `unsupported_reason` / `supported_risk_types`。
- 原因：B1e compact schema 没有 ppe_checks、package_checks、container_checks，以及 active/identity/hazard_class/distance 等字段；adapter 不编造字段。`no_rule_candidate` 不再用来冒充这些类型的规则结论。
- guard 非 ok（截断/解析失败等）仍优先返回 `guard_rejected`，不被 unsupported 分支遮蔽。
- 真补全映射需先扩 prompt+guard 数据结构（见 `FIX_EV09_r896.md` §3），不在本次最小修内。
