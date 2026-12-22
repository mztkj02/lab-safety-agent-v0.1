# R5 独立复审 · B（llm / dispatcher / fusion / benchmark）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `058ddbc`
- 复审对象：R4 修复 `1b18a50..058ddbc`（含 `0aff985`、`331a0b8`、`f91b485`、`5f249b0`）
- 范围（只读）：`src/llm.py`、`src/model_dispatcher_r880.py`、`app/server.py`（仅
  `validate_llm_base_url`）、`src/bbox_fusion.py`、`src/risk_forecast.py`、
  `src/sensor_fusion.py`、`src/stream_ingest_r876.py`、`scripts/model_benchmark_r878.py`
- 先读：`reports/fusion/qa/reaudit4/R4_CLOSURE_r896.md`、`reaudit4_diff-llm-fusion.md`
  （另参考 `reaudit4_diff-eval-lab-aux.md` 的 R4-EL-02/05 两节）
- 本轮未改任何生产代码（src/app/ui/tests 未动），只新增本报告。探针全部只写 `%TEMP%`。
- **基准说明**：本报告所有结论/行号均针对提交 `058ddbc`（R4 HEAD）。报告落盘时工作区另有
  他人未提交的 R5 修复改动（`git status` 可见 `src/stream_ingest_r876.py`、
  `scripts/model_benchmark_r878.py`、`src/knowledge_base.py` 等被改，注释引用 R5-A/R5-B），
  不是本复审员所为；这些未提交改动不在本报告评审范围内（落盘后粗测 R5-B-01/02 两条已被
  工作区改动覆盖，仍需提交后另行复核）。

## 结论

**新增 4 条（P0 0 / P1 0 / P2 2 / P3 2）**。其中 2 条是 R4 修复自身的回归/未闭合
（R5-B-01 打码回归、R5-B-02 CLI pilot 预估仍丢实测 token），2 条是 R4 修复未覆盖到的
闭合缺口（R5-B-03 forecast 重试未闭合原复现、R5-B-04 逃生门只在 settings 路径生效）。
R4-LF-07 等 R4 已记录未修的 P3 未重报。

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R5-B-01** | **P2** | 回归 / 安全（打码失效） | `src/stream_ingest_r876.py:326-345`（`_sanitize_error`） | R4-LF-04 把 `_sanitize_error` 改成「URL 片段只交给 `redact_url`」，但对 `urlsplit` 能解析成功、端口是数字的畸形 URL（密码含未编码 `?`/`#`/`/`，如 `rtsp://admin:1234/secret@host/live`）不再走 `_SCHEME_USERINFO_RE` 兜底，密码明文回到错误文本里（1b18a50 会打成 `***`） |
| **R5-B-02** | **P2** | 修复不闭合 / 预估错误 | `scripts/model_benchmark_r878.py:171-182` | R4-EL-02 只在 `pre_est.cost.basis` 含「按实测 token」时透传实测 token；模型不在价目表、用户按文档传 `--price-in/--price-out` 时 pre_est 的 basis 是「价格未知 → 不估钱」，实测 token 仍被丢掉，CLI 确认门退回 1000 in / 500–1000 out（实测可低估 3 倍、绕过 `--max-cost-usd`） |
| **R5-B-03** | **P3** | 修复不闭合 | `src/risk_forecast.py:540-549` | R4-EL-05 的 6 次 `os.replace` 重试（总等待 0.30s）挡不住「读者句柄还开着」：R4 原复现（`with open(p) as fh: fh.read(); f.save(p)`）在本机仍于 0.31s 后抛 `PermissionError [WinError 5]` |
| **R5-B-04** | **P3** | 修复不闭合 / 逃生门不一致 | `src/model_dispatcher_r880.py:1463-1467,1487-1491`；对照 `src/llm.py:101,1190`、`app/server.py:1433-1443` | `SAFETY_ALLOW_PRIVATE_LLM=1` 只被 server/llm settings 路径接受；同样 env=1 下 registry 的 `kind=api` 与 `kind=local_endpoint` 私网 http 仍被 skip，`model_roles` 仍 disabled，`model_profiles.validate_base_url` 仍拒绝 —— 私网/LAN 模型换条路由就不可用 |

---

## R5-B-01 · P2 · 回归 / 安全 — `_sanitize_error` 对「数字端口 + 含 `/`/`?`/`#` 的密码」畸形 URL 不再打码

**归属**：`f91b485`（R4-LF-04 修法）。R4 之前的 `_sanitize_error` 先 `_URL_TOKEN_RE.sub(redact_url)`
再对整段文本做 `_redact_fragments(cleaned, scheme_userinfo=True)`；R4 改成逐段处理，URL token
只交给 `redact_url`，URL 之外的文本才走 scheme 兜底。

**问题**：`redact_url` 用 `urlsplit` 成功 + `parts.port` 不抛异常来判断「URL 可信」。
但 `rtsp://admin:1234/secret@host/live` 的 `netloc` 是 `admin:1234`（端口 1234 合法），
`/secret@host/live` 落到 path —— `redact_url` 看不出这是「密码里带 `/`」的畸形串，原样返回；
R4 之后又没有整段 scheme 兜底，密码 `1234/secret`（或 `1234?secret`、`1234#secret`）就明文留在
`_sanitize_error` 的输出里。`_SCHEME_USERINFO_RE` 在 R4 里已被放宽为允许 secret 含 `/`
（`f91b485`），只是这段文本已经不再经过它。

**位置**：`src/stream_ingest_r876.py:171`（`_URL_TOKEN_RE`）、`:184-187`
（`_SCHEME_USERINFO_RE`）、`:326-345`（`_sanitize_error`）。

**触发**：任何把 `_sanitize_error` 的结果放进异常消息/日志的入口（`StreamIngestError.__init__`
就在 `:203` 调它；ffprobe stderr 等路径同样走它）。摄像头 RTSP 密码里含 `/`、`?`、`#`
且 `/` 前面是纯数字（例如 `1234/abc`、`1234?abc`、`1234#abc`）即命中。

**复现（HEAD 实测，对照 1b18a50 的旧逻辑）**

```python
import sys; sys.path.insert(0, "src")
import stream_ingest_r876 as si

def old(text):  # 1b18a50 的 _sanitize_error 逻辑
    cleaned = si._URL_TOKEN_RE.sub(lambda m: si.redact_url(m.group(0)), text) if "://" in text else text
    return si._redact_fragments(cleaned, scheme_userinfo=True)

for s in ("rtsp://admin:1234/secret@host/live",
          "rtsp://admin:1234?secret@host/live",
          "rtsp://admin:1234#secret@host/live"):
    print(s); print("  old:", old(s)); print("  new:", si._sanitize_error(s))
```

实测输出：

```
rtsp://admin:1234/secret@host/live
  old: rtsp://admin:***@host/live
  new: rtsp://admin:1234/secret@host/live
rtsp://admin:1234?secret@host/live
  old: rtsp://admin:***@host/live
  new: rtsp://admin:1234?secret@host/live
rtsp://admin:1234#secret@host/live
  old: rtsp://admin:***@host/live
  new: rtsp://admin:1234#secret@host/live
```

对照：R4-LF-04 的合法 URL 误伤确实修好了
（`si._sanitize_error("open https://example.com:8080/a?next=me@x.com failed")`
→ 原样）；R3 原探针的非数字密码 `pa/ss`、`p?ss`、`p#ss` 仍被打成 `admin:***@host`
（这些走 `parts.port` 抛 `ValueError` → 兜底分支）。**只有「数字端口」这一子类回归**。

**影响**：错误信息/日志把摄像头凭据（含 `?`/`#`/`/` 的密码）明文写出，属 R3-FUS-04（P2）
同类泄密回归；不是误伤，而是漏打码。

**建议**：`urlsplit` 成功不等于 URL 合法——只对「authority 内无 userinfo、但 path/query/fragment
里出现 `user:secret@host` 形态」的 URL 也跑 `_SCHEME_USERINFO_RE`（或把该正则限制在
scheme:// 后第一个 `/`/`?`/`#` 之前的部分不成立时再兜底），同时保留 R4-LF-04 的合法 URL
用例为回归测试。

---

## R5-B-02 · P2 · 修复不闭合 — CLI pilot 确认门在 `--price-in/--price-out` 场景仍丢实测 token

**归属**：`331a0b8`（R4-EL-02）。新增逻辑在 `scripts/model_benchmark_r878.py:171-182`：
仅当 `"按实测 token" in pre_est["cost"]["basis"]` 且 tokens 字段齐全时才把
`in_tokens_per_image / out_tokens_range / tokens_measured=True` 传给 `estimate_cost`。

**问题**：`pre_est` 是库函数 `run_with_pilot` 用「模型名 + 无 CLI 单价参数」算出来的
（`src/model_benchmark_r878.py:1158-1160`）。当模型不在 `configs/model_prices_r885.json`
（新模型/自建端点，很常见）时，`tokens_measured=True` 仍取不到单价，`estimate_cost` 落到
`basis="价格未知 → 不估钱"`（`:606-610`）——没有「按实测 token」字样，条件为 False，
`extra={}`。随后 CLI 用用户的 `--price-in/--price-out` 重算，p_in/p_out 有了，但 token
回到默认 1000 in / (500,1000) out，**pilot 实测的 token 全部丢失**。

**位置**：`scripts/model_benchmark_r878.py:163-192`（条件在 `:171-182`）。

**触发**：`--pilot --yes --price-in X --price-out Y`，模型不在 cost_tracker 价目表
（文档明说可用 `--price-in/--price-out` 自填）。确认门打印的「校准后的全量预估」就是错的，
`--max-cost-usd` 也基于这份错值。

**复现（HEAD 实测；fake LLM 每张 usage 5000 in / 2000 out、latency 0.01s、5 张）**

```python
# 同 R4-EL-02 报告里的 CLI harness，只改 usage 与价格参数：
#   fake_llm -> {"text": '{"boxes": []}', "usage": {"prompt_tokens": 5000,
#                "completion_tokens": 2000}, "latency_s": 0.01, "error": None}
#   fake_llm.model = "my-brand-new-vlm";  fake_bench 返回 5 个假 item
cli.main(["--model", "my-brand-new-vlm", "--n", "5", "--workers", "2", "--pilot", "--yes",
          "--price-in", "0.2", "--price-out", "0.8", "--max-cost-usd", "0.01"])
```

实测输出（stdin 给 `n\n` 停在 pilot）：

```
pilot 已跑完；全量还一次都没开始。以下是校准后的全量预估：
  输入 token  : ≈5,000（1000 / 张）
  预计费用    : $0.003 – $0.005（约 $0.004）  [in $0.2/Mtok, out $0.8/Mtok]
```

按实测 5000 in / 2000 out × 5 张 × 单价 $0.2/$0.8 per Mtok，真实应为
`5*5000*0.2/1e6 + 5*2000*0.8/1e6 = $0.005 + $0.008 = $0.013`，确认门报 `$0.004` 并放行
（`--max-cost-usd 0.01` 未被拦截，`rc=0`）。反向（实测 token 比默认少）会高估并误拦。

**对照（原 R4-EL-02 复现已闭合）**：用 R4 报告的 `deepseek/deepseek-v4.1-flash`
（usage 100/20、5 张）重跑，pilot 后确认门打印 `≈500（100 / 张）`、
`$0.0001 – $0.00058（约 $0.00034）[in $0.2/Mtok, out $0.8/Mtok（按实测 token）]`，
说明「模型有 token 单价」路径修好了；缺的正是「无价目表 + 用户自填价」这一路径。

**建议**：不要用 `basis` 文案当判据。直接从 `pre_est["tokens"]` 的
`in_per_image / out_per_image_range` 与 `cost.basis` 无关地透传（例如只要
`pre_est["tokens"]["in_per_image"] != 1000` 或 `pre_est.get("time",{}).get("latency_basis")=="实测单次延迟"`
就认为 pilot 有实测 token），或让 `run_with_pilot` 的 `pre_est` 同时带上 CLI 的单价参数，
或把 `tokens_measured` 单独存进 `pre_est` 而不依赖 `cost.basis`。补一条走 CLI main +
`before_full` 的 `--price-in/--price-out` 回归测试。

---

## R5-B-03 · P3 · 修复不闭合 — `risk_forecast.save` 的 `os.replace` 重试仍挡不住原复现

**归属**：`331a0b8`（R4-EL-05）。`src/risk_forecast.py:540-549` 在 `_os.replace(tmp, path)` 外层
加了 `for _attempt in range(6)`，`PermissionError` 时 `sleep(0.02*(_attempt+1))`，
总等待 `0.02+0.04+0.06+0.08+0.10 = 0.30s`，第 6 次仍失败就 `raise`。

**问题**：Windows 上只要读者用普通 `open()` 持有目标文件句柄，`os.replace` 在整个持有期间
都抛 `PermissionError [WinError 5]`，不是「瞬时占用」。R4 报告给出的最小复现就是
`with open(p, "r", encoding="utf-8") as fh: fh.read(); f.save(p)`（句柄在 `save` 期间保持打开）。
本轮在 HEAD 重跑该复现，0.31s 后仍然抛错——**R4-EL-05 的原复现没有闭合**。

**复现（HEAD 实测，Windows）**

```python
import sys, tempfile, time; from pathlib import Path
sys.path.insert(0, "src"); from risk_forecast import RiskForecaster
p = Path(tempfile.mkdtemp()) / "risk_forecast.json"
f = RiskForecaster(); f.save(p)
with open(p, "r", encoding="utf-8") as fh:
    fh.read()
    t = time.perf_counter()
    try:
        f.save(p); print("save OK", round(time.perf_counter()-t, 3))
    except Exception as e:
        print("save FAILED", round(time.perf_counter()-t, 3), type(e).__name__, e)
```

实测：

```
save FAILED 0.31 PermissionError [WinError 5] 拒绝访问。: '...\risk_forecast.json.xxx.tmp' -> '...\risk_forecast.json'
```

**影响**：同 R4-EL-05：重训与在线 `RiskForecaster.load()`（`pipeline.py` 的 `Path.read_text()`）
重叠时，重训结果仍可能落不了盘。实际 `read_text()` 的打开窗口很短，重试能覆盖「瞬时」
窗口（这点比 R4 前好），但 R4 自己的「打开后 save」回归用例仍失败，不能算闭合。

**建议**：把重试窗口放宽到秒级（如 10–20 次 × 50–100ms），或改用读者允许 delete-share
打开（Windows `CreateFileW(FILE_SHARE_DELETE)`），或失败时保留 tmp 并给出明确错误；
至少把 R4 的「打开目标后再 save()」固化成 Windows 测试。

---

## R5-B-04 · P3 · 修复不闭合 — `SAFETY_ALLOW_PRIVATE_LLM=1` 逃生门只在 settings 路径生效

**归属**：`0aff985`（R4-LF-01）只改了 `app/server.py:1433-1443` 与 `src/llm.py:101`
（另在 `llm.build_vision_llm:1190`、`model_dispatcher_r880.backend_from_llm_settings:1344`
加了同一 env 判断）。**同一 env=1 下**，其他仍会构造/校验 LLM 端点的入口没有同步：

| 入口 | env=1 + `http://192.168.1.50:11434/v1` | 位置 |
|---|---|---|
| `server.validate_llm_base_url` | **接受** | `app/server.py:1433-1443` |
| `llm.validate_llm_settings` | **接受** | `src/llm.py:101` |
| `md.build_backends_from_registry`（kind=api） | **skip**：「远程 http:// 会明文发送…」 | `src/model_dispatcher_r880.py:1463-1467` |
| `md.build_backends_from_registry`（kind=local_endpoint） | **skip**：「local_endpoint 远程 http://…」 | `src/model_dispatcher_r880.py:1487-1491` |
| `model_roles.load_role_config` | `enabled=False, errors=[insecure_remote_http]` | `src/model_roles.py:426-437` |
| `model_profiles.validate_base_url`（默认参数） | `ProfileError 远程端点必须使用 https://` | `src/model_profiles_r888.py:230-264` |

**触发**：按文档设置 `SAFETY_ALLOW_PRIVATE_LLM=1` 接另一台私网机器的 Ollama/vLLM
（`http://192.168.1.50:11434/v1`）。主「模型设置」保存/加载现在能过，但同一地址一旦作为
registry 条目（`kind=api` 或 `local_endpoint`）、模型档案（profile）或角色端点使用，就会被
静默跳过/禁用/拒绝——而 R4-LF-01 的标题就是「恢复 SAFETY_ALLOW_PRIVATE_LLM=1 逃生门」。

**复现（HEAD 实测，`os.environ["SAFETY_ALLOW_PRIVATE_LLM"]="1"`）**

```python
import os, sys
sys.path[:0] = ["src", "app"]
os.environ["SAFETY_ALLOW_PRIVATE_LLM"] = "1"
import llm, server, model_dispatcher_r880 as md, model_roles as mr, model_profiles_r888 as mp
u = "http://192.168.1.50:11434/v1"
print(server.validate_llm_base_url(u), llm.validate_llm_settings({"base_url": u, "api_key": "k"})["base_url"])
reg = {"schema_version": 1, "models": [
  {"id": "lan_api", "kind": "api", "baseURL": u, "apiKeyEnv": "LAN_KEY", "model": "m",
   "capabilities": ["vision"], "enabled": True},
  {"id": "lan_ep", "kind": "local_endpoint", "baseURL": u, "model": "m",
   "capabilities": ["vision"], "enabled": True}]}
bs, notes = md.build_backends_from_registry(reg, env={"LAN_KEY": "x"})
print("built:", [(b.name, b.kind) for b in bs]); print("skipped:", notes["skipped"])
```

实测：

```
server.validate_llm_base_url -> ACCEPT http://192.168.1.50:11434/v1
llm.validate_llm_settings    -> ACCEPT http://192.168.1.50:11434/v1
registry built: []   skipped: [{'id':'lan_api','reason':'远程 http:// 会明文发送 API Key 与图片；请改用 https://'},
                              {'id':'lan_ep','reason':'local_endpoint 远程 http:// 会明文发送图片；请改用 https://'}]
role enabled: False  errors: ['insecure_remote_http']
profile validate_base_url: REJECT ProfileError 远程端点必须使用 https://…
```

（`model_profiles.to_dispatcher_candidates` 在 `:1476` 也会把该档案直接 `continue` 过滤掉；
`model_gateway.add_user_model` 在 `:808,815` 同样不认 env，新增/健康检查 `:371,:477` 也不认。）
**影响**：私网/LAN 本地模型在 settings 主链路可用，但同一模型换 registry / profile / role
路由就不可用；用户看不到「需要 env」以外的解释。属 R4-LF-01 的闭合缺口（不是重报 R4-LF-07：
那是 host 名单不一致，这里是 env 开关本身没传到）。

**建议**：把 env 判断收口到一个共享 helper（例如
`allow_insecure_remote = os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1"`），registry / roles /
profiles / gateway 的远程 http 检查全部接受同一 env；补参数化测试覆盖上面六个入口。

---

## R4 修复逐项复核（闭合矩阵）

运行环境：`.venv\Scripts\python.exe`（Python 3.12，Windows），HEAD `058ddbc`。

| R4 项 | 复核结果 | 证据（HEAD 实测） |
|---|---|---|
| R4-LF-01 逃生门 | **settings 路径闭合；registry/roles/profiles 未覆盖 → R5-B-04** | env=1：`server.validate_llm_base_url`/`llm.validate_llm_settings` 接受 LAN http；无 env 时 R3 测试仍拒绝（`tests/test_r3_llm_p2_fixes.py` 全过） |
| R4-LF-02 env 覆盖远程 http | **闭合** | env `SAFETY_LLM_BASE_URL=http://api.example.com/v1`：`build_vision_llm` → `ValueError`；`backend_from_llm_settings` → `ValueError`；`build_candidate_backends` 候选 `[]`；改 `https://` 后 `OpenAICompatibleVisionLLM` 正常构造（正常 https 路径不受影响） |
| R4-LF-03 add_user_model merge | **闭合** | 旧条目 `excluded=True/status=excluded/tested_on=0.61/weights_paths=["old.pt"]`，`add_user_model("m", weight=0.6)` 后全部保留；`add_user_model("m", [])` 后 `weights_paths=[]`；显式 `tested=False` 正常写入 |
| R4-LF-04 `_sanitize_error` 合法 URL 误伤 | **原误伤闭合，但引入漏打码回归 → R5-B-01** | `_sanitize_error("open https://example.com:8080/a?next=me@x.com failed")` 原样返回；`redact_url` 的 `p?ss`/`p#ss`/`pa/ss` 仍 `admin:***@host`；数字端口+含 `/`/`?`/`#` 密码不再打码 |
| R4-LF-05 `Callable` import | **闭合** | `typing.get_type_hints(sensor_fusion._select_alarm_sensors)` 不再 `NameError` |
| R4-LF-06 registry `local_endpoint` 远程 http | **原用例闭合；env=1 下同样被拒 → R5-B-04** | `kind=local_endpoint` `http://api.example.com/v1` → skipped；`http://127.0.0.1:11434/v1` → 仍建 `LocalBackend` |
| R4-EL-02 CLI pilot token | **原 deepseek 路径闭合；无价目表+`--price-in/out` 路径仍丢 → R5-B-02** | 见上：100/张、$0.00034 正常；unknown model + 自填价：1000/张、$0.004（实测应 $0.013） |
| R4-EL-05 forecast replace 重试 | **未闭合 → R5-B-03** | 原复现 `with open(p) as fh: fh.read(); f.save(p)` → 0.31s 后仍 `PermissionError [WinError 5]` |
| R4-LF-07（未修 P3） | 未重报 | `host.docker.internal` / `*.localhost` 名单不一致仍在（R4 已记录） |

## 测试 / 探针运行记录

| 命令 | 结果 |
|---|---|
| `pytest -q tests/test_r4_fixes.py tests/test_r4_eval_lab_fixes.py tests/test_r3_llm_p2_fixes.py tests/test_r3_fusion_p2_fixes.py tests/test_llm_retry.py tests/test_sensor_fusion.py tests/test_stream_ingest_r876.py tests/test_stream_ingest_r896_security.py tests/test_bbox_fusion_r816.py tests/test_risk_forecast_integration.py tests/test_model_benchmark_r878.py` | **190 passed in 24.31s** |
| `pytest -q tests/test_dispatcher_r880.py tests/test_dispatcher_r896_local_only_fix.py tests/test_llm_r896_fixes.py tests/test_p2_llm_r896.py tests/test_p2_server4_r896.py tests/test_model_roles.py tests/test_usermodel_flow_r839.py tests/test_sensor_fusion_integration.py tests/test_risk_forecast_integration.py tests/test_llm_error_decode.py tests/test_ux05_agents_llm_status.py` | **491 passed in 25.39s** |
| `.venv\Scripts\python.exe -X utf8 reports/fusion/qa/reaudit3/probes/repro_r3_src_llm.py` | P1/P2/P3/P4 与 R4 记录一致（旧 P3 仍在，不重报）；P5 按 R3 修复后的预期在 `CallBudget.from_role` 处 fail-closed 结束（role 已 `enabled=False`） |
| `.venv\Scripts\python.exe -X utf8 reports/fusion/qa/reaudit3/probes/repro_r3_src_fusion_probe.py` | F1 reset 后 track 正常（`[[],[0],[0],[0],[0],[0]]`，0 warning）；F2 去重 1 条；F4 四条畸形 URL 仍打码；F5 为旧探针预期（未传字段）但 R4-LF-03 探针实测保留 |
| 本报告内联的 6 个探针（`%TEMP%\r5_*_probe.py`，只写临时目录） | R5-B-01/02/03/04 均实测复现；LF-02/05/06 闭合探针通过 |
| `pytest -q tests`（全量） | 见文末附注（后台运行） |

**附注（全量 pytest）**：**1 failed, 4396 passed, 2 skipped, 7 warnings in 268.14s**。唯一失败是
`tests/test_video_analyzer_r876.py::test_cli_mock_end_to_end`：子进程 stdout 是 GBK 字节
（`0xca`）而父进程按 UTF-8 解码 → reader 线程 `UnicodeDecodeError` → `completed.stdout=None`
→ 测试里 `assert "simulated" in completed.stdout` 抛 `TypeError`。与本轮 diff 无关
（`git diff --name-only 1b18a50..HEAD` 无 `video_analyzer_r876.py`/`scripts/video_analyze_r876.py`），
设置 `PYTHONIOENCODING=utf-8` 后单跑该测试 **1 passed in 11.24s**。属控制台编码环境问题，
不计新增缺陷。

## 已核验、但不计新增的边界

- **逃生门「过头」**：`SAFETY_ALLOW_PRIVATE_LLM=1` 时 `is_insecure_remote_http` 判断被整体跳过，
  `http://api.example.com/v1` 这种公网 http 也会被 server/llm 接受（1b18a50 会拒绝）。
  但这正是 R4-LF-01 报告里建议的写法（`if os.getenv(...) == "1": return value`，且恢复的是
  R3 之前的既有行为），所以不作为新增缺陷；只提醒：若只想放行私网，应把 env=1 的豁免限制在
  `ip.is_private` / loopback / `.local` 主机，而不是所有 `http://`。
- **R4-LF-03 的 `status` 残留**：`status` 改为无条件沿用旧值后，若手工把旧条目的
  `status` 置为 `available` 再调用 `add_user_model(..., tested=False)`，`status` 仍是
  `available`（`_fusion_status` 优先认 `status`）。仓库内没有把 user model 的 `status`
  写成 `available` 的运行时代码路径（`tested=True` 只有测试调用），故不计新增；建议后续
  让 `status` 在 `tested` 显式变化时同步派生。
- **测试缺口（不计缺陷）**：R4 的 LF 修复（`0aff985`）没有新增任何回归测试；R4-EL-02 也
  没有新增走 CLI `main` 的测试（`tests/test_r4_eval_lab_fixes.py` 只覆盖 zone 否定）。
  R4 的「全量 4394 passed」不能证明这些路径；本轮 681 条相关测试也全过但未覆盖上述 4 条。
- R4 已记录未修的 R3 旧 P3（如 R4-LF-07、R3-LLM-05/06/07/08/09/10、R3-FUS-03）未重报。
