# 报告媒体独立负例复核

- 基线：`1218noon@e423f21`；只读及临时目录测试。
- 测试：项目 venv 下三套件 **51 passed / 5.70s**（server_api 18、events 21、gui 12）。
- 通过：`api_analyze` 的 `../`、反斜杠、盘符绝对、UNC 文件名均仅写入 `reports/uploads/<时间戳>`；外部相对/绝对/反斜杠原图及 uploads 子 junction，media/纠错分别 **404/400**；frame 的同类穿越均 **400/400**。
- **不通过**：将 `reports/sessions/s1/frames` 设为指向外部目录的 junction，内置 `outside.png`；`GET /api/report/s1/media?frame=outside.png` 与对应 YOLO correction 均 **200**，媒体字节等于外部文件，帧列表也列出其名。另 media 的 frame 分支未 resolve 文件 symlink；本机 WinError 1314，未动态测此子项。
- 结论：上传/原图边界通过，frame 链接边界未通过；跟进共享 **task-6**。
- 互认：ui-video-drop 的真实 Edge 视频/示例/上传均汇入同一 `/api/analyze` uploads 链路，双方确认兼容仍成立；junction 属另一边界。
