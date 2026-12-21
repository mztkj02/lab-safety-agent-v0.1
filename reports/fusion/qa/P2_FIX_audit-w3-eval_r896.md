# P2_FIX_audit-w3-eval_r896 — audit-w3-eval 的 18 条 P2 清零

- 负责人：`audit-w3-eval`；时间：2026-12-22 02:00 +08:00（Asia/Shanghai）
- 唯一写者范围：`src/toolkit.py`、`src/lab_yolo.py`、`src/calibration.py`、`src/external_agreement.py`、`src/model_zoo.py`、`src/evaluate.py`、`src/abstention_confidence_gate.py` + tests（另改：新测试 + 两个既有测试的明确旧契约断言）
- 未改 app/server/ui；未改 tools.py、llm.py、main.py 等其它 owner；未 commit/未重启/未联网调模型/未打印 key；未删数据。
- 18 条逐条状态：**fixed 15 / already_fixed 2 / wontfix 1 / handoff 0**。状态结构化文件：`p2_status_audit-w3-eval.json`（数组，18 项，一项不漏）。
- 原始测试输出：`p2_tests_audit-w3-eval.txt`（**575 passed, 3 warnings in 12.34s**）。

## 一、先红后绿

1. 新增 `tests/test_fix_w3_eval_p2_r896.py`（23 个测试实例，覆盖 11..28 全部 18 条）。
2. **修前红跑**：`21 failed, 2 passed, 1 warning in 0.56s`。2 个通过正是 already_fixed 的 W3-EV-24/26；其余 16 条均有失败证据（11..23、25、27、28 的测试先红）。
3. 修复后同文件：`23 passed, 1 warning in 0.38s`。随后几处测试夹具问题（fake OCR 未 mock、fake tensor 缺 tolist、fake LLM 的 predict 关键字签名）修正后复跑 23 passed；源码未据此放宽任何产品断言。
4. 相关回归：见 §三，最终 **575 passed**（原始输出已覆写为本轮最终一次）。

## 二、18 条逐条处置

| ID | 状态 | 修复 / 理由（摘要） | 回归测试 |
|---|---|---|---|
| W3-EV-11 | **fixed** | main 的逐模型分布改为只遍历 complete-case ids（preds[model][mode][key]），所有行合计 = n_images；不再用该模型/条件下全部成功预测。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_11_distributions_use_only_complete_case_ids` |
| W3-EV-12 | **fixed** | evaluate.main 在 load_labels 前校验 --names：数量必须等于 --reports、非空、唯一；未给 --names 时不同目录的 basename 重复也会 parser.error，不再让 out-json 覆盖同名键。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_12_evaluate_rejects_duplicate_or_count_mismatched_names ; ...::test_w3_ev_12_evaluate_rejects_duplicate_default_basenames` |
| W3-EV-13 | **fixed** | execute_all 对 reason 为空/纯空白的申请不再执行 handler：用 _finish(ToolResult(ok=False, summary='缺少 reason')) 记入 calls 与 observations，保留 reason_missing=True；与 TOOL_MANIFEST:49-50 契约一致。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_13_missing_reason_is_invalid_and_not_executed` |
| W3-EV-14 | **fixed** | _read_text 每次解析并检查 min_score∈[0,1]，首次建引擎用该值，且每次 read(rgb, min_score=min_score) 都传本次请求阈值；非法/越界值返回 ok=False ToolResult。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_14_read_text_passes_min_score_on_every_call` |
| W3-EV-15 | **fixed** | toolkit._crop_region 捕获 ImageCropper.crop 的 OSError 后走 _crop_rgb_jpeg_fallback：RGBA 以白底合成 RGB、其它非 RGB 转 RGB 再存 JPEG，输出路径口径同 cropper；旧根因 tools.py:285 也已由 audit-w3-bridge 加 .convert('RGB')。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_15_crop_rgba_png_end_to_end` |
| W3-EV-16 | **fixed** | _default_yolo_weights(project_root=None) 改为返回 project_root/'models'/'yolo26m.pt'（默认从 __file__ 推项目根）；调用点传 self.project_root，不再硬编码 D:\XHHinfo\relate-sandbox。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_16_default_yolo_weights_are_project_relative` |
| W3-EV-17 | **fixed** | execute_all 遍历全部 requests；idx>=4 的申请用 _finish(ToolResult(ok=False, observation='单轮最多执行 4 个工具申请...')) 生成可回灌 observation 与 call 记录（不再静默切片）；TOOL_MANIFEST 明示单轮上限 4。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_17_execute_all_fifth_request_is_rejected_with_feedback` |
| W3-EV-18 | **fixed** | _detect_expert 读取 _load_overrides，并在通过 classes 过滤后调用 apply_override(label, overrides)；与单模型路径同一硬覆盖口径。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_18_expert_route_applies_hard_overrides ; tests/test_combined_expert_audit.py::test_hard_override_is_applied_on_expert_success_path（移除原 strict xfail）` |
| W3-EV-19 | **fixed** | _queue_review 增加实测签名去重（去 timestamp 后 json sort_keys）；写满时把当前队列轮转到 <queue>.1 再写新条目（只保一份旧文件）；单条超过 max_bytes 给明确 error；成功写入清空 review_queue_error。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_19_review_queue_rotates_and_clears_error ; ...::test_w3_ev_19_review_queue_deduplicates_same_detection` |
| W3-EV-20 | **fixed** | _load_expert 逐分支 try/except（仅剩无可用分支时 raise），记录 _expert_errors 并继续其它可用分支；detect 开头清 _error/_fallback_reason，专家失败但单模型成功时把原因放 fallback_reason、error 留空；单模型也失败才设 error。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_20_expert_router_skips_missing_branch ; ...::test_w3_ev_20_fallback_success_clears_stale_error ; tests/test_combined_expert_audit.py 相关旧断言改读 fallback_reason` |
| W3-EV-21 | **fixed** | _postprocess 中 nms=False 只跳过同标签 IoU 去重（deduped=list(above)）；generic_vessel 抑制循环在 nms 两种取值下都会执行。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_21_nms_false_still_suppresses_generic_vessel` |
| W3-EV-22 | **fixed** | Qwen3VLAdapter._import_backend 把 settings['provider'] 一并传入 OpenAICompatibleVisionLLM（有值才放 kwargs），自定义 Anthropic 兼容代理也能触发 __new__ 的协议切换。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_22_qwen_adapter_passes_provider ; tests/test_model_zoo.py::test_qwen_reuses_user_config_and_ignores_weights_override（旧 kwargs 断言同步加 provider）` |
| W3-EV-23 | **wontfix** | 6 个非 Qwen adapter 是明文骨架而非伪装可用：配置全部 enabled=false，probe() 返回 unavailable('...adapter skeleton: inference not implemented')，tests/test_model_zoo.py:244 专门断言该行为。真正接入 GroundingDINO/SAM2/RF-DETR/Anomalib/Supervision/Trackers 需要各自重依赖、权重与 API 适配，本机无 torch/ultralytics，本轮禁联网/装依赖；保留为 opt-in stub 并在 probe/manifest 明示，不把‘统一多模型’当已可用能力。 | `tests/test_model_zoo.py::test_probe_reports_unwired_skeleton_without_inference（既有守卫测试仍通过）` |
| W3-EV-24 | **already_fixed** | P1 轮已修：evaluate_calibration 用 evaluate.ABSTAIN 排除 abstain 标签并输出 abstain_label_samples/ids；_per_type_correct 与 compare_runs 同样跳过；本轮补独立回归测试。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_24_calibration_excludes_abstain_labels` |
| W3-EV-25 | **fixed** | mcnemar_test 与 paired_bootstrap 在转换/计算前检查 len(a)==len(b)，不等即 ValueError；删除 min() 静默截断。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_25_paired_stats_reject_length_mismatch（mcnemar/bootstrap 两参数化例）` |
| W3-EV-26 | **already_fixed** | P1 轮已修：calibration._load_run 改用 evaluate._iter_report_data——递归、坏 JSON 不再 except: continue、归一后重复 sample_id 抛 ValueError；本轮补坏 JSON + 重名回归。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_26_calibration_load_run_fails_loud_on_bad_json_and_duplicate_id` |
| W3-EV-27 | **fixed** | external_agreement.main 在读数据前 parser.error：--models 至少 1 个且不重复、--limit>=0、--concurrency>=1；不再让空 models/all(empty) 产出 NaN 报告或负 limit 直抛。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_27_external_cli_rejects_empty_models ; ...::test_w3_ev_27_external_cli_rejects_negative_limit` |
| W3-EV-28 | **fixed** | gate 解析 guard.violations 支持 Mapping 计数、list/tuple/set 名列表；其它真值形状记 violations_malformed。非 Mapping 的 class_check 单元写哨兵 '__invalid_class_check__'，使 Gate2 不可能误判全 checked_not_found→clean。 | `tests/test_fix_w3_eval_p2_r896.py::test_w3_ev_28_gate_treats_malformed_violations_and_class_cell_as_flagged` |

**计数核对**：fixed 15 + already_fixed 2 + wontfix 1 = 18。无 handoff。

## 三、验证命令与结果

- 新增 P2 测试（修后）：`\.\.venv\Scripts\python.exe -m pytest tests\test_fix_w3_eval_p2_r896.py -q` → **23 passed**。
- 相关回归（已写入 `p2_tests_audit-w3-eval.txt`）：选中所有显式 import/reference 这 7 个模块的 `tests/test_*.py`，排除并行 owner 正改的 `tests/test_p2_review_fixes_r896.py`，并加本轮的 `test_fix_w3_eval_r896.py`、`test_fix_w3_eval_p2_r896.py` → **575 passed, 3 warnings in 12.34s**。
- 全量 `pytest tests -q`（只作参考，本轮运行期间多个 owner 在改）：**3976 passed / 52 failed / 2 skipped / 8 warnings in 163.28s**。52 条失败分别落在 `test_p2_llm_r896.py`(18)、`test_p2_rules_r896.py`(13)、`test_p2_evidence_r896.py`(9)、`test_p2_audit_w3_shadow_r896.py`(7)、`test_runtime_p2_r896.py`(3)、`test_fix_server_r896.py`(1)、`test_job_runtime_r882.py`(1)；**没有一条是这 7 个模块或本轮两份新测试的**（检查临时输出 `D:\XHHinfo\tmp\fix_w3_eval_p2_full.txt`）。
- 未设 `PYTHONIOENCODING` 跑 pytest。用 `.venv\Scripts\python.exe -m py_compile ...` 过语法检查，`git diff --check` 过空白检查（仅有既有 CRLF 提示）。

## 四、改过的既有测试（不是放宽，是旧契约随 P2 明确更新）

1. `tests/test_model_zoo.py::test_qwen_reuses_user_config_and_ignores_weights_override`：`adapter._backend.kwargs` 现在多传 `provider`（W3-EV-22 修复所需），断言从 3 键改为 4 键。其它断言不动。
2. `tests/test_combined_expert_audit.py`：
   - `test_fallback_missing_expert_config_returns_single_model_detections` 与 `test_fallback_on_branch_inference_error_discards_partial_expert_and_uses_base`：旧断言要求回退后 `detector.error` 非空（P2-20 指出的 stale error）。改为 `detector.error == ""` 且 `detector.fallback_reason` 含“专家路由失败，已回退单模型/已回退单模型”。
   - `test_error_is_cleared_after_successful_expert_retry`：取消 `xfail(strict=True)`，并改为检查首次回退 `error==""`、`fallback_reason` 有原因；专家成功重试后 `fallback_reason==""`。
   - `test_hard_override_is_applied_on_expert_success_path`：取消 `xfail(strict=True)`（该 xfail 的理由正是 P2-18 的 bug；本轮已修，所以应正常通过）。
   - 仅在 P2-18/20 改动处更新；没有删除其它守卫断言。

## 五、关键实现位置（当前行号）

- `src/toolkit.py`: `execute_all`≈160（reason 拦截 / idx>=4 拒绝）；`_crop_rgb_jpeg_fallback`≈249；`_read_text` min_score≈317；`_default_yolo_weights`≈612。
- `src/lab_yolo.py`: `_load_expert`≈214（逐分支异常隔离、`_expert_errors`、全缺才 raise）；`_detect_expert`≈260（apply_override）；`_queue_review`≈286（去重/轮转/清 error）；`_postprocess` nms 分支≈349；`detect` 清错并设 `fallback_reason`；`fallback_reason` property≈132。
- `src/external_agreement.py`: 分布只遍历 `ids`≈538；CLI 校验≈477-486；provider 无关；`run_mode` label 校验≈149。
- `src/model_zoo.py`: `kwargs` 加 provider≈296。
- `src/evaluate.py`: `--names` 校验≈666-678。
- `src/calibration.py`: 长度校验≈151/181；`_load_run`≈212；abstain 口径≈253 起。
- `src/abstention_confidence_gate.py`: 畸形 violations/class_checks≈393-412。

## 六、残余与 handoff

1. **W3-EV-23（唯一 wontfix）**：6 个非 Qwen 适配器是经过测试/文档明示的 opt-in stub，probe 会报 `inference not implemented`，config 全关；真正实现需新增依赖/权重/API 适配并联网安装，本轮不做，且不冒充已可用。已在 `p2_status_audit-w3-eval.json` 写理由与既有守卫测试。
2. **W3-EV-15 的跨文件根因**：本轮 toolkit 侧 fallback 已让 `crop_region` 对 RGBA PNG 端到端成功（测试证据），并观察到 `src/tools.py:285` 已由 audit-w3-bridge 补 `.convert("RGB")`；工具根因归 bridge，本项不再 handoff。若回退到旧 tools.py，toolkit fallback 仍保护 `crop_region`。
3. **W3-EV-19 的界面可见性**：轮转文件是 `<queue>.1`；`src/main.py cmd_review_queue` 默认只读当前队列（该文件不属本 owner）。因此旧队列不会自动出现在 CLI 默认输出中，但不再“写满即永久停写”，且可直接读 `.1`。若需 UI 展示轮转，可交 main/UI owner。
4. **W3-EV-13/17 是行为收紧**：无 reason 的申请不再执行；第 5 个及以后申请不再被静默忽略，而是回灌拒绝 observation + calls。依赖“无 reason 也执行”的旧 demo/mock 需补 reason（本轮 575 条相关测试已全绿，未发现遗留）。
5. **外部一致性未重跑真实模型**：本轮只做代码与合成/临时目录测试；`paired_kappa_delta_ci` 与 CLI 校验的验证未联网。
6. 全量 52 failed 属于并行 owner 的仍在修改测试（见 §三），不在本轮 18 条内，未改它们。

## 七、产物

- `reports/fusion/qa/p2_status_audit-w3-eval.json`
- `reports/fusion/qa/P2_FIX_audit-w3-eval_r896.md`
- `reports/fusion/qa/p2_tests_audit-w3-eval.txt`
- 新测试：`tests/test_fix_w3_eval_p2_r896.py`（另有 P1 轮的 `tests/test_fix_w3_eval_r896.py` 仍保留）
