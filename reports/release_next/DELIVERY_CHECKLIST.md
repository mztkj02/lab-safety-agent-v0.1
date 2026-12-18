# 增量候选交付清单

| 状态 | 交付项 | 口径 |
|---|---|---|
| [x] | `README.md` | HEAD、增量范围、NO-GO 与验收边界 |
| [x] | `incremental_6e26ab2_to_b0ac939.patch` | week-1 tag → b0ac939；含文本与 UI 示例二进制 |
| [x] | `release_manifest.json` | 冻结 commit、dirty 状态、文件/证据哈希、开关和盲测状态 |
| [x] | `source_status.txt` | 打包时 porcelain 状态；dirty 内容不混入增量补丁 |
| [x] | `pytest_full.txt` | 默认关闭开关的全量原始日志 |
| [x] | `SHA256SUMS.txt` / `verify_release.py` | 包完整性、冻结 commit 与语义校验 |
| [x] | `VERIFICATION.md` / `verification_result.json` | 实际 verifier 运行结果；PASS 不代表风险验收 |
| [x] | LabScope 与浏览器行为证据 | 拖放、视频、焦点、详情保留、390px 视口 |
| [x] | 媒体 / frames 安全证据 | uploads 原图边界；junction、symlink、穿越与合法帧回归 |
| [x] | 默认关闭开关 | `RISK_FORECAST_ENABLED`、试剂窄豁免均 default off |
| [x] | 最新软件回归 | **874 passed / 2 skipped / 2 xfailed** |
| [x] | blind_v1 | **FAIL / frozen / 本次未重跑**；19 张、8 FN、42.11% |
| [x] | blind_v2 | **pending / freeze=false / 非金标**；授权未获得 |
| [x] | 整体安全验收 | **NO-GO** |
| [ ] | Windows 有权限环境 symlink 复验 | 2 项本地 skip（WinError 1314），不能记为已实测通过 |
| [ ] | blind_v2 授权、人审、冻结与单次盲测 | 未完成前不得转为金标或宣称风险验收 |

本目录不依赖或覆写 `reports/release`，没有修改旧 tag，也没有在本任务中修改 `app/src/ui/tests`。
