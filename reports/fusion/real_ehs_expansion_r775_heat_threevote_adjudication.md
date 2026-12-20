# r775 heat8 三票裁决（Lead + DS CommandCode + DS account）

- Lead: yes1/partial7；DS CommandCode: yes0/partial3/no5；DS account: yes0/partial3/no5。**两个DS会话8/8一致**。
- **三会话都partial heat：['extheat_004', 'extheat_013']**（004,013）→ 但全DS系、第三票盲态有瑕疵→**不写gold/holdout**；等你裁或非DS第三家族确认。
- **人审/第三家族：['extheat_007', 'extheat_015', 'extheat_016', 'extheat_017', 'extheat_029', 'extheat_034']**（015 Lead yes vs DS两票partial；007/016/017/029/034 Lead partial vs DS两票no）。
- **gold=0；holdout r774不变**；非验收。

| ID | Lead | DS-CC | DS-acct | outcome |
|---|---|---|---|---|
| extheat_004 | partial | partial | partial | ds_panel_3of3_partial_pending_gold |
| extheat_007 | partial | no | no | human_or_third_family_review |
| extheat_013 | partial | partial | partial | ds_panel_3of3_partial_pending_gold |
| extheat_015 | yes | partial | partial | human_or_third_family_review |
| extheat_016 | partial | no | no | human_or_third_family_review |
| extheat_017 | partial | no | no | human_or_third_family_review |
| extheat_029 | partial | no | no | human_or_third_family_review |
| extheat_034 | partial | no | no | human_or_third_family_review |
