> **2026-12-20 03:02 用户已回复全部5项，见 `user_decisions_r761.md`；以下为历史待决策记录。**

# 待用户决策清单（r754；不阻塞 AI 复核/数据整理，不自动改默认）

本文件只列“需要用户一句话拍板”的口径/授权问题，**当前全部按保守默认执行**，未改默认、未改gold、未冻结验收。AI/Kimi 复核均非人工金标。

## A. 5A spill/obstruction 的语义（最高优先）
- 用户原话：`5.A`；提案文字含“可见液体滩/正在泄漏 + 明确阻挡通道/出口”；`config/risk_policy_r746.json` summary 写“或”；Kimi/当前gate按更保守的“液体 **且** 明确阻挡”实现。
- 现状：`visible_liquid_or_leak=true AND blocks_aisle_or_exit=true → risk_candidate`；只其一/未知 → `human_review`；仅陈旧干渍/生物安全柜棕色残留 → `human_review`；明确都 false → `suppressed`。
- 实际案例：#21/#44 纸箱挡通道/出口但无液体；UPC `12_passage_blocked` 纯阻挡→AI按当前5A判 no；UPC out-of-scope通道阻挡3图。
- 选项：
  1. **保持现状（推荐）**：只两者都有才自动risk；纯阻挡→human_review，并研究新增独立类别 `obstruction_only`（可调、默认close或human）。
  2. 明确“液体滩/泄漏 **或** 明确阻挡”二者任一都算 spill_or_obstruction risk。
  3. 5A只算液体+阻挡；纯阻挡不属7类，仅人审/其他类别。
- 需要你回：“5A纯阻挡怎么算？要不要新增 pure_obstruction 类别？”

## B. 7类口径未覆盖的通用EHS隐患（UPC21审计暴露）
- `kimi_upc2025_risk_audit_r752`：21图 only `reagent_management`命中8；out-of-scope（按图数）：杂物/内务8、线缆管理7、物料/化学品桶存放6、插排/插头5、通道阻挡3、敞口液体1、气瓶标签磨损1、油桶1、地面脏1。
- 这些不在用户7类里，当前**不算7类risk/不为它们自动告警**，只记录观察。
- 选项：
  1. **保持7类范围**（推荐当前验收口径不变）；另建可选 `out_of_scope` 观察/人审，不计入7类风险指标。
  2. 扩为更多类别（插排/线缆/杂物/油污/地面/气瓶/通道阻挡等），需要单独定义+重标+独立数据；工作量和验收线都会变。
- 需要你回：“先不扩类，还是要把插排/线缆/杂物/油污等纳入？”

## C. normal30 四帧与用户原 `normal_confirmed` 标签冲突
- KimiCode按用户新7条口径复核A4 normal30（r747/r750/r751）：22个A4候选帧→真风险4 / 误报12 / 人审6；槽级 risk4 / human7 / no17；28/28与其视觉判断一致（Lead重放gate 28/28、orchestrator 48/48）。
- 4个冲突帧（全部原标 `normal_confirmed`）：`commons_006`（006式PPE按1A正常，但右侧柜内清晰无标签试剂瓶按2A算reagent）；`commons_035`（台前操作：蓝衣非白大褂、无护目镜；实际戴手套→PPE风险=缺lab_coat+goggles）；`commons_044`（近景蓝盖透明无标签试剂/储存瓶）；`commons_046`（橙盖红框浅淡不可辨字迹，按2A算illegible；非完全空白）。
- 当前：**不覆盖用户原normal标签**，4帧单列待裁决；A4训练/评估没有用它们做自动真值。
- 选项：
  1. 维持原normal_confirmed→需要把对应对象加入“正常例外/排除规则”（如006式扩大到柜内无标签瓶？/演示/教学豁免）；会导致2A口径收窄。
  2. 接受Kimi按新2A/1A的判定→把4帧改为风险候选/人审（需用户明确；需同步更新A3/A4标签与统计，保留历史）。
  3. 暂挂：4帧只做human_review，不用于二值指标，等更多人工复核。
- 需要你回：“006/035/044/046按新口径算risk，还是维持normal/例外？”

## D. blind_v2：源授权、人工gold 与 Kimi AI复核的边界
- 现状：`blind_v2` 147图（`data/real_ehs_blind_v2_candidates/images`）；43条有用户历史human标签（no26/partial8/yes9）；104条仅provisional模型标签；**来源授权147/147 pending**（公开官方页无开放许可）；所有快照 `is_gold=false`、`evaluation_eligible=false`、`blind_metric_eligible=false`。
- KimiCode对104 provisional-only：首轮 yes12/partial43/no49；对43 partial二轮聚焦复核→yes5/partial9/no29；最终AI标签 **yes17/partial9/no78**（r7 AI内部候选快照：merged_v7 yes26/partial17/no104；仍AI，非人工）。
- 与provisional模型标签差异极大（最终AI vs provisional冲突84/104、一致20），说明provisional模型标签不能当gold。
- 需要你决策（至少一项）：
  1. **来源授权**：147图来源/版权/允许用途是否已解决/由谁确认？未解决前不能对外分发/不能当协议gold。
  2. **人工复核**：104条仍无人审；是否由你/授权人工做双标+仲裁？还是**你明确接受Kimi AI复核作为内部review替代**（可标 `kimi_ai_visual_review`，但按验收线仍不是human gold，不能冒充人工；只能作内部AI评测/人审优先队列）？
  3. 9张仍partial + 84条AI-vs-provisional冲突，是否优先人工裁决？
- 当前：保持r5（人类43+provisional104）与r6/r7（AI复核候选）分开保存、不写gold、不改授权；不用于盲测指标/验收。

## E. 对象GT / 热源GT：低置信框与人工补标
- 对象GT v3：17图（12 human-only +5 Kimi复核）；确认53（human36+Kimi17）+32个Kimi AI估计missing框=85；其中**10个AI框 low/unclear 需人工/独立复核**（#41 AI-M1、#37 AI-M3/M4、#40 AI-M1/M2、#01 AI-M4/M6、#39 AI-M5、#17 AI-M1/M5）；Kimi5 val（17框）AI复核/V2接受循环，仅诊断、非独立。
- 容器微调真实域三连负：human-only .0499、pseudo .5719、v3（human12 36框→Kimi5 17框）mAP50 .3473/P.1121/R.5882；离独立test mAP≥90%仍远。热源pilot2内部val mAP50 .846但A3 conf≥.10全零预测（不迁移）。
- 需要你：若愿意，人工确认上面10个AI缺框（或更多热源框/真实EHS对象框）；否则只能继续AI弱监督，**不能宣称人工GT/mAP验收**。

## F. 建议本轮先不改的默认（等用户拍板）
- 7类风险范围、5A保守AND、normal30原标签、源授权pending/gold=false、对象GT v2/v3、r5/r6/r7、默认pipeline都不动。
- 可安全继续的：Kimi AI复核扩数据、AI弱标签数据整理、offline shadow回放/测试、文档/审计；不产生confirmed finding、不改默认、不称gold/验收。

---
生成：2026-12-20 01:30 +08:00；依据：r746用户7条、r747/r750/r751 normal30复核、r750/r752 blind_v2 Kimi复核与r6/r7快照、r752 UPC审计、r749/r750对象GT/热源/容器pilot、r752回归。


## G. 对象GT低置信框二次复核进展（02:00补充；仍AI非人工）
- Kimi二次复核10个low/unclear missing框（r755）：keep1（#37 AI-M4，容器口径仍unclear）、adjust1（#17 AI-M1→[180,177,207,270] med/yes）、**remove6**（#41 M1；#37 M3；#40 M1/M2；#01 M6；#17 M5）、uncertain2（#01 M4；#39 M5）。
- 意味着原AI missing32中**6个可能过计**；若采纳AI二轮建议：missing32→26、AI框85→79；#37浅盘/碗是否属于容器仍需你/人工判断；#01 M4、#39 M5仍unclear。
- **未自动改GT243/对象GT v2/CSV/v3**；对象GT v3仍是AI弱标注候选，不是人工GT/验收。人工复核时建议优先看这10框（尤其remove6与#37 M4/#17 M1）。


## H. 重要更新（02:10）：Kimi盲审 vs 43条human标签 —— Kimi不能替代人工gold
- 刚做盲审对照：把blind_v2中43张**你人工已标**的图，仅给Kimi ID+图像+用户7条口径（不看标签），Kimi盲审A/B：yes6/partial5/no32。
- 对照r5 human43：**状态一致仅26/43=60.5%，Cohen's κ=0.21（弱）**。混淆：human no→Kimi no21/partial3/yes2；human partial→no5/partial2/yes1；human yes9→Kimi yes3/**no6**。
- **口径拆分**：human yes9中5条是`other`（0011/0012/0029/0030/0144，不在7类）；7类内human yes仅4条（0107 heat、0118 spill、0126 reagent、0138 reagent）；Kimi命中2条（0126/0138），**漏0107 heat、0118 spill**；Kimi还在human no/partial上多报3条reagent（0027/0041/0094）。
- **结论（修正D项前提）**：Kimi是有效的**AI复核/初筛/补标线索**，但**不能替代人工gold/验收**；“Kimi可靠就不用你过目”应收窄为“Kimi做AI复核，人工复核仍需保留”。human标签可能早于r746口径（含other/out-of-scope），需你裁决是否重标；目前不覆盖human、不改gold、不用于验收。
- 因此D项选项建议：① 保留Kimi AI复核作内部初筛/人审优先队列；② 关键gold仍需你/授权人工双标+仲裁+来源授权；③ 不要用Kimi标签冒充human GT或验收。详见 `kimi_blindv2_human43_blind_vs_human_r756.md`。
