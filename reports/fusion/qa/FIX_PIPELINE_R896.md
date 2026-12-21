# FIX_PIPELINE_R896 — PIPE-02 / PIPE-04 / PIPE-05 / PIPE-06 修复

- 执行：`audit-pipeline`（只改本任务允许的 4 个 src 文件 + 新回归测试）
- 时间：2026-12-21 22:40 +08:00；未 commit、未重启、未删数据、未打印 key
- 范围：`src/pipeline.py`、`src/mainpath_wiring_r884.py`、`src/mainpath_orchestrator_r788.py`、`src/risk_judge_mainpath.py`、`tests/test_pipeline_fixes_r896.py`
- 明确未改：**PIPE-01**（按 lead：r895 上传独立 scope 是明确要求，不改回共享 default）；**PIPE-03**（同 LLM-01，由 audit-llm 修）；未碰 `main.py` / `llm.py` / `dispatcher_llm_r884.py` / `job_runtime_r882.py` / `streaming.py` / `server.py` / `ui` / 配置。
- 产物：本文件 + `reports/fusion/qa/fix_pipeline_r896_pytest.txt`（最终回归原始输出）+ `tests/test_pipeline_fixes_r896.py`

## 0. 结果

| 项 | 修前（只加测试） | 修后 |
|---|---:|---:|
| 新回归 `tests/test_pipeline_fixes_r896.py` | **17 failed / 4 passed** | **22 passed** in 0.27s |
| 相关回归（15 文件，见 §4） | — | **274 passed in 18.62s**（exit 0） |

新回归 22 条 = PIPE-04 3 条 + PIPE-05 3 条 + PIPE-06 13 条 + PIPE-02 3 条（含 stub 补全/coverage 清理 1 条）。

## 1. PIPE-04 — `_temporal_fuse` 的「多数」边界（1/2 被当持续）

**改法**（`src/pipeline.py:805-808,833-835`）：
- 瞬态分支条件 `unique_seen <= 1 and unique_total >= 3` → **`unique_seen * 2 <= unique_total`**（出现在一半及以下的**不同**画面，按瞬时/弱证据降级）。
- 持续加成条件 `item.persistence >= 0.5` → **`unique_seen * 2 > unique_total`**（严格多数 >1/2 才 +0.05）。
- 1/2 现在走瞬态：置信度 ×0.7、confirmed→uncertain、needs_human_review=True、写 `temporal_fusion:transient`；2/2 仍 +0.05；2/4 不再加成。

**测试**（`test_pipeline_fixes_r896.py`）：
- `test_temporal_fuse_two_scenes_one_hit_is_transient_not_persistent`（修前挂：0.8→0.85 + 「多数帧」）
- `test_temporal_fuse_two_scenes_both_hits_still_boost`
- `test_temporal_fuse_exact_half_is_not_majority`

## 2. PIPE-05 — 防抖 streak 跨 risk_type 拼凑；告警只记当帧类型

**改法**：
- `src/mainpath_wiring_r884.py:618-645`（AlertDebouncer.observe）：
  - 状态新增 `streak_risk_types`（本轮 streak 贡献过的类型并集）；
  - AUTO 帧的 `current_types` 与本轮 `prev_types` **互不相交** → streak 从 1 重新开始（新风险序列）；有交集或无类型旧调用 → 延续并 union；
  - 非 AUTO → streak=0 且清空并集；`content_hash` 同帧去重 / `independent=False` 路径原样不动。
  - 告警记录 `risk_types` 改为 **`streak_types` 并集**（不再只当帧）；返回值带 `risk_types`。
- `src/mainpath_orchestrator_r788.py:206-230,260`：同构修复。`_emit` 跟踪 `streak_risk_types`，不相交重置为 1，`alert_candidate.risk_types`/trace 用本轮并集；`evidence_reused and route==AUTO` 原规则（不涨不 reset）保留。
- 空 `risk_types`（旧测试只传 hash/clock 的调用）按通配保留原行为；`report_api` 无变化。

**测试**：
- `test_alert_debouncer_disjoint_risk_types_do_not_make_streak`（修前：第 2 帧 streak=2 误触发）
- `test_alert_debouncer_overlapping_risk_types_union_is_recorded`（A → A+B 触发，record 为并集）
- `test_orchestrator_disjoint_risk_types_do_not_make_streak`

## 3. PIPE-06 — judge 对 `auto_decision_allowed` fail-open

**改法**（`src/risk_judge_mainpath.py`）：
- 新增 `_auto_allowed(row)`（51-60）：缺省键 → 沿用旧默认 True；键存在时必须 **`is True`** 才允许（`False / 0 / None / "" / "false"` 全部视为不允许）。
- `_claims` 的 `auto`（104）与 `judge_risks` 的 `requested_auto`（216）都改用它。
- `add()`（189-203）统一兜底：任何分支（visible spill、packaging_damage 的 `_DAMAGE`/empty/specific_text、reagent storage label missing）产出 `auto_candidate` 时，只要 `requested_auto` 否 → 降为 `human_review` 并记 `auto_decision_not_allowed`。不再逐分支遗漏。
- 顶层 `decision` 因此变 human_review；wiring 第二道 strict gate 仍保留。

**测试**（13 条）：
- spill × `auto_decision_allowed` 5 个坏值（False/0/None/""/"false"）→ non-auto（修前 5 fail）
- packaging_damage(broken) × 5 坏值 → non-auto（修前 5 fail）
- reagent_storage_label_missing + False → human（修前 fail）
- `True` 仍 auto；缺省键仍按旧默认 auto（2 passed 起保护作用）

## 4. PIPE-02 — CLI/直接 pipeline 绕过 r884 失败兜底

**改法**（`src/pipeline.py:212-226,906-937`）：
- `analyze()` 在收集 `analysis_errors` 后（非 mock）把失败兜底**下沉到 pipeline**：从 `mainpath_wiring_r884.build_analysis_failed_finding()` 构造并 append 一条 `RiskFinding`（`risk_type="analysis_failed"`、severity=high、status=uncertain、needs_human_review=True、human_review_reason="analysis_failed"，evidence 带具体错误）。CLI `main.py analyze` 与会直接构造 `Pipeline` 的其他入口现在也会得到 `风险条目 1 / 高风险 1 / 需人工优先复核 1`。
- `_render_markdown`：
  - 有 `analysis_errors` 时在「结论概览」加粗 warning「本次分析失败（未完成）…不能当作未发现风险」；
  - 增加 `## 分析失败 / 分析错误` 段落列出每条错误；
  - `not effective` 且失败时写「本次分析失败，未形成有效风险结论」，**不再**写「未识别到明确风险」。
- `src/mainpath_wiring_r884.py:860-893`：server 的 `apply_coverage_to_findings()` 在 `wire_analysis` 之前跑，会把 pipeline 的精简 stub 当 unknown risk_type 记进 coverage_gap。wire 遇到这种「有 risk_type=analysis_failed 但无 analysis_failed 布尔」的 stub 时，用权威 `build_analysis_failed_finding(errors, routing=routing)` 补全（analysis_failed/source/error_kind/coverage_status=analysis_failed/coverage_gap=False…），并同步撤掉 payload/summary 里这条 analysis_failed 的过期 `coverage_gap_count`/`coverage_gap_findings` 记录。已用真实不可达端点的 Flask 客户端探测：修后 finding 全字段齐全，`coverage_gap_count=0 / coverage_gap_flagged=false / coverage_gap_findings=[]`，decision=human_review_required，pending_review=1。
- 未改 `src/main.py`（不在允许范围）：CLI 仍不写事件库、不跑判官三态/告警（CLI 原本就没有这些），但失败现已落成报告 finding 并在摘要/ MD 明确提示。若后续要让 CLI 也跑完整三态，仍应把 server 的 wire 后处理下沉为共享函数（超本次范围）。

**测试**：
- `test_render_markdown_surfaces_analysis_errors_instead_of_no_risk`（修前挂）
- `test_pipeline_analyze_appends_analysis_failed_for_bare_cli_path`（fake 模式改 api + monkeypatch `_analyze_frame` 返回带 `HTTP 429` 的 trace；修前 0 条 analysis_failed）
- `test_wire_analysis_enriches_pipeline_stub_and_clears_coverage_gap`

## 5. 回归覆盖（最终原始输出在 `fix_pipeline_r896_pytest.txt`）

命令（cwd=项目根）：
```
.venv\Scripts\python.exe -m pytest tests/test_pipeline_fixes_r896.py tests/test_debounce_r895.py tests/test_wiring_mainpath_r884.py tests/test_orchestrator_cacheguard_r895.py tests/test_mainpath_orchestrator_r788.py tests/test_safety_agent.py tests/test_post_arbitration_audit.py tests/test_risk_rules_integration.py tests/test_lab_items.py tests/test_lab_memory.py tests/test_sensor_fusion_integration.py tests/test_report_pdf_r875.py tests/test_risk_forecast_integration.py tests/test_reproducibility.py tests/test_speed_pipeline.py -q
```
结果：**274 passed in 18.62s**。
- 修复前新测先跑：**17 failed, 4 passed in 0.67s**。
- 另外的 Flask 真实不可达端点只读探针（`D:\XHHinfo\tmp\audit_pipeline\probe_server_cov.py`）：finding 的 `analysis_failed=True/source=analysis_error/coverage_status=analysis_failed/coverage_gap=False`，`coverage_gap_count=0`，`summary.pending_review=1`。
- 未跑全量 pytest；未联网/未调真实模型/未重启服务。

## 6. 改后行号 / 文件哈希（sha256 前 16 位）

| 文件 | 行数 | sha256 前缀 | 本次改动 |
|---|---:|---|---|
| `src/pipeline.py` | 1249 | `6ED1E43D0DF87823` | PIPE-02 兜底 finding + MD；PIPE-04 两条边界 |
| `src/mainpath_wiring_r884.py` | 1091 | `93CE1F13D14BFE9D` | PIPE-05 streak 并集；PIPE-02 stub 补全 + coverage 清理 |
| `src/mainpath_orchestrator_r788.py` | 410 | `DF22B4097380395B` | PIPE-05 同构修 |
| `src/risk_judge_mainpath.py` | 307 | `25D055DD5F7FCE48` | PIPE-06 严格 auto 判定 + add 兜底 |
| `tests/test_pipeline_fixes_r896.py` | 281 | `DBB56E0998FF3F33` | 新增 22 条回归 |

（`pipeline.py` 原本已有 audit-llm 的 r884 dispatch 行，`orchestrator` 原本已有 r895 `evidence_reused` 行；本次 diff 只新增上面的修复 hunks，没有回退他人的改动。）

## 7. 未做 / 留给后续

- **PIPE-01 未改**（按 lead 指示）：r895 上传独立 scope 不改回共享 `default`。后续只能由前端/流式调用方提供稳定 `camera_id`（持续监看会话）后才有多帧告警候选；现状已在原审计报告说明。
- **PIPE-03** 未改：与 audit-llm LLM-01 同根因（routing/usage 全量累计），交 audit-llm。
- 原审计的 P2 PIPE-07（inventory_block 池缓存陈旧）、PIPE-08（record_only 重开人审回流）、PIPE-09（decision_counts 双计）及其它旧账不在本次修复清单，未改。
- 无新 SECURITY；未改任何配置/密钥/数据。

## 8. 补验（p1-pipe01-verify）：PIPE-01 主链 camera_id 集成

- 原残余「只在 UI 加可选 camera_id，真实摄像头会话未验」已补 **Flask /api/analyze → wire_analysis → AlertDebouncer** 集成验收：新增 `tests/test_p1_pipe01_camera_integration_r896.py` 3 条（`create_app` + `test_client` 真 multipart；fake pipeline payload 固定为规则 auto；server form 解析、`camera_id` 校验/派生、真实 `wire_analysis`/judge/防抖状态、`/api/alerts` 全为真实代码）。
- 结果：同 camera_id 两张不同帧第 2 帧 `consecutive_auto_frames=2`、`alert_triggered=True`、`/api/alerts count=1`、`alerts.jsonl` 1 条 shadow；不带 camera_id 仍 `upload:` 独立 scope/各 streak1/count0；不同 camera 互不串（A 第2帧触发时 B 仍 streak1）。
- **无 src 缺陷需修**：本轮未改 src / server（只读核查）。红基线=旧默认不传 camera_id 的 2 帧各 streak1、count0（旧语义被保留并断言）；绿=现路径显式 camera_id 第 2 帧触发。未做真实浏览器 + 真 RTSP/VLM E2E（边界见下）。
- 验证：新文件 3 passed in 0.71s；14 文件回归 **428 passed in 16.83s**（未设 PYTHONIOENCODING）；原文 `p1_pipe01_verify_pytest.txt`；完整报告 `FIX_PIPE01_VERIFY_r896.md`。
