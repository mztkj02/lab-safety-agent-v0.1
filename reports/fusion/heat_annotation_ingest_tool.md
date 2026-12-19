# 热源 / active 人工回复解析录入工具 —— 《record_heat_annotations.py》交付说明

> **状态**：工具 + 合成测试已就绪；**尚未收到任何真实用户回复**，本报告所有示例均为**合成示例**，不是真实回复，也不是 GT。
> **核心边界**：候选框（candidate）是 YW-l 模型候选，**不是 GT**；映射候选号只是在记录“人工点名了哪个候选框”，不是人工画框、不是 GT 更新、不是训练标签。默认 dry-run；只有 `--apply` 才写 `--out`；不修改 CSV / 默认配置 / blind / 评测表。

## 1. 交付物与验证摘要

| 文件 | 说明 |
| --- | --- |
| `scripts/record_heat_annotations.py` | 人工回复解析/录入 CLI（原有脚本，本次只做 1 行 bugfix，见 §8.3） |
| `tests/test_record_heat_annotations.py` | 合成 pytest 测试：31 个测试函数、57 个 pytest 用例；只用 `tmp_path`，不写真实确认 JSON |
| `reports/fusion/heat_annotation_ingest_tool.md` | 本报告（格式 / 状态 / 用法 / 合成示例 / 边界） |

**验证结果（2026-12-19）**

```text
.\.venv\Scripts\python.exe -m py_compile scripts\record_heat_annotations.py tests\test_record_heat_annotations.py   # OK
.\.venv\Scripts\python.exe -m pytest -q tests/test_record_heat_annotations.py
57 passed in 0.30s
```

- `reports/fusion/a3_heat_human_confirmations.json`（真实默认输出）**当前不存在，测试与演练均未创建 / 未写入它**；测试内对它的存在性与字节做了前后快照。
- 只读数据 `reports/fusion/heat_review_sheet_r743.json` 的 SHA-256（前后一致）：
  `6364AB1398CACB157243AED9015D73A1542F5ABBB72A9BD37710D97B0B15C271`。
- 脚本 SHA-256：`F31A576B9D907C54EDB22567CB4860BE90D32E2ECE95C7DAC82AEB95AD587E4F`（941 行，38,592 字节）。
- 测试文件 SHA-256：`A61CB0AC1A91324C26CA2B73A574E5E7DB0F05DF188C606996BE84FAFF531CD9`（36,978 字节）。
- 未执行 git commit / push；本次只写上述测试与本报告，外加对既有脚本的一行修复。

## 2. 数据源与候选快照（只读）

工具读取 `reports/fusion/heat_review_sheet_r743.json`（`--sheet` 可覆盖，默认即该文件），要求 `images` 为列表且每项有 `contact_index` / `image_id`。

| contact_index | order | image_id | 候选数（YW-l） | 原 sheet GT 热源数 | 原 sheet active |
| --- | --- | --- | --- | --- | --- |
| #06 | 1 | ehs_006_nefu_20240914_p03_009 | 2 | 1 | false |
| #08 | 2 | ehs_008_nefu_20240914_p04_012 | 0 | 1 | true |
| #10 | 3 | ehs_010_nefu_20240914_p04_014 | 1 | 1 | false |
| #33 | 4 | ehs_033_shu_2023_06_p02_002 | 1 | 1 | false |
| #34 | 5 | ehs_034_shu_2023_06_p03_003 | 0 | 1 | false |
| #35 | 6 | ehs_035_shu_2023_06_p04_005 | 3 | 1 | false |
| #39 | 7 | ehs_039_nefu_20250429_p03_001 | 2 | 1 | false |
| #43 | 8 | ehs_043_nefu_2021_p08_011 | 2 | 3 | true |

- 候选框来源是 sheet 的 `candidates`（YW-l 模型候选，含 `no / cls / conf / xyxy / source / source_label`）；**每一条记录都嵌入 `candidates_snapshot`**，即使该图未被回复也保留，便于审计“候选号当时指哪个框”。
- sheet 的 `orig_active_heat_visible` 在 JSON 里是字符串 `"true"` / `"false"`；记录里经 `_truthy` 归一化为布尔值。原值仅作对照，**不会被人工回复改写**。
- 候选数按图不同：#08、#34 **没有任何候选框**（纯文字描述）；#06、#35、#39 分别有 2、3、2 个候选；其余有 1 个。
- 候选是低置信模型输出（例如 #06 候选② conf=0.0333），**再次强调：候选 ≠ GT**。用户主动写“方位+物名”时，工具绝不用附近候选冒充该描述，也不生成 bbox。

## 3. 回复语法

每行一条图记录（`#NN` 开头；`#` 后的号码按 `%02d` 归一化，`#6` 与 `#06` 等价）：

```text
#06：热源1=候选①；active=否；总数=1
#08：热源1=左侧台面上的酒精灯；active=是；总数=1
#10：热源1=候选①；active=否；总数=1
#33：热源1=候选①；active=否；总数=1
#34：热源1=右下角水浴锅；active=否；总数=1
#35：热源1=候选①；热源2=候选②；热源3=候选③；active=否；总数=3
#39：热源1=候选①；漏1个在右侧；active=否；总数=2
#43：热源1=候选①；热源2=候选②；热源3=右侧加热板；active=是；总数=3
```

> 上块是**合成示例**（测试用 `TEMPLATE`），不是真实用户回复。真实回复会先原样保存，再由 Lead 复核后决定是否 `--apply`。

语法约定：

- `#NN` 后可跟 `:` / `：` / `、` / `,` / `.` 或空格；`热源1` 等键大小写不敏感（`active`）；字段间用 `;` / `；` 分隔。
- `热源K=值`：`K` 从 1 起；同图同槽位重复且值不同 → `heat_slot_conflict`（needs_review，保留第一条）；重复但值相同 → 幂等（`repeated_identical_slots`）。
- `active=…`：`是/yes/true/y/对` → `active_answer="yes"`、`active=true`；`否/no/false/n/不/没有` → `"no"`、`false`；`不确定/不清楚/看不清/无法判断/unclear/未知/?/？` → `"uncertain"`、`active=null`。可带括号备注（如 `active=是（正在加热）`）→ `active_note="正在加热"`。
- `总数=N`：接受阿拉伯数字、全角数字、`N个`。解析失败 → `invalid_total`；同图两次不同总数 → `total_conflict`（保留第一条，needs_review）。
- **不是 `#NN` 开头的行一律忽略**（如“好的，我看了：”“以上是我看到的”、空行、没有 `#` 的 `06：…`），记入 `ignored_lines`，不会被当作回答；`#99：…` 这类不在 sheet 里的编号记入顶层 `errors`（`unknown_contact_index`），不会新增第 9 条记录。
- 未提及的图 → `pending`：`mentioned=false`、`active=null`、`total_reported=null`、`heat_entries=[]`、`reviewer/reviewed_at/raw_line=null`，**不做任何推断**；保留 `candidates_snapshot`。

### 3.1 热源值 `热源K=值` 的全部形态

| 回复值（合成示例） | `kind` | 记录行为 |
| --- | --- | --- |
| `候选①`、`①`、`候选1`、`1` | `candidate` | `candidate_refs=[1]`；把该图 sheet 候选 1 复制到 `candidates[0]`（`no/cls/conf/xyxy/source/source_label`）；`bbox` **永远为 null** |
| `候选①/②`、`候选①、②`、`候选1/2`、`①②`、`1、2` | `candidate` | **一个热源条目**点名多个候选：`candidate_refs=[1,2]`，`candidates` 为两个真实候选框；不合并、不编造单一 bbox |
| `左前方台面上的酒精灯`、`1号加热板`（任意不含候选号的方位+物名） | `free_text` | `text` **逐字保留**（含标点/括号）；`candidate_refs=[]`、`candidates=[]`、`bbox=null`；即使该图有候选框也不做任何映射或猜测 |
| `漏1个在右侧`（独立段）或 `热源2=漏1个在左边`（槽位值） | 不产生 heat entry | 追加 `missing_reports`：`{count, note, source, raw}`（槽位写法另带 `slot`）；`missing_reported` 为计数之和，`missing_declared=true`；**只记数量/原文，不编 bbox** |
| `不确定`、`看不清`、`未知`、`?` 或 `候选①（不确定）` | `uncertain` | `uncertain=true`；`candidates=[]`、`bbox=null`；`text` 保存原文（如 `候选①（不确定）`），`candidate_refs` 保留点名的号但不映射框；通常 → `partial` |
| `候选③`（#06 只有 2 个候选）、`候选0`、`候选99`、`候选①`（#08 无候选） | `invalid_candidate` | `invalid_refs=[3]`；`invalid_candidate_refs` 汇总；`candidates=[]`、`bbox=null`；`errors` 含 `invalid_candidate_ref`（附 `available_refs`）→ `needs_review` |
| `候选①（左上酒精灯）`（括号内非特殊词） | `candidate` | 候选正常映射；括号内容记入 `annotation_note`，只作备注 |
| `候选①②是同一个` / `候选①②重复` | `candidate` | `duplicate_reported=true`、`same_object_note="是同一个"`；两个候选框都保留，`notes` 注明“human marked same/repeated”；**不算错误** |
| 独立段 `候选②不对` / `候选①②都不对` | 拒绝段 | 记入 `rejected_candidate_refs=[2]` / `[1,2]`；若某号同时被用于热源条目 → `conflicts` 加 `candidate_rejected_and_used` → `needs_review` |
| 任意无法识别为键值字段的散文段 | 不产生 entry | 追加到 `unparsed_segments` + `errors: unparsed_segment` → `needs_review`；同一行其他合法字段仍照常记录 |
| `____`、`方位+物名`、`候选①/②或方位+物名`、`候选①或②`（未填写的模板占位） | `placeholder` | `placeholder_unfilled` 错误、`unparsed_segments` 含原文、`candidates=[]`、`bbox=null` → `needs_review`；**绝不把模板示例当回答** |

补充：

- `热源1=1` 会被当作候选 1；`热源1=1号酒精灯` 以数字开头但后缀是物名，按 `free_text` 保留（已测）。
- 多候选前缀解析已修复（§8.3）：`候选①/②`、`①、②`、`①②`、`1、2`、`候选1/2` 等 9 种写法均能映射到对应候选框。
- 只点名一个候选但 sheet 该图无候选（如 #08）时该号非法；`candidates` 为空、状态 `needs_review`，不会因为“图里应该有个热源”而补框。

### 3.2 active 取值与备注

| 输入（合成） | `active_answer` | `active` | 说明 |
| --- | --- | --- | --- |
| `是` / `yes` / `true` / `y` / `对` | `yes` | `true` | 正常 |
| `否` / `no` / `false` / `n` / `不` / `没有` | `no` | `false` | 正常 |
| `不确定` / `不清楚` / `看不清` / `无法判断` / `unclear` / `未知` / `?` / `？` | `uncertain` | `null` | 该图通常 `partial`（`active_uncertain`） |
| `是（正在加热）` | `yes` | `true` | `active_note="正在加热"`，原文留在 `active_raw_values` |
| `maybe` 等无法识别 | `null` | `null` | `errors: invalid_active` → `needs_review`；不猜 |
| 先 `否` 后 `是` | 保留 `no` | `false` | `conflicts: {field:"active_conflict",existing:"no",new:"yes",…}` → `needs_review`；相同值重复不冲突 |

## 4. 状态机与对账

状态判定顺序（`_finalize`，自上而下取第一个满足者）：

| 优先级 | status | 条件 |
| --- | --- | --- |
| 1 | `needs_review` | 存在任意 `errors` / `invalid_candidate_refs` / `conflicts` / `unparsed_segments`（含非法候选、同槽冲突、同图重复行冲突、占位符、非法 active/总数、未解析散文、候选既被拒又被用等）。此时即使计数也一致，仍是 `needs_review` |
| 2 | `count_mismatch` | 无上述问题，且 `总数` 已给出、`entries + missing_reported != total` |
| 3 | `partial` | 无上述问题，但 `总数` 缺失，或 `active` 缺失，或 `active=不确定`，或存在 `uncertain` 热源条目（计数若给出则一致） |
| 4 | `complete` | 无上述问题，`总数` 与 `active`(yes/no) 已给出，所有热源条目为 candidate/free_text，`entries + missing_reported == total` |
| 5 | `pending` | 该图未被任何回复行提及；不推断任何值 |

对账字段（每图记录）：

```json
"count_check": {"heat_entries": 1, "missing_reported": 0, "sum": 1, "total_reported": 1, "consistent": true}
```

- `heat_entries` = 该图已记录 `heat_entries` 条数（含 uncertain / invalid_candidate / placeholder 条目）；`missing_reported` = 所有 `missing_reports.count` 之和；`sum = heat_entries + missing_reported`；`consistent = (sum == total)`，未给 `总数` 时为 `null`。
- 计数示例：`#43` 实际 3 条（候选①、候选②、文字“右侧加热板”）→ `entries=3, missing=0, total=3` → `complete`。若只写 2 条却写 `总数=3` → `count_mismatch`。`#06：热源1=候选①；漏1个在右侧；active=否；总数=2` → `entries=1, missing=1, sum=2 == total=2` → `complete`。若 `entries=1, missing=1, total=3` → `count_mismatch`。`总数` 缺失时即使有漏报也 `partial`（`consistent=null`）。
- **原 sheet GT 只用于对照，不被修改**：记录保留 `orig_gt_heat_count` 与 `orig_active_heat_visible`；`total_differs_from_orig_gt`、`active_differs_from_orig` 为 `true` 时只在 `notes` 标注 “human total/active != original sheet GT; recorded as human report, original GT unchanged”。例如合成 #35 人工 `总数=3`、原 sheet GT=1 → 标差异但原值仍 1；合成 #39 人工 `active=是`、原 sheet active=false → 标差异但原值仍 false；#43 原 GT=3，人工 `总数=3` 则无差异。
- 人工回答可以覆盖原 GT 的口径（如 #35 人报 3 个热源），工具**只如实转写并标差异**，不擅自“纠正”用户，也不回写 CSV / sheet / 任何 GT 文件。

## 5. 输出结构

### 5.1 stdout 与落盘

- **默认 dry-run**：向 stdout 打印一个 JSON（完整 payload + `mode:"dry_run"`, `apply:false`, `written:false`, `out`, `would_write`），**不创建、不修改任何文件**（含父目录）。
- **`--apply`**：先写同目录临时文件 `<out>.tmp.<pid>` 再 `os.replace` 原子替换；stdout 打印结果摘要（完整 payload + `mode:"applied"`, `apply:true`, `written:true`, `overwritten:false|true`, `out`）。**落盘文件内容 = `build_payload` 的 payload 本体**（不含 `mode/apply/written/out/would_write` 这些 stdout 运行态字段）。
- 输出文件已存在且未给 `--overwrite` → **拒绝**（`mode:"refused"`，退出码 2），原文件字节不变、不留临时文件。`--overwrite` 是**整文件替换**，不是合并/追加；上一次运行的其他图记录不会保留。

### 5.2 payload（顶层）

| 字段 | 内容 |
| --- | --- |
| `schema` | `"a3-heat-human-annotations-v1"` |
| `generated_at` | ISO8601 +08:00（可用 `--now` 固定，便于测试） |
| `reviewer_default` | 默认 `"user-wechat"`（`--reviewer` 覆盖） |
| `status` | `"human_reply_transcribed_pending_validation_not_gt"` —— 人工回复转写、待验证、**不是 GT** |
| `source_sheet` / `source_sheet_schema` / `source_sheet_status` | 来源 sheet 相对路径 / schema / 其 status |
| `source_sheet_sha256` | 读取时 sheet 的 SHA-256（审计快照） |
| `candidate_policy_note` | 候选策略说明：候选是 YW-l 模型候选非 GT；只映射人工点名的候选；文字原文不编 bbox；记录是待验证转写，不改 CSV/默认/阈值/blind |
| `summary` | 见 §5.4 |
| `records` | 按 sheet 顺序的 8 条图记录（**始终 8 条**，未提及为 pending） |
| `errors` | 顶层错误（`unknown_contact_index`、`line_parse_error`），带 `line_no` |
| `ignored_lines` | 非 `#` 开头的行：`{line_no, text}` |

### 5.3 图记录字段

固定字段：`contact_index`, `order`, `image_id`, `orig_size`, `orig_gt_heat_count`, `orig_active_heat_visible`（bool）, `candidates_snapshot`（`[{no,cls,conf,xyxy,source,source_label}]`）, `candidate_policy`, `mentioned`, `status`, `reviewer`, `reviewed_at`, `raw_line`, `active`（bool/null）, `active_answer`（yes/no/uncertain/null）, `active_note`, `active_raw_values`, `total_reported`, `total_raw_values`, `heat_entries`, `rejected_candidate_refs`, `missing_reports`, `missing_declared`, `missing_reported`, `invalid_candidate_refs`, `conflicts`, `unparsed_segments`, `errors`, `count_check`, `total_differs_from_orig_gt`, `active_differs_from_orig`, `notes`。

条件字段：`repeated_identical_slots`（同槽同值重复时）、`duplicate_identical_lines`（同图完全相同的重复行）、`duplicate_conflicting_lines`（同图冲突的重复行）。

`heat_entries[i]`：`slot`, `raw_value`, `kind`（`candidate`/`free_text`/`uncertain`/`invalid_candidate`/`placeholder`）, `candidate_refs`, `invalid_refs`, `candidates`（候选框快照列表；仅 candidate 类非空）, `text`（free_text 原文或 uncertain 原文；其余 null）, `bbox`（**恒为 null**）, `uncertain`, `duplicate_reported`, `same_object_note`, `annotation_note`。

`missing_reports[i]`：`{count, note, source, raw}`，槽位写法额外有 `slot`（`source` 形如 `"热源2"`；独立漏报的 `source` 为 `"line"`）。`conflicts[i]`：`field` 为 `heat_slot_conflict` / `active_conflict` / `total_conflict` / `conflicting_duplicate_line` / `candidate_rejected_and_used` 等，含 existing/new 原值。`errors[i]`：`code` + 定位字段（`slot`/`raw`/`segment`/`invalid_refs`/`available_refs` 等）。

### 5.4 summary

`images_total=8`、`images_mentioned`、`images_pending`、`mentioned_images`、`pending_images`、`by_status`（complete/partial/count_mismatch/needs_review/pending 计数）、各状态图号列表（`complete_images` 等）、`reply_lines_total`、`top_level_errors`、`heat_entries_total`、`candidate_entries_total`、`free_text_entries_total`、`uncertain_entries_total`、`invalid_entries_total`、`candidates_mapped_total`、`missing_reported_total`、`missing_declared_images`、`rejected_candidate_refs_total`。

## 6. CLI 用法

```powershell
# 1) 默认 dry-run：只解析并打印 JSON，不写任何文件
.\.venv\Scripts\python.exe scripts\record_heat_annotations.py --text-file D:\XHHinfo\tmp\heat_reply.txt

# 或直接内联文本
.\.venv\Scripts\python.exe scripts\record_heat_annotations.py --text "#06：热源1=候选①；active=否；总数=1"

# 2) 人工复核 summary 后，才显式 --apply 写入指定输出（默认输出 = reports/fusion/a3_heat_human_confirmations.json）
.\.venv\Scripts\python.exe scripts\record_heat_annotations.py --text-file D:\XHHinfo\tmp\heat_reply.txt `
  --apply --out reports/fusion/a3_heat_human_confirmations.json

# 3) 若输出已存在：不带 --overwrite 会被拒绝且原文件不变；显式 --overwrite 才整文件替换
.\.venv\Scripts\python.exe scripts\record_heat_annotations.py --text-file D:\XHHinfo\tmp\heat_reply.txt `
  --apply --overwrite --out reports/fusion/a3_heat_human_confirmations.json
```

> 以上仅为用法示例，**未对真实回复执行**；命令里的文件路径/合成文本不是真实数据。真实回复到达前不要执行第 2/3 步。

选项：`--text` 与 `--text-file` 互斥且必给其一（UTF-8 文件）；`--sheet`（默认 `reports/fusion/heat_review_sheet_r743.json`）；`--out`（默认 `reports/fusion/a3_heat_human_confirmations.json`）；`--apply`；`--overwrite`（仅与 `--apply` 搭配有意义）；`--reviewer`（默认 `user-wechat`）；`--now`（固定 `reviewed_at`/`generated_at`；默认当前 +08:00）。`--text-file` 读取失败/空输入 → 退出码 2，不写文件。

**退出码（实测）**

| 退出码 | 含义 |
| --- | --- |
| 0 | 命令正常完成（dry-run 或 applied）。**注意：单图 `needs_review` / `count_mismatch` 不改变退出码**（它们不是顶层异常），自动化必须读 `summary.by_status` 与 `records[].status` / `notes` 判断 |
| 1 | 顶层 `errors` 非空（如 `unknown_contact_index`、`line_parse_error`）：dry-run 不写；`--apply` 仍会写入含错误的 payload 但返回 1 |
| 2 | 用法/输入/加载错误、没有任何 `#NN` 回复行、输出已存在且未 `--overwrite`、写失败；均不写（或保持原输出不变） |

> 注：`--text` 与 `--text-file` 都不给时由 argparse 以 SystemExit(2) 结束，同样不写文件。

## 7. 合成示例与落盘证据（全部为合成，不是真实回复 / 不是 GT）

### 7.1 八行合成模板（`TEMPLATE`）的解析摘要

输入即 §3 的 8 行；`build_payload(TEMPLATE, sheet, reviewer="synthetic-test", now="2026-12-19T20:00:00+08:00")` 的 `summary` 关键值：

- `images_total=8`, `images_mentioned=8`, `images_pending=0`；`by_status = {complete:8, partial:0, count_mismatch:0, needs_review:0, pending:0}`。
- `reply_lines_total=8`, `top_level_errors=0`；`heat_entries_total=12`（candidate=9，free_text=3，uncertain=0，invalid=0）；`candidates_mapped_total=9`；`missing_reported_total=1`（#39）；`missing_declared_images=["#39"]`；`rejected_candidate_refs_total=0`。
- `#06`：`候选①` → `candidates[0].xyxy=[93.2,24.5,196.1,75.6]`（`cls:"hot plate"`, `conf:0.539`, `source:"yw_l_tiles2x2"`，**模型候选非 GT**）；`active=否`；`总数=1` → `complete`。
- `#08`（无候选）：`热源1=左侧台面上的酒精灯` → `kind:"free_text"`, `text:"左侧台面上的酒精灯"`, `candidates:[]`, `bbox:null`；`active=是` → `complete`。
- `#34`（无候选）：`热源1=右下角水浴锅` → `free_text` 原文保留，`candidates:[]`, `bbox:null`；`active=否` → `complete`。
- `#35`：`候选①/②/③` 分别映射到 3 个候选框 `[708.9,277.4,779.9,442.5]`、`[680.6,281.5,703.6,316.9]`、`[132.7,372.6,163.8,383.1]`；`active=否`；`总数=3` → `complete`（人工 3 与原 GT 1 不同 → `total_differs_from_orig_gt=true`，原 GT 保持 1）。
- `#39`：`候选①` → `[60.3,199.5,132.1,241.2]`；`漏1个在右侧` → `missing_reports=[{count:1,note:"在右侧",source:"line",raw:"漏1个在右侧"}]`；`active=否`；`总数=2` → `entries(1)+missing(1)==total(2)` → `complete`（原 GT active=false 与人工一致；原 GT heat=1 vs 人工 2 标差异）。
- `#43`：`候选①` → hot plate `[366.7,257.7,415.0,291.4]`（conf 0.39, `yw_l_tiles2x2`）；`候选②` → alcohol lamp `[248.3,64.4,299.4,192.2]`（conf 0.0907, `yw_l_full`）；`热源3=右侧加热板` → `free_text`；`active=是`；`总数=3` → `complete`（3 条、active=yes、原 GT 3 一致）。

> 上面的坐标只是把 sheet 候选快照复制进记录，**不是人工确认框，也不是 GT**。用户若写自由文本，记录里只有 `text`，没有 bbox。

### 7.2 边界合成示例（对应测试）

| 合成输入（不是真实回复） | 结果 |
| --- | --- |
| `#06：热源1=候选③；active=否；总数=1` | `needs_review`；`invalid_candidate_refs=[3]`；entry `kind=invalid_candidate`, `invalid_refs=[3]`, `candidates=[]`, `bbox=null`；`errors[invalid_candidate_ref].available_refs=[1,2]` |
| `#06：热源1=候选①；热源1=候选②；active=否；总数=1` | `needs_review`；`conflicts=[{field:"heat_slot_conflict",slot:1,existing:"候选①",new:"候选②"}]`；只保留第一条 `candidate_refs=[1]`；`heat_entries` 长度 1 |
| `#06：热源1=候选①；热源1=候选①；active=否；总数=1` | `complete`（幂等）；`repeated_identical_slots=[1]`，无 conflict/errors |
| `#06：热源1=候选①；热源2=候选②；active=否；总数=3` | `count_mismatch`；`count_check={heat_entries:2,missing_reported:0,sum:2,total_reported:3,consistent:false}` |
| `#06：热源1=候选①；漏1个在右侧；active=否；总数=2` | `complete`；`count_check={heat_entries:1,missing_reported:1,sum:2,total_reported:2,consistent:true}`；`missing_reports` 如上 |
| `#06：热源1=候选①；热源2=漏1个在左边；active=否；总数=3` | `count_mismatch`；`heat_entries` 仅槽位 1；`missing_reports=[{slot:2,count:1,note:"在左边",source:"热源2",raw:"漏1个在左边"}]`；`sum=2 != 3` |
| `#06：热源1=候选①；随便看看；active=否；总数=1` | `needs_review`；`unparsed_segments=["随便看看"]`；候选映射、active、total 仍照常记录 |
| `#08：我看着像酒精灯` | `needs_review`；`unparsed_segments=["我看着像酒精灯"]`；无 entries/active/total |
| `#06：热源1=候选①/②或方位+物名；active=否；总数=1` | `needs_review`；`placeholder_unfilled`；`kind=placeholder`、无候选映射、无 bbox（不把模板提示当回答） |
| `#10：热源1=候选①（不确定）；active=否；总数=1` | `partial`；entry `kind=uncertain`, `uncertain=true`, `candidate_refs=[1]`, `candidates=[]`, `bbox=null`, `text="候选①（不确定）"` |
| `#06：热源1=候选①；active=maybe；总数=1` | `needs_review`；`invalid_active`；`active_answer=null`；候选仍映射 |
| `#06：热源1=候选①；active=否；active=是；总数=1` | `needs_review`；`active_conflict`；保留先出现的 `no/false`；`active_raw_values=["否","是"]` |
| `#06：热源1=候选①；active=否；总数=1；总数=2` | `needs_review`；`total_conflict`；保留先出现的 `total=1` |
| 同一 `#06` 两行：`候选①/否/1` 与 `候选②/否/1` | 一条 #06 记录、`needs_review`；`duplicate_conflicting_lines` 记第二行；保留第一行值（`candidate_refs=[1]`）；`conflicts[0].field="conflicting_duplicate_line"`；不合并 |
| 同一 `#06` 完全相同的两行 | `complete`；`duplicate_identical_lines` 记重复；无冲突 |
| `#35：热源1=候选③；候选①②不对；active=否；总数=1` | `complete`；`rejected_candidate_refs=[1,2]`；热源槽位为候选③ → `[132.7,372.6,163.8,383.1]` |
| `#06：热源1=候选①；候选①不对；active=否；总数=1` | `needs_review`；`conflicts=[{field:"candidate_rejected_and_used",candidate_no:1}]`；`rejected_candidate_refs=[1]` |
| `#06：热源1=候选①；热源2=1号加热板；active=否；总数=2` | `complete`；两个 entry 均为 `free_text`（`1号加热板` 不会被误读为候选 1），`candidates=[]`, `bbox=null` |
| 文本前加 `好的，我看了：`、行间加 `以上是我看到的`、`06：…`（无 #） | 这些行进入 `ignored_lines`（`line_no` 1/4/5），`reply_lines_total=2`，不产生记录/错误 |
| `#99：热源1=候选①；active=否；总数=1` + `#06：…` | `top_level_errors=1`（`unknown_contact_index`, `contact_index="#99"`），仍只输出 8 条记录；#06 正常 `complete`，其余 pending |

### 7.3 文件落盘行为（在 pytest `tmp_path` 中实测）

- dry-run：`tmp_path` 始终为空（无输出、无 `.tmp.<pid>`）；stdout 为完整 JSON，`mode=dry_run`, `write=false`。同一 `--text-file` 路径在 `--apply` 时：只出现 `reply.txt` 与 `out/a3_heat_human_confirmations.json` 两个文件，无临时残留；落盘 JSON 的 `source_sheet_sha256` 等于读取时 sheet 的 SHA-256，`schema`、`generated_at`、`reviewer_default`、8 条 `records` 与 stdout 一致。
- 已存在输出 + 不带 `--overwrite`：退出码 2，`out` 字节不变、无临时文件、stdout `mode="refused"` 且 `written=false`。
- 带 `--overwrite`：退出码 0，`mode="applied"`, `written=true`, `overwritten=true`；新 payload 只有 1 个被提及的图（#06），其余 7 图 `pending`，此前 #06 的 `候选①/active=false` 被新的 `候选②/active=true` 完整替换（无合并残留）。
- 无 `#NN` 回复行：退出码 2、`mode="error"`、不写任何文件、`reply_lines_total=0`, `images_pending=8`。
- 每次测试/演练后：真实 `reports/fusion/a3_heat_human_confirmations.json` 快照不变（仍不存在）；`heat_review_sheet_r743.json` 字节与 SHA-256 不变。

## 8. 测试覆盖与补丁记录

### 8.1 覆盖清单（`tests/test_record_heat_annotations.py`，31 个测试函数 / 57 用例）

- **真实 sheet 快照**：8 图顺序、每图候选数、原 GT heat/active 原值（字符串 `"true"/"false"` 与 `_truthy` 归一化）。
- **模板 8 行**：全部 `complete` 的 summary、#06 候选①→xyxy、#08/#34 纯文本无候选、#43 三条（2 候选 + 1 自由文本）`active=是,total=3`、#35 三候选、#39 缺 1 对账。
- **候选映射**：9 组真实 sheet 候选框坐标（含 cls/conf/source/source_label 一致性）；9 种候选号写法（`候选①`/`①`/`候选1`/`1`/`候选①/②`/`候选①、②`/`候选1/2`/`①②`/`1、2`）；`bbox` 恒空；同物/重复备注（`候选①②是同一个`）不算错误且两框保留。
- **自由文本**：#08/#34 纯文本逐字保留、无候选；#06 自由文本（含 `1号加热板` 数字开头物名）不生成/不借用 bbox。
- **active**：是/否/不确定/yes/no 映射与 complete/partial；括号备注保留；非法值、冲突值、总数冲突、非法总数；active 缺失/总数缺失 → partial。
- **非法与冲突**：候选③/候选0/候选99/无候选图的候选① → `invalid_candidate_ref`、空 candidates、needs_review；同槽 `热源1` 冲突保留第一条；同槽相同重复幂等；同图冲突重复行保留第一行；同图完全相同重复行幂等；独立拒绝段（单/多候选）；拒绝与使用冲突。
- **对账**：entries-only mismatch、entries+missing 相等 complete、entries+missing 不足 mismatch、缺 total 时 partial；`count_check` 精确字典。
- **不确定/无法解析**：`候选①（不确定）` 与 `不确定` 条目 → partial 且不映射框；散文中段/整行 → needs_review 且同段合法字段仍记录；模板占位（`____`、`方位+物名`、`候选①/②或方位+物名`、`候选①或②`）→ placeholder_unfilled / needs_review。
- **pending / 忽略行**：仅提 #06/#43 时其余 6 图 pending 且无推断；非 `#` 行（中文说明、空行、无 # 的 `06：…`）进入 ignored_lines 且不影响解析；未知 `#99` 顶层错误且不新增记录。
- **只读保护**：解析不修改已加载 sheet（`json.dumps` 前后相同）与磁盘 sheet 哈希；人工 answer 与原 GT 的差异只标 `total_differs_from_orig_gt` / `active_differs_from_orig` 并在 notes 说明，不改 GT。
- **CLI**：dry-run 不写；`--text-file --apply` 写 tmp 输出（原子替换、无 `.tmp.<pid>` 残留、真实默认输出/真实 sheet 不变）；已存在输出无 `--overwrite` 被拒（rc=2、字节不变）；`--overwrite` 整文件替换且 `overwritten=true`；无 `#` 行 rc=2 且不写；未知 `#99` dry-run rc=1 且 `top_level_errors=1`。

### 8.2 测试隔离

- 所有 CLI 调用都显式 `--out` 到 `tmp_path` 或 pytest 的临时目录；**没有任何测试或演练调用默认输出路径写文件**。
- 不读取真实用户回复（尚不存在），不把任何候选当 GT，不联网、零 API。
- 测试模块对真实 `REAL_OUT` 只做存在性/字节快照对比；对真实 sheet 只读 + SHA-256 对比。

### 8.3 发现并修复的脚本 bug（最小 1 行）

- 位置：`scripts/record_heat_annotations.py:218`，函数 `_parse_refs_prefix`。
- 原代码：`probe = pos + msep.end()`；修复后：`probe = msep.end()`。
- 原因：`msep.end()` 已是绝对偏移；当第一个 token 之后 `pos>0` 且分隔符为空或很短时，`pos + msep.end()` 会跳过下一个候选 token。结果：
  - `候选①/②`、`①②`、`1、2`、`候选1/2` 等**多候选引用**只解析出第一个，余下 `"/②"` 被当作非法后缀 → 误报 needs_review；`候选①②是同一个` 更会在“同一物备注”路径下**静默漏掉第二个候选**。
  - 独立拒绝段 `候选①②都不对` 无法解析成 `rejected_candidate_refs=[1,2]`。
- 修复后：多候选写法全部正确映射（测试中 9 种写法）、`候选①②是同一个` 保留两框并标注重复、`候选①②都不对` 正确拒绝并被冲突检查覆盖。单候选语法（`候选①` / `①` / `候选1` / `1`）和 `1号加热板` 仍是自由文本（有回归测试）。**脚本其余内容未改**，行数仍 941。

## 9. 边界、限制与后续

1. **没有真实回复 / 没有真实输出**：本报告所有输入都是合成的；`a3_heat_human_confirmations.json` 没有被创建。真实回复到达后应先 `--text-file` 原样保存，再 dry-run 复核，再由 Lead 决定 `--apply`。本报告不构成任何用户确认或 GT 声明。
2. **候选 ≠ GT**：`candidates` 是模型候选框快照；用户点名候选号只是“选择/确认了该候选框”的转写，仍需人工/Lead验证；不能当 GT 用于训练、验收或指标；人工给“方位+物名”时没有框，也不自动匹配近似框。
3. **只接受受控语法**：不支持的措辞、未知字段、模板占位、非法候选号/active/总数都会 `needs_review`，不猜；`--apply` 仍可写 `needs_review` 记录供人工修，但自动化应检查 `summary.by_status`/`records[].status`，不能只看退出码。
4. **多候选引用语义**：`候选①/②`、`①②` 作为一个热源条目记录其点名的全部候选框（不合并、不二选一）；只有用户说“同一/重复”才标 `duplicate_reported`。若用户本意是“二选一、不确定”，回复应写 `不确定`；模板里的 `候选①/②或方位+物名`、`候选①或②` 已按未填占位标 `needs_review`。
5. **人工回答与原 GT 不同**：工具只记录 human report 并标 `total_differs_from_orig_gt` / `active_differs_from_orig`，保留原 `orig_gt_heat_count`/`orig_active_heat_visible`；不会修改 sheet、CSV、blind、默认阈值。例如合成 #35/#39 与 #43 的差异都按上述规则处理。
6. **`--overwrite` 整文件替换**：不合并旧文件；如需保留历史版本，由 Lead 在 `--overwrite` 前自行备份/提交（本次不做 commit/push）。
7. **sheet 更新**：记录内嵌 `candidates_snapshot` 与 `source_sheet_sha256`；若 r743 sheet 后续变化，旧记录仍可追溯到当时候选框快照，重新解析需重新运行并显式 `--overwrite`。
