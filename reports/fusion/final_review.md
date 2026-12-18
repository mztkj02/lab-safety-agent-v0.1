# 1211noon-opt HEAD 融合终审（只读）

- 审查对象：分支 `1211noon-opt`，HEAD `d74605d314c23cb9f710a9c0f6440e71656b3407`（`Wire optional teammate risk forecast fusion with rollback switch`，2026-12-18 12:05:27 +0800）。
- 审查范围：`d74605d`；融合提交 `4306328` 相对第一父 `ab60901` 的代码/文档变化；`reports/fusion/FUSION_STATUS.md`、根 README、`reports/ITERATION_REPORT.md`、`reports/release/*`。
- 审查时间：2026-12-18 12:21–12:26 +08:00。
- 边界：只读；未改代码；未跑 GPU、未调 API、未重跑 blind_v1。只做了离线全量 pytest、一次 mock 流程的开关复现、release verifier，以及 git 引用/文件核对。
- 结论：**默认关闭路径的回归数属实，但不能把当前 HEAD 宣称为“风险预测融合已验收”。** 813 的承诺只覆盖默认关闭路径；打开开关有安全语义错误；README/ITERATION_REPORT 把未合入的 v0.13 核心规则成绩写成了本轮成果；release 文档不是 HEAD 的一部分且哈希校验失败。整体安全验收仍是 NO-GO（release 文档自己也这样说）。

## 裁决表

| ID | 级别 | 结论 |
|---|---|---|
| B1 | **BLOCKER** | README「队友迭代成果」+ `ITERATION_REPORT.md` 把只在 `origin/1211noon` v0.13 核心上测得的 0.891/FPR 0.080 当作本轮可引用的详细报告；HEAD 的规则/提示词/策略不是 v0.13，不能据此宣称融合后的验收成绩 |
| B2 | **BLOCKER** | 发布文档只存在于未跟踪工作树，不在 HEAD；内容停在 `fb4c4d3`，说 776 passed；实跑 `verify_release.py` **FAIL，13 项哈希不符**。不能作为 HEAD 的发布证据 |
| B3 | **BLOCKER（仅启用 `RISK_FORECAST_ENABLED` 时）** | 开关在 mock 模式把 `simulated` 候选风险当成 `rule_confirmed`，写出 `predicted_risks=[ppe_missing]`、`overall_level=high`；同一结果模型原始 `probabilities.ppe_missing=0.1172`，却被展示为 0.85 |
| M1 | **MUST-FIX** | 813 passed / 2 xfailed 实测可复现，但 813 是**默认关闭**开关的回归；tests 中没有任何 `RISK_FORECAST_ENABLED` / `risk_forecast_error` 用例，新增接线没有测试，也没有随提交保存原始日志 |
| M2 | **MUST-FIX** | 开关结果只写 `report.config["risk_forecast"]`；模型已有的顶层 `report.risk_forecast` 始终是 `{}`，Markdown 不渲染。下游按 schema 读顶层字段会静默拿不到预测，和 `ITERATION_REPORT` 的“JSON/MD 均带风险预测块”不符 |
| M3 | **MUST-FIX（低，备份）** | `candidate-v0.13` 标签与 `backup/teammate-v0.13-core` 分支指向正确（均为 30c1e9e），但都只在本地；远端没有这两个标签/分支。候选提交内容仍安全地由远端 `1211noon` 分支和合并父保存，不会丢对象 |

## BLOCKER 详情

### B1 — v0.13 的成绩不是当前 HEAD 的成绩

**位置**

- `README.md:20-24` 新增「队友迭代成果（…已并入模块/证据，核心规则保持当前分支）」，列出“43 样本 test Macro F1 0.321 → 0.891、FPR 0.440 → 0.080、Miss 0.186 → 0.023”，并在 `:24` 指向 `reports/ITERATION_REPORT.md` 作为“详细报告”。
- `reports/ITERATION_REPORT.md:3-5` 说迭代产物是策略 v0.13（`configs/strategy_current.json`）；`:67` 说 pipeline 已接入且每份报告 JSON/MD 均带“风险预测”块；`:80` 说 `configs/strategy_current.json` 已从 v0.9-rules-fast 升到 v0.13；`:187` 列出 v0.13 改了 `src/risk_rules.py`、`src/agents.py`、`src/pipeline.py`、`src/models.py`、`configs/strategy_current.json`。
- 这些文件都在 HEAD 树里，README 又把该报告当作本轮融合的“详细报告”。

**HEAD 的事实**

- 当前 `configs/strategy_current.json` 的 `version` 是 **`v0.9-rules-fast`**（不是 v0.13）。
- `git diff --quiet ab60901 HEAD -- src/risk_rules.py src/agents.py configs/strategy_current.json` 退出码为 0：融合明确保留了 A 的三个核心文件，没有 v0.13 的规则/提示词/策略。
- `30c1e9e:configs/strategy_current.json` 是 `v0.13`，且候选相对其基线改了 `src/risk_rules.py`、`src/agents.py`、`src/pipeline.py` 等。
- 证据本身也表明是候选流水线产物：`reports/iter_v13_1218/multi/` 的 43 份 JSON 都有**非空顶层** `risk_forecast`，`config` 里没有 `risk_forecast`；而当前 HEAD 的接线只写 `config.risk_forecast`，不填顶层。这批证据不是用 HEAD 的代码路径产生的。

**为什么是 BLOCKER**

README 第一条虽然写了“`origin/1211noon` 的 v0.13 报告”，但标题“已并入模块/证据”和“详细报告：ITERATION_REPORT”紧挨着，而 ITERATION_REPORT 直接断言 v0.13 是当前策略、规则和提示词已按 v0.13 改过。读者会把 0.891 当作融合后 HEAD 的端到端验收成绩。实际上 v0.13 的收益来自**没有合入**的规则和提示词改造；没有在 HEAD 上复测过，不能计入 HEAD 的验收，也不能作为发布页面的成绩。

**最小修复**

- 给 `README.md:20-24`、`reports/ITERATION_REPORT.md` 顶部加明确声明：这是 `origin/1211noon@30c1e9e` 的候选分支报告；本 HEAD 仅并入 `risk_forecast/calibration/evolution_v2` 等新模块和证据，**核心规则/提示词/策略未采用 v0.13，0.891/FPR 0.080 未在本 HEAD 复测，不是 HEAD 验收结果**。
- 或者真的逐特性移植 v0.13 规则/提示词并重新评测，再更新文档；在那之前不要把它作为本轮“详细报告/迭代产物”。

### B2 — release 文档不在 HEAD 且是旧快照，verifier 实跑失败

**位置/证据**

- `git ls-files reports/release | Measure-Object` → **0 个文件**；`git cat-file -e HEAD:reports/release/README_RELEASE.md` → exit 128（HEAD 没有该路径）。整个 `reports/release/` 在当前工作树是 untracked，`README.md:18` 在 HEAD 中却链接到它。
- `reports/release/README_RELEASE.md:7-8` 记录源码提交 **`fb4c4d398fb206045d1f785bdc2375b23b0f959a`**、dirty tree；`HEAD d74605d` 比它多 **7 个提交**（`git rev-list --count fb4c4d3..HEAD` = 7）。
- `reports/release/README_RELEASE.md:33`、`ACCEPTANCE_SUMMARY.md:72`、`DELIVERY_CHECKLIST.md:41` 仍写 **776 passed / 2 xfailed**；`reports/fusion/FUSION_STATUS.md:6` 写 **813 passed / 2 xfailed**。FUSION_STATUS 一侧的数字我重跑证实了（见 M1），所以 release 文档至少旧了一轮回归。
- 实跑 `.\.venv\Scripts\python.exe reports\release\verify_release.py` → **exit 1**，`checked_files=72`，`hash_verification=FAIL`，13 项哈希不符：
  `build_release_manifest.py`、`DELIVERY_CHECKLIST.md`、`DEPENDENCIES.md`、`evidence/INDEX.md`、`evidence/snapshots/acceptance_status.20261218.md`、`GUI_AND_TEAM_CHAT.md`、`README_RELEASE.md`、`ROLLBACK.md`、`RUN_COMMANDS.md`、`verify_release.py`、`configs/strategy_current.json`、`requirements-streaming.txt`，以及 evidence 中的同名 acceptance_status 文件。
- release manifest 的 `overall_acceptance_passed=false`、`release_decision=NO-GO`、blind_v1 FAIL 表述一致且诚实；但 manifest 的 `source.commit` 是旧的 `fb4c4d3`，不是 HEAD。

**影响**

按 ROLLBACK/README_RELEASE 的说明，release 目录原本就是要交付的证据视图；现在它既不属于 HEAD，自身哈希清单又与磁盘不一致。用当前目录做发布验收会引用到旧提交和旧测试数；新 HEAD 的融合结果没有任何被验证过的 release 记录。

**最小修复**

1. 先冻结 HEAD（或新的提交），再在冻结构建上重建 `reports/release/` 的 manifest、SHA256SUMS、zip/checksum，复跑 verifier 到 PASS，并把 release 文档纳入提交。
2. 把 `源码提交`、回归数（776 → 813，注明是默认关闭开关的离线回归）、盲测结论和日期统一更新到当前提交；保留 NO-GO / blind_v1 FAIL / T11 未完成。
3. 如果暂时不重建，至少在文档顶部明确标成“合并前旧快照，仅作历史记录，不代表 HEAD”，并且不要让 HEAD 的 README 把不存在于 HEAD 的路径当发布说明。

### B3 — 开关一旦启用，会把 mock 候选风险称为 `rule_confirmed` 并抬成 high

**位置**

- `src/pipeline.py:254-260`：只要 `RISK_FORECAST_ENABLED` 为 1/true/on/yes，就对 `report.to_dict()` 调用 `RiskForecaster.load(...).forecast(...)`，**没有排除 mock 模式**。
- `src/risk_forecast.py:302-320` 的 `_rule_confirmed_types`：除了从 `risk_facts` 重新 `evaluate_risk`（302-313），还把**最终 `report["findings"]` 中所有 status ∈ {`confirmed`,`warning`,`simulated`,`analyzed`} 的类型**追加进 `rule_confirmed`（314-319）。
- `mock` 模式的发现按 `agents.py:1778/1817` 是 `simulated`，所以命中第 318 行的集合。`risk_forecast.forecast` 又在 401-407 把这些 `rule_confirmed` 的概率抬到至少 0.85，并把它们并入 `predicted_risks`（416 行起）。

**可复现实例（2026-12-18 12:24，临时目录，未写仓库）**

设置 `RISK_FORECAST_ENABLED=1`，用现有 `test_pipeline_end_to_end_mock` 的流程（`force_mock=True`、输入 `data/dev/ppe_example.jpg`）生成报告，实际得到：

```text
mode=mock
findings = [(ppe_missing, simulated)]
config.risk_forecast_error = None   # 没有报错，是“成功”地给出错误语义
config.risk_forecast.rule_confirmed = ['ppe_missing']
config.risk_forecast.predicted_risks = ['ppe_missing']
config.risk_forecast.overall_level = 'high'
config.risk_forecast.overall_score = 0.85
config.risk_forecast.probabilities.ppe_missing = 0.1172
config.risk_forecast.top_risks[0] = {'risk_type': 'ppe_missing', 'probability': 0.85}
顶层 report.risk_forecast = {}
```

**影响**

README / `models.py:144` 都写明“mock 模式不构成真实识别结论”“模拟结果绝不能标记为 confirmed”。打开可选开关后，模型原本只给 PPE 0.1172 的低概率，却因为把 `simulated` 误读为“规则 confirmed”而输出 `predicted_risks` 和 high。任何展示层/下游若只看 `predicted_risks`、`rule_confirmed` 或 `overall_level`，就会把演示数据当确定风险。这不是“失败被 try/except 捕获”的问题，是成功返回了错误的安全语义。

同一函数还把所有非 mock 的 LLM/VLM `confirmed` finding 也归入 `rule_confirmed`（调用点不检查 `rule_id`/规则来源），因此 `rule_confirmed` 这个名字本身不保证是真规则结论。

**最小修复**

- 让真正的规则结论只来自确定性的规则事实或可审计的 rule-derived 标记；不要把 `report["findings"]` 中 LLM/mock 来源的 `confirmed/warning/simulated/analyzed` 一律加入 `rule_confirmed`。至少先排除 `simulated`/`analyzed`，并在 `pipeline.py` 开关入口显式跳过 `report.mode == "mock"` / `self.llm.is_simulated`。
- 给上述 mock 流程加一条开关开启的回归测试，断言 `rule_confirmed` 不含 `simulated` 型 finding、`predicted_risks` 不抬升模拟结论。

## MUST-FIX 详情

### M1 — 813 是真的，但它不是 optional 接线的测试证明

**实测**

在 2026-12-18 12:23 左右、当前工作树、未设置 `RISK_FORECAST_ENABLED`：

```text
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
813 passed, 2 xfailed, 3 warnings in 32.89s
```

pytest 收集到 815 项，与 813 passed + 2 xfailed 相符；3 个 warning 都是 `src/calibration.py:134` 的 numpy `trapz` DeprecationWarning。`src/`、`tests/`、`configs/` 相对 HEAD 无 tracked diff（工作树脏主要来自报告/未跟踪物），所以该数字可以支持 `FUSION_STATUS.md:6` 对**默认路径**的陈述。

**但**

- `tests/` 中没有任何文件引用 `RISK_FORECAST_ENABLED` 或 `risk_forecast_error`；`test_iter_forecast_evolution.py` 只直接测 `risk_forecast`/`calibration` 的模型内部函数（10 个用例），**没有**经过 `pipeline.py:254-260` 的 env 开关、失败降级、落盘和 mock 分支。
- `FUSION_STATUS.md` 只有一行结论，没有命令、环境、耗时、提交号，也没有随提交保存原始 pytest 日志；事后复测可以重现数字，但仓库本身不能证明这次数字来自哪个快照。
- 813 没有覆盖 B3；所以“当前回归 813 passed / 2 xfailed”不能被读成“optional fusion 已通过回归”。release 文档仍写 776，二者未同步。

**最小修复**

补 `RISK_FORECAST_ENABLED` 的集成测试并复跑全量：默认 unset/`0` 不新增 `config.risk_forecast`；`1` 时 `config.risk_forecast` 存在且 JSON 可序列化；forecast 抛异常时原字段不变、仅加 `config.risk_forecast_error`；mock 不把 `simulated` 抬成 high；再把带 commit/命令/时间的原始日志归档，并同步所有文档中的数字。

### M2 — 预测被写到 `config` 影子位，顶层 schema 字段仍是空的

**位置/实测**

- 融合提交给 `AnalysisReport` 增加了顶层 `risk_forecast: Dict[...]`（`src/models.py:140-142`），并把它放进 `to_dict()`（`:201`）。
- 但 `src/pipeline.py:258` 只写 `report.config["risk_forecast"]`；没有给 `report.risk_forecast` 赋值。Markdown 渲染（`pipeline.py:794` 起，全文没有任何 forecast/风险预测段）也不会显示它。
- 上述 12:24 的启用开关运行中：保存的 JSON `config.risk_forecast` 非空且含 9 个字段，`risk_forecast` 顶层仍是 `{}`。未启用时顶层同样是 `{}`。
- `reports/ITERATION_REPORT.md:67` 声称“每份报告 JSON/MD 均带‘风险预测’块”，这只对候选分支的 pipeline 成立；当前 HEAD 不成立。`FUSION_STATUS.md:5` 倒是如实写了写 `config`，但把预测藏进 `config` 不是 `AnalysisReport` 的设计位置，也没有给调用方任何明确契约。

**影响**

如果产品/评测按 `report.risk_forecast`（模型字段或 v0.13 格式）读取，会得到空字典并把它当成“无预测”；只有知道去翻 `config` 的代码才拿得到。对人看的报告也没有预测块，因此“fusion landed”最多是模块落盘，不是可用的展示/接口。

**最小修复**

把结果赋给 `report.risk_forecast`（若为兼容旧证据也在 config 留一份则明确说明），补 Markdown 渲染或明确标注 opt-in 只在 JSON 的哪个字段；同步修 `ITERATION_REPORT.md:67` 或把它标成候选分支行为。加一条断言顶层字段非空的开关测试。

### M3 — 候选核心备份引用正确，但仅本地存在

**已核对**

- `git for-each-ref`：`refs/tags/candidate-v0.13` 与 `refs/heads/backup/teammate-v0.13-core` 都是 **30c1e9ec5bc6033b97b2034e0f4843e795d6a836**，与本地 `origin/1211noon`、远端 `git ls-remote origin refs/heads/1211noon` 完全一致；提交时间 2026-12-18 11:13:15 +0800，早于合并提交 `4306328`。所以“候选核心备份标签指向合并前的 v0.13 核心”这个说法**内容上正确**。
- `candidate-v0.13` 是 lightweight tag（`git cat-file -t` = commit），本地分支 `fusion-v013-plus` = 4306328、`backup/pre-teammate-merge-20261218` = ab60901 也在。
- 但 `git ls-remote origin` 只列出 `1211noon`(30c1e9e)、`1211noon-opt`(d74605d)、`main`，**没有** `refs/tags/candidate-v0.13`、`refs/heads/backup/teammate-v0.13-core`、`refs/heads/fusion-v013-plus`。这些名字只在本机 `.git` 里。
- 附带观察：本地 `origin/1211noon-opt` 仍指 fb4c4d3（旧的 remote-tracking ref），实际远端 `1211noon-opt` 是 d74605d；不要拿本地 tracking ref 当作远端状态，release 文档的旧 commit 很可能也与此有关。

**影响/最小修复**

候选提交对象不会丢（已是远端 `1211noon` 的 tip，也是 d74605d 的合并父），但“backup 标签”作为共享/可恢复的名字并不存在，换机器或远端分支移动后就找不到。建议把 `candidate-v0.13` 和备份分支 push 到 origin 并用 `git ls-remote` 验证；如果刻意只留本地，就在 `FUSION_STATUS` 写明“仅本地，远端仍可在 1211noon@30c1e9e 找到”。

## 对关键询问的直接回答

- **`RISK_FORECAST_ENABLED` 是否安全默认关闭？** 代码上默认 unset 时不会执行（值集合仅 `1/true/on/yes`），`report.config` 不产生 forecast/error 键，原主流程数值不变；这一点与 `FUSION_STATUS` 一致。**但启用后不正确**：见 B3；且把预测写在了 `config` 影子位而顶层字段空，见 M2。
- **候选核心 backup 标签是否正确？** 指向正确（30c1e9e = origin/1211noon，早于合并），但标签/分支未推到远端；见 M3。
- **813 tests 承诺是否兑现？** 默认开关关闭时，当前工作树实测 **813 passed, 2 xfailed, 3 warnings, 32.89s**，与 `FUSION_STATUS.md:6` 一致；但 813 是旧回归总数，不含任何新开关测试，不能作为 optional fusion 的验收证据；release 文档中的 776 已过时。见 M1/B2。
- **release 文档是否一致、是否夸大？** release 主文档对总体验收很克制：明确写 **NO-GO、blind_v1 FAIL、approved=false、T11 未完成、传感器 unavailable**，这部分没有吹成整体通过。**但**它们不在 HEAD、停在旧提交且 verifier 13 项失败；新 README/ITERATION_REPORT 把候选 v0.13 的 0.891 等指标当成本轮详细成果，构成验收口径夸大（B1/B2）。

## 未验证 / 边界

- 未重跑 v0.13 的 43 样本 API 评测，也没有复跑 blind_v1（按要求不跑 API 全量）；0.891、FPR 0.080 是候选报告里的历史数字，本审只核对它们**不属于 HEAD 当前核心**，不对数字本身背书。
- 未重跑“直接替换导致 123 个测试失败”的历史说法。
- 未跑 GPU、未做 streaming/真实模型端到端；只跑了离线全量 pytest 和一次 mock pipeline 开关复现。
- 本报告是本次审查唯一写入的文件；pytest 使用 `-p no:cacheprovider` / `PYTHONDONTWRITEBYTECODE=1`，`src/tests/configs` 相对 HEAD 无 diff。
