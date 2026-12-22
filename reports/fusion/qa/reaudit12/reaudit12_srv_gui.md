# R12 闭环复核 · SERVER + GUI（R11-SRV-01..03 / R11-GUI-01..03）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- `git log --oneline -3` 实测：`1ea86af r11 fixes: second full rewrite audit (22) ...` / `15be2ab` / `fe81f93`
  → 复核对象 HEAD=`1ea86af`（R11 修复之后）。
- 只读：未改 `src/`、`app/`、`ui/`、`tests/`；只新增本报告。探针脚本全部在 `%TEMP%`。
- 逐条读了 `git show HEAD -- app/server.py src/events.py ui/index.html` 及 hunk 周围实现；
  重跑 R11 原探针（PPE 并发、benchmark history、reviewer 类型、3 个 GUI CDP 探针）；
  另写 R12 探针：`%TEMP%\r12_srv_ppe_reconcile_race_probe.py`、`%TEMP%\r11gui\cdp_prefs_seq_r12.mjs`、
  `%TEMP%\r11gui\cdp_wording_r12.mjs`。
- 按要求**未跑全量 pytest**（lead 在跑）；只跑相关子集：
  - `tests/test_events.py tests/test_p2_prefs_r896.py tests/test_p2_review_fixes_r896.py` → **35 passed in 13.25s**
  - `tests/test_ui_logic_fixes_r896.py tests/test_ui_wave2_r892.py tests/test_p2_ui_r896.py tests/test_gui.py tests/test_p2_ui_pagination_r896.py` → **81 passed in 10.85s**
  - `tests/test_server_api.py tests/test_p2_server4_r896.py tests/test_fix_ct01_budget_r896.py -k "promote or rollback or reviewer or benchmark_history"` → **3 passed, 61 deselected in 0.52s**

## 结论

**R11 六条：闭合 5/6。真：R11-SRV-02、R11-SRV-03、R11-GUI-01、R11-GUI-02、R11-GUI-03；假（未完全闭合）：R11-SRV-01。**

**新发现 1 条：R12-SRV-01（P3）**——R11-SRV-01 的 reconcile 修复把「永久残留」消除了（原探针已过），
但同一竞态还有一条窄的时序残留：在途 `sync_reports` 已读完旧报告、在 final 导入之后才执行 `import_report`
时，会把已豁免的 `ppe_missing` 重新写回，本次 `/api/events` 响应仍是 2 条；下一次 GET 按新 mtime 同步 final 后才删回 1 条。
不是新代码另起的问题，而是 R11-SRV-01 修复未覆盖的剩余路径，按 R12 新条计。

| ID | 级别 | 闭合? | 一句话 | 归入 |
|---|---|---|---|---|
| R11-SRV-01 | P2 | **假** | 原探针（sync 完整跑完 → final reconcile）已过；但在途 sync 晚于 final 落盘时旧报告回写 ppe，下一 GET 自愈 | R12-SRV-01 |
| R11-SRV-02 | P2 | **真** | `_R892_BENCH_HISTORY_LOCK` 覆盖 open/write/close；原 14 轮并发探针 LOST_ROUNDS 0/14 | — |
| R11-SRV-03 | P3 | **真** | promote/rollback 在 `.strip()` 前对非 None 非 str reviewer 返回 400；`123` 原探针 400 | — |
| R11-GUI-01 | P2 | **真** | 同用途 DOM 副本先同步 + 同档案 PATCH 链串行；连点取消两项后服务端 tasks 两项 false、enabled=false | — |
| R11-GUI-02 | P2 | **真** | seq + await 后 dirty 复查；save/reset 成功递增 seq；慢 GET 不再盖用户输入，也不盖已保存/已重置值 | — |
| R11-GUI-03 | P3 | **真** | `renderReport` 里按 `mainpath.human_review_enabled` 设 `r11ReviewOff`，卡/思考/横幅三处同口径 | — |

---

## R11-SRV-01（P2）· 闭合 = 假（原永久残留已修，剩窄窗口回写）

**修复 diff**（`src/events.py:278-342`）：

- 删除 `if not rows: return 0`，rows 为空也走 reconcile；
- UPSERT 之后，对本 report_id 的 `existing` 中不在 `keep` 的 event：若
  `old["reviewer"] or old["reviewed_at"] or has_review` 则保留，否则 `DELETE FROM events`。

**重跑原探针** `%TEMP%\r11_ppe_sync_race_probe.py`（HEAD=1ea86af）：

```text
events GET during window: 200 count 2
raw event risk_types: ['reagent_management', 'ppe_missing']
analyze status 200 final findings: ['reagent_management'] exempted: 1
events AFTER final import: 1 [('reagent_management', 'confirmed')]
STALE_PPE_PRESENT False
disk report findings: ['reagent_management'] exempted 1
```

→ 原「并发 GET 完整跑完 sync 后，final 只 UPSERT 不删」的永久残留已闭合。

**已复核事件保护**（小探针，`%TEMP%` 一行脚本）：先 import `[a,b,c]`，人工 confirm `b`，再 import `[a]`：
`after ['a','b'] b kept reviewed u`（未复核的 c 被删、b 保留）；再 import `[]`：`after ['b'] b kept confirmed`。
`event_reviews` 有任一行（包括 undo 历史）也走 `has_review` 保护；`has_review` 查询与 delete 在同一连接事务内。
相关测试 35 passed。**不会误删已复核事件，未破坏已有测试语义。**

**剩余竞态（R12-SRV-01，P3）**：`sync_reports` 的 `mtime` 读取/文件读取和 `import_report` 不是同一个串行临界区。
`import_report` 的 reconcile 只能删除「本次调用开始读 existing 时已存在」的行，没有任何版本/代次判断阻止
一个**更早读过旧报告的在途 sync** 在 final import 之后再次 import 旧对象。复现探针
`%TEMP%\r12_srv_ppe_reconcile_race_probe.py` 用原 `RacePool` + 在 `EventStore.import_report`
入口按 `ppe_missing` 卡住「sync 读 raw 的那次调用」，让 analyze 线程先完成 final 导入，再放行 sync：

```text
sync blocked after reading raw report; raw_mtime_ns 1797938074910692700
analyze status 200 final findings ['reagent_management'] exempted 1
final_mtime_ns 1797938074935427300 same_as_raw False
blocked GET status 200 returned count 2 risk_types ['ppe_missing', 'reagent_management']
events AFTER next GET sync: 1 [('reagent_management', 'confirmed')]
STALE_PPE_PRESENT_AFTER_NEXT_GET False
```

- analyze 已返回 final findings 仅 `reagent_management`（exempted=1），但稍后返回的那次 `/api/events` 仍给出
  `ppe_missing`；下一次 GET 的 `sync_reports` 因 final mtime 已变重新 import final，reconcile 才删掉它（2→1）。
- 即：**不是永久残留（原缺陷已修），但 `/api/events` 的并发响应仍可能在一次响应里看到已豁免 ppe**。
  触发需要 sync 在 final 重写前读完旧 JSON、直到 final 导入后才执行 import；本次 probe 用可调度阻塞稳定复现。
- 根因：diff 的 reconcile 是「以 import 时的 findings 为权威」但不是「以最新版本为权威」；
  `sync_reports` 先 `stat`/读文件，再 `import_report`，中途 final 覆盖文件后旧的内存报告仍被导入。
- 建议（只读复核，未改代码）：`import_report`/`sync_reports` 串行化同一 path 的 import；import 前重新
  `stat`（或比 mtime/report 内容 hash）确认文件没变，变了就丢弃旧对象重读；或在事件行记录报告版本，
  拒绝旧版本覆盖新版本。补一条「blocked old sync after final → 不再出现 ppe」的回归。
- 另：`existing` 的 SELECT 在 INSERT 之前、不在同一 IMMEDIATE 事务里读快照；并发两个 import 交叉时同样可能
  用旧快照做 reconcile。本探针复现的是更直接的「旧 sync 晚到 import」路径。

级别 **P3**：非永久、下一次 GET 自愈；但安全豁免结论与事件 API 响应在窄窗口不一致。

---

## R11-SRV-02（P2）· 闭合 = 真

**修复 diff**（`app/server.py:5501,6819`）：新增 `_R892_BENCH_HISTORY_LOCK = threading.Lock()`，
history append 整段（open + write + close）包在 `with` 内；没有和其它锁嵌套（其后才取 `_R892_LOCK`
更新 job 状态），异常也会由 with 释放，未发现死锁/回归。

**重跑原探针** `%TEMP%\r11bench_history_probe.py`（两个 Barrier 化 mock job，14 轮）：

```text
round 0 ok ... round 13 ok
LOST_ROUNDS 0 of 14
```

并发 `/api/benchmark/run` 两 job 都 done 时 history 每轮 2 行、JSON 可解析。相关 targeted pytest 3 passed。
（锁是 create_app 闭包内、进程内锁；跨进程 append 不在这条 P2 的原始触发范围，未另计。）

## R11-SRV-03（P3）· 闭合 = 真

**修复 diff**（`app/server.py:5153,5196`）：promote / rollback 都在 `reviewer = (data.get("reviewer") or "").strip()`
之前加 `if data.get("reviewer") is not None and not isinstance(..., str): 400 "reviewer 必须是字符串"`。
`None`/缺省仍走原必填 400；正常字符串行为不变（原 promote/rollback 测试通过）。

**重跑原探针** `%TEMP%\r11fuzz_types.py`：

```text
POST /api/promote {'version': 'v1.0', 'reviewer': 123} -> 400 reviewer 必须是字符串
POST /api/rollback {'version': 'v0.1', 'reviewer': 123} -> 400 reviewer 必须是字符串
```

（同一探针里 events review / feedback 等其它端点未变，不属于本条。）数组/对象/bool 同为非 str 走同一 400 分支。

---

## R11-GUI-01（P2）· 闭合 = 真

**修复 diff**（`ui/index.html:5411-5454`）：

- `onProfilesChange` 在调 `toggleProfileTask` 前，把同 `profId+profTask` 的所有 checkbox 副本
  `x.checked = cb.checked`；`toggleProfileTask` 仍按 DOM 收集 tasks 后 `tasks[task]=checked`；
- 新增 `r892ProfileTaskChain{}`：每个 id 的 `run` 通过 `prev.then(run, run)` 串行；`run` 内
  `PATCH` 后 `await loadProfiles()`（loadProfiles 自身 catch，不会 reject 断链），不再并发两个 PATCH。

**真实无头 Edge/CDP 重跑**（临时项目副本 ui 已刷新为 HEAD 的 index.html；1440×900；原
`%TEMP%\r11gui\cdp_checkbox.mjs`）：同一 JS 任务里连点「识别模型」「风险分析模型」两列 `default` 的 checkbox，
CDP 抓到：

```text
PATCH#1 {"recognition":false,"risk":true,"orchestrator":false}
PATCH#2 {"recognition":false,"risk":false,"orchestrator":false}
after UI tasks {recognition:false, risk:false, orchestrator:false}, enabled:false
all checkbox copies: default:recognition:false default:risk:false default:orchestrator:false
```

再直接读取服务端 `GET /api/profiles`：`{"id":"default","enabled":false,"recognition":false,"risk":false,"orchestrator":false}`
→ **服务端最终 tasks 两项 false**。无 Runtime.exceptionThrown。

**新回归排查**：chain 的 `prev.then(run, run)` 失败分支同样执行；`run` 内 try/catch 会吞掉 PATCH 错误并
`await loadProfiles()`；`loadProfiles` 自己 catch，不产生未处理拒绝；PATCH all-false 返回 200 + profile.enabled=false
（UI 走「至少勾选一项」警告分支），不中断后续 queued run。未发现死锁/报错/新回归。

## R11-GUI-02（P2）· 闭合 = 真

**修复 diff**（`ui/index.html:5458-5530`）：`let prefsLoadSeq = 0`；`loadPreferences` 开头
`const seq = ++prefsLoadSeq`，await 后 `if (seq !== prefsLoadSeq || state.prefsDirty) return;`；
`savePreferences`/`resetPreferences` 在 POST 成功后各 `prefsLoadSeq++` 再 fill。

**重跑原探针** `%TEMP%\r11gui\cdp_prefs.mjs`（fetch 包装让 `/api/preferences` GET 延迟 1.5s）：

```text
before {debounce:"2", dirty:false}
during {debounce:"7", dirty:true}
after  {debounce:"7", dirty:true, prefs:{alert_debounce_frames:2}}
```

→ 迟到 GET 不再 fill 用户已输入的 7，dirty 保持 true。**原路径闭合。**

**save/reset 交互探针** `%TEMP%\r11gui\cdp_prefs_seq_r12.mjs`（同款延迟 GET；先发 loadPreferences，再改输入并调 save/reset）：

```text
saveStart {during:"9", dirty:true}; saveImmediate {debounce:"9", dirty:false, pref:9}
saveAfterSlowGet {debounce:"9", dirty:false, pref:9}; serverAfterSave 9
resetStart {during:"5", dirty:true}; resetImmediate {debounce:"2", dirty:false, pref:2}
resetAfterSlowGet {debounce:"2", dirty:false, pref:2}; serverAfterReset 2
errors []  Runtime.exceptionThrown 0
```

→ save/reset 后旧 GET 被 seq 失效，既不回盖已保存 9，也不回盖已重置 2。未发现 seq 与 save/reset 的新冲突。

## R11-GUI-03（P3）· 闭合 = 真

**修复 diff**（`ui/index.html:6870,7013,6537`）：`renderReport` 在 `findings.map(renderRisk)` 之前
`r11ReviewOff = !!(data.mainpath && data.mainpath.human_review_enabled === false)`；
`renderRisk` 的 `analysis_failed` 卡与 `renderThinking` 的失败横幅按该标志分别写「仅记录，不入队」/
「已进入人工复核队列」。

原 `cdp_wording.mjs` 直接调 `renderRisk(fake,0)` 不经 `renderReport`，修复后该 flag 未设置、不再代表真实流程；
改用 `%TEMP%\r11gui\cdp_wording_r12.mjs` 走真实 **`renderReport(payload)`** 后读 DOM（`#risks`、`#thinkingBox`、`#resultBanner`）：

```text
rOff {cardOnlyRecord:true, cardSaysQueued:false, thinkOnlyRecord:true, thinkSaysQueued:false,
      bannerOnlyRecord:true, flag:true}
rOn  {cardSaysQueued:true, thinkSaysQueued:true, flag:false}
```

→ `human_review_enabled=false` 的三处同屏文案一致为「仅记录，不入队」；`true` 时仍为「已进入人工复核队列」，
且 `r11ReviewOff` 在下一份 report 被重置为 false。已查 `renderRisk` 仅被 `renderReport` 的
`findings.map(renderRisk)` 使用（`ui/index.html:6873` 唯一引用），不存在绕过 renderReport 的界面调用；
`renderReport` 只在页面 boot/analyze/openReport/demo 后调用，`let r11ReviewOff` 已初始化，无 TDZ 报错。

---

## 未报

按要求不重报已记录未修：`R9-A-06`、`R9-B-02..06`、`R6-B-02`、`R2F-01`。
未跑全量 pytest（lead 负责）；上述子集均通过，R12-SRV-01 不在其断言内。
探针与输出：`%TEMP%\r11_ppe_sync_race_probe.py`、`%TEMP%\r11bench_history_probe.py`、
`%TEMP%\r11fuzz_types.py`、`%TEMP%\r11gui\cdp_checkbox.mjs`、`%TEMP%\r11gui\cdp_prefs.mjs`、
`%TEMP%\r11gui\cdp_prefs_seq_r12.mjs`、`%TEMP%\r11gui\cdp_wording_r12.mjs`、
`%TEMP%\r12_srv_ppe_reconcile_race_probe.py`（均在仓库外，未改产品文件）。
