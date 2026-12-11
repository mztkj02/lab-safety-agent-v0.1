# 实验室 YOLO 实测报告

- 权重：`runs/lab_yolo26m_v3/weights/best.pt`
- 数据：`unified_v3_balanced/data.yaml`

## 独立测试集

- mAP@50：0.9161
- mAP@50:95：0.7369
- Precision：0.8909
- Recall：0.8847

## 每类指标（按 mAP@50 升序）

| 类别 | mAP@50 | mAP@50:95 |
| --- | ---: | ---: |
| sand_core_funnel | 0.2500 | 0.1755 |
| narrow_mouth_bottle | 0.6126 | 0.4745 |
| spatula | 0.6849 | 0.6182 |
| pear_shaped_separatory_funnel | 0.6861 | 0.6607 |
| culture_dish | 0.7308 | 0.4933 |
| centrifuge_tube | 0.8076 | 0.4244 |
| vessel | 0.8241 | 0.6803 |
| dropper | 0.8499 | 0.5787 |
| volumetric_flask | 0.8542 | 0.6283 |
| screw_top_glass_bottle | 0.8773 | 0.7706 |
| beaker | 0.8792 | 0.7732 |
| test_tube | 0.9109 | 0.6833 |
| glass_rod | 0.9249 | 0.6614 |
| colorimetric_tube | 0.9254 | 0.7649 |
| rubber_suction_bulb | 0.9299 | 0.8643 |
| evaporating_dish | 0.9380 | 0.7893 |
| round_bottom_flask | 0.9442 | 0.7753 |
| conical_flask | 0.9598 | 0.8134 |
| round_bottom_flask_2_neck | 0.9604 | 0.7268 |
| pipette | 0.9648 | 0.6333 |
| funnel | 0.9661 | 0.8025 |
| filter_flask | 0.9668 | 0.8774 |
| wide_mouth_bottle | 0.9759 | 0.9023 |
| calorimeter | 0.9798 | 0.7803 |
| mortar_pestle | 0.9798 | 0.7579 |
| wash_bottle | 0.9805 | 0.7978 |
| measuring_cylinder | 0.9806 | 0.8271 |
| test_tube_brush | 0.9808 | 0.7882 |
| precision_balance | 0.9901 | 0.8478 |
| separatory_funnel | 0.9973 | 0.8290 |
| buchner_funnel | 0.9977 | 0.7342 |
| alcohol_lamp | 1.0000 | 0.8336 |
| burette_stand | 1.0000 | 0.7176 |
| crucible | 1.0000 | 0.9345 |
| crystallizing_dish | 1.0000 | 1.0000 |
| mechanical_balance | 1.0000 | 0.7200 |
| nessler_reagent_bottle | 1.0000 | 0.7846 |
| powder_funnel | 1.0000 | 1.0000 |
| reagent_bottle | 1.0000 | 0.7126 |
| round_bottom_flask_3_neck | 1.0000 | 0.7934 |
| test_tube_holder | 1.0000 | 0.7231 |
| three_neck_flask | 1.0000 | 0.8819 |
| volumetric_pipette | 1.0000 | 0.7284 |
| weighing_bottle | 1.0000 | 0.6584 |

## 项目实拍图

- 图片数：35
- 有检测结果：22
- 平均 GPU 耗时：164.6 ms
- 平均 CPU 耗时：255.6 ms

| 类别 | 检测次数 |
| --- | ---: |
| test_tube | 19 |
| vessel | 18 |
| conical_flask | 5 |
| powder_funnel | 3 |
| beaker | 3 |
| lab_coat | 3 |
| pipette | 2 |
| gloves | 2 |
| round_bottom_flask | 2 |
| volumetric_flask | 2 |
| biosafety_cabinet | 1 |