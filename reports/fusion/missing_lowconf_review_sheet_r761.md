# missing_lowconf_review_sheet_r761 — 10 个 low/unclear missing 候选框人工确认清单

> 生成：2026-12-20 03:11 +08:00 · task-138 · r761 用户决策⑤ · 零 API、无模型推理、未改 GT/v3/CSV/default/blind/gold。
> 图：`reports/fusion/missing_lowconf_review_sheet_r761.png`（2000×3680，2 列 × 5 行，3.05 MB）；机器清单：`reports/fusion/missing_lowconf_review_sheet_r761.json`；复现脚本：`scripts/make_missing_lowconf_review_sheet_r761.py`。

**用途**：用户愿意人工确认这 10 个 low/unclear missing 候选框（`a3_object_gt_v3_ai_boxes.json` 中 `needs_human_or_independent_review=true` 的全部 10 框）。
**边界**：这 10 框是 Kimi 的 AI 估计缺失框，**不是人工 GT、不是已确认容器**；本表只准备确认材料，**不替用户回复**，也不直接改 v3/GT。确认结果应由 Lead 按用户回复另起新版本记录。
**PNG 只含原始信息**：原图局部放大 + 亮绿原框 + A1–A10 / contact_index / 原框 box_id + 原置信/确定性；**不包含任何 AI 二轮建议**。AI 二轮建议只放在本文件后面的独立小节与 JSON 的 `ai_second_pass_reference`，请先独立看 PNG 再读，避免锚定。

## 1. 给用户的回复模板（直接复制改）

```text
A1__；A2__；A3__；A4__；A5__；A6__；A7__；A8__；A9__；A10__
```

- 每处空格填：**留**（保留为候选/独立容器）/ **删**（不是独立容器/重复/误检）/ **调**（框需要调整）。
- 选「调」请写新框坐标，格式 `A4调→[x1,y1,x2,y2]`（**原图像素**，左上右下）；不调整坐标只写「留/删」即可。
- 可在后面补一句说明（例：`A3 是独立容器 / 不是独立容器`）。
- 可选自检：与风险验收无关——这里只确认“这些框是不是独立容器”，**不是风险验收**。
- 参考示例（只为展示格式，取值随意、不是任何建议）：`A1留；A2调→[124,80,148,116]；A3删；其余同格式续写`。

## 2. A1–A10 → 原图 / 原框 / 裁剪坐标（回答时按 A 编号）

| A | contact_index | 原框 box_id | 原置信 | 容器确定性 | 原图（宽×高） | 原框 bbox xyxy（原图像素） | 裁剪 crop xyxy（原图像素，x2/y2 为右下外边界） | 裁剪尺寸 | 最终图上框坐标 |
|---|---|---|---|---|---|---|---|---|---|
| **A1** | #41 | AI-M1 | low | unclear | `ehs_041_nefu_20250429_p05_017.jpeg`（195×347） | `[5, 187, 70, 237]` | `[0, 112, 195, 312]` | 195×200 | `[247, 490, 429, 630]` |
| **A2** | #37 | AI-M3 | med | unclear | `ehs_037_upc_mechatronic_2025_p02_008.jpeg`（394×257） | `[122, 82, 142, 112]` | `[32, 0, 232, 200]` | 200×200 | `[1466, 510, 1522, 594]` |
| **A3** | #37 | AI-M4 | med | unclear | `ehs_037_upc_mechatronic_2025_p02_008.jpeg`（394×257） | `[90, 109, 239, 170]` | `[22, 40, 307, 240]` | 285×200 | `[297, 1139, 715, 1310]` |
| **A4** | #40 | AI-M1 | low | unclear | `ehs_040_nefu_20250429_p04_009.jpeg`（616×347） | `[391, 190, 429, 222]` | `[310, 106, 510, 306]` | 200×200 | `[1441, 1181, 1547, 1271]` |
| **A5** | #40 | AI-M2 | low | unclear | `ehs_040_nefu_20250429_p04_009.jpeg`（616×347） | `[433, 190, 480, 221]` | `[356, 106, 556, 306]` | 200×200 | `[442, 1847, 573, 1934]` |
| **A6** | #01 | AI-M4 | low | unclear | `ehs_001_nefu_20240914_p03_000.jpeg`（260×347） | `[143, 188, 183, 298]` | `[60, 137, 260, 347]` | 200×210 | `[1448, 1748, 1555, 2041]` |
| **A7** | #01 | AI-M6 | low | unclear | `ehs_001_nefu_20240914_p03_000.jpeg`（260×347） | `[190, 184, 228, 319]` | `[60, 90, 260, 347]` | 200×257 | `[571, 2483, 654, 2777]` |
| **A8** | #39 | AI-M5 | low | unclear | `ehs_039_nefu_20250429_p03_001.jpeg`（260×347） | `[134, 150, 165, 183]` | `[50, 66, 250, 266]` | 200×200 | `[1449, 2513, 1536, 2606]` |
| **A9** | #17 | AI-M1 | low | unclear | `ehs_017_nefu_20250708_p03_001.jpeg`（462×347） | `[181, 163, 204, 269]` | `[92, 115, 292, 317]` | 200×202 | `[476, 3077, 539, 3371]` |
| **A10** | #17 | AI-M5 | low | unclear | `ehs_017_nefu_20250708_p03_001.jpeg`（462×347） | `[336, 0, 360, 45]` | `[248, 0, 448, 200]` | 200×200 | `[1460, 2944, 1528, 3070]` |

- 坐标约定：`xyxy` = `[x1, y1, x2, y2]`，原图像素；裁剪 `crop_xyxy` 为 `[x1, y1, x2, y2)` 的 Pillow 裁剪框（x2/y2 是右下外边界），所以原框在裁剪内的边距 = `left=x1_box-cx1, top=y1_box-cy1, right=cx2-x2_box, bottom=cy2-y2_box`。
- 每格显示：原图按裁剪框取出后等比放大/缩小并居中放进 940×560 区域；亮绿框为**原始 AI 框**（外 3px 深色描边 + 亮绿 4px 线，便于在照片上辨认），框始终画在框的原始边界上，不做任何扩缩。A 编号在每格左上角绿色徽章；同一行右侧是 `#contact_index · 原框 box_id` 与原始 `置信/确定性`。
- 图例（PNG 顶部同样写明）：**请确认：这些框是不是独立容器？回复保留/删除/调整（A1留…）；只是候选框确认，不是风险验收。**

### 2.1 每框裁剪与边距（程序断言：框完整落在裁剪内；边距 ≥6 最终像素，除非原图边界不可扩）

| A | 裁剪在原图内 pin 到边界 | 原图边距 left/top/right/bottom (px) | 最终图上边距 left/top/right/bottom (px) | 最终图缩放 | 最终图上框 bbox | 原框 png 绿线像素（2px 带内） |
|---|---|---|---|---|---|---|
| A1 | left, right | 5/75/125/75 | 14/210/349/209 | 2.800× | `[247, 490, 429, 630]` | 1980 |
| A2 | top | 90/82/90/88 | 252/230/251/245 | 2.800× | `[1466, 510, 1522, 594]` | 888 |
| A3 | — | 68/69/68/70 | 190/193/189/195 | 2.800× | `[297, 1139, 715, 1310]` | 3582 |
| A4 | — | 81/84/81/84 | 227/235/226/234 | 2.800× | `[1441, 1181, 1547, 1271]` | 1224 |
| A5 | — | 77/84/76/85 | 216/235/212/237 | 2.800× | `[442, 1847, 573, 1934]` | 1356 |
| A6 | right, bottom | 83/51/77/49 | 221/136/204/130 | 2.667× | `[1448, 1748, 1555, 2041]` | 2448 |
| A7 | right, bottom | 130/94/32/28 | 283/205/69/60 | 2.179× | `[571, 2483, 654, 2777]` | 2310 |
| A8 | — | 84/84/85/83 | 235/235/237/231 | 2.800× | `[1449, 2513, 1536, 2606]` | 1128 |
| A9 | — | 89/48/88/48 | 247/133/243/132 | 2.772× | `[476, 3077, 539, 3371]` | 2190 |
| A10 | top | 88/0/88/155 | 246/0/245/433 | 2.800× | `[1460, 2944, 1528, 3070]` | 1212 |

说明：`A1` 的原图只有 195px 宽，左框边距仅 5 原图像素（约 14 最终像素）；`A10` 的框上沿在原图 y=0，裁剪只能贴原图上边界，框上沿仍完整画出并保留向下 155px 上下文。

## 3. 原图与原始框来源

- 原始框与置信/确定性：`reports/fusion/a3_object_gt_v3_ai_boxes.json` → `per_image[].missing_boxes_ai[]`，`needs_human_or_independent_review=true`（`quality_tier=ai_needs_human_review`，`origin=ai_estimated_not_human_gt`）。
- 固定编号与图片对应：用户决策 r761 第⑤条 + task-138 固定 A1–A10；本脚本运行时断言 v3 中恰好这 10 个 needs-review 框及顺序、原框 xyxy 与 `kimi_missing_bbox_lowconf_review_r755.json` 的 `original_bbox_xyxy` 完全一致、原图宽高与 v3 `per_image.width/height` 一致。
- 原图：`data/real_ehs_curated/<image>`（只读，裁剪后放大，不改原图）。

## 4. AI 二轮建议参考（**仅 Lead 参考；未画入 PNG；不是人工 GT、不是验收**）

> ⚠ 本节是 `kimi_missing_bbox_lowconf_review_r755.json` 的 Kimi K3.1 Pro **同模型二轮视觉复核建议**，仅供 Lead 在用户回复后对照/汇总；**请勿把本节内容当作用户回答或人工 GT，也勿在用户独立确认前向其展示**。`reviewed_confidence` 对 remove 而言是“建议删除的置信”，不是正例置信；keep/uncertain 也只算弱候选。

| A | 原框 | AI 二轮建议 | 复核置信 | 复核容器确定性 | 复核建议框（原图像素） | 主要理由（节选） |
|---|---|---|---|---|---|---|
| A1 | #41 AI-M1 | 建议删除 (`remove`) | high | unclear | — | The region is part of the large transparent bag/wrapper on the lower-left table, not a visually supported independent rigid or semi-rigid container. The historical reported missing count is not visual proof. |
| A2 | #37 AI-M3 | 建议删除 (`remove`) | high | unclear | — | This is a duplicate/local patch of AI-M1, the large red-cap jug, rather than a separate bottle. The small red/blue objects farther left are outside the proposed box and do not rescue its boundaries. |
| A3 | #37 AI-M4 | 建议保留 (`keep`) | med | unclear | — | The physical object is real and not a duplicate of AI-M1/AI-M2, but its very shallow plate/dish form leaves target-container taxonomy unresolved. Keep only as a weak candidate pending a human scope decision; the box includes some surrounding table/shadow but is not adjusted without a tighter unambiguous boundary. |
| A4 | #40 AI-M1 | 建议删除 (`remove`) | high | unclear | — | Likely a duplicate of the upper part of C1 plus packaging/contents, not an additional small box or tin. IoU with C1 is 0.2634 and the visual continuity supports removal rather than a second object. |
| A5 | #40 AI-M2 | 建议删除 (`remove`) | high | unclear | — | No independent rear container boundary is visible; this duplicates C2's top/lid/contents and bag reflections. IoU with C2 is 0.2745. The transparent outer gift bag is not counted. |
| A6 | #01 AI-M4 | 不确定/待定 (`uncertain`) | low | unclear | — | A partly occluded rear bottle remains possible, but the visible edges can also be explained by M3/M5 boundaries and transparent-bag reflection. Overlap with M3 is 0.1639 and with M5 is 0.1553; retain as unresolved, not as a positive box. |
| A7 | #01 AI-M6 | 建议删除 (`remove`) | high | unclear | — | This is predominantly M5's right side plus packaging/cabinet edges, not another bottle. M5/M6 IoU is 0.3014 and the visual evidence supports duplicate removal. |
| A8 | #39 AI-M5 | 不确定/待定 (`uncertain`) | low | unclear | — | A small glass container behind C5 is plausible, but a stand, utensils, M4's left rim and reflections are competing explanations. It overlaps C5 by IoU 0.1067 and M4 by 0.1315; independence and container status remain unresolved. |
| A9 | #17 AI-M1 | 建议调整 (`adjust`) | med | yes | [180, 177, 207, 270] | This supports a separate narrow bottle rather than only C1's reflection. The original top at y=163 includes the taller neighboring cap/background, so move the top to y=177 and slightly widen the visible-body estimate; the occluded bottom remains approximate. C1 overlap is expected from occlusion, not proof of duplication. |
| A10 | #17 AI-M5 | 建议删除 (`remove`) | high | unclear | — | The candidate is unsupported and likely misread shelf/test-tube-rack/centrifuge structures as a container. Remove rather than estimating an invisible object at the image boundary. |

### 4.1 二轮建议逐框全文（evidence + reason，来自 r755，原样引用）

#### A1 — #41 AI-M1（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：4x clean/boxed crop shows a broad crumpled transparent flexible sheet with many irregular folds. No stable rim, neck, shoulder, base or cup wall is visible; the orange round object sits just to the right and is not part of this candidate.
- Reason：The region is part of the large transparent bag/wrapper on the lower-left table, not a visually supported independent rigid or semi-rigid container. The historical reported missing count is not visual proof.

#### A2 — #37 AI-M3（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：The boxed 4x crop falls on the large jug's front-left transparent wall, dark/green printed mark and red-white lower band. Those features continue outside M3 into AI-M1; no separate tiny cap, neck or base appears.
- Reason：This is a duplicate/local patch of AI-M1, the large red-cap jug, rather than a separate bottle. The small red/blue objects farther left are outside the proposed box and do not rescue its boundaries.

#### A3 — #37 AI-M4（建议保留；复核置信 med / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：A separate foreground shallow transparent green-rimmed dish/bowl is visible, with a continuous elliptical rim, concave interior and near side wall. Its rear rim passes in front of the jug and yellow-liquid bottle.
- Reason：The physical object is real and not a duplicate of AI-M1/AI-M2, but its very shallow plate/dish form leaves target-container taxonomy unresolved. Keep only as a weak candidate pending a human scope decision; the box includes some surrounding table/shadow but is not adjusted without a tighter unambiguous boundary.

#### A4 — #40 AI-M1（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：Same-image context crop shows M1 inside confirmed C1=[392.2,164.5,439.2,258.8], over the upper portion of the left gold gift box/tin. The dark/red patches connect to the top contents/lid area and transparent bag reflections; there is no second complete rear box outline.
- Reason：Likely a duplicate of the upper part of C1 plus packaging/contents, not an additional small box or tin. IoU with C1 is 0.2634 and the visual continuity supports removal rather than a second object.

#### A5 — #40 AI-M2（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：M2 lies inside confirmed C2=[433.4,164.5,493.6,251.7], across the right gold box's upper rim and dark top object. Its horizontal edge is the same gold box rim, while red marks and pale vertical lines belong to printed/transparent packaging.
- Reason：No independent rear container boundary is visible; this duplicates C2's top/lid/contents and bag reflections. IoU with C2 is 0.2745. The transparent outer gift bag is not counted.

#### A6 — #01 AI-M4（不确定/待定；复核置信 low / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：The 4x and context crops show a narrow dark vertical form between AI-M3 and the clear AI-M5 bottle, with bag folds crossing it. A separate cap/shoulder/base cannot be traced continuously; the lower pale area may be a rear label or the left edge of M5's label.
- Reason：A partly occluded rear bottle remains possible, but the visible edges can also be explained by M3/M5 boundaries and transparent-bag reflection. Overlap with M3 is 0.1639 and with M5 is 0.1553; retain as unresolved, not as a positive box.

#### A7 — #01 AI-M6（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：The boxed/context crop shows the left part of M6 covering the same clear bottle and white label already enclosed by AI-M5=[169,211,211,322]. The right part is transparent bag wall and the pale cabinet side; no second cap, neck or independent base is visible.
- Reason：This is predominantly M5's right side plus packaging/cabinet edges, not another bottle. M5/M6 IoU is 0.3014 and the visual evidence supports duplicate removal.

#### A8 — #39 AI-M5（不确定/待定；复核置信 low / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：Behind confirmed blue cup C5 and immediately left of metal pot AI-M4 are translucent horizontal/vertical highlights and several narrow upright rods. The proposed box has no complete independent mouth, side walls and base; some highlights continue into M4 or the support apparatus.
- Reason：A small glass container behind C5 is plausible, but a stand, utensils, M4's left rim and reflections are competing explanations. It overlaps C5 by IoU 0.1067 and M4 by 0.1315; independence and container status remain unresolved.

#### A9 — #17 AI-M1（建议调整；复核置信 med / 容器确定性 yes）

- 复核建议框：`[180, 177, 207, 270]`
- Evidence：The 4x/context crop shows a smaller white cap and transparent neck/body immediately left of the taller confirmed C1 bottle. Two distinct caps and two vertically separated bottle silhouettes are visible; the smaller bottle's lower body disappears into the red outer packaging.
- Reason：This supports a separate narrow bottle rather than only C1's reflection. The original top at y=163 includes the taller neighboring cap/background, so move the top to y=177 and slightly widen the visible-body estimate; the occluded bottom remains approximate. C1 overlap is expected from occlusion, not proof of duplication.

#### A10 — #17 AI-M5（建议删除；复核置信 high / 容器确定性 unclear）

- 复核建议框：`null（不调整）`
- Evidence：The 4x crop contains the rear shelf's dark horizontal gap, pale equipment/shelf edges and the upper-left centrifuge housing. No coherent transparent bottle/jar rim, neck, side walls or base is visible inside the proposed box.
- Reason：The candidate is unsupported and likely misread shelf/test-tube-rack/centrifuge structures as a container. Remove rather than estimating an invisible object at the image boundary.

二轮统计（r755）：keep 1（A3）、adjust 1（A9）、remove 6（A1/A2/A4/A5/A7/A10）、uncertain 2（A6/A8）；仅 A9 获 `reviewed_container_certainty=yes`。这些是模型建议，**未自动应用到任何文件**。

## 5. PNG 验证（脚本运行时自动断言 + read_image 人工目检）

- 最终 PNG 重开校验通过：2000×3680 RGB，3192980 bytes（3.05 MB，<100MB；宽≤2000）。
- 10/10 框：原框整体落在各自裁剪内；裁剪在原图内；最终图框完整落在图像显示区内；非贴边侧最终边距 ≥6px；每框亮绿轮廓在 2px 带内命中像素均 ≥40（最差见上表），A 徽章绿色像素均 ≥800；所有标题/图例/页脚文本宽度不溢出；禁止词检查无 AI 建议词进入 PNG。
- 最终 PNG 已用 `read_image` 目检：标题/图例/每格 A 编号、contact_index、原框 id 可读；10 个亮绿框与候选位置对齐；无目标被裁掉。

## 6. 边界与未做事项

- 只准备确认表：不替用户作答、不预测用户答案；AI 二轮建议是参考，不是用户决定。
- 未修改任何 GT / v3 / CSV / default / blind / gold / 旧报告；只写本任务 4 个允许文件（脚本、PNG、MD、JSON）。
- 本表不是风险验收，也不是容器识别 mAP/召回验收；人工确认后由 Lead 另起版本记录。

