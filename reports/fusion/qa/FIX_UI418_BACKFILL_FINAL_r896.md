# FIX_UI418_BACKFILL_FINAL_r896 — UI4-18 / UX-05 旧报告与 PDF LLM 状态回填

- 日期：2026-12-22（Asia/Shanghai）
- 执行：audit-agents（用户令 [07:13 UI4-18 旧报告/PDF 回填]）
- 范围：`src/llm_trace_display_r896.py`（新增纯显示 helper）、`src/report_pdf_r875.py`、`scripts/backfill_ui418_llm_status_r896.py`（新增）、`tests/test_ui418_backfill_r896.py`（新增），以及 `reports/sessions/**/*_report.json` 的**实际回填**。
- 未改 `app/server.py`、`ui/index.html`（本轮分别由 audit-server-4 / UI1-02 owner 独占）；未 commit、未重启、未删数据。

## 1. 问题与口径

旧报告 `traces[]` 没有 `llm_status/llm_attempted`（本轮实测 8 个 `_report.json` 全缺）。其中 6 个 `mode=mock`、2 个 `mode=api`。旧 mock 报告里仍带「风险分析 Agent 的模型调用失败，已回退为规则默认等级。」（1 个报告），UI 旧逻辑和 PDF 会把它当真实失败，与「尝试 0 次 / 演示」矛盾。

- 新报告：按 `llm_status`（`ok` / `skipped_not_enabled` / `failed_exception` / `invalid_json`）与 `llm_attempted` 正常显示。
- 旧报告：只有 `mode=mock` 等可证实证据才归一成“演示：未调用真实模型…”。`mode=api` 且无字段的旧报告留 unknown：**不写字段、不擅自改写原有失败文本**。
- 显示层只改「显示」，不改 `verdict / confidence / findings`，也不改 JSON 里的原始 `conflicts`。

## 2. 代码改动

### 2.1 纯显示口径：`src/llm_trace_display_r896.py`（新增）

与 `ui/index.html` 的 `traceLlmStatusText` / `traceUiConflicts` 对齐：

- `trace_llm_status_text(trace, report_mode)`：`skipped_not_enabled` → `演示：未调用真实模型，按规则默认等级。`；`failed_exception` → `模型调用失败（真实调用异常）。`；`invalid_json` → `模型返回无法解析（已尝试调用）。`；`ok` → `已调用成功。`；`llm_attempted` true/false 兜底；旧 mock 无字段 → 保守显示演示。
- `trace_display_conflicts(trace, report_mode)`：仅当有效 `skipped`（`skipped_not_enabled` / `llm_attempted is False` / `mode=mock` 且无字段）才把含「模型调用失败」的旧冲突归一为演示文；含「处置建议」走 `演示：未调用真实模型，保留确定性规则建议。`；失败/无效 JSON/api unknown 原样保留。
- `trace_llm_attempted_label`：是 / 否 / 未记录。
- 全部为纯函数，不修改入参；PDF 与回填脚本、测试共用。

### 2.2 PDF：`src/report_pdf_r875.py`

- `build_report_html` 导入上述 helper，新增「**模型调用状态（与工作台同口径）**」块：表列 Agent / 模型调用状态 / 真实调用 / 来源（`llm_status_source`）。
- 该块列出有 LLM 字段、有「模型调用失败」冲突、或 `风险分析 Agent` 的 trace；对旧 api 无字段显示「未记录（旧报告无该字段）」，不推断、不写数据。
- 冲突/说明用 `trace_display_conflicts`；旧 mock 的「模型调用失败」在 PDF 里归一为演示，真实 `failed_exception` 原样保留。
- PDF 的模型调用 meta 在 `mode=mock` 下改为「模拟调用 N 次（未真实调用）」，与 UI round2 同口径（api 仍「模型调用 N 次」）。
- 未改 `build_report_html` 的既有风险概览/发现/建议/边界/签字等业务内容与数字。

### 2.3 回填脚本：`scripts/backfill_ui418_llm_status_r896.py`（新增）

- 只扫描 `reports/sessions/**/*_report.json`（默认）。
- **默认 dry-run**；`--apply` 才先备份、写回、写 manifest。支持 `--dry-run`、`--sessions-root`、`--backup-dir`、`--manifest`，可重复跑。
- 仅当 `mode == "mock"` 且「风险分析 Agent」trace 缺 `llm_status` 等字段时写入：
  - `llm_status: "skipped_not_enabled"`
  - `llm_attempted: false`
  - `llm_status_source: "backfill_legacy_mock"`
- `mode=api` 且缺字段：不写字段，manifest 记 `action: "unknown"`；已有字段（新报告）不动，记 `already_annotated`。
- 只对「风险分析 Agent」trace 的上述字段赋值；原 `conflicts` 文本不改，findings/verdict/confidence 等不动；写入后二次跑不会重写。
- 备份文件用 `.json.bak` 后缀，避免被 `*_report.json` 扫描误收；manifest 记录 before/after sha256、备份路径、trace_index、fields_added。

## 3. 现有旧报告实际应用（不是只在测试）

### 3.1 实际统计（manifest）

`reports\fusion\qa\UI418_BACKFILL_MANIFEST_r896.json`：

```json
{"backfilled": 6, "would_backfill": 0, "already_annotated": 0,
 "unknown": 2, "no_risk_trace": 0, "errors": 0}
```

- 扫描：**8** 个旧 `*_report.json`（`reports/sessions/**`；实际均在 session 子目录里）。
- 回填：**6** 个 `mode=mock` 报告 → 各给「风险分析 Agent」trace 写入 3 个字段。
  - `20261129_153326_台面丙酮_高锰酸钾`
  - `20261129_153426_acetone_potassium_permanganate`
  - `20261129_153432_acetone potassium permanganate spill`
  - `20261129_154008_acetone potassium permanganate spill`
  - `20261211_103051_synth_ppe_missing_01`
  - `20261211_110058_348889_synth_ppe_missing_02`（原含旧「模型调用失败」冲突；原冲突字符串保留，UI/PDF 归一显示）
- unknown：**2** 个 `mode=api` 的旧 `risk_044` 报告（`20261221_181515_808184_risk_044`、`20261221_181628_777076_risk_044`）——缺字段且无证据，不改 JSON，只在 manifest记 unknown（其 sha before == after）。
- 每个被回填报告 backup 文件保存在 `reports\fusion\qa\ui418_backfill_backup_r896\<session 子目录>\<name>_report.json.bak`；manifest 共 8 条记录，包含 8 个备份的 before sha256、after sha256、trace_index、fields_added；总备份 194216 bytes（8 个 `.bak`）。
- 幂等复核：apply 后再 `--dry-run` 及第二次 `--apply` 均为 `backfilled: 0, would_backfill: 0, already_annotated: 6, unknown: 2`，报告字节未再变化。
- 内容复核（`UI418_BACKFILL_VERIFY_r896.txt`）：用备份原文件重跑 `backfill_report` 与当前文件完全相等（证明只加了目标字段）；所有 before/after sha256 与当前文件一致；错误为空；`all_ok: true`。

### 3.2 旧 PDF / HTML 证明

用**实际回填后的** `20261211_110058_348889_synth_ppe_missing_02_report.json` 调用 `build_report_html`，输出：
`reports\fusion\qa\UI418_BACKFILL_OLD_MOCK_PDF_HTML_r896.html`

校验（`UI418_BACKFILL_VERIFY_r896.txt`）：

- `old_mock_pdf_has_failure: false`（旧 mock 的 PDF 不再出现「模型调用失败」）
- `old_mock_pdf_has_demo: true`（出现「演示：未调用真实模型，按规则默认等级。」）
- `old_mock_pdf_has_mock_calls: true`（「模拟调用…未真实调用」）
- `all_ok: true`

修复前/后统计文件：`UI418_BACKFILL_DRY_RUN_BEFORE_r896.txt`（8 扫描 / 6 would / 2 unknown）→ apply（6 changed）→ `UI418_BACKFILL_DRY_RUN_AFTER_r896.txt`、`UI418_BACKFILL_SECOND_APPLY_STDOUT_r896.txt`（0 changed）。

## 4. 测试（红 → 绿）

新增 `tests/test_ui418_backfill_r896.py`（10 条）：

- 实现前：`pytest` 在收集期失败（缺 `llm_trace_display_r896` / `backfill_ui418_llm_status_r896` 新模块，红）→ 实现后 **10 passed**（0.13s）。
- 已验证：旧 mock 回填字段与来源、重复跑幂等、dry-run 不写、backup/manifest、api unknown 字节不变、原 findings/confidence/原冲突文本不变、新 `ok` 报告不被覆盖。
- PDF：旧 mock 无「模型调用失败」且有演示文+模拟调用；旧 api 无字段显示「未记录」不编造；真实 failed_exception 保留原失败文案；invalid_json / ok 文案正确。

干净回归（排除正被 UI1-02 并发修改的纯 UI 测试）：

```
pytest tests\test_ui418_backfill_r896.py tests\test_report_pdf_r875.py \
       tests\test_ux05_agents_llm_status.py tests\test_agents_r896_fixes.py \
       tests\test_p2_agents_r896.py -q --color=no
```

**67 passed in 2.67s**（exit=0；原始输出 `reports\fusion\qa\UI418_BACKFILL_PYTEST_r896.txt`；未设置 `PYTHONIOENCODING`）。

透明备注：同批加入 `tests\test_ui_p1_round2_r896.py` / `tests\test_p2_ui_r896.py` 的一次运行是 88 passed, 2 failed；两条均因 `ui/index.html` 正由 UI1-02 owner 改 retention（缺少旧 `copyCleanupCommand`），不在本线文件范围，未改 UI。其它 88 项（含新 10 条与 PDF 全部）通过。

## 5. 产物

- `reports\fusion\qa\FIX_UI418_BACKFILL_FINAL_r896.md`（本文件）
- `reports\fusion\qa\UI418_BACKFILL_MANIFEST_r896.json`（before/after hashes + 备份/字段清单）
- `reports\fusion\qa\ui418_backfill_backup_r896\`（8 个 `.json.bak`）
- `reports\fusion\qa\UI418_BACKFILL_DRY_RUN_BEFORE_r896.txt`
- `reports\fusion\qa\UI418_BACKFILL_APPLY_STDOUT_r896.txt`
- `reports\fusion\qa\UI418_BACKFILL_DRY_RUN_AFTER_r896.txt`
- `reports\fusion\qa\UI418_BACKFILL_SECOND_APPLY_STDOUT_r896.txt`
- `reports\fusion\qa\UI418_BACKFILL_VERIFY_r896.txt`
- `reports\fusion\qa\UI418_BACKFILL_OLD_MOCK_PDF_HTML_r896.html`
- `reports\fusion\qa\UI418_BACKFILL_PYTEST_r896.txt`
- 代码：`src\llm_trace_display_r896.py`、`src\report_pdf_r875.py`、`scripts\backfill_ui418_llm_status_r896.py`、`tests\test_ui418_backfill_r896.py`
- 原 P1 报告指针：`FIX_UI_ROUND2_r896.md` 末尾「UI4-18 回填 final」；`FIX_UX05_AGENTS_r896.md` 末尾同指针。

## 6. 边界

- 未改 `app/server.py` / `ui/index.html`，未改 pipeline/其它 owner 文件；未 commit、未重启。
- 旧 api 报告没有可证实证据 → **留 unknown、不改**；不编造 `ok` / `failed_exception`。
- 原冲突文本保留在 JSON（可审计）；UI/PDF 显示层按状态归一。
- 旧 `_report.md` 归档未重写（保持历史原始文本）；从 JSON 生成的 UI/PDF 已修；若需回写历史 md 另需 owner 决定。
- 只对「风险分析 Agent」旧 trace 回填，未给感知/复核 trace 编造 LLM 状态。
