# 常驻 evidence-audit · r900（2026-12-21 20:05）

> 本轮对象：r880 之后主线新接入的 **r884 在线总装**（`src/mainpath_wiring_r884.py`、server `/api/analyze` 的 run 级 review_ledger 记录 + `AlertDebouncer` 告警候选）。补它的证据链/回滚缺口测试。
> 全部用 `create_app(tmp_path)` + fake pipeline payload（不发模型请求/无网络）。真实项目只读；不碰 `configs/versions/rules/memory`、不 commit、不访问活服务。
> 原始值：`audit_r900.json`（12187 B，sha256 `bc6360b2ffcb1d71d8de1c8852ed94abfe385acc7f3c6b07dcb50a0262105244`），可重跑 `audit_r900.py`。
> 现行代码（工作区，HEAD 仍 `9ad232a`）：`src/mainpath_wiring_r884.py` sha256 `a3a3714c…6326`（18:12）、`app/server.py` `db1f2196…56d4`（19:09）、`ui/index.html` `ea4f0624…1b3d`（18:55）；`src/shadow_evidence_store.py` 仍 `e7526116…ecaa`（08:59）、`src/human_review_loop.py` 仍 `66a1adb5…1c86`（08:57）。

## 0. 结论（先看）

1. **在线 run 级账本正常路径 PASS**：临时项目 fake pipeline 连续两次 `auto_candidate`（同 `camera_id=cam-x`）→ 第 1 帧 streak=1 不 alert，第 2 帧 streak=2 `alert_triggered=true`、`alert_status=pending_human_confirmation`，产生 `ALERT-fb086e…`；ledger 两条 `analysis_run_r884` 的 `prev_hash→record_hash` 逐条重算通过；`/api/evidence/verify` → `ok=true,n_records=2,errors=[]`；ledger 的 `alert.alert_id` 与 `alerts.jsonl` 的 id 一致。
2. **新发现 EA-08（中高｜告警证据不在哈希链内）**：改写 `reports/alerts_r884/alerts.jsonl` 的 `risk_types→["forged_risk"]`、`status→confirmed_by_tamper`、`confirmed→true` 后，`/api/alerts` 原样返回伪造“已确认”；`/api/evidence/verify` 仍 **`ok=true,n_records=2,errors=[]`**。删除唯一触发告警行后 `/api/alerts` count=0，verify 仍 ok=true；ledger 里仍留着 `alert_id`/`triggered=true`。**告警候选的展示字段没有受 hash 链保护，也无交叉校验。**
3. **新发现 EA-09（中高｜证据回滚不回卷在线告警状态）**：2 条 run 触发告警后 `ShadowEvidenceStore.rollback_to(0)` → `ok=true, kept=1`、`/api/evidence/verify ok=true,n=1`；但 `alerts.jsonl` 仍 1 条、`state.json` 的 cam-x 仍 `streak=2, alert_active=true, active_alert_id=ALERT-…`。再提交一张新报告（新 report_id）→ `consecutive_auto_frames=3, alert_triggered=false, alert_active=true`，**沿用已被回滚掉的触发 alert id**；新 ledger index=1 仍引用该 stale alert，verify 仍 ok=true/n=2。**回滚不完整，重放后状态错。**
4. **新发现 EA-10（中高｜verify 自动“治好”坏尾并报告 ok，read_only GET 会改账本）**：把 ledger 最后一行截断成坏 JSON 后 `GET /api/evidence/verify`：HTTP 200、`ok=true,n_records=1,errors=[],read_only=true`，但 `store_recovery.torn_tail_recovered=true`；ledger 字节 **2507→1678**（2 行→1 行），并生成 `quarantine/ledger_torn_…log`（827 B）；第二次 GET 返回 ok=true、recovery=false。**声明只读的 verify 把损坏尾隔离并重写账本，同时以 ok=true 隐藏证据缺失。**
5. **观察 O-02（低优/易误读）**：若 ledger 前缀已被篡改，再 `/api/analyze` 的 `evidence_ledger.ok=true`（append 成功、index=1），但 `/api/evidence/verify` 会 `ok=false,first_bad_index=0`。`evidence_ledger.ok` 只是“追加成功”，不是“全链有效”；当前 UI grep 未见 `/api/evidence/verify` 或 `evidence_ledger` 消费者，不能把它当证据校验。
6. **测试**：新 `test_evidence_gap_r900.py` → **`1 passed, 4 xfailed`（1.97s）**（strict；1 pass 是正常在线链，4 xfail 即 EA-08×2、EA-09、EA-10）。本轮相关套件 r831/r852/r900 + r884 wiring + shadow_store + reviewloop_fix_r841 + selfevo_api_r791 → **`83 passed, 7 xfailed`（15.48s）**（7 xfail = EA-05/06/07 + EA-08×2 + EA-09 + EA-10）。
7. **边界**：本轮只写 `evidence_audit/`。`audit_r900.json` 的 8 个受保护关键文件 hash 前后 `unchanged=true`；全部 Flask POST 都在临时项目 temp 目录；未 commit。r880 的 GUI 低优闭环结论不受影响；r870 EA-06/07 补丁仍未合入；没有新排期冲突。

## 1. 背景：r880 后新增的在线主链

- r884 把判官三态、`analysis_failed` 伪 finding、告警防抖 `AlertDebouncer` 接进 `/api/analyze`（server 约 3714–3838），并把每次分析的一条 `analysis_run_r884` 记录追加进 `review_loop.evidence_store` 同一 `review_ledger/ledger.jsonl` 哈希链；`GET /api/evidence/verify` 只读诊断；`GET /api/alerts` 展示 `reports/alerts_r884/{state.json,alerts.jsonl}`。
- 当前 server `/api/analyze` 默认 `camera_id = request.form.get("camera_id", "").strip() or "default"`；`flow-integration` r891 已另报 default 跨图共用 streak 与未共享锁的 P1，本轮**不重复**，全部测试显式传 `camera_id="cam-x"`。
- `AlertDebouncer`：state per camera `streak/alert_active/active_alert_id/last_report_id`；达阈值写一条 `alerts.jsonl` `pending_human_confirmation` 候选；`alerts.jsonl` 是普通 append 文件，不在 `ledger.jsonl` hash 链；ledger 的 `alert` 摘要仅 `{alert_active,alert_id,alert_triggered,consecutive_auto_frames,required_frames,shadow_only}`，**无 alert row digest/ledger record hash 字段**；alerts row keys 也无 `record_hash`/`ledger_index`。

## 2. 正常路径（PASS）

临时项目复制自 `tests/test_wiring_mainpath_r884.py::_project`（ui/configs/versions/memory/rules/data），`create_app(proj)` 后 `PIPELINE_POOL = _FakePool(_api_payload([REAGENT_AUTO]))`，`client.post('/api/analyze', multipart, camera_id='cam-x')`：

| 项 | 实际 |
|---|---|
| 第 1 次 `/api/analyze` | `ok=true, decision=auto_candidate`；alert `active=false, triggered=false, streak=1`；evidence_ledger `{ok:true,index:0,prev_hash:64×0,record_type:analysis_run_r884}` |
| 第 2 次 | `decision=auto_candidate`；alert `active=true, triggered=true, alert_id=ALERT-fb086e0346f5, streak=2, required_frames=2, alert_status=pending_human_confirmation`；evidence_ledger index=1，prev 接 index0 |
| ledger 链 | 两条 `analysis_run_r884`，`index=seq=0/1`，`prev_hash` 首条为 64×0、第二条等于前条 record_hash，两条 `record_hash==compute_record_hash(prev, record)` 均 true；head `4a5268cb…2444` |
| verify 接口 | `ok=true,n_records=2,first_bad_index=null,errors=[],read_only=true,store_recovery.torn_tail_recovered=false,valid_lines=2` |
| 告警 | `/api/alerts count=1`；row `{alert_id:ALERT-fb086e0346f5, camera_id:cam-x, report_id:20261221_200147_219416_shot, risk_types:[reagent_management], status:pending_human_confirmation, confirmed:false, auto_confirm:false, shadow_only:true}`；ledger alert_id 相同，triggered=true/active=true |

> 结论：正常在线追加/verify/两帧防抖链路接线正确；下面 EA-08/09/10 都是**篡改/回滚/损坏路径**的证据完整性问题。

## 3. 新缺口（strict xfail，未改主线）

### EA-08｜告警证据可被任意改写/删除，verify 仍全绿

**复现 A（篡改）**：临时项目两帧触发后，把 `reports/alerts_r884/alerts.jsonl` 唯一行改为 `risk_types=["forged_risk"]`, `status="confirmed_by_tamper"`, `confirmed=true`。

- `/api/alerts` 原样返回该行（`confirmed=true, risk_types=[forged_risk], status=confirmed_by_tamper, alert_id` 原 id）。
- `/api/evidence/verify`：`ok=true,n_records=2,errors=[]`。
- ledger 仍为原 hash 链、run record 的 `alert` 只有旧 id/触发计数，无 `risk_types/status/confirmed` 可交叉核对副本，也无 alert row digest。

**复现 B（删除）**：清空 `alerts.jsonl`（或删唯一行）后 `/api/alerts count=0`，但 `/api/evidence/verify` 仍 `ok=true,n_records=2`；ledger 最后一条 run record 仍 `alert_triggered=true, alert_id=ALERT-…`，触发证据在但告警对象“消失”。

**影响**：shadow alert 的 `pending_human_confirmation / confirmed=false / shadow_only=true` 保护仅靠普通文件；有本地文件写权限者能把它伪造成“confirmed”或改风险类型/删除，而证据审计接口报 ok。**不是自动确认漏洞（no API write endpoint），但是真实的证据链完整性与追溯缺口。**

**位置/建议**：`src/mainpath_wiring_r884.py` AlertDebouncer.observe（写 alerts.jsonl ≈575-594）与 `build_run_record`（896-938）；server `/api/evidence/verify`（3857-3880）。建议：(a) 告警记录本身通过 `append_mirror_record`/同链追加受 hash 保护，或至少把 alert row canonical JSON 的 sha256 + ledger index 写入触发 run record；(b) `/api/evidence/verify` 增加“每个 triggered alert_id 必须有匹配且 digest 一致的 alert 记录/不能多出未入账 confirmed”检查；(c) 若保持 alerts.jsonl 展示用，可每次从受保护 ledger 重建/校验它，别让展示绕过 verify。**严重度：中高（需本地文件写权限；会直接伪造“已确认”呈现）。**

### EA-09｜证据回滚只截 ledger，不回卷 AlertDebouncer/告警文件

**复现**：临时项目两帧同 cam-x auto（ledger index0/1；第二帧触发 `ALERT-baeeff50f3ea`）。调用 `store.rollback_to(0)`。

| 时点 | 实际 |
|---|---|
| rollback 返回 | `ok=true, kept=1`；`/api/evidence/verify ok=true,n_records=1` |
| rollback 后 alerts/state | `/api/alerts count=1`；`state.json.cameras.cam-x = {streak:2, alert_active:true, active_alert_id:ALERT-baeeff50f3ea, last_report_id:<已回滚的报告>, last_decision:auto_candidate, last_ts:...}` |
| 回滚后新提交一张报告（同 cam-x、新 report_id） | `decision=auto_candidate`, ledger index=1；alert `{consecutive_auto_frames:3, alert_triggered:false, alert_triggered_this_frame:false, alert_active:true, alert_id:ALERT-baeeff50f3ea}` |
| 新 ledger | index0 的报告是回滚后保留；index1 的新报告只写 `alert_active:true, alert_id:旧id, triggered:false`，**被回滚掉的触发 run 已不在链上**；verify ok=true,n=2，`/api/alerts count=1` |

**影响**：回滚后“当前 ledger 无法重放/解释当前告警状态”：state 仍像第 2 帧刚触发，新报告被计成 streak 3 且不再触发新告警；证据链与告警状态不一致。若回滚意图是回到触发前，必须同步清掉后置 alert rows/state 或使之后帧按重置后重新累计。

**位置/建议**：`src/shadow_evidence_store.py:643-728`（只回 ledger/queue/queue_events）与 `src/mainpath_wiring_r884.py:468-619`（独立 state.json/alerts.jsonl）。建议让 AlertDebouncer 状态可从 ledger 重建，或在 store rollback 回调/同一恢复流程中回卷 alerts/state（按触发 run 的 ledger index/report_id），或先禁止 rollback 跨过 triggered alert 并在响应中明确列出需人工清理的 alert id。**严重度：中高。**

### EA-10｜`GET /api/evidence/verify` 把损坏尾隔离后返回 ok=true；标称 read_only 却有写副作用

**复现**：临时项目两帧 auto 产生 2 行 ledger；把最后一行截断成非法 JSON（2507 B）→ `GET /api/evidence/verify`。

| 项 | 实际 |
|---|---|
| HTTP / body | 200；`ok=true, n_records=1, first_bad_index=null, errors=[], read_only=true` |
| store_recovery | `torn_tail_recovered=true, bytes=2507, torn_error=JSONDecodeError…, valid_lines=1` |
| 文件副作用 | `ledger.jsonl` 从 **2507 B（2 行）变成 1678 B（1 行）**，hash 改变；产生 `quarantine/ledger_torn_1797854507919.log`（827 B） |
| 第二次 GET | `ok=true,n_records=1,store_recovery.torn_tail_recovered=false`（恢复标记消失） |

**原因**：`ShadowEvidenceStore.verify_ledger` 第 304 行 `load_ledger(recover_tail=True)`；`/api/evidence/verify` route 自称 `read_only: True` 并调用 `review_loop.verify_evidence()`；verify 自动恢复把证据缺失降级成 ok。隔离文件确实保留了原始坏尾字节（未丢），但接口不把这次恢复视为需要人工/失败，且改写账本违背 read_only。合法的“直接删最后一行”更是没有 recovery 标记、verify 仍 ok=true（EA-05 同类，在线 run record 也受影响）。

**位置/建议**：`src/shadow_evidence_store.py:301-336`、`app/server.py:3857-3880`。至少 verify 路径应 `load_ledger(recover_tail=False)`（只读，不修），坏尾直接 `ok=false` 并返回错误/隔离位置；若确需恢复，放到显式修复 API，不放在 GET verify，且响应不能同时 ok=true 掩盖丢记录。**严重度：中高。**

### 观察 O-02｜`evidence_ledger.ok` 只是“追加成功”，不等价于账本有效

若已有 ledger 第 0 条被篡改（decision→tampered），再提交新的 `/api/analyze`：HTTP payload `ok=true`、`evidence_ledger={ok:true,index:1,prev_hash:<tampered head>,…}`；但 `/api/evidence/verify` 随后返回 `ok=false,first_bad_index=0,n_records=2`。`append_run_evidence` 是向（可能已损坏的）链续写而非先全链校验；UI 当前无 evidence verify 消费者（grep `evidence_ledger|evidence/verify` 无命中）。建议 UI/响应不要把 `evidence_ledger.ok` 展示成“证据链已校验”，若要强保证应在追加前 verify 或 mark stale。**低优/文档口径，未单列 xfail。**

## 4. 测试与产物

| 文件 | 内容/结果 |
|---|---|
| `audit_r900.py` / `audit_r900.json` / `audit_r900_stdout.txt` | 上述正路径+EA-08/09/10+O-02 的可重跑值；JSON 12187 B，sha256 `bc6360b2…05244` |
| `test_evidence_gap_r900.py` | 新 5 条：`test_online_two_frame_alert_and_run_ledger_chain_positive` 通过；`test_alert_record_tamper…`、`test_deleted_alert_record…`、`test_evidence_rollback_also_rewinds_online_alert_state`、`test_evidence_verify_does_not_silently_recover_corrupt_ledger_tail` 四条 strict xfail |
| `pytest_gap_r900.txt` | 新文件：`1 passed, 4 xfailed in 1.97s` |
| `pytest_regression_r900.txt` | r831+r852+r900 + `tests/test_wiring_mainpath_r884.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` + `test_selfevo_api_r791.py` → **83 passed, 7 xfailed in 15.48s** |

**保护/边界**：`audit_r900.json.protected_state.unchanged=true`（8 个关键源码/规则文件 hash 前后：mainpath_wiring、server、ui、shadow_store、human_review_loop、self_evolution、strategy_current、rules）；测试只在 `tmp_path` 临时项目写 report/ledger/alerts；无模型/无网络（fake pool）。HEAD 仍 `9ad232a`，工作区有大量其他轮的未提交改动，本轮未 commit、未改其文件。r880 GUI 低优闭环、r852 EA-05/06/07、r870 未合入补丁保持原状。

## 5. 建议下一步（给主线/lead）

1. **EA-08**：把 alert record 纳入 hash 链或至少 digest+ledger index 写入触发 run record，并让 `/api/evidence/verify` 交叉校验触发告警与 alerts.jsonl；否则展示可伪造 confirmed、证据链不完整。
2. **EA-09**：定义证据回滚全流程：ledger rollback 必须同步回卷 AlertDebouncer state/alerts（按 ledger index/report），或明确禁止跨告警回滚并给出人工清理；加“rollback 后新分析重新从 streak 1 开始”的回归。
3. **EA-10**：verify 路径不要 `recover_tail=True`；GET 保持只读，坏尾直接失败；显式恢复放独立操作。顺带处理 EA-05 的尾部无锚 truncation（外部锚点/threat model）。
4. **EA-06/07** 的 r870 补丁仍未合入（`proposed_ea06_ea07_r870.diff`，`git apply --check` 需按当前源 hash 重核）；本轮 verifier 仍然沿用未打补丁代码。UI 若要展示证据链，先接 `/api/evidence/verify` 并展示 `store_recovery`/`audit`，不要只读 `evidence_ledger.ok`。
