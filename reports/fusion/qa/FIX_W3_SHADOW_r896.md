# FIX_W3_SHADOW_r896 — 修复 W3 shadow 六个 P1

- 执行人：audit-w3-shadow｜日期：2026-12-21（Asia/Shanghai）
- 依据：`reports/fusion/qa/code_audit_r896_w3_shadow.md` 的 **W3-SH-01..06**（P1）
- 范围（仅改这些源码）：`src/autonomous_risk_shadow.py`、`src/shadow_evidence_store.py`、`src/sensor_fusion.py`、`src/risk_forecast.py`
- 测试：新增 `tests/test_fix_w3_shadow_r896.py`（13 例）；调整 `tests/test_sensor_fusion_integration.py` 的两条旧预期以接受新的独立视觉-only 风险。
- 未改 `src/evaluate.py`（W3-SH-04 不需要 evaluate 配套改动）；未 commit / 未重启 / 未删业务数据 / 未调模型 / 未打印 key。
- 原始输出：`reports/fusion/qa/fix_w3_shadow_r896_pytest.txt`

## 结果一览

| ID | 原问题 | 状态 | 修复落点 |
|---|---|---|---|
| W3-SH-01 | frame_meta 深度 6 直接 `str(dict/list)`，secret 泄漏 | 已修 | `src/autonomous_risk_shadow.py:178-181`：深度超限返回 `<max-depth>`，不 repr 容器 |
| W3-SH-02 | rollback_to 先截 ledger 再读 queue，失败也部分回卷 | 已修 | `src/shadow_evidence_store.py:649-758`：先读全量输入、备份、stage 三个临时文件再 replace；失败恢复并返回错误 |
| W3-SH-03 | verify 默认 recover_tail=True，删损坏尾行后返 ok；rollback 先 recover 再验链 | 已修 | `src/shadow_evidence_store.py:301-313,659`：verify 默认 `recover_tail=False`；rollback 读取禁用 recover；新增显式 opt-in 参数 |
| W3-SH-04 | candidate/warning 等未确认视觉状态被当强证据，可把高传感器报警升 confirmed | 已修 | `src/sensor_fusion.py:26-28,318-322`：强线索 status 正向白名单只留 `confirmed` |
| W3-SH-05 | 任意正常传感器事件会让未关联视觉风险消失 | 已修 | `src/sensor_fusion.py:653-671`：所有未关联 visual 都保留独立 `visual_inferred_risk`，不再看 `if not sensors` |
| W3-SH-06 | risk_forecast 只读顶层 glob，Web sessions 报告漏读、重复 ID 覆盖 | 已修 | `src/risk_forecast.py:553-568,579,703-707`：共享 `_load_report_index` 用 rglob、取报告 sample_id、重复归一 ID 抛 ValueError |

## 详细修复

### W3-SH-01（P1 SECURITY/Sanitize）— frame_meta 深度边界

**修前**：`_sanitize_meta` 在 `depth >= 6` 先执行 `return str(value)[:300]`，因此到达深度 6 的 mapping/list 没有经过 `_is_forbidden_meta_key` 过滤就变成字符串，`secret/token` 随字符串泄漏。

**修后**：超深度统一返回固定占位 `<max-depth>`；标量仍照常返回、浅层 meta 原样保留（例如 `dataset/frame_id`）。不改变正常的浅层键黑名单过滤。

**复现**：`{"a":{"b":{"c":{"d":{"e":{"payload":{"secret":"LEAK"}}}}}}}` 修复前序列化结果含 `LEAK`；修复后不含。测试同时覆盖嵌套 list 与正常浅层 meta 仍保留。

**残留**：P2 的 `_json_safe` 不属于本条；未扩大改动。

### W3-SH-02（P1 BUG）— rollback_to 失败时部分回卷

**修前**：第 685 行先 `os.replace` ledger，随后才在 695-699 行读 queue；queue 中间行坏 JSON 时返回 `queue_read_failed`，但 ledger 已从 2 行变 1 行。

**修后**（`shadow_evidence_store.py:657-758`）：

1. ledger 用 `recover_tail=False` 读取并通过 hash-chain verify；
2. 先把 `queue.jsonl` 与 `human_review_events.jsonl` 全部读入并校验（`recover_tail=False`）；失败时直接返回，**没有任何 live 文件改动**；
3. 三份备份成功后，先把三个替换文件全部写到各自的 `.jsonl.tmp`（stage）；任一步 OSError 会清掉临时文件并返回 `rollback_stage_failed`；
4. 全部成功后才 `os.replace` 三份；replace 阶段异常会从备份恢复三份原件并返回 `rollback_replace_failed`；
5. 原有成功路径的备份命名、audit `ledger_rolled_back`、返回值字段、queue 锚点逻辑保持兼容。

**测试**：`test_w3_sh02_rollback_failure_leaves_all_store_files_byte_identical` 断言 queue 坏 JSON 时 ledger/queue/queue_events/audit 四份文件字节完全不变。

### W3-SH-03（P1 BUG，r883 P3-11 仍存在）— verify 不再自动修复损坏尾行

**修前**：`verify_ledger` 调 `load_ledger(recover_tail=True)`，`_read_lines` 在最后一行 JSON 解析失败时 quarantine 并重写前缀，然后 `_orch_verify_ledger` 返回 `ok:true`；`rollback_to` 也先 recover 再 verify，EA-01 对非法 JSON 尾行无效。这是审计 `W3-SH-03` 以及旧 `AUDIT_CODE_r883.md:77 P3-11` 的根因。

**修后**：

- `verify_ledger(..., recover_tail: bool = False)`，默认只验不写；调用方若确需 legacy 修复必须显式 opt in（`recover_tail=True`）。
- `rollback_to` 明确 `load_ledger(recover_tail=False)`，损坏尾行使 rollback 返回失败且文件字节不变。
- 显式 `load_ledger(recover_tail=True)`（旧 API）仍保留原 quarantine/rewrite 行为；`tests/test_shadow_evidence_store.py::test_torn_tail_quarantined_and_verified` 仍按显式恢复语义通过。

**测试**：`test_w3_sh03_verify_with_bad_tail_is_false_and_does_not_rewrite_ledger`、`test_w3_sh03_rollback_refuses_bad_tail_without_mutation`。

### W3-SH-04（P1 BUG）— candidate/warning/analyzed/simulated 不再当强视觉证据

**修前**：`_visual_support` 的 strong 仅排除 `uncertain/rejected`；`candidate/warning` 同质量同区同时窗会令 `gas_exposure` 变成 `confirmed`。

**修后**：新增 `_STRONG_VISUAL_STATUSES = frozenset({"confirmed"})`，strong 条件改为正向白名单。只有 `confirmed` 的视觉结论才可能把高传感器报警升为 confirmed；`candidate/warning/analyzed/simulated/unknown` 保持 `uncertain`、confidence ≤ 0.49。本仓库 `evaluate.POSITIVE_STATUSES` 包含 simulated/analyzed，它们是评估口径；此处按融合证据强度采用更严格的「仅 confirmed」，没有改 evaluate.py，也不需要配套改动。

**测试**：`test_w3_sh04_nonconfirmed_visual_status_cannot_confirm_gas_alarm` 参数化 candidate/warning/analyzed/simulated 四状态均 uncertain；另保留 confirmed 正例。

**注意**：`src/pipeline.py:675-705` 已经会把 simulated 的视觉 finding 映射为 uncertain/quality=0；本次不改变 pipeline。

### W3-SH-05（P1 BUG）— 不再因存在正常传感器而丢弃视觉-only 风险

**修前**：只有 `if not sensors` 才调用 `_visual_only_risk`；同一个 `ppe_missing` 视觉事件在 `fuse_events([v], [])` 有 `visual_inferred_risk`，加入 25°C 正常温度读数后 `inferred_risks=[]`。

**修后**：统一在计算 `associated_visuals` 之后，对每个未被任何传感器风险证据引用的候选 visual 调用 `_visual_only_risk`（无论 sensors 是否为空）。已绑定到气体/温度风险的 visual 不重复生成。`_visual_only_risk` 新增 `has_sensor_events` 作为关键词参数，仅影响 missing_evidence 文案：无传感器仍提示「未提供传感器事件」，有传感器但未关联提示「未关联到同区同时窗传感器事件」；未改已有状态/confidence 语义。

**测试与旧测试调整**：

- 新增 `test_w3_sh05_benign_sensor_does_not_remove_visual_only_risk`。
- `tests/test_sensor_fusion_integration.py::test_time_or_zone_mismatch_never_uses_visual_evidence` 原用 `only_fusion_finding` 要求仅 1 条 fusion finding；修复后该场景同时保留 1 条 gas_exposure（evidence 仅 `sensor_1:gas-1`）和 1 条独立 `visual_inferred_risk`（status uncertain，不含 sensor evidence）。测试已按新预期拆开断言；**gas 风险未使用不匹配的视觉证据、视觉风险未被并入 gas 证据的原有约束不变**。

### W3-SH-06（P1 BUG）— 递归加载 Web sessions 报告与重复 sample_id 显式报错

**修前**：`risk_forecast.py:562` 与 `:689` 都使用 `reports_dir.glob("*_report.json")`（只顶层），且用文件名归一后直接覆盖。`evaluate.py:92-116` 已经用 rglob 并抛重复错误；risk_forecast 还没同步。复现：唯一报告在 `sessions/sess1/x1_report.json` 时 sample_count=0；平铺到顶层才为 1。

**修后**：新增共享 `_load_report_index(reports_dir)`（`risk_forecast.py:553-568`）：

- `Path(reports_dir).rglob("*_report.json")` 递归；
- `sid = normalize_sample_id(data.get("sample_id") or path.stem.replace("_report", ""))`，与 evaluate 的 `_iter_report_data` 同口径；
- 重复归一 sample_id 直接抛 `ValueError("duplicate sample_id=...: old 与 new")`，不静默覆盖；
- `evaluate_forecast` 与 `_load_samples` 都改用该 helper，训练/评估口径一致。

**测试**：`test_w3_sh06_nested_web_session_report_is_loaded`（`evaluate_forecast` sample_count=1、`_load_samples` 长度 1）；`test_w3_sh06_duplicate_normalized_sample_id_is_rejected`（顶层 x1 与 web_x1 同 ID 抛 ValueError）。

## 先红后绿证据

- 首轮新增测试（修复前，11 例原版）：**10 failed, 1 passed in 0.58s**。1 passed 是 confirmed 正例，其他失败均对应本报告 6 条缺陷。原始失败栈见 `fix_w3_shadow_r896_pytest.txt` 的 `[1] RED`。
- 修复过程中把 W3-SH-04 用例扩展为 candidate/warning/analyzed/simulated 四参数（最终新测试 13 例）。
- 最终新测试单独：**13 passed in 0.40s**。
- 相关回归（10 个文件，含新测试）：**154 passed, 3 warnings in 9.02s**（exit 0），见原始输出 `[2] GREEN related regression`。
- 额外集成回归（zone_registry / mainpath_orchestrator_r788 / streaming）：**75 passed in 1.37s**（exit 0），见 `[3] GREEN extra integration regression`。
- 3 条 warning 为既有 `numpy.trapz` DeprecationWarning，与本次改动无关。

最终绿色命令（在 `D:\XHHinfo\projects\lab-safety-agent-v0.1`）：

```powershell
.venv\Scripts\python.exe -m pytest -q tests/test_fix_w3_shadow_r896.py `
  tests/test_autonomous_risk_shadow.py tests/test_shadow_evidence_store.py `
  tests/test_shadow_e2e_loop_r759.py tests/test_reviewloop_fix_r841.py `
  tests/test_review_fix_r896.py tests/test_sensor_fusion.py `
  tests/test_sensor_fusion_integration.py tests/test_iter_forecast_evolution.py `
  tests/test_risk_forecast_integration.py
.venv\Scripts\python.exe -m pytest -q tests/test_zone_registry.py `
  tests/test_mainpath_orchestrator_r788.py tests/test_streaming.py
```

## 文件级改动清单

| 文件 | 改动 |
|---|---|
| `src/autonomous_risk_shadow.py` | `_sanitize_meta` depth≥6 返回占位，不 stringify 容器（+2/-1 逻辑行附近） |
| `src/shadow_evidence_store.py` | `verify_ledger` 新增 `recover_tail=False` 默认只读；`rollback_to` 预读/预校验全部输入、暂存三文件、失败恢复；不会先截 ledger |
| `src/sensor_fusion.py` | 强视觉状态只认 `confirmed`；未关联 visual 始终产生独立 `visual_inferred_risk`；missing 文案区分有无传感器 |
| `src/risk_forecast.py` | 新增 `_load_report_index` 递归加载/sample_id/重复校验；`evaluate_forecast` 与 `_load_samples` 共用 |
| `tests/test_fix_w3_shadow_r896.py` | 新增 13 例回归（红→绿） |
| `tests/test_sensor_fusion_integration.py` | 时间/区域不匹配用例接受并断言新增的独立 visual-only 风险；原 gas 证据约束不变 |

## 未做 / 后续

- 仅修 W3-SH-01..06 六个 P1；审计中 W3-SH-07..18 的 P2（空评估 NaN、thresholds 未用于 forecast、from_dict 校验、labels 缺失、审计字段名实不符、fail-closed frame 不一致、跨进程锁、fallback hash、audit 吞错等）未动，保留原证据。
- W3-SH-03 的 cross-process RLock 部分（原 W3-SH-13）未包含在本次 P1 修复范围。
- 未改 `src/evaluate.py`；W3-SH-04 无需 evaluate 配套改动，采用本地 `confirmed` 白名单。
- 未 commit、未重启服务；工作树中其他 task 的未提交/未跟踪改动未触碰。
