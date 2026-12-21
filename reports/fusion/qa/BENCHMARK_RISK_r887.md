# BENCHMARK_RISK_r887 — 71 张风险判读基准并入项目

- 日期：2026-12-21
- 目标：把 r785 的 71 张「风险判读基准」做成自包含 `data/benchmark_risk_r785/`，并提供评分/运行器 + 测试 + UI「模型评测」接线约定。
- 结果：**建成**。数据包 75 文件 / **8,755,991 B（≈8.35 MiB）**，其中 71 张图 **8,601,581 B**；校验 **17/17 PASS**（`data/benchmark_risk_r785/_verify_r887.json`，`all_pass: true`）。
- 边界：**未 commit**；未改 `app/server.py`、`ui/index.html`、`src/model_benchmark_r878.py`、`app/scripts` 等他人文件。只写约定范围：`data/benchmark_risk_r785/`、`src/risk_benchmark_r887.py`、`tests/test_risk_benchmark_r887.py`、本报告。

---

## 1. 文件清单

| 路径 | 大小 | 说明 |
| --- | ---: | --- |
| `data/benchmark_risk_r785/images/*.jpg` | 8,601,581 B | 71 张；`shutil.copy2` 原字节复制，未重编码 |
| `data/benchmark_risk_r785/benchmark.json` | 89,351 B | 71 items + 统计 + 标签来源/口径/用途声明 |
| `data/benchmark_risk_r785/licenses.json` | 39,792 B | 逐图许可 + 分类汇总 + 15 条需回源清单 |
| `data/benchmark_risk_r785/README.md` | 13,085 B | 是什么/不是什么、结构、口径、用法、UI 选法、许可、限制 |
| `data/benchmark_risk_r785/_verify_r887.json` | 12,182 B | 17 项打包校验 + 文件大小清单 + 统计 |
| `src/risk_benchmark_r887.py` | 34,069 B | `score_risk` / `run_risk_benchmark` / `load_benchmark` / `describe_dataset` |
| `tests/test_risk_benchmark_r887.py` | 35,241 B | 21 个测试（打包、评分、r817 parity、fake 运行器） |
| `reports/fusion/qa/BENCHMARK_RISK_r887.md` | 本文件 | 本报告 |

`benchmark.json` 每个 item 含：`sample_id`、`image`（`data/benchmark_risk_r785/images/<sid>.jpg`，仓库根相对）、`gold_status`、`gold_risk_types`、`gold_types`、`gold_risk_types_raw`、`gold_basis`、`evidence`、`license`、`sha256`、`bytes`、`width`、`height`、`group`、`query`、`source_file`、`original_image`、`experiment_risk_level`、`ppe_waived`（20 条另有 `labware_label_policy_r781`）。
r785 原本 `gold_risk_types` 是分号串，这里**统一成去重 `list[str]`**；`gold_risk_types` 与 `gold_types` 两个字段并存且恒等（兼容两种叫法），原始串留在 `gold_risk_types_raw`。

## 2. 标签分布与来源

| gold_status | 张数 |
| --- | ---: |
| `yes` | 4 |
| `partial` | 27 |
| `no` | 40 |
| 阳性（yes+partial） | 31 |
| 阴性 | 40 |

| gold 类型 | support | yes | partial | 备注 |
| --- | ---: | ---: | ---: | --- |
| `reagent_management` | 18 | 2 | 16 | 主类 |
| `spill_or_obstruction` | 6 | 0 | 6 | |
| `packaging_damage` | 5 | 1 | 4 | 刚好 5 条支持 |
| `flammable_near_heat` | 3 | 1 | 2 | **<5，仅探索性** |
| `food_or_drink` | 0 | 0 | 0 | gap：只允许 abstain/人审 |
| `container_bulging` | 0 | 0 | 0 | gap：只允许 abstain/人审 |
| `ppe_missing` | 0 | 0 | 0 | 本基准 PPE 已豁免（`ppe_waived=True` 17 条），不评 |

- 支持数合计 **32** > 阳性 31：`commons_317` 是唯一多标签（`flammable_near_heat` + `reagent_management`）。
- **组成**：42 条 AI 3 模型共识（r769）+ 29 条用户逐条裁决（r773 5、r777 6、r781 8、r783 10）；r781 有 2 条 no 是按用户规则做的 labware 豁免重分类（`lead_policy_reclass_r781_labware_exempt_under_user_rule`）。
- **定性**：`human_double_annotated=false`、`acceptance_ready=false`。**不是 71 条独立人工双标，不是 gold 金标 / 不是验收依据**；仅用于模型评测与版本回归。r785 参与过 prompt 迭代 → 同集数字只算回溯诊断。holdout 血统，禁止训练/微调/阈值调参。

## 3. 打包校验（17/17 PASS）

`data/benchmark_risk_r785/_verify_r887.json`：`all_pass: true`，17 项全 PASS。

| 组 | 检查 | 结果 |
| --- | --- | --- |
| 数量/结构 | source manifest n=71；items 71 且唯一；images 恰好 71 个 jpg 无杂项；items 必需字段齐全 | PASS |
| 原字节 | 71/71 sha256 == r785 源图；71/71 sha256 == manifest 记录；71/71 bytes == manifest；图片总字节 8,601,581 == 源 | PASS |
| 可读/尺寸 | 71/71 PIL 可完整解码；71/71 实尺寸 == benchmark `width/height`；image 路径为 `data/benchmark_risk_r785/images/` 且存在 | PASS |
| 标签 | gold_status `{yes:4, partial:27, no:40}`；类型 `{reagent_management:18, spill_or_obstruction:6, packaging_damage:5, flammable_near_heat:3}`；`gold_types == gold_risk_types == 规范化(raw)`；阳性非空/阴性为空/无未知类型；evidence 与 gold_basis 全非空 | PASS |
| 统计 | positives 31 / negatives 40 / support 32 / 多标签 1（`commons_317`） | PASS |
| 许可 | `licenses.json` 覆盖 71；15 条待核实 == r831 清单；明确开放 56；`all_open=false` | PASS |
| 仓库 | `git check-ignore` 确认 `data/benchmark_risk_r785/` 未被忽略 | PASS |

抽样证据（risk_022）：

```
data/benchmark_risk_r785/images/risk_022.jpg              sha256 19d3ad49…9f8bab
data/real_ehs_independent_holdout_r785/images/risk_022.jpg  sha256 19d3ad49…9f8bab
```

## 4. 许可（`licenses.json`）

- 明确开放 **56**：CC 系 38、Public domain 12、CC0 3、Apache-2.0（数据集 README/仓库元数据级，非逐图声明，r831 列为明确开放）3。
- **仅推定/无明示 15**（`needs_verification`，与 r831 完全一致）：
  - EPA 10：`extkimi_001/009/010`、`epaextra_002/004/007/011`、`epa_chemicals_above_utensils`、`epa_mercury_jars_above_sink`、`epa_big_piney_mercury_spill`
  - CDC/ATSDR 3：`extkimi_003/004/005`
  - No restrictions 2：`commons_099`、`commons_100`
- 对外发布/验收前：需回源核实这 15 条，或换成明确开放图（r831 建议）；整组许可侧仍 **NO**。
- r785 manifest 没有 artist / page 字段，`licenses.json` 只记录 manifest 已有字段，不臆造作者/页面。

## 5. 评分与运行器（`src/risk_benchmark_r887.py`）

**`score_risk(gold_items, pred_items)`**：`gold_items` 接受 benchmark items / `{sid: item}` / 整个 benchmark 文档；`pred_items` 接受 list[dict] 或 `{sid: pred}`，每项至少 `sample_id` + `predicted_risk_types`（分号串或 list），可选 `auto_decision_allowed` / `prediction_status` / `abstain`。口径逐项对齐 `scripts/score_vlm_v31_risk_r817.py`（→ `evaluate_holdout_r777.score`）：

- gold 阳性 = `gold_status in {yes, partial}`；gold 类型 = `gold_risk_types`。
- **保守漏报**：阳性且（pred abstain 或 pred 类型与 gold 类型无交集）；`miss_rate_conservative = misses_conservative / positives_total`。
- **阴性自动 FP**：`gold_status == no` 且 pred 非 abstain 且 pred 类型非空；`fp_rate = auto_false_positive_samples / negatives_total`。
- abstain：`predicted_risk_types` 含 `ABSTAIN` / `prediction_status=="abstain"` / `abstain=true` / `auto_decision_allowed=false`（任一；与 r817 `load_predictions` 一致）。
- per-type：TP/FN/FP/TN + `recall_broad` / `precision_broad`；`support_total < 5` → `insufficient_support`；gap 类 `evaluated=false`。
- gap 违规：非 abstain 预测中出现 `food_or_drink` / `container_bulging` → `gap_type_auto_violations`，`gap_type_guard_ok=false`。
- 缺预测按 abstain 计；未知 sample_id 只报告；重复 sample_id / 非法 gold_status 报错。
- 返回 `overall`（保留 r817 全部键）+ `per_type` + 顶层扁平别名（`miss_rate`、`miss_rate_conservative`、`fp_rate`、`auto_false_positive_samples`、`negatives_total`、`per_type`、`n`…）。

**口径对账（真实 r817 预测 CSV）**——与 `evaluate_holdout_r777.score` 逐项一致（overall 既有键 / per_type / gap / support 全等）：

| 预测 CSV | 保守漏报 | 阴性自动 FP | gap 违规 | 备注 |
| --- | ---: | ---: | ---: | --- |
| `v31_predictions_r785.csv` | 4/31 = **12.90%** | 9/40 = **22.50%** | 0 | r817 基线 |
| `v32_predictions_r785.csv` | 4/31 = 12.90% | 12/40 = 30.00% | 0 | r823 |
| `v3_predictions_r785.csv` | 5/31 = 16.13% | 18/40 = 45.00% | 1 | r811 |

> 这些是 r785 回溯调试数字（r785 参与过 prompt 设计），**不是独立验收**，仅证明本包评分口径与 r817 一致。

**`run_risk_benchmark(llm_call, items=None, prompt=RISK_PROMPT, workers=1, *, model_name="", on_progress=None, keep_items=True)`**：

- `llm_call(image_path, prompt) -> {"text","usage","latency_s","error"}`（与 r878 相同约定，可直接复用 `model_benchmark_r878.build_llm_call`）；`image_path` 为解析后的绝对路径。
- 逐图解析 JSON（容错剥代码围栏），单张异常/非 JSON 不炸整轮 → 按 abstain 计，`items[].error/parse_error/raw_text` 留证。
- 返回 `miss_rate_conservative`、`miss_rate`、`fp_rate`、`auto_false_positive_samples`、`negatives_total`、`positives_total`、`per_type`、`gap_type_auto_violations`、`gap_type_guard_ok`、`support_warning`、`latency`（n/mean/p50/p95/min/max/total + all_requests）、`tokens`（prompt/completion/total/per_image/n_with_usage）、`parse`、`accuracy`、`n=71`、`items`；`dataset` = `describe_dataset()`。
- 默认 `RISK_PROMPT` 是自包含 benchmark mini 版（对齐 v3.1 core/gap 约定）；**要对齐 r817 的 v3.1 数字请显式传 v3.1 原文**（`reports/fusion/resident_optimizer/risk_recall/prompt_v31_blind_only_r816.md`，路径见 README 用法）。
- `workers` 只影响吞吐/延迟，不影响评分；`items=None` 自动加载全量 71 条。

## 6. 测试

```
.venv\Scripts\python.exe -m pytest tests\test_risk_benchmark_r887.py -q
# 21 passed
.venv\Scripts\python.exe -m pytest tests\test_model_benchmark_r878.py -q
# 39 passed in 0.63s（共享 llm_call 约定回归，未改 r878）
```

覆盖：打包结构/计数/字段；71/71 sha 与源字节一致 + PIL 尺寸；licenses 15 条 == r831 + 56 open；verify 17 项 + files 清单与磁盘一致；手算 miss/FP/per-type/gap/missing/unknown/abstain 各信号；输入 list/dict/文档形式与错误路径；**与 r817 三份真实预测 CSV 的 parity**；fake 完美/漏报+FP+gap/异常+非 JSON/gap-only auto=false/status=abstain/workers=4+进度+自定义 prompt/不改入参/keep_items=False。

## 7. 怎么在 UI「模型评测」里选 bbox 基准 / risk 基准

> 现状（r887 时点）：`ui/index.html` / `app/server.py` 里**尚无**「模型评测」入口及 `/api/benchmark/*`（grep 无命中）；lead 确认 UI 是下一波接线。本节是与 lead 约定的接法/文案，本节不宣称 UI 已上线。

**约定接口**：`GET /api/benchmark/datasets` → 两条（task 字段沿用 multi-model 的 `tasks:{recognition, risk}`）：

```json
[
  {"id": "bbox56", "name": "容器识别基准 · 56张/439框", "task": "recognition", "n": 56},
  {"id": "risk71", "name": "风险判读基准 · 71张", "task": "risk", "n": 71}
]
```

`risk71` 的 Python 侧常量现成：`risk_benchmark_r887.describe_dataset()` 返回 `{"id":"risk71","name":"风险判读基准 · 71张","task":"risk","n":71,"caveat":"…"}`。

| 想测什么 | 选哪个基准 | 调用的库 | 看的结果字段 | 必须带的文案 |
| --- | --- | --- | --- | --- |
| 找框 / 定位（容器） | **bbox56**「容器识别基准 · 56张/439框」 | `model_benchmark_r878.run_model_benchmark`（`load_bench` 已优先读 `data/benchmark56`） | AP50、每图框、延迟、token、并发建议（1FPS 需多少 workers） | AI 预标 + AI 审计，**非 gold、非人确认、非验收** |
| 判风险 / 漏报 | **risk71**「风险判读基准 · 71张」 | `risk_benchmark_r887.run_risk_benchmark`（`score_risk` 单独算分） | `miss_rate_conservative`、`auto_false_positive_samples / negatives_total`、`per_type`、`n=71`、`latency`、`tokens`、`gap_type_guard_ok` | **基准 = AI 共识（+ 部分用户裁决），非独立人工双标、非 gold 金标、非验收；holdout 禁止训练** |

- **选择逻辑**：评测模式/任务选 `recognition` → bbox56（框题，AP50 口径）；选 `risk` → risk71（判读题，漏报/FP 口径）。两者题集/任务不同，**不能拿 AP50 与 miss_rate 互比**，也不要混在同一个总分里。
- 两个基准共用同一 `llm_call(image_path, prompt)` 约定和同一 `build_llm_call`，UI 只需切换「题库 + 跑分函数 + 结果面板」；`latency` / `tokens` 返回形状对齐 r878。
- UI 接线 checklist（下一波）：① server 增加 `GET /api/benchmark/datasets`（两条）+ 风险评测跑分入口（调 `run_risk_benchmark`，预算提示 71 次调用）；② 评测面板加「基准」选择：容器识别基准 · 56张/439框 / 风险判读基准 · 71张；③ risk 结果面板展示上面的字段；④ 两个基准都显示 caveat「非 gold/非验收」；⑤ 不要把 risk 结果写进 bbox 的 AP50 面板，反之亦然。
- 当前状态备注：本包已把 risk 侧的数据、评分、runner、`describe_dataset()` 备好；server/UI 未改（按任务约束）。bbox 侧 `data/benchmark56` + r878 已在仓库中。

## 8. 限制与边界（必须随数字传播）

1. 标签 = 42 AI 共识 + 29 用户裁决（r781 另 2 条按用户规则重分类）；**不是全量独立人工双标，不是验收金标**；`acceptance_ready=false`。
2. r785 参与过 prompt 设计/诊断；同集结果只算回溯调试；独立验收需未触碰 fresh 集 + 预注册。
3. `flammable_near_heat` 支持 3（<5）→ per-type 仅探索；`food_or_drink` / `container_bulging` 支持 0（gap）→ 只允许 abstain/人审；`ppe_missing` 已豁免。
4. 类别不平衡（阴性 40 / 阳性 31）；1 条多标签；无 bbox 标注 → 不算 mAP；无 strict-positive-only 总指标（yes 仅 4，`overall.positives_yes` 单列）。
5. 许可 15 条待回源；对外发布/验收前需核实或换图；整组许可侧 NO。
6. 本包不构成验收；验收仍需独立未触碰测试 + 人工确认 GT + 预注册评分。

## 9. 来源与复现

| 角色 | 路径 |
| --- | --- |
| 标签/许可源 | `data/real_ehs_independent_holdout_r785/manifest.json`（sha256 `80d7139c8095741dbba01c42b0f4fd4f6c975a97615e619d244d952b26821afa`） |
| 图片源 | `data/real_ehs_independent_holdout_r785/images/*.jpg`（8,601,581 B） |
| 许可清理 | `reports/fusion/resident_optimizer/data_license/r785_license_cleanup_r831.md` |
| 打包+校验 | 一次性脚本 `%TEMP%\build_bench_risk_r887.py`（未入库；preserve README，可重跑重建 + 重写 `_verify_r887.json`） |

校验可随时重跑：`.venv\Scripts\python.exe -m pytest tests\test_risk_benchmark_r887.py -q`（含打包校验、与 r817 parity、fake runner）；或重跑临时 build 脚本刷新 `_verify_r887.json`。未 commit、未改 `.gitignore`（`git check-ignore` 确认新目录未被忽略，可直接 `git add data/benchmark_risk_r785 src/risk_benchmark_r887.py tests/test_risk_benchmark_r887.py reports/fusion/qa/BENCHMARK_RISK_r887.md`）。
