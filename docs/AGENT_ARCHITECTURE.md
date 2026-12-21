# Agent 架构与开关语义

> 本文是当前默认架构的说明。历史实验文档中的“三个 Agent 全部调用大模型”等描述属于早期版本，不代表 `configs/strategy_current.json` 的默认行为。
>
> **审批状态：`pending_api_evaluation`，尚未批准。** 最终 API 评测完成并人工批准前，不得宣称当前策略已批准或已完成最终评测。

## 1. 默认链路

默认架构是：

```text
VLM 结构化感知
  -> 确定性风险规则
  -> 确定性证据复核
  -> 规则型调度仲裁
  -> 报告
```

默认只有一个模型调用阶段：**VLM 结构化感知**。风险分析、证据复核和调度仲裁默认都由确定性代码执行，不是三个独立 LLM Agent。

| 角色/阶段 | 默认实现 | 输入 | 输出 |
| --- | --- | --- | --- |
| 场景感知 | VLM 结构化观察，可按需裁剪局部图 | 原图、已有 YOLO/OCR 物品 facts、场景与策略提示 | `items/relations/spills/obstructions/ppe_checks/reagent_checks` 等结构化事实 |
| 风险分析 | 确定性规则引擎 | 结构化事实 | 规则候选、状态、等级、置信度、证据链、处置建议 |
| 证据复核 | 确定性阈值与证据复核 | 规则候选 | `confirmed/uncertain/rejected` 意见与理由；只能下调或驳回 |
| 调度仲裁 | 规则型最终裁决 | 原始规则候选 + 复核意见 | 最终状态与 `arbitration` 审计字段 |
| 基础对照 | 单模型直出 | 原图 | 无规则、无复核、无调度的对照结果 |

`PerceptionAgent`、`RiskAnalysisAgent`、`EvidenceReviewAgent` 是代码中的角色名称，不等于三个独立 LLM。

## 2. 开关语义

| 配置 | 默认值 | 实际语义 |
| --- | --- | --- |
| `agents.perception.combined_precheck` | `true` | 使用合并的结构化感知提示，尽量一次调用取得全部 facts。 |
| `agents.analysis.use_llm` | `false` | 关闭可选分析模型调用。规则状态、等级、置信度和证据链保持权威；建议使用规则默认值。 |
| `agents.analysis.use_llm` | `true` | 在规则候选模式下真正调用一次文本模型，但只能补充 `recommendation`，不能修改规则状态、等级、置信度或证据链。 |
| `agents.review.use_llm` | `false` | **不关闭复核**。仍执行确定性阈值/证据复核，只是不调用复核模型。 |
| `agents.review.use_llm` | `true` | 真正调用复核模型；有原图时优先视觉复核，失败才退回文本复核。模型只能下调或驳回，不能把 `uncertain/rejected` 升级为 `confirmed`。 |
| `agents.review.skip_high_confidence` | `true` | 当所有候选都是高置信度规则确认项时，跳过可选 LLM 复核；确定性复核仍执行。 |
| `ablation.use_review_agent` | `true` | 启用确定性复核阶段。设为 `false` 才是消融式关闭复核，调度保留规则结论并记录 `review_verdict=skipped`。 |
| `arbitration.mode` | `deterministic_rules` | 调度由规则执行，不调用 LLM；无法裁定时保持 `uncertain`。 |

因此，`analysis.use_llm=false` 和 `review.use_llm=false` 表示“关闭可选模型调用”，不表示“关闭分析/审核 Agent”。

## 3. 调度审计

默认链路对每个规则派生结论保存 `finding.arbitration`，至少包含：

```json
{
  "input": {
    "source": "deterministic_rules",
    "risk_type": "ppe_missing",
    "rule_id": "RR-PPE-MISSING-001",
    "status": "confirmed",
    "severity": "medium",
    "confidence": 0.95,
    "evidence": "第 1 人清晰可见，未戴护目镜",
    "location": "实验台前",
    "evidence_chain": []
  },
  "review_opinion": {
    "verdict": "uncertain",
    "reason": "置信度 0.40 低于阈值 0.45",
    "source": "deterministic"
  },
  "selected_source": "review",
  "reason": "调度采纳复核降级：置信度 0.40 低于阈值 0.45"
}
```

字段语义：

- `input`：复核前的规则候选快照，包括规则 id、状态、等级、置信度、证据和证据链。
- `review_opinion`：复核意见、理由和来源。`source` 可为 `deterministic`、`llm`、`simulated` 或 `disabled`。
- `selected_source`：默认链路中 `rules` 表示保留规则结论，`review` 表示复核改变了最终状态或等级，`simulated` 表示模拟模式未执行真实调度。
- `reason`：调度最终裁决理由。

> **DEPRECATED（r896 RULES-09）**：`src/risk_rules.py` 的 `arbitrate_findings(local_findings, cloud_findings, review=..., facts=...)` 是旧的本地/云端双候选实验接口。全库没有任何生产代码产出 `perception["arbitration"]` 的 local/cloud 候选，因此它不是默认链路的“调度”。默认 `pipeline.py` / `RiskAnalysisAgent` 已删除该未接入的调用分支，不再 import 或调用 `arbitrate_findings`；函数本体及其单元测试保留仅为历史语义参考，新代码不得依赖。默认链路仍由 `EvidenceReviewAgent._finalize_rule_arbitration` 做规则型最终裁决，`selected_source` 只会是 `rules`/`review`/`simulated` 等该链路的值，不会出现旧接口的 `local/cloud/none`。

## 4. 统一风险类型注册表

`src/risk_registry.py` 是风险类型白名单的统一入口：

- `VISUAL_RISK_TYPES`：原有五类视觉风险，与策略配置和规则引擎保持一致。
- `SENSOR_FUSION_RISK_TYPES`：传感器融合输出类型。
- `TRACKING_EVENT_TO_RISK_TYPE`：跟踪事件到原有视觉风险的映射；跟踪不新增风险类别。
- `RISK_TYPE_WHITELIST`：评测合法类型集合，由视觉类型与传感器类型并集组成。
- `visual_risk_types(strategy)`：生成感知/基线提示词时使用的策略子集，未注册类型不会进入白名单。

`agents.py` 与 `evaluate.py` 都引用该注册表，避免提示词、规则候选和评测各自维护白名单。注册表回归测试会校验策略五类、规则引擎类型和跟踪映射不漂移。

## 5. VLM 自报字段的校验

VLM 返回的 `confidence` 和 `check_type` 不能绕过规则门槛：

- `confidence` 只接受有限、非布尔的 `int/float`，且必须在 `0~1`。
- 缺失、`true/false`、数字字符串、`NaN/Infinity`、负数、大于 1 的值和 `null` 均视为非法，归一为 `0.0` 并记录 `validation_error`（缺失为 `missing_confidence`，其余为 `invalid_confidence`）。
- PPE 预检查只接受 `check_type=ppe`；试剂预检查只接受 `check_type=label` 或 `reagent`。
- 缺失或非法 `check_type` 会写成 `invalid`，来源标记为 `vlm_free_text`，不能作为专用预检查证据。
- 非法预检查字段也不会进入“已核实事实”摘要，不能通过复核覆盖逻辑升级为确认结论。
- 其他 VLM 结构化行中的非法 `confidence` 同样先归一为 `0.0`，再进入规则引擎。

合法结构化预检查仍可作为规则输入，但它们是**感知事实**，不会被当作第二个独立模型或第二份独立证据。

## 6. 测试覆盖

`tests/test_risk_rules_integration.py` 与 `tests/test_risk_registry.py` 覆盖：

1. 默认配置明确启用确定性复核与调度，关闭可选分析/复核 LLM。
2. `review.use_llm=false` 时零模型调用，确定性复核仍执行并生成调度审计。
3. 确定性复核降级后，调度记录 `selected_source=review`。
4. `review.use_llm=true` 时文本复核和视觉复核都真正执行。
5. 可选 LLM 复核不能升级 `uncertain/rejected`，调度记录阻止升级的理由。
6. 调度审计包含输入、审核意见、选中来源和理由。
7. 非法 `confidence/check_type` 不能把 VLM 自报字段升级为确认证据。
8. 默认流水线仍只调用一次感知模型，并保留规则审计与确定性调度审计。
9. 模拟模式的调度审计明确记录 `selected_source=simulated`。
10. 统一注册表覆盖视觉五类、传感器类型与跟踪映射，agents/evaluate 使用同一白名单。

运行：

```bash
python -m pytest tests/test_risk_rules_integration.py tests/test_risk_registry.py tests/test_evaluate.py -q
```

## 7. 范围与限制

本次只修改策略配置、角色实现、统一注册表、评测白名单引用、对应测试和本文档；未修改 pipeline、lab_items 或 UI。可选 LLM 复核依赖用户配置的模型，调用失败会回退到确定性复核，不会让整条链路崩溃。

当前策略仍为 `pending_api_evaluation`：集成测试通过只说明工程链路可运行，不等于最终 API 风险评测通过，也不等于策略已获批准。
