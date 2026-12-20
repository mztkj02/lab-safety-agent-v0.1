# r776 Kimi 缺失风险外部采集报告

## 结果

交付 **10 张经逐图查看的候选**，非 gold、非验收，仍需独立首筛与共识/人审。

| risk_hint | 数量 | 内容 |
|---|---:|---|
| `spill_or_obstruction` | 8 | NIH 实验室真实汞泄漏 1；学校科学教室处置演示 7（含地面收集、汞珠、垃圾袋阻挡、警戒胶带封门） |
| `packaging_damage` | 2 | 破损玻璃温度计与旁边汞珠 |
| `food_or_drink` | 0 | 未找到许可与语境都合格的图片 |
| `container_bulging` | 0 | 找到真实鼓包电池但为 RAID 维修语境，排除 |

来源：**CDC/ATSDR 7 帧 + US EPA OSC 3 张**。CDC 帧均来自学校汞泄漏清理培训视频；EPA 包含 1 张明确标注为 “Mercury spilled in an NIH lab” 的实拍。

- 图片：`data/real_ehs_expansion_r776/missing_kimi/images/`
- Manifest：[JSON](../../data/real_ehs_expansion_r776/missing_kimi/manifest.json) / [CSV](../../data/real_ehs_expansion_r776/missing_kimi/manifest.csv)
- 最终接触表：[final_contact.jpg](../../data/real_ehs_expansion_r776/missing_kimi/review/final_contact.jpg)
- 可复跑脚本：[scout_expansion_r776_kimi.py](../../scripts/scout_expansion_r776_kimi.py)
- 结构化报告：[JSON](./real_ehs_expansion_r776_kimi_scout.json)

## 最终候选

| ID | 风险 | 场景/时间戳 | 尺寸 | 许可状态 |
|---|---|---|---:|---|
| extkimi_001 | spill | EPA：NIH 实验室汞泄漏实拍 | 432×244 | EPA 公有领域暂定，逐项复核 |
| extkimi_002 | spill | CDC 科学教室泄漏检查，13:00 | 400×226 | CDC/ATSDR public domain |
| extkimi_003 | spill | CDC 地毯汞珠特写，15:10 | 400×226 | 同上 |
| extkimi_004 | spill | CDC 实验台旁地面清理，15:30 | 400×226 | 同上 |
| extkimi_005 | spill | CDC 戴手套收集可见泄漏，16:10 | 400×226 | 同上 |
| extkimi_006 | spill/obstruction | CDC 教室长凳间清洁垃圾袋，17:10 | 400×226 | 同上 |
| extkimi_007 | spill | CDC 手电检查实验台下方，17:20 | 400×226 | 同上 |
| extkimi_008 | spill/obstruction | CDC 处置时警戒胶带封闭门口，18:30 | 400×226 | 同上 |
| extkimi_009 | packaging_damage | EPA 破温度计与汞珠特写 | 1280×906 | EPA 公有领域暂定，逐项复核 |
| extkimi_010 | packaging_damage | EPA 工作台两支温度计及汞残留 | 413×253 | EPA 公有领域暂定，逐项复核 |

## 检索审计与排除

- Commons 共执行 **80 个规格**：73 个多语言/词形检索 + 7 个精确分类；审看 22 张开放许可 raster 缩略图，最终保留 0。
- `Chemical accidents`、`Laboratory accidents`、`Mercury spills`、`Broken laboratory glassware`、`Swollen lithium-ion batteries`、`Battery swelling`、`Food in laboratories` 七类均以 API 返回 0 成员，未把它们当作已存在的有效分类。
- 德语 `Essen im Labor` 命中城市 Essen 的纪念碑；其他噪声包括 DjVu/PDF、博物馆器皿、食品检测、艺术品修复实验室和火星地貌。
- 德语电池词找到 [HP Raid Controller Battery](https://commons.wikimedia.org/wiki/File:HP_Raid_Controller_Battery.jpg)（CC BY 3.0 de），确有鼓包，但不是教学实验室，排除。
- Openverse API/网页在本环境连接超时；Flickr 网页检索只得到食品检测/咖啡馆或 NC/ND 线索，未下载、未冒充已审看。
- CDC 学生版 `Don't Mess with Mercury` 虽为高分辨率且 Commons 标为 public domain，但两张汞特写没有更宽的实验室场景、呈库存素材形式，最终未纳入，避免凑数。

## 去重与验证

- 对 r775 heat 基线（覆盖既有 data 16,130 张图及 manifest 哈希；6,703 个唯一 SHA256）和 r775 全部 raster（额外 244 个唯一 SHA256）做精确 SHA256 去重。
- 另查 r766 与 r775 missing 系列的来源页 URL。
- **重复文件 0，重复来源页 0**；未做感知哈希去重。
- 10 个 manifest 项、10 个 CSV 行、10 个图像文件一致；逐张 SHA256、字节数、宽高校验通过；最终接触表已目视复核。

## 后续可行动线索

1. `food_or_drink`：在可连通环境运行 [Openverse eating in laboratory](https://api.openverse.org/v1/images/?q=eating%20in%20laboratory&license=cc0,by,by-sa&page_size=20)，或核查 [Flickr laboratory coffee 开放许可过滤](https://www.flickr.com/search/?text=laboratory%20coffee&license=4%2C5%2C8%2C9%2C10)。必须同时看到饮食行为与实验工作区；排除咖啡馆、食品检测、NC/ND。
2. `container_bulging`：运行 [Openverse swollen reagent bottle](https://api.openverse.org/v1/images/?q=swollen%20reagent%20bottle&license=cc0,by,by-sa&page_size=20)，并替换为 `swollen chemical container` / `bulging reagent bottle`；仍需实验室语境。
3. [Roboflow swollen-battery](https://universe.roboflow.com/datasettocode/swollen-battery) 页面宣称 CC BY 4.0，仅作线索；需逐图追溯原始许可，并只保留可能的电子/教学实验室场景。当前未下载、未验证语境。

## 限制

- 7 张 CDC 图是**摆拍的学校科学教室处置演示**，不是失控事故，且只有 400×226；适合候选筛选，不应直接当作真实事故 gold。
- EPA 图片位于美国政府来源站，但页面未列个人摄影者；报告标为 provisional public domain，公开再分发前须逐项确认。
- 未补出 `food_or_drink` 与 `container_bulging`，没有使用工业清理、街面碎瓶或普通食品实验室图片凑覆盖率。
- 未提交 git commit。
