# 证据账本+人审队列持久化原型（r758；本地JSONL）

- 模块：`src/shadow_evidence_store.py`；测试：`tests/test_shadow_evidence_store.py` **13 passed**。
- **本地文件、单写者原型；未接默认/runtime/真实存储；无多机/多写者保证；不自动确认finding；非验收。**

## 文件（目录内）
- `ledger.jsonl`：orchestrator证据账本条目（index/prev_hash/record/record_hash）；append-only。
- `human_review_queue.jsonl`：人审队列条目（初始状态 `pending_human_review` 归一为`pending`并保留`original_status`）。
- `human_review_events.jsonl`：人工状态变更事件（append-only；pending/in_review/closed）。
- `store_audit.jsonl`：store操作哈希链审计。
- `quarantine/`：损坏尾行隔离文件；`rollback_backups/`：回滚前完整备份。

## API / 行为
- `ShadowEvidenceStore(root, fsync=True)`；`append_run(orchestrator_run)` 持久化全部ledger条目+queue条目；`append_ledger_entry(entry)` 校验index/prev_hash/record_hash（orchestrator公式`sha256(prev+canonical(record))`）并幂等（record_hash）；`append_frame_result(frame_result)`便捷持久化该帧human_review队列条目（按queue_id或record_hash/ledger_index定位；非人审帧noop）。
- `load_ledger()` / `verify_ledger()`：链验证（index/prev/hash）；`append_queue_entry`幂等(queue_id)；`export_human_review_queue()`合并最新人工状态事件，confirmed恒False；`mark_human_review_status(queue_id,status,reviewer,note)`仅允许 pending/in_review/closed、必须reviewer、queue_id存在；只记录人工结论，不自动确认。
- **尾行截断恢复**：仅最后一行JSON损坏→移到`quarantine/`、重写有效prefix、verify通过并报告`torn_tail_recovered`；中间行损坏→fail-closed报错（不静默丢）。
- **回滚**：`rollback_to(record_index)`保留 index≤record_index 的prefix；先把旧完整文件备份到`rollback_backups/`；原子替换；记审计；返回verify；越界/负值非法。
- **tamper**：改record字段/删行/重排→verify失败并给first_bad；`verify_audit()`检测store审计链篡改；输入不mutate；confirmed_findings恒0/auto_confirm False/shadow_only True。

## 测试（13 passed）
append_run roundtrip；幂等；坏hash/prev拒绝；改字段tamper；重排/删行；torn tail隔离+verify；rollback prefix+backup+audit+非法index；人工状态事件append-only/export；非法status/unknown queue/空reviewer；append_frame_result（含noop/幂等）；输入不mutate/不自动确认；审计链tamper；畸形输入fail-closed/中段损坏。

## 限制/下一步
- 本地单机、单写者（有进程内锁；无跨进程文件锁/多机复制）；未接orchestrator默认/真实DB/对象存储；无加密/访问控制/保留策略。
- 未做真实崩溃注入/长稳写入；fsync可关；未验证大数据量性能/磁盘满行为。
- 未接默认/未接告警/值班（alert_escalation_r758为mock）；下一步：接orchestrator/alert manager持久化+真实存储+崩溃/保留/权限演练；仍非验收。
