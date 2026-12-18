以下是 3 个可复现的真实 bug，均集中在本次改动的孤立预检升格、多行合并和标签确认路径。

### 1. `_adopt_orphan_reagent_checks`：只检查第一行来源，后续不可信行也能被升格并确认

**函数**：`_adopt_orphan_reagent_checks`

同一 `target_id` 的多行预检中，只用 `group[0]` 判断来源、位置和置信度，但其他行也参与 `statuses` 判断。第一行可信、第二行来自通用 VLM 时，第二行的 `missing` 仍可使整组被升格。

**样例输入**：

```python
facts = {
    "items": [],
    "scene_zone": "wet_lab",
    "reagent_checks": [
        {
            "item_id": "bottle_1",
            "source": "label_precheck",
            "placement": "shelf",
            "label_status": "unknown",
            "confidence": 0.95,
        },
        {
            "item_id": "bottle_1",
            "source": "vlm",
            "label_status": "missing",
            "label_check_complete": True,
            "label_region_visible": True,
            "ghs_visible": False,
            "confidence": 0.95,
        },
    ],
}

evaluate_risk(facts)
```

**实际结果**：生成 `RR-REAGENT-LABEL-001`，状态为 `confirmed`。

**问题**：通用 VLM 自由文本结论被用于确认标签缺失，违反“只有专用预检查来源才能确认”的约束。应逐行验证来源，或至少保证触发升格的否定行本身可信，而不是只信任 `group[0]`。

---

### 2. `_link_reagent_checks`：低质量 `missing` 行会覆盖同容器的高质量 `illegible` 行，且不被视为冲突

**函数**：`_link_reagent_checks`、`_reagent_rule`

`label_row` 只按“检查完整、标签区域可见、置信度”选择一行复制字段；随后仅用所有行的 `label_status` 判断正负冲突。`missing` 与 `illegible` 都属于 negative，因此不会冲突，但二者所需证据不同：前者要求 `ghs_visible=false`，后者要求可见标签/字迹证据。

**样例输入**：

```python
facts = {
    "items": [
        {
            "id": "b1",
            "kind": "reagent_container",
            "name": "乙醇试剂瓶",
            "confidence": 0.95,
            "location": "试剂架",
        }
    ],
    "reagent_checks": [
        {
            "item_id": "b1",
            "source": "label_precheck",
            "label_status": "illegible",
            "label_check_complete": True,
            "label_region_visible": True,
            "label_text": "标签字迹模糊无法辨认",
            "confidence": 0.95,
        },
        {
            "item_id": "b1",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": False,
            "label_region_visible": False,
            "confidence": 0.20,
        },
    ],
}

evaluate_risk(facts)
```

**实际结果**：选择第一条高质量检查后，最终 `confirmed` 标签无法辨认。

**问题**：第二条低质量 `missing` 行把 `statuses` 标记为 negative，但代码没有利用它做冲突处理；更一般地，选中行的字段与其他行可能互相矛盾，却被静默丢弃。这里虽然本例碰巧确认，合并逻辑会产生不稳定结果：调整两行顺序或字段后，可能让高质量 `illegible` 证据被低质量 `missing` 状态覆盖，最终错误降级或错误确认。应按状态分组处理，不能把不同 negative 状态当成可互换事实。

---

### 3. `_reagent_rule`：新增的 `shelf` 快速确认分支绕过了 `label_check_complete`

**函数**：`_reagent_rule`

以下分支只要求标签区域可见、`ghs_visible=false`、置信度至少 0.9 且 `placement=="shelf"`：

```python
elif label_region_visible and ghs_visible is False \
        and label_confidence >= 0.9 and item.get("placement") == "shelf":
    add_label("confirmed", ...)
```

它不要求 `checked=True`，与规则卡及模块文档中“`label_check_complete=true` 才确认缺失/脱落”的要求冲突。

**样例输入**：

```python
facts = {
    "items": [
        {
            "id": "b1",
            "kind": "reagent_container",
            "name": "乙醇试剂瓶",
            "confidence": 0.95,
            "location": "试剂架",
        }
    ],
    "reagent_checks": [
        {
            "item_id": "b1",
            "source": "label_precheck",
            "label_status": "missing",
            "label_check_complete": False,
            "all_sides_checked": False,
            "ocr_complete": False,
            "label_region_visible": True,
            "ghs_visible": False,
            "placement": "shelf",
            "confidence": 0.95,
        }
    ],
}

evaluate_risk(facts)
```

**实际结果**：`RR-REAGENT-LABEL-001` 为 `confirmed`。

**预期**：应为 `uncertain`，因为可见面未全部检查且 OCR 未完成；当前只看到部分标签区域，不能排除其他可见面存在标签。