# evidence-audit STATUS（最近：r930，2026-12-22 05:00）

## r930 · HEAD 6e3055f：r921 已关闭 EA-05/06/07/08/09/10；新发现 EA-11（未引用伪造告警行被信任）
- **本轮**：读 `EVIDENCE_AUDIT_r921.md`（他轮）：EA-05/06/08/09 已修（EA-07/10 在 r920 已修），并已在主目录更新 r831/r852/r900/r870 测试。本轮在 HEAD `6e3055f` 独立复跑这 4 个证据测试文件 → **31 passed, 0 xfailed in 2.36s**；server 03:44 也已接上 `/api/alerts` 校验（r921 遗留 handoff 已办）。报告 `EVIDENCE_AUDIT_r930.md`，原值 `audit_r930.json`（4162 B，sha256 `3cbebb4a…578df`），`audit_r930.py` 可重跑。
- **新 EA-11（中高｜strict xfail×2）**：`verify_alert_bindings` 只遍历 ledger 引用过的 alert_id，不检查 alerts.jsonl 中追加的未引用行。正常 1 条有效告警后追加伪造行 → `/api/alerts count=2, evidence_ok=true, alert_bindings={ok:true,checked:1,referenced_alerts:1,errors:[]}`；伪造行被标 `verified/trusted/evidence_verified=true` 且显示 `confirmed=true,status=confirmed,shadow_only=false,risk_types=[forged_risk]`；`/api/evidence/verify ok=true,n_records=2,errors=[]`；feedback evidence ok=true。无任何 ledger 引用的预置伪造行同样被 `trusted=true`（refs 空 early ok，checked=0,referenced=0）。
- **EA-11 根因/建议**：`shadow_evidence_store.verify_alert_bindings`（806-872）没有反向检查“alerts.jsonl 每行须被 ledger 引用”；server `/api/alerts`（4591-4642）仅把报错 id 标 untrusted。建议双向校验：未引用行报 `alert_unreferenced` 使整体 ok=false（refs 空但有行也失败），server 标 `invalid_evidence/confirmed=false`。新测试 `test_evidence_gap_r930.py` 2 条 strict xfail，修复后转正式断言。
- **r921 已修项复验**：EA-05 anchors/双链截尾、EA-06 伪造 audit 豁免、EA-08 改/删被引用告警、EA-09 rollback 清 alerts/state 均通过现行测试；本轮独立 sanity：改被引用行 → `evidence_ok=false`、row `invalid_evidence/confirmed=false/trusted=false`、`alert_digest_mismatch`、verify ok=false，server 不再 raw 信任坏行。
- **测试/边界**：新 r930 文件 `2 xfailed`；5 个证据测试文件 + `test_p2_audit_w3_shadow_r896` + `test_p2_evidence_r896` + wiring r884 + debounce r895 + shadow_store + reviewloop_fix r841 共 11 文件 → **139 passed, 2 xfailed in 15.53s**（`pytest_regression_r930.txt`；仅本轮新 EA-11 两条 xfail）。HEAD 6e3055f、相关源码 clean；audit 期间 7 关键文件 hash 未变；只新增自己目录文件，未改旧测试/主线、未 commit；真实 current `v0.9-rules-fast`。

## r920 · 主线 P2 存储修复后：EA-07/EA-10 已修，EA-05/06/08/09 仍开
- **本轮**：HEAD `fc97d37`（r896 round2+retro commits）；01:50–01:55 工作区又落 P2 存储修复，shadow_store 912376d9…（01:52）、human_review_loop 63e717c3…（01:54）、mainpath_wiring aff900a1…（01:50）、server 305d5b4c…。报告 `EVIDENCE_AUDIT_r920.md`，原值 `audit_r920.json`（4322 B，sha256 `c4e16090…1dc7`），`audit_r920.py` 可重跑；全 temp+fake pool，无模型/网络。
- **EA-07 已修 → 普通测试 PASS**：queue 首行坏时 rollback_to(0) 返回 ok=false/queue_read_failed，但 ledger 字节不变（仍3行）、queue_events 不变、坏 queue 不动、backup_dir 不创建、verify_ledger(no bindings) 仍 true。已移除 r852 该条 strict xfail，断言未改。
- **EA-10 已修 → 普通测试 PASS**：verify_ledger 默认 recover_tail=False；ledger 坏尾 2537 B→仍 2537 B、2 行不变，GET /api/evidence/verify 200 但 ok=false/error=corrupt JSONL…/read_only=true，无 quarantine，二次 GET 仍 false。已移除 r900 该条 xfail 并加无 quarantine 断言。
- **EA-08 仍开×2**：独立两帧触发后篡改 alerts.jsonl risk_types/status/confirmed→forged_risk/confirmed_by_tamper/true，`/api/alerts` 原样返回伪造已确认，verify 仍 ok=true,n=2；删 alert 行后 count=0、verify 仍 ok=true,n=2，ledger 仍 alert_triggered=true。strict xfail。
- **EA-09 仍开**：两帧触发后 rollback_to(0) → ok,kept=1,verify n=1；alerts 仍 count1、state cam-x streak2/active/旧 alert id；新独立帧→streak3 active true triggered false 沿用旧 id，verify n=2 ok。strict xfail。
- **EA-05/06 仍开**：双链同尾截断仍全绿；verify_evidence 仍不验 audit 链、伪造豁免可过。旧 `proposed_ea06_ea07_r870.diff` 对新 shadow_store `git apply --check` 失败（上下文变了；EA-07 已无需该补丁）；若 lead 还要只需按新 verify_ledger 重做 EA-06 patch，本轮未生成。
- **测试/边界**：r831+r852+r900 → **24 passed, 5 xfailed in 2.35s**（`pytest_gap_r920.txt`）；加 debounce/cacheguard r895、wiring r884、shadow_store、reviewloop r841、selfevo r791、w05/w3 shadow 新测试共 11 文件 → **126 passed, 5 xfailed in 13.96s**（`pytest_regression_r920.txt`）。5 xfail = EA-05, EA-06, EA-08×2, EA-09（EA-07/10 不再 xfail）。9 个审计快照文件在 audit 运行期间 unchanged；只改自己两份测试的过期 xfail 标记，未改主线、未 commit；ui 在审计后仍被并发改动（5a96…），以 r920.json 快照为准。

## r910 · r895/r896 后重验（修过期测试前提；EA-08/09/10 仍开）
- **本轮**：按 `HANDOFF_r901.md` 续；最新工作区 mainpath_wiring 22:38 / orchestrator 22:35 / alert_escalation 22:42 / server 22:44 / ui 22:47（HEAD 仍 `9ad232a`）；报告 `EVIDENCE_AUDIT_r910.md`，原值 `audit_r910.json`（11934 B，sha256 `865d1ebc…79f8`），`audit_r910.py` 可重跑；temp `create_app+fake pool`，无模型/无网络。
- **测试过时修正（重要）**：r895 加 content_hash guard 后，r900 同字节 PNG 两帧不再计 streak；不是回归而是输入过时。已改自己目录测试：`test_evidence_gap_r900.py` 每帧不同 PNG 字节 + 新增同字节不涨 streak 的 guard 测试；`test_evidence_gap_r831.py` 原 O-01 characterization 改成 r896 PIPE-05 新语义（disjoint 类型重置 streak=1，连续两次同类型才告新 alert）。`audit_r900.*` 保留历史不改。
- **新代码正常 PASS**：不同字节两帧 → streaks 1→2、第二帧 triggered=true、`ALERT-34571ab84dea`、pending_human_confirmation；ledger 2 条 hash 重算/prev 匹配，verify ok n=2，alert row 带 content_hash。同字节重复帧 → duplicate_frame=true/counted=false/streak 仍 1/alerts 0；再独立新帧 → streak2 triggers，alerts 1。r896 PIPE-05：四帧 ppe,ppe,spill,packaging → triggered [F,T,F,F]、streaks [1,2,1,1]、只 ALERT-0001；再两帧 spill → 第二帧 ALERT-0002。
- **EA-08 仍开**：独立帧触发后改 alerts.jsonl risk_types/status/confirmed→forged_risk/confirmed_by_tamper/true，`/api/alerts` 原样返回伪造已确认，verify 仍 ok=true n=2；删除 alert 行后 alerts count=0、verify 仍 ok=true n=2，ledger 仍 triggered=true。row 的 content_hash 是图片哈希，不是记录签名。strict xfail×2。
- **EA-09 仍开**：两帧触发 → rollback_to(0) ok kept=1 verify n=1；alerts 仍 1、state cam-x 仍 streak2/active/old alert id；再发不同字节新帧 → streak3 active=true triggered=false 旧 alert_id，ledger index1 仍引用它，verify ok n=2。strict xfail。
- **EA-10 仍开**：坏尾截断后 GET `/api/evidence/verify` → 200、ok=true,n=1,errors=[],read_only=true 且 store_recovery.torn_tail_recovered=true；ledger 2507→1678 B、2→1 行、quarantine 留 827 B；第二次 GET recovery=false。shadow_evidence_store e752… 未变，根因仍 load_ledger(recover_tail=True)。strict xfail。
- **测试/边界**：r900(6)+r831(17) → **19 passed, 4 xfailed in 4.23s**（`pytest_gap_r910.txt`）；再加 test_debounce_r895、test_orchestrator_cacheguard_r895、test_wiring_mainpath_r884、shadow_store、reviewloop_fix_r841、selfevo_api_r791 → **96 passed, 7 xfailed in 19.67s**（`pytest_regression_r910.txt`）。7 xfail=EA05/06/07+EA08×2+EA09+EA10。10 个关键源码/规则文件 hash 前后 unchanged；只改自己目录测试/报告，未 commit；EA-06/07 r870 补丁仍未合入。

## r900 · r884 在线告警证据链 / 回滚 / verify 缺口审计
- **本轮**：审计 r880 后主线新接的 r884 在线总装（`src/mainpath_wiring_r884.py` 18:12，`app/server.py` 19:09，HEAD 仍 `9ad232a` 未提交）；全部 `create_app(tmp_path)+fake pipeline pool`，无模型/无网络。报告 `EVIDENCE_AUDIT_r900.md`，原值 `audit_r900.json`（12187 B，sha256 `bc6360b2…05244`），可重跑 `audit_r900.py`。
- **正常在线链 PASS**：fake pool 两次 auto（camera_id=cam-x）→ streak 1→2，第二帧 triggered=true、`ALERT-fb086e…`、pending_human_confirmation；ledger 两条 `analysis_run_r884` prev/hash 逐条重算通过；`/api/evidence/verify ok=true,n_records=2`；ledger/alert 的 alert_id 一致。
- **EA-08（中高｜告警记录不在 hash 链）**：改 `reports/alerts_r884/alerts.jsonl` 的 risk_types/status/confirmed→`forged_risk/confirmed_by_tamper/true` 后 `/api/alerts` 原样返回伪造已确认，`/api/evidence/verify` 仍 ok=true,n=2；删除 alert 行后 /api/alerts count=0、verify 仍 ok=true，而 ledger 仍 `alert_triggered=true,alert_id=…`。ledger 的 alert 摘要无 alert row digest/record hash。两条 strict xfail。
- **EA-09（中高｜证据回滚不回卷告警状态）**：2 帧触发后 `store.rollback_to(0)` → ok, kept=1, verify ok n=1；但 alerts 仍 1 条、state cam-x 仍 streak=2/active/旧 alert_id；再提交新报告→ streak=3、triggers=false、active=true、沿用被回滚的 alert id，新 ledger index1 仍引用它，verify ok n=2。strict xfail。
- **EA-10（中高｜verify 自动修坏尾且 GET 非只读）**：截断 ledger 最后一行成坏 JSON → GET `/api/evidence/verify` 返回 **ok=true,n=1,errors=[],read_only=true**，同时 `store_recovery.torn_tail_recovered=true`；ledger 2507→1678 B（2→1 行），quarantine 留 827 B；第二次 GET recovery=false。根因 verify_ledger `load_ledger(recover_tail=True)`。strict xfail。
- **O-02（低优观察）**：先篡改 ledger 前缀再 `/api/analyze` → `evidence_ledger.ok=true`（只是 append 成功），但 `/api/evidence/verify` 会 ok=false/first_bad=0；UI grep 无 evidence verify 消费者，不能把 `evidence_ledger.ok` 当全链校验。
- **测试/边界**：新 `test_evidence_gap_r900.py` → **1 passed, 4 xfailed（1.97s）**；r831+r852+r900 + r884 wiring + shadow_store + reviewloop_fix_r841 + selfevo_api_r791 → **83 passed, 7 xfailed（15.48s）**（`pytest_regression_r900.txt`）；7 xfail=EA05/06/07+EA08×2+EA09+EA10。8 个关键源码/规则文件 hash 前后不变；仅写本目录、未 commit、无阻塞。r880 GUI 低优闭环不变；EA-06/07 的 r870 补丁仍未合入。

## r880 · 真实浏览器 GUI 回归（temp-copy server；EA-03/04 + r799 低优闭环）
- **本轮**：补 r855 未做的一步——真实 headless Edge 对**临时副本 Flask 服务**做 GUI 回归；真实 8001 未访问，浏览器 3 个 POST 只到 temp 回环端口。真实项目 `src/app/ui/configs/versions/rules` 前后 hash 全同。报告 `EVIDENCE_AUDIT_r880.md`，原始 `gui_verify_r880.json`（49327 B，sha256 `a197403c…b37`）、`gui_probe_r880_raw.json`、8 张截图。最新 HEAD 已 `9ad232a`（r865–r869 commit），非 r870 时的 `96b4c6a`。
- **EA-03 真实浏览器 PASS**：真鼠标点 `[data-promote="v0.8"]` → POST `/api/promote` 200；current=v0.8，卡仍 **14** 张，`v0.9-rules-fast` 卡在且有“回滚到此版本”(100×33)；再真点该回滚 → POST `/api/rollback` 200，current 回基线，14 卡。截图 `gui_verify_r880_desktop_1440_after_promote_v08.png` / `_after_rollback_baseline.png`。
- **EA-04 真实浏览器 PASS**：页面 `rollback('v0.9-rules-fast')` 走真实 fetch → 400，alert 精确“v0.9-rules-fast 已是当前生效版本，无需回滚。”；current 未变。
- **r799 低优闭环**：v0.13 徽标“待人工验收”；v0.1/v0.2“历史生效 · 未过闸门”（不再叫历史版本）；版本卡 CSS `flex-wrap:wrap`，括号短语不断开；设置页 `providerSelect=zhipu/智谱 GLM`、base_url bigmodel、model glm-4v-flash（不再 OpenAI 预设）。r799 第 5 条过时（r791 已在 48f2075）；第 6 条白名单为既有政策。
- **移动/网络**：390×844 `docSW=innerW=390`、14 卡、回滚按钮 100×33、无横向溢出；抽屉 `aria-expanded=true`/focus closeNav。全流程 console 0、exception 0、Network failed 0；12 requests/12 responses，3 POST（promote 200、rollback 200、rollback 400）。temp 结束 current 回基线、14 版、规则==基线快照。
- **边界/剩余**：只验证 temp 副本，不等于生产在线；未做屏幕阅读器人工走查；本轮定向重跑 r831+r852 = **20 passed, 3 xfailed（2.12s，`pytest_gap_r880.txt`）**，未跑全仓。EA-05/06/07 与 r870 未合入补丁不变；未 commit、无阻塞。复跑入口 `gui_verify_r880.py` + `gui_probe_r880.mjs`。

## r870 · EA-06/07 补丁提案（未合入）+ r855 修复复核
- **本轮**：读 STATUS 发现 r855（他轮，11:30–11:55）已在本目录留 `fix_ea03_r855.md` 并修了 EA-03/04；本轮在最新工作区独立重跑 r831+r852 → **20 passed, 3 xfailed in 1.10s**（`pytest_gap_r870.txt`）；只剩 EA-05/06/07 三个 strict xfail。r855 把 r831 的 EA-03/04 xfail 转普通断言，非本轮改；r831=17 passed，r852=3 passed/3 xfailed。报告 `EVIDENCE_AUDIT_r870.md`。
- **未修现状**：`shadow_evidence_store.py` 仍是 r852 的 hash `e7526116…ecaa`（mtime 08:59:19），`human_review_loop.py` 仍 `66a1adb5…1c86`（08:57:15）；EA-05/06/07 未动。EA-03/04 已由 r855 修，最新 server 13:34/ui 13:40 的后续改动下 r831 仍 17 passed。未重做浏览器。
- **主产出：EA-06+EA-07 最小补丁提案（只在本目录，未 apply 到主线、未 commit）**：`proposed_ea06_ea07_r870.diff`，仅 `src/shadow_evidence_store.py`，+28/−8，4569 B，sha256 `2d950661…6178`；生成器 `propose_ea06_ea07_r870.py`。当前工作区 `git apply --check` 通过。
- **EA-06 补丁**：`verify_ledger(verify_bindings=True)` 末尾验 `verify_audit()`；非 ok 则 `v.ok=False` 并加错误 `store_audit_verify_failed`（scope audit），`v["audit"]` 保留结果；使 `loop.verify_evidence()`/feedback API 失败关闭。`rollback_to` 预检的 `verify_bindings=False` 不受影响。
- **EA-07 补丁**：`rollback_to` 把 queue/queue_events 读取+计算移到任何备份/写文件之前；读完、算完、三份备份都成功后，先写全部 `.tmp` 再 `os.replace` ledger→queue→events。修复读取失败却已截 ledger；**残余**跨三文件 `os.replace` 的 I/O/崩溃仍非数据库事务，`recover_tail` 行为不变，报告已写明。
- **临时副本验证**（`probe_patch_ea06_ea07_r870.py` 用 tempfile 复制源码→git apply→注入 patched 模块；真实源 hash 前后同 e752…，`original_unchanged=True`）：r831 **17 passed**；r852 去掉 EA05 与旧 EA06 bug-断言后 `--runxfail` **4 passed, 2 deselected**；新验收 `test_proposed_patch_ea06_ea07_r870.py --runxfail` **2 passed**（verify_evidence.ok=False、audit.ok=False、错误码 store_audit_verify_failed、feedback evidence ok=False；queue 读失败零改动/无备份）；EA-05 单跑仍 fail（未声称解决）；主线 4 文件 **41 passed**。JSON `probe_patch_ea06_ea07_r870.json`（sha256 `a9a285cb…e23c`）。
- **验收测试**：`test_proposed_patch_ea06_ea07_r870.py` 当前未打补丁主线 = **2 xfailed**（`pytest_proposed_r870_on_unpatched.txt`），strict；合入后应转正式断言。旧 r852 EA-06 测试中间断言了 bug 行为（feedback evidence ok=True），补丁后不能原样通过；报告说明要改为修后期望，保留 EA-05 xfail。
- **保护/下一步**：真实 `src/app/ui/configs/versions/rules/memory` 未改，HEAD `96b4c6a`、current `v0.9-rules-fast`、未 commit；仅本目录新增/更新。建议 lead 评审合入 diff → 改 r852 两个 xfail 为修复后断言 → EA-05 单独定 threat model/外部锚点（本轮不修）；无阻塞。

## r855（他轮，2026-12-21 11:55）· EA-03/04 修复
- `fix_ea03_r855.md`：`src/self_evolution.py` 的 `VERSION_RE` 接受后缀版本→promote v0.8 后 `/api/versions` 仍列 14 版（含 `v0.9-rules-fast`，`can_rollback=true`），直接 POST rollback 恢复基线、rules 等于快照；EA-04 由 gui-controls-r855 改 server/ui，当前版 POST `/api/rollback` 400“已是当前生效版本，无需回滚。”。r855 修改本目录 r831 测试的两个 xfail→普通断言，新增 `ea03_probe_r855.py/.json`。r870 重跑 r831=17 passed。

---

## r852 · 2026-12-21 11:00 · 主线 r841 新账本绑定审计
- 报告 `EVIDENCE_AUDIT_r852.md`、`audit_r852.json`（4528 B，sha256 `018051fa…6cd3`）。当时 r841 已修 EA-01/02；r831 重跑 15 passed, 2 xfailed（EA-03/04，现已由 r855 修）。
- **r841 正常路径 PASS**：临时 confirm → 1 条 review mirror `seq=0/prev=GENESIS/hash可重算`；`verify_evidence.ok=True`、bindings `checked=1/review_mirrors=1/events_covered=1/actions_covered=1`、`verify_audit.ok=True`、feedback API evidence ok=True；改 mirror after_status 被抓。
- **EA-05（中高，仍开）**：同时删最后一条 mirror ledger 与 audit 末尾 `review_mirror_appended` 行 → 两链剩余前缀都合法；verify_evidence/verify_audit/feedback API 全 ok=True、ledger_records=0，而 events.sqlite3 confirm 仍生效。需外部锚点，不是 EA-06/07 补丁范围。strict xfail。
- **EA-06（中，仍开）**：删 mirror 后追加伪造 `ledger_rolled_back` audit 行 → verify_evidence.ok=True、feedback evidence ok=True、`rolled_back_by_store=1`，但 verify_audit.ok=False；根因 verify_evidence 不验 audit 链。r870 给提案，未合入。strict xfail。
- **EA-07（中，仍开）**：queue 第一行坏时 `rollback_to(0)` 返回 ok=False/queue_read_failed，但 ledger 3→1、备份残留、queue_events 未动。r870 给提案，未合入。strict xfail。
- 当时测试：r852 新文件 3 passed, 3 strict xfailed；8 个相关回归 89 passed, 2 skipped（7.40s）；产出 `pytest_gap_r852*.txt` 等。O-01 等未再处理。

## r831（2026-12-21 07:28）· 多帧防抖/ledger/运行时回滚 + r799 低优复核
- **防抖 PASS**：v3.1 真实 auto 行 `risk_022`/`commons_177` 同一合成 track streak `1→2→3`，triggered `[F,T,F]`；第 2 帧建影子 `ALERT-0001 pending_ack` 并锁 `source_record_hash`，第 3 帧 dedup/seen_count=2；notifier mock sent=0、confirmed=0。不同 track 各 1 帧不报；human 打断后重新累计。真实预测行排合成时间线，仅测布线非真实视频召回/FPS。
- **账本/运行时回滚 PASS**：3 链重算；`rollback_to(1)` 后重放第 3 帧 hash/整链/alert audit 与原运行全同；篡改前缀拒绝且全量 snapshot 不变；持久层正常回滚备份/重放恢复通过。报告 `EVIDENCE_AUDIT_r831.md`、`audit_r831.json`（sha256 `11f48ce8…52bc`）。
- **EA-01/02** 当时是 strict xfail，r841 已修；r852/r870 重测通过。**EA-03** 当时报回滚 GUI 断链（promote v0.8 后版本 14→13，根因 `VERSION_RE` 无后缀），已由 r855 修；**EA-04** 当前版回滚错文案，已由 gui-controls-r855 修。**r799 其他低优仍在**：v0.13 徽标“历史版本”、版本卡换行（仅静态）、settings `provider=openai` 配 bigmodel；r791 已在 HEAD `48f2075` 条过时；白名单为既有政策。
- **测试/边界**：当时 r831 13 passed, 4 xfailed（1.00s）；原 11 回归 131 passed, 2 skipped（14.78s）。51 个保护文件 hash 前后一致；current `v0.9-rules-fast`、HEAD `96b4c6a`、未 commit。O-01：活性期 risk_type 变化在 triggered=False 时仍新开告警，仅待产品口径。
