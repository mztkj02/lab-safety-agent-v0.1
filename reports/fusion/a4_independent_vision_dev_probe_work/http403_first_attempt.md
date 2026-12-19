# A4 独立视觉模型 dev probe（Command Code DeepSeek V4.1 Flash）

- 日期：2026-12-19T03:59:39+00:00；**严格非盲**：同一组8张dev（4来源标签正例+4用户确认正常）；同 B1f 提示词（2329字/sha 778738facd9ae5d6，与GLM shadow一致=True）；独立provider/model族（commandcode vs zhipu）。
- 预算：8逻辑/8 HTTP；parse 0/8，strict_json 0，截断 0，completion_max None，tokens {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0}，中位 284ms。

| sample | 组 | 参考 | HTTP | parse | finish | compl | ms | 独立候选 | 命中参考 | guard | human |
|---|---|---|---|---|---|---:|---:|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management | 403 | N | None | None | 408 | — | N | parse_failed/HTTP 403: error code: 1010
 | True |
| ehs_028_nefu_20250929_p03_003 | positive | flammable_near_heat | 403 | N | None | None | 695 | — | N | parse_failed/HTTP 403: error code: 1010
 | True |
| ehs_014_nefu_20240914_p04_018 | positive | food_or_drink | 403 | N | None | None | 276 | — | N | parse_failed/HTTP 403: error code: 1010
 | True |
| ehs_044_bucea_2025_p06_022 | positive | spill_or_obstruction | 403 | N | None | None | 359 | — | N | parse_failed/HTTP 403: error code: 1010
 | True |
| commons_006 | normal | normal | 403 | N | None | None | 270 | — | Y | parse_failed/HTTP 403: error code: 1010
 | True |
| commons_016 | normal | normal | 403 | N | None | None | 279 | — | Y | parse_failed/HTTP 403: error code: 1010
 | True |
| commons_021 | normal | normal | 403 | N | None | None | 284 | — | Y | parse_failed/HTTP 403: error code: 1010
 | True |
| commons_042 | normal | normal | 403 | N | None | None | 279 | — | Y | parse_failed/HTTP 403: error code: 1010
 | True |

## 汇总

```json
{
  "logical_calls": 8,
  "http_attempts": 8,
  "http_by_status": {
    "403": 8
  },
  "http_ok": 0,
  "parse_ok": 0,
  "strict_json": 0,
  "truncated": 0,
  "completion_max": null,
  "tokens": {
    "prompt_tokens": 0,
    "completion_tokens": 0,
    "total_tokens": 0
  },
  "elapsed_ms_median": 284,
  "candidates_frames": 0,
  "normal_frames": 4,
  "normal_candidate_frames": 0,
  "positive_frames": 4,
  "positive_hit_reference": 0,
  "guard_status_counts": {
    "parse_failed": 8
  },
  "needs_human": 8
}
```

## vs GLM B1f 独立分歧（同提示词/同帧；A4）

- 候选集合相同帧 1/8，变化帧 7/8；slot 分歧率 0.0；totals {'total_slots': 207, 'agree': 0, 'differ': 0, 'only_a': 207, 'only_b': 0, 'missing': 0, 'unmatched_count': 207}

| sample | 组 | GLM B1f 候选 | 独立模型候选 | 集合相等 | differ/only_a/only_b/unmatched |
|---|---|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management | — | 否 | 0/43/0/43 |
| ehs_028_nefu_20250929_p03_003 | positive | reagent_management | — | 否 | 0/19/0/19 |
| ehs_014_nefu_20240914_p04_018 | positive | reagent_management | — | 否 | 0/19/0/19 |
| ehs_044_bucea_2025_p06_022 | positive | — | — | 是 | 0/22/0/22 |
| commons_006 | normal | reagent_management | — | 否 | 0/27/0/27 |
| commons_016 | normal | reagent_management | — | 否 | 0/20/0/20 |
| commons_021 | normal | reagent_management | — | 否 | 0/31/0/31 |
| commons_042 | normal | reagent_management | — | 否 | 0/26/0/26 |

## 边界
- 方向性shadow：仅8张非盲dev；非验收/非准确率；正例参考是来源标签待用户确认（非金标），normal是用户确认正常；不改变默认配置/不碰blind_v1；独立模型只产生候选，经guard/gateway仍human/reentry、永不直接confirmed。
- 独立provider/model族满足A4的异源条件（provider=commandcode vs zhipu，模型DeepSeek vs GLM，独立凭据）；但不是生产信任声明；需更大dev/最终blind独立评估。
- 原始响应/HTTP日志在 work 目录，Key未写入。
