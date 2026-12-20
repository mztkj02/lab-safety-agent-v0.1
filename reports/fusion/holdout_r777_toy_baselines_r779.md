# holdout r777 玩具基线下限 r779（非模型/非验收）

| 基线 | hits/25 | miss(conservative) | miss(auto-only) | auto-FP samples |
|---|---:|---:|---:|---:|
| all_abstain | 0/25 | 1.0 | None | 0 |
| all_reagent | 20/25 | 0.2 | 0.2 | 28 |
| all_no_risk | 0/25 | 1.0 | 1.0 | 0 |

- all_reagent：抓20/25（全是试剂），漏spill1/packaging2/heat3共5条→conservative miss 20%；auto-FP样本28（全部28个no）；per-type reagent tp20/fp33（28 no+5其他类阳性）recall1.0 precision0.3774；说明只看整体命中不够，必须分类型看。
- all_abstain：miss100%（abstain计入conservative primary）；all_no_risk：miss100%。
- 结论：评分器端到端可跑；任何模型必须显著优于这些底线且分类型报告；仍无任何真实模型盲测；NO-GO。
