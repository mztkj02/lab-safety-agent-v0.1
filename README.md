# LabScope · 实验室安全智能识别

工科导论结题项目：**一个能跑、能查、能改的实验室安全分析原型**——上传现场照片、视频或监控流，
它告诉你哪里可能有风险、凭什么、该怎么办，并把人的复核意见变成可回滚的改进。

> 2026-12-23 · `1221night` · 状态 **NO-GO**（未取得独立验收）

---

## 当前状态

- **整体完成度自评 ≈62%，NO-GO**；四条硬线尚未按独立、干净口径 claim 达标。
- **测试**：`4,397 passed / 2 skipped`（r19 全量）；18 轮独立复审 R11→R18 新编号发现 22→10→2→6→4→4→0→0。
- **主口径（in-sample，非验收）**：56 张 GT v2 · bbox AP50 **0.3984**（TP 446/852，preds 1424；AI 共识 GT，非 gold）；pilot15 .8451 是 15 张同集选权上界；oracle 覆盖 66.08% 是覆盖上限、不是 AP。
- **风险**：r785 回溯 union+zoom 漏 2/31=6.45%（Wilson 95% CI 上限 20.7%），FP 13/40，无独立 gold。
- **吞吐**：w24 90 帧 in-stream 1.000 FPS / 含尾 0.817 / p95 14.86s；w32 1.041；不是 SLA。
- **GUI 真机实测**：空白 Edge profile + 真人鼠标键盘 + 真实 CommandCode key → 39/39 断言通过，3 次模型调用、23,314 tokens、101.0 s、11 findings（2 high）。
- **权重**：`models/lab_items_yolo.pt`（90 类）、`models/heinsight_chemical.pt`、`models/chemeq25_yolo11n.pt`、`models/ppe_zoom_yolo26m.pt`（COCO yolo26m）都在库；`ppe_zoom` 默认关闭。
- **Token 总消耗（2026-12-23 00:45 快照）**：**19,255,820,228（19.26 B）** = input 412,238,577 + cacheRead 18,785,127,473 + output 58,454,178；76,618 条 assistant 消息；994 个会话（主 12 + 子 982）；8 家 provider、22 组 model。

---

## 系统功能介绍

一句话：**把实验室的现场照片、视频或监控流交给它，它帮你看一遍，告诉你哪里可能有风险、凭什么、该怎么办。**

### 能做的事

1. **看照片，出风险报告** —— 上传一张实验室照片，得到：有哪些风险、在画面哪个位置、有多严重、图上证据是什么、建议怎么处理、这条结论有多大把握。
2. **看视频，给时间段** —— 上传一段实验视频，它按时间逐段看，告诉你风险出现在哪个时间段。
3. **接监控流，边看边报** —— 填一路监控流地址，它按帧分析，实时给出风险时间线，可以随时停。
4. **每条发现都带五件套** —— 位置、时间、证据、建议、不确定性；「没把握」会明说「需要人工复核」，不会硬说「安全」。
5. **自己挑模型** —— 设置里可以管理多个模型，按用途选；一键测试连不连得上；也能用本机模型（图片不出本机）。
6. **费用先知道** —— 每次分析显示用了多少 token、花了多久、大概多少钱；开始前先给预估，超过预算会先拦住。
7. **人工复核** —— 有「待复核」队列：可以确认、驳回、改风险类型、写备注；全部留记录，可以撤销。
8. **越用越准** —— 复核和纠错会沉淀成案例 → 给出策略改进草案 → 经过确认才生效；不满意可以回滚。
9. **模型评测** —— 用 56 张基准图测一测：准确率、耗时、建议并发、预警滞后多少秒；测前会告诉你大概花多少钱。
10. **试剂登记** —— 把试剂登记一次，之后会提醒哪些试剂不能放在一起。
11. **分析记录** —— 历史报告都能翻出来，重新查看。
12. **风险推演** —— 能生成 2D 示意动画，看「不管 / 减速 / 绕行 / 隔离栏」几种情况会怎样（只是示意，不是物理仿真）。

### 三种输入

| 输入 | 给什么 |
|---|---|
| 图片 | 一张实验室照片 → 一份风险报告 |
| 视频 | 一段视频 → 带时间段的逐段分析 |
| 监控流 | 一路流地址 → 实时风险时间线 |

### 它不承诺的事

- 「没发现风险」不等于「安全」；所有结果都要人再看一眼。
- 视频与监控流是单独的分析通道，结果单独看，不进分析记录。
- 目前没有独立、干净的人工验收测试集，不能当作「已达标」的检测系统。

---

## 快速开始

```powershell
git clone https://github.com/mztkj02/lab-safety-agent-v0.1.git
cd lab-safety-agent-v0.1
python scripts/bootstrap.py          # 建 .venv、装依赖、复制 .env、跑自检
.venv\Scripts\python.exe src\main.py status
.venv\Scripts\python.exe src\main.py serve --port 8000   # 浏览器打开 http://127.0.0.1:8000
```

- 也可以用 `start_gui.bat`（或 `start_gui.ps1 -Port 8001`）。
- 全部依赖见 `requirements.txt`（`bootstrap.py` 会读取它并安装到 `.venv`）：flask、opencv-python、pillow、onnxruntime、rapidocr-onnxruntime、ultralytics、pytest、cryptography。只有跑本地 YOLO 才需要 ultralytics；不装第三方包也能用标准库跑模拟流程。
- 没填 Key 也能跑：系统会进入模拟模式，界面和报告都明确标 `simulated`，不会冒充真实结论。
- 填 Key：`.env` 里设 `SAFETY_LLM_API_KEY`（也支持在界面「模型设置」里填，多档案存储）。
- 可选：`pip install ultralytics`，本地 YOLO 才生效。
- 常见问题：务必用 `.venv\Scripts\python.exe`；`401/403` 是 Key 错或过期；连续 `429` 是模型侧限流。
- 多账号/OP-管理员-成员/操作日志/在线人员/远程访问通道：[`docs/ACCOUNTS_r906.md`](docs/ACCOUNTS_r906.md)（普通 `main.py serve` 默认开启；空库时会显示「创建首个 OP」向导；与 r904 单密钥互斥）。
- **给下一个 AI/运维的接管手册**：[`docs/AI_HANDOFF_r906.md`](docs/AI_HANDOFF_r906.md)（首次创建 OP、账号/权限/审计/隧道、备份恢复、验证、已知坑）。
- 旧版远程访问（单专属密钥）：[`docs/REMOTE_ACCESS_r904.md`](docs/REMOTE_ACCESS_r904.md)（已被 r906 替代，仅在 `SAFETY_REMOTE_ACCESS=1` 时启用）。

### 典型 API

| 用途 | 入口 |
|---|---|
| 单图分析 | `POST /api/analyze` |
| 视频分析 | `POST /api/video/analyze` |
| 监控流 | `/api/stream/*`（probe / snapshot / start / stop） |
| 报告 / 记录 | `/api/report/<id>`、`/api/analysis_records` |
| 事件复核 | `/api/events*` |
| 模型档案 | `/api/profiles*`、`/api/settings*` |
| 评测 | `/api/benchmark/*` |
| 复核反馈 / 版本 | `/api/feedback`、`/api/versions`、`/api/promote`、`/api/rollback` |

---

## 关键设计（当前主链）

- **默认只有一次 VLM 感知调用**；风险分析、证据复核、仲裁都是确定性代码（不是三个 LLM 投票）。
- **三态 + 路由**：confirmed / uncertain / rejected 是证据状态；`auto_candidate` 只是路由标签，永远不会被写成 confirmed——只有人工能确认。
- **证据只能降不能升**；证据不足 / 互相打架 → uncertain → 转人工；覆盖不到的风险类型（coverage_gap）强制人审。
- **失败不能伪装成「没发现风险」**：模型全失败会生成 `analysis_failed` 伪 finding，标题直接写「分析未完成」。
- **预算前门**：调用前先查预算，超了直接 402；未知单价 fail-closed；没用 usage 记为 null，不记 0。
- **告警去抖**：同一摄像头连续 2 帧 `auto_candidate` 才算数（可调 1–10）；同帧 / 缓存帧 / 合并帧不涨 streak；通知默认关闭、opt-in 才发、只发摘要。
- **可追溯**：每条发现都有五件套 + 哈希账本；改判留痕可 undo；晋升需 reviewer + 开发集闸门；可回滚。
- **隐私与安全**：Key 加密存本机、界面脱敏、不进日志；路径 / SSRF 白名单；本地模型可选（`local_only` 严格回环）。
- **权重**：`lab_items_yolo.pt`（90 类）、`heinsight_chemical.pt`、`chemeq25_yolo11n.pt`、`ppe_zoom_yolo26m.pt`（COCO yolo26m）都在库；`ppe_zoom` 默认关闭（`SAFETY_PPE_ZOOM=1` 或策略里 `agents.perception.ppe_zoom=true` 才开）。缺权重时自动降级为「仅 VLM」并在界面提示。
- `expert_router` 是**未启用的可选实验**（要 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1`，权重不在库），默认不走。

完整 67 条技术巧思：[`reports/fusion/qa/TECH_GEMS_r902.md`](reports/fusion/qa/TECH_GEMS_r902.md)；
系统流程与硬门全表见复盘 §2。

---

## 模型接入

支持三类接口（在「模型设置」里配，或写 `.env`）：

- **OpenAI 兼容**（`/chat/completions`）：OpenAI、智谱、Kimi Code、CommandCode、DashScope、DeepSeek、Ollama / LM Studio 等；
- **Anthropic Messages**（`/v1/messages`）；
- **本地**（Ollama 等）：需设置 `SAFETY_ALLOW_PRIVATE_LLM=1` 才允许保存本机 http 地址。

.env 最小示例：

```ini
SAFETY_LLM_API_KEY=你的Key
SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
SAFETY_LLM_MODEL=glm-4v-flash
SAFETY_LLM_IMAGE_FORMAT=base64
```

完整说明：[`docs/MODEL_ACCESS_r873.md`](docs/MODEL_ACCESS_r873.md)。

---

## 测试与质量

```powershell
.venv\Scripts\python.exe -m pytest tests -q      # 当前全量：4,397 passed / 2 skipped
```

- 18 轮独立复审：每轮都是「独立复审 → 可复现 → 修 → 全量回归」，R17、R18 连续两轮新编号发现为 0。
- GUI 真人实测：39/39 断言通过、12 张截图，0 error。
- 数据泄漏防护：`record_correction()` 写经验前查 test 集 id（命中即抛）；test 不写 experience。

### 口径与局限（必须一起说）

- bbox AP50 **0.3984** 是 56 张 GT v2 的 **in-sample 诊断**，不是独立验收；AI 共识 GT，非人工 gold。
- pilot15 .8451 是 15 张里搜了 74,637 次参数后的上界，直搬 56 张只有 .3980——**搜参集 ≠ 测试集**。
- 风险漏报 6.45%（n=31）的 Wilson 95% CI 上限是 **20.7%**；点估计过线 ≠ 达标。
- 视频 / 监控流是独立旁路：不走判官 / 防抖 / events，不进分析记录；真实 RTSP 长时运行尚未验收。
- 风险推演是 2D 示意沙盘，不是物理仿真，不参与判定。
- 试剂相容性表是示意性规则，不是 SDS，不能替代专业评估。

---

## 目录

```text
src/          核心分析链、规则、证据、调度、复核、评测、知识库
app/          Flask API（server.py）
ui/           前端单页（12 个页签）
configs/      策略、模型档案、价格、调度等配置
models/       本地权重（lab_items_yolo / heinsight_chemical / chemeq25 / ppe_zoom_yolo26m）
data/         标注、基准与演示素材
rules/        安全规则库
knowledge/    知识库快照（lab_kb.sqlite / .json）
docs/         模型接入、数据说明等文档
reports/      复盘、QA、结题材料（reports/fusion/qa/）
scripts/      评测、数据、自检脚本
tests/        单元 / 回归测试
```

主要文档：

- 复盘全文（最新口径）：[`reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`](reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md)
- 结题材料（34 页 PPT + 演讲稿 + PDF）：[`reports/fusion/qa/final_report_ppt_r899/`](reports/fusion/qa/final_report_ppt_r899/)
- 技术巧思 67 条：[`reports/fusion/qa/TECH_GEMS_r902.md`](reports/fusion/qa/TECH_GEMS_r902.md)
- 装与跑 / GUI / 测试：[`reports/fusion/SOFTWARE_README_r855.md`](reports/fusion/SOFTWARE_README_r855.md)（r855 时点）
- 模型接入：[`docs/MODEL_ACCESS_r873.md`](docs/MODEL_ACCESS_r873.md)
- 交接：[`reports/fusion/HANDOFF_r901.md`](reports/fusion/HANDOFF_r901.md)

---

## 重要提醒

- 不得制造危险情境采集数据；数据须获得授权并保护隐私。
- 结果必须人工复核；**「未识别到风险」不等于「场景安全」**。
- 模拟模式输出不构成任何真实识别结论。
- 许可：本仓库未授予开源许可，仅内部使用；第三方依赖、预训练权重、数据集与图片仍受各自许可证约束。
