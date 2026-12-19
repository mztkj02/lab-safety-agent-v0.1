# 扩展池batch2 50阳性·裁判1/3：Qwen3.8-Flash 独立判定（r769）

- reviewer Qwen3.8-Flash；role expansion_b2_judge_1；仅读facts50+r746；未读首筛/其他judge/标签；AI非gold。
- 说明：原agent报错前已落盘完整JSON（50/50，Lead校验ID/字段合法）；MD由Lead据JSON补。
- 状态：**yes 7 / partial 25 / no 18**；out_of_scope=7。

| sample | status | types | conf | reasons |
|---|---|---|---|---|
| commons_005 | partial | reagent_management | med | 事实称开放货架/台面上大量试剂瓶“Several labels are visible, but others are small, turned away, or obscured by the crowded arrangement”。 |
| commons_011 | partial | reagent_management | med | 台面被“Papers, books, electronic equipment, and loose cables”覆盖，后方瓶标“too small or distant to read”。；标签远距不可辨→人审(partial)；散落线 |
| commons_072 | partial | ppe_missing | med | 事实称“A bare hand holds a long thin NMR sample tube... No glove is worn; the tight crop does not show a laboratory coat or |
| commons_245 | partial | reagent_management | med | “Shelves are densely filled with bottles and jars, many bearing small labels... markings are not readable at this resolu |
| commons_092 | partial | reagent_management | med | “A person in a white coat holds up a test tube”＝006式（白大褂+持试管、无护目镜/手套），按r746正常，不判ppe_missing。；后排瓶标“cannot be read at this |
| commons_093 | partial | ppe_missing | med | “uses both bare hands to adjust a component on powered bench equipment... face is close to the apparatus and no eye prot |
| commons_099 | yes | ppe_missing | high | “A person in a shirt leans over a metal vessel and adjusts its top with bare hands. No lab coat, gloves or eye protectio |
| commons_101 | partial | reagent_management | low | “A smiling person holds a large crocodile skin above a table crowded with other skins”，动作为标本展示而非化学动手。；背景瓶标“too distant o |
| commons_108 | partial | reagent_management | med | “A row of amber reagent bottles with pale, apparently blank or unreadable labels sits on the shelf directly behind the i |
| commons_115 | yes | ppe_missing | high | “A person in a suit leans close to glass apparatus and adjusts it with bare hands. No lab coat, gloves or eye protection |
| commons_308 | yes | ppe_missing | med | “A person wearing goggles and blue gloves adds liquid to a burette... wears a purple knitted top and apron-like garment  |
| commons_311 | yes | reagent_management | med | “Several front-facing labels are blank, partly obscured or not legible, while the bottles appear to be standing in the h |
| commons_312 | yes | ppe_missing | high | “A person in a blue short-sleeved shirt leans into a hood and works with both arms inside; ordinary eyeglasses are visib |
| commons_314 | partial | — | med | “The hood interior and glass apparatus are heavily blackened, with soot and debris across the work surface and damaged l |
| commons_317 | partial | flammable_near_heat,reagent_management | low | “An amber reagent bottle with an unreadable label stands on the same crowded bench close to the apparatus, but the displ |
| commons_321 | partial | reagent_management | low | “Most containers are small in the wide view and their labels cannot be assessed reliably”。；远景不可辨→按2A人审partial；橱内拥挤、含foil |
| commons_323 | partial | reagent_management | low | “hazard panels visible but fine contents text not reliably readable”→标签并非缺失，仅细字不可读→partial。；“Multiple uncovered beakers, |
| commons_324 | partial | reagent_management | low | “The hood is marked as a hazardous-waste satellite accumulation area... small cups or containers sit along the lower rea |
| commons_326 | partial | reagent_management | low | “The amber bottles appear to be standing as stock inside the hood, but their labels are too distant or obscured to read” |
| commons_334 | yes | ppe_missing | med | “A person wearing goggles and blue gloves handles a small flask and apparatus inside a hood. The person's knitted short- |
| commons_335 | partial | reagent_management | med | “The bottle labels are too small or turned away to assess their contents and condition”。；柜内标签不可辨→按2A“柜内看不清”→partial人审；“a |
| commons_141 | partial | reagent_management | low | “An empty laboratory... The bottles are too distant to determine whether labels are present or legible”。；无人动手（空实验室），标签存在 |
| commons_345 | partial | reagent_management | med | “An FPLC system has multiple clear blue-capped bottles on top and beside the instrument. Their labels are absent from vi |
| commons_353 | partial | reagent_management | low | “An empty HPLC room... Bottle labels are too distant or obscured to verify”。；无人场景+远距/柜内不可辨→仅partial人审，不构成确证缺失。 |
| commons_357 | yes | reagent_management | med | “At least one front bottle has no label visible from this angle, while writing on other bottles is not legible”。；仪器前排近距试 |
| commons_045 | partial | ppe_missing | med | “人员戴手套打开大型低温容器的黑色顶盖并操作内部物件。可见前臂裸露，面部未入镜，因此无法确认护目镜情况”。；手套在场、前臂裸露提示实验服覆盖不足，但护目镜不可见亦不可证无→证据不全→partial。 |
| commons_047 | partial | ppe_missing | med | “戴手套人员正抬起台式设备盖子，另一只手处理装有玻璃器皿的托盘。可见前臂裸露，面部未入镜，无法确认眼部防护”。；同045：手套有、护目镜不可判、前臂裸露→partial人审。 |
| risk_136 | partial | ppe_missing | low | “The seated foreground worker appears to handle a small item without clearly visible gloves or protective eyewear, but t |
| commons_167 | partial | ppe_missing | low | “Two people in gowns, masks, and hair covers sit at a lit cabinet... The person on the right is manipulating a small ite |
| commons_177 | partial | flammable_near_heat | med | “A small open flame burns in a metal lamp at the center of the cabinet work surface. Numerous disposable-looking plastic |
| commons_293 | partial | reagent_management | med | “Numerous labels are small, discolored, or not legible behind the glass, and a plastic bag lies on the bottom shelf”。；玻璃 |
| risk_163 | partial | ppe_missing | low | “A man in white lab coat and blue gloves reaches up to overhead tubing/equipment in a lab; no eye protection visible whi |

- 全50条见同名JSON；仅AI裁判一票，待合并。
