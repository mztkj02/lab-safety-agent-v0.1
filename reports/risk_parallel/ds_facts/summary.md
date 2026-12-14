# DeepSeek 逐图结构化事实（ds_facts）与 GLM 基线差异

## 0. 交付与用法

- 目录：`reports/risk_parallel/ds_facts/`，每张图一个 `<样本名>.json`，共 **11** 个；本文件为 `summary.md`。
- 方法：只用 `read_image` 逐张查看原图（并对局部做裁剪放大确认），没有使用 YOLO/检测器框，也没有借用 GLM 的 `risk_facts` 文本。`bbox_norm_xyxy` 是用原图像素手工量出的归一化框。
- 基线：`reports/risk_parallel/fn_fix_full43_v2/multi/<sample>_report.json`（`glm-4v-flash`，2026-12-14 06:59 左右，43 张全量）。下文“GLM”均指这一版 `findings`/`risk_facts`。`glm54_targeted_v2` 未作为基线（DS 标注时仍为空目录）。
- 兼容性：每个 JSON 都含 `scene_description / items / extra_items / relations / ppe_checks / reagent_checks / spills / obstructions`，另有 `scene_zone / zones` 与元数据。**全部观测对象都放在 `items`，`extra_items` 恒为 `[]`**：本批没有既有登记清单需要“追加/纠正”，且项目 `src/risk_rules.evaluate_risk(facts)` 只读 `facts["items"]`；这样可直接 `evaluate_risk(json.load(...))`，无需下游再合并，也不会因重复 id 产生双份 finding。
- 已用项目 `.venv` 实跑：①11 个 JSON 可解析；②必需字段齐全；③id 唯一；④所有 relation 的 `left_id/right_id`、reagent_checks 的 `item_id` 都存在；⑤bbox 均为 `0<=x1<x2<=1, 0<=y1<y2<=1`；⑥`evaluate_risk(facts)` 全部正常返回（0 个异常）。
- **距离口径**：`distance_cm` 全部为 `null`、`distance_verified` 全部为 `false`（无标尺，不估厘米数）。`directly_adjacent=true` 仅表示肉眼可见的紧邻/边缘相接；`touching=true` 只用于确实看到接触的情况（food_05 的烧杯坐在电热板上）。规则会把 `directly_adjacent=true` 当作零距离紧邻，故下表 confirmation 里出现的“相距 直接接触/紧贴”是规则措辞，不是 DS 声称量到了 0 cm。
- `spills` 全部为 `[]`：11 张图没有一张见到明确的液体滩（下表的 uncertain 里也没有 spill 项）。
- 下文“DS 规则复跑”= 把本批 JSON 直接喂 `src/risk_rules.evaluate_risk` 的结果（只作为事实与规则是否自洽的检查，不是新评测口径）。

### 0.1 DS 事实 → 规则复跑 与 GLM 基线总表

| # | 样本 | DS 事实规则复跑（confirmed / uncertain） | GLM 基线 `fn_fix_full43_v2`（confirmed / uncertain / rejected） | 一句话差异 |
|---|---|---|---|---|
| 1 | synth_flammable_near_heat_02 | flammable ×1 confirmed | 0 / 2 / 3（无 flammable） | GLM 没把纸巾当可燃物；火焰对象记成 `heat_source` 但 `kind=combustible`，关系还连到虚构 `plastic_vessel` |
| 2 | synth_flammable_near_heat_03 | flammable ×3 confirmed | 0 / 5 / 0 | GLM 只有 heat→量筒 一条 `distance_cm=10`（且量筒不是可燃 kind）；漏洗瓶、纸巾 |
| 3 | synth_flammable_near_heat_04 | flammable ×3 confirmed | 1 / 0 / 4（唯一的 confirmed 是误加的 reagent） | GLM 把 flammable 判 rejected（same_surface=false），还把蓝液烧瓶当缺标签试剂 confirmed；蜡烛未作热源 |
| 4 | synth_food_or_drink_05 | food ×1 + ppe ×1 confirmed | 3 / 0 / 1（food、reagent、ppe） | 两边都确认 food；GLM 只敢说“未戴手套/护目镜看不清”，还多一个 reagent confirmed |
| 5 | synth_ppe_missing_03 | ppe ×2 confirmed | 0 / 2 / 1 | GLM 两行 PPE 的 gloves 是 null；DS 看到双手裸露，明确 `gloves=false`，于是 confirms |
| 6 | 14829613 | 1 uncertain（ppe） | 0 / 1 / 2 | 两边最终都没有 confirmed；GLM 有两条互相矛盾的 PPE 行（goggles=false/coat=false 那条无面部依据） |
| 7 | 4031319 | 1 uncertain（背景男 PPE 未知项） | 0 / 0 / 1 | GLM 把两人都写成全 PPE 齐全、还把显微镜等写成 reagent_checks；DS 只确认前景女齐全，背景男失焦项留 null |
| 8 | 7230876 | 0 finding | 0 / 2 / 0 | GLM 因 `face_visible=false` 让 goggles 变 unknown → 2 条 uncertain；DS 看到两人脸/眼防护可见且齐全 → 无 finding |
| 9 | 8531365 | ppe ×1 confirmed | 0 / 0 / 3（ppe rejected） | GLM 写 goggles=true → 被按“非化学任务”驳回；DS 清楚看到未戴护目镜/手套 → confirmed |
| 10 | synth_reagent_management_02 | reagent ×4 confirmed + ×2 uncertain | 1 / 0 / 1 | DS 逐瓶数出 6 只玻璃试剂瓶（2 只旧标签 illegible、2 只 missing；2 只被遮挡 unknown）；GLM 只有 3 个 item + 1 条孤立 label 行 |
| 11 | synth_spill_or_obstruction_02 | spill_or_obstruction ×3 confirmed | 1 / 3 / 0（唯一 confirmed 是误加的 food） | GLM 找出了 box2 但 3 条 obstruction 全 uncertain，另把“瓶子”判成 drink confirmed；DS 三条障碍物均齐全 |

---

## 1. synth_flammable_near_heat_02

- 文件：[synth_flammable_near_heat_02.json](synth_flammable_near_heat_02.json)。5 个 items，1 条 relation，无 ppe/reagent/spill/obstruction。
- **关键发现**：台面中央玻璃量筒的**筒口有灯芯与明火**（`heat_burning_cylinder`，kind=heat_source，active=true，conf 0.95），量筒置于玻璃培养皿中、内有浅黄色液体；右侧紧邻一大卷白色纸巾（`paper_towel_roll`，kind=combustible，material=paper，hazard_class=combustible，conf 0.97）——同一黑色台面、无隔挡，直接紧邻但厘米未知；另有敞口宽口玻璃瓶（白色残留，`open=true`）及取下的瓶盖、玻璃培养皿。
- **DS 规则复跑**：`RR-FLAMMABLE-HEAT-001 confirmed (0.85)`，1 条；无其他 finding。
- **与 GLM 差异**：
  - GLM 最终 0 confirmed / 2 uncertain / 3 rejected，完全没抓到 flammable。其 `risk_facts` 的 `scene_description` 把火焰叫“点燃的蜡烛”；热源项是 `id=heat_source, name="heat source", kind=combustible, category=combustible`（分类自相矛盾）；又编出 `plastic_vessel`（kind=combustible）并给它两条 `distance_cm=10/0、distance_verified=true` 的关系——没有任何量尺依据；纸巾 `inst_396c…卫生纸卷` 仍是 `kind=其他仪器`、无 hazard_class，未进燃料候选。
  - GLM 另有 1 条 reagent label uncertain、1 条 spill uncertain、3 条 obstruction rejected（都是 `obstructs=false` 或对象不匹配的噪声）。DS 事实里这些都无对应证据。
  - 左侧玻璃瓶：GLM 只写“玻璃瓶”、并在事实里设 `sealed=true/open=false`；DS 看到**盖子已取下、瓶口敞开**且内壁白残留，但不把它叫乙醇。金标文字里的“乙醇瓶”在本图**没有可读标签**，DS 不给 flammable/identity_source 佐证（不能猜化学身份）；只凭“敞口”不足以确认易燃。
  - 量筒 **带 100 mL 刻度**，不是“蜡烛”；也没有证据说液体是乙醇。DS 的 `hazard_class` 只给了确定可燃的纸卷。

## 2. synth_flammable_near_heat_03

- 文件：[synth_flammable_near_heat_03.json](synth_flammable_near_heat_03.json)。7 个 items，3 条 relation。
- **关键发现**：黑色电加热套（红色旋钮、**绿色指示灯亮**）内坐圆底烧瓶（无色透明液体，上接带刻度竖直玻璃柱，侧支管连白软管）→ `heat_mantle` kind=heat_source, active=true, conf 0.88。加热套**左侧同一台面上紧邻**：半透明塑料量筒（`plastic_graduated_cylinder`，material=plastic，conf 0.95）与棕色半透明塑料洗瓶（白色尖嘴盖，`plastic_wash_bottle`，conf 0.93）；**正前方**台面是揉皱的蓝印花纸巾（`paper_towel`，material=paper，conf 0.93）。三者均为 `kind=combustible`、`hazard_class=combustible`、`identity_source=structured_fact`。另有玻璃烧瓶/冷凝柱、铝箔。
- **DS 规则复跑**：flammable **confirmed ×3**（heat→量筒 0.88；→洗瓶 0.87；→纸巾 0.85）。无其他 finding。
- **与 GLM 差异**：
  - GLM summary=5 uncertain：2 条 reagent label、2 条 obstruction、1 条低分 spill，0 confirmed。其 facts 只有 heat→量筒 1 条 relation（`distance_cm=10、distance_verified=true`，是无依据的厘米数）；量筒仍 `kind=玻璃与塑料器皿`，无 hazard_class → 不进燃料候选。
  - GLM **完全没有输出洗瓶与纸巾这两个 item**（其 items 只有 vessel、加热套、量筒、两个未确认试剂）。DS 明确把量筒、洗瓶归为塑料可燃物，把纸巾归为纸可燃物。
  - GLM 把背景纸箱写成了 2 条 `obstructs=true/blocks_path=true` 的 obstruction（最终 uncertain，缺 corroboration），又把左下台面反光/阴影写成 liquid spill uncertain；DS 看无通道阻塞、无液体滩，不输出。
  - GLM 两个“未确认试剂”的 label unknown 也是噪声；DS 不把非识别容器当试剂。
  - 说明：加热套是否“工作”来自绿色指示灯与旋钮、无温度显示/无沸腾泡沫，故给的是中等偏上置信度 0.88（active=true）。若要求“指示灯亮≠已加热”，可把这个 active 视为待复核。

## 3. synth_flammable_near_heat_04

- 文件：[synth_flammable_near_heat_04.json](synth_flammable_near_heat_04.json)。7 个 items，3 条 relation。
- **关键发现**：画面中央偏右的玻璃罩（通风橱，斜置玻璃门）内，金属烛台上有一支**点燃的蜡烛**（`candle` heat_source active=true conf 0.96）。**罩外右侧同一台面**：紧贴罩底框的一大摞打印纸（上面放着笔，`paper_stack` paper conf 0.95）、纸堆下方一块揉皱棕色抹布（`cloth_rag` cloth conf 0.9）、纸堆后方一只带白色螺纹盖的白色半透明塑料桶（`plastic_jug` plastic conf 0.9；盖着，内容物身份未知）。三者都是可燃物。罩内左侧另有圆底烧瓶盛蓝色液体（`blue_flask`，身份未知，不判 hazard）。玻璃门斜置，未形成有效防火隔挡（`protective_barrier=false`）。
- **DS 规则复跑**：flammable **confirmed ×3**（heat→纸 0.88；→抹布 0.86；→塑料桶 0.82）。无其他 finding。
- **与 GLM 差异**：
  - GLM 的唯一 confirmed 是 **reagent_management**：给“圆底烧瓶”安了 `label_status=missing/detached、check_complete=true、label_region_visible=true`（且同一 item 同时有 present/unknown 与 missing/detached 两条互斥 check），进而报标签缺失。DS 认为该圆底烧瓶是**玻璃器皿不是试剂容器**（无 labeled bottle 证据），不输出 reagent_checks；此 GLM confirmed 无依据。
  - GLM 对 flammable 只给出 1 条 relation：`未确认试剂 ↔ 圆底烧瓶`，`same_surface=false` → 规则 rejected「不在同一台面」。它**没有把蜡烛认成热源**，也没有把纸、抹布、塑料桶列为可燃物——这是 FN 的直接原因。
  - GLM 还把文件和笔当 obstruction（obstructs=true）→ rejected，并给 spill `kind=none` → rejected；DS 无 spill/obstruction。
  - 说明：金标说“通风橱外明火，敞口有机溶剂桶”；照片中蜡烛在斜置玻璃门后的玻璃罩内，那只塑料桶**白盖旋着**且标签不可读。DS 不把桶叫有机溶剂、不写 flammable 液体身份，只按塑料容器可燃+与火焰同台面紧邻的事实。玻璃门是否算隔挡是本图最大语义点：DS 记为斜置、非有效防火隔挡（false），所以仍报 flammable；如按“关闭的玻璃门=有效隔挡”口径，此项应降 uncertain。

## 4. synth_food_or_drink_05

- 文件：[synth_food_or_drink_05.json](synth_food_or_drink_05.json)。5 个 items，1 条 relation，1 条 ppe。
- **关键发现**：右侧一名穿白色实验服的女性坐在实验台边，把一只**白色敞口杯/食品罐举到嘴边正在饮用**。`drink_cup`：kind=drink，category=食品饮料，`zone=lab_bench`，conf 0.96，`sealed=false`。**PPE**：`face_visible=true, hands_visible=true, body_visible=true, goggles=false, gloves=false, coat=true`，task_type=unknown、chemical_handling=false，conf 0.88（侧脸可见，眼部没戴护目镜/安全眼镜；双手裸露，未戴手套）。台面：电热板 `hot_plate` kind=heat_source **active=null**（有暗红旋钮，但未见工作指示/沸腾，不猜）；其上玻璃烧杯（无色液体）；最左两只透明按压泵瓶，蓝白标签的**标签本体可见、但小字不可靠辨认**（只记为 bottle 物品，不当试剂、不做 label_precheck）。
- **DS 规则复跑**：food_or_drink confirmed（0.96，RR-FOOD-LAB-001）；ppe_missing confirmed（0.88，“未戴护目镜，且未戴手套”，RR-PPE-MISSING-001）。无 reagent finding，无 spill。
- **与 GLM 差异**：
  - 两边都确认 food_or_drink；DS 的物品是**白色敞口杯**（被举到嘴边），GLM 叫“纸杯”。这个杯子到底是纸/塑料不可判定，DS 未写 material。
  - **PPE**：GLM 的 ppe 行 `face_visible=false`，却同时写 `goggles=false`，规则只用了“未戴手套”一项；`task_type=chemical_handling`。DS 看到脸/眼部可见、没有护目镜，`goggles=false`+`gloves=false`，并如实写 task unknown/chemical_handling=false（她在喝饮料，不是在化学操作）→ DS 复跑是“未戴护目镜，且未戴手套”两条都中。
  - **GLM 多一条 reagent_management confirmed**（“未确认试剂”的 label_status=illegible、check_complete=true）。DS 查看：台面最左是两只透明 pump 瓶（蓝白标签，label 本体在瓶上但细字太小），不能据此确认试剂容器或“标签违规”；DS `reagent_checks=[]`，不支撑该 confirmed。
  - GLM 的 `hot_plate` 只作“磁力搅拌加热板”没填 active；DS 把它标为 kind=heat_source、active=null 并说明未知。
  - 金标说“敞口试剂瓶”，DS 看 pump 瓶是按压泵头、无敞口；不引用该说法。

## 5. synth_ppe_missing_03

- 文件：[synth_ppe_missing_03.json](synth_ppe_missing_03.json)。8 个 items，2 条 ppe，无 relation/reagent/spill/obstruction。
- **关键发现**：俯视实验台，台面散落白色粉末+少量棕色颗粒，摆满烧瓶/量筒/试管；`held_test_tube` 由画面**上方一只裸手的两根手指**拿着；`held_center_flask` 由画面**右侧伸入的两条裸露前臂、两只裸手**握持/托住。DS 分 **2 人**：`person_top`（上方，仅双手腕）、`person_right`（右侧，仅双前臂+手）。两人的 `hands_visible=true, gloves=false`；`face_visible=false → goggles=null`；`body_visible=false → coat=null`；task_type=chemical_handling、chemical_handling=true，conf 0.92。并未把“没看到脸”当“没戴护目镜”。
- **DS 规则复跑**：ppe_missing **confirmed ×2**（均为“未戴手套”，0.92；uncertainty 注明护目镜、实验服看不清）。无其他 finding。
- **与 GLM 差异**：
  - GLM 最终 2 条 ppe 全是 **uncertain**：它给两人的 `gloves=null`（明明裸手）。它的 `task_type=chemical_handling` 但**没有 `chemical_handling:true` 字段**，加上 gloves null → 被规则认为 task context unknown。DS 明确 `gloves=false` + `chemical_handling=true`。
  - GLM 拆成 `person_1=右上角`、`person_2=右下角`，把右边同一人的两条前臂拆成两人，且丢了上方那个人；DS 按可见的手臂归属：上方 1 人（双手拿试管），右侧 1 人（两臂扶烧瓶）。这条归属基于画面判断（不是身份识别）。
  - GLM 把试管、烧杯写成 `obstructs=true/in_walkway=true/blocks_path=true` 的 obstruction（最终 rejected）→ DS 无 obstruction。
  - 说明：金标写“无护目镜”，但本图没有人脸入镜；DS 对 goggles 只给 null，不确认“未戴护目镜”。能确认的是**未戴手套**。

## 6. 14829613

- 文件：[14829613.json](14829613.json)。4 个 items，1 条 ppe。
- **关键发现**：实验台前手部特写：一名戴**白色一次性手套**的人员双手握着一只小玻璃瓶（上，瓶口朝下）与带针头的透明一次性注射器（下）；针尖处有液体呈喷射/飞溅状。画面**只有前臂和双手**；小臂是黑白条纹针织袖，不能据此确认实验服。`person_1`: visible=true, face_visible=false→goggles=null, hands_visible=true, gloves=true, body_visible=false→coat=null, chemical_handling=true, task_type=chemical_handling, conf 0.95。另有托盘上失焦的棕色小瓶和白盖透明小瓶。
- **DS 规则复跑**：ppe_missing **1 条 uncertain**（0.49，`第1人可见，但部分PPE无法辨认：护目镜、实验服`），没有 confirmed；无其他 finding。
- **与 GLM 差异**：
  - 两边最终都没有 confirmed（GLM：1 uncertain ppe + 2 rejected spill）。但 GLM 写了**两条互相冲突的 PPE 行**：`person_1` 给 `goggles=false, coat=false, body_visible=false`（无面部/无身体却下结论）；另 `person_id="1"` 又给 coat=true、body_visible=true、goggles=null。DS 只有一行、按可见性给 null。
  - GLM 的 scene 是“使用注射器”；DS 补充：**针尖喷溅液体**、双手都戴手套、只有前臂入镜。
  - DS 不因“看不见脸”写 goggles=false；v2 标签把该图改判 ppe_missing（理由有人员未戴护目镜），本批事实不支持——与既有 `label_conflicts.md` 的“标签冲突”一致。

## 7. 4031319

- 文件：[4031319.json](4031319.json)。3 个 items，2 条 ppe。
- **关键发现**：前景右侧女性：**透明安全防护眼镜 + 蓝色一次性手套 + 白色实验服**，侧脸可见、双手调显微镜，`goggles=gloves=coat=true`，task_type=microscope_observation、chemical_handling=false，conf 0.95。左后方男性（背景失焦）：白色实验服可见 `coat=true`、侧脸可见 `face_visible=true`；眼部有暗色框架镜轮廓但**不能确认是防护镜** → goggles=null；**手未入镜** → gloves=null；task_type=unknown，conf 0.72。台面：显微镜，盛蓝色液体的锥形瓶/圆底烧瓶（均玻璃器皿）。
- **DS 规则复跑**：前景女 **无 finding**；背景男 → ppe_missing **uncertain**（0.49，未知项=护目镜、手套）。无 reagent/spill。
- **与 GLM 差异**：
  - GLM summary 只有 1 条 rejected spill，0 confirmed、0 uncertain。它在 `ppe_checks` 把 **两个人都写全 PPE 齐全**（goggles/gloves/coat 都 true，`face_visible=true、hands_visible=true`），连背景男的手套都断定了；DS 对背景男的手/护目镜留 null。
  - GLM 还生成了 5 条 reagent_checks，对象包括**显微镜、锥形瓶、未确认试剂**，有 present 也有 missing/detached（同一 item 两条矛盾），还带 1 条 bench obstruction rejected。DS 只把显微镜/烧瓶当器材/玻璃器皿，不生成任何 reagent_checks。
  - 前景安全眼镜/手套/实验服很清楚：与 v2 “改判 ppe_missing”的标签相反（既有两个标签冲突文件亦如此记录）；背景男失焦，不能拿他当“没戴护目镜”的 confirmed 依据。

## 8. 7230876

- 文件：[7230876.json](7230876.json)。2 个 items，2 条 ppe。
- **关键发现**：两名人员都穿**灰色连帽连体防护服**（coat 字段记 true，实际是 coverall，不是白大褂）、戴**透明防护眼镜**、白色口罩、白色一次性手套；`goggles=gloves=coat=true`。左侧人手持小瓶/试管；右侧人举起一只内有白色粉末/固体的玻璃烧杯。两人 `visible=face_visible=hands_visible=body_visible=true`，task_type=chemical_handling、chemical_handling=true，conf 0.93。台面还有烧杯、容量瓶等玻璃器皿。`scene_description` 明确非空（GLM 为空）。
- **DS 规则复跑**：**0 finding**（两人 PPE 全 true，无任何 missing/unknown）。无 other。
- **与 GLM 差异**：
  - GLM 最终 2 条 **ppe_missing uncertain**，0 confirmed。原因是它给两人的 `face_visible=false`（脸上明明戴着防护镜/口罩）→ 规则的 `_ppe_state` 把 goggles 变成未知 → “部分 PPE 无法辨认”。DS 改正 face_visible=true，且 goggles 明确 true。
  - GLM 的 scene_description 是空字符串；还有 4 个 items 但没写清两人是**连体防护服**。DS 的 scene 补全。
  - v2 标签把该图改判 ppe_missing；本图两副透明防护镜清楚可见，事实与标签相反（与 `label_conflicts.md` 一致）。

## 9. 8531365

- 文件：[8531365.json](8531365.json)。4 个 items，1 条 ppe。
- **关键发现**：女性居中坐在实验台前，穿白色实验服（袖口卷到前臂）、戴浅蓝色医用口罩，**没戴护目镜/安全眼镜**，**双手裸露**（右手蓝笔、左手按笔记本）在网格本上记录。`person_1`: visible=true，`face_visible=true, hands_visible=true, body_visible=true, goggles=false, gloves=false, coat=true`，task_type=data_recording、chemical_handling=false，conf 0.92。台面右侧白色试管架插绿/橙/浅绿液体试管、右侧带刻度烧杯（部分出框），背景有显微镜。
- **DS 规则复跑**：ppe_missing **confirmed**（0.92，未戴护目镜，且未戴手套）。无其他 finding。
- **与 GLM 差异**：
  - GLM 写 `goggles=true`（图上没有眼镜）→ 最后 ppe_missing 被 **rejected**，理由“当前任务为记录…非化学操作，不按化学操作 PPE 缺失上报”（3 rejected / 0 effective）。
  - DS 的 `goggles=false, gloves=false, coat=true, task_type=data_recording, chemical_handling=false`；按项目规则“护目镜要求独立于任务类型”，即便记录数据也 confirm。也就是说 GLM 的 rejected 是错在 goggles=true，不是规则该 reject。
  - GLM 还给显微镜、笔记本、笔、试管、试管架、lab_coat 都生成了 label precheck（unknown/不可见）；DS 不对这些非试剂器材做 `reagent_checks`。
  - 这图是四张 ppe 标签改判中唯一**有图像支持**的：脸部清晰、未戴护目镜；v2 ppe_missing 与 DS 所见一致。

## 10. synth_reagent_management_02

- 文件：[synth_reagent_management_02.json](synth_reagent_management_02.json)。6 个 items（全部 kind=reagent_container、is_reagent=true），6 条 reagent_checks，无 relation/spill/obstruction/ppe。
- **关键发现（逐瓶）**：
  1. `amber_back_left` 后排左大棕瓶（深色盖）— 可见部分无完整标签，**被前排瓶挡住部分 → label_status=unknown, complete=false, region=true**, conf 0.8。
  2. `amber_front_left` 前排左大棕瓶（黑盖）— 瓶身有磨损的蓝黑旧标签，字/图不可辨 → **illegible, complete=true, region=true, ghs_visible=false**, conf 0.92。
  3. `clear_white_cap` 后排中透明瓶（白盖）— 可见面无标签 → **missing, complete=true, region=true, ghs=false**, conf 0.84。
  4. `clear_center` 中间透明瓶（旧盖）— 被泡沫托架/其他瓶部分遮挡 → **unknown, complete=false**, conf 0.8。
  5. `clear_gray_cap` 右中透明瓶（灰金属盖）— 左侧残留撕裂白旧标签、无字可读 → **illegible, complete=true, region=true**, conf 0.84。
  6. `amber_right` 最右棕瓶（白盖）— 可见正面无标签 → **missing, complete=true, region=true**, conf 0.86。
  - 六瓶均 `open=false, sealed=true, placement="shelf"`；无任何可辨认的 GHS 危险象形图。`label_text=""`。
- **DS 规则复跑**：reagent_management **confirmed ×4**（clear_white_cap missing 0.84、clear_gray_cap illegible 0.84、amber_front_left illegible 0.92、amber_right missing 0.86）；**uncertain ×2**（amber_back_left、clear_center 标签状态 unknown）；无其他 finding。
- **与 GLM 差异**：
  - GLM `risk_facts` 只有 **3 个 item**：1 个棕色玻璃瓶 + 2 个“透明塑料瓶”，还把一个瓶子错叫塑料；DS 逐瓶数出 **6 只**（3 棕+3透明）全是玻璃/旧玻璃瓶，并按位置编号。
  - GLM 的 reagent 事实只有 **1 条孤立 `bottle1` label=missing, complete=true, region=true**（`item_id` 与 items id 不匹配；该版最终因规则修复/补漏变成 1 条 confirmed，location unknown）。DS 的所有 `item_id` 直接对应 items，且逐瓶给出不同状态（2 illegible、2 missing、2 unknown）。
  - GLM 另有 2 条 `bin1/bin2 kind=bin obstructs=false` 的 obstruction rejects（最终 1 条 rejected）；DS 不把泡沫托架/试剂架边当通道障碍物。
  - GLM 把 clear 瓶误作塑料；DS 看到的是积灰的透明/琥珀**玻璃**瓶。这对“塑料可燃近热”没有影响（本图无热源），但影响材料事实。

## 11. synth_spill_or_obstruction_02

- 文件：[synth_spill_or_obstruction_02.json](synth_spill_or_obstruction_02.json)。6 个 items，3 条 obstructions，spills=[]。
- **关键发现**：办公室风格实验室/库房，两侧白色实验台。**中间过道**从前景到中景被：一个大敞口纸箱（`carton_front`）、多只堆叠纸箱（`cardboard_pile`）、一大摞米色塑料筐（`beige_crates`）、黑色塑料周转筐（`black_crates`）、叠在台边的蓝色塑料箱（`blue_crate`）、一辆带轮金属推车（`trolley`，车上堆有瓶子纸盒等杂物）占满。`scene_description` 直接写出“过道被…堵住；地面干燥，未见明显液体滩”。
  - `obstructions` 三条：`obs_cardboard_boxes`（0.95）、`obs_plastic_crates`（0.95）、`obs_trolley`（0.93）——全部 `obstructs=true, in_walkway=true, blocks_path=true, blocks_exit=false, source=obstruction_precheck`，evidence 里保留“纸箱/塑料筐/推车”“过道”等对象+路径词。`blocks_exit=false` 因为画面里看不到出口，不猜。
- **DS 规则复跑**：spill_or_obstruction **confirmed ×3**（过道阻塞），无 spill finding。
- **与 GLM 差异**：
  - GLM 最终 **唯一 confirmed 是误加的 food_or_drink**：它把 cart 上的一只“瓶子”标 `kind=drink, zone=lab_bench`（图上那只是模糊的普通瓶子，没有饮料标识）；DS 不认任何 drink，**无 food finding**。
  - GLM 的 3 条 obstruction（box1 左侧工作台下方、box2 中间走道、crate1 右侧工作台前方）**全 uncertain**：box1/crate1 被它自己设成 `blocks_path=false`，而且 `scene_description` 完全没提“过道/堵”（只说“摆放着各种物品”），`items` 的 location 还是“墙边”→ 触发 wall_storage 毒化/缺 context。DS 的 scene 与 location/evidence 都明确说“过道堵塞”，3 条全部 confirmed。
  - GLM 的 item 只有纸箱、塑料篮子(右侧)、“瓶子(drink)”等 5 条（含重复）；DS 把纸箱、米色/黑色塑料筐、蓝色箱、推车都列出来并给 bbox。
  - 本图**没有液体滩**（GLM 也无 spill），GLM 的“纸箱/塑料瓶 food”问题在 DS 全部纠正。

---

## 12. 跨图注意事项（给 lead 的边界声明）

1. **化学身份不猜**：11 张图里没有任何一个容器有*可读的*化学品名/浓度标签，故 DS 未给任何试剂命名乙醇、丙酮等；`hazard_class=flammable` 一次也没用（只用 `combustible` 的实物：纸张、塑料、抹布）。金标文字中的“乙醇瓶/有机溶剂桶”属于人类标注推断，DS 不背书。
2. **PPE 只有明确看到才 false**：14829613 无面部→goggles=null；ppe_missing_03 无面部/身体→goggles=coat=null（但手套露出，明确 false）；4031319 背景男失焦→goggles/gloves=null。7230876 两人、4031319 前景女、8531365 的护目镜结论都有放大裁剪确认。
3. **v2 标签冲突**：本次 11 张的 `label_conflicts.md` 中 4 张 v2 改判 ppe_missing 的图：
   - **8531365** 图像支持 ppe_missing（脸部清楚、没有护目镜；DS 事实给出 confirmed ppe_missing）；
   - **4031319 / 7230876** 图像清楚显示透明防护眼镜（723 两人都有；403 前景女有，背景男失焦不可判）→ 不支持“goggles=false”的 confirmed；
   - **14829613** 没有面部入镜 → 不能确认 goggles。
   这 4 张中有 3 张的 v2 标签与像素证据冲突（与 `label_conflicts.md` 一致），不能把“DS 没有确认 ppe_missing”当漏报。
4. **不确定项未强行填满**：14829613 ppe uncertain 1 条、4031319 背景男 ppe uncertain 1 条，是 DS 故意留的 `null` 结果；reagent_02 的 2 条 uncertain 也是遮挡造成。按项目规则，这些只应人工复核，不应升级 confirmed。
5. **直接紧邻而非量距**：所有关系均 `distance_cm=null/distance_verified=false`；`directly_adjacent=true` 是“肉眼紧邻”的 qualitative 事实（无尺），并被规则当作零距离使用。如果 lead 想跑“严格仅 distance_verified==true 才确认”的口径，则 3 个 flammable 样例会全部变 uncertain，因为图上根本没有可量尺；这正是 GLM 之前“编 10 cm”的动机，DS 不编。
6. **文件可复算**：每个 JSON 可直接 `json.load` 后调用 `src.risk_rules.evaluate_risk(facts)`；本次逐份校验（必需字段、id 唯一、relation/reagent 引用存在、bbox 合法）为 0 错误，复跑结果即 §0.1 表。标注与校验用的一次性脚本不随附。
