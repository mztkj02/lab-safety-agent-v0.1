# 常驻 evidence-audit · r831（2026-12-21 07:28）

> 范围：多帧 replay 防抖、证据 ledger 链、运行时/持久层回滚、自进化 rollback API、`gui_verify_r799.md` 遗留低优项。
> 真实项目只读；自进化 POST 全部走临时副本 + Flask `test_client`。未访问活服务、未发网络请求、未改 `configs/versions/rules/memory`、未 commit。
> **不是模型精度或独立验收结论。** 细节原值在 `audit_r831.json`（28490 B，sha256 `11f48ce8684591627ea2665b447e46e702b79d62aab58a28b5da1b4d819552bc`）。

## 0. 结论（先看）

1. **防抖主链 PASS**：用 v3.1 的真实 `auto_candidate` 预测行 `risk_022`、`commons_177` 拼成同一合成 track 的连续 3 帧（时间线/同 track 是审计构造，不是实拍视频）：streak `1→2→3`，`alert_triggered_this_frame=[False,True,False]`；**第 2 帧**创建影子告警 `ALERT-0001`（`pending_ack`，source hash 锁到触发帧），第 3 帧只 `dedup_seen`，仍 1 条告警、`seen_count=2`。
2. **账本/运行时回滚 PASS**：3 条 ledger 的 `prev_hash→record_hash→record.seq` 逐链接可重算；`rollback_to(1)` 保留 2 条并回卷防抖/告警状态，重放第 3 帧得到**与原链完全相同的 record_hash、ledger 快照和 alert audit**。篡改前缀的回滚被拒且全量快照不变。
3. **确认 4 个未修缺口**：`EA-03` 回滚 GUI 断链（晋升 v0.8 后基线卡从 `/api/versions` 消失）；`EA-01` 持久层回滚不拒被篡改的保留前缀；`EA-02` 同毫秒两次回滚备份同名覆盖；`EA-04` r799 低优项 2 文案仍错。均写成 **strict xfail**，未动主线修复。
4. **本轮测试**：新增缺口测试 `13 passed, 4 xfailed`（1.00s）；原 r799/证据模块回归 **`131 passed, 2 skipped`**（14.78s）。`xfailed` 是上述 4 个真缺口，不算通过。
5. **保护状态**：51 个保护文件（`configs/versions/rules/memory` + 关键源码/测试）测试前后 sha256 `changed=[]`；current 仍 `v0.9-rules-fast`；HEAD 仍 `96b4c6a`；新增仅 `evidence_audit/` 未跟踪目录。

## 1. 多帧 replay：同 track 连续 2 帧 auto

### 1.1 主探针

输入：`risk_recall/v31_predictions_r785.csv`（sha256 `b76b0cee…c46f0`）。原表 71 张各自独立 track，默认 `debounce_frames=2` 回放为 auto 9 / human 28 / no 34、告警 0；这是“单帧静照不满足时序”的对照，不是告警召回。

主探针取真实自动行 `risk_022`(row0)、`commons_177`(row40)，再把 `risk_022` 换新 `frame_id` 重复一次；同一 `camera=ea-cam, track=ea-track` 的合成时间线 0/1/2s，使用 `RecordingNotifier`：

| 帧 | 来源行 | route | streak | alert active | triggered this frame | 交付 |
|---|---|---|---:|---|---|---|
| ea-mf-0-risk_022 | risk_022 | auto_candidate | 1 | False | False | 无 |
| ea-mf-1-commons_177 | commons_177 | auto_candidate | 2 | True | **True** | `ALERT-0001` created |
| ea-mf-2-risk_022 | risk_022 | auto_candidate | 3 | True | False | 同一 `ALERT-0001` deduplicated |

- 告警：1 条，`status=pending_ack`，`alert_key=ea-cam::ea-track::flammable_near_heat`，`ledger_index=1`，`seen_count=2`。
- **证据链锁点**：`alert.source_record_hash == frame[1].record_hash == 67fbb2dbfe64496eabe760df0738ea9a08d5316688ed5e5059a24ce68a294f39`。
- `alert_audit`：`alert_created`（记录同一 source hash）→ `dedup_seen`；`verify.evidence.ok=True,n=3,head=62d4f107…ba66`，`verify.alerts.ok=True,n=2`。
- mock notifier `sent=0, attempts=0`；全部帧 `confirmed_findings=0, auto_confirm=False, shadow_only=True`。这是**影子告警候选**，未变成确认发现、未真实外发。

### 1.2 负对照（证明不是“有 auto 就报”）

| 场景 | 结果 |
|---|---|
| 两个不同 track 各 1 帧 auto（真实 `risk_022`/`commons_177`） | 两 track streak `[1,1]`，告警 0，verify ok |
| 同 track：`risk_022`→`risk_044`(真实 partial→human)→`commons_177`→`risk_022` | decisions `[auto,human,auto,auto]`，streak `[1,0,1,2]`，triggered `[F,F,F,True]`，仅第 4 帧产生 1 条（ledger_index=3），verify ok |

### 1.3 语义观察 O-01（低优，待产品口径，不列为缺陷）

告警活性期内**风险类型变化**会新建告警：同 track `ppe_missing`×2 → `ALERT-0001`；下一帧仅 `spill_or_obstruction`，`alert_triggered_this_frame=False` 但 `delivery.created=True` → `ALERT-0002`；再下一帧 `packaging_damage` → `ALERT-0003`。原因是活性帧都交给 manager，而 manager 用 `cam::track::risk_key` 去重，risk_key 变了即新告警。
负面对照里风险类型保持 `flammable_near_heat`，因此只有一条。已留 characterization test；若要求“只有跨阈值那一帧能新建告警”，需产品明确后改主链，本轮不改。

## 2. Ledger 链与回滚

### 2.1 内存 ledger 与告警审计链（PASS）

- 3 条 entry：`index=record.seq=i`、`prev_hash` 逐条等于前一条 `record_hash`（首条 64 个 0）、每条 `record_hash == sha256(prev_hash + canonical_json(record))`，head 等于末条 hash。
- 篡改副本数组第 1 条的 `record.frame_decision` → `ok=False, first_bad_index=1, record_hash_mismatch`；删中间条、重排均 `ok=False, first_bad_index=1`。
- 告警审计独立成链（`alert_created`→`dedup_seen`），且 `alert_created.data.source_record_hash` 回到触发 ledger entry。

### 2.2 运行时回滚与确定性重放（PASS）

| 检查 | 实际 |
|---|---|
| `MainpathOrchestrator.rollback_to(1)` | `ok=True, kept=2, removed=1, runtime_state_rewound=True, frame_count=2` |
| 回卷后 head | `67fb…4f39` == 原始 record[1].record_hash |
| 回卷后状态 | ledger 2 条；1 条告警；`seen_count` 从 2 回到 1；audit 仅 `alert_created`；`verify.ok=True` |
| 重放原第 3 帧 | 新 record_hash `62d4…ba66` == 原始第 3 帧；ledger 快照、head、alert audit **全等于原始运行**；`seen_count=2`；verify ok |
| 篡改 entry[1].record.frame_decision 后 `rollback_to(1)` | `ValueError: ledger prefix failed verification; rollback refused`；`first_bad=1`；全量 snapshot（ledger/tracks/queue/alert/audit/rollbacks）回滚调用前后相等 |
| 非法 index `-1,3,True,1.5,"1"` | 分别 `ValueError/TypeError`，snapshot 不变（新增参数化测试） |

### 2.3 持久层 `ShadowEvidenceStore` 正常路径（PASS）

3 条 run 写入临时 store：`append_run` ledger added=3、queue 0、errors=[]；重新打开 JSONL 与内存 ledger 完全相等，`verify_ledger.ok=True,n=3`、`verify_audit.ok=True`；第二次 append_run 全 idempotent（3）。`rollback_to(1)`：kept=2、返回 verify ok、备份 3 行、audit 仍 ok；再把原 run `append_run`：added=1/idempotent=2，恢复后 ledger **逐条等于原始**且 verify ok。

### 2.4 确认缺口（strict xfail，测试在 `test_evidence_gap_r831.py`）

| ID | 优先级 | 缺口与实测 | 位置/建议 |
|---|---|---|---|
| **EA-03** | **高（回滚 GUI 断链）** | 临时副本 GET：初始 current=`v0.9-rules-fast` 列 14 版；POST promote v0.8 → 200/current=v0.8/rules==v0.8 快照。再 GET `/api/versions` 只列 13 版，**`v0.9-rules-fast` 消失**（v0.8 `can_rollback=false`），GUI 无基线卡/按钮可点；但直接 POST `/api/rollback` 基线仍 200，恢复 current 且 rules JSON 语义等于 `rules_v0.9-rules-fast.json`。 | `src/self_evolution.py:24` 的 `VERSION_RE` 只匹配 `strategy_vX.Y.json`，`list_versions` 302-305 漏带后缀文件；仅因 current 在 306-311 被额外加入。建议后缀感知列出版本并给 v0.9/v0.9-rules-fast 确定排序；补“promote 后列表仍含可回滚基线”测试。现有 r791 测试只测直接 POST，漏了列表。 |
| **EA-01** | **中高（证据回滚完整性）** | 3 条 ledger 中把 entry[1].frame_decision 改成 no_candidate：`verify_ledger` 已报 `ok=False,first_bad=1`；随后 `ShadowEvidenceStore.rollback_to(1)` 仍返回 `ok=True`，实际截成 2 条，其返回 `verify.ok=False`，篡改前缀被保留而非拒绝（内存 ledger/orchestrator 会拒）。 | `src/shadow_evidence_store.py:228-246` 未在备份/截断前验证 keep 前缀。建议与 `EvidenceLedger.rollback_to` 一致：先 `verify_ledger(keep)`，失败返回 `ok=False` 且不改文件/不留“成功”备份。 |
| **EA-02** | 低中（备份可丢） | monkeypatch 时钟固定 `1700000000.123`：先 `rollback_to(1)` 生成备份 3 行；同毫秒再 `rollback_to(0)` 得到**同名备份** `ledger_before_rollback_1700000000123.jsonl`，第一份被覆盖成 2 行。 | `src/shadow_evidence_store.py:239-245` 用毫秒时间戳做文件名。建议 uuid/单调序号或 exclusive-create，绝不覆盖已有备份。 |
| **EA-04** | 低（r799 §7.2 仍在） | 临时 client POST `/api/rollback {"version":"v0.9-rules-fast","reviewer":"…"}`（当前版）→ 400 文案：“`v0.9-rules-fast 是未生效草案/未过闸门/被拒版本，不能当回滚目标；…`”。事实是当前生效基线，仅无需回滚。 | `app/server.py:2268-2275` 在通用 can_rollback 拒绝前先判 `meta.current`，返回“目标已是当前版本，无需回滚”。 |

## 3. `gui_verify_r799.md` 遗留低优项复核

当前 `app/server.py` sha256 `8b039469…b882`，`ui/index.html` `bb9dcfe2…ca1b`。

| r799 §7 项 | 现状 | 本轮证据 |
|---|---|---|
| 1 v0.13 徽标语义 | **仍在（低，文案）** | 实际 API：v0.13 `status=active, gate_accepted=None, approved_by=…（待人工验收）`, can_promote/can_rollback=false。`renderVersions` 仍 `gate===null` 时按 status active 落入“历史版本”（`ui/index.html:3396-3398`）。无按钮的阻断已修；只是待验收候选仍被叫历史版本。 |
| 2 当前版回滚报错文案 | **仍在（低）** | 本轮 EA-04；同上临时副本 400 文案。 |
| 3 版本卡局部换行 | **仍在（低，仅静态复核）** | 桌面 `.ver` 仍 `display:flex; …; gap:7px`、无 `flex-wrap`（281-282），动作行内联 `flex-wrap:wrap`（3407），与 r799 相同；移动端仅 ≤媒体查询 `.ver{flex-wrap:wrap}`（604）。可读可点，不影响功能。**本轮未重新截图/真浏览器量像素**。 |
| 4 模型设置预设不一致（既有） | **仍在（低）** | 临时副本 GET `/api/settings` 安全字段：`provider=openai`, `base_url=https://open.bigmodel.cn/api/paas/v4`, `model=glm-4v-flash`；`renderSettings` 仍直接 `$('setProvider').value = s.provider || 'custom'`（1618-1619），不按 base_url 推断 custom。未打印/保存任何 key。 |
| 5 r791 修复未提交 | **已解决/该条过时** | 当前 HEAD `96b4c6a`（含 `48f2075` r791 修复提交），`git show HEAD:app/server.py` 含 r791 标记；`git status -- tests/test_selfevo_api_r791.py tests/test_server_api.py` porcelain 为空。现在 M 的 `app/server.py`/`ui/index.html` 是后续 r810/r816 等未提交增量，不再能据此说 r791 未提交。 |
| 6 回滚白名单语义 | **政策未变，非回归** | 实测 v0.1/v0.2 `can_rollback=false`；仍只有 `gate_accepted=True` 历史版 + 声明基线 v0.9-rules-fast。若课程演示要回 v0.1/v0.2 需产品另行放宽。 |

**新发现高优 EA-03 不在 r799 清单内**：r799 已测“v0.8→基线直接 POST 200”，但未测 promotion 后 `/api/versions` 列表；本轮把这个盲点补成 strict xfail。

## 4. 测试与产物

- `test_evidence_gap_r831.py`：`pytest -q -p no:cacheprovider -rxXx --tb=short` → **13 passed, 4 xfailed in 1.00s**；4 xfailed 均 `strict=True`（修复后会 XPASS 提醒移除标记）。输出 `pytest_gap_r831.txt`。
- 原回归（r799 八件套 + mainpath/shadow_store/alert，共 11 文件）：**131 passed, 2 skipped in 14.78s**；2 skipped 仍是既有 Windows symlink 权限环境项。输出 `pytest_regression_r831.txt`。
- `audit_r831.py` 可重跑（纯读 + `tempfile.TemporaryDirectory`，跑完自动清理）：写出 `audit_r831.json`（sha256 `11f48ce8…52bc`），末段 `protected_state.start_matches_saved=end_matches_saved=True`；之后全套回归再核 hash 仍 `changed=[]`, current=`v0.9-rules-fast`。
- 保护基线 `protected_before.json`：51 文件 = `configs/**` 18 + `versions/**` 20 + `rules/**` 1 + `memory/**` 2 + 核心源码/测试 10；完整列表见 JSON。持久产物仅写本目录，POST 的状态改动仅在系统 tempfile 副本（自动清理）；`git status` 仅 `?? reports/fusion/resident_optimizer/evidence_audit/`，HEAD 未动、无 commit。
- 建议主线顺序：先修 **EA-03**（用户可见的回滚路径）并纳入 r791 文件；再修 **EA-01/EA-02** 持久证据回滚安全；有时间再做 r799 文案/预设/徽标（EA-04 等）与 O-01 产品口径。本轮按边界不改主线，故只交证据与测试。

## 5. 局限

- 多帧把真实 v3.1 预测行排到合成同一 track，证明布线/时序状态机，不代表真实连续视频的告警召回、精确率或帧率。
- 运行时回滚是内存 `MainpathOrchestrator.rollback_to`；`ShadowEvidenceStore.rollback_to` 只回滚持久 ledger，不回卷内存或队列/告警。策略版本回滚是另一条 `self_evolution` API；三者已分开验证，未把它们说成同一事务。
- GUI 项 1/2/4 有 API 实际值与源码；项 3 仅源码/CSS 静态复核；本轮没有起浏览器或截图，也没有重跑 r799 的 Edge headless 套件。
