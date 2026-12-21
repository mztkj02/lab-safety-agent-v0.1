# 常驻 evidence-audit · r910（2026-12-21 23:05）

> 本轮：主会话 OOM 切新后按 `HANDOFF_r901.md` 续上；复核主线 r895/r896 对防抖/编排的改动，**修正 r900 测试已过时的前提**，在最新代码（HEAD `9ad232a` + 未提交 r896 工作区）重验 EA-05/06/07 与 EA-08/09/10。
> 全部 temp 项目 `create_app(tmp_path)` + fake pipeline pool；无模型/无网络/不碰活服务；未改主线代码、未 commit、不改 configs/versions/rules。
> 原始值：`audit_r910.json`（11934 B，sha256 `865d1ebcf21deeb8e8bf583a6fe3045c564ff67a1e70964567968aa4291b79f8`），可重跑 `audit_r910.py`。

## 0. 结论（先看）

1. **先纠一个测试滞后**：r900 的正向在线防抖测试用同一份 PNG 字节发两次，r895 后 `content_hash` guard 会把它判为同一帧重复 → d2 不再触发；这是**测试输入过时，不是回归**。本轮把 r831/r900 的帧输入改为**每帧不同 PNG 字节**后：r900 正向在线链重新 PASS（2 条 `analysis_run_r884`，两帧不同 content_hash，第二帧 streak=2 `alert_triggered=true`、`ALERT-34571ab84dea`、`pending_human_confirmation`，ledger 哈希重算通过、verify ok n=2）。
2. **r895 重复内容 guard 已验证 PASS**：同字节发两次 → d1 counted=true streak=1；d2 `duplicate_frame=true,counted=false,evidence_independent=false,alert_triggered=false`, streak 仍 1、alerts 0；随后换新字节的独立帧 → streak 2、triggered=true、alerts 1。旧测试已修，不用把重复上传当两帧。
3. **r896 PIPE-05 已修 r831 O-01**：`ppe_missing,ppe_missing,spill_or_obstruction,packaging_damage` 四帧 → triggered `[F,T,F,F]`、streaks `[1,2,1,1]`、仅 `ALERT-0001`（第 3/4 帧 `alert_candidate=None`）；再连续两帧 spill → streak `[1,2]`、第二帧触发 `ALERT-0002`。旧 characterization 断言已按新安全语义更新。
4. **EA-08/09/10 在最新代码仍可复现（strict xfail 未变）**：r910 用不同字节独立帧重做，结果与 r900 一致：告警行篡改/删除 verify 仍 ok；ledger rollback 不回卷告警 state；GET verify 仍自动隔离坏尾并 ok=true。详见 §2。
5. **EA-05/06/07 也仍开**（`shadow_evidence_store.py` 仍 `e7526116…ecaa`、`human_review_loop.py` 仍 `66a1adb5…1c86`，与 r852 同）。r870 的 EA-06/07 补丁仍未合入。
6. **测试**：本轮相关套件 → **`96 passed, 7 xfailed in 19.67s`**（`pytest_regression_r910.txt`）：r831/r852/r900 三个缺口文件 + `test_debounce_r895.py` + `test_orchestrator_cacheguard_r895.py` + `test_wiring_mainpath_r884.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` + `test_selfevo_api_r791.py`。7 xfail = EA-05/06/07 + EA-08×2 + EA-09 + EA-10。
7. **保护/边界**：r910 审计前后 10 个关键源码/规则文件 hash `unchanged=true`；HEAD 仍 `9ad232a`，最新工作区（22:35–22:47）由其他修复轮在改，本轮只改自己目录里的测试期望并新增报告/探针，未 commit、无阻塞。

## 1. 本轮新代码状态与测试期望修正

### 1.1 最新源码（r910 快照）

| 文件 | mtime | sha256 |
|---|---|---|
| `src/mainpath_wiring_r884.py` | 22:38:08 | `93ce1f13d14bfe9d…ddf261d` |
| `src/mainpath_orchestrator_r788.py` | 22:35:53 | `df22b4097380395b…7ff3376dc` |
| `src/alert_escalation.py` | 22:42:44 | `3e0f852ef0c5bf53…d2f66e2` |
| `app/server.py` | 22:44:15 | `f8df1dae7f15a444…91cbc4a3` |
| `ui/index.html` | 22:47:08 | `76de64f00e5a601b…990db9c2` |
| `src/self_evolution.py` | 22:32:15 | `f55dfaf1506c069c…0240ad3e8` |
| `src/shadow_evidence_store.py` | 08:59:19 | `e752611698e7195d…05f3058ecaa`（未动） |
| `src/human_review_loop.py` | 08:57:15 | `66a1adb5df60d264…71deb1c86`（未动） |
| `configs/strategy_current.json` / `rules/lab_safety_rules.json` | — | `f48d52be…4ee9` / `0527839d…6dff`（与 r900 同） |

### 1.2 主线 r895/r896 的新安全语义

- **server 未传 camera_id 的单图上传**：用 `mainpath_wiring.upload_debounce_camera(report_id)` → `upload:<report_id>` 独立 scope（r895），不再共用 `"default"`；显式 camera_id（视频/流多帧）仍共享。`flow` r891 的 P1-B 已处理。
- **`AlertDebouncer`**：同 `state.json` 路径的所有实例共享进程内锁（r895，修 flow r891 并发 P1-C）；新增 `content_hash`/`independent` 参数：`not independent` 或同 `last_frame_hash` 的重复内容不增加也不重置 streak，`duplicate_frame=true,counted=false`；触发新增 `risk_types` 为连续帧并集，alert row 新带 `content_hash`。
- **`MainpathOrchestrator` r896 PIPE-05**：streak 绑定连续风险类型并集；当前与先前类型集合不相交时 `streak=1`（重新累计），不再让两个无关类型各 1 次 auto 拼成「连续 2 帧」；风险类型集合随 streak 累积到 alert_candidate。因此 r831 O-01（active 期换类型每一帧都新建 alert 的旧 characterization）失效：现在第 3/4 帧无 alert_candidate，只有连续两次同类型才在第 2 帧触发新告警。
- 测试期望改动只在 evidence_audit 自己目录：`test_evidence_gap_r831.py::test_disjoint_risk_type_restarts_streak_and_needs_two_matching_autos`（原 O-01 characterization），`test_evidence_gap_r900.py` 增加 `_frame_post` 每帧不同字节、`_two_auto` 用两帧不同字节、EA-09 后续帧用新字节、新增 `test_r895_identical_frame_content_does_not_extend_streak`。`audit_r900.py/json` 保留作历史记录未改。

## 2. 最新代码复验

### 2.1 正向：两帧独立内容（PASS）

| 项 | 实际（r910） |
|---|---|
| 第 1 帧（bytes frame-1） | `decision=auto_candidate`；streak=1, active=false, triggered=false；`counted=true,evidence_independent=true`；content_hash `8a931e3b68e7…` |
| 第 2 帧（bytes frame-2） | streak=2, active=true, triggered=true；`ALERT-34571ab84dea` `risk_types=[reagent_management]` `alert_status=pending_human_confirmation`；content_hash `ec51318a39f8…`（≠ 上帧） |
| ledger | 2 条 `analysis_run_r884`：prev 逐条匹配、record_hash 逐条重算 true；index0→1 连接；末条 alert_id = ALERT-34571ab84dea、triggered/active=true |
| verify | `/api/evidence/verify` ok=true,n_records=2,first_bad_index=null,errors=[],read_only=true,store_recovery torn_tail_recovered=false valid_lines=2 |
| alert row | `/api/alerts count=1`；row 有 `content_hash=ec5131…`、confirmed=false、auto_confirm=false、shadow_only=true、status=pending_human_confirmation、risk_types=[reagent_management] |

### 2.2 r895 重复内容 guard（PASS）

同一份 `rr.PNG` 字节连发两次，camera_id 都显式 `cam-x`：

- d1：counted=true, duplicate_frame=false, streak=1, content_hash `5158ccde…`。
- d2：`duplicate_frame=true, evidence_independent=false, counted=false, alert_triggered=false`，streak 仍 1；`/api/alerts count=0`。
- 再发一份不同字节的新帧：`duplicate_frame=false, counted=true, streak=2, alert_triggered=true` → `ALERT-b75a7f9f229d`，alerts count=1。

### 2.3 EA-08（中高，仍开）：告警行篡改/删除仍不被 verify 检出

两帧独立内容触发后：改 `reports/alerts_r884/alerts.jsonl` 的 `risk_types→["forged_risk"]`, `status→confirmed_by_tamper`, `confirmed→true`（保持 content_hash）。

- `/api/alerts` 原样返回：`confirmed=true, risk_types=[forged_risk], status=confirmed_by_tamper`，alert_id 仍 `ALERT-79fa295434dd`。
- `/api/evidence/verify` 仍 `ok=true,n_records=2,errors=[]`；ledger 的 run alert 摘要仍只有 `alert_active,alert_id,alert_triggered,consecutive_auto_frames,required_frames,shadow_only`，没有 row digest/record_hash 交叉绑定；alert row 现有 `content_hash` 只是图片内容哈希，不是告警记录哈希，篡改 payload 不改变它也没人核对。
- 删除唯一 alert 行后 `/api/alerts count=0`，verify 仍 `ok=true,n_records=2`；ledger 仍有 `ALERT-…` triggered=true。
- **结论/建议不变**：把 alert record 纳入 hash 链或把 row canonical sha256+ledger index 写入触发 run record，并让 `/api/evidence/verify` 交叉校验 triggered alert_id ↔ alert row；现有 content_hash 不能替代证据签名。严重度中高（需本地写权限，可伪造 confirmed/risk 或抹掉告警）。

### 2.4 EA-09（中高，仍开）：rollback 仍不回卷 AlertDebouncer/alerts

两帧独立内容触发 `ALERT-156c181a2b10` 后 `store.rollback_to(0)`：

- rollback `ok=true, kept=1`；`/api/evidence/verify ok=true,n_records=1`。
- 但 `/api/alerts count=1`；`state.json.cameras.cam-x = {streak:2, alert_active:true, active_alert_id:ALERT-156c181a2b10, last_report_id:<已回滚报告>, last_frame_hash:ec5131…, streak_risk_types:[reagent_management]}`。
- 再提交新帧（不同字节 `d831d846…`）→ 新 ledger index=1；alert `counted=true, consecutive_auto_frames=3, alert_triggered=false, alert_active=true, alert_id=ALERT-156c181a2b10`（沿用被回滚的触发 id）；新 ledger run 仍引用该 stale id；verify 仍 ok=true,n=2，alerts count=1。
- **结论**：r895 内容 guard 不触及回滚；证据 ledger 回滚后状态与告警文件不一致。修法同 r900：AlertDebouncer state 从 ledger 派生/同步回卷，或禁止 rollback 跨过 triggered alert 并明确人工清理。

### 2.5 EA-10（中高，仍开）：verify 自动隔离坏尾并 ok=true，GET 改写账本

两帧独立内容生成 2 行 ledger；截断最后一行一半 → `GET /api/evidence/verify`：

- HTTP 200；`ok=true,n_records=1,first_bad_index=null,errors=[],read_only=true`；`store_recovery.torn_tail_recovered=true, valid_lines=1, torn_error=JSONDecodeError…`。
- ledger 字节 **2507→1678**、行 2→1（`get_mutated_ledger=true`）；quarantine 新增 `ledger_torn_1797865151467.log`；第二次 GET recovery=false。
- 根因仍是 `ShadowEvidenceStore.verify_ledger` 的 `load_ledger(recover_tail=True)`（`shadow_evidence_store.py:304`）；本轮未改（该文件仍是 r852 的 hash）。建议 verify 用 `recover_tail=False` 保持 read-only/fail-closed；恢复单独显式操作。

## 3. 测试与产物

| 文件 | 结果 |
|---|---|
| `audit_r910.py` / `audit_r910.json` / `audit_r910_stdout.txt` | 上述复验原值；JSON 11934 B，sha256 `865d1ebc…79f8` |
| `pytest_gap_r910.txt` | 更新后的 `test_evidence_gap_r900.py`（6 条：2 pass + 4 strict xfail）+ `test_evidence_gap_r831.py`（17 pass）→ **19 passed, 4 xfailed in 4.23s** |
| `pytest_regression_r910.txt` | 上述 3 文件 + `test_debounce_r895.py` + `test_orchestrator_cacheguard_r895.py` + `test_wiring_mainpath_r884.py` + `test_shadow_evidence_store.py` + `test_reviewloop_fix_r841.py` + `test_selfevo_api_r791.py` → **96 passed, 7 xfailed in 19.67s** |

**保护/边界**：`audit_r910.json.protected_state.unchanged=true`（10 个关键文件：mainpath_wiring、mainpath_orchestrator、alert_escalation、shadow_evidence_store、human_review_loop、server、ui、self_evolution、strategy_current、rules）。全部 pytest/审计只写临时目录和本 area；无模型/无网络请求；HEAD 仍 `9ad232a`；工作区 r896 多个修复轮改动非本轮；本轮未提交。

## 4. 下一步

1. **EA-08/09/10 仍待主线处理**（r900 已给复现与建议）。r896 的改动修了 r831 O-01 与 r895 重复内容/锁/默认上传 scope 的流问题，但没覆盖这 3 条证据完整性缺口。
2. **EA-06/07 补丁仍未合入**：`proposed_ea06_ea07_r870.diff` 生成于 `shadow_evidence_store.py e7526116…`，与本轮该文件 hash 相同；但该文件今日多次被其他修复轮尝试/回滚，应用前重新 `git apply --check`。EA-05 需外部锚点。
3. r910 之后若主线改 `mainpath_wiring`/orchestrator 的告警或 ledger 逻辑，重跑 `audit_r910.py` 与 `pytest ... test_evidence_gap_r900.py test_evidence_gap_r831.py`；新测试已使用 distinct-content 帧，避免再次被 r895 guard 误判成回归。证据链“可追溯可回滚”硬线仍未收口。
