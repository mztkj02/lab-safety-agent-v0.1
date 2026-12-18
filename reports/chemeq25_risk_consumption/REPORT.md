# ChemEq25 → lab_items → risk_rules 消费审计与最小安全修复

日期：2026-12-18　负责人：DS-B　状态：已完成（T05）
范围：只读复核 + 安全小修复；**未改 taxonomy、config、权重、检测阈值**，未改 `src/lab_yolo.py`。

## 0. 结论与 lead 确认

Taxonomy v2（DS-A 当天更新）后，ChemEq25 25 个运行时名字已全部能经 `LabItemRecognizer._canonical_instrument`
进入 `lab_items`。但**名字能映射 ≠ 能形成可用于风险规则的 fact**：25 类中只有
`alcohol_lamp` 能成为 heat 候选、`nessler_reagent_bottle`/`reagent_bottle` 能成为 reagent 容器候选，
**没有任何一类仅凭 YOLO label 就能成为可燃物 fact**；仅 `reagent_bottle` 和修复后的
`nessler_reagent_bottle` 在纯 YOLO fact 回放中产生 **uncertain** 的 `RR-REAGENT-LABEL-001` 候选
（不是 confirmed）。

lead 已逐项确认三项口径：

| 项 | 口径 | 状态 |
|---|---|---|
| `nessler_reagent_bottle`→奈斯勒试剂瓶 | 仅按名称后缀认作**候选试剂容器**；不确认化学身份/危害 | lead 已同意；已实现 |
| `volumetric_flask`→容量瓶 | 被 `_looks_like_reagent_container` 误判为试剂容器是 bug；按玻璃器皿排除 | lead 已同意；已实现 |
| `wash_bottle`→洗瓶 | 不自动当可燃物；必须显式 `material=plastic` 或明确材料证据 | lead 已同意；不实现自动推断 |

本次仅修改 `src/risk_rules.py`（两处小修），新增回归测试
`tests/test_chemeq25_risk_consumption.py`；新增本报告与 `matrix.json` / `replay.json` /
复现脚本 `audit_chemeq25_risk_consumption.py` / `pytest_full.txt` / `audit_stdout.txt`。

---

## 1. 证据与复现路径

- 真实路径：`LabItemRecognizer._yolo_items`（`src/lab_items.py:624-671`）→ `normalize_item_rows`
  → `risk_rules` 谓词 / `evaluate_risk`。矩阵对 25 个 runtime label 各用 1 个 fake detection
  （conf 0.8，bbox 50×50）走**完整真实映射**，而不是手写名字。
- `matrix.json`：25 类逐项 name/category/is_heat/is_reagent/is_combustible/
  `_looks_like_reagent_container`/纯 YOLO-finding。
- `replay.json`：把 DS-A `reports/chemeq25_router_audit/detections.json` 的 19 张
  `combined_union` 最终框，以及本组 `combined_expert_audit/final_detections.jsonl` 的 75 张
  final 框，送回真实 `_yolo_items` → `evaluate_risk({"items": ..., "scene_zone":"wet_lab"})`。
  **这是 YOLO-only facts 回放，不是完整 perception 管线**（没有 LLM extra_items/relations）。
- 确认依据：lead 2026-12-18 对三项口径的回复（全部同意）。

---

## 2. 25 类消费矩阵（taxonomy v2 + 本次修复后）

`heat` = `_is_heat`；`reagent` = `_is_reagent`；`comb` = `_is_combustible`；
`looks` = `_looks_like_reagent_container`。只列 25 个 ChemEq25 runtime labels。

| label | canonical | category | heat | reagent | comb | looks |
|---|---|---|---:|---:|---:|---:|
| beaker | 烧杯 | 玻璃与塑料器皿 | | | | |
| buchner_funnel | 布氏漏斗 | 玻璃与塑料器皿 | | | | |
| burette_stand | 滴定台 | 通用工具与耗材 | | | | |
| calorimeter | 量热计 | 称量与测量 | | | | |
| conical_flask | 锥形瓶 | 玻璃与塑料器皿 | | | | |
| funnel | 漏斗 | 玻璃与塑料器皿 | | | | |
| glass_rod | 玻璃棒 | 玻璃与塑料器皿 | | | | |
| measuring_cylinder | 量筒 | 玻璃与塑料器皿 | | | | |
| mechanical_balance | 机械天平 | 称量与测量 | | | | |
| **nessler_reagent_bottle** | **奈斯勒试剂瓶** | 玻璃与塑料器皿 | | **Y** | | **Y** |
| pipette | 移液管 | 玻璃与塑料器皿 | | | | |
| mortar_pestle | 研钵 | 通用工具与耗材 | | | | |
| precision_balance | 精密天平 | 称量与测量 | | | | |
| **reagent_bottle** | **未确认试剂** | **试剂** | | **Y** | | **Y** |
| round_bottom_flask | 圆底烧瓶 | 玻璃与塑料器皿 | | | | |
| round_bottom_flask_2_neck | 圆底烧瓶 | 玻璃与塑料器皿 | | | | |
| round_bottom_flask_3_neck | 圆底烧瓶 | 玻璃与塑料器皿 | | | | |
| separatory_funnel | 分液漏斗 | 玻璃与塑料器皿 | | | | |
| **alcohol_lamp** | **酒精灯** | **加热与温控** | **Y** | | | |
| test_tube_holder | 试管夹 | 通用工具与耗材 | | | | |
| test_tube | 试管 | 玻璃与塑料器皿 | | | | |
| volumetric_flask | 容量瓶 | 玻璃与塑料器皿 | | | | |
| volumetric_pipette | 移液管 | 玻璃与塑料器皿 | | | | |
| wash_bottle | 洗瓶 | 玻璃与塑料器皿 | | | | |
| weighing_bottle | 称量瓶 | 玻璃与塑料器皿 | | | | |

合计：heat 1 类（alcohol_lamp），reagent 2 类（修复后 nessler+reagent_bottle），
combustible 0 类，looks 2 类（修复前为 3 类，容量瓶已剔除）。

`evaluate_risk` 纯 YOLO-fact 回放：

| 数据 | 图数 | 有 finding 图数 | finding |
|---|---:|---:|---|
| DS-A 19 张 EHS `combined_union` final | 19 | 0 | 0（阈值后的框里没有 alcohol_lamp / 试剂瓶） |
| 本组 75 张 combined final | 75 | 5 | 6 条 `RR-REAGENT-LABEL-001` uncertain（0 confirmed）；修复前 3 条全部来自 reagent_bottle；修复后新增 3 条来自奈斯勒试剂瓶。confidence 0.296–0.49 |

即：**taxonomy 修好后，检测层仍没有把器皿类变成风险证据**。纯 YOLO fact 只有"试剂瓶存在"带来
uncertain label 候选；EHS 19 张保持 0 finding；没有新增 confirmed 风险。

---

## 3. 重点类口径（逐项）

### 3.1 `alcohol_lamp`（酒精灯）— 只能作 heat 候选，active 必须未知

- 映射后 `name=酒精灯`、`category=加热与温控`，`_is_heat(row)` 为 **True**（name 和 category 都命中；
  不需要改规则）。`_heat_active(row)` 为 **None**：YOLO 类名不能说明当前是否点燃/工作。
- 单独只有该 item 时 `evaluate_risk` 返回 **[]**。只有结构化/VLM 补 `active=true`（安全事实）
  且同时存在候选燃料、关系、身份/危害等才进入已有 `RR-FLAMMABLE-HEAT-001` 的 confirmed 路径；
  否则最多 uncertain。**不把 alcohol_lamp 自动当 active。**
- 与 base90 的 `hot_plate`/`heating_mantle` 等不同，ChemEq25 只贡献这一种加热器候选。

### 3.2 `reagent_bottle`（未确认试剂）— 已有 uncertain 标签候选

- `src/lab_items.py` 的 `reagent_container_labels` 特殊分支**仍在 taxonomy 之前生效**：
  它变成 `name=未确认试剂, category=试剂, evidence=YOLO 检测到试剂容器（reagent_bottle）`。
  `_is_reagent` **True**；`_looks_like_reagent_container` True。
- 纯 YOLO fact 回放：它产生 `RR-REAGENT-LABEL-001` uncertain（`label_text` 空、
  `label_source=yolo` 非可信专用预检查 → uncertain）。`add_label` 对名称含「未确认」的容器明确
  把 confirmed 降级为 uncertain（`risk_rules.py:1599-1605`），所以没有 OCR/登记表/人工身份时
  **不会 confirmed**；给有效逐容器 label precheck 后能否 confirmed 仍受身份门槛约束。
- 没有修改该特殊分支，也未放宽任何门槛。

### 3.3 `nessler_reagent_bottle`（奈斯勒试剂瓶）— 本次安全修复后成为候选

- 修复前：映射为 `奈斯勒试剂瓶 / 玻璃与塑料器皿`，`_is_reagent=False`（只有 looks=True）；
  纯 YOLO fact 回放 **0 finding**。即使挂了 reagent_check，也只是因为 looks 把它升为 is_reagent，语义不完整。
- 修复后：`_is_reagent` 增加**名称后缀**识别（`试剂瓶/试剂容器/reagent bottle/reagent container`），
  本项为 True；纯 YOLO fact 回放产生 1 条 `RR-REAGENT-LABEL-001` **uncertain**（非 confirmed）。
- **仅候选试剂容器**：不验证化学身份、不设定 hazard_class、不提升 is_heat；需要有标签/OCR/登记表等
  结构化事实才能进一步。lead 已确认该口径。

### 3.4 `volumetric_flask`（容量瓶）— 误判 bug 已修，不自动成为试剂

- 根因：`_looks_like_reagent_container` 的材质启发式用 `category/kind` 文本找「塑料」，而 taxonomy
  的类别名是「**玻璃与塑料器皿**」；容量瓶名又含“容量”“瓶” → 被误判 true（同函数还命中「试剂柜」）。
  若 VLM 再给容量瓶挂一个 reagent_check，`_link_reagent_checks` 会设 `is_reagent=True`，可错误
  confirmed 标签风险。
- 修复：在该启发式前对已知玻璃器皿名（烧杯/试管/容量瓶/锥形瓶/圆底烧瓶/培养皿）直接返回 False；
  `_is_reagent` 明确 false；即使喂 stray `label_precheck missing` 也 `evaluate_risk == []`（回归测试）。
- 仍保留「大容量塑料瓶」等原有 heuristic 测试行为（204 条既有 risk rule 测试全过）。
- 残留（非 ChemEq25）：`试剂柜` 仍满足该 looks 函数（因名字含“试剂”），本次未扩大改动；
  如需可另开小修。

### 3.5 `wash_bottle`（洗瓶）— 不自动可燃；仅显式材料事实可升级

- 映射后 `name=洗瓶`, `category=玻璃与塑料器皿`；`_is_combustible=False`,
  `_is_inherently_combustible=False`。洗瓶可能玻璃也可能塑料，**不能仅凭类名当可燃物**。
- lead 已同意：只有结构化事实显式给 `material=塑料/plastic`（或 evidence 明确“塑料洗瓶”等）时，
  `_is_combustible` 才 True；本组回归用 `material=plastic, hazard_class=combustible,
  identity_source=structured_fact` + 燃着的酒精灯 + 20cm 同台面无隔挡，得到
  `flammable_near_heat confirmed high`，证明既有安全路径可用。
- 未实施自动猜测/未新增 `candidate_combustible` 字段（避免把玻璃洗瓶误报；lead 同意本口径）。

### 3.6 `round_bottom_flask` / `_2_neck` / `_3_neck`（圆底烧瓶）— 玻璃器皿，不形成自动 fact

- 三个 runtime label 都映射到 `圆底烧瓶 / 玻璃与塑料器皿`（原有颈部数信息不再在 name/id 中，
  evidence 仍保留 raw label；taxonomy 文件本次未改）。
- `_is_heat=False`、`_is_reagent=False`、`_is_combustible=False`、looks=False；纯 YOLO fact
  `evaluate_risk` **[]**。圆底烧瓶在热源上可能是**正常被加热反应容器**，不能仅凭形态或类别
  判为燃料/风险；需 `being_heated` 等关系事实和 `RR-FLAMMABLE-HEAT-001` 的排除条件，不自动。
- 其余 20 类（天平、量筒、滴定台等）同上：仅作普通 lab_items 事实，目前所有风险谓词均 False。

---

## 4. 本次代码改动（仅 `src/risk_rules.py`）

1. **`_is_reagent`**（约 line 426-447）：在原有 category/kind/is_reagent 判断前，把
   normalise 后的 **name/kind 后缀**为 `试剂瓶`、`试剂容器`、`reagent bottle`、`reagent container`
   的行认作 reagent candidate；仍先执行原有玻璃器皿排除（烧杯/试管/容量瓶/…）。**没有**设置
   `hazard_class`/`is_heat`/`identity_verified`/confidence；仍由已有身份/标签门控决定 uncertain/confirmed。
2. **`_looks_like_reagent_container`**（约 line 470-485）：在材质启发式前，对 `name` 含已知
   玻璃器皿的 rows 直接 False（包括容量瓶），修掉 category「玻璃与塑料器皿」被当作塑料材质的 bug。
   原有 `大容量塑料瓶`/`塑料桶` heuristics 保持。
3. 未改：`src/lab_items.py`、`knowledge/lab_items_taxonomy.json`、`models/…expert_router_chemeq25.json`、
   `src/lab_yolo.py`、阈值 JSON、检测器权重。

建议但本次未做（超出最小安全范围）：给 VLM prompt 增加“洗瓶材质”“是否点燃”等字段抽取强提示，
由结构化事实填 `material/active`；若要更保守，可只在存在材料证据时输出 combustible_candidate。
不要在 YOLO label 层直接硬编码 wash_bottle 可燃/酒精灯 active。

---

## 5. 测试结果

- 新增 `tests/test_chemeq25_risk_consumption.py`：**6 passed**。覆盖：
  1) 25 类矩阵（仅 alcohol_lamp heat；nessler+reagent 2 reagent；combustible 0；looks 2）；
  2) alcohol_lamp heat 候选但 `_heat_active is None`，单独无 finding；
  3) nessler 映射为 reagent candidate，纯 YOLO 只给 uncertain `RR-REAGENT-LABEL-001`；
  4) 容量瓶即便被错误挂 label precheck 也 `[]`（修复前会 confirmed）；
  5) 洗瓶无 material 不算可燃，显式 material=plastic + 热源/关系后才 confirmed；
  6) 三个圆底烧瓶 label 仅玻璃器皿，无 heat/reagent/combustible fact。
- **相关回归**：`pytest tests/test_chemeq25_risk_consumption.py tests/test_risk_rules.py
  tests/test_risk_rules_integration.py tests/test_lab_items.py tests/test_expert_router.py
  tests/test_lab_yolo_runtime.py tests/test_yolo_thresholds.py -q` → **250 passed**。
- **全量回归**：`pytest -q` → **776 passed, 2 xfailed in 30.32s**（2 xfailed 仍是前一任务
  combined expert 审计留下的 strict-xfail：_error 残留 / hard override 专家路径，不是本次新增失败）。
  完整输出见 `pytest_full.txt`。

## 6. 复现命令

```powershell
.\.venv\Scripts\python.exe -W ignore reports\chemeq25_risk_consumption\audit_chemeq25_risk_consumption.py
.\.venv\Scripts\python.exe -m pytest tests\test_chemeq25_risk_consumption.py -q
```
