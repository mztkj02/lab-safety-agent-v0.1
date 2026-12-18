# blind_v2 标签完整性校验
2026-12-18，分支1218noon，只读。附件：swarm_blindv2_integrity_annex.md。

- 147行，ID bv2_0001–0147唯一；与首标、二标、manifest.json.images一致。
- 147条SHA256与manifest一致；首/二标同；哈希互异；重算147/147原图吻合。
- 临时状态yes 89/partial 36/no 22；依据Kimi 105、首=二标42。
- Kimi risk_type：83条非空全在6类允许集；22条no为空；无越界。
- hard 25行、ID唯一=首二标不同且Kimi异于二者；与JSONL一致。与swarm-hard25-triage互核一致（25 ID、分型、P1–P4不重不漏，双方同意；swarm_hard25_triage_cross_review.md）。
- freeze_eligible：临时表147/147=false，首标全false，is_gold全false；授权全pending_permission。非金标，不可冻结或作盲测结果。
- 互核swarm-auth-packet PASS：177=147+30、首轮125/21/1、临时89/36/22；全pending_permission、freeze=false。
