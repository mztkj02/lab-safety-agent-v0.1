# A4 独立视觉模型 dev probe（Command Code DeepSeek V4.1 Flash）

- 日期：2026-12-19T04:01:33+00:00；**严格非盲**：同一组8张dev（4来源标签正例+4用户确认正常）；同 B1f 提示词（2329字/sha 778738facd9ae5d6，与GLM shadow一致=True）；独立provider/model族（commandcode vs zhipu）。
- 预算：8逻辑/8 HTTP；parse 8/8，strict_json 8，截断 0，completion_max 4337，tokens {'prompt_tokens': 10934, 'completion_tokens': 27694, 'total_tokens': 38628}，中位 33962ms。

| sample | 组 | 参考 | HTTP | parse | finish | compl | ms | 独立候选 | 命中参考 | guard | human |
|---|---|---|---|---|---|---:|---:|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management | 200 | Y | stop | 3537 | 30132 | reagent_management,spill_or_obstruction | Y | ok/ok | False |
| ehs_028_nefu_20250929_p03_003 | positive | flammable_near_heat | 200 | Y | stop | 2435 | 25437 | reagent_management | N | ok/ok | False |
| ehs_014_nefu_20240914_p04_018 | positive | food_or_drink | 200 | Y | stop | 3390 | 33962 | reagent_management,food_or_drink,spill_or_obstruction | Y | ok/ok | False |
| ehs_044_bucea_2025_p06_022 | positive | spill_or_obstruction | 200 | Y | stop | 4337 | 46069 | spill_or_obstruction | Y | ok/ok | False |
| commons_006 | normal | normal | 200 | Y | stop | 3822 | 38396 | ppe_missing,reagent_management | N | ok/ok | False |
| commons_016 | normal | normal | 200 | Y | stop | 2823 | 29149 | reagent_management,spill_or_obstruction | N | ok/ok | False |
| commons_021 | normal | normal | 200 | Y | stop | 4330 | 42439 | reagent_management | N | ok/ok | False |
| commons_042 | normal | normal | 200 | Y | stop | 3020 | 29277 | reagent_management | N | ok/ok | False |

## 汇总

```json
{
  "logical_calls": 8,
  "http_attempts": 8,
  "http_by_status": {
    "200": 8
  },
  "http_ok": 8,
  "parse_ok": 8,
  "strict_json": 8,
  "truncated": 0,
  "completion_max": 4337,
  "tokens": {
    "prompt_tokens": 10934,
    "completion_tokens": 27694,
    "total_tokens": 38628
  },
  "elapsed_ms_median": 33962,
  "candidates_frames": 8,
  "normal_frames": 4,
  "normal_candidate_frames": 4,
  "positive_frames": 4,
  "positive_hit_reference": 3,
  "guard_status_counts": {
    "ok": 8
  },
  "needs_human": 0
}
```

## vs GLM B1f 独立分歧（同提示词/同帧；A4）

- 候选集合相同帧 3/8，变化帧 5/8；slot 分歧率 0.1382；totals {'total_slots': 456, 'agree': 122, 'differ': 63, 'only_a': 22, 'only_b': 249, 'missing': 0, 'unmatched_count': 271}

| sample | 组 | GLM B1f 候选 | 独立模型候选 | 集合相等 | differ/only_a/only_b/unmatched |
|---|---|---|---|---|---|
| ehs_003_nefu_20240914_p03_004 | positive | reagent_management | reagent_management,spill_or_obstruction | 否 | 17/6/29/35 |
| ehs_028_nefu_20250929_p03_003 | positive | reagent_management | reagent_management | 是 | 4/3/22/25 |
| ehs_014_nefu_20240914_p04_018 | positive | reagent_management | reagent_management,food_or_drink,spill_or_obstruction | 否 | 5/3/45/48 |
| ehs_044_bucea_2025_p06_022 | positive | — | spill_or_obstruction | 否 | 5/3/24/27 |
| commons_006 | normal | reagent_management | ppe_missing,reagent_management | 否 | 9/4/37/41 |
| commons_016 | normal | reagent_management | reagent_management,spill_or_obstruction | 否 | 10/1/37/38 |
| commons_021 | normal | reagent_management | reagent_management | 是 | 8/1/25/26 |
| commons_042 | normal | reagent_management | reagent_management | 是 | 5/1/30/31 |

## 边界
- 方向性shadow：仅8张非盲dev；非验收/非准确率；正例参考是来源标签待用户确认（非金标），normal是用户确认正常；不改变默认配置/不碰blind_v1；独立模型只产生候选，经guard/gateway仍human/reentry、永不直接confirmed。
- 独立provider/model族满足A4的异源条件（provider=commandcode vs zhipu，模型DeepSeek vs GLM，独立凭据）；但不是生产信任声明；需更大dev/最终blind独立评估。
- 原始响应/HTTP日志在 work 目录，Key未写入。


## 追加（Lead读后）：运行明细、A4分歧与gateway影子

- **两次运行，实际HTTP合计16次**：首轮8次全部 **HTTP403 error code1010**（Cloudflare拦默认 `Python-urllib` UA，0模型输出/0 tokens；首轮JSON/MD已存档 `a4_independent_vision_dev_probe_work/http403_first_attempt.*`）；保留同请求头/相同 Base URL/模型后，第二轮 **8/8 HTTP200、8/8 parse、8/8 strict_json、0截断**（`finish_reason=stop`）。
- 延迟/用量（第二轮8次）：**中位33,962ms**（约25.4–46.1s/图；比GLM B1f中位7.25s慢约4.7倍）；prompt 10,934 / completion 27,694 / **total 38,628 tokens**；completion最高4,337（需注意成本/超时；未发max_tokens）。
- **候选/参考（方向性）**：8帧全部出候选，共 **13个候选**。4张**用户确认正常**对照：**4/4 有候选**（与GLM B1f相同，都是FP候选；这不是参考冲突）。4张**来源标签正例**（待用户确认、非金标）：**命中参考类 3/4**（GLM B1f 1/4）——ehs003 reagent_management+spill、ehs014 reagent_management+food_or_drink+spill、ehs044 spill_or_obstruction、ehs028 只出reagent_management漏flammable_near_heat；但伴随额外候选。
- **A4 vs GLM B1f（同提示词/同帧，独立provider/model族：commandcode DeepSeek V4.1 Flash vs zhipu GLM-4V-Flash）**：候选集合相同 **3/8**、变化 **5/8**；slot对比 456 slots：agree122/differ63/only_a22/**only_b249**/unmatched271 → **slot分歧率13.82%**。独立模型inventory更丰富（only_b高）；A4真实分歧存在，但不能简化成“独立模型更准”。
- **候选网关影子回放**（`a4_independent_vision_dev_probe_gateway.json`；cfg enabled）：8/8 frames `candidates_processed`；13候选：**rule_reentry_required 7 / human_review 6**；**confirmed_findings_total=0，confirmed_emitted=false（不变式成立）**。6个人审原因主要为 `candidate_basis_missing:*`（独立模型虽出候选，但风险事实依据不足）；guard needs_human=0不代表网关会放行。
- **结论/价值**：A4独立视觉模型**部分改善dev正例来源命中（3/4 vs 1/4）但未解决正常FP（4/4）、候选偏多、延迟/成本显著更高**，不能当准确率/验收；可作为“分歧→人审/待核实”的第二意见信号继续小步验证；不建议切默认或扩量；正例来源标签仍需用户确认才能把“命中”变正式参考。
- 边界：n=8非盲dev、单次temp0、来源正例标签待用户确认；未碰blind_v1；未改主线/权重/默认策略。
