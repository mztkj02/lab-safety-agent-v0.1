# R4 独立复审 · llm / dispatcher / fusion 八文件 diff

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，branch `1221night`，HEAD `1b18a50`
- 对比基线：`31b872a`（R3 修复前）；对象：`0ad8fcf`（llm）、`4d37304`（fusion）等 R3 修复提交
- 范围（只读，未改 src/app/ui/tests）：
  `src/llm.py`、`src/model_dispatcher_r880.py`、`src/model_roles.py`、`app/server.py`
  （只审 `validate_llm_base_url` 部分）、`src/tracking.py`、`src/sensor_fusion.py`、
  `src/bbox_fusion.py`、`src/stream_ingest_r876.py`
  （`git diff --stat 31b872a..HEAD`：8 files, +124 / −12）
- 先读：`reports/fusion/qa/reaudit3/R3_CLOSURE_r896.md`、`reaudit3_src-llm.md`、`reaudit3_src-fusion.md`
- 结论：**新增 7 条（P0 0 / P1 0 / P2 3 / P3 4）**。其中 4 条是 R3 修复引入的新回归/新 bug
  （R4-LF-01 / 04 / 05 / 07），3 条是 R3 P2 修复的闭合缺口（R4-LF-02 / 03 / 06）。
  R3 已记录未修的 P3 未重报。

## 新增缺陷一览

| ID | 级别 | 类型 | 位置 | 一句话 |
|---|---|---|---|---|
| **R4-LF-01** | **P2** | 回归 / 可用性 | `src/llm.py:101-102`；`app/server.py:1433-1440` | 新加的远程 http 拒绝放在 `SAFETY_ALLOW_PRIVATE_LLM=1` 判断**之前**：文档承诺的私网/LAN Ollama 地址现在保存/测试被拒，已存配置还会被 `load_llm_settings` 静默丢弃 |
| **R4-LF-02** | **P2** | 安全 / R3-LLM-02+11 未闭合 | `src/llm.py:158-180`；`src/dispatcher_llm_r884.py:193,224-227,337-340`；`src/model_dispatcher_r880.py:1315-1365` | `SAFETY_LLM_BASE_URL`（`.env`/环境变量）不经过 `validate_llm_settings`：远程 `http://` 仍进 `build_vision_llm` / dispatcher 的 `settings_llm` 候选，实测会向该地址发 `Authorization: Bearer` + 图片 |
| **R4-LF-03** | **P2** | 修复不闭合 / 数据 | `src/bbox_fusion.py:1140-1186`（`:1165-1172` 默认值、`:1128-1129`、`:1186` 合并） | R3-FUS-05 的 merge 仍用 `entry` 的无条件默认值盖掉旧值：`excluded`→False、`status`→`untested`、`tested_on_pilot15_ap50`→None；显式 `weights_paths=[]` 也清不掉旧路径 |
| **R4-LF-04** | **P3** | 回归 / 误伤（诊断） | `src/stream_ingest_r876.py:184-187,247-260,326-339` | `_SCHEME_USERINFO_RE` 放开 `?`/`#` 后，`_sanitize_error` 把**合法** URL（端口 + query/path 里带 `@`）误当 userinfo：`https://example.com:8080/a?next=me@x.com` → `https://example.com:***@x.com` |
| **R4-LF-05** | **P3** | 新 bug / 类型注解 | `src/sensor_fusion.py:17,580` | 新参数注解用了 `Callable`，但 typing import 没加；因 `from __future__ import annotations` 暂不炸，`typing.get_type_hints(_select_alarm_sensors)` 会 `NameError: name 'Callable' is not defined` |
| **R4-LF-06** | **P3** | 安全 / R3-LLM-11 未闭合 | `src/model_dispatcher_r880.py:1484-1489` | 远程 http 检查只加在 `kind=="api"`；`kind=="local_endpoint"` 分支仍照建 `LocalBackend`，`auto`/`local_first` 可选中它，把图片 POST 到 `http://` 远端 |
| **R4-LF-07** | **P3** | 回归 / 放行名单不一致 | `src/model_dispatcher_r880.py:1283-1312`；对照 `src/llm.py:70,82`、`app/server.py:1433`、`src/model_roles.py:428` | 四处各自维护本机名单：`host.docker.internal` / `*.localhost` 在 settings 放行、在 registry 被当远程 http 跳过（R3 前能建）；`http://[::]` 反过来 dispatcher 放行、settings 拒绝 |

---

## R4-LF-01 · P2 · 回归 — `SAFETY_ALLOW_PRIVATE_LLM=1` 不再放行私网 http 模型

**归属**：`0ad8fcf`（R3-LLM-02）。R3 报告的修法原话是「本机/内网显式放行的既有开关
（`SAFETY_ALLOW_PRIVATE_LLM` 等）保持不变」，实际代码把新检查插在了开关之前。

**位置**

- `app/server.py:1433-1440`：新 `if parsed.scheme == "http" and host not in {...}` 直接 `raise`；
  `:1441-1442` 的 `if os.getenv("SAFETY_ALLOW_PRIVATE_LLM") == "1": return value` 变成不可达（对私网 http 而言）。
- `src/llm.py:101-102`：`validate_llm_settings` 无条件 `is_insecure_remote_http`，函数里没有
  `SAFETY_ALLOW_PRIVATE_LLM` 的判断；而 `/api/settings` 先调它、再调 server 的校验（`app/server.py:1999-2000`）。
- `src/llm.py:163-168`：`load_llm_settings` 把 `validate_llm_settings(raw_payload)` 的 `ValueError`
  吞掉置 `saved = {}`，于是**旧 LAN 配置静默消失**，回落到 `.env`/默认值。

**触发条件**：`SAFETY_ALLOW_PRIVATE_LLM=1`，模型在另一台私网机器上（`http://192.168.1.50:11434/v1`、
`http://gpu-server.local:11434/v1`）。这是 `docs/MODEL_ACCESS_r873.md:122-127,232,243`、
`docs/LOCAL_MODEL_SETUP.md:52-56`、`README.md:294-295` 明确写出的用法。

**复现（实测，`SAFETY_ALLOW_PRIVATE_LLM=1`）**

```python
import os, sys
sys.path[:0] = ["src", "app"]
os.environ["SAFETY_ALLOW_PRIVATE_LLM"] = "1"
import llm, server

server.validate_llm_base_url("http://192.168.1.50:11434/v1")   # ValueError（基线：返回原值）
llm.validate_llm_settings({"base_url": "http://192.168.1.50:11434/v1", "api_key": "k"})  # ValueError
```

实测输出：

```
server.validate_llm_base_url ACCEPT: http://127.0.0.1:11434/v1
server.validate_llm_base_url REJECT: http://192.168.1.50:11434/v1 -> 远程 http:// 会明文发送 API Key 与图片…
server.validate_llm_base_url REJECT: http://gpu-server.local:11434/v1 -> 同上
server.validate_llm_base_url ACCEPT: https://192.168.1.50:11434/v1
llm.validate_llm_settings ACCEPT: http://127.0.0.1:11434/v1
llm.validate_llm_settings REJECT: http://192.168.1.50:11434/v1
llm.validate_llm_settings REJECT: http://gpu-server.local:11434/v1
```

已存配置被静默丢弃（临时 root，`configs/llm_config.json` 写上述 LAN 地址 + 假 key + `override_env:true`）：
在清空 `SAFETY_LLM_*` 的进程里 `load_llm_settings(root)` 返回
`{'base_url': 'https://api.openai.com/v1', 'model': 'gpt-4o-mini'}`、`api_key` 为空 → 主链回落 mock。
（本仓库进程里 `.env` 有 bigmodel 值时会回落 `.env` 值；同样是丢配置，只是来源不同。）

**影响**：既有私网/局域网模型配置（常见于实验室 GPU 服务器、另一台机器上的 Ollama/vLLM）
保存/测试返回 400；已存的则静默变 mock，且界面不会提示配置被拒。

**最小修法**：把 `SAFETY_ALLOW_PRIVATE_LLM=1` 当逃生门保留：
`server.validate_llm_base_url` 在 scheme/host 基础校验后、新 http 检查前
`if os.getenv(...) == "1": return value`；`llm.is_insecure_remote_http`（或
`validate_llm_settings`）也接受同一 env（或传 `allow_private` 参数）。
补测试：env=1 时 LAN http 通过、无 env 时拒绝、LAN https 始终通过。

---

## R4-LF-02 · P2 · 安全 — `.env`/`SAFETY_LLM_BASE_URL` 的远程 http 仍绕过新门

**归属**：R3-LLM-02 / R3-LLM-11 的闭合缺口。R3 报告说
「`validate_llm_settings` 是 GUI 保存、连接测试、环境变量覆盖、build_vision_llm 的公共入口」，
但 `load_llm_settings` 是**先**校验已保存 JSON、**后**才用 `os.getenv` 覆盖
（`src/llm.py:172-180`），覆盖后的值没有再校验。

**位置**

- `src/llm.py:158-180`：`saved = validate_llm_settings(raw_payload)` 之后，`SAFETY_LLM_BASE_URL`
  直接覆盖 `settings["base_url"]`，无 `is_insecure_remote_http`。
- `src/llm.py:1165-1203`：`build_vision_llm(settings)` 直接用传入/生效 settings 建 client，不再校验。
- `src/dispatcher_llm_r884.py:193,224-227`：`build_candidate_backends` 用 `load_llm_settings()`
  的结果直接调 `backend_from_llm_settings`，无 http 检查；`:337-340` 的 registry 分支才有检查。
- `src/model_dispatcher_r880.py:1315-1365`：`backend_from_llm_settings` 自身没有 http 检查。

**触发条件**：按文档在 `.env` 或进程环境设
`SAFETY_LLM_BASE_URL=http://api.example.com/v1`、`SAFETY_LLM_API_KEY=...`、`SAFETY_LLM_MODEL=...`
（默认 `SAFETY_MODEL_DISPATCH` 开启）。不经过 GUI 保存，所以新校验永远看不到它。

**复现（实测；用假 key，临时 root 无 llm_config）**

```python
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, "src")
os.environ.update({"SAFETY_LLM_BASE_URL": "http://api.example.com/v1",
                   "SAFETY_LLM_MODEL": "r4-model", "SAFETY_LLM_API_KEY": "sk-r4-fake"})
import llm, model_dispatcher_r880 as md, dispatcher_llm_r884 as dl
s = llm.load_llm_settings(Path(tempfile.mkdtemp()))
b = llm.build_vision_llm(s)                       # OpenAICompatibleVisionLLM，base_url 仍是 http
md.backend_from_llm_settings(s)                   # OpenAICompatBackend，key_configured=True
dl.build_candidate_backends(settings=s, project_root=Path(tempfile.mkdtemp()), env=os.environ)[0]
```

实测：

```
load_llm_settings base_url: http://api.example.com/v1 | has_key: True
build_vision_llm: OpenAICompatibleVisionLLM http://api.example.com/v1
backend_from_llm_settings: OpenAICompatBackend kind: api base_url: http://api.example.com/v1 key_configured: True
dispatcher candidates: [('settings_llm', 'api', 'http://api.example.com/v1')]
_post would send: [('http://api.example.com/v1/chat/completions', 'Bearer ')]
```

（最后一行是把 `llm._open_url` 换成只记录请求的假实现后跑 `b._post(...)` 得到的；未发网络。）

**影响**：与 R3-LLM-02 相同的明文泄露面——`Authorization: Bearer <key>` 与 base64 图片
会发往 `http://` 公网地址；且这条是文档推荐的 `.env` 配置路径。R3-LLM-11 的
`build_backends_from_registry` 检查管不到 settings 候选。

**最小修法**：在 `load_llm_settings` 合并 env 之后（`build_vision_llm` 取到最终 `base_url` 时）
再调一次 `is_insecure_remote_http`；并在 `backend_from_llm_settings` 构造前同样拒绝
（或让 `build_candidate_backends` 的 settings 分支 skip 并写 reason）。
补测试：env 远程 http → 候选为空/抛 ValueError；env https 与 loopback http 仍通过。

---

## R4-LF-03 · P2 · 修复不闭合 — `add_user_model` merge 的默认值仍覆盖旧状态

**归属**：`4d37304`（R3-FUS-05）。R3 的修法承诺「未传参数保留旧值」，
但只对 weight/enabled/tested/family/kind/label/notes/paths 做了 existing 回填；
`entry.update(...)` 里另外几个**无条件默认值**仍会在 `{**existing, **entry}` 时盖掉旧值。

**位置**

- `src/bbox_fusion.py:1165-1172`：`tested_on_pilot15_ap50: None`、`status: "untested"`、
  `excluded: False`（还有 `source_type: "user"`、`user_added: True` 等）不读 existing。
- `src/bbox_fusion.py:1186`：`user_models[i] = {**existing, **entry}` → `entry` 的默认值优先。
- `src/bbox_fusion.py:1128-1129`：`if not paths: paths = list(existing.get("weights_paths") or [])`
  → 显式传 `weights_paths=[]` 也被当成「没传」，永远清不掉旧路径。

**复现（实测，临时 fusion_sources.json）**

```python
import json, tempfile, sys
from pathlib import Path
sys.path.insert(0, "src")
import bbox_fusion as bf

p = Path(tempfile.mkdtemp()) / "fusion_sources.json"
p.write_text(json.dumps({"sources": [], "defaults": {}, "user_models": [{
    "name": "m", "kind": "api", "api_key_env": "MY_KEY",
    "base_url": "https://api.example.com/v1", "model": "mv", "provider": "prov",
    "weight": 0.4, "enabled": True, "tested": True, "status": "excluded",
    "excluded": True, "tested_on_pilot15_ap50": 0.61,
    "source_type": "user", "user_added": True, "weights_paths": []}]}), encoding="utf-8")
bf.add_user_model("m", weight=0.6, config_path=p)
a = json.loads(p.read_text(encoding="utf-8"))["user_models"][0]
print({k: a[k] for k in ("excluded", "status", "tested", "tested_on_pilot15_ap50")})
```

实测：

```
after weight-only update: {'excluded': False, 'status': 'untested', 'tested': True,
                           'tested_on_pilot15_ap50': None, 'kind': 'api',
                           'base_url': 'https://api.example.com/v1'}
```

`kind/api_key_env/base_url/model/provider` 这些 R3 用例点名的字段确实保住了；但
`excluded` 从 True 变 False（`active_sources`/`fuse_sources` 会重新把这个来源计入），
`status`、`tested_on_pilot15_ap50` 也丢了。第二个实测：旧条目 `weights_paths:["old.pt"]`，
调 `add_user_model("m2", [], kind="api", base_url="https://api.example.com/v1")` 后
`weights_paths` 仍是 `["old.pt"]`。

**影响**：只改权重/标签的一次更新会悄悄解除「已排除」状态、抹掉 AP 记录；
想从 local_weights 迁到 api 而显式清空 `weights_paths` 的调用清不掉。

**最小修法**：给 `entry` 的这些字段也从 existing 取值（`excluded`、`status`、
`tested_on_pilot15_ap50`、`source_type` 等），或改成「只写调用方显式给过的键 + 必要派生键」；
`weights_paths` 用 `if weights_paths is None and weights_path is None` 才回填 existing，不用 `not paths`。
补测试：excluded/tested_on 保留；显式 `[]` 能清空。

---

## R4-LF-04 · P3 · 回归 — `_sanitize_error` 对合法 URL 的端口/query 误打码

**归属**：`4d37304`（R3-FUS-04）。旧 `_SCHEME_USERINFO_RE` 的 secret 是 `[^\s?#]+`（贪婪），
新的是 `[^\s]+?`（懒惰且允许 `?`/`#`）。`redact_url` 对合法 URL 走 `urlsplit` 分支，所以它本身
没问题；但 `_sanitize_error` 先 `_URL_TOKEN_RE.sub(redact_url)` 得到原样的合法 URL，随后
`_redact_fragments(cleaned, scheme_userinfo=True)` 又用新正则扫整段文本，于是把
`host:port/path?x=me@...` 当成 `user:secret@host`。

**位置**：`src/stream_ingest_r876.py:184-187`（新正则）、`:247-260`（`_redact_fragments`）、
`:326-339`（`_sanitize_error` 先 URL 再全文兜底）。

**复现（实测，同一段在 31b872a 不变、HEAD 被改）**

```python
import sys; sys.path.insert(0, "src")
import stream_ingest_r876 as si
si._sanitize_error("open https://example.com:8080/a?next=me@x.com failed")
```

```
in : open https://example.com:8080/a?next=me@x.com failed
out: open https://example.com:***@x.com failed        # 基线输出 = 原串
in : open https://example.com:8080/?email=a@b.com failed
out: open https://example.com:***@b.com failed
si.redact_url("https://example.com:8080/a?next=me@x.com")  # 仍原样：正常分支不受影响
```

**影响**：仅 `_sanitize_error`/兜底文本路径（错误信息、日志、ffprobe stderr）会把
真实主机端口/路径改成不存在的 userinfo，排障时看不到真实地址。不是新的泄密，反而打多了。

**最小修法**：只对 `urlsplit` 失败/无 netloc 的片段走 `scheme_userinfo=True` 兜底
（`_sanitize_error` 已先替换过 `_URL_TOKEN_RE`，对已成功解析的 URL 不要再做 scheme 正则）；
或把 scheme 正则的 secret 限制在 authority（`[^\s/?#]+` 之外只允许 `/`），避免跨到 path/query。
补测试：上例 `_sanitize_error` 原样、`rtsp://admin:p?ss@host/live` 仍打成 `***`。

---

## R4-LF-05 · P3 · 新 bug — `sensor_fusion` 用了 `Callable` 但没 import

**归属**：`4d37304`（R3-FUS-02）新增 `alarm_like` 参数时的注解。

**位置**：`src/sensor_fusion.py:17` 的 `from typing import Any, Dict, List, Mapping, Optional,
Sequence, Union` 没有 `Callable`；`:580` 写了
`alarm_like: Optional[Callable[[Mapping[str, Any]], bool]] = None`。

**复现（实测）**

```python
import sys, typing; sys.path.insert(0, "src")
import sensor_fusion as sf
typing.get_type_hints(sf._select_alarm_sensors)
```

```
NameError: name 'Callable' is not defined
```

**影响**：因 `from __future__ import annotations`，`import sensor_fusion` 与现有 pytest
都不炸（仓库里没搜到 `get_type_hints` 调用）；但只要类型自省/文档/类型校验器求值注解就会崩。
没有现网触发路径，故 P3。

**最小修法**：typing import 加 `Callable`。补一句 `get_type_hints` 的回归即可。

---

## R4-LF-06 · P3 · R3-LLM-11 未闭合 — registry 的 `local_endpoint` 仍可指向远程 http

**归属**：`0ad8fcf`（R3-LLM-11）。R3 报告的最小修法明确写了
「`kind=api`（及 `local_endpoint` 的 baseURL）」，实际只加了 `kind=="api"` 的分支。

**位置**：`src/model_dispatcher_r880.py:1460-1464` 只检查 api；`:1484-1489` 的
`elif kind == "local_endpoint": backend = LocalBackend(...)` 没有任何 scheme/host 校验。
`LocalBackend` 继承 `OpenAICompatBackend`，`call_vision` 会用 `OpenAICompatibleVisionLLM`
把图片发到 `base_url`（`:651-671`、`:584-605`）。

**复现（实测，无网络）**

```python
import sys; sys.path.insert(0, "src")
import model_dispatcher_r880 as md
reg = {"schema_version": 1, "models": [{
    "id": "lan_local", "kind": "local_endpoint", "baseURL": "http://api.example.com/v1",
    "apiKeyEnv": None, "model": "m", "capabilities": ["vision"], "enabled": True}]}
bs, notes = md.build_backends_from_registry(reg, env={})
print([(b.name, b.kind, b.base_url) for b in bs], notes["skipped"])
for pol in ("auto", "local_first", "local_only", "api_only"):
    print(pol, [b.name for b in md.Dispatcher(bs, policy=pol).candidates()["selected"]])
```

```
built: [('lan_local', 'LocalBackend', 'local', 'http://api.example.com/v1')] skipped: []
auto ['lan_local']
local_first ['lan_local']
local_only []
api_only []
```

**影响**：历史/手写的 `kind=local_endpoint` 条目 baseURL 若是远程 `http://`，在默认 `auto`
或 `local_first` 下会被选中并把现场图片 POST 到明文远程地址（没有真实 API Key，`LocalBackend`
的 key 是固定 `"ollama"`，但图片同样外发）。`local_only` 会按 `_is_local_url` 排除，所以不是
local_only 的回归。

**最小修法**：在 `local_endpoint` 分支同样调 `_is_insecure_remote_http(base_url)`，远程 http
skip 并写 reason；补一条与 api 分支相同的测试（本地 loopback http 仍建）。

---

## R4-LF-07 · P3 · 回归 — 四个校验器的「本机」名单不一致

**归属**：`0ad8fcf`。四个新检查分别内联了不同的 `_LOCAL_HTTP_HOSTS`：
`llm.py:70` 有 `host.docker.internal` 且额外 `endswith(".localhost")`；
`server.py:1433` 与 `model_roles.py:428` 有 `host.docker.internal`、无 `.localhost`；
dispatcher 复用 `_is_local_url`（`model_dispatcher_r880.py:1283-1303`），只有
`localhost`/IP loopback/unspecified，没有 `host.docker.internal`/`.localhost`。

**实测（同一 URL 的四个结果）**

| URL | `llm.validate_llm_settings` | `server.validate_llm_base_url`（env=1） | `md._is_local_url` | registry `kind=api` |
|---|---|---|---|---|
| `http://host.docker.internal:11434/v1` | 接受 | 接受 | False | skip（R3 前会建） |
| `http://ollama.localhost:11434/v1` | 接受 | 拒绝 | False | skip |
| `http://[::]:11434/v1` | 拒绝 | 拒绝 | True | 建 |

**触发**：Docker Desktop 里 Ollama 的常见地址 `host.docker.internal:11434` 写成 registry 的
`kind=api` 条目（或 `ollama.localhost` 写进 GUI）时，同一地址在一处放行、另一处被当
「远程 http」跳过/拒绝，模型变成不可用。`[::]` 则相反。

**最小修法**：抽一个共享 `is_local_http_host(host)`（lower、去尾点、IP `is_loopback or
is_unspecified`、`localhost`、`host.docker.internal`、`*.localhost`），llm/server/model_roles/
dispatcher 四处统一调用；补上面这张表为参数化测试。

---

## R3 修复逐项核对（探针重跑）

运行：`.venv\Scripts\python.exe -X utf8 reports/fusion/qa/reaudit3/probes/repro_r3_src_llm.py`
（及逐个调 P6..P11 的小 harness）、`repro_r3_src_fusion_probe.py`。只读，临时目录在系统 TEMP。

| R3 项 | 结果 | 证据 |
|---|---|---|
| R3-LLM-01 400 降级重试 | **修复生效** | P1 输出 `dispatcher_complete_json_calls: [True, False]`、`dispatcher_succeeded: True`、`error` 空；对照组同样 `[True, False]` |
| R3-LLM-02 validate_llm_settings 远程 http | **主入口修复；env 路径未闭合**（R4-LF-02） | P10 现抛 `ValueError 远程 http:// …`；见 R4-LF-02 |
| R3-LLM-03 model_roles 远程 http | **修复生效** | P5 `enabled: False errors: ['insecure_remote_http']`；随后 `CallBudget.from_role` 按 fail-closed 抛 `ValueError`（探针原先假设仍启用，所以在 P5 处结束；这是修复后的预期） |
| R3-LLM-04 local_first+cheap | **修复生效** | P8 `selected order: ['local', 'cloud']`；只改了 `policy=="local_first"` 分支，`auto`/`api_only`/`local_only` 的 cheap 排序未变（相关 807 测试全过） |
| R3-LLM-11 registry api 远程 http | **kind=api 修复；local_endpoint 未闭合**（R4-LF-06） | P11 `built: []`、skip 原因「远程 http:// …」 |
| R3-LLM-05/06/07/08/09/10 旧 P3 | 仍在（不重报） | P2 `wraps_before_failure: 997`；P3 `_norm_usage({total_tokens:100}) → {}`；P7 三个非对象 JSON 仍 `AttributeError`；P4 `::1/0.0.0.0/localhost.` 仍 False；P6 仍回退 `a.jpg`；P9 `"false" → True` |
| R3-FUS-01 tracking.reset 转发 | **修复生效** | 真实 supervision ByteTrack（.venv）：reset 前 track_ids `[0]`、t=4.0；reset 后 t=0.0..0.5 → `[[], [0], [0], [0], [0], [0]]`，warning 0 条。与全新引擎的 6 帧输出完全相同（首帧本来空）。`wrapper has reset attr: True`；`inner has reset: True` |
| R3-FUS-02 超限温度去重 | **修复生效；新注解缺 import**（R4-LF-05） | F2 medium 85°C×3 → 1 条 `overheating`；high 对照 → 1 条。`_temperature_trend` 仍接收全量 `sensors`（`sensor_fusion.py:657` 传 `sensors`，不是 `risk_sensors`），未发现正常趋势被误伤 |
| R3-FUS-04 畸形 URL 打码 | **主用例修复；引入误伤**（R4-LF-04） | F4 四条 `p?ss`/`p#ss`/`pa ss`/`pa/ss` 均 `admin:***@host`，`_sanitize_error` 也不含明文 |
| R3-FUS-05 add_user_model 合并 | **api 字段保住；默认值仍覆盖旧值**（R4-LF-03） | F5 输出 `kind='api'`、`api_key_env='MY_KEY'`、`base_url`、`model`、`provider` 都在，`weight=0.6`；见 R4-LF-03 |
| R3-FUS-03 / F6 旧 P3 | 仍在（不重报） | F3 无 visual 时仍无气体监测缺失提示；F6 `bench_1/2` 仍用 70 |

**已核对未发现问题**：

- `is_insecure_remote_http` 对 IPv6 `[::1]`、端口、大小写 scheme/host、带 userinfo
  （`http://u:p@api.example.com` → True；`http://api.example.com@127.0.0.1` → 目标确为 loopback）、
  尾点 host 的判断正确；`http://127.evil.example` / `localhost.evil.com` 都判远程。
  （`[::]` 的名单差异见 R4-LF-07，不是解析错误。）
- `model_roles` 的 `import ipaddress` 正常、无同名变量遮蔽；远程 http 被禁用、loopback 仍可。
- `local_first+cheap` 只影响 `policy=="local_first"`；`auto` 的 cheap 语义未变。
- `tracking.reset` 转发到真实 `ByteTrackTracker.reset()` 后时间戳/track id 正常清零，无异常。
- `sensor_fusion` 去重没有改变趋势输入（全量 `sensors`）；`lifecycle=resolved` 的旧状态机语义不变。
- `llm._post` 的 `attempt -= 1` 只在 `response_format` True→False 的一次降级上触发；不会无限循环，
  降级成功/失败路径与 `max_attempts=1` 对照都正确。

**回归测试缺口（未计数，供 lead）**：

- `tests/test_r3_fusion_p2_fixes.py` 实际只有 FUS-02/04/05 三条测试，**没有 R3-FUS-01（reset）的自动回归**；
  closure 把它算进了该文件的回归测试。
- `tests/test_r3_llm_p2_fixes.py` 只有 LLM-02/03/04 三条，**没有 LLM-01（400 降级）与 LLM-11（registry）测试**。
- 上述两项本轮靠临时探针验证，修复本身正确；建议把探针固化成测试，防止以后再漏。

## 测试 / 探针运行记录

- `pytest -q tests/test_r3_llm_p2_fixes.py tests/test_r3_fusion_p2_fixes.py tests/test_llm_retry.py
  tests/test_sensor_fusion.py tests/test_tracking.py tests/test_bbox_fusion_r816.py
  tests/test_model_roles.py` → **381 passed in 1.92s**
- `pytest -q tests/test_dispatcher_r880.py tests/test_dispatcher_r896_local_only_fix.py
  tests/test_fix_prefs01_r896.py tests/test_fix_prefs_r896.py tests/test_fusion_audit_r896.py
  tests/test_llm_r896_fixes.py tests/test_p2_audit_model_r896.py tests/test_p2_handoff_prefs13_r896.py
  tests/test_p2_llm_r896.py tests/test_p2_prefs_r896.py tests/test_p2_server4_r896.py
  tests/test_prefs_cost_r885.py tests/test_stream_ingest_r876.py tests/test_stream_ingest_r896_security.py
  tests/test_usermodel_flow_r839.py tests/test_video_tracking.py tests/test_video_tracking_r896_leak.py`
  → **426 passed in 38.88s**
- `.venv\Scripts\python.exe -m pytest -q tests`（全量）→ **4394 passed, 2 skipped, 6 warnings in 271.55s**
- 注：直接 `pytest -q` 从仓库根会收集到 vendored 的
  `reports/fusion/resident_optimizer/special_model/ul_lga_pkg/tests/test_exports.py`，
  该文件在 Python 3.12 下因 `ultralytics.utils.checks.IS_PYTHON_3_13` 缺失而 collection error，
  与本次 8 文件 diff 无关；上面按 `tests` 目录跑全量。

**本轮未改任何生产代码（src/app/ui/tests 未动），只新增本报告。**
