# ERRATA — r761 model-consensus gold candidate

- 新增快照，不修改旧r5/r6/r7；r5原28列147行值不变；43 human行原值不变；104 provisional原字段保留。
- gold_label=True: human43 + consensus102; gold_label=False: bv2_0091, bv2_0142 (all three judges different -> human review).
- 共识status no73/yes15/partial14; gold partial14 still gray; gold_basis user_authorized_3model_consensus_r761 (not human double annotation).
- overall is_gold=false/blind_metric_eligible=false; source auth pending147; public_release_allowed=false.
- 模型替换审计：MiniMax-M4 QUOTA402→StepFun step-5 402→DeepSeek-V4.1-Flash入列；3裁判=Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4。
