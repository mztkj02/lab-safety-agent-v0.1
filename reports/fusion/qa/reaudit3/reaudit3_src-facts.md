# R3 独立逐行复审 · src-facts（8 文件）

- 审计：`r3-src-facts`（独立复审，只读生产代码）
- 项目：`D:\XHHinfo\projects\lab-safety-agent-v0.1`；branch `1221night`；HEAD `31b872a`
- 时间：2026-12-22（Asia/Shanghai）
- 写入范围：仅本报告、`reports/fusion/qa/reaudit3/probes/repro_r3_src_facts.py` 与 `.out.txt`。**未改** `src/`、`app/`、`ui/`、`tests/`、config（目标 8 文件 `git diff` 为空；工作区里 `src/experience_eval.py` 的改动是别的复审员留下的，不是本报告所为）。
- 方法：用 `read` 的 offset/limit 顺序逐行读完 8 个文件，共 **3569 行**，无跳段；每个结论都做了最小可复现探针；基线相关单测 8 文件 **203 passed in 1.16s**（`.venv\Scripts\python.exe -m pytest tests\test_facts_v2_guard.py tests\test_facts_v2_rule_adapter.py tests\test_active_evidence.py tests\test_active_evidence_rule_evaluator.py tests\test_fact_candidate_gateway.py tests\test_crop_ocr_reentry.py tests\test_focused_review.py tests\test_second_opinion_facts_bridge.py -q`）。
- 结论：**P0=0，P1=0，P2=5，P3=3，共 8 条**（均为当前 HEAD 实测；R2F-01 液体自证 wontfix 边界未重报，R2-SRC-LAB-05 仍在但只备注未重计）。

## 0. 覆盖

| 文件 | 行数 | 已读 | SHA256 前 16 |
|---|---:|---|---|
| `src/facts_v2_guard.py` | 296 | 1–296（全） | `f3783809a4318b52` |
| `src/facts_v2_rule_adapter.py` | 330 | 1–330（全） | `621de0e769acd247` |
| `src/active_evidence.py` | 317 | 1–317（全） | `25c5f13752b6c80d` |
| `src/active_evidence_rule_evaluator.py` | 1104 | 1–1104（全） | `9d0d925a39afa907` |
| `src/fact_candidate_gateway.py` | 602 | 1–602（全） | `9ae42aa98fe229d8` |
| `src/crop_ocr_reentry.py` | 294 | 1–294（全） | `6bee14a69e4ab1b7` |
| `src/focused_review.py` | 363 | 1–363（全） | `d45a5024e11c88c5` |
| `src/second_opinion_facts_bridge.py` | 263 | 1–263（全） | `7346652f1643f89a` |

合计 **3569 行**。另按调用关系只读核对了 `claim_disagreement.from_facts_v2`、`risk_rules`（`_food_rule`/`_zone_for`/`_ppe_rule`/`_package_rule`/`_container_rule`/`_spill_rule`）、`models.RiskFinding.from_dict`、`human_triage.build_triage_queue`、`selective_escalation.EscalationConfig` 的必要片段。

## 1. 总表

| ID | 级别 | 类别 | 位置 | 问题（一句话） | 复现 |
|---|---|---|---|---|---|
| **R3-FACT-01** | **P2** | BUG / fail-closed 崩溃 | `src/facts_v2_guard.py:176`（配合 `:72-80`） | `claimed_flags` 用空普通 dict 调 `_flags_of`，只要 flags 含一个表外词就 `KeyError('flags_offlist')` 逃出 guard | 探针 `guard_offlist_flag_keyerror` |
| **R3-FACT-02** | **P2** | BUG / fail-closed 崩溃 | `src/facts_v2_guard.py:135-139, 58-64` | 超大整数 `conf` / bbox 分量让 `float()` 抛 `OverflowError`（只捕了 TypeError/ValueError），guard 崩溃 | 探针 `guard_huge_int_confidence_overflow` / `..._bbox_overflow` |
| **R3-FACT-03** | **P2** | BUG / 证据丢失 | `src/facts_v2_guard.py:189-193, 221-223` | list 形式 `cls/class_checks` 的重复 `risk_type` 静默 last-wins、无 risk_type 的坏行静默忽略 → 返回 `status=ok, needs_human_review=false, violations={}` | 探针 `guard_duplicate_cls_last_wins` |
| **R3-FACT-04** | **P2** | BUG / fail-open 路由 | `src/fact_candidate_gateway.py:136-157, 163-167, 223-225, 410-434` | 已知 risk_type 在 `risk_candidates` 但 `class_checks` 无该 cell（或 cell 无 valid_object_ids）→ reasons 空、`rule_reentry_required` / tier2 | 探针 `gateway_known_rt_without_class_check` |
| **R3-FACT-05** | **P2** | BUG / 安全门（R896-EV-10 残项） | `src/facts_v2_rule_adapter.py:156-164, 283-290` | 只拦 conclusion_field_leak，不拦 `needs_human_review=True`：guard 已标人审的输出仍可 `rule_upgrade_applied` 到 confirmed | 探针 `adapter_upgrade_despite_guard_human` |
| **R3-FACT-06** | **P3** | BUG / 预算统计 | `src/active_evidence.py:180-184, 190-197, 283-289` | `usage.total_tokens=0` 被当权威用量 → `budget.tokens = attempt_t0 + 0` 把 prompt 预扣退掉；重试两次仍 `tokens=0` | 探针 `active_evidence_usage_zero` |
| **R3-FACT-07** | **P3** | BUG / 校验缺口 | `src/facts_v2_guard.py:90-97, 67-87` | 表外 label（如 `unreadable`）静默变 `""`；非 str/list 的 flags 静默变 `[]`；均不记 violation、`needs_human_review=false` | 探针 `guard_label_offlist_silent` / `guard_bad_flag_shape_silent` |
| **R3-FACT-08** | **P3** | BUG / 畸形 guard 崩溃 | `src/fact_candidate_gateway.py:302-318`（`:311`） | `_stub` 的 `math.isfinite(float(conf))` 对超大整数 confidence 抛 `OverflowError`，走 D_HUMAN→建 stub 时崩 | 探针 `gateway_stub_huge_confidence_human` |

复现入口（一次跑完，输出已存 `.out.txt`）：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe reports\fusion\qa\reaudit3\probes\repro_r3_src_facts.py
```

---

## 2. 逐条详情

### R3-FACT-01 · P2 · BUG / fail-closed 崩溃 — `_flags_of(row, {})` 对表外 flags 抛 `KeyError`

- **位置**：`src/facts_v2_guard.py:176`（`"claimed_flags": _flags_of(row, {}), "claimed_label": _label_of(row)`）；`_flags_of` 在 `:72-75`（字符串分支）/ `:76-80`（list 分支）执行 `violations["flags_offlist"] += 1`。
- **触发条件**：任一 inventory 行 `flags` 为逗号字符串或 list，且含一个不在 `{"liq","heat","comb"}` 的词（真实 VLM 很可能写 `liquid`、`flammable`、`combustible` 等近义词；或纯拼写错）。先前 `_flags_of(row, violations)` 用 `defaultdict` 没崩，随后 `claimed_flags` 再调一次时传的是普通 `{}` → `KeyError('flags_offlist')`。
- **复现**（探针 `guard_offlist_flag_keyerror`）：

```python
from facts_v2_guard import guard_facts_response
import json
raw = {"inv": [{"id": "o1", "region": "center", "category": "container",
               "flags": "liq,bogus", "evidence": "容器内有液体", "conf": 0.9}],
       "cls": {"reagent_management": "candidate_objects:o1"}}
guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
# -> KeyError: 'flags_offlist'（facts_v2_guard.py:176）
```

  实测输出：`EXC KeyError KeyError('flags_offlist')`。
- **影响**：`guard_facts_response` 的公开契约是“截断/坏 JSON/非法字段都返回结果并 fail-closed”，不是抛异常。任意带一个表外 flag 的模型输出（不是罕见畸形，而是最常见的 schema 漂移）会让整个 guard 调用、回放脚本/未来接线的主链直接抛错；原本应得到的 `violations.flags_offlist` + `needs_human_review=True` 审计也丢失。这是解析器输入可触发的 DoS/可用性缺陷（影子链路，P2）。
- **最小修法**：`claimed_flags` 传 `defaultdict(int)`（文件已 import `defaultdict`）；或把 `_flags_of` 的自增改为 `violations["flags_offlist"] = violations.get("flags_offlist", 0) + 1`，让普通 dict 也可用。建议同时保留 `claimed_flags` 含坏词，不要丢审计。回归测试：`flags="liq,bogus"` 与 `flags=["liq","bogus"]` 都应返回 `status="ok"`、`violations["flags_offlist"]>=1`、`needs_human_review=True`，且不抛异常。
- **信心**：确认（已实测）。

### R3-FACT-02 · P2 · BUG / fail-closed 崩溃 — 超大整数 confidence/bbox 触发未捕获 `OverflowError`

- **位置**：`src/facts_v2_guard.py:135-139`（`try: conf = float(conf_raw)`，`except (TypeError, ValueError)` 不含 `OverflowError`）；`:58-64` 的 `_valid_bb`（`:61` `[float(x) for x in v]` 无任何 try；`_num` 对任意大 int 返回 True）。
- **触发条件**：VLM 输出 JSON 里 `conf` 或 `bb` 分量是超大整数（如 `10**400`，JSON 是合法的；`1e400` 会变 inf 走既有 finite 校验，但整数字面量不会）。
- **复现**（探针 `guard_huge_int_confidence_overflow` / `guard_huge_int_bbox_overflow`）：把 `conf` 或 `bb=[0,0,10**400,1]` 用 `json.dumps` 后喂 `guard_facts_response(..., risk_types=["reagent_management"])` → 两次都 `OverflowError('int too large to convert to float')`，栈顶分别是 `:136` 与 `:153→:61`。实测输出见 `.out.txt`。
- **影响**：同 R3-FACT-01 的 fail-closed 契约破坏。属 R896-EV-05（confidence NaN/Inf/越界）修复的残口：那次只加了 `TypeError/ValueError` 与 finite 检查，没覆盖 `OverflowError`；bbox 路径 `_valid_bb` 更没有异常保护。解析器在进入 `math.isfinite`/范围判断前就崩，调用方拿不到 `needs_human_review=True` 的兜底结果。
- **最小修法**：`except (TypeError, ValueError, OverflowError)`；`_valid_bb` 把 `[float(x) for x in v]` 包 `try/except (TypeError, ValueError, OverflowError): return None`（或先限制 int 绝对值再 float）。回归测试：`conf=10**400`、`bb` 任一分量 `10**400` 都返回 `status="ok"` + `confidence_invalid`/`invalid_bbox` violation，不抛。
- **信心**：确认（已实测）。

### R3-FACT-03 · P2 · BUG / 证据丢失 — list 形式 `class_checks` 重复 `risk_type` 静默 last-wins，坏行静默忽略

- **位置**：`src/facts_v2_guard.py:189-193`：

```python
elif isinstance(raw, list):
    for row in raw:
        if isinstance(row, Mapping) and row.get("risk_type"):
            table[str(row["risk_type"])] = row   # 同 key 后写覆盖前写，无计数
```

  以及 `:221-223` 的 extra 检查只对 `rt not in result` 计数，覆盖掉的旧行/无 risk_type 的行完全不留痕。
- **触发条件**：模型按 guard 自己支持的 list 形式返回 `cls`/`class_checks`，同一 `risk_type` 出现两条（很常见的 LLM 不一致，例如先 `candidate_objects:o1` 后 `checked_not_found`），或混入缺 `risk_type` 的行。`guard_facts_response` 的 `risk_types` 仍按传入 expected 走 `missing_class_check`（该键存在所以不报）。
- **复现**（探针 `guard_duplicate_cls_last_wins`）：`inv` 有 o1（container/label absent/evidence 正常/conf 0.9），`cls` 为 list：`[{risk_type: reagent_management, state: candidate_objects, object_ids:["o1"]}, {risk_type: reagent_management, state: checked_not_found}]`，`risk_types=["reagent_management"]`。实测返回：

```json
{"status": "ok", "needs_human_review": false, "violations": {},
 "class_checks": {"reagent_management": {"state": "checked_not_found", "object_ids": [], "source_state": "checked_not_found", "reason": ""}},
 "risk_candidates": []}
```

  即模型前一条明确的 candidate 被后一条静默吞掉，guard 还宣称 clean ok、不需要人审。把顺序反过来则会静默取 candidate，同样无 violation。
- **影响**：`facts_v2_guard` 是面向不可信模型输出的 fail-closed 解析器，遇到自相矛盾的重复 class check 应标 `needs_human_review=True`（至少 violation）。现在既可能把真候选丢成 `no_candidate`（漏报），也可能把冲突压成“干净结果”让 gateway/统计误判 clean。**去重说明**：R2-CLAIM-01 已记录 `claim_disagreement.from_facts_v2` 对重复 cls 的 last-wins（另一函数、另一消费路径）；本条是 `facts_v2_guard` 自身解析器把重复/坏行静默接受为 clean ok，R2 报告未覆盖。
- **最小修法**：list 分支维护 `seen: set`：重复 `risk_type` → `violations["duplicate_class_check"] += 1`，该 rt 置 `unable_to_check`（`reason="duplicate_class_check"`）；`not isinstance(row, Mapping)` 或 `risk_type` 缺失/空白 → `violations["invalid_class_check_row"] += 1`。不要 last-wins。回归：上述重复与坏行用例都 `needs_human_review=True` 且 `risk_candidates` 不含被冲突的 rt。
- **信心**：确认（已实测）。

### R3-FACT-04 · P2 · BUG / fail-open 路由 — 已知 risk_type 缺 `class_checks` cell 仍判最强档 `rule_reentry_required`

- **位置**：`src/fact_candidate_gateway.py:136-157`（`_candidate_signals` 的 cell 缺省为 `{}` 时不产生任何 reason）；`:163-167` 与 `:223-225`（`if not objs: return []`，注释称“binding_missing 已由 _candidate_signals 处理”，但那只在 guard 自己置了 `binding_missing` 时成立）；`:410-434`（reasons 空 → `D_REENTRY`）。
- **触发条件**：手写/持久化/旧版本/上游合并的 guard：`status="ok"`、`risk_candidates` 含一个**在 `_KNOWN_RISK_TYPES` 内**的 rt（如 `reagent_management`），但 `class_checks` 没有该 rt 的 cell（`{}`），或 cell 只有 `{"state":"candidate_objects"}` 而没有 `valid_object_ids`/`binding_missing`/`weak_evidence` 字段；`needs_human_review=False`、`violations={}`、`inventory` 空/无绑定对象。
- **复现**（探针 `gateway_known_rt_without_class_check`）：

```python
gate_fact_candidates(
    {"status": "ok", "risk_candidates": ["reagent_management"], "inventory": [],
     "class_checks": {}, "violations": {}, "needs_human_review": False},
    cfg={"enabled": True, "a5_enabled": False, "a8_enabled": False})
# 实测：candidate.decision == "rule_reentry_required", reasons == [], tier_hint == "tier2"
```

- **影响**：模块文档承诺“弱证据 / binding_missing / … → human_review”；这里一个自称候选、但没有任何绑定对象/绑定信息的 guard 反而拿到最强档 `rule_reentry_required`（tier2）且 reasons 为空，审计看不出未匹配。正常 `guard_facts_response` 输出不会缺 cell（它用同一 cls 生成 rc），但 `gate_fact_candidates` 的公开契约和既有 R896-EV-06/07 的“畸形 guard 也 fail-closed”防线明确接受任意 guard_result。**与 R896-EV-07 区分**：那条修的是未知/大小写不一致 rt（`unknown_rt` 白名单）；本条 rt 在白名单内，所以 `unknown_rt=[]`，仍走空 cell。
- **最小修法**：在 `_candidate_signals` 开头加：`if not isinstance(cell, Mapping) or not cell: reasons.append("class_check_missing")`；`elif cell.get("state") != "candidate_objects": reasons.append("state_not_candidate")`；`elif not _valid_object_ids(cell): reasons.append("binding_missing")`。回归：缺 cell / cell 无 valid_object_ids 都 `human_review` + 明确 reason；正常 guard 回归不变。
- **信心**：确认（已实测）。

### R3-FACT-05 · P2 · BUG / 安全门 — adapter 只拦 conclusion_field_leak，仍无视 `needs_human_review=True`，可权威升级到 confirmed

- **位置**：`src/facts_v2_rule_adapter.py:156-164`（`build_facts_patch` 只看 `guard_status != "ok"` 和 `violations["conclusion_field_leak"]`，之后直接进入绑定/映射）；`:283-290`（`if outcome not in _EXCLUDED_OUTCOMES:` 就调 `apply_rule_reentry`）。`audit["needs_human_review"]` 只被抄进审计字段（`:148`），没有参与判定。
- **触发条件**：guard `status="ok"` 但 `needs_human_review=True`（任何 violation 都置真，例如一条 dangling object id、confidence_offanchor、region_offlist），同时绑定对象本身证据自洽；`allow_rule_upgrade=True`（适配器可选的显式开关）。当前 `second_opinion_vlm` 来源让 reagent 至多 uncertain，但 `food_or_drink` 的规则不设来源门。
- **复现**（探针 `adapter_upgrade_despite_guard_human`）：

```python
raw = {"inv": [{"id":"o1","region":"center","category":"food_drink",
                "evidence":"实验台面上有一袋面包","conf":0.9}],
       "cls": {"food_or_drink": "candidate_objects:o1,ghost"}}
g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["food_or_drink"])
# g: status=ok, violations={"dangling_object_ids":1}, needs_human_review=True
base = {"risk_type":"food_or_drink","rule_id":"RR-FOOD-LAB-001","status":"uncertain",
        "severity":"uncertain","confidence":0.5,"evidence":"原始不确定"}
run_rule_reentry_shadow(base, {"scene_zone":"实验区"}, g, allow_rule_upgrade=True)
```

  实测：`outcome="rule_upgrade_applied"`, `applied=True`, `rule={"rule_id":"RR-FOOD-LAB-001","status":"confirmed","severity":"medium","confidence":0.9}`；同时 `guard.needs_human_review=True`、`guard.violations={"dangling_object_ids":1}`。另测 `build_facts_patch` 对 `confidence_offanchor+dangling_object_ids` 的 guard 直接 `outcome="patch_built"`。
- **影响**：guard 已明确要求人审的输入，适配器仍产出 patch 并在开关打开时用真实 `evaluate_risk` 把原 uncertain finding 升级为 confirmed（规则权威写回）；与 gateway 的 `guard_needs_human_review → human_review` 语义不一致，属于安全门漏。**去重说明**：这是 R896-EV-10（“无视 guard 的 conclusion_field_leak / needs_human_review”）的**残项**——R896 的修复只加了 `guard_blocked_conclusion_field_leak`，`needs_human_review` 一半未修；请 lead 按去重口径决定是否计新。
- **最小修法**：在 `:156` 的 `guard_status != "ok"` 之后加 `if guard_result.get("needs_human_review") is not False: audit["outcome"]="guard_needs_human_review"; return audit`（或对 `violations` 非空一律阻断；把新 outcome 加入 `_EXCLUDED_OUTCOMES`）。回归：needs_human=True + 上述 raw 断言 outcome 阻断、evaluator 调用 0 次；正常 guard 不回归。
- **信心**：确认（已实测）。

### R3-FACT-06 · P3 · BUG / 预算统计 — `usage.total_tokens=0` 被当权威用量，退掉 prompt 预扣

- **位置**：`src/active_evidence.py:180-184`（`_usage_tokens` 的 `value >= 0` 接受 0）；`:190-197`（`_reported_usage_total` 原样返回 0）；`:283-287`（`budget.tokens = attempt_t0 + reported` 用“权威 total”替换本 attempt 的 prompt 预扣，0 会把预扣全额退掉）；`:290` 的 `budget.tokens > budget.max_tokens` 因此永假。
- **触发条件**：外部 LLM/网关返回 `usage.total_tokens == 0`（或任何小于 `prompt_tokens` 的 total，例如只报 completion tokens 的错误实现）。`run_active_evidence` 的 `_parse_result` 仍会按内容判 invalid/valid 并走重试。
- **复现**（探针 `active_evidence_usage_zero`）：fake llm 第 1 次返回 `{"bogus":1,"usage":{"total_tokens":0}}`（invalid_payload→重试），第 2 次返回 `{"facts":{"label_status":"missing"},"usage":{"total_tokens":0}}`；cfg `enabled=True,max_requests=1,max_calls=3,max_tokens=100000,max_retries_per_request=1`。实测：`calls=2, budget.calls=2, budget.tokens=0, budget.remaining.tokens=100000, result.status="adopted", attempts=2, tokens=0`。
- **影响**：token 预算被“免费”刷新：每次 retry 后 `tokens` 归零，`max_tokens` 护栏形同虚设（最多可按 `max_calls` 打满调用）；预算审计与真实消耗不符。需要 provider 给出 0/偏小 total，故 P3。属 R896-EV-11 修复（`attempt_t0 + reported` 替换预扣）的边界：该公式默认 reported 是可信且 ≥ 本次 prompt。
- **最小修法**：仅当 `reported > 0`（最好还 `>= prompt_tokens`）才把它当权威 total；否则保留本次 prompt 预扣并 `charge_tokens(resp_tokens)`（或 `budget.tokens = attempt_t0 + max(reported, prompt_tokens)`）。回归：`total_tokens=0` 时两次调用的 `budget.tokens > 0`、`remaining.tokens` 递减；正常 total=60 的 EV-11 用例保持 60。
- **信心**：确认（已实测）。

### R3-FACT-07 · P3 · BUG / 校验缺口 — 表外 label 与非 str/list 的 flags 静默丢，不记 violation、不升人审

- **位置**：`src/facts_v2_guard.py:90-97`（`_label_of`：`text = str(raw or "").strip().lower(); return text if text in LABELS else ""`，无 violation）；`:67-87`（`_flags_of`：`raw` 既不是 str 也不是 list/tuple 时两分支都不进，直接 `return flags`，无 violation）。
- **触发条件**：模型给出 schema 外的 label 值（很常见的近义词 `unreadable`、`blurred`、`occluded` 等）或 flags 写成对象（`{"liq": true}`）/ 数字 / 其它类型。
- **复现**（探针 `guard_label_offlist_silent` / `guard_bad_flag_shape_silent`）：
  - `label="unreadable"`、`ev="容器标签看不清"`、`conf=0.9` → `{"status":"ok","needs_human_review":false,"violations":{},"label":""}`（inventory 的 label 被清空）。
  - `flags={"liq":true}`、`label="absent"`、`ev="容器标签缺失"` → `{"status":"ok","needs_human_review":false,"violations":{}}`（flags 为空）。
  对比：region/category 表外、confidence off-anchor、bbox 非法都会记 violation 并置 `needs_human_review=True`；label 和 flags 类型这两条路径却静默。
- **影响**：guard 自称 fail-closed 归一化器，却把 schema 漂移静默吞掉，输出 `status=ok, needs_human_review=false`，上层（gateway / 回放统计 / 后续接线）无法区分“模型说 readable”与“模型给了表外枚举被丢弃”。对 `label="unreadable"` 这类近义词会直接丢候选证据（gateway 的 `_semantic_basis_reasons` 随后还会因缺 label 风险事实转 human，属于保守兜底，所以 P3）。
- **最小修法**：`_label_of` 遇到非空且不在 `LABELS` 的 label 时记 `violations["label_offlist"] += 1`（返回 "" 仍可）；`_flags_of` 对非 None、非 str/list/tuple 的 raw 记 `violations["flags_bad_shape"] += 1`。`guard_facts_response` 末尾已有的 `any(violations.values()) → needs_human=True` 会自动生效。回归：上述两种输入均 `needs_human_review=True` 且有对应 violation；合法枚举不受影响。
- **信心**：确认（已实测）。

### R3-FACT-08 · P3 · BUG / 畸形 guard 崩溃 — `_stub` 对超大整数 confidence 抛 `OverflowError`

- **位置**：`src/fact_candidate_gateway.py:302-318`，尤其 `:311`：`if isinstance(conf, (int, float)) and not isinstance(conf, bool) and math.isfinite(float(conf)): confs.append(float(conf))`（无 try）。`conf` 取自 `by_id[...]["confidence"]`，对 hand-built/persisted guard 不做数值清洗。
- **触发条件**：guard `needs_human_review=True`（或任一 reason 使候选进 D_HUMAN）且 `valid_object_ids` 绑定的对象 `confidence=10**400` 之类超大整数 → 进 `_enforce` 后构造 stubs 时 `_stub` 崩。
- **复现**（探针 `gateway_stub_huge_confidence_human`）：`{"status":"ok","risk_candidates":["reagent_management"],"inventory":[{"id":"o1","category":"container","label":"absent","evidence":"标签缺失","confidence":10**400}],"class_checks":{"reagent_management":{"state":"candidate_objects","valid_object_ids":["o1"]}},"violations":{"x":1},"needs_human_review":true}`，`gate_fact_candidates(..., cfg={"enabled":True,"a5_enabled":False,"a8_enabled":False})` → `OverflowError('int too large to convert to float')`。
- **影响**：同一畸形 guard 本应返回 `human_review` 队列；现在在 `_stub` 的 `float(conf)` 直接崩，整批候选/路由/队列都没了。正常 `guard_facts_response` 会把非法 confidence 归一为 0.0（R896-EV-05），所以仅保存回放/手写 guard 触发，P3。
- **最小修法**：`:310-312` 用 try/except `(TypeError, ValueError, OverflowError)` 包 `float(conf)`，非法则跳过（不计入 confs，最终 0.0）；或复用 `facts_v2_guard` 的有限性校验。回归：上述 guard 不再抛，且 decision 为 human_review。
- **信心**：确认（已实测）。

---

## 3. 去重 / 既有记录核对（未重报）

- **R2F-01（generic spill 液体三元组自证 confirmed）**：wontfix 设计边界，**未重报**；本次没有对 `active_evidence_rule_evaluator` 的 generic spills 路径报任何新问题。
- **R2-SRC-LAB-05（focused_review storage fallback 无 confidence/evidence 门）**：当前 `src/focused_review.py:47,228-232,290-298,344-349` 仍与 R2 记录一致（`_flammable_storage_hit` 仍不看 confidence/evidence）。属 R2 已记录未修 P2，**只备注，不重计**。
- **R2-CLAIM-01（claim_disagreement 重复 cls last-wins）**：已记录，未重报；本报告 R3-FACT-03 是 `facts_v2_guard` 自己解析 list 形式 cls 时把重复/坏行静默接受为 clean ok（不同文件/函数/消费路径），已在条目内注明。
- **R896-EV-10（adapter 无视 needs_human_review）**：R2 未收录；R896 记录为已修但只修了 `conclusion_field_leak` 一半，`needs_human_review` 一半在 HEAD 仍可复现（R3-FACT-05，已标注残项）。R896-EV-05（confidence NaN/Inf）的 `OverflowError` 残口 → R3-FACT-02；R896-EV-11（token 重复计）的 `total_tokens=0` 边界 → R3-FACT-06；R896-EV-07（未知/大小写 rt）之后的“已知 rt 缺 class_checks cell” → R3-FACT-04（已注明区分）。
- **R2F-02（active_evidence 字符串布尔配置）**：当前 `_flag`/`_merge_cfg` 已修，未重报；核对 `enabled="false"` 等路径正常。
- **R2-SC-* / R2-UI-* / R2-EV-* 等**：与本组 8 文件无关，未重复。

## 4. 已逐行核对、未发现新缺陷的点（摘要）

- `facts_v2_guard.py`：finish_reason 截断/空/坏 JSON 的 fail-closed 返回；`evidence_missing = not ev`（R896-EV-04）；confidence finite/0..1（R896-EV-05 主路径）；空 inventory 强制 checked_not_found→unable_to_check；悬空/无效 object id；结论字段泄漏计数；`unsupported_properties` 清空 label/flags 并留 claimed_*；bbox 归一化范围校验（除 OverflowError 外）；mapping 形式 cls。
- `facts_v2_rule_adapter.py`：`SUPPORTED_RISK_TYPES` 白名单与 unsupported reason（R896-EV-09 修后）；`_exclusion_reason` 排除 evidence_missing/unsupported；只映射规则既有词；来源固定 `second_opinion_vlm`、label_check_complete=False、check_type 非专用；`normalize_facts_input` 对 guard-schema 的深拷贝；不改入参。
- `active_evidence.py`：`_flag` 严格布尔；`EvidenceBudget` 上限/快照；`_call_with_timeout` 信号量（R896-EV-12）；usage 替换预扣主路径（R896-EV-11）；`apply_rule_reentry` 只升不降/rule_id+risk_type 一致/conf 校验（R896-EV-15）；超时/异常/非法 JSON 的失败路径；不改入参。
- `active_evidence_rule_evaluator.py`：envelope 白名单/双向互斥/禁止嵌套字段/`observed` 只接受结构化 evidence；provenance 中和（source/check_type/identity_verified…）；append-only id 冲突；只升不降、同 rule_id/同 risk_type、归因 baseline 门、quality 门、证据链/confidence 校验；深拷贝输入；异常全兜底。
- `fact_candidate_gateway.py`：disabled no-op；abstain/no_candidate 早退；`_risk_candidates` 校验；`_usable_second` 过滤；A4 只比 cls（文档 §A4）；union second-only 永远 human；`_enforce` 不变式/幂等/汇总重算；max_items 降级截断（R896-EV-08）；provenance/risk_candidates allowlist（R896-EV-06/07）。
- `crop_ocr_reentry.py`：`bbox_space` 选择与 norm 缩放（W3-BR-07 修后）；占位符精确匹配（W3-BR-08 修后）；不 clamp、越界/退化框拒；OCR 异常/超时/低置信/空文本不造 missing 事实；`max_crops`；不改 base/输入。
- `focused_review.py`：各 risk_type 的 confidence/evidence 门（W3-BR-06 修后）；PPE 被显式 discard（缺结构化 ppe_check 的已知边界）；所有产出固定 uncertain+needs_human_review；storage fallback 见 R2-SRC-LAB-05（不重报）。
- `second_opinion_facts_bridge.py`：`_validate_patch` 整包拒收/append-only；`_find_forbidden`；`_assess` 权威性/质量码；weaker/upgrade/allow_rule_upgrade；same 去重；arbitration.input/prior_post_arbitration 保留；不修改入参（R2 已逐行核对，本次未找到新的可复现 bug）。

## 5. 复现产物

- 探针脚本：`reports/fusion/qa/reaudit3/probes/repro_r3_src_facts.py`
- 实测输出：`reports/fusion/qa/reaudit3/probes/repro_r3_src_facts.out.txt`（含每条 EXC/JSON；`EXC OverflowError` / `EXC KeyError` 即对应条目复现）
- 基线：相关 8 个测试文件 203 passed（未改任何测试）。
