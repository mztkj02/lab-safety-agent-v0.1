# A4 union 网关对抗性审查与修复闭环（task-56 / task-56-fix，零 API）

- 日期：2026-12-19（Asia/Shanghai）；owner `a4-union-review`；task-56 首轮审查完成 + 本轮经 lead 转达用户授权「全速修复」后直接修复 `src/fact_candidate_gateway.py` 并更新测试/报告。
- 本轮写入范围（仅这 3 个文件）：`src/fact_candidate_gateway.py`（M）、`tests/test_a4_union_review.py`（??）、`reports/fusion/a4_union_adversarial_review.md`（??）。**未改**其他 src/tests；`tests/test_fact_candidate_gateway.py` 保持原样（27 tests 全绿）；未 git commit/push；零 API；未碰 `blind_v1`/`blind_v2`/默认 config。
- **最终结果（0 xfail / 0 xpass）**：
  - `python -m pytest tests/test_a4_union_review.py tests/test_fact_candidate_gateway.py -q` → **`271 passed in 0.68s`**（exit 0）；其中 `tests/test_a4_union_review.py` **244 passed**（原 55 passed + 15 strict xfail 已转正，并新增配置/校验/`_enforce` 回归矩阵），既有 `tests/test_fact_candidate_gateway.py` **27 passed**。
  - `python -m pytest tests/test_a4_union_review.py -q -rx` → `244 passed`（无任何 XFAIL/XPASS）。
  - 关联 10 个测试文件（gateway/union/claim_disagreement/facts_v2_guard/facts_v2_rule_adapter/human_triage/prelabel_guard/second_opinion_* /selective_escalation）→ **`387 passed in 2.68s`**。
  - 既有 8 帧 A4 回放**只读内存复算**（不写 JSON/MD）与旧 `reports/fusion/a4_second_opinion_gateway_replay.json` totals **逐项一致**：single_glm 7候选(human5/no_candidate1/reentry2, second_used0)；single_ind 13(reentry7/human6,0)；glm_plus_ind 7(human5/no_candidate1/reentry2,7)；union_glm_plus_ind **13(human11/reentry2,8)**；ind_plus_glm 13(human9/reentry4,8)；全部 `confirmed_findings=0`、`confirmed_emitted=False`、`confirmed_downgraded=0`、候选 `confirmed=False`。归一化真实 guard 不受本轮收紧影响，回放结论/非盲 shadow 定位不变。
- **结论**：首轮发现的 4 类真实边界 bug（BUG-1..4）中，lead 指定的修复项全部落地并由回归测试覆盖；15 个 strict xfail 已全部转为正常通过的断言（未假转）。public `gate_fact_candidates` 安全不变式保持：`confirmed_findings` 恒 0、`confirmed_emitted` 恒 False、`confirmed_downgraded` 恒 0（public 路径）、second-only 永不 reentry、primary 无效仍 abstain、inputs 不动。唯一明确保留的残余：**直接调用私有 `_enforce(out)` 只维护 candidates/summary/invariants，不重建调用方已放入 out 的 route/triage**；public 流程已改为在生成 route/triage 之前 enforce 并用最终 human 候选重建 stubs，故 public 三者一致（见 §3 BUG-4 与 §5）。
- 代码哈希：`src/fact_candidate_gateway.py` 修复前 `391F3200EE4F2338655600451AE043E133D9CFCE24BBCE2B62E5A3FE899E092C` → 修复后 **`399943063F5A09FC7701ED9AB04CDC655CF8DE74D004281D5E42A32AD45E1A74`**；`tests/test_a4_union_review.py` **`3269C05C818C9C6D256AD43D29B7D989DA6D0ED74F09F2A469E8DFC6334BCBF2`**；`git diff --stat -- src/fact_candidate_gateway.py` = **1 file changed, 221 insertions(+), 30 deletions(-)**（vs HEAD；完整 diff：`git diff -- src/fact_candidate_gateway.py`）。

## 1. 本轮 diff 摘要（按函数，行号为本轮修复后）

| 位置 | 修复前 | 修复后 | 对应 |
|---|---|---|---|
| `_merge_cfg` L53-68 | 仅 `enabled` 走 `_flag`；`a4_enabled/a4_candidate_union/a5_enabled/a8_enabled` 保留原值，`bool("false")==True` | `mode` 先安全取出；`enabled=_flag(旧值,False) or mode in {...}`；其余 4 个键统一 `_flag(c.get(key), bool(DEFAULT_CFG[key]))`，全部返回 bool；`"false"/"0"/"off"/"no"/""/0/0.0/False` → False，`"true"/"1"/"on"/"yes"/"enabled"/"shadow"/"shadow_only"/1/1.0/True` → True；mode 别名只作用于 `enabled` | BUG-1 |
| 新增 `_VALID_CELL_STATES` / `_ALLOWED_DECISIONS` / `_risk_candidates` L73-93 | `[str(x) for x in (rc or [])]`：字符串按字符切、dict/set 取键、重复保留、非 str 强转 | `_risk_candidates(guard)`：仅接受 `list/tuple` 且每项为 strip 后非空 `str`；否则 `(False, [])`；合法则 `list(dict.fromkeys(...))` 保序去重 | BUG-3 |
| 新增 `_usable_second` L96-113 | `second_ok = second is not None and status=="ok"`（`{"status":"ok"}` 也算） | usable = Mapping + `status=="ok"` + `class_checks` 为非空 Mapping 且每键非空 str、每 cell 为 Mapping、`state ∈ {candidate_objects, checked_not_found, unable_to_check}` + `risk_candidates` 通过 `_risk_candidates`；否则 A4/union 整体忽略 | BUG-2 / BUG-3 |
| `gate_fact_candidates` primary/second 判定 L310-338 | primary `rc` 不校验；second 只看 status；union 并集不校验/不去重 | 先 `_risk_candidates(g)`：非法 primary → `abstain`（`by_decision={"abstain":1}`、无候选/无队列、notes 说明、fail-closed，不读 second）；second 经 `_usable_second`；仅 usable second 参与 A4 与 union；`union_extra` 来自去重后的 `second_cands` 且排除 primary；跳过 union 的 note 含 `union skipped`；空/非法 second 不再制造 `only_a` | BUG-2 / BUG-3 |
| `gate_fact_candidates` L420-436 | 先 `_triage/_route_advice` 再 `_enforce`；stubs 在循环中按 enforce 前 decision 累积 | `out["decision"]=D_DONE` 后**先 `_enforce(out)`**；再仅从最终 `D_HUMAN` 候选重建 stubs（用 `cand_meta` 保留的原始 guard 上下文与最终 reasons），最后 `_route_advice`/`_triage`；若上游夹带 confirmed/禁止字段被降级，新 human 候选会真实进入 A5 route 与 A8 triage | BUG-4 |
| 新增 `_has_forbidden_conclusion` L434-450 | 只检查 `decision` 值和 `confirmed is True` | 任何非字面量 False 的 `confirmed`（True/1/0/"true"/"false"/None…）或候选出现 `confirm`/`is_risk`/`verdict`（大小写/空白容忍，含 `"Confirmed"` 别名）→ 违规 | BUG-4 |
| `_enforce` L453-... | `confirmed is True` 才降级；`d in _FORBIDDEN` 才降级；`confirmed_emitted = confirmed>0`；不更新 summary；重复调用会重复 append 理由；`confirmed_emitted` 二次调用翻转 | 违规条件改为「`decision not in {human_review, rule_reentry_required, blocked}` 或 `_has_forbidden_conclusion`」；降级 `decision=human_review`、`confirmed=False`、剥离禁止字段、`tier_hint=tier3`、`needs_human_review=True`、`verification_required=True`、追加一次 `confirmed_blocked_by_invariant`；从最终 candidates 重算 `by_decision/by_risk_type/by_reason/candidates_total/human_review/rule_reentry_required/blocked`；`confirmed_findings=0`；`confirmed_emitted=False` 恒；`confirmed_downgraded` 累计本次被拦截数（重复调用不再增加，幂等）；non-dict 候选替换为保守 human placeholder；空 candidates 时保留非候选 summary（不破坏 abstain 计数） | BUG-4 |
| `out["invariants"]` 初始化 L291-292 | `{"confirmed_emitted": False, "inputs_modified": False}` | 增加 `"confirmed_downgraded": 0`（additive；public 永远 0/false） | BUG-4 |

## 2. BUG-1..4 闭环、转正测试与修复后实际

> 原首轮报告中的 15 个 `xfail(strict=True)` 已全部移除；以下“转正测试”均为普通断言、当前全部 PASS。修复前实际/最小复现仍保留在 git 历史与首轮消息中，本报告记录修复后实际。

### BUG-1（中）字符串 `"false"/"0"/"off"/"no"` 不再开启功能

- 修复前：cfg `a4_candidate_union="false"` 仍 `candidate_union=True` 并 surface second-only spill；`a4_enabled="false"` 仍跑 A4 把分歧 primary 降 human；`a8_enabled="false"` 仍开 triage。
- 修复后实际（转正测试）：
  - `test_string_false_a4_candidate_union_stays_off`（4 参数：false/0/off/no）→ 仅 `reagent_management` 一个 primary 候选且 `rule_reentry_required`；无 `candidate_union`/`union_second_only_candidates` key；`confirmed_findings=0`；triage 空。
  - `test_string_false_a4_enabled_does_not_run_a4`（3 参数：false/0/off）→ primary `rule_reentry_required`、`a4_status=""`、`reasons=[]`、`second_model_used=False`、`human_review=0`、无 triage。
  - `test_string_false_enabled_keeps_gateway_disabled_noop`（4）→ `enabled=False`、`decision="disabled_noop"`、无候选/队列、不变式 0/False。
  - `test_string_false_a5_a8_disable_route_and_triage_but_keep_safe_decisions` → string `"false"` 时 `route=triage off/空`，但候选决策仍 primary reentry + second-only spill human（安全不降低）；`test_string_true_a5_a8_enable_route_and_triage` → `"true"/"on"` 开启 triage/normal route。
  - 配置矩阵：`test_merge_cfg_false_like_values_never_enable`（5 keys × 10 false-like=50 cases）全部 `is False`；`test_merge_cfg_truthy_values_enable`（5×12=60）全部 `is True`；`test_merge_cfg_mode_alias_enables_enabled_only`（5）与 `test_merge_cfg_false_like_mode_never_enables`（4）覆盖 mode 别名只作用于 enabled。
- 残余：`_flag` 的 true 集合沿用原实现（"1","true","on","yes","enabled","shadow","shadow_only"）；未列入的字符串（如 "y"、"enabled_shadow"）按 False；与本任务要求的 false-like 集合不冲突。

### BUG-2（中低，fail-closed）空/非法 second 不再被 A4 当成第二意见

- 修复前：`{"status":"ok"}` 或 ok-empty guard（无 `class_checks`）→ primary 干净强候选变 `human_review`、`a4_status="only_a"`、`reasons=["a4_divergence"]`、`second_model_used=True`；`guard_facts_response(raw, risk_types=None)` 会产出这种空 ok guard。
- 修复后实际（转正测试）：
  - `test_empty_ok_second_guard_is_ignored_for_a4`（2：status-ok-only / ok-empty-guard）→ primary `rule_reentry_required`、`a4_status=""`、`reasons=[]`、`second_model_used=False`、`union_second_only_candidates=0`、`human_review=0`、`triage.queue=[]`、`confirmed_downgraded=0`；notes 同时含 `A4 unavailable/empty` 与 `union skipped`。
  - `test_ok_second_with_empty_or_invalid_class_checks_is_ignored`（7：`{}`/None/字符串 cell/缺 state/非法 state/空 key/混合非法）→ 同样整体忽略（second 即使 `needs_human_review=True`、含 spill 候选也不影响 primary/A4/union）。
  - `test_malformed_second_risk_candidates_is_ignored_for_a4_and_union`（8）→ 即使 second 的 cls 被伪造成与 primary 分歧，也不产生 `only_a`；primary 保持 reentry、`second_model_used=False`、无 union 额外候选。
  - `test_substantive_ok_second_with_no_candidates_is_still_a_second_opinion` → 边界正向：有非空合法 `class_checks`、`risk_candidates=[]` 的 ok second 仍是有效第二意见；cls 与 primary 分歧时 primary → `human_review[a4_status=differ]`、`second_model_used=True`（合法第二意见在 union off 下也正常起作用）。
- 影响/安全方向：修复后空/畸形 second 完全不参与，不会把正常 primary 候选误降人审，也不会误标 `second_model_used`；非法 second 不会带来 second-only 候选。

### BUG-3（低-中，非契约畸形输入）`risk_candidates` 严格校验 + 保序去重

- 修复前：primary `risk_candidates="reagent_management"` → 18 个单字符 `rule_reentry_required`；second 字符串 → 20 个单字符 human second-only（+1 primary =21）；second 重复 spill×3 → 4 候选/summary spill=3，而 A8 triage queue 仅1。
- 修复后实际（转正测试）：
  - `test_malformed_primary_risk_candidates_fails_closed`（9：string/dict/set/int/None/list-int/list-None/list-blank/tuple-dict）→ 一律 `decision="abstain"`、`guard_status="ok"`、`candidates=[]`、`by_decision={"abstain":1}`、`candidates_total=0`、triage/route off 空、`confirmed_findings=0`、`confirmed_emitted=False`、`confirmed_downgraded=0`、notes 含 `risk_candidates malformed`；second 再好也不能救回（fail-closed）；输入不被修改。
  - `test_malformed_second_risk_candidates_is_ignored_for_a4_and_union`（8）→ 非法 second 被整体忽略：仅 primary reentry、无 `a4_divergence`、`second_model_used=False`、`union_second_only_candidates=0`、triage 空、notes 含 `union skipped`/`A4 unavailable/empty`。
  - `test_valid_tuple_risk_candidates_accepted_and_deduped_in_order` → tuple 合法；`("reagent_management","reagent_management")` → 1 个 reentry 候选、`candidates_total=1`、`rule_reentry_required=1`、不变式 0/False。
  - `test_duplicate_second_only_candidates_are_deduplicated`（2：仅 second 重复 / primary 重叠+second 重复）→ 2 候选（primary reagent + single spill），`by_risk_type` 各1、`by_decision={reentry:1,human:1}`、`union_second_only_candidates=1`、triage 1 条/ranks [1]。
  - `test_union_dedups_duplicates_preserving_primary_then_second_order` → primary `[reagent, ppe, reagent]` + second `[spill, food, spill, reagent, flammable, food, ppe]` → 最终顺序 **`[reagent_management, ppe_missing, spill_or_obstruction, food_or_drink, flammable_near_heat]`**；`union_second_only_candidates=3`、`candidates_total=5`、各 risk type 1 次、`by_decision={reentry:1,human:4}`；primary 两项 origin/source_guard=primary，second-only 三项 origin/source_guard=second 且 `a4_status=differ`；triage 4 条/ranks 1..4；inputs 不变。
- 语义：正常 `guard_facts_response` 输出唯一 str 列表，不受影响（8 帧内存复算逐项一致），以上是畸形/重复输入加固。

### BUG-4（低）`_enforce` 现在幂等、账目一致、分设 `confirmed_downgraded`/`confirmed_emitted`

- 修复前（直接调用 `_enforce`）：`confirmed_emitted` 拦截后变 True、二次调用翻回 False；summary by_decision 仍含 confirmed、human_review=0、triage 空；`confirmed=1`+`verdict="confirmed"` 原样穿过；`confirmed_downgraded` 不存在。
- 修复后实际（转正测试）：
  - `test_enforce_downgrades_forbidden_decision_and_literal_true_confirmed` → 2 个违规候选（decision="confirmed" / confirmed=True）均变 `human_review`、`confirmed=False`、`reasons` 含 `confirmed_blocked_by_invariant`、`tier_hint=tier3`、`needs_human_review=True`、`verification_required=True`；`summary.by_decision={human_review:2}`、`human_review=2`、`rule_reentry_required=0`、`blocked=0`、`candidates_total=2`、`by_risk_type={reagent:1,spill:1}`、`by_reason={"confirmed_blocked_by_invariant":2}`、`confirmed_findings=0`；`invariants.confirmed_emitted=False`、`confirmed_downgraded=2`、`inputs_modified=False`。
  - `test_enforce_is_idempotent_and_accumulates_downgraded_only_once` → 连续调用 2/3 次输出 dict 完全相等；`confirmed_downgraded` 保持 2 不重复累加；理由不重复 append；若 out 预置 `confirmed_downgraded=5`，一次 enforce 变 7，再调不变。
  - `test_enforce_downgrades_truthy_confirmed_and_strips_forbidden_fields` → `confirmed=1` + `verdict="confirmed"` → human、`confirmed is False`、`verdict` 被剥离、summary human_review=1/reentry=0、`confirmed_downgraded=1`；再调不变。
  - `test_enforce_downgrades_any_non_false_confirmed_value`（7：True/1/0/"false"/"true"/None/"confirmed"）→ 全部降级为 human + `confirmed=False` + 记账/不变式正确（`confirmed=0` 也按 lead「任何非False」保守降级）。
  - `test_enforce_strips_forbidden_conclusion_fields`（8：verdict/confirm/is_risk 各值与 `"Confirm"` 大小写别名）→ 字段被剥离、候选降级、`confirmed_downgraded=1`、summary 一致。
  - `test_enforce_downgrades_forbidden_or_unknown_decision_value`（6：confirmed/confirm/is_risk/verdict/bogus/None）→ 一律 human + 理由 + 计数一致。
  - `test_enforce_leaves_clean_candidate_and_reentry_untouched_with_zero_counts` → 合法 reentry（confirmed=False）原样保留；`confirmed_downgraded=0`、`confirmed_emitted=False`；summary reentry=1、human=0、by_reason={}。
  - `test_enforce_no_candidates_preserves_non_candidate_summary_and_is_idempotent` → 空候选 abstain-like out 不被重算清零；`confirmed_emitted` 强制 False；幂等。
  - `test_public_flow_enforces_before_route_triage_and_rebuilds_human_stubs`（monkeypatch `_enforce` 注入上游违规：把 primary 改成 `confirmed=True`）→ public 网关最终两候选均 human、primary 带 `confirmed_blocked_by_invariant`；`summary by_decision={human:2}, human_review=2, rule_reentry_required=0`；`invariants.confirmed_emitted=False, confirmed_downgraded=1`；**A8 triage 队列含两项（ranks [1,2]、needs_human_review=True）、A5 route `human_review=True` 且 tiers 含 `tier3`**，证明 public 流程的 route/triage/stubs 确实基于 enforce 后的最终 human 候选生成。
- **保留残余（不假称已修）**：直接调用 `_enforce(out)` 只维护 candidates / summary / invariants；**不会重建调用方已放进 out 的 `triage`/`route`**（函数没有原始 stubs/cfg，无法忠实复算 A8 排序评分或 A5 route）。public `gate_fact_candidates` 已在 route/triage 生成之前 enforce 并用最终 human 候选重建两者（上条注入测试验证），且 public 正常输入从不触发降级（`confirmed_downgraded` 恒0）；因此 leads 要求 4 的「幂等/账目一致、更新 by_decision/human_review、invariants 分设」已满足，原首轮 4b 的「直接 `_enforce` 后 triage/route 同步」子项按此边界收敛，不再保留 xfail（原单测改为 summary 重算断言 + public 注入闭环测试）。若未来需把 `_enforce` 作为独立 post-hoc triage 重建器使用，应另接 stubs/cfg 再设计。

## 3. 首轮 15 个 xfail 的转正映射（全部为普通 PASS）

| 首轮 xfail（15 cases） | 修复后回归测试 |
|---|---|
| `test_bug_empty_ok_second_guard_should_be_ignored_for_a4`（2） | `test_empty_ok_second_guard_is_ignored_for_a4`（2） |
| `test_bug_string_false_a4_candidate_union_stays_off`（4） | `test_string_false_a4_candidate_union_stays_off`（4） |
| `test_bug_string_false_a4_enabled_does_not_run_a4`（3） | `test_string_false_a4_enabled_does_not_run_a4`（3） |
| `test_bug_enforce_confirmed_emitted_flag_after_downgrade`（1） | `test_enforce_downgrades_forbidden_decision_and_literal_true_confirmed` + `test_enforce_is_idempotent_and_accumulates_downgraded_only_once` |
| `test_bug_enforce_keeps_summary_and_triage_consistent_after_downgrade`（1） | `test_enforce_downgrades_forbidden_decision_and_literal_true_confirmed`（summary/账目）+ `test_public_flow_enforces_before_route_triage_and_rebuilds_human_stubs`（public triage/route；直接调用残余见 §2 BUG-4） |
| `test_bug_enforce_only_catches_literal_true_and_decision_field`（1） | `test_enforce_downgrades_truthy_confirmed_and_strips_forbidden_fields` + 三个 `_enforce` 参数化回归 |
| `test_bug_malformed_primary_risk_candidates_string_fails_closed`（1） | `test_malformed_primary_risk_candidates_fails_closed`（9 参数） |
| `test_bug_malformed_second_risk_candidates_string_is_ignored`（1） | `test_malformed_second_risk_candidates_is_ignored_for_a4_and_union`（8 参数） |
| `test_bug_duplicate_second_only_candidates_are_deduplicated`（1） | `test_duplicate_second_only_candidates_are_deduplicated`（2 参数）+ `test_union_dedups_duplicates_preserving_primary_then_second_order` |

## 4. 最终回归验证项总表（`tests/test_a4_union_review.py` 244 PASS + 既有 27 PASS）

| # | 边界/要求 | 覆盖测试（新文件除标注外） | 结果 |
|---|---|---|---|
| 1 | 默认 off：无 cfg no-op（既有）；`a4_candidate_union` 默认/显式 False/None/`mode=shadow` 均不并集；union on 无可并集新类型不加候选 | 既有 `test_default_off_is_noop_never_confirmed`；`test_union_off_never_surfaces_second_only_candidates`（4）；`test_union_on_with_no_second_only_types_adds_no_candidates` | PASS |
| 2 | second 无效/缺失/空 `{}`/非 Mapping/非 ok → A4 忽略且 union 不加候选；ok-empty / 非法 class_checks / 非法 rc → 同样整体忽略 | `test_invalid_missing_or_empty_second_is_ignored_for_a4_and_union`（11）；`test_empty_ok_second_guard_is_ignored_for_a4`（2）；`test_ok_second_with_empty_or_invalid_class_checks_is_ignored`（7）；`test_malformed_second_risk_candidates_is_ignored_for_a4_and_union`（8） | PASS |
| 3 | primary 无效（None/非 Mapping/非 ok/缺 status）→ abstain 即使 second 好且 union on；primary `risk_candidates` 畸形 → abstain fail-closed | `test_invalid_primary_abstains_even_with_good_second_and_union_on`（11）；`test_malformed_primary_risk_candidates_fails_closed`（9） | PASS |
| 4 | union second-only 带 `conclusion_field_leak` → `blocked`（quarantine，不进 triage，不污染 primary；A4 开/关） | `test_union_second_only_with_conclusion_leak_is_blocked_not_queued`（2） | PASS |
| 5 | second-only 弱信号/违规（weak_evidence、unsupported_properties、evidence_missing、binding_missing、unable_to_check、basis_missing、guard_violations、guard_needs_human_review、组合）→ human_review，用 second 自己的 guard，入 triage | `test_union_second_only_weak_signals_route_to_human_review_with_own_guard`（9） | PASS |
| 6 | second-only 即使 A4 说 agree / A4 不可用（import 失败）/ A4 抛异常 / `a4_enabled=False` 也绝不 reentry；origin/source_guard/a4_status/reasons 正确 | `test_union_second_only_clean_strong_would_humanize_even_when_a4_agrees`；`test_union_second_only_with_a4_disabled_is_human_unverified_never_reentry`；`test_union_second_only_with_a4_unavailable_import_stays_human_unverified`；`test_a4_exception_degrades_to_no_signal_and_second_only_stays_human` | PASS |
| 7 | primary A4 分歧会降 human（union off 也生效、second-only 隐藏）；`a4_enabled=False`（bool）忽略 second 对 primary 的分歧；实质 cls 的第二意见仍有效 | `test_a4_divergence_with_union_off_still_humanizes_primary_only_and_hides_spill`；`test_a4_enabled_false_ignores_second_divergence_on_primary_candidate`；`test_boolean_false_flags_disable_a4_and_union_as_documented`；`test_substantive_ok_second_with_no_candidates_is_still_a_second_opinion` | PASS |
| 8 | `_a4_divergence` 只映射 `cls:*`、不同 inventory 不造假分歧、不改输入、非 Mapping/异常→`{}` | `test_a4_divergence_helper_is_pure_and_maps_only_cls_slots`；`test_a4_exception_degrades_to_no_signal_and_second_only_stays_human` | PASS |
| 9 | inputs（primary/second/cfg）不改；重复调用确定；改返回结构不回写；8 条路径覆盖 | `test_inputs_are_never_modified_and_calls_are_stable`（8 场景） | PASS |
| 10 | 字段/顺序/去重/triage：5 候选综合；origin/source_guard/a4_status/tier_hint/needs_human_review/summary by_reason/ranks；重复项保序去重 | `test_union_multi_type_order_origin_source_a4_status_and_triage_queue`；`test_duplicate_second_only_candidates_are_deduplicated`（2）；`test_union_dedups_duplicates_preserving_primary_then_second_order` | PASS |
| 11 | 双 guard 不同结论 / union 矩阵 `confirmed_findings=0`、`confirmed_emitted=False`、`confirmed_downgraded=0`、候选 `confirmed=False`、仅合法 decision、`verification_required=True` | `test_two_guards_disagree_confirmed_is_always_zero`（4）；`test_confirmed_zero_invariant_across_union_matrix`（8 场景）；各 leak/weak 测试的公共断言 | PASS |
| 12 | `a5_enabled/a8_enabled=False` 或字符串 `"false"` → route/triage 关闭但候选决策仍安全；`"true"/"on"` 正常开启 | `test_union_triage_off_or_route_off_keeps_decisions_safe`；`test_string_false_a5_a8_disable_route_and_triage_but_keep_safe_decisions`；`test_string_true_a5_a8_enable_route_and_triage` | PASS |
| 13 | 配置归一化：5 个布尔键 × false-like/truthy；mode 别名 | `test_merge_cfg_*`（50+60+5+4=119 cases）；`test_string_false_enabled_keeps_gateway_disabled_noop`（4） | PASS |
| 14 | `_enforce` 直接边界/幂等/账目/剥离字段/non-False/非法 decision/空候选；`_enforce` public 前置与 stubs 重建 | `_enforce` 段 9 个测试（含参数化 7+8+6，共 27 cases；含 public 注入闭环） | PASS |
| 15 | 既有 gateway 回归（27）与关联 10 文件（387） | `tests/test_fact_candidate_gateway.py` 等 | PASS |

## 5. 残余边界与附带观察（未改/不在本轮 4 项要求内）

1. **直接 `_enforce(out)` 不重建已有 `route`/`triage`**：见 §2 BUG-4 残余；public 流程已修复并通过注入测试。`gate_fact_candidates` 正常输出 `route/triage` 与 summary 完全一致。
2. **既有未知/大小写不一致 primary `risk_type` 绕过语义依据检查**：本轮未改 `_candidate_signals/_semantic_basis_reasons/_category_consistency_reasons`。如 `status=ok, needs_human_review=False, violations={}` 且 `risk_candidates=["mystery_risk"]`、`class_checks={"mystery_risk": {...,valid_object_ids:["o1"]}}` 仍会 `rule_reentry_required`（reasons=[]）；`Reagent_Management` 与 `reagent_management` 键不一致也仍 reentry。正常 `guard_facts_response` 用同一 `risk_types` 生成 cls 与 rc，正常路径键一致；union 下未知 second-only 因 origin 原因仍 human。建议后续单独任务做 allowlist/大小写 strip/未知类型 fail-closed，本轮未越权改语义函数。
3. **`_a4_divergence` 空白规范化**：仍以 `rt.lower()` 查 `strip().lower()` 槽键；手工构造带前后空格 risk_type 可漏标 primary a4_status（非契约输入，正常 guard 无空格）。本轮未改；建议后续与 O-2 一并硬化。
4. **严格 second 校验边界**：second 有非空合法 `class_checks` 但 `risk_candidates` 缺省/None/非 list/tuple → 按 BUG-3 fail-closed 视为不可用 second（不跑 A4）；合法 `risk_candidates=[]` + 实质 class_checks 仍是有效第二意见（`test_substantive_ok_second_with_no_candidates_is_still_a_second_opinion`）。这是有意的保守取舍，已在测试固化。
5. **`confirmed` 非字面量 False 的保守解释**：`confirmed=0`（int 0）也按「非 False」降级；如未来有合法数值型 confirmed 输入（不应有），需显式规范成 bool；按 lead 要求保持保守。
6. **`invariants` 新增 `confirmed_downgraded`**：additive schema 扩展；public 恒 0。外部若严格比较旧的两键 dict 需同步；仓库既有 27 gateway tests 无此精确比较，全部通过。

## 6. 安全边界与限制

- public `gate_fact_candidates`（含 `enabled` 字符串关闭 no-op、abstain、no_candidate、candidates_processed）经 244+27=271 用例验证：`summary.confirmed_findings == 0`；`invariants.confirmed_emitted is False`、`confirmed_downgraded == 0`、`inputs_modified is False`；候选 `confirmed is False`、decision 仅 `human_review/rule_reentry_required/blocked`、均 `verification_required=True`。
- second-only 永远只能 `human_review`（A4 分歧、A4 agree 但未校验、A4 不可用/异常、`a4_enabled=False`、弱依据/违规）或 `blocked`（second 自己的 `conclusion_field_leak`）；blocked 不入 H8 triage；永不 `rule_reentry_required`、永不 confirmed。
- primary 无效 → abstain；primary `risk_candidates` 非法 → abstain fail-closed；second 无效/空/非法 → 完全忽略（不参与 A4、不加 union 候选、不影响 primary）；union off（默认/字符串 false/None/mode）不并集；inputs 全程不可变、重复调用确定、改返回结构不回写。
- 范围限制：全部为合成 guard 的确定性单测（零网络/API）；不评价视觉检测准确率/召回，不改 8 帧非盲 shadow 回放结论（本次只读内存复算一致，未重写 replay JSON/MD）；不碰 blind 数据/默认 config/主线；未 commit/push。`tests/test_a4_union_review.py` 中已无 `xfail`/`skip` 标记。
- 复核命令：
  - `python -m pytest tests/test_a4_union_review.py tests/test_fact_candidate_gateway.py -q` → `271 passed`
  - `python -m pytest tests/test_a4_union_review.py -q -rx` → `244 passed`（无 XFAIL/XPASS）
  - `python -m pytest tests/test_a4_union_review.py tests/test_fact_candidate_gateway.py tests/test_claim_disagreement.py tests/test_facts_v2_guard.py tests/test_facts_v2_rule_adapter.py tests/test_human_triage.py tests/test_prelabel_guard.py tests/test_second_opinion_facts_bridge.py tests/test_second_opinion_review.py tests/test_selective_escalation.py -q` → `387 passed`
  - `git diff -- src/fact_candidate_gateway.py` 查看完整修复 diff（1 file changed, 221 insertions(+), 30 deletions(-)）。
