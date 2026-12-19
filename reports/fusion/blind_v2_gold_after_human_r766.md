# blind_v2 gold快照 r766（H1/H2用户裁决后）

- **H1=bv2_0091 → partial / 试剂管理**（用户：实验中配置完的临时锥形瓶/烧杯，无标签；类型由Lead据语境推断）；**H2=bv2_0142 → no / []**（桶内未知，仅警告不算风险）。
- **gold_label 147/147**：human_wechat45（原43+H1/H2）+ 用户授权模型共识102；human_review_required=0。
- gold_status（含human45）：**yes 24 / partial 23 / no 100**；gold_basis：{'user_wechat_human_label_r5': 43, 'user_authorized_3model_consensus_r761': 102, 'user_wechat_human_adjudication_r766': 2}。
- **内部评测可用**（用户r766“4.可以”）：internal_eval_eligible=True/internal_blind_metric_eligible=True；但**is_gold=false / external_acceptance_eligible=false / public_release_allowed=false / source auth 147 pending**；不是人工双标gold、不对外、不是最终验收。
- 102共识金标=Kimi事实→Qwen3.8-Flash/DeepSeek-V4.1-Flash/GLM-5.4→两票一致→第三模型复判；与Kimi最终一致97/104；facts无PPE穿戴→ppe_missing=0盲区；consensus partial14仍灰。
- 旧r5/r6/r7/r761未改（r761 SHA保持）；新快照7文件LF/SHA校验。
