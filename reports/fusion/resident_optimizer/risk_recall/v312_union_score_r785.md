# 风险 v3.1 ∪ v3.2 双prompt并集（r824，r785回溯调试）

- 保守漏报 3/31 = 0.0968（v3.1 12.9%→ **9.68%**）
- 阴性自动FP 13/40（v3.1 9/40 → 13/40）
- gap违规 0；阳性abstain 0
- 方法：两套prompt(v3.1/v3.2)各盲评71张，类型取并集；非独立验收，r785参与过设计。

## 交付文件（r830）
- `v312_union_predictions_r785_statusfilled.csv`：并集类型 + 回填原status（yes10/partial32/no29）→ 路由可复现 e2e_union 的 auto10/human32/none29（见 `flow_integration/e2e_union_statusfilled_verify_r830.json`）。
- 原 `v312_union_predictions_r785.csv` 全partial，仅供类型并集评分；跑 E2E 请用 statusfilled。
