# dev shadow 参考标签来源审计（round677）

- 日期：2026-12-19 07:05；范围：夜间 task-52 真实dev shadow（8图：4 real_ehs_clear_verified positive +4 normal30 normal）所用参考来源核对。
- 只读报告，不改标签/不重跑API/不碰blind_v1。

## 1. normal30 的4张正常参考：**用户确认正常（强dev参考）**

`reports/risk_parallel/normal30_secondopinion_labels.csv`：**30行，全部 `risk_type=normal`、`severity=normal`、`evidence=用户确认正常`、`split=clean_real_normal`**；notes 为“用户最终判定 C001-C024 全部正常”/“用户判定 C025-C048 全部正常”。
- commons_006 / commons_016 / commons_021 / commons_042 都在这30行里，均为用户最终判定 normal。
- 因此旧报告 `normal30_final2` / `normal30_secondopinion` 的 results：
  - commons_006: `ppe_missing confirmed` + `food_or_drink confirmed`（另 spill rejected）
  - commons_016: `spill_or_obstruction confirmed ×2`
  - commons_021: `reagent_management uncertain ×3`（plus rejected）
  - commons_042: 仅 rejected
  **这些是旧管线对用户确认正常图的误报，不是标签不可靠/冲突。**
- 结论修正：B1f 在4张 normal 上 **4/4 出 reagent_management 候选**，相对用户确认正常标签是 **4个假阳性**（帧级 FP 候选率 4/4；不能当准确率/FPR统计，但方向明确）。B1h 在这4张 0候选更接近用户 normal 标签，但其正例也0/4且全 cls checked_not_found、提示含缺陷；不能据此当整体改善。守护/网关仍要求候选→human/reentry，不直出 confirmed。

## 2. 4张正例参考：**来源标签，仍非用户确认/非金标**

`reports/risk_parallel/real_ehs_clear_verified_labels.csv` / `real_ehs_clear_expanded_labels.csv` 四行：
- ehs_003_nefu_20240914_p03_004 → reagent_management（evidence 化学品混放/未按配伍禁忌分类存储）
- ehs_028_nefu_20250929_p03_003 → flammable_near_heat（evidence 加热设备周边堆放纸箱等易燃物）
- ehs_014_nefu_20240914_p04_018 → food_or_drink（evidence 实验室内有饮食行为）
- ehs_044_bucea_2025_p06_022 → spill_or_obstruction（evidence 纸箱堆放阻塞门口/通道）
四行 notes 均为 **“图内可验证；来源标签待用户确认；<来源URL>”**；split=`real_ehs_clear_expanded`。
→ 仅可称“参考风险类型/来源标签”，**不是用户确认金标**；B1f 命中1/4、B1h命中0/4只是相对来源标签的 informational 对比，不能用“真实漏报”定论；需要用户确认正例标签/或盲测才能算召回。

## 3. 修正后的统一口径

| 组 | 参考性质 | B1f 候选 | B1h 候选 | 能说什么 |
|---|---|---|---|---|
| 4张normal30 | **用户最终判定正常**（30行全部 normal；C001-C048） | 4/4 有候选（全 reagent_management） | 0/4 | B1f 对用户确认正常图有4个候选FP（不是参考冲突）；B1h 正常候选0但正例全灭+checked_not_found，不等于质量好 |
| 4张dev正例 | **来源标签，待用户确认/非金标** | 命中参考类1/4 | 0/4 | 仅方向性；正例标签未人工确认，不能算真实召回/漏报 |

- 夜间 summary/wakeup brief 中“参考冲突非金标”的表述需按此修正：**normal参考是用户确认正常（更硬）；positive参考才是来源标签待确认**。
- 旧 normal30 报告里 commons006/016 的 confirmed 应视为旧管线FP证据，而不是normals有争议。
- 下一步（需用户）：确认4张正例来源标签（是否风险类型/是否正例）；如要正式FPR/召回，走blind_v2双标冻结，绝不拿本小样本当验收。


## 4. 旧 normal30 报告的 confirmed FP 样本（round679 只读核查）

对 `reports/risk_parallel/normal30_final2/multi/*_report.json` 逐份检查 status=confirmed：
- **4 张**（与 metrics `false_positive_samples=4` 一致）：
  - `commons_006`：`ppe_missing RR-PPE-MISSING-001 confirmed` + `food_or_drink RR-FOOD-LAB-001 confirmed`
  - `commons_011`：`food_or_drink RR-FOOD-LAB-001 confirmed`
  - `commons_016`：`spill_or_obstruction RR-SPILL-OBSTRUCTION-001 confirmed` ×2
  - `commons_035`：`ppe_missing RR-PPE-MISSING-001 confirmed`
- `normal30_secondopinion` confirmed 正常帧 **3 张**：commons_006、commons_011、commons_016（与 `false_positive_samples=3` 一致）。
- 这30张在 `normal30_secondopinion_labels.csv` 全部 `risk_type=normal/evidence=用户确认正常` → 上述 confirmed 全是**旧管线在用户确认正常图上的误报**。
- 夜间 dev shadow 的4张 normal（006/016/021/042）包含其中 **2 张旧FP**（006/016）；B1f 在4/4 normal 又全出 reagent candidate = 新的4个候选级FP；B1h 0/4，但正例0/4+全checked_not_found，不可称质量提升。
- 这纠正了“normal参考冲突/非金标”的旧表述：**normal参考是用户确认正常（dev强参考，仍非独立盲测金标）；正例来源标签才待用户确认**。
