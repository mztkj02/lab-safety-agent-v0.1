# 越界 bbox fail-closed 修复（round657）

- 日期：2026-12-19；基线 `1218noon @ 93aadcb`
- 改动：`src/lab_items.py::_normalize_bbox` 仅 1 处行为修复 + `tests/test_lab_items_bbox_fail_closed.py`（7 tests）
- 未改：`risk_rules`、默认策略、模型配置；未重跑/调参 blind_v1；未修改任何已有报告。

## Bug

旧 `_normalize_bbox(values,width,height)` 对像素坐标输入：
- 只有当所有值都在 0..1 才按归一化处理，否则除以真实宽高并 `clamp` 到 0..1，但**仍返回原始越界 bbox**。
- 例：500×285 图片的 VLM 框 `[480,320,550,400]` → norm 变成 `[0.96,1.0,1.0,1.0]`（y1==y2 退化）仍返回 raw `[480,320,550,400]`。下游 `_valid_bbox(norm) or _valid_bbox(raw)` 会把它当“有几何”；active-evidence 等按像素判定时再拒绝。这就是 105 条无可靠框里 9 条“有数值框却整框在图外”的来源。
- 189 份 dev 的 VLM items 共 362 个框，186 个（51.4%）越界；坐标范围 0..1920/0..1080，图像尺寸混杂，**不能盲缩放**（见 `reports/fusion/bbox_bounds_probe.md`）。

## 修复

```python
elif width > 1 and height > 1:
    if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
        return [], []
    norm = [...]
```

- 像素框任意坐标越界（含负值）→ 返回 `([], [])`；不再 clamp 成合法 norm，不再保留越界 raw。
- 合法像素框（含贴边 `[0,0,w,h]`）照常保留 raw + norm。
- 传入 `[0,1]` 归一化框行为不变。
- 非法/退化框原本就返回 `([], [])`，继续。

## 验证

- `tests/test_lab_items_bbox_fail_closed.py`：**7 passed**（覆盖：合法像素、归一化不变、贴边合法、四类实际越界样例、负坐标、非法退化、贴底近边合法 norm）。
- `pytest tests/test_lab_items.py tests/test_risk_rules.py tests/test_risk_rules_integration.py -q`：**283 passed in 2.57s**。
- 影响面：仅对新运行/新解析的 `lab_items` 几何生效；不会修改既有 dev 报告/已有指标；若要让旧报告受益，需要后续用修复后代码重跑感知（另立任务、需评审范围）。

## 边界与下一步

- 这是**证据链/几何卫生修复**，不是准确率提升；不宣称召回/漏报改善。
- 根因仍在 VLM 不遵守像素坐标约束：需要让感知模型在同一尺寸画布下输出，或返回显式归一化字段并校验；`approx_bbox` 输出规范已在 `prompt_redesign_proposal.md` P1 中建议。
- 下一步：用修复后版本在合成集重跑一次感知检查越界率是否下降（`task-38` pilot）；再决定是否回填重跑 dev 几何。

## 后续可接活清单

1. 用修复后的 `lab_items` 在 synth（或小 dev 子集）重跑，统计 VLM bbox 越界率变化与解析失败率。
2. 把 `approx_bbox` 归一化字段（P1）与 `bbox_norm_xyxy` 对齐，加 schema/边界校验单测。
3. 更新 active-evidence dev dry-run（若重跑报告后 9 个越界框消失，`no_reliable_bbox` 将变 105 但不再有“假几何”）。 
4. 在 GUI/报告中确保 bbox 失效被展示为“未定位”，不展示归一化伪框。
