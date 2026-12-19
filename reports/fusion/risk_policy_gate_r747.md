# 用户风险口径 → 可执行 shadow policy gate（r747）

- 模块：`src/risk_policy_gate.py`；测试：`tests/test_risk_policy_gate.py` **57 passed**；读取：`config/risk_policy_r746.json`（用户确认口径，7类全 `user_editable`）。
- **状态：shadow-only 原型；默认pipeline未接入（`wired_into_default_pipeline=false`）；不产生 confirmed finding；不是验收/真实图准确率证明。**
- 默认policy hash：`b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`（canonical；每次结果带`policy_hash`审计）。

## 1. API / 输出

```python
from risk_policy_profile import load_policy, set_param
from risk_policy_gate import evaluate_candidate, evaluate_candidates
policy = load_policy()
res = evaluate_candidate(policy, {"risk_type": "reagent_management",
    "label_state": "missing", "label_visibility": "close", "ordinary_glassware": False})
# res["decision"] in {"risk_candidate","human_review","suppressed"}
```
- 单候选返回：`schema, risk_type, routed_risk_type, decision, reasons, evidence_used, policy_hash, policy_version, policy_revision, audit, shadow_only=True, confirmed=False, confirmed_findings=0`。
- 批量返回：`summary`（三类计数）、`results`、`confirmed_findings=0`、`auto_confirm_allowed=False`。
- 永不修改传入 policy/candidate（deepcopy测试通过）；未知 risk_type / 缺失字段 / 异常→`human_review`（fail-closed），并带`error`（异常时）。
- 支持候选字段（均可选；缺失按类型落人审）：
  - PPE：`case_006, scene_mode, hands_on_at_bench, present_ppe, missing_ppe`
  - reagent：`label_state(missing/damaged/illegible/intact/readable), label_visibility(close/clearly_visible/near/distant/cabinet_unclear/unclear), in_cabinet, ordinary_glassware, teaching_display`
  - heat：`heat_active, residual_heat, last_heat_off_age_s, distinct_flammable, unknown_liquid, same_bench, distance_cm, no_barrier`
  - food：`state(opened/consumed/exposed/unopened/sealed), in_reagent_cabinet, empty_packaging`
  - spill：`visible_liquid_or_leak, blocks_aisle_or_exit, old_stain, bio_cabinet_brown_residue`
  - packaging：`rupture, barrier_breach, content_exposed, puffy_bag, crease, stale, label_damage_only, exterior_box_only`
  - bulging：`obvious_bulge, severe_deformation, slight_dent, natural_wrinkle, occluded`

## 2. 7类判定映射（用户确认口径）

| 类型 | risk_candidate（满足用户口径） | human_review（灰区/缺证据） | suppressed（正常/排除） |
|---|---|---|---|
| ppe_missing 1A | `hands_on_at_bench=true` 且缺少 required_ppe 任一（默认三件套 lab_coat/goggles/gloves） | 工作情境/佩戴证据未知 | `case_006=true`（用户明确006正常）；visitor/office/demo；非hands-on；三件套齐 |
| reagent_management 2A | 近看可见 label missing/damaged/illegible + 非普通器皿/非教学展示；柜内清晰可见无标签瓶也算 | 远距/柜内看不清标签；证据不全 | 普通玻璃器皿/教学展示；标签intact/readable |
| flammable_near_heat 3B | active=明火/通电/发热指示或刚熄≤15s（`residual_heat`+age≤window）+ 独立明确易燃物 + 同台面≤50cm + 无隔挡 | 余热时间未知/热活动未知/易燃物身份或同台面/隔挡未知 | 余热>15s/不active；仅热源无独立易燃物；未知液体；距离>50cm；有隔挡；不同台面 |
| food_or_drink 4B | state∈opened/consumed/exposed；或`in_reagent_cabinet=true`→**routed_risk_type=reagent_management** | state未知；空包装/仅包装（默认 conservative human） | sealed/unopened/closed/intact |
| spill_or_obstruction 5A | 液体滩/泄漏 **且** 明确阻挡通道/出口 | 仅液体无阻挡；仅阻挡无液体；陈旧干渍/生物安全柜棕色残留；证据未知 | 明确无液体且无阻挡 |
| packaging_damage 6A | 破裂 + (屏障破坏 或 内容暴露)；或`puffy_bag=true`→**routed_risk_type=container_bulging** | 破裂但屏障/暴露未知；其他缺证据 | 皱/陈旧/仅标签坏/仅外盒坏；无破裂；破裂但屏障与内容均未破坏 |
| container_bulging 7A | 明显鼓胀或严重变形（任何容器/密封包装） | 遮挡/看不清/证据未知 | 轻微凹陷/自然褶皱 |

## 3. 关键可调性（实测）
- 3B：默认 `residual_heat_active_window_s=15`；`set_param(policy,"flammable_near_heat","residual_heat_active_window_s",30)` 后，同一候选项（余热age=20s）由 `suppressed` → `risk_candidate`，policy hash改变，原policy不被改（revision+1/user_modified=true由profile管理）。
- 其他参数（三件套列表、豁免、近看defects、label可见性策略、50cm距离、puffy_bag路由、bulging范围等）均由config读取；改config/override即生效，不需改代码。
- PE 006：`case_006=true`在policy `case_006="normal"`下直接suppressed；用户把该参数/字段改为其他即改变行为（可调）。
- **重要口径歧义**：5A用户/提案文字“可见液体滩/正在泄漏 + 明确阻挡通道/出口”可读为AND或并列两类；config summary写“或”，而Kimi/任务解读按AND。当前 gate 保守处理：两者都有→risk_candidate；只其一/未知→human_review（不静默丢、不自动判风险）。**待用户一句话确认**：纯液体无阻挡 / 纯阻挡无液体 是否应自动算 risk？另#21/#44纯纸箱阻挡建议新类别（当前不自动升级为spill风险）。

## 4. 测试（57 passed, 0.45s）
- 覆盖7类：正例→risk_candidate；明确排除→suppressed；远距/缺证据/遮挡/时间未知→human_review；PPE 006 normal；reagent近看missing/illegible/damaged、柜内清晰无标签、远距/柜内unclear、普通器皿/教学展示；active 15s边界(15 in/15.1 out)、age未知、热源单独/未知液体/距离60/有隔挡/同台面无隔挡；override 15→30；food opened/consumed/exposed vs sealed、试剂柜→reagent_management、空包装/未知；spill both/单条件/旧 stain/明确none；packaging rupture+breach/exposed、puffy→bulging、4类排除、unknown；bulging obvious/severe vs dent/wrinkle/occluded/unknown；未知risk_type/非映射输入fail-closed；无mutation；confirmed0/shadow_only/hash/audit；batch summary & auto_confirm_allowed=False。

## 5. 边界/下一步
- 仅合成单元测试+config加载验证；**未在真实图像/真实候选流上校准**，也非验收/FPR/召回证据。
- 15s余热窗口需上游时序状态机提供 `last_heat_off_age_s`/`residual_heat`（单张静帧不能测量15s）；本gate只做判定消费。
- 尚未接 `autonomous_risk_shadow` / `fact_candidate_gateway` / 默认pipeline；建议下一步在shadow模式把结构化证据（guard/awaits/Kimi复核）映射进本gate，再预注册独立测试。
- 对5A歧义、纯阻挡类别、commons035整帧人审、空包装等按默认保守/可调处理并记录；需用户确认后再改自动范围。
