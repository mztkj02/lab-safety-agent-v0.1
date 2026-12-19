# clean v2 正常图 FP-only pilot 复盘（task-58，只读/零 API）

- 角色：clean-v2-postmortem（只读分析）；只写本文件；零 API、未改 src/tests/config/数据、未碰 blind_v1/blind_v2/默认、未 git commit/push。
- 输入主证据：[prompt_clean_v2_normal_fp_pilot.md](prompt_clean_v2_normal_fp_pilot.md)、[prompt_clean_v2_normal_fp_pilot.json](prompt_clean_v2_normal_fp_pilot.json)、[raw_responses.json](prompt_clean_v2_normal_fp_pilot_work/raw_responses.json)；对比 [a4_independent_vision_dev_probe.md](a4_independent_vision_dev_probe.md)、[dev_prompt_guard_shadow.md](dev_prompt_guard_shadow.md)、[dev_b1h_candidate_basis_pilot.md](dev_b1h_candidate_basis_pilot.md) 及其 raw；并只读 `src/facts_v2_guard.py`、`src/fact_candidate_gateway.py`、`scripts/prompt_clean_v2_normal_fp_pilot.py` 与用户确认 normal 标签的溯源审计 [dev_reference_label_provenance_audit.md](dev_reference_label_provenance_audit.md)。
- 时间：2026-12-19（Asia/Shanghai）；pilot 生成于 2026-12-19T04:49:39+00:00，报告落盘 04:54 UTC。

> **一句话结论：按预注册 `stop_no_expansion` 停止，不再做任何 prompt-only 迭代/扩样。**
> clean v2 达成了"格式/解析/证据措辞锚定"目标（4/4 parse、0 截断、guard 4/4 ok；同模型独立 B1f 基线正常候选帧 4/4→2/4、候选槽 6→4、候选绑定对象 25→5），但**没有达成 FP 目标**（2/4 > 预注册 1/4 继续线），且 2 张"无候选"帧只是 `unable_to_check` 弃权、不是清白，**0/4 张正常帧被真正核清**。006 的 ppe 候选由 `conf=0.9` 的可见事实支撑，是**用户"正常"标签 vs prompt 风险定义**的边界冲突（旧管线同图也 confirmed 过 ppe/food，同属旧管线误报），prompt 措辞无法单方面修掉；016 的 2 个候选只由 `conf=0.5` 的远距小对象支撑，是**低置信过度断言 + guard/gateway 未设置信门**。继续 prompt-only 只会对同 4 张图过拟合，且正例召回成本完全未测；下一步应转到：**用户澄清风险定义 + 零 API 的 guard/gateway 置信门与弃权消费 + 扩样/确认正例标签**。

---

## 1. 输入、模型与预注册口径

- **脚本/prompt**：`scripts/prompt_clean_v2_normal_fp_pilot.py`；clean v2 = `PROMPT_B1F`（2329 字，sha16 `778738facd9ae5d6`）+ B1h 候选依据块（去泄漏注释）+ 自洽 3 对象示例。重建验证：**3312 字，sha256_16 `62fe5d87b0d046b9`**，`leaked_comment_present=False`（与 JSON/MD 一致）；B1h 块 853 字。
- **模型/调用**：Command Code `deepseek/deepseek-v4.1-flash`（`https://api.commandcode.ai/provider/v1`，`data_uri`，env `COMMANDCODE_API_KEY`）；temperature=0，`response_format=json_object`，**未发 max_tokens**，timeout 180s；4 逻辑调用 / 4 HTTP（预算 8），每次 attempts=1，**0 重试/0 降级**；4/4 HTTP 200。
- **样本**：仅 4 张**非盲 dev** 用户确认正常图 `commons_006/016/021/042`（500×334 / 500×375 / 500×285 / 500×281）。溯源审计确认 `normal30_secondopinion_labels.csv` 30 行全为 `risk_type=normal / evidence=用户确认正常`；旧管线在 commons_006 曾 confirmed `ppe_missing,food_or_drink`、commons_016 曾 confirmed `spill_or_obstruction`，均为旧管线误报 → **这 2 帧是用户最终判定 normal**，不是参考冲突/非金标。
- **预注册（写入脚本并随 JSON 存档）**：B1f 独立模型正常候选基线 4/4；`continue_if = normal candidate frames <=1/4 且 parse_ok 4/4 → 先请用户确认 4 张正例来源标签，再做正例测试`；`stop_if = normal candidates >1/4 → stop, no expansion`。实际 **2/4 → 触发 stop**；**未测任何正例**，不请求正例复测。
- **口径边界**：FP-only 方向性 pilot，n=4、非盲、单次 temp0、同 4 图此前已被 B1f/B1h 使用；**不是准确率/FPR 验收**；clean v2 不进默认、不替换 B1f、不改规则/权重、不碰 blind。下列"FP"均指**相对用户确认 normal 的候选级误报**；网关 confirmed_findings 始终为 0（候选不是 confirmed finding）。

## 2. clean v2 结果总览

### 2.1 逐帧（来自 pilot JSON）

| sample | HTTP | parse/strict | finish | completion (reasoning) | elapsed ms | 候选类型 | cls 三态 | guard | gateway | confirmed |
|---|---|---|---|---|---:|---|---|---|---|---:|
| commons_006 | 200 | Y/Y | stop | 5357 (4963) | 54916 | ppe_missing, reagent_management | 候选2 / checked_not_found 5 / unable 0 | ok, violations {}, needs_human False | rule_reentry_required ×2 | 0 |
| commons_016 | 200 | Y/Y | stop | 3557 (2840) | 37012 | ppe_missing, reagent_management | 候选2 / checked_not_found 5 / unable 0 | ok, violations {}, needs_human False | rule_reentry_required ×2 | 0 |
| commons_021 | 200 | Y/Y | stop | 3778 (3334) | 39207 | — | 候选0 / checked_not_found 5 / **unable 2（ppe,reagent）** | ok, violations {}, needs_human False | no_candidate | 0 |
| commons_042 | 200 | Y/Y | stop | 6653 (6005) | 56426 | — | 候选0 / checked_not_found 5 / **unable 2（ppe,reagent）** | ok, violations {}, needs_human False | no_candidate | 0 |

- 汇总：HTTP 200 **4/4**、parse_ok **4/4**、strict_json **4/4**、截断 **0**；guard `ok` **4/4**、needs_human **0/4**、violations 全空；候选帧 **2/4**（0.5）、候选槽 **4**；网关 confirmed_findings **0**、`confirmed_emitted=false`。
- 28 个 cls 槽（4 帧×7 类）：`candidate_objects` **4**、`checked_not_found` **20**、`unable_to_check` **4**。**没有一帧是"7 类全 checked_not_found"**；"无候选"的 021/042 各留 2 个 unable（ppe_missing、reagent_management）。
- inventory：006=6 件（2 label、1 person）；016=12 件（2 label、1 person）；021=7 件（0 label、0 person，仅 equipment 2/glassware 5）；042=11 件（0 label、0 person，仅 equipment 2/glassware 9）。**所有候选均只绑到有 label 的容器或 person 对象**；021/042 无 label、无 person → 这两类弃权，与 prompt 的"看不到人员或其穿戴→unable_to_check""普通玻璃器皿盛液不是 reagent 依据"一致。

### 2.2 同模型同帧对比（唯一干净归因：DeepSeek B1f 独立 → clean v2）

| 指标（4 张 normal） | B1f 独立（A4，prompt 2329 字） | clean v2（prompt 3312 字） | 变化 |
|---|---:|---:|---:|
| parse_ok / 截断 | 4/4 / 0 | 4/4 / 0 | 持平（加长 983 字/含 853 字约束块未退化） |
| 有候选帧 | **4/4** | **2/4**（006,016） | −2 帧 |
| 候选槽（risk_type 计） | **6**（006 2、016 2、021 1、042 1） | **4**（006 2、016 2） | −2 槽 |
| 候选绑定对象数（按出现次数） | **25**（006 6、016 2、021 8、042 9） | **5**（006 3、016 2） | **−20** |
| cls 三态（候选/checked/unable） | 6 / 20 / 2 | 4 / 20 / 4 | 候选→unable 为主 |
| guard needs_human / violations | 0/4 / 全空 | 0/4 / 全空 | 持平（该 guard 版本对 B1f 候选未报违规） |
| 网关 confirmed | 0 | 0 | 不变式成立 |
| 正例参考命中（8 帧中 4 正例） | **3/4**（来源标签，非金标） | **未测** | 不可比 |

**哪些确实改善了（可观察、非宣称准确率）：**
- B1f 独立在 021 把 8 个"玻璃器皿盛液"对象、042 把 9 个对象直接绑成 `reagent_management` 候选；clean v2 在这两帧**0 label、0 候选**，改为 ppe/reagent `unable_to_check`，其余 5 类 `checked_not_found`。prompt 的"普通量筒/烧瓶/烧杯盛液不得当试剂/标签风险"条款起了作用，且没有像 B1h 那样编造 checked_not_found 全清。
- 016：B1f 独立的 `spill_or_obstruction ← o1（棕色纸箱贴红白标签字迹模糊，conf0.7）` 候选消失（纸箱 o1 仍被记为 container/label=illegible/flags=comb，但不再绑任何候选）；`container_bulging` 从 unable 变 checked_not_found。
- 006：B1f 独立的 reagent 候选绑 4 个容器（o2–o5，ev 只写"白色塑料瓶红盖""半透明大瓶…瓶内见液体"，**无任何 label 证据**），clean v2 缩到 o3/o4 两个带 `label=illegible/absent` 的瓶子；ppe 从 o6/o12 的"白大褂人员手持小玻璃管"（未写未戴）改为 o1 明确的"未戴护目镜和手套"。
- 旧管线误报的 food（006）、spill（016）在 clean v2 均 `checked_not_found`，未复现。

**哪些没有改善：** 006/016 仍有 **2 个候选/帧**（与 B1f 独立同类的 ppe+reagent 组合；016 只是把 spill 换成了 ppe）；006 的 ppe 仍是有可见依据的候选；016 的 2 个候选都只是 `conf=0.5` 的远距对象。**候选帧 4/4→2/4 中，2 帧的消除全部来自"改为 unable 弃权"，不是来自"看到并排除风险"；剩下 2 帧的候选类型数没有减少（各 2）。**

## 3. 逐候选解剖：绑定了谁、凭什么证据、为什么仍误报

> 像素尺寸按 500px 宽原图换算 bb；`conf` 锚点语义（prompt 自述）：0.9=直接可读无遮挡，0.7=可见但远/部分遮挡，0.5=仅形状颜色，0.3=弱线索。5 个候选绑定对象中 **4 个 conf=0.5**；4 个候选槽中 **3 个仅由 conf=0.5 对象支撑**（006 reagent、016 ppe、016 reagent），只有 006 ppe 是 conf=0.9。

| 帧 | 候选类型 | 绑定对象（id/类别/region/bb） | 约像素 | conf | 模型声明的事实与 ev | 为什么仍误报 / 哪一层出问题 |
|---|---|---|---|---|---|---|
| commons_006 | `ppe_missing` | **o1** person center `[0.20,0.25,0.55,0.95]` | 175×234 | **0.9** | ev「未戴护目镜和手套」 | **可见事实层成立**：原图前景女生穿白大褂、手持试管，确未见护目镜/手套；prompt 规则"person + ev 写清未戴…→可候选"完全满足，guard/gateway 也因 person/护目镜/手套通过。但用户最终判 normal、旧管线同图 confirmed ppe_missing 也是旧管线误报 → **风险定义/政策边界**（普通教学实验场景是否要求护目镜/手套？），不是幻觉、不是措辞，prompt-only 无法在遵守自身规则的同时压掉它。 |
| commons_006 | `reagent_management` | **o3, o4** container top_right；o3 `[0.80,0.15,0.86,0.30]`，o4 `[0.86,0.10,0.95,0.30]` | 30×50；45×67 | **0.5 / 0.5** | o3 label=illegible，ev「白瓶红盖标签字迹模糊」；o4 label=absent，ev「大塑料瓶蓝盖未见标签」 | 两个货架右上角小瓶，模型自己标 `conf=0.5（仅形状颜色）`却给出"字迹模糊/未见标签"的确定 label 断言；且"距离/分辨率导致看不清"被直接当作 `illegible`→按 prompt 的 reagent 候选规则成立。**低置信过度断言 + 定义未区分"标签真有问题"与"这张 500px 图看不清"**。guard 因 ev 含 标签/字迹/模糊/未见标签 放行；gateway 因 container 上有 label 风险词判 `rule_reentry_required`。 |
| commons_016 | `ppe_missing` | **o4** person middle_left `[0.20,0.33,0.28,0.45]` | 40×45 | **0.5** | ev「人员未戴护目镜手套」 | 画面左侧远处坐着的小人（40×45px），是否戴护目镜/手套不可辨；模型仍下"未戴"确定断言，违反 prompt 自己的"拿不准→unable_to_check；conf 0.5=仅形状颜色"。**低置信过度断言；guard/gateway 未拦**（category=person 即过，不查 conf 与对象可见性）。 |
| commons_016 | `reagent_management` | **o2** container top_right `[0.78,0.18,0.83,0.30]` | 25×45 | **0.5** | label=illegible，ev「架上试剂瓶标签字迹模糊」 | 顶部货架小瓶 25×45px，字迹不可读是**拍摄距离/分辨率**造成，不是可见的标签破损/模糊；模型以 conf0.5 断言 `illegible` 绑成候选。与 006 reagent 同一机理；prompt 规则接受，guard 见 标签/字迹/模糊 放行，gateway 见 container+风险 label 放行。 |

**021 / 042（无候选 ≠ 清白）：** 两张为摆拍教具图：显微镜、试管架、装彩色液体的烧瓶/锥形瓶/烧杯，**无人、无试剂瓶/标签**（inventory 中 label=0、person=0）。clean v2 对 `ppe_missing` 与 `reagent_management` 均填 `unable_to_check`（前者"看不到人员"，后者"不能凭玻璃器皿盛液判定管理状态"），其余 5 类 `checked_not_found`。这是诚实弃权，优于 B1h 的 28/28 全 `checked_not_found`；但 gateway 仅看 `risk_candidates` 为空就判 `no_candidate`（human_review=0），**unable 槽未被升级/消费**。若下游把 `unable_to_check` 当"未核实、不算清白"，这两帧不是通过；若下游把"无候选"当"不告警"，它们被静默放行。两种口径必须在验收里说清。

**guard/gateway 为什么全放行（机制核实）：**
- `facts_v2_guard.guard_facts_response`：候选的 `weak_evidence` 只在绑定对象 `evidence_missing` 或 `unsupported_properties`（属性词与 ev 措辞不一致）时为真；它**不检查 `conf` 高低、不检查对象像素大小/可见性、不检查风险阈值**。clean v2 四个候选的 ev 均含对应 label/护目镜/手套词且有 `label` 声明 → `violations {}`、`weak_evidence=False`、`needs_human_review=False`。
- `fact_candidate_gateway.gate_fact_candidates(cfg enabled)`：`_semantic_basis_reasons` 对 reagent 只要求"绑定对象有 absent/illegible/back_or_occluded 的 label"，对 ppe 只要求 `category==person` 或 ev 含 护目镜/手套/实验服/口罩/未戴/未穿；`_category_consistency_reasons` 只要求 reagent label 落在 container/glassware。clean v2 四槽都满足 → 全部 `rule_reentry_required`（tier2、待规则重入/核实），**0 个 human_review、0 个 confirmed**。
- 所以 **"guard ok / needs_human 0 / violations 空" 只说明格式与措辞一致，不说明风险成立或证据充分**；clean v2 修掉了 B1f GLM 的 `evidence_property_mismatch`（006×4、042×3）与 `candidate_weak_evidence`，但代价是"措辞有依据的候选"照样过门，且 3/4 槽靠 conf0.5 撑着也没有弱信号。

## 4. 与 B1f GLM、B1f 独立、B1h 的对比

### 4.1 正常对照（同 4 帧，n=4）

| 臂 | 模型 | prompt（字/sha16） | parse_ok | 有候选帧 | 候选槽 | 三态 候选/checked/unable | guard needs_human | 正常候选特征 | 正例参考命中（4 正例，informational） |
|---|---|---|---:|---:|---:|---|---:|---|---|
| B1f GLM（task-52） | zhipu glm-4v-flash | 2329 / `778738facd9ae5d6` | 4/4 | **4/4** | 4 | 4 / 24 / 0 | 2/4（006,042） | 4 帧均 `reagent_management`：多为玻璃器皿盛液/粉末即绑（021 绑显微镜+4 器皿；042 绑 3 器皿）；**006 四对象带 `flags=liq` 但 ev 无液/水词→4 处 flag mismatch + weak；042 三器皿 `label=illegible` 但 ev 无标签/字迹词→3 处 label mismatch + weak**；016 绑"玻璃器皿液体残留"+"塑料盒白色粉末"（均无 label） | **1/4**（ehs003 reagent 命中；ehs028/014 错类；ehs044 无候选） |
| B1f 独立（A4） | Command Code deepseek-v4.1-flash | 2329 / `778738facd9ae5d6` | 4/4 | **4/4** | 6 | 6 / 20 / 2 | 0/4 | 006 ppe(o6,o12)+reagent(o2–o5 无 label 依据)；016 reagent(o2)+spill(o1 纸箱)；021 reagent 8 器皿；042 reagent 9 对象；候选绑 25 对象 | **3/4**（ehs003 reagent+spill、ehs014 reagent+food+spill、ehs044 spill；ehs028 错 reagent；伴随额外候选） |
| B1h GLM（task-53） | zhipu glm-4v-flash | 3263（实际含泄漏注释）/ `cf0a708452b54956` | 4/4 | **0/4** | 0 | **0 / 28 / 0** | 2/4（016,042） | 全 28 槽 `checked_not_found`；正常帧 0 label 风险对象；**无 unable**；抑制与静默漏报在 8 图不可分 | **0/4**（正例仍有 ehs014 reagent、ehs044 reagent 2 候选但均不中参考；ehs003 零候选且 6 对象无 label） |
| **clean v2** | Command Code deepseek-v4.1-flash | **3312** / `62fe5d87b0d046b9`（无泄漏注释） | 4/4 | **2/4** | 4 | 4 / 20 / 4 | 0/4 | 006/016：ppe+reagent；021/042：无候选、ppe/reagent unable；候选绑 5 对象；3/4 槽仅 conf0.5 | **未测**（预注册停止） |

跨臂读法（避免混淆归因）：
- **GLM B1f vs DeepSeek B1f**：模型/provider 不同，同 prompt 同帧。GLM 4/4 帧、4 槽（全 reagent，多为器皿/设备）；DeepSeek 4/4 帧、6 槽（并多出 006 ppe、016 spill），候选对象更泛。GLM 的 guard 有 10 mismatch/2 weak、006/042 needs_human；DeepSeek 该版 guard ok/0 human。**"独立模型更准"不成立**：正例命中 3/4 vs 1/4 只是来源标签口径下的方向性观测，同时正常 FP 仍 4/4、候选更多、延迟/成本更高（见 §6）。
- **DeepSeek B1f → clean v2（同模型，干净归因）**：候选帧 4/4→2/4，候选槽 6→4，候选绑定对象 25→5；006/016 留存、021/042 全部转 unable；006 reagent 4 无 label 容器→2 有 label 瓶，016 spill（纸箱）消失、改出 ppe；006 ppe 由"白大褂"措辞改为明确"未戴护目镜和手套"。**说明约束确实改变了事实锚定，但没有改变 006/016 的候选结论。**
- **B1h GLM vs clean v2**：两者都带候选依据块，但 B1h 实际 prompt 多了一行泄漏的 `# 构造说明…`（缺陷已随请求发出，sha `cf0a708452b54956`/3263 字），clean v2 是去注释后的同模型干净测试。B1h 正常 0/4 是 **28/28 checked_not_found + 正例命中 0/4** 换来的，且正例侧多贴 label 凑依据、被网关挡成人审；clean v2 没塌成全清（保留 4 个 unable、20 个 checked），但**正例一行未测**，不能假设抑制代价可接受。**B1h 的 0/4 不能当成功基线；clean v2 的 2/4 也不能当质量提升。**
- 参考标签：4 张正例来自 `real_ehs_clear_verified_labels.csv`，notes 为"图内可验证；来源标签待用户确认"→ 来源标签、非用户确认/非金标；4 张 normal 才是用户确认正常。上述"命中 1/4、3/4、0/4"仅为方向性参考命中，**不是召回/漏报**。

## 5. 预注册 `stop_no_expansion` 是否合理

**程序上：一致。** 预注册写死在脚本/JSON：正常候选 ≤1/4 且 parse 4/4 才 continue，否则 >1/4 stop；实际 2/4 > 1/4，parse 4/4 → 触发 stop_no_expansion，不请求用户确认正例、不扩样、不进默认；4 次调用与 raw 全存档。没有事后改口径。

**实质上：合理（建议维持）。**
1. **主指标未达标**：2/4 超过 1/4 继续线。同模型基线 4/4→2/4 只是名义上少 2 帧，n=4、单次 temp0、同 4 图复用，不构成 FPR 改善。
2. **"无候选"的 2 帧是弃权不是清白**：021/042 的 ppe/reagent=unable，0/4 帧全清；若不把 unable 当已核清，正常帧的"已核清"仍是 0/4；网关对这两帧还是 no_candidate、human_review=0——未解决的静默不确定性仍在。
3. **剩余候选的成因不是同一类，prompt 修不齐**：006 ppe 是 conf0.9 可见事实与用户 normal 定义的冲突（旧管线同图也误报，说明是定义/阈值问题）；006 reagent / 016 ppe / 016 reagent 是 conf0.5 远距小对象的低置信过度断言，属于可交给 guard/gateway 置信门或 prompt 置信语义，但即使全修也只到 1/4（见 §7 H1）。
4. **正例代价未测**：FP-only 设计下没测正例；B1h 已示警——抑制到 0/4 的同时正例命中 1/4→0/4 且 28 槽全 checked。clean v2 任何 FP 改善都不能在没测正例前被当作可用。
5. **成本/延迟上升**：同模型 normal 总 tokens +36.5%、completion +38.2%、上中位延迟 +43.0%，completion 峰值 6653（hidden reasoning 占 88.6%）；付出这些后仍是 2/4 帧有候选（且 2 帧无候选全靠弃权），边际收益不成立。

**预注册规则本身的可改进点（不影响本次决定，供以后）：**
- 本次 continue 线 ≤1/4 偏宽：即使 1/4 也仍有 1 个候选级 FP 帧，且 `no candidate` 未区分 unable 弃权与真正 checked_not_found；建议未来同时预注册 `candidate_frames`、`abstained_frames`（关键类 unable）、`cleared_frames`（关键类均 checked_not_found 且无候选）、`candidate_slots`、成本上限。
- 单臂 FP-only 无法防 B1h 式"压 FP 压没正例"；未来若做正例测试，应**同一次运行、同 params 双 arm**（正常+已确认正例），预先写死正例参考命中不显著低于同模型 B1f 基线的停止线（且正例标签先经用户确认）。
- n=4 无重复、同 4 图已被多轮 prompt 使用：对"≤1/4"这种 25% 粒度的阈值，单帧变化就是 25 个百分点；任何后续 prompt 比较应换新帧/扩到 ≥20 正常 + 每类正例若干，并报区间而非点值。
- 本次"continue"若触发也只是"先请用户确认正例标签"，不是放行/部署，所以偏宽阈值不至于造成危险；真正触发时仍应从严解释。

## 6. 成本 / 延迟（数字复核 + 口径校正）

### 6.1 同模型 normal 4 帧对照（唯一受控成本比较）

| 指标 | B1f 独立 normal（DeepSeek） | clean v2 normal（DeepSeek） | 变化 |
|---|---:|---:|---:|
| prompt_tokens 合计（每图） | 5,455（1,364） | 7,207（1,802） | +1,752（+32.1%；每图 +438） |
| completion_tokens 合计（每图） | 13,995（3,499） | **19,345（4,836）** | **+5,350（+38.2%）** |
| 其中隐藏 reasoning_tokens | 11,346（81.1% of completion） | **17,142（88.6% of completion）** | +5,796 |
| total_tokens 合计（每图） | 19,450（4,862.5） | **26,552（6,638）** | **+7,102（+36.5%）** |
| completion 峰值 | 4,330 | **6,653**（042） | +2,323（+53.6%） |
| 延迟范围 ms | 29,149–42,439 | **37,012–56,426** | 全面上移 |
| 延迟均值 ms | 34,815 | **46,890** | +12,075（+34.7%） |
| 延迟真中位 ms（n=4 中间两值平均） | 33,836.5 | **47,061.5** | +13,225（+39.1%） |
| 延迟"上中位"ms（脚本 sorted[len//2]） | 38,396 | **54,916** | +16,520（+43.0%） |
| 可见输出 raw_chars | 1,565–1,754（合计 6,617） | 1,015–1,835（合计 5,643） | 更短/相当 |

- **"median 54.9s" 口径**：脚本 `elapsed_ms_median` 取 `sorted(ms)[len//2]`；n=4 时是第 3 个值 = **上中位 54,916ms**。严格中位（第 2、3 均值）是 **47,061.5ms**；均值 46,890ms。两种说法都对，但应写明"上中位 54.9s / 真中位 47.1s"，不要把 54.9 当成唯一中位。B1f 独立报告里的"median 33,962ms"是 8 帧（含正例）脚本中位；normal 4 帧单独算是上中位 38,396 / 真中位 33,836.5 / 均值 34,815。**同口径可比的增幅是 +39%~+43%，报告主文的"B1f 34s/图 → clean v2 54.9s"约 1.6 倍，方向正确但混了 8 帧中位与 4 帧上中位。**
- **成本结构**：prompt 只占总 tokens 27.1%（7,207/26,552）；completion 占 72.9%，其中 **88.6% 是隐藏 reasoning tokens**，可见 JSON 仅 1,015–1,835 字符/图（平均 1,411 字）。提示词拉长 983 字（+42.2%）只带来约 +438 prompt tokens/图；成本与 37–56s 延迟主要是模型为满足"单行紧凑+自检/三态/语义依据"在隐藏思考里花掉的（2,840–6,005 reasoning tokens/图；042 最高 6,005 reasoning → 6,653 completion、56.4s）。**"紧凑输出"约束没省到生成成本。**
- 未发 max_tokens，4/4 `finish_reason=stop`，6,653 是正常完成不是截断；但这意味着单图 completion 可能到 6.6k+，成本/超时预算应按 ~7k completion、60s 级别留量（timeout 180s 本次未触）。

### 6.2 跨模型参考（非受控，仅预算直观）

| 正常 4 帧 | GLM B1f | GLM B1h | DeepSeek B1f 独立 | DeepSeek clean v2 |
|---|---:|---:|---:|---:|
| prompt chars | 2329 | 3263 | 2329 | 3312 |
| completion 合计（峰值） | 1,799（532） | 1,148（508） | 13,995（4,330） | 19,345（6,653） |
| total tokens（每图均） | 7,245（1,811） | 8,294（2,074） | 19,450（4,863） | 26,552（6,638） |
| 延迟上中位 ms | 10,890 | 5,426 | 38,396 | 54,916 |
| 延迟均值 ms | 9,006 | 6,601 | 34,815 | 46,890 |

- clean v2 相对 GLM B1f normal：total **3.66×**、completion **10.75×**、上中位延迟 **5.04×**；相对 GLM B1h：total 3.20×、completion 16.85×、上中位 **10.1×**。**跨模型/provider 只作预算量级，不是"prompt 更贵"的因果比较**；同模型 +36.5% total、+43% 上中位才是 prompt 归因。
- 每图平均成本：clean v2 **6,638 tokens、46.9s、completion 峰值 6,653**；换来 4/4→2/4 候选帧（且 2 帧为弃权）、仍 2/4 有候选。跨模型看，token 量比 GLM B1f 高约一个量级；同模型看，为 B1f 独立 normal 的约 **1.37 倍 tokens / 1.35–1.43 倍延迟**；**当前边际收益为负**。

## 7. 是否还值得任何 prompt-only 后续？

**决定：不值得；明确停止 prompt-only 迭代与扩样。**（维持 `stop_no_expansion`；不写 clean v3、不跑正例、不换默认、不碰 blind。）

理由（按证据强度）：
1. **预注册已触发 stop**；继续就是违反本 pilot 自己写死的规则。任何新 prompt 版本需要新预注册+新预算+新样本，不能沿用"≤1/4 再确认正例"的后门。
2. **剩余问题不是一个 prompt 措辞问题**：006 ppe 候选满足 prompt 的每一条字面规则且 conf0.9 事实可见，要压它只能改风险定义（"普通教学实验室未戴护目镜/手套是否算 ppe_missing"）或教它"别报"，后者会连带伤正例，且只凭 006 一帧拟合=过拟合。016 的两个候选与 006 reagent 是"conf0.5 对象当确定依据"和"距离导致看不清=illegible"——这可以在 prompt 里再写规则，但同 4 图已反复用过，结果不可外推；放在 guard/gateway 做确定性置信门更可审计、零 API 可回放。
3. **最优可证伪 prompt 假设（H1）的天花板也只有 1/4**：见下；要 0/4 必须再塞一条只从 006 推出来的政策规则，没有独立验证集/正例不可能证伪，B1h 就是"把 FP 压成 0 但正例也归零、28 槽全清白"的前车之鉴。
4. **成本/延迟已明显上升**（同模型 total +36.5%、上中位 +43%、峰值 6,653 completion、88.6% 隐藏 reasoning），而正例召回完全未知；再用提示词试错的期望信息量低、预算回报为负。
5. **更有价值的下一步不在 prompt**：用户定义澄清（PPE 范围、远距/无标签试剂瓶的管理含义、unable 的下游语义）、零 API guard/gateway 置信门与弃权上报、正例来源标签确认、扩样新帧。这些做完后若仍要找便宜独立模型/提示词，再以新预注册做 clean v3 才有意义。

### 7.1 若 Lead 否决"停止"、坚持再花一次最小预算：唯一可证伪的窄假设 H1（**不推荐执行，仅供存档/否决用**）

- **H1（置信/距离门）**：在 clean v2 上增加硬约束——"候选槽必须至少绑 1 个 `conf≥0.7` 的对象；`conf=0.5` 对象只能支撑 `unable_to_check`，不得单独作为候选依据；仅因拍摄距离/分辨率导致标签读不清时不得声明 `illegible/absent`，应 `unable_to_check`；ppe 缺失须面部/手部可见且 `conf≥0.7`。" 依据：clean v2 4 个候选槽中 **3 个仅由 conf0.5 对象支撑**（006 reagent：30×50/45×67px 两瓶；016 ppe：40×45px 人像；016 reagent：25×45px 瓶），仅 006 ppe（175×234px、conf0.9）不是。
- **可证伪预测（用现有 raw 机械重放即得，零 API）**：H1 生效后 016 两候选（o4、o2 均 conf0.5）应降为 unable、006 reagent（o3/o4 均 conf0.5）应降为 unable；**只剩 006 ppe 仍为候选 → 预测 candidate_frames 2/4→1/4、候选槽 4→1、候选对象 5→1；无法到 0/4**。0/4 必须再对 006 ppe 加"普通课堂/手持试管不算 ppe_missing"的政策条——那是用户风险定义，不是提示词技巧，不应由模型/脚本从 1 张图反推。
- **最小预算**：仅 4 次逻辑调用（同 4 张 normal，同一 Command Code `deepseek/deepseek-v4.1-flash`、temp0、json_object、不 send max_tokens、同 500px 图、同 prompt 存档 sha），HTTP ≤6（只允许 400 时去 response_format 的格式降级，无重试）；**不跑正例**（4 张正例来源标签仍待用户确认）。
- **停止条件（任一触发即停）**：parse<4/4 或任何截断；021/042 出现任何候选，或变成"全 checked_not_found / 0 unable"（说明又在编造已核清）；候选帧 ≥2/4（H1 被证伪）；006 ppe 仍在但 Lead/用户无法给出课堂 PPE 政策（到 1/4 也不得 onward）；任何一帧 completion 峰值明显超出现有 6,653 或延迟超出预算。
- **即使 H1 达到 1/4**：按旧规则也只是"请用户确认正例标签"，不得直接扩样/进默认；若用户确认正例标签后再同次运行正例+正常双 arm，预先要求正例参考命中不低于同模型 B1f 独立基线 3/4（或至少不把已确认正例打没）、正常仍 ≤1/4 且无全清，才谈下一阶段。**H1 最好结果仍留 1 个 FP 帧且未测正例，故不推荐。**

## 8. 能说 / 不能说 / 下一步

### 能说（有证据）
- clean v2（3312 字、sha16 `62fe5d87b0d046b9`，无泄漏注释）在 4 张**用户确认正常**非盲 dev 图上：**4/4 HTTP200、4/4 parse/strict_json、4/4 finish=stop、0 截断、guard 4/4 ok/violations 空/needs_human 0**；加长 983 字+853 字约束块未破坏格式。
- 正常候选帧 **4/4→2/4**（006、016 各 `ppe_missing + reagent_management`；021、042 无候选但 ppe/reagent 均 `unable_to_check`）；同模型同帧候选槽 **6→4**、候选绑定对象 **25→5**；28 槽分布为候选 4 / checked 20 / unable 4，**没有全清帧**。
- 4 个候选经 gateway 全部是 `rule_reentry_required`，**confirmed_findings=0、confirmed_emitted=false**，没有 confirmed 级 FP 输出；clean v2 未进默认、未替换 B1f。
- 证据锚定确有改善：021/042 的"玻璃器皿盛液→reagent"候选（原 8、9 对象）被消除并改 unable；016 的"纸箱标签→spill"候选被消除；006 reagent 从 4 个无 label 容器缩到 2 个带 label 依据的瓶；006 ppe 改为直接写"未戴护目镜和手套"（conf0.9）。旧管线在 006/016 的 food、spill 误报未复现。
- 006 的 ppe 候选不是幻觉：前景人员未戴护目镜/手套是可见事实（conf0.9），与旧管线同图 confirmed `ppe_missing` 一致，但**用户最终判 normal** → 属用户风险定义/policy 边界；prompt 是在忠实执行自己的规则。
- 016 两个候选都只由 `conf=0.5` 对象支撑：ppe o4（40×45px 远处小人，ev「人员未戴护目镜手套」）、reagent o2（25×45px 货架瓶，ev「架上试剂瓶标签字迹模糊」）→ 低置信过度断言；006 reagent 亦然（两瓶均 conf0.5）。全 4 槽中 3 槽仅靠 conf0.5。
- guard 放行不等于正确：guard 只查格式/属性措辞一致，不查 conf/像素/风险阈值；gateway 只查 person/标签风险词；**故 `ok / human 0 / rule_reentry_required` 是机制预期，不能当证据充分**。
- 预注册 stop 被正确触发（2/4>1/4），未扩正例/未扩样；`stop_no_expansion` 合理。
- 成本/延迟：**total 26,552 tokens**（prompt 7,207 / completion 19,345；均 6,638/图）、**completion 峰值 6,653**（其中 reasoning 6,005）；耗时 37.0–56.4s、均值 46.9s、**真中位 47.1s / 脚本上中位 54.9s**；相对同模型 B1f normal：total +36.5%、completion +38.2%、上中位 +43.0%、真中位 +39.1%；隐藏 reasoning 占 completion 88.6%，prompt 仅占总 tokens 27.1%。
- B1f GLM（4/4 候选帧、正例 1/4、guard human 2/4 normals）与 B1h（0/4 候选但 28/28 checked、正例 0/4、含泄漏注释）仅作方向性对照；B1h 的 0/4 不是质量基准。

### 不能说（明确禁区）
- 不能说 clean v2 降低了真实 FPR / 正常误报率减半 / 可验收；n=4 非盲 dev、单次 temp0、同 4 图反复用、无重复无区间；"2/4"不是 50% FPR；没有正例，**不能声称召回保持/提升或漏报下降**。
- 不能说 021/042 是"正常已核清/通过"：它们只是 ppe/reagent=unable 的弃权，且 gateway 对无候选的它们 **human_review=0、no_candidate**；若下游视 unable 为未核实，则 0/4 帧清白、0/4 帧被核清。报告"2/4 无候选"必须同时写"其中 2/2 是弃权"。
- 不能说 clean v2 优于 GLM B1f/B1h 或"比 B1f 更安全"：GLM vs DeepSeek 是跨模型/跨 provider，B1h 含已发出的泄漏注释；正例未测；B1f GLM 的 1/4 正例命中 vs clean v2 未测不可比；B1h 是反例不是基线。
- 不能说 clean v2 的正例召回不受影响、不会静默漏报：未测正例，4 张正例来源标签仍待用户确认；B1h 已在同 4 正常+4 正例上展示"候选归零但正例命中 1/4→0/4、28 槽全 checked"的代价。
- 不能说 guard ok / needs_human 0 / violations 空说明候选正确或证据充分；不能说 `rule_reentry_required` 等同 confirmed；gateway confirmed=0 只说明不变式，不说明规则重入后不会 FP。
- 不能说"用户确认的 006/016 只是噪声"或"候选其实正确"：用户最终判 normal，旧管线在同图的 confirmed 是旧管线误报；这是用户定义与 prompt 定义的冲突，应以用户定义校准，而不是反过来改参考。
- 不能说 prompt-only 能独立修好 006 ppe 而不改风险定义；不能说 006/016/021/042 的结论可外推到 blind_v1/blind_v2 或真实域。

### 下一步（按优先级；均不需本任务再调 API）
1. **执行停止**：clean v2 归档为 shadow 实验（保留 raw/sha/预注册），不写 clean v3、不跑正例、不扩样、不替换 B1f、不进默认、不碰 blind。task-37/提示词 API 线继续停放，除非用户重新给预算+新预注册。
2. **请用户/Lead 澄清 3 个定义问题**（这是剩余 FP 的真正钥匙，零 API）：
   - `ppe_missing`：普通教学实验室里"人员未戴护目镜/手套手持试管"是否算风险？若不算，要求目镜/手套的触发条件是什么（接触危险化学品/明火/特定操作）？（006 的 conf0.9 候选完全符合现行 prompt 规则。）
   - `reagent_management`：远距/分辨率不足而看不清标签、或普通试剂架上未见标签的瓶子，是否算管理风险？"标签真模糊/缺失"与"这张图看不清"如何区分（是否应只给 `unable_to_check`）？
   - `unable_to_check` 的下游语义：是"待核实/人审"还是"不告警放行"？若前者，gateway 当前的 `no_candidate` 会静默放过 021/042 的 4 个 unable 槽；若后者，需接受"无候选≠已核清"的验收口径。
3. **零 API 的 guard/gateway 置信门（shadow，建议另开任务，按写范围单独评审）**：用 clean v2 raw 离线回放验证——候选仅由 conf<0.7 对象支撑时加 `low_confidence_only` 弱信号→`human_review`（不是 rule_reentry_required）；`conf=0.5` 对象不得声明 `illegible/absent` 等需可见的事实；无候选但关键类 unable→`no_candidate_with_abstention` 进人审队列（当前 no_candidate human_review=0）。预期离线重放：clean v2 4 候选 3 个（006 reagent、016 ppe/reagent）降 human_review、006 ppe 仍 rule_reentry；**零 API 即可量化**，比再写 prompt 更可审计、可回滚。
4. **标签/数据补齐（再做任何 prompt/模型比较之前）**：先请用户确认 4 张 real_ehs_clear_verified 正例来源标签；正常对照扩到 ≥20 张（normal30 池另有 26 张，CSV 已记"用户确认正常"，本轮未用）、正例按 7 类覆盖 ppe/bulging/packaging 等；每次实验同次运行正常+正例双 arm、新帧/换帧、重复温度、预注册 candidate_frames/abstained/cleared/正例命中/成本；不做 blind_v1 调参，blind_v2 仍需授权/冻结。
5. **若用户明确重新授权 prompt 线**：先做 H1 的零 API 离线重放核预测（应只剩 006 ppe），再决定是否花 4 次调用；按 §7.1 的预算/停止线执行，达不到"H1 预测 ≤1/4 且无全清/正例无损"即停，到 1/4 也不得自动扩样。**不建议由 Lead 自行启动。**

## 9. 证据索引 / 复核边界

| 证据 | 位置 | sha256_16 / 说明 |
|---|---|---|
| clean v2 pilot JSON | `reports/fusion/prompt_clean_v2_normal_fp_pilot.json` | `54f292676b9e9d5a`；59252B |
| clean v2 pilot MD | `reports/fusion/prompt_clean_v2_normal_fp_pilot.md` | `f3563afbf7bdffcf` |
| clean v2 raw responses | `reports/fusion/prompt_clean_v2_normal_fp_pilot_work/raw_responses.json` | `5c931cdede0da0c3`；4 帧 raw/parsed/guard，47123B |
| clean v2 HTTP log | `.../prompt_clean_v2_normal_fp_pilot_work/http_log.json` | `dfbbe1fe74026ac9`；4×200，无重试 |
| clean v2 脚本 | `scripts/prompt_clean_v2_normal_fp_pilot.py` | `db13c91084aff837`；重建 prompt 得 3312 字/sha16 `62fe5d87b0d046b9` |
| B1f 独立 probe JSON/MD/raw | `reports/fusion/a4_independent_vision_dev_probe.{json,md}`、`..._work/raw_responses.json` | `493779f4fd2c3874` / `04ab6305763f62de` / `afdeb72ef5fbb612` |
| B1f GLM shadow JSON/raw | `reports/fusion/dev_prompt_guard_shadow.{json}`、`..._work/raw_responses.json` | `a1f648e3d423b765` / `dfe2bc02a87287a9` |
| B1h GLM pilot JSON/raw | `reports/fusion/dev_b1h_candidate_basis_pilot.{json}`、`..._work/raw_responses.json` | `37092704af1d5d37` / `974d745e17f5f05b` |
| guard / gateway 源码（只读） | `src/facts_v2_guard.py`、`src/fact_candidate_gateway.py` | `f5bbb7e0b3535072` / `391f3200ee4f2338` |
| normal 标签溯源审计 | `reports/fusion/dev_reference_label_provenance_audit.md` | `92c401a5e82fd74a` |

- 以上 sha 为本报告生成时（2026-12-19 13:xx +08）只读计算；若并发任务后改文件请重算。
- 复核方式：只读 Python 解析 JSON/MD/raw/guard 输出并汇总；未写任何探针、未调任何 API、未改任何其他文件；本报告是唯一写入。
- 引用关系：clean v2 的 `prompt` 内容由脚本重建验证（sha 与 pilot JSON 一致）；`a4_independent...` 与 `dev_prompt_guard_shadow` 同 B1f prompt sha `778738facd9ae5d6`；B1h 实际 sha `cf0a708452b54956`（含泄漏注释，见 `dev_b1h_candidate_basis_pilot.md`）。
