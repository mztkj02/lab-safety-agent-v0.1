# UI_WAVE2_r892 — UI / 接线第二波：多模型管理 · 模型评测 · 偏好与花费 · 思考过程 · 视频 1FPS · 监控流 · 分析记录/PDF · 数字刷新

- 执行：`ui-wave2-r892`。工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`。**未 commit**。
- 时间：2026-12-21 18:18–19:25 Asia/Shanghai（先等 `wiring-mainpath-r884` 报告 `WIRING_MAINPATH_r884.md` 18:28 落盘，再基于其最终 `app/server.py` / `ui/index.html` 修改）。
- 独占改动面：`app/server.py`、`ui/index.html`；新增 `tests/test_ui_wave2_r892.py`、本报告与 3 份 QA 证据；为数字刷新 / 新增 tab 同步了 6 个既有测试的断言（见 §7）。
- 改后快照：`app/server.py` 309,504 B / sha256 前 16 `DB1F2196A70B32A3`；`ui/index.html` 394,626 B / `EA4F06247E7A5AFD`；`tests/test_ui_wave2_r892.py` 30,722 B / `CE395EFDEDB205C1`。
- 结论：**P0-1～P0-4、P1-5～P1-8 全部落地**；新增测试 **14 passed**；指定回归 **683 passed, 2 skipped**（28 文件，87s）；Edge headless 真浏览器 **45/45**（0 page error / 0 console error，9 张截图）；**真 GLM-4V-Flash 评测 n=8** 6.1s 真跑成功（AP50 0.0，写入台账）。
- 对 r884 的保留：`analysis_errors → analysis_failed 人审`、`record_only` 门、`routing`、判官三态、告警防抖、`route_preview.dispatch`、账本 verify 均未回退；相关 r884 测试全过。

---

## 1. 交付对账（按 lead 优先级）

| 条目 | 状态 | 落点 / 证据 |
| --- | --- | --- |
| **P0-1 多模型 / API Key 管理 UI** | ✅ | 模型设置页新增 `#profilesBox`「多模型 / API Key 管理」：① 三块可多选列表（识别 / 风险分析 / 统筹调度AI，勾选即 PATCH tasks；取消到空 → 停用 + 警告）②「＋添加模型」表单（预设 zhipu/kimicode/commandcode/openai/anthropic/ollama 或自定义、name、provider、base_url、model、password Key、protocol、三项用途）③ 全部档案卡：name/model/host/provider/protocol/Key 状态（已配置 · *** / 未配置）/ 启用停用 / 测试 / 编辑 / 设为默认 / 删除（confirm 文案说明「Key 与全部用途一并撤销、备份中 Key 也清掉」）。保存走 `POST /api/profiles`（编辑 `PATCH`、用途 `PATCH .../tasks`、测试 `POST .../test`、删除 `DELETE`、默认 `POST .../activate`）。**明确文案**：「我们不给 Key」「Key 只存本机 `configs/llm_profiles.json`（已 gitignore），保存后不回显」。Key 仅从请求体读、不写日志/不回显；换 base_url 源站不带新 Key → 后端清旧 Key 并停用，前端显示 warning。 |
| **P0-2 模型评测 UI** | ✅ | 新 tab「模型评测」`#panel-benchmark`：基准 bbox56 / risk71 → 张数（8/16/32/56 或 8/16/32/71，标「越多越准，也越贵」）→ workers（预填 8，可改 1–16）→ `GET /api/benchmark/plan` 实时显示**预计费用（est. 区间/中位）与预计耗时（含最坏）** → 勾选「我确认：评测会真实调用模型并消耗 token / 费用」→ `POST /api/benchmark/run`（真实 `run_model_benchmark` / `run_risk_benchmark`，当前生效模型；也支持 `profile_id`）→ 2s 轮询 `GET /api/benchmark/jobs/<id>` 进度 → 结果卡（bbox：AP50/TP/GT/preds/parse；risk：保守漏报/阴性自动 FP/严格 auto 漏报/gap 守卫/per_type；两者：mean·p50·p95 延迟、**建议并发**、**预警滞后 p50/p95 + 饱和提示**、**费用 est.**、n、workers、tokens、墙钟、caveat）。另有「mock 自检」勾选（不调用真实模型、不记账，仅走通流程，结果显著标「不代表任何模型能力」）。 |
| **P0-3 偏好设置 + 实时花费** | ✅ | 设置页 `#prefsBox`：人工复核开关、告警防抖帧数、高风险立即告警、workers 默认、单次花费上限、保留天数、accuracy_optin（含「只在本机、不上传、默认关」）。`GET/POST /api/preferences` + `POST /api/preferences/reset`（走 `preferences_r885` 校验/原子写）；关闭 accuracy_optin 时清本机估算文件。顶栏新增 `#costPill`：**「本次 est. $x · 累计 est. $y」**（15s 轮询 + 评测后刷新），读 `GET /api/cost/summary`（`cost_tracker_r885.CostTracker` 的 execution / all + budget）。准确率自评卡 `#accuracyCard` 读 `GET /api/accuracy/estimate`：未开启不给指标；n=0 显示「暂时无法估算」不显示 0%/100%；有数据时显示精确率/纠正率+95%CI、per_type（带样本提示）、note、漏报不可估计。 |
| **P0-4 AI 思考过程** | ✅ | 「分析过程」页新增 `#thinkingBox`「模型思考 / 判定过程」（在 `#traces` 前），来源仅现有 analyze 响应：① 本次用了哪个模型（`routing`：model_used/configured/candidate_order/attempts/fallback/failed_calls/call_log 表）② 判官三态与理由（`decision`/`decision_reasons`/`mainpath.judge{decision,reasons,per_type,claims,error}`/`human_review_gate` 关闭→record_only 说明）③ 每条 finding 的 `evidence` + guard（`judge_decision`/`judge_reasons`/`decision_reasons`/`auto_decision_allowed`/`needs_human_review`/`status`/`coverage_status`/`coverage_gap`/`confidence`）④ `analysis_errors` 与 analysis_failed/降级信息。**明确写「不是模型的原始思维链」**。视频结果也有对应「模型思考 / 判定过程（视频 · 1 FPS）」。 |
| **P1-5 视频上传 1FPS** | ✅ | 选择视频后「运行分析」自动走 `runVideoAnalysis()` → `POST /api/video/analyze`（multipart，fps=1、workers 取偏好、max_frames=120、无 Key 自动 mock）→ 轮询 `GET /api/video/jobs/<id>`（**processed/total、fps、lag_s、elapsed_s**）→ `renderVideoResult`：结论 headline、measured_fps / 采样覆盖 / 是否 ≥1FPS / 墙钟、**时间线表（时间–风险–帧数–最大置信–证据）**、逐帧缩略图（`/api/video/jobs/<id>/frame/<index>`）+ 逐帧表、演示/模拟帧警示、边界文案；trace 页同步逐帧记录与视频思考块。复用了 `video_analyzer_r876.analyze_video`（真实 1FPS 采样 + 线程池）。 |
| **P1-6 监控流页面** | ✅ | 新 tab「监控流」`#panel-stream`：粘贴 URL（rtsp/rtmp/http(s)/本地文件）或品牌模板（海康/大华/宇视/TP-LINK/通用/天地伟业 → host/user/password/channel/码流/自定义 path）→「测试连接」`POST /api/stream/probe`（打码 URL + 宽高/fps/codec/耗时/中文原因；密码不回显）→「抓一帧预览」`POST /api/stream/snapshot` + `/api/stream/snapshots/<name>` →「开始采集（1 FPS）」`POST /api/stream/start`（`stream_ingest_r876.grab_frames` 抓帧 → `video_analyzer` 逐帧 prompt/分析/时间线）→ 进度（processed/total、fps、lag_s）+ 实时时间线/缩略图 + 停止 `POST /api/stream/jobs/<id>/stop`。密码只用于本次连接，不落盘/不回日志/不回显；页面只显示 `masked_url`。 |
| **P1-7 我的分析记录 + PDF** | ✅ | 新 tab「分析记录」`#panel-records`：`GET /api/analysis_records?limit=50`（`report_pdf_r875.list_analysis_records`）列表卡（时间/标题/摘要/高风险/待复核/模式 + 打开 + 下载 PDF）；「打开」`GET /api/analysis_records/<id>` → `openReport` 回结果页；`GET /api/report/<id>/pdf` 用 `render_record_pdf` 真出 PDF（本机 Edge headless，按 report mtime 缓存）；「分析报告」页加 `#dlPdf` 下载当前报告一页纸 PDF。响应/记录里不返回 `report_path` 本机绝对路径。 |
| **P1-8 数字刷新** | ✅ | `MODEL_ACCURACY_STATIC`：`refresh=r892`、`snapshot_at` 更新；`confirmed56` 旧 GT 439 行逐条标「旧 GT · 已过时」并新增 **GT v2 852 框 .3984（TP 446/852）**、GT v2 的 v3 .2167 / Kimi-only .2732 / 无 Kimi .3390/.3654 / +3px 旧 .4852→.3032（不应启用）/ oracle 66.08%；新增 `single_model` 组（统一 prompt：Kimi .4044、Qwen3.8-Omni .3049、nemotron .2391、DS-vision .2202、DS latest .1628、归一化 .2360、qwen2.5vl .0117、glm-4v-flash bbox 0.0000 TP0/439 44 框）；risk 组新增 glm 38.7% / 80%；throughput 改 r833 in_stream 主口径（w8/w16 .980，w24 90/90 1.000 含尾 .817 p95 14.86s，w32 1.041/.875）、r835 3 摄 1.207 次/s、r876 视频 1.042/1.247 FPS；key_reports 补 r865/r871/r872/r878/r833/r835/r876 等。`AI_OVERVIEW_STATIC` 按 canonical 重写（.8451/.3984/.4044/.3049/.1628/.2360、38.7%/80%、6.45%、1.000/.817、1.207、r876、62%/60% 区分、在线模型与离线口径区分）。首屏接入证据 + `aiGuide` 弹窗不再印 0.3366/82.4%/69.2%。gateway 的 `route_preview.dispatch` 沿用 r884 新逻辑（未改，r884 测试覆盖）。 |

---

## 2. 服务端新增（`app/server.py`，全部懒 import，不改既有路由语义）

### 2.1 多模型 / API Key（代理 `model_profiles_r888`，路径固定 `project_root/configs/llm_profiles.json`，旧配置 `llm_config.json` 只用于首次迁移）

| 路由 | 行为 |
| --- | --- |
| `GET /api/profiles` | `public_state()` → `{ok, schema, profiles(public view，无 key), active_default, summary}`；首次自动迁移默认档案 |
| `POST /api/profiles` | 白名单字段交给 `add_profile`；201 + `{profile, summary}`；`ProfileError→400` |
| `PATCH /api/profiles/<id>` | 只取 name/provider/base_url/model/protocol/tasks/enabled/`api_key`/`clear_key`；空/掩码 Key = 不改；换源站不带新 Key → 清 Key+停用+warning；`ProfileNotFound→404` |
| `PATCH /api/profiles/<id>/tasks` | 必须同时给 recognition/risk（orchestrator 可省）→ `set_tasks`；全 false → enabled=false + warning |
| `DELETE /api/profiles/<id>` | `delete_profile`（Key 从主文件+备份清除） |
| `POST /api/profiles/<id>/test` | `probe_profile(timeout≤60)`；**失败也是 200 + ok:false + 脱敏 error** |
| `POST /api/profiles/<id>/activate` | `set_active_default`（只影响表单默认） |

### 2.2 偏好 / 花费 / 准确率

- `GET /api/preferences` → `{ok, prefs, warnings}`（`load_with_warnings(path=project_root/configs/ux_preferences.json)`）
- `POST /api/preferences` → `{patch}` 或完整 dict → `update()` 校验 + 原子写 + `.bak`；`PreferenceError→400`；关闭 accuracy_optin 时 `clear_estimate()`。
- `POST /api/preferences/reset` → `reset_defaults()` + 清估算。
- `GET /api/cost/summary` → `{ok, execution, all, budget, cost_label:"est.", currency, note}`（`CostTracker(ledger_path=reports/cost_ledger_r885.jsonl, prices_path=configs/model_prices_r885.json)`；`summary("execution")`/`summary("all")`/`check_budget(prefs)`）。
- `GET /api/accuracy/estimate?refresh=0|1` → 未开启 `disabled_status()`（无指标字段）；开启后 `load_estimate()`（未刷新时）或 `estimate_accuracy(project_root=..., output_path=..., write=True)` + `card=describe_result()`。**读本地只读 SQLite，不上传**。

### 2.3 模型评测

- `GET /api/benchmark/datasets` → `datasets:[bbox56(56, recognition, n_options 8/16/32/56), risk71(71, risk, n_options 8/16/32/71)]`、`by_id`、`default_workers:8`、`model`/`model_configured`、notes（题集不可互比 / 非 gold / 非验收 / 会消耗 token）。
- `GET /api/benchmark/plan?dataset&n&workers` → `model_benchmark_r878.estimate_cost(...)` 的 tokens / cost（usd_low/high/mid、price_known、basis、disclaimer）/ time（wall 区间、最坏、workers）。
- `POST /api/benchmark/run` → 需 `confirm:true`（否则 400）；dataset/n/workers 校验（n 1..56/71、workers 1..16）；`mock:true` 时用不联网假模型（标 `mock-selfcheck`，不写台账）；否则 `make_benchmark_llm_call()` 用当前生效模型（`_llm_settings()`；也支持 `profile_id`，经 `model_profiles.build_llm_callable` 走 OpenAI/Anthropic 协议）。返回 202 `{job_id, job_url,...}`；后台线程跑真 `run_model_benchmark` / `run_risk_benchmark`；risk 侧另补 `recommend_concurrency`/`alert_lag`/`estimate_cost`；结果写 `reports/benchmark_r892/<job>_<dataset>.json`；真实运行 `start_execution()` 后按 tokens（缺 usage 时按估算）`record()` 入台账。
- `GET /api/benchmark/jobs/<id>` → `{job:{status(running/done/error), done, total, dataset, n, workers, model, source, mock, result, result_path, ...}}`；result 不含 items（轮询轻量）。
- `_import_src_r892()`：**按文件路径从 `src/` 加载** `model_benchmark_r878` / `risk_benchmark_r887`。原因：`tests/conftest.py` 把 `scripts/` 插到 `sys.path` 前面，`scripts/model_benchmark_r878.py` 同名 CLI 会抢走 `import model_benchmark_r878`（缺 `alert_lag` 等）；真服务 `python src/main.py serve` 本来就加载 src 版，这个 helper 只保证 server 在 pytest 下同样命中引擎。

### 2.4 视频 1FPS

- `POST /api/video/analyze`（multipart file, fps 1–5, workers 1–16, max_frames 1–600, mock）→ 先 `probe_video` 校验坏文件（400），落盘 `runs/video_r892/<job>/input.<ext>`，202 `{job_id, job_url, video, fps,...}`；后台 `analyze_video(...)`（当前 Key → `build_vision_llm(settings=...)`；无 Key/ mock → `MockLLM`，标 simulated）。`prompt` 读 `video_analyzer.DEFAULT_PROMPT_PATH`，clean 部署缺 `reports/...prompt_v31_blind_only_r816.md` 时用服务端内置兜底 prompt（不冒充 v3.1 原文）。
- `GET /api/video/jobs/<id>` → 进度 `{processed,total,fps,lag_s,elapsed_s}` + result（frames 去掉 `frame_path`，改 `frame_url`）；`lag_s = max(0, 已耗时 − 已处理帧/采样FPS)`（估算，不是 SLA）。
- `GET /api/video/jobs/<id>/frame/<index>` → JPEG（校验在 `runs/video_r892` 下）。

### 2.5 监控流

- `GET /api/stream/templates` → `supported_vendors()` + `supported_protocols()`（无凭据）。
- `POST /api/stream/probe` → `{url}` 或 `{vendor,host,user,password,channel,stream,port,path}` → `build_url` → `stream_ingest_r876.probe(timeout≤20)`；`ok=frame_read`，失败 200 + 中文 error；只回打码 URL/notes。
- `POST /api/stream/snapshot` → `pull_once(save=True)` 到 `tmp/stream_r892/snapshots` → `{ok, frame_url, width,height, elapsed_ms, url(打码)}`；`GET /api/stream/snapshots/<name>` 提供图片（文件名白名单）。
- `POST /api/stream/start` → 202 `{job_id, job_url, masked_url}`；后台线程：`grab_frames(url, n=max_frames≤60, fps=1.0)`（一条连接连续采样）→ `video_analyzer.build_frame_prompt/_analyze_one_frame/build_timeline/_summarize` 逐帧分析、时间线实时追加；进度 `processed/total`、`fps`、`lag_s`；`GET /api/stream/jobs/<id>`、`POST .../stop`（分析阶段逐帧检查；采集阶段需等采集结束）、`GET .../frame/<index>`。**明文 URL 不入 job/日志/响应**（只存 `masked_url`）。
- 诚实边界：真 RTSP 摄像头未现场测（无设备）；用本机 HTTP 视频（`http://127.0.0.1:8156/r892_demo.mp4`，http-file）验证 probe/snapshot/采集全链路；采集是「先抓 N 帧 → 再逐帧分析」，采集阶段进度粒度粗（抓完才更新 processed）。

### 2.6 分析记录 + PDF

- `GET /api/analysis_records?limit=1..200` → `list_analysis_records(root=project_root)`，去掉 `report_path`。
- `GET /api/analysis_records/<record_id>` → `load_analysis_record` → `{ok, record, report}`；`KeyError→404`。
- `GET /api/report/<record_key>/pdf[?record_id=]` → `load_analysis_record` 取 report mtime → 缓存 `reports/pdf_r892/<safe>_<sha1[:8]>.pdf`（缺失/过期才生成）→ `render_record_pdf(...)` → `send_file(application/pdf, as_attachment, download_name=LabScope_<safe>.pdf)`；找不到 404、生成失败 500 + 原因（不含绝对路径）。

---

## 3. 界面（`ui/index.html`）

- 侧栏 +3 tab（共 **12** 个 `role="tab"`）：分析工作台加**监控流**、**分析记录**；模型优化加**模型评测**。`pages` 文案同步；`selectTab` 首次进入各页时懒加载（评测 datasets+plan / stream templates / records / settings 的 profiles+prefs+cost）。
- 顶栏 `#costPill`（data-go=settings）；`boot()` 里 `bindR892()` + 初始 `loadProfiles/loadPreferences/loadCostSummary` + 15s 花费轮询。
- 设置页：`#profilesBox`（三块 + 表单 + 档案卡）、`#prefsBox`（7 项偏好 + 准确率卡）。旧「模型设置」单模型表单 / 三档推荐卡 / 提示词入口保持原样；多模型区有警示「当前在线调度候选仍以模型设置/环境变量+注册表为准（r884 未接 profiles 候选）」。
- 分析结果页：`#videoBox`（视频进度/结果/时间线/逐帧缩略图）；`clearReport/renderReport` 负责清空/隐藏；`runAnalysis` 首行 `isVideoFile(state.file)` 分支到 `runVideoAnalysis()`（图片路径完全不变）。
- 分析过程页：`#thinkingBox`（`renderThinking` / 视频 `renderVideoThinking`），`#traces` 原有执行记录保留。
- 分析报告页：`#dlPdf`；分析记录页：`#recordsList` 卡片（打开/下载 PDF）。
- 监控流页：`#streamBox`（URL/品牌模板/探测/预览/采集/进度/时间线）。
- 新增 CSS 块 `#r892-style`（`.r892-card/.r892-badge/.r892-table/.r892-progress/.r892-rec/...`）；390px 下无横向溢出（浏览器检查 `mobile_settings_no_horizontal_overflow`）。
- 兼容：`DECISION_LABELS`（r884 已含 record_only）等未改；`test_gui_script_has_balanced_braces` 通过（`{`=2022/`}`=2022，`(`=`(`）。

---

## 4. 测试

### 4.1 新增 `tests/test_ui_wave2_r892.py` — **14 passed**（4.6s）

1. `test_profiles_crud_never_echoes_key_and_persists`：迁移默认档案 → 新增（含 orchestrator）→ 任务勾选/全 false 停用 → 编辑留空保 Key → 换源站清 Key+停用 → 带新 Key 恢复 → activate → 删除（主文件与 `.bak` 均无 Key）→ 404/400。全程断言响应/DOM 不含 Key。
2. `test_profile_test_endpoint_returns_ok_false_not_500`：monkeypatch probe，成功 200 ok:true / 失败 200 ok:false+error。
3. `test_preferences_roundtrip_validation_and_reset`：默认值、patch 落盘（保留 `_notes`）、4 类非法值 400、reset 回默认。
4. `test_cost_summary_reads_ledger_and_budget`：真 `CostTracker.record` 写 1M+0.5M 到 tmp 台账 → `/api/cost/summary` all.calls=1、est=$0.6、budget 0.5、est. 文案。
5. `test_accuracy_estimate_endpoint_optin_and_n0`：off 无指标 → optin on n=0 无假百分比 → 关闭清估算文件。
6. `test_benchmark_datasets_and_plan`：两条基准/选项/文案、plan 的 cost/time/tokens、非法 dataset 400、n 钳制。
7. `test_benchmark_run_requires_confirm_and_valid_dataset`：缺确认 400、坏 dataset/n 400、未知 job 404。
8. `test_benchmark_bbox_mock_selfcheck_end_to_end`：真 r878 引擎 + 真 56 张包 + mock 自检 n=8 → AP50/延迟/并发/滞后/费用、结果 JSON 落盘、不记台账。
9. `test_benchmark_risk_mock_selfcheck_end_to_end`：真 r887 引擎 + 真 71 张包 + mock n=8 → 漏报/FP/per_type/并发/滞后/费用、无 items 泄漏。
10. `test_video_analyze_mock_end_to_end`：cv2 生成 3s 视频 → 真 `analyze_video` mock 3 帧 → 时间线/进度（processed/fps/lag）/帧 URL 可读 JPEG / 无 frame_path / 坏文件 400。
11. `test_stream_templates_probe_snapshot_and_collect`：模板（海康/大华/宇视/TP-LINK/通用等）→ snapshot 图可读 → probe 本地流 160×120 → 带密码假 RTSP 失败 200 且明文密码不出现 → 采集 3 帧完成 + 进度 + 帧图 + 停止。
12. `test_analysis_records_list_detail_and_pdf`：假报告落 tmp sessions → 列表/详情 → monkeypatch `render_record_pdf` 验证 PDF 路由 200 `%PDF`、content-type、404、路径穿越 400/404。
13. `test_gui_static_wires_all_wave2_entries`：12 tab + 全部新 id/接口/文案/函数 + 「不给 Key / gitignore / 不回显 / 删除撤销 Key」+ r884 关键接线仍在。
14. `test_numbers_refresh_accuracy_and_ai_overview`：两 API 必含 .3984/.4044/.3049/.1628/.2360/38.7%/80%/1.000/1.041/1.207/62% 等；refresh≠r838；首屏不再印 0.3366/82.4%/69.2%。

### 4.2 指定回归（28 文件）— **683 passed, 2 skipped**（87.17s）

```powershell
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -X utf8 -m pytest -q `
  tests\test_ui_wave2_r892.py tests\test_wiring_mainpath_r884.py tests\test_gui.py tests\test_gui_a11y.py `
  tests\test_gui_ai_transparency_r810.py tests\test_gui_controls_r855.py tests\test_gui_high_risk_ppe_r773.py `
  tests\test_gui_model_accuracy_r816.py tests\test_gui_refresh_r838.py tests\test_server_api.py `
  tests\test_gateway_wiring_r825.py tests\test_cleanroom_r864.py tests\test_anthropic_support_r873.py `
  tests\test_prompt_presets_r868.py tests\test_ui_click_fixes_r866.py tests\test_model_profiles_r888.py `
  tests\test_ux_frontdoor_r877.py tests\test_prefs_cost_r885.py tests\test_report_pdf_r875.py `
  tests\test_video_analyzer_r876.py tests\test_stream_ingest_r876.py tests\test_model_benchmark_r878.py `
  tests\test_risk_benchmark_r887.py tests\test_events.py tests\test_router_fallback_r839.py `
  tests\test_reviewloop_fix_r841.py tests\test_alert_escalation.py tests\test_dispatcher_r880.py
```

- 输出存档：`reports/fusion/qa/ui_wave2_r892_pytest.txt`。
- **环境提示（非本波引入）**：在未设 `PYTHONIOENCODING=utf-8` 的 PowerShell 会话里，`tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end` 会因子进程中文 stdout 按 UTF-8 解码失败而挂（`UnicodeDecodeError ... 0xca`）；设 `PYTHONIOENCODING=utf-8` 后通过，既有 r876 报告当时也是 UTF-8 环境。本波未改 r876 任何代码。
- 既有测试改动（均因新功能导致的断言同步，不放松语义）：
  - tab 数 `role="tab"` 9→12：`test_gui_ai_transparency_r810.py`、`test_gui_model_accuracy_r816.py`、`test_ux_frontdoor_r877.py`、`test_gateway_wiring_r825.py`。
  - 数字刷新：`test_gui_model_accuracy_r816.py`（groups 加 `single_model`、吞吐新值、GT v2/单模型数字、kimi 行集合）、`test_gui_refresh_r838.py`（refresh=r892、rows 23→43、groups、吞吐新值 + w24/w32、新数字）、`test_gui_ai_transparency_r810.py`（overview 新口径 + 首屏/接入指引新数字）。

---

## 5. 真浏览器（Edge headless + CDP，隔离副本，mock 模式）

- 脚本：`reports/fusion/qa/ui_wave2_r892_verify.mjs`；结果 `reports/fusion/qa/UI_WAVE2_r892_browser.json`；截图 `reports/fusion/qa/ui_wave2_r892_shots/`（9 张）。
- 环境：`D:\XHHinfo\tmp\r892_browser\root`（从 r884_browser root 复制 + 同步本波 `app/`、`src/`、`ui/`、`configs/`、`rules/` + `data/benchmark56`、`data/benchmark_risk_r785`；`.env` 空 → mock；**不碰真实仓库配置**），服务 `python src/main.py serve --port 8156`。
- **45/45 passed**；Edge `159.0.4402.55`；`pageErrors=0`、`consoleErrors=0`；1440×900 + 390×844。
- 覆盖（逐条见 JSON）：
  - 入口：12 tab；costPill「本次 est. … · 累计 est. …」。
  - 多模型：列表/默认迁移 → 添加（custom + example.invalid + 真 Key）→ 列表「已配置 · ***」、**页面 HTML/输入框不含 Key 明文**、API 无 Key → 三列计数（识别 2/风险 2/统筹 1）→ 取消/勾回「统筹调度AI」→ 真点「测试」（连接失败中文提示，200 ok:false）→ 编辑（Key 留空 placeholder「已保存，留空不改」、保存后 has_key 仍 true、不回显）→ 删除 confirm 文案含「API Key 与全部用途将一并撤销」→ 列表/接口/Key 消失。截图 `1440_settings_profiles.png`。
  - 偏好：默认值 → 改 4 项保存 → 服务端落值 → accuracy n=0「暂时无法估算」且无假百分比 → 刷新无错 → 恢复默认（含 accuracy_optin 关闭、估算未开启）→ 截图 `1440_settings_prefs.png`。
  - 评测：plan 显示预计费用/耗时；初始 Start 禁用；切 risk71→n 含 71、切回 bbox56→含 56；勾 mock → Start；真 r878 引擎 n=8 → 结果含 AP50/建议并发/预警滞后/费用 est./p50·p95、mock 自检警示、进度 8/8；截图 `1440_benchmark_result.png`。
  - 思考过程：点样例跑 mock 图片分析 → trace 页 `#thinkingBox` 四段齐全（模型 routing、判官三态、证据/guard、失败/降级）+「不是模型的原始思维链」+ mock 说明；`#traces` 执行记录仍在；截图 `1440_trace_thinking.png`。
  - 视频：页面内 fetch `/r892_demo.mp4` → 注入 `#fileInput` → 点运行 → 进度「1FPS 视频分析中…」→ 结果「视频分析结果 / 时间线 / measured_fps / 逐帧记录 / 1 FPS 采样粒度」+ 模拟帧警示 + 缩略图可加载 + trace 的视频思考块；截图 `1440_video_result.png`。
  - 记录 + PDF：列表 ≥1 条 → 打开回结果页（headline/Risks、`#dlPdf` enabled）→ 页面 `fetch /api/report/<id>/pdf` 得 200 `application/pdf` >1000B（真 Edge PDF）；截图 `1440_records.png`。
  - 监控流：模板含海康/大华/宇视/TP-LINK/通用；密码不回显/不落盘文案；URL=本机 http-file → 测试连接成功（160×120）→ 抓帧预览 naturalWidth>0 → 采集（请求 6 帧，3 秒视频抓到 3 帧）完成：进度 3/3、落后实时、时间线（空事件也有边界文案）、逐帧记录、模拟帧警示；截图 `1440_stream_result.png`。
  - 手机：390×844 设置页无横向溢出；截图 `390_settings_profiles.png`。

---

## 6. 真 GLM 评测（真仓库，真 .env 模型；非 mock）

- 真仓库服务 `python src/main.py serve --port 8157`（`backend.mode=api, model=glm-4v-flash`）；`POST /api/benchmark/run {dataset:"bbox56", n:8, workers:8, confirm:true}`，job `48ce0a1f2fd6`。
- 结果（证据 `reports/fusion/qa/ui_wave2_r892_real_benchmark_glm8.json`、`reports/benchmark_r892/48ce0a1f2fd6_bbox56.json`）：6.1s 完成 8/8，无失败；**AP50 0.0（TP 0 / GT 60；preds 11；parse_rate 1.0）**；延迟 mean 3.7s / p50 3.989s / p95 4.791s；**建议并发 6**；**预警滞后 p50 4.05s / p95 5.00s**（未饱和）；费用 est. **$0.0**（GLM 免费档，价格表 `free_tier`）；墙钟 5.03s。
- 台账：`/api/cost/summary` → execution.calls=1、prompt 8000 / completion 6000、est $0.0、budget ok（$0/0.5）；`reports/cost_ledger_r885.jsonl` 末尾新增 1 行（模型未回传 usage 时按估算 token 记账，台账里 `est_cost_usd=0.0` 因 glm 免费）。
- 说明：这是 1 个 n=8 小档 + 1 个模型，**不是准确率结论**；risk71 真模型未跑（mock 自检通过）。

---

## 7. 文件清单

| 文件 | 说明 |
| --- | --- |
| `app/server.py` | +约 1.3k 行：r892 路由（profiles/preferences/cost/accuracy/benchmark/video/stream/records/pdf）、`make_benchmark_llm_call`、`_import_src_r892`、`_R892_FALLBACK_VIDEO_PROMPT`；MODEL_ACCURACY_STATIC 数字刷新（23→43 行、5 组）；AI_OVERVIEW_STATIC 重写。 |
| `ui/index.html` | +约 1.4k 行：3 个新 tab/panel、`#thinkingBox`、`#videoBox`、`#profilesBox`、`#prefsBox`、`#accuracyCard`、`#costPill`、`#dlPdf`、`r892` JS 函数族 + `bindR892()` + CSS；首屏/接入指引数字刷新。 |
| `tests/test_ui_wave2_r892.py` | 新，14 用例。 |
| `tests/test_gui_ai_transparency_r810.py` / `test_gui_model_accuracy_r816.py` / `test_gui_refresh_r838.py` / `test_gateway_wiring_r825.py` / `test_ux_frontdoor_r877.py` | 断言同步：tab 数 9→12；数字刷新（groups/rows/吞吐/overview/首屏）。 |
| `reports/fusion/qa/UI_WAVE2_r892.md` | 本报告。 |
| `reports/fusion/qa/ui_wave2_r892_verify.mjs` + `UI_WAVE2_r892_browser.json` + `ui_wave2_r892_shots/*.png` | 真浏览器 45 项 + 9 截图。 |
| `reports/fusion/qa/ui_wave2_r892_real_benchmark_glm8.json` | 真 GLM 评测 n=8 证据。 |
| `reports/fusion/qa/ui_wave2_r892_pytest.txt` | 回归输出存档。 |
| `reports/benchmark_r892/48ce0a1f2fd6_bbox56.json`、`reports/cost_ledger_r885.jsonl` | 真评测结果 / 台账（运行时产物，新增）。 |

---

## 8. 未做 / 边界（如实）

1. **多模型档案未接入在线 analyze 调度候选**：r884 的候选 = `load_llm_settings()` + registry；`model_profiles_r888` 只用于管理 + `/test` + benchmark 的 `profile_id`（后端支持，**评测 UI 当前只跑「当前生效模型」或 mock 自检，没有档案下拉**）。多模型区已有显著提示，不宣称已生效于主链。
2. **真模型评测只跑了 bbox56 n=8 × 1 个模型**；risk71 真模型、16/32/56 档未真跑（mock 自检覆盖流程）；未验证大 n 的限流/耗时。
3. **花费口径**：`/api/analyze` 的 r884 `routing_log` 不含 token usage，**在线分析不记台账**；「本次」= 最近一次真实评测计量（服务进程内存），「累计」= 本地 ledger（当前只有评测写入）。`max_cost_usd_per_execution` 只展示 `check_budget` 状态，**没有在评测运行中逐次调用前拦截**（r885 预算门未接进 r878/r887 运行器）。
4. **视频**：不写 `reports/sessions`（不进「我的分析记录」）；浏览器走查为 mock 帧；真模型视频（含 glm 0.6 FPS）未在本轮真跑；120 帧上限，无取消按钮（轮询期间只能等）。
5. **监控流**：只用本机 HTTP 视频（http-file）验证全链路；**未连真实 RTSP/大华/海康摄像头**（无设备，未验证品牌模板真机 RTSP 路径/鉴权/编码）；采集=先抓 N 帧再分析（采集阶段进度不细）；停止只在分析阶段逐帧生效；≤60 帧；RTSP 需本机 OpenCV/ffmpeg。
6. **PDF**：真 Edge 出过 1 份（约 200KB，200 application/pdf）；浏览器只验证「按按钮存在+enabled」与页面 `fetch` API，未双击 `window.open` 新窗口流程（headless 多 tab）；依赖本机 Edge。
7. **准确率自评**：只验证 n=0 分支；真实 `events.sqlite3` 复核样本仍为 0；`inspect_sources` 在真库上未跑（只在 tmp/空库）。
8. **数字刷新**：按 r883 canonical 更新了 bbox/风险/吞吐/单模型/glm 行；r883 的 D 类文档（README/SOFTWARE_README/MODEL_ACCESS/UX_CONTENT/GOALS/HANDOFF）**不在本波范围，未改**；部分「在线主链完整度 ≈60%」措辞沿用 r883（完成度 62% 是团队自评，两者已分开写）。
9. 未 commit；运行 `tests/` 时仅改本报告列出的测试断言；`tests/test_evolution_gate.py`、`tests/test_gui_a11y.py` 的 M 状态不是本波改动（其它 agent）。
10. 真 webhook / 通知触发、`MainpathOrchestrator` 回放状态机、告警升级等仍按 r884 §8 未接，本波未动。

---

## 9. 复现

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
$env:PYTHONIOENCODING='utf-8'
# 新测
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests\test_ui_wave2_r892.py

# 浏览器走查（隔离副本 mock；先起 8156）
#   D:\XHHinfo\tmp\r892_browser\root 已建好；或从 r884_browser\root 复制后同步本波 app/src/ui/configs/rules + data/benchmark*
cd D:\XHHinfo\tmp\r892_browser\root
D:\XHHinfo\projects\lab-safety-agent-v0.1\.venv\Scripts\python.exe -X utf8 src\main.py serve --port 8156
# 另一窗口（bundled node）：
& 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' `
  D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\fusion\qa\ui_wave2_r892_verify.mjs

# 真 GLM 评测（真仓库，真 .env；约 6s / n=8；免费档）
#   python src/main.py serve --port 8157
#   POST http://127.0.0.1:8157/api/benchmark/run {"dataset":"bbox56","n":8,"workers":8,"confirm":true}
#   → GET /api/benchmark/jobs/<job_id> 轮询到 done；证据已存 ui_wave2_r892_real_benchmark_glm8.json
```
