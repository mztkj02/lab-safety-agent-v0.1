# 常驻 evidence-audit · r940（2026-12-22 08:00）

> 本轮是 **最终收口复核**：在已提交 HEAD `f6064d8`（含 `dab1725` r896 follow-up/EA-11 修复）独立重跑全部证据测试，并用 temp 项目对 `r931` 的 EA-11 双向绑定做对抗性复验。
> 全部 temp 项目 + fake pipeline pool + Flask test_client；无模型、无网络、未碰活服务、未改主线、未 commit。
> 原值：`audit_r940.json`（4869 B，sha256 `56dc4ad5b72d65e355924b20370f1764db2ca68130e34b2bc8d6a5507af5f474`），可重跑 `audit_r940.py`。

## 0. 结论（先看）

1. **r931 EA-11 已修，本轮独立复验 PASS**：向有效告警集追加新伪造行（新 alert_id `ALERT-forged-unreferenced-940`，`confirmed=true, status=confirmed, risk_types=[forged_risk]`）后：
   - `/api/alerts` `after_count=2`，**`evidence_ok=false`**，`alert_bindings={ok:false,checked:1,referenced_alerts:1,errors:[{error:alert_unreferenced, detail:ALERT-forged-unreferenced-940}]}`；伪造行 **`status=invalid_evidence, confirmed=false, verified=false, trusted=false, evidence_verified=false, invalid=true, not_trusted=true`**；合法触发行的 `trusted=true` 保持；`/api/evidence/verify` **`ok=false`**，errors=`alert_binding_failed`；store `verify_alert_bindings` 同报 `alert_unreferenced`。
   - 无任何 ledger 引用的预置伪造行：`evidence_ok=false, bindings {ok:false,checked:0,referenced_alerts:0,errors:[alert_unreferenced]}`，伪造行 invalid/untrusted/confirmed=false，`/api/evidence/verify ok=false`（不再 early ok）。
   - r921 的“已引用行被篡改”仍被拒：`alert_digest_mismatch`、row invalid/untrusted/confirmed=false、verify false。
2. **所有历史证据缺口已关闭**：在 OWN evidence_audit 的 5 个测试文件上 **`33 passed in 3.07s, 0 xfailed`**（`pytest_evidence_r940_final.txt`）。包含 r831（防抖/ledger/运行时回滚/r799 闭环）、r852（EA-05/06/07）、r900（EA-08/09/10 + r895 guard）、r930（EA-11 双向）、r870 旧提案验收；EA-01..EA-11 全部 PASS，无 strict xfail 遗留。
3. **相关工程回归同绿**：上述 5 文件 + `test_p2_audit_w3_shadow_r896.py` + `test_p2_evidence_r896.py` + `test_wiring_mainpath_r884.py` + `test_debounce_r895.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` → **`141 passed in 16.20s`**（`pytest_regression_r940.txt`）。
4. **本轮无新缺口**（在本地文件写权限威胁模型内）：r931 双向检查覆盖了此前 r930 的两条绕过路径；未发现可再以未引用/重复/格式异常告警行伪造 trusted 的路径（`alert_row_invalid`/`alert_duplicate` 也已在 r931 代码与测试中）。仅有既有边界：anchor/digest/审计均为本地文件或 events DB 内，不能抵御同时改 DB、ledger、audit、alerts 的更高权限攻击（需外部 witness）；r921 报告已声明。
5. **状态修正**：STATUS.md 之前停在 r920（未包含 r921/r931）；本轮更新为 r940 并在下文补 r931 摘要。r921 的 `EVIDENCE_AUDIT_r921.md`、r931 的 `EVIDENCE_AUDIT_r931.md` 及其 audit JSON 保持原样未改；r930 的 `test_evidence_gap_r930.py` 已由 r931 把 2 条 xfail 转普通断言（本轮未再改它）。

## 1. 最终代码/产物快照

| 项 | 值 |
|---|---|
| Git HEAD | `f6064d8`（docs: retrospective v2.1 — UI1-02/UI4-18 closed, real browser/VLM/sim-stream E2E, EA-11）；前 `dab1725`、`6e3055f` |
| `src/shadow_evidence_store.py` | `91675da0d0b2915bde4df2b11f894b79cfb53f3cfb647f2e9cbf2db2c91317f7`（07:42:45，含 r931 双向绑定） |
| `src/human_review_loop.py` | `d87b01252a34af9428a1a764d5e5f2637d9b2985292a7111cc01c124d63cda81`（未变） |
| `src/mainpath_wiring_r884.py` | `e3752e36d348481c13509f7e06a1e989bbb7c4e0a6bbb8696bb52c4f13be5f23`（未变） |
| `app/server.py` | `b602ec1a75ca4f294d98a0b8bc40c41e21ef0ee1957e18decb27274819dcbeea`（含 r931 对 unreferenced/duplicate 的 untrusted 标注） |
| `ui/index.html` | `86de28f32f96d5f593ff935655c3354952d16a09c6f98411123e41a2c067eeb3` |
| `configs/strategy_current.json` / `rules/lab_safety_rules.json` | `f48d52be…4ee9` / `0527839d…6dff`（未变；current 仍 `v0.9-rules-fast`） |

`audit_r940.json.protected_state.unchanged_during_script=true`（7 文件：shadow store、human review、mainpath wiring、server、ui、strategy_current、rules）；本轮只在自己目录写文件。相关源码对 HEAD clean（`git status --porcelain` 无这些路径）。

## 2. r940 独立复验数值（audit_r940.json）

### A. 有效告警后追加未引用伪造行

| 字段 | 实际 |
|---|---|
| 基线 | `count=1, evidence_ok=true`；valid row `ALERT-205bb5edbba8`：status=pending_human_confirmation, confirmed=false, verified/trusted/evidence_verified=true |
| 追加后 | `after_count=2, evidence_ok=false`；bindings `checked=1, referenced_alerts=1, errors=[{alert_unreferenced, ALERT-forged-unreferenced-940}]` |
| forged row | `status=invalid_evidence, confirmed=false, risk_types=[forged_risk], verified=false, trusted=false, evidence_verified=false, invalid=true, not_trusted=true` |
| valid row | `trusted=true` 仍保留（坏行不污染合法行） |
| verify endpoint | `ok=false, n_records=2, errors=[{error:alert_binding_failed, detail:[{alert_unreferenced,…}]}]` |
| store verify_alert_bindings | `ok=false, checked=1, referenced_alerts=1, errors=[{alert_unreferenced, ALERT-forged-unreferenced-940}]` |

### B. 无 ledger 引用、预置伪造告警行

`count=1, evidence_ok=false, bindings={ok:false,checked:0,referenced_alerts:0,errors:[alert_unreferenced]}`；row `invalid_evidence/confirmed=false/verified=false/trusted=false/invalid=true/not_trusted=true`；`/api/evidence/verify ok=false,n_records=0, errors=[alert_binding_failed]`。

### C. 被引用合法行篡改（回归）

`evidence_ok=false`，bindings errors `alert_digest_mismatch`（alert id `ALERT-a04ed84dd4b0`），row 全 invalid/untrusted/confirmed=false，`/api/evidence/verify.ok=false`。

## 3. 测试与产物

| 文件 | 说明/结果 |
|---|---|
| `pytest_evidence_r940_final.txt` | 5 个证据测试文件（r831/r852/r900/r930/r870）→ **33 passed in 3.07s** |
| `pytest_regression_r940.txt` | 上述 + 6 个相关测试文件 → **141 passed in 16.20s** |
| `audit_r940.py` / `audit_r940.json` / `audit_r940_stdout.txt` | 复验值 + 源码哈希 + protected 快照；JSON 4869 B sha256 `56dc4ad5…f474` |

**边界**：未重跑全仓 4293 个测试（他人 07:50 报告）；本轮只测证据/告警/复核/防抖相关。未做新浏览器走查；r880 的 GUI 低优闭环结论历史有效。未 commit、未改 configs/versions/rules。

## 4. 交接状态

- **所有 evidence-audit 已发现并登记缺口 EA-01..EA-11 均闭环**：EA-01/02 r841；EA-03/04 r855；EA-05/06/08/09 r921；EA-07/10 r920（并由 r921 复验）；EA-11 r931（本轮 r940 独立复验）。`evidence_audit/test_*.py` 当前 **0 个 xfail 标记**。
- **残余风险（非新缺口，勿写成验收达标）**：本地 witness 边界；全仓准确率/独立 test 漏报等硬线仍未达标（整体 NO-GO，62% 口径）；证据链工程回归通过 ≠ 独立验收。
- 后续如其他轮再改 store/server/mainpath_wiring，重跑 `pytest` 上面 5+6 文件与 `audit_r940.py`。无需为本 series 再开新缺口；保持只读/临时副本纪律即可。
