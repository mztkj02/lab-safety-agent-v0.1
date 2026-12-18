# focused_review 旁路与 evidence_rules 默认开关审计

- 审计时间：2026-12-18
- 对象：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，分支 `1218noon`；**审计基线 HEAD `466a2cf`**（派发基线）。落盘时分支 HEAD 已前进到 `8aaca00`（`Add explicit model settings override and Kimi Code preset`），但 `git diff 466a2cf..8aaca00 -- src/focused_review.py src/pipeline.py src/evidence_rules.py configs/strategy_current.json tests/test_focused_review.py tests/test_evidence_rules.py` 为空；本报告中行号对两个 HEAD 都成立，探针 `meta` 同时记录基线 head 与运行时的 head。
- 性质：轻量只读安全审计；**未改** `src/`、`configs/`、`tests/`，**未跑** `blind_v1`，**未调用**真实模型 API
- 方法：逐行读码 + 现有单测/集成测试 + 只读内存探针（真实 `SafetyAnalysisPipeline._analyze_frame`、`arbitrate_findings`、`EvidenceReviewAgent`、`apply_rules`、`review_image`；仅将上游 Agent 输出与模型回答替换为合成 fixture）
- 复现材料：
  - 探针源码：`reports/fusion/focused_review_audit_probe.py`
  - 原始结果：`reports/fusion/focused_review_audit_probe.json`
  - 运行：`.venv/Scripts/python.exe reports/fusion/focused_review_audit_probe.py`

## 一、结论摘要

| 编号 | 判定 | 级别 | 最小修法 |
|---|---|---|---|
| F1 | **focused_review 可越过确定性规则与仲裁，直接产出 `confirmed`**；PPE 已被 `discard`，该旁路只针对非 PPE 类型 | **BLOCKER（启用阻断/潜伏 P0；当前默认关闭，发布不被触发）** | 保持 `SAFETY_FOCUSED_DS_REVIEW` 默认 off，不启用；启用前改为只产出第二意见/facts，重入 `evaluate_risk`→`arbitrate_findings`，禁止自写 `confirmed`。若必须留作 hotfix，至少降为 `uncertain` + `needs_human_review=True` + 完整审计，不得独立升级 |
| F2 | **默认 `evidence_rules=[]` 使 R1/R2 实际全部关闭**；模块默认值、流水线 fallback 与配置三者口径不一 | **BLOCKER（配置与声明不一致，待 lead 裁决 intended default；未裁决前按 blocker）**；若本意就是关闭，则降为文档/验收口径非 blocker | 若按原意开启：在 `strategy_current.json` 显式写 `["R1","R2"]`（或删键走 fallback），并加契约测试 `effective_rules == ("R1","R2")`；若决定关闭：改掉“默认开启”注释并记录关闭决策。建议同期统一 `apply_rules` 默认参数 |
| F3 | **证据规则降级不回写 `arbitration`**，也不更新 `rule_status`/规则审计快照；且 `confidence` 仍 0.9、`needs_human_review=false`，与 `uncertain` 终态矛盾 | **非独立 BLOCKER；当前 F2-off 下为同批必修 P1；修 F2 或按“audit 覆盖 100%”验收口径则为同级阻断项** | 把证据规则纳入统一终裁；降级时写 `arbitration`（命中规则、前后状态、终裁来源/理由），同步 `rule_status`、`confidence`/人审标记与 `_frame_rule_findings`，加状态/审计一致性契约测试 |
| F4 | **focused 结果没有独立来源或人审标记**：`source="commandcode"` 为硬编码，`confidence=0.85` 固定，`evidence_chain` 只有一条原始回答，`review_verdict="confirmed"` 是自评 | **非 BLOCKER（F1 关时无独立复核输出、不触发）；但 focused 改为 facts-only/独立复核升级路径时为 P0** | 记录实际 provider/model/base_url/凭据组/独立性分组与 prompt 哈希；同源/未验证独立性不得升级，只能 `uncertain`/人审；明确标记非独立、非人审 |

**默认运行状态**：本机当前进程环境与仓库 `.env` 均未设置 `SAFETY_FOCUSED_DS_REVIEW`、`SAFETY_FOCUSED_DS_INCLUDE_NEW`；`focused_review.enabled()` 返回 `False`，且无对应 API key。因此 **F1 当前不会在默认路径触发**，但它是一条由环境变量即可开启的活跃代码路径，历史上已有带 `FOCUSED-DS-*` 结果的报告；在未修复前不得打开该开关。

**最强反例（摘要首条）**：在内存中把 R1/R2 打开后，原 `RR-FLAMMABLE-HEAT-001` 已被 R1 从 `confirmed` 降为 `uncertain`，但随后追加的 focused 条目**证据文本正是 R1 的“酒精灯火焰直接加热烧杯中的液体”，仍以 `status="confirmed"`、`arbitration={}` 留在最终结果里**。这说明 R1/R2 即使生效也管不到 focused，且降级不回写 `arbitration`（该条为隔离顺序而构造的合成边界 fixture，不是真实样本/模型输出）。

**一句话结论**：F1 成立但默认关闭；F2 也成立——不是“默认开启”，而是默认配置把 R1/R2 实关了。即使把 R1/R2 打开，也管不到之后追加的 focused 结果，且 R1/R2 的降级不会写回 `arbitration`。

## 二、evidence_rules 当前实际开关与写回

### 2.1 三层默认值并不一致

| 位置 | 代码事实 | 实际效果 |
|---|---|---|
| `src/evidence_rules.py:68` | `DEFAULT_RULES = ("R1", "R2", "R4", "R5")`；`apply_rules(findings, enabled=DEFAULT_RULES)`（第 71 行） | **直接调用且不传 `enabled`** 时，R1/R2/R4/R5 全开 |
| `src/pipeline.py:387-397` | 初始 `enabled_rules=("R1","R2")`；读取 `strategy.agents.review.evidence_rules`：若是 `list` 则 `tuple(...)`；若是 `False` 则 `()`；只有缺键/`None`/其它类型才保留 fallback | 流水线**只可能**用配置值或 R1/R2 fallback；**不会**使用模块的 R4/R5 默认 |
| `configs/strategy_current.json:50-54` | `"review": {"use_llm": false, "skip_high_confidence": true, "evidence_rules": []}` | `[]` 是 `list` → 被转成 `()`，**覆盖**掉 R1/R2 fallback；R1、R2、R4、R5 全部不执行 |

`src/pipeline.py:385-386` 的注释仍写“确定性证据规则默认开启”，与当前配置实际行为相反。`tests/test_evidence_rules.py` 单测全部用 `apply_rules([finding])`（不传 `enabled`），所以它们验证的是模块默认四规则，**没有覆盖** `strategy_current.json` 的 `[]` 或流水线实际传参。现有单测全绿不能说明默认 R1/R2 在跑。

### 2.2 内存实测

探针直接调用 `match_rule` / `apply_rules`（结果见 JSON `evidence_rules_direct`）：

| 输入 | `enabled` | `counts` | R1 条目（原 `confirmed`） | R2 条目（原 `confirmed`） |
|---|---|---|---|---|
| `"酒精灯火焰直接加热烧杯中的液体"`（R1）；`"地面上有明显的水渍，可能是液体泄漏"`（R2） | `()`（当前配置等效值） | `{}` | 仍 `confirmed`，`review_verdict` 不变 | 仍 `confirmed`，`review_verdict` 不变 |
| 同上两条 | `("R1","R2")`（内存中显式开启） | `{"R1":1, "R2":1}` | `uncertain`，`review_verdict="rule_downgraded"` | `uncertain`，`review_verdict="rule_downgraded"` |
| 同上两条 | 不传（模块默认四规则） | `{"R1":1, "R2":1}` | 同上 | 同上 |

真实 `_analyze_frame` 探针里用 spy 记录到 `apply_rules` 的实际调用参数：**`enabled_arg = []`**，`counts = {}`。

### 2.3 降级不回写 `arbitration`

`src/evidence_rules.py:71-90` 的 `apply_rules` 只写四个字段：`finding.status="uncertain"`、`finding.severity="uncertain"`、`finding.review_verdict="rule_downgraded"`、`finding.uncertainty` 追加说明。它**不碰** `arbitration`、`rule_status`、`rule_facts`，也不更新 `_frame_rule_findings` 快照。

两路实测（均在内存中，JSON 见 `arbitration_writeback_direct` 与 `evidence_review_agent_writeback_direct`）：

1. **`arbitrate_findings` 输出之后降级**：仲裁先把 `RR-FLAMMABLE-HEAT-001` 保留为 `confirmed`，`arbitration.selected_source="local"`；随后 `apply_rules(..., ("R1","R2"))` 命中 R1，顶层变为 `status="uncertain"`、`review_verdict="rule_downgraded"`，但 `arbitration` 完全未变（`arbitration_unchanged=true`），`rule_status` 仍是 `confirmed`。
2. **默认复核 Agent 路径**：真实 `EvidenceReviewAgent`（确定性复核，alias 掉 LLM 调用）先写入 `arbitration.selected_source="rules"`、`review_opinion={"verdict":"confirmed","reason":"通过阈值复核","source":"deterministic"}`；随后 `apply_rules(..., ("R1","R2"))` 命中 R1，顶层 `confirmed→uncertain`，但 `arbitration` 仍为 `selected_source="rules"` / `review_opinion.verdict="confirmed"`（`arbitration_unchanged=true`），`rule_status` 仍 `confirmed`、`confidence` 仍 `0.90`、`needs_human_review` 仍 `false`。

在完整 `_analyze_frame` 的 R1/R2 开启探针中还能看到：顶层 finding 已 `uncertain`，但 `config.rule_findings` 快照仍是 `confirmed`；focused 结果更是根本不进这份规则快照。

当前 F2 使该缺陷不触发；一旦按 F2 开启 R1/R2，一条被降级的结论仍会显示“仲裁：保留规则 confirmed / 复核 confirmed”，且 `rule_status=confirmed`、`confidence=0.9`、`needs_human_review=false` 与 `status=uncertain` 互相矛盾。它不止是审计展示问题：下游按 `review_verdict`/`arbitration`/`rule_status` 读会被误导，按“audit 覆盖 100%”验收也不通过。

## 三、focused_review 的实际调用顺序与产出

### 3.1 顺序：它是整个确定性复核/仲裁之后的独立追加

`src/pipeline.py` 的 `_analyze_frame` 顺序（行号为审计基线 `466a2cf`；当前 HEAD `8aaca00` 对应文件无差异）：

1. `EvidenceReviewAgent.run(...)`：360-363（规则型复核；内部可写 `arbitration`）
2. 若 `perception` 带 `arbitration` dict：`arbitrate_findings(...)` 并用结果**替换** `reviewed`：365-381
3. `apply_rules(reviewed, enabled_rules)`：383-397
4. 可选 `evidence_recheck`：403-410
5. `ppe_zoom` 与“检测到护目镜”否决：411-462
6. **最后**才 `reviewed.extend(review_image(...))`：464-467
7. 仅补 `source_image` 后返回：469-471

即：**无论走 `arbitrate_findings` 分支，还是保留 `EvidenceReviewAgent` 内部 `_finalize_rule_arbitration` 的审计，focused 都在所有这些确定性处理之后执行；其输出不经过它们中的任何一个。** 探针为验证最不利分支，强制让 `perception` 提供 `arbitration` dict 以实际跑 `arbitrate_findings`；默认 API 运行若不提供该 dict，则沿用 `EvidenceReviewAgent` 的审计，顺序与结论相同。

### 3.2 focused 命中后的直接构造

`src/focused_review.py`：

- 221-223：`triggers.discard("ppe_missing")`，PPE 被明确排除（因此 `_ppe_status_severity` 的 warning/confirmed 分支在本路径不可达，不能声称 focused 直出 PPE confirmed）。
- 213-225：默认 `triggered` 模式由 `uncertain` 类型/线索触发；`all` 模式可扩到更多类型；对已是 `confirmed`/`warning` 的同类型不重复跑，但**已有 `uncertain` 不会阻止 focused 追加同类型 `confirmed`**。
- 228-230：需要 API key（`SAFETY_FOCUSED_DS_API_KEY` 或 `COMMANDCODE_API_KEY`）才继续。
- 233-242：自建 `OpenAICompatibleVisionLLM` 实例，默认 `base_url=https://api.commandcode.ai/provider/v1`、`model=deepseek/deepseek-v4.1-flash`，均可被环境变量覆盖。
- 244-273：对每类调用模型，用本文件私有 `_hit(...)` / `_reagent_liquid_hit` / `_flammable_storage_hit` 解析并门控；**没有调用 `risk_rules.evaluate_risk`**（只从 `risk_rules` 导入了两个阈值常量，见第 9 行）。
- 283-302：命中且有非空 evidence 后直接构造 `RiskFinding`：

| 字段 | 构造值 | 说明 |
|---|---|---|
| `status` | `"confirmed"`（非 PPE 所有命中） | 不经仲裁/复核升级；`severity="high"`（易燃/洒漏/鼓胀）或 `"medium"`（其余） |
| `confidence` | `0.85` | 与证据强弱/模型置信无关；非 confirmed 分支在本路径不可达 |
| `rule_id` / `rule_ids` | `FOCUSED-DS-<RISK_TYPE大写>`；试剂未标注液体特例 `FOCUSED-DS-REAGENT-UNLABELED-LIQUID` | 不是 `RR-*` 规则 ID；`rule_status` 默认 `""` |
| `evidence` | `"Focused DeepSeek 复核：" + evidence` | 仅一条模型自述 |
| `evidence_chain` | 单元素 `[{"fact":"Focused DeepSeek 复核","source":"commandcode","value": <原始 answer>}]` | 无 facts 来源/框/帧哈希/规则版本；`source` 字面量写死，无法证明独立 |
| `review_verdict` | `status`（即 `"confirmed"`） | 模型自己给自己写结论，不是独立审核 Agent 的复核结果 |
| `arbitration` | 未赋值 → dataclass 默认 `{}` | 无 selected_source/reason/input/review_opinion |
| `needs_human_review` | 默认 `False`；未显式设置 | `human_review_reason`/`human_review_prompt` 也未设置 |

关于“独立来源/人审标记”：源码中没有 `independent`/`independence_group`/`provider`/`model_family`/`reviewer` 等字段或校验；`source="commandcode"` 只是硬编码标签，而真实 `base_url`/`model` 可被覆写，即便与主模型同一 provider/模型族也不会被识别。`review_verdict="confirmed"` 也不等于独立复核或人审。因此结论是：**无独立来源证明、无人工审核标记**。

### 3.3 真实流水线函数的内存复现（合成 fixture）

探针调用真实 `SafetyAnalysisPipeline._analyze_frame`；替身仅用于上游 `PerceptionAgent`/`RiskAnalysisAgent`/`EvidenceReviewAgent`（给合成候选与审核意见）和最终 focused 模型回答。`arbitrate_findings`、`apply_rules`、`review_image` 均为真实函数。**以下是合成输入，不是真实模型在 blind_v1/dev/test 上的结果。**

#### 场景 A：当前默认配置 `evidence_rules=[]`，仅在内存中设 `SAFETY_FOCUSED_DS_REVIEW=triggered`

- 观察到的调用顺序（spy）：`arbitrate_findings`（1 入 → 1 出，仅 `RR-FLAMMABLE-HEAT-001`）→ `apply_rules(enabled=[])`（`counts={}`）→ `focused_review.review_image`（进入时 1 条 `uncertain`；返回新增 1 条）。
- 最终 `reviewed` 有 **2 条同类型** finding：

```json
[
  {
    "risk_type": "flammable_near_heat",
    "status": "uncertain",
    "rule_id": "RR-FLAMMABLE-HEAT-001",
    "arbitration": {"selected_source": "local", "reason": "仅一侧规则候选，保留规则状态并附审核意见"}
  },
  {
    "risk_type": "flammable_near_heat",
    "status": "confirmed",
    "severity": "high",
    "confidence": 0.85,
    "rule_id": "FOCUSED-DS-FLAMMABLE_NEAR_HEAT",
    "rule_status": "",
    "review_verdict": "confirmed",
    "arbitration": {},
    "needs_human_review": false,
    "evidence_chain": [{"fact": "Focused DeepSeek 复核", "source": "commandcode"}]
  }
]
```

- focused 条目未出现在 `arbitration` 输出（输出只有 RR 那条）和 `config.rule_findings` 快照（快照也只有 RR 那条）；`arbitration={}`、`needs_human_review=false`。
- 说明即使 `perception` 的仲裁把 RR 结论压成 `uncertain`，focused 随后仍可把同一风险类型以 `confirmed` 追加进报告；最终集合同时含 `uncertain` 与 `confirmed`。

#### 场景 B：仅在内存中把 `evidence_rules` 改为 `["R1","R2"]`

合成候选证据取 R1 文本 `"酒精灯火焰直接加热烧杯中的液体"`；focused 合成回答的结构化 pair 命中其私有门控（`same_surface=true`、`distance_cm=10`、`protective_barrier=false` 等），而 `evidence` 文本故意设为同一句 R1 文本。这是**为隔离“R1 是否作用于 focused 输出”而构造的边界 fixture，不代表真实模型一定会给出这种自相矛盾的 JSON，也不用于论证该样本应被 R1 降级**。

- 顺序：`arbitrate_findings`（输出 `confirmed`）→ `apply_rules(enabled=["R1","R2"])`（`counts={"R1":1}`，原 RR 条目 `confirmed→uncertain`）→ `focused_review.review_image`（此时看到 `uncertain`，返回新增 1 条 `confirmed`）。
- 原 RR 条目：`status="uncertain"`、`review_verdict="rule_downgraded"`，但 `arbitration.selected_source="local"`、`local_status="confirmed"`、`local_opinion.verdict="approve"`、`reason="仅一侧规则候选，保留规则状态并附审核意见"`，且 `rule_status="confirmed"`；`config.rule_findings` 快照仍 `confirmed`。**R1 已命中却不回写。**
- 新增 focused 条目：`status="confirmed"`、`rule_id="FOCUSED-DS-FLAMMABLE_NEAR_HEAT"`、`arbitration={}`、`evidence="Focused DeepSeek 复核：酒精灯火焰直接加热烧杯中的液体"`。**R1 即使已开启也管不到它——因为 focused 在 `apply_rules` 之后才 append，且自己的 `_hit` 已放行。**

探针还验证了当前默认 `_analyze_frame` 未触发 focused 时，`apply_rules` 实际收到的就是 `[]`；`enabled=()` 与传入 R1/R2 的差异见 §2.2。

### 3.4 对下游报告/指标的影响（静态）

- `models.py:187-202` 将 findings 逐字段 `to_dict()` 落盘，`arbitration={}` 等会原样保留；`summary()`（163-185）把 `confirmed` 计入 `effective`/`by_status`。
- `evaluate.py:43` 把 `confirmed/simulated/analyzed` 计为正向；`load_predictions` 137-140 只要任一 finding 为该类型 `confirmed` 就进 `positive` 集合。故这条被 focused 自授的 `confirmed` 会进入评测阳性与误报/召回统计，而非仅展示层标签。

## 四、测试与复现记录

- 现有相关测试：
  - `tests/test_focused_review.py` + `tests/test_evidence_rules.py`：**77 passed**（0.18s）。但 focused 测试只覆盖 `_hit` 解析、规则 ID/证据字符串等，未断言 `status`/`arbitration`/`needs_human_review`/流水线顺序；证据规则测试不传 `enabled`，未覆盖默认配置 `[]`。
  - `tests/test_risk_rules_integration.py -k 'default_review_runs_without_llm_and_records_arbitration or default_strategy_enables_deterministic_review_and_scheduler or arbitration_uses_rules_chain_and_review_opinion'`：**3 passed**。它们验证“规则复核会写 arbitration”，但没有覆盖之后的 `apply_rules`/focused 回写。
- 只读内存探针：`reports/fusion/focused_review_audit_probe.py`，输出 `reports/fusion/focused_review_audit_probe.json`；0 网络、未导入 `.env`、未读写 blind/dev/test 数据、未修改业务代码或配置。探针在 `finally` 中恢复所有 monkeypatch 与环境变量。
- 复现命令：`.venv/Scripts/python.exe reports/fusion/focused_review_audit_probe.py`
- 工作树说明：新增审计三件为探针 `.py`、结果 `.json`、本报告 `.md`；其余已有未提交改动与本审计无关。

## 五、最小修复建议（按优先级）

### F1（先止血，再谈开启）— BLOCKER

1. **立即**：生产/评测/canary 保持 `SAFETY_FOCUSED_DS_REVIEW` 未设置（off）；若任何部署已注入该变量，先撤销/回滚。当前默认不触发，无需为“止血”改业务代码。
2. **启用前必须改路径**：`focused_review` 不应再构造风险终态。改为输出结构化“第二意见/facts”，由 `risk_rules.evaluate_risk` 判定，再进入 `arbitrate_findings`；只有规则+仲裁可产生 `confirmed`。对第二模型的任何升级：同 provider/同族/无独立凭据时禁止升级，只能 `uncertain` 或交人审；若将来允许异源独立模型升级，必须显式记录独立性依据。
3. **若短期内必须保留该能力**：最小 hotfix 是命中只追加 `uncertain`、`severity="uncertain"`、`needs_human_review=True`、`arbitration` 注明“focused 第二意见，未仲裁”、`review_verdict="second_opinion"` 而不是 `confirmed`；不得直接进报告 `confirmed`。这只是止损，不替代第 2 条。
4. **回归**：新增“focused 合成命中 + 真流水线”测试，断言未获仲裁时不得 `confirmed`、必须带非空 `arbitration` 与明确的人审标记；同源第二意见升级被拦截；`rule_status` 不冒充 `RR-*`。

### F2（先定意图，再对齐三处默认）— BLOCKER（配置/口径）

- 若目标是保留已验证的误报压降（注释与原设计如此）：在 `configs/strategy_current.json:53` 显式写 `"evidence_rules": ["R1", "R2"]`（不要留空依赖 fallback），并加契约测试断言 `_analyze_frame` 实际传入 `("R1","R2")` 且 R1/R2 各降级一条。
- 若团队决策是关闭：保留 `[]` 但将 `pipeline.py:385-386` 的“默认开启”改为“默认关闭，需显式开启”，并记录决策与评测口径；否则任何声称“R1/R2 默认生效”的发布说明都不成立。
- 同期消除 `apply_rules` 默认四规则与流水线两规则的分歧：统一默认值/显式传参，避免单测全绿掩盖流水线实关。

### F3（与 F2 同期做）— 当前非 BLOCKER，启用 R1/R2 后必须修

- 将 `evidence_rules` 放进统一终裁阶段（要么在 `arbitrate_findings` 之前运行并把结果作为候选输入，要么在终裁函数内作为最后一道并生成同一份审计），不再做“仲裁后默默改顶层字段”。
- 若保留当前顺序：`apply_rules` 命中后必须回写 `finding.arbitration`（如记录 `evidence_rule`/`rule_hits`、降级前后状态、终裁来源与理由），同步 `rule_status` 与 `_frame_rule_findings`；建议 `needs_human_review=True` 或按策略明确是否需人审。
- 回归：R1/R2 开启时断言 `status=uncertain` 且 `arbitration` 含规则降级、`selected_source` 不再宣称 `confirmed`；`rule_status`/`confidence`/`needs_human_review`/快照与终态一致。若验收保留“audit 覆盖 100%”，F3 必须与 F2 同批阻断。

### F4（随 F1 一起做）— 非 BLOCKER

- 在 `evidence_chain`/单独 provenance 中记录实际 `provider`、`base_url`、`model`、模型族、凭据组/独立性分组、prompt 版本/哈希、调用时间与失败状态；把 `source` 从硬编码 `"commandcode"` 改为实际值。
- 对未验证独立性的第二意见，禁止升级并明确标记 `independent=false`；若仍产出建议，标 `needs_human_review=true`/非终态，不可把 `review_verdict` 写成 `confirmed`。

## 六、与 orchestration-design 的交叉确认

- `orchestration-design` 的独立只读评估（`reports/fusion/orchestration_model_design.md`，原审计时 HEAD `466a2cf`；现 `8aaca00` 版已补注本探针独立复现）在第 13、15 行指出：focused 直出 `confirmed`（0.85）且绕过规则/仲裁，应停用或改 facts 重入规则；默认 `evidence_rules=[]` 致 R1/R2 实关，降级不回写 arbitration；第 27 行把这两项列为后续独立接活的前置。其证据与本审计的逐行读码、探针结果一致。
- **交叉回执（已收到）**：`orchestration-design` 已读 `focused_review_audit_probe.py/.json`，确认三点均获独立复现：F1 focused 直出 `confirmed/0.85`、`arbitration={}`、`rule_status=""`、单条 `commandcode` 证据链，且 R1 文本仍被追加 confirmed（启用阻断、默认 off 下潜伏）；F2 `strategy:53 []` → `apply_rules(enabled_arg=[])`，R1/R2 实际关闭；F3 `apply_rules` 后 `arbitration` 不回写（默认 `EvidenceReviewAgent` 路径也如此），`rule_status`/`confidence`/`needs_human_review` 与 `uncertain` 矛盾；F4 无 provider/model 族/独立/人审标记。对方同意本报告分层，无修正：F1 为启用前阻断，F2 待 lead 对 intended default 裁决（若本意关闭则降为声明/决策不一致），F3 在修 F2 或 audit 验收口径下为同级 P0，F4 为升级/独立复核路径 P0；其报告已加“focused-review-audit 只读真实管线探针已独立复现”标注。
