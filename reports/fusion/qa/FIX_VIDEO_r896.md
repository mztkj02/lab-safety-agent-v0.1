# FIX_VIDEO_r896 — VID-01（流 API SSRF / 任意本地视频路径）及顺手 P2

- 修复：audit-video；时间：2026-12-21 22:40–22:52（Asia/Shanghai；中途 DSH 崩溃，恢复后完成）
- 范围：`src/stream_ingest_r876.py`、`src/video_tracking.py`、`scripts/stream_probe_r876.py`，测试 `tests/test_stream_ingest_r896_security.py`（新）、`tests/test_video_tracking_r896_leak.py`（新）、既有 `tests/test_stream_ingest_r876.py`、`tests/test_ui_wave2_r892.py` 的同步适配。
- **未改 `app/server.py`**（audit-server-4 独占）；未 commit、未重启、未删数据、未打印任何 key。
- 原始输出：`reports/fusion/qa/fix_video_r896_pytest.txt`。

## 1. 改法

### VID-01（P1 SECURITY）流 API SSRF + 任意本地视频路径：默认安全关闭

**新默认**（四个入口统一）：`describe_stream / probe / grab_frames / pull_once` 默认 `allow_local=False`，且连接前执行 `_validate_stream_network(source)`：

- 本地视频文件（无协议头的路径/带视频后缀的字符串）在 `describe_stream` 解析阶段就抛 `StreamPolicyError`；`probe` 捕获后返回完整失败 dict，`pull_once` 捕获后返回结构化 `ok=False`，`grab_frames` 继续按参数错误抛（`StreamPolicyError` 同时继承 `StreamIngestError` 和 `ValueError`，兼容 CLI 既有 catch）。
- 主机规则：IP 字面量直接判断；主机名先用 `socket.getaddrinfo` 解析，**校验每一个解析结果**（防 DNS 指向 127.0.0.1）。loopback / link-local（含 169.254.169.254 元数据）/ 私网 / 保留 / 组播 / unspecified 默认拒绝；只有公网地址放行。
- 私网摄像头必须显式放行：`SAFETY_STREAM_ALLOWED_HOSTS` 逗号分隔的主机名、IP 或 CIDR，例如：
  `SAFETY_STREAM_ALLOWED_HOSTS=192.168.1.0/24,cam-01.lan`
  也支持只放 CIDR 的别名 `SAFETY_STREAM_ALLOWED_CIDRS`。主机名在清单里直接放行（不要求 DNS 为公网）；CIDR 匹配解析结果（IPv4-mapped IPv6 也处理）。
- 本机 CLI（`scripts/stream_probe_r876.py`）的 `describe/probe/grab/pull` 四处**显式**传 `allow_local=True`，所以本地回放/文件功能保留；HTTP 路由调用默认值，因此不依赖改 server.py 即生效。
- `probe` 在本地文件被拒时仍返回 `reachable/frame_read/opened/width/height/fps/codec/backend/elapsed_ms/error/notes` 完整字段（`protocol=""`），server `/api/stream/probe` 原本的 `result["ok"]=frame_read` 变成 false 并把中文 `error` 原样回 200。
- `pull_once` 把 `describe_stream()` 放进 `try/except StreamIngestError`：`StreamPolicyError` 返回 `ok=False` + `error`（server `/api/stream/snapshot` 不再因本地路径变 500）；畸形 URL 的 `ValueError` 仍保持原契约。

**回归测试** `tests/test_stream_ingest_r896_security.py`（10 项）：纯函数 + Flask `create_app(...).test_client()`（临时项目根，只读调用现有 app，不改 server.py）。覆盖本地 mp4、127.0.0.1、169.254.169.254、[::1] 默认被拒；私网 IP 默认拒绝、CIDR/主机名白名单放行；DNS 解析到 127.0.0.1 被拒；`allow_local=True` 本机入口可用；Flask probe 被拒、snapshot 被拒且无 `frame_url`/`path`、start 的 job 进入 error；白名单主机 mock `_open_capture` 能被调用。

### 顺手 P2

- **VID-02（P2 SECURITY）**：`redact_url` 对「无冒号 userinfo」整段打码（`rtsp://TOKEN@host` → `rtsp://***@host`）；`StreamSource.to_dict()` 的 `username` 只在公开字典中给 `***`（有用户名时）并新增 `has_username`，真实 `source.username` 仍仅供内存连接使用。已有带密码 URL 的 `admin:***@` 显示不变。
- **VID-04（P2 BUG）**：`grab_frames(prefix=...)` 只允许 `[A-Za-z0-9_.-]+` 且不能含 `..`，`../escape`、`sub/evil` 被 ValueError 拒绝；不再能把 jpg 写出 out_dir。
- **VID-06（P2 BUG）**：`video_tracking.run_video_tracking` 把「引擎构造 → probe → reset → 解码循环」全部放进 try/finally；捕获/构造/probe/reset 抛错都会 `capture.release()`；finally 中的二次 `tracking_engine.reset()` 异常被吞掉，不掩盖原始错误。回归 `tests/test_video_tracking_r896_leak.py`：reset 抛错、`TrackingEngine` 构造抛错两条 fake-capture 测试（修前均失败，release=0；修后 released>=1）。
- （附带）`pull_once` 对策略拒绝改为结构化返回（见上；原来只有 `StreamIngestError` 才 catch，策略错误会变成 ValueError 穿透）。

## 2. 既有测试的同步改动

- `tests/test_stream_ingest_r876.py`：
  - 新增模块级 autouse fixture，把 `SAFETY_STREAM_ALLOWED_HOSTS` 设为 `127.0.0.1,localhost,::1`；stream 测试的本地假流用显式白名单继续跑（生产默认不放行）。
  - 本地文件直调用处补 `allow_local=True`（`test_describe_stream_local_file`、`test_probe_local_file_path`）。
  - `test_mask_url...` 的 `rtsp://user@cam` 期望按 VID-02 改为 `rtsp://***@cam`。
- `tests/test_ui_wave2_r892.py::test_stream_templates_probe_snapshot_and_collect`：不再把 tmp 本地 mp4 裸路径直接 POST 给 HTTP API（按新安全默认应被拒，已有专项测试证明）。改用 `http.server` 在 127.0.0.1 上托管同一 mp4，设 `SAFETY_STREAM_ALLOWED_HOSTS=127.0.0.1`，将 snapshot/probe/start 的 url 改成该 HTTP 地址；保留所有成功路径断言（图片、宽度/高度、3 帧 job、stop 404 等）。没有放宽默认策略。

## 3. 测试证据

- 先写失败测试（修前）：
  - `pytest tests/test_stream_ingest_r896_security.py -q` → **9 failed, 1 passed**（本地描述、probe 本地/内网、CIDR、DNS、userinfo、prefix、Flask 本地/内网全失败；白名单通过项 1 在修前也自然通过）。
  - `pytest tests/test_video_tracking_r896_leak.py -q` → **2 failed**（reset 与引擎构造失败时 release=0）。
- 修后最终命令（原始输出见报告同目录 `fix_video_r896_pytest.txt`）：
  ```
  .venv\Scripts\python.exe -m pytest tests\test_stream_ingest_r896_security.py tests\test_video_tracking_r896_leak.py tests\test_stream_ingest_r876.py tests\test_video_tracking.py tests\test_ui_wave2_r892.py tests\test_video_analyzer_r876.py -q
  ```
  → **123 passed in 21.12s**。
- 额外：`pytest tests/test_fix_server_r896.py -q` → 20 passed（server route body 校验；仅确认没被本改动带坏，输出在 `D:\XHHinfo\tmp\fix_video_r896_server_extra.txt`）。

## 4. 残留与注意

- **DNS 校验是「解析后校验」，但 `cv2.VideoCapture(source.url)` 仍会按主机名重新解析**，对恶意 DNS 的 TTL=0 rebinding 不是强防；要彻底防需要连接层固定 IP/SNI 校验或只允许主机名白名单。当前至少阻断直接 IP/内网名；如安全要求更严，建议后续把未在 allowlist 中的主机名全部拒绝。
- `SAFETY_STREAM_ALLOWED_HOSTS` 是按主机名/CIDR（不按端口）放行，授权的摄像头主机所有端口可达，配置时应只列具体摄像头。
- 本次只修 VID-01/02/04/06 与本路径的 `pull_once` 结构化返回；VID-03/05/07/08... 未改（沿用上一份审计）。
- 未重启服务；需要重启后新默认才在运行中的进程生效（本次未重启）。
