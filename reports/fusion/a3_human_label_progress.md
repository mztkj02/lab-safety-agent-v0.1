# A3 人工标注进度（用户微信，2026-12-19 12:19）

## 当前进度

- 用户已回 **#01–#15**（15/45）；**#16–#45 仍空白**。
- 实际标注存储：`reports/fusion/a3_labeling_filled.csv`（45行；#01–#15填人工条目，#16–#45保持空白模板）；`a3_labeling_template.csv` 仍为空模板（由脚本重生成，不覆盖）。
- 原始回复留档：`a3_labeling_user_replies.md`（逐字记录）。标注者 `user_wechat`；性质：**非盲 dev 人工初标，未双标/未仲裁，不是独立盲测金标**。

## 录入结果（不代猜）

| # | image_id | 容器数 | 热源数 | 活性热源 | 标签可见 | 说明 |
|---|---|---:|---:|---|---|---|
| #01 | ehs_001 | 8 | 0 | false | some | 用户原话照录 |
| #02 | ehs_002 | unknown | 0 | false | some | “非常多”未给数值 → unknown + 原话 |
| #03 | ehs_003 | 16 | 0 | false | some | 照录 |
| #04 | ehs_004 | unknown | — | — | — | “僅僅只有一個器材，我不知道能不能算容器”；其余未提供 |
| #05 | ehs_005 | unknown | 0 | false | none | “非常多”→unknown |
| #06 | ehs_006 | unknown | 1 | false | some | 用户“4（？）”不确定 → unknown+原话 |
| #07 | ehs_007 | unknown | 0 | false | some | “非常多”→unknown |
| #08 | ehs_008 | 0 | 1 | true | all | 照录 |
| #09 | ehs_009 | 0 | 0 | false | none | 原话如此（container=0） |
| #10 | ehs_010 | 3 | 1 | false | all | 照录 |
| #11 | ehs_011 | 0 | 0 | false | all | 原话如此（container=0） |
| #12 | ehs_012 | unknown | 0 | false | some | “很多”→unknown |
| #13 | ehs_013 | unknown | 0 | false | some | “很多”→unknown |
| #14 | ehs_014 | 4 | 0 | false | some | 照录 |
| #15 | ehs_015 | — | — | — | — | “人無遮擋”不是A3四字段；仅notes记录，其余留空 |

- 数值容器数7行（#01,#03,#08,#09,#10,#11,#14）；`unknown` 7行（#02,#04,#05,#06,#07,#12,#13）；#15全空。
- 待用户可补（不影响先继续标 #16–#45）：
  - “非常多/很多”用户已补充：“屏幕内出现的挺多，可能大概10个以上（估计）”，已记#02/#05/#07/#12/#13 notes；`container_count_gt`仍unknown（**估计值不当精确GT**；要进精确召回分母需确切计数，或另行约定下限估计口径）。
  - #04 那1个器材算不算容器？如算，容器数=1；否则0；另可补热源/活性/标签字段；
  - #06 “4（？）”确认是4还是unknown；热源1/否/some已按原话记；
  - #15 如需，补四字段（容器数/热源数/活性/标签可见）；
  - #09/#11 container=0但标签可见性给none/all，按原话存，不推断；若需可复核（无容器时该字段可留unknown）。

## 部分评估（仅验证链路；**不是A3召回结论**）

- 现有 A3 baseline 只跑了10张（真实EHS `ehs_001/005/017/027/033/037` + 4合成），#01–#15中**只有#01(ehs_001)、#05(ehs_005)**在该基线内。
- 容器数值重叠仅 **#01 (gt=8)**：`lab_items_yolo` pred0 → TP0/FP0/**FN8**；COCO代理 pred2 → **TP2/FP0/FN6**（precision1.0、recall0.25 仅此1张，不可当A3整体）。`#05` 容器unknown → 不参与容器分母；#03/#08/#09/#10/#11/#14等数值行因基线未跑该图 → 列 `images_not_in_baseline` 跳过（**不按漏检计**）。
- 热源：基线内 #01/#05 用户gt均0、lab pred0 → TP0/FN0（无正例，指标无信息量）；**active heat基线无输出，未评测**。
- **修复的 evaluator bug**：旧 `_scores` 对不在baseline的标注图按 pred=0 算成漏检；现已只评pred_map存在的图并在返回中列 `images_not_in_baseline`；`tests/test_a3_container_eval.py` 新增覆盖，**4 passed**。旧 partial JSON 已重算修正，不可引用旧值。
- 结果文件：`reports/fusion/a3_container_recall_eval_partial.json`（当前标签15行、基线内容器1张；仅链路验证）。全量回归当前应用：见 POST_RELEASE。

## 下一步

1. 用户继续回 #16–#45（推荐文字格式同前）；我们逐条原话录入并保留日志；不确定/未提供不代猜。
2. 标注足够后，补跑 A3 baseline 的 `lab_items_yolo`/COCO代理/OCR 在所有已标图（零 API、本地权重；注意内存）→ 才有真实分母的容器/热源召回；不要拿当前1张当结论。
3. 若要把 #04/#06/“很多”纳入分母，请用户确认；否则保持unknown并在评估时跳过。


## Round709补跑：13张含数值标签图的三lane与真实部分评估（零API，不改阈值）

- 脚本 `scripts/a3_labeled_lane_eval.py`（复用原基线 lane 默认conf；`A3_MIN_AVAIL_GB=1.0`，blocks=0；avail start1.80GB）：对 **#01–#03、#05–#14 共13张**（容器或热源至少有数值标签的图；#04/#15无数值/未参与）补跑 `lab_items_yolo` / `yolo11n COCO proxy` / RapidOCR。输出 `a3_labeled_lanes_13.json`、`a3_labeled_scene_eval_15.json/.md`。
- **容器7个数值标签**（#01/#03/#08/#09/#10/#11/#14；#05/#02/#07/#12/#13为unknown不计；#04/#15空）：
  - `lab_items_yolo`：**TP3 / FP0 / FN28 → Precision1.0，Recall 0.0968 (9.68%)，F1 0.1765**。逐图：ehs001 gt8 pred0（FN8）；ehs003 gt16 pred3（TP3/FN13）；ehs008 gt0 pred0；ehs009 gt0 pred0；ehs010 gt3 pred0（FN3）；ehs011 gt0 pred0；ehs014 gt4 pred0（FN4）。
  - `yolo11n COCO proxy`：**TP18 / FP0 / FN13 → Precision1.0，Recall 0.5806 (58.06%)，F1 0.7347**。逐图：ehs001 gt8 pred2（TP2/FN6）；ehs003 gt16 pred13（TP13/FN3）；ehs008/009/011 gt0 pred0；ehs010 gt3 pred0（FN3）；ehs014 gt4 pred3（TP3/FN1）。
  - RapidOCR等其它lane：见JSON/其文本结果（试剂关键词未新增有效；非容器主指标）。
- **热源13个数值标签**（#01/#02/#03/#05/#06/#07/#08/#09/#10/#11/#12/#13/#14；用户gt正例3张：ehs006/ehs008/ehs010各1个）：`lab_items_yolo` **TP0 / FP0 / FN3 → Recall 0.0**（3个热源正例全漏）；其余10张gt0 pred0；`COCO proxy`仅为容器代理不能作热源预测（未计热源）；**active heat：用户#08标true、#06/#10标false、其余false；基线无active输出→未评测**。
- **口径**：这是用户微信确认数值标签（#01–#15非盲dev初标、未双标/未仲裁）上的**金额/场景计数级**coarse评估（TP=min(pred,gt)），**不是bbox IoU/定位准确率，也不是全45张/整体A3验收**；`unknown`不计入精确分母。数值显示：`lab_items_yolo`只有9.68%场景计数召回，COCO代理58.06%，热源0%；只能说明现有本地检测器在这批真实EHS图上远不够。
- 之前仅基于旧A3基线10张的“容器仅ehs001 n1”部分结果已被本13张补跑覆盖；旧 `a3_container_recall_eval_partial.json`保留作历史，引用请用新 `a3_labeled_scene_eval_15.json`。未调阈值/未训练/未碰blind_v1。


## Round712：用户补完 #16–#45（45/45）；43张数值图全量重跑——**正式部分评估（场景计数粗评，非验收）**

- 用户微信原文：#16–#45共30行；其中7行容器数为≈近似估计（#17≈10、#23≈37、#26≈5、#33≈15、#34≈3、#35≈55、#39≈12），按整数录入但 `annotation_status=approx_user_wechat`、notes注明近似非精确；其余数字/是/否/部分可見/全部可見/全不可見照录（映射为 some/all/none 与 true/false）。原始全部文本在 `a3_labeling_user_replies.md`。
- 覆盖：**45/45行已填**；容器数值 **37行**（含7行≈估计）/ unknown 7行 / 空1行(#15)；热源数值 **43行**（#04,#15空；含≈行同样计入）；active heat：仅 #43 标 true（3热源），#33/#34/#35/#39 有热源但用户标否；#08标true，其余否；基线无active输出→仍未评测。
- 数值行43张（除#04/#15）全部本地lane补跑：`scripts/a3_labeled_lane_eval.py`，env A3_MIN_AVAIL_GB=1.0，**blocks=0**；avail start3.44GB；产物 `a3_labeled_lanes_43.json`、`a3_labeled_scene_eval_45.json/.md`。旧#01–#15 13张结果保留在 `_13/_15` 历史文件。
- **容器（n=37数值图，含7行≈估计；总GT容器数=TP12+FN229=241；2个FP在gt=0图、不计入GT——误写243已按per_image核对修正；GT含≈估计）**：
  - `lab_items_yolo`：**TP12 / FP2 / FN229 → P0.8571 / R0.0498（4.98%）/ F1 0.0941**。TP来自 ehs003(3/16)、ehs028(1/3)、ehs033(2/15)、ehs035(4/55)、ehs045(2/2)；FP2为 ehs020、ehs038各1（gt0）；其余大多数0检出。
  - `yolo11n COCO proxy`：**TP86 / FP1 / FN155 → P0.9885 / R0.3568（35.68%）/ F1 0.5244**。多张图部分命中（如 ehs016 9/12、ehs023 11/37、ehs024 12/12、ehs033 9/15、ehs039 3/12等）；FP1为ehs045多1；缺检仍大（尤其大数量瓶柜）。
  - 场景计数粗评（TP=min(pred,gt)），**不是对象级bbox IoU/mAP**；近似GT计入会带来误差；用户单标非双标、非盲测、非验收。
- **热源（n=43数值图；GT正例总计10个，分布在ehs006/008/010/033/034/035/039/043等）**：`lab_items_yolo` **TP0 / FP0 / FN10 → R0.0**，全部漏检；active heat未评测。COCO proxy仅容器代理未计热源。
- 结论（仅此部分分母）：真实EHS容器场景计数召回 lab_items仅~5%、COCO代理~36%；热源0%；现有本地检测器远不足。**重复：非整体A3验收、非mAP≥90%、非漏报<10%；approx GT与场景粗评限制明确。**
