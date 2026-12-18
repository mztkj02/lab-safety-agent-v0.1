# 主动取证 dev 零 API dry-run（task-36 follow-up）

- 日期：2026-12-19；基线 `73cd3fd` + `6482f0e`
- 范围：189 份既有 dev 报告只读重放 `plan_active_evidence`；**未调用模型/未裁剪/未改报告/未跑 blind_v1**。
- 内存配置：`enabled=true`（模块默认 max_requests=2, max_calls=4, max_tokens=1200, timeout_s=8.0, retries=1, low_conf<0.85）；默认仓库配置不变。

## 总览

| 指标 | 数值 |
|---|---:|
| 报告/样本 | 189 |
| finding 总数 | 437 |
| 产生 ≥1 请求的样本 | 22 (11.6%) |
| 生成请求（待取证） | 30（每100样本 15.9） |
| skipped finding | 407 |
| 成功读取图像尺寸 | 189 份；缺图 0 份 |

### 请求触发原因

| reason_code | 请求数 |
|---|---:|
| evidence_boundary | 2 |
| uncertain | 28 |

### 跳过原因

| reason_code | finding 数 |
|---|---:|
| max_requests | 9 |
| no_reliable_bbox | 105 |
| not_triggered | 75 |
| rejected | 218 |

### 请求按风险类型

| risk_type | 请求数 |
|---|---:|
| flammable_near_heat | 4 |
| reagent_management | 26 |

## 逐组

| 组 | 报告 | finding | 有请求样本 | 请求数 | requests/100样本 | skipped | no_reliable_bbox | max_requests | not_triggered |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 140 | 307 | 16 | 21 | 15.0 | 286 | 76 | 4 | 49 |
| normal | 30 | 65 | 2 | 3 | 10.0 | 62 | 12 | 0 | 4 |
| real_ehs | 19 | 65 | 4 | 6 | 31.6 | 59 | 17 | 5 | 22 |

## `no_reliable_bbox` 分布（为什么主动取证还不够）

合计 **105** 条 finding；按风险类型/状态：

| risk_type | status | 条数 |
|---|---|---:|
| ppe_missing | uncertain | 42 |
| spill_or_obstruction | uncertain | 26 |
| ppe_missing | confirmed | 14 |
| reagent_management | uncertain | 10 |
| spill_or_obstruction | confirmed | 6 |
| ppe_missing | warning | 3 |
| reagent_management | confirmed | 3 |
| flammable_near_heat | uncertain | 1 |

按样本组：

| 组 | risk_type | status | 条数 |
|---|---|---|---:|
| clean | ppe_missing | uncertain | 37 |
| clean | spill_or_obstruction | uncertain | 16 |
| clean | ppe_missing | confirmed | 6 |
| clean | spill_or_obstruction | confirmed | 6 |
| real_ehs | ppe_missing | confirmed | 6 |
| real_ehs | spill_or_obstruction | uncertain | 6 |
| clean | reagent_management | uncertain | 5 |
| normal | ppe_missing | uncertain | 5 |
| normal | spill_or_obstruction | uncertain | 4 |
| real_ehs | reagent_management | uncertain | 4 |
| clean | ppe_missing | warning | 3 |
| clean | reagent_management | confirmed | 2 |
| normal | ppe_missing | confirmed | 2 |
| clean | flammable_near_heat | uncertain | 1 |
| normal | reagent_management | uncertain | 1 |
| real_ehs | reagent_management | confirmed | 1 |

高频 location（仅作诊断，**不当 bbox/zone 使用**）：

- **flammable_near_heat**：画面(30%,50%)×1
- **ppe_missing**：图片中心×7、画面中心×5、实验室中央×4、画面中央×4、图片右侧×2、操作台前×2、左上角×2
- **reagent_management**：右下角×2、右侧×2、bulging_02.png×1、food_02.png×1、左上角×1、左下角×1、冰箱下层中间×1
- **spill_or_obstruction**：化学实验室中央×9、右侧冰箱前×2、化学实验室入口处×2、实验室中央×2、右侧×2、central-right×1、厨房台面上×1

## 结论与边界

- 该 dry-run 能回答“有多少不确定项**可定位**且值得定向重问”；不能回答“重问后提升多少召回”。
- 大量 `no_reliable_bbox` 意味着 real 报告的 finding 多数没有可用坐标；接入时靠检测/人员框或明确 zone 才能主动裁剪，不能盲裁。
- 本 dry-run 未使用 API、未改配置；主动取证仍默认 off，待独立 dev shadow A/B 与人工评审（预注册指标：增量 TP/FP、ΔFPR、uncertain转化、调用/token/耗时；建议 ΔTP<2 或 ΔFP>0 即停；不碰 blind_v1）。

- JSON（逐样本请求明细）：`reports\fusion\active_evidence_dev_dry_run.json`
- 脚本：`scripts/active_evidence_dev_dry_run.py`
