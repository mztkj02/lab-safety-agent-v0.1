# R9 独立复审 · B（llm / model_dispatcher / model_profiles / model_roles / url_safety / dispatcher_llm / main）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `ed95ed5`
- 复审对象：`9e188e4..HEAD` 的 diff。真正改代码的是 `09f3167`；`ed95ed5` 只新增
  `reports/fusion/qa/full_pytest_r8_all_fixed.txt`。
- 范围：`src/llm.py`（LLM-07/08/10）、`src/model_dispatcher_r880.py` + `src/model_profiles_r888.py` +
  `src/model_roles.py`（R5-B-04 逃生门、R4-LF-07 allowlist 统一）、`src/url_safety.py`（新文件）、
  `src/dispatcher_llm_r884.py`（LLM-05/06/09）、`src/main.py`（REP-03 --names 校验）。
- 先读：`reports/fusion/qa/reaudit3/R3_CLOSURE_r896.md`、`reaudit4..6` 的 closure、`reaudit7/R7_CLOSURE_r896.md`、
  `reaudit8/R8_CLOSURE_r896.md`；另看了 `reaudit9/reaudit9_a.md`（不重叠）。
- 方式：逐 hunk 读 + 读调用方/下游 + 在 `%TEMP%`（tempfile）跑探针，**未在仓库留下探针文件**。
  **只读生产代码**：未改 `src/`、`app/`、`ui/`、`tests/`，本轮只新增本报告。
- 测试：`.venv\Scripts\python.exe -X utf8 -m pytest -q tests\test_p2_llm_r896.py tests\test_profiles_wiring_r893.py tests\test_model_roles.py tests\test_dispatcher_r880.py tests\test_fix_w3_eval_p2_r896.py`
  → **409 passed, 1 warning in 26.18s**；仓库内全量记录为 4397 passed / 2 skipped（`full_pytest_r8_all_fixed.txt`）。
  本批 09f3167 没有为这些 LLM/model 项新增自动测试（`git show --stat 09f3167` 的 tests 只有 `test_focused_review.py`），
  下列条目靠探针确认。

## 结论

**新增 6 条（P0 0 / P1 0 / P2 1 / P3 5）。**

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R9-B-01** | **P2** | 修复不闭合 / 计费-预算 | `src/dispatcher_llm_r884.py:392-401`；`app/server.py:5704-5709,5917-5921` | R3-LLM-06 让 total-only usage 进了 `usage_log`，但 server 两处消费端只用 prompt/completion 重建 → 台账记成 0 token / $0 / `price_known=True`，预算护栏被绕过（0.1 预算、1M tokens/次仍放行第 2 次） |
| **R9-B-02** | **P3** | 修复不闭合 / 逃生门 | `src/model_profiles_r888.py:486,510,1477` | `SAFETY_ALLOW_PRIVATE_LLM=1` 下 LAN http profile 能保存/能 build_llm_callable，但 `public_view.usable=False`、`to_dispatcher_candidates` 直接 `continue` → 界面显示不可用、dispatcher 永不选它 |
| **R9-B-03** | **P3** | allowlist 未统一 | `src/model_profiles_r888.py:87,131-153` | profile 的 `_is_local_url` 还是旧名单：`http://ollama.localhost:11434/v1`、`http://[::]:11434/v1` 在 llm/dispatcher 接受，在 profile 校验被当远程 http 拒绝 |
| **R9-B-04** | **P3** | 逃生门未覆盖 / 健康检查 | `src/model_gateway.py:477-479,808-812,284-305` | env=1 时 registry 已能建 LAN http 后端（本批改的），但 `model_gateway.check_health` 仍一律拒绝 → 网关页显示 unreachable；`add_user_model` 同样仍拒 |
| **R9-B-05** | **P3** | allowlist 统一不完整 / locality | `src/model_dispatcher_r880.py:1284-1304,1361-1365,1006-1012` | 只统一了「明文检查」，`_is_local_url` 仍不认 `*.localhost` / `host.docker.internal` → 本批新接受的这类 Ollama 地址 kind=api，`local_only` 仍把它当云端排除、`local_first` 排到云端之后 |
| **R9-B-06** | **P3** | 新 env 门读全局 | `src/model_dispatcher_r880.py:1467,1491`；`src/model_roles.py:431` | 新加的 `SAFETY_ALLOW_PRIVATE_LLM` 门用 `os.getenv`，不读调用方传入的 `env` 映射（`build_candidate_backends(env=...)` / `build_model_role_runtime(env=...)` 注入了 flag 仍被拒）；仅影响显式传 env 的调用方 |

> 已核验闭合（细节见文末）：R3-LLM-05（不再递归包 `_post`）、LLM-07（非对象 JSON 不再 AttributeError）、
> LLM-08（`::1`/`0.0.0.0`/`localhost.` 直连）、LLM-09（多图匹配不到不再回退第一帧）、LLM-10（字符串布尔）、
> R3-REP-03（main.py 校验与 evaluate.py 一致）、R4-LF-07 的四路明文名单（llm/dispatcher/server/model_roles）、
> R5-B-04 的 role 路线与 registry `kind=api`/`local_endpoint` 路线。
> R3-LLM-06 只修到 DispatcherLLM 内部，**server 的计费/预算消费端没有接上 → R9-B-01**。

---

## R9-B-01 · P2 · R3-LLM-06 修复不闭合：total-only usage 在 server 花费/预算路径被清零

**位置**：`src/dispatcher_llm_r884.py:392-401`（新增 total-only 分支）；
`app/server.py:5704-5709`（`_ct01_settle_llm_usage` 只用 prompt/completion 重建 usage）、
`app/server.py:5917-5921`（`_r893_attach_online_cost` 同样只取 prompt/completion）；
`src/cost_tracker_r885.py:128-138`（`normalize_usage` 不读 `total_tokens`）、`:544-565`（0/0 → `_compute_cost` 0.0、`price_known=True`）。

**原因**：R3-LLM-06 让 `_norm_usage({"total_tokens": t})` 返回
`{"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": t}`，`_record_usage` 会把这条写进
`usage_log`。但 server 两个消费端都只取 entry 的 `prompt_tokens` / `completion_tokens` 重新拼成 usage
（`{"prompt_tokens": int(e.get("prompt_tokens") or 0), "completion_tokens": ...}`），**entry 的
`total_tokens` 被丢掉**。`CostTracker.record` → `normalize_usage` 得到 (0, 0) →
`_compute_cost(0, 0, ...)` 返回 0.0 → `price_known=True`、ledger 写 `total_tokens: 0`。
预算门看到 spent=0，继续放行。

**触发条件**：OpenAI 兼容网关只回 `usage: {"total_tokens": N}`（没有
`prompt_tokens`/`completion_tokens`/`input_tokens`/`output_tokens`）；模型在价格表里（例：
`deepseek/deepseek-v4.1-flash`，1M prompt = $0.2）；`configs/ux_preferences.json` 设了
`max_cost_usd_per_execution`（例 0.1）。

**复现（实测，HEAD）**：复用 `tests/test_fix_ct01_budget_r896.py` 的 `_project/_set_budget/_FakeReport/_png`
与 `_fake_pipeline` 结构，只把 fake LLM 写进 `usage_log` 的形状改成 R3-LLM-06 新产生的样子：

```python
# FakeLLM._use(): 现在是 DispatcherLLM._record_usage 对 total-only usage 的结果
self.usage_log.append({
    "ts": "2026-12-22T00:00:00+08:00", "task": "perception",
    "model": "deepseek/deepseek-v4.1-flash",
    "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 1_000_000,
})
# _set_budget(root, 0.1); POST /api/analyze（两次 llm.analyze_images）
```

实测输出：

```
status: 200
llm calls reached: 2
cost est: 0.0 usage: {'calls': 2, 'calls_with_usage': 2, 'calls_without_usage': 0,
  'completion_tokens': 0, 'prompt_tokens': 0, 'total_tokens': 0}
LEDGER: {'model': 'deepseek/deepseek-v4.1-flash', 'prompt_tokens': 0,
  'completion_tokens': 0, 'total_tokens': 0, 'est_cost_usd': 0.0, 'price_known': True}
LEDGER: ... （两行完全一样）
```

对照：同一个 fake pipeline，若 `usage_log` 记 `prompt_tokens=1_000_000, completion_tokens=0`
（`tests::test_analyze_stops_second_request_when_first_exceeds_budget` 的形状），
第一次后应已超 $0.1 → 第二次被 402 拦下、`llm.calls == 1`。现在 total-only 网关下是 200、`calls == 2`。

**影响**：
- R3-LLM-06 的目标「total-only 网关的花费台账不再漏记」没有达成：不是漏记，而是**记成 0 token / $0 且标 `price_known=True`**，比漏记更糟（看起来是一笔已确认的免费调用）。
- 预算护栏对这种网关完全失效（`est_cost_usd` 永远 0，可以无限调用）。
- `payload["usage"]`、`payload["cost"]` 报 0，而 `report.config.dispatch.usage.total_tokens = N`，同一响应自相矛盾。

**建议**：server 两处重建 usage 时把 `entry.get("total_tokens")` 一起传下去；
`cost_tracker.normalize_usage` 在 prompt/completion 都缺失但 total>0 时不能当 (0,0) $0（至少标价格未知/按 total 保守估）；
`_ct01_settle_llm_usage` 对 total-only 不能 release 成零花费。

---

## R9-B-02 · P3 · R5-B-04 修复不闭合：env=1 的私网 http 模型档案仍 `usable=False`、永远不进候选

**位置**：`src/model_profiles_r888.py:486`（`insecure_remote = _is_insecure_remote_url(...)` 不看 env）、
`:510`（`usable = ... and not insecure_remote`）、`:1477`（`to_dispatcher_candidates` 直接 `continue`）；
对照本批已加 env 门的 `:264-266`（`validate_base_url`）、`:1582-1583`（`build_llm_callable`）。

**原因**：本批给 `validate_base_url` / `build_llm_callable` 加了
`SAFETY_ALLOW_PRIVATE_LLM=1`，所以 LAN http profile 能保存、也能直接构造 client；但
`public_view` 的 `usable` 计算和 `to_dispatcher_candidates` 的过滤没有同步 env 门。
`to_dispatcher_backends` 也走 `to_dispatcher_candidates` → 不产 backend；
`dispatcher_llm_r884.build_candidate_backends` 的 profile 候选为空。

**复现（实测，`SAFETY_ALLOW_PRIVATE_LLM=1`，临时目录）**：

```python
import os, sys; sys.path.insert(0, "src")
os.environ["SAFETY_ALLOW_PRIVATE_LLM"] = "1"
import model_profiles_r888 as mp
u = "http://192.168.1.50:11434/v1"
view = mp.add_profile("lan", "openai", u, "m", "k",
    tasks={"recognition": False, "risk": True, "orchestrator": False},
    path=tmp/"llm_profiles.json", config_path=tmp/"llm_config.json", enabled=True)
view["usable"]            # False
view["warnings"]          # ['远程地址使用 http://，API Key 与图片将明文传输；请改用 https://']
mp.profiles_for("risk", ...)[0]["usable"]           # False
mp.to_dispatcher_candidates("risk", ...)             # []
mp.to_dispatcher_backends("risk", ...)               # []
mp.build_llm_callable(view["id"], ...)               # OK: OpenAICompatibleVisionLLM
```

（同一 env=1 下 `llm.validate_llm_settings` 接受该 URL；`model_roles` 的有效 role 已能 enabled；
registry 的 `kind=api` 也已能 build——只有 profile 这条路线仍被挡。）

**影响**：R5-B-04 的目标（LAN http 模型在 registry/profile/role 都能用）对 profile 路线仍未实现：
用户保存成功，界面显示不可用（`usable=false`），dispatcher 永不选它；报错/告警还说「请改用 https」，
与 env=1 的文档承诺矛盾。

**建议**：`insecure_remote` 判定加 env 门（或抽一个 env 感知的 helper），`usable` 与
`to_dispatcher_candidates` 同步；避免同一判定散落三处。

---

## R9-B-03 · P3 · allowlist 未统一：model_profiles 仍用旧的 `_LOCAL_HOSTS` / `_is_local_url`

**位置**：`src/model_profiles_r888.py:87`（`_LOCAL_HOSTS = {"localhost","127.0.0.1","::1","0.0.0.0","host.docker.internal"}`）、
`:131-153`（`_is_local_url`：只认这个集合 + `ipaddress.is_loopback`）；对照 `src/url_safety.py:13-26`。

**触发 / 实测（不设 SAFETY_ALLOW_PRIVATE_LLM）**：

| URL | `is_local_http_host` | `llm.validate_llm_settings` | `md._is_insecure_remote_http` | `model_profiles.validate_base_url` |
|---|---|---|---|---|
| `http://ollama.localhost:11434/v1` | True | 接受 | False | **ProfileError** 远程端点必须使用 https://… |
| `http://[::]:11434/v1` | True | 接受 | False | **ProfileError** 远程端点必须使用 https://… |
| `http://host.docker.internal:11434/v1` | True | 接受 | False | 接受 |
| `http://[::ffff:127.0.0.1]:11434/v1` | True | 接受 | False | 接受 |
| `http://localhost.:11434/v1` | True | 接受 | False | 接受 |

**原因**：`model_profiles._is_local_url` 只认 `_LOCAL_HOSTS` 加 `ipaddress.is_loopback`，没有
`endswith(".localhost")`、没有 `is_unspecified`、没有 `ipv4_mapped`。R4-LF-07 的「统一」只覆盖了
llm/dispatcher/server/model_roles 四处，profile 的校验入口仍是旧名单：
同一个 Ollama 地址在「模型设置」能存，在「模型档案」被当远程 http 拒绝。

**影响**：R4-LF-07 记录的那类「同一 URL 一处接受一处拒绝」在 profile 路线仍存在；用
`ollama.localhost` / `[::]` 作为本机 Ollama 地址时 profile 无法保存。这是本批统一后留下的不一致，
不是原报告里已列出的四处之一。

**建议**：`model_profiles` 改 `from url_safety import is_local_http_host`，删掉重复的
`_LOCAL_HOSTS` / `_is_local_url` 明文判定（若 `_is_local_url` 还有 kind 语义需另命名）。

---

## R9-B-04 · P3 · R5-B-04 未覆盖 model_gateway：env=1 刚能建的 LAN registry 后端，健康检查仍一律拒绝

**位置**：`src/model_gateway.py:477-479`（`check_health` 里 `_is_insecure_remote_url` 直接拒）、
`:808-812`（`add_user_model` 直接拒）、`:284-305`（自带旧 `_is_local_url`）；
对照本批 `src/model_dispatcher_r880.py:1467,1491` 已加 env 门。

**触发 / 复现（实测，`SAFETY_ALLOW_PRIVATE_LLM=1`）**：

```python
import os, sys; sys.path.insert(0, "src")
os.environ["SAFETY_ALLOW_PRIVATE_LLM"] = "1"
import model_dispatcher_r880 as md, model_gateway as mg
entry = {"id": "lan_api", "kind": "api", "baseURL": "http://192.168.1.50:11434/v1",
         "apiKeyEnv": "LAN_KEY", "model": "m", "enabled": True, "capabilities": ["vision"]}
md.build_backends_from_registry({"schema_version": 1, "models": [entry]}, env={"LAN_KEY": "k"})
# -> [('lan_api', 'api', 'http://192.168.1.50:11434/v1')]   （本批之后能建了）
mg.check_health(dict(entry), timeout=0.2, env={"LAN_KEY": "k"})
# -> status 'unreachable',
#    detail '拒绝向非本机 http 端点发健康检查（API Key 会明文出网；请改用 https://）'
```

`mg.add_user_model("lan_api", kind="api", base_url="http://192.168.1.50:11434/v1", ...)`
也仍抛 `ValueError: kind=api 的远程端点必须使用 https`。

**影响**：env=1 后 registry 候选能用了，但 server 的网关健康面板（`_gateway_health_bundle` →
`model_gateway.check_health`，`app/server.py:3573`）仍显示 `unreachable`/拒绝，用户会以为不可用；
用户自加模型入口也仍不能保存同样的 LAN http 地址。逃生门仍不完整。

**建议**：`model_gateway._is_insecure_remote_url` / `_is_local_url` 也走统一 helper + env 门，
`check_health` / `add_user_model` / `_get_models` 三处一起改。

---

## R9-B-05 · P3 · allowlist 统一只改了明文检查，locality 分类仍不认 `*.localhost` / `host.docker.internal` → local_only 当云端

**位置**：`src/model_dispatcher_r880.py:1284-1304`（`_is_local_url`）、`:1361-1365`
（`backend_from_llm_settings` 的 LocalBackend 判定）、`:1006-1012`（local_only 过滤）、`:986-990`（local_first tier）。

**触发 / 实测（不设 env）**：

```python
import os, sys, json; sys.path.insert(0, "src")
os.environ.pop("SAFETY_ALLOW_PRIVATE_LLM", None)
import model_dispatcher_r880 as md
b = md.backend_from_llm_settings({"model": "m", "provider": "openai", "api_key": "k",
    "base_url": "http://ollama.localhost:11434/v1"})
# -> OpenAICompatBackend  kind='api'  cost_tier='paid_api'   （本批之前这里会 ValueError 远程 http）
plan = md.Dispatcher([b], policy="local_only").candidates()
# -> selected=[]；excluded reasons: ["policy=local_only 排除云端后端（照片不外发）"]
```

`http://host.docker.internal:11434/v1` 同样；`http://127.0.0.1:11434/v1` 才是 `LocalBackend` / selected。
registry 的 `kind=local_endpoint` 指向 `host.docker.internal` 时也会被 `local_only` 的第二条
`not _is_local_url(backend.base_url)` 排除（`:1008-1012`）。

**影响**：本批让这些地址通过了明文检查，但在 `local_only` 下仍被当云端拒绝（照片不出本机的
Ollama 用不了），`local_first` 还会把本机 Ollama 排到云端之后（kind=api → tier 1）。说明「统一」只统一了
允许明文的那一处，没统一 locality 语义；`*.localhost` 正是 R4-LF-07 表里要求放行的地址。

**建议**：明确 `*.localhost` / `host.docker.internal` 的 locality 语义并让 `_is_local_url` 复用
`is_local_http_host`（或至少在 UI/说明里明确 local_only 不支持这些地址）。

---

## R9-B-06 · P3 · 新加的 env 门读 `os.getenv`，不读调用方传入的 `env` 映射

**位置**：`src/model_dispatcher_r880.py:1467,1491`（`build_backends_from_registry` 的 `source_env`
已存在，但门用 `os.getenv`）、`src/model_roles.py:431`（`_base_url_field` 无 env 参数，用 `os.getenv`）；
对照 `src/llm.py:97`、`app/server.py:1434`（同样读全局，但这两处没有 env 参数）。

**触发 / 实测（进程 env 未设 `SAFETY_ALLOW_PRIVATE_LLM`）**：

```python
md.build_backends_from_registry(reg, env={"SAFETY_ALLOW_PRIVATE_LLM": "1", "LAN_KEY": "k"})
# -> []，skipped ['远程 http:// 会明文发送 API Key 与图片；请改用 https://']
dl.build_model_role_runtime(strategy, env={"SAFETY_ALLOW_PRIVATE_LLM": "1", "LAN_KEY": "k"})
# -> ModelRoleConfigError: ... insecure_remote_http(role=review.secondary, field=base_url)
```

但 `build_candidate_backends(env=...)` 的 policy/timeout/max_tokens/key 都从该 env 映射取
（`source_env = os.environ if env is None else env`，`src/dispatcher_llm_r884.py:192`），
`build_model_role_runtime(env=...)` 只把 env 用于 credential_resolver；
同一个 env 映射里 flag 被忽略，行为不一致。

**影响**：仅影响显式传 env 映射的调用方（测试、嵌入/多环境复用），生产默认 `os.environ` 路径不受影响；
但新门的参数语义不一致、不可注入测试。

**建议**：flag 也作为参数或从 `source_env` 读；`model_roles._base_url_field` / `load_role_config`
增加 env 参数（默认 `os.environ`）。

---

## 已核验闭合 / 边界（不计新增）

| 项 | 核验结果 |
|---|---|
| R3-LLM-05 递归包 `_post` | 探针：对同一 fake client 连续 `_capture_client_usage` 1200 次后 `client._post._usage_capture_wrapped is True`、只有一层；再调用只写最新 sink，旧 sink 不被污染，无 RecursionError。holder sink 语义在顺序复用下正确。并发方面 client 是 `threading.local`（`model_dispatcher_r880.py:438-445`），不同线程各自 client，未找到现实可达的 sink 串号路径。 |
| R3-LLM-06 `_norm_usage` | `_norm_usage({"total_tokens": 123})` → `{'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 123}`（不再返回 {}）；但下游见 R9-B-01。 |
| R3-LLM-07 非对象 llm_config | `llm_config.json` 写 `[]` → `load_llm_settings` 不再抛 `AttributeError`，回落默认值。 |
| R3-LLM-08 `_is_intranet_host` | `::1`、`0.0.0.0`、`localhost.`、`::ffff:127.0.0.1` → True；`api.example.com` → False。 |
| R3-LLM-09 `_pick_image` | 多图且 `source_image` 匹配不到 → None；单图 → 唯一路径；匹配到 basename 的路径优先。正常 pipeline 的 `source_image` 都是 `image_path.name`（`src/pipeline.py:609`），不会因绝对/相对路径差异误判。 |
| R3-LLM-10 `override_env` | `"false"/"0"/"no"/"off"` → False；`"true"/"1"/"yes"/"on"` → True；bool 保持原值。 |
| R3-REP-03 `--names` | `cmd_evaluate` 的数量/空名/重名/默认目录同名校验与 `src/evaluate.py:666-677` 一致；`run_final_risk_eval.sh` 是 1 report/1 name，不受影响；README 的空格分隔写法本批之前就因 argparse 单值 `--names` 而失败，不是本批回归。 |
| R4-LF-07 四路明文名单 | `llm.is_insecure_remote_http` / `md._is_insecure_remote_http` / `server.validate_llm_base_url` / `model_roles._base_url_field` 都调用 `is_local_http_host`。名单内容与 R4 报告建议一致（`localhost`、`host.docker.internal`、`*.localhost`、loopback、unspecified、IPv4-mapped）。未发现新增的远程主机绕过（`0.0.0.0`/`::` 只连本机；`.localhost` 为 RFC 6761 回环名）。**但** model_profiles / model_gateway 仍有旧名单（R9-B-03/04/05）。 |
| R5-B-04 role / registry | env=1：有效 `review.secondary` 配置 `enabled=True, errors=[]`；env 未设 → `insecure_remote_http`。`build_backends_from_registry` 的 `kind=api`、`kind=local_endpoint` LAN http 在 env=1 下能建；env 未设仍 skip。profile/gateway 见 R9-B-02/04。 |
| `is_local_http_host` 是否放宽过头 | 只按字面 host 判定（不解析 DNS），与原四处语义一致；`0.0.0.0`、`::`、`::ffff:127.0.0.1`、`host.docker.internal`、`*.localhost` 都是 R4 报告建议的集合；`rstrip(".")`、`ipv4_mapped` 只是归一化。未发现新增的「把公网 host 判成本机」的输入。 |
| `_capture_client_usage` 单图/多图路径 | 多图直连仍只在 `_direct_multi_image` 调 `_capture_client_usage`；单图走 dispatcher 的 `_usage_from_raw`，不受影响。 |
| `src/url_safety.py` 导入 | `llm` / `model_dispatcher_r880` / `model_roles` / `app/server.py` 的 `sys.path` 都含 `src`（server 在 `:35-36` 插入），新模块可导入；测试与 409 passed 验证。 |

**未改动生产代码；本轮只新增本报告。**
