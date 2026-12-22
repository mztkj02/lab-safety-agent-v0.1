# R9 独立复审 · C（server / continuous_learning / active_evidence / evolution_v2 / experience_* / facts guard / feedback_tuning / report_pdf / risk_forecast / sensor_fusion / toolkit / tools / ui）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `ed95ed5`
- 复审对象：`9e188e4..HEAD` 的 diff（真正改代码的是 `09f3167`；`ed95ed5` 只加 full pytest 报告）
- 范围：`app/server.py`（R8-B-02 / R2-UI4-04 / R7-B-01 / url_safety 统一）、`src/continuous_learning.py`
  （R7-B-01 三字段 / FB-09 锁）、`src/active_evidence.py`（FACT-06）、`src/evolution_v2.py`（FB-07/08）、
  `src/experience_dataset.py`（EXP-05）、`src/experience_eval.py`（EXP-04/06/07）、
  `src/facts_v2_guard.py`（FACT-07）、`src/feedback_tuning_r891.py`（FB-10）、
  `src/report_pdf_r875.py`（REP-05/06）、`src/risk_forecast.py`（R5-B-03）、
  `src/sensor_fusion.py`（FUS-03）、`src/toolkit.py`（REP-07）、`src/tools.py`（REP-04）、
  `ui/index.html`（R7-B-05/06）
- 先读：`reaudit3/R3_CLOSURE_r896.md`、`reaudit5..8/R*_CLOSURE_r896.md`
- 方式：逐 hunk 读 + 调用方/测试 + 探针（探针均在 `%TEMP%\r9c_*.py`）。**只读**：未改
  `src/ app/ ui/ tests/`，本轮只新增本报告。项目 venv pytest 相关 18 个文件：**306 passed, 2 skipped**。

## 结论

**新增 5 条（P0 0 / P1 0 / P2 1 / P3 4）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R9-C-01** | **P2** | 新回归 / 原子性 | `src/risk_forecast.py:540-567` | R5-B-03 的「原地覆盖」兜底重开 R2-AUX-06：读者持句柄 >1s 时 `save()` 截断目标文件原地写，并发 `load()` 实测 `JSONDecodeError` |
| **R9-C-02** | **P3** | 修复不闭合 / 预算 | `src/active_evidence.py:284-290` | FACT-06 只处理 `total_tokens==0`；`0 < total < prompt 预扣` 仍把预扣退掉（148 → 1） |
| **R9-C-03** | **P3** | 修复不闭合 / 子集标记 | `src/experience_eval.py:834-836,861` | R3-EXP-07 的 `subset` 在 `--limit` 切片**之后**计算，恒为 `False` → 「⚠ 子集」警告永远不显示 |
| **R9-C-04** | **P3** | 新 500 / 兜底 | `app/server.py:5410-5422,5430,5435` | R2-UI4-04 兜底对「无 `report_id` 且目录不是 `*_<sample_id>`」的 fusion 旧记录 500（改前 404）；detail 的同一异常被吞、仍补不上 report_id |
| **R9-C-05** | **P3** | 新行为 / 契约 | `app/server.py:5410-5422` | 兜底不校验 `sample_id`：任意 `sample_id` + 已存在 `report_id` 会 200 返回**别的样本**的 JSON/MD |

---

## R9-C-01 · P2 · R5-B-03 的原地覆盖兜底破坏 R2-AUX-06 原子写

**位置**：`src/risk_forecast.py:540-567`。`os.replace` 重试 20×0.05s（1s）仍 `PermissionError` 后，
`:553-561` 直接 `with open(path, "w") as _fh: _fh.write(payload)`，然后才 unlink tmp。
R2-AUX-06 的修法是 `mkstemp` + `fsync` + `os.replace`（`:530-539`）。

**触发**：Windows；一个读者持有目标文件句柄超过 1s（正是 R5-B-03 要解决的场景，
`with open(path) as f: ...` 或另一个进程正在读）→ `os.replace` 持续 `PermissionError` →
1s 后走原地 `"w"`（先 truncate 到 0 再写）。此时并发读者会读到空/半写 JSON。

**复现**（`%TEMP%\r9c_rf_probe.py`，真实 `models/risk_forecast.json` 拷到临时目录；为了拉宽写窗口
给 `to_dict` 临时加了 4MB `pad`，不改源码）：

```text
save with held reader took 1.02s
file now valid json: True
concurrent reader: reads 166 errors 2 {'JSONDecodeError'}
```

- 持读者句柄时 `save()` 不再抛 `PermissionError`，而是在 **1.02s** 后把原文件原地截断重写；
- 并发 `json.loads(path.read_text())` 线程在写窗口内命中 **2 次 `JSONDecodeError`**（166 次读）。

**影响**：`src/pipeline.py:353-362` 的在线路径每帧 `RiskForecaster.load(...).forecast(...)`，异常被
`except Exception` 记进 `report.config["risk_forecast_error"]` 并跳过 → 该帧风险预测静默丢失；
若原地写中途崩溃/磁盘满，目标文件已被截断（异常分支只 unlink tmp，原文件无法恢复）。
R2-AUX-06 是 P2，这次在「读者长期持句柄」条件下把它重新打开。

**最小修法**：不要截断目标。保持原子 rename，持续 `PermissionError` 时向上抛（调用方重试）或写
side file + 原子指针；或者在读侧用允许 delete-sharing 的打开方式让 `os.replace` 能成功。

---

## R9-C-02 · P3 · FACT-06 只堵了 `total_tokens==0`，`0<total<prompt` 仍退预扣

**位置**：`src/active_evidence.py:284-290`。

```python
if reported is not None and reported > 0:
    budget.tokens = attempt_t0 + reported
elif reported is not None:
    # R3-FACT-06：0 或小于 prompt 预扣的 total 不可信（不能退掉预扣）
    budget.tokens = attempt_t0 + max(int(reported), int(prompt_tokens))
```

注释自己说「0 **或小于 prompt 预扣的 total** 不可信」，但 `reported in (0, prompt_tokens)` 会走
第一分支 `attempt_t0 + reported`，把 `charge_call(prompt_tokens)` 的预扣退掉。只有 `==0` 被修。

**复现**（`%TEMP%\r9c_ae_probe.py`，`EvidenceBudget(max_requests=1, max_calls=3, max_tokens=100000)`，
fake llm 返回 `{"facts": {...}, "usage": {"total_tokens": N}}`）：

```text
prompt_tokens_est 148
reported 0   -> budget.tokens 148
reported 1   -> budget.tokens 1      # 退掉 147 预扣
reported 147 -> budget.tokens 147
reported 148 -> budget.tokens 148
reported 149 -> budget.tokens 149
```

**影响**：`budget.max_tokens` 护栏在 provider 报 `total_tokens` 小于 prompt 估算时低估消耗，
可多放行后续 LLM 调用（与预扣不变量相反）。要 `0<total<prompt` 的用量上报（估算与真实 tokenizer
有差、或 provider 只报部分 usage）才触发，P3。

**最小修法**：`if reported is not None: budget.tokens = attempt_t0 + max(int(reported), int(prompt_tokens))`
（对 `>=prompt` 的权威 total 结果不变）。

---

## R9-C-03 · P3 · R3-EXP-07 的 `subset` 恒 False，子集警告永远不显示

**位置**：`src/experience_eval.py:834-836`（先切片）、`:859-862`（后算 subset）、`:351-352`
（`if meta.get("subset"): lines.append("⚠ 本报告为 --limit ... 子集")`）。

```python
records = load_eval_records()
if args.limit:
    records = stratified_limit(records, args.limit)   # 返回恰好 min(limit, len(records)) 条
...
"total_records": len(records),
"subset": bool(args.limit and args.limit > 0 and args.limit < len(records)),
```

`stratified_limit` 返回条数就是 `args.limit`（`limit < 原总数` 时），所以
`args.limit < len(records)` **永远 False**；`total_records` 也写成了限流后的条数（改前就是
这个数）。`render_markdown` 的子集警告分支是死代码。

**复现**（`%TEMP%\r9c_ee_probe.py`，真实 `dataset/eval_test.jsonl` 43 条）：

```text
full 43
limit 1  len(sub) 1  subset_flag False
limit 2  len(sub) 2  subset_flag False
limit 10 len(sub) 10 subset_flag False
```

**影响**：`python src/experience_eval.py --limit 10 ...` 生成的 JSON/MD 仍写
「测试集：`dataset/eval_test.jsonl`（10 张，全部未进入经验包）」、`limit: 10`、`subset: false`，
没有任何「分层抽样子集（非全量）」提示——R3-EXP-07「10 条冒烟写成全量」仍未闭合。

**最小修法**：切片前保存 `full_total = len(records)`；`total_records = full_total`，
`subset = bool(0 < args.limit < full_total)`。

---

## R9-C-04 · P3 · R2-UI4-04 兜底对 legacy fusion 记录会 500（改前是 404）

**位置**：`app/server.py:5410-5422`（`path is None` 时 `load_analysis_record` 兜底）、
`:5430` / `:5435`（`report_id_for_path(path, sessions_dir, data)` 无 try），
`src/events.py:40-42`（`path.relative_to(sessions_dir)`）。
同一调用在 detail 端点 `app/server.py:7464-7470` 被 `except Exception: pass` 吞掉。

**触发**：fusion `run_artifacts/sessions` 下有一份**旧报告 JSON 无 `report_id`**，且其目录名不是
`*_<sample_id>`（`report_pdf_r875._record_id` 会为它算 `legacy_<hash>`，即代码本身承认这种记录）。
`report_id_for_path(path, sessions_dir, ...)` 此时走 `path.relative_to(sessions_dir)` →
`ValueError: '...' is not in the subpath of '...\reports\sessions'`，而 `/api/report` 这里没有捕获。

**复现**（`%TEMP%\r9c_srv_legacy_probe.py`，临时 project root + Flask test_client）：

```text
records: [('legacy_76b87c5a6cff5a67', 's1',
           '...\reports\fusion\run1\run_artifacts\sessions\legacy_dir\s1_report.json')]
detail 200 report_id= None
md   500 {"ok":false,"error":"服务器处理失败，请查看服务端日志"}
json 500
# traceback: server.py:5435 -> events.py:42 ValueError ... is not in the subpath of ...\reports\sessions
```

改前（`9e188e4`）没有兜底，`_find_report_json` 找不到 → **404**；本批之后变成 **500**。
同时 detail 端点的 `except Exception: pass` 让这种记录 `report.report_id` 仍为 `None`
（R8-B-02 对这类旧记录也没补上）。

**影响**：对这类 fusion 旧记录，「下载 Markdown」从 404 退化成一个未处理异常 500；
detail 返回的 report_id 仍缺失 → 纠错 mine 过滤继续漏。当前仓库唯一 fusion 记录目录以
`_flammable_01` 结尾且有 report_id，所以现有 11 条记录不触发（已实测 md 200）；触发需要
无 report_id 且目录不是 `*_<sample_id>` 的 fusion 旧记录。

**最小修法**：兜底里把 `report_id_for_path(...)` 包 try/except，失败时用 `load_analysis_record`
得到的 `record["id"]`（或记录自己的 session root 算）作为 `report_id`；detail 端点同样处理。

---

## R9-C-05 · P3 · 兜底不校验 `sample_id`：任意 sample 路径 + 已有 report_id 返回别样本报告

**位置**：`app/server.py:5410-5422`。`_rid = request.args.get("report_id") or sample_id`，
`load_analysis_record(_rid)` 只按 record id 找，不检查它是不是 URL 里 `sample_id` 的报告；
随后 `:5433-5436` 直接 `jsonify(data)` / `send_file(md)`。

**复现**（真实仓库、Flask test_client）：

```text
GET /api/report/definitely_not_a_sample?report_id=20261221_140426_812753_flammable_01&format=md
  -> 200, 33184 bytes, 正文是 flammable_01 的 Markdown
GET /api/report/definitely_not_a_sample?report_id=20261221_140426_812753_flammable_01
  -> 200, 57060 bytes, report_id=20261221_140426_812753_flammable_01
```

改前同 URL 是 404。`ui` 的 `loadEventReport`（`:3846-3852`）就是
`/api/report/<event.sample_id>?report_id=<event.report_id>`；一旦 event 的 `report_id` 过期/
串到另一样本，现在会**静默显示/下载另一个样本的报告**而不是 404。

**影响**：`/api/report/<sample_id>` 的路由契约被兜底放宽：`sample_id` 不再约束结果，
`report_id` 不匹配时也能 200。属于新引入的错报告路径（本机、只读接口，P3）。

**最小修法**：兜底加载后校验 `loaded["record"]["sample_id"] == sample_id`
（或 `data.get("sample_id") == sample_id`），不一致返回 404；或先要求 report_id 对应的记录
sample_id 与路由一致再采用。

---

## 已核验闭合 / 未见新回归

- **R7-B-01 三字段 + report_id 兜底**：`server.py:4956-4959` 传 `sample_id` / `report_id` / `frame`；
  `report_id_for_path(report_path, sessions_dir, report)` 的 path 来自 `_find_report_json`
  （一定在 `sessions_dir` 下），不会抛 `ValueError`。当前 11 条分析记录中 **6 条无 report_id**，
  `report_id_for_path(...) == record["id"]` **6/6**（0 mismatch/raise），所以 R8-B-02 的 detail 补全
  对现有旧报告成立。
- **R2-UI4-04 主路径**：真实 fusion 记录
  `GET /api/report/flammable_01?report_id=20261221_140426_812753_flammable_01&format=md` → **200 /
  33184 bytes**；无 format → 200 / 57060；`/api/analysis_records/<rid>` → 200。该记录 JSON 已有
  report_id 且目录以 `_flammable_01` 结尾，兜底成立（边界见 R9-C-04）。
- **FB-09 CorrectionStore 锁**：8 进程 × 10 条 `record()` → **80 条 / 80 unique / 0 error**；
  目录残留 `corrections.json` + 0 字节 `corrections.json.lock`（锁文件常驻是副作用，未见代码
  glob `memory/*.json` 或读 `.lock`）；无 `.tmp` 残留。`_CS_LOCK` 为 RLock，`record`/`_set_status`
  是唯一写入口，未见嵌套加锁死锁。唯一 `record()`/`_set_status` 之外的 `save()` 直调在测试里，
  不在生产路径。（未计入观察：持锁超 10s 抛 `RuntimeError`，server 的
  `except (ValueError, OSError)` 不映射它 → 500；需要另一写者持锁 >10s，未达报告门槛。）
- **FACT-07 guard**：合规样本（`flags:["liq"]`、`label:"readable"`）→ `needs_human_review=False`,
  `violations={}`；`flags` 为 dict / label 表外 → `True` + `flags_bad_type` / `label_offlist`。
  未发现合规输出被新 violation 变成 needs_human（`flags:{}` 等非 schema 值会变 True，属修复意图）。
- **REP-06 计数回退**：无 summary 探针（1 rejected high + 1 confirmed low + 1 uncertain medium）→
  `{'total': 2, 'effective': 2, 'high': 0, 'needs_review': 1}`；rejected 不再计入 total/effective/
  needs_review。口径说明（未计入新增）：同一 findings 带 `summary` 时 `total=3`
  （`models.summary.total=len(findings)` 含 rejected），无 summary 时 total=2；这是按 R3 给的
  「最小修法」实现，但与有 summary 路径的「共 N 条」不一致，供 lead 决定是否统一。
- **FUS-03**：`_sensor_row`（`:171-190`）的 `zone` 永远是 str（unknown 跳过），新增的 sensor zone
  循环不会 KeyError；`missing` 末尾 `dict.fromkeys` 去重；纯传感器输入现在会补
  「应有气体监测」warning（修复意图）。
- **REP-04**：`_n = min(max_frames, frame_count)`；`frame_count=2,max_frames=4` → `_n=2`、
  positions `[0,1]` 不重复；`_n==0` 时 `range(0)` 空列表、不会执行除法（无 ZeroDivisionError）。
- **REP-07 / REP-05**：`note=None` → `(note or '')[:40]` 安全；`_default_session_roots` 去重后
  剩余 3 个 pattern 覆盖不变。
- **FB-07/08**：`RISK_TYPE_WHITELIST` 确实在 `src/evaluate.py` 导出；`_macro_f1` 改用 12 类白名单；
  `paired_gate` 对 `n_boot<1`（含 bool）抛 `ValueError`，唯一调用方是 CLI int。
- **FB-10**：两处 sort 在 SQL 之后用 `_time_sort_key` + `_rowid`；两条 SELECT 都带
  `rowid AS _rowid`；`_time_sort_key` 对 None/坏格式有兜底，不会 TypeError。
- **EXP-05**：dev/test 的 sample_id 都是下划线式（41/43 条，无 hyphen），前缀重叠被
  `(?<![A-Za-z0-9_])`/`(?![A-Za-z0-9_])` 正确拦住；现有 id 无漏报。
- **EXP-04**：`run_model` 每行都带 `seconds`（`outcome["seconds"]` 在所有 `call_model` 分支都有），
  全 rows 求均值不会 KeyError；`call_model` 空白 risk_type 已拒。
- **ui/index.html**：抽出唯一 `<script>` 块（294,030 字符）→ 项目 node `--check` **exit 0**；
  R7-B-05 的 `bboxCorrection.correction_id` 守卫与 R7-B-06 的 catch 清 pending 逻辑已读，未见新回归。
- **url_safety 统一（server 侧）**：`is_local_http_host` 覆盖原 allowlist（含
  `host.docker.internal` / `0.0.0.0` / `::1`）并多了 `*.localhost` / 末尾点 / unspecified IP；
  `if True:` 只是重构残留，等价。未见对原允许路径的拒绝回归。

## 探针清单（均在 `%TEMP%`，未入库）

| 文件 | 用途 |
|---|---|
| `r9c_rf_probe.py` | R9-C-01 risk_forecast 持句柄原地覆盖 + 并发 JSONDecodeError |
| `r9c_ae_probe.py` | R9-C-02 reported 0/1/147/148/149 预算对比 |
| `r9c_ee_probe.py` | R9-C-03 stratified_limit 后 subset 恒 False |
| `r9c_srv_probe.py` | 真实 fusion 记录 md/json/detail 200 |
| `r9c_srv_legacy_probe.py` | R9-C-04 legacy fusion 记录 detail 200 无 report_id / md+json 500 |
| `r9c_srv_mismatch.py` | R9-C-05 任意 sample_id + 已有 report_id → 200 别样本 |
| `r9c_cs_probe.py` | FB-09 8 进程 × 10 条记录锁并发（80 unique, 0 err） |
| `r9c_fg_probe.py` | FACT-07 合规样本 False / 非法 flags+label True |
| `r9c_rp_probe.py` | REP-06 无 summary 计数 |
| `r9c_rids_probe.py` | 11 记录 / 6 无 report_id / 6 兜底==record id |
| `r9c_ui_extract.py` + node --check | ui 脚本语法 |

> 注：写报告时工作区另有 3 个**不在我范围**的 src 文件出现未提交改动
> （`autonomous_risk_orchestrator.py` / `focused_review.py` / `knowledge_base.py`，mtime 16:55-16:56，
> 非本复审员所为）；本复审对象是 `9e188e4..ed95ed5`，我范围内的文件无未提交改动。
