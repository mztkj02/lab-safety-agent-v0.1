# 本地准确率估算（r890）：用你自己的复核反馈，估算这套配置的自动判定准确率

> 模块：`src/accuracy_estimator_r890.py` · 测试：`tests/test_accuracy_estimator_r890.py`（45 passed）
> 本地结果：`reports/accuracy_estimates_r890.json` · 隐私声明：[`docs/PRIVACY_r890.md`](PRIVACY_r890.md)
> QA 报告：[`reports/fusion/qa/ACCURACY_ESTIMATOR_r890.md`](../reports/fusion/qa/ACCURACY_ESTIMATOR_r890.md)

## 1. 它回答什么，不回答什么

**回答**：在*你自己的*人工复核反馈里，这套配置（当前模型/提示词/策略）报出来的告警中，有多少被确认、多少被驳回或改类型。给出总体与按原始风险类型的「自动判定精确率」「人审纠正率」、样本量 n、95% Wilson 置信区间，并明确标注样本量是否足够。

**不回答**：

- 不是召回率/漏报率——**没有被模型报告的风险，无法从未复核数据估计**；本估算只覆盖「已被人工复核的自动判定」。
- 不是独立验收：复核人就是使用者本人，且只统计被复核过的子集（有选择偏差），不能当作泛化准确率、不能替代盲测/验收。
- 不预测未来配置；换模型、换阈值、换提示词后需要重新积累复核样本。

所有输出都带固定说明：`本地估算、非独立验收`。

## 2. 开关与默认值

| 项 | 值 / 行为 |
|---|---|
| 偏好字段 | `configs/ux_preferences.json` → `accuracy_optin` |
| 默认 | `false`（关）；`preferences_r885.DEFAULTS` 同步为 `False` |
| 开启条件 | `is_optin(prefs)` 仅当 `prefs.get("accuracy_optin") is True`（**显式布尔 true**）；缺失、`false`、`"true"`、`1`、文件损坏 → 一律 False（fail closed） |
| 读取辅助 | `is_optin(prefs)` 接受 dict 或文件路径；`is_optin(None, path=...)` 读指定偏好文件 |
| 写入辅助 | `set_optin(True/False, path=...)` 原子写，只改 `accuracy_optin` 与 `updated_at`，保留其它键、`_notes`、`_disclaimer`；非布尔入参抛 `TypeError` |
| opt-out 行为 | `estimate_accuracy(...)` 返回 `None`，**不打开复核库、不读 cases、不写结果**；`load_estimate()` 返回 `None`；CLI `run` 只写「未开启」标记（无任何指标） |
| 命令行 | `python src/accuracy_estimator_r890.py on | off | status | run | diagnose` |

> `preferences_r885.py` 已把 `accuracy_optin` 纳入 `DEFAULTS` / `PREF_KEYS` / `_BOOL_KEYS`，`configs/ux_preferences.json` 也已带 `accuracy_optin:false`、`_notes.accuracy_optin` 与无遥测 `_disclaimer`（由 prefs-cost-r885 落盘）。本模块**不 import** `preferences_r885`，两种读法指向同一字段；`set_optin` 与 `preferences_r885.update({"accuracy_optin": ...})` 可互换。

## 3. 本地数据源探查（2026-12-21 18:12 实测，只读）

`python src/accuracy_estimator_r890.py diagnose --json` 的真实输出（摘要）：

| 来源 | 实际内容 | 可否用于本估算 |
|---|---|---|
| `reports/events.sqlite3` → `events` | **7** 条，全部 `status="simulated"`，无 `reviewer` / `reviewed_at` | 可（唯一判定来源），但当前 0 条已复核 |
| `reports/events.sqlite3` → `event_reviews` | **0** 条 | 当前无 |
| `reports/events.sqlite3` → `human_review_actions` | **0** 条 | 当前无 |
| `memory/cases.json` | **55** 条经验案例；`reviewer` 全部为 `auto_dev_loop`；语义是「标注纠错/漏报经验」（`original_risk_type` vs `correct_risk_type`），不是对某条自动 finding 的确认/驳回 | **否**（不计入；只做来源统计） |
| `reports/review_ledger/` | 5 个文件共 149 字节：`bindings.json` 149B，其余 4 个 jsonl 均 0B | **否**（同一批复核动作的哈希链镜像，计入会与 `human_review_actions` 重复） |
| `reports/review_queue.jsonl` | 2955 行检测候选（bbox/label/confidence），无复核结论 | **否**（是未复核的候选队列） |
| `configs/experiences*` | 不存在 | — |
| `reports/feedback*` | 不存在 | — |

**结论**：真实库当前 `n_reviewed = 0` → 指标为 `null`、`per_type=[]`、`status="no_reviewed_data"`、`warning="尚无已复核样本，无法估算"`；**不编造数字**。演示/测试用合成 12 条复核记录（见 §7 与 `reports/fusion/qa/accuracy_estimator_r890_demo.json`，文件内 `evidence_note` 明确标注「demo_fixture_only，非真实用户数据」）。

真实只读运行结果：`reports/fusion/qa/accuracy_estimator_r890_real_n0.json`（用内存 `{"accuracy_optin": True}` 只读真实库；**仓库默认配置仍是 `false`**，未改开关）。

## 4. 口径定义

对「已复核的自动 finding」逐条取**当前有效的人工判定**（每个 event 最多 1 条）：

| 人工动作 | 归类 `outcome` | 计入精确率分子？ | 计入纠正率分子？ |
|---|---|---|---|
| `confirm`（确认） | `confirmed` | 是 | 否 |
| `reject`（驳回 / 不是风险） | `rejected` | 否 | 是 |
| `change-types`（改类型） | `changed_type` | 否 | 是 |

- **自动判定精确率** `auto_precision = confirmed / n_reviewed`
- **人审纠正率** `correction_rate = (rejected + changed_type) / n_reviewed`
- 两者互补（`n>0` 时和为 1）；**改类型按「不正确」计**，因为原始风险类型报错了。
- `n_reviewed` 是「有效已复核判定」的条数（去重后的事件数，不是动作数）。
- **per-type 归到「模型原始报告的 risk_type」**：`change-types` 用 `before_json.risk_type`（例如把 `flammable_near_heat` 改成 `reagent_management`，仍归 `flammable_near_heat` 的精确率）；这样看的是「模型报某类时有多准」，而不是「人改为某类后有多准」。
- **漏报**：`missed_detections.estimable=false`，固定说明「未被模型报告的风险无法从未复核数据估计；……不包含漏报率/召回率」。未复核的 finding 也不进分母。

### 4.1 样本纳入与排除（按事件优先级）

1. **`human_review_actions`（权威）**：每个 event 取最新一条**未撤销**的 verdict（`confirm` / `reject` / `change-types`，兼容 `change_type` 等别名）。`note`、`resolve` 不是判定，不计数。撤销语义：`undone_at` 非空的动作不算；若它被撤销，上一个仍有效的 verdict 生效（`confirm → change-types → 撤销 change-types` = `confirmed`；只有一条 `confirm` 被撤销 = 不计）。`before_json.risk_type` 为原始风险类型。
2. **`event_reviews` 兜底（旧数据）**：仅用于**没有任何 `human_review_actions` verdict 行**的事件。倒序找第一个有效 verdict，跳过 `note` / `resolve`；遇到 `undo` 视为撤销、不计。
3. **`events` 兜底**：仅用于既无 HRA verdict 也无 `event_reviews` 行的事件；要求 `reviewer` 非空、`reviewed_at` 非空、`status ∈ {confirmed, rejected}`。`change-types` 依据 `finding_json.review_verdict=="change-types"` 或 `reviewed_risk_types` 非空；原始类型取 `finding_json.risk_type`。
4. **同一事件跨表只计一次**（优先级 1 > 2 > 3）。

**明确排除**并记入 `diagnostics` 计数：

- `excluded_simulated`：演示/模拟事件（复核前 `status=="simulated"`，或 finding `status=="simulated"`）——不是真实检测，默认不算。可用 `include_simulated=True` 打开（仅用于调试/演示）。
- `excluded_auto_reviewer`：空复核人，或自动化复核人（`auto_dev_loop`、`system`、`model`、`llm`、`bot`、`machine`、`script`，以及 `auto_*` / `system_*` / `bot_*` / `llm_*` / `model_*` / `script_*` 前缀，大小写不敏感）——不是人工反馈。
- `undo_actions`、`non_verdict_actions`、`unknown_actions`：只作审计计数，不进分母。

当前真实库全部 7 条为 `simulated` 且无复核，所以即使有人复核它们，也会被 `excluded_simulated` 挡掉，不会污染精确率。

## 5. 置信区间与样本量

- 方法：**Wilson score interval**，`level=0.95`（`z = NormalDist().inv_cdf(0.975) = 1.9599639845…`），不依赖正态近似在小样本下的糟糕表现；闭式实现，标准库 `statistics.NormalDist`。
- 总体：`ci.auto_precision`、`ci.correction_rate` 各为 `{point, low, high}`（6 位小数）；`n=0` 时为 `null`。
- 每个 `per_type[i].ci` 同结构（`auto_precision` / `correction_rate`）。
- 样本量阈值 `min_n=10`：`n<10` 时 `sample_warning=true`，`warning` 文案含 **「样本太少，仅供参考」**；`n==0` 时 `warning="尚无已复核样本，无法估算"`。总体与每类分别判定（总体 n≥10 不代表每个类型 n≥10）。
- CI 只反映抽样波动，**不消除选择偏差/复核人偏差**；n 很小时区间会很宽（例如演示数据 n=12 的精确率 66.7%，95% CI 39.1%–86.2%）。

参考值（可复算）：Wilson 95%：8/12 → (0.390622, 0.86188)；7/9 → (0.452589, 0.936775)；1/2 → (0.094531, 0.905469)；0/1 → (0.0, 0.793451)；0/10 → (0.0, 0.277533)；10/10 → (0.722467, 1.0)。

## 6. 输出

### 6.1 `reports/accuracy_estimates_r890.json`（开启并估算后）

```jsonc
{
  "optin": true,
  "status": "ok",                         // 或 "no_reviewed_data"（n=0）
  "n_reviewed": 12,
  "n_confirmed": 8, "n_rejected": 2, "n_changed_type": 2,
  "auto_precision": 0.666667,             // n=0 → null
  "correction_rate": 0.333333,            // n=0 → null
  "per_type": [
    {"risk_type": "ppe_missing", "n_reviewed": 9, "n_confirmed": 7, "n_rejected": 1,
     "n_changed_type": 1, "auto_precision": 0.777778, "correction_rate": 0.222222,
     "ci": {"auto_precision": {"point": 0.777778, "low": 0.452589, "high": 0.936775},
            "correction_rate": {"point": 0.222222, "low": 0.063225, "high": 0.547411}},
     "sample_warning": true, "warning": "样本太少，仅供参考（n=9<10）"}
    // … 按 n 降序、risk_type 字典序
  ],
  "ci": {"method": "wilson", "level": 0.95,
         "auto_precision": {"point": 0.666667, "low": 0.390622, "high": 0.86188},
         "correction_rate": {"point": 0.333333, "low": 0.13812, "high": 0.609378}},
  "min_n": 10, "sample_warning": false, "warning": "",
  "note": "本地估算、非独立验收：仅基于本机已人工复核的自动判定；未复核样本与漏报不在分母内，不能当作模型泛化准确率或验收结论。",
  "missed_detections": {"estimable": false, "reason": "未被模型报告的风险无法从未复核数据估计；…"},
  "schema": "accuracy-estimate-r890-v1",
  "generated_at": "2026-12-21T18:11:57+08:00",
  "db": "reports/events.sqlite3",
  "generated_from": "local_events_sqlite_readonly",
  "diagnostics": {"events_total": 7, "event_reviews_total": 0, "human_review_actions_total": 0,
                  "excluded_simulated": 0, "excluded_auto_reviewer": 0,
                  "source_counts": {"human_review_actions": 0, "event_reviews": 0, "events": 0}, "...": "…"},
  "sources_checked": {"events_sqlite3": {...}, "memory_cases_json": {...}, "review_ledger": {...}}
}
```

- 上例数值来自**演示 fixture**（12 条合成记录），完整文件见 `reports/fusion/qa/accuracy_estimator_r890_demo.json`。
- 真实 n=0 输出见 `reports/fusion/qa/accuracy_estimator_r890_real_n0.json`（`n_reviewed:0`、`auto_precision:null`、`correction_rate:null`、`per_type:[]`、`ci.auto_precision:null`、`warning:"尚无已复核样本，无法估算"`）。
- `diagnostics` 额外字段：`db_exists/db_readable/tables/events_total/event_reviews_total/human_review_actions_total/human_review_verdicts/undo_actions/non_verdict_actions/unknown_actions/excluded_simulated/excluded_auto_reviewer/source_counts`。
- `sources_checked`：`events_sqlite3`（path/used_for_precision/各项计数）、`memory_cases_json`（total/reviewers 直方图/human_like_reviewers/used_for_precision=false/reason）、`review_ledger`（files 大小/total_bytes/used_for_precision=false/reason）。

### 6.2 未开启时的结果文件

`reports/accuracy_estimates_r890.json` 当前（默认 opt-out）内容是「未开启标记」，**没有任何指标字段**：

```json
{
  "schema": "accuracy-estimate-r890-v1",
  "optin": false,
  "status": "not_enabled",
  "generated_at": "2026-12-21T18:09:27+08:00",
  "note": "准确率估算未开启（accuracy_optin=false）：未读取本地复核记录，未计算任何指标，未上传任何数据。",
  "how_to_enable": "在设置里勾选「用我的复核反馈在本机估算准确率」，或运行 python src/accuracy_estimator_r890.py on"
}
```

### 6.3 纯函数 `compute_estimate(records)`

输入只需 `[{"risk_type": "ppe_missing", "outcome": "confirmed"|"rejected"|"changed_type"}, ...]`，无 I/O、无时钟；不合法 outcome 抛 `ValueError`。便于测试和其它调用方复算。`wilson_interval(k, n, level=0.95)` 为独立公共函数。

## 7. 演示 fixture（仅用于展示算法，不是真实反馈）

`reports/fusion/qa/accuracy_estimator_r890_demo.json` 由临时 SQLite 里的 12 条合成 `human_review_actions` 生成（未写入真实库）：

| 原始风险类型 | n | 确认 | 驳回 | 改类型 | 自动判定精确率（95% CI） |
|---|---:|---:|---:|---:|---|
| `ppe_missing` | 9 | 7 | 1 | 1（→ reagent_management） | 77.8%（45.3%–93.7%）· 样本太少，仅供参考 |
| `reagent_management` | 2 | 1 | 1 | 0 | 50.0%（9.5%–90.5%）· 样本太少，仅供参考 |
| `spill_or_obstruction` | 1 | 0 | 0 | 1（→ ppe_missing） | 0.0%（0.0%–79.3%）· 样本太少，仅供参考 |
| **合计** | **12** | **8** | **2** | **2** | **66.7%（39.1%–86.2%）**；纠正率 33.3%（13.8%–60.9%） |

注意 `spill_or_obstruction` 那 1 条被改成 `ppe_missing`，仍归到原始类型 `spill_or_obstruction` 的 0% 里；它不会让 `reagent_management` 的 n 变成 3。

## 8. API 速查（`src/accuracy_estimator_r890.py`）

| 函数 | 作用 |
|---|---|
| `is_optin(prefs=None, *, path=None) -> bool` | 仅显式布尔 `accuracy_optin: true` 为 True；dict / path / 默认配置文件 |
| `set_optin(enabled: bool, *, path=None, now=None) -> dict` | 原子改偏好，保留其它键；非 bool 抛 `TypeError` |
| `wilson_interval(successes, n, *, level=0.95) -> dict\|None` | Wilson 区间；n=0 → None；非法计数抛 `ValueError` |
| `compute_estimate(records, *, min_n=10, level=0.95) -> dict` | 纯算术：总体 + per_type + CI + 样本量警告 + note/missed |
| `load_reviewed_records(db_path, *, include_simulated=False) -> (records, diagnostics)` | 只读解析三种来源 + 排除计数 |
| `inspect_sources(project_root=None, *, db_path=None, cases_path=None, ledger_dir=None) -> dict` | 只读统计 events 库 / memory cases / review_ledger |
| `estimate_accuracy(prefs=None, *, db_path=None, output_path=None, project_root=None, prefs_path=None, write=True, include_simulated=False, now=None, inspect_other=True) -> dict\|None` | 主入口：opt-out→None；opt-in→计算并写本地 JSON |
| `write_estimate(result, output_path=None, *, project_root=None) -> Path` | 原子写本地结果 |
| `disabled_status(*, now=None) -> dict` | 「未开启」标记（无指标） |
| `load_estimate(prefs=None, *, path=None, prefs_path=None) -> dict\|None` | 仅当当前 opt-in 时读已存结果；否则 None |
| `clear_estimate(path=None, *, project_root=None) -> bool` | 删除本地估算文件（不碰复核库） |
| `describe_result(result) -> str` | 中文卡片文本（未开启 / n=0 / 指标 + CI + per-type + 声明） |
| `main(argv=None) -> int` | CLI：`status` / `on` / `off` / `run` / `diagnose` |

## 9. UI 之后怎么接（本模块不改 `app/server.py` / `ui/index.html`）

> 当前 wiring 由其它 agent 负责；本节是给接线用的最小清单。不要放进 `/api/settings`（那是 LLM 配置接口），也不要在页面加载时自动开启。

**设置页（一个 checkbox）**

1. 文案建议：`用我的复核反馈在本机估算这套配置的准确率`；副文案：`只在本机计算，不上传云端；默认关闭`。
2. 读取：`GET /api/accuracy/settings`（或现有 UX 偏好接口）→ `{optin: is_optin(prefs)}`。
3. 写入：`POST /api/accuracy/settings {"enabled": true|false}`：
   - 校验 `isinstance(enabled, bool)`；调 `set_optin(enabled)`（或 `preferences_r885.update({"accuracy_optin": enabled})`）。
   - 开启后**不要**自动跑估算也可以（点「立即估算」/开关保存后按需触发）；关闭时建议同时 `clear_estimate()`，避免旧文件残留（不删的话 `load_estimate` 也已返回 None）。
   - 未开启时**不要**调用 `estimate_accuracy`，直接显示「未开启」。
4. 不要把 `accuracy_optin` 当成分析/复核的前置条件（分析、复核、反馈各自开关独立）。

**结果卡（本地显示）**

- 读取：`GET /api/accuracy/estimate?refresh=0|1`：
  - `refresh=1` 且已开启：`result = estimate_accuracy(prefs)`（写本地 JSON 并返回）；否则 `result = load_estimate(prefs)`（仅已开启时；无则 None）。
  - 未开启：返回 `{optin:false, status:"not_enabled", message:"未开启…"}`，**不含任何指标**。
- 卡片字段（直接映射）：`n_reviewed`、`auto_precision` + `ci.auto_precision`、`correction_rate` + `ci.correction_rate`、`per_type[]`（每行：`risk_type`、`n_reviewed`、`auto_precision` + CI，`sample_warning` 时加「样本太少，仅供参考」）、`generated_at`。
- 必须常驻显示：`note`（含「本地估算、非独立验收」）+ `missed_detections.reason`（漏报不可估计）。
- `status=="no_reviewed_data"` 时显示「已开启，但还没有人工复核记录（n=0），暂时无法估算」并引导去复核队列；**不要显示 0% 或 100%**。
- 也可直接用 `describe_result(result)` 的文本；或 `GET /api/accuracy/estimate` 返回 `{ ...result, card: describe_result(result) }`。
- 不需要前端自己算 Wilson/比例——全部以后端 JSON 为准（避免两套口径）。
- 估算结果不进入 LLM 提示词、不写进报告上传链路；不新增任何遥测。

**最小接线伪代码（Flask）**

```python
import accuracy_estimator_r890 as accuracy

@app.get("/api/accuracy/estimate")
def api_accuracy_estimate():
    prefs = ...  # preferences_r885.load() 或 accuracy_estimator_r890._load_prefs_document()
    if not accuracy.is_optin(prefs):
        return jsonify({"ok": True, "optin": False, "status": "not_enabled",
                        "message": accuracy.describe_result(None)})
    if request.args.get("refresh") == "1":
        result = accuracy.estimate_accuracy(prefs)      # 写 reports/accuracy_estimates_r890.json
    else:
        result = accuracy.load_estimate(prefs) or accuracy.estimate_accuracy(prefs)
    return jsonify({"ok": True, **result, "card": accuracy.describe_result(result)})

@app.post("/api/accuracy/optin")
def api_accuracy_optin():
    enabled = (request.get_json(silent=True) or {}).get("enabled")
    if not isinstance(enabled, bool):
        return jsonify({"ok": False, "error": "enabled 必须是 true/false"}), 400
    accuracy.set_optin(enabled)
    if not enabled:
        accuracy.clear_estimate()
    return jsonify({"ok": True, "optin": enabled})
```

（以上为建议示例，实际路由命名/鉴权/错误包装按 server 现有约定；本子任务未改 server。）

## 10. 口径限制与误读风险

1. **不是召回**：模型完全没报出来的风险永远不在数据里；`missed_detections` 明确 `estimable=false`。不能用本估算对外宣称「准确率/漏报率 X%」。
2. **不是独立验收**：复核人=使用者本人；复核对象非随机（通常先看可疑/高风险项），有选择偏差。报告与卡片必须保留「本地估算、非独立验收」。
3. **样本少**：真实库现在是 `n=0`；即使积累到十几条，per-type 也常常 `n<10`（测试/演示表里 ppe n=9 已触发警告）。CI 很宽，不要只看点估计。
4. **改类型算「不精确」**：`auto_precision` 分子只算 `confirm`；`change-types` 在 `correction_rate` 分子里。若需「类型放宽也算对」的宽松口径，不在本模块，需另定义。
5. **`resolve` / `note` 不算判定**：处置完成、只写备注不等于确认正确；处置前若未确认，该条不进分母。
6. **模拟数据不算**：`simulated` 默认排除（`include_simulated=True` 仅调试）。
7. **自动复核人不算人**：`auto_dev_loop` 等被排除；`memory/cases.json` 当前 55 条全是它生成，因此不能拿来充当「人工确认」。
8. **重复/多次复核**：每个事件只取最新有效 verdict；撤销按 `human_review_actions.undone_at` / `event_reviews` 的 `undo` 语义处理；同一事件跨表只计一次。
9. **时点快照**：结果反映生成时刻的库状态；新复核不会自动重算，需要再次 `run` / `refresh=1`。`generated_at` 可核对。
10. **不按严重度加权、不区分样本/场景**：`per_type` 之外没有别的分层；不同配置/模型的结果不混合比较。
11. **CI 仅抽样误差**：不修正复核人偏差、选择偏差、标注一致性；n 大也不代表「真准确」。
12. **数据质量**：`before_json` 损坏/缺失时回退到 `after_json`/`finding_json` 的 `risk_type`，极端情况归 `unknown`；`unknown` 会单列一类，不会静默丢弃。

## 11. 测试与验证（2026-12-21）

`python -m pytest tests/test_accuracy_estimator_r890.py -q` → **45 passed**（约 1.7s）。覆盖：

- opt-in：仅显式布尔 True；默认配置 `false`；`set_optin` 保留其它键/原子写/非法入参拒绝；opt-out 返回 None 且不读库不写文件（monkeypatch 读函数一调用就报错）。
- 口径：fixture 的总体/分类型数值、原类型归属（change-types）、undo 语义、note/resolve 不计、自动复核人/模拟排除、`include_simulated`、三种来源优先级与跨表去重、事件兜底 `change-types`。
- 统计：Wilson 参考值（8/12、7/9、1/2、0/1、0/10、10/10）、单调性/边界、n=0 → None、非法输入、`min_n=10` 阈值（总体与分类型）、结构不变量（n 求和、比例和为 1、CI 覆盖点估计）。
- 存储与真实库：结果 JSON 必含字段、`note` 含「本地估算、非独立验收」、`missed_detections.estimable=false`；原子写无临时文件残留；真实 `reports/events.sqlite3` 只读运行前后 SHA256 不变；`_connect_ro` 写操作报 `OperationalError`；缺失库不创建。
- 无网络：AST 导入白名单（仅标准库、无 urllib/requests/httpx/http/socket/...）；运行期把 `socket.socket`/`create_connection`/`urllib.request.urlopen` 替换为抛错函数仍能完成估算；源码不含 `urlopen`/`requests.get` 等。
- CLI：`on`/`off`/`run --json`/`status --json`/`diagnose --json`；opt-out `run` 只写未开启标记且无指标字段。
- 其它：`load_estimate` 关闭时 fail closed、`clear_estimate` 不碰复核库、`describe_result` 文案。

实测证据：

- `reports/fusion/qa/accuracy_estimator_r890_real_n0.json`：真实库只读、n=0、指标 null；`sources_checked` 记录 7 events / 0 reviews / 55 cases(auto_dev_loop) / ledger 149B。
- `reports/fusion/qa/accuracy_estimator_r890_demo.json`：12 条合成复核的演示输出（`evidence_note` 标注非真实数据）。
- `reports/accuracy_estimates_r890.json`：交付时默认 opt-out 的「未开启」标记（无指标）。

## 12. 文件与未做事项

**本子任务新增/改动**（未 commit）：

- `src/accuracy_estimator_r890.py`（约 1040 行，标准库独立模块）
- `tests/test_accuracy_estimator_r890.py`（45 tests）
- `docs/PRIVACY_r890.md`、`docs/ACCURACY_ESTIMATOR_r890.md`（本文）
- `reports/fusion/qa/ACCURACY_ESTIMATOR_r890.md`、`..._demo.json`、`..._real_n0.json`
- `reports/accuracy_estimates_r890.json`（默认 opt-out 标记）

**未改**：`app/server.py`、`ui/index.html`、`src/llm.py`（wiring 由其它 agent 做）；`configs/ux_preferences.json` 的 `accuracy_optin` 已由 prefs-cost-r885 提前写好（本任务只读校验，未改）。

**未做 / 后续**：

- UI checkbox 与结果卡尚未接线（见 §9 清单，待 wiring agent）。
- 真实复核样本为 0；需要用户实际使用复核队列积累后才能看到非空指标。
- 不做云端汇总/跨用户基准（按需求禁止）；不做漏报估计；不做模型调用。
