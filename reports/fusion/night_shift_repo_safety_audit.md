# 夜间自主推进 · 仓库安全审计（round670）

- 审计范围：从夜间授权起点基线 `1218noon @ 3221176` 到 HEAD `5d1d99b`（含所有 night-shift 提交）的 `git diff --name-only`，共 **79 个变更文件**。
- 方法：git diff 路径分类 + 文本文件 secret 模式扫描（跳过二进制图片/UTF-16日志后单独解码扫描）+ `git diff --check`。
- 性质：只读审计报告；不改任何运行配置/模型/数据。

## 1. 不应变的都没变（路径级验证）

| 类别 | 夜间变更数 | 结果 |
|---|---:|---|
| `configs/`（含 `strategy_current.json`、默认策略/阈值） | **0** | 未改 |
| `reports/risk_parallel/real_ehs_blind_v1/` 及其它 blind_v1 路径 | **0** | 未碰/未重跑 |
| `real_ehs_blind_v2` / 人工标签文件（blind_v2） | **0** | 未碰/未冻结 |
| `models/` 权重 | **0** | 未改/未训练 |
| `src/agents.py` / `src/pipeline.py` / `src/risk_rules.py` / `src/focused_review.py` | **0** | 主链路逻辑未改 |
| `src/second_opinion_review.py` / `second_opinion_facts_bridge.py` / `model_roles.py` / `active_evidence.py` / `evidence_geometry.py`（夜间前已有模块） | **0** | 既有原型未被夜间改动 |
| `.env` | **0** | 未写/未改 |
| 既有 dev/benchmark 报告（iter_baseline/iter_dev 等） | **0**（git diff 中无） | 未重生成/未覆盖 |

> 工作区中仍有更早轮的未跟踪脚本/报告（如 gui_usability、storage_additive、build_chemeq25 等），不在 `3221176..HEAD` 夜间 diff 中，也未被本夜修改/提交。

## 2. 夜间实际改/加了什么（只列代码/测试；报告/素材另计）

- **新增模块（全部默认 off/未接主线）**：`src/claim_disagreement.py`、`src/fact_candidate_gateway.py`、`src/facts_v2_rule_adapter.py`、`src/human_triage.py`、`src/risk_ledger.py`、`src/selective_escalation.py`。
- **增强（fail-closed/安全）**：`src/facts_v2_guard.py`（证据匹配、unsupported属性清空）、`src/lab_items.py`（越界bbox拒收，已在更早 `6184dd6`）、`src/llm.py`（GBK/UTF-16错误体解码，`de444cf`）。
- **新增测试**：`test_claim_disagreement.py`, `test_fact_candidate_gateway.py`, `test_facts_v2_rule_adapter.py`, `test_facts_v2_guard.py`(增强), `test_human_triage.py`, `test_risk_ledger.py`, `test_selective_escalation.py` 等；最新全量 **1537 passed / 2 skipped / 2 xfailed**。
- 其余为 scripts/报告/工作日志/测试产物（prompt pilots、dev shadow、A3 baseline、标注模板、hourly summaries、wakeup brief、审计JSON等）。

## 3. Secret 扫描

- 夜间 diff 文本文件：**73 个扫描，0 命中**（模式：`sk-…` ≥10字符、`Bearer …`、`Authorization:…`、`api_key=...` 带值）。
- 6 个跳过文件单独核验：
  - 4 个 `overlays/*.png`（visual evidence图片，非文本）
  - 2 个 `dev_b1h_candidate_basis_pilot_work/console*.log`（UTF-16日志）→ 解码后再扫：**0 命中**（只含8帧摘要）。
- `git diff --check 3221176..HEAD`：无输出（无空白错误）。
- 注意：部分报告文本中可能包含“Key/凭据”等普通词用于描述脱敏规则，但扫描未发现任何真实 Key 值；`backend_masked` 字段均为 `********`/None；未写入 `.env`。

## 4. 审计结论 / 回滚

- 夜间工作**只增加 shadow/off 原型、测试、报告与探针**；没有改变默认策略/主流程/规则/权重/盲测数据；整体 NO-GO 边界未被触碰。
- 回滚点：`3221176` 是夜间前基线；夜间提交均为线性在 `1218noon` 上（可单独 revert 某 commit/整段 reset 到 3221176 回滚夜间内容，但不建议 reset 已推送共享分支；用 revert 安全）。
- 仍**未做**：完整端到端验收、blind_v2冻结、shelf替代、存储/训练；这些需用户授权/数据。

## 5. 复核命令（可复跑）

```powershell
git diff --name-status 3221176..HEAD
git diff --name-only 3221176..HEAD -- configs models src/agents.py src/pipeline.py src/risk_rules.py
git log --oneline 3221176..HEAD
git diff --check 3221176..HEAD
python -m pytest -q
```
