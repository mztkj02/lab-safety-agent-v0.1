# P2_FIX_audit-video_r896 — audit-video 23 条 P2 清零 + S4-11 流取消追加（已 fixed）

- owner：audit-video；时间：2026-12-22 01:37–01:56（Asia/Shanghai）
- 输入：`reports/fusion/qa/P2_TRIAGE_r896.md` `## audit-video`（23 条：R896-S4-12..16 + VID-02..VID-19）+ audit-server-4 的 `S4-11` 流停止采集 handoff（p2-handoff-s4-11 与 p2-handoff-s4-11-server）
- 写范围：`src/stream_ingest_r876.py`、`src/video_analyzer_r876.py`、`src/report_pdf_r875.py`、`src/video_tracking.py` + tests；`scripts/stream_probe_r876.py` 仅改 CLI `allow_local` / error_code 兼容（上一轮已做）。**未改 app/server.py、ui、未 commit、未重启**。
- 状态文件：`reports/fusion/qa/p2_status_audit-video.json`（原 23/23 无漏 + 追加 S4-11 = 24 条）；原始测试输出：`reports/fusion/qa/p2_tests_audit-video.txt`。

## 0. 四类计数

| fixed | already_fixed | wontfix | handoff | 合计 |
|---:|---:|---:|---:|---:|
| **21** | **3** | **0** | **0** | **24** |

- already_fixed：VID-02、VID-04、VID-06（来自上一轮 fix-video-r896，已重新跑测试复核仍在）。
- 原 23 条：**fixed 20 / already_fixed 3 / wontfix 0 / handoff 0**（VID-07 经 p2-handoff-vid07 的 analyzer 侧 + audit-server-4 的 server stop 路由/取消接线后已 fully fixed；详见 §3）。
- 追加 **S4-11**（不在原 23 条）：**fixed（analyzer + server 两轮握手）**。`grab_frames` 已支持 cancel_event；server4 的 p2-handoff-s4-11-server 已建 `_R892_STREAM_CANCELS`、stop 置 event、传 `grab_frames(..., cancel_event=event)` 并捕 `StreamCancelledError` → `stopped`，详见 §3.2。
- 无 wontfix。
- 最终相关回归（含 server S4-11 接线）：**194 passed in 31.50s**（12 个测试文件，含 `tests/test_vid07_cancel_r896.py`、`tests/test_stream_cancel_s411_r896.py`、`tests/test_p2_stream_stop_server_r896.py`、`tests/test_p2_server4_r896.py`；未设 PYTHONIOENCODING）。server4 的 `tests/test_p2_stream_stop_server_r896.py` 单跑 **1 passed in 0.30s**。
  ```
  .venv\Scripts\python.exe -m pytest tests\test_stream_cancel_s411_r896.py tests\test_vid07_cancel_r896.py tests\test_p2_video_r896.py tests\test_stream_ingest_r896_security.py tests\test_video_tracking_r896_leak.py tests\test_stream_ingest_r876.py tests\test_video_tracking.py tests\test_ui_wave2_r892.py tests\test_video_analyzer_r876.py tests\test_report_pdf_r875.py -q
  ```
- 额外：`tests/test_ui_wave2_r892.py + tests/test_fix_server_r896.py` → 34 passed in 8.58s（server 侧无回归）。

## 1. 23 条逐条结果

| ID | 状态 | 改法 / 依据 | 测试 |
|---|---|---|---|
| R896-S4-12 | fixed | 卡片与 `_meta_from_report` 摘要统一用 `counts["pending_review"]`（队列口径）；`needs_human_review` 仍保留字段但不再作展示数字 | `test_p2_video_r896.py::test_pdf_pending_review_uses_pending_review_queue_count` |
| R896-S4-13 | fixed | `build_timeline` 逐类型检查 `abs(t-(last_t+step)) > max(0.25*step,0.05)` 就关闭事件（丢帧/跳变不再合并） | `::test_timeline_splits_on_timestamp_gap` |
| R896-S4-14 | fixed | `_box_to_percent(..., normalized=)` 显式来源：`bbox/bbox_xyxy/box` 按像素，`bbox_norm_xyxy` 按归一化；只有无 size 的遗留 `boxes` 保留启发式 | `::test_pdf_pixel_bbox_001_is_not_treated_as_normalized` |
| R896-S4-15 | fixed | `resolve_report_image` 候选 `resolve()` 后必须在 `root.resolve()` 或 `report_dir.resolve()` 内（符号链接也解析），任意绝对路径图片被拒 | `::test_pdf_rejects_image_outside_project_root` |
| R896-S4-16 | fixed | `generate_pdf` 写同目录唯一 `.{name}.{pid}.{urandom}.tmp.pdf`，校验/盖章后 `os.replace`；失败/超时保留旧 PDF 并 finally 删临时文件。`_stamp_page_numbers` 的 `.stamped.pdf` 也改 pid+urandom 并异常清理 | `::test_pdf_failed_generation_keeps_old_pdf_and_unique_tmp`；`test_report_pdf_r875.py::test_generate_pdf_end_to_end` |
| VID-02 | already_fixed | 无冒号 userinfo 整段 `***`；`to_dict()["username"]` 打码为 `***` + `has_username`；真实 `source.username` 只在内存 | `test_stream_ingest_r896_security.py::test_userinfo_mask` |
| VID-03 | fixed | `target_dir.mkdir` 移入打开 capture 后的 `try`，mkdir 异常也走 finally release | `test_p2_video_r896.py::test_grab_frames_mkdir_failure_releases_capture` |
| VID-04 | already_fixed | `grab_frames(prefix=...)` 只许 `[A-Za-z0-9_.-]+` 且不能含 `..` | `test_stream_ingest_r896_security.py::test_grab_frames_rejects_prefix_path_traversal` |
| VID-05 | fixed | ffprobe fallback `ok` 但 `frame_read=false` 时不再清空 `error`，改为「流元数据可达，但 cv2 未能解码/抽取视频帧…」；server 照旧 `ok=frame_read` 会把原因带回 | `::test_probe_ffprobe_ok_but_no_frame_has_actionable_error` |
| VID-06 | already_fixed | 引擎构造/probe/reset/循环全部 try/finally；任何早期异常都 release capture | `test_video_tracking_r896_leak.py::test_engine_reset_error_does_not_leak_capture`、`::test_engine_constructor_error_does_not_leak_capture` |
| VID-07 | **fixed**（analyzer+server 两轮握手） | analyzer：`sample_frames/analyze_video` 的 `cancel_event`/`total_timeout_s`、`VideoAnalysisCancelled`、`future.cancel()` + `pool.shutdown(wait=False, cancel_futures=True)`；server4 已接 `/api/video/jobs/<id>/stop` + `_R892_VIDEO_CANCELS` event + `analyze_video(..., cancel_event=event, total_timeout_s=900)` + 捕获 `VideoAnalysisCancelled` | `tests/test_vid07_cancel_r896.py` 4 条；`tests/test_p2_server4_r896.py` 25 passed（server owner） |
| VID-08 | fixed | 保留 `max_findings=8`、`max_advice=6` 默认，但用全量算 `hidden_findings/hidden_advice`，发现表/建议节后明确加「另有 N 条有限风险… / 类整改建议…」note | `::test_pdf_truncation_is_disclosed` |
| VID-09 | fixed | `analyze_video` 在 `1.0/fps` 之前校验 `math.isfinite(fps) and fps>0`；fps=0 → ValueError（原 ZeroDivisionError） | `::test_analyze_video_fps_zero_is_value_error` |
| VID-10 | fixed | `native_fps<=0` 时改用 `CAP_PROP_POS_MSEC`；无可用的 PTS 时抛明确 ValueError（帧率/PTS 不可用），不再 `float(idx)` 当秒 | `::test_zero_native_fps_does_not_use_frame_index_as_seconds` |
| VID-11 | fixed | `wall_s/analyze_wall_s` 输出 4 位小数；`measured_fps`、`measured_fps_analyze`、`meets_1fps` 全用同一个已取整值计算，消除字段互相矛盾/flaky | `::test_measured_fps_matches_displayed_wall_s`；`test_video_analyzer_r876.py::test_analyze_video_meta_has_measured_fps` |
| VID-12 | fixed | `grab_frames` 以 `open_started+max_seconds` 为硬 deadline；每次 `capture.read()` 用 `_with_deadline(remaining, on_timeout=release)` 包裹，超时立刻跳出 | `::test_grab_frames_max_seconds_is_a_hard_deadline` |
| VID-13 | fixed | 同 R896-S4-13（build_timeline 时间差断开） | `::test_timeline_splits_on_timestamp_gap` |
| VID-14 | fixed | 同 R896-S4-12（pending_review 卡片/摘要） | `::test_pdf_pending_review_uses_pending_review_queue_count` |
| VID-15 | fixed | 同 R896-S4-14（bbox normalized 显式） | `::test_pdf_pixel_bbox_001_is_not_treated_as_normalized` |
| VID-16 | fixed | 同 R896-S4-15（图片限 root/report_dir） | `::test_pdf_rejects_image_outside_project_root` |
| VID-17 | fixed | 同 R896-S4-16（唯一临时文件+os.replace，盖章名唯一） | `::test_pdf_failed_generation_keeps_old_pdf_and_unique_tmp` |
| VID-18 | fixed | `sample_frames(out_dir=None)` 用 `tempfile.mkdtemp` 每次独立目录；`_default_out_dir` 改纳秒+urandom；显式 out_dir 才 cleanup | `::test_default_frames_dir_is_unique_per_run`、`::test_stream_default_out_dir_is_unique_within_same_second` |
| VID-19 | fixed | `probe/pull_once` 的畸形 URL/非正 timeout/策略拒绝统一结构化失败（`ok=False`, `error_code=invalid_argument|blocked`, 已脱敏）；CLI 用 error_code 保留 BAD_ARGS；server snapshot 不再因 ValueError 500 | `::test_probe_and_pull_once_malformed_url_do_not_raise`；`test_stream_ingest_r876.py::test_cli_bad_url_paths_and_build_host_are_redacted`；旧 `test_malformed_url_errors_redacted_in_grab_and_pull` 已按新契约更新 |
| S4-11（追加） | **fixed**（analyzer + server） | `grab_frames(..., cancel_event=None)`：open/read 用 `_with_deadline(... external_cancel_event=event)` 每 0.1s 检查；cancel 时 release capture、抛 `StreamCancelledError`，不返回部分帧。server4 已接 `_R892_STREAM_CANCELS[job_id]=threading.Event()`、`grab_frames(..., cancel_event=event)`、stop `event.set()`、捕 `StreamCancelledError` → `stopped/phase=done/error=已取消采集`；本线复核 server.py:5053/6604/6690/6743 | `tests/test_stream_cancel_s411_r896.py` 4 条；`tests/test_p2_stream_stop_server_r896.py` 1 passed（停前 running→stop<0.8s→stopped） |

## 2. 主要代码位置（当前快照）

- `src/report_pdf_r875.py:380` `resolve_report_image`；`:436` `_path_within`；`:509` `_box_to_percent`；`:841-845/983-987` 截断披露；`:1136` `_stamp_page_numbers`；`:1188` `generate_pdf`；`:1219` 唯一临时 PDF。
- `src/video_analyzer_r876.py:67` `VideoAnalysisCancelled`；`:125` `sample_frames`（含 cancel/deadline）；`:180` `mkdtemp`；`:244` 无 FPS/PTS 明确报错；`:525-546` `build_timeline` 时间差；`:650` analyze_video fps 校验；`:737-766` wall_s 4 位与统一 measured_fps；`:612` `analyze_video`（cancel_event/total_timeout_s）。
- `src/stream_ingest_r876.py:214` `StreamCancelledError`；`:916-957` `_with_deadline`（含 external_cancel_event）；`:1075` `_probe_failed_result`；`:1286` ffprobe ok 文案；`:1317` `_default_out_dir`；`:1336` `grab_frames(cancel_event=...)`；`:1455` `deadline_at`；`:1480` mkdir 注释；`:1490-1530` read deadline/cancel。
- `src/video_tracking.py` 已在前一轮改为外层 try/finally（hash 43CAC7D9896A，本轮未再改）。
- `scripts/stream_probe_r876.py` 的 `command_probe/command_pull` 用 `error_code == "invalid_argument"` 返回 `EXIT_BAD_ARGS`（保持 CLI 契约）。

## 3. VID-07（fixed）与 S4-11（追加，fixed）

### 3.1 VID-07：analyzer + server 已闭环（fixed）

- **analyzer 侧（p2-handoff-vid07）**：
  - `src/video_analyzer_r876.py::VideoAnalysisCancelled`（RuntimeError，`.reason` = `cancel_event` / `timeout`）。
  - `sample_frames(..., cancel_event=None, deadline=None)`：校验后、probe 后、seek/顺序读循环每轮、写帧循环每轮检查；触发即抛，不返回半成品。
  - `analyze_video(..., cancel_event=None, total_timeout_s=None)`：`total_timeout_s`（含采样）转成 `time.monotonic()` deadline；取消时 `future.cancel()` 未开始任务并 `pool.shutdown(wait=False, cancel_futures=True)`；不等待 in-flight 模型调用，不构造/返回部分 `meta`/`timeline`，不写结果文件。
  - 回归：`tests/test_vid07_cancel_r896.py` **4 passed in 0.92s**。
- **server 侧已接（audit-server-4 完成广播）**：`app/server.py:6176` 起创建 `_R892_VIDEO_CANCELS[job_id] = threading.Event()`；`:6235-6239` `analyze_video(..., cancel_event=event, total_timeout_s=900)`；`:6260-6276` 捕获 `VideoAnalysisCancelled` 置 `stopped`/`error`；`:6311-6326` `/api/video/jobs/<id>/stop` 置 event。本线只读复核该接线，未改 server。
  - 验证：server4 `tests/test_p2_server4_r896.py` 单跑 **25 passed in 4.61s**。
- `p2_status_audit-video.json` VID-07：`status=fixed`、`substatus=fixed_analyzer_and_server`。

### 3.2 S4-11（追加，fixed）：stream grab_frames 取消——analyzer + server 已闭环

- **stream_ingest 已修（本轮 p2-handoff-s4-11）**：
  - 新增 `StreamCancelledError(StreamIngestError)`，加入 `__all__`。
  - `grab_frames(..., cancel_event=None)`：校验后、网络策略后、open 前后、read 前后、写盘前、finally 后各检查；open/read 调 `_with_deadline(..., external_cancel_event=cancel_event)`，最多 0.1s 轮询一次外部 event；触发时置内部 cancel、调用 `release_pending_open()` / `abort_read()`（`capture.release()`），再抛 `StreamCancelledError`；**不返回已抓到的部分帧**（明确异常，调用方不能把它当正常半分结果）。
  - `_with_deadline` 新增可选 `external_cancel_event`（默认 None，probe 等旧调用行为不变）。
  - 测试：`tests/test_stream_cancel_s411_r896.py` 4 条：阻塞 read 时取消（<1.5s 且 release）、阻塞 open 时取消（快返回，迟到 capture 会 release）、启动前取消不做 IO、已读 1 帧后取消抛错不返回半成品；**4 passed in 1.05s**。
- **server 侧已接（audit-server-4 p2-handoff-s4-11-server；本线只读复核，未改 app/server.py）**：
  - `app/server.py:5053` `_R892_STREAM_CANCELS: Dict[str, threading.Event]`；`:6604` `api_stream_start` 为每个 job 建 `threading.Event()` 存独立 dict（不入 public payload）；`:5113` 清理。
  - `_runner` 调 `grab_frames(..., cancel_event=event)`；捕 `StreamCancelledError` → `status=stopped`、`phase=done`、`error=已取消采集`，不返回部分帧、不伪装 done。
  - stop 路由置 `event.set()` 后立即返回 `stopping:true`。
  - 验收：`tests/test_p2_stream_stop_server_r896.py` **1 passed in 0.30s**（monkeypatch 阻塞 grab_frames；停前 running → stop <0.8s → stopped）；红基线：临时把 stream cancel_event 改 None → 1 failed（seen.cancel_event 为 None）。
  - 残余（非本 handoff）：analysing 阶段单帧模型调用仍不可中断，沿用 `stop_requested` 在帧间检查（server 设计限制）。
- 现状：`p2_status_audit-video.json` `S4-11` = `status=fixed`、`substatus=fixed_analyzer_and_server`、`analyzer_done=true`、`server_done=true`；24 条合计 **fixed 21 / already_fixed 3 / wontfix 0 / handoff 0**。

## 4. 本轮新增/修改的测试与产物

- 新增：`tests/test_p2_video_r896.py`（15 条，覆盖 S4-12..16、VID-03/05/08/09/10/11/12/18/19）
- 追加：`tests/test_vid07_cancel_r896.py`（4 条，VID-07 analyzer cancel/总超时）、`tests/test_stream_cancel_s411_r896.py`（4 条，S4-11 stream cancel_event）；server4 的 `tests/test_p2_stream_stop_server_r896.py`（1 条）
- 前一轮新增仍保留：`tests/test_stream_ingest_r896_security.py`（10）、`tests/test_video_tracking_r896_leak.py`（2）
- 更新旧测试契约：`tests/test_stream_ingest_r876.py::test_malformed_url_errors_redacted_in_grab_and_pull`（pull_once 不再抛 ValueError，改断言结构化 `error_code` + 脱敏）；`tests/test_stream_ingest_r876.py::test_mask_url...` 已是前一版的无冒号 userinfo 打码预期。
- 产物：`reports/fusion/qa/p2_status_audit-video.json`、`reports/fusion/qa/P2_FIX_audit-video_r896.md`、`reports/fusion/qa/p2_tests_audit-video.txt`。
- 未提交、未重启、未改 server/ui；未打印任何 key。
