# code_audit_r896_video — 视频 / 监控流 / 单页 PDF 逐行代码审计

- 审计员：audit-video；时间：2026-12-21 22:14–22:31（Asia/Shanghai）
- 范围：`src/stream_ingest_r876.py`、`src/video_analyzer_r876.py`、`src/report_pdf_r875.py`、`src/video_tracking.py`
- 方式：`read` 按行号连续分段通读；跨文件只读调用方/测试；`D:\XHHinfo\tmp` 下用最小脚本复现；未联网调模型、未改 app/src/ui/tests、未 commit、未删数据。
- 快照：`stream_ingest_r876.py` 54,143 B / 1363 行 / SHA256 前 12 位 `A29F8C988CF9`；`video_analyzer_r876.py` 28,908 B / 693 行 / `DC182E6B3C51`；`video_tracking.py` 5,166 B / 148 行 / `1EFD976F8DFC`；`report_pdf_r875.py` 63,185 B / 1538 行 / `04AFA27FA18F`（22:17:48，fix-s4-01 改后）。
- 四文件当前合计 **3742 行**（初读 3694 行；审计中途 fix-s4-01 修改了 `report_pdf_r875.py` 的 `load_analysis_record` 和 server helper，改后的 1400–1538 行已重读，其余行未变）。

## 0. 结论摘要

| 口径 | P0 | P1 | P2 | 合计 |
|---|---:|---:|---:|---:|
| **本线独立新增（未在 r883 / 已出 r896 报告查到同条）** | 0 | **1** | 11 | **12** |
| r883 仍存在 / 他线已报（复核，不重复计数） | 0 | 0 | 7 | 7 |

- 独立新增按类型：SECURITY 2、BUG 8、DESIGN 1、MISSING 1。
- 最重 3 条：**VID-01**（监控流 HTTP 接口无 URL/路径白名单：SSRF + 任意本地视频抓帧读出）、**VID-02**（只有用户名、没有密码的 userinfo token 完全不打码，并出现在 `to_dict()`）、**VID-06**（`video_tracking` 在引擎构造 / probe / reset 抛错时泄漏已打开的 `VideoCapture`，实测 release 0 次）。
- 已核对 r883 的修复：P1-3 的常规 userinfo/query token 打码、P2-9 超时 release 登记、P2-10 query 打码、P3-7 畸形 URL 兜底打码 **均已修，不重复报**。仍存在的旧项见 §3。
- 审计中途 fix-s4-01 已修复 `load_analysis_record` 的任意 JSON 路径读（原 R896-S4-01）；本表不再把它计为问题。
- 现有测试：`tests/test_stream_ingest_r876.py`、`test_video_analyzer_r876.py`、`test_report_pdf_r875.py`、`test_video_tracking.py`、`test_analysis_record_security_r896.py` 一起跑 → **125 passed, 1 failed**；失败的是 `test_analyze_video_meta_has_measured_fps`，单独重跑 **1 passed**（见 VID-11 的取整 flake，不是环境问题）。

## 1. 总表

| ID | 级 | 类型 | 标题 | 位置 | 来源/去重 | 信心 |
|---|---|---|---|---|---|---:|
| VID-01 | P1 | SECURITY | 监控流 API 接受任意 URL / 本地路径：内网探测（SSRF）+ 任意本地视频抓帧外读 | stream_ingest:445-462,535-546；server:5435-5437,5492-5516 | 本线新增 | 确认 |
| VID-02 | P2 | SECURITY | 只有用户名（无冒号）的 userinfo token 完全不脱敏；`to_dict()` 还返回原始 username | stream_ingest:277-285,376-390 | 本线新增 | 确认 |
| VID-03 | P2 | BUG | `grab_frames` 先开 capture、后建目录；mkdir 失败时 capture 永不 release | stream_ingest:1200-1202,1212-1264 | 本线新增 | 确认（代码路径） |
| VID-04 | P2 | BUG | `grab_frames(prefix=...)` 不净化，`../` 前缀可把帧写到 out_dir 外（CLI 暴露 `--prefix`） | stream_ingest:1117,1244；scripts/stream_probe_r876.py:276 | 本线新增 | 确认（已复现） |
| VID-05 | P2 | BUG | ffprobe 可读但 cv2 抽不到帧时 `error=""` + `frame_read=false`，前端只显示「请求失败（HTTP 200）」 | stream_ingest:1058-1069；server:5488；ui:5257-5260 | 本线新增 | 确认（代码路径） |
| VID-06 | P2 | BUG | `video_tracking` 在引擎构造 / probe / reset 抛错时泄漏已打开的 VideoCapture | video_tracking:76,81-95,128-130 | 本线新增 | 确认（已复现 release=0） |
| VID-07 | P2 | MISSING | 离线视频分析没有取消/停止/总超时；线程池必须等全部帧跑完 | video_analyzer:588-635；server:5280-5384 | 本线新增 | 确认 |
| VID-08 | P2 | DESIGN | PDF 默认只列 8 条发现、6 条建议，截断无任何提示 | report_pdf:788-789,811-818,921-970 | 本线新增 | 确认 |
| VID-09 | P2 | BUG | `analyze_video(fps=0)` 在参数校验前先 `1.0 / fps` → ZeroDivisionError | video_analyzer:588-590,136-142 | 本线新增 | 确认（已复现） |
| VID-10 | P2 | BUG | 容器 native_fps=0 时把「帧序号」当「秒」：逐帧取 120 帧却标成 0–119 秒 | video_analyzer:199-206,170-171 | 本线新增 | 确认（stub 已复现） |
| VID-11 | P2 | BUG | `measured_fps` 用未取整 wall 算，`wall_s` 只保留 3 位；极快 mock 下两字段互相对不上，测试偶发失败 | video_analyzer:638,660-665；tests/test_video_analyzer_r876.py:197 | 本线新增 | 确认（pytest 实跑） |
| VID-12 | P2 | BUG | `grab_frames(max_seconds=...)` 不是硬上限：`read()` 可阻塞到 read_timeout，期间不检查 deadline | stream_ingest:1136,1148,1205-1221 | 本线新增（与 S4-11 起因相关） | 确认（代码路径） |
| VID-13 | P2 | BUG | 时间线只按列表相邻判断连续；丢帧/时间跳变仍合并成「持续风险」（r883 P2-13 仍存在） | video_analyzer:477-519；stream_ingest:123-238,1257-1258 | r883 仍存在；同 R896-S4-13 | 确认 |
| VID-14 | P2 | BUG | PDF「待人工复核」仍用 needs_review，未用 pending_review（r883 P2-7 仍存在） | report_pdf:631-643,883,1344,1352-1353 | r883 仍存在；同 R896-S4-12 | 确认 |
| VID-15 | P2 | BUG | `_box_to_percent` 仍用 max≤1.5 猜归一化，小图/退化像素框画成全图（r883 P3-4 仍存在） | report_pdf:519-527 | r883 仍存在；同 R896-S4-14 | 确认 |
| VID-16 | P2 | SECURITY | `resolve_report_image` 仍接受报告里任意绝对路径图片并嵌进 PDF（r883 P3-5 仍存在） | report_pdf:390-425 | r883 仍存在；同 R896-S4-15 | 确认 |
| VID-17 | P2 | BUG | `generate_pdf` 仍先 unlink 旧 PDF 再打印；盖章临时名仍固定（r883 P3-6 仍存在） | report_pdf:1167-1171,1123-1126 | r883 仍存在；同 R896-S4-16 | 确认 |
| VID-18 | P2 | BUG | 帧目录默认按视频 stem / 秒级时间戳共用并 cleanup 旧帧；同名/并发互相删帧、覆盖（r883 P3-13 仍存在） | video_analyzer:153-160,222；stream_ingest:1095-1098,1244,1300-1301 | r883 仍存在；快照同名另见 R896-S4-05 | 确认 |
| VID-19 | P2 | BUG | `probe`/`pull_once` 的「不抛异常」契约被畸形 URL / 非正超时打破；snapshot 最终 500 | stream_ingest:929-930,1282-1283,1298-1303；server:5496-5506 | 非 r883；同 R896-S4-06 | 确认（已复现） |

## 2. 详情 — 本线独立新增

### VID-01 ｜ P1 ｜ SECURITY ｜ 监控流 API 接受任意 URL / 本地路径：SSRF + 任意本地视频抓帧外读

- **位置**：`src/stream_ingest_r876.py:445-462`（无协议头且是文件 → `protocol="file"`）、`:464-487` / `:535-546`（任意 host 都成为 StreamSource）；`app/server.py:5435-5437`（有 `url` 就原样 `return url`）、`:5492-5516`（`/api/stream/snapshot` → `pull_once(... out_dir=snap_dir, save=True)` 并返回 `frame_url`）、`:5470-5489`（probe）、`:5528-5545`（start）。`_r892_stream_url` 对所有 `vendor/host` 模板也只做 `_clean_host`，不限制内网地址。
- **证据原文**：
  ```python
  # stream_ingest_r876.py 445-459
  if "://" not in raw:
      ...
      looks_like_file = Path(raw).is_file() or suffix in VIDEO_EXTS
      if looks_like_file:
          return StreamSource(url=raw, protocol="file", path=str(Path(raw)), is_live=False, ...)
  # app/server.py 5435-5437
  url = str(body.get("url") or "").strip()
  if url:
      return url
  ```
- **触发条件**：能访问本机 GUI/API 的人 POST `/api/stream/snapshot` 或 `/api/stream/probe`/`/start`，`url` 任意：
  1. `url="C:\\...\\任意本地视频.mp4"`（甚至任意带 `.mp4` 后缀、cv2 能解码的文件）→ 不需要 `file://`，直接走 `protocol="file"` → `pull_once` 把首帧写成 `tmp/stream_r892/snapshots/pull_*.jpg` 并返回 `/api/stream/snapshots/...`，可把本机视频画面读出来；
  2. `url="http://127.0.0.1:<port>/..."` 或局域网/云元数据地址 → OpenCV/FFmpeg 在服务端发起连接，成为内网探测/SSRF 原语（probe 返回可达性、尺寸、错误分类）。
  本轮只联网到本机：`pull_once(本地 mp4, timeout=5)` 实测 **`ok=True, saved=True, width=640, path_exists=True`**（未把帧留在报告目录；临时文件在 `D:\XHHinfo\tmp\audit_video_r896_snap`）。SSRF 部分按同一 `_open_capture`/`describe_stream` 路径确认，未额外起外网监听器。
- **影响**：本机 GUI 可访问者（以及 `SAFETY_ALLOWED_HOSTS` 放开到局域网时任何客户端）可让服务端访问任意内网地址，返回错误/元数据作为端口扫描信号；还可把任意本地视频首帧经 HTTP 取回。属于安全/隐私问题，按旧审计「本机服务」口径列 P1，不是 P0 级别的远程通用利用。若把 Host 校验当认证是错误假设：不带 Origin 的本地 HTTP 客户端直接可用（Origin 仅在浏览器携带时校验）。
- **修法**：在 HTTP 层做「协议 + 主机 allowlist」：只允许 `rtsp/rtsps/rtmp/rmtps/http/https`，主机解析后用 `ipaddress` 拒绝 loopback/link-local/云元数据/未授权私网地址（摄像头是私网，建议用 `SAFETY_STREAM_ALLOWED_HOSTS` 或 CIDR 白名单显式允许）；`/api/stream/*` 禁止 `file` 路径（`describe_stream` 加 `allow_local=False`，只保留 CLI 可信入口默认 `allow_local=True`）；DNS 解析结果也校验并固定（防 DNS rebinding）。测试：Flask client 传 `tmp` 下视频绝对路径、`http://127.0.0.1:<port>/`、`169.254.169.254`、合法白名单摄像头（mock `_open_capture`）各自 400/允许。
- **信心**：确认（本地路径已实测；HTTP 请求路径同一函数）。

### VID-02 ｜ P2 ｜ SECURITY ｜ 只有用户名的 userinfo token 完全不脱敏，`to_dict()` 还返回原始 username

- **位置**：`src/stream_ingest_r876.py:277-285`（`user, colon, _secret = userinfo.partition(":"); if colon: ... else: netloc = f"{user}@{hostport}"`）、`:376-390`（`"username": self.username`）、`:305-318`（`_sanitize_error` 依赖同一路径）。
- **证据原文**：`if colon: netloc = f"{user}:{MASK}@{hostport}"` / `else: netloc = f"{user}@{hostport}"`；`to_dict` 返回 `"username": self.username`。
- **触发条件**：URL 把 token 放在 userinfo 但没有冒号，例如 `rtsp://SECRETTOKEN@cam/live`（HTTP API token 也常见这种写法）。实测：
  `redact_url("rtsp://DummyTokenOnlyX@cam.example/live")` → 原样 `rtsp://DummyTokenOnlyX@cam.example/live`；`describe_stream(...).to_dict()` 的 `username=DummyTokenOnlyX`，`url` 同样原样。
- **影响**：这与模块顶部承诺「用户名密码不打印 / 不出现在 repr / to_dict / JSON」直接冲突；凭据会进 probe 响应、日志和 CLI JSON。
- **修法**：没有冒号也不能确认不是密钥——统一 `netloc=f"***:***@{hostport}"`（至少把 userinfo 整体换成 `***`）；`to_dict()` 只返回 `has_username` / `has_password`，不返回 username；加「`rtsp://token@host` / `http://token@host`」的脱敏回归。若要保留显示用户名，需在文档与 UI 明确 username 非秘密，但目前风险不值得。
- **信心**：确认（已用假 token 实测）。

### VID-03 ｜ P2 ｜ BUG ｜ `grab_frames` 先开 capture、后建目录；mkdir 失败时 capture 永不 release

- **位置**：`src/stream_ingest_r876.py:1200-1202`（`target_dir = ...; target_dir.mkdir(...)`）与 `:1212-1264`（`try/finally: capture.release()` 在 mkdir 之后才开始）。
- **证据原文**：
  ```python
  # 打开成功后才建目录...
  target_dir = Path(out_dir) if out_dir is not None else _default_out_dir()
  target_dir.mkdir(parents=True, exist_ok=True)
  ...
  try:
      ...
  finally:
      capture.release()
  ```
- **触发条件**：流已打开成功后 `out_dir` 指向一个已存在的普通文件（`FileExistsError`）、无写权限目录（`PermissionError`）或磁盘满。异常从 `mkdir` 冒出，已经打开的 `VideoCapture` 不会进 finally。`/api/stream/start` 在 runner 中创建 job 目录；`api_stream_snapshot` 用已建好的 `snap_dir`，故 HTTP 主路径较少命中，CLI/`out_dir` 可传时真实存在。
- **影响**：每次失败泄漏一个摄像头连接/FD；Windows 下文件句柄占用；反复重试累积。
- **修法**：把 `target_dir` 创建移到 `_open_capture` 之前（开启前失败检查更合适），或把打开后的所有步骤（含 mkdir）整体放进 try/finally；补「`out_dir` 为现有文件 + fake capture，断言 `release` 被调用」测试。
- **信心**：确认（代码路径）。

### VID-04 ｜ P2 ｜ BUG ｜ `grab_frames(prefix=...)` 不净化，`../` 前缀把帧写到 out_dir 外

- **位置**：`src/stream_ingest_r876.py:1111-1118`（`prefix` 形参）→ `:1244`（`name = f"{prefix}_{sequence:03d}_{timestamp:09.2f}s.jpg"; path = target_dir / name`）；CLI 暴露 `scripts/stream_probe_r876.py:276`（`--prefix`）、`:183`（原样传入）。
- **证据原文**：`name = f"{prefix}_{sequence:03d}_{timestamp:09.2f}s.jpg"`；`path = target_dir / name`。
- **触发条件**：`grab_frames(本地/真实流, n=1, out_dir=<tmp>/nested, prefix="../escaped")`。本轮实测 `prefix="../escaped"` 返回 `D:\XHHinfo\tmp\audit_video_r896_prefix\nested\..\escaped_001_000000.00s.jpg`，`inside_out=False, exists=True`；绝对路径前缀在 Windows `Path` 拼接下同样可越界。HTTP 路由的 prefix 是固定的 `"pull"` / `"s"`，当前只影响 CLI 与将来把 prefix 暴露给调用方的路径。
- **影响**：帧路径穿越/任意目录写一个 `.jpg` 后缀文件；同服务上若以后接收用户提供的 prefix 会变成写入漏洞。属于你特别点名的「帧路径穿越」。
- **修法**：`prefix` 只允许 `[A-Za-z0-9_.-]` 且不得含 `..`、禁止 `/ \ :`；或统一 `Path(prefix).name`，然后 `resolved = path.resolve(); resolved.relative_to(target_dir.resolve())` 失败即拒绝；补 `prefix="../x"` 必须报错且不落盘的测试。
- **信心**：确认（实测写出 out_dir 外）。

### VID-05 ｜ P2 ｜ BUG ｜ ffprobe 可读但 cv2 抽不到帧时 `error=""`，前端只显示「请求失败（HTTP 200）」

- **位置**：`src/stream_ingest_r876.py:1058-1069`（fallback ok 后 `reachable=True`、`backend="ffprobe"`、`error=""`）；`:1048-1051`（仅 frame_read 才清空 error）；`app/server.py:5488`（`result["ok"] = bool(result.get("frame_read"))`）；`ui/index.html:5257-5260`（`api()` 在 `data.ok === false` 抛 `data.error || 请求失败（HTTP ${status}）`）。
- **证据原文**：`result.update({... "reachable": True, ... "backend": "ffprobe", "error": "",})`；`result["ok"] = bool(result.get("frame_read"))`；前端 `throw new Error(data.error || \`请求失败（HTTP ${res.status}）\`)`。
- **触发条件**：流能用 ffprobe 读到元数据（`reachable=true`），但 OpenCV 不支持该编码/加密流导致 `frame_read=false`（`cv2` 未取到帧，走 ffprobe 兜底成功的分支）。此时 `probe` 返回 `reachable=True, frame_read=False, error=""`；server 设 `ok=False`；UI 抛出的错误无 error 文本，最终显示 **「连接失败：请求失败（HTTP 200）」**，把 notes 里的真实原因丢掉。
- **影响**：用户只看到自相矛盾的 HTTP 200 失败，不知道是编码/解码问题；「测试连接」的诊断价值丢失，可能误以为服务异常。
- **修法**：`frame_read=False` 时保留可操作 `error`（例如「流元数据可达，但 OpenCV 无法抽帧：<codec/原因>；请转码或用其它客户端」），或 server 返回 `ok=true, reachable=true, warning=...` 让 UI 展示 notes；前端 `api()` 对空 error 显示 `data.error_detail/data.notes` 而不是 `HTTP 200`。测试：mock `_open_capture` 返回失败 + `_ffprobe_media` 返回 ok → probe 的 `error` 非空且 UI/文案不是「HTTP 200」。
- **信心**：确认（代码路径；未依赖真实不支持的编码）。

### VID-06 ｜ P2 ｜ BUG ｜ `video_tracking` 在引擎构造 / probe / reset 抛错时泄漏已打开的 VideoCapture

- **位置**：`src/video_tracking.py:76`（打开 capture）→ `:81`（`TrackingEngine(config=...)` 构造可抛 `ValueError`，例如 rules 有未知键）、`:82`（`probe()`）、`:95`（`tracking_engine.reset()`，也不在 try 内）→ `:96-130` 的 try/finally 才开始保护 `capture.release()`。
- **证据原文**：`capture = cv2.VideoCapture(str(path))` … `tracking_engine = engine or TrackingEngine(config=config, config_path=config_path)` … `tracking_engine.reset()` … `try:` … `finally: capture.release()`。
- **触发条件**：视频能打开，但配置非法（`{"rules":{"bogus":{}}}` → `TrackingEngine` 抛 `ValueError("unknown rule types")`），或自定义 engine 的 `probe()`/`reset()` 抛错。本轮用假 capture + reset 抛 `RuntimeError("reset boom")` 实测：抛错后 **`capture.release called: 0`**。
- **影响**：相机连接/文件句柄泄漏；Windows 上被打开的视频文件占用；循环处理多段视频时句柄耗尽。与 stream_ingest 的超时 release 修复不是同一处（r883 P2-9 只覆盖 stream 路径）。
- **修法**：把打开后的引擎构造/probe/reset 全部纳入 try/finally（或构造/探测失败时先 `capture.release()`）；在 `finally` 里对 reset 的异常单独捕获，保证 release 不被第二次 reset 异常掩盖。测试：假 capture + 非法 config / reset 抛错 → 断言 `release` 次数 ≥1 且错误语义清晰。
- **信心**：确认（已最小复现）。

### VID-07 ｜ P2 ｜ MISSING ｜ 离线视频分析没有取消 / 停止 / 总超时；线程池必须等全部帧跑完

- **位置**：`src/video_analyzer_r876.py:560-635`（`analyze_video` 没有 `cancel_event`/deadline 参数；`:613` `with ThreadPoolExecutor(...)`，`:623` 一次性提交所有帧，`:626` `as_completed` 无取消分支）；`app/server.py:5280-5384`（`/api/video/analyze` 启动 daemon 线程；路由只有 `/api/video/jobs/<id>` 和 `/frame/<index>`，无 `/stop`；`_runner` 无 `stop_requested`）。
- **证据原文**：`with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="video-r876") as pool:`；`future = pool.submit(_analyze_one_frame, llm_client, frame, frame_prompt, llm_meta["simulated"])`；`for future in as_completed(futures): record = future.result()`。
- **触发条件**：用户上传 120 帧视频，模型慢/限流/卡住（每次重试 90s+）；UI 只有轮询，没有停止按钮；用户关页/切页/想取消也无法让后台付费调用停下。即使主线程想退出，`ThreadPoolExecutor.__exit__` 默认 `wait=True` 也会等在飞/排队任务；已排队的 120 个 future 不会因取消而跳过。
- **影响**：付费模型调用继续、线程池(max 16 workers)被占、GUI 长时间不能复用；重试/重复提交会叠加。对照监控流已有 stop 接口，离线视频没有同等能力，是明显的该有但没有。
- **修法**：`analyze_video(..., cancel_event=None)`，提交前/调用前检查；每帧完成后 `if cancel_event.is_set():` 不再提交/取消 pending futures（`future.cancel()`）并返回 `status=cancelled`；增加 `/api/video/jobs/<id>/stop`，`_runner` 设置 `stop_requested`；给 `ThreadPoolExecutor` 退出加超时最好用 `wait=False` + 自行 join，避免卡死退出。测试：slow LLM + 两次帧后 set event，断言不再调用且 status 停止。
- **信心**：确认（代码/路由无取消入口）。

### VID-08 ｜ P2 ｜ DESIGN ｜ PDF 默认只列 8 条发现、6 条建议，截断无任何提示

- **位置**：`src/report_pdf_r875.py:788-789`（`max_findings: Optional[int] = 8`, `max_advice: int = 6`）、`:812`（`_select_findings(result, max_findings)`）、`:818`（`[: max(1, max_advice)]`）、`:921-970`（表/建议列表无「仅列前 N 条」说明）。
- **证据原文**：`max_findings: Optional[int] = 8,` … `findings, rejected = _select_findings(result, max_findings)` … `advice = _advice_items(...)[: max(1, max_advice)]`。
- **触发条件**：一次分析有 10 条有效 finding（或 >6 类风险建议）。首页卡片仍显示 summary 的「有效 10 / 共 10 条」，但「发现清单」只有 8 行、建议只有 6 条；只有被 `rejected` 的条数有一条 note，对截断没有任何说明。
- **影响**：PDF 是交付物，读者会自然认为清单完整；第 9–10 条风险及对应建议被静默省略。至少应写「另有 N 条未列出，请查看 JSON/工作台」。不是纯风格问题——是报告完整性的误导。
- **修法**：默认 `max_findings=None` 全列（靠分页自然分页），或保留默认但加 row `note`「仅列前 8 条（按级别/置信度排序），另有 N 条未列出」并返回 `hidden_count`；建议列表同样标注。测试：构造 10 条 finding、7 种 risk_type → 断言表格行数或包含「另有 2 条」提示，卡片 total 与实际列出一致/明确差量。
- **信心**：确认（代码路径，未依赖具体报告）。

### VID-09 ｜ P2 ｜ BUG ｜ `analyze_video(fps=0)` 在参数校验前先 `1.0 / fps` → ZeroDivisionError

- **位置**：`src/video_analyzer_r876.py:588-590`（`step = 1.0 / float(fps)`，在 `sample_frames` 的 `if fps <= 0` 检查 `:136-142` 之前）；CLI `scripts/video_analyze_r876.py:49` 接受任意 float。
- **证据原文**：`workers = max(1, int(workers)); step = 1.0 / float(fps)`；`sample_frames` 内才 `if fps <= 0: raise ValueError(...)`。
- **触发条件**：CLI `python scripts/video_analyze_r876.py --video x.mp4 --fps 0`，或直接调用 `analyze_video(..., fps=0)`。本轮实测抛 **`ZeroDivisionError: float division by zero`**（CLI 只打印 `分析失败：ZeroDivisionError: float division by zero`），而不是已有的中文「fps 必须 > 0」；`fps=-1`/NaN 还会把错误带进 later math；server 路由虽 clamp 1–5，但公共函数/CLI 不设防。
- **影响**：边角参数报错信息差、校验不一致；不影响正常 fps。用户明确要求逐行查 bug，这条作为边角 bug。
- **修法**：在 `analyze_video` 顶部与 `sample_frames` 共用 `_validate_fps`（`fps > 0 and finite`），并处理 `max_frames` 整数/上限；在 `step` 前调用。测试 `pytest.raises(ValueError, match="fps")`，CLI 退出码非 0 且消息为中文提示。
- **信心**：确认（已复现）。

### VID-10 ｜ P2 ｜ BUG ｜ 容器 native_fps=0 时把「帧序号」当「秒」：逐帧取 120 帧却标成 0–119 秒

- **位置**：`src/video_analyzer_r876.py:199-206`（`ts = idx / native_fps if native_fps > 0 else float(idx)`；`if native_fps <= 0 and idx > MAX_DECODE_FRAMES: break`）；`:170-171`（duration=0/native_frames=0 时 `seek_mode=False`）。
- **证据原文**：`ts = idx / native_fps if native_fps > 0 else float(idx)`。
- **触发条件**：某些 .ts/.mkv/流式容器 `CAP_PROP_FPS` 返回 0（`probe_video` 的 `duration_s` 也为 0）→ 顺序解码；`idx` 从 0 递增，`timeline` 进入 sequential 分支后 `next_target = start_t + k * step`，每读一帧 `ts=float(idx)` 正好每 1.0 加一，于是**每帧都被当成 1 秒**，`fps=1` 每帧都采样。本轮用 stub `native_fps=0, duration_s=0`、5 帧 30fps 输入实测输出 `times [0.0, 1.0, 2.0, 3.0, 4.0]`，即 0.17 秒素材被标成 4 秒、采了 5 帧（真实应约 1 帧/0 秒）。
- **影响**：视频时间线全部错位（事件 start/end/covered_s 虚假）；「1 FPS」声称覆盖每秒但只是前几帧每帧；报告时效/持续风险判断被误导。
- **修法**：native_fps<=0 时不要用帧号当秒：优先 `CAP_PROP_POS_MSEC`（读前/读后）；没有就用墙钟时间；无法判断时间时明确 `time_unknown` 并拒绝声称 1 FPS；对无 FPS 的容器先 ffprobe 拿 avg_frame_rate。测试用 stub 覆盖 `native_fps=0` 分支，断言不按帧号递增秒。
- **信心**：确认（stub 复现逻辑；需要真实容器 native_fps=0 才触发）。

### VID-11 ｜ P2 ｜ BUG ｜ `measured_fps` 用未取整 wall 算、`wall_s` 只留 3 位；快 mock 下两字段对不上且测试偶发失败

- **位置**：`src/video_analyzer_r876.py:638`（raw `wall_s`）、`:660-665`（`sampling_wall_s/analyze_wall_s/wall_s` 都 `round(...,3)`，但 `measured_fps = round(frame_count / wall_s, 3)` 用 raw）。
- **证据原文**：`wall_s = analyzed_at - started`；`"wall_s": round(wall_s, 3)`；`"measured_fps": round(frame_count / wall_s, 3) if wall_s > 0 else 0.0`。
- **触发条件**：4 帧 mock 分析在 12ms 左右完成（本机实测）；`wall_s` 被 ceil/round 到 `0.012` 时 `4/0.012=333.333`，而 `measured_fps` 用 raw（约 0.012276）算得 **325.826**，相对误差 2.3%，违背「帧数 / 墙钟秒」且超测试 2% 容差。本轮 `pytest` 一次失败：
  `assert 325.826 == 333.3333333333333 ± 6.66667`；单独重跑该用例 **1 passed**，属典型 timing flake；真实 API 长任务 wall 较大影响小。
- **影响**：报告两个元数据字段互相矛盾；CI 偶发红灯；UI 显示 `wall_s` 和 `measured_fps` 时，读者反算不一致。属边角 bug，不是准确率问题。
- **修法**：统一口径——`measured_fps = round(frame_count / rounded_wall_s, 3)`，或保留 `wall_s_raw` 并输出 6 位/毫秒字段，测试从 `wall_s_raw` 校验；至少把 `wall_s` 精度提高到 4–5 位。测试可 monkeypatch `time.perf_counter` 固定 wall 验证两字段一致。
- **信心**：确认（pytest 实跑一次失败、重跑通过）。

### VID-12 ｜ P2 ｜ BUG ｜ `grab_frames(max_seconds=...)` 不是硬上限：`read()` 可阻塞到 read_timeout，期间不检查 deadline

- **位置**：`src/stream_ingest_r876.py:1136`（默认 max_seconds）、`:1146-1148`（`_open_capture(..., timeout, read_timeout=max(2.0, timeout))`）、`:1205-1221`（循环用 `started` 与 `time.perf_counter()` 只在每次 `read()` 之前判断 `max_seconds`，`capture.read()` 无 timeout 包装）、`:1260-1264`（release 只在 finally）。
- **证据原文**：`while len(frames) < n: if time.perf_counter() - started > max_seconds: break ... ok, frame = capture.read()`；`read_timeout=max(2.0, timeout)`。
- **触发条件**：调用 `grab_frames(url, n=1, fps=1.0, max_seconds=1.0, timeout=10.0)`；流打开成功后第一帧 `read()` 卡住，FFmpeg 最多等 read_timeout=10s，期间 `max_seconds` 不会被再检查，总耗时约 10s+ 而不是 1s。`pull_once(timeout=8)` 同时传 `max_seconds=timeout=8`，open 可能已花近 8s，再 read 8s；监控 start 的 max_seconds 默认 `max(n*3,5)=36`，也受每次 read 阻塞影响。与已存在的 R896-S4-11（采集阶段 stop 无效）同一类根因但根因在 stream_ingest 的 deadline 实现。
- **影响**：调用方依赖 max_seconds 做上界/停止/释放资源会失败，监控任务比承诺多挂数秒到十几秒；UI 进度停住。
- **修法**：在 `max_seconds` 为硬上限时，以剩余时间动态设置 `CAP_PROP_READ_TIMEOUT_MSEC`（打开后 `capture.set` 不一定支持），或每次 `read()` 用 `_with_deadline`/独立线程 + cancel + release；同时支持 `cancel_event` 供 server 停止。最低限度文档把 `max_seconds` 标明「检查间隔」而不是硬超时，且把 open 时间计入并限制 read_timeout ≤ 剩余时间。测试：fake capture.read sleep 3s + max_seconds=0.2 → 总耗时 <1s 且返回/抛错。
- **信心**：确认（代码路径；未实跑阻塞计时）。

## 3. r883 仍存在 / 他线已报（复核，不重复计数）

### VID-13 ｜ P2 ｜ BUG ｜ 时间线只按列表相邻判断连续；丢帧/时间跳变仍合并成「持续风险」（r883 P2-13 仍存在；同 R896-S4-13）

- **位置**：`src/video_analyzer_r876.py:477-519`（`:490` 只用 `failed` 与 `risk_type not in types` 断开，`:498-514` 直接续 `event["last_t"]=t`）；`src/stream_ingest_r876.py:1257-1258`（跳过错过的采样点）；`sample_frames` 写盘失败 `:223-224 continue` / seek 读失败 `:184-186 break` 让中间帧根本不进 frames。
- **触发条件**：视频某秒丢帧后 frames 只有 `t=1`、`t=3` 同 risk（或 t=0,2）；`build_timeline` 认为相邻 → 输出一个 `start_t=1, end_t=3, count=2, covered_s=3.0` 事件，把「没看到的那一秒」当成风险持续。
- **修法/测试**：合并前检查 `abs(t - (event["last_t"] + step)) > 0.25*step` → 关闭旧事件；`sample_frames/grab_frames` 把 dropped 记进 meta；单测 t=1,3 同风险 → 2 个事件。**当前代码未修**。
- **信心**：确认。

### VID-14 ｜ P2 ｜ BUG ｜ PDF「待人工复核」仍用 needs_review，未用 pending_review（r883 P2-7 仍存在；同 R896-S4-12）

- **位置**：`src/report_pdf_r875.py:631-643`（已算出 `pending_review` 却未用于卡片）、`:883`（卡片渲染 `counts["needs_review"]`）、`:1344`（摘要 `待复核 {counts['needs_review']}`）、`:1352-1353`（两个字段同时返回）。
- **触发条件**：报告含 2 条 `status=uncertain` 但只有 1 条 `needs_human_review=1`。实测扫描 `reports\fusion\clean_room_r862\userkey_r869\...` 存在 `needs=1, pending=3` 的真实报告。卡片显示 1 而队列要复核 3 条。
- **修法/测试**：卡片与摘要改用 `pending_review`（文案区分为「待复核（队列）」）；加「2 uncertain, 1 flag → summary.pending_review 与 PDF 卡片一致」测试。**当前代码未修**。
- **信心**：确认。

### VID-15 ｜ P2 ｜ BUG ｜ `_box_to_percent` 仍用 max≤1.5 猜归一化；小图/退化像素框被画成整图（r883 P3-4 仍存在；同 R896-S4-14）

- **位置**：`src/report_pdf_r875.py:519-527`（`if max(abs(v) for v in box) <= 1.5: left, top, right, bottom = x1, y1, x2, y2`）；`:519` 前无来源标记可用，`size` 已知也不会参与判断。
- **触发条件**：finding bbox `[0,0,1,1]`（真实像素框，图 896×896）→ 被当作归一化 0–1 → 返回 0,0,100%,100% 全图框；小图/退化框同样。框与证据错位。
- **修法/测试**：只认 `bbox_norm_xyxy` 或显式 `coord_space`；普通 `bbox` 只按像素并校验 ≤size，`0<=v<=1` 全真且至少一个 >0 也要结合来源；补 `[0,0,1,1]` + size=(896,896) → 0.11% 的测试。**当前代码未修**。
- **信心**：确认。

### VID-16 ｜ P2 ｜ SECURITY ｜ `resolve_report_image` 仍接受报告里任意绝对路径图片并嵌入（r883 P3-5 仍存在；同 R896-S4-15）

- **位置**：`src/report_pdf_r875.py:390-425`（`input_path/image_path/source_image/frame` 及 `finding.source_image` 绝对路径直接 `candidates.append(path)`，之后只 `is_file()` + 后缀 `IMAGE_SUFFIXES`）；`:440-489`（`image_data_uri` / `_raw_data_uri` 读 bytes 并 base64）。
- **触发条件**：报告 JSON 被修改/伪造 `input_path="C:/Users/x/Pictures/secret.png"`（或报告来源允许写 JSON 的入口），`/api/report/<id>/pdf` 或 CLI 生成 PDF 时把任意本地图片嵌入 base64 内容返回。r883 时模块未接线，现在 r892 已接 HTTP；仍需能改报告文件，属边角。
- **修法**：只允许 `reports/uploads` 与报告 `frames/` 目录内路径（`resolved.relative_to(root/'reports/uploads')` 或 report_dir），CLI 显式 `--allow-any-path` 才放开；拒绝其它绝对路径。测试：tmp 外图片被拒。
- **信心**：确认。

### VID-17 ｜ P2 ｜ BUG ｜ `generate_pdf` 仍先 unlink 旧 PDF 再打印；盖章临时名仍固定（r883 P3-6 仍存在；同 R896-S4-16 / S4-10）

- **位置**：`src/report_pdf_r875.py:1166-1171`（`if pdf_path.exists(): ... pdf_path.unlink()` 在 Edge 启动前）、`:1123-1127`（`tmp = pdf_path.with_name(pdf_path.stem + ".stamped.pdf")` 同目录固定名，`doc.save` 后 `os.replace`）、`:1093-1135`（盖章失败仍返回 ok True）；server 旧实现无按 rid 的锁。
- **触发条件**：重渲染时 Edge 缺失/超时/打印失败 → 旧可用 PDF 被先删；两个请求并发同一路径 → 同时 unlink / 写同一 `out_pdf` 与 `.stamped.pdf`，可损坏或 500。[半成品被缓存 send](report_pdf:1222-1227 + server:5777 的 `stale=mtime` 判断) 已由 R896-S4-10 说明，这里只确认根因仍在。
- **修法/测试**：输出到同目录唯一 `.tmp-<uuid>.pdf`，校验成功后 `os.replace`；失败保留旧文件；盖章临时名加 uuid；同一 rid 加锁；测试「旧 PDF + 启动失败 → 旧文件仍在」「两线程同 rid → 均能打开有效 PDF」。
- **信心**：确认。

### VID-18 ｜ P2 ｜ BUG ｜ 帧目录默认按 stem / 秒级时间戳共用并 cleanup，同名/并发互删互覆盖（r883 P3-13 仍存在）

- **位置**：`src/video_analyzer_r876.py:153-160`（默认 `runs/video_r876/<path.stem>`；每次 `cleanup=True` 删除同目录 `f?????_t*.jpg`），`:222`（文件名仅 index+ts）；`src/stream_ingest_r876.py:1095-1098`（时间戳只到秒）、`:1201`（默认目录）、`:1244`（prefix+序号+ts 文件名）。
- **触发条件**：CLI 默认目录分析 `a.mp4` 与分析 `a.mov`（同 stem）先后/同时 → 后者 cleanup 删掉前者帧，报告里的 frame_path 失效；两个 `grab_frames` 同秒启动 → 同目录同 `frame_001...jpg` 覆盖。server 的 video/stream 已各传唯一 job_dir，所以当前主要影响 CLI 默认和 `pull_once` 默认；快照同名另见 R896-S4-05（已由 server4 报）。
- **修法**：默认目录加内容 hash/job id/uuid；cleanup 仅清本轮自己的前缀/目录；`grab_frames` 默认 `tempfile.mkdtemp`；已有 `out_dir` 不自动 unlink 不属于它的文件。
- **信心**：确认。

### VID-19 ｜ P2 ｜ BUG ｜ `probe`/`pull_once` 的「不抛异常」契约被畸形 URL / 非正超时打破；snapshot 最终 500（非 r883；同 R896-S4-06）

- **位置**：`src/stream_ingest_r876.py:929-930`（`timeout = _positive_float(...); source = describe_stream(url)` 在 `try` 之外）、`:1282-1283`（同上）、`:1298-1303`（`try` 只 catch `StreamIngestError`）；`app/server.py:5496-5506`（snapshot 未包住 `pull_once` 的 ValueError）。
- **触发条件**：`pull_once("http://")` / `pull_once("rtsp://")` / `"not a url"` / `timeout=0` → 实测 `ValueError`（不是结构化 `ok=False`）；`probe` 同样。server `/api/stream/snapshot` 收到 `{"url":"http://"}` 或端口 `abc` → 500 通用错误，而同 URL 的 probe 返回 200 中文错误。
- **修法/测试**：把 `describe_stream` / timeout 校验移进 try，用 `ok:false + error` 返回；server snapshot 包 `try/except ValueError -> 400`；测试三组畸形 URL 均不抛、HTTP 返回结构化错误。
- **信心**：确认（已用假 URL 实测 ValueError；server4 已有 Flask 实测）。

## 4. 覆盖范围 / 未覆盖

| 文件 | 当前行数 | 已读范围 | 备注 |
|---|---:|---|---|
| `src/stream_ingest_r876.py` | 1363 | 1–260、261–540、541–830、831–1130、1131–1363（全） | 全读；包括 URL 打码、模板、deadline、抽帧、CLI 参数 |
| `src/video_analyzer_r876.py` | 693 | 1–330、331–693（全） | 全读；包括采样、prompt、归一化、时间线、线程池 |
| `src/report_pdf_r875.py` | 1538 | 初版 1–1490 全读；fix 后 1400–1538 重读 | fix-s4-01 只动 `load_analysis_record` / server helper；其余行号未变；已重跑 PDF/安全测试 |
| `src/video_tracking.py` | 148 | 1–148（全） | 全读；核实 `TrackingEngine.update` 与 `to_event_dict` 形状（跨读 `tracking.py` 部分） |
| 跨文件（只读） | — | `app/server.py:1490–1570, 5260–5790`（r892 video/stream/records/PDF 接线）、`src/llm.py:500–630,820–900`、`src/tracking.py:300–410,700–830`、`src/events.py:1–80`、`scripts/stream_probe_r876.py`、`scripts/video_analyze_r876.py`、`scripts/make_report_pdf_r875.py` 关键调用段 | 只为确认调用/语义，未把这些文件作为审计对象 |
| 测试 | — | `tests/test_stream_ingest_r876.py`、`test_video_analyzer_r876.py`、`test_report_pdf_r875.py`、`test_video_tracking.py`、`test_analysis_record_security_r896.py` | 共 125 passed / 1 failed / 单独重跑 1 passed（见 VID-11） |

- **未覆盖**：没有全仓所有文件；没重跑全仓测试；没有真实摄像头、RTSP 服务器、真实 Edge 打印/模型 API（不联网、不调模型）；PDF 只做静态/既有测试与切片复现，未把生成 PDF 的 Chrome/Edge 行为逐页目视检查；跨文件 server 只读相关路由，其他 server 代码由其他审计负责。
- **已修不报**：r883 P1-3（常规 URL 凭据打码）、P2-9（probe/grab 超时 capture 释放登记）、P2-10（query token 打码）、P3-7（畸形 URL 兜底）在当前快照已修；审计中途 fix-s4-01 已修 `load_analysis_record` 任意 JSON 路径读（R896-S4-01），本报告不再计为问题。旧问题仍存在的已列入 §3，并标注 S4-12/13/14/15/16 等他线复核号，避免重复计数。
- **临时复现脚本**（可删）：`D:\XHHinfo\tmp\audit_video_probe_r896.py`、`D:\XHHinfo\tmp\audit_video_r896_pytest.txt`、`D:\XHHinfo\tmp\audit_video_r896_retry.txt`；未写入任何 app/src/ui/tests。
