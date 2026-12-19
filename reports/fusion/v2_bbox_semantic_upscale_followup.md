# V2框AI预审：10个unclear的2.5×上采样重审（非人工/非验收）

- 仅对unclear10框做2.5×Lanczos上采样后同prompt再问CommandCode V4.1 Flash；AI预审不是人工validity/gold/acceptance；post-hoc。

- 原24框 true12/false2/unclear10；上采样重审ok 10/10，新结果：{'unclear': 8, 'false': 1, 'true': 1}；合并后 true13/false3/unclear8；清晰可判valid率 0.8125；全体24框valid率 0.5417。

| sample | # | box | 类/conf | 新verdict | 类型 | 可见 |
|---:|---|---|---|---|---|---|
| 3 | #39 | 3 | cup/0.5615 | unclear | 模糊物体 | 黄框内为棕灰色模糊竖状物，轮廓不清 |
| 5 | #34 | 2 | storage bottle/0.3533 | unclear | 模糊竖直物体 | 黄框内为细长竖直暗色物体，图像极模糊无法辨认 |
| 7 | #35 | 7 | bottle/0.3569 | unclear | 模糊竖直物体 | 黄框内为模糊深色竖长块，底部偏亮，无法辨认瓶口或标签 |
| 9 | #41 | 2 | cup/0.4336 | false | 粉色塑料袋/包装袋 | 黄框内为粉色不规则软质物，似塑料袋，无瓶口刻度 |
| 12 | #25 | 4 | storage bottle/0.5575 | unclear | 白色瓶/盒状物 | 黄框内白色物体带模糊文字，分辨率低难辨 |
| 16 | #33 | 15 | storage bottle/0.3012 | unclear | 白色瓶状物 | 黄框内为白色半透明物体，轮廓似瓶但极模糊 |
| 17 | #35 | 12 | bottle/0.2897 | unclear | 模糊的细长浅色物体 | 黄框内为细长浅色物体，图像极模糊，无法辨认瓶口或标签 |
| 18 | #16 | 8 | bottle/0.8232 | true | 深色试剂瓶/塑料瓶 | 黄框内见蓝盖深色瓶身及绿白标签 |
| 22 | #26 | 1 | cup/0.7353 | unclear | 白色瓶状容器 | 黄框内为白色矩形物体，顶部似有盖，图像极模糊 |
| 24 | #23 | 13 | bottle/0.5288 | unclear | 疑似瓶状物 | 黄框内为竖直深色矩形，中部有浅色横带，分辨率极低 |

- 结论：看上采样是否把unclear转成可判、最终valid率是否≥80%全eligible；无论结果，AI预审≠人审，仍必须用户bbox确认。
