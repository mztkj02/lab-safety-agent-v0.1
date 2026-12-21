# risk-recall 常驻线 · 冻结交接（r872，2026-12-21 14:20 Asia/Shanghai）

> 用途：给 lead/最终报告一个入口——全部 risk-recall 数字、对应文件、口径与证据边界，一页看完。
> 本文件只写 `reports/fusion/resident_optimizer/risk_recall/`；不改主线、不 commit。全部 **r785 回溯调试，非独立验收**。

## 0. 一句话
VLM 风险**保守漏报** r785 回溯从 v2 **12/31=38.7%** → 双 prompt 并集 **3/31=9.68%** → 高分辨率 3×3 切片二次复核 + gated zoom **2/31=6.45%（阴性自动FP 13/40）**，且 gated zoom 重复调用可复现（replicate 仍 2/31、13/40）。
**但没有任何独立 risk gold**（r801、r853 都是已用模型池、无 GT）→ 不能写「达标/验收通过」，整体仍 NO-GO。

## 1. 数字总览（独立重算 vs 存档：全部一致，见 `audit_r872.json`）
| 方案 | 保守漏报 | 漏报率 | 阴性自动FP | gap | 预测文件 |
|---|---:|---:|---:|---:|---|
| v2（DS mainpath 基线） | 12/31 | 38.71% | 18/40 | 0 | `reports/fusion/vlm_mainpath_v2_r788/ds_predictions_r785.csv` |
| v3 | 5/31 | 16.13% | 18/40 | 1 | `v3_predictions_r785.csv` |
| v3.1 | 4/31 | 12.90% | 9/40 | 0 | `v31_predictions_r785.csv` |
| v3.2 | 4/31 | 12.90% | 12/40 | 0 | `v32_predictions_r785.csv` |
| **v3.1∪v3.2 union** | **3/31** | **9.68%** | 13/40 | 0 | `v312_union_predictions_r785_statusfilled.csv` |
| union + zoom any-tile（r833） | 2/31 | 6.45% | 15/40 | 0 | `zoom_r833/predictions_r785_union_plus_zoom_r833.csv` |
| **union + zoom gated（r834，推荐候选）** | **2/31** | **6.45%** | **13/40** | 0 | `zoom_r834/predictions_r785_union_plus_zoom_gated_r834.csv` |
| gated zoom replicate（r839，同规则） | 2/31 | 6.45% | 13/40 | 0 | `zoom_r839/predictions_r785_gated_r839_r839.csv` |
| gated max-vote（r833∪r839，探索性） | 2/31 | 6.45% | 13/40 | 0 | `zoom_r839/predictions_r785_gated_r839_both.csv` |

- 复核命令（不调用模型）：`.venv\Scripts\python.exe -X utf8 reports/fusion/resident_optimizer/risk_recall/risk_recall_audit_r872.py` → 9 行逐项重算，`all_stored_match=True`（对 v2/v3/v3.1/v3.2/union/any-tile/gated834/gated839 的存档数字逐字段一致；max-vote 无存档仅重算）。
- ⚠ **status 契约修复（r880，感谢 fp-gate r840 发现）**：gated r834 / r839 的预测 CSV 原先写 `prediction_status='partial'`（丢了 statusfilled union 的 10 个 `yes`）→ 下游 r788 replay 会得到 auto 0/human42。**请改用 status 修复版**：`zoom_r834/predictions_r785_union_plus_zoom_gated_r834_statusfixed_r880.csv`、`zoom_r839/predictions_r785_gated_r839_statusfixed_r880.csv`（r834 的评分不变 2/31、FP13；status 分布恢复 yes10/partial32/no29）。详见 `ADDENDUM_r880_status_contract.md`；r840/r853 fresh 池 CSV 的 status 本来就保留 yes（无影响）。
- per-type（gated r834）：reagent 18/18 TP、heat 3/3、spill 6/6、packaging 3/5（recall .60）；FP：reagent 11、spill 8、packaging 4、heat 0。
- **统计不确定性（r900 `UNCERTAINTY_r900.md`，别把点估计当显著）**：gated zoom 2/31=6.45% 的 Wilson 95% CI **[1.79%, 20.72%]**（上限 >10%）；n=31，一个样本 = 3.2pp。union→gated 仅 1 个 discordant pair，**exact McNemar p=1.0 不显著**；v3.1→union p=1.0；v2→v3.1 p=0.0215。阴性自动 FP：union 13/40 → gated 13/40（0 变化，p=1.0）；任何「显著优于」的说法都不要写。
- 剩余 2 漏：`labshield_082_head`（小烧杯口沿，低证据边界）、`epaextra_002`（低清旋转、依赖 caption 外部知识）。

## 2. gated zoom 是什么（冻结的二次复核层）
- r833 预注册 `zoom_recheck_r833_prereg.md`：原图 3×3 重叠切片（0.4W×0.4H 居中步长）LANCZOS 放大到最长边 ~1024px（q90），
  每片用**短复核 prompt**（只查 spill / packaging；逐字在 prereg §4）；模型 DS V4.1 Flash latest，`reasoning_effort=off`、`temp=0`、`max_tokens=700`；
  71×9=639 次调用（r833 首跑 630+smoke9；r839 replicate 639）。any-tile：某类 ≥1 片 suspect → 该类为 zoom flag。
- r834 预注册 `zoom_gate_r834_prereg.md`（**gated**）：**union 非空** → `final = union_types ∪ zoom_flags`；**union 为空** → 不并回，只写 `zoom_review_note` 建议人审。
  - r833 any-tile（不设门）救回 `labshield_164_head`(spill) 但新增 2 阴性 FP：`extheat_007`（白台面旧水渍环）、`epa_mercury_jars_above_sink`（红漆台面磨损反光）——两者 union 预测均为空。
  - r834 gated：仍 2/31，FP 回 13/40，hit→miss 0，gap 0，阳性新增错标 0；实际只并回 1 个：`labshield_164_head`→spill。
- r839 预注册 `zoom_stability_r839_prereg.md`：同配置再跑一遍 639 次 → **仍 2/31、FP 13/40、gap 0**；164 两次都是同一片 `r2c0`；spill any-tile flags 两跑完全一致（11/71，κ=1.0）；
  packaging flags 不稳（r833 1/71，r839 2/71，κ=0.66：多出 `labshield_082_head` 1 片 r1c1 suspect；因 union 为空被门挡，分数不变）。
- 关键限制：r833/r834/r839 都在**同一 r785** 上看过残样后设计 → 高度过拟合风险；gated 门只在 2 个负样本上起作用（n=2）。**不是独立验收。**

## 3. 两个已用池上的冻结应用（无 gold → 只描述，无任何漏报/FP 数字）
| 池 | 时间/状态 | 我们做了什么 | union 阳性 | gated zoom 后 | 文件 |
|---|---|---|---:|---:|---|
| r801 fresh60（60 张；**已 dirty，r848**） | r840（10:15–10:25） | 读别人 r835 的 DS v3.1/v3.2；冻结 gated zoom | 29/60 | 29/60（spill 2→6；4 个 reagent 阳性加 spill：fresh_014/021/030/048；fresh_054 仅 review_note） | `fresh60_zoom_r840_score.py`、`fresh60_zoom_r840/`（`report_r840.md`,`summary_r840.json`,`predictions_final_fresh60_gatedzoom_r840.csv`） |
| r853 fresh60b（60 张；**12:17 后已用，r866**） | r857–r859（12:17–12:30） | **自己先预注册再跑**：v3.1+v3.2 盲评 120 次 + zoom 540 片 | **40/60**（packaging35, reagent22, spill14, heat2） | **40/60（0 added）**；zoom flag spill3/60、packaging2/60；freshb_004/freshb_047 仅 review_note | `fresh60b_risk_frozen_r857_prereg.md`、`fresh60b_risk_r853run.py`、`fresh60b_risk_r857/`、`fresh60b_zoom_r858/`、`fresh60b_union_gatedzoom_r859_score.py`、`fresh60b_r859/`（`report_r859.md`,`summary_r859.json`,`predictions_final_fresh60b_r859.csv`） |

- r853 细节：v3.1 阳性 25/60（partial24/yes1/no35），v3.2 阳性 39/60（partial38/yes2/no20）——v3.2 在 r853 上非常激进，packaging 35/60；r785 union 的 packaging 只有 7/71。r853 是按玻璃器皿/瓶管/热源类别采的池（52 container+8 heat），可能是类别分布 + v3.2 宽松口沿句造成大量 packaging partial。**无 gold 不能判对错**。
- r853 冻结 zoom 对 union 阳性新增并回 **0 个**（5 个 flag 中 3 个 union 已含对应类型；2 个 union 为空仅 review）→ gated zoom 在 r853 上「没并回任何东西」；这是它在 r785 之外泛化性的第一手负面信号（不是分数）。
- **r895 一致性诊断**（`zoom_consistency_r895.md`，无 gold）：严格 zoom 也标为 suspect 的 union 阳性比例：r785 spill 8/13、packaging 1/7；**r853 spill 1/14、packaging 2/35** → r853 的 union 阳性（尤其 v3.2 packaging 35/60）很可能有大量误报；r853 的 40/60 不能当召回证据。等独立 GT 时先看 FP/精确率；不要据此现在改阈值。
- r853 身份：r863 EXIF 无损剥离后 manifest sha 从 `7692d220…` 变 `a4c0ecc3…`（20 张改字节、像素逐位一致；`original_sha256` 保留，见 data-license r866）。我的 r857 预测用的是剥离前读到的同一像素原图 → 预测与现图仍对应；prereg 里记的旧 sha 只作历史。

## 4. 证据边界（不许越线）
- 所有「漏报 x%」只在 r785（71 张 / 31 阳性 gold）上成立，r785 已参与 v3/v3.1/v3.2/zoom 的措辞设计与残样分析 → **回溯调试，不是独立验收，也不是盲测**。
- r801 fresh60、r853 fresh60b **都没有 risk gold**；DS 预测、Kimi 预测、DS↔Kimi 一致性、zoom flag 全是模型输出，**不是 GT**；r853 现在也已用于 fp-gate 影子检验（r866 ledger）→ 不再是 untouched。
- 无干净未用池（data-license r866：手里没有未使用的 60 张池）。要硬线验收必须另采新池并先冻结 manifest+协议，或取独立人工 GT/验收方。
- 未打印/未写任何 key；未 commit；未改主线文件或 r801/r853 的池文件。

## 5. 接下来（按优先级）
1. **独立 risk GT 是唯一卡点**：对 r853 的冻结预测（`fresh60b_r859/predictions_final_fresh60b_r859.csv`）用独立人审/预注册共识标注后，直接 `scripts/evaluate_holdout_r777.score` 评分（注意 r853 玻璃器皿池的 prevalence 与 r785 不同，FP/精确率可能比漏报更关键）。r853 已被预测，不能用于调参。
2. 若另采新池：先预注册冻结协议（可直接复用 `fresh60b_risk_frozen_r857_prereg.md` 的 v3.1+v3.2+zoom 流程与参数），再调用、再标注。
3. 不再堆 prompt 打 082/002；082 记为「低证据 gold / 标注边界」，002 需更高清原图/来源元数据。
4. 是否把 gated zoom 作为正式二次复核层由 lead 裁（flow_integration 已有 e2e union+zoom r834 回放）；本线不改主线。

## 6. 本轮（r872）新增
- `risk_recall_audit_r872.py`（独立重算，不调模型）、`audit_r872.json`、本文件。
