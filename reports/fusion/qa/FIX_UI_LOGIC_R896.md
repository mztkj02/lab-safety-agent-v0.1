# FIX_UI_LOGIC_R896 — UI P1 批量修复

- 日期：2026-12-21
- 范围：**仅 `ui/index.html` + 测试**。未改 `app/server.py`、未改 `src/*`、未连网、未打印 key。
- 修复项：UI2-01；UI3-01 / UI3-03 / UI3-04；UI4-01 / UI4-02 / UI4-03 / UI4-17 / UI4-19。
- 未做：UI4-18（r894 UX-05，根因在 `src/agents.py`，按要求不碰）；UX-01/02/03 等其它 UX P1 留给其他人；UI4-04 等未分派 P2 未动。
- 快照：修复前 `ui/index.html` 6098 行，sha256 `67B1D5D27F3E6A63B8DB3F829C3599B0AF0DA1E0D8DC06F73B1E690A3C485ED2`；修复后 6195 行，sha256 `76DE64F00E5A601B41FC7B44BDFB517ABB7FBFACDB0779250A813558990DB9C2`。
- 无 commit、未重启服务、未删数据。
- 原始 pytest 输出：`reports/fusion/qa/fix_ui_logic_r896_pytest.txt`。

## 1. 逐项改动

| ID | 级别 | 改法（最小） | 修复后位置 / 测试 |
|---|---|---|---|
| **UI2-01** | P1 | 值班台告警不再从 `state.events`（筛选/分页/前 200 条）过滤。新增 `dutyAlertEvent()` 与 `loadDutyAlertCount()`：每次 `loadEvents()` 另发一条不带筛选的 `/api/events?limit=100000`，用自己的序号 `state.dutyAlertsSeq` 只认最新响应，把结果写入 `state.dutyAlerts`；`renderDutyOverview` 在线时只读 `state.dutyAlerts`。失败保留旧值（`dutyAlertsError`），提示「告警计数可能过期（最近读取失败）」，首次失败显示 `—`/「读取失败」，不显示 0；离线仍按离线报告线索（原行为保留）。 | `ui/index.html:2346-2395`、`3297-3298`、状态 `1615`；`test_ui2_01_duty_alerts_not_from_filtered_event_array`、`test_ui2_01_global_count_survives_filter_and_error` |
| **UI3-01** | P1 | `setFile()` 三个拒绝分支（类型不支持 / 0 字节 / ≥64MB）调用 `resetFileSelection()` 后再 `showResultError()`：旧 `state.file`、预览、fileBar、样例按压态和旧报告一起清掉。之后点「运行分析」被 `!state.file` 拦住，不会再上传旧素材。 | `ui/index.html:4299-4313`；`test_ui3_01_rejected_file_clears_previous_selection` |
| **UI3-03** | P1 | 删掉 `setTimeout(...saveSettings(true), 260)`。`runConnectionTestFromGuide` 改为 `async`，先禁用 `#testSettings`，`await loadSettings()` 返回 `true` 后才 `await saveSettings(true)`；`loadSettings()` 现在成功/失败返回布尔值。读取失败就不会拿空/旧表单发测试。 | `ui/index.html:2401-2420`、`4500-4513`；`test_ui3_03_guide_test_waits_for_settings_load` |
| **UI3-04** | P1 | `updateBboxFromInputs()` 的非数字、X2≤X1/Y2≤Y1、超出原图范围三个非法分支，除了写提示外还把 `state.bbox=null` 并隐藏 `#bboxSelection`，不让旧 bbox 继续冒充新框；合法值仍走 `setBbox`。输入框保留原值便于用户改。 | `ui/index.html:3684-3700`；`test_ui3_04_invalid_bbox_input_nullifies_state` |
| **UI4-01** | P1 | `renderReport()` 增加 `failed = data.analysis_failed || data.summary?.analysis_failed`；非 mock 且 failed 时用新横幅「…分析未完成…不要当作未发现风险」，不再写「分析已完成」；`finishReport()` 的进度徽标同步改为「分析未完成」/`failed`。 | `ui/index.html:2137-2138`、`5644-5667`；`test_ui4_01_analysis_failed_never_shows_completed` |
| **UI4-02** | P1 | `renderVideoResult()` 不再把 `riskFrames`（有风险帧数）写进「需要复核」指标 `#mCalls`，改为 `—`；风险帧数仍在正文「风险帧 / 事件」里展示，语义不再错位。 | `ui/index.html` 的 `renderVideoResult` 中 `5287` 行 `$('mCalls').textContent = '—';`；`test_ui4_02_video_no_longer_uses_risk_frames_as_review_count` |
| **UI4-03** | P1 | 三条轮询的 catch 改为区分「任务不在」与「瞬时查进度失败」— 只有 **404** 才清 job/timer/恢复按钮；其余错误保留 job 句柄、保留 timer、保持开始按钮禁用，并显示「正在自动重试…」（bench 另计 `pollErrors` 并在下次成功时清提示）。stream 瞬时错误不禁用 Stop 按钮。video 的 `job.status === 'error'` 不再走 catch 的瞬时分支，改为 `videoJobFailed()` 终态处理。 | `ui/index.html:5071-5107`（bench）、`5224-5260`（video）、`5386-5410`（stream）；`test_ui4_03_poll_transient_errors_keep_job_and_retry` |
| **UI4-17**（同 r894 UX-04） | P1 | `openAnalysisRecord()` 在 `openReport → selectTab → focusResult` 之后，桌面端也 `scrollIntoView({block:'start'})` 到 `#resultSummary`（若隐藏则 `#results`），并 `focus({preventScroll:true})` 结果标题；`#resultHeadline` 加 `tabindex="-1"` 使其可被聚焦。不再只依赖 `focusResult()` 的 mobile 分支。 | `ui/index.html:1060`、`5445-5461`；`test_ui4_17_open_record_scrolls_to_summary_on_desktop` |
| **UI4-19**（同 r894 UX-06） | P1 | `renderThinking()` 的第 3 节把原始 guard 字段改名为「闸门前 guard（上游原始，仅供排查）」；当 `f.auto_decision_allowed === true && fd && fd !== 'auto_candidate'` 时，在同一行追加「不生效：最终判决为「…」」徽标；上方「最终判定」仍是最终生效判决。 | `ui/index.html:5515-5528`；`test_ui4_19_raw_guard_marked_as_overridden_by_final_decision` |

## 2. 测试（先写测试 → 修 → 回归）

新增 `tests/test_ui_logic_fixes_r896.py`：**10 条**（Python 静态断言 + Node 抽取函数 + 最小 DOM/api 桩，无 Flask/浏览器/联网依赖）。

- 修复前首跑：**10 failed**（其中 3 条是测试自身漏传 `tmp_path`，先修测试签名；其余为未修代码时的行为断言失败）。
- 修改 `ui/index.html` 后单跑：`10 passed`（最终快照复跑 `3.29s`）。
- 相关 HTML 引用测试全集（27 个文件，含新测试）：**394 passed, 2 skipped in 61.43s (0:01:01)**（exit 0）；原始输出写到 `reports/fusion/qa/fix_ui_logic_r896_pytest.txt`。最终这轮用 `--basetemp=D:\XHHinfo\tmp\pytest_ui4_final` 避开系统盘临时目录（中途 C: 临时目录曾报 `Errno 28 No space left on device` 致使一轮 setup 大面积 OSError，属环境空间问题、非测试/代码失败；换 D 盘后全通过）。日志中的 `moov atom not found` / OpenCV timeout 是既有视频单测的 stderr 警告，不是失败。
- 另跑 `node --check` 对内联 `<script>`（230,549 字符）语法检查：通过（exit 0）。
- 覆盖到的既有文件：`test_ui_wave2_r892.py`、`test_ui_click_fixes_r866.py`、`test_ux_frontdoor_r877.py`、`test_gui*.py`、`test_wiring_mainpath_r884.py`、`test_profiles_wiring_r893.py`、`test_gateway_wiring_r825.py`、`test_cleanroom_r864.py`、`test_analysis_record_security_r896.py` 等 27 个。

## 3. 明知限制 / 后续

1. **UI2-01 是前端-only 近似**：因本次禁改 server，没有 SQL `count(*)`，仍靠一次 `limit=100000` 拉回事件再过滤；若事件真超过 10 万条还会截断（比旧的 200 条好得多）。真正修法是让 server 提供不受筛选/分页影响的 `duty_alert_count`（或 `/api/events?aggregate=1`）；已在本报告和测试名里留接口预期。
2. **UI4-03 的瞬时错误按 1 秒原节奏一直重试**，直到成功或服务端回 404；没有指数退避/手动重试按钮。404 判断依赖 `api()` 会把 HTTP status 挂到 `err.status`（已对照 `api()` 1991-2011 确认）。
3. **UI4-04（并行轮询旧响应覆盖）没有动**（未在本次分派清单）。本次只消除了「一次失败就丢句柄」的问题。
4. **UI2-01 仍用前端过滤，不是服务端聚合**；原有 `queue_count` 与 `/api/events/review-queue` 算法不变。
5. 没有更改 `ui\index.html` 之外的工作代码；只有新增测试 `tests/test_ui_logic_fixes_r896.py`，以及本报告 + 原始 pytest 输出。临时文件只在 `D:\XHHinfo\tmp`。
6. 不兼容点：若既有静态测试断言旧字符串（如 `setTimeout(...), 260`、`$('mCalls').textContent = riskFrames`、旧「分析已完成」无条件）会失败；本轮 27 个相关文件全通过，未发现此类回归。

## 4. 快速验收命令

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests\test_ui_logic_fixes_r896.py -q
# -> 10 passed
```

（完整 27 文件命令和输出见 `reports/fusion/qa/fix_ui_logic_r896_pytest.txt`。）
