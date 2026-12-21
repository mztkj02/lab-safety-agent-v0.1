# 扩展池batch2 50阳性 · GLM-5.4 裁判 part2 (r769)

- reviewer: GLM-5.4 · role: expansion_b2_judge_3_part2 · task: task-181
- facts_source: `expansion_b2_facts50_r769.json`（仅事实；未读原GLM/其他judge/首筛verdict）· 口径: `expansion_judge_protocol_r769.md` + `risk_definition_user_confirmed_r746.md`
- labels_not_viewed=true · user_authorized=true · not_gold_yet=true · 仅AI判定，非gold
- 范围: 20 条 commons_093, 095, 099, 100, 101, 108, 109, 112, 115, 308, 311, 312, 314, 317, 321, 323, 324, 326, 331, 334
- 生成: 2026-12-20 (Asia/Shanghai) · 增量写入（5/10/15/20）· 未commit

## 判定口径（本judge应用）

- ppe_missing: 台前动手三件套（实验服+护目镜+手套）。006式（白大褂+持试管/常规持玻璃器皿、无护目镜/手套）=正常 → 边界记 partial；**主动操作设备/ apparatus 且面部贴近**（093/100/109）或**完全无实验服**（099/115/312）→ yes。普通眼镜不算护目镜。护目镜+手套齐全但以围裙/针织衫替代实验服、前臂裸露（308/334）→ partial（严格1A为缺实验服）。
- reagent_management: 近看明确空白标签（311 hood内正面朝向标签空白）→ yes；带 hedge（"apparently blank" 108）、不可读/过远/被遮挡（317/321/324/326）→ partial；危险品警示面板可见（323）说明标签存在，仅细字不可读 → partial 偏保守。
- flammable_near_heat: 需 active + 独立**明确易燃物**。331 明火+H2SO4/HCl 瓶：酸为腐蚀品非易燃，不满足"易燃"要件 → partial 且不列 core7（建议人审/考虑扩展口径）。317 加热状态不可读 → partial。
- spill_or_obstruction: 5A 要求液体滩/泄漏 + 阻挡；312 地面垃圾桶/椅子、314 干燥烟灰均为纯阻挡/干残留 → 不计 core7，仅备注。
- out_of_scope: 20 条均为教学/实验动手场景或实验室静物，无工业/舞台/历史插画/产品静物 → 0。

## 简表

| sample_id | visual_status | risk_types | conf | reasons (摘要) | out_of_scope |
|---|---|---|---|---|---|
| commons_093 | yes | ppe_missing | high | 白大褂但双手裸露调整通电台式设备部件，面部贴近，无护目镜；超出006式 | false |
| commons_095 | partial | ppe_missing | med | 两人白大褂、裸手 handling 瓶与台式 apparatus、无护目镜；006式边界 | false |
| commons_099 | yes | ppe_missing | high | 仅穿衬衫，裸手调整金属容器顶部，无实验服/手套/护目镜 | false |
| commons_100 | yes | ppe_missing | high | 白大褂但裸手操作细长玻璃管贴近面部，仅普通眼镜 | false |
| commons_101 | partial | reagent_management | low | 持鳄鱼皮标本场景；后排试剂瓶标签过远/褪色无法判定 | false |
| commons_108 | partial | reagent_management | med | 仪器后一排棕色试剂瓶标签"apparently blank or unreadable"；非动手无PPE问题 | false |
| commons_109 | yes | ppe_missing | high | 白大褂但裸手调整大型玻璃分离装置旋塞，无护护目镜、眼部贴近 | false |
| commons_112 | partial | ppe_missing | med | 白大褂、裸手 handling 玻璃容器、无护目镜；006式边界 | false |
| commons_115 | yes | ppe_missing | high | 穿西装贴近并裸手调整玻璃装置，三件套全无 | false |
| commons_308 | partial | ppe_missing | med | 护目镜+蓝手套齐全，但针织衫+围裙无实验服、前臂裸露 | false |
| commons_311 | yes | reagent_management | med | hood内多只试剂瓶正面标签空白（2A 柜内可见无标签=算） | false |
| commons_312 | yes | ppe_missing | high | 蓝色短袖双臂伸入hood操作，无实验服/手套，仅普通眼镜；地面垃圾桶/椅子阻挡不计core7 | false |
| commons_314 | partial | [] | low | hood火灾后焦黑、烟灰碎屑；无active热源、干残留、残瓶标签不可判 → 无core7类 | false |
| commons_317 | partial | flammable_near_heat, reagent_management | low | 两个通电台式底座加热状态不可读；邻近棕色瓶标签不可读 | false |
| commons_321 | partial | reagent_management | low | hood内拥挤器皿，大棕色瓶标签远景不可判定 | false |
| commons_323 | partial | reagent_management | low | 大试剂瓶危险品面板可见但细字不可读；开盖烧杯在hood内属正常 | false |
| commons_324 | partial | reagent_management | low | 危废卫星积存区标识合规；容器标签/内容不可读 | false |
| commons_326 | partial | reagent_management | low | 一排hood内存放棕色试剂瓶，标签过远/遮挡不可读 | false |
| commons_331 | partial | [] | med | 本生灯明火 + 紧邻 H2SO4/HCl 瓶无隔挡；酸非易燃，不满足"明确易燃物" | false |
| commons_334 | partial | ppe_missing | med | 护目镜+蓝手套，但短袖针织衫+围裙、前臂裸露无实验服 | false |

## 汇总

- reviewed 20 · visual_status: yes 7 / partial 13 / no 0
- risk_types（含partial候选）: ppe_missing 10 · reagent_management 8 · flammable_near_heat 1 · 其余 0
- risk_types（仅yes）: ppe_missing 6 · reagent_management 1
- confidence: high 6 / med 7 / low 7 · out_of_scope 0
- yes: 093, 099, 100, 109, 115 (ppe_missing) · 311 (reagent_management) · 312 (ppe_missing)

## 边界提示（供Lead合并参考）

1. 006式边界：095、112（白大褂+裸手持玻璃器皿）记 partial；若按用户"006正常"口径可视为正常。
2. 围裙替代实验服：308、334 护目镜+手套齐全，仅缺实验服/前臂覆盖 → partial；严格三件套口径可升 yes。
3. 331 明火旁酸瓶：真实隐患但不在当前 7 类定义内（酸非易燃）→ partial 无类别，建议人审或考虑用户可调的"活性热源旁化学品"口径。
4. 314 火灾后 hood：严重非 core7 隐患，建议人审。
5. 311 的 yes 依赖首筛"正面标签空白"描述（med），若全分辨率下仅为浅色/不可读 → 降 partial。
6. 101 为动物标本处理场景（非化学动手），标签问题需近看；若确认为老照片可标 out_of_scope。

文件: `reports/fusion/expansion_b2_judge_glm54_r769_part2.json` / `.md`
