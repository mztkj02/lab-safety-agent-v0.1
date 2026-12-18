# ChemEq25 taxonomy v2 映射验收

验收时间：2026-12-18

## 结果

- `knowledge/lab_items_taxonomy.json` version 2：131 个 instruments，名称无重复；按 `_taxonomy_norm` 规范化后无别名碰撞。
- `src/lab_items.py` 新增 `_taxonomy_norm`（`_`/`-`/多余空白统一为空格并小写），`_instrument_map` 构建与 `_canonical_instrument` 查询均使用该规范化。
- 模型运行时 25 个 names 全部映射成功（25/25）。
- 原始 ChemEq25 数据 yaml 的 25 个 labels 全部映射成功（25/25，修复后）。
- 映射举例：`alcohol_lamp→酒精灯`，`wash_bottle→洗瓶`，`nessler_reagent_bottle→奈斯勒试剂瓶`，`test_tube_holder→试管夹`，`round_bottom_flask_2_neck/3_neck→圆底烧瓶`。
- `reagent_bottle` 特殊分支未受影响：虽然 `_canonical_instrument("reagent_bottle")→试剂瓶`，`_yolo_items` 在 canonical 查询前先判 `reagent_container_labels`，实测 YOLO `reagent_bottle` 仍输出 `未确认试剂 / 试剂 / source=yolo`。同时 `alcohol_lamp→酒精灯 / 加热与温控 / source=yolo`，`wash_bottle→洗瓶 / 玻璃与塑料器皿 / source=yolo`。
- VLM/OCR 回归：`test_vlm_instruments_and_reagent_safety_gate`、`test_ocr_label_confirms_reagent`、`test_yolo_detections_merge_into_lab_items`、`test_ocr_labels_link_to_multiple_containers_without_collapse` 等 22 个 `tests/test_lab_items.py` 测试全部通过。

## 本次发现并修复的缺口

主 agent 的 `test_chemeq25_labels_map_to_runtime_taxonomy` 初始失败，缺 4 个原始 label 的别名：

- `round_bottom_flask_borosilicate_glass_1_neck`
- `round_bottom_flask_borosilicate_glass_2_neck`
- `round_bottom_flask_borosilicate_glass_3_neck`
- `testtube_holder`

最小修复：只在 taxonomy 的 `圆底烧瓶` aliases 补 `round bottom flask borosilicate glass 1/2/3 neck`，`试管夹` aliases 补 `testtube_holder`。未改代码、未改既有语义。

## 测试

- `tests/test_lab_items.py`：**22 passed**
- `tests/test_lab_items.py tests/test_speed_pipeline.py tests/test_risk_rules_integration.py`：**86 passed**
- 全量 `pytest tests`：**767 passed, 2 xfailed**

## 备注

- `round_bottom_flask`、`round_bottom_flask_2_neck`、`round_bottom_flask_3_neck` 都规范为 `圆底烧瓶`（未分出二口/三口新类目）；`test_tube_holder` 的中文名为 `试管夹`。这是 taxonomy 的语义口径选择，不影响 25/25 lookup；若下游需要区分颈数或需要“试管架”用词，应另立条目。
- 本次修复仅改 `knowledge/lab_items_taxonomy.json` 的 3 条 alias 项；`src/lab_items.py`、`tests/test_lab_items.py` 是主 agent 既有未提交改动。
