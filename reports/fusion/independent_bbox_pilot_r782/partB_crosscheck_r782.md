# partB 两遍Kimi Code独立预标注交叉检查 r782

- 原B与替补B2：各20框（8容器+12热源）。按同label、IoU≥0.5贪心匹配：**19/20 匹配（95.0%）**；匹配框平均IoU **0.926**，最低 **0.659**。
- 结论：两遍数量/类型完全一致、框高度重合→B的预标注较稳；仍有AI同源、非人工，不是GT/验收。

- extheat_017：orig 3 / b2 3；匹配 3；[('extheat_017_c01', 'container', 0.833), ('extheat_017_c02', 'container', 0.892), ('extheat_017_h01', 'heat_source', 0.969)]
- extheat_029：orig 4 / b2 4；匹配 3；[('extheat_029_c01', 'container', 0.498, 'UNMATCHED<0.5'), ('extheat_029_c02', 'container', 0.968), ('extheat_029_c03', 'container', 0.937), ('extheat_029_h01', 'heat_source', 0.977)]
- extheat_034：orig 9 / b2 9；匹配 9；[('extheat_034_h01', 'heat_source', 0.972), ('extheat_034_h02', 'heat_source', 0.965), ('extheat_034_h03', 'heat_source', 0.957), ('extheat_034_h04', 'heat_source', 0.968), ('extheat_034_h05', 'heat_source', 0.958), ('extheat_034_h06', 'heat_source', 0.953), ('extheat_034_h07', 'heat_source', 0.963), ('extheat_034_h08', 'heat_source', 0.971), ('extheat_034_h09', 'heat_source', 0.958)]
- risk_022：orig 2 / b2 2；匹配 2；[('risk_022_c01', 'container', 0.974), ('risk_022_h01', 'heat_source', 0.659)]
- risk_049：orig 2 / b2 2；匹配 2；[('risk_049_c01', 'container', 0.971), ('risk_049_c02', 'container', 0.757)]
