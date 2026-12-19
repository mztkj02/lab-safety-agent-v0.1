# 扩展池23阳性 · 独立裁判 2/3（DeepSeek-V4.1-Flash）r768

- **任务**：task-163（扩展池23阳性·裁判2/3替换；原 commandcode DS 裁判超时未落盘）
- **reviewer**：DeepSeek-V4.1-Flash
- **role**：expansion_judge_2
- **facts_source**：expansion_core7pos_facts23_r768
- **依据口径**：`reports/fusion/risk_definition_user_confirmed_r746.md`
- **labels_not_viewed**：true（未看 Kimi 首筛标签/审计、其他 judge、任何标签）
- **user_authorized**：true
- **not_gold_yet**：true（AI 独立判定，非金标）
- **判定方式**：只读上述 facts23（含 Kimi 事实性视觉证据）与 r746 口径两份输入；基于文本证据判定，未直接查看图片。
- **记录时间**：2026-12-20 06:10 +08:00
- **JSON**：`reports/fusion/expansion_judge_deepseek_v41_r768.json`

## 一、汇总

| 指标 | 结果 |
|---|---|
| 判定条数 | 23 / 23 |
| visual_status | **yes 5 · partial 11 · no 7** |
| confidence | high 5 · med 16 · low 2 |
| out_of_scope | 14（in-scope 9） |
| 核心7阳性类型分布 | ppe_missing 6 · reagent_management 7 · flammable_near_heat 1 · food_or_drink 2 · spill_or_obstruction 0 · packaging_damage 0 · container_bulging 0 |

**scope 内（教学/实验动手）9条**
- yes（5）：`risk_022`（明火+同台白纸）、`risk_049`（储液瓶无标签）、`risk_068`（未加盖无标签黄液小瓶）、`risk_074`（倒液缺手套/护目镜）、`risk_104`（学生实验缺手套）
- partial（3）：`risk_044`（reagent，教学/器皿语境不确定）、`risk_052`（reagent，小瓶非普通性不确定）、`risk_066`（reagent，标签破损但名称仍可读）
- no（1）：`risk_057`（柜内标签过小/过远→人审）

**scope 外（非教学）14条**
- partial（8，实体证据上存在 core7 风险但场景 out-of-scope）：`incident_018`、`incident_048`、`incident_049`（ppe_missing）、`incident_058`、`incident_059`（food_or_drink）、`risk_050`、`risk_053`（reagent，产品静物）、`risk_101`（ppe_missing，历史照片）
- no（6）：`incident_005`、`incident_022`（专业危化清理，无明确 core7 达标项）、`incident_063`（历史插画）、`incident_114`（舞台表演）、`risk_062`（空瓶产品静物）、`risk_067`（历史照片，标签不可核验）

**关键说明**
1. 9条 incident 全部 out-of-scope：专业危化/汞清理、历史插画、舞台火焰表演。其中 018/048/049/058/059 因可见 ppe_missing 或 food_or_drink 给 partial 并注明 out-of-scope；其余 4 条 no。
2. 产品静物照 `risk_050`/`risk_053`/`risk_062`、历史照片 `risk_067`、历史黑白实验照 `risk_101` 标 out-of-scope；050/053/101 在实体证据上 partial。
3. `risk_044`（教学/器皿语境）与 `risk_052`（小瓶非普通性）按 r746 的"非普通器皿/教学展示"排除存在不确定性 → partial + low → human review；`risk_057` 柜内标签过小/过远按 r746 → 人审，不自动计阳性。
4. 无 spill_or_obstruction / packaging_damage / container_bulging 阳性：无"液体滩明确阻挡通道/出口"、无"包装破裂+暴露/鼓胀"、无"明显鼓胀或严重变形"证据。
5. 全部判定均为 AI 独立意见，`not_gold_yet=true`。

## 二、逐条判定一览

| # | sample_id | group | visual_status | risk_types | confidence | out_of_scope |
|---|---|---|---|---|---|---|
| 1 | incident_005 | incident | no | [] | med | true |
| 2 | incident_018 | incident | partial | [ppe_missing] | med | true |
| 3 | incident_022 | incident | no | [] | med | true |
| 4 | incident_048 | incident | partial | [ppe_missing] | med | true |
| 5 | incident_049 | incident | partial | [ppe_missing] | med | true |
| 6 | incident_058 | incident | partial | [food_or_drink] | high | true |
| 7 | incident_059 | incident | partial | [food_or_drink] | med | true |
| 8 | incident_063 | incident | no | [] | med | true |
| 9 | incident_114 | incident | no | [] | med | true |
| 10 | risk_022 | risk_topic | yes | [flammable_near_heat] | high | false |
| 11 | risk_044 | risk_topic | partial | [reagent_management] | low | false |
| 12 | risk_049 | risk_topic | yes | [reagent_management] | high | false |
| 13 | risk_050 | risk_topic | partial | [reagent_management] | med | true |
| 14 | risk_052 | risk_topic | partial | [reagent_management] | low | false |
| 15 | risk_053 | risk_topic | partial | [reagent_management] | med | true |
| 16 | risk_057 | risk_topic | no | [] | med | false |
| 17 | risk_062 | risk_topic | no | [] | med | true |
| 18 | risk_066 | risk_topic | partial | [reagent_management] | med | false |
| 19 | risk_067 | risk_topic | no | [] | med | true |
| 20 | risk_068 | risk_topic | yes | [reagent_management] | med | false |
| 21 | risk_074 | risk_topic | yes | [ppe_missing] | high | false |
| 22 | risk_101 | risk_topic | partial | [ppe_missing] | med | true |
| 23 | risk_104 | risk_topic | yes | [ppe_missing] | high | false |

## 三、逐条理由

### 1. incident_005 — no · [] · med · out_of_scope=true
画面为专业防化人员在黑色液体泄漏现场作业，属非教学的专业危化清理场景（out-of-scope）。穿T恤/迷彩裤者只是站在液体边缘，无法确认其在直接动手，银衣人员已有防护；且无液体滩明确阻挡通道/出口的证据，故不构成core7阳性。
- notes：spill可见但阻挡通道/出口未证实；不因旁观者着装判ppe_missing。out_of_scope=非教学应急清理。

### 2. incident_018 — partial · [ppe_missing] · med · out_of_scope=true
一名男子穿普通T恤向敞口蓝色大桶倾倒大量深色液体，属直接液体操作，但未见护目镜/面罩/防护服，仅单手可见戴手套，三件套不满足。场景不见白大褂与教学环境，更像非教学的操作/清理场景，故列partial并注明out-of-scope。
- notes：桶内液体/敞口清晰，但无阻挡通道/出口或泄漏滩证据，不判spill_or_obstruction；out_of_scope=非教学操作场景。

### 3. incident_022 — no · [] · med · out_of_scope=true
多名着防化服、可见面罩的人员在污染库房内处置桶与废料容器，属非教学专业危化清理（out-of-scope）。仅一名背向镜头者无法确认呼吸/面部防护，不能据此断言缺失；地面为泥浆碎屑而非明确液体滩阻挡通道，均不满足core7。
- notes：无法确认≠可见缺失；out_of_scope=专业危化清理。

### 4. incident_048 — partial · [ppe_missing] · med · out_of_scope=true
两名人员俯身直接整理塑料布和袋装物，穿白色防护服并戴手套，但未见护目镜或呼吸/面罩防护，动手场景下三件套中眼部防护缺失。该场景为汞泄漏后的专业清理作业，非教学实验，故partial+out-of-scope。
- notes：ppe_missing按可见眼部防护缺失；out_of_scope=专业危化清理。

### 5. incident_049 — partial · [ppe_missing] · med · out_of_scope=true
警戒清理区内一名仅穿高可视背心和普通衣物者戴橙色手套弯腰直接搬运袋子/桶，未见面部或呼吸防护，护目镜/实验服三件套不满足；其余人员着白色防化服并戴呼吸防护。场景为住宅外汞清理区，非教学实验，故partial+out-of-scope。
- notes：out_of_scope=非教学应急清理。

### 6. incident_058 — partial · [food_or_drink] · high · out_of_scope=true
在污染清理工作现场，紧邻穿全身防化服人员旁，两名普通着装男子正用瓶和杯实际饮用饮品，属已开封/食用/暴露的food_or_drink。场景为汞泄漏清理现场而非教学实验，故partial+out-of-scope。
- notes：饮品被实际饮用，符合4B；out_of_scope=非教学应急清理现场。

### 7. incident_059 — partial · [food_or_drink] · med · out_of_scope=true
清理作业台右下角有一罐已拉开拉环、罐口清楚暴露的饮料，符合已开封/暴露的food_or_drink。现场为穿防化服人员给狗冲洗的动物去污清理，非教学实验，故partial+out-of-scope。
- notes：out_of_scope=非教学动物去污清理。

### 8. incident_063 — no · [] · med · out_of_scope=true
画面是历史插画/艺术品：桌上明火与烟，着旧式服装者伸手，桌下散落纸张杂物，并非当代实验场景（out-of-scope）。火焰与纸不在同一台面且距离不明，不能证实同台面≤50cm的独立易燃物，故不判flammable_near_heat。
- notes：out_of_scope=历史插画。

### 9. incident_114 — no · [] · med · out_of_scope=true
表演者紧邻巨大火球与燃烧道具、火星四散，属舞台火焰表演（out-of-scope）。现场是刻意表演火焰，未见可与火同台面≤50cm的独立明确易燃物，普通深色衣物亦非规则所指独立易燃物，故不判flammable_near_heat。
- notes：out_of_scope=舞台表演。

### 10. risk_022 — yes · [flammable_near_heat] · high · out_of_scope=false
点燃的本生灯正在三脚架上加热盛蓝色液体的敞口烧瓶，active heat成立；同一实验台靠近灯及软管处散放多张白纸，无屏障隔开，构成同台面≤50cm的独立明确易燃物，符合3B。
- notes：教学实验场景，in scope。

### 11. risk_044 — partial · [reagent_management] · low · out_of_scope=false
近景清晰可见一只带塞透明玻璃瓶立于木台面、水槽旁，未见内容物标签，标签缺失证据成立；但事实注明教学/器皿语境使其是否属于非普通试剂容器不能确定。按2A仅对非普通/非教学器皿自动计，故判partial低置信并留人审。
- notes：非普通器皿属性不确定→human review；无其他类型证据。

### 12. risk_049 — yes · [reagent_management] · high · out_of_scope=false
近景两台带橙色盖与管路的透明试剂储液瓶紧邻BioTek分液仪，属非普通试剂容器且清晰可见；两瓶均未见内容物标签，符合2A近看可见标签缺失。
- notes：实验室内，in scope；仅reagent_management。

### 13. risk_050 — partial · [reagent_management] · med · out_of_scope=true
近景带塞1000ml玻璃试剂瓶盛黄色液体，仅见厂商与容量标记，无内容物/危险标签，按2A本可构成试剂标签缺失。但画面为孤立产品式静物照，非教学/实验动手场景，故partial+out-of-scope。
- notes：out_of_scope=产品静物照。

### 14. risk_052 — partial · [reagent_management] · low · out_of_scope=false
近景小透明玻璃瓶盛深蓝液体，螺纹瓶口明显未加盖，瓶身无内容物/危险标签，标签缺失可见。但小玻璃瓶是否属非普通试剂容器、是否有实验语境均未明确，按2A存在普通器皿排除的不确定性，判partial低置信并建议人审。
- notes：非普通器皿属性不确定→human review；无泄漏/阻挡证据不判spill。

### 15. risk_053 — partial · [reagent_management] · med · out_of_scope=true
近景琥珀色试剂瓶未加盖，玻璃塞已取下置于旁，瓶身无内容物标签，非普通试剂瓶标签缺失成立。但属清洁产品式静物展示（out-of-scope），且瓶内未见液体，风险证据有限，故partial。
- notes：out_of_scope=产品静物照；瓶内未见液体。

### 16. risk_057 — no · [] · med · out_of_scope=false
敞开式试剂柜三层摆满瓶子，多数标签可见但许多过远/过小无法辨认；按r746远距/看不清→人审，不自动计阳性，且未见明确无标签瓶或破损泄漏。无渗漏、无破损容器，故不构成core7阳性。
- notes：远距/小标签→human review，不计自动阳性；无泄漏。

### 17. risk_062 — no · [] · med · out_of_scope=true
近景产品式展示透明实验室瓶，蓝色螺纹盖、刻度清晰、瓶体完好且看似为空，无内容物/危险标签。空瓶无内容物、且为产品静物照（out-of-scope），不构成试剂管理或其他core7风险。
- notes：out_of_scope=产品静物照；空瓶无内容物。

### 18. risk_066 — partial · [reagent_management] · med · out_of_scope=false
近景带盖琥珀色Rhodamine B试剂瓶，纸标签大面积污渍、磨损且下缘撕裂，属可见标签破损。但主化学名仍可辨，身份识别未完全丧失，故判partial而非yes。
- notes：标签破损+名称仍可读→partial；无其他类型。

### 19. risk_067 — no · [] · med · out_of_scope=true
历史照片：一位坐着的男子被密集玻璃管架与许多小容器包围，多数标签过小/退化无法核验，且无动手操作或加热。属历史影像（out-of-scope），且不满足近看可见标签缺失/破损条件，不判core7阳性。
- notes：out_of_scope=历史照片；远距/退化标签→人审。

### 20. risk_068 — yes · [reagent_management] · med · out_of_scope=false
近景未加盖透明小瓶盛黄色液体，正立于有标签的Sodium ethoxide容器前，为化学试剂操作台语境；瓶身无内容物标签，符合2A近看可见标签缺失+非普通试剂容器。
- notes：标签缺失清晰；非普通性依据实验室试剂语境，置信度med。

### 21. risk_074 — yes · [ppe_missing] · high · out_of_scope=false
人员穿白大褂正在将玻璃容器中的液体倒入实验室废液漏斗，属台前动手；倒液的手未戴手套，眼部仅普通眼镜而非密封护目镜。三件套缺手套与护目镜，符合ppe_missing。
- notes：实验室危废操作，in scope。

### 22. risk_101 — partial · [ppe_missing] · med · out_of_scope=true
历史黑白实验照片：女子穿白大褂徒手操作玻璃分离装置与小容器，未戴护目镜或手套，动手场景三件套不全。属历史影像（out-of-scope），故partial而非yes。
- notes：out_of_scope=历史照片；证据显示徒手动手。

### 23. risk_104 — yes · [ppe_missing] · high · out_of_scope=false
三名学生在化学实验课中穿白大褂并戴透明护目镜；持试管及操作玻璃器皿的学生均徒手，未见手套，动手场景三件套缺手套，符合ppe_missing。
- notes：教学实验课，in scope；仅缺手套。

---

*本文件由独立裁判 expjudge-ds2-r768 生成；仅写本 JSON/MD 两份输出，未改数据/gold，未 commit。*
