# r839 flow-integration：复核队列 → 人审写回 → 反馈/自进化 → 证据账本 → 回滚/重放 端到端小跑

- 生成：2026-12-21T08:41:31+08:00；**not acceptance**；总耗时 **1439.96 ms**（读既有 v3.1∪v3.2 union 产物与 bbox；无模型/网络调用，不是 FPS）。
- 范围：**12 条复核项 / 16 帧 / 12 张真实图**（union-B 有 bbox 的全部 4 个 `yes` + 8 个 `partial`）；4 个 `yes` 各用同图 2 帧合成 track 触发防抖告警候选 `ALERT-0001..0004`，8 个 `partial` 走 `human_review_required`（`mpq-0001..0008`）。**合成复核人**（`r839-smoke-auto` / `r839-smoke-human`），**临时副本** `reviewloop_e2e_r839_work/`，全部人审操作走 Flask `test_client` 真实 API。
- 真实项目里的 `app/server.py`、`ui/index.html`、`src/*`、`configs/`、`versions/`、`rules/`、`memory/`、`dataset/` 与活库 `reports/events.sqlite3` **未改**（脚本前后 sha256 对比见 §7）。

## 0. 结论（先看）

**复核的『事件写回 + 撤销 + 重放』这一段通；『写回 → 自进化反馈 → 证据账本 → 可回滚』这一段没有通成一条链。**

| 环节 | 现状 | 证据 |
|---|---|---|
| ① union-B 入队（12 条）→ `/api/events/review-queue` | ✅ 通 | HTTP 200，count **12**（4 auto 告警候选 + 8 partial）；每条带 `review_reasons` / union 血缘 / bbox / ledger 指针 |
| ② 人审 confirm/reject/change-types 写回 EventStore | ✅ 通 | 12 次 POST 全 **HTTP 200**；`events` 12 行改写，`event_reviews` +12，`human_review_actions` +12；队列 12→**0**；重启 app 后仍可查 |
| ③ 复核统计 `/api/review-loop/feedback` | ✅ 通 | count=**12**，`by_action={"change-types": 4, "confirm": 4, "reject": 4}`，effective=**12**，undone=0 |
| ④ 复核 → 自进化反馈（cases / 规则候选） | ❌ 断 | 12 条复核后 `memory/cases.json`、`versions/`、`rules/`、`dataset/` **全未变**；`/api/events/<id>/review` 不调用 `record_feedback`/`propose_strategy_version`。只能另打 `/api/feedback`（手工 8 次）才生成 +8 case 与 `v0.14..v0.21` 草案 |
| ⑤ 反馈/复核动作进证据账本 | ❌ 断 | 复核前后 ledger 均 **16 条**、head `b3ab5b283ce2f349…` 不变；ledger 中 review_id 出现 **0** 次、event_id **0** 次；`verify_ledger.ok=True` 只覆盖 16 条帧记录 |
| ⑥ 撤销/回滚能撤回写回 | ⚠️ 只撤一半 | `/review/undo` 能复原事件、队列 12→1、feedback effective 12→11；**但**手工反馈产生的 case/草案仍在、账本不动。`ShadowEvidenceStore.rollback_to(13)` 只截 ledger，`human_review_events` 2 条状态写回**不回卷**；`/api/rollback` 对反馈草案 400；策略回滚（v0.8）不动 cases/草案 |
| ⑦ 重放可复现 | ✅ 通（事件/账本层） | 新根 round B 重放 12 条复核：ledger 逐条 sha256 与 head 均 **相同**（sha256 `e8ae03524893df1f…`，head `b3ab5b283ce2f349…`）、event_id 相同、12 条事件归一化状态相同；undo 后重提同一驳回，状态与首次通过一致（review_id 为新 uuid）。**反馈草案含时间戳/case_id，不能逐字节重放** |

**evidence hash 一致性**：账本自身一致且复核前后不变（`verify_ledger ok=True, n=16, head=…`；`verify_audit ok=True`；Shadow 重载 head 一致；回滚后重放逐条等于原 ledger）。但**复核与反馈写回不在该 hash 链内**——把事件库副本里的已复核行改成 `pending/spoofed_type`，`verify_ledger` 仍 `ok=True`（§5 tamper probe），所以“hash 一致”不能当作“反馈没被改过”的保证。

## 1. 小跑设计（12 项）

- 输入：`v312_union_predictions_r785.csv`（sha256 `41d9d35d67801d6399f19d303c34cbe4e9e072eb823e88229fbc8c26f26b0e45`）+ v3.1/v3.2 原始分片；按 r824 变体 B 回填 status（任一 yes→yes，否则 partial，否则 no）。选中样本的 union-B status 与 bbox 覆盖已在输入检查中逐项确认。
- 帧：`MainpathOrchestrator(debounce_frames=2)`；`{"auto_candidate": 8, "human_review_required": 8}`；告警 **4** 个（ALERT-0001, ALERT-0002, ALERT-0003, ALERT-0004），`alert_audit.n=4`；mock 通知 attempts=0（未发真实消息）。
- ledger：16 条，head `b3ab5b283ce2f349ba4d395b6af758cbb74a802e212545c76666bbc2860ad6be`；verify_ledger.ok=True；alert verify.ok=True。

| # | sample | union-B | 来源 | 原始类型 | 人审动作 | 复核人 | 复核后 status / risk_type | event_id | review_id |
|---|---|---|---|---|---|---|---|---|---|
| 1 | risk_022 | yes (yes/yes) | auto_candidate_alert | flammable_near_heat | **confirm** | r839-smoke-auto | confirmed / flammable_near_heat | `evt_582c10c0b6445a99bbb22781` | `rev_5b145a613a784418a66fd314` |
| 2 | commons_177 | yes (yes/yes) | auto_candidate_alert | flammable_near_heat | **reject** | r839-smoke-auto | rejected / flammable_near_heat | `evt_397a571f3bbb5e838fad6972` | `rev_35a35eb453614421a676ed88` |
| 3 | epa_big_piney_mercury_spill | yes (yes/yes) | auto_candidate_alert | packaging_damage | **change-types** | r839-smoke-auto | confirmed / reagent_management | `evt_11cab3a54c735e1490782bc4` | `rev_f1866c63453f48d28b91b868` |
| 4 | labshield_055_head | yes (yes/yes) | auto_candidate_alert | packaging_damage | **change-types** | r839-smoke-auto | confirmed / reagent_management | `evt_a1686a5333c653b9b840d242` | `rev_3e6e582f4264429d892f16dd` |
| 5 | risk_044 | partial (partial/no) | human_review_required | reagent_management | **confirm** | r839-smoke-human | confirmed / reagent_management | `evt_775d7ec8d1975d188bac6956` | `rev_197146ab0420422d939231b7` |
| 6 | commons_317 | partial (partial/partial) | human_review_required | flammable_near_heat | **reject** | r839-smoke-human | rejected / flammable_near_heat | `evt_ebccf2c6e9d75d8b845de97b` | `rev_79d257e995cf4935bf3e3aa6` |
| 7 | commons_323 | partial (partial/partial) | human_review_required | packaging_damage | **change-types** | r839-smoke-human | confirmed / reagent_management | `evt_23f634f293265e5d985a61b5` | `rev_65ce298f202e4dbca937b30e` |
| 8 | extheat_013 | partial (no/partial) | human_review_required | spill_or_obstruction | **confirm** | r839-smoke-human | confirmed / spill_or_obstruction | `evt_aea2aedf0eeb51818c1164d2` | `rev_1fe7bd276372489ba130b115` |
| 9 | commons_356 | partial (partial/no) | human_review_required | packaging_damage | **reject** | r839-smoke-human | rejected / packaging_damage | `evt_99d853bdf34f5aa6b78f450c` | `rev_5d6bb653765548c9a4719b04` |
| 10 | epa_chemicals_above_utensils | partial (no/partial) | human_review_required | reagent_management | **change-types** | r839-smoke-human | confirmed / spill_or_obstruction | `evt_5d4744ea57a858b38a59cc5c` | `rev_1e9c931b47ca4a64a29005dd` |
| 11 | commons_245 | partial (partial/partial) | human_review_required | reagent_management | **reject** | r839-smoke-human | rejected / reagent_management | `evt_c5ac27bc4d045b3482a61da9` | `rev_6b41414b054a4e6fb63ef28a` |
| 12 | commons_311 | partial (partial/partial) | human_review_required | reagent_management | **confirm** | r839-smoke-human | confirmed / reagent_management | `evt_714fb03d03fe59e6b48d142c` | `rev_946c0403eb0940489a19ecb6` |

复核载荷：`confirm` 4 条、`reject` 4 条、`change-types` 4 条（其中 `epa_big_piney_mercury_spill` 改为两类 `[reagent_management, spill_or_obstruction]`；其余改类为单类型）。`confirm`/`reject` 走 UI 同款别名路由 `/api/events/<id>/confirm|reject`，改类走 `/change-type`；全部 JSON 带 `reviewer` + `review_note`。

## 2. 复核写回：写到哪、能查到什么

- 写回位置（实测）：`events` 12 行（`status` → confirmed/rejected，`reviewer`、`review_note`、`reviewed_at`，改类还写 `risk_type`）；`finding_json` 被重写（`status`、`review_verdict`、`reviewer`、`review_note`、`reviewed_at`、`needs_human_review=False`；改类写 `reviewed_risk_type(s)`，**原始机器 `finding.risk_type` 保留**）；`event_reviews` +12；`human_review_actions` +12（含 before/after JSON）。
- 读回：`GET /api/events/<id>` 每条 `reviews_n=1`、`review_actions_n=1`；`GET /api/events?limit=1000` 状态计数 `{"confirmed": 8, "rejected": 4}`；`GET /api/events/review-queue` count **12 → 0**。
- 统计：`GET /api/review-loop/feedback` → count **12**，`{"by_action": {"change-types": 4, "confirm": 4, "reject": 4}, "effective": 12, "undone": 0}`。
- 持久化：重新 `create_app(round_a)` 后 feedback count=12、queue=0、状态计数 `{"confirmed": 8, "rejected": 4}`（与 reload 前一致=True）、首条 reviews=1 / review_actions=1；`memory/cases.json` 与 `versions/` 不被复核路由触碰。
- 稳定身份：`import_report` 重导入不会覆盖已复核事件（`create_app` 再次 `sync_reports` 未还原任何复核；12 条仍 confirmed/rejected）。

### 2.1 复核后文件/表变化（写回边界）

- SQLite：`{"events": 12, "event_reviews": 0, "human_review_actions": 0}` → `{"events": 12, "event_reviews": 12, "human_review_actions": 12}`。
- `memory/cases.json` 55 → 55（changed=False）；`versions/` 20 → 20（new=[]）；config current 改=False；rules 改=False；dataset 改=False。
- Shadow store：queue 状态 `{"pending": 8}` → `{"pending": 8}`；`human_review_events` 行数 **0** → 复核**没有**同步到 Shadow 队列。
- 证据 ledger：16 → 16 条；sha256 前后相等=True；review_id/event_id 出现次数=0/0。

## 3. 反馈/自进化：手工桥才有的下游（以及哪里没接）

- **自动桥不存在**：复核 12 条之后 `memory/cases.json` 仍是 55 条、`versions/` 仍无新文件。`/api/events/<id>/review` 的代码只写 EventStore 三表；`/api/feedback` 是另一条路由，只认 `sample_id`/`original_risk_type`，不认 `event_id`/`review_id`。
- **探针手工调用 `/api/feedback` 8 次**（4 个 change-types 的 `original→改后主类型`；4 个 reject 的 `original→normal`；reviewer/note 照抄复核记录）：全部 HTTP 200/ok；`memory/cases.json` 55 → **63**（+8），`versions/` 新增 **8** 个草案 `strategy_v0.14.json, strategy_v0.15.json, strategy_v0.16.json, strategy_v0.17.json, strategy_v0.18.json, strategy_v0.19.json, strategy_v0.20.json, strategy_v0.21.json`；`analyze_cases` total_cases 55 → 63；dataset 重建成功（dataset_error 全空，corrections 由响应回显）。
- **新 case 无来源绑定**：new case 字段含 `annotated_by, case_id, correct_risk_type, correct_severity, created_at, input_path, note, original_confidence, original_findings, original_risk_type, original_severity, original_status, report_sample_id, reviewer, source, strategy_version`，其中 `review_id/event_id` 类字段 = `[]`（只有 `reviewer` 人名，可与复核人比对但不是唯一键）；草案 JSON 中出现任一 review_id=False、event_id=False。即无法从 case/草案反查是哪条复核驱动的。
- **无标定候选写入**：全仓 grep 未见 `event_reviews` / `/api/review-loop/feedback` 的消费方；`src/calibration.py`、`scripts/calibrate_yolo_thresholds.py` 不读复核数据。当前复核 verdict 的下游只有 EventStore 自身、`/api/review-loop/feedback` 读模型，以及（手工）`/api/feedback` → `memory/cases.json` + `versions/strategy_vX.Y.json` + `dataset/`。
- **草案仍是 pending_human_confirmation**（未过 dev 闸门）：`/api/promote` v0.22 → HTTP 400（v0.22 未通过开发集统计闸门（accepted≠true），不能晋升。请先在…）。这是既有闸门设计，不是回归；但意味着“反馈→规则候选”只到草案。
- **重复反馈不幂等**：同一 `commons_177` 驳回再 POST 一次 `/api/feedback` → HTTP 200、新版本 `v0.22`、cases 63→64（+1）。没有 review_id 去重键。

## 4. 回滚 / 撤销 / 重放

### 4.1 `POST /api/events/<id>/review/undo`（唯一真正复原复核状态的路径）

- 对象：`commons_177`（reject，review_id `rev_35a35eb453614421a676ed88`）。撤销 HTTP 200；事件恢复为 `status=uncertain`、`risk_type=flammable_near_heat`、`reviewer=''`、`reviewed_at=''`、`finding.needs_human_review=True`；队列 0→**1**；feedback count=13，summary `{"by_action": {"change-types": 4, "confirm": 4, "reject": 4, "undo": 1}, "effective": 11, "undone": 1}`。
- **撤销不撤回下游**：撤销后 cases 仍 63 条、`versions/` 文件仍 28 个（20 基线 + 8 反馈草案）；该样本的 feedback case 仍在=True；草案 `v0.15` 仍在=True；ledger 仍与初始相同=True。
- 再重提同一 reject：HTTP 200、新 review_id 不同=True、event 回到 `rejected`；队列回 **0**；feedback summary `{"by_action": {"change-types": 4, "confirm": 4, "reject": 5, "undo": 1}, "effective": 12, "undone": 1}`；归一化事件状态 == 首次通过 → **True**。
- 用旧 review_id 再撤销被拒：HTTP 400，`只能撤销最新一条复核记录`（只能撤最新一条；属既定约束）。
- 边界：undo 只回滚 `events` 到 `before_json` 并追加 `undo` 审计行/标记原 action `undone_at`；**不删** EventStore 的 feedback/自进化产物，也不产生账本条目。

### 4.2 `ShadowEvidenceStore.rollback_to` 与自进化 rollback

- Shadow：先 `mark_human_review_status` 两条（`closed`/`in_review`）→ queue 状态 `{"closed": 1, "in_review": 1, "pending": 6}`；`rollback_to(13)` → ok=True、kept=14、verify.ok=True，ledger 14 条；**queue 状态仍 `{"closed": 1, "in_review": 1, "pending": 6}`、human_review_events 2 条**（回卷失败）；再把原 run 追加回去 → ledger 16 条且逐条等于初始=True，verify_ledger.ok=True、verify_audit.ok=True。此时 EventStore 侧复核状态不变：queue=0、状态 `{"confirmed": 8, "rejected": 4}`、feedback 记录仍 14 条。
- 策略 rollback：A 中 `/api/rollback` 反馈草案 `v0.22` → HTTP 400（`v0.22 是未生效草案/未过闸门/被拒版本，不能当回滚目标；只能回滚到…`）；B 中 `/api/rollback` 到 `v0.8` → HTTP 200，current→`v0.8`、rules==v0.8 快照=True；**cases 仍 56 条**、feedback case 仍在=True、反馈草案 `v0.14` 仍在=True、复核事件未变=True。
- 说明：A 中 `/api/rollback` 当前基线 `v0.9-rules-fast` → HTTP 400（既有 EA-04 文案“未生效草案…”，当前版本无需回滚）。

### 4.3 重放可复现（round B，新临时根）

- 入队：count=12；event_id 全同=True；queue_id 全同=True。
- 重放 12 条复核后：queue=0；feedback summary `{"by_action": {"change-types": 4, "confirm": 4, "reject": 4}, "effective": 12, "undone": 0}`（与 A 相同）；12 条归一化事件状态全同=True（diff=[]）。
- 证据 ledger：head `b3ab5b283ce2f349…`，sha256 与 A **完全相同**=True；verify.ok=True；alert audit ok=True。
- 不可逐字节重放的部分：`review_id`（uuid4）、`reviewed_at`（墙钟）、`case_id`（毫秒）、草案 `change_log.time` / `built_at`。比较时已剔除这些易变字段。

## 5. 证据全景（账本 / 篡改 / 写回边界）

- 账本链：`EvidenceLedger` 16 条，`record_hash = sha256(prev_hash + canonical(record))`；verify ok，head `b3ab5b283ce2f349ba4d395b6af758cbb74a802e212545c76666bbc2860ad6be`；`AlertEscalationManager` 审计链 n=4 verify ok（仅有 4 条 `alert_created`，本轮未 tick）。
- 复核/反馈后：ledger 16 条、head 不变（=初始）=True；shadow reload verify_ledger=True、verify_audit=True。
- **篡改探针**（events.sqlite3 的副本，把第 1 条已复核事件改成 `pending` / `risk_type=spoofed_type`）：shadow verify_ledger 仍 ok=True、verify_audit 仍 ok=True；被改事件在副本里可见为 `spoofed_type`。→ ledger 校验不能发现复核反馈被改。
- 证据链锚点（`anchor_checks`）：12 条 finding 的 `mainpath.ledger_index/record_hash` 与 ledger 一一对应=True；复核改写 `finding_json` 后 `mainpath` 锚点仍不变=True（它指回原始帧记录，不是复核后的证据）。

## 6. 缺口与补洞建议

| # | 优先级 | 缺口（实测） | 建议 |
|---|---|---|---|
| **G1** | **P0** | 复核→自进化**无自动桥**：`/api/events/<id>/review` 只写 EventStore；12 条复核后 cases/versions/rules/dataset 全未变；必须另打 `/api/feedback` 才生成 case+draft | 在 review 成功分支调用一个 `record_review_feedback(event, action)`：change-types/reject 映射成 case（含 `event_id`/`review_id`），再按需 `propose_strategy_version`（可异步/可开关）；confirm 不计纠错 |
| **G2** | **P0** | 复核/反馈写回**不在 hash 账本内**：ledger 16 条、head 不变、0 个 review_id/event_id；改 SQLite 副本的复核行后 verify 仍 ok | 复核成功后 append 一条 `review_action_mirror_r839`（review_id、event_id、action、before/after sha256、evidence ledger 锚点），并让 verify 覆盖；或对 events 行做签名链 |
| **G3** | **P0** | **rollback 不是全量撤回**：review undo 只复原事件/队列/feedback 统计；手打反馈的 case+草案仍在；shadow rollback_to 不回卷 queue 状态；`/api/rollback` 不能回滚反馈草案，策略回滚不动 cases/草案 | 定义“复核事务/写回批次”：undo 时按 review_id 级联撤回 case、把草案标 `withdrawn`、在账本追加 `review_undo`；或提供 `POST /api/feedback/<case_id>/withdraw`；shadow queue 事件与 ledger 同步回卷 |
| **G4** | **P1** | **ShadowEvidenceStore 与 EventStore 双轨**：复核后 shadow queue 仍 8 pending、human_review_events=0；`rollback_to` 后仍保留 closed/in_review | 明确哪个是权威源；把 EventStore verdict 单向同步到 shadow queue（或废弃 shadow 队列），rollback 时按 ledger 索引重放状态事件 |
| **G5** | **P1** | **反馈不可追溯/不幂等**：case 无 review_id/event_id 字段，草案无 review_id；同一驳回再打 `/api/feedback` 又 +1 case +1 草案（v0.22）；`undo` 不影响它 | `/api/feedback` 接受 `review_id` 作为幂等键；case/change_log 记录来源 `event_id+review_id+reviewer+reviewed_at`；重复提交返回既有 case |
| **G6** | **P2** | `/api/feedback` 取原始类型用 `sample_id` + `original_risk_type`（改类后 event.risk_type 已变，必须回查 `finding.risk_type`/report）；多 finding 同类型时 `record_feedback` 只取首个匹配（`self_evolution.py:86-88`） | 直接由 `event_id` 定位 finding；支持按 event/review 提交；对多 finding 明确选择 |
| **G7** | **P2** | 复核人必须手填、无鉴权/角色；`/api/feedback` 的 reviewer 与复核 reviewer 无一致性校验（本轮手工桥可能填不同人） | 复用会话/值班人；校验 feedback.reviewer 与 review.reviewer 一致或显式记录代理关系 |

> 另：r831 的 EA-01/EA-02（`ShadowEvidenceStore.rollback_to` 不拒篡改前缀、同毫秒备份同名）与 EA-03（promote 后 `/api/versions` 丢基线）本轮**未重测**，仍以 r831 strict xfail 为准；本次 shadow rollback 用的是未篡改前缀，返回 ok 属正常路径。

## 7. 保护状态 / 复现 / 产物

- 真实项目保护文件 + `versions/configs/rules/memory/dataset` 前后 sha256 变化：`[]`（共 56 个文件；含活库 `reports/events.sqlite3`）；HEAD `96b4c6a`（未 commit）。
- 临时副本只写在 `reports/fusion/resident_optimizer/flow_integration/reviewloop_e2e_r839_work`：`round_a/`、`round_b/`（各含副本 + `reports/events.sqlite3`）、`shadow_store_a/`（ledger.jsonl / human_review_queue.jsonl / human_review_events.jsonl / store_audit.jsonl / rollback_backups）、`tamper_probe_events.sqlite3`。
- 复现（重跑会重建 workdir 并产生相同 ledger head；审核时间/case_id 等时间字段会变）：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\\.venv\\Scripts\\python.exe reports\\fusion\\resident_optimizer\\flow_integration\\reviewloop_e2e_r839.py
```

产物：`reviewloop_e2e_r839.md`（本报告）、`reviewloop_e2e_r839.json`（同源机器可读全量）、`reviewloop_e2e_r839.py`、`reviewloop_e2e_r839_work/`（临时副本，可删）。

## 8. 边界 / 局限

- **not acceptance**；无模型调用、无新精度/FPS 数字；union-B 是 r785 holdout 的回溯变体，不是独立测试集。
- 4 个 `yes` 用同一张图重复 2 帧并合成同一 track 来满足 `debounce_frames=2`，是**告警候选接线探针**，不是真实连续视频；告警生命周期只到 `pending_ack`（没有 tick/ack/resolve，r838 已单独验证那一段）。
- 合成复核人/合成复核说明是脚本构造的**冒烟数据**，不是真实人审或真实专家裁决；[reagent_management, spill_or_obstruction] 等改类仅为把多条分支跑通，不具领域正确性含义。
- `/api/feedback` 的 8 次调用是脚本手工桥（因为主线没有自动桥）；复核/撤销/策略 rollback/查询走真实 Flask 路由 + 临时 root；`ShadowEvidenceStore.append_run / mark_human_review_status / rollback_to` 是模块直调（仓库无对应 HTTP 路由）。反馈草案复用仓库既有 `memory/cases.json`（55 条基线）与 `versions/`，因此 `changes` 中会出现历史 case 聚合出的易混淆说明，不能全部归因于本轮 8 条。
- 12 条 finding 由 r839 脚本从 union-B + r806 bbox 构建并写入临时 `reports/sessions/r839_<sid>/`，由 `create_app` 的 `sync_reports` 导入；这复用了 r806/r827 的 join 方式，但 finding 的 `source` 标为 r839，**不是 production `/api/analyze` 产出**。
- 未起真实浏览器/未截图；UI 层只验证了其调用的同一组 HTTP 路由；GUI 是否展示这些字段属静态/既有验证范围。
- 只测“至少一次”的 undo（最新一条）；未测多次连续 undo、resolve 动作的 undo、并发写入；未测 `ShadowEvidenceStore` 对篡改前缀的回滚（见 r831）。
