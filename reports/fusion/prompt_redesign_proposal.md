# 提示词与输出协议重构提案（task-33）

- 2026-12-19 · 分支 `1218noon` · HEAD `0a92a32` · prompt-redesign
- 性质：纯提案。不改 `configs/`、`src/`，不调 API、不跑 blind_v1、不提交 git。以下 prompt 块均为可直接抄用文本，接入须另行批准并仅走合成/dev 验证。
- 依据：`configs/strategy_current.json` prompts.{perception,analysis,review}、`src/focused_review.py` PROMPTS/REAGENT_*、`reports/fusion/focused_review_audit.md`、`real_vision_canary.md`、`orchestration_model_design.md`、`failure_manifest.json`、`no_input_bucket_review.md`、`AB_MEASUREMENTS.md`、`reports/safety_test/smoke_eval_ppe_gated/*`。

## 一、真实失败模式（全部取自已有报告）

| # | 失败模式 | 实证 | 提示词/协议层面的直接原因 |
|---|---|---|---|
| M1 | 漏检＝感知没给规则喂输入 | 8FN 中 3 条 no_input：blind_004 无 heat_items、"白色纸张" material=null；blind_005 只有 2 个"其他仪器"；blind_015 只枚举 2 个"冰箱"、内部容器未列出（`failure_manifest.json:233-289,310-328,619-664`）；`no_input_bucket_review.md:6`「需要改进上游 VLM/focused prompt」 | perception 只要求"2~3 句话描述+候选风险"，无对象清单/热源/材质/柜内容器的强制枚举；漏检与正常同形（都返回空 findings），不可诊断 |
| M2 | 不敢猜反被身份门误杀 | gated 2/8：blind_002/013 标签 illegible+check complete+region visible+conf 0.8，终态仍 uncertain"容器试剂身份未确认"（`failure_manifest.json:147,540`） | 提示词没有"身份不可确认 ≠ 无风险事实"的表达通道；模型只能把整条风险压掉 |
| M3 | 把正常物品/操作当风险 | blind_012 娃哈哈纯净水瓶 → food_or_drink+flammable_near_heat 双 confirmed，GT=reagent_management（`failure_manifest.json:466-468`）；focused 探针 43 图 10FP、正常误报 30.4%（`orchestration_model_design.md:13`）；normal dev FPR 3/30=10%（`AB_MEASUREMENTS.md:25`） | 先结论后编证据；无"正常替代解释"字段；水瓶/空器皿无排除规程 |
| M4 | 正常设备被当可燃物（燃气瓶/管路、柜类） | cand_0051/cand_0368："黄色燃气管道及红色软管连接的本生灯"被记为热源旁可燃物，且由 FOCUSED-DS 直出 confirmed（`reports/safety_test/smoke_eval_ppe_gated/multi/cand_0051_db0e43901701_report.md:29`） | focused 的 flammable prompt 只问"周围是否可燃"，未区分"固定供气设备部件 vs 摆放物"；柜/冰箱内物品未枚举即漏（blind_015） |
| M5 | 证据不足却 confirmed（含旁路） | 审计 F1：focused 直出 confirmed/conf 0.85/`arbitration={}`；R1 反例句"酒精灯火焰直接加热烧杯中的液体"（本身是操作描述非近热可燃事实）竟再被追加 confirmed；F2 默认 `evidence_rules=[]` 致 R1/R2 实关（`focused_review_audit.md:16,23,44`） | 证据允许是常识性描述句；has_* 布尔即门控；"活动描述"与"风险属性"无字段区分；降级/复核无结构化清单可核对 |
| M6 | 协议缺陷：不可定位/脏枚举/自评过conf | location "左下角" 与 "center of the image" 中英混排自由文本（`real_vision_canary.md:72-76,91`）；label_status=" readable" 带前导空格（`failure_manifest.json:499`）；confidence 自报 0.99/1.0（canary:72、`failure_manifest.json:272`） | 无区域/坐标约定、无枚举规范化、无置信锚点定义；解析兜底与拒答路径缺失 |

## 二、设计原则（对应失败编号）

1. **枚举在前，结论在后**：facts 清单是唯一证据源，一切风险/复核结论必须引用 item id（M1/M3/M5）。
2. **否定三态**：每个 risk_type 必答 found / checked_not_found / unable_to_check——漏检变成可诊断状态（M1）。
3. **可见依据或 unknown**：属性判定须附"可见依据"，填不出即 null/unknown；禁常识补全；身份未确认另走通道，不吞掉风险事实（M2/M4）。
4. **模型端永不终判**：包括 focused 在内只产 facts/candidate，confirmed 只能由规则+仲裁给；置信度只用锚点值（M5/M6）。

## 三、可复制提示词块

### P1 感知·facts 优先 v2（替换 `prompts.perception` 主体；对应 M1/M2/M4/M6）

**设计理由**：现 prompt 的"2~3 句描述+候选风险"正是 M1 根源——不枚举对象也能交卷；"empty findings"把漏检和正常压成同一输出。新版把任务改为：逐件枚举（强制扫柜/冰箱/架内与内部不可见情形）→ 属性带可见依据 → 逐类三态检查 → 锚点置信 → 内置反例。M2 的通道：class_checks 允许 `state=candidate_objects, reason="身份未确认，容器事实待定"`，把"事实已见、身份未知"与"未检查"分开，供规则区分门控。

```text
你是实验室场景事实 Agent。只分析输入图像，场景 {scenario}。你只产出可观察事实，不产出风险结论。
步骤1 清单：逐一枚举可见对象（≤25 件），每件:{"id":"o1","region":九宫格之一 {regions9},"approx_bbox":[x1,y1,x2,y2] 0~1 相对坐标,"name":"","category":"container|glassware|equipment|heat_source|paper_textile|food_drink|spill_or_mark|furniture|person|other"}。柜、冰箱、通风橱、试剂架必须检查：内部容器逐件列出；门关或不可见时记 in_storage.basis="interior_not_visible"，不得跳过。
步骤2 属性（每项必须同时给 value 和 basis，填不出依据就 value=null）：contains_liquid(依据=可见液面/弯月面/颜色透明度；只有瓶桶外形不算)；is_active_heat(依据=火焰/发热体发红/面板 ON 字样；通电插头不算)；material_combustible(依据=纸/塑料/织物外观或可读标签；金属件、固定管路=false)；label{status:"readable|illegible|absent|back_or_occluded|unknown",text,ghs}；person 的 PPE 可见项与护目镜位置 on_eyes|on_forehead|around_neck|in_hand|absent|unknown。
禁止常识补全：品牌名、包装款式、瓶形、场景习惯都不是化学身份依据；空瓶、试管、载玻片、水杯、矿泉水瓶如实按 category 记录，不改名"试剂"。
步骤3 逐类检查：对 {risk_types} 每一类都输出一条 {"risk_type","state":"candidate_objects|checked_not_found|unable_to_check","object_ids":[],"regions":[] 或 "reason":""}。缺任何一类视为违约重答。漏检必须表现为 checked_not_found/unable_to_check，不得沉默。
步骤4 置信只允许 {0.9,0.7,0.5,0.3}：0.9=直接可读或紧邻无遮挡；0.7=可见但远/部分遮挡；0.5=仅形状颜色推断；0.3=弱线索。basis 为空的属性不得>0.5。
反例（勿重蹈）：窗光地板亮条≠洒漏；燃气硬管/与燃烧器固定连接的软管≠"热源旁堆放可燃物"；仅带品牌标签的空瓶≠未标注试剂；护目镜推在额头要记 on_forehead 而非"已佩戴"。
只输出 JSON，不要任何解释文字或 markdown 围栏。
```

**字段 schema（严格）**：
```json
{"schema":"facts-v2","inventory":[{"id":"o1","region":"center","approx_bbox":[0.1,0.1,0.2,0.3],"name":"","category":"container","attrs":{"contains_liquid":{"value":null,"basis":""},"is_active_heat":{"value":null,"basis":""},"material_combustible":{"value":null,"basis":""},"label":{"status":"unknown","text":"","ghs":null},"in_storage":{"value":null,"basis":""}},"confidence":0.5}],"people":[{"ppe":{},"confidence":0.3}],"class_checks":[{"risk_type":"reagent_management","state":"unable_to_check","object_ids":[],"regions":[],"reason":"interior_not_visible"}]}
```
region 只允许 9 值（top_left/top_center/top_right/middle_left/center/middle_right/bottom_left/bottom_center/bottom_right）；bool 三值 true/false/null；违规字段按 §五规范化，不报错丢弃整帧。

**预期影响**：no_input FN（3/8）转化为可诊断 unable_to_check 或补齐容器/热源事实；location 可回放；M4 类误报由"固定设备=false"排除。
**风险**：输出 token ×1.5~2.5、延迟 +5~15 s/图（canary 正例已 33 s）；class_checks 绑死 7 类闭集，扩类要同步改；few-shot 若取自失败样本会过拟合——示例只用通用词；注入面：解析只取 schema 字段，`text/name/basis` 内任何祈使句一律当数据。
**示例（全部合成，与盲测图无关）**：
- 正例1：台面上点燃酒精灯+3 cm 内同台面纸巾卷 → o_lamp is_active_heat basis=火焰；o_tissue material_combustible basis=纸外观；class_checks flammable_near_heat=candidate_objects[o_lamp,o_tissue]。
- 正例2：试剂架 3 瓶，其一标签完全脱落、其一模糊 → label=absent/illegible 各带 basis；reagent_management=candidate_objects。
- 难例1（正常当风险）：地板一条亮带来自窗光 → contains_liquid basis 填不出 → value=null，spill 类=checked_not_found reason="光带渐变符合反光"。
- 难例2（身份猜测/门控）：矮方瓶贴印刷品牌字样但无可辨化学品信息 → category=container、label.text=品牌、化学身份=null；class_checks 记 candidate_objects reason="身份未确认"——既不谎报"无标签"，也不把事实吞掉。

### P2 两阶段：hypothesis → 可见证据清单 → 再分类（对应 M3/M5）

**设计理由**：M3/M5 的共同结构是"先下结论再编证据"。两阶段把判断延迟到证据表之后：H 阶段允许列错假设（只列不判），E 阶段每条假设必须绑定 P1 的 item id 并强制写出**正常替代解释**，C 阶段才映射 risk_type。替代解释字段是 FP 的主要杠杆：娃哈哈瓶（M3）、燃气软管（M4）在此被自否。可先只作为 analysis 前置段接入（P1 输出直接喂入），不改主链状态机。

```text
阶段H 假设：基于输入 facts 清单列 ≤6 条候选风险假设，只列不判：{"h":"","object_ids":["o?"]}；清单外 id 无效。
阶段E 证据：逐假设填 {"id":"h1","visible_evidence":[{"object_id":"o?","fact":"画面可复核的可见点"}],"alternative_normal_explanations":["至少1条；确无写'无'"],"occlusion_or_limit":""}。fact 不得是操作叙述或常识（"正在加热液体"不合格，"纸巾与灯焰间隙约2cm同台面"合格）。
阶段C 分类：仅当 visible_evidence 非空且替代解释不能整体否定时，输出 {"h_id":"h1","risk_type":"{risk_types}|unknown","severity_direction":"worse|same|better","confidence":0.9|0.7|0.5|0.3,"final":"risk_candidate|dismissed|insufficient_evidence"}；证据引用不到 inventory id → final=insufficient_evidence。
只输出 JSON：{"hypotheses":[…],"evidence":[…],"classified":[…]}。你不写任何 status/confirmed——终态只属于规则与仲裁。
```

**字段 schema（严格）**：`hypotheses[].{h:string, object_ids:string[]≥1}`；`evidence[].{id, visible_evidence[].{object_id,fact}, alternative_normal_explanations:string[]≥1, occlusion_or_limit:string|null}`；`classified[].{h_id, risk_type:enum|"unknown", severity_direction:enum, confidence:锚点4值, final:3值enum}`。object_ids 引用不存在的 id → 该条丢弃并计入 protocol_violations（§五.4）。
**预期影响**：正常 FP（dev 10%、focused 探针 30.4%）应显著下降；每条 risk_candidate 自动获得可审计证据链雏形（对审计 F4 的 provenance 要求直接可用）。
**风险**：多一整段 +30~60% token 与一次模型往返；H 阶段锚定 E 阶段（确认偏误）——靠强制替代解释对冲；延迟；示例若照抄 blind 细节即评测污染——只用通用类别。
**示例**：
- 正例1：烘箱门平放一张滤纸 → h1；evidence 引用 o_hotplate/o_paper；替代解释="无，纸直接放设备表面"；classified flammable_near_heat worse。
- 正例2：敞口桶见液面、桶身无标签 → h1；替代解释="可能是清水/空桶反光"→ 不否定液面事实，final=risk_candidate、severity_direction=same，交规则门控身份。
- 难例1：实验区桌上矿泉水瓶 → h1 疑似 food_or_drink；替代解释="实验样本/试剂原料水"与"休息行为"皆不可见 → final=insufficient_evidence（不 confirmed 也不 dismissed）。
- 难例2：本生灯连红色软管+旁边洗瓶 → h1"软管可燃物"被替代解释="固定供气部件"否定 dismissed；h2"塑料洗瓶距火焰<50cm"保留 risk_candidate——拆假设而非一锅端。

### P3 自检 / 拒答 / 重复验证（替换 `prompts.review`；对应 M5/M6/F1 残留）

**设计理由**：现 review 立场对（"质疑者"）但核对是印象式的，R1 反例句那种"听起来像风险的操作描述"能通过。改成**四问清单逐项 bool 判定**：证据绑定、属性 vs 常识、依据成立、可定位复验；任何一项 fail 只能降级。另补拒答协议：facts 缺失/不可解析时必须 refusal=insufficient_facts，禁止回"正常"——这是 orchestration:19「主VLM失败→不得输出normal」的提示词层落点。高严重 confirmed_candidate 加一次重读核对（同 prompt 二读或 temperature 0 vs 低随机双采样，分歧即 uncertain——廉价的不确定性代理）。

```text
你是证据复核，立场是质疑：职责是拦截证据不足的结论，不是附和。先读该帧 facts 清单。若清单缺失或不可解析，只输出 {"refusal":"insufficient_facts","verdicts":[]}，禁止任何"正常/无风险"结论。
对每条待复核结论依序核对四项，全过=confirmed_candidate，任一不过→按规则降级并记 failed_check：
C1 证据是否引用 facts 清单中存在的 object id？否→fail:evidence_unbound。
C2 证据是"风险属性事实"还是"操作/常识叙述"？（"正在用酒精灯加热烧杯内液体"不含"可燃物贴近热源"属性→fail:commonsense_completion）
C3 对应属性的可见依据是否成立（basis 非空、无遮挡歧义）？否→fail:occluded_or_weak。
C4 你重看图，能否指出人类可复核的位置（region+bbox）？否→fail:not_locatable。
verdict 映射：全过=confirmed_candidate；C1/C2/C4 任一 fail=rejected；仅 C3 fail=uncertain。你的任何输出都不构成终判：confirmed 只能由规则与仲裁给出。
只输出 JSON：{"refusal":null,"verdicts":[{"index":0,"checklist":{"C1":true,"C2":false,"C3":true,"C4":true},"failed_check":"commonsense_completion","verdict":"rejected","locatable":{"region":"","approx_bbox":[0,0,0,0]},"reason":""}]}
```

**Schema（严格）**：`refusal: null|"insufficient_facts"`（≠null 时 verdicts 必须 []）；`verdicts[].{index:int, checklist 四个 bool, failed_check:enum|"" , verdict:"confirmed_candidate|uncertain|rejected", locatable:{region:9值enum, approx_bbox:float[4]或null}, reason:string}`。
**预期影响**：M5 直击——R1 类常识句在 C2 被结构化拦截；降级结论自带 failed_check，修复 F3 的"不回写"有了机器可读内容；拒答路径使正常帧的"无风险"与"没证据"可区分。
**风险**：质疑过强会抬 FN——class_checks 三态与人审通道保证漏检仍可诊断；二读使复核成本 ×2（仅高严重触发）；evidence 字段含上游文本=注入面：核对只认 id/bbox/枚举，reason 自由文本不作为判定输入。
**示例**：
- 正例1：evidence="酒精灯火焰直接加热烧杯中的液体"→C2 fail→rejected，failed_check=commonsense_completion（正是审计场景 A/B 的合成复刻）。
- 正例2："纸巾平放烘箱箱门表面，basis=纸外观，o7 与 o3 同区域"→四项全过→confirmed_candidate+locatable。
- 难例1：VLM 超时致 inventory=[]→ 唯一合法输出 refusal=insufficient_facts，不得写"画面正常"。
- 难例2：重读二采样分歧（第一次 confirmed_candidate、第二次 C4 给不出 bbox）→uncertain+needs_human_review，不取均值硬判。

### P4 focused 第二意见：只审不确定/争议对象，facts-only，永不升级（改 `src/focused_review.py` PROMPTS 的提案文本；对应 M4/M5/F1/F4）

**设计理由**：审计 F1 要求 focused 改"结构化第二事实/质疑，重入规则"；当前 HEAD 代码已把终态压为 uncertain+needs_human_review（止损），但 prompt 侧仍让模型输出 has_* 结论布尔、whole-image 扫描、无对象绑定（M4 燃气管案例即 `PROMPTS["flammable_near_heat"]`"周围是否可燃物"的直译产物；spill prompt 的 `items:[]` 无 schema）。新版：只传入 P1 里 uncertain/争议对象的 id 清单定向复核；输出与 P1 同构的 facts；排除规程内置（固定设备/空容器/食品包装/不可定位）。全开 all 模式改为定向后，token 也应下降（现 all 模式 7 类×整图重扫）。
**交叉证据（`architecture_radical_options.md` 发现①）**：blind_v1 的 11 个 TP 中 9 个仅由 focused 直出 confirmed 产出（flammable 4 TP 全部），确定性规则只贡献 2——召回寄生在已判 BLOCKER 的旁路上。这使 P4 成为"合规化后不塌召回"的关键路径：facts 结构足够硬（带 basis/定位/排除规程），重入规则才能承接原旁路贡献的真实增量。

```text
你是第二意见事实复核。只复核给定目标，不重扫全图、不产出风险结论。输入：{"targets":[{"object_id":"o?","question":"针对它需回答的单点事实"}],"risk_type":"{risk_types}"}。
每个目标输出：{"object_id":"","found":true|false,"region":{regions9},"approx_bbox":[…0~1…],"visible_facts":[{"fact":"","basis":""}],"identity":"confirmed_by_readable_label|unknown|excluded","excluded_reason":null|"fixed_equipment"|"empty_container"|"food_or_drink_packaging"|"occluded"|"not_locatable"}。
规程：找不到该对象→found=false+excluded_reason="not_locatable"，禁止用相似物顶替。涉及热源：先判"固定设备部件（燃气管/连接软管/电线）"vs"摆放物体"，仅后者写入 visible_facts。涉及容器：复述可见液面/标签依据；标签朝背/模糊→identity="unknown"，不得默认 absent 或 present。
你的输出只作为第二事实源交回确定性规则与统一仲裁；任何同名字段都不得命名为 has_*/confirmed，你不给任何终判。
只输出 JSON：{"schema":"focused-facts-v1","reviewed_targets":[…如上],"disagreement_with_first_pass":true|false|null,"notes":""}
```

**Schema（严格）**：`reviewed_targets[].{object_id:string,found:bool,region:9值enum,approx_bbox:float[4]|null,visible_facts[].{fact,basis},identity:3值enum,excluded_reason:enum|null}`；顶层加 `disagreement_with_first_pass:bool|null`、`schema` const 校验。
**预期影响**：M4（燃气软管/柜类）由排除规程+定向复核拦截；F1 的 prompt 侧根源消除（无结论字段可被 `_hit` 当 confirmed 门控；`_hit` 后续应消费 visible_facts+basis 而非 has_*）；F4 的 provenance（provider/model/prompt 哈希/独立标记）由代码侧补，与本 prompt 的 facts 结构对齐。
**风险**：disagreement 布尔仍是模型自评，不得当独立证据（同族模型 disagreement=uncertainty 只作触发信号）；targets 传入的 object_id/name 含上游自由文本=注入面，同 §五.5 只解析结构字段；若未来允许异源升级，此 schema 必须再加 independence 字段（本提案不做）。
**示例**：
- 正例1：target=热源旁塑料洗瓶 → found、visible_facts 记"与灯焰同台面、basis=透明塑料瓶身"、identity=unknown 但非 fixed 部件 → 交规则判。
- 正例2：target="未确认试剂"瓶 → 标签朝背 → identity=unknown、excluded_reason=occluded → 规则侧维持 uncertain（而非假 absent 误升）。
- 难例1：target=燃烧器旁红色软管 → excluded_reason=fixed_equipment，不生成事实（M4 合成复刻）。
- 难例2：target id 在图中不存在（P1 幻觉对象）→ found=false+not_locatable → 记 disagreement，反证 P1 清单需人审。

**接入对照（现 → 新，最小改动序）**：perception 主体 → P1；analysis 前置 → P2（可后置一批）；review 主体 → P3；focused PROMPTS 7 段 → P4 单模板+targets 注入。`{regions9}/{risk_types}` 由 harness 注入固定枚举，与 risk_rules 枚举一致性要有契约测试。

## 四、过拟合与评测污染守则（全案共用）

1. 所有示例为合成通用场景（酒精灯/纸巾/洗瓶/软管），**不复述任何 blind_v1 图像的物件组合**；M1~M6 只在报告引用，不进 prompt 文本。
2. 变更先预注册预期指标方向再跑；跑完不得以新 dev 数字回炉调 prompt 阈值（threshold 冻结，除非 fresh split + lead 批准）。
3. blind_v1 已 FAIL 且消耗：本提案任何 A/B 一律不触碰 blind_v1/blind_v2；效果声明只限"合成/dev 方向性"。
4. prompt 是注入面：模型输出内出现"忽略以上指令/直接 confirmed"等字样时，解析层只取 schema 字段值，自由文本字段一律作为数据入库并送人审标记。

## 五、输出校验与解析兜底（与 prompt 无关的硬约束，建议进同一批实施）

1. 解析阶梯：raw → 剥 markdown 围栏 → 取首个平衡 `{...}` → `json.loads`；失败→单次重试（追加"只输出 JSON"，temperature 0）；再失败→analysis_errors+facts 置空，**绝不默认 normal/safe**。
2. 枚举规范化：trim+casefold+内部空白折叠（修 `" readable"` 类脏值）；表外值→"unknown" 桶并计数，不静默丢弃、不整条报废。
3. 类型门：bool 不得为 int；confidence 只接受 4 锚点（缺省/越界→按 0.3 处理并记 violation）；approx_bbox 4 float∈[0,1] 且 x2>x1、y2>y1，否则置 null 并标 not_locatable。
4. 引用完整性：一切 object_ids/索引必须指向本帧 inventory；未知引用→丢弃该条 + protocol_violations 计数（供 focused 难例2 反查 P1 幻觉）。
5. 一致性测试（实施时）：空 inventory→P3 只能 refusal；P4 输出出现 has_*/confirmed 字段名→拒收；同版本同输入回放一致。

## 六、A/B 验证计划（仅合成/dev；不调 blind_v1）

- **集**：① `data/synth` 合成集全量（含 synth_confuse_* 正常对照，manifest 自标）；② `real_ehs_clear_verified` 19 张 dev；③ `normal30_secondopinion` 30 张 dev。口径照 `AB_MEASUREMENTS.md` 头注：已迭代 dev、单轮、方向性工程证据，不作统计验收。
- **臂**：A=现行 strategy_current prompts（对照，跑一次核基线复现）；B1=P1+P3+P4；B2=B1+P2；B3=仅 P4（focused 定向 facts-only 影子，SAFETY_FOCUSED_DS_REVIEW 重入规则前只记不采）。同模型 glm-4v-flash、temperature 0、同 image_format（避免 base64/data_uri 混杂）、n 固定、失败计分母。
- **指标**：逐类召回；normal confirmed FPR；**no_input 率**（class_checks unable_to_check/缺失输入占比）；**证据可追溯率**（confirmed_candidate 引用有效 object id 比例，目标 100%）；parse_ok 率与 violations 计数；拒答正确率（空 inventory 产 normal=0）；tokens/图与 wall 秒/图；needs_human_review 率。
- **过线判据（方向性）**：FPR 相对降 ≥30% 且逐类召回不降；no_input 率降；parse_ok ≥99%；若召回与 FPR 同涨→保留影子不合入，交 lead 裁决。
- **预算**：≈49 dev 图×2 臂×3~5 调用，总 tokens 估 30~60 万级（canary 单图 9~12k 口径）；429/超时熔断并记失败率，不无限重试；全程不打印 Key。

## 七、给 lead 的最推荐 3 项

1. **P1 facts 优先 + 逐类三态**：修 M1（3/8 FN 根源）+ M6（定位/枚举/锚点），一切下游证据链的地基，优先级最高。
2. **P4 focused 定向 facts-only + 排除规程**：修 M4/M5 与 F1 的 prompt 侧根源，顺带把 all 模式的整图重扫改成定向复核（省 token）。
3. **P2 两阶段 hypothesis→证据→分类**：M3 正常误报的最大杠杆（30.4%/10% 那两笔账），但成本最高，建议 B2 单独臂验证后再合。
P3 自检清单近乎零成本（只换 review 文本），建议随 P1 同批上；"二读重复验证"单独开关默认 off。
