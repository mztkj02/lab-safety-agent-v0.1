# R3 逐行复审 · src-experience（3 文件）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；分支 `1221night`；HEAD `31b872a42d780eeff717b6c0c9ffa228c066cee7`。
- 复审时间：2026-12-22（Asia/Shanghai）。
- 只读：未改 `src/`、`app/`、`ui/`、`tests/`；只新增本报告与 `probes/repro_r3_src_experience_probe.py` / `.out.txt`。
- 结论：**新增 7 条 — P0 0 / P1 0 / P2 3 / P3 4**。
- 去重：R2-EXP-01 已修，核对通过且未发现该修复的新回归（见 §R2 核对）；R2-EXP-02/03/04/08/09 在当前 HEAD 仍能复现，**不另计新 ID**（见 §R2 遗留）；其余 R2 条目未重报。

## 覆盖

| 文件 | 行数 | SHA256 前 16 | 已读 |
|---|---:|---|---|
| `src/experience_dataset.py` | 911 | `82E926A2F7E15E0C` | 1–911（1-230 / 231-470 / 471-710 / 711-911） |
| `src/experience_eval.py` | 865 | `5EC51B496CE3C065` | 1–865（1-220 / 221-460 / 461-700 / 701-865） |
| `src/experience_ablation.py` | 373 | `40D78DA4CDB34AA4` | 1–373（1-200 / 201-373） |

**已读 2149 / 2149 行，无跳段，未读 0 行。** 另只读核对（仅用于调用语义，不计入覆盖）：`src/llm.py:630-662, 770-959`（make_llm 的实例、`analyze_image`、stdout 无关）、`src/main.py:293-332`、`src/external_agreement.py:125-164`、`src/experiment_fewshot.py:231/1000-1002`、`tests/test_r2_src_p1_fixes.py:141-158`、`tests/test_fix_w3_exp_r896.py:179-191`、`tests/test_p2_w3_exp_r896.py`、R2 报告与 `R2_CLOSURE_r896.md`。

`git diff ca4d603..HEAD -- src/experience_dataset.py src/experience_eval.py src/experience_ablation.py` 只有 `experience_eval.py` 的 +4/-3（R2-EXP-01 的 `_verdict` 修复）；dataset / ablation 与 R2 基线逐字节相同。

**验证**：
- `.venv\Scripts\python.exe -m pytest tests/test_experience_dataset.py tests/test_fix_w3_exp_r896.py tests/test_p2_w3_exp_r896.py tests/test_statistics.py tests/test_r2_src_p1_fixes.py -q` → **70 passed in 1.09s**。
- 探针：`reports/fusion/qa/reaudit3/probes/repro_r3_src_experience_probe.py`；输出 `repro_r3_src_experience_probe.out.txt`（F1–F8，UTF-8）。
- 目标 3 文件 `git status --short` 为空；未联网、未调模型（F4/F8 用 stub / 子进程 fake LLM）。

## 总表

| ID | 级别 | 位置 | 问题 |
|---|---|---|---|
| R3-EXP-01 | **P2** | `src/experience_ablation.py:145,22,179,313`；`src/experience_eval.py:139,348-350,843`；`src/experience_dataset.py:554-555` | W3-EXP-04 只修了一半：ablation `full` 是 `prompt_block_full`（16 条教训 / 6159 字），基线 `with_exp` 仍是 `prompt_block`（8 条 / 4568 字）。「full=基线=等价 with_exp」不成立；eval 报告写「教训 16 条」实际只注入 8 条 |
| R3-EXP-02 | **P2** | `src/experience_eval.py:303-306,781,858`；`src/experience_ablation.py:340-346` | 中文 Windows 下 stdout 重定向（cp936/gbk）时，进度打印 `✓/✗` 抛 `UnicodeEncodeError` → 整模型结果被 `main()` 当「整体失败」丢弃；最终 `print(render_markdown(...))` 又因 U+2212 崩，exit 1 |
| R3-EXP-03 | **P2** | `src/experience_eval.py:831-833,351,503-519`；`src/experience_ablation.py:344-346,197-206,217-222,239-243` | 整模型 / 整切法失败只进 JSON/控制台：Markdown 里被静默跳过，且「失败调用」段写「无」；顶层 `errors` 从不渲染 |
| R3-EXP-04 | P3 | `src/experience_eval.py:319-321` | 「平均耗时」只对 `ok` 行求均值：超时失败行（最慢）被排除，全失败时 `avg_seconds=0.0` |
| R3-EXP-05 | P3 | `src/experience_dataset.py:780-786` | `check_no_leakage` 用整段 JSON 子串匹配：dev id/文本只要包含某个 test id 就误报泄漏，`build`/`record_correction` 失败 |
| R3-EXP-06 | P3 | `src/experience_eval.py:148-153,169-173`（+`score` 207,232-238） | `call_model` 在 `strip` 前判 truthy：`risk_type="   "` → `ok=True` 且 `pred=""`，不计失败、风险样本不计漏报，却被算成误报 |
| R3-EXP-07 | P3 | `src/experience_eval.py:815-819,838-839,348` | `--limit` 子集不写进 meta/报告：10 条冒烟报告写「`dataset/eval_test.jsonl`（10 张）」、全文无子集/limit 标记、无 record_ids |

---

## R3-EXP-01 · P2 · BUG — 消融 `full` 与基线 `with_exp` 不是同一个提示块（W3-EXP-04 只修了一半）

### 位置与证据

- `src/experience_ablation.py:145`：
  ```python
  "full": experience.get("prompt_block_full") or experience["prompt_block"],
  ```
  同文件 `:22` 写「`full`：完整经验包（基线，等价于 with_exp）」、`:179` 写「（与基线评测同一批）」、`:313` 写「+ 全部纠错教训 = 完整经验包（基线）」。
- 对照 `src/experience_eval.py:139`：`return base + "\n\n" + experience["prompt_block"]` —— 基线 with_exp 用的是 **compact** `prompt_block`。
- `src/experience_dataset.py:554-555`：`prompt_block = render_prompt_block(experience, compact=True)`，`prompt_block_full = render_prompt_block(experience, compact=False)`；`:623` 的 SFT 也用 compact。
- `src/experience_eval.py:348-350` 报告头写「经验包：教训 `meta['lessons']` 条」，`:843` 的 `prompt_chars = len(experience.get("prompt_block",""))`；`meta['lessons']` 来自 `len(confusion_lessons)` = 16。

根因：W3-EXP-04 的修复把 **ablation** 的 full 从 compact 换成 `prompt_block_full`，但 **experience_eval** 的 with_exp 没动。修前两边同为 compact（同源），修后变成两个不同的 treatment。

### 复现（F2，已实跑）

```python
exp = json.loads(Path("dataset/experience.json").read_text(encoding="utf-8"))
vs = ab.build_variants(exp)
rec = ev.load_eval_records()[0]
ev.build_system_prompt(rec, "with_exp", exp)   # base + prompt_block
```

```
[F2] len(prompt_block)=4568 len(prompt_block_full)=6159 len(variants['full'])=6159
[F2] variants['full']==prompt_block_full: True | ==prompt_block: False
[F2] eval with_exp prompt contains prompt_block: True | contains prompt_block_full: False
[F2] prompt_block: FP=5 confirmed=2 misclassification=1 total=8
[F2] prompt_block_full: FP=5 confirmed=5 misclassification=6 total=16
[F2] meta.source_counts.lessons = 16
```

触发条件：任意一次 `python src/experience_ablation.py`（报告把 full 标成「基线」「完整经验包」）；或把 `reports/ablation/ablation_*.md` 的 full 行与 `reports/experience_eval/eval_*.md` 的 with_exp 行并列比较（`experience_ablation.py:5-16` 的假设就是这么写的）；或看 eval 报告头「教训 16 条」而实际提示块只有 8 条。

### 影响

- ablation `full` 与 eval `with_exp` 差 **1591 字符、8 条 lesson（其中 5 条 misclassification）**：ablation 的「full=基线」、文件头的「等价于 with_exp」、报告里的「与基线评测同一批」都不成立；拿两份报告相互印证（「消融复现了基线」「经验包带来的变化」）就是 apples-to-oranges。
- eval 的 with_exp 实际只注入 8/16 条教训（6 条 misclassification 只剩 1 条），而报告写「教训 16 条」；`docs/EXPERIENCE_LADDER_REPORT.md` 的 4515 字符与表也是修前 compact 的旧值。
- 这是 W3-EXP-04 修复后新出现的「两边不再同源」，不是 W3-EXP-04 本身（那条是 ablation full 被 compact 截断，已修）。

### 最小修法

二选一，统一成同一个提示块，别两头各说各话：

- 推荐（延续 W3-EXP-04）：`experience_eval.build_system_prompt` 的 with_exp 改用 `experience.get("prompt_block_full") or experience["prompt_block"]`（1 行），同步 `meta.prompt_chars` 并重跑基线；ablation full 保持 full。
- 若坚持 eval 基线用部署时的 compact `prompt_block`：把 ablation 的 `full` 改回 `prompt_block`（1 行），另设 `full_experience` 变体，并删掉 `:22/:313` 的「等价/完整经验包」措辞（同时改 W3-EXP-04 的断言）。
- 未重跑前，报告里删掉「等价于 with_exp」「与基线评测同一批」的措辞。回归：断言 `ab.build_variants(exp)["full"]` 与 `ev.build_system_prompt(rec,"with_exp",exp)` 用同一块；`meta.lessons` 与块内实际 lesson 标题数一致。

---

## R3-EXP-02 · P2 · BUG — 中文 Windows 重定向 stdout（cp936）时 `✓/✗` 与报告打印 `UnicodeEncodeError`，整轮结果被当模型失败丢掉

### 位置与证据

- `src/experience_eval.py:303-306`：
  ```python
  flag = "✓" if row["ok"] else "✗"
  print(f"  [{model}][{mode}] {done}/{len(records)} {flag} ...", flush=True)
  ```
- `src/experience_eval.py:858` `print("\n" + render_markdown(payload))`；`:781` `recompute()` 的 `print(render_markdown(payload))`。报告文本含 U+2212：`:396` `"## 经验包带来的变化（with_exp − zero_shot）"`，另有 `✱`（:420）、`✅/❌/⚠`（:557-582）。
- `src/experience_ablation.py:340-346` 的 `run_variant` 复用 `ev.run_model(...)`（`progress=not args.quiet`，默认 True）；其 `:366` 打印 md（ablation md 本身 gbk 可编码）。

Windows Python 3.6+ 的**交互式**控制台用 UTF-8，但 stdout 被重定向（管道 / 文件 / 自动化捕获）时用 locale 编码；本机实测 `sys.stdout.encoding == 'gbk'`，`'✓'.encode('gbk')`、`'−'.encode('gbk')` 均失败。

### 复现（F8，已实跑；子进程不设 PYTHONIOENCODING、capture_output=True）

```
[F8] progress-on child returncode = 1
[F8] progress-on last error = UnicodeEncodeError: 'gbk' codec can't encode character '\u2212' in position 490: illegal multibyte sequence
[F8] progress-on model-failed line =   模型 Fake 整体失败：'gbk' codec can't encode character '\u2713' in position 23: illegal multibyte sequence
[F8] quiet child returncode = 1
[F8] quiet last error = UnicodeEncodeError: 'gbk' codec can't encode character '\u2212' in position 567: illegal multibyte sequence
```

（F8 的子进程把 `ev.make_llm` 换成返回合法 JSON 的 Fake，`--limit 1 --modes with_exp`；文件先写盘，再在 `print(render_markdown(payload))` 崩。）

链路：
1. 不带 `--quiet`：`work()` 的 `print(...✓...)` 在 worker 线程抛 `UnicodeEncodeError` → `fut.result()` 冒泡 → `run_model` 整体失败 → `main()` 的 `except`（`:831-833`）把它记成 `{"model": model, "modes": {}, "errors": [...]}` → **43 条结果全丢**；随后 `:858` 的打印又在 U+2212 上崩 → 退出码 1。
2. 带 `--quiet`：跳过 ✓ 打印，但最终 `print(render_markdown(...))` 仍崩（U+2212），退出码 1。
3. ablation：`run_variant` 的 `ev.run_model(progress=True)` 在第一个 ✓ 抛异常 → `main()` 的 `except`（`:344-346`）设 `variants[name]=None` → 整模型所有切法为空（配合 R3-EXP-03，报告里无任何痕迹）。

触发条件：`python src/experience_eval.py ... | tee out.txt`、`... > out.txt`、`subprocess.run(..., capture_output=True)`、CI / 任何未设 `PYTHONIOENCODING` 的自动化；交互式 UTF-8 终端不触发。

### 影响

重定向/自动化场景下评测完全不可用：一次 `✓` 打印的异常就使整个模型的结果被当成「整体失败」丢弃（不是只丢一行），最终进程退出码 1；ablation 则静默全空。报告 json/md 虽然落盘（`:855-856` 在 print 之前），但内容是空表/错误结论。

### 最小修法

- 在 `experience_eval.py` 顶部（import 后）加仓库里其他脚本已经在用的：
  ```python
  if hasattr(sys.stdout, "reconfigure"):
      sys.stdout.reconfigure(encoding="utf-8", errors="replace")
  ```
  或把进度符号换成 ASCII `OK/FAIL`，并把报告里的 U+2212 换成 `-`（U+2713/U+2212 都无法用 gbk 编码）。
- `experience_ablation.py` 同样处理（它 import ev，修 ev 后也可）。
- 回归：用 `subprocess` 以 pipe 跑 `--limit 1 --quiet`，断言 returncode 0、md 有结果行；再跑非 quiet，断言不会出现「整体失败」。

---

## R3-EXP-03 · P2 · BUG — 整模型 / 整切法失败被 Markdown 报告静默丢掉，还写「失败调用：无」

### 位置与证据

- `src/experience_eval.py:831-833`：`main()` 捕获 `run_model` 的整体异常后
  ```python
  results.append({"model": model, "modes": {}, "errors": [{"error": str(err)}]})
  ```
- `:351` 的 `- 模型：` 列表会包含它，但 `:503-519` 的「失败调用」段只遍历 `block["errors"]`；**顶层 `result["errors"]` 全文件只在 `:328` 写入、从未渲染**（已 grep：`["errors"]` 只在 328/509/514/768 出现）。
- `src/experience_ablation.py:344-346`：`except` 后 `entry["variants"][name] = None`；`:197-206`（指标对比）、`:217-222`（相对 full）、`:239-243`（误报分布）对 None `continue`；`render_report` 没有任何失败段。

### 复现（F3 / F3b，已实跑）

```
[F3] BrokenModel listed in models line: True | error text present: False
[F3] 失败调用 section starts: ['无']
[F3b] metric row for no_misclass present: False | failure marker present: False
```

F3：`results=[{"model":"BrokenModel","modes":{},"errors":[{"error":"boom: missing api key"}]}, {"model":"GoodModel", 正常两 mode}]` 调 `ev.render_markdown` → 模型列表有 BrokenModel，但 `boom` 不出现，`## 失败调用` 段只有「无」。
F3b：`results=[{"model":"M","variants":{"full": block, "no_misclass": None}}]` 调 `ab.render_report` → 表格里没有 no_misclass 行，也没有任何失败说明。
真实路径：R3-EXP-02 的 GBK 场景、没配 API Key 时 `make_llm` 抛 `ValueError`（全部模型走 `:831-833`）、或 `run_model` 内任何未预料异常，都会走到这里。

### 影响

报告是交付物。7 个模型的运行里有一个整模型失败 → 模型列表列了 7 个、总表只有 6 行、「失败调用」写「无」，读者/下游无法知道谁没跑成、为什么；ablation 某切法失败同理（表少一行、无失败说明）。`main()` 仍 `return 0`，自动化看不出失败。这与单条调用失败（`block["errors"]` 会渲染）不同：整模型失败被静默吞掉。

### 最小修法

- `render_markdown` 增加「模型整体失败」段（或在总表后）遍历 `result.get("errors")` 打印 `model + error`；对 `not result["modes"]` 的 result 明确写「整体失败」。`result["errors"]` 里是 `{mode,id,error}` 或 `{error}`，直接输出即可。
- `experience_ablation.main` 不要存 `None`，改存 `{"error": str(err)}`；`render_report` 对带 error 的 variant 输出「失败：…」行或单独段。
- 回归：空 modes + 顶层 error 的 payload 必须让 markdown 含错误文本；ablation 的失败 variant 必须出现失败行。

---

## R3-EXP-04 · P3 · 统计口径 — 「平均耗时」只算成功行，超时失败被排除；全失败显示 0.0s

### 位置与证据

`src/experience_eval.py:319-321`：

```python
avg_seconds = round(
    sum(r["seconds"] for r in rows if r["ok"]) / max(1, sum(1 for r in rows if r["ok"])), 2
)
```

行里（`:293`）对失败调用也保存了 `seconds`；`call_model` 失败路径（`:174-176`）同样计时。

### 复现（F4，已实跑）

`ev.run_model` 的两条 records，`call_model` stub：第 1 条 `ok=True, seconds=1.0`，第 2 条 `ok=False, error="timeout", seconds=100.0`：

```
[F4] ok=1 failed=1 avg_seconds=1.0 mean_all=50.50
[F4] all-failed avg_seconds = 0.0
```

### 影响

报告总表「平均耗时」列系统性低估：超时/重试的失败调用恰恰是最慢的，被排除后失败越多看起来越快；全部失败时显示 `0.0s`，像瞬间完成。`--recompute` 也不重算该字段（保持旧值）。

### 最小修法

`avg_seconds` 对全部 rows 求均值（分母 `len(rows)`），或同时输出 `avg_seconds_ok` / `avg_seconds_all` 并在表头写清；全失败时显示 `null`/`—` 而非 0.0。回归：1 ok(1s)+1 failed(100s) → avg=50.5；全失败 → 非 0 或显式 null。

---

## R3-EXP-05 · P3 · 泄漏校验 — `check_no_leakage` 子串匹配会误报泄漏，挡住 build

### 位置与证据

`src/experience_dataset.py:780-786`：

```python
blob = json.dumps(experience, ensure_ascii=False)
leaked = sorted(sid for sid in test_ids if sid in blob)
```

### 复现（F5，已实跑）

```python
ds.check_no_leakage({"labels_index": [{"sample_id": "synth_confuse_04x"}]},
                    {"synth_confuse_04"})
# RuntimeError: 经验包泄漏了 1 个 test 样本：['synth_confuse_04']…
```

只是 dev id 以 test id 为前缀，没有任何 test 样本进入经验包。

### 触发与影响

- 新增 dev 样本 id 以某个 test id 为前缀（test 有 `synth_confuse_04`，dev 新增 `synth_confuse_040` / `synth_confuse_04x`），或 dev 的 evidence / notes / 规则文本里出现该子串（例如引用 sample id）。
- `build()`（`:806`）与 `record_correction()`（`:855`）都会抛错并中止；报错「经验包泄漏了 1 个 test 样本」把人指向数据划分，实际是检查器太粗。当前 41/43 数据没有子串碰撞（已扫 `test id 是否是任何其他 id 的子串` = 0），所以是代码路径缺陷。
- 这是 R2-EXP-03（子串匹配漏掉同图路径）的另一个方向（误报），不是同一条。

### 最小修法

不要对整段 JSON 做子串匹配。改为从结构化字段取 id 集合求交集（`labels_index[].sample_id`、`confusion_lessons[].sample_ids`、`hard_negatives[].sample_id`、`positive_anchors[].sample_ids`）；若仍要扫自由文本，用边界正则 `(?<![A-Za-z0-9_])re.escape(sid)(?![A-Za-z0-9_])`。回归：上面的 dev-only 例子不抛；真正含 `synth_confuse_04` 的仍抛。

---

## R3-EXP-06 · P3 · 输入校验 — `risk_type` 为空白时被当成功答案：不计失败/漏报，却被算成误报

### 位置与证据

- `src/experience_eval.py:169-173`：
  ```python
  if not isinstance(raw, dict) or not raw.get("risk_type"):
      return {"ok": False, "error": f"返回缺少 risk_type：{str(raw)[:160]}", ...}
  return {"ok": True, "answer": _normalize_answer(raw), ...}
  ```
- `_normalize_answer`（`:148-153`）在通过校验**之后**才 `str(value).strip()` → `risk_type="   "` 先被判 truthy，再被 strip 成 `""`。
- `score`（`:207`）`correct` 要求 ok；`:232` fpr 用 `pred != "normal"`（不看 ok）；`:237-238` `missed` 只在 `not ok or pred == "normal"` 时计。

### 复现（F6，已实跑）

Fake `analyze_image` 返回 `{"risk_type": "   ", "severity": "normal", ...}`：

```
[F6] call_model ok=True answer.risk_type=''
[F6] normal gold: failed=0 fpr=1.0 false_positive_ids=['r1']
[F6] risk gold: failed=0 miss_rate=0.0 per_class.recall=0.0
```

同一「空答案」只因为多了几个空格，行为就从 `""` 的 `ok=False`（进 failed/errors、风险样本算漏报）变成 `ok=True, pred=""`：不计失败、不计错误，风险样本不计漏报（miss_rate=0），normal 样本却被算成误报（fpr=1.0）。

### 影响

调用统计与指标自相矛盾：空白答案既不算失败也不进「失败调用」表，fpr 被抬高，风险样本的 miss_rate 反而为 0（与 per_class recall=0 打架）。与 R2-EXP-04 的 fpr 缺陷叠加。

### 最小修法

先 normalize 再校验：

```python
ans = _normalize_answer(raw) if isinstance(raw, dict) else {}
if not ans.get("risk_type"):
    return {"ok": False, "error": f"返回缺少 risk_type：{str(raw)[:160]}",
            "answer": {}, "seconds": elapsed}
```

回归：`risk_type="   "` 必须 `ok=False`；`score` 的 `failed=1`、风险样本 `miss_rate=1`、`false_positive_ids` 不含该行。

---

## R3-EXP-07 · P3 · 报告口径 — `--limit` 子集不写进 meta/报告：10 条冒烟写成「`eval_test.jsonl`（10 张）」

### 位置与证据

- `src/experience_eval.py:815-819`：`records = stratified_limit(records, args.limit)`；之后 `meta`（`:835-847`）只有 `eval_file`（写死 `"dataset/eval_test.jsonl"`，`:838`）和 `total_records = len(records)`（`:839`），没有 `limit` / `record_ids` / `full_eval`。
- `:348` 报告头：`` - 测试集：`dataset/eval_test.jsonl`（{meta['total_records']} 张，全部未进入经验包）``。

### 复现（F7，已实跑）

```
[F7] limit 10 returns 10 records; report header: - 测试集：`dataset/eval_test.jsonl`（10 张，全部未进入经验包）
[F7] mentions subset/limit: False
```

（`stratified_limit(load_eval_records(), 10)` 返回 10 条；用同口径 meta 调 `render_markdown`，全文无「子集」/「limit」。）

### 影响

10 条冒烟报告看起来像 `dataset/eval_test.jsonl` 只有 10 条（实际 43）；读者会把它当全量 test 结果引用；从 JSON 也无法恢复抽了哪 10 条。与 R2-EXP-08（ablation 的「与基线评测同一批」）同类但这是 eval 文件；W3-EXP-08 修掉写死数字后仍缺子集标记。

### 最小修法

`meta` 增 `limit`、`record_ids`、`full_eval = (len(records) == len(all_records))`；render 头部在子集时写「分层子集 N/43 张（--limit N），不与全量基线同批」。回归：`total_records=10` 的 payload 必须出现「子集」，且不能声称是完整 `eval_test.jsonl`。

---

## R2 修复核对（R2-EXP-01）

- diff：`experience_eval.py:575-581` 把 `if d_acc <= -2 * acc_step` 提前到收益分支之前，并把收益分支改成 `if d_acc >= 2 * acc_step or (d_acc >= 0 and d_f1 >= 0.02)`。
- 探针 F1：`_verdict(-2/43, +0.02, ci_lo=-0.10, ci_hi=-0.005)` → `❌ 变差（-2 张，统计显著）`（修复前是「✅ 小幅受益（+-2 张）」）；正控 `_verdict(+2/43, 0, ci_lo=.01, ci_hi=.10)` → `✅ 小幅受益（+2 张，统计显著）`。
- 回归测试：`tests/test_r2_src_p1_fixes.py::test_r2_exp_01_negative_accuracy_never_reported_as_benefit`、`test_r2_exp_01_f1_only_benefit_requires_nonnegative_accuracy` 均通过；70 passed。
- **未发现该修复的新回归。** 备注：`(d_acc >= 0 and d_f1 >= 0.02)` 分支在 `significant` 门槛（accuracy CI 或 McNemar）下几乎不可达（d_acc=0 时 CI 不可能显著、b=c 时 McNemar p=1），是无害的死分支。

## R2 遗留（未计新 ID；HEAD 仍在，供 lead 排期）

| R2 ID | 现状 |
|---|---|
| R2-EXP-02 | `build()` 的 `cases = _load_cases(root)` 未过滤 test（`:797`），`build_correction_records(cases)` 无条件写 `corrections.jsonl`（`:818`、`:863`）；空 original/correct 的 test case 仍可绕过。 |
| R2-EXP-03 | 划分只比 `sample_id`（`:799-803`），`check_no_leakage` 只扫 JSON 文本（`:780-786`）；同图不同 id 仍通过，`disjoint=True`。 |
| R2-EXP-04 | `score()` 的 `false_positives` 仍为 `normal_rows if pred != "normal"`（`:231-233`），失败 normal 仍计 FP；bootstrap `_metric_value` fpr（`:600-604`）与 ablation 的 `normal->""`（`:243-250`）同源未改。 |
| R2-EXP-08 | `experience_ablation.py:179` 仍写「（与基线评测同一批）」。 |
| R2-EXP-09 | `experience_dataset.py:512-532` 的 `measured_effect` 仍是写死常量（43 张 / 4 模型 / 旧结论）。 |

另：W3-EXP-08 残留 `experience_eval.py:430` 的「多对 2 张」字面量仍在（R2 旧项残留 #1，不另计）。

## 非编号观察（不计入条数）

1. **当前 dataset 产物比代码旧**：`dataset/corrections.jsonl` 55/55 条仍是旧字段（无 `image_available`、无 `input_path`，键只有 id/task/case_id/sample_id/system_prediction/human_correction/note/reviewer/created_at/strategy_version/kind），而 `build_correction_records`（`experience_dataset.py:648-659`）现已会输出这两个字段；manifest 的 built_at 仍为 2026-12-16 02:25:23。重新 `build()` 会改变该文件（并刷新 manifest）。这是产物未重建，不是这三文件的代码缺陷。
2. **eval 行里的 `sample_id` 不是原始 sample_id**：`_record()`（`experience_dataset.py:597-612`）没有写 `sample_id`，`experience_eval.py:289` 的 `record.get("sample_id") or record["id"]` 得到的是 `eval_test_zs_001`。当前仓库没有代码用它做 join，但下游若按 `sample_id` 对标签会错。
3. `build_eval_records` 的 docstring（`:630-631`）说返回 `(零样本版, 带经验版)`，实际返回 `(zero, test)`（原始 label dict 列表）；第二个返回值全仓库未用，纯文档不符。
4. `experience_ablation.render_report` 的 `key.split("->")`（`:246`）在模型返回含 `->` 的 `risk_type` 时会 ValueError（`_normalize_answer` 不限制取值）；属极端输入健壮性问题，未单列。

## 验收

- 覆盖：3/3 文件全读（2149/2149 行），行号均基于 HEAD `31b872a`；与 R2 基线 diff 只有 `_verdict` 的 4 行改动。
- 复现：F1–F8 已用探针实跑并保存 `.out.txt`（UTF-8）；R3-EXP-01/02/03/04/06/07 有实跑输出，R3-EXP-05 为函数级最小复现（直接调 `check_no_leakage`）。
- 回归：既有 5 个测试文件 70 passed；未改生产代码（目标 3 文件 `git status --short` 为空）。
- 待 lead：定级 R3-EXP-01/02/03（P2）并决定是否转修；P3 待排期。
