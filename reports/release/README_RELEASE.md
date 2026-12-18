# 实验室危险场景识别与自进化 Agent — 一周交付 Release

- Release ID：`week1-20261218`
- 打包时间：2026-12-18（Asia/Shanghai）
- 项目目录：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 源码分支：`1211noon-opt`
- 源码提交：`a08097a`
- 构建状态：**dirty working tree，不是冻结构建**；最终提交/差异哈希见 `release_manifest.json`。

> **发布裁决：NO-GO（整体安全验收不通过）。**
>
> blind_v1 真实盲测已冻结并只跑一次，结果为 **FAIL：19 张风险样本漏报 42.1%（8 FN）**。
> 本包只交付工程成果、可复现材料与未达标项的完整证据链，**不得宣称项目整体验收通过**。

## 1. 本包是什么

本目录是“一周交付”的发布视图与证据索引，不是新的代码分支，也不重复核心代码或大权重。

同目录的 `lab-safety-agent-week1-release-20261218.zip` 是本说明包的可传输归档，含发布文档、哈希清单、截图和自包含的 `plugins/dsh-team-chat/` 插件源码；核心项目代码与模型权重仍需从项目目录单独分发。

- 代码、配置、权重和数据仍在项目目录中。
- 本包集中提供：运行命令、依赖、模型权重 SHA256、验收摘要、证据链、回滚步骤、GUI 截图和聊天室插件说明。
- 本包没有打包 `.env`、`configs/llm_config.json`、API Key、浏览器凭据或团队聊天记录。
- 本包没有修改 `src/`、`tests/`、`configs/`、`models/` 或既有验收报告。

## 2. 一分钟结论

| 项目 | 结论 | 证据 |
|---|---|---|
| ChemEq25 25 类独立检测 | **PASS（仅检测器子目标）**：mAP@50 0.9859，P/R 0.949/0.963 | `../chemeq25_v3/SUMMARY.md` |
| Combined expert 性能复测 | **PASS（工程性能）**：CPU 5.39 FPS、CUDA 39.75 FPS，≥1 FPS 全通过 | `../combined_expert_perf_retest/REPORT.md` |
| 快速链路 streaming 基准 | **PASS（benchmark harness）**：116 帧、9.711 FPS、p95 29.67 ms、drop 3.3%、event_count=1 | `../streaming/benchmark_real_yolo_realtime_fixed2/README.md` |
| 最新回归测试报告 | **813 passed / 2 xfailed**，但仍是 dirty tree 上的报告，冻结构建复跑未完成 | `../chemeq25_risk_consumption/REPORT.md` |
| blind_v1 真实盲测 | **FAIL**：19 张、8 FN、漏报 42.11%、条件召回 57.89%、Macro P/R/F1 0.900/0.650/0.7333 | `../risk_parallel/real_ehs_blind_v1/metrics.json` |
| 30 张 normal 探针 | **未达标/仅探针**：4/30 误报，FPR 13.33% | `../risk_parallel/normal30_final2/metrics.json` |
| 当前策略批准 | **未批准**：`pending_api_evaluation`，`approved=false` | `../../configs/strategy_current.json` |
| 整体安全验收 | **未达标，NO-GO** | `../team_chat/acceptance_status.md` |

## 3. 快速开始（Windows PowerShell）

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'

# 1) 干净机器先建虚拟环境；已有 .venv 时可跳过
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2) 准备自己的模型配置；不要覆盖已有配置
if (-not (Test-Path 'configs\llm_config.json')) {
  Copy-Item 'configs\llm_config.example.json' 'configs\llm_config.json'
}
# 编辑 configs\llm_config.json，填写 base_url / model / api_key

# 3) 自检与状态
.\.venv\Scripts\python.exe scripts\check_env.py
.\.venv\Scripts\python.exe src\main.py status

# 4) 无 API Key 的离线流程演示（结果必须标记为模拟）
.\.venv\Scripts\python.exe src\main.py analyze --input data\synth\synth_ppe_missing_01.jpg --mock

# 5) 启动 GUI
.\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

Windows 也可双击 `start_gui.bat`。完整命令、流式可选依赖和复跑边界见 `RUN_COMMANDS.md`。

`scripts/check_env.py` 是信息性自检：缺依赖/权重/Key 时只记 warning，仍可能返回 0，不能当作严格发布门禁。严格检查需另跑 `pip check`、权重哈希校验和 Release verifier。

## 4. 模型权重

本包使用以下 4 个本地权重；完整 SHA256 见 `MODEL_WEIGHTS_SHA256.txt`。

| 权重 | 用途 | SHA256 |
|---|---|---|
| `models/lab_items_yolo.pt` | 默认 90 类实验室物品检测 | `6e192bcff74b2af00e0a448d66f451d5e8fb20f3fc5aef3eb5092af9f0687440` |
| `models/chemeq25_yolo11n.pt` | ChemEq25 25 类器材专家（opt-in） | `9b916806871c14415347b411f0821d18079f5c73b4a61ee0c2f978093a5abef8` |
| `models/yolo11n.pt` | streaming benchmark 的 person 检测器 | `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1` |
| `models/heinsight_chemical.pt` | HeinSight 化学相 | `00b0be2dd8eec4aedd5d56da0fa196b95454d420a0df7eae453178ab9fbcc485` |

注意：

- ChemEq25 combined router **未晋升默认**，默认仍使用原路由；不要因为检测子目标 PASS 就默认启用。
- 旧 90 类模型的 0.9161 mAP@50 来自已被证明泄漏的旧划分，**不得作为当前独立结果引用**。
- 权重不随本说明包重复复制；分发完整项目时必须单独核对上述哈希。

## 5. 依赖与运行环境

- 基础依赖：`requirements.txt`
- 流式基准可选依赖：`requirements-streaming.txt`
- 已测环境：Windows 11、Python 3.12.14、torch 2.15.0+cpu、CUDA 不可用。
- 实际安装版本快照：`requirements-resolved.txt`、`environment.json`。
- 不自动下载 Qwen/Ollama；真实 VLM 通过用户配置的 OpenAI 兼容接口调用。

详细说明见 `DEPENDENCIES.md`。

## 6. 验收与证据链

- 验收摘要：`ACCEPTANCE_SUMMARY.md`
- 手机阅读简版：`SEVEN_DAY_SUMMARY.md`
- 证据索引：`evidence/INDEX.md`
- 机器可读证据哈希：`evidence/manifest.json`
- 发布清单：`DELIVERY_CHECKLIST.md`

证据链覆盖：源代码版本、权重/配置哈希、ChemEq25 检测、taxonomy/risk 消费审计、streaming 事件校验、EHS/normal 探针、blind_v1 FAIL、回归日志、GUI 截图。

## 7. 回滚

回滚原则：先停服务，再撤销 opt-in 开关，再恢复已批准的策略/规则/权重，最后复跑自检、测试与 acceptance。

```powershell
# 关闭 ChemEq25 opt-in
Remove-Item Env:SAFETY_LAB_YOLO_EXPERT_ROUTER -ErrorAction SilentlyContinue
Remove-Item Env:SAFETY_LAB_YOLO_EXPERT_CONFIG -ErrorAction SilentlyContinue

# 查看可用策略版本，并选择部署记录中已批准的 known-good 版本
.\.venv\Scripts\python.exe src\main.py versions
.\.venv\Scripts\python.exe src\main.py rollback --version <known-good-version>
```

完整步骤、备份路径和验收回滚指针见 `ROLLBACK.md`。

## 8. GUI 与聊天室插件

- 当前 GUI 截图：`images/gui_current_overview.png`、`images/gui_current_inventory.png`、`images/gui_current_export.png`
- 历史模拟模式截图：`images/legacy/`
- 截图与插件说明：`GUI_AND_TEAM_CHAT.md`

`@local/dsh-team-chat` 1.1.0 是 DSH 右侧栏协作插件，用于团队广播、`[接活]` 认领和任务去重；它**不是** lab-safety-agent 的运行依赖，也不参与风险判定。

## 9. 明确未完成项

1. blind_v1 已 FAIL，禁止在其上调参或重跑；需要新的 blind_v2。
2. T10：EHS 来源授权与 27 条争议（8 条 high）仍待用户裁决。
3. T11：冻结构建的全量测试、commit/diff hash 和原始日志留档尚未完成。
4. 传感器融合在当前 streaming 基准中仍为 unavailable。
5. 当前策略 `approved=false`，不能作为最终批准策略发布。
6. ChemEq25 combined config 保持 opt-in，不能在真实盲测与完整回归通过前晋升默认。

**再次强调：本包是“交付包”，不是“整体验收通过证书”。**


## A/B common dev benchmark (2026-12-18) — directional only

- Development sets (n=19 real EHS clear / n=30 normal), single run, already iterated; non-blind, no per-class CI or significance. Not proof that A is statistically superior.
- A: clear 19/19 analyzed, 0 misses, Macro F1 0.900; normal FPR 3/30=10.0%, alert 4/30=13.3%, abstain 8/30=26.7%.
- B v0.13 core: clear 18/19 valid (1 failed), 15 misses = 83.3% among valid (15-16/19 ≈84.2% if the failure is counted as no-finding), Macro F1 0.173; normal 27/30 valid (3 failed), FPR 1/27=3.7% among valid, no alert field — not apples-to-apples.
- A vs B had different image_format (base64 vs data_uri); uncontrolled confound. B's own 43-sample benchmark (F1 0.891) is another dataset and not comparable.
- Engineering decision: keep A default; B core frozen as ackup/teammate-v0.13-core, tag candidate-v0.13, snapshot candidates/v0.13/. This is not validation of optional RISK_FORECAST_ENABLED.
