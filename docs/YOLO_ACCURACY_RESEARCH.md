# YOLO 准确率提升方法调研（2026-12-11）

## 结论

当前项目最值得做的不是继续加同类 YOLO，而是：**干净数据 → 高分辨率/切块推理 → 针对性增强 → 验证集调参 → 互补架构 A/B**。

## 1. YOLO 官方训练手段

Ultralytics 官方训练配置支持 mosaic、mixup、copy-paste、HSV、翻转、缩放、透视等增强；`close_mosaic=10` 在最后 10 轮关闭 mosaic 以稳定模型；余弦 LR、AMP、EMA/权重平均有助于收敛。

- 参考：https://docs.ultralytics.com/zh/modes/train
- 默认配置：https://github.com/ultralytics/ultralytics/blob/main/ultralytics/cfg/default.yaml

适用：本项目已使用 mosaic、HSV、flip、scale、perspective、AMP、cos_lr、close_mosaic。下一步应在 val 上比较 mixup/copy-paste、不同增强强度和 1280 分辨率，而不是盲目加轮数。

## 2. 高分辨率与切块推理（SAHI）

SAHI 将大图切成重叠切片，分别检测后合并，专门改善小目标漏检；无需重训，但会增加延迟和重复框，需要 NMM/NMS 和坐标还原。

- SAHI：https://github.com/obss/sahi
- PyPI：https://pypi.org/project/sahi/

2026 年的航拍行人检测对比指出：全图 1280 在某些场景比切块有更好的精度/速度平衡；切块不是绝对更优，必须在本项目 val 上 A/B。

- 论文：https://link.springer.com/chapter/10.1007/978-981-92-6513-8_14

适用：本项目弱类多为小目标/遮挡，应比较 640、1280、2×2/3×3 切块和 ROI 二次检测。

## 3. RF-DETR 的提升路径

RF-DETR 使用 DINOv2 预训练骨干、端到端 Transformer 检测和多分辨率变体；微调常见做法是分阶段继续训练：高分辨率 warm-start → 中分辨率低 LR → 更小 LR fine-tune，并保留 EMA。

- 官方 FAQ：https://github.com/roboflow/rf-detr/blob/main/docs/faq.md
- 三阶段微调案例：https://www.zenodo.org/records/21766124/files/main.pdf?download=1

适用：作为与 YOLO 互补的架构做同数据 A/B，不要用同家族 YOLO26n 融合。

## 4. Grounding DINO / 开放词汇

Grounding DINO 的准确率很依赖文本提示；提示词过长、类别名歧义、负提示都会影响结果。研究方法包括提示词集成和低秩提示适配，而不是简单把 90 类中文名一次性塞进去。

- 低秩提示适配：https://openaccess.thecvf.com/content/ICCV2025W/MMFM/html/Zhang_Low-Rank_Prompt_Adaptation_for_Open_Vocabulary_Object_Detection_ICCVW_2025_paper.html

适用：只用于新类别探索、辅助标注和错例分析；当前 Worldv2 零样本实验结果已证明不能直接接运行时。

## 5. PPE / 实验室安全开源项目

这类项目主要靠：领域数据采集与标注、YOLOv8 微调、高分辨率或头部/人体 ROI、跟踪后关联 PPE、规则去重，而不是单靠换模型。

- PPE detection system：https://github.com/erojas150604/ppe-detection-system
- 制药实验室 PPE 视频检测：https://journals.sagepub.com/doi/pdf/10.3233/SHTI240572?download=true

适用：补 person、goggles、gloves、lab_coat、smoke、flame 等专用数据；跟踪 + ROI + 规则比继续堆大模型更有效。

## 6. Anomalib / PatchCore

Anomalib 用正常样本学习特征记忆，输出异常分数和热力图；它提高的是“未知异常候选召回”，不是已知风险分类准确率，不能直接触发高危报警。

- Anomalib：https://github.com/open-edge-platform/anomalib

适用：固定摄像头候选池，后续必须结合规则、传感器和人工复核。

## 本项目下一步优先级

1. 1280 分辨率 A/B（优先小目标和弱类）
2. SAHI/切块/ROI 推理 A/B（只在 val 选方案）
3. 针对弱类和 PPE 补真实数据，继续困难样本挖掘
4. mixup/copy-paste/增强强度调参，val 选择
5. RF-DETR Nano/Small 同数据 A/B，作为互补架构
6. TTA/多尺度推理评估精度收益与延迟成本
7. EMA/权重平均和分阶段微调

## 7. 相关数据集与 90% 指标的参考

- `Real-world chemistry lab image dataset`：4,599 张、25 类真实化学器材，RF-DETR mAP@50 0.992、YOLOv11 0.987。类别少、任务只做器材定位、标注口径统一，因此不能直接与我们的 90 类风险检测比较。[论文](https://www.nature.com/articles/s41597-025-05952-3)
- `Chemist Eye`：900 张 NORMAL/PPE/PRONE 场景，含多人、遮挡，CC BY 4.0，可用于 PPE/person 弱类补数。[数据集](https://zenodo.org/records/19206709)
- `Laboratory protective equipment based on improved YOLOv7`：针对实验护具小目标引入 GAM 等注意力机制，说明 PPE 需要专门的小目标策略。[论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC11382166/pdf/main.pdf)
- RF-DETR 小数据微调需要更强颜色/几何增强，否则 DETR 类骨干容易过拟合。[官方 issue](https://github.com/roboflow/rf-detr/issues/81)

结论：90% 在领域数据干净、类别聚焦时可达；本项目应优先补 PPE/person/烟雾等真实数据，并保持分组去泄漏评测。
