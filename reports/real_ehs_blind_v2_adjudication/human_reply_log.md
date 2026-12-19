# blind_v2 人工微信回复原始记录

## 2026-12-19 02:26 +08:00 · 硬分歧 第1批（消息 1/5）
- 用户原文：“（1/5）中3、6、14、25、31、32二。 11一  19二仅为疑似警告 41仅识别为打开但不能算警告”
- 用户追加：“部分。 部分”（对 0019、0041 的澄清）
- 回填：0003=partial(二审)，0006=no(二审)，0014=no(二审)，0025=partial(二审)，0031=no(二审)，0032=partial(二审)，0011=yes(一审)，0019=partial，0041=partial；0027 未提及=留空。
- 说明：用户选择“按一审/二审”的条目的 type/evidence 暂取所选票描述；0019/0041 的 human_risk_type 与具体可见证据待补；本文件只是人工裁决草稿，**授权仍 pending、未冻结、不是金标**。

## 2026-12-19 02:28 +08:00 · 硬分歧 第2批（消息 2/5）
- 用户原文：“（2/5）二：44、94。无：84、99、97、102、105、106。117识别出错并非垃圾。一：118”
- 回填：0044=no(二审)、0094=no(二审)、0084=no、0099=no、0097=no(用户明确判无，覆盖一审yes/二审partial)、0102=no、0105=no、0106=no、0117=no(用户：识别出错并非垃圾；二审no)、0118=yes(一审 spill_or_obstruction，证据取一审“实验设备摆放混乱”待补用户可见证据)。
- 说明：用户直接说“无”的条目 human_evidence_visual 为人工判无，未用模型证据充数；0117、0097 的异常原因已写 note。草稿不是金标，授权仍 pending。

## 2026-12-19 02:30 +08:00 · 硬分歧 第3批（消息 3/5）
- 用户原文：“（3/5）一二二二一”
- 顺序：0126、0132、0134、0137、0138 → 0126=一审(yes reagent_management)，0132=二审(no)，0134=二审(no)，0137=二审(no)，0138=一审(yes reagent_management)。
- 按所选票描述回填；仍待：0027 未判；0118 的 risk_type 待用户确认是否保留 spill_or_obstruction；草稿非金标。

## 2026-12-19 02:34 +08:00 · 无标签 top10（消息 4/5，第1~5条）
- 用户原文：“（4/5）一二二二二”
- 顺序 #01–#05 → #01 bv2_0107=一审(yes, flammable_near_heat, 培养箱上堆放杂物)；#02 bv2_0001=二审(no)；#03 bv2_0003=二审(partial, spill_or_obstruction)；#04 bv2_0025=二审(partial, other)；#05 bv2_0032=二审(partial, other)。
- 说明：所选条目的 risk_type 取表格 risk_types 候选类型、证据取所选票描述并在 human_evidence_visual 末尾注记“用户微信按一审/二审”；该表无 note 列，未改只读列；非金标，授权 pending。

## 2026-12-19 02:36 +08:00 · 无标签 top10（消息 5/5，第6~10条）
- 用户原文：“二二二二一”
- 顺序 #06–#10 → #06 bv2_0089=二审(no)；#07 bv2_0097=二审(partial, spill_or_obstruction)；#08 bv2_0112=二审(no)；#09 bv2_0005=二审(no)；#10 bv2_0029=一审(yes, other，气瓶未见固定装置)。
- 按所选票描述回填并在 human_evidence_visual 末尾注记；该表无 note 列、未改只读列；非金标，授权 pending。

## 2026-12-19 12:51 +08:00 · 硬分歧最后一条 bv2_0027（用户微信补判）
- 用户原文：“buildv20027選第二個ai的回答”。
- 解释：hard25 中 bv2_0027 的 first_status=partial、second_status=no、kimi=yes；用户选择“第二个AI的回答”即 second pass：`human_visual_status=no`、`human_risk_type` 空；二审证据（second_pass_labels.csv）：“药品柜内瓶装试剂有标签且摆放较整齐”；reviewer=user-wechat；时间 2026-12-19 12:51 +08:00。
- 只填人工列，未改 first/second/kimi 只读列；草稿仍非金标、authorization pending、freeze_eligible=false，不冻结。
- 进度：human_review_hard25.csv **25/25 已回填**；no_label_human_review.csv **10/22**（top10 10/10；12条P2仍待用户）。

## 2026-12-19 13:03 +08:00 · 无标签 剩余12条P2（消息 #11–#22，用户微信）
- 用户原文：

```text
#11 no
#12 no
#13 partial
#14 no
#15 no
#16 no
#17 partial
#18 yes
#19 yes
#20 no
#21 no
#22 yes
```

- 顺序映射：#11 bv2_0071=no、#12 bv2_0072=no、#13 bv2_0088=partial、#14 bv2_0092=no、#15 bv2_0114=no、#16 bv2_0133=no、#17 bv2_0033=partial、#18 bv2_0012=yes、#19 bv2_0030=yes、#20 bv2_0045=no、#21 bv2_0078=no、#22 bv2_0144=yes。
- 仅填 human_visual_status/reviewer/reviewed_at；用户未提供 human_risk_type/human_evidence_visual，**不代猜/不取AI证据冒充人工**；partial/yes 5行（bv2_0088、bv2_0033、bv2_0012、bv2_0030、bv2_0144）类型/可见证据待用户补充。
- no_label_human_review.csv 现 **22/22 已有人工visual_status**（最终：yes **5** / partial **6** / no **11**；top10 yes2/partial4/no4；P2 yes3/partial2/no7。partial/yes共11行中，5条缺 human_risk_type+human_evidence_visual：bv2_0088、bv2_0033、bv2_0012、bv2_0030、bv2_0144；不代猜、不取AI证据冒充人工）。授权用户微信说“buildv2可以先凍結”，但缺risk_type/evidence的yes/partial不得进入严格正例冻结集；详冻结QC记录。

## 2026-12-19T13:14:05+08:00 · blind_v2 内部版本化快照（用户口头授权）
- 用户微信原文：“nolabel再發給我一次，buildv2可以先凍結”。
- 已生成 `reports/real_ehs_blind_v2_snapshots/v20261219_provisional_human_override/`：147行 snapshot_labels.csv + snapshot_manifest.json + AUTHORIZATION_DECISION.md + README + SHA256SUMS。
- 口径：**internal snapshot only, is_gold=false, blind_metric_eligible=false, public_release_allowed=false**；人工覆盖43/147（human状态 no26/partial7/yes9/conflict_pending1）；provisional-only104；0097=conflict_pending（hard25=no vs no_label=partial，待用户一句确认）；7条yes/partial缺human detail；source authorization 147/147仍 pending_permission。
- **不生成协议 frozen_labels.csv/freeze_manifest.json**（严格条件未满足）；不运行任何模型。

## 2026-12-19 17:10 +08:00 · 用户语音裁决 bv2_0097（澄清冲突）
- 语音转写原文：“然后0097的话，按no label partial.”
- 裁决：**0097 final=partial，按no_label/二审**；human_risk_type=spill_or_obstruction；human_evidence_visual=“生物安全柜工作面有棕色残留和杂物（用户微信按no-label二审）”；覆盖早间hard25=no（只读列first=yes/second=partial/kimi=no保留未改）；reviewer=user-wechat；时间2026-12-19 17:10 +08:00。
- hard25状态计数：yes4/no15/partial6；no-label不变；冲突conflict_pending已清零（人工表）；旧内部快照v2.0保留，将出新版本内部快照。

## 2026-12-19 17:27 +08:00 · 可选7条：用户补齐 human_risk_type + human_evidence_visual（微信原文）

```text
1. bv2_0088=other：看到一只灰色气瓶放在蓝色推车上，位于室内墙边。
2. bv2_0033=reagent_management：玻璃门柜内分层摆放着瓶罐、盒装物品和黄色安全帽。
3. bv2_0012=other：墙上贴有污水处理池有限空间作业安全告知牌及禁止擅入警示。
4. bv2_0030=other：墙上告示下方安装着一只关闭的灰色金属电气箱。
5. bv2_0144=other：墙上安装着智能水泵控制器，显示屏亮着数字和指示灯。
6. bv2_0019=other：墙角处有两只气瓶，其中一只放在蓝色推车上，旁边可见纸箱和警示标识。
7. bv2_0041=reagent_management：一名人员正打开黄色危险化学品安全柜，柜旁墙上贴有安全警示。
```

- 逐条原话录入：bv2_0088 other/灰色气瓶蓝色推车墙边；bv2_0033 reagent_management/玻璃门柜瓶罐盒装物黄帽；bv2_0012 other/墙面有限空间告知牌+禁止擅入；bv2_0030 other/告示下关闭灰色金属电气箱；bv2_0144 other/墙面智能水泵控制器屏亮；bv2_0019 other/墙角两气瓶一蓝推车+纸箱警示；bv2_0041 reagent_management/人员打开黄色危险化学品安全柜+墙安全警示。human_visual_status保留原yes/partial；reviewer=user-wechat；时间2026-12-19 17:27 +08:00。
- **7条human detail补齐；human_detail_missing→0**；human风险/状态未改；非金标仍非验收。
