# A3 本地检测权重置信度扫描探针（零API只读）

- 日期：2026-12-18T23:01:57+00:00；同一组10张非盲A3图；conf=0.25(默认)/0.15/0.10；iou默认；**没有GT标注，框多≠召回高，也不代表可以调阈值达标；未碰blind_v1**

## models/lab_items_yolo.pt

- load_s=0.17；各 conf 总框数/有框图数：

- **conf=0.25**：总框 9，有框图 5/10
  - ehs_001=0；ehs_005=0；ehs_017=0；ehs_027=1；ehs_033=2；ehs_037=0；synth_flammable=4；synth_flammable=1；synth_reagent=0；synth_reagent=1
- **conf=0.15**：总框 10，有框图 5/10
  - ehs_001=0；ehs_005=0；ehs_017=0；ehs_027=1；ehs_033=3；ehs_037=0；synth_flammable=4；synth_flammable=1；synth_reagent=0；synth_reagent=1
- **conf=0.1**：总框 13，有框图 5/10
  - ehs_001=0；ehs_005=0；ehs_017=0；ehs_027=1；ehs_033=5；ehs_037=0；synth_flammable=4；synth_flammable=1；synth_reagent=0；synth_reagent=2

| conf | 真实EHS 6图逐图框数 | synth 4图框数 | 全部类别 top |
|---|---|---|---|
| 0.25 | ehs_001:0 ehs_005:0 ehs_017:0 ehs_027:1 ehs_033:2 ehs_037:0 | synth_flammable_near_heat_02.jpg:4 synth_flammable_near_heat_04.jpg:1 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:1 | vessel×5, safety_shower×1, three_neck_flask×1, conical_flask×1, biosafety_cabinet×1 |
| 0.15 | ehs_001:0 ehs_005:0 ehs_017:0 ehs_027:1 ehs_033:3 ehs_037:0 | synth_flammable_near_heat_02.jpg:4 synth_flammable_near_heat_04.jpg:1 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:1 | vessel×5, safety_shower×1, three_neck_flask×1, conical_flask×1, round_bottom_flask×1, biosafety_cabinet×1 |
| 0.1 | ehs_001:0 ehs_005:0 ehs_017:0 ehs_027:1 ehs_033:5 ehs_037:0 | synth_flammable_near_heat_02.jpg:4 synth_flammable_near_heat_04.jpg:1 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:2 | vessel×5, screw_top_glass_bottle×2, safety_shower×1, three_neck_flask×1, conical_flask×1, round_bottom_flask×1, biosafety_cabinet×1, water_bath×1 |
## models/chemeq25_yolo11n.pt

- load_s=0.04；各 conf 总框数/有框图数：

- **conf=0.25**：总框 7，有框图 5/10
  - ehs_001=1；ehs_005=0；ehs_017=0；ehs_027=0；ehs_033=1；ehs_037=2；synth_flammable=2；synth_flammable=0；synth_reagent=0；synth_reagent=1
- **conf=0.15**：总框 8，有框图 5/10
  - ehs_001=2；ehs_005=0；ehs_017=0；ehs_027=0；ehs_033=1；ehs_037=2；synth_flammable=2；synth_flammable=0；synth_reagent=0；synth_reagent=1
- **conf=0.1**：总框 12，有框图 7/10
  - ehs_001=4；ehs_005=0；ehs_017=0；ehs_027=1；ehs_033=1；ehs_037=2；synth_flammable=2；synth_flammable=1；synth_reagent=0；synth_reagent=1

| conf | 真实EHS 6图逐图框数 | synth 4图框数 | 全部类别 top |
|---|---|---|---|
| 0.25 | ehs_001:1 ehs_005:0 ehs_017:0 ehs_027:0 ehs_033:1 ehs_037:2 | synth_flammable_near_heat_02.jpg:2 synth_flammable_near_heat_04.jpg:0 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:1 | test_tube_holder×2, test_tube×1, separatory_funnel×1, weighing_bottle×1, nessler_reagent_bottle×1, beaker×1 |
| 0.15 | ehs_001:2 ehs_005:0 ehs_017:0 ehs_027:0 ehs_033:1 ehs_037:2 | synth_flammable_near_heat_02.jpg:2 synth_flammable_near_heat_04.jpg:0 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:1 | test_tube_holder×2, test_tube×1, precision_balance×1, separatory_funnel×1, weighing_bottle×1, nessler_reagent_bottle×1, beaker×1 |
| 0.1 | ehs_001:4 ehs_005:0 ehs_017:0 ehs_027:1 ehs_033:1 ehs_037:2 | synth_flammable_near_heat_02.jpg:2 synth_flammable_near_heat_04.jpg:1 synth_reagent_management_02.jpg:0 synth_reagent_management_05.jpg:1 | nessler_reagent_bottle×2, test_tube_holder×2, test_tube×1, precision_balance×1, conical_flask×1, burette_stand×1, separatory_funnel×1, weighing_bottle×1, measuring_cylinder×1, beaker×1 |

## 结论边界
- 低 conf 只说明候选框变多；必须用人工容器/热源标注才算 recall/FPR，当前无标注禁止宣称改善；本探针未改默认阈值/规则/权重。


## 结论（Lead 读后）

- **lab_items_yolo**：conf .25→.10 框数9→13，但非空仍5/10；新增只在 `ehs_033` 多出 round_bottom_flask .226/screw_top_glass_bottle .121×2（低置信）和 synth reagent_05 water_bath .108；**ehs_005/017 仍0框、热源仍0**。降阈没救回漏检，只增加低置信噪声。
- **chemeq25_yolo11n**：conf .25→.10 框数7→12、非空5→7/10；新增 `ehs_001` precision_balance .18/conical_flask .125/nessler_reagent_bottle .114（该图已知有试剂瓶，可能部分救回但很低置信）、`ehs_027` burette_stand .125（该图已知仅纸箱，疑FP）、synth_flammable_04 measuring_cylinder .129；**ehs_005/017 仍0、热源0**。
- **结论**：换权重/降conf都只是低置信增框与噪声，不能替代真实EHS容器/热源标注+域微调；A3基线“需要真实标注+域训练/开放词表”结论不变。无GT不作recall/FPR结论；未改默认阈值/规则/权重。
