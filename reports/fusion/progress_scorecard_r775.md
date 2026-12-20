# 进度记分卡 r775（2026-12-20 14:10 +08:00）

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
