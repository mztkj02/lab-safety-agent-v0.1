# blind_v2 内部快照 canonical LF 新版本 r5（`v20261220_lf_canonical_r5`）— task-112 交付报告

- 执行：`snapshot-v24-r750`（CommandCode）；task-112；rev1 生成 2026-12-20T00:29:25+08:00；**rev2（提交后复验追加）2026-12-20T00:32:55+08:00**（Asia/Shanghai）。
- 范围：只新增 `reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/` 与本报告（`.md`/`.json`）；**未改**任何旧快照、标签、gold、授权、默认指针；**本 agent 未 git commit/push**（Lead 于 2026-12-20T00:30:38+08:00 把 r5 与 rev1 报告提交为 `a9286f3d5587a0803f71a187029ab10cd019302f`；rev2 仅在此基础上给外部报告追加“提交后 clean checkout 直接复验”证据，未动 r5 字节）；未调用模型/API。
- 配套结构化数据：`reports/fusion/blind_v2_snapshot_lf_canonical_r750.json`（本报告全部数值/哈希的机器可读版）。

## 0. 结论摘要

1. **新快照已建**：`reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/`（snapshot_id `blind_v2_v20261220_lf_canonical_r5`，version `2026-12-20.5`，created_at `2026-12-20T00:19:31+08:00`）；共 **7 个文件**、**147 数据行（28 列）**，目录内全部文件 **LF、0 个 CR/CRLF**。
2. **与 r4/v2.3 语义同源**：`snapshot_labels.csv` 是 r4 CRLF 字节逐字节 `CRLF→LF`（保留 UTF-8 BOM；`86752 B → 86604 B`，差 148 B = 148 个 CRLF 行尾），解析出的 147 行/28 列/每个字段值完全相等；manifest 的 counts/flags/inputs/limitations/owner_instruction 与 r4 完全一致；授权状态、is_gold、eligibility、conflicts、human/provisional/merged 计数均未变。**不是新标注轮次、不是复审、不是新授权、不是金标**。
3. **可移植校验**：`SHA256SUMS.txt` 按最终 LF 字节重算，6 项（覆盖除自身外的全部 6 个文件），相对路径、按路径排序、LF。**SHA256SUMS.txt 不含自身**（文件无法包含自己的 SHA-256）；其自身 `bytes=500`、`sha256=e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599` 仅记录在本报告/JSON 中。
4. **主工作树验证**：`6/6` 哈希匹配，7 文件均为 LF，无未列入/缺失文件，自身未列入；r4 vs r5 计数解析一致。
5. **clean checkout 验证**：临时 `git worktree`（detached HEAD `e3e5b486dc0ef0add150e0817f278bc6f56e4388`）中，同一 r4 的 `SHA256SUMS` 复现为 **1/4 通过、3/4 不匹配**（AUTH/README/CSV 的 md/csv 由 CRLF→LF，manifest 仍 CRLF 而通过；4 个旧快照合计 16 项中 **12/16 不匹配**，与回归审计一致）；把 r5 复制入该 clean worktree 后 **6/6 通过**；再在临时 worktree 私有 index 暂存、删除物化文件并 `git checkout-index -f -a` 重新检出后，`git ls-files --eol` 全部 `i/lf w/lf attr/text eol=lf`，**6/6 仍通过**，与主工作树逐字节一致。
   - **提交后复验（rev2，更强证据）**：Lead 提交 `a9286f3` 后，在全新 detached clean worktree（`D:\XHHinfo\tmp\snap_r750_cleanwt_commit`，直接检出 `a9286f3`，**无需复制/暂存 r5**）中直接复验：r5 由 commit 自带，`git status --short -- reports/real_ehs_blind_v2_snapshots` **0 行**，`git ls-files --eol` 全部 7 文件 `i/lf w/lf attr/text eol=lf`，`SHA256SUMS` **6/6 通过**，147 行与计数同 r4，见 §3.4。
6. **旧快照未改**：写入前基线 21 个旧快照文件（4 个旧目录 × 5 + `ERRATA_v2.2_v2.3.md`），写后 **21/21 存在、SHA-256 一致、字节数一致、mtime 一致**；`git diff` 旧快照路径为空，rev1 写后 `git status --short reports/real_ehs_blind_v2_snapshots` 只多出 `?? .../v20261220_lf_canonical_r5/`（Lead 提交 `a9286f3` 后该路径跟踪状态干净，见 §3.4；`git diff 63d6663 a9286f3` 在快照目录只有 r5 的 7 个新增文件，旧快照 0 改动）。
7. **边界不变**：仍为内部非金标快照——`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false`、`model_run_count=0`；来源授权 147/147 `public_official_page_no_open_license_pending_permission`（pending）；人工覆盖 43（no 26 / partial 8 / yes 9），provisional-only 104 未人审；conflicts 0、human_detail_missing 0。**不得用于最终准确率/验收，不得对外分发**。

## 1. 新快照目录与文件清单

目录：`reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/`

| 文件 | bytes | SHA-256（LF 最终字节） | CRLF | LF 行数 | 列入 SHA256SUMS | 说明 |
|---|---|---:|---|---:|---|---|---|
| `.gitattributes` | 206 | `9f748dcf870841f9c7aeb3fa4404d15b8a1b7bcc64e5e5c8a3727f3774d5671c` | 0 | 3 | 是 | 新增目录级属性 `* text eol=lf`；防 clean checkout 把 `.json`/`.txt` 按 CRLF 写出 |
| `AUTHORIZATION_DECISION.md` | 1391 | `e8a16aa9b98f74e5ada5705f06f31a1cdb11daabcb22c3e8c54156d1b96a37be` | 0 | 8 | 是 | r5 版授权记录；保留 2026-12-19 原始记录与微信原文；不构成新授权 |
| `ERRATA.md` | 2770 | `508afff80afff37517415cb057ece2aaaf8677416b441357302583701f646562` | 0 | 8 | 是 | r5 ERRATA：r4 CRLF 校验问题与 canonical LF 重编码说明 |
| `README.md` | 3396 | `2d034763a33d9f596d01d02cb43facdeafabc0cb02272d4155ed6a2581b38984` | 0 | 12 | 是 | r5 README：血缘、计数、校验、自排除说明、限制 |
| `SHA256SUMS.txt` | 500 | `e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599` | 0 | 6 | **否（自身排除）** | 6 项相对路径清单；自身 hash 只记在本报告/JSON |
| `snapshot_labels.csv` | 86604 | `9078473ead778e3fc07bfe6ddc38f720faf0d70ee9c780f0ad2a1a970d59b294` | 0 | 148 | 是 | r4 CSV 仅 `CRLF→LF`；UTF-8 BOM 保留；28 列 × 147 数据行 |
| `snapshot_manifest.json` | 7083 | `5f86ad7e0dd6d3e2ac0a03e8e2c24a3be1a155bfa5e43f649d4fc4aa2696aef0` | 0 | 154 | 是 | r5 manifest：r4 counts/flags/inputs/limitations 不变；更新 r5 身份/outputs 并添加 lineage 等元数据 |

`SHA256SUMS.txt` 原文（LF，6 行）：

```text
9f748dcf870841f9c7aeb3fa4404d15b8a1b7bcc64e5e5c8a3727f3774d5671c  .gitattributes
e8a16aa9b98f74e5ada5705f06f31a1cdb11daabcb22c3e8c54156d1b96a37be  AUTHORIZATION_DECISION.md
508afff80afff37517415cb057ece2aaaf8677416b441357302583701f646562  ERRATA.md
2d034763a33d9f596d01d02cb43facdeafabc0cb02272d4155ed6a2581b38984  README.md
9078473ead778e3fc07bfe6ddc38f720faf0d70ee9c780f0ad2a1a970d59b294  snapshot_labels.csv
5f86ad7e0dd6d3e2ac0a03e8e2c24a3be1a155bfa5e43f649d4fc4aa2696aef0  snapshot_manifest.json
```

### 关于 SHA256SUMS 自身与目录级 `.gitattributes`

- **自排除**：`SHA256SUMS.txt` 覆盖目录内除自身外的全部 6 个文件（含 `.gitattributes`、`ERRATA.md`、`snapshot_manifest.json`），不包含自身。其自身 `500 B` / SHA-256 `e2f42c02…` 由本报告与同名 `.json` 在目录外记录（本报告/JSON 不被快照清单哈希）。
- **为什么新增 `.gitattributes`**：根 `.gitattributes` 只写了 `*.md`、`*.csv`、`*.py`、`*.jsonl`、`dataset/*.json` 等，**未覆盖 `*.txt` 与 `snapshot_manifest.json`**；本机全局 `core.autocrlf=true`。clean checkout 会把未声明的文本按 CRLF 写出（r4 的 manifest 在 clean worktree 中即 120 CRLF/5140 B），这会让 LF 规范化的 manifest 哈希再次失灵。r5 目录级 `.gitattributes` 设 `* text eol=lf`，使该目录所有文件（含 `.json`、`.txt`）在 clean checkout 强制 LF。实测 `git ls-files --eol` 全部 7 个文件均为 `i/lf w/lf attr/text eol=lf`；根 `.gitattributes` 未改。

## 2. 与 r4/v2.3 的同源关系与“仅换行”证据

来源：`reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override_r4/`（snapshot_id `blind_v2_v20261219_provisional_human_override_r4`，version `2026-12-19.4`，created_at `2026-12-19T17:40:58+08:00`）。

### 2.1 标签 CSV（数据文件）：仅 EOL 变化

| 项 | r4（主工作树原字节） | r5（新规范字节） |
|---|---|---|
| 字节数 | 86752 | 86604（差 148 = 148 行 × 1 B） |
| CRLF 数 / 裸 LF 数 | 148 / 0 | 0 / 148 |
| SHA-256 | `11aafb0728a73666c8b56555b57af9fd9c87ccb854e264e93981f3055700e2c9` | `9078473ead778e3fc07bfe6ddc38f720faf0d70ee9c780f0ad2a1a970d59b294` |
| r4 原字节 `CRLF→LF` 后的字节是否等于 r5 | — | **是**（`True`） |
| 该 LF 字节哈希 | `9078473e…`（r4 CRLF→LF 归一后） | 等于 r5 哈希 `9078473e…` |
| 解析结果 | 147 数据行 × 28 列，UTF-8 BOM | 与 r4 逐行逐字段相等（`rows4 == rows5`）；sample_id 唯一 147 |

- r4 `SHA256SUMS.txt` 中的 CSV 条目 `11aafb07…` 对应其 **CRLF** 字节；r5 新清单条目 `9078473e…` 对应其 **LF** 字节。两者是同一份 CSV 内容的两种换行序列化，非内容变更。
- 除 148 个 `\r\n→\n` 外没有任何字节改动；UTF-8 BOM（`EF BB BF`）保留；无字段/值/顺序/BOM 变更。

### 2.2 Manifest 与说明文档：语义字段不变、r5 身份/说明更新

- `snapshot_manifest.json`：counts、is_gold、blind_metric_eligible、public_release_allowed、protocol_frozen_labels、model_run_count、dataset、protocol_version_reference 等语义字段、owner_instruction、inputs、limitations、conflicts_pending、human_detail_missing、detail_missing_ids 均与 r4 **完全一致**。
- manifest 必须更新的版本身份字段：`snapshot_id`、`version`（2026-12-20.5）、`created_at`、`outputs`（指向 r5 CSV 的新字节数/哈希）、`files_snapshot_dir`；新增 `canonical_line_endings`、`lineage`、`canonicalization`、`sha256sums` 元数据。因此 manifest 并非“仅 EOL 不同”（其 LF 化后哈希 `5547e733…` 与 r5 哈希 `5f86ad7e…` 不同是预期且必要的，避免 r5 冒充 r4）。
- `README.md` / `AUTHORIZATION_DECISION.md`：针对 r5 重写说明，但保留并重申 r4 的授权原文、授权范围与全部限制；**未新增授权、未升级任何状态**。`ERRATA.md` 为 r5 新增。
- 结论：**数据文件（CSV）仅换行规范化；元数据/文档更新 r5 身份与血缘说明；所有语义计数、状态、标记、授权与限制保持 r4 不变。**

### 2.3 计数对照（r4 解析值 / r5 解析值 / r5 manifest）

| 指标 | r4（CSV/manifest 解析） | r5（CSV/manifest 解析） | 一致 |
|---|---|---|---|
| 数据行 / 列 / 唯一 sample_id | 147 / 28 / 147 | 147 / 28 / 147 | 是 |
| human_unique | 43 | 43 | 是 |
| human_status：no / partial / yes | 26 / 8 / 9 | 26 / 8 / 9 | 是 |
| provisional_only | 104 | 104 | 是 |
| provisional_status：no / yes / partial | 22 / 89 / 36 | 22 / 89 / 36 | 是 |
| merged_status：yes / partial / no | 96 / 25 / 26 | 96 / 25 / 26 | 是 |
| merged_status_origin：human_wechat / provisional_model | 43 / 104 | 43 / 104 | 是 |
| human_status conflicts / conflicts_pending | 0 / `[]` | 0 / `[]` | 是 |
| human_detail_missing / detail_missing_ids | 0 / `[]` | 0 / `[]` | 是 |
| human_detail_complete=True | 43 | 43 | 是 |
| source_authorization pending_permission | 147 | 147 | 是 |
| snapshot_authorization：internal_snapshot_only_by_user_wechat_2026-12-19 | 147 | 147 | 是 |
| CSV 中 is_gold / evaluation_eligible / freeze_eligible / blind_metric_eligible | 全 `False`（147 行） | 全 `False`（147 行） | 是 |
| manifest：is_gold / blind_metric_eligible / public_release_allowed / protocol_frozen_labels | false / false / false / false | false / false / false / false | 是 |
| manifest：model_run_count | 0 | 0 | 是 |

- `r5 CSV 解析计数 == r4 CSV 解析计数` 为 `True`；`r5 manifest.counts == r4 manifest.counts` 为 `True`；r5 CSV 解析值与其 manifest 全部一致（`True`）。
- CSV 行集与 r4 逐行相等（`csv_rows_equal=True`）、列名与顺序相等（`csv_keys_equal=True`）。完整数值见 `.json` 的 `counts` 段。

## 3. 验证证据

### 3.1 主工作树（`D:\XHHinfo\projects\lab-safety-agent-v0.1`，验证时 HEAD `e3e5b486dc0ef0add150e0817f278bc6f56e4388`；Lead 提交后 HEAD 为 `a9286f3d5587a0803f71a187029ab10cd019302f`，r5 文件字节未变）

独立 Python 校验器读取 `SHA256SUMS.txt`，对每个相对路径按原始字节重算 SHA-256，并核对目录覆盖与 EOL：

| 文件 | 期望（SHA256SUMS） | 重算 | 结果 |
|---|---|---|---|
| `.gitattributes` | `9f748dcf…` | `9f748dcf…` | 匹配 |
| `AUTHORIZATION_DECISION.md` | `e8a16aa9…` | `e8a16aa9…` | 匹配 |
| `ERRATA.md` | `508afff8…` | `508afff8…` | 匹配 |
| `README.md` | `2d034763…` | `2d034763…` | 匹配 |
| `snapshot_labels.csv` | `9078473e…` | `9078473e…` | 匹配 |
| `snapshot_manifest.json` | `5f86ad7e…` | `5f86ad7e…` | 匹配 |

- **6/6 匹配**；目录 7 个文件全部 0 CRLF/0 裸 CR；`unlisted_files=[]`、`missing_listed_files=[]`、`self_included=False`。
- `SHA256SUMS.txt` 自身：`500 B`、6 个 LF 终结尾行、SHA-256 `e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599`。
- 147 行 / human 43（no26 partial8 yes9）/ merged yes96 partial25 no26 / conflicts 0 / source 147 pending / is_gold=false 全部与 r4 一致（见 §2.3）。

### 3.2 clean checkout：临时 `git worktree`（`D:\XHHinfo\tmp\snap_r750_cleanwt`）

**创建**：`git worktree add --detach D:\XHHinfo\tmp\snap_r750_cleanwt HEAD`，detached HEAD = `e3e5b486dc0ef0add150e0817f278bc6f56e4388`。该 worktree 由 git 按 `.gitattributes`/`core.autocrlf` 规则重新物化 tracked 文件，是 clean checkout 环境。

**(a) 先复现旧快照问题（r4 在同一 clean worktree 中，未做任何改动）**

| r4 文件 | clean 检出后 EOL/字节 | clean 实际 SHA-256 | r4 SHA256SUMS 期望 | 结果 |
|---|---|---|---|---|
| `AUTHORIZATION_DECISION.md` | LF，0 CRLF，1169 B | `a868cd3cf6a516a708d2c0168cef4db41fce7859f96a1505c1e68032e52902f0` | `e929404cb2794f92cda98beee970c48d813f2c02b79acd76add81f640f72f761` | **不匹配**（仅 EOL） |
| `README.md` | LF，0 CRLF，1023 B | `e955b79653b3904b6a0f50707d47952e183cda9dfd901783508246f76da3ca4c` | `69ca3f5f87ec3366fe78e7b0aba56c8858453a4d50137a432a8455aea953e84c` | **不匹配**（仅 EOL） |
| `snapshot_labels.csv` | LF，0 CRLF，86604 B | `9078473ead778e3fc07bfe6ddc38f720faf0d70ee9c780f0ad2a1a970d59b294` | `11aafb0728a73666c8b56555b57af9fd9c87ccb854e264e93981f3055700e2c9` | **不匹配**（仅 EOL） |
| `snapshot_manifest.json` | CRLF，120 CRLF，5140 B（attr 未声明 + autocrlf） | `d3373c63e7420a4b54ba83c20fe439b2dc705799837deab18eed8602968e2014` | `d3373c63e7420a4b54ba83c20fe439b2dc705799837deab18eed8602968e2014` | 匹配 |

- 同一 clean worktree 中扫描全部旧快照：16 个旧条目 **4 匹配（均为 manifest）/ 12 不匹配（均为 md/csv）**，与回归审计 `reports/fusion/regression_audit_r749.md` §6 的“12/16”完全吻合。r4 自身为 **1/4 通过、3/4 不匹配**；差异仅是 CRLF→LF，内容无变化。r4 自带清单仍不适合作为可移植校验依据；r4 文件本身保留不动。

**(b) 把 r5 放入 clean worktree 并验证**

| 步骤 | 操作 | 结果 |
|---|---|---|
| 1. 复制 | 将主工作树 `v20261220_lf_canonical_r5/` 原字节复制进 clean worktree（未跟踪新目录，因为本任务要求不 commit） | 校验 **6/6** 通过；7 文件全部 LF；`SHA256SUMS.txt` 自身哈希一致 |
| 2. 临时暂存 | 仅在该临时 worktree 的私有 index 中 `git add reports/.../v20261220_lf_canonical_r5`（主工作树 index 未动） | 7 个文件全部显示为 `A`；`git ls-files --eol` 每个文件均为 `i/lf w/lf attr/text eol=lf` |
| 3. 重新检出（模拟未来 commit 后的 clean checkout） | 删除临时 worktree 中已物化的整个 r5 目录，再执行 `git checkout-index -f -a` 从 index 重新检出 | r5 目录重新出现；校验 **6/6** 通过；7 文件全部 LF、0 CRLF；目录/字节与主工作树 r5 完全一致；147 行、counts 与 r4 一致（`True`） |

- 第 3 步后 `SHA256SUMS.txt` 仍为 `500 B` / `e2f42c02…`；`snapshot_manifest.json` 仍为 `7083 B` / `5f86ad7e…`（LF 被目录级 `.gitattributes` 保住，不会像 r4 manifest 那样变 CRLF）。
- 结论：**r5 的 `SHA256SUMS.txt` 在主工作树与 clean checkout 两条路径均 6/6 可复现**；r4 的 3/4（旧合计 12/16）不匹配问题由此在 r5 上修复，且不靠修改旧快照。
- 方法学备注（如实记录）：该临时 worktree 检出后，另有 12 个 tracked `.py` 显示 `M`，全部为 CRLF-only（`git diff --ignore-cr-at-eol --numstat` 为空），与回归审计早先观察相同，属本机 autocrlf 产物、与快照无关，本任务未触碰；快照路径本身干净。r5 的验证不依赖这些 `.py` 文件。

### 3.3 旧快照未改（写前基线 vs 写后，主工作树）

- 基线（写 r5 之前抓取）：`reports/real_ehs_blind_v2_snapshots` 下 4 个旧目录 × 5 文件 + `ERRATA_v2.2_v2.3.md` = **21 个文件**（当时新目录尚不存在）。
- 写后复核：**21/21 存在；SHA-256 21/21 一致；字节数 21/21 一致；mtime 21/21 一致**；旧区域内无新增/删除/改名文件。
- `git diff --stat -- reports/real_ehs_blind_v2_snapshots` 无输出（已跟踪旧文件无改动）；rev1 写后当时 `git status --short -- reports/real_ehs_blind_v2_snapshots` 仅 `?? reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/`（Lead 提交 `a9286f3` 后为 0 行，见 §3.4）。
- 即：`v20261219_provisional_human_override`（v2.0）、`_r2`（v2.1）、`_r3`（v2.2）、`_r4`（v2.3）及 `ERRATA_v2.2_v2.3.md` 全部原样保留，未重新生成、未改换行、未改标签/授权/gold。逐文件哈希见 `.json` 的 `verification.old_snapshot_integrity.files`。

### 3.4 提交后真 clean checkout 复验（Lead commit `a9286f3`，rev2 追加）

- Lead 于 **2026-12-20T00:30:38+08:00** 提交 `a9286f3d5587a0803f71a187029ab10cd019302f`（subject：`Add canonical-LF blind_v2 snapshot r5 (147 rows, clean-checkout SHA 6/6; semantics unchanged)`），包含 r5 全部 7 个文件（`git diff --name-status 63d6663 a9286f3 -- reports/real_ehs_blind_v2_snapshots`：7 个全部为 `A` 新增，339 insertions；旧快照 0 改动）及 rev1 报告。**本 agent 未执行该 commit**。
- 新建**另一个**干净 worktree 直接检出该提交：`git worktree add --detach D:\XHHinfo\tmp\snap_r750_cleanwt_commit a9286f3d5587a0803f71a187029ab10cd019302f`。这次 **r5 由 commit 自带，无需复制、无需暂存**，是对“未来 clean checkout 含 r5”的直接验证。
- 结果：
  - `git status --short -- reports/real_ehs_blind_v2_snapshots`：**0 行**（快照路径完全干净）；
  - `git ls-files --eol`：7 个文件全部 `i/lf w/lf attr/text eol=lf`；
  - 独立校验器：**6/6 匹配**、7 个文件全部 LF/0 CR；`SHA256SUMS.txt` 自身 `500 B` / `e2f42c02b4ace882b7754c38245df6d4bb417bfa0aa7a15e99d2047002505599`；无未列入/缺失文件、未自包含；
  - 计数：147 行；human 43（no 26 / partial 8 / yes 9）；merged yes 96 / partial 25 / no 26；与 r4 解析值一致（`True`）；CSV 行与 r4 逐行相等（`True`）。
- 结论：r5 在**真实 clean checkout（直接来自提交树）**中 6/6 可复现；r4 的 md/csv LF 不匹配问题（旧 16 项 12/16、r4 3/4）仅存在于保留不变的历史版本。
- rev2 说明：本报告/JSON 的 rev2 修订写于 `a9286f3` 之后，属外部报告追加；r5 快照文件自提交后未被改动（主工作树 r5 文件哈希仍与提交 blob 一致）。若主工作树中本报告/JSON 显示为 `M`，只是报告 addendum，不是 r5 数据变化。

## 4. 限制与边界（不变，仍为内部非金标）

1. **非金标/非验收**：`is_gold=false`、`blind_metric_eligible=false`、`public_release_allowed=false`、`protocol_frozen_labels=false`、`model_run_count=0`。不是协议 v1.0 的 `frozen_labels`/`freeze_manifest`，不得用于最终准确率、验收或对外发布；未生成 `frozen_labels.csv`/`freeze_manifest.json`。
2. **来源授权仍 pending**：147/147 `source_authorization_status = public_official_page_no_open_license_pending_permission`；用户微信原文“nolabel再發給我一次，buildv2可以先凍結”仅授权内部版本化快照，不构成 source image 版权/公开授权/再分发许可。r5 不新增授权。
3. **人工覆盖未扩围**：人工 43/147（no 26 / partial 8 / yes 9；其中 hard25 25 + no-label 22，4 条重叠去重为 43）；provisional-only 104 条仍无人审；conflicts 0、human_detail_missing 0；provisional 状态 no22/yes89/partial36；merged yes96/partial25/no26。r5 **未吸收**任何其他 agent 正在进行的 AI 复核/新标签；它就是 r4 的字节级 LF 规范化。
4. **r5 只是可移植校验修复，不是状态升级**：不重新标注、不复审、不仲裁、不改 gold/授权/默认指针。旧 r4 及更早版本继续作为历史审计材料保留；其 CRLF 校验字节在 clean checkout 仍不可移植（旧 16 项 12/16 不匹配），仅 r5 起可移植校验成立。
5. **SHA256SUMS 自排除**：清单不能包含自身；本报告/JSON 在快照目录外，不纳入清单；`SHA256SUMS.txt` 自身 `500 B` / `e2f42c02…` 仅由本报告/JSON 记录。
6. **提交状态（rev2 更新）**：本 agent 未 commit/push。Lead 已把 r5 与 rev1 报告提交为 `a9286f3`（2026-12-20T00:30:38+08:00）；`git diff 63d6663 a9286f3 -- reports/real_ehs_blind_v2_snapshots` 仅在 r5 目录新增 7 个文件（339 insertions），旧快照 0 改动。提交后用**全新 clean worktree 直接检出 `a9286f3`**（r5 由 commit 自带，无需复制/暂存）复验 **6/6**、全部 LF、快照路径 `git status` 0 行、计数同 r4（§3.4）。r5 快照文件自提交后未改；rev2 只更新了外部报告 `.md`/`.json`（若主工作树显示 `M` 仅为报告 addendum，可由 Lead 追加提交）。
7. **验证时 HEAD**：会期开始主 HEAD 为 `63d6663`，其他 agent 随后提交 `e3e5b48`（Kimi A4 字段，20/20 policy-gate replay），rev1 的 main/clean 模拟验证在 `e3e5b48` 完成；Lead 于 00:30:38 提交 `a9286f3` 后，rev2 在该提交的全新 clean worktree 完成直接复验。r5 不依赖其他工作；若 Lead 最终复核时 HEAD 再前移，属其他 commit，r5 目录哈希不变。
8. **临时资源**：保留两个临时 worktree 供审计复查——`D:\XHHinfo\tmp\snap_r750_cleanwt`（detached `e3e5b48…`；私有 index 暂存有 r5，已重新检出为 LF）与 `D:\XHHinfo\tmp\snap_r750_cleanwt_commit`（detached `a9286f3…`；r5 直接来自提交，快照路径干净）。清理命令：`git -C D:\XHHinfo\projects\lab-safety-agent-v0.1 worktree remove --force D:\XHHinfo\tmp\snap_r750_cleanwt`、`git -C D:\XHHinfo\projects\lab-safety-agent-v0.1 worktree remove D:\XHHinfo\tmp\snap_r750_cleanwt_commit`。验证脚本/中间 JSON 位于 `%TEMP%`（路径见 `.json` 的 `artifacts`），非交付物。

## 5. 复现/校验命令

主工作树（Python，跨平台；不依赖 shell 的 sha256sum）：

```python
import hashlib, pathlib
d = pathlib.Path("reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5")
entries = [ln.split("  ", 1) for ln in (d / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if ln]
print([(name, hashlib.sha256((d / name).read_bytes()).hexdigest() == h) for h, name in entries])
# 期望 6 项均 True；另核对 (d/"SHA256SUMS.txt").read_bytes() 无 \r，sha256=e2f42c02...
```

Git Bash/WSL（有 `sha256sum` 时）：

```bash
cd reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5 && sha256sum -c SHA256SUMS.txt
```

旧快照只读核对（主工作树）：`git diff --stat -- reports/real_ehs_blind_v2_snapshots` 应为空；提交后（`a9286f3` 及以后）`git status --short -- reports/real_ehs_blind_v2_snapshots` 应为 0 行（rev1 未提交时仅显示 `?? .../v20261220_lf_canonical_r5/`；提交后见 §3.4）。

提交后真 clean checkout（rev2 实际做法，直接检出含 r5 的提交；无需复制/暂存）：

```powershell
git worktree add --detach D:\XHHinfo\tmp\snap_r750_cleanwt_commit a9286f3d5587a0803f71a187029ab10cd019302f
# 在 D:\XHHinfo\tmp\snap_r750_cleanwt_commit 中直接跑本节的 Python 校验 / sha256sum -c：
# 应 6/6 True、7 文件全 LF、snapshot 路径 git status 为空；另核对 HEAD = a9286f3d5587a0803f71a187029ab10cd019302f
```

clean 复验（可选，参考本次做法）：

```powershell
git worktree add --detach D:\XHHinfo\tmp\snap_r750_cleanwt HEAD
Copy-Item -Recurse reports\real_ehs_blind_v2_snapshots\v20261220_lf_canonical_r5 D:\XHHinfo\tmp\snap_r750_cleanwt\reports\real_ehs_blind_v2_snapshots\
Set-Location D:\XHHinfo\tmp\snap_r750_cleanwt
git add -- reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5
git ls-files --eol -- reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5   # 应全部 i/lf w/lf attr/text eol=lf
Remove-Item -Recurse -Force reports\real_ehs_blind_v2_snapshots\v20261220_lf_canonical_r5
git checkout-index -f -a   # 从临时 index 重新检出
# 再跑 Python 校验：应 6/6 True，全部 0 CRLF
```

## 6. 交付物

- 新快照目录：`reports/real_ehs_blind_v2_snapshots/v20261220_lf_canonical_r5/`（7 文件，含 `SHA256SUMS.txt`；147 行）。
- 本报告：`reports/fusion/blind_v2_snapshot_lf_canonical_r750.md`。
- 机器可读：`reports/fusion/blind_v2_snapshot_lf_canonical_r750.json`（含全部哈希、计数、双环境验证结果、旧文件逐项对照、限制；rev2 另含 `verification.clean_worktree_committed` 与 `commit_containing_r5`）。
- 报告版本：rev1 已随 Lead commit `a9286f3` 入库；**rev2 为提交后追加的 clean-checkout 直接复验证据**（只改本 `.md`/`.json` 外部报告，未动 r5 快照任何文件）。
