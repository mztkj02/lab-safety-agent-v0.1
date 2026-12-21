# fp-gate r840 · zoom-gated CSV 的 prediction_status 契约崩了：接 r788 后 auto 从 10 变 0

2026-12-21 08:26 · 只写 `reports/fusion/resident_optimizer/fp_gate/`，未改 risk_recall/主线、未 commit、未碰活服务。**整体仍 NO-GO。**

## 1. 发现（本轮那 1 件）
risk_recall 的 r834 `zoom_gate_r834_score.py` 写输出 CSV 时 `status = "partial" if ft else "no"`，**丢掉了 statusfilled union 的 10 个 `yes`**；r839 replicate CSV 同样全是 partial/no。用 r788 replay 直接喂这两份 CSV：
| CSV | status 分布 | r788 routes (auto / human / none) | auto TP/FP | human 阳/阴 | hits/miss | 静默阳性 |
|---|---|---:|---:|---:|---:|---:|
| union statusfilled（基线） | yes10/part32/no29 | 10 / 32 / 29 | 10 / 0 | 19 / 13 | 28 / 3 (9.68%) | 2 |
| r834 gated 原样交付 | 0/42/29 | **0 / 42 / 29** | 0 / 0 | 29 / 13 | 29 / 2 (6.45%) | 2 |
| r839 gated 原样交付 | 0/42/29 | **0 / 42 / 29** | 0 / 0 | 29 / 13 | 29 / 2 (6.45%) | 2 |
| r839 status 回填版（本轮新 CSV） | yes10/part32/no29 | **10 / 32 / 29** | **10 / 0** | 19 / 13 | **29 / 2 (6.45%)** | 2 |
| r834 status 回填版 | yes10/part32/no29 | 10 / 32 / 29 | 10 / 0 | 19 / 13 | 29 / 2 | 2 |
| r833 any-tile（对照，当时保住了 status） | yes10/part34/no27 | 10 / 34 / 27 | 10 / 0 | 19 / 13 | 29 / 2 | 2 |

- **原样交付的 gated zoom 在 r788 里没有任何 auto 候选**（10 个原 auto 全部 partial→人审），人审从 32 涨到 42（多背 10 个阳性）；虽然 ds_score 口径的「保守漏报 2/31=6.45%、阴性自动FP 13/40」仍是原数（ds_score 只看 auto_decision_allowed，不看 status，所以分数掩盖了这个问题），**自动路径被整层关掉**，r788 auto 精度/人审分流全部失效。
- r833 any-tile 的 `zoom_recheck_r833_score.py` 写的是 `status = base[sid]["prediction_status"] if bt else "partial"`，保住了 yes；r834 的门脚本换了写法，属于输出契约回退（不是预注册里说的「保守降级」——两个报告都没提会把全部 yes 变 partial）。
- **status 回填版**（本轮产出，不改 risk_recall 原文件）：base union 类型非空的行沿用 statusfilled 的 status；只有 zoom 独有类型的行 → partial；空 → no。r839 回填版 10 个 yes 与 union auto 10 个 sample_id **完全相同**（auto TP 10、FP 0）；新增唯一 zoom 类型在 `labshield_164_head`（base 本来 partial）→ 仍在人审。回填版 hits 29/miss 2，候选触达 29/31，audit ok=true。r831 规则门对 union 的 10 个 auto 本来零 demote → 对回填版同样零改动。

## 2. 给 risk_recall / flow-integration 的建议（不在本轮改他们的文件）
1. r834/r839 输出的 `prediction_status` 应保持 `base[sid]["prediction_status"]`（同 r833）——或至少生成一份 status-preserving 变体再交给 r788；否则「union+zoom gated」这个 best retro candidate 无法进 E2E 自动/人审分流。
2. 后续任何二次复核层（zoom/其他）写回主 CSV 必须带「原 status 保留」测试：r788 replay 的 auto_candidate 集合应 ⊆/== 上游的 auto 集合（除非显式 demote 规则），不能被层本身悄悄清零。
3. r785 回溯、非独立验收；NO-GO 未变。

产物（均在 fp_gate/）：`zoom_status_contract_r840.py`、`zoom_status_contract_r840.json`、`zoom_r839_status_restored_r840.csv`、`zoom_r834_status_restored_r840.csv`、`_zoom_contract_r840.log`。
