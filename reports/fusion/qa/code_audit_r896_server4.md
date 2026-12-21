# 逐行代码审计 · r896 · server.py 第 4501–5946 行（audit-server-4）

- 审计对象：`app/server.py` 第 **4501–5946** 行（r892/r893 新路由：模型档案 profiles、偏好 preferences、花费 / 准确率自评、benchmark、video、stream、analysis_records、PDF，以及 `report_download_base_name` / `_find_report_json` / `make_benchmark_llm_call` / `_import_src_r892`）。
- 方式：按行号**连续分段通读** 4501–4800、4801–5100、5101–5400、5401–5700、5701–5946（共 1446 行，无跳读）；可疑处跨文件核对调用方/引擎/测试，并在 `D:\XHHinfo\tmp` 用 Flask `test_client` 写最小复现（全部用临时项目根；未联网、未调模型、未改 app/src/ui/tests、未 commit、未删数据）。
- 快照：`app/server.py` SHA256 前 12 位 `69E99D79AF25`（mtime 2026-12-21 21:21:12）。
- 用户 21:57 已改向：**不追准确率指标**；本文不评价 AP50/漏报率等数字，只写 bug / 反人性设计 / 该有但没有 / 安全。
- 旧审计已读并对照：`AUDIT_CODE_r883.md`、`AUDIT_SECURITY_r883.md`。**r883 已修的没有重复**（如 stream 凭据打码 `redact_url` / query-token、probe/grab 超时 release、video/stream 独立 job 目录、r883 P1-3、P2-9、P2-10、P3-7 已修）。仍存在的列在后半并标「r883 仍存在」，**不计入本轮新发现数**。

## 0. 结论摘要

| 级别 | 本轮新发现 |
|---|---:|
| P0 | 1 |
| P1 | 1 |
| P2 | 9 |

另：r883 仍存在 **5** 条（旧 P2/P3，不重复计数）。最重 3 条：

1. **R896-S4-01（P0，SECURITY）**：`GET /api/analysis_records/<path:record_id>` 把 `record_id` 原样交给 `load_analysis_record`，后者只要看到「以 `.json` 结尾且存在」就当直接文件路径读。Flask 实测：临时建一个含 `FAKE_AUDIT_SECRET` 的 JSON 放项目外，GET 绝对路径得到 **200 且 report 原样回出**；`configs/llm_profiles.json`（profile 有 `api_key` 字段）、`configs/llm_config.json` 都是合法 JSON。= **任意 JSON 文件读（可含 API Key）**。
2. **R896-S4-02（P1，BUG）**：`make_benchmark_llm_call` 的 `_call` 里写死 `"usage": None`；而 `llm.py` 的 `analyze_images` 本来就只返回 `extract_json(...)`，provider 的 usage 被丢掉。所有**真实** benchmark 的 `tokens` 恒 0 / `n_with_usage=0`，随后 server 又把 `cost_estimate` 的估算 token 记入台账并置 `cost_recorded=True`——估算被当作已测 usage。
3. **R896-S4-03（P2，BUG）**：`_r892_cost_tracker` 是 create_app 闭包里的**单例**；每次 analyze 末尾 `start_execution()` 清空同一份 bucket，benchmark 开始也清同一个 bucket。并发两个分析 / 分析+评测时，「本次花费」、`execution_id`、budget 判断全部串账。

### 总表

| ID | 级别 | 分类 | 标题 | 位置 | 状态 | 信心 |
|---|---|---|---|---|---|---:|
| R896-S4-01 | P0 | SECURITY | 分析记录详情把 record_id 当文件路径，任意 `.json` 可读（含配置里的 API Key） | app/server.py:5723-5736；src/report_pdf_r875.py:1422-1425 | 新 | 确认（Flask 实测） |
| R896-S4-02 | P1 | BUG | 真实 benchmark 的 usage 被适配器写死为 None；tokens 恒 0，台账把估算写成已测 | app/server.py:5903-5914、5213-5226；src/llm.py:840-855、985-997 | 新（已知问题，已复现） | 确认（假客户端实测） |
| R896-S4-03 | P2 | BUG | 共享单例 CostTracker 的 execution bucket 被并发 start_execution 重置，花费串账 | app/server.py:4545-4553、4596、5155-5158、4952 | 新 | 确认 |
| R896-S4-04 | P2 | SECURITY | 视频/评测 job 响应泄漏本机绝对路径（只剥了 frame_path） | app/server.py:5251-5253、5391-5398；src/video_analyzer_r876.py:643-685 | 新 | 确认（Flask 实测） |
| R896-S4-05 | P2 | BUG | 监控流「抓一帧」固定文件名：第二次抓取覆盖第一次，frame_url 永远相同 | app/server.py:5500-5515；src/stream_ingest_r876.py:1244、1299-1301 | 新 | 确认（实测两次同 URL） |
| R896-S4-06 | P2 | BUG | /api/stream/snapshot 对非法 URL 回 500，而 probe 回 200、start 回 202 异步报错 | app/server.py:5496-5506；src/stream_ingest_r876.py:1283、431 | 新 | 确认（Flask 实测） |
| R896-S4-07 | P2 | BUG | 4 个 POST 端点不校验 JSON 顶层是 dict：传数组 → AttributeError 500 | app/server.py:4854-4856、5473-5475、5495-5497、5531-5533 | 新 | 确认（Flask 实测） |
| R896-S4-08 | P2 | DESIGN | 视频/流/评测产物无任何留存上限或清理：内存 prune 不删盘，坏上传也永久落盘 | app/server.py:4555-4564、5297-5307、5554 | 新 | 确认 |
| R896-S4-09 | P2 | MISSING | 历史索引 `history_r893.jsonl` 只写没读；三类 job 只存内存，重启后全部 404 | app/server.py:5229-5247、5269-5276、4531-4533 | 新 | 确认 |
| R896-S4-10 | P2 | BUG | PDF 缓存只按 report mtime + 原路径原地写：模板/图片变了仍给旧 PDF，失败/并发可留下坏文件 | app/server.py:5756-5765；src/report_pdf_r875.py:1167-1171、1123-1126 | 新（与 r883 P3-6 相关） | 确认 |
| R896-S4-11 | P2 | DESIGN | 监控流「停止」在采集阶段完全无效，最多要等 36 秒；接口却先回 ok | app/server.py:5556-5610、5669-5678 | 新 | 确认 |
| R896-S4-12 | P2 | BUG | PDF「待人工复核」仍用 needs_review（单项 flag），不用 pending_review（队列） | src/report_pdf_r875.py:883、1344、1352-1353 | r883 P2-7 仍存在 | 确认 |
| R896-S4-13 | P2 | BUG | 时间线只按数组相邻判断连续；丢帧（时间跳变）仍合并成一个「持续风险」事件 | src/video_analyzer_r876.py:486-518；src/stream_ingest_r876.py:1257-1258 | r883 P2-13 仍存在 | 确认 |
| R896-S4-14 | P2 | BUG | `_box_to_percent` 仍以 `max<=1.5` 猜归一化：小图左上角像素框被画成全图 | src/report_pdf_r875.py:519-527 | r883 P3-4 仍存在（旧 P3，本轮按三档记 P2） | 确认 |
| R896-S4-15 | P2 | BUG | PDF 的 `resolve_report_image` 仍接受报告里任意绝对路径图片并嵌入 | src/report_pdf_r875.py:390-425 | r883 P3-5 仍存在（旧 P3→P2） | 确认 |
| R896-S4-16 | P2 | BUG | `generate_pdf` 仍先 unlink 旧 PDF，失败会丢上一份；盖章临时名仍固定 | src/report_pdf_r875.py:1167-1171、1123-1126 | r883 P3-6 仍存在（旧 P3→P2） | 确认 |

---

## 1. 详情（本轮新发现）

### R896-S4-01 ｜ P0 ｜ SECURITY ｜ 分析记录详情把 record_id 当文件路径，任意 `.json` 可读（含配置里的 API Key）

- **位置**：`app/server.py:5723-5736`（`api_analysis_record_detail`）；根因 `src/report_pdf_r875.py:1422-1431`（`load_analysis_record`）。
- **证据原文**（server.py 5727-5736）：
  ```python
  loaded = rp.load_analysis_record(record_id, root=project_root)
  ...
  rec = dict(loaded.get("record") or {})
  rec.pop("report_path", None)
  return jsonify({"ok": True, "record": rec, "report": loaded.get("report") or {}})
  ```
  （report_pdf_r875.py 1422-1425）：
  ```python
  direct = Path(wanted).expanduser()
  candidates: List[Tuple[Path, Path]] = []
  if direct.suffix.lower() == ".json" and direct.is_file():
      candidates.append((direct.resolve().parent.parent, direct.resolve()))
  ```
  路由是 `<path:record_id>`，不做任何格式校验；`load_analysis_record` 的 docstring 也明说 record_id「或直接给 `*_report.json` 的路径」，而且 `is_file()` 对**项目根之外**的绝对路径同样成立。
- **触发条件**：能访问本地服务的 HTTP 客户端（Host 为 127.0.0.1/localhost；Origin 为空或同源，见 1520-1526）发：
  `GET /api/analysis_records/D:/XHHinfo/projects/lab-safety-agent-v0.1/configs/llm_profiles.json`
  （正斜杠路径实测 200；`test_client` 传反斜杠字符串也 200）。**本轮实测**（临时项目 + 临时 JSON，marker `FAKE_AUDIT_SECRET` 放项目外）：带真实盘符的绝对路径返回 **200**，`report` 就是原文件对象，`report.api_key == "FAKE_AUDIT_SECRET"`；两种分隔符都命中。快照里 `configs/llm_profiles.json` 的 profile 记录含 `api_key` 字段、`configs/llm_config.json` 也含 `api_key`（当前快照里为空值；用户配置过 Key 时就有明文）。也可读任意其它 `.json`（数据标注、用户数据等）。
- **影响**：限定在 `.json` 的**任意本机文件读**，绕过「只读 reports/sessions 下分析记录」的边界；可把模型 API Key 从配置里带出到 HTTP 响应/前端。跨站 fetch 会被 `guard_local_host` 的 Origin 判断拦，因此不是「任意网页可直接读」，但任何本机 HTTP 调用、同源页面、扩展/本机低权限程序都能读——仍是凭据泄露面（按本轮口径 P0）。
- **修法**：① `load_analysis_record` 增加 `allow_path=False` 默认值，删除/关闭直接路径分支；只允许 `list_analysis_records()` 扫出的 id / sample_id / title / 目录名，并校验最终 `report_path.resolve().is_relative_to(<允许的 session roots>)`（Windows 用 `Path.is_relative_to` 或 relative_to 抛错判断）。② server 端在调用前拒绝含 `/`、`\`、`:`、`..` 或形如 `*.json` 的 record_id，返回 400/404。③ 保留 PDF 的 `?record_id=` 路径同理。④ 清理响应里 report 的绝对路径字段。
- **测试建议**：用 `tmp_path` 在项目外写 `outside.json`，断言 `GET /api/analysis_records/<绝对路径>`、`<相对路径>`、`..%2F`、`%5C`、盘符路径全部 404/400 且响应不含 marker；合法 `rid` 仍 200；在 server 与 report_pdf 单测各加一条；`llm_profiles.json` 作为测试载荷时断言响应没有 `api_key`。
- **信心**：确认（Flask `test_client` 动态复现；`D:\XHHinfo\tmp\audit_s4_repro.py`）。

### R896-S4-02 ｜ P1 ｜ BUG ｜ 真实 benchmark 的 usage 被适配器写死为 None；tokens 恒 0，台账把估算写成已测（已知问题，确认）

- **位置**：`app/server.py:5903-5914`（`_call`）、`5213-5226`（成本台账）；根因 `src/llm.py:840-855`、`985-997`（`analyze_images` 只返回 `extract_json(self._content(data))`，不返回 usage；grep `usage` 该文件 0 命中）；另一条路 `src/model_profiles_r888.py:1336-1389` 构造的也是这两类 llm.py 客户端；可参考 `src/dispatcher_llm_r884.py:396-415` 的 `_capture_client_usage`。
- **证据原文**（server.py 5906-5910）：
  ```python
  data = client.analyze_image(prompt, _Path(image_path), task="benchmark")
  text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
  return {"text": text, "usage": None,
          "latency_s": round(time.perf_counter() - started, 3),
          "model": model, "error": None}
  ```
  异常分支同样 `"usage": None`（5912）。`llm.py:851-852`：
  ```python
  data = self._post([{"role": "user", "content": content}])
  return extract_json(self._content(data))
  ```
  `_post` 的原始响应里有 usage，但 `analyze_images` 只把解析出的 JSON 返回；dispatcher 的 `_capture_client_usage` 用「包装 `client._post`」解决过同一问题，benchmark 这条路没有用。
- **触发条件**：任何 `mock=false` 的 `POST /api/benchmark/run`（当前设置模型或 profile 都同样）。**本轮最小复现**（假客户端 `_post` 返回 `{"usage":{"prompt_tokens":11,"completion_tokens":7}}`、`_content` 同 llm.py）：`make_benchmark_llm_call(... )('x.jpg','p')` 返回 `usage=None, text='{"boxes": []}'`；只有 `_post` 里有 usage，适配器丢了。
- **影响**：① 两个评测引擎 `result["tokens"]` 恒为 `prompt_tokens=0, completion_tokens=0, n_with_usage=0`；② server 在 5219-5226 发现加起来<=0，于是取 `cost_estimate["tokens"]["in_total"]`（默认 1000/图）与 out 区间中点（默认 750/图），`tracker.record(...)` 后把 `cost_recorded` 置 True，并写进 `history_r893.jsonl` 的 `cost_recorded`——**估算 token 被记成「有 usage 的实测」**；③ `/api/cost/summary` 的 note 说「真实模型评测的 token usage 都会记入台账」、UI 在 `tokens` 为 0 时却说「客户端未回传 usage（按估算 token 记账）」，而台账行里没有「这是估算」的标记；④ 用户无法用令牌数核对账单，预算按猜的数算。
- **修法**：只改 server 适配器即可：在 `make_benchmark_llm_call` 构造完 client 后包装 `client._post`，把原始响应里的 `usage`（OpenAI 的 `prompt_tokens/completion_tokens`、Anthropic 的 `input_tokens/output_tokens`，可复用 `model_dispatcher_r880._usage_from_raw`）归一后暂存。**必须 thread-local**：评测引擎用 `ThreadPoolExecutor(max_workers=workers)` 共享同一个 client，一个共享 dict 会串线程。每次 `_call` 开始前清 thread-local，调用后取 `usage` 放进返回字典；异常也清。另一方案是让 llm.py 客户端把 last usage 暴露为线程局部属性。修完后，5219-5223 的估算回退只应在确实无 usage 时走，并且 ledger 行/`cost_recorded` 要区分「实测 vs 估算」（例如 `usage_source: "provider"|"estimate"`）。
- **测试建议**：① 假 `_post` 返回 usage 11/7 → `call(...)["usage"] == {"prompt_tokens":11,"completion_tokens":7,...}`；② 8 线程并发调用不同 token 数的假 client → 每次返回的 usage 与自己那次一致；③ 抛异常时 usage 为 None；④ 端到端 mock 之外用假 client 跑 `run_model_benchmark`，断言结果 `tokens.prompt_tokens>0`、`n_with_usage==n`；⑤ 断言没有 usage 时 `history.cost_recorded` 不得为 true（或带 estimate 标记）。
- **信心**：确认（已知问题；假客户端最小复现 + 代码静态链路）。

### R896-S4-03 ｜ P2 ｜ BUG ｜ 共享单例 CostTracker 的 execution bucket 被并发 start_execution 重置，花费串账

- **位置**：`app/server.py:4545-4553`（`_r892_tracker()` 单例）、`4596`（每次 analyze 末尾 `tracker.start_execution()`）、`5155-5158`（每次非 mock benchmark 开始 `tracker.start_execution()`）、`4952`（cost summary 的 `check_budget(prefs)` 读 execution bucket）。
- **证据原文**（4594-4596）：
  ```python
  tracker = _r892_tracker()
  try:
      execution_id = tracker.start_execution()  # 一次 analyze = 一次执行（「本次」花费）
  ```
  （5155-5158）：
  ```python
  tracker = _r892_tracker()
  try:
      if not mock_flag:
          tracker.start_execution()  # 「本次花费」= 最近一次真实评测
  ```
  `CostTracker.start_execution`（`src/cost_tracker_r885.py:438-444`）会 `self._bucket = _empty_bucket(); self._by_model = {}`，`record` 把结果加进当前 `self._bucket` 并用当前 `_execution_id` 写 ledger。整个 app 只有一个 tracker 实例。
- **触发条件**：两个 `/api/analyze` 并行（或页面/脚本并发）；或一个真实 benchmark 正在跑（几分钟）期间用户又做了分析 / 再开一个 benchmark。后到的 `start_execution()` 立刻清掉前一个的计数，前一个的 records 随后记进后一个的 execution_id；`summary("execution")`、响应里的 `cost["execution_id"]`/`records`、`check_budget` 都以最后一个为准。基准线程运行期间新分析也会把 benchmark 的 `tracker.record` 记到分析的 bucket 里。
- **影响**：「本次」花费/预算判断、ledger 的 execution_id 归属会混/丢；预算保护读到的是别人或空桶。不是安全/结论问题，但花费数据错误且用户无法察觉。
- **修法**：不要共享可变 execution bucket：每次请求/评测新建 `CostTracker(ledger_path=..., prices_path=...)`（各自 `start_execution`，`record` 自带各自 execution_id；共享 ledger 的 append 用模块级锁/单写者）；或把 `record(..., execution_id=...)` 与 summary/budget 改成按 execution_id 分桶的纯查询。`/api/cost/summary` 的 `all` 从 ledger 汇总不受影响，execution 要传当前 id。
- **测试建议**：模拟两个并发 analyze（或直接调用 tracker 逻辑），断言两次响应的 `execution_id` 不同、各自 records 只含自己的 2 条、ledger 每行 execution_id 对应正确；在 benchmark 线程 `start_execution` 后紧接 analyze 的 `record` 不应进入同一桶。
- **信心**：确认（代码路径确定；并发场景未压测）。

### R896-S4-04 ｜ P2 ｜ SECURITY ｜ 视频/评测 job 响应泄漏本机绝对路径（只剥了 frame_path）

- **位置**：`app/server.py:5251-5253`（benchmark job 的 `result_path: str(result_path)`）；`5391-5398`（`_r892_video_public` 只 `fr.pop("frame_path")`）；`src/video_analyzer_r876.py:643-685` 返回的 `video` / `meta.video` / `meta.frames_dir` / `prompt.path` 全是绝对路径。
- **证据原文**：`result_path` 绝对：`cur.update({... "result_path": str(result_path), ...})`（5251-5253），而同一 job 写的 history 行（5238）用的是相对路径 `reports/benchmark_r892/...`——两个口径。视频侧 `_r892_video_public` 只对 `frames` 做 `fr.pop("frame_path", None)`，`res["video"]`、`res["meta"]["frames_dir"]`、`res["prompt"]["path"]` 原样深拷贝返回。
- **触发条件**：`GET /api/video/jobs/<job_id>` 在 done 后；`GET /api/benchmark/jobs/<job_id>` 在 done 后。**本轮实测**（mock 视频，Flask test_client）响应 `result.video`、`result.meta.video` = `D:\XHHinfo\tmp\...\runs\video_r892\<id>\input.mp4`，`result.meta.frames_dir` = `...\frames`，`result.prompt.path` = 仓库里 prompt 的绝对路径；benchmark `job.result_path` = `D:\XHHinfo\tmp\...\reports\benchmark_r892\<id>_bbox56.json`。现有测试 `test_ui_wave2_r892.py:424` 只断言 frames 里没有 `frame_path`，所以这里漏了。
- **影响**：浏览器/响应拿到 Windows 用户名、项目绝对路径、用户临时项目根路径；与本文件其它接口刻意隐藏绝对路径（`api_analysis_records` 专门 pop `report_path`、测试断言 `str(project) not in raw`）的约定不一致，属隐私/信息暴露。
- **修法**：`_r892_video_public` 深拷贝后删除/改写 `video`、`meta.video`、`meta.frames_dir`、`prompt.path`（只留 basename 或相对 `runs/video_r892/<id>/...` 的 posix 相对路径）；benchmark job 的 `result_path` 改相对路径（与 history 一致），或对外字段改名 `result_file` 相对路径；测试断言整个 job JSON 不含 `str(project_root)` / 盘符。
- **测试建议**：在现有 video/benchmark e2e 测试末尾加 `assert str(project) not in r.get_data(as_text=True)`、`assert "frames_dir" not in res["meta"]` 且 `result_path` 不以盘符开头。
- **信心**：确认（Flask 实测；`D:\XHHinfo\tmp\audit_s4_repro2.py`）。

### R896-S4-05 ｜ P2 ｜ BUG ｜ 监控流「抓一帧」固定文件名：第二次抓取覆盖第一次，frame_url 永远相同

- **位置**：`app/server.py:5500-5515`（`api_stream_snapshot`，`out_dir=snap_dir` 固定）、`5518-5525`（snapshot 文件路由）；`src/stream_ingest_r876.py:1244`（名字 `f"{prefix}_{sequence:03d}_{timestamp:09.2f}s.jpg"`）、`1299-1301`（`pull_once` 固定 `prefix="pull"`、`n=1`）。
- **证据原文**：`grab_frames` 里 `name = f"{prefix}_{sequence:03d}_{timestamp:09.2f}s.jpg"`；`pull_once` 调 `grab_frames(source.url, n=1, fps=1.0, max_seconds=timeout, out_dir=out_dir, prefix="pull", timeout=timeout)`。对本地/HTTP 文件第一帧 `POS_MSEC=0`，`timestamp=0.0` → 名字永远 `pull_001_000000.00s.jpg`。
- **触发条件**：同一页面/两个用户连续点两次「抓一帧」，或抓同一秒（PTS 相同）的任意两次；对同一文件永远命中。**本轮实测**：对同一 mp4 连发两次 `/api/stream/snapshot`，两次 `frame_url` 均为 `/api/stream/snapshots/pull_001_000000.00s.jpg`，文件被覆盖。
- **影响**：第一次的快照被静默覆盖（没提示），两个浏览器标签/两次对话共享同一文件名；浏览器按 URL 缓存，可能一直显示旧图；并发抓帧时两个线程同写一个 jpg，可能互相踩坏。
- **修法**：`pull_once` 允许传 `prefix` 或用 uuid/`time_ns` 生成唯一文件名（或 server 用临时目录/每次不同 out_dir）；给 snapshot 响应加 `Cache-Control: no-store`；可保留最近 N 张并清理。
- **测试建议**：连续两次 snapshot 断言 `frame_url` 不同、两个文件都在、`GET` 各自返回本次内容；并发两次也不得同路径。
- **信心**：确认（Flask 实测两次同 URL；`audit_s4_repro2.py`）。

### R896-S4-06 ｜ P2 ｜ BUG ｜ /api/stream/snapshot 对非法 URL 回 500，而 probe 回 200、start 回 202 异步报错

- **位置**：`app/server.py:5496-5506`（snapshot 只 catch 了 `_r892_stream_url` 的 ValueError，`si.pull_once(...)` 裸调）；`src/stream_ingest_r876.py:1283`（`pull_once` 第一行 `source = describe_stream(url)` 在 try 外）、`431`（`describe_stream` 抛 ValueError）；对照 `api_stream_probe` 的 `try: ... except Exception`（5483-5487）。
- **证据原文**：`result = si.pull_once(url, timeout=timeout, out_dir=snap_dir, save=True)`；`pull_once` docstring 说「不抛异常，返回结构化结果」，但 `describe_stream` 的 ValueError 会穿透。`_r892_stream_url`（5435-5437）在 `url` 非空时直接 `return url`，没有先做 `describe_stream` 校验。
- **触发条件**：`POST /api/stream/snapshot {"url":"rtsp://admin:Secret123@127.0.0.1:abc/live"}`（端口 `abc`、畸形 URL、非法端口等）。**本轮实测**：snapshot → **500** `{"ok":false,"error":"服务器处理失败，请查看服务端日志"}`；同 URL probe → 200 + `{"error":"探测失败：ValueError",...}`；start → 202，后台线程 `phase=done,status=error`（worker 日志里 ValueError 重复刷 traceback）。密码均被打码（`Secret123` 不在响应中）。
- **影响**：用户得不到「哪里填错」的可操作原因（500 还引导去查日志）；同一校验在不同暧昧时机返回 3 种状态，前端只能显示统一失败；日志产生无意义 traceback。功能不崩但明显不一致。
- **修法**：`_r892_stream_url` 拿到 URL 后先调用 `si.describe_stream(url)` 做校验（返回文中脱敏的 ValueError/StreamIngestError 转 400 的中文消息）；`api_stream_snapshot` 把 `si.pull_once` 包在 `try/except Exception` 里（或修 `pull_once` 把 `describe_stream` 放进 try）。start 在 202 之前做同样的同步校验，避免把必然失败的任务变成异步 error。
- **测试建议**：参数化 `rtsp://u:p@h:abc/x`、`http://` 空 host、`rtsp:/u:p@h`（缺斜杠）分别打 snapshot/probe/start，断言三者都是 400/结构化 error，响应不含密码；合法 URL 的 200/202 不变。
- **信心**：确认（Flask 实测；`audit_s4_repro2.py` 的 500 traceback）。

### R896-S4-07 ｜ P2 ｜ BUG ｜ 4 个 POST 端点不校验 JSON 顶层是 dict：传数组 → AttributeError 500

- **位置**：`app/server.py:4854-4856`（`api_profiles_test`）、`5473-5475`（`api_stream_probe`）、`5495-5497`（`api_stream_snapshot`）、`5531-5533`（`api_stream_start`）：都写 `body = request.get_json(silent=True) or {}` 然后直接 `body.get(...)`；同一文件其它写接口（如 `api_profiles_add` 4773-4775、`api_benchmark_run` 5104-5106、`api_preferences_save` 4896-4898）都正确做了 `isinstance(body, dict)`。
- **触发条件**：`POST /api/profiles/x/test`、`/api/stream/probe`、`/api/stream/snapshot`、`/api/stream/start` 的 JSON body 给 `[1,2]`（或字符串/数字）。**本轮实测**：`POST /api/profiles/nope/test` body `[1,2]` → `AttributeError: 'list' object has no attribute 'get'`（TESTING 模式下直接抛出；生产模式 500 JSON）。对 stream probe 同理（body 为数组时在 `_r892_stream_url` 里 `.get` 就炸，只有 ValueError 被捕获）。
- **影响**：客户端/脚本出错时收到 500 而非 400，把接口参数错误伪装成服务器故障；日志噪声。边角 UX bug。
- **修法**：4 处统一 `body = request.get_json(silent=True); if not isinstance(body, dict): return jsonify({"ok":False,"error":"请求体必须是 JSON 对象"}), 400`；或提取公共 helper。`request.get_json(silent=True)` 返回 None 时也可按空 dict（timeout 用默认），但 list/str 必须 400。
- **测试建议**：参数化 4 个端点 body=`[]`、`"x"`、`1`，断言 400 且 `ok:false`、无 traceback；body 为空或 `{}` 仍按原默认行为。
- **信心**：确认（Flask 实测 profile test 500）。

### R896-S4-08 ｜ P2 ｜ DESIGN ｜ 视频/流/评测产物无任何留存上限或清理：内存 prune 不删盘，坏上传也永久落盘

- **位置**：`app/server.py:4555-4564`（`_r892_prune` 只 `jobs.pop(key)`）、`5297-5307`（视频先 `job_dir.mkdir(...); upload.save(saved)`，再 probe；probe 失败直接 400，不回删目录）、`5554`（stream job_dir）、`5500-5502`（snapshot 目录）、`5208-5212`（benchmark 结果 JSON 与 history 只追加）、`5244`（history 只 append）。全文件 grep 不到对这些目录的 `rmtree`/`unlink`。
- **触发条件**：日常使用即累积：每次 `/api/video/analyze` 落一份原视频（全局 64MB 上限）+ 最多 600 帧 jpg；每次 `/api/stream/start` 落最多 60 帧；每次抓帧落 jpg；每次 benchmark 落完整结果 JSON；`_r892_prune` 只丢内存里的 job 字典（>24 个时），磁盘永不清。上传一个名为 `*.mp4` 的坏文件 → 400，但 `runs/video_r892/<id>/input.mp4` 留在盘上且没有任何 job 能引用它。
- **影响**：磁盘无限增长（用户越来越常见的 64MB 视频几次就数 GB）；用户传过的监控/实验室视频长期留在本机 `runs/`，没有删除按钮或提示；无「清理」API。反人性 + 存储/隐私风险。
- **修法**：加保留策略（如仅保留最近 N 个 / TTL 7 天，启动或 prune 时清目录并将 job 的磁盘路径与记录表关联）；probe 失败/线程异常时在 finally 删除本次 job_dir；snapshot 同样纳入清理；暴露删除接口并在 UI 标注「保留 N 天」。至少给文档/配置项设上限。
- **测试建议**：连续提交 >24 个 mock 任务后断言旧 job 目录被删/上限生效；坏上传返回 400 后 `runs/video_r892` 不新增目录；视频任务失败也不留半成品；保留数量可配置。
- **信心**：确认（代码中无清理路径；grep 复核）。

### R896-S4-09 ｜ P2 ｜ MISSING ｜ 历史索引 `history_r893.jsonl` 只写没读；三类 job 只存内存，重启后全部 404

- **位置**：`app/server.py:4531-4533`（三个 job dict 都是 `create_app` 闭包内的内存变量）；`5229-5247`（每次 benchmark 完成追加 `history_r893.jsonl` + 写 `reports/benchmark_r892/<job_id>_dataset.json`）；`5269-5276`/`5400-5407`/`5660-5667` 只有 `GET .../jobs/<job_id>`，没有 list/history 路由（全文件 grep `history_r893` 仅 5244 一处）。
- **触发条件**：服务重启（或 `_r892_prune` 淘汰）后：`/api/benchmark/jobs/<旧id>` → 404，`/api/video/jobs/<旧id>` → 404，`/api/stream/jobs/<旧id>` → 404；视频结果 JSON 还在盘上、benchmark 的完整结果 JSON 与 history 行也还在，但界面上没有任何入口能列/看。
- **影响**：用户跑完一次费钱的 56/71 评测，刷新/重开服务/隔天回来就找不到结果；「我的分析记录」只有 `/api/analysis_records`（reports/sessions 的分析报告），不含 benchmark/video/stream；写了 history 索引却无反查询 = 该有但没有的「历史/回看」能力。视频抽出来的帧也因取不到 job 而无法访问。
- **修法**：加 `GET /api/benchmark/history?limit=` 分页读 jsonl（指向结果文件的相对路径），或启动时把 `reports/benchmark_r892/*.json` 重建 job 索引；视频/流结果 `result.json` 已存盘（server 5360-5361）可在启动时重建只读 job；把三类结果摘要纳入「我的分析记录」或单独历史页。
- **测试建议**：完成一个 mock benchmark → 重建 create_app（模拟重启）→ `GET /api/benchmark/history` 能拿到该行且能打开结果；`GET /api/video/jobs/<id>` 重启后仍可读（或列表能看到）；非法 id 仍 404。
- **信心**：确认（路由 grep；无读索引入口）。

### R896-S4-10 ｜ P2 ｜ BUG ｜ PDF 缓存只按 report mtime + 原路径原地写：模板/图片变了仍给旧 PDF，失败/并发可留下坏文件

- **位置**：`app/server.py:5751-5765`（缓存键 `reports/pdf_r892/{safe}_{sha1(rid)[:8]}.pdf`；`stale = (not out_pdf.is_file()) or out_pdf.stat().st_mtime < src_mtime`，只比较 record 的 `report_path`）；`src/report_pdf_r875.py:1167-1171`（`generate_pdf` 直接 `pdf_path.unlink()` 再让 Edge 写同一路径）、`1123-1126`（盖章临时名 `stem + ".stamped.pdf"` 固定）、`render_record_pdf` 无锁。
- **触发条件**：① 报告 JSON 没变，但改 `configs/ux_copy_r875.json`（文案）、PDF 模板/代码、或报告引用的图片/裁剪图变了 → 仍命中旧缓存（只比 report mtime）。② 某次 `render_record_pdf` 失败：`generate_pdf` 先 unlink 了旧 PDF；如果 Edge 写了一半（或 `out_pdf` 的 mtime 已比 report 新而 `ok=false` 没被检查），下一次请求 `stale=false` 就直接 `send_file` 这个半成品。③ 两个浏览器并发对同一 rid 请求 PDF：都判断 stale → 同时 `unlink`/写同一 out_pdf，且盖章临时名相同。④ 即使缓存命中，rollup 也不比对 source 的其它字段（`report_path` 不存在会 exception 500）。
- **影响**：用户下载到旧版本结论的 PDF（与新 JSON/新文案不一致）、或坏/空 PDF；并发时旧有效 PDF 被删/互相覆盖。r883 P3-6 的「先 unlink 旧文件」在新 PDF 路由下被放大。
- **修法**：缓存旁存源指纹（report + 图片 mtime + 模板/ux_copy hash，或对渲染后的 HTML 取 sha256）并比对；生成到同目录唯一临时文件（含 pid/uuid），全部校验通过后 `os.replace` 到目标；同一 rid 用 `threading.Lock` 串行化；`generate_pdf` 不在开始时 unlink，失败保留旧文件；盖章临时名加 pid/uuid。
- **测试建议**：改 ux_copy 但不动 report → 断言 PDF 重新生成（HTML 内容/mtime 变）；monkeypatch render 返回 `ok:false` 且留下半文件 → 下一次请求不得 send 半文件；两线程同时 GET 同一 rid → 都能得到合法 PDF（%PDF 头、pymupdf 能开）且无残留 `.pdf.tmp`；失败的渲染不删旧 PDF。
- **信心**：确认（缓存条件只有 report mtime 与 out_pdf mtime；未并发实测 PDF）。

### R896-S4-11 ｜ P2 ｜ DESIGN ｜ 监控流「停止」在采集阶段完全无效，最多要等 36 秒；接口却先回 ok

- **位置**：`app/server.py:5556-5610`（`_runner` 先跑 `si.grab_frames(url, n=max_frames, fps=1.0, ...)`，默认 `max_seconds = max(n/fps*3, 5)` = 12 帧时 36 秒；之后逐帧循环里才检查 `stop_requested`）；`5669-5678`（`api_stream_job_stop` 只置 `job["stop_requested"]=True`、running → stopping，并返回 `{"ok": True, ... "会在当前帧分析完后停止（采集阶段需等采集结束）"}`）。
- **触发条件**：刚点「开始采集」立即点「停止」（采集阶段）。停止接口 200 且 UI 提示「已请求停止」，但 `grab_frames` 没有 cancel 参数/事件，必须拿到 n 帧或墙钟到 36 秒后才进分析循环，第一次循环才看到 stop 并 break。之后 `grabbed` 的帧仍全部在磁盘（无清理）。若 `grab_frames` 一帧没拿到并抛错，还会把用户主动停止的任务状态覆盖成 error。
- **影响**：用户以为已经停了，摄像头连接与读流仍在继续、最多 36 秒；若摄像头正在录敏感画面/占用带宽，这个「ok」是误导。不是致命 bug，但对一个叫「停止」的按钮是反直觉设计。
- **修法**：给 `grab_frames` 加 `cancel_event` 或在 server 里按小批量（如每次 1 帧 + 检查 flag）抓取；`api_stream_job_stop` 在采集阶段直接尝试释放 capture / 把 job 标 stopping，并让 runner 在异常路径保留 stopped 状态；注：`grab_frames` 是 src 里的公共函数，也可在 server 侧用 `max_seconds` 上限降低（如 max 10s）并清楚显示「最多等 N 秒」。
- **测试建议**：mock grab 每次 sleep 0.1 秒共 30 帧，启动后立即 stop → 断言 1 秒内 status 变 stopped 且不再继续 grab；采集期间 stop 后 GUI 按钮恢复状态正确；`grabbed=0` 的异常不把 stopped 改成 error。
- **信心**：确认（代码路径 + 5678 note 自认「采集阶段需等采集结束」）。

---

## 2. r883 仍存在（旧问题，不重复计入本轮新发现）

> 这些是旧审计 r883 已指出、当前代码仍能复核到的；列在这里供 lead 去重。严重级按本轮 P0–P2 三档换算（旧 P3 记 P2，并注明旧级别）。

### R896-S4-12 ｜ P2 ｜ BUG ｜ PDF「待人工复核」仍用 needs_review，不用 pending_review（r883 P2-7 仍存在）

- **位置**：`src/report_pdf_r875.py:883`（首页卡片用 `counts["needs_review"]`）、`1344`（摘要也用 needs_review）、`1352-1353`（这两个字段都被返回，但页面用错）；对照 641-643 两个口径都被算出来，`pending_review` 计算后未用于展示。
- **证据原文**：`<div class="v {"warn" if counts["needs_review"] else "ok"}">{counts["needs_review"]} <small>条</small></div>`。新路由 `/api/report/<id>/pdf` 下载出来就是这个口径。
- **触发条件**：报告含 2 条 status=uncertain 但只有 1 条 `needs_human_review=1` 的 finding（r864 统一后的常见样例）。GUI 卡片显示待复核 2 / PDF 首页显示 1。
- **影响**：同一份报告两个「待复核」数字；用户下载的 PDF 漏数、与工作台/反馈队列不一致，会漏复核。
- **修法 / 测试**：卡片和摘要改用 `counts["pending_review"]`（标签写「待复核（队列）」），或把 needs_review 改名为「需优先人工复核」。做一个「2 uncertain，1 flag → API summary.pending_review==PDF 卡片数字」的对照测试。
- **信心**：确认（代码未变）。

### R896-S4-13 ｜ P2 ｜ BUG ｜ 时间线只按数组相邻判断连续，丢帧/时间跳变仍合并成持续风险（r883 P2-13 仍存在）

- **位置**：`src/video_analyzer_r876.py:486-518`（`build_timeline` 只看 `failed or risk_type not in types`，从不比较 `t` 与上一帧 `t + step`）；`src/stream_ingest_r876.py:1257-1258`（`next_target_at += interval; while timestamp + 1e-3 >= next_target_at: next_target_at += interval  # 断流/卡顿后跳过错过的采样点`；`sample_frames` 里 `imwrite` 失败 `continue`）。
- **触发条件**：视频/监控流某秒丢帧/卡顿后 `frames` 里只有 t=1、t=3 两帧同风险；或 `sample_frames` 写盘失败少了中间帧（这些帧根本不在列表里）。`build_timeline` 认为相邻，合并为 `start_t=1, end_t=3, count=2, covered_s=3.0` 的一个事件。新 `/api/video/analyze` 和 `/api/stream/start` 都走这个函数。
- **影响**：把「没看到的那一秒」算成风险持续 3 秒；与模块注释「没看清的那一秒不能拼成风险持续」相矛盾，也影响 UI 时间线显示（1 个事件而非 2 个）。
- **修法 / 测试**：`build_timeline` 除了 `risk_type not in types`，加 `abs(t - (event["last_t"] + step)) > 0.25*step` 就强制关闭后另起事件；`sample_frames`/`grab_frames` 把丢帧序号/时间写进 `meta.dropped_frames`；补「t=1,3 两帧同风险 → 2 个事件」单测。
- **信心**：确认（代码路径未变）。

### R896-S4-14 ｜ P2（旧 P3）｜ BUG ｜ `_box_to_percent` 以 `max<=1.5` 猜归一化：小图左上角像素框被画成全图（r883 P3-4 仍存在）

- **位置**：`src/report_pdf_r875.py:519-527`（`if max(abs(v) for v in box) <= 1.5: left, top, right, bottom = x1, y1, x2, y2`），无来源标记/图片尺寸交叉校验。
- **触发条件**：像素框 `[0,0,1,1]`（小图/几乎退化框）或任何 max<=1.5 的真实像素框；`size` 明明给了 896 也不会用来判断。
- **影响**：PDF/HTML 的框叠图被画到整张图（或错误区域），用户看证据时被误导；属边角框。
- **修法 / 测试**：只有 `bbox_norm_xyxy`/显式标记才当 0-1；否则检查 `all(0<=v<=1)` 且至少一个 >0，并用 `size` 上限判断（像素框 ≤ 图宽高）；补 `[0,0,1,1]` 配 size=(896,896) 的单测，应画为 0.11% 而非 100%。
- **信心**：确认（代码未变）。

### R896-S4-15 ｜ P2（旧 P3）｜ BUG ｜ PDF 的 `resolve_report_image` 仍接受报告里任意绝对路径图片并嵌入（r883 P3-5 仍存在）

- **位置**：`src/report_pdf_r875.py:390-425`（`input_path/image_path/source_image/frame` 及 finding.source_image 都 `if path.is_absolute(): candidates.append(path)`，随后只检查 `is_file()`+后缀是图片，无根目录边界）。
- **触发条件**：报告 JSON 被改/伪造，或 `/api/analysis_records/<id>` 可写入口（不在此文件）写入 `input_path="C:/Users/x/Pictures/secret.png"`；`/api/report/<id>/pdf` 生成时会把该图片 base64 嵌进 PDF 返回。旧审计已提；新 PDF 路由让这条从 CLI 扩展为 HTTP 可达。
- **影响**：能改报告文件（或能写任意 session 报告）的人可令 PDF 读取本机任意图片并带出内容。属需先有报告写权限的低风险（旧 P3，本轮记 P2 边角）。
- **修法 / 测试**：只允许 uploads/ 与报告 frames 目录内路径（`resolved.is_relative_to(root/'reports/uploads')` 或报告目录），加 `--allow-any-path` 显式开关才放开；补「绝对路径指向 tmp 图片被拒绝」测试。
- **信心**：确认（代码未变）。

### R896-S4-16 ｜ P2（旧 P3）｜ BUG ｜ `generate_pdf` 先 unlink 旧 PDF，失败会丢上一份；盖章临时名固定（r883 P3-6 仍存在）

- **位置**：`src/report_pdf_r875.py:1167-1171`（`if pdf_path.exists(): try: pdf_path.unlink() ...`，在 Edge 启动之前）、`1123-1126`（`tmp = pdf_path.with_name(pdf_path.stem + ".stamped.pdf")`，同目录并发同名）。
- **触发条件**：重渲染时 Edge 缺失/超时/打印失败；或两个请求同时盖章同一路径。
- **影响**：原本可用的旧 PDF 被先删掉，失败后用户无交付物；并发写同一 `.stamped.pdf` 可损坏/混淆。
- **修法 / 测试**：输出到同目录 `.tmp-<uuid>.pdf`，成功后 `os.replace`；失败保留旧文件；盖章临时名加 uuid；补「旧 PDF 存在 + 启动失败 → 旧文件仍在」的测试。
- **信心**：确认（代码未变）。

---

## 3. 低置信观察（未计入正式 finding）

- `api_benchmark_run` 的 `int(body.get("n") or 16)` / `workers or 8` 与 `api_benchmark_plan` 的 clamp：显式 `n=0`/`workers=0` 会静默变默认值（16/8），`plan` 会把 n=999 夹到 56 而 `run` 则 400——同一参数两套行为；只建议加固/统一。
- `_r893_bench_profile_view`（4653-4656）把「档案文件损坏」也返回「未找到模型档案」；可能误导排查，但作者在注释里明示「不存在/文件损坏都按不可用返回 400」，不算 bug。
- `_import_src_r892`（5923-5946）的 `_R892_SRC_MODULES` 缓存没有锁；两个线程同时首次请求（datasets/plan 并发）可能重复 exec 模块。当前模块无全局状态，影响很小。
- `_r892_stream_url` 接受任意非空字符串作为 url（不校验 scheme），真正校验在 `describe_stream`（见 S4-06）。
- `api_stream_job_stop` 对已 done/error 的 job 仍返回 ok 且写 `stop_requested=True`；文案说「会停止」，实际不会改变终态；只是 UX 小瑕疵。
- `api_benchmark_datasets` 的 caveat 文案仍引用「GT v2 852 框 / .3984」等准确率口径——按用户 21:57 改向我们未核对这些数字，也不作准确率结论。

## 4. 已读行号范围 / 未覆盖

- **已通读（连续、无跳读）**：`app/server.py` **4501–5946（1446 行）**：
  - 4501–4525：`/api/latest` 尾部、`/api/compare`；
  - 4528–4743：r892 常量 / `_r892_now/_r892_tracker/_r892_prune` / `_r893_attach_online_cost` / benchmark 档案视图与 model options / `_r892_current_settings`；
  - 4744–4879：profiles GET/POST/PATCH/tasks/DELETE/test/activate；
  - 4880–5003：preferences / cost summary / accuracy estimate；
  - 5004–5277：mock bench call、datasets、plan、run（线程 runner、记账、history）、job 查询；
  - 5278–5430：video analyze runner、video job/public、frame 服务；
  - 5431–5700：stream URL/templates/probe/snapshot/snapshot 文件/start/runner/stop/public/frame；
  - 5701–5770：analysis records 列表/详情、PDF；
  - 5771–5786：404/413/500 errorhandler；5788–5847 `report_download_base_name` / `_find_report_json`；5850–5917 fallback prompt / `make_benchmark_llm_call`；5920–5946 `_import_src_r892`。
- **只为核对调用/影响而读的跨文件片段（非逐行）**：
  - `src/report_pdf_r875.py`：376-435、492-541、1100-1269、1295-1489；`grep` pending_review/generate_pdf 等；
  - `src/stream_ingest_r876.py`：170-310、912-1031、1111-1360；`src/video_analyzer_r876.py`：130-260、260-340、415-693；
  - `src/llm.py`：800-1063（+ grep `usage` 无命中）；`src/dispatcher_llm_r884.py`：370-455、455-799；
  - `src/cost_tracker_r885.py`：400-619；`src/model_profiles_r888.py`：1280-1448；
  - `src/model_benchmark_r878.py`：500-584、794-990；`src/risk_benchmark_r887.py`：490-569、640-701；
  - `app/server.py`：24-73、1508-1537、1616-1653（ALLOWED_SUFFIXES / guard / `_llm_settings`）；`tests/test_ui_wave2_r892.py` 相关测试；`tests/test_profiles_wiring_r893.py` 相关测试；`ui/index.html` 4970-5044、5085-5159、5225-5309（只为核对入参/展示）。
- **未覆盖**：`src/` 其它模块、`ui/index.html` 其它段、`tests/` 全量；它们由其他 audit 负责。本文没有做联机/真实模型测试，也没有跑全量 pytest；仅做 `D:\XHHinfo\tmp` 下的最小 Flask test_client 复现（`audit_s4_repro.py`、`audit_s4_repro2.py`、`audit_s4_usage_repro.py`）。
- **没有做的事**：未改 `app/`、`src/`、`ui/`、`tests/`；未 commit；未删项目数据；未打印 `.env`/key；未联网调模型。仅写入本报告 md、json 及 tmp 下探针/临时目录。
