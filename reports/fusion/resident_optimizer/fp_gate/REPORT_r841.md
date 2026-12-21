# fp-gate r841 · fresh60 影子检验：v1 的 H1 词表漏了「松针/草屑」误伤一个 auto 候选 → 锚点表补 v2

2026-12-21 10:25 · 只写 `reports/fusion/resident_optimizer/fp_gate/`；未改 risk_recall / 主线，未 commit，未碰活服务。**fresh60 无 gold，以下全是描述性，不是验收；整体仍 NO-GO。**

## 1. 上下文（r840→r841 之间 risk_recall 新产物）
risk_recall r840 把冻结的 gated zoom 应用到 fresh60（60 张，无 gold），产出 `fresh60_zoom_r840/predictions_final_fresh60_gatedzoom_r840.csv`：status **yes 4 / partial 25 / no 31**（这次保住了 yes，没出现 r834/r839 的回填问题）。
- 本轮 r788 replay 这份 fresh60 冻结表：**auto 4 / human 25 / none 31，audit ok=true**；auto = `fresh_004`(packaging yes)、`fresh_013`(reagent;spill yes)、`fresh_035`(packaging yes)、`fresh_052`(heat yes)。**无 gold → 无 TP/FP/召回数字**。

## 2. 本轮那 1 件：r831 规则门 v1 在 fresh60 auto 4 上的影子检验 → 抓到词表漏词
- v1（`gate_r831.py`）对 fresh60 的 4 个 auto：3 pass、**fresh_052 被 H1 demote**（v31、v32 两条 yes 都判 `H1_heat_no_explicit_loose_combustible_anchor`）。
- 读原文：v31「两只本生灯/喷灯燃烧…网面及灯座周围散落大量**干枯松针、草茎**，属独立可燃物」；v32「明火…灯座紧邻处散满**干燥松针和草屑**，明火旁存在明确独立可燃物」。→ 原文**明确写了独立可燃物**，只是不在 v1 的 24 个锚点词里（纸片/纸张/塑料袋/抹布…）。这是 **H1 的词表漏词导致的误降级**，不是模型没给证据（是否 TP 仍无 gold，不能声称）。
- 处置：新增 `gate_r841.py`（`fp_confirm_gate_r841_v2`，v1 原文件未动）——H1 锚点表加 22 个户外/植被/木质/织物类词：松针、草茎、草屑、干草、枯草、稻草、麦秆、干枝、枯枝、树叶、落叶、枯叶、干叶、木屑、木片、甘蔗渣、布料、衣物、棉絮、棉花、绳索、绳子。S1 与门动作不变（只 demote→partial 交人审）。
- **r785 回归**（`eval_gate_r841.py`）：v2 vs v1 在 r785 auto 集上 **changed=[]**：v2 auto 12（v1=3 → v2=3 demote 同 3 个）；v31 9→0；v32 6→0；v3.0 11→0。v2 replay 仍 auto 9（TP 9/FP 0）、human 32、none 30、audit ok（与 r831 相同，无回归）。原因：r785 的 auto 证据里没有这些新词；只影响新词命中的样本。
- fresh60 影子复验：v2 下 4 个 auto **全部 pass**（fresh_052 的 anchors 命中 ['松针','草茎'] / ['松针','草屑']）。无 gold，仍只是描述。

## 3. 附带发现：fresh_013 的 v31 整体 status=yes 与 per_type_checks 自相矛盾
- `fresh_013` v31：status yes、types=[reagent, spill]、conf .70；但同条 `per_type_checks.spill_or_obstruction` 明写「…瓶盖内残液…**结论：保留spill partial**」；evidence 也写「台面无流淌湿滩」；v32 同图只给 reagent partial、未给 spill。
- 既有信号「per_type_checks 结论 partial 但整体 yes」在 r841 复查（`consistency_probe_r841.py`）：r785 的 auto 中 v2 命中 extheat_004(FP)+labshield_055_head(TP)；v31 auto 9 命中 epa_big_piney、labshield_055_head（均 TP）；v32 auto 6 命中 3 个 TP；union auto 10 命中 3 个 TP；v3 auto 11 命中 epa_big_piney(TP)。**整体当门会误伤多个 TP → 仍不纳入确认门**。fresh60 上它只命中 fresh_013（v31）。建议把「整体 yes 与 per-type 结论 partial 冲突」写成 **人审优先/提示字段（review flag）**，不做自动降级规则；等独立 GT 看它是不是 FP。

## 4. 边界与产物
- fresh60 无 gold、每张仅模型预测 → 不能算精度/召回，也不能因为「原文像 TP」就宣称保留正确；r785 仍是回溯。
- 产物：`gate_r841.py`、`eval_gate_r841.py`、`gate_v2_eval_r841.json`、`gated_v2_r841.csv`（v2 重放用）、`fresh60_shadow_r841.py`、`fresh60_shadow_gate_r841.json`（v1 影子）、`consistency_probe_r841.py`、`consistency_probe_r841.json`、`_fresh60_autos_dump_r841.txt`、`_fresh60_013_dump_r841.txt`、`_eval_r841.log`、`_consistency_r841.log`。r831/r832/r840 产物未动。
