# r896 第三波补漏 · 实验室模块逐行代码审计（W3-LAB）

- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 方式：read 按行号顺序分段通读（每次 200–400 行），可疑处用 D:\XHHinfo\tmp 下只读探针做最小复现；未改 app/src/ui/tests，未联网调模型，未打印 .env/key，未 commit，未删数据。
- 范围：12 个文件，**2270/2270 行**，未覆盖 0 行。
- 结论：**19 条**，P0=2 / P1=8 / P2=9；类别 BUG=12 / DESIGN=4 / MISSING=2 / SECURITY=1。
- r883 对照：旧 `AUDIT_CODE_r883.md/.json` 未覆盖这 12 个文件，无「r883 仍存在」重复项。

## 最重的三条

1. **W3-LAB-01（P0）** 中文别名字串匹配把「无水硫酸铜」确认成「硫酸」、「丙酮酸」确认成「丙酮」，试剂身份直接错。
2. **W3-LAB-02（P0）** VLM 自报一个库存里有的名字 + 证据里任意一个「瓶」字就 `source=inventory` 确认，并用库存名伪造 `label_text`；模型猜的试剂被当成登记表确认。
3. **W3-LAB-04（P1）** `prelabel_clean` 第一遍按默认 0.55 面积上限先丢大框，person 的 0.9 放宽永远不生效，大 person 框进不了预标注。

## 总表

| ID | 级别 | 类别 | 问题 | 位置 |
| --- | --- | --- | --- | --- |
| W3-LAB-01 | P0 | BUG | 中文别名按子串命中：无水硫酸铜被确认成硫酸，丙酮酸被确认成丙酮，乙醇胺被确认成乙醇 | src/lab_items.py:75-77, 480-482, 514-517 |
| W3-LAB-02 | P0 | BUG | VLM 自报名 + 任意一个含「瓶」的证据 + 库存名命中就确认试剂，且把 label_text 伪造成库存名 | src/lab_items.py:60-66, 590-607 |
| W3-LAB-03 | P1 | BUG | 跨帧试剂按几何合并时旧名保留、source 却升级为 ocr_label，label_text 混入两个不同试剂名 | src/lab_items.py:187-191, 695-730, 797 |
| W3-LAB-04 | P1 | BUG | prelabel_clean 第一遍按默认 max_area=0.55 已经丢框，person 专用的 0.9 放宽永远不生效 | src/prelabel_clean.py:47-51, 55-58 |
| W3-LAB-05 | P1 | BUG | classify_labware 的 in_experiment 参数从未参与判断：in_experiment=False 的烧杯/试管也一律按实验器皿豁免 | src/labware_label_policy.py:26-36 |
| W3-LAB-06 | P1 | BUG | _named_match 反向包含仍在：「水」命中「双氧水」规则，「乙醇胺」被当作「乙醇」 | src/reagent_rules.py:52-59 |
| W3-LAB-07 | P1 | MISSING | 用户库存里新增的试剂永远无法确认：OCR/VLM 确认链路只认内置 15 个试剂词表 | src/lab_items.py:419-428, 476-483, 514-517, 590-607 |
| W3-LAB-08 | P1 | BUG | 风险覆盖策略把 5 个已注册传感器融合类型全判成 unmapped：标 coverage_gap、禁自动判定、强制人审 | src/risk_coverage_policy.py:28-35, 52-68 |
| W3-LAB-09 | P1 | DESIGN | has_goggles 只要全图任意一个 goggles 框就否决 PPE 缺失：桌上闲置护目镜也能让高危实验的 ppe_missing 被降级 | src/ppe_zoom.py:68-96（调用 src/pipeline.py:500-518） |
| W3-LAB-10 | P1 | BUG | OCR 置信度没有下限：0.11 分的文本仍以 ocr_label 来源确认试剂，违背「标签不清不确认」 | src/lab_items.py:506-545（重点 536） |
| W3-LAB-11 | P2 | BUG | merge_frame_states 只按 phase 聚合：同帧两个 Homo 容器被并成一个，frames_seen=2 但 source_images 只有 1 个 | src/chemical_phase.py:79-94 |
| W3-LAB-12 | P2 | BUG | KnowledgeBase.ensure_built 只监控 6 个来源中的 3 个，规则/dev 标注/视觉模型更新后继续读旧库 | src/knowledge_base.py:252-265 |
| W3-LAB-13 | P2 | BUG | ppe_zoom 模块文档写「默认 true」，enabled() 实际默认关闭：操作者放任配置时头部复核根本不跑 | src/ppe_zoom.py:9-11, 30-43 |
| W3-LAB-14 | P2 | BUG | chemical_phase 的 available 只看权重文件是否存在；加载/推理错误被吞成 []，报告仍写 chemical_phase_recognition=true | src/chemical_phase.py:22-24, 44-52（另 30-42） |
| W3-LAB-15 | P2 | DESIGN | PPE 豁免函数接受 policy 参数但从不读取：传入自定义 policy 或改 JSON 都不影响豁免行为 | src/ppe_exemption_policy.py:21-25, 38-67, 75-113 |
| W3-LAB-16 | P2 | DESIGN | visual_risk_types 对空列表/全非法配置静默回退到全部 7 个视觉类型：想关掉反而全开 | src/risk_registry.py:47-56 |
| W3-LAB-17 | P2 | DESIGN | 跟踪事件「进入限制区域/区域停留」被统一映射成 spill_or_obstruction，用户看到的风险名会是「洒漏或通道阻塞」 | src/risk_registry.py:30-36 |
| W3-LAB-18 | P2 | SECURITY | 头部裁剪图落在共享固定临时目录且从不清理：人脸图长期残留、同名 stem 互相覆盖 | src/ppe_zoom.py:130-135（调用 src/pipeline.py:448-453） |
| W3-LAB-19 | P2 | MISSING | prelabel_clean 只对 person 放宽，不按文档放宽 lab coat；满框白大褂仍被 0.55 面积上限丢掉 | src/prelabel_clean.py:8-12, 55-58 |

## 详情

### W3-LAB-01 · P0 · BUG — 中文别名按子串命中：无水硫酸铜被确认成硫酸，丙酮酸被确认成丙酮，乙醇胺被确认成乙醇

- **位置**：`src/lab_items.py:75-77, 480-482, 514-517`
- **证据原文**：line 75-77: `if re.search(r"[\u4e00-\u9fff]", alias): return alias in text`；line 514-517: OCR text 对每个 reagent 的 name/aliases 调 `_alias_hit(text, alias)`，命中就 append 已确认的 LabItem；line 480-482 的 `_canonical_reagent` 同样用 `alias in name` 兜底。
- **触发条件**：OCR 文本或 VLM name 是含已注册别名但不是该物质的更长化学名：所读标签「无水硫酸铜 CuSO4」、VLM name「丙酮酸」「乙醇胺」。
- **影响**：最小复现：OCR 文本「无水硫酸铜 CuSO4」被 `_ocr_reagents` 返回为 name=硫酸/source=ocr_label/confidence=0.96；`_canonical_reagent("丙酮酸")` 返回丙酮，`_canonical_reagent("乙醇胺")` 返回乙醇。试剂身份错误，后续易燃/不相容/危害结论与建议全部可能对错物质；直接违反「试剂绝不猜」。
- **修法**：中文别名改为整名/批准同义词精确匹配，不得把「更长的另一个化学名」当命中。只允许经白名单的形态前缀/后缀（如无水、溶液、浓度、纯度）剥离；最长匹配仍冲突时 fail-closed 为未确认试剂。
- **测试建议**：单测 `_alias_hit("无水硫酸铜","硫酸") is False`；实际 `_ocr_reagents` 对「无水硫酸铜 CuSO4」返回未确认试剂；`_canonical_reagent` 对丙酮酸/乙醇胺返回 None；无水乙醇、乙醇（95%）、稀盐酸仍可命中。
- **信心**：高（已最小复现）
- **最小复现**：D:\XHHinfo\tmp\w3_lab_probe_effects.py: OCR '无水硫酸铜 CuSO4' -> [('硫酸','ocr_label',0.96,...)]
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-02 · P0 · BUG — VLM 自报名 + 任意一个含「瓶」的证据 + 库存名命中就确认试剂，且把 label_text 伪造成库存名

- **位置**：`src/lab_items.py:60-66, 590-607`
- **证据原文**：line 595: `if reagent and inv and _reagent_observation_visible(row):` → `name = reagent["name"]; category = "试剂"; source = "inventory"`；line 60-66 的可见性仅要求 evidence/location 里出现「瓶/容器/桶/烧瓶/试剂/溶剂」等词；line 600-601: `if not label_text: label_text = str(inv.get("name") or "")`。
- **触发条件**：VLM 猜一个库存里有的试剂名，同时 evidence 含「瓶」等通用词（几乎所有试剂瓶都满足），OCR 没读到标签或没启用。例：{"name":"乙醇","category":"试剂","confidence":0.91,"evidence":"台面上有一个透明玻璃瓶","label_text":""}，库存含乙醇。
- **影响**：最小复现：`_vlm_items` 返回 `('乙醇','inventory','item_001','乙醇','',0.91)`。也就是说注释 line 593 所称的「登记表命中之外还必须有容器或可读标签证据」被一个泛泛的容器词满足，模型猜测直接变成 inventory 确认；label_text 在没有任何 OCR 的情况下被填成「乙醇」，之后出现在报告证据与 scene_text 中。下游 prompt 会把乙醇列在「试剂（标签/登记表确认）」。
- **修法**：确认只能来自与 VLM 自报名独立的证据：本地 OCR 的标签匹配，或用户/人工对具体实例的确认（不可用 VLM name 去反查库存后自称命中）。仅凭容器线索必须保持「未确认试剂」。不要用库存名回填 label_text；如需记录登记名，另设 inventory_name 字段。
- **测试建议**：FakeLLM 返回乙醇、evidence=「透明玻璃瓶」、label_text=""、库存有乙醇，且 OCR 关闭：必须得到未确认试剂/vlm_unconfirmed；同一输入但 label_text 明确可读且与库存一致仍须 OCR 独立复核。断言 label_text 不被库存名填充。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_more.py G: [('乙醇','inventory','item_001','乙醇','',0.91)]; visible(container only)=True
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-03 · P1 · BUG — 跨帧试剂按几何合并时旧名保留、source 却升级为 ocr_label，label_text 混入两个不同试剂名

- **位置**：`src/lab_items.py:187-191, 695-730, 797`
- **证据原文**：line 189-190: `if _item_category(a) == "试剂": return True`（所有试剂互相 compatible）；line 699-703: `if new_source in trusted_sources: old["source"] = new_source`；line 705-710 只有在 `old.get("name") == "未确认试剂"` 时才改 name；line 711-712 无条件 `_join_text` label_text；line 797 合并就是 `_merge_dict_rows(old, row)`。
- **触发条件**：同一瓶的多帧识别给出不同试剂名：帧1 VLM/库存说乙醇，帧2 OCR 读到丙酮（或反向），两框 IoU 高。
- **影响**：最小复现 `merge_frame_items` 输出 `('乙醇', 'ocr_label', '乙醇；丙酮', ['f1.jpg','f2.jpg'])`：名字还是乙醇，但来源被写成 ocr_label，label_text 同时包含乙醇和丙酮。报告向用户呈现错误的名称-来源绑定，OCR 的纠正被旧 VLM 名否决，证据互相矛盾。
- **修法**：试剂合并不能只看同 category。只在 name 相同、或一方是「未确认试剂」时合并；OCR 与 VLM/库存冲突时应让 OCR 覆盖 name（并清掉冲突 evidence）或保留两条并标人审冲突。source 的升级必须与 name 的更新同源。
- **测试建议**：两帧同框，LabItem(乙醇, source=inventory) 与 LabItem(丙酮, source=ocr_label) 经 merge_frame_items 后不得产出 name=乙醇且 source=ocr_label 的行；应二选一且无冲突 label_text，或标冲突。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_more.py I: [('乙醇','ocr_label','乙醇；丙酮',['f1.jpg','f2.jpg'])]
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-04 · P1 · BUG — prelabel_clean 第一遍按默认 max_area=0.55 已经丢框，person 专用的 0.9 放宽永远不生效

- **位置**：`src/prelabel_clean.py:47-51, 55-58`
- **证据原文**：line 49: `if area_ratio < min_area or area_ratio > max_area: continue`（此时还没分组）；之后 line 56: `cls_max_area = 0.9 if cls == "person" else max_area`；line 57: `cls_max = 6 if cls == "person" else per_class_max`；line 60-61 第二次才用 cls 阈值筛选。
- **触发条件**：默认参数下 person 框面积占比大于 0.55（近距离/半身人像，正是模块注释说 COCO 补 person 是因为「人是头部复核入口」的场景）；或调用方把 min_area 调大后小 person 同样先被默认值筛掉。
- **影响**：最小复现：`clean([(0,0,600,1000,.9,'person')],1000,1000)` 返回 []，面积 0.50 的 person 才保留。大 person 框进入不了预标注，头部复核入口缺失；prelabel_dataset.py:349-354 特意用 COCO person 补检人，但输出被本函数提前过滤。
- **修法**：删掉开头按默认阈值的预过滤，先按 class 分组后再统一用该类的 min/max 过滤（或预过滤也用类特定阈值）。保证 person 0.01–0.9 的放宽真正生效。
- **测试建议**：面积 0.60/0.70 的 person 保留；面积 0.95、0.005 的 person 丢弃；两个 person IoU .55 可共存（因 cls_iou=.6），其它类按默认。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_effects.py B: person .60 -> []; person .50 -> kept
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-05 · P1 · BUG — classify_labware 的 in_experiment 参数从未参与判断：in_experiment=False 的烧杯/试管也一律按实验器皿豁免

- **位置**：`src/labware_label_policy.py:26-36`
- **证据原文**：签名 line 26 接受 `in_experiment: Any = None`，但 line 34-36 只有 `if vt in exp:` 就直接 `exempt_no_risk`；全函数没有读取 in_experiment，输出仅把它原样记录。
- **触发条件**：任何配置明确标为 in_experiment=False 的 beaker/vial/test_tube（实际是存放试剂的容器）且标签 missing、clearly_visible。
- **影响**：最小复现：`classify_labware("beaker", in_experiment=False, label_state="missing", label_visibility="clearly_visible")` 与 True/None/乱填字符串全部返回 exempt_no_risk。存储中的烧杯无标签也被豁免，与模块 docstring 及配置 rule 的「仅 in-experiment glassware 豁免、storage container 要 risk」相反。
- **修法**：`exempt_no_risk` 必须同时要求 `in_experiment is True`；in_experiment 为 False/None/非布尔时不能按器皿类型直接豁免，应进入 storage 标签判断或 human_review。记录 decision 时写明 in_experiment 缺失导致 human_review 的原因。
- **测试建议**：参数化 in_experiment ∈ {True,False,None,"false"} × 实验器皿类型；只有 True 得 exempt_no_risk；False/None 至少 human_review，不能无风险。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_effects.py C: in_experiment=False/True/None/乱填 -> 全 exempt_no_risk
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-06 · P1 · BUG — _named_match 反向包含仍在：「水」命中「双氧水」规则，「乙醇胺」被当作「乙醇」

- **位置**：`src/reagent_rules.py:52-59`
- **证据原文**：line 58: `if len(key) >= 2 and (key in name or name in key): return True`；docstring line 46-50 明确写短关键词（如「水」）只认完全相等、早前修复过「水」被双氧水误配的问题，但 `name in key` 让单字 item 名仍能匹配长关键词。
- **触发条件**：登记表中有「水」+「丙酮」，或「乙醇胺」+「硝酸」。keywords=['双氧水',...] 长度≥2，name='水' 被包含 → 命中 H2O2+丙酮 / H2O2+乙醚 的 named pair；'乙醇胺' 含 '乙醇' → 命中 硝酸+乙醇。
- **影响**：最小复现：`check_incompatibility([水,丙酮])` 返回 `(['水','丙酮'],'high','named', mechanism='生成过氧化物')`，把水当成双氧水给出爆炸性过氧化物高风险；`([硝酸,乙醇胺],'high','named')` 同样误报。误报会盖过 category 兜底并给出错误机理/处置。
- **修法**：去掉 `name in key`（或只在 name 本身是审批过的同义词且不是更短泛称时允许）；匹配规则：`name == key` 或 `len(key) >= 2 and key in name`。配套剥离已知形态词，不要用单字物质名做包含。
- **测试建议**：水+丙酮不得出 named 高风险（可留 category 结果）；乙醇胺+硝酸不得出乙醇 named pair；水+钠、双氧水+丙酮、无水乙醇+硝酸仍正确命中。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_effects.py D: [(['水','丙酮'],'high','named','生成过氧化物',...)]; ethanolamine+nitric: [(['硝酸','乙醇胺'],'high','named')]
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-07 · P1 · MISSING — 用户库存里新增的试剂永远无法确认：OCR/VLM 确认链路只认内置 15 个试剂词表

- **位置**：`src/lab_items.py:419-428, 476-483, 514-517, 590-607`
- **证据原文**：line 419-428 的 `_reagent_map` 只从 `self.reagents`（taxonomy）构建；`_canonical_reagent` 只遍历 `self.reagents`；`_ocr_reagents` 的匹配集合也只来自 `self.reagents`；line 592: `inv = self._inventory_match(reagent["name"], ...) if reagent else None`，taxonomy 里没有的名字 `reagent` 为 None，压根不查 inventory。
- **触发条件**：用户往 memory/lab_inventory.json 添加一个内置 taxonomy 没有的试剂，例如乙腈/acetonitrile；VLM 正确输出名称「乙腈」、label_text 清晰，或 OCR 读到乙腈。
- **影响**：最小复现：自定义库存 {乙腈, acetonitrile}，VLM 输出 name=乙腈/category=试剂/清晰标签 → 结果 `('未确认试剂','vlm_unconfirmed','','试剂名称未经 OCR 标签或登记表确认')`；OCR 路径同样不在 self.reagents 中，永远匹配不到。文档承诺的「人工登记表命中才能确认」对新登记试剂完全不成立，库存功能被词表卡死。
- **修法**：把 inventory 的 name/aliases 并入可确认试剂映射（或把 inventory 作为词表扩展/替换），taxonomy 与 inventory 取并集；OCR 匹配集合也要加 inventory aliases、优先级明确。保留 item_id 来源。
- **测试建议**：临时 inventory 写乙腈（不在 taxonomy）→ VLM 输出乙腈时能确认且 source=inventory/item_id 正确；OCR 文本 acetonitrile 也能确认；未在 inventory/taxonomy 中的名字仍不确认。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_more.py H: ('乙腈' -> 未确认试剂, vlm_unconfirmed)
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-08 · P1 · BUG — 风险覆盖策略把 5 个已注册传感器融合类型全判成 unmapped：标 coverage_gap、禁自动判定、强制人审

- **位置**：`src/risk_coverage_policy.py:28-35, 52-68`
- **证据原文**：line 31-34: `if isinstance(risk_type,str) and risk_type in types: ... else u = dict(pol.get("unknown_type_behavior", {})); ... known_type=False`；line 55-59: `is_unmapped = status == "unmapped"` → `auto_decision_allowed=False`、`coverage_gap=True`、`needs_human_review=True`。default config `config/risk_coverage_policy_r778.json` 的 types 只有 7 个视觉类型，没有 risk_registry.py:22-28 注册的 gas_exposure/overheating/temperature_rising/sensor_high_alarm/visual_inferred_risk；pipeline.py:171-180 会把 sensor_fusion 的 inferred_risks 追加进同一 findings 列表，server.py:3717 对全部 findings 调用本函数。
- **触发条件**：sensor_fusion 产出已注册的风险 finding，例如 `{"risk_type":"gas_exposure","severity":"high","status":"confirmed"}`，经 /api/analyze 后处理。
- **影响**：最小复现：所有 5 个 registered sensor types 的 coverage_for 都是 status=unmapped/known_type=False；gas_exposure 变成 coverage_status=unmapped、auto_decision_allowed=False、coverage_gap=True、needs_human_review=True，且 coverage_gap_count=1。合法的高等级气体/过热/传感器报警被当成「未注册类型」计入覆盖率缺口，无法走自动判定/告警候选（mainpath 的 auto_gate 要求 auto_decision_allowed is True），统计与文案也错误。
- **修法**：在 coverage policy 的 types 里为所有 risk_registry.ALL_RISK_TYPES 显式给 status 和 auto_positive_allowed（传感器类型可按你的产品口径另行定义，但不能落到 unmapped）；或在应用时只对视觉类型调用。加一个覆盖所有注册类型的契约测试。
- **测试建议**：`for t in risk_registry.ALL_RISK_TYPES: assert coverage_for(t)["known_type"] is True`；gas_exposure 经 apply_coverage_to_findings 后不得 coverage_gap=True；coverage_gap_count 只计真正 coverage_gap 类型。
- **信心**：高（已最小复现 + 调用链已核对）
- **最小复现**：w3_lab_probe_more.py J: gas_exposure unmapped/False/False; gas_exposure finding -> coverage_gap True, auto_decision_allowed False, needs_human_review True, coverage_gap_count 1
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-09 · P1 · DESIGN — has_goggles 只要全图任意一个 goggles 框就否决 PPE 缺失：桌上闲置护目镜也能让高危实验的 ppe_missing 被降级

- **位置**：`src/ppe_zoom.py:68-96（调用 src/pipeline.py:500-518）`
- **证据原文**：line 96: `return any(result.names[int(box.cls)] == "goggles" for box in result.boxes)`，只要全图检到 goggles 就 True，不关联 person、不判断是否佩戴；pipeline.py:503-518 在 `goggles_visible and not goggles_misplaced` 时把所有 confirmed ppe_missing downgrade 为 uncertain；`goggles_misplaced` 仅检查 `{"on_forehead","around_neck","in_hand"}`，没有 `absent`（ppe_zoom.py:144 自身把 absent 当 misplaced）。
- **触发条件**：开启 ppe_zoom；画面中人物未戴护目镜，工作台上放着另一副护目镜被检测到；头部裁剪返回 goggles_position="absent"（或 scan_image unavailable/positions 为空）。
- **影响**：全图出现护目镜被当作「该人戴了护目镜」，confirmed 的 ppe_missing 被统一降级成 uncertain（还需人审）；在 user 标记 high 的唯一 PPE 计数场景里会丢确认风险。头部复核明确说 absent 也救不回来，因为调用方集合漏了它。现有 test_ppe_veto 只测了权重缺失/模型错误，不覆盖「桌面护目镜」。
- **修法**：把护目镜检测作为头部裁剪的辅助而不是全图否决：只有与同一 person 的头部/眼部区域重叠、或头部裁剪中位置为 on_eyes 才可视为佩戴；位置 absent/unknown/unavailable 时保持 ppe_missing，可加注「画面有护目镜但未确认佩戴」；绝不能仅凭全图存在而否决。
- **测试建议**：伪造 YOLO 返回桌面 goggles 框 + 人物；scan_image 返回 position=absent；断言 pipeline 不降级 ppe_missing；同理 position=unknown/unavailable。on_forehead 仍不否决，detected on_eyes 才可。
- **信心**：中高（代码路径与集合已核对，未调用真实权重做视觉复现）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-10 · P1 · BUG — OCR 置信度没有下限：0.11 分的文本仍以 ocr_label 来源确认试剂，违背「标签不清不确认」

- **位置**：`src/lab_items.py:506-545（重点 536）`
- **证据原文**：line 509-510: `if text: blocks.append((box, text, score))`（无 score 阈值）；line 536: `confidence=_clamp_conf(score, 0.8)`；line 538-545 直接 `source="ocr_label"`、`uncertainty=""` 并 append。`render_prompt_block` line 828-829 只显示「试剂（标签/登记表确认）：...」不带 confidence。
- **触发条件**：标签模糊/反光/低分辨率时 RapidOCR 字面命中别名但 score 很低，例如 0.11。
- **影响**：最小复现：fake RapidOCR 返回 [([bbox], '乙醇 ethanol', 0.11)] → `_ocr_reagents` 返回 `[('乙醇',0.11,'ocr_label')]`。低质量 OCR 被当成已确认试剂写进 prompt、scene_text 与 inventory 命中；下游相容性/易燃规则按错误或未经证实的名字执行，用户只看到「标签/登记表确认」。
- **修法**：引入最小 OCR 置信度阈值（可配置，建议与 crop_ocr_reentry 的 min_confidence 同口径，如 0.6）；低于阈值不要输出已确认试剂，可保留为未确认或只在 uncertainty 里写。测试 low score 不产生 ocr_label/item.name 确认。
- **测试建议**：fake OCR score .11/.49/.59 不得确认乙醇；score .9 仍确认；边界 .6 按策略可接受。还要断言 render_prompt_block 在低分时不列在已确认试剂。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_more.py N: [('乙醇',0.11,'ocr_label')]
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-11 · P2 · BUG — merge_frame_states 只按 phase 聚合：同帧两个 Homo 容器被并成一个，frames_seen=2 但 source_images 只有 1 个

- **位置**：`src/chemical_phase.py:79-94`
- **证据原文**：line 86-88: `if phase not in merged: merged[phase] = {**det, ...}`，字典键只有 phase，没有 instance_id/track/bbox；line 91: `row["frames_seen"] = ... + 1`（按检测条数加），line 92-93: `if frame_name not in row["source_images"]`（按帧名去重）。
- **触发条件**：frame_results 同一帧含两个 `{"phase":"Homo","bbox_xyxy":...}`（两个容器同相），或跨帧出现多个同相不同实例。
- **影响**：最小复现：f1 两个 Homo → 合并后只剩一行，bbox 只保留第一个，`frames_seen=2` 而 `source_images=['f1.jpg']`。同相多容器被少算，第二实例的 bbox/证据丢失，报告 process_state_count 与 prompt 都少一个状态；frames_seen 不再表示看过几帧，统计不自洽。
- **修法**：按实例（instance_id/track_id 或对 bbox 做同帧 IoU 匹配）聚合，而非只按 phase；frames_seen 用 `len(source_images)` 或 set(frame_names)。测试同帧两同相、跨帧一实例与跨帧两实例。
- **测试建议**：同帧两个 Homo 应返回 2 行、各自 bbox；跨两帧同一容器相同时仍合并为 1 行且 frames_seen=2；复用同帧名重复检测不得把 frames_seen 算成帧数。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_effects.py E: [{'phase':'Homo','confidence':0.8,'bbox_xyxy':[1,2,3,4],'source_images':['f1.jpg'],'frames_seen':2}]
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-12 · P2 · BUG — KnowledgeBase.ensure_built 只监控 6 个来源中的 3 个，规则/dev 标注/视觉模型更新后继续读旧库

- **位置**：`src/knowledge_base.py:252-265`
- **证据原文**：line 259-260 只遍历 `("data/web_labels_test.csv", "memory/lab_inventory.json", "configs/reagent_compatibility.json")`；而 build 的 meta.sources（115-128）与 payload 还依赖 data/web_labels_dev.csv（line 80）、rules/lab_safety_rules.json（line 98）、knowledge/vision_model.json（line 100）。另 line 262 的严格 `>` 对同秒写入不触发。
- **触发条件**：只修改 rules/lab_safety_rules.json、data/web_labels_dev.csv 或 knowledge/vision_model.json 后，经 CLI/toolkit 调 ensure_built()/search_kb。
- **影响**：这些来源更新不会触发 build，describe()/stats()/search_kb 的标注统计、risk_rules、视觉先验继续读旧 JSON；meta.sources 里那些 sha256 也只是旧来源。用户以为知识库已同步，其实读的是过期快照。
- **修法**：ensure_built 检查 meta.sources 中的全部文件（或算全部 sha256），加 schema_version 检查；mtime 同秒问题用 >= 或内容 hash 解决。测试只改一个未跟踪来源也触发 build。
- **测试建议**：临时 root 建最小数据→build→只改 rules 文件→KnowledgeBase.ensure_built 后 meta.built_at/rules 内容更新；只改 dev csv、vision_model 同理。
- **信心**：高（代码路径明确）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-13 · P2 · BUG — ppe_zoom 模块文档写「默认 true」，enabled() 实际默认关闭：操作者放任配置时头部复核根本不跑

- **位置**：`src/ppe_zoom.py:9-11, 30-43`
- **证据原文**：line 10: `agents.perception.ppe_zoom: true/false   # 默认 true`；line 31 docstring: `是否启用头部复核。默认关闭，策略或环境变量显式打开。`；line 40-43: value is True 才返回 True，否则 `return False`（注释解释实测误报升高故显式开关）。
- **触发条件**：按模块头部文档理解默认值、没有在 strategy 设 ppe_zoom:true 也没设 SAFETY_PPE_ZOOM=1。
- **影响**：代码与同一文件里的两处默认值相互矛盾；用户以为头部复核默认开启而实际跳过，可能少发现不戴护目镜；或反过来按顶层文档配置排查时得到错误判断。该调用位于 pipeline.py:448，仅影响 opt-in 功能。
- **修法**：以代码实际策略为准，把顶层 docstring 改成「默认关闭，显式开启」并给出误报权衡；加 enabled(None) is False、strategy true、env SAFETY_PPE_ZOOM=0/1 的契约测试防回归。
- **测试建议**：enabled(None)==False、enabled({'agents':{'perception':{'ppe_zoom':True}}})==True、env=1 覆盖为真、env=0 覆盖为假、strategy 非 dict 不崩。
- **信心**：高（文本与代码直接矛盾）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-14 · P2 · BUG — chemical_phase 的 available 只看权重文件是否存在；加载/推理错误被吞成 []，报告仍写 chemical_phase_recognition=true

- **位置**：`src/chemical_phase.py:22-24, 44-52（另 30-42）`
- **证据原文**：line 23-24: `available -> self.weights.exists()`；line 50-52: `except Exception as exc: self._error = ...; return []`；line 39-41 `_load` 失败也只保存在 `_error`。pipeline.py:244 用 `chem_phase_detector.available` 写 config.chemical_phase_recognition，:288 只用 available 决定是否 detect；全仓未见读取 detector.error。
- **触发条件**：权重文件存在，但 ultralytics 未安装/导入失败/权重不能加载/predict 抛错。
- **影响**：detect() 每帧返回 []，与真的没有检出化学相无法区分；报告 config 声称 chemical_phase_recognition=True，perception prompt 得到「未识别到明确化学相/过程状态」，失败被静默当成阴性。
- **修法**：available 应同时检查依赖可导入/模型可加载状态（或单独 status）；把检测错误通过 report.analysis_errors 或独立 chemical_phase_note 暴露，并在失败时不要宣称识别启用。
- **测试建议**：monkeypatch ultralytics import 抛 ImportError，weights 存在：报告不得写 chemical_phase_recognition=True，应出现错误/不可用 note；predict 抛错同理且每帧不重复无声。
- **信心**：高（代码路径明确）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-15 · P2 · DESIGN — PPE 豁免函数接受 policy 参数但从不读取：传入自定义 policy 或改 JSON 都不影响豁免行为

- **位置**：`src/ppe_exemption_policy.py:21-25, 38-67, 75-113`
- **证据原文**：`apply_ppe_exemption(..., *, policy: Mapping[str,Any] | None = None)` 与 `apply_ppe_exemption_to_findings(..., policy=None)` 的参数在函数体内从未被引用；line 59 `if level == "high"`、line 67 等全部硬编码；POLICY_TAG 常量固定。`load_policy` 只被 scripts/apply_user_decisions_r773.py 用来读，不参与运行。
- **触发条件**：调用方传 policy={...} 期望自定义 high_only/默认等级/on_waived；或编辑 config/ppe_exemption_policy_r773.json 后重启。
- **影响**：最小复现：传 `policy={"rule":"would NOT waive","high_only":True}`、level=low → 仍 `ppe_waived=True`。API 和配置文件看起来可调，实际是装饰；维护者据此以为改了策略会生效，形成严重误导。
- **修法**：要么真正从 policy 读取 high_only / allowed_levels / default_level / on_waived 并校验；要么删掉 policy 参数与 load_policy、在文档写明硬编码。不要保留会静默忽略的配置入口。
- **测试建议**：自定义 policy high_only=True 与 high_only=False 应产生不同 ppe_waived；缺字段/非法 policy 有明确错误；policy=None 走默认行为。
- **信心**：高（已最小复现）
- **最小复现**：w3_lab_probe_more.py M: custom policy still ppe_waived=True
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-16 · P2 · DESIGN — visual_risk_types 对空列表/全非法配置静默回退到全部 7 个视觉类型：想关掉反而全开

- **位置**：`src/risk_registry.py:47-56`
- **证据原文**：line 49-51: `configured` 非 list/tuple → 返回 VISUAL_RISK_TYPES；line 52-55 只保留在 VISUAL_RISK_TYPES 中的项；line 56: `return selected or VISUAL_RISK_TYPES`。docstring line 48 还写「完整五类」，但 VISUAL_RISK_TYPES 实际 7 个（12-20）。
- **触发条件**：strategy 的 risk_types 显式设为 []（想关闭全部视觉风险类型），或拼写错误（如 ["ppe_missingg"]）。
- **影响**：最小复现：`visual_risk_types({'risk_types':[]})` 和 `visual_risk_types({'risk_types':['ppe_missingg']})` 都返回 tuple(VISUAL_RISK_TYPES)（7 个）。用户无法表达「一个都不要」；一个 typo 会静默放宽到全部规则/提示词范围，而不是报配置错。agents.py:271/1397 用该结果作为分析范围。
- **修法**：区分 None/缺省（用默认）与 []/全非法（返回空或抛配置错误）；记录/返回被忽略的非法类型以便诊断；docstring 改 7 类。
- **测试建议**：None/缺字段→默认 7 类；[]→空（或明确 ValueError）；含合法+非法→只保留合法并报 warning；全部非法→空/报错；doc 行数一致。
- **信心**：高（已最小复现）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-17 · P2 · DESIGN — 跟踪事件「进入限制区域/区域停留」被统一映射成 spill_or_obstruction，用户看到的风险名会是「洒漏或通道阻塞」

- **位置**：`src/risk_registry.py:30-36`
- **证据原文**：line 31-32: `"restricted_area_entry": "spill_or_obstruction", "zone_dwell": "spill_or_obstruction"`；path_obstruction/exit_blocked 也同映射；TRACKING_RISK_TYPES 取 values。tracking.py:31-37 有同一份重复映射。
- **触发条件**：tracking 产生 restricted_area_entry 或 zone_dwell 事件，并按 registry 映射为 findings/展示。
- **影响**：「人员进入限制区域」被归为洒漏或通道阻塞（风险类型与中文标签都错），用户看到类型/建议与事件不符，统计里也把它计入 spill_or_obstruction。虽然文档说「跟踪事件不新增风险类别」，这只是内部约束，不能把语义错位展示给用户。
- **修法**：新增可注册的跟踪风险类型（如 restricted_area_entry）或输出显示用 event_label 而不是风险类型；若必须复用，至少别对外显示 spill_or_obstruction，并保留 event_type。tracking.py 的重复映射也应改为引用 registry 防漂移。
- **测试建议**：映射后的展示标签/建议不应把 restricted_area_entry 显示为洒漏或通道阻塞；tracking._RISK_TYPE_BY_EVENT 与 registry 一致；每个 event_type 有明确期望。
- **信心**：中（映射语义问题，属用户可见文案/分类）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-18 · P2 · SECURITY — 头部裁剪图落在共享固定临时目录且从不清理：人脸图长期残留、同名 stem 互相覆盖

- **位置**：`src/ppe_zoom.py:130-135（调用 src/pipeline.py:448-453）`
- **证据原文**：line 134-135: `crop_path = (work_dir or image_path.parent) / f"{image_path.stem}_head{index}.jpg"; crop.save(crop_path, quality=92)`；pipeline.py:451-453 使用 `Path(tempfile.gettempdir()) / "safety_ppe_zoom"` 共享目录并只 mkdir，无清理；同仓库 agents.py:842 用 `tempfile.TemporaryDirectory` 说明另有安全做法。
- **触发条件**：开启 ppe_zoom 且画面有人（每次 scan_image 都写 crop 文件）；不同上传/目录同名原图共用 work_dir 时文件名冲突。
- **影响**：启用后每个人的头部/面部放大图永久留在可预测的临时目录，含生物特征/人脸 PII，磁盘不断增长；同名原图（如很多 image.jpg）后续会覆盖前一张，若并发分析可能读到彼此的裁剪图。
- **修法**：每次调用用 `tempfile.TemporaryDirectory(prefix="safety_ppe_zoom_")` 或 try/finally 删除；文件名加随机 UUID，不按原 stem；目录权限收紧。测试成功/失败/取消路径后目录都清空。
- **测试建议**：fake 权重/LLM 下 scan_image 结束后 work_dir 不留 *_head*.jpg；两次相同 stem 不覆盖；异常路径也清理。
- **信心**：高（代码与调用点已核对）
- **r883**：未在旧审计中出现（非重复项）

### W3-LAB-19 · P2 · MISSING — prelabel_clean 只对 person 放宽，不按文档放宽 lab coat；满框白大褂仍被 0.55 面积上限丢掉

- **位置**：`src/prelabel_clean.py:8-12, 55-58`
- **证据原文**：doc line 10: `面积占比不在 [min_area, max_area] 的丢掉（person/lab coat 放宽）`；line 55-58 三个特判全部只写 `if cls == "person"`，`else` 用默认阈值；prelabel_dataset.py:73/80 的类别表里确实有 "lab coat"，prompt 含 "white coat"。
- **触发条件**：W3-LAB-04 的预过滤修好后，面积占比 0.60 的 lab coat 框（白大褂常盖满角色，doc 开头已列为噪声场景）仍按默认 max_area=0.55 丢弃。
- **影响**：最小复现：`clean([(0,0,600,1000,.9,'lab coat')],1000,1000)` 返回 []（当前还叠加 W3-LAB-04 的第一遍过滤）。文档承诺的放宽没有实现，预标注仍会缺大面积 lab coat，或维护者按文档误以为已放宽。
- **修法**：按文档将 lab coat 纳入放宽分支（明确其 max_area/max_count/iou 阈值），并与 W3-LAB-04 一起改成单遍分类阈值；若有意不放宽，则修正文档。
- **测试建议**：单测 60% lab coat 保留、按所选上限的高面积 lab coat 丢弃、与 person 的阈值互不影响；文档/阈值一致性检查。
- **信心**：高（已最小复现 + 文档/调用代码对照）
- **最小复现**：w3_lab_probe_effects.py B: lab coat .60 -> []
- **r883**：未在旧审计中出现（非重复项）

## 已读行号范围 / 未覆盖

| 文件 | 已读行段 | 已读/总行 | 状态 |
| --- | --- | --- | --- |
| src/lab_items.py | 1–280, 281–560, 561–837 | 837/837 | 全部读过 |
| src/knowledge_base.py | 1–190, 191–350 | 350/350 | 全部读过 |
| src/reagent_rules.py | 1–188（一次 read，limit 200） | 188/188 | 全部读过 |
| src/reagent_storage_rules.py | 1–165（一次 read，limit 200） | 165/165 | 全部读过 |
| src/ppe_exemption_policy.py | 1–114 | 114/114 | 全部读过 |
| src/ppe_zoom.py | 1–158 | 158/158 | 全部读过 |
| src/labware_label_policy.py | 1–68 | 68/68 | 全部读过 |
| src/chemical_phase.py | 1–101 | 101/101 | 全部读过 |
| src/a4_reagent_guard.py | 1–67 | 67/67 | 全部读过 |
| src/prelabel_clean.py | 1–72 | 72/72 | 全部读过 |
| src/risk_registry.py | 1–68 | 68/68 | 全部读过 |
| src/risk_coverage_policy.py | 1–82 | 82/82 | 全部读过 |

**未覆盖：0 行；无跳读。** 表中 12 个文件总计 2270 行。

补充说明：
- 未报独立缺陷的文件：`reagent_storage_rules.py`（逐条核对了 tri-state 条件、错误批量拒绝、input 不变等，未发现可证实新 bug）；`a4_reagent_guard.py`（文件头明确写 `NOT wired into production` 的原型，未当成生产缺口上报）。
- 额外只读上下文（不计入 2270 行覆盖）：`src/pipeline.py` 相关段、`app/server.py:3660–3759`、`src/tracking.py:1–55`、`src/storage_sidecar.py`、`src/mainpath_wiring_r884.py`、相关 tests 与 4 个 policy/config JSON。
- 旧 r883 审计通过文件名与关键词 grep 检查，无这 12 个文件的条目；本报告无「r883 仍存在」标记。

## 最小复现记录（只读探针，均在 D:\XHHinfo\tmp）

- `w3_lab_probe_effects.py`：别名误命中、prelabel 面积预过滤、labware in_experiment、reagent_rules 反向包含、chemical_phase 合并、PPE policy 被忽略、coverage 对比例子。
- `w3_lab_probe_more.py`：VLM 库存确认、自定义库存新试剂、跨帧试剂名冲突、5 个传感器类型的 coverage、ppe_zoom 默认关闭、OCR 0.11 确认。
- `w3_lab_probe1.py` / `w3_lab_probe2.py`：库存和 taxonomy 别名词表盘点（探查用）。
- 探针用 fake LLM / fake RapidOCR / 合成小图（仅 tmp）模拟行为；没有调用任何真实模型，也没有改仓库源码/测试/配置/数据。
- 关键原始输出：`w3_lab_probe_effects.out.txt`、`w3_lab_probe_more.out.txt`（均在 D:\XHHinfo\tmp）。

## 方法边界

- 只报有代码依据、可解释触发与影响的问题；纯命名/风格未报。
- 「P0=安全/隐私/数据/核心结论错；P1=主流程断/明显错/崩溃/严重误导；P2=边角 bug/小 UX」按此分级；个别 DESIGN 项是用户可见的严重误导或反人性行为，已在条目里写明。
- 没跑全量测试（任务要求只读审阅）；每条给了最小回归测试建议；复现脚本与输出都在 tmp，仓库只新增本报告与同名 JSON。
