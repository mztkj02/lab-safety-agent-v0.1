# 实验室 YOLO 训练进度（2026-12-11）

## 数据

- 第一轮：12,498 张 / 37 类（CALD + CTG2.0 + HeinSight vessel）
- 第二轮：16,964 张 / 48 类（加入 ChemEq25 v3）
- 最终平衡集：17,216 张 / 90 类（加入 509 张合规长尾图，稀有类每类至少 50 个训练实例）

## 第一轮训练

- 模型：YOLO26n
- 进度：56/100
- 当前 mAP@50：约 0.796
- 当前 Recall：约 0.783
- 中期独立 test：mAP@50 0.841，mAP@50:95 0.723，Precision 0.782，Recall 0.779
- 最弱类：pipette、sand_core_funnel、narrow_mouth_bottle、pear_shaped_separatory_funnel

## 最终计划

- 模型：YOLO26m
- 数据：unified_v3_balanced（90 类）
- 轮数：60，不够继续加
- 目标：独立 test mAP/准确率 ≥95%，风险漏报率 ≤5%
- 评估：每类 AP、项目实拍图、CPU/GPU 速度、端到端风险漏报率

## 项目接入

- `src/lab_yolo.py`：本地实验室 YOLO
- `src/lab_items.py`：YOLO + VLM + OCR 融合
- `src/chemical_phase.py`：HeinSight 化学相
- `toolkit.detect_objects`：优先实验室 YOLO，回退 COCO
- 报告新增：`lab_items`、`process_states`
- 测试：223 passed
- PPE 预检查已默认开启：基线风险漏报率 21.4% → 18.6%，PPE 召回率 0% → 60%
- 未确认试剂容器新增逐瓶标签核对提示；全量回归 223 passed

## 最终 YOLO26m 训练进度

- 2026-12-11 07:50：32/60（当前运行按 80 轮配置，将在第 60 轮保存后手动收尾）
- 按实测速度预计 10:42 完成，保留独立 test 与风险评测时间
- 当前验证：mAP@50 0.657，Recall 0.663（第 31 轮，创新高）
- 最佳验证：第 31 轮，mAP@50 0.657，Recall 0.663
- 以上为验证集指标，最终结论只使用独立 test

## 最终独立 test（2026-12-11 10:22）

- 权重：YOLO26m 第 60 轮收尾时的最佳 checkpoint
- mAP@50：0.9161
- mAP@50:95：0.7369
- Precision：0.8909
- Recall：0.8847
- 项目实拍图：22/35 有检测；平均 GPU 164.6 ms，CPU 255.6 ms
- 最弱类：sand_core_funnel 0.25、narrow_mouth_bottle 0.613、spatula 0.685、pear_shaped_separatory_funnel 0.686
- 结论：mAP@50 已到 91.6%，但尚未达到 95%；需继续补长尾数据或轻量微调

## 严格数据重训（2026-12-11 晚间）

- 旧划分发现 train/val/test  exact/near duplicate，旧 91.61% 不再作为完全独立结果。
- 新划分：`unified_v4_clean_strict_v2`，train 8,212 / val 2,161 / test 933；机械审计与 16 页语义复核通过。
- 增强集：`unified_v4_clean_aug236`，train 8,448；val/test 与 strict_v2 完全一致。
- 严格基线：YOLO26m，60 轮，batch 8，3.508 小时完成；最佳 val mAP@50 0.6010、mAP@50:95 0.4947，best.pt 已更新。
- 训练脚本增加 `--skip-test --no-export`，val 闸门通过前不读 test、不覆盖项目模型。
- 严格基线独立 test（933 张）：默认阈值 Precision 0.8236、Recall 0.8109、F1 0.8172、运行时 mAP@50 0.6903；候选阈值 Precision 0.8391、Recall 0.8075、F1 0.8230、mAP@50 0.6846。F1 闸门通过，Recall 仅降 0.34pp，候选阈值已应用。
- aug236 A/B 已完成：val mAP@50 0.5539、mAP@50:95 0.4471，均低于严格基线 0.5916/0.4855；稳定门控未通过，未测 test、未晋升。
- 1280 直接推理（未重训）val mAP@50 0.3737、mAP@50:95 0.2155；1280 微调速度不可接受，已停止。
- 960 微调 10 轮已完成；同分辨率 val A/B：原模型 0.5429/0.3587，微调模型 0.5310/0.4090，均未超过 640 严格基线 0.5916/0.4855，不晋升。
- 三次 NVIDIA 驱动掉线均发生在 960 评测 batch 4、显存 7.5–7.8GB、系统内存 84–95% 时；改为 batch 1 + workers 0 后完整评测通过，显存约 1GB。
- RF-DETR Nano 10 轮微调完成；统一 COCO 口径 val：YOLO 0.5394/0.4257，RF-DETR 0.5628/0.4707，延迟约 26ms/图、显存约 0.49GB。
- YOLO + RF-DETR 并集 NMS 融合 val：mAP@50 0.6132、mAP@50:95 0.5010；WBF 融合 0.6131/0.5077，逐类路由最高 mAP@50 0.6152；加入 RF-DETR 704 后 WBF 达 0.6164/0.5129；再加入 RF-DETR Small 640 后达 0.6335/0.5286。Medium 单模型 0.5552/0.4591，加入五路后 0.6312/0.5299，基本无收益且增加延迟，不加入默认融合。尚未测 test、未晋升。
- YOLO26l 30 轮微调最佳 val 0.5224/0.4180，低于 YOLO26m；加入四路 WBF 后 0.6296/0.5288，整体无收益，仅小目标 AP 更高，不加入默认方案。
- v5 高置信 pseudo-label 微调（31 张新候选）val 0.5820/0.4680，低于严格基线 0.5916/0.4855；centrifuge_tube/goggles 等弱类也下降，否决，不晋升。
- DeepSeek-V4.1-Flash 教师事实覆盖 11 张风险失败样本：经确定性规则复跑，8 个图像支持正例全部确认，0 误报；3 个 FN 均为既有 v2 标签冲突。GLM-4v-flash 加教师提示词定向复测漏报仍 40.9%，无收益，已回退提示词改动。
- DeepSeek 全量 43 张教师事实 + 候选裁决标签：20 TP、0 FN、1 FP（条件漏报 0%，正常误报 4.35%）。DSH 本地桥接已打通，但单图约 16 分钟，仅保留作离线教师标注，不接实时全量链路。
- v6 使用 65 张 DeepSeek 复核标签微调：val 0.5976/0.4923，较基线 +0.0060/+0.0068，但弱类宏 AP 下降，稳定门控未过；加入四路 WBF 后 0.6252/0.5154，低于原四路 0.6335/0.5286，不加入默认方案。
- PPE 头部复核增加 goggles_position，护目镜在额头/脖子上不再被检测器错误否决；全量 672 passed。5 张真实 API 子集未显示净收益，保留为防御性修正。
- 论文 25 类数据集 Figshare 直链返回 403，当前无法下载，不计入训练。
- v7 合并 133 张 DeepSeek 复核标签（283 框）：val 0.6110/0.5023，整体提升但弱类宏 AP 仍下降；加入四路 WBF 后五路融合达 0.6366/0.5308，成为当前最佳。尚未测 test、未晋升。
- v8 再扩到 176 张复核标签（441 框）并排除 5 张离域样本：最佳 val 0.5979/0.4832，低于基线，否决；新增标签噪声超过收益。
