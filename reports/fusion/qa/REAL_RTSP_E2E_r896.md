# REAL_RTSP_E2E_r896 — 本地 RTSP server 协议实测（非真摄像头）

- 时间：2026-12-22 07:56–08:00（Asia/Shanghai），延续 SIM 报告时间盒。
- **结论边界**：真实 RTSP 协议、**本地 MediaMTX server（v1.11.3）**、ffmpeg lavfi 实时推流；**不是真摄像头**，不涉及真实监控设备、鉴权或生产网络。
- 未修改 `src/`、`app/server.py`、`ui/index.html`；未改 SIM 报告、未 commit、未重启。

## 1. 怎么搭的

1. 使用本机已有的 `tmp/mediamtx/mediamtx.exe`（启动日志：`MediaMTX v1.11.3`；不是本轮下载），`mediamtx.yml` 复制到临时目录，用环境变量覆盖到随机本地端口：
   - RTSP：`127.0.0.1:<rtsp_port>`（本次 52522）；API：`127.0.0.1:<api_port>`（本次 52523）；
   - 其余协议（RTMP/HLS/WebRTC/SRT）关闭。
2. ffmpeg 7.1 实时推流到 `rtsp://127.0.0.1:<port>/live`：
   ```
   ffmpeg -re -f lavfi -i testsrc2=size=160x120:rate=5:duration=3600 \
     -c:v libx264 -preset ultrafast -tune zerolatency -g 10 -pix_fmt yuv420p \
     -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:<port>/live
   ```
   MediaMTX API `GET /v3/paths/list` 显示 `source.type=rtspSession`、`ready=true`、`tracks=["H264"]`。
3. 读取端全部走仓库真实代码：
   - 直接 `stream_ingest_r876.probe(...)`；
   - 直接 `stream_ingest_r876.grab_frames(...)`（OpenCV/CV2 5.1.0 的真实 RTSP 客户端）；
   - `create_app(临时 project root)` + Flask `test_client` 的 `/api/stream/start`、`/api/stream/jobs/<id>`、`/stop`、`frame_url`；
   - 分析使用 server 的 `MockLLM`（`mock:true`，无外网、无费用）。

## 2. 实跑结果（`tests/test_real_rtsp_e2e_r896.py`，1 passed in 25.49s）

### 2.1 `probe`（真实 RTSP 协议）

```
reachable=True frame_read=True width=160 height=120 fps=5.0 codec=h264 backend=cv2 error=''
```

### 2.2 `grab_frames(n=3, timeout=10, max_seconds=20)`

- 3 帧，时间戳 `[1.0, 2.0, 3.0]`（间隔 1.0s），尺寸均为 `160×120`，字节数约 `6510 / 6950 / 6819`，文件均存在且 >0。
- 说明是真实 RTSP 逐帧解码，不是本地文件直读。

### 2.3 Flask `/api/stream/start` → done（MockLLM）

- `202` 起点成功，返回 `job_id`、`max_frames=3`；轮询到 `status=done`、`phase=done`。
- 3 条帧记录，`progress`: `processed=3, total=3, elapsed_s=5.93, fps=0.506, lag_s=2.93`；`meta`: `frames_analyzed=3, simulated=true, fps=0.506, wall_s=5.927, meets_1fps=false`。
- 所有帧 `status=simulated`、`simulated=true`、无 `error`；`summary.simulated=true`；`frame_url` 返回 JPEG（`\\xff\\xd8`）；job 的 `r892-stream-<id>` 线程在 3s 检查窗内退出。
- **FPS 口径观察（不是连接失败）**：帧时间戳严格 1s 间隔（`1.0/2.0/3.0`），但 `elapsed_s` 从 `start` 起算、包含 RTSP 连接/首帧启动开销 → 整段墙钟吞吐 `0.506 fps`，所以 `meets_1fps=false`。这是现有 `len(frames)/wall_s` 口径的已知边界；若要“有效采样率”，应另立不含建连开销的指标，本轮未改 server，以免改变既有口径。

### 2.4 RTSP 采集中 stop

- `/api/stream/start` `max_frames=12, mock:true`；等待到 `phase=capturing` 后再等 0.5s，POST `/api/stream/jobs/<id>/stop` → `200 {ok:true, stopping:true}`。
- stop 后 **0.26s** 任务变为 `status=stopped`、`phase=done`；`error` 为「已取消采集」；`frames=[]`（不把已抓到的一半帧作为结果返回）；`r892-stream-<id>` 线程在 3s 内退出。
- 这走通了 `stop -> _R892_STREAM_CANCELS event -> grab_frames(cancel_event=...) -> _with_deadline(external_cancel_event) -> release capture -> StreamCancelledError -> stopped` 的真实 RTSP 链路。

## 3. 边界 / 结论

- **本地 RTSP server 协议实测通过（非真摄像头）**：连接、probe、逐帧解码、Flask 起点/状态/帧 URL、MockLLM 逐帧分析、采集阶段 stop 与线程收尾均通过。
- 不验证真摄像头、RTSP 鉴权、真实广域网抖动/防火墙、长时间稳定性、真实 VLM 花费；`MockLLM` 输出是模拟，不代表真实风险结论。
- 早前 `ffmpeg -rtsp_flags listen` 的尝试（3s 超时）仅用于说明为何换 MediaMTX；最终实测路径是 MediaMTX，结果以本节为准。SIM 报告中的“模拟流非真 RTSP”仍保留不变。
- 未发现需要改 `src/stream_ingest` 的阻塞 bug；未动 server/ui。

## 4. 产物

- 测试：`tests/test_real_rtsp_e2e_r896.py`（1 条；缺少 ffmpeg/mediamtx 时 pytest.skip）。
- 原始 pytest 输出：`reports/fusion/qa/REAL_RTSP_E2E_r896.txt`（`1 passed in 25.49s`）。
- MediaMTX 原始日志：`reports/fusion/qa/REAL_RTSP_E2E_r896_mediamtx.log`（`MediaMTX v1.11.3`；RTSP session 发布/读取/TCP 记录）。
- ffmpeg publisher log：`reports/fusion/qa/REAL_RTSP_E2E_r896_publisher.log`（为空，即无 warning/error）。
- 前一报告：`reports/fusion/qa/SIM_RTSP_E2E_r896.md`（未覆盖）。
