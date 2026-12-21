# 常驻 evidence-audit · r921（2026-12-22 03:14）

> 本轮：收口 EA-05/06/07/08/09/10。**当前工作区基线是 r920 的 5 个 strict xfail**（EA-05/06/08×2/09；EA-07、EA-10 已在 r920 清掉，r910 的 7 个已先少 2 个），本轮再修 4 项后 **证据相关测试 0 xfail**。全部用 temp 项目 + fake pipeline pool；无模型、无网络、未碰活服务；**未改 app/server.py、ui/、configs、versions**；未 commit、未重启、未删数据。
>
> 证据：`audit_r921.py` / `audit_r921.json`（sha256 `693158430bd369e2…`）/ `audit_r921_stdout.txt`；`pytest_evidence_r921_final.txt`；`pytest_touched_modules_r921.txt`；`pytest_evidence_r911_before.txt`。本轮 `audit_r921.py` 由 `audit_r910.py` 复制并只改输出名/Windows 临时目录清理容忍（`ignore_cleanup_errors=True`），测试场景与断言未放宽。

## 0. 结论（先看）

| ID | r920 基线 | r921 状态 | 关键改动 | 测试 |
|---|---|---|---|---|
| EA-05 双链同尾截断 | strict xfail | **fixed** | live `events.sqlite3` 新增 `evidence_review_anchors(review_id, ledger_index, record_hash, …)`；`_append_mirror` 成功后写锚；`verify_review_bindings` 用 DB 锚对抗同时截掉 ledger+audit 尾部 | `test_g2_detects_tail_truncation_of_ledger_and_audit_together` PASS |
| EA-06 伪造回滚豁免 | strict xfail | **fixed** | `verify_review_bindings` 在信 audit 的 `ledger_rolled_back` 前调用 `verify_audit()`；哈希链坏 → `audit_hash_mismatch`，ok=False | `test_g2_verify_evidence_rejects_forged_audit_rollback_waiver` PASS |
| EA-07 rollback queue 预读 | r920 已 fixed | **already_fixed（本轮复验）** | 未改代码；queue 预读失败不触达 ledger/backup | `test_shadow_rollback_queue_read_failure_leaves_ledger_unchanged` PASS |
| EA-08 告警篡改（被编辑） | strict xfail | **fixed** | run ledger 的 alert brief 保存告警行 canonical digest；`verify_evidence` 新增 `alert_bindings`，重算 `alert_record_digest` 不符 → `alert_digest_mismatch` | `test_alert_record_tamper_is_detected_by_evidence_verify` PASS |
| EA-08 告警删除 | strict xfail | **fixed** | 同上；ledger 引用 alert_id 但 alerts.jsonl 无行 → `alert_missing` | `test_deleted_alert_record_is_detected_by_evidence_verify` PASS |
| EA-09 rollback 不回卷告警 | strict xfail | **fixed** | `rollback_to` 计算 removed run 的 alert ids/cameras，plan→清理 alerts.jsonl 行、重置 AlertDebouncer state（streak/active/id/digest/last…） | `test_evidence_rollback_also_rewinds_online_alert_state` PASS |
| EA-10 verify 自动隔离 | r920 已 fixed | **already_fixed（本轮复验）** | 未改代码；`recover_tail=False` 默认下 GET 读到坏尾 ok=False 且不改文件 | `test_evidence_verify_does_not_silently_recover_corrupt_ledger_tail` PASS |

- **测试：** `pytest_evidence_r911_before.txt` 基线 9 文件 → **98 passed, 5 xfailed in 14.53s**（其中 3 个 gap 文件 7 passed, 5 xfailed；另 2 个是历史 `test_proposed_patch_ea06_ea07_r870.py` 的 strict xfail）。修后 12 文件 → **133 passed in 15.86s, 0 xfailed**。16 个触达 evidence/review/wiring 的模块回归 → **193 passed in 20.52s**。`--runxfail` 下修前 5 个 gap xfail 为新断言红；修后普通 PASS。**证据相关测试与 evidence_audit 目录现在没有任何 `pytest.mark.xfail`。**
- **历史 r870 xfail**：`test_proposed_patch_ea06_ea07_r870.py` 两条旧提案验收也去掉了 strict xfail（EA-06 的旧断言按主线实际错误码 `audit_hash_mismatch` 更新；EA-07 现有已绿）。这样整个 `evidence_audit/test_*.py` 是 0 xfail。

## 1. 逐条细节

### EA-05 · 双链同尾截断（fixed）

- 根因（r852/r920）：ledger 与 store_audit 都只靠 append-only 本地尾部证明 mirror 存在过；同时删最后一条 review mirror 和其 audit 行，两条剩余前缀都合法，`verify_evidence` 走「no review/feedback mirror records in ledger」早退 ok=True，而 live `events.sqlite3` 的 review action 仍生效。
- **实现**：
  - `src/human_review_loop.py:176` 在 events DB 建表 `evidence_review_anchors`（不在可被一起截断的 ledger/audit 文件里）。
  - `src/human_review_loop.py:324` 的 `_append_mirror` 在 review mirror 成功（有 ledger index/record_hash）后写锚；只对新的成功 mirror 写，idempotent 无 index 的旧路径不强行造锚。
  - `src/shadow_evidence_store.py:460` `_load_event_tables` 只读加载锚（旧 DB 无此表时 `{}`，legacy 语义不变）；`:642` 起有锚的 action 在缺 mirror 时进 `missing` → `action_mirror_missing`，并核对 `ledger_index` / `record_hash`（`anchor_hash_mismatch` / `anchor_index_mismatch`）。
- **验证**：r852 测试删掉最后一个 ledger 行 + 其 audit 行后，`verify_audit()` 仍 True（只剩合法前缀，属预期），但 `/api/review-loop/feedback.evidence.ok`、`loop.verify_evidence().ok` 都是 **False**。正路径 r841 / r852 测试仍 ok True；`anchors` 也已出现在 verify 结果（`anchors: 1`）。
- **边界**：对 r921 之前创建、当时没有 mirror 的 legacy action 没锚（不能凭现存 DB 证明它当年是否应有 mirror）；对 r921 之后成功的 review mirror 有锚，双链同尾截断会失败。更远的「连 events.sqlite3 的 anchor 行也一起改」需要外部 witness，超出本地威胁模型。

### EA-06 · 伪造 audit 回滚豁免（fixed）

- 根因：`verify_review_bindings` 用 `ever_appended` / `rolled_back` 驱动 action 分类，却不验 `store_audit.jsonl` 的 hash chain；在尾部 append 一条伪造 `ledger_rolled_back`（`removed_review_ids:[review_id]`）就能把缺 mirror 变成「合法回滚」。
- **实现**：`src/shadow_evidence_store.py:535`，在读取 audit 后调用 `self.verify_audit()`，不行则 `bad(None,"audit_hash_mismatch", detail=audit_check)`；ok=False 不会被后续 coverage 覆盖。仍继续计算 `rolled_back_by_store`（便于诊断：test 仍能看到 coverage=1，但 `ok=False` 且 `errors` 有 `audit_hash_mismatch`）。
- **验证**：伪造后 `verify_audit()` False、`verify_evidence()["ok"]` False、`review_bindings.errors` 含 `audit_hash_mismatch`、`/api/review-loop/feedback.evidence.ok` False。合法正向链不受影响，正常 rollback（r831 等）仍过。

### EA-07 · rollback 预读（already_fixed，本轮未改）

- r920 已证：`rollback_to` 先读 queue/queue_events 再动 ledger；坏 queue 时 `ok=False,error=queue_read_failed:*`、ledger/queue_events 字节不变、backup_dir 不创建。r921 基线里它已普通 PASS，本轮 133 / 193 回归继续 PASS；未重新改此路径（r920 的历史证据仍在 `EVIDENCE_AUDIT_r920.md`）。

### EA-08 · 告警行被篡改 / 删除（fixed，2 条 xfail）

- 根因：alerts.jsonl 的 row 只有 content_hash（图片哈希）等字段，不在 hash chain；ledger run 里的 `alert` brief 没有 risk_types/status/confirmed/digest。改 `status/confirmed/risk_types` 后 `/api/evidence/verify` 仍 ok=True；删唯一告警行后 ledger 的 alert_id 悬空仍 ok=True。
- **实现**：
  - `src/shadow_evidence_store.py:64` 新增 `alert_record_digest(row)`：对 row 的稳定 canonical sha256（排除 transient `notification` 与 `record_digest` 自字段）。
  - `src/mainpath_wiring_r884.py:713` 在 AlertDebouncer 写 alert 行时计算 digest；返回的 alert dict 带 `record_digest`，cam state 保存 `active_alert_digest`，后续 active 帧/幂等帧也带同一 digest（`:654`, `:718`, `:723`, `:744`）。
  - `build_run_record`（`:1208`）的 alert_brief 现在带 `camera_id`、`risk_types`、`record_digest`（ledger entry 自身受 hash chain 保护）。
  - `src/shadow_evidence_store.py:806` 新增 `verify_alert_bindings(entries, alerts_path)`：按 ledger 中所有 `analysis_run_r884.alert.alert_id` 找 alerts.jsonl；缺行 → `alert_missing`，当前 digest 不等于 ledger 记的 digest → `alert_digest_mismatch`；旧 ledger 没有 digest 时仍要求行存在。
  - `src/human_review_loop.py:344` `verify_evidence()` 在原有 ledger+review verify 结果中加 `alert_bindings`，不 ok 就整体 `ok=False`；新增可选 `alert_state_dir`，默认 `project_root/reports/alerts_r884/alerts.jsonl`。
- **r921 原始值**（`audit_r921.json.EA-08_still_open`，键名为沿用 r910 输出结构）：篡改后 verify `{ok:false,n_records:2,errors:[{error:alert_binding_failed, detail:[{error:alert_digest_mismatch, detail:ALERT-d1fa6937c0b0}]}]}`；删唯一 alert 行后 `alerts_count:0, verify_ok:false`（n_records 仍 2）。
- **未做/交接（server，本轮禁改）**：`/api/alerts` 仍直接读 `alerts.jsonl` 的 snapshot，所以篡改后它仍可能把 `confirmed:true` 原样返回（r900 测试 line 144 的这一句保持不变）。但 `/api/evidence/verify` 已通过 `loop.verify_evidence()` 自动返回 False（server.py 该端点无需改）。**最小 server 接点**：在 `/api/alerts` 组装完 `alerts` 后调用 `review_loop.evidence_store.verify_alert_bindings(entries=..., alerts_path=base/"alerts.jsonl")`（或直接 `review_loop.verify_evidence(alert_state_dir=base)`），把 `evidence_ok`/`alert_bindings` 放响应，并在不通过时不要将 `confirmed/status` 作为可信展示；若使用 `ALERT_STATE_DIR` 覆盖目录，`verify_evidence(alert_state_dir=base)` 已支持该参数。server 未改，`app/server.py` 哈希保持 r920 快照。

### EA-09 · rollback 不回卷在线 alert state / alerts（fixed）

- 根因：`ShadowEvidenceStore.rollback_to` 只截 ledger/queue/queue_events，不触达 `reports/alerts_r884/{state.json,alerts.jsonl}`，回滚后 debouncer 仍 streak=2、active 旧 alert；下一帧变成 streak=3、active=True、triggered=False，沿用 stale alert id。
- **实现**：`src/shadow_evidence_store.py:874` `_plan_alert_rewind` 从 removed 的 `analysis_run_r884.alert` 收集 alert_id/camera_id；在改动 ledger **之前**预读 state/alerts（坏数据即 `alert_state_read_failed` fail，不写任何东西）。`:925` `_apply_alert_rewind` 先写两个 `.rewind.tmp` 再 `os.replace`，删除 removed alert ids 对应的 alerts.jsonl 行，并重置对应 camera 的 `streak=0, alert_active=False, active_alert_id=None, active_alert_digest=None, last_report_id="", last_decision="", last_frame_hash="", streak_risk_types=[]`。`:1064` 在 ledger/queue replace 成功后应用；`ledger_rolled_back` audit 记录 `removed_alert_ids` + `alert_rewind` 结果。
- **r921 原始值**：`rollback_to(0)` → `ok:true,kept:1`；verify after rollback `ok:true,n_records:1`；`alerts_after_rollback:0`；state cam-x `{streak:0,alert_active:false,active_alert_id:null,active_alert_digest:null,…}`；下一新帧 `consecutive_auto_frames:1, alert_active:false, alert_id:null`、alerts 仍 0，不会出现 stale id。
- **范围**：只对 removed 的 `analysis_run_r884` alert brief 起作用；r921 之前的旧 run 记录没有 camera_id 时仍能用 removed alert id 命中当前 active camera；review mirror 的 rollback 若不含 run 记录则 inert。

### EA-10 · verify 仍自动隔离坏尾（already_fixed，本轮未改）

- r920 已修：`verify_ledger` 默认 `recover_tail=False`；本轮 r921 复验：坏尾后 `GET /api/evidence/verify` → HTTP 200、`ok:false`、`error` 是 `ledger_read_failed` 的 `corrupt JSONL…`、bytes/lines 前后不变（2682→2682, 2→2）、`quarantine_files:[]`、第二次 GET 仍 `ok:false`。未改此路径。

## 2. 测试与证据

- 修前基线：`pytest_evidence_r911_before.txt` = 9 文件 **98 passed, 5 xfailed in 14.53s**；3 gap 文件 = **7 passed, 5 xfailed**（EA-05/06/08×2/09）；`--runxfail` 下有 5 个红。`test_proposed_patch_ea06_ea07_r870.py` 另有 2 个历史 xfail（不在 r920 的 9 文件里），`--runxfail` 下 EA-06 那条因旧提案断言红、可更新为当前实现。
- 修后：**12 文件 133 passed in 15.86s（0 xfailed）**，命令：
  ```
  pytest reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py \
         reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r852.py \
         reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r900.py \
         reports/fusion/resident_optimizer/evidence_audit/test_proposed_patch_ea06_ea07_r870.py \
         tests/test_debounce_r895.py tests/test_orchestrator_cacheguard_r895.py \
         tests/test_wiring_mainpath_r884.py tests/test_shadow_evidence_store.py \
         tests/test_reviewloop_fix_r841.py tests/test_selfevo_api_r791.py \
         tests/test_fix_w3_shadow_r896.py tests/test_p2_audit_w3_shadow_r896.py -q
  ```
- 更广 16 个触达 `shadow_evidence_store` / `human_review_loop` / `mainpath_wiring_r884` 的测试文件：**193 passed in 20.52s**（`pytest_touched_modules_r921.txt`）。其中 P2 回归测试（W3-SH / P2 audit）与 P1 camera 集成也一起绿。
- `--runxfail` 前证据见 `pytest_evidence_r911_before.txt`；repro 之前快照 `audit_r911_repro.json` 与 r910 历史文件保留。`audit_r921.json` 的顶层字段名沿用 `EA-08_still_open`/`EA-09_still_open`/`EA-10_still_open`（老脚本 schema），值为本轮修后原始输出，不代表仍开；对应状态以本报告表与测试为准。
- `audit_r921.json` `protected_state.unchanged_during_script=true`；脚本运行期间 `app/server.py`、`ui/index.html`、`configs/strategy_current.json`、`rules/lab_safety_rules.json`、`src/human_review_loop.py`、`src/shadow_evidence_store.py`、`src/mainpath_wiring_r884.py` 等 10 文件哈希未变。改动文件见 §3。

## 3. 本轮改动文件

- `src/shadow_evidence_store.py`：EA-05 anchors 加载/coverage/hash 校验；EA-06 audit chain 校验；EA-08 `alert_record_digest` / `verify_alert_bindings`；EA-09 `_plan_alert_rewind` / `_apply_alert_rewind` / `rollback_to` 接线。
- `src/human_review_loop.py`：EA-05 锚表 + `_append_mirror` 写锚；`verify_evidence` 加 `alert_bindings` 与可选 `alert_state_dir`。
- `src/mainpath_wiring_r884.py`：EA-08 告警 digest 生成/存 cam state/传返回；`build_run_record` alert_brief 增加 camera_id/risk_types/record_digest。
- `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r852.py`：删除 EA-05/06 xfail（2 个）；更新已修后的 API/错误码断言；正路径不变。
- `reports/.../test_evidence_gap_r900.py`：删除 EA-08×2/EA-09 xfail（3 个）；断言不改值，修后自然 PASS（篡改行由 `/api/alerts` 原样返回这一句保留，代表 server 交接）。
- `reports/.../test_proposed_patch_ea06_ea07_r870.py`：删除 2 个历史 strict xfail，EA-06 断言更新为当前主线 `audit_hash_mismatch`。
- 新证据：`audit_r921.py/.json/audit_r921_stdout.txt`、`pytest_evidence_r921_final.txt`、`pytest_touched_modules_r921.txt`、`EVIDENCE_AUDIT_r921.md`；本轮 `pytest_evidence_r911_before.txt`、`audit_r911_repro.json` 是复现前快照。

未改：`app/server.py`、`ui/`、`configs/`、`rules/`、`versions/`、`src/self_evolution.py`、`src/alert_escalation.py` 等（scripts/hashes 见 r921 JSON protected_state）。未 commit、未重启、未删数据。

## 4. 剩余 / handoff

1. **EA-08 `/api/alerts` 只读响应仍原样露出篡改行**（server owner）：`/api/evidence/verify` 已是 False，但 `/api/alerts` 目前不调用校验。最小接点见 §1 EA-08；`ALERT_STATE_DIR` 时传 `alert_state_dir=base`。这不是本轮漏改——用户要求不动 server，已在报告交接。
2. **EA-05 外部锚点的边界**：锚在同一个 `events.sqlite3`，能对抗 ledger/audit 两文件同步截尾；若攻击者同时改 live DB 的 `evidence_review_anchors`，本地没有外部 witness（r852 报告同结论）。legacy reviews 无锚，回退旧 audit 判定。
3. 旧 r870 patch/diff 只是历史提案，未应用（主线已用不同实现修复 EA-06/07），不需要再合入。r910/r920 存档文件未回写，r921 为当前状态。
