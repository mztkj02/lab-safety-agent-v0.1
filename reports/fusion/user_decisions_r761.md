# 用户决策 r761（2026-12-20 03:02 +08:00，微信原话 + 执行口径）

用户原话（逐条）：
1. **“1.可以新增，不算risk吧”**
2. **“2.扩吧，杂物除外”**
3. **“3.按新的算”**
4. **“4.走kimi把，，让他列出事实，再由3个不同的模型判定，两个模型一样的话就把这两个模型的结论传给第三个模型看看这个模型再来一次的结果与这两个是否一致，若一致可直接金标，三个都不一致再走人工复核”**
5. **“5.我愿意”**

## 执行口径（Lead记录；如与用户本意不同可改）
1. **5A/纯阻挡**：新增 `pure_obstruction` 类别，但**不计risk**（observation-only/non-risk）；`spill_or_obstruction` 7类规则继续保守（液体AND明确阻挡）。纯阻挡出现→记录为观察/非风险，不自动告警/不计入risk指标。
2. **扩展类别（UPC暴露）**：扩展风险类别，**杂物/内务(clutter/housekeeping) 除外**。按UPC21审计类别加入：
   - 风险扩展：`power_strip_or_plug`、`cable_management`、`chemical_container_storage`、`oil_container_storage`、`dirty_floor`、`gas_cylinder_label_wear`、`open_liquid_container`；
   - 非风险观察：`pure_obstruction`（按第1条）；
   - 明确不加入：`clutter_or_housekeeping`（杂物除外）。
   - 核心7类保持用户r746口径；扩展类别单独成可调policy/gate，不混入核心7类验收数。
3. **normal30四帧**：`commons_006/035/044/046` **按新口径算risk**（006 reagent；035 PPE缺lab_coat+goggles、实际有gloves；044 reagent；046 reagent-illegible）。保留原`normal_confirmed`历史，新建r761标签/统计；旧报告作历史。
4. **blind_v2金标流程（用户授权模型共识法）**：
   - Step1 Kimi（`kimi-k3.1-pro`）列出每图**事实**（不做最终verdict；用已产出的Kimi视觉证据/notes整理成事实集，并注明来源）；
   - Step2 **3个不同模型**（拟：`Qwen3.8-Flash`、`MiniMax-M4`、`GLM-5.4`；若某模型不可用则换另一个不同家族并记录）各自独立判定 `visual_status(yes/partial/no)+risk_types+reason`；
   - Step3 若有两个模型结论一致 → 把这两个结论传给**第三个模型**重判；若第三个重判与这两个一致 → **可金标**（记录`gold_basis=user_authorized_3model_consensus_r761`，非人工双标gold）；
   - 若第三个仍不一致 或 三个模型都不一致 → **转人工复核**，不金标；
   - 一致标准：`visual_status` + `risk_types`集合一致（按用户7类；`other/out-of-scope`不自动算7类risk）；审计全程留痕（每模型原始输出、配对、第三模型输入/输出、最终gold/human_review）。
   - 范围：blind_v2 104条provisional-only（human43已有user标签，另行处理；不覆盖user标签）；若流程产生gold候选，单独新快照（非覆盖r5/r6/r7；来源授权状态如实保留）。
5. **低置信框人工确认**：用户愿意人工确认10个low/unclear missing框（+6个疑似过计）。Lead整理最简确认表/放大图发微信；用户回复后按新版本记录（不直接改v3，保留历史）。

## 状态
- 以上为2026-12-20 03:02用户直接回复；此前goal blocked已resume。
- 原7类口径/旧human43标签/r5/r6/r7/旧报告不删除；新规则/新标签/金标候选另起新版本。
