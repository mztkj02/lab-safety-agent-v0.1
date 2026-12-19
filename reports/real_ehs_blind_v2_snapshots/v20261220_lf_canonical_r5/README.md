# blind_v2 内部冻结快照 v20261220_lf_canonical_r5（canonical LF；语义同 r4）

- 生成：2026-12-20T00:19:31+08:00；147 行；`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false`。
- 血缘：由 `v20261219_provisional_human_override_r4`（version 2026-12-19.4）做 **canonical LF 重编码** 得到；与 r4 **语义同源**，仅统一换行并更新版本身份/说明文档；**不是新标注轮次，不是复审，不是新授权，不是金标**。
- 用途：修复回归审计发现的 clean-checkout 哈希不可复现问题（主工作树 r4 的 md/csv 为 CRLF，clean checkout 按 `.gitattributes eol=lf` 写出 LF，造成 v2.0–v2.3 共 12/16 项 SHA256 不匹配；仅换行差异，语义不变）。本目录所有文件为 LF 字节，`SHA256SUMS.txt` 在主工作树与 clean checkout 均可复现。详见 `ERRATA.md`。
- 行数/统计（与 r4 完全一致）：147 行；人工覆盖 43（no 26 / partial 8 / yes 9；provisional-only 104）；合并状态 yes 96 / partial 25 / no 26；human-status conflicts 0；human_detail_missing 0；provisional 状态 no 22 / yes 89 / partial 36；来源授权 147/147 `public_official_page_no_open_license_pending_permission`；CSV 中 `is_gold/evaluation_eligible/freeze_eligible/blind_metric_eligible` 全为 False。
- 数据内容：`snapshot_labels.csv` 为 r4 CRLF 字节逐字节 `CRLF→LF`（保留 UTF-8 BOM；28 列、147 数据行；字段与值不变）；`snapshot_manifest.json` 保留 r4 的 counts/flags/inputs/limitations/owner_instruction 等语义字段，并记录 r5 身份与 lineage/canonicalization。
- 文件（本目录共 7 个）：`.gitattributes`（`* text eol=lf`，保证本目录在 `core.autocrlf=true` 的 clean checkout 也按 LF 写出，覆盖根 `.gitattributes` 未声明的 `*.txt` 与 `snapshot_manifest.json`）、`AUTHORIZATION_DECISION.md`、`ERRATA.md`、`README.md`、`snapshot_labels.csv`、`snapshot_manifest.json`、`SHA256SUMS.txt`。
- 校验：`SHA256SUMS.txt` 为 6 项、相对路径、LF、按路径排序，覆盖除自身外的全部 6 个文件（**不含自身**：文件无法包含自己的 SHA-256）；`SHA256SUMS.txt` 自身的 bytes/sha256 记录在本目录之外的 `reports/fusion/blind_v2_snapshot_lf_canonical_r750.md` 与 `.json`。验证命令：Git Bash/WSL 中 `cd reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5 && sha256sum -c SHA256SUMS.txt`；或从仓库根目录用 Python 按相对路径逐项复算（见 fusion 报告）。
- 验证结果：主工作树 6/6 匹配；临时 clean worktree（detached HEAD `e3e5b486dc0ef0add150e0817f278bc6f56e4388`）中复制、暂存并重新检出后 6/6 匹配（暂存仅在临时 worktree 的私有 index 中进行）；旧快照 21 个 tracked 文件字节/mtime 未改；r4 保留不动。详见 `reports/fusion/blind_v2_snapshot_lf_canonical_r750.md`。
- 授权/限制（与 r4 相同）：用户微信仅授权内部版本化快照（原文“nolabel再發給我一次，buildv2可以先凍結”），不授权对外/再分发；来源授权仍 147 pending；104 条 provisional 未经人工复核；本版不是协议 v1.0 gold/frozen_labels，不得用于最终准确率/验收；未运行任何模型。
- 不可变：本目录生成后不再修改；后续任何修订新建版本目录并保留旧版。
