# 7 类风险操作定义、灰区与用户确认清单提案（r744 / riskdef2-r745）

- **状态：提案（proposal），未确认、未生效、非验收、非人工已定定义。** 本文件只是把现有证据翻译成可操作口径，交给用户拍板；不把任何草案写成“用户已同意”，不改数据/默认/规则/blind，不调用 API，不 commit/push。
- 生成时间：2026-12-19 19:46（Asia/Shanghai）｜task-90｜作者：`riskdef2-r745`（接续 `riskdef-r744`）｜零 API、只读证据 + 新写本报告（及同名 `.json`）。
- 证据快照：`risk_type_capability_matrix_r744`（含 r743 policy、normal30 probe、clean v2 postmortem、autonomous shadow、streaming 等）；快照时并行中的 heat-specialist / ppe-pilot / 对象 IoU 等结果**未纳入**。证据引用均带口径；旧/新 GT 分开写。
- 一句话：**7 类目前没有一类可自动确认；本提案给每类 1 句草案定义 + 可见触发 + 排除/灰区 + 归属 + ≤2 个拍板点；文末 7 条用户一句话清单是下一步的前置条件，不是验收结果。**

---

## 0. 证据口径（先统一，避免把“正常图候选”当风险）

| 证据 | 准确数字/状态 | 能支持 | 不能支持 |
|---|---|---|---|
| A3 45 图（`a3_labeling_filled.csv`，单标：single_user 22 / partial 8 / bbox_reconciled 8 / approx 7） | **`risk_types_gt` 空 45/45**；`container_count_gt` 37 数值行 **新 GT245**（26 正图/11 零 GT 图；旧 GT241/GT240 已作废，GT240→245 仅 #25 2→7）；`heat_source_count_gt` 43 数值行 **GT10**（8 正例图/35 零热源图，不受容器修订影响；`active_heat_visible=true` **仅 #08、#43**，1+3=4 个 active 热源）；`label_region_visible_for_containers` some20/none15/all8/blank2 | **容器计数、热源计数、active 可见性、容器标签区域可见性**；作为 enabler 的 post-hoc dev | **不是 7 类风险标签**；不是 bbox/IoU/mAP；非盲、单标/部分、含≈，非验收 |
| A3 对象框 GT v1（`a3_object_gt_v1.json`） | 12 张**特选非随机**图：40 提案→确认 36 / 拒绝 4 / unclear 0；missing 15（#41 1、#37 4、#36 6、#22 4）；GT51=36+15；precision 36/40=90.00%、recall 36/51=70.59%（**计数级、无 IoU、无框紧致度**） | 容器身份/位置的有限起点；后续训练/评估起点 | 不是全量 validity≥80%；不是 7 类风险；缺 15 无坐标；不是验收 |
| 用户确认正常 dev：A4 normal30 | 30 执行，HTTP200 有效 28（commons_054/055 HTTP400→abstain）；**22/30 执行帧出候选（22/28 有效帧）**，28 槽=`reagent_management`22 / `ppe_missing`4 / `spill_or_obstruction`2；其余 4 类 0 槽；27/28 槽 max_conf≥0.7；22 个候选帧**全部**含 reagent | 用户确认正常图上的**反向 dev 证据**：候选多、高置信语义/可见性问题 | **不是 FPR/准确率**；非盲、非独立 test；**不是“这些候选都错”的逐条人工裁决** |
| clean v2（`prompt_clean_v2_postmortem.md`；commons_006/016/021/042，用户确认正常） | 4/4 parse；候选帧 4/4→2/4、槽 6→4；剩 006/016 各有 ppe+reagent；021/042 无候选但 **ppe、reagent = `unable_to_check`（不是清白）**；**0/4 真正核清**；4 个候选槽中 3 个仅由 conf0.5 对象支撑（006 reagent、016 ppe、016 reagent），只有 **006 ppe = conf0.9** 的可见事实留存；未过预注册继续线→`stop_no_expansion` | 显示“无候选”可能是弃权；006 是**可见事实 vs 用户 normal 的定义冲突**，不是 prompt 措辞问题 | 不是 FPR 改善；不是正例召回测试（未测）；4 张图已反复用，禁止再刷 |
| A4 dev8（`a4_independent_vision_dev_probe.md`） | 4 个**来源参考标签正例（待用户确认、非金标）**+4 用户确认正常；8/8 parse、13 候选、正常 4/4 有候选；来源标签命中 **3/4**（reagent ehs_003 1/1、food ehs_014 1/1、spill ehs_044 1/1、flammable ehs_028 0/1）；ehs_014 另出 reagent+spill，ehs_028 只出 reagent | 方向性分歧信号、跨类候选存在 | **不是金标/召回/准确率**；来源标签未获用户确认；伴随额外候选 |
| blind_v2 内部快照 & blind_v1 | blind_v2：147 行；human no26/partial8/yes9；merged yes96/partial25/no26；**104 provisional-only**；source 授权 147 pending；`is_gold=false`、`blind_metric_eligible=false`；未冻结未运行。**0097 人工终局=partial / spill_or_obstruction（取 no-label 人工字段）**（r3/v2.2；非金标）。blind_v1 已冻结 **FAIL**（19 图 TP11/FP5/FN8，漏报 42.11%），不重跑/不调参 | 内部流程/待审输入；0097 可作“人曾给 partial”的记录 | **都不能当金标/验收**；0097 不是可训练正例金标；blind_v1 不得重跑 |
| A4 语义门回放（`a4_normal_candidate_policy_r743.md`；post-hoc 非盲 dev） | 最佳保守线索 `F_reagent_label_nonempty`（**R1**，reagent 仅当 ≥1 绑定对象有被记录的 label 状态，即 illegible/readable/absent）：normal30 **22→14 帧、28→19 槽**；A4 正例 **4/4 帧、7/7 槽、ref-hit 3/4 不变**；GLM shadow 3/4→3/4 帧、3/3 槽、ref-hit 1/4 不变；dev 正常 A4 4→2 帧、shadow 4→1 帧。更硬 `F_reagent_illegible` 杀 shadow ehs_003（readable）→2/4 帧、ref-hit 0；`F_reagent_label_observed+F_ppe_cue` 22→10 帧/28→12 槽但丢 absent 试剂候选且 0 个 ppe 正例；0.8/0.9 置信门杀正例（4→1） | 下一轮**预注册 shadow 测试假设**；说明 normal30 的 28 槽 27/28≥0.7，阈值门无效 | **不是 FPR 降低**；不能直接改默认/当硬过滤；需新独立集（建议 normal≥60–100 + 正例≥20–30）预注册 |
| 自主影子 pipeline（`autonomous_risk_shadow.md`） | 48 帧回放：`auto_candidate`13 / `human_review_required`27 / `no_candidate_with_abstention`3 / `no_candidate`5；候选 52=auto21/human31；**confirmed_findings=0、auto_confirm_allowed 从未 True**；2 帧 auto 同时带 abstention：**commons_005（ppe_missing）、commons_035（container_bulging）** | shadow 路由/审计可跑；暴露 auto+abstention 优先级待定 | `auto_candidate` **不是确认/准确率**；未接默认；不等同风险成立 |
| 流式 smoke | 3 段真实视频各 90 帧：ppe 视频 nano 与 COCO-s **各 1 event**；spill/food 视频 **0 events**；sensor unavailable、slow 模拟；只证明调度/操作 smoke | 链路/延迟/事件 smoke | **事件数不是精度/召回/FPR**；不是端到端验收 |
| 规则卡/合成测试 | `src/risk_rules.py` `RULE_CARDS` 7 类 11 条规则；A2 rule evaluator 41 + active 17 = 58 测试；gateway 271 测试；guard 20 帧回放 confirmed0 | 规则/护栏边界与工程回归 | **不是安全指标**；除 ehs_044 facts changed=False 等少量真实 pilot 外无真实结构化 facts |

**共同底线（本提案建议，未生效）**：
1. `unable_to_check`（看不到/看不清）≠ `checked_not_found`（确实看到且不成立）≠ 正常；三态是模型自述，**不是人工核清**。
2. 单帧只能给“这一帧可见事实”的候选；**不能从单帧推断时长/长期违规**；跨帧持久需跟踪，目前无已验证的 track/身份，不能自动确认。
3. 置信度未校准：normal30 27/28 槽≥0.7；0.5–0.7 阈值无效，0.8/0.9 杀正例；**不要拿 conf 当风险定义**。
4. 距离/分辨率不够 → `unable_to_check`/人审，**不是可见违规**（典型：006/016 远距小瓶）。
5. 7 类之外的情况（如“只有明火/热源、无易燃物”“通道外杂物”“未覆盖的其他隐患”）归 **other / 未覆盖 / 不定**，不硬塞 reagent 或 spill；也不得宣称已覆盖。
6. 所有 `confirmed_findings=0` 是设计不变式，**不是零误报**；当前 7 类最高 L1（仅 reagent 候选可演示），无 L2。

---

## 1. 一页速览：7 类草案定义、现状与是否可自动确认

| risk_type | 1 句草案（详见 §2） | 现有正例/对象 GT | 现有正常/负向证据 | 当前能力等级；自动确认？ |
|---|---|---|---|---|
| `ppe_missing` | 实验操作区清晰可见人员缺少场景必需 PPE（护目镜/手套/白大褂至少一项明确未戴/未穿），只报单帧可见缺失，不推断时长 | **无 per-risk 人工正例**；无 PPE GT；normal30 4 帧/4 槽 ppe 候选（006 c0.9、011 c0.7、016 c0.7、035 c0.9）全在用户确认正常图；A4 dev8 0 ppe 正例来源 | normal30 4 帧 ppe 候选均为 normal；clean v2 006 ppe c0.9 事实可见仍 normal；016 远距 ppe conf0.5；021/042 无 person→unable；流式 ppe 视频 1 event（smoke） | **L0**；否 |
| `reagent_management` | 可确认为试剂容器者，清晰可辨标签区域出现缺失/脱落/破损/不可辨（或敞口/食品同柜/堵塞通道），且非普通玻璃器皿/教学展示；远距/遮挡/闭柜看不清→人审，不算违规 | 无 per-risk 人工正例；容器计数 **新 GT245**（旧 GT240/241 作废）与对象 GT v1（36 确认/4 拒绝/15 missing，P90.00%/R70.59% 计数级）只是**定位 enabler** | normal30 **reagent 22 帧/22 槽**（全部候选帧含 reagent；label：illegible 9、仅 absent 4、全 blank 9；22 槽中 13 label 非空）；R1 回放 22→14 帧/28→19 槽（post-hoc）；clean v2 006/016 reagent 仅 conf0.5 支撑，021/042 玻璃器皿液→unable；A4 dev8 ehs_003 来源命中（非金标）；流式无 reagent 精度 | **L1（shadow，弱）**；否 |
| `flammable_near_heat` | 同一台面、距**正在工作**的热源 ≤50 cm 或紧贴/接触，存在**独立且身份/危害类别可核实**的易燃/可燃物，无有效防火隔挡；热源存在/未工作/超距/隔挡/未知液体/反应容器本身正常加热不算 | 热源计数 GT10（8 正例图/35 零图；43 数值行，不受容器修订影响）；**无热源/易燃物 bbox、无易燃物身份 GT、无 per-risk 正例**；active=true **仅 #08、#43**（1+3=4 个热源）；6 张有热源图（#06/#10/#33/#34/#35/#39）active=false；heat 工作表 11 个 YW-l 候选非 GT | 高置信路线最高 2/10；低阈值 YW-l@0.05 TP5/10 但零热源 FP4 图/5 框；VLM 复核 11 候选 true0/false6/unclear5、auto-true0；A4 dev8 ehs_028 来源 flammable 未命中（只出 reagent，非金标） | **L0**；否 |
| `food_or_drink` | 实验区/台面/操作区出现可辨认食品、饮料或食品包装（默认从严含密封水瓶/未开封零食，待用户拍板）；明确在餐饮/休息/办公/室外或明确非食用实验样品除外 | **无 per-risk 人工正例，无 food 框/检测器**；A4 dev8 ehs_014 food 来源标签命中 **1/1**（唯一 food 来源参考；总体 3/4；非金标） | normal30 **food 0 槽**（28 有效帧 checked_not_found；2 缺失）；流式 food 视频 **0 events**（90 帧 smoke）；90 类无 food；A4 prior ehs_014 另出 reagent+spill | **L0**；否 |
| `spill_or_obstruction` | (a) 可见液体滩/正在泄漏/容器外非反光液体残留（非反射/阴影/纹理、非接液盘内）；或 (b) 物品明确阻塞通道/行走路径/出口；二者均只报可见事实 | **无 per-risk 人工正例**；legacy `data/detect/labels` 35 spill 框但图像缺失/未验证不可用；0097 blind_v2 内部快照 human **partial / spill_or_obstruction**（非金标）；A4 dev8 ehs_044 来源命中 1/1（非金标） | normal30 **spill 2 帧/2 槽**（011 c0.9、016 c0.7）均在用户确认正常图；流式 spill 视频 **0 events**；A2 真实 2/2 crops：liquid=false、obstruction=true、blocks_path=unknown→changed=False | **L0**；否 |
| `packaging_damage` | 包装可见破裂/撕裂/破孔并造成无菌屏障破坏或内容物暴露（packaging_intact=false 且 sterile_barrier_broken 或 contents_exposed，conf≥0.7）；仅陈旧/压皱/标签损坏或无法判断不触发 | **无正例、无数据、无检测器、无人工标签**；A4 dev8 4 个来源正例无 packaging | normal30 **0 候选/28 有效帧**（28 checked_not_found 模型自述、2 missing HTTP400）；blind_v2 仅 provisional；仅规则卡+合成测试 | **L0（接口/规则卡，未实测）**；否 |
| `container_bulging` | 容器/密封包装本体异常向外鼓胀、膨隆或严重变形（bulging=true 或 deformed=true，conf≥0.7）；正常形状、仅标签卷曲、轻微凹陷/软包装自然褶皱/透视变形/无法判断不触发 | **无正例、无数据、无检测器、无人工标签**；容器计数 GT245/对象 GT v1 只是定位 enabler，**不是鼓胀 GT** | normal30 **0 候选/28 有效帧**；container_bulging 有 **2 个 unable_to_check**（commons_016、commons_035）与 26 checked_not_found；**commons_035 帧级 auto_candidate 是 ppe/reagent 候选 auto，同时 gate 带 abstention=[container_bulging]（非鼓胀正例）**；A4 dev8 无该参考 | **L0（仅规则卡，未实测）**；否 |

> **注意**：Packaging 行的 normal30 计数按 `a4_normal30_independent_probe.md` §5：packaging_damage 0 候选、28 checked_not_found、0 unable、2 missing（HTTP400 跳过帧）。`container_bulging` 为 0 候选、26 checked_not_found、2 unable（016/035）、2 missing。

---

## 2. 逐类操作定义（草案；均待用户确认）

### 2.1 `ppe_missing`（人员缺少必需 PPE）

**草案定义（1 句）**：在实验室内、位于实验台前/操作区并正在动手操作的人员，人物与相关身体部位清晰可见，画面明确显示其缺少该操作场景必需的护目镜、手套或白大褂中至少一项（可见“未戴/未穿”事实）；只报本帧可见缺失，不推断持续时长；短时进入/参观/仅办公/教学示教按用户拍板豁免。

**可见正例触发（同时满足才进入候选，仍只到人审）**：
- 绑定到 `person` 类别对象，头面部/双手/躯干清晰可见、非遮挡、非极远小目标；最好逐人（per-person）且有多帧同人证据（当前没有，只能候选）。
- 有明确缺失可见依据（如“未戴护目镜/手套”“未穿白大褂”），不是仅“穿白大褂/持试管”等中性描述；相关身体部位与 PPE 状态都能看清。
- 场景是实验室内正在进行的化学/湿实验操作（依用户拍板的 PPE 矩阵）；规则卡要求 `confidence≥0.7`，但 conf 未校准、不能单靠它自动。

**排除/近似正常**：
- 人员或相关身体部位不可见、背影/遮挡/极远小目标（normal30 的 016 人物约 40×45 px、011 仅右侧边缘躯干与裙装）→ `unable_to_check`/人审，不报确定缺失；普通眼镜不能替代护目镜。
- 明确位于餐饮/休息/办公室/室外/参观通道；短时进入或参观；仅录数据/显微镜观察/讨论等明确非化学操作任务且仅缺手套/实验服（规则卡：护目镜缺失独立于任务，但仅护目镜缺失降为低风险警告；手套/实验服缺失要求化学操作上下文）。
- 只凭自由文本 VLM 结论/无逐人身体部位事实不触发；隔着遮挡看到“似乎没戴”不算。

**灰区 → 人审（不得自动确认）**：
- **006 式冲突**：用户确认正常图 commons_006 中，前景女生穿白大褂、持试管，清晰可见未戴护目镜/手套，clean v2 仍以 **conf0.9 的可见事实**给出 ppe 候选，但用户已判 normal30 的 006 正常 → 可见事实与“常态教学是否算违规”的政策冲突；必须用户拍板，不能自动确认，也不能偷偷改 prompt 压掉。
- 016（后方坐着的小人，约 40×45 px，c0.5–0.7“未戴”过度断言）、011（边缘躯干/裙装）、035（蓝衣人员“未戴手套护目镜”c0.9）都在用户确认正常图；035 是唯一含明确缺失词的 normal30 候选槽，仍 normal。
- 短时经过/参观者/访客/在台边仅站着或坐着但未操作/任务类型不明；戴普通眼镜、手套状态看不清、仅一帧或未做跨帧持续验证；人物身份与长期状态未知。

**归属（reagent / other / 不定）**：主要归 `ppe_missing`；仅护目镜缺失可降为低风险提示（规则卡）；参观/短时进入/非实验区→豁免或 other/not-covered，不归 reagent；看不到/看不清→**不定**（`unable_to_check`/人审），不等于“无 PPE 风险”。

**需要用户拍板的 ≤2 点**：
1. 教学实验室 PPE 基线：台前动手操作就要求“白大褂+护目镜+手套”三件套，还是仅化学/危险操作时要求？短时进入/参观/仅办公/教学示教是否豁免？
2. 006 式（白大褂+持试管，未戴护目镜/手套，无可见飞溅）算风险、正常还是仅人审？单帧可见缺失只做“待复核提示”，还是必须跨帧持续才报？

**证据现状**：A3 `risk_types_gt` 空 45/45；无 PPE 人工正例/负例；A4 dev8 正例参考里 0 个 ppe 正例；normal30 ppe 候选 **4 帧/4 槽**（006 c0.9、016 c0.7、011 c0.7、035 c0.9；policy 记录仅 035 含明确“未戴…手套/护目镜”缺失词，另 3 槽证据为“白大褂持试管/后方桌前/边缘躯干裙装”）；clean v2 006/016 仍 ppe、021/042 ppe unable_to_check；流式 ppe 视频（90 帧）nano 与 COCO-s **各 1 event**（事件 smoke、非精度）。源域数据 v13 仅 PPE 框覆盖（gloves 44/29 图、goggles 46/34、lab_coat 75/33、face_shield 10、respirator 24；v10 671 框/566 图）**不是 EHS 评测**；HB1204 工地域 pilot 未纳入本快照。无 recall/precision/FPR；**L0，仅候选→人审，不可自动确认**。

---

### 2.2 `reagent_management`（试剂容器标签/管理）

**草案定义（1 句）**：画面中可确认为试剂容器（非普通玻璃器皿/教学展示/饮用水瓶）的容器，在清晰可辨的标签区域显示标签缺失、脱落、破损或字迹不可辨认（或无清晰可读的二次容器标签），或存在敞口未封、与食品同柜混放、明确位于地面/通道阻塞处等管理违规，才提出 `reagent_management` 候选；仅因距离远、遮挡、分辨率不足、反光或柜门关闭导致看不清标签的，记 `unable_to_check`/人审，不算可见违规。

**可见正例触发**：
- 容器可确认为试剂/化学品容器（试剂瓶/试剂罐，有标签残迹或试剂存放语境；不是量筒/烧杯/锥形瓶/试管/密封袋盛彩色液体）。
- 标签区域清晰可见且确认：**标签缺失（absent）、脱落/破损、字迹不可辨（illegible）**；B1f 硬规则：声明 label 时 ev 必须含“标签/字迹/模糊/空白/无字/脱落/缺失”等可见依据词；不能只写“瓶内有液体”。
- 当前规则卡 `RR-REAGENT-LABEL-001` 还要求 `label_check_complete=true`、`label_region_visible`、`confidence≥0.7`，缺失/脱落时 `ghs_visible=false`；**当前通用 A4 没有专用逐容器预检查，不能仅靠通用 VLM 自由文本当成已确认**。
- 同类的管理子规则（`RR-REAGENT-OPEN-001` 敞口、`RR-REAGENT-COSTORAGE-001` 与食品同柜、`RR-REAGENT-PLACEMENT-001` 地面/通道）也归本类；但每一条都需相应可见事实，不因“瓶子在柜内”就默认。

**排除/近似正常**：
- 标签可读 / GHS 标识可见；仅 OCR 为空或仅登记表命中不算；标签背向但 GHS 可见不算。
- 普通量筒/烧杯/锥形瓶/试管/载玻片盛液只是器皿：B1f 明说不得改名“试剂/化学品”；clean v2 的 021/042 原本被 B1f 绑 8/9 个“玻璃器皿盛液”，clean v2 反而 **0 label、0 候选、reagent=unable_to_check**。
- 标签区域不可见/被遮挡/柜门关闭/远距小瓶：016 的 25×45 px 瓶、006 的 30×50 与 45×67 px 瓶，模型自称“字迹模糊/未见标签”，但更可能是拍摄距离/分辨率 → 不应当可见违规；006/016 的 reagent 候选仅是 conf0.5 支撑（clean v2）。
- 明确位于合规试剂柜/台面且标注可读、无管理违规→正常（**在柜内不等于风险，也不自动等于正常；取决于可见标签与管理事实**）。

**灰区 → 人审**：
- 远距/分辨率导致看不清标签（016/021/042 等）→ `unable_to_check` 或人审“看不清”；不能用“illegible”当风险。
- 试剂瓶在柜内/层架深处、隔玻璃反光、仅部分标签可见；只看到空瓶/瓶内液体但无标签；标签是手写模糊但部分可读；有二次容器但标签不清；教学展示/示教用瓶；标签“背向”但 GHS 不可见。
- normal30 的 **22/22 reagent 候选帧均为用户确认正常**：其中 9 槽含 illegible、5 槽含 absent（4 仅 absent + 046 同时 illegible）、9 槽全 blank；13/22 label 非空。**这是当前最大口径冲突**：高置信候选在正常图大量出现，不能直接用于正例训练，需用户逐类拍板 + 独立集。

**归属**：标签缺失/脱落/不可辨/敞口/与食品同柜/地面通道→本类；仅包装破裂且内容物暴露→`packaging_damage`（标签破损本身→本类）；只是普通玻璃器皿盛液→**不归本类**；试剂瓶泄漏并有可见液体滩→`spill_or_obstruction` 为主，如标签同时可见问题可并记但需人审；试剂箱/瓶堵住通道→`reagent_management`（placement）与 `spill_or_obstruction`（阻挡）都可见，建议以“阻挡出口/通道”为主、双标只进人审；无法确定是否试剂容器/标签是否可辨→**不定**（`unable_to_check`/人审）。

**需要用户拍板的 ≤2 点**：
1. 标签风险触发：A) 仅“近看可见的标签缺失/脱落/破损/字迹不可辨 + 非普通玻璃器皿/教学展示”（远距/闭柜/反光看不清→`unable_to_check` 人审，不算风险）；B) 只要标签不可读（含远距/柜内看不清）就算；C) 其他。
2. 柜内可见的无标签瓶算不算风险？是否要求“无清晰可读的二次容器标签”？另外，normal30 里 22 个 reagent 候选帧用户都判正常——是继续判正常（需改规则/口径）还是逐帧复核？

**证据现状**：无 per-risk 人工正例；A3 `label_region_visible_for_containers`（some20/none15/all8/blank2）**只是标签区域可见性，不是试剂风险标签**；容器计数 **新 GT245**（旧 GT240/241 已作废）与对象 GT v1（12 特选图，36/40 确认、missing15，P90.00%/R70.59% 计数级）只是定位 enabler，不能当试剂风险准确率。正常图：normal30 22 候选帧/22 槽（28 槽含 ppe4/spill2），27/28 槽 max_conf≥0.7；R1 `F_reagent_label_nonempty` post-hoc 回放 22→14 帧、28→19 槽（正例 4/4 帧、7/7 槽、ref-hit 3/4 不变；非 FPR、未预注册）；`F_reagent_illegible` 会杀 shadow ehs_003（readable）→ref-hit 0/4；`F_reagent_label_observed+F_ppe_cue` 22→10 帧但丢 absent 且无 ppe 正例，不可部署。clean v2：006 reagent 2 个 conf0.5 瓶（illegible/absent），016 reagent 1 个 25×45 px conf0.5，021/042 转 unable；0/4 真正核清。A4 dev8 ehs_003 来源标签命中（非金标）；ehs_014/028 也有 reagent 候选但不中参考。A1-D OCR 44 裁图仅 1 可读、0 新事实；A2 真实 2/2 crops facts 但 changed=False（ehs_044）；无查全/查准/FPR。**L1（仅候选可演示，shadow 弱）；不可自动确认。**

---

### 2.3 `flammable_near_heat`（易燃物靠近工作中的热源）

**草案定义（1 句）**：同一台面上、距离一个**正在工作**的热源（可见明火、通电加热或明确发热指示）≤50 cm 或清楚看到紧贴/接触处，存在**独立且可核验身份与危害类别**的易燃/可燃物，且没有有效防火隔挡，才触发 `flammable_near_heat`；仅热源存在、热源未工作、距离>50 cm、不同台面、有隔挡、只有未知液体/反应容器本身正常加热不触发。

**可见正例触发**：
- **active 热源**：可见明火/燃烧（酒精灯）、通电/发热指示（hot plate、heating mantle 等）；`active=true` 须有可见依据；当前 A3 的 active 仅 #08、#43。
- **独立易燃/可燃物**：标签/身份可核实且 hazard_class 明确（如敞口有机溶剂、已知易燃试剂、纸质/织物/塑料包装等），不能只靠颜色/形状/位置猜名称；`verified_identity`、`hazard_class` 必须成立；被正常加热的反应容器本身不算独立易燃物。
- **空间/隔挡事实**：同台面、≤50 cm 或接触/紧贴、无有效防火隔挡（`distance_cm`、`distance_verified`、`same_surface`、`protective_barrier`）；当前无 flame/heat 检测高精度路线，只人审。

**排除/近似正常**：
- **热源存在 ≠ active 风险**：A3 中有热源但 `active_heat_visible=false` 的图 #06、#10、#33、#34、#35、#39（各 GT1）；35 张零热源图更不触发；只有 #08（1）与 #43（3）active。
- 热源未工作/刚断电无发热指示、距离>50 cm、不同台面、有效防火隔挡。
- 未知液体、仅颜色/形状/位置猜测的名称、未确认危害类别；仅“通电插头”不算 heat（B1f）；窗光/反光不算明火。
- 正在被正常加热的反应容器本身，未同时出现独立燃料/敞口溶剂/洒漏。

**灰区 → 人审**：
- **刚熄/刚断电但仍烫**：无可见火焰/发热指示时，`active` 无法从单帧可靠判定 → 人审（不自动算 active，也不自动排除）。
- 热源“是否正在工作”看不清（hot plate 指示灯/旋钮/加热套是否通电不可见，火焰很小或部分遮挡）；“热” vs “温”无可见依据。
- 易燃物身份不可核验（无标签透明液体、容器只部分入镜）、距离/是否同台面被遮挡、隔挡是否有效不确定 → 人审/`unable_to_check`，不自动确认。
- **只有热源、无易燃物**（如明火/加热设备无人看管）不属本 7 类触发 → 归 other/未覆盖或人审提示；如果用户想覆盖需另列类型，不能冒充 flammable_near_heat。

**归属**：本类专指“active 热源 + 独立易燃/可燃物 + ≤50 cm/无隔挡”；**热源单独存在不算本类**，也不归 reagent；易燃液体泄漏并有液体滩→`spill_or_obstruction` 与 `flammable_near_heat` 可并见，但须人审；刚熄仍烫→**不定/人审**（除非用户明确纳入 active）；未知液体身份→不定，不自动。

**需要用户拍板的 ≤2 点**：
1. “active（工作中）”口径：A) 仅可见明火/通电加热/明确发热指示（#08/#43 口径），刚熄/刚断电仍烫→人审不算 active；B) 刚熄仍烫也算 active（需额外可见依据）；C) 其他。
2. 是否维持“只有 active 热源 + 独立且身份明确易燃物 + 同台面 ≤50 cm/无隔挡才算”，且**只有热源/未知液体不算风险**？50 cm 沿用还是改？

**证据现状**：A3 `heat_source_count_gt` 43 数值行、GT10（8 正例图/35 零热源图；**新容器 GT245 修订不影响**）；`active_heat_visible=true` 仅 #08（1）、#43（3）=4 个 active 热源；其余 6 张有热源图 active=false。**无人工热源/active bbox、无易燃物身份 GT、A3 `risk_types_gt` 空 45/45**；heat 工作表 11 个 YW-l 候选是模型候选非 GT（待用户回复，当前无人工对象标注）。高置信路线：lab_items 0/10、chemeq25 0/10、YW-l 1/10、YW-l 2×2 2/10（零热源 FP0）、3×3 0/10+1FP；低阈值 YW-l@0.05 TP5/10 但零热源 **FP4 图/5 框**，@0.02 TP7/10 FP9 图/12 框；VLM 复核 11 候选 true0/false6/unclear5 → auto-true0。A4 dev8 ehs_028 来源参考 flammable 未命中（只出 reagent；非金标）。**无风险级 recall/precision；L0，仅人审分诊，不可自动确认。**

---

### 2.4 `food_or_drink`（实验区食品/饮料）

**草案定义（1 句）**：实验区/实验台/操作区内出现可辨认的食品、饮料或盛装食品饮料的容器/食品包装（默认从严：含未开封零食与密封水瓶，待用户拍板），且不能明确归于餐饮/休息/办公/室外区域、也不能明确为标注的非食用实验样品，才触发 `food_or_drink`；不符合者不触发。

**可见正例触发**：
- 可辨认的食品/饮料（水果、零食、餐盒、饮料杯/瓶、带食品标识的包装）位于实验台/操作区/实验区；`food_drink` 对象或等价可见证据；明确当前区域是实验区，而非餐饮/休息/办公/室外。
- 可补充：已开封/正在食用/有食物暴露的置信度更高；但当前不存在可用的 food 检测器/数据（90 类无 food），只能 VLM 候选 + 人审。

**排除/近似正常**：
- 明确位于休息区/餐饮区/办公室/室外；明确为非食用实验样品（如琼脂块、染色样品、被明示为实验试剂的食品外观物）；无任何可食/饮料识别依据的普通容器。
- normal30 **0 food 候选槽/28 有效帧**（但只是模型自述 checked_not_found，不是人工核清、也不是“无食品”的证明）；A4 dev8 normals 4/4 有候选但都不是 food。

**灰区 → 人审**：
- 密封未开封水瓶/饮料瓶/未开封零食在实验台或实验区（用户需拍板是否算；默认从严算候选→人审，不自动确认）。
- 空食品包装/仅食品包装/仅零食袋，是否算“食品或饮料”？食物在柜内/袋内只部分可见；看似食品的样品/道具/封口实验样品。
- 食品在试剂柜中与试剂混放→`reagent_management`（costorage）为主；食品本身是否同时在实验区也要看位置；无法辨认→不定/`unable_to_check`。

**归属**：可见食品/饮料在实验区→`food_or_drink`；与试剂同柜/同 storage→`reagent_management`（costorage；若仍在实验区可并见，进人审）；明确非实验区→other/不触发；无法确定是食品还是实验样品→不定/人审。

**需要用户拍板的 ≤2 点**：
1. 实验区哪些算：A) 任何可辨认食品/饮料（含密封水瓶、未开封零食）在实验台/操作区就算（默认从严）；B) 只算已开封/正在食用/暴露的；C) 其他。
2. 空包装/仅食品包装算不算？放在试剂柜里的食品归 `food_or_drink`、`reagent_management`，还是只人审/不算？

**证据现状**：无 per-risk 人工标签（A3 `risk_types_gt` 0/45）、无 food 对象框/专用检测器（90 类无 food）；A4 dev8 唯一 food 来源参考 ehs_014 被 A4 prior 命中 **1/1**（来源标签、非金标、待用户确认；同一帧还出 reagent c0.5、spill c0.7；总体来源 3/4）。normal30 **0 food 候选槽/28 有效帧**（28 checked_not_found、2 missing HTTP400）；流式 food 视频 90 帧 **0 events**（nano/COCO-s；smoke，非精度）；无 recall/precision/FPR。**L0，不可自动确认。**

---

### 2.5 `spill_or_obstruction`（可见洒漏或通道/出口阻挡）

**草案定义（1 句）**：实验区/通道内满足任一：（a）可见液体滩、正在泄漏/滴漏，或容器外有明显非反光液体残留（`liquid_visible=true`、`bounded=true`、`reflection_only=false`；接液盘/围堰内未泄漏的除外）；（b）物品明确阻塞通道、行走路径或出口（`obstructs=true` 且 `path_impact` 成立）；只报可见事实/候选，不把反光、旧渍或未知残留自动当风险。

**可见正例触发**：
- 液体：画面可见液体滩/流动/滴漏/容器外残留，有非反光、非阴影、非地面纹理/窗光的形态依据；不在接液盘/围堰/密闭容器内；没有“警示+隔离+清理人员”的正常维护证据。
- 阻挡：物品/箱/瓶/设备明确位于通道、行走路径、出口且造成阻挡（`path_impact` 实际成立）；不是仅靠墙/台边摆放；无“明确不构成阻塞”。
- 规则卡：`RR-SPILL-LIQUID-001` / `RR-SPILL-OBSTRUCTION-001`；需要 `confidence`，当前仅通用 VLM/A2 原型，无真实检测器。

**排除/近似正常**：
- 反光、窗光地板亮条、阴影、地面纹理（B1f 明说“窗光地板亮条不算 spill”）；接液盘内且未泄漏；液体在密闭容器/正常管路中；有警示/隔离/清理人员的正常维护。
- 明确不构成阻塞/路径影响未知；仅台面或靠墙放置、未进入通道的物品不算阻挡；普通台面摆放≠obstruction。
- normal30 有 spill 候选的 2 帧（commons_011 c0.9、commons_016 c0.7）均用户确认正常 → 不能当正例；提示高置信候选也可能误把反光/物体当洒漏/阻挡。

**灰区 → 人审**：
- **陈旧干渍/残留、生物安全柜内棕色残留**（可能是正常染色/旧残留 vs 风险残留）：用户需拍板算不算；默认建议只人审、不自动，不把“有棕色”当正在洒漏。
- 仅少量水滴/冷凝水/潮湿痕迹；液体是否在安全柜/接液盘内；不明液体是否有害（不靠颜色判断）。
- 阻挡程度：通道边缘的纸箱/椅子/背包/临时推车、是否真正阻断行走/出口、是否临时且有人看守；退出口/消防通道被挡如何判。
- 有人正在清理/有警示但无清理人员；照片角度看不到全通道；是否能安全通过不确定→人审/`unable_to_check`。

**归属**：可见液体滩/正在泄漏→本类；若来自试剂瓶泄漏，**`spill_or_obstruction` 为主**，试剂标签问题仅在同时可见时并记；试剂箱/容器在通道/地面→`reagent_management`（placement）与本类（阻挡）可并见，建议“阻挡出口/通道”为主、双标只进人审；陈旧/来源不明残留→**不定/人审**（若用户认可才归本类）；一般实验室物品阻挡通道也归本类（按规则卡“物品阻塞通道或出口”，不限于试剂）；门外/室外/非实验区→other/不触发。

**需要用户拍板的 ≤2 点**：
1. 液体范围：A) 仅可见液体滩/正在泄漏/容器外新鲜残留（反光/阴影/纹理/接液盘内除外，默认）；B) 陈旧干渍、生物安全柜棕色残留也算；C) 陈旧/来源不明残留只人审、不算候选（建议）。
2. 阻挡口径：A) 明确阻塞通道/行走路径/出口才算（默认）；B) 通道内任何杂物/纸箱堆放即算；C) 其他。通道边缘/临时放置的物品怎么算？

**证据现状**：无 per-risk 人工正例（A3 `risk_types_gt` 空 45/45）；legacy `data/detect/labels` 有 35 个 spill 框但**图像缺失/未验证，不可用**；90 类无 spill/obstruction。normal30 **spill 2 帧/2 槽**（commons_011 c0.9、commons_016 c0.7；用户确认正常）；流式 spill 视频 **0 events**（90 帧；nano/COCO-s；smoke 非精度）。A4 dev8 ehs_044 来源参考 spill 命中 **1/1**（非金标）并伴随 reagent 候选；A4 prior 总体来源 3/4。blind_v2 内部快照：**0097 人工终局=partial / spill_or_obstruction（取 no-label 人工字段）**；但 `is_gold=false`、源授权 147 pending、104 provisional-only，非金标/非验收，不能当正例训练或盲测金标。A2 真实 2/2 crops（ehs_044）facts：`liquid_or_spill_visible=false, obstruction_visible=true, blocks_path=unknown`→**changed=False**；41 条规则测试含 spill 分支只是合成测试。无 recall/precision/FPR；**L0，不可自动确认。**

---

### 2.6 `packaging_damage`（包装破损）

**草案定义（1 句）**：可见包装出现破裂、撕裂、破孔等完整性损坏，且造成无菌屏障破坏或内容物暴露（`packaging_intact=false` 且 `sterile_barrier_broken=true` 或 `contents_exposed=true`，`confidence≥0.7`），才触发 `packaging_damage` 候选；仅外观陈旧/压皱/凹陷、仅标签损坏或无法判断屏障/内容物是否受影响的不触发或转人审。

**可见正例触发**：
- 包装本体可见撕裂/破口/穿孔/裂开，内容物外露或无菌屏障被破坏；有明确可见依据（“包装破裂/漏出/内容物暴露”）；对象为包装/袋/盒/无菌包装；`confidence≥0.7`；`package_check` 专用预检查（当前无真实 facts）。
- 需能区分“包装完整性”与“内容物/无菌屏障受影响”，两层同时成立才触发（规则卡）。

**排除/近似正常**：
- 包装完整；仅外观陈旧、脏污、轻微压皱/凹陷但内容物仍受保护；仅标签损坏/字迹不清→归 `reagent_management`（试剂标签）而不是本类；仅食品包装褶皱→不触发。
- 明确无法判断屏障/内容物是否受影响→`unable_to_check`/人审；不应凭“看起来旧”报破损。
- 无任何正例/负例人工标签；normal30 0 候选/28 有效帧（28 checked_not_found 自述、0 unable、2 missing）；**这不能证明“无包装破损”，只说明未测**。

**灰区 → 人审**：
- 外盒/外袋撕裂但内层密封包装完好（内容物未暴露、屏障未破坏）→用户拍板算不算；默认不算（→人审/normal）。
- 轻微破口、受潮软化、封口轻微翘起；是否影响无菌屏障不确定；无菌屏障概念是否适用于普通试剂/食品包装（范围待定）。
- 胀袋/鼓包但包装完整→归 `container_bulging` 还是 `packaging_damage`（用户拍板）；同时有内容物外露+可见液体滩→`packaging_damage` + `spill_or_obstruction` 并见，进人审。

**归属**：破裂 + 无菌屏障破坏/内容物暴露→`packaging_damage`；仅标签破损/不清→`reagent_management`；胀袋完整→`container_bulging` 或不定（默认建议归 bulging）；已泄漏并见液体→本类为主并 `spill_or_obstruction` 作为可见事实；无法判断→不定/人审；不把普通食品包装褶皱归 this。

**需要用户拍板的 ≤2 点**：
1. 口径：A) 仅“包装破裂 + 无菌屏障破坏或内容物暴露”算（默认）；B) 压皱/受潮/胀袋/标签损坏也算；C) 其他。胀袋若完整→归 `container_bulging` 还是本类？
2. 外盒/外袋破但内包装完好算不算（默认不算/人审）？标签破损归 `reagent_management` 是否同意？

**证据现状**：无 per-risk 人工标签（A3 `risk_types_gt` 空 45/45）、无正例、无数据/检测器；A4 dev8 4 个来源正例无 packaging；normal30 0 候选/28 有效帧（28 checked_not_found 模型自述，2 missing HTTP400；0 unable）；blind_v2 仅 provisional 非金标；只有规则卡 `RR-PACKAGE-DAMAGE-001` 与合成规则测试（41 测试含本类分支，**不是安全指标/收益**）。无 recall/precision/FPR；**L0（接口/规则卡，未实测），不可自动确认。**

---

### 2.7 `container_bulging`（容器鼓胀/严重变形）

**草案定义（1 句）**：容器（试剂瓶/包装容器等）本体出现异常向外鼓胀、膨隆或严重变形（`bulging=true` 或 `deformed=true`，`confidence≥0.7`），才触发 `container_bulging` 候选；外形正常、仅标签卷曲、轻微凹陷/软包装自然褶皱、透视/角度变形或无法判断的不触发或转人审。

**可见正例触发**：
- 容器本体明显鼓包/膨隆（瓶身/底部/盖部异常外凸、封口紧绷、形状不对称胀大）或严重变形；有可见依据与对比；`confidence≥0.7`；`container_check`/`bulging_or_deformed` 专用预检查；需明确是容器本体而非标签/内容物。
- 规则卡 `RR-CONTAINER-BULGING-001`；当前无真实 positive 或专用检测器；**容器 GT245 / 对象框 GT v1 只定位容器，不是鼓胀 GT**。

**排除/近似正常**：
- 容器形状正常；仅标签卷曲/翘边；轻微凹痕/软塑料瓶自然捏皱（无压力性膨胀）；视角/镜头畸变/部分入镜造成的“看起来变形”；内容物自然颜色/液面不触发；无法判断→`unable_to_check`/人审。
- normal30 **0 候选/28 有效帧**（26 checked_not_found 自述、2 unable=commons_016/035、2 missing）；**不能当“无鼓胀”的证明**。

**灰区 → 人审**：
- 软包装/塑料袋鼓胀（胀袋是否算容器鼓胀、是否归 packaging_damage 待用户拍板）；密封 vs 已开封；轻微凹陷 vs 严重变形；瓶体被挤压/受热但无可见外鼓；被遮挡一部分。
- **commons_035 的自动/弃权冲突**：该帧 ppe/reagent 候选均 `auto`，因而帧级 `auto_candidate`，同时 gate 的 `abstention_classes=[container_bulging]`；**container_bulging 本类为 `unable_to_check`，0 候选，不是鼓胀正例**。是否“任一 abstention class 即整帧降人审”需用户拍板（commons_005 同类：ppe_missing abstention 与 auto 并存）；本提案建议整帧降级，但未改代码/默认。
- 只看到瓶肩/局部，或容器在柜内/阴影中；不知道是否密封/是否为食品/试剂→人审/`unable_to_check`。

**归属**：可见鼓胀/严重变形→`container_bulging`（本类）；若已破裂/泄漏→`packaging_damage`（屏障/暴露）或 `spill_or_obstruction`（可见液体）；胀袋完整→建议归本类（用户可改归 packaging）；仅标签卷曲→不算；仅容器位置/数量问题→不是本类；来源不明/看不清→不定/人审。

**需要用户拍板的 ≤2 点**：
1. 范围：A) 任何容器/密封包装明显鼓胀或严重变形都算（轻微凹陷/软包装自然褶皱不算；默认）；B) 仅限试剂瓶/化学品容器；C) 仅鼓胀、不含凹陷/变形；D) 其他。胀袋归 `container_bulging` 还是 `packaging_damage`？
2. 看不清/遮挡→`unable_to_check` 人审；一帧同时有 auto 候选与 `container_bulging` abstention（commons_035 式）是否整帧降人审（建议是）？

**证据现状**：无 per-risk 人工标签（A3 `risk_types_gt` 空 45/45）、无正例、无数据/检测器；容器计数 **新 GT245**（旧 GT240/241 作废）与对象 GT v1（12 特选图，36 确认/4 拒绝/missing15，P90.00%/R70.59% 计数级）**只是容器定位 enabler，不是鼓胀 GT**；A4 dev8 无 container_bulging 来源/候选；normal30 0 候选/28 有效帧，2 个 unable（commons_016、commons_035）；自主影子中 commons_035 帧 auto_candidate（ppe/reagent 候选 auto）与 gate `abstention_classes=[container_bulging]` 并存（48 帧中 2 帧此类，另一为 commons_005 ppe_missing），**不是鼓胀检出**；confirmed=0。只有规则卡 `RR-CONTAINER-BULGING-001` 与合成测试（非安全指标）。无 recall/precision/FPR；**L0，不可自动确认。**

---

## 3. 请用户一句话拍板（≤7 条，建议逐条回编号 + 选项）

> 回复示例：`1A 2A 3A 4A 5A 6A 7A` = 全部按“建议 A”口径；不同项直接写编号+B或补充一句。**未回复前全部按“未确认提案”对待，不生效。**

1. **PPE**：A) 台前动手就要求“白大褂+护目镜+手套”三件套（短时进入/参观/仅办公/示教豁免）；B) 仅化学/危险操作时要求；C) 其他。另：**006 式（白大褂+持试管、未戴护目镜/手套）算风险、正常，还是仅人审？**（建议先回 C/补充 + 006 判断）
2. **试剂标签**：A) 只算“近看可见的标签缺失/脱落/破损/字迹不可辨 + 非普通器皿/教学展示”（远距/柜内看不清→人审，不算违规）；B) 只要标签不可读（含远距/柜内）就算；C) 其他。另：**清晰可见的柜内无标签瓶算不算？无清晰二次容器标签是否条件？**（建议 A + 柜内清晰可见算/看不清人审）
3. **明火/近热源**：A) 仅可见明火/通电加热/明确发热指示算 active（#08/#43 口径），**刚熄仍烫→人审**；且只有“active 热源 + 独立且身份明确易燃物 + 同台面≤50cm/无隔挡”才算，**只有热源/未知液体不算风险**；B) 刚熄仍烫也算 active；C) 其他。（建议 A）
4. **食品饮料**：A) 实验区任何可辨认食品/饮料（含密封水瓶、未开封零食）都算候选；B) 只算已开封/正在食用/暴露的；C) 其他。另：**空包装/仅食品包装算不算？食品在试剂柜→`reagent_management` 还是 `food_or_drink`？**（建议 A + 空包装/柜内仅人审，柜内 costorage 归 reagent）
5. **洒漏/阻挡**：A) 只算可见液体滩/正在泄漏（反光/阴影/纹理/接液盘内除外）+ 明确阻挡通道/出口；**陈旧干渍、生物安全柜棕色残留只人审不算**；B) 陈旧/棕色残留也算；C) 其他。（建议 A）
6. **包装破损**：A) 只算“包装破裂 + 无菌屏障破坏或内容物暴露”；压皱/陈旧/仅标签坏不算，外盒破内包装完好不算；B) 受潮/胀袋/压皱也算；C) 其他。另：**胀袋归 `packaging_damage` 还是 `container_bulging`？**（建议 A + 胀袋完整归 bulging）
7. **鼓包**：A) 任何容器/密封包装明显鼓胀或严重变形都算（轻微凹陷/软包装自然褶皱不算）；B) 仅限试剂瓶/化学品容器；C) 仅鼓胀不含凹陷变形；D) 其他。另：**看不清→人审，commons_035 式（auto+abstention 并存）整帧降人审？**（建议 A + 是）

---

## 4. 自动确认前还需要什么（标注/验证）

**总门槛（任何一类要谈自动确认都必须先过，当前 0/7 达标）**：
1. 用户对 §3 口径**逐类书面拍板**（本文件只是提案）。
2. **per-risk 人工正例 + 正常/难负例**：双人独立标注 + 仲裁/QC，不仅单标；有可见证据字段/bbox（对象或事件），不是模型自述；与 dev/训练不重叠的独立 holdout。
3. **预注册**：先写清指标、阈值、停止/继续线，再在独立集跑；不得用 blind_v1 调参/重跑（已冻结 FAIL：漏报42.11%），不得在 blind_v2 未授权/未冻结前选模/调参（147 行内部快照，is_gold=false，104 provisional-only）；盲测不达标不得称验收。
4. **不能拿这些当证据**：normal30 22/30 不是 FPR；clean v2 2/4 是 unable 弃权不是 FP 改善；A4 dev8 3/4 是来源标签非金标；流式 1 event/0 events 是 smoke 非精度；规则 58/271 测试是工程回归；`confirmed_findings=0` 是设计不变式不是零误报。
5. **体量参考（来自 r744 矩阵/政策建议，未达成）**：A4 语义门下一轮建议 normal≥60–100 + 正例≥20–30；对象框扩容建议 40–60 图/120–200 框；热源建议补≥30 张正例图/30–45 框并达到高置信 >5/10 且 FP 可控；本轮均未完成，不能引用为已具备。

| risk_type | 额外需要的标签/可见事实（最小集） | 额外需要的最小验证/测试 | 自动确认？ |
|---|---|---|---|
| `ppe_missing` | 逐人 PPE 状态（护目镜/手套/白大褂：有/无/看不清）+ 身体部位可见性 + 任务类型/区域（实验台/通道/办公/参观）+ 跨帧同人持续（track）；当前 0。 | 用户定 PPE 矩阵并裁决 normal30 的 006/011/016/035 冲突（尤其 006 c0.9）；真实 EHS 正例 + 正常对照预注册；外部 HB1204 工地域 pilot 不等于 EHS 验证；person 类别/尺寸/置信校准。 | 否 |
| `reagent_management` | 逐容器：是否试剂容器（vs 玻璃器皿/展示）、label 状态（readable/illegible/absent/脱落/背向）、label 区域可见/距离、有无清晰二次容器标签、open/sealed、costorage、placement；bbox；当前 0 风险标签。 | 把容器计数 GT245/对象 GT v1 只当 enabler；补真实试剂风险正例 + 正常；R1（label_nonempty 22→14 帧）只作预注册 shadow 测试（不是 FPR）；需专用逐容器 label 事实/可能 OCR 近景；预注册独立集；不杀 readable 正例（F_reagent_illegible 已否决）。 | 否 |
| `flammable_near_heat` | 热源 bbox + active 状态（当前 active 仅 #08/#43，无 bbox；heat 工作表待回）；独立易燃物身份 + hazard_class + 同台面/距离/隔挡事实；当前仅计数 GT10，无易燃物风险 GT。 | 回收人工热源/active 框并补 ≥30 正例图/30–45 框；多 seed 热源专项训练/消融，在 held-out A3 43 图（8 正/35 零）+ 人工框上评 TP/10、零热源 FP、active 命中、mAP50；目标 >5/10 且 FP 可控，否则 NO-GO；不降阈值/prompt-only/VLM auto-true。 | 否 |
| `food_or_drink` | 食品/饮料正例框 + 区域（实验区 vs 餐饮/休息/办公/室外）+ open/sealed + 食品 vs 非食用样品 + 空包装/仅包装标注；当前 0 正例/0 数据/无检测器。 | 用户拍板边界后做极小预注册 pilot（如 10–30 图/视频），同时含正例与正常；新建真实 EHS 标注（90 类无 food）；不能把 normal30 0 槽/来源 1/1 当 FPR/召回；流式 0 events 仅 smoke。 | 否 |
| `spill_or_obstruction` | 逐事件：液体滩/泄漏 vs 反光/阴影/纹理/接液盘内/维护中；陈旧渍/棕色残留单独标；阻挡对象 + path_impact（通道/出口/仅靠墙）；区域；当前 0 正例；legacy 35 框不可用；0097 非金标。 | 真实 EHS spill/obstruction 人工正例 + 正常/难负例（含正常30 011 c0.9、016 c0.7 反例分析）；A2 真实 2/2 crops changed=False，需先有真实结构化 facts；预注册独立 test；正例视频事件；不把 0097 partial 当金标。 | 否 |
| `packaging_damage` | 包装完整性（intact/broken）、无菌屏障/内容物暴露、包装类型、bbox、正例/难负例；当前 0。 | 先用户定边界（胀袋/受潮/标签归属），再做小样本真实标注 + 极小预注册 pilot；目前只有规则卡+合成测试，未测；不能编造 recall/FPR。 | 否 |
| `container_bulging` | 容器本体 bulging/deformed/normal/unable 的逐容器人工标签 + 容器类型（刚性瓶/软袋/密封）+ bbox；当前 0 正例；容器 GT 只定位。 | 定义胀袋/软包装/轻微凹陷边界；补真实正例 + 难负例/正常对照；处理 abstention 与 auto 的整帧策略（commons_035/005）；极小预注册 pilot；不把 0 候选/0 events 当无风险。 | 否 |

**明确不建议现在做的**：
- 不要用 normal30 的 22 个 reagent 候选训练“正例”，也不要用 0 候选的 food/packaging/bulging 训练“负例”（最多都是未验证的影子候选/自述）。
- 不要把 0097 partial 或任何来源标签当金标，不要用 blind_v2 provisional 选模/调参。
- 不要把 `F_reagent_label_nonempty` 等高回放门直接上线/硬过滤；它只是下一轮预注册假设。
- 不要把旧 GT240/GT241 的数字与新 GT245 混引；新结论一律注 “GT245 post-hoc dev、计数级、非验收”。

---

## 5. 主要证据索引（均在 `reports/fusion/`）

- `risk_type_capability_matrix_r744.md/.json`（7 类能力/缺口总盘；本提案的主要汇总依据）
- `a4_normal30_independent_probe.md/.json`、`a4_normal30_gate_replay.md/.json`（normal30 正常候选/三态）
- `a4_normal_candidate_policy_r743.md/.json`（R1 / 语义门假设、normal30 逐帧、label 分布）
- `prompt_clean_v2_postmortem.md`、`prompt_clean_v2_normal_fp_pilot.md/.json`（clean v2：006/016/021/042、unable、预注册停止）
- `a4_independent_vision_dev_probe.md/.json`（dev8 来源标签 vs 正常；3/4 非金标）
- `autonomous_risk_shadow.md`（auto/human/abstain 路由；commons_035/005 auto+abstention）
- `bbox_reply_audit_r741.md`（0097 终局=partial/spill_or_obstruction；仍非金标）
- `a3_labeling_filled.csv`、`a3_object_gt_v1.json/.md`、`heat_review_sheet_r743.md/.json`（旧/新 GT、对象框、热源工作表候选非 GT）
- `src/risk_rules.py`（`RULE_CARDS` 11 条规则；`RR-PPE-MISSING-001`、`RR-REAGENT-*`、`RR-FLAMMABLE-HEAT-001`、`RR-FOOD-LAB-001`、`RR-SPILL-*`、`RR-PACKAGE-DAMAGE-001`、`RR-CONTAINER-BULGING-001`）
- `scripts/prompt_ab_compact_bb_evidence_f_pilot.py`（B1f 的 label/flags 硬规则与“普通玻璃器皿盛液不得改名试剂”）
- `heat_specialist_pilot_r744.md/.json`（task-83 19:56 完成报告；见下方补注）

---

## 6. 补注（19:58，快照后更新的热源专项结果）

- 本提案主体基于 r744 快照，未纳入并行中的 heat/PPE/对象 IoU 等结果。写完时读到 `reports/fusion/heat_specialist_pilot_r744.md/.json`（task-83，`heat-recover-r745`，19:56 落盘）：**INCOMPLETE / INTERRUPTED — 0/14 epochs，无最终权重，无 A/B 的 A3 指标**（A、B 均在 epoch1 中断）。1-epoch bench 权重是退化输出：43/43 图都输出 max_conf=1.0 饱和框；35/35 零热源图在全部 7 个阈值上误报；yolo11s 每图 300 框、yolo11n 每图 40–105 框；最佳 F1 仅 s 0.001549@0.10 / n 0.007485@0.50；TP=10/10、anyhit=8/8 是 Σmin(gt,pred) 被框海饱和的假象，不是有效热源检测器；目标 0/7 阈值达标。
- 该完成结果**不改变本提案任何定义/拍板点，也不产生热源有效改善证据**；只进一步支持 `flammable_near_heat` **L0、无 recall/precision、不可自动确认**。热源专项训练若继续，需更长 CPU/GPU 预算、显式 optimizer/lr、逐 epoch checkpoint/resume、人工热源/active bbox GT 与预注册评估（需用户批准；不属于本提案交付）。

> **最终口径**：本文件是 **可讨论/待拍板的操作定义提案**；文中所有“建议/默认”均未获用户确认，不构成人工定义、不改变任何默认或评测结果，更不是验收。
