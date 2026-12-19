# Expansion incident A — Kimi first-pass vision screen (r768)

- Reviewer: `kimi-k3.1-pro`
- Role: `expansion_first_screen_incident_a`
- Selection: `data/real_ehs_expansion_r766/manifest.json` 中 `group == "incident"` 的前 59 条，保持 manifest 顺序。
- **仅为 AI 视觉首筛；不是 gold、不是人工标注、不是验收结果。** 候选独立 test 仍须去重、近重复检查与正式 holdout 声明。

## Summary

| 指标 | 数量 |
|---|---:|
| Reviewed | 59 |
| core7 = yes | 5 |
| core7 = partial | 2 |
| core7 = no | 52 |
| core7_positive_count（仅 yes） | 5 |
| extended positive | 7 |
| safety_relevant = true | 18 |
| active_heat = yes | 1 |

`core7 = yes`：incident_018、048、049、058、059。`core7 = partial`：incident_005、022。

## Positive / safety-relevant list

| sample_id | core7 | core7 types | extended types | active_heat | 首筛要点 |
|---|---|---|---|---|---|
| incident_001 | no | — | chemical_container_storage | no | 大量桶横倒、杂乱堆叠；未见可确认的通道液体阻挡。 |
| incident_005 | partial | ppe_missing | — | no | 黑色液体边缘有普通T恤人员，但是否直接处置不清楚。 |
| incident_011 | no | — | — | no | 大量软管覆盖临水作业平台，存在明确绊倒线索；不映射为电缆。 |
| incident_018 | yes | ppe_missing | open_liquid_container | no | 普通T恤人员向敞口蓝桶倾倒深色液体，面部/身体防护不全。 |
| incident_020 | no | — | cable_management, chemical_container_storage, dirty_floor | no | 桶倾倒在台架，地面碎屑、污迹及盘绕管线明显。 |
| incident_021 | no | — | dirty_floor | no | 库房烟尘弥漫，地面覆盖污物碎屑。 |
| incident_022 | partial | ppe_missing | dirty_floor | no | 污染清理中一名背向镜头人员的面部/呼吸防护无法确认。 |
| incident_023 | no | — | chemical_container_storage | no | 烟尘库房近景有严重锈蚀、顶部敞开的金属桶。 |
| incident_024 | no | — | chemical_container_storage, dirty_floor | no | 锈蚀桶、潮湿碎屑地面与污染清理作业。 |
| incident_025 | no | — | — | no | 大量烧黑、扭曲和坍塌的金属残骸；无可见活动火焰。 |
| incident_026 | no | — | — | no | 橙褐色异常排放沿岩坡下流；自然坡面无通道阻挡。 |
| incident_034 | no | — | — | no | 弯管出现大而不规则破裂口，周围为烧毁残骸。 |
| incident_037 | no | — | — | **yes** | 工业区巨大活动火球和烟尘；无实验台距离证据。 |
| incident_041 | no | — | — | no | AA 电池端部明显腐蚀渗出；不强行映射为包装或鼓胀类别。 |
| incident_048 | yes | ppe_missing | — | no | 两人直接整理塑料包裹物，未见面部/呼吸防护。 |
| incident_049 | yes | ppe_missing | — | no | 清理隔离区内普通衣物人员直接搬运袋/桶，未见面部防护。 |
| incident_058 | yes | food_or_drink | — | no | 防化服人员展示容器时，紧邻两名男子正在用瓶和杯饮水。 |
| incident_059 | yes | food_or_drink | — | no | 狗的冲洗作业区右下有一罐已开拉环的饮料。 |

Extended-positive 合计 7 张：incident_001、018、020、021、022、023、024。

## Caveats

1. 逐图结论只基于可见画面，不使用文件名或题名推定危险化学品、事故原因或物质种类。
2. 严格执行 r746：无“活动热源 + 同台 ≤50 cm 独立明确易燃物”证据时不计 `flammable_near_heat`；无“可见液体且阻挡 aisle/exit”时不计 `spill_or_obstruction`；纯阻挡仅观察，杂物整理不计风险。
3. `partial` 表示关键视觉条件不足，不是确定违规；低分辨率、遮挡和远景均可能降低置信度。
4. `safety_relevant` 是扩展池筛选字段，范围可包括 core7/extended 之外的明确事故或不安全线索，不能与 core7 阳性等同。
5. incident_034、037、060 的原 `.jpg` 实际为 PNG 字节；已在原始数据不变的前提下，用 root 提供的匹配扩展临时副本完成视觉读取，JSON 中保留原 manifest `file` 路径。
6. manifest 检索噪声明显（汽车、报刊、太空插图、文档等）；近重复（例如 incident_044/054）仍需正式去重。许可字段照录 manifest，公开发布前仍需署名与许可核验。
