# 媒体边界兼容审查

**结论：通过，无 blocker。** 只读审查。

- 上传存入 `reports/uploads/<时间戳>/`（server.py:345-352），pipeline 原样记录 `input_path`，符合边界。
- 示例缩略图来自 `ui/examples`，点击后 fetch→Blob→File→setFile，再 POST `/api/analyze`，不会被拦截。
- sessions 六份旧图片报告均指向 uploads 且文件存在，可继续显示。评测目录的 `data/` 输入不被产品 API 读取，非当前回归；若导入 sessions，原图/框选将不可用，属有意收紧，不能放开目录穿越。
- 双方确认：lab-scope-a11y 不改 sampleGrid/useSample/runAnalysis；stage drop 已删除遮罩排除条件，三类输入仍走同一上传链路。未另跑测试。
