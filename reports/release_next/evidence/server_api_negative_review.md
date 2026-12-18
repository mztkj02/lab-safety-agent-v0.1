# 报告媒体负例复核

- 基线：初验 `e423f21`，修复基线 `c3c987d`；只读探针使用临时目录。
- 初验：三套件 **51 passed/5.70s**（18+21+12）。`../`、反斜杠、盘符绝对、UNC 上传名均仅存 uploads 时间戳目录；外部相对/绝对/反斜杠原图及 uploads 子 junction 为 **404/400**；frame 同类穿越为 **400/400**。
- 发现：frames 根 junction 指向外部 `outside.png` 时，`media?frame=outside.png`/correction 均 **200** 且返回外部字节；media 也未 resolve 文件 symlink。
- 修复复测：task-6 统一三处 frame 解析，根 junction 改 **404/400**、列表为空、合法帧 200。全量 **874 passed、2 skipped、2 xfailed/24.72s**；skip 为 symlink 权限（WinError 1314），待 task-7。
- 互认：与 ui-video-drop 确认视频/示例/上传均走 `/api/analyze` uploads 链路，兼容成立。
