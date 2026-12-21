# 逐行代码审计 · code_audit_r896_evidence

- 审计人：`audit-evidence`（子 agent；只读审查，未改 app/src/ui/tests/config，未 commit）
- 快照：2026-12-21 22:37 +08:00；git HEAD `9ad232a`
- 范围：6 个 evidence/facts/rule shadow 模块，共 **3428 行**，全部逐行读完（下表）。
- 方式：read 工具按行号顺序分段通读；可疑点用 `D:\XHHinfo\tmp` 小脚本做只读最小复现；只跑 6 个相关测试文件。**不查准确率分数。**

## 0. 汇总

| 级别 | 数量 | 说明 |
|---|---:|---|
| **P0** | 0 | 无（6 个文件均 shadow/未接生产 pipeline；没有可达的安全/隐私/数据丢失） |
| **P1** | 3 | EV-01 / EV-04 / EV-09：会造成安全方向错判或适配器对多数类别失效 |
| **P2** | 12 | 边界 bug / 设计缺陷 / 缺失功能 |
| 合计 | 15 | BUG 9 / DESIGN 4 / MISSING 2 / SECURITY 0；信心均为「确认」 |

**r883 关系**：`AUDIT_CODE_r883.md`/`AUDIT_SECURITY_r883.md` 没有点名这 6 个文件，也没有对应行列；本次 15 条均为新发现，**0 条可标「r883 仍存在」**。EV-03 与 r883 P3-14 同型但文件不同；EV-07 是 `a4_union_adversarial_review.md` §5.2 已记录的残余，不计 r883。

**验证基线**：6 个相关测试文件 **224 passed in 0.79s**。全部发现都在现有测试覆盖之外（或为已承认残余），基线绿灯不等于这些边界已被覆盖。

## 1. 总表

| ID | 级别 | 类型 | 标题 | file:line | 信心 |
|---|---|---|---|---|---|
| R896-EV-01 | P1 | BUG | 扩展危害 gate：任一 hazard 字段 false 即 suppressed，其余 hazard 字段未观察也被判「无危害」 | `src/extended_hazard_policy.py:813-815（missing_fields 构造 :737-740）` | 确认 |
| R896-EV-02 | P2 | BUG | 扩展危害 gate：候选里的 null 占位会压掉 context 已给的事实（setdefault 把 None 当已给） | `src/extended_hazard_policy.py:843-850` | 确认 |
| R896-EV-03 | P2 | DESIGN | save_policy 直接 write_text 覆盖可编辑 policy 文件：崩溃/磁盘满/并发保存会留下截断的 JSON | `src/extended_hazard_policy.py:539-545` | 确认 |
| R896-EV-04 | P1 | BUG | facts_v2_guard：没有任何 flags/label/evidence 的裸对象也判 ok、needs_human=false；gateway 把它当「强候选」送 rule_reentry | `src/facts_v2_guard.py:133-151,280-282；src/fact_candidate_gateway.py:142-184` | 确认 |
| R896-EV-05 | P2 | BUG | facts_v2_guard：confidence 用裸 float() 转换，NaN/Inf/越界值原样进入 normalized inventory，guard 仍 status=ok/accepted | `src/facts_v2_guard.py:53-63,133-139,280-282` | 确认 |
| R896-EV-06 | P2 | BUG | fact_candidate_gateway：主 guard 的 class_checks cell 不是 Mapping 时 _stub 抛 AttributeError，违背 fail-closed 且直接崩调用方 | `src/fact_candidate_gateway.py:265-275（:268-270 _stub 对 cell 无 isinstance 保护）` | 确认 |
| R896-EV-07 | P2 | BUG | fact_candidate_gateway：未知或大小写不一致的 primary risk_type 会跳过语义依据/类别一致性检查，直接 rule_reentry_required | `src/fact_candidate_gateway.py:315-317,368-390（_semantic_basis_reasons :142-184 无 rt 白名单；:147-149 objs 为空直接 return []）` | 确认 |
| R896-EV-08 | P2 | BUG | fact_candidate_gateway._triage：human_triage 异常降级 fallback 完全忽略 max_items，队列可无上限膨胀 | `src/fact_candidate_gateway.py:244-262` | 确认 |
| R896-EV-09 | P1 | MISSING | facts_v2_rule_adapter 只会映射 items+reagent_checks：ppe_missing/flammable_near_heat/packaging_damage/container_bulging 用真 evaluate_risk 永远 no_rule_candidate | `src/facts_v2_rule_adapter.py:158-197（只构造 items 行 :158-167 与 reagent_checks 行 :181-191）` | 确认 |
| R896-EV-10 | P2 | BUG | facts_v2_rule_adapter 无视 guard 的 conclusion_field_leak / needs_human_review：仍构建 patch 并调用 rule evaluator（与 gateway 的 D_BLOCKED 隔离不一致） | `src/facts_v2_rule_adapter.py:235-246（仅看 audit outcome 是否在 _EXCLUDED_OUTCOMES；:68-73）` | 确认 |
| R896-EV-11 | P2 | BUG | active_evidence 的 token 预算重复计 prompt：charge_call(prompt_tokens) 之后又把 usage.total_tokens（已含 prompt）整笔加进来 | `src/active_evidence.py:141-145,203-209` | 确认 |
| R896-EV-12 | P2 | DESIGN | active_evidence._call_with_timeout 超时后线程继续跑：daemon 线程不取消、晚到的 LLM 请求继续执行并随重试累积 | `src/active_evidence.py:132-140` | 确认 |
| R896-EV-13 | P2 | MISSING | active_evidence 的「每样本硬预算」只活在单次 run_active_evidence 内：同 sample 再调一次即重置，budget_key 只是标签 | `src/active_evidence.py:89-91,179-182` | 确认 |
| R896-EV-14 | P2 | DESIGN | gateway 的语义依据门把「必要条件」当「充分条件」：ppe 只要 category=person，food 只要 category=food_drink，包装/鼓胀只要 category=container | `src/fact_candidate_gateway.py:157-184` | 确认 |
| R896-EV-15 | P2 | DESIGN | active_evidence.apply_rule_reentry 不校验 rule_id/risk_type/只升不降：任意 rule_authoritative=True 的 evaluator 都能把 finding 降级为 rejected/uncertain 或跨规则写回 | `src/active_evidence.py:166-178` | 确认 |

## 2. 详情

### R896-EV-01 [P1][BUG] 扩展危害 gate：任一 hazard 字段 false 即 suppressed，其余 hazard 字段未观察也被判「无危害」

- **位置**：`src/extended_hazard_policy.py:813-815（missing_fields 构造 :737-740）`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

第 813-815 行注释写的是「at least one hazard field explicitly false and none true -> observed no hazard」，代码就是 if hazard_false: return suppressed(...)，没有检查其余 hazard_fields 是否都已观察。报告 reports/fusion/extended_hazard_policy_r761.md:49 写「危害字段显式全为 false（已观察且无危害）→ suppressed」，而同文件 :62 又写「至少一个…显式 false → suppressed」，口径互相矛盾；test_extended_hazard_policy.py:298 只测了 all-false，没有 partial-false。

复现输出：evaluate_candidate(policy, {'risk_type':'power_strip_or_plug','visible_power_strip':True,'overloaded':False}) → decision=suppressed, reasons=['explicit_no_hazard_observed:overloaded'], missing_fields=['unsafe_condition','damaged','daisy_chained','overheating_or_burning_smell','properly_used','intact']。

**触发条件**：候选只给 presence=True 和任意一个 hazard 字段 False（其余 hazard/normal 字段为 null/缺省）。例如只回答「没有过载」，未看破损、串接、过热、不安全状况。

**影响**：未见到的 4 个 hazard 字段（damaged/daisy_chained/overheating_or_burning_smell/unsafe_condition）被一并当作无危害，counts_as_risk=False、decision=suppressed；符合该文件自己写的「缺证据 → human_review」。影子门会把漏观察报成已排除，属安全方向的假阴性。因模块暂未接入生产 pipeline，定 P1 而非 P0。

**修法**：仅当 params['hazard_fields'] 的每个字段都已观察且为 False（并且 normal_hits 为空）时才走 suppressed；只要还有一个 hazard 字段为 None 就回 human_review 并把未观察字段列进 missing_fields。若产品口径确实是「任一明确否定即足够」，应改报告措辞并说明这是有意的宽松规则，不能同时保留两套说法。

**测试建议**：补参数化：每个 risk_type 的 partial-false（只一个 hazard=false、其余缺省）→ 必须 human_review；all-false → suppressed。再补「hazard=false + presence=True + normal 缺省」的对照。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro_r896.py：repro 1；输出 suppressed / missing_fields 6 项。

---

### R896-EV-02 [P2][BUG] 扩展危害 gate：候选里的 null 占位会压掉 context 已给的事实（setdefault 把 None 当已给）

- **位置**：`src/extended_hazard_policy.py:843-850`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

第 843-850 行先把 candidate 去掉 risk_type 后整体放进 merged，再对 context 用 merged.setdefault(k, copy.deepcopy(v))。_tri_bool（:691-702）把 null 当「未观察」，报告 :50 也写「缺省/null=未观察」，但 setdefault 认为 null 已经是已给值，context 的同一字段被丢弃。

复现：evaluate_candidate(policy, {'risk_type':'cable_management','trip_hazard':None,'visible_cable':None}, {'visible_cable':True,'trip_hazard':True}) → human_review / missing_or_ambiguous_evidence_fail_closed（missing_fields 含 trip_hazard、visible_cable 等）；同一 context 但候选不带这两个 null 键 → risk_candidate / hazard_evidence_observed:trip_hazard。

**触发条件**：候选 payload 带固定 schema 的全部键，未观察字段用 null 占位；同时 context 提供这些字段的真实观察。

**影响**：同一份 context 证据会因候选是否恰好带 null 占位而给出完全不同的结论（risk_candidate 变 human_review）；上游若按 complete dict 序列化候选，context 基本失效，扩展 gate 频繁 fail-closed 到人审。

**修法**：合并 context 时，候选的值为 None 也应视为未观察而让 context 补入（例如 if k not in merged or merged[k] is None: merged[k]=copy.deepcopy(v)），或者在放进 merged 前就丢弃值为 None 的键；同时补 null 占位的单测。

**测试建议**：同一 context 下，带 null 占位与不带键两种候选必须得到相同 decision/reasons；candidate 显式 True/False 仍优先（保留既有 :477-490 用例）。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro_r896.py 之外的一行复现：`python -c` 调 evaluate_candidate 两次（见 evidence）。

---

### R896-EV-03 [P2][DESIGN] save_policy 直接 write_text 覆盖可编辑 policy 文件：崩溃/磁盘满/并发保存会留下截断的 JSON

- **位置**：`src/extended_hazard_policy.py:539-545`
- **信心**：确认 ｜ **r883**：新发现（与 r883 P3-14 同型，但不是同一文件，不计 r883 仍存在）

**证据原文 / 复现**

第 539-545 行：validate_policy(policy) 后直接 target.write_text(json.dumps(...)+'\n', encoding='utf-8')，没有同目录 tmp + os.replace，也没有 fsync/文件锁；父目录 mkdir 后立即覆盖目标文件。

**触发条件**：保存过程中进程被终止、磁盘写满、或用户同时从 CLI/脚本保存同一路径（函数本身无锁）。

**影响**：原本可用的 extended_hazards_r761.json 被截断或写坏；之后 load_policy 抛 JSONDecodeError/PolicyValidationError（整个扩展 gate 不可用）。用户可调策略的旧版本没有自动备份，属可恢复数据损失（目前是 shadow policy，所以 P2）。

**修法**：写同目录唯一临时文件（pid/thread/uuid），flush+fsync 后 os.replace(tmp, target)；如有多进程保存则加文件锁；可选保存 .bak 并保留上一版。

**测试建议**：1) monkeypatch write 中途抛错 → 原文件仍可 load_policy；2) 两个线程/进程同时 save 后 JSON 完整；3) 文件在保存前后 hash 变化只在成功时发生。

**复现脚本**：静态审查（未实写仓库 policy）；与 r883 P3-14 的 pipeline._save_report 同型但文件不同。

---

### R896-EV-04 [P1][BUG] facts_v2_guard：没有任何 flags/label/evidence 的裸对象也判 ok、needs_human=false；gateway 把它当「强候选」送 rule_reentry

- **位置**：`src/facts_v2_guard.py:133-151,280-282；src/fact_candidate_gateway.py:142-184`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

facts_v2_guard.py:149 `evidence_missing = bool((flags or label) and not ev)`：对象既没有 flags 也没有 label 时（例如 category=person 的 ppe_missing 候选）不要求 evidence。:133-139 缺 conf 时默认 0.5，0.5 在 CONF_ANCHORS 中所以不算 confidence_offanchor。:280 只要无 violations 就 status='ok', accepted=True, needs_human_review=False。

复现输入：{'inv':[{'id':'p1','category':'person','region':'center'}],'cls':{'ppe_missing':'candidate_objects:p1'}} → guard status=ok, needs_human_review=False, violations={}, evidence_missing=False；gate_fact_candidates(guard, cfg={'enabled':True}) → candidates=[('ppe_missing','rule_reentry_required',[])]。

**触发条件**：VLM 只声明 inv 对象和 cls 候选绑定，不给 evidence/flags/label/conf（缺省被填 0.5）。任何以 category 判定语义依据的 risk_type（如 ppe_missing 的 person、food_drink、container）都会走通。

**影响**：guard 的证据门对裸对象完全无效：没有可见依据的候选被标为 guard 干净、不是 weak_evidence，gateway 给出最强档 rule_reentry_required（tier2），而不是 human_review；污染后续 rule_reentry/统计。它最终不会直接 confirmed，所以不是 P0。

**修法**：对 class_checks 绑定的任何 candidate object 都要求 evidence 非空；把 flags/label 缺失但 evidence 也缺失的对象记 evidence_missing/violation；conf 缺省不能静默当 0.5（应记 missing_confidence 违规或显式 demote）。gateway 的 _candidate_signals 也应把缺 evidence 加进 weak_reasons。

**测试建议**：裸 person/container/food_drink 对象 + candidate_objects 绑定 → guard 不得 needs_human=false；gateway 不得 rule_reentry_required；补空 evidence + 有 conf / 没 conf 两组。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro_r896.py：repro 2；输出 guard ok/needs_human False，gateway ('ppe_missing','rule_reentry_required',[])。

---

### R896-EV-05 [P2][BUG] facts_v2_guard：confidence 用裸 float() 转换，NaN/Inf/越界值原样进入 normalized inventory，guard 仍 status=ok/accepted

- **位置**：`src/facts_v2_guard.py:53-63,133-139,280-282`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

:53-55 _num 只用于 bbox；confidence 在 :133-139 用 try: conf=float(conf_raw) 后只做 `not any(abs(conf-a)<1e-6 for a in CONF_ANCHORS)` 计一个 confidence_offanchor，既不查 math.isfinite 也不查 0<=conf<=1，conf 原样写入 obj['confidence']，:280 仍 accepted=True/status=ok。

复现：`conf: NaN` 的 person 对象（ev 有值）→ guard status=ok, needs_human_review=True, violations={'region_offlist':1,'confidence_offanchor':1}, inventory[0]['confidence']=nan。

**触发条件**：VLM 输出 conf 为 NaN/Infinity（Python json 默认可解析）、负值或 >1 的数值；或 JSON 中的字符串（字符串会 fallback 0.5，不报错）。

**影响**：NaN/Inf 流入下游排序 max()/round()/confidence 比较，得到 nan 或让比较恒 False；用 allow_nan=False 序列化响应的调用方会崩。confidence_offanchor 只降 needs_human，不会清洗该值；若有人绕过 needs_human 直接看 inventory，则坏数被当有效置信度。属边界输入，非正常路径。

**修法**：float 后用 math.isfinite 且 0<=conf<=1 校验，不合法则计数并置为安全默认/剔除对象；非数值字符串也应记 violation 而不是静默 0.5；再补 NaN/Inf/负数/>1 的 guard 测试。

**测试建议**：参数化 conf ∈ {NaN, Infinity, -1, 2, '0.9', None, True}：断言不会原样进入 inventory，violations 记录，needs_human_review=True。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro_r896.py：repro 3；输出 inventory conf nan。

---

### R896-EV-06 [P2][BUG] fact_candidate_gateway：主 guard 的 class_checks cell 不是 Mapping 时 _stub 抛 AttributeError，违背 fail-closed 且直接崩调用方

- **位置**：`src/fact_candidate_gateway.py:265-275（:268-270 _stub 对 cell 无 isinstance 保护）`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

:268 `cell = guard.get('class_checks', {}).get(rt) if isinstance(guard.get('class_checks'), Mapping) else {}` 只保护了外层 Mapping，没保护 cell 本身；:269 `... for o in (cell or {}).get('valid_object_ids', [])`。gateway 其他位置（_candidate_signals/:125、_semantic_basis_reasons/:146）都有 `cell if isinstance(cell, Mapping) else {}`，_stub 漏了。

复现：g={status:'ok', risk_candidates:['reagent_management'], class_checks:{'reagent_management':'candidate_objects:o1'}, inventory:[{id:'o1',category:'container',label:'absent',evidence:'no label',confidence:0.9}], violations:{}, needs_human_review:True} → gate_fact_candidates(g, cfg={'enabled':True}) 在 :269 抛 AttributeError: 'str' object has no attribute 'get'。

**触发条件**：guard 结果来自保存的 JSON / 旧版本 / 手写回放，其 class_checks 的某个 cell 是字符串/列表/None（或 valid_object_ids 不是 list）；且该候选被判定为 human_review（如 needs_human_review=True）。

**影响**：公共函数 gate_fact_candidates 对 malformed 输入不是 abstain/human（其注释承诺 BUG-2/3 这类输入 fail-closed），而是 AttributeError 中断整批；调用方若没有 finally，会让整次回放/API 请求失败。正常 guard_facts_response 输出是 Mapping cell，所以是边界输入，P2。

**修法**：_stub 开头 cell = cell if isinstance(cell, Mapping) else {}；valid_object_ids 仅接受 list/tuple 并过滤 str(o) in by_id；_stub 内部用 try/except 或返回空 confs。最好在 gate_fact_candidates 入口用 _usable_second 类似的标准校验 primary class_checks，不合格直接 abstain。

**测试建议**：构造 cell 为 str/list/None、valid_object_ids 为 int/str 的 guard，cfg enabled=True，断言不抛异常且 decision ∈ {human_review, abstain}、confirmed=False。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro3_r896.py：输出 CRASH AttributeError ... line 269。

---

### R896-EV-07 [P2][BUG] fact_candidate_gateway：未知或大小写不一致的 primary risk_type 会跳过语义依据/类别一致性检查，直接 rule_reentry_required

- **位置**：`src/fact_candidate_gateway.py:315-317,368-390（_semantic_basis_reasons :142-184 无 rt 白名单；:147-149 objs 为空直接 return []）`
- **信心**：确认 ｜ **r883**：新发现（非 r883；a4_union_adversarial_review.md §5.2 已记录为残余）

**证据原文 / 复现**

_risk_candidates 只检查 list[str] 非空，不检查是否属于 guard 的已知 class_checks；若 risk_candidates=['mystery_risk']、class_checks={'mystery_risk':{'state':'candidate_objects','valid_object_ids':['o1']}}、inventory 有 o1、status=ok、needs_human_review=False、violations={}，_candidate_signals 无 weak、_semantic_basis_reasons 对未知 rt 走到末尾 return []、_category_consistency_reasons 也只处理 reagent，于是 reasons=[] → D_REENTRY。大小写不一致（'Reagent_Management'）同样因 dict.get 找不到而走空 cell。该残余已在 reports/fusion/a4_union_adversarial_review.md §5.2（:114）记录为未修（非 r883）。

**触发条件**：primary guard 结果含未知/大小写不一致 risk_type（保存回放、第二意见合并、上游自定义 risk_types），或 class_checks 的键与 risk_candidates 不完全一致。

**影响**：语义依据门/类别一致性门完全绕过：任何类别都能拿到最强档 rule_reentry_required，且 reasons 为空，审计看不出未匹配。正常 guard_facts_response 用同 list 生成 cls 与 rc，不会产生，但公共 gateway 接受任意 guard_result，故 P2。

**修法**：在 gate_fact_candidates 入口对 risk_candidates 做 strip+lower 规范化，并用已知 risk_type 白名单（或至少要求 rt 在 class_checks 且 cell 是 Mapping）；未知/大小写不匹配一律 human_review 并写明 candidate_basis_missing:unknown_risk_type。_a4_divergence 的 rt.lower() 同样要 strip。

**测试建议**：给 status=ok/nhr=false 的 guard 配 mystery_risk 或 Reagent_Management 候选，断言 decision 不为 rule_reentry_required 且有明确 reason。

**复现脚本**：静态路径 + a4_union_adversarial_review.md §5.2 已有同样复现说明；本次未重跑该手工 guard。

---

### R896-EV-08 [P2][BUG] fact_candidate_gateway._triage：human_triage 异常降级 fallback 完全忽略 max_items，队列可无上限膨胀

- **位置**：`src/fact_candidate_gateway.py:244-262`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

正常分支 :252-253 把 max_items 传给 build_triage_queue；except 分支 :259-262 直接 `queue = [{'rank': r, ...} for r, s in enumerate(stubs, start=1)]`，没有 stubs[:max_items]。

复现：sys.modules['human_triage']=None 后 _triage(25 个 stubs, {'a8_enabled':True,'max_items':3}) → source='degraded', len(queue)=25（期望 ≤3）。

**触发条件**：human_triage 导入失败（可选依赖缺失/路径问题）或其 build_triage_queue 抛异常（包括 max_items 非 int 导致的 int() 错误）时，cfg 指定了较小的 max_items。

**影响**：降级路径的队列长度违反 max_items=20 的上限，可能把整批大量候选塞进 A8 队列/内存；调用方以为上限生效。仅在异常分支，P2。

**修法**：except 中也用 limit = max(0, int(c.get('max_items',20))) 截取 stubs[:limit]，ranks 跟着截断；并在降级结果里写 truncated 数。

**测试建议**：monkeypatch build_triage_queue 抛异常，25 个 stubs + max_items=3 → len(queue)==3 且 truncated=22。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro4_r896.py：fallback queue len: 25 source: degraded。

---

### R896-EV-09 [P1][MISSING] facts_v2_rule_adapter 只会映射 items+reagent_checks：ppe_missing/flammable_near_heat/packaging_damage/container_bulging 用真 evaluate_risk 永远 no_rule_candidate

- **位置**：`src/facts_v2_rule_adapter.py:158-197（只构造 items 行 :158-167 与 reagent_checks 行 :181-191）`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件；facts_v2_rule_adapter.md:71 已承认 schema 不提供某些事实的「预期」）

**证据原文 / 复现**

build_facts_patch 对任意 risk_type 都只产 patch['items'] 和（reagent 的）patch['reagent_checks']。risk_rules 的规则需要：ppe_missing→ppe_checks/ppe_precheck；packaging_damage→package_checks；container_bulging→container_checks；flammable_near_heat→items 的 active/verified_identity/hazard_class/distance_cm/same_surface 等（adapter 一个都不写，flags heat/comb 在 :175-178 是 no-op）。

用真 evaluate_risk 复现（白名单 strong guard：label absent / liq / person / heat+comb / food / container）：ppe_missing→no_rule_candidate, flammable_near_heat→no_rule_candidate, packaging_damage→no_rule_candidate, container_bulging→no_rule_candidate；reagent_management、spill_or_obstruction、food_or_drink→rule_candidate_not_adoptable（uncertain）。全部 applied=False。

**触发条件**：任何非 reagent 的 risk_type 走 run_rule_reentry_shadow(..., allow_rule_upgrade=True) 且 evaluator=evaluate_risk（默认值）。

**影响**：该影子适配器名义上覆盖 guard 的 7 个 risk_type，实际只有 reagent 能走到规则候选且永远 uncertain（untrusted source）；4 类直接 no_rule_candidate。若用它的 applied/outcome 做评估，会把「adapter 根本没有映射字段」误读为「规则判无候选」。报告 facts_v2_rule_adapter.md:71 承认「B1e 紧凑 schema 不提供 identity/distance/zone，属预期」，但没有对调用方做 unsupported 标记，调用方无法区分。

**修法**：二选一：1) 在 build_facts_patch 开头对无法映射的 risk_type 返回显式 outcome='adapter_unsupported_risk_type' + 原因（不调用 evaluator）；2) 为 ppe/package/container 等补齐对应 checks 行与 flammable 必要的字段映射（同时守可信来源门）。至少把 outcome 语义与文档对齐。

**测试建议**：对 7 个 risk_type 各造一份 guard strong 候选，evaluator=evaluate_risk、allow_rule_upgrade=True，断言 outcome 是明确可解释的（不再把 4 类静默变成 no_rule_candidate）；非 reagent 的 patch 形状测试。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro2_r896.py：7 行 outcome/applied/patch_keys 输出。

---

### R896-EV-10 [P2][BUG] facts_v2_rule_adapter 无视 guard 的 conclusion_field_leak / needs_human_review：仍构建 patch 并调用 rule evaluator（与 gateway 的 D_BLOCKED 隔离不一致）

- **位置**：`src/facts_v2_rule_adapter.py:235-246（仅看 audit outcome 是否在 _EXCLUDED_OUTCOMES；:68-73）`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

run_rule_reentry_shadow 只判断 outcome not in _EXCLUDED_OUTCOMES（:239），而 build_facts_patch 的 guard 检查只有 :124-126 `guard_status != 'ok'`；guard 对顶层 verdict/findings 等泄漏只把 needs_human_review 置 True + violations['conclusion_field_leak']（facts_v2_guard.py:239-241,278-282），status 仍是 'ok'。

复现：raw={verdict:'confirmed', inv:[{id:'o1',region:'center',category:'container',label:'absent',ev:'容器没有标签标贴',conf:0.9}], cls:{reagent_management:'candidate_objects:o1'}} → guard status=ok, needs_human_review=True, violations={'conclusion_field_leak':1}；build_facts_patch → outcome='patch_built', patch_keys=['items','reagent_checks']；run_rule_reentry_shadow(... allow_rule_upgrade=True) 仍执行（outcome no_rule_candidate，applied False，只因为该来源 untrusted）。

**触发条件**：VLM 返回 status/findings/verdict/severity 等结论字段（guard 标记 conclusion_field_leak）或任何 needs_human_review=True 的违规但仍是 ok 的 guard 结果，同时存在一个证据自洽的绑定对象。

**影响**：gateway 对 conclusion_field_leak 是 D_BLOCKED（fact_candidate_gateway.py:385-386）；adapter 却照常把这类输出的对象事实送进规则引擎。即使当前 second_opinion 来源让规则至多 uncertain，若以后接入可信来源/自定义 evaluator，泄漏结论的模型输出仍可被权威升级。与整体 fail-closed 纪律不一致。

**修法**：在 run_rule_reentry_shadow（或 build_facts_patch）入口：if guard_result.get('violations',{}).get('conclusion_field_leak',0): outcome='guard_rejected' 
并考虑 needs_human_review=True 时也不升级（或至少把 outcome 标为 blocked 且不调用 evaluator）。补与 gateway 的 D_BLOCKED 对齐测试。

**测试建议**：上述 raw 断言 outcome 为 guard_rejected/blocked 且 evaluator 调用次数 0；正常无 leak guard 仍照旧。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro4_r896.py：guard needs_human True/conclusion_field_leak 1，patch_built。

---

### R896-EV-11 [P2][BUG] active_evidence 的 token 预算重复计 prompt：charge_call(prompt_tokens) 之后又把 usage.total_tokens（已含 prompt）整笔加进来

- **位置**：`src/active_evidence.py:141-145,203-209`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

_usage_tokens :141-145 优先取 usage.total_tokens（OpenAI 标准 total_tokens=prompt_tokens+completion_tokens，a2_active_evidence_dev_pilot.py:156-159 把 data.get('usage') 原样塞进模型返回）；run 在 :203 `budget.charge_call(prompt_tokens)` 已加 _estimate_tokens(req)，随后 :208 `budget.charge_tokens(resp_tokens)` 又加 total_tokens。

复现：mock llm 返回 {'facts':{'x':1},'usage':{'prompt_tokens':50,'completion_tokens':10,'total_tokens':60}}，prompt_est=_estimate_tokens(req)=147 → budget.tokens=207（147+60），实际 usage total 仅 60。

**触发条件**：外部 llm 返回带 usage.total_tokens 的结果（真实 API 适配器与 pilot 都会）；max_tokens 较紧或 prompt 估得偏大时。

**影响**：tokens 被高估（prompt 估算 + 整笔 total），可能提前 token_budget_exceeded 并 stop，浪费预算/漏掉后续请求；预算统计与真实账单不一致。不会导致超支（方向是多扣），但会误杀。

**修法**：若 usage 有 total：只把 total（或 prompt_tokens+completion_tokens）作为本次真实用量，替换之前预记的 prompt 估算，或先按 prompt 估记、拿到真实 usage 后把 tokens 校正为 total；不要两者相加。若只有 usage.tokens 无 prompt/completion，也需说明其是否含 prompt。

**测试建议**：mock usage 含 prompt_tokens/completion_tokens/total_tokens：断言 budget.tokens == 已消耗真实 total 的累计，不是 prompt_est+total；给紧 max_tokens 场景确认不会提前 stop。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro4_r896.py：budget.tokens: 207，prompt_est:147。

---

### R896-EV-12 [P2][DESIGN] active_evidence._call_with_timeout 超时后线程继续跑：daemon 线程不取消、晚到的 LLM 请求继续执行并随重试累积

- **位置**：`src/active_evidence.py:132-140`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

:137 `thread = threading.Thread(target=runner, daemon=True,...); thread.start(); thread.join(timeout_s)`；:138 `if thread.is_alive(): raise TimeoutError(...)`。超时只抛异常，没有取消机制、不等待/清理线程，也不阻止迟到的 fn() 返回。runner 用 box 存结果，返回后无人读但线程仍在。

复现：llm 用 threading.Event 阻塞 3 秒，timeout_s=0.1、max_retries_per_request=0 跑 run_active_evidence → result.reason_code='timeout'，threading.active_count() 从 1 变 2（超时后该线程仍 alive）。

**触发条件**：LLM 调用超时（网络挂起/慢响应）；max_retries_per_request>0 或同一进程处理多批样本时，每个超时留下一个 daemon 线程。

**影响**：长时间/批量影子回放时线程数与挂起的 HTTP 请求不断累积（结合 max_calls 每批次数不多，但跨样本无上限）；进程退出时 daemon 线程被强杀，迟到结果被丢。不是结果正确性问题，但可能拖慢/泄漏连接。

**修法**：复用有界 ThreadPoolExecutor 并保留 future；超时记 abandoned（不能强制取消就在批次结束前 shutdown(wait=False, cancel_futures=True) 并限制并发）；或者给执行器加可取消的 HTTP 超时（把 timeout 传给底层客户端）。至少不要去每请求新建线程。

**测试建议**：用阻塞的 fake llm + timeout 跑 20 次，断言 active thread 不随次数线性增长，批次结束后最终可回收（或记录 in-flight 上限）。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro4_r896.py：threads before/after 1 → 2，status timeout。

---

### R896-EV-13 [P2][MISSING] active_evidence 的「每样本硬预算」只活在单次 run_active_evidence 内：同 sample 再调一次即重置，budget_key 只是标签

- **位置**：`src/active_evidence.py:89-91,179-182`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

_budget_key(findings,cfg) 只生成 'active_evidence:<sample>' 字符串写入 plan/audit；run_active_evidence 每次调用都在 :182 新建 `budget = EvidenceBudget.from_cfg(cfg)`，函数没有 budget 入参、没有按 budget_key 的全局存储/缓存。

**触发条件**：同一个 sample 分多次调用（例如每条 finding 调一次 run_active_evidence、外层重试、或分块处理同一图片）；每次 requests/calls/tokens 都从 0 开始。

**影响**：文档（:2, :110）写「每样本 max_requests、max_calls、max_tokens…硬预算」，但实际仅单次调用内有效；同一图片被多次处理时总请求/费用可超过声称预算，budget_key 看起来像跨调用键却没有消费方。

**修法**：让 run_active_evidence 接受可选共享 budget 对象（或按 budget_key 的进程内 registry/文件账本），同 sample 复用计数；或把文档改为「每次调用预算」并把 budget_key 说明为审计标签。

**测试建议**：同一 sample_id 连续两次调用，cfg max_calls=1 → 第二次必须 0 次 llm 调用（跳过原因 max_calls）；现在会是 1+1。

**复现脚本**：静态审查 + :182 每次 new；a2 pilot 目前每例只调一次，所以尚未影响现有回放。

---

### R896-EV-14 [P2][DESIGN] gateway 的语义依据门把「必要条件」当「充分条件」：ppe 只要 category=person，food 只要 category=food_drink，包装/鼓胀只要 category=container

- **位置**：`src/fact_candidate_gateway.py:157-184`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件；报告 fact_candidate_gateway_shadow.md:85/95 说明了这条宽松启发式）

**证据原文 / 复现**

:172-175 `elif rt == 'ppe_missing': ok = any(o.get('category') == 'person' or any(w in ev_of(o) for w in ('护目镜','手套','实验服','口罩','未戴','未穿')) for o in objs)`；:176-179 food 只要 category==food_drink 或证据词；:180-183 packaging/container_bulging 只要 category==container 或损伤词。

复现形态：guard 干净（needs_human_review=False、无 violations）的 ppe_missing 候选，inv=[{id:p1,region:center,category:person,ev:'一名穿实验服的人员正站立',conf:0.9}]，cls={ppe_missing:'candidate_objects:p1'} → _candidate_signals 空、_semantic_basis_reasons 返回 [] → decision='rule_reentry_required'（tier2），尽管证据中没有缺护目镜/手套/实验服。

**触发条件**：VLM 给出被门接受的 risk_candidate，但绑定对象只命中 category，evidence 并不含该风险类型的违规事实（如只说有人员、有容器、有疑似饮食对象）。

**影响**：语义依据门对 ppe/food/packaging/container_bulging 几乎只等于『类别存在』，不能检出「对象存在但无风险」的情形；候选获得最高档 rule_reentry 而非 human_review。目前下游规则会再挡（尤其适配器对 4 类根本不产候选），所以是影子分流质量问题。

**修法**：把 category 仅用作必要条件；对每个 rt 要求 evidence 中出现对应的风险谓词（未戴/缺失/破损/鼓胀/处于实验区…）或结构化 flags；没有可判定谓词就返回 candidate_basis_missing:* 让候选进 human_review。

**测试建议**：对每个 rt 补反例：仅类别/仅『存在』证据，但无违规谓词 → 不得 rule_reentry_required；再补一句含违规词的正例 → reentry。

**复现脚本**：D:\XHHinfo\tmp\audit_evidence_repro_r896.py repro 2 已展示空 evidence 的 person 走通；有无关 evidence 的情况同一路径（静态确认）。

---

### R896-EV-15 [P2][DESIGN] active_evidence.apply_rule_reentry 不校验 rule_id/risk_type/只升不降：任意 rule_authoritative=True 的 evaluator 都能把 finding 降级为 rejected/uncertain 或跨规则写回

- **位置**：`src/active_evidence.py:166-178`
- **信心**：确认 ｜ **r883**：新发现（r883 未覆盖本文件）

**证据原文 / 复现**

:169 只检查 evaluation.get('rule_authoritative') is True；:170-175 从 result（或 evaluation 本身）读 status/severity/confidence，只验证 status ∈ {confirmed,warning,uncertain,rejected}、confidence 有限且 clamp 到 [0,1]；直接 new.update(status=..., severity=..., confidence=..., rule_authoritative=True)，不比较原 finding 强度、不查 rule_id/risk_type 是否与 finding 一致。

状态码与只升不降门只在 active_evidence_rule_evaluator._run_and_adopt（:786-801）和 second_opinion_facts_bridge（:220-227）里实现。

**触发条件**：传入自定义 evaluator（run_active_evidence 的 API 允许），返回 {'rule_authoritative':True,'result':{'status':'rejected','severity':'uncertain','confidence':0.0,'rule_id':'RR-其它'}}；或任意 buggy evaluator 漏了只升不降。

**影响**：原本 confirmed 的 finding 可被这个写回口降为 rejected/uncertain（confidence 也可由 0.99 clamp 到 1.0 反而升高），rule_id 可被换成别的规则。『规则为唯一判定者 + 只升不降』成了只靠 evaluator 自觉的约定，写回层不做防线。官方 evaluator 目前会挡住，因此是 defense-in-depth/design 问题。

**修法**：apply_rule_reentry 也做最小强度门（status/severity/confidence 不得弱于 finding，至少一项严格强），校验 result.rule_id 原 finding.rule_id（若 finding 有）和 risk_type 一致，status 仅允许 confirmed/warning；拒绝时返回原副本并在 audit 留 reason。

**测试建议**：构造会返回 rejected/低置信/换 rule_id 的 evaluator 或直接调 apply_rule_reentry，断言 finding 不被改，或抛出/回退；正常升级仍成功。

**复现脚本**：静态审查 :166-178（无需运行）。

---

## 3. 已读行号范围（100% 逐行）

| 文件 | 行数 | 已读区间 | sha256 | mtime |
|---|---:|---|---|---|
| `src/extended_hazard_policy.py` | 961 | 1–961 | `F2D4F01FB5777DA2…` | 2026-12-20T03:11:40 |
| `src/active_evidence_rule_evaluator.py` | 1104 | 1–1104 | `9D0D925A39AFA907…` | 2026-12-19T13:34:49 |
| `src/active_evidence.py` | 236 | 1–236 | `3FDB544E7F9C0468…` | 2026-12-19T03:28:19 |
| `src/facts_v2_guard.py` | 286 | 1–286 | `F5BBB7E0B3535072…` | 2026-12-19T05:34:06 |
| `src/facts_v2_rule_adapter.py` | 283 | 1–283 | `2B0B1EBA8894B560…` | 2026-12-19T05:21:51 |
| `src/fact_candidate_gateway.py` | 558 | 1–558 | `399943063F5A09FC…` | 2026-12-19T13:31:32 |
| **合计** | **3428** | | | |

逐行顺序：`extended_hazard_policy.py` 1→961；`active_evidence_rule_evaluator.py` 1→1104；`active_evidence.py` 1→236；`facts_v2_guard.py` 1→286；`facts_v2_rule_adapter.py` 1→283；`fact_candidate_gateway.py` 1→558。完整 64 位 sha256 见 JSON `snapshot.files`。

## 4. 跨文件核对（不是逐行全读）

- tests/test_extended_hazard_policy.py：读 260-329、460-519（all-false 期望、context 优先级测试）；确认无 partial-false 测试。
- tests/test_active_evidence.py：读 185-214（token budget 用例）及 1-257 的调用形态；tests/test_active_evidence_rule_evaluator.py：读 600-779、839。
- tests/test_facts_v2_rule_adapter.py：1-186 全读（确认只覆盖 reagent + stub evaluator）。
- tests/test_fact_candidate_gateway.py：抽查；tests/test_a4_union_review.py：抽查 55-80、440-480、1160-1170 及 1300 后若干。
- src/risk_rules.py：296-310（_source/信任门）、535-569、1000-1069（_make_finding）、1427-1465（food 规则）、1693-1847（label 规则）；只读与结论有关的段落，未逐行。
- src/claim_disagreement.py：150-199（from_facts_v2 槽位 status 名称，确认 gateway 的 differ/only_a 等字符串匹配一致）。
- src/second_opinion_facts_bridge.py：1-259 全读（apply_rule_reentry 的 patch 合并/只升不降逻辑）。
- config/extended_hazards_r761.json：用 load_policy 读并打印 7 类 enabled/fields 摘要。
- scripts/a2_active_evidence_dev_pilot.py：150-165（usage 原样回传），确认 prompt 重复计费路径。
- reports/fusion/extended_hazard_policy_r761.md、facts_v2_rule_adapter.md、a4_union_adversarial_review.md、fact_candidate_gateway_shadow.md：相关段。
- grep 全仓调用点：这 6 个模块只有 tests/scripts 引用，app/server.py、src/pipeline.py 未 import（按设计 shadow/off）。

## 5. 未覆盖 / 限制

- 没有联网调模型、没有真实图片/API 回放、没有重跑准确率/召回率（用户 21:57 已改向）。
- 没有逐行读 src/risk_rules.py 等跨文件依赖，只读了验证/证伪本次结论所需的段落。
- 没有跑全仓 pytest；只跑了 6 个相关测试文件。
- 行号/哈希/行数均为 2026-12-21 22:3x 的快照；期间其他 agent 在改 server.py/agents.py 等非本范围文件，本范围 6 个文件哈希未变。
- 这些模块按设计是 shadow/off：全仓 grep 未见 app/server.py、src/pipeline.py import 它们，只有 tests 与 scripts 调用。因此本次不把「未接生产」再单列为 MISSING（报告 :1-10 和 config `wired_into_default_pipeline=false` 都声明了这一点）；但也意味着以上问题的实际影响目前限于影子回放/评估。

## 6. 最快该修的 4 条

1. **EV-01（P1）**：partial-false 不能再 suppressed——只有全部 hazard 都观察为 false 才能判「无危害」，否则 human_review。
2. **EV-04（P1）**：裸对象（无 evidence/flags/label、conf 缺省 0.5）要算 weak evidence；否则 guard/gateway 把「什么都没看到」当强候选。
3. **EV-09（P1）**：adapter 对 ppe/flammable/package/container 四类没有任何可映射事实，静默 no_rule_candidate；要么补映射，要么显式 adapter_unsupported_risk_type。
4. **EV-02/EV-06/EV-11**：null 占位压掉 context、malformed guard 崩 gateway、token 预算重复计 prompt——都是小改可补回归的边界 bug。

## 7. 附：复现脚本与验证

```
.venv\Scripts\python.exe -m pytest tests\test_extended_hazard_policy.py tests\test_active_evidence.py tests\test_active_evidence_rule_evaluator.py tests\test_facts_v2_guard.py tests\test_facts_v2_rule_adapter.py tests\test_fact_candidate_gateway.py -q --tb=short
# 224 passed in 0.79s
```

- `D:\XHHinfo\tmp\audit_evidence_repro_r896.py（EV-01/04/05）`
- `D:\XHHinfo\tmp\audit_evidence_repro2_r896.py（EV-09）`
- `D:\XHHinfo\tmp\audit_evidence_repro3_r896.py（EV-06）`
- `D:\XHHinfo\tmp\audit_evidence_repro4_r896.py（EV-08/10/11/12）`

>`facts_v2_rule_adapter` 的 4 类 no_rule_candidate 复现明细（EV-09）：reagent_management→rule_candidate_not_adoptable(uncertain)；spill_or_obstruction→rule_candidate_not_adoptable(uncertain)；ppe_missing/flammable_near_heat/packaging_damage/container_bulging→no_rule_candidate；food_or_drink→rule_candidate_not_adoptable(uncertain)。全部 applied=False。
