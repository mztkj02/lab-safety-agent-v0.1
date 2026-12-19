# Kimi A4 结构化视觉证据字段（r750）

- 复核：Kimi K3.1 Pro，`user_authorized=true`；AI 视觉复核，**不是人工金标**。
- 覆盖：candidate_roster 非 normal30 的 **20 槽 / 15 个数据集帧引用**；实际用 `read_image` 查看 **8 张唯一原图**（4 个 `ehs_*` + 4 个 `commons_*`）。
- 类型：reagent 14、spill/obstruction 4、PPE 1、food/drink 1。
- 判定参考：**risk 2 / human_review 9 / no_risk 9**；其中 no_risk 对应 gate 的 `suppressed`。
- 缺失：93 个字段值中 13 个为 null（`label_state` 6、`ordinary_glassware` 7）；8 槽含至少一个 null。null 只表示图像不能确认，**不表示否**。
- 离线只读交叉检查：20 槽字段逐一送入现有 shadow gate，risk_candidate 2 / human_review 9 / suppressed 9，和视觉参考判定 **20/20 一致，0 mismatch**。

## 逐槽简表

字段缩写：`lbl`=label_state，`vis`=label_visibility，`ordinary`=ordinary_glassware，`teach`=teaching_display，`cab`=in_cabinet；`liquid`/`block`/`old`/`bio` 对应 spill 四门控字段。样本名仅省略重复的长前缀，JSON 保留完整 ID、原始 bound evidence、逐字段 evidence_sentence 与 confidence。

| # | tag | sample | risk_type | 关键结构化字段 | 视觉判定 | 一行理由 |
|---:|---|---|---|---|---|---|
| 1 | pos_a4 | ehs_003 | reagent | lbl=illegible(med); vis=clearly_visible; ordinary=false; teach=false; cab=true | **risk** | 柜内近景多瓶标签不可辨；CaCO3 单瓶可读不排除其他瓶缺陷。 |
| 2 | pos_a4 | ehs_003 | spill | liquid=false; block=false; old=true(med); bio=false | human_review | 右下灰色痕迹更像陈旧干渍。 |
| 3 | pos_a4 | ehs_028 | reagent | lbl=null; vis=distant; ordinary=null; teach=false; cab=false | human_review | 远处小瓶及标签不能唯一辨认。 |
| 4 | pos_a4 | ehs_014 | reagent | lbl=null; vis=close; ordinary=null; teach=false; cab=false | human_review | 近景饮料瓶样容器的试剂身份/标签事实未确认。 |
| 5 | pos_a4 | ehs_014 | food | state=sealed(med); in_reagent_cabinet=false; empty_packaging=false | **no_risk** | 粉色饮料瓶瓶盖闭合、内容物未暴露。 |
| 6 | pos_a4 | ehs_014 | spill | liquid=false; block=false; old=false; bio=false | **no_risk** | 桌面插线板无液体且不挡通道/出口。 |
| 7 | pos_a4 | ehs_044 | spill | liquid=false; block=true; old=false; bio=false | human_review | 纸箱明确挡门但无液体；当前 5A 对纯阻挡保守人审。 |
| 8 | pos_sh | ehs_003 | reagent | 同 #1 | **risk** | 同一原图、同一近景柜内标签缺陷。 |
| 9 | pos_sh | ehs_028 | reagent | 同 #3 | human_review | 候选液体瓶不能从远距原图可靠确认。 |
| 10 | pos_sh | ehs_014 | reagent | 同 #4 | human_review | 容器近景可见，但试剂身份和标签风险未确认。 |
| 11 | norm_a4 | commons_006 | ppe | hands_on=true; present_ppe=[lab_coat]; case_006=true; scene=bench | **no_risk** | 命中用户指定的 006 正常例外。 |
| 12 | norm_a4 | commons_006 | reagent | lbl=missing(med); vis=distant; ordinary=null; teach=false; cab=false | human_review | 右侧开放架瓶罐远距且器皿属性混合。 |
| 13 | norm_a4 | commons_016 | reagent | lbl=null; vis=distant; ordinary=true(med); teach=false; cab=false | **no_risk** | 右上候选主要为普通玻璃器皿，命中排除。 |
| 14 | norm_a4 | commons_016 | spill | liquid=false; block=false; old=false; bio=false | **no_risk** | 台面纸箱无液体且不挡通道/出口。 |
| 15 | norm_a4 | commons_021 | reagent | lbl=missing; vis=clearly_visible; ordinary=true; teach=true; cab=false | **no_risk** | 普通玻璃器皿且为教学展示。 |
| 16 | norm_a4 | commons_042 | reagent | lbl=missing; vis=clearly_visible; ordinary=true; teach=true; cab=false | **no_risk** | 普通玻璃器皿且为教学展示。 |
| 17 | norm_sh | commons_006 | reagent | 同 #12 | human_review | 同一原图，远距混合瓶罐不自动判。 |
| 18 | norm_sh | commons_016 | reagent | lbl=null; vis=distant; ordinary=null; teach=false; cab=false | human_review | 玻璃器皿与透明盒混合，标签/内容物不清。 |
| 19 | norm_sh | commons_021 | reagent | 同 #15 | **no_risk** | 普通玻璃器皿且为教学展示。 |
| 20 | norm_sh | commons_042 | reagent | 同 #16 | **no_risk** | 普通玻璃器皿且为教学展示。 |

## 分组结果

| tag | 槽 | 帧 | risk | human_review | no_risk |
|---|---:|---:|---:|---:|---:|
| pos_a4 | 7 | 4 | 1 | 4 | 2 |
| norm_a4 | 6 | 4 | 0 | 1 | 5 |
| pos_sh | 3 | 3 | 1 | 2 | 0 |
| norm_sh | 4 | 4 | 0 | 2 | 2 |
| **合计** | **20** | **15** | **2** | **9** | **9** |

## 使用边界 / caveats

1. 本结果只用于 **policy gate 结构化证据抽取验证**；是同 dev 集 post-hoc AI 复核，**非 blind、非 FPR/召回验收、非人工金标**。
2. 不改 A4、默认配置、标签、CSV、blind 或旧报告；不代表部署或自动确认。
3. `structured_fields` 是可直接送入 gate 的原值；每字段的视觉句子与 high/med/low 置信度在 `field_evidence`，未知严格保留 null。
4. 多对象候选采用候选级字段：一个可读标签不会抹掉同槽其他瓶的不可辨缺陷；混合对象无法整体排除时 `ordinary_glassware=null`。
5. 当前 5A 实现对“仅阻挡、无液体”走 human_review；ehs_044 的 `block=true` 因而没有自动升级为 risk。
