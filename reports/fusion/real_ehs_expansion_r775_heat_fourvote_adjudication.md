# r775 heat8 四票裁决（Lead + DS-CC + DS-acct + Kimi Code）

- 票型：Lead yes1/partial7；DS-CC yes0/partial3/no5；DS-acct yes0/partial3/no5；**Kimi Code yes5/partial3/no0**（其中013/016/029 yes但risk_types=[]，语义偏“有实验活动”，按风险类型看只有3/8有core7风险）。
- **Kimi与DS类型判断完全不一致**：004→Kimi **reagent_management**（明火旁无标签塑料试剂/洗瓶）；015 partial **reagent_management**（无标签棕色瓶插漏斗）；034 **flammable_near_heat**（明火直接放木纹可燃板，≤50cm）vs DS两票no/out_of_scope；Lead首筛与DS亦在015/007/016/017/029/034分歧。
- 结论：**8/8全部无共识→人审/第四方；gold=0；holdout r774不变**。灰区高度依赖模型家族：无标签瓶是否算试剂风险、木纹板是否算独立可燃物、加热是否可视确认，各家族判法不同。
- 限制：四票非原3模型；Kimi第三家族独立；非验收。需你/人工裁8条（或指定更强视觉复核）。
