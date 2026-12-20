# A4 normal30 在r773 PPE豁免口径下重算（post-hoc relabel）

- r773口径：PPE缺失默认豁免（除非用户勾选高危）；A4候选输出未重跑，仅按新口径重算参考+候选类型。
- 有效28帧：**参考risk 3**（commons_006/044/046；**commons_035 PPE-only→豁免normal**）/ normal25。
- A4候选仍 **22帧**（候选主要是 reagent_management，非PPE-only；PPE豁免0条使候选清空）。
- 混淆：**TP3 / FP13 / 人审6 / TN6 / FN0**。
- 候选精度：**3/22=13.64%**（含人审）；**3/16=18.75%**（剔人审）；Recall 3/3=100%。
- 对比r761：TP4→3、FP12→13、P 18.18%→13.64%（剔人审25%→18.75%）；**A4 FP未解、反而略降**。
- 结论：新PPE口径不能解决A4误报；A4候选主要来自reagent_management误判，需从候选生成/规则/置信门治理。normal30为dev/post-hoc，非独立test/验收。
