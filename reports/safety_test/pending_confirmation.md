# 安全集待确认清单

## 数量总览

- 通用队列：60 张，已标 44 张，剩余 14 张待标（已剔除 #6/#11）
- 容器队列：26 张，已标 1 张（R16 abstain），剩余 23 张待确认（已剔除 R18/R26）
- #9：已标 container_bulging，但标签冲突待仲裁
- 合计待处理：38 张

## 通用队列剩余 14 张

编号：#1、#2、#7、#8、#10、#12、#38、#39、#40、#41、#42、#43、#44、#46

Kimi 建议：
- #1 packaging_damage
- #11 flammable_near_heat（已因 strict 近重复剔除，不再询问）
- 其余 normal

特别待仲裁：
- #1/#8 为 dHash=10 近重复对，但 Kimi 标签冲突；#1 外观看包装闭合，需确认是否达到破损。

## 容器队列 23 张

两模型一致，建议批量确认：
- R01 reagent_management
- R07 reagent_management
- R24 ppe_missing
- R25 ppe_missing

重点人工裁决：
- R19：裸手 PPE 一致；旁边容器是否食物/饮料存在分歧

建议 normal 的 18 张（需用户批量确认或至少抽查 20%）：
- R02、R03、R04、R05、R06、R08、R09、R10、R11、R12、R13、R14、R15、R17、R20、R21、R22、R23

已剔除：
- R18 = 通用 #20，SHA256 同图，沿用 normal
- R26 = 通用 #59，SHA256 同图，沿用 normal

## 已记录但需复核

- #9：当前 container_bulging/risk，实为绷带卷，待仲裁。
- #29–31：用户称未戴护目镜，但图中头部不可见或非实验室，已改 abstain/conflict。
- #37：护目镜海报磨损，非真实破损，已改 abstain/conflict。
- R16：用户确认不可判定，已记录 abstain。
- 其他 abstain：#3、#35、#36、#60。

## 阈值口径

- 跨集 dHash≤10 剔除。
- 集内冲突 dHash≤12 待仲裁。
