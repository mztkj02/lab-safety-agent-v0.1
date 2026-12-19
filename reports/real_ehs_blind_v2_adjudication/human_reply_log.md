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
