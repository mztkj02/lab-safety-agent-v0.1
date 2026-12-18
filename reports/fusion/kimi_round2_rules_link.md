结论：真实可复现。`label_row` 仅按 `complete/visible/confidence` 选主行并覆盖 `label_status`；`positive/negative` 虽检测冲突，却未在仅含 `missing/illegible` 时统一状态。反序输入即可使低质量 `missing` 覆盖高质量 `illegible`。

最小修复：选主行后，若 `statuses` 仅含否定且含 `illegible/unreadable`，强制 `target["label_status"]="illegible"`（或按否定严重度选状态），并补双向顺序测试。
---

Lead verification (2026-12-18): ran both input orders of the exact Kimi example through `_link_reagent_checks`; both return `label_status=illegible`, `label_check_complete=True`, `confidence=0.95`. The claimed low-quality missing overwrite did not reproduce; no code change.
