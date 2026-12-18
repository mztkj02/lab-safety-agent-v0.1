# A4 双模型槽位分歧 → 不确定性（原型，默认 off）

日期：2026-12-19 · 分支 1218noon · 文件：`src/claim_disagreement.py` + `tests/test_claim_disagreement.py`
纯函数、零 API、零文件副作用；未接任何 pipeline，`blind_v1` 不受影响。

## 1. 要解决的问题

同一帧让两个模型各出一份结构化事实（facts-v2 compact `{inv,cls}` 或 guard
normalized `inventory`/`class_checks`）。传统做法是投票或取高置信——但两个模型
都会系统性犯错（同族模型错得还一样），把分歧"消解"掉反而制造虚假确定性。

**A4 的立场：分歧本身就是不确定性信号。** 不选边、不取多数、不冒高 confidence，
每个分歧槽位直接标 `uncertain=True, needs_human_review=True`，按权重/严重度排优先级送人工。

## 2. 机制

`compare_claims(model_a, model_b, *, cfg=None)`：

1. **对齐**：输入可为 `{slot_id: value}` mapping，或 claim 对象列表（依次尝试
   `slot_id/id/risk_type/object_id/key` 取槽位 id，`value` 字段取值，否则余下字段整体作值）。
   顺序、键序不影响对齐；取不到 id / 重复槽位计入 `summary.unparsed`。
2. **逐槽判定**（五态）：
   | status | 条件 | uncertain |
   |---|---|---|
   | agree | 双侧有值且相等 | 否 |
   | differ | 双侧有值但不等 | **是**（note: no vote, no high-confidence pick） |
   | only_a / only_b | 只有一侧声明该槽位 | **是**（note: presence is NOT confirmation） |
   | missing | 槽位在但一侧值为 None/空串 | **是** |
3. **值等价**（可选）：`tolerance` 数值容差（如 confidence 0.61 vs 0.58）；
   `normalize` 回调（strip/lower 等）；`unordered` 列表按多重集比较。默认全关，严格相等。
4. **优先级**：`base(differ=3, only=2, missing=1.5) × weight × severity(low..critical=0.5..4)`；
   `high_priority` 为不确定槽按优先级降序前 `top_k`（默认 5）。
5. **汇总**：`summary` 含各态计数、`total_slots`、`unmatched`（单侧槽位列表）、
   `disagreement_rate = (differ+only_a+only_b)/total`、`uncertain_rate`、
   `insufficient_evidence`（空输入→顶层 `needs_human_review=True`）。
6. 结果里 `resolution: "none"` 显式声明**没有做任何裁决**。

`from_facts_v2(payload_a, payload_b, cfg)` 适配器把 compact/full 两种形态映射为槽位网格：
`cls:<risk_type>`（state，dict/list 两种 class_checks 形态都支持）、
`obj:<id>:present / region / category / label`（label 支持 `{status}` 包裹）、
`obj:<id>:flag:<flag>`、`obj:<id>:confidence`（配 tolerance 用）。
"may not need all"：某对象/风险类型只有一侧提到 → only_a/only_b → 送人工，
**不**当作另一侧"确认了不存在"。

**纯度**：两输入先 `deepcopy` 再处理，返回值也是拷贝——输入永不被改，结果永不与输入共享引用。

## 3. 独立性警告（关键前提）

"两个模型都说 X 但另一个说 Y" 只有当两个模型**真正独立**时才是有意义的不确定性信号。
若共享 provider / host / 模型族 / 凭据，错误高度相关——分歧率会同时低估系统性风险、
高估可裁决信息量。规则：**只有异 provider、异 host、族不同、凭据不同才可按独立分歧解读。**

- `model_roles.assess_independence(primary, reviewer)` 已实现该因子提取，正式接线时应直接复用；
  本原型不依赖它，`independence_note(meta_a, meta_b, use_model_roles=False)` 提供
  同口径的粗查（共享任一身份因子 → `independent=False`），`use_model_roles=True` 时惰性委托。
- 同族分歧的正确读法不是"二选一"，而是"该帧两个相关模型都不值得信任，整帧升级人工"。

## 4. 默认 off 与未接 pipeline

- `pipeline_gate()` 是面向 pipeline 的唯一入口：`FEATURE_ENABLED=False` 时返回
  `{enabled: False, action: "skip"}`，显式 `cfg={"enabled": True}` 才放行。
- 未改动 `external_agreement.py` / `facts_v2_guard.py` / pipeline / 已有统计，零重叠。
- 与 `second_opinion_*` 无耦合；本模块只吃"两份已成型的结构化声明"，不触发任何调用。

## 5. 下一步（不在本原型范围）

1. 接线：shadow 模式下对已有双跑帧产物喂 `from_facts_v2`，先出分歧率报表再谈人工队列（与 A8 分诊对接）。
2. 独立性质控：接线时强制走 `assess_independence`，同族对子的分歧降级为"整帧不可信"信号而非槽位裁决。
3. 校准：用人工裁决回流统计"分歧→人审判某侧"的分布，检验 only_a/only_b 的实际误报率，再考虑是否给
   differ/only 之外的加权——但**投票/自动取高置信仍是禁区**，除非有独立性与回流证据双重支撑。
4. 优先级学习：severity 目前人工配置（高危风险类型应重），可从 risk_registry 自动生成权重表。
