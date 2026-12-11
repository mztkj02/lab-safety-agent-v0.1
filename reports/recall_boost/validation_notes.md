# Recall boost 验证说明

## 代码与测试

- 仅修改 `src/agents.py`、`src/risk_rules.py`、`tests/test_risk_rules.py`、`tests/test_risk_rules_integration.py`。
- 全量 pytest：`346 passed in 6.69s`。
- `py_compile`：通过。
- `git diff --check`：通过。

## 真实 API 定向结果

- 后端：`glm-4v-flash`，`mode=api`，10 张全部生成报告，0 张分析失败。
- 目标风险确认：`4/10`；food `2/3`，flammable `0/3`，spill `2/4`。
- 平均模型调用约 2 次，工具调用 0 次。
- 逐样本事实、结论、耗时见 `summary.md`；机器可读结果见 `summary.json`。

相对 release2 同口径：food 0/3 → 2/3，spill 1/4 → 2/4，flammable 0/2 → 0/3（本次 3 张均未确认，且无分析失败）。

## 仍在的漏报原因

1. `synth_food_or_drink_05`：VLM 未输出手中饮料杯，只输出 PPE/试剂事实；规则不能凭自由文本补食品。
2. `synth_flammable_near_heat_02/03`：VLM 未同时输出可关联的热源、候选易燃/可燃物与空间关系；规则保持无候选/uncertain。
3. `synth_flammable_near_heat_04`：VLM 把火焰与乙醇合并成试剂条目，未输出独立热源；无法可靠关联。
4. `synth_spill_or_obstruction_02/05`：VLM 未输出 `obstructions` 或 `obstructs/blocks_path` 事实；不能由“纸箱/推车在场”直接推断通道阻塞。

## 复测建议

值得复测全量：改动未增加模型调用，且定向 food/spill 已有净增；但 flammable 尚未改善，不能承诺全量漏报率降到某个值。按定向增益保守估计，若全量保持同样趋势，漏报样本率可能从 24.3% 降到约 19%–21%；必须由主 agent 跑完整 43 张确认，同时重点复核 normal 误报是否上升。
