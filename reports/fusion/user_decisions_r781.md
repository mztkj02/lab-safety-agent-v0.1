# 用户回复 r781（2026-12-20 18:15–18:25，微信）— heat8 E1–E8 + 实验器皿无标签人道口径

原话：
```
1234，我觉得没什么问题，好吧。那个没有标签的话也不算吧，因为它是在实验中，你的试管上没贴标签是很正常的。你有时候在进行这些裁决的时候，你可以加入一些人道的想法，就是其实很多实验中，像锥形瓶、那种烧杯，它上面是不会贴标签，这是很正常的
5678也没有什么问题，Kimi的判断挺正确的
```
裁定/执行：
1. **heat8 E1–E8全部 no（没问题）**：
   - E1 extheat_004、E2 007、E3 013、E4 015 → no；
   - E5 016、E6 017、E7 029、E8 034 → no。
   - 备注：Kimi对E8曾判 flammable_near_heat（木纹板算独立可燃物）；用户明确“没什么问题”→记 **E8=no**；若用户本意是按Kimi记E8 heat yes，可再纠正。
   - heat8 pending清零；8条作 user-no 加入holdout；热源正例仍3。
2. **新“实验器皿无标签”人道口径（r781）**：
   - 实验进行中，**锥形瓶、烧杯、试管、小瓶等器皿没有标签是正常的，不因无标签算 reagent_management 风险**。
   - 只有**试剂储存瓶/试剂柜/货架库存**缺标/不可读才可能算；分不清/在用仪器瓶/储液瓶→人审（humanistic default）。
   - 配置：`config/labware_label_policy_r781.json`；模块`src/labware_label_policy.py`；33 tests。
   - 对holdout r777 reagent20审计：**risk_052、risk_068（实验中无标签小瓶）→改no**；8条混合/在用→`review_needed_humanistic`（gold暂不变）；10条storage/柜存缺标保留。
