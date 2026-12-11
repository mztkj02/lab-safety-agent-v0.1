# 集成版风险评测失败原因分析

> 只读分析：未改代码、未运行 API。输入为 `metrics.json`、`comparison.md`、`multi/` 下 43 份报告与 `data/web_labels_test.csv`；并用 `src/evaluate.py` 的相同口径在内存复核。

## 1. 摘要

- 43 个样本中 **17 个存在指标错误**：11 个风险漏报样本、10 个误报样本，二者有 4 个重叠；另有 1 个 PPE 真阳性样本附带 reagent FP。正常样本误报 5/25（20%）。
- 按最早失效层归因：**模型输出侧 9/17**（7 个关键facts缺失/错误 + 2 个schema不可用），**系统逻辑侧 5/17**（身份/合并 2、规则 2、调度 1），**评测口径 3/17**。
- 类别 pattern：`flammable` 与 `food` 都是 0/3；`spill` 的 3 个漏报全部来自障碍物而非液体；`reagent` 召回 3/3 但 FP 6，是当前精度的最大拖累；`PPE` 2 个漏报分别是 schema 与人物事实缺失，4 个 FP 中 3 个是任务上下文/标注口径。
- 结论：下一轮应先补障碍物与食品规则链路，再修 flammable 事实链和试剂预检冲突；单纯调低 confidence 阈值不能解决大多数漏报。

## 2. 失败原因频次

“主因”每个指标错误样本只计 1 个；“提及”=主因+促成因素，可多重计数。OCR/检测缺失均为促成因素，没有单独作为主因。

| 原因 | 主因样本数 | 提及样本数 | 样本 |
| --- | ---: | ---: | --- |
| VLM未输出/输出错误关键facts (`VLM_FACT`) | 7 | 11 | 4031319, synth_confuse_11, synth_flammable_near_heat_02, synth_food_or_drink_03, synth_food_or_drink_04, synth_food_or_drink_05, synth_ppe_missing_03, synth_ppe_missing_05, synth_spill_or_obstruction_02, synth_spill_or_obstruction_04, synth_spill_or_obstruction_05 |
| 规则未命中/误命中 (`RULE`) | 2 | 7 | 8531365, 9243751, synth_confuse_07, synth_confuse_11, synth_flammable_near_heat_02, synth_food_or_drink_03, synth_food_or_drink_04 |
| 阈值/confidence (`CONFIDENCE`) | 0 | 2 | synth_flammable_near_heat_04, synth_food_or_drink_05 |
| OCR/检测缺失 (`OCR_DET`) | 0 | 8 | 4031319, synth_flammable_near_heat_02, synth_flammable_near_heat_03, synth_flammable_near_heat_04, synth_ppe_missing_05, synth_spill_or_obstruction_02, synth_spill_or_obstruction_04, synth_spill_or_obstruction_05 |
| schema/解析 (`SCHEMA`) | 4 | 5 | synth_confuse_11, synth_flammable_near_heat_03, synth_flammable_near_heat_04, synth_food_or_drink_05, synth_ppe_missing_02 |
| 调度/复核降级 (`ORCHESTRATION`) | 1 | 8 | synth_flammable_near_heat_03, synth_flammable_near_heat_04, synth_food_or_drink_05, synth_ppe_missing_02, synth_ppe_missing_03, synth_spill_or_obstruction_02, synth_spill_or_obstruction_04, synth_spill_or_obstruction_05 |
| 评测口径 (`EVAL`) | 3 | 9 | 4031319, 8531365, 9243751, synth_confuse_07, synth_flammable_near_heat_02, synth_flammable_near_heat_04, synth_food_or_drink_04, synth_food_or_drink_05, synth_ppe_missing_05 |

### 模型看不到 vs 系统逻辑漏掉

| 归属 | 样本数 | 样本 |
| --- | ---: | --- |
| 模型感知未产出/产出错误事实 | 7 | 4031319, synth_flammable_near_heat_02, synth_food_or_drink_05, synth_ppe_missing_03, synth_ppe_missing_05, synth_spill_or_obstruction_02, synth_spill_or_obstruction_04 |
| 模型输出schema不可用 | 2 | synth_flammable_near_heat_03, synth_ppe_missing_02 |
| 系统schema/身份/合并 | 2 | synth_confuse_11, synth_flammable_near_heat_04 |
| 系统规则漏命中/误命中 | 2 | synth_food_or_drink_03, synth_food_or_drink_04 |
| 系统调度/复核 | 1 | synth_spill_or_obstruction_05 |
| 评测口径 | 3 | 8531365, 9243751, synth_confuse_07 |

> 这里的“模型看不到”是报告事实层的操作性定义：VLM 没有输出可用关键事实。它不等于证明像素不可见；schema/解析与系统身份关联另列，避免把系统bug误算成模型能力上限。

## 3. 分类别失败模式

| 类别 | TP/FP/FN | 漏报样本 | 误报样本 | 主因概括 |
| --- | --- | --- | --- | --- |
| `flammable_near_heat` | 0/0/3 | synth_flammable_near_heat_02, synth_flammable_near_heat_03, synth_flammable_near_heat_04 | — | 3个全漏：02缺热源/燃料事实，03 JSON截断，04 confidence=0+身份未可信化；02/04被误判为reagent。 |
| `food_or_drink` | 0/0/3 | synth_food_or_drink_03, synth_food_or_drink_04, synth_food_or_drink_05 | — | 03/04杯子已被VLM看到但kind/别名未被规则识别；05连杯子/饮用动作都未输出。 |
| `ppe_missing` | 3/4/2 | synth_ppe_missing_02, synth_ppe_missing_03 | 8531365, 9243751, synth_confuse_07, synth_food_or_drink_05 | 02 schema被判vlm_free_text，03人物/PPE未输出；4个FP中3个是normal任务上下文口径，1个是food05错类。 |
| `reagent_management` | 3/6/0 | — | 4031319, synth_confuse_11, synth_flammable_near_heat_02, synth_flammable_near_heat_04, synth_food_or_drink_04, synth_ppe_missing_05 | 召回满，但6个FP：2个normal、4个其他风险样本的额外positive；冲突覆盖与VLM过度确认是主要系统/模型问题。 |
| `spill_or_obstruction` | 1/0/3 | synth_spill_or_obstruction_02, synth_spill_or_obstruction_04, synth_spill_or_obstruction_05 | — | 液体01成功；02/04/05都是障碍物字段缺失，05还暴露补漏lexical trigger漏调度。 |

## 4. Top 5 最高收益修复点

收益均为保持其他输出不变的静态反事实，未运行 API，不能当作实测提升。

### 1. 让障碍物预检成为独立、必执行的第二遍，而不是依赖词面触发 (`F1`)

**位置**
- [src/agents.py:336-339](<src/agents.py#L336>)：合并提示词中的obstructions字段与示例
- [src/agents.py:525-531](<src/agents.py#L525>)：_missing_precheck_tasks的障碍物lexical trigger
- [src/agents.py:561-565](<src/agents.py#L561>)：obstruction补漏提示词
- [src/agents.py:618-630](<src/agents.py#L618>)：补漏调度条件
- [src/risk_rules.py:1393-1404](<src/risk_rules.py#L1393>)：障碍物规则要求obstructs+path impact

**改法**：对实验室场景始终执行一次obstruction专项预检；提示词加入“纸箱+篮子+推车+凳子+电线/插排+通道”组合示例，并要求每个候选输出obstructs/in_walkway/blocks_path/blocks_exit。generic物品名不能阻断补漏；补漏仍为空时保留uncertain候选而不是静默0候选。

**验证样本**：synth_spill_or_obstruction_02, synth_spill_or_obstruction_04, synth_spill_or_obstruction_05
**护栏样本**：synth_confuse_14, 18471527, 12703057
**预期收益**：静态反事实：若3个FN翻转，spill recall 0.25→1.0，TP 7→10、FN 11→8，Macro F1约0.28→0.40。
**可信度**：high

### 2. 修复flammable的结构化事实链：JSON/confidence重试、危害类别归一化、身份关联 (`F2`)

**位置**
- [src/agents.py:114-124](<src/agents.py#L114>)：缺失/非法confidence被清为0
- [src/agents.py:318-331](<src/agents.py#L318>)：热源、可燃物、relation字段提示词
- [src/agents.py:549-555](<src/agents.py#L549>)：flammable补漏提示词
- [src/lab_items.py:555-567](<src/lab_items.py#L555>)：VLM自报名被canonicalize为inventory身份
- [src/risk_rules.py:74-81](<src/risk_rules.py#L74>)：热源词表
- [src/risk_rules.py:264-269](<src/risk_rules.py#L264>)：hazard_class中英文映射
- [src/risk_rules.py:923-1057](<src/risk_rules.py#L923>)：flammable规则

**改法**：1) JSON截断时做一次定点重试/修复，禁止把截断输出当成功；2) 缺失confidence的heat/fuel/relation必须补字段，不能静默按0进入规则；3) 将易燃液体/可燃物等前缀映射为flammable/combustible，并允许structured_fact的明确可燃物身份；4) 禁止仅凭VLM自报名+登记表命中就把火焰等非容器对象认定为乙醇；5) 对generic heat id与具体fuel id做关系解析。

**验证样本**：synth_flammable_near_heat_03, synth_flammable_near_heat_04, synth_flammable_near_heat_02
**护栏样本**：synth_confuse_09, 7518749, 8851081
**预期收益**：静态反事实：若03/04翻转，flammable recall 0→0.667，Macro F1约0.41；若同时消除04的reagent FP，Macro可到约0.44。
**可信度**：medium-high

### 3. 补齐食品饮料别名与kind归一化，避免“看到了杯子但规则不认” (`F3`)

**位置**
- [src/risk_rules.py:86-93](<src/risk_rules.py#L86>)：FOOD_KINDS/FOOD_NAMES词表
- [src/risk_rules.py:394-404](<src/risk_rules.py#L394>)：_is_food判定
- [src/risk_rules.py:1062-1097](<src/risk_rules.py#L1062>)：RR-FOOD-LAB-001
- [src/agents.py:315-326](<src/agents.py#L315>)：食品饮料必须kind=food/drink/beverage的提示词

**改法**：在FOOD_NAMES加入不锈钢杯子、保温杯、饮料杯、奶茶杯、咖啡杯等；对name/evidence含“饮品/奶茶/咖啡/饮用”且位于实验台的对象做保守canonicalization，或在合并提示词中要求同时输出is_food/is_drink/contains_food_or_drink。保留non_consumable与非实验区排除。

**验证样本**：synth_food_or_drink_03, synth_food_or_drink_04
**护栏样本**：8533087, 8851081, 7518749, synth_confuse_08
**预期收益**：静态反事实：若2个FN翻转，food recall 0→0.667，TP 7→9、FN 11→9，Macro F1约0.28→0.41。
**可信度**：high

### 4. 试剂标签预检做冲突合并与证据门控，压掉6个reagent FP (`F4`)

**位置**
- [src/risk_rules.py:452-491](<src/risk_rules.py#L452>)：_link_reagent_checks按item_id顺序覆盖
- [src/risk_rules.py:1208-1272](<src/risk_rules.py#L1208>)：标签状态确认/冲突逻辑
- [src/agents.py:584-598](<src/agents.py#L584>)：首轮+补漏precheck直接拼接
- [src/lab_items.py:555-567](<src/lab_items.py#L555>)：VLM自报名到inventory的身份升级

**改法**：同一item_id的present/readable与missing/detached/illegible冲突时不得last-wins确认，应保留uncertain或由visible GHS/可读label反证驳回；把GHS象形标志与容器按空间关系关联；对仅由VLM声明、OCR为0且标签区域不可见的missing/illegible增加二次裁剪/复核门槛。修复火焰被登记为乙醇后又被判标签缺失的身份链。

**验证样本**：synth_confuse_11, 4031319, synth_ppe_missing_05, synth_flammable_near_heat_02, synth_flammable_near_heat_04, synth_food_or_drink_04
**护栏样本**：synth_reagent_management_02, synth_reagent_management_04, synth_reagent_management_05, synth_confuse_08, synth_confuse_12
**预期收益**：静态反事实：若6个FP全部消除，reagent precision 0.333→1.0、Macro F1约0.28→0.30、Micro F1约0.40→0.48；其中confuse_11的冲突覆盖是确定性可修，其余需模型/复核配合。
**可信度**：medium

### 5. PPE预检schema归一化+任务上下文门控，同时救回漏报并削减正常误报 (`F5`)

**位置**
- [src/agents.py:133-145](<src/agents.py#L133>)：_precheck_rows把缺check_type的行判为vlm_free_text
- [src/agents.py:341-345](<src/agents.py#L341>)：ppe_precheck提示词
- [src/agents.py:412-420](<src/agents.py#L412>)：PPE行提取
- [src/agents.py:473-487](<src/agents.py#L473>)：人物/PPE补漏触发
- [src/agents.py:538-542](<src/agents.py#L538>)：PPE补漏提示词
- [src/risk_rules.py:134-141](<src/risk_rules.py#L134>)：PPE规则卡
- [src/risk_rules.py:1130-1175](<src/risk_rules.py#L1130>)：PPE规则确认逻辑

**改法**：当行已含visible、face/hands/body_visible和goggles/gloves/coat布尔值但缺check_type/source时，canonicalize为ppe_precheck，而不是直接判vlm_free_text；JSON失败要重试。规则确认前增加任务上下文（化学操作/液体/玻璃器皿需护目镜与手套；纯记录、显微镜观察按标注口径不硬报）。人物可见但ppe_checks为空时强制补查。

**验证样本**：synth_ppe_missing_02, synth_ppe_missing_03, synth_ppe_missing_05, synth_ppe_missing_06, 8851786
**护栏样本**：synth_confuse_07, 8531365, 9243751, 14829613, 6285355, 6627687
**预期收益**：静态反事实：若ppe_missing_02翻转且3个正常PPE FP消除，PPE F1 0.50→0.80，Macro F1约0.28→0.34，正常FPR 20%→8%。
**可信度**：medium-high

## 5. 逐样本分类

 outcome：`TN` 正常正确；`FP` 正常误报；`TN_ABSTAIN/TN_REJECTED` 正常但弃权/驳回；`TP` 风险命中；`FN` 漏报；`FN_FP` 既漏报又错类；`TP_FP` 命中但额外误报。

| 样本 | 金标准 | 结果 | 主因 | 关键证据 | 修复 |
| --- | --- | --- | --- | --- | --- |
| [10419527](<reports/final_risk_eval_integrated/multi/10419527_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [12703057](<reports/final_risk_eval_integrated/multi/12703057_report.json>) | normal | `TN_REJECTED` | — | 仪器行被复制进spills，但reflection_only=true，规则/复核驳回；属虚警被正确拦截。 | — |
| [14829613](<reports/final_risk_eval_integrated/multi/14829613_report.json>) | normal | `TN_ABSTAIN` | — | face_visible/body_visible=false，但goggles/coat=false；规则正确保持uncertain，未计FPR。 | — |
| [18471527](<reports/final_risk_eval_integrated/multi/18471527_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [4031319](<reports/final_risk_eval_integrated/multi/4031319_report.json>) | normal | `FP` | `VLM_FACT` | 金标准为normal；VLM把左侧未确认试剂之一写成label missing且检查完整，规则确认reagent_management。 | F4 |
| [4031524](<reports/final_risk_eval_integrated/multi/4031524_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [6285355](<reports/final_risk_eval_integrated/multi/6285355_report.json>) | normal | `TN_ABSTAIN` | — | face_visible/body_visible=false，规则正确保持uncertain；手套true，未计FPR。 | — |
| [6627687](<reports/final_risk_eval_integrated/multi/6627687_report.json>) | normal | `TN_ABSTAIN` | — | PPE行check_type=invalid/source=vlm_free_text，规则保持uncertain；未计FPR。 | — |
| [7230876](<reports/final_risk_eval_integrated/multi/7230876_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [7518749](<reports/final_risk_eval_integrated/multi/7518749_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [8442029](<reports/final_risk_eval_integrated/multi/8442029_report.json>) | normal | `TN_REJECTED` | — | 两条空spill观测confidence=0且reflection_only=true，均被驳回；rejected按类型去重只计1。 | — |
| [8531365](<reports/final_risk_eval_integrated/multi/8531365_report.json>) | normal | `FP` | `EVAL` | 金标准为normal（台前记录数据）；PPE事实coat=true、goggles=false、gloves=false。 | F5 |
| [8533087](<reports/final_risk_eval_integrated/multi/8533087_report.json>) | normal | `TN_REJECTED` | — | 空spill观测被驳回；属虚警被正确拦截。 | — |
| [8851081](<reports/final_risk_eval_integrated/multi/8851081_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [8851786](<reports/final_risk_eval_integrated/multi/8851786_report.json>) | ppe_missing | `TP` | — | 金标准风险类型进入positive，未产生额外positive。 | — |
| [9243372](<reports/final_risk_eval_integrated/multi/9243372_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [9243559](<reports/final_risk_eval_integrated/multi/9243559_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [9243751](<reports/final_risk_eval_integrated/multi/9243751_report.json>) | normal | `FP` | `EVAL` | 金标准为normal（共同观察显微镜、均戴手套）；PPE事实gloves=true、goggles=false。 | F5 |
| [synth_confuse_04](<reports/final_risk_eval_integrated/multi/synth_confuse_04_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [synth_confuse_07](<reports/final_risk_eval_integrated/multi/synth_confuse_07_report.json>) | normal | `FP` | `EVAL` | 金标准为normal，强调护目镜正确佩戴；PPE事实goggles=true、gloves=false、coat=true。 | F5 |
| [synth_confuse_08](<reports/final_risk_eval_integrated/multi/synth_confuse_08_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [synth_confuse_09](<reports/final_risk_eval_integrated/multi/synth_confuse_09_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [synth_confuse_10](<reports/final_risk_eval_integrated/multi/synth_confuse_10_report.json>) | normal | `TN_REJECTED` | — | VLM把反光带描述为湿地面，但spill事实reflection_only=true，规则/复核驳回。 | — |
| [synth_confuse_11](<reports/final_risk_eval_integrated/multi/synth_confuse_11_report.json>) | normal | `FP` | `SCHEMA` | 同一item_id先出现label_status=present，后出现missing；_link_reagent_checks顺序覆盖，后者胜出。 | F4 |
| [synth_confuse_12](<reports/final_risk_eval_integrated/multi/synth_confuse_12_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [synth_confuse_14](<reports/final_risk_eval_integrated/multi/synth_confuse_14_report.json>) | normal | `TN` | — | 金标准normal，未产生positive/abstain/rejected。 | — |
| [synth_flammable_near_heat_02](<reports/final_risk_eval_integrated/multi/synth_flammable_near_heat_02_report.json>) | flammable_near_heat | `FN_FP` | `VLM_FACT` | 金标准要求识别点燃酒精灯、敞口乙醇瓶与纸巾的近距离关系。 | F2, F4 |
| [synth_flammable_near_heat_03](<reports/final_risk_eval_integrated/multi/synth_flammable_near_heat_03_report.json>) | flammable_near_heat | `FN` | `SCHEMA` | lab_items_note明确记录视觉模型物品识别失败：无法从模型返回中解析JSON，输出在items中途截断。 | F2 |
| [synth_flammable_near_heat_04](<reports/final_risk_eval_integrated/multi/synth_flammable_near_heat_04_report.json>) | flammable_near_heat | `FN_FP_ABSTAIN` | `SCHEMA` | 补漏后已有ethanol_burner、flammable_liquid和10cm/directly_adjacent relation，但两项confidence缺失被_sanitize_row清为0。 | F2, F4 |
| [synth_food_or_drink_03](<reports/final_risk_eval_integrated/multi/synth_food_or_drink_03_report.json>) | food_or_drink | `FN` | `RULE` | VLM已看到不锈钢杯子（0.99，金属材质、带盖子和手柄），但category/kind均为其他仪器。 | F3 |
| [synth_food_or_drink_04](<reports/final_risk_eval_integrated/multi/synth_food_or_drink_04_report.json>) | food_or_drink | `FN_FP` | `RULE` | VLM已看到饮料杯（0.99），evidence明确写内有珍珠奶茶饮品，但category/kind仍为其他仪器。 | F3, F4 |
| [synth_food_or_drink_05](<reports/final_risk_eval_integrated/multi/synth_food_or_drink_05_report.json>) | food_or_drink | `FN_FP_ABSTAIN` | `VLM_FACT` | 金标准包含女生举杯饮用；facts只有生物安全柜、磁力搅拌加热板、烧杯、未确认试剂和1人PPE，无杯子/饮用动作。 | F3, F5 |
| [synth_ppe_missing_02](<reports/final_risk_eval_integrated/multi/synth_ppe_missing_02_report.json>) | ppe_missing | `FN_ABSTAIN` | `SCHEMA` | 两条PPE记录已包含visible=true、face/hands/body_visible=true且goggles/gloves/coat=false，但check_type=invalid、source=vlm_free_text。 | F5 |
| [synth_ppe_missing_03](<reports/final_risk_eval_integrated/multi/synth_ppe_missing_03_report.json>) | ppe_missing | `FN` | `VLM_FACT` | facts只有试管和烧瓶，ppe_checks=[]，完全没有输出人物或身体部位。 | F5 |
| [synth_ppe_missing_05](<reports/final_risk_eval_integrated/multi/synth_ppe_missing_05_report.json>) | ppe_missing | `TP_FP` | `VLM_FACT` | PPE正确confirmed，但VLM把设备顶部未确认试剂写成label illegible且label_check_complete=true，额外确认reagent_management。 | F4, F5 |
| [synth_ppe_missing_06](<reports/final_risk_eval_integrated/multi/synth_ppe_missing_06_report.json>) | ppe_missing | `TP_ABSTAIN` | — | PPE正确confirmed；额外reagent因label_check_complete=false保持uncertain，不计FP。 | — |
| [synth_reagent_management_02](<reports/final_risk_eval_integrated/multi/synth_reagent_management_02_report.json>) | reagent_management | `TP` | — | 金标准风险类型进入positive，未产生额外positive。 | — |
| [synth_reagent_management_04](<reports/final_risk_eval_integrated/multi/synth_reagent_management_04_report.json>) | reagent_management | `TP` | — | 金标准风险类型进入positive，未产生额外positive。 | — |
| [synth_reagent_management_05](<reports/final_risk_eval_integrated/multi/synth_reagent_management_05_report.json>) | reagent_management | `TP` | — | 金标准风险类型进入positive，未产生额外positive。 | — |
| [synth_spill_or_obstruction_01](<reports/final_risk_eval_integrated/multi/synth_spill_or_obstruction_01_report.json>) | spill_or_obstruction | `TP` | — | 金标准风险类型进入positive，未产生额外positive。 | — |
| [synth_spill_or_obstruction_02](<reports/final_risk_eval_integrated/multi/synth_spill_or_obstruction_02_report.json>) | spill_or_obstruction | `FN` | `VLM_FACT` | VLM看到纸箱与塑料篮子，但obstructions=[]；已执行obstruction补漏仍为空。 | F1 |
| [synth_spill_or_obstruction_04](<reports/final_risk_eval_integrated/multi/synth_spill_or_obstruction_04_report.json>) | spill_or_obstruction | `FN` | `VLM_FACT` | facts仅1条电源线（椅子下方），obstructions=[]；已执行obstruction补漏仍为空。 | F1 |
| [synth_spill_or_obstruction_05](<reports/final_risk_eval_integrated/multi/synth_spill_or_obstruction_05_report.json>) | spill_or_obstruction | `FN` | `ORCHESTRATION` | VLM只输出3个其他仪器（含黑色箱子堆叠），没有通道/推车/凳子等有效词，也没有obstructions。 | F1 |

## 6. 评测口径与解释边界

- 当前为sample-level多标签评测，金标准每行只有一个risk_type；系统可输出多个positive，额外合理风险也计FP。
- uncertain只计abstain，不计positive；rejected不计FP，只计入rejected_findings。
- rejected_findings按“样本×risk_type”去重，不是原始finding行数；8442029两条spill rejected只计1。
- 正常FPR分母为25个normal样本，uncertain/rejected不算误报。
- 每类support仅3~5，单样本翻转会使该类recall变动25~33个百分点；Top5收益为静态反事实，未重新运行API。

### 关键证据索引

- 总体指标：[metrics.json](<reports/final_risk_eval_integrated/metrics.json>)、[comparison.md](<reports/final_risk_eval_integrated/comparison.md>)。
- 评测状态处理：[src/evaluate.py:41-44](<src/evaluate.py#L41>)、[src/evaluate.py:102-135](<src/evaluate.py#L102>)、[src/evaluate.py:269-299](<src/evaluate.py#L269>)。
- 确定性规则与置信门：[src/risk_rules.py:35-43](<src/risk_rules.py#L35>)、[src/risk_rules.py:62-73](<src/risk_rules.py#L62>)。
- 合并感知与补漏调度：[src/agents.py:296-360](<src/agents.py#L296>)、[src/agents.py:473-565](<src/agents.py#L473>)、[src/agents.py:600-630](<src/agents.py#L600>)。
- 金标准标签：[data/web_labels_test.csv](<data/web_labels_test.csv>)。

完整机器可读结果见 [failure_analysis.json](<reports/final_risk_eval_integrated/failure_analysis.json>)。
