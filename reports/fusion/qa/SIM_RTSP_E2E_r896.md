# SIM_RTSP_E2E_r896 — 模拟监控流 E2E（非真 RTSP）

- 时间：2026-12-22 07:18–07:25（Asia/Shanghai），时间盒 20 分钟。
- 结论只叫 **模拟流 E2E**：源是 **本机 ffmpeg 合成 MP4 + 本地 HTTP**，**没有真实摄像头、没有真 RTSP 流**；VLM 使用 server 的 **MockLLM**（`mock: true`，不花钱、无外网）。
- 可重复测试：`tests/test_sim_stream_e2e_r896.py`
- 原始输出：`reports/fusion/qa/SIM_RTSP_E2E_r896.txt`（pytest `-v -s` 原文）
- **未改 `src/`、`app/server.py`、`ui/index.html`**（仅新增本测试与报告）；未 commit、未重启。

## 1. 模拟方法

1. 本机 ffmpeg：`ffmpeg version 7.1-essentials_build-www.gyan.dev`，生成 **12 秒、160×120、5 fps、H.264/MP4** 的 `testsrc` 合成视频（`-c:v libx264 -pix_fmt yuv420p -movflags +faststart`）。
2. Python `ThreadingHTTPServer` 在 `127.0.0.1` 的临时端口提供该 MP4（普通本地 HTTP，**不是 RTSP**），测试设置 `SAFETY_STREAM_ALLOWED_HOSTS=127.0.0.1`（显式白名单，未放松默认安全策略）。
3. `create_app(临时 project root)` + Flask **test_client**（真实 Flask 路由与真实后台 `_runner` 线程；同进程、非独立监听服务器）调用：
   - `POST /api/stream/start`，body `{url, max_frames: 3, mock: true}`；
   - `GET /api/stream/jobs/<id>` 轮询；`POST /api/stream/jobs/<id>/stop`；
   - `GET` frame URL 取回 JPEG。
4. stream 采集走真实 `stream_ingest_r876.grab_frames` → OpenCV/CV2 5.1.0 实际解码生成的 MP4 → `video_analyzer_r876._analyze_one_frame(MockLLM, ...)`；**不 mock grab_frames，不 mock Flask 路由**。

## 2. 结果

### 2.1 正常链路（文件内 2 passed in 2.11s；verbose 重跑 2 passed in 2.14s）

- `/api/stream/start` → 202，返回 `job_id`、`max_frames=3`、`ok=true`。
- 轮询到 `status=done`、`phase=done`；`frames` **3 帧**，`progress.processed=3`、`progress.total=3`、`progress.fps>0`，`meta.frames_analyzed=3`、`meta.simulated=true`。
- 3 条帧记录全部 `status="simulated"`、`simulated=true`、无 `error`；证明至少 3 帧真的经过 MockLLM 分析路径（不是只抓帧）。
- `summary.simulated=true`；公共 payload 无 `frame_path`；`frames[0].frame_url` 以 HTTP 200 返回有效 JPEG（`\xff\xd8`）。
- 完成后 stop 仍 200/`ok=true`；不存在的 job：`GET`/`POST stop` 均 404。
- 任务结束 `r892-stream-<job_id>` 线程在 2s 窗口内消失；无异常/无残留 runner。

### 2.2 stop：阻塞采集时真取消（同一测试文件的第 2 条）

- HTTP handler 对视频请求**首字节前 sleep 2.5s**，让真实 `grab_frames` 的 cv2 open 阻塞在慢 HTTP 源。
- `start`（`max_frames=12`）后 0.25s 读到 `status=running`，调用 `POST /api/stream/jobs/<id>/stop` → 200/`ok=true`/`stopping=true`。
- 测试断言 stop 后 **<3.0s** 任务变为 `status=stopped`、`phase=done`、`error` 含「已取消采集」；`frames=[]`、`progress.processed=0`；job 目录下没有 JPEG（不返回/不落盘部分帧）；`r892-stream-<id>` 线程 2s 内消失；公共 payload 可 JSON 序列化且无 `cancel_event` 字段；对已 stopped 任务再次 stop 仍 200/`ok=true`。
- 这是 `S4-11` 的 server `_R892_STREAM_CANCELS` event → `grab_frames(cancel_event=...)` → `_with_deadline(external_cancel_event=...)` → `capture.release()` → `StreamCancelledError` → `stopped` 的实际链路（不是只测 server 单测）。

## 3. 本地 RTSP 尝试与边界

- **尝试** `ffmpeg -re -stream_loop -1 -i sim.mp4 -c copy -f rtsp -rtsp_flags listen rtsp://127.0.0.1:<临时端口>/live`：ffmpeg 进程存活，但随后 `stream_ingest.probe(url, timeout=3.0, allow_local=True)` 返回 `reachable=false, frame_read=false`，错误为「连接超时：3.0 秒内没有收到视频数据」。未继续深挖（时间盒），所以**本报告不是真 RTSP 验证**；正式验证需要真实 RTSP 摄像头/RTSP 服务。
- 本 E2E 的 Flask 是 `test_client()` 同进程调用，不是外部 TCP 监听服务器；但走的是真实 `create_app` 路由、真实后台线程、真实 `grab_frames` 与真 cv2 解码；已覆盖 `/api/stream/start` / poll / stop / frame 的 contract。
- stop 场景覆盖 **阻塞 open/慢 HTTP 首字节**；稳态 read 中取消由 `tests/test_stream_cancel_s411_r896.py` 的阻塞 read 单测覆盖。analyzing 阶段对已开始的单帧 MockLLM 调用仍按 server 现有设计在帧间看 `stop_requested`（本次未发现异常，未改 server）。
- 没有直接统计操作系统句柄数量；断言了 runner 线程退出，capture release 由 `tests/test_stream_cancel_s411_r896.py` 与 `tests/test_video_tracking_r896_leak.py` 的 fake-capture 单测覆盖。`_R892_STREAM_CANCELS` 条目由 server 的 `_r892_prune` 在任务堆积时清理（不是无限增长），本次未观察到泄漏/异常。
- 小边界：对已 `done` 的 stream job 调 stop，`api_stream_job_stop` 仍返回 `stopping:true`/`ok:true` 并置 `stop_requested`；状态保持 done、不重启任务。未改 server（server4 在改），仅记录供 owner 决定是否与 video stop 的 `stopping:false` 统一。

## 4. 测试与原始输出摘要

```
.venv\Scripts\python.exe -m pytest tests/test_sim_stream_e2e_r896.py -v -s
# tests/test_sim_stream_e2e_r896.py::test_sim_stream_http_ffmpeg_to_mock_analysis_e2e PASSED
# tests/test_sim_stream_e2e_r896.py::test_sim_stream_stop_during_blocked_capture_cancels_real_grab PASSED
# 2 passed in 2.14s

.venv\Scripts\python.exe -m pytest tests/test_sim_stream_e2e_r896.py tests/test_p2_stream_stop_server_r896.py tests/test_ui_wave2_r892.py tests/test_stream_cancel_s411_r896.py -q
# 21 passed in 8.59s
```

- 测试文件：`tests/test_sim_stream_e2e_r896.py`（2 条）。
- 原始输出：`reports/fusion/qa/SIM_RTSP_E2E_r896.txt`。
- 说明：本报告标题/正文中的「模拟流 E2E」≠「真 RTSP 已验」；未声称真实监控摄像头可达。
