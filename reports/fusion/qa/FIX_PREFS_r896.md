# FIX_PREFS_r896 — 修复 PREFS-02 / PREFS-03 / PREFS-06 / PREFS-07

- 修复人：audit-prefs｜日期：2026-12-21（Asia/Shanghai）
- 修改文件：`src/incidents.py`、`src/alert_escalation.py`、`src/preferences_r885.py`；新增 `tests/test_fix_prefs_r896.py`
- 未改：`app/server.py`（server4 在编辑）、`src/events.py`（本次四项不需要改）、其余 app/src/ui；未 commit、未重启服务、未删数据、未打印 key。
- 原始测试输出：`reports/fusion/qa/fix_prefs_r896_pytest.txt`
- 依据：`reports/fusion/qa/code_audit_r896_prefs.md` PREFS-02、PREFS-03、PREFS-06、PREFS-07（lead 已确认把 `src/alert_escalation.py` 加入可写范围）

## 1. 改法（最小修改）

### PREFS-02（P1）— 已 resolve 的 EventStore 事件现在能关闭 incident

`src/incidents.py:308-323`（`event_store_observation`）：

- 不再无条件写 `"lifecycle": event.get("lifecycle", "active")`；只有事件自己带非空 lifecycle 时才传，否则让 `_observation()` 用 status 推导（`resolved` → clear）。
- 同时把状态优先级改为 **事件级 status 优先**：`"status": event.get("status") or finding.get("status") or "candidate"`。原因：`EventStore.review_event("resolve")` 只改 `events.status`，`finding_json.status` 仍是导入时的旧值（candidate）；旧代码取 `finding.status` 会继续看丢 resolved。
- `_apply_observation` 的高传感器告警保护未改：视觉来源的 resolved 仍不能关掉高传感器告警。

回归：`tests/test_fix_prefs_r896.py:30-52`（resolve 后 observe → action=resolved、state=resolved、cooldown_until 非空）；`:54-81`（高传感器保护仍生效）。

### PREFS-03（P2）— 复发不再覆盖旧 alert，`_order` 不再重复

`src/alert_escalation.py:53-58, 134-157, 172-174, 205-209, 227-235`：

- `_alerts` 的 key 从 `alert_key`（cam::track::risk）改为 **alert_id**；`_order` 改存 alert_id。
- `ingest_frame` 的“是否已有未解决告警”改为从未解决且 alert_key 相同的告警中查找（扫描 values）；新建时 `self._alerts[aid] = alert; self._order.append(aid)`，不再覆盖同 key 的已 resolved 旧告警。
- `tick`、`_manual`、`get_alert`、`alerts` 全部按 alert_id 取。

回归：`tests/test_fix_prefs_r896.py:85-99`：resolve ALERT-0001 后同 key 复发 → ALERT-0002 创建，`get_alert("ALERT-0001")` 仍可读且 status=resolved；`alerts == [ALERT-0001, ALERT-0002]`；`summary()["alerts"] == 2`；`tick()["checked"] == 2`；审计链 verify ok。

### PREFS-06（P2）— preferences 读-改-写加线程 + 跨进程锁

`src/preferences_r885.py:52-66,108-183,425-458`：

- 新增 `UnknownPreferenceError(PreferenceError, KeyError)`（见 PREFS-07）。
- 新增 `_mutation_lock(path)`：同路径一把 `threading.RLock`（进程内）+ 在系统临时目录按路径 sha256 命名的 lock 文件（Windows `msvcrt.locking` 非阻塞重试 / POSIX `fcntl.flock`）。等待超时 10s → `PreferenceError`（而不是把 OSError 抛给 API）。
- `set` / `update` / `reset_defaults` 整个 load→改→save 段放进 `with _mutation_lock(target)`；`save()` 仍是原子整文件替换（不在此次加锁范围，因为它不是读-改-写；直接 save 的整文件最后写入者语义不变）。
- 锁文件留在 `%TEMP%`（`labscope-preferences-<sha16>.lock`），不写仓库。

回归：`tests/test_fix_prefs_r896.py:102-138`（monkeypatch `save` 加 50ms 延迟并用 Barrier 同步 `update(workers_default=3)` 与 `set(retention_days=30)` → 修后两字段都在；修前 workers_default 被回退为 8）。

### PREFS-07（P2）— 坏输入统一成 PreferenceError（/api/preferences 现在会走已有 400 分支）

`src/preferences_r885.py:242-268,425-454`：

- `_as_webhook` 给 `urlparse(text)` 包 `try/except ValueError`，抛 `PreferenceError(f"{key}: 不是合法 URL（…）")`。
- 新增 `UnknownPreferenceError(PreferenceError, KeyError)`；`get` / `set` / `update` 的未知键改抛它。它既是 `PreferenceError`（`app/server.py:4904-4907` 的 `except prefs_mod.PreferenceError` 会回 400），又是 `KeyError`（现有 `tests/test_prefs_cost_r885.py:161-167` 的 `pytest.raises(KeyError)` 仍通过，旧调用方不用改）。
- 按 lead 要求未改 `app/server.py`；server 现有 `except prefs_mod.PreferenceError` 即可闭环，不需要再加 catch。

回归：`tests/test_fix_prefs_r896.py:141-148`（`http://[::1` → PreferenceError 且文件不变）；`:151-157`（未知键 = PreferenceError 且 isinstance KeyError）。

## 2. 验证

命令（cwd = `D:\XHHinfo\projects\lab-safety-agent-v0.1`）：

```
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_fix_prefs_r896.py
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests\test_fix_prefs_r896.py tests\test_alert_escalation.py tests\test_events.py tests\test_incidents.py tests\test_mainpath_orchestrator_r788.py tests\test_prefs_cost_r885.py tests\test_reviewloop_fix_r841.py tests\test_review_loop_r788.py tests\test_tracking.py tests\test_risk_ledger.py tests\test_runtime.py
```

- **修前**（首次运行初版 `tests/test_fix_prefs_r896.py`）：`6 failed in 0.30s`（6 条都失败；其中保护性用例的测试夹具随后改过 status/source 才对准同一 incident_key，产品代码未改）。
- **修后**新增回归：`6 passed in 0.38s`
- **修后**相关 11 个测试文件：`230 passed in 7.95s`（含 `test_prefs_cost_r885.py`、`test_alert_escalation.py`、`test_mainpath_orchestrator_r788.py`、`test_incidents.py`、`test_events.py`、`test_review_loop_r788.py`、`test_reviewloop_fix_r841.py`、`test_runtime.py` 等）
- 原始输出见 `reports/fusion/qa/fix_prefs_r896_pytest.txt`。

改动后文件 sha256 前 12 位：
- `src/incidents.py` `9970d5f2df0b`
- `src/alert_escalation.py` `3e0f852ef0c5`
- `src/preferences_r885.py` `c1dafb205e0c`
- `tests/test_fix_prefs_r896.py` `c88fc38bee29`

## 3. 影响面 / 风险

- **alert_escalation 内部结构变化**：`_alerts` 现在按 alert_id 索引、`_order` 存 alert_id。全仓 grep 只有该文件自己访问 `_alerts/_order`（无外部/测试依赖私有字段）；`MainpathOrchestrator._checkpoint()` 的 `copy.deepcopy(self.alert_manager)` 与 rollback 路径由 `test_mainpath_orchestrator_r788.py` 回归通过。
- **incidents 状态优先级**：EventStore 刚导入时 event.status 就来自 finding.status（IMP），正常路径结果不变；仅复核后 event.status 更新时采用事件级值，这是想要的语义。显式传入 lifecycle 仍以显式值为准。
- **preferences 锁**：只覆盖 `set/update/reset_defaults` 的读-改-写；`save(full_prefs)` 仍是原子替换（非读-改-写，语义不变）。若临时目录不可写或别的进程持有锁超过 10s，会得到 PreferenceError（`/api/preferences` 会回 400，而不是静默丢更新）。锁文件不清理以保持跨进程互斥安全，体积为 0/1 字节。
- 未改 `app/server.py`；PREFS-07 的 HTTP 400 依赖 server 现有 `except prefs_mod.PreferenceError`（已核对 4904-4907）。未跑整站 Flask 路由测试（server4 正在编辑），建议 server4 收尾后补一条 `/api/preferences` 坏输入 400 的集成回归。

## 4. 本次未做

- 仍开放：PREFS-01（webhook 未接线）、PREFS-04、PREFS-05、PREFS-08、PREFS-09、PREFS-10、PREFS-11、PREFS-12、PREFS-13、PREFS-14。
- `src/events.py` 未改（PREFS-08/09 不在本次分配，且无需为此四项改动）。
