# blind_v2 2条全不一致人工裁决（H1/H2；r765）

- H1=`bv2_0091`；H2=`bv2_0142`；按r761流程三模型不一致→人工复核。
- 图：`blind_v2_human_review_2_r765.png`（大图+Kimi事实+三模型分歧+回复模板）。
- H1：Qwen no/[]；DeepSeek yes/[reagent]；GLM partial/[reagent]。
- H2：Qwen partial/[heat,reagent]；DeepSeek partial/[heat]；GLM yes/[reagent]。

## facts

### H1 bv2_0091
- facts：Kimi visual evidence: 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。
- 三模型 reason：
  - qwen: no [] — 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口、旁有同类实验瓶罐和管线，属在用实验器皿，按普通玻璃器皿/实验进行排除。
  - deepseek: yes ['reagent_management'] — 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。
  - glm: partial ['reagent_management'] — 近景两个盛黄色/棕色液体的玻璃实验容器以白色材料封口，正面均未见标签，旁有同类实验瓶罐和管线。
### H2 bv2_0142
- facts：First look: 三只大型金属桶紧邻绿色工业发动机/发电机组及排气管，空间关系明确；但桶身无可见易燃标识，机组是否运行或刚停机不可从静帧确认。 | Focused second look: 三只大型金属桶占据近景，完整桶身清晰可见且均无内容物标签/危险标识；它们紧邻发电机组，但静帧无法确认机组运行、刚停机15秒余热或桶内物是否易燃。
- 三模型 reason：
  - qwen: partial ['flammable_near_heat', 'reagent_management'] — 三只大型金属桶紧邻发电机组及排气管，但静帧无法确认机组运行/刚停机15秒余热、也无法确认桶内物易燃，flammable_near_heat两要件未定；桶身近景清晰可见均无内容物标签/危险标识，但桶是否为在用盛装容器不确定，reagent_management亦留人审。
  - deepseek: partial ['flammable_near_heat'] — 三只大型金属桶紧邻绿色工业发动机/发电机组及排气管，空间关系明确；但桶身无可见易燃标识，静帧无法确认机组运行或刚停机15秒余热，也无法确认桶内物易燃。
  - glm: yes ['reagent_management'] — 三只大型金属桶占据近景，完整桶身清晰可见且均无内容物标签/危险标识。

## 回复
`H1：…；H2：…`（yes/partial/no + 类型）

- 人工裁决前 gold_label=False；裁后另起新版本记录，不覆盖r761快照。
