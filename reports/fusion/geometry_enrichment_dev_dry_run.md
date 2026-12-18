# 几何精确补全对主动取证的增益（零 API dev dry-run）

- 日期：2026-12-19；分支 `1218noon`；HEAD 提交前基线 `5faf6d6` + 本模块
- 范围：189 份 dev 报告；只按 `instance_id` 精确匹配已有 `facts.items.bbox_xyxy/bbox`，**不按文字 location 猜框、不调模型/OCR、不改报告**。

## 总览

| 指标 | before | after |
|---|---:|---:|
| 可规划取证请求 | 30 | 30 |
| 有请求的样本 | 22 | 22 |
| `no_reliable_bbox` skipped | 105 | 105 |
| `max_requests` skipped（after） | — | 9 |
| 精确补框 finding | 0（reagent_management 0） | |
| 净新增请求 | **+0** | |

## 105 条 `no_reliable_bbox` 的真实构成

| 类别 | 条数 |
|---|---:|
| `no_numeric_bbox` | 96 |
| `numeric_but_out_of_bounds` | 9 |

- **96 条没有任何数值 bbox**；**9 条有数值 bbox 但完全落在图片边界之外**（全部是 reagent_management，例：500×285 图片给了 `[480,320,550,400]` 或 `[420,340,480,400]`）。
- 9 条模糊/超界不是精确匹配能修复的：源 facts.items 的同一 bbox 也超界，属于上游坐标空间/缩放或生成错误，必须修感知/坐标归一，不能猜。

## 结论

- 精确 instance_id 补框命中 **0 条**（这些无框项没有可用的同 id item 几何）；active evidence 仍只有 30 条请求。
- 这说明主动取证最大瓶颈不是预算，而是 **上游必须给 uncertain/PPE/spill finding 产出可定位的 approx bbox / person box / spill bbox**（或可靠 zone 几何）；仅靠现有报告补不出。
- 下一步：在感知提示词/检测器层输出每对象的 approx_bbox/person bbox；本 dry-run 不宣称召回提升，不碰 blind_v1。

## 受影响样本

| 组 | sample_id | 补框数 | before请求 | after请求 | no_bbox前 | no_bbox后 |
|---|---|---:|---:|---:|---:|---:|

- JSON：`reports\fusion\geometry_enrichment_dev_dry_run.json`
- 模块：`src/evidence_geometry.py`；脚本：`scripts/geometry_enrichment_dev_dry_run.py`
