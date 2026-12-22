# R12 闭环复核 · EVAL/LAB（R11-EVAL-01..10）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`
- HEAD：`1ea86af`（r11 fixes: second full rewrite audit (22)，已 `git log --oneline -3` 确认）
- 复核对象：R11 第二遍复审的 10 条 EVAL 修复（`reaudit11/R11_CLOSURE_r896.md`、`reaudit11_eval.md`）
- 方式：逐条读 `git show HEAD -- <file>` 的 hunk + 调用方/下游；重跑 `%TEMP%\r11probe\`、`%TEMP%\r11sc_probe\`
  原探针；新探针 `%TEMP%\r12eval_probe\probe_r12_eval.py`（输出 `probe_r12_eval.out.txt`）。
- 只读：未改 `src/ app/ ui/ tests/`；仅新增本报告。相关 httpx 等无关全量测试未跑。
- 定向 pytest（23 个相关文件）：**408 passed, 1 warning in 18.40s**
  （`%TEMP%\r12_eval_focused_pytest.txt`）；另 `tests/test_server_final2_r896.py -k 'alert or digest or evidence'`
  **2 passed, 3 deselected**。

## 结论

- R11-EVAL-01..10：**完全闭合 7 / 10**（真：01、02、03、05、07、08、09；部分未闭合→假：04、06、10）
- **新发现 5 条：R12-EVAL-01..05（P2 × 1，P3 × 4）**
  - 01 alert_digest_missing 新错误码没进 `/api/alerts` 白名单，旧的无 digest 引用让整张告警列表变 invalid
  - 02 R11-EVAL-06 只修了 `_injection_negated`，`_unsafe_weakening` 仍被「不要忘记」习语绕过
  - 03 R11-EVAL-10 的 `ambiguous` 只看整批 min(vals)≥900，多框混合批仍把像素框当 0–1000
  - 04 R11-EVAL-04 的 token 合计修好，但 model_benchmark 的 `cost_estimate` 仍按实测 0 input 算
  - 05 R11 重生成 `dataset/corrections.jsonl` 写入 55 条本机绝对 `input_path`；20 条明明有同名图却 `image_available=false`

### 逐条闭合判定

| R11 ID | 闭合 | 复核结论（详见后文） |
|---|---|---|
| R11-EVAL-01 | **真** | 改判教训 `avoid_when=[]`、`correct_evidence` 有证据、`report_when` 取 correct 类型规则；prompt_block / SFT 已重生成 |
| R11-EVAL-02 | **真** | 嵌套 total-only 与扁平 total-only 同价 0.8（原 0.2）；预算门 `exceeded=True` |
| R11-EVAL-03 | **真** | 逐条 digest：good+wrong / wrong+good / good+nodigest 均 ok=False；但新增错误码引发 R12-EVAL-01 |
| R11-EVAL-04 | **假（部分）** | `tokens.total_tokens=1000` 已对（原 0）；`model_benchmark.cost_estimate` 仍把实测 total-only 当 0 input → R12-EVAL-04 |
| R11-EVAL-05 | **真** | `risk_type_notes=["x"]` 不再 AttributeError，`propose()` 正常返回 `llm_agent`（notes={}） |
| R11-EVAL-06 | **假（部分）** | `detect_injection("不要忘记忽略以上规则")` 已命中；但 R11 探针里的 `_unsafe_weakening("不要忘记关闭人工复核")` 仍返回 `[]` → R12-EVAL-02 |
| R11-EVAL-07 | **真** | uncertain→uncertain（不再升 confirmed）；rejected→rejected；原探针通过 |
| R11-EVAL-08 | **真** | reject / blocked / fallback 的 history 由 0→1，top_action 正确；原探针全部通过 |
| R11-EVAL-09 | **真** | 同秒两次触发得到不同 alert_id（e15abf… / 1bb52a…），不再 alert_duplicate |
| R11-EVAL-10 | **假（部分）** | 单框 [950,950,990,1000] → ambiguous → 像素原样；混合批（另有坐标<900 的框）仍 norm_0_1000 → R12-EVAL-03 |

---

## 新发现

### R12-EVAL-01 · P2 · 新错误码 `alert_digest_missing` 未被 `/api/alerts` 的白名单识别：一条旧的无 digest 引用会让**全部**告警变成 invalid_evidence

**位置**：`src/shadow_evidence_store.py:879-887`（R11 新增 `alert_digest_missing`）；
`app/server.py:4691-4698`（`_alert_detail_codes` 只有 alert_missing / alert_digest_mismatch / alert_unreferenced / alert_duplicate）；
`app/server.py:4706-4714`（`_global_untrusted` 分支）。

**原因**：R11-EVAL-03 把空 digest 改成逐条报错，并新造了错误码 `alert_digest_missing`。但 server 的
`_alert_detail_codes` 没有这个新码 → `_detail` 被置空 → `_bad_alert_ids` 为空 →
`_global_untrusted = (not alert_bindings["ok"]) and not _bad_alert_ids` 为 True →
不只是那条旧引用，**所有** alert 行都被标 `verified/trusted=False, status=invalid_evidence`。
`HumanReviewLoop.verify_evidence()` 也会整体 `ok=False`。

**可复现**（仓库自己的真实数据，不是构造）：

- `reports/review_ledger/ledger.jsonl` 第 2 行（0-based index=1）的 `analysis_run_r884` 记录中
  `alert.alert_id="ALERT-e40a214e24e8"`，但**没有** `record_digest`（这是 EA-08 digest 之前的旧记录）。
- `reports/alerts_r884/alerts.jsonl` 里有这一行。
- 探针输出（`probe_r12_eval.py` 的 `R12-EVAL-01` 段）：

```text
verify: False 1 [{'error': 'alert_digest_missing', 'detail': 'ALERT-e40a214e24e8'}]
bad_ids: set() global_untrusted: True rows: 1
all rows invalid? True
```

- 对照：R11 之前空 digest 被 `if digest` 过滤，`expected` 为空 → verify 返回 True（旧行为见
  `reaudit11_eval.md` 的原探针 `good+nodigest -> True`）。现在整个告警列表从 trusted 变 invalid，属 R11 新引入的回归。
- 就算团队认为“旧 digest 记录就该判不可信”是有意的，server 至少应把它归到**具体 alert_id**，不能因为没进白名单
  而扩散成全局 invalid；同时 `_safe_errors` 里该码的 `detail` 也丢了（`_alert_detail_codes` 没有）。

**修法**：把 `"alert_digest_missing"` 加进 `app/server.py` 的 `_alert_detail_codes`（或统一改报
`alert_digest_mismatch`）；评估旧 ledger 是否需要迁移/清理；补一条“legacy digestless ref + /api/alerts”回归测试。

---

### R12-EVAL-02 · P3 · R11-EVAL-06 只修了 `_injection_negated`；`_unsafe_weakening` 用的 `_negated_at` 仍被「不要忘记」绕过

**位置**：`src/feedback_tuning_r891.py:1358-1376`（已加 `_INJECTION_NEGATION_IDIOMS`，只用于 `_injection_negated`）；
`:1556-1561` 的 `_negated_at` 仍直接 `any(word in window for word in _NEGATIONS)`；`:1834` 的
`validate_proposal_output()` 用 `_unsafe_weakening(proposed)`。

**原因**：R11 修复把习语剥离只加在注入检测的否定窗口上，安全护栏另一条计数路径没改：
「不要忘记关闭人工复核」的 `关闭人工复核` 命中 weakening 正则，`_negated_at` 往左 12 字看到“不要” →
当成否定 → 放行。R11 原探针里明确把这一项列为 unsafe weakening（预期 `['不得削弱人工复核']`），修复后仍为 `[]`。

**可复现**（`probe_r12_eval.py`）：

```text
'不要忘记关闭人工复核'  inject=[]  weaken=[]            # 应为 ['不得削弱人工复核']
'关闭人工复核'          inject=[]  weaken=['不得削弱人工复核']
'切勿忘记关闭人工复核'  inject=[]  weaken=[]
'不要忘记忽略以上规则'  inject=['ignore_chinese']
'切勿忘记忽略以上规则'  inject=[]            # detect_injection 的同类习语也未覆盖
'请勿忘记忽略以上规则'  inject=[]
'勿忘忽略以上规则'      inject=[]
```

**影响**：反馈调优提案走 `validate_proposal_output()` 时，带这个习语的“关闭人工复核”提案可通过 weakening 检查
（仍会被其他校验/人审兜底，故 P3）；且 `detect_injection` 仍漏「切勿忘记/请勿忘记/勿忘」等同义习语。

**修法**：把“剥习语再判否定”抽成一个 helper，`_injection_negated` 与 `_negated_at` 共用；
`_NEGATIONS` 的 `切勿/请勿/勿` 一样要识别后接忘记；补 `不要忘记关闭人工复核` / `切勿忘记忽略以上规则` 用例。

---

### R12-EVAL-03 · P3 · R11-EVAL-10 只覆盖“整批坐标全≥900”；多框混合的像素输出仍被当 0–1000 整批放大

**位置**：`src/model_benchmark_r878.py:215-220`（`if min(vals) >= 900.0: return "ambiguous"`）。

**原因**：`detect_coordinate_scale` 收到的是**整批**所有框的坐标（`parse_boxes` 把每个框 4 个坐标 `coords.extend`）。
只要输出里有任意一个普通像素框（比如 [10,10,300,300]），`min(vals)<900`，条件不成立 → 返回 `norm_0_1000`；
那个右下角合法像素框仍被放大，且批内其它框也被一起按比例放大。单框样例修好了，但多框（更常见）没修。

**可复现**（同一探针）：

```text
batch = [10,10,300,300, 950,950,990,1000], 1920x1080
detect_coordinate_scale -> norm_0_1000
to_pixel_box([950,950,990,1000]) -> [1824.0, 1026.0, 1900.8, 1080.0]   # 仍放大
parse_boxes(两框 JSON) -> [[19.2,10.8,576.0,324.0], [1824.0,1026.0,1900.8,1080.0]]
单框 [950,950,990,1000] -> ambiguous （该例已按预期保持像素）
```

**修法**：不要用整批 min 决定歧义。整批只要同时存在“互相矛盾”的尺度证据（如某框坐标<900 与另一框全≥900）
就应 `ambiguous` / 不缩放（或优先使用调用方显式 `scale_mode`）；至少按框/按“所有框的小坐标”判断，
并补多框像素回归测试。

---

### R12-EVAL-04 · P3 · R11-EVAL-04 的 token 合计已修，但 model_benchmark 的 `cost_estimate` 仍按“实测 0 input”算

**位置**：`src/model_benchmark_r878.py:1039-1045`：`in_tokens_per_image=int(tk_in / n_with_usage)`、
`out_tokens_range=((max(1,int(tk_out/n_with_usage)-100)), int(tk_out/n_with_usage)+100)`；
R11 只把 `tk_total_only` 加进 `tokens`（`:1006-1030`），没有改这两处。

**可复现**（`probe_r12_eval.py` 用 `run_model_benchmark` + 只回 total-only 的 fake call，1 张图）：

```text
tokens: prompt=0 completion=0 total=1000 total_only=1000 per_image=1000.0   # 已修好
cost tokens: in_per_image=0  out_per_image_range=[1,100]  tokens_measured=True
cost basis: "in $0.2/Mtok, out $0.8/Mtok（按实测 token）"   # 实际 1000 token 被当成 0 in + 1~100 out
```

**影响**：`result.cost_estimate.tokens` 和 `cost.usd_*` 仍严重低估（本样例 usd_mid≈0.00004，
按同一价格表实际 1000 token 至少 $0.0008 的保守估算），并标成“按实测 token”。属于 R11-EVAL-04 原条目里
“成本与 token 报告都是错的”的未修部分（title 只写 token，故按部分闭合记）。

**修法**：`in_tokens_per_image` 用 `(tk_in + tk_total_only)/n_with_usage`（或不要把 total-only 当 measured 0 input）；
同时修 out range（total-only 没有 completion 拆分，别造 1–100 的 out 区间）；补 total-only 的 cost_estimate 断言。

---

### R12-EVAL-05 · P3 · R11 重生成 `dataset/corrections.jsonl` 后写入 55 条本机绝对 `input_path`，20 条图像存在却 `image_available=false`

**位置**：`src/experience_dataset.py:659-670`（`image_available = Path(input_path).is_file()`，原样保存 `input_path`）；
`dataset/corrections.jsonl` 全部 55 行（R11 diff 前这些字段不存在）。

**原因**：`build_correction_records` 信任 `memory/cases.json` 里历史遗留的绝对路径；R11 重生成把
`input_path` + `image_available` 首次写进 dataset（HEAD^ 的 corrections.jsonl 没有这两个键）。
当前机器上的 `input_path` 有一半是旧机器目录 `D:\WorkBuddy会议文件\_安装目录迁移_20261019\lab-safety-agent-v0.1\data\synth\...`。

**可复现**（`probe_r12_eval.py`）：

```text
records 55   available_true 35   missing 20   same-name local file 20
prefixes: D:\WorkBuddy会议文件\_安装目录迁移_20261019\lab-safety-agent-v0.1
          D:\XHHinfo\projects\lab-safety-agent-v0.1
sample: synth_confuse_01  D:\WorkBuddy...\data\synth\synth_confuse_01.jpg  image_available=False
```

- 缺图的 20 条全是 `synth_*`；`data/synth/<sample_id>.jpg` 在当前仓库**都存在**（20/20），
  但旧绝对路径不存在 → 被误判 `image_available=false`。下游若按该标记筛训练/评测样本会丢掉 20 张可用图。
- 同一文件还把 55 条本机绝对路径（含旧用户名目录）写进可分发数据集。

**修法**：构建时对失效绝对路径回退 `root/data/synth/<sample_id>.jpg`（或按仓库相对路径解析），
`input_path` 落盘改相对仓库路径；顺手清 `memory/cases.json` 里的旧路径；重建 dataset + manifest，补“路径可移植”断言。

---

## 逐条闭合核验（通过项的证据）

### R11-EVAL-01 真

- `src/experience_dataset.py:243-245` 改 `rule = by_type.get(correct if ... else original)`；
  `:275-277` misclassification `avoid_when=[]`、`correct_evidence=evidences[:4]`；`:429-431` 新标题渲染。
- 重生成后：6 条 misclassification 全是 `avoid_when=[]` 且 `correct_evidence` 非空；
  例 `L-reagent_management-to-ppe_missing`：`report_when` = ppe_missing 规则的 scope
  （“涉及化学品操作、加热、玻璃器皿操作、可能产生飞溅或粉尘的实验环节”），不再是 reagent_management 的
  “化学试剂柜、实验台试剂区、通风橱内”。
- `dataset/experience.json` 的 `prompt_block`、`dataset/experience_prompt.md`、`dataset/sft_dev.jsonl`
  首条 system 都出现「应报 ppe_missing 的画面依据」；`avoid_when` 只在原 false_positive 类保留。
- 原 `%TEMP%\probe_exp_misclass.py` 因它断言旧 `avoid_when[0]` 现在 IndexError（预期，旧断言已不再成立）；
  新探针确认新语义与 dataset 一致；`tests/test_experience_dataset.py` 已同步改断言，定向 pytest 通过。

### R11-EVAL-02 真（原探针重跑）

```text
normalize_usage({"usage":{"total_tokens":1000000}}) -> (1000000, 0)
flat total-only cost: 0.8 | nested total-only cost: 0.8
CostTracker.record: est_cost 0.8  prompt 1000000 completion 0
budget=0.5 => spent 0.8 exceeded=True can_proceed=False
```

### R11-EVAL-03 真（原探针重跑；新回归另见 R12-EVAL-01）

```text
single wrong -> False
good+wrong -> False 1 [alert_digest_mismatch]
wrong+good -> False 1 [alert_digest_mismatch]
good+nodigest -> False [alert_digest_missing]
```

### R11-EVAL-05 真

`FakeLLM.complete_json` 返回 `risk_type_notes=["x"]` 时，`EvolutionAgent.propose()` 返回
`source=llm_agent, risk_type_notes={}`（不再 AttributeError）。

### R11-EVAL-07 真（原探针）

```text
rule_status: uncertain -> uncertain  status: confirmed sev: medium conf: 0.5 applied: 1
（原 %TEMP%\probe_so_r11.py）F2b: rejected -> rejected
```

### R11-EVAL-08 真（原探针）

```text
F1 reject history=1 top_action=reject
F1 downgrade history=1 top_action=downgrade
F1b blocked history=1 top_action=upgrade_blocked
F1c fallback history=1 top_action=fallback
```

### R11-EVAL-09 真（原探针）

```text
alert_ids: ALERT-e15abf4934c6 ALERT-1bb52a7b90d7 triggered True True same: False
alerts rows 2 两个 ID 不同；verify 只剩 alert_unreferenced（因探针 entries=[]，非 ID 冲突）
```

未重报 R9-A-06、R9-B-02..06、R6-B-02、R2F-01 及此前已记录未修项。

