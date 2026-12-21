# 纯净客户端冷启动验收（clean-room-r862）

- 执行：`clean-room-r862`（子 Agent）；时间：2026-12-21 12:30–12:52（Asia/Shanghai）
- 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`（HEAD `96b4c6a2ffb7ca9fce088d8369022a67b25d5518`，分支 `1218noon`；工作树 **未 commit**，含 r861 小缺口修复）
- 写入范围：本报告目录 `reports/fusion/clean_room_r862/` + 新目录 `dist/`。**未 commit；未动 8000 / 8123 上的 server**（收尾时确认二者仍在监听）。
- 本轮用端口：**8163**（主冷启动）、**8164**（`start_gui.ps1` 路由验证）、CDP 9482。

## 0. 结论（先说边界）

**流程级冷启动验收：PASS。** 干净副本在「空配置 / mock」下能起、首屏正常、空状态友好；用主仓现有 `.env` 里的 key 作为替身，在页面「模型设置」里选预设 → 填 key → 测试连接 → 保存 → 选样例 → 真模型分析（65 s）→ 事件复核确认 → 生成 v0.14 待确认草案 + hash 证据账本，**全链路走通**；另一个 `.env` + `start_gui.ps1` 路由也验证通过。

- 自动化检查：CDP 走查 **21/21 步 OK**，汇总检查 **20/20 通过**；API 探针 25 个端点 **0 个 5xx**；浏览器 **0 console error / 0 JS exception / 0 网络失败 / 0 非预期 HTTP 4xx**；服务端日志 **0 Traceback**。
- **这不是效果/准确率验收**：整体仍 **NO-GO**（独立检测 mAP@50≥90%、端到端漏报<10% 等硬线未达；见上游 `reports/fusion/SOFTWARE_README_r855.md`、`COMPLETION_SCORE_r843.md`，均按 r855 时点）。本次真实分析在 `flammable_01.png` 上出 3 条 finding，全部 `uncertain` 或 `rejected`，**没有 confirmed**，1 处冲突；这是当前信任门/规则链的正常表现。**能跑起来 ≠ 识别准**，任何输出仍需人工复核。
- 未做（如实）：真实人工图片上传（用样例图走同一 `/api/analyze` multipart 上传链路）、驳回/改类型/回滚/晋升按钮、视频/流式、模型网关「刷新」/融合在线调权（仅读 API 数据，未在 UI 点开这些弹窗）。
- 两次独立冷启动（先 12:40 的 r861 前快照、后 12:45 的最终快照）结构一致：都是 65 s、`mode=api`、7 次模型调用、3 条 finding、2 条待复核事件；措辞略有差异（模型非确定性）。最终快照为准；第一次的 20 个证据文件留在 `evidence/run1_pre_r861_snapshot/`。

## 1. 交付物

| 路径 | 说明 |
| --- | --- |
| `dist/lab-safety-agent-clean/` | 干净副本目录，156 个文件，13,713,293 B（13.08 MB） |
| `dist/lab-safety-agent-clean_r862.zip` | 同一内容的 zip，10,663,727 B；SHA256 `019917b108043c9fdf4789a747503ad947214c2d62307b6ba3e4f5308313a8fc` |
| `dist/lab-safety-agent-clean_r862.manifest.json` | 156 文件逐项 bytes+SHA256、zip SHA、源 HEAD |
| `reports/fusion/clean_room_r862/CLEAN_ROOM_ACCEPTANCE_r862.md` | 本报告 |
| `reports/fusion/clean_room_r862/evidence/` | 13 张 1440×1000 截图 + CDP/API 结果 JSON + 服务日志 + 运行产物副本 |
| `reports/fusion/clean_room_r862/work/` | 构建/打包/探针/校验脚本（可复跑；**不在**干净包内） |

完整性校验（`work/verify_deliverable.py` → `evidence/deliverable_verification.json`）：

- manifest 156 项与 dist 实际文件 **SHA256 全一致**；zip `testzip()` 无坏块，文件名/大小与 manifest 全一致；无多余文件。
- 包内 **无** `.pt` / `.env` / `.git` / `.venv` / `__pycache__`；`configs/llm_config.json` 的 `api_key=""`；`memory/cases.json=[]`、`lab_inventory.json.items=[]`；`reports/` 初始只有 `.gitkeep`。
- 对 **evidence 与 dist 全量扫描**（含二进制），**key 0 命中**；运行时的 key 只在临时副本 `D:\XHHinfo\tmp\clean_room_r862\...\configs\llm_config.json` 出现过，验收后已删除整个临时副本。key 指纹只记录 SHA256 前 8 位。

## 2. 最小可运行集判定

读的输入：`reports/fusion/SOFTWARE_README_r855.md`、根 `README.md`（r855 顶部说明）、`start_gui.bat`/`start_gui.ps1`、`scripts/check_env.py`（r861 新版）、`scripts/bootstrap.py`、`requirements*.txt`、`.env.example`、`app/server.py`、`src/pipeline.py` / `src/llm.py` / `src/tools.py` / `src/lab_memory.py` 的路径用法，以及一次「先拷最小集合 → 起服务 → 打全部 GET 端点 → 浏览器走查」的实测。

### 2.1 入包（156 文件）

| 内容 | 数量/大小 | 为什么必需 |
| --- | --- | --- |
| `app/server.py` | 1 / 185 KB | Flask 服务：静态页 + 全部 `/api/*` |
| `src/*.py` | 75 / 1.93 MB | 分析、规则、证据、复核、版本、工具；相互 import，全量保留未裁剪 |
| `ui/index.html`、`ui/prototype.html`、`ui/examples/*.png` | 2 + 6 / 9.69 MB | 单页前端 9 个页面；**6 张样例全部保留**——UI 的 `examples` 列表固定引用这 6 个名字并能「换一组」，只放 1–2 张会让另外 4 个按钮 404 |
| `configs/*.json`（20） | 428 KB | `strategy_current.json`（启动即读）、`llm_config.json`（空 Key 干净默认）、`fusion_sources.json`、`model_registry.json`、`model_zoo.json`、`reagent_compatibility.json`、`streaming/tracking/zones.json`、`strategy_v0.1/v0.2`、`policy*.json`、5 个 example |
| `config/*.json`（5） | 46 KB | 扩展危害/PPE 豁免/覆盖缺口/标签政策/风险 profile（规则链用） |
| `rules/lab_safety_rules.json` | 10 KB | 规则检索（pipeline 启动即读） |
| `knowledge/`（4） | 698 KB | `lab_items_taxonomy.json`（pipeline 启动判断）、`lab_kb.json`、另 2 个知识文件（小，随 KB 保留） |
| `versions/*.json`（20） | 345 KB | 策略版本页 / 回滚快照（14 个 `strategy_*` + 6 个 `rules_*`） |
| `models/*.json`,`*.yaml`（8） | 24.6 KB | 阈值、专家路由、data yaml、`risk_forecast.json` 等**元数据**；**不含任何 `.pt`** |
| `memory/`（2 个空骨架） | 0.3 KB | `cases.json=[]`、`lab_inventory.json` items=[]（旧历史不拷；缺文件也会自动建空） |
| `scripts/`（3） | 16 KB | `check_env.py`（r861：读 `.env`、与 `status` 同优先级）、`bootstrap.py`、`reset_demo_state.py` |
| `start_gui.bat/.ps1/.sh`、`requirements*.txt`、`.env.example`、`.gitignore`、`README.md` | 17.9 KB | 启动/安装/说明（README 为 r862 重写：说明包内有什么/没什么、怎么填 Key、已知坑） |

运行期**自动生成**（不入初始包）：`reports/{sessions,uploads,events.sqlite3,tool_calls.jsonl,review_ledger/}`、`configs/llm_config.json`（保存设置时写）、`configs/fusion_sources.json` 备份/审计、`memory/cases.json`、`versions/strategy_v0.14.json`。

### 2.2 排除（及实测影响）

| 排除 | 大小/原因 | 实测影响 |
| --- | --- | --- |
| `.git/`、`.venv/`、`__pycache__/`、`.pytest_cache/`、`tmp*/`、`candidates/` 等 | 缓存/环境/临时 | 无；验收用主仓 `.venv`（Python 3.12.14） |
| `models/*.pt`、`weights/`、`vision/` | 约 **290 MB** 权重 | **本地 YOLO/化学相检测静默跳过**（`LabYoloDetector.available=False`）；`check_env` 2 个 WARN；主流程走 VLM+规则+证据，仍通 |
| `reports/`（旧会话/报告/融合证据）、`data/`、`dataset/` | 旧数据/历史状态（大） | 不影响启动/分析/复核；`/api/compare` 因缺 `data/web_labels_test.csv` 返回 400（UI 无入口）；融合源的 `preds_path` 缺失（见坑 K1/K2） |
| `tests/`（旧测试套件） | 2623 项，强依赖旧 `data/`、权重、旧 reports | 未纳入；`scripts/bootstrap.py` 因此需 `--skip-tests`；验收用独立探针脚本（在本报告 `work/`） |
| 旧 `memory/cases.json`、`lab_inventory.json`、旧 `reports/review_queue.jsonl`、旧 `versions` 变动状态 | 历史状态 | 已重置空骨架；`status` 显示 0 案例 / 0 登记 / 14 版本 |
| `.env`、任何 Key | 凭据 | 包内 `llm_config.json` 为空 Key；key 只在运行时临时副本/浏览器输入框（password）出现 |

> `src` 全量保留（连实验/训练辅助模块）是为了不冒「裁掉某个被间接 import 的模块」的风险；代价仅 1.93 MB，无数据/密钥。

## 3. 验收环境与复现

- OS：Windows 11 家庭版中文版 10.0.26200；浏览器：Edge headless `Edg/159.0.4402.55`（CDP）；Node：DSH bundled node；Python：主仓 `.venv` **3.12.14**（Flask 3.1.3 / pillow 12.3.0 / onnxruntime / rapidocr / ultralytics 等已装）。
- 主冷启动：解压 zip 到 `D:\XHHinfo\tmp\clean_room_r862\lab-safety-agent-clean`（**主仓内 dist 之外**，验证换目录），空 Key 启动：

```powershell
cd D:\XHHinfo\tmp\clean_room_r862\lab-safety-agent-clean
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe src\main.py serve --host 127.0.0.1 --port 8163
# 浏览器 http://127.0.0.1:8163/
```

- 复跑脚本（均在 `reports/fusion/clean_room_r862/work/`；只依赖主仓 `.venv` 与已解压的临时副本）：

```powershell
.venv\Scripts\python.exe reports\fusion\clean_room_r862\work\build_clean_copy.py   # 重建 dist/lab-safety-agent-clean
.venv\Scripts\python.exe reports\fusion\clean_room_r862\work\pack_clean_zip.py    # zip + manifest
.venv\Scripts\python.exe reports\fusion\clean_room_r862\work\api_probe.py          # 25 端点探针（需 8163 已起）
$node = 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
& $node reports\fusion\clean_room_r862\work\clean_room_cdp_probe_r862.mjs `
   'http://127.0.0.1:8163/' (Resolve-Path 'reports\fusion\clean_room_r862\evidence').Path `
   (Resolve-Path '.env').Path 'D:\XHHinfo\tmp\clean_room_r862\lab-safety-agent-clean' 'flammable_01'
.venv\Scripts\python.exe reports\fusion\clean_room_r862\work\verify_deliverable.py
```

> CDP 探针自己从 `.env` 读 key 并以 `HTMLInputElement` 原生 setter 填进密码框；**不打印、不写 JSON、截图不显示**（`type=password`，保存后变占位符）。所有入档字符串都按 key 全文 redact 过。探针若重跑，会再次消耗一次真实视觉调用（约 65 s）。

## 4. 冷启动验收清单（步骤 / 预期 / 结果）

证据缩写：`E/` = `reports/fusion/clean_room_r862/evidence/`；截图均为 1440×1000。

### A. 包与启动前置

| # | 步骤 | 预期 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| A1 | 解压 zip → 检查结构 | 无 `.git/.venv/.env/*.pt`；`llm_config.api_key=""`；memory 空；reports 空 | **通过**：156 文件；forbidden=0；cases=[]；inventory=[]；reports 仅 `.gitkeep` | `E/deliverable_verification.json` |
| A2 | `python scripts/check_env.py`（空 Key，冷启动） | 依赖 OK；缺 2 权重 WARN；Key 空 WARN；exit 0 | **通过**：`flask/PIL/ultralytics/rapidocr` OK；缺 `lab_items_yolo.pt`/`heinsight_chemical.pt` 2 WARN；`API Key 为空，将使用模拟模式`；`完成：3 个警告` | `E/check_env_blank.log` |
| A3 | `python src/main.py status`（空） | mode=mock；0 案例；0 登记；14 版本 | **通过**：`模型模式：mock`；`纠错案例：0 条`；`试剂登记：0 条`；14 版本 | `E/status_initial.json`、`E/server_stdout.log` |
| A4 | 冷启动 `serve --port 8163` | 1–3 s 内就绪；无 Traceback | **通过**：~1 s 就绪；stderr 仅 Flask 开发服务器提示 + 访问日志；全日志 Traceback=0、5xx=0 | `E/server_stderr.log`（80 行） |
| A5 | 25 个 GET 端点（无 key 空状态） | 核心 200；不存在的资源 404；无 5xx | **通过**：`/`、6 张样例、`/api/status|settings|ai_overview|model_accuracy|fusion_sources|gateway_status|events|events/review-queue|versions|inventory|yolo/corrections|review-loop/feedback` 全 200；`/api/latest` 空态 404「还没有任何分析结果」；`__does_not_exist__` 4 个 404；`/api/compare` 400（缺标注）；**5xx=0** | `E/api_probe_initial.json` |

### B. 浏览器首屏 / 空状态（空 Key → mock）

| # | 步骤 | 预期 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| B1 | Edge 打开 `http://127.0.0.1:8163/` | 页面 live、非离线、无 JS 错 | **通过**：`title=场景分析 · LabScope`，`serverStatus=本地服务在线`，`state.live=true`，`state.eventsLoaded=true`；**0 console error / 0 exception / 0 网络失败 / 0 非预期 4xx** | `E/cdp_probe_result_r862.json`、`E/01_first_screen_blank_mock.png` |
| B2 | 首屏空状态与提示 | 显式提示「模拟模式」；未配置模型引导可见 | **通过**：顶栏「模拟模式」；黄条「未检测到视觉模型…」；`demoNotice` 可见；版本 pill `策略版本 v0.9-rules-fast`、`纠错案例 0` | 同 B1；`01_...png` |
| B3 | 布局/样例 | 无横向溢出；样例图不破图 | **通过**：`bodyScrollWidth≤innerWidth`；首屏 3 个样例按钮 3 张图 `naturalWidth>0`；「换一组」另 3 张也 200 | `api_probe_initial.json` 6 张样例 200 |
| B4 | 事件复核（空） | 0 条且说明友好 | **通过**：「显示 0 条事件，待复核队列 0 条。」+「待复核已清空。可以切换“全部状态”查看历史记录。」 | `E/02_events_empty_state.png` |
| B5 | 策略版本（空） | 14 个历史版本，可读 | **通过**：`state.versions.length=14`、当前 `v0.9-rules-fast`；有 6 个可操作按钮；版本卡片文案可读 | `E/03_versions_initial.png` |
| B6 | 试剂登记（空） | 0 条且友好 | **通过**：「登记表还是空的：填上面的名称与类别，点『登记 / 更新』。」 | CDP step；`E/api_probe_initial.json` `/api/inventory count=0` |
| B7 | 模型设置（空） | 显示模拟模式 + 默认 openai 空 Key；可填 | **通过**：模式=模拟模式；`base=https://api.openai.com/v1`、`model=gpt-4o-mini`、`fmt=data_uri`；Key 输入框 `type=password`、placeholder「请输入 API Key」 | `E/cdp_probe_result_r862.json`、`04_settings_key_filled.png` |

### C. 两条 Key 路线（替代 key = 主仓 `.env`，不打印）

**C-1 `.env` + `start_gui.ps1` 路线（在临时副本内测试后清掉 `.env`）**

| # | 步骤 | 预期 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| C1 | 临时把主仓 `.env`（5 项）拷入副本 → `check_env.py` | 读 `.env` 成功、与 `status` 同优先级、不打印值；缺权重仍 2 WARN | **通过**：`已读取 .env（5 项；不显示值；已有环境变量优先）`；`模型配置：https://open.bigmodel.cn/api/paas/v4 / glm-4v-flash`；`API Key 已配置`；`来源：.env / 环境变量`；`完成：2 个警告` | `E/check_env_dotenv.log` |
| C2 | 临时目录建 `.venv` junction → `powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8164` | 端口检查→自检→启动→`/api/status` 200 | **通过**：1 s 就绪；`GET /api/status` 200；日志含 `URL: http://127.0.0.1:8164`（自检输出中文因重定向编码显示为乱码，不影响运行） | `E/start_gui_ps1_stdout.log`、`E/start_gui_ps1_stderr.log` |
| C3 | 核对该路线生效模式 | `mode=api`，`key_source=env`，**不把 env Key 写进 config** | **通过**：`backend.mode=api / glm-4v-flash / has_api_key=true`；`settings.key_source=env`、`override_env=false`；`llm_config.json` `api_key` 长度仍 0 | `E/status_via_start_gui_ps1.json`、`E/settings_via_start_gui_ps1.json` |
| C4 | 清理 | 删 `.env` + `.venv` junction 后回到 mock | **通过**：之后以无 `.env` 状态在 8163 冷启动，`status= mock`（即 C-2 主验收的起点） | `E/status_initial.json` |

**C-2 页面填 Key 路线（主验收：纯空包 → GUI 里填）**

| # | 步骤 | 预期 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| C5 | 模型设置 → 服务商预设选「智谱 GLM」 | 自动填 `base_url/model/image_format` | **通过**：`https://open.bigmodel.cn/api/paas/v4` / `glm-4v-flash` / `base64` | `E/cdp_probe_result_r862.json` |
| C6 | 在 `#setApiKey`（password）填入 49 字符 key | 能填入、不回显、`readSettings()` 读到 | **通过**：`type=password`，`inputLen=49`，`readLen=49`；未被日志/JSON 记录 | 同上（redacted） |
| C7 | 点「测试连接」 | 出现「连接成功：<model>」 | **通过**：`连接成功：glm-4v-flash`（真实发了一次极小 chat/completions） | `E/05_settings_test_connection.png`、CDP `testConnection` |
| C8 | 点「保存设置」 | 保存成功，`has_api_key=true`，`mode=api`，`key_source=config` | **通过**：`设置已保存…`；`/api/settings` `has_api_key=true,key_source=config`；`/api/status` `mode=api`；`configs/llm_config.json` 写入 `provider=zhipu, api_key 长度=49, override_env=false`（`api_key_equals_supplied=true`，值未入档） | `E/06_settings_saved.png`；`E/run_artifacts/postrun_llm_config.json`（redacted） |

### D. 真实用户流程：选样例 → 分析 → 过程/报告 → 复核 → 版本 → 证据链

| # | 步骤 | 预期 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| D1 | 分析工作台点样例「热源操作」（`flammable_01.png`，1.56 MB） | 选中文件，可运行 | **通过**：`state.file={name:'flammable_01.png',size:1564083}` | `E/07_sample_selected.png` |
| D2 | 点「运行分析」（真实 `/api/analyze` multipart） | 数十秒内返回真实报告（`mode=api`，非 simulated）；不 500 | **通过**：**65 s**（64.4 s 服务端计时）；`mode=api`、`analysis_mode=multi_agent`、`strategy=v0.9-rules-fast`、`frame_count=1`、`model_calls=7`、`duration_ms=64397`、`analysis_errors=[]`、`analysis_failed=false` | `E/08_analysis_result.png`、`E/cdp_probe_result_r862.json`、`E/run_artifacts/.../flammable_01_report.json` |
| D3 | 结果内容 | 有 headline/建议/摘要/证据 | **通过**：`summary`: total=3, `by_severity={uncertain:3}`, `by_status={uncertain:2, rejected:1}`, effective=2, conflict_count=1, needs_human_review=1；3 条：`flammable_near_heat`(uncertain,0.49)、`reagent_management`(uncertain,0.49)、`spill_or_obstruction`(rejected,0, human_review=true)；headline「发现 3 项线索，1 项需要复核」，banner 提示「结果仍需人工复核 / 意见分歧 1 处」 | 同上；`report_ui_state_redacted.json` |
| D4 | 「分析过程」页 | 有内容（逐 Agent/仲裁） | **通过**：3 个 trace 卡片 / 570 字符（含 perception→risk→review 与规则/仲裁） | `E/09_trace_tab.png` |
| D5 | 「分析报告」页 | 报告原文可读（Markdown） | **通过**：1126 字符；服务端原始 MD/JSON 也落盘（MD 26 KB / JSON 58 KB） | `E/10_report_tab.png`、`E/run_artifacts/.../flammable_01_report.md` |
| D6 | 分析后打开「事件复核」 | 队列出现待复核事件 | **通过**：`queue_count=2`（`reagent_management`、`flammable_near_heat`，均 `uncertain`）；另有 1 条 `rejected` 事件不在队列 | `E/11_events_queue_after_analysis.png`；`E/final_api_snapshots.json` |
| D7 | 打开事件 → 复核人 `r862-验收员` → 说明 → 动作「确认事件成立」→ 保存 | 成功写回；状态 confirmed；队列-1 | **通过**：`复核结果已保存。`；事件 `evt_39fb4ce04d4e5e89a082e9ab`：`status=confirmed, reviewer=r862-验收员`，review_history 有 `confirm` 与时间；队列 2→1；事件总数 3 | `E/12_event_reviewed.png`；`E/final_api_snapshots.json` |
| D8 | 复核副作用 | 自动写纠错案例 + 生成待确认草案 + 账本；**不擅自晋升** | **通过**：`/api/review-loop/feedback count=1`（confirm 1, effective 1, undone 0）；`memory/cases.json` 1 条；`/api/versions` 14→**15**，新增 `v0.14` 状态 `pending_human_confirmation`，`current` 仍 `v0.9-rules-fast` | `E/13_versions_after_review.png`；`E/run_artifacts/strategy_v0.14.json`、`postrun_cases.json` |
| D9 | 证据链 / 账本 | 有 hash 链记录 | **通过**：`/api/review-loop/feedback.evidence`: `ok=true, ledger_records=1, review_mirrors=1, feedback_mirrors=0, errors=[], first_bad_index=null`，`head_hash=af0c17d0…c0224`；`reports/review_ledger/ledger.jsonl` 1 条 index=0, prev_hash=64 个 0, record_hash=head_hash，含 event/report/reviewer/reviewed_at/before-after sha256/case+draft 指针 | `E/run_artifacts/review_ledger/ledger.jsonl`、`bindings.json`、`store_audit.jsonl` |
| D10 | 报告媒体 / 最新结果 | frames/media 200；`/api/latest` 200 | **通过**：`/api/report/flammable_01/frames` → `frames=[]`（单图无抽帧，预期）；`/api/report/flammable_01/media` → 200 `image/png` 1,564,083 B；`/api/latest` → 200（`report_id=20261221_124521_108268_flammable_01`）；`/api/report/flammable_01` 200 | `E/final_api_snapshots.json`、CDP `reportEndpoints` |
| D11 | 全程 404/500/JS 错 | 无 | **通过**：探针期间 `httpErrors=[]`、`console error/exception=[]`、`networkFailures=[]`；服务端 5xx=0、Traceback=0（仅 A5 主动打的 4 个不存在资源 404 + compare 400 + 空态 latest 404 是预期） | `E/cdp_probe_result_r862.json`、`E/server_stderr.log` |

### E. 复访与持久化（收尾抽查）

| # | 步骤 | 结果 |
| --- | --- | --- |
| E1 | 复核后重新 `GET /api/status` | `backend.mode=api`；`strategy=v0.9-rules-fast`；`versions` 15；`cases.total_cases=1` |
| E2 | 复核后 `GET /api/events/review-queue` | count=1（剩 `flammable_near_heat` 待复核）；`/api/events` 共 3 条 |
| E3 | 复核后 `GET /api/latest` | 200，sample=`flammable_01`，report_id=`20261221_124521_108268_flammable_01` |
| E4 | 服务端会话/账本落盘 | 会话 `reports/sessions/20261221_124521_108268_flammable_01/`（JSON 57,870 B + MD 26,051 B）；`reports/uploads/.../flammable_01.png`；`reports/events.sqlite3` 90 KB；`reports/review_ledger/`；`reports/tool_calls.jsonl` 636 B |
| E5 | 浏览器关闭/重启后数据仍在？ | 未单独重启浏览器复访（scope 外）；重启服务后读取同一 `events.sqlite3`/sessions 的持久化属上游既有能力，本轮未另测（**未验证**） |

## 5. 发现的坑（按影响排序）

> 这些是「如实发现」，不是为通过验收而修的改动；clean 包本身未改 `app/server.py` / `ui/index.html` / 原有配置值。r861 的 `check_env.py`、`start_gui.ps1`、example 配置已随包。

**K1（限制，非缺陷）本地感知不可用：包不含任何 `.pt`，clean 客户端实际是「VLM-only + 规则/证据」。**
- `models/` 290 MB 权重未入包 → `LabYoloDetector.available=False`，检测被**静默跳过**（不报错、不提示用户）；化学相同样无权重。
- `/api/gateway_status.summary`: `missing_weights=4, ok=2, enabled=4`；`/api/fusion_sources`: 8 builtin / 4 enabled，其中 `owlv2` `weights_available=false`。
- 影响：没有 VLM key 时只剩 mock（演示），**没有任何本地离线识别可兜底**；「模型网关 / 融合来源」页会显示缺权重。要本地检测/多路 bbox 融合需另拷权重与 `reports/fusion/...` 产物（本包不含）。

**K2（换机即断，可选功能）硬编码绝对路径仍在配置里。**
- `configs/fusion_sources.json`：6 处 `D:/XHHinfo/...`（`yolo_rescue_weights/yolo11l.pt`、`yolo11x.pt`、`lab-yolo/yolo26l.pt`、`relate-sandbox/weights/yolo26m.pt` 等）；`preds_path` 指向 `reports/fusion/...`（不在包内）。
- `configs/model_registry.json`：6 处同上绝对路径；`D:/XHHinfo/...`。
- `models/lab_items_yolo.expert_router*.json`：`D:\\XHHinfo\\datasets\\lab-yolo\\runs\\...` 绝对路径（默认 expert router 关闭，无影响）。
- `fusion_sources.json` 里 3 个 API 源（deepseek_vlm/vlm_v3/kimi_vlm）在 `/api/fusion_sources` 仍显示 `status=available`，但其 `preds_path` 文件不在包内 —— 页面可能高估可用性（**未点开弹窗验证**，仅读 API）。
- r861 已提供 `configs/fusion_sources.example.json`、`configs/model_registry.example.json`（相对占位路径），当前生效的两个文件按原样保留（未改值）。

**K3（P2，数字口径）分析后「待复核」出现两个数：值班总览 2 vs 结果卡 1。**
- 截图 `08_analysis_result.png`：左上「待复核 2」，右侧结果摘要「待复核 1 / 需要复核 1」，banner「发现 3 项线索，1 项需要复核」。
- 原因（从数据看）：`summary.needs_human_review=1` 统计 `finding.needs_human_review`，而队列 2 条来自 `status=uncertain` 的 finding（这两条 `needs_human_review=false`）；被 `rejected` 的 spill finding 反而 `needs_human_review=true` 但不在队列。**数字都不假，但口径不同、并排显示易误解**，建议上游统一或加 tooltip。

**K4（P2，小）`/api/compare` 在干净包返回 400。**
- `找不到测试集标注文件，已尝试 data/web_labels_test.csv…`（因 `data/` 有意未入包）；9 个页面里没有 compare 入口，普通使用不受影响。若以后要出评测对比页，需要带对应标注 CSV。

**K5（P2，启动体验）启动脚本与依赖。**
- `start_gui.bat` 仍写死 8000（r861 只新增了 `.ps1`）；8000 被占时 `.bat` 会失败 → 用 `start_gui.ps1 -Port <port>` 或直接 `python src\main.py serve --port <port>`。本轮 8164 实测 ps1 可用（1 s 就绪）。
- PowerShell 执行策略为 Restricted 时需 `powershell -ExecutionPolicy Bypass -File .\start_gui.ps1 -Port 8001`（已写入 README）。
- 未带 `.venv`：必须自己 `pip install -r requirements.txt`（或 `python scripts/bootstrap.py --skip-tests`）；`start_gui.ps1` 找不到 `.venv` 时回退 PATH 的 `python`，若它没装 Flask 会直接 `ModuleNotFoundError`。本轮用主仓 `.venv`（通过临时 junction）验证。
- `requirements.txt` **不含 `ultralytics`**（仅在 `requirements-streaming.txt`）；全新 `pip install -r requirements.txt` 后 `check_env` 会多一个 `[WARN] ultralytics`（本轮环境恰好装了，所以显示 OK）。无权重时主流程不受影响；要跑本地 YOLO 需另装。
- `start_gui.ps1` 自检输出的中文在 PowerShell 重定向到文件时显示乱码（控制台正常）；仅影响收集日志，不影响功能。

**K6（P3，上游快照状态）策略版本状态容易困惑。**
- `strategy_current.json` 是 `v0.9-rules-fast`，`/api/versions.current` 也是它；但 `details` 里 `v0.13` 的 `status=active`、`approved_by=agent_iteration_20261218（待人工验收）`，页面显示「待人工验收」。同一页 `v0.13` 与「当前生效 v0.9-rules-fast」并存。属上游历史状态，非 clean 包引入，未改。

**K7（P3，合规）无仓库级 `LICENSE`；数据/图片版权说明留在主仓 `reports/...`（未入包）。** 若对外分发此客户端需先补许可与数据声明。

**K8（预期，非错）真实分析较慢且「不能自动定论」。** glm-4v-flash 单图 64.4 s、7 次模型调用；3 条 finding 全部 uncertain/rejected，无 confirmed，1 处冲突。用户换更强模型/key 后结果可能不同；验收只证明链路通，不代表准确。

## 6. 给用户：你提供 API Key 后，我会这样测

> 原则：**key 不进聊天记录、不进报告、不进 git**。推荐用户在本机「模型设置」页自己粘贴（`type=password`，保存到本机 `configs/llm_config.json`，页面不回显），或写进本机 `.env`（`SAFETY_LLM_API_KEY=...`，参考 `.env.example`）。测试机使用干净副本，测完删除临时副本/`.env`。

1. **拿到包与 key**：解压 `lab-safety-agent-clean_r862.zip` → 按 `README.md` 装依赖（`python scripts/bootstrap.py --skip-tests` 或 `pip install -r requirements.txt`）→ 启动（`start_gui.ps1 -Port <空闲端口>` 或 `python src\main.py serve --port <port>`）。
2. **确认运行态**：打开页面首屏 → 顶栏应从「模拟模式」变「模型 API」；`GET /api/status` 应为 `backend.mode=api`、`has_api_key=true`、`model=<用户模型>`；页面显示 `已检测到：<model> ✓`。
3. **确认 key 可用**：模型设置选预设或填自定义 `base_url/model/image_format/key` → 点**测试连接** → 必须出现「连接成功：<model>」→ 保存设置（若本机另设了 `SAFETY_LLM_*` 环境变量，需勾选「允许此页配置覆盖环境变量」并重新填 key 保存）。若失败，记录 HTTP 状态（不含 key）并如实反馈；不反复重试烧额度。
4. **真实素材**：先用内置样例 `flammable_01.png` 复现（预期 1 帧、约 30–120 s、7 次模型调用、3 条线索：2 uncertain + 1 rejected、2 条待复核）；再让用户选**他自己的一张图**经「选择文件/拖拽」上传（≤64 MB），或在用户本机直接测（不必把图发聊天）。记录：耗时、`model_calls`、`analysis_errors`、findings 的 `risk_type/severity/status/confidence/evidence/location/rule_id`、冲突数。
5. **复核闭环**：事件复核 → 打开一条待复核 → 填复核人（用户/验收员）→ 确认/驳回 → 保存；核验：事件 `status`/`reviewer`/`review_history`、`/api/review-loop/feedback` 的 evidence（`ledger_records` + `head_hash`）、`memory/cases.json` 新增 1 条、`/api/versions` 多 1 个 `pending_human_confirmation` 草案且 `current` 不变。
6. **证据链与版本**：策略版本页确认 14→15、草案 `v0.14` 待人工确认、当前未变；下载报告 MD/JSON 核对与页面一致（`GET /api/report/<sample>`、`/api/latest`）；`reports/sessions/<...>/` 与 `reports/review_ledger/ledger.jsonl` 落盘；重启服务后数据仍在（本轮未测，建议下轮补）。
7. **通过判据（流程）**：① 页面为「模型 API」且测试连接成功；② 分析返回 `mode=api`、非 `simulated`、`analysis_errors=[]`；③ 至少 1 条 finding 带可见证据/规则/位置，或明确「未识别到明确风险」且非报错；④ 复核可保存并写账本/生成草案；⑤ 全程 0 个 5xx、0 JS exception、0 预期外 404；⑥ 用户人工看结果是否可信（**准确率不由此轮判定**，整体仍 NO-GO）。
8. **失败记录模板**（不含 key）：时间、模型/base_url（只写域名）、步骤、HTTP 状态、错误文案（redact key 后）、页面截图、服务端日志尾 30 行；429/欠费/超时归类为「账号/网络/额度」而非软件 bug，不伪造结果。

## 7. 证据索引

`reports/fusion/clean_room_r862/evidence/`：

- 截图（13）：`01_first_screen_blank_mock.png`、`02_events_empty_state.png`、`03_versions_initial.png`、`04_settings_key_filled.png`、`05_settings_test_connection.png`、`06_settings_saved.png`、`07_sample_selected.png`、`08_analysis_result.png`、`09_trace_tab.png`、`10_report_tab.png`、`11_events_queue_after_analysis.png`、`12_event_reviewed.png`、`13_versions_after_review.png`
- 机器可读：`cdp_probe_result_r862.json`（21 步 / 20 检查 / console 0 / httpErrors 0）、`api_probe_initial.json`（25 端点）、`status_initial.json`、`final_api_snapshots.json`（复核后 status/settings/events/review_queue/feedback/versions/latest/report/event_after）、`report_ui_state_redacted.json`（UI 端报告，含 traces 摘要）
- 启动/自检：`check_env_blank.log`、`check_env_dotenv.log`、`start_gui_ps1_stdout.log`、`start_gui_ps1_stderr.log`、`status_via_start_gui_ps1.json`、`settings_via_start_gui_ps1.json`、`server_stdout.log`、`server_stderr.log`
- 运行产物副本（`run_artifacts/`）：`20261221_124521_108268_flammable_01/flammable_01_report.json|md`、`strategy_v0.14.json`、`review_ledger/{ledger.jsonl,bindings.json,store_audit.jsonl}`、`postrun_cases.json`、`postrun_lab_inventory.json`、`postrun_llm_config.json`（key 已 redact）
- 完整性与密钥：`deliverable_verification.json`
- 第一次（r861 前快照）独立冷启动的 20 个文件：`run1_pre_r861_snapshot/`

`reports/fusion/clean_room_r862/work/`：`build_clean_copy.py`、`pack_clean_zip.py`、`api_probe.py`、`clean_room_cdp_probe_r862.mjs`、`verify_deliverable.py`、`scan_paths.py`、`README_clean_r862.md`、`build_meta_r862.json`。

## 8. 建议下一步（给 lead，不越权）

1. **把本包给用户前**：在 README/交付话术里明确「不含权重 → 只走 VLM API；无 key 即 mock；整体 NO-GO；结果需人审」。用户要「真正能用」时，关键变量是他的 key/模型在**他的图**上是否给出可信结果——这需要第 6 节流程 + 人工判读，不能由 n=1 的冷启动 PASS 推出。
2. **若要做「离线也能用」**：把 `models/*.pt`（290 MB）+ 缺失的 predicted/融合产物打包，或将 fusion/registry 的绝对路径改为包内相对路径、默认把缺权重的源 `enabled=false`；否则「融合来源/模型网关」页会是半残状态。
3. **上游小修**：统一「待复核」两个数字的口径；`start_gui.bat` 转发 `%1` 端口或提示用 `.ps1`；`requirements.txt` 注明 ultralytics 可选；补 LICENSE 与数据声明。
4. **验收复核**：建议 lead 复核本报告 §0 与 §5；如需我把用户 key 流程做成一份可直接发给用户的 1 页说明（或把本报告截图打包）可继续派活。
