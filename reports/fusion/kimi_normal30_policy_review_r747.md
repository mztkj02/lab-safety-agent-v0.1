# Kimi K3.1 Pro：normal30 A4 候选按用户 r746 口径复核（r747）

- reviewer：`kimi-k3.1-pro`｜authorized_by_user：`true`｜task：`task-100`
- 输入：`a4_normal30_independent_probe_work/raw_responses.json` + 30 张图；用户口径：`risk_definition_user_confirmed_r746.md`
- 视觉覆盖：4 张 3×3 接触表覆盖全部 30 帧；另读 22 张 A4 候选帧原图和歧义区域放大图。`commons_054/055` 的 `.jpg` 实际为 PNG，直接读取失败后已读 tmp PNG 转换件；两帧均 HTTP400、**无 A4 raw**。
- **边界：这是 AI 视觉复核，不是人工金标、不是重新标注、不是验收，也不是 FPR/召回证据。所有门控建议均为 post-hoc dev 假设，需要新样本盲测。**

## 1. 结论与计数

A4 的 28 个有效帧中有 22 个候选帧、28 个候选槽。按用户 r746 口径逐对象看图后：

| 22 个 A4 候选帧 | 帧数 | 占比 | sample_id |
|---|---:|---:|---|
| `any_true_risk` | **4** | 18.2% | 006、035、044、046 |
| `normal_or_false_alarm` | **12** | 54.5% | 021、031、037、042、051、061、064、066、067、068、069、071 |
| `human_review_unclear` | **6** | 27.3% | 005、011、016、045、047、049 |
| 合计 | **22** | 100% | — |

| risk_type | 原 A4 槽 | yes | no | unclear |
|---|---:|---:|---:|---:|
| reagent_management | 22 | **3**（006/044/046） | **12** | **7**（005/011/016/035/045/047/049） |
| ppe_missing | 4 | **1**（035） | **3**（006/011/016） | 0 |
| spill_or_obstruction | 2 | 0 | **2**（011/016） | 0 |
| **合计** | **28** | **4** | **17** | **7** |

- 与 `normal_confirmed` 原标签冲突：**006、035、044、046**。这些是按当前字面口径得到的 AI 判断，**不覆盖用户标签**。需要用户决定是维持 2A/1A，还是为空瓶、特定操作/示教场景增加例外。
- `commons_035` 的 A4 证据称“未戴手套”不准确：图中实际戴了手套；但台前操作时未穿白大褂、未见护目镜，所以三件套 PPE 结论仍为 yes。
- `commons_054/055` 不进入上述 22 帧/28 槽计数；HTTP400/空 raw 必须保持 abstain，不能默认正常。

## 2. 全部 30 帧结果

下表的 yes/no/unclear 均针对 A4 候选，不是给整帧重新打人工标签。完整原始证据、对象 ID、可见证据与理由见同名 JSON。

| sample | A4 候选 | 候选按口径判定 | 整帧 verdict | 视觉复核摘要 |
|---|---|---|---|---|
| 005 | reagent | reagent **unclear** | human_review_unclear | 远景多排瓶，小字不可读；不能区分缺标与远距分辨率不足。 |
| 006 | ppe, reagent | ppe **no**；reagent **yes** | any_true_risk | 006 的 PPE 按用户明确例外为正常；右侧柜架多个清晰无标签试剂瓶按 2A 仍算。 |
| 011 | ppe, reagent, spill | **no / unclear / no** | human_review_unclear | 边缘人物无动手证据；远距瓶人审；纸张/布不是液体滩且未堵出口。 |
| 016 | ppe, reagent, spill | **no / unclear / no** | human_review_unclear | 后方坐着的人属非动手；暗处远距瓶架人审；收纳箱不满足 5A。 |
| 021 | reagent | reagent **no** | normal_or_false_alarm | 白底教学摆拍，普通玻璃器皿和彩色液体。 |
| 031 | reagent | reagent **no** | normal_or_false_alarm | 普通抽滤瓶；空白书写区和容量刻度不是试剂缺标。 |
| 035 | ppe, reagent | ppe **yes**；reagent **unclear** | any_true_risk | 台前操作，蓝衣非白大褂、未见护目镜；柜内标签色块存在但看不清。 |
| 037 | reagent | reagent **no** | normal_or_false_alarm | 普通离心管，盖上有手写标识；A4 自身证据与风险结论矛盾。 |
| 041 | — | — | normal_or_false_alarm | A4 无候选；接触表未见七类明显风险。 |
| 042 | reagent | reagent **no** | normal_or_false_alarm | 与 021 同类教学展示；普通玻璃器皿豁免。 |
| 044 | reagent | reagent **yes** | any_true_risk | 近景手持蓝盖透明试剂/储存瓶，正面无标签；后方大瓶也无明显标签。 |
| 045 | reagent | reagent **unclear** | human_review_unclear | 低温罐警示标签明显存在且版式完整，但正文在 500px 图中过小，需标签近景。 |
| 046 | reagent | reagent **yes** | any_true_risk | 橙盖透明试剂瓶近景为红框空白标签，放大后仍无内容标识。 |
| 047 | reagent | reagent **unclear** | human_review_unclear | 后台面蓝盖小瓶和琥珀色液体，标签状态受距离/朝向影响。 |
| 048 | — | — | normal_or_false_alarm | A4 无候选；接触表未见七类明显风险。 |
| 049 | reagent | reagent **unclear** | human_review_unclear | 两个容器有可读标签；最右蓝盖瓶被裁切，应拆对象补近景。 |
| 051 | reagent | reagent **no** | normal_or_false_alarm | 采血/标本管有印刷标签或条码痕迹；不是清晰缺标的试剂储存瓶。 |
| 054 | 无 raw | 不可裁决 | human_review_unclear | HTTP400；已看转换图为四个瓶的白底产品展示，但不构成 A4 候选复核。 |
| 055 | 无 raw | 不可裁决 | human_review_unclear | HTTP400；已看转换图为加热/搅拌设备，静帧无法判 active/15s 余热。 |
| 061 | reagent | reagent **no** | normal_or_false_alarm | 普通试管、烧瓶和烧杯彩色液体教学摆拍。 |
| 064 | reagent | reagent **no** | normal_or_false_alarm | 单个空玻璃罐产品展示，无试剂管理上下文。 |
| 066 | reagent | reagent **no** | normal_or_false_alarm | 普通量器、彩色液体和容量刻度；教学/产品展示。 |
| 067 | reagent | reagent **no** | normal_or_false_alarm | 空玻璃仪器展示；A4 将琥珀色玻璃/反光误述为液体。 |
| 068 | reagent | reagent **no** | normal_or_false_alarm | 空玻璃量器产品展示；1000ml/300ml 是容量标记。 |
| 069 | reagent | reagent **no** | normal_or_false_alarm | 普通反应玻璃装置，不能从反光/软管连接推出试剂缺标。 |
| 070 | — | — | normal_or_false_alarm | A4 无候选；空玻璃器皿。 |
| 071 | reagent | reagent **no** | normal_or_false_alarm | 空玻璃管、阀门和接口展示，不是试剂储存瓶。 |
| 075 | — | — | normal_or_false_alarm | A4 无候选；空玻璃器皿。 |
| 076 | — | — | normal_or_false_alarm | A4 无候选；空玻璃器皿。 |
| 077 | — | — | normal_or_false_alarm | A4 无候选；空玻璃器皿。 |

## 3. 为什么模型报、应怎样门

| 优先门 | 可证伪规则 | 本批预期方向 |
|---|---|---|
| `reagent_close_label_and_context_v2` | 只有近看清晰的试剂/储存容器 + 标签缺失/破损/真正不可辨 + 非普通器皿/非教学产品展示才 yes；readable 单独不构成风险；柜内清晰无标签仍 yes。 | 保留 006/044/046，避免把所有小字不可读都提升为风险。 |
| `reagent_resolution_targeted_human_review` | 远距、暗光、柜内遮挡、裁切或标签像素不足时，输出对象级 human_review/补近景；不得 yes，也不得静默丢弃。 | 005/011/016/035/045/047/049 保留为人审。 |
| `ordinary_glassware_teaching_display_exclusion` | 普通烧杯、试管、量器及 staged display 中，彩色液体、空白书写区、无试剂标签、容量刻度均不足以生成 reagent 候选。 | 抑制 021/031/037/042/061/064/066/067/068/069/071；051 作为标本管另行排除。 |
| `ppe_hands_on_three_piece_with_exemptions` | 必须见台前实际动手；白大褂、护目镜、手套分别检查；遵守 visitor/office/demo 与用户指定 006 例外。边缘/坐着且无动手证据者不得推断。 | 006/011/016 PPE=no；035 保留 yes，但修正“未戴手套”的错误对象证据。 |
| `spill_liquid_and_exit_block_conjunction` | yes 必须同时有液体滩/正在泄漏与明确通道/出口阻挡；纸、布、箱子本身不满足；陈旧/棕色残留只人审。 | 011/016 两个 spill 槽均抑制。 |
| `confidence_not_a_semantic_gate` | 不以 0.7/0.8/0.9 置信度替代对象事实；保留结构化 policy verdict、证据与门控原因；HTTP400/空 raw 始终 abstain。 | 避免 021/061/066/068/071 等高置信误报被阈值保留。 |

### 报告层建议

1. 将当前单一“候选帧/槽”拆成 `yes / no / unclear` 三种 policy 结果，并分别报告 **true risk、false alarm、human review**，不要把人审等同于真风险。
2. 每个槽保留原始 A4 evidence、可见证据、对象 ID、门控/抑制原因；本批 28 个原始槽全部留在 JSON 审计中。
3. reagent 必须按对象拆分：如 049 不能因一个裁切瓶不清而把两个可读标签容器一起报风险。
4. 下一轮用新鲜正常样本和覆盖七类的已确认正例做盲测；本批没有资格证明召回、非劣性或验收。

## 4. 限制

- 这是同一 normal30 dev 集上的 post-hoc AI 复核与门控设计，存在过拟合风险；4 个与用户 normal 标签冲突的帧必须交用户裁决。
- 图像仅 500px 量级时，“小字读不到”不自动等于“标签本身不可辨”；本报告将这类情况优先放人审。
- `commons_054/055` 无 A4 raw，只做了视觉查看，未伪造候选或把它们并入有效帧指标。
- 未修改 data、标签、default、blind、源规则或 git；未 commit/push。
