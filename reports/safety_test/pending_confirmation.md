# 安全集待确认清单

## 通用队列剩余 15 张（已剔除 #6/#11）

- #1、#2、#7、#8、#10、#12
- #37、#38、#39、#40、#41、#42、#43、#44、#46

Kimi 建议：
- #1 packaging_damage
- #11 flammable_near_heat（已因 strict 近重复剔除，不再询问）
- 其余 normal

特别待仲裁：
- #1/#8 为 dHash=10 近重复对，但 Kimi 标签冲突；#1 外观看包装闭合，需确认是否达到破损。

## 容器队列 24 张（已剔除 R18/R26）

两模型一致，建议批量确认：
- R01 reagent_management
- R07 reagent_management
- R24 ppe_missing
- R25 ppe_missing

重点人工裁决：
- R16：Kimi 判溢出，DeepSeek 否认
- R19：裸手 PPE 一致；旁边容器是否食物/饮料存在分歧

其余容器候选建议 normal，但需抽查。

## 其他

- #9 绷带卷/鼓胀罐头标签冲突，待仲裁。
- 容器队列与通用队列已做 SHA256/dHash 去重，R18/R26 不再重复计入。
