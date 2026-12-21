# r896 代码审查：src\agents.py / src\risk_policy_gate.py

- 日期：2026-12-21（Asia/Shanghai）
- 审查员：audit-agents（独立代码审查）
- 范围：`src/agents.py` **L1–2239 全量逐行**；`src/risk_policy_gate.py` **L1–351 全量逐行**；合计 2590 行。跨文件只读核对调用方、规则和测试。
- 方法：`read` 按行号顺序分段通读（每次 260–300 行），不以 grep 代替通读；可疑点用 `D:\XHHinfo\tmp\audit_agents_repro*.py` 做只读最小复现。未改 app/src/ui/tests，未联网调模型，未打印 .env/key，未 commit，未删数据。
- 基线测试：`.venv\Scripts\python.exe -m pytest tests\test_risk_policy_gate.py tests\test_risk_policy_profile.py -q` → **130 passed**；`tests\test_risk_rules_integration.py tests\test_safety_agent.py -q` → **88 passed**。均通过，说明下列问题都落在现有测试盲区。
- 结论：**11 条；P0=1，P1=5，P2=5**（BUG 8 / DESIGN 2 / MISSING 1）。最重：crop 工具复检把已确认发现清空；复核把规则已驳回项又标成“冲突+人审”；`reagent_rechecked` 被提前置真，令标签不可见仍可确认。
- r883 对照：r883 的 P0-1 指向 `agents.py:1230-1234` 的感知失败静默，当前已由 r884 的 `mainpath_wiring_r884.wire_analysis`（`app/server.py:3752` 调用）接住 `analysis_errors`，**不重复报**；r883 的 CODE/SECURITY 报告没有针对 `risk_policy_gate.py` 的条目，也没有本报告其它条目的同项。**本批「r883 仍存在」= 0。以下均为新发现。**
- 跨报告重叠提示：本报告 A-05 / A-06 与 audit-rules 的 POLICY-01 / POLICY-02 指向同一问题（26/41 个可调参数无消费者；枚举 `risk` 被 gate 当 `suppressed`）。请 lead 汇总按唯一问题去重；本报告保留本模块视角的复现与修法，不另行计数。

## 总表

| ID | 级别 | 类型 | 标题 | 位置 | 信心 | 备注 |
|---|---|---|---|---|---|---|
| A-01 | P0 | BUG | combined_precheck 的 crop 工具复检直接重建 facts，已确认风险可被静默清空 | `src/agents.py:1066-1080` | 确认 | 有复现；核心结论错误 |
| A-02 | P1 | BUG | 规则已 rejected 的项被复核 Agent 当成“新的驳回冲突”，默认路径也会写 needs_human_review | `src/agents.py:1879-1887, 1948-1950` | 确认 | 默认 review.use_llm=false 即触发 |
| A-03 | P1 | BUG | 任意 truthy 补漏结果都会把 `reagent_rechecked` 置真，标签区域不可见也能 confirmed | `src/agents.py:1044-1048, 1092-1096, 478` | 确认 | 规则层 `risk_rules.py:1758,1799-1801` 被绕过 |
| A-04 | P1 | BUG | 复核/分析的 LLM severity 无白名单：任意字符串落地，非字符串可抛 TypeError 崩溃 | `src/agents.py:1899-1901, 1762-1763, 1532-1555` | 确认 | high→critical 已复现 |
| A-05 | P1 | DESIGN | 政策“全部可调”名不副实：41 个 params 中 26 个判定参数 gate 根本没读 | `src/risk_policy_gate.py:85-268`；`src/risk_policy_profile.py:257-313` | 确认 | 调参后决策不变 |
| A-06 | P1 | BUG | 政策把 `risk` 当合法值，gate 却把除 `human_review` 外的所有值映射成 suppressed | `src/risk_policy_gate.py:128-130, 203-205, 219-222` | 确认 | 设 `old_stain_policy=risk` 得到 suppressed |
| A-07 | P2 | BUG | 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence | `src/agents.py:1450, 1461-1465`；`src/tools.py:92` | 确认 | 同类第二条复用第一条规则 |
| A-08 | P2 | BUG | 障碍物不确定占位只写进 facts 不写进 result，后续任意补漏合并即丢失 | `src/agents.py:897-925, 981-982, 1044-1050` | 确认 | 有复现 |
| A-09 | P2 | DESIGN | legacy 的 PPE 预检查被包在 tools 开关里：关工具就连 `ppe_check` 一起静默跳过 | `src/agents.py:1206-1227` | 确认 | 配置 `perception.ppe_check=true` 也无效 |
| A-10 | P2 | MISSING | `risk_policy_gate --show-policy-hash` 只声明未实现，单独使用还报缺 `--candidate-json` | `src/risk_policy_gate.py:332-347` | 确认 | CLI 小缺陷 |
| A-11 | P2 | BUG | 主动关闭 analysis LLM 被 legacy 报告成“模型调用失败”，制造假故障审计 | `src/agents.py:1524-1526, 1676-1680` | 确认 | use_risk_rules=false 时触发 |

## 详情

### A-01 · P0 · BUG · combined_precheck 的 crop 工具复检直接重建 facts，已确认风险可被静默清空

- **位置**：`src/agents.py:1066-1080`（核心 1075-1078；前面各分支都走 `_merge_precheck_results`，唯独这里没有）。
- **证据原文**：
  ```python
  followed = self._inspect_once(image_path, scenario, images, observations)
  if followed:
      facts = self._facts_from_result(followed, image_path, scenario)
      rule_findings = evaluate_risk(facts)
  ```
  同一函数的其它补检查（障碍物 974-975、易燃 1004-1005、PPE 裁剪 1016-1018、补漏 1046-1049）都是先 `result = self._merge_precheck_results(result, x)` 再取 facts。
- **触发条件**：`agents.perception.combined_precheck=true`（默认 configs/strategy_current.json:42）且不是 high_confidence（例如某条 confirmed 的置信度 0.80 < 阈值 0.85）→ 首轮 VLM 的 `tool_requests` 含 `crop_region` → `ToolRegistry.execute_all` 产出了新图 → 第二轮 VLM 返回一个不含此前结构化字段的 JSON。真实模型第二轮只看到原提示和“已裁剪区域”观察，**看不到第一轮 facts**，很容易少写/漏写。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro.py`（FakeLLM + RegistryStub，无网络）。首轮 `ppe_precheck` 给出 goggles=false、confidence=0.80 的人；补查前 `evaluate_risk` 结果为 `[("ppe_missing","confirmed",0.8,"RR-PPE-MISSING-001")]`；crop 成功并执行第二轮后输出 `facts["ppe_checks"]` 长度 **0**、`rule_findings` 为 **[]**、`trace.tool_calls=1`、没有任何冲突提示。也就是说，一条已经 confirmed 的 PPE 风险被静默抹掉了。
- **影响**：工具调用的目的是“补证据”，结果却把之前所有结构化事实（items/relations/ppe_checks/reagent_checks/obstructions）覆盖重来；已确认的风险和人工复核线索可能消失，报告/事件库据此得出“无明显风险”的错误结论。这是本批唯一 P0。
- **修法**：crop 复检后也走 `result = self._merge_precheck_results(result, followed)`（并处理旧 `tool_requests` 的去留），再 `facts = self._facts_from_result(result, ...)`；或让 `_inspect_once` 把当前 facts 的紧凑摘要一起送回提示，并对新结果做“不可删除已确认事实/只允许补充与解释冲突”的合并。至少要在冲突列表记录“crop 复检替换事实”以免静默。
- **测试建议**：仿照 `tests/test_risk_rules_integration.py:135`，但让第二轮只返回最小 JSON；断言首轮 confirmed 的 `ppe_missing`（或其它的 outflow/rule finding）仍在、facts 里原 relations 仍在、`trace.conflicts` 说明发生了合并；再测 crop 后新增事实与旧事实同时存在。
- **信心**：确认（只读最小复现有明确前后对照）。
- **r883**：新发现。

### A-02 · P1 · BUG · 规则已 rejected 的项被复核 Agent 当成“新的驳回冲突”，默认路径也会写 needs_human_review

- **位置**：`src/agents.py:1879-1887`（`v == "rejected"` 分支）与 `src/agents.py:1948-1950`（`_fallback_verdict`）。
- **证据原文**：
  ```python
  if _is_rule_derived(item) and item.status in ("uncertain", "rejected"):
      return {"verdict": item.status, "reason": "确定性规则状态不允许升级"}
  ```
  ```python
  if v == "rejected":
      item.status = "rejected"
      ...
      item.needs_human_review = True
      disagreements += 1
      conflicts.append(f"[冲突] {item.risk_type}：{item.disagreement} → 仲裁：采纳复核意见，标记为误报并交人工确认")
  ```
- **触发条件**：**默认** `agents.review.use_llm=false`（configs/strategy_current.json:51）→ `verdicts={}` → 每个规则候选走 `_fallback_verdict`；凡规则引擎已经给出 `status="rejected"` 的项（如非实验区的食品、非化学操作只缺手套等 `risk_rules` 正常排除项），复核返回同一个 "rejected"。`v` 与原 status 相同，但代码仍按“新的驳回意见”处理并计入分歧。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro5.py`。输入规则派生 `status="rejected"` 的 finding，strategy 的 `review.use_llm=False`、`enabled=True`；输出 `status=rejected` 但 `needs_human_review=True`，`disagreement="风险分析 Agent 判定为 uncertain，证据复核 Agent 认为属误报..."`，trace.conflicts 出现 `[冲突] ... → 仲裁：采纳复核意见，标记为误报并交人工确认`。
- **影响**：默认配置下就会给所有规则已排除项打上 `needs_human_review=True` 并生成假的“Agent 冲突”文案。下游 `human_triage`/`human_review_loop`/`mainpath_wiring_r884` 都会读取该 flag（`human_review_loop.py:180`、`human_triage.py:93`、`mainpath_wiring_r884.py:237-238`），导致本来“正常/已排除”的样本进入人审或加权队列、报告冲突数虚高，属明显误报审计。
- **修法**：如果 `v == "rejected"` 且 `_is_rule_derived(item)` 且复核前 `item.status == "rejected"`，这是同意而不是新驳回：只记录 `review_verdict`/仲裁审阅意见，不改 `disagreement`、不置 `needs_human_review`、不 `disagreements += 1`、不 append `[冲突]`。更清晰的做法是 `_fallback_verdict` 对规则 rejected 返回 `{"verdict": "agree_rejected"}`（或在 run 里专门处理）。保留真正规则把 uncertain 驳回时的人审标记。
- **测试建议**：规则派生 rejected finding + 默认/关闭 LLM 的复核，断言其 `needs_human_review is False`、`disagreement == ""`、trace 中没有“[冲突]”；同一测试再断言“analysis 判 high、review 判 uncertain”仍会置真，防回退。
- **信心**：确认（默认配置复现）。
- **r883**：新发现。

### A-03 · P1 · BUG · 任意 truthy 补漏结果都会把 `reagent_rechecked` 置真，标签区域不可见也能 confirmed

- **位置**：`src/agents.py:1044-1048`（主路径）与 `1092-1096`（异常恢复路径）、`478`（读取）；下游 `src/risk_rules.py:1758,1799-1801`。另一个来源：初始 VLM JSON 的 `reagent_rechecked: true` 也会被 478 直接采信。
- **证据原文**：
  ```python
  followup = self._inspect_missing(image_path, scenario, facts, missing_tasks)
  if followup:
      result = self._merge_precheck_results(result, followup)
      if "reagent" in missing_tasks:
          result["reagent_rechecked"] = True
  ```
  ```python
  "reagent_rechecked": result.get("reagent_rechecked") is True,
  ```
  规则层：
  ```python
  elif not label_region_visible and facts.get("reagent_rechecked") is not True:
      add_label("uncertain", ...)
  ...
  elif checked and ghs_visible is False and (
      label_region_visible or facts.get("reagent_rechecked") is True
  ):
      add_label("confirmed", "medium", ...)
  ```
- **触发条件**：某个试剂样物品缺少 `reagent_checks`（或缺 open/sealed 且 evidence 有敞口线索）触发 `tasks` 中的 `"reagent"`；`_inspect_missing` 只要返回任意非空 dict（例如 `{"scene_description":"补充完成"}`、或只带别的字段）就满足 `if followup:`，即使**没有返回一条 reagent_checks**，`reagent_rechecked` 也被置 True。此后另一个容器在同一帧里原本因 `label_region_visible=False` 只能判 uncertain 的标签缺失，被 `risk_rules.py:1799` 放行成 confirmed。`1092-1096` 的异常恢复把它再次无条件置真。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro4.py`。首轮 `bottle`（label_status=missing，checked=True，ghs_visible=False，**label_region_visible=False**）→ `reagent_management uncertain`；另一试剂样物品触发 reagent 补漏；补漏仅返回 `{"scene_description":"补充完成"}`；最终 `reagent_rechecked=True`、`reagent_checks` 中 bottle 的 `label_region_visible` 仍为 False，但 `rule_findings` 变成 `confirmed`。
- **影响**：复核可信度标记被“有响应”冒充“已复核”，把证据不足的标签缺失升级为确认风险，属于明显的假阳性/evidence gate 绕过；同时模型可以自己在 JSON 中写 `reagent_rechecked=true` 直接取得同一放行，完全没有白名单。
- **修法**：1）仅当本轮 followup 的对应字段确实包含**可用的** `reagent_checks` 行（至少一条通过 `_usable_precheck` 且当次是 label/reagent 类型）才置 `reagent_rechecked=True`；或记录“reagent 任务完成且有新行”。2）恢复路径 1094 同样不要无条件置真。3）`_facts_from_result` 对 `reagent_rechecked` 只认内部生成的状态，不采信模型 JSON 的该字段（在合并/清洗输出时剔除）。补回归测试覆盖上面场景。
- **测试建议**：首轮保留一个 `label_region_visible=False` 的 uncertain 瓶 + 另一无 check 的试剂瓶；让 `_inspect_missing` 返回只有 scene_description；断言仍为 uncertain、`reagent_rechecked` 不为 True；另测补漏真返回合格 `reagent_checks`（含可见性）后才可 confirmed；再测初始 JSON 带 `reagent_rechecked:true` 不得放行。
- **信心**：确认（最小复现有 before/after 对照）。
- **r883**：新发现。

### A-04 · P1 · BUG · 复核/分析的 LLM severity 无白名单：任意字符串落地，非字符串可抛 TypeError 崩溃

- **位置**：`src/agents.py:1899-1901`（复核）；`1762-1763`（`_severity_rank`）；`1532-1555`（legacy 分析路径直接采用 `got.get("severity")`）。
- **证据原文**：
  ```python
  proposed = verdict.get("severity")
  if proposed and _severity_rank(proposed) > _severity_rank(item.severity):
      item.severity = proposed
  ```
  ```python
  def _severity_rank(severity: str) -> int:
      return {"high": 0, "medium": 1, "low": 2, "uncertain": 3}.get(severity, 3)
  ```
- **触发条件**：`agents.review.use_llm=true`（或 legacy 的 `analysis.use_llm=true`）时模型返回非约定 severity。常见是大小写/近义词/多语种 "critical"/"严重"；已复现 `verdict=confirmed, severity="critical"` 会把原 `high` 覆盖成 `critical`。如果值是 list/dict，`dict.get(非hashable)` 直接抛 `TypeError: unhashable type`，`EvidenceReviewAgent.run` 未捕获（`pipeline.analyze` 的 `_analyze_frame` 调用外层也无 try），可让整次分析失败。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro.py` 的 “review severity whitelist” 段：输入 `high`，输出 `critical`，`status: confirmed`。
- **影响**：非法等级会流进报告、事件库和下游所有按 `high/medium/low` 判断的逻辑（如高/中风险统计、排序、升级阻断）；`critical` 不会命中 `== "high"` 的计数，表现为严重等级失真；非字符串则直接崩溃当前分析。
- **修法**：在 `EvidenceReviewAgent.run` 用 `VALID = {"low","medium","high","uncertain"}` 校验 `proposed`：仅当它是 str 且在集合内且 `_severity_rank` 确实更低时才赋值，否则忽略并写一条审计 conflict；`_severity_rank` 入口加 `isinstance(severity, str)` 保护（未知值降级为 `uncertain` rank，不让其触发覆盖）；legacy 的 `severity = got.get("severity") or ctx["default_severity"]` 同样校验。
- **测试建议**：参数化 `critical/严重/["high"]/{"x":1}/None`，断言不改变原 severity 且不抛异常；正常 `medium` 仍按预期降级；另加 legacy 分析路径用例。
- **信心**：确认（字符串用例已复现；崩溃路径由 `_severity_rank` 对 dict.get 的调用直接得出）。
- **r883**：新发现。

### A-05 · P1 · DESIGN · 政策“全部可调”名不副实：41 个 params 中 26 个判定参数 gate 根本没读

- **位置**：`src/risk_policy_gate.py:85-268` 各 evaluator；合约与校验器 `src/risk_policy_profile.py:257-313`；证据 `config/risk_policy_r746.json:14`（`all_user_tunable: true`）、`:20`（七类口径/阈值/例外均可调）；`README/CLI` 及 `set_param/update_rule` 提供编辑入口。
- **证据原文**：校验器对每类 params 全部接受并可 `set_param`，但 gate 只用了其中一小部分；最直白的空转代码在 `src/risk_policy_gate.py:171-172`：
  ```python
  if p.get("require_active_heat_source", True) is False:
      pass  # config override: active heat not required
  ```
  该 `pass` 前面已经执行完 `_active_heat` 并 `if active is None: HUMAN` / `if active is False: SUPPRESSED`，所以把 `require_active_heat_source` 改成 false 决策完全不变。其它参数连引用都没有，例如 `obvious_bulge_counts` 变成 false 后 `if bulge is True or deform is True:` 仍硬编码 RISK；`clearly_visible_unlabeled_bottle_in_cabinet` 变成 false 后 `if in_cabinet is True and label_state in defects:` 仍硬编码 RISK。
- **逐项清单（均经 `PARAM_VALIDATORS` 接受，gate 的 evaluator 不读取或读取后无效果）**：

  | 规则 | gate 未生效的已校验参数 |
  |---|---|
  | reagent_management | `clearly_visible_unlabeled_bottle_in_cabinet` |
  | flammable_near_heat | `active_option`、`require_active_heat_source`（仅空 pass）、`require_distinct_identifiable_flammable`、`require_same_bench`、`require_no_barrier`、`unknown_liquid_counts_as_flammable`、`heat_source_only_counts` |
  | spill_or_obstruction | `visible_liquid_or_leak_counts`、`blocks_aisle_or_exit_counts`、`bio_cabinet_brown_residue_policy`、`reflection_shadow_texture_counts`、`liquid_contained_in_tray_counts` |
  | packaging_damage | `rupture_required`、`barrier_breach_or_content_exposed_required`、`crease_counts`、`stale_counts`、`label_damage_only_counts`、`exterior_box_only_counts` |
  | container_bulging | `applies_to`、`obvious_bulge_counts`、`severe_deformation_counts`、`slight_dent_counts`、`natural_wrinkle_counts`、`commons035_frame_policy`、`unclear_or_occluded_policy` |

  （共 26 个判定参数；另外 `ppe.configurable` 只被校验为必须 true，本身不是决策项。）
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro.py` 的 “gate tunables” 段：`clearly_visible_unlabeled_bottle_in_cabinet=False` 仍 `risk_candidate`；`obvious_bulge_counts=False` 且 `obvious_bulge=True` 仍 `risk_candidate`；`require_active_heat_source=False`（余热年龄未知）仍 `human_review`；`visible_liquid_or_leak_counts=False` 且两者皆真仍 `risk_candidate`；`bio_cabinet_brown_residue_policy` 改 risk 后与 baseline 同为 `human_review`（见 A-06）。
- **影响**：用户按“all_user_tunable”和 GUI/CLI 改参数、policy_hash 随之改变，但判定结果不变；这会让用户误以为“我已经把某类放宽/收紧”，实际在背后采用相反的硬编码口径。对 shadow gate 而言，这使整个可调策略 profile 的可信度受损。
- **修法**：让每个 evaluator 从 `p` 读取并执行对应参数（至少把上述 26 项接上；不支持动态值的可只在校验层拒绝修改并给出明确提示，不允许“可保存但无效”）；按参数写一张“改值必须改变 decision”的表驱动测试。若参数本身依赖候选抽取字段（如 reflection counts），则应在校验时声明“仅记录、不影响 gate”并从可调集合移除，避免 UI 误导。
- **测试建议**：对每个参数做基线 vs 反转值对照（如 `obvious_bulge_counts=False` 时明显鼓胀不得 RISK；`require_no_barrier=False` 时有隔挡也可 RISK）；再断言 26 个参数都有测试引用，防回归。
- **信心**：确认（静态逐项对照 + 5 个最小复现）。
- **r883**：新发现。

### A-06 · P1 · BUG · 政策把 `risk` 当合法值，gate 却把除 `human_review` 外的所有值映射成 suppressed

- **位置**：`src/risk_policy_gate.py:128-130`（标签可见性策略）、`:203-205`（空包装）、`:219-222`（陈旧渍/生物柜残留）；合约 `src/risk_policy_profile.py:82` 的 `DECISION_POLICIES = ("risk", "normal", "human_review")`，校验器 `_enum(*DECISION_POLICIES)` 允许三种。
- **证据原文**：
  ```python
  if old is True or residue is True:
      pol = p.get("old_stain_policy", "human_review")
      return _result(rt, HUMAN if pol == "human_review" else SUPPRESSED, ...)
  ```
  另外两处完全同样的 `HUMAN if pol == "human_review" else SUPPRESSED`。
- **触发条件**：用户把 `old_stain_policy` / `bio_cabinet_brown_residue_policy` / `distant_or_cabinet_unclear_label_policy` / `empty_or_packaging_only_policy` 设为合法值 `"risk"`（意思是“这类也算风险”）。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro.py`：`set_param(p, "spill_or_obstruction", "old_stain_policy", "risk")` + `old_stain=True, visible_liquid_or_leak=True, blocks_aisle_or_exit=True` → **`suppressed`**（而不是 risk）；base policy 的 `human_review`。
- **影响**：用户选择更严格口径反而得到“排除”结果，方向完全反；比“参数无效”（A-05）更坏，是可见的错误决策。对标签可见性/空包装这两个默认 human 的口径同样。
- **修法**：统一标量决策映射：`{"risk": RISK, "normal": SUPPRESSED, "human_review": HUMAN}[pol]`（并处理未知值 fallback 到 HUMAN/human_review）。不要用 `== "human_review"` 二元判断。`bio_cabinet_brown_residue_policy` 还需按 A-05 单独读取，不能复用 `old_stain_policy`。
- **测试建议**：对四个 policy 字段各做 `risk/normal/human_review` 三值决策断言；`old_stain_policy=risk` 必须 `risk_candidate`；`=normal` 才 suppressed；未知/缺省 human_review。
- **信心**：确认（复现：risk → suppressed）。
- **r883**：新发现。

### A-07 · P2 · BUG · 规则检索缓存只按 risk_type 建键，而检索器实际依赖 evidence

- **位置**：`src/agents.py:1450, 1458-1465`；`src/tools.py:92`（`retrieve_for_finding(risk_type, evidence="", top_k=2)` 在直配不足时用 `f"{risk_type} {evidence}"` 检索）。
- **证据原文**：
  ```python
  if cache_key not in self._rule_cache:
      self._rule_cache[cache_key] = self.rule_retriever.retrieve_for_finding(
          risk_type, evidence, top_k=2,
      )
  rules = self._rule_cache[cache_key]
  ```
  `cache_key = risk_type`（1455），evidence 被排除在键外。
- **触发条件**：同一帧里同一 risk_type 有两条不同 evidence 的候选（例如两处不同的试剂标签问题），且规则直配不全/无直配，需要靠 evidence 补检索。第一条的结果被缓存，第二条直接复用。`_collect_context` 在 `_run_rule_candidates` 和 legacy 两条路径都会调用。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro3.py`：stub retriever 记录调用数，用同 risk_type、不同 evidence 调两次 `_collect_context`，只调了 **1** 次。
- **影响**：二次候选拿到别的 evidence 补出的 rules/default_severity/default_recommendation、rule_ids 和 case_ids（legacy 无明确规则时默认等级可能直接来自 `primary`）。证据链对不上，审计追溯错位；影响面小于前五项，且 rule 候选路径的等级由规则给出，故列 P2。
- **修法**：缓存键改为 `(risk_type, evidence)`（evidence 需 str 且可能很长，可截断/hash），或当 `use_rules` 时取消该缓存；若规则表可能有变更也需在键里带策略版本。
- **测试建议**：stub retriever 对同类型不同 evidence 返回不同的规则，断言第二次得到自己的规则；同一 evidence 仍应命中缓存一次；验证 rule_ids/default_recommendation 不串。
- **信心**：确认（调用计数复现）。
- **r883**：新发现。

### A-08 · P2 · BUG · 障碍物不确定占位只写进 facts 不写进 result，后续任意补漏合并即丢失

- **位置**：`src/agents.py:897-925`（`_retain_obstruction_uncertainty` 用 `facts.setdefault("obstructions", []).append(...)`）、`981-982`（调用后立刻基于 facts 重算），随后 `1004-1005`（易燃补齐）、`1016-1018`（PPE 裁剪）、`1044-1050`（结构化补漏）都会 `_merge_precheck_results(result, ...)` → `_facts_from_result(result, ...)` 重建 facts，而 `result["obstructions"]` 当时是空列表，不含占位。
- **证据原文**：
  ```python
  if path_cue and matched_cue:
      facts.setdefault("obstructions", []).append({
          "id": "obstruction_precheck_unverified",
          ...
          "validation_error": "missing_obstruction_precheck",
      })
  ```
- **触发条件**：实验场景中 scene_description/物品文本同时有通道线索（“通道/门口/出口/…”）与阻塞物线索（“纸箱/推车/…”），但障碍物专项补检返回空；占位先进入 facts；之后又有任意一个补漏分支成功（如 spill 任务返回 truthy 空数组）走过 `_merge_precheck_results`+`_facts_from_result`。
- **最小复现**：`D:\XHHinfo\tmp\audit_agents_repro2.py`。首轮 scene “通道被纸箱堵死，地面有液体”、items 有纸箱、obstructions=[]、spills=[]；障碍物专项返回 `{"obstructions": []}`；随后 spill 补漏返回 `{"spills": []}`（truthy）。最终 `facts["obstructions"] == []`、`rule_findings == []`。而单测 `tests/test_risk_rules_integration.py:879` 只覆盖了没有后续成功补漏的路径。
- **影响**：原本用于“保留不确定候选、让人审知道这里可能有通道堵塞”的占位候选被悄悄删掉；不是 confirmed 假阴性，但会丢人审线索并让“规则未产生候选”的提示产生。
- **修法**：把占位同步写进 `result["obstructions"]`（以及 facts），或在每次 `_facts_from_result` 前从 facts 把该占位补回结果；`_merge_precheck_results` 对同一 id 去重，避免多轮重复占位。或者将“无法核实的障碍物线索”保存为独立字段/冲突，让它不经由 facts 重建丢失。
- **测试建议**：在上面单测基础上让 `_inspect_missing` 返回 truthy 的 `{"spills": []}`，断言最终 still `uncertain` 且 `facts["obstructions"]` 含占位 id；再测多次合并不重复占位。
- **信心**：确认（复现最终 facts/rule_findings 为空）。
- **r883**：新发现。

### A-09 · P2 · DESIGN · legacy 的 PPE 预检查被包在 tools 开关里：关工具就连 `ppe_check` 一起静默跳过

- **位置**：`src/agents.py:1206-1227`（`if self.plan_tools and self.registry is not None:` 包裹了 1223 的 `_ppe_check`）；`_ppe_check` 在 1164-1195；`configs/strategy_current.json:41` ppe_check=true；pipeline 在 `use_agent_tools=false` 时传 `registry=None`（pipeline.py:151）。
- **证据原文**：
  ```python
  if self.plan_tools and self.registry is not None:
      ...
      if not ppe_note and _ppe_check_enabled(self.strategy):
          ppe_note = self._ppe_check(image_path)
  ```
- **触发条件**：走 legacy 路径（`perception.combined_precheck=false`，如旧策略/回滚，或测试里显式关闭）且 `use_agent_tools=false`（消融）→ `registry=None` → 整个分支不进入 → 即使 `perception.ppe_check=true`，独立的逐人 PPE 预检查也不调用，`last_verified` 为空。pipeline 的 plan_tools 在非 baseline 下为 True，但 registry None 足以跳过。
- **影响**：`ppe_check` 这个不依赖工具注册表的二次 VLM 检查被工具开关无意关闭；“关工具”消融组和“开工具”组除了工具差异还差了 PPE 检查，对比被混淆，legacy 回滚下 PPE 召回路径丢失。
- **修法**：把 `_ppe_check` 从 `registry is not None` 的块移出，只在 `_ppe_check_enabled(strategy)` 为真且 `plan_tools`（或独立开关）时调用；`_plan_tools` 仍可保留把 PPE 塞进规划调用的优化，但 registry 缺失时应退化到 `_ppe_check`。
- **测试建议**：`combined_precheck=false, ppe_check=true, registry=None`（或 `use_agent_tools=false` 的 pipeline），断言 LLM 收到 task="ppe_check" 且 `last_verified` 非空；再测 `ppe_check=false` 不调用。
- **信心**：确认（静态条件直接可得）。
- **r883**：新发现。

### A-10 · P2 · MISSING · `--show-policy-hash` 只声明未实现，单独使用还报缺 `--candidate-json`

- **位置**：`src/risk_policy_gate.py:332-347`。
- **证据原文**：
  ```python
  ap.add_argument("--candidate-json", required=True, ...)
  ap.add_argument("--show-policy-hash", action="store_true")
  ...
  policy = load_policy(args.policy) if args.policy else load_policy()
  payload = json.loads(args.candidate_json)
  ```
  整个 `main` 没有任何 `args.show_policy_hash` 分支。
- **触发条件**：用户按帮助运行 `python -m risk_policy_gate --show-policy-hash` → argparse 直接报 `error: the following arguments are required: --candidate-json` 退出；强行同时给 candidate 也不会打印 hash，只打印 candidate 的完整评估结果。
- **影响**：CLI 的公开参数死掉，用户无法按帮助查看/核对当前 policy_hash（而 hash 是这份可调 policy 的审计身份），small UX 坑。
- **修法**：把 `--candidate-json` 改为非 required，在 `if args.show_policy_hash:` 里输出 `effective_policy_hash(policy)` 后 return 0；或删掉该 flag 和帮助。并补一个小测试调用 `main(["--show-policy-hash"])`（capsys 断言 64 位 hex）。
- **测试建议**：单测 `main(["--show-policy-hash"]) == 0` 且 stdout 的 hash 等于 `effective_policy_hash(load_policy())`；再验证不带 candidate 且不带该 flag 仍给出友好错误。
- **信心**：确认（argparse 行为已验证；退出码 1/2 视 argparse 包装）。
- **r883**：新发现。

### A-11 · P2 · BUG · 主动关闭 analysis LLM 被 legacy 报告成“模型调用失败”，制造假故障审计

- **位置**：`src/agents.py:1524-1526`（`llm_results is None` → conflicts）、`1676-1680`（`_ask_llm` 在 `use_llm` 为 false 时返回 None）。
- **证据原文**：
  ```python
  if not self.strategy.get("agents", {}).get("analysis", {}).get("use_llm", True):
      return None
  ```
  ```python
  llm_results = self._ask_llm(payload_candidates)
  if llm_results is None and payload_candidates:
      conflicts.append("风险分析 Agent 的模型调用失败，已回退为规则默认等级。")
  ```
- **触发条件**：legacy 分析分支（`use_risk_rules=false` 且没有 arbitration）且 `agents.analysis.use_llm=false`（disabled 而非异常）。默认 config use_risk_rules=true，所以主要影响显式关规则消融/旧策略回滚。
- **影响**：报告/审计里平白多一条“模型调用失败”，把有意关闭的消融组误读为调用异常；会干扰故障排查与消融解读。
- **修法**：让 `_ask_llm` 区分“disabled”（return `{}` 或 sentinel）和“failed”（None），或让 run 在调用前检查 `use_llm` 并只记录“已禁用 LLM 定级”；仅真实异常/返回 None 才写失败。
- **测试建议**：strategy analysis.use_llm=false + use_risk_rules=false 跑 Result，断言 conflicts 不含“模型调用失败”；把 llm 强制抛异常时仍会出现该审计。
- **信心**：确认（代码路径明确）。
- **r883**：新发现。

## 附：未计入总表的疑点（未做最小复现 / 影响不确定）

1. **`scene_zone` 缺省分支只认英文 `"lab"`**（`src/agents.py:462`）：`"wet_lab" if "lab" in scenario.lower() else "unknown"`，但同一文件 965/997 的 lab 判断是 `"lab" in scenario.lower() or "实验" in scenario`。若调用方传纯中文场景（如 "化学实验室"）且模型没返回 scene_zone，会落到 unknown，而 food 规则 `risk_rules.py:1455-1457` 对未知 zone 只能 uncertain。可考虑做同一套 `"实验"` 判断；信心：疑点。
2. **`in_cabinet=True` + `label_state=missing` 且 `label_visibility` 缺失时直接 RISK**（`src/risk_policy_gate.py:132-133`）：policy summary 是“柜内**清晰可见**的无标签瓶也算”；当前 `visibility is None`（未知）没有被前面的 unclear 分支拦下，直接进 risk。按模块“missing/ambiguous → human_review”的声明更像应 human_review；信心：疑点（是否把 `label_state` 存在本身当作可见声明需 policy owner 确认）。

## 已读范围 / 未覆盖

**逐行读完（read 工具，按行号顺序）**
- `src/agents.py`：L1–260、261–560、561–860、861–1160、1161–1460、1461–1760、1761–2060、2061–2239 → **全 2239 行**。
- `src/risk_policy_gate.py`：L1–351 → **全 351 行**。
- 合计逐行 **2590 行**。

**跨文件只读核对（非全量）**
- `src/pipeline.py` L80–479（调用链、facts/traces、review/zoom 后处理）；`src/pipeline.py` L150–479 亦已读。
- `src/models.py` 的 `RiskFinding` 字段、`to_dict/from_dict`；`src/risk_rules.py` L1420–1464、L1690–1819（以及相关 helpers）；`src/tools.py` 的 `retrieve_for_finding`（L92 起）；`src/toolkit.py` 的 `execute/execute_all`；`src/risk_policy_profile.py` L1–320；`src/autonomous_risk_orchestrator.py` L740–852（gate 调用）；`src/mainpath_wiring_r884.py` / `app/server.py` 的 analysis_failed 接线点。
- `configs/strategy_current.json` L1–140；`config/risk_policy_r746.json` L1–236；`tests/test_risk_policy_gate.py` L1–272 全；`tests/test_risk_rules_integration.py` L1–200、L870–999；`tests/test_risk_rules.py` L1140–1209；`tests/test_safety_agent.py` 仅标题/相关用例定位。
- `tests/test_risk_policy_gate.py` + `test_risk_policy_profile.py`：130 passed；`test_risk_rules_integration.py` + `test_safety_agent.py`：88 passed。

**未覆盖 / 边界**
- 未做真实模型/网络端到端调用、未复测 accuracy 指标（按用户 21:57 的改向不追分数）。
- 其它 100+ 模块不在本次范围；本报告未对其他模块结论负责。
- 未逐条验证 `needs_human_review=True` 在全部下游（事件库 / PDF / UI / triage）的最终呈现，只核对了直接读取该 flag 的 grep 位置。
- 未能确认所有策略参数的上游候选构造是否已经代为应用；本报告按 gate 自身不读取用户可编辑 params 的证据定级（A-05），不把“上游可能补做”当已实现。

**复现脚本（只读，放在 D:\XHHinfo\tmp）**
- `audit_agents_repro.py`：A-01、A-04、A-05、A-06。
- `audit_agents_repro2.py`：A-08。
- `audit_agents_repro3.py`：A-07。
- `audit_agents_repro4.py`：A-03。
- `audit_agents_repro5.py`：A-02。
