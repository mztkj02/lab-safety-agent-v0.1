# Web 原始图逐张结构化事实（ds_facts_full/web）

## 0. 交付、范围与校验

- 交付目录：`reports/risk_parallel/ds_facts_full/web/`。含 **18** 个 JSON：`web_<CSV数字ID>.json`；本文件为 `summary.md`。旧 `reports/risk_parallel/ds_facts/` 目录未改动，未改任何核心代码。
- **数量核对**：`data/web_labels_test_v2.csv` 共 43 行，`file_path` 以 `data/web_raw/` 开头的恰为 **18** 行（任务描述里的“约21张”与当前 CSV/目录不一致；`data/web_raw/` 里另有 17 张不在本 CSV 筛选范围内的图，未纳入）。
- 方法：18 张原图均用 `read_image` 逐张查看；对 4031319、7230876、8851786、9243559、9243751 另做局部裁剪/放大核对（脸、护目镜、手、台面小物、背景装置）。`bbox_norm_xyxy` 为可选项，本批统一**不输出**，不做像素级假精度；所有事实均为目视定性描述。
- 每个 JSON 均含 `scene_description, items, extra_items, relations, ppe_checks, reagent_checks, spills, obstructions, scene_zone, zones`，并附 `sample_id, image, source_image, image_size_wh, annotation_source`。
- 全批 `extra_items=[]`、`relations=[]`、`reagent_checks=[]`、`spills=[]`、`obstructions=[]`；未输出任何 `drink/food` 物品、未识别任何具体化学身份、未编造厘米距离（无 relations，因而没有 `distance_cm`；未使用标记尺，全部未做 `distance_verified=true` 的距离断言）。
- 校验已通过（项目 `.venv`）：18 个文件均可 `json.load`；必需字段齐全；`extra_items=[]`；每个文件 items id 唯一；所有 relation 的 `left_id/right_id`、reagent_checks 的 `item_id` 引用均存在（本批无此类引用）；`evaluate_risk(facts)` 18/18 正常返回，无异常。规则复跑仅作为“事实与规则是否自洽”检查，不是重标定。

## 1. 总表（CSV 标签 → 目视事实 → `evaluate_risk` 复跑）

| 样本 | CSV risk_type | 目视事实要点（items / PPE） | `evaluate_risk` 复跑 |
|---|---|---|---|
| web_10419527 | normal | 5 只盖好的培养皿，菌落/培养基/手写标签；无人员 | 0 finding |
| web_12703057 | normal | 黑色台面上的自动分析仪（cobas c 111）+ 后方仪器、椅；无人员 | 0 finding |
| web_14829613 | ppe_missing | 仅双手/前臂入镜：白色手套=true，脸不可见→goggles=null、coat=null；针尖处液体飞溅状 | ppe_missing **uncertain** ×1（未知项：护目镜、实验服） |
| web_18471527 | normal | 空无一人的电子/工程实验教学间；桌间可见过道，无堵塞物 | 0 finding |
| web_4031319 | ppe_missing | 前景女：护目镜/蓝手套/白大褂全 true；背景男失焦，护目镜、手套留 null | ppe_missing **uncertain** ×1（仅背景男：上下文/PPE 未知） |
| web_4031524 | normal | 两人均白实验服+透明包覆护目镜+蓝手套，持夹板笔核对记录 | 0 finding |
| web_6285355 | normal | 仅一只浅青绿色手套的手拿绿色管帽采血管；无脸/身体 | ppe_missing **uncertain** ×1（仅因面/身不可见，不是发现缺失） |
| web_6627687 | normal | 离心机旁仅见戴手套的双手和青绿色防护衣袖；在装橙色管帽采血管 | ppe_missing **uncertain** ×1（部分 PPE 不可判） |
| web_7230876 | ppe_missing | 两人均灰连体防护服+口罩+防护眼镜+手套，均 true；举烧杯/捧小管 | 0 finding |
| web_7518749 | normal | **不是实验室**：暖光餐饮/水烟场所，五只水烟壶；scene_zone=outside_lab | 0 finding |
| web_8442029 | normal | 白色试管旋转混匀仪，上面是红橙盖采血管；无人员 | 0 finding |
| web_8531365 | ppe_missing | 女性白大褂+口罩，**无护目镜、双手裸露**写记录（脸清楚） | ppe_missing **confirmed medium** ×1 |
| web_8533087 | normal | 多支无塞玻璃试管/量筒盛彩色液体；漏斗、圆底烧瓶等；无人员 | 0 finding |
| web_8851081 | normal | 试管架上一排管口无塞的彩色液体试管；无人员 | 0 finding |
| web_8851786 | ppe_missing | 主操作者白大褂+黑手套，但戴的是**普通框架眼镜**、正在滴定类操作；身后另见一只蓝手套手 | ppe_missing **confirmed high** ×1（男1）+ **uncertain** ×1（仅露手的人2） |
| web_9243372 | normal | 白色连帽防护服+口罩+透明安全护目镜+蓝手套，双手各持彩液试管，显微镜在前 | 0 finding |
| web_9243559 | normal | 玻璃导出管下悬液滴、对准敞口瓶；背景橙红液圆底烧瓶及白色底座（是否加热未知） | 0 finding |
| web_9243751 | normal | 女：护目镜**推到头顶未遮眼**（脸清楚）；男：眼贴目镜无法确认护目镜、手未入镜；蓝手套可见 | ppe_missing **confirmed medium** ×1（女）+ **rejected** ×1（男，非化学观察规则分支） |

复跑合计：**confirmed 3 条**（web_8531365、web_8851786、web_9243751 的女）、**uncertain 5 条**（web_14829613、web_4031319、web_6285355、web_6627687、web_8851786 的人2）、rejected 1 条（web_9243751 的男）。其余风险类型均 0 finding。`uncertain` 是缺可见性事实/上下文的设计结果，**不等于已确认违规**。

## 2. 与 CSV 标签/证据的显著差异（整合时优先看）

1. **web_7518749（场景身份不对）**：CSV 写“玻璃酒精灯与蒸馏装置陈列，未点燃”，并归 normal。实际图像是暖色灯光下的餐饮/水烟吧台，五只细长立杆、托盘、玻璃底座的 **hookah/shisha 水烟壶**，背景是虚化串灯/桶/瓶影，不是酒精灯、蒸馏装置或实验台。已设 `scene_zone=outside_lab`，items kind=`hookah`；仍无规则 finding，但不应把它当“实验室器材正常样本”使用。
2. **web_9243751（CSV normal，但存在明确护目镜未正确佩戴）**：右侧金发女性面部/眼睛清楚，透明防护镜在**头顶头发上**，未覆盖双眼；蓝色手套可见。按项目规则，实验区内未戴护目镜独立于任务类型，复跑得到 confirmed medium。左侧男性眼紧贴目镜、眼周遮挡不能确认有无护目镜（null），且其手未入镜；其 PPE 行被规则的“非化学任务（显微镜观察）”分支 rejected，不代表他 PPE 齐全。其余 normal 标签不提供可豁免依据。
3. **web_14829613（CSV ppe_missing 无图像支持）**：照片只见黑白条纹袖的前臂和两只戴白色手套的手，脸/躯干完全未入镜；不能写 goggles=false 或 coat=false。仅凭可见手套不能确认“未戴护目镜”。复跑仅 uncertain（护目镜、实验服未知）。与旧 `label_conflicts.md` 一致。
4. **web_4031319（CSV ppe_missing 不能 confirmed）**：前景女性清晰戴透明包覆式安全护目镜+蓝手套+白实验服（全 true，无 finding）；背景男性整人失焦，眼部只有疑似框镜轮廓、双手未入镜，留 `goggles=null, gloves=null`，仅 uncertain。不能用背景男当 goggles=false 证据。
5. **web_7230876（CSV 改判 ppe_missing，但图像两名人员均有眼部防护）**：两人穿灰色连帽连体防护服、口罩、透明/深色反光防护眼镜和白色手套；放大裁剪后均判 goggles/gloves/coat=true，0 finding。与 CSV 的 v2 改判理由相反，建议复核该标签。
6. **web_8851786（CSV 改判 ppe_missing 与图像一致）**：主操作者白大褂、黑手套明确，但眼部是深色细框的普通框架眼镜，无包覆防护，且正在握玻璃管对锥形瓶做滴定/移液类化学操作；`chemical_handling=true`、`goggles=false` → confirmed high。身后仅一只蓝色手套的手可见，其脸/身体未入镜，只能给 goggles/coat=null，复跑 uncertain。CSV 说“两名人员…均未戴护目镜”对第二人**脸都不可见**，不能这样断定。
7. **web_8531365（唯一与旧 ppe 改判完全一致）**：女性脸部清楚、无任何护目镜/安全眼镜，双手裸露（右手蓝笔、左手按本，`gloves=false`），白大褂+浅蓝医用口罩；复跑 confirmed medium（未戴护目镜，且未戴手套；非化学记录任务不改变护目镜要求）。
8. **web_8851081（CSV evidence 说“容器封口”与画面不符）**：前排彩色液体试管的管口清楚可见且无管盖/胶塞，是敞口状态。没有证据表明它们是贴标签的试剂瓶，因此只记 `kind=glassware` 的敞口试管，**不建 reagent_checks、不认化学身份、不报 reagent_management**。
9. **web_8442029（器材名称与 CSV evidence 不符）**：画面不是“移液器与离心管”，而是白色台式**试管旋转混匀仪**上插着多支橙红盖**采血管**（暗红液体在管内）；背景有其它仪器。无人员，normal 风险结论仍无需新增 finding。
10. **web_9243559（更像正在滴液的装置，不是“器材归位存放”）**：有玻璃导出管下口悬挂液滴、正对敞口瓶口，背景烧瓶盛橙红液体并位于白色圆形底座上；但底座失焦，不能确认是不是加热套/是否通电工作，故只列 `lab_apparatus` 且 `active=null, heat_source_confirmed=false`，不判热源、不猜液体身份、不报洒漏（液滴在管口，台面无液体滩）。0 finding。
11. 其余：web_10419527、web_12703057、web_18471527、web_4031524、web_6285355、web_6627687、web_7230876、web_8533087、web_8851081、web_9243372 画面未见食物饮料证据、独立可燃物/热源组合、试剂瓶标签问题或液体滩/通道堵塞。**没有把任何普通瓶子写成 drink**；`reagent_checks` 没有用于培养皿、试管、烧杯、锥形瓶、采血管、显微镜等非试剂瓶/非溶剂桶。

## 3. 逐图关键发现与证据

### web_10419527.json — 5 items，0 ppe
- 俯拍白色台面 5 只圆形培养皿：上左（浅黄菌落）、上中（浅色菌落凝水）、右侧部分出框（浅黄）、下左（深棕培养基+灰绿/白霉状菌落）、下中偏右（棕黄+绿白霉状菌落）。
- 各皿透明盖盖合、边缘/盖面有薄膜与反光，盖上白色手写标签部分可读（如 10^-6 类字样但不足作身份推断）；无人员、无可见溢出。全部 kind=`petri_dish`，不作试剂瓶标签检查。

### web_12703057.json — 4 items，0 ppe
- 左前景白色台式自动分析仪，机身可读 **cobas c 111**，蓝绿色半透明罩；后方另一台白色分析仪（失焦）；右侧两把绿色椅子、一处银灰圆筒容器；墙面插座。
- 黑台面整洁，无人员、无可见试剂瓶/热源/液体滩。0 finding。

### web_14829613.json — 4 items，1 ppe
- 仅手/前臂特写：双手戴白色一次性手套（gloves=true），上方手握小玻璃瓶/金属盖小瓶，下方手握带针头透明一次性注射器，针尖/瓶口附近有无色液体呈喷射/飞溅状；右下黑色托盘上另有棕色小瓶、白盖透明小瓶（失焦）。
- `face_visible=false → goggles=null`，`body_visible=false → coat=null`，`hands_visible=true`，`chemical_handling=true`，conf 0.95。可见的是手套而非裸手；无面部就不能下“未戴护目镜”结论。复跑 uncertain ×1（护目镜、实验服 unknown）。

### web_18471527.json — 5 items，0 ppe
- 空置电子/工程实验教学间：多排黑色桌和黑椅；后方红色框架实验装置、灰蓝控制台（按钮/小屏）、右前显示器和主机、左侧带线电子设备架。
- scene 明确**桌间地面过道畅通，未见纸箱推车堵塞物**；obstructions=[]。无人员、无可见试剂/洒漏。0 finding。

### web_4031319.json — 3 items，2 ppe
- 前景右女：白大褂、透明包覆安全护目镜、蓝色一次性手套，俯身调显微镜（全 true，task=microscope_observation，chemical=false）→无 finding。
- 左后背景男：白大褂(coat=true)、侧脸可见(face=true)，但整人失焦、眼部有疑似暗框镜轮廓不能确认防护镜→goggles=null；双手未入镜→hands=false、gloves=null；task unknown、conf .72 → uncertain ×1。
- items：双目显微镜、锥形瓶中蓝色液体、圆底烧瓶中蓝色液体（均 glassware，不猜成分）；无 reagent_checks；0 其它 finding。

### web_4031524.json — 3 items，2 ppe
- 两人在实验室看同一黑色夹板上的记录纸：左女抬手指示，右男持银色笔；均白实验服、**透明包覆式安全护目镜盖住双眼**、蓝色手套，face/hands/body 可见且全 true；task=data_recording，chemical=false。
- items：黑色夹板+白纸、银色笔、右缘部分入镜的白色仪器和管线（型号不明）。无裸手/无缺失；0 finding。

### web_6285355.json — 5 items，1 ppe
- 一只**浅青绿色一次性手套**的手从黄色塑料架捏取绿色管帽真空采血管；架上另有灰、棕黄、橙、淡紫蓝等彩盖带白标签采血管；左侧不锈钢托盘（内有包装一角不清）、后方黄色架失焦。
- 仅手入镜：visible=true，`face_visible=false→goggles=null`，`hands_visible=true, gloves=true`，`body_visible=false→coat=null`，task=sample_handling，chemical=false。uncertain ×1 仅因护目镜/实验服不可见；无证据说裸手或漏戴手套。
- 金属台面条影是器具倒影，无液体滩；采血管不是试剂瓶，不写 reagent_checks，不写 drink。

### web_6627687.json — 6 items，1 ppe
- 白色台式离心机上盖打开、灰色转子多孔，孔内有红/橙/绿/蓝/灰白等彩盖采血管；右下青绿色手套的手捏着一支橙帽、管内暗红色液体的采血管在转子上方；另一只同色手套手在机盖/边缘扶稳；左侧墙上插座有黑电源线。
- 仅前臂/双手及青绿色防护衣袖可见：face=false→goggles=null，hands=true gloves=true，body=false→coat=null（不凭袖口断定连体服），task=sample_handling，chemical=false → uncertain ×1。
- 暗红色液体只在管内；items 为离心机/上盖/转子/手持管/转子中管/插座线；无 reagent/spill/food finding。

### web_7230876.json — 2 items，2 ppe
- 灰背景、白色台面。两人均穿**灰色连帽连体防护服**（coat=true，实际为 coverall），戴防护眼镜、白色口罩、白色一次性手套；左人双手拿小瓶/试管，右人举起内有白色粉末/固体的玻璃烧杯，另一手垂在台边。
- 两人 face/hands/body 均可见，goggles/gloves/coat 全 true，task=chemical_handling，chemical=true，conf .93 → 0 finding。
- 台面还有烧杯、容量瓶等玻璃器皿（prior group item）；无试剂标签检查/无洒漏。CSV v2 ppe_missing 与本图两副防护镜不符（见 §2）。

### web_7518749.json — 6 items，0 ppe，**outside_lab**
- **非实验室**：暖色串灯/虚化吧台背景下，木台面上五只水烟壶（hookah）：黄铜高杆透明玻璃底座 ×2、深色木纹杆深色花纹底座、浅木杆透明棱纹底座、右后深色木纹底座；右下铜色圆筒小容器。
- 各水烟壶有金属托盘/烟锅与玻璃底座，玻璃底有透明反光/液体样但无成分证据、无火焰/烟；不是酒精灯/蒸馏装置。无人员、无实验操作、无洒漏；`scene_zone=outside_lab`。0 finding，但场景标签供数据清洗。

### web_8442029.json — 4 items，0 ppe
- 白色台式**试管旋转混匀仪**（斜面控制板、倾斜透明转盘、白色机身）；转盘上约六支红橙管帽、白色标签的**采血管**，管内暗红色液体；背景失焦显示器/试管架等；左下角部分出框橙帽管。
- 静态图不能确认是否正在转动；没有移液器、不是离心管。液体局限管内，无人员/试剂瓶检查/洒漏。0 finding，仅作前述器材名称纠偏。

### web_8531365.json — 4 items，1 ppe
- 女性坐实验台前写记录：白大褂（袖口卷到前臂，coat=true）、浅蓝医用口罩；**脸部/眼睛清楚无护目镜或安全眼镜（goggles=false）**；**双手裸露无手套（gloves=false；右手握蓝/粉色笔、左手按本）**。task=data_recording，chemical=false，conf .92 → confirmed medium（“未戴护目镜，且未戴手套”）。
- items：打开网格笔记本、白色试管架（多支绿/橙/浅绿液试管）、右侧带刻度玻璃烧杯（部分出框）、背景显微镜。无 reagent_checks、无食物饮料、无洒漏。

### web_8533087.json — 6 items，0 ppe
- 灰色试管架上多支玻璃试管/量筒：左小管黄色液+插透明漏斗、蓝色、深绿近黑、高支青绿色、橙黄色、红色等；架后圆底烧瓶深紫液、右缘锥形瓶黄绿液（失焦/出框）；左后失焦白架红盖采血管。
- 多数管口无塞敞口；颜色/容器不用于猜化学身份；均为 glassware/labware，不写 reagent_checks。无人员、液体在容器内无洒漏。0 finding。

### web_8851081.json — 3 items，0 ppe
- 白灰塑料多层试管架；前排多支**管口敞开无塞**的透明玻璃试管，液体呈紫红、紫、浅黄、深蓝紫、棕褐、粉红等；右侧/后排另有透明玻璃管（部分可见近无色液面，部分内容不可辨），背景大量失焦管。
- 无标签可读、不猜成分；只见试管架、彩色液体试管、透明管，不把它们当试剂瓶，不输出 reagent_checks（CSV evidence 的“容器封口”不成立）。无人员/洒漏。0 finding。

### web_8851786.json — 6 items，2 ppe
- 主操作者（左前，长卷发胡须男）：白大褂、双手黑一次性手套、眼部戴**深色细框普通框架眼镜**（透明镜片、无包覆/侧护），`goggles=false, gloves=true, coat=true`，face/hands/body 可见；右手握长玻璃滴定/移液管伸入锥形瓶、左手持橙色小器具，化学操作 true、conf .95 → **confirmed high**（未戴护目镜）。
- 第二人：只在主操作者手臂后见**一只蓝色手套手/少量蓝袖口**；face=false, body=false, hands=true, gloves=true, goggles=null, coat=null → uncertain ×1（未知护目镜、实验服）。不能把蓝手套当第一人第三只手，也不能替第二人断言没戴护目镜。
- items：滴定架/绿色夹头；锥形瓶（少量暗红液，插滴定管）；带刻度烧杯（暗红液）；多支玻璃管/小容器/白架（失焦）；橙色圆形小器具（疑似橡胶球，用途不清）；背景架上多只失焦玻璃瓶（标签不可读、不确认试剂身份，不建 reagent_checks）。0 flammable/spill/food/reagent finding。

### web_9243372.json — 3 items，1 ppe
- 人员穿白色连帽连体防护服（coat=true）、白色口罩、**透明包覆安全护目镜（goggles=true）**、蓝色手套（gloves=true），面部眼部清楚，双手各举一支玻璃试管：左管青蓝液、右管粉红液。
- 前景米白光学显微镜（双目镜筒、物镜转盘、载物台、调焦旋钮）；items 为显微镜+两支试管。task=microscope_observation，chemical=false，全 PPE true → 0 finding；无试剂瓶/洒漏。

### web_9243559.json — 7 items，0 ppe
- 微距玻璃仪器：左上绿色盘管状玻璃部件（可能为冷凝部件，局部失焦）→半透明软管；左侧金属夹（橙红橡胶保护套）固定倾斜玻璃导出管，管口**悬挂一颗无色液滴**，正对下方磨砂口敞口玻璃瓶/烧瓶。
- 右侧背景：失焦圆底烧瓶盛橙红色液体，下方**白色圆形底座（疑似加热套，失焦）**：`kind=lab_apparatus, active=null, heat_source_confirmed=false`，无面板指示/温控读数/沸腾可确认。未把疑似底座当确认热源；也未把橙红液等当确认易燃物/试剂。
- 无人员。液滴悬在管口而非台面液体滩，spills=[]；0 finding（无 relation/未填报距离）。

### web_9243751.json — 2 items，2 ppe
- 两人围绕光学显微镜（黑色双目目镜，部分被遮挡）：左短发男俯身眼贴目镜，白防护服；右金发女俯身看向显微镜，白防护服，**透明安全护目镜推到头顶头发上、镜片没有覆盖双眼**，双眼/面部清楚可见，蓝色手套。
- ppe person_2（女）：face/hands/body=true，`goggles=false, gloves=true, coat=true`，task=microscope_observation，chemical=false，conf .94 → confirmed medium（实验区未戴护目镜；非化学观察任务不豁免护目镜分支）。
- ppe person_1（男）：face_visible=true 但眼紧贴目镜/眼周部分遮挡→goggles=null；无明确属于他的手指入镜→hands_visible=false, gloves=null；coat=true，conf .9。规则因 PPE 未知但 task_type=microscope_observation/nonchemical 走到 rejected ×1（`status=rejected` 不代表其 PPE 齐全）。
- items：显微镜、右下蓝手套所持透明玻璃试管（空/内容不可辨）。两只可见蓝手套按衣袖方向归右女；画面无任何裸手、无试剂瓶/洒漏。
- **新冲突**：CSV 此图 normal；若人工复核请优先看头顶的护目镜与男的眼周遮挡。

## 4. 使用提示

- 直接 `json.load(open(".../web_<id>.json", encoding="utf-8"))` 后调用 `src.risk_rules.evaluate_risk(facts)` 即可复算上表；本批无 bbox，不依赖任何检测框，也没有把旧 GLM 文本并入事实。
- 旧 `reports/risk_parallel/ds_facts/{14829613,4031319,7230876,8531365}.json` 同样出于直接目视；本轮重新看原图/裁剪后保留其保守口径，统一补 `sample_id=web_...`、`source_image` 与 `annotation_source` 后写入新目录 `ds_facts_full/web/`，旧目录原样未改。
- 所有 `confidence` 为定性目视把握度，不是统计校准概率；所有颜色只描述所见，不映射为任何化学物质/危害类别。没有“食物饮料/确证热源+独立可燃物/确证试剂标签问题/确证液体滩或过道堵塞”的事实，因此对应空的规则数组不应被补造填满。
