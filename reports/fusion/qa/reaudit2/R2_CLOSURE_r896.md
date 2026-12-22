# R2 逐行复审 · 修复结算（2026-12-22）

基线：`ca4d603`（v2.2）。R2 复审产出在 `reports/fusion/qa/reaudit2/`。
本文件记录：R2 各条发现 → 处置（fixed / wontfix / remaining）。

## 1. 复审覆盖

- server：L1–7810 四段全读（audit-server-1..4）。
- ui/index.html：四段全读（audit-ui-1..4 + ui-3 supplement + ui-2）。
- src：core / mainpath / rules / evidence / stream / eval / models / lab / aux / experience 全读。
- **缺口**：`src-llm`、`src-fusion`、`src-reporting` 的报告因模型限流未产出；
  `src-facts`、`src-feedback` 只有即时消息（P1 已记录并修）；`src-experience` 报告已补。
  这些文件在 R3 复审中优先补读。

## 2. R2 已修复（按提交）

| 提交 | 范围 | 关键修复 |
|---|---|---|
| `ab39e80` | server + src P1 | 设置测试重定向泄漏（build_opener 替换默认 handler）、CT-01 预算 wrapper 闭包晚绑定、retention preview token（一次性/偏好指纹/候选 hash/必须显式提交；删除 legacy 单预览自动绑定）、值班告警全库 SQL 聚合端点、registry 投影字段、webhook 真实送达结果、跨目标回滚计数、隐藏模型不可改、权重字段一致、非对象 JSON 400、camera_id 前置校验、snapshot 唯一输出/不泄露路径、stopped 任务淘汰、PDF single-flight；evidence_rules 跳过 simulated、active_evidence 严格布尔、judge 逐 claim 结果、judge_error fail-closed、experience `_verdict` 负 accuracy 优先、`incidents.sensor_alarm` 锁存、escalation 成功后才置 escalated、human_review_loop 锁序统一 + DB 事务与 mirror 同一临界区、feedback 四 P1（cases.json 损坏拒绝覆盖、promote 失败回滚、paired_gate 同 cohort、lab_memory 部分更新保留危害）、PT-04 模板进 combined prompt、gateway unrecognized fail-closed |
| `2398205` | ui | duty-alert-count 改读 SQL 端点；retention 预览 token + 409 重新预览 + 保存/重置偏好失效预览；prefsDirty 保护；旧 CLI「等效命令」删除并标注危险；recordsOpenCleanup 先切 tab；视频失败隐藏 waiting；retention partial 文案；pct(null)；台账截断提示；settings/inventory 迟到 GET 保护；clear-key 不吞未保存字段 + 刷新 /api/status；profile 用途 checkbox 取 DOM 现状；saveProfile 防双击；bbox 批准失败不冲掉待确认卡 |
| `f332e10` | src core | combined prompt 带模板/纠错/易混淆说明；`use_risk_rules=false` 消融生效；ppe_zoom 尊重 enabled 且不重复扫描（仍走 rule_reentry 审计）；`_temporal_fuse` 先状态后置信度；inventory_hits 不用文件名、不用 rejected 证据；瞬态 before 快照保留 needs_human_review |
| `a56d8a6` | mainpath / models | judge label_state 未知不再 suppressed；per_type abstain；forced_abstain 混 auto → human；orchestrator evidence_reused 字符串、同帧重放、`::` key 碰撞；wire auto 分支 OSError；claim unparsed → needs_human_review；gateway local_only 校验 host；add_user_model enabled 字符串；env:v1 引用保存后保持引用 |
| `d974339` | rules | `import src.risk_rules`；_link_ocr 空 OCR 不覆盖可读标签；policy gate null 占位、非法距离、NaN 余热年龄、present_ppe 字符串；extended gate `--show-policy-hash` 不再强制 candidate；_ppe_rows 重复取更完整行；_ppe_task_context chemical 计入 active_chemical |
| 本条之后 | evidence P2 | merge_observation 未传 last_decision 时保留旧值；WeCom/DingTalk 2xx 非 JSON 判失败；rollback_to alert rewind 失败顶层 ok=False |

回归测试：`tests/test_r2_server_fixes_*.py`、`tests/test_r2_src_p1_fixes.py`、
`tests/test_r2_evidence_p1_fixes.py`、`tests/test_r2_feedback_p1_fixes.py`、
`tests/test_r2_p2_fixes.py`、`tests/test_r2_rules_p2_fixes.py`、
`tests/test_r2_evidence_p2_fixes.py`。全量 pytest 在各批次后运行。

## 3. wontfix / 设计边界

- **R2F-01（facts：generic spill 液体三元组自证可 confirmed）**：现有契约测试
  `test_generic_spills_are_adjudicated_only_by_deterministic_rule` 明确要求
  A2 通用 spills 经确定性规则直接 confirmed；`active_evidence_rule_evaluator`
  是默认 off、未接 pipeline 的 shadow 原型。改它会推翻既有 6 个契约测试。
  **处置：wontfix（记录为产品决策待定）**；若未来接入生产，应先补 base 交叉印证门。

## 4. 尚未修的 R2 P2（R3 前继续）

- src-eval（5）、src-lab（8）、src-aux（5）、src-stream（5）、src-feedback P2 若干、
  src-models P3 若干、mainpath P3 若干。
- ui：R2-UI3-04（多条 pending YOLO 纠错只恢复第一条）、R2-UI4-04（fusion run_artifacts 的 MD 下载 404）。

## 5. 下一步

R3 逐行复审（先补 src-llm / src-fusion / src-reporting），直到连续两轮零新增。
