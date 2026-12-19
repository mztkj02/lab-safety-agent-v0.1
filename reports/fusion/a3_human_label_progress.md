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
