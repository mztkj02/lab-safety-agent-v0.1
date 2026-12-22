# R14 fresh-eyes 复审 · CORE/SRV/GUI 扫描（只读）

- 日期：2026-12-22
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- HEAD：`30ce780`（`git log --oneline -3`：`30ce780 test: make scripted-backend job runtime integration deterministic` / `5f842fb r13 fixes: negation idioms only when adjacent + post-negation cues, total-only benchmark cost range without measured claim` / `f7edaa4 r12 full pytest: 4397 passed / 2 skipped`）
- 范围：`src/model_roles.py`、`src/dispatcher_llm_r884.py`、`src/job_runtime_r882.py`、`src/events.py`、`src/model_benchmark_r878.py`、`src/experience_dataset.py`、`app/server.py` 相关路由、`ui/index.html` 竞态修复的周边；并读了 R13 最新改动（`src/feedback_tuning_r891.py`、`src/model_benchmark_r878.py`）的 diff。
- 方式：只读源码 + 新写/重跑独立探针（均在 `%TEMP%`，不入仓库）+ 定向 pytest 子集。**未改 src/app/ui/tests，未跑全量 pytest。**
- 去重：R9 遗留 4 条、R11/R12/R13 已记录项未重报。组内 `r14-eval` 已先报的 R14-EVAL-01..04 也不在本报告计数（本轮独立探针同样复现了其中的 negation 后置否定/习语_adjacent 和 total-only `cost_estimate.tokens.total_range=0`，按团队消息归 EVAL 通道，不重复记）。
- 结论：**本轮新发现 2 条，均 P3；P0/P1/P2 为 0。**

| ID | 级别 | 位置 | 一句话 |
|---|---|---|---|
| R14-CORE-01 | P3 | `ui/index.html:5507-5536`（配 `:5475-5487, 6556-6560`） | `savePreferences()` / `resetPreferences()` 在 POST 在途时用户新改的偏好，会被迟到的 save/reset 响应 `fillPreferences()` 静默覆盖并把 `prefsDirty` 清成 false |
| R14-CORE-02 | P3 | `src/experience_dataset.py:650-668`（`_resolve_case_image`） | R12 的失效绝对路径回退只认 `data/synth/<sample_id>`；`web_raw` 的 23 条纠错（10 个唯一文件）在仓库迁移后即使 `data/web_raw/<basename>` 就在仓库里也解析不到，`image_available=false` / `input_path=""` |

---

## R14-CORE-01 · P3 · 保存/重置的响应会覆盖 POST 在途期间的新输入（`prefsLoadSeq` 只保护了 GET）

### 位置与根因

- `ui/index.html:5507-5514` `savePreferences()`：`await r892Json('/api/preferences', 'POST', {patch: r892ReadPrefs()})` 成功后才 `prefsLoadSeq++`，随后无条件 `fillPreferences(data.prefs)`。
- `ui/index.html:5524-5536` `resetPreferences()` 同构：`await .../reset` 成功后才 `prefsLoadSeq++`，随后 `fillPreferences(data.prefs)`。
- `ui/index.html:5475-5477` `fillPreferences()` 第一行 `state.prefsDirty = false` 并回填所有控件。
- `ui/index.html:6556-6560` 这些控件的 `input/change` 只把 `state.prefsDirty=true`；保存按钮始终可用（`:1539`），POST 期间没有禁用或版本号。
- R11-GUI-02 的修复（`:5463-5467`）只让**在途 GET** 在 `seq !== prefsLoadSeq || state.prefsDirty` 时放弃回填。`savePreferences` 里的 `prefsLoadSeq++` 是在 `await` **之后**才执行，只能作废更早的 GET；若用户是在 POST 已发出、响应未回的窗口里改了控件，`fillPreferences` 仍会覆盖。

### 复现（真实无头 Edge，临时项目副本，只延迟 POST 1500ms）

`%TEMP%\r14scan_probe\cdp_save_race.mjs`，服务为现有临时夹具 `%TEMP%\r11gui\run_server.py`（`create_app(root=temp proj)`，UI 用当前仓库 `ui/index.html` 覆盖后启动 127.0.0.1:8857；不写仓库数据）。脚本仅把 `window.fetch` 的 `POST /api/preferences` 延迟 1.5s。

```text
before            {"debounce":"2","dirty":false}
afterEditDuringSave {"debounce":"7","dirty":true,"savePending":true}
afterSaveResponse {"debounce":"2","dirty":false,"pref":2}
serverAfter       2
```

即：点保存（提交的是 2）→ 150ms 后把「告警防抖帧数」改成 7 并触发 input（此时 dirty=true）→ 保存响应回来后又变回 2，dirty 还被清成 false，页面显示“已保存，下一轮生效”。同样路径适用于同表单的 `prefHumanReview`（人工复核开关）、`prefHighRiskImmediate`、`prefWorkers`、`prefMaxCost`、各 opt-in 等安全相关字段；`resetPreferences()` 在 POST 在途时也一样。

### 影响

用户在保存刚点下去后继续做的修改被静默丢弃，并且 `prefsDirty=false` 使界面显示为已保存/未修改；后续再点保存写回的是响应里的旧值。相比 R11-GUI-02（GET 在途改输入）是同一类状态竞态，但触发在 save/reset 的**响应**，R11 的 `prefsLoadSeq` 没有覆盖；不是原条重报。

### 修法建议

- 发送 POST **之前** `const seq = ++prefsLoadSeq`，并在 await 后仅当 `seq === prefsLoadSeq && !state.prefsDirty`（或保存期间无新编辑版本）才 `fillPreferences(data.prefs)`；reset 同。
- 或保存时记录 `const editedAt = state.prefsEditVersion`，响应回来若版本变了，只提示「已保存旧快照，你还有未保存的新修改」而不覆盖控件。
- 后端返回后保留服务端真实 `prefs` 供“重新载入”使用，但不要清掉用户的新输入。

---

## R14-CORE-02 · P3 · R12 回退只覆盖 synth；重定位后 `web_raw` 的 23 条纠错全部丢失（仓库内文件其实存在）

### 位置与根因

`src/experience_dataset.py:650-668`：

```python
def _resolve_case_image(input_path, sample_id):
    candidates = []
    if input_path:
        candidates.append(Path(input_path))
    sid = ...
    if sid:
        candidates.append(PROJECT_ROOT / "data" / "synth" / f"{sid}.jpg")
        candidates.append(PROJECT_ROOT / "data" / "synth" / f"{sid}.png")
    ...
    return ""
```

- `memory/cases.json` 的 55 条 input_path 仍是本机 `D:\XHHinfo\...` 绝对路径（R12 只把输出 `dataset/corrections.jsonl` 转成相对路径）。
- 重新生成时（`build()` / `record_correction()` 都调用 `build_correction_records(cases)`，`:854/:899`）若绝对路径失效，fallback 只按 `sample_id` 找 `data/synth/<sid>`。
- `web_raw` 的 `sample_id` 形如 `web_10187132`，实际文件是 `data/web_raw/10187132.jpg`（不是 synth 命名），没有对应回退分支。于是 23 条 `web_*` 纠错得到 `input_path=""`、`image_available=false`，尽管 `data/web_raw/10187132.jpg` 等 10 个唯一图片就在当前仓库。

### 复现（模拟仓库搬家/换机后旧绝对路径失效，只读）

`%TEMP%\r14scan_probe\probe_web_fallback.py`：读 `_load_cases(PROJECT_ROOT)`，把每个 `input_path` 的目录替换为 `Z:\gone\<basename>`（模拟旧机器绝对路径失效；`sample_id` 不动），再调真实的 `build_correction_records(renamed)`。

```text
cases 55
after relocation: total available 32 / 55
web unavailable 23 / 23 unique files 1
synth unavailable 0 / 32
 sample web_10187132 image_available False input_path ''
  repo data/web_raw 10187132.jpg True
 sample web_15831822 image_available False input_path ''
  repo data/web_raw 15831822.jpg True
web_raw files present in repo: 35
```

（`unique files 1` 是因为失败记录的 `input_path` 都成了 `''`；23 条对应 10 个不同原图，原路径可从上表/探针读出。`data/web_raw` 有 35 个 jpg。）

同一 `_resolve_case_image` 对相对 `input_path` 也直接用 `Path(input_path).is_file()`（按**当前 CWD** 而非 `PROJECT_ROOT`），对 `build(root=<非仓库根>)` 还固定使用模块级 `PROJECT_ROOT`；这两点与上面同属“只认仓库根和 synth”的路径解析缺口，建议一并处理。

### 影响

R12-EVAL-05 的「便携相对路径」只覆盖了已落盘的 `dataset/corrections.jsonl`；源码记录 `memory/cases.json` 仍是绝对路径。仓库迁移/另一台机器上重跑 `dataset --build` 或任何人工纠错后的 `record_correction()`，会把原先可用的 23 条 web_raw 纠错写成空图（`image_available=false`），训练/导出端会静默跳过。R12-EVAL-05 复核只断言了当机 55/55 available，没覆盖“旧绝对路径失效”的 web_raw 分支，属未闭合的兄弟路径，不是原条重报。

### 修法建议

- 失效绝对路径的回退同时尝试 `PROJECT_ROOT/data/web_raw/<原 basename>`（以及 `data/synth/<sid>.*`）；更通用：`PROJECT_ROOT/data/**/<basename>` 的确定性白名单目录或 `memory/cases` 里的相对化。
- 相对 `input_path` 先按 `PROJECT_ROOT` 解析，再考虑 CWD；把 `root` 传给 `_resolve_case_image/build_correction_records`，不要硬编码全局 `PROJECT_ROOT`。
- 测试：把 `input_path` 指向不存在的旧盘并保持 sample_id，断言 55/55 能从仓库 `data/` 找回（至少 synth 32 + web_raw 23）。

---

## 定向 pytest（只跑相关子集）

```text
.venv\Scripts\python.exe -m pytest -q tests -k "benchmark or feedback or injection or cost_estimate"
169 passed, 4230 deselected in 22.16s
```

未跑全量 pytest；本轮两条均非现有用例覆盖（且 R13/R12 修复未附对应新增测试）。第一次未限定 `tests` 目录的 `pytest -q -k ...` 被仓库内 `reports/fusion/resident_optimizer/...` 的收集错误中断（`ERROR .../test_exports.py`），随后只在 `tests` 下重跑，与代码无关。

## 探针清单（都在 `%TEMP%`，未入库）

| 文件 | 用途 |
|---|---|
| `%TEMP%\r14scan_probe\cdp_save_race.mjs` + `save_race.out.txt` | 无头 Edge：保存 POST 在途改偏好，响应回填覆盖；输出见 R14-CORE-01 |
| `%TEMP%\r14scan_probe\probe_web_fallback.py` + `web_fallback.out.txt` | 模拟旧绝对路径失效，验证 web_raw 无回退；输出见 R14-CORE-02 |
| `%TEMP%\r14scan_probe\probe_neg.py` / `probe_neg2.py` | 独立复现 R14-EVAL-01/02（仅作去重核对，未计新条） |
| `%TEMP%\r13eval_probe\probe_r13_eval_part3.py` | 重跑 R13-EVAL-02；看到 `cost tokens 0 [0,0] False`，即 R14-EVAL-04 已记的 `total_range` 归 0（未重报） |

## 新发现

**2 条（R14-CORE-01、R14-CORE-02，均 P3）。**
