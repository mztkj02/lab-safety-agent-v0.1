# 实验室危险场景识别与自进化 Agent

> **文档索引（2026-12-23）**
> - 当前状态（本页）· 复盘全文：[`reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md`](reports/fusion/qa/LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md)（§16 为最新补记）
> - 结题材料：[`reports/fusion/qa/final_report_ppt_r899/`](reports/fusion/qa/final_report_ppt_r899/)（34 页 PPT + 演讲稿 + PDF + 预览图）
> - 技术巧思 67 条：[`reports/fusion/qa/TECH_GEMS_r902.md`](reports/fusion/qa/TECH_GEMS_r902.md)
> - 装与跑 / GUI / 网关 / 融合 / 复核 / 测试：[`reports/fusion/SOFTWARE_README_r855.md`](reports/fusion/SOFTWARE_README_r855.md)
> - 模型接入：[`docs/MODEL_ACCESS_r873.md`](docs/MODEL_ACCESS_r873.md) · 交接：[`reports/fusion/HANDOFF_r901.md`](reports/fusion/HANDOFF_r901.md)
>
> 说明：从「一、5 分钟跑起来」往后的正文是 12-18 前写的开发记录，命令与思路大多仍适用；但其中
> 「三个 Agent」的架构描述是**早期版本**。当前默认主链是 **1 次 VLM 感知 + 确定性规则/证据/仲裁**（见复盘 §2）。
> 数字与口径以本页顶部「当前状态」与复盘为准。

## 当前状态（2026-12-23 终态）

- **整体完成度自评 ≈62%，NO-GO**；四条硬线仍未按独立、干净口径 claim 达标。
- **测试**：`4,397 passed / 2 skipped`（r19 全量，`reports/fusion/qa/full_pytest_r19_after_fixes.txt`）；18 轮独立复审 R11→R18 新编号发现 22→10→2→6→4→4→0→0。
- **主口径（in-sample，非验收）**：56 张 GT v2 · bbox AP50 **0.3984**（TP 446/852，preds 1424；AI 共识 GT，非 gold）；pilot15 .8451 为 15 张同集选权上界；oracle 覆盖 66.08% 是覆盖上限、不是 AP。
- **风险**：r785 回溯 union+zoom 漏 2/31=6.45%（Wilson 95% CI 上限 20.7%），FP 13/40，无独立 gold。
- **吞吐**：w24 90 帧 in-stream 1.000 FPS / 含尾 0.817 / p95 14.86s；w32 1.041；不是 SLA。
- **GUI 真机实测**：空白 Edge profile + 真人鼠标键盘 + 真实 CommandCode key → 39/39 断言通过，3 次模型调用、23,314 tokens、101.0 s、11 findings（2 high）。
- **权重**：`models/lab_items_yolo.pt`（90 类）、`models/heinsight_chemical.pt`、`models/chemeq25_yolo11n.pt`、`models/ppe_zoom_yolo26m.pt`（COCO yolo26m，r901 入库）都在库。`ppe_zoom` 默认开关 **false**；`DEFAULT_WEIGHTS` 已改为仓库相对路径。`expert_router` 是未启用的可选实验（权重不在库，默认不走）。
- **Token 总消耗（2026-12-23 00:45 快照）**：19,255,820,228（19.26 B）= input 412,238,577 + cacheRead 18,785,127,473 + output 58,454,178；76,618 条 assistant 消息；994 个会话（主 12 + 子 982）；主会话 9.10 B / 子智能体 10.15 B；8 家 provider、22 组 model。
- **`ultralytics` 是可选依赖**；缺权重/缺包时 `/api/status` 会提示「本地权重缺失，已跳过本地 YOLO（仅 VLM）」，主流程继续走 VLM + 规则/证据，不是 500。
- **当前 `.env`** 指智谱 `glm-4v-flash`（bbox 不可用，必须人工复核）；Kimi 已于 12-21 授权用于离线 bbox 融合（在线 ≠ 离线实验）。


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

> **历史记录**：以下按日期倒序的旧块是当时的状态 / 改进，保留供追溯；数字与架构不代表当前，当前以本页顶部为准。

> ## 本次改进（2026-12-04）· 训练成果改造成模型无关数据集
>
> 老师提的是「训练结果做成所有 Agent 都能读的库，换更强的 Agent 不用重训」。
> 这一轮把自进化积累的纠错经验从「只对 DeepSeek 有效的提示词补丁」改造成
> **一份任何模型都能直接读的数据集**，并且**如实测了它到底值多少**。
>
> **产物**（`dataset/`，共 6 个文件，可直接拷走）：
>
> | 文件 | 内容 | 用途 |
> | --- | --- | --- |
> | `experience.json` | 结构化经验包：六类风险定义、16 条纠错教训、23 条硬负样本、5 组正向锚点、试剂登记与相容性 | 程序读取后自行拼提示词 |
> | `experience_prompt.md` | 同一份经验包的纯文本版（4515 字符，八节） | 任何 Agent 直接粘进 system prompt |
> | `sft_dev.jsonl` | 41 条 chat messages 训练样本（system 内含经验包） | 微调 |
> | `corrections.jsonl` | 55 条人工纠错记录（原始判定 → 正确判定 + 原因） | 偏好/纠错微调 |
> | `eval_test.jsonl` | 43 条留出测试题（gold 在字段里，与 dev 无重叠） | 换模型后自测 |
> | `manifest.json` | schema 版本、各文件 sha256、来源文件哈希、泄漏检查结果 | 可追溯 |
>
> **实测结论（必须原样讲，不要美化）**：在 43 张 test 图上跑 4 个不同厂商的模型，
>
> | 条件 | 平均准确率 | 相对上一档增益 |
> | --- | --- | --- |
> | 零样本（只给一句话任务） | 0.855 | — |
> | 仅任务说明（告诉模型六类风险是什么） | 0.890 | **+0.035（1.5 张图）** |
> | 完整经验包（上面全部内容） | 0.901 | **+0.012（0.5 张图）** |
>
> 也就是说：**真正有用的是「把六类风险定义讲清楚」，而不是「继承人工纠错经验」。**
> 经验包相对任务说明的增量在噪声内——7 个模型的 bootstrap 95% CI 全部跨 0，
> 相邻档位的 McNemar 检验 p 全部 > 0.05，n=43 下最小可检出效应是 0.14（6 张图），
> 检出功效仅 0.015。要 80% 功效需约 1000 张图，不现实。
>
> 那这份数据集还有什么价值？**可读、不绑模型、可测量、换 Agent 时能直接搬走**——
> 不是「提升 2 个百分点」。详见 [`docs/EXPERIENCE_LADDER_REPORT.md`](docs/EXPERIENCE_LADDER_REPORT.md)
> 与 [`docs/DATASET_CARD.md`](docs/DATASET_CARD.md)，交接说明见
> [`docs/交接文档_数据集改造.md`](docs/交接文档_数据集改造.md)。
>
> **复现**：
> ```bash
> python src/experience_dataset.py                    # 重建数据集（不调模型，秒级）
> python src/experience_eval.py --models all          # 跨模型评测（要 API）
> python src/experience_ablation.py --models GLM-5.3-Flash,Qwen3.8-27B   # 经验阶梯消融
> python scripts/power_analysis.py                    # 这个样本量能测出多大的效应
> ```
>
> **一处需要说明的改动**：`src/llm.py` 之前有个 bug——`max_tokens` 和 `reasoning_effort`
> 配置了却从来没发出去（被 `_post()` 丢掉了）。不同厂商对这个的要求不一样，
> 比如 Kimi-K3.1-Pro 不发 `reasoning_effort: none` 就会默认走思维链，单张图 50 秒。
> 已修复并加了各模型参数表。

> ## 本次改进（2026-12-04）· 护目镜头部复核
>
> **护目镜头部复核（PPE Zoom）**：整图里护目镜只有几十像素，模型 5/5 全漏；
> 改成「YOLO 检人 → 裁头部放大 2 倍 → 单独问是否戴护目镜」后 5/5 判对。
>
> - 代码：`src/ppe_zoom.py`，接在复核之后；缺 `ultralytics` 时自动降级跳过，不影响其它结论。
> - 开关：默认**关闭**（保护低误报主线）。打开方式二选一：
>   策略 JSON 里 `agents.perception.ppe_zoom: true`，或环境变量 `SAFETY_PPE_ZOOM=1`。
> - 实测（43 样本，规则关闭）：F1 0.579→0.645，漏报 0.186→0.116，误报 0.116→0.233。
> - 只修这一类时 F1 上限 0.779（完美检测、零额外误报），详见 `docs/实验记录_头部裁剪护目镜.md`。
>
> ## 本次改进（2026-11-29）
>
> 一次针对「代码说的和实际做到的不一致」的修复 + 补强，共 10 处：
>
> 1. **`feedback` 命令行崩溃**（`src/main.py` 少 import `get_llm`）：纠错案例写进去了、草案却生成不了。
> 2. **开发集 41 个样本里 17 个读不到自己的报告**（标注 id 带 `web_` 前缀、报告名用文件名）：
>    自动纠错案例少 17/41（41.5%），`--resume` 对带 `web_` 的实拍样本失效（test 18/43、dev 17/41，约 42%）。已统一归一化。
> 3. **Web 端评测恒为全漏报**：报告写在 `reports/sessions/<id>/`，评测却只 `glob` 一层。已改递归。
> 4. **成本口径**：`tool_calls` 曾把 LLM 调用也算进去（每个样本恒为 1），现在只数 `agent_tool.*`；
>    成本分母与 P/R 用同一批样本。
> 5. **回退不彻底**：以前只回退配置、规则库里新增的规则永久留着；现在晋升前/后都留
>    `versions/rules_<ver>.json` 快照，`rollback` 连带还原。
> 6. **重复帧被当成「风险持续」**：视频里同一张图重复出现会把置信度加成到 1.0（实测误报）。
>    现在按去重后的不同画面数算持续性，并且每帧带时间戳，报告给「x.x~y.y 秒」。
> 7. **自进化加了开发集闸门**：候选版本必须在开发集上不劣于当前版本才允许晋升，
>    `promote` 要求 `--approved-by`，`change_log` 里 v0.4 那种「待确认却已生效」不会再发生。
> 8. **让「自主工具调用」不再是空话**：正式实验里模型一次工具都没申请过（85 = 43 + 2×21 次调用
>    可以反推出来）。现在结论可疑时会追加一次显式工具决策（空结论也算可疑，代价是正常画面多一次模型调用），工具申请建议带 `reason`，缺失记为「未说明」；
>    复核 Agent 也改成看原图核验，而不是重读别人的文字。
> 9. **案例库虚增**：20 条纠错案例里有 12 条是「原始=纠正」的空转，早期把它们也写进了案例库。
>    现在不再生成，`analyze_cases` 单列 `empty_spin_cases`，界面只显示有实质信息的条数。
> 10. **模拟模式下消融对照被废掉**：`--no-agent-tools` 一个风险都报不出，因为模拟模型只会照着
>    工具清单申请工具。现在只在提示词里真有工具清单时才模拟申请。
>
> 此外还补了：macro F1 的 **bootstrap 95% 区间**（`comparison.md` 新增一列）、
> 每组实验的 `run_manifest.json`（git 版本/模型/策略/样本清单）、
> 演示前自检 `scripts/preflight_check.py`、可复现性测试（同输入两次结论必须一致）。
>
> **重要**：本轮没有可用的模型 API Key，所以 `reports/experiments/` 里的三组数字**没有重跑**，
> 它们对应的是改动前的代码。另外新增了一个示意性的「风险推演沙盘」（`docs/风险推演说明.md`），
> 明确标注为 2D 运动学演示、非 Blender、非物理仿真、不参与风险判定。改动清单与未验证项见
> `docs/本次修订说明.md`。

---

## 一、5 分钟跑起来

### 1. 克隆并初始化（一条命令）

```bash
git clone https://github.com/mztkj02/lab-safety-agent-v0.1.git
cd lab-safety-agent-v0.1

python scripts/bootstrap.py
```

`bootstrap.py` 会自动完成：检查 Python 版本 → 建 `.venv` → 装依赖 →
从 `.env.example` 复制出 `.env` → 跑全部单元测试 → 打印环境状态。

> **数据集已经随仓库提供**（35 张真实实验室照片 + 49 张合成样本 + 3 段演示视频，
> 加上 `data/web_labels_dev.csv` / `data/web_labels_test.csv` 人工标注），
> **不需要重新采集**。
>
> 但要如实说清「复现」到什么程度：数据集与标注可复现、代码与测试可复现、
> 同一输入两次跑出的结论可复现（`tests/test_reproducibility.py` 锁住了这一点）；
> **历史三组实验数字不能逐样本复算**——2026-10-23 那批逐样本报告没有入库，
> 仓库里只有聚合后的 `comparison.json`。要重跑出可复算的新数字，需要自备 API Key、
> 用同版本模型（模型版本变化本身也会让结果漂移）。

### 2. 填上你自己的 API Key

打开生成出来的 `.env`，填这一行：

```
SAFETY_LLM_API_KEY=你的Key
```

Key 申请地址（智谱，`glm-4v-flash` 永久免费）：
https://open.bigmodel.cn/usercenter/proj-mgmt/apikeys

> **每人用自己的 Key**。免费模型并发只有 1~2，多人共用一个会互相 429。
> `.env` 已在 `.gitignore` 里，不会被提交。
> 不填 Key 也能跑，系统会降级为模拟模式，结论全部标记 `simulated`。

### 3. 验证

```bash
# Windows（PowerShell / CMD）
.venv\Scripts\python.exe src\main.py status

# macOS / Linux
.venv/bin/python src/main.py status
```

看到 `模型模式：api` 和 `API Key：已配置` 就成功了。

### 4. 分析一张图

```bash
.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_flammable_near_heat_01.jpg
```

报告会写到 `reports/synth_flammable_near_heat_01_report.md` 和 `.json`，
里面包含风险类别、等级、可见证据、处理建议、Agent 执行轨迹与冲突仲裁记录。

**不想花 API 额度**时加 `--mock`，用模拟数据跑通全流程：

```bash
.venv\Scripts\python.exe src\main.py analyze --input data\dev\ppe_example.jpg --mock
```

### 5. 打开可操作的 Web 界面

```bash
.venv\Scripts\python.exe src\main.py serve --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

Windows 下也可以直接用启动脚本（先跑 `check_env.py` 自检）：

```bat
start_gui.bat            :: 默认 8000；也可先 set SAFETY_GUI_PORT=8001
start_gui.bat 8001       :: 参数优先于 SAFETY_GUI_PORT
```

`start_gui.ps1 -Port 8001` 同样可用；PowerShell 执行策略受限时加
`powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001`。

界面里能上传图片/视频、看到三个 Agent 的执行过程和意见冲突、导出报告。

> 直接双击 `ui/index.html` 也能打开：检测不到后端时自动进入**离线演示模式**，
> 用内置示例展示完整界面流程（数据是示例数据，界面会明确标注）。

> **关于本地权重（r901）**：`models/` 下当前内置 `lab_items_yolo.pt`（90 类）、`heinsight_chemical.pt`、
> `chemeq25_yolo11n.pt`、`ppe_zoom_yolo26m.pt`（COCO yolo26m，PPE 头部裁剪默认权重）。`ppe_zoom` 默认仍
> **关闭**（`SAFETY_PPE_ZOOM=1` 或策略 `agents.perception.ppe_zoom=true` 才开）。
> 缺权重时 `/api/status`、`/api/ai_overview` 与页面顶部会明确提示「本地权重缺失，已跳过本地 YOLO（仅 VLM）」，
> 主流程仍走 VLM API + 规则/证据；需要本地离线检测时确认权重在 `models/` 且装了可选的 `ultralytics`。
> `weights/expert_router/...` 的 7 个专家权重不在库 —— 那是未启用的可选实验（要 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1`），默认不走。

### 常见问题

| 现象 | 原因与处理 |
| --- | --- |
| `ModuleNotFoundError: PIL` / `cv2` | 用了系统 Python。必须用 `.venv\Scripts\python.exe`，或先激活虚拟环境 |
| `401` / `403` | Key 错了或过期，去控制台重新生成 |
| 连续 `429` | 免费模型并发限制，脚本已带退避重试；把 `--sleep` 调大即可 |
| `git push` 连不上 | 本仓库固定走 `127.0.0.1:7897` 代理，需先启动 Clash Verge |

---

## 二、接入真实多模态模型

系统对接两类视觉模型接口，配置写在 `.env`（推荐）或环境变量中，**环境变量优先**：

- **OpenAI 兼容**（`/chat/completions`）：OpenAI、智谱、Kimi Code、CommandCode、DashScope、DeepSeek 及任意兼容服务；
- **Anthropic Messages**（`/v1/messages`，`x-api-key` + `anthropic-version`）：Claude 官方与 Anthropic 兼容代理。
  在 GUI「模型设置 → 服务商预设」选 **Anthropic Claude（Anthropic 兼容）**，或用 `SAFETY_LLM_PROVIDER=anthropic`。

> **完整接入说明（三种接法 / 本地接口 / Key 与隐私边界 / VLM 横评 / 常见问题）**：
> [`docs/MODEL_ACCESS_r873.md`](docs/MODEL_ACCESS_r873.md)。下面只给最短路径。

`.env` 示例（智谱，国内直连、模型免费）：

```ini
SAFETY_LLM_API_KEY=你的Key
SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4
SAFETY_LLM_MODEL=glm-4v-flash
SAFETY_LLM_IMAGE_FORMAT=base64
```

> **`SAFETY_LLM_IMAGE_FORMAT` 是关键开关**：智谱只接受裸 base64，不能带 `data:` 前缀；
> OpenAI / 通义等平台用 `data_uri`。填错会直接 400。
> Anthropic 协议固定用 base64 图片块，此项忽略。
> 详见 [`docs/MODEL_ACCESS_r873.md`](docs/MODEL_ACCESS_r873.md)（旧版：`docs/模型接入说明.md`）。

换平台只改这三行：`BASE_URL`、`MODEL`、`IMAGE_FORMAT`。

Anthropic 示例：

```ini
SAFETY_LLM_PROVIDER=anthropic
SAFETY_LLM_API_KEY=你的Key
SAFETY_LLM_BASE_URL=https://api.anthropic.com/v1
SAFETY_LLM_MODEL=claude-sonnet-4-5
```

本地免费接口（Ollama 等）见 `docs/MODEL_ACCESS_r873.md` 第 2 节：需先设
`SAFETY_ALLOW_PRIVATE_LLM=1` 才允许保存 `http://127.0.0.1:11434/v1` 这类地址。

```bash
# 单独验证模型是否通（不跑整个流水线，隔离排查配置问题）
.venv\Scripts\python.exe scripts\probe_llm.py data\synth\synth_ppe_missing_01.jpg
```

> 未配置 Key 时系统**自动降级为模拟模式**，并把所有结论标记为 `simulated`，
> 绝不会把模拟结果冒充真实识别结论。

## 三、命令一览

| 命令 | 作用 |
| --- | --- |
| `status` | 查看运行环境（是否已接入模型、视频支持、案例数、版本） |
| `analyze` | 分析图片或视频，输出 JSON + Markdown 报告 |
| `feedback` | 记录一次人工纠错，并生成策略草案 |
| `promote` | 把草案晋升为当前生效策略（会把新规则写入规则库） |
| `rollback` | 回退到历史策略版本 |
| `versions` | 列出所有策略版本 |
| `evaluate` | 按标注 CSV 计算精确率 / 召回率 / 误报 / 漏报 / 成本 |
| `serve` | 启动本地 Web 界面 |
| `annotate` | 人工登记一条试剂/物品（长期记忆，之后一直记得） |
| `inventory` | 查看试剂登记表与当前所有相容性提醒 |
| `compat` | 只查试剂相容性（不跑识别），可导出 Markdown |

**一分钟离线演示**（不需要 API Key、不需要摄像头，把要展示的链路全跑一遍，全部标注为模拟模式）：

```bash
python scripts/demo_tour.py
```

它依次跑：环境自检 → 单图三 Agent → 视频跨帧 → 试剂相容性 → 准实时监控 → 4 样本对比链路，
每步打印"这一步证明什么"，产物写到系统临时目录，不污染仓库。

演示/答辩前先跑一次自检（检查环境、标注与 `dataset_summary` 是否对得上、策略与规则库、
实验产物、演示素材，最后跑 pytest）：

```bash
python scripts/preflight_check.py          # 全量，含测试
python scripts/preflight_check.py --fast   # 跳过测试，几秒出结果
```

`analyze` 的消融开关（用于课程要求的“关闭一项关键功能进行对比”）：

```bash
python src/main.py analyze --input data/synth/synth_flammable_near_heat_01.jpg --no-review         # 关闭证据复核 Agent
python src/main.py analyze --input data/synth/synth_flammable_near_heat_01.jpg --no-rules          # 关闭规则检索
python src/main.py analyze --input data/synth/synth_flammable_near_heat_01.jpg --no-memory         # 关闭案例记忆
python src/main.py analyze --input data/synth/synth_flammable_near_heat_01.jpg --no-agent-tools    # 关闭 Agent 自主工具调用
python src/main.py analyze --input data/synth/synth_flammable_near_heat_01.jpg --mode baseline     # 基础对照系统（单模型直出）
```

## 四、系统架构

```text
图片 / 短视频
    │
    ├─ 视频抽帧（按时间轴均匀采样 4 帧）
    ▼
┌──────────────────────────────────────────────┐
│ 场景感知 Agent                                │
│  看图 → 描述场景 → 提出候选风险                │
│  ↕ 自主工具调用循环（最多 2 轮）               │
│    crop_region / detect_objects /            │
│    search_rules / search_cases               │
└──────────────────────────────────────────────┘
    ▼
┌──────────────────────────────────────────────┐
│ 风险分析 Agent                                │
│  候选风险 + 检索到的安全规则 + 历史纠错案例     │
│  → 风险等级 / 处理建议 / 置信度 / 依据         │
└──────────────────────────────────────────────┘
    ▼
┌──────────────────────────────────────────────┐
│ 证据复核 Agent（质疑者立场）                   │
│  对照原图核验：这条证据在图上真的看得见吗？     │
│  → confirmed / uncertain / rejected          │
│  → 与风险分析 Agent 的分歧检测与仲裁           │
└──────────────────────────────────────────────┘
    ▼
跨帧时间融合（每帧带秒数；按去重后的不同画面算持续性；合并重复预警）
    ▼
风险报告（JSON + Markdown）+ Web 界面展示
    ▼
人工纠错 → 案例记忆 → 策略进化 Agent 提案 → **开发集闸门** → 组员确认 → 新版本 → 复测 → 可回退
```

### 三个 Agent 的分工与输入输出

| Agent | 输入 | 输出 | 意见不一致时 |
| --- | --- | --- | --- |
| 场景感知 Agent | 图像（含裁剪后的局部图）、场景说明、策略提示词、工具清单 | 场景描述、候选风险（含证据与位置）、工具调用申请 | — |
| 风险分析 Agent | 候选风险、检索到的规则、历史纠错案例 | 风险等级、处理建议、置信度、判定依据（规则 id / 案例 id） | 无规则支持时强制给 `uncertain`，不硬编常识 |
| 证据复核 Agent | 风险分析的结论、证据、置信度、**原图** | `confirmed` / `uncertain` / `rejected` + 理由 | 记录分歧、给出仲裁结论，高风险分歧标记为「需人工优先复核」 |

### 意见冲突的处理方式

复核 Agent 是**质疑者**，不附和。当两个 Agent 结论不一致时：

1. 在风险条目上记录 `disagreement`（谁说了什么）与 `review_verdict`；
2. 按保守原则仲裁：复核判 `rejected` → 记为误报并交人工确认；复核判 `uncertain` → 降级为不确定；
3. 若原本是 `high` 却被降级，或直接判误报，则额外标记 `needs_human_review`，进入人工优先复核队列；
4. 报告里单列「Agent 意见冲突与仲裁」表格，可追溯每一处分歧。

### Agent 自主工具调用

工具清单会作为提示词的一部分交给感知 Agent，由 Agent 自己决定要不要调、调哪个：

| 工具 | 用途 |
| --- | --- |
| `crop_region` | 把可疑区域裁剪放大后重新判断（裁剪图会作为新图像回灌给模型） |
| `detect_objects` | 目标检测（需要 `ultralytics`，未安装时该工具返回不可用，不影响其他功能） |
| `search_rules` | 检索安全规则，确认判定依据 |
| `search_cases` | 检索历史纠错案例，参考人工先例 |

每轮工具执行结果会作为观察回灌给 Agent，最多 2 轮，全部调用写入 `reports/tool_calls.jsonl`。
每次申请必须带 `reason`（为什么需要这个工具），理由会原样写进报告——答辩时最常被问的就是这一条。

> **实测记录（不要跳过这段）**：2026-10-23 那次正式实验里，模型调用数是 43 个样本 85 次
> （恰好等于 43 + 2×21），也就是**一次工具申请都没有发生**。早前的「平均工具调用 1.0」
> 是把 `llm.analyze_image` 也记进了工具日志造成的假象。
> 现在的处理：
> 1. `tool_calls` 只数 `agent_tool.*`，LLM 调用不再冒充工具调用；
> 2. 结论可疑（置信度 < 0.55、证据短于 12 字，**或一条风险都没报出来**）且模型没申请工具时，会追加**一次显式工具决策**
>    （把工具清单重新摆给模型，由它决定「补工具」还是「就这样定稿」）；
> 3. 复核 Agent 改成看原图核验，而不是重读别人的文字。
> 这三处改动尚未在真实 API 上重跑（本轮没有 API Key），所以报告里的三组数字仍是旧代码的结果。

## 五、视频的时间维度分析

课程要求“视频分析应结合多个时间点的信息”。本系统按时间轴均匀抽帧后逐帧分析，
再做**跨帧时间融合**：

- 每帧记录它在视频里的**秒数**，报告直接给时间段（如 `1.5~10.5 秒`），不再只说“第几帧”；
- 记录同一风险出现在哪些帧、以及**去重后**在多少个不同画面中出现（`persistence`）；
- 视频里同一张图被重复拼接时，不能当成“风险持续存在”——早前按帧数占比算，
  出现过置信度被加成到 1.0 的误报，现在按去重后的不同画面数计算并在报告里注明；
- 只在极少数帧一闪而过 → 判定可能是瞬时误检，降置信度并降级为 `uncertain`；
- 在多数不同画面中持续出现 → 证据更强，升置信度；
- 同类风险跨帧合并为一条，避免重复预警。

**还想要「边跑边看」**：`scripts/stream_monitor.py` 是准实时旁路原型——按 `--interval` 定时取帧、
与上次分析的画面比灰度差去重、同一风险在 ≥2 个不同画面出现才升级为事件，输出
`events.jsonl` 与 `stream_summary.json`。它**不是**流式推理：真实延迟 = 取样间隔 + 单帧分析耗时
（模型侧约 12 秒/帧），两帧之间发生的事不会进入模型。详见 [`docs/实时监控说明.md`](docs/实时监控说明.md)。

报告里会显示类似
`第 1~4 帧（1.5~10.5 秒）；去重后出现在 4/4 个不同画面中` 的时间维度说明。

## 六、试剂长期记忆与相容性告警

对应老师的两条要求：「认不出的液体/试剂人工标注后要一直记得」「不同试剂混放的后果要给警告」。

```bash
# 登记一次，之后每次分析都会带上（同名更新，不重复添加）
python src/main.py annotate --name 丙酮 --hazard flammable --storage 试剂柜A-1     --aliases acetone --note "闪点-20℃" --by 张三

# 看登记表 + 相容性提醒；或只查相容性并导出
python src/main.py inventory
python src/main.py compat --out-md reports/compat.md
```

界面里也有「试剂登记表」页签：填表登记、右侧实时看相容性提醒，不用敲命令。

- **按名字记，不按位置记**：位置会变（收进柜子、搬到通风橱），名字不会；允许别名。
  登记表会注入感知提示词，模型用登记过的名字称呼物品，危险类型因此能挂到具体试剂上。
- **两层相容性规则**（`configs/reagent_compatibility.json`）：类别对（易燃+氧化剂、酸+剧毒、
  酸+遇水反应…）与具体物质对（硝酸+乙醇、高锰酸钾+甘油、氰化物+酸…）；同柜混存会升级提醒。
- **报告与界面都能看到**：识别结果页新增「试剂登记表与相容性提醒」一块，
  `scope: scene` 是画面里同时出现的组合，`scope: cabinet` 是登记表级提醒。

边界：相容性表是人工整理的示意性规则，参考通用分类原则，**不是 SDS，不能替代专业评估**；
只能回答「这两类混放危险」，答不了反应速率与爆炸极限。详见
[`docs/试剂登记与相容性说明.md`](docs/试剂登记与相容性说明.md)。

## 六·五、轻量训练与 Agent 无关知识库

老师提的是「训练图像识别/物品标注」和「训练结果做成所有 Agent 都能读的库，换更强的 Agent 不用重训」。
这两件事分开说，先给结论：

**能训练什么**：早期标注图只有 84 张，训练不出可用的检测网络，因此当时训练的是**特征 + 多项逻辑回归的轻量视觉先验**
（1088 维：灰度 + 颜色直方图 + 边缘密度），并如实报告它有多弱：

| 指标 | 数值 |
| --- | --- |
| 训练集（dev 41 张）准确率 | 1.000（过拟合） |
| 测试集（43 张）准确率 / macro F1 | **0.395 / 0.218** |
| 多数类（全猜 normal）基线 | **0.581** |
| 能否单独判定 | **否**（打不过基线） |

它**不替代**多模态模型，只作为「像哪类风险 + 历史最相似标注」的检索信号，
由 Agent 通过 `search_kb()` 工具主动调用（调用日志与理由同其他工具一样落盘）。

**真正能带走的是库**：`knowledge/lab_kb.sqlite` 与等价的 `knowledge/lab_kb.json`，
一份 Agent 无关的快照：

| 表 / 键 | 内容 |
| --- | --- |
| `meta` | schema 版本、构建时间、各来源 sha256 |
| `labels` | 84 条标注（样本、划分、类型、证据、路径、合成/实拍） |
| `inventory` | 试剂/物品登记（别名、危害、存放、风险映射） |
| `compat_pairs` | 相容性规则（类别对 + 具体物质对） |
| `risk_rules` | 安全规则库 |
| `vision_model` | 特征规格、权重、偏置、类别、指标、能否单独使用 |
| `class_stats` | 每类支持数、dev/test 与来源构成 |

换 Agent 时：新模型按 `feature_spec` 复算特征就能用现成权重，也能直接读标注做少样本检索，
**不需要重新训练**；`meta.schema_version`（当前 1.0）变了才需要改解析代码。

```bash
python scripts/train_vision_kb.py     # 训练轻量先验（CPU，几十毫秒）+ 写出指标
python src/main.py kb --build         # 把标注/登记/规则/先验打包成知识库
python src/main.py kb                 # 看知识库概况（含先验的真实指标）
```

界面里「识别结果」页的 Agent 执行过程会显示 `search_kb` 的申请理由与返回摘要。

边界（答辩要主动讲）：这不是深度网络训练；84 张图任何指标只在这个固定划分下成立；
没有边界框标注，物品标签目前由人工登记表承担；知识库是快照，源文件改了要重新 `--build`。
详见 [`docs/知识库与轻量训练说明.md`](docs/知识库与轻量训练说明.md)。

## 七、自进化是怎么做的

课程要求“由 Agent 提出提示词、规则或案例记忆的修改方案，经组员确认后更新系统”。

```bash
# 1. 记录一次人工纠错
python src/main.py feedback \
  --report reports/sessions/xxx/xxx_report.json \
  --original-risk-type ppe_missing \
  --correct-risk-type food_or_drink \
  --correct-severity low \
  --note "画面中是水杯放在实验台边缘，不是未佩戴护目镜。"

# 2. 系统会：写入案例 → 聚合误判模式 → 策略进化 Agent 提案 → 生成 v0.x 草案
#    （脚本跑实验时还会先过一道「开发集闸门」，见下）
# 3. 组员确认后晋升（--approved-by 会写进 change_log，证明是谁确认的）
python src/main.py promote --version v0.5 --approved-by 张三

# 效果不好就回退：配置 + 规则库一起回到该版本（versions/rules_v0.4.json 快照）
python src/main.py rollback --version v0.4
```

### 开发集闸门：候选版本不提升不许晋升

早前的脚本是「生成草案 → 直接晋升」，结果 v0.4 把多 Agent 组的 macro F1
从 0.500 拉到 0.397、误报率从 0.140 涨到 0.419，系统自己完全不知道。
现在 `--auto-evolve` 每轮都会：

1. 用当前策略在开发集上跑一遍，记下 `before` 指标；
2. 生成候选版本后，**用候选策略在开发集上再跑一遍**，得到 `after`；
3. `after.F1 - before.F1 >= --gate-margin` 才允许晋升，否则记 `rejected_by_dev_gate`，
   当前策略保持不变（候选版本文件保留，方便复盘）。

```bash
# 默认门槛 0：允许持平、不许变差；要求必须提升就传 0.01
python scripts/run_experiment.py --groups evolved --auto-evolve --rounds 2 \
    --gate-margin 0.01 --reviewer 张三
# 关闭闸门（不推荐，仅用于复现旧行为）
python scripts/run_experiment.py --groups evolved --auto-evolve --no-gate
```

闸门结果会写进 `change_log[].dev_metrics`：前后 F1、delta、是否通过、确认人、时间。

进化方案有三种载体：

- **易混淆说明**（`risk_type_notes`）：把「A 被误判为 B」沉淀成显式约束，注入感知提示词；
- **提示词补丁**（`prompt_patch`）：追加具体可执行的感知要求（每轮替换而非累加，避免无限膨胀）；
- **新增规则**（`proposed_rules`）：晋升时真正写入 `rules/lab_safety_rules.json`。

每次版本变更都会在 `change_log` 中记录：改了什么、为什么改、依据哪些纠错案例。
**只有具体的策略更新才算完成自进化**——单纯让模型“重新思考”在本系统中不算。

## 八、实验与评测

一键跑通课程要求的三组对比（**当前正式数据集**，84 个样本）：

```bash
python scripts/run_experiment.py \
  --labels data/web_labels_test.csv \
  --dev-labels data/web_labels_dev.csv \
  --groups base,multi,evolved --auto-evolve --rounds 2
```

数据集的构成、来源与局限见 [docs/数据说明.md](docs/数据说明.md)，
一句话版本：**35 张真实图库照片 + 49 张文生图合成样本**，
因为公开图库里根本不存在「违规现场」照片。

历史占位数据（仅用于跑通链路）：

```bash
python scripts/make_demo_dataset.py --count 80 --video
python scripts/run_experiment.py --labels data/web_labels_test.csv --groups base,multi

# 低误报模式：同一组跑 3 次、按风险类型一致投票（误报 20.9%→7.0%，耗时 ×3）
python scripts/run_experiment.py --labels data/web_labels_test.csv --groups multi --ensemble 3
```

输出：`reports/experiments/comparison.md`（含精确率、召回率、误报漏报、处理时间、调用成本）
和 `comparison.json`。

> ⚠️ **模拟模式下的对比表不能当实验结果提交**。模拟数据是按文件名驱动的，
> 三组指标会趋于一致，脚本会在表头自动加上警示。接入真实 API 后重跑才是有效数据。

单独评测：

```bash
python src/main.py evaluate --labels data/web_labels_test.csv \
  --reports reports/experiments/base reports/experiments/multi reports/experiments/evolved \
  --names 基础系统 多Agent版 两轮自进化版 \
  --out-md reports/eval.md --out-json reports/eval.json
```

## 九、风险推演（示意性数字沙盘，加分项）

课程的高阶挑战是「结合 Blender 与 Seedance 推演未来 5~10 秒风险并做反事实对照」。
本项目**没有做 Blender/Seedance**，而是做了一个轻量、可复现、可审计的替代：

```bash
# 从一份真实识别报告生成推演（内置映射表把 location 文本落到 8 个预设格位）
.venv/Scripts/python.exe scripts/run_twin_demo.py --report reports/ppe_example_report.json

# 不读报告，直接用内置示意场景演示
.venv/Scripts/python.exe scripts/run_twin_demo.py --demo --out reports/twin/demo_lab
```

输出：`twin.gif`（俯视动画）、`contact_sheet.png`（四种结局对照）、`twin.json`
（含 `schematic: true`、`physics: "kinematic_2d"`、`not_blender: true`、
`not_seedance: true`、`real_footage: false` 与映射明细）。

它会推演「不干预 / 减速 / 绕行 / 隔离栏」四种情景下是否进入危险距离、几秒触发、
最小距离多少。**必须明确的边界**：

- 2D 俯视、恒定速度运动学，**不是物理引擎**，没有燃烧/扩散/碰撞动力学；
- 危险半径、视距、反应时间都是**人工设定的示意值**，没有测量依据；
- 位置来自识别结果 `location` 文本的关键字映射，只有「几个工位」级精度，**不是像素坐标**；
- 推演视频用于向观众解释「哪里危险、为什么危险」，**不能作为预测正确的证据**。

详见 [`docs/风险推演说明.md`](docs/风险推演说明.md)。

Web 界面也能直接看：分析完一张图后，在「报告导出」页点 **生成风险推演（示意）**，
会在页面里渲染四情景对照图与结论表，并给出动画链接（`POST /api/twin`）。

## 十、目录结构

```text
├── src/                    核心代码
│   ├── main.py             命令行入口
│   ├── pipeline.py         主流程：预处理 → 三 Agent → 时间融合 → 报告
│   ├── agents.py           三个协作 Agent + 基础对照系统
│   ├── toolkit.py          工具注册表（Agent 自主工具调用的载体）
│   ├── tools.py            规则检索 / 案例记忆 / 工具日志 / 视频抽帧 / 局部裁剪
│   ├── llm.py              模型客户端（真实 API + 模拟模式）
│   ├── self_evolution.py   案例记录 / 聚合 / 策略进化 Agent / 版本管理
│   ├── evaluate.py         多标签评测与多组对比
│   ├── experience_dataset.py  把纠错经验导出成模型无关数据集（经验包/SFT/纠错/留出题）
│   ├── experience_eval.py     跨模型评测：零样本 vs 经验包，含 McNemar 与 bootstrap CI
│   ├── experience_ablation.py 经验阶梯消融：8 种切法，定位增益来自哪一节
│   ├── external_agreement.py  无金标准时测跨模型一致性（Fleiss' κ）
│   ├── twin.py             风险推演（2D 俯视运动学沙盘，示意性、非物理仿真）
│   ├── lab_memory.py       试剂/物品登记表（人工标注，长期记忆）
│   ├── reagent_rules.py    试剂相容性检查（类别对 + 具体物质对）
│   └── models.py           数据结构
├── app/server.py           Web 服务（上传→分析→纠错→版本→报告）
├── ui/index.html           可操作界面（连后端时自动离线演示）
├── dataset/                模型无关数据集（经验包 / SFT 样本 / 纠错记录 / 留出测试题）
├── knowledge/              Agent 无关知识库快照（lab_kb.json / .sqlite）
├── configs/                策略版本（strategy_current.json 为当前生效）
├── versions/               历史策略版本
├── rules/                  安全规则库（每条带权威来源）
├── memory/cases.json       人工纠错案例库
├── data/                   数据集与标注（详见 docs/数据说明.md）
├── reports/                分析报告 + 实验记录（experiments/ 下为各组对比结果）
├── scripts/                数据集生成 / 对比实验 / 统计功效分析 / 重置
├── tests/                  单元测试（python -m pytest tests -q）
└── docs/                   方案、执行清单、数据说明、经验阶梯实验报告、交接文档
```

## 十一、测试与重置

```bash
python -m pytest tests -q                   # 运行测试（当前全量：4,397 passed / 2 skipped）

python scripts/reset_demo_state.py          # 预演：看看会清掉什么
python scripts/reset_demo_state.py --yes    # 确认：清掉占位数据产生的版本与案例
```

跑完占位数据集的演示后建议执行一次重置，避免把模拟数据当成真实实验记录。

## 十二、重要提醒

- **不得制造危险情境采集数据**；数据须获得授权并保护隐私。
- 安全规则已注明来源，但具体条款请以学校现行实验室安全手册与标准最新版本为准。
- 系统用于教学与辅助分析，**结果必须人工复核**。
- **“未识别到风险”不等于“场景安全”**。
- 模拟模式的输出不构成任何真实识别结论。
- **许可**：本仓库未授予开源许可，仅内部使用，详见 `LICENSE`；第三方依赖、预训练权重、数据集与图片仍受各自许可证约束。

> ## main 分支合并内容：本地 ONNX 视觉子模块
>
> 从 main 合入 `vision/` 子模块，提供不依赖 torch 的本地检测与中文 OCR：
> - `detect_objects`：优先实验室 YOLO，其次 ONNX YOLOv8n，最后 ultralytics 回退
> - `read_text`：RapidOCR 中文/英文标牌、标签、设备型号识别
> - 工具注册表已合并 `read_text`，并保留本项目的对象缓存、规则缓存和裁剪标签净化
> - 使用方式见 `vision/README.md`
