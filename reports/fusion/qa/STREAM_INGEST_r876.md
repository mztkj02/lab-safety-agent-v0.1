# 常见监控流接入（RTSP / RTMP / HLS / HTTP-FLV / MJPEG / ONVIF）r876

> 归属：监控流接入后端模块（下一轮再接线到 `app/server.py` / `ui/index.html`，本轮**没有碰**这两个文件）
> 状态：**模块 + CLI + 测试已落地，本地四类流实测通过；真实品牌摄像头未实机验证**
> 工作区：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，基线 `9ad232a`（工作区原有 dirty 未动），**未 commit**
> 产物：`src/stream_ingest_r876.py`、`scripts/stream_probe_r876.py`、`tests/test_stream_ingest_r876.py`、本报告

---

## 1. 一句话结论

以前只能上传静态图/视频，现在后端能直接吃「常见主流监控流」的 URL：**协议识别 + 品牌 RTSP 模板 + 连通性探测（中文失败原因）+ 按 ≥1 FPS 采样抓帧**，全部走 `cv2.VideoCapture`（FFMPEG 后端），ffprobe 只做兜底解释。本地自造的 MP4 / HLS / MJPEG / RTSP / RTMP 五条流全部 `probe` 可达、`grab_frames` 抓到 3/3 帧；连不上的地址在超时上限内返回中文原因而不是挂死。**摄像头 URL 里的密码在 repr / to_dict / JSON / CLI 输出里一律 `***`。**

| 能力 | 状态 |
|---|---|
| 品牌 RTSP 模板（海康/大华/宇视/天地伟业/TP-LINK/通用） | ✅ 纯函数，含主/子码流、通道号、端口、百分号编码 |
| 协议识别（rtsp/rtmp/hls/flv/mjpeg/onvif/http/http-file/file） | ✅ 纯函数，含品牌反推与协议注意事项 |
| `probe()` 连通性探测 | ✅ 返回分辨率/帧率/编码/耗时/中文原因，硬超时 |
| `grab_frames()` 1 FPS 抽帧 | ✅ 用流自身 PTS 采样，直播/文件都取到 1 秒一帧 |
| `pull_once()` 单帧验证（测试连接） | ✅ 失败不抛异常，返回结构化错误 |
| CLI `describe / build / probe / grab / pull / list` | ✅ 密码打码，退出码 0/2/3/4/5 |
| 真实摄像头 | ❌ 未实机（无设备），模板按厂商公开文档写法给出 |

---

## 2. 支持的协议与品牌

### 2.1 协议

| 协议 | 识别特征 | 实时 | 实测 | 备注 |
|---|---|---|:--:|---|
| `rtsp` | `rtsp://` / `rtsps://` | ✅ | **✅ 本地 mediamtx** | 安防摄像头最常见；FFmpeg 自动协商 TCP/UDP |
| `rtmp` | `rtmp://` / `rtmps://` | ✅ | **✅ 本地 mediamtx** | 首连约 5–6 秒，默认超时建议 ≥10 |
| `hls` | `http(s)://...m3u8` | ✅ | **✅ ffmpeg 切片 + http.server / mediamtx** | 分段拉流，首帧延迟取决于切片时长 |
| `http-flv` | `http(s)://...flv` | ✅ | ❌ 未实测（没有 FLV 服务可搭） | 低延迟预览常用，解码依赖 FFmpeg |
| `mjpeg` | `mjpg/mjpeg`、`action=stream`、`videostream.cgi` 等 | ✅ | **✅ 纯 Python multipart 推送** | 逐帧 JPEG，帧率由设备决定 |
| `onvif` | `rtsp://.../onvif/...` 或 `onvif://` | ✅ | ❌ 未实测（不实现发现协议） | **只做识别与说明**：ONVIF 是控制面，媒体仍走 RTSP |
| `http` | 其他 `http(s)://` | ✅ | ⚠️ 仅识别 | 未识别流，提示确认 Content-Type |
| `http-file` | `http(s)://...mp4` | ❌ | **✅ 本地 HTTP 上的 mp4** | 没有摄像头时的端到端测试源 |
| `file` | 本地路径或视频后缀 | ❌ | **✅ 本地 mp4** | 离线回放 |

### 2.2 品牌模板（`build_url`）

| vendor | 主码流 | 子码流 | 说明 |
|---|---|---|---|
| `hikvision` 海康 | `/Streaming/Channels/{ch}01` | `{ch}02` | 通道 N 主/子 = 10N01 / 10N02，第 1 通道 101/102 |
| `dahua` 大华 | `/cam/realmonitor?channel={ch}&subtype=0` | `subtype=1` | channel 从 1 开始 |
| `uniview` 宇视 | `/media/video{ch}` | **fail closed** | 子码流路径随型号/固件不同，模板故意不给，必须 `path=` 指定 |
| `tiandy` 天地伟业 | `/stream1` | `/stream2` | 部分固件要带通道号，用 `path=` 覆盖 |
| `tplink` TP-LINK/VIGI | `/stream1` | `/stream2` | 同上 |
| `generic` 通用 | 基地址 | 基地址 | 只生成 `rtsp://user:pass@host:port/`，路径用 `path=` |

中文/简称别名都认：`海康`、`HIK`、`大华`、`宇视`、`天地伟业`、`tp-link`、`通用`。

> 诚实边界：这些路径是厂商公开文档/常见固件的写法，**没有真机验证**。同一品牌不同固件（尤其是 NVR 通道号、宇视子码流）可能不同——`build_url(..., path="/实际路径")` 可以覆盖，或者直接把摄像头后台给出的完整 RTSP URL 交给 `probe/grab_frames`。

---

## 3. 怎么用（API / CLI）

### 3.1 Python API

```python
import sys; sys.path.insert(0, "src")
import stream_ingest_r876 as si

# 1) 按品牌生成地址（返回值含明文密码，仅用于连接；不要写日志）
url = si.build_url("hikvision", "192.168.1.64", "admin", "密码", channel=1, stream="main")
# -> rtsp://admin:%E5%AF%86%E7%A0%81@192.168.1.64:554/Streaming/Channels/101

# 2) 识别用户直接贴进来的地址（repr / to_dict 自动打码）
src = si.describe_stream("rtsp://admin:pass@192.168.1.64:554/Streaming/Channels/101")
print(src)                     # StreamSource(protocol='rtsp', url='rtsp://admin:***@...', ...)
print(src.to_dict()["vendor"]) # 'hikvision'

# 3) 测试连接（打开 + 读一帧；失败不抛，给中文原因）
r = si.probe(url, timeout=5)
# {'reachable': True, 'frame_read': True, 'width': 1920, 'height': 1080,
#  'fps': 25.0, 'codec': 'h264', 'backend': 'cv2', 'elapsed_ms': 380, 'error': ''}

# 4) 按 1 FPS 抽 3 帧存 jpg（返回路径 + 时间戳）
frames = si.grab_frames(url, n=3, fps=1.0, out_dir="tmp/cam1")
# [{'path': '.../frame_001_000000.00s.jpg', 'timestamp': 0.0, 'target_seconds': 0.0, ...}, ...]

# 5) 「测试连接」按钮语义：抓一帧，不抛异常
r = si.pull_once(url, timeout=10, save=False)
```

行为约定：
- `grab_frames(fps=...)` 的 **下限是 1.0**，传 0.5 直接 `ValueError`（需求是「按 ≥1 FPS 采样」，不让调用方悄悄降到 1 帧/几秒）；
- 时间戳优先用流自身的 `CAP_PROP_POS_MSEC`（所以 HTTP/HLS 文件源能秒抓第 0/1/2 秒，不用真等 2 秒）；直播流取不到 PTS 时退化为墙钟；
- 采样窗口从**第一帧到达时刻**起算，直播流已经跑了几小时也不会连丢前几帧；
- 一帧都没取到 → `StreamReadError`（中文）；取到一部分 → 原样返回，调用方比对 `len(frames) < n`；
- `probe` 的 `reachable` 表示「至少一条探测路径读到了流」，`frame_read` 表示「cv2 真读到了帧」（下游抽帧依赖它）。

### 3.2 CLI

```bash
# 看支持范围
python scripts/stream_probe_r876.py list

# 生成地址（终端只显示打码后的地址；明文写文件，不回显）
python scripts/stream_probe_r876.py build -v hikvision -H 192.168.1.64 -u admin \
    --password-env CAM_PASS --channel 1 --out-url tmp/cam_url.txt

# 识别 / 探测 / 抓帧 / 单帧验证
python scripts/stream_probe_r876.py describe "rtsp://admin:pw@192.168.1.64:554/Streaming/Channels/101"
python scripts/stream_probe_r876.py probe "rtsp://..." --timeout 5 --json
python scripts/stream_probe_r876.py grab "http://127.0.0.1:9000/index.m3u8" --n 3 --fps 1 --out-dir tmp/hls
python scripts/stream_probe_r876.py pull "rtsp://..." --no-save
```

退出码：`0` 成功 / `2` 参数或地址错误 / `3` 流不可达 / `4` 抽帧失败 / `5` 缺少 opencv。
**密码只从 `--password-env`（推荐）或 `--password` 取；`build` 默认不打印明文，需要可直接连接的地址时写进 `--out-url` 文件。**

### 3.3 安全（密码打码）

- `StreamSource` 的 `repr()/str()/to_dict()/masked_url` 全部是 `user:***@host`；`password` 字段仍在内存里供连接使用；
- `mask_url()` 同时处理 userinfo 和 query 里的 `password/token/key/pwd/...`；
- `probe/grab_frames/pull_once` 的返回值和报错文本里只有打码 URL（报错文本还会再做一次 `user:pass@` 替换）；
- CLI 的所有输出（含 `--json`）都是打码后的；测试里专门断言了「密码不出现在 stdout / JSON / repr」。

---

## 4. 实测

### 4.1 环境

| 项 | 值 |
|---|---|
| OS / Python | Windows / `.venv` Python 3.12.14 |
| opencv | `cv2 5.1.0`（FFMPEG 预编译后端，avcodec 63.1.102） |
| ffmpeg / ffprobe | `C:\Users\25486\.dsh\bin\ffmpeg.exe` 7.1-essentials_build（gyan.dev），`where ffmpeg` 能找到 |
| 本地流媒体服务 | mediamtx **v1.11.3** windows_amd64（经 `gh-proxy.com` 下载），监听 8554/1935/8888 |
| 测试视频 | 自造 320×240 / 10 FPS / 5 秒 mp4（`cv2.VideoWriter`，mp4v），画面有移动红圆 |

方法：`tmp/r876_verify.py`（本地临时脚本，不入库逻辑见 §7）起 python `http.server` 提供 mp4 与 HLS，再起纯 Python MJPEG multipart 推送；RTSP/RTMP/HLS 由 mediamtx + ffmpeg 推 h264 流（`-re -stream_loop -1 -f rtsp/-f flv`）。每条流跑 `probe(timeout=6)` + `grab_frames(n=3, fps=1.0)`。

### 4.2 结果（本轮实测，单位秒）

| 源 | 制造方式 | probe | grab 3@1fps | 帧时间戳 | 结论 / 瓶颈 |
|---|---|---:|---:|---|---|
| HTTP-MP4 | `cv2.VideoWriter` + python http.server | 0.349 | 0.342 | 0.000 / 1.078 / 2.078 | ✅ 用 POS_MSEC 采样，不需要真等 2 秒 |
| HLS | `ffmpeg -f hls -hls_time 1` + http.server | 0.066 | 0.223 | 0.062 / 1.100 / 2.100 | ✅ 切片已齐时首帧极快 |
| MJPEG | 纯 Python multipart（50ms/帧） | 0.015 | 2.648 | 0.033 / 1.052 / 2.052 | ✅ 打开最快；抓帧耗时≈真实推送时长 |
| RTSP | mediamtx 8554 + ffmpeg 推 h264 | 1.527 | 5.027 | 0.900 / 1.900 / 2.900 | ✅ 主要耗时在等关键帧/建立会话 |
| RTMP | mediamtx 1935 + ffmpeg 推 flv | 6.091 | 6.507 | 0.016 / 1.100 / 2.100 | ✅ 能连，但**首连慢**（≈6s，超默认 5s），建议默认 timeout=10 |
| HLS(mediamtx) | mediamtx 8888 | 5.545 | 0.142 | 0.049 / 1.100 / 2.100 | ✅ 等 mediamtx 切片，probe 慢、抓帧快 |
| 不可达 RTSP | 关闭的 18554 端口 | 5.033（timeout=5） | — | — | ✅ 返回「连接超时…（IP/端口不通…）」，不挂死 |
| 不可达 HTTP | `127.0.0.1:1` | 2.038（timeout=2） | — | — | ✅ 同上 |

关键结论：
- **能取到 3/3 帧，且 1 FPS 采样真的隔 1 秒**（时间戳差 0.9–1.1s，包含源关键帧抖动）；
- 打开耗时是主要瓶颈：RTSP/RTMP 要等 FFmpeg 建立会话 + 拿到关键帧；HLS 要等切片；本地 HTTP/MJPEG 几乎瞬时；
- 超时有硬上限：`probe` 用 `OPEN/READ_TIMEOUT_MSEC` + 守护线程双重兜底，连不上的地址在 `timeout+` 一点点内返回中文原因（实测 5.03s / 2.04s）；**不设超时时 cv2/FFmpeg 对不通的 RTSP 会挂 30 秒以上**，这是实测踩到的坑，已修；
- `probe` 打开阶段就占满超时（>0.75×timeout）时跳过 ffprobe，避免失败场景耗时翻倍。

### 4.3 测试

```
python -m pytest tests/test_stream_ingest_r876.py -q
46 passed in 10.15s
```

覆盖：品牌别名/六个品牌主子码流模板/通道与端口/百分号编码/参数校验；打码（userinfo + query + repr + JSON + CLI）；协议识别 12 条 URL + 品牌反推 + ONVIF 说明 + 本地文件 + 非法输入；`probe`（HTTP mp4、本地文件、MJPEG、HLS、不可达）；`grab_frames`（3 帧时间戳与 JPEG 头、fps<1 拒绝、不可达抛中文错）；`pull_once`（落盘/不落盘/失败）；CLI 六个子命令、`--password-env`、`--out-url`、JSON 输出与退出码。**不依赖外网和摄像头**；HLS 用例在无 ffmpeg 时自动 skip。

---

## 5. 限制与诚实边界

1. **没有真实品牌摄像头**：模板 URL 未在真机验证；海康/大华/宇视等固件差异（通道号、子码流路径、NVR 与 IPC 差别）只能靠 `path=` 或直接贴完整 URL 兜底。
2. **RTSP/RTMP 是本地合成流验证**（mediamtx + ffmpeg 推 h264），不是真实 IPC；真实设备的鉴权（Digest/Basic）、双码流、UDP 丢包没有覆盖。mediamtx 未开鉴权，所以 **401 认证失败分支没有实机证据**（代码里有 401/403/404/超时/拒绝/解析失败的分类，靠 FFmpeg 报错文本映射）。
3. **HTTP-FLV 未实测**：没有现成 FLV 服务；能识别且 cv2/FFmpeg 一般能解，但没实测数据就不算通过。
4. **ONVIF 只做识别，不做发现**：不实现 WS-Discovery / GetStreamUri；ONVIF 设备仍需用户填 RTSP 地址。
5. **宇视子码流 fail closed**：没有可靠模板就报错要求 `path=`，不编一个连不上的地址。
6. **单帧/短采样，不是持续监控**：没有常驻采集线程、没有环形缓冲、没有重连退避、不写数据库；持续监控需要上层循环调用或下一轮接调度层（r882 正在做 job runtime）。
7. **不做转码/WebRTC**：浏览器不能直接播 RTSP；前端要预览得靠 HLS/FLV/MJPEG 或后端转码/WebRTC，本轮不在范围内。
8. **cv2 超时会往 stderr 打 FFmpeg WARN**（`Stream timeout triggered...`），不影响返回值；如果接到 Web 服务后嫌日志吵，可以在进程级调 `cv2.utils.logging.setLogLevel`（本轮没动，避免影响其它模块）。
9. **`build_url` 返回明文密码**（连接必需）：调用方只能写日志用打码版本；CLI 已按此实现（明文只写文件）。
10. **抽帧是同步的**：`grab_frames` 会占用调用线程 n/fps 秒；Web 请求里不要直接抓 10 帧，用 `pull_once` 或后台任务。

---

## 6. 下一步接线建议（留给 server.py / ui）

1. 新增 `POST /api/stream/probe`：入参 `{url}` 或 `{vendor, host, user, password, channel, stream}`，**只返回打码 URL** + `reachable/frame_read/宽高/编码/中文原因`；
2. 新增 `POST /api/stream/snapshot`：内部 `pull_once(url, save=True)`，把帧写进现有 `runs/` 或 `tmp/stream_r876/`，返回帧路径 + 打码 URL，供前端展示；
3. 摄像头密码进 `.env` 或 `configs/`，**不要进前端/日志/报告**；服务端配置里存 `build_url` 生成的完整 URL 时用 `0600` 文件；
4. 「测试连接」按钮直接映射 `probe()`（语义现成：失败不抛、中文原因、有耗时）；
5. 持续监控（每 1 秒一帧送分析）留给调度层：按 `grab_frames(url, n=1, fps=1.0)` 循环，或等 r882 的 job runtime 接上；
6. 前端如果要低延迟预览，优先让摄像头出 HLS/MJPEG/FLV；RTSP 需要转码，别指望浏览器直连。

---

## 7. 文件与复现

新增（未 commit）：
- `src/stream_ingest_r876.py`（44 KB）：模板/识别/打码/`probe`/`grab_frames`/`pull_once`/`StreamSource`
- `scripts/stream_probe_r876.py`（12.5 KB）：CLI（list/describe/build/probe/grab/pull）
- `tests/test_stream_ingest_r876.py`（24 KB）：46 个用例
- `reports/fusion/qa/STREAM_INGEST_r876.md`：本报告

未改：`app/server.py`、`ui/index.html`、`src/streaming.py`、`src/llm.py` 等任何现有文件。

复现：

```bash
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests\test_stream_ingest_r876.py -q

# 本地四类流实测（需要 ffmpeg；RTSP/RTMP 需先起 mediamtx 8554/1935 并用 ffmpeg 推流）
.\.venv\Scripts\python.exe tmp\r876_verify.py
```

> `tmp/r876_verify.py`、`tmp/r876_exp.py`、`tmp/r876_rtsp.py`、`tmp/r876_hls.py` 是本次实测用的临时脚本（`tmp/` 在 .gitignore 内，不入库）；CLI 与 pytest 已覆盖同样的路径，长期复现以 pytest 为准。
