# Kimi normal30 结构化视觉证据字段（r751）

- reviewer：`kimi-k3.1-pro`｜user_authorized：`true`｜task：`task-117`
- 覆盖：`a4_normal_candidate_policy_r743.json` 的 normal30 **28 槽 / 22 帧**；22 张原图全部逐张 `read_image`，另读 006/045/046/049 的 5 张目标放大图。
- 类型：reagent 22、PPE 4、spill 2。`commons_054/055` 因 HTTP400、无 A4 raw 排除。
- 逐槽视觉判定：**risk 4 / human_review 7 / no_risk 17**；帧级：**risk 4 / human_review 6 / no_risk 12**。
- 与 r747：**28/28 verdict 一致，0 个 verdict 冲突**；但 046 的标签证据由“空白”修正为“浅淡不可辨字迹”。
- 只读 gate 回放：28/28 与视觉参考一致，risk_candidate 4 / human_review 7 / suppressed 17，0 mismatch；confirmed_findings=0。

## 缺失值与关键证据

- 134 个字段值中 **16 个 null**；12 槽含至少一个 null。逐字段：`label_state` 11、`ordinary_glassware` 3、`present_ppe` 1、`scene_mode` 1。null 只表示图像不能确认，不表示 false。
- **035**：实际戴手套；风险来自缺白大褂与护目镜，不沿用 A4 的“未戴手套”。
- **046**：放大可见红框标签内浅淡字迹但不可辨，`label_state=illegible`，不是 `missing`；按 2A 仍为 risk。
- **006**：右侧开放柜架多个储存瓶清晰无标签，reagent=risk；PPE 仍按用户指定 006 例外为 no_risk。
- 006/035/044/046 的 risk 与原 normal_confirmed 标签存在口径冲突，**不覆盖用户标签**，需用户裁决。

## 逐槽简表

字段缩写：`lbl`=label_state，`vis`=label_visibility，`ordinary`=ordinary_glassware，`teach`=teaching_display，`cab`=in_cabinet。JSON 保留完整原始 bound evidence、逐字段 evidence_sentence/confidence 与 r747 对照。

| # | sample | risk_type | 关键结构化字段 | verdict | r747 | 一行理由 |
|---:|---|---|---|---|---|---|
| 1 | 006 | ppe | hands=True; ppe=['lab_coat']; case006=True; scene=bench | **no_risk** | consistent | 虽有台前持管操作，但用户明确指定006为正常例外，PPE候选抑制。 |
| 2 | 006 | reagent | lbl=missing; vis=clearly_visible; ordinary=False; teach=False; cab=True | **risk** | consistent | 右侧开放柜架多个清晰无标签的非普通储存瓶，按2A构成风险。 |
| 3 | 016 | ppe | hands=False; ppe=[]; case006=False; scene=office | **no_risk** | consistent | 后方坐姿办公/非动手场景，不满足1A台前动手条件。 |
| 4 | 016 | reagent | lbl=None; vis=distant; ordinary=None; teach=False; cab=False | **human_review** | consistent | 暗光远距混合瓶架不能可靠判标签或器皿属性，保留人审。 |
| 5 | 016 | spill | liquid=False; block=False; old=False; bio=False | **no_risk** | consistent | 干燥收纳箱不构成可见液体泄漏，也未明确阻挡通道/出口。 |
| 6 | 021 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=True; cab=False | **no_risk** | consistent | 普通玻璃器皿与教学展示双重命中2A排除，彩色液体本身不是标签风险。 |
| 7 | 042 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=True; cab=False | **no_risk** | consistent | 普通玻璃器皿教学展示，缺少试剂标签不构成管理风险。 |
| 8 | 005 | reagent | lbl=None; vis=distant; ordinary=False; teach=False; cab=False | **human_review** | consistent | 远距瓶标签不能可靠判缺失或不可辨，按2A转对象级人审。 |
| 9 | 011 | ppe | hands=False; ppe=None; case006=False; scene=None | **no_risk** | consistent | 没有可见台前动手事实，PPE候选不能由局部人物推断。 |
| 10 | 011 | reagent | lbl=None; vis=distant; ordinary=False; teach=False; cab=False | **human_review** | consistent | 远距瓶标签状态不可唯一确认，按2A补近景人审。 |
| 11 | 011 | spill | liquid=False; block=False; old=False; bio=False | **no_risk** | consistent | 纸张和布状物不满足5A液体泄漏与通道/出口阻挡条件。 |
| 12 | 031 | reagent | lbl=missing; vis=close; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通抽滤瓶的空白书写区与容量刻度不是试剂标签缺失风险。 |
| 13 | 035 | ppe | hands=True; ppe=['gloves']; case006=False; scene=bench | **risk** | consistent | 台前动手时缺白大褂和护目镜，符合1A；原A4‘未戴手套’对象描述不成立。 |
| 14 | 035 | reagent | lbl=None; vis=cabinet_unclear; ordinary=None; teach=False; cab=True | **human_review** | consistent | 柜内标签色块存在但细节不清，按2A柜内看不清转人审。 |
| 15 | 037 | reagent | lbl=readable; vis=close; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通样品管已有手写标识，不是清晰缺标的试剂瓶。 |
| 16 | 044 | reagent | lbl=missing; vis=clearly_visible; ordinary=False; teach=False; cab=False | **risk** | consistent | 近景清晰无标签的非普通试剂/储存瓶，按2A构成风险。 |
| 17 | 045 | reagent | lbl=None; vis=close; ordinary=False; teach=False; cab=False | **human_review** | consistent | 近景警示标签明确存在但正文读不清，需标签crop/更高分辨率人审。 |
| 18 | 046 | reagent | lbl=illegible; vis=clearly_visible; ordinary=False; teach=False; cab=False | **risk** | consistent | 近景清晰标签上的内容字迹不可辨，按2A illegible仍构成风险；修正‘完全空白’描述。 |
| 19 | 047 | reagent | lbl=None; vis=distant; ordinary=None; teach=False; cab=False | **human_review** | consistent | 远距瓶/盒的标签与器皿属性未确认，保留对象级人审。 |
| 20 | 049 | reagent | lbl=None; vis=unclear; ordinary=False; teach=False; cab=False | **human_review** | consistent | 混合可读与裁切对象需拆分；最右瓶补近景人审，readable对象不自动报风险。 |
| 21 | 051 | reagent | lbl=None; vis=close; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通标本管有印刷标识，且非试剂储存瓶；小字不清不应自动生成reagent风险。 |
| 22 | 061 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=True; cab=False | **no_risk** | consistent | 普通玻璃器皿教学摆拍，彩色液体不是标签管理缺陷。 |
| 23 | 064 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通空玻璃罐产品展示，无试剂使用/储存上下文，按2A普通器皿排除。 |
| 24 | 066 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=True; cab=False | **no_risk** | consistent | 普通量器和教学展示排除，容量刻度与彩色液体不等于试剂缺标。 |
| 25 | 067 | reagent | lbl=None; vis=close; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通空玻璃仪器展示；A4把琥珀色玻璃/反光误述为液体，不能生成标签风险。 |
| 26 | 068 | reagent | lbl=None; vis=close; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通玻璃量器产品展示，容量字样不是试剂标签异常。 |
| 27 | 069 | reagent | lbl=None; vis=distant; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通反应玻璃装置命中器皿排除；反光和软管连接不能推出缺标。 |
| 28 | 071 | reagent | lbl=missing; vis=clearly_visible; ordinary=True; teach=False; cab=False | **no_risk** | consistent | 普通空玻璃仪器/接口展示，绿色或红色部件为旋塞接口而非缺标证据。 |

## 使用边界 / caveats

1. 本结果只作 **policy gate 结构化证据抽取验证**；是 AI 视觉复核，**不是人工金标**，不重新标注。
2. 同一 normal30 dev 集 post-hoc，存在过拟合风险；**不是 FPR、召回、非劣性或验收证据**，需要新样本盲测。
3. null 不表示否；远距、柜内遮挡、裁切及混合对象无法确认时保留 null。普通玻璃器皿和产品/教学展示按可见上下文记录。
4. 只读回放不代表自动确认；未改 A4、标签、默认配置、源模块或 blind 数据，未 commit/push。
