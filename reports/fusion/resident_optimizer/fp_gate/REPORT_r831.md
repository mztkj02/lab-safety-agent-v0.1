# fp-gate r831 · 自动候选二次证据确认门（r785 回溯，非验收）

2026-12-21 07:28 · 只写 `reports/fusion/resident_optimizer/fp_gate/`，未改主线、未 commit、未碰活服务。**整体仍 NO-GO。**

## 1. 先校准口径：45% 的 18 个 FP 不全在自动路径上
- `ds_score_r785` 的「阴性自动 FP 18/40=45%」= `auto_decision_allowed` 且非 abstain（含 partial 预测）。r788 replay 已把 partial/uncertain 全部降为 `human_review_required`，所以 E2E 层 `auto_candidate` 只有 **12** 个：TP 9 / FP 3（精度 75%）；human 29（13 阳/16 阴）；no_candidate 30（9 阳/21 阴）。
- 18 个旧口径 FP 里 15 个已只进人审；真正与自动告警有关的只有 **extkimi_004、extkimi_005、extheat_004** 三个。

## 2. 本轮那 1 件：规则确认门 v1（零额外模型调用）
`gate_r831.py::decide()`，只对已经是 `prediction_status=yes` 且 `auto_decision_allowed=true` 的候选生效；**demote 仅把 status 改 partial（→r788 人审），不改 predicted_risk_types / auto_decision_allowed / 证据**。
- **S1_spill_mitigation_in_progress**：预测 `spill_or_obstruction` 且 evidence+该型 per_type_check 出现「正在擦拭/吸水纸/纸巾吸附/清理中」等正在处置措辞 → 人审。
- **H1_heat_no_explicit_loose_combustible_anchor**：预测 `flammable_near_heat` 但 evidence+该型检查没有任何明确松散可燃物名词（纸片/纸卷/纸巾/包装袋/塑料袋/塑料培养皿/抹布等）→ 人审。仅「明火旁塑料洗瓶/烧杯」不算明确独立可燃物。

| 被 demote 的 FP | v2 字段（status yes 时） | 门信号 |
|---|---|---|
| extkimi_004 (gold no) | spill；conf .80；evidence「大片反光湿滩…用吸水纸擦拭…喷壶抹布」；check[spill]→yes | S1：吸水纸/纸巾吸附/擦拭/吸附 |
| extkimi_005 (gold no) | spill；conf .68；evidence「手持纸/吸水材料在地面擦拭…深色颗粒/珠状洒落物与污迹」 | S1：擦拭 |
| extheat_004 (gold no) | heat+spill；conf .78；evidence「明火旁十余厘米…塑料洗瓶、盛橙色液体烧杯」；check[heat]→yes，**check[spill]却写 partial** | H1：无可燃物锚点（该例 per-type 也与整体 yes 不自洽） |

9 个 auto TP 全部过门（commons_177 heat 命中 卷纸/纸巾/塑料包装袋/培养皿/吸头盒；其余 8 个未预测 heat，也无清理措辞）。关键：FP 的 conf .80/.68/.78 与 TP 的 .78/.78/.82 重叠，**单靠置信度分不开**。

## 3. r788 重放结果（71 张 r785；gold 仅评分）
| 输入 | baseline auto TP/FP | 过门后 auto TP/FP | auto 精度 | human | 保守 hit/miss | 静默阳性 | 候选触达 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **DS v2** | 9 / 3 (12) | **9 / 0 (9)** | 75%→**100%** | 29→32 | 19/12→**19/12** | 9→9 | 22/31→22/31 |
| v3.1 | 9 / 0 | 9 / 0 | 100%→100% | 28→28 | 27/4→27/4 | 3→3 | 28→28 |
| v3.2 | 6 / 0 | 6 / 0 | 100%→100% | 34→34 | 27/4→27/4 | 3→3 | 28→28 |
| v3.1∪v3.2 statusfilled | 10 / 0 | 10 / 0 | 100%→100% | 32→32 | 28/3→28/3 | 2→2 | 29→29 |

- v2：route changes 只有 3 条 auto_candidate→human_review_required（上表三个）；auto 12→9，**保留 TP 9/9、杀掉 auto FP 3/3**；保守漏报 12/31=38.7% 未变、静默阳性 9 未变、候选触达 22/31 未变；gated replay 的 evidence/alert audit ok=true（链完整，类型/证据未动）。
- 迁移：门对 v3.1 / v3.2 / union 的 auto 集**零改动**（9/9、6/6、10/10 全 pass）——不伤新版提示词的收益；但也说明新版已自行解决这 3 个 FP，门的增益只在 v2 基线上。

## 4. 对照消融（同一 v2 auto 12，仅展示设计取舍）
| 备选门 | 过门后 auto TP/FP | 精度 | 代价 |
|---|---:|---:|---|
| conf≥0.82 | 7 / 0 | 100% | 丢 2 个 TP（epaextra_007、epaextra_011）到人审 |
| per-type_check 自洽（预测类型不得结 partial/no） | 8 / 2 | 80% | 误伤 TP labshield_055（其 reagent 次类 partial）；只抓到 extheat_004 |
| v3.1∨v3.2 任一 yes 复核同类型 | 9 / 0 | 100% | 需已有/另付两次新 prompt 输出；与规则门同判别 |
| **规则门 r831 v1** | **9 / 0** | **100%** | **零额外 VLM 调用**；只处理 spill/heat 两类 |

## 5. 边界与下一步
- **r785 同集事后设计**（已看过 gold 和 12 个候选的 evidence）→ 回溯调试，未预注册、非独立验证、非验收；spill 仅 6 个阳性、heat 3 个，支持很小；关键词规则对措辞漂移脆弱。
- demote ≠ 判无风险：3 个 FP 只是退出自动路径、仍带原预测进人审队列（human 32=13阳/19阴），不删除证据。旧口径 18/40 不会因此改数（score 只看类型），本报告的杀掉指 r788 auto 层。
- 下一步：冻结 gate 文本后在 fresh holdout 预注册复验；或只做 shadow 人审理由/优先级，不直接上生产。**不要**把关键词门当通用准确率提升。

产物：`gate_r831.py`（门）、`eval_gate_r831.py`（重放）、`gated_v2_r831.csv`/`gated_v31_r831.csv`/`gated_v32_r831.csv`/`gated_union_r831.csv`、`gate_decisions_r831.json`、`gate_replay_r831.json`、`_analysis_r831.log`、`_dump_*.txt`、`probe_rules_r831.py`。
