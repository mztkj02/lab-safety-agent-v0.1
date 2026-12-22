# R3 逐行复审 · 修复结算（2026-12-22）

基线：`31b872a`（R2 修复完成）。R3 复审报告在 `reports/fusion/qa/reaudit3/`（6 个分区，
均为独立逐行复审，带探针与 .out.txt）。

## 1. 覆盖

| 分区 | 文件 | 行数 | 报告 |
|---|---|---:|---|
| src-llm | llm.py / dispatcher_llm_r884.py / model_dispatcher_r880.py / model_roles.py | 5983 | reaudit3_src-llm.md |
| src-fusion | twin / stream_ingest_r876 / tracking / sensor_fusion / bbox_fusion / video_analyzer_r876 | 7134 | reaudit3_src-fusion.md |
| src-reporting | report_pdf_r875 / prompt_templates / tools / toolkit / main / runtime / evaluate | 5049 | reaudit3_src-reporting.md |
| src-facts | facts_v2_guard / facts_v2_rule_adapter / active_evidence / active_evidence_rule_evaluator / fact_candidate_gateway / crop_ocr_reentry / focused_review / second_opinion_facts_bridge | 3569 | reaudit3_src-facts.md |
| src-feedback | feedback_tuning_r891 / self_evolution / evolution_v2 / continuous_learning / human_triage / selective_escalation | 5361 | reaudit3_src-feedback.md |
| src-experience | experience_dataset / experience_eval / experience_ablation | 2149 | reaudit3_src-experience.md |

合计 29245 行逐行读完。R3 补上了 R2 因限流缺的 src-llm / src-fusion / src-reporting 三个分区。

## 2. R3 新增发现：48 条（P0 0 / P1 0 / P2 25 / P3 23）

## 3. R3 已修（P2 全部 + 1 条 P3）

| 提交 | 范围 | 修复 |
|---|---|---|
| `66da1d0` | experience | with_exp 与 ablation full 统一用 `prompt_block_full`；cp936 stdout 不再 UnicodeEncodeError；整模型/整切法失败写进 Markdown；prompt_chars 用 full |
| `4acb950` | facts | guard `_flags_of(row,{})` KeyError→defaultdict；超大 int conf/bbox OverflowError→invalid；list cls 重复/坏行记 violation 并 human；gateway 已知 rt 缺 cell→human_review(class_check_missing)；adapter 对 guard needs_human_review 的 patch 不升级（outcome=guard_needs_human_review）；_stub 超大 conf OverflowError |
| `0cb5d51` | feedback | cases 里 withdrawn 的 case 不再载入；ledger withdraw 镜像撤销手工 feedback 镜像；withdraw_feedback_draft 先 strict 读 cases 再写版本（不再半撤回）；selective_escalation D 的 low_confidence 仅 confirmed（E 加 any_low_confidence）；run_tuning 注入隔离同时作用于 stats/exemplars/prompt_with_exemplars；lab_memory 显式改 hazard_class 时重映射 risk_types（R2F-04 回归） |
| `a73d79d` | reporting | runtime `_checkout` 每轮重算 LLM 配置摘要 key（等锁期间配置变更不再命中错配置实例）；prompt_templates provider/model/notes 校验放进容错 try（坏条目只跳过自己） |
| `4d37304` | fusion | `_SupervisionByteTrack.reset()` 转发内层 ByteTrackTracker.reset()；数值超限温度(medium)进同一告警去重状态机；`_SCHEME_USERINFO_RE` secret 允许 `? #`（畸形 URL 密码不再明文）；add_user_model 更新改合并（未传参数保留旧值，kind/api_key_env 等不丢） |
| `0ad8fcf` | llm | llm._post 400 降级不消耗 attempt（_tune_client max_attempts=1 也能降级重试）；`is_insecure_remote_http`：validate_llm_settings、server.validate_llm_base_url、model_roles._base_url_field、build_backends_from_registry kind=api 全部拒绝远程 http；local_first+cheap 排序 tier 优先（auto+cheap 语义不变） |

回归测试：`tests/test_r3_facts_p2_fixes.py`、`tests/test_r3_feedback_p2_fixes.py`、
`tests/test_r3_fusion_p2_fixes.py`、`tests/test_r3_llm_p2_fixes.py`（以及各分区原有测试）。
探针：reaudit3/probes/repro_r3_*.py。

## 4. R3 剩余 P3（未修，记录）

- experience：EXP-04 avg_seconds 只对 ok 行求均值；EXP-05 check_no_leakage JSON 子串误报；EXP-06 risk_type 空白串判 ok；EXP-07 --limit 不写 meta。
- facts：FACT-06 usage.total_tokens=0 退掉预扣；FACT-07 表外 label / 非 str flags 静默；FACT-08 已修。
- feedback：FB-07 evolution_v2 gate macro 只算 7 类；FB-08 paired_gate n_boot=0 IndexError；FB-09 continuous_learning 并发写丢记录；FB-10 HRA 文本 ORDER BY 时间混格式。
- llm：LLM-05 _capture_client_usage 递归包装 997 层 RecursionError；LLM-06 total_tokens-only usage 被丢；LLM-07 llm_config 顶层非对象 AttributeError；LLM-08 _is_intranet_host 不认 ::1/0.0.0.0/localhost.；LLM-09 _pick_image 回退错帧；LLM-10 override_env="false" 当 True。
- fusion：FUS-03 gas_monitoring_expected 只扫 visual 区域。
- reporting：REP-03 main.py evaluate 重名覆盖；REP-04 max_frames>frame_count 重复帧；REP-05 report_pdf roots 重复扫描；REP-06 无 summary 回退含 rejected；REP-07 toolkit search_cases note=None TypeError。

## 5. 下一步

R4：对 R3 修复做独立复审（diff 逐行 + 探针重跑 + 新发现），直到连续两轮零新增。
