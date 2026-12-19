# 自主风险影子 Pipeline（`autonomous_risk_shadow`，task-76）

- 日期：2026-12-19
- 性质：**shadow-only 原型**（影子路由/审计），**零 API、本地合成测试 + 已有 raw 回放**；**不是默认链路，不写 finding/账本，不是验收结论**。
- 本轮新增文件（仅这 4 个，均在工作区 `D:\XHHinfo\projects\lab-safety-agent-v0.1`）：
  1. `src/autonomous_risk_shadow.py` — 纯函数编排器（实现）
  2. `tests/test_autonomous_risk_shadow.py` — 合成 pytest 测试
  3. `scripts/autonomous_risk_shadow_demo.py` — 零 API 回放 demo（只打印 stdout，不落文件）
  4. `reports/fusion/autonomous_risk_shadow.md` — 本报告
- 未修改任何现有 `src/tests/scripts/configs`、默认开关、blind/dev 数据或既有报告；未执行 `git commit/push`。
- 范围说明：任务 scope 只允许上述 4 个文件，因此**没有生成 `reports/fusion/autonomous_risk_shadow_demo.json`**；回放结果保存于本报告，完整结构化摘要由 demo stdout 打印（`files_written=[]`，`no_files_written=true`）。

## 0. 结论速览

| 项目 | 结果 |
| --- | --- |
| 测试 | `43 passed`（21 个测试函数，含参数化；两次运行 0.19s / 1.23s；`.venv` pytest） |
| 回放数据 | 4 个既有 raw 存档；记录 50 条，**处理 48 帧**，跳过 2 条 HTTP 400（无 raw） |
| 帧级路由 | `auto_candidate` **13** / `human_review_required` **27** / `no_candidate_with_abstention` **3** / `no_candidate` **5**（合计 48） |
| 候选级路由 | 52 个候选：`auto_candidate` **21** / `human_review_required` **31**（gate 原始候选 decision：`rule_reentry_required` 21 / `human_review` 31） |
| 确认/写 finding | `confirmed_total = 0`；`auto_confirm_allowed` 从未为 True；`errors = 0`；包装层 `fail_closed_frames = 0` |
| 回放异常 | 0 个重放异常；0 个包装层 fail-closed 输出；1 帧是 gate 层 `no_candidate_guard_flagged` 保守转人审 |
| API 调用 | 0（只读 4 个 `raw_responses.json`；demo 无网络/模型/子进程/文件写入） |

> 读法：`auto_candidate` 只是“影子候选可进入快路预筛/后续核验”的路由标签，**不是正确性、不是确认**；所有候选 `confirmed=False`、`verification_required=True`，整帧 `confirmed_findings=0`。

## 1. 设计

### 1.1 数据流

```
guard_result ──┐
gateway_result ┴─> deepcopy 工作副本（入参永不被改）
                         │
                         ▼
   abstention_confidence_gate.apply_confidence_and_abstention(
       guard_copy, gateway_copy, min_candidate_confidence=threshold
   )
                         │  （唯一外部组件调用；无其它组件/API/文件/队列）
                         ▼
   gate 输出（只读）
       ├─ candidates[] → 逐候选白名单投影 + 证据槽 + 候选级映射
       └─ frame_decision / abstention_classes / source decisions
                         │
                         ▼
   帧级优先级 → frame_decision
                         │
                         ▼
   新 dict（schema/version、路由、候选、evidence/audit、source_decisions、
           audit_trail、帧元数据、error）
```

入口签名（`src/autonomous_risk_shadow.py`）：

```python
run_autonomous_risk_shadow(
    guard_result: Any,
    gateway_result: Any = None,
    *,
    min_candidate_confidence: float = 0.7,
    frame_meta: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]
```

### 1.2 输出结构

顶层字段：

| 字段 | 含义 |
| --- | --- |
| `schema` / `schema_version` / `version` | `"autonomous-risk-shadow.v1"` / `"1.0"` / `"1.0"` |
| `mode` / `shadow_only` | `"shadow_only"` / `True` |
| `frame_decision` | 只允许 `auto_candidate`、`human_review_required`、`no_candidate_with_abstention`、`no_candidate` |
| `human_review_required` | 帧级是否需要人审（人审帧/纯弃权帧/包装层 fail-closed 为 True；干净或自动候选帧为 False，且仍不确认） |
| `candidates[]` | 影子候选（见 1.3） |
| `abstention_classes[]` | gate 的 unable 类 + gate fail-closed 标记（保留，供下游人审队列/告警） |
| `frame_reasons[]` | 导致该帧路由的原因（gate frame reasons + 映射/弃权/兜底说明） |
| `confirmed_findings` | **恒为 `0`** |
| `auto_confirm_allowed` | **恒为 `False`** |
| `confirmed` / `confirmed_emitted` | `False` / `False`（顶层也显式声明不确认） |
| `summary` | 候选数、auto/human 计数、by_decision、by_gate_decision、abstention 数、帧路由、confirmed=0 |
| `source_decisions` | gate 原帧 decision/reasons、guard status/violations、gateway enabled/original decision、阈值、gate invariants/notes、fail_closed 标记 |
| `audit_trail[]` | 顶层审计步骤（见 1.5） |
| `frame_meta` | 深拷贝并经敏感键过滤后的帧元数据（dataset/sample_id/http_status/finish_reason 等） |
| `error` | 成功时 `None`；fail-closed 时为 `{"code", "type", "message"}` |
| `fail_closed` | 是否由包装层 fail-closed 路径返回（gate 自己保守转人审时为 False，但帧仍是 `human_review_required`） |

### 1.3 候选结构

`candidates[]` 每个候选包含（按白名单投影，不整体透传输入）：

- `risk_type`、`decision`（影子候选级：`auto_candidate` 或 `human_review_required`）、`gate_decision`（gate 投影出的决策）、`original_decision`（经禁止字样过滤的展示标签）
- `reasons[]`（gate reasons + 影子映射说明，确保非空）、`gate_reason`、`gateway_reasons[]`
- `bound_object_ids[]`、`confidences[]`、`max_confidence`、`any_high_confidence`、`confidence_support`、`confidence_threshold`、`low_confidence_only`
- `needs_human_review`、`verification_required`（恒 True）、`tier_hint`、`a4_status`
- `evidence`：
  - `objects[]`（按 gate 绑定 id 从 guard inventory 只读收集：`object_id`、`found`、`bbox`、`confidence`/`conf`、`label`、`category`、`class_name`、`flags`、`state`；只有白名单字段）
  - `bboxes{}`（object id → bbox）、`bound_object_ids[]`、`class_state`
  - `guard_flags{needs_human_review, violations, guard_risk_candidates, class_state}`
  - `gate_reasons`、`gateway_reasons`、`confidence_records`
  - `source{gate_schema, gate_frame_decision, gateway_decision_original, guard_status, gate_auto_confirm_allowed}`
- `audit[]`：候选自己的 4 步审计（见 1.5）
- `confirmed`：**恒 False**

### 1.4 路由规则（精确实现）

**候选级**（仅此一条路径产生 `auto_candidate`）：

```
auto_candidate  ⇔  gate_candidate.decision == "rule_reentry_required"
                    AND gate_candidate.any_high_confidence is True
其余全部        →  human_review_required
                    （包括 human_review、低置信/无有效对象/证据不完整、
                      blocked、未知/缺失/禁止的 confirmed 类 decision、
                      any_high_confidence 非 True/缺失）
```

`any_high_confidence` 由现有 gate 依据 `guard.class_checks[risk_type].valid_object_ids → guard.inventory[].confidence(或 conf)` 计算；本模块**不重算、不猜绑定**。规则中的 `True` 是严格身份判断 `is True`，缺失/字符串/`1` 等都不算。

**帧级优先级**（本 MVP 按任务给定顺序落实现，并补 fail-closed 安全边界）：

1. 任一候选为 `human_review_required`（含 auto/human 混合帧）→ `human_review_required`；
2. gate 帧本身为 fail-closed 帧（`abstain`、`blocked`、`human_review_required`、`no_candidate_guard_flagged`）→ `human_review_required`；
3. 无候选且有弃权（gate 帧 `no_candidate_with_abstention` 或 `abstention_classes` 非空）→ `no_candidate_with_abstention`；
4. 有 auto 候选且无 human 候选 → `auto_candidate`；
5. 干净无候选（gate `no_candidate`、无弃权类、无其它人审标记）→ `no_candidate`；
6. 其余不一致/未知状态 → fail-closed `human_review_required`。

补充：
- 若 gate 自身 `human_review_required is True`，则不允许输出 `auto_candidate`/干净 `no_candidate`（强制转人审）。
- gate 帧 `abstain` 在 MVP 中映射为 `human_review_required`（更保守；`no_candidate_with_abstention` 仅用于无候选的弃权帧）。
- gate 报出的 `abstention_classes` **始终原样保留**；若 gate fail-closed 帧且 gate 未给出 abstention_classes，则补 `gate_fail_closed:<gate_frame>`（测试/回放中的 `gate_fail_closed:no_candidate_guard_flagged` 即此）。
- 候选自带 `confirmed=True` 等禁止输入时，gate 会 fail-closed 成 human；影子层再做白名单投影，输出 `confirmed` 永远写 False。
- **注意（设计边界）**：按任务给定优先级，若一帧所有候选都是 auto 且 gate 帧仍是 `rule_reentry_required`，即使 gate 也记录了 `abstention_classes`，帧级仍输出 `auto_candidate`（回放有 2 帧此情形；见 §3.4）。`abstention_classes` 保留在输出中，下游可在生产化前选择将其降级人审；本 MVP 未擅自改优先级。

### 1.5 审计

顶层 `audit_trail`（成功路径固定步骤）：

1. `receive_inputs` — 仅记录类型/是否有 frame_meta，不复制输入内容
2. `validate_inputs` — 形状校验 + deepcopy 工作副本
3. `confidence_and_abstention_gate` — gate schema、gate 帧 decision、候选数、abstention、阈值
4. `map_candidates` — 候选总数、auto/human 计数、策略文本
5. `resolve_frame_decision` — 最终帧路由、触发规则、优先级、abstention、human_review_required
6. `shadow_invariants` — shadow_only、confirmed_findings=0、auto_confirm_allowed=False、候选 confirmed 全 False、decision 合法、帧 decision 合法

fail-closed 路径保留已发生步骤，追加 `fail_closed` + `shadow_invariants`。

候选 `audit[]`（固定 4 步）：

1. `gate_candidate`（gate decision/confidence_support/any_high/max_conf）
2. `map_candidate_decision`（输出 decision + 规则）
3. `bind_evidence`（bound ids、found 数、bbox 数、class_state）
4. `shadow_confirmed_guard`（confirmed=False、shadow_only、verification_required=True）

### 1.6 Fail-closed 与不变式

包装层任何异常/畸形输入都不会抛穿，统一返回：

- `frame_decision = "human_review_required"`、`human_review_required = True`
- `candidates = []`、`abstention_classes = [error_code]`、`frame_reasons = [error_code]`
- `error = {code, type, message}`、`fail_closed = True`
- `confirmed_findings = 0`、`auto_confirm_allowed = False`、候选 `confirmed` 全 False（空候选）
- `audit_trail` 含 `receive_inputs`、失败步骤、`fail_closed`、`shadow_invariants`

错误码（均有合成测试）：

| 触发 | error_code |
| --- | --- |
| `guard_result` 不是 Mapping | `malformed_guard_input` |
| `gateway_result` 非 None 且不是 Mapping | `malformed_gateway_input` |
| 入参无法 deepcopy | `input_copy_error` |
| `min_candidate_confidence` 非有限数值/超出 `[0,1]`/bool/字符串/None | `invalid_min_candidate_confidence` |
| gate 抛异常、返回非 Mapping、返回未知的 gate frame decision、candidates 非 list/tuple、`confirmed_findings` 非 0 | `gate_exception` |
| gate 的某个候选不是 Mapping | `malformed_gate_candidate` |
| 投影/路由内部抛异常 | `shadow_processing_exception` |
| 输出前自检失败 | `shadow_invariant_violation` |

隐藏测试/边界之外的保证：

- **不修改入参**：先对 guard/gateway 做 deepcopy，只把副本交给 gate；证据槽只读副本/白名单构造新对象。测试用 JSON 前后快照 + 改输出后回查入参验证。
- **禁止字段/敏感键**：候选白名单投影（不整体拷贝 guard/gateway）；`frame_meta` 递归丢弃键名含 `confirmed`、`finding`、`auto_confirm`、`secret`、`password`、`api_key`、`apikey`、`cookie`、`credential`、`token` 的条目；禁止 decision 标签映射为 `invalid_forbidden_decision`，不允许作为候选 decision 外泄。测试植入 `confirmed=True`、`finding`、`secret_token`、`api_key`、`candidate.confirmed=True` 等标记，输出 JSON 中零出现。
- **确认零泄漏**：输出任意 `confirmed` 键值恒 False；`confirmed_findings` 恒 0；`auto_confirm_allowed` 恒 False。测试递归扫描所有层级。
- **不接默认**：`src/autonomous_risk_shadow.py` 仅依赖并调用 `abstention_confidence_gate.apply_confidence_and_abstention`，不 import/调用 guard/gateway/API/文件/队列/账本；没有默认入口被修改。

## 2. 接了什么 / 没接什么

**已接（仅本次回放 demo 内）**

- `facts_v2_guard.guard_facts_response(raw, finish_reason=..., risk_types=RISK_TYPES)`：从 4 个 raw 存档现算 guard，不读旧 guard 字段。
- `fact_candidate_gateway.gate_fact_candidates(guard, cfg={"enabled": True})`：仅 demo 回放显式启用；默认配置不变。
- `abstention_confidence_gate.apply_confidence_and_abstention(guard_copy, gateway_copy, min_candidate_confidence=threshold)`：由 orchestrator 唯一调用。
- `RISK_TYPES`：读取 `configs/strategy_current.json` 的 7 类（与 `scripts/prompt_ab_compact_bb_evidence_f_pilot.py` 的 `RISK_TYPES` 同源），回放中实际 7 类。
- 现有 `dev`/`clean v2` 等 raw 存档只读回放，不改写不回写。

**没接 / 明确不做**

- 未改默认开关、未改现有 pipeline、未接入生产/默认 runtime；无 API 调用。
- 未调用 `confirmed`/finding 写入、未写人工审核队列、未写账本、未写任何 JSON/JSONL 落盘文件。
- 未实现/训练新模型、未重算检测框、未读取原始数据集/盲测集、未做 blind 推理。
- **不是验收结论**，也不声称精度/召回/准确率；回放是 post-hoc dev 影子统计。

## 3. 回放结果（zero API）

复现命令（项目根目录；`.venv` 含依赖）：

```powershell
.\.venv\Scripts\python.exe scripts\autonomous_risk_shadow_demo.py
```

退出码 `0`；仅打印 JSON 到 stdout（不写盘）。汇总见下表。

### 3.1 每数据集路由计数

| 数据集 | raw 文件（reports/fusion/ 下） | 记录 | 处理帧 | 跳过 HTTP400 | auto_candidate | human_review_required | no_candidate_with_abstention | no_candidate | 候选 auto / human |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| clean_v2_normal_fp_pilot | `prompt_clean_v2_normal_fp_pilot_work/raw_responses.json` | 4 | 4 | 0 | 0 | 2 | 2 | 0 | 1 / 3 |
| a4_normal30_independent_probe | `a4_normal30_independent_probe_work/raw_responses.json` | 30 | 28 | 2 | 11 | 11 | 1 | 5 | 15 / 13 |
| a4_independent_vision_dev_probe | `a4_independent_vision_dev_probe_work/raw_responses.json` | 8 | 8 | 0 | 0 | 8 | 0 | 0 | 3 / 10 |
| dev_prompt_guard_shadow | `dev_prompt_guard_shadow_work/raw_responses.json` | 8 | 8 | 0 | 2 | 6 | 0 | 0 | 2 / 5 |
| **合计** | 4 个 raw 存档 | **50** | **48** | **2** | **13** | **27** | **3** | **5** | **21 / 31** |

- 跳过项：`a4_normal30` 的 `commons_054`、`commons_055` 为 `http_status=400` 且无 raw 文本（HTTP 400 错误体），按要求跳过；skip_no_raw=0、skip_other=0。
- `finish_reason`：a4_normal30 的 28 条有效 raw 均为 `stop`；其余三个存档记录未带 finish_reason，按脚本约定使用 `stop`。
- 候选 gate 原始 decision：`rule_reentry_required` **21**、`human_review` **31**，无 blocked/未知/禁止 decision。21 个 `rule_reentry_required` 候选均有高置信支撑 → `auto_candidate`；31 个 gate `human_review` 候选全部保持 `human_review_required`（即使其中部分 `max_confidence` 为 0.7/0.8/0.9，人审 decision 永不上调成 auto）。
- 候选总数 52 = 21 auto + 31 human。auto 候选的 `max_confidence` 为 0.7 或 0.9；所有候选 `confirmed=False`、`verification_required=True`。
- `confirmed_findings` 合计 **0**；`auto_confirm_allowed_violations` 0；`errors` 0；包装层 `fail_closed_frames` 0；`all_frame_decisions_allowed=true`。

### 3.2 帧级明细

**`auto_candidate` 帧（13）** — 全部来自 a4_normal30（11）与 dev_prompt_guard_shadow（2）；clean_v2 与 a4_dev 无整帧 auto（候选 auto 但混有人审候选时整帧转人审）：

| 数据集 | sample_id | 候选（risk_type: decision, gate, max_conf, bound ids） | 备注 |
| --- | --- | --- | --- |
| a4_normal30 | commons_006 | ppe_missing: auto, rule_reentry_required, 0.9, [o1]; reagent_management: auto, rule_reentry_required, 0.7, [o3,o4,o5,o6,o8] | — |
| a4_normal30 | commons_005 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o2,o3,o7] | abstention_classes=[ppe_missing]（见 §3.4） |
| a4_normal30 | commons_031 | reagent_management: auto, rule_reentry_required, 0.7, [o2] | — |
| a4_normal30 | commons_035 | ppe_missing: auto, 0.9, [o1]; reagent_management: auto, 0.7, [o2,o7,o8,o9,o10] | abstention_classes=[container_bulging]（见 §3.4） |
| a4_normal30 | commons_044 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o2,o3] | — |
| a4_normal30 | commons_045 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o6] | — |
| a4_normal30 | commons_046 | reagent_management: auto, rule_reentry_required, 0.7, [o5,o6,o12] | — |
| a4_normal30 | commons_049 | reagent_management: auto, rule_reentry_required, 0.7, [o2,o4,o6] | — |
| a4_normal30 | commons_051 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o4] | — |
| a4_normal30 | commons_064 | reagent_management: auto, rule_reentry_required, 0.9, [o1] | — |
| a4_normal30 | commons_067 | reagent_management: auto, rule_reentry_required, 0.9, [o4] | — |
| dev_prompt_guard_shadow | ehs_028_nefu_20250929_p03_003 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o2] | — |
| dev_prompt_guard_shadow | ehs_014_nefu_20240914_p04_018 | reagent_management: auto, rule_reentry_required, 0.7, [o1,o2] | — |

**`no_candidate_with_abstention` 纯弃权帧（3）**：

| 数据集 | sample_id | abstention_classes | gate 原始帧 decision |
| --- | --- | --- | --- |
| clean_v2_normal_fp_pilot | commons_021 | ppe_missing, reagent_management | no_candidate_with_abstention |
| clean_v2_normal_fp_pilot | commons_042 | ppe_missing, reagent_management | no_candidate_with_abstention |
| a4_normal30 | commons_048 | reagent_management | no_candidate_with_abstention |

**`no_candidate` 干净帧（5）**：均为 a4_normal30 — `commons_041`、`commons_070`、`commons_075`、`commons_076`、`commons_077`；gate 原始帧 decision 均 `no_candidate`，无 abstention_classes。

**`human_review_required` 帧（27）**：

- clean_v2_normal_fp_pilot（2）：`commons_006`、`commons_016`（候选含 auto+human 或全 human，整帧人审）。
- a4_normal30（11）：`commons_016`、`commons_021`、`commons_042`、`commons_011`、`commons_037`、`commons_047`、`commons_061`、`commons_066`、`commons_068`、`commons_069`、`commons_071`。
- a4_independent_vision_dev_probe（8）：全部 8 帧（`ehs_003_*`、`ehs_028_*`、`ehs_014_*`、`ehs_044_*`、`commons_006`、`commons_016`、`commons_021`、`commons_042`）。其中多帧是 auto/human 混合（例如 `ehs_003` 有 1 个 auto + 1 个 human），按优先级整帧人审。
- dev_prompt_guard_shadow（6）：`ehs_003_*`、`ehs_044_*`、`commons_006`、`commons_016`、`commons_021`、`commons_042`。

**gate 层 fail-closed 帧（1）**：`dev_prompt_guard_shadow` 的 `ehs_044_bucea_2025_p06_022` — gate 原始帧 `no_candidate_guard_flagged`、无候选；影子输出 `human_review_required`，`abstention_classes=["gate_fail_closed:no_candidate_guard_flagged"]`，保留 gate 的保守人审。包装层 `fail_closed` 为 False（不是异常），故 `fail_closed_frames=0`。

### 3.3 Abstention 类汇总

| abstention class | 出现标签次数 |
| --- | ---: |
| ppe_missing | 4 |
| reagent_management | 3 |
| container_bulging | 4 |
| gate_fail_closed:no_candidate_guard_flagged | 1 |
| **合计标签** | **12** |

这些标签分布在 **9 帧**上：3 帧纯 `no_candidate_with_abstention`；2 帧 `auto_candidate`（`commons_005`：ppe_missing；`commons_035`：container_bulging）；4 帧 `human_review_required`（a4_normal30 `commons_016` 带 container_bulging；a4_dev `ehs_028_*` 带 container_bulging；a4_dev `commons_016` 带 container_bulging+ppe_missing；dev_prompt `ehs_044_*` 带 `gate_fail_closed:no_candidate_guard_flagged`）。

### 3.4 观察与边界（必须一起读）

1. **auto_candidate 不是确认，不是 accuracy**：它只表示 gate 候选 decision 为 `rule_reentry_required` 且绑定对象存在 `>=threshold` 的置信度（回放中 high 候选 max_conf 0.7/0.9）。这是对象置信度，不是风险结论正确率；回放数据集是既有 dev/clean 影子材料，post-hoc、非独立盲测、非验收。
2. **混有任一 human 候选 → 整帧人审**：clean_v2 `commons_006` 的 `ppe_missing` 候选满足 auto 条件，但同帧 `reagent_management` 为 human，整帧 human；a4_dev 多帧同理。候选级 auto 计数（21）大于整帧 auto（13）正因如此。
3. **2 帧 auto 携带 gate 的 abstention class**：`commons_005`（ppe_missing）、`commons_035`（container_bulging）。按任务给定优先级，它们无 human 候选、全候选 auto，故帧级仍为 auto；`abstention_classes` 已保留在输出。**生产化前建议**：下游合并策略或后续版本可规定“任一 abstention class → 整帧人审/降级”，本 MVP 不擅自偏离给定规则；这也是影子模式要暴露的待决策略点。
4. **gate 已把低置信 `rule_reentry_required` 转成 human**：回放的 gate 候选 decision 没有留下“rule_reentry_required 但 any_high_confidence=False”的候选（这类已在 gate 内变成 human_review）；影子层对“缺高置信支撑 / 无有效对象 / 未知或禁止 decision → human”的单独路径由合成测试覆盖（见 §4），回放不替代该测试。
5. **跳过 2 条 HTTP400**：`a4_normal30` 记录 30 条，处理 28；其余数据集记录数=处理数。报告的分母是**处理帧 48**，不是原始记录 50。
6. **人审/弃权均非空转**：27 帧人审中既有低置信候选、也有 gateway/gate 明确 `human_review` 的高置信候选；3 帧纯弃权、1 帧 guard flagged 均进入 human 队列式路由。回放未对这些帧做人工标注或确认。
7. **无精度/召回结论**：本轮没有黄金标签评估、没有 blind、没有与默认链路做胜负判定；`auto_candidate` 与 `human_review_required` 的“正确率”不在本 MVP 范围内。

## 4. 测试结果

命令（项目根目录）：

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_autonomous_risk_shadow.py
```

结果：**`43 passed`**（21 个测试函数；参数化后共 43 个用例；两次运行分别 0.19s / 1.23s）。全部使用合成 guard/gateway 或 monkeypatch，零 API、零真实数据依赖。

覆盖清单：

| 类别 | 覆盖用例（params 数） |
| --- | --- |
| 高置信 → auto_candidate | `rule_reentry_required` + any_high=True → 帧/候选 auto；确认恒 False、verification_required=True、证据槽/审计；阈值 0.85 可将 0.8 候选升人审 |
| 低置信 / 人审 / 无有效对象 | 0.5 置信 → human + low_confidence reason；高置信但 gate decision=human_review 仍 human；无 valid objects → human、bound/conf 空 |
| 弃权 / 干净 | `unable_to_check` 无候选 → `no_candidate_with_abstention` + abstention_classes/人审标记；干净 → `no_candidate` + human False |
| 优先级 | auto+human 混合候选 → 整帧 human，候选级保留 auto/human 各自标签 |
| 入参不修改 / 输出脱离 | JSON 快照对比 guard/gateway/frame_meta 前后相同；修改输出后入参不变；输出可 JSON 序列化 |
| 禁止字段零泄漏 | 植入 guard/gateway/candidate/frame_meta 的 `confirmed=True`、`finding`、`secret_token`、`api_key` 等标记；输出零出现；frame_meta 仅保留白名单普通键；所有 `confirmed` 键值为 False |
| 禁止/未知 candidate decision | 10 组参数：`confirmed`、`confirmed_finding`、`is_risk`、`verdict`、`unclear`、`blocked`、`human_review`、未知字符串、缺失、空串 → 全部 human，永不 auto |
| fail-closed（入参畸形） | guard 非 Mapping 5 组（None/str/int/list/object）→ `malformed_guard_input`；gateway 非 Mapping 4 组 → `malformed_gateway_input`；均 error+abstention+audit |
| fail-closed（阈值/异常） | 非法阈值 7 组（>1、<0、NaN、Inf、字符串、None、bool）→ `invalid_min_candidate_confidence`；gate 抛异常 → `gate_exception`（RuntimeError 传播被捕获、带 error/abstention/audit `exception`）；gate 返回未知帧 → `gate_exception` |
| gate 自身保守 | guard 非 ok → `human_review_required` + `gate_fail_closed:abstain`；gateway decision=abstain → human + 保留 ppe_missing；缺 gateway 且 guard 有 risk_candidates → 保守 human 候选（reason 含 gateway），不冒用 auto |
| schema / 审计 / frame_meta | schema/version、6 步顶层 audit、候选 4 步 audit、gate frame 字段、frame_meta 默认 None/独立拷贝 |

另已通过 demo 回放验证 48 帧输出均可 `json.dumps` 且 `confirmed_total=0`；`py_compile` 通过（模块与脚本）。

## 5. 下一步集成（建议，不在本 MVP 范围）

1. **接快慢双路**：影子 `auto_candidate` 只能作为快路预筛/路由信号，不能直接变成 finding。可把整帧 `auto_candidate` 与候选证据槽（object ids/bbox/conf/gate reasons）接到现有 `dual_path_async_prototype` 慢路证据链做二次核验；慢路超时/失败/证据不足一律回退 `human_review_required`（不回退为确认）。`human_review_required` 与纯弃权帧直接进入慢路/人审，不占用自动路由。混合帧按整帧人审（本 MVP 已这样路由）。
2. **接人审队列**：把 `human_review_required`、`no_candidate_with_abstention` 以及 gate `no_candidate_guard_flagged` 帧送入人审队列，携带 `risk_type`、`reasons`、`bound_object_ids/bboxes/confidences`、`guard_flags`、`abstention_classes`、`source_decisions`、`schema_version`；保留 `confirmed_findings=0`、`auto_confirm_allowed=False`。**特别议题**：是否把 §3.4 的 2 个“auto 但带 abstention class”帧降级人审；建议先作为策略开关讨论并影子统计，不要静默改优先级。
3. **接账本**：影子路由结果只做 append-only 审计流水（dataset/sample_id、schema/version、gate frame、shadow frame、候选数、confirmed=0、error 码、frame_meta 引用），核对可重放；`auto_candidate` 不写 finding 账本，只有人工确认后的 finding 由独立账本动作写入；影子账本不得写 `confirmed=true`。为每次回放记录脚本版本/输入 raw 文件哈希与 RISK_TYPES，便于后续对比。
4. **影子并行上线（默认不切）**：在默认链路上并行跑影子路由（只记录不生效），对比 gate 原始帧 vs 影子帧、人审占比、abstention 类、异常率、auto 帧中 abstention 覆盖率；调参与阈值敏感性确认后，再走独立评测/盲测与用户批准，才讨论是否接入默认。当前 `auto_candidate` 仅是候选路由，不是验收，不改变任何默认配置。
5. **后续工程化**：把 `error`/`fail_closed` 计数纳入监控；给 gate 非 ok、guard flagged、候选置信缺失增加告警；补齐对 `frame_meta` 来源路径的只读校验；保持模块纯函数、无 API、可单测；扩展真实 blind 回放前不要对外声称 auto_candidate 的准确率。

## 6. 交付与复现

```powershell
# 1) 合成测试（43 个用例）
.\.venv\Scripts\python.exe -m pytest -q tests/test_autonomous_risk_shadow.py

# 2) 零 API 回放（stdout JSON；不写盘；退出码 0）
.\.venv\Scripts\python.exe scripts\autonomous_risk_shadow_demo.py

# 3) 语法检查
.\.venv\Scripts\python.exe -m py_compile src\autonomous_risk_shadow.py scripts\autonomous_risk_shadow_demo.py
```

- 仅新增上述 4 个文件；没有修改既有默认、配置、blind/dev 或原始 raw；没有 `git commit/push`。
- 本报告与 demo stdout 是回放统计的唯一归档（scope 不允许额外 JSON 文件；`autonomous_risk_shadow_demo.json` 未创建）。
- **再次声明：shadow-only；不是默认链路；不是验收；`auto_candidate` 不是 confirmed，`confirmed_findings` 恒 0。**
