# FIX_PROFILES_r896 — PF-01 / PF-02 修复报告

- 日期：2026-12-21（Asia/Shanghai）
- 执行：audit-profiles
- 接活范围：`src/model_profiles_r888.py`、`src/model_gateway.py` + `tests`；**PF-03（明文 Key 落盘/ACL）按 lead 指示不改**；**未动 `src/model_dispatcher_r880.py`**（audit-model 同步修 MD-01/MD-13）。
- 结论：PF-01、PF-02 已修；新增回归 22 个全过；相关回归 7 个文件 **134 passed in 9.63s**。
- 约束：先写失败测试→最小修复→回归。不改 app/ui 其它源码，不 commit，不联网调模型，不删数据，不打印真实 Key（测试只用假 Key）。

## 改了什么

### PF-01 — `_is_local_url` 只信真正的回环地址

文件：`src/model_profiles_r888.py`

- 新增 `import ipaddress`（L38）。
- `_is_local_url`（L116–129）：先对 hostname 做 `.lower().rstrip(".")`；`_LOCAL_HOSTS` 精确命中（`localhost`/`127.0.0.1`/`::1`/`0.0.0.0`/`host.docker.internal`）之外，只接受 `ipaddress.ip_address(host).is_loopback`。**删除** `host.startswith("127.")` 与 `host.endswith(".local")`。
- 结果：`https://127.evil.example/v1`、`https://127.0.0.1.evil.example/v1`、`https://foo.local/v1` 都判非本机；`http://localhost.:11434/v1`、`http://127.0.0.2:11434/v1`、`http://[::1]:11434/v1` 判本机。

`src/model_gateway.py` 也新增严格 `_is_local_url`（L256–269）用于 URL 安全判定；它**不是** `model_dispatcher_r880.py` 那个由 audit-model 修的 helper。

### PF-02 — 远程 `http://` 默认拒绝；历史档案可读但不可用、有告警

文件：`src/model_profiles_r888.py`

- `validate_base_url(base_url, *, allow_insecure_remote=False)`（L211–247）：默认对 `http://` 的非本机地址抛 `ProfileError`（错误文案不含 base_url 原值）。
- 读路径：`_coerce_profile` 调用 `validate_base_url(..., allow_insecure_remote=True)`；`_migrate_profile_from_config` 同样允许旧配置带 http 远程地址迁入，避免因为一条旧 http 让整个 store 读不了/迁移失败（不新增空 store 卡死）。
- `public_view`（L465–491）：新增 `insecure_remote` 判断；`warnings` 增加“远程地址使用 http://，API Key 与图片将明文传输；请改用 https://”，并把该档案 `usable` 置 False。
- `to_dispatcher_candidates`：非本机 http 档案直接跳过（乱序的 dispatcher 候选不会再走 `to_dispatcher_backends`；`require_key=False` 也不会构造成 Local/OpenAI 后端）。
- `build_llm_callable`：对远程 http 档案先抛 `ProfileError`（“请改用 https://”）；`probe_profile` 捕获后返回 `ok:false`，不会发出请求。
- 新增/更新入口（`add_profile` / `update_profile`）仍走默认严格 `validate_base_url`，远程 http 一律拒绝且不写入 store。

文件：`src/model_gateway.py`

- `_is_insecure_remote_url` + `_is_local_url`（L256–277）。
- `add_user_model(kind="api"|"local_endpoint")`（L772–781）：远程 http 抛 `ValueError`；localhost/回环 http 仍允许。
- `check_health`（L441–448）：在任何 env/Key 读取、`_get_models` 调用之前，对远程 http 直接返回 `status="unreachable"` 与“请改用 https://”，**不发请求、不带 Authorization**。
- `_get_models`（L341–342）也加同一道兜底检查（库级直接调用也不会向远程明发 http 请求）。

### 未改 / 明确的边界

- PF-03（Key 明文落盘、`.bak`、Windows ACL）**完全未动**（lead 指示：用户已接受该既有设计）。
- PF-04（默认端口 `:443` 误清 Key）、PF-05、PF-06、PF-07、PF-08、PF-09、PF-10 不在本次派活范围，未修。
- 未改 `src/model_dispatcher_r880.py`；其 `_is_local_url`/`local_only` 由 audit-model 的 fix-model-r896 处理。

## 测试

新增：`tests/test_profiles_security_r896.py`（198 行，22 个用例，全部 temp dir / 假 Key / 无网络）。

覆盖：

- PF-01：5 个伪造 hostname 判非本机；5 个真实 loopback/localhost. 判本机；伪造 host 档案 `usable=False`、`require_key` 排除、`to_dispatcher_backends` 不会造 `LocalBackend`。
- PF-02（profiles）：远程 http `add_profile` 拒绝（3 个地址参数化）；`validate_base_url` 远程 http 拒绝 / 回环 http 通过；`update_profile` 远程 http 拒绝且原 Key/base_url 不变；历史 http 档案可读但 warning+`usable=False`；`to_dispatcher_candidates/backends` 排除；`build_llm_callable` 抛错且不构造客户端；`probe_profile` 返回 ok=False。
- PF-02（gateway）：gateway `_is_local_url` 防伪造；`add_user_model`（api/local_endpoint）拒绝远程 http 且 registry 不变；localhost http 仍允许；`check_health` 对远程 http 零 `_get_models` 调用、status=unreachable、不入 error/结果 Key。

执行结果：

1. **修前**新回归：`16 failed, 6 passed in 0.28s`（失败覆盖 PF-01 伪造 host、PF-02 拒绝、legacy 不可用、gateway 拒绝/不发请求）。
2. **修后**新回归：`22 passed in 0.16s`（`.venv\Scripts\python.exe -m pytest tests\test_profiles_security_r896.py -q`）。
3. **相关回归**：`tests/test_model_profiles_r888.py tests\test_profiles_security_r896.py tests\test_profiles_wiring_r893.py tests\test_model_gateway_r816.py tests\test_gateway_wiring_r825.py tests\test_usermodel_flow_r839.py tests\test_ui_wave2_r892.py` → **134 passed in 9.63s**。原始输出：`reports/fusion/qa/fix_profiles_r896_pytest.txt`（含 pytest 运行中的 ffmpeg 无关警告）。

## 改动文件 / 快照

| 文件 | 变化 | 修后行数 |
|---|---|---:|
| `src/model_profiles_r888.py` | import ipaddress；严格 `_is_local_url`；`_is_insecure_remote_url`；`validate_base_url` 默认拒远程 http + 读路径显式放行历史；`public_view` 告警/unusable；dispatcher 候选跳过；`build_llm_callable` 拒绝 | 1483 |
| `src/model_gateway.py` | import ipaddress；`_is_local_url`/`_is_insecure_remote_url`；`add_user_model` 拒远程 http；`check_health` 拒绝且不发请求；`_get_models` 兜底 | 1174 |
| `tests/test_profiles_security_r896.py` | 新增 22 个回归 | 198 |

修后 SHA256 前缀：
- `src/model_profiles_r888.py` `EC9323D193B24B14…`
- `src/model_gateway.py` `65527EAF71CC219B…`
- `tests/test_profiles_security_r896.py` `0FC11405C7B99613…`

## 已知残留 / 交接注意

1. **历史远程 http 档案**升级后会保留在 store 中（可读、可见 warning），但 `usable=False`，调度/测试都会跳过；用户改成 https 后可用。注意现有 `update_profile` 的 origin 比较仍把 http→https 当换源站（PF-04 同源 scheme 变更），会清掉旧 Key，需要用户重新填写——本次未改 PF-04。
2. **既有 registry 远程 http 条目**：`model_gateway.add_user_model` 以后拒绝新增、`check_health` 拒绝探测；但 `.venv` 既有 `configs/model_registry.json` 若已经手工写入远程 http，`model_dispatcher_r880.build_backends_from_registry`（不在本文件范围）在 `auto`/`api_only` 下的 URL 安全仍由 audit-model 的 dispatcher 修法统一兜底；建议后续把同一 URL 策略抽成共享 helper，避免三处规则分叉。
3. 本次只修到 PF-01/PF-02；PF-03 按用户接受保留，PF-04/05/06/07/08/09/10 仍未修，详见 `code_audit_r896_profiles.md`。
