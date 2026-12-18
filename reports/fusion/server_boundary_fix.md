# 报告媒体本地文件边界修复

- 日期：2026-12-18
- 分支：`1218noon`
- 基线 HEAD：`4f4534fa38b4fbc0fc629ed502c6ff0c550cec16`
- 范围：`app/server.py`、`tests/test_server_api.py`；未修改 `ui/`，未提交 Git，未调用 GPU 或模型 API。

## 修复内容

在 `app/server.py` 新增共用 `_resolve_report_image_source(report, project_root)`：

1. 将报告中的 `input_path` 转为绝对路径并执行 `resolve()`。
2. 仅接受解析后 `is_relative_to(<project_root>/reports/uploads)` 的图片路径。
3. 同时要求后缀属于 `IMAGE_SUFFIXES` 且 `is_file()`；无效路径、文件系统错误均返回无文件结果。
4. `/api/report/<id>/media` 无 `frame` 时，拒绝则返回原有通用 404；`/api/yolo/corrections` 无 `frame` 时，拒绝则返回原有通用 400。响应不包含攻击路径。
5. 两个接口的显式 `frame` 分支未改动，仍从报告会话的 `frames` 目录取帧。

这同时阻断绝对路径、`../` 穿越、普通 uploads 外相对路径，以及经符号链接解析后越界的路径。

## 新增回归覆盖

`tests/test_server_api.py` 新增 10 个参数化用例，对媒体与纠错两个入口分别验证：

- uploads 子目录中的正常图片成功读取/纠错（2 项）。
- 绝对路径逃逸、`../` 相对逃逸、uploads 外普通相对路径均被拒绝，且响应不泄露文件路径（6 项）。
- 即使报告的 `input_path` 指向 uploads 外，显式视频帧仍正常读取/纠错（2 项）。

## 测试结果

### 相关测试

命令：`.\.venv\Scripts\python.exe -m pytest -q tests/test_server_api.py`

结果：**18 passed in 4.45s**。

### 全量测试

命令：`.\.venv\Scripts\python.exe -m pytest -q`

结果：**860 passed, 1 failed, 2 xfailed, 3 warnings in 18.31s**。

唯一失败：

`tests/test_events.py::test_yolo_bbox_correction_uses_report_source_and_requires_approval`

该旧用例把 `input_path` 设为 `<project>/source.png`（uploads 外）并期望纠错返回 200；修复后按新安全边界返回 400。它与本次漏洞修复目标直接冲突，不能通过放开 uploads 外读取来保留。因任务限定不得修改 `tests/test_events.py`，本次保留该失败并如实记录；后续应仅把该用例的测试图片移到 `reports/uploads/` 下，再重跑全量测试。

## 结论

漏洞路径已在两个无 `frame` 入口统一封闭，正常 uploads 图片与显式视频帧行为均有回归测试。除上述与新安全策略冲突的旧用例外，全量其余测试通过。

## Lead 收尾复核（2026-12-18）

- 将旧用例 `test_yolo_bbox_correction_uses_report_source_and_requires_approval` 的图片迁到 `<project>/reports/uploads/sample_source/source.png`，断言仍覆盖正常纠错、pending→approved 流程和越界 bbox 拒绝；没有放宽安全边界来凑绿。
- 该用例 + `tests/test_server_api.py` + `tests/test_gui.py`：**28 passed**。
- 全量：**861 passed / 2 xfailed**，已无失败用例。
