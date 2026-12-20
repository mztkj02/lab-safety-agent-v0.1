# r775 heat8 — Kimi Code 第三家族独立复核

- **Reviewer:** Kimi K3.1 Pro (Kimi Code)
- **Role:** `r775_heat_third_family_opinion`
- **范围：** 仅 `extheat_004,007,013,015,016,017,029,034`；逐张查看 manifest 指定的原图。
- **口径：** 3B = active heat（含刚熄灭 ≤15 s）+ 独立明确易燃物 + 同台面 ≤50 cm；r773 豁免 PPE missing。
- **独立性：** 未读取 Lead 首筛、DS 二票/三票或裁决报告。
- **visual_status：** `yes` = 原图足以判断 active heat；`partial` = 有潜在热源但静态图不能确认 active；`no` = 不支持有效热源复核。

## 逐图结论

| sample_id | visual_status | active_heat | risk_types (core7) | confidence | 原图证据与理由 |
|---|---|---|---|---:|---|
| extheat_004 | yes | yes | `reagent_management` | 0.95 | 本生灯蓝色火焰直接可见；近处半透明塑料试剂/洗瓶无可见标签。烧杯内橙色液体无法仅凭画面确认为易燃物，故不标 `flammable_near_heat`。 |
| extheat_007 | partial | uncertain | 无 | 0.82 | 蒸馏瓶置于蓝色电加热套，控制器已连接；但无沸腾、冷凝液、发热辉光或可辨 heat-on 指示，不能确认 active；也未建立 ≤50 cm 内独立明确易燃物。 |
| extheat_013 | yes | yes | 无 | 0.90 | 回流瓶位于加热套/磁力加热搅拌器上，显示屏及绿色 heat/stir 指示亮起，冷凝管有冷凝液。附近橙色液体小槽和软管不是独立明确易燃物。 |
| extheat_015 | partial | uncertain | `reagent_management` | 0.88 | 可见蒸馏装置及加热搅拌器，但静态图无明确沸腾或可辨 heat-on 状态。近处棕色试剂瓶插白色漏斗、无可读标签；内容物无法仅凭画面确认为易燃物。 |
| extheat_016 | yes | yes | 无 | 0.88 | 温度计液柱处于较高读数，冷凝侧玻璃器有密集液滴，支持正在加热蒸馏。瓶内物属于受热系统，不是独立易燃物；未见其他明确易燃物。 |
| extheat_017 | partial | uncertain | 无 | 0.80 | 烧瓶置于加热套且电源线连接，底部有橙色内容物/辉光；静态图无法区分发热体与橙色液体或反光，也无明确沸腾/冷凝，故 active 不确定。 |
| extheat_029 | yes | yes | 无 | 0.94 | 左侧热浴中的烧瓶有密集气泡，右侧冷凝器见液滴，支持正在加热蒸馏；可见液体均在装置内，无独立明确易燃物。 |
| extheat_034 | yes | yes | `flammable_near_heat` | 0.93 | 九个开口罐均有直接可见彩色火焰，且直接放在可识别的木纹板上；木板是独立可燃物，同台面、距离近零，满足 3B 全部视觉条件。 |

## 汇总

- **visual_status：** yes 5；partial 3；no 0。
- **active_heat：** yes 5；uncertain 3；no 0。
- **core7 命中：** `reagent_management` 2（004、015）；`flammable_near_heat` 1（034）；其余五类及已豁免的 `ppe_missing` 均为 0。
- **有 core7 风险的图片：** 3/8。
- **out_of_scope：** 8 张均为空。

**Limits:** third-family opinion; independent; not gold; not acceptance.
