# R10 独立复审 · B（app/server.py / src/cost_tracker_r885.py / src/experience_eval.py / src/risk_forecast.py / .gitignore）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `d8f29b2`
- 复审对象：`ed95ed5..d8f29b2` 的 R9 修复 diff 中本组 5 个文件（9 个文件中的其余 4 个由 A 负责）
- 先读：`reports/fusion/qa/reaudit9/R9_CLOSURE_r896.md`；对照 `reaudit9/reaudit9_b.md`（R9-B-01）与
  `reaudit9/reaudit9_c.md`（R9-C-01/03/04/05）
- 方式：逐 hunk 读 + 调用方/下游 + 探针（`%TEMP%\r10b_*.py`，均不在仓库内）。
  **只读**：未改 `src/ app/ ui/ tests/`，本轮只新增本报告。
- 相关 pytest（`.venv\Scripts\python.exe -X utf8`）：
  `tests/test_prefs_cost_r885.py tests/test_fix_ct01_budget_r896.py tests/test_events.py tests/test_server_api.py tests/test_p2_w3_exp_r896.py tests/test_iter_forecast_evolution.py`
  → **161 passed, 2 skipped, 3 warnings in 14.42s**

## 结论

**新增 4 条（P0 0 / P1 0 / P2 2 / P3 2）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R10-B-01** | **P2** | 修复不闭合 / 成本低估 | `src/cost_tracker_r885.py:140-147,313-326`；`app/server.py:5713-5719,5928-5932` | total-only 全部按 input 价计（`return total, 0`）：默认模型 input $0.2/M vs output $0.8/M，最坏低估 4×，预算仍可被击穿（预算 $0.5：2×1M total-only → 200；同量 200k+800k 拆分 → 第 2 次 402） |
| **R10-B-02** | **P2** | 修复不闭合 / 预算绕过（第三处消费端） | `app/server.py:7961-7981,5856-5862,6783-6793` | R9-B-01 只修了 /api/analyze 两处；benchmark 的 `_bench_usage_from_raw` 仍把 total-only 直接丢成 `None`，wrapper 只读 prompt/completion → 预算 $0.1、n=4、每次 total 1M 仍 4/4 全跑（budget_exhausted False），只按启发式 7000 tokens/$0.0032 记账 |
| **R10-B-03** | **P3** | 新回归 / 兜底 ID 不可回查 | `app/server.py:7477-7484,5433-5444` | R9-C-04 的 ValueError 兜底把 `report_id` 填成 `path.parent.name`（legacy fusion 记录的 record id 是 `legacy_<hash>`）→ detail 从 `report_id=None` 变成 `legacy_dir`，UI 下载 MD/PDF 改用它 → 404（改前回退 sample_id 可用） |
| **R10-B-04** | **P3** | 修复不闭合 / 报告口径 | `src/experience_eval.py:835,859-862` | R9-C-03 只修了 `subset`；`total_records` 仍是切片后的 `len(records)`：`--limit 10` 的报告仍写「测试集…（10 张）」（实际 43 张） |

---

## R10-B-01 · P2 · R9-B-01 修复不闭合：total-only 全按 input 价计，默认模型最坏低估 4×

**位置**：`src/cost_tracker_r885.py:140-147`（`if total > 0: return total, 0`）、
`:313-326`（`_compute_cost` 按 prompt 用 input 价、completion 用 output 价）；
`app/server.py:5713-5719`、`:5928-5932`（两处重建的 usage 现都带 `total_tokens`）。

**原因**：R9-B-01 之后 total-only 走 `normalize_usage → (total, 0)`，`_compute_cost` 把
全部 total 当 prompt、按 input 单价计。`configs/model_prices_r885.json` 里所有模型的
output 价 ≥ input 价，默认模型 `deepseek/deepseek-v4.1-flash` 是 **input 0.2 / output 0.8 美元每百万**
（4×）。拆分未知时选最低价不是「保守估」，而是**系统性下限**：真实成本可能是估算的 4 倍。
`record()` 还会把 `prompt_tokens` 写成 N（`total_tokens = prompt + completion = N`），
`payload["usage"]["prompt_tokens"]` 同样报 N —— 把未知拆分说成全是输入。

**触发**：OpenAI 兼容网关只回 `usage: {"total_tokens": N}`（R9-B-01 同一形状）；模型在价格表里
（默认 deepseek 0.2/0.8）；预算 `max_cost_usd_per_execution` 落在估算值与真实成本之间。

**复现（实测，HEAD）**：

```text
ct.estimate_cost({"total_tokens": 10000}, "deepseek/deepseek-v4.1-flash")["est_cost_usd"]
  -> 0.002
ct.estimate_cost({"prompt_tokens": 8000, "completion_tokens": 2000}, "deepseek/deepseek-v4.1-flash")["est_cost_usd"]
  -> 0.0032            # 同一 total=10000，真实拆分下比估算高 60%
```

`%TEMP%\r10b_totalonly_probe.py`（复用 `tests/test_fix_ct01_budget_r896.py` 的 `_project/_set_budget/_FakeReport/_png`）：
budget=0.5，fake usage 每次 `{"prompt_tokens":0,"completion_tokens":0,"total_tokens":1000000}`：

```text
status 200, est_cost_usd 0.4, calls 2, usage.prompt_tokens 2000000, completion 0
records est: [(1000000, 0, 0.2), (1000000, 0, 0.2)]
```

同一批 token 用 `{"prompt_tokens":200000,"completion_tokens":800000,"total_tokens":1000000}`
（`%TEMP%\r10b_split_probe.py`）：第 1 次后 est 0.68 ≥ 0.5 → 第 2 次被 402 `budget_exhausted` 拦下
（message「本次预留 $0.005120 超过剩余可预留 $0.000000，不放行」）。
即**同样的 token 总量，total-only 形状多放行了一次，且真实成本可达预算的 3 倍以上**（全输出时 1.6 vs 0.5）。

**影响**：R9-B-01 的「0 成本绕过」确实已闭合（budget=0.1 + 1M total-only → 402，
`%TEMP%\r10b_totalonly_probe_01.py`）；剩余是**有界低估**：预算介于
`N×input价` 与真实成本之间时仍会多放行调用（默认模型最坏 4×）。价格表没有 output<input 的模型，
未发现高估；只有用户自定义 output<input 才会高估。

**建议**：total-only 时用 `max(input_price, output_price)` 计（或 `price_known=False` /
`cost_complete=False` 让预算门 fail-closed）；至少不要把它写成 `prompt_tokens=N`，
可单列 `total_only=True`。

---

## R10-B-02 · P2 · R9-B-01 只修了 /api/analyze 两处：benchmark 的 total-only usage 仍被丢掉，预算护栏失效

**位置**：`app/server.py:7961-7981`（`_bench_usage_from_raw`：`if prompt_tokens is None and completion_tokens is None: return None`，完全不看 `total_tokens`）、
`:5856-5862`（`_ct01_wrap_benchmark_call` 的 settle 只读 prompt/completion）、
`:6783-6793`（结束时 `recorded==0` 的兜底用 `result["tokens"]` 或 `cost_estimate` 的启发式 token 补记）。

**原因**：R9-B-01 记录并修的是 `/api/analyze` 的两处 usage 重建（5713-5719、5928-5932）。
benchmark 走的是另一条 usage 采集链：`make_benchmark_llm_call` 里包装的 `_post` 用
`_bench_usage_from_raw` 抓 usage，它只认 prompt/completion/input/output，**total-only 直接返回 None**。
→ `resp["usage"]` 为 None → wrapper 释放预留（5873-5878）→ 本轮 `spent` 不增长 →
下一次 `reserve_call` 仍看到满额 → 预算门形同虚设。跑完 6783-6793 用 `cost_estimate` 的
启发式 token（与真实 total 无关）补记一笔小钱。

**触发**：只回 `usage.total_tokens` 的网关 + `POST /api/benchmark/run`（`mock:false`），
`max_cost_usd_per_execution=0.1`，`n=4, workers=1`，模型 `deepseek/deepseek-v4.1-flash`。

**复现（实测，HEAD）**：

1) 捕获层（`%TEMP%\r10b_benchcap_probe.py`，`make_benchmark_llm_call` + fake `build_vision_llm` 的 `_post`）：

```text
raw {'usage': {'total_tokens': 123456}}                    -> captured usage: None
raw {'usage': {'prompt_tokens': 100, 'completion_tokens': 5}} -> {'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}
```

2) 端到端（`%TEMP%\r10b_bench_probe4.py`，monkeypatch `make_benchmark_llm_call` 让 call 返回
`usage=None`——即上面 total-only 的真实捕获结果；`app.config["BENCHMARK_DATA_ROOT"]=repo`）：

```text
status done, calls 4, budget_exhausted False, cost_recorded True
ledger rows: 1
  {'prompt_tokens': 4000, 'completion_tokens': 3000, 'total_tokens': 7000,
   'est_cost_usd': 0.0032, 'model': 'deepseek/deepseek-v4.1-flash'}
summary budget: committed_usd 0.0032, available_usd 0.0968, exceeded False, can_proceed True
```

对照（同 n=4 / budget=0.1，fake call 返回 `prompt_tokens=1_000_000, completion_tokens=0`）：
`calls 1, budget_exhausted True`，message「est. 花费 $0.200000 已达单次上限 $0.10，应停止继续调用模型」。
另：若 call 直接返回 total-only usage dict（R9-B-01 修复后 server 重建的形状），wrapper 只读
prompt/completion → settle 0/0（cost 0），同样 4/4 全跑、budget_exhausted False
（`%TEMP%\r10b_bench_probe3.py`）。

**影响**：benchmark 路径下，total-only 网关的每次调用真实至少 $0.2（1M × input 0.2/M），
但 4 次全跑完只记 7000 tokens/$0.0032，预算 $0.1 完全没拦住。
R9-B-01 的「total-only 网关预算护栏」在这条路上仍是 0 成本绕过。

**建议**：`_bench_usage_from_raw` 与 `_ct01_wrap_benchmark_call` 都复用同一套 usage 归一化
（含 total_tokens），不要各自手写 prompt/completion 读取；最好把三处 server usage 重建收敛到一个 helper。

---

## R10-B-03 · P3 · R9-C-04 的 ValueError 兜底填的 `report_id=parent.name` 不可回查 → detail 让 UI 下载 404（改前可用）

**位置**：`app/server.py:7477-7484`（`api_analysis_record_detail`：新增 `except ValueError:
report["report_id"] = Path(report_path).parent.name or Path(report_path).stem`）；
`:5433-5444`（`api_report` 的 JSON/MD 分支同样用 `path.parent.name`）。

**原因**：`report_id_for_path` 抛 ValueError 的正是 R9-C-04 的场景——`reports/fusion/**/run_artifacts/sessions/<dir>/<sid>_report.json`
且 `<dir>` 不以 `_<sample_id>` 结尾。这种记录的 record id 是 `legacy_<sha16>`：
`report_pdf_r875._record_id` 用 `parent.parent` 作 sessions root 调 `report_id_for_path` 算出来的。
`parent.name`（如 `legacy_dir`）**不是** record id：`load_analysis_record("legacy_dir")` 在
`{id, sample_id, title}` 里都匹配不到。

R9 之前 detail 的 `except Exception: pass` 让 `report_id` 保持 `None`；UI `downloadCurrentPdf`
用 `rep.report_id || rep.sample_id` → 回退 sample_id → PDF 200。R9 新增 ValueError 分支后
detail 返回 `report_id="legacy_dir"` → UI 改用它 → 404。`api_report` 的 JSON 也会把
`report_id` 写成 `legacy_dir`，前端存下后再下载（带该 report_id）同样 404。

**触发**：fusion `run_artifacts/sessions` 下一份**无 `report_id` 字段**的旧报告 JSON，
目录名不是 `*_<sample_id>`（与 R9-C-04 复现同一份记录）。

**复现（实测，HEAD）**（`%TEMP%\r10b_legacy_ui_probe.py` / `%TEMP%\r10b_legacy_json_probe.py`）：

```text
record id: legacy_76b87c5a6cff5a67
detail 200 report_id= legacy_dir sample_id= s1
# UI downloadCurrentPdf: rid = report.report_id || report.sample_id = legacy_dir
GET /api/report/legacy_dir/pdf?record_id=legacy_dir      -> 404
GET /api/report/s1?report_id=legacy_dir&format=md        -> 404
GET /api/report/s1?report_id=legacy_dir                  -> 404
GET /api/report/s1?report_id=legacy_76b87c5a6cff5a67&format=md -> 200
GET /api/report/s1?report_id=legacy_76b87c5a6cff5a67    -> 200
GET /api/report/s1/pdf?record_id=s1                      -> 200   # report_id=None 时的回退路径
# api_report 的 JSON 响应 report_id 也是 legacy_dir（不是 legacy_hash）
```

**影响**：这类 legacy fusion 记录在记录详情页打开后，「下载 MD/PDF」按钮 404（改前 report_id=None
时可走 sample_id 回退成功）。这是 R9-C-04 修 500 时引入的新回归。

**建议**：ValueError 分支用记录自身的 id（detail 里 `rec.get("id")`；api_report 里
`_rec.get("id")`）或保持 `None` 让调用方回退 sample_id；不要用 `path.parent.name`。

---

## R10-B-04 · P3 · R9-C-03 只修了 subset：`total_records` 仍是切片后的 len(records)，报告仍写「测试集 10 张」

**位置**：`src/experience_eval.py:835`（`_total_available = len(records)`）、
`:859`（`"total_records": len(records)`，切片之后）、`:862`（subset 已改用 `_total_available`）。

**原因**：R9-C-03 的最小修法写明「`total_records = full_total`，`subset = ...`」；本批只改了
`subset`，`total_records` 仍是 `stratified_limit` 之后的条数。`render_markdown` 第 350 行
仍用 `meta['total_records']` 写「测试集：…（N 张）」。

**触发**：`python src/experience_eval.py --limit 10 ...`（`dataset/eval_test.jsonl` 实际 43 条）。

**复现（实测，HEAD）**（`%TEMP%\r10b_ee_main_probe.py`，monkeypatch `ev.run_model` 为 fake，
`ev.main(["--models","fake","--modes","zero_shot","--limit","10","--out",tmp,"--quiet"])`）：

```text
meta.total_records = 10   meta.limit = 10   meta.subset = True   len(record_ids) = 10
# 报告头：
- 测试集：`dataset/eval_test.jsonl`（10 张，全部未进入经验包）
- ⚠ 本报告为 --limit 10 的分层抽样**子集**（非全量评测）。
# load_eval_records() 全量 = 43
```

**影响**：R3-EXP-07「10 条冒烟写成全量」只多了一行警告，**数字仍错**：报告同一段里
「测试集 10 张」而真实 43 张；`meta.total_records` 被当「总数」的下游（报告头/统计）也会读错。

**建议**：`total_records` 用 `_total_available`，另设 `evaluated_records = len(records)`；
render 头写「抽样 N / 全量 M」。

---

## 已核验闭合 / 无新增（本组）

| 项 | 结论 | 证据 |
|---|---|---|
| R9-B-01 主路径 `/api/analyze` | **闭合（0 成本绕过）** | budget=0.1 + 2×1M total-only → 402（`%TEMP%\r10b_totalonly_probe_01.py`）；budget=0.5 → 200、est $0.4、2 条 records、usage.total 2M；正常 prompt/completion 形状仍按 p/c 计（`normalize_usage` 只在 `p==0 and c==0` 才读 total，不双计）；残留低估见 R10-B-01 |
| R9-C-01 risk_forecast 原子性 | **闭合** | monkeypatch `os.replace` 恒抛 PermissionError：第 20 次后 raise，耗时 **0.953s**，旧文件字节完全不变，无 tmp 残留；前 3 次失败第 4 次成功 0.156s。`RiskForecaster.save` 生产调用只有 `cmd_train`（`src/risk_forecast.py:801`），**不在 HTTP 热路径**，1s 阻塞可接受，不算缺陷 |
| R9-C-04 legacy fusion 500 | **闭合** | 旧报告 MD/JSON 由 500 变 200（`%TEMP%\r9c_srv_legacy_probe.py` 复跑：md 200 / json 200）；但引入 R10-B-03 |
| R9-C-05 sample_id 校验 | **闭合，未发现误杀** | `/api/report/definitely_not_a_sample?report_id=<valid>` → 404（JSON/MD，`%TEMP%\r9c_srv_mismatch.py`）；正确 sample_id + report_id → 200。`_meta_from_report` 保证 record.sample_id 非空（缺字段回退文件名）；UI 的 /api/report 调用都用 report.sample_id / event.sample_id，与 record.sample_id 同源。`not _rsid` 分支实际不可达（record.sample_id 总有值），不构成绕过 |
| R9-C-03 subset | **部分闭合** | `--limit 10` → subset True（10/43）；total_records 仍 10 → R10-B-04 |
| `.gitignore` | **正确** | `git check-ignore -v knowledge/.lab_kb.lock` → `.gitignore:124`；`knowledge_base._kb_lock_path` = `root.resolve()/knowledge/.lab_kb.lock`，同一路径；`git ls-files` 未跟踪该文件 |
| server 两处 usage 重建 | **无新问题** | 新加的 `total_tokens` 只在 p==c==0 时生效；2 次 1M total-only → 2 records、est $0.4、`usage.total_tokens=2000000`；普通形状不变 |

## 未重报

- 按要求不重报已记录未修：`R9-B-02..06`、`R9-C-02`、`R9-A-06`、`R6-B-02`、`R2F-01` 等。
- 其余 4 个文件（`src/autonomous_risk_orchestrator.py`、`src/focused_review.py`、`src/knowledge_base.py`、`src/active_evidence.py`）不在本组，未审（A 已报）。

## 测试与探针

- pytest：见文首，**161 passed, 2 skipped**（6 个相关文件，`.venv`）。
- 本轮探针（均在 `%TEMP%`，未写入仓库）：
  - `r10b_totalonly_probe.py` / `r10b_totalonly_probe_01.py` / `r10b_split_probe.py`（total-only 成本与预算）
  - `r10b_benchcap_probe.py` / `r10b_bench_probe.py`..`r10b_bench_probe4.py`（benchmark total-only 捕获与预算）
  - `r10b_legacy_ui_probe.py` / `r10b_legacy_json_probe.py` / `r10b_legacy_pdf_probe.py`（legacy fusion report_id 回归）
  - `r10b_ee_probe.py` / `r10b_ee_main_probe.py`（experience_eval total_records）
  - `r10b_rf_probe.py`（forecast 重试耗时/原子性）
  - 复跑 R9 探针：`r9c_srv_legacy_probe.py`、`r9c_srv_mismatch.py`
