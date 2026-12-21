# FIX_MODEL_r896：MD-01 / MD-13 修复记录

- 日期：2026-12-21（Asia/Shanghai）
- 修复员：audit-model（独立代码审查员）
- 任务：修 **R896-MD-01**（`local_only` 只信 `kind == "local"`、不校验 `base_url` host）及同文件 **R896-MD-13**（`_is_local_url` 用 `host.startswith("127.")` 把 `127.evil.example` 判成本机；与 audit-profiles PF-01 同一事实，本文件内副本一并修）。
- 范围：仅 `src/model_dispatcher_r880.py`、`tests/test_dispatcher_r880.py`（测试 helper 小改）、新建 `tests/test_dispatcher_r896_local_only_fix.py`。
- 未动：`src/model_profiles_r888.py`、`src/model_gateway.py`（audit-profiles 在修同名 helper）、`src/dispatcher_llm_r884.py`；MR-01 角色治理接线本轮未做；未 commit / 未重启 / 未删数据 / 未联网调模型 / 未打印 key。

## 改法

### 1) `Dispatcher.candidates()`：local_only 必须同时满足 kind=local 且 base_url 真本机

`src/model_dispatcher_r880.py:812-818`（行号 +4 后）：

```python
if self.policy == "local_only" and backend.kind != "local":
    reasons.append("policy=local_only 排除云端后端（照片不外发）")
if (self.policy == "local_only" and backend.kind == "local"
        and not _is_local_url(backend.base_url)):
    reasons.append(
        "policy=local_only 排除 base_url 不是本机回环地址的本地后端（照片不外发）"
    )
```

- 被排除的后端进入 `plan["excluded"]`（带原因），不占 `budget`，`dispatch_vision` 不会调用它的 `call_vision`。
- 没有 `base_url` 元数据的本地标签（例如只给 `_ScriptedBackend(kind="local")`、或自定义后端无 base_url）也 fail-closed 排除：label 不能证明本机。
- `auto` / `local_first` / `api_only` 的既有排序逻辑未改（本轮只收口 `local_only` 的“照片不出本机”承诺）。

### 2) `_is_local_url()`：用 `ipaddress` 严格判断 loopback，不再用字符串前缀

`src/model_dispatcher_r880.py:1024-1044`：

```python
host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").strip().lower().rstrip(".")
if host == "localhost":
    return True
try:
    addr = ipaddress.ip_address(host)
except ValueError:
    return False
mapped = getattr(addr, "ipv4_mapped", None)
if mapped is not None:
    addr = mapped
return bool(addr.is_loopback or addr.is_unspecified)
```

- True：`127.0.0.1`、`localhost`、`localhost.`、`::1`、`::ffff:127.0.0.1`、`0.0.0.0`（unspecified，保持旧 `_LOCAL_HOSTS` 的兼容）。
- False：`127.evil.example`、`127.0.0.1.evil.example`、`127.0.0.1@evil.example`、`localhost.evil.com`、`192.168.1.10`、`10.0.0.5`、带 `?next=http://127.0.0.1` 的 URL、`not-a-url`、空/None。
- 修后 `backend_from_llm_settings(base_url="https://127.evil.example/v1")` 回退为 `OpenAICompatBackend(kind="api")`，不再误造成 `LocalBackend(kind="local")`；`local_only` 下该候选被排除。
- 新增 `import ipaddress`（标准库，无新依赖）。

### 3) `LocalBackend.__init__`：显式 base_url=None/"" 归一为默认 loopback

`src/model_dispatcher_r880.py:600-604`：

```python
kwargs.setdefault("base_url", self.DEFAULT_BASE_URL)
if not str(kwargs.get("base_url") or "").strip():
    # 显式传 None/"" 时不能落进 OpenAI 客户端的 settings 回退（那可能是云端地址）
    kwargs["base_url"] = self.DEFAULT_BASE_URL
```

- 原来 `LocalBackend(..., base_url=None)` 会在构造 OpenAI 兼容客户端时传 `base_url=None`，`llm.py` 客户端回退到 `settings["base_url"]`（可能是云端）——kind=local 却发远端。归一到 `http://127.0.0.1:11434/v1` 后本地语义一致，`local_only` 可正常选中它，同时也不会再把图片发到 settings 的地址。
- 这是 MD-01 的配套：否掉“无 base_url 标签”候选的同时，让真正默认本机的 LocalBackend 仍可用。

### 4) 测试 helper（既有测试适配）

`tests/test_dispatcher_r880.py:42-46` 的 `ok_backend` 在 `kind=="local"` 时 `setdefault("base_url", "http://127.0.0.1:11434/v1")`。旧测试用 `_ScriptedBackend(kind="local")` 且没有 base_url 代表本机模型；新规则下 label 不再足够，因此给 mock 补上真正 loopback 地址（不改断言语义）。其余测试未改。

## 先失败、后通过（TDD 记录）

1. **先写回归**：新增 `tests/test_dispatcher_r896_local_only_fix.py`（25 个用例），未改源码前执行：
   - `pytest tests\test_dispatcher_r896_local_only_fix.py -q --no-header -p no:cacheprovider`
   - 结果：**15 failed, 12 passed in 0.38s**（失败覆盖：远端 LocalBackend 仍被选中且被调用、空 base_url 标签仍被选中、`_is_local_url` 仍接受 `127.evil.example`/`127.0.0.1.evil.example`、settings 的伪装 host 仍造 LocalBackend、registry 远端 local_endpoint 仍入 local_only、LocalBackend(base_url=None) 仍为 None 等）。
   - 修复前该失败输出只在终端观察，未单独落盘（要求落盘的 `fix_model_r896_pytest.txt` 是最终通过原文）。
2. 修源码后再跑新测试：**25 passed**。
3. 跑既有 `tests/test_dispatcher_r880.py`：首次 **1 failed, 47 passed** —— 仅 `test_policy_local_only_excludes_api`，原因是旧 `ok_backend(kind="local")` 没给 base_url，被新规则 fail-closed 排除。给 helper 补默认 loopback base_url 后通过（没有放松生产校验）。
4. **最终回归**（原始输出已落盘 `reports\fusion\qa\fix_model_r896_pytest.txt`）：

```text
.\.venv\Scripts\python.exe -m pytest tests\test_dispatcher_r880.py tests\test_dispatcher_r896_local_only_fix.py tests\test_wiring_mainpath_r884.py tests\test_job_runtime_r882.py -q --no-header -p no:cacheprovider --color=no
```

- **150 passed in 19.10s**（退出码 0）
- 覆盖：既有 dispatcher 48、新 MD-01/13 回归 25、wiring_mainpath_r884、job_runtime_r882 相关回归。

## 新回归覆盖（`tests/test_dispatcher_r896_local_only_fix.py`）

- `test_local_only_excludes_kind_local_without_loopback_base_url`（5 个参数：公网 https、LAN 192.168、`127.evil.example`、`localhost.evil.com`、`127.0.0.1@evil.example`）：被排除且 `excluded` 原因含 base_url；`budget == 0`。
- `test_local_only_remote_local_dispatch_never_calls_backend`：`dispatch_vision` 返回 `ok=False, fallback=human_review, attempts=[], model_used=None`，后端 `call_vision` 未被调用（未发图）。
- `test_is_local_url_accepts_real_loopback_forms`（5 个）：127.0.0.1、localhost、localhost.、[::1]、0.0.0.0。
- `test_is_local_url_rejects_spoofed_or_remote_hosts`（9 个）：127.evil.example、127.0.0.1.evil.example、userinfo `127.0.0.1@evil.example`、192.168、10.x、query 里嵌 127 URL、not-a-url、""、None。
- `test_backend_from_llm_settings_spoofed_127_host_is_api_and_excluded_by_local_only`：伪装域名回退 OpenAICompatBackend，且 local_only 不选。
- `test_backend_from_llm_settings_loopback_still_local`：正常 loopback settings 仍为 LocalBackend 且被 local_only 选中。
- `test_registry_local_endpoint_with_remote_base_url_is_excluded_by_local_only`：registry `kind=local_endpoint` + 远端 `baseURL` → 后端 kind=local，但 local_only 排除。
- `test_local_only_excludes_local_backend_without_base_url_metadata`：`_ScriptedBackend(kind="local")` 无 base_url → fail-closed 排除。
- `test_local_backend_with_none_base_url_normalizes_to_default_loopback`：LocalBackend(base_url=None) → 默认 127.0.0.1，且 local_only 可用。

## 影响/兼容性说明

- 以前 `local_only` 会选中的“kind=local 但 base_url 是 LAN/远端/无信息”的端点，现在会被排除并在 `excluded[].reasons` 给出原因（可见、可排查）。这是修漏洞的必要行为变化。
- `auto` / `local_first` / `api_only` 未改；若用户在 auto/local_first 下把 `local_endpoint` 指向 LAN，行为保持原样（本轮只按任务收口 local_only 的隐私承诺）。
- 修了本文件里的 `_is_local_url`；`src/model_profiles_r888.py` 的同名 helper 留给 audit-profiles 的 PF-01 修复（不越界改）。
- 未修（范围外，见 `code_audit_r896_model.md`）：MD-02～MD-12、MD-06/07 健康回写等、MR-01～MR-05。

## 产物

- `reports\fusion\qa\FIX_MODEL_r896.md`（本文件）
- `reports\fusion\qa\fix_model_r896_pytest.txt`（最终 150 passed 原始终端输出）
- 新回归：`tests\test_dispatcher_r896_local_only_fix.py`
- 修改：`src\model_dispatcher_r880.py`、`tests\test_dispatcher_r880.py`
- 临时复现（此前审查阶段）：`D:\XHHinfo\tmp\audit_model_repro.py`、`audit_model_repro2.py`
