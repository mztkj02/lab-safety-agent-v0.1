# R8 独立复审 · B（continuous_learning / server 纠错记录 / focused_review finite 门 / feedback_tuning 文案）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `cffb946`
- 复审对象：`12819c5..cffb946` 的 R7 修复（R7-B-01/02/04 三条）
- 范围：`src/continuous_learning.py`、`app/server.py`（`/api/yolo/corrections`）、
  `src/focused_review.py`、`src/feedback_tuning_r891.py`，以及它们与 `ui/index.html`、
  `src/report_pdf_r875.py`、`src/events.py` 的接线
- 方式：逐 hunk 阅读 + 相关 pytest + 在 `%TEMP%` 写探针（未在仓库留下探针文件）。
  **只读生产代码**：未改 `src/`、`app/`、`ui/`、`tests/`，本轮只新增本报告。
- 先读：`reports/fusion/qa/reaudit7/R7_CLOSURE_r896.md`、`reaudit7_b.md`。

## 结论

**新增 2 条（P0 0 / P1 0 / P2 1 / P3 1）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R8-B-01** | **P2** | BUG / 新加 finite 门抛异常 | `src/focused_review.py:238-242`（消费 `:309`） | `math.isfinite(float(confidence))` 对 JSON 大整数（如 `10**309`）抛 `OverflowError`，`review_image` / `pipeline` 都不捕 → 整个样本 `/api/analyze` 500 |
| **R8-B-02** | **P3** | 修复不闭合 / 旧报告入口回归 | `app/server.py:4960`、`ui/index.html:3936-3937,4159-4160`、`app/server.py:7453` | 旧报告经「我的分析记录」打开时 `state.report.report_id` 缺失；新写入的 `report_id` 过滤把本报告 pending 全滤掉；从该入口提交则落盘 `report_id=""` |

> R7-B-01 对**新报告**已闭合（`sample_id/report_id/frame` 落盘且正确，见下文已核项）；
> R7-B-02 的 NaN/Inf 已闭合，但同一条新加的 finite 行对超大整数**新引入**了崩溃（R8-B-01）。
> R7-B-04 文案已闭合。

---

## R8-B-01 · P2 · `math.isfinite(float(confidence))` 对 JSON 大整数抛 `OverflowError`，整条分析 500

**位置**：`src/focused_review.py:238-242`

```python
confidence = row.get("confidence")
if (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
        or not math.isfinite(float(confidence))
        or confidence < MIN_FACT_CONFIDENCE):
    continue  # R7-B-02：NaN/Inf 不能绕过置信度门
```

**触发条件**：focused 的 `focused_flammable_storage` 回答里某个 item 满足
`is_combustible=true`、`on_or_touching_equipment=true`、`evidence` 非空，且
`confidence` 是一个 ≥ `10**309` 的 JSON 整数字面量（310 位以上，如 `10**400`）。
`json.loads`（`src/llm.py` 的 `extract_json`）会把它原样解析成 Python `int`，不报错；
`isinstance(confidence, (int, float))` 为 True，随后 `float(10**400)` 抛
`OverflowError: int too large to convert to float`。该分支没有 `try`。

**复现（实测，`.venv\Scripts\python.exe`）**

```python
import sys; sys.path.insert(0, "src")
import focused_review as fr
ans = {"heating_equipment": True, "combustible_on_equipment": True,
       "items": [{"is_combustible": True, "on_or_touching_equipment": True,
                  "confidence": 10 ** 400, "evidence": "x"}]}
fr._flammable_storage_hit(ans)
# -> OverflowError: int too large to convert to float
```

经真实 JSON 解析路径同样成立：

```python
from llm import extract_json
txt = ('{"heating_equipment": true, "combustible_on_equipment": true, "items": [{"is_combustible": true, '
       '"on_or_touching_equipment": true, "confidence": ' + "9" * 400 + ', "evidence": "x"}]}')
ans = extract_json(txt)              # ans["items"][0]["confidence"] 是 400 位 int
fr._flammable_storage_hit(ans)       # -> OverflowError
```

用 fake LLM 走完整 `review_image` 也抛：

```python
# OpenAICompatibleVisionLLM.analyze_images 对 focused_flammable_storage 返回上面的 dict
fr.review_image(Path("unused.jpg"), [], [{"name": "加热板"}])
# -> OverflowError: int too large to convert to float
```

**为什么整条分析会挂**：`review_image` 只把 `llm.analyze_images(...)`（`:305-308`）包在
`try` 里；`if isinstance(storage, dict) and _flammable_storage_hit(storage)`（`:309`）在
`try` 之外。`src/pipeline.py:606` 的 `reviewed.extend(review_image(...))` 也没有 `try`；
`src/pipeline.py:214` 的 `_analyze_frame` 没有 `try`；最后 `app/server.py:4288-4295` 的
`except Exception` 把它变成 `500 {"error": {"code": "internal", "message": "分析失败：内部错误，已记入本地日志"}}`。
即：该样本的整份报告不落盘（此前的模型调用费用已花），而不是“跳过这个非法 confidence 项”。

**新旧对比（为什么是“新”）**：修复前该门是
`... or confidence < MIN_FACT_CONFIDENCE`，`10**400 < 0.7` 为 False → 通过门（既有
false-positive）。`cffb946` 新加 `math.isfinite(float(confidence))` 后，同一输入从
“误放行”变成“未捕获 OverflowError”。这不是 R2-AUX-04 / R3-FACT-02 / R3-FACT-08
（`storage_sidecar.py` / `facts_v2_guard.py` / `fact_candidate_gateway.py` 的既有记录，
不同文件/消费路径）；这里是 `focused_review._flammable_storage_hit` 的新行。

**已核不误伤**（实测）：`0.7`、`0.9`、`1`（int）通过；`NaN`、`±Inf` 现在被拒（R7-B-02
主诉求成立）；`np.float64(0.9)` 是 `float` 子类、通过；`np.float32` / `np.int64` 仍被
`isinstance(confidence, (int, float))` 拒——这一层在修复前就存在，**不算新缺陷**。

**最小修法**：把转换放进 `try`：

```python
try:
    finite = math.isfinite(float(confidence))
except (OverflowError, ValueError):
    finite = False
if (... or not finite or confidence < MIN_FACT_CONFIDENCE):
    continue
```

或先对 `int` 做有界判断（`abs(confidence) > 1e308` → skip）。回归测试：`10**309`、
`10**400`、`-10**400` 必须 `_flammable_storage_hit(...) is False` 且不抛；`0.7/0.9/1` 仍通过。

---

## R8-B-02 · P3 · 旧报告经「我的分析记录」打开时 `report_id` 缺失：本报告 pending 被新过滤全部滤掉，且该入口新提交落 `report_id=""`

**位置**

- `app/server.py:4960`：`report_id=str(data.get("report_id") or report.get("report_id") or "")`
  （旧报告 JSON 没有 `report_id` 字段时落 `""`）
- `ui/index.html:3936-3937`、`:4159-4160`（初始恢复、批准后重拉都按 report_id 严格过滤）
- `app/server.py:7453`（`/api/analysis_records/<id>` 原样返回 `report`）、
  `src/report_pdf_r875.py:1600`（`load_analysis_record` 返回原始 JSON，不补 `report_id`）
- 对照：`app/server.py:5425`（`/api/report`）、`:5443`（`/api/latest`）都会补
  `report_id_for_path(...)` 兜底；`src/events.py:33-43`

**源码证据**

UI 的 mine 过滤（R7-B-01 后真正开始生效）：

```js
const mine = (pending.corrections || []).filter(c => (!c.sample_id || c.sample_id === state.report.sample_id) &&
  (!c.report_id || c.report_id === (state.report.report_id || '')));
```

但同一份旧报告的两条打开路径给出的 `state.report.report_id` 不一样：

| 入口 | 服务端是否补 report_id | `state.report.report_id` |
|---|---|---|
| `/api/report/<sid>`（事件/最近） | 是（`:5425`） | `20261211_110058_348889_synth_ppe_missing_02` 等目录名/散列 |
| `/api/latest` | 是（`:5443`） | 同上 |
| `/api/analysis_records/<id>`（「我的分析记录」→ `openAnalysisRecord`，`ui/index.html:6394`） | **否**，`:7453` 返回 `loaded["report"]` 原始 JSON | **undefined** → `|| ''` 为 `''` |

实测（仓库里 10 份 `reports/sessions/**/*_report.json` 有 6 份没有 `report_id` 字段）：

```text
GET /api/analysis_records?limit=50  → id=20261211_110058_348889_synth_ppe_missing_02
GET /api/analysis_records/<id>      → report has report_id: False  (None)
```

**触发步骤（临时 project，真实 Flask test_client；实测输出见下）**

1. 取一份无 `report_id` 字段的旧报告（仓库真实存在：`20261211_110058_348889_synth_ppe_missing_02`）。
2. 临时 project 把旧报告放在 `reports/sessions/20261211_110058_348889_s2/s2_report.json`
   （无 `report_id` 字段）。走 `/api/report/s2` → `report_id = "20261211_110058_348889_s2"`
   （目录名兜底）。POST `/api/yolo/corrections` 带这个 `report_id` → 落盘 `report_id`
   正确为该字符串（新修复生效）。
3. 走「我的分析记录」：GET `/api/analysis_records/<id>` → `report` 无 `report_id`
   → `openAnalysisRecord` 后 `state.report.report_id` 为 undefined。
4. bbox 页 `loadBboxSource` 用 `state.report.report_id || ''` 过滤：
   `c.report_id === ''` 为 False → **第 2 步那条 pending 被滤掉**，`state.bboxPending=[]`，
   “还有 N 条待确认纠错”也不显示。用户看到的像是“没有待确认纠错”。
5. 从该入口再提交一条：`report_id: state.report.report_id || ''`（`ui/index.html:4102`）
   → 服务端 `data.get("report_id")` 为 `''`，`report.get("report_id")` 也为空
   → 落盘 `report_id=""`；UI 的 `!c.report_id` 宽松分支让它对**同 sample_id 的每一份报告**
   都算 `mine`（旧报告场景下 R7-B-01 的跨报告串单仍未闭合）。

实测输出（临时 project，一份旧报告 + 一份新报告）：

```text
A /api/report report_id = '20261211_110058_348889_s2'
A POST -> 200 '20261211_110058_348889_s2'
B detail report has report_id: False None
A-path view sees: ['corr_a15441e3fe30']
B-path view sees: []
B POST -> 200 ''
```

（`A-path view` / `B-path view` 是按 `ui/index.html:3936-3937` 的同一过滤式在 Python 里复算的
`mine` 列表。）

**影响**：旧报告（仓库 6/10 份没有 `report_id` 字段）从「我的分析记录」打开 bbox 页时，
之前从 `/api/report` 入口提交的 pending 纠错全部不可见（“下一条 pending”流程也断）；
从该入口提交的纠错 `report_id=""`，对同 sample 的其它报告仍然串单。不是数据丢失（记录仍在
`memory/yolo_corrections.json`），所以判 P3；但这是 `cffb946` 写入 report_id 后**新出现**的
可见性回归（修复前所有记录都没有 report_id，宽松过滤让两条路径都能看到）。

**最小修法**：在 `/api/analysis_records/<id>`（`app/server.py:7453`）对返回的 `report`
补上与 `/api/report` 相同的兜底：

```python
report = dict(loaded.get("report") or {})
if not report.get("report_id"):
    report["report_id"] = report_id_for_path(
        Path(loaded["record"]["report_path"]), sessions_dir, report)
```

同时 `app/server.py:4960` 在请求未带 `report_id` 时改用
`report_id_for_path(report_path, sessions_dir, report)`，而不是 `report.get("report_id")`。
补测试：旧报告经 analysis_records 打开后 `mine` 能看到 `/api/report` 入口创建的 pending。

---

## 已核、未见新缺陷 / 修复闭合项

### R7-B-01 字段落盘与序列化兼容（新报告）

- 新报告带 `report_id` 时：POST 后 `correction.sample_id/report_id/frame` 均正确
  （实测 `{'sample_id': 's1', 'report_id': '20261222_A_s1', 'frame': '', ...}`）；
  视频帧 `frame="frame_001.jpg"` 落盘且 `image_path` 指向 `frames/frame_001.jpg`。
- 旧记录（无新字段）`from_dict` → `sample_id/report_id/frame` 均为 `""`；
  `"sample_id": null` 也归一为 `""`；`approve` → `save` → 重读仍正常。
- `to_dict()` 现在 13 个键（新增 3 个），`asdict` 正常；`to_dict → from_dict` 相等。
- 新字段追加在 dataclass 末尾（`src/continuous_learning.py:59-62`），仓库内
  `CorrectionRecord(...)` 调用均为关键字参数；没有代码对 `CorrectionRecord` 排序、
  `astuple` 或断言精确键集（`tests/test_continuous_learning.py` 只断言单字段与长度）；
  既有测试全过。
- `record()` 新参数在末尾且带默认值，CLI `main.py:120` 的调用不受影响（旧 CLI 记录
  仍无 `sample_id/report_id` → UI 的宽松分支对它们照旧）。

### R7-B-02 finite 门（NaN/Inf 主诉求）

- `confidence=NaN` → `_flammable_storage_hit` False、`review_image` 返回 `[]`（实测）。
- `confidence=0.9` / `0.7` / `1` 通过；`confidence=0.69`、缺 confidence、空 evidence 拒绝。
- 只有 R8-B-01 的超大整数新回归。

### R7-B-04 文案（`src/feedback_tuning_r891.py:2450`）

- 全隔离输入（`tests/test_r4_fixes.py` 同款）：`status=all_quarantined`、`n_feedback=0`，
  warnings 只剩隔离提示，**不再**出现“当前 n=0 条样本全部来自 …”。
- 非隔离 auto-only 输入（`human_reviewed=0`）：`status=ok`、`n_feedback=1`，
  仍输出“当前 n=1 条样本全部来自 auto_case（自动回路案例）…”——未误删。
- 该 `elif` 只在 `feedback` 为空且 `_quarantined_samples` 非空时与旧版不同（第一分支已
  拦住 `not feedback and not _quarantined_samples`），不影响其它分支。

### 测试

```text
.venv\Scripts\python.exe -m pytest -q tests/test_continuous_learning.py \
  tests/test_continuous_learning_integration.py tests/test_focused_review.py \
  tests/test_feedback_tuning_r891.py tests/test_fix_feedback_r896.py tests/test_r4_fixes.py \
  tests/test_events.py -p no:cacheprovider
→ 153 passed in 2.96s

.venv\Scripts\python.exe -m pytest -q tests/test_server_api.py tests/test_gui.py \
  tests/test_p2_ui_r896.py tests/test_ui_logic_fixes_r896.py tests/test_fix_feedback_p2_r896.py \
  tests/test_fix_feedback_r896.py -p no:cacheprovider
→ 105 passed, 2 skipped in 13.01s

.venv\Scripts\python.exe -m pytest -q tests -p no:cacheprovider
→ 4397 passed, 2 skipped, 6 warnings in 240.16s（与 R7 结算一致）
```

备注：从仓库根直接 `pytest -q` 现在会在收集阶段被
`reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests/test_exports.py`
（`ultralytics.utils.checks` 无 `IS_PYTHON_3_13`，untracked vendored 包）打断，与本次 diff
无关；上面的全量是 `pytest -q tests`。另：`tests/test_focused_review.py` 在本轮开始前已有
未提交修改（R7 报告已注明的 storage 门断言），本轮未动。

### 备注（不计条）

- `f0567a2` 只改 4 个源文件，**没有为 R7-B-01/02/04 新增回归测试**；建议随上面两条
  最小修法补：`confidence=10**400/10**309` 不抛且拒绝、旧报告经 analysis_records
  打开后 pending 仍可见。
- 未重报（已记录未修 P3）：R7-B-03（storage fallback 固定 0.85）、R7-B-05、R7-B-06。
- 旧版（升级前已落盘、无 `sample_id/report_id`）的记录仍走 UI 的 `!c.sample_id` /
  `!c.report_id` 宽松分支，可跨报告显示——这是迁移期兼容取舍，不计新缺陷。
