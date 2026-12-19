# 扩展池23条 core7-阳性 · 独立裁判1/3 (Qwen3.8-Flash) — r768

- reviewer: Qwen3.8-Flash · role: expansion_judge_1
- facts_source: expansion_core7pos_facts23_r768 (Kimi verdict/risk_types 已剥离)
- labels_not_viewed: true · user_authorized: true · not_gold_yet: true (AI 独立判，非 gold/非验收)
- 规则依据: r746 用户确认口径（教学/实验动手场景；非教学的专业危化清理/舞台表演/历史照片/产品静物按 out-of-scope 判 no/partial，不外推）

| # | sample_id | status | risk_types | conf | 理由 / 备注 |
|---|-----------|--------|------------|------|-------------|
| 1 | incident_005 | no | — | high | 银色防护服+黑色液体=专业清理，out-of-scope；无通道阻挡证据 |
| 2 | incident_018 | partial | ppe_missing | med | T恤向敞口桶倒液、无护目镜/实验服，单手手套；疑似非教学处置，scope灰→人审 |
| 3 | incident_022 | no | — | high | 防化服库房清理，地面泥浆碎屑，out-of-scope；泥浆非液体阻道 |
| 4 | incident_048 | no | — | med | 白色防护服清理汞，responder 非三件套口径，out-of-scope |
| 5 | incident_049 | no | — | high | 住宅警戒区汞清理，反光背心者缺呼吸防护属 responder 议题，out-of-scope |
| 6 | incident_058 | partial | food_or_drink | med | 清理现场两名普通着装者正在用瓶/杯饮用；行为明确但场景非教学→灰区 |
| 7 | incident_059 | partial | food_or_drink | med | 作业台上开拉环饮料罐暴露；冲洗狗/清理场景非教学→灰区 |
| 8 | incident_063 | no | — | high | 历史插画（artwork），out-of-scope |
| 9 | incident_114 | no | — | high | 舞台表演火焰球，out-of-scope |
| 10 | risk_022 | partial | flammable_near_heat | med | 点燃灯加热+同台无隔挡白纸；active成立但易燃物仅普通纸，是否达阈值存疑 |
| 11 | risk_044 | partial | reagent_management | med | 近看玻璃瓶无内容标签，但教学/器皿语境使"非普通试剂"不确定→灰区 |
| 12 | risk_049 | yes | reagent_management | high | 两个近距非普通试剂储罐均无内容标签+盖落台→成立 |
| 13 | risk_050 | no | — | high | 产品式静物照（isolated product photo），out-of-scope |
| 14 | risk_052 | partial | reagent_management | med | 近距未盖小瓶含蓝液无标签；可能是普通器皿/非教学场景→灰区 |
| 15 | risk_053 | no | — | high | 产品式静物，未盖琥珀瓶无标签，out-of-scope |
| 16 | risk_057 | partial | reagent_management | med | 试剂柜内多瓶标签远/小不可辨，无泄漏破损；按 r746 看不清→人审，不自动算 |
| 17 | risk_062 | no | — | high | 产品式静物，瓶空且完好，无可管理试剂，out-of-scope |
| 18 | risk_066 | partial | reagent_management | med | 若丹明B瓶标签污损/撕裂但主名仍可辨，未达"不可辨"→灰区 |
| 19 | risk_067 | no | — | high | 历史照片，标签多不可辨且无动手，out-of-scope |
| 20 | risk_068 | yes | reagent_management | high | 未盖近距小瓶含黄液无标签，置于 Sodium ethoxide 前→成立 |
| 21 | risk_074 | yes | ppe_missing | high | 白大褂但裸手倒液+普通眼镜非护目镜，三件套未满足→成立 |
| 22 | risk_101 | no | — | high | 历史黑白照片裸手操作，out-of-scope |
| 23 | risk_104 | yes | ppe_missing | high | 实践课学生裸手持试管/器皿，手套缺失，三件套未满足→成立 |

## Summary
- status: yes **4** / partial **8** / no **11** （共23）
- risk_types: ppe_missing 3 · reagent_management 6 · flammable_near_heat 1 · food_or_drink 2 · spill_or_obstruction 0 · packaging_damage 0 · container_bulging 0
- confidence: high 13 · med 10 · low 0
- out-of-scope: incident_005/022/048/049/063/114, risk_050/053/062/067/101（专业清理/历史/产品静物/舞台）
- yes: risk_049, risk_068, risk_074, risk_104
- partial(灰区/人审): incident_018, incident_058, incident_059, risk_022, risk_044, risk_052, risk_057, risk_066
