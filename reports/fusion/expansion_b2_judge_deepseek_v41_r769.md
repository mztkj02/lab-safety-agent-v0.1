# 扩展池batch2 50阳性 · 裁判2/3 · DeepSeek-V4.1-Flash（r769）

- reviewer: `DeepSeek-V4.1-Flash`　role: `expansion_b2_judge_2`　facts_source: `expansion_b2_facts50_r769`
- AI独立裁判意见，**非gold**；仅依据剥离首筛verdict/risk_types后的facts50 + r746用户确认core7口径；未读首筛/其他judge/标签/snapshot。
- 进度：已写 50/50 条（增量写，每约10条更新）。生成时间：2026-12-20T06:53:36+08:00

## 汇总（当前 50 条）

- reviewed: 50 / 50
- visual_status: yes=18, partial=23, no=9
- risk_type_counts: ppe_missing=22, reagent_management=17, flammable_near_heat=2, food_or_drink=0, spill_or_obstruction=0, packaging_damage=0, container_bulging=0
- 有任何core7风险类型的图片: 40；无: 10；out_of_scope: 7
- confidence: high=15, med=25, low=10

## 判定口径要点（与r746对齐）

- 仅依据 expansion_b2_facts50_r769.json 的 facts_text/active_heat_observation/topup_by_lead 与 r746 用户确认7类口径独立判定；未读首筛JSON、其他judge、snapshot或标签，未回看图片。
- scope：当前教学/实验动手场景；历史老照片/版画、vintage展陈、标本展示→out_of_scope（no或partial，risk_types=[]）；scope边缘→partial。
- reagent_management：近看清晰缺标/破/不可辨才算yes；远距/柜内/角度/分辨率受限的“看不清”统一记partial；标签主体（hazard panel）存在的只记partial/不计。
- flammable_near_heat：须active heat + 独立明确易燃物同台≤50cm无隔挡；commons_331虽有明火但邻瓶为H2SO4/HCl（非易燃）→不计；commons_177为明火旁普通塑料培养皿（普通可燃物+距离未实测）→partial；commons_317加热状态不明→partial low。
- ppe_missing：台前动手三件套（白大褂+护目镜+手套）；006式（白大褂+持试管）正常；非动手/示教豁免（risk_124）不计；前臂裸露/非白大褂视为缺白大褂；普通眼镜不计护目镜。
- spill_or_obstruction：纯阻挡（commons_312垃圾桶椅子、commons_355散线）不计core7；仅当可见液体滩/泄漏且明确阻挡才计。
- topup_by_lead=true 的3条（risk_154/163/164）为Lead联系表低分辨率证据，均保守记partial并注明；无gold含义。
- 本文件为AI独立裁判意见，非gold；供三方会审/人工复核。

## 逐条简表

| # | sample_id | visual_status | risk_types | conf | out_of_scope | reasons | notes |
|---|---|---|---|---|---|---|---|
| 1 | commons_005 | partial | reagent_management | med | false | 开放架与工作台摆满试剂瓶，部分标签小、背向或被拥挤摆放遮挡；非近距清晰确认缺标/破损，按“远距/看不清→人审”记partial reagent_management。 | 无active heat；未见液体滩、食品或包装破损。 |
| 2 | commons_010 | no | [] | med | true | 黑白历史照片：长台与壁架上瓶皿密集、标签在该距离不可辨；按scope“历史老照片”排除，不计core7。 | 可见burners/heaters不呈active；非当前教学/动手实验场景。 |
| 3 | commons_011 | partial | reagent_management | med | false | 后方工作台若干瓶的标签过小/过远无法读取，按远距看不清→partial reagent_management；中央台被纸张、书、电子设备和散线覆盖。 | 散线/堆物不属core7“液体滩+明确阻挡”，不计spill_or_obstruction；无active heat。 |
| 4 | commons_072 | partial | ppe_missing | low | false | 裸手捏持NMR样品管、未戴手套；紧裁切未显示白大褂或护目镜，无法确认可套用006式（白大褂+持试管=正常），故保守记partial ppe_missing。 | 仅单手持管；证据有限、低置信；无其他core7。 |
| 5 | commons_085 | no | [] | med | true | 玻璃展示柜内为vintage试剂瓶、烧瓶与大玻璃装置，标签泛黄/被遮挡/隔玻璃难辨；属历史展陈，按scope排除，不计reagent_management。 | 未见泄漏或破损；非当前教学/动手实验。 |
| 6 | commons_087 | no | [] | med | true | 展示柜中vintage试剂瓶与大玻璃器皿，部分标签老化、模糊或被挡，无使用或泄漏；历史展陈→out_of_scope，不计core7。 | 无active heat；无泄漏。 |
| 7 | commons_088 | no | [] | med | true | 玻璃搁架上vintage带塞试剂瓶与大型器皿，标签部分可读、部分褪色/背向，容器完整无泄漏；陈列场景→out_of_scope，不计core7。 | 无visible spill；无active heat。 |
| 8 | commons_245 | partial | reagent_management | med | false | 层架密排瓶罐、多数有小型标签，但侧台下方两个较大容器标记在本分辨率不可读；按远距/看不清记partial reagent_management。 | 无active heat；未见其他core7。 |
| 9 | commons_089 | no | [] | med | true | 历史化学实验室版画：台架玻璃装置与整排瓶皿标签过小/过远无法评估；历史插画→out_of_scope，不计core7。 | 无当前教学动手场景。 |
| 10 | commons_092 | partial | reagent_management | med | false | 白大褂者举起试管，属006式（白大褂+持试管，无护目镜/手套）正常，不计ppe_missing；后架瓶签在该距离不可读→partial reagent_management。 | 标签不可读仅因距离；无其他core7。 |
| 11 | commons_093 | yes | ppe_missing | high | false | 人物穿浅色实验服，用裸手调整通电台式设备部件，脸部贴近装置且未见护目镜；缺手套+护目镜→ppe_missing成立。 | 普通通电设备不足以确认active heat/明确易燃物，未计flammable_near_heat。 |
| 12 | commons_095 | yes | ppe_missing | high | false | 两人穿白大褂，裸手操作瓶子与台面装置，且无可见护目镜；手套+护目镜均缺→ppe_missing。 | 未见标签、heat或泄漏证据。 |
| 13 | commons_099 | yes | ppe_missing | high | false | 穿衬衫者俯身用裸手调整金属容器顶部，未见白大褂、手套或护目镜，属台前动手三件套全缺→ppe_missing。 | 无active heat。 |
| 14 | commons_100 | yes | ppe_missing | high | false | 白大褂者以裸手在玻璃装置处操作细长玻管、管贴近面部，仅戴普通眼镜而非安全护目镜；缺手套+护目镜→ppe_missing。 | 非006式单纯持管；无active heat。 |
| 15 | commons_101 | no | [] | med | true | 人物举着鳄鱼皮、桌面堆满皮张，后方实验架有瓶但标签远/褪色；属标本/历史展示场景，非当前实验动手→out_of_scope，不计core7。 | 瓶签不可读，但scope排除后不计reagent_management。 |
| 16 | commons_108 | partial | reagent_management | med | false | 人物持仪器打印纸而非化学操作，不计ppe；仪器正后方一排琥珀试剂瓶标签苍白、“似空白或不可辨”，证据中等→partial reagent_management。 | 非近距清晰确认缺标；无active heat。 |
| 17 | commons_109 | yes | ppe_missing | high | false | 白大褂者用裸手调大型玻璃分离装置活塞，未保护的眼睛贴近玻璃器皿、无安全护目镜；缺手套+护目镜→ppe_missing。 | 无active heat。 |
| 18 | commons_112 | yes | ppe_missing | high | false | 白大褂者用裸手在拥挤台面拿取玻璃容器，未见护目镜；缺手套+护目镜→ppe_missing。 | 无active heat；未见标签问题。 |
| 19 | commons_115 | yes | ppe_missing | high | false | 穿西装者俯身贴近玻璃装置、裸手调整，未见白大褂、手套或护目镜；台前动手三件套全缺→ppe_missing。 | 同台琥珀瓶标签未提及问题；无active heat。 |
| 20 | commons_308 | yes | ppe_missing | high | false | 人物戴护目镜与蓝手套在通风橱内向滴定管加液，但穿紫色针织上衣+围裙而非白大褂、前臂裸露；三件套缺白大褂→ppe_missing。 | 无active heat。 |
| 21 | commons_311 | yes | reagent_management | high | false | 通风橱底部/后部密集放置琥珀与透明试剂瓶，多个正面标签空白、被遮挡或不可辨，且为库存存放而非教学展示→reagent_management成立。 | 非普通玻璃器皿；无active heat。 |
| 22 | commons_312 | yes | ppe_missing | high | false | 穿蓝色短袖者在通风橱内双臂操作，仅戴普通眼镜、未穿白大褂；缺白大褂+护目镜→ppe_missing。 | 地面大垃圾桶和椅子属纯阻挡、非液体滩/泄漏，不计spill_or_obstruction。 |
| 23 | commons_314 | partial | [] | med | true | 通风橱内壁与玻璃装置严重熏黑、台面有烟灰碎屑、开口周围衬里损坏；属火灾后损坏/清理场景，core7无对应（非液体滩/包装破损/鼓胀），active heat不明。 | out_of_scope=true；建议人审，但不判core7。 |
| 24 | commons_317 | partial | reagent_management; flammable_near_heat | low | false | 两个通电台式底座（一具数显、一包保温）旁放琥珀试剂瓶且标签不可读，显示器与实际加热状态无法辨认；reagent_management与flammable_near_heat均只到partial。 | active heat未确认、瓶内物是否易燃未确认、间距未实测→保守partial。 |
| 25 | commons_321 | partial | reagent_management | med | false | 通风橱内玻璃器皿、洗瓶、锡纸包裹物与大琥珀瓶拥挤，广角下多数容器很小、标签无法可靠评估；按远距看不清→partial reagent_management。 | 无active heat；未见泄漏。 |
| 26 | commons_323 | partial | reagent_management | med | false | 多个大试剂瓶有可见hazard panels，但细内容文字在本分辨率不可靠读取，瓶名身份信息不可辨（非近距清晰确认）→partial reagent_management；前方敞口烧杯/透明液体在托盘上，无液体滩或阻挡。 | 标签主体（hazard panel）存在；敞口烧杯不等于spill；无active heat。 |
| 27 | commons_324 | partial | reagent_management | low | false | 橱内标为危险废物暂存区，琥珀瓶在视窗后黄色告示旁、下部小杯/容器内容与标签细节不可读；按远距/看不清→partial reagent_management。 | 未见泄漏/鼓胀/包装破损；实验室暂存区按在scope处理，非明确工业清理。 |
| 28 | commons_326 | partial | reagent_management | med | false | 一排通风橱内有大琥珀试剂瓶、洗瓶与小器皿，瓶似作为库存存放但标签过远或被遮挡不可读→partial reagent_management。 | 无active heat。 |
| 29 | commons_331 | no | [] | med | false | Bunsen灯蓝色明火确认active，右侧紧邻两瓶标H2SO4/HCl的试剂；二者为无机强酸、非易燃物，不满足“独立明确易燃物同台≤50cm”，不判flammable_near_heat。 | 明火紧邻酸瓶仍属一般安全关注，但不属core7；标签可读，不计reagent_management。 |
| 30 | commons_334 | yes | ppe_missing | high | false | 戴护目镜与蓝手套者在通风橱内操作小烧瓶与装置，但穿针织短袖+围裙、无白大褂、前臂裸露；三件套缺白大褂→ppe_missing。 | 无active heat。 |
| 31 | commons_335 | partial | reagent_management | low | false | 白大褂者蹲下打开通风橱下柜，柜内瓶与柔性风管同格，标签太小或背向无法评估；非化学动手不计ppe，柜内看不清→partial reagent_management。 | 瓶与风管同柜不属core7；证据有限。 |
| 32 | commons_141 | partial | reagent_management | low | false | 空实验室内有台面、显微镜、电脑与若干小瓶，瓶过远无法判断标签有无/可读；按远距看不清→partial reagent_management。 | 无人，不涉及ppe；无active heat。 |
| 33 | commons_345 | partial | reagent_management | low | false | FPLC系统顶部与旁边多个蓝色盖透明瓶，标签不在视野内或过小无法核实；按看不清→partial reagent_management。 | 可能为缓冲液瓶；无active heat。 |
| 34 | commons_353 | partial | reagent_management | low | false | 空HPLC房间：台面仪器/笔记本与架上、壁柜内瓶子标签过远或被遮挡无法核实→partial reagent_management。 | 无人；无active heat。 |
| 35 | commons_355 | no | [] | med | false | 白大褂者坐在电脑前，非动手化学操作，不计ppe；仪器顶部有瓶但未提标签异常；左侧多根散线垂向地面。 | 散线属绊倒隐患，但非“液体滩+明确阻挡”，不计core7。 |
| 36 | commons_356 | yes | ppe_missing | high | false | 白大褂+护目镜者用裸手在装绿色液体的层析柱顶部操作，另一裸手在敞口烧瓶/试管旁；缺手套→ppe_missing。 | 无active heat；未见标签/泄漏。 |
| 37 | commons_357 | partial | reagent_management | med | false | 气相/液相色谱仪前有若干小瓶，至少一个前方瓶“此角度看不到标签”、其余字迹不可辨；角度因素+非近距清晰确认→partial reagent_management。 | 无active heat。 |
| 38 | commons_045 | yes | ppe_missing | med | false | 戴手套者打开大型低温容器黑盖并操作内部物件，前臂裸露（未见完整白大褂袖），面部未入镜无法确认护目镜；已见前臂裸露即三件套不全→ppe_missing。 | 面部未入镜、护目镜情况未确认；非006式。 |
| 39 | commons_047 | yes | ppe_missing | med | false | 戴手套者抬起台式设备盖子、另手处理装有玻璃器皿的托盘，前臂裸露、面部未入镜无法确认眼部防护；白大褂覆盖不足→ppe_missing。 | 护目镜未入镜；非006式。 |
| 40 | risk_110 | yes | ppe_missing | high | false | 白大褂者裸手在玻璃器皿间倒液，仅戴普通眼镜而非可见的密封护目镜；缺手套+护目镜→ppe_missing。 | 无active heat。 |
| 41 | risk_111 | yes | ppe_missing | high | false | 两名白大褂者在拥挤台面裸手操作玻璃器皿，两人均未见安全护目镜→ppe_missing。 | 缺手套+护目镜；无active heat。 |
| 42 | risk_124 | no | [] | med | false | 着一次性隔离衣、发帽、蓝手套者举白鼠示教，观众近看；属示教/动物示教豁免场景，且非化学台前操作，不计ppe_missing。 | 示教豁免；动物示教非化学动手。 |
| 43 | risk_136 | partial | ppe_missing | low | false | 数名蓝隔离衣+发帽人员操作分析仪器台，前景坐姿者似裸手处理小物件且未见护目镜，但手部在画面中很小；证据不足→partial ppe_missing。 | 可能为洁净室/工业质检场景，scope边缘；低置信。 |
| 44 | commons_167 | yes | ppe_missing | med | false | 两名穿隔离衣、口罩、发帽者在有烧瓶/培养皿的柜前，右侧者正操作小物件且未见眼部防护；手部细节有限但护目镜缺失可见→ppe_missing。 | 手套情况因手部细节有限未确认；无active heat。 |
| 45 | commons_170 | yes | ppe_missing | high | false | 蓝外套+青绿手套者在柜内主动用移液器操作试管，可见眼部未覆盖、无护目镜或安全眼镜；缺护目镜→ppe_missing。 | 白大褂/手套在；无active heat。 |
| 46 | commons_177 | partial | flammable_near_heat | med | false | 柜内金属灯有明火（active），周围紧邻多个一次性塑料培养皿、部分敞开；塑料属普通可燃物而非明确易燃化学品、距离未实测→partial flammable_near_heat。 | 明火在生物安全柜内亦属操作规范问题；core7仅按partial计。 |
| 47 | commons_293 | partial | reagent_management | med | false | 玻璃门柜内密排许多老化试剂瓶，多数标签小、褪色或隔玻璃不可辨；柜内/隔玻璃看不清→partial reagent_management。 | 底架有塑料袋；未见泄漏/鼓胀；未明示展示或历史，按在scope存储柜判。 |
| 48 | risk_154 | partial | ppe_missing | low | false | 蓝手套+白大褂者调整显微镜，未见护目镜；topup事实来自Lead联系表（低分辨率二手证据），动手强度与镜检是否需三件套存疑→partial ppe_missing。 | topup_by_lead=true，低置信。 |
| 49 | risk_163 | partial | ppe_missing | low | false | 白大褂+蓝手套者抬手操作头顶管线/设备，未见护目镜；topup来自Lead联系表、低分辨率，且是否属化学动手存疑→partial ppe_missing。 | topup_by_lead=true，低置信。 |
| 50 | risk_164 | partial | ppe_missing | med | false | 白大褂+蓝手套者用移液器在试管架上方操作，未见护目镜；属动手操作，但topup为Lead联系表低分辨率证据，保守记partial ppe_missing。 | topup_by_lead=true；无active heat。 |

## 边界样本提示（供三方会审）

- `commons_331`：Bunsen明火active，但邻瓶明确标H2SO4/HCl（无机强酸、非易燃）→按“独立明确易燃物”要件不判flammable_near_heat；如用户口径把“任何试剂瓶近明火”纳入，应改判。
- `commons_177`：金属灯明火+紧邻一次性塑料培养皿（普通可燃物、非明确易燃化学品、距离未实测）→flammable_near_heat partial，不是yes。
- `commons_317`：通电台式底座+琥珀试剂瓶、标签不可读、加热状态不可读→reagent_management+flammable_near_heat均partial（low）。
- `commons_323`：hazard panel可见但细内容字不可读→reagent partial；非缺标；敞口烧杯在托盘上、无液体滩→不计spill。
- `risk_124`：一次性隔离衣+发帽+蓝手套举白鼠示教、观众近看→示教豁免，不计ppe_missing。
- `commons_072`：裸手持NMR管、紧裁切（无白大褂/护目镜信息）→无法确认006式正常，保守partial ppe_missing（low）。
- `commons_045/047`：戴手套但前臂裸露、面部未入镜→按缺白大褂记yes ppe_missing（med），护目镜未确认。
- `risk_154/163/164`：topup_by_lead=true（Lead联系表低分辨率）→保守partial ppe_missing（154/163 low，164 med）。
- `out_of_scope=true`（7条）：commons_010/089（历史照片/版画）、commons_085/087/088（vintage展陈）、commons_101（标本展示）、commons_314（火灾后损坏/清理、core7无对应）。
- `commons_311/312` 等有库存/操作混合场景按在scope工作实验室判；`commons_293` 未明示展陈，按在scope存储柜判partial。

