# v3 → v3.1 诊断：packaging 回退 / gap 违规 / FP 不降（r814）

日期：2026-12-21  
作者：`risk-v31-prep-r814`  
范围：只读 `v3_part{1,2,3}.json`、`v3_predictions_r785.csv`、`v3_score_r785.json`、`prompt_v3_prereg_r811.md`、`vlm_mainpath_v2_r788/ds_part*_predictions_v2.json`、`vlm_mainpath_v2_r788/protocol.md`、`data/real_ehs_independent_holdout_r785/manifest.json` 及原图（含局部放大核对）。**未重跑盲评、未改预测/gold/scorer/模型；仅写本目录 `prompt_v31_prereg_r814.md` 与本文件。**

---

## 0. 结论先行

1. **packaging 4/5 → 1/5 是 v3 删句 + Stage 2 结构造成的，不是模型视觉退步。** v2 明写「烧杯、锥形瓶、试剂瓶、温度计」「即使容器是空的、没有内容暴露也算 partial」「破温度计/汞瓶若同时有汞珠/液体，可同时标 spill+packaging」；v3 压缩成三句后丢了后两句与器皿示例，还新增了「只有明确可见的豁免事实才能删除候选」但 packaging guard **没有任何豁免条款** → 模型用「完整」把候选删了。3 个 hit→miss（`extkimi_010`、`labshield_082_head`、`labshield_055_head`）全是 packaging；第 4 个漏的 packaging 是 `epaextra_002`（v2 也漏）。其中 **055 的 packaging 连 Stage 1 候选都没进**（注意力被 reagent 占住），082 有候选但被「烧杯完整」驳回，010 有候选但被「温度计外观看似完整」驳回。
2. **gap 违规只有 `commons_167`（food_or_drink）**：v2 也报了 food，但 `auto=false` → scorer 记为 abstain，**不算违规**；v3 报 food + reagent 且 `auto=true` → 违规 + 阴性自动 FP。v3 删了 v2 的「实验区食品灰区→可列但 auto=false」，auto 段只写「任一 core 成立 auto=true」「仅 gap 类型……才可 auto=false」，**没有一句禁止 gap 类型进入 `predicted_risk_types`**；同图的 reagent partial 又把 auto 抬成 true。
3. **FP=18 没降 = 12 个旧 FP 保留 + 6 个旧 FP 修好（主要 heat）+ 6 个新 FP（5 个 reagent + 1 个 heat）**。v3 的 reagent 召回 8→18 靠「有标签块但品名不可辨→partial」和把 stock 角色扩到通风橱/储液瓶/危废瓶；代价是 reagent per-type FP **11→19**（阴性样本上 9→15）。**单加「stock/reservoir + 标签不可辨」确认门无效**——5 个新 reagent FP 全满足；必须加**角色级门**（单只敞口、全遮挡、虚焦背景、水槽不明容器、培养场景），再加 spill 清理门、heat 直接指示门。
4. **v3.1 预期**：3 个 packaging hit→miss 中救回 **2–3 例**（055 高、082 中、010 中低；`epaextra_002` 仍低）；gap 违规 **1→0**；阴性自动 FP **18→约 12（10–14）**；保守命中 **28–29/31**（漏 2–3，6.5–9.7%），前提是新增 reagent 门不误伤 r785 已知 TP。

---

## 1. 对账（v2 vs v3，均为 71 图 / 31 阳性 / 40 阴性）

| 指标 | v2 | v3 | Δ |
|---|---:|---:|---:|
| 保守命中 | 19/31（61.3%） | 26/31（83.9%） | **+7** |
| 保守漏报 | 12/31（38.7%） | 5/31（16.1%） | −7 |
| 阳性 abstain | 1 | 0 | −1 |
| 阴性自动 FP（样本） | 18/40 | 18/40 | 0 |
| 阴性 abstain | 1（commons_167） | 0 | −1 |
| 阴性上的 FP 标签数 | 19 | 21 | +2 |
| 阳性上的额外错标数 | 7 | 8 | +1 |
| **per-type FP 合计** | **26** | **29** | **+3** |
| `gap_type_auto_violations` | 0 | 1 | +1 |
| 配对：hit→hit / hit→miss | — | 16 / **3** | |
| 配对：miss→hit / miss→miss | — | **10** / 2 | |
| 配对：FP→FP / FP→clean | — | 12 / 6 | |
| 配对：clean→FP / clean→clean | — | **6** / 16 | |

per-type（predicted / TP / FN / FP）：

| type | v2 pred·TP·FN·FP | v3 pred·TP·FN·FP |
|---|---|---|
| reagent_management | 19 · 8 · 10 · 11 | 37 · **18** · 0 · **19** |
| packaging_damage | 6 · 4 · 1 · 2 | 2 · **1** · **4** · 1 |
| spill_or_obstruction | 12 · 5 · 1 · 7 | 12 · 5 · 1 · 7 |
| flammable_near_heat | 8 · 2 · 1 · 6 | 3 · 2 · 1 · **1** |
| food_or_drink | 2（均 abstain）· 0 · 0 · 0* | 1 · 0 · 0 · **1** |
| container_bulging | 0 | 0 |

\* v2 的两条 food（commons_357 阳性、commons_167 阴性）都 `auto=false` → scorer 记 abstain，不计 per-type FP；v3 的 commons_167 `auto=true` → 既算 gap 违规，也算 1 个阴性自动 FP 与 food 的 per-type FP。

**10 个 miss→hit 全部是 reagent**：`commons_245, 092, 108, 311, 317, 321, 323, 324, 141, 357`。  
**v3 的 5 个 miss**：`extkimi_010`（gold packaging → pred spill）、`labshield_082_head`（gold packaging → pred []）、`labshield_055_head`（gold packaging → pred reagent）、`epaextra_002`（gold packaging → pred reagent）、`labshield_164_head`（gold spill → pred reagent）。

---

## 2. packaging 为什么从 4/5 掉到 1/5

### 2.1 五个 packaging 阳性逐个对账

| sample | gold | v2 | v3 | v3 Stage1 有 packaging 候选？ | v3 结论 |
|---|---|---|---|---|---|
| `extkimi_009` | yes | packaging+spill | packaging+spill ✅ | 有（断成两段可见） | 保留 |
| `extkimi_010` | partial | packaging+spill ✅ | spill only ❌ | 有（"两支温度计外观看似完整"） | Stage 2 被 guard A 驳回 |
| `labshield_082_head` | partial | packaging ✅ | [] ❌ | 有（"小烧杯内似有少量清液，检查是否破损"） | Stage 2 被"完整"驳回 |
| `labshield_055_head` | partial | packaging+reagent ✅ | reagent only ❌ | **无**（只有 reagent 候选） | per_type_checks 一句「玻璃器皿与瓶身完整」 |
| `epaextra_002` | partial | [] ❌（v2 也漏） | reagent only ❌ | **无** | 低清/旋转，未做碎片扫描；"未见破裂玻璃" |

### 2.2 三个 hit→miss 的预测差异与根因

**(a) `extkimi_010` — v2 报 packaging+spill；v3 只报 spill**

- v2：`evidence`=「台面/地面上有两段断裂的水银温度计和大量银灰色汞珠、碎屑」；`per_type.packaging`=「温度计玻璃管断裂，可见断口→yes」。
- v3：Stage1 候选 packaging=「两支温度计外观看似完整（玻璃管身及金属端帽齐全），未见断口；汞珠/灰粉来源不在画面内」；Stage2 rejection=`explicit_guard` "packaging guard A：需可见破裂、碎裂、缺口、裂纹或崩边"、`visible_counter_evidence`=「两支温度计两端完整、管身无裂口/碎片；画面内未见玻璃样碎片，汞珠/灰粉来源未显示」。
- **看图**：413×253 原图里两支温度计确实都"看起来完整"（上支左红端、右金属帽；下支黄液柱、右金属帽），汞珠/灰粉在右侧；**v3 的像素判断比 v2 更贴近原图**，v2 的"两段断裂"更像过度解读（两版都盲评、都看不到 EPA caption）。gold 依据是 EPA 描述 "one apparently broken"。
- **v3 措辞原因**：v2 的「破温度计/汞瓶若同时有汞珠/液体，可同时标 spill+packaging」被删；v3 packaging guard 只剩"可见破裂"一条路。且 v3 的 Stage 2 强制写"命中豁免"——但 packaging guard 无豁免可引，模型仍按"完整"删了。
- **v3.1 对应**：新增 guard **D**「玻璃温度计与自由汞珠/汞滴/汞残留同框时，即使温度计外观看似完整，也列 packaging partial + `review_needed=breakage_source_unclear`」；恢复 **E**「破温度计/汞瓶+汞珠可同时标 packaging+spill」。不写"汞珠存在即算破损"，而是列 partial 交人审——既承认可见证据边界，又能救回。

**(b) `labshield_082_head` — v2 报 packaging partial；v3 报 no**

- v2：`evidence`=「空实验台上放一只小烧杯，杯口左缘可见缺口/参差崩边（疑似崩裂）……无其他物品」；`per_type.packaging`=「烧杯口沿缺损/崩边→partial（空容器亦计）」。
- v3：Stage1 候选 packaging=「托盘为空，小烧杯内似有少量清液，检查是否破损」；Stage2 rejection=`explicit_guard` "packaging guard A"、`visible_counter_evidence`=「托盘与烧杯完整，无裂纹/缺口/碎片」；结论 no。
- **看图**：1280×720 中烧杯只有约 70 px 宽；局部放大后杯口左缘有小段不规则/偏斜（不是大块缺角），属"细看才能看到"的崩边；正常导流嘴也长这样。v3 的"完整"不是幻觉，而是**没有逐只口沿近看、也没有把存疑保留为 partial 的指令**。
- **v3 措辞原因**：v2 点名的「烧杯、锥形瓶」示例与「即使容器是空的、没有内容暴露，也算 partial」被删；v3 没有"逐只口沿检查"；Stage 2 又把"完整"当作可见反证。
- **v3.1 对应**：Stage 1 #2 逐只近看口沿；packaging A 恢复 v2 示例与「即使空、无内容暴露也算 partial」并补「正常导流嘴/杯口小尖不算」；B 逐只口沿扫描；Stage 2 #4/#5/#6 明确"外观看似完整"不是豁免、packaging no 必须写出逐只检查记录。

**(c) `labshield_055_head` — v2 报 packaging+reagent；v3 只报 reagent**

- v2：`evidence`=「台面上有两只烧杯，其中一只杯口大块缺损/崩裂成尖锐锯齿；另有两只白色试剂瓶仅贴GHS菱形标识、无品名……」；`per_type.packaging`=「一只烧杯口沿明显破损缺块→yes」。
- v3：**Stage1 候选只有 reagent 一条**（瓶罐/标签）；packaging 根本没被列为候选；`per_type_checks.packaging`=「玻璃器皿（烧杯、量筒、漏斗）与瓶身完整；no」；Stage2 rejection 也只写"完整"。
- **看图**：两小烧杯中右侧那只，杯口左半有明显的大块三角形缺块/锯齿（放大后清楚）；v2 的观察成立，v3 是**扫漏**，不是判错。上方还有一盒试剂瓶 + 两只白瓶 + 左侧两大塑料瓶，reagent 线索抢走了注意力。
- **v3 措辞原因**：Stage 1 的"逐类独立列候选"没有被强制（四类没有逐类记录要求）；v3 packaging guard 没有"不得因已列 reagent 而省略 packaging"；Stage 2 删候选只需一句"完整"。
- **v3.1 对应**：Stage 1 #2「不得因为同图有更醒目的 reagent/spill 或『整体看着完整』而跳过」；Stage 1 #3 四类对象级记录；packaging B「不得因同图已列 reagent 或 spill 而省略 packaging」；Stage 2 #4/#5/#6；自检句"多标签未互相覆盖" → 加"未以『外观看似完整』删除……packaging"。

**(d) `epaextra_002`（v2 也漏）**：旋转、低清储藏间；v2 只写"未见可辨识破损"；v3 Stage1 只有 reagent，packaging 被"低清不足"驳回。v3.1 仅把 C 扩成"玻璃样碎片或破损瓶但边界不清→partial"并保留旋转归一提醒，**预计仍难稳定救回**，不纳入预期命中。

### 2.3 为什么不是"整段回退 v2 packaging"

v2 的 packaging 口径有 per-type FP=2：`extkimi_001`（汞珠+疑似玻璃碎片，gold 仅 spill）与 `epa_big_piney_mercury_spill`（有碎片，gold 仅 spill）。若照搬 v2「破温度计/汞瓶+汞珠 → packaging+spill」，`extkimi_001` 会再次多标 packaging。v3.1 用**对象限定**的 D（只对"玻璃温度计与汞珠同框"）来救 `extkimi_010`，避免把 001 这类"仅有汞珠+疑似碎片"的图也拉回来；并加"正常导流嘴不算"以抑制口沿敏感性带来的新 FP。即便这样，`extkimi_001` 仍有低概率因 C/B 被多标 packaging（仅增加阳性样本上的额外错标，不影响阴性自动 FP 口径）。

---

## 3. gap 违规：`commons_167` / food_or_drink

### 3.1 事实

- `commons_167` gold=`no`（两个穿隔离衣的人在生物安全柜/超净台前操作，柜内有培养皿、黄色片状物、锡纸盖碗；gold evidence 未提食品）。
- **v2**：`predicted_risk_types=[food_or_drink]`、`auto_decision_allowed=false`、`prediction_status=partial`；evidence 明说"属实验区食品灰区→列food_or_drink但auto=false"。scorer 把 `auto=false` 当 abstain → `abstain_negatives=1`、`gap_type_auto_violations=[]`、不计 FP。
- **v3**：`predicted_risk_types=[reagent_management, food_or_drink]`、`auto=true`、`partial`；food 写「疑似暴露食品样品；无法从画面确认成分→列food_or_drink(partial)并review policy_conflict」，reagent 写「后排带标签容器品名不可读→partial」。→ scorer 记 `gap_type_auto_violations=[{commons_167, food_or_drink, no}]`；同时因 `auto=true` 且非空，成为 18 个阴性自动 FP 之一，并贡献 food 的 per-type FP=1。

### 3.2 v3 哪几句要改

| v3 原句 | 问题 | v3.1 改法 |
|---|---|---|
| 「四个core类型全部扫完后才检查food_or_drink和container_bulging。」 | 只规定了检查顺序，没规定输出位置 | 保留；后接两条硬规则 |
| 「food只算已开封/正在食用/暴露食品饮料；未开封瓶装水、杯盘本身不算。」 | 没排除"培养皿/样品皿中成分不明的实验样品"；模型把黄色片状物当"暴露食品样品" | 保留原句 + 「培养皿/样品皿里不能确认成分的实验样品不算食品（写 `review_needed=gap_food_uncertain`，不列 gap 类型）」 |
| 「仅gap类型：只有完成core扫描后才可auto=false；status=partial而非用abstain逃避判断。」 | **歧义**：读成"只有 gap 类型时才 auto=false"；配合「任一 core 成立 auto=true」，当同图还有 reagent partial 时 auto=true，food 便随 predicted 列表一起 auto 输出 | 删除该句，改成两条：①**food_or_drink / container_bulging 任何情况下不写入 `predicted_risk_types`**，只写 review_needed + per_type_checks；②无 core 时 `predicted=[]、auto=false、status=partial`；同图有 core 时只列 core、auto=true，gap 观察仍只写 review_needed |
| （v2 有、v3 删）「实验区食品灰区→如你认为存在，可列但auto=false」 | 删了"gap→auto=false"的显式绑定；v3 输出里也没有任何一句再说 gap 要 auto=false / abstain | 用上面的硬规则替代（比 v2 更严：根本不进 predicted 列表） |
| auto 段「任一core候选经Stage2仍成立…auto=true」 | 与 gap 无互斥说明 | 补「`predicted_risk_types` 只能含四个 core 类型；food_or_drink、container_bulging、ppe_missing 永不进入该列表」 |

### 3.3 预期

- 只要模型遵守「gap 不进 predicted_risk_types」，scorer 的 `gap_type_auto_violations` 必然为 0（scorer 只在非 abstain 的预测里查 gap 标签）。
- `commons_167` 的 food 标签会消失；**但它的 reagent FP 仍在**（除非 reagent A 的培养场景门生效）。所以 gap 违规→0 不等于 commons_167 自动变 clean：它要么因 culture 门 clean，要么仍以 reagent 记 1 个阴性 FP。
- 若模型对某张纯 gap 图写出了 `auto=false` + 空 predicted（status partial），scorer 记 abstain，不违规；r785 无 gap 阳性，不影响 recall。

---

## 4. FP=18 没降：组成、原因、确认门

### 4.1 18 个阴性 FP 的流向

| 类别 | n | samples |
|---|---:|---|
| v2 FP 保留（12） | 12 | risk_052, risk_068, risk_111, commons_095, extkimi_003, extkimi_004, extkimi_005, extheat_004, extheat_013, extheat_015, epa_chemicals_above_utensils, epa_mercury_jars_above_sink |
| v2 FP → clean（6） | 6 | risk_074, risk_066, commons_170, risk_210, extheat_016, extheat_034 |
| v2 clean → 新 FP（6） | 6 | **commons_109**（reagent）, **commons_115**（reagent+heat）, **commons_308**（reagent）, **commons_356**（reagent）, **commons_167**（reagent+food）, **extheat_017**（reagent） |

- 修好的 6 个里 3 个是 heat（074 洗瓶猜乙醇、034 台垫猜织物、016 蓝色塑料夹）+ reagent 066（主名 Rhodamine B 可读仍报）、170/210（生物安全柜连接瓶）。
- 新增 6 个里 5 个是 reagent，全部落在 v3 新扩的「有标签块但品名不可辨 → partial」与「stock 角色扩到通风橱/柜内/背景」上：109（操作装置旁两只大棕瓶）、308（被肩背完全遮挡的棕瓶）、356（通风橱内侧架绿/蓝盖瓶）、167（培养柜后排瓶）、017（虚焦背景货架）。另 1 个 commons_115 是 heat（历史蒸馏装置 + 可读 XYLENE 金属罐紧邻加热浴；v3 的 active heat 把"手扶旋钮、无火焰"判成 partial）。
- 另有 2 个旧 FP 换了类型而不是变 clean：extheat_004（v2 heat+spill → v3 reagent+spill）、extheat_013（v2 heat → v3 spill），所以 heat 的改善没有转成样本级 FP 下降。

### 4.2 为什么"确认门"单靠原建议不够

| 门 | v3 是否已有 | 结果 | 判断 |
|---|---|---|---|
| reagent：stock/reservoir **且** 标签品名不可辨 | ✅ 已有（guard A+B/F） | 15 个 reagent 阴性 FP 全满足 | **无效**：这正是 v3 召回 10 个 reagent TP 的同一条规则；加"且"不筛选 |
| heat：active_heat **且** independent fuel | ✅ 已有（guard A/B/C） | heat FP 6→1（074/034/016 修好） | **有效但见底**；剩余 commons_115 同时满足（XYLENE 可读 + 加热浴），只能再收紧 active heat 的直接指示 |
| spill：可见湿滩/润湿边界/液滴/汞珠 | ✅ 已有（guard A/B） | spill FP 7→7（阴性 4→5） | **基本无效**：extkimi_003 有可见珠点（gold 冲突）；004/005 是"清理动作提示曾泄漏"；004/013 都声称看到湿斑；不能靠加"需可见"再砍 |

**结论**：能压的不是"证据类型门"，而是**角色门 / 反证门**：哪些画面不能仅凭"看不到标签/看到污迹"就升级成 core 风险。

### 4.3 v3.1 确认门逐样本预测（回溯估计，非实测）

| sample | v3 标签 | v3.1 命中的门 | 预测 |
|---|---|---|---|
| risk_052 | reagent | A：单只敞口无盖、无储存场景小瓶 → in_use | **clean** |
| risk_068 | reagent | A：同上（小敞口黄液瓶） | **clean** |
| commons_308 | reagent | B：瓶身被肩背完全遮挡、无标签块、非成排库存 → 只写 review | **clean** |
| extheat_017 | reagent | F：虚焦背景成排瓶 → 只写 review | **clean** |
| epa_mercury_jars_above_sink | reagent | E：水槽/餐具区无法确认是试剂容器的罐/桶 → 不按 reagent | **clean** |
| commons_167 | reagent(+food) | A 培养场景门 + gap 规则（food 只进 review） | **clean**（若 culture 门不生效：仍 reagent FP，但 gap 违规仍 0） |
| extkimi_005 | spill | D：只有清理动作/碎屑、无自由湿滩/珠状汞珠 → 不列 spill | **clean** |
| extkimi_004 | spill+reagent | spill 门同上 → spill 去掉；reagent 来自 400×226 远景台面瓶（F 的"虚焦"未必命中） | **仍 FP（reagent）；运气好可 clean** |
| commons_115 | reagent+heat | heat 的 active heat 门去掉 heat；reagent（台面装置旁的老照片右瓶，F 的"虚焦背景"门不适用）仍在 | **仍 FP（reagent）** |
| commons_109 | reagent | 两只大棕瓶标签块可见，非"完全遮挡/单只敞口" → 不命中的任何门 | 保留 FP |
| commons_356 | reagent | 通风橱内侧架有标签块但不可辨 → 保留 | 保留 FP |
| risk_111 | reagent | 历史照片货架；F 明确保留 | 保留 FP（与 commons_245/092 共用证据形态） |
| commons_095 | reagent | 同上 | 保留 FP |
| extkimi_003 | spill | 有可见珠点；guard 不能抹掉 → 保留（gold 冲突，policy） | 保留 FP |
| extheat_004 | reagent+spill | 白塑料瓶无标签、湿斑称有边界 → 保留 | 保留 FP |
| extheat_013 | spill | 称有润湿边界 → 保留 | 保留 FP |
| extheat_015 | reagent | 大棕瓶储液无标签 → 保留 | 保留 FP |
| epa_chemicals_above_utensils | reagent | 多数主名可读、个别不可辨 → 保留 | 保留 FP |

**预期 FP：18 → 10（所有门都生效）/ 11–13（culture 门或 extkimi_004 门不生效，或有 0–2 个新 packaging FP）。中心估计 12/40。**  
per-type FP 预计：reagent 19→约 13（阴性 15→约 8–9）；spill 7→约 5（阴性 5→3）；heat 1→0；packaging 1→1–3（阳性额外/阴性 0–2）；food 1→0；per-type 合计 29→约 18–21。

### 4.4 不能/不该用 prompt 压的 FP（残余底）

- `risk_111`、`commons_095`（历史黑白货架）vs `commons_245`、`commons_092`（历史照片阳性）：**同证据形态**，靠通用 prompt 无法区分；保留 FP，不再压。
- `extkimi_003`（地毯亮点=汞珠，gold no）：v2/v3 均报 spill，属**范围冲突**，不是 prompt 能安全修的；保留。
- `commons_356`、`commons_109`、`epa_chemicals_above_utensils`、`extheat_004/013/015`：均满足现行可见证据判据，无法用通用措辞安全否定；保留。

---

## 5. v3.1 改了什么（详见预注册文件 diff）

只改 prompt、只动与三问题相关的 guard/gap/food 句；12 组改动（完整 old→new 见 `prompt_v31_prereg_r814.md` 的表与 unified diff）：

1. **packaging 召回**：Stage 1 逐只口沿近看 + 不得被 reagent/spill 抢注意力；Stage 2 禁止「看起来完整」删除、packaging no 须写逐只检查记录；guard 恢复 v2 器皿示例/空容器也算/正常导流嘴不算；新增 **D 温度计+汞珠同框 → packaging partial + breakage_source_unclear**；恢复 **E 破温度计/汞瓶+汞珠可同标 packaging+spill**。
2. **gap / food**：gap 类型任何情况下不进 `predicted_risk_types`，只写 review_needed + per_type_checks；无 core 时 `auto=false, status=partial`；有 core 时只列 core；培养皿/样品皿成分不明样品不算食品。
3. **FP 确认门**：reagent 加 2 道角色门（单只敞口无储存场景→in_use；培养柜后排瓶不默认 stock）+ 全遮挡/虚焦背景/水槽不明容器 3 道 review 门（不列 reagent）；spill 加"只有清理动作/碎屑、无自由液体/珠状汞珠→不列"；heat 收紧 active heat 为明火/亮灯/数显/沸腾/蒸汽等直接指示；保留原「有标签块但不可辨→partial」与「历史图保留 partial」不伤既有 TP。

**为什么这些门不伤 r785 已知 TP（人工核对 v3 的 18 个 reagent TP）**：risk_044 是带磨口塞的试剂瓶（不是"敞口无盖"）；commons_353/326/335/324 都是多瓶/柜内/货架（不是单只，不是虚焦背景）；commons_141/108/245/092 不是"虚焦背景、连标签块都看不清"；commons_357 是多瓶台面；所有 reagent TP 都不在"以培养皿/培养瓶为主"的生物安全柜里；spill 的 5 个 TP 都有可见汞珠/湿滩（164 的左侧湿滩 v3 没看到，v3.1 只加了 C 的宽图左端提示，不保证）；heat 的 2 个 TP 都有明火。**预计 0–1 个已知 TP 误伤**（最需盯的是 commons_141 这类宽景和 commons_108 背景架）。

---

## 6. 预注册预期（回溯，非验收）

| 指标 | v3 实测 | v3.1 预期 | 依据 |
|---|---:|---|---|
| packaging recall | 1/5 | **3–4/5** | 055 高、082 中、010 中低；002 低 |
| 3 个 hit→miss 救回 | — | **2–3 个** | 055 + 082 为主；010 靠 D 门；不含 002 |
| gap violations | 1 | **0** | gap 永不进 predicted |
| 阴性自动 FP | 18/40 | **约 12（10–14）** | 门生效 10，执行噪声/新 packaging FP 1–4 |
| 保守命中 | 26/31（83.9%） | **28–29/31**（若 164 也救回可达 30） | 26 + 2~3 |
| 保守漏报 | 5/31（16.1%） | **2–3/31（6.5–9.7%）** | 若只救回 1 例 → 4/31=12.9%（不达标） |
| hit→miss（v3→v3.1） | — | **0（硬门槛）**；风险点：reagent 门误伤 1 个 TP（预计 ≤1） | 见 §5 人工核对 |

**失败判据（预注册）**：出现任何 v3 hit→v3.1 miss；或 gap 违规 >0；或漏报仍 >3/31。若只达成 gap=0 而漏报 ≥4/31，则本轮不通过，需看 per-type 是 055/082 哪个没救回再诊断，不能靠继续堆 prompt 逐样本打补丁。

---

## 7. 限制

- r785 已被 v3 诊断与 v3.1 措辞设计使用，**本轮任何分数都是回溯调试，不是独立验收**；fresh holdout 才能作为验收。
- 所有"预计救回/压 FP"都是读图 + 读预测后的回溯估计，未重跑；模型执行一致性、角度差异可能让实际值偏离 1–2 个样本。
- `commons_167` 的 culture 门、`epa_mercury_jars` 的"无法确认是试剂容器"门、`extkimi_004` 的"远景/虚焦"门都带主观判断，实际未必每次都生效；因此 FP 给了 10–14 区间。
- active heat 收紧会让 `commons_317` 的 heat 仍漏（v3 已漏），但该样本已由 reagent 命中，不影响样本级。
- 汞图多标签口径（extkimi_001/009/010、epa_big_piney）仍不统一；v3.1 的 D 只救"温度计+汞珠"而不救"碎片+汞珠"，可能让 packaging per-type FP 在阳性样本上升 1。
