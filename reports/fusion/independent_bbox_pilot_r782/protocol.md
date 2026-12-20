# 独立bbox预标注 pilot r782（holdout r781子集；Kimi Code预标注→Lead叠图核对→用户确认才成GT）

- 目的：给独立holdout r781补**对象级bbox**（A3容器GT228/热源GT9只是17图dev，不独立）；这是首个独立bbox pilot。
- 子集15张（`roster.json`）：8张heat8（extheat_004/007/013/015/016/017/029/034）+7张容器/试剂密集（risk_022、risk_049、commons_311/317/323/326/092）。
- 类别（与A3对象GT概念一致）：
  - `container`：**独立可单独使用的容器**——试剂瓶/琥珀瓶/塑料瓶/洗瓶/锥形瓶/圆底烧瓶/容量瓶/烧杯/试管/小瓶/罐/桶/储液瓶等。**不计**：仪器本体、冷凝管/漏斗/培养皿/蒸发皿/表面皿/药匙、管路、架子/夹具、纸巾/包装盒/耗材、明显属于仪器的一体部件。
  - `heat_source`：加热装置本体（本生灯Bunsen、电热板/hot plate、加热套heating mantle、酒精灯/酒精喷灯、电炉等；含开/关，注明active视觉线索）。**一个装置一个框**（如热板+上面烧瓶：热板是heat_source，烧瓶是container；加热套+圆底烧瓶：加热套是heat_source，烧瓶是container；本生灯+三脚架+石棉网算一个heat_source装置）。
- 框：**原图像素坐标xyxy** [x1,y1,x2,y2]，整数/一位小数，贴合物体外接框，不超出图像；被遮挡仍给可见范围/完整估计并说明；极小/模糊/不确定容器宁可**不标但列入`uncertain`**（漏报计数用）。
- 输出每个part JSON：`{part, reviewer, n, items:[{sample_id,width,height,boxes:[{box_id,label,xyxy,type,desc,confidence}],uncertain:[{label,approx_xyxy,reason}],notes}]}`。
- 这是AI预标注（Kimi K3.1 Pro），**不是人工GT、不是验收**；需叠图核对+用户/人工确认后才可作独立bbox GT；不得直接用于训练。
