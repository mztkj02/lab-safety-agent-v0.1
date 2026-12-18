# A1 信任门政策评审草案（task-51 · 零 API · 不改规则）

- 日期：2026-12-19 · 分支 1218noon · 基线 HEAD `44a6b2b` · 作者：trust-policy-review
- 性质：**评审草案**。只写本文；不改 `src/`/规则/配置，不调 API，不碰 blind_v1，不提交 git。
- 结论先行：
  1. **A1 现链路（`facts_v2_rule_adapter` shadow）不能声称可产出合规 confirmed，也没有新召回**——两轮回放 applied=0。
  2. applied=0 是「guard 证据门 + 规则信任门 + 结构化事实缺失」三层叠加，不是单点 bug，**不该用放宽信任门来修**。
  3. 推荐 **B（规则仍 uncertain，走 A5/A8 人审出口）立即作为主出口 + A′（受限第二意见可信来源）仅做 shadow gated pilot**；
     **C（放宽/直写 confirmed）明确禁止**；D（主动取证/本地 OCR）是 A′ 的最强证据增强，且 `ocr_label` 本就是受信来源。

## 1. 现状：为什么 `second_opinion_vlm` 只回 uncertain（事实，引用代码/报告）

### 1.1 信任门语义（`src/risk_rules.py`）

- 受信标签来源是**白名单**：`TRUSTED_LABEL_SOURCES = {label_precheck, reagent_precheck, ocr_label, manual, structured_fact}`（:78）；
  试剂状态再加 `local_detector`（:79）。`second_opinion_vlm` **不在任何 TRUSTED_* 集合**。
- 预检判据 `_precheck_trusted(source, check_type, trusted)`（:1477-1479）：
  `return not source or source in trusted_sources or check_type in {"ppe","label","reagent"}`。
  适配器写入 `source="second_opinion_vlm"`、`check_type="second_opinion_vlm"`，**故意不落入 check_type 词表**
  （facts_v2_rule_adapter.md 映射表 :26/:30），否则改个 `check_type="label"` 就能绕过白名单——这是政策红线：
  **新增可信来源必须是显式集合变更，不得靠字段更名**。
- 命中链：`label_trusted=False` → RR-REAGENT-LABEL-001 在 :1748-1750 短路为
  **uncertain**「标签状态来自通用 VLM 或非专用预检查…需要逐容器 label_precheck，不接受自由文本结论」。
- 即便来源受信，规则卡（:165-177 trigger）还要求：逐容器预检、`label_check_complete=true`（适配器恒 False）、
  `confidence>=0.7`（:1751）、missing/detached 需 `ghs_visible=false` 且 `label_region_visible` 或已复核（:1754-1759）、
  illegible 需可见字迹证据；身份未确认另有 :1719-1735 窄豁免。
- 交叉闸：存在 flammable confirmed/uncertain 时，RR-REAGENT-LABEL-001 的 confirmed 仍会被**强制降级 uncertain**（:2114-2133）。
- 第二意见引擎自身纪律（`second_opinion_review.py` 文档头规则 1/2/3）：只可弱化不可升级（升级记 `upgrade_blocked`）；
  独立必须显式声明，否则按非独立；facts-only 必须经 `facts_evaluator` 重入规则，候选不得高于原状态。
  适配器 `apply_rule_reentry(..., allow_rule_upgrade=False)` 又封死升级路径。
- 独立性的既有硬口径：`model_roles.assess_independence`（:1045-1107）要求 **provider / endpoint_host / model_family /
  credential_ref / independence_group 五因子全可得且两两互异**才 `independent=True`，任一缺失或相同 → fail-closed False。

### 1.2 A1 回放 applied=0 的根因（三层）

| 层 | 证据 | 量级 |
| --- | --- | --- |
| ① guard 证据门（多数死在这） | B1e 8 条：`all_candidates_excluded 4`+`no_guard_candidates 2`；6/8 因 label 声明与 ev 线索词不匹配；B1f 审计：18 个 label 声明 **12 个被清空**（B1e 17/18）、`evidence_property_mismatch` 19→13（b1f_guard_demotion_audit.md §4） | 进 patch 对象仅 2 个/8 帧 |
| ② 规则信任门（uncertain 封顶） | B1f 联调 `reagent_01_r1` 已生成 items+reagent_checks 且规则返回候选 → `rule_candidate_not_adoptable`，applied=False（b1f §6）；合成端到端只回 uncertain（facts_v2 §单元测试） | confirmed 候选 0 |
| ③ 结构化事实缺失 | `flammable_02_r1` 只有热源对象、无燃料身份+距离/zone 关系 → `no_rule_candidate`（RR-FLAMMABLE-HEAT-001 不产出候选；facts_v2 :53/:71） | no_rule_candidate 2 |

**判定**：现有口径下第二意见「连触发规则确认的资格」都没有；这不是故障，是 fail-closed 设计。
B1f 残留①（label 换词但 ev 依旧无据）与残留②（`confuse_02` 正常对照两轮误报、guard 判该帧干净——语义层「该不该报」）
证明**纯措辞/纯 guard 拦不住语义误报**（b1f §3；B1g 自纠 mismatch 13→9 但逐帧仅 1/4 真修好，
prompt_ab_guard_in_loop_pilot.md §0/§4）——给第二意见直接升级等于把这类误报推成报警。

## 2. 让第二意见合规进入 confirmed 的政策选项

### 选项 A：新增「受限第二意见可信来源」（须全部满足）

**必要条件**（缺一即不入库）：
1. `assess_independence` 五因子全异且可得（异 provider/异 host/异 model_family/独立 credential_ref/独立 group）——直接用现成函数，勿另造口径；
2. 逐容器**专用预检调用**（非主 facts 顺带声明），产物带 `label_check_complete=true`、`label_region_visible`（bbox 覆盖标签带，guard 已验 bb 合法率 100%）、conf≥0.7；
3. 增强 guard 后该对象**零 `unsupported_properties`/零 `claimed_*` 残留**、needs_human=False，或被 B1g 式一次自纠洗净；
4. 落盘原始响应 + independence 判定 + 规则 chain，`review_verdict` 全程可审计；
5. 默认 `enabled=False`、shadow_only，先只统计不改判。

**风险/失败模式**：模型自我声明 label:absent 而标签实际朝外（confuse_02 型，两轮稳定、guard 不拦）；假称独立（同厂换 host）；
check_type/字段名绕过白名单；「越要求举证越凑候选」在 B1e 已实证（正常对照误报 0/2→1/2）。
**需动模块**（不含具体改动）：`risk_rules.py`（TRUSTED_* 集合与 label 分支）、`facts_v2_rule_adapter.py`/`second_opinion_facts_bridge.py`、
`second_opinion_review.py` 独立性接入、`configs` 角色注册（review.focused 独立 provider）。
**验收指标**：真实 dev 上「经 A 升级的 confirmed 经人眼抽检误升级=0 容忍」；逐类召回相对基线增量；FPR 不升。
**回滚/审计字段**：来源开关 + 白名单一键摘除即回到现状；每条记录 `independence/shared_factors/raw_response_ref/guard_flags/rule_id`。
**预计成本**：每容器 +1~2 次调用（参考：B1e/B1f 每帧 ~11.3–12.1k tok、中位 ~7.8s；自纠补全峰值 318 tok）+ 人审抽检。

### 选项 B：规则维持 uncertain，只新增「候选→A5/A8 人审→案例回流」，不新增自动 confirm

**必要条件**：`rule_candidate_not_adoptable`、uncertain、weak 候选统一进 `human_triage` 优先级队列
（priority_score 公式已有：severity×evidence_gap×risk_type×confidence×trigger；`DEFAULT_MAX_ITEMS=20`）；
A5 `selective_escalation` 按 `uncertain_status` 等 trigger 路由 tier2/tier3，超预算 abstain、**绝不静默 normal**（两模块均默认 off）。
**风险**：人审吞吐/预算耗尽、回流慢；对系统召回率无自动增量。
**需动模块**：仅路由接线（human_triage/selective_escalation 消费 second_opinion 出口）；规则/信任门零改动。
**验收**：队列命中率；**人审一致率**（第二意见 uncertain 被人确认为正的比例＝A 的潜在召回证据）；confuse_02 类语义误报的人审否决率。
**回滚/审计**：enabled=False 即全关；队列条目自带 SCHEMA_VERSION `human_triage.v1`。
**预计成本**：几乎零 API，人审时间为主（当前 pilot 口径 needs_human 4–7/8 帧，需先估周人时）。

### 选项 C：放宽来源/允许模型直写 confirmed —— **禁止，不实施、不实验**

理由：信任门是防「VLM 自由文本自我声明」的唯一结构闸（RR-REAGENT-LABEL-001 排除项明文「来自通用 VLM 自由文本」）；
与 `second_opinion_review` 规则 1（不可升级、`upgrade_blocked`）和 `allow_rule_upgrade=False` 直接矛盾。
后果可预期：confuse_02 语义误报（guard 判干净、两轮一致）会**直通报警**，FPR 无界；且失去 :2114 交叉降级与 chain 审计的可追溯性。
任何「先放开再观察」都不构成合规路径。

### 选项 D：第二意见只做取证，证据重走现有受信口径（推荐与 A′ 组合）

让第二意见输出**标签区域 crop 坐标**，交**本地 OCR**（`ocr.py`/RapidOCR 口径）读字，再以既有受信来源
`ocr_label`（已在 TRUSTED_LABEL_SOURCES，**无需新增信任**）重算规则；OCR 空仍排除（规则卡排除「仅 OCR 为空」）。
**必要条件**：crop bbox 可追溯（guard 已验归一化 bb）；OCR 文本+置信入 chain；illegible/absent 声明不得仅由 OCR 空反推，仍走 B 人审。
**风险**：裁剪错位、OCR 误读字形（化学名相近字）；对「无标签」这种否定性事实证明力弱（只证「读不到」不证「没有」）。
**需动模块**：取证编排（selective_escalation tier2 口径）、facts 组装处 `ocr_label` 行来源；规则零改动。
**验收**：OCR 文本与人眼一致率；经 D 产生的 confirmed 抽检误升级=0。
**成本**：最低——crop 一次小补全 + 本地 OCR 免费。

## 3. 推荐路径与最小实验

**推荐 = B（立即）+ A 收紧版 gated pilot（随后）+ D 作证据增强**。顺序不可反：
先用 B 积累人审金标，量化「第二意见 uncertain 里有多少真是风险」，再决定是否为 A 的白名单变更付费。
**政策声明（对外统一口径）**：截至本文，**A1 不具备 confirmed 能力，未产生任何新召回**；
applied=0 的 8+8 条回放只是「链路能安全走到规则并如实回退」的证明，不是能力证明。

**最小 A/B（仅非盲 dev，禁 blind_v1）**：
- 对照臂 = 现管线（第二意见 shadow，无出口变化）；处理臂 = B 出口全开（可选 A′ 子臂：仅统计「若 A 生效会升级几条」，shadow 不改判）。
- 样本：task-52 同批 real dev 正例 + normal 对照各若干（延续 B1f 帧口径），每图 2 轮；HTTP ≤12/批。
- 指标：**normal 帧 FPR（逐类）**、逐类召回（vs 人标，manifest 自标不算金标）、**人审一致率**、escalation 率、needs_human 占比、token/延迟。
- **停止条件**（任一触发即停扩量）：处理臂出现 ≥1 条未经人审的 confirmed 误升级；escalation 率 >60%（人审不可持续）；
  单帧成本超 B1f 口径 +50%；连续失败/预算尽→abstain（不许静默 normal）；发现任何绕过 `_precheck_trusted` 的字段写法。

## 4. 未决问题（需用户/lead 拍板）

1. **是否允许第二意见成为新受信来源**（选项 A 的白名单变更授权）；若是，门槛取 assess_independence 全五因子，还是允许 provider+family+credential 三因子放宽？
2. **人审预算**：B 队列每周条数上限与优先级权重（confuse_02 类语义误报值不值得高优先）；现 needs_human 4–7/8 帧的比率能否摊薄。
3. **独立 provider 资源**：是否存在异厂商第二 VLM（账号/密钥独立）？没有则 A 的独立性证明不成立，短期只剩 B+D（D 不依赖新 provider）。
4. B1e/B1f prompt 与 guard CUES 词表口径谁先动（facts_v2 §后续「评审 B」）：mismatch 13 残留属措辞还是解析，需一个决定。
5. 主模型 confirmed 而第二意见主张弱化的最终裁决口径（现 cap 0.49）是否维持现状。

## 5. 依据清单

`reports/fusion/facts_v2_rule_adapter.md`（回放表/映射表）、`b1f_guard_demotion_audit.md`（§3 残留①②、§4 清空数、§6 applied=0）、
`prompt_ab_compact_bb_evidence_pilot.md`（误报 0/2→1/2、token/延迟）、`prompt_ab_guard_in_loop_pilot.md`（mismatch 13→9、1/4 修复）、
`src/risk_rules.py`（:71-81 白名单、:165-177 规则卡、:1477-1479、:1699-1759、:2114-2133）、`src/model_roles.py`（:1045-1107）、
`src/second_opinion_review.py`（文档头规则 1-5、:51-61）、`src/selective_escalation.py`/`src/human_triage.py`（文档头与默认参数）。
本文未运行任何新实验；全部数字摘自上述既有报告与当前代码。
