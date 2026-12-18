# Fusion A：1211noon-opt 相对 origin/1211noon(v0.13) 必须保留的本地改动

- 审计：DS-B（只读 git 分析；本文件只写报告，不改主代码）
- 日期：2026-12-18
- 比较对象：`src/risk_rules.py`、`src/agents.py`
- 对照基线：`origin/1211noon` = **30c1e9e**（v0.13）
- 本地侧：`b406a5c`（合并前）/ **4306328**（merge）；随后 `d74605d` 只动 pipeline/forecast/report，**这两个文件的 blob 与 4306328 相同**
- 核心结论：**以 1211noon-opt 为底座，禁止用 v0.13 整体覆盖这两个文件。** v0.13 的这两个文件是同源大重写（`git diff origin/1211noon..HEAD -- src/risk_rules.py src/agents.py` = 4224 行新增 / 3117 行删除），直接替换会丢掉下面这些已用真实 EHS/回归验证过的安全语义；应逐特性 cherry-pick v0.13 的增量并过我们的测试。

## 0. 基线指纹（可复核）

| ref | commit | `src/risk_rules.py` blob | `src/agents.py` blob |
|---|---|---|---|
| origin/1211noon (v0.13) | 30c1e9e | 1218f3bf14c62ce572a48dc97e58ca28093f3d45 | 4ead44ea8a36d08c95f958a108f3a7d45eae5613 |
| 本地合并前 | b406a5c | 187c12ffaf43fe526fa639db1773b77e22df48bf | 7e1f5e34189834278ce9fc4a268b8f084d66643a |
| 合并后 | 4306328 | 同上 | 同上 |
| 当前 HEAD | d74605d | 同上 | 同上 |

- `git diff b406a5c..4306328 -- src/risk_rules.py src/agents.py` 为空：合并时这两文件**没有引入 v0.13 版本**，完整保留本地版。
- 两个文件从共同祖先 `37fe5c4` 起的本地侧净变化：`risk_rules.py` +717/-81，`agents.py` +982/-56；v0.13 分支则是大范围重写。因此下文以「行号在当前 4306328/HEAD 快照」+「引入 commit」定位。
- 另一条关键事实：`origin/1211noon:src/focused_review.py` **不存在**（v0.13 没有 focused review 文件；本地版本相对 origin 为 +304 行）。focused gates 的联动不只是这两个文件，见 §4。

---

## 1. P0 必保：lab_coat 实验区内

**改动：4250d0c "Improve real EHS recall with lab coat rule and clear subset"**（当时为真实 EHS 漏报复核加入；只 9 行规则 + 回归测试）。

位置：`src/risk_rules.py:1500-1514`（`_ppe_rule`）。

- **基线**：`elif states["coat"] is False and person_zone in LAB_ZONES:` → `status="confirmed", severity="medium", evidence="第 {idx} 人清晰可见，实验区内未穿实验服"`；即使没有 `chemical_handling`/化学任务上下文也成立。
- ** goggles 分支内的补充**：`if not active_chemical and not goggles_only and states["coat"] is False and person_zone in LAB_ZONES: status, severity = "confirmed", "medium"`（例如仅因未戴护目镜进入分支，但同时明确未穿实验服且人在实验区）。
- 前置门仍必须保留：`_precheck_trusted` + `_enough(confidence)` + `_ppe_state` 的可见性约束（`visible=false`/对应部位不可见→None）；非实验区 `NON_LAB_ZONES` 仍 rejected。
- **v0.13 没有这条 zone-based 实验服规则**：它的 `_ppe_rule` 只有 activity/handling 条件（且没有 `warning` status），grep `实验区内未穿实验服`/zone coat 分支在 origin 缺失。不能因为 v0.13 有 1700+ 行重写就覆盖丢掉。
- 回归锁：`tests/test_risk_rules.py::test_lab_coat_missing_is_confirmed_in_lab_zone_without_chemical_task`（997 行起）及 real EHS `real_ehs_clear_coat` 指标。

> 保留它不等于允许“所有非化学任务都报 PPE”：只有 `states.coat is False`、实验区内且 PPE 预检查可信/部位可见才 confirmed medium；其他缺失维持原来的 warning/uncertain 分支。

---

## 2. P0 必保：warning / low-risk PPE 语义

v0.13 `src/risk_rules.py` 只有 `warning_sign`（通道警示牌），**没有 finding 的 `status="warning"`**；`git grep 'warning' origin/1211noon -- src/risk_rules.py` 仅命中 `warning_sign`。这是本地这一周新增的一整条链路，必须保留：

1. **`_make_finding` 接受 warning**：`src/risk_rules.py:955-959`
   - `status not in {"confirmed","warning"}` → severity=uncertain、confidence 封顶 0.49（其它非 confirmed 记 0）；
   - `status=="warning"` → **保留 severity（low）**、`confidence=min(confidence,0.69)`；不再被压成 uncertain。
2. **`_ppe_rule` 的 goggles-only 警告**：`src/risk_rules.py:1492-1504`
   - 在实验区或化学上下文、可见人员明确 `goggles=False` 时：
     - `active_chemical`（**显式** `chemical_handling=True` 或 `task_type in CHEMICAL_TASK_TYPES`）→ confirmed；缺 goggles/gloves 且 active_chemical → high；
     - 非 active_chemical 且 **仅缺 goggles** → `status="warning", severity="low"`（证据带“警告：”，confidence≤0.69）；
     - 非 active_chemical 且缺多项且不是 lab coat 特殊分支 → uncertain；实验区 + coat False 时按 §1 confirmed medium。
   - **重要**：`active_chemical` 只用显式字段/task_type，**不拿推断出来的 `task_context=="chemical"` 直接 confirmed**（f050e33 修正；见 §3.5）。不要被 v0.13 的 activity 启发式取代。
3. **EvidenceReviewAgent 不把 warning 交给 LLM/不升级**：`src/agents.py:1779-1780`（模拟/跳过路径中 warning 不落入 `not in ("uncertain","rejected") -> confirmed`）
   和 `src/agents.py:1827-1832`（`item.status == "warning"` 时：
   `analysis_severity=item.severity`, `review_verdict="warning"`, `_finalize_rule_arbitration(..., "warning", "低风险警告，不进入风险复核", "deterministic")`，直接 append，不走后续 LLM 复核）。
4. **Warning 视为已处理，避免重复补查**：`src/agents.py:503-508` `_missing_precheck_tasks` 的 `handled = {... status in {"confirmed","warning"}}`（`confirmed = handled`）。
   - `c69a094` 专门加了这一点，防止 warning 后又触发一轮 PPE zoom/补查而被升级/重复。
5. **回归锁**：`tests/test_risk_rules.py::test_ppe_missing_confirmed_with_severity`、`test_chemical_task_type_escalates_goggles_only_to_high`、`test_chemical_task_type_goggles_only_high_even_when_hands_hidden`、goggles-only warning 测试（约 247 行）；`tests/test_risk_rules_integration.py` 的 warning 断言（约 799、980）；`tests/test_evaluate.py::test_warning_status_is_not_counted_as_risk`、`tests/test_events.py::test_warning_status_round_trips`（跨文件同批改动，不能漏接）。
- 引入 commits：**14f39cb → ec74790 → 041804b → c69a094 → f050e33**（顺序即语义演化：goggles-only 降级 → chemical context 升 severity → warning 独立状态 → 保留化学升级 + warning dedup → active_chemical 严格化）。
- 如果 v0.13 合入后只剩 `confirmed/uncertain`：低风险 warning 会被报告为 confirmed 风险，或落入 uncertain 被漏计；都会破坏已验收的 warning/alert 口径。

---

## 3. P0 必保：证据门控、focused/多轮补查与真实 EHS 召回护栏

### 3.1 置信度 / 专用预检查 schema 门控（本地独有函数）

`src/agents.py:107-170`（v0.13 无这些函数名）：

- `_valid_confidence`：只接受有限的 int/float（**拒绝 bool、字符串、NaN、越界**）。
- `_sanitize_row`：缺失 confidence → `0.0 + validation_error="missing_confidence"`；非法 → `0.0 + invalid_confidence`。**不能在规则层吃默认 1.0 变成高置信事实**。
- `_structured_ppe_row` / `_precheck_rows`：只有完整逐人 schema（visible/face/hands/body + goggles/gloves/coat 均 bool/null）可把漏写/空 `check_type` 归一为 `ppe`；其它非法 check_type → `source="vlm_free_text", check_type="invalid", validation_error="invalid_check_type"`。
- `_usable_precheck`：confidence≥0.7、check_type 合法、非 `vlm_free_text`、无 validation_error 才可用。
- 规则侧 `_precheck_trusted`（`src/risk_rules.py:1404-1407`）、`TRUSTED_*_SOURCES`、`_direct_identity`（767 起）继续做独立门控；两边不可互相架空。
- **对应回归**：`tests/test_risk_rules_integration.py::test_invalid_vlm_confidence_cannot_confirm_ppe`（参数化）、`test_missing_vlm_confidence_cannot_confirm_ppe`、`test_invalid_vlm_check_type_cannot_confirm_ppe`、`test_invalid_vlm_label_check_type_cannot_confirm_reagent_issue`、`test_boolean_vlm_item_confidence_cannot_confirm_food`、`test_complete_ppe_schema_normalizes_missing_check_type` 等。

### 3.2 证据文本 / 标签文本 gate

- `_readable_label_text`（`src/risk_rules.py:324-337`，9ca070e/b8e9fa7）：把 “无法辨认/不清楚/模糊/unknown/无” 等占位词当成**空标签**，`_reagent_rule` 的 `present/readable` 遇不可读文本改判 `illegible`，`_link_ocr` 只在可读时写 `label_status=present`。没有它，模型写“无法辨认”会被当成有标签/OCR 命中。
- `_link_spatial_ghs` / `_is_ghs_marker`（`src/risk_rules.py:588-622`）：位于容器/其 bbox 上的 GHS 标记回填 `ghs_visible=True`，**避免把有 GHS 标记的瓶子误报 missing label**；只在 `_looks_like_reagent_container(item)` 为真时关联。回归：`test_spatial_ghs_blocks_missing_label_confirmation`、`test_container_observation_ghs_blocks_missing_label_confirmation`。
- `_direct_identity` 的 flammable corroboration（9ca070e 起）： flammable 必须有 ocr_label/inventory/manual/chemical_equality 等可信来源或可读 `label_text`/hazard_verified/identity_verified；普通 VLM/“structured”自由文本不能单独把 `hazard_class=flammable` 变成 verified。`_reagent_rule` 又对“未确认试剂”把 confirmed 标签/敞口候选降为 uncertain（c190641；`src/risk_rules.py:1599-1605` 附近、1680 前）。

### 3.3 focused / 补漏复检（在 `agents.py`，v0.13 完全没有这些方法）

v0.13 PerceptionAgent 仅 13 个方法；本地 24 个。**这些是本周“focused gates”的核心实现，必须随 agents.py 保留**：

| 方法（当前行） | 作用 / 门控要点 |
|---|---|
| `_combined_prompt` / `_run_combined` / `_facts_from_result` (310-480, 949-1131) | 结构化联合预检查协议：PPE 逐人布尔+visible/face/hands/body、逐容器 label precheck、relations、spills、obstructions、zones；只接受带 evidence 的 extra_items，空占位丢弃；`_sanitize_row` 贯穿。 |
| `_missing_precheck_tasks` (503-584) | 只补缺的类别；自由文本只触发复核不参与确认；**warning 视作 handled**；`zoom_people` 标记触发 ppe/food 补查；reagent 仅对真正像试剂的 item 触发。 |
| `_inspect_obstruction` (665-684) | 独立最小化障碍物第二遍（不依赖词面触发，实验室始终查；不被其他预检稀释）；`_retain_obstruction_uncertainty` (897-925) 防止补漏空返回把明确通道线索静默归零。 |
| `_needs_flammable_precheck` / `_inspect_flammable` (686-814) | 最小化易燃近热专项第二遍：只问热源、独立可燃物和结构化 relations，修复“合并预检查里漏关系”。 |
| `_needs_ppe_zoom` / `_inspect_ppe_zoom` (816-852) | 头部裁剪→只把明确的未佩戴转结构化 PPE 行；返回 `zoom_people`，脸部不可判（俯拍）时在 `result["ppe_zoom_people"]` 留人数，让下一轮整图 PPE 补查拿到手部/任务上下文（c4f6a0d）。 |
| `_needs_confidence_repair` / `_repair_confidence` (855-894) | 只向模型索取缺失的显式 confidence（0~1 数字），**不把缺值补成高置信事实**。 |
| `_merge_precheck_results` (928-947) | 专项结果按类型并入，保留已核实事实。 |

- **关联文件（不在本次两文件 diff 但同属 focused gates）**：`src/focused_review.py` 在 v0.13 **完全不存在**（`git cat-file -e origin/1211noon:src/focused_review.py` exit 128；本地版本为新增 304 行）；`src/pipeline.py` 的 `review_image` 调用及 gate 也依赖它。该文件包含 `enabled()` 环境开关、trigger 识别、GHS/未确认试剂硬门、warning 不进入/不升级、storage second opinion 等；本次未纳入两文件比较，融合时需由 focused_review 的负责人单独保留，**不要因为 v0.13 没有它而删掉**。历史提交：9fd4390、170b9b3、87ac899、041804b、c69a094、c190641、f050e33、5d849b2、eb3d178、f9fd322、7ca58f7、55eb543 等。

### 3.4 新风险类型 `packaging_damage` / `container_bulging`（v0.13 完全没有）

- `src/risk_rules.py:54-61`：`RISK_TYPES` 增加 `packaging_damage`、`container_bulging`；`RULE_CARDS` 新增 `RR-PACKAGE-DAMAGE-001`、`RR-CONTAINER-BULGING-001`（约 226-242）。
- `_package_rule` / `_container_rule`（1772-1815） + `evaluate_risk` 末尾接入（1987-1989）；`package_checks` / `container_checks` facts 才可触发；置信度不足/来源非 trust→uncertain。
- `TRUSTED_PACKAGE_SOURCES` / `TRUSTED_CONTAINER_SOURCES`（87ac899）：
  `package_precheck, container_precheck, manual, structured_fact`；不可信 source 即使 conf .99 也只能 uncertain。
- v0.13 `RISK_TYPES` 只有 5 类、源码无 `package_checks/container_checks`；**这是覆盖后最明显会消失的用户可见能力**。回归：`tests/test_risk_rules.py` 中 `test_packaging_damage_*`、`test_container_bulging_*`、`test_new_safety_rules_require_trusted_precheck_source`，及 `test_focused_review` 的对应 triggers。
- 引入：170b9b3 + 87ac899。

### 3.5 真实 EHS 召修复（除 §1 lab coat 外）

- **像素级紧邻兜底（c4f6a0d）**：`MAX_ADJACENT_BBOX_GAP=0.10`、`_row_bbox_norm`/`_bbox_adjacency_gap`（555-585）与 `_flammable_rule`（约 1183-1351）。
  仅在**没有可靠 distance/未 touching**、`same_surface is not False`、`protective_barrier is not True`、两框归一化间隙≤0.10 时，把图像平面紧邻当 touching、distance=0、distance_verified=True；**active、身份/危害、置信度门槛不变**。`touching/directly_adjacent` 的 0cm 语义、_relation_score 选最完整/高置信 relation（893-898）、单热源下的 generic heat id 关联均保留。
- **`_heat_active`/`_is_heat` 词表扩展（9ca070e）**：识别“点燃的蜡烛/燃烧的蜡烛/明火/燃烧器/正在燃烧”等；_heat_active 读 name/id/evidence 并处理“未点燃/断电/冷却/熄灭→False”。`_find_relation` 返回得分最高而非第一条（9ca070e）。
- **`_inherently_combustible` / `_is_combustible`（7b8bd58，449-467）**：材质 `plastic/paper/cardboard/cloth/wood` 或实质可燃名 cues（纸巾/纸箱/纸张/文件/纸板/抹布/毛巾/塑料瓶/塑料量筒/塑料洗瓶/塑料离心管/塑料管）可直接作为结构化 combustible 事实；不要求液体标签。`_direct_identity` 决定 hazardous vs combustible 时保留 corroboration gate。
- **`f050e33` 防自证/误报（重要且易被 v0.13 覆盖）**：
  - `_spill_rule` 障碍物路径上下文只能来自**初始 scene/items**；专项 precheck 行自己的“过道/出口”不能自证（`path_context`/`wall_storage`/`dedicated_precheck` 重构）；明确“通道畅通”等否定词优先。
  - 衣物污渍排除只看 **location/name/kind（surface）**；叙述里顺带提到“实验服”不能否决真实液滩（`test_liquid_spill_story_mentioning_a_lab_coat_is_not_rejected`）。
  - `active_chemical` 只认显式 chemical_handling / task_type in CHEMICAL_TASK_TYPES，不认推断 task_context；避免“文本提到加热→推断 chemical→把 goggles-only 误升 confirmed high”。（与 §2 警告口径一体）
  - `missing and active_chemical` 才 confirmed；否则 missing → uncertain（除非上面的 lab coat 实验区分支；`task_context=="nonchemical"` 仍 rejected）。不要退回“任何 missing 都 confirmed”。
- **`_adopt_orphan_reagent_checks`（c4f6a0d + a27c9e6）**：`src/risk_rules.py:700-744`。恢复/补检路径的独立 `reagent_checks` 若模型自造 item id 对不上，只把满足以下条件的孤立行升为伪 item：否定状态 missing/detached/illegible/unreadable（无 present/conflict 反证）、source 可信、**placement 在 reagent shelf/cabinet 等试剂储存处**（a27c9e6 收紧）。回归：`test_orphan_label_row_*`（约 1116-1175）。v0.13 完全没有此函数/机制。
- **`_find_relation` 的 generic heat merge、`_relation_score` 选择**：防止先列出的不完整 relation 掩盖后续完整关系（9ca070e）；不能丢。
- **`_heat_active`, `_is_heat`, `food_kind`, `_food_rule` 的中文食物/非可食用实验样本 gate** 等在同一期间被加强；保留 `_food_kind`（340-351）与 `_food_rule` 的当前版本。

### 3.6 其他重复框/标签安全门（本地独有或已加强）

- `_looks_like_reagent_container` / `_link_reagent_checks`：9ca070e/ b8e9 起扩展 evidence 文本与 material_container（瓶/桶/杯 + 塑料/玻璃 + 明确不是烧杯/试管/容量瓶/锥形瓶/圆底烧瓶/培养皿）；**T05（当前快照已含）**再加 `_is_reagent` 对“试剂瓶/试剂容器/reagent bottle”后缀的候选识别，以及 `_looks_like_reagent_container` 对玻璃器皿的提前排除（容量瓶误判 bugfix；`nessler_reagent_bottle` 仅候选；`wash_bottle` 不自动可燃）。
- `c190641`：`_is_reagent` 先排除烧杯/锥形瓶/试管/容量瓶/培养皿/载玻片/滴管/量筒等；label/open 对名称含“未确认”的容器不 confirmed。`_reagent_rule` 的 shelf 可见区域高置信缺失标签分支（ad22f71）、冲突不 last-wins（920）、可信来源门。
- `_is_combustible` 的 `COMBUSTIBLE_HAZARDS` 中文/英文统一由 `_hazard_class`；`_is_heat` 的 `HEAT_NAMES` extensions（9ca070e）等常量扩展都只在本 branch 有。

---

## 4. P1 必保：审计/追踪字段（v0.13 无这些函数）

`src/agents.py` 本地新增（均仅本地 branch 有）：

- `_rule_arbitration_input` (1332-1348)、`_ensure_arbitration_audit` (1351-1357)、`_finalize_rule_arbitration` (1687-1733)、`_is_rule_derived` (1736-1739)
  → 保存规则候选快照、review_opinion、selected_source（rules/review/simulated）、reason、input；warning 的 deterministic 终审也走这里。缺它 rules/review 审计链与 `evidence_chain` 会丢。
- `_detection_bbox` (2056-2065)、`_detection_row_fields` (2068-2083)、`_detection_fields_compatible` (2086-2092)、`_has_detection_fields` (2095-2096)、`_rule_detection_association` (2099-2163)
  → rule finding 只透传明确关联 detection 的 `bbox/instance_id/track_id`；bbox 或 id 冲突/无法定位时保持空值，不把别的人/框安到 finding 上。支撑 streaming tracking/event 契约与审计。引入 4b75b03。
- `_detection_fields` 的 `**` 注入 `_make_finding` 与当前 Agent 的返回结构也与这些相关；v0.13 完全没有该 helpers 集合。

## 5. 冲突/融合注意（不是保留清单、但融合时必须知道）

- 这两文件在 v0.13 被大规模重构且有很多 v0.13 专有函数（`_ppe_activity`, `_ppe_activity` 的 activity cue、`_fuel_like_container`, `_material_combustible_claim`, `_readable_label_conflict`, `_reagent_container_evidence`, `_food_cue_strength` 等）。**这些不是本地已有功能**，不能假设覆盖后还有；需要特性级移植并适配到本地 facts schema（尤其 `task_context`/`active_chemical` 的优先级与 warning 语义）。
- 不要整文件 `checkout origin/1211noon -- src/risk_rules.py src/agents.py`：FUSION_STATUS 已记录直接替换曾造成 **123 个测试失败**。安全路径是本次 merge 的做法：本地文件保持，v0.13 的新模块放独立文件（risk_forecast/calibration/evolution_v2）+ `RISK_FORECAST_ENABLED=1` 的 optional append，默认关。
- v0.13 的新功能（风险预测、校准、进化 v2 等）不是本报告的对象，不应反向覆盖 `_make_finding` / `evaluate_risk` 的现有返回契约。
- 验证顺序建议：先跑本地 `tests/test_risk_rules*.py tests/test_focused_review.py tests/test_events.py tests/test_evaluate.py`，再合并 v0.13 新测试；必须同时保留 warning/alert 评测口径、`warning` event round-trip、`normal_any_alert_rate` 口径。

## 6. 引用与快速验证

- 本报告所有行号来自 `4306328`/当前 HEAD 两文件的 blob（`git show HEAD:src/...`；`d74605d` 与 `4306328` 在这两文件相同）。
- 关键本地 commits：`9ca070e`, `4b75b03`, `b8e9fa7`, `7b8bd58`, `c4f6a0d`, `a27c9e6`, `ad22f71`, `170b9b3`, `87ac899`, `14f39cb`, `ec74790`, `041804b`, `c69a094`, `c190641`, `f050e33`, `4250d0c`, `f5100e0`（最新 T05 safe 口径也已包含在当前快照）。
- 快速确认 v0.13 没有这些语义（只读）：

```powershell
git grep -n -E 'warning|实验服|package_checks|container_checks' origin/1211noon -- src/risk_rules.py src/agents.py
git cat-file -e origin/1211noon:src/focused_review.py   # 失败 = v0.13 没有 focused_review.py
git diff --stat 30c1e9e..HEAD -- src/risk_rules.py src/agents.py
```

结论：**lab coat 实验区规则、warning/low-risk 全链路、focused 多轮补漏 gates、新 packaging/container 风险、证据/置信度门控和真实 EHS 召回护栏都是本地必保；这些在 v0.13 对应文件中不存在，任何融合不得把它们覆盖掉。**
