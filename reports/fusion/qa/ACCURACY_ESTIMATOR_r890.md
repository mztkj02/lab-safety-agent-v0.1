# ACCURACY_ESTIMATOR_r890 — 用你的反馈在本地估算这套配置的准确率

- 负责人：`accuracy-estimator-r890`（子任务）
- 日期：2026-12-21（Asia/Shanghai）
- 状态：**完成**（未 commit；未改 `app/server.py`、`ui/index.html`、`src/llm.py`；UI 接线待 wiring）
- 一句话：**默认关、开了才在本地算；真实库当前 0 条人工复核 → 诚实输出 n=0 / 指标 null，不编数字；演示 fixture 展示 n>0 算法；全程无网络。**

## 1. 交付物

| 文件 | 大小/行数 | 说明 |
|---|---|---|
| `src/accuracy_estimator_r890.py` | 42.7 KB / 1041 行 | 标准库独立模块：opt-in、只读 SQLite 复核解析、Wilson 区间、本地估算、结果/标记写盘、CLI |
| `tests/test_accuracy_estimator_r890.py` | 44.0 KB / 999 行 | **45 passed**（约 1.2s）：opt-in/算法/来源/撤销/排除/只读/无网络/CLI |
| `docs/PRIVACY_r890.md` | 11.4 KB | 隐私声明：只有配置的模型 API 与可选通知 webhook 是出口；无遥测；反馈/复核/估算只存本地；opt-in 也不上传 |
| `docs/ACCURACY_ESTIMATOR_r890.md` | 24.5 KB | 方法/口径/输出/API/UI 接线/限制/测试 |
| `reports/fusion/qa/ACCURACY_ESTIMATOR_r890.md` | 本文件 | QA 报告 |
| `reports/accuracy_estimates_r890.json` | 426 B | **当前默认 opt-out 的「未开启」标记**：`optin:false`、`status:not_enabled`，无任何指标；开启并运行后原位覆盖为估算结果 |
| `reports/fusion/qa/accuracy_estimator_r890_real_n0.json` | 2.9 KB | 真实 `reports/events.sqlite3` 只读运行（内存假设 opt-in）：n=0，指标 null；含 `sources_checked` |
| `reports/fusion/qa/accuracy_estimator_r890_demo.json` | 3.6 KB | **合成演示**（12 条复核；`evidence_note` 标注非真实数据）：n=12，精确率 66.7%，纠正率 33.3% |
| `reports/fusion/qa/accuracy_estimator_r890_diagnose.json` | 1.7 KB | 本机 feedback/review 数据只读探查输出（18:12） |
| `reports/fusion/qa/accuracy_estimator_r890_pytest.txt` | 204 B | `45 passed in 1.15s` 原始输出 |

`configs/ux_preferences.json`：**已有** `accuracy_optin:false`、`_notes.accuracy_optin`、无遥测 `_disclaimer`（prefs-cost-r885 落盘，并已把 `accuracy_optin` 纳入 `src/preferences_r885.py` DEFAULTS/PREF_KEYS）。本任务只读校验，**未修改**。

## 2. 用户需求逐条对照

| 用户/lead 要求 | 实现 | 证据 |
|---|---|---|
| **让用户自己选择**是否用「他做出来的反馈」分析整体准确率 | `accuracy_optin` 默认 `false`；`is_optin` 只认显式布尔 `True`（fail closed）；`set_optin(bool)`/CLI `on/off`；设置页 checkbox 的接线清单见 docs §9 | `test_shipped_preference_defaults_off`、`test_is_optin_requires_explicit_boolean_true`、`test_set_optin_preserves_other_keys_and_roundtrips` |
| 只有 opt-in 才计算；opt-out 返回 None /「未开启」 | `estimate_accuracy` 在读库前返回 `None`；`load_estimate` 关闭时返回 `None`；CLI `run` 只写未开启标记（无指标、不打开库） | `test_opt_out_returns_none_and_does_not_touch_db_or_output`（monkeypatch 读库即报错）、`test_opt_out_cli_run_writes_not_enabled_marker_without_metrics`、`test_load_estimate_fails_closed_when_off` |
| **记录本地显示，不上传云端** | 结果只写本地 `reports/accuracy_estimates_r890.json`；模块不 import 任何网络库；不调模型 API | `test_module_imports_no_network_libraries`（AST 导入白名单）、`test_estimate_does_not_open_sockets`（socket/urlopen 调即抛错） |
| 探明本机真实可用的反馈/复核数据（只读） | `diagnose`：events 7（全 simulated）/ event_reviews 0 / human_review_actions 0；memory/cases 55 全 `auto_dev_loop`（不计）；review_ledger 仅 149B 无复核；review_queue 2955 行无结论 | `reports/fusion/qa/accuracy_estimator_r890_diagnose.json`、`..._real_n0.json` 的 `sources_checked`；docs §3 |
| 估算方法透明：精确率、纠正率、漏报不可测、per-type + n、n<10 警告、Wilson CI | `auto_precision=confirm/n`；`correction_rate=(reject+change)/n`；改类型归原始类型；`missed_detections.estimable=false`；`per_type[]` 带 n/CI/sample_warning；`ci` Wilson 95% | `test_fixture_estimate_overall_and_per_type`、`test_change_types_attributed_to_original_type`、`test_wilson_reference_values`、`test_sample_warning_threshold_per_type_and_overall`、`test_no_reviewed_data_shape` |
| 输出 `{optin, n_reviewed, auto_precision, correction_rate, per_type, ci, note}` | 全部字段 + `n_confirmed/n_rejected/n_changed_type`、`min_n`、`sample_warning`、`warning`、`missed_detections`、`diagnostics`、`sources_checked`、`generated_at` | `test_result_json...`（见 `test_fixture_estimate_overall_and_per_type` 末段）；`..._demo.json`、`..._real_n0.json` |
| 结果写 `reports/accuracy_estimates_r890.json` | `write_estimate` 原子写；默认路径即该文件；当前为默认 opt-out 的未开启标记；opt-in 后覆盖为结果 | `test_write_estimate_is_atomic_and_creates_parent`、`test_estimate_write_false_does_not_create_output`；文件本身 |
| 隐私声明：除配置的模型 API 调用（和可选通知 webhook）外不上传；无遥测；反馈/复核/估算只存本地；上传图片只发配置的 base_url；本地模型不出本机；opt-in 估算也不上传 | `docs/PRIVACY_r890.md`（承诺、数据清单、数据流、控制、自查、边界） | 文档 §0–§3；代码/测试佐证见上 |
| 测试：关→不算；开→mock 数据算 precision/correction/per-type/CI；无网络；读真实库只读 | 45 tests；含临时 SQLite fixture、真实库只读（SHA256 前后一致）、`_connect_ro` 写报错 | `accuracy_estimator_r890_pytest.txt` |
| 报告：方法、口径限制、UI 之后怎么接 | docs/ACCURACY_ESTIMATOR_r890.md §4–§5、§9、§10；本报告 §5–§8 | 文档 |

## 3. 真实数据探查（18:12，只读）

`python src/accuracy_estimator_r890.py diagnose --json`：

| 来源 | 实测 | 用途 |
|---|---|---|
| `reports/events.sqlite3` / `events` | 7 条，全部 `simulated`，无 reviewer | 唯一判定来源；当前 0 条已复核 |
| `.../event_reviews` | 0 | — |
| `.../human_review_actions` | 0 | — |
| `memory/cases.json` | 55 条，reviewer 全 `auto_dev_loop`（human_like=0） | **不计**：是标注纠错/漏报经验，且非人工 |
| `reports/review_ledger/` | 5 文件共 149 字节（仅 bindings.json 149B；ledger.jsonl 0B） | **不计**：同一批复核的哈希镜像，会重复 |
| `reports/review_queue.jsonl` | 2955 行检测候选（无复核结论） | 不计 |
| `configs/experiences*` / `reports/feedback*` | 不存在 | — |

→ 真实 opt-in 运行结果：`status="no_reviewed_data"`、`n_reviewed=0`、`auto_precision=null`、`correction_rate=null`、`per_type=[]`、`ci.*=null`、`warning="尚无已复核样本，无法估算"`、`note` 含「本地估算、非独立验收」。**没有为了好看而填数。**

> `reports/events.sqlite3` 是活库：测量期间曾被其它进程在 18:11 触碰（计数仍 7/0/0，哈希变化）。估算器自身只读：脚本前后 SHA256 一致（`9137D141…61A95` → 同）；测试里也有独立断言。

## 4. 演示 fixture 的结果（合成，不是真实反馈）

`reports/fusion/qa/accuracy_estimator_r890_demo.json`（12 条合成 `human_review_actions`，8 confirm / 2 reject / 2 change-types）：

| 原始风险类型 | n | 确认 | 驳回 | 改类型 | 精确率（Wilson 95% CI） | 标记 |
|---|---:|---:|---:|---:|---|---|
| ppe_missing | 9 | 7 | 1 | 1（→reagent_management） | 77.8%（45.3%–93.7%） | 样本太少，仅供参考 |
| reagent_management | 2 | 1 | 1 | 0 | 50.0%（9.5%–90.5%） | 样本太少，仅供参考 |
| spill_or_obstruction | 1 | 0 | 0 | 1（→ppe_missing） | 0.0%（0.0%–79.3%） | 样本太少，仅供参考 |
| **总体** | **12** | **8** | **2** | **2** | **66.7%（39.1%–86.2%）**，纠正率 33.3%（13.8%–60.9%） | 总体 n≥10 不警告 |

`describe_result` 实测文本：`已复核 n=12：确认 8，驳回 2，改类型 2` / `自动判定精确率：66.7%（95% CI 39.1%–86.2%）` / `人审纠正率：33.3%（95% CI 13.8%–60.9%）` / 三行 per-type 均带「样本太少，仅供参考」/ 末两行「说明：本地估算、非独立验收…」「漏报：未被模型报告的风险无法从未复核数据估计…」。

## 5. 方法与口径（摘要）

- **分母**：当前有效的人工复核判定数，每个 event 最多 1 条（最新未撤销 verdict）。
- **判定动作**：`confirm`→confirmed；`reject`→rejected；`change-types`→changed_type（按不精确计）。
- **精确率** = confirmed / n；**纠正率** = (rejected + changed_type) / n；n>0 时两者和为 1。
- **per-type** 归到**模型原始报告的 risk_type**（`before_json.risk_type`），改类型不改归属。
- **来源优先级**：`human_review_actions`（权威，撤销/note/resolve 语义完整）→ `event_reviews` 兜底（只对无 HRA verdict 的事件；倒序跳过 note/resolve，遇 undo 停）→ `events` 兜底（仅无任何 review 行时；reviewer+reviewed_at+confirmed/rejected）。同一事件跨表只计一次。
- **排除**：`simulated` 演示事件（`excluded_simulated`）；空复核人 / 自动复核人（`auto_dev_loop`、system/model/llm/bot…，`excluded_auto_reviewer`）；`note`/`resolve` 不是 verdict；undo 不计。
- **CI**：95% Wilson（`statistics.NormalDist` 的 z=1.9599639845…，闭式），总体与每类分别给 `{point, low, high}`；n=0 → null。
- **样本量**：`min_n=10`；n<10（总体或每类）→ `sample_warning=true` +「样本太少，仅供参考」；n=0 →「尚无已复核样本，无法估算」。
- **漏报**：`missed_detections.estimable=false`，固定解释「未被模型报告的风险无法从未复核数据估计…不包含漏报率/召回率」。
- **不变量**：n = confirmed+rejected+changed_type = Σ per_type.n；0≤low≤point≤high≤1；总体比例和=1（n>0）。

## 6. 验证记录

1. **测试**：`python -m pytest tests/test_accuracy_estimator_r890.py -q` → `45 passed in 1.15s`（原始输出：`accuracy_estimator_r890_pytest.txt`）。
2. **语法**：`python -m py_compile src/accuracy_estimator_r890.py tests/test_accuracy_estimator_r890.py` → OK。
3. **只读**：`test_db_is_not_modified_and_ro_connection_cannot_write`（fixture 哈希前后相同、`_connect_ro` 执行 UPDATE 抛 `sqlite3.OperationalError`、无 journal 残留）；`test_real_workspace_db_read_only_and_sources`（真实库只读、哈希不变）；手工运行前后 `events.sqlite3` SHA256 均为 `9137D14143D25EDF159C3F40DD118AE466358E65CA39EC7AE56964943C161A95`。
4. **无网络**：`test_module_imports_no_network_libraries`（AST：仅 `argparse/json/math/os/re/sqlite3/sys/tempfile/collections/datetime/pathlib/statistics/typing/__future__`；无 urllib/requests/httpx/http/socket/subprocess…；源码无 urlopen/requests.get/socket.socket 调用）；`test_estimate_does_not_open_sockets`（运行期把 `socket.socket`、`create_connection`、`urllib.request.urlopen` 换成抛错函数仍成功）。
5. **opt-out 不读库**：`test_opt_out_returns_none_and_does_not_touch_db_or_output`；CLI `run` 未开启时只写 `{optin:false,status:not_enabled}`（无 `n_reviewed/auto_precision/per_type`），且不创建缺失的 DB。
6. **真实默认状态**：`configs/ux_preferences.json` → `accuracy_optin=false`；`reports/accuracy_estimates_r890.json` → 未开启标记（8 行，426B）；未开启时运行 CLI `run` 不改库。
7. **演示证据**：`..._demo.json`（`generated_from:"demo_fixture_only"`、`evidence_note` 标注合成）；真实证据 `..._real_n0.json`（`evidence_note` 说明内存假设 opt-in，仓库默认仍 false）。
8. **未改敏感文件**：`app/server.py`、`ui/index.html`、`src/llm.py` 未由本任务修改；`configs/ux_preferences.json` 由 prefs-cost-r885 落盘，本任务未改；未 commit。

## 7. UI 接线清单（后续 wiring，详见 docs §9）

1. **设置 checkbox**（一个）：`用我的复核反馈在本机估算这套配置的准确率`，副文案「只在本机计算，不上传云端；默认关闭」；读 `is_optin(prefs)`；改 → `POST` → `set_optin(enabled)`（或 `preferences_r885.update`）；非布尔 400；关闭时建议 `clear_estimate()`。
2. **结果卡**：`GET /api/accuracy/estimate?refresh=0|1`：未开启 → `{optin:false,status:"not_enabled",message}`（无指标）；已开启 → `estimate_accuracy(prefs)`（refresh=1）或 `load_estimate(prefs) || estimate_accuracy(prefs)`；直接返回 JSON + `card: describe_result(result)`。
3. **卡片必须显示**：`n_reviewed`、精确率+95% CI、纠正率+95% CI、`per_type` 列表（带 n 与「样本太少，仅供参考」）、`generated_at`、`note`（含「本地估算、非独立验收」）、`missed_detections.reason`（漏报不可估计）。`n=0` 显示「已开启，但还没有人工复核记录（n=0），暂时无法估算」，**不要显示 0%/100%**。
4. **不要**：放进 `/api/settings`（LLM 配置接口）；页面加载自动开启；把估算结果拼进 LLM 提示词；给估算加遥测/上报；前端自己另算一套数字。
5. 实现在 `app/server.py` 的新路由时按现有 `jsonify`/`error_payload` 约定；本子任务未改 server。

## 8. 口径限制与风险（必须在 UI/报告保留）

- **漏报不可估计**：没有模型未报告风险的数据；不能宣称「准确率/召回率 X%」。
- **非独立验收**：复核人=使用者；复核子集非随机（可能偏向可疑/高风险项）；选择偏差与复核人偏差不会因 n 变大而消失。
- **当前 n=0**；演示 n=12 的 CI 已宽到 39.1%–86.2%，且三类全部 n<10。真实使用初期应只作参考。
- 改类型按「不精确」计；`resolve`/`note` 不算确认；`simulated` 与自动复核人排除。
- 一个事件只取最新有效 verdict；撤销按 `undone_at`/`undo` 语义；旧式 `event_reviews` 与 `events` 兜底仅用于无 HRA 行的事件。
- 快照不自动刷新；`generated_at` 可核对。不按严重度加权、不跨配置比较。
- Wilson 只刻画抽样波动，不修正偏差。

## 9. 未做 / 遗留

- **UI/路由接线未做**（按分工，避免改 `server.py`/`ui/index.html`）；清单见 §7。
- **真实反馈样本仍为 0**：需要用户实际使用复核队列；`events.sqlite3` 是活库，其它 agent 的测试/服务可能触碰它（估算器只读）。
- 未 commit。
- 未实现「关闭时自动删旧结果」——`set_optin(false)` 只改开关；`load_estimate` 已 fail closed；建议 wiring 调 `clear_estimate()`；CLI `run` 未开启时会用未开启标记覆盖旧结果。
- 未做跨用户/云端基准、未做漏报估计、未做模型调用（按隐私需求禁止）。

## 10. 复现命令

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
python -m pytest tests/test_accuracy_estimator_r890.py -q          # 45 passed
python src/accuracy_estimator_r890.py status --json               # 当前 optin=false
python src/accuracy_estimator_r890.py diagnose --json             # 只读探查真实反馈来源
python src/accuracy_estimator_r890.py run                         # 未开启 → 只写未开启标记
# 若用户明确选择开启（会改 configs/ux_preferences.json → accuracy_optin=true）：
# python src/accuracy_estimator_r890.py on
# python src/accuracy_estimator_r890.py run --json
# python src/accuracy_estimator_r890.py off
```
