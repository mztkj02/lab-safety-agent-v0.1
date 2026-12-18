# 最终验收状态报告

- 日期：2026-12-18
- 范围：ChemEq25 检测器、真实 EHS 清晰子集、blind_v1 盲测、30 张 normal、实时速度、回归测试、证据链与回滚状态
- 结论口径：**检测器子目标、快速链路速度与 streaming PPE 事件校验已达标；blind_v1 真实盲测 FAIL，端到端安全验收未达标，不得宣称整体通过。**

## 1. 总裁决

| 验收项 | 结果 | 状态 | 关键限制 |
|---|---:|---|---|
| ChemEq25 v3 独立 test mAP@50 | **0.9859** | **PASS（检测器子目标）** | 仅 25 类化学器材检测，不等同于 90 类总体检测或风险链 |
| ChemEq25 P / R | **0.949 / 0.963** | PASS（点估计） | 未报告置信区间 |
| ChemEq25 mAP@50-95 | 0.6856 | 信息项 | 高 IoU 定位仍明显弱于 mAP@50 |
| combined expert 微基准 | CPU 5.39 FPS / CUDA 39.75 FPS | **PASS（性能子目标）** | 75图×3轮；CPU/CUDA依赖版本不同；坏分支权重仍重复重载 base90 expert |
| 实时快速链路 + PPE 事件校验 | **116 帧 9.711 FPS**，p95 29.67 ms，drop 3.3%，event_count=1 | **PASS（benchmark harness）** | 使用 yolo11n + benchmark GT PPE labels；传感器仍 unavailable；待冻结构建复跑 |
| 19 张真实 EHS 清晰集条件漏报 | **0/19，Recall 1.0** | **小样本探针，不作验收** | 0 漏报的单侧 95% 上界仍为 **14.59%**；T01 复核有19张 label_support=yes，但授权/仲裁仍待确认；非盲测 |
| 30 张 normal 误报 | **4/30 = 13.33%** | **未达标/仅探针** | 精确 95% CI **5.45%–29.83%**；样本来自既有 dev normal |
| 回归测试 | **776 passed / 2 xfailed** | **最新报告通过，待冻结构建复跑留档** | DS-B 已留原始 pytest 日志；仍需冻结构建保存 commit/diff hash 并复跑 |
| 真实独立安全盲测 | blind_v1：19张，漏报 **42.1%**（8 FN） | **FAIL** | Macro P/R/F1=0.900/0.650/0.733；已冻结只跑一次，禁止调参；需 T18 blind_v2 |
| 策略批准 | `pending_api_evaluation`，`approved=false` | **未批准** | 不得宣称当前策略已最终批准 |

## 2. ChemEq25 检测器：子目标已达标

### 2.1 数据与模型

- ChemEq25 v5 因图片/标签名错配不可用，已否决。
- ChemEq25 v3 为真实化学器材数据；混合 bbox/polygon 标注统一转为 YOLO 检测框。
- SHA256 去重后：**train 3,179 / val 893 / test 445**，记录 **0 label errors**。
- 模型：YOLO11n，25 类，类别名映射到现有 runtime lab-item taxonomy。
- 权重：`models/chemeq25_yolo11n.pt`，SHA256 `9b916806871c14415347b411f0821d18079f5c73b4a61ee0c2f978093a5abef8`。

### 2.2 指标

| 指标 | 数值 |
|---|---:|
| val mAP@50 | 0.977 |
| independent test mAP@50 | **0.9859** |
| independent test mAP@50-95 | 0.6856 |
| independent test Precision | **0.949** |
| independent test Recall | **0.963** |

判定：ChemEq25 的 **25 类器材检测子目标**超过原 ≥90% 与 ≥95% mAP@50 要求。

弱类复现：`test_nodup`（445 张中排除 49 张 dHash≤5，剩 396 张 / 607 实例）复跑 mAP@50 **0.98624095**；严格 mAP50<0.95 仅 `conical_flask` 与 `test_tube_holder`（均 0.9384）。`test_nodup` 已用于弱类选择，不再作为独立确认集；worldv2-eval 建议先由盲测门控，复现后才补 40 张定向困难样本。blind_v1 未覆盖两类，T17 门控未满足，继续 blocked。

但必须区分：

- 项目原有 90 类干净专家路由独立 test 仍为 **mAP@50 0.7790**，且该 test 已消费、不得再用于选参。
- ChemEq25 不覆盖 person/PPE，也不能证明风险规则、VLM、事件链或误报控制达标。
- 因此不能把 0.9859 外推为“总体检测 95% 达标”或“系统安全验收达标”。

### 2.3 运行时接入状态

- 已生成 combined config：`models/lab_items_yolo.expert_router_chemeq25.json`，SHA256 `4873533a8a345c13cbab97c1cdc2425d8cc71a20b6c7c2fca590a9443fbd003c`。
- 该配置保留 base90 处理 person/PPE，并加入 ChemEq25 处理干净器材。
- **当前不是默认配置**：`src/lab_yolo.py` 默认仍指向 `lab_items_yolo.expert_router.json` / CPU 配置；需要显式设置 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1` 和 `SAFETY_LAB_YOLO_EXPERT_CONFIG=models/lab_items_yolo.expert_router_chemeq25.json`。
- 真实 EHS smoke 已看到两个分支均有检测；blind_v1 盲测 FAIL，combined config 未晋升默认，保持 opt-in。

### 2.4 Combined expert 性能与回退

`reports/combined_expert_perf_retest/REPORT.md`：

| 模式 | CPU FPS | CUDA FPS | ≥1 FPS |
|---|---:|---:|---|
| base90 | 7.06 | 69.42 | PASS |
| chemeq25 | 36.44 | 80.88 | PASS |
| combined | **5.39** | **39.75** | PASS |

- CUDA combined：25.16 ms/帧，p95 55.75 ms；PyTorch 峰值显存 **200.9 MiB allocated / 326.0 MiB reserved**。
- 回退：缺 config、坏分支权重均回退为 `source=yolo`，输出与 base90 参考一致。
- 残留风险：坏分支权重每次调用仍先重载 base90 expert 再失败，持续故障时延迟和内存峰值反复出现；combined 当前加载主 base90 + expert base90 + chemeq25 三个实例。
- 该基准只测工程性能与回退，不以框数推断 precision/recall。

## 3. 实时速度与 PPE 事件校验：最新 benchmark PASS

最新基准：`reports/streaming/benchmark_real_yolo_realtime_fixed2/README.md`

| 指标 | 数值 |
|---|---:|
| 视频/案例 | `video_ppe_persist`，单一案例 |
| 处理帧数 | 116 |
| Analysis FPS | **9.711** |
| p50 / p95 | 23.93 / **29.67 ms** |
| Drop rate | **3.3%**（4/120） |
| ≥1 FPS | **PASS** |
| 事件数 | **1**（`ppe_missing`） |
| 整体状态 | **README overall passed**；case 仍标记 degraded |

此前基准 `reports/streaming/benchmark_real_yolo_realtime/video_ppe_persist.json` 为 118 帧 9.889 FPS、event_count=0、整体 failed/degraded；fixed2 已修复 PPE 事件校验。

限制：

- fixed2 使用 `yolo11n.pt` + benchmark GT PPE labels，YOLO 只提供 person boxes；不是 ChemEq25 combined config，也不是完整真实风险链。
- sensor provider 仍 unavailable；slow tasks 仍为 simulated sleeps。
- 当前 PASS 只覆盖 benchmark harness 的速度、tracker、规则与预期事件 gates；冻结构建仍需复跑并保存 manifest。

## 4. 真实 EHS 清晰集：0 漏报是小样本探针，不是验收

### 4.1 结果

最终复跑：`reports/risk_parallel/real_ehs_clear_verified_final2/metrics.json`

| 指标 | 数值 |
|---|---:|
| 风险样本 | 19 |
| TP / FP / FN | **19 / 7 / 0** |
| 条件漏报 | **0%** |
| Recall | **1.0** |
| Macro P / R / F1 | 0.6967 / 1.0 / 0.7942 |
| Micro P / R / F1 | 0.7308 / 1.0 / 0.8444 |
| Macro F1 bootstrap CI | 0.5333–0.9314（500 次） |
| 平均耗时 | 39.75 s/样本 |
| event-level | 不可用 |

逐类支持数：`flammable_near_heat` 3、`food_or_drink` 9、`ppe_missing` 2、`reagent_management` 4、`spill_or_obstruction` 1；`packaging_damage` 与 `container_bulging` 无正例。

### 4.2 统计不确定性

- 0/19 漏报：单侧精确 95% 漏报上界 = **14.59%**，远高于 ≤5% 验收线。
- 即使按两侧 95% 计算，19/19 召回的 CP 下界约 **82.35%**，仍不是“真实漏报≤5%”的证明。
- 同一 19 张在 `real_ehs_clear_expanded/verified_metrics.json` 中为 **18 TP / 1 FN，漏报 5.26%**；final2 加入第二意见后变为 0 FN，但 FP 从 5 增至 7。说明结果对复核路径/运行波动敏感。

### 4.3 数据独立性限制

- 这 19 张来自此前 28 张 EHS probe 的“图内可验证”子集，经过 15→19 张迭代，不是冻结盲测。
- `reports/real_ehs_curated/metadata.csv` 标记为 `source_label_pending_human_review`。
- 许可字段明确：学校/机构公开通报，**未明确开放许可，仅作研究评测候选，发布前需确认授权**。
- T01 已完成 45 张复核：29 张图内可验证（19 yes / 10 partial）、11 张依赖通报背景、5 张不可判断；27 条争议中 8 条 high（ehs_024/027/028/029/032/033/034/043）。授权与 adjudication 原值未改，仍待 T10。
- 因此 0% 漏报只能作为开发/烟雾证据，不能作为真实独立验收。

### 4.4 blind_v1 真实盲测：FAIL（2026-12-18）

blind_v1 已冻结并只跑一次；证据：`reports/risk_parallel/real_ehs_blind_v1/metrics.json`。

| 指标 | 数值 |
|---|---:|
| 风险样本 / normal 样本 | 19 / 0 |
| TP / FP / FN | **11 / 5 / 8** |
| 样本漏报率 | **42.11%** |
| 条件召回 | **57.89%** |
| Macro P / R / F1 | **0.900 / 0.650 / 0.7333** |
| Micro P / R / F1 | 0.6875 / 0.5789 / 0.6286 |
| Macro F1 bootstrap CI | 0.451–0.900（500 次） |
| 漏报率 CP 95% CI | 19.71%–67.38% |
| 召回 CP 95% CI | 32.62%–80.29% |
| 弃权率 | 26.32% |
| 平均耗时 | 63.37 s/样本 |

逐类：

| 风险类型 | TP / FP / FN | Recall | 支持数 |
|---|---:|---:|---:|
| `flammable_near_heat` | 4 / 1 / 1 | **0.8** | 5 |
| `reagent_management` | 7 / 0 / 7 | **0.5** | 14 |

失败模式：

- 7 个 `reagent_management` FN 中多数是通报中的分类/存放问题，图内没有明显标签或容器证据；说明“通报标签”与“图内可验证风险”存在口径差距。
- `blind_008` 图内可见未标注液体容器但仍被漏掉；报告只形成未确认试剂/物品事实，未升级为 reagent finding。
- 3 条 reagent 混淆：→`spill_or_obstruction` 1、→`flammable_near_heat` 1、→`food_or_drink` 1。

**裁决：blind_v1 未达标，不得宣称整体通过。** blind_v1 已冻结且只跑一次，禁止在其上改标签、阈值、提示词或规则后重跑；失败分析只能用于 T18 blind_v2 设计。blind_v1 run manifest：commit `1a536f5d948b990a67975c98e2fb3ba78a234021`，`dirty=true`，diff SHA256 `87beda61a20b1104ad0a49d8ae5fe51a47ae1d012ce7db483cc24ebf0effb33c`。

## 5. 30 张 normal：误报 13.3%，仍不达标

`reports/risk_parallel/normal30_final2/metrics.json`：

| 指标 | 数值 |
|---|---:|
| normal 样本 | 30 |
| FP findings / FP samples | **5 / 4** |
| FPR | **13.33%** |
| FPR 精确 95% CI | **5.45%–29.83%** |
| abstain | 5/30 = 16.67% |
| 平均耗时 | 44.57 s/样本 |

限制：

- 30 张来自既有 Commons dev normal，与 dev_v1 重叠，不是独立盲测负例。
- 13.33% 高于此前 10% 探针；新增误报来自既有 PPE/食物/通道规则，而非明火第二意见。
- 不能用 30 张结果宣称真实场景 FPR 已稳定或达标。

## 6. 回归测试与工程修复

最新 DS-B ChemEq25 消费审计报告 `reports/chemeq25_risk_consumption/REPORT.md`：**全量 776 passed / 2 xfailed**，原始日志 `pytest_full.txt` 已留档；此前 DS-A taxonomy v2 为 767 passed / 2 xfailed，最早进度记录为 753 passed。

已完成的工程修复/护栏：

- focused PPE 复核禁用，避免绕过规则；
- warning/alert 评测口径与渲染；
- 障碍物双上下文、衣物污渍守卫；
- 事件 warning 状态与稳定 finding 身份；
- 预标入口防泄漏，holdout 排除 dev CSV；
- 训练入口要求 `human_confirmed` GT；
- 评测未知 status / 重复 sample_id 硬失败；
- flammable/food 结构化硬门控与明火窄第二意见。
- ChemEq25 taxonomy v2：补齐 4 个 raw label alias，运行时 25 names 与 raw 25 labels 均 25/25 映射，别名无碰撞。
- ChemEq25→risk_rules 消费安全修复：`nessler_reagent_bottle` 仅作候选试剂容器；容量瓶被 category 误判为试剂容器的 bug 已修；`wash_bottle` 不自动可燃，必须显式材料事实。

证据限制：

- 776 passed / 2 xfailed 已有原始 `pytest_full.txt`；2 个 xfailed 是前任务 strict-xfail（`_error` 残留 / hard override 专家路径），不是本次新增失败。
- EHS final2 / normal30 final2 的 run manifest 指向提交 `55eb54379f5a5df19ec84277f387dd7bf5eeed84`，`dirty=true`，diff SHA256 `eccf0d334cc731ccc80b5ab9ec39727abb5086946aaea43ab4a4aa9af5f593e3`。
- 当前 HEAD 为 `be522e90a4a06aee7b980a09d5426ef023cca809`，晚于上述 EHS 评测提交。
- 因此 776 passed / 2 xfailed 应视为“最新报告通过”，最终冻结构建仍需重新运行并保存 commit、diff hash 与对应日志。

## 7. 证据链

| 证据 | SHA256 / 版本 | 说明 |
|---|---|---|
| ChemEq25 SUMMARY | `e33fe79777b0c637a6b2f6ba39db6f3ae2f17aed8421a0e93512e41005bdecd1` | mAP/P/R 与数据划分 |
| ChemEq25 权重 | `9b916806871c14415347b411f0821d18079f5c73b4a61ee0c2f978093a5abef8` | YOLO11n 25 类 |
| ChemEq25 combined config | `4873533a8a345c13cbab97c1cdc2425d8cc71a20b6c7c2fca590a9443fbd003c` | opt-in，非默认 |
| 默认 expert config | `4136d8f2e23e6b2d07e7e1782471eb0fa167068dc1c2dc59e0523a35d5a88a7a` | 当前默认仍为旧路由 |
| strategy_current | `5b1d5e5bb231063ac1000870d26c0a21827348fbc301ab06c2b0aa0cdb8ec4ec` | 与 EHS run manifest 一致；approved=false |
| EHS final2 metrics | `1b8bfe3e0f6aef36b69f940191d5f696298e96871868944de57b856a342b7149` | 19/19 召回 |
| normal30 final2 metrics | `6fac09cfdb6e4a8c9f2a188d508cc2dd86778593a40e2c6095bc77371900b10b` | 4/30 FPR |
| streaming JSON | `a7dd2c659f89e171799c291e314c8833433b5346afce3e65b6bbbd1edabdb91d` | 9.889 FPS / degraded |
| streaming fixed2 README | `3f4f8d6dd2dfb2163d85483825f8e0ba719c483e7a1ab30b0fcaa501a1df969f` | 116 帧 9.711 FPS / event_count=1 / PASS |
| streaming fixed2 summary | `e3e5026048f23efdabdb015ab2bbfc6048eac8b48c0c6a7e6628f189b4a705d9` | benchmark gates 与事件明细 |
| ChemEq25 taxonomy v2 验收 | `4b8a29381ab984372b70b18d2f772564a85f695c570b665758d95efb6381cf04` | 25/25 映射；767 passed / 2 xfailed |
| ChemEq25 risk consumption | `483b9d1a7e347b9483562b167a25e8ccb6bf60673061e38f36f1d9cb0e7b4699` | nessler/容量瓶/wash_bottle 安全口径 |
| DS-B pytest 原始日志 | `9d324ff80de7776950c18550072700bcb892f199070e84dacf9b80b053723ce5` | 776 passed / 2 xfailed |
| EHS 标签复核 summary | `8c5966f9105f5768654161cf0092accd7c2c5540f5ccf2c8444f5d3fc9cfc458` | 45张复核；27争议（8 high） |
| ChemEq25 弱类计划 | `80f16ca74031e0588585e3c012014a62d4f323313378b5a2a8c530c0b1a0372d` | 仅2类<0.95；40张补数须先过 blind_v1 门控 |
| combined expert 性能报告 | `97e2724188117c11f5c68c23f65597e354ff6709e6b4b417cc9dcd5ee2af8de5` | CPU/CUDA≥1FPS；回退PASS；坏分支重载残留 |
| blind_v1 metrics | `3a176dd665435f8080736c28c0d9873b970da0c026c385aca762c11ececf72b2` | 19张漏报42.1% / FAIL |
| blind_v1 labels | `917a07fc3331fb85541fd11d90c003ad1583e22d85717815b26ba13225d45507` | 全新来源、冻结后只跑一次 |
| blind_v1 run manifest | `c365bd8efe9ad39a017dde826a6043501c8d124ede8829dfc1c8856192a44da2` | commit/diff provenance |

## 8. 激活与回滚状态

| 项目 | 当前状态 | 证据 |
|---|---|---|
| focused PPE 第二意见 | **禁用/回退** | `src/focused_review.py:164–166` |
| 宽泛“加热设备存储放宽” | **已回退** | 无收益且增误报 |
| 明火窄第二意见（设备表面/紧贴可燃物） | **保留** | `src/focused_review.py:196–204` |
| warning/alert、事件稳定身份、预标防泄漏、human_confirmed 训练门控 | **已修复并报告回归通过** | 进度 210–211、767 passed / 2 xfailed |
| ChemEq25 combined router | **性能/回退 PASS；仍 opt-in** | 微基准达标；blind_v1 FAIL，未晋升默认；坏分支重复重载残留 |
| ChemEq25 taxonomy v2 | **验收完成** | 25/25 names、25/25 raw labels、无别名碰撞 |
| ChemEq25→risk_rules 消费修复 | **已完成** | nessler 仅候选；容量瓶误判已修；wash_bottle 不自动可燃 |
| streaming PPE 事件校验 | **benchmark PASS / 待冻结复跑** | fixed2 116 帧 9.711 FPS、event_count=1 |
| blind_v1 真实盲测 | **FAIL / 已消费** | 19张漏报42.1%；禁止调参或重跑 |
| blind_v2（T18/T19） | **T18/T19 均 running** | blind-v2-label 采候选；blind-v2-adjudicator 协议/schema已建立，等待T18 manifest与T10 |
| 旧 90 类 YOLO test | **已消费** | 不再用于选参 |
| ChemEq25 445 test | **本次验收后应视为已消费** | 后续改动需新 test |
| 当前策略 | **未批准** | `strategy_current.json`：pending_api_evaluation / approved=false |

## 9. 尚需完成的验收动作

1. blind_v1 已冻结并只跑一次，结果 FAIL（19张漏报42.1%）；禁止在其上调参。T18 由 blind-v2-label 采集/初筛新候选；T19 由 blind-v2-adjudicator 负责双人图内可验证标注、仲裁/去重、冻结后盲测，当前等待 T18 manifest 与 T10。至少 59 个真实正例才能支持 0 漏报时单侧 95% 漏报上界≤5%，normal 目标 200。
2. T01 已完成 45 张标签复核；下一步由用户裁决 27 条争议（8 high）并确认授权，未解决前只作内部探针。
3. 冻结当前构建，重新运行全量测试并保存原始日志、commit、diff hash。
4. 在冻结构建上重跑 EHS/normal 探针以确认结果可复现，但仍不作为真实盲测验收。
5. streaming PPE event validation 已 PASS；仍需在冻结构建复跑，并补 sensor fusion 后再做完整端到端实时验收。
6. ChemEq25 combined config 只有通过真实盲测与完整回归后才能考虑晋升默认；失败时保持 opt-in 或回退默认旧路由。
7. T17（40 张 ChemEq25 定向困难样本）继续阻塞：blind_v1 未覆盖 `conical_flask`/`test_tube_holder`，门控未满足；不得与 T07 重复采集。

## 10. 最终判定

- **已达标**：ChemEq25 25 类独立检测 mAP@50 0.9859；combined expert 性能/回退子目标 PASS；streaming fixed2 116 帧 9.711 FPS、event_count=1、validation PASS；最新 776 tests passed / 2 xfailed 报告通过。
- **仅小样本/开发证据**：19 张 EHS 0 漏报、30 张 normal 13.3% FPR。
- **未达标/未完成**：blind_v1 真实盲测 FAIL（漏报42.1%）、T18 blind_v2、传感器融合、冻结构建复跑、策略最终批准。

**当前不能宣称项目整体验收通过；blind_v1 盲测未达标。只能宣称检测器子目标、快速链路速度与 streaming PPE 事件校验子目标通过。**

## 11. 本轮任务板同步（2026-12-18 10:36）

- 已建立 [一周交付任务板](<D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\team_chat\task_board.md>)：登记 11 个当前/暂停成员任务、16 项交付任务。
- DS-A 已完成 ChemEq25 taxonomy v2 验收：25/25 映射、无别名碰撞；当时全量测试 **767 passed / 2 xfailed**（随后由 DS-B 更新为 776）。
- DS-B T05 已完成 ChemEq25→risk_rules 消费审计与最小安全修复；最新全量测试 **776 passed / 2 xfailed**，原始日志已留档。
- ds-weak2-b T01 已完成 45 张真实 EHS 标签复核：29 图内可验证（19 yes / 10 partial）、11 背景依赖、5 不可判断；27 争议（8 high）待 T10 用户裁决/授权。
- worldv2-eval T02 已完成弱类计划；新增 T17 条件任务（40 张定向困难样本），blocked on blind_v1，未获门控前不得启动。
- DS-B T05 已完成 ChemEq25→risk_rules 消费审计与最小安全修复； nessler 仅候选、容量瓶误判已修、wash_bottle 不自动可燃。
- T09 blind_v1 已冻结并只跑一次，**FAIL**：19张、8 FN、漏报42.1%，Macro P/R/F1=0.900/0.650/0.733；blind_v1 已消费，禁止调参或重跑。
- blind-v2-label 已认领 T18 blind_v2 候选采集/图内初筛；blind-v2-adjudicator 已认领 T19，协议/schema已建立，等待 T18 manifest 与 T10。
- flammable-recall 已认领 T20：只做通用明火安全改进与 dev/normal 回归，不硬编码 blind 样本、不重跑 blind_v1。
- release-packager 已认领 T21：只整理 reports/release/ 发布视图，不改核心代码、不重复验收审计。
- speed-boost T06 已完成：combined expert CPU/CUDA 三模式均 ≥1FPS（combined 5.39/39.75），回退两场景 PASS；坏分支权重重复重载 base90 expert 的残留开销已记录。
- lead-a 已完成 T03/T12 streaming PPE 事件校验：116 帧 9.711 FPS、event_count=1、validation PASS，标记 done/待冻结构建复跑。
- T13 暂不晋升 ChemEq25 默认配置，保持 opt-in，等 blind_v1 结果。
- 剩余无人认领/待确认 P0：T10 用户确认、T11 冻结构建全量测试留档；T17 门控未满足，T13 暂缓，T18/T19 已认领。
- 重复边界已明确：lead-a 拥有 acceptance runner；ds-a 的 taxonomy v2 验收已完成；lead-b 拥有 dev_v1 manifest，ds-b 审计 prelabel/holdout；lead-a 与 speed-boost 分别负责端到端 FPS 与 detector 微基准。
- 本轮 blind_v1 盲测 FAIL，验收裁决升级为“不得宣称整体通过”；检测器、速度、事件校验子目标仍 PASS，T18 blind_v2 为新的最大阻塞。
