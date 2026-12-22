# R4 复审 · 修复结算（2026-12-22）

R4 是「复审 R3 修复」：3 个独立复审员对 `31b872a..1b18a50` 的 diff 逐行复审（facts/feedback/
experience、llm/fusion、eval/lab/aux 三组），并重跑 R3 探针。报告在 `reports/fusion/qa/reaudit4/`。

## R4 新增 15 条（P0 0 / P1 0 / P2 9 / P3 6）

| 组 | 发现 | 已修 | 提交 |
|---|---|---|---|
| facts/feedback/experience | R4-FF-01..03（2 P2 + 1 P3） | 3/3 | `5f249b0` |
| llm/fusion | R4-LF-01..07（3 P2 + 4 P3） | 6/7（LF-07 未修） | 见下 |
| eval/lab/aux | R4-EL-01..05（4 P2 + 1 P3） | 5/5 | `331a0b8` |

### 已修
- **R4-FF-01**：`experience_ablation.render_report` 在 `full` 失败（`{"error"}`）时 `full["metrics"]` KeyError → `if not full or full.get("error"): continue`。
- **R4-FF-02**：ledger 预扫同时认 `action="undo"`（`undone_review_id` + `withdrawn_cases[].feedback_id/review_id`），undo 级联撤回的 feedback 镜像不再计入。
- **R4-FF-03**：全部反馈命中注入时也清空 feedback；不调用模型（合成 skipped/injection_suspected ai），返回工件不含注入文本。
- **R4-LF-01**：恢复 `SAFETY_ALLOW_PRIVATE_LLM=1` 逃生门（server + llm.validate_llm_settings）。
- **R4-LF-02**：`SAFETY_LLM_BASE_URL` env 覆盖路径远程 http 拒绝：build_vision_llm + backend_from_llm_settings。
- **R4-LF-03**：add_user_model merge 保留 `tested_on_pilot15_ap50`/`status`/`excluded`；显式 `weights_paths=[]` 可清空旧路径。
- **R4-LF-04**：`_SCHEME_USERINFO_RE` secret 限 authority 内（`[^\s/@]+?`），不再误伤合法 URL 的 path/query `@`。
- **R4-LF-05**：sensor_fusion 补 `Callable` import。
- **R4-LF-06**：registry `kind=="local_endpoint"` 远程 http 也跳过。
- **R4-EL-01**：`no`/`without` 只在紧贴区域词前才算否定；被否定长别名重叠的短别名一并丢弃。
- **R4-EL-02**：CLI `_pilot_full_estimate` 传入 pilot 实测 token（in_per_image / out range / tokens_measured）。
- **R4-EL-03**：external_agreement 对 n<5 或全 normal 导致 κ/CI 非有限 → 报告标 status=degenerate_kappa，JSON 非有限值写 null（allow_nan=False），render_report 非有限 CI 不再说"不重叠"。
- **R4-EL-04**：knowledge_base.ensure_built 加 `_BUILD_LOCK` 串行化并发首次构建。
- **R4-EL-05**：risk_forecast.save 的 os.replace 在 Windows 被读者占用时重试。

### 未修（P3）
- **R4-LF-07**：四处本机 http 允许名单不一致（host.docker.internal / *.localhost / [::] 等）。

## 全量
`reports/fusion/qa/full_pytest_r4_after_fixes.txt`。

## 下一步
R5：再次独立复审（确认 R4 修复无新回归），目标是连续零新增。
