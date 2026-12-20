# 独立bbox扩充 r786（holdout r785剩余56张；Kimi Code预标注→Lead叠图→用户确认）

- 目的：把用户确认的独立bbox pilot从15图扩到holdout r785全71图，支撑更稳的独立bbox评测（仍pilot/需用户确认，不是自动验收）。
- 类别/框格式同r782 protocol：`container`（独立瓶/烧杯/锥形瓶/试管/小瓶/罐/储液瓶/洗瓶等；不计仪器本体/冷凝管/漏斗/培养皿/管路/夹具/耗材）；`heat_source`（本生灯/热板/加热套/酒精灯等，一装置一框；含active线索）。原图像素xyxy；看不清/遮挡放uncertain。
- 输出每个part JSON：{part, reviewer, n, not_gold:true, items:[{sample_id,width,height,boxes:[{box_id,label,xyxy,type,desc,confidence}],uncertain:[...],notes}]}。
- AI预标注非GT；需Lead叠图+用户确认；不commit。
