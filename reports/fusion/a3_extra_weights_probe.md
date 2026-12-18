# A3 额外本地权重探针（chemeq25 / heinsight，零API只读）

- 日期：2026-12-18T22:59:50+00:00；分支1218noon；同一组A3 10张非盲图；Ultralytics 默认conf/iou；**未调阈值、未碰blind_v1、非准确率**

## models/chemeq25_yolo11n.pt

- load_s=0.1；10图总框数=7；有效推理图=10/10

| image | n | dets(top) |
|---|---:|---|
| ehs_001_nefu_20240914_p03_000.jpeg | 1 | test_tube:0.342 |
| ehs_005_nefu_20240914_p03_007.jpeg | 0 | — |
| ehs_017_nefu_20250708_p03_001.jpeg | 0 | — |
| ehs_027_nefu_20250929_p03_002.jpeg | 0 | — |
| ehs_033_shu_2023_06_p02_002.jpeg | 1 | separatory_funnel:0.529 |
| ehs_037_upc_mechatronic_2025_p02_008.jpeg | 2 | test_tube_holder:0.54、test_tube_holder:0.34 |
| synth_flammable_near_heat_02.jpg | 2 | weighing_bottle:0.549、nessler_reagent_bottle:0.303 |
| synth_flammable_near_heat_04.jpg | 0 | — |
| synth_reagent_management_02.jpg | 0 | — |
| synth_reagent_management_05.jpg | 1 | beaker:0.757 |

## models/heinsight_chemical.pt

- load_s=0.05；10图总框数=27；有效推理图=10/10

| image | n | dets(top) |
|---|---:|---|
| ehs_001_nefu_20240914_p03_000.jpeg | 2 | Residue:0.852、Homo:0.406 |
| ehs_005_nefu_20240914_p03_007.jpeg | 4 | Hetero:0.854、Empty:0.55、Empty:0.532、Solid:0.433 |
| ehs_017_nefu_20250708_p03_001.jpeg | 3 | Empty:0.927、Empty:0.77、Homo:0.311 |
| ehs_027_nefu_20250929_p03_002.jpeg | 1 | Empty:0.445 |
| ehs_033_shu_2023_06_p02_002.jpeg | 8 | Empty:0.894、Homo:0.878、Residue:0.869、Residue:0.836、Empty:0.693、Empty:0.502 |
| ehs_037_upc_mechatronic_2025_p02_008.jpeg | 1 | Empty:0.57 |
| synth_flammable_near_heat_02.jpg | 1 | Residue:0.43 |
| synth_flammable_near_heat_04.jpg | 2 | Residue:0.267、Empty:0.253 |
| synth_reagent_management_02.jpg | 1 | Residue:0.28 |
| synth_reagent_management_05.jpg | 4 | Empty:0.787、Empty:0.592、Empty:0.381、Homo:0.347 |

## 结论边界
- 只读看这些权重是否值得作为A3容器候选生成器；类别名称/语义与真实风险-容器映射需人工核，不把模型输出当GT；非热源active证据。
- 若真实EHS图仍漏/误检，则支持A3结论：需真实标注/数据/开放词表训练，不能靠换权重蒙。


## 结论（Lead 读后）

- **chemeq25_yolo11n.pt**：10图共7框；真实EHS中 `ehs_001` test_tube .342（该图实为两试剂瓶，疑似错类/低置信）、`ehs_033` separatory_funnel .529（与真实玻璃器皿相符）、`ehs_037` test_tube_holder .54/.34；`ehs_005/017/027` 0框；**热源/active 0**。比 lab_items_yolo 多覆盖 ehs_001/037 一点，但仍有大面积漏检+错类，不能当容器召回达标。
- **heinsight_chemical.pt**：27框全为化学相类（Empty/Homo/Hetero/Residue/Solid），**不是容器/热源 object detector**；不能拿来补A3容器/热源召回；最多可做化学相（液/固/空）辅助信号，需另行验证。
- 因此 A3 换权重不解决：**真实EHS容器/热源/active 人工标注 + 域微调/开放词表训练**仍是硬前提；零 API 本地基线结论不变。
