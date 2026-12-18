# A/B common dev benchmark — directional development evidence only

> **证据边界**：这两组都是已经参与过迭代的 dev 集（n=19 / n=30），各跑一次，非盲测，没有逐类置信区间或显著性检验。下面的数字只能作为方向性开发证据，不能证明“A 统计显著更优”，更不能外推到真实世界或替代 blind_v1。Kimi Code 独立评审和 fusion-cross-a/b 双签已经指出这些口径风险。

## Common datasets

- Real EHS clear dev: 19 images (`reports/risk_parallel/real_ehs_clear_verified_labels.csv`)
- Normal dev: 30 images (`reports/risk_parallel/normal30_secondopinion_labels.csv`)
- Same `glm-4v-flash` model and Zhipu base URL. **Caveat:** A used `image_format=base64`, B used `data_uri` (uncontrolled confound). A run from d74605d with only report-file dirty changes; B from clean 30c1e9e; both before a08097a.

## Real EHS clear dev (19 images)

| Core | Valid analyzed | Misses | Sample-level miss rate | Macro P / R / F1 |
|---|---:|---:|---:|---|
| A = current stable core | 19/19 | 0 | 0.0% | 0.867 / 1.000 / 0.900 |
| B = teammate v0.13 core candidate | 18/19 (1 failed) | 15 | 15/18 = **83.3%** among valid; if failed counted as no-finding, 15–16/19 ≈ **84.2%** | 0.400 / 0.111 / 0.173 |

- B's Macro R 0.111 is a **per-class macro average**, not the sample-level miss rate. Do not mix the two.
- B's failure is an actual cost: 1/19 did not yield a valid analysis.

## Normal dev (30 images)

| Core | Valid analyzed | FPR | alert | warning | abstain |
|---|---:|---:|---:|---:|---:|
| A | 30/30 | 3/30 = **10.0%** | 4/30 = 13.3% | 3.3% | 8/30 = 26.7% |
| B | 27/30 (3 failed) | 1/27 = **3.7%** among valid | not reported / no alert field | n/a | 4/27 = 14.8% |

- B's lower observed FPR is **not** evidence that B has better overall false-positive behavior: 3/30 analyses failed, valid denominators differ, and B has no alert field comparable with A. Do not compare 10.0% vs 3.7% as apples-to-apples.

## Other caveats

- Both datasets are dev and have been iterated on; single run, no per-class confidence intervals or significance. Results are **directional only**.
- B's own 43-sample benchmark (reported Macro F1 0.891, FPR 0.080, miss 0.023) is a different dataset and cannot be put in the same table or directly compared.
- A/B reports' top-level `risk_forecast` was empty for A and non-empty for B (B branch writes it natively); neither had `config.risk_forecast`. Therefore this A/B did **not** exercise or validate our optional `RISK_FORECAST_ENABLED` switch at all.
- The optional forecast switch is default-off, skips simulated LLM and failures are caught; it is not acceptance-tested and must not be presented as validated. `rule_confirmed` is a broad display label that includes final confirmed findings, not a strictly rule-engine provenance audit.

## Decision (engineering, not statistical)

Keep A as default because on this shared dev set it had zero misses, zero analysis failures, and higher observed recall/macro-F1. Preserve B core as `backup/teammate-v0.13-core` / tag `candidate-v0.13` and `candidates/v0.13/` as a backup candidate. This decision is **not** a claim that A is proven superior or safe in production.

The first B run was simulated and discarded; second used wrong OpenAI base URL and was cancelled; the valid run used `SAFETY_LLM_BASE_URL=https://open.bigmodel.cn/api/paas/v4` and a real Zhipu key without printing it.
