# holdout r777 支持度与验收边界 r779

- **53条=25阳性（yes5/partial20）+28 no**；42 AI共识 +11用户裁决（r773 5 +r777 6）；非人工双标，仅内部研究。
- 类型支持：**试剂20（yes3/partial17）、热源3（yes1/partial2）、spill1（仅partial1）、packaging2（yes1/partial1）**；PPE按r773豁免（无正例）；**food_or_drink、container_bulging=0→abstain/人审**。
- **样本量现实**：只有试剂>10且多数partial；热源3、spill1、packaging2都太少→只能探索性，不能做单类召回/精度或验收结论。
- **独立mAP仍测不了**：holdout r777只有风险级标签、无独立对象bbox；A3容器GT228是17图dev（人画36+AI估计），非独立test；尚未在r777上跑任何模型。
- **现在能说**：存在53张新来源、与训练/dev可追溯隔离的候选holdout；4类至少有正例；缺口降级已接server。
- **不能说**：独立YOLO mAP≥90、端到端漏报<10%、7类全覆盖、验收/可公开。整体仍 **NO-GO**。
- 下一步证据：独立bbox标注/新来源；更多spill/packaging（及food/bulging）真实样本；冻结holdout上预注册盲测；来源授权/逐项许可。
