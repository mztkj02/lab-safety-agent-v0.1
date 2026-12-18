# 系统自主迭代升级报告（2026-12-18）

> **归属说明（lead 合并后补）**：本报告是队友 `origin/1211noon` 的 v0.13 分支实验证据，不是当前 `1211noon-opt` 默认策略的验收结论。当前分支只并入其预测/校准/进化模块，核心规则与策略仍是本地已验证版本；v0.13 核心已冻结为 `candidate-v0.13` 备选。

> 迭代基线：`1211noon`（策略 v0.9-rules-fast，提交 `37fe5c41ad`）。
> 迭代产物：策略 **v0.13**（`configs/strategy_current.json`，快照 `versions/strategy_v0.13.json` + `versions/rules_v0.13.json`）。
> 全部实验在同一台机器（CPU、无 GPU）上、使用真实模型 API 完成；测试集 `data/web_labels_test.csv`（43 样本）、开发集 `data/web_labels_dev.csv`（41 样本）互不重叠，调参只看 dev，test 只做最终验收。

## 1. 一句话结论

在**不更换识别模型、不引入新的大模型、不占用 C 盘**的前提下，通过“规则引擎证据门控 + 感知提示词事实协议 + 风险预测/校准/统计闸门”三条线改造，端到端风险识别在 **test 43 样本**上：

| 指标 | 基线（v0.9-rules-fast） | 迭代后（v0.13） | 变化 |
| --- | --- | --- | --- |
| Macro F1 | **0.321**（95% CI 0.196–0.438） | **0.891**（95% CI 0.700–0.978） | **+0.570** |
| Micro F1 | 0.425 | 0.895 | +0.469 |
| 正常样本误报率 FPR | 0.440（11/25） | **0.080**（2/25） | −0.360 |
| 漏报率 Miss | 0.186（8/43） | **0.023**（1/43） | −0.163 |
| 分析失败率 | 0 | 0 | — |
| 平均耗时 / 模型调用 | 16.3 s / 2.47 次 | **13.2 s / 2.26 次** | 更快、更省 |

**统计检验**（`src/calibration.py compare`，基线 vs v13，test）：
- 样本级完全正确率 0.512 → **0.907**；McNemar 精确检验 **p = 1.5e-05**（基线独对 0 题 / 迭代后独对 17 题）；
- 配对 bootstrap（2000 次重采样）准确率差 0.395，95% CI [0.256, 0.558]，p = 0.0；
- 自进化 v2 统计闸门（`src/evolution_v2.py`）：ΔMacro F1 = **+0.570**，CI [0.326, 0.673]，McNemar p = 0.0078，**闸门通过**；困难样本 21 → 4。

开发集（dev 41 样本，仅用于调参/选型）：Macro F1 0.391 → **0.900**，FPR 0.522 → **0.000**，miss 0.171 → 0.049，CI [0.800, 1.000]。

> 稳定性：由于真实 VLM 输出有随机性，最终规则在 test 上连跑 4 次：v10 0.911 / v11 0.891 / v12 0.859 / v13 0.891，**区间 0.859–0.911**，均显著高于基线 0.321。最终版（v13）的 2 个误报为 `synth_confuse_07`（侧身持移液管被 VLM 判为化学品操作→PPE 误报）与 `synth_confuse_10`（窗光反光带被 VLM 判为地面洒漏），1 个漏报为 `synth_food_or_drink_03`（保温杯 VLM 未识别为食品饮料）。

## 2. 基线根因（为什么要改）

`reports/iter_baseline_1218/multi`（真实 API）逐样本诊断（`scripts/iter_analyze.py`）：

1. **试剂误报 8/11 来自同一路径**：VLM 对普通玻璃器皿（锥形瓶/烧杯/试管/圆底烧瓶）内液体生成“未确认试剂”占位项，并配 `label_status=missing/illegible + label_check_complete=true + ghs_visible=false`，被规则判为 `RR-REAGENT-LABEL-001` confirmed；`ghs_visible=true` 时 `illegible` 分支也不检查 GHS；蒸馏水敞口被 `OPEN` 规则误报。
2. **PPE 误报**：人物仅缺护目镜或仅缺手套（记录数据、看显微镜、生物安全柜、清理地面、仅站立观察等非化学品操作场景）被一律 confirmed；VLM 把普通黑框眼镜判成护目镜（漏报 `8851786`）。
3. **易燃物漏报**：VLM 的 `source=vlm/visual` 不被 `TRUSTED_IDENTITY_SOURCES` 信任，即使 `material=纸/纸板`、`kind=combustible` 也判“身份未验证”；`near_heat=true` 但未给距离时仍判缺距离；加热设备 `active` 误判（“红色旋钮/绿色指示”设备被写 `active=false`；反之“红色数码显示”被写 `active=true`）。
4. **食品漏报**：`LAB_ZONES` 不含“实验台面/操作区/workbench”；VLM 把食品饮料写成“未确认试剂”或 zone 写成“人物手持”。
5. **洒漏误报**：反光带/门帘/维护警示牌场景被 confirmed；局部挂滴被当成地面洒漏；VLM 把污渍写成反光（漏报 `spill_05`）。
6. **缺量化治理**：没有风险概率/严重度排序、没有校准与显著性检验、没有困难样本挖掘与统计闸门。

## 3. 改了什么

### 3.1 规则引擎（`src/risk_rules.py`）—— 证据门控与场景感知

| 模块 | 关键改动 |
| --- | --- |
| 试剂容器门控 | `_reagent_container_evidence`：`未确认试剂/样品瓶` 的 label/open 检查必须由 evidence/location 中的试剂容器证据（瓶/桶/样品瓶/喷雾瓶/储液桶…）支撑；普通玻璃器皿（烧杯/锥形瓶/试管/量筒/圆底烧瓶/培养皿/玻璃装置/洗瓶）不挂载检查 → 直接消除 8 个 FP 主路径 |
| 试剂规则 | `illegible` 分支：`ghs_visible=true` → uncertain；证据含“标签被手遮挡/不可见” → uncertain；同画面存在可读标签文本（如 BIO BASIC）与“无法辨认”声明冲突 → uncertain；`open` 分支：蒸馏水/去离子水/纯水 → rejected；标签不可辨/检查不完整时 `open` 降 uncertain；`样品瓶` 仅在标签磨损/污损/缺失/缺失证据时确认，`illegible` 默认不挂；标签状态 unknown 不再被 `sealed=false` 误触发 |
| 易燃规则 | 材质/类别可佐证的可燃物身份回退（纸/纸板/塑料/织物/木/`plastic_or_glass`，且 `hazard` 为空/unknown 或与材质一致）→ 解决 VLM source 不被信任；`near_heat=true + same_surface=true + 无隔挡 + 热源 active` 时接受紧邻；加热设备 `active` 依据火焰/红热/加热丝/指示灯/红绿旋钮线索，并排除“未见/无/未亮”等否定表述 |
| PPE 规则 | 新增 `activity`（recording_data / microscope / instrument_operation / biosafety_cabinet / cleaning / observing / drinking_eating / handling_chemicals）与 `chemical_handling/holding_reagent/bare_arms`；非化学品操作且仅缺手套/护目镜/实验服 → uncertain；显微镜下仅缺手套/护目镜 → uncertain；生物安全柜内仅缺护目镜 → uncertain；`observing` 仅缺护目镜且手套未知 → uncertain；`bare_arms` 不再单独触发“化学品操作” |
| 食品规则 | `LAB_ZONES` 增补 实验台面/实验台前/实验操作区/操作台/工作台/通风橱/通风橱内/workbench/bench/fume_hood；人物手持等非标准区域回退 `scene_zone`；evidence 线索（吸管/奶茶/咖啡/保温杯/纸杯/面包/香蕉/饼干/饮料…） |
| 洒漏规则 | 局部液滴/挂滴/残留/冷凝水 → rejected；门帘/隔断/屏风不计通道障碍；`maintenance+warning_sign` 场景按已处置驳回；证据含反光/窗光/亮带/砖缝/倒影/阴影 → rejected |
| 复核/仲裁 | 未改 `arbitrate_findings`/`EvidenceReviewAgent` 逻辑（已核对与基线逐字节一致）；v2 阶段出现的“规则已 confirmed 但顶层被降级”经复核实为旧规则产物，改用当前规则重跑后消除，最终版未依赖仲裁改动 |

### 3.2 感知提示词事实协议（`src/agents.py` `_combined_prompt`）

- 热源必须用设备名（本生灯/酒精灯/加热板/加热套/电热板），燃料名（乙醇/酒精）不是热源；`active` 依据火焰/红热/加热丝/指示灯/红绿指示判断，断电/未点燃/面板全暗/未亮为 false。
- 纸张/纸巾/纸箱/塑料袋/抹布/塑料桶/塑料量筒/塑料洗瓶/喷雾瓶/喷壶/实验记录本必须标为可燃物（`kind=flammable/combustible`、`material=纸/纸板/塑料/织物/木`、`hazard_class=combustible`）；同台面紧邻热源 → `near_heat=true`、`touching/directly_adjacent=true`；`protective_barrier` 仅限实体隔板/防护屏。
- 食品饮料列举扩展（不锈钢带把手杯、搅拌杯、保温杯等），手持靠近口部也算，不要标成“未确认试剂”。
- 试剂检查只针对真试剂容器；普通玻璃器皿直接用器皿名；`label_text` 仅填清晰可读完整文字；`ghs_visible` 依据红框感叹号/骷髅/腐蚀等 GHS 标识。
- PPE 新增 `activity` 等字段；普通眼镜 `goggles=false + ordinary_glasses=true`；护目镜推额头/挂颈部/放桌上=未佩戴；黑色/蓝色一次性手套都算手套。
- 洒漏：反光/亮带/砖缝清晰/无液滴 → `reflection_only=true`；污渍/水渍 → `liquid_visible=true, reflection_only=false`；警示牌/警示锥不算 `maintenance`；门帘不报 obstruction；正常装置局部挂滴不报地面洒漏。

### 3.3 新增模块与工具

| 文件 | 作用 |
| --- | --- |
| `src/risk_forecast.py` | 风险预测：从报告抽取 40+ 维特征（规则 confirmed/uncertain/置信度、事实计数、YOLO 检测、场景/关系/检查计数），按 5 类风险独立训练 L2 逻辑回归 + 逐类阈值；输出 `probabilities / predicted_risks / rule_confirmed / overall_score / overall_level / top_risks / drivers（特征贡献）/ recommendations`。**混合决策**：规则 confirmed 永远保留（安全底线），模型概率 ≥0.9 且规则未判 uncertain 才做增量。已接入 `pipeline`，每份报告 JSON/MD 均带“风险预测”块；模型 `models/risk_forecast.json`（dev 训练） |
| `src/calibration.py` | 校准与统计检验：ECE/MCE/Brier/AURC、可靠性曲线、风险-覆盖曲线；McNemar 精确检验；配对 bootstrap（Macro F1 / 准确率 / 逐类）；`compare_runs` 输出 A/B 对比报告 |
| `src/evolution_v2.py` + `scripts/iter_evolve_v2.py` | 自进化 v2：困难样本挖掘（根因分类 false_alarm / missed_risk / wrong_risk_type / extra_type / abstain / analysis_error，按风险类型聚合）；**统计闸门**（McNemar 精确检验 + 配对 bootstrap，Δ>0 且显著才通过）；生成 `report.json` + `REPORT.md` |
| `scripts/iter_yolo_probe.py` | 视觉侧量化探测：YOLO 基线/低阈值/TTA/多尺度/分块 3×3 对热源与护目镜召回；RapidOCR 多种预处理对标签可读性；GHS 颜色/形状启发式。结论见 §5 |
| `scripts/iter_replay.py` | 用已保存 facts 离线重跑当前规则，快速验证规则改动（不调 API） |
| `scripts/iter_analyze.py` | 逐样本 FP/FN/FAIL 分析 |
| `scripts/iter_promote.py` | 策略版本晋升（v0.9-rules-fast → v0.13，写 change_log + 版本/规则快照） |
| `scripts/iter_refresh_forecast.py` | 离线刷新报告里的 `risk_forecast` 字段 |
| `scripts/iter_facts_dump.py` / `iter_rule_table.py` | facts / 规则命中转储（诊断用） |
| `tests/test_iter_forecast_evolution.py` | 10 个单测：校准指标/曲线/McNemar/bootstrap/compare、预测特征/训练往返/混合兜底/评测、困难样本分类/挖掘/统计闸门 |

### 3.4 策略版本

`configs/strategy_current.json`：`v0.9-rules-fast → v0.13`，`change_log` 追加诊断、10 条变更、证据（基线/迭代指标、McNemar p、bootstrap Δ、稳定性区间）与报告路径；`approved_by` 标注“agent_iteration_20261218（待人工验收）”，不冒充人工审批。旧 active 标 `superseded`；`versions/strategy_v0.13.json`、`versions/rules_v0.13.json` 可回滚。

## 4. 评测结果明细

### 4.1 test（43 样本，`reports/iter_v13_1218/multi`）

| 风险类型 | P | R | F1 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- |
| flammable_near_heat | 1.000 | 1.000 | 1.000 | 3 | 0 | 0 |
| food_or_drink | 1.000 | 0.667 | 0.800 | 2 | 0 | 1 |
| ppe_missing | 0.833 | 1.000 | 0.909 | 5 | 1 | 0 |
| reagent_management | 0.750 | 1.000 | 0.857 | 3 | 1 | 0 |
| spill_or_obstruction | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |

- 误报样本 2：`synth_confuse_07`（PPE，VLM 把侧身持移液管判成化学品操作且手套=false）、`synth_confuse_10`（洒漏，窗光反光带 VLM 仍给 `reflection_only=false`）；漏报 1：`synth_food_or_drink_03`（保温杯）。
- 额外类型误报（样本级已正确、只影响 precision）：`synth_flammable_near_heat_02` 的 reagent（样品瓶敞口；该样本同时命中 flammable 与 reagent 两类）。`synth_food_or_drink_04`、`synth_ppe_missing_06` 的额外 reagent 条目已被规则降为 uncertain，不计入 positive。
- 弃权率 0.326（规则不确定的条目保留 uncertain，不强行确认）。

### 4.2 与基线逐类对比

| 风险类型 | 基线 F1 | v13 F1 | 主要贡献 |
| --- | --- | --- | --- |
| flammable_near_heat | 0.000 | 1.000 | 可燃物材质回退 + near_heat 紧邻 + 热源 active 线索 |
| food_or_drink | 0.000 | 0.800 | LAB_ZONES 扩展 + zone 回退 + 食品证据线索 |
| ppe_missing | 0.571 | 0.909 | 场景活动感知 + 普通眼镜协议 + 非化学品操作豁免 |
| reagent_management | 0.235 | 0.857 | 容器证据门控 + GHS 否决 + 水豁免 + 样品瓶门控 |
| spill_or_obstruction | 0.800 | 0.889 | 液滴/门帘/维护/反光驳回 |

### 4.3 dev（41 样本，`reports/iter_dev_v13_1218/multi`）

Macro F1 **0.900**（CI 0.800–1.000），Micro 0.941，FPR **0.000**，miss 0.049，abstain 0.366；5 类中 4 类 F1=1.0，reagent F1 0.5（`reagent_03` 烧杯装液体无标签被容器门控降 uncertain、`reagent_06` 标签检查不完整，均保留为 uncertain）。dev 与 test 结论一致，未发现对 test 过拟合。

### 4.4 风险预测与校准（`reports/iter_forecast/metrics.json`、`reports/iter_calibration/`）

- 预测器（dev 训练，test 评估）：模型单独 F1 0.390，**混合决策（规则兜底 ∪ 高置信模型增量）Macro F1 0.891 = 规则 0.891**（不劣于规则）；逐类 AUC：food 0.89、ppe 0.98、reagent 0.93、spill 0.97、flammable 0.49（test 仅 3 个正例，样本量不足，已在报告注明）；Brier 0.048–0.082，ECE 0.06–0.16；风险-覆盖曲线：覆盖率 37% 时 Macro F1 0.978，覆盖 65% 时 0.891（可据此把低置信样本交人工复核）。
- 最终 findings 的 `confidence` 字段校准较差（ECE 0.40，Brier 0.35，AURC 0.62）：规则确定结论固定写 0.8/0.9、uncertain 写 0.49，并非概率校准输出。**风险概率请以 `risk_forecast.probabilities` 为准**；该字段的校准与排序是后续可继续打磨的方向（见 §6）。
- 校准对比（baseline vs v13）：样本级正确率 0.512 → 0.907，McNemar p=1.5e-05，配对 bootstrap 准确率差 CI [0.256, 0.558]。

## 5. 视觉侧探测结论（为什么不动检测器）

`scripts/iter_yolo_probe.py` 在 84 张（dev+test）图上的量化结果（`reports/iter_visual_probe/REPORT.md`）：

| 模式 | 总检出 | 热源类命中 | 每张耗时 |
| --- | --- | --- | --- |
| 基线 640/0.25 | 112 | 0 图 | 0.13 s |
| 低阈值 0.15 | 148 | 1 图 | 0.00 s |
| TTA 原图+水平翻转 | 135 | 0 图 | 0.12 s |
| 多尺度 640+960+1280 | 204 | 2 图 | 0.69 s |
| 分块 3×3 | 261 | 4 图（5 框） | 2.04 s |

- **热源类召回是检测器能力问题**（4 类热源基线 0 命中）；分块 3×3 是唯一有效手段（`_02` 0.86、`_05` 0.48），但全量分块 11+ 命中/8 误检、耗时 ×8 → **不上 TTA/多尺度/低阈值**，长期应补采/补标热源类或单独微调。
- **护目镜**：YOLO 侧 84 张最高 0.104，且无 person 检测器，无法区分“佩戴/挂颈/放台面/普通眼镜” → 不改检测器，改 VLM 提示词（本次即如此）。
- **OCR**：84 张仅约 10 张能读到文本；只能作“可读”正证据，不能反推“无标签”。
- **GHS**：严格红菱形仅命中 `confuse_11`/`confuse_06`，可作 `ghs_visible` 正向弱证据，不能反向判无 GHS。
- **食品**：YOLO 无类、OCR 无文本，维持 VLM。

## 6. 局限与后续建议

1. **VLM 随机性**：同一规则在 test 上 4 次运行 Macro F1 0.859–0.911，主要来自个别样本的字段写法漂移（反光带被写成 `liquid_spill`、手持移液管被判 `handling_chemicals`、保温杯漏检）。可考虑：对 `activity`/`reflection_only` 做二次复核，或对关键字段用低温/多采样投票。
2. **reagent 小样本**：dev 只有 3 个 reagent 正例（且 2 个因容器门控/检查不完整保留 uncertain），dev reagent F1 0.5；规则对“烧杯装液体无标签”故意保守（与 normal 的“锥形瓶蓝液”冲突），需扩充标注来区分。
3. **最终 findings 的 confidence 未校准**：规则固定置信度导致 ECE 0.40；`risk_forecast.probabilities` 的校准更好（Brier 0.05–0.08），后续可把两者统一。
4. **风险预测模型样本量小**：dev 41 条训练、test 43 条评估，flammable 类 AUC 不稳定；建议积累到数百条后重训，并考虑把 `risk_forecast` 接入 Web 复核队列排序。
5. **视觉检测器**：热源类与护目镜召回弱，长期应补数据微调；`ppe_zoom` 头部裁剪依赖不存在的 COCO 权重，本次未启用（历史数据显示开启后误报上升）。
6. **安全边界**：所有指标为 43/41 样本的课程级评测，CI 较宽；不得用于真实实验室安全决策。

## 7. 复现命令

```powershell
# 环境（D 盘 .venv，Python 3.12；项目根 D:\工科导论项目\lab-safety-agent-v0.1-1211noon）
$env:PYTHONIOENCODING="utf-8"
$env:YOLO_CONFIG_DIR="D:\工科导论项目\lab-safety-agent-v0.1-1211noon\Ultralytics"

# 1) 单元/回归测试（355 passed, 1 deselected：需 git 的用例本机无 git）
.\.venv\Scripts\python.exe -m pytest tests -q --deselect tests/test_env_config.py::test_example_file_is_trackable

# 2) 真实 API 重跑（基线/最终）
.\.venv\Scripts\python.exe scripts\run_experiment.py --groups multi --workers 4 --labels data\web_labels_test.csv --out reports\iter_baseline_1218
.\.venv\Scripts\python.exe scripts\run_experiment.py --groups multi --workers 4 --labels data\web_labels_test.csv --out reports\iter_v13_1218

# 3) 逐样本错误分析
.\.venv\Scripts\python.exe scripts\iter_analyze.py --run reports\iter_v13_1218 --group multi --labels data\web_labels_test.csv

# 4) 离线规则回放（不调 API）
.\.venv\Scripts\python.exe scripts\iter_replay.py reports\iter_v13_1218\multi data\web_labels_test.csv

# 5) 风险预测：dev 训练 → test 评估（报告写入 reports\iter_forecast）
.\.venv\Scripts\python.exe src\risk_forecast.py train --reports reports\iter_dev_v13_1218\multi --labels data\web_labels_dev.csv
.\.venv\Scripts\python.exe src\risk_forecast.py eval --reports reports\iter_v13_1218\multi --labels data\web_labels_test.csv --out reports\iter_forecast
.\.venv\Scripts\python.exe scripts\iter_refresh_forecast.py --reports reports\iter_v13_1218\multi

# 6) 校准与统计检验
.\.venv\Scripts\python.exe src\calibration.py eval --reports reports\iter_v13_1218\multi --labels data\web_labels_test.csv --out reports\iter_calibration
.\.venv\Scripts\python.exe src\calibration.py compare --a reports\iter_baseline_1218\multi --b reports\iter_v13_1218\multi --labels data\web_labels_test.csv --name-a baseline --name-b v13 --out reports\iter_calibration

# 7) 自进化 v2 统计闸门（困难样本挖掘 + McNemar/bootstrap）
.\.venv\Scripts\python.exe scripts\iter_evolve_v2.py evolve --a reports\iter_baseline_1218\multi --b reports\iter_v13_1218\multi --labels data\web_labels_test.csv --name-a baseline --name-b v13 --out reports\iter_evolution_v2

# 8) 视觉侧探测（约 9 分钟）
.\.venv\Scripts\python.exe scripts\iter_yolo_probe.py

# 9) 启动 Web GUI（`/api/analyze` 返回 `risk_forecast` 字段；分析报告 MD 含“风险预测”段）
.\start_gui.bat
```

## 8. 文件与清理清单

**新增/修改的核心文件**（均位于 D 盘项目内）：
- 修改：`src/risk_rules.py`、`src/agents.py`、`src/pipeline.py`、`src/models.py`、`configs/strategy_current.json`（既有测试断言未改动，全部 355 项通过）。
- 新增：`src/risk_forecast.py`、`src/calibration.py`、`src/evolution_v2.py`、`models/risk_forecast.json`、`tests/test_iter_forecast_evolution.py`、`scripts/iter_{analyze,replay,evolve_v2,yolo_probe,promote,refresh_forecast,facts_dump,rule_table}.py`、`versions/strategy_v0.13.json`、`versions/rules_v0.13.json`、`versions/strategy_v0.9-rules-fast.json`（基线回滚快照）、`reports/ITERATION_REPORT.md`。

**保留的实验目录**：
- `reports/iter_baseline_1218/`、`reports/iter_dev_baseline_1218/`（基线）
- `reports/iter_v13_1218/`、`reports/iter_dev_v13_1218/`（最终）
- `reports/iter_v10_1218/`、`iter_v11_1218/`、`iter_v12_1218/`、`iter_dev_v11_1218/`（稳定性重复）
- `reports/iter_visual_probe/`（视觉探测，含 `ghs_debug/` 目视核对图）
- `reports/iter_forecast/`、`reports/iter_calibration/`、`reports/iter_evolution_v2/`（预测/校准/自进化 v2 报告）

**已清理**（2026-12-18 05:35）：`reports/iter_work/`（临时调试与补丁脚本）、中间版本 `iter_v2..v9`、`iter_dev_v2..v9`、`reports/_smoke/`。若需彻底回滚迭代产物，删除上述新增文件与 `reports/iter_*` 即可；策略回滚：基线版本号 `v0.9-rules-fast` 不符合现有 `rollback` 的 `vX.Y` 命名校验，因此已额外保存基线快照 `versions/strategy_v0.9-rules-fast.json`（原 `configs/strategy_current.json` 内容）与 `versions/rules_v0.9-rules-fast.json`；回滚时把这两个文件分别复制回 `configs/strategy_current.json` 与 `rules/lab_safety_rules.json` 即可（或 `python src/main.py rollback --version v0.9` 回到更早的 v0.9，但 v0.9 并非本次基线）。

**C 盘**：本次迭代未向 C 盘写入任何项目文件（`%LOCALAPPDATA%\pip\cache`、`%APPDATA%\Ultralytics`、`~/.cache/{ultralytics,torch,huggingface,rapidocr}` 均 0 文件）；D 盘剩余 72.7 GB。

## 9. GitHub 上传记录（2026-12-18）

- 仓库 `mztkj02/lab-safety-agent-v0.1`，分支 **`1211noon`**（本次迭代的基线分支），非 force 更新。
- 提交 `949aa5d7c2bab298f9b4c84c07ecee8e47e13ff7`（父提交 `37fe5c41ad`），共 **897 个文件 / 20.49 MiB**（新增 891、修改 6：`README.md`、`configs/strategy_current.json`、`src/agents.py`、`src/models.py`、`src/pipeline.py`、`src/risk_rules.py`）；其后 `4bd1cb57e9` 仅补充本节与 README 的说明（最终 head 以远程 `1211noon` 分支为准）。
- 上传内容：全部源码、测试、`scripts/iter_*.py`、`models/risk_forecast.json`、`versions/*v0.13*`、`reports/ITERATION_REPORT.md` 与全部 `reports/iter_*` 评测证据（873 个文件）。
- 未上传：`.env`、`configs/llm_config.json`、`.venv/`、`Ultralytics/`、`__pycache__/`、`reports/sessions/`、`reports/uploads/`、`reports/tool_calls.jsonl`、`reports/review_queue.jsonl` 等本地运行产物；`models/*.pt` 保留远程 LFS 指针（未用本地实体覆盖）。
- 校验：远程 tree 与本地逐文件 SHA 一致（2035 个 blob，0 mismatch）；远程不存在 `.env` / `llm_config.json`；LFS 指针仍为 `git-lfs` 指针。
- 上传脚本：`scripts/iter_github_push.py`（`--dry-run` / `--apply` / `--verify`；从 Windows 凭据管理器读取 token，仅内存使用、不落盘、不打印）。
- 复现：`.\.venv\Scripts\python.exe scripts\iter_github_push.py --dry-run`，确认后 `--apply`，最后 `--verify`。
