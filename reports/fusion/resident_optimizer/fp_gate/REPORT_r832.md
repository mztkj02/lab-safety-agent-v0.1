# fp-gate r832 · 确认门外推检验 + 人审队列分流（r785 回溯，非验收）

2026-12-21 · 只写 `reports/fusion/resident_optimizer/fp_gate/`，未改主线、未 commit、未碰活服务。**整体仍 NO-GO。**

## 1. 本轮那 1 件：把 r831 规则门原样外推到 prompt v3.0（未参与门设计）
`validate_gate_on_v3_r832.py` 读 `risk_recall/v3_part{1,2,3}.json`（v3 提示词预测，与 r831 设计用的 v2 不同），过 `gate_r831.py::decide` 后用 r788 replay。
| v3.0 输入 | auto TP/FP | auto 精度 | human | 保守 hit/miss | 静默阳性 | 候选触达 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 10 / 1 (11) | 90.9% | 37 | 26 / 5 | 1 | 30/31 |
| 过门后 | **10 / 1 (11)** | 90.9% | 37 | 26/5 | 1 | 30/31 |

- **门在 v3.0 上零 demote**：它的 auto 集 11 个里没有 S1（清理措辞）或 H1（heat 无可燃物锚点）命中。v3.0 的唯一 auto FP 是 **risk_052**（gold no）：预测 reagent_management、status yes、conf .66，证据「单只敞口玻璃瓶盛深蓝色液体、瓶身无标签…非小型 in-use 器皿」；`review_needed=["label_resolution"]`。属于 reagent 标签/角色判定边界，不在 r831 门设计的两条规则覆盖范围内——**如实记为外推未覆盖，不是门把它杀掉**。
- 结论：r831 规则门是 **v2 噪声（清理期 spill / 无锚点 heat）的定向补丁**，不能当通用确认门；对 v3.0 的 reagent 误报不生效。

## 2. 顺手探的替代信号（都不成立，仅记录避免下轮重做）
- **review_needed 非空 → 人审/降级**：v3 auto 11 个里 4 个非空（risk_049 yes→阳、risk_052 no→FP、epaextra_007 partial→阳、epa_big_piney partial→阳）→ 过门 7 auto：TP 7 / FP 0，丢 3 个 TP；v3.1 auto 9 个里 7 个非空（extkimi_009 等均为 TP）→ 只剩 2 TP；v3.2 6 个里 3 个非空。**代价过大，否决**。
- r831 已试过：conf≥0.82（丢 2TP）、per-type 自洽（8TP/2FP）、v3.1∨v3.2 复核（需额外调用）。本轮无新规则胜出。

## 3. 人审分流：当前最优 union（v3.1∪v3.2 statusfilled）的 human 32 排队建议
`triage_r832.py` 按两套提示词是否**同型**给 union 的 32 个 human 分级（gold 仅评分，不参与排序）：
| 优先级 | 定义 | n | gold yes | gold partial | gold no | 阳性占比 |
|---|---|---:|---:|---:|---:|---:|
| P1 | v3.1 与 v3.2 都给出该型候选（yes/partial） | 25 | 2 | 15 | 8 | 17/25=68% |
| P2 | 仅一套提示词给出该型候选 | 7 | 0 | 2 | 5 | 2/7=29% |
| P3 | 两套都没有该型候选（union 不会出现） | 0 | 0 | 0 | 0 | — |

- 全部 19 个阳性都在人审里（P1 17 + P2 2），两张阴性也全在 P1；**只是排序，不删队列**：P1 先看，P2 可低优/抽查。P1 中仍 8 个阴性（reagent 标签/历史照片/清理中 等），提示复核者优先核对「标签是否可读、是否储存场景、是否清理/历史照片」。
- 未声称省掉多少审阅量；32 条仍全部 human，没有把任何阴性从队列里丢掉。

## 4. 边界
- 全部 r785 回溯；v3.0 是同一 71 图上的另一提示词，不是独立集；r831 门已在 r785 上设计，外推只说明「对 v3 的 reagent−label 型 FP 无效」。
- 文件：`validate_gate_on_v3_r832.py`、`gated_v3_r831.csv`、`gate_transfer_v3_r832.json`、`triage_r832.py`、`triage_human_queue_r832.json`、`_v3_autofp_dump_r832.txt`、`_human_queue_r832.txt`、`_transfer_v3_r832.log`、`_triage_r832.log`。r831 产物未动。
