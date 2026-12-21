# 软件使用说明（r855，2026-12-21）

> 面向第一次拿到这个仓库的人，约 5 分钟读完。实验记录、失败案例、数据卡在 `docs/` 与 `reports/`。
> **先看结论**：本项目是课程/教学原型，**整体 NO-GO**；硬线 1（独立检测 mAP@50 ≥ 90%）远未达到。
> 下文所有精度数字都是内部实测/探索性结果，**不是验收结论**；任何输出都须人工复核，未识别到风险 ≠ 安全。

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
  ⚠ `check_env.py` 只看 `configs/llm_config.json`、**不读 `.env`**，会误报"API Key 为空"；以 `status` 为准（见 §10）。

### 2.2 启动 GUI（默认端口 8000）

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\start_gui.bat                                          # 或 start_gui.sh（bash）
.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

- 端口被占就换 `--port 8001`（`start_gui.bat` 里写死了 8000，需改脚本或直接用上面第二条命令）。
- 只打开 `ui/index.html` 也能看界面，但那是**离线演示模式**，不能分析、不能写回复核。
- 状态与配置：`GET /api/status`；模型配置在 `.env`（模板 `.env.example`）或 GUI「模型设置」。

### 2.3 配模型（任选其一，都走 OpenAI 兼容 /v1 接口）

1. **`.env` / 环境变量（推荐，环境变量优先）**：`SAFETY_LLM_API_KEY`、`SAFETY_LLM_BASE_URL`、
   `SAFETY_LLM_MODEL`、`SAFETY_LLM_IMAGE_FORMAT`（`data_uri` 或 `base64`，智谱用 `base64`）、`SAFETY_LLM_TIMEOUT`。
   当前本机 `.env` 指向智谱 `glm-4v-flash`；实测 `status` = `api` 模式。
2. **GUI「模型设置」**：选服务商预设（OpenAI / 智谱 / Kimi / CommandCode / 自定义）→ 填 base_url、模型名、
   Key、图片格式 →「测试连接」→「保存设置」。默认**环境变量优先**；要页面配置接管，勾选「允许此页配置覆盖环境变量」。
   Key 只存本机 `configs/llm_config.json`（已 gitignore），页面不回显。
3. 临时强制模拟：命令行加 `--mock`；不带 Key 自动降级 mock。

### 2.4 命令行最小用法

```powershell
.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_flammable_near_heat_01.jpg
.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_flammable_near_heat_01.jpg --mock
.venv\Scripts\python.exe src\main.py status | versions | inventory | compat | kb | evaluate ...
```

报告写到 `reports/`（JSON + Markdown）；`--mode baseline` 或 `--no-review/--no-rules/--no-memory` 可做消融。
**准实时监控**（旁路原型，非流式推理）：`scripts/stream_monitor.py --source <摄像头0|视频|帧目录> --interval 1.0 --mock --out <目录>`，
说明见 `docs/实时监控说明.md`。

## 3. GUI 九个页面（左侧导航，单页 `ui/index.html`）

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
  并预览 `auto / local_only / api_only` 路由候选顺序。**不调用推理、不烧额度；发现结果只展示，不自动注册或路由。**
- 健康 ≠ 实测通过；页面会显示 `ok / needs_key / unreachable / missing_weights` 等状态。方案见 `reports/fusion/MODEL_GATEWAY_PLAN_r817.md`。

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
   `configs/fusion_sources.json`、`configs/model_registry.json` 目前**未纳入 git**（见 §10），新克隆需从本机拷贝。

## 6. 复核与回滚

- **复核**：事件复核页选待复核事件 → 填复核人 → 确认/驳回/改类型（或记录现场处置）→ 保存。
  r841 起复核成功会自动写纠错案例 + 生成策略草案（`pending_human_confirmation`），并写入 hash 证据账本。
  原始报告保留；复核人、时间、说明、动作都可追溯。
- **晋升/回滚**：策略版本页点「晋升为当前策略」或「回滚到此版本」→ 弹窗输入确认人。
  回滚会把**策略配置 + 规则库快照**一起退回；对尚未生效的反馈草案，回滚等价于撤回（case 标 withdrawn）。
  命令行等价：`src\main.py feedback ...` / `promote --version vX --approved-by 姓名` / `rollback --version vX --approved-by 姓名` / `versions`。
- **边界**：复核/回滚的审计链已过独立复核（r852）；EA-03/EA-04 已由 r855 修复，但仍有未关缺口（EA-05/06/07，见 §10）；
  不要把它当"全链路审计已验收"。

## 7. 测试怎么跑

```powershell
.venv\Scripts\python.exe -m pytest -q tests/                     # 全量，约 40 秒
.venv\Scripts\python.exe -m pytest -q tests/test_gui.py tests/test_server_api.py
.venv\Scripts\python.exe -m pytest -q tests/test_prelabel_guard.py -x --tb=long
```

- **最终全量**（2026-12-21 11:45，r855 GUI 改动落地后，HEAD `96b4c6a` + 未提交工作树）：
  **2618 passed, 1 failed, 2 skipped, 2 xfailed**，42.07s。唯一失败 `tests/test_prelabel_guard.py::test_prelabel_guard_self_test`
  （既有回归，详见 `reports/fusion/qa_r855_fulltest.md`）；2 skipped = Windows 无 symlink 权限（WinError 1314）；
  2 xfailed = `test_combined_expert_audit.py` 的 2 个已登记缺口。
- 对照：11:27（GUI 改动前）为 2601 passed / 1 failed / 2 skipped / 3 xfailed（37.56s）；r855 新增 `tests/test_gui_controls_r855.py`
  16 项，G3 strict xfail 转通过，故 xfailed 3→2。中间两次全量出现过时序 flake（见 QA），单跑/复跑均通过。
- 证据审计专项（在 `reports/.../evidence_audit/`，不在 `tests/`，需单独跑）：
  `test_evidence_gap_r831.py` + `test_evidence_gap_r852.py` → **20 passed, 3 xfailed**（EA-05/06/07）。
- 少数测试会创建临时文件/改写 `reports/`；`SAFETY_TOOL_LOG` 已由 conftest 重定向到临时目录。

## 8. 目录结构（只列会碰到的）

```text
src/            核心：main.py 入口、pipeline.py、risk_rules.py、agents.py、llm.py；
                model_gateway.py / bbox_fusion.py / human_review_loop.py / self_evolution.py / shadow_evidence_store.py
app/server.py   Flask 服务（页面、/api/analyze、复核、promote/rollback、融合与网关 API）
ui/index.html   单页前端（九个页面都在这里）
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
| 1. 独立检测 mAP@50 ≥ 90% | pilot15 in-sample **.8451**（含 Kimi，同 pilot 选权重）；56 张 in-sample **.4674**、剔坏 GT 后 52 张 .6954；fresh60 仅 DS↔Kimi 互证 .4434/.4339（无 gold）；全 6 源 oracle 覆盖（IoU≥.5）天花板仅 **74.3%** | **未达**，最大缺口 |
| 2. 端到端风险漏报 <10% | r785 **回溯** union+zoom 保守漏报 **2/31=6.45%**（auto 10/10 TP、人审 32、none 29）；但与设计同源、非独立；fresh60 无 gold（union 阳性 29/60，仅描述） | 未独立验证 |
| 3. 监控流 ≥1 FPS | v3.1 真实 1FPS paced：90 帧 w24 in-stream **1.000 FPS**、p95 **14.86s**、max 27.1s、**含尾 0.817 FPS**；60 帧 w32 1.041 FPS；2 并发 0.985 | 无余量、长尾大，未 claim 达标 |
| 4. 证据链可追溯/可回滚 | 防抖、ledger/hash 链、运行时与持久层回滚、复核闭环（r841）经审计 PASS；EA-03 回滚列表断链、EA-04 当前版文案 r855 已修 | 部分：EA-05/06/07 仍未关 |

- 性能/吞吐为单 key 单时段实测；成本约 $1.55–1.59/h @1FPS（peak 档）。
- **不得写"90% 达标"**；pilot15 的 .8451 属 in-sample 探索性，不能当独立验收。`fresh60` 已被使用过，**不再是 blind/未触碰**。
- 数据边界：56 张为 AI 预标框、未经用户确认的 GT；`fresh60` 无 gold；15 张图许可待确认。详见 `resident_optimizer/data_license/STATUS.md`。

## 10. 已知缺口（r855 时点，最值得先补）

1. **硬线 1 与干净独立 GT**：无用户确认的独立测试集；56 张上限 74.3%，不先提定位精度/换更准源，加投票无用。
2. **取证/回滚遗留缺口**：EA-03（带后缀版本的 GUI 回滚列表断链，`fix_ea03_r855.md`）与 EA-04（当前版回滚文案）
   已由 r855 修复；EA-05/06/07（证据删除漏检、伪造豁免、回滚非原子）仍由 r852 审计标出，修前不应宣称闭环完整。
3. **`test_prelabel_guard_self_test` 失败**：训练门禁 `gate_training_data()` 依赖硬编码
   `D:\XHHinfo\datasets\lab-yolo\unified_v4_clean_strict_v2`（本机已不存在），而 self-test fixture 的 strict 目录
   在临时路径 → gate 报 `cannot build holdout index`（真实训练因此全部被 fail-closed 拒绝）。既有问题，非本轮回归；
   根因与修法见 `qa_r855_fulltest.md`。`prelabel_guard.DEFAULT_STRICT_V2_ROOT` 可配环境变量是最小修。
4. **软件细节**：缺 `start_gui.ps1`；`check_env.py` 不读 `.env` 且 WARN 不计数（与 `status=api` 矛盾）；
   `configs/fusion_sources.json`、`configs/model_registry.json` 未入库；无仓库级 `LICENSE`；
   多处脚本/权重写死 `D:\XHHinfo\...`，换机即断；大量 `reports/`/`data/` 未提交或未 ignore。
5. **未接线/未实测**：网关/路由 fallback 尚未全接主流程；G3 设置保存的视觉模型进融合、G5 在线调权重已在 r855 落地
   （`tests/test_gui_controls_r855.py` 16 项通过；以页面为准）；长时真实摄像头、多并发、真实 RTSP 未测；fresh60 无 GT。
6. **仓库状态**：`git status` 1047 项（368 modified / 677 untracked / 2 deleted；`-uall` 25,010 项），大量是本次迭代未提交；
   建议按 `qa_r855_fulltest.md` 的清单分批提交（先源码/测试/配置，再选证据，临时目录与权重不要提交）。

> 相关：`reports/fusion/qa_r855_fulltest.md`（测试与失败排查）、`reports/fusion/COMPLETION_SCORE_r843.md`（成绩）、
> `reports/fusion/resident_optimizer/evidence_audit/EVIDENCE_AUDIT_r852.md`、`reports/fusion/resident_optimizer/`、`docs/`（历史设计）、
> `reports/fusion/MODEL_GATEWAY_PLAN_r817.md`、`README.md`（旧版开发记录，部分已过时）。
