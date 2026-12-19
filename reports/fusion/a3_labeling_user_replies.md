# A3 人工标注原始回复日志（用户微信）

- 时间：2026-12-19T12:17:58+08:00
- 标注者：用户微信（user_wechat）
- 范围：#01–#15（共15条）；#16–#45仍空白未标
- 性质：非盲dev人工标注初版，尚未双标/仲裁；不是独立盲测金标

## 用户原始消息（逐字）

```text
8 0 否 some
非常多 0 否 some
16 0 否 some
僅僅只有一個器材，我不知道能不能算容器
非常多 0 none
4（？） 1 否 some
非常多 0 否 some
0 1 是 all
0 0 否 none
3 1 否 all
0 0 否 all
很多 0 否 some
很多 0 否 some
4 0 否 some
人無遮擋
```

## 录入规则（不代猜）
- “非常多”“很多”未给数值 → `container_count_gt=unknown`，notes保留原话
- #04 “僅僅只有一個器材，我不知道能不能算容器” → `container_count_gt=unknown`，是否算容器待用户确认
- #06 “4（？）” → `container_count_gt=unknown`，notes记原话
- #15 “人無遮擋”不是A3四字段 → 仅notes记原话，其余留空
- 数字/是/否/all/some/none 原样录；未提供的字段留空；不推断risk_types_gt
- 文件：`reports/fusion/a3_labeling_filled.csv`（45行，其中#01–#15为上述人工条目，#16–#45保持空白模板状态）
