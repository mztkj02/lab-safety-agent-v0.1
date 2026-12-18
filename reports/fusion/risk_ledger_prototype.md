# A7 风险账本 v0 原型（task-47，默认 off）

- 日期：2026-12-19；分支 `1218noon`；实现 `src/risk_ledger.py`（~250行）+ `tests/test_risk_ledger.py`（**23 tests**）
- 背景：原子 Agent `ledger-v0` 上下文耗尽未落盘，Lead 按 task-47 规格接手实现并验证。零 API、未接 pipeline、未碰 blind_v1、不改既有文件/权重。

## 机制

`RiskLedger(enabled=False, path=None, ttl_days=30, clock=None)`：默认 off 不建 DB、不写不读、不编造。启用时用 SQLite（`path` 文件或 `:memory:`）；表 `ledger_current`（当前版本）+ `ledger_history`（版本快照，供回滚）。所有返回深拷贝；不存原始敏感长文本，证据只存指纹/短摘要。

### 两栏证据政策（核心）

- `ledger_registered_facts`：现场登记/台账事实（只允许 name / hazard_class / location / storage_location / verified / aliases / cas / quantity / note / source）；**禁止** status / severity / confidence / confirmed / risk_type / rule_id / findings / arbitration 等结论字段。
- `visible_image_evidence`：图内可观察证据（fingerprint / image_sha256 / summary / observed_at / bbox / notes）；同样禁止结论字段；必须带指纹；重复指纹去重。
- `get()` 分栏返回，附 `evidence_policy = {ledger_facts_are_prior_only: True, ledger_not_image_evidence: True, usable_for_confirmation: False}`。**账本事实永远不能当图内证据，也不能直接合成 confirmed。**

### 过期/未登记/冲突/回滚

- 总保留 `registered_at`/`expires_at`/`updated_at`；到期后 `get().status="stale"`、`prior_usable=False`、warning `ledger_entry_expired_prior_only`，不删除条目，两栏原样可看；`list_entries(include_stale=False)` 可排除过期。
- 未登记容器 → `status="unknown"`、`entry=None`、warning `not_registered_do_not_fabricate`（不猜身份）。
- `check_conflicts(cid, observed_facts)`：只比较 name/hazard_class/location/storage_location，返回 `identity_or_location_conflict`，**不覆盖账本**；过期账本另记 `stale_ledger` warning；冲突时 warning `conflict_found_do_not_overwrite`。
- 每次 `put` 版本自增并写 history；`rollback(cid, version)` 把旧快照恢复为新版本（当前/历史最大值+1，不丢历史）；`delete` 只删当前，历史保留、可 rollback 恢复。
- `put/get/list/check_conflicts/delete/rollback` 在 disabled 时返回 `enabled=False` no-op，不抛伪装成功。

## 测试（23 passed in 0.20s）

覆盖：默认 off no-op 且不建库；写入/读取往返且两栏隔离；registered/visible 的结论字段/未知字段/非法形状拒收；非法 container_id/时间/ttl；过期降级（stale/prior_usable False/两栏仍显示/list 过滤）；未登记 unknown 不编造；更新版本递增+输入深拷贝不污染；rollback 恢复旧登记为新版本；删除当前+从 history 恢复；冲突检测不改账本；过期冲突 warning；SQLite 文件持久化重开；重复指纹去重；hash 稳定且不存原文。

## 边界与用途

- 只作为 **先验/身份线索/人审排序**，不能替代图内可见证据；`usable_for_confirmation=False` 是硬声明。
- 未接 `pipeline/agents/risk_rules`；没有现场登记 UI/流程/授权；过期天数 30 是原型默认，需评审。
- 没有用真实实验室登记数据回填，不能宣称救回 blind_v1 的 2/8 身份门误杀。

## 下一步可接活

1. 接入治理/授权的人审登记流（GUI/表格），并为真实容器分配稳定 id；只写 pending 条目，人工确认后才生效。
2. 与 A1 facts-bridge/A4 分歧联调：账本身份作 prior，visible evidence 仍走 guard/规则；stale/冲突禁止确认。
3. dev 上做“有账本 vs 无账本”只读 A/B（仅非盲 dev，看身份门误杀与跨图一致率），不碰 blind_v1。
4. 加密/权限/保留期/删除请求合规化（当前原型不含 PII 加密与访问控制，不能上线）。
