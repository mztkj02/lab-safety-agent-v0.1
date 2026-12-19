# Clean prompt v2 · 4张用户确认正常图 FP-only pilot（独立视觉模型）

- 日期：2026-12-19T04:49:39+00:00；**仅4张用户确认正常dev**（commons006/016/021/042）；模型 Command Code `deepseek/deepseek-v4.1-flash`；prompt clean v2 3312字/sha 62fe5d87b0d046b9（B1f+B1h约束去泄漏注释+自洽示例；leaked_comment_present=False）；**FP-only预注册pilot，非准确率/FPR验收，未测正例**。
- 预注册：B1f独立模型基线正常候选4/4；若clean v2正常候选≤1/4且parse 4/4 → 才请你确认正例标签后做正例测试；否则停止不扩。

| sample | HTTP | parse | finish | compl | ms | 候选 | cls(候选/checked/unable?) | guard | human |
|---|---|---|---|---:|---:|---|---|---|---|
| commons_006 | 200 | Y | stop | 5357 | 54916 | ppe_missing,reagent_management | ppe:candidate_objects/reagent:candidate_objects/flammable:checked_not_found/food:checked_not_found/spill:checked_not_found/packaging:checked_not_found/container:checked_not_found | ok/False | False |
| commons_016 | 200 | Y | stop | 3557 | 37012 | ppe_missing,reagent_management | ppe:candidate_objects/reagent:candidate_objects/flammable:checked_not_found/food:checked_not_found/spill:checked_not_found/packaging:checked_not_found/container:checked_not_found | ok/False | False |
| commons_021 | 200 | Y | stop | 3778 | 39207 | — | ppe:unable_to_check/reagent:unable_to_check/flammable:checked_not_found/food:checked_not_found/spill:checked_not_found/packaging:checked_not_found/container:checked_not_found | ok/False | False |
| commons_042 | 200 | Y | stop | 6653 | 56426 | — | ppe:unable_to_check/reagent:unable_to_check/flammable:checked_not_found/food:checked_not_found/spill:checked_not_found/packaging:checked_not_found/container:checked_not_found | ok/False | False |

## 汇总

```json
{
  "logical_calls": 4,
  "http_attempts": 4,
  "http_ok": 4,
  "parse_ok": 4,
  "strict_json": 4,
  "truncated": 0,
  "completion_max": 6653,
  "tokens": {
    "prompt_tokens": 7207,
    "completion_tokens": 19345,
    "total_tokens": 26552
  },
  "elapsed_ms_median": 54916,
  "normal_frames": 4,
  "candidate_frames": 2,
  "candidate_rate": 0.5,
  "guard_status_counts": {
    "ok": 4
  },
  "guard_needs_human": 0,
  "go_no_go": "stop_no_expansion"
}
```

## 判断/边界
- **stop_no_expansion**；本次只有用户确认正常图，没有正例/真阳性测试；即使正常候选降了也不能排除“全都 checked_not_found 的静默漏报”，所以必须先由用户确认4张正例来源标签再做正例验证；若正常候选仍4/4则停止不扩。
- 不碰blind_v1；不接默认/规则/权重；不宣称整体FPR/召回；raw responses在work目录，Key未写入。


## 结论（Lead读后）：预注册停止，不扩正例

- **4/4 HTTP200、4/4 parse、4/4 strict_json、0截断**；completion最高 **6653**（B1f独立最高4337），总tokens **26,552**（prompt7,207/completion19,345；约6,638/图），中位 **54.9s/图**（B1f 34s/图）——clean v2更长约束下模型思考/输出更久。
- **正常候选帧：4/4 → 2/4**（commons006、commons016仍有候选；commons021/commons042无候选）；候选总数B1f独立6个→v2 4个（006: ppe_missing+reagent_management；016: ppe_missing+reagent_management；021/042无）。
- 021/042的无候选并非全 checked_not_found：`ppe_missing`/`reagent_management` 均为 **unable_to_check**，其余类 checked_not_found——比B1h强制的“全checked_not_found”更诚实；但006/016仍出现2类候选（用户确认正常→仍是FP候选）。
- **按预注册 `go_no_go=stop_no_expansion`**：正常候选仍>1/4 → 不请求正例复测、不扩样、不宣称FPR改善/准确率；B1f/clean v2对比仅4张用户确认正常图的方向性观测，不能排除006/016候选是语义误报或021/042 unable导致的保守弃权；**clean v2不替换B1f、不进默认**。
- 边界：只4张正常；未测正例/未确认正例来源标签；不碰blind_v1；无默认/规则/权重变更；4次调用（HTTP4），raw在work目录。
