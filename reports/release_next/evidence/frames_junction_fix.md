# frames 链接越界修复

- 分支 / 基线：`1218noon` / `c3c987d`；task-6。
- 范围：`app/server.py`、`tests/test_server_api.py`；未提交 Git。

## 根因与修复

原 correction 虽解析子路径，却把 junction 指向的外部目录当成真实 frames 根；media 使用 `send_from_directory`，不校验文件符号链接；frames 列表也跟随根 junction。

新增 `_resolve_report_frame_source`，要求解析后的 frames 仍是报告会话直接子目录，帧为其实际直接子文件且后缀合法。media、correction、frames 列表统一调用；根 junction 越界由 media/correction 返回 404/400，列表为空，合法帧仍返回 200。

## 验证

- 新增四类恶意文件名双端点回归：`../`、反斜杠、盘符绝对、UNC 均 400。
- Windows 根 junction 双端点实测拒绝；文件 symlink 双端点测试已加入，但本机 WinError 1314，故 2 项 skip，由 task-7 在有权限环境复验。
- `tests/test_server_api.py`：**28 passed, 2 skipped in 5.78s**。
- 全量 `pytest -q`：**874 passed, 2 skipped, 2 xfailed, 3 warnings in 24.72s**。
