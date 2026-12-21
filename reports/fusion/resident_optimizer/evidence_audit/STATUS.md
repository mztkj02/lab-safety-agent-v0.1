# evidence-audit STATUS（最近：r870，2026-12-21 14:00）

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
