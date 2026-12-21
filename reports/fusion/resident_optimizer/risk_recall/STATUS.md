# risk-recall STATUS（常驻·风险漏报）

> 2026-12-21 14:20 更新（… → r857–r859 → **r872 对账+冻结交接**）。只写 `reports/fusion/resident_optimizer/risk_recall/`。r785 数字全是回溯调试，**非独立验收**。

## 最新（r872，14:15–14:20）：独立重算对账 + 冻结交接（无模型调用）
- `risk_recall_audit_r872.py`：对 9 个方案（v2→gated r839→max-vote）用 `evaluate_holdout_r777.score` + r785 gold 从预测 CSV **逐项重算**并与存档 JSON 比对 → **all_stored_match=True**（8 个有存档的全一致；max-vote 仅重算），gap/abstain 也一致。表见 `HANDOFF_RISK_RECALL_r872.md` §1。
- `HANDOFF_RISK_RECALL_r872.md`：一页交接（数字表、gated zoom 是什么/证据边界/两个已用池的冻结应用/下一步），给 lead 最终报告入口。
- 状态确认（14:15 读 data-license r866）：**r853 也已用**（我 r857 + fp-gate 影子）→ data-license 手里**没有未用池**；r801/r853 均无 risk gold。硬线仍未达，**NO-GO**；只有 r785 回溯的 gated zoom 2/31=6.45%、FP13/40（replicate 一致）。
- 另记：r863 EXIF 剥离后 r853 manifest sha 变 `a4c0ecc3…`（旧 `7692d220…`；20 张改字节、像素逐位一致）→ 我的预测基于同一像素，预测仍对应现图；r872 的 r853 descriptive 计数 40/60 与 r859 一致。
- 产物：`risk_recall_audit_r872.py`、`audit_r872.json`、`HANDOFF_RISK_RECALL_r872.md`。未改主线、未 commit。

## （r857–r859，12:17–12:30）：全新未用池 fresh60b（r853）上**冻结**应用 risk 流水线（v3.1+v3.2 → union → gated zoom）
- 背景：data-license r848 更正 **r801 fresh60 已被用于模型探索、不再是 blind**（我的 r840 只是探索性应用，不称验证）；data-license r853 12:00 新采 **fresh60b = `data/real_ehs_fresh_test_r853`（60 张 freshb_001..060，干净许可，与 r785/r786/r801 SHA 交集 0，未被任何模型碰过）**。本轮改用它；**只读，未改 r853 任何文件**。
- 预注册 `fresh60b_risk_frozen_r857_prereg.md`（先冻结再跑）：prompt 正文 = `prompt_v31_blind_only_r816.md` / `prompt_v32_blind_only_r822.md` 逐字 + 固定一句 wrapper；模型 CommandCode `deepseek/deepseek-v4.1-flash` latest，`reasoning_effort=off`、`temp=0`、`max_tokens=4096`；一张图一次请求、原 jpg 不缩放不裁剪；分片 20/20/20 × 2 prompt = **120 次调用**（8 workers，158.9s；119 次正式 + 1 次 smoke，**120/120 成功、0 错**；usage 正式 119 次 prompt 450,289 / completion 112,565，smoke 3,331/1,261）。
- **v3.1 阳性 25/60**（partial24/yes1/no35）；**v3.2 阳性 39/60**（partial38/yes2/no20）。
  v31 类型 {packaging17, reagent13, spill1, heat1}；v32 类型 {packaging35, reagent21, spill14, heat2}。
- **union 阳性 40/60**，类型 {packaging35, reagent22, spill14, heat2}，status {yes2, partial38, no20}。
- 冻结 zoom（`zoom_recheck_r833.py --outdir fresh60b_zoom_r858 --manifest r853 manifest`；540 片全解析、1 次 HTTP/1 次 parse 重试后成功、0 错、159.4s、10 workers）：**spill 3/60、packaging 2/60**；**冻结门后没有并回任何样本（0 added）**——5 个 flag 3 个 union 已含对应类型（freshb_003 spill、freshb_018 packaging、freshb_049 packaging），另 2 个仅 review_note：**freshb_004、freshb_047**（union 空，证据均为「台面亮白高光不规则水膜」）。
- **final 阳性 40/60**，类型同 union {packaging35, reagent22, spill14, heat2}，status {yes2, partial38, no20}。**无 gold → 无漏报/召回/FP 数字；非验收**。r853 现在是「已用预测池」，不得在其上调参。
- 分布观察（只记）：union 阳性率 r785 42/71(59%)、r801 29/60(48%)、**r853 40/60(67%)**，且 r853 的 packaging 35/60 远高于 r785 union 的 packaging 7/71 — r853 是按玻璃器皿/瓶管/热源类别采的池（52 container+8 heat），可能是 glassware 多 + v3.2 宽松口沿句导致大量 packaging partial。**无 gold 不能判对错**；未来 GT 出来后 FP/精确率可能比漏报更关键。
- 产物：`fresh60b_risk_frozen_r857_prereg.md`、`fresh60b_risk_r853run.py`、`fresh60b_risk_r857/{risk_v31_part1..3.json, risk_v32_part1..3.json, run_stats_fresh60b_r857.json, run_stats_smoke_1call.json}`、`fresh60b_zoom_r858/`（tiles/results/run_stats）、`fresh60b_union_gatedzoom_r859_score.py`、`fresh60b_r859/{report_r859.md, summary_r859.json, predictions_final_fresh60b_r859.csv}`、`fresh60b_risk_r857_run_log.txt`、`fresh60b_zoom_r858_run_log.txt`。
- 下一步：等 r853 的独立 risk GT（人审或预注册共识）；拿到后 `evaluate_holdout_r777.score` 口径直接评分这份冻结预测。不要因为 r853 上 packaging 多就回头改 v3.2 —— 要改只能用 r785 回溯/新池。

## 前一轮（r840，10:15–10:25）：把冻结的 gated zoom 原样应用到 fresh60（无 gold → 只描述）
- 预注册 `fresh60_zoom_apply_r840_prereg.md`。只读 `data/real_ehs_fresh_test_r801`（60 张）与别人的 `reports/fusion/fresh60_r835/risk_v31/v32_part{1..3}.json`（60/60 完整）；**未改它们**。
- union（v3.1∪v3.2 类型并集 + 原 status 回填）规则先在 r785 statusfilled 上复算：71 行 **0 mismatch**；fresh60 union **阳性 29/60**，类型 {reagent 20, packaging 5, heat 4, spill 2}，status {yes 4, partial 25, no 31} —— 与 r842 SUMMARY（29/60、reagent20/packaging5/heat4/spill2）一致。
- 冻结 zoom 复核（r833 原 prompt/切片/参数，`zoom_recheck_r833.py --outdir fresh60_zoom_r840 --manifest data/real_ehs_fresh_test_r801/manifest.json`）：60×9=**540 片全部解析成功**（541 次调用，1 次瞬时 HTTP 重试后成功，0 错；prompt 482,715 / completion 45,421 tokens；184.9s，10 workers）；结果 `fresh60_zoom_r840/`。
- zoom any-tile flag：**spill 6/60、packaging 0/60**（r785 两跑：spill 11/71、packaging 1/71；只作描述对照）。
- 冻结门后：**并回 union 阳性的 4 个 → fresh_014、fresh_021、fresh_030、fresh_048 各加 spill_or_obstruction**（4 个原 union 都是 reagent）；**被门挡下仅 review_note 的 1 个 → fresh_054**（union 空；证据「烧杯外壁右侧透明液体沿杯壁向下流成不规则亮边水膜」）；fresh_011 union 本就含 spill。
- **final 阳性 29/60**，类型 {reagent 20, packaging 5, heat 4, **spill 6**}，status {yes 4, partial 25, no 31}。**fresh60 无 gold → 没有任何漏报/召回/FP 数字**；这不是验证，只是把冻结预测表提前备好：`fresh60_zoom_r840/predictions_final_fresh60_gatedzoom_r840.csv`（有 union_types / zoom_flags / zoom_added / zoom_review_note 列）。
- 观察（只记不改）：fresh60 上 zoom 给 4/29 阳性新增 spill，比 r785（1/31）多；因无 GT，是「补对」还是「新增误报」未知。fresh_054 的描述相当像自由液体但 union 为空 → 说明 r834 的「union 为空只 review」门会挡掉这类；下一轮若 GT 出来要单独看。
- 产物：`fresh60_zoom_apply_r840_prereg.md`、`fresh60_zoom_r840_score.py`、`fresh60_zoom_r840/{report_r840.md, summary_r840.json, predictions_*.csv, run_stats_fresh60_r840.json, tiles_manifest_fresh60_r840.json, results/*.json, tiles/}`、`fresh60_zoom_r840_run_log.txt`。

## 最新（r839，08:15–08:22）：gated zoom 的 test–retest 稳定性复测
- 预注册 `zoom_stability_r839_prereg.md`：**不改 prompt/切片/门/阈值**，把 r833 的 3×3 切片复核原样再跑一遍（新 639 次调用，10 workers，142.2s，prompt 556,920 / completion 53,125 tokens，**639/639 解析成功、0 错误**），存 `zoom_r839/`。
- 结果：**replicate 的 gated zoom 仍 2/31=6.45%，阴性自动FP 13/40，gap 0**（与 r833 原跑完全一致）；判据「也 2/31 且 FP≤14/40 且 164 再被标」→ **稳定**。
- `labshield_164_head` 在 replicate 里仍是 **1 片 `r2c0`** 报 spill suspect（两次同一片）；spill any-tile flags 两次**完全一致**（11 个样本、一致 69/71 是因为另 2 个是 clean 且两次都 clean → agree 1.0，κ=1.0）。
- packaging flag 不稳：r839 里 `labshield_082_head` 被 **1 片 r1c1** 报 packaging suspect（「口沿左上方不规则凹缺/参差断口」），r833 是 0 片；κ=0.66。因 r834 门「union 为空→不并回」，082 仍漏、分数不变；**这是下一轮可预注册的假设，本轮不改门**。
- 产物：`zoom_stability_r839_prereg.md`、`zoom_stability_r839_score.py`、`zoom_r839/report_stability_r839.md`、`zoom_r839/stability_score_r785.json`、`zoom_r839/predictions_r785_gated_r839_*.csv`、`zoom_r839/results/*.json`、`zoom_r839/tiles/`、`zoom_r839/run_stats_r833.json`、`zoom_r839_run_log.txt`。
- 判定：gated zoom 的 6.45% 在重复调用下可复现（同 r785 回溯，**仍非独立验收**）；关键是 spill 信号稳定，packaging 信号不稳。

## 前一轮（r833：高分辨率 3×3 切片二次复核）
- 不动主 prompt。预注册 `zoom_recheck_r833_prereg.md`：每张原图 3×3 重叠切片（0.4W×0.4H、步长居中）LANCZOS 放大到 ~1024px，用**只查 spill / packaging 的短复核 prompt**（预注册逐字）逐片判 suspect；any-tile 规则把 suspect 类型并回 v3.1∪v3.2 并集。
- 71 张 × 9 片 = 639 次 CommandCode `deepseek/deepseek-v4.1-flash`（latest，reasoning_effort=off，temp=0，max_tokens=700）；630 来自正式跑 + 9 次 smoke（risk_022），**630/630 解析成功、0 错误**；运行 139.5s（10 workers）；usage prompt 549,135 / completion 52,199 tokens。
- 评分：`scripts/evaluate_holdout_r777.py` 原样 import（`zoom_recheck_r833_score.py`）；并集基线 `v312_union_predictions_r785_statusfilled.csv` 未改。
- **结果（r785 回溯）**：并集 保守漏报 3/31=9.68%，阴性自动FP 13/40。
  → **并集 + zoom(any-tile)：保守漏报 2/31=6.45%，阴性自动FP 15/40（新增 2 个阴性：extheat_007、epa_mercury_jars_above_sink）**。
- 转移：hit→hit 28，**hit→miss 0**；**miss→hit 1 = `labshield_164_head`（spill；仅 r2c0 1 片 suspect）**；miss→miss 2 = `labshield_082_head`、`epaextra_002`。阳性补错标类型 0；gap 违规 0；阳性/负 abstain 0。
- per-type：spill TP 5→6（FP 8→10）；packaging 仍 TP3/FN2/FP4；reagent、heat 不变。
- 预注册判据（≤2/31 且新增阴性FP≤5）**满足** → 记为「值得继续做」，不是达标。
- 辅助：≥2 片同意 → 漏报 3/31、阴性FP 14/40（救不回 164，只丢 1 FP）；说明 164 证据很薄（1/9 片），边区。
- 082 的 9 片全是「口沿连续光滑 / 裁切失焦」→ 切片复核仍看不出崩边；002 9 片 0 suspect（低清旋转+依赖 caption）。**两漏没救回**。

## 本轮第二部分（r834：gated zoom，2026-12-21 07:45）
- 动机：r833 any-tile 救回 164 但新增 2 个阴性 FP（extheat_007 白台面旧水渍环、epa_mercury_jars_above_sink 红漆台面磨损反光）——**两者 union 预测都是 []**，而 164 的 union 已含 reagent（非空）。
- 预注册 `zoom_gate_r834_prereg.md`：**zoom 类型只在 union 已有 ≥1 core 风险时并回**；union 为空的样本不并回，只写 `zoom_review_note` 建议人审。
- 结果（r785 回溯，同一 r785 → 过拟合风险，非验收）：**保守漏报 2/31=6.45%，阴性自动FP 13/40（与 union 持平），hit→miss 0，gap 0，阳性新增错标 0**。
  - 与 union 配对：hit→hit 28，miss→hit 1 = labshield_164_head；miss→miss 2 = labshield_082_head、epaextra_002。
  - 与 any-tile 配对：FP→clean 2（extheat_007、epa_mercury_jars_above_sink 回到 clean）；clean→FP 0。
  - zoom 实际并回的只有 1 个：labshield_164_head → spill。honest note：门只作用在 2 个负样本上，样本量极小（n=2），泛化未验。
- 产物：`zoom_gate_r834_prereg.md`、`zoom_gate_r834_score.py`、`zoom_r834/report_r834.md`、`zoom_r834/score_gated_zoom_r785.json`、`zoom_r834/predictions_r785_union_plus_zoom_gated_r834.csv`（含 zoom_review_note）。
- 预注册判据全过（misses≤2、FP≤13、hit→miss 0、gap 0、额外错标 0）→ 记为 best retro candidate；**仍是 r785 回溯，不能 claim 达标**。

## 数字总览（r785 回溯）
| 方案 | 保守漏报 | 阴性自动FP | gap |
|---|---:|---:|---:|
| v2 | 12/31=38.7% | 18/40 | 0 |
| v3 | 5/31=16.1% | 18/40 | 1 |
| v3.1 | 4/31=12.9% | 9/40 | 0 |
| v3.2 | 4/31=12.9% | 12/40 | 0 |
| v3.1∪v3.2 | 3/31=9.68% | 13/40 | 0 |
| union + zoom any-tile（r833） | 2/31=6.45% | 15/40 | 0 |
| **union + zoom gated（r834，推荐候选）** | **2/31=6.45%** | **13/40** | **0** |
| union + zoom gated（r839 replicate，同规则） | 2/31=6.45% | 13/40 | 0 |

## 产物（本轮新增）
- `zoom_recheck_r833_prereg.md`（预注册/切片法/复核 prompt 逐字/判据）
- `zoom_recheck_r833.py`（切片+调用，增量落盘）、`zoom_recheck_r833_score.py`（聚合+评分）
- `zoom_r833/report_r833.md`、`zoom_r833/score_union_plus_zoom_r785.json`、`zoom_r833/agg_r833.json`
- `zoom_r833/predictions_r785_union_plus_zoom_r833.csv`（最终类型+status）、`zoom_r833/results/{sid}.json`（71份逐片原文）、`zoom_r833/tiles_manifest_r833.json`、`zoom_r833/tiles/`、`zoom_r833/run_stats_r833.json`
- `_probe_zoom_r833.py` + `_probe_zoom_r833/`（2 次可行性探针，非评测）、`_zoom_r833/`（164/082 放大裁剪图）

## 下一步
0. **（r859 后最新）** fresh60b（r853）的冻结 risk 预测已落盘（40/60 union 阳性，gated zoom 0 added）→ 等独立 risk GT 后用 `evaluate_holdout_r777.score` 评分；r853 已用预测，**不可在其上调参**。r801 fresh60 已 dirty（r848）。
1. **fresh 独立集复验**：`data/real_ehs_fresh_test_r801` 60 张仍**未标注**（data-license 说未标注）；另有别的流程在写 `reports/fusion/fresh60_r835/`（risk_v31/v32 盲评预测 + bbox，供给侧无 gold）→ **不要碰别人的 fresh60 产物**；有 GT 后才能预注册复验。
2. 剩余漏：`labshield_082_head`（小烧杯口沿；r833 9 片全判光滑，r839 replicate 有 1 片 r1c1 报 packaging suspect → 不稳，需先验证再谈放宽门）、`epaextra_002`（低清旋转、依赖 caption 外部知识 → 需更高清原图/来源元数据，不再堆 prompt）。packaging 3/5（recall .60）是唯一没改善的类；reagent 18/18、heat 3/3、spill 6/6。
3. 下一轮可预注册：「union 为空但 zoom packaging suspect」的门是否放宽（先在多次重复里验 082 的 flag 稳定性）；或直接在 fresh 集有 GT 后冻结评测。不要凭一次 r839 就改门。
4. 成本：zoom 复核 = 9× 调用（每次 639 次/71 图，约 60 万 token，~140s/10并发；两次共 1278 次按 API 计费）；仅效果候选，未做吞吐/成本评估。
5. 需 lead 决定：是否把 gated zoom 作为正式二次复核层合入主线（本轮只写本目录，未改任何主线文件/代码）。

## r840 之后的下一步（更新）
- **fresh60 的 risk gold 是当前唯一卡点**：冻结预测已备好（`fresh60_zoom_r840/predictions_final_fresh60_gatedzoom_r840.csv`），有 GT 后用 `evaluate_holdout_r777.score` 口径评分即可验「独立集漏报」。GT 需人审或预注册共识；**DS/Kimi 预测不能当 GT**。
- fresh60 zoom 给 4 个 reagent 阳性加 spill（fresh_014/021/030/048）+ fresh_054 仅 review —— 有 GT 后先看这 5 个对不对。

## Blocked
- 无。未改任何主线文件/共享代码/模型配置；未 commit；未打印 key。fresh60 无 gold → 无法出漏报数字。
