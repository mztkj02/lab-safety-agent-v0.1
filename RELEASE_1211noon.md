# lab-safety-agent-v0.1 — 1211noon

发布日期：2026-12-11

## 本版模型

- 本地检测：YOLO26m，90 类实验室物品/设施
- 训练数据：strict_v2 干净划分 8,212 train / 2,161 val / 933 test（原 17,216 张整合图去重、近重复聚类后）
- 训练轮数：60 轮，保留最佳 checkpoint；增强 A/B `aug236` 进行中
- 化学相：HeinSight chemical phase，识别 Homo / Hetero / Residue / Empty / Solid
- OCR：RapidOCR；试剂名称只信标签或人工登记表

## YOLO 独立测试

| 指标 | 严格基线结果 |
| --- | ---: |
| 运行时 mAP@50 | 0.6846 |
| Precision | 0.8391 |
| Recall | 0.8075 |
| F1 | 0.8230 |
| 测试图片 | 933 |
| 平均 GPU 推理 | 27.2 ms |

旧划分的 mAP@50 0.9161 因 train/val/test 重复与近重复已废止，不再作为独立结果。当前严格基线仍低于 90%/95% 目标。

## 端到端风险评测（43 张独立 test）

| 指标 | 结果 |
| --- | ---: |
| 风险条件漏报率 | 33.3% |
| 风险条件召回率 | 66.7% |
| 正常样本误报率 | 8.0% |
| Macro F1 | 0.685 |
| Micro F1 | 0.706 |
| 分析失败率 | 0.0% |
| 平均耗时 | 30.3 s |
| 平均模型调用 | 4.0 |

注意：旧版“漏报样本率 25%”混入正常图片并排除失败样本，已废止。Top 5 修复后两次全量条件漏报率分别为 33.3% / 44.4%，条件召回率 66.7% / 55.6%，Macro F1 0.685 / 0.513；平均条件漏报率约 38.9%，但方差较大，不能引用单次最好成绩。另发现检测数据集存在 train/val/test 重复与近重复，YOLO 指标需在干净划分上重算，不能视为完全独立结果。

## 本版功能

- YOLO + OCR + 化学相 + VLM 结构化事实融合
- 确定性风险规则引擎：触发条件、排除条件、证据链、严重度
- 默认架构：VLM 结构化感知 + 确定性规则 + 规则型调度仲裁 + 确定性复核；无法裁定保持 uncertain
- bbox/IoU/OCR 一对一几何融合，保留同类多实例
- ByteTrack 区域规则、传感器融合、SQLite 事件库、人工复核历史、框选纠错
- 流式快慢双路径实测 9.9–15.1 FPS、p95 26–41 ms；VLM/OCR/化学相按候选事件触发
- 人工纠错记录、approved 硬覆盖、增量导出与轻量微调闸门
- YOLO 运行时支持重复框抑制、逐类阈值和低置信度复核队列
- YOLO、OCR、物品 VLM、化学相四阶段并行
- GUI 模型设置：OpenAI 兼容 base_url、model、API Key、image_format，可测试连接
- GUI 按钮、移动端布局、键盘操作、错误提示与可访问性修复
- 不自动下载 Qwen/Ollama；本地 Ollama 由用户自行配置，Qwen2.5-VL 3B 仅作候选复核

## 运行

```bash
python -m pip install -r requirements.txt
cp configs/llm_config.example.json configs/llm_config.json
# 编辑 configs/llm_config.json 填写 base_url/model/api_key
python src/main.py serve --port 8000
```

Windows 可直接双击 `start_gui.bat`；启动前会运行 `scripts/check_env.py` 自检。

模型权重通过 Git LFS 提供；clone 后执行 `git lfs pull`。

## 安全

- `configs/llm_config.json` 含明文 API Key，已加入 `.gitignore`，不要提交。
- 环境变量 `SAFETY_LLM_*` 优先于 GUI 保存的配置。
- 模拟模式只用于流程演示，不构成真实风险结论。

## 测试

- 定向校准：8/8 目标风险确认，0 失败；平均约 36.6 秒、2 次 VLM 调用
- 全量回归：638 passed
- GUI/设置专项：8 passed
- 浏览器可访问性：0 violations
