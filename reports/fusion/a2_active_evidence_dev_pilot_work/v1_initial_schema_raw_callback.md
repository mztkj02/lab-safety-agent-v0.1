# A2 主动取证真实小试验（2个非盲dev crop，Command Code DeepSeek V4.1 Flash）

- 日期：2026-12-19T04:36:53+00:00；**非盲dev**，2个A4独立guard的候选对象裁图；真实relay模型只看裁图→约定JSON；A2硬预算1请求/1调用每case；`evaluator=None`（只观察facts，不改finding）；**不是准确率/验收、不碰blind_v1**。

## commons_016 / reagent_management / o2

- bbox_px=[330, 75, 490, 131] crop=160x56；A4原claim label=illegible evidence=架上多只试剂瓶标签字迹模糊；HTTP/llm_error=None finish=stop usage={'prompt_tokens': 391, 'completion_tokens': 391, 'total_tokens': 782, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 323}} llm_ms=4809

- run.mode=executed changed=False plan_requests=1 plan_skipped=0 results=[{"request_id": "ae:0:RR-REAGENT-LABEL-001", "finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "status": "adopted", "reason_code": "evidence_boundary", "attempts": 1, "calls": 1, "tokens": 194, "failures": [], "facts_patch": {"finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "request_id": "ae:0:RR-REAGENT-LABEL-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中可见架子上有多个玻璃瓶/容器，前景有机械臂或设备遮挡；瓶身标签文字、名称、浓度及GHS危险标识均无法辨认。", "confidence": 0.9}}, "reentry": "none"}]

- facts_patch={"ae:0:RR-REAGENT-LABEL-001": {"finding_ref": {"rule_id": "RR-REAGENT-LABEL-001", "risk_type": "reagent_management", "index": 0}, "request_id": "ae:0:RR-REAGENT-LABEL-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中可见架子上有多个玻璃瓶/容器，前景有机械臂或设备遮挡；瓶身标签文字、名称、浓度及GHS危险标识均无法辨认。", "confidence": 0.9}}}

## ehs_044_bucea_2025_p06_022 / spill_or_obstruction / o1

- bbox_px=[0, 269, 78, 399] crop=78x130；A4原claim label=illegible evidence=纸箱印刷字迹模糊；HTTP/llm_error=None finish=stop usage={'prompt_tokens': 410, 'completion_tokens': 555, 'total_tokens': 965, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 481}} llm_ms=10228

- run.mode=executed changed=False plan_requests=1 plan_skipped=0 results=[{"request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "status": "adopted", "reason_code": "evidence_boundary", "attempts": 1, "calls": 1, "tokens": 199, "failures": [], "facts_patch": {"finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中为堆叠的纸箱/纸板箱，箱体上有白色标签但文字不可辨；未见液体边界或正在泄漏；是否为障碍物及是否阻塞通道无法从裁剪图判断。", "confidence": 0.78}}, "reentry": "none"}]

- facts_patch={"ae:0:RR-SPILL-OBSTRUCT-001": {"finding_ref": {"rule_id": "RR-SPILL-OBSTRUCT-001", "risk_type": "spill_or_obstruction", "index": 0}, "request_id": "ae:0:RR-SPILL-OBSTRUCT-001", "source": "active_evidence", "facts": {"label_status": "illegible", "label_text": "", "visible_evidence": "裁剪图中为堆叠的纸箱/纸板箱，箱体上有白色标签但文字不可辨；未见液体边界或正在泄漏；是否为障碍物及是否阻塞通道无法从裁剪图判断。", "confidence": 0.78}}}

## 汇总

```json
{
  "cases": 2,
  "executed_cases": 2,
  "with_facts_patch": 2,
  "errors": [],
  "total_tokens": 1747,
  "elapsed_ms": [
    4818,
    10230
  ]
}
```

## 边界/未做
- 只验A2真实crop→relay→facts链路与预算；未接 evaluator/规则回灌（不宣称finding改变/收益）；无GT；样本2个；不改默认/权重/规则；不碰blind。
- LLM prompt要求只输出可读可见事实，不允许直接结论/confirmed；返回的facts由active_evidence解析器校验，非字符串/非法→failure。


## 结论（Lead 读后）

- **2/2 case真实执行完成**（`run_active_evidence` mode=executed；各1请求/1调用；无异常；`with_facts_patch=2`；audit=adopt）。数值：`commons_016` reagent：crop 160×56，llm 4.8s，usage total_token 782（prompt391/completion391，reasoning323）；`ehs_044` spill：crop 78×130，llm 10.2s，usage total_token 965（prompt410/completion555，reasoning481）；合计 **1747 tokens**。**evaluator=None，changed=False，无规则回灌**。
- `commons_016`（用户确认normal；A4原claim reagent/标签模糊）：模型裁剪图答 **label_status=illegible / confidence0.90**，visible_evidence说“架子上多个玻璃瓶/容器，前景机械臂或设备遮挡，标签名称/浓度/GHS均无法辨认”。 → 裁剪复问**仍支持标签不可读**，没有帮我们把它从FP降下来；且该图用户确认normal，信息不足/裁剪视角有限，说明A2不能替代全图/人审，不能自动确定风险。
- `ehs_044` spill候选（来源标签参考spill）：模型答“**纸箱/纸板堆叠，有白色标签文字不可辨；未见液体边界或泄漏；是否为障碍物/阻塞通道从裁剪图无法判断**，conf0.78”。 → 该case回答诚实表达裁剪图边界（不能判阻塞），**但没有给出针对spill/obstruction的专用结构化事实**（loud schema给了label字段，是prompt设计问题）。
- **发现两个实现缺口（未改代码/已记录）**：
  1. **风险类型专用事实schema缺失**：现prompt统一要 `label_status/label_text`，对spill/flammable/ppe不合适；下一版需按QUESTIONS给每类专用facts字段（且仍必须结构校验/不直写结论）。
  2. **预算tokens低估**：`active_evidence.budget.tokens`记录194/199（`_estimate_tokens(raw)`启发式），而真实API usage 782/965；因为我们的callback返回raw string未带回usage，而 `_parse_result` 支持 mapping里的usage字段。下一版callback应返回已解析dict+usage，避免max_tokens预算失真。
- 边界：n=2非盲dev、facts-only、无GT/无规则重算/无收益结论；不接默认/不碰blind；总成本1747 tokens/约15s；下一步若继续，先修正schema+usage回传，再决定是否小样本验证A2能否降低FP或补漏；不扩量。
