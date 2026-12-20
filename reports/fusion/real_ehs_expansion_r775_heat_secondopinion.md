# r775 heat 候选独立第二意见（非 gold）

- **reviewer**: DeepSeek-V4.1-Flash (CommandCode high-speed)
- **role**: `r775_heat_second_opinion`
- **reviewed_at**: 2026-12-20T13:47:00+08:00
- **n**: 8（`extheat_004, 007, 013, 015, 016, 017, 029, 034`）
- **not_gold**: true · **not_acceptance**: true
- **产物**: `reports/fusion/real_ehs_expansion_r775_heat_secondopinion.json` / `.md`（本文件）；未 commit

## 范围、规则与独立性

- **只读输入**：`data/real_ehs_expansion_r775/heat/manifest.json`（取 `local_path`/`title`/`description`）、8 张原图 `data/real_ehs_expansion_r775/heat/images/extheat_*.jpg`（逐张 `read_image` 看原图，另对同一像素做局部放大核对细节）、`reports/fusion/risk_definition_user_confirmed_r746.md`。
- **独立性**：**未读 Lead 首筛报告**（`real_ehs_expansion_r775_heat_screen.*`）；不做与 Lead 的对比/一致性统计（`agrees_with_lead=null`）。
- **3B 口径**（r746）：`flammable_near_heat` = **active heat**（含刚熄灭/仍烫的余热，≤15s 窗口）+ **独立、明确可辨的易燃物** + **同台面 ≤50cm**；阈值/距离/条件均可由用户调整。
- **PPE**：按 r773，`ppe_missing` 已豁免；本次未评估、未计入任何 PPE 风险。
- **字段定义**：
  - `visual_status`：对该候选 core7 风险的整体画面支持度。`yes`=图内直接可见、证据明确；`partial`=只有部分线索，或需来源背景/放宽口径才能定性；`no`=画面不支持该风险。
  - `active_heat`：`yes`=画面直接可见在加热（明火、炽红、沸腾/蒸汽等）；`no`=明确未在加热；`uncertain`=加热装置已通电/疑似工作，但静帧无法确认实际加热状态。
  - `risk_types`：只填 core7；本次是 heat 专项复审，**只评 `flammable_near_heat`**，其余 6 类未评分。`[]`=未计任何 core7 风险。
  - `out_of_scope`：场景范围标记（演示/非教学实验操作场景），不是风险标签。

## 汇总

| 指标 | 结果 |
|---|---|
| visual_status | **yes 0 · partial 3 · no 5** |
| active_heat | **yes 2 · no 0 · uncertain 6** |
| risk_types（出现行数） | `flammable_near_heat` 3 行（全部为 partial，无 confirmed yes） |
| rows_with_any_core7_risk | 3（004、013、015） |
| confirmed_yes_rows | 0 |
| out_of_scope=true | 1（034） |

- **partial（3）**：`extheat_004`、`extheat_013`、`extheat_015`（均为 `flammable_near_heat` 候选线索，需人审）
- **no（5）**：`extheat_007`、`extheat_016`、`extheat_017`、`extheat_029`、`extheat_034`
- **active_heat=yes（2）**：`extheat_004`（本生灯蓝色明火）、`extheat_034`（九罐彩色明火）；其余 6 张仅见通电/疑似加热装置，无火焰、沸腾或蒸汽，记 `uncertain`。
- **解释**：8 张中**没有一张满足 3B 的 confirmed yes**。034 明火确凿，但燃料（甲醇/棉）即火焰自身、无独立易燃物，且属演示场景；004 明火确凿，但近旁只有未定性液体与普通可燃物/本生灯自带气管，只到 partial。013、015 另有加热状态未确认。007、016、017、029 均无可确认的 active heat，也无可辨认的独立易燃物。

## 逐图判定表

| # | sample_id | 标题（manifest） | visual_status | active_heat | risk_types | out_of_scope | confidence |
|---|---|---|---|---|---|---|---|
| 1 | extheat_004 | Flamability of sugar test for recognizing organic and inorganic property.jpg | partial | yes | flammable_near_heat | false | medium |
| 2 | extheat_007 | Distillation 2-3.jpg | no | uncertain | [] | false | medium |
| 3 | extheat_013 | Preparation of Cp(star)RhCl2 dimer.jpg | partial | uncertain | flammable_near_heat | false | low |
| 4 | extheat_015 | Distillation of dry and oxygen-free toluene.jpg | partial | uncertain | flammable_near_heat | false | low |
| 5 | extheat_016 | Distillation setup.JPG | no | uncertain | [] | false | medium |
| 6 | extheat_017 | Fraktionierte Destillation - Laboratory Fractional distillation apparatus - (1).jpg | no | uncertain | [] | false | medium |
| 7 | extheat_029 | Turner Lab, Chemistry Department (8782696315).jpg | no | uncertain | [] | false | medium |
| 8 | extheat_034 | Coloured flames of methanol solutions of metal salts and compounds.jpg | no | yes | [] | true | high |

## 逐图理由（引画面证据）

### 1. extheat_004 — partial · active_heat yes · [flammable_near_heat] · medium
**画面**：深色实验台右下角本生灯有清晰蓝色明火（底座金属圆盘、竖直灯管）；橙黄色橡胶气管从右侧盘绕并紧贴灯口。左前玻璃烧杯盛琥珀色液体；中后方半透明塑料挤压瓶盛乳白色液体、**无标签**；左后试管架、蓝色气阀。
**判定**：明火确认 active_heat=yes。但烧杯/瓶内液体无法从画面辨明为易燃物；橙色橡胶气管是本生灯自带气路（非独立易燃物），塑料瓶至多是普通可燃物。**不满足“独立明确易燃物”**，只够 partial（明火 + 邻近可燃物/未定性液体），建议人审。

### 2. extheat_007 — no · active_heat uncertain · [] · medium
**画面**：白色台面，蓝色圆筒形电热套内插圆底烧瓶，左接控制盒（旋钮有档位、电源线接入），不见火焰/红光/蒸汽/沸腾。右侧接收烧杯盛冰水混合物，坐在锡箔上、下垫一叠白纸巾；蒸气/冷凝管接至烧杯。高温/耐热塑料夹为普通塑料。
**判定**：装置像在蒸馏，但是否真正加热无法确认（uncertain）。纸巾/塑料夹是有机可燃物但非“明确易燃化学品”，且距电热套目测约 30cm；画面 50cm 内**无独立明确易燃物**，判 no。

### 3. extheat_013 — partial · active_heat uncertain · [flammable_near_heat] · low
**画面**：通风橱内蓝色 DRAGON LAB 加热/搅拌器，显示屏亮（“0812”）、绿色指示灯亮；圆底烧瓶（深棕红色液体）坐在油浴中，插温度探针；上方为冷凝管/旋塞。**粉红色乳胶气球**经黑色接头绑在旋塞顶部，位于热浴上方约 25–40cm。左后小塑料杯盛棕色液体、右下小塑料盖/杯，内容颜色可见但不可辨；多条米白色橡胶管连接冷凝管。
**判定**：通电且屏显/绿灯亮，但无沸腾/蒸汽，无法区分“加热”还是“仅搅拌”（uncertain）。粉红气球是可辨认的橡胶类可燃物，但在装置顶部、作为装置一部分（非独立放置），且只按画面估计距离。**只判 partial/low**，需人审。

### 4. extheat_015 — partial · active_heat uncertain · [flammable_near_heat] · low
**画面**：通风橱内两套加热位。左：蓝色加热/搅拌器（绿色开关亮）上玻璃浴槽盛深绿色油浴、内置圆底烧瓶；右：Heidolph 加热板（两颗绿色开关亮）上圆底烧瓶包锡箔、冷凝管；均无火焰/沸腾/蒸汽。两热源之间偏后约 30cm：一只琥珀色玻璃试剂瓶，瓶口插白色塑料漏斗、垫在白纸巾/纸上，标签不可读、内容不明；橙色橡胶软管多处盘绕在热源与瓶周围；台面另有揉皱铝箔。
**判定**：两机通电但实际加热状态不确定（uncertain）。标题/描述提示“toluene 蒸馏”，但画面只能确认“未定性试剂瓶 + 纸巾 + 橙色胶管”，**不能从画面认定瓶内是甲苯或其他易燃物**。因此仅 partial/low（需来源背景/人审确认瓶内容物与距离）。

### 5. extheat_016 — no · active_heat uncertain · [] · medium
**画面**：近景 500 mL 三口圆底烧瓶盛浅黄色浑浊液，坐在黑色电热套上；中颈/蒸馏支管包铝箔，插温度计；侧臂接冷凝管。无火焰、无炽红、无蒸汽/沸腾指示。右后方窗边台面上仅有一件失焦的蓝色塑料小物（形似塑料夹/片，无法辨为易燃物）；背景为窗框。
**判定**：加热状态不确定（uncertain）；画面内**无独立明确易燃物**（也无可辨的试剂瓶），判 no。来源描述为硝酸蒸馏——硝酸为氧化剂而非易燃物，不改变判定。

### 6. extheat_017 — no · active_heat uncertain · [] · medium
**画面**：教学实验台，白色织物/陶瓷保温电热套内圆底烧瓶盛橙色液体，上方连接分馏用玻璃装置、温度计与红色夹具；黑色电源线从电热套引出。无火焰/沸腾/蒸汽/指示灯。右侧为红色橡胶接管连玻璃/金属件，左侧为透明软管；背景架上有装蓝色液体的烧杯（较远）。
**判定**：电热套连线但加热是否进行无法确认（uncertain）；周围只有玻璃、夹具、接管等装置部件，无独立放置的明确易燃物，判 no。

### 7. extheat_029 — no · active_heat uncertain · [] · medium
**画面**：通风橱内两套反应/加热位。左：蓝色加热搅拌器、金属环上玻璃浴槽盛透明液体，内置圆底烧瓶（内壁覆棕黑色颗粒状物料）；右：圆底烧瓶盛黄色带泡/颗粒液体，前景为失焦圆形温控表盘。多条橙色橡胶软管（冷凝冷却水管）在两侧盘绕，蓝色胶帽/塑料件在后方。无火焰、无明确沸腾蒸汽或加热指示灯。
**判定**：装置疑似加热/反应，但 active heat 不能确认（uncertain）。橙色胶管是冷却水管、蓝色胶帽/塑料件为装置部件或普通可燃物，无标签瓶或明确易燃化学品，判 no；若后续确认正在高温加热、且口径把普通橡胶/塑料装置部件也纳入，可复查为 partial/人审。

### 8. extheat_034 — no · active_heat yes · [] · out_of_scope true · high
**画面**：暗背景，九个金属罐（金色口沿）一字排开在木板/台面上，每罐口喷出清晰彩色火焰（粉、洋红、橙黄、白、绿、青、蓝、紫等），罐身有反光、无其他物品。
**判定**：九处明火 → active_heat=yes。来源描述为甲醇盐溶液浸棉点燃的焰色展示，**燃烧的甲醇/棉即火焰自身燃料**，不构成“独立明确易燃物”；罐旁无其他独立易燃物，故不判 `flammable_near_heat`。场景为演示/展示性焰色，而非实验台 EHS 操作 → `out_of_scope=true`。若用户把演示场景也纳入且要求对此类明火作一般消防关注，另议，但非 core7。

## Limits

1. **second opinion only; not gold; not acceptance; one model**（单个模型实例：DeepSeek-V4.1-Flash via CommandCode high-speed；本步无人工仲裁、无多模型共识）。
2. 仅复审指定的 8 张 heat 首筛候选；其余 42 张 manifest 图未看，不对全 50 张集合下结论。
3. **未读 Lead 首筛报告**，`agrees_with_lead=null`，未做一致性对比（保持独立性）。
4. 输入仅 manifest（标题/描述/风险提示）与 `images/` 下 1024px 级 Wikimedia 缩略 JPG；未取外站原图或其他元数据。细节放大裁片仅取自同一像素、仅作观察用，未入工作区。
5. 静帧无法确认通电热板/电热套是“真在加热”还是“仅搅拌/待机”，也无法判断余热是否在 15s 窗口内；故除明火外均为 `active_heat=uncertain`。
6. 无标签瓶/杯/烧瓶内容物、失焦小物身份不可核；≤50cm 距离为透视估计，无标尺，误差可能较大。
7. `risk_types` 限 core7 且本次只评 `flammable_near_heat`；其他可能问题（如无标签试剂管理、PPE）未评分；PPE 缺失按 r773 豁免、未计。
8. `extheat_034` 的 `out_of_scope=true` 是场景范围判断（演示/展示而非教学实验操作），不是风险标签或验收结论。
9. 未 commit；工作区只新增这两个报告文件。
