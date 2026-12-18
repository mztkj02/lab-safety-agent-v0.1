# Combined expert (base90 + chemeq25) 工程审计报告

审计日期：2026-12-18　审计者：DS-B　范围：只读审计 + 报告/测试；**未改主代码、未改配置/权重**。

审计对象：`models/lab_items_yolo.expert_router_chemeq25.json` 及 `src/lab_yolo.py` 的专家分支实现。
证据文件：`benchmark.json`（75 张 smoke + 时延）、`per_image.csv`、`final_detections.jsonl`、
`weights_audit.json`、`fallback_smoke.json`、复现脚本 `benchmark_combined_expert.py`。

**一句话结论**：权重/names/加载通过，`LabYoloDetector.detect()` 能跑通 combined 配置；
同一 label 的重复框能正确抑制，但**不同 label 的重叠框不会抑制**；当前配置其实是
base90 全 90 类 + chemeq25 25 类的**并集 ensemble，不是互斥专家路由**。默认设置不会加载
这个新配置；回退可用，但发现两个可复现的工程 bug（错误状态残留、专家路径不走硬覆盖）。
CPU 连续单帧约 **154.9 ms 均值 / 149.5 ms 中位 → 6.46 FPS（均值口径）/ 6.69 FPS（中位口径）**。

---

## 1. 输入与方法

| 集合 | 输入文件 | 数量 | 用途/限制 |
|---|---|---:|---|
| 真实 EHS | `reports/real_ehs_curated/metadata.csv` + `data/real_ehs_curated/` | 45 | 全部真实 EHS 图；标签 `adjudication=source_label_pending_human_review` |
| normal | `reports/risk_parallel/normal30_secondopinion_labels.csv` | 30 | 全部 `risk_type=normal`，图在 `data/commons_lab_candidates/` |
| 小计 | 无重叠、无重复路径 | 75 | 只作 smoke/时延；**没有器材级 bbox GT，本文不报 precision/recall** |

- 用 `LabYoloDetector.detect()` 公共入口；显式设 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1` 和
  `SAFETY_LAB_YOLO_EXPERT_CONFIG=<绝对路径>/models/lab_items_yolo.expert_router_chemeq25.json`。
- `review_queue=False`、`overrides={}`；在内存里包了一层 `_postprocess`/`_queue_review`
  记录原始框与处置事件，**不改检测逻辑，不写队列文件**。
- 时延：CPU 单进程、batch=1、顺序；先跑 2 次 warm-up（不计入），再测 75 张；
  计时覆盖一次完整 `detect(path)`（读图 + 两分支推理 + 后处理），**不含首次懒加载**。
- **交叉校验**：把 45 张 EHS 按 `real_ehs_clear_verified_labels.csv` 的 19 张清晰子集筛选后，
  本报告实测：raw 87 → 阈值下 74 → 阈值后 final **13**（base90=5、chemeq25=8、有框 9/19、duplicate=0），
  与 DS-A `reports/chemeq25_router_audit/REPORT.md` 的 19 张统计完全一致。

---

## 2. 配置与权重加载 — 通过（有口径警示）

### 2.1 权重存在、可加载、names 对得上

| branch | 权重 | 字节 | sha256 | 类别 | 加载结果 |
|---|---|---:|---|---:|---|
| base90 | `models/lab_items_yolo.pt` | 219,953,263 | `6e192bcff74b2af00e0a448d66f451d5e8fb20f3fc5aef3eb5092af9f0687440` | 90 | YOLO，names 与 config `classes` **逐项同序一致** |
| chemeq25 | `models/chemeq25_yolo11n.pt` | 26,646,637 | `9b916806871c14415347b411f0821d18079f5c73b4a61ee0c2f978093a5abef8` | 25 | YOLO，names 与 config 25 类逐项同序一致 |

- 配置 sha256：`4873533a8a345c13cbab97c1cdc2425d8cc71a20b6c7c2fca590a9443fbd003c`；
  `schema_version=2`，两分支 `kind=yolo`、`resolution=640`、`augment` 缺省(false)。
- 实测 `_load_expert()` 返回两分支；`_detect_expert` 调用 `model.predict(..., conf=0.05,
  augment=False, imgsz=640, verbose=False)`，与代码一致。
- `chemeq25_yolo11n.pt` 与训练产物 `reports/chemeq25_v3/yolo11n_clean/weights/best.pt` **字节不同**
  （best 26,654,051B），但经 `torch.load` 比对：config 权重的 `model.state_dict()` 与 best 的
  `ema.state_dict()` **499 个张量全部相同、maxabs diff = 0.0**，同为 epoch 25 / best_fitness 0.67547。
  差异只是重存时把 25 个 names 规范化为运行时下划线小写名（如 `Beaker→beaker`、
  `Mechanical_Balance_Scale→mechanical_balance`、`Spirit_Lamp→alcohol_lamp`）。**权重来源无误**。

### 2.2 ⚠ 当前是并集 ensemble，不是互斥专家路由

- `base90.classes` 有 **90** 个，`chemeq25.classes` 25 个，**25/25 全部包含在 base90 中**（交集 25，
  base-only 65，chemeq-only 0）。代码 `_detect_expert` 对两分支都跑，然后把全部框交给同一
  `_postprocess`（同类 NMS）→ 实际行为是 union ensemble。
- `selection_metric` 写的是 "base90 for PPE/person plus ChemEq25 clean real equipment expert"，
  但 `base90.classes` 没有 `person`，且包含全部 25 个器具类；按字面像"互斥"，按配置不是。
  本报告不改配置；建议把描述改为 ensemble，或经评测后再做互斥裁剪（见 §6）。
- 新配置**默认不启用**：`SAFETY_LAB_YOLO_EXPERT_ROUTER` 未设时不会走专家；
  在不含 CUDA 的机器上只开 router 会选旧 `lab_items_yolo.expert_router_cpu.json`。
  必须同时设 `SAFETY_LAB_YOLO_EXPERT_CONFIG` 指向 chemeq25 配置才是本次 combined。

---

## 3. 阈值与重复框抑制（75 张实测）

### 3.1 阈值

- 实际阈值来自 `models/lab_items_yolo.thresholds.json`：`default=0.25`，**仅 20 个逐类覆盖**；
  两支共用同一张表。chemeq25 的 25 类中 **13 类有显式阈值**，**12 类回落 0.25**：
  `calorimeter, funnel, measuring_cylinder, mechanical_balance, nessler_reagent_bottle,
  mortar_pestle, precision_balance, reagent_bottle, round_bottom_flask, separatory_funnel,
  volumetric_flask, weighing_bottle`。
- `expert_router_chemeq25.json` 的 `default_conf: 0.25` **没有被 `_load_expert`/`_detect_expert` 读取**
  （代码中只读 `branches`；`self.conf` 来自阈值 JSON 的 `default`）。当前值恰好相同所以没暴露；
  改 config 的 `default_conf` 不会生效——这是死字段。
- 两分支都在 `conf=0.05` 地板预测，再在 `_postprocess` 里按**同一套**逐类阈值过滤、送复核事件。
  用 fake 分支单测验证了这个顺序与 fail 场景（见 `tests/test_combined_expert_audit.py`）。
- 75 张实测的框账（守恒：raw = below_threshold + duplicate_suppressed + generic_vessel_suppressed + final）：

| branch | raw (conf≥.05) | below_threshold | 阈值后 | duplicate_suppressed | generic_vessel_suppressed | final |
|---|---:|---:|---:|---:|---:|---:|
| base90 | 259 | 183 | 76 | 1 | 1 | 74 |
| chemeq25 | 209 | 160 | 49 | 5 | 0 | 44 |
| 合计 | 468 | 343 (73.3%) | 125 | 6 | 1 | 118 |

- 按集合分：EHS 45 张 raw 177→final 37（base 14 / chemeq 23）；normal30 30 张 raw 291→final 81
  （base 60 / chemeq 21）。全表有至少 1 个框的图 45/75；两分支都有框的图 17 张（EHS 6 + normal 11）。
- **注意**：阈值表是对 base90 标定的，直接共享给 chemeq25 不是经过验证的阈值；不要把
  "降阈值"当作 smoke 后的修复。DS-A 已指出 3 个被阈值截掉的 chemeq25 框都在 food 图上；
  阈值应在 chemeq25 自己的 val/test 或人工 bbox 真实集上按类重标。

### 3.2 同类跨分支重复框：抑制正常

- `_postprocess` 按**归一化后相同 label** + IoU ≥ `self.nms_iou`（默认 0.5，config 不控制它）做 NMS。
- 75 张最终结果中 **同 label 且 IoU≥0.5 的残留框对 = 0**（说明同类 NMS 达成不重复）。
- 共 **6 次 `duplicate_suppressed`，全部是跨分支同类**：5 次 chemeq25 被 base90 更高分框压掉，
  1 次 base90 被 chemeq25 压掉（`commons_075` 的 `test_tube`：base90 0.3489 < chemeq25 0.599）。
  例如 `commons_068` 的 beaker：chemeq25 0.7142 被 base90 0.854 抑制；
  `commons_066` 的 conical_flask：chemeq25 0.7444 被 base90 0.9188 抑制。
- 另有 1 次 `generic_vessel_suppressed`（泛类被更高分具体类压掉），最终结果无残留 generic vessel。

### 3.3 ⚠ 不同 label 的重叠框不会被抑制（实测残留 9 对）

NMS 是 class-aware，跨类/同分支多标签重叠不去重。对最终 118 个框按 IoU≥0.5、label 不同统计：
**9 对残留，其中跨分支分歧 3 对，同分支多标签 6 对**。跨分支的 3 对示例：

| 图 | 框 A | 框 B | IoU |
|---|---|---|---:|
| ehs_020 (EHS) | `reagent_bottle` 0.648 chemeq25 | `round_bottom_flask` 0.53 base90 | 0.6506 |
| commons_068 (normal) | `three_neck_flask` 0.887 base90 | `conical_flask` 0.828 chemeq25 | 0.8335 |
| commons_070 (normal) | `round_bottom_flask` 0.833 base90 | `round_bottom_flask_2_neck` 0.407 chemeq25 | 0.5691 |

这是当前设计的已知边界：若下游把每个框当作独立器物/证据，可能对同一物体看到冲突标签。
是否要加类别无关或 taxonomy 归并后的 NMS，需要产品/评测口径确认，不能只看这 75 张 smoke 决定。

---

## 4. 回退路径：功能可用，但发现 3 个工程问题

### 4.1 验证通过的行为

- 单测（fake 分支）：
  - 缺失 config 文件 → `_detect_expert` 抛错被 `detect` 捕获 → 回退 `self._load()` 单模型；
    返回 `source="yolo"` 的检测；`detector.error` 写入"专家路由失败，已回退单模型"。
  - 某分支推理异常 → 丢弃该次已得到的部分 expert 框，回退单模型；不会混出半套 expert 结果。
- 真实权重 smoke（`fallback_smoke.json`）：
  - `missing_config` 和 `bad_branch_weight`（chemeq 权重路径不存在）两种场景：
    对 `commons_005` 均回退成功，返回 6 个 `source=yolo` 框（5 dropper_bottle + 1 volumetric_flask，
    与单独 base90 结果一致），error 正确记录。EHS 001 两次均 0 框（fallback 基模型本身未报，
    不是异常）。
  - `bad_branch_weight` 第一次调用 2.51s、第二次仍 1.78s：因为 `_load_expert` 在 chemeq
    权重缺失时每次抛异常且 `_expert_models` 仍为 None → **每次 detect 都重试并重新加载 base90
    分支** 后才回退。缺失 config 的第二次是 157.9ms（快速失败后用已缓存的 main base）。
    回退可工作，但坏分支权重的重复加载开销很大，需在实现中做负缓存/标记。

### 4.2 两个 strict-xfail 的 bug（测试已文档化，未改主代码）

1. **`detector.error` 残留**：一次回退后 `_error` 被赋值，之后 expert 成功也从不清理；
   监控会一直显示"已回退单模型"。`tests/...::test_error_is_cleared_after_successful_expert_retry`
   `strict xfail`。
2. **专家成功路径不应用人工硬覆盖**：`apply_override` 只在非专家路径中调用；
   `_detect_expert` 直接把 YOLO label 放入结果（即使构造时传了 overrides）。
   即启用 combined 后，已批准的纠错硬覆盖失效。`test_hard_override_is_applied_on_expert_success_path`
   `strict xfail`。

### 4.3 额外发现：base90 权重被加载两次

`_detect_expert` 第一行 `class_names = self._load().names` 会加载主 `self._model`
（`models/lab_items_yolo.pt`），随后 `_load_expert()` 又为 `base90` 分支单独 `YOLO(...)`
同一个权重。benchmark 记录：`main_base_model_also_loaded=true`、
`base90_branch_is_same_object_as_main_model=false` → 本次进程实际同时有 **3 个 YOLO 实例**
（主 base90 + expert base90 + chemeq25），其中 210MB 的 base90 加载了两份内存。
`class_names` 仅 rfdetr 分支需要；YOLO-only 配置可以先不调用 `self._load()`，或复用同一模型。
另外每个实例 model 加载后都持有 219MB 的 base90 权重，会抬高峰值内存。这属于优化项，
不影响单帧正确性；但在 CPU/边缘机器上部署前应处理。

---

## 5. Smoke 与单帧时延/FPS

环境：Windows 11 / CPU only（CUDA false）/ Python 3.12 / torch 2.15.0+cpu / 24 个 torch 线程 /
24 逻辑核 / 16.5GB。按 §1 口径，75 张 warm 单帧实测：

### 5.1 总体

| n | mean | median | p95 | min | max | stdev | FPS (mean) | FPS (median) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 75 | **154.87 ms** | 149.53 ms | 212.35 ms | 113.24 ms | 247.76 ms | 27.68 ms | **6.46** | **6.69** |

- 75 张 warm 总耗时 11.615s；全部完成无 `detector.error`、无异常。
- 保守尾部：按 p95 212.35ms 估约 **4.71 FPS**（不是平均吞吐）。
- warm-up 2 次：**1609.17 ms**（首次含懒加载全部权重）、185.72 ms；首次加载不计入上表。
- **重复性警告**：同一脚本上一轮运行（系统有在跑其他任务时）为 mean 177.08ms→5.65 FPS、
  median160.18ms→6.24 FPS。共享机器的 CPU 竞争会让结果漂移约 15%；合理表述是
  "本机当前约 5.6–6.5 FPS，平均单帧约 155–177ms"，不要用小数位过度解读。

### 5.2 分集合

| 集合 | mean | median | p95 | FPS(mean) | 有最终框图数 | final base90 | final chemeq25 | 两分支都有框图数 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| real_ehs (45) | 154.19 ms | 150.37 ms | 195.54 ms | 6.49 | 23/45 | 14 | 23 | 6 |
| normal30 (30) | 155.89 ms | 146.53 ms | 231.51 ms | 6.42 | 22/30 | 60 | 21 | 11 |

> 有框图数/框数不是 accuracy：normal 图可以有器物框；EHS 中的框也不等于对应风险证据。
> 语义/taxonomy 消费缺口见 DS-A 的 `reports/chemeq25_router_audit/REPORT.md`（不在本次范围内重跑）。
> DS-A 的 19 张清晰子集统计可由本报告数据复现（见 §1 交叉校验）。

### 5.3 机器可读证据

- `benchmark.json`：时延分布、每集合统计、配置/权重哈希、阈值/事件/跨类重叠汇总。
- `per_image.csv`：每张的 latency、raw/final 分支数、below/duplicate/generic、重叠对。
- `final_detections.jsonl`：每张最终框（兼容 DS-A 的原始框数据）。
- `weights_audit.json`：权重哈希、names/类别覆盖、checkpoint 状态字典比对。
- `fallback_smoke.json`：缺 config / 坏分支权重真实回退结果与耗时。

---

## 6. 修复建议（按优先级；本次未改主代码）

1. **先定口径**：若接受并集，给 config `selection_metric`/字段/文档改名为 "union ensemble"，
   并对两分支做 per-class 评测；若真要"base90 只负责 PPE/person、chemeq25 独占器具"，
   要从 base90 的 `classes` 去掉 25 个重叠类。注意 DS-A 的 19 张诊断中 exclusive 会少 1 个框
   （ehs_028 base beaker 0.576），**不要未经评测直接切 exclusive**。
2. **阈值**：不要继承 base90 阈值后就降阈值。用 ChemEq25 自己 val/test 或人工 bbox 集标定
   chemeq25 的逐类阈值（当前 13/25 显式、12/25 默认 .25）；删掉/接线 config `default_conf`，
   避免以为改了有用。NMS 的 `nms_iou` 目前也不从 config 读取，建议明确写进配置或在文档标注。
3. **跨类重框**：若下游不能容忍同一物体出现冲突 label，考虑把 label 归一化到同一 taxonomy
   后再去重，或做类别无关 NMS 的实验；不要直接在 smoke 上拍阈值/规则。
4. **修 bug**：成功路径清空/重置 `_error`；在专家路径对最终 label 应用 `apply_override`；
   避免 YOLO-only 时重复加载 base90；对加载失败的专家分支做负缓存以免每次回退重加载。
5. **启用**：combined 不是默认；若决定上线，显式设两个 env（router=1 + 指定 config）或更新默认
   配置路径，并先过人工 GT 评测。
6. **Taxonomy 桥**（DS-A 负责）：当前 25 类的下游 taxonomy/规则消费不完整；修映射前，
   检测数不代表风险证据。两个审计互不替代：本报告证明"检测层工程能跑"，不是"接进规则有收益"。

---

## 7. 测试/复现

```powershell
# 1) 工程测试：6 passed, 2 xfailed（strict xfail 是已存在的两个 bug，不隐藏）
.\.venv\Scripts\python.exe -m pytest tests\test_combined_expert_audit.py -q -rxX

# 2) 75 张 smoke + 单帧时延（CPU，约 15–20s；先 warm-up 2 次，不计加载）
.\.venv\Scripts\python.exe -W ignore reports\combined_expert_audit\benchmark_combined_expert.py
```

`tests/test_combined_expert_audit.py` 覆盖：真实 config/权重加载与 names 一致；
跨分支同类 NMS 保留高分；不同 label 重叠不被 NMS 抑制（限制）；逐类阈值在合并后生效；
缺 config/分支异常回退单模型；以及两个 strict-xfail（错误残留、expert 路径不应用 overrides）。
未修改 `src/lab_yolo.py`、config、权重或任何主代码。
