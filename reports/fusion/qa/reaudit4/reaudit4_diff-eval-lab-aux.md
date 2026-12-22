# R4 独立复审 · diff 评估（eval / lab / aux 11 文件）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 分支 / HEAD：`1221night` / `1b18a50`（基线 `31b872a`，即 R3 修复前）
- 范围：`git diff 31b872a..HEAD -- src/calibration.py src/external_agreement.py src/model_benchmark_r878.py src/knowledge_base.py src/lab_items.py src/ppe_zoom.py src/risk_forecast.py src/storage_sidecar.py src/zone_registry.py src/runtime.py src/prompt_templates.py`（11 文件，+84 / −21）
- 方式：逐 hunk 读 + 读完整函数/调用方；重跑 R2/R3 探针与 pytest；另写只读探针（只写系统临时目录）。
- 只读声明：未改 `src/ app/ ui/ tests/`；仅新增本报告。测试/探针副作用（`knowledge/lab_kb.json` 重建 + `knowledge/lab_kb.sqlite`）已还原并删除，工作区对本轮范围保持干净。
- **结论：新增 5 条（P0 0 / P1 0 / P2 4 / P3 1）。**

## 1. 总表

| ID | 级别 | 位置 | 问题（一句话） |
|---|---|---|---|
| R4-EL-01 | P2 | `src/zone_registry.py:23-40,249` | 新增 `no/without` 否定在 16 字窗口内把「no issue on bench 1」「no abnormal in storage」等正常描述打成 unknown（R2-SRC-LAB-02 修复回归） |
| R4-EL-02 | P2 | `scripts/model_benchmark_r878.py:163-183`；`src/model_benchmark_r878.py:1145-1160` | pilot 实测 token 只到库返回值；CLI 确认门 `_pilot_full_estimate` 重算时丢掉实测值，仍按 1000 in / 500–1000 out 报钱（R2-SEVAL-04 未闭合） |
| R4-EL-03 | P2 | `src/external_agreement.py:423-445,517-522` | 非有限 κ/CI（1–4 个 complete-case，或所有模型全报 normal）仍 rc=0 写含 `NaN` 的 JSON；且新 `_finite_ci` 分支把「CI 不可用」输出成「两个边际区间**不重叠**」 |
| R4-EL-04 | P2 | `src/knowledge_base.py:255`（+`build` 162-165） | 新增的「sqlite 缺失就重建」无锁：仓库本就不跟踪 sqlite，8 线程同时首次 `ensure_built()` 有 7 线程 PermissionError / OperationalError |
| R4-EL-05 | P3 | `src/risk_forecast.py:528-546`（`os.replace` 在 540） | Windows 上 `os.replace` 目标被任何读者打开时抛 PermissionError；旧 `write_text` 同场景成功（原子保存修复引入的新失败路径） |

## 2. 详情与复现

### R4-EL-01 ｜ P2 ｜ `src/zone_registry.py` ｜ `no/without` 否定窗口误杀正常区域描述（回归）

**位置**：`src/zone_registry.py:23-26`（`_NEGATIVE_RE` 新增 `no|without`）、`:30`（`_NEGATION_WINDOW = 16`）、`:33-40`（`_negated_before`）、`:249`（别名命中前调用）。

**触发**：区域描述里，在区域词之前 16 个字符以内出现独立的英文 `no`/`without`（哪怕它否定的是别的词），该区域提及就被当作「被否定」→ 所有别名都不命中 → 返回 `('unknown', 0.0)`。这是本次 diff 新增 `no|without` 后才有的行为。

**复现**（仓库根目录，`.venv\Scripts\python.exe`）：

```python
import sys; sys.path.insert(0, "src")
from zone_registry import ZoneRegistry
reg = ZoneRegistry.load()
for s in ["no issue on bench 1", "no abnormal in storage",
          "no abnormal in fume cupboard", "no abnormal in restricted area"]:
    print(s, "->", reg.normalize_location(s))
```

**HEAD（1b18a50）实测**：

```
no issue on bench 1 -> ('unknown', 0.0)
no abnormal in storage -> ('unknown', 0.0)
no abnormal in fume cupboard -> ('unknown', 0.0)
no abnormal in restricted area -> ('unknown', 0.0)
```

**基线（31b872a）同一输入**（用 `git show 31b872a:src/zone_registry.py` 载入旧类 + 同一 `configs/zones.json`）：

```
no issue on bench 1 -> ('bench_1', 0.85)
no abnormal in storage -> ('storage', 0.85)
no abnormal in fume cupboard -> ('fume_hood', 0.85)
no abnormal in restricted area -> ('restricted_area', 0.85)
```

说明：`no abnormal in fume hood 1` 仍能返回 `fume_hood_1`，只是因为较短别名 `hood 1` 的 16 字窗口里已没有 `no`；没有短别名兜底的 zone（`fume cupboard` / `storage` / `restricted area` / `main aisle` / `ppe zone` / `bench 1` 等）全部被打成 unknown。

**影响**：`sensor_fusion.py:174,236` 与 `tracking.py:643` 都用 `normalize_location` 把传感器/跟踪区域归一化；这些句子现在丢失 zone（zone_confidence=0，zone=unknown），按 zone 聚合的传感器/告警归属、tracking 区域匹配失效。方向是保守（unknown），不是放行，但属于明确的功能回归。

**原因**：R2-SRC-LAB-02 的修法把 `no|without` 直接塞进「区域词前 16 字符」的 `_NEGATIVE_RE`，没有要求否定词紧邻/支配区域词；`no issue/abnormal ... in/on <zone>` 里 `no` 否定的是 issue/abnormal，不是 zone。原 R2 报告自己也提醒过「避免 no abnormal in fume hood 1 被整句误杀」。

**建议**：只把 `no/without` 当作否定当它直接位于区域提及之前（如 `no|without [a-z ]{0,8}?<alias>`），或仅匹配 `no/without <alias>` 的紧邻结构；跳过 `no issue/abnormal/problem` 等「no + 名词 + 介词」句式。补回归测试：上述 4 句返回具体 zone；同时保留 `unknown, fume hood 1`、`no fume hood 1`、`without fume hood 1` → unknown。

---

### R4-EL-02 ｜ P2 ｜ pilot 实测 token 在 CLI 确认门被丢掉（R2-SEVAL-04 未闭合）

**位置**：修复在 `src/model_benchmark_r878.py:1145-1160`（`run_with_pilot` 现在把实测 `in_tokens_per_image` / `out_tokens_range` / `tokens_measured=True` 传进 `pre_est`）。但实际用户看到的「pilot 后、跑全量前」确认门在 `scripts/model_benchmark_r878.py:163-183`：

```python
def _pilot_full_estimate(pre_est: dict) -> dict:
    ...
    return estimate_cost(
        n_images=n, model=model_name, workers=workers,
        target_fps=a.target_fps, safety=a.safety,
        avg_latency_s=float(rng[0]),
        usd_per_mtok_in=a.price_in, usd_per_mtok_out=a.price_out,
    )   # ← 没有传 pre_est 的 tokens / tokens_measured
```

`_confirm_pilot_full` 用 `calibrated = _pilot_full_estimate(pre_est) or est` 打印金额，因此**只用实测延迟，token 又退回 1000 in / (500,1000) out**。`run_with_pilot` 返回的 `pre_run_estimate` 是对的，但确认门把它重新算掉了。

**复现**：临时脚本里把 `scripts/model_benchmark_r878.py` 当模块载入，monkeypatch `build_llm_call` 为返回 `usage={prompt_tokens:100, completion_tokens:20}, latency_s=0.01` 的 fake、`load_bench` 为 5 个假 item，stdin 给 `"n\n"`（停在 pilot），执行：

```python
import contextlib, io, json, sys, importlib.util
from pathlib import Path
ROOT = Path(".").resolve(); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"src"))
spec = importlib.util.spec_from_file_location("cli", ROOT/"scripts/model_benchmark_r878.py")
cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
import src.model_benchmark_r878 as mb

def fake_llm(image_path, prompt):
    return {"text": '{"boxes": []}', "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            "latency_s": 0.01, "error": None}
fake_llm.model = "deepseek/deepseek-v4.1-flash"
def fake_bench(n_images=56, root=ROOT, prefer_bench56=True):
    items = [{"sample_id": f"s{i}", "image": f"s{i}.jpg", "width": 100, "height": 100,
              "gt_container": []} for i in range(5)]
    return {"items": items, "source": "fake", "n_requested": 5, "n_loaded": 5,
            "n_total_available": 56, "is_subset": True, "subset_note": "fake"}
mb.load_bench = fake_bench; cli.load_bench = fake_bench; cli.build_llm_call = lambda **kw: fake_llm
sys.stdin = io.StringIO("n\n"); buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    cli.main(["--model", fake_llm.model, "--n", "5", "--workers", "2", "--pilot", "--yes"])
print([l for l in buf.getvalue().splitlines() if "输入 token" in l][-1])
print([l for l in buf.getvalue().splitlines() if "预计费用" in l][-1])
```

**实测输出**（同一进程里先看库返回值，再看 CLI 确认门）：

```
pre_run_estimate.tokens.in_per_image = 100
pre_run_estimate.cost.usd_mid = 0.00034  basis = in $0.2/Mtok, out $0.8/Mtok（按实测 token）
pilot cost usd_mid = 7e-05
CLI gate: 输入 token  : ≈5,000（1000 / 张）
CLI gate: 预计费用    : $0.0018 – $0.0027（约 $0.00225）  [经验单价 $0.00045/张 ±20%]
```

库函数 `run_with_pilot` 的 `pre_run_estimate` 已是实测（100/张，$0.00034/5 张），但确认门打印的是默认假设（1000/张，$0.00225/5 张，约 6.6 倍高估，且计费口径从 token 单价换成经验每图价）。`--max-cost-usd` 的拦截也基于这个被重算的 `calibrated`。

**影响**：R2-SEVAL-04 要解决的「花钱前确认门拿错的钱」在真实 CLI 路径上仍然存在（用户唯一能看到的 pilot 后确认金额）；反向（实测 token 更多时）会低估并可能放行超预算全量。

**建议**：`_pilot_full_estimate` 重算时把 `pre_est["tokens"]` 的 `in_per_image`、`out_per_image_range`、以及 `tokens_measured` 一并透传（或直接 `return pre_est`，仅在显式给了 `--price-in/--price-out` 时重算并保留 token 字段）。补一条**走 CLI `main` + `before_full`** 的回归测试（现有 `test_r2_eval_p2_fixes.py:38-44` 只 grep 源码字符串，没跑公式）。

---

### R4-EL-03 ｜ P2 ｜ `src/external_agreement.py` ｜ 非有限 κ/CI 仍写 NaN 报告，且新分支把不可用 CI 说成「不重叠」

**位置**：`src/external_agreement.py:517-522`（只守 `if not ids`）、`:423-425`（新 `_finite_ci`）、`:437-445`（`overlap` 为 False 时无条件写「两个边际区间**不重叠**」）；相关：`:283-289`（bootstrap 重采样 <5 → `(nan,nan)`）、`:528-537`（`fleiss_kappa` 在 `p_e>=1.0`（所有模型永远同一类，如全 normal）时返回 nan）。

**触发 A（小样本 complete-case）**：有 1–4 张图在全部模型×两种模式下都成功，`ids` 非空，`bootstrap_kappa_ci` 每个重采样 `len(ratings)<5` → 返回 `(nan,nan)`；`main` 不拦，`round(nan,4)` 是 nan。
**触发 B（无小样本、也非零样本）**：≥5 张 complete-case，但所有模型所有图都判同一个标签（典型：全 normal）→ `fleiss_kappa` 的 `p_e>=1.0` → 返回 nan → 同样写 NaN 报告。

**复现**：

```python
import contextlib, io, json, tempfile
from pathlib import Path
import sys; sys.path.insert(0, "src")
import external_agreement as ea
tmp = Path(tempfile.mkdtemp()); ea.REPORT_DIR = tmp
ea.load_external_records = lambda limit=0: [{"id": f"s{i}"} for i in range(4)]  # 改成 6 也复现
ea.ev.load_experience = lambda: {}
ea.run_mode = lambda model, records, mode, experience, concurrency=6, progress=True: {
    "preds": {r["id"]: "normal" for r in records}, "errors": {}}
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc = ea.main(["--models", "m1,m2", "--quiet"])
raw = next(tmp.glob("external_*.json")).read_text(encoding="utf-8")
md = next(tmp.glob("external_*.md")).read_text(encoding="utf-8")
print(rc, "NaN" in raw, "边际区间**不重叠**" in md)
```

**实测输出**：

```
rc=0  NaN token in json=True
strict JSON rejected: Out of range float values are not JSON compliant: nan
md says 不重叠=True
'- 零样本：κ = nan，95% CI [+nan, +nan]'
'- 带经验：κ = nan，95% CI [+nan, +nan]'
'两个边际区间**不重叠**；是否变化仍以配对差 Δκ 的 95% CI 为准。'
```

（4 个 id 与 6 个 id、全 normal 两种场景都实测得到上面的 rc=0 / NaN / 不重叠。直接 `render_report(payload)` 传 `kappa_lo=kappa_hi=nan` 也打印「不重叠」。）

**影响**：与 R2-SEVAL-05 同类的伪报告仍在：rc=0、JSON 含裸 `NaN`（RFC 8259 不允许，`json.dumps(..., allow_nan=False)` 抛 `ValueError`）、报告正文同时出现「95% CI [+nan, +nan]」「未提供可用的配对差 CI」和「两个边际区间**不重叠**」——最后一句是本次 `_finite_ci` 守卫新引入的错误断言（修前写「有重叠」也错，但至少不是「不重叠」这种更强的结论）。下游读者/脚本会拿到一份看起来正常、实则无意义的报告。

**原因**：R2-SEVAL-05 只补了 `ids == []` 守卫；非有限 κ（小 n、全同类退化）仍能走完 `main`。`render_report` 的守卫把 `overlap=False` 同时用于「确定不重叠」和「CI 不可用」。

**建议**：`summary` 算完后检查 `math.isfinite(kappa)` 与四个 CI 端点（以及 delta CI），任一非有限则打印原因 + `return 1`（或写 `status="degenerate_kappa"` 的显式错误对象、不调用 `render_report`）；`render_report` 中 `_finite_ci=False` 时输出「边际 CI 不可用，不能判断是否重叠」而不是落到 else 的「不重叠」；落盘用 `json.dumps(..., allow_nan=False)` 兜底。回归测试覆盖 `ids=0/4/6 + 全 normal`。

---

### R4-EL-04 ｜ P2 ｜ `src/knowledge_base.py` ｜ 新增 sqlite 缺失重建在并发首次使用时竞态（7/8–11/12 线程抛错）

**位置**：`src/knowledge_base.py:255`（本次新增的 `or not (self.root/"knowledge"/"lab_kb.sqlite").exists()`）；`build()` 的 `:162-165` 先 `db_path.unlink()` 再 `sqlite3.connect(db_path)` + `CREATE TABLE meta`（无 `IF NOT EXISTS`、无锁）。调用点：`toolkit.py:522-523`（每次 `search_kb` 工具调用）、`main.py:218-219`（`kb` 子命令）。

**触发**：仓库**不跟踪** `knowledge/lab_kb.sqlite`（`git ls-files knowledge/` 只有 taxonomy / lab_kb.json / vision_model.json / vision_predictions_test.json；当前工作区也没有 sqlite）。因此每个 fresh checkout / 部署的首次使用都走「sqlite 缺失 → build」新路径。此时若同一 root 上有两个并发 `ensure_built()`（例如 `SAFETY_PIPELINE_PROJECT_LIMIT=2`（server 支持的环境变量，默认 1）下两个并发分析都调用 `search_kb`；或 server 在跑 `search_kb` 的同时 CLI 执行 `python src/main.py kb`；或两个进程/worker），就撞竞态。

**复现**（最小）：把仓库 5 个来源文件复制到临时 root，`build(root)` 后删掉 `knowledge/lab_kb.sqlite`（即仓库状态：JSON 在、sqlite 不在），8 个线程 barrier 同时 `KnowledgeBase(root).ensure_built()`：

```python
import shutil, tempfile, threading, sys
from pathlib import Path
ROOT = Path(".").resolve(); sys.path.insert(0, str(ROOT/"src"))
from knowledge_base import KnowledgeBase, build
root = Path(tempfile.mkdtemp())
for rel in ("data/web_labels_dev.csv", "data/web_labels_test.csv", "memory/lab_inventory.json",
            "configs/reagent_compatibility.json", "rules/lab_safety_rules.json",
            "knowledge/vision_model.json"):
    dst = root/rel; dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy(ROOT/rel, dst)
build(root); (root/"knowledge/lab_kb.sqlite").unlink()
bar = threading.Barrier(8); errs=[]; ok=[0]
def work():
    try:
        bar.wait(); KnowledgeBase(root).ensure_built(); ok[0]+=1
    except Exception as e: errs.append(type(e).__name__)
ts=[threading.Thread(target=work) for _ in range(8)]
[t.start() for t in ts]; [t.join() for t in ts]
print(ok[0], len(errs), errs[:3])
```

**实测**（8 线程 × 6 轮，JSON 已存在、仅缺 sqlite）：

```
attempt 0 json_present=True ok 1 errors 7 ['PermissionError', 'PermissionError', 'OperationalError']
  ('PermissionError', "[WinError 32] 另一个程序正在使用此文件，进程无法访问。: ...knowledge\\lab_kb.sqlite")
  ('OperationalError', 'table meta already exists')
...（6/6 轮都是 1 ok / 7 errors；12 线程 × 5 轮为 1 ok / 11 errors）
```

（事后 JSON 仍可解析、sqlite `PRAGMA integrity_check=ok`，说明失败集中在并发调用者；但 `build()` 的 JSON 是 `write_text` 非原子，存在半写窗口。）

**影响**：新路径把「sqlite 缺失的旧残状态」变成「并发首次使用直接报错」：`toolkit._search_kb` 捕获后返回 `知识库查询失败：...`（工具失败），`main.py kb` 直接 traceback；8–12 个并发调用者里只有 1 个成功。修复前（只查 JSON）这些调用不会进 `build()`，也就不会报错（只是 sqlite 一直缺）。

**建议**：给 `ensure_built()` 的检查+重建加锁（模块级 `threading.Lock` + 跨进程文件锁，拿锁后二次检查 sqlite 是否已生成），`build()` 的 sqlite 先写临时文件再 `os.replace`、JSON 也原子写，`CREATE TABLE IF NOT EXISTS`/唯一约束让重复建库幂等。回归测试：barrier 并发 8 线程 `ensure_built()`，断言全部成功且只 build 一次。

---

### R4-EL-05 ｜ P3 ｜ `src/risk_forecast.py` ｜ Windows 下 `os.replace` 撞上并发读者 → `save()` 抛 PermissionError（回归）

**位置**：`src/risk_forecast.py:528-546`（`save()` 改为 `mkstemp` → 写 → `fsync` → `_os.replace(tmp, path)`，`:540`）。在线读者：`pipeline.py:353-357`（`RISK_FORECAST_ENABLED` 时每个报告都 `RiskForecaster.load(forecast_path)` → `Path(path).read_text()`）。

**触发**：Windows 上目标 `models/risk_forecast.json` 被任何句柄以普通 `open()` 打开时，`os.replace` 抛 `PermissionError [WinError 5]`（目标没有 FILE_SHARE_DELETE）。旧实现 `path.write_text(...)` 同场景可以成功（只是可能被读到半写内容）。只要训练脚本 `risk_forecast.py train` 的 `save()` 与在线分析/其他读者的 `read_text()` 时间重叠，保存就会失败。

**复现**：

```python
import sys, tempfile; from pathlib import Path
sys.path.insert(0, "src"); from risk_forecast import RiskForecaster
p = Path(tempfile.mkdtemp()) / "risk_forecast.json"
f = RiskForecaster(); f.save(p)
with open(p, "r", encoding="utf-8") as fh:
    fh.read()
    f.save(p)          # HEAD: PermissionError；基线 31b872a: OK
```

**实测**：

```
new save initial: OK
new save with open reader: RAISED PermissionError [WinError 5] 拒绝访问。: '...risk_forecast.json.xxx.tmp' -> '...risk_forecast.json'
old save with open reader: OK          # 同进程加载 31b872a 的旧 save 对比
```

**影响**：新引入的失败路径（临时文件清理逻辑正常、目标保持旧内容、不会写坏文件）；但「重训时在线仍在读」这个本来想解决的并发场景，现在保存方会直接抛错，重训结果落不了盘。触发窗口小（`read_text` 的打开时长），需要与在线分析重叠。

**建议**：Windows 上对 `os.replace` 的 `PermissionError` 做有界重试（如 5–10 次、20–50ms 退避）；或让读者用允许 delete-share 的方式打开（ctypes `CreateFileW(FILE_SHARE_DELETE)` 的包装）；至少不要因一次瞬时占用就失败。补 Windows 并发读写测试（打开目标后再 `save()`）。

---

## 3. R3 / R2 修复闭合核验（逐项）

| # | 修复（diff） | 核验方式 | 结论 |
|---|---|---|---|
| 1 | `calibration._sample_confidence` 空报告 → 0.0（`calibration.py:244-245`） | 重跑 `repro_r2eval_findings.py` SEVAL-01；ECE/Brier 三组夹具 | **闭合**：3 张干净 normal 报告 conf=[0,0,0] ECE=0 Brier=0；1 漏报+1 确认 ECE=0.55 Brier=0.505（漏报被正确计错）。`_sample_confidence` 仅 `evaluate_calibration` 调用 |
| 2 | `calibration.RISK_TYPES` +2 类（`:29-38`） | SEVAL-02 fixture → `compare_runs`；`tests/test_r2_eval_p2_fixes.py` | **闭合**：`per_type` 7 键（含 packaging_damage / container_bulging），mcnemar/bootstrap 正常；除 tests 外无 `calibration.RISK_TYPES` 消费方；541 条定向 pytest 全过 |
| 3 | `load_bench` 顶层 list（`model_benchmark_r878.py:684-687`） | SEVAL-03 + 非 Mapping 行跳过检查 | **闭合**：顶层 list 载入 1 条；非 Mapping 条目 continue；Mapping 缺 items 仍 `[]` → RuntimeError（与原契约一致） |
| 4 | `run_with_pilot` 的 `pre_run_estimate` 用实测 token（`:1145-1160`） | SEVAL-04 + CLI 端到端探针 | **库函数闭合**（in_per_image=100、usd_mid=0.00034、basis 按实测 token）；**CLI 确认门未闭合 → R4-EL-02** |
| 5 | `external_agreement` 无 complete-case 守卫（`:517-522`）+ `_finite_ci` | SEVAL-05（ids=[]）+ ids=4/6 全 normal | `ids==[]` **闭合**（rc=1，不再写报告；旧探针因此在 line 114 `glob(...)[0]` IndexError，属探针需更新）；**非有限 κ/CI 仍未闭合且新措辞错误 → R4-EL-03** |
| 6 | `zone_registry` 英文 unknown 标点边界 + no/without（`:23-44`） | 旧/新模块同 config 对拍 | 原 finding 的 `unknown, fume hood 1` / `unknown; bench 2` / `no fume hood 1` / `without fume hood 1` → unknown **闭合**；**no/without 窗口过宽 → R4-EL-01** |
| 7 | `lab_items` alias 精确相等（`lab_items.py:119-121`） | `_alias_hit` 自匹配 / 过匹配枚举；`repro_r2_src_lab.py` 第 3 段 | **闭合**：`无水乙醇`/`乙醇溶液`/`稀盐酸`/`乙腈溶液` 自匹配 True，OCR 自定义「乙腈溶液」命中 inv_acn_sol。未发现过匹配（`无水乙醇胺` 仍不命中 `乙醇`）。残留：`无水乙醇溶液` 对 alias `无水乙醇` 仍 False（基线同 False，**不计新增**） |
| 8 | `ppe_zoom` 零/负高宽（`ppe_zoom.py:142-143,149`） | `repro_r2_src_lab.py` 第 4 段；`test_ppe_zoom.py` | **闭合**：`status=no_people, people=1, any_without_goggles=False`，不再 ValueError；`crop.height<1` 兜住取整后 0 高 |
| 9 | `knowledge_base.ensure_built` 查 sqlite（`:255`） | 单线程重建 + 并发探针 | 单线程 **闭合**（JSON 在、sqlite 缺 → 重建成功，`repro_r2_src_lab.py` 第 7 段 sqlite False→True）；每次调用只多一次 `exists()`，build 后 sqlite 在 → **无每次重建/循环**；**并发重建竞态 → R4-EL-04** |
| 10 | `risk_forecast.from_dict` feature_names 强制一致（`:490-492`） | 两个在库模型文件 `RiskForecaster.load`；reversed/short 探针 | **闭合**：`models/risk_forecast.json` 与 `dist/lab-safety-agent-clean/models/risk_forecast.json` 均 52 特征、与 `FEATURE_NAMES` 逐项相等、load OK（5 模型）；reversed/short 按预期 `ValueError("feature_names/weights must match...")`；无旧模型文件被误伤（git 历史里 model 文件只提交过一次） |
| 11 | `risk_forecast.save` 原子写（`:528-546`） | 正常 save + Windows 并发读者 | 正常路径 OK；**Windows 读者占用 → PermissionError → R4-EL-05** |
| 12 | `storage_sidecar` `_image_size` Sequence + confidence OverflowError（`:121-123,198-204`） | `repro_r2aux_sidecar_forecast.py`；`test_storage_sidecar.py` | **闭合**：`image_size=None` → SidecarError（原 TypeError 逃逸）；huge-int confidence → SidecarError；正常 tuple/list 不受影响（无 numpy/自定义序列调用方，检查了 `storage_additive_shadow.py` / `storage_precheck_pilot.py`） |
| 13 | `runtime` 每轮重算 digest（`runtime.py:317-320`） | 重跑 `repro_r3_src_reporting.py` RT-01；性能测量；自建等锁探针 | 原 RT-01 **闭合**：`t4_pipeline_model_at_creation="model-a"`（修前 model-b），creates=3/destroys=2；digest `119.9 µs/call`（n=300，文件+sha256），每轮 analyze 至少 2 次 ≈0.24ms，相对 LLM 秒级耗时可忽略 → **不计性能缺陷**。边界：等实例锁期间改配置且无新请求退役时，先前已排队的请求仍拿旧实例（需 project_limit>1；属「改配置前提交的请求」语义，**不计新增**，见 §5） |
| 14 | `prompt_templates` provider/model/notes 校验进 try（`:230-235`） | 重跑 `repro_r3_src_reporting.py` PT-01 | **闭合**：provider=int / model=dict / notes 换行 / notes 超长 → `load_store OK`，模板数 7→6，只跳过坏条目；其余条目可读；解析坏条目 → TemplateNotFoundError（预期） |

## 4. 探针与 pytest 重跑记录

| 命令 | 结果 |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q tests/test_r2_eval_p2_fixes.py tests/test_zone_registry.py tests/test_fix_p2_w3_misc_r896.py tests/test_fix_w3_misc_r896.py tests/test_fix_w3_lab_p0_r896.py tests/test_fix_w3_lab_r896.py tests/test_lab_items.py tests/test_lab_items_bbox_fail_closed.py tests/test_ppe_zoom.py tests/test_storage_sidecar.py tests/test_lab_memory.py tests/test_p2_audit_w3_lab_r896.py tests/test_iter_forecast_evolution.py tests/test_risk_forecast_integration.py tests/test_p2_audit_w3_shadow_r896.py tests/test_model_benchmark_r878.py tests/test_statistics.py tests/test_runtime.py tests/test_runtime_fix_r896.py tests/test_runtime_integration.py tests/test_runtime_p2_r896.py tests/test_prompt_presets_r868.py tests/test_llm_r896_fixes.py tests/test_p2_llm_r896.py tests/test_reagent_storage_rules.py` | **541 passed, 3 warnings**（19.75s） |
| `.venv\Scripts\python.exe reports\fusion\qa\reaudit2\probes\repro_r2eval_findings.py` | SEVAL-01/02/03/04 均显示已修（pre_est in_per_image=100、usd_mid=0.00034）；SEVAL-05 现 rc=1、不落盘（探针 line 114 因此 IndexError，属预期，探针需更新） |
| `.venv\Scripts\python.exe reports\fusion\qa\reaudit2\probes\repro_r2aux_sidecar_forecast.py` | `huge-int confidence: SidecarError (contract ok)`；`image_size=None -> SidecarError`；committed model `feature_names == FEATURE_NAMES: True len 52`；reversed/short → ValueError |
| `.venv\Scripts\python.exe reports\fusion\qa\reaudit2\probes\repro_r2aux_forecast_feature_order.py` / `repro_r2aux_forecast_shortnames.py` | 均按预期在 `from_dict` 抛 `ValueError("feature_names/weights must match ...")`（旧探针以「接受」为前提，故退出非 0） |
| `.venv\Scripts\python.exe reports\fusion\qa\reaudit2\probes\repro_r2_src_lab.py` | 1 chemical_phase / 2 zone intended 修复 / 3 alias 自匹配 True / 4 ppe_zoom 不崩 / 7 sqlite 重建 True；第 5/6/8 段仍是 R2 已报未修项（本轮 diff 外，不计） |
| `.venv\Scripts\python.exe reports\fusion\qa\reaudit3\probes\repro_r3_src_reporting.py` | PT-01 坏条目被跳过；RT-01 `t4_pipeline_model_at_creation="model-a"`（已修）；其余 RP/TOOL/MAIN 项与本轮 11 文件无关（main 的 GBK 报错为探针控制台环境问题） |
| 本轮自写探针（§2 各段复现代码，全部只写 `%TEMP%`） | A zone / B external / C CLI pilot / D forecast save / E digest 计时 / F 等实例锁边界 均复现；KB 竞态脚本 8 线程 ×6 轮与 12 线程 ×5 轮 |
| `.venv\Scripts\python.exe -m pytest -q tests`（全量） | **1 failed / 4393 passed / 2 skipped**（276.78s）；唯一失败 `test_job_runtime_r882.py::test_integration_r876_sample_frames_with_r880_dispatcher_adapter` 单独重跑通过，属既有并发 flake，与本轮 11 文件无关（详见文末） |

**备注**：R3 的 `a73d79d`（runtime / prompt_templates）提交没有新增任何测试文件；R2 的 lab/aux 修复也没有对应回归测试（`test_r2_eval_p2_fixes.py` 的 pilot 断言仅 grep 源码字符串）。这不作为缺陷条目，但意味着 §3 的闭合依赖探针而非 CI。

## 5. 已核验、但不计新增的边界（避免误报）

- **R3-REP-01 等实例锁边界**：`project_limit>1` 时，T2 在等 entry.lock 期间把配置从 model-a 改成 model-b，T1 正常结束且没有新请求触发退役 → T2 拿到 model-a 的旧实例（自建探针：`current settings model=model-b; T2 got {'model': 'model-a'}; created=['model-a']`）。这是**改配置前已提交**的请求沿用旧配置，且原 R3 复现的 4 线程 A→B→A 错配已由本次修复闭合（RT-01 已过），属语义有解释空间的边界，不计新增。
- **digest 性能**：`_llm_settings_digest` 119.9µs/次；普通 analyze 2 次（入口 + `_checkout` 首轮）=0.24ms，可忽略；`_checkout` 仅在 wait/重试循环时多算。不计缺陷。
- **feature_names 旧模型**：仓库与 dist 的 `risk_forecast.json` 均 52 特征、顺序与 `FEATURE_NAMES` 完全一致、load OK；git 历史中模型文件只提交过一次，无「旧顺序」文件可误伤。
- **lab_items alias 精确相等**：未找到过匹配样例；`无水乙醇`、`乙醇溶液`、`稀盐酸`、`乙腈溶液` 自匹配是本次要修的；`无水乙醇溶液` vs alias `无水乙醇` 仍 False，但基线同 False，属原 finding 未覆盖的残留，不计新增。
- **knowledge sqlite 检查的循环/性能**：单线程 build 后 sqlite 存在 → 后续 `ensure_built()` 只做 `exists()` + 原有 6 源 sha256（原有开销）；没有每次重建/死循环。并发竞态另列 R4-EL-04。
- **storage_sidecar Sequence**：`image_size` 的现有调用方（`storage_additive_shadow._image_context` → list；`storage_precheck_pilot` → tuple；tests → tuple）都是 Sequence；未发现被新拒绝的调用方。
- **calibration RISK_TYPES 对 compare_runs**：新增两键后 `mcnemar_test`/`paired_bootstrap` 对空正例列正常（全 0 列 → p=1）；现有断言只有 `"per_type" in metrics`，541 条定向测试通过；无其它生产代码消费 `calibration.RISK_TYPES`。
- **prompt_templates 容错**：`provider/model/notes` 非法的条目被跳过（7→6），`strict=True` 写路径仍会因 bad 条目拒绝写盘；未发现新崩溃。
- **旧 R2 未修项**：`repro_r2_src_lab.py` 第 5/6/8 段（focused_review storage fallback、external_labels 不进 meta.sources、YOLO 'reagent bottle' 带空格）在 HEAD 仍存在，但不在本轮 diff，未计入。

---

### 附：全量 pytest

`.venv\Scripts\python.exe -m pytest -q tests` → **1 failed, 4393 passed, 2 skipped, 6 warnings in 276.78s**。

唯一失败：`tests/test_job_runtime_r882.py::test_integration_r876_sample_frames_with_r880_dispatcher_adapter`
（`assert res["frames"][0]["status"] == "yes"` 实际 `'no'`）。单独重跑该测试 **1 passed in 6.57s**；同轮团队另一份全量是 4394 passed / 2 skipped。该测试用 4 worker 并发消费共享的 `_ScriptedBackend(script=[...])` 脚本队列，顺序不保证，属既有的顺序/并发 flake，与本轮 11 文件 diff 无关（不涉及这 11 个模块）。全量运行后 `knowledge/` 无残留改动、sqlite 仍不存在（工作区已核对）。

> 另：`pytest -q`（不带路径）会在 `reports/fusion/resident_optimizer/.../ul_lga_pkg/tests` 收集期报 1 个 collection error（外部 vendored 包，非 `tests/` 范围）；R3 closure 的 4394 口径是 `tests/`。
