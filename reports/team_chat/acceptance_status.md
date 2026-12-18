# 最终验收状态报告

- 日期：2026-12-18
- 范围：ChemEq25 检测器、真实 EHS 清晰子集、30 张 normal、实时速度、回归测试、证据链与回滚状态
- 结论口径：**检测器子目标与快速链路速度已达标；端到端安全验收尚未达标，真实盲测仍缺失。**

## 1. 总裁决

| 验收项 | 结果 | 状态 | 关键限制 |
|---|---:|---|---|
| ChemEq25 v3 独立 test mAP@50 | **0.9859** | **PASS（检测器子目标）** | 仅 25 类化学器材检测，不等同于 90 类总体检测或风险链 |
| ChemEq25 P / R | **0.949 / 0.963** | PASS（点估计） | 未报告置信区间 |
| ChemEq25 mAP@50-95 | 0.6856 | 信息项 | 高 IoU 定位仍明显弱于 mAP@50 |
| 实时快速链路 | **9.889 FPS**，p95 15.38 ms，drop 1.7% | **PASS（速度子目标）** | 仅 118 帧、单一视频、base YOLO；综合 streaming benchmark 仍 failed/degraded |
| 19 张真实 EHS 清晰集条件漏报 | **0/19，Recall 1.0** | **小样本探针，不作验收** | 0 漏报的单侧 95% 上界仍为 **14.59%**；来源标签/授权待确认；非盲测 |
| 30 张 normal 误报 | **4/30 = 13.33%** | **未达标/仅探针** | 精确 95% CI **5.45%–29.83%**；样本来自既有 dev normal |
| 回归测试 | **753 passed** | **报告通过，待冻结构建复跑留档** | 仅有进度记录，未找到原始 pytest 日志；当前 HEAD 已晚于 EHS 评测提交 |
| 真实独立安全盲测 | 尚未建立 | **BLOCKED** | 真实风险正例样本量与许可/双标/去重闸门未完成 |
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

但必须区分：

- 项目原有 90 类干净专家路由独立 test 仍为 **mAP@50 0.7790**，且该 test 已消费、不得再用于选参。
- ChemEq25 不覆盖 person/PPE，也不能证明风险规则、VLM、事件链或误报控制达标。
- 因此不能把 0.9859 外推为“总体检测 95% 达标”或“系统安全验收达标”。

### 2.3 运行时接入状态

- 已生成 combined config：`models/lab_items_yolo.expert_router_chemeq25.json`，SHA256 `4873533a8a345c13cbab97c1cdc2425d8cc71a20b6c7c2fca590a9443fbd003c`。
- 该配置保留 base90 处理 person/PPE，并加入 ChemEq25 处理干净器材。
- **当前不是默认配置**：`src/lab_yolo.py` 默认仍指向 `lab_items_yolo.expert_router.json` / CPU 配置；需要显式设置 `SAFETY_LAB_YOLO_EXPERT_ROUTER=1` 和 `SAFETY_LAB_YOLO_EXPERT_CONFIG=models/lab_items_yolo.expert_router_chemeq25.json`。
- 真实 EHS smoke 已看到两个分支均有检测，但 combined config 尚未经过真实盲测与完整回归晋升为默认。

## 3. 实时速度：快速链路 PASS，综合链路 FAIL

基准：`reports/streaming/benchmark_real_yolo_realtime/video_ppe_persist.json`

| 指标 | 数值 |
|---|---:|
| 视频/案例 | `video_ppe_persist`，单一案例 |
| 处理帧数 | 118 |
| Analysis FPS | **9.889** |
| p50 / p95 | 11.825 / **15.38 ms** |
| Drop rate | **1.7%**（2/120） |
| ≥1 FPS | **PASS** |
| 事件数 | **0** |
| 整体状态 | **degraded / README overall failed** |

限制：

- benchmark 使用的是 `lab_items_yolo.pt` base detector，不是 ChemEq25 combined config，也不是端到端风险链。
- tracking 不可用：`No module named 'trackers'`；sensor fusion 未注入；slow tasks 为 simulated sleeps。
- PPE event 未触发，综合事件校验失败。
- 因此只能宣称“快速检测链路速度达标”，不能宣称“实时监控系统验收达标”。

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
- 因此 0% 漏报只能作为开发/烟雾证据，不能作为真实独立验收。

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

进度记录 `reports/lab_yolo_progress.md:222`：**全量 753 passed**。

已完成的工程修复/护栏：

- focused PPE 复核禁用，避免绕过规则；
- warning/alert 评测口径与渲染；
- 障碍物双上下文、衣物污渍守卫；
- 事件 warning 状态与稳定 finding 身份；
- 预标入口防泄漏，holdout 排除 dev CSV；
- 训练入口要求 `human_confirmed` GT；
- 评测未知 status / 重复 sample_id 硬失败；
- flammable/food 结构化硬门控与明火窄第二意见。

证据限制：

- 未找到 753 passed 的原始 pytest 日志，当前只有进度记录。
- EHS final2 / normal30 final2 的 run manifest 指向提交 `55eb54379f5a5df19ec84277f387dd7bf5eeed84`，`dirty=true`，diff SHA256 `eccf0d334cc731ccc80b5ab9ec39727abb5086946aaea43ab4a4aa9af5f593e3`。
- 当前 HEAD 为 `479b039a5e2dff15593e89a5ca63e4c719213d4d`，晚于上述评测提交。
- 因此 753 passed 应视为“已报告通过”，最终冻结构建仍需重新运行并保存原始日志、commit、diff hash。

## 7. 证据链

| 证据 | SHA256 / 版本 | 说明 |
|---|---|---|
| ChemEq25 SUMMARY | `891b8744d7207ea33e92192e85f440f18bdd8962440c18ce14bccaa3102fcb28` | mAP/P/R 与数据划分 |
| ChemEq25 权重 | `9b916806871c14415347b411f0821d18079f5c73b4a61ee0c2f978093a5abef8` | YOLO11n 25 类 |
| ChemEq25 combined config | `4873533a8a345c13cbab97c1cdc2425d8cc71a20b6c7c2fca590a9443fbd003c` | opt-in，非默认 |
| 默认 expert config | `4136d8f2e23e6b2d07e7e1782471eb0fa167068dc1c2dc59e0523a35d5a88a7a` | 当前默认仍为旧路由 |
| strategy_current | `5b1d5e5bb231063ac1000870d26c0a21827348fbc301ab06c2b0aa0cdb8ec4ec` | 与 EHS run manifest 一致；approved=false |
| EHS final2 metrics | `1b8bfe3e0f6aef36b69f940191d5f696298e96871868944de57b856a342b7149` | 19/19 召回 |
| normal30 final2 metrics | `6fac09cfdb6e4a8c9f2a188d508cc2dd86778593a40e2c6095bc77371900b10b` | 4/30 FPR |
| streaming JSON | `a7dd2c659f89e171799c291e314c8833433b5346afce3e65b6bbbd1edabdb91d` | 9.889 FPS / degraded |

## 8. 激活与回滚状态

| 项目 | 当前状态 | 证据 |
|---|---|---|
| focused PPE 第二意见 | **禁用/回退** | `src/focused_review.py:164–166` |
| 宽泛“加热设备存储放宽” | **已回退** | 无收益且增误报 |
| 明火窄第二意见（设备表面/紧贴可燃物） | **保留** | `src/focused_review.py:196–204` |
| warning/alert、事件稳定身份、预标防泄漏、human_confirmed 训练门控 | **已修复并报告回归通过** | 进度 210–211、753 passed |
| ChemEq25 combined router | **仅 opt-in，未晋升默认** | `lab_yolo.py` 默认配置与 env 开关 |
| 旧 90 类 YOLO test | **已消费** | 不再用于选参 |
| ChemEq25 445 test | **本次验收后应视为已消费** | 后续改动需新 test |
| 当前策略 | **未批准** | `strategy_current.json`：pending_api_evaluation / approved=false |

## 9. 尚需完成的验收动作

1. 按 `reports/team_chat/real_testset_plan.md` 建立真实独立盲测集：至少 59 个真实正例才能支持 0 漏报时单侧 95% 漏报上界≤5%；normal 目标 200。
2. 解决 EHS 来源标签人工确认与授权；未解决前只作内部探针。
3. 冻结当前构建，重新运行全量测试并保存原始日志、commit、diff hash。
4. 在冻结构建上重跑 EHS/normal 探针以确认结果可复现，但仍不作为真实盲测验收。
5. 修复 streaming event validation、tracking 与 sensor degradation 后再做端到端实时验收。
6. ChemEq25 combined config 只有通过真实盲测与完整回归后才能考虑晋升默认；失败时保持 opt-in 或回退默认旧路由。

## 10. 最终判定

- **已达标**：ChemEq25 25 类独立检测 mAP@50 0.9859；base YOLO 快速链路 9.889 FPS；753 tests 报告通过。
- **仅小样本/开发证据**：19 张 EHS 0 漏报、30 张 normal 13.3% FPR。
- **未达标/未完成**：真实独立风险盲测、端到端事件校验、实时 tracking/sensor、策略最终批准。

**当前不能宣称项目整体验收通过；可以宣称检测器子目标与快速链路速度子目标通过。**
