# FIX_PIPE01_VERIFY_r896 — PIPE-01 残余补验（Flask /api/analyze → wire_analysis → AlertDebouncer）

- 执行：`audit-pipeline`（p1-pipe01-verify），2026-12-22
- 范围：只新增/更新 tests + 报告；**未改 app/server.py、未改 src**（本轮未发现需要源码修复的残留 bug）
- 产物：
  - `tests/test_p1_pipe01_camera_integration_r896.py`（3 条 Flask 集成）
  - `reports/fusion/qa/p1_pipe01_verify_pytest.txt`（14 文件 428 passed 原文）
  - 本文件；`FIX_PIPELINE_R896.md` 末尾追加指针节；`FIX_UI_FINAL_r896.md` §B 末尾补验注记

## 1. 审计/前序报告原文的残余

- `code_audit_r896_pipeline.md` PIPE-01：r895 之后默认 GUI 不传 `camera_id`，每次上传 `upload:<report_id>` 新 scope，streak 恒 1、默认 required=2 永远不触发；P1。
- `FIX_UI_FINAL_r896.md` §B：UI 增加可选“监测会话 / camera_id”输入（默认空）；**明写没有真摄像头会话/跨上传链路的验收**、没有改 server。
- `FIX_PIPELINE_R896.md` §7：PIPE-01 未改（r895 独立 scope 是明确要求）；后续只能由调用方提供稳定 camera_id。
- 所以本轮的主要缺口不是 source 改动，而是**缺一条走 HTTP 主链的验收证据**。

## 2. 只读核查当前（本轮验证对象）调用链

1. `ui/index.html:4860-4895` `readCameraId()` / `appendCameraId(fd)`：只有输入非空才 `fd.append('camera_id', id)`；默认空不留字段（保持 r895 语义）。`runAnalysis()` 在 :4942 调 `appendCameraId(fd)`，随后 :4957 `api('/api/analyze', {method:'POST', body: fd})`。
2. `app/server.py:4213-4224`（只读）：`raw_camera_id = request.form.get("camera_id")`；非法（>120 或控制字符）→ 400；空 → `camera_id = mainpath_wiring.upload_debounce_camera(payload["report_id"])`；显式 → 原样。
3. `app/server.py:4237-4246`：`wire_analysis(..., camera_id=camera_id, ...)`（同一 route 调用处传入；未被 audit-prefs 本轮改掉）。
4. `src/mainpath_wiring_r884.py:1097-1113`：`scope_camera = str(camera_id or "").strip() or upload_debounce_camera(report_id)`；非 mock 且 decision=AUTO → `AlertDebouncer(...).observe(camera_id=scope_camera, content_hash=server sha256 of saved file)`；各 camera 的 streak/active id 持久化在 `alerts_r884/state.json`，触发记录写 `alerts.jsonl`（shadow_only）。
5. 因此：显式 camera_id 会按该 camera 累计；空 camera_id 由 server 变 upload scope；不同 camera 键独立。**无源码修改点**。

## 3. 新增 Flask / 主链集成测试（不是 UI 字符串）

文件 `tests/test_p1_pipe01_camera_integration_r896.py`：用 `create_app(project_root)` + `app.test_client()` 真发 multipart `POST /api/analyze`（文件字节互相不同，保证 advisory content hash 不同）；只把 `PIPELINE_POOL` 换成既有无模型假池（返回 `REAGENT_AUTO` 固定规则 payload）。**server 的 form 解析、camera 校验/派生、真实 `wire_analysis`/judge/AlertDebouncer 状态和 `/api/alerts` 全部是真实代码**；假池只是避免真模型调用。环境固定 `SAFETY_ALERT_DEBOUNCE_FRAMES=2`、`SAFETY_HUMAN_REVIEW_ENABLED=true`。

| 测试 | 输入 | 断言（实测通过） |
|---|---|---|
| `test_flask_same_camera_id_two_distinct_frames_trigger_on_second` | 两次 POST，同 `camera_id="pipe01-cam-main"`，两张不同字节 PNG | 第1帧 `alert.camera_id==cam`、`consecutive_auto_frames==1`、`alert_triggered False`；第2帧 `streak==2`、`required_frames==2`、`alert_triggered True`、`alert_active True`、`mainpath.alert_triggered_this_frame True`；`GET /api/alerts` → `count==1`、`cameras[cam].streak==2`；`alerts.jsonl` 恰 1 行且 `camera_id==cam`、`consecutive_auto_frames==2`、`shadow_only True`、`status pending_human_confirmation` |
| `test_flask_no_camera_id_keeps_per_upload_isolated_scopes` | 两次 POST 不带 camera_id | 两 scope 均以 `upload:` 开头且互不相等；各 streak=1、不触发；GET `/api/alerts` count=0、无 `default` 键（r895 语义保持） |
| `test_flask_different_camera_ids_do_not_share_streak` | A 1帧 → B 1帧 → A 第2帧 | B=1且不触发；A 第1帧=1；A 第2帧=2触发；最终 `cameras[A].streak=2`、`cameras[B].streak=1`、B 仍不 active；`count==1` |

运行：`.\.venv\Scripts\python.exe -m pytest tests/test_p1_pipe01_camera_integration_r896.py -q` → **3 passed in 0.71s**（未设 PYTHONIOENCODING）。

## 4. “红→绿”证据 / 诚实口径

- **旧默认行为（红基线）**：同一 Flask 链路不提交 camera_id（等价改造前 UI）→ 2 帧各 `streak=1`、`alert_triggered False`、`/api/alerts count=0`；`test_flask_no_camera_id_keeps_per_upload_isolated_scopes` 把这一旧语义作为必须保留的对照断言（不是“现在应失败”）。
- **现路径（绿）**：同一 camera_id 的 2 张不同帧 → 第 2 帧触发、落 1 条 shadow 候选（上表）。
- **没有伪造的源码红**：先写该集成测试时首次 3 条因测试池 helper 构造写错（把 payload 列表当 payload）而在 server 内报 `TypeError`；修好 helper 后即 3/3 绿。**修复后当前 src 无 bug，未改 src**；不能把测试夹具自己的错记成产品红→绿。真实意义上的红→绿是相对改造前无 camera_id 的旧链路所呈现的差分（上一条）。
- 补充：现有 UI Node 测试 `tests/test_ui_final_r896.py` 已覆盖 `appendCameraId(fd)`（空不 append、有值 append、localStorage、runAnalysis 调用顺序）；本轮在回归里重跑通过；未做浏览器端到端（没有真 RTSP/真实 VLM 调用）。

## 5. 回归

```
.\.venv\Scripts\python.exe -m pytest tests/test_p1_pipe01_camera_integration_r896.py tests/test_debounce_r895.py tests/test_wiring_mainpath_r884.py tests/test_ui_final_r896.py tests/test_p2_handoff_prefs13_r896.py tests/test_p2_handoff_rules09_r896.py tests/test_p2_pipeline_r896.py tests/test_pipeline_fixes_r896.py tests/test_risk_rules_integration.py tests/test_safety_agent.py tests/test_post_arbitration_audit.py tests/test_risk_rules.py tests/test_risk_registry.py tests/test_runtime.py -q
```
→ **428 passed in 16.83s**（exit 0，未设 `PYTHONIOENCODING`；原文见 `p1_pipe01_verify_pytest.txt`）。含 r895 的默认隔离、既有 wire_analysis/UI camera 控件测试、P2 回归。

## 6. 剩余边界（如实）

1. 没有真实 RTSP/摄像头；没有真浏览器操作 + 真实 VLM 的端到端。此处用 Flask test_client + fake pipeline payload 验证“HTTP form camera_id → server → wire_analysis → debouncer → API/落盘”这段真实主链。
2. `camera_id` 是客户端提供的标签（localStorage 复用，非安全 token）；同标签并发请求会被视为同一相机；标签默认空，视频端点仍不消费该字段（FIX_UI_FINAL §B 已说明）。
3. 告警仍是 shadow-only 候选（不自动确认）；通知发送还依赖 `notify_enabled`/webhook（另属 PREFS-01，不在本条）。
4. `app/server.py` 在本轮期间被其它 owner 修改；本轮只读该文件、未改；测试跑在当时的 working tree 上（2026-12-22 03:0x）。
