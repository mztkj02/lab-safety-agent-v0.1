# P2_FIX_audit-pipeline_r896 — audit-pipeline 的 11 条逐条处置（r896 末尾 P2 清零轮）

- 执行人：`audit-pipeline`；时间 2026-12-22 01:56 +08:00；**未 commit**
- 输入：`reports/fusion/qa/P2_TRIAGE_r896.md` 的 `## audit-pipeline — 11 条`
- 写范围（严格）：`src/pipeline.py`、`src/mainpath_wiring_r884.py`、`src/mainpath_orchestrator_r788.py`、`src/risk_judge_mainpath.py`、`src/runtime.py` + `tests/*`
- 未改：`agents.py`、`human_review_loop.py`、`server.py`、`ui/index.html`、`llm.py`、`job_runtime_r882.py`、`streaming.py` 等其它 owner 文件；未联网/未调模型/未重启/未删数据；pytest **未设** `PYTHONIOENCODING=utf-8`
- 产物：
  - 状态：`reports/fusion/qa/p2_status_audit-pipeline.json`（11/11 逐条，含 handoff 两条）
  - 本文件
  - 回归原文：`reports/fusion/qa/p2_tests_audit-pipeline.txt`
  - 新回归：`tests/test_p2_pipeline_r896.py`（8 条）；前轮回归：`tests/test_pipeline_fixes_r896.py`（22 条）

## 0. 一页汇总（11 条不静默丢）

| # | ID | 状态 | 处置 / 本文件证据 |
|---:|---|---|---|
| 1 | A-09 | **handoff** | 需改 `src/agents.py`（不在本轮写范围）；只读复核仍存在；详见 §3 |
| 2 | PIPE-04 | **already_fixed** | 前轮 `fix-pipeline-r896` 已修：瞬态 `*2 <= total`、持续 `*2 > total`；3 条回归本轮通过 |
| 3 | PIPE-05 | **already_fixed** | 前轮已修：wiring + orchestrator 的 streak 按风险类型并集；3 条回归本轮通过 |
| 4 | PIPE-06 | **already_fixed** | 前轮已修：`_auto_allowed` 严格 `is True` + `add()` 统一降级；13 条参数化回归本轮通过 |
| 5 | PIPE-07 | **fixed** | `analyze()` 每次刷新 `inventory_block`（pipeline.py:143-145）；1 条红→绿 |
| 6 | PIPE-08 | **handoff** | 需改 `src/human_review_loop.py`（不在本轮写范围）；只读复现仍存在；详见 §4 |
| 7 | PIPE-09 | **fixed** | `_decision_counts` 的 analysis_failed 分支 `continue`，bucket 互斥（wiring:468-469）；1 条红→绿 |
| 8 | PIPE-10 | **fixed** | `_temporal_fuse` 同帧碰撞时按 instance_id/track_id/bbox/evidence 细分实例桶（pipeline:805）；3 条回归 |
| 9 | PIPE-11 | **fixed** | `analyze()` 开头清零 `rule_counts/ppe_zoom_hits/goggles_veto`（pipeline:121-125）；1 条红→绿 |
| 10 | PIPE-12 | **fixed** | `_save_report` 改 `_atomic_write_text`：mkstemp+fsync+os.replace+失败清理（pipeline:956-963,1328）；1 条红→绿 |
| 11 | PREFS-05 | **fixed** | PipelinePool acquire 改 project→global（runtime.py:189-210）；1 条确定性红→绿 + 旧测试适配 |

汇总：**fixed=6 / already_fixed=3 / handoff=2 / wontfix=0 / total=11**。

## 1. 本轮新修 6 条（先红后绿）

### 1.1 PIPE-07 · fixed — 池复用的 Pipeline 用旧的 inventory_block 提示词

- **位置**：`src/pipeline.py:143-145`（对照 `:92` 构造时、`:136` 每次刷 `_inventory_items`）。
- **问题**：`self.inventory_block = self.inventory.prompt_block()` 只在 `__init__` 执行；`PipelinePool` 按 (root,strategy,options,llm settings) 复用实例 → 新登记试剂最多等 `idle_ttl=300s` 才出现在 Perception 提示词，而 `_inventory_items`/规则事实已经是新的（自相矛盾）。
- **改法**：`analyze()` 中在 `self._inventory_items = self.inventory.items()` 后追加 `self.inventory_block = self.inventory.prompt_block()`。不动 runtime 缓存键、不加锁。
- **新测试**：`tests/test_p2_pipeline_r896.py::test_inventory_prompt_block_refreshes_each_analyze` —— 用临时 inventory 替身、截获 `_analyze_frame` 时的 `inventory_block`；修前不含「r896新登记试剂XYZ」，修后包含。
- **信心**：确认（修前红、修后绿）。

### 1.2 PIPE-09 · fixed — `_decision_counts` 双计 analysis_failed

- **位置**：`src/mainpath_wiring_r884.py:463-473`。
- **问题**：`if f["risk_type"]==analysis_failed: counts["analysis_failed"]+=1` 后仍落到 `key=frame_decision`（HUMAN）→ 1 条伪 finding 计 2 个 bucket（`human_review_required=1` 且 `analysis_failed=1`）。
- **改法**：analysis_failed 分支 `continue`（468-469），bucket 互斥，`sum(counts.values()) == len(findings)`。
- **新测试**：`test_decision_counts_analysis_failed_is_not_double_counted` —— 断言 analysis_failed=1、HUMAN=0、合计=1。
- **信心**：确认（修前红，修后绿）。

### 1.3 PIPE-10 · fixed — `_temporal_fuse` 同帧同类型同位置多实例被并成 1 条

- **位置**：`src/pipeline.py:805-865`（原 790-798 的 bucket 构造与循环）。
- **问题**：base key = `(risk_type, location, rule_id)`；同一帧中两处相同类型/位置/规则、但 bbox/evidence 不同的实例被 `best=max(confidence)` 并成 1 条，损失实例数/证据/bbox。
- **改法**（保守、最小）：
  - 先照旧按 base key 分桶；
  - **只有当某个 bucket 在同一帧出现 ≥2 条**（发生碰撞）时，才按 `_instance_key` 细分：`instance_id` → `track_id` → 四元 bbox（round 1 位）→ evidence → ordinal；
  - 每帧最多 1 条的常规 bucket 完全保持旧的跨帧合并行为（绝大多数存量测试/统计不受影响）；
  - 细分后的每个实例桶照常计算 frames_seen/persistence/整段融合逻辑。
- **新测试**：
  - `test_temporal_fuse_keeps_two_same_frame_instances_with_distinct_bbox`（修前 len=1，红）
  - `test_temporal_fuse_merges_two_instances_across_frames`（2 个实例跨 2 帧各 frames_seen=2）
  - `test_temporal_fuse_keeps_legacy_merge_when_one_per_frame`（兼容守卫）
- **边界**：没有 instance_id/track_id/bbox/evidence 的完全不可区分重复项仍会归并（ordinal 仅在同一帧内区分，跨帧不对齐；保守不丢 `frames_seen` 语义）。这是可接受的保守区间，已在代码注释说明。
- **信心**：确认（修前红，修后绿）。

### 1.4 PIPE-11 · fixed — 三个 self 计数器跨样本累计

- **位置**：`src/pipeline.py:121-125`（reset）；:443-445、:528、:549（累加处原样）。
- **问题**：`rule_counts`、`ppe_zoom_hits`、`goggles_veto` 只用 `getattr(self, …)+n` 累加，从未重置、从未被读取/落报告；池复用同一实例 → 跨样本叠加（死状态，但可能误导后续读者）。
- **改法**：`analyze()` 开头清零 `self.rule_counts={}`、`self.ppe_zoom_hits=0`、`self.goggles_veto=0`。没有新增外部接口，不给 report.config 增字段（保持最小）。
- **新测试**：`test_analyze_resets_cross_sample_counters` —— 预置 99/7/3，mock analyze 后全为 0。
- **信心**：确认（修前红，修后绿）。

### 1.5 PIPE-12 · fixed — `_save_report` 非原子写

- **位置**：`src/pipeline.py:956-963`（改用 `_atomic_write_text`），:1328-1345（新 helper）。
- **问题**：原 `json_path.write_text(...)` / `md_path.write_text(...)` 直接覆盖；写一半/磁盘满/进程被杀会留下半截 JSON 或半截 MD（server 的 sync_reports 会静默跳过坏 JSON；CLI 没有二次原子重写）。
- **改法**：`_atomic_write_text()`：同目录 `tempfile.mkstemp` → UTF-8 写入 + flush + fsync → `os.replace(tmp, path)`；任何异常 `os.unlink(tmp)` 后原样抛出。JSON/MD 各走一次（两个文件不是跨文件事务，但每个文件自身不会撕裂）。
- **新测试**：`test_save_report_is_atomic_and_keeps_old_files_on_replace_error` —— 预置旧 JSON/MD，monkeypatch `os.replace` 抛 OSError；修前 `_save_report` 直接覆盖（不抛、旧 JSON 丢失 → 红），修后抛 OSError 且旧 JSON/MD 保持、无 `.tmp` 残留（绿）。
- **信心**：确认（修前红，修后绿）。

### 1.6 PREFS-05 · fixed — 等同一项目名额时占着全局许可 → 其他项目假超时

- **位置**：`src/runtime.py:189-210`（原 `_global_semaphore` 先拿、`project_semaphore` 后拿）。
- **问题**：global_limit=2/project_limit=1 时，A 正在跑、B 同项目排队（旧代码 B 已拿第 2 个全局名额）→ 其他项目 C/D 拿到「全局并发上限 2」超时，实际只有 A 在分析。
- **改法**：acquire 顺序改为 **project → global**；`_closed` 检查放 project 获取前（仍在 condition 内）；global 超时则 finally 释放 project。所有路径仍只按 project→global 顺序，不会反向持锁死锁；`checkout/prune` 逻辑不动。
- **新测试**：`tests/test_p2_pipeline_r896.py::test_pool_project_waiter_does_not_block_other_project`（确定性时序：A 跑 1.2s，B 等同项目 0.7s，D 其他项目 `acquire_timeout=0.2`；旧代码 D 被 B 占住的全局名额假超时 → 红；修后 D ok 且 B 仍按项目超时 → 绿）。
- **旧测试适配（1 处，必要）**：`tests/test_runtime.py::test_global_concurrency_limit_and_timeout_stats` 原用同一 project 起 3 个请求却断言「全局并发上限 2」；换序后第 3 个会先被项目名额挡住。将该用例改成 3 个不同项目（新 `project_0/1/2`）——这才真正测 global_limit，且不弱化断言。其它 runtime 测试未改。
- **信心**：确认（修前红、修后绿；runtime + runtime_integration 21 passed）。

## 2. 前轮已修、本轮复测通过（already_fixed，3 条）

这三条在 `P2_TRIAGE_r896.md` 生成时仍是 P2，但已被同一天的 `fix-pipeline-r896`（commit 2edce92 前那批修复）修掉，本轮严格按 triage 清单逐条复核，**不重复改代码**：

| ID | 现状证据 | 本轮测试 |
|---|---|---|
| PIPE-04 | `pipeline.py:884` 瞬态 `unique_seen*2 <= unique_total`；`:912` 持续 `unique_seen*2 > unique_total` | `test_pipeline_fixes_r896.py::test_temporal_fuse_two_scenes_one_hit_is_transient_not_persistent` 等 3 条 |
| PIPE-05 | `mainpath_wiring_r884.py:631-680` `streak_risk_types` 并集+不相交重置；`mainpath_orchestrator_r788.py:206-260` 同构；告警/告警候选 `risk_types` 用并集 | `test_pipeline_fixes_r896.py::test_alert_debouncer_disjoint_risk_types_do_not_make_streak`、`test_alert_debouncer_overlapping_risk_types_union_is_recorded`、`test_orchestrator_disjoint_risk_types_do_not_make_streak` |
| PIPE-06 | `risk_judge_mainpath.py:51-60` `_auto_allowed` 键存在时 `is True`；:189-203 `add()` 对 `requested_auto=False` 的所有 auto 分支统一降 `human_review` | `test_pipeline_fixes_r896.py` 13 条（spill/packaging 各 5 个坏值 + reagent_storage + True/缺省） |

本轮最终回归（包含上述全部文件）**303 passed**，三条 already_fixed 的测试均在内。

## 3. A-09 · handoff — legacy PPE 预检查被 tools 开关包住

- **只读复核（当前文件）**：`src/agents.py:1318` `if self.plan_tools and self.registry is not None:`；:1334-1335 `if not ppe_note and _ppe_check_enabled(self.strategy): ppe_note = self._ppe_check(image_path)`；`src/pipeline.py:154` `registry = self._build_registry(output_dir) if self.flags["use_agent_tools"] else None`。**未修，仍存在。**
- **触发**：legacy 路径（`perception.combined_precheck=false`）+ `use_agent_tools=false` → registry=None → 整个分支不进 → `ppe_check=true` 也不调用 `_ppe_check`，`last_verified` 空；关工具消融组与开工具组多差一个 PPE 检查。
- **为什么 handoff 不自己修**：正确修法是把 `_ppe_check` 移出 `registry is not None` 块（仅 registry 存在时才做 `_plan_tools`），必须改 `src/agents.py`；本轮唯一可写 5 文件不含它（owner=audit-agents）。在 pipeline 里强行传 registry/假 registry 会重新启用 tool planning/改变消融语义，不是最小正确修法 → **handoff，不静默丢**。
- **建议修法**（给 agents.py owner）：
  ```python
  if self.plan_tools and self.registry is not None:
      ... _plan_tools / execute_all ...
  if _ppe_check_enabled(self.strategy):
      ppe_note = self._ppe_check(image_path)   # 与 registry / plan_tools 解耦
  ```
  （注意保留 `last_verified`、prompt 注入及 `ppe_note` 仅计算一次的语义。）
- **建议测试**：`combined_precheck=false, ppe_check=true, registry=None`（或 pipeline `use_agent_tools=false`）→ 断言 LLM 收到 `task="ppe_check"` 且 `last_verified` 非空；`ppe_check=false` 不调用。可加在 `tests/test_p2_pipeline_r896.py` 或 agents 的测试文件里（owner 决定）。

## 4. PIPE-08 · handoff — record_only 线索重新打开人审后回流 review-queue

- **只读复核（当前文件）**：`src/mainpath_wiring_r884.py:298-310`（关闭人审的帧级 gate 把 frame_decision 设 record_only）与 `:405-447`（真实证据分支）：record_only=True、needs_human_review=False，但 **status 仍是 uncertain/confirmed 原值**；`src/human_review_loop.py:194-222` `_reasons` 仍把 `finding.status` 放进 `decision_values` 并匹配 `_ABSTAIN_VALUES`（`uncertain` 在 57-64 集合内），低 confidence/review_verdict 也会命中；`:225-259` `list_pending` 没有 `record_only` 排除。**仍存在。**
- **复现（上一轮 PIPE-08 已做，本轮复核逻辑未变）**：`judge_and_annotate(uncertain, human_review_enabled=False)` → `frame_decision=record_only, record_only=True, needs_human_review=False`；把该 finding 输入 `HumanReviewLoop._reasons` → `['abstain','low_confidence']`。server 只在当前 `human_review_enabled=false` 时直接返回空（server.py:3876-3880），一旦开关改回 true，`list_pending` 会重新扫出历史 record_only。
- **为什么 handoff 不自己修**：正确修法在 `src/human_review_loop.py`（`list_pending` 跳过 `finding.get("record_only") is True`，并让 `_reasons` 不把 record_only 当 pending）；owner=audit-review，不在本轮 5 个写文件。只在 wiring 里把 status/confidence 改掉会破坏报告状态统计与 `_ABSTAIN_VALUES` 口径，属于错误绕过 → **handoff**。
- **建议修法**：`HumanReviewLoop.list_pending` 的候选事件循环里先 `if bool(finding.get("record_only")): continue`；`_reasons` 见到 record_only 直接返回空 reasons 或早退；保留 `server` 现有 global pref guard。加回归：false 注入 uncertain→queue 空；改回 true 后仍空；新的真人类所需项仍入队。

## 5. 测试与验证（先红后绿）

### 5.1 新回归 `tests/test_p2_pipeline_r896.py`（8 条）

- 修前首跑：**6 failed / 2 passed in 1.68s**（PIPE-07/09/10×2/11/12 红；当时 PREFS-05 用例因时序恰好过：B 单项超时释放了全局名额给 D）。
- 收紧 PREFS-05 用例为确定性（D `acquire_timeout=0.2` < B `0.7`，A 1.2s）：`-k pool` → **1 failed**，合计 **7 failed / 1 passed**（唯一通过的是「每帧最多 1 条仍合并」的兼容守卫）。
- 修后：**8 passed in 1.54s**。
- 覆盖：PIPE-10×3、PIPE-09×1、PIPE-07×1、PIPE-11×1、PIPE-12×1、PREFS-05×1。

### 5.2 最终相关回归（原文 `p2_tests_audit-pipeline.txt`）

```
.venv\Scripts\python.exe -m pytest tests/test_p2_pipeline_r896.py tests/test_pipeline_fixes_r896.py tests/test_debounce_r895.py tests/test_wiring_mainpath_r884.py tests/test_orchestrator_cacheguard_r895.py tests/test_mainpath_orchestrator_r788.py tests/test_safety_agent.py tests/test_post_arbitration_audit.py tests/test_risk_rules_integration.py tests/test_lab_items.py tests/test_lab_memory.py tests/test_sensor_fusion_integration.py tests/test_report_pdf_r875.py tests/test_risk_forecast_integration.py tests/test_reproducibility.py tests/test_speed_pipeline.py tests/test_runtime.py tests/test_runtime_integration.py -q
```
→ **303 passed in 25.99s**（exit 0，未设 `PYTHONIOENCODING`）。`py_compile` 5 个 src + 3 个测试文件 exit 0。

### 5.3 未混入 / 已知 lint

- 本轮末尾同时有 `audit-runtime` 在改 `src/job_runtime_r882.py`（mtime 01:52:05）；`tests/test_runtime_fix_r896.py` 当时出现 4 failed（RT-01×2、RT-03×2，与本次 PREFS-05/runtime.py 改动无关；单跑/独立时也红）。**属于另一 owner 在飞编辑，未混入本次 303 passed 回归**；本轮未改 job_runtime/streaming。
- 未跑全量 pytest；未联网/未调模型/未重启/未 commit。

## 6. 最终改动文件 / 哈希

| 文件 | 行数 | sha256 前 16 位 | 本轮改动 |
|---|---:|---|---|
| `src/pipeline.py` | 1348 | `08d9ed2dd254ecf8` | PIPE-07/10/11/12 |
| `src/mainpath_wiring_r884.py` | 1253 | `aff900a1ae64eddc` | PIPE-09 |
| `src/runtime.py` | 525 | `27e3c7e04cafffcc` | PREFS-05（project→global） |
| `src/mainpath_orchestrator_r788.py` | 410 | `df22b4097380395b` | 本轮未再改（PIPE-05 前轮已修） |
| `src/risk_judge_mainpath.py` | 307 | `25d055dd5f7fce48` | 本轮未再改（PIPE-06 前轮已修） |
| `tests/test_p2_pipeline_r896.py` | 233 | `3f9a556609628884` | 新增 8 条回归 |
| `tests/test_runtime.py` | — | — | 只改 1 个旧测试：3 个项目才测 global_limit |

> 说明：本轮开始时 `src/*` 的 PIPE-04/05/06 与 PIPE-02 等修复已在 2edce92 里；本报告只描述 P2 清零轮。本轮未回退他人任何改动，也未改其它 owner 文件。

## 7. 可接活 / 待办

1. **A-09 handoff → agents.py owner**：把 `_ppe_check` 从 `registry is not None` 块移出，按 §3 补测试。
2. **PIPE-08 handoff → human_review_loop.py owner**：`list_pending` 跳过 `record_only`，按 §4 补跨开关回归。
3. 其他 triage 项不在本 owner 范围；本清单 11 条已全部落状态（6 fixed / 3 already_fixed / 2 handoff / 0 静默丢）。

---

## 8. 追加：PREFS-13 handoff 接回（p2-handoff-prefs13，lead 指派）

- **来源**：`p2-audit-prefs` 的 PREFS-13 handoff（mainpath_wiring owner），lead 点名 `audit-pipeline` 接；**不是原 11 条之一**，原 11 条计数/结论不变。`p2_status_audit-pipeline.json` 追加为第 12 条（`summary.total=12 / fixed=7`，并记 `original_triage_total=11`、`handoff_followups_closed=1`）。
- **问题（修前复核）**：全仓 `apply_human_review_gate|effective_debounce_frames` 只命中 `preferences_r885.py` 自己；`mainpath_wiring` 以手写 gate dict 和 `1 if (high_risk_immediate and high_risk) else base_frames` 复写同一规则（`code_audit_r896_prefs.md` PREFS-13）。
- **改法**（只改 `src/mainpath_wiring_r884.py` + 新 `tests/test_p2_handoff_prefs13_r896.py`；**未改 preferences_r885.py**，其公共 API / 既有 tests 全绿）：
  - 新增 `_prefs_human_review_gate()`（mainpath_wiring:220-231）与 `_prefs_effective_debounce_frames()`（:233-243）；函数内 import `preferences_r885` 的 `apply_human_review_gate` / `effective_debounce_frames`，作为唯一规则来源（可被测试 spy 命中）。
  - mock 分支（:323-347）与真实分支（:466-489）：仅 `decision == HUMAN` 时调用 prefs gate；用返回的 `frame_decision` 决定是否 record_only、用返回的 `human_review_gate` 作为输出 gate 记录；删除手写 gate dict 与 `if not human_review_enabled` 条件。各 finding 的 `frame_decision/decision/record_only/decision_reasons`（真实分支另含 `needs_human_review=False`、`mainpath_human_review=True`）只按 prefs 结果做机械同步。
  - `AlertDebouncer.observe()`（:624-626）：`required = _prefs_effective_debounce_frames(base_frames, high_risk_immediate, high_risk)`，删除原公式。
  - `auto_candidate` 帧不进入 human_review gate（保持旧语义：不改写、`human_review_gate=None`）。
- **契约测试**（`tests/test_p2_handoff_prefs13_r896.py`，31 条）：
  - `human_review_enabled` T/F × api/mock：`judge_and_annotate` 的 `decision` 与 `human_review_gate` 等于 `prefs.apply_human_review_gate(相同输入)` 的 `frame_decision` 与 `human_review_gate`（逐字段）；
  - 24 组合（frames 1/2/3/5/10/11 × high_risk_immediate T/F × high_risk T/F）：`observe().required_frames == prefs.effective_debounce_frames(...)`；
  - monkeypatch spy：judge 真实调用 `prefs.apply_human_review_gate`；`observe` 真实调用 `prefs.effective_debounce_frames`；另验证 auto 帧不被 gate 改写/不调用 gate。
- **先红后绿**：修前 **6 failed / 25 passed in 0.32s** → 修后 **31 passed in 0.19s**。修前红点：mock enabled 时 gate 原为 None≠prefs 返回 dict；两个 spy 未被命中；frames=11 的 3 个组合 mainpath 返回 11 而 prefs 合法口径为 2。
- **回归**：21 个文件（新增 handoff + `test_prefs_cost_r885.py`/`test_fix_prefs01_r896.py` + 原 18 文件 P2 回归集）→ **423 passed in 24.59s**（exit 0，未设 `PYTHONIOENCODING`）；原文已追加到 `reports/fusion/qa/p2_tests_audit-pipeline.txt`。
- **行为说明/代价**：`debounce_frames>10` 现在按 prefs 的校验回退默认 2（prefs 为单一来源；Preferences API 本就只允许 1..10）；常规 1..10 与 immediate 语义不变。`human_review_gate` 在 mock 且 enabled 的 HUMAN 帧从 None 变为 prefs 返回的 `{enabled:true, applied:false, ...}`，与真实分支一致（无既有测试依赖 mock 的 None）。

---

## 9. 追加：RULES-09 handoff 接回（p2-handoff-rules09，lead 指派）— 按方案② 废弃旧 local/cloud 双候选仲裁

- **来源**：`audit-rules` 的 RULES-09 handoff；lead 点名 `audit-pipeline` 判断“接活 or 废弃”。**不是原 11 条之一**。`p2_status_audit-pipeline.json` 追加为第 13 条（`summary.total=13 / fixed=8`，`handoff_followups_closed=2`）。
- **只读判断（为什么选②而不是强接）**：
  - 全库（src/tests）`cloud_findings|local_findings|review_opinions|arbitration.get("local")` 的生产赋值者 = **0**；只有 `risk_rules.arbitrate_findings` 定义 + 它自己的单测。`perception["arbitration"]` 也没有生产者。
  - 默认链路**已经有**规则型调度：`RiskAnalysisAgent` 产规则候选 → `EvidenceReviewAgent._finalize_rule_arbitration()` 以规则候选+复核意见写 `finding.arbitration`（`input/review_opinion/selected_source/reason`，`selected_source` ∈ rules/review/simulated），`docs/AGENT_ARCHITECTURE.md` 与 `configs/strategy_current.json` 的“deterministic_scheduler”指的就是它。
  - 若把 VLM findings 或规则候选强行取名 local/cloud 再喂 `arbitrate_findings`：它有自己的匹配/评分/改写规则（confirmed vs rejected → uncertain、selected_source=none），会覆盖 EvidenceReviewAgent 的既有审计与 `needs_human_review` 等字段，等于新造另一套仲裁，**不是小改接线**；而且没有真实的第二路独立候选，不应编造 local/cloud。
  - 故按 lead 允许的 **方案②**：旧接口标 deprecated + 删除从未执行的分支，不静默保留、不假称双源仲裁已启用。
- **代码改动**：
  - `src/pipeline.py:35` 去掉 `arbitrate_findings` 导入；删除 `_analyze_frame()` 的 `perception.get("arbitration")` / `if flags.use_risk_rules and isinstance(... )` 分支（原 import 后 418-434），同时去掉只为该分支 append 的 `agent="调度 Agent"` trace 与 `review_agent.last_opinions` 旧传参；留 RULES-09 注释（:418-423）。
  - `src/agents.py:26` 去掉 `arbitrate_findings` 导入；删除 `RiskAnalysisAgent.run()` 的 `perception.get("arbitration")` / `arbitrate_findings(...)` 分支（原 :1703-1711）；留注释（:1703-1706）。该分支是同一死接口在 RuleAnalysis 入口的二重副本。
  - `docs/AGENT_ARCHITECTURE.md:80`（§3 调度审计）加 **DEPRECATED（r896 RULES-09）** 段落：旧 local/cloud 接口无生产者/默认 pipeline 与 agents 不再 import 或调用；函数本体仅历史参考、新代码不得依赖；默认调度仍是 `EvidenceReviewAgent._finalize_rule_arbitration`，`selected_source` 只走 `rules/review/simulated`。
  - **未改** `src/risk_rules.py`：`arbitrate_findings` 本体与它的 3 条历史单测保留、全绿。未改 server/ui/configs/其它 owner 文件。
- **新测试** `tests/test_p2_handoff_rules09_r896.py`（4 条；**3 failed / 1 passed in 0.24s → 4 passed in 0.34s**）：
  - `test_legacy_arbitrate_findings_is_not_imported_by_pipeline_or_agents`：两模块不再绑定 `arbitrate_findings`，源码无 `arbitration.get("local")`、无旧 `调度 Agent` trace 字符串（修前红）；
  - `test_legacy_injected_arbitration_is_ignored_and_default_rule_path_is_used`：向 `RiskAnalysisAgent.run` 注入 legacy `arbitration.local=confirmed / cloud=rejected`；修前被改写为 `uncertain`+`selected_source=none`（红），修后忽略旧字段、真实 `rule_findings` 输出 `confirmed`+`selected_source=rules`（绿）；
  - `test_default_review_arbitration_audit_is_review_chain_not_legacy`：真实规则候选走 `EvidenceReviewAgent` 后 `arbitration.selected_source=rules`、review_opinion.source=deterministic、verdict=confirmed、input.rule_id=RR-PPE-MISSING-001（守卫“默认仲裁不是旧接口”）；
  - `test_docs_mark_local_cloud_arbitration_deprecated`：docs 含 DEPRECATED + arbitrate_findings + local/cloud（修前红）。
- **回归**：24 文件（新增 RULES-09 + 前次 21 个 + `test_risk_rules.py`/`test_risk_registry.py` 等）→ **629 passed in 25.87s**（exit 0，未设 `PYTHONIOENCODING`），原文追加到 `reports/fusion/qa/p2_tests_audit-pipeline.txt`。
- **边界/未做**：`arbitrate_findings` 仍可被任何未来代码手工 import 调用（我们没删函数本体，保留历史 API/单测）；文档已告知新代码不得依赖。`docs/AGENT_ARCHITECTURE.md` 尚有两处旧的“视觉五类”（非本次 RULES-09，不顺手改）。若未来真要做 local/cloud 双模型仲裁，那是新功能，需要真实第二路候选生产者、精度/一致性验收与产品决定，不应复用这个空壳冒充已启用。
