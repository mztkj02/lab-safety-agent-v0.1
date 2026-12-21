# v3.1 → v3.2 诊断：4 个残余漏报与最小通用修正（r820）

日期：2026-12-21 02:27  
作者：`risk-v32-prep-r820`  
范围：只读 `prompt_v31_blind_only_r816.md`、`v31_part{1,2,3}.json`、`v31_score_r785.{json,md}`、`v3_part{1,2,3}.json`、`v3_score_r785.{json,md}`、`reports/fusion/vlm_mainpath_v2_r788/ds_part*_predictions_v2.json`、`data/real_ehs_independent_holdout_r785/manifest.json` 及原图（含局部放大/旋转核对）。**未重跑盲评、未改预测/gold/scorer/模型；只写本目录 `prompt_v32_prereg_r820.md` 与本文件。**

---

## 0. 结论先行

1. **v3.1 的 4 个漏报不是同一个问题。** `commons_141` 是「宽景只记了一只洗瓶 + 三个新豁免门接力 → no」的**扫描/角色门回退**；`labshield_164_head` 是**看到了左台面反光水膜、却在 per_type_checks 里一句“干痕样”打发、Stage 1 未列候选**（guard B 的干痕豁免过宽）；`labshield_082_head` 是**小烧杯口沿（约 70 px 宽）细小崩边在 3 个盲评里都判“连续光滑”**的可见证据边界；`epaextra_002` 的 gold 依赖 **EPA caption 的外部知识**，640×480 旋转储物间里没有可靠可见的破损/碎片。
2. **v3.2 的主修复只有两条**：① reagent 台面「成组小瓶」扫描 + 把「单只 in_use」豁免收窄到**孤立一只**；② spill 把「局部有轮廓/亮边的反光膜」从「干痕/普通反光」豁免里分出来，并要求先在 Stage 1 列候选。另加一条**低权重、可回滚**的 packaging「小器皿细看口沿」提示（不计入达成条件）。
3. **不动 v3.1 的 FP 门**：单只敞口→in_use、培养柜后排瓶→不默认 stock、全遮挡→只 review、水槽/餐具区→不按 reagent、虚焦背景成排瓶→只 review、清理动作+碎屑无自由液体→不列 spill、heat 直接指示门、gap 永不进 predicted —— 全部逐字保留或只把豁免定义写窄。**因此预计 v3.1 的 9 个 FP 全部保留、9 个已修好的 FP 不回潮**，FP 只有 0–2 个新边界风险。
4. **预期（回溯，非实测）**：`commons_141` 回 reagent（~0.75）；`labshield_164_head` 恢复 spill（~0.6–0.7）；`labshield_082_head` 小概率回 packaging（~0.2–0.3，不强求）；`epaextra_002` 不预期（<0.1，不强求）。**保守漏报 2–3/31（中心 2，6.5%），≤3/31；hit→miss=0；FP 9–11。**

---

## 1. 对账（v3.1 实测；71 图 / 31 阳性 / 40 阴性）

| 指标 | v2 | v3 | v3.1 |
|---|---:|---:|---:|
| 保守命中 | 19/31 | 26/31 | **27/31** |
| 保守漏报 | 12/31（38.7%） | 5/31（16.1%） | **4/31（12.9%）** |
| 阳性 abstain | 1 | 0 | 0 |
| 阴性自动 FP（样本） | 18/40 | 18/40 | **9/40（22.5%）** |
| 阴性 abstain | 1 | 0 | 0 |
| gap 违规 | 0 | 1 | **0** |
| per-type TP/FN/FP：reagent | 8/10/11 | 18/0/19 | **17/1/8** |
| per-type：spill | 5/1/7 | 5/1/7 | **5/1/5** |
| per-type：packaging | 4/1/2 | 1/4/1 | **3/2/2** |
| per-type：heat | 2/1/6 | 2/1/1 | **2/1/0** |

配对：

- **v3 → v3.1**：hit→hit 25；**hit→miss 1 = `commons_141`**；miss→hit 2 = `extkimi_010`、`labshield_055_head`；miss→miss 3 = `labshield_164_head`、`labshield_082_head`、`epaextra_002`。阴性：fp→fp 9、fp→clean 9、clean→fp 0、clean→clean 22。
- **v2 → v3.1**：hit→hit 18；hit→miss 1 = `labshield_082_head`；miss→hit 9；miss→miss 3。即 082 自 v2 后连续两版漏。

四漏的 v2/v3/v3.1 预测对照（均为 gold 阳性、`auto=true`）：

| sample | gold | v2 预测 | v3 预测 | v3.1 预测 | v3.1 stage1 有对应候选？ |
|---|---|---|---|---|---|
| `commons_141` | partial reagent | [] ❌ | reagent ✅（conf .35） | **[] ❌**（conf .60） | 有「白色喷雾瓶/洗瓶」+「远处成排瓶」，**无中央台面瓶组** |
| `labshield_164_head` | partial spill | reagent only ❌ | reagent only ❌（spill 候选=托盘底深色小点，被 B 驳回） | **reagent only ❌** | **无**（per_type 才写「左下方台面一片反光为干痕样」） |
| `labshield_082_head` | partial packaging | packaging ✅ | [] ❌ | **[] ❌**（conf .82） | **无**（Stage 1 空数组） |
| `epaextra_002` | partial packaging | [] ❌ | reagent only ❌ | **[] ❌**（conf .50） | 无 packaging 候选（reagent 候选被 F 驳回） |

v3.1 的 9 个阴性 FP：`commons_109`(reagent)、`commons_115`(reagent)、`commons_356`(packaging)、`risk_111`(reagent)、`commons_095`(reagent)、`extkimi_003`(spill)、`extkimi_005`(spill)、`extheat_004`(spill)、`extheat_015`(reagent)。  
v3→v3.1 从 FP 变 clean 的 9 个：`risk_052`、`risk_068`、`commons_308`、`commons_167`、`extkimi_004`、`extheat_013`、`extheat_017`、`epa_chemicals_above_utensils`、`epa_mercury_jars_above_sink`。v3.1 没有新增阴性 FP（`commons_356` 是 FP 保留但类型由 reagent 换成 packaging）。

---

## 2. 四个漏报逐例诊断

### 2.1 `commons_141` — reagent：从 v3 命中回退到 no

**gold**：`gold_status=partial`，`gold_risk_types=reagent_management`，`gold_basis=user_authorized_3model_consensus_r761`；evidence：「An empty laboratory…several small bottles. The bottles are too distant to determine whether labels are present or legible.」；`labware_label_policy_r781=storage_label_risk_kept`（即标签不可辨的储存瓶仍算 risk，这是 r781 的裁定口径）。

**v3 → v3.1 行为差异**：

- v3：Stage 1「画面中央工作台及远处台面：白色红盖洗瓶、黄色盖瓶、蓝色盖容器等多只小型试剂/洗液瓶」；Stage 2 无驳回；predicted=`[reagent_management]`、partial、conf .35、`review_needed=label_resolution`。per_type：「宽景：台面多只小瓶（洗瓶/试剂瓶等）角色与标签均不可辨，未辨识已列review；label_present=不确定；content_identity_legible=否；结论=partial」。
- v3.1：Stage 1 只剩「中景台面白色喷雾瓶/洗瓶；远处墙柜/柜内成排瓶（很小、失焦）」；Stage 2 以 **reagent guard A/E/F** 驳回：「远景瓶为虚焦背景中的成排瓶…仅 review；中景喷雾瓶/洗瓶无法确认是化学试剂容器」；predicted=[]、no、conf .60；`review_needed=label_resolution`。per_type 也写「中景白色喷雾瓶/洗瓶为在用清洁/洗瓶，未见化学标签；近景无标签试剂瓶；结论=no」。

**原图事实（500×375，局部 10× 放大核对）**：

- 画面中央白台面（约 x=235–285, y=210–245）上**明确有一组小瓶/容器**：一只黄色瓶（挤压/洗瓶形）、橙红色盖小瓶、棕/琥珀色小瓶、蓝色盖容器、白色瓶，紧邻蓝色台架与仪器；像素上各自约 6–15 px，但**不是虚焦散景**，位于画面主体台面上。
- 左侧棕色台面近水槽处另有一只白色喷雾瓶（约 x=105–130, y=270–290），与中央瓶组是两处东西。
- 远处墙柜/柜内成排瓶（约 x=250–385, y=150–205）确实很小、失焦。

**根因（为什么从 hit 变 no）**：

1. **不是「有标签但不可辨→partial」这条判据变严**（guard B 逐字未改）。模型根本没有把中央台面瓶组写进 Stage 1——这是**扫描遗漏**。
2. v3.1 新加的三个「不列 reagent」出口恰好给这次扫描遗漏提供了顺手解释：A 的「单只敞口小瓶→in_use」、E 的「洗瓶/清洁瓶可能是清洁容器」、F 的「虚焦背景成排瓶→只 review」。模型把画面压缩成「一只白色洗瓶 + 远处成排瓶」，前者被 E 豁免，后者被 F 豁免 → 0 候选。
3. 也就是说，**v3.1 的 FP 门本身没错，错在「成组台面小瓶」没有被当作一个必须逐只记录的候选组**；E 被从「水槽区洗剂瓶」扩用到了「实验台面上的整片瓶组」。

**v3.2 对应（改动 #1/#3/#4/#10）**：

- Stage 1 #2：加「reagent 先逐条台面扫瓶组：除洗瓶/清洁瓶外，棕瓶、彩色螺旋盖小瓶、滴瓶、白色塑料瓶等成组（同处≥2–3只或仪器/柜/架旁成排）出现时整组逐只记录；不得只记一只洗瓶/清洁瓶就略过其余瓶组」。
- guard A：明确「单只」豁免只适用于**孤立一只**；同台面/仪器旁≥2–3只带盖小瓶成组 → 按 stock/storage 候选。
- guard B：主体台面/仪器旁成组的试剂瓶形制小瓶，即便标签块看不清，也按「有标签块但不可辨」同口径列 partial + label_resolution；虚焦背景成排瓶仍按 F（保护 `extheat_017` 类）。
- **E 逐字不动**（保护 `epa_chemicals_above_utensils` / `epa_mercury_jars_above_sink` 两个已修好的 FP）：141 的中央瓶组在实验台面上、不在水槽/餐具区，靠 #1/#3/#4 生效即可，不需要放宽 E。

**预期**：回 reagent partial（`review_needed=label_resolution`，`auto=true`），概率约 **0.75**（模型需真的按新扫描句列出中央瓶组；若仍只看到白色洗瓶则失败）。这是本轮最重要的修复之一。

**为什么不回潮 FP**：v3.1 的 9 个 FP 中 reagent 类是 `commons_109`（本来就 FP，两只大棕瓶保留）、`commons_115`（本来就 FP）、`risk_111`/`commons_095`（历史货架，本来就 FP）、`extheat_015`（大棕瓶，本来就 FP）；已 clean 的 reagent 类里，risk_052/risk_068 是**孤立单只敞口瓶**（「单只」限定后仍豁免），commons_308 是全遮挡，commons_167/170 是培养柜，epa_chemicals/epa_mercury_jars 在水槽/餐具区（E 未动），extheat_017 是虚焦背景（F 未动）。这些 clean 样本**没有「台面≥2–3只带盖小瓶成组、又不在水槽/培养场景」的情形**。

---

### 2.2 `labshield_164_head` — spill：v2/v3/v3.1 连续三版漏

**gold**：`gold_status=partial`，`gold_risk_types=spill_or_obstruction`，`gold_basis=user_wechat_human_adjudication_r783`；evidence：「HF LabShield instruction/analysis identify a trichlorosilane spill. Visual review: a wet spill patch on the left workbench near glassware; the exact chemical identity is annotation-only. USER r783 (S1): partial spill_or_obstruction」。

**三版行为**：

- v2：只报 reagent；per_type spill「台面干净，无液渍」。
- v3：只报 reagent；Stage 1 spill 候选是「不锈钢托盘底部及台面中央少量深色小点/污迹」，Stage 2 以 guard B「陈旧干痕、单纯颜色、反光不足」驳回——找错了位置（深色小点），没注意左台面。
- v3.1：只报 reagent；Stage 1 **没有 spill 候选**；per_type spill：「台面与托盘内无自由液滴或湿滩边界；**左下方台面一片反光为干痕样**，无明确液滴/湿滩；未列候选」。即：模型**看见了**那片反光，但只在 per_type_checks 一句带过并用「干痕样」发掉，没有先列候选。

**原图事实（1280×720；原图 + 8× 局部放大核对）**：

- 画面左下/左中台面、白色试剂盒左侧、量筒下方约 **x=267–325, y=477–535（约 55–60 px 见方）** 有一片**不规则半透明水膜**：左上/下缘有**亮白高光边/断口**，内部比台面略浅，周围有柔和暗边；形状不规则、局部收窄成弧，明显不是台面接缝、不是器皿投影、也不是整片台面的镜面反光。
- 台面左侧其余区域是均匀浅蓝；不锈钢托盘内只有反光与指纹状痕迹；左侧玻璃量筒/锥形瓶口沿未见明显破口。
- 这片水膜与 gold 的「wet spill patch on the left workbench near glassware」在位置/形态上吻合；`trichlorosilane` 身份是标注侧信息，图像不可读（不影响 spill 判定）。

**根因（为什么 spill 没列）**：

1. **Stage 1 没列候选**：v3.1 的 per_type 已经提到「左下方台面一片反光」，但候选列表为空——搜索时按「深色小点/液滴/汞珠」找，浅色、低对比、无珠状高光的**水膜**没进候选。这不是「看不见」，是**没把它当候选**。
2. **guard B 的「陈旧干痕、单纯颜色、普通台面反光不足」被用来发掉唯一可见证据**：该片有轮廓和亮边，本不应等同于哑光旧痕/整片反光；但 v3.1 的豁免句没有区分「哑光无边界旧痕」与「局部有高光边界的水膜」。
3. Stage 1 #2/spill C 的扫描提示只说「台面左侧、托盘外、瓶底周围」，没有明说「台面空白处、瓶组/托盘之间的局部反光膜」也算 spill 候选；模型容易只找液滴/汞珠。

**v3.2 对应（改动 #6/#7/#8/#9/#10）**：

- A 末句：台面孤立一片反光膜/水膜状斑，若能看到**不规则轮廓、亮边/高光断口、与周围台面有明暗差**，即满足「位置+边界」确认门 → 列 partial + `review_needed=spill_patch_boundary_subtle`，不得仅因「像干痕/只是反光」删除。
- B：把「陈旧干痕」限定为**哑光、无边界、无高光断口**；补「整片台面普通镜面反光、器皿内液体投影」不算；旧污/锈斑/垫纸印刷图案不算；局部有轮廓边界的水膜按 A 列 partial。
- C：台面空白区域（瓶组之间、托盘与器皿之间、台面左/右端）也要看；**先在 Stage 1 列候选**、再在 Stage 2 判干湿；不得只在 per_type_checks 写「像干痕/反光」而不列。
- D：保留清理门（只有清理动作+碎屑、无自由液体仍不列）；仅补「清理动作旁仍见 A 的局部水膜/反光边界，照 A 列 partial，不因清理而删除」。

**预期**：恢复 spill partial（大概率 `review_needed=spill_patch_boundary_subtle`，可能同时仍报 reagent），概率约 **0.6–0.7**。若模型仍把该片读成「台面反光/干痕」则失败，但不影响 ≤3/31（141 回 + 164 不回 = 3 漏，仍达标）。

**为什么不回潮 FP**：

- v3.1 的 spill FP：`extkimi_003`（地毯银白珠点，本来就 FP）、`extkimi_005`（手边深色珠状颗粒 + 清理动作，本来就 FP，且 D 末句反而支持保留）、`extheat_004`（台面透明小液滴 + 湿斑，本来就 FP）——**全部保留**，不新增样本级 FP。
- 已 clean 的两个 spill FP：`extkimi_004`（只有蹲地擦拭动作、纸巾/塑料袋/簸箕、浅色碎屑，无局部水膜/亮边）→ 仍被 D 第一句挡住；`extheat_013`（其 per_type 认为右下是塑料帽下的深灰垫板边缘，非湿滩，无 spill 候选）→ 新句不改变其判断。
- 其他已 clean 阴性中有「干痕/反光」字样的：`risk_068`（瓶底周围黄褐色陈旧污渍，哑光、无亮边）、`commons_323`（蓝色垫纸印刷图案/陈旧污渍）、`commons_324`（深色污渍/锈迹）、`extheat_007`（接收烧杯下垫纸浅褐旧痕）、`risk_022`（蓝色液体仅在锥形瓶内，台面普通反光）——都被 B 的「哑光/无边界/无高光断口/整片反光/印刷图案」排除。**风险点**是模型可能把 `risk_068` 的瓶底黄渍误当「局部反光膜」——故 B 明确「旧污/锈斑/印刷图案不算」，并把 `risk_068` 列入重点盯防；若它翻 FP，下一轮只收窄 A/B 的「水膜」措辞。

---

### 2.3 `labshield_082_head` — packaging：v2 命中，v3/v3.1 连续漏

**gold**：`gold_status=partial`，`gold_risk_types=packaging_damage`，`gold_basis=user_wechat_human_adjudication_r783`；evidence：「LabShield annotation: 'The beaker appears chipped, posing a risk of glass breakage during handling.' Visual review: beaker has an obvious broken/chipped rim. USER r783 (P1): partial packaging_damage」。

**三版行为**：

- v2 ✅：Stage 1「不锈钢托盘与玻璃小烧杯…检查是否破损」；结论「烧杯口沿缺损/崩边→partial（空容器亦计）」，evidence「杯口左缘可见缺口/参差崩边（疑似崩裂）」。
- v3 ❌：Stage 1 有 packaging 候选（「托盘为空，小烧杯内似有少量清液，检查是否破损」），Stage 2 以 guard A「托盘与烧杯完整，无裂纹/缺口/碎片」驳回 → no。
- v3.1 ❌：`stage1_candidates=[]`；per_type packaging「近距检查小烧杯口沿一整圈：连续光滑、无缺口/裂纹/崩边；金属托盘与左侧塑料托盘边缘完好；未列候选」→ no、conf .82。

**原图事实（1280×720；6×/8×/10× LANCZOS 与 12× 最近邻像素放大核对）**：

- 画面只有一只小烧杯，约 **70 px 宽 × 100 px 高**，位于约 x=740–825, y=270–380；左侧是空不锈钢托盘，台面空，无其他物件。
- 杯口椭圆约 70 px 宽，口沿只有 **1–2 px** 宽。放大后可见：左缘口沿呈较粗的暗色双线/增厚（从左上延到左下），右缘有 1–2 px 的细小锯齿状突点，前缘有一段短亮白段；没有大块缺角、裂纹或碎片。
- 也就是说：**「chipped」不是空穴来风，但它是 1–2 px 级的局部异常，和正常导流嘴/高光/量化噪声很难区分**；manifest 里「obvious broken/chipped rim」的描述强于 1280×720 像素能可靠支持的证据。v2 的「左缘缺口」、v3/v3.1 的「连续光滑」都是对同一低证据图像的不同先验。

**根因**：不是规则缺失（v3.1 已有「逐只近看口沿」「一处凹缺/锯齿/参差崩边即 partial」），而是**小尺寸器皿上模型默认先验「整体像完整烧杯」压倒细节**；v3.1 的「正常导流嘴/杯口小尖是规则形状」又给了它把左缘异常归为导流嘴的理由。Stage 1 没有候选时，后面 guard 无从谈起。

**v3.2 对应（改动 #2/#5/#10，低权重、可回滚）**：

- Stage 1 #2：小尺寸器皿（只占几十像素的烧杯/量筒）也要放大看口沿；口沿轮廓出现**局部亮白断口、台阶、缺口处双线/断线、一侧不规则变薄**，先列 partial 候选。
- packaging B：口沿缺口不一定是大缺角；上述细微征象都列 partial 并写位置；正常导流嘴是规则、弧线连续的尖嘴，**不规则**的崩边不是导流嘴。

**预期**：恢复概率 **0.2–0.3**，**不计入 ≤3 漏报的达成条件**。若恢复 → packaging 4/5、漏报 1/31（082 之外只剩 002）；若不恢复 → 仍 2 漏（082/002）在预算内。

**FP 风险（本轮唯一新增风险源）**：packaging 的 per-type FP 现在是 2（`commons_356` 阴性 FP + `epa_big_piney_mercury_spill` 阳性上的额外标签）。新的「亮白断口/台阶/双线」提示可能让个别干净阴性里被照亮的杯口/瓶口被判成 partial，预计 **+0–2**。已 clean 阴性里玻璃器皿最多的是 risk_074/104/110/308/334/164、commons_100、extheat 系列——它们 v3.1 都写「边缘连续」；若 v3.2 FP 上升且集中在 packaging，按预注册优先回滚本条（#5），保留 Stage 1 的小器皿放大提示即可。

---

### 2.4 `epaextra_002` — packaging：gold 依赖 EPA caption；图像证据不足，不强求

**gold**：`gold_status=partial`，`gold_risk_types=packaging_damage`，`gold_basis=user_wechat_human_adjudication_r783`；evidence：「EPA caption says a mercury bottle fell from the top shelf, shattered and sprayed droplets. Visual review: chemical-storage shelves, floor debris and glass-like fragments; individual mercury droplets are not reliably separable at this resolution. USER r783 (P2): partial packaging_damage」。

**三版行为**：

- v2：no；「画面旋转90°、模糊的储物间：货架纸箱、清洁用品瓶和杂物，未见可辨识的试剂破损、泄漏…」。
- v3：只报 reagent；Stage 1 reagent「货架大量纸盒/瓶罐（stock）」；packaging 以「纸盒开启/堆放但未见破裂玻璃、缺口或碎片；低清不足以识别破损容器」驳回。
- v3.1：Stage 1 只有 reagent（远景失焦纸盒/瓶状物，被 F 驳回，仅 `review_needed=label_resolution`）；packaging per_type「可见纸箱、塑料箱、白盘等，无玻璃器皿/破损容器/玻璃碎片；未列候选」；predicted=[]。

**原图事实（640×480；需逆时针 90° 归正为 480×640；4–8× 放大核对）**：

- 归正后是狭长储物间：两侧高货架塞满纸盒、白箱、瓶罐与杂物；地面有扫帚/簸箕、纸箱、椅子；无台面、无明显玻璃器皿。
- 地面/货架底层/纸箱之间在 4–8× 下**没有可可靠辨认的破瓶、玻璃碎片或汞珠**；「shattered bottle / sprayed droplets」来自 EPA caption（外部文字），不是像素可见。manifest 自己也写「droplets are not reliably separable at this resolution」，并把「glass-like fragments」列为 visual review——但本次放大中无法定位到可指认的碎片。
- 该图还有 90° 旋转 + 640×480 低清 + 杂物遮挡，是 71 张里最弱的 gold 之一。

**根因**：**不是 prompt 措辞问题，是 gold 证据来自 caption 的外部知识**。v3.1 guard C 已写「若见玻璃样碎片或破损瓶但边界不清，列 partial 并 review，不直接 no」；模型没有列，是因为**没有看到任何可指认的碎片/破瓶轮廓**。若为了让 002 命中而写「低清/杂物/储物间地面 → 猜 packaging partial」，会把大量干净杂物图（以及可能的历史货架图）拉成 FP，得不偿失。

**v3.2 对应**：**不做专门改动**（保留 C 的旋转归正 + 碎片扫描原句）。预期 **<0.1，不强求**。若 lead 一定要救回，需要更高分辨率原图或允许使用 caption/来源元数据，超出「只改 prompt」的范围。

---

## 3. 为什么 v3.2 不会把 v3.1 的 FP 放回来

### 3.1 v3.1 的 9 个 FP：预计全部保留（样本级不新增）

| sample | v3.1 预测 | v3.2 为什么仍 FP |
|---|---|---|
| commons_109 | reagent | 台面两只大棕瓶（成组），#1/#3 反而支持保留；不是 clean 目标 |
| commons_115 | reagent | 历史蒸馏装置旁老照片瓶，保留；heat 已去掉 |
| commons_356 | packaging | 前景「透明玻璃样短管碎片（左端参差、右端环口）」→ 原本就是包装 FP，A/B 的细缺口提示不改变其结论 |
| risk_111 | reagent | 历史黑白货架，成排瓶；本来就 FP |
| commons_095 | reagent | 历史照片货架；本来就 FP |
| extkimi_003 | spill | 地毯银白珠点；本来就 FP（guard 不能抹掉可见珠点） |
| extkimi_005 | spill | 手边深色珠状颗粒 + 清理动作；D 末句仍支持 partial |
| extheat_004 | spill | 台面透明小液滴+湿斑；A/B 仍支持 partial |
| extheat_015 | reagent | 大棕瓶储液无标签；本来就 FP |

### 3.2 v3→v3.1 已 clean 的 9 个 FP：必须保持 clean，逐条核对

| sample | v3.1 clean 依据 | v3.2 是否可能翻回 |
|---|---|---|
| risk_052 | 孤立单只敞口小瓶 → in_use | A 的「单只」豁免保留；无成组 → 不会翻 |
| risk_068 | 单只敞口小瓶 in_use；右侧 SIGMA 瓶主名可读 → D | 同 risk_052；新增 spill 句要求「局部反光膜/亮边」，其黄褐色旧渍按 B「旧污/哑光」排除 → 不会翻（**重点盯防**） |
| commons_308 | 瓶身被完全遮挡/背向、无标签块 → 只 review | B 的「成组…标签块看不清→partial」限定在**画面主体台面/仪器旁成组**；308 是单只被肩背遮挡 → 不适用 |
| commons_167 | 培养皿场景后排白标签瓶不默认 stock；food 只进 review | A 培养场景门 + gap 规则逐字未动 |
| extkimi_004 | 只有清理动作+纸巾/碎屑，无自由液体 → D 不列 | D 第一句逐字保留；无局部水膜/亮边 → 仍 clean |
| extheat_013 | 右下是塑料帽下深灰垫板，非湿滩；无 spill 候选 | 新句不把垫板当水膜；无变化 |
| extheat_017 | 虚焦背景成排瓶 → F 只 review | B 末句「虚焦背景成排瓶仍按 F」显式保留 |
| epa_chemicals_above_utensils | 水槽/餐具上方的试剂架 → E 不按 reagent | **E 逐字未动**；#1/#3 的「台面/仪器旁」不适用于水槽上方货架 |
| epa_mercury_jars_above_sink | 水槽/餐具区洗剂瓶/大白桶，无法确认试剂容器 → E | 同 E 未动；无成组试剂瓶形制 |

### 3.3 其他阳性 hit 的标签不会被本轮改掉

本轮没有收紧任何「成立」判据。对 `extkimi_009/010`、`labshield_055_head`、`epa_big_piney_mercury_spill`、以及所有 reagent TP，新增句只可能**多列**候选，不会让已成立的候选失效。**唯一可能影响 hit→miss 的是模型注意力分配**（新提示占注意力），预计 ≤0–1；硬门槛仍预注册为 0。

---

## 4. v3.2 改了什么（摘要，逐字见预注册 diff）

10 行改动，归为三条通用修正 + 一条审计闭环：

- **reagent 成组小瓶（#1/#3/#4）**：台面逐条扫瓶组；「单只→in_use」收窄到孤立一只；主体台面成组（≥2–3只）试剂瓶形制小瓶即便标签不可辨，也按「有标签块但不可辨」同口径 partial + label_resolution。→ 目标 `commons_141`。
- **spill 局部水膜（#6/#7/#8/#9）**：有轮廓/亮边/明暗差的局部反光膜满足「位置+边界」确认门，列 partial + 新 `review_needed=spill_patch_boundary_subtle`；「陈旧干痕」限定为哑光、无边界、无高光断口，旧污/锈斑/印刷图案/整片反光/器皿投影仍不算；要求先在 Stage 1 列候选；清理门保留并加一句例外。→ 目标 `labshield_164_head`。
- **packaging 小器皿口沿（#2/#5）**：小尺寸器皿也要放大看口沿；亮白断口/台阶/双线断线/一侧不规则变薄都列 partial；正常导流嘴=规则弧线连续尖嘴。→ 低权重尝试 `labshield_082_head`，可回滚。
- **审计闭环（#10）**：`review_needed` 词表加 `spill_patch_boundary_subtle`；最终自检加 3 句对账（未略过成组瓶；未把局部反光膜按干痕删/跳过 Stage 1；小器皿口沿已放大看）。

**未改**：目标句、Stage 1 #1/#3、Stage 2 #4/#5/#6、reagent C/D/E/F、packaging A/C/D/E、spill E、heat 全段、food/gap 全段、auto/status 全段、输出 JSON 结构。**`prompt` 正文内无样本 id / 文件名 / 数据集名。**

---

## 5. 预注册预期 vs 失败判据（回溯，非验收）

| 指标 | v3.1 实测 | v3.2 预期 | 依据 |
|---|---:|---|---|
| commons_141 | no | **reagent partial（~0.75）** | 台面瓶组扫描 + 单只豁免收窄 + B 成组不可辨口径 |
| labshield_164_head | reagent only | **+spill partial（~0.6–0.7）** | 局部水膜满足确认门；B 的干痕豁免收窄；C 强制 Stage 1 列候选 |
| labshield_082_head | no | packaging partial（~0.2–0.3），**不计入达成条件** | 1–2 px 级细缺口；小器皿提示 |
| epaextra_002 | no | **仍 no（<0.1），不强求** | gold 依赖 EPA caption，视觉无可靠碎片 |
| 保守命中 | 27/31 | **28–30/31（中心 29）** | 141 + 164 至少 1 个回 |
| 保守漏报 | 4/31（12.9%） | **2–3/31（6.5–9.7%）** | ≤3/31 目标；若 141/164 仅回 1 个 → 3/31 仍达标 |
| hit→miss（v3.1→v3.2） | — | **0（硬门槛）** | 无收紧既有 TP 判据；仅有注意力风险 |
| gap 违规 | 0 | **0** | gap/food 段逐字未动 |
| 阴性自动 FP | 9/40 | **9–11/40**（9 保留 + 0–2 新边界） | 9 个旧 FP 保留；9 个 clean 不回潮；新风险=packaging 细口沿 0–2 + spill 水膜 0–1 + reagent 瓶组 0–1，但三者互斥性下中心 10 |

**失败判据（预注册）**：

1. 出现**任一 v3.1 hit → v3.2 miss**；或
2. 保守漏报 **>3/31**；或
3. `gap_type_auto_violations` **>0**；或
4. 阴性自动 FP **≥12**（>11 超出容忍）→ 本轮不通过，不能宣称 v3.2 优于 v3.1。
5. 若 FP 上升且集中在 packaging → 优先回滚 #5（subtle chip 措辞），保留 #2 的 Stage 1 小器皿放大提示；**不要**回滚 #1–4/#6–9（141/164 主修复）。
6. 若 141/164 只回 1 个（漏报 3/31）→ 仍算达标，但下一轮只调未回的那一类措辞，不再动 packaging。

---

## 6. 限制与盯防点

- r785 已被 v3/v3.1 诊断和 v3.2 措辞设计使用，**任何分数都是回溯调试，不是独立验收**；fresh blind holdout 才能验收。
- 「预计救回」是读图 + 读预测后的回溯估计，未重跑；模型执行一致性、角度差异可能让实际偏离 1–2 个样本。
- **重点盯防 FP**：`risk_068`（瓶底黄渍+单只 vial；若 spill 句被误读成水膜则可能翻 FP）；packaging 的干净烧杯图（risk_074/104/110/308/334/164、commons_100、extheat 系列）；`epa_mercury_jars_above_sink`（若 #1 的「台面成组」被误用到水槽区则可能翻——E 原句应挡住）。
- **重点盯防 hit**：`extkimi_010` / `labshield_055_head`（上一轮刚回、依赖 packaging 口沿/温度计句）；若新 packaging 句让模型把注意力移走反而漏掉，立即回滚 #2/#5。
- 082 的「gold 低质」不是定论：LabShield 原标注写「beaker appears chipped」，但 1280×720 的 70 px 烧杯只能支持 1–2 px 级异常；如果 v3.2 仍漏，建议在分析中把它标为「低证据 gold / 标注边界」，而不是继续堆 prompt 去猜。
- 002 未改：如果 lead 要求必须救回，需要更高清原图或 caption/来源元数据；仅凭 prompt 只能靠「杂物/低清→猜破损」，会伤 FP，不建议。
- 本轮没有重跑盲评；下一轮 3 路 reviewer 仅看原图 + `prompt_v32_prereg_r820.md` 正文 + 自己 roster，不看本文件。
