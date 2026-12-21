# DEBOUNCE_FIX_r895 — 在线告警防抖三处修复 + 回归测试

- 时间：2026-12-21 21:25 CST；执行：debounce-fix-r895。
- 结论：**3 处已修**（默认 camera 跨上传共用 / 跨实例并发丢 streak / 同帧·缓存·合并帧重复计 streak），新增 6 条回归测试；要求的 pytest **40 passed in 13.87s**。未 commit、未重启服务、未删数据。
- 改动文件（只这些）：`src/mainpath_wiring_r884.py`、`app/server.py`、`tests/test_wiring_mainpath_r884.py`、新增 `tests/test_debounce_r895.py`。报告：本文件 + `reports/fusion/qa/debounce_r895_pytest.txt`。
- 改前 `app/server.py` 已有未提交改动 **2061+/87−**（`git diff` 确认，保留原样）；改后 **2075+/87−**，净增 14 行，未覆盖原改动。`src/mainpath_wiring_r884.py` 改前 sha256 前缀 `a3a3714ca0b11051` 与 r893 报告里 mainline 快照一致。

## 1. 根因（与 r894 T4 / r891 / r893 / r834 / r835 对齐）

1. **默认 camera 跨上传共用**（r891-B）：`app/server.py` 原来 `camera_id = request.form.get("camera_id","").strip() or "default"`，且 `wire_analysis(camera_id="default")` 默认也是 `default`。单图上传不传 camera_id 时，两张无关图片共享 `default` 的 streak：upload_A → streak=1，upload_B → streak=2 → 误触告警（r891 实测 alerts 行 1，alert_id `ALERT-50d47b6fab89`）。
2. **r893 共享锁补丁没有落地**（r891-C / r893）：改前 `AlertDebouncer.__init__` 实际是 `self._lock = threading.Lock()`；而 `wire_analysis` 每次请求都 `AlertDebouncer(alerts_dir, ...)` 新建实例 → 实例锁互不排斥，`_load()→改→_save()` 对同一 `state.json` 读改写丢更新。r891 8 线程 ×12 轮 **12/12** final_streak=1、alerts=0；r893 只在副本里验证过（0/12 丢），主 line 未 apply。
3. **缓存/合并帧重复计 streak**（r834/r835）：r834 90 帧 7 次 trigger **全部**在 `neardup_coalesce` 帧；r835 14 次 trigger 中 13 次在 coalesce、1 次在 audit（前帧同结果）。同一份 VLM 结果被当「连续第 2 帧」。改前在线 `AlertDebouncer.observe` 没有任何内容哈希 / independent 概念；本次补上。

## 2. 改法

### `src/mainpath_wiring_r884.py`
- **跨实例共享锁**：新增模块级 `_DEBOUNCE_LOCKS`（key=`normcase(abspath(state.json))`）+ `_DEBOUNCE_LOCKS_GUARD`；`AlertDebouncer.__init__` 改用 `_shared_debounce_lock(self.state_path)`（与 r893 提案一致）。`snapshot()` 的 `_load()` + `recent_alerts()` 同锁内读取。
- **上传独立 scope**：新增 `upload_debounce_camera(report_id)` → `upload:<report_id>`（超 120 字符时用 sha1 前 32 位避免截断碰撞）；`wire_analysis(camera_id=None)` 未显式给 camera 时按 report_id 派生；显式 `camera_id="cam-x"` 仍共享 streak，不破坏视频/监控多帧 debounce。`mainpath.debounce_scope` 返回实际 scope 便于审计/测试。
- **同帧/非独立帧不计 streak**：`observe(..., content_hash="", independent=True)`：
  - `independent=False`（缓存命中 / neardup 合并帧）→ 不涨 streak、也不 reset，返回 `duplicate_frame=True, evidence_independent=False, counted=False`；
  - `decision==AUTO` 且 `content_hash` 与上一张已计 AUTO 帧相同且 `prev_streak>0` → 不涨 streak（不同 report_id 也识别），返回同标记；
  - 真正不同的 `content_hash` 仍正常 `streak+1`；非 AUTO 独立帧仍 reset 并清空 `last_frame_hash`；同一 `report_id` 幂等逻辑保留。
  - 状态新增 `last_frame_hash`；触发记录新增 `content_hash`；返回新增 `counted/duplicate_frame/evidence_independent/content_hash`（旧字段/默认值不变；不传 `content_hash` 的旧调用保持原行为）。
  - `wire_analysis` 新增 `content_hash` / `independent` 透传参数（AUTO 与 reset 两条路径都传）。

### `app/server.py`
- 仅在 `api_analyze` 接线处改（保留原有 2061+ 行未提交改动）：
  - 未显式给有效 `camera_id` → `mainpath_wiring.upload_debounce_camera(payload["report_id"])`（每次上传独立 scope，不写 `default`）；显式合法 `camera_id` 照旧共享→多帧仍走 debounce。
  - 落盘后对 `saved` 文件做**分块 SHA-256** 得 `_frame_content_hash`，以 `content_hash=..., independent=True` 传给 `wire_analysis`；读失败时 hash 为空串（退化为旧行为，不阻断分析）。
  - 顶部增加 `import hashlib`。

### `tests/test_wiring_mainpath_r884.py`（最小必要改动）
- `_post()` 增加可选 `file_bytes`（默认仍是原 `PNG`）。
- `test_server_analyze_routing_decision_and_two_frame_alert` 第 2 张改为**内容不同的字节**（`PNG + b"-frame-2"`，文件名 frame-2.png）：新语义下同内容第 2 张不再算独立帧，必须用真不同帧验证「同 camera 第 2 帧触发」。其余断言未动。

## 3. 新增回归测试 `tests/test_debounce_r895.py`（6 条）

1. `test_uploads_without_camera_id_use_isolated_debounce_scopes`：走真实 `create_app` + Flask test client（fake pool 返回 auto 门槛 payload），两次未带 camera_id 的上传各自 `consecutive_auto_frames==1`、`alert_triggered False`、alerts=0；`/api/alerts` 的 cameras 为两个不同 `upload:` scope，**不含 `default`**。
2. `test_wire_analysis_default_camera_is_per_upload_scope`：不传 camera_id 的 wire_analysis 按 `upload:up-1` / `upload:up-2` 隔离，streak 均 1、不触发、无 default。
3. `test_shared_lock_across_instances_8_threads`：**8 线程 × 8 轮**，每线程各自 `new AlertDebouncer(同目录)` + Barrier 同时 observe（不同 report_id / 不同 content_hash）→ 每轮 final_streak=8、alerts 行=1、`alert_triggered` 总计=1。
4. `test_repeated_same_frame_does_not_increase_streak`：同 content_hash（不同 report_id）第 2 张 streak 仍 1、不触发、`duplicate_frame=True`；换不同 hash 第 2 张独立帧→streak=2 触发；触发后同 hash 再送→streak 仍 2、不再触发、alerts 仍 1 行。
5. `test_cache_or_coalesced_frame_is_not_new_evidence`：`independent=False`（缓存/合并语义）不涨 streak、不 reset、不触发；之后真独立帧才推进到 2 并触发。
6. `test_two_distinct_auto_frames_trigger_on_second`：两张内容真正不同的 auto 帧，第 1 张仅累计、第 2 张触发且只落 1 条 shadow 候选；非 auto 重置后同 hash 可从 1 重新累计。

**定向反证（验证测试能抓住旧 bug）**：在内存里把 `_shared_debounce_lock` 临时替换为「每次返回新 Lock」（复现改前每实例锁）跑同款 8 线程探针：**4/4 轮 final_streak=1（期望 8）、alerts=0**，并出现 `PermissionError WinError 32 ... state.json.tmp`（并发写同一 tmp）。恢复共享锁后正式测试 8/8 轮通过。该探针只作测试敏感度证据，不是对旧文件的完整回放；旧行为原始记录见 r891（12/12 丢）与 r893。

## 4. 测试证据（原始输出）

```
> .\.venv\Scripts\python.exe -m pytest tests\test_wiring_mainpath_r884.py tests\test_debounce_r895.py -q
........................................                                 [100%]
40 passed in 13.87s
```
- 原始输出已写 `reports/fusion/qa/debounce_r895_pytest.txt`（UTF-8，40 passed，退出码 0）。
- 单独 `pytest tests/test_debounce_r895.py -q` → **6 passed in 1.31s**。
- 旁证（非要求）：`tests/test_prefs_cost_r885.py tests/test_ui_wave2_r892.py tests/test_profiles_wiring_r893.py -q` → **109 passed in 11.26s**。
- 未跑全量套件（按任务只跑相关 pytest）。

改后 sha256（前 16 位）：`mainpath_wiring_r884.py 08f648b2d8230f09`、`app/server.py 69e99d79af253b5b`、`test_wiring_mainpath_r884.py dcde4143f960d794`、`test_debounce_r895.py 4467cc3552cb501e`。

## 5. 未解决点 / 边界

- **离线编排器的同一计数漏洞未改**：r834/r835 的 `neardup_coalesce` 走的是离线 `MainpathOrchestrator`（`src/mainpath_orchestrator_r788.py`，另有 `ShadowRiskOrchestrator` in `src/autonomous_risk_orchestrator.py`），不在本次允许改的 3 个文件内；它们未接入新的 `independent` 语义，离线重放仍可能重复计帧。需后续单独线给 orchestrator 接 `evidence_independent`/content hash。
- **在线 `/api/analyze` 目前没有独立的结果缓存/合并层**：`independent=False` 通路由单测覆盖（`AlertDebouncer.observe` / `wire_analysis` 透传），但当前服务端上传一律 `independent=True`；未来若加缓存/合并调用方需显式传 `independent=False`。
- **锁是进程内共享**（匹配当前 Flask threaded 单进程）。多进程/多 worker 部署仍需 OS 文件锁（r893 已注明）；本次未做。
- **同内容帧去重是「与上一张已计 AUTO 帧」比较**：只有带 `content_hash` 的调用才生效（server 已始终带）；不传 hash 的旧调用行为不变。A,B,A 三张不同内容都会各自计 streak，只有连续同哈希才不涨。
- 未 commit、未重启服务、未删数据；未改 UI/无关功能。全量 pytest、真实摄像头/视频接入与 r834/r835 离线复跑不在本轮。
