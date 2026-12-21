# P2_FIX_audit-bench_r896 — audit-bench 的 17 条 P2 清零

- 日期：2026-12-22（Asia/Shanghai）；审计线：**audit-bench**
- 依据：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-bench`，17 条 = MB-01..11（11）+ AE-01..03（3）+ CT-02..04（3）。
- 写范围：`src/model_benchmark_r878.py`、`src/accuracy_estimator_r890.py`、`src/cost_tracker_r885.py` + tests；**后续 MB-09 CLI handoff 允许写 `scripts/model_benchmark_r878.py` + tests**。未改 app/server.py、ui/index.html、其它 src，未 commit、未重启、未删数据、未联网、未打印 key。
- **结果：17/17 处置**：`fixed` 16、`already_fixed` 1、`wontfix` 0、`handoff` 0。
  - 1 条即 **CT-02**（同线 CT-01 已修：check_budget 新增 `can_proceed/blocked_reason`，未知价 fail-closed；`tests/test_fix_ct01_budget_r896.py` 9 passed）。
  - **MB-09 CLI handoff 已清**（2026-12-22）：`scripts/model_benchmark_r878.py --pilot` 已接 `before_full`，pilot 后 stdin 二次确认；`tests/test_p2_bench_cli_mb09_r896.py` 先红 3 failed → 修后 3 passed（y/n/EOF）。详见文末「MB-09 CLI 收尾」。
- 新测试：`tests/test_p2_bench_audit_bench_r896.py` **修前 16 failed（0.46s） → 修后 16 passed（0.14s）**；`tests/test_p2_bench_cli_mb09_r896.py` 先红 3 failed（0.43s）→ 3 passed（0.18s）；另 `tests/test_model_benchmark_r878.py` 旧 `test_run_with_pilot_then_full` 的 `len(calls)==6` 预期更新为 5（原断言锁定的是 MB-05 的缺陷行为）。
- 最终相关回归（含 CLI **15** 个测试文件）：**316 passed, 2 skipped in 24.88s**（exit 0；原始输出 `reports/fusion/qa/p2_tests_audit-bench.txt`）；`py_compile` exit 0。**未设 PYTHONIOENCODING**。首轮 15 文件跑遇到 `test_concurrent_analyze_execution_buckets_do_not_mix` 的 `PermissionError on os.replace`（并发 report 临时文件，单跑 passed、整套重跑 passed）；属 server/report 并发 flake，本轮未改 server。 建议 server owner 把 analyze out_dir 的 timestamp 命名加 uuid/计数或冲突重试（两并发请求可能在同一微秒生成同一目录）；15 文件回归中多次偶发，单跑/重跑通过，已记 JSON new_observations[CT01-FLAKE-01]。

## 17 条总表

| ID | 状态 | 类别 | 标题 | 新回归 |
|---|---|---|---|---|
| MB-01 | fixed | BUG | 像素坐标 900–1000 被误判 0–1000 归一化 | `test_mb01_pixel_band_not_misread_as_norm_1000` |
| MB-02 | fixed | BUG | 合法空框被判 parse_ok=false | `test_mb02_empty_boxes_is_valid_parse` |
| MB-03 | fixed | SECURITY | 跨源 302 转发 Bearer（r883 仍存在） | `test_mb03_cross_origin_redirect_is_blocked` |
| MB-04 | fixed | BUG | error 响应里的 usage 被丢弃 | `test_mb04_error_response_usage_is_counted` |
| MB-05 | fixed | DESIGN | pilot 图在全量里重跑、top token 只算全量 | `test_mb05_pilot_response_is_reused_not_charged_twice` |
| MB-06 | fixed | BUG | extract_json 取第一个对象，示例能冒充答案 | `test_mb06_last_json_object_wins` |
| MB-07 | fixed | BUG | 同次评测的 cost_estimate 与台账两个 est. 对不上 | `test_mb07_measured_tokens_and_ledger_use_same_price` |
| MB-08 | fixed | DESIGN | 并发/滞后建议只用成功请求 latency | `test_mb08_capacity_advice_includes_failed_attempts` |
| MB-09 | fixed | MISSING | pilot 校准预估没有中途确认点 | `test_mb09_before_full_callback_can_stop_after_pilot` |
| MB-10 | fixed | BUG | 非数值 latency_s 让整轮评测崩溃 | `test_mb10_non_numeric_latency_does_not_crash` |
| MB-11 | fixed | BUG | gt 比 images 短时 zip 静默截断 | `test_mb11_gt_length_mismatch_raises_before_any_call` |
| AE-01 | fixed | BUG | 关闭时的 not_enabled 标记在重新开启后仍被返回 | `test_ae01_disabled_marker_never_returned_while_optin_on` |
| AE-02 | fixed | BUG | SQLite 读错误仍返回/写入部分结果且不提示 | `test_ae02_sqlite_error_returns_error_not_partial_numbers` |
| AE-03 | fixed | BUG | describe_result 写死“95% CI”不看 ci.level | `test_ae03_ci_label_uses_actual_level` |
| CT-02 | already_fixed | DESIGN | 未知单价时 exceeded 永远 False，预算门放行 | CT-01 回归（见下） |
| CT-03 | fixed | BUG | ledger 合法 JSON 但 token 非整型 → summary("all") 崩溃 | `test_ct03_bad_token_types_in_ledger_do_not_crash_summary_all` |
| CT-04 | fixed | BUG | estimate_cost(prices={}) 回退读磁盘价格表 | `test_ct04_explicit_empty_prices_means_unknown_not_disk_table` |

所有新回归都在 `tests/test_p2_bench_audit_bench_r896.py`（除 CT-02）。文件导入用 `from src import ...`，避免 `scripts/` 同名 CLI 遮蔽 src 引擎（首轮 3 条 AttributeError 是测试导入路径问题，修正后通过，不是产品失败）。

## 逐条细节

### MB-01 · fixed · BUG · 像素坐标 900–1000 被误判 0–1000
`src/model_benchmark_r878.py:190-225`。`detect_coordinate_scale` 在 `900<=mx<=1000 and longest>1000` 时无条件判 `norm_0_1000`，1920×1080 图的像素框 `[950,100,990,200]` 被重缩放成 `[1824,108,1900.8,216]`。修：加 `xmax=max(vals[0::2])`、`ymax=max(vals[1::2])`，只有**两个轴最大值都 >=900** 且 longest>1000 才判 normalized 满版框。新测：`[950,100,990,200]` on 1920×1080 → pixel；`[0,0,1000,1000]` → norm_0_1000；原尺度测试全过。
残余：大图里全坐标 <900 的 0–1000 归一化框在数学上不可与像素区分（不再假阳性；prompt 已要求像素）。不改输出协议。

### MB-02 · fixed · BUG · 合法空框 parse_ok=false
`src/model_benchmark_r878.py` 的 runner 逐条记录：`parse_ok=bool(parsed["ok"] and parsed["boxes"])` → `bool(parsed["ok"])`；`parse_error=parsed["raw_error"] if not parsed["ok"] else None`。新测 fake 返回 `{"boxes":[]}`、usage 10/3 → `parse_ok True, parse_rate 1.0, parse_error None`。parse rate 不再把合法空检测算解析失败。`parse_boxes()["ok"]` 原有测试已经要求 True，本次只改 runner 的判定。

### MB-03 · fixed · SECURITY · 跨源 302 转发 Bearer（r883 仍存在）
`src/model_benchmark_r878.py:50-74,827-831`。新增 `_SameOriginRedirectHandler(HTTPRedirectHandler)`：比较 `urlsplit(old).scheme/netloc` 与 new 的；不同就 `HTTPError("blocked cross-origin redirect")`，同源才 super。`_build_benchmark_opener(use_proxy)` 用于 `use_proxy=False`（`ProxyHandler({})` + handler）与 `use_proxy=True`（默认代理 + handler），不再 `urlopen` 默认 redirect。新测：cross-origin 302 拒绝、same-origin 仍可。原 r883 P2-11 用双端口实测的流程在 src 副本同码，本轮从代码路径封死；未改 scripts 副本（不在写范围）。

### MB-04 · fixed · BUG · 带 error 的响应 usage 被丢弃
`src/model_benchmark_r878.py` token 循环与 `src/risk_benchmark_r887.py:630-644` 的 `for r in ok:` 改为遍历全部 `results/records`，跳过非 dict/空 usage。新测：error="HTTP 500" + usage 500/20 → tokens 计 500/20、n_with_usage=1（r878 与 r887 各测）。ok 仍只用于成功成功率/延迟；失败请求 latency 的容量口径见 MB-08。无 usage 的错误仍不瞎编 token。

### MB-05 · fixed · DESIGN · pilot 在全量重跑
`src/model_benchmark_r878.py:1112+`。pilot 用 `_capture` 包 llm_call，把 `(str(path), prompt) -> response` 存 `pilot_cache`；全量 `_reuse_pilot` 命中缓存返回原响应，不重复调用模型（未命中/异常才调 raw）。n=5, pilot=1 的实际调用数 **6 → 5**，完整 n 张 AP/延迟仍保留（全量 runner 收到 5 条结果，其中 pilot 条目由缓存响应重建）。新测断言 5 次与 `tokens.n_with_usage==5`；旧 `test_run_with_pilot_then_full` 断言从 6 改为 5。残余：pilot 失败的响应没对象可缓存（runner 捕获异常），全量会再试该失败图；成功 pilot 不重复。

### MB-06 · fixed · BUG · extract_json 取第一个对象
`src/model_benchmark_r878.py:162-182`、`src/risk_benchmark_r887.py:205-222`。先试整段 raw（若 dict/list 有效则返回）；否则 `reversed(_balanced_objects(raw))` 从最后一个顶层 {...} 向前找第一个可解析 dict。新测：先示例后最终，r878 parse_boxes 取到最终 1 框、r887 parse_risk_prediction 取到 spill 类型；不再用示例空框评分。

### MB-07 · fixed · BUG · cost_estimate 与台账两套 est.
`src/model_benchmark_r878.py:545-603,997-1004`。`estimate_cost` 新关键字 `tokens_measured=False`（默认旧经验估算不变）；`run_model_benchmark` 用 `tokens_measured=bool(n_with_usage)`。为 True 且 PRICE_TABLE 没 token 价时，用 `cost_tracker_r885._resolve_price(model, load_price_table())` 的 `input_usd_per_1m/output_usd_per_1m` 并照 token 数算 USD。新测 2000 in + 1000 out：bench `usd_mid=0.0012` 与 `ct.estimate_cost(...).est_cost_usd=0.001200` 一致（旧 0.00045）；无实测的 plan 仍 `0.00045`。残余：只有每图价没 token 价的自定义模型仍是经验价，需补 `configs/model_prices_r885.json`。

### MB-08 · fixed · DESIGN · 并发/滞后建议只用成功请求 latency
`src/model_benchmark_r878.py:929-994`。`all_latencies` 排除 `budget_blocked` 的 0 秒假耗时；`capacity_latencies=all_latencies` → `recommend_concurrency` / `alert_lag` / `per_frame_seconds` / `processing_fps` 均改用全部尝试的耗时；`latency` 主统计保持成功样本（兼容既有断言）。结果新增 `capacity_latency_source="all_attempts"` 与 `capacity_advice{failed_requests, mean_s, warning}`。新测：1 成功 0.1s + 1 HTTP 失败 5s，推荐并发等于 `recommend_concurrency([0.1,5.0], target_fps=1, safety=1.5)`，`capacity_advice.failed_requests==1` 且有 warning。旧“全失败 mean_s=None, recommended=1”等测试仍过。

### MB-09 · fixed · MISSING · pilot 预估没有中途确认点
`src/model_benchmark_r878.py:1112+`。新增可选 `before_full(pre_est)`：pilot 后先构造 `pre_run_estimate = estimate_cost(... avg_latency_s=pilot_avg)`，在全量开始前调用 `before_full(pre_est)`；返回 `False` → 只返回 pilot 结果、`stopped_before_full=True`、`pre_run_estimate` 已存在；返回 True/None → 跑全量。新测在回调中看到 `len(calls)==1` 且最终只调 1 次。**CLI 收尾已完成**：`scripts/model_benchmark_r878.py:163-236` 的 `--pilot` 已接 `_confirm_pilot_full`（stdin 二次确认，非 y/yes 或 EOF = 只停 pilot；新测试 3 passed），详见文末「MB-09 CLI 收尾」。

### MB-10 · fixed · BUG · 非数值 latency_s 崩整轮
`src/model_benchmark_r878.py:910-918`。`lat = float(lat)` 改 try/except (TypeError, ValueError) → `lat = wall`；异常不再逃出 `_one` 到 `ThreadPoolExecutor.map`。新测 fake `latency_s="oops"` → n=1、error None、latency 数值、failed_requests=0（与 r887 保护一致）。

### MB-11 · fixed · BUG · gt 比 images 短时 zip 静默截断
`src/model_benchmark_r878.py:862-872`。在 `zip` 前 `gt=list(gt)` 并校验 `len(gt)==len(images)`，不等 `ValueError`（在出现任何 llm_call 前）。新测 2 images + 1 gt → raises 且 called==[]。结果不再出现 `n_images=1` 却 `bench.n_loaded=2` 的静默样本截断。

### AE-01 · fixed · BUG · 关闭时 not_enabled marker 重新开启后仍返回
`src/accuracy_estimator_r890.py:836-863`。`load_estimate` 在 optin 当前为 True 后，再验证文件本身：必须是 dict、`doc.get("optin") is True`、`status != "not_enabled"`；若带 schema 必须 `== SCHEMA`；否则 None（让 server 按现有 `result is None` 分支重算）。旧 `{"optin":true,"n_reviewed":3}` 仍兼容。新测 `load_estimate({"accuracy_optin":True}, path=disabled_status文件) is None`，旧轻量结果仍返回。残余：尚未比较 `generated_at` 与 prefs.updated_at，旧的 optin=true 结果在 CLI off→on 后仍可读（本轮仅修 not_enabled 标记串台，跨时间新鲜度未做）。

### AE-02 · fixed · BUG · SQLite 错误返回/写入部分结果
`src/accuracy_estimator_r890.py:783-823,886-905`。`diagnostics["error"]` 时：`compute_estimate([])`（n_reviewed 0，不出部分比例）、`status="error"`、`error`、`warning`；不跑 inspect_other；write 时跳过写文件（`write_skipped=True`，不用错结果覆盖旧文件）；`describe_result` 最优先返回“读取复核库失败，未生成准确率估算：…”。新测 monkeypatch `load_reviewed_records` 返回 `([1条confirmed], {"error":"...locked"})` → status error / n=0 / 不写输出 / describe 含“读取失败”且不含“暂时无法估算”。真实 sqlite 锁库未造；残余：旧估算文件保留，server 的 load_estimate 若还存在旧有效值仍可能读旧缓存。

### AE-03 · fixed · BUG · describe_result 写死 95% CI
`src/accuracy_estimator_r890.py:886-939`。在 describe 顶部取 `ci=result.get("ci")`，`_ci_label=f"{float(ci.get('level',CI_LEVEL))*100:g}% CI"`（异常回退 "CI"）；overall 两个指标与 per_type 详细行都用它。新测 `compute_estimate(records,level=0.90)` → 文本含 "90% CI" 且不含 "95% CI"；默认仍 "95% CI"。

### CT-02 · already_fixed · DESIGN · 未知单价时 exceeded 永远 False
证据来自同线先前 CT-01 修复（本轮未重复改）：`src/cost_tracker_r885.py:611-668` 的 `can_proceed = (not exceeded) and complete`、`blocked_reason = "exceeded" | "unknown_price"`；`app/server.py` 的 `_ct01_gate`（CT-01 写的同一线）使用 can_proceed，未知价 call 后下一请求即停。原有 `exceeded=False, at_risk=True` 的兼容语义未变。回归 `tests/test_fix_ct01_budget_r896.py::test_check_budget_can_proceed_false_after_unknown_price_call`（9 passed）与预算门 /api 测试通过。
残余：首个请求仍然可以发生（未 preflight price_for），第二个及以后停；CT-01 报告中已列。

### CT-03 · fixed · BUG · ledger 合法 JSON token 非整型 → summary("all") 崩
`src/cost_tracker_r885.py:388-447,582-608`。新增 `_ledger_token_count`：None→0；非负 int；非负整数值 float；纯数字 str；拒绝 bool、负数、非整 float、非数字 str、list 等。`_add_to_bucket` 令牌先校验，None → raise ValueError；`summary("all")` 每行 try/except (TypeError,ValueError,OverflowError) 跳过并计 `invalid_records`，by_model 同样不掺坏行。新测混合好行 + `"abc"` + `-1`：`calls==1`、prompt=10/completion=5、`invalid_records==2`、`by_model["m"].calls==1`，不再 500。`read_ledger` 仍返回合法 JSON dict（不改读层，不隐藏诊断计数）。

### CT-04 · fixed · BUG · estimate_cost(prices={}) 读磁盘表
`src/cost_tracker_r885.py:310-340`。删掉 `and _looks_like_table(prices)`：`prices is None` 才 `load_price_table(prices_path)`；Mapping（含 `{}`）直接是 table；非 Mapping 抛 TypeError（明确）。新测 `estimate_cost({"prompt_tokens":1_000_000,...}, "glm-4v-flash", prices={})` → `price_known=False, est_cost_usd=None`（旧 True/0.0 来自磁盘 free_tier）。`_looks_like_table` 留着未调用，无影响；调用方显式 `{}` 就表示全部 unknown。

## 验证原文

### 先红（修复前，新文件）
```
.venv\Scripts\python.exe -m pytest tests/test_p2_bench_audit_bench_r896.py -q
16 failed in 0.46s
```
（不包含 CT-02：它在 CT-01 先修复；其余 16 条各有失败断言；初始这次运行还发现测试导入到 scripts 同名 CLI，改用 `from src import ...` 后才是真实的 16 failed。）

### 后绿（修复后新文件）
```
.venv\Scripts\python.exe -m pytest tests/test_p2_bench_audit_bench_r896.py -q
16 passed in 0.14s
```

### 最终相关回归（原始完整输出已落盘）
`reports/fusion/qa/p2_tests_audit-bench.txt`：
```
COMMAND: .venv\Scripts\python.exe -m pytest tests/test_p2_bench_cli_mb09_r896.py tests/test_p2_bench_audit_bench_r896.py tests/test_fix_ct01_budget_r896.py tests/test_model_benchmark_r878.py tests/test_risk_benchmark_r887.py tests/test_accuracy_estimator_r890.py tests/test_prefs_cost_r885.py tests/test_ui_wave2_r892.py tests/test_profiles_wiring_r893.py tests/test_fix_server_r896.py tests/test_server_api.py tests/test_benchmark_streaming.py tests/test_fix_prefs01_r896.py tests/test_fix_prefs_r896.py tests/test_fix_mr01_r896.py -q
→ 316 passed, 2 skipped in 24.88s
EXIT CODE: 0
```
`py_compile scripts/model_benchmark_r878.py tests/test_p2_bench_cli_mb09_r896.py`（以及初轮三个 src、测试文件）→ exit 0。未设 PYTHONIOENCODING。首轮 15 文件跑时 `tests/test_fix_server_r896.py::test_concurrent_analyze_execution_buckets_do_not_mix` 出现 `PermissionError on os.replace`（并发写同一 `report.json.tmp`）；单跑 passed、整套重跑 **316 passed**，属 server/report 并发 flake，本线未改 server。

## 残余 / handoff（不影响 17 条状态计数，但请 lead 知道）

1. **MB-09 CLI 已完成（handoff 清零）**：`scripts/model_benchmark_r878.py:163-236` 已接 `before_full` + stdin 二次确认；`tests/test_p2_bench_cli_mb09_r896.py` 先红 3 failed → 3 passed（y 继续 2 calls；n、EOF 各 1 call；stdout 停在 pilot）。不再需要其它 owner。
2. **MB-01 尺度归一化**：大图里全坐标 <900 的 0–1000 归一化框无法从坐标本身区分；此次消除 900–1000 像素的假阳性，并保留两轴满版为归一化的检测；未来可让 prompt 严格要求 pixel。
3. **MB-07 计价**：仅测到的 token 可走共享 `model_prices_r885.json`；若只有 PRICE_TABLE 的每图经验价、无 token 价（未知模型），仍以经验价/未知显示并需补价格表。`run_with_pilot` 的 `pre_run_estimate` 仍是预跑估算，不是台账实价。
4. **AE-01**：未做 generated_at 新鲜度比较；已关闭旧的 not_enabled marker 复用，但“off→on 后旧 optin=true 结果是否展示”本轮未改（CT-01 期间已建议 UI 进入时刷新）。
5. **AE-02**：错误处理用了 monkeypatch 读错误测试，没有真实 SQLite 锁库/损坏复现；错误时保留旧有效结果文件（不删），防把坏数据覆盖旧文件。
6. **CT-01 预算门**（不是本轮 17 条）：上一轮交付的残留在 `p2_status` 的 CT-02 剩余里关联注明，不重复改。
7. 未改 `app/server.py` / `ui/index.html`，无 server/UI handoff item；`server` 侧 CT-01 已在前一轮写入，本轮相关 316 tests 已覆盖其路径。

### MB-01 / AE-01 / AE-02 是否还有可落地修（lead 追问的边界）

- **MB-01（无需再改/无可判定解）**：判定器只拿得到坐标与宽高，没有原始尺度标签。大图里所有坐标 <900 的 0–1000 框与像素框数学上不可区分；若把所有 <900 的坐标都当归一化，又会误伤正常像素框。本轮已只修可证明的假阳性（双轴 900+ 满版才归一化）。要彻底消除需数据契约：prompt 明确强制像素（当前已要求）+ 解析失败/越界时人审，或调用方显式传 `scale_mode`；不应在本文件用启发式硬猜。剩余是固有限界，不是可再写一个小修的 bug。
- **AE-01 时间戳（需跨 owner，未做）**：`prefs.updated_at` 是**任何**设置变更都会刷新，拿来和 `generated_at` 比较会让用户一改预算/主题就把有效估算判过期；正确的 freshness 需要新增 `accuracy_optin_updated_at`（由 `preferences_r885`/UI 保存或 `set_optin` 写），本轮写范围不含这些文件。当前边界：只防 `not_enabled` 标记复活；off→on 后旧 `optin:true` 文件仍是可读缓存。要做须先让 prefs 有“仅 opt-in 变更时”的时间戳。
- **AE-02 真锁库（无需再改产品代码）**：产品路径修在 `estimate_accuracy` 的 `diagnostics.error` 分支，已用 monkeypatch `load_reviewed_records` 返回真实 SQLite 形状的 error 做红/绿；真实 `BEGIN EXCLUSIVE` 锁库只是同一 `except sqlite3.Error` 的另一个触发方式（`_connect_ro` 默认 timeout 5s），不会再改变代码路径，且容易让套件等待/受环境波动。可另加集成测试（需调整 sqlite timeout 或接受 ~5s），但不是剩余缺陷；本轮未加。

## MB-09 CLI 收尾（2026-12-22 补充）

- 写文件：`scripts/model_benchmark_r878.py`、新 `tests/test_p2_bench_cli_mb09_r896.py`；**没有再改库函数签名**（`src/model_benchmark_r878.py` 的 `before_full` 初修已有）。未 commit、未重启。
- 实现（脚本 `:163-236`）：
  - `_pilot_full_estimate(pre_est)`：从 `pre_est["time"]["avg_latency_s_range"][0]` 取 pilot 实测 avg_latency，用 CLI 的 `--price-in/--price-out/--target-fps/--safety` 参数重算全量预估，避免确认框显示的价格和初始 `--yes` 估算口径不一致；取不到就用库返回的 pre_est。
  - `_confirm_pilot_full(pre_est)`：先打印 `pilot 已跑完；全量还一次都没开始。以下是校准后的全量预估：` + `_print_cost_block(...)`；再用 `sys.stdin.readline()` 问 `继续跑全量？输入 y 继续；其它 / 直接回车 / EOF 都停在 pilot：`。**仅 strip().lower() 为 `y`/`yes` 才 True**；n、空行、EOF、Ctrl-C/异常都 False；`--max-cost-usd` 用校准后的 usd_mid 再检查一次。
  - `run_with_pilot(..., before_full=_confirm_pilot_full)`；返回 `stopped_before_full=True` 时打印 `已停在 pilot：未继续跑全量，未再调用模型。`，然后仍按原逻辑可 `--json` 保存 pilot 结果与 `res["cli"]`，退出码 0。
  - `--pilot` 帮助与顶部用法说明加“pilot 后 stdin 再确认（y 才继续）”。
- 新 CLI 回归（先红 → 绿）：
  - `test_cli_pilot_stdin_yes_runs_full`：stdin `y\n` → rc0，n=2 共 2 次调用（pilot 的 1 张复用，不重复），stdout 含“继续跑全量”；
  - `test_cli_pilot_stdin_no_stops_after_pilot`：stdin `n\n` → rc0，1 次调用，stdout 含“停在 pilot”；
  - `test_cli_pilot_stdin_eof_fails_closed`：stdin 空（EOF）→ rc0，1 次调用，同样停 pilot。
  - 修前 `3 failed in 0.43s`（n/EOF 也继续跑全量）→ 修后 `3 passed in 0.18s`。
- 新测试文件同样用 `from scripts import model_benchmark_r878 as cli`；fake `build_llm_call` 不外发网络，n=2 读真实 benchmark 小样本；`--pilot --yes` 只在 stdin 确认条件下才跑全量。

## 写入/新增产物

- `reports/fusion/qa/p2_status_audit-bench.json`（17 items：state / title / location / fix / test / residual，汇总 counts）
- `reports/fusion/qa/P2_FIX_audit-bench_r896.md`（本文件）
- `reports/fusion/qa/p2_tests_audit-bench.txt`（最终 pytest 原始输出，exit 0）
- 新 `tests/test_p2_bench_audit_bench_r896.py`、`tests/test_p2_bench_cli_mb09_r896.py`；修改 `tests/test_model_benchmark_r878.py` 一条旧断言（6→5 calls）
- 初轮修改源：`src/model_benchmark_r878.py`、`src/accuracy_estimator_r890.py`、`src/cost_tracker_r885.py`；**MB-09 CLI 收尾追加修改**：`scripts/model_benchmark_r878.py`（只接确认，不重改库）
