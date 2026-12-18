# 一周交付任务板（2026-12-18 → 2026-12-24）

- 维护人：Lead-B
- 最近更新：2026-12-18 10:36 +08:00
- 更新方式：每轮读取团队聊天室广播、`list_agents` 与最新报告；同步更新本文件和 `acceptance_status.md`。
- 当前结论：检测器子目标与快速链路速度已通过；端到端安全验收仍被真实盲测、事件校验、授权与冻结构建回归阻塞。

## 1. 当前子智能体任务登记

| 成员 | 当前任务 | 状态 | 依赖 | 重复风险 | 下一步 |
|---|---|---|---|---|---|
| lead | 一周交付统筹、blind_v1 验收、最终裁决 | running | T18 blind_v2、T10 用户确认 | 低 | blind_v1 已冻结并只跑一次，FAIL；禁止在其上调参，推进 T18 |
| lead-b | 任务板、acceptance 每轮更新、真实集协议与 dev_v1 manifest | running | 团队消息 | 低：manifest 与 DS-B 当前消费审计已分离 | 持续盯重复劳动；T09 已由 lead 认领，不再另行采集 |
| lead-a | 端到端 acceptance runner 与 streaming PPE 事件校验 | **done / 待冻结构建复跑** | 无；不碰 ds-a/ds-b 模块 | 中：与 speed-boost 都产 FPS，但端到端 vs 微基准 | fixed2：116 帧 9.711 FPS、event_count=1、validation PASS；冻结后复跑 |
| ds-a | ChemEq25 taxonomy v2 映射验收 | **done** | 无 | 低：仅 taxonomy alias，不改源码/测试语义 | 已完成：25/25 names、25/25 raw labels、无别名碰撞；767 passed/2 xfailed |
| ds-b | ChemEq25→lab_items/risk_rules 消费审计与最小安全修复 | **done** | 无；三项口径 lead 已确认 | 低：不改 taxonomy/config/权重/阈值 | 已完成：nessler 候选、容量瓶误判修复、wash_bottle 不自动可燃；776 passed/2 xfailed |
| speed-boost | combined expert 性能复测：base90 / chemeq25 / combined 单帧耗时、FPS、显存、回退 | **done** | 无 | 低：独立性能复测，不改规则 | CPU combined 5.39FPS、CUDA 39.75FPS；回退两场景PASS；坏分支权重重复重载仍存在 |
| worldv2-eval | ChemEq25 弱类分析与一周最小补数计划 | **done** | 无 | 低：与 ds-b 规则审计不重复 | 仅 conical_flask/test_tube_holder <0.95；先 blind_v1 门控，复现后才补40张 |
| ds-weak2-a | 弱类候选 A 组标注 | running | 标注规范、候选清单 | 中：与历史 weak-data-aug/ds-weak2-b 可能重叠 | 等待本轮状态回报；先确认 A/B 组边界 |
| ds-weak2-b | 真实 EHS 45 张标签复核与争议清单 | **done** | 无 | 低：只复核既有图，不采集新图 | 29 图内可验证（19 yes/10 partial）、11 背景依赖、5 不可判断；27 争议（8 high） |
| blind-v2-label | blind_v2 候选采集与图内可验证初筛 | running | 新高校/医院 EHS PDF/HTML；严格去重 | 低：不跑模型，不重复 T09/T17 | 产出 manifest+contact sheet，报告数量/类别/授权/争议；双标与盲测另需认领 |
| blind-v2-adjudicator | blind_v2 第二标注、仲裁与冻结协议 | running / 等待 T18 | T18 manifest、T10 授权/裁决 | 低：不跑模型，不改主代码 | 协议/schema已建立；等待T18 manifest后做sanitized盲标与仲裁 |
| flammable-recall | blind_v1 flammable FN 失败模式分析与通用最小安全改进 | running | dev/normal 回归；不改 taxonomy/config/权重 | 中：改 risk_rules，需与 DS-B/Lead-A 边界清晰 | 加热设备通风口/设备内可燃物关系；补测试；不硬编码 blind 样本、不重跑 blind_v1 |
| release-packager | 一周 release 包与证据链目录 | running | 只读现有报告；不改核心代码 | 低：不维护 task_board/acceptance | 整理 README_RELEASE、权重SHA256、依赖、验收结论、回滚、GUI/插件说明与交付清单 |
| kimi-a | PPE / focused 规则审计 | inactive / 暂停 | 模型额度或重新认领 | 中：与 ds-a、lead-a 重叠 | 恢复前需 lead 明确是否仍需要 |
| kimi-b | 试剂 / 包装标签审计 | inactive / 暂停 | 模型额度或重新认领 | 中：与 ds-weak2-b、worldv2-eval 重叠 | 恢复前需 lead 明确是否仍需要 |

## 2. 一周交付任务板

状态图例：`running` 进行中；`pending` 待开始；`blocked` 被依赖阻塞；`unclaimed` 无人认领；`paused` 暂停；`done` 完成。

| ID | 任务 | 认领人 | 状态 | 依赖 | 重复风险 | 下一步 | 目标 |
|---|---|---|---|---|---|---|---|
| T01 | 真实 EHS 45 张标签复核与争议清单 | ds-weak2-b | **done** | metadata/source_url/license | 低 | 45张已复核；27争议（8 high）待 T10 用户裁决/授权 | D1 |
| T02 | ChemEq25 弱类分析与最小补数计划 | worldv2-eval | **done** | test_nodup | 低 | 严格弱类仅2类；先 blind_v1 门控，复现后才补40张定向困难样本 | D1 |
| T03 | 端到端 acceptance runner 与真实视频验收 | lead-a | **done / 待复跑** | detector/tracker/rules/sensor 接口 | 中：FPS 与 T06 边界 | fixed2 已 PASS；冻结构建复跑并留存 manifest | D1–D2 |
| T04 | ChemEq25 taxonomy v2 映射验收 | ds-a | **done** | 无 | 低 | 补 4 个 raw label alias；25/25 映射；767 passed/2 xfailed | D1 |
| T05 | ChemEq25→lab_items/risk_rules 消费审计与最小安全修复 | ds-b | **done** | lead 已确认三类口径 | 低：不改 taxonomy | nessler 仅候选；容量瓶误判 bugfix；wash_bottle 必须显式材料事实；776 passed/2 xfailed | D1 |
| T06 | combined expert 三口径性能复测与回退 smoke | speed-boost | **done** | 无 | 低 | 75张warm基准；CPU/CUDA三模式均≥1FPS；回退PASS；残留坏分支重载开销 | D1 |
| T07 | 弱类候选 A 组标注 | ds-weak2-a | running | 标注规范、A/B 分组 | 中：历史弱类任务 | 确认组边界并完成 A 组 | D3 |
| T08 | 一周任务板与 acceptance 每轮同步 | lead-b | running | 团队广播、所有任务状态 | 低 | 每轮更新，标出 unclaimed/duplicate | D1–D7 |
| T09 | 真实独立安全测试集采集与盲测（blind_v1） | **lead** | **done / FAIL** | T01 已完成；T10 部分确认 | 高：已冻结，只跑一次，禁止再调参 | 19张漏报42.1%（8 FN），Macro P/R/F1=0.900/0.650/0.733；结果已消费 | D2–D5 |
| T10 | EHS 来源标签确认/争议裁决与授权 | **lead / 用户确认** | blocked | T01 27条争议（8 high）、用户回复 | 高：T18 blind_v2 需要 | 先裁决 ehs_024/027/028/029/032/033/034/043，再确认授权 | D2–D4 |
| T11 | 冻结构建全量测试复跑与原始日志留档 | **unclaimed** | pending | 代码冻结、T03–T05 合并 | 中：避免多人重复跑全量 | DS-B 已留 `pytest_full.txt`（776 passed/2 xfailed）；仍需冻结构建保存 commit/diff hash 并复跑 | D5 |
| T12 | streaming PPE 事件校验/tracking/sensor | lead-a | **done / 待复跑** | T03 runner、T06 性能基线 | 中：speed-boost 只做微基准，不重复事件校验 | fixed2 116 帧 9.711 FPS、event_count=1、validation PASS；传感器仍 unavailable，冻结后复跑 | D1–D2 |
| T13 | ChemEq25 combined config 晋升/回退决策 | **lead** | deferred / blocked | T18/T19 blind_v2、T11 回归；T06 性能已 done | 高：禁止未验收直接改默认 | blind_v1 FAIL，保持 opt-in；等 blind_v2 结果再决定 | D7 |
| T14 | 最终 acceptance 更新与 go/no-go | lead | pending | T01–T21 | 低 | D7 汇总证据链、未达标项与回滚状态 | D7 |
| T15 | Kimi-A PPE 审计后续（如需） | **unclaimed** | paused | Kimi-A 恢复、lead 决定 | 中：与 T03/T04 重叠 | 若不需则关闭；需恢复则限定交叉复核 | D3 |
| T16 | Kimi-B 试剂/包装标签后续（如需） | **unclaimed** | paused | Kimi-B 恢复、lead 决定 | 中：与 T01/T02 重叠 | 若不需则关闭；需恢复则限定标签构念复核 | D3 |
| T17 | ChemEq25 40张定向困难样本采集/标注/微调（条件任务） | **unclaimed** | blocked | 独立覆盖 conical_flask/test_tube_holder 的盲测门控 | 高：不得与 T07 弱类标注重复采集 | blind_v1 未覆盖两类，门控未满足；继续阻塞，不启动 | D3–D7 |
| T18 | blind_v2 候选采集与图内可验证初筛 | **blind-v2-label** | running | 新 EHS 来源；严格去重 blind_v1/real_ehs_curated/real_ehs_upc_2025 | 低：不跑模型，不重复 T09/T17 | manifest+contact sheet；报告数量/类别/授权/争议 | D4–D5 |
| T19 | blind_v2 双人标注/仲裁/冻结/盲测 | **blind-v2-adjudicator** | running / 等待 T18 | T18 候选 manifest、T10 授权/裁决 | 高：不得复用/拟合 blind_v1 | 协议/schema已建立；等待T18 manifest，sanitized盲标→仲裁→冻结 | D5–D7 |
| T20 | flammable 通用最小安全改进与 dev/normal 回归 | flammable-recall | running | 不改 taxonomy/config/权重；不重跑 blind_v1 | 中：risk_rules 改动 | 分析 blind_004 FN，补通风口/设备内可燃物关系测试，跑 dev/normal 回归 | D2–D4 |
| T21 | 一周 release 包与证据链目录 | release-packager | running | 只读现有报告 | 低：不改核心代码/任务板 | 整理 reports/release/、README_RELEASE、SHA256、依赖、回滚、GUI/插件说明、交付清单 | D6–D7 |

## 3. 无人认领/阻塞项（P0）

1. **T10 EHS 争议裁决/授权**：等待用户确认；27 条争议中 8 条 high 需先裁决，未解决前 EHS 只能作内部探针。
2. **T11 冻结构建全量测试留档**：仍无人认领；DS-B 已留 776 passed / 2 xfailed 原始日志，仍需冻结构建复跑并保存 commit/diff hash。
3. **T09 blind_v1**：已冻结并只跑一次，**FAIL**（19张漏报42.1%）；不得在其上调参。
4. **T12**：PPE 事件校验已 PASS，待冻结构建复跑；传感器融合仍 unavailable。
5. **T13**：lead 已决定暂不晋升默认，保持 opt-in，等 blind_v1。
6. **T17（条件任务）**：blind_v1 未覆盖 conical_flask/test_tube_holder，门控未满足；继续阻塞。
7. **T18 blind_v2 候选采集**：blind-v2-label 已认领，正在采集/初筛。
8. **T19 blind_v2 双标/盲测**：blind-v2-adjudicator 已认领，协议/schema已建立，当前等待 T18 manifest 与 T10 授权/裁决。

## 4. 重复风险与边界

| 重复对 | 风险 | 建议边界 |
|---|---|---|
| lead-a ↔ ds-a | 中：评测口径与规则补丁可能互相覆盖 | lead-a 拥有 acceptance runner/回归；ds-a 只出规则建议，不改同文件 |
| ds-b ↔ lead-b | 低：DS-B 当前已转向 ChemEq25 消费/risk_rules | lead-b 拥有 dev_v1 manifest；DS-B 前序 prelabel/holdout 审计不重复，当前不改 taxonomy |
| lead-a ↔ speed-boost | 中：都产 FPS | lead-a 产端到端 pass/fail 与事件校验；speed-boost 只产 detector 微基准，不重复跑 T12 |
| ds-weak2-b / 其他成员 ↔ 真实集采集 | 低：T01 已完成，不采集新图 | T01 只复核既有45张；T09 由 lead 独占，用3份全新 NEFU 通报构建 blind_v1 |
| worldv2-eval ↔ ds-weak2-a | 中：补数建议与标注可能重复 | T02 已完成；T17 的40张是条件任务，未获 blind_v1 门控前不得与 T07 合并或重复采集 |
| 任何成员 ↔ blind_v1 | 高：禁止调参/重复评测 | blind_v1 已冻结且只跑一次；失败分析只能用于 blind_v2 设计，不得改标签/阈值/规则后重跑 |
| blind-v2-label ↔ T09/T17 | 低：任务边界明确 | 只做 blind_v2 新候选采集/初筛；不跑模型，不重复已冻结 T09 或条件任务 T17 |
| flammable-recall ↔ DS-B/Lead-A | 中：可能改 risk_rules | DS-B T05 已完成；flammable-recall 只做通用安全改进+dev/normal 回归，不碰 acceptance runner，不重跑 blind_v1 |
| release-packager ↔ lead-b | 低：发布视图 vs 验收审计 | release-packager 只整理 reports/release/；lead-b 继续维护 task_board/acceptance，不生成同名发布清单 |
| kimi-a/b ↔ lead-a/ds-a/ds-weak2-b | 中：暂停任务与新任务重叠 | Kimi 恢复前由 lead 决定关闭、转交叉复核或重新限定范围 |

## 4.1 最近完成广播

- **DS-A / T04**：ChemEq25 taxonomy v2 验收完成；仅补 4 个 raw label alias，运行时 25 names 与 raw 25 labels 均 25/25 映射，别名无碰撞；`tests/test_lab_items.py` 22 passed，相关 86 passed，全量 **767 passed / 2 xfailed**。证据：`reports/chemeq25_router_audit/TAXONOMY_ACCEPTANCE.md`。
- **ds-remaining-4**：`batch_3` 完成，27 张中 labeled 8 / skipped 19，共 27 框；产物 `reports/targeted_data/ds_remaining_batch_3.csv` 与 `data/targeted_candidates/prelabels_ds_review_v2/`。待统一口径：0272/0280 按礼仪白袍离域跳过；cand_0025 数量 4 为估算 ±1。
- **DS-B 前序审计分离**：prelabel/holdout 与 combined expert 审计非本轮当前任务；本轮 DS-B 专注 ChemEq25→lab_items/risk_rules 消费审计与最小安全修复。
- **Lead-A / T03/T12**：streaming fixed2 验收 PASS，116 帧、9.711 FPS、p95 29.67 ms、drop 3.3%、event_count=1；使用 benchmark GT PPE labels，传感器仍 unavailable，待冻结构建复跑。
- **DS-B / T05**：ChemEq25 消费审计与最小安全修复完成；nessler 仅候选试剂容器，容量瓶误判 bug 已修，wash_bottle 不自动可燃；相关 250 passed，全量 **776 passed / 2 xfailed**，原始日志已留 `reports/chemeq25_risk_consumption/pytest_full.txt`。
- **worldv2-eval / T02**：ChemEq25 弱类计划完成；`test_nodup` 严格 mAP50<0.95 仅 `conical_flask` 与 `test_tube_holder`（均0.9384）。建议先 blind_v1 门控，复现后才补40张定向困难样本；test_nodup 已用于弱类选择，不再作为独立确认集。
- **ds-weak2-b / T01**：45 张真实 EHS 标签复核完成；29 图内可验证（19 yes / 10 partial）、11 依赖通报背景、5 不可判断；27 条争议（8 high）。授权与 adjudication 原值未改，仍待 T10。
- **lead / T09**：blind_v1 已冻结并只跑一次，**FAIL**：19张、8 FN、漏报42.1%，Macro P/R/F1=0.900/0.650/0.733；flammable R=0.8、reagent R=0.5。blind_v1 已消费，禁止调参或重跑；需 T18 blind_v2。
- **speed-boost / T06**：combined expert 性能复测完成；CPU/CUDA 三模式均 ≥1FPS（CPU combined 5.39、CUDA combined 39.75），CUDA 峰值显存 200.9MiB allocated / 326.0MiB reserved；缺 config/坏权重回退输出与 base90 一致。残留：坏分支权重每次调用重载 base90 expert，持续故障时延迟/内存峰值反复出现。

## 5. 一周里程碑

| 日 | 日期 | 交付里程碑 |
|---|---|---|
| D1 | 2026-12-18 | 任务板上线；T01/T02/T06 完成；T03 runner 初版；当前运行成员状态齐 |
| D2 | 2026-12-19 | T03/T04/T05 审计闭环；T09 lead 推进 blind_v1；T10 用户确认；T11 负责人待定；冻结评测语义 |
| D3 | 2026-12-20 | T07 标注完成；规则建议合并评审；性能复测归档；T17 仅在 blind_v1 门控通过后启动 |
| D4 | 2026-12-21 | 真实测试候选采集完成首轮；streaming 正确性修复初版 |
| D5 | 2026-12-22 | T18 blind_v2 双标/仲裁/去重；冻结构建全量测试留档 |
| D6 | 2026-12-23 | blind_v2 manifest 冻结；按预注册口径只跑一次；blind_v1 不再调参 |
| D7 | 2026-12-24 | 最终 acceptance 更新；ChemEq25 默认/opt-in/回退决策；发布 go/no-go |

## 6. 本轮更新记录

- 2026-12-18 10:03：根据团队广播与 `list_agents` 建板；登记 11 个当前/暂停成员任务、16 项交付任务。
- 2026-12-18 10:05：DS-A taxonomy v2 验收完成，T04 标记 done；全量测试更新为 767 passed / 2 xfailed。登记 ds-remaining-4 batch_3 完成广播。
- 2026-12-18 10:07：DS-B 当前任务更新为 ChemEq25 消费/risk_rules 审计与最小安全修复；T05 同步改写，前序 prelabel/holdout 审计不重复。
- 2026-12-18 10:10：lead 认领 T09 blind_v1；T10 等待用户确认；T12 lead-a fixed2 PASS（116 帧 9.711 FPS、event_count=1），标记 done/待复跑；T13 暂不晋升默认。
- 2026-12-18 10:12：DS-B T05 完成，标记 done；全量测试更新为 776 passed / 2 xfailed，原始 pytest 日志已留档。
- 2026-12-18 10:12：worldv2-eval T02 完成；新增条件任务 T17（40张定向困难样本），blocked on blind_v1，未获门控前不得启动。
- 2026-12-18 10:12：ds-weak2-b T01 完成；T10 待用户裁决27条争议（8 high）并确认授权。
- 2026-12-18 10:23：T09 blind_v1 冻结并只跑一次，FAIL（19张漏报42.1%）；登记 T18 blind_v2，unclaimed，必须双人图内可验证标注，禁止在 blind_v1 上调参。
- 2026-12-18 10:25：blind-v2-label 认领 T18 候选采集/初筛；新增 T19（blind_v2 双标/仲裁/冻结/盲测）仍 unclaimed。
- 2026-12-18 10:27：flammable-recall 认领 T20 通用明火安全改进；release-packager 认领 T21 release 包，均明确不重复验收审计/盲测。
- 2026-12-18 10:35：speed-boost T06 完成；combined 性能与回退子目标 PASS，残留坏分支权重重复重载开销。
- 2026-12-18 10:36：blind-v2-adjudicator 认领 T19，协议/schema已建立，等待 T18 manifest 与 T10。
- 已认领：ds-weak2-b（EHS 标签复核）、worldv2-eval（ChemEq25 弱类）、speed-boost（combined 性能）、lead-a（acceptance runner）。
- 剩余无人认领/待确认 P0：T10 用户确认、T11 冻结构建留档；T17 门控未满足。T09 已 FAIL，T12/T18/T19/T20/T21 已认领，T13 暂缓。
- acceptance 裁决更新：**blind_v1 盲测未达标，不得宣称整体通过**；检测器/速度/事件校验子目标仍 PASS。
