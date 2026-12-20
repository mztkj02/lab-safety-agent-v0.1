# 用户回复 r783（2026-12-20 ~20:55，微信）

原话：
```
bbox可以，F1：no 无；F2：no 无；S1：partial 仅spill；S2：partial 仅spill；S3：partial 仅spill；S4：partial 仅spill；S5：partial 仅spill；P1：partial 仅packaging；P2：partial 仅packaging；P3：partial 仅packaging
```
执行：
- bbox pilot r782 → 用户确认“bbox可以” → 15图94框转为用户确认的独立bbox GT pilot r785（AI预标注+用户确认；非人画；pilot only）。
- r783 priority10：F1/F2 no；S1–S5 partial spill；P1–P3 partial packaging。→r783 gold10；food_or_drink仍0正例（F1/F2餐具不算food）。
- holdout r785=71（r781 61+10）；扩展gold98（in-scope77）；剩余pending28（r783 4 partial+r784 LabShield24）。
