# 常驻 evidence-audit · r920（2026-12-22 02:05）

> 本轮：主线在 01:50–01:55 落地了 r896 的 P2 存储修复（当前 HEAD `fc97d37`，其工作区又有未提交改动）。**重跑后 EA-07、EA-10 已修复**；**EA-05/06/08/09 仍开**。报告所有值均来自 temp 项目和 fake pipeline pool；无模型/无网络/未碰活服务；本轮只移除自己测试文件中两个过期 strict xfail 并补一个 no-quarantine 断言，未改主线代码、未 commit。
> 原值：`audit_r920.json`（4322 B，sha256 `c4e16090fb155142beed6bf767224e16ad7623d29aad4baf6e13da7fa66a1dc7`），可重跑 `audit_r920.py`。

## 0. 结论（先看）

1. **EA-07 已修（r852 strict xfail → 普通通过）**：`ShadowEvidenceStore.rollback_to` 现在(queue 读取失败时)先读后写。3 条 ledger + 第 2 队列状态 `in_review`，把 `human_review_queue.jsonl` 第一行改坏后 `rollback_to(0)` → `ok=False, error="queue_read_failed:corrupt JSONL at line 0: …"`；**ledger 字节不变（仍 3 行）、queue_events 字节不变、坏 queue 不被改、backup_dir 不创建**，之后 `verify_ledger(verify_bindings=False).ok=True`。`test_evidence_gap_r852.py::test_shadow_rollback_queue_read_failure_leaves_ledger_unchanged` 已去掉 xfail，现为 PASS。
2. **EA-10 已修（r900 strict xfail → 普通通过）**：`ShadowEvidenceStore.verify_ledger` 默认改为 `recover_tail=False`。2 行 ledger 最后一行截断成坏 JSON（2537 B）后 `GET /api/evidence/verify` → HTTP 200、**`ok=False`**、`error="corrupt JSONL at line 1: Invalid control character at: line 1 column 837 (char 836)"`、`read_only=true`；**ledger 长度前后 2537→2537 B（2 行不变）**，无 quarantine 文件创建，第二次 GET 仍 `ok=False`。`test_evidence_gap_r900.py::test_evidence_verify_does_not_silently_recover_corrupt_ledger_tail` 已去掉 xfail（另加无 quarantine 断言），现为 PASS。显式 `load_ledger(recover_tail=True)` 的 legacy 恢复语义仍在，仅默认/verify 路径改为失败关闭。
3. **EA-08 仍开（2 个 strict xfail）**：两帧独立内容触发后，篡改 `reports/alerts_r884/alerts.jsonl` 的 `risk_types→["forged_risk"], status→confirmed_by_tamper, confirmed→true` → `/api/alerts` 原样返回伪造“已确认”；`/api/evidence/verify` 仍 **`ok=true,n_records=2,errors=[]`**；删除 alert 行后 `/api/alerts count=0`，verify 仍 ok=true,n=2，而 ledger 还有 `alert_triggered=true, alert_id=ALERT-8384ab2cb62f`。告警记录仍未进 hash 链、无 digest 交叉绑定。告警行/ledger 的 `notification` 字段新增不影响此结论。
4. **EA-09 仍开（strict xfail）**：两帧独立内容触发 `ALERT-65905a924ee7` 后 `rollback_to(0)` → ok=true,kept=1、verify ok=true,n=1；但 `/api/alerts count=1`、state cam-x 仍 `{streak:2, alert_active:true, active_alert_id:ALERT-65905a924ee7}`。再提交不同字节新帧 → alert `{consecutive_auto_frames:3, alert_active:true, alert_triggered:false, alert_id:ALERT-65905a924ee7}`（沿用被回滚的旧 id），verify ok=true,n=2。证据回滚仍不回卷 AlertDebouncer 状态/告警文件。
5. **EA-05/06 仍开（strict xfail）**：`verify_evidence` 仍只走 verify_ledger、不验 audit 链；双链同尾截断仍全绿。`shadow_evidence_store.py` 已更新到 `912376d9…c97a`，之前 r870 的 `proposed_ea06_ea07_r870.diff` **对当前文件 `git apply --check` 失败**（hunk 上下文变了）；EA-07 已被主线修复，EA-06 仍需按新代码重做 patch。此为历史产物，保留不改。
6. **测试**：本轮缺口 3 文件（r831/r852/r900）→ **`24 passed, 5 xfailed in 2.35s`**（`pytest_gap_r920.txt`）；扩展回归 11 文件（加 debounce r895、cacheguard r895、wiring r884、shadow store、reviewloop r841、selfevo r791、w05/w3 shadow 新测试）→ **`126 passed, 5 xfailed in 13.96s`**（`pytest_regression_r920.txt`）。5 xfail = EA-05, EA-06, EA-08×2, EA-09；**不再有 EA-07、EA-10**。

## 1. 最新代码快照与本轮改动

- HEAD `fc97d37`（r896 round2 → retrospective commits），工作区仍在被其他修复轮并发修改；`audit_r920.py` 执行期间 9 个被监视文件 hash 未变（`unchanged_during_script=true`）。
- 审计快照（`audit_r920.json.source_sha256`）：`src/shadow_evidence_store.py 912376d91764…c97a`（01:52:54，50402 B，较 r910 的 e752… 已变）、`src/human_review_loop.py 63e717c33ec7…4b28`（01:54:37，44139 B）、`src/mainpath_wiring_r884.py aff900a1ae64…1b89`（01:50:51，61952 B）、`src/mainpath_orchestrator_r788.py df22b409…6dc`（未变）、`src/alert_escalation.py 3e0f852e…6e2`、`app/server.py 305d5b4c72fc…86ea`（02:00:55）、`ui/index.html b68136c9f862…7d28`（02:01:42 快照）。之后 ui 又被并发改到 `5a969831…`（非本轮）；`configs/strategy_current.json`、`rules/lab_safety_rules.json` 与 r900 同。
- **本轮测试改动**（仅 evidence_audit 自己的文件）：
  - `test_evidence_gap_r852.py`：删掉 EA-07 的 `@pytest.mark.xfail(strict=True,...)`，其余断言原样保留，加注释“r920: EA-07 fixed in working tree … was strict xfail in r852”。文件头只写剩 EA-05/06。
  - `test_evidence_gap_r900.py`：删掉 EA-10 的 `@pytest.mark.xfail`，保留 `ok is False`、`ledger bytes == corrupted` 断言并加 `quarantine` 无文件断言；文件头更新只剩 EA-08/09。
  - `test_evidence_gap_r831.py` 未再改；`audit_r910.*`/`audit_r900.*`/旧报告保留历史，不改。

## 2. 修复的验证细节（为什么本次算 PASS）

### EA-07 · queue 读取失败不产生任何变更（PASS）

| 检查（`audit_r920.json.EA07_fixed`） | 实际 |
|---|---|
| `rollback_to(0)` 返回 | `ok=false, error="queue_read_failed:corrupt JSONL at line 0: Expecting value: line 1 column 1 (char 0)"` |
| ledger | 字节不变；仍 3 行；`verify_ledger(verify_bindings=False).ok=true` |
| queue / queue_events | 坏 queue 文件字节不变；queue_events 字节不变 |
| 备份/副作用 | `backup_dir_exists=false, backup_files=[]`（读 queue 失败发生在前，没创建任何备份） |

> 与 r910 的差异来自主线新增“先预读 queue/queue_events 再备份/写 ledger”；`rollback_to` 仍加 `_exclusive_store_lock` 与 `_lock`。本轮不重复测试全部并发锁，仅验证该失败路径。主测试原 strict xfail 现在普通断言通过，可长期作回归。

### EA-10 · verify 不再自动恢复坏尾（PASS）

| 检查（`audit_r920.json.EA10_fixed`） | 实际 |
|---|---|
| 触发 | 2 条 `analysis_run_r884` 的 ledger，最后一行截半（2537 B） |
| `GET /api/evidence/verify` | HTTP 200；`ok=false`；`error="corrupt JSONL at line 1: Invalid control character at: line 1 column 837 (char 836)"`；`n_records=null`；`read_only=true` |
| ledger 副作用 | 字节 unchanged（2537→2537 B），仍 2 行；quarantine 目录无文件 |
| 第二次 GET | 仍 `ok=false`（不会像旧版第二次变 ok=true） |

> 原因：`verify_ledger(... recover_tail: bool = False)` 新默认；`verify_evidence()` 仍只传 event_db 用默认。坏尾现在作为证据交给调用方，不再被悄悄隔离/重写；这正是 r900 建议。EA-05 的“合法前缀尾部删除”及 audit 双链截断仍需外部锚点，故 EA-05/06 仍 xfail。

### EA-08/09（仍开）本轮原始值

- **EA-08 tamper**：篡改后 served `{alert_id:ALERT-8384ab2cb62f, risk_types:[forged_risk], status:confirmed_by_tamper, confirmed:true, auto_confirm:false, shadow_only:true}`；verify `{ok:true,n_records:2,errors:[]}`；ledger alert `{alert_active:true, alert_id:ALERT-8384ab2cb62f, alert_triggered:true, consecutive_auto_frames:2, notification:null, required_frames:2, shadow_only:true}`。**删除唯一 alert 行**后 `/api/alerts count=0`、verify `{ok:true,n_records:2}`。结论同 r900：把 alert row 纳入账本/摘要并让 verify 交叉核对，当前 `content_hash` 是图片哈希不是告警记录签名。
- **EA-09 rollback**：`rollback_to(0)` → `{ok:true,kept:1}`；verify after rollback `{ok:true,n_records:1}`；alerts count=1；state `{streak:2, alert_active:true, active_alert_id:ALERT-65905a924ee7, last_report_id:20261222_020130_461161_shot,…}`；新帧（不同 content bytes）后 alert `{alert_active:true, alert_triggered:false, alert_id:ALERT-65905a924ee7, consecutive_auto_frames:3}`；verify after new `{ok:true,n_records:2}`。结论同 r900：证据 ledger 回滚必须同步回卷 AlertDebouncer state/alerts，或禁止跨过 triggered alert 的 rollback 并要求人工处理。

## 3. 测试清单与保护边界

| 文件 | 内容 |
|---|---|
| `audit_r920.py` / `audit_r920.json` / `audit_r920_stdout.txt` | 上表值；JSON 4322 B，sha256 `c4e16090…1dc7` |
| `pytest_gap_r920.txt` | r831 + r852 + r900：**24 passed, 5 xfailed in 2.35s** |
| `pytest_regression_r920.txt` | 上述3 + `test_debounce_r895.py` + `test_orchestrator_cacheguard_r895.py` + `test_wiring_mainpath_r884.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` + `test_selfevo_api_r791.py` + `test_fix_w3_shadow_r896.py` + `test_p2_audit_w3_shadow_r896.py` → **126 passed, 5 xfailed in 13.96s** |

**边界**：所有 app 测试用 `create_app(tmp_path)` + fake pipeline pool（无模型/无网络），store 测试用 `tmp_path`；真实 `configs/versions/rules/memory`、`src/app/ui` 未被本轮写；`audit_r920.json.protected_state.unchanged_during_script=true`（9 文件）。HEAD `fc97d37`，工作区大量主线/其他修复轮未提交改动，本轮未 commit。验证对象是并发修复中的工作区快照（shadow store/human loop 在 01:52–01:54 的 P2 版本）；**快照后其他修复轮又改了 human_review_loop（02:04:53，c660bfb2…）与 ui；02:05 用新 human_review_loop 重跑三份 gap 测试仍为 24 passed, 5 xfailed（同一 5 条）**，verify_evidence 未变。若之后主线再改 `verify_ledger`/`rollback_to`/`mainpath_wiring`，重跑 `audit_r920.py` 与上述 pytest。

## 4. 剩余与下一步

1. **EA-05**（双链同尾截断，需外部锚点）仍开；**EA-06**（verify 不验 audit 链、伪造 `ledger_rolled_back` 豁免）仍开；**EA-08**（告警文件不在 hash 链/无绑定）仍开×2；**EA-09**（ledger rollback 不回卷告警 state）仍开。5 xfail 之外无已知失败。
2. **更新 r870 补丁**：旧 `proposed_ea06_ea07_r870.diff` 因 `shadow_evidence_store.py` 改动已不适用（`git apply --check` fail）；EA-07 已被主线修，不需要该补丁的 EA-07 部分；若 lead 还要，只需按新 `verify_ledger`（当前 389-433 行）重做 EA-06 的 verify_audit 检查。r920 本轮不生成新 patch。
3. 重启过的新会话/主会话仍在并发修 P2/P1；本报告只代表 02:01 快照。r910 的 r895/r896 防抖结论（不同内容才计帧；同内容 duplicate 不计）仍未变，且 r920 的 `test_evidence_gap_r900.py` 已使用独立字节。
