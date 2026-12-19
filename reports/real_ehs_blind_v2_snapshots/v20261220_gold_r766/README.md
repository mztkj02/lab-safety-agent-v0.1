# blind_v2 gold快照 r766（H1/H2用户裁决完成；内部评测可用；来源授权仍pending）

- 在r761金标候选快照基础上：H1=bv2_0091→**partial（试剂管理；临时锥形瓶/烧杯配置完无标签）**；H2=bv2_0142→**no（桶内未知，仅警告不算风险）**。
- **147/147 gold_label=True**：human_wechat **45**（原43+H1/H2）+ 用户授权模型共识 **102**；human_review_required=0。
- gold_status：yes **24** / partial **23** / no **100**（含human45）。
- 用户r766“4.可以”→ **仅内部评测/内部盲测可用**；`is_gold=false`、`external_acceptance_eligible=false`、`public_release_allowed=false`；**source authorization 147 pending**；不是人工双标gold、不对外、不是最终验收。
- 102共识金标=Kimi事实→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4→两票一致→第三模型复判同意；非人工双标；与Kimi最终一致97/104（r762审计）。
- facts无PPE穿戴描述→ppe_missing=0是输入盲区；consensus partial14仍灰；H1类型为Lead据用户理由推断（reagent_management），若用户纠正以用户为准。
- r5/r6/r7/r761未改。
