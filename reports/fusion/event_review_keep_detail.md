# LabScope 事件复核保存后保留详情

- 日期：2026-12-18
- 分支：`1218noon`
- 实测 HEAD：`2ab038e`（任务消息给出的 `4f4534f` 为前一个提交）

## 最小修复

- `ui/index.html:1427-1431`：`loadEvents()` 刷新列表后不再调用 `closeEventDetail()`。若当前详情事件不在新筛选结果中，在事件摘要追加“当前事件已不在当前筛选结果中，仍为你保留详情。”；不清空 `state.selectedEvent`、详情 DOM 或 `eventReviewMsg`，因此复核成功提示仍保留。
- `ui/index.html:1438-1441`：列表刷新失败也不再隐式关闭当前详情。
- 未改变事件列表的端点选择、状态/搜索/待复核队列筛选或计数逻辑。用户主动打开另一事件时仍走原有 `closeEventDetail()`；本修复不新增或改变关闭入口。
- `tests/test_gui.py:191-197`：新增静态回归，断言 `loadEvents()` 内没有 `closeEventDetail()`，并检查筛选外详情提示与复核成功提示仍存在。

## 验证结果

| 验证 | 结果 |
| --- | --- |
| `.venv\Scripts\python.exe -m pytest tests/test_gui.py -q` | **9 passed in 0.89s** |
| 从 `ui/index.html` 提取内联脚本后运行 bundled Node `node --check` | **通过，exit 0** |
| `.venv\Scripts\python.exe -m pytest -q` | **860 passed, 2 xfailed, 1 failed, 3 warnings in 18.20s** |
| 单独重跑全量失败项 | **1 failed in 0.81s** |

## 全量失败说明（非本次 UI 修复路径）

失败项：`tests/test_events.py::test_yolo_bbox_correction_uses_report_source_and_requires_approval`，创建纠错预期 200、实际 400。

当前共享工作树已有未提交的 `app/server.py` 改动：`_resolve_report_image_source()` 将报告原图限制在 `reports/uploads` 下；该测试把 `source.png` 放在临时项目根目录，所以图片源解析返回 400。失败单独重跑可复现，与本次只修改 `ui/index.html` 和 `tests/test_gui.py` 的事件详情逻辑无关。按任务边界未修改 `app/` 或 `src/`。

## 范围

- 本任务只修改 `ui/index.html`、`tests/test_gui.py`，并新增本报告。
- 未提交 git；未触碰共享工作树中其他已有改动。
