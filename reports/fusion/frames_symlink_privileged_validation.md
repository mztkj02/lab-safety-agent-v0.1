# Frame 边界 symlink 复验 · 环境阻塞记录（task-7）

- 日期：2026-12-19 07:00（夜间低消耗核验）
- 目标：在支持文件符号链接的环境运行 `python -m pytest tests/test_server_api.py -q`，让 `test_report_frame_rejects_file_symlink_outside` 的 media/correction 两项不 skip 且越界返回404/400；不扩大源码改动。
- 结果：**BLOCKED_ENVIRONMENT（未完成复验）**。

## 本机核查

1. `wsl.exe --status`：返回“未安装适用于 Linux 的 Windows 子系统 / 未安装 Linux 发行版”提示（本机无可用 WSL）。  
2. `whoami /priv`：当前令牌有 SeChangeNotifyPrivilege 等，但**没有 SeCreateSymbolicLinkPrivilege**（未列出 Enabled/Disabled 条目）；对应 Windows 创建文件符号链接会报 `WinError 1314`，与原始 skip 原因一致。
3. 因此当前 Windows 会话无法创建 symlink 来跑那两项；不是源码/测试失败。

## 未做 / 不冒充

- **未运行**那两项不 skip 的复验，没有把 skip 记录成 pass。
- 未修改 `tests/test_server_api.py` 或降级成 junction/普通文件替代 symlink。
- 原测试仍按平台 skip（最新全量回归 2 skipped 即包含这些）。

## 解除条件（任一）

1. 用户在 Windows 开启 Developer Mode 或以管理员/有 `SeCreateSymbolicLinkPrivilege` 的账户重跑 `tests/test_server_api.py`；或
2. 在 Linux/macOS 或已安装 WSL 的环境 clone/pull `1218noon`（含本测试与源码），用对应虚拟环境安装依赖后运行；或
3. 用户授权临时提升/调整权限（本轮无审批，不做）。

届时按 task-7 原验收跑并写通过报告；当前**不标记完成**。
