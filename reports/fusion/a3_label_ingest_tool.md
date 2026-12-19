# A3 微信人工标注入录 CLI（零 API）— task-57

- 状态：**完成**；`scripts/record_a3_user_labels.py` + 测试 + 本报告，未 commit/push。
- 测试：`pytest tests/test_a3_record_user_labels.py -q` → **48 passed**（31 个测试函数，参数化展开 48 项；多次运行耗时约 0.3–0.4s）。
- 写入边界：仅写 `scripts/record_a3_user_labels.py`、`tests/test_a3_record_user_labels.py`、`reports/fusion/a3_label_ingest_tool.md`。
  **未修改**现有 `reports/fusion/a3_labeling_filled.csv`、`reports/fusion/a3_labeling_user_replies.md`、模板脚本、`src/`、configs、任何 blind 数据。
- 真实文件 SHA256（工具编写/测试前后一致）：
  - `a3_labeling_filled.csv`：`b008139ef5d06dd512c6c35c6425432080cbf29c0a4505f06390b89b6c5566b8`（11207 bytes）
  - `a3_labeling_user_replies.md`：`42b209b3920b9be0cb1056145803e505611b5ffe562eaf261cef201cca097dfe`（3126 bytes）

## 1. 交付物

| 文件 | 作用 |
| --- | --- |
| `scripts/record_a3_user_labels.py` | 零 API 的保守录入 CLI：解析 `#NN` 微信行、更新 filled CSV、追加原始回复日志；默认 dry-run。 |
| `tests/test_a3_record_user_labels.py` | 48 项临时 CSV/日志测试（全部使用 `tmp_path`，只读真实 CSV 的表头校验一处）。 |
| `reports/fusion/a3_label_ingest_tool.md` | 本说明：用法、示例、映射、边界、测试证据。 |

设计原则：**只录入用户明确给出的字段；绝不猜测。** 只写 CSV 的人工标注字段（容器数/热源数/活性热源/标签可见性/notes/annotator/annotated_at/annotation_status），永不推断或写 `risk_types_gt`、坐标，identity/template 列保持原值。

## 2. 快速开始

当前真实 `a3_labeling_filled.csv` 已 **45/45 人工填写**，所以直接对默认 `--labels` 运行通常会看到 `跳过 #NN ... 需 --overwrite`（这是默认保护行为，正常）；要演练“新行录入”请用 §6 的空白模板副本，要修正真实已填行才加 `--overwrite`。

```powershell
# 仓库根目录；以下示例均可用 .venv\Scripts\python.exe
# 默认 dry-run：只读 labels CSV，打印计划更新/跳过/警告；不写 CSV、不建/不追加日志
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text "#16 12 0 否 部分可見"

# 把整段微信原文存成 UTF-8 文件（可带 BOM），先预览再写入
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text-file tmp\wechat_reply.txt --dry-run
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text-file tmp\wechat_reply.txt --apply --now 2026-12-19T13:40:00+08:00

# 已有人工填写行：默认跳过；确认要替换时才加 --overwrite（notes 仍追加旧原话，不丢历史）
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text "#16 13 0 否 some" --apply --overwrite

# 对副本演练（不碰真实文件）
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text "#16 12 0 否 some" --labels tmp\filled_copy.csv --log tmp\log_copy.md --apply
```

参数：

| 参数 | 说明 |
| --- | --- |
| `--text TEXT` / `--text-file FILE` | 二选一，必须且只能给一个。原始文本；`--text-file` 仅接受 UTF-8 / UTF-8-BOM（非法编码报错退出 2，不写任何文件）。整段原文原样记入日志。 |
| `--labels PATH` | filled CSV，默认 `reports/fusion/a3_labeling_filled.csv`（相对脚本仓库根定位；显式相对路径按当前目录解析）。 |
| `--log PATH` | 原始回复日志，默认 `reports/fusion/a3_labeling_user_replies.md`。必须与 `--labels` 不同文件。 |
| `--apply` | 真正写 CSV 并追加日志。**不加则永远 dry-run**。 |
| `--dry-run` | 显式 dry-run（默认行为；与 `--apply` 互斥）。 |
| `--overwrite` | 允许替换已有人工标注行；仅 `--apply` 时产生写入。不加时已填行一律跳过。 |
| `--now TIMESTAMP` | 可选 ISO-8601 时间戳，同时用于 `annotated_at` 与日志标题。默认当前时间，固定 `+08:00`。 |

退出码：`0` = 正常完成（含全行跳过、越界警告、无可应用行）；`2` = 参数/文件/编码/schema 错误（错误打印到 stderr，不写或尽量不写文件）。警告打印在 stdout 摘要中（同时写入日志块）。

## 3. 输入格式与映射

只处理**行首为 `#NN`** 的行；`#NN` 后可跟空白或逗号（ASCII `,` / 全角 `，`），字段间分隔符为任意空白或逗号。行首尾空白忽略（notes 记录 strip 后的原行）。空行忽略；不带 `#NN` 的说明文字/标题/`#abc` 等行忽略（计入“忽略非 #NN 行”）。单个数字编号也接受并规范成两位：`#1` → `#01`。

首选完整格式（严格按位置）：

```text
#NN <container_count_gt> <heat_source_count_gt> <active_heat_visible> <label_region_visible_for_containers>
```

| 字段 | 接受 token（大小写不敏感仅对英文） | 写入 |
| --- | --- | --- |
| container | ASCII 数字（`0`、`8`、`012`） | `str(int)`，如 `012`→`"12"`；`container_kind=exact` |
| container | `≈N`、`~N`、`约N`（N 为 ASCII 数字，不能有空格） | `str(int)`，如 `≈05`→`"5"`；`container_kind=approx` |
| container | `非常多`、`很多`、`未知`、`unknown`、`?` | `"unknown"`；`container_kind=nonnumeric` |
| heat | ASCII 数字 | `str(int)`（`0` 保留） |
| active | `是`、`yes`、`true` | `"true"` |
| active | `否`、`false` | `"false"` |
| active | `unknown`、`?` | `"unknown"` |
| visibility | `全部可見`、`全部可见`、`all` | `"all"` |
| visibility | `部分可見`、`部分可见`、`some` | `"some"` |
| visibility | `全不可見`、`全不可见`、`none` | `"none"` |
| visibility | `unknown`、`?` | `"unknown"` |

说明：`yes` 与 `是/true` 同映射为 `true`；容器/热源数经整数规范化（去前导零）。`unknown`/`?` 只按用户原词录为 `"unknown"`，不推断具体数值。全角/半角空白（含 Tab）均可作分隔符。示例：`#16 12 0 否 部分可見`、`#20,0,0,否,全不可見`、`#21，0，0，否，none`、`#17 ≈10 0 否 some`。

### 3.1 严格解析与“自由文本”回退

1. 从第 1 个 token 起按顺序尽量吃掉合法的 container → heat → active → visibility 前缀。
2. **尾部缺失字段允许**并留空（如 `#10 5 0 否` → visibility 空；`#11 3` → 后三项空）。此时 `annotation_status=partial_user_wechat`（即使容器是精确数/近似数）。
3. 若遇到**非法 token**，或四个字段后仍有**多余 token**，或行首就不是可识别的 container（例如 `4（？）`、`4個`、`大概五个`、`僅僅只有...`）：**整行按自由文本处理**——不抢救、不推断任何结构化字段，只把原话追加进 notes，状态 `partial_user_wechat`。
4. 因此 `#06 4（？） 1 否 some`、`#07 4 個器材 1 否 some` 都归为自由文本（四个结构化字段保持原样）；**不会**把 `4（？）` 猜成 `unknown` 再顺手录 heat/active/visibility。`#04 僅僅只有一個器材...`、`#15 人無遮擋` 同理。
5. 不剥离尾部标点，不接受 `#16: ...`、`#16、...` 之类非约定分隔；此类行按“非 #NN 行”忽略，不会乱写。

### 3.2 annotation_status 规则

| 情形 | status |
| --- | --- |
| 自由文本 / 无法严格解析 | `partial_user_wechat` |
| 四个字段齐全，container=精确数字 | `single_user_wechat` |
| 四个字段齐全，container=≈/~ /约 近似 | `approx_user_wechat` |
| 四个字段齐全，container=非常多/很多/未知/unknown/? | `partial_user_wechat` |
| 任一尾部字段缺失（无论精确/近似） | `partial_user_wechat` |

### 3.3 notes / annotator / annotated_at

- notes **总是追加**：旧 notes 非空时以全角分号 `；` 连接，新片段为 `用户原话：<strip 后的整行原文>`（保留 `#NN` 前缀）。
- 仅当 container 为近似形式时，在**新片段末尾**追加固定后缀：
  `；container_count_gt 按用户≈估计值录入（近似、非精确）`
  例：notes = `用户原话：#17 ≈10 0 否 部分可見；container_count_gt 按用户≈估计值录入（近似、非精确）`
  （若已有旧 notes，则整体为 `旧备注；用户原话：...；container_count_gt ...`。）
- 非数字词（`非常多` 等）与自由文本**不加**近似后缀，只保留原话。
- 被更新行：`annotator="user_wechat"`；`annotated_at=--now` 原值（无时区则追加 `+08:00`）或默认当前 `+08:00` 秒级 ISO 时间。未更新行（跳过/未提及）的 `annotator/annotated_at` 不动。
- 真实 CSV 中原有旧 notes/旧时间会保留或随行更新；`--overwrite` 也不会删除旧 notes 历史。

## 4. 已填行保护、`--overwrite`、未提及行

**“已有人工填写”的判定（保守）**：行的 `container_count_gt`、`heat_source_count_gt`、`active_heat_visible`、`label_region_visible_for_containers`、`notes`、`annotator`、`annotated_at`、`risk_types_gt` 任一非空，或 `annotation_status` 非空且 ≠ `blank_template_not_labeled`，即视为已填。空白模板行（14 列中仅 identity + `annotation_status=blank_template_not_labeled`）才可直接录入。

- **默认（无 `--overwrite`）**：已填行**整行跳过**；不改任何字段、不追加 notes、不更新 annotator/time；CSV 不因该行重写。打印 `跳过 #NN ... 需 --overwrite`，日志仍追加本次原始输入块（`--apply` 时）。
- **`--apply --overwrite` + 结构化行**：用本次严格解析结果**替换四个结构化字段**（缺失的尾部字段写空，即“缺少字段留空”），更新 notes（旧备注保留 + 追加原话）、annotator、annotated_at、annotation_status；`risk_types_gt` 与 identity 列（contact_index/image_id/image_path/width/height）原值不动，其他列原样保留。
- **`--apply --overwrite` + 自由文本行**：遵守“自由文本仅 notes + partial，不动四个结构化字段”——**四个结构化字段保持旧值**，仅 notes 追加原话、annotator/time 更新、status 改为 `partial_user_wechat`。这是有意设计（不因一句无法解析的备注清掉已录数字）；若旧行是完整数字，此时会保留数字但状态降为 partial，复核时需注意。
- **未提及行**：逐行原样保留（值、列顺序、原始行文本均不变）。
- **重复/多次出现**：按输入行序逐条处理，遇到同一 `#NN` 再出现时发 `重复出现` 警告。
  - 无 `--overwrite`：首次生效后行即已填，后续同编号行被跳过（first wins；若行原本已填则全部跳过）。
  - 有 `--overwrite`：后者覆盖结构化字段（last wins），notes 依次追加所有原话（历史保留），状态/时间为最后一次。
- **行不存在**：`#NN` 在 `01–45` 内但 CSV 没有对应 `contact_index` → 警告并跳过（不影响同批其他合法行）。
- **越界**：`#NN` 的数值不在 01–45（`#00`、`#46`、`#99`、`#100` 等，匹配行首 `#` 后任意位数）→ 警告并忽略，不写入；`#100` 不会被当成 `#10`。`#abc` 这类不是数字编号的行按普通非 `#NN` 行忽略（无越界警告）。

## 5. `--apply` 日志与 dry-run 的精确语义

- **dry-run（默认，或 `--dry-run`）**：只读 `--labels` CSV；不写 CSV、不建/不追加日志、不创建目录/临时文件。stdout 展示拟更新字段（before → after）、拟跳过行、忽略计数与警告。真实 CSV 上实测 dry-run 后两文件 SHA256 完全不变（见上）。
- **`--apply` 且有可更新行**：先原子替换 CSV（同目录临时文件 + `os.replace`），再向日志追加一个块。若日志追加失败，CSV 可能已更新；用同一输入重跑（不加 `--overwrite` 时这些行会全部跳过，但原始输入块仍会追加到日志）可补齐日志而不重复改数据。
- **`--apply` 但无可更新行**（全跳过 / 非 `#NN` 行 / 越界 / 缺目标）：CSV **不重写**；日志仍追加整段原始输入块，保证每条用户消息可审计。
- **空白/空输入（含 `--apply`）**：真正 no-op——不改 CSV、不写日志、不新建日志；输出“输入为空”。`--text-file` 仅含空白/BOM 同样 no-op。
- 日志块（追加，不重写旧内容）：
  - 标题：`## <时间戳> · A3 用户人工标注入录（record_a3_user_labels.py）`
  - 元信息：时间、输入来源（`--text` 或 `--text-file <path>`）、`overwrite=yes/no`、性质说明（用户微信人工标注原话；非自动推断、非独立盲测金标）；
  - **整段原始输入原文**放在 `text` 代码围栏内，逐字保留（原始输入含反引号时自动加长围栏）；
  - 录入结果计数、更新行编号及状态、跳过行、警告（含越界/重复/缺目标）。
  - 已有日志：字节前缀完整保留、只追加；自动保证旧内容与新标题间有一个空行；沿用原有 BOM（有则保留、无则不加）与换行风格（CRLF/LF）。文件不存在或为空时创建 UTF-8 BOM + 简短文件头（与现有日志同风格）再写首块。
- CSV 保真：保留原表头**列名与顺序**（含任何额外列）、UTF-8 BOM（有则保留）、CRLF/LF 换行风格；未改动行重新序列化后与原始行逐字节一致（测试验证）；更新行只改上述人工字段。要求 14 个既有列齐全，缺列、重复列名、行字段数多于表头、contact_index 重复均拒绝写入（退出 2，CSV 不动）。
- `--now`：默认 `datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")`，形如 `2026-12-19T13:30:00+08:00`；带时区的 `--now` 原样使用（`Z` 合法）；naive `--now`（无时区）按 `+08:00` 解释后追加后缀；非法时间退出 2 且不写任何文件。
- 不调用任何模型/API/网络，不读环境凭据，不生成坐标/风险类型。

## 6. 示例

下面用一份空白 45 行模板副本（`--labels tmp\blank.csv --log tmp\log.md`）演示写入。当前真实 filled CSV 已 45/45 已填，直接对真实文件运行同一输入会全部跳过（除非 `--overwrite`，见本节末尾的修正示例）。先把输入存为 `tmp\wechat_reply.txt`（UTF-8）：

```text
以下是我补的标注
#16 12 0 否 部分可見
#17 ≈10 0 否 部分可見
#02 非常多 0 否 some
#04 僅僅只有一個器材，我不知道能不能算容器
#06 4（？） 1 否 some
#15 人無遮擋
#18 3 0 否
#10 5 0 否
#46 1 0 否 some
```

先 `--dry-run` 预览，再执行 `--apply --now 2026-12-19T13:40:00+08:00 --labels tmp\blank.csv --log tmp\log.md`。预期结果如下（同逻辑已由临时 CSV 测试与真实格式副本 smoke 验证）：

| 行 | container_count_gt | heat | active | visibility | status | notes / 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| `#16 12 0 否 部分可見` | `12` | `0` | `false` | `some` | `single_user_wechat` | `用户原话：#16 12 0 否 部分可見` |
| `#17 ≈10 0 否 部分可見` | `10` | `0` | `false` | `some` | `approx_user_wechat` | 原话 + `；container_count_gt 按用户≈估计值录入（近似、非精确）` |
| `#02 非常多 0 否 some` | `unknown` | `0` | `false` | `some` | `partial_user_wechat` | `用户原话：#02 非常多 0 否 some`（无后缀，不猜数字） |
| `#04 僅僅只有一個器材，我不知道能不能算容器` | 空 | 空 | 空 | 空 | `partial_user_wechat` | `用户原话：#04 僅僅只有一個器材，我不知道能不能算容器` |
| `#06 4（？） 1 否 some` | 空 | 空 | 空 | 空 | `partial_user_wechat` | 整行原话；不抢救 trailing `1 否 some` |
| `#15 人無遮擋` | 空 | 空 | 空 | 空 | `partial_user_wechat` | `用户原话：#15 人無遮擋` |
| `#18 3 0 否` | `3` | `0` | `false` | 空（缺失） | `partial_user_wechat` | `用户原话：#18 3 0 否` |
| `#10 5 0 否` | `5` | `0` | `false` | 空（缺失） | `partial_user_wechat` | `用户原话：#10 5 0 否` |
| `#46 1 0 否 some` | — | — | — | — | — | 警告 `#46 超出 #01–#45 范围，已忽略`；不写入 |
| `以下是我补的标注` | — | — | — | — | — | 非 `#NN` 行，忽略（计数，不写） |

日志尾部（追加）示意：

````text
## 2026-12-19T13:40:00+08:00 · A3 用户人工标注入录（record_a3_user_labels.py）

- 时间：2026-12-19T13:40:00+08:00
- 输入来源：--text-file tmp\wechat_reply.txt
- 模式：--apply；overwrite=no
- 性质：用户微信人工标注原话；不是自动推断、不是独立盲测金标。
- 用户原文：

```text
（整段输入原文，逐字）
```

- 录入结果：更新 8 行；跳过 0 行；忽略非 #NN 行 1 行；越界 1 行；警告 1 条；
- 更新：`#16`（single_user_wechat）、`#17`（approx_user_wechat）、`#02`（partial_user_wechat）、`#04`（partial_user_wechat）、`#06`（partial_user_wechat）、`#15`（partial_user_wechat）、`#18`（partial_user_wechat）、`#10`（partial_user_wechat）
- 警告：
  - 第 10 行：#46 超出 #01–#45 范围，已忽略（不写入、不猜测）
````

修正示例（真实 CSV 目前 45/45 已填；对真实文件执行会需要 `--overwrite`；本次任务**没有**对真实 CSV/log 执行 apply）：

```powershell
# 预览：已填行默认跳过
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text "#16 13 0 否 some"
# 确认修正 #16：容器数 12→13；notes 追加新旧两句原话；risk_types_gt / image 列不变
.venv\Scripts\python.exe scripts\record_a3_user_labels.py --text "#16 13 0 否 some" --apply --overwrite --now 2026-12-19T13:40:00+08:00
```

## 7. 测试与验证证据

命令与结果：

```text
.venv\Scripts\python.exe -m pytest tests/test_a3_record_user_labels.py -q
................................................  [100%]
48 passed in 0.29s
```

31 个测试函数 / 48 个参数化用例，全部用 `tmp_path` 创建 45 行、14 列、UTF-8 BOM + CRLF 的**临时 CSV** 与临时日志（不写真实 CSV/log）；唯一读真实文件的是表头与 `COLUMNS` 一致性只读断言。覆盖：

- 默认 dry-run / 显式 `--dry-run`：CSV 字节、目录列表、日志不存在均不变；
- 完整格式 `--apply`：3 行更新、其余 42 行与空白模板逐字典相等；BOM/CRLF、列顺序、45 行保留；日志含整段原文、时间、计数；
- 近似容器：`≈10`、`~37`、`约12`、`≈5`、`≈05`（去零）；整数串、固定 notes 后缀、`approx_user_wechat`；
- 中文可见性与 active 映射：全部/部分/全不可見（繁简）、`all/some/none`、`是/否/yes/true/false/unknown/?`、大小写不敏感、`?`→`unknown`；
- 非数字容器：`非常多/很多/未知/unknown/UNKNOWN/?` → `unknown` + 原话 + `partial_user_wechat`（无近似后缀）；
- 自由文本：`#04 僅僅...`、`#06 4（？） 1 否 some`、`#15 人無遮擋`、`#07 4 個器材 1 否 some`：只 notes+partial，四字段不碰；含 `--overwrite` 时旧结构化字段仍保留；
- 默认不覆盖：已填行全跳过、CSV 字节不变、日志仍记原文；任意非空旧字段（容器/notes/annotator/annotated_at/status/risk_types）都会触发跳过；
- `--overwrite`：四字段替换、旧 notes 保留并追加、annotator/time/status 更新、`risk_types_gt` 与 identity 列不变；`#05 4` 覆盖时缺失字段清空、状态 partial；
- 缺失尾字段留空/partial；合法前缀+非法尾巴按自由文本（`#13 8 0 否 some 多余尾巴` 四字段全不写）；
- 未提及行、未提及原始行、受保护列、`risk_types_gt` 全表不变；
- 空输入（空串、纯空白、BOM 空文件、BOM+空白文件）含 `--apply` 也完全 no-op；
- 越界 `#46/#00/#99/#100` 警告忽略、`#100` 不误当 `#10`、非 `#NN` 行忽略计数；`#16` 仍正常；缺目标 `#45` 警告跳过且 `#44` 仍应用；
- 重复行：无 overwrite 首条生效、第二条跳过、notes 仅一条；有 overwrite 最后一条生效、notes 两条历史、告警；
- 日志追加：旧内容+CRLF+BOM 前缀字节保留、空行分隔、两个时间块依次追加；无可应用行的 `--apply` 仍记录整段原文；
- `--text-file` UTF-8 BOM 输入、分段原文完整入日志；默认时间 `+08:00` 且用于 CSV+日志、`--now` 原样/naive 补 `+08:00`/非法 `--now` 退出 2 不写；
- CLI 校验：缺少/同时给两种输入源、`--apply --dry-run` 同时给均 SystemExit 2；缺必需列、labels 与 log 同路径、`--text-file` 或 labels 不存在均退出 2 且不写；
- 真实 filled CSV 表头 == `COLUMNS`（只读）。

额外只读/副本 smoke（未留临时文件、未改仓内文件）：

1. 对真实 `a3_labeling_filled.csv`（当前 45/45 已填）运行 dry-run 混合输入（`#16/#17/#04` + `#46`）：3 行显示 `跳过 ... 需 --overwrite`，`#46` 越界警告；两真实文件 SHA256 前后均为上列值。
2. 将真实 CSV/日志复制到系统临时目录，运行 `--apply --overwrite` 输入 `#17 ≈12...`、`#04 ...`、`#15 ...`、`#46 ...`：退出 0；仅第 4/15/17 物理行（`#17/#04/#15`）变化，其余 42 行原始行逐字不变；45 行、BOM、46 个 CRLF 保留；旧日志字节前缀完整保留并新增原始块与时间；临时目录已删除。

## 8. 边界、未做与注意事项

- **不是自然语言解析器**：不认识数字汉字（五/十）、`大约5个`、`4（？）`、括号说明、尾部句号等；这些一律自由文本（原话保留、不污染结构化字段），需人工确认后另发严格格式行。
- **不推断**：`risk_types_gt` 只读保留、绝不从风险描述或容器词推断；不写坐标；`container_count_gt` 只在用户给数字或近似N时写整数，`非常多/很多/未知` 只写 `unknown`；`heat_source_count_gt` 仅接受数字。
- **状态语义**：`single_user_wechat` 仅在四字段齐全且精确数字时使用；缺字段/非数字词/自由文本为 `partial_user_wechat`；近似为 `approx_user_wechat`（完整时）。`unknown`/`?` 表示“用户未给可判定值”，不等同于 0 或 false。
- **覆盖语义**：`--overwrite` 只影响结构化字段与 status/annotator/time，不删除旧 notes、不改 `risk_types_gt`/identity；自由文本 + `--overwrite` 故意不碰旧四字段（可能保留旧数字但 status=partial）。`--overwrite` 不带 `--apply` 只影响预览。
- **notes 只增不删**：重复 `--overwrite` 会把原话再次追加；CLI 不提供去重/撤销/清空 notes 功能；不要用其制造重复标注。
- **日志与 CSV 非同一事务**：CSV 为同目录临时文件原子替换；日志是 append-only。若日志追加失败，CSV 可能已更新；同一输入重跑可只补日志（行默认被跳过、不重复改数据）。若 CSV 替换失败，日志尚未写（先 CSV 后日志），重试即可。
- **CSV 校验严格**：要求原 14 列齐全；缺列/重复列名/行多列/重复 `contact_index`/非 UTF-8 均拒绝（退出 2）。不强制恰好 45 行，但假定 `contact_index` 为 `#01`–`#45`；越界与缺目标均有警告，不影响合法行。额外列会按原序保留。
- **日志覆盖边界**：`--apply` 即使没有任何可应用行（全跳过/全越界/全是普通文字），只要输入非空就会追加原始块（审计）；只有空白/空输入完全不写。若不想留日志预览，用默认 dry-run。
- **编码/平台**：CSV 与日志输入输出均为 UTF-8（保留/生成 BOM）；`--text-file` 仅 UTF-8/UTF-8-BOM，不自动猜 GBK；PowerShell 控制台显示中文可先设 `$env:PYTHONIOENCODING='utf-8'`（报告示例已在脚本入口对 stdout/stderr 设置 UTF-8）。`--now` 不做网络时钟校准。
- **性质**：录入的是 `user_wechat` 人工标注原话，仍属非盲 dev 标注，不是独立盲测金标；本工具不冻结数据、不参与授权/双标/仲裁、不碰 `make_a3_labeling_template.py`、`a3_eval_container_recall.py`、blind_v1/v2、默认 config/src。
- **当前真实数据状态**：`a3_labeling_filled.csv` 已 45/45 填满（本任务未改）。因此后续真实录入若针对已有行默认全部跳过；只有确实要修正某行时才加 `--overwrite`。新行/新批次应先 dry-run 核对“跳过/更新/越界”再 `--apply`。

## 9. 后续可接活（真实 member）

- `lead`：验收本 task-57；用户新回复到达后先 dry-run 再 `--apply`，修正已填行才 `--overwrite`；把本报告与 `a3_labeling_user_replies.md` 原始记录一并留档。
- `a3-label-ingest2`（我，完成后可接）：本 CLI 的二次只读复跑/小修；如需要可做“批量多日追加/按时间回放校验/只读 diff 报告”等后续小增强（需另建任务与写范围）。
- `a4-union-review`、`clean-v2-postmortem`、`blindv2-readiness`（均已完成各自当前任务，可接轻量独立只读 QC）：对本 CLI 做独立黑盒复跑/边界复核（只写报告，不改源码）；或由 `lead` 指派其他成员。
- `lead` 可暂缓/不排：`task-54` 需用户人工输入；`task-30` GPT 阻塞；`task-7` 环境阻塞；`task-37` prompt API 暂停；blind_v1/v2 相关仍须遵守授权/冻结边界。

—— task-57，`a3-label-ingest2`，2026-12-19
