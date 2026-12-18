# 夜间自主推进 · 早晨交接简报（2026-12-19 06:45）

> 给用户：昨夜按你的授权持续 swarm 推进；不逐条打扰、每小时总结；本文件是醒来先看的一页结论。负责人/执行：Lead。分支 `1218noon`，最新 HEAD `744c1b7`（本简报另提交）。
> **整体验收仍 NO-GO**：没有把任何合成 pilot、dev 小样本或工具测试当成整体达标；blind_v1 未重跑/未调参；blind_v2 仍是临时标签、未冻结。

## 1. 三句话

1. **风险识别主线没有达线**：blind_v1 冻结 FAIL（漏报 42.11%）不能继承；安全修复后旧 focused 直出的 9/11 TP 不能复活；当前实际召回没有新的盲测数字。ChemEq25 25类 mAP@50 **0.9859** 仅为检测子目标；旧90类0.9161不可用；真实云API链路分钟级，不是 ≥1 FPS；整体策略仍 pending/approved=false。
2. **昨晚把“安全边界/可行性原型”做齐了**：guard 证据真实性+清空；候选网关（语义依据+类别一致+永不confirmed）；A4/A5/A8 原型；A7 账本；A1 适配器与信任口径评审；A3 本地容器基线；A3 标注模板/规范。全部默认 off/不接主线，测试可复跑。
3. **提示词/VLM facts 路线证实不稳定，已主动停手**：B1f 真 dev 正例仅1/4命中、正常对照4/4候选；B1h 把正常候选压到0/4，但正例也0/4、28 cls槽全 unchecked（当 checked_not_found）、mismatch 10→15、提示词带缺陷注释；同一8图两版提示候选7/8翻转。**继续无金标调 prompt 是过拟合/振荡，不再跑。**

## 2. 需要你醒来拍板/给条件（不是AI能代替的）

1. **人工标注**：blind_v2 还差 `bv2_0027` 1 条硬分歧 + 12 条 P2；授权 `pending_permission` 未放行前不冻结/非金标。A3 想算容器召回分母需人工标 `reports/fusion/a3_labeling_template.csv`（45张非盲真实EHS dev图；对象级模板/规范已给；未填）。请说是否标/谁来标/是否双标。
2. **A1 信任口径**（详见 `reports/fusion/a1_trust_gate_policy_review.md` §4，5点）：是否允许为“独立第二意见”新增收紧可信来源（异 provider/host/模型族/独立凭据 + guard零残留 + 逐容器预检证据+原始响应留档）？还是维持“规则只给 uncertain、只走人审/OCR？
3. **人审预算/升级上限**：A5/A8 原型的默认 2 calls/样本、max_items=20、升级率0.35/弃权率0.20 是示例值，需你定真实值班承受量。
4. **独立视觉 provider 资源**：A4 要真独立模型（不是同glm不同prompt）；是否允许/用哪个；Kimi与本地小模型限制仍需遵守。
5. **是否/何时继续提示词 v2**：若继续，需新API预算 + 先确认4张dev正例的来源标签（notes写“图内可验证；来源标签待用户确认”，非金标）；normal30 的4张是**用户确认正常**（旧主线在commons006/016的confirmed是旧管线误报，不是标签冲突）；正例示范/负例校准后再试；不碰 blind_v1。

## 3. 已经做完并可交接的产出（本夜新增，全部已提交）

| 方向 | 产出/测试 | 关键结论/边界 |
|---|---|---|
| 证据守卫 | `src/facts_v2_guard.py`（16 tests）；B1e/B1f/B1g 审计 | finish_reason=length/坏JSON绝不当normal；空inv→checked_not_found→unable_to_check；悬空引用、无id候选、证据不对题、越界bb、结论泄漏拒/降级；**清空unsupported label/flags**（原声明留claimed_/unsupported审计）；关键词启发式只降级不确认 |
| 候选网关 | `src/fact_candidate_gateway.py`（22 tests）；`fact_candidate_gateway_shadow.md` | guard→A5 route/A8 triage/A4分歧；**confirmed恒0**；语义依据门（仅“盛液”不算reagent；需label风险/heat+comb/spill/ppe/person/food/damage）+类别一致门（纸卷label不能当试剂依据）；真实dev 4正常候选全human_review |
| 第二意见/规则桥 | `src/second_opinion_review.py`(17 tests)、`src/second_opinion_facts_bridge.py`(7)、`src/facts_v2_rule_adapter.py`(14)、`model_roles.py`(295) | 只降/补facts重入/禁止升级；A1 能走到规则但 `second_opinion_vlm` 不在可信来源→只回 uncertain；B1f dev回放applied0；未接主线 |
| 主动取证 | `src/active_evidence.py`(17 tests)、dry-run报告 | 不确定/边界驱动+硬预算+无bbox不盲裁；189 dev only30请求/22样本，105 no_reliable_bbox（96无数值框、9超界）→真实几何是瓶颈；仍未接主线/未真实API |
| A4/A5/A8 | `claim_disagreement.py`(17)、`selective_escalation.py`(24)、`human_triage.py`(16) | A4分歧→不确定不投票；A5纯代码级联+预算/升级率/弃权率熔断；A8 189 dev 437→358候选(81.9%)/默认20不截断；全默认off/未接主线 |
| A7账本 | `risk_ledger.py`(23 tests by Lead after agent fail) | 两栏证据隔离、过期stale不删、未知不编、冲突只警告、版本/回滚/SQLite持久化；`usable_for_confirmation=False`；未接现场登记 |
| A3基线 | `a3_container_recall_baseline.py`+json/md、`a3_labeling_template.csv`、`a3_labeling_schema.md`、`a3_labeling_contact_sheets/a3_contact_01..03.png`、`a3_eval_container_recall.py`+3 tests | 真实EHS6+synth4：OCR试剂词0/10；**lab lane补跑已10/10**（env阈值1.0GB、blocks0）真实图容器仍仅2框（ehs033两flask）、热源0/10；不达标；标注模板45行空白**非金标**；3张联系表已生成供人工编号看图标；空标注时评估器诚实返回no_labels |
| 提示词证据 | A/B1/B1c/B1d/B1e/B1f/B1g/B1h 全部流水+审计；`prompt_perturbation_disagreement.md` | 紧凑B1c/B1d/B1e/B1f在合成4图4/4可解析0截断（峰值277→572）；真dev B1f8/8解析0截断max688但正常4/4候选；B1h正常0/4但正例0/4/28槽全checked_not_found+prompt缺陷；扰动7/8候选翻转 |
| 其他修复 | `lab_items._normalize_bbox` fail-closed越界框(7 tests)；`llm._decode_error_body` GBK/UTF-16错误体(5 tests)；`team_claim_audit.py`审计 | 1490? 最新全量 **1537 passed /2 skipped/2 xfailed**；团队审计18合规；9历史失败均为上下文/429后由Lead接手 |
| 早前已交 | 结题PDF(25页)/PPT(15页)；GPT脱敏素材inputs；storage pilot 3真图→3 sidecars/0候选；canary GateA2/2；人工表等 | 全沿用，边界未变 |

> 注：`reports/defense/evolution_gpt/` 只是 GPT 版素材输入（等 GPT 恢复，不用别模型冒充）；`reports/fusion/swarm_round651_summary.md`/`night_shift_hourly/` 有过程；`POST_RELEASE_1218NOON.md` 是逐 commit 追加账。

## 4. 最新验证

- 全量回归：**1540 passed / 2 skipped / 2 xfailed / 3 warnings**（~30s；含本夜全部新模块测试；07:12健康复跑 1540 passed 通过）。
- **两个通过子目标已独立复算**（只读、既有权重/视频、不训练/不调阈值/不改划分）：
  - ChemEq25 clean test **445图**：P .9493/R .9635/**mAP@50 .98585**/mAP50-95 .68554（报告 .9859/.6856 复现）；nodup396图 .98625/P .9491/R .9621；仍仅25类器材检测子目标。
  - ChemEq25 独立性复核：manifest 4517图/4517 unique sha/**跨split精确重复0**；split **3179/893/445**与实际images/labels目录一致；test近重复 dHash≤5 **49/445**，保留 **396** 与nodup目录完全一致；nodup396复算 mAP@50 .98625。 → 子目标证据链完整，仍非整体验收。
  - streaming fixed2 `video_ppe_persist` 同视频/权重重跑：**9.464 FPS**、p95 31.10ms、drop5.8%、events1、validation PASS、≥1FPS true（原9.711/p9529.67/drop3.3%；CPU实时抖动差2-6%）；仍单案例/GT PPE/模拟慢路径，不是完整链。
  - **回滚/干净检出**：round686演练发现旧基线 `3221176` 干净worktree有1 failed（`dataset/experience.json` LF86025 vs manifest记录CRLF87677，历史EOL/manifest问题）；round687用 `normalize_dataset_eol.py` 归一LF并刷新manifest（`470780b`），主树 **1540 passed**，**补齐 tracked storage pilot 的未入库依赖后（a69ca1a/5849d92：reagent_storage_rules、38条测试、storage_additive_shadow脚本/报告），当前HEAD干净worktree：1539 passed / 3 skipped / 2 xfailed，exit 0（主树1540/2skip；总收集1542一致）**；旧基线回滚需带这些修复；生产切换/回滚演练未做。
- 最新提交：`c29d025`（streaming复算）；前序 `e6efa5d`（ChemEq25复算）, `985627a`, `6be1a05`, `0d8747a`, `a8eb705`, `58239c8`, `d298a10`, `28ff31c`, `c7fd8b4`, `371c72c`, `1f0f714`, `54dfb1e`, `8ce8f53`, `3182494` 等（均 push 到 `1218noon`）。
- 任务板：无 in_progress；已把 task-1/2实际人工进度、task-37暂停提示词API写入描述；剩 task-1/2（等用户/授权）、task-7（需支持symlink环境）、task-30（等GPT）、task-37（等预算/clean v2/参考校准）。

## 5. 建议的下一步（按优先级）

1. **数据**：人工标 blind_v2 剩余项+A3 45张场景/对象模板；没有人工分母前不要吹召回/FPR；可先人工抽检10-20张A3容器框作为检测基线。
2. **A1 合规路径**：采用 B（不确定→A5/A8 人审回流，零规则改动）+ D（第二意见出 crop→本地OCR→走现有 ocr_label 受信规则重算）先做非盲 dev shadow；A 需你拍板；**C 绝不**。
3. **A3**：内存空闲窗口补跑 lab lane；真实标注后算容器/热源 recall；如现有权重仍差，需真实EHS数据微调/开放词表训练（数据任务）。
4. **收尾/冻结**：既有 pending 人工表不要冻结；blind_v1冻结FAIL记录不动；保持默认策略不切换；所有新模块默认off，不接主线直到评审+dev验证。
5. 若要继续提示词：仅 clean v2 + 正例来源标签确认/正例示范+负例(用户确认normal)校准+新预算；否则冻结现有 pilot 证据，不再试。

**明确不可宣称**：整体验收通过、mAP90全类、漏报<10%、真实FPR下降、A1已能confirmed、B1f/B1h提升召回、视频事件验收、shelf/storage替换达标、GPT版材料已完成。
