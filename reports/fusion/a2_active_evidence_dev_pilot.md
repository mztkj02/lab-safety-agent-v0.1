# A2 主动取证真实小试验（2个非盲dev crop，Command Code DeepSeek V4.1 Flash）

- 日期：2026-12-19T04:40:32+00:00；**非盲dev**，2个A4独立guard的候选对象裁图；真实relay模型只看裁图→约定JSON；A2硬预算1请求/1调用每case；`evaluator=None`（只观察facts，不改finding）；**不是准确率/验收、不碰blind_v1**。

## commons_016 / reagent_management / o2

- bbox_px=[330, 75, 490, 131] crop=160x56；A4原claim label=illegible evidence=架上多只试剂瓶标签字迹模糊；HTTP/llm_error=None finish=stop usage={'prompt_tokens': 420, 'completion_tokens': 344, 'total_tokens': 764, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 270}} llm_ms=6483

- run.mode=executed changed=False plan_requests=1 plan_skipped=0 results=[{"request_id": "ae:0:RR-REAGENT-LABEL-001", "finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "status": "adopted", "reason_code": "evidence_boundary", "attempts": 1, "calls": 1, "tokens": 914, "failures": [], "facts_patch": {"finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "request_id": "ae:0:RR-REAGENT-LABEL-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中可见多层置物架、若干玻璃瓶/容器及前景机械臂；瓶身标签因分辨率低、距离远而无法辨认，未见可读的名称、浓度或GHS危险标识。", "confidence": 0.85}}, "reentry": "none"}]

- facts_patch={"ae:0:RR-REAGENT-LABEL-001": {"finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "request_id": "ae:0:RR-REAGENT-LABEL-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中可见多层置物架、若干玻璃瓶/容器及前景机械臂；瓶身标签因分辨率低、距离远而无法辨认，未见可读的名称、浓度或GHS危险标识。", "confidence": 0.85}}}

## ehs_044_bucea_2025_p06_022 / spill_or_obstruction / o1

- bbox_px=[0, 269, 78, 399] crop=78x130；A4原claim label=illegible evidence=纸箱印刷字迹模糊；HTTP/llm_error=None finish=stop usage={'prompt_tokens': 446, 'completion_tokens': 386, 'total_tokens': 832, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 311}} llm_ms=5405

- run.mode=executed changed=False plan_requests=1 plan_skipped=0 results=[{"request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "status": "adopted", "reason_code": "evidence_boundary", "attempts": 1, "calls": 1, "tokens": 985, "failures": [], "facts_patch": {"finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "source": "active_evidence", "facts": {"liquid_or_spill_visible": false, "obstruction_visible": true, "blocks_path": "unknown", "visible_evidence": "裁剪图中可见堆叠的纸箱，未见液体或洒漏痕迹；因视野受限无法判断是否阻塞通道。", "confidence": 0.85}}, "reentry": "none"}]

- facts_patch={"ae:0:RR-SPILL-OBSTRUCT-001": {"finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "source": "active_evidence", "facts": {"liquid_or_spill_visible": false, "obstruction_visible": true, "blocks_path": "unknown", "visible_evidence": "裁剪图中可见堆叠的纸箱，未见液体或洒漏痕迹；因视野受限无法判断是否阻塞通道。", "confidence": 0.85}}}

## 汇总

```json
{
  "cases": 2,
  "executed_cases": 2,
  "with_facts_patch": 2,
  "errors": [],
  "total_tokens": 1596,
  "elapsed_ms": [
    6490,
    5405
  ]
}
```

## 边界/未做
- 只验A2真实crop→relay→facts链路与预算；未接 evaluator/规则回灌（不宣称finding改变/收益）；无GT；样本2个；不改默认/权重/规则；不碰blind。
- LLM prompt要求只输出可读可见事实，不允许直接结论/confirmed；返回的facts由active_evidence解析器校验，非字符串/非法→failure。


## 追加（round708）：v2修正 schema + usage 回传后重跑同2 case

- v1旧结果已归档 `a2_active_evidence_dev_pilot_work/v1_initial_schema_raw_callback.*`；v2修：
  1. 按风险类型专用 facts schema：reagent问 label_status/label_text；spill问 `liquid_or_spill_visible/obstruction_visible/blocks_path`，不再给spill套label字段。
  2. llm callback解析relay JSON后返回**mapping（含facts/observed + usage）**给active_evidence，让 `_parse_result`用真实usage token计预算。
- v2实跑（同2图/crop/模型，非盲dev，facts-only evaluator=None）：**2/2 executed、with_facts_patch=2、audit=adopt、无错误、changed=False**；总tokens **1596**；llm耗时6.48s/5.40s。
  - `commons_016` reagent crop：`label_status=illegible, label_text="", confidence0.85`；“多层置物架+若干玻璃瓶+前景机械臂；分辨率低/距离远，标签名称浓度GHS无法辨认”。→仍支持标签不可读，**不解决用户确认正常FP**。
  - `ehs_044` spill crop：**专用facts** `liquid_or_spill_visible=false, obstruction_visible=true, blocks_path="unknown", confidence0.85`；“堆叠纸箱，未见液体洒漏；视野受限无法判断阻塞通道”。→A2能输出比v1更贴合risk_type的可见事实，并诚实保留unknown边界。
- **预算tokens回传修复**：v2 `active_evidence.budget.tokens` = 914 / 985（v1 194/199）；API真实usage total=764/832；budget仍偏高约150（因为`_estimate_tokens(req)`对prompt的估算 + response usage里已含prompt造成轻微重复计），但已是**保守上界**、不再数量级低估。可后续统一用API usage扣预算（需小改active_evidence/返回usage拆分）。
- 仍：n=2非盲dev、无GT/无evaluator/无规则回灌/无finding改变；不宣称A2收益；不接默认/不碰blind。下一步若要验证A2对FP/漏报的实际作用，需先接入evaluator/可信facts规则重算并对少量已确认样本做预注册评测；目前只证明链路+fact schema可用。
