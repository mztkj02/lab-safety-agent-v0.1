# r841 reviewloop-fix：复核→自进化自动桥 / 复核+反馈进 hash 账本 / undo 与回滚级联撤回

- 生成：2026-12-21（Asia/Shanghai）；**not acceptance**；未 commit。
- 范围：修 r839 复核闭环小跑的 3 个 P0 缺口（G1/G2/G3）。只动
  `src/human_review_loop.py`、`src/self_evolution.py`、`src/shadow_evidence_store.py`、
  `src/experience_dataset.py`（3 行）与 `app/server.py` 的最小接线；测试/探针只写临时副本，
  活库 `reports/events.sqlite3`、`memory/cases.json`、`versions/` 未改（4 events / 0 reviews / 0 actions / 55 cases / 14 策略版本，运行后复核仍相同）。

## 0. 结论（先看）

| 缺口 | 状态 | 一句话证据 |
|---|---|---|
| **G1 P0** 复核后自动写 case + 产草案 | ✅ 修好 | confirm/reject/change-types 成功后同一请求内自动落 case + 草案；case 带 `review_id`/`event_id`，草案 `change_log` 带 `review_id`/`event_id`/`case_ids`；`ensure_review_feedback` 重放两次不新增；undo 再提交只保留 1 条活跃 case |
| **G2 P0** 复核与 feedback 进 hash 账本、可验篡改 | ✅ 修好 | 复核/undo/resolve/草案撤回/手动 feedback 都追加 `review_action_mirror_r841` / `feedback_mirror_r841` 到同一条 `sha256(prev+canonical)` 链；`verify_evidence()`/`verify_ledger()` 校验链 + 事件行 before/after 摘要 + 当前行摘要 + 动作覆盖 + case/草案存在性；把已复核行改成 `pending/spoofed_type` 后 `ok=False`，首错 `live_event_digest_mismatch` |
| **G3 P0** undo/回滚级联撤回 | ✅ 修好 | undo 把对应 case 标 `withdrawn`（tombstone）、草案 `change_log` 增补 `withdrawn`、shadow 队列项回 `pending`、追加 undo 镜像；`ShadowEvidenceStore.rollback_to` 同步回卷 ledger + 队列条目 + 队列状态事件，并拒绝篡改链；`/api/rollback` 对反馈草案 200（撤回）而非 400，普通未过闸草案仍 400 |

实测（`reviewloop_fix_r841_probe.py`，基于真实 55 case / 14 版本基线副本，3 条复核）：

- 3 条复核（confirm/reject/change-types）→ cases **55→58**、versions **14→17**（v0.14/v0.15/v0.16）、ledger **3→6**（3 帧 + 3 镜像）、shadow queue 3 项全 `closed`、`verify ok=true`。
- 篡改副本中已复核行 → `verify_evidence(event_db=副本)` **ok=false**，错误 `live_event_digest_mismatch`（index=3 = 第一条复核镜像）；未篡改活库仍 `ok=true`。
- undo 第 2 条复核 → 事件回 `uncertain`、case tombstone、草案 v0.15 `withdrawn`、队列 `closed:2, pending:1`、ledger 6→7、active cases 58→57、`verify ok=true`。
- 再提交同一 reject → 新 review_id/新 case；该事件活跃 case 只有 1 条；active 58、withdrawn 1、cases 59、versions 18、`verify ok=true`。
- `/api/rollback` v0.16 → **HTTP 200 `withdrawn=true`**、current 仍 `v0.9-rules-fast`、追加 withdraw 镜像、active 57 / withdrawn 2、`verify ok=true`。
- `rollback_to(1)` → ledger 2、queue 3→2、queue_events 5→0（状态回卷）、`removed_review_ids` 4 条；verify `ok=true` 且 `coverage.rolled_back_by_store=4`；重放同 run → ledger +1、queue +1，3 项全 `pending`，`verify ok=true`、audit ok。

## 1. 改动清单

### 1.1 `src/human_review_loop.py`（822 行；r839 时 343 行）

- `__init__(..., project_root=None, evidence_store=None, auto_evolve=True, auto_dataset=True)`
  - 默认在 `events.sqlite3` 同目录的 `review_ledger/` 建 `ShadowEvidenceStore` 并绑定 `event_db`；`project_root` 可由 `create_app` 显式传入或从 `reports/events.sqlite3` 推断。
- `_apply_review_feedback()`：G1 自动桥。confirm/reject/change-types → `record_review_case`（case 带 `review_id`、`event_id`、`review_action`、`origin=review_auto_feedback_r841`）→ `propose_strategy_version`（`change_log` 带 `review_id`/`event_id`/`case_ids`/`origin`/`feedback_kind`，状态仍 `pending_human_confirmation`）。如果 `dataset/` 存在则 best-effort 调 `experience_dataset.record_correction`（实测 5.7ms）。异常不吞：返回 `self_evolution.ok=false + error`，复核响应里可见。
- `ensure_review_feedback(review_id)`：按 review_id 幂等重放 G1 桥（case 已存在则 `created_case=false`；已有未撤回草案则 `created_draft=false`）。
- `submit()`：SQLite 事务提交后（不放在事务里）依次：自动桥 → shadow 队列 `closed` → 追加复核镜像。响应新增 `self_evolution` / `shadow_queue` / `evidence` 字段；原 `event` / `review_id` / `action` 不变。
- `resolve()`：处置动作也走统一镜像（并补写一条 `human_review_actions`，因此 resolve 也可被 undo）；响应新增 `evidence` / `shadow_queue`。
- `undo()`：在原有事件复原后级联：
  - `withdraw_review_feedback` → case `withdrawn=true`（`withdrawn_at/by`、`undo_review_id`、`withdraw_reason`），草案 `change_log` 加 `previous_status`/`status=withdrawn`/`withdrawn_at/by`/`undo_review_id` 与顶层 `withdrawn`；
  - shadow 队列项恢复到复核前状态（`shadow_queue.before_status`，通常 `pending`）；
  - 追加 `action=undo` 镜像（`undone_review_id`、`withdrawn_cases`、`withdrawn_drafts`、`shadow_queue`、before/after 摘要）。
  - 响应新增 `cascade` / `shadow_queue` / `evidence`。
- `mirror_feedback()` / `record_draft_withdrawal()`：手动 `/api/feedback` 与 `/api/rollback` 撤回反馈草案的镜像写入。
- `verify_evidence(event_db=None)`：调用 `ShadowEvidenceStore.verify_ledger(event_db=...)`。
- `feedback()`：原有 `records/count/summary` 不变，新增 `evidence: {ok, ledger_records, head_hash, review_mirrors, feedback_mirrors, first_bad_index, errors[:5]}`；篡改 DB 后该读模型也返回 `ok=false`。

### 1.2 `src/self_evolution.py`（1026 行；r839 时 681 行）

- `record_review_case()`（L190）：由复核事件直接构造与 `/api/feedback` 同构的 case（`source=manual`、`original_findings`、`note` 含复核说明/动作），`case_id=case_<review_id>` 为幂等键；带 `review_id`/`event_id`/`review_action`/`origin`。
- `record_feedback()`（L93）：新增关键字参数 `feedback_id/case_id/review_id/event_id/review_action/correct_risk_types/origin`；同 `feedback_id`/`case_id`/`review_id` 已有活跃 case 时不再追加。
- `analyze_cases()`（L436）：排除 `withdrawn` case；新增 `withdrawn_cases` 计数（`total_cases` 回到活跃数）。历史 55 条基线不变。
- `withdraw_review_cases` / `withdraw_feedback_drafts` / `withdraw_review_feedback` / `withdraw_feedback_draft`（L271-434）：tombstone case、草案写 change_log 增补记录（`previous_status`、`withdrawn_*`、`undo_review_id`）；不物理删除、不改 active/current 版本。
- `propose_strategy_version(..., review_id/event_id/case_ids/feedback_id/origin/feedback_kind)`（L655）：把来源写进新 `change_log` 条目。
- `find_feedback_draft()` / `review_feedback_summary()`（L1023-1065）：按 review_id/case_ids 找草案或查 case/draft 状态。
- `rollback_strategy()`（L992）：对 `origin in (review_auto_feedback_r841, manual_feedback_r841)` 且未生效的草案，改为 `withdraw_feedback_draft()`（撤回 + 撤 case），返回当前 config 路径；历史生效版本仍走原回滚/规则快照逻辑。

### 1.3 `src/shadow_evidence_store.py`（830 行；r839 时 326 行）

- 镜像常量/摘要：`REVIEW_MIRROR_TYPE=review_action_mirror_r841`、`FEEDBACK_MIRROR_TYPE=feedback_mirror_r841`、`row_state_digest()`（对 events 15 列做 canonical sha256）、`case_core_digest()`（case 稳定字段摘要，排除撤回簿记）。
- `__init__(..., event_db=None)`：`bindings.json` 记录 `event_db` + `project_root`；绑定目录为 `reports/review_ledger/`。
- `append_mirror_record(record)`（L211）：把 `seq=当前 index`、`prev_hash`、`record_hash` 用现有同公式追加到**同一条** ledger；审计 `review_mirror_appended` / `feedback_mirror_appended`（记录 ever-mirrored id，用于检测丢镜像）。
- `verify_ledger(..., event_db=None, verify_bindings=True)`（L301）：原链校验结果加 `review_bindings`；binding 失败则总 `ok=false` 并附 `errors[*].scope=review_bindings`。
- `verify_review_bindings()`（L352）：
  1. 镜像字段齐全；`human_review_actions` 的 `action/event/reviewer/created_at` 与镜像一致；`before_json/after_json` 摘要与镜像 `before_sha256/after_sha256` 一致；
  2. **当前 `events` 行摘要 = 该事件最新镜像的 after 摘要**（篡改已复核行 → `live_event_digest_mismatch`）；
  3. undo 镜像：`undone_at`、`undo_review_id`、`review_id` 对得上，before/after 摘要对调匹配被撤动作的 after/before；
  4. 覆盖：每个 `human_review_actions` 行必须有 submit 镜像；曾镜像但丢失 → `action_mirror_missing`；被审计过的 `rollback_to` 移除的 id 容忍（`coverage.rolled_back_by_store`）；undo 行缺镜像 → `undo_mirror_missing`；
  5. 产物：复核反馈的 case/draft、手动 feedback 的 case/draft 必须存在且保持 `review_id`/`feedback_id`/`case_ids` 关联，case 核心摘要一致（篡改 case 文案 → `feedback_case_digest_mismatch`）；withdraw 镜像要求草案确为 `withdrawn` 且 case 已撤回。
- `rollback_to(index)`（L643）：
  - 先做全链校验，**篡改链拒绝回滚**（EA-01，`ok=false, error=ledger_verify_failed`，不改任何文件）；
  - 备份文件名加 `uuid` 后缀（EA-02 同毫秒不撞名）；ledger / queue / queue_events 三份备份；
  - 队列条目按 `_ledger_head_index`（优先 `ledger_index`）截断；状态事件按 `_ledger_head_index` 截断（新写入的 mark 锚定到复核镜像将落的 index）；
  - 审计 `ledger_rolled_back` 记录 `removed_review_ids` / `removed_feedback_ids` / 队列前后计数与备份路径；返回 `queue`/`queue_events` 前后计数。
- `mark_human_review_status(..., ledger_index=None)`：支持显式锚点（复核写队列状态时锚到本次复核镜像的 index，这样回滚到该镜像之前时状态一并回卷）。

### 1.4 `src/experience_dataset.py`（3 行）

- `_load_cases()` 跳过 `withdrawn` case → 撤回的复核准入不再进经验包 / corrections / SFT。

### 1.5 `app/server.py`（最小 patch；该文件另有其他 agent 的大段未提交改动，本任务只叠加下列行）

| 行（当前文件） | 改动 |
|---|---|
| L15 | `import uuid` |
| L960 / L962 | `HumanReviewLoop(event_store, project_root=project_root)`；`app.config["REVIEW_LOOP"] = review_loop` |
| L2195-2197 | `resolve` 分支改调 `review_loop.resolve(...)`（镜像进账本 + 可 undo） |
| L2400-2419 | `/api/feedback`：可选 `review_id` 幂等快速返回；生成 `feedback_id/fb_*`、`case_id` |
| L2421-2449 | `record_feedback(... feedback_id/case_id/review_id/origin)`；`propose_strategy_version(... feedback_id/review_id/case_ids/origin)` |
| L2459-2475 | 手动 feedback 追加 `feedback_mirror_r841`，响应加 `feedback_id/case_id/review_id/ledger` |
| L2543-2572 | `/api/rollback`：`can_rollback` 之外允许 `can_withdraw`/已 `withdrawn` 的反馈草案；撤回后追加 withdraw 镜像并回显 `withdrawn/status/withdraw_evidence` |
| L2658-2683 | `_version_meta`：加 `origin/review_id/event_id/feedback_id/withdrawn/can_withdraw`；`withdrawn` 不可 promote；普通 pending 草案 `can_withdraw=false` 仍 400 |

> ⚠️ 其他 agent 同时在改 `app/server.py` / `ui/index.html`（gui-refresh 等）。本任务对 server 的改动仅以上小 patch；
> 若后续合并/覆盖，请以本表行号与关键字（`REVIEW_LOOP`、`review_loop.resolve`、`feedback_mirror`、
> `can_withdraw`、`withdraw_evidence`）复核。

## 2. 关键设计

### 2.1 G1 自动桥的幂等语义

- **同一 review 重复**（例如桥接重试）：`ensure_review_feedback(review_id)` / `record_review_case` 以 `review_id` 为键；第二次 `created_case=false, created_draft=false`，case_id/版本不变。
- **undo 再提交**：undo 把旧 case 标 `withdrawn`、旧草案标 `withdrawn`；再提交得到新 `review_id` → 新 case + 新草案；旧的不再计入活跃。实测 `active_cases_for_undo_event == [new_case_id]`，`withdrawn=1`。
- 同一事件被连续复核两次（两个真实 review）会产生两条 case（每条 review 一条），这是审计事实而不是重复；如果评审希望「同事件同动作只留一条」，需要另做语义去重（未做，见 §5）。
- confirm 也写 case（`correct_risk_type == original`，`analyze_cases` 记为 empty-spin、不形成 confusion pair、不进误报计数），并产生一份 pending 草案——按 lead 字面要求「confirm/reject/change-types 后自动写 case + 产生草案」实现。confirm 不是纠错：`informative_cases` 不加、`confusion_pairs` 不增，仅 `total_cases` +1 / `empty_spin_cases` +1。

### 2.2 G2 账本结构

- 复核镜像（`review_action_mirror_r841`）：`action, review_id, event_id, reviewer, reviewed_at, before_sha256, after_sha256, before/after_status, before/after_risk_type, reviewed_risk_types, evidence_anchor{ledger_index,record_hash,queue_id,alert_id}, feedback{ok,case_id,case_sha256,draft_version,...}, shadow_queue{queue_id,before_status,after_status}`；undo 镜像带 `undone_review_id`、`withdrawn_cases/drafts`；resolve 带 `resolution`；withdraw 带 `draft_version/case_ids/withdrawn_review_id`。
- 手动 feedback 镜像（`feedback_mirror_r841`）：`feedback_id, case_id, case_sha256, sample_id, original/correct_risk_type, note, reviewer, draft_version, review_id`。
- 链仍是原公式 `sha256(prev_hash + canonical_json(record))`、`record.seq == index`，`ShadowEvidenceStore.verify_ledger()` 与 `Orchestrator.verify()` 对账本条目的判断不变；只是追加了 `record_type` 为镜像的记录。
- **verify 覆盖**：`loop.verify_evidence()`、`store.verify_ledger()`、`loop.feedback()["evidence"]`、`GET /api/review-loop/feedback` 的 `evidence` 四处都能看到；篡改已复核行 / 改 case 文案 / 改镜像记录 / 删尾镜像（无审计回滚）分别得到 `live_event_digest_mismatch` / `feedback_case_digest_mismatch` / `record_hash_mismatch` / `action_mirror_missing`。
- 兼容性：本功能上线前已存在的 `human_review_actions` 行在库里没有镜像时记为 `coverage.legacy_unmirrored` 不报错（当前活库 actions=0，无 legacy）；曾被 `rollback_to` 审计移除的镜像 id 记 `rolled_back_by_store`。如果镜像 id 在审计里出现过但已从 ledger 消失且无回滚记录 → `action_mirror_missing`。

### 2.3 G3 级联

- undo：事件复原（原有）+ case tombstone + 草案 change_log 增补 + shadow 队列项回原状态 + undo 镜像；`cascade.error` 非空会显式返回（不静默）。
- `ShadowEvidenceStore.rollback_to`：ledger 保留 `index<=N`；queue 条目 `_ledger_head_index<=N`；queue_events `_ledger_head_index<=N`（锚定写入时的 ledger head；复核写入的状态锚定到复核镜像 index）；三份 backup + audit；篡改链拒绝。
- `/api/rollback` 反馈草案：`can_withdraw`（`origin in FEEDBACK_ORIGINS` 且未生效）或已 `withdrawn` → 200，撤回 case+草案并追加 withdraw 镜像；current 版本/规则不变；普通 pending 草案（无 feedback origin）仍 400；历史生效版本回滚逻辑不变。
- 注：`/api/rollback` 到历史生效版本（如 v0.8）仍然**不会**自动撤 v0.8 之后由复核/反馈产生的 case/草案（见 §5 缺口）。

## 3. 测试

新增 `tests/test_reviewloop_fix_r841.py`：**12 tests**（`test_g1_*` 3、`test_g2_*` 4、`test_g3_*` 2、`test_shadow_*` 3）。

| 套件 | 结果 |
|---|---|
| `tests/test_reviewloop_fix_r841.py` | **12 passed** |
| 相关旧测 25 个文件（review_loop_r788 / selfevo_api_r791 / server_api / shadow_evidence_store / shadow_e2e_loop_r759 / mainpath_orchestrator_r788 / alert_escalation / events / evolution_gate / evolution_miss / continuous_learning* / experience_dataset / evidence_gap_r831 / gui_refresh_r838 / gui_model_accuracy_r816 / gateway_wiring_r825 / usermodel_flow_r839 / router_fallback_r839 / bbox_fusion_r816 / gui*） | **298 passed, 2 skipped, 3 xfailed** |
| r831 gap 文件（EA-01/EA-02 转 pass 后） | 15 passed, 2 xfailed（EA-03/EA-04 仍 xfail） |
| 全量 `tests/`（含无关模块） | **2590 passed, 2 skipped, 3 xfailed, 1 failed**；唯一失败 `tests/test_prelabel_guard.py::test_prelabel_guard_self_test`（`validate_prelabel_manifest.self_test()` 报 “train_detector gate did not reject the candidate dataset”，属 prelabel 数据/清单区域，与本任务改动的文件无关；本轮修改前后两次全量均同一失败） |

测试契约变化（均为「旧断言编码了旧缺口」）：

- `reports/fusion/resident_optimizer/evidence_audit/test_evidence_gap_r831.py`：EA-01（篡改前缀回滚必须拒绝）、EA-02（同毫秒备份不撞名）两个 strict xfail **转成普通 pass**（删掉 xfail marker，测试函数保留）；EA-03/EA-04 仍 strict xfail。
- `tests/test_shadow_e2e_loop_r759.py::test_human_review_events_append_only_and_reload`：旧断言要求 `rollback_to(1)` 之后队列项/状态仍在（`closed`）；按 r841 G3 新语义改为队列项（ledger_index=3 超出截断点）与状态事件均被回卷（`q == []`, `ev == []`），其他断言不变。旧的 `queue_after`（回滚前）断言仍在 `test_persistence_reload_verify_queue_and_rollback` 中保持 `closed`。

复现：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -m pytest tests\test_reviewloop_fix_r841.py -q
.\.venv\Scripts\python.exe -m pytest tests\test_review_loop_r788.py tests\test_selfevo_api_r791.py tests\test_server_api.py tests\test_shadow_evidence_store.py tests\test_shadow_e2e_loop_r759.py tests\test_mainpath_orchestrator_r788.py tests\test_alert_escalation.py tests\test_events.py -q
.\.venv\Scripts\python.exe -m pytest reports\fusion\resident_optimizer\evidence_audit\test_evidence_gap_r831.py -q
.\.venv\Scripts\python.exe reports\fusion\resident_optimizer\flow_integration\reviewloop_fix_r841_probe.py
```

## 4. 产物

- 本报告 `reviewloop_fix_r841.md`
- 探针 `reviewloop_fix_r841_probe.py` + `reviewloop_fix_r841.json`（基于真实基线副本的端到端数字）
- 探针工作目录 `reviewloop_fix_r841_work/`（临时副本 + `tamper_probe_events.sqlite3`，可删）
- 测试输出：`reviewloop_fix_r841_pytest_new.txt`、`reviewloop_fix_r841_pytest_related.txt`、`reviewloop_fix_r841_pytest_full.txt`
- 新测试 `tests/test_reviewloop_fix_r841.py`（12 tests）

## 5. 仍有缺口 / 边界

1. **G4（P1）双轨仍未完全合一**：`HumanReviewLoop` 只在 `review_ledger` store 里**已经有该帧 run** 时才能把复核 verdict 同步到 shadow 队列项（按 `finding.mainpath.queue_id`）。生产主流程目前没有把 `MainpathOrchestrator` 的 snapshot 自动灌进 `reports/review_ledger`（r827/r838 的 audit→ledger / sync_review_to_alert 仍未合入 mainline）；本轮的探针/测试通过 `app.config["REVIEW_LOOP"].evidence_store.append_run(snapshot)` 播种。没有播种时，队列同步被跳过（`shadow_queue.skipped=queue_id_not_in_review_ledger_store`），但 EventStore 复核、case、草案、复核镜像仍全部工作。
2. **alert 状态未级联**：`AlertEscalationManager` 的 ack/resolve 与复核/undo 的同步（r838 `sync_review_to_alert`）不在本任务范围；undo 后告警不会退回 pending_ack。
3. **历史版本回滚不撤 case/草案**：`/api/rollback` 到已生效历史版本（如 v0.8）仍只回退 config + rules；之后由复核/反馈产生的 case/草案不会被撤回。本轮只实现了「反馈草案本身的 rollback=撤回」与 undo 级联。
4. **手动 `/api/feedback`**：不带 `review_id` 时仍不幂等（每次新 case + 新草案），与 r839 相同；带 `review_id` 或走自动桥时幂等。手动 feedback 的 `review_id` 没有与 `human_review_actions` 校验（可由调用方传任意字符串）。
5. **确认类 case**：confirm 的 case 进了 `memory/cases.json`（`review_action=confirm`，empty-spin，不计误报/混淆对）；若不希望确认类记录计入 `total_cases`，可在 `analyze_cases` 里按 `review_action=confirm` 单列（当前保留为审计记录，`total_cases` 会随 confirm 增加）。
6. **`review_ledger` 绑定用绝对路径**：`bindings.json` 存 `event_db` 与 `project_root`；整目录搬迁后需重新 `create_app`/构造（会重写绑定），或 `verify_ledger(event_db=新路径)` 显式覆盖。镜像记录本身不写绝对路径（除 case `input_path` 等既有字段）。
7. **live 数据不做迁移**：本功能之前已存在的 review 动作没有补镜像（当前活库 `human_review_actions=0`，无影响）；有旧数据的环境 verify 会把它们标为 `legacy_unmirrored` 而不报错。
8. **并发**：仍为单写者 SQLite + 文件锁原型；未测并发复核/并发 undo；`ensure_review_feedback` 与并发 submit 之间没有跨进程锁（`ShadowEvidenceStore._lock` 仅进程内）。
9. **其他 agent 并发改动**：`app/server.py` 仍有 gui-refresh/usermodel 等的未提交大 diff；本报告的行号是 2026-12-21 09:4x 快照。若 later 合并时冲突，以 §1.5 的关键字为准复核。`test_prelabel_guard_self_test` 的全量失败与本任务无关，未处理。
10. 本轮**不是 acceptance**：探针用的是真实基线副本 + 3 条合成复核（1 confirm / 1 reject / 1 change-types），不是独立专家复核或真实生产流量。
