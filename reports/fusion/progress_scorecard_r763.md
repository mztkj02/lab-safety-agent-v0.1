# 进度记分卡更新（r763；2026-12-20 04:00 +08:00）

## 结论
- **整体仍 NO-GO**；未获独立验收（mAP≥90/漏报<10）证据；不能claim完成。
- 用户r761五条决定已落地：扩展危害口径、normal30四帧risk、blind_v2模型共识金标、10框人工确认图已发微信（等你回复A1–A10）。
- 六步粗评约 **55%**（离45%）；硬验收仍约 **20–25%**（离75–80%）。数据/gold/工程推进明显，但独立人工对象框+有效检测器+来源授权仍是硬卡点。

## 硬验收线
| 验收线 | 状态 | 说明 |
|---|---|---|
| 独立test mAP@50/准确率≥90% | **未达** | 无独立bbox test；post-hoc dev场景计数仍为主；容器pilot .0499/.5719/.3473/.2216均负/混合；热源pilot内部val .846→A3 conf≥.10全零；无mAP≥90。 |
| 端到端漏报<10% | **未达** | 无独立盲测预测；A4 normal30 r761新标签：候选P 4/22=18.18%(含人审)或4/16=25%、R4/4、auto覆盖14.29%、FP12/16已裁=75%；共识金标仅标签层，无独立模型预测评估。 |
| 监控流≥1FPS | 原型影子通过 | 36s×3循环soak：快路10.01–10.015FPS/0drop；normal slow61/61覆盖100%；burst/timeout注入不拖快路；非24h/真实多路/默认。 |
| 证据链/可回滚 | 原型较完整 | 2361 tests(clean2360/3skip/2xf)；orchestrator/证据store/告警mock/e2e闭环；r5/r6/r7/r761 SHA6/6；回滚备份/审计/tamper；非上线/非验收。 |
| 自动确认 | 0 | 所有模块confirmed0/auto False。 |

## r761新增落地
1. **扩展危害口径**：`config/extended_hazards_r761.json`+src+109 tests；7扩展风险类（插排/插头、线缆、化学品桶、油桶、地面脏、气瓶标签磨损、敞口液体）；`pure_obstruction`观察不计risk；杂物排除；UPC21映射：22次扩展风险观察/12图、3 pure观察、8杂物排除、unmapped0。
2. **normal30 r761**：006/035/044/046→risk；valid28 TP4/FP12/human6/TN6；候选精确率4/22=18.18%或4/16=25%；recall4/4；auto覆盖14.29%；旧normal历史保留。
3. **模型共识金标**：Kimi事实104→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4三裁判→两票一致→第三模型复判(GLM101/Qwen1全同意)→**102/104 gold：no73/yes15/partial14**；2条全不一致转人审(bv2_0091,bv2_0142)；共识金标快照r761：gold_label True145/147（human43+共识102），False2；整体is_gold=false、source auth147 pending；金标=用户授权模型共识，非人工双标；与Kimi最终一致97/104，gold yes15全部是Kimi yes→非独立于Kimi证据；facts无PPE穿戴描述→ppe_missing=0输入盲区；gold partial14灰。
4. **10框人工确认**：A1–A10单张图已发微信；等你回复后新版本更新对象GT（保留历史；二轮参考A1删/A2删/A3留口径未定/A4删/A5删/A6待定/A7删/A8待定/A9调/A10删仅参考未应用）。

## 当前唯一等待
- 用户微信回复 **A1–A10（留/删/调）** → 更新对象GT v4/新版本。
- 可顺便裁2条盲评人审：bv2_0091（Qwen no/DeepSeek yes reagent/GLM partial reagent）、bv2_0142（Qwen partial heat+reagent/DeepSeek partial heat/GLM yes reagent）。
- 来源授权147 pending、104 gold属模型共识非人工双标、真实独立对象GT仍不足；需用户/授权人工继续。
