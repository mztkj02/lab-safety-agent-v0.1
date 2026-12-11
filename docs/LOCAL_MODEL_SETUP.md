# 本地小型 VLM 部署与实测

- 日期：2026-12-11
- 运行时：Ollama 0.40.21
- 模型：`qwen2.5vl:3b`（3.2 GB）
- 端点：`http://127.0.0.1:11434/v1`
- 硬件：RTX 5070 Laptop GPU，8 GB 显存

## 安装状态

Ollama 已安装并运行；本地已有：

- `qwen2.5vl:3b`
- `qwen2.5-coder:7b`
- `qwen3:8b`
- `qwen3:4b`

模型权重不进入 Git 仓库。

## 真实视觉 smoke

输入：`data/synth/synth_ppe_missing_02.jpg`

- 耗时：**9.46 秒**
- GPU 占用：约 **5.26 GB / 8.15 GB**
- 输出：可返回中文 JSON，能描述人员、实验台、设备外观
- 结果文件：`reports/local_vlm_smoke/result.json`

## 质量边界

该 3B 模型适合做：

- 候选事件初筛
- 场景描述
- 人工复核辅助
- 离线演示

不适合作为唯一风险判定器。本次输出中 PPE 和可见风险为 `null`，并对设备功能/试剂身份有不准确推断，说明：

1. 不能把自由文本描述直接升级为 `confirmed`
2. 试剂名称仍必须由 OCR/登记表确认
3. 最终风险必须经过确定性规则、证据链和调度仲裁

## 接入方式

GUI 模型设置填写：

- Base URL：`http://127.0.0.1:11434/v1`
- Model：`qwen2.5vl:3b`
- API Key：可填任意非空占位值，Ollama 默认不校验

由于安全策略默认禁止 localhost/私网模型地址，需显式设置：

```powershell
$env:SAFETY_ALLOW_PRIVATE_LLM=1
```

然后再启动 GUI。生产环境建议使用独立服务账号、网络隔离和访问控制。
