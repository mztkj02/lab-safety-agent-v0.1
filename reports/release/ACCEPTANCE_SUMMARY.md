# 验收摘要（Release 视图）

- 日期：2026-12-18
- 范围：检测器、streaming 快链路、回归测试、EHS/normal 探针、blind_v1、策略批准状态
- 权威详细报告：`../team_chat/acceptance_status.md`

## 1. 总裁决

**整体安全验收未达标，NO-GO。**

已通过的只是明确划定的子目标；blind_v1 真实盲测 FAIL，当前策略未批准，冻结构建回归与传感器融合未完成。

## 2. 已通过子目标

### 2.1 ChemEq25 25 类检测器

| 指标 | 结果 |
|---|---:|
| 独立 test mAP@50 | **0.9859** |
| 独立 test mAP@50-95 | 0.6856 |
| Precision / Recall | **0.949 / 0.963** |
| 数据划分 | train 3,179 / val 893 / test 445 |
| 权重 | `models/chemeq25_yolo11n.pt` |

证据：`../chemeq25_v3/SUMMARY.md`、`../chemeq25_v3/manifest.json`。

边界：只证明 25 类化学器材检测，不证明 90 类总体检测、风险规则、VLM、事件链或误报控制达标。高 IoU 定位仍弱。

### 2.2 Streaming 快链路与 PPE 事件校验

| 指标 | 结果 |
|---|---:|
| 处理帧数 | 116 |
| Analysis FPS | **9.711** |
| p50 / p95 | 23.93 / **29.67 ms** |
| Drop rate | **3.3%** |
| event_count | **1**（`ppe_missing`） |
| benchmark 状态 | **PASS**，case 仍为 degraded |

证据：`../streaming/benchmark_real_yolo_realtime_fixed2/README.md`、`summary.json`。

边界：

- 单一 `video_ppe_persist` 案例。
- 使用 `yolo11n.pt` + benchmark GT PPE labels；YOLO 只提供 person boxes。
- 慢路径 VLM/OCR/化学相为 simulated sleeps。
- 传感器融合 unavailable；CUDA 不可用。
- 不是 ChemEq25 combined config，也不是完整真实风险链。

### 2.3 Combined expert 性能复测

| 设备 | 模式 | mean ms | FPS | p95 ms | ≥1 FPS |
|---|---|---:|---:|---:|---|
| CPU | base90 | 141.72 | 7.06 | 180.18 | PASS |
| CPU | chemeq25 | 27.45 | 36.44 | 36.90 | PASS |
| CPU | combined | **185.49** | **5.39** | 252.90 | PASS |
| CUDA | base90 | 14.41 | 69.42 | 33.93 | PASS |
| CUDA | chemeq25 | 12.37 | 80.88 | 34.42 | PASS |
| CUDA | combined | **25.16** | **39.75** | 55.75 | PASS |

- 75 张真实 EHS + normal，每模式 3 轮 warm 计时。
- CUDA combined 峰值显存 allocated 200.9 MiB / reserved 326.0 MiB。
- 缺 config、坏分支权重均回退为 `source=yolo`，输出与 base90 参考一致。
- 坏分支权重仍有每次调用重载 base90 expert 的已知开销。

证据：`../combined_expert_perf_retest/REPORT.md`、`benchmark_cpu_combined.json`、`benchmark_cuda_combined.json`、`fallback_*.json`。

边界：CPU/CUDA 使用不同虚拟环境与依赖版本，跨设备倍数不是严格同版本 A/B；该报告只测性能与回退，不以框数推断 precision/recall。

### 2.4 最新回归测试报告

- **813 passed / 2 xfailed**，原始日志已留档。
- 2 个 xfailed 是前任务 strict-xfail（`_error` 残留 / hard override 专家路径），不是本次新增失败。
- 该结果来自 dirty working tree，**不能替代 T11 冻结构建复跑**。

证据：`../chemeq25_risk_consumption/REPORT.md`、`pytest_full.txt`。

## 3. 未达标 / 未完成

### 3.1 blind_v1 真实盲测：FAIL

| 指标 | 结果 |
|---|---:|
| 风险样本 | 19 |
| TP / FP / FN | **11 / 5 / 8** |
| 样本漏报率 | **42.11%** |
| 条件召回 | **57.89%** |
| Macro P / R / F1 | **0.900 / 0.650 / 0.7333** |
| Micro P / R / F1 | 0.6875 / 0.5789 / 0.6286 |
| Macro F1 bootstrap 95% CI | 0.451–0.900 |
| 漏报率 CP 95% CI | 19.71%–67.38% |
| 召回 CP 95% CI | 32.62%–80.29% |
| 弃权率 | 26.32% |
| 平均耗时 | 63.37 s/样本 |

逐类：

| 风险类型 | TP / FP / FN | Recall | 支持数 |
|---|---:|---:|---:|
| `flammable_near_heat` | 4 / 1 / 1 | **0.8** | 5 |
| `reagent_management` | 7 / 0 / 7 | **0.5** | 14 |

证据：`../risk_parallel/real_ehs_blind_v1/metrics.json`、`metrics.md`、`comparison.md`。

**裁决：blind_v1 未达标。已冻结且只跑一次，禁止改标签、阈值、提示词或规则后重跑；失败分析只能用于 blind_v2 设计。**

### 3.2 Normal 探针：13.33% FPR

- 30 张既有 dev normal，4 张误报，FPR **13.33%**。
- 精确 95% CI **5.45%–29.83%**。
- 与 dev_v1 重叠，不是独立盲测负例；不能宣称真实场景 FPR 稳定或达标。

证据：`../risk_parallel/normal30_final2/metrics.json`。

### 3.3 EHS 清晰集：0 漏报只是小样本探针

- 19 张清晰集 TP/FP/FN = 19/7/0，条件召回 1.0。
- 0/19 漏报的单侧精确 95% 上界仍为 **14.59%**，不能证明漏报 ≤5%。
- 非盲测，经过 15→19 张迭代；授权与仲裁仍待确认。

证据：`../risk_parallel/real_ehs_clear_verified_final2/metrics.json`、`../risk_parallel/real_ehs_label_review_summary.md`。

### 3.4 工程与批准状态

- 传感器融合：unavailable。
- 当前策略：`pending_api_evaluation`，`approved=false`。
- ChemEq25 combined router：opt-in，未晋升默认。
- T10：EHS 授权与 27 条争议（8 high）待用户裁决。
- T11：冻结构建全量测试留档未完成。
- T19：blind_v2 双标/仲裁/冻结/盲测未完成。

## 4. 可发布表述 / 不可发布表述

可以说：

- “ChemEq25 25 类检测器子目标通过。”
- “Streaming benchmark harness 的速度与预期事件校验通过。”
- “最新回归报告为 813 passed / 2 xfailed，冻结构建复跑待完成。”
- “blind_v1 未达标，整体安全验收 NO-GO。”

不能说：

- “项目整体验收通过。”
- “真实场景漏报率 ≤5%。”
- “90 类总体检测 mAP@50 达标 95%。”
- “传感器融合已完成端到端验收。”
- “当前策略已最终批准。”


## A/B common dev benchmark (2026-12-18) — directional only

- Development sets (n=19 real EHS clear / n=30 normal), single run, already iterated; non-blind, no per-class CI or significance. Not proof that A is statistically superior.
- A: clear 19/19 analyzed, 0 misses, Macro F1 0.900; normal FPR 3/30=10.0%, alert 4/30=13.3%, abstain 8/30=26.7%.
- B v0.13 core: clear 18/19 valid (1 failed), 15 misses = 83.3% among valid (15-16/19 ≈84.2% if the failure is counted as no-finding), Macro F1 0.173; normal 27/30 valid (3 failed), FPR 1/27=3.7% among valid, no alert field — not apples-to-apples.
- A vs B had different image_format (base64 vs data_uri); uncontrolled confound. B's own 43-sample benchmark (F1 0.891) is another dataset and not comparable.
- Engineering decision: keep A default; B core frozen as ackup/teammate-v0.13-core, tag candidate-v0.13, snapshot candidates/v0.13/. This is not validation of optional RISK_FORECAST_ENABLED.
