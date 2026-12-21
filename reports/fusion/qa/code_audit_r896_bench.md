# r896 代码审查：模型评测 / 本地准确率估算 / 风险基准 / 成本追踪

- 日期：2026-12-21（Asia/Shanghai）
- 审查员：audit-bench（独立代码审查）
- 范围：`src/model_benchmark_r878.py` **1052 行**、`src/accuracy_estimator_r890.py` **1041 行**、`src/risk_benchmark_r887.py` **718 行**、`src/cost_tracker_r885.py` **634 行**；合计 **3445 行，全部逐行读完**（`read` 按行号顺序分段：280/300/260/225…，见文末覆盖表）。
- 方法：`read` 顺序通读；跨文件只读抽查调用方/测试（`app/server.py`、`ui/index.html`、`src/human_review_loop.py`、`tests/test_*`）；可疑处用 `D:\XHHinfo\tmp\audit_bench_probe_r896.py`、`audit_bench_probe2_r896.py`、`audit_bench_probe3_r896.py` 做只读最小复现（只在 tmp 建临时文件/临时库）。准确率分数不是本轮目标，未做任何模型调用。
- 约束：未改 app/src/ui/tests，未联网，未读 `.env`/key，未 commit，未删数据。仅写本报告的 `.md`/`.json` 两个文件（另加 tmp 复现脚本）。
- 基线：`.venv\Scripts\python.exe -m pytest tests/test_model_benchmark_r878.py tests/test_prefs_cost_r885.py tests/test_accuracy_estimator_r890.py tests/test_risk_benchmark_r887.py -q` → **190 passed in 3.59s**。
- 结论：**18 条**；P0=0 / **P1=1** / P2=17；BUG 12 / DESIGN 3 / MISSING 2 / SECURITY 1；**r883 仍存在 1 条**（MB-03）。
- 审计快照 SHA256（行号对应此版本）：
  - `model_benchmark_r878.py` `e2519dfc…eadf862`
  - `accuracy_estimator_r890.py` `fe9d5df8…ab8e000`
  - `risk_benchmark_r887.py` `fc93350e…c328e2c`
  - `cost_tracker_r885.py` `d8862ad6…c10ecf`

## 总表

| ID | 级别 | 类型 | 标题（一句） | 位置 | 信心 | 备注 |
|---|---|---|---|---|---|---|
| MB-01 | P2 | BUG | 像素坐标最大分量落在 900–1000 被误判为 0–1000 归一化 | `src/model_benchmark_r878.py:154-176,230-231` | 确认 | 已复现，1920×1080 |
| MB-02 | P2 | BUG | 合法空框 `{"boxes":[]}` 被判 `parse_ok=false`，`parse_rate` 被拉低 | `src/model_benchmark_r878.py:855,864-868,896-898` | 确认 | 已复现 |
| MB-03 | P2 | SECURITY | 跨源 302 会转发 `Authorization: Bearer`（r883 仍存在） | `src/model_benchmark_r878.py:756-768` | 确认 | r883 P2-11 同码实测，src 副本未修 |
| MB-04 | P2 | BUG | 带 `error` 的响应即使含 `usage` 也被丢弃，费用估算退回默认 token | `src/model_benchmark_r878.py:886-889,908-916`；同 `risk_benchmark_r887.py:605-627` | 确认 | 已复现 |
| MB-05 | P2 | DESIGN | `run_with_pilot` 把 pilot 图在全量里重跑，且顶层 token 只算全量 | `src/model_benchmark_r878.py:1012-1026,1037-1041` | 确认 | 测试锁定了 1+5=6 次调用 |
| MB-06 | P2 | BUG | `extract_json` 命中第一个可解析对象就返回，示例块能冒充答案 | `src/model_benchmark_r878.py:134-148`；同 `risk_benchmark_r887.py:196-208` | 确认 | 已复现 |
| MB-07 | P2 | BUG | 同一次评测的 `cost_estimate` 用经验每图单价，台账用假设 token 单价，两个 est. 对不上 | `src/model_benchmark_r878.py:66-75,544-550,933-938` | 确认 | 实测 0.00045 vs 0.0012 |
| MB-08 | P2 | DESIGN | 并发/滞后建议只用成功请求的 latency，失败/超时请求的耗时被排除 | `src/model_benchmark_r878.py:886-889,927-932` | 确认 | 与 MB-04 不同：这是口径问题 |
| MB-09 | P2 | MISSING | pilot 校准后的预估在花完全量钱之后才生成，没有中途确认/停点 | `src/model_benchmark_r878.py:1011-1042` | 确认 | 需求原文要求测前告知 |
| MB-10 | P2 | BUG | 非数值 `latency_s` 直接让整轮评测崩溃（r887 同处有保护） | `src/model_benchmark_r878.py:843-845`；对照 `risk_benchmark_r887.py:559-563` | 确认 | 已复现 |
| MB-11 | P2 | BUG | 传入 `gt` 比 `images` 短时 `zip` 静默截断样本 | `src/model_benchmark_r878.py:824-828` | 确认 | 已复现，2 张静默变 1 张 |
| AE-01 | P2 | BUG | 关闭时写下的 `not_enabled` 标记在重新开启后仍被 `load_estimate` 返回，页面显示“未开启” | `src/accuracy_estimator_r890.py:826-844,769-770`；见 `app/server.py:4987-4990` | 确认 | 已复现 marker 原样返回 |
| AE-02 | P2 | BUG | SQLite 读错误时返回/写入部分结果，`describe_result` 不提示 `diagnostics.error` | `src/accuracy_estimator_r890.py:644-648,782-799,866-903` | 疑点 | 静态路径明确，未造锁库实测 |
| AE-03 | P2 | BUG | `describe_result` 无论 `ci.level` 是多少都写死“95% CI” | `src/accuracy_estimator_r890.py:882-899,318-323` | 确认 | 非默认 level 时标签错 |
| CT-01 | **P1** | MISSING | `max_cost_usd_per_execution` 没有消费者，预算门实际不存在 | `src/cost_tracker_r885.py:4,562-619`；全仓唯一调用 `app/server.py:4952` | 确认 | 与 R896-S4-03 互补 |
| CT-02 | P2 | DESIGN | 有未知单价调用时 `exceeded` 永远 False，预算门对未定价模型天然放行 | `src/cost_tracker_r885.py:588-608` | 确认 | 测试把该语义固定了 |
| CT-03 | P2 | BUG | 合法 JSONL 但 token 字段非整型时 `summary("all")` 崩溃，累计花费面板 500 | `src/cost_tracker_r885.py:344-362,372-383,549-556` | 确认 | 已复现 |
| CT-04 | P2 | BUG | `estimate_cost(prices={})` 忽略调用方显式空表，改读磁盘价格表 | `src/cost_tracker_r885.py:311,333-340` | 确认 | 已复现 |

## 详情

### MB-01 ｜ P2 ｜ BUG ｜ 像素坐标最大分量落在 900–1000 被误判为 0–1000 归一化

- **位置**：`src/model_benchmark_r878.py:154-176`（判定）、`:230-231`（调用）
- **证据原文**：
  ```python
  if 900.0 <= mx <= 1000.0 and longest > 1000:
      return "norm_0_1000"
  return "pixel"
  ```
- **触发条件**：宽或高 >1000 的图，模型的像素坐标（xyxy 全批）最大值恰在 900–1000；或 0–1000 归一化坐标的最大值 <900。自动判定把整批框用一个 `mx` 定向。
- **本轮复现**：`detect_coordinate_scale([950,100,990,200], 1920, 1080)` → `norm_0_1000`，`to_pixel_box(...)` → `[1824.0,108.0,1900.8,216.0]`（原像素框 `[950,100,990,200]`）。反向：`[10,20,100,200]` on 1920×1080 → `pixel`。
- **影响**：框被整体位移/缩放，IoU 变 0，AP50 与 TP 错；样本子集里只要有一张命中，就会误伤模型的准确率与排序。也影响按图查看框的诊断。
- **修法**：不要把 900–1000 的 `mx` 直接当归一化证据。首推固定 prompt 协议为像素（本文件 prompt 已是“像素坐标”），只把 `x/y > width/height` 的越界框标 `scale_ambiguous/out_of_range` 并让人审；若必须自动，采用“任一 x>width 或 y>height 且 max≤1000 才判 norm_0_1000”的更保守规则，并把 900–1000 的合法像素框留在 pixel；同时单独处理 max≤1 的 0–1。
- **测试建议**：表驱动：1920×1080 像素框 `[950,100,990,200]` 必须 pixel 且像素不变；1920×1080 归一化 `[100,100,500,500]` 判 ambiguous（不得悄悄当 pixel）；100×100 小图真实越界 → norm_0_1000；空坐标 → empty。
- **信心**：确认（已最小复现）

### MB-02 ｜ P2 ｜ BUG ｜ 合法空框 `{"boxes":[]}` 被判 `parse_ok=false`

- **位置**：`src/model_benchmark_r878.py:855,864-868`、`896-898`
- **证据原文**：
  ```python
  "parse_ok": bool(parsed["ok"] and parsed["boxes"]),
  "parse_error": parsed["raw_error"] if not parsed["boxes"] else None,
  ```
  `parse_rate = round(len(parse_ok) / total, 4)`（`parse_ok = [r for r in ok if r.get("parse_ok")]`）。
- **触发条件**：模型正常返回 `{"boxes": []}`（本任务协议允许，空图/无容器完全合法的输出）。`parsed["ok"]` 为 True、`raw_error` 为 None，但 `boxes` 空。
- **本轮复现**：fake 返回 `{"boxes": []}`、usage 10/3 → `parse_ok=False`、`parse_error=None`、`parse_rate=0.0`、`parse_ok=0`。
- **影响**：`parse_rate` 把合法空结果计为解析失败，用户会去“修解析”；`parse_error=None` 又解释不了，自相矛盾。若用作质量门，会误判模型不稳定。
- **修法**：`parse_ok = parsed["ok"]`（JSON 可解析且 boxes 字段类型合法）；再加 `n_boxes_nonempty`/`empty_valid` 区分。解析失败仅限 `ok=False` 或异常。
- **测试建议**：fake 返回 `{"boxes": []}` → `parse_ok True, parse_error None, parse_rate 1.0`；返回垃圾文本 → `parse_ok False, parse_error=json_parse_failed`；返回 `{"boxes": "x"}` → ok False 且 error 明确。
- **信心**：确认（已复现）

### MB-03 ｜ P2 ｜ SECURITY ｜ 跨源 302 会转发 `Authorization: Bearer`（r883 仍存在）

- **位置**：`src/model_benchmark_r878.py:756-768`（另 `use_proxy=True` 的 `urlopen` 分支同样）
- **证据原文**：
  ```python
  req = urllib.request.Request(url, data=..., headers={"Authorization": f"Bearer {key}"})
  ...
  resp_ctx = urllib.request.build_opener(
      urllib.request.ProxyHandler({})).open(req, timeout=timeout)
  ```
- **为什么是 r883 仍存在**：`reports/fusion/qa/AUDIT_SECURITY_r883.md:152-153`（P2-11）已在 `scripts/model_benchmark_r878.py:759` 用双端口实测：POST 被 302 到另一 host 后，Python 默认 `HTTPRedirectHandler` 保留 `Authorization`，Bearer 照样送到新 host。本次读 `src/model_benchmark_r878.py` 是同一写法、无自定义 redirect 处理，未修复；本轮没有重复搭服务器（r883 证据已足）。
- **触发条件**：所配 `base_url`/代理/网关/SSO 返回跨 scheme 或跨 host 的 302/303；或恶意/被劫持端点重定向。
- **影响**：API Key 被带往非目标域（CDN/登录域/攻击者）；日志/网关/第三方可见，可盗刷。
- **修法**：自定义 `HTTPRedirectHandler.redirect_request`：host/scheme 变化直接拒绝 redirect；禁止把 `Authorization` 带到不同 host；对同样逻辑的 `llm.py` 一并修；最稳的是 API 调用不跟随重定向。
- **测试建议**：本机双 HTTP server：A 收到 Bearer 后 302 到 B，断言 B 收不到 `Authorization`（请求应被拒/不带头）；同 host 允许的 redirect 另测。覆盖 `use_proxy=True/False` 两分支。
- **信心**：确认（r883 同码实测；静态复核仍在）

### MB-04 ｜ P2 ｜ BUG ｜ 带 `error` 的响应即使含 `usage` 也被丢弃，费用估算退回默认 token

- **位置**：`src/model_benchmark_r878.py:886-889,908-916`；同一个模式在 `src/risk_benchmark_r887.py:605-627`
- **证据原文**：
  ```python
  ok = [r for r in results if r and not r.get("error")]
  ...
  for r in ok:
      u = r.get("usage") or {}
  ```
- **触发条件**：调用方/网关返回 `{"error": "...", "usage": {"prompt_tokens": 500, "completion_tokens": 20}, ...}`（e.g. 上游 500 但已经计费、内容过滤后的带 usage 错误、包装层把解析错误与 usage 一起回传）。`r878` 与 `r887` 均按 `ok` 过滤后再加 token。
- **本轮复现**：fake 返回 `error="HTTP 500"`、usage 500/20 → `tokens.prompt_tokens=0`、`completion_tokens=0`、`n_with_usage=0`，但 `items[0].usage` 仍是 500/20，`failed_requests=1`；`estimate_cost` 因 `tk_in=0` 退回 1000 in / 500–1000 out 的默认估算。
- **影响**：费用和 token 统计少算已计费调用；71 张基准里若失败多，费用估算与账单差距显著；使用量字段已在手却丢弃。
- **修法**：usage/token 统计对所有 `results`（不管 `error` 是否为空）累加；`ok` 只用于成功率/延迟/准确率。`n_with_usage` 的说明同步改成“返回 usage 的请求数”。如果担心 `error` 尚未计费，可加 `billed` 标记但不得真实当 0。
- **测试建议**：fake 返回 error + usage 500/20 时 `tokens.prompt_tokens==500`、`completion_tokens==20`、`n_with_usage==1`；混合成功/失败时求和；无 usage 的错误不拉低 `per_image_tokens`（分母只用 n_with_usage 已在做）。r887 同步测。
- **信心**：确认（已复现）

### MB-05 ｜ P2 ｜ DESIGN ｜ `run_with_pilot` 把 pilot 图在全量里重跑，顶层 token 只算全量

- **位置**：`src/model_benchmark_r878.py:1012-1026,1037-1041`
- **证据原文**：
  ```python
  pilot = run_model_benchmark(llm_call, images=items[:pilot_n], ...)
  ...
  full = run_model_benchmark(llm_call, images=items, n_images=len(items), ...)
  ```
  现有 `tests/test_model_benchmark_r878.py:365-368` 明确断言 `len(calls) == 6`（n=5: 1 pilot + 5 全量）。
- **触发条件**：任何 `--pilot` 全量评测（n>1）。首张图被跑两次，真实调用数 = n+1。
- **影响**：用户多付一次调用；结果 `n_images=n`、`tokens`/`cost_estimate` 只来自全量（pilot 的 tokens 只在 `pilot.tokens` 单独一个字段里），顶层数字少算。对 `--max-cost-usd` 与预算感都是误导。
- **修法**：二选一并写清口径：① 全量只跑 `rest`，再把 pilot 的逐条结果并入 n 条统计（否则样本集合不同不能直接拼 AP）；② 若确实要再跑，顶层返回 `calls_made=n+pilot_n`、`tokens_total` 含 pilot，并把 pilot 费用并入 cost。PROMPT 允许 `n_images` 记录实际数。
- **测试建议**：n=5, pilot=1，断言 llm 调用总数 ==5 且 AP 基于 5 张；或保留 6 次但断言 `calls_made==6`、总 tokens 等于 6 次之和。
- **信心**：确认

### MB-06 ｜ P2 ｜ BUG ｜ `extract_json` 命中第一个可解析对象就返回，示例块能冒充答案

- **位置**：`src/model_benchmark_r878.py:134-148`；同一个函数在 `src/risk_benchmark_r887.py:196-208`
- **证据原文**：
  ```python
  for candidate in [raw] + _balanced_objects(raw):
      try:
          obj = json.loads(candidate)
      ...
      if isinstance(obj, dict):
          return obj
  ```
- **触发条件**：模型自由文本里先出现一个可解析的 JSON（示例、草稿、工具调用参数、格式说明）再出现最终对象。`raw.strip()` 是整段带解释的文本，json.loads 会失败，然后 `_balanced_objects` 从左到右尝试，第一个合法 dict 被返回。r887 的 `parse_risk_prediction` 同样；r878 的 `parse_boxes` 也用同一个 `extract_json`。
- **本轮复现**：r887 `parse_risk_prediction('示例 {"predicted_risk_types":[],"prediction_status":"no"} 最终 {"predicted_risk_types":["spill_or_obstruction"],"prediction_status":"yes"}')` → `types=[]`；r878 `parse_boxes('示例 {"boxes":[]} 最终 {"boxes":[{"xyxy":[10,10,50,50]}]}',100,100)` → 0 框。
- **影响**：静默按示例对象评分（空框/无误报/无风险），不是 parse error，用户看不到；结论完全错。与 LLM-02（`llm.py` 多围栏取最后一个问题）同模式但是独立基准路径。
- **修法**：优先选最后一个能通过 schema 校验的顶层对象，而不是第一个；或仅在末尾 `raw_decode`；至少要求 dict 包含该任务的必需字段（bbox 的 `boxes` 为 list / risk 的 `predicted_risk_types` 等）才算命中，找不到就在 `parse_error` 说明多个候选。不要靠“第一个 parse 成功”。
- **测试建议**：两段围栏/两段对象、先示例后答案 → 取最后答案；前者是坏 JSON 后者好 → 取好；只有示例没有答案 → parse error 而非把示例当答案；r887/r878 各回归。
- **信心**：确认（已复现）

### MB-07 ｜ P2 ｜ BUG ｜ 同一次评测的 `cost_estimate` 用经验每图单价，台账用假设 token 单价，两个 est. 对不上

- **位置**：`src/model_benchmark_r878.py:66-75`（`deepseek/deepseek-v4.1-flash` `in/out=None` + `usd_per_image=0.00045`）、`:544-550`（只要 `usd_per_image` 有值就走经验价，忽略传进来的 `in_tokens_per_image`/`out_tokens_range`）、`:933-938`（把实测 token 传进来）
- **证据原文**：
  ```python
  "deepseek/deepseek-v4.1-flash": {"in": None, "out": None, "usd_per_image": 0.00045, ...}
  ...
  elif price.get("usd_per_image") is not None:
      cpu = float(price["usd_per_image"])
      ...
  ```
  调用方实测 `in_tokens_per_image=int(tk_in/n_with_usage)`、out 区间后仍进入 `elif`，因为 `p_in/p_out` 为 None；token 结果只出现在 `tokens` 估算里，钱不用它。
- **本轮复现**（同一模型同一组 token 2000 in + 1000 out）：`model_benchmark.estimate_cost(...).cost.usd_mid = 0.00045`（经验每图 ±20%）；`cost_tracker.estimate_cost` 对该模型输入 `.2/M、.8/M` → `est_cost_usd = 0.0012`，`price.source="assumption"`。两者差 **2.67 倍**。`app/server.py:5194-5226` 把前者写进 benchmark 结果，`tracker.record` 用后者的 token 口径写台账。
- **触发条件**：评测 `deepseek/deepseek-v4.1-flash`（以及 `-fast`）且模型返回 usage；server 的 benchmark 结果与 `/api/cost/summary` 同时展示。
- **影响**：同一轮评测页显示一个 est.、花费面板另一个 est.，用户无法知道相信哪个；费用预算也无法用 benchmark 估算做对照。不是账单口径差异，是两套本可统一的估算法。
- **修法**：统一价格来源。`estimate_cost` 在拿到实测 token 时应使用同一张 `model_prices_r885.json` 的 token 单价（`.2/.8`）；`PRICE_TABLE` 里只保留显示/预跑经验价并明确标记 `basis=per_image`，不要让实测 token 参数被静默忽略。或者让 server 用 `cost_tracker.estimate_cost` 作为唯一结果来源。
- **测试建议**：跨模块一致性测试：同一 model、同一 usage，`mb.estimate_cost(...).cost.usd_mid == ct.estimate_cost(...).est_cost_usd`（允许显示精度差）；只有无实测 token 时才走每图经验价，并在结果 `basis` 中标明。
- **信心**：确认（已复现）

### MB-08 ｜ P2 ｜ DESIGN ｜ 并发/滞后建议只用成功请求的 latency，失败/超时请求的耗时被排除

- **位置**：`src/model_benchmark_r878.py:886-889,927-932`
- **证据原文**：
  ```python
  ok = [r for r in results if r and not r.get("error")]
  latencies = [r["latency_s"] for r in ok if r.get("latency_s") is not None]
  # 失败请求也记延迟（它们同样占时间），但只用于「耗时」统计
  all_latencies = [r["latency_s"] for r in results if r.get("latency_s") is not None]
  ...
  conc = recommend_concurrency(latencies, ...)
  lag = alert_lag(latencies, workers=w, ...)
  ```
- **触发条件**：存在超时/HTTP 错/解析失败但耗时的请求（尤其 90s 超时、限流重试）。失败请求被排除在 `latencies`；`recommend_concurrency` 与 `alert_lag` 都只用成功样本。`all_requests` 只在返回结构的 `latency` 里展示，没进并发建议。
- **影响**：失败越慢、越多的批次，平均成功延迟反而越小；推荐并发与“看到几秒前的画面”会偏乐观，主流程按此扩容仍会排队/超时；comments 说失败同样占时间，但结论没用它们。
- **修法**：给并发/滞后提供两套口径（成功请求 / 全部尝试）；若要做容量规划，用全部尝试的耗时与失败率，或至少在建议里附 `failed_requests>0` 的降级提示并不要给单一 `recommended_workers` 下结论。也可 select max(mean_all, mean_ok)。测试至少固定“1 成功 0.1s + 1 超时 90s”的样本。
- **测试建议**：fake 返回一快成功、一慢失败：断言 `latency.mean_s` 仍是成功均值（保持现有语义），但同时存在 `latency.all_requests` 的对照，且并发/滞后提示明确失败样本占比或保守使用 all；全失败时 `recommended_workers=1` 但提示需重测（当前已做）。
- **信心**：确认（静态口径）

### MB-09 ｜ P2 ｜ MISSING ｜ pilot 校准后的预估在花完全量钱之后才生成，没有中途确认/停点

- **位置**：`src/model_benchmark_r878.py:1011-1042`
- **证据原文**：
  ```python
  if rest:
      full = run_model_benchmark(llm_call, images=items, n_images=len(items), ...)
      ...
      result["pre_run_estimate"] = estimate_cost(...)
  return result
  ```
  签名只有 `on_progress`，没有任何 `on_pilot`/`confirm` 回调或拆分出的 `run_pilot` 公开入口。
- **触发条件**：`run_with_pilot` 或 CLI `--pilot --yes`。先花 pilot 钱校准，然后立即自动跑全量，`pre_run_estimate` 只在最终结果里返回（已经在花完钱之后）。
- **影响**：文件头“测前必须先告知会消耗 token / 钱”、以及“pilot 校准预估再确认”的用户流程不存在。用户以为是测前预估，实际上无法用校准后的数字决定是否继续；对昂贵的 56/71 张全量尤为反人性。
- **修法**：拆成 `run_pilot()` + `run_remaining()`，或 `run_with_pilot(..., before_full=callable)` 在 pilot 后暂停、把 `pre_run_estimate` 给 UI/CLI 再次确认（可拒绝，明确是否退已花 pilot 钱）。CLI 在 pilot 后打印校准价并再问一次。
- **测试建议**：注入 `before_full` 返回 False 时全量调用次数为 0、pilot 结果保留；返回 True 才跑；断言 `pre_run_estimate` 在 before_full 回调内已可访问且与全量前一致。CLI 测试模拟 `y/n`。
- **信心**：确认（API 缺失）

### MB-10 ｜ P2 ｜ BUG ｜ 非数值 `latency_s` 直接让整轮评测崩溃（r887 同处有保护）

- **位置**：`src/model_benchmark_r878.py:843-845`；对照 `src/risk_benchmark_r887.py:559-563`
- **证据原文**：
  ```python
  lat = resp.get("latency_s")
  lat = float(lat) if lat is not None else wall
  ```
- **触发条件**：注入的 `llm_call`/包装层返回 `latency_s="oops"`、dict 或其它非数字（模型层延迟字段格式错误）。r887 用 `try: float(lat) except (TypeError, ValueError): lat=wall` 守住，r878 没有；异常在 `_one` try 之外，`ThreadPoolExecutor.map` 会整体上抛，结果全丢。
- **本轮复现**：fake 返回字符串 latency → `ValueError: could not convert string to float: 'oops'` 从 `run_model_benchmark` 抛出（非单条 error 记录）。
- **影响**：单个字段脏就整轮无结果；如果已经发过请求，钱已经花了却没有可用结果；w>1 时其他线程可能已跑完仍被丢弃。
- **修法**：像 r887 一样 try/except 回退到 `wall` 并记录 `latency_source="wall"`/warning；把整个 `_one` 除 llm_call 外的解析也纳入每项容错（异常写入 `error` 而不是上抛）。同步对 `wall` 读时钟异常不能。
- **测试建议**：fake 返回 `latency_s:"oops"` → 结果正常、`latency_s≈wall_s`、记录 `warning`；返回 `None` → 已现有行为；w=4 时单个坏延迟不影响其他 3 条。
- **信心**：确认（已复现）

### MB-11 ｜ P2 ｜ BUG ｜ 传入 `gt` 比 `images` 短时 `zip` 静默截断样本

- **位置**：`src/model_benchmark_r878.py:824-828`
- **证据原文**：
  ```python
  if gt is not None:
      images = [dict(it, gt_container=(... g ...)) for it, g in zip(images, gt)]
  ```
- **触发条件**：调用方传 `gt` 与 `images` 长度不一致（文档只写“同序、同长度”，代码不校验）。`zip` 取短，多出来的 images 被静默丢掉。
- **本轮复现**：`images` 2 张、`gt` 1 条、`n_images=2` → 返回 `n_images=1`，`bench.source="caller"`、`bench.n_loaded=2`（前后矛盾），未报错。
- **影响**：用户以为测了 2 张实际只测 1 张；样本截断，AP/延迟/并发全基于更少样本但模型名与 run 元数据看不出来。也可能影响“n 越大越稳”的声明。
- **修法**：先校验 `len(images)==len(gt)`，不等直接 `ValueError`；或用 `zip_longest` 对缺失 gt 显式按空/报 error。不要静默。校验应在发请求前（避免白花钱）。
- **测试建议**：gt 短、gt 长、长度相等 3 用例：不等抛 ValueError 且未调用 llm；相等正常；`len(images)==0` 与 gt 空也不应 silent 变空跑。也可在 bench_meta 加 `n_gt`。
- **信心**：确认（已复现）

### AE-01 ｜ P2 ｜ BUG ｜ 关闭时写下的 `not_enabled` 标记在重新开启后仍被 `load_estimate` 返回，页面显示“未开启”

- **位置**：`src/accuracy_estimator_r890.py:826-844`（`load_estimate` 只看当前 prefs，不校验文件内容）、`:769-770`；跨文件 `app/server.py:4987-4990`、`ui/index.html:4807,4833`
- **证据原文**：
  ```python
  if not is_optin(prefs, path=prefs_path):
      return None
  ...
  try:
      doc = json.loads(target.read_text(encoding="utf-8"))
  ...
  return doc if isinstance(doc, dict) else None
  ```
  server：`if not refresh: result = ae.load_estimate(prefs_doc, ...); if result is None: result = ae.estimate_accuracy(...)`；UI 保存设置后 `loadAccuracyEstimate(false)`，`renderAccuracy` 对 `optin !== true || status==='not_enabled'` 显示“未开启”。
- **触发条件**：用户在关闭状态下运行过 `accuracy_estimator_r890.py run`（按文档只写 `disabled_status()` 的 `not_enabled` 标记）；之后在 UI 勾选开启并保存。`api_preferences_save` 只在 `accuracy_optin is False` 时清结果，开启时不清旧 marker；`load_estimate` 当前 opt-in 为 True 就原样返回旧 marker。随后 UI 请求不带 `refresh` → server 不重算 → 页面仍显示“未开启”。同理，CLI off 后再 on 期间如果没重新 run，可能把关闭前旧估算当作当前展示。
- **本轮复现**：把 `disabled_status()` 写入临时 `estimate.json`，`load_estimate({"accuracy_optin": True}, path=...)` 返回 `status=not_enabled, optin=False`；`describe_result` 也回“未开启”。
- **影响**：准确率开关状态机自相矛盾：设置已开但面板说未开启，且该状态会一直缓存，只有点刷新才重算；或展示关闭前的旧数字（非当前反馈计算）。用户会以为功能坏了/数据没更新。
- **修法**：`load_estimate` 先验证 `doc.get("schema")==SCHEMA and doc.get("optin") is True and doc.get("status") not in ("not_enabled",)`；不匹配返回 None；也可比较 `generated_at` 与偏好 `updated_at`（on/off 任一次切换都失效）。`set_optin(True)` 不删除也可，但至少不要返回 disabled marker；CLI on 后提示 run 并在 UI `refresh` 处理。
- **测试建议**：① disabled marker + prefs on → None；② 旧 opt-in 结果 + prefs 曾 off→on → 不直接把旧值当缓存（版本/时间戳失效）；③ server `GET /api/accuracy/estimate`（无 refresh）在开启后 old marker 存在时应计算结果而非返回 not_enabled；④ 点击“刷新”正常。
- **信心**：确认（已复现 + 跨文件路径）

### AE-02 ｜ P2 ｜ BUG ｜ SQLite 读错误时返回/写入部分结果，`describe_result` 不提示 `diagnostics.error`

- **位置**：`src/accuracy_estimator_r890.py:644-648,782-799,866-903`
- **证据原文**：
  ```python
  except sqlite3.Error as exc:
      diag["error"] = f"{type(exc).__name__}: {exc}"
  finally:
      conn.close()
  return records, diag
  ```
  调用侧 `records, diagnostics = load_reviewed_records(...); result = compute_estimate(records)` 无条件写文件；`describe_result` 不读取 `diagnostics["error"]`，`status` 只看 `n`。
- **触发条件**：`_connect_ro` 成功后在查询 `human_review_actions`/`event_reviews`/`events` 时抛 `sqlite3.Error`（数据库被其它进程长时间锁住、页损坏、schema 不完整等）。异常被 except 吞掉，之前已 append 的 records 保留；若异常在 `event_reviews`/`events` 阶段，就是**部分样本**估算却返回 `status:"ok"` 与 `n_reviewed>0`；若在第一阶段，则 `n=0`，UI 显示“已开启，但还没有人工复核记录”，掩盖读库失败。
- **影响**：准确率/纠正率在用户不知情时基于残缺样本；或者本可诊断的数据库错误被当成“没有数据”。与模块宣称的“诚实范围”冲突。
- **修法**：把 `diagnostics.error` 提升为硬状态：`status="error"`、不写/不覆盖旧结果，或至少 `result["warning"]`+`describe_result` 首行显示读取错误；在查询异常时不要返回已经拼了一半的 records（本地不完整 → 标 `partial=True` 且 UI 红色警告）。日志别吞。
- **测试建议**：monkeypatch `_connect_ro` 或制造带只读触发器的库让第二阶段抛错 → 结果带 `status=error`/`partial` 且不展示正常百分比；`n=0 + error` 的 describe 不写“尚无已复核样本”而是“读取失败”。无 error 的正常路径保持现有 190 测试。
- **信心**：疑点（锁库/损坏场景未实跑；异常返回部分 records 的代码路径确定，读到这里的读者可复现）

### AE-03 ｜ P2 ｜ BUG ｜ `describe_result` 无论 `ci.level` 是多少都写死“95% CI”

- **位置**：`src/accuracy_estimator_r890.py:882-890,893-899`；`compute_estimate` 接受任意 `level`（`:318-323`）
- **证据原文**：
  ```python
  lines.append(f"{label}：{point:.1%}（95% CI {block['low']:.1%}–{block['high']:.1%}）")
  ...
  detail += f"（95% CI {block['low']:.1%}–{block['high']:.1%}）"
  ```
- **触发条件**：调用 `compute_estimate(records, level=0.90)`（公开纯函数支持）或 `wilson_interval(..., level=0.9)` 后，用 `describe_result` 生成卡片/`card` 字段。返回值 `ci.level=0.9`，但卡片文案仍是“95% CI”。
- **影响**：区间标签确定性错误，用户看到 90% 的窄区间当成 95% 的区间（误差方向是过度自信/低估不确定），与 `ci.level` 字段自相矛盾。UI 目前用默认 0.95 时不触发，但公开 API/未来可调级别会。
- **修法**：从 `result["ci"]["level"]`/`item["ci"]["auto_precision"]["level"]`（或把 level 一并放 block）读取，格式化为 `int(round(level*100))% CI`；如果 block 没 level 就默认 `CI_LEVEL` 不做“95”字面量。
- **测试建议**：`compute_estimate(records, level=.9)` → `describe_result` 文本含“90% CI”且不含“95% CI”；默认路径仍“95% CI”；per_type 行同改。
- **信心**：确认

### CT-01 ｜ **P1** ｜ MISSING ｜ `max_cost_usd_per_execution` 没有消费者，预算门实际不存在

- **位置**：`src/cost_tracker_r885.py:4`（宣称 “per-execution budget guard”）、`:562-619`（`check_budget`）是唯一相关实现；调用点只有 `app/server.py:4952` 的 `GET /api/cost/summary`（读出来直接 jsonify）；`src/`、`app/`、`ui/`、`scripts/` 没有其它调用或使用 `prefs["max_cost_usd_per_execution"]` 的拦截分支。
- **证据原文**（`cost_tracker_r885.py:562-568,592,605-608`）：
  ```python
  def check_budget(self, prefs: Any = None) -> dict[str, Any]:
      """... exceeded True once ... reached ..."""
      ...
      exceeded = spent >= budget - 1e-12
      ...
      return {"exceeded": bool(exceeded), "at_risk": ..., "budget_status": status, ...}
  ```
  `app/server.py:4952`：`budget = tracker.check_budget(prefs)`，紧接着只是把 `"budget": budget` 放进 `/api/cost/summary` 响应；UI `renderCostPill`（`ui/index.html:4860` 起）只渲染 `execution`/`all`/`unknown`，不读 `data.budget`；UI 设置项标题是“单次花费上限 USD（0–100，est.）”，会保存这个字段。
- **触发条件**：用户在设置页把“单次花费上限”设为 0.5 或 0，然后做任何真实 `/api/analyze`、真实模型测试、56/71 张 benchmark；或连续多次 run。所有路径都会继续调模型，没有任何“已超预算，停止/拒跑”的分支。`check_budget` 算出了 exceeded 也没有人看。
- **影响**：预算设置**完全是装饰**，用户以为有硬上限实际没有；对 71 张多并发和高价模型可能造成不受控扣费。与 `R896-S4-03`（共享 tracker 并发置零）是不同问题：就算把并发修好，这个门也不存在；server4 的“预算保护读到别人或空桶”的表述应改为“没有预算保护”。
- **修法**（按最小改动排序）：
  1. 在 analyzer/dispatcher 发每个模型请求前（以及 benchmark 每个 worker 取下一张前）调用 `tracker.check_budget(prefs)`；`exceeded`（以及下述未知价策略）则停止调度并返回可读的 `budget_exhausted`，不再新增花费；已排队的请求要能取消。
  2. benchmark 在 plan 阶段就拒绝明显超出预算的 n，或把上限传给 runner 的调度循环（r878/r887 workers）；不能只在响应尾里报数。
  3. UI 设置下显示“已达上限/剩余/未知价不可判断”，并让 `renderCostPill` 消费 `data.budget`；`/api/cost/summary` 的 budget 不应是唯一出口。
  4. 测试：budget=0 时 analyze 的模型调用次数为 0；预算 0.0006 + 每次 0.0004 时第 2 次前停止；预算只对单次执行有效，新一轮 `start_execution()` 才重置；同时覆盖 analyze 与两种 benchmark。
- **测试建议**：见上；再加一条“设置保存 0.5 → 下一个真实模型请求前计划层能看到同一 prefs”的接线测试，防止再出现“设置了但没人读”。
- **信心**：确认（全仓引用检索：`check_budget(` 仅 `cost_tracker_r885.py` 定义 + `app/server.py:4952`；`max_cost_usd_per_execution` 仅 preferences 默认/校验、UI 保存、这个函数）

### CT-02 ｜ P2 ｜ DESIGN ｜ 有未知单价调用时 `exceeded` 永远 False，预算门对未定价模型天然放行

- **位置**：`src/cost_tracker_r885.py:588-608`
- **证据原文**：
  ```python
  complete = unknown == 0
  exceeded = spent >= budget - 1e-12
  ...
  "exceeded": bool(exceeded),
  "at_risk": bool((not exceeded) and not complete),
  ```
  `check_budget` 测试 `tests/test_prefs_cost_r885.py:454-487` 把“未知价 → exceeded=False, at_risk=True”固定为预期。
- **触发条件**：价格表只有 8 个条目（实际 shipped 是 deepseek×2、glm×2、qwen×2 等少数模型），用户换任何未列出的模型/自定义 base_url 模型 → 每次 `est_cost_usd=None`，`spent` 只累计已知费用（0 或很小），`exceeded` 永远是 False。即便按 CT-01 把门接上，如果调用方只判 `exceeded`（最自然的读法），未知价模型可以无限调用；`at_risk=True` 只是建议字段，不是停。
- **影响**：花真钱但本机无价的模型（大多数用户自配）绕过预算保护；“est. 未知”本应更保守而不是更乐观。当前无门是 CT-01，接门后这会立刻变成实际可绕过的 P1。
- **修法**：预算门用三态 `ok / blocked / unknown_requires_confirmation`；`unknown_cost_calls>0` 且预算启用时，默认 fail-closed（先停，UI 要用户确认继续，或把未知调用按保守上限预估计入），并返回 `can_proceed=False`；至少不要在未知价时给 `remaining_usd` 一个看似确定的值而不阻止继续。可加 `budget_policy: "strict"|"warn"` 配置并在 UI 明确。
- **测试建议**：未知模型 + 预算 0.000001，在 `spent=0` 时也应 `can_proceed=False` 或明确 `unknown_blocked`；设置显式“允许未知价”后才放行；已知免费模型（0 价）不应误伤；混合已知/未知调用的状态表。
- **信心**：确认（语义 + 测试）

### CT-03 ｜ P2 ｜ BUG ｜ 合法 JSONL 但 token 字段非整型时 `summary("all")` 崩溃，累计花费面板 500

- **位置**：`src/cost_tracker_r885.py:344-362`（`read_ledger` 只跳过 JSON 解析失败/非 dict）、`:372-383`（`_add_to_bucket` 直接 `int(record.get(...) or 0)`）、`:549-556`（summary all 调用）；`app/server.py:4936-4962` 接口遇异常整段 500。
- **证据原文**：
  ```python
  prompt = int(record.get("prompt_tokens") or 0)
  completion = int(record.get("completion_tokens") or 0)
  ```
- **触发条件**：`reports/cost_ledger_r885.jsonl` 中被手工编辑、旧版本/第三方写入、部分损坏的一行是合法 JSON 但 `prompt_tokens="abc"` 或 `1.9`/list。`read_ledger` 认为它是 valid dict 保留，`summary("all")` 做 int() 时抛 `ValueError`（不是 OSError）。
- **本轮复现**：临时 ledger 写 `{"model":"m","prompt_tokens":"abc","completion_tokens":0,"est_cost_usd":0}` → `CostTracker.summary("all")` 抛 `ValueError: invalid literal for int() with base 10: 'abc'`。
- **影响**：累计花费、by_model、成本面板整个失败；一条坏行能永久打挂 `/api/cost/summary`，用户越是想看花费越看不到。`read_ledger` 的承诺“malformed/partial lines are skipped”名不副实（只针对非 JSON）。
- **修法**：`_add_to_bucket` 用 `normalize_usage`/同样的容错（只接受有限非负 int，非法则跳过该条并计入 `invalid_records` 诊断，不中断整表）；summary("all") 捕获单行坏数据并继续；`read_ledger` 可保留原行但提供 `strict=False` 选项。不要信任文件里的数值类型。同时负 token/NaN 也应拒绝。
- **测试建议**：混合好/坏行（JSON 垃圾、token 为字符串、负值、1.9、cost 为 NaN）→ summary all 只计好行且返回 `invalid_records>0`；全坏 → calls=0、cost=0、不抛；正常台账数字不变。
- **信心**：确认（已复现）

### CT-04 ｜ P2 ｜ BUG ｜ `estimate_cost(prices={})` 忽略调用方显式空表，改读磁盘价格表

- **位置**：`src/cost_tracker_r885.py:311,333-340`
- **证据原文**：
  ```python
  table = prices if isinstance(prices, Mapping) and _looks_like_table(prices) else load_price_table(prices_path)
  ...
  def _looks_like_table(value: Mapping[str, Any]) -> bool:
      if _row_has_price(value):
          return False
      for row in value.values():
          if isinstance(row, Mapping):
              return True
      return False
  ```
- **触发条件**：调用方显式传 `prices={}`（“没有任何单价可用，全部按未知/只记 token”），或表里所有行不是 Mapping。`_looks_like_table({})` 返回 False → 代码静默调用 `load_price_table(None)` 读项目默认价格表。`prices` 存在表示调用方明确指定了本表，不该 fallback。
- **本轮复现**：`ct.estimate_cost({"prompt_tokens":1000000,"completion_tokens":0}, "glm-4v-flash", prices={})` → `price_known=True, est=0.0, source="free_tier"`（用了磁盘默认表），期望 `price_known=False` 或至少服从显式空表。
- **影响**：调用方想隔离/禁用报价（测试、审计、把某个部署全部标未知）时得到磁盘上的另一套价格；无法预测、可能把本应 unknown 的模型报成有价。与“显式传入优先”的 API 直觉相反。
- **修法**：仅在 `prices is None` 时读文件；`prices` 是 Mapping 时直接当表（先判断是否 flat 行→单行表或报参数错），不要用 `_looks_like_table` 失败就回退到磁盘。若要坚持防呆，显式空表返回 unknown 而不是默认表。同步 `_resolve_price` 的来源标记。
- **测试建议**：`prices={}` + 有价模型 → `price_known False, est_cost_usd None`；`prices=None` 才读 `prices_path`；`prices={model: row}` 正常；`prices` 为 flat row 按中明确约定（文档化）。现有测试只有不传 prices 路径，不覆盖。
- **信心**：确认（已复现）

## 覆盖范围与已读行号

| 文件 | 总行数 | 已读行号（`read` 顺序分段） | 未覆盖 |
|---|---:|---|---|
| `src/model_benchmark_r878.py` | 1052 | 1–280；281–580；581–840；841–1052 | 无 |
| `src/accuracy_estimator_r890.py` | 1041 | 1–260；261–520；521–800；801–1041 | 无 |
| `src/risk_benchmark_r887.py` | 718 | 1–300；301–600；601–718 | 无 |
| `src/cost_tracker_r885.py` | 634 | 1–320；321–634 | 无 |
| **合计** | **3445** | **3445/3445 = 100%** | **无** |

- 说明：`risk_benchmark_r887.py` 的 718 是 `read` 工具/ `Path.read_bytes().count(b"\n")` 的行号（即 Python `splitlines()==718`）；PowerShell `Get-Content` 的 `.Count` 显示 666 是它的行拆分怪癖，本报告统一用 `read` 工具/Python 行号。
- 另读（抽查，不计入上面的覆盖）：`tests/test_model_benchmark_r878.py`、`tests/test_accuracy_estimator_r890.py`、`tests/test_risk_benchmark_r887.py`、`tests/test_prefs_cost_r885.py` 的关键用例并全量跑 190 passed；`app/server.py` 的 4540–4660、4880–4988、5115–5260 等成本/评测/准确率接口；`ui/index.html` 的 4780–4890、4818–4860 费用与准确率渲染；`src/human_review_loop.py` 的 HRA/undo 写入片段；`configs/model_prices_r885.json` 价格表。
- 未审模块：其它 `src/*`、server/UI 全文件、scripts CLI 全量均不在本报告范围；仅用它们确认调用关系。未做联网模型调用；未评测准确率分数。

## 与既有审计 / 其它 lane 的关系

- **r883 仍存在**：只有 **MB-03**（`AUDIT_SECURITY_r883.md:152-153` 的跨源 302 转发 Bearer，原证据在 `scripts/model_benchmark_r878.py`，本轮确认 `src/model_benchmark_r878.py:756-768` 同码未修）。r883 的 `AUDIT_CODE_r883.md` 没有针对这四个 src 文件的其他条目；其余 17 条为 r896 新增。
- **与 R896-S4-03 去重**：server4 已报“共享单例 CostTracker 的 execution bucket 被并发 start_execution 重置”。本报告没有重复列入 CT 并发；但请保留其修法。补充：其文字假设有“预算保护”，实际由本报告 CT-01 证明没有；R896-S4-02（benchmark 适配器丢 usage）也已覆盖 server 侧，本轮 MB-04 只讲引擎侧“即便 usage 已拿到，带 error 仍被过滤”的独立缺陷。
- **与 LLM-02 同模式**：MB-06（benchmark 自己的 `extract_json` 取第一个对象）与 `src/llm.py` 的多围栏取最后一个问题同根，但 benchmark 路径不走 llm.extract_json，文件/行号独立；若 lead 按根因合并可只修一处公共 helper。
- **未报告的已核对项**：`ap50` 的 conf 降序贪心匹配 + all-point 插值、`iou`、`latency_stats`/`_pct` 都是自洽的；r887 `score_risk` 的 missing→abstain、unknown→仅报告、gap 违规、per-type 与 r817 parity 测试均通过，未发现独立新 bug；accuracy 的 opt-in fail-closed、只读 sqlite、Wilson 公式、auto/simulated 过滤与 undo 生效语义有测试覆盖且代码自洽；cost 的 token 单价算术、price_hints 覆盖、零价模型、单价表 unit 防误缩放、单实例内锁都正常。`set_optin(false)` 不自动删除旧结果文件是 `docs/PRIVACY_r890.md:60` 的明文设计（且 UI 的保存路径会调 `clear_estimate`），按“有依据才报”不列 bug。超长函数/重复常量等纯风格不报。

## 复现脚本

- `D:\XHHinfo\tmp\audit_bench_probe_r896.py`：MB-01/02/04/06/07 等检测 + CT-03/04（只建 tmp 临时文件）。
- `D:\XHHinfo\tmp\audit_bench_probe2_r896.py`：AE-01、MB-07 两模块差价、start_execution 重置、scale 反向。
- `D:\XHHinfo\tmp\audit_bench_probe3_r896.py`：MB-10、MB-11。
- 以上均不写项目源/配置/数据；临时目录随 `TemporaryDirectory` 清理，`persist=False` 的 tracker 不落 ledger。
