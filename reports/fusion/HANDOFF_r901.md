# HANDOFF r901 — 2026-12-21 21:12（第3次 DSH 崩溃后）

## 崩溃根因
会话 e30f7eec 解压后 **294MB / 98,318 行 / 1,709 轮** → 21:08 `Desktop renderer exited: oom`（之前还有 React #185）。
→ 已切新会话（旧会话保留归档，不删）。新会话**先读本文件**；如需目标自动续跑，用 create_goal 重新建。

## 现在继续（按优先级）
1. **ux reaudit 报告没写完**：`ux-reaudit-r894b` 崩溃前拍了 61 张截图 `reports/fusion/qa/ux_reaudit_r894_shots/`（20:33–20:42），报告 `UX_REAUDIT_r894.md` 缺失 → 重派：读截图写字 → 按 P0/P1 修。
2. **本地 qwen3-vl:8b 56张**：已到 **42/56**（`reports/fusion/vlm_bench_r865/local_big/bbox_preds_qwen3vl8b_56.json`）→ 续跑剩 14 张（推荐采样 temp0.7/top_p0.8/penalty1.5/seed1）；完 → AP50/TP/preds、`ollama stop qwen3-vl:8b`、更新 local_big/REPORT.md。（已知：12张 .3032、28张 .2448、34张 .2289）
3. **修告警 debounce bug**（metrics-weak r894 T4）：默认 camera 跨上传 streak 1→2 误触发；并发 8 线程同一 streak；r893 锁补丁未 apply。
4. 其余缺口：视频不进分析记录；risk71 真模型大n没跑；监控流没连真 RTSP 摄像头；告警 webhook/升级/ack 未接；feedback_tuning UI 未接；r883 D 类文档旧数字未全改。
5. **收尾**：全量 pytest → **第二次 commit**（9ad232a 之后改动：wiring/UI/多模型/评测/视频/监控流/PDF/偏好…）→ 更新 TASKLIST/README 最终状态。
6. 用户侧：**GitHub 仓库转 private**（仍 public）。

## 权威数字（对外）
- bbox：56张 GT v2 in-sample **.3984**（旧尺 .4674 只能 in-sample）、oracle **66.1%**、dense4 AP .2712、20–40px 召回 37.9%
- 风险：r785 回溯 union+zoom 漏 2/31=**6.45%**（Wilson 上限 20.7%，无独立 GT，非验收）、FP 13/40
- 吞吐：in-stream 1.000FPS（w24 90帧）；含尾 0.817；p95 14.86s、max 27.1s；视频 1.042FPS@8并发（DS latest）
- 单模型：Kimi .4044 最强（88.75s/req）；DS latest .1628/.2360；QwenOmni .3049；nemotron .2391；DS-vision .2202；qwen2.5vl .0117；glm4v bbox 0 + risk 38.7%/80% FP
- **整体 62%，NO-GO**。

## 关键文件
- 报告目录 `reports/fusion/qa/`：`UI_WAVE2_r892.md`、`WIRING_MAINPATH_r884.md`、`PROFILES_WIRING_r893.md`、`METRICS_WEAK_r894.md`、`MULTIMODEL_r888.md`、`MODEL_BENCHMARK_r878.md`、`BENCHMARK_RISK_r887.md`、`VIDEO_ANALYSIS_r876.md`、`STREAM_INGEST_r876.md`、`REPORT_PDF_r875.md`、`LAUNCHER_r885.md`、`PREFS_COST_r885.md`、`ACCURACY_ESTIMATOR_r890.md`、`FEEDBACK_TUNING_r891.md`、`AUDITFIX_r889.md`、`AUDIT_CODE_r883.md`、`AUDIT_CONSISTENCY_r883.md`、`AUDIT_SECURITY_r883.md`、`FLOW_GAP_AUDIT_r881.md`、`UX_FRONTDOOR_r877.md`、`JOB_RUNTIME_r882.md`、`DISPATCHER_r880.md`
- 任务清单 `reports/fusion/TASKLIST_r891.md`、目标 `GOALS_r879.md`、决定 `DESIGN_DECISIONS_r885.md`
- 代码：`src/`（dispatcher_llm_r884、mainpath_wiring_r884、job_runtime_r882、model_profiles_r888、model_benchmark_r878、risk_benchmark_r887、video_analyzer_r876、stream_ingest_r876、report_pdf_r875、preferences_r885、cost_tracker_r885、notifier_r885、accuracy_estimator_r890、feedback_tuning_r891、model_dispatcher_r880 …）
- 数据：`data/benchmark56/`、`data/benchmark_risk_r785/`
- 启动：`LabScope.bat`、`LabScope.exe`、桌面 `LabScope.lnk`；`start_gui.ps1`；`docs/LAUNCH_r885.md`
- 文档：`docs/MODEL_ACCESS_r873.md`、`UX_CONTENT_r875.md`、`OPS_r875.md`、`PRIVACY_r890.md`、`MULTIMODEL_r888.md`、`FEEDBACK_TUNING_r891.md`、`NOTIFY_r885.md`、`LAUNCH_r885.md`
- 派活：subagent provider=commandcode, model=deepseek/deepseek-v4.1-flash；等 UI 工作时轮询报告文件；报告写 `reports/fusion/qa/`。
