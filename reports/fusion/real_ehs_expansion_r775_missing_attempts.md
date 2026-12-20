# 外部采集r775对4个零覆盖类型的尝试：3轮102张，有效0

目标：补 **food_or_drink、spill_or_obstruction、packaging_damage、container_bulging**（holdout r774中全0）。

| 轮次 | 查询/来源 | 下载 | 结果 |
|---|---|---:|---|
| A1 generic | eating/drinking/food in lab; chemical spill lab; damaged reagent bottle; swollen pouch/bulging container等 | 12 | food_drink 6（食品检测实验室/太空厨房/历史喝放射性钠）；container_bulging 6（牛蛙5、花1）→**有效0** |
| A2 分类 | Broken glass bottles/bowls/cups; Shattered glass on the ground | 45 | 街道/海滩碎酒瓶、博物馆藏品、淋浴门、水杯、Ig Nobel舞台→**有效0** |
| A3 实验室词 | chemical spill / chemical spill cleanup / laboratory spill | 45 | 工业Schweizerhalle、Pennwalt河污染、军方hazmat演练、火箭实验室石灰岩泄漏→**有效0** |

- **102张raw全部out-of-scope/非教学实验室**，不纳入605池、不计入缺失类型阴性；作失败尝试保留。
- Wikimedia Commons上这4类“教学实验室语境”图极少，普通/分类/实验室词都语义跑偏。
- **4类缺口仍在**（holdout仍只能覆盖热源+试剂）；不能整体验收。
- 下一步只能：①你/同学提供校内实验室自拍图/视频（内部研究用，最有效）；②其他授权来源/机构图库；不抓NC/ND/私图。
