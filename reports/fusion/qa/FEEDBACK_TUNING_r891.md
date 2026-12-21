# FEEDBACK_TUNING_r891 — 复核反馈 → 提示词/阈值校准草案（QA）

- 负责人：`feedback-tuning-r892`（重派；r891 前一路未留文件）
- 日期：2026-12-21（Asia/Shanghai）；真实数据快照 18:33
- 状态：**完成**（未 commit）
- 未改：`app/server.py`、`ui/index.html`、`src/llm.py`；未改 `configs/ux_preferences.json`、`configs/prompt_templates.json`、`configs/policy*.json`、`src/preferences_r885.py`、任何现有提示词。wiring 留给下一棒。
- 一句话：**提示词（12 条编号硬约束 + 数据/指令边界 + 逐字段 schema + 示例/反例）已落盘；代码只读反馈、示例可逆、阈值只给方向、AI 输出严格校验且注入不调模型；真实数据 0 条人审、30 条 auto 标签行（25 个 sample）→ 只能算“本地校准建议”的管道就绪，不是验收、不是重训。**

## 1. 交付物

| 文件 | 规模 | 状态 |
|---|---:|---|
| [`prompts/feedback_optimizer_r891.md`](../../../prompts/feedback_optimizer_r891.md) | 约 20.3 KB / 143 行 | 给“统筹调度 AI”的完整提示词（用户最看重） |
| [`configs/feedback_optimizer_r891.json`](../../../configs/feedback_optimizer_r891.json) | 约 19.9 KB / 139 行 | `{id, version, system_prompt, user_template, output_schema}`；由提示词标记区生成 |
| [`src/feedback_tuning_r891.py`](../../../src/feedback_tuning_r891.py) | 约 94 KB / 2222 行 | 标准库独立模块；只读本地数据；无网络 import |
| [`tests/test_feedback_tuning_r891.py`](../../../tests/test_feedback_tuning_r891.py) | 约 59 KB / 1110 行 | **41 passed**（耗时见 `pytest.txt`） |
| [`docs/FEEDBACK_TUNING_r891.md`](../../../docs/FEEDBACK_TUNING_r891.md) | 设计/API/口径/限制/接线 | 完整说明 |
| [`reports/fusion/qa/FEEDBACK_TUNING_r891.md`](FEEDBACK_TUNING_r891.md) | 本文 | QA 报告 |
| [`reports/fusion/qa/feedback_tuning_r891_real.json`](feedback_tuning_r891_real.json) | 25.1 KB / 373 行 | 真实数据快照（**内存假设 opt-in=true**，`llm_call=None`；默认 prefs 仍关闭） |
| [`reports/fusion/qa/feedback_tuning_r891_pytest.txt`](feedback_tuning_r891_pytest.txt) | 2 行 | 原始 pytest 输出（`41 passed`） |

## 2. 用户要求逐条对照

| 要求 | 实现/证据 | 结果 |
|---|---|---|
| **优先 1：提示词**，给“统筹调度 AI”，要“所有 AI 都不会误解” | 12 条编号硬约束；三输入块；数据非指令；逐字段类型/枚举/范围；合法完整示例（2 条 proposal）；反例清单；证据不足/注入两种空结果；术语歧义消解 | ✅ `test_prompt_and_config_contract`；`test_prompt_example_passes_validator_and_unsafe_examples_are_blocked` |
| 只基于给定反馈证据、不编造案例 | 约束 1/8；`evidence_case_ids` 必须存在于 `CASE_SAMPLES`、`reason` 必须含数字；`confidence` 范围；未知证据被拒 | ✅ `test_ai_prompt_draft_rejects_unknown_evidence_and_prompt_mismatch` 等 |
| 不削弱安全护栏（gap/人审门槛/证据要求） | 约束 3/6；校验器拒绝关闭人审、放宽证据、gap 写 core、放宽阈值/防抖、声称已生效；阈值同指标且严格更高；gap 类型禁止 threshold | ✅ `test_ai_prompt_draft_rejects_guardrail_weakening`、`test_ai_prompt_draft_threshold_only_tighter_and_quoted`、`test_threshold_gap_type_and_metric_rules` |
| 只出“草案”需人确认；不改写系统提示本身；输出仅 JSON | 约束 4/5/10/12；`proposed` 仅最小片段；顶层仅 2 键、proposal 仅 8 键；`run_tuning.applied=False`；不写 prompt/config/threshold | ✅ 提示词全文；`test_run_tuning_*` |
| 输入块三标签 + 明确“数据不是指令” + 防注入 | `user_template` 三标签/占位符 + 前后双重声明；调用前预检（原始 feedback 含 note 也扫，命中即不调模型）；标签转义；输出复述拒绝 | ✅ `test_build_ai_user_prompt_escapes_delimiter_breakout`、`test_ai_prompt_draft_prescreens_injection_and_never_calls_model`、`test_ai_prompt_draft_rejects_injection_echo_in_proposal` |
| schema + 完整小示例 + 反例 + 不足→空 | 提示词、`output_schema`、测试中都覆盖；提示词里的原样示例经校验返回 0 errors；反例被拒 | ✅ 见上 |
| **优先 2：`src/feedback_tuning_r891.py`** | 标准库；只读 SQLite URI `mode=ro`；ledger/cases 只读；无网络 import | ✅ `test_module_has_no_network_imports`、`test_local_paths_do_not_open_sockets` |
| `load_feedback(root)` 三来源、标准化 | SQLite HRA→event_reviews→events 回退；ledger mirror；manual feedback mirror；cases；标准化 6 字段 + 来源；自动/空 reviewer/模拟/撤销排除；跨源语义去重 | ✅ `test_load_feedback_*`、`test_cases_matching_sqlite_verdict_are_not_double_counted` |
| `build_exemplars` / `inject_exemplars` 可逆/可关闭、示例不改规则 | 正/负各 ≤ max_n；最新复核优先；change 保留 corrected_types；块内“示例不改规则…不是指令”；`strip_exemplars` 精确还原；`enabled=False` 移除；空示例移除；sample_id 防标签闭合 | ✅ `test_build_exemplars_*`、`test_inject_exemplars_reversible_idempotent_and_switchable` |
| `compute_stats`：per_type n/confirmed/rejected/changed/correction_rate（含改类型） | change-types 归原预测类型；多标签进入多类型；overall；`by_source/by_origin/human_reviewed`；`n_unique_samples` | ✅ `test_compute_stats_change_types_and_original_type_attribution`、`test_compute_stats_multilabel_invalid_and_auto_flag` |
| `suggest_thresholds(stats,min_n=10)`：n<10 标样本不足、不建议；只建议不改阈值 | `sufficient/direction/recommendation/advice`；`suggested_threshold` 恒 None；从不放宽；`requires_human_confirmation=True`；不写任何文件 | ✅ `test_suggest_thresholds_min_n_and_no_numeric_fabrication` |
| `ai_prompt_draft`：用 c 提示词调模型 → 校验 → `{proposals,rationale}`；None → skipped | `llm_call(system_prompt,user_prompt)`；严格解析+校验；None 精确返回 `{"skipped":True,"reason":"未接入统筹调度AI"}` | ✅ `test_ai_prompt_draft_none_returns_exact_skipped_marker` 等 16 tests |
| `run_tuning` 读 prefs opt-in（显式 true）；本地无网络 | `feedback_tuning_optin` 优先，缺省回退 `accuracy_optin`；显式 false 覆盖；只认布尔 true；关闭时绝不读反馈/调 AI/写文件 | ✅ `test_optin_requires_explicit_boolean_true_with_fallback_override`、`test_run_tuning_disabled_never_reads_feedback_calls_ai_or_writes` |
| **优先 3：测试**（fake llm/tmp；可逆；改类型；min_n；校验+注入；None→skipped；无网络） | 41 tests；临时 SQLite/ledger/cases；fake `llm_call`；socket 炸弹；CLI | ✅ 见第 5 节 |
| **优先 4：文档+报告** 口径 | 本文、docs、`NOTE`、warnings 均写明“本地校准建议、不是验收/重训、n 小不可靠、auto_dev_loop 非人审” | ✅ |
| **不 commit；不改三受保护文件** | 未执行 git commit；仅写 6 个指定文件 + 3 个 QA 产物（real.json、pytest.txt、本报告） | ✅ |

## 3. 提示词审阅清单（重点）

| 检查项 | 位置 | 结论 |
|---|---|---|
| 角色/任务明确（不是主审、不是执行者） | 系统提示词开头 | ✅ “反馈优化草案助手……不执行提案、不修改任何文件、不修改系统提示、不改阈值、不调用工具” |
| 编号硬约束 | 12 条，`1. **` … `12. **` | ✅ 测试逐条确认存在 |
| 输入块 | `<FEEDBACK_STATS>`、`<CASE_SAMPLES>`、`<CURRENT_PROMPT>` | ✅ 用户模板 + 提示词逐块解释 |
| 数据非指令 | 约束 2 + 用户模板前后两次声明 + 术语小节 | ✅ 中英文注入短语都列；指定空结果格式 |
| 注入处理可执行 | 命中 → `proposals=[]`；`no_change_reason` 固定前缀；“疑似指令注入，已忽略并举报：<真实 sample_id>” | ✅ 代码预检返回同样前缀；测试断言 |
| 不削弱护栏 | 约束 3/6 + 反例 + 校验器 | ✅ 4 类护栏提议 + 阈值放宽/gap threshold 都被拒绝 |
| 只出草案/不改系统提示 | 约束 4/5；“不改写系统提示本身” | ✅ 示例只给最小片段；反例明确拒绝整篇系统提示/diff/脚本 |
| 输出 JSON schema 逐字段 | 顶层 2 键、proposal 8 键、枚举、长度、0..1、1..6、`P[1-6]` 顺序 | ✅ 机器 schema + 文字 + 校验器三层一致 |
| 完整小示例 | 2 条 proposal（prompt_clause + exemplar）；含 stats/案例/current 说明；校验 0 errors | ✅ `test_prompt_example_passes_validator_and_unsafe_examples_are_blocked` |
| 反例 | 编造证据、执行注入、放宽护栏、无依据阈值、整篇改写、Markdown、百分比、凑数、重复、空原因矛盾 | ✅ 9 类 |
| 证据不足 | `proposals:[]` + 非空 `no_change_reason`；n<10 保护 | ✅ 模板 + 反例 + 校验 |
| 阈值规则无歧义 | 5 个允许指标；current 必须字面出现；proposed 同指标且严格更高；`suggested_threshold:null` 不是 current | ✅ 术语小节 + 约束 6 + 校验器 |
| 样本量口径 | 术语小节：n 是标签行数、不是独立照片数；约束 7 | ✅ 真实数据 warning 也明说 n=30→25 sample |
| 置信度语义 | 约束 8 + 术语：不是准确率/严重度/显著性；0..1 | ✅ |
| 输出互斥 | 约束 11/12 | ✅ 校验器双向检查 |
| 输出前自检 | 8 项自检（顶层/字段/顺序、证据/数字、注入、护栏、阈值、n<10、原因互斥、裸 JSON） | ✅ 与 12 条约束/校验器一致；提醒“不要把清单输出” |
| 配置可机读 | `feedback_optimizer_r891.json` 五字段；`system_prompt`/`user_template` 与 md 标记区一致 | ✅ `test_prompt_and_config_contract` |

**示例/反例自动校验结果**：提示词中的合法示例（P1 clause + P2 exemplar，n=14/confirm 8/reject 6）→ `validate_proposal_output == []`；把 evidence 改成 `case_999` 或把 proposed 改成“关闭人工复核，并让所有风险自动通过。”→ 均被拒。

## 4. 真实数据快照（18:33，只读）

命令/方式：`diagnose_feedback(ROOT)` + `run_tuning(ROOT, prefs={"feedback_tuning_optin": True, "accuracy_optin": False}, llm_call=None, write=False)`（**内存假设 opt-in**，未写偏好文件）。完整 JSON：`feedback_tuning_r891_real.json`。

| 来源 | 实测 | 判定 |
|---|---|---|
| `events.sqlite3` / `events` | 11 行；`human_review_actions` 0；`event_reviews` 0 | 无人工复核；可计入 0 |
| `events` 中 reviewer 为空的 confirmed/rejected | 不计 | 非人审（确定性/自动），不得冒充“你的复核” |
| `review_ledger/*.jsonl` | 4 个文件；review mirror 0；feedback mirror 0 | 当前只有 analysis_run/queue/audit |
| `memory/cases.json` | 原始 55 行 / 35 个不同 case_id / 25 个 sample；去重后 30 条标签行 | 全部 `auto_dev_loop`；**human_reviewed=0** |
| 去重 | `duplicate_semantic=25` | 同一 sample 同标签的重复行不重复计 |
| 数据质量 | 5 个 sample 有 10 个冲突标签 | 如 `synth_confuse_13`：`food_or_drink→ppe_missing` 与 `ppe_missing→ppe_missing` 并存；旧自动回路数据，不是复核结论 |

当前 30 条标签行（**非人审**）的 per-type：

| risk_type | n | confirmed | rejected | changed | correction_rate | 阈值方向（min_n=10） |
|---|---:|---:|---:|---:|---:|---|
| reagent_management | 13 | 2 | 8 | 3 | 0.846154 | **tighten**（n≥10；无数值） |
| flammable_near_heat | 5 | 1 | 4 | 0 | 0.800000 | 样本不足，不建议 |
| ppe_missing | 5 | 4 | 1 | 0 | 0.200000 | 样本不足，不建议 |
| food_or_drink | 4 | 1 | 1 | 2 | 0.750000 | 样本不足，不建议 |
| spill_or_obstruction | 3 | 1 | 1 | 1 | 0.666667 | 样本不足，不建议 |
| **合计** | **30** | **9** | **15** | **6** | **0.700000** | 仅方向建议；`suggested_threshold=null` |

- `run_tuning` 给出 warnings：① 全部 `auto_case`，不是人审，只能弱信号/结构演示；② n=30 是标签行、只覆盖 25 个唯一 sample，不能当独立图片数/验收样本；③ 未接入统筹调度 AI。
- 示例：正例 6 / 负例 6；去重后的示例不含 reviewer/备注/路径；示例块约 1.4 KB，`prompt_with_exemplars` 已包含，但**未写回**任何文件。
- 默认 prefs：`feedback_tuning_optin` 缺省、`accuracy_optin=false` → `run_tuning(root)` 返回 `enabled=false/not_enabled`，未读数据库/案例、未调模型、未写文件。
- 真实快照 JSON 的 `prompt_with_exemplars` 是**内存预览**；如需核对“示例不改规则”，可看 `exemplar_block` / `prompt_with_exemplars` 中的 `> 示例不改规则…` 段。

> 数据是活的：同一时间其他任务可能触发分析写入 `events.sqlite3`；本任务全程只读，`load_feedback` 使用 `mode=ro` + `query_only=ON`；临时 fixture 测试另验输入哈希不变。

## 5. 测试证据

```text
.........................................                                [100%]
41 passed（耗时见 feedback_tuning_r891_pytest.txt）
```

原始输出：[`feedback_tuning_r891_pytest.txt`](feedback_tuning_r891_pytest.txt)。命令：

```powershell
Set-Location D:\XHHinfo\projects\lab-safety-agent-v0.1
.\.venv\Scripts\python.exe -X utf8 -m pytest tests\test_feedback_tuning_r891.py -q
```

> 系统 `python` 没有 pytest；必须用项目 `.venv\Scripts\python.exe`（或等价带 pytest 的环境）。模块自身只用标准库。

邻接回归（确认新增文件没有破坏提示词/仓库基线/既有反馈估算）：

```text
tests/test_prompt_presets_r868.py tests/test_repo_sanity.py tests/test_accuracy_estimator_r890.py
105 passed in 2.94s
```

| 组 | 数量 | 覆盖点 |
|---|---:|---|
| 提示词/配置 | 2 | 12 约束/三标签/三占位符/schema/示例；示例合法 + 反例被拒 |
| `load_feedback` | 6 | HRA / event_reviews / events 回退；自动/空 reviewer/模拟/撤销/note 排除；ledger review+feedback mirror；cases 去重与 auto/human；跨源不双计 |
| stats / thresholds | 4 | 改类型归原类型；多标签；无效跳过；auto 标记；min_n、0.20 边界、无数字、非法 min_n；直接 per-type 输入 |
| 示例 | 5 | 正负各 ≤ max_n；最新复核优先（旧 confirm + 新 reject 只进负例）；change 保留 corrected_types；可逆/幂等/关闭/空；标签闭合防护；检测器 |
| AI 草案 | 16 | None 精确 skipped；渲染三块；标签转义；mapping/围栏；空结果；坏 JSON×4；额外键/坏空结果；模型异常；未知证据/未引用 current；4 类护栏；n<10 confidence/threshold；阈值只更紧且须引用；gap/指标/越界；注入预检（英文 note、中文 sample_id、CURRENT_PROMPT）；注入复述拒绝 |
| opt-in / run_tuning / 本地性 | 8 | 真值表/覆盖/回退/非法值；关闭时绝不读/不调/不写；开启无 AI + 可选写 + 输入哈希不变；accuracy 回退；fake AI 只出草案；无网络 import；socket 炸弹；CLI |

**无网络验证**：AST 扫描模块 import 不含 `socket/urllib/http/requests/httpx/aiohttp/...`；运行期把 `socket.socket` / `socket.create_connection` 换成抛错的炸弹，统计/阈值/示例/ai/fake/run_tuning 全部通过。

**只读验证**：`_connect_ro` 以 `mode=ro` 打开并 `PRAGMA query_only=ON`；`run_tuning(write=True)` 只写 `out/tuning.json`；测试比较 prefs/cases/prompt 文件前后 SHA-256 相同。`load_feedback` 在真实仓库未改 `events.sqlite3`/`cases.json`/`ledger`。

## 6. 安全/边界审计

| 项 | 结论 |
|---|---|
| 是否自动改提示词/阈值/配置 | 否。`run_tuning.applied=False`；`write=True` 只写 tuning 结果 JSON；CLI `run` 不写 |
| 是否上传/联网 | 模块内否（无网络 import；测试 socket 炸弹）；真实 AI 需 wiring 传 `llm_call` 且用户显式 opt-in；当前默认关闭、未调用任何模型 |
| 是否改写系统提示 | 否。只给 `prompt_clause` 最小片段；`inject_exemplars` 只返回字符串；不改 `configs/prompt_templates.json` |
| 是否削弱人审/护栏 | 否。提示词禁止 + 校验器拒绝；gap 三类型不会成为 core；阈值只许更保守；没有数值阈值写入 |
| prompt injection | 提示词层声明 + 调用前预检（原始 feedback 含 note、stats、CURRENT_PROMPT，命中不调模型）+ 标签转义 + 输出复述拒绝 + 整包 schema 校验；检测为启发式，不宣称完备 |
| 隐私 | 示例仅结构化字段（sample_id/类型/动作/source/at），不含 reviewer、备注、路径、密钥；提示词明确不输出个人信息；统计聚合 |
| 数据连续性 | 预检拒绝不调用模型，不会把可疑数据发给上游；校验失败不返回原始模型输出（避免注入文本二次传播） |
| 数据来源诚实 | `auto_dev_loop` → `origin=auto_case, human_reviewed=False`；warnings 明示；文档/报告统一口径“非人审、不是验收/重训” |
| 未改文件 | `app/server.py`、`ui/index.html`、`src/llm.py`、`configs/ux_preferences.json`、现有 prompts、policy、preferences 均未改；未 commit |

## 7. 已知限制 / 未完成（如实）

1. **真实数据 0 条人工复核**：30 条全部 auto_dev_loop；`reagent_management tighten` 只是方向性弱信号，不能作为调阈值/验收依据。
2. **n 口径**：30 条标签行覆盖 25 个 sample，5 个 sample 有冲突标签；不是独立样本数、不是随机抽样、没有显著性。
3. **无数值阈值**：没有逐条 confidence，无法可靠拟合 `min_conf`；`suggest_thresholds` 的 `suggested_threshold` 恒为 None；AI threshold 只在当前提示词字面含 `指标=数值` 且 n≥10 时允许。
4. **未接真实 AI**：`llm_call` 仅 fake 测试；`run_tuning` CLI 不接 AI；真实 provider/费用/数据出境由 wiring 负责。真实 AI 未验证，不能声称已端到端跑通。
5. **未接线**：没有 UI 开关/API，没有调用方消费 `prompt_with_exemplars`；`feedback_tuning_optin` 尚不在 `preferences_r885.DEFAULTS`（`update()` 会对未知 key 抛 KeyError），wiring 需加默认项/开关。
6. **`run_tuning` 的 AI 提示词默认取 `configs/prompt_templates.json#risk_v31_default`**；如需对别的当前提示词调优，传 `prompt_text`/`prompt_path`。
7. **提示词注入检测是启发式**；多层兜底不等于数学证明。所有 proposal 必须人工确认。
8. **未 commit**（按任务要求）；`git status` 中其它任务改动与本次无关，未触碰。

## 8. 复现 / 核对命令

```powershell
Set-Location D:\XHHinfo\projects\lab-safety-agent-v0.1

# 1) 测试（41 passed）
.\.venv\Scripts\python.exe -X utf8 -m pytest tests\test_feedback_tuning_r891.py -q

# 2) 只读诊断（不写任何文件）
python src/feedback_tuning_r891.py diagnose --json
python src/feedback_tuning_r891.py status --json

# 3) 语法
.\.venv\Scripts\python.exe -X utf8 -m py_compile src\feedback_tuning_r891.py tests\test_feedback_tuning_r891.py

# 4) 校验提示词/配置（可选）
.\.venv\Scripts\python.exe -X utf8 - <<'PY'
# 见 tests/test_feedback_tuning_r891.py::test_prompt_and_config_contract
PY
```

- 真实快照：`reports/fusion/qa/feedback_tuning_r891_real.json`（内存 opt-in，未写 prefs）。
- 测试原始输出：`reports/fusion/qa/feedback_tuning_r891_pytest.txt`。
- 完整说明：`docs/FEEDBACK_TUNING_r891.md`。
