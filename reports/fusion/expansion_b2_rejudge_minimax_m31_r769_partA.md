# 扩展池 batch2 · 第三票复判（替补 GLM-5.4）partA — MiniMax M3.1 Flash (CommandCode)

- **reviewer**: MiniMax M3.1 Flash (CommandCode)
- **role**: expansion_b2_third_model_rejudge_glm_replacement
- **生成时间**: 2026-12-20 07:25 +08:00
- **输入**: `D:\XHHinfo\tmp\expansion_b2_rejudge_r769\glm_a_input.json`（17 条；pair = Qwen + DeepSeek 或全同一致）
- **口径基准**: `reports/fusion/risk_definition_user_confirmed_r746.md`（用户确认的 7 类风险口径）
- **user_authorized**: true ｜ **labels_not_viewed**: true ｜ **not_gold_yet**: true
- **输出**: `reports/fusion/expansion_b2_rejudge_minimax_m31_r769_partA.json` / `.md`

## 复判方法

独立依据每条的 `facts_text`（视觉证据 + `active_heat_observation`）按 r746 用户确认口径与 scope 判定；`pair_conclusion` / `pair_reasons` **仅作参考**，可同意亦可反对。`agrees_with_pair` 仅当 **rejudge_visual_status 与 pair_conclusion.visual_status 相同**，且 **rejudge_risk_types 集合与 pair_conclusion.risk_types 集合相等** 时为 `true`（`out_of_scope` 不参与该严格判定）。本批未读取首筛、其他 judge 或任何标签。

判读口径速查（r746）：
- **1A ppe_missing**：台前动手＝白大褂+护目镜+手套三件套；006 式（白大褂+持试管、无护目镜/手套）＝正常；参观/办公/示教豁免。
- **2A reagent_management**：只算近看可见的标签缺失/破损/不可辨＋非普通器皿/教学展示；远距/柜内看不清 → 人审；柜内清晰可见的无标签瓶＝算。
- **3B/5A/6A/7A/4B**：active 加热（≤15s 窗口）、可见液体滩/明确阻挡通道出口、包装破裂且无菌屏障破坏、容器明显鼓胀、食品已开封/暴露。
- **scope**：历史照片/版画、展示柜与藏品陈列等非在用动手场景 → `out_of_scope`。

---

## 结论概览

| 指标 | 值 |
|---|---|
| 条目数 | 17 |
| 与 pair 结论一致（status + risk_types 严格相等） | **17** |
| 与 pair 结论不一致 | **0** |
| visual_status 分布 | yes 5 ／ partial 7 ／ no 5 |
| risk_types 分布 | ppe_missing 5 ／ reagent_management 6 ／ 无类型 6 ／ 其余 core7 均 0 |
| out_of_scope = true | 6（010, 085, 087, 088, 089, 314） |
| confidence 分布 | high 3 ／ medium_high 7 ／ medium 7 |

**逐条明细**

| # | sample_id | status | risk_types | agrees_with_pair | conf | out_of_scope |
|---|---|---|---|---|---|---|
| 1 | commons_005 | partial | reagent_management | ✅ | medium | false |
| 2 | commons_010 | no | — | ✅ | medium_high | true |
| 3 | commons_011 | partial | reagent_management | ✅ | medium | false |
| 4 | commons_072 | partial | ppe_missing | ✅ | medium | false |
| 5 | commons_085 | no | — | ✅ | medium_high | true |
| 6 | commons_087 | no | — | ✅ | medium_high | true |
| 7 | commons_088 | no | — | ✅ | medium | true |
| 8 | commons_245 | partial | reagent_management | ✅ | medium | false |
| 9 | commons_089 | no | — | ✅ | medium_high | true |
| 10 | commons_092 | partial | reagent_management | ✅ | medium_high | false |
| 11 | commons_099 | yes | ppe_missing | ✅ | high | false |
| 12 | commons_108 | partial | reagent_management | ✅ | medium | false |
| 13 | commons_115 | yes | ppe_missing | ✅ | high | false |
| 14 | commons_308 | yes | ppe_missing | ✅ | medium_high | false |
| 15 | commons_311 | yes | reagent_management | ✅ | high | false |
| 16 | commons_312 | yes | ppe_missing | ✅ | medium_high | false |
| 17 | commons_314 | partial | — | ✅ | medium | true |

---

## 逐条理由

**1. commons_005 — partial / reagent_management（agree ✅, medium, in scope）**
在用实验室开放货架与工作台密集摆放试剂瓶。标签 "Several labels are visible, but others are small, turned away, or obscured by the crowded arrangement"：部分因瓶体过小、背向或被拥挤摆放遮挡而无法确认。未达 2A 要求的"近看清晰缺失/破损"，但属在用工作台而非远距/柜内场景 → 记 partial 转人审。`turned away` 属朝向问题，单独不足以构成缺失。

**2. commons_010 — no / —（agree ✅, medium_high, out_of_scope）**
事实明确为 "black-and-white historical photograph"，标签不可辨且燃烧器不 active。档案性影像，无动手操作、无液体/破损/鼓胀 → 不计 core7。

**3. commons_011 — partial / reagent_management（agree ✅, medium, in scope）**
中央台被纸张、书、电子设备与散线覆盖；后方工作台若干试剂瓶标签 "too small or distant to read" → 2A 远距看不清 → 人审。台面堆叠未显示可见液体滩、也未明确阻挡通道/出口 → 5A 不成立；远处白大褂者无 PPE 缺失描述。

**4. commons_072 — partial / ppe_missing（agree ✅, medium, in scope）**
"A bare hand holds a long thin NMR sample tube... No glove is worn" 为确证事实；但 "the tight crop does not show a laboratory coat or eye protection"，006 式豁免的前提（白大褂在身）无法确认 → 既不能确证也不能排除 → partial ppe_missing。

**5. commons_085 — no / —（agree ✅, medium_high, out_of_scope）**
"glass display cabinet contains numerous vintage reagent bottles"：陈列收藏场景（2A 教学展示豁免），标签泛黄/隔玻璃难辨属老化与观看条件，非近看清晰缺失；"no leak or breakage is evident"。

**6. commons_087 — no / —（agree ✅, medium_high, out_of_scope）**
展示柜藏品，"no active use or visible leak is shown"；标签 aged/faint/部分被挡不构成近看清晰缺失。

**7. commons_088 — no / —（agree ✅, medium, out_of_scope）**
玻璃搁架上的 vintage 带塞试剂瓶，属陈放无 active 使用，容器完整无溢出；"turned away" 是朝向而非缺失/破损。
*注*：与 commons_005 措辞相近但结论不同——commons_005 是在用工作台/开放货架（in scope），本条为藏品陈列（out of scope），场景性质决定分档。

**8. commons_245 — partial / reagent_management（agree ✅, medium, in scope）**
化学品储存间（lab_gas_storage）层架密排瓶罐、标签多小号，侧台下方两个较大容器 "their markings are not readable at this resolution"；属在 scope 储存现场但无确证缺失 → 2A 人审。

**9. commons_089 — no / —（agree ✅, medium_high, out_of_scope）**
"historical laboratory engraving"，标签过小/过远无法评估；历史插画非在用现场。

**10. commons_092 — partial / reagent_management（agree ✅, medium_high, in scope）**
"A person in a white coat holds up a test tube" 即 006 式（白大褂+持试管）→ 不判 ppe_missing；后排大量试剂瓶标签 "cannot be read at this distance" → 2A 远距 → 人审 partial。

**11. commons_099 — yes / ppe_missing（agree ✅, high, in scope）**
"A person in a shirt... adjusts its top with bare hands. No lab coat, gloves or eye protection are visible"：台前动手、三件套全缺；006 豁免前提（白大褂）确证不成立 → yes。其余 core7 无证据（active_heat=no）。

**12. commons_108 — partial / reagent_management（agree ✅, medium, in scope）**
人物处理的是仪器打印件而非化学品 → 不计 ppe；正后方一排琥珀试剂瓶标签 "pale, apparently blank or unreadable" ——距离属近看但"apparently"表明是疑似，未达确证 → partial 人审。区分 partial 与 yes 的关键在"apparently"这一不确定措辞，而非拍摄距离。

**13. commons_115 — yes / ppe_missing（agree ✅, high, in scope）**
"A person in a suit... adjusts it with bare hands. No lab coat, gloves or eye protection are visible"：台前动手三件套全缺 → yes。同台面琥珀瓶无标签异常描述，不另计 reagent_management。

**14. commons_308 — yes / ppe_missing（agree ✅, medium_high, in scope）**
护目镜＋蓝手套到位，但 "wears a purple knitted top and apron-like garment rather than a laboratory coat, leaving the forearms uncovered"：围裙不等同实验服，1A 三件套为合取要求、缺一即不满足 → yes；006 豁免情形相反、不适用。
*口径敏感性最高的一条*：若 1A 改为"护目镜+手套即可（或围裙可替代实验服）"，本条将转为 no。

**15. commons_311 — yes / reagent_management（agree ✅, high, in scope）**
通风橱内 "Several front-facing labels are blank, partly obscured or not legible"，且为 "stored stock" 库存试剂（非普通器皿/教学展示）→ 2A 近看可判定的标签缺失成立 → yes。本批 reagent_management 中证据最硬的一条。

**16. commons_312 — yes / ppe_missing（agree ✅, medium_high, in scope）**
"person in a blue short-sleeved shirt leans into a hood and works with both arms inside; ordinary eyeglasses are visible and no lab coat is worn"：普通近视眼镜不属护目镜，无手套、无实验服 → 三件套缺两项 → yes；006 豁免不适用。
*人审提示*：事实另述 "Large waste bins and chairs occupy the floor between the hood and wooden door"，疑似通道/出口堆物，但未写明明确阻挡出口或通道，未满足 5A"明确阻挡"要件，故不计入 risk_types。

**17. commons_314 — partial / —（agree ✅, medium, out_of_scope）**
通风橱内壁与玻璃装置熏黑、台面烟灰碎屑、衬里损坏，属灾后/待清理现场且无人在场动手。逐条核 core7：非液体滩（烟灰属干性残留，按 5A 陈旧干渍只人审）；非包装破损；未见容器明显鼓胀；active_heat=unclear → 3B 不成立；残留瓶体 "any labels or contents are obscured by the damage and resolution" → 2A 只能人审 → partial 且 risk_types 为空，并标 out_of_scope。
*注*：partial 搭配空 risk_types 表示"整帧人审、无可断言的 core7 类型"，不表示存在未命名的风险类型。

---

## 说明与限制

- 本批 17 条 `facts_text` **均未给出** 可见液体、正在泄漏、包装破裂或容器鼓胀的正面证据，因此 `flammable_near_heat` / `food_or_drink` / `spill_or_obstruction` / `packaging_damage` / `container_bulging` 命中数均为 0 —— 属事实缺失而非漏判。
- 标签可读性是本批主轴分档线：近看可判定的空白/缺失 → yes；仅过小/背向/遮挡或"apparently"疑似 → partial；陈列与历史影像 → out_of_scope + no。
- 006 式豁免按其前提（白大褂在身）判定：commons_092 豁免成立、commons_072 前提不可见故 partial、commons_099/115 确证无实验服故 yes。
- 本结果为第三票替补输出（GLM-5.4 因 HTTP429 未参与），按 r761 协议仍为 `not_gold_yet`，需与 pair 一致后方可进入 gold 流程。
