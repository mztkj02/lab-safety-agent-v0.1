# 进度记分卡 r785（2026-12-20 21:10 +08:00）

- **整体 NO-GO**；独立test mAP≥90/漏报<10仍无证据；六步粗评约 **62%**，硬验收约 **20–25%**。
- 最新用户口径（r773）：PPE缺失默认豁免、不算大问题；GUI加“此时为高危实验”开关（默认关）；只有用户勾选高危才要求PPE全套（手套+护目镜+实验服）；不凭图像自动判高危。已实现config/src/GUI/server+28新测试；全量**2389 passed/2skip/2xf**（r773后）。Q1–Q6全no；active沿用旧值；H1仍partial试剂非热源；外部采集继续；子智能体统一CommandCode高速DS。
- 数据：
  - A3容器GT228；对象GT v5 70全确认；热源GT v2 9；blind_v2 gold r766=147/147（无PPE标签，不受新policy影响；human45+共识102；is_gold=false/public=false/source auth pending）。
  - 扩展605/605筛完：阳性74→**gold74（Q1–Q6全no补齐；no44/partial26/yes4）**；in-scope53（yes4/partial20/no29）；out-of-scope21；PPE豁免24行（in-scope20）→in-scope类型仅**热源3、试剂22**；4类零覆盖（食品/泄漏/阻挡/包装破损/容器胀气）。
  - **holdout r774=47**（42AI共识+5用户裁决；yes4/partial18/no25；类型热源3/试剂20）；干净（已移除6 dev重叠；hash/id重叠0）；禁训练；非验收；未盲测。
  - r775外部采集：heat50候选（开放许可；DS采集）；Lead首筛yes1/partial7，DS第二票yes0/partial3/no5；严格同意2/8（004/013 partial heat待第三票）；6分歧；gold0。missing4类3轮102张全无效（0有效），需校内自拍图/视频或其他授权来源。
  - A4 normal30 r773重算：参考risk3（035豁免）；**TP3/FP13/人审6/TN6；P13.64%（剔人审18.75%），R100%**；PPE豁免不解决A4 FP（候选主要reagent误报），比r761略降。A4 FP仍未解。
- 工程/验收：A4 FP未解；无独立mAP≥90/漏报<10；来源授权147 pending；gold非人工双标；热源候选尚无共识gold；外部4类缺口需用户校内图。
- 下一步：①004/013第三票（或等用户裁6条heat分歧）；②校内图/其他来源补4类；③A4 FP治理（reagent候选误报）；④硬验收证据仍缺。


## r775–r776 增补（Kimi Code 启用；中转站停用）
- 用户：中转站(CommandCode)停用；后续子智能体走 **Kimi Code（k3.1-pro）**。
- r775 heat50候选：Lead首筛 yes1/partial7；DS-CC与DS-account均yes0/partial3/no5；**Kimi Code非DS第三家族** yes5/partial3/no0，风险类型 004 reagent_management、015 partial reagent_management、034 flammable_near_heat。四票无共识→**8/8人审，gold=0**。`real_ehs_expansion_r775_heat_fourvote_adjudication.*`。
- r776 Kimi Code采集缺失4类：10候选（spill8=1NIH真实汞泄漏+7 CDC学校科学教室演练帧；packaging2=EPA破碎汞温度计；food/bulging0）。Lead首筛 yes0/partial6/no4；Kimi第二票 yes1（extkimi_009 packaging）/partial5；**0/6严格一致→6/6人审，gold=0**。已发`r776_human_review_6.png`（R1–R6）等用户裁。
- 待人工队列r776：**14条**（heat8 + r776 6）；gold仍74（扩展）/holdout仍r774（47）；没有新增gold。
- missing4：spill/packaging首次有实验室partial候选（r776 6条）；food_or_drink、container_bulging仍0（Commons多语言/分类80规格无果；Openverse本机超时）。需校内自拍图/视频或其他授权来源。
- A4 FP guard仅dev后验（TP3/FP0/人审7/TN18），未改生产、非独立。
- 硬验收仍 NO-GO：无独立mAP≥90/漏报<10；来源授权147 pending。


## r777 用户R1–R6后
- r776 gold6（yes1/partial2/no3；spill1 partial、packaging yes1+partial1）；其余4条仅Lead首筛no。
- **holdout r777=53**（42 AI共识+11用户裁决；yes5/partial20/no28；类型：热源3、试剂20、spill1、packaging2）；禁止训练/非验收/未盲测。
- 扩展合计gold80（in-scope59/out-of-scope21）；heat8仍8人审pending；food_or_drink/container_bulging仍0（Kimi Code其他来源采集进行中）。
- 覆盖：7类中4类有正例（试剂/热源/泄漏/包装）；PPE按r773豁免；食品/胀气0。


## r778 增补（用户R1–R6后；缺图降级）
- 用户R1–R6：R1 partial仅spill、R5 yes仅packaging、R6 partial仅packaging、R2–R4 no。r776 gold6；**holdout r777=53**（42AI+11用户；yes5/partial20/no28；类型热源3/试剂20/spill1/packaging2）；扩展gold80（in-scope59/out-of-scope21）；heat8仍8人审pending。
- food_or_drink / container_bulging仍0：Kimi其他来源食6张Pexels机器人摆拍全out_of_scope；bulging0（ANL PDF reference-only）。用户无校内图。
- **coverage-gap降级已实现并接入server**：`config/risk_coverage_policy_r778.json`+`src/risk_coverage_policy.py`；food_or_drink/container_bulging/unmapped→coverage_gap, auto_decision_allowed=false, needs_human_review=true, abstain_reason；summary同步；5新测试；全量**2405 passed/2skip/2xf**。
- **A4 guard原型**：`src/a4_reagent_guard.py`+11 tests（normal30 replay TP3/FP0/人审7/TN18）；**未接生产**、dev后验。
- **许可审计**：holdout r777新6张（3 EPA+3 CDC）原页面无明示PD/reuse声明→联邦PD推定/仅内部研究，公开前需确认；`r777_holdout_provenance_license_audit.*`。
- 覆盖：4类有正例（试剂/热源/泄漏/包装），PPE豁免，food/bulging=abstain/人审；7类未全覆盖；硬验收仍NO-GO（无独立mAP≥90/漏报<10；blind_v2源授权147 pending）。


## r779–r781 增补（用户R1–R6后；heat8；器皿无标签人道口径）
- 评分器r779：`scripts/evaluate_holdout_r777.py`（8 tests；分类型P/R、conservative/auto-only miss、gap违规、support<5；mAP不在此算）+协议+模板；玩具基线all_reagent hits20/25 miss20% P0.3774；all_abstain/no_risk miss100%。**真实模型盲测仍无**。
- A4 guard原型：normal30 dev TP3/FP0/人审7/TN18；r750第二dev 14 reagent槽14/14一致；**未接生产、非独立**。
- **用户r781：heat8 E1–E8全no**→pending清零；8条作user-no加入holdout；热源正例仍3。
- **用户r781：实验器皿无标签人道口径**（锥形瓶/烧杯/试管无标签正常，不算reagent）→`config/labware_label_policy_r781.json`+`src/labware_label_policy.py`+33 tests；holdout r777 reagent20审计：risk_052/068→no（2豁免）、8条review_needed（gold不变）、10条storage保留；reagent 20→18；blind_v2 reagent待审。
- **holdout r781=61**：42 AI共识+19用户裁决（r773 5+r777 6+r781 8）；**yes4/partial19/no38**；类型：**热源3、试剂18、spill1、packaging2**；gold总88（in-scope67/out-of-scope21）；human pending0；food/bulging abstain。
- 硬验收仍NO-GO：无独立bbox→mAP≥90测不了；无真实模型盲测/端到端漏报<10%证据；来源授权147 pending；a11y/许可等边界保留。


## r782–r785（bbox pilot、新数据、用户r783裁定）
- 独立bbox pilot r782：holdout r781 15图；Kimi Code预标注94框（71 container+23 heat_source，14 uncertain）；partB两遍交叉19/20 IoU≥0.5、平均IoU0.926；Lead叠图核对；**用户r783“bbox可以”确认**→ `data/real_ehs_independent_bbox_pilot_r785`（用户确认的bbox GT pilot；AI预标注非人画；pilot only 15图，非完整独立test/非验收）。
- **容器pilot v6探索性评估**（用户确认bbox GT r785，71容器框）：**AP50=0.1873**；recall最高49/71=69.0%；conf≥0.25预测3279仅49TP（P1.49%）；远低于mAP≥90（dev val .306）→当前容器检测器远不达标；heat_source无模型未评；非验收。
- 新数据：r783 23候选（Kimi数据集侦察8+EPA扩采15）；用户r783裁priority10：**F1/F2 no；S1–S5 partial仅spill；P1–P3 partial仅packaging** → r783 gold10（partial8/no2）；**food_or_drink仍0**；r783剩余4条partial pending、9条Lead-no未gold。r784 LabShield24 partial（packaging18/spill6；约3套摆拍场景近重复）pending未gold。
- **holdout r785=71**（42 AI共识+29用户裁决：r7735+r7776+r7818+r78310）：**yes4/partial27/no40**；类型 **热源3、试剂18、spill6、packaging5**；food0/bulging0→abstain；PPE豁免；禁止训练；非验收；未盲测。
- 扩展gold总98（in-scope77/out-of-scope21）；human pending28（r783 4 partial + r784 LabShield24）。
- 硬验收仍NO-GO：独立bbox仅15图pilot（用户确认AI框）且v6 AP50 .1873；无真实模型盲测/端到端漏报<10%；blind_v2源授权147 pending。
