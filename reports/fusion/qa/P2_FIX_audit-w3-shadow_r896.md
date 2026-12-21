# P2_FIX_audit-w3-shadow_r896 — W3-SH-07..18 清零

- 日期：2026-12-22｜owner：audit-w3-shadow｜来源：`reports/fusion/qa/P2_TRIAGE_r896.md` → `## audit-w3-shadow`（12 条）
- 范围：`src/risk_forecast.py`、`src/shadow_evidence_store.py`、`src/autonomous_risk_shadow.py` + tests
- **12/12 fixed**（11 条先红后修 + W3-SH-18 错误保证的注释更正与反例测试）；already_fixed 0 / wontfix 0 / 未静默丢项 0
- 未改其他 owner 文件；未 commit、未重启、未调模型、未打印 key。pytest **未设 PYTHONIOENCODING**。
- 原始输出：`reports/fusion/qa/p2_tests_audit-w3-shadow.txt`；状态 JSON：`reports/fusion/qa/p2_status_audit-w3-shadow.json`

## 测试证据

| 阶段 | 结果 |
|---|---|
| 先红：`pytest -q tests/test_p2_audit_w3_shadow_r896.py` | **13 failed, 2 passed in 1.10s** |
| 修后新测试：同文件 | **15 passed in 1.57s** |
| 相关回归（11 文件，含新测试与既有 P1 测试） | **169 passed, 3 warnings in 10.32s** |
| 额外集成回归（`test_mainpath_orchestrator_r788.py`、`test_zone_registry.py`、`test_streaming.py`） | **75 passed in 1.38s** |
| W3-SH-13 并发用例重复 3 次 | 1 passed ×3（1.99s / 1.34s / 1.33s） |
| py_compile 5 文件 + git diff --check | exit 0 |

先红实测中 **W3-SH-09 的首个夹具曾误用等长（feature 1 个、weights 1 个）**，已改为 2 weights vs 1 feature；旧 `from_dict` 没有任何长度校验，同样会接受这个坏模型，所以修复前该用例必失败。红测日志保留原样并在 `p2_tests_audit-w3-shadow.txt` 中加了说明。W3-SH-08 的两个断言（阈值 0.6 包含、0.9 不包含）也先红后绿。

## 总表

| ID | 处置 | 改动要点 / 证据 | 测试 |
|---|---|---|---|
| W3-SH-07 | fixed | 0 报告/0 有标签报告抛 ValueError；`allow_nan=False`；加 `label_coverage` | `test_w3_sh07_evaluate_empty_reports_raises`；`..._metrics_serialize_with_strict_json` |
| W3-SH-08 | fixed | `forecast()` 用 `self.thresholds[rt]`（默认 0.5）替代硬编码 0.9；规则并集/uncertain 排除/0.85 展示不变 | `test_w3_sh08_forecast_uses_per_type_thresholds` |
| W3-SH-09 | fixed | `from_dict` 校验所有模型的 weights 长度 == feature 数、缺失模型、非有限数、阈值 [0,1] | `test_w3_sh09_from_dict_rejects_weight_feature_length_mismatch`；`..._missing_risk_model` |
| W3-SH-10 | fixed | 未标注报告不参与、不再当全负；返回 `label_coverage`；全无标签抛错；训练跳过并在 CLI 打印被忽略数 | `test_w3_sh10_unlabeled_reports_are_skipped_and_counted`；`..._all_unlabeled_raises...` |
| W3-SH-11 | fixed | 证据 source 键改名 `gate_confirmed_emitted`，直接反映 gate invariant，去掉误导的 `gate_auto_confirm_allowed` | `test_w3_sh11_source_exposes_gate_confirmed_emitted_not_auto_allowed` |
| W3-SH-12 | fixed | `FRAME_AUTO_CANDIDATE` 额外硬性要求 `gate_frame == rule_reentry_required`；畸形组合落 human | `test_w3_sh12_auto_candidates_require_reentry_gate_frame` |
| W3-SH-13 | fixed | root 级进程内 RLock + OS 文件锁（msvcrt/fcntl），线程局部深度可重入；5 个写入口都加锁 | `test_w3_sh13_two_store_instances_serialize_append_mirror` |
| W3-SH-14 | fixed | append/verify fallback 共用 `sha(prev + canonical record)`；fallback verify 也查 index/seq | `test_w3_sh14_fallback_hash_matches_append` |
| W3-SH-15 | fixed | audit 读取异常不再吞：返回 `ok:false` + `audit_read_failed`，先于「no mirrors」早退 | `test_w3_sh15_audit_read_error_sets_verify_not_ok` |
| W3-SH-16 | fixed（修正原措辞） | withdraw 用自身语义校验：reviewer、reviewed_at、draft_version + 至少一个撤回目标；不再要求空的 review_id | `test_w3_sh16_withdraw_mirror_missing_fields_is_reported` |
| W3-SH-17 | fixed | 删除训练集 F1 阈值扫描，阈值固定 0.5，消除训练标签选阈值带来的乐观偏差 | `test_w3_sh17_train_keeps_fixed_threshold_no_train_set_f1_tuning` |
| W3-SH-18 | fixed（文档/测试断言） | 删除「混合 F1 不低于规则」假保证；测试改名并加并集降 F1 的反例（0.2→0.1333） | `test_w3_sh18_hybrid_union_can_lower_macro_f1` |

## 逐条详情

### W3-SH-07 — empty evaluation now fails loudly

- **问题**：0 报告时 `evaluate_forecast` 仍返回 NaN 的 Brier/ECE、空 risk_coverage；CLI exit 0 写非标准 JSON。
- **修**：`risk_forecast.py:611-619` 在 `_split_labeled_reports` 之后校验：report 总数为 0 → `ValueError("no *_report.json found under ...")`；有报告但全都无标签 → `ValueError("no labeled reports...")`。`cmd_eval` 写 JSON 改为 `allow_nan=False`（:784）。`label_coverage` 随 metrics 返回（:728）。非空评估有标签时 Brier/ECE 是有限值（测试用 strict json 验证）。
- **测试**：空目录必须抛错；单个有标签报告 `json.dumps(metrics, allow_nan=False)` 成功。

### W3-SH-08 — use saved per-type thresholds in production forecast

- **修**：`risk_forecast.py:399-403` 模型增量条件由 `p >= 0.9` 改为 `p >= float(self.thresholds.get(rt, 0.5))`；`rule_confirmed` 原样并入、`rule_uncertain` 仍排除、展示概率 0.85 安全底线不动。
- **测试**：权重 0、bias 0.8 → 概率约 0.69；阈值 0.6 五个类型全预测，0.9 一个都不预测（旧代码恒空）。
- **备注**：旧保存模型仍带旧阈值，新 `forecast` 会真正用它们；这是本次修复的字面目的。结合 W3-SH-17，新训练模型阈值固定 0.5。

### W3-SH-09 — load-time model validation

- **修**：`risk_forecast.py:479-527` 的 `from_dict` 检查 `models` 是 mapping、RISK_TYPES 每类模型都在、weights 列表长度等于 `len(feature_names)`、权重与 bias 为有限浮点、`feature_names` 为非空字符串列表、thresholds 有限且在 [0,1]。缺失/不匹配 → `ValueError` 指明类型或长度。
- **测试**：1 个 feature 对 2 个 weights 抛 ValueError；只给 ppe_missing 模型抛 ValueError。通过加载仓库现有 `models/risk_forecast.json`（52 features/5 models）验证兼容。

### W3-SH-10 — unlabeled reports are skipped and counted

- **修**：新增 `_split_labeled_reports(reports, labels)`（`risk_forecast.py:593-604`）：仅保留 `sid in labels` 的报告；`label_coverage={reports_total,labeled,unlabeled,missing_sample_ids}`。`evaluate_forecast` 的 `truth = set(labels[sid])` 只对已标注样本；无任何已标注报告直接抛错；返回 `label_coverage`（:728）。`_load_samples_with_coverage`（:748）用于训练；旧 `_load_samples` 保留为薄包装，跳过未标注；`cmd_train`/`cmd_eval` 打印 ignored 数量。
- **测试**：x1 有标签、y1 无标签 → sample_count=1、per_sample 仅 x1、`label_coverage.unlabeled=1`、`missing_sample_ids=['y1']`、`_load_samples` 长度 1；全无标签抛 ValueError（旧行为 sample_count=1、auc/brier 全对空标签）。没有改 `evaluate.py`。

### W3-SH-11 — evidence source key matches the actual gate invariant

- **修**：`autonomous_risk_shadow.py:324` 把 `"gate_auto_confirm_allowed": invariants.confirmed_emitted is True` 改为 `"gate_confirmed_emitted": invariants.confirmed_emitted is True`。不新增任何可被误读的 auto-confirm 授权字段。
- **测试**：`_project_candidate` 的 evidence.source 含 `gate_confirmed_emitted is False`，不含旧键。

### W3-SH-12 — inconsistent gate frame cannot grant auto_candidate

- **修**：`autonomous_risk_shadow.py:663-666` 的 auto 分支增加 `gate_frame == _GATE_F_REENTRY`（`rule_reentry_required`）。`no_candidate` 帧带 auto 候选的伪造/畸形 gate 输出不再进入 auto，而是落入最后 else 的 human_review_required，符合 docstring 的「其余不一致状态 fail-closed」。正常 gate 的 reentry+全 auto 路径仍为 auto（既有测试全通过）。
- **测试**：monkeypatch gate 返回 `frame_decision=no_candidate` + candidate `rule_reentry_required, any_high_confidence=True` → 旧 auto_candidate，新 human_review_required。

### W3-SH-13 — cross-instance / cross-process store writer lock

- **修**（`shadow_evidence_store.py:86-138`）：模块级 `_STORE_PATH_LOCKS` 为每个 store root 存一个共享 `threading.RLock`；`_exclusive_store_lock(root)` 先拿进程锁，再用 `.shadow_evidence_store.lock` 一字节 OS 文件锁（Windows `msvcrt.LK_LOCK`，POSIX `fcntl.flock`）。线程本地 depth 让 `append_mirror_record → append_ledger_entry` 这类嵌套只拿一次文件锁；异常路径 reset depth。5 个写入口改为 `with self._lock, _exclusive_store_lock(self.root):`（:272,306,762,878,940）。进程崩溃由 OS 释放文件锁，锁文件保留无害。
- **测试**：两个独立 `ShadowEvidenceStore` 实例 + barrier + 0.2s slow `load_ledger` 的 race；修复前 `len(ledger)==1`/失败，修复后 2 条、verify ok。用例连续 3 次通过。
- **后续 handoff（不计未解决问题）**：`audit-review` 的 `human_review_loop._evidence_critical` 仅覆盖同进程（其注释也写了需 store 级跨进程锁）；建议在该上下文内额外 `with shadow_evidence_store._exclusive_store_lock(self.evidence_store.root):` 包住 predict `_next_ledger_index` → mark → append 整个区间。未改其文件。写入见 status JSON `followup_handoffs`。

### W3-SH-14 — fallback hashing consistent

- **修**：新增 `_record_hash_fallback(prev, record)`（`shadow_evidence_store.py:64-72`）；`append_ledger_entry` fallback、`append_mirror_record` fallback 与 `verify_ledger` fallback 共用；verify fallback 同时检查 `entry.index`、`prev_hash`、`record_hash` 和 `record.seq`（旧 verify 把 `{index,record}` 整块再 hash，必然 mismatch）。
- **测试**：monkeypatch `_orch_verify_ledger=None, _orch_compute_record_hash=None` → append_mirror_record ok，verify ok、n=1。

### W3-SH-15 — audit read error is fail-closed

- **修**：`verify_review_bindings` 中记录 `audit_error`（`shadow_evidence_store.py:500-514`），`bad(None,"audit_read_failed",detail=...)` 并立即返回 `ok:false`，位于 `if not mirrors and not ever_appended...` 之前。旧代码 `except Exception: audit_rows=[]` 会把曾经镜像的缺失 action 归为 legacy。
- **测试**：写坏 `store_audit.jsonl` 后 `verify_review_bindings(entries=[])` 返回 ok false 且 errors 含 audit_read_failed（旧代码 ok true + no mirrors）。

### W3-SH-16 — withdraw-specific validation (original wording corrected)

- **重要语义**：原审计标题说缺 `event_id/review_id` 应被发现，但真实 `human_review_loop.record_draft_withdrawal()` 生成 `review_id: ""`，用 `withdrawn_review_id` / `feedback_id` / `case_ids` 标识撤回，缺 review_id 是合法设计。不能照搬普通 review mirror 的必填列表。
- **修**：`shadow_evidence_store.py:532-544` 在 `action == "withdraw"` 的 continue 前检查 `reviewer`、`reviewed_at`、`draft_version`，且至少一个撤销目标（`withdrawn_review_id` / `feedback_id` / `case_ids`）；有任意缺失 → `withdraw_mirror_missing_field` / `withdraw_mirror_missing_target`。后续的 draft withdrawn / case withdrawn 检查保持。
- **测试**：一个只有 action=withdraw 的空 mirror → errors 含 `withdraw_mirror_missing_field`。既有 reviewloop 回归（含真实 withdrawal）通过。

### W3-SH-17 — no training-set threshold tuning

- **修**：删除 `RiskForecaster.train` 里按训练标签扫 0.2..0.7 取 max F1 阈值的整段（旧 `risk_forecast.py:372-390`）；`thresholds[rt]` 一律 0.5（新 :371-374 周围）。不再有 train 集阈值选择的乐观偏差，也未引入验证集/leakage。`RiskForecaster.to_dict` 仍输出 thresholds，兼容旧模型；旧模型保存的旧阈值会被 W3-SH-08 的 forecast 使用。
- **测试**：用同一旧 fixture（旧阈值会变 0.2/0.25）训练后断言全部 threshold == 0.5。

### W3-SH-18 — remove the false “hybrid never worse” guarantee

- **事实**：`rule_positive ∪ model_positive` 只保证 recall 不降，新加 FP 可降低 precision/F1。这里原注释是错保证，并非算法 bug。
- **修**：`risk_forecast.py:412-415` 注释改为明确「不保证 F1 不低于规则基线；模型命中可能只是 FP」。`tests/test_iter_forecast_evolution.py` 旧 `test_evaluate_forecast_hybrid_not_worse_than_rule` 改名为 `test_evaluate_forecast_hybrid_fixture_observation_not_a_guarantee` 并加注释：仅该固定 fixture 的观察，不是保证（原断言仍保留且通过）。没有改算法来拍数字。
- **测试反例**（`test_w3_sh18_hybrid_union_can_lower_macro_f1`）：规则在 ppe_missing 上完美，bias=3 模型在正常样本上把 4 个其它类型全报高概率 → `rule_macro_f1=0.2`，`hybrid_macro_f1` 降到约 0.1333，断言 `rule_macro_f1 > hybrid_macro_f1`。该测试验证既有实际行为，不是 red->green 的行为 bug 修复。

## 文件级改动

| 文件 | 内容 |
|---|---|
| `src/risk_forecast.py` | 0 报告/0 标签抛错；label_coverage；训练集阈值扫描删除；forecast 使用 thresholds；from_dict 完整校验；allow_nan=False；混合 F1 注释改真话 |
| `src/shadow_evidence_store.py` | 进程内 root 共享 RLock + OS 文件锁、可重入；5 个写入口加锁；fallback hash helper/verify seq；audit_read_failed；withdraw 专属校验 |
| `src/autonomous_risk_shadow.py` | evidence source 键改名；auto frame 需 reentry gate frame |
| `tests/test_p2_audit_w3_shadow_r896.py` | 新 15 条（覆盖 07..18）；先红 13 failed/2 passed 后全绿 |
| `tests/test_iter_forecast_evolution.py` | W3-SH-18 去掉旧测试名里的假保证，断言保留 |

## 未做 / 后续

- 12 条均已逐条落账；无 already_fixed / wontfix / 静默丢弃。
- 唯一跨 owner 后续：`human_review_loop._evidence_critical` 的跨进程临界区建议（见 W3-SH-13），不改变本 owner W3-SH-13 fixed 状态。
- 未运行全仓全部 ~3700 测试（其他 owner 正在并行改文件）；已跑 14 个相关文件 + 3 个额外集成文件共 **169 + 75** 条全通过，并做 py_compile/diff --check。
- 未 commit、未重启服务、未改 `evaluate.py` 或其他 owner 源码。
