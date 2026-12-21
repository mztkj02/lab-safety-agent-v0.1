# E2E replay: union + zoom (r834, r785 retro)

- 输入: `reports/fusion/resident_optimizer/risk_recall/zoom_r833/predictions_r785_union_plus_zoom_r833.csv`（union v3.1∪v3.2 + 3×3放大二次复核；yes10/partial34/no27）
- 路由: auto 10 / 人审 34 / 无候选 27
- **静默漏 2/31 = 6.45%** (labshield_082_head, epaextra_002)
- 候选触达 29/31 = 93.5%
- auto 样本精度 10/10 = 100%
- r785回溯，**非独立验收**；zoom=71×9=639次DS调用。