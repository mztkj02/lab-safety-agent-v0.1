# 后续可接活清单

1. **有权限的 Windows symlink 复验**：在可创建文件 symlink 的环境运行 frames/media/correction 回归，补齐当前 2 项 WinError 1314 skip；不得把 skip 写成 PASS。
2. **blind_v2 授权闭环**：由用户确认 6 家机构的有权部门与正式收件渠道并自行发送；保留回执，独立核验主体、图片、用途、派生物与期限。未回复或范围不明继续 `pending_permission / freeze=false`。
3. **blind_v2 人审与冻结**：处理 25 条 hard disagreement 和 provisional-no 复核队列；只有授权与双人/仲裁语义均满足后才可冻结为金标。当前 89 yes / 36 partial / 22 no 全是临时状态。
4. **独立 blind_v2 单次盲测**：冻结后按预注册口径只跑一次，保存 commit/diff hash、原始日志和漏报置信区间；不得重跑或调参 blind_v1。
5. **可选能力独立评估**：风险预测与试剂窄豁免继续默认 off；若需启用，在新 dev / blind_v2 影子 A/B 单独立项，不能用 874 测试或 blind_v1 post-hoc 回放替代真实验收。
6. **发布维护**：后续仅文档 commit 可沿用 b0ac939 代码基线并追加说明；任何 `app/src/ui/tests`、权重或配置默认行为变化，都必须新建增量包、重跑全量回归并重新裁决。

**整体 GO 的唯一前提是独立真实风险门禁通过；软件回归、GUI smoke、哈希校验均不能替代它。**
