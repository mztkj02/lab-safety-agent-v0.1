# A4 normal30 × guard置信门/abstention 回放（零API；非盲dev）

- 输入：A4独立视觉normal30 raw输出（30执行，28 HTTP200/parse有效；commons_054/055 HTTP400失败跳过）；replay guard→gateway(enabled)→`apply_confidence_and_abstention(min_conf0.7)`。用户确认正常30，仅用户确认正常dev、非盲/非验收。

| 指标 | before | after |
| 候选帧 | 22 | 22 |
| 候选槽 | 28（rule16/human12） | 28（rule15/human13） |
| 候选帧 | 22 | 21?（after_slots>0=22） |
| rule_reentry槽所在帧 | 13 | 13 |
| human_review槽所在帧 | 11 | 11 |
| frame decisions | — | {"rule_reentry_required": 11, "human_review_required": 11, "no_candidate": 5, "no_candidate_with_abstention": 1} |
| guard needs_human | 2 | — |

- **置信门仅升级1个low-conf候选槽**（lowconf_only1）；after仍15 rule槽/13帧带rule候选；**normal30候选大多高置信**，门控对正常FP基本无效（与4张pilot 3/4低conf不同）。abstention1帧(#048 reagent unable→no_candidate_with_abstention)；confirmed_findings=0。
- 结论：guard/abstention是安全护栏（弃权不静默、低conf→人审），但**不能解决A4 normal30的语义FP**（22/30候选帧→21帧仍候选? after有槽帧21?）。需要提示词/语义依据/风险定义或更广训练数据；不能宣称FPR改善/验收。
