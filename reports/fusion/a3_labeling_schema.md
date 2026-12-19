# A3 容器 / 热源 / 标签可见性 人工标注规范 v0（round666）

- 日期：2026-12-19；用途：给 A3「真实 EHS 容器级检出/active 热源/标签可见性」建立**真实标注分母**，替代当前只能拿既有报告/场景定义粗比的局面。
- 范围：`data/real_ehs_curated` 的 **45 张非盲真实 EHS dev 图**（`ehs_001`…，来源 NEFU24/25、SHU、UPC、BUCEA 等；**不含 `real_ehs_blind_v1`，也不碰 blind_v2**）。脚本 `scripts/make_a3_labeling_template.py` 已生成空白模板；**当前未填任何人工标签，不是金标/不能用于指标**。

## 文件

- `reports/fusion/a3_labeling_template.csv`：45 行场景级模板（已带 **contact_index #01–#45** / image_id/path/width/height；其余空白）。
- **已填人工标注**：`reports/fusion/a3_labeling_filled.csv`（#01–#15 用户微信人工初标，#16–#45 空白；非盲dev、未双标/未仲裁、非金标）；原始回复见 `a3_labeling_user_replies.md`，进度/部分评估见 `a3_human_label_progress.md`。
- `reports/fusion/a3_object_labeling_template.csv`：对象级模板，仅有表头；一行一个可见对象/热源/容器/标签框。
- **联系表**：`reports/fusion/a3_labeling_contact_sheets/a3_contact_01..03.png`（每张15图5×3，标 #01–#45、文件名、尺寸；只供看图对照编号，未预填GT）；生成脚本 `scripts/make_a3_contact_sheets.py`。
- 复现：`.venv\Scripts\python.exe scripts/make_a3_labeling_template.py`（只读图片尺寸、不读模型/不调API/不读blind_v1）。

## 场景表字段（每图一行）

| 字段 | 含义/取值 |
|---|---|
| image_id / image_path / width / height | 自动生成，不要改；图片宽高为真实像素 |
| container_count_gt | 画面中**可见容器**（试剂瓶/烧杯/量筒/锥形瓶/试剂桶/试管架上的管等）数量；不清楚填 `unknown` 并在 notes 写原因 |
| heat_source_count_gt | 可见热源（酒精灯/电热板/水浴/加热套/燃烧器等）数量 |
| active_heat_visible | `true`（有明火/加热指示灯/发热体发红/沸腾等活性证据）、`false`（只有冷设备/无热源）、`unknown`（看不清/被遮挡） |
| label_region_visible_for_containers | `all` / `some` / `none` / `unknown`：容器标签区域是否可见（标签被遮挡/背向算不可见） |
| risk_types_gt | 按你肉眼判断该图是否存在：`flammable_near_heat,reagent_management,food_or_drink,spill_or_obstruction,ppe_missing,packaging_damage,container_bulging` 子集；无则 `none`；不确定写 `unknown` 并 notes |
| notes | 具体可见依据/不确定点；不写模型猜测 |
| annotator / annotated_at / annotation_status | 标注者、ISO时间；初始 `blank_template_not_labeled`，填后改 `single_annotated`/`double_agreed`/`adjudicated` |

## 对象表字段（每对象一行）

| 字段 | 含义/取值 |
|---|---|
| image_id | 对应场景图 |
| object_id | 你编的 `c1/h1/p1/…`（图内唯一） |
| bbox_x1..bbox_y2 + bbox_space | 实框四角；`bbox_space=pixel_xyxy`（像素）或 `normalized_0_1`（0~1）；**贴边被裁可写，需在 evidence_notes 注“cut_at_edge”** |
| object_type | `container` / `heat_source` / `paper_textile` / `person` / `food_drink` / `spill_or_mark` / `equipment` / `other` |
| is_container / container_kind | true/false；试剂瓶/烧杯/量筒/锥形瓶/试剂桶/试管/安瓿等 |
| label_visibility | `visible` / `not_visible` / `occluded` / `na`（非容器） |
| label_status | `readable` / `illegible` / `absent` / `back_or_occluded` / `na`；仅对可见标签区域判断 |
| label_bbox_x1..x2 | 标签/字迹区域框（label_visibility=visible 时填；可为空） |
| active_heat_visible | 对象为热源时 `true/false/unknown`；非热源 `na` |
| evidence_notes | 可见依据（如“白色标签字迹模糊”“电热板显示OFF，无火焰”） |
| annotator / annotated_at | 标注者/时间 |
| verification_status | `single` / `double_agreed` / `adjudicated`（仅双标/仲裁后可用于强化指标） |

## 标注协议（防泄漏/防自证）

1. **标注者不看模型输出/历史报告结论**；只依据原图。若必须看，先独立标完再记录。
2. 先标 19 张（`ehs_001`–`ehs_019` 或按 T01 人工复核名单）做 pilot：所有对象级框 + 场景计数；评估标注耗时/分歧；再扩到其余 26 张/后续 100–200 张。
3. **双标**：对 19 张中至少 10 张由第二人独立标；场景计数完全一致率、容器框 IoU≥0.5 匹配率、`active_heat_visible` κ；分歧由第三人/Lead 仲裁；未仲裁的标 `single` 不进正式分母。
4. **容器计数与类型**：只数可见容器实例；货柜内完全不可见不算容器，但必须在场景 `notes`/`container_count_gt=unknown` 说明“interior_not_visible”，避免把“看不见”当“没有”。
5. **不能用来训练/调参 blind_v1/v2**；本标注只作为 dev 评测分母/A3 方案可行性判断；敏感实验信息不写进 notes；不公开个人身份。
6. 完成后保存版本化 CSV（utf-8-sig）+ 图片 SHA256 清单；任何改动保留 diff。

## 立即能用来做什么

- 用 19–45 张人工容器/热源 GT 计算：现有 `lab_items_yolo`、COCO 代理、未来 open-vocab 检测器的 **container recall / heat-source recall / active-heat recall / 标签区域可见率**；
- 为 active evidence（A2）提供可靠 crop 区域（人工/检测器 bbox），解决 105 条无可靠框问题；
- 为 A3 是否值得继续（当前本地模型明显漏检）提供可量化分母，而不是继续猜。

## 下一步 / 待用户拍板

1. 是否同意先人工标这 45 张（或只标 19 张 dev 子集）？需要谁标/是否需要双标？这决定 A3 数据工作能否开始。
2. 需要把模板做成 GUI/表格给标注者；当前 CSV 仅为技术 schema。
3. 任何“自动填GT”都不允许；模型建议只能作为预填草稿，必须人确认并标 `single_annotated`。
