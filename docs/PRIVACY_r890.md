# 隐私声明（r890：本地准确率估算）

> 适用：LabScope v0.1 的「用你的反馈估算这套配置准确率」功能（`src/accuracy_estimator_r890.py`），以及交付给用户使用的应用运行时数据流。
> 版本：r890 · 2026-12-21 · 未 commit 工作区文档。

## 0. 一句话

**除你自己配置的模型 API 调用（以及你主动开启的通知 webhook）外，本项目不上传任何数据到云端。**
没有遥测、没有使用统计、没有云端同步；反馈、复核、准确率估算只存在本机。准确率估算是**可选开启（默认关）**的，开启后也只在本机读库、本机计算、本机写文件、本机显示，**不发起任何网络请求**。

## 1. 项目级承诺

| # | 承诺 | 说明 |
|---|------|------|
| 1 | 仅两类数据出口 | ① 你配置的模型 API 调用（发送到 `configs/llm_config.json` / 设置里填写的 `base_url`）；② 你主动开启并填写 URL 后的通知 webhook（`notify_enabled=true` 且 `notify_webhook` 非空，默认关且为空）。除此之外不上传用户数据。 |
| 2 | 无遥测 / 无统计上报 | 不接入第三方分析、埋点、广告、崩溃上报、使用统计 SDK；没有「匿名使用数据」开关。 |
| 3 | 反馈 / 复核 / 准确率估算只存本地 | 复核动作写 `reports/events.sqlite3`、`reports/review_ledger/`，经验案例写 `memory/cases.json`，估算结果写 `reports/accuracy_estimates_r890.json`。都不会被上传。 |
| 4 | 图片只发给用户配置的 `base_url` | 分析时随模型请求发送的图片/提示词只发往你配置的模型服务地址；使用本地模型（如 Ollama）时不出本机。 |
| 5 | 准确率估算 opt-in 且纯本地 | `configs/ux_preferences.json` → `accuracy_optin` 默认 `false`；只有显式布尔 `true` 才计算。计算过程为本地 SQLite 只读 + 纯算术，不调模型、不发请求、不写云端。 |
| 6 | 估算不「投喂」给模型 | 估算器不读取、不调用任何模型 API；估算结果文件不会被拼进给 LLM 的提示词（本模块无此代码路径）。 |

**范围说明**：以上约束针对应用运行时（用户使用的设置、分析、复核、反馈、估算链路）。仓库 `scripts/` 下的开发者/研究脚本（例如构建公开数据集的抓取脚本、git 推送脚本、离线评测脚本）不随应用运行，不属于本声明的运行时范围；它们不是准确率估算链路的一部分，也不会读取 `reports/accuracy_estimates_r890.json` 去上传。

## 2. 数据清单（r890 相关）

| 数据 | 本地位置 | 何时写入 | 会出本机吗 |
|---|---|---|---|
| 复核动作（确认 / 驳回 / 改类型 / 备注 / 处置）与事件状态 | `reports/events.sqlite3`：`events`、`event_reviews`、`human_review_actions` | 你在复核队列点按钮或提交反馈时 | 否 |
| 复核哈希链镜像（防篡改审计） | `reports/review_ledger/*.jsonl`（含 `bindings.json`） | 每次复核 / 撤销 / 反馈后追加 | 否 |
| 经验 / 纠错案例 | `memory/cases.json` | 复核 / 反馈后由自进化桥写入 | 否（仅本机经验库使用） |
| 准确率开关 | `configs/ux_preferences.json` → `accuracy_optin` | 设置页勾选，或 CLI `on` / `off`；默认 `false` | 否 |
| 准确率估算结果 | `reports/accuracy_estimates_r890.json` | 仅当 `accuracy_optin=true` 且运行估算时；opt-out 时运行 CLI 只写「未开启」标记（无任何指标） | 否 |
| 模型 API 请求：图片 / 提示词 / 被分析内容 | 用户配置的模型服务 `base_url` | 每次分析、测试连接等模型调用 | **是**，仅发往你配置的 `base_url` |
| 通知 webhook 消息 | 用户填写的 webhook URL | 仅 `notify_enabled=true` 且 URL 非空且事件触发时（默认关） | **是**，仅发往你填的 webhook；不含估算结果 |

说明：模型 API 调用本身（按用户要求）需要把待分析的图片/文本发给所选模型；如果 `base_url` 是云端服务商，数据会到该服务商，受其隐私政策约束；如果指向本机/局域网模型，则不出本机。通知 webhook 默认关闭，且与准确率估算无关。

## 3. 准确率估算的数据流（r890）

### 3.1 未开启（默认）

1. 读 `accuracy_optin`：**只有显式布尔 `true` 才算开启**。缺失、`false`、字符串 `"true"`、数字 `1`、文件损坏、文件不存在 → 一律按关闭处理（fail closed）。
2. `estimate_accuracy(prefs)` 在**打开复核库之前**返回 `None`：不读 `events.sqlite3`、不读 `memory/cases.json`、不列 `review_ledger`、不写任何估算文件。
3. `load_estimate()` 在关闭时也返回 `None`：即使磁盘上残留旧结果，也不会在界面展示。
4. CLI `python src/accuracy_estimator_r890.py run` 在关闭时只写一个「未开启」标记 JSON（`optin:false`、`status:"not_enabled"`、说明文字），**不含 `n_reviewed` / 精确率 / 纠正率 / per_type / CI 任何指标**，并且不打开数据库。

### 3.2 已开启

1. **只读**打开 `reports/events.sqlite3`：SQLite URI `file:...?mode=ro` + `PRAGMA query_only=ON`，不会建表、不会写入、不修改 mtime 内容；读取 `human_review_actions` / `event_reviews` / `events` 中的人工复核判定。
2. 只读 `memory/cases.json` 和 `reports/review_ledger/` 目录，用于「还探查到哪些本地反馈来源」的**计数**；这两者不进入精确率/纠正率计算（原因见 `docs/ACCURACY_ESTIMATOR_r890.md`）。
3. 全部统计在内存中完成：按原始风险类型分组、算比例、Wilson 区间。
4. 只写一个本地文件：`reports/accuracy_estimates_r890.json`（先写同目录临时文件、`fsync`、`os.replace` 原子替换）。
5. 结果文件**包含**：schema、生成时间、opt-in 标志、`n_reviewed` / `n_confirmed` / `n_rejected` / `n_changed_type`、`auto_precision`、`correction_rate`、每类 `per_type`（含 n、CI、样本量警告）、`ci`、`note`、`missed_detections`、排除计数 `diagnostics`、`sources_checked`（相对路径 + 计数/字节数/文件大小；`memory/cases.json` 的来源直方图可能包含本机复核人名称计数）、采样阈值 `min_n`。
6. 结果文件**不包含**：证据原文、图片、复核备注、`event_id`、样本文件名、API Key、`notify_webhook`、原始复核逐条记录；也不复制原库内容。
7. **不联网**：模块仅导入标准库 `argparse / json / math / os / re / sqlite3 / sys / tempfile / collections / datetime / pathlib / statistics / typing`（测试用 AST 断言，禁止 `urllib`、`requests`、`httpx`、`http`、`socket`、`subprocess` 等）；运行期测试把 `socket.socket`、`socket.create_connection`、`urllib.request.urlopen` 换成「一调用就报错」，估算仍正常完成。

### 3.3 数据生命周期

- 本地文件由你控制：删除相应文件即删除该数据；没有云端副本，因此不需要「云端删除」。
- `set_optin(false)` 本身不会自动删除旧结果文件（只改开关）；此后 `load_estimate` 不再返回它。建议 UI 在关闭时调用 `clear_estimate()`，CLI 再次 `run` 会用「未开启」标记覆盖旧指标。
- `clear_estimate()` 只可能删除 `reports/accuracy_estimates_r890.json`，永不触碰复核数据库。
- `reports/events.sqlite3`、`memory/cases.json` 等由各自的模块管理（例如 `retention_days` 清理策略）；估算器只读它们，不清理、不迁移。

## 4. 用户如何控制

| 操作 | 入口（当前） | 说明 |
|---|---|---|
| 查看开关 | 设置页 checkbox（待 wiring 接入）；或 `python src/accuracy_estimator_r890.py status [--json]` | 默认 `false` |
| 开启 / 关闭 | 设置页 checkbox；或 `python src/accuracy_estimator_r890.py on` / `off`；代码 `set_optin(bool)` | 只写 `configs/ux_preferences.json` 的 `accuracy_optin`（与 `updated_at`），保留其它键与 `_notes` / `_disclaimer` |
| 立即估算并本地显示 | `python src/accuracy_estimator_r890.py run [--json]`；或 `estimate_accuracy(prefs)` | 仅在开启时计算并写本地结果 |
| 删除已有本地估算 | `clear_estimate()` 或手动删除 `reports/accuracy_estimates_r890.json` | 不影响复核记录 |
| 只读查看本地有哪些反馈数据 | `python src/accuracy_estimator_r890.py diagnose [--json]` | 不计算准确率、不写文件 |
| 换配置 / 换模型 | 不影响本开关 | 开关属于本机、本用户偏好，存 `configs/ux_preferences.json` |

> `accuracy_optin` 已同时登记在 `src/preferences_r885.py` 的 `DEFAULTS` / `PREF_KEYS` 与 `configs/ux_preferences.json`（`_notes.accuracy_optin` 已有中文说明）。本模块不依赖该文件，可独立读取；两种写法读到的都是同一个布尔字段。

## 5. 如何自查（可复现）

```powershell
# 1) 45 个测试：包含 opt-out 不读库、只读不改库、无 socket、无网络库 import、真实库只读
python -m pytest tests/test_accuracy_estimator_r890.py -q

# 2) 只读探查本机真实反馈/复核数据（不计算、不写文件、不联网）
python src/accuracy_estimator_r890.py diagnose --json

# 3) 查看开关与结果文件状态
python src/accuracy_estimator_r890.py status --json
```

对应测试（均在本仓库测试文件中）：
`test_opt_out_returns_none_and_does_not_touch_db_or_output`、
`test_opt_out_cli_run_writes_not_enabled_marker_without_metrics`、
`test_load_estimate_fails_closed_when_off`、
`test_db_is_not_modified_and_ro_connection_cannot_write`、
`test_real_workspace_db_read_only_and_sources`、
`test_module_imports_no_network_libraries`、
`test_estimate_does_not_open_sockets`。

## 6. 边界与例外（不夸大承诺）

- **你配置的模型 API** 是常规数据出口：待分析图片、提示词以及按功能附带的分析上下文会发到 `base_url`。如果它是云端服务，数据离开本机；这是使用云端模型不可避免、也是需求允许的例外。把 `base_url` 指向本机模型（Ollama 等）则不出本机。
- **你主动开启的通知 webhook** 是第二个出口（默认关且为空）；它只发通知消息，不读取/不附带准确率估算文件。
- **本地磁盘/系统备份**：如果用户自行把项目目录放进云盘、开启系统备份或把文件发给别人，那不属于应用行为，本应用无法控制；建议不要把含复核记录/估算的目录同步到云端。
- **同机其他用户/进程**：单机单人应用，本地文件按操作系统默认权限保存，未额外加密；共享电脑上请自行保护账户与目录权限。
- **开发者脚本**：`scripts/` 下离线数据构建/评测/发布脚本可能访问公开数据源或 git 远端，但不在运行时链路内，也不读取本估算文件。
- **未来改动**：若其它模块新增网络出口或改动估算数据流，应同步更新本声明与对应测试；本声明的强验证范围是 r890 估算器及其直接读写的数据。

## 7. 变更记录

- **r890（2026-12-21）**：新增 `accuracy_optin`（默认 `false`）、本机只读估算器、`reports/accuracy_estimates_r890.json` 本地结果、未开启标记、本隐私声明与无网络/只读/opt-out 测试。未修改 `app/server.py`、`ui/index.html`、`src/llm.py`；未 commit。
