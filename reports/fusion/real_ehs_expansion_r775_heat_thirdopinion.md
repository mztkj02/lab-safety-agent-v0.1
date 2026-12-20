# r775 heat 8 候选 · DeepSeek-V4.1-Flash 独立第三票（非 gold / 非验收）

- **reviewer**: `DeepSeek-V4.1-Flash (deepseek-account)`
- **role**: `r775_heat_third_opinion`
- **generated_at**: 2026-12-20T13:57:25+08:00
- **n**: 8（`extheat_004, 007, 013, 015, 016, 017, 029, 034`）
- **not_gold**: `true`（第三票，非金标，非验收，非人审标签）
- **输入**：仅 `data/real_ehs_expansion_r775/heat/manifest.json`（local_path/title/description）、8 张原图（`data/real_ehs_expansion_r775/heat/images/<id>.jpg`，逐张 `read_image`；仅对同一原图做放大裁剪看细节）、`reports/fusion/risk_definition_user_confirmed_r746.md`
- **JSON**: `reports/fusion/real_ehs_expansion_r775_heat_thirdopinion.json`

## 口径（r746 3B + r773）

`flammable_near_heat` = **active heat**（明火/通电/发热指示/刚熄仍烫 ≤15s） **+ 独立、明确可辨的易燃物** **+ 同台面 ≤50cm**。PPE 缺失按 r773 豁免、不计。本次是 heat 专项：`flammable_near_heat` 深评；其余 core7 未系统评分（8 帧中也无明显其他 core7）。阈值/距离用户可调。

字段语义：
- `visual_status`：整帧 core7 视觉结论，`yes`=清晰核心风险 / `partial`=灰区待审 / `no`=不满足；
- `active_heat`：`yes`=火焰/沸腾/冷凝/通电发热指示直接可见；`uncertain`=有加热装置但**本帧无法确认在加热**；`no`=无热线索；
- `risk_types`：仅 core7；`partial` 行填**候选类型（未确认）**；`[]`=未计任何 core7；
- `out_of_scope`：布尔；细节在 JSON `out_of_scope_notes`；
- `confidence`：0–1 数值（另附 high/medium/low 标签）。

## 汇总计数

| 维度 | 结果 |
|---|---|
| visual_status | **yes 0 / partial 3 / no 5** |
| active_heat | **yes 6 / uncertain 2 / no 0** |
| risk_types 行数 | `flammable_near_heat` **3**（全部 partial 候选）；`ppe_missing` 0、`reagent_management` 0、`food_or_drink` 0、`spill_or_obstruction` 0、`packaging_damage` 0、`container_bulging` 0 |
| 确认 yes | **0 / 8** |
| partial 行 | `extheat_004`, `extheat_013`, `extheat_015` |
| no 行 | `extheat_007`, `extheat_016`, `extheat_017`, `extheat_029`, `extheat_034` |
| active_heat=yes | 004, 013, 015, 016, 029, 034 |
| active_heat=uncertain | 007, 017 |
| out_of_scope=true | 0（034 标为演示/展示 scope 边缘） |
| confidence | min 0.55 / mean 0.696 / max 0.84（high 2 / medium 4 / low 2） |

**结论**：8 条 heat 候选中，**没有一条达到 core7 确认阳性**——没有任何一帧显示 active heat 同台 ≤50cm 内有**独立、明确可辨的易燃物**。3 条为低/中置信 `flammable_near_heat` 灰区候选（004/013/015），5 条为 no。active heat 直接可见 6 条，2 条（007/017）无法从静态画面确认。

## 逐图判定

| # | sample_id | visual_status | active_heat | risk_types | out_of_scope | confidence | 画面证据与理由 |
|---|---|---|---|---|---|---|---|
| 1 | extheat_004 | partial | yes | flammable_near_heat（候选） | false | 0.62 (medium) | 右下本生灯口清晰**蓝色明火**，左侧燃烧匙内焦黑残渣、上方见烟 → active_heat=yes。火焰左约 10–15cm 玻璃烧杯盛琥珀色液体；中后约 20–30cm 半透明塑料瓶盛乳白色液体、无可见标签；两者均无法辨明为易燃物（标题为糖的受热/燃烧试验，烧杯更像试验溶液）；橙黄胶管为灯的气路。无“独立明确易燃物”→ partial 人审。 |
| 2 | extheat_007 | no | uncertain | [] | false | 0.78 (medium) | 白色台面蓝色电热套内圆底烧瓶盛无色液体，控制盒旋钮+电源线接入；但无火焰/炽红/蒸汽/冷凝/沸腾、无读数 → active_heat=uncertain。接收烧杯为冰水浴，垫锡箔/白纸巾；台面仅玻璃、金属、纸巾，50cm 内无独立明确易燃物 → no（即便按加热中也缺易燃物要件）。 |
| 3 | extheat_013 | partial | yes | flammable_near_heat（候选） | false | 0.55 (low) | 油浴中圆底烧瓶盛深红棕色液体，置蓝色 DRAGON LAB 加热搅拌器；数码屏亮（数字过曝不可读）、两枚绿色指示灯亮，回流冷凝管内壁见冷凝液滴、瓶内液缘见小气泡 → 推定 active_heat=yes（中等置信）。台面无标签/可辨试剂瓶；仅左后小塑料杯棕褐色不明液体与左侧另一套装置 → 不满足“独立明确易燃物”，仅低置信 partial 人审。 |
| 4 | extheat_015 | partial | yes | flammable_near_heat（候选） | false | 0.58 (low) | 通风橱：蓝色加热器油浴（玻璃槽+锡箔）中烧瓶盛深蓝绿色液体（钠-二苯甲酮 ketyl 色），加热器绿色指示灯亮；斜置冷凝管内壁见成串冷凝液滴 → active_heat=yes。标题为**干/无氧甲苯蒸馏**：甲苯确为明确易燃物，但它就是被加热蒸馏的工艺液体本身，按“独立”严格读法不计；后方带漏斗棕色瓶无标签、内容不可辨；接收瓶属同流程。→ low 置信 partial 灰区（若把工艺溶剂计作易燃物则应为 yes）。 |
| 5 | extheat_016 | no | yes | [] | false | 0.72 (medium) | 500mL 三口瓶盛淡黄色液体置黑色电热套；中柱/支管包铝箔、插温度计（顶端被画幅截断）；右侧支管冷凝段与瓶壁见密集冷凝液滴 → active_heat=yes。标题/描述为**硝酸蒸馏**：硝酸是氧化剂/腐蚀性酸而非易燃物；画面无独立明确易燃物（玻璃、铝箔、窗框、失焦蓝物）→ no；腐蚀/氧化不在 core7。 |
| 6 | extheat_017 | no | uncertain | [] | false | 0.68 (medium) | 教学实验室：编织式电热套内圆底瓶盛橙琥珀液体（颜色来自液体，非炽红发热体），电热套有电源线接入；但分馏柱/冷凝管及支管**干净干燥无冷凝**、瓶内无沸腾/蒸汽、无指示灯/温控读数 → active_heat=uncertain。台面仅玻璃/金属支架/线；背景远处蓝液烧杯、红盖瓶不在同台近区且内容不明 → no。 |
| 7 | extheat_029 | no | yes | [] | false | 0.84 (high) | 左侧蓝色加热器上玻璃水浴中圆底瓶内深褐液体**剧烈起泡/沸腾**（泡沫充满瓶体至瓶颈，浴壁/瓶颈见冷凝液滴）→ active_heat=yes 明确。右侧悬夹另一烧瓶橙黄液体、内壁见液滴；大量橙色胶管、前景失焦压力表；画面无试剂瓶/标签、无独立明确易燃物 → 仅 active heat 不构成 core7，no。 |
| 8 | extheat_034 | no | yes | [] | false（scope 边缘） | 0.80 (high) | 暗背景下**9 个金属小罐一字排开**，每罐口清晰彩色明火（粉/洋红/橙黄/白/绿/青/蓝/紫等）→ active_heat=yes 明确。标题/描述为甲醇金属盐溶液浸棉燃烧的焰色展示：燃烧的甲醇-棉即各火焰**自身燃料**，不构成“独立明确易燃物”；罐旁无其他容器/试剂瓶 → 不判 flammable_near_heat，no。演示/展示性焰色为 scope 边缘；9 处明火属一般消防关注，非 core7。 |

## 关键灰区与给 Lead 的提示

1. **3 条 partial 都是“active heat 已确认/推定 + 邻近液体未定性”，没有一条存在明确可辨的独立易燃物**：
   - `004` active 明火确定；邻近琥珀色液体（烧杯）与乳白液体（无标签塑瓶）不能从画面认作易燃物；
   - `013` 活性加热为中等置信推定（屏亮/LED/冷凝滴/小气泡）；仅反应液与一小杯棕色不明液体；
   - `015` active 明确（冷凝滴+指示灯）；甲苯是工艺液体本身，**“独立”口径是唯一争点**：若用户/Lead 认为蒸馏中的甲苯算 flammable near heat，则 015 → yes；按严格“独立”读法则为 partial/不确认。
2. **`034`**：9 处同时明火是真实消防关注，但甲醇是各燃烧器自身燃料（非独立），且场景为焰色演示/展示（scope 边缘）。本次 `out_of_scope=false` 但在 notes 中标注，是否按演示场景排除请 Lead/用户裁。
3. **`007/016/017/029`**：016、029 active heat 明确（冷凝/沸腾），007、017 仅装置可见无法确认；四者均**无**独立明确易燃物 → active heat 本身不是 core7 风险，判 no。
4. 8 帧均**无人物**，PPE 不适用（r773 已豁免）；未把无标签瓶、湿痕、胶管、铝箔等强行计为其他 core7。

## 限制与独立性披露（重要）

- **第三票；非 gold；非验收；非人类标签；非独立测试集；非训练就绪**。只审这 8 条；只深评 `flammable_near_heat`；PPE 按 r773 豁免。
- 单张静图无法核验时间条件（刚熄 ≤15s、最后发热指示、持续时长）与不可见标签/内容；`007/017` 的 active_heat 因此为 uncertain。50cm 同台距离为目测估计（无标尺），阈值用户可调。
- 无标签瓶、琥珀色液体、橡胶管等未被假定为“明确易燃物”；`013` 数码屏数字过曝不可读；模型视觉判读存在误差可能，confidence 已反映。
- **独立性披露**：逐图判断由 8 张原图 + manifest + r746 独立形成，未打开 Lead 首筛报告或 CommandCode DS 第二意见报告。但在 8 张原图看完、初判已形成后，为核对 3B 措辞做的一次 `*r775*` 定向 grep **误命中并显示了** Lead 首筛（heat_screen）、DS 第二意见、heat adjudication 的若干摘录行。未读任何完整报告，但**对他人票的严格盲态未保持**；最终落盘（含 partial 行填候选类型的约定、013/015 的低置信 partial 判定）是在知晓这些摘录后定稿的。请 Lead 在采用本第三票时据此折价。
- 与 Lead/DS 的一致性未计算（`agreement_with_lead_or_ds: not_computed`）。

## 文件

- `reports/fusion/real_ehs_expansion_r775_heat_thirdopinion.json`
- `reports/fusion/real_ehs_expansion_r775_heat_thirdopinion.md`
