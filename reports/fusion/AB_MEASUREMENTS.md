# A/B common dev benchmark (2026-12-18)

Common datasets (absolute-path copies, same images and same `glm-4v-flash` API):

- Real EHS clear dev: 19 images (`reports/risk_parallel/real_ehs_clear_verified_labels.csv`)
- Normal dev: 30 images (`reports/risk_parallel/normal30_secondopinion_labels.csv`)

| Core | Real EHS clear | Normal dev |
|---|---|---|
| A = current 1211noon-opt stable | analyzed 19/19, missed 0, Macro P 0.867, R 1.000, F1 0.900 | 30/30 analyzed, FPR 10.0%, alert 13.3% |
| B = teammate v0.13 core candidate | analyzed 18/19 (1 failed), missed 15/18 = 83.3%, Macro P 0.400, R 0.111, F1 0.173 | 27/30 analyzed (3 failed), FPR 3.7% |

Decision: keep A as default. Preserve B core as `backup/teammate-v0.13-core` / tag `candidate-v0.13` and `candidates/v0.13/`.

Notes: B is tuned for teammate's 43-sample web/synthetic benchmark (reported Macro F1 0.891); on our real EHS dev set its recall collapses. A remains the better real-world core. The first B run was simulated and discarded; second used wrong OpenAI base URL and was cancelled; the valid run used `SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4` and a real Zhipu key without printing it.
