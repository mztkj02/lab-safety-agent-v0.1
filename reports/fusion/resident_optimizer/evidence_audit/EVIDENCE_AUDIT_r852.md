# 常驻 evidence-audit · r852（2026-12-21 11:00）

> 本轮续 r831，复核主线 r841 的「复核/反馈进同一 hash 账本」新代码，并复测上轮 EA 项。
> 真实项目只读；HTTP 仅 Flask `test_client` 打临时副本；无网络、零活服务请求、未改源码/配置/版本、未 commit。不是验收结论。
> 原值：`audit_r852.json`（4528 B，sha256 `018051fa0df0c360021c7f78c24d21e1329249c059da67d3a2b9400c57ad6cd3`），可重跑 `audit_r852.py`。
> 当前源码 sha256 存于 JSON：`shadow_evidence_store.py e7526116…ecaa`、`human_review_loop.py 66a1adb5…1c86`、`self_evolution.py 454edc45…ddae`、`server.py 6682d875…3605`。HEAD 仍 `96b4c6a`，r841 是未提交工作区改动。

## 0. 结论（先看）

1. **上轮缺陷 EA-01/02 已被主线 r841 修复**：EA-01 篡改账本被拒且字节/队列/审计不变、不建备份；EA-02 固定同毫秒连续 3 次 rollback 生成 3 个不同备份，各自保存调用前完整快照。EA-01/02 的 strict xfail 标记由主线移除，非本轮改测试；本轮重跑 **`15 passed, 2 xfailed`**（只剩 EA-03/EA-04）。
2. **r841 正常路径 PASS**：临时项目 `confirm` 后，review mirror 是单条 hash 链 entry（`seq=0`、`prev_hash=GENESIS`、record_hash 可重算），`verify_evidence.ok=True`、`review_bindings.ok=True`（checked=1/review_mirrors=1/events_covered=1/actions_covered=1/errors=[]），`verify_audit.ok=True`，feedback API `evidence.ok=True`；篡改 mirror 的 `after_status` 在 index 0 报 `record_hash_mismatch`。
3. **新发现 EA-05（中高｜证据删除漏检）**：同时删最后一条 review mirror ledger 与 `store_audit.jsonl` 末尾 `review_mirror_appended` 行后，两个哈希链的剩余前缀都仍合法：`verify_evidence.ok=True`、`verify_audit.ok=True`、feedback API `evidence.ok=True`、ledger_records=0，但 `events.sqlite3` 的 `confirm` 仍生效。review 绑定以自身可被同步截尾的审计为依据，无外部锚点。
4. **新发现 EA-06（中｜伪造豁免可绕过）**：只删 mirror ledger 会报 `action_mirror_missing`；但在 audit 尾部追加一条伪造的 `ledger_rolled_back`（`removed_review_ids:[review_id]`）即可让 `verify_evidence.ok=True`、feedback API `evidence.ok=True`、coverage `rolled_back_by_store=1`，而 `verify_audit.ok=False`。根因：`verify_evidence()` 只返回 `verify_ledger()`，**不验 audit 链**，却信任 audit 里的回滚豁免。
5. **新发现 EA-07（中｜回滚失败但已改账本）**：`ShadowEvidenceStore.rollback_to(0)` 在队列 JSONL 第一行损坏时返回 `ok=False, error=queue_read_failed:…`，但 ledger 已被提前从 3 条截成 1 条、备份文件留在目录、queue_events 未动。回滚不是 all-or-nothing；调用方看到失败时账本实际已变。
6. **测试**：新增 `test_evidence_gap_r852.py` → **`3 passed, 3 xfailed`（0.61s）**，3 xfail 即 EA-05/06/07（strict）；r841/shadow/selfevo/server 相关 8 文件回归 **`89 passed, 2 skipped`（7.40s）**。无其他失败。
7. **边界**：narrow 保护基线 24 文件（`configs/strategy_current.json` + `versions/**` + `rules/**` + `memory/**`）hash 前后一致；`configs/fusion_sources.json` 等其他常驻可写文件不在本轮范围。仅写本目录，未 commit。

## 1. r841 改了什么、上轮 EA 项怎样了

- 主线 r841（08:39–09:10）加入 `record_review_case`、review/feedback mirrors、`verify_review_bindings`、队列退回；同时修 `ShadowEvidenceStore.rollback_to` 的 EA-01（`ledger_verify_failed`，不截断）与 EA-02（`stamp = 毫秒_uuid8`）。
- 主线改的是我们目录中的 `test_evidence_gap_r831.py`（08:54:15）：去掉 EA-01/02 的 `xfail` 与旧注释，断言保留；本轮未编辑该文件。重跑 10:55：**15 passed, 2 xfailed in 0.69s**（`pytest_gap_r852_on_mainline.txt`）。
- **EA-03 回滚 GUI 列表断链、EA-04 当前版文案仍 xfail**（主线 09:00 交接也承认仍开）。r799 其余低优项未在本轮重测/重复调查，沿用 r831：徽标/换行/预设文案仍在。
- r831 的 O-01（活性期内 risk_type 变化会新建告警）仍只是待定产品口径，非本轮重点。

### EA-01/02 复测细节（通过）

| 检查 | 实际 |
|---|---|
| EA-01：3 条 ledger 篡改 entry[1].frame_decision 后 `rollback_to(1)` | `verify_ledger.ok=False,first_bad=1`；rollback `ok=False,error=ledger_verify_failed`，返回 verify 仍 false |
| EA-01 副作用 | 篡改后的 ledger 文件字节未变，queue/queue_events 字节未变，`backup_dir` 未创建（修复前旧行为会返回 ok=True 并截断） |
| EA-02：时钟固定 `1700000000.123` 连续 `rollback_to(2)→(1)→(0)` | 3 次均 ok，备份路径 3 个互异；调用前状态为 3 条/3 条/2 条，三份备份分别为 3/3/2 行；第一份不被后续覆盖，最终 verify ledger/audit 均 ok |

## 2. r841 新证据绑定：正常路径 PASS

临时复制真实 `strategy_current.json`/规则文件到 `td/proj`，写入一条临时 report，`create_app(root).test_client()` 读取复核队列、POST confirm（reviewer 张三）。无网络。

| 项 | 实际 |
|---|---|
| mirror entry | n_records=1；`record_type=review_action_mirror_r841`，action=confirm，`review_id` 等于 confirm 响应 |
| 链 | `index=0, seq=0, prev_hash=64×0`；`record_hash==compute_record_hash(GENESIS, record)` |
| verify_evidence | `ok=True`；`review_bindings {ok:true, checked:1, review_mirrors:1, feedback_mirrors:0, events_covered:1, errors:[]}`；coverage `{actions_in_db:1, actions_covered:1, rolled_back_by_store:0, legacy_unmirrored:0, missing_mirrors:[]}` |
| 独立 audit | `verify_audit.ok=True`；feedback API `evidence.ok=True` |
| 改 mirror | 把 entry[0].record.after_status 改 spoofed → verify_evidence.ok=False，first_bad_index=0，errors 含 record_hash_mismatch |

> 新代码正常路径的独立复核通过；下面三个缺口都是**恶意/损坏文件级别的失败路径**，不是正常操作 bug。

## 3. 新缺口（strict xfail；源码未改）

### EA-05｜同时截尾两条链后，已确认的复核在证据里“消失”且全绿

**复现（临时项目）**：正常 confirm 后 ledger 1 条 mirror、audit 2 行（`ledger_entry_appended` 指向该 mirror、`review_mirror_appended` 带 review_id）。删除 ledger 最后一行（mirror），再删除 audit 末尾从 `review_mirror_appended` 起的那一行；两文件剩余前缀仍是合法 hash 链。

**实际**：ledger_records 0、review_mirrors 0、`verify_evidence=True`，`verify_audit=True`，feedback API `evidence.ok=True`；`review_bindings.note="no review/feedback mirror records in ledger"`（早退，未再查 DB）。同时 live `human_review_actions` 行仍是 `action=confirm, reviewer=张三, undone_at=""`，feedback records 里该确认仍 effective。**证据链无法证明该确认曾入账。**

**位置**：`src/shadow_evidence_store.py:352-412`（从 ledger/audit 自己推 ever_appended；空 mirrors 且无 ever_appended 时 410-412 早退）与 append-only 文件缺锚。

**建议**：在独立且不随 store 一起被截断的可信位置（EventStore 的行/表、受限权限 manifest、外部见证）锚定已确认复核的 mirror id/expected head；验证时发现“DB 有 effective action 但账本/审计均无记录”应 fail。只增加本地 audit 行不够，因为本地尾部也可以一起截。可把此当“local-file tamper-evidence without external witness”的已知限制写进说明，但不要对外笼统宣称“任何篡改都能检出”。**修优先级：中高（先与主线确认威胁模型；若验收要求证据可追溯，需修）。**

### EA-06｜`verify_evidence` 不验 audit 链，伪造 `ledger_rolled_back` 可豁免缺失 mirror

**复现**：confirm 后删 ledger mirror 最后一行；向 `store_audit.jsonl` 追加一行 `{"kind":"ledger_rolled_back","data":{"removed_review_ids":[review_id]},...}`（不需要正确 hash）。

**实际**：`verify_audit.ok=False`（伪造可被独立审计发现），但 `verify_evidence.ok=True`、`errors=[]`、feedback API `evidence.ok=True`；coverage 把该 action 归入 `rolled_back_by_store:1, missing_mirrors:[]`。即“回滚豁免”只读了 audit 行，未验证给予豁免的 audit 链。

**位置**：`src/human_review_loop.py:290-294`（verify_evidence 直接转 verify_ledger）、`verify_review_bindings` 393-408（读 audit 但不 verify_audit）；`feedback()` 802-812 也只取 verify_evidence。

**建议**：`verify_evidence` 内同时 `verify_audit()`，audit 链无效/读取异常即整体 `ok=False`；豁免须来自 hash 验证通过的 `ledger_rolled_back` 行。本轮不修，已留 strict xfail 回归。**修优先级：中（改动小，建议尽快）。**

### EA-07｜rollback_to 非原子：queue 读取失败时返回失败但 ledger 已截断

**复现**：3 条 human 帧 `append_run` 到临时 store；第 2 个队列项 mark `in_review`；把 `human_review_queue.jsonl` 第一行改 `NOT JSON`（中间行非可自动隔离的 tail）；调 `rollback_to(0)`。

**实际**：返回 `{ok:False, error:"queue_read_failed:corrupt JSONL at line 0: …"}`，但 ledger 已从 3 条截为 1 条，`ledger_bytes_unchanged=False`；`rollback_backups/ledger_before_rollback_…jsonl` 残留；queue_events 字节未变，队列仍坏；`verify_ledger().ok=True`（被截后的前缀本身合法）。调用者无法从返回值判断账本已变。

**位置**：`src/shadow_evidence_store.py:661-699`：先备份并 `os.replace` 写 ledger（666-685），之后才 `_read_lines(queue_path…)`（695-699）并可能 return error。

**建议**：在任何落盘改动前先读取并验证 ledger、queue、queue_events，准备好全部新字节/备份；失败直接返回且不写；写入阶段异常要恢复旧字节。补“queue 中间行损坏时 rollback 返回 False 且 ledger/queue 字节不变”的回归（现有 r841 只测正常回滚与 ledger 篡改）。**修优先级：中。**

## 4. 测试与产物

| 文件 | 说明 |
|---|---|
| `audit_r852.py` / `audit_r852.json` | 可重跑离线探针与原始值；JSON sha256 `018051fa…6cd3`，4528 B |
| `test_evidence_gap_r852.py` | 3 个通过守卫（正路径 mirror 链；EA-01 修复；EA-02 修复）+ 3 个 strict xfail（EA-05/06/07） |
| `pytest_gap_r852.txt` | 新文件 pytest 输出：`3 passed, 3 xfailed in 0.61s` |
| `pytest_gap_r852_on_mainline.txt` | r831 旧文件在 r841 代码上的重跑：`15 passed, 2 xfailed in 0.69s` |
| `pytest_regression_r852.txt` | 8 文件回归：reviewloop_fix_r841、shadow_evidence_store、alert_escalation、mainpath_orchestrator_r788、selfevo_api_r791、server_api、shadow_e2e_loop_r759、review_loop_r788 → `89 passed, 2 skipped in 7.40s` |

**边界与保护**：本轮仅在该目录新增文件/更新 STATUS，未改 `src/app/ui/tests/configs/versions/rules/memory`；未 commit。24 个 narrow 保护文件 hash 在 `audit_r852.py` 运行前后相等（`after_changed=[]`）；`configs/fusion_sources.json` 等被其他常驻并发改的文件不在该 narrow 范围。API POST 仅发生在每个 `tempfile.TemporaryDirectory()` 下的临时副本（结束自动清理）。**未重做真浏览器验证**；r799 GUI 项只沿用 r831 结论与 xfail 状态。

## 5. 建议下一步（按可修性/影响）

1. 主线：EA-06（小改：verify_evidence 验 audit 链并失败关闭）→ EA-07（rollback 全有或全无）→ EA-05（需定威胁模型和外部锚点，别只加本地文件）。
2. EA-03（回滚 GUI 基线条目）仍是最直接用户可见缺口；EA-04 文案低优。
3. 若修复落地，把本文件对应 strict xfail 改为普通断言重跑；不要只改标记不看实际失败信息。
