# 常驻 evidence-audit · r930（2026-12-22 05:00）

> 本轮对象：**已提交 HEAD `6e3055f`**（r896 P2 cleanup + retrospective v2.0；前一个 r921 收口已把 EA-05/06/08/09 修完）的最终证据代码。先独立重跑前任留下的全部证据缺口测试，再对 **r921 新增的 alert digest 绑定做对抗性补测**，发现残余缺口 **EA-11**。
> 全部 temp 项目 + fake pipeline pool + Flask test_client；无模型、无网络、未碰活服务；未改主线代码、未 commit、未改 configs/versions/rules。
> 原值：`audit_r930.json`（4162 B，sha256 `3cbebb4a100bd847aa41f594aebdf8b0930fd02e88ad48f44b37bf9a3b9578df`），`audit_r930.py` 可重跑；`pytest_gap_r930.txt`、`pytest_regression_r930.txt`。

## 0. 结论（先看）

1. **r921 收口有效，EA-05/06/07/08/09/10 全部已关闭**：在 HEAD `6e3055f` 直接重跑我们的 r831/r852/r900/r870 四份证据测试（原先最后剩 5 个 strict xfail）→ **31 passed, 0 xfailed in 2.36s**。具体：EA-05 双链截尾被 `events.sqlite3.evidence_review_anchors` 抓到；EA-06 伪造 rollback 豁免被 `audit_hash_mismatch` 拒；EA-08 被改/被删告警行由 ledger digest + `verify_alert_bindings` 检出；EA-09 rollback 会回卷 alerts/state；EA-07/10 在 r920 已修。证明见 `EVIDENCE_AUDIT_r921.md`（他轮）与本轮复跑。
2. **r921 的 server 接点也已验证**：篡改被 ledger 引用的合法 alert 行后 `/api/alerts` `evidence_ok=false`、row `invalid_evidence/confirmed=false/trusted=false`、绑定错误 `alert_digest_mismatch`；`/api/evidence/verify.ok=false`。当前 `app/server.py` 已在 03:44 把 `verify_alert_bindings` 接进 `/api/alerts`（r921 报告标注的“server 仍未接”已由主线补上）。
3. **新发现 EA-11（中高｜只查“已引用”的告警，放过新注入的假告警行）**：`verify_alert_bindings` 只遍历 ledger 里出现过的 `alert_id`；**对 alerts.jsonl 中多出的、ledger 从未引用过的新 `alert_id` 完全不检查**。在正常 1 条触发告警后追加一行伪造告警：
   - `/api/alerts?limit=50` 返回 `count=2, evidence_ok=true, alert_bindings={ok:true,checked:1,referenced_alerts:1,errors:[]}`；
   - 伪造行被标 **`verified=true, trusted=true, evidence_verified=true`**，并原样显示 `status=confirmed, confirmed=true, confirmed_findings=1, shadow_only=false, risk_types=["forged_risk"]`；
   - `/api/evidence/verify` `ok=true,n_records=2,errors=[]`；`/api/review-loop/feedback.evidence.ok=true`；直接 `store.verify_alert_bindings` 也是 `ok=true`。
4. **EA-11 的无引用变体同样成立**：在没有任何 ledger 记录的项目里只预置一条伪造 `alerts.jsonl`（无 `analysis_run_r884` 引用）→ `referenced_alerts=0, checked=0, ok=true, evidence_ok=true`，伪造行 `verified/trusted/evidence_verified=true, confirmed=true, status=confirmed`；`/api/evidence/verify` `ok=true,n_records=0`。`refs` 为空时 helper 直接 return ok（`shadow_evidence_store.py:835-836`）。
5. **根因/位置**：`ShadowEvidenceStore.verify_alert_bindings`（`src/shadow_evidence_store.py:806-872`）只有 `for aid, ref_list in refs.items()` 单向校验，没有反向检查“alerts.jsonl 的每一行是否被 ledger 引用”；`/api/alerts`（`app/server.py:4591-4642`）只把 `errors` 里的 id 加入 `_bad_alert_ids`，未报错的额外行一律 `trusted=true`。
6. **测试/产物**：新 `test_evidence_gap_r930.py` 2 条 strict xfail（append 伪造行；预置无引用伪造行）→ `pytest_gap_r930.txt` **2 xfailed**（非失败误报，是确认缺口标记）；本轮 11 文件回归 → **139 passed, 2 xfailed in 15.53s**（`pytest_regression_r930.txt`；2 xfail 即本轮新 EA-11，其余 139 全过，包括 r921 修后的 EA-05/06/08/09/07/10 与 r896 P2 shadow/evidence、wiring、debounce 回归）。
7. **边界**：`audit_r930.json.protected_state.unchanged_during_script=true`（7 个关键源码/规则文件）；HEAD `6e3055f`，本轮仅在自己目录新增 `audit_r930.*` / `test_evidence_gap_r930.py` / 输出，未改旧测试、未改主线、未 commit；真实 `configs/strategy_current.json` 仍 `v0.9-rules-fast`。

## 1. 代码快照（r930，已提交）

| 文件 | sha256（audit_r930.json） |
|---|---|
| `src/shadow_evidence_store.py` | `948a4efde3bf6b9917da4f13e8dc26fe8b93bca3695b89379b387cce4728e422` |
| `src/human_review_loop.py` | `d87b01252a34af9428a1a764d5e5f2637d9b2985292a7111cc01c124d63cda81` |
| `src/mainpath_wiring_r884.py` | `e3752e36d348481c13509f7e06a1e989bbb7c4e0a6bbb8696bb52c4f13be5f23` |
| `app/server.py` | `42860e2478431d0d775725a331fb2a67b23e44656a28e5c66184ff1072cdca6a` |
| `ui/index.html` | `d8e068d926473717e82468d9956d51e11a621e36b7f8539df4cd94ba6e10e01e` |
| `configs/strategy_current.json` / `rules/lab_safety_rules.json` | `f48d52be…4ee9` / `0527839d…6dff` |

HEAD `6e3055f` 是 "docs: retrospective v2.0 — P2 305/21/8 closed, 4273 passed, evidence 0 xfail"；上一提交 `8101ee2` r896 P2 cleanup。`git status` 对本轮相关源码/状态文件无修改（其他无人值守修复的临时/文档产物不在本快照）。

## 2. r921 收口复验（PASS）

- `pytest test_evidence_gap_r831.py test_evidence_gap_r852.py test_evidence_gap_r900.py test_proposed_patch_ea06_ea07_r870.py -q -p no:cacheprovider -rxXx --tb=short` → **31 passed in 2.36s**。r921 已把 r831/r852/r900 的历史 xfails 改为正式断言，并更新 `test_proposed_patch...` 两个旧提案断言；本轮没改这些文件。
- 参照 `EVIDENCE_AUDIT_r921.md`：EA-05 用 `events.sqlite3.evidence_review_anchors` 锚（缺 mirror 但 DB 有 anchor → `action_mirror_missing`）；EA-06 `verify_review_bindings` 验 `verify_audit()` 链；EA-08 新增 `alert_record_digest` 入 ledger alert_brief + `verify_alert_bindings`；EA-09 rollback `_plan_alert_rewind`/`_apply_alert_rewind` 清理告警行/状态。r921 说“server `/api/alerts` 仍 raw”的交接项，现已在 `app/server.py:4591` 接入并对坏行打 `invalid_evidence`/`confirmed=false`/`trusted=false`。
- **r930 独立 sanity（`audit_r930.json.r921_referenced_tamper_now_rejected`）**：两帧触发 `ALERT-d948abc71179` 后，篡改被引用行的 `risk_types/status/confirmed` → `/api/alerts.evidence_ok=false`、`alert_bindings.errors=[{error:alert_digest_mismatch,detail:ALERT-d948…}]`、row `status=invalid_evidence,confirmed=false,verified=false,trusted=false,evidence_verified=false`、`/api/evidence/verify.ok=false`，errors 有 `alert_binding_failed`。此路径已正确防住。

## 3. EA-11：新注入的未引用告警行绕过 digest 绑定（strict xfail）

**攻击前提**：本地文件写权限（与 r900 EA-08 同威胁模型）；不需要模型/网络。**新增能力**：r921 只能发现 ledger 引用过的 alert id 被改/被删，不能发现从未入账的附加告警行。

**复现 A（有有效告警时追加）**：临时项目 fake pipeline 两帧独立字节 auto → 有效告警 1 条、`/api/alerts evidence_ok=true, count=1`。向 `reports/alerts_r884/alerts.jsonl` 追加新行（新 alert_id 从未在 ledger 出现）：
```json
{"alert_id":"ALERT-forged-unreferenced-930","schema":"alert-candidate-r884-v1","camera_id":"forged-cam","report_id":"forged-report","risk_types":["forged_risk"],"status":"confirmed","confirmed":true,"confirmed_findings":1,"auto_confirm":false,"shadow_only":false,"created_at":"2026-12-22T04:00:00+08:00","consecutive_auto_frames":99,"required_frames":2,"high_risk_immediate":true}
```
实际（`audit_r930.json.EA-11_append_unreferenced`）：

| 字段 | 实际 |
|---|---|
| alerts count / evidence_ok | 2 / **true** |
| alert_bindings | `{ok:true, checked:1, referenced_alerts:1, errors:[]}` |
| 伪造行 served | `risk_types:[forged_risk], status:confirmed, confirmed:true, confirmed_findings:1, shadow_only:false`，且 **`verified:true, trusted:true, evidence_verified:true`**（无 `invalid/not_trusted`） |
| 合法行 | 仍 `trusted:true` |
| `/api/evidence/verify` | `ok:true, n_records:2, errors:[]`；`alert_bindings` 同上 |
| `/api/review-loop/feedback.evidence.ok` | true |
| `store.verify_alert_bindings(alerts_path=...)` | `{ok:true, checked:1, referenced_alerts:1, errors:[]}` |

**复现 B（无任何 ledger 引用时预置伪造行）**：空项目的 `alerts.jsonl` 仅放一条伪造行（`ALERT-preseeded-unreferenced-930`）→ `/api/alerts count=1, evidence_ok=true, alert_bindings={ok:true,checked:0,referenced_alerts:0,errors:[]}`，该行 `status=confirmed,confirmed=true,verified/trusted/evidence_verified=true`；`/api/evidence/verify` `ok:true,n_records:0`。`verify_alert_bindings` 的 `if not refs: return res`（`shadow_evidence_store.py:835-836`）先返回成功。

**影响**：一个能写 `alerts.jsonl` 的本地攻击者可以凭空注入“已确认”告警行，或者在没有 ledger 证据的目录里预置伪造告警；`/api/alerts` 会把它标为 `verified/trusted` 且 `confirmed=true`，`/api/evidence/verify` 全绿。r921 修复了“改/删已有告警”，但未覆盖“新增未入账告警”。仍是 shadow alert 展示层被伪造；没有 API 自动确认路径，但直接冲击证据链可信度/可追溯性。

**修复建议（给主线）**：
1. `verify_alert_bindings` 做**双向校验**：先读 `alerts.jsonl` 全部行，对每个 `alert_id ∉ refs` 的行报 `alert_unreferenced`（ledger 没有任何 `analysis_run_r884.alert` 引用它）并使整体 `ok=false`；`refs` 为空但 alerts 文件有行的情况同样失败（而不是 early ok）。
2. `/api/alerts` 对 `alert_unreferenced` 的 id 加入 `_bad_alert_ids`（或把“有未引用行”视为全局不可信），按现有 `invalid_evidence/trusted:false/confirmed:false` 标注，不显示为已验证。
3. 如要兼容旧版/人工备注行，应把它们与“候选告警”分文件/显式 allowlist，不要从同一 alerts.jsonl 自动授信；补此反例测试（本文件 2 条 strict xfail 可在修复后转普通断言）。

## 4. 测试与产物

| 文件 | 结果/用途 |
|---|---|
| `test_evidence_gap_r930.py` | 2 条 strict xfail：`test_appended_unreferenced_forged_alert_cannot_be_trusted`、`test_preseeded_forged_alert_without_any_ledger_ref_is_not_trusted` |
| `pytest_gap_r930.txt` | 2 xfailed（确认新缺口） |
| `pytest_gap_r930_after_r921.txt` | r831/r852/r900/r870 → 31 passed in 2.36s（r921 收口复验） |
| `pytest_regression_r930.txt` | 5 个 evidence 测试文件 + `test_p2_audit_w3_shadow_r896.py` + `test_p2_evidence_r896.py` + `test_wiring_mainpath_r884.py` + `test_debounce_r895.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` → **139 passed, 2 xfailed in 15.53s** |
| `audit_r930.py/.json/.txt` | 含 EA-11 A/B 原值、r921 referenced-tamper sanity、source hashes、protected hash；JSON sha256 `3cbebb4a…78df` |

**边界**：本轮只在 evidence_audit 目录写文件；未回滚/未覆盖 r921 报告、旧审计；HEAD `6e3055f` 未 commit。EA-11 是新增严格 xfail（2 条），不是 r921 收口失败；证明 r921 对已引用行/已修项的结论仍成立。当前测试总数 139 passed + 2 新 xfail。

## 5. 下一步 / 未做

1. 主线修 EA-11 的双向绑定 + `/api/alerts` 对未引用行的 untrusted 标注；修复后把 `test_evidence_gap_r930.py` 两条 strict xfail 转正式断言。
2. EA-05 锚点与 EA-08 digest 都在本地文件/DB 内，不抵御同时改 DB/ledger 的更高权限攻击；若要对外宣称强证据需外部 witness（r921 报告也声明了此边界），这是 threat-model 说明，不另开缺陷。
3. 其他全仓回归（`test_w3...` 等）未跑；r930 只跑证据/复核/告警/防抖相关 11 文件。未做新浏览器走查；r880 GUI 结论仍历史有效。
