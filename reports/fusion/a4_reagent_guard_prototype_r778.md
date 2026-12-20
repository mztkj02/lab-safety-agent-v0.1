# A4 reagent guard 原型 r778（未接生产）

- 模块：`src/a4_reagent_guard.py`；测试：`tests/test_a4_reagent_guard.py` **11 passed**。
- 规则 `a4_reagent_slot_guard_v0`（仅reagent_management；输入Kimi结构化字段）：
  1) `ordinary_glassware=true` → drop（普通玻璃器皿，不计风险）
  2) `ordinary_glassware=false` 且 `label_state∈{missing,illegible}` 且 `label_visibility=clearly_visible` → risk
  3) 其余 → human_review
- normal30 dev post-hoc replay：**TP3 / FP0 / 人审7 / TN18**（自动候选P100%、R100%）；详见`a4_fp_guard_analysis_r773.*`。
- **未接生产**（`production_wired=false`）；normal30是dev、Kimi字段可能相关→**非独立验证/非验收**；上线前需在未触碰独立集预注册验证+日志。
- 注意：这是从normal30观察出的规则，可能过拟合；不得再在normal30上调参。
