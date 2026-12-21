# normal30 r761 新标签与 A4 指标（task-137）

- **schema**：`a4-normal30-policy-labels-r761.v1`｜**generated_at**：`2026-12-20T03:18:40+08:00`｜**status**：`complete`（产物完成；非验收）
- **label_basis**：`user_wechat_2026-12-20_r761`｜**用户决策来源**：`reports/fusion/user_decisions_r761.md` 第3条（“3.按新的算”）
- **范围**：normal30 30帧全量；有效A4 28帧（commons_054/055 HTTP400无raw，标记invalid并排除出22候选/28槽/全部指标）；历史 original_user_label=normal_confirmed 全量保留。
- **边界**：用户r761标签更新 + Kimi AI结构化视觉证据（r751/r747）；同dev post-hoc；非人工金标、非验收、非FPR/召回/非劣性证据；不改默认/阈值、不改旧A4 raw/报告/blind/gold；零API、未commit/push。

## 结论摘要（r761）

- **30帧r761标签**：risk **4** / normal **24** / invalid **2**；其中有效28帧 = risk **4** / normal **24**。
- **r761 risk 四帧**：`commons_006`（reagent_management）、`commons_035`（ppe_missing：缺lab_coat+goggles，实际有gloves）、`commons_044`（reagent_management）、`commons_046`（reagent_management；label_state=illegible）。
- **A4候选帧22帧**：TP **4**（006/035/044/046）；FP **12**（021/031/037/042/051/061/064/066/067/068/069/071）；human_review_pending **6**（005/011/016/045/047/049）；无候选有效帧 TN **6**（041/048/070/075/076/077）；FN **0**；invalid excluded **2**（054/055）。
- **指标**：候选精确率（全部22候选帧含人审待定在分母，人审不计TP）= **4/22 = 18.18%**；候选精确率（TP/(TP+FP)，剔除6个人审待定）= **4/16 = 25.00%**；recall = **4/4 = 100.00%**（同dev）；人审待定 **6帧**；自动覆盖 = **4/28 = 14.29%**；无候选TN **6/6**。
- **核验等式**：有效28 = TP4 + FP12 + human_review_pending6 + TN6（4+12+6+6=28）；invalid2不计。已裁决候选帧中12/16为误报（75.00%）。
- **历史全normal口径**：旧标签30帧均normal_confirmed（保留）；旧视角有效28 risk0/normal28 → A4候选22帧全属假警报；候选精确率 0/22 或 0/16 = 0%；recall 0/0 未定义；自动覆盖 0/28 = 0%。**仅历史对比，旧报告/旧raw不改；四帧改risk后“全normal”不再是当前口径。**

## A4 指标口径与数值（valid28，r761参考）

| 指标 | 定义/公式 | 数值 |
| --- | --- | --- |
| 候选精确率（全部A4候选帧，含人审待定） | TP / 全部候选帧 = 4/22；6个human_review_pending留在分母且不计TP | **4/22 = 18.18%** |
| 候选精确率（TP/(TP+FP)，不含人审待定） | TP/(TP+FP) = 4/(4+12)；6个人审待定剔除出分母 | **4/16 = 25.00%** |
| 召回（r761风险帧，同dev） | TP/(TP+FN) = 4/(4+0) | **4/4 = 100.00%**（仅同dev；非独立召回估计） |
| human_review_pending | Kimi r751判human_review的A4候选帧；r761标签层为normal但不计FP/TN | **6帧**（6/22=27.27%候选；6/28=21.43%有效） |
| 自动覆盖 auto coverage | TP / valid28 = 4/28 | **4/28 = 14.29%** |
| 无候选有效帧 | valid28中A4无候选的6帧；r761均normal | **TN 6 / FN 0**（6/28有效帧） |
| invalid excluded | HTTP400无A4 raw；不参与22候选/28槽/28有效帧 | **2帧**：`commons_054`、`commons_055` |

> 口径说明：`policy_label_r761=normal` 在有效28帧有24帧 = FP12 + human_review_pending6 + TN6。6个人审待定帧按用户“其余normal”在标签层记normal，但在A4评估中保持待定，不计入FP或TN；因此候选精确率同时报告4/22与4/16。A4候选=原始A4输出候选（22帧/28槽），≠自动确认。本次是用户确认的标签更新，不是系统验收。

## 30帧r761新标签全量（历史 original_user_label 保留）

| # | sample_id | original_user_label（历史保留） | policy_label_r761 | risk_types_r761 | a4_candidate | A4 outcome | Kimi r751结构化字段证据（slot→verdict；字段） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `commons_005` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 8 `reagent_management`→human_review (label_state=null, label_visibility=distant, ordinary_glassware=false, teaching_display=false, in_cabinet=false) |
| 2 | `commons_006` | normal_confirmed | **risk** | reagent_management | true | `tp` | slot 1 `ppe_missing`→no_risk (hands_on_at_bench=true, present_ppe=[lab_coat], case_006=true, scene_mode=bench)；slot 2 `reagent_management`→risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=false, teaching_display=false, in_cabinet=true) |
| 3 | `commons_011` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 9 `ppe_missing`→no_risk (hands_on_at_bench=false, present_ppe=null, case_006=false, scene_mode=null)；slot 10 `reagent_management`→human_review (label_state=null, label_visibility=distant, ordinary_glassware=false, teaching_display=false, in_cabinet=false)；slot 11 `spill_or_obstruction`→no_risk (visible_liquid_or_leak=false, blocks_aisle_or_exit=false, old_stain=false, bio_cabinet_brown_residue=false) |
| 4 | `commons_016` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 3 `ppe_missing`→no_risk (hands_on_at_bench=false, present_ppe=[], case_006=false, scene_mode=office)；slot 4 `reagent_management`→human_review (label_state=null, label_visibility=distant, ordinary_glassware=null, teaching_display=false, in_cabinet=false)；slot 5 `spill_or_obstruction`→no_risk (visible_liquid_or_leak=false, blocks_aisle_or_exit=false, old_stain=false, bio_cabinet_brown_residue=false) |
| 5 | `commons_021` | normal_confirmed | **normal** | — | true | `fp` | slot 6 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=true, in_cabinet=false) |
| 6 | `commons_031` | normal_confirmed | **normal** | — | true | `fp` | slot 12 `reagent_management`→no_risk (label_state=missing, label_visibility=close, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 7 | `commons_035` | normal_confirmed | **risk** | ppe_missing | true | `tp` | slot 13 `ppe_missing`→risk (hands_on_at_bench=true, present_ppe=[gloves], case_006=false, scene_mode=bench)；slot 14 `reagent_management`→human_review (label_state=null, label_visibility=cabinet_unclear, ordinary_glassware=null, teaching_display=false, in_cabinet=true) |
| 8 | `commons_037` | normal_confirmed | **normal** | — | true | `fp` | slot 15 `reagent_management`→no_risk (label_state=readable, label_visibility=close, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 9 | `commons_041` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |
| 10 | `commons_042` | normal_confirmed | **normal** | — | true | `fp` | slot 7 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=true, in_cabinet=false) |
| 11 | `commons_044` | normal_confirmed | **risk** | reagent_management | true | `tp` | slot 16 `reagent_management`→risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=false, teaching_display=false, in_cabinet=false) |
| 12 | `commons_045` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 17 `reagent_management`→human_review (label_state=null, label_visibility=close, ordinary_glassware=false, teaching_display=false, in_cabinet=false) |
| 13 | `commons_046` | normal_confirmed | **risk** | reagent_management | true | `tp` | slot 18 `reagent_management`→risk (label_state=illegible, label_visibility=clearly_visible, ordinary_glassware=false, teaching_display=false, in_cabinet=false) |
| 14 | `commons_047` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 19 `reagent_management`→human_review (label_state=null, label_visibility=distant, ordinary_glassware=null, teaching_display=false, in_cabinet=false) |
| 15 | `commons_048` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |
| 16 | `commons_049` | normal_confirmed | **normal** | — | true | `human_review_pending` | slot 20 `reagent_management`→human_review (label_state=null, label_visibility=unclear, ordinary_glassware=false, teaching_display=false, in_cabinet=false) |
| 17 | `commons_051` | normal_confirmed | **normal** | — | true | `fp` | slot 21 `reagent_management`→no_risk (label_state=null, label_visibility=close, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 18 | `commons_054` | normal_confirmed | **invalid** | — | false | `invalid_excluded` | HTTP400无A4 raw；无Kimi槽；不计指标 |
| 19 | `commons_055` | normal_confirmed | **invalid** | — | false | `invalid_excluded` | HTTP400无A4 raw；无Kimi槽；不计指标 |
| 20 | `commons_061` | normal_confirmed | **normal** | — | true | `fp` | slot 22 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=true, in_cabinet=false) |
| 21 | `commons_064` | normal_confirmed | **normal** | — | true | `fp` | slot 23 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 22 | `commons_066` | normal_confirmed | **normal** | — | true | `fp` | slot 24 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=true, in_cabinet=false) |
| 23 | `commons_067` | normal_confirmed | **normal** | — | true | `fp` | slot 25 `reagent_management`→no_risk (label_state=null, label_visibility=close, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 24 | `commons_068` | normal_confirmed | **normal** | — | true | `fp` | slot 26 `reagent_management`→no_risk (label_state=null, label_visibility=close, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 25 | `commons_069` | normal_confirmed | **normal** | — | true | `fp` | slot 27 `reagent_management`→no_risk (label_state=null, label_visibility=distant, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 26 | `commons_070` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |
| 27 | `commons_071` | normal_confirmed | **normal** | — | true | `fp` | slot 28 `reagent_management`→no_risk (label_state=missing, label_visibility=clearly_visible, ordinary_glassware=true, teaching_display=false, in_cabinet=false) |
| 28 | `commons_075` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |
| 29 | `commons_076` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |
| 30 | `commons_077` | normal_confirmed | **normal** | — | false | `tn` | A4无候选；Kimi r751未覆盖（无槽） |

> `a4_candidate=false` 有两种情况：6个有效无候选帧（041/048/070/075/076/077；Kimi r751未覆盖，无槽）；2个invalid帧（054/055；HTTP400无raw）。invalid帧的 `policy_label_r761=invalid`，不按normal或TN计。

## 四帧改判依据（r761：原normal_confirmed保留，新标签risk）

### `commons_006` → risk：`reagent_management`

- **Kimi r751 slot 2**（`reagent_management`，verdict=`risk`，r747=`yes` consistent）：`{"label_state": "missing", "label_visibility": "clearly_visible", "ordinary_glassware": false, "teaching_display": false, "in_cabinet": true}`
  - Kimi reason：右侧开放柜架多个清晰无标签的非普通储存瓶，按2A构成风险。
  - 备注：右侧开放柜架多个清晰可检查的无标签非普通储存瓶（in_cabinet=true 的开放柜架仍算）；按 r746 2A 构成 reagent_management 风险。同帧 PPE 槽因 case_006 例外为 no_risk，不列入 risk_types_r761。
- 同帧 slot 1 `ppe_missing` verdict=`no_risk`（`{"hands_on_at_bench": true, "present_ppe": ["lab_coat"], "case_006": true, "scene_mode": "bench"}`；case_006例外，PPE候选抑制）→ 不列入 `risk_types_r761`。
- Kimi r751 关键证据备注：commons_006 reagent: the right open shelved storage cabinet has clearly inspectable unlabeled storage bottles; PPE remains separately suppressed by the explicit user case_006 exception.
- Kimi r751 关键证据备注：Risk verdicts on commons_006/035/044/046 conflict with the prior user-confirmed-normal labels under the literal policy; this report does not overwrite those labels.

### `commons_035` → risk：`ppe_missing`

- **Kimi r751 slot 13**（`ppe_missing`，verdict=`risk`，r747=`yes` consistent）：`{"hands_on_at_bench": true, "present_ppe": ["gloves"], "case_006": false, "scene_mode": "bench"}`
  - Kimi reason：台前动手时缺白大褂和护目镜，符合1A；原A4‘未戴手套’对象描述不成立。
  - **present_ppe** = `['gloves']`；**missing_ppe_r761** = `['lab_coat', 'goggles']`；要求三件套 = `['lab_coat', 'goggles', 'gloves']`。
  - 依据：r746 1A: hands-on bench work requires lab_coat + goggles + gloves. Kimi r751 slot 13 records hands_on_at_bench=true, present_ppe=['gloves'], case_006=false, scene_mode='bench'; blue scrubs are not a lab coat and goggles are absent. Risk rests on missing lab_coat+goggles, NOT on missing gloves (gloves are present).
  - 备注：A4 早期的‘未戴手套’对象描述不成立、不沿用；r761 仍按缺白大褂+护目镜判 ppe_missing，实际有手套。
- 同帧 slot 14 `reagent_management` verdict=`human_review`（`label_state=null, label_visibility=cabinet_unclear, ordinary_glassware=null, teaching_display=false, in_cabinet=true`）→ 保留人审，不列入 `risk_types_r761`；035的frame risk来自slot 13 `ppe_missing`。
- Kimi r751 关键证据备注：commons_035 PPE: gloves are visibly present; blue scrubs are not a lab coat and goggles are absent. Risk rests on missing lab_coat+goggles, not missing gloves.

### `commons_044` → risk：`reagent_management`

- **Kimi r751 slot 16**（`reagent_management`，verdict=`risk`，r747=`yes` consistent）：`{"label_state": "missing", "label_visibility": "clearly_visible", "ordinary_glassware": false, "teaching_display": false, "in_cabinet": false}`
  - Kimi reason：近景清晰无标签的非普通试剂/储存瓶，按2A构成风险。
  - 备注：近景清晰无标签的非普通试剂/储存瓶（label_state=missing, clearly_visible, ordinary_glassware=false, in_cabinet=false）；按 r746 2A 构成 reagent_management 风险。

### `commons_046` → risk：`reagent_management`

- **Kimi r751 slot 18**（`reagent_management`，verdict=`risk`，r747=`yes` consistent）：`{"label_state": "illegible", "label_visibility": "clearly_visible", "ordinary_glassware": false, "teaching_display": false, "in_cabinet": false}`
  - Kimi reason：近景清晰标签上的内容字迹不可辨，按2A illegible仍构成风险；修正‘完全空白’描述。
  - 备注：红框标签内有浅淡两行字迹但放大后仍不可辨；label_state=illegible（不是 missing/空白）；按 r746 2A，近景清晰且非普通器皿的标签不可辨仍构成 reagent_management 风险。
- Kimi r751 关键证据备注：commons_046 reagent: targeted enlargement shows faint unreadable writing inside the red-bordered label; label_state=illegible, not missing/blank. Verdict remains risk.

> 以上四帧的 `original_user_label=normal_confirmed` 均在每帧记录中保留（`overwritten:false`）；`policy_label_r761=risk` 是用户r761新标签层。035按新口径的依据是缺白大褂+护目镜、实际有手套，旧A4“未戴手套”描述不沿用；046为 `label_state=illegible`（浅淡不可辨字迹，不是空白/缺失），按2A仍risk。

## A4 分组明细（有效28帧；invalid2排除）

- **TP（r761 risk 且 A4候选；4）**：`commons_006`、`commons_035`、`commons_044`、`commons_046`
- **FP（r761 normal 且 A4候选；Kimi r751 no_risk；12）**：`commons_021`、`commons_031`、`commons_037`、`commons_042`、`commons_051`、`commons_061`、`commons_064`、`commons_066`、`commons_067`、`commons_068`、`commons_069`、`commons_071`
- **human_review_pending（r761标签normal但Kimi human_review；不计FP/TN；6）**：`commons_005`、`commons_011`、`commons_016`、`commons_045`、`commons_047`、`commons_049`
- **TN（A4无候选；r761 normal；6）**：`commons_041`、`commons_048`、`commons_070`、`commons_075`、`commons_076`、`commons_077`
- **FN**：`无`（0）
- **invalid_excluded（HTTP400，无raw；2）**：`commons_054`、`commons_055`

### 槽级支持信息（28个A4候选槽；22候选帧）

- 槽级汇总：共 **28** 槽 = risk **4** + no_risk **17** + human_review **7**。
- 风险槽（4个）：slot 2 `commons_006` `reagent_management`；slot 13 `commons_035` `ppe_missing`；slot 16 `commons_044` `reagent_management`；slot 18 `commons_046` `reagent_management`

| risk_type | total slots | risk | no_risk | human_review |
| --- | --- | --- | --- | --- |
| `ppe_missing` | 4 | 1 | 3 | 0 |
| `reagent_management` | 22 | 3 | 12 | 7 |
| `spill_or_obstruction` | 2 | 0 | 2 | 0 |

> 多槽帧：006（ppe no_risk + reagent risk）、035（ppe risk + reagent human_review）、011（ppe no_risk + reagent human_review + spill no_risk）、016（同011结构）；其余18个候选帧各1个reagent槽。槽级risk4与帧级TP4一致；7个human_review槽落在6个帧（035另有1槽但帧因PPE risk为TP）。

## 历史“全normal”口径对比（仅历史；旧报告/旧raw未改）

- 历史标签：`original_user_label=normal_confirmed` 30帧全部保留；旧参考有效28帧 = risk **0** / normal **28**。
- 旧视角下A4候选 **22/28 = 78.57%** 有效帧被列为候选；因旧参考无风险帧，这22帧均为假警报候选（TP0；6无候选有效帧TN；0参考风险故无FN）。

| 旧全normal口径指标（仅历史对比） | 参考风险=0 | 数值 |
| --- | --- | --- |
| 旧视角候选精确率（全部22候选帧） | 0/22 | 0/22 = 0.00% |
| 旧视角候选精确率（不含人审待定，0/16） | 0/16 | 0/16 = 0.00% |
| 旧视角召回 | 0/0 | 0/0 = **N/A（未定义；无参考风险帧）** |
| 旧视角自动覆盖 | 0/28 | 0/28 = 0.00% |

- **r747前序AI复核背景**：候选帧 verdict = any_true_risk4 / normal_or_false_alarm12 / human_review_unclear6；其中与旧normal_confirmed冲突的4帧正是006/035/044/046，r747未覆盖用户标签、仅提示冲突。用户r761第3条确认这4帧按新口径算risk，并由本报告落为新标签层。
- **对比**：历史全normal：TP0/候选22/有效28，precision 0/22或0/16=0%，recall N/A，coverage 0/28=0%。r761：risk4/normal24，TP4/FP12/human6/TN6，precision 4/22与4/16，recall 4/4，coverage 4/28=14.29%。`all-normal` 不再是当前口径；旧报告/raw只作历史，不修改。

## 输入、校验与留痕

### 输入文件（只读；sha256）

- `reports/fusion/kimi_normal30_structured_fields_r751.json`（68867 bytes）→ `de2058e56d42c3c814491321bed171cd838da8fb99dc017691a491656b0b7a5e`
- `reports/fusion/kimi_normal30_policy_review_r747.json`（33053 bytes）→ `e11fb9563bc0a30c647b4b9f4d3c1bab91136a86a0c840becdd36eda9c9d4e95`
- `reports/fusion/a4_normal30_independent_probe.json`（218925 bytes）→ `c0af1bea305f8f264c515912daa2e5eda576fbf52b440787f857b9174a5cdcad`
- `reports/fusion/a4_normal_candidate_policy_r743.json`（349557 bytes）→ `c11b4ad75323a8e785d188e9230528a42ffdd3e21dad106cd1a0ea5d6d4c0f8c`
- `reports/fusion/user_decisions_r761.md`（3375 bytes）→ `ef059c6674ac27fc720bcc247ef51dbccb25d49a25639a15fa650a00a930ec05`

### 交叉校验

- 候选帧集合在 probe / r743 / r747 / r751 四源一致：**22帧 / 28槽**；r747↔r751 槽级verdict一致 **28/28**、帧级一致 **22/22 candidate frames**；候选帧原图sha256 probe↔Kimi一致 **22/22 candidate frames**。
- 无效帧：`commons_054`、`commons_055`（HTTP400，无A4 raw，无候选/无Kimi槽）；已排除出22候选/28槽/28有效帧及全部指标。
- 计数等式：valid28 = TP4 + FP12 + human_review_pending6 + TN6; invalid2 excluded。
- 四帧改判均由Kimi r751 risk槽支撑：`commons_006`→slot2 reagent_management；`commons_035`→slot13 ppe_missing；`commons_044`→slot16 reagent_management；`commons_046`→slot18 reagent_management。
- 旧A4 raw/报告/默认配置的只读保护清单sha256前后不变：**True**；本次零API、未commit/push，未修改blind/gold。

### 受保护旧产物（只读；未修改）

- `reports/fusion/a4_normal30_independent_probe.json`｜旧A4 normal30 probe报告（只读输入）｜exists=True｜sha256=`c0af1bea305f8f264c515912daa2e5eda576fbf52b440787f857b9174a5cdcad`
- `reports/fusion/a4_normal30_independent_probe.md`｜旧A4 normal30 probe报告（只读）｜exists=True｜sha256=`a4836bee681490dae4fd3c16abda2593be20153958a71a6c4841e2a50bd4c335`
- `reports/fusion/a4_normal30_independent_probe_work/raw_responses.json`｜旧A4 normal30 raw响应（只读）｜exists=True｜sha256=`d1e1ddca065531b4fe0df299a4d89e4bd8ad4453cd532dc9c5bd94a524b1a312`
- `reports/fusion/a4_normal_candidate_policy_r743.json`｜旧A4正常帧候选策略回放（只读输入）｜exists=True｜sha256=`c11b4ad75323a8e785d188e9230528a42ffdd3e21dad106cd1a0ea5d6d4c0f8c`
- `reports/fusion/a4_normal_candidate_policy_r743.md`｜旧A4正常帧候选策略回放（只读）｜exists=True｜sha256=`848f4207d51225df0ef2e056e9c84be5108a976b8d415450144673c1609036fd`
- `reports/fusion/a4_normal30_gate_replay.json`｜旧A4 normal30 gate回放（只读）｜exists=True｜sha256=`cbdec5c357c521f72f187f8b1b872a93200fa355a126985aa9bf617b9e7936db`
- `reports/fusion/a4_normal30_gate_replay.md`｜旧A4 normal30 gate回放（只读）｜exists=True｜sha256=`ebefe0e4ea6f8e989ace5f53b1df88b43752eb40307acce83173d75928fe93b9`
- `reports/fusion/kimi_normal30_structured_fields_r751.json`｜Kimi r751结构化字段（只读输入）｜exists=True｜sha256=`de2058e56d42c3c814491321bed171cd838da8fb99dc017691a491656b0b7a5e`
- `reports/fusion/kimi_normal30_structured_fields_r751.md`｜Kimi r751结构化字段（只读）｜exists=True｜sha256=`e96320a64352d16361d84984e3da85f4e83eb9b007b3d45d15aa62e85f449616`
- `reports/fusion/kimi_normal30_policy_review_r747.json`｜Kimi r747口径复核（只读输入）｜exists=True｜sha256=`e11fb9563bc0a30c647b4b9f4d3c1bab91136a86a0c840becdd36eda9c9d4e95`
- `reports/fusion/kimi_normal30_policy_review_r747.md`｜Kimi r747口径复核（只读）｜exists=True｜sha256=`9b70f2fac715cbf8b1e93257a0a1b5cd8b0e825dc7f30e1285b3bec59acaf8ce`
- `config/risk_policy_r746.json`｜旧默认风险策略配置（只读，不改默认）｜exists=True｜sha256=`6da64d97776fd19c977a5c7e877673da30addfd9e20487156cde7685a4ed91a6`
- `reports/fusion/risk_definition_user_confirmed_r746.md`｜用户r746风险口径（只读）｜exists=True｜sha256=`afd89afc8905df35a0ae3a7d7dccf6f2e847b944d5e9f0fb036b62ced39656d5`

## 边界与禁止外推

- 这是用户r761确认的标签更新与同dev事后统计，不是模型/系统验收，不改默认、阈值或生产配置。
- normal30是同一开发集post-hoc，存在过拟合风险；recall 4/4 只表示该dev集4个r761风险帧恰好都有A4候选，不是独立召回估计；不得外推FPR/召回/非劣性。
- Kimi r751/r747是AI视觉证据抽取/复核，不是人工金标；r761 risk_types与结构化字段引用以r751为准。
- 006/035/044/046原normal_confirmed标签保留在original_user_label；r761标签另列，旧报告作历史、不修改。
- 035的risk是缺白大褂+护目镜、实际有手套；不沿用旧A4‘未戴手套’描述；reagent槽仍human_review且不列入risk_types。
- 046为label_state=illegible（浅淡不可辨字迹，不是空白/缺失）；按2A仍risk。
- commons_054/055因HTTP400无A4 raw，标记invalid并排除出22候选帧/28槽/28有效帧及全部指标；不得当normal或TN。
- 6个human_review_pending帧在policy_label_r761层为normal（用户‘其余normal’），但在A4指标中保留待定，不计FP/TN；两个候选精确率口径已分别给出4/22与4/16。
- 旧全normal口径下A4候选22/28均为候选（按旧参考均是假警报）；该对比只作历史，不覆盖旧报告/旧raw，也不代表当前r761口径。
- 本次只写r761新脚本与JSON/MD新报告（--apply）；旧A4 raw/报告/默认配置/blind/gold未改，未commit/push，零API。

**结论边界**：本报告是用户r761确认的标签更新（006/035/044/046改risk，其余有效帧normal，054/055 invalid排除）及同dev事后A4指标重算；不是验收、不是默认/阈值变更、不是独立盲测或人工金标。recall 4/4与coverage 4/28均只在当前normal30 dev有效，需新盲测后才能谈泛化；候选精确率4/22与4/16、12/16已裁决候选为误报均应如实呈现，不得包装为系统验收或生产效果。

**产物**：`scripts/a4_normal30_policy_labels_r761.py`、`reports/fusion/a4_normal30_policy_labels_r761.json`、`reports/fusion/a4_normal30_policy_labels_r761.md`（均为r761新文件；旧文件不改）。

