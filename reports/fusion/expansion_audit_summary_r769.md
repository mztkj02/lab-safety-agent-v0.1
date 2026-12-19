# 扩展池Kimi首筛batch2汇总 r769（393图；AI首筛非gold）

- batch2筛 **393/393**（覆盖完整=True）；5组Kimi Code 278图 + risk_ppe 40 + incubator 48（部分）；余27图（PPE14+inc13）因Kimi Code/同济Kimi/SenseNova 429，由Lead读contact sheet补筛（低置信已注明）。
- **core7：yes 17 / partial 33 / no 343**；阳性共 **50图**（yes17/partial33）。
- core7类型：{'reagent_management': 25, 'ppe_missing': 23, 'flammable_near_heat': 3}；扩展类型：{'chemical_container_storage': 13, 'cable_management': 12, 'open_liquid_container': 20, 'gas_cylinder_label_wear': 3, 'dirty_floor': 1}；active yes 13；safety_relevant 90。

## 分组
| 组 | 图数 | yes/partial/no |
|---|---:|---|
| lab_autoclave_equip | 54 | 0/2/52 |
| lab_chem_glass | 59 | 1/6/52 |
| lab_fume_chemist | 58 | 12/11/35 |
| lab_gas_storage | 53 | 0/1/52 |
| lab_incubator_biosafety_fire | 48 | 2/2/44 |
| lab_incubator_biosafety_fire_lead_topup | 13 | 0/0/13 |
| lab_research_chrom | 54 | 1/5/48 |
| risk_ppe | 40 | 1/3/36 |
| risk_ppe_lead_topup | 14 | 0/3/11 |

## 阳性列表（待3模型共识）
| ID | 组 | status | 类型 |
|---|---|---|---|
| commons_005 | lab_chem_glass | partial | reagent_management |
| commons_010 | lab_chem_glass | partial | reagent_management |
| commons_011 | lab_chem_glass | partial | reagent_management |
| commons_072 | lab_chem_glass | yes | ppe_missing |
| commons_085 | lab_chem_glass | partial | reagent_management |
| commons_087 | lab_chem_glass | partial | reagent_management |
| commons_088 | lab_chem_glass | partial | reagent_management |
| commons_245 | lab_gas_storage | partial | reagent_management |
| commons_089 | lab_fume_chemist | partial | reagent_management |
| commons_092 | lab_fume_chemist | partial | reagent_management |
| commons_093 | lab_fume_chemist | yes | ppe_missing |
| commons_095 | lab_fume_chemist | yes | ppe_missing |
| commons_099 | lab_fume_chemist | yes | ppe_missing |
| commons_100 | lab_fume_chemist | yes | ppe_missing |
| commons_101 | lab_fume_chemist | partial | reagent_management |
| commons_108 | lab_fume_chemist | partial | reagent_management |
| commons_109 | lab_fume_chemist | yes | ppe_missing |
| commons_112 | lab_fume_chemist | yes | ppe_missing |
| commons_115 | lab_fume_chemist | yes | ppe_missing |
| commons_308 | lab_fume_chemist | yes | ppe_missing |
| commons_311 | lab_fume_chemist | yes | reagent_management |
| commons_312 | lab_fume_chemist | yes | ppe_missing |
| commons_314 | lab_fume_chemist | partial | reagent_management |
| commons_317 | lab_fume_chemist | partial | flammable_near_heat,reagent_management |
| commons_321 | lab_fume_chemist | partial | reagent_management |
| commons_323 | lab_fume_chemist | partial | reagent_management |
| commons_324 | lab_fume_chemist | partial | reagent_management |
| commons_326 | lab_fume_chemist | partial | reagent_management |
| commons_331 | lab_fume_chemist | yes | flammable_near_heat |
| commons_334 | lab_fume_chemist | yes | ppe_missing |
| commons_335 | lab_fume_chemist | partial | reagent_management |
| commons_141 | lab_research_chrom | partial | reagent_management |
| commons_345 | lab_research_chrom | partial | reagent_management |
| commons_353 | lab_research_chrom | partial | reagent_management |
| commons_355 | lab_research_chrom | partial | reagent_management |
| commons_356 | lab_research_chrom | yes | ppe_missing |
| commons_357 | lab_research_chrom | partial | reagent_management |
| commons_045 | lab_autoclave_equip | partial | ppe_missing |
| commons_047 | lab_autoclave_equip | partial | ppe_missing |
| risk_110 | risk_ppe | partial | ppe_missing |
| risk_111 | risk_ppe | partial | ppe_missing |
| risk_124 | risk_ppe | yes | ppe_missing |
| risk_136 | risk_ppe | partial | ppe_missing |
| commons_167 | lab_incubator_biosafety_fire | partial | ppe_missing |
| commons_170 | lab_incubator_biosafety_fire | yes | ppe_missing |
| commons_177 | lab_incubator_biosafety_fire | yes | flammable_near_heat |
| commons_293 | lab_incubator_biosafety_fire | partial | reagent_management |
| risk_154 | risk_ppe_lead_topup | partial | ppe_missing |
| risk_163 | risk_ppe_lead_topup | partial | ppe_missing |
| risk_164 | risk_ppe_lead_topup | partial | ppe_missing |

## 备注
- **仅AI首筛，非gold/非人工/非验收**；27张topup为Lead看缩略contact sheet，灰区仅partial/低置信。
- 下一步：新增阳性送Qwen/DeepSeek/GLM三模型独立判→两票一致→第三复判→共识金标/人审；out-of-scope分开计。
