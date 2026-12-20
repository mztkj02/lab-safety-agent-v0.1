# VLM主路盲评 r787（holdout r785 71张；Kimi K3.1 Pro）

目的：按用户“小模型不行可改用大模型/按启示做”的指示，测**大模型直接看图做风险判断**的基线（不是旧YOLO；无检测器/规则）。
盲评纪律：只读自己的roster（sample_id+image）与原图；**禁止读holdout manifest/gold/任何已有裁决/旧预测**；不看其他part。
口径：读 `reports/fusion/risk_definition_user_confirmed_r746.md`；同时遵循：
- r773 PPE默认豁免：默认非高危实验，**不要报 ppe_missing**（只有明确高危实验才要求；本基线一律不计PPE）。
- r781 实验器皿无标签人道口径：实验进行中的玻璃器皿无标签不算 reagent_management；只有储存瓶/柜/货架缺标/不可读才可能算；模糊/在用储液瓶→人审。
- r778 覆盖缺口：food_or_drink、container_bulging 目前不是自动可判类型；若你认为存在/不确定，predicted_risk_types可列，但**必须 auto_decision_allowed=false（弃权人审）**。
- 其他 core7：reagent_management、flammable_near_heat、spill_or_obstruction、packaging_damage。
每张图输出：{"sample_id","predicted_risk_types":["..."],"auto_decision_allowed":true/false,"prediction_status":"yes|partial|no|abstain","confidence":0-1,"evidence":"简短画面依据"}。
- 无标准风险→predicted_risk_types=[]，auto_decision_allowed=true，status no。
- 有核心风险且较有把握→列表，auto=true，status yes或partial（按风险定义是否满足）。
- 不确定/只属于覆盖缺口→auto=false，可列类型或空；status abstain或partial；宁可弃权不要硬报。
- 输出JSON：{"reviewer":"Kimi K3.1 Pro (Kimi Code)","role":"vlm_mainpath_risk_baseline_r787","part":N,"n":N,"items":[...],"limits":["VLM direct risk baseline, blind; not full pipeline; not gold"]}。
全71张5路各14–15张；尽快交；不要读gold。
