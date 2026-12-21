# fresh60: Kimi risk v3.1 vs DS union 一致性（r854）

- Kimi v3.1（60/60）: yes3 / partial12 / no45 → 阳性 **15/60**
- DS union (v3.1∪v3.2 + zoom gated): 阳性 **29/60**
- 重合 14；Kimi-only 1（fresh_060）；**DS-only 15**；正负一致 44/60；类型集完全一致 43/60
- 无gold → 不能判谁对。Kimi 明显更保守（15 vs 29）：可能漏更多，也可能更少FP。
- 可操作：DS-only 的15张可当"人审/第二意见"优先项；等有GT再算。
