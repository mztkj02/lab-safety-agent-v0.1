# 独立bbox预标注 pilot r782（holdout r781的15张；Kimi Code→Lead叠图；非GT）

- 子集：8张heat8（extheat_004/007/013/015/016/017/029/034）+7张容器/试剂密集（risk_022、risk_049、commons_311/317/323/326/092）。
- 3路Kimi Code(Kimi K3.1 Pro)逐张原图read_image出框：**15图94框 = 71 container + 23 heat_source**；uncertain 14项；坐标边界0问题。
- 逐图：004 7(6c+1h)；007 3(2+1)；013 7(4+3)；015 8(6+2)；016 2(1+1)；017 3(2+1)；029 4(3+1)；034 9(0+9燃烧罐)；risk_022 2(1+1)；risk_049 2(2+0)；commons_311 8c；317 9(7+2)；323 9c；326 5c；092 16(15+1)。
- Lead已看3张overlay sheet：框基本贴合（004塑料瓶/烧杯/本生灯、007两瓶+电热套、015烧瓶/蓝容器/蓝热板、034九燃烧罐、022锥形瓶+本生灯、049两只橙盖储液瓶等）；仍有个别灰区/uncertain。
- 状态：**AI预标注，不是人工GT/不是验收**；仍禁止训练/调参；已保存overlay_sheet_1/2/3.jpg + overlays/*.jpg + merged_boxes_r782.json/csv。
- 下一步：需**你/人工确认**（可抽看3张叠图）或第二遍独立复核后，才成独立bbox GT；15图仅pilot，真独立mAP≥90仍需扩大独立bbox集+真实模型盲测。
