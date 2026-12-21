# 用户偏好设置 + 实时花费显示 + 通知接口 + 保留 1 天 · r885 QA 报告

**任务**：`prefs-cost-r885`（r885，2026-12-21）
**状态**：模块 + 配置 + 文档 + 单测 + 清理 wrapper 完成；**未 commit**，**未改** `app/server.py`、`ui/index.html`、`src/llm.py`（wiring-mainpath-r884 的范围）。server/UI 尚未接线，本报告 §7 给出可直接照做的接线清单。
**测试**：`tests/test_prefs_cost_r885.py` **85 passed in 3.73s**（42 个测试函数，参数化后 85 例）；与相邻回归 `tests/test_ops_r875.py` + `tests/test_job_runtime_r882.py` 合跑 **145 passed in 26.04s**。全部离线：HTTP 用 `127.0.0.1` 本地 mock，清理只在 pytest `tmp_path` 造旧文件，未发真实 webhook、未调模型、未删仓库数据。

设计依据：`reports/fusion/DESIGN_DECISIONS_r885.md`（单机单人、人审可关、告警防抖默认 2 帧/高风险可 1 帧、workers 默认 8、单次上限 $0.5、实时显示花费、保留 1 天、通知接口默认关）。按 Lead 18:10 补充：新增 `accuracy_optin:false`，并在配置 notes / 文档 / 代码注明 **本地优先、无遥测**。

---

## 1. 交付物

| 文件 | 作用 | SHA256 前 16 位 |
|---|---|---|
| `configs/ux_preferences.json` | 唯一偏好源（10 个字段 + `_notes` / `_disclaimer`） | `5BC6B9904DD7997A` |
| `configs/model_prices_r885.json` | 可编辑价格表（USD / 1M tokens，标注估算与置信度） | `0B8F667F03A1FE9C` |
| `src/preferences_r885.py` | load/save/validate/get/set/update/reset + 人审门 + 防抖 helper | `E8CE34A9D4C061F2` |
| `src/cost_tracker_r885.py` | token/费用估算、预算检查、JSONL 台账 | `D8862AD605E8ED73` |
| `src/notifier_r885.py` | 通用 webhook 通知（企业微信/钉钉/邮件网关） | `625D85B7D74DC3BD` |
| `scripts/cleanup_by_prefs_r885.py` | 读 `retention_days` → 委托 `cleanup_reports.py`（默认 dry-run） | `1D250A100C618DC3` |
| `tests/test_prefs_cost_r885.py` | 42 函数 / 85 例 | `8AEFC3AB7B195557` |
| `docs/NOTIFY_r885.md` | 通知配置 / 三种接入 / 安全提醒 / FAQ | `6E6599785B027084` |
| `reports/fusion/qa/PREFS_COST_r885.md` | 本报告 | — |

`configs/model_prices_r885.json`、`scripts/cleanup_by_prefs_r885.py` 是任务书明确要求的新文件。运行时首次 `record()` 才会创建 `reports/cost_ledger_r885.jsonl`（本报告没有伪造台账；当前仓库中不存在该文件）。该台账是运行数据，未被 `.gitignore` 覆盖，提交时请勿把它当源码入库（建议 Lead 决定是否加 ignore；我未改 `.gitignore`）。

---

## 2. 偏好设置（`configs/ux_preferences.json` + `src/preferences_r885.py`）

### 2.1 字段与校验

| key | 默认 | 范围 / 规则 | 说明 |
|---|---|---|---|
| `human_review_enabled` | `true` | bool | 人工复核总开关；false 时见 §3 |
| `alert_debounce_frames` | `2` | int 1–10 | 同 track 连续 auto_candidate 帧数阈值 |
| `high_risk_immediate` | `false` | bool | true 时高风险帧 1 帧立即（用 `effective_debounce_frames`） |
| `workers_default` | `8` | int 1–32 | JobRuntime 默认并发（用户可改） |
| `max_cost_usd_per_execution` | `0.5` | float 0–100 | 单次执行估算上限（USD，est.）；0 = 不允许花费 |
| `retention_days` | `1` | int 1–365 | `reports/` 等保留天数；清理默认 dry-run |
| `notify_webhook` | `""` | 空 或 `http(s)://host/...`，≤2048 字符，无空白/控制符 | webhook URL（可能含 token，勿提交） |
| `notify_enabled` | `false` | bool | 通知总开关，默认关 |
| `model_policy` | `"auto"` | 非空字符串 ≤64，无空白/控制符 | 模型策略标签（如 auto / cheap / quality） |
| `accuracy_optin` | `false` | bool | 是否愿意用**自己的**复核/反馈在**本地**估算这套配置准确率；默认关，不上传 |

`_notes` 逐字段说明；`_disclaimer` 写明 **本地优先、无遥测**：除用户自己的模型 API 及用户主动开启的通知 webhook 外不外发；`accuracy_optin` 只在本机计算。`load()` 返回纯净的 10 字段 dict（不含 `_notes` 等元数据）；`save()` 保留 `_notes` / `_disclaimer` 并刷新 `updated_at`。

### 2.2 读写/校验语义

- **`load(path=None, strict=False)`**：缺文件、坏 JSON、坏字段 → 非严格模式**回退该字段默认值**并继续；`strict=True` 任一缺失/非法即抛 `PreferenceError`。`load_with_warnings(path)` 额外返回警告列表（供设置页提示）。
- **`save(prefs, path=None)`**：先 `validate`（完整归一化），**原子写**（同目录 `mkstemp` → `fsync` → `os.replace`），旧文件完整备份到 `<name>.bak`（`.bak` 也原子写）；失败不留 `.tmp`。`save()` 总是写全 10 字段 + `schema_version` / `updated_at` / 既有元数据。
- **`validate(prefs, partial=False)`**：类型宽容但范围严格——数字字符串 / 整数值 float 可接收（方便 UI 表单），布尔值 `true/false/1/0/on/off/yes/no` 可接收；**bool 不能冒充 int**；负数/非有限数/超范围/坏 URL 一律抛 `PreferenceError`（`ValueError` 子类）。未知 key 忽略（`partial=False` 时补齐缺省，`partial=True` 只返回已给字段）。
- **`get(key, default=None, path=None)` / `set(key, value, path=None)` / `update(patch, path=None)`**：未知 key 抛 `KeyError`；`set`/`update` 校验失败不落盘；`update` 一次改多字段。**`reset_defaults(path=None)`** 恢复 10 字段默认（保留 notes）。
- 校验范围：见上表；边界 1/10、1/32、0/100、1/365 均接受，越界 0/11、0/33、-0.01/100.01、0/366 均拒绝。

### 2.3 防抖 helper

```python
effective_debounce_frames(prefs=None, *, high_risk=False) -> int
# high_risk=True 且 prefs["high_risk_immediate"] is True -> 1；否则 alert_debounce_frames（默认 2）
# prefs 非法/缺失 -> 安全回退默认（2 帧、不立即）
```

---

## 3. 人工复核开关 · `apply_human_review_gate(decision, prefs)`（核心规则）

**规则（保守，已写进模块 docstring + 单测）：**

| 输入 | `human_review_enabled=True`（或缺失/非法，fail-safe） | `human_review_enabled=False`（仅显式 `False`） |
|---|---|---|
| 帧路由 `human_review_required`（或 `human_review_required=True`） | **原样不变**（加 `human_review_gate` 审计块） | **→ `record_only`**（`frame_decision` / `decision` / `route` 中存在的键都改）；**不升级为 `auto_candidate`**、不丢弃 |
| `auto_candidate` / `no_candidate` / `no_candidate_with_abstention` | 原样不变 | 原样不变 |

关闭人审时对 `human_review_required` 帧做的具体变更：

1. 路由改为 `"record_only"`；`record_only=True`；`reasons` 追加 `"human_review_disabled:record_only"`。
2. `human_review_required=False`、`human_review_enqueued=False`、`human_review_queue_id=None`（存在才改）。
3. 清空告警字段：`alert_candidate=None`、`alert_candidate_after_debounce=False`、`alert_triggered_this_frame=False`（存在才改）；原 payload 保存在 `human_review_gate.original_alert_candidate`。
4. **候选级明细 `candidates` / `candidate_results` 完全保留**（证据可审计）；不修改输入 dict（deep copy 返回）。
5. 审计块 `human_review_gate`：
   ```json
   {"enabled": false, "applied": true, "original_decision": "human_review_required",
    "effective_decision": "record_only",
    "rule": "human_review_disabled_human_required_to_record_only",
    "human_review_required": true, "promoted_to_auto_candidate": false,
    "original_alert_candidate": { ... 仅当原来有 ... }}
   ```
   enabled 且未改时 `rule="human_review_enabled_unchanged"`；disabled 但非人审帧 `rule="not_human_review_required_unchanged"`。`applied` 仅在第 1–5 步真正发生时 true。

**为什么选 `record_only` 而不是 `auto_candidate` / `no_candidate`：** `human_review_required` 是因为低置信、证据不足、覆盖缺口、字段不一致等被上游保守拦下的，关掉人工复核不等于它变成了可自动告警的确定风险——所以**绝不自动升级**；也不静默当 `no_candidate` 丢掉，`record_only` 明确表示"仅记录、不入复核队列、不告警"，证据链仍在。`gate.original_decision` 保留原路由，便于回放/审计。仅在 `human_review_enabled is False` 时关闭；`None`、缺字段、字符串 `"false"`、数字 `0` 一律视为开启（fail-safe）。

**接线提示**：`record_only` 是新增路由值，下游统计/UI 需把它当独立一类（不是 `auto_candidate`，也不是 `no_candidate`）。当前 `MainpathOrchestrator` 的 `ROUTES` 与 `quick_summary` 尚不认识它，需 wiring 时补上（本任务不改 orchestrator）。最干净的接法见 §7.3。

---

## 4. 花费跟踪（`src/cost_tracker_r885.py` + `configs/model_prices_r885.json`）

### 4.1 估算口径（不写死假数字）

- 价格表单位：**USD / 1,000,000 tokens**，`input_usd_per_1m` / `output_usd_per_1m`；模型名大小写不敏感，支持 `provider/model` 后缀/前缀匹配（如 `commandcode/deepseek/deepseek-v4.1-flash` 命中表内 `deepseek/deepseek-v4.1-flash`）。
- **`deepseek/deepseek-v4.1-flash` 的单价不是官方报价**：CommandCode 额度计费未公开，表内按"便宜档"假设 **$0.20 / 1M input、$0.80 / 1M output**（`confidence:"low"`, `source:"assumption"`, note 写明）；仅用于 `est.` 预算提示，以服务商账单为准，用户可在 `configs/model_prices_r885.json` 改真实单价或设 `null`。`glm-4v-flash` / `zhipu:glm-4v-flash` 按免费 0.0（中等置信）；`qwen2.5vl:3b` / `qwen3-vl:8b` 本地 0.0。
- **无价 → 未知**：`est_cost_usd = None`、`price_known=False`（token 照记）。`summary()["est_cost_usd"]` 只累加已定价部分，另给 `unknown_cost_calls`、`cost_complete=False`、`cost_label:"est."`；**不会把未知当 $0，也不编一个美元数**。零 token 的调用（即使无价）成本按 0.0 已知（没用量就没花费）。
- 计算公式：`cost = prompt_tokens/1e6*in_price + completion_tokens/1e6*out_price`，结果 `round(...,10)`；`cost_label="est."`。
- 价格表单位写错（如 `usd_per_1k_tokens`）→ 直接 `load_price_table(strict=True)` / 一般调用 `load_price_table()` 抛 `ValueError`（避免 1000 倍错算）；但 **tracker 内会安全降级为空表**（全部按未知价只记 token），不会让主流程崩。
- `price_hints`（逐次或 tracker 级）可覆盖表价：`{"input_usd_per_1m":0.2,"output_usd_per_1m":0.8}`（别名 `in/out`、`usd_per_mtok_in/out` 亦可）、`(in, out)` 元组、`{model: row}`；`None` 表示该侧未知；只给一侧则另一侧沿用表价；优先级 **单次 hints > tracker hints > 价格表**。
- 只估算 token 单价；不计图片/缓存折扣/最低消费/汇率换算，不是账单。

### 4.2 API

```python
load_price_table(path=None, *, strict=False) -> {model: row}
read_ledger(path=None) -> list[dict]                       # 跳过坏行/半行
normalize_usage(usage) -> (prompt_tokens, completion_tokens)   # 支持 prompt/completion 与 input/output 别名、嵌套 usage
estimate_cost(usage, model, price_hints=None, *, prices=None, prices_path=None) -> dict   # 纯函数，不落盘

tracker = CostTracker(ledger_path=None, prices_path=None, execution_id=None,
                      *, price_hints=None, clock=None, persist=True)
tracker.record(usage, model, price_hints=None) -> record   # 追加一行 JSONL + 更新本次累计
tracker.summary(scope="execution") -> dict                 # "all" 聚合整个台账
tracker.check_budget(prefs=None) -> dict                   # prefs dict 或数字；看本次是否达到上限
tracker.start_execution(execution_id=None) -> str          # 新一轮，累计清零（台账保留）
tracker.reload_prices() / tracker.price_for(model, price_hints=None)
```

**`usage`**：`{"prompt_tokens": int, "completion_tokens": int}`；`input_tokens` / `output_tokens` 也可；负值/布尔/乱码抛 `ValueError`，`usage` 非 mapping 抛 `TypeError`（`record` 调用方应传合法 usage）。`record` 返回含 `est_cost_usd`（可 `None`）、`price_known`、`price`、`ledger_written`（写盘失败时还有 `ledger_error`，**不抛**，内存 tally 照常）。

**`summary("execution")` 形状**（Lead 要求的键都在）：

```json
{"calls": 3, "prompt_tokens": 3500, "completion_tokens": 800, "total_tokens": 4300,
 "est_cost_usd": 0.0006, "cost_label": "est.", "currency": "USD",
 "unknown_cost_calls": 1, "cost_complete": false,
 "execution_id": "smoke-exec", "scope": "execution",
 "by_model": {"deepseek/deepseek-v4.1-flash": {"calls": 1, "prompt_tokens": 1000,
   "completion_tokens": 500, "total_tokens": 1500, "est_cost_usd": 0.0006, "unknown_cost_calls": 0}, ...}}
```

**`check_budget(prefs)`**（单次执行，本 `execution` 累计）：

| 字段 | 语义 |
|---|---|
| `exceeded` | `spent_usd >= budget - 1e-12` 即 true（**达到上限=预算耗尽**，下一次调用会越界；预算 0 时从开始即 true，不允许花费） |
| `budget_status` | `exceeded` / `unknown`（有未知价调用且未达上限）/ `ok` |
| `at_risk` | 未超但存在未知价调用 → true（提示无法确认） |
| `spent_usd` / `budget_usd` / `remaining_usd` / `utilization` | 已知价汇总 / 上限 / 剩余（≥0）/ 占比（budget=0 时 None） |
| `calls` / `unknown_cost_calls` / `cost_complete` / `cost_label` / `message` | 辅助提示 |

预算上限是通过 **调用前检查** 实现的软限：基于已花金额，达到即应停止再发新调用；单次调用本身可能让实际略超（token 数在调用后才知），报告如实说明。`prefs=None` 时用默认 $0.5；非法预算抛 `ValueError`。

**台账**：`reports/cost_ledger_r885.jsonl`，每行一条 `cost-ledger-r885-v1`：

```json
{"schema":"cost-ledger-r885-v1","at":"2026-12-21T18:30:00+08:00","ts":1790000000.0,
 "execution_id":"exec-20261221-183000-ab12cd","model":"deepseek/deepseek-v4.1-flash",
 "prompt_tokens":1000,"completion_tokens":500,"total_tokens":1500,
 "est_cost_usd":0.0006,"cost_label":"est.","currency":"USD","price_known":true,
 "price":{"input_usd_per_1m":0.2,"output_usd_per_1m":0.8,"source":"config","confidence":"low","note":"..."},
 "ledger_written":true}
```

同进程写用 `RLock` 串行；单机单人假设下不做跨进程锁。台账不含 API key / 请求内容；模型名、token 数、估算金额、执行 id。

**smoke 实测**（临时目录，`execution_id="smoke-exec"`）：`1000 prompt + 500 completion` on deepseek → `est_cost_usd=0.0006`；未知模型 `2000/200` → `null`（`price_known=false`）；`glm-4v-flash 500/100` → `0.0`。`summary` → `calls=3, prompt=3500, completion=800, est_cost_usd=0.0006, unknown_cost_calls=1, cost_complete=false`；`check_budget(0.5)` → 未超 / `budget_status:"unknown"` / `at_risk:true` / 剩余 0.4994；`check_budget(0.0005)` → `exceeded:true`、`spent 0.0006`。

---

## 5. Webhook 通知（`src/notifier_r885.py` + `docs/NOTIFY_r885.md`）

- **默认关闭**：只有 `notify_enabled is True` 且 `notify_webhook` 非空才 POST；否则返回 `status="skipped"`（`notify_disabled` / `webhook_missing`）、`attempted=false`、不发任何请求。`notify_enabled` 是字符串 `"true"` 或缺失也不算开启。
- **接口**：`notify(event, prefs, *, timeout=3.0, format=None, opener=None, now=None)`；`event` 为 dict（`title`/`message` 及任意附加字段）或 str。**永不抛异常**：HTTP 错误、超时、连接失败、坏 URL、坏 prefs、坏 format 都返回 `status="error"` + `reason` + `error`；主流程不中断。**不自动重试**（防重复告警）。
- **三种格式**（`format="auto"` 按 host 自动识别，可显式覆盖）：
  - `wecom`（`qyapi.weixin.qq.com`）：`{"msgtype":"text","text":{"content":"LabScope ..."}}`；内容保证以 `LabScope` 开头，UTF-8 ≤2000 字节（企业微信 text 上限 2048）；返回 `errcode != 0` 判 error。
  - `dingtalk`（`oapi.dingtalk.com` / `*.dingtalk.com`）：同样 text 体；**自定义关键词模式**（建议关键词 `LabScope`，内容必含）；**不支持加签**（文档明确写了，建议关键词或 generic 中转）。
  - `generic`（任意其他 URL）：`{"schema":"notify-r885-v1","source":"labscope","sent_at":"...","title":"...","text":"...","event":{...}}`；HTTP 2xx 即 sent（不把 generic 的 `code` 当微信 errcode；单测覆盖 `{"code":200}` 成功）。适合邮件网关/自建中转；`docs/NOTIFY_r885.md §5` 有最小 SMTP 中转示例（仅示例，不在包内）。
- **安全**：返回结果与 `error` **只带 host（含端口），不含 URL/path/query/token**；错误文本做 URL/query secret 脱敏；**不跟随重定向**（3xx → `redirect_blocked`，避免 POST 被重放到其他 origin）；不加 Authorization 头；不写通知日志；文档醒目提醒「URL 带 key/access_token = 密码，别提交 git / 贴报告 / 截图，泄露后重置机器人」。
- **测试**：本地 `ThreadingHTTPServer` mock（12 个函数）：disabled/missing skip 无请求；generic POST 正确 body/头/带 token 的 query 不泄漏；wecom/dingtalk 格式与自动识别；长文本截断；HTTP 500、HTTP 200 但 `errcode!=0`、超时、连接拒绝、302 重定向不转发、非法 URL/prefs/format 全部吞错返回；generic `code:200` 成功。

---

## 6. 保留 1 天 · `scripts/cleanup_by_prefs_r885.py`

- 读 `configs/ux_preferences.json` 的 `retention_days`（默认 1，范围 1–365），**委托既有 `scripts/cleanup_reports.py`** 的 `run(root, days=..., apply=...)`；不重写删除逻辑，白名单、git 跟踪保护、`reports/logs/` 永不删、`.git`/`.venv`/`data/`/`configs/` 等全部沿用原脚本。
- **默认 dry-run（只看不删）**；只有显式 `--apply` 才真删。`--json` 机器可读、`--root` 可指项目根、`--prefs` 可指偏好文件、`--show N` 控制文本列项。报告里 `retention_source` 记录偏好路径/天数/加载警告。
- 用法：
  ```powershell
  .venv\Scripts\python.exe scripts\cleanup_by_prefs_r885.py            # 预览
  .venv\Scripts\python.exe scripts\cleanup_by_prefs_r885.py --apply    # 按 prefs 真删
  .venv\Scripts\python.exe scripts\cleanup_by_prefs_r885.py --json     # dry-run JSON
  ```
- **实测（只跑 dry-run，未加 `--apply`）**：默认 prefs `retention_days=1` → 预览 `587 项 / 533.8 MB`（cache 535 项 87.8 MB；tmp 2 项 74.1 MB；reports 50 项 371.9 MB）。仓库里已有大量超过 1 天的旧产物，**`--apply` 会真的删除它们**——所以我没有在仓库上执行 apply；用户应先看预览再决定。测试只在 `tmp_path` 临时目录里造 `reports/old_report_r885.md`（10 天前）、`reports/fresh_report_r885.md`、`reports/logs/old_gui.log`（10 天前）：dry-run 只列 old report、不删任何文件；`--apply` 后 old report 删除，fresh 与 `logs/old_gui.log` 保留；`retention_days=30` 时 10 天前的报告不在清单里。
- 清理不会自动定时执行：建议由启动器（launcher）或 UI 的「清理预览/确认删除」调用；`configs/ux_preferences.json` 自身、新写的 r885 文件不受影响。

---

## 7. UI / server 之后怎么接（本任务未改 server/UI）

> 以下为建议接法，模块已就绪；真正的 HTTP 路由与页面改动由 wiring-mainpath 或 UI 负责人完成。

### 7.1 设置页

```python
# GET /api/preferences -> {"ok": True, "prefs": preferences_r885.load()}
# POST /api/preferences  body: {"patch": {...}} 或完整 prefs dict
from preferences_r885 import load, update, reset_defaults, PreferenceError
try:
    prefs = update(patch)            # 校验 + 原子写 + .bak
except PreferenceError as exc:
    return {"ok": False, "error": str(exc)}, 400
return {"ok": True, "prefs": prefs}
# POST /api/preferences/reset -> reset_defaults()
```

- 控件对应：`human_review_enabled` 开关；`alert_debounce_frames` 1–10 数字；`high_risk_immediate` 开关；`workers_default` 1–32；`max_cost_usd_per_execution` 0–100；`retention_days` 1–365；`notify_enabled` 开关 + `notify_webhook` 输入框（可显示 host + 「已设置」而不回显整条 URL，编辑时再填；**不要写日志**）；`model_policy` 下拉/文本；`accuracy_optin` 开关（文案："愿意用我的复核/反馈在本地估算这套配置的准确率（默认关，不上传）"）。
- 保存后立即生效（`load()` 每次读盘/或缓存后重载）；正在进行的 run 的构造参数（debounce/workers）不追溯，下一轮生效。`notify` / `cleanup` / `check_budget` 每次都接收最新 prefs。
- 设置页可展示 `load_with_warnings()` 的警告（例如手改坏 JSON 时已回退默认值）。

### 7.2 header 实时花费显示

```python
from cost_tracker_r885 import CostTracker
tracker = CostTracker()                    # 默认 reports/cost_ledger_r885.jsonl
tracker.start_execution()                  # 每次新 run/评测开始（累计清零、台账保留）
# 每次 LLM 响应（src/llm.py 或 dispatcher 适配层）：
tracker.record(usage, model)               # usage 来自响应 usage（prompt/completion tokens）
# 进度/header：
s = tracker.summary()                      # 本次执行
all_s = tracker.summary("all")             # 累计
```

- header 文案建议：`est. $0.0006 · 1,500 tok · 2 calls`（**est. 必须保留**）；`unknown_cost_calls>0` 时显示 `est. 未知（N 次无单价） · tok`，不要把未知当 $0。`summary()` 里 `est_cost_usd` 是已知价部分之和。
- 实时：把 `tracker.summary()` + `check_budget(prefs)` 塞进现有进度 SSE/轮询 JSON，例如：
  ```json
  "cost": {"calls": 3, "prompt_tokens": 3500, "completion_tokens": 800,
           "est_cost_usd": 0.0006, "cost_label": "est.", "unknown_cost_calls": 1,
           "cost_complete": false, "budget_usd": 0.5, "budget_exceeded": false,
           "budget_status": "unknown", "remaining_usd": 0.4994}
  ```
- **预算门**：每次发模型调用前 `b = tracker.check_budget(prefs)`；`b["exceeded"]` → 不再调度新帧，停止原因记 `budget_exceeded`，header 显示 `est. 已达 $0.5 上限`。现有 `JobRuntime` 也有 `max_cost_usd`/`cost_per_frame_usd` 估算参数，可把 `remaining_usd` 作为额外兜底；真实 token 费率以 `CostTracker` 为准。`unknown` 状态时提示"有 N 次单价未知，无法确认是否超限"，不要静默当作没超。
- 调用点：`record(usage, model)` 放在拿到模型响应用的 `usage` 处（`model_dispatcher_r880._usage_from_raw` 已有归一化，`llm.py` 或 `DispatcherLLM` 均可）；同一 `CostTracker` 实例最好进程级共享并加锁（类内已 `RLock`）；新 run 调 `start_execution()`。注意 `src/llm.py` / `app/server.py` 本任务未改，需由 wiring 负责人插入这两行。
- `workers_default`：`JobRuntime(workers=prefs["workers_default"])`（1–32；默认 8）。
- 防抖：`MainpathOrchestrator(debounce_frames=effective_debounce_frames(prefs, high_risk=...))`；`high_risk_immediate` 需要 orchestrator 支持按帧高风险标记选择 1 帧阈值（当前 orchestrator 用单一 `debounce_frames`；`effective_debounce_frames(prefs, high_risk=True)` 已提供 1 帧结果）。若暂不改 orchestrator 内部，至少普通阈值走 prefs。

### 7.3 人审门 / 告警 / 通知的接入点

- **推荐**：在 `MainpathOrchestrator.process_frame` 算出 `route` 之后、`_emit` 之前调用
  ```python
  gated = apply_human_review_gate({"frame_decision": route, "human_review_required": route == HUMAN,
                                   "reasons": reasons}, prefs)
  route = gated["frame_decision"]          # 可能是 "record_only"
  ```
  现有 `_emit` 里「`route in (HUMAN, ABSTAIN)` 才入队」「`route == AUTO` 才累计 streak / 告警」→ `record_only` 天然**不入队、不告警、不累计**，`record_only=True` 与 gate 元数据可挂到 record。同时把 `ROUTES`/summary 里加入 `record_only` 统计（当前 `ROUTES` 不含它）。`reasons` 可取 `gated["reasons"]`。
- 若 gate 在 `process_frame` 返回后做：`gated = apply_human_review_gate(result, prefs)`；UI 队列需过滤 `record_only`（不显示待复核，可放"仅记录"列表），并确保不据此发告警/通知；`result` 中 `alert_candidate` 已被清空，原值在 `human_review_gate.original_alert_candidate`。
- **通知**：只在告警逻辑真正触发时发（`alert_triggered_this_frame` / `AlertEscalationManager` 产生 alert 时），不要每帧发：
  ```python
  from notifier_r885 import notify
  if triggered:
      notify({"title": f"{risk_types[0]} 告警", "message": f"camera={camera} track={track}",
              "risk_types": risk_types, "camera_id": camera, "track_id": track,
              "alert_id": ...}, prefs)
  ```
  `notify` 同步最长 3s（可 `timeout=` 调小）；不想阻塞请求可放后台线程；`status="error"` 只记脱敏日志/提示，**不得**把通知失败当告警失败或重试风暴。未开启时返回 `skipped`，零请求。
- 启动/每轮：`prefs = load()`；`retention_days` → 启动器或「清理」按钮调用 `cleanup_by_prefs_r885.run(apply=False)` 预览，用户确认后再 `--apply` / `apply=True`。`accuracy_optin` 只影响是否允许**本地**准确率估算，默认 false，不外发。

---

## 8. 测试与证据

```text
.venv\Scripts\python.exe -m pytest tests\test_prefs_cost_r885.py -q
85 passed in 3.73s

.venv\Scripts\python.exe -m pytest tests\test_prefs_cost_r885.py tests\test_ops_r875.py tests\test_job_runtime_r882.py -q
145 passed in 26.04s
```

| 分组 | 测试函数 | 代表用例 |
|---|---|---|
| preferences | 13 | 出厂配置 == DEFAULTS（含 accuracy_optin、无遥测声明）；缺失/坏 JSON/坏字段回退与 strict 抛错；4 组边界+17 个非法值参数化；字符串/布尔归一化；原子写+`.bak`+保留 `_notes`+无残留 tmp；get/set/update/reset；防抖 helper；gate 开启不变；gate 关闭 → record_only（字段/告警清空/候选保留/原 payload 存 gate/不升级/不改输入）；非人审路由不变；仅显式 False 关闭 |
| cost estimator | 13 | 价格表 assumption/low 标注；坏单位显式报错、tracker 内降级未知不崩；$0.2/1M 与 $0.8/1M 数学（1M+0.5M → $0.6 est.）；未知模型 `None`；零用量 0.0；hints 四种形式与覆盖优先级；usage 别名/嵌套/非法；record 落盘+summary 形状+by_model+unknown；all 与 start_execution；预算 ok/达到/0/未知价/非法；persist=False 与落盘失败吞错；坏台账行跳过+reload_prices；hints+零用量 |
| notifier mock webhook | 12 | 关闭/空 URL/字符串 "true" → skipped 且零请求；带 token 的 generic POST 与 host/脱敏；微信/钉钉格式与自动识别；UTF-8 截断；HTTP 500+errcode 且 token 不泄漏；HTTP 200 errcode 非 0；302 不转发；超时+连接拒绝；非法输入不抛异常；generic `code:200` 成功 |
| cleanup by prefs | 4 | dry-run 不删 → apply 只删超期非 logs；retention 30 vs 7 生效；CLI 默认 dry-run+JSON+apply；缺目录/缺 prefs 退出码；文本模式 |

**行为 smoke**（临时目录，见 §4.2）另验证：`load(strict=True) == DEFAULTS`；`validate workers=33` 拒绝；gate 关闭 `human_review_required` → `record_only` 且 `promoted_to_auto_candidate=false`；`effective_debounce_frames` 默认 2 / 高风险立即 1；`notify` 关闭 `skipped(notify_disabled)`、空 URL `skipped(webhook_missing)`、`ftp://` → `error(invalid_webhook_url)`；`retention_days=1`。

**未做什么（诚实边界）**：
- 未做真实 webhook 外发（没有用户 webhook URL，只发本机 mock）；企业微信/钉钉格式按公开协议实现并以 override/自动识别单测覆盖，未连真实机器人。
- 未做真实模型调用/真实账单核对；deepseek 单价是假设（low confidence），台账是估算不是账单。
- 未改 server/UI/orchestrator/llm，所以设置页、header 实时花费、人审门、防抖、预算停止、通知触发**尚未在运行路径生效**；本报告 §7 是接线说明。
- `record_only` 新路由尚未加入 orchestrator 的 `ROUTES`/统计；`high_risk_immediate` 需 orchestrator 支持高风险帧单独阈值。
- 未在仓库真实数据上跑 `cleanup_by_prefs_r885.py --apply`（只 dry-run 预览，未删任何数据）。
- 未改 `.gitignore`：`reports/cost_ledger_r885.jsonl` 为运行时数据，建议由 Lead 决定是否 ignore；`configs/ux_preferences.json` 为跟踪文件，填真实 webhook 前务必清空/勿提交。

## 9. 验收对照

| 任务书条目 | 状态 | 证据 |
|---|---|---|
| 1) `configs/ux_preferences.json` 指定默认值 + 说明 + accuracy_optin | ✅ | §2.1；`test_shipped_config_matches_defaults_and_has_notes` |
| 2) `preferences_r885.py` load/save 原子+.bak、范围校验、get/set/reset、gate 规则清楚+单测 | ✅ | §2–§3；preferences 13 函数 |
| 3) `cost_tracker_r885.py` record/summary/check_budget/台账/可配置价/未知=None/est. | ✅ | §4；cost 13 函数 |
| 4) `notifier_r885.py` 开关+POST JSON+3s+吞错；mock webhook 测试 | ✅ | §5；notifier 12 函数；`docs/NOTIFY_r885.md` |
| 5) `docs/NOTIFY_r885.md` 企业微信/钉钉/邮件网关 + 默认关 + URL 安全提醒 | ✅ | `docs/NOTIFY_r885.md` |
| 6) retention wrapper 读 prefs 委托 cleanup_reports，默认 dry-run，`--apply` 才删 | ✅ | §6；cleanup 4 函数；未对仓库 apply |
| 7) 测试：prefs/校验/gate/cost/summary/budget/notifier mock | ✅ | 85 passed；§8 |
| 8) 报告：模块 API、UI 接法（设置页/header 花费） | ✅ | 本报告 §4/§5/§7 |
