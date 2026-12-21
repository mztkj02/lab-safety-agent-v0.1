# FIX_FEEDBACK_R896 — FB-01 / FB-02 / FB-03 / S3-01 修复报告

- 修复人：audit-feedback
- 日期：2026-12-21
- 输入：`code_audit_r896_feedback.md/.json` 的 FB-01、FB-02、FB-03；`code_audit_r896_server3.json` 的 R896-S3-01
- 范围：`src/feedback_tuning_r891.py`、`src/self_evolution.py`、`tests/test_feedback_tuning_r891.py`、新增 `tests/test_fix_feedback_r896.py`；未改 `app/server.py`、`ui/index.html`，未做 FB-09 接线
- 过程：先写 5 条回归（修前 **4 failed / 1 passed**，见 `D:\XHHinfo\tmp\fix_feedback_r896_prefix_fail.txt`）→ 最小修 → 相关回归 **115 passed in 7.36s**（原始输出 `reports/fusion/qa/fix_feedback_r896_pytest.txt`）
- 约束：未 commit、未重启、未删除数据、未打印/新增 key、未联网调模型

## 修改摘要

### FB-01 — auto_case 示例伪装成「你的复核反馈」

文件：`src/feedback_tuning_r891.py`

- `EXEMPLAR_HEADING` 改为 `## 示例（本机反馈记录，含来源标注；非验收）`（`:120`），不再写「来自你的复核反馈」。
- `_exemplar_item`（`:1080`）新增 `origin` / `human_reviewed`，来源随示例块一起走（`_case_samples_for_prompt` 的 merge 也因此拿到正确来源）。
- `_exemplar_block`（`:1135`）每条追加 `来源=人工复核` 或 `来源=自动回路（非人审）`；正/负例标签去掉了「复核=」措辞；开头声明「自动回路（非人审）不是人工复核，只能作弱信号；只有 human_reviewed=True 才是人工复核」。
- 新增 `_exemplar_provenance`（`:1178`）负责标注；未带来源的旧结构样本标「来源未标注」，不会默认为人工。

守住的测试：新增 `test_fb01_exemplar_block_marks_auto_cases_as_non_human_and_keeps_provenance`；既有 `test_build_exemplars_limits_balance_and_latest_review_wins` 的字段集合断言更新为含 `origin/human_reviewed`，其余反向/可逆/注入测试未变并全过。

### FB-02 — accuracy_optin 不再当 feedback_tuning / 外部 LLM 同意

文件：`src/feedback_tuning_r891.py`

- `optin_info`（`:1943`）：`effective = feedback_value is True`，**彻底去掉 `accuracy_optin` 回退**；新增 `llm_allowed`（`:1964`，与 effective 同值）；`rule` 在只有 accuracy 时为 `accuracy_optin_not_consent`（`:1967`），明确不是同意。`accuracy_optin` 字段仍如实报告，供诊断。
- `_disabled_result` 与 CLI `status` 文案改为「仅 feedback_tuning_optin 显式布尔 true 生效；accuracy_optin 不能当本模块/外部 LLM 的同意」。
- 因此 `run_tuning(prefs={"accuracy_optin": true}, llm_call=...)` 直接走 disabled，不读库、不写、不调模型；原来 `accuracy_optin` 兼容回退的测试改为「**不是同意**」断言（`is_optin=False`、`effective=False`、fake llm 未被调用）。
- 注：`docs/FEEDBACK_TUNING_r891.md` 的旧 opt-in 表/接线清单仍提到兼容回退，**未改**（不在本次文件范围），需要文档 owner 同步；代码/测试的真实行为以本报告为准。

### FB-03 — 失败回滚不再偷偷还原旧规则库（r883 仍存在）

文件：`src/self_evolution.py`

- 把 `promote_strategy` 的确认人与开发集闸门校验抽成 `_validate_promotion`（`:853`），promote 在 `:940` 调用同一 helper，行为不变（既有 gate 测试全过）。
- `rollback_strategy`（`:1115`）现在在 `_restore_rules_snapshot` **之前**先调 `_validate_promotion(..., allow_ungated_baseline=True)`（`:1155`）；缺 dev_metrics/被拒目标会在任何写盘前抛 ValueError。
- 另加异常兜底：还原前保存原 rules 文本（`:1159`），如果 restore 后 promote 仍抛异常，写回原 rules（`:1174-1175`）再 re-raise。这样「回滚失败但规则库已换」不会再发生。`v0.9-rules-fast` 白名单仍可回滚（既有测试过）。
- 回归：`test_fb03_failed_rollback_does_not_restore_rules_snapshot` 修前失败（rules 被换成 v0.2 快照），修后通过并断言 rules 字节不变、current 不变。

### S3-01 — 「曾生效后被 superseded 的反馈来源版本」不再当草案撤回

文件：`src/self_evolution.py`

- 新增 `_FEEDBACK_DRAFT_STATUSES` 与 `_is_historical_rollback_target(version, entry)`（`:232`），与 `app/server._version_meta.can_rollback` 同口径：`accepted is True 且 status ∈ active/superseded/retired`，或白名单基线。
- rollback 现在只在 `origin ∈ FEEDBACK_ORIGINS`、**非**历史回滚目标、且（`accepted is not True` 或 status 是 pending/rejected/pending_human_confirmation/draft/withdrawn）时才走 `withdraw_feedback_draft`；历史 feedback-origin superseded（accepted=True）版本走正常「恢复配置+规则快照」路径。
- 从未生效的 feedback 草案（pending/rejected）仍会被撤回，既有 `test_reviewloop_fix_r841` 的撤回/幂等/撤销链测试保持不变并通过。
- 回归：`test_s301_previously_active_feedback_superseded_version_rolls_back`（修前 current 仍是 v0.3、v0.2 被标 withdrawn；修后 current=v0.2 且 case 未撤回、规则快照已还原）；`test_s301_never_active_feedback_draft_is_still_withdrawn` 通过。

## 测试

**修前（新回归）** `tests/test_fix_feedback_r896.py -q` → `4 failed, 1 passed in 0.14s`

- FAILED FB-01 exemplar provenance
- FAILED FB-02 accuracy_optin consent
- FAILED FB-03 failed rollback mutates rules
- FAILED S3-01 previously-active feedback superseded
- PASSED S3-01 never-active feedback draft still withdrawn

**修后（最终相关回归）**，命令：

```text
.\.venv\Scripts\python.exe -X utf8 -m pytest tests\test_feedback_tuning_r891.py tests\test_fix_feedback_r896.py tests\test_evolution_gate.py tests\test_evolution_miss.py tests\test_evolution_round2.py tests\test_selfevo_concurrency_r889.py tests\test_reviewloop_fix_r841.py tests\test_selfevo_api_r791.py tests\test_ui_click_fixes_r866.py tests\test_gui_controls_r855.py -q
```

结果：**115 passed in 7.36s**（exit 0），原始输出：`reports/fusion/qa/fix_feedback_r896_pytest.txt`。

## 变更文件

- `src/feedback_tuning_r891.py`（FB-01、FB-02）
- `src/self_evolution.py`（FB-03、S3-01）
- `tests/test_feedback_tuning_r891.py`（同步 FB-01 字段集 + FB-02 断言）
- `tests/test_fix_feedback_r896.py`（新增 5 条回归，修前失败证据见上）
- `reports/fusion/qa/FIX_FEEDBACK_R896.md`、`reports/fusion/qa/fix_feedback_r896_pytest.txt`（本报告与原始输出）

未做：FB-09 UI/API 接线、FB-10 preferences 默认项、FB-04/05/06/07/08/11/12；server/ui 未改；未 commit / 未重启 / 未删数据 / 未打印 key。
