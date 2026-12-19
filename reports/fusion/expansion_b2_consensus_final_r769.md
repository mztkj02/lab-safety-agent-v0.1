# 扩展池batch2 50阳性·共识最终结果 r769

- **金标候选 47/50；人审 3/50**（commons_095、commons_112全不同；risk_164第三票分歧）。
- 金标状态：{'partial': 24, 'no': 8, 'yes': 15}；**in-scope 40 / out-of-scope 7**。
- 第三票：DeepSeek 2/2同意；Qwen3.8-Flash 11/12同意（risk_164分歧→人审）；GLM-5.4(zhipu)持续429→**MiniMax M3.1 Flash(CommandCode)替补34/34同意**（模型替换已审计）。

## 人审3条
| ID | 两票结论 | 第三票 | 说明 |
|---|---|---|---|
| commons_095 | — | — | 三模型全不同 |
| commons_112 | — | — | 三模型全不同 |
| risk_164 | partial ['ppe_missing'] | yes ['ppe_missing'] | 第三票不一致 |

## 金标 yes（in-scope）
- commons_093:ppe_missing, commons_099:ppe_missing, commons_100:ppe_missing, commons_109:ppe_missing, commons_115:ppe_missing, commons_308:ppe_missing, commons_311:reagent_management, commons_312:ppe_missing, commons_334:ppe_missing, commons_356:ppe_missing, commons_045:ppe_missing, commons_047:ppe_missing, risk_110:ppe_missing, risk_111:ppe_missing, commons_170:ppe_missing

## 金标 partial in-scope
- commons_005:reagent_management, commons_011:reagent_management, commons_072:ppe_missing, commons_245:reagent_management, commons_092:reagent_management, commons_108:reagent_management, commons_317:flammable_near_heat/reagent_management, commons_321:reagent_management, commons_323:reagent_management, commons_324:reagent_management, commons_326:reagent_management, commons_335:reagent_management, commons_141:reagent_management, commons_345:reagent_management, commons_353:reagent_management, commons_357:reagent_management, risk_136:ppe_missing, commons_167:ppe_missing, commons_177:flammable_near_heat, commons_293:reagent_management, risk_154:ppe_missing, risk_163:ppe_missing

## 金标 out-of-scope
- commons_010, commons_085, commons_087, commons_088, commons_089, commons_101, commons_314
