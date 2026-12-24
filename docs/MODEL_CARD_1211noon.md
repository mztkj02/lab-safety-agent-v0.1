# Model Card：统一实验室 YOLO26m（1211noon）

> **2026-12-24 更正：本卡的“独立测试”数字已作废。** 它来自 `unified_v3_balanced`：
> 后续数据审计发现 train/test 有 **15 组同字节重复、124 组 dHash 完全相同的跨 split 近重复**
> （train/val 更多），还有过采样/借图副本。因此 **mAP@50 0.9161 不能叫独立测试成绩，答辩和材料不得引用**。
> 见 `reports/data_integrity/FINAL_REPORT.md`、`reports/data_integrity/strict_v2/integrity_report.md`。
>
> 清理后的 `unified_v4_clean_strict_v2`（train 8,212 / val 2,161 / test 933；跨 split SHA、dHash、来源组均清零）
> 重训 `lab_yolo26m_v4_strict_v2` 的可引用结果是 **val mAP50 0.5916 / mAP50-95 0.4855**
> （`reports/strict_v2_val/val_metrics.json`）；固定阈值 0.25 的 test 内部评估 **mAP50 约 0.6903**
> （`reports/strict_v2_test_threshold_eval.json`，不是外部独立验收）。当前仓里 `models/lab_items_yolo.pt`
> 仍带着旧 `unified_v3_balanced` / 0.9161 的元数据，尚未见干净重训权重晋升替换；
> 用本项目答“90 类准确率”时只能报“旧分作废、严格重训结果待替换/复验”，不能报 0.9161。

## 模型概况

- 任务：实验室图片目标检测
- 架构：YOLO26m
- 类别数：90
- 输入：RGB 图像，默认 640×640
- 输出：类别、置信度、边界框
- 权重：`models/lab_items_yolo.pt`
- 元数据：`models/lab_items_yolo.meta.json`
- 逐类阈值：`models/lab_items_yolo.thresholds.json`

## 训练数据

| 来源 | 说明 |
| --- | --- |
| CALD / CLAD | 2,246 张，21 类，CC BY 4.0 |
| CTG2.0 | 3,757 张，选取玻璃器皿转为检测框 |
| HeinSight vessel | 6,523 张，1 类，CC BY 4.0 |
| ChemEq25 v3 | 4,599 张，清洗后 4,466 张，25 类 |
| Wikimedia / CLIP / YOLO-World | 509 张长尾补充，42 个活跃类别 |

最终平衡集：17,216 张 / 90 类；train 13,044，val 3,098，test 1,074。每类至少 50 个训练实例。

## 旧版“独立测试结果”（已作废，仅留历史）

| 指标 | 数值 |
| --- | ---: |
| mAP@50 | 0.9161 |
| mAP@50:95 | 0.7369 |
| Precision | 0.8909 |
| Recall | 0.8847 |

最弱类：砂芯漏斗、窄口瓶、药匙、梨形分液漏斗。

## 预期用途

- 实验室物品、玻璃器皿、安全设施和 PPE 的定位与类别识别
- 为风险规则引擎提供结构化事实
- 与 OCR、化学相模型、VLM 融合后进行安全风险分析

## 不预期用途

- 不通过瓶型、颜色或位置猜测试剂名称
- 不替代人工安全审核
- 不直接给出“场景安全”结论
- 不用于医疗、执法或其他高风险自动决策

## 运行时保护

- 同类高 IoU 重复框抑制
- generic vessel 与具体器皿冲突时优先保留具体类别
- 逐类置信度阈值可配置
- 低置信度与冲突检测写入 `reports/review_queue.jsonl`
- 人工纠错 approved 后可硬覆盖标签
- 增量微调必须在固定独立 test 上通过指标闸门才能晋升

## 已知限制

- 小目标、遮挡和罕见器皿仍可能漏检
- 合成样本与真实照片存在域差异
- 当前 mAP@50 尚未达到 95%
- 端到端风险漏报尚未达到 5%，不能把检测指标等同风险指标
