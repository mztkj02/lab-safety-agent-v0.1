# 扩展池23阳性 · 独立裁判 3/3 GLM-5.4（core7 scope）r768

- reviewer: GLM-5.4（expjudge-glm-r768），role=expansion_judge_3，task-162
- 输入：`expansion_core7pos_facts23_r768.json`（仅 Kimi 视觉证据）+ `risk_definition_user_confirmed_r746.md`
- labels_not_viewed=true；未看其他裁判 / Kimi verdict / 快照 / 标签；**未打开图片，纯文本判定**；user_authorized=true；not_gold_yet=true
- 写出时间：2026-12-20 05:36 +08:00（约）

## 状态口径（本裁判采用）

| status | 含义 |
|---|---|
| yes | r746 规则要素在证据中全部成立，且场景属于教学/实验动手范围 |
| partial | (a) 某个规则要素未被证据确认 → human_review=true；或 (b) 条件成立但场景明显非教学（专业危化清理 / 舞台表演 / 历史图片 / 产品静物）→ out_of_scope=true |
| no | 无 core7 条件成立（要素缺失、豁免，或 out-of-scope 且看不到条件） |

`risk_types` 列出已成立或待审的 core7 类型；**out_of_scope=true 的 partial 不应计入教学范围阳性**。

## 汇总

| status | n | 样本 |
|---|---|---|
| yes | 6 | risk_022, risk_049, risk_052, risk_066, risk_068, risk_074 |
| partial · 范围内待人审 | 3 | risk_044, risk_057, risk_104 |
| partial · 非教学 out-of-scope | 8 | incident_018, incident_048, incident_049, incident_058, incident_059, risk_050, risk_053, risk_101 |
| no | 6 | incident_005, incident_022, incident_063, incident_114, risk_062, risk_067 |

按类型（列出数 / 其中 yes）：ppe_missing 6/1 · reagent_management 8/4 · flammable_near_heat 1/1 · food_or_drink 2/0 · spill_or_obstruction 0 · packaging_damage 0 · container_bulging 0。

教学范围内：yes 6，partial 3，no 0。非教学：partial 8，no 6。

## 逐图

| sample_id | status | risk_types | scope | conf | 要点 |
|---|---|---|---|---|---|
| incident_005 | no | [] | out | 0.60 | 专业危化清理；大片液体但无"阻挡通道/出口"证据；T恤人员是否动手不明 |
| incident_018 | partial | ppe_missing | out | 0.80 | T恤倾倒深色液体入敞口桶，无护目镜/防护服；非教学处置场景 |
| incident_022 | no | [] | out | 0.60 | 专业清理队；背向者面罩"无法确认"≠缺失；泥浆地面无明确阻挡 |
| incident_048 | partial | ppe_missing | out | 0.85 | 白色防护服+手套但无护目镜/面部防护，徒手整理包装物 |
| incident_049 | partial | ppe_missing | out | 0.85 | 仅高可视背心+普通衣物+手套直接搬运，无面部/呼吸防护 |
| incident_058 | partial | food_or_drink | out | 0.90 | 污染清理现场旁正在用瓶/杯饮水（已开封、饮用中） |
| incident_059 | partial | food_or_drink | out | 0.85 | 清理作业台上已开拉环、罐口暴露的饮料 |
| incident_063 | no | [] | out | 0.80 | 历史插画非真实实验室；纸张在桌下而非同台面≤50cm |
| incident_114 | no | [] | out | 0.85 | 舞台火焰表演；无实验台热源+独立易燃物构型 |
| risk_022 | **yes** | flammable_near_heat | in | 0.80 | 点燃酒精灯加热烧瓶，同台面旁有散页白纸、无隔离（距离未量，按≤50cm默认） |
| risk_044 | partial | reagent_management | in | 0.50 | 近看无标签玻璃瓶，但是否"非普通器皿/非教学展示"不确定 → 人审 |
| risk_049 | **yes** | reagent_management | in | 0.80 | BioTek 分液器旁两个近距大储液瓶，均无内容物标签 |
| risk_050 | partial | reagent_management | out | 0.85 | 1000ml 试剂瓶装黄色液体、无标签，但为产品静物 |
| risk_052 | **yes** | reagent_management | in | 0.75 | 近景小瓶装深蓝液体、未盖盖、无标签 |
| risk_053 | partial | reagent_management | out | 0.80 | 棕色试剂瓶开盖无标签，但为产品静物且看似空瓶 |
| risk_057 | partial | reagent_management | in | 0.50 | 试剂柜标签多数可见、无明确无标签瓶；余者太小无法核 → 人审 |
| risk_062 | no | [] | out | 0.60 | 产品静物；带刻度普通螺口瓶、空瓶、无标签 |
| risk_066 | **yes** | reagent_management | in | 0.85 | Rhodamine B 棕色瓶标签大面积污损/磨蚀/撕裂（破损即算） |
| risk_067 | no | [] | out | 0.80 | 历史照片；标签无法核对，无动手操作 |
| risk_068 | **yes** | reagent_management | in | 0.85 | 未盖盖、无标签的黄色液体小瓶近景（后方 Sodium ethoxide 瓶有标签） |
| risk_074 | **yes** | ppe_missing | in | 0.90 | 白大褂者向废液漏斗倾倒，倾倒手未戴手套，眼镜非密封护目镜 |
| risk_101 | partial | ppe_missing | out | 0.90 | 历史黑白照片：白大褂徒手操作、无护目镜 |
| risk_104 | partial | ppe_missing | in | 0.60 | 学生白大褂+护目镜、裸手；006 式豁免与"handling glassware"是否动手不明 → 人审 |

## 关键说明

- **spill_or_obstruction 无一成立**：所有泄漏图都缺少"明确阻挡通道/出口"的证据（5A 要求液体 AND 阻挡），且多为专业清理场景。
- 23 条事实中无 packaging_damage / container_bulging 类证据。
- 8 条 out-of-scope partial 都有明确可见的 core7 条件（清理时缺 PPE、现场饮用/开罐饮料、产品静物中无标签试剂瓶），但不是教学/实验场景。
- 范围内待人审三条：risk_044（非普通器皿 vs 教学仪器）、risk_057（柜内标签不可读）、risk_104（手套 vs 用户 006 式豁免的边界）。
- 唯一在 yes 中未被证据直接量化的要素：risk_022 纸张与酒精灯的距离（若 >50cm 应降为 no）。
- 纯文本判定；JSON 中每条含 reasons / notes / out_of_scope / human_review。
