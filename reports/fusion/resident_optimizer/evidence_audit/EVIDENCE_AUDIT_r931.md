# 常驻 evidence-audit · r931（2026-12-22 07:45）

> 本轮：修复 r930 新缺口 **EA-11**（alert 绑定只查 ledger 引用的 alert_id，多出的未引用伪造行仍被 `/api/alerts` 标为 trusted/confirmed，`/api/evidence/verify` 仍 ok）。时间盒 15 分钟；最小改 `src/shadow_evidence_store.py` + `app/server.py`，未改 `ui/index.html`；未 commit、未重启、未删数据；无模型/无网络，全部 temp 项目 + fake pool + Flask test_client。
>
> 证据：`audit_r931.py/.json/.txt`（json 5195 B，sha256 `acf41b344553e975d61817936a9c2039ac8891a984d9d04675234a8b15fd7a39`）、`pytest_gap_r931_after.txt`、`pytest_regression_r931.txt`、`pytest_alerts_server_r931.txt`、`pytest_evidence_r931_final.txt`。`audit_r931.py` 由 `audit_r930.py` 复制并只改输出名/说明，测试场景未放宽。

## 0. 结论

**EA-11 fixed。** r930 的 2 个 strict xfail 已转普通断言并 PASS；证据相关测试现在 0 xfail；正常触发告警仍 trusted，r921 的被引用行 tamper 防护仍有效。

| 项目 | r930 基线 | r931 修后 |
|---|---|---|
| `test_evidence_gap_r930.py` | 2 xfailed（append 未引用 forged row；无 ledger 的 preseeded forged row） | **2 passed in 2.38s** |
| r930 的 11 文件回归 | 139 passed, 2 xfailed in 15.53s | **141 passed in 15.47s（0 xfailed）** |
| 12 个原证据回归文件 + r930 | — | **135 passed in 15.14s** |
| server/alerts/pipeline 8 文件 | — | **103 passed in 9.52s** |
| `audit_r931.json` EA-11 A: append | `count=2, evidence_ok=true, forged trusted=true/confirmed=true, verify.ok=true` | `after_count=2, evidence_ok=false, alert_bindings={ok:false,checked:1,referenced:1,errors:[alert_unreferenced]}, forged status=invalid_evidence, confirmed=false, verified=false, trusted=false, invalid=true, not_trusted=true; valid row trusted=true; verify.ok=false, feedback.evidence.ok=false` |
| `audit_r931.json` EA-11 B: preseeded | `count=1, evidence_ok=true, forged trusted=true/confirmed=true, verify.ok=true` | `count=1, evidence_ok=false, alert_bindings={ok:false,checked:0,referenced:0,errors:[alert_unreferenced]}, forged invalid/untrusted/confirmed=false; verify.ok=false` |
| r921 referenced tamper sanity | already rejected | 仍 false（`alert_digest_mismatch`） |

## 1. 改动

### 1.1 `src/shadow_evidence_store.py` · `verify_alert_bindings` 双向化

- 路径解析去掉「`if not refs: return res`」提前返回：即使 ledger **完全没有** `analysis_run_r884` alert 引用，只要 `alert_id` 可定位到默认或显式 `alerts_path`，仍读取 alerts 文件检查所有行。只有既无 refs 又无法定位本地 alerts 文件（无 project root 的 legacy 裸 store）才保留旧成功返回。
- 读完 alerts 行后新增反向校验（`:889` 附近）：
  ```python
  for aid in rows:
      if aid not in refs:
          res["ok"] = False
          res["errors"].append({"error": "alert_unreferenced", "detail": aid})
  ```
  仍保留既有正向校验：ledger 引用但缺行→`alert_missing`；digest 不符→`alert_digest_mismatch`。
- 顺手在同一读取循环补了边界（不影响正常流程）：
  - 行不是 dict 或没有非空 `alert_id` → `alert_row_invalid`（detail line:N，不泄露路径）。
  - 同一 `alert_id` 出现多行 → `alert_duplicate`（防止伪造副本搭已引用 id 的便车；仍保留第一行）。
  - 这些都会使 `ok=False`；`alert_unreferenced` / `alert_duplicate` detail 是 alert id，供 `/api/alerts` 精确标坏行。
- 正常触发器写入顺序 unchanged：`AlertDebouncer.observe` 写 alerts 行 → server/wiring 写 `analysis_run_r884`（ledger alert brief 带 `alert_id` + digest）是既有顺序；正常两帧触发在 11/12/135 文件与 r921 的引用行 sanity 中仍 trusted=true。

### 1.2 `app/server.py` · `/api/alerts` 标注未引用行

- `:4617` 的 `_alert_detail_codes` 从 `("alert_missing","alert_digest_mismatch")` 扩为并含 `"alert_unreferenced"`、`"alert_duplicate"`；这些错误 detail（alert id）加入 `_bad_alert_ids`，该 id 的行走既有的 invalid 标注：`verified=false, trusted=false, evidence_verified=false, invalid=true, not_trusted=true, status="invalid_evidence", confirmed=false, auto_confirm=false`，`evidence_ok=false`。
- 没有 alert id 可映射的全局错误（如 `alert_row_invalid` 只带 line:N、或路径/读取错误）仍由既有 `_global_untrusted` 将全部行标 invalid。
- `/api/evidence/verify` 无需改：它经 `review_loop.verify_evidence()` 自动合并 `verify_alert_bindings` 的 `ok=False`（audit_r931 可见 verify_endpoint ok=false、errors 有 `alert_binding_failed`）。
- 未改 `ui/index.html`；未改其他 server 端点。

### 1.3 测试

- `test_evidence_gap_r930.py` 移除两条 `@pytest.mark.xfail(strict=True,...)`（改为注释说明 r931 fixed）；断言一字节未改：两份伪造场景均要求 `evidence_ok is False`、row 非 trusted/verified、`confirmed is not True`、`/api/evidence/verify.ok is False`。
- 没有新增 xfail，也没有弱化旧断言。

## 2. 测试与原始证据

- `pytest_gap_r931_after.txt`：`test_evidence_gap_r930.py -q --tb=short` → **2 passed in 2.38s**。
- `pytest_regression_r931.txt`：r831/r852/r900/r930/r870 五个 evidence 文件 + `test_p2_audit_w3_shadow_r896.py`, `test_p2_evidence_r896.py`, `test_wiring_mainpath_r884.py`, `test_debounce_r895.py`, `test_shadow_evidence_store.py`, `test_reviewloop_fix_r841.py` → **141 passed in 15.47s, 0 xfailed**。
- `pytest_evidence_r931_final.txt`：原 r921 的 12 文件 + r930 → **135 passed in 15.14s**。
- `pytest_alerts_server_r931.txt`：`test_server_final2_r896.py`, `test_fix_server_r896.py`, `test_p2_handoff_alerts_ledger_r896.py`, `test_p1_pipe01_camera_integration_r896.py`, `test_p2_handoff_prefs13_r896.py`, `test_p2_audit_w3_shadow_r896.py`, `test_fix_w3_shadow_r896.py`, `test_reviewloop_fix_r841.py` → **103 passed in 9.52s**。其中 r921 的 healthy/tampered `/api/alerts` 两个测试仍绿，prefs alert escalation/ledger 集成不被误伤。
- `audit_r931.json` `protected_state.unchanged_during_script=true`（7 个文件包括 shadow/store、human_review_loop、mainpath、app/server.py、ui、configs/rules）。`source_sha256` 中 shadow `91675da0…`、server `b602ec1a…` 为本轮修后快照。`git_head` 仍显示提交 HEAD `6e3055f`（未 commit）。
- 测试计数：r930 报告 11 文件 139 passed + 2 xfailed；现在 141 passed，新增的正是 EA-11 2 条由 xfail→pass（另纳入 r921 12 文件回归也全通过）。全证据目录已无 `pytest.mark.xfail`。

## 3. 残余 / 边界

- 本地文件写权限的威胁模型下，本次挡住「`alerts.jsonl` 多出的未引用行/无 ledger 预置行」；有 ledger 引用、digest 正确、审计链完好的正常行不受影响。
- 能同时改 `events.sqlite3`、ledger、audit、alerts 的更高权限攻击不在本地 witness 能力内（同 r921 边界）。
- `/api/alerts` 仍返回坏行用于诊断（`ok=True`，`evidence_ok=false`，bad 行 invalid 标注）；要隐藏坏行需 UI 决定（本轮不动 UI）。
- 未 commit；全仓非证据测试只跑了上述相关 8+13 文件，不做整仓声明。
