# 扩展池batch2 50阳性·GLM-5.4裁判 part3（20条）r769

- reviewer: GLM-5.4 | role: expansion_b2_judge_3_part3 | task: task-182
- facts_source: `expansion_b2_facts50_r769.json`（仅事实；未读首筛verdict/其他judge/标签）| labels_not_viewed=true | user_authorized=true | not_gold_yet=true
- 口径：`risk_definition_user_confirmed_r746.md` 用户7类 + `expansion_judge_protocol_r769.md`；AI独立判定，非gold。
- 口径约定：partial 行的 risk_types 列出待人审的候选类；topup_by_lead（Lead 缩略contact sheet）3 条保守判 partial。

## 结果概览

| 项 | 值 |
|---|---|
| reviewed | 20 |
| status | yes 6 / partial 13 / no 1 |
| confidence | high 3 / med 14 / low 3 |
| risk_types（含partial候选） | ppe_missing 11, reagent_management 7, flammable_near_heat 1 |
| risk_types（仅yes） | ppe_missing 6 |
| out_of_scope | 0 |

yes：commons_356, commons_045, commons_047, risk_110, risk_111, commons_170 ｜ no：risk_124

## 逐条

| sample_id | status | risk_types | conf | reasons | notes | oos |
|---|---|---|---|---|---|---|
| commons_335 | partial | reagent_management | med | 穿白大褂者蹲开通风柜下柜（取物，非动手操作），不判PPE；柜内瓶签太小/背向无法判读 → 2A 柜内看不清人审 | active_heat=no；无其他core7证据 | false |
| commons_141 | partial | reagent_management | med | 空实验室无人，不判PPE；小瓶太远无法判断标签有无/可读 → 2A 人审 | 无热源/食品/泄漏/包装/胀袋 | false |
| commons_345 | partial | reagent_management | med | FPLC 顶部/旁多只蓝盖透明瓶，标签不在视野或太小无法核实 → partial 人审 | 无人；无其他core7证据 | false |
| commons_353 | partial | reagent_management | med | 空HPLC室；架子上和壁柜内瓶签太远/被遮无法核实 → 柜内/远距人审 | 无人；无其他core7证据 | false |
| commons_355 | partial | reagent_management | med | 白大褂者坐在电脑前（非动手）不判ppe_missing；仪器顶部数瓶标签在全景下无法核实 → partial；左侧垂落电缆属纯阻挡无液体，不在5A（需液体+阻挡）内 | 电缆=绊倒隐患，core7外，仅备注；facts 未描述瓶签 | false |
| commons_356 | yes | ppe_missing | high | 白大褂+护目镜者裸手操作含绿色液体的层析柱，另一裸手在未盖盖的烧瓶/试管旁；动手操作缺手套 | 白大褂/护目镜齐全，仅缺手套；未盖盖容器非core7类 | false |
| commons_357 | partial | reagent_management | med | GC/LC 前数小瓶，至少前一只从此角度看不到标签，其余字迹不可读；“此角度不可见”可能为标签背向 → partial 人审 | 无人；无其他core7证据 | false |
| commons_045 | yes | ppe_missing | med | 戴手套者打开大型低温容器顶盖并操作内部物件（动手），前臂裸露=无白大褂袖；手套有、实验服缺；面部未入镜护目镜无法核实 | 若用户把裁切/不可评估帧视为partial，则降为partial；实质隐患为低温操作前臂裸露 | false |
| commons_047 | yes | ppe_missing | med | 戴手套者抬起台式设备盖并处理玻璃器皿托盘（动手），前臂裸露=无白大褂袖；手套有、实验服缺；眼部防护无法核实 | 同 commons_045 裁切说明 | false |
| risk_110 | yes | ppe_missing | med | 白大褂者裸手在玻璃容器间倾倒液体，仅戴普通眼镜而非密闭护目镜；主动倾倒超出006式“持试管”静态豁免 | 006边界：若用户把006扩至任何穿白大褂者倾倒/持器皿，则改no | false |
| risk_111 | yes | ppe_missing | high | 两名白大褂者在拥挤台面裸手操作玻璃器皿，均无护目镜；动手操作缺三件套中两件 | 006边界原则上适用，但“台面操作玻璃器皿”属主动操作而非静态持试管 | false |
| risk_124 | no | [] | med | 一次性隔离衣+帽子+蓝手套者示教中举起小白鼠，操作者与围观学生均无护目镜；r746 示教（示教）与参观（参观）豁免 → 不判ppe_missing | 仅缺护目镜；若用户取消操作者示教豁免则为ppe_missing | false |
| risk_136 | partial | ppe_missing | low | 蓝色隔离衣+帽子工人们操作分析仪器；前景坐者似裸手且无护目镜但手部太小；动手操作手套/护目镜无法核实 → partial 人审 | 隔离衣有；手/脸分辨率低 | false |
| commons_167 | partial | ppe_missing | med | 隔离衣+口罩+帽子两人坐在亮灯生物安全柜前；右侧者操作小物件，未见眼部防护，手部细节有限；动手缺护目镜但手套无法核实 → partial 待全分辨率复核 | 若全分辨率确认无护目镜则为 yes ppe_missing | false |
| commons_170 | yes | ppe_missing | high | 蓝色工作服+青色手套者在柜内主动移液，眼区裸露无护目镜/安全眼镜；动手移液缺眼部防护 | 工作服/手套齐全，仅缺护目镜 | false |
| commons_177 | partial | flammable_near_heat | med | 金属灯小火苗在生物安全柜台面中央燃烧（active_heat=yes），周围紧邻多只塑料培养皿（数只未盖）；塑料皿属普通耗材而非明确易燃试剂（未描述酒精/溶剂瓶）→ 按协议 partial 而非确认 | 柜内酒精灯为常规无菌操作，用户可排除；全分辨率若有酒精/溶剂容器 → yes | false |
| commons_293 | partial | reagent_management | med | 玻璃门柜密集摆放老化试剂瓶，标签小/变色/隔玻璃不可读；非清晰可见的缺标签 → 2A 人审；底层塑料袋非core7项 | 无人；若为老式/陈列藏品则标 out_of_scope | false |
| risk_154 | partial | ppe_missing | low | 蓝手套+白大褂调显微镜，未见眼部防护，但证据来自低分辨率contact sheet；调显微镜属仪器动手、口径边缘（非化学操作）→ 保守 partial | topup_by_lead=true；全分辨率确认面部；用户可考虑显微镜操作豁免护目镜 | false |
| risk_163 | partial | ppe_missing | low | 白大褂+蓝手套男子仰手够头顶管路/设备，作业中未见眼部防护；属动手但证据来自contact sheet且面部可能背向 → partial | topup_by_lead=true；全分辨率确认 | false |
| risk_164 | partial | ppe_missing | med | 白大褂+蓝手套者在试管架上方移液，未见护目镜，与 commons_170 高置信确认的模式一致；证据来自contact sheet → 保守 partial 待全分辨率确认 | topup_by_lead=true；若确认则 yes ppe_missing（仅缺护目镜） | false |

## 给用户的边界提示

1. **006式 vs 主动操作**：risk_110（倾倒）、risk_111（台面操作玻璃器皿）均穿白大褂但裸手无护目镜；本裁判把006豁免限定为“静态持试管”，若用户放宽则两条改 no。
2. **示教豁免**：risk_124 操作者举鼠示教无护目镜，按 r746 示教豁免判 no；若豁免仅针对观众则改 yes。
3. **裁切帧**：commons_045/047 面部未入镜、前臂裸露（=无白大褂袖），本裁判判 yes（实验服缺失已可确认）；若用户认为裁切帧应整体人审则改 partial。
4. **火源旁塑料皿**：commons_177 仅普通耗材邻火，按协议 partial；如需把塑料皿视为易燃物可改 yes。
5. **纯阻挡**：commons_355 垂落电缆无液体，不在 5A 内；如需增加 obstruction-only 类请告知。
6. **远距/柜内瓶签**：commons_335/141/345/353/355/357/293 共 7 条按 2A “看不清→人审” 判 partial。
