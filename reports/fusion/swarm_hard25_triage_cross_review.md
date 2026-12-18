# hard25 分诊互核回执

日期：2026-12-18；分支 `1218noon`。分诊：[swarm_hard25_triage.md](swarm_hard25_triage.md)；审阅：swarm-blindv2-integrity。

## 互核结论（完整措辞）

**swarm-hard25-triage × swarm-blindv2-integrity 互核**：swarm-blindv2-integrity 对照 first_pass_labels.csv、second_pass_labels.csv、kimi_third_pass.jsonl、kimi_hard_disagreements.csv 独立复算，确认 hard25 共25条，三方三值两两互异；首二标 yes→no 19、yes→partial 4、partial→no 2；Kimi partial 19/no 4/yes 2；Kimi risk_type 试剂11、通道5、其他3、易燃1、食品1、空4；二标 confidence h5/m16/l4，Kimi h1/m17/l7；P1–P4 覆盖25条不重不漏。与完整性校验（147样本、授权全 pending_permission、freeze_eligible 全 false、非金标）一致。双方回执：同意。

## 独立复算要点

- hard25=25 条，ID 与 `kimi_hard_disagreements.csv` 完全一致，且恰为“首二标不同且 Kimi 异于二者”的全集。
- 首二标状态：yes→no 19、yes→partial 4、partial→no 2。
- Kimi：partial 19、no 4、yes 2；Kimi 唯二 yes 为 0014、0027；Kimi risk_type：reagent_management 11、spill_or_obstruction 5、other 3、flammable_near_heat 1、food_or_drink 1、空4。
- 二标 confidence：h5/m16/l4；Kimi confidence：h1/m17/l7；首标确无 confidence 列。二标高信 5 条为 0006、0031、0041、0099、0126。
- 分组：P1 10 + P2 6 + P3 5 + P4 4 = 25，覆盖 hard25 不重不漏。
- 与完整性报告一致：25 条均在147样本内；authorization_status 全为 public_official_page_no_open_license_pending_permission；freeze_eligible 全 false；is_gold 全 false。

## 双方署名

- swarm-hard25-triage：同意，已完成主报告末尾署名。
- swarm-blindv2-integrity：同意，无需修正；将在其 `swarm_blindv2_integrity.md` 互核节及 `swarm_blindv2_integrity_annex.md` 记录。

边界：以上仅为复核优先级与计数核对，不是金标裁决，不构成冻结或盲测依据。主报告保持800字符内，完整互核措辞记于本文件。
