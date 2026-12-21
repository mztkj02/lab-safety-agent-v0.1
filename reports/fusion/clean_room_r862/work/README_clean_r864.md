# LabScope · 实验室危险场景识别 —— 纯净客户端（r862 冷启动包 + r864 修复）

这是从 `lab-safety-agent v0.1`（git `96b4c6a` 工作树，2026-12-21 快照）整理出的**最小可运行副本**，用于「用户自带 API Key 的冷启动验收」。
本版在 r862 包的基础上合入 r864 的 clean-room 小修（见 §5）。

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
| `requirements.txt`、`.env.example`、`README.md`、`LICENSE` | 依赖、说明与许可声明 |

**没有（有意排除）**

- `.git/`、`.venv/`、`__pycache__/`、`.pytest_cache/`、临时目录
- `models/*.pt` 权重（约 290 MB）、`weights/`、`vision/` 等大文件
- `reports/` 历史报告/会话、`data/` 数据集、`dataset/`、`tests/`（旧测试强依赖旧数据与权重）
- `.env`、`configs/llm_config.json` 里的任何 Key（`llm_config.json` 为空 Key 的干净默认值）
- 旧 `memory/cases.json` 与 `memory/lab_inventory.json` 的历史内容（已重置为空）

**因此哪些功能会降级（如实，且现在会明确提示）**

- 本地 YOLO / 化学相检测**不会运行**（权重不在包内）。不再静默跳过：页面顶部会显示
  **「本地权重缺失，已跳过本地 YOLO（仅 VLM）」** 并列出缺失文件；`GET /api/status`、
  `GET /api/ai_overview`、`GET /api/gateway_status` 也会返回 `local_weights_missing` / `warnings`。
  想恢复本地检测：把 `models/lab_items_yolo.pt`、`models/heinsight_chemical.pt` 放回 `models/`，
  并安装可选依赖 `ultralytics`（会拉起 torch，体积大）。
- 「模型设置 → 识别准确率 / 融合来源」里的多路 bbox 融合源在包内**没有预测缓存**：
  已启用的 `deepseek_vlm` / `vlm_v3` / `kimi_vlm` 会显示 **「缓存缺失·需先跑预测」**，
  `owlv2` 显示「权重缺失」；不会再有 `status=available` 的假可用。`preds_path` 需要
  `reports/fusion/...` 的预测产物（本包不含），可另行拷贝或重跑预测。
  权重路径已改为**相对仓库根**（`weights/coco_yolo_ens/...`、`reports/fusion/...`），
  不再写死 `D:/XHHinfo/...` 绝对路径。
- 主分析链路仍可走 **VLM(API) → 结构化 facts → 确定性规则 → 证据链**；OCR 依赖 `rapidocr-onnxruntime`（`requirements.txt` 已含，可装）。
- `configs/strategy_current.json` 等策略配置均保留，未删任何规则/功能；回归数字与验收声明见上游报告（不在本包）。

## 2. 环境

- Windows 10/11（也带 `start_gui.sh`），Python 3.9+（`scripts/bootstrap.py` 最低要求；r862 验收用 **3.12.14** 实测），可访问外网（调用 VLM 接口）。
- 首次安装（二选一）：

```powershell
# 方式 A：一键（建 .venv + pip install + 复制 .env）。本包未带旧 tests，所以加 --skip-tests
python scripts/bootstrap.py --skip-tests

# 方式 B：手工
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

- `requirements.txt`：Flask、opencv-python、pillow、onnxruntime、rapidocr-onnxruntime、pytest，以及
  **可选**的 `ultralytics`（本地 `.pt` 检测用；会拉起 torch，不跑本地检测可以不装，或从 requirements 里注释掉）。
  `requirements-streaming.txt` 另含流式/跟踪依赖。
- 若 pip 慢，可加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。

## 3. 启动

```powershell
# 双击 start_gui.bat（默认 http://127.0.0.1:8000；端口可配）
start_gui.bat 8001            # 参数优先
$env:SAFETY_GUI_PORT = 8001; .\start_gui.bat   # 或环境变量；都不给则 8000
# 或 PowerShell（推荐，可查端口占用）：
.\start_gui.ps1 -Port 8163
# 或直接：
.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
```

浏览器打开对应端口（例如 `http://127.0.0.1:8001`）。

- 启动时 `scripts/check_env.py` 会打印自检：**缺 `models/*.pt` 权重会 WARN，属预期**（本包不含权重）；它会读 `.env` / `configs/llm_config.json`，并只显示「API Key 已配置 / 来源」，不显示 Key 值。API Key 是否生效以页面「模型设置」或 `GET /api/status` 的 `backend.mode`（`api` / `mock`）为准。
- PowerShell 执行策略为 Restricted 时 `.\start_gui.ps1` 会被系统拦截（脚本本身没问题），可用：
  `powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001`，或 `start_gui.bat 8001`，或直接跑第 3 节最后一条 python 命令。
- 服务只在 `127.0.0.1` / `localhost` 上监听并校验 Host/Origin（`SAFETY_ALLOWED_HOSTS` 可改）。

## 4. 第一次使用（填你自己的 API Key）

1. 左侧 **模型设置** → 「服务商预设」选一个（智谱 GLM-4V-Flash 免费档 / Kimi K3.1 Pro / CommandCode DeepSeek V4.1 Flash / OpenAI / 自定义 OpenAI 兼容接口）。选预设会自动填 base_url、模型名、图片格式（智谱为 `base64`，其余多为 `data_uri`）。
2. 粘贴 **API Key** → 点 **测试连接**（会发一次极小的 chat/completions 探活）→ 看到「连接成功」→ 点 **保存设置**。
   - Key 只写本机 `configs/llm_config.json`，页面不回显；删除该文件即可重置。
   - 默认 **环境变量优先**（`SAFETY_LLM_API_KEY` / `SAFETY_LLM_BASE_URL` / `SAFETY_LLM_MODEL` / `SAFETY_LLM_IMAGE_FORMAT`）。如果本机已有这些环境变量、想让页面配置接管，勾选「允许此页配置覆盖环境变量」并重新填 Key 保存。
   - 不填 Key → `backend.mode=mock`，页面标「演示 / 模拟」，仅演示流程。
3. **分析工作台** → 选一张试用样例（如「热源操作」）或拖入自己的图片/视频 → **运行分析**。等待时间取决于 VLM 接口（免费档可能 30–90 秒/张）。
4. **事件复核** → 待复核队列 → 打开事件 → 填复核人 → 确认 / 驳回 / 改类型 → 保存。
   结果卡与值班总览的「待复核」现在是同一口径（进入复核队列的线索数，含 `uncertain`）。
5. **策略版本** → 查看当前策略与历史版本；晋升 / 回滚要填确认人（会写快照与账本）。**纠错反馈** 会生成策略草案（待人工确认）。
6. 可选：**试剂登记**、**框选纠错**、**报告下载 MD/JSON**、**风险推演（示意，非物理仿真）**。

## 5. 已知边界 / 坑（r862 验收发现 → r864 修复状态）

- ✅ 硬编码绝对路径：`configs/fusion_sources.json`、`configs/model_registry.json`、
  `models/lab_items_yolo.expert_router*.json` 已改为相对仓库根（`weights/...`、`models/...`），
  加载器按仓库根解析；`fusion_eval_r816.py` 复算 config 默认 AP50 仍为 **0.8451**（TP 63/71，252 框）。
- ✅ 静默跳过：缺失 `models/*.pt` 时页面顶部提示「本地权重缺失，已跳过本地 YOLO（仅 VLM）」，
  接口返回 `local_weights_missing` / `warnings`；网关保留 `missing_weights` 并带 `local_warnings`。
- ✅ 融合来源假可用：`preds_path` 缺失时状态为「缓存缺失·需先跑预测」、`runtime_available=false`；
  `bbox_fusion.available_sources()` 同样返回 `False`。
- ✅ 待复核口径：结果卡统一读 `summary.pending_review`（= 复核队列条数），与 `/api/events` 的
  `queue_count`、`/api/events/review-queue` 的 `count` 一致；`needs_human_review` 仅保留「优先复核标记」含义。
- ✅ 启动：`start_gui.bat` 支持 `start_gui.bat <端口>` 或 `SAFETY_GUI_PORT`，默认 8000。
- ✅ `requirements.txt` 已列出可选 `ultralytics`；✅ 新增仓库级 `LICENSE`（**未授予开源许可，仅内部使用**）。
- 未带 `data/` 时，`GET /api/compare` 会返回 400「找不到测试集标注文件……」（普通使用不涉及；9 个页面里没有 compare 入口）。
- 数据/图片版权与许可说明仍留在上游 `reports/...`（不在本包）；对外分发前需另行确认。
- 事件库/会话/上传/账本都写在包内 `reports/`（首次启动自动创建）。要重置：停服务后删除该目录（或只删 `reports/sessions`、`reports/events.sqlite3`、`reports/uploads`）。
- 分析质量：**NO-GO**，任何输出必须人工复核。

## 6. 目录

```text
app/  src/  ui/  configs/  config/  rules/  knowledge/  versions/  models/  memory/
scripts/  start_gui.bat  start_gui.ps1  start_gui.sh  requirements.txt  .env.example  LICENSE
reports/        # 首次启动自动创建：sessions / uploads / events.sqlite3 / 账本
```
