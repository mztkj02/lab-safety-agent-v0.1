# LabScope · 实验室危险场景识别 —— 纯净客户端（r862 冷启动包）

这是从 `lab-safety-agent v0.1`（git `96b4c6a` 工作树，2026-12-21 快照）整理出的**最小可运行副本**，用于「用户自带 API Key 的冷启动验收」。

> **边界先说清楚**：这是课程 / 教学原型，整体 **NO-GO**（独立检测 mAP@50 ≥ 90%、端到端漏报 < 10% 等硬线均未达到；详见上游仓库 `reports/fusion/SOFTWARE_README_r855.md` 与 `COMPLETION_SCORE_r843.md`，它们不在本包内）。
> 未配置 API Key 时自动进入 **mock 模拟模式**，页面会标「演示」，结果**不是识别结论**。
> 本包验证的是「装得上、起得来、填 Key 后分析/复核/版本/证据链能走通」，**不是准确率验收**；任何输出都需要人工复核，未识别到风险 ≠ 安全。

## 1. 包里有什么 / 没有什么

**有（运行必需）**

| 路径 | 说明 |
| --- | --- |
| `app/server.py` | Flask 服务（页面 + `/api/*`） |
| `src/` | 分析/规则/证据链/复核/策略版本等 Python 源码 |
| `ui/index.html`、`ui/examples/*.png` | 单页前端 + 6 张试用样例（界面「换一组」会用到全部 6 张） |
| `configs/`、`config/`、`rules/`、`knowledge/` | 当前策略、规则、知识库、设置等 |
| `versions/` | 策略/规则历史快照（「策略版本」页用） |
| `models/*.json`、`models/*.yaml` | 模型**元数据**（阈值/专家路由/风险预测参数），不含权重 |
| `memory/` | **空骨架**（0 个纠错案例、0 条试剂登记），不是主仓的旧历史 |
| `scripts/check_env.py`、`scripts/bootstrap.py` | 启动自检、首次环境初始化 |
| `start_gui.bat` / `start_gui.ps1` / `start_gui.sh` | 启动脚本 |
| `requirements.txt`、`.env.example`、`README.md` | 依赖与说明 |

**没有（有意排除）**

- `.git/`、`.venv/`、`__pycache__/`、`.pytest_cache/`、临时目录
- `models/*.pt` 权重（约 290 MB）、`weights/`、`vision/` 等大文件
- `reports/` 历史报告/会话、`data/` 数据集、`dataset/`、`tests/`（旧测试强依赖旧数据与权重）
- `.env`、`configs/llm_config.json` 里的任何 Key（`llm_config.json` 为空 Key 的干净默认值）
- 旧 `memory/cases.json` 与 `memory/lab_inventory.json` 的历史内容（已重置为空）

**因此哪些功能会降级（如实）**

- 本地 YOLO / 化学相检测**不会运行**（权重不在包内，检测器会静默跳过，不报错）。
- 「模型设置 → 识别准确率 / 融合来源」里的多路 bbox 融合源会显示**缺权重**（`configs/fusion_sources.json`、`configs/model_registry.json` 里的 `weights_paths` / `preds_path` 仍指向主仓 `reports/fusion/...` 与 `D:/XHHinfo/...` 绝对路径，这是已知的硬编码坑）。
- 主分析链路仍可走 **VLM(API) → 结构化 facts → 确定性规则 → 证据链**；OCR 依赖 `rapidocr-onnxruntime`（`requirements.txt` 已含，可装）。
- `configs/strategy_current.json` 等策略配置均保留，未删任何规则/功能；回归数字与验收声明见上游报告（不在本包）。

## 2. 环境

- Windows 10/11（也带 `start_gui.sh`），Python 3.9+（`scripts/bootstrap.py` 最低要求；本次验收用 **3.12.14** 实测），可访问外网（调用 VLM 接口）。
- 首次安装（二选一）：

```powershell
# 方式 A：一键（建 .venv + pip install + 复制 .env）。本包未带旧 tests，所以加 --skip-tests
python scripts/bootstrap.py --skip-tests

# 方式 B：手工
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

- `requirements.txt`：Flask、opencv-python、pillow、onnxruntime、rapidocr-onnxruntime、pytest。
  `requirements-streaming.txt` 是可选（ultralytics/跟踪/流式基准），只跑图片分析不需要。
- 若 pip 慢，可加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。

## 3. 启动

```powershell
# 双击 start_gui.bat（默认 http://127.0.0.1:8000）
# 或 PowerShell（推荐，可指定端口、启动前查端口占用）：
.\start_gui.ps1
.\start_gui.ps1 -Port 8163
# 或直接：
.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
```

浏览器打开 `http://127.0.0.1:8000`（端口被占用就换一个）。

- 启动时 `scripts/check_env.py` 会打印自检：**缺 `models/*.pt` 权重会 WARN，属预期**（本包不含权重）；它会读 `.env` / `configs/llm_config.json`，并只显示「API Key 已配置 / 来源」，不显示 Key 值。API Key 是否生效以页面「模型设置」或 `GET /api/status` 的 `backend.mode`（`api` / `mock`）为准。
- PowerShell 执行策略为 Restricted 时 `.\start_gui.ps1` 会被系统拦截（脚本本身没问题），可用：
  `powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001`，或直接跑第 3 节最后一条 python 命令。
- 服务只在 `127.0.0.1` / `localhost` 上监听并校验 Host/Origin（`SAFETY_ALLOWED_HOSTS` 可改）。

## 4. 第一次使用（填你自己的 API Key）

1. 左侧 **模型设置** → 「服务商预设」选一个（智谱 GLM-4V-Flash 免费档 / Kimi K3.1 Pro / CommandCode DeepSeek V4.1 Flash / OpenAI / 自定义 OpenAI 兼容接口）。选预设会自动填 base_url、模型名、图片格式（智谱为 `base64`，其余多为 `data_uri`）。
2. 粘贴 **API Key** → 点 **测试连接**（会发一次极小的 chat/completions 探活）→ 看到「连接成功」→ 点 **保存设置**。
   - Key 只写本机 `configs/llm_config.json`，页面不回显；删除该文件即可重置。
   - 默认 **环境变量优先**（`SAFETY_LLM_API_KEY` / `SAFETY_LLM_BASE_URL` / `SAFETY_LLM_MODEL` / `SAFETY_LLM_IMAGE_FORMAT`）。如果本机已有这些环境变量、想让页面配置接管，勾选「允许此页配置覆盖环境变量」并重新填 Key 保存。
   - 不填 Key → `backend.mode=mock`，页面标「演示 / 模拟」，仅演示流程。
3. **分析工作台** → 选一张试用样例（如「热源操作」）或拖入自己的图片/视频 → **运行分析**。等待时间取决于 VLM 接口（免费档可能 30–90 秒/张）。
4. **事件复核** → 待复核队列 → 打开事件 → 填复核人 → 确认 / 驳回 / 改类型 → 保存。
5. **策略版本** → 查看当前策略与历史版本；晋升 / 回滚要填确认人（会写快照与账本）。**纠错反馈** 会生成策略草案（待人工确认）。
6. 可选：**试剂登记**、**框选纠错**、**报告下载 MD/JSON**、**风险推演（示意，非物理仿真）**。

## 5. 已知边界 / 坑（来自 r862 冷启动验收，详见验收报告）

- 本地检测权重不在包内 → 「识别准确率 / 融合来源」「模型网关」会显示 `missing_weights`；这不影响 VLM 主链路，但本地 bbox/融合类功能不可用。想要这些功能需从主仓单独拷 `models/`、`reports/fusion/resident_optimizer/...` 等（本包不含）。
- `configs/fusion_sources.json`、`configs/model_registry.json`、`models/lab_items_yolo.expert_router*.json` 里有 `D:/XHHinfo/...` 与主仓相对路径的硬编码；换机后只有相关可选功能受影响。另附 `configs/fusion_sources.example.json`、`configs/model_registry.example.json`（r861 新增的脱敏模板，相对占位路径，可作改配参考）。
- 未带 `data/` 时，`GET /api/compare` 会返回 400「找不到测试集标注文件……」（普通使用不涉及；9 个页面里没有 compare 入口）。
- 上游无仓库级 `LICENSE`；数据/图片版权与许可说明在上游 `reports/...`（不在本包）。
- 本包为 2026-12-21 12:4x 的快照，含 r861 小缺口修复（`start_gui.ps1`、`check_env.py` 读 `.env`、example 配置）；不含之后的主仓变更。
- 事件库/会话/上传/账本都写在包内 `reports/`（首次启动自动创建）。要重置：停服务后删除该目录（或只删 `reports/sessions`、`reports/events.sqlite3`、`reports/uploads`）。
- 分析质量：**NO-GO**，任何输出必须人工复核。

## 6. 目录

```text
app/  src/  ui/  configs/  config/  rules/  knowledge/  versions/  models/  memory/
scripts/  start_gui.bat  start_gui.ps1  start_gui.sh  requirements.txt  .env.example
reports/        # 首次启动自动创建：sessions / uploads / events.sqlite3 / 账本
```
