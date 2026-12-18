# 依赖与运行环境

## 1. 基础依赖

来源：`../../requirements.txt`

| 依赖 | 声明 | 用途 |
|---|---|---|
| Flask | `>=3.0.0` | Web GUI |
| opencv-python | `>=4.8.0` | 视频抽帧 |
| Pillow | `>=10.0.0` | 图像裁剪 |
| onnxruntime | `>=1.17` | 本地 ONNX 视觉后端 |
| rapidocr-onnxruntime | `>=1.3` | 中文 OCR |
| pytest | `>=7.0.0` | 测试 |

真实多模态模型调用使用标准库 `urllib`，不需要厂商 SDK。未配置 API Key 时可走模拟模式，但模拟结果不能作为真实实验结论。

## 2. 流式可选依赖

来源：`../../requirements-streaming.txt`

| 依赖 | 声明 |
|---|---|
| ultralytics | `>=8.0.0` |
| httpx | `>=0.28,<1`（满足 ultralytics-platform 的运行时依赖） |
| supervision | `==0.33.2` |
| trackers | `==2.7.1` |

## 3. 已测环境快照

- OS：Windows 11 10.0.26200
- Python：3.12.14
- torch：2.15.0+cpu
- CUDA：不可用
- Flask：3.1.3
- opencv-python：5.1.0.95
- Pillow：12.3.0
- onnxruntime：1.31.0
- rapidocr-onnxruntime：1.4.4
- pytest：9.2.0
- ultralytics：8.4.226
- supervision：0.33.2
- trackers：2.7.1

完整安装快照见 `requirements-resolved.txt`，机器可读版本见 `environment.json`。

## 4. 安装

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# 可选：流式基准
.\.venv\Scripts\python.exe -m pip install -r requirements-streaming.txt
```

`requirements-resolved.txt` 是当前机器的 `pip freeze` 快照，不是跨平台 lockfile；其中包含 Git 来源包和本机解析版本，迁移环境应以 `requirements*.txt` 的声明为准并重新验证。

## 4.1 依赖一致性检查

Freeze 前必须执行：

```powershell
.\.venv\Scripts\python.exe -m pip check
```

`ultralytics` 在 Python 3.11+ 会安装 `ultralytics-platform`，后者要求 `httpx>=0.28,<1`。因此 `requirements-streaming.txt` 显式声明 httpx，避免“能导入但 pip check 失败”的不一致环境。Freeze 时还会执行 streaming smoke，结果随 Release 记录。

## 5. 模型与凭据边界

- 不自动下载 Qwen/Ollama。
- 本地 YOLO、OCR、化学相权重必须事先存在并核对 SHA256。
- API Key 只放 `.env` 或 `configs/llm_config.json`；两者都不应进入发布包。
- `SAFETY_LLM_*` 环境变量优先于 GUI/文件配置。
- 本包没有包含任何 API Key、cookie、token 或聊天记录。
