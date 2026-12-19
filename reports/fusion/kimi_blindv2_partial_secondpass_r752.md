# Kimi 盲评 v2：43 张首轮 partial 二次聚焦复核（r752）

- reviewer：`kimi-k3.1-pro`；用户已授权本次 AI 图像复核。
- 方法：43 张均用 `read_image` 查看原图及 3 倍放大图；`bv2_0068` 另查看目标区域 4 倍裁剪。
- 输入：r750 combined 的 43 个 `summary.partial_ids`、首轮证据/风险类型，以及 r746 用户确认七类口径。
- 来源快照标记：`r4`；`do_not_update_snapshot=true`。

## 汇总

| 项目 | 数量 |
|---|---:|
| 首轮 partial 二次复核 | 43 |
| 二轮 yes | 5 |
| 二轮 partial（仍无法确定） | 9 |
| 二轮 no | 29 |
| partial→yes | 5 |
| partial→no | 29 |
| 已解决为 yes/no | 34 |
| 仍 partial | 9 |

- 二轮 **yes** 风险类型：`reagent_management` 4，`spill_or_obstruction` 1。
- 二轮 **partial** 候选：`reagent_management` 6，`flammable_near_heat` 1，`food_or_drink` 1，`spill_or_obstruction` 1。
- active heat：yes 0 / no 41 / unclear 2（`bv2_0018`、`bv2_0142`）。
- 二轮 yes ID：`bv2_0013`, `bv2_0022`, `bv2_0047`, `bv2_0090`, `bv2_0142`。
- 仍 partial ID：`bv2_0018`, `bv2_0037`, `bv2_0038`, `bv2_0050`, `bv2_0068`, `bv2_0100`, `bv2_0101`, `bv2_0115`, `bv2_0123`。

## 逐图结果

| ID | 首轮风险 | 二轮状态 | 二轮风险 | active heat | 置信度 | 放大后证据 | 判据与说明 |
|---|---|---|---|---|---|---|---|
| `bv2_0013` | spill_or_obstruction | **yes** | spill_or_obstruction | no | high | 原图及3倍放大显示，通道地面多张吸污纸周围有连续深色浸湿区，多处黑斑边缘呈液态积聚并有湿亮反射，非单纯纸张或干渍。 | 5A：可见液体滩；陈旧干渍仅人审的例外不适用。 partial→yes；液体位于可通行地面，纸张与电缆散落其中。 |
| `bv2_0018` | flammable_near_heat | **partial** | flammable_near_heat | unclear | med | 三只黄色液体方桶紧贴暖气片，距离条件明确；桶盖关闭且有小标识，但液体身份不能仅凭黄色确认，静帧也无暖气片正在发热或15秒余热窗证据。 | 3B：须同时满足active热源、独立明确易燃物及同台面/邻近距离条件。 放大后空间关系更清楚，但active heat与易燃性仍不可判定，保持partial。 |
| `bv2_0020` | spill_or_obstruction | **no** | [] | no | med | 放大可见数只敞口桶内有深色内容物，桶壁有广泛旧污染和流挂痕；桶所放推车及周围瓷砖未见可确认的桶外液滩或正在泄漏。 | 5A：桶内内容物及容器外壁陈旧残留不等于可见地面液体滩。 partial→no；低清限制仍在，未见其他六类目标。 |
| `bv2_0021` | spill_or_obstruction | **no** | [] | no | med | 金属桶和墙地面有厚重黑褐污垢，放大后中央瓷砖缝隙与干燥表面可辨；黑污集中于桶壁、墙脚和管线周围，未见独立湿亮液滩或泄漏流。 | 5A：陈旧干渍/棕色残留不直接判风险。 partial→no；按可见证据排除新鲜泄漏，不把污染本身扩展为其他类别。 |
| `bv2_0022` | reagent_management | **yes** | reagent_management | no | med | 蓝色气瓶占据画面主体近景，3倍放大后朝观察者的大面积瓶身为纯蓝色，未见标签、状态卡或可辨标识；旁有灭火器但不构成瓶身标签。 | 2A：近看清晰可见的非普通容器标签缺失。 partial→yes；不是仅凭远距不可读来判定。 |
| `bv2_0037` | food_or_drink | **partial** | food_or_drink | no | low | 右侧托盘上有多份黄色小袋/片状物，放大后仍无法可靠区分食品、实验耗材或密封包装；未见明确食用、果皮或暴露食物。 | 4B：仅已开封、食用或暴露的食品饮料计入；状态不明则人审。 保持partial；不能仅凭黄色和袋状外观认定开封食品。 |
| `bv2_0038` | reagent_management | **partial** | reagent_management | no | med | 蓝色玻璃门柜内有暗色瓶状轮廓、纸盒和纸张，玻璃反射明显；3倍放大仍无法确认各容器性质及标签是否存在或可读。 | 2A：远距/柜内看不清标签进入人审，不直接判yes。 保持partial；未将柜内纸张或普通收纳误判为试剂风险。 |
| `bv2_0047` | reagent_management | **yes** | reagent_management | no | high | 近景透明塑料瓶盛深色液体，橙盖关闭，整个可见瓶身无标签；其置于实验货架，周围另有容器和器材，非普通饮用器皿展示。 | 2A：近看清晰无标签的非普通液体容器；4B密封食品不计。 partial→yes，风险归为reagent_management而非food_or_drink。 |
| `bv2_0050` | reagent_management | **partial** | reagent_management | no | med | 药品柜/架有大量红盖瓶，多数可见白色小标签，但拍摄距离远、单瓶像素少，放大后仍无法逐瓶核实标签完整性或辨读内容。 | 2A：远距标签不可核实须人审；近看清晰缺失才直接判yes。 保持partial；可见部分标签不足以证明所有容器合规。 |
| `bv2_0053` | spill_or_obstruction | **no** | [] | no | med | 右下棕黑区域沿金属柜底和墙脚分布，放大后呈粗糙锈蚀/剥落及干污质感，未见独立液面、湿亮反射或正在泄漏；其余为插线板和电缆。 | 5A：陈旧锈迹/干渍不算可见液体滩；线缆不在七类独立判据内。 partial→no；纯电气布置问题不扩展为5A。 |
| `bv2_0057` | spill_or_obstruction | **no** | [] | no | med | 放大后可见右侧仍有连续通行地面，左侧杂乱主要是台面/架上的袋物、桶和工具；未见液体滩或正在泄漏。 | 5A：纯杂乱/阻挡且无可见液体，保守不判yes；未见明确出口被完全阻断。 partial→no；图注所称异味不是七类视觉证据。 |
| `bv2_0058` | spill_or_obstruction | **no** | [] | no | med | 门边柜前堆放黑绿袋物与红色消防器材，袋堆周围瓷砖干燥，无液体滩或泄漏流。 | 5A：纯阻挡无液体不判yes；消防器材可达性不另造七类风险。 partial→no；现场管理问题仍可由其他规则处理。 |
| `bv2_0059` | spill_or_obstruction | **no** | [] | no | high | 灭火器旁的袋物堆与柜体占地清楚可见，放大未见任何液体、泄漏或包装内容物暴露。 | 5A：纯袋物堆放无液体保守不判yes；灭火器可达性属其他管理问题。 partial→no；袋体自然鼓起不按container_bulging。 |
| `bv2_0062` | spill_or_obstruction | **no** | [] | no | high | 设备旁为打开纸箱和展开纸板，右侧保留明显连续空地；放大未见液体或active热源。 | 5A：纯纸箱占用不判yes；3B缺active热源，不能仅因纸箱可燃判风险。 partial→no；可燃杂物图注不替代热源条件。 |
| `bv2_0063` | spill_or_obstruction | **no** | [] | no | high | 蓝绿色地面上是插线板和黑白电缆，表面高亮区域与窗户/灯光反射一致，未见独立液滩。 | 5A：线缆纯阻挡无液体不判yes；反光不等于泄漏。 partial→no；电气/绊倒问题不纳入本次七类yes。 |
| `bv2_0064` | spill_or_obstruction | **no** | [] | no | high | 设备间有纸箱、工具、包装及一个装物的软质圆窝，物品间仍可见多块连续地面；未见液体或正在泄漏。 | 5A：纯固体杂物/占用空间且无液体，保守不判yes。 partial→no；包装打开不等于6A无菌屏障破坏。 |
| `bv2_0065` | spill_or_obstruction | **no** | [] | no | high | 白色方箱内盛棕色液体，红色桶旁及周围绿色地面未见箱外积液；黑长条为独立固体物件，其余是工具、纸箱和电缆。 | 5A：容器内液体不算泄漏，纯地面物品无液体不判yes。 partial→no；未见明确容器鼓胀或包装屏障破坏。 |
| `bv2_0067` | spill_or_obstruction | **no** | [] | no | high | 大型设备周围主要为电缆、软管、纸箱和器具，放大后未见湿亮液滩或泄漏点。 | 5A：纯阻挡/线缆无液体保守不判yes。 partial→no；电气布置和通道管理属于其他检查范围。 |
| `bv2_0068` | reagent_management | **partial** | reagent_management | no | low | 原图、3倍全图及目标4倍裁剪中，黄白物体被多根电缆遮挡，可能为小型容器也可能是电气件/挂牌，无法确认容器性质和标签。 | 2A：遮挡且容器性质不可辨时人审，不脑补无标签试剂。 保持partial；额外目标裁剪仍未消除歧义。 |
| `bv2_0069` | spill_or_obstruction | **no** | [] | no | high | 地面清晰显示多根电缆、插线板和少量纸板，绿色涂层连续，无液面、湿亮边界或正在泄漏。 | 5A：纯电缆/固体杂物无液体不判yes。 partial→no；绊倒风险可作为其他类别线索。 |
| `bv2_0076` | spill_or_obstruction | **no** | [] | no | high | 一根细电缆横跨光亮的绿色地坪并形成小圈；放大可见地面高亮均为窗形反射，未见液体边界。 | 5A：纯线缆无液体不判yes；正常地面反射不计泄漏。 partial→no。 |
| `bv2_0077` | spill_or_obstruction | **no** | [] | no | med | 蓝色废物桶旁散落白色固体碎片、板材和插线板，地面有规则灯光反射但无可见液滩。 | 5A：纯固体碎片/线缆无液体不判yes；6A需包装破裂且内容暴露，此处证据不足。 partial→no；不把白色碎片脑补为液体或无菌包装事件。 |
| `bv2_0080` | spill_or_obstruction | **no** | [] | no | high | 红桶旁浅青色不规则区域在3倍放大下呈均匀哑光色块，与地面涂层磨损/修补一致，无液面反射、流动边缘或桶底泄漏连接。 | 5A：地面色差/旧痕不等于可见液体滩。 partial→no；红桶外形正常且有品牌标识。 |
| `bv2_0087` | spill_or_obstruction | **no** | [] | no | high | 瓷砖地面仅见插线板和电缆，左下及中下方白色方块为窗户反光，未见液体。 | 5A：纯阻挡无液体保守不判yes；反光不作液体证据。 partial→no。 |
| `bv2_0090` | reagent_management, spill_or_obstruction | **yes** | reagent_management | no | med | 右上货架近景大透明圆瓶装黄色液体，白色瓶盖和完整瓶肩清晰，正面瓶身无标签；相邻较高容器反而可见标签，说明不是全画面均不可辨。地面仅为电缆。 | 2A：近看可见无标签的非普通液体容器；5A纯线缆无液体不计。 partial→yes；第二风险类型spill_or_obstruction移除。 |
| `bv2_0093` | spill_or_obstruction | **no** | [] | no | med | 门边和台架上有黄色袋及一只黑袋，均为完整固体袋物；放大后未见地面液体或泄漏。 | 5A：纯袋物堆放无液体不判yes；自然袋形不按7A鼓胀。 partial→no；极小原图仍限制细节，但无新增七类证据。 |
| `bv2_0096` | spill_or_obstruction | **no** | [] | no | med | 墙角为黑袋包裹的箱状物和右侧灭火器，周围可见干燥地面，未见液体。 | 5A：纯袋物/消防器材可达性问题无液体不判yes。 partial→no；消防安全可由其他规则另行评估。 |
| `bv2_0100` | reagent_management | **partial** | reagent_management | no | med | 金属气瓶位于台边，正面确有黄色矩形标签，但原图仅100×133像素，3倍放大后标签文字仍不可辨，无法确认状态标识是否完整。 | 2A：远距标签不可辨进入人审，不直接判yes。 保持partial；通道仍有明显空余，不另计5A。 |
| `bv2_0101` | reagent_management | **partial** | reagent_management | no | low | 通风橱/台面中央有多个瓶罐、纸盒和器皿，目标彼此遮挡；放大后中央棕色瓶正面似无标签，但原始像素不足，无法区分标签缺失与不可见。 | 2A：低清、遮挡容器标签状态不明，保持人审；普通玻璃器皿不直接计。 保持partial；台面杂乱不计5A，未见液滩。 |
| `bv2_0103` | spill_or_obstruction | **no** | [] | no | high | 开放柜格内为纸箱和纸团，仅少量向格外凸出；柜前主通道连续空旷，未见液体。 | 5A：纯固体堆放且无明确通道/出口阻断，不判yes。 partial→no。 |
| `bv2_0108` | spill_or_obstruction | **no** | [] | no | med | 蓝桶及设备周围为白色泡沫/纸状固体碎块，放大未见液体滩或正在泄漏；通道关系虽局促但属于纯固体杂物。 | 5A：纯阻挡无液体保守不判yes。 partial→no；100×133原图限制细节，结论限于可见七类证据。 |
| `bv2_0115` | spill_or_obstruction, reagent_management | **partial** | reagent_management | no | med | 两只大型圆柱容器/气瓶立于走廊中部，瓶身主要为素色，远距离低清放大后仍不能确认是否存在小标签或状态标识；周围地面无液体。 | 2A：远距标签不可辨须人审；5A纯占用空间无液体不判yes。 保持partial，但移除spill_or_obstruction候选；标签状态仍需近照。 |
| `bv2_0116` | spill_or_obstruction | **no** | [] | no | high | 过道中央为办公椅，左侧纸箱和右侧桶靠边放置，地面干燥且无液体；未见明确出口被完全封堵。 | 5A：纯椅/箱占用且无液体，保守不判yes。 partial→no。 |
| `bv2_0120` | spill_or_obstruction | **no** | [] | no | med | 3倍放大显示白纸上为参差不齐的黑褐固体团块和碎屑，周围散点也呈固体颗粒状；纸张无连续浸润晕圈，地面无独立液面。 | 5A：干固体残留/碎屑不按可见液体滩。 partial→no；未将不明物质脑补为食品或试剂。 |
| `bv2_0121` | spill_or_obstruction | **no** | [] | no | high | 黄色袋与黑袋完整，堆在台架及旁边地面；放大未见袋体破裂、内容物外露或液体。 | 5A：纯袋物堆放无液体不判yes；6A需屏障破坏及内容暴露；7A不含自然袋形。 partial→no。 |
| `bv2_0122` | spill_or_obstruction | **no** | [] | no | high | 画面为打开纸箱、蓝色塑料袋及黑色大袋集中在托盘/地面，未见液体滩、正在泄漏或内容物从无菌包装暴露。 | 5A：纯固体堆放无液体不判yes；6A开箱不等于无菌屏障事件。 partial→no。 |
| `bv2_0123` | spill_or_obstruction | **partial** | spill_or_obstruction | no | med | 试管架下方和前方台面有大片棕色斑及飞溅状点迹，分布确似液体泼溅；但放大后大部呈哑光吸附/干痕，少数深色区是否仍湿无法由静帧确认。 | 5A：陈旧棕色残留仅人审；新旧液体状态不明时不硬升yes。 保持partial；有明确泼溅形态，但新鲜液体证据不足。 |
| `bv2_0125` | spill_or_obstruction | **no** | [] | no | high | 大量纸箱、泡沫和透明塑料包装堆在蓝桶旁，箱体和包装保持固态，地面未见液体；未识别出无菌屏障及内容物暴露。 | 5A：纯包装杂物无液体不判yes；6A仅开箱/压皱不计。 partial→no。 |
| `bv2_0131` | spill_or_obstruction | **no** | [] | no | high | 设备旁是插线板及一大卷灰色电缆，周围灰绿色地面平整干燥，未见液体。 | 5A：纯电缆盘绕无液体不判yes。 partial→no；电气/绊倒问题不属于本次七类独立判据。 |
| `bv2_0135` | spill_or_obstruction | **no** | [] | no | high | 实验台边地面有插线板、适配器和数根松散电线，旁边棕色板为固体；放大未见液体滩。 | 5A：纯线缆/适配器无液体不判yes。 partial→no。 |
| `bv2_0140` | spill_or_obstruction | **no** | [] | no | high | 黄色安全柜前为扎口黄色废物袋、黑袋、塑料筐及带盖箱，袋内均为固体外观，未见液体泄漏或包装内容物直接暴露。 | 5A：纯袋物堆放无液体不判yes；袋体自然鼓起不按7A。 partial→no；废物管理问题可由其他规则处理。 |
| `bv2_0142` | flammable_near_heat | **yes** | reagent_management | unclear | high | 三只大型金属桶占据近景，完整桶身清晰可见且均无内容物标签/危险标识；它们紧邻发电机组，但静帧无法确认机组运行、刚停机15秒余热或桶内物是否易燃。 | 2A：近看清晰无标签的非普通大型容器判yes；3B因active heat和独立明确易燃物不足而不计。 partial→yes，依据由首轮flammable_near_heat改为reagent_management；热风险仍需现场核实。 |
| `bv2_0145` | spill_or_obstruction | **no** | [] | no | high | 长金属板斜靠墙边，板面部分伸入走廊，但右侧保留连续可通行地面；地面干燥，未见液体。 | 5A：纯板材占用且无液体、未明确完全阻断通道，保守不判yes。 partial→no；板材固定/通行管理可另作其他安全线索。 |

## 限制与边界

- **本报告只是 AI 二次视觉复核，不是人工金标（non-gold），不是验收（not acceptance），仅是补标线索。**
- 34 张被解决为 yes/no；9 张仍无法从图像确定而保留 partial，未为凑结果硬判。
- 纯阻挡/杂乱/线缆但无可见液体时，保守不判 yes；电气、消防器材可达性及一般卫生问题未强行塞入七类。
- 静帧不能证明热源 active 或刚熄后 15 秒余热窗；液体颜色也不能单独证明易燃性。
- 远距、柜内、反光或遮挡导致标签不可核时保留 partial；普通玻璃器皿/教学展示不自动计风险。
- 未修改 r6、snapshot、gold、源授权或验收状态；未进行 git commit/push。
