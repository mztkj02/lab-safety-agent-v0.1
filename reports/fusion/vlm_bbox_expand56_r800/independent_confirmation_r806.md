# 56张独立确认结果（r806，2026-12-21 00:06）

- 集：扩大56张（r785其余56张；GT=merged_boxes_r786 的 Kimi 预标框：439 container + 4 heat；**非用户确认、非人画**）
- 预测：VLM v3 容器专项（8路×7张，CommandCode DS V4.1 Flash，新key）
- **容器 AP50 = 0.3366**（TP 180/439，recall 41.0%，preds 567）
- 对照 pilot15：同一 v3 容器专项 = 0.6480；三路融合 = 0.6923 / 热源 .9565 / mAP .8244（探索性）
- 结论：**pilot15 的 82.44% 没有在未参与调参的56张上站住**；今晚“稳定80%”未达成，不应称作达标/验收。

## 低分主因（逐图）
最差：commons_293 GT81/pred159/TP15；commons_245 GT39/8/2；commons_095 GT24/41/4；risk_057 GT40/65/25；risk_111 GT21/27/8；risk_164 GT11/18/2；commons_356 GT10/12/2；commons_141 GT8/3/1；commons_353 GT8/11/1；commons_109 GT7/4/1；commons_335 GT5/12/0；commons_321 GT10/17/5；commons_355 GT5/0/0。
- 密集历史货架/药柜场景：GT(Kimi)逐瓶框几十个（commons_293 81、commons_245 39、commons_095 24），v3 agent 常把“太小/失焦/遮挡”的架瓶留 uncertain 不框 → 召回崩
- 也有反向：risk_057 GT40 v3 65 → 过框/口径不同
- 子集AP：去 commons_293 → .3957；去 LabShield → .280（更低；不是单张异常）；说明是**全局的密集场景口径/召回问题**
- 注意：56 GT 是 AI 预标（未用户确认），本身可能过密/口径不一；需要用户确认或重标才可称真GT
