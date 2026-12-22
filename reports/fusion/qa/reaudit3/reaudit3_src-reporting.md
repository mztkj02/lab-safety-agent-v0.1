# R3 逐行复审 · src-reporting（7 文件）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；分支 `1221night`；HEAD `31b872a42d780eeff717b6c0c9ffa228c066cee7`。
- 复审时间：2026-12-22（Asia/Shanghai）。
- 只读：未改 `src/`、`app/`、`ui/`、`tests/`；只新增本报告与 `probes/repro_r3_src_reporting.py` / `.out.txt`。
- 结论：**新增 7 条 — P0 0 / P1 0 / P2 2 / P3 5**。
- 去重：R2 的 `src-reporting` 报告缺产（`R2_CLOSURE_r896.md:11-13`），`report_pdf_r875.py` / `prompt_templates.py` / `tools.py` / `toolkit.py` / `runtime.py` 本轮是第一次逐行读。`main.py` / `evaluate.py` 在 R2 已读；本轮只报新问题。R2-SC-09（`--max-frames 0`，`tools.py:236-242`）仍在，**不重计**（见 §R2 遗留）；R2-SEVAL 的观察项不重报。

## 覆盖

| 文件 | 行数 | SHA256 前 16 | 已读（read offset/limit 分段） |
|---|---:|---|---|
| `src/report_pdf_r875.py` | 1649 | `406F04A5242730B6` | 1–300 / 301–600 / 601–900 / 901–1200 / 1201–1500 / 1501–1649 |
| `src/prompt_templates.py` | 721 | `18A6341D54F5978E` | 1–300 / 301–550 / 551–721 |
| `src/tools.py` | 288 | `A9AB42C24EA46FCA` | 1–288 |
| `src/toolkit.py` | 635 | `F9E6D831D36D4B50` | 1–320 / 321–635 |
| `src/main.py` | 526 | `DA72BD07C7AC84BA` | 1–270 / 271–526 |
| `src/runtime.py` | 525 | `27E3C7E04CAFFFCC` | 1–270 / 271–525 |
| `src/evaluate.py` | 705 | `B633C3FF640DC062` | 1–260 / 261–510 / 511–705 |

**已读 5049 / 5049 行，无跳段，未读 0 行。** 另只读核对（仅调用语义，不计入覆盖）：
`app/server.py:4230-4275, 5025-5104, 7385-7423, 7445-7520, 1715-1745`；
`src/pipeline.py:79, 147-176, 190-230, 315-343, 400-429, 600-625, 780-850`；
`src/events.py:33-43`；`src/llm.py:133-170`；`src/llm_trace_display_r896.py`（全文 103 行）；
`src/risk_rules.py:355-388`；`src/lab_memory.py:209-266, 303-390, 495-522`；
`tests/test_report_pdf_r875.py`、`tests/test_prompt_presets_r868.py`、`tests/test_runtime.py`（相关段）。

- `git diff ca4d603..HEAD -- src/report_pdf_r875.py src/prompt_templates.py src/tools.py src/toolkit.py src/main.py src/runtime.py src/evaluate.py` → 空（7 文件与 R2 基线逐字节相同）。
- 目标 7 文件 `git status --short` 为空。
- 现有测试（只读运行）：
  `.venv\Scripts\python.exe -m pytest tests/test_report_pdf_r875.py tests/test_prompt_presets_r868.py tests/test_p2_pt04_prompt_templates.py tests/test_runtime.py tests/test_runtime_integration.py tests/test_evaluate.py tests/test_evaluate_paths.py tests/test_fix_w3_eval_r896.py tests/test_fix_w3_eval_p2_r896.py tests/test_analysis_record_security_r896.py tests/test_safety_agent.py -q`
  → **196 passed, 3 warnings in 13.87s**。
- 探针：`reports/fusion/qa/reaudit3/probes/repro_r3_src_reporting.py`；输出 `repro_r3_src_reporting.out.txt`（UTF-8，PT-01 / RT-01 / MAIN-01 / RP-01 / RP-02 / TOOL-01 / TOOL-02）。
- 未联网、未调真实模型；探针只用临时目录和 fake pipeline。

## 总表

| ID | 级别 | 位置 | 问题 |
|---|---|---|---|
| R3-REP-01 | **P2** | `src/runtime.py:175-176, 200-208, 315-399, 401-422` | 缓存 key 只在 `analyze()` 入口算一次：等信号量/等实例锁期间 LLM 配置变更后，重试循环仍用旧 key → 退役新配置实例并建出「旧 key、新配置」实例；设置改回旧值后直接命中它（实测：当前配置 model-a，拿到的 pipeline 是 model-b 下构建的） |
| R3-REP-02 | **P2** | `src/prompt_templates.py:209-244, 278-297` | `_normalise_entry` 只把 id/task/name/text 的校验放进 try；`provider`/`model`/`notes` 的 `_line_field` 在 try 外抛 `PromptTemplateError` → 一条坏模板拖垮整库（list/get/resolve 全抛），与「坏条目跳过」契约相反 |
| R3-REP-03 | P3 | `src/main.py:334-347`（对照 `src/evaluate.py:666-677`） | `main.py evaluate` 没有 `evaluate.py main()` 的 `--names` 校验：重复名称 / 同名目录 → `out-json` 字典只留一组（静默覆盖）；同输入 `evaluate.main` 会 rc=2 拒跑 |
| R3-REP-04 | P3 | `src/tools.py:234-242` | `max_frames > frame_count` 时位置公式重复取同一帧：2 帧视频抽 4 帧 → 4 个文件、时间戳 `0,0,.2,.2`、两对同 md5 → 重复模型调用、`frame_count` 虚增 |
| R3-REP-05 | P3 | `src/report_pdf_r875.py:1391-1392` | `_default_session_roots` 把 `"*/run_artifacts/sessions"` 写了两次 → 匹配时同一 session root 返回两次，`list_analysis_records` 重复遍历同一棵树（记录按 id 去重，只浪费 IO） |
| R3-REP-06 | P3 | `src/report_pdf_r875.py:660-677` | 无 `summary` 的 report dict：回退口径把 rejected 计入 `total`/`effective`/`needs_review`（`high` 却排除 rejected）→ 「有效 2 条」里含 1 条已驳回，内部矛盾 |
| R3-REP-07 | P3 | `src/toolkit.py:590-592` | `_search_cases` 的 `c.get('note','')[:40]` 遇 `note=None` 抛 `TypeError` → 整个 `search_cases` 工具返回「执行失败」，该轮案例检索不可用 |

---

## R3-REP-01 · P2 · BUG（并发/缓存）— `key` 在等待前算死：LLM 设置 A→B→A 后命中用 B 配置建的实例

### 位置与证据

- `src/runtime.py:175-176`：key 在 `analyze()` 最开头一次算好（`base_key + (_llm_settings_digest(root),)`），之后才去等项目信号量（`:200-202`）、全局信号量（`:204-206`）、实例锁（`:388-394`）。
- `src/runtime.py:315-399`：`_checkout` 的 `while True` 重试循环**没有重新算 key**；被顶替的 waiter 走 `_finish(entry, failed=True)`（`:399`）后回到 `:321` 的 `self._entries.get(key)`，用的还是旧 key。
- `src/runtime.py:401-422`：`_retire_superseded_locked(key)` 按 `key[-1]`（LLM 摘要）淘汰同项目「摘要不同」的 entry —— 用旧 key 重试时，会把新配置的实例当成 superseded 退役。
- `src/runtime.py:325-327`：命中旧 key 的 entry 只按 key 判断，不看 entry 的 pipeline 是何时、用哪份配置建的。

### 触发（可复现，探针 RT-01，已实跑）

1. 项目 `configs/llm_config.json` 的 `model=model-a`；`PipelinePool(max_size=4, idle_ttl=None, global_limit=8, project_limit=8, acquire_timeout=5)`，factory 在构造时记录当时的 `llm_config.model`（真实 `SafetyAnalysisPipeline.__init__` 也是此时 `get_llm()` 定下 `self.llm`，`pipeline.py:79`）。
2. 线程 T1 `pool.analyze(...)` → 建 A（model-a）并在 `pipeline.analyze` 里阻塞。
3. 线程 T2 用同参数 `pool.analyze(...)` → key=a 命中 A，`entry.users==2`，阻塞在 `entry.lock`。
4. 把配置改成 `model-b`；T3 `pool.analyze(...)` → key=b → `_retire_superseded_locked` 把 A 从 `_entries` 摘除（A.users=2，暂不关）→ 新建 B（model-b）。
5. 放行 T1 → T1 `_finish` 后 T2 拿到锁，`:396` 判 `broken`（`_entries.get(a)` 已 None）→ `_finish(failed=True)` → 回到 `:315` → `_entries.get(a)` 无 → `_retire_superseded_locked(a)` **把 B 删掉并关闭** → factory 再次调用，建出 **A′：内容用当前 model-b，但 key 仍是旧摘要 a**。
6. 配置改回 `model-a`；T4 `pool.analyze(...)` → key=a → 直接命中 A′（`entry` 在、`broken` False）→ 使用 **用 model-b 配置构建的 pipeline**。

探针输出（`repro_r3_src_reporting.out.txt`）：

```
{"probe": "RT-01", "users_before": [2], "errors": [],
 "created": [{"model_at_creation": "model-a", "closed": 1, "calls": 1},
             {"model_at_creation": "model-b", "closed": 1, "calls": 1},
             {"model_at_creation": "model-b", "closed": 0, "calls": 2}],
 "current_config": "model-a", "t4_pipeline_model_at_creation": "model-b",
 "t4_is_same_as_B": false, "t4_is_new": true,
 "stats": {"hits": 2, "creates": 3, "destroys": 2, ... "pool_size": 1}}
```

同源但更浅的一层：默认 `project_limit=1`（`server.py:1727`）时，排队等**项目信号量**的请求也在入口算好 key（`:176` 早于 `:200`）；等它拿到名额时设置已改，`_checkout(old key)` 会命中旧配置的 idle entry。这条不需要 project_limit>1，但语义上是「排队前提交的请求沿用旧配置」，是否算 bug 有解释空间；上面 A→B→A 的**错误配置复用**没有歧义。

### 影响

- 用户把 LLM 设置从 A 改到 B 又改回 A（或改回历史任一摘要）后，**请求可能拿到用 B 配置构建的 pipeline**：`SafetyAnalysisPipeline.__init__` 里 `self.llm = get_llm(...)` 在构造时固定，之后不会重读配置 → provider/model/base_url/api_key 全是错的，`mode/model_calls/usage` 也记到错误后端。
- 即使不回改，也会把新配置的 B 关闭、多建一次（`creates=3, destroys=2`），`hits/creates/destroys` 统计被污染；`_entries` 里留下「key 说 A、内容是 B」的错位实例。
- 只要请求在等信号量或实例锁期间设置发生变更就能进入该路径（改设置 + 排队分析是正常操作）。

### 最小修法

把 key 的计算挪进 `_checkout` 的循环：让 `_checkout` 接收 `base_key`（或 `key_factory`）而不是已算好的 `key`，在 `while True` 的**每轮开头**、以及 `analyze()` 拿到信号量之后，重新取 `_llm_settings_digest(root)` 拼 key；并在 `:315` 顶部重算。示意：

```python
def _checkout(self, base_key, root, strategy, options, deadline):
    while True:
        key = base_key + (_llm_settings_digest(root),)
        ...
```

（`analyze()` 里 `_checkout(base_key, ...)`；`_checkout` 返回后用同一 key 的 entry 不变。）补回归测试：按探针 RT-01 的 4 线程时序断言「配置改回 model-a 后拿到的 pipeline 的 model 是 model-a」，并断言 `creates` 不出现 A′ 这种旧 key 新内容的 entry。

---

## R3-REP-02 · P2 · BUG（数据健壮性）— 一条模板的 provider/model/notes 非法 → 整库读不出来

### 位置与证据

- `src/prompt_templates.py:209-210` docstring 明说「读取时容错归一：坏条目跳过，不让单个坏条目拖垮整库」；`:258-259` 也写「默认只读容错：单条坏记录跳过」。
- `:218-224` 的 `try/except PromptTemplateError: return None` 只包住 `validate_template_id` / `validate_task` / `validate_name` / `validate_text`。
- `:230-243` 构造 entry 时 `_line_field(raw.get("provider") or "", "provider", max_len=MAX_FIELD_LEN)`、`model`、`notes` 三条都在 try **外面**；`_line_field` 对非字符串 / 控制字符 / 超长同样抛 `PromptTemplateError`（`prompt_templates.py:150-162`）。
- `load_store` 的 `:278-292` 循环对 `_normalise_entry` 没有 try → 异常直接冲出 `load_store`，`strict=False` 也救不了。

### 触发（探针 PT-01，已实跑）

在 `configs/prompt_templates.json` 的一份拷贝里把**任意一条**模板（例如 `risk_v31_default`）的字段改成：

- `provider = 123`（或 `model = {"x": 1}`）
- `notes = "a\nb"`（多行备注；`_line_field` 拒绝换行/控制字符）
- `notes = "x" * 501`

然后 `pt.load_store(path=...)` / `pt.list_templates(path=...)` / `pt.resolve_analysis_template("risk_v31_default", path=...)`。

```
{"probe": "PT-01 provider=int", "load_store": "RAISED PromptTemplateError: provider 必须是字符串",
 "list_templates": "RAISED ...", "resolve": "RAISED ..."}
{"probe": "PT-01 model=dict", ... "model 必须是字符串"}
{"probe": "PT-01 notes=newline", ... "notes 不能包含换行或控制字符"}
{"probe": "PT-01 notes=too_long", ... "notes 不能超过 500 个字符"}
{"probe": "PT-01 control bad-task-entry", "templates": 7}   # 对照组：task 非法确实被跳过
```

对照：`tests/test_prompt_presets_r868.py:445-464` 只覆盖了 `task` 非法 / id 非法 / 重复这类**在 try 内**的坏条目。

### 影响

- 一条坏记录 → 整个提示词模板库读不出来：`GET /api/prompt_templates`（`server.py:2215-2216` 捕获 `PromptTemplateError` 返回 400）、`get_template`、`save_user_template`（strict 读）全部失败。
- 即便用户选的是**另一条好模板**，`resolve_analysis_template` 也先 `load_store` 抛错 → `server.py:4274-4276` 返回 400「提示词模板不可用」→ 带模板的分析全部跑不了。
- 触发数据可能来自手工编辑/旧版本文件（旧版可能允许 notes 换行）——正是该函数承诺「跳过」而不是「拖垮」的场景。

### 最小修法

把 `:230-243` 的 entry 构造（至少 3 个 `_line_field` 调用）挪进 `:218-224` 的 try，或单独 try：

```python
    try:
        tid = validate_template_id(tid); task = validate_task(...)
        name = validate_name(name); text = validate_text(text)
        provider = _line_field(raw.get("provider") or "", "provider", max_len=MAX_FIELD_LEN)
        model = _line_field(raw.get("model") or "", "model", max_len=MAX_FIELD_LEN)
        notes = _line_field(raw.get("notes") or "", "notes", max_len=MAX_NOTES_LEN)
    except PromptTemplateError:
        return None
```

补参数化单测：provider/model/notes 各来一个非法类型/控制字符/超长，断言 `load_store` 返回其余 6 条模板且不抛。

---

## R3-REP-03 · P3 · BUG（CLI 数据丢失）— `main.py evaluate` 跳过 `--names` 校验，`out-json` 静默覆盖一组

### 位置与证据

- `src/main.py:334-347`：`names = args.names.split(",") if args.names else None`（**不 strip、不校验数量/空名/重复**），`:340` 缺名回退目录名，`:345` `payload = {name: metrics for name, _, metrics in runs}` —— 重名直接后写覆盖前写。
- 独立入口 `src/evaluate.py:666-677` 有完整校验：`--names` 数量必须等于 `--reports`、不能空名、**不能重复**（`--names 不能有重复名称（会覆盖 out-json 中的结果）`）、未给 `--names` 时多个 `--reports` 目录同名也报错。README:603 文档推荐的是 `python src/main.py evaluate ...` 这条入口，它绕过了这些校验。

### 触发（探针 MAIN-01，已实跑）

```
python src/main.py evaluate --labels L.csv --reports a b --names dup,dup --out-json out.json
```

- `a`、`b` 各含一份 `s1_report.json`（同一 labels 有 `s1`）。
- 控制台 `render_console(runs)` 会打印两组 `dup`；但 `out.json` 只有 `{"dup": {...}}`（一组），另一组静默丢失。
- 不给 `--names`、两个目录都叫 `run`（`x/run`、`y/run`）→ 同样只剩一个 key。
- 对照：`python src/evaluate.py ... --names dup,dup ...` → `returncode=2`，stderr `--names 不能有重复名称（会覆盖 out-json 中的结果）`。

```
{"probe": "MAIN-01 duplicate-names", "out_json_keys": ["dup"], "reports": 2, "stdout_has_both": true}
{"probe": "MAIN-01 evaluate.main contrast", "returncode": 2, ...}
{"probe": "MAIN-01 default-dirname-collision", "out_json_keys": ["run"]}
```

### 影响

- `out-json` 是下游对比表/脚本读取的机器可读结果；重名时它只剩一组，且没有任何警告（stdout 还有两组，更易被误读）。实验组对比 JSON 静默缺组。
- 与 `evaluate.py` 自己入口的行为不一致（同一份参数一个报错一个成功）。

### 最小修法

把 `evaluate.py:666-677` 的三段校验原样搬进 `cmd_evaluate`（或让 `cmd_evaluate` 直接复用 evaluate.main 的解析逻辑）：

```python
if args.names is not None:
    names = [n.strip() for n in args.names.split(",")]
    if len(names) != len(args.reports): parser.error(...)
    if any(not n for n in names): parser.error(...)
    if len(set(names)) != len(names): parser.error("--names 不能有重复名称（会覆盖 out-json 中的结果）")
else:
    names = [Path(r).name for r in args.reports]
    if len(set(names)) != len(names): parser.error("多个 --reports 目录同名，请用 --names 指定唯一实验组名称")
```

---

## R3-REP-04 · P3 · BUG（抽帧）— `max_frames > frame_count` 时重复抽同一帧

### 位置与证据

`src/tools.py:234-242`：

```python
frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
...
if frame_count <= 0:
    positions = list(range(self.max_frames))
else:
    positions = [
        min(int(frame_count * (i + 0.5) / self.max_frames), max(frame_count - 1, 0))
        for i in range(self.max_frames)
    ]
```

分母用 `self.max_frames` 而不是 `min(self.max_frames, frame_count)`。当 `max_frames`（默认 4）> `frame_count` 时，相邻 i 取整到同一个帧号：`frame_count=2, max_frames=4 → [0, 0, 1, 1]`；`frame_count=3 → [0, 1, 1, 2]`。

### 触发（探针 TOOL-01，已实跑）

用 cv2 写一个 2 帧的 mp4（5 fps），调 `VideoFrameExtractor(max_frames=4).extract_with_times(video, out)`：

```
{"probe": "TOOL-01", "cap_frame_count": 2, "returned": 4,
 "timestamps": [0.0, 0.0, 0.2, 0.2],
 "digests": ["17335cbc", "17335cbc", "f267fa6b", "f267fa6b"],
 "duplicate_frames": true}
```

### 影响

- 同一个画面被写 2 个文件、走 2 次感知/复核 LLM 调用（`model_calls`、`duration_ms` 与成本翻倍），而信息量没增加。
- `pipeline.py:329` `frame_count=total_frames`（=len(frames)）从 2 变 4；报告「处理帧数」虚增、时间戳出现重复（`0.0s、0.0s、0.2s、0.2s`）。
- `_temporal_fuse` 的按画面去重会把这对重复帧标成「该视频只有 2 个不同画面（其余 2 帧重复或几乎相同）」（`pipeline.py:922-925`）—— 源视频本来就只有 2 帧，这是抽帧器制造的重复，不是源视频的重复；持续占比的分母与说明都被误导。
- 短片段（<4 帧的合成/截图视频）或 `--max-frames` 设得比总帧数大时直接触发。

### 最小修法

用有效采样数：`k = min(self.max_frames, max(frame_count, 1))`，把 `:239-242` 的 `/ self.max_frames` 换成 `/ k` 且 `range(k)`；或 `positions = list(dict.fromkeys(positions))` 去重后保序。补单测：frame_count=2/3、max_frames=4 时 `len(returned)==frame_count` 且时间戳严格递增。

---

## R3-REP-05 · P3 · BUG（性能）— `_default_session_roots` 重复 pattern，同一 fusion session 树扫两遍

### 位置与证据

`src/report_pdf_r875.py:1391-1392`：

```python
for pattern in ("*/run_artifacts/sessions", "*/*/run_artifacts/sessions",
                "*/run_artifacts/sessions", "*/*/*/run_artifacts/sessions"):
```

第一和第三个 pattern 完全相同。`roots` 用 `extend` 追加，返回值 `:1397` 也不去重。

### 触发（探针 RP-01，已实跑）

在临时 root 下建 `reports/fusion/run1/run_artifacts/sessions/<session>/s1_report.json`（正是第一种 pattern 命中的布局），调 `rp._default_session_roots(root)`：

```
{"probe": "RP-01", "roots": ["...\\run_artifacts\\sessions", "...\\run_artifacts\\sessions"],
 "count": 2, "duplicate": true}
{"probe": "RP-01 records", "count": 1, "ids": ["20261222_010101_000001_s1"]}
```

（当前仓库恰好没有 `*/run_artifacts/sessions` 这层目录，所以现状没暴露；一旦有该布局的 fusion 快照就命中。）

### 影响

- `list_analysis_records` 用 `_iter_report_files(roots)` 遍历：同一棵树走两遍、每份 report JSON 解析两遍、`_meta_from_report` 调两次（含 `load_ux_copy`）；`load_analysis_record` 的 roots 同样重复。
- 记录最终靠 `seen_ids` 按 id 去重，**不产生错记录**；只浪费 IO/CPU（fusion 快照多时 `/api/analysis_records` 慢一倍）。

### 最小修法

删掉重复的那个 pattern；并在 `:1397` 去重保序：`return list(dict.fromkeys(path for path in roots if path.is_dir()))`。

---

## R3-REP-06 · P3 · BUG（统计口径）— 无 summary 的回退把 rejected 计进 total/effective/needs_review

### 位置与证据

`src/report_pdf_r875.py:657-677`：

- `:660-663` `high` 的回退**排除** `rejected`/`resolved`；
- `:664-666` `needs_review` 回退只数 `f.get("needs_human_review")`，不排除 rejected；
- `:667-669` `total = len(findings)` 把 rejected 算进去；
- `:672` `"effective": int(_safe_float(summary.get("effective", total)))` → 无 summary 时 effective 直接等于含 rejected 的 total（而 `models.AnalysisReport.summary` 的 effective 只数 `confirmed/simulated/uncertain`，`models.py:171`）。
- 结果 `:661-666` 与 `:672` 对 rejected 的口径自相矛盾（high 排除、effective/total/needs_review 不排除）。

### 触发（探针 RP-02，已实跑）

构造没有 `summary` 的 report dict：1 条 `status=rejected, severity=high, needs_human_review=True` + 1 条 `status=confirmed, severity=low`（当前仓库有 40 个 `*_report.json` 没有 `summary`，如 `reports/ppe_example_report.json`；`build_report_html(result)` 是公开 API，CLI `--report` 也接受任意 report JSON）：

```
{"probe": "RP-02", "counts": {"total": 2, "effective": 2, "high": 0,
 "needs_review": 1, "conflict": 0, "pending_review": 1}}
```

`high=0` 说明 rejected 已被排除，但 `effective=2` / `total=2` / `needs_review=1` 仍把它算进去。`_meta_from_report` 的记录摘要（`:1454-1464`）会显示「风险 2 条（高 0，待复核 1）」，而发现清单里只有 1 条 confirmed。

### 影响

- 无 summary 的旧报告/外部 report dict 生成的 PDF 与「分析记录」卡片：把已驳回条目算进「有效风险条目」「待复核」数量 → 页数/计数夸大、与清单里可见条目对不上（清单明确隐藏 rejected）。
- 与有 summary 的报告（`models.summary()` 口径）不一致 → 同一份内容 PDF 数字随是否带 summary 变化。

### 最小修法

回退分支与 `models.AnalysisReport.summary` 对齐：

```python
effective = sum(1 for f in findings if str(f.get("status")).lower() in {"confirmed", "simulated", "uncertain"})
total = sum(1 for f in findings if str(f.get("status")).lower() not in {"rejected", "resolved"})
needs_review = sum(1 for f in findings if isinstance(f, dict)
                   and f.get("needs_human_review") and str(f.get("status")).lower() not in {"rejected", "resolved"})
```

`"effective": int(_safe_float(summary.get("effective", effective)))`。补无 summary 场景单测。

---

## R3-REP-07 · P3 · BUG（工具）— `search_cases` 遇 `note=None` 抛 TypeError，整个工具失败

### 位置与证据

`src/toolkit.py:590-592`：

```python
text = "；".join(
    f"{c.get('original_risk_type')}→{c.get('correct_risk_type') or '未改'}（{c.get('note', '')[:40]}）"
    for c in cases
)
```

`c.get('note', '')` 在 key 存在但值为 `None` 时返回 `None` → `None[:40]` 抛 `TypeError`；`execute()` 的兜底捕获后返回 `ToolResult(ok=False, observation="工具 search_cases 执行失败：'NoneType' object is not subscriptable")`。`CaseMemory.load`（`tools.py:126-135`）只要求 JSON 是 list，不校验每条 note 的类型，所以 `null` 可进入。

### 触发（探针 TOOL-02，已实跑）

`memory/cases.json` 有一条 `note: null` 的 case（例如手工/历史数据，或直接调 `record_feedback(..., note=None)`；server 的 API 会强制非空，但数据层不校验），且 `original_risk_type` 与本次 `risk_type` 匹配：

```python
mem.add_case({"original_risk_type": "ppe_missing", "correct_risk_type": "ppe_missing",
              "note": None, "case_id": "c1"})
reg.execute({"tool": "search_cases", "args": {"risk_type": "ppe_missing"}}, image)
```

```
{"probe": "TOOL-02", "ok": false,
 "summary": "执行失败：'NoneType' object is not subscriptable",
 "observation": "工具 search_cases 执行失败：'NoneType' object is not subscriptable"}
```

（未给 `risk_type` 的分支 `:570-573` 不切 note，不受影响；只有按 risk_type 检索、且结果里含 note=None 的 case 才触发。）

### 影响

- 一个坏 case 让 `search_cases` 对**所有命中它的 risk_type** 都返回「执行失败」——列表推导整体异常，其余正常 case 也拿不到；该轮 Agent 失去案例检索这条证据来源（工具调用仍记日志/消耗轮次）。
- 与 `load_predictions` 之类「坏条目显式处理」的健壮性口径不一致。

### 最小修法

`c.get('note')` 做字符串归一：`str(c.get("note") or "")[:40]`（或 `(c.get('note') or '') if isinstance(...)`）。

---

## R2 遗留（仅备注，不重计）

- **R2-SC-09（P3）**：`src/main.py:405` `--max-frames` 无正数校验 + `tools.py:236-242` 0/负 `max_frames` → `positions=[]` → `extract_with_times` 返回 `[]` → pipeline 报「无法读取该视频文件」。HEAD 仍在（本轮 `tools.py` 同位置同代码），**不重计**。
- R2-SEVAL 的 `evaluate.py` 观察项（`invalid_prediction_rate` 分母 / `predicted_samples` 含 labels 外样本等）本轮未重报；R2F-01 wontfix 未重报。
- 本轮新发现与 R2 已记录项无重复（R2 未产出 `src-reporting` 报告）。

## 未计数观察

- `src/report_pdf_r875.py:672` 的 `int(_safe_float(summary.get("effective", total)))` 在 `summary` 含 `"effective": null` 时会得 0（`_safe_float(None)=0.0`），不是回退到 total；只在畸形 summary 下出现，未单列。
- `src/main.py:270` `cmd_inventory` 直接取 `item['state']` / `item['hazard_class']`，而 `lab_memory.load` 只校验 name/aliases（`lab_memory.py:246-265`）；若某条旧登记缺这两个键，`main.py inventory` 会 KeyError（当前 `memory/lab_inventory.json` 5 条齐全，未触发，未单列）。
- `src/evaluate.py:399` `predicted_samples = len(predictions)` 会把报告目录里 labels 之外的 `*_report.json`（例如 `leakage_report.json` 这类非分析报告）也算进去；当前评测目录不含此类文件，未单列。

## 逐文件小结

| 文件 | 新增 | 说明 |
|---|---|---|
| `report_pdf_r875.py` | 2×P3（RP-05, RP-06） | 其余（HTML 转义、bbox、记录索引边界、PDF 临时文件/页码、截断披露等）逐行核对未见新 P0–P2；R896 旧问题已修未重报 |
| `prompt_templates.py` | 1×P2（RP-02） | 写路径校验/锁/原子写未见新问题 |
| `tools.py` | 1×P3（RP-04） | R2-SC-09 不重报 |
| `toolkit.py` | 1×P3（RP-07） | 工具执行/裁剪/OCR/检测主路径未见新 P0–P2 |
| `main.py` | 1×P3（RP-03） | 其余子命令与 argparse 未见新问题 |
| `runtime.py` | 1×P2（RP-01） | 信号量顺序/retire/close/evict 其余路径未见新问题 |
| `evaluate.py` | 0 | 未发现新的可复现缺陷；R2 观察项未重报 |
