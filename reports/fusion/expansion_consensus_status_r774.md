# 扩展池共识最终账本 r774（用户r773裁定+PPE豁免后）

- 用户r773：Q1–Q6 **全部no**；PPE新policy：**默认豁免，只有用户填`experiment_risk_level=high`才计PPE缺失**（不凭图像判高危）；active沿用旧值；外部采集继续。
- 原阳性74全部完成标注：**gold74（human0/pending0）**；gold状态 **{'no': 44, 'partial': 26, 'yes': 4}**；**in-scope 53：{'yes': 4, 'partial': 20, 'no': 29}**；out-of-scope仍21。
- PPE豁免：**24行**被剥离（in-scope 20）；PPE-only→no；混合保留其他类。
- in-scope金标类型（豁免后）：**{'flammable_near_heat': 3, 'reagent_management': 22}**。
- **holdout r774=47张**（42 AI共识+5用户裁决）；状态Counter({'no': 25, 'partial': 18, 'yes': 4})；类型Counter({'reagent_management': 20, 'flammable_near_heat': 3})；仍未盲测/非人工双标/来源授权pending/非验收。
- 覆盖缺口更明确：PPE豁免后仅 **试剂/热源** 还有阳性；食品/泄漏阻挡/包装破损/容器胀气仍0→外部采集定向补。
