# code_audit_r896_rules · risk_rules.py / risk_policy_profile.py 逐行代码审计

- 审查人：`audit-rules`（独立代码审查子 agent；只读，未改 app/src/ui/tests，未 commit，未联网调模型，未打印 .env/key，未删数据）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；snapshot：`git 9ad232a`；时间：2026-12-21T22:13:17+08:00
- 改向：按用户 21:57 指示，只查逐行 bug / 反人性设计 / 该有但没有，**不查准确率分数**。
- 快照 hash：
  - `src/risk_rules.py` 2161 行 · sha256 `4EED576ACFA0103F0E12CF45C2844A0E7F0CA46F86641EAB5E9014830C35C831` · mtime `2026-12-18T22:03:24`
  - `src/risk_policy_profile.py` 747 行 · sha256 `0E886A6C8B7EE7BFB329ABDC41918BF0666EB3D4FEE561039A024EF04FBFE9E4` · mtime `2026-12-19T20:27:50`
- r883 状态：已查 AUDIT_CODE_r883.md 与 AUDIT_SECURITY_r883.md：两份均未提 risk_rules.py / risk_policy_profile.py，本次 15 条全部是新发现，无“r883 仍存在”条目。

## 0. 结论摘要

| 指标 | 数 |
|---|---:|
| finding 总数 | 15 |
| P0 | 0 |
| P1 | 4 |
| P2 | 11 |
| BUG | 11 |
| DESIGN | 1 |
| MISSING | 3 |
| SECURITY | 0 |

P0=0。最重的三条：**R896-RULES-01**（多个 confirmed 候选时 `max(SEVERITY_RANK)` 选到较轻等级，high 被 medium 盖掉）、**R896-RULES-02**（“无明火/没有火焰”的否定句被当成工作中的热源，误报 confirmed high）、**R896-POLICY-01 / 02**（41 个“可调”参数有 26 个没人读；`risk` 枚举在 gate 里被当成 SUPPRESSED）。

## 1. 总表

| ID | 级别 | 类别 | 标题 | 位置 | 信心 |
|---|---|---|---|---|---|
| R896-RULES-01 | P1 | BUG | 试剂多个 confirmed 候选选主结论时 max(SEVERITY_RANK) 选反了，high 被 medium 盖掉 | `src/risk_rules.py:1663（SEVERITY_RANK 定义见 :130）` | 确认 |
| R896-RULES-02 | P1 | BUG | “无明火/没有火焰”这类否定句被当成正在工作的明火热源，误报 confirmed high | `src/risk_rules.py:408-409, 419-423` | 确认 |
| R896-RULES-03 | P2 | BUG | OCR 已读到可读标签文本，label_precheck 说 missing 时仍 confirmed，OCR 反证被覆盖丢弃 | `src/risk_rules.py:589-595, 713-741, 1692-1698` | 确认 |
| R896-RULES-04 | P2 | BUG | 显式 distance_verified=False 被可信 source 覆盖，距离未验证仍确认 high | `src/risk_rules.py:984-985（使用点 :1320, :1326, :1386）` | 确认 |
| R896-RULES-05 | P2 | BUG | 自相矛盾的事实被判 rejected（排除）而非 uncertain，踩自己声明的契约 | `src/risk_rules.py:3-5（契约）, :1925-1926, :2047-2054, :1836-1839, :713-716` | 确认 |
| R896-RULES-06 | P2 | BUG | 孤立预检升格只取 group[0]，同容器后续行丢失；与正常挂接路径结论不一致 | `src/risk_rules.py:799-817（尤其 :799, :802, :805）` | 确认 |
| R896-RULES-07 | P2 | BUG | RULE_CARDS 的触发/排除文案与实现及测试相反（实验服缺失豁免、仅护目镜缺失降级） | `src/risk_rules.py:159-160, 1565-1589（对照 tests/test_risk_rules.py:1213-1222, 200-225）` | 确认 |
| R896-RULES-08 | P2 | BUG | 障碍物候选对象只查 id/kind/evidence，忽略 name/observation，通用 kind 时被直接 rejected | `src/risk_rules.py:2003-2008（对照洒漏分支 :2055 使用 name/observation）` | 确认 |
| R896-RULES-09 | P2 | MISSING | arbitrate_findings 在默认主流程没有输入：perception 从不带 arbitration，双源裁决代码实际不执行 | `src/risk_rules.py:1090；src/pipeline.py:368-375；src/agents.py:1110-1117` | 确认 |
| R896-RULES-10 | P2 | BUG | ppe_checks 与 ppe_precheck.people 同时出现时同一人被评估两次，重复 finding 且位置编号错 | `src/risk_rules.py:1467-1474` | 确认 |
| R896-POLICY-01 | P1 | MISSING | 41 个“用户可调”参数有 26 个没有任何消费者；改了能校验、hash 也变，但 gate 决策不变 | `src/risk_policy_profile.py:257-313（PARAM_VALIDATORS）, :548-557；对照 src/risk_policy_gate.py:116-268` | 确认 |
| R896-POLICY-02 | P1 | BUG | DECISION_POLICIES 明确允许 "risk"，但唯一消费者把非 human_review 一律当 SUPPRESSED，配置含义正好相反 | `src/risk_policy_profile.py:82, :267, :285-286, :290；对照 src/risk_policy_gate.py:130, :205, :222` | 确认 |
| R896-POLICY-03 | P2 | MISSING | 用户确认的 7 类风险口径 profile 没有产品入口，也不进入默认 pipeline：改了主分析完全不变 | `src/risk_policy_profile.py:3-5, :398-402；src/pipeline.py:341-350；src/risk_rules.py:65-66, :1390` | 确认 |
| R896-POLICY-04 | P2 | BUG | save_policy / CLI --out 直接 write_text 非原子覆盖，崩溃可留下半截 profile，也没有覆盖保护 | `src/risk_policy_profile.py:560-569, :731-732` | 确认 |
| R896-POLICY-05 | P2 | DESIGN | 用户覆盖参数后 param_sources/default_assumption_notes 不更新，溯源仍称“default_assumption” | `src/risk_policy_profile.py:620-633（对照 :348-368 的校验）` | 疑点 |

## 2. 逐条详情

### R896-RULES-01 · P1 · BUG · 试剂多个 confirmed 候选选主结论时 max(SEVERITY_RANK) 选反了，high 被 medium 盖掉

- **位置**：`src/risk_rules.py:1663（SEVERITY_RANK 定义见 :130）`
- **证据原文**：

```text
SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "uncertain": 3}  (:130)
primary = max(selected_group, key=lambda candidate: SEVERITY_RANK[candidate["severity"]])  (:1663)
```

- **触发条件**：同一试剂容器同时 confirmed 多条：例如 盐酸 open=True 且 near_people=True（:1844 把 OPEN 设 high）+ 标签 missing/illegible（medium）+ on_floor/placement=aisle/blocks_exit（:1863 把 PLACEMENT 设 high）。
- **影响**：max 取到 rank 数字最大的那个，即最轻的 medium/low；实测三条 confirmed 时最终 rule_id=RR-REAGENT-LABEL-001、severity=medium，敞口酸+堵塞出口的高危结论在 severity/主 rule_id/报告高危统计里被降成中危。
- **修法**：改成 min(..., key=SEVERITY_RANK)（0 才是最高），或另写显式优先级；主规则应按“最严重已确认候选”选。补回归：确认组含 high+medium 时 severity/rule_id 必须取 high。
- **测试建议**：构造 acid + near_people + open=True + on_floor + in_aisle + blocks_exit + label_precheck missing(complete) 的事实；断言 status=confirmed、severity=high、rule_id=RR-REAGENT-OPEN-001（或 PLACEMENT），matched_rule_ids 同时含三个规则。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro3_896.py：输出 RR-REAGENT-LABEL-001 confirmed medium ['RR-REAGENT-LABEL-001','RR-REAGENT-OPEN-001','RR-REAGENT-PLACEMENT-001']，evidence 已并入全部三条。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-02 · P1 · BUG · “无明火/没有火焰”这类否定句被当成正在工作的明火热源，误报 confirmed high

- **位置**：`src/risk_rules.py:408-409, 419-423`
- **证据原文**：

```text
or any(cue in observation for cue in ("燃烧的火焰", "明火", "正在燃烧"))  (:408)
or ("火焰" in observation and not any(cue in name_id for cue in (...)))  (:409)
if any(cue in text for cue in ("点燃的火焰", "明火", "正在加热", "加热中", "发红", "工作中", "点燃的蜡烛", "燃烧的蜡烛", "正在燃烧")):  return True  (:421-423)
```

- **触发条件**：非热源物品的 evidence/observation 写“旁边无明火”“没有火焰”“未见明火”等否定句；同时有可燃/试剂 item，且有 relation（同台面、无隔挡、可靠距离）或 near_heat。_is_heat 与 _heat_active 的正向子串都会命中“明火/火焰”，而 :419 的否定清单没有“无明火/没有明火/无火焰/没有火焰”。
- **影响**：实测：item 烧杯 evidence“旁边无明火” + 纸巾 + 10cm relation 被输出 RR-FLAMMABLE-HEAT-001 confirmed/high，证据写成“工作中的烧杯与已确认易燃/可燃物纸巾相距 10 cm”。一条明确否认明火的描述反而生成最高级别误报；会污染高危统计并让人审看到伪造的“工作中的热源”。
- **修法**：_is_heat/_heat_active 在看到正向词前先识别否定模式（(无|没有|未见|未发现|不含|非)\s*[\u4e00-\u9fff]{0,2}(明火|火焰) 等），命中则 _is_heat 返回 False 或 _heat_active 返回 False/None；用带边界的正则而不是单纯 in。保持“未点燃的蜡烛”、 “无明火电热板”不误杀：后者若 name/kind 明确是电热板，仍可作热源但 active 应为未知而不是自动 True。
- **测试建议**：新增：烧杯 evidence“旁边无明火”+纸巾+10cm 关系 → 不应出现 flammable confirmed（最好无 finding 或 active 未知的 uncertain）；“无火焰的加热板” active 未知；“点燃的蜡烛”行为不变。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro2_896.py：输出 [('RR-FLAMMABLE-HEAT-001','confirmed','工作中的烧杯与已确认易燃/可燃物纸巾相距 10 cm，同台面且无有效防火隔挡','')]；rr._is_heat(...) is True。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-03 · P2 · BUG · OCR 已读到可读标签文本，label_precheck 说 missing 时仍 confirmed，OCR 反证被覆盖丢弃

- **位置**：`src/risk_rules.py:589-595, 713-741, 1692-1698`
- **证据原文**：

```text
if _readable_label_text(target.get("label_text")) and not target.get("label_status"): target["label_status"] = "present"  (:594-595)
for key in label_keys:
    if key in label_row: target[key] = label_row[key]  (:727-729；label_row.label_text="" 会把 OCR 文本清空)
positive = bool(statuses & {"present", "readable", "clear"}) or any(_readable_label_text(row.get("label_text")) for row in label_checks)  (:738-740；只看 label_checks)
```

- **触发条件**：facts.ocr 对同一 item 给出可读 label_text（如“盐酸”），同时 reagent_checks 中 label_precheck 的 label_status=missing、label_text=""，complete/region_visible/ghs_visible=false 等齐全（只用 label_checks，看不到 OCR 文本）。
- **影响**：实测输出 RR-REAGENT-LABEL-001 confirmed medium，理由是“标签缺失/脱落”；但 OCR 明明读出了标签文字，按模块契约（:3-5 矛盾时 uncertain）应判冲突而不是确认。可能把有标签的试剂误报为无标签。
- **修法**：合并 label 证据时保留非空 OCR label_text；在 _link_reagent_checks 的 positive/negative 判定中把 target 原有可读 OCR 文本计入 positive，与 precheck missing/illegible 冲突→ label_status=conflict、label_check_complete=False；至少不要用空 label_text 覆盖非空 OCR 文本。
- **测试建议**：新增 item 盐酸 + ocr label_text="盐酸" + precheck missing 的用例，断言 uncertain 且 uncertainty 含“冲突”；同时保留纯 missing 的既有 confirmed 用例。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro5b_896.py：输出 RR-REAGENT-LABEL-001 confirmed medium。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-04 · P2 · BUG · 显式 distance_verified=False 被可信 source 覆盖，距离未验证仍确认 high

- **位置**：`src/risk_rules.py:984-985（使用点 :1320, :1326, :1386）`
- **证据原文**：

```text
def _distance_verified(row):
    return row.get("distance_verified") is True or _source(row) in TRUSTED_DISTANCE_SOURCES  (:984-985)
```

- **触发条件**：relation 明确 distance_cm=30, distance_verified=False，同时 source 为 manual/measured/calibrated/structured_fact（这些在 TRUSTED_DISTANCE_SOURCES, :76）；其余 same_surface=True、protective_barrier=False、身份/置信度齐全。
- **影响**：实测输出 RR-FLAMMABLE-HEAT-001 confirmed high；显式“距离未验证”的布尔被忽略。只要上游把来源填成可信来源，distance_verified 字段就失去否决权。
- **修法**：若行里存在 distance_verified 键，严格按它（is True）判定；只有字段缺省时才用 source 白名单兜底。补充相反/缺失字段两种用例。
- **测试建议**：heat_fuel_facts 的 relation 设 distance_verified=False, source="manual"；断言 uncertain（缺少可靠非负距离）而不是 confirmed。另加一条字段缺省且 source=measured 的既有行为回归。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro_896.py 第 1 项：distance_verified=False + source=manual -> confirmed high。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-05 · P2 · BUG · 自相矛盾的事实被判 rejected（排除）而非 uncertain，踩自己声明的契约

- **位置**：`src/risk_rules.py:3-5（契约）, :1925-1926, :2047-2054, :1836-1839, :713-716`
- **证据原文**：

```text
模块 docstring: “关键事实缺失、矛盾或置信度不足时返回 uncertain；有明确排除条件时返回 rejected。” (:4-5)
包装：elif intact is True: status, severity, ... = "rejected" ... "包装完整"  (:1925-1926；不看 exposed=True)
洒漏：if row.get("reflection_only") is True ... emit("rejected"...)  (:2047-2050)
      if row.get("liquid_visible") is False: emit("rejected"...)  (:2052-2053)
试剂敞口：if open_state is True or item.get("sealed") is False:  (:1836；open=False 且 sealed=False 也确认敞口)
```

- **触发条件**：同一行事实同时说 intact=True 且 contents_exposed=True；或 reflection_only=True 且 liquid_visible=True/bounded=True；或 liquid_visible=False 且 bounded=True；或 open=False 且 sealed=False。多行 reagent_checks 的状态键也是后一行覆盖前一行（:713-716），open True/False 冲突时不报 conflict。
- **影响**：对包装/洒漏的这两种矛盾，实测返回 rejected/uncertain、“包装完整”或“反光/阴影”，把风险清零；相当于矛盾时偏向安全结论。多行 precheck 冲突也悄悄取后者而不是 uncertain。
- **修法**：在各规则入口先做“互相矛盾字段”检查：intact=True 与 exposed=True、reflection_only=True 与 liquid_visible=True、liquid_visible=False 与 bounded=True、open=False 与 sealed=False 等→ uncertain + 明确 conflict uncertainty；多行状态键合并也检测冲突。
- **测试建议**：新增四组冲突输入的 parametrize：断言 status=uncertain、severity=uncertain、confidence<=0.49；并保留各字段单独的已确认/排除行为。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro_896.py 第 2、3 项：intact=True+contents_exposed=True -> rejected；reflection_only=True+liquid_visible=True,bounded=True -> rejected。另两项为静态核对。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-06 · P2 · BUG · 孤立预检升格只取 group[0]，同容器后续行丢失；与正常挂接路径结论不一致

- **位置**：`src/risk_rules.py:799-817（尤其 :799, :802, :805）`
- **证据原文**：

```text
source = _source(group[0]) or "reagent_precheck"  (:799)
placement = _norm(group[0].get("placement"))  (:802)
pseudo = dict(group[0])  (:805)
该函数在 _link_reagent_checks 之后调用（:2105-2106），因此 adopted 行不会再经过 :713-754 的多行合并。
```

- **触发条件**：恢复路径（items 为空）下，同一 item_id 有两条 statuses 都为 missing 的孤立预检：第一条 label_check_complete=False、第二条 True，placement 都是 cabinet。正常挂接时 _link_reagent_checks 会按 max(complete,region,conf) 选到 complete 的行并 confirmed；孤立升格只看第一条。
- **影响**：实测同样两条预检，挂到 item 上 → confirmed；作为孤立行升格 → uncertain（“缺少完整标签检查或 GHS 可见性事实”）。恢复到具体容器的确认结论被丢失，且 ghs_visible/label_text/complete 等后续行字段也被丢弃。
- **修法**：让 _adopt_orphan_reagent_checks 复用 _link_reagent_checks 的字段合并逻辑：对 group 做 label_row 选取、positive/negative 冲突检查、状态键合并，再构造 pseudo；至少不要让 group[0] 决定全部事实。
- **测试建议**：对同一 group（complete=False/True 两行或 ghs 只在后行）分别走 attached 与 orphan 两条路，断言两者 status/severity/主 rule 相同；orphan 仍保留 _orphan_adopted 审计字段。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro_896.py 第 4 项：orphan duplicate rows -> uncertain；attached duplicate rows -> confirmed。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-07 · P2 · BUG · RULE_CARDS 的触发/排除文案与实现及测试相反（实验服缺失豁免、仅护目镜缺失降级）

- **位置**：`src/risk_rules.py:159-160, 1565-1589（对照 tests/test_risk_rules.py:1213-1222, 200-225）`
- **证据原文**：

```text
RULE_CARDS[RR-PPE-MISSING-001][trigger]: “实验区内未戴护目镜独立于任务类型，但仅护目镜缺失降为低风险警告，手套/实验服缺失要求化学操作上下文。”
exclusions: “仅手套/实验服缺失且明确为记录、显微镜观察或讨论等非化学操作任务。” (:159-160)
实现：elif states["coat"] is False and person_zone in LAB_ZONES: status="confirmed"; severity="medium"  (:1583-1589；:1590 的 task_context=="nonchemical" 分支在后面永远轮不到 coat 缺失)
severity = "high" if active_chemical and any(key in missing for key in ("goggles", "gloves")) else ("low" if goggles_only else "medium")  (:1569-1572)
```

- **触发条件**：wet_lab 中 person goggles=True, gloves=True, coat=False, task_type=discussion, chemical_handling=False → 实现 confirmed medium（测试 :1213 明确断言此结果）；或 task_type=chemical_handling 且仅 goggles=False → 实现 confirmed high（测试 :216 明确断言）。
- **影响**：同一条规则卡说“仅实验服缺失且明确非化学操作”要排除，引擎却把 discussion 场景报成 confirmed medium；卡说“仅护目镜缺失降为低风险警告”，化学任务仅缺护目镜又报 high。用户/复核者按规则卡读会得到与 finding 相反的预期，很难判断哪边是权威，后续改策略也容易踩坑。
- **修法**：统一单一事实来源：按最新产品口径二选一——若实现是新口径，就改 RULE_CARDS 的 trigger/exclusions；若卡片是口径，则把 task_context=="nonchemical" 的判断提前到 coat 分支（或合并条件），并按 diagnostics 调整 goggles-only 的 severity。同步改现有断言/测试。
- **测试建议**：为 discussion+coat=False、data_recording+coat=False、chemical_handling+goggles-only 三个场景固定期望，并断言 RULE_CARDS 的文案包含与实现一致的边界（或另建机器可读规则表）。
- **信心**：确认
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-08 · P2 · BUG · 障碍物候选对象只查 id/kind/evidence，忽略 name/observation，通用 kind 时被直接 rejected

- **位置**：`src/risk_rules.py:2003-2008（对照洒漏分支 :2055 使用 name/observation）`
- **证据原文**：

```text
object_text = _norm(" ".join(str(row.get(key) or "") for key in ("id", "kind", "evidence")))  (:2003)
if not object_cues:
    emit("rejected", "uncertain", "观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选")  (:2007-2008)
solid_text = _norm(" ".join(str(row.get(key) or "") for key in ("name", "kind", "evidence", "observation")))  (:2055)
```

- **触发条件**：obstructions 行：id="box", kind="obstruction"（泛化类型）, name="纸箱", location="通道", source="obstruction_precheck", confidence=.95, obstructs=True, in_walkway=True, blocks_exit=True，context 有“走廊通道”。
- **影响**：实测找不到 object_cues → rejected“不属于...通道阻塞候选”，连 uncertain 都不留；同一份对象在 items 里 name 也是纸箱。其它 bond 判断都吃 name/observation，只有这一处不吃，结构化模型若把 kind 填泛化值就漏掉真实阻塞。
- **修法**：object_text 加入 name/observation（或直接复用同一份 item 文本）；对“instrument box→箱子”等别名照旧处理；泛化 kind 但 name 清晰时应得 uncertain 以上，而不是 rejected。
- **测试建议**：用上述 kind="obstruction"+name="纸箱" 行复现，断言应 confirmed（context 足够时）而非 rejected；同时确保 kind="玻璃瓶" 的非候选对象仍 rejected。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro6_896.py 第 2 项：obstruction name -> rejected '观测对象不属于纸箱、推车、凳子、电线等通道阻塞候选'。
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-09 · P2 · MISSING · arbitrate_findings 在默认主流程没有输入：perception 从不带 arbitration，双源裁决代码实际不执行

- **位置**：`src/risk_rules.py:1090；src/pipeline.py:368-375；src/agents.py:1110-1117`
- **证据原文**：

```text
pipeline.py:368-370：
arbitration = perception.get("arbitration")
if self.flags["use_risk_rules"] and isinstance(arbitration, dict):
    final_rows = arbitrate_findings(...)
PerceptionAgent 的合并路径输出只有 scene_description/facts/findings/rule_findings/model_findings/tool_requests（agents.py:1110-1117），没有 arbitration；全库 src/app 搜索也无任何 perception["arbitration"] 赋值者。
```

- **触发条件**：正常走 pipeline 的默认路径（PerceptionAgent._run_combined 或 _run_legacy）；没有外部手工注入 arbitration。
- **影响**：arbitrate_findings（本地/云端规则候选 + 独立审核意见的最终裁决）永远不会被调用；“调度 Agent”trace 不会出现；产品里只有 evaluate_risk 单源 findings。若上层以为双源仲裁存在，会高估交叉核验覆盖。
- **修法**：如果这是计划功能：由感知/调度层产出 {local, cloud, review} 并在 pipeline 传入，补端到端测试；如果已经废弃：在 docstring/接口加 deprecated 并删除 pipeline 死分支，避免误以为有仲裁。
- **测试建议**：新增 pipeline 集成测试，构造 PerceptionAgent 输出（含/不含 arbitration）断言仲裁被调用与审查意见进入证据链；或对该函数加 deprecated 标识并测不会产生 import 依赖。
- **信心**：确认
- **r883**：新发现（r883 未覆盖本文件）

### R896-RULES-10 · P2 · BUG · ppe_checks 与 ppe_precheck.people 同时出现时同一人被评估两次，重复 finding 且位置编号错

- **位置**：`src/risk_rules.py:1467-1474`
- **证据原文**：

```text
def _ppe_rows(facts):
    rows = _rows(facts, "ppe_checks")
    if "ppe_precheck" in facts:
        raw = facts.get("ppe_precheck")
        if isinstance(raw, Mapping):
            raw = raw.get("people", [])
        rows.extend(_rows({"ppe_precheck": raw}, "ppe_precheck"))
    return rows  (:1467-1474；无去重)
```

- **触发条件**：facts 同时给 ppe_checks=[p1] 和 ppe_precheck={"people":[p1]}（文档 :26-27 说两种结构都接受；合并外部 facts 或兼容桥时可能出现）。
- **影响**：实测同一人（person_id=p1）输出两条 RR-PPE-MISSING-001 confirmed，location 分别为“第 1 人”“第 2 人”。同一事件在报告里算两次，置信/统计重复；编号也会误导人认为有两个不同的人。
- **修法**：先根据 person_id（或规范化字段指纹）合并去重两路来源；同一 id 冲突时按保守规则（uncertain）处理；或者明确重一来源优先并在入口拒绝混用。
- **测试建议**：把同一 person 同时放进两个结构，断言只产生一条 finding 且 location 为“第 1 人”；再测两路各有不同 person 时仍两条。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro6_896.py 第 1 项：输出两条 [RR-PPE-MISSING-001, '第 1 人', confirmed], [RR-PPE-MISSING-001, '第 2 人', confirmed]。
- **r883**：新发现（r883 未覆盖本文件）

### R896-POLICY-01 · P1 · MISSING · 41 个“用户可调”参数有 26 个没有任何消费者；改了能校验、hash 也变，但 gate 决策不变

- **位置**：`src/risk_policy_profile.py:257-313（PARAM_VALIDATORS）, :548-557；对照 src/risk_policy_gate.py:116-268`
- **证据原文**：

```text
PARAM_VALIDATORS 共 41 个参数键（ppe 5 / reagent 4 / flammable 9 / food 3 / spill 6 / packaging 7 / bulging 7）。除本文件外全库 src/*.py 引用搜索：只在 risk_policy_gate / heat_activity_state / autonomous_risk_orchestrator 找到 15 个参数名，26 个完全无引用：configurable, clearly_visible_unlabeled_bottle_in_cabinet, active_option, require_distinct_identifiable_flammable, require_same_bench, require_no_barrier, unknown_liquid_counts_as_flammable, heat_source_only_counts, visible_liquid_or_leak_counts, blocks_aisle_or_exit_counts, bio_cabinet_brown_residue_policy, reflection_shadow_texture_counts, liquid_contained_in_tray_counts, rupture_required, barrier_breach_or_content_exposed_required, crease_counts, stale_counts, label_damage_only_counts, exterior_box_only_counts, applies_to, obvious_bulge_counts, severe_deformation_counts, slight_dent_counts, natural_wrinkle_counts, commons035_frame_policy, unclear_or_occluded_policy。
require_active_heat_source 虽被引用，但 gate :169-170 在 active is False 时已 return SUPPRESSED，:171-172 的 False 分支在其后永远到达不了。
```

- **触发条件**：用户用 set_param/update_rule 或 CLI --set 修改例如 require_same_bench=False、require_no_barrier=False、unknown_liquid_counts_as_flammable=True、applies_to、obvious_bulge_counts 等；或把 require_active_heat_source=False 后仍给 heat_active=False。
- **影响**：update_rule 通过 validate_policy、effective_policy_hash 变化、CLI 可保存，但 evaluate_candidate 的 decision 不变。实测 require_same_bench=False + same_bench=False → suppressed；unknown_liquid_counts_as_flammable=True + unknown_liquid=True → suppressed；require_active_heat_source=False + heat_active=False → suppressed；改前后 policy hash 不同。用户得到“已生效”的假象，这是“所有口径均可调”的核心承诺落空。
- **修法**：为每个参数在 gate 对应 evaluator 里实现分支；无法实现的参数从 PARAM_VALIDATORS/配置中删除或标 read_only；加一张“参数清单 × gate 是否读取”的单测，防止再丢。注意把 require_active_heat_source 的判断放到 active is False 之前。
- **测试建议**：参数化：对每个 PARAM_VALIDATORS 参数找一个能翻转 decision 的候选与两个合法取值，断言修改前后 decision 不同；至少覆盖上述 3 个已复现例子与 require_active_heat_source。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro_896.py 第 7a/7b/7c/7d 项：三个参数改成“放宽”决定后仍 suppressed；hash changed=True。
- **r883**：新发现（r883 未覆盖本文件）

### R896-POLICY-02 · P1 · BUG · DECISION_POLICIES 明确允许 "risk"，但唯一消费者把非 human_review 一律当 SUPPRESSED，配置含义正好相反

- **位置**：`src/risk_policy_profile.py:82, :267, :285-286, :290；对照 src/risk_policy_gate.py:130, :205, :222`
- **证据原文**：

```text
DECISION_POLICIES = ("risk", "normal", "human_review")  (:82)
"distant_or_cabinet_unclear_label_policy": _enum(*DECISION_POLICIES)  (:267)
"empty_or_packaging_only_policy": _enum(*DECISION_POLICIES)  (:285)
"old_stain_policy": _enum(*DECISION_POLICIES)  (:290)
gate: return _result(rt, HUMAN if pol == "human_review" else SUPPRESSED, ...)  (risk_policy_gate.py:130, :205, :222)
```

- **触发条件**：set_param(policy, "spill_or_obstruction", "old_stain_policy", "risk")（或 empty_or_packaging_only_policy / distant_or_cabinet_unclear_label_policy），然后 evaluate_candidate 给对应候选（old_stain=True / empty_packaging=True / label_visibility=distant）。
- **影响**：实测三者全部返回 suppressed（原意 risk 应产生 risk_candidate）。配置里的 "risk" 变成一个“静音键”；且 test_risk_policy_profile.py:320-343,554-557 明确把 "risk" 当合法值验证，用户更难察觉。
- **修法**：gate 三个分支实现 risk→RISK（或把枚举收窄到它真正支持的值），同时 profile 的 DECISION_POLICIES 与说明同步；补这三处的 param 化 gate 测试。
- **测试建议**：对 three policy params 在 "risk"/"human_review" 下断言 decision 分别含 risk_candidate / human_review，且不再是 suppressed。
- **信心**：确认
- **最小复现**：D:\XHHinfo\tmp\audit_rules_repro4_896.py：old_stain_policy/empty_or_packaging_only_policy/distant_or_cabinet_unclear_label_policy = risk → suppressed。
- **r883**：新发现（r883 未覆盖本文件）

### R896-POLICY-03 · P2 · MISSING · 用户确认的 7 类风险口径 profile 没有产品入口，也不进入默认 pipeline：改了主分析完全不变

- **位置**：`src/risk_policy_profile.py:3-5, :398-402；src/pipeline.py:341-350；src/risk_rules.py:65-66, :1390`
- **证据原文**：

```text
模块 docstring: “它不接入默认 pipeline、不做自动确认、不是验收/安全指标” (:4-5)
validate_policy 强制 wired_into_default_pipeline is False，否则 _err（:398-402；config/risk_policy_r746.json:15 也是 false）
pipeline.py:345 直接 rule_findings = evaluate_risk(facts)（不传 profile）
risk_rules.py:66 MAX_HEAT_DISTANCE_CM = 50.0；:1390 用它做阈值，不与 profile 的 same_bench_max_distance_cm 相连
全库 app/server.py 和 ui/ 无 risk_policy_profile / risk_policy_r746 的调用或 endpoint。
```

- **触发条件**：用户/维护者想按 r746 的 “7 条风险口径全部 user_editable” 调整主分析：通过 GUI、API 或改 config。
- **影响**：产品里没有入口可看/改；即使 CLI 用 --out 改了 profile，默认 pipeline 的 evaluate_risk 完全不用它（它只被 shadow orchestrator/gate 使用）。validate_policy 还禁止把 wired 标 true。用户以为口径已调，实际主分析仍按硬编码 50cm 和常量规则。
- **修法**：要么在 pipeline/server 接 profile 的 effective params 并开放 API/UI；要么明确把这些配置提供入口下架/标为 shadow-only，并去掉“全部可调”的对外承诺；启用前需改 validate_policy 的 wired 约束并补端到端测试。
- **测试建议**：新建一个 profile 把 same_bench_max_distance_cm 改小，跑一次 pipeline.analyze 断言 finding 状态改变；或加一条契约测试确认 profile 仅在 shadow 模块被使用且 UI 不暴露。
- **信心**：确认
- **r883**：新发现（r883 未覆盖本文件）

### R896-POLICY-04 · P2 · BUG · save_policy / CLI --out 直接 write_text 非原子覆盖，崩溃可留下半截 profile，也没有覆盖保护

- **位置**：`src/risk_policy_profile.py:560-569, :731-732`
- **证据原文**：

```text
def save_policy(policy, path):
    validate_policy(policy)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(policy, ...) + "\n", encoding="utf-8")
    return target  (:560-569)
main: if args.out is not None: written = save_policy(policy, args.out)  (:731-732；直接覆盖)
```

- **触发条件**：用户用 --out 指向已有 profile（常见：反复保存同一文件），写入过程中断电/被杀/磁盘满；或手滑指定了已有重要 JSON 路径。
- **影响**：write_text 先截断再写，失败可留下 0 字节/半截 JSON，而 load_policy 下次会 PolicyValidationError/JSONDecodeError，原有效 profile 已丢；CLI 没有备份、--force 或提示。与仓库其它已修的原子写模式（r883 P3-14 等）不一致。
- **修法**：写同目录唯一 tmp、flush/fsync 后 os.replace；覆盖已有文件前备份或要求 --force；失败时保留旧文件。main 的 --out 也应报告真实写入结果。
- **测试建议**：用 monkeypatch 在 tmp.write 抛异常，断言目标旧文件不变；用临时目录测完整保存-重载往返；测对已存在文件覆盖的策略。
- **信心**：确认
- **r883**：新发现（r883 未覆盖本文件）

### R896-POLICY-05 · P2 · DESIGN · 用户覆盖参数后 param_sources/default_assumption_notes 不更新，溯源仍称“default_assumption”

- **位置**：`src/risk_policy_profile.py:620-633（对照 :348-368 的校验）`
- **证据原文**：

```text
update_rule 只改 params[key]、rule.user_modified、rule.revision、顶层 revision/updated_by/updated_at (:620-630)，从不改 rule["param_sources"] / rule["default_assumption_notes"]。
validate_policy 要求 notes 的键集合 == {k for k, s in param_sources.items() if s == SOURCE_DEFAULT_ASSUMPTION} (:363-366)。
```

- **触发条件**：用 set_param/update_rule 覆盖任一原来源为 default_assumption 的参数（如 flammable_near_heat.require_same_bench=True→False，param_sources 原为 default_assumption，测试 :130 确认）。
- **影响**：覆盖后 param_sources["require_same_bench"] 仍是 "default_assumption"，default_assumption_notes 仍声称是未拍板的默认假设；阅读 profile 的审计者会把用户刚改的值误认为仍是默认提案。user_modified 只是规则级粗粒度标记，无法区分哪个参数被改。
- **修法**：扩展 SOURCES 增加 user_override（或 user_modified_2026-…），update_rule 把被覆盖参数来源改为该值、移出 default_assumption_notes 或改写 note；或至少记录 per-param last_modified。若按“来源=原始来源”，则字段名/文档必须说清，并另加 override 记录。
- **测试建议**：覆盖 default_assumption 参数后断言 param_sources 值变化、notes 键集合一致、validate_policy 通过、effective_policy_hash 不受元数据变化影响。
- **信心**：疑点
- **r883**：新发现（r883 未覆盖本文件）

## 3. 已读范围与未覆盖

### 已完整逐行通读（按行号顺序分段）

| 文件 | 已读行号 | 行数 | 覆盖 |
|---|---|---:|---|
| `src/risk_rules.py` | 1-2161 | 2161 | 100% |
| `src/risk_policy_profile.py` | 1-747 | 747 | 100% |

合计 **2908 行**（risk_rules.py 2161 + risk_policy_profile.py 747）。

### 跨文件核对（只读）

- src/risk_policy_gate.py：1-351 全读（确认 41 个参数里哪些被读取、risk 枚举的真实分支）
- src/pipeline.py：330-409（evaluate_risk 调用点、arbitration 注入条件）
- src/agents.py：1-209、330-509、1060-1332、1440-1519、1133-1332 相关段（_precheck_rows/_sanitize_row、感知输出、仲裁输入、证据链）
- tests/test_risk_rules.py：抽查 60-119、195-239、235-374、536-655、790-859、975-1014、1020-1119、1160-1259、1410-1489 等关键断言
- tests/test_risk_policy_profile.py、tests/test_risk_policy_gate.py：相关断言 grep/抽查
- 全库 src/*.py 对 41 个参数名、arbitration、bbox_norm 等调用的静态引用搜索

### 未覆盖 / 边界

- 未逐行阅读其它所有模块（仅按调用方/测试抽查）；其它模块的问题由对应审查员负责
- 未审风险口径准确率、benchmark 分数、模型调优（按 21:57 改向不查）
- 未调模型/未联网；未改 app/src/ui/tests；未 commit；未删数据
- 既有测试 391 个全部通过，但不代表上述缺陷被覆盖（新发现的复现均可绕过现有断言）

## 4. 验证记录

### 既有 pytest 基线（只读运行）

- `tests/test_risk_rules.py, tests/test_risk_policy_profile.py` → **272 passed in 0.85s**
- `tests/test_risk_policy_gate.py, tests/test_risk_rules_integration.py` → **119 passed in 2.16s**

这些既有测试全绿，说明下列缺陷没有被现有用例覆盖（例如 RULES-01 的多候选选主、RULES-02 的否定句、RULES-06 的 orphan 多行、RULES-08 的 name、POLICY-01 的 26 个未读参数）。

### 最小复现脚本（都在 D:\XHHinfo\tmp，只读调用项目代码，未改仓库业务文件）

- `D:\XHHinfo\tmp\audit_rules_repro_896.py（#1 distance_verified/#2 包装冲突/#3 洒漏冲突/#4 orphan 多行/#5 PPE 卡片/#6 无明火/#7 政策参数）`
- `D:\XHHinfo\tmp\audit_rules_repro2_896.py（无明火 confirmed）`
- `D:\XHHinfo\tmp\audit_rules_repro3_896.py（试剂多候选 severity 选反）`
- `D:\XHHinfo\tmp\audit_rules_repro4_896.py（policy risk 枚举被 suppressed）`
- `D:\XHHinfo\tmp\audit_rules_repro5b_896.py（OCR text 与 missing precheck 冲突）`
- `D:\XHHinfo\tmp\audit_rules_repro6_896.py（PPE 双结构重复 / obstruction name）`

复现要点：RULES-01 实测 `RR-REAGENT-LABEL-001 confirmed medium`（而 OPEN/PLACEMENT 均 confirmed high）；RULES-02 实测烧杯“旁边无明火”+ 纸巾 10cm → `RR-FLAMMABLE-HEAT-001 confirmed high`；RULES-03 实测 OCR 读到“盐酸”仍 `confirmed missing`；RULES-04 实测 `distance_verified=False, source=manual` → confirmed high；RULES-06 orphan 两行（complete=False/True）→ uncertain，而 attached 同样两行 → confirmed；RULES-08 kind=obstruction/name=纸箱 → rejected；RULES-10 双结构同一个人 → 两条 confirmed；POLICY-01 三例放宽后仍 suppressed 且 hash 变；POLICY-02 三个 `risk` 枚举 → suppressed。

> 说明：本报告所有源码行号以本快照 sha256 为准；审查期间源码文件未被我修改。
