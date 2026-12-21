# 常驻 evidence-audit · r870（2026-12-21 14:00）

> 本轮续 r852/主线 r855：先核对 EA-03/EA-04 已由他轮修复后的最新状态，再为仍未修的 **EA-06 + EA-07** 做一份**只放本目录、未合入的补丁提案**，在临时副本验证。
> **主线 `src/shadow_evidence_store.py` 未被本轮修改**（sha256 `e752611698e7195df0ab46713da731536439783ca8ba181bce1b597e3058ecaa`，mtime 08:59:19，仍等于 r852 审计值）。未 commit，无网络，HTTP 仅 tempfile 副本的 Flask test_client。
> 原始探针值：`probe_patch_ea06_ea07_r870.json`；补丁：`proposed_ea06_ea07_r870.diff`（4569 B，sha256 `2d950661007187158d9960dff4a97055c58deda77928097a2c3fc4dd27e66178`）。

## 0. 结论（先看）

1. **上轮之后的变化**：另一个修复轮 r855 已在 `src/self_evolution.py` 修 `VERSION_RE`（EA-03），gui-controls-r855 在 `server.py`/`ui/index.html` 修 EA-04 文案；r855 把 r831 中对应两个 strict xfail 转为普通断言（非本轮改）。本轮在最新工作区（`server.py` 13:34 / `index.html` 13:40 又有后续 GUI 改动）独立重跑：**`test_evidence_gap_r831.py + test_evidence_gap_r852.py` → 20 passed, 3 xfailed in 1.10s**（`pytest_gap_r870.txt`）；r831 = 17 passed，r852 = 3 passed/3 xfailed。**剩下 open 的 xfail 只有 EA-05/06/07。**
2. **EA-06/EA-07 仍未修**：`src/shadow_evidence_store.py` 与 `src/human_review_loop.py` 自 r852 起未变（08:59/08:57），`verify_evidence` 仍不验 audit 链、`rollback_to` 仍先截 ledger 再读 queue。r852 的 strict xfail 在最新工作区仍成立。无新浏览器验证。
3. **本轮主产出：EA-06 + EA-07 最小补丁提案**。仅改 `src/shadow_evidence_store.py` 一个文件；`git apply --check` 对当前工作区通过（实际文件未应用）。在 tempfile 副本上 `git apply` 后加载该副本模块，验收测试 **2 passed**、未受影响既有套件 **17 + 4 + 41 passed**；不碰的 **EA-05 仍失败**（未声称解决）。
4. **EA-06 补丁做法**：`verify_ledger(...verify_bindings=True)` 末尾调用 `self.verify_audit()`；audit 链非 ok 则 `v["ok"]=False`，追加错误 `store_audit_verify_failed`（scope audit），保留已有 `v["audit"]`。`loop.verify_evidence()` 与 `/api/review-loop/feedback` 的 evidence 自动随之失败关闭；`rollback_to` 内部的 `verify_ledger(verify_bindings=False)` 不变。
5. **EA-07 补丁做法**：`rollback_to` 先完成 ledger 链校验；在任何备份目录创建/临时文件/`os.replace` 前读取 `human_review_queue.jsonl` 与 `human_review_events.jsonl` 并计算保留集；三份备份都成功后，才写三个 `.tmp` 并依次 `os.replace`。修复“queue 读取失败却已截 ledger”的失败返回不一致。
6. **测试/边界**：建议补丁只在 `tempfile` 的源码副本应用（`probe_patch_ea06_ea07_r870.py`），真实源码 hash 前后相等 `original_unchanged=True`。**未合入、未 commit、未请求活服务、未改 configs/versions/rules。** 主线可由 lead 评审后应用该 diff；若主线代码再动，先 `git apply --check`。

## 1. 最新基线与 r855 修复复核

| 项 | 最新情况（13:55–14:00） |
|---|---|
| HEAD | 仍 `96b4c6a`；r841/r855 等均为工作区未提交改动 |
| `src/shadow_evidence_store.py` | 44358 B，mtime 08:59:19，sha256 `e7526116…ecaa`（与 r852 同；EA-05/06/07 未修） |
| `src/human_review_loop.py` | 41326 B，mtime 08:57:15，sha256 `66a1adb5…1c86`（r852 同） |
| `src/self_evolution.py` | r855 修后 48599 B，mtime 11:28:33；EA-03 `VERSION_RE` 接受后缀；当前版本仍 `v0.9-rules-fast` |
| `app/server.py` / `ui/index.html` | 206096 B / 265786 B，mtime 13:34:18 / 13:40:28（不等于 r855 报告里 11:46 的 hash，后续其他 GUI 工作又改过）；r831/r852 测试仍全部在应过状态 |
| r855 产物 | `fix_ea03_r855.md`、`ea03_probe_r855.py/.json`、修改过的 `test_evidence_gap_r831.py` 已在 evidence_audit；**本轮未改这些文件** |
| 最新重跑 | `pytest test_evidence_gap_r831.py test_evidence_gap_r852.py -q -p no:cacheprovider -rxXx --tb=short` → **20 passed, 3 xfailed in 1.10s**；3 xfail = r852 EA-05/06/07；`pytest_gap_r870.txt` |

> 说明：本轮未重做 r855 的 API 探针本身，直接用 r855 的测试文件 + r852 的新缺口测试在当前代码上验证；r831 的 17 条含 EA-03 列表仍 14 版、EA-04 文案“已是当前无需回滚”等断言。r799 其他低优项仍按 r831 记录（未重复调查）。

## 2. 为什么 EA-06/07 值得修（沿用 r852 已确认复现）

- **EA-06**：删 review mirror ledger entry 后追加伪造 `ledger_rolled_back` audit 行，`verify_evidence.ok=True`、API evidence ok=True、coverage `rolled_back_by_store=1`，虽然 `verify_audit.ok=False`。
- **EA-07**：queue 第一行坏时 `rollback_to(0)` 返回 `ok=False/queue_read_failed`，但 ledger 已 3→1 条、备份残留。
- **EA-05**（双链同步截尾）仍**不在本补丁内**：需要外部/不随 store 被截的镜像锚点或 threat model 决策；加本地校验绕不过同尾截断。详见 `EVIDENCE_AUDIT_r852.md` §3。

## 3. 补丁内容与审阅要点

### 3.1 `proposed_ea06_ea07_r870.diff`

- 文件：仅 `src/shadow_evidence_store.py`（unified diff，3 个 hunk，`git apply --numstat` = **+28/−8 行**；完整见 diff 文件）；生成脚本 `propose_ea06_ea07_r870.py`（读原文件内存改造、只写自己目录；不会写 `src/`）。
- **hunk 1**（`verify_ledger` 的 `if verify_bindings:` 块后、`return v` 前）：
  - `audit_check = self.verify_audit(); v["audit"] = audit_check; if not audit_check.get("ok"): v["ok"] = False; ... v["errors"].append({"index": None, "error": "store_audit_verify_failed", "scope": "audit"})`。
  - 当 `_orch_verify_ledger` 已返回 false 时仍不翻转成 true；只是再不通过时为 false；正常 audit 链保持原返回值并多一个 `audit` 字段。
  - `verify_ledger(verify_bindings=False)`（rollback 预检）**不**受这个新分支影响；rollback 结束后的 `self.verify_ledger()` 默认 true 会重新验 audit，仍应绿（temp 测试已验证）。
- **hunk 2/3**（`rollback_to`）：
  - 将 `q_before/ev_before = self._read_lines(...)` + `try/except queue_read_failed` 移到 `backup_dir.mkdir` / `shutil.copy2` / ledger `.tmp` `os.replace` **之前**；失败直接返回，原文件、queue、backup 均未动。
  - 计算 `q_keep/ev_keep` 后创建目录、生成同一次 stamp 的 ledger/queue/events 三份备份；再用 `payloads/staged` 先写全部 `.tmp`，再依次 `os.replace(ledger) → (queue) → (events)`；随后保持原 `_audit("ledger_rolled_back", …)` 与返回结构。
  - **残余局限**：跨 3 个 `os.replace` 的 I/O 失败或进程中断仍不是数据库级事务（可能前两个换成功第三个失败）；本补丁只解决已验证的“读 queue 失败但已截 ledger”路径，以及把备份放到任何替换之前。`_read_lines(recover_tail=True)` 对 torn-tail 的自恢复行为与原来一致，不在本补丁范围。若要更强需 WAL/临时目录 swap/恢复日志，超出最小补丁。

### 3.2 临时副本验证（未改真实文件）

`probe_patch_ea06_ea07_r870.py`：`tempfile` 建 `src/` 复制主线 `shadow_evidence_store.py` → 临时目录 `git apply` 补丁（rc=0）→ 把打补丁副本作为 `sys.modules["shadow_evidence_store"]` 加载后再 import `server`/tests → 运行并清理。比对：原始 e7526116… / 打补丁源 830e7082… / 加载模块 sha 一致 `patched_confirmed=True`；最终 original hash 仍 e7526116… `original_unchanged=True`。

| 临时副本上运行（原文件未动） | 结果 |
|---|---|
| `test_evidence_gap_r831.py`（全部） | **17 passed**（0.69s） |
| `test_evidence_gap_r852.py --runxfail -k "not tail_truncation and not forged_audit"` | **4 passed, 2 deselected**（0.26s；剩余 EA-07 + 正向/EA01/EA02 修复守卫全绿；旧 EA-06 测试不在此跑，原因见下） |
| `test_proposed_patch_ea06_ea07_r870.py --runxfail`（新增 EA-06/07 验收） | **2 passed**（0.28s） |
| `test_evidence_gap_r852.py --runxfail -k tail_truncation`（EA-05） | **1 failed**（0.30s）— 已知未修，未声称解决 |
| `tests/test_shadow_evidence_store.py + test_reviewloop_fix_r841.py + test_alert_escalation.py + test_selfevo_api_r791.py` | **41 passed**（1.49s） |

**关于旧 EA-06 测试**：`test_evidence_gap_r852.py::test_g2_verify_evidence_rejects_forged_audit_rollback_waiver` 在修好后会按预期生效，但它中间还断言了 bug 行为 `feedback API evidence.ok is True`（作为 r852 当时的实测记录），所以打补丁后不能原样通过；新增 `test_proposed_patch_ea06_ea07_r870.py` 对修后行为断言 `verify_evidence.ok=False`、`audit.ok=False`、错误码 `store_audit_verify_failed`、feedback API `evidence.ok=False`。**合入补丁后**应把 r852 两个 xfail 改为修复后断言（或合并到验收测试）再跑，不能只删 marker。当前未打补丁主线跑新增验收文件 = **2 xfailed**（`pytest_proposed_r870_on_unpatched.txt`），严格标记有效。

## 4. 产物、边界与下一步

| 文件 | 用途 |
|---|---|
| `proposed_ea06_ea07_r870.diff` | 待 lead 评审/应用；当前 `git apply --check` 通过 |
| `propose_ea06_ea07_r870.py` | 从当前源文件生成 diff（不写主线） |
| `probe_patch_ea06_ea07_r870.py` / `.json` / `.txt` | 临时副本打补丁验证；JSON 含源码/补丁哈希、各 pytest exit、original_unchanged |
| `test_proposed_patch_ea06_ea07_r870.py` | 补丁验收 strict xfail：未合入主线的现在按预期 xfail；临时副本 `--runxfail` 后 2 passed |
| `pytest_gap_r870.txt` | 本轮当前工作区 r831+r852 重跑：20 passed, 3 xfailed |
| `pytest_proposed_r870_on_unpatched.txt` | 未打补丁验收文件：2 xfailed |
| `EVIDENCE_AUDIT_r870.md` / `STATUS.md` | 本报告/状态续写；不改前轮报告 |

**边界**：本轮只在该目录新增补丁、探针、验收测试和报告；未修改真实 `src/`、`app/`、`ui/`、`configs/versions/rules/memory`、未 commit。`audit_r852.py` 未重跑（避免改旧产物）；本轮当前工作区测试与临时副本测试分开记录。`test_evidence_gap_r831.py` 当前 20654 B（r855 已于 11:45 改，不是本轮）。

**下一步建议**：① lead/主线审阅补丁并合入 EA-06 + EA-07（小改、有验收）；合入后把 r852 对应 strict xfail 改成修复后行为，保留 EA-05 strict xfail。② EA-05 单独做 threat-model 决策：可在 EventStore 记录 expected mirror/rollback review ids 或外部见证，仅在本地文件增加字段仍会被同尾截断。③ EA-03/EA-04 已由 r855 修并本轮重测通过，无需重开。
