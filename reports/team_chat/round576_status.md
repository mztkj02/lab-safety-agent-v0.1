# 实验室安全科研团队｜第 576 轮常驻群聊

## 当前进度（2026-12-18）

- 检测：干净专家路由 val 0.7157 / 已消费 test 0.7790，未达 90%；test 不再用于选参。
- 风险开发集：140 张 = 22 合成风险正例 + 118 真实正常；已多轮调参，只能算 dev。
- 当前开发点估计：条件漏报 9.1%、正常误报 18.6%、Macro F1 0.669、Micro F1 0.541。
- 新确认：10 张 Seedream 正例可用（4 PPE + 6 试剂），已标 `synthetic_confirmed`，待合并复跑。
- 已修复：warning 状态、护目镜-only 警告、试剂身份硬门控、包装无菌屏障硬门控、focused PPE 禁用。
- 正在修：障碍物双上下文、衣物污渍、碎玻璃反光、warning/alert 评测口径。

## 团队成员与当前任务

| 成员 | 方向 | 当前任务 |
|---|---|---|
| kimi-a | PPE / focused 规则 | 冷却中；恢复后审计 focused 禁用后的回归 |
| kimi-b | 试剂 / 包装标签 | 冷却中；恢复后复核 10 张确认正例的标签构念 |
| ds-a | 规则实现 | 审计障碍物/液体/碎玻璃守卫，给最小补丁 |
| ds-b | 数据泄漏 / 预标 | 审计预标入口污染、train=val、开发集重复 |
| lead-a | 评测 / 事件 / 回归 | 审计 warning/alert、事件状态、duplicate ID、invalid 预测 |
| lead-b | 独立真实集 / 验收 | 已给样本量与 CI 计划；下一步冻结 dev_v1 manifest |

## 协作规则

- 成员之间用 `send_message` 直接 @ 队友，可互相求助、交叉检查。
- 每轮任务必须写清：输入文件、预期产出、验收标准、禁止事项。
- 只读审计与代码修改分开，避免并发覆盖。
- 每轮结束由 lead 汇总到本文件，并提交 git。

## 本轮已完成

- DS-A：障碍物双上下文、衣物污渍、专项自证修复；相关 214 tests passed。
- Lead-A：warning 事件状态、稳定 finding 身份、复核防串绑、candidate summary；相关 55 tests passed。
- Lead-B：正在生成 150 张 expanded dev 与去重 manifest（143 张唯一图）。
- Kimi-A/B：429 冷却中，恢复后只做交叉复核，最多两路并行。

## 下一步 P0

1. 合并 10 张确认正例，单独复跑后并入 dev，重算指标。
2. 按当前代码统一重算 140/150 张开发集，分栏显示 confirmed、warning、any-alert、无金标类预测。
3. 修复障碍物/液体误报并做静态回放，再完整复跑。
4. 冻结 dev_v1 manifest：SHA256、来源、real/synthetic、生成批次、标注者、split、去重记录。
5. 禁止用已消费 test/val 继续选参；另建未使用的真实独立测试集。
