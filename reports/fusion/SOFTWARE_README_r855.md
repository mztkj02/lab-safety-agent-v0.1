# 软件使用说明（r855，2026-12-21）

> 面向第一次拿到这个仓库的人，约 5 分钟读完。实验记录、失败案例、数据卡在 `docs/` 与 `reports/`。
> **先看结论**：本项目是课程/教学原型，**整体 NO-GO**；硬线 1（独立检测 mAP@50 ≥ 90%）远未达到。
> 下文所有精度数字都是内部实测/探索性结果，**不是验收结论**；任何输出都须人工复核，未识别到风险 ≠ 安全。
>
> **r895 口径注（2026-12-21 晚）**：对外 bbox 主口径是 **GT v2 .3984**（852 框，TP 446/852，in-sample 诊断，**非验收**）；旧 GT .4674 只作旧尺；+3px 在 GT v2 为 **.3032**，**不应启用**；oracle 6 方法 **66.08%**；风险 r785 回溯 2/31=6.45%（Wilson 95% 上限 20.7%，非验收）；吞吐 w24 in-stream 1.000 / 含尾 .817 / p95 14.86s；整体 **62% / NO-GO**。本文件是 **r855 时点**的说明，标注「历史记录」的旧数字仅作留档，冲突时以本注和最新 QA 报告为准（`reports/fusion/qa/DOCS_CONSISTENCY_r895.md`）。

## 1. 这是什么

输入**实验室图片或短视频** → 输出**风险类型、等级、可见证据、处理建议、不确定性**，并可人工复核、
纠错、晋升/回滚策略版本。当前主链路：

```
图片/视频 → 视觉感知(VLM + 检测/OCR) → 结构化 facts → 确定性安全规则 → 证据复核/仲裁
        → 风险结论 + 报告 → 事件复核 → 纠错/反馈 → 策略版本(闸门) → 晋升/回滚；另可做多路 bbox 融合
```

- 六类风险：`ppe_missing` 防护缺失、`reagent_management` 试剂管理、`flammable_near_heat` 热源旁易燃物、
  `food_or_drink` 实验区饮食、`spill_or_obstruction` 洒漏/阻塞、`normal` 正常。
- 未配 API Key 时自动进入 **mock 模拟模式**（结论标 `simulated`，只能演示流程，**不能当识别结果**）。
- 默认架构（r788 起）：VLM 产结构化 facts + 确定性规则判定 + 规则型调度/仲裁；不是"三个 LLM 互相聊天"。

## 2. 装与跑

### 2.1 环境

- 本机已有虚拟环境 `.venv`（Python 3.12.14），**一律用 `.venv\Scripts\python.exe`**，不要用系统 Python。
- 从零初始化：`python scripts/bootstrap.py`（建 venv → 装 `requirements.txt` → 复制 `.env` → 跑测试）。
  手工等价：`pip install -r requirements.txt`（流式/跟踪另装 `requirements-streaming.txt`）。
- 自检：`.venv\Scripts\python.exe scripts\check_env.py` 与 `.venv\Scripts\python.exe src\main.py status`。
  `check_env.py` 已会读 `.env` 并与 `status` 用同一套优先级（r873 起文档同步更正；旧版本"不读 `.env`"的问题已修）。

### 2.2 启动 GUI（默认端口 8000）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\start_gui.bat                                          # 或 start_gui.sh（bash）
.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

- 端口被占就换 `--port 8001`（**r855 时点**的 `start_gui.bat` 写死 8000；r875 起已改为转给 `start_gui.ps1` 自动挑端口，见 `docs/OPS_r875.md`）。
- 只打开 `ui/index.html` 也能看界面，但那是**离线演示模式**，不能分析、不能写回复核。
- 状态与配置：`GET /api/status`；模型配置在 `.env`（模板 `.env.example`）或 GUI「模型设置」。

### 2.3 配模型（任选其一；支持 OpenAI 兼容 与 Anthropic Messages 两种协议）

1. **`.env` / 环境变量（推荐，环境变量优先）**：`SAFETY_LLM_API_KEY`、`SAFETY_LLM_BASE_URL`、
   `SAFETY_LLM_MODEL`、`SAFETY_LLM_IMAGE_FORMAT`（`data_uri` 或 `base64`，智谱用 `base64`）、`SAFETY_LLM_TIMEOUT`；
   走 Anthropic Messages 协议时再加 `SAFETY_LLM_PROVIDER=anthropic`。
   当前本机 `.env` 指向智谱 `glm-4v-flash`；实测 `status` = `api` 模式。
2. **GUI「模型设置」**：选服务商预设（OpenAI / 智谱 / Kimi / CommandCode / **Anthropic Claude** / 自定义）→ 填 base_url、模型名、
   Key、图片格式 →「测试连接」→「保存设置」。默认**环境变量优先**；要页面配置接管，勾选「允许此页配置覆盖环境变量」。
   Key 只存本机 `configs/llm_config.json`（已 gitignore），页面不回显。
   「测试连接」按协议分支：OpenAI 兼容打 `{base_url}/chat/completions`（Bearer），
   Anthropic 打 `{base_url}/v1/messages`（`x-api-key` + `anthropic-version: 2023-06-01`）。
3. 临时强制模拟：命令行加 `--mock`；不带 Key 自动降级 mock。

> 完整可照做的接入说明（三种接法、本地 Ollama/LM Studio/vLLM/llama.cpp、Key 与隐私边界、VLM 横评、常见问题）：
> [`docs/MODEL_ACCESS_r873.md`](../../docs/MODEL_ACCESS_r873.md)。

### 2.4 命令行最小用法

```powershell
.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_flammable_near_heat_01.jpg
.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_flammable_near_heat_01.jpg --mock
.venv\Scripts\python.exe src\main.py status | versions | inventory | compat | kb | evaluate ...
```

报告写到 `reports/`（JSON + Markdown）；`--mode baseline` 或 `--no-review/--no-rules/--no-memory` 可做消融。
**准实时监控**（旁路原型，非流式推理）：`scripts/stream_monitor.py --source <摄像头0|视频|帧目录> --interval 1.0 --mock --out <目录>`，
说明见 `docs/实时监控说明.md`。

## 3. GUI 九个页面（**r855 时点**；r892 起为 12 个 tab，新增 监控流 / 分析记录 / 模型评测；单页 `ui/index.html`）

| 页面 | 能做什么 |
| --- | --- |
| 场景分析 | 上传图片/视频或选试用样例；高级设置（高危实验、传感器等）；运行分析；首屏「值班总览」显示待复核/告警 |
| 分析过程 | 逐帧/逐 Agent 过程、事实与规则命中、Agent 意见冲突/仲裁、传感器观测、视频跟踪、风险推演对照 |
| 分析报告 | 下载 Markdown / JSON（服务端原版报告）；「生成风险推演（示意）」 |
| 事件复核 | 待复核队列：看原因/证据 → 确认、驳回、改类型、记录现场处置；复核人必填；记录复核历史 |
| 试剂登记 | 登记/更新试剂与存放位置；显示与已登记试剂的相容性提醒 |
| 框选纠错 | 在原图/视频帧上框选，记录 YOLO 标签纠错（pending → 人工确认后才生效） |
| 纠错反馈 | 对风险类型/等级提交纠错 → 生成纠错案例与策略草案 |
| 策略版本 | 版本列表、闸门/审批人；「晋升为当前策略」「回滚到此版本」（均要求填写确认人） |
| 模型设置 | 模型接口/Key/图片格式、测试连接、覆盖环境变量；**识别准确率 / 融合来源**；**模型网关 / 本地模型发现** |

一次完整演示：场景分析跑图 → 分析过程看冲突 → 事件复核确认/驳回 → 纠错反馈产生草案 → 策略版本晋升/回滚。

## 4. 模型网关（「模型设置 → 模型网关 / 本地模型发现」）

- 读 `configs/model_registry.json`（每模型：`kind=api|local_weights|local_endpoint`、`capabilities`、
  `enabled`、`fusion_source`、`weight_for_fusion`、`apiKeyEnv` 只存环境变量名，不存 Key）。
- 只做**健康探测（仅 `GET /models`）与本地端点发现**（Ollama 11434 / LM Studio 1234 / vLLM 8000 / llama.cpp 8080），
  并预览 `auto / local_only` 两种策略的注册表候选顺序（r884 起另有 `dispatch` 块显示真实调度候选；`api_only` 政策并不存在）。**不调用推理、不烧额度；发现结果只展示，不自动注册或路由。**
- 健康 ≠ 实测通过；页面会显示 `ok / needs_key / unreachable / missing_weights` 等状态。方案见 `reports/fusion/MODEL_GATEWAY_PLAN_r817.md`。
- 本地端点要当**分析主力**，仍需按 [`docs/MODEL_ACCESS_r873.md`](../../docs/MODEL_ACCESS_r873.md) 第 2 节在「模型设置」填一次
  `base_url` / 模型 / Key（本地服务无 Key 也要填占位值），并先设 `SAFETY_ALLOW_PRIVATE_LLM=1` 才允许保存私网地址。

## 5. 多路融合与"加自己的模型"

**入口**：模型设置 →「识别准确率 / 融合来源」→「本地多路融合 / 我的模型」。展示各 bbox 来源、权重、
方法（`wbf`；`defaults`: iou_thr .46 / conf_thr .0 / max_det 300 / user_model_weight .3 / post_expand_px 0）、
`enabled` 状态与 pilot15 探索性参考值（不是验收）。当前 config 默认启用 4 路：`deepseek_vlm`、`owlv2`、`vlm_v3`、`kimi_vlm`。

**r855 起可在线调**（徽标「在线可调 · 仅改本地 config · 探索性 · 非验收」）：每个来源卡的「启用/停用」、权重输入 +「保存权重」；
底部「回滚上次改动」。写入 `configs/fusion_sources.json`（原子写），写前备份 `configs/fusion_sources.json.bak`
与 `configs/backups/`，所有改动记 `configs/fusion_sources_audit.jsonl`；已排除源（CTG2.0）不可改。
> 旧版只读界面仍可直接手工改 config（改完重启 serve）；两种方式等价。
> 实现与实测证据：`reports/fusion/resident_optimizer/flow_integration/gui_controls_r855.md`（真实 Edge CDP 走查 1440/390、3 次回滚）。

**三种"自己的模型"怎么加**：

1. **当主分析 VLM（最常用）**：GUI 模型设置填自定义 `base_url / model / API Key` → 测试连接 → 保存。
   r855 起「保存设置」会把当前视觉模型自动写入 `configs/fusion_sources.json:user_models`
   （`weight=0.30`、`tested=false` 未实测；与内置同源时默认 `enabled=false` 防重复计权）。
2. **当 bbox 融合新源**：在 `configs/fusion_sources.json → user_models[]` 加条目（`name`、`label`、`weight`、
   `enabled`、权重 `weights_paths` 或预测 `preds_path`）；或写 `configs/model_registry.json → models[]`
   （`enabled:true`、`fusion_source:true`、`capabilities` 含 `bbox`/`vision`、`weight_for_fusion`）。
   代码里可用 `src/model_gateway.py::add_user_model(...)` 注册。新源默认**未实测**，权重是相对权重（不要求和为 1）。
3. **本地模型/端点**：启动 Ollama 等后在网关里查看发现结果；当前不会自动入路由，需按 2 手工登记。
   `configs/fusion_sources.json`、`configs/model_registry.json` 均已入库（r895 核对 `git ls-files`），新克隆无需从本机拷贝。

## 6. 复核与回滚

- **复核**：事件复核页选待复核事件 → 填复核人 → 确认/驳回/改类型（或记录现场处置）→ 保存。
  r841 起复核成功会自动写纠错案例 + 生成策略草案（`pending_human_confirmation`），并写入 hash 证据账本。
  原始报告保留；复核人、时间、说明、动作都可追溯。
- **晋升/回滚**：策略版本页点「晋升为当前策略」或「回滚到此版本」→ 弹窗输入确认人。
  回滚会把**策略配置 + 规则库快照**一起退回；对尚未生效的反馈草案，回滚等价于撤回（case 标 withdrawn）。
  命令行等价：`src\main.py feedback ...` / `promote --version vX --approved-by 姓名` / `rollback --version vX --approved-by 姓名` / `versions`。
- **边界**：复核写入链（事件复核、撤销、ledger 镜像、自进化草案）经独立复核 PASS（r852），但**属有界复核**：复核结果不驱动告警、不自动入队/不重跑（r881），不是全链闭环；EA-03/EA-04 已由 r855 修复，EA-05/06/07 仍未关（见 §10），不要把它当"全链路审计已验收"。

## 7. 测试怎么跑

```powershell
.venv\Scripts\python.exe -m pytest -q tests/                     # 全量，约 40 秒
.venv\Scripts\python.exe -m pytest -q tests/test_gui.py tests/test_server_api.py
.venv\Scripts\python.exe -m pytest -q tests/test_prelabel_guard.py -x --tb=long
```

- **测试总数不写死**：本文件是 r855 时点记录，r895 没有复跑全量；测试集之后一直增加（r892 新增 14 passed，28 文件指定回归 683 passed / 2 skipped；r893 回归 287 passed / 2 skipped；两者都是子集，不是全量）。要做当前验收请看最新一轮全量日志。
- **r855 时点（历史记录）**：2026-12-21 11:45（r855 GUI 改动落地后，HEAD `96b4c6a` + 未提交工作树）为
  **2618 passed, 1 failed, 2 skipped, 2 xfailed**，42.07s。唯一失败 `tests/test_prelabel_guard.py::test_prelabel_guard_self_test`
  （既有回归，详见 `reports/fusion/qa_r855_fulltest.md`）；2 skipped = Windows 无 symlink 权限（WinError 1314）；
  2 xfailed = `test_combined_expert_audit.py` 的 2 个已登记缺口。
- **r861 已修 self-test**（历史记录，`reports/fusion/SMALL_GAPS_r861.md`、`small_gaps_r861_pytest_raw.txt`）：
  当时一次全量为 **2623 passed, 2 skipped, 2 xfailed**（12:38），`tests/test_prelabel_guard.py` 5 passed、`--self-test` OK。
  r892 之后总数又变了，**这两个数都只能当历史，不要当当前总数引用**。
- 对照（r855 历史）：11:27（GUI 改动前）为 2601 passed / 1 failed / 2 skipped / 3 xfailed（37.56s）；r855 新增 `tests/test_gui_controls_r855.py`
  16 项，G3 strict xfail 转通过，故 xfailed 3→2。中间两次全量出现过时序 flake（见 QA），单跑/复跑均通过。
- 证据审计专项（在 `reports/.../evidence_audit/`，不在 `tests/`，需单独跑）：
  r855 时 `test_evidence_gap_r831.py` + `test_evidence_gap_r852.py` → 20 passed, 3 xfailed（EA-05/06/07）；r900 evidence-audit 自跑 19 passed / 3 xfailed，新增 EA-08/09/10（见 `METRICS_WEAK_r894.md`）。**之后 EA-10 已修（verify 只读，`recover_tail=False`）、EA-08/09 未收口**；修复后同口径复跑未见落盘、待补（全量另 2 个旧 xfailed 是别的项，不能混为一谈；见 `RETRO_PROCESS_r896.md` §63）。
- 少数测试会创建临时文件/改写 `reports/`；`SAFETY_TOOL_LOG` 已由 conftest 重定向到临时目录。

## 8. 目录结构（只列会碰到的）

```text
src/            核心：main.py 入口、pipeline.py、risk_rules.py、agents.py、llm.py；
                model_gateway.py / bbox_fusion.py / human_review_loop.py / self_evolution.py / shadow_evidence_store.py
app/server.py   Flask 服务（页面、/api/analyze、复核、promote/rollback、融合与网关 API）
ui/index.html   单页前端（r855 时点九个页面；r892 起 12 个 tab）
configs/        当前策略 strategy_current.json、fusion_sources.json、model_registry.json、llm_config.example.json 等
config/ rules/  扩展风险规则/相容性等只读配置；knowledge/ 知识库；versions/ 历史策略与规则快照；memory/ 纠错案例
models/         本地权重（*.pt 已 gitignore）；data/ 数据与标注；dataset/ 模型无关经验数据集
scripts/        数据/评测/实验/运维脚本；tests/ 测试；docs/ 设计与实验文档
reports/        分析报告与实验证据（sessions/ 是运行产物，已 gitignore）
reports/fusion/ 本轮/近期结论：COMPLETION_SCORE_r843.md、qa_r855_fulltest.md、resident_optimizer/（含 evidence_audit/）
legacy/ vision/ plugins/ candidates/ weights/ tmp*/  历史/子模块/临时目录 —— 不要提交 tmp*、weights/
```

## 9. 当前真实成绩与边界（探索性，**非验收**；整体 NO-GO）

完成度自评 ≈ **62%**（`COMPLETION_SCORE_r843.md`，是进度不是通过率）。四条硬线：

| 硬线 | 当前最好证据 | 是否达标 |
| --- | --- | --- |
| 1. 独立检测 mAP@50 ≥ 90% | pilot15 in-sample **.8451**（含 Kimi，同 pilot 选权重）；**56 张对外主口径 = GT v2（852 框）.3984**（TP 446/852，preds 1424，AI 共识 GT、非 gold、in-sample 诊断、**非验收**）；旧 GT 439 的 .4674 只作**旧尺**（与 GT v2 不可比）；+3px 旧 .4852 → GT v2 **.3032**（−9.52pp，**不应启用**）；52 clean .6954 不变；fresh60 仅 DS↔Kimi 互证 .4434/.4339（无 gold）；oracle：旧 GT 8 源并集 74.26%（326/439，旧尺）/ GT v2 6 方法 **66.08%**（563/852，并集覆盖上限，不是 AP） | **未达**，最大缺口 |
| 2. 端到端风险漏报 <10% | r785 **回溯** union+zoom 保守漏报 **2/31=6.45%**（Wilson 95% CI 上限 **20.7%**；auto 10/10 TP、人审 32、none 29）；与设计同源、非独立、无独立 gold，**非验收**；fresh60 无 gold（union 阳性 29/60，仅描述） | 未独立验证 |
| 3. 监控流 ≥1 FPS | v3.1 真实 1FPS paced：90 帧 w24 in-stream **1.000 FPS**、p95 **14.86s**、max 27.10s、**含尾 0.817 FPS**；60 帧 w32 1.041 FPS（含尾 .875）；w8/w16 统一重算 in_stream 均 .980；r835 3 摄 gated 16w 1.207 VLM 次/s | 无余量、长尾大，未 claim 达标 |
| 4. 证据链可追溯/可回滚 | 防抖、ledger/hash 链、运行时与持久层回滚、复核写入链（r841；事件复核/撤销/ledger 镜像/草案）经审计 PASS——但**属有界复核**：复核结果不驱动告警、不自动入队/重跑，不是全链闭环（r881）；EA-03/EA-04 已由 r855 修复 | 部分：EA-05/06/07 仍未关；r900 又新增 EA-08/09/10，**EA-10 后已修（verify 只读），EA-08/09 仍未收口**（修复后同口径复跑未见落盘） |

- 性能/吞吐为单 key 单时段实测（非 SLA）；成本约 $1.55–1.59/h @1FPS（peak 档，r855 时点）。
- **不得写"90% 达标"**；pilot15 的 .8451 属 in-sample 探索性，不能当独立验收。`fresh60` 已被使用过，**不再是 blind/未触碰**。
- 数据边界：56 张主口径 GT v2 是 AI 共识重标（852 框，非 gold、非人工确认）；旧 GT 439 为 AI 预标；`fresh60` 无 gold；15 张图许可待确认。详见 `resident_optimizer/data_license/STATUS.md`。

## 10. 已知缺口（**r855 时点**；后续状态见 `DOCS_CONSISTENCY_r895.md` 与最新 QA）

> 以下 1–6 是 r855（12-21 中午前后）的缺口快照，**不是当前待办清单**。之后 r861 修了 self-test、r873/r875 补齐文档与工具、r881 指出主链边界、r884/r892/r893 已接线（细节见对应报告）。

1. **硬线 1 与干净独立 GT（r895 校订）**：无用户确认的独立测试集；r855 时写的「56 张上限 74.3%」是**旧 GT 8 源并集**口径（旧尺）。现行主口径：GT v2 852 框，6 方法 oracle 覆盖 **66.08%**（563/852，并集覆盖上限、不是 AP）；最佳融合 **.3984**（in-sample 诊断、非验收）；+3px 旧 .4852 已作废（GT v2 .3032，不应启用）。不先提定位精度/换更准源，加投票无用。
2. **取证/回滚遗留缺口**：EA-03 / EA-04 已由 r855 修复；EA-05/06/07（证据删除漏检、伪造豁免、回滚非原子）r855 时仍开；r900 又新增 EA-08/09/10（告警未进 hash 链、回滚不撤告警、verify 自动治好坏尾）strict xfail。**之后 EA-10 已修（verify 只读、`recover_tail=False`），EA-08/09 未收口；修复后同口径复跑未见落盘，待补**（全量另 2 个旧 xfailed 是别的项）。未宣称闭环完整（`resident_optimizer/evidence_audit/EVIDENCE_AUDIT_r900.md`、`RETRO_PROCESS_r896.md` §63）。
3. ~~**`test_prelabel_guard_self_test` 失败**~~ —— **r861 已修**（`tests/test_prelabel_guard.py` 5 passed、`--self-test` OK；`reports/fusion/SMALL_GAPS_r861.md`）。以下为 r855 历史记录：训练门禁 `gate_training_data()` 依赖硬编码
   `D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2`（本机已不存在），而 self-test fixture 的 strict 目录
   在临时路径 → gate 报 `cannot build holdout index`；根因与修法见 `qa_r855_fulltest.md`。
4. **软件细节（r855 历史记录，已按 r895 核对）**：r855 时称缺 `start_gui.ps1`、`configs/fusion_sources.json`/`configs/model_registry.json` 未入库、无 `LICENSE` —— **现均已 tracked**（`git ls-files` 可查），本项作废；`check_env.py` 已能读 `.env`（r873 起）。仍存在：多处脚本/权重写死 `D:\XHHinfo\...`；`reports/`/`data/` 大量未提交或未 ignore（未再统计）。
5. **未接线/未实测（r855 历史记录）**：当时网关/路由 fallback 未全接主流程；r884（`WIRING_MAINPATH_r884.md`）已接 dispatcher 主链与主链判官，r893 已接模型档案（profiles）；r892 已接视频 1FPS / 监控流 / 模型评测 UI。**仍未实测**：长时真实摄像头、真实 RTSP 现场、fresh60 无 GT；离线 bbox 融合 / v3.1 union+zoom 仍不属在线主链。
6. **仓库状态**：r855 时的 `git status` 数字（1047 项；`-uall` 25,010 项）**已过时，不再写死**；当前状态看 `git status`，提交记录见 `HANDOFF_r901.md`（收尾待第二次 commit）。

> 相关：`reports/fusion/qa_r855_fulltest.md`（测试与失败排查）、`reports/fusion/COMPLETION_SCORE_r843.md`（成绩）、
> `reports/fusion/resident_optimizer/evidence_audit/EVIDENCE_AUDIT_r852.md`、`reports/fusion/resident_optimizer/`、`docs/`（历史设计）、
> `reports/fusion/MODEL_GATEWAY_PLAN_r817.md`、`README.md`（旧版开发记录，部分已过时）。
