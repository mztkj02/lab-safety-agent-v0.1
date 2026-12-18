1. **上传文件名未做安全校验，可路径穿越并在任意位置写文件**（`api_analyze`）
   - `safe_name = Path(upload.filename).name` 在 POSIX 上只剥离 `/`，不剥离 Windows 的 `\`。例如上传 `..\..\evil.jpg`，`saved = upload_dir / safe_name` 会解析到 `reports/evil.jpg`（或按 `..` 数量继续向上）。
   - 同时 `Path(upload.filename).suffix` 只看最后一段扩展名，这类名字仍能通过 `ALLOWED_SUFFIXES` 校验。
   - 结果：只要进程有写权限，就能在 `reports/uploads` 之外创建/覆盖文件；至少可破坏 `reports` 下数据，若目标目录可写还可能覆盖配置/代码。应对文件名同时拒绝 `/`、`\`、绝对路径、`.`/`..`，并用 `resolve()` 校验最终路径必须位于 `upload_dir` 内。

2. **`/api/report/<sample_id>/media` 与 YOLO 纠错接口信任报告里的 `input_path`，可读/处理任意本地图片**（`api_report_media`、`api_yolo_correction_create`）
   - 未传 `frame` 时直接：
     ```python
     source = Path(str(report.get("input_path") or "")).expanduser()
     if not source.is_absolute():
         source = project_root / source
     ...
     return send_file(source)
     ```
   - 没有限制 `source` 必须位于本次上传目录/会话目录，也没有 `resolve()` 后的根目录约束。只要某个报告 JSON 的 `input_path` 被写成绝对路径或 `../../...`，`/api/report/<id>/media` 就会把该图片返回；YOLO 纠错接口也会读取它并以其尺寸校验 bbox。
   - 这既是任意本地图片文件读取，也让“上传/报告”边界失效。应只允许读取该报告对应的上传文件（或明确白名单目录），并拒绝报告外的路径。

3. **静态文件路由会拦截所有未匹配的 API 路径，导致错误处理与预期不一致**（`static_files` + `not_found`）
   - `@app.get("/<path:filename>")` 会匹配 `/api/...` 这类 GET 路径；当 `ui_dir` 中不存在对应文件时，`send_from_directory` 抛出 404，最终由 `not_found` 返回 `{"error": "接口不存在"}`。
   - 这本身不一定泄露文件，但会让所有拼错的 GET API 都进入静态文件查找逻辑，且非 API 的 404 也被统一成 JSON，容易掩盖路由/静态资源配置错误。建议把静态路由限制为明确的前缀（如 `/ui/<path:filename>` 或仅白名单资源），并对 `/api/` 直接走 API 404。