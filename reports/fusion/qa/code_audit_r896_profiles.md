# r896 代码审查：model_profiles_r888.py / model_gateway.py

- 日期：2026-12-21（Asia/Shanghai）
- 审查员：audit-profiles（独立代码审查员）
- 范围：`src/model_profiles_r888.py` **L1–1448 全量逐行**；`src/model_gateway.py` **L1–1139 全量逐行**，共 **2587 行**。
- 快照：profiles SHA256 `2BFF469576B28EE83D407CC87957F89675A13CDE68029158F0119C8D2D23AB0C`；gateway SHA256 `5947F4EB2789D689B0E1D7C0AE8197B27AF0BC697B9CBB3250B11D27416D9E8B`。
- 方法：`read` 按行号顺序分段通读（每条 300 行，末段不足 300）；跨文件只读核对调用方/接口；可疑处用临时目录和假 Key 做只读最小复现。
- 基线：`.venv\Scripts\python.exe -m pytest tests/test_model_profiles_r888.py tests/test_profiles_wiring_r893.py tests/test_model_gateway_r816.py -q` → **80 passed in 4.39s**。
- 复现：`D:\XHHinfo\tmp\audit_profiles_repro_r896.py`（R1–R7；UTF-8 输出日志 `audit_profiles_repro_r896.log`）；`D:\XHHinfo\tmp\audit_profiles_concurrency_r896.py`（并发丢注册）。
- 约束：未改 `app/src/ui/tests`，未联网调模型，未读/打印 `.env` 真实 key，未 commit，未删数据。只新增本报告两份文件与 `D:\XHHinfo\tmp\` 复现脚本。
- 结论摘要：**10 条新增（含 2 条 r883 仍存在）；P0=0，P1=3，P2=7**（SECURITY 4 / BUG 5 / MISSING 1）。准确率分数不在本次范围。

## 总表

| ID | 级别 | 类型 | 标题（一句） | 位置 | 信心 |
|---|---|---|---|---|---|
| R896-PF-01 | P1 | SECURITY | `_is_local_url` 用字符串前缀/后缀判本机，`127.` 开头的公网域名可绕过无 Key 限制并进入 `local_only` | `src/model_profiles_r888.py:115-120, 440-462, 1261, 1309-1312` | 确认 |
| R896-PF-02 | P1 | SECURITY | 远程 `http://` 端点被接受且无警告，API Key 与图片明文出网 | `src/model_profiles_r888.py:193-222, 445-446, 1364-1389`；`src/model_gateway.py:742-746, 433-437` | 确认 |
| R896-PF-03 | P1 | SECURITY | API Key 明文落主文件与 `.bak`；Windows 下 `chmod(0o600)` 不设 ACL，本机 Users 可读 | `src/model_profiles_r888.py:9-10, 507-528, 594-596, 664-670` | 确认（本机 ACL 实测） |
| R896-PF-04 | P2 | BUG | 仅补写默认端口 `:443` 被误判为换源站：旧 Key 被清空并停用，备份里的旧 Key 也一并抹掉 | `src/model_profiles_r888.py:166-175, 962, 982-986, 1029-1030, 1044-1046` | 确认 |
| R896-PF-05 | P2 | BUG | 首次迁移失败也创建一个空档案文件，修好旧配置后永不自动重试 | `src/model_profiles_r888.py:686-690, 699-720` | 确认 |
| R896-PF-06 | P2 | MISSING | “统筹调度 AI / orchestrator”用途只存不用，全生产代码无消费者（UI 已明示暂无消费端） | `src/model_profiles_r888.py:5-7, 59`；`ui/index.html:1404`；`src/feedback_tuning_r891.py:1773-1786` | 确认 |
| R896-PF-07 | P2 | BUG | `add_user_model(registry=[...])` 的文档承诺“就地追加”，传 list 时实际不加也不保存，调用方静默丢注册 | `src/model_gateway.py:216-225, 796-816` | 确认 |
| R896-PF-08 | P2 | SECURITY | `check_health` 只擦 `detail`，恶意 `/models` 把 Key 回显成模型 id 时进入 `endpoint_models` / `last_health` | `src/model_gateway.py:347-357, 440-452` | 确认 |
| R896-PF-09 | P2 | BUG | **r883 仍存在**：`save_registry` 固定 `.tmp` 且无锁，并发 `add_user_model` 丢注册/报 PermissionError | `src/model_gateway.py:189-199, 796-815` | 确认（并发复现） |
| R896-PF-10 | P2 | BUG | **r883 仍存在**：`_models_url` 不处理 query/fragment，带参数的 baseURL 拼出错误 URL | `src/model_gateway.py:255-275` | 确认（静态路径） |

## 详情

### R896-PF-01 · P1 · SECURITY · `_is_local_url` 前缀匹配可把公网域名当本机，绕过 Key 要求和 `local_only`

- **位置**：`src/model_profiles_r888.py:115-120`（判定），`:440, 462`（`usable`），`:1261`（`require_key` 跳过），`:1309-1312`（选 `LocalBackend`）。同样的字符串前缀判断也出现在 `src/model_dispatcher_r880.py:1015-1020`，修一处不够。
- **证据原文**：
  - `return host in _LOCAL_HOSTS or host.startswith("127.") or host.endswith(".local")`（115-120）
  - `"usable": bool(enabled and selected and (has_key or local)),`（462）
  - `if require_key and not profile.get("api_key") and not _is_local_url(profile["base_url"]): continue`（1261）
  - `elif _is_local_url(cand["base_url"]): backend = LocalBackend(name, cand["model"], **{**common, "api_key": key or "ollama", "image_format": "data_uri"})`（1309-1312）
- **触发条件**：在“多模型 / API Key 管理”里新增一个 `base_url=https://127.evil.example/v1`（或以 `.local` 结尾、但实际由 DNS/搜索域解析到非回环地址的域名）、不填 Key、勾选 risk/recognition，随后用 `local_only` 策略或默认 `auto` 调度。`urlsplit(...).hostname` 返回 `127.evil.example`，该域名是合法 DNS 名并可解析到任意外部地址。
- **复现**（R1）：`_is_local_url=True`，`public_view.usable=True`、`warnings=[]`；`to_dispatcher_candidates(..., require_key=True)` 已包含该档案；`to_dispatcher_backends()` 构造 `('LocalBackend', 'local', 'https://127.evil.example/v1')`；`Dispatcher(backends, policy="local_only").candidates()` 的 `selected` 包含它。
- **影响**：安全/隐私双重失效——远程端点被当作本机，`require_key=True` 也不拦；图片及占位 `api_key="ollama"` 被发到外部，而界面/策略提示仍宣称 `local_only` “只在本机模型上跑，照片不出本机”。该 bug 也会反噬 `audit-model` 的 MD-01 修法：MD-01 建议用 `_is_local_url(backend.base_url)` 兜底，但该 helper 本身即可被 `127.<domain>` 绕过，不能直接作为可信校验。
- **修法**：不要用 `host.startswith("127.")`/通用 `.local` 判定。用 `ipaddress.ip_address(host.strip("[]"))` 并只接受 `is_loopback`；hostname 只精确接受 `localhost`（必要时显式白名单 `host.docker.internal` 等）；如需支持“解析后回环”，解析后检查所有地址且同时防 DNS rebinding。两处 helper 合并为一个严格函数；对公网/可疑主机一律 `local=False`、`require_key` 生效、`auto` 走远端后端（`local_only` 排除）。
- **测试建议**：`https://127.evil.example/v1`、`https://localhost.evil.example/v1`、`https://foo.local/v1` 必须判非本地；`http://127.0.0.1:11434/v1`、`http://[::1]:11434/v1`、`http://localhost:11434/v1` 必须判本地；`add_profile` 无 Key + 上述恶意地址 → `usable=False`，`require_key` 排除，`local_only` 不选中；同步给 `model_dispatcher_r880._is_local_url` 补同一组表驱动测试。
- **信心**：确认（R1 最小复现；未发真实网络请求）。

### R896-PF-02 · P1 · SECURITY · 远程 `http://` 无告警可用，API Key 和图片明文出网

- **位置**：`src/model_profiles_r888.py:211-213`（仅校验 scheme ∈ http/https），`:440-446`（warnings 只提示无 Key），`:1364-1389`（原样把 base_url 交给 llm 客户端）；`src/model_gateway.py:742-746`（gateway 同样放行）、`:433-437`（Bearer 头）。
- **证据原文**：
  - `if scheme not in ("http", "https"): raise ProfileError("base_url 必须以 http:// 或 https:// 开头")`（211-213），之后 `return urlunsplit((scheme, netloc, path, "", ""))`（222）
  - `if not has_key and not local: warnings.append("未配置 API Key：该档案不可调用")`（445-446）——没有任何“非本机明文传输”警告。
  - gateway：`if parsed.scheme.lower() not in _ALLOWED_HTTP_SCHEMES or not parsed.netloc: raise ValueError(...)`（742-746）；`_get_models` 收到 `headers["Authorization"] = f"Bearer {secret}"`（433-435）。
- **触发条件**：新增/编辑档案时把公网代理地址写成 `http://api.example.com/v1` 并填 Key；`public_view` 报 `usable=True, warnings=[]`；后续“测试连接”`probe_profile`、调度、benchmark 都会用该 http URL。gateway 的 `add_user_model(kind="api"|"local_endpoint", base_url="http://…")` 与 `check_health` 同理。
- **复现**（R2）：`add_profile("plain-http","custom","http://api.example.com/v1",...,api_key="FAKE-…")` → 保存成功，`base_url=http://api.example.com/v1`，`usable=True`，`warnings=[]`。
- **影响**：任何同链路用户都能嗅探 `Authorization: Bearer` / `x-api-key` 和上传的实验照片；用户界面没有任何提示，且“测试连接成功”会被误读为安全。远程模型服务商通常强制 https，允许 http 对自定义代理/自建网关是明显易踩的配置坑。
- **修法**：非回环地址一律强制 `https`（`localhost`/回环 IP 可保留 http）；确需内网 http 时要求显式 opt-in 开关，并在 `public_view.warnings`、`/api/profiles` 响应、测试结果中显著标注“明文传输”。gateway 的 `add_user_model`/`check_health` 用同一 URL 安全策略。也可考虑在 `_models_url`/`check_health` 对 http 远程拒绝发送。
- **测试建议**：`http://api.example.com/v1` 无 opt-in → `ProfileError`/`usable=False` 且 warning；`http://127.0.0.1:11434/v1` 和 `https://api.example.com/v1` 保持可用；gateway 同样覆盖；确认 warning 不会包含 Key 本体。
- **信心**：确认（R2 复现保存；未发真实网络请求）。

### R896-PF-03 · P1 · SECURITY · API Key 明文落主文件与 `.bak`；Windows 下 `chmod(0o600)` 不设 ACL，本机 Users 可读

- **位置**：`src/model_profiles_r888.py:9-10`（文档明言含明文 api_key），`:511-528`（临时文件 + chmod + replace），`:594-596`（备份与主文件都直接写 JSON），`:664-670`（迁移不改旧 `llm_config.json`，旧明文 Key 继续留在旧文件）。
- **证据原文**：
  - `存储：configs/llm_profiles.json（含明文 api_key，已 gitignore，绝不提交/外传）`（9-10）
  - `os.chmod(tmp, mode)`（521）与 `os.chmod(target, mode)`（526），默认 `mode=0o600`（511）
  - `_atomic_write_text(backup_path, ...)`（594）与 `_atomic_write_text(target, _dump_json(normalized))`（596）
  - `**不改动原文件**`（32，迁移约定）——迁移后旧 `llm_config.json` 也仍是明文副本。
- **本机实测证据**：对存在的 `configs/llm_profiles.json` 运行 `icacls`，继承 ACL 为 `BUILTIN\Users:(I)(RX)`、`NT AUTHORITY\Authenticated Users:(I)(M)`（没有只给当前用户）；这些 ACE 是继承的（`(I)`）。Windows 上 `os.chmod(0o600)` 只影响只读位，不建立 DACL，因此代码里的 0600 不是实际保护。`.gitignore` 能防 git 泄漏，但挡不住本机其他账号、打包/备份/同步工具。
- **触发条件**：任何在本机保存过档案 Key 的 Windows 用户目录；同机其他标准用户可直接读 `configs/llm_profiles.json` 和 `.bak`。另外 `audit-server-4` 的 **S4-01**（`/api/analysis_records/<path>` 可读任意 `.json`）已把该文件列为一条 HTTP 可达读路径；本条讲存储根因，不与 S4-01 重复计数。
- **复现**（R3，假 Key）：首次 add 后 `key_in_store=True`；第二次 add 后 `.bak` 中 `key_in_backup=True`。真实 ACL 用 `icacls 'configs\llm_profiles.json'` 只读查看（未打印文件内容）。
- **影响**：明文 Key 可被本机其他用户、同机恶意脚本、任意配置文件备份/归档读出；`.bak` 让“删一个档案就把该 id 的 key 从备份抹掉”的设计仍保留其他档案的明文 Key；迁移又不删除旧 `llm_config.json`，于是同一条 Key 至少两份明文。与“Key 只存本机、不回显”的用户承诺相比，“只存本机”≠“只有你/服务进程能读”。
- **修法**：优先用 Windows DPAPI（`CryptProtectData`，当前用户作用域）或 Windows Credential Manager 保存 Key；至少不要用 `chmod 0o600` 冒充 Windows 权限，应 `icacls` 收紧到当前用户 + SYSTEM 并去掉继承；备份不写 Key（只存脱敏占位），迁移成功后按用户选择删除/清空旧 `llm_config.json` 的 key；`configs/llm_profiles.json.bak` 考虑不保存或加密。S4-01 的任意 JSON 读也需修，否则加密前仍可被 HTTP 读出。
- **测试建议**：临时目录保存 fake key 后断言磁盘文件中不存在明文（若改用 DPAPI）以及 `.bak` 不含明文；Windows 集成测试用 `icacls`/`Get-Acl` 断言 `Users`/`Everyone` 无读权限且继承已移除；迁移测试断言旧文件 Key 的处理与 UI 提示一致；完整 JSON dump 不含 key 的回归保留。
- **信心**：确认（R3 复现 + 本机 ACL 实测；未读真实 key 内容）。

### R896-PF-04 · P2 · BUG · 仅改写默认端口 `:443` 被误判为换源站，Key 被清且无法从 `.bak` 恢复

- **位置**：`src/model_profiles_r888.py:166-175`（`_origin`），`:962`（origin_changed），`:982-986`（清空 Key 并 warning），`:1029-1030`（停用），`:1044-1046`（`redact_ids` 抹备份）。
- **证据原文**：
  - `port = parts.port`（170）；`return (parts.scheme.lower(), (parts.hostname or "").lower(), port)`（173）——`https://api.example.com` 得 `None`，`https://api.example.com:443` 得 `443`，两者 `!=`。
  - `if origin_changed and not fresh_key_supplied and not clear_requested and old.get("api_key"): new["api_key"] = ""`（982-984），随后 `warnings.append("base_url 源站已变化且未提供新 Key：旧 Key 已清除并停用档案，请重新填写 Key 后启用")`（985）。
  - `save_profiles(data, target, redact_ids=[old["id"]] if key_changed else ())`（1046）。
- **触发条件**：已有档案 `https://api.example.com/v1` + Key；用户只把地址改为完全等价的 `https://api.example.com:443/v1`（或反向去掉 `:443`），`api_key` 留空/掩码（UI 的正常编辑路径），保存。
- **复现**（R4）：更新后 `has_key=False, enabled=False`，warnings 包含“base_url 源站已变化且未提供新 Key…”，主文件与 `.bak` 都不再包含旧 Key（输出 `key_in_main_after=False, key_in_bak_after=False`）。
- **影响**：同源等价 URL 的正常编辑被误判为换端点，API Key 直接被销毁（备份也删），档案停用；用户只能重新到服务商复制 Key，容易以为原 Key 失效。`http` 的 `:80` 同理；host 尾点等也会出现同类误判。
- **修法**：计算 origin 时对默认端口归一：`scheme=https and port in (None, 443)` → 443，`http and port in (None, 80)` → 80；比较前对 host 做小写、去尾点、IDNA 归一。或者直接不把“等价 URL 规范化”当换源站。增加专门测试防止再次误清 Key。
- **测试建议**：`https://h/v1` ↔ `https://h:443/v1`、`http://h/v1` ↔ `http://h:80/v1`、`https://h./v1` ↔ `https://h/v1`：Key 保留且 enabled 不变；真正换 host、换 scheme（https→http）、换非默认端口仍清 Key 并 warning；断言误判路径 `.bak` 中的 Key 不被误删。
- **信心**：确认（R4 复现）。

### R896-PF-05 · P2 · BUG · 首次迁移失败也会写空档案，修好旧配置后不再自动重试

- **位置**：`src/model_profiles_r888.py:686-690`（`store_empty` 不再迁移），`:699-703`（`_finish_empty` 无条件 `save_profiles`），`:705-720`（读不到/JSON 坏/字段不全都走 `_finish_empty`）。
- **证据原文**：
  - `if not force: return {"migrated": False, "reason": "store_empty", ...}`（686-690）
  - `def _finish_empty(reason): result["reason"] = reason; if not existed: save_profiles(data, target, backup=False); return result`（699-703）
  - `except (OSError, ValueError): logger.warning("profile_migration_skipped reason=invalid_llm_config ..."); return _finish_empty("invalid_llm_config")`（709-711）
- **触发条件**：首次打开新版（`configs/llm_profiles.json` 不存在）时，旧 `llm_config.json` 恰好暂时读不到/JSON 损坏/缺 `model`；迁移失败却生成空档案。之后用户修复旧配置，再打开应用，因为档案文件已存在且 `profiles=[]`，代码直接返回 `store_empty`，永不自动迁移；GUI 显示 0 个档案，之前填过的 Key/model 全“看不见”。
- **复现**（R5）：先写坏 JSON → `load_profiles` 后 `profiles=0, store_exists=True`；再写合法配置 → 仍然 `profiles=0`；只有显式 `force=True` 才 `migrated=True`。
- **影响**：升级迁移失败后状态“卡死”，用户以为配置丢失；需要删除档案文件或发现隐藏的 `force` 选项才能恢复。迁移逻辑本应只读不破坏旧配置，但结果却把未来的自动迁移机会写没了。
- **修法**：迁移失败（invalid/empty）时不要落空 store，只返回 reason；下次 `load_profiles` 仍会重试。若必须记录“已尝试”，应写明确的 migration 状态并在旧配置 mtime/内容变化后重试，而不是用空 `profiles.json` 当哨兵；`store_empty` 只在用户确实主动删空（或 store 由本模块创建且记录已初始化）时生效。
- **测试建议**：坏 JSON/缺字段/OSError 后 store 不得存在（或标记可重试）；随后写合法配置自动迁移成功；用户 `delete_profile` 到空后仍不自动复活；`force=True` 仍可显式重建。
- **信心**：确认（R5 复现）。

### R896-PF-06 · P2 · MISSING · “统筹调度 AI / orchestrator”只存不用；无任何生产消费者

- **位置**：`src/model_profiles_r888.py:5-7`（文档称可用于反馈→prompt 提案、路由/兜底），`:59`（TASKS 第三项）。生产消费侧：`src/dispatcher_llm_r884.py:255-285` 只调用 `profiles_for("risk")`；全 `src` 无 `profiles_for("orchestrator")` 调用（tests 除外）。`src/feedback_tuning_r891.py:1773-1786` 的 `ai_prompt_draft(llm_call=None)` 直接返回 `{"skipped": True, "reason": "未接入统筹调度AI"}`。
- **证据原文**：
  - `哪些两者都做；可多选。18:02 又补充第三类可选角色 orchestrator（统筹调度 AI）：用于反馈→prompt 提案、路由/兜底决策等，**不是必须**`（5-7）
  - UI 自己在多模型提示里写明：`「统筹调度AI」目前只保存用途，暂无消费端（反馈→prompt 提案未接）`（`ui/index.html:1404`）
  - `if llm_call is None: return {"skipped": True, "reason": NO_AI_REASON}`（`feedback_tuning_r891.py:1785-1786`）
- **触发条件**：用户在“多模型 / API Key 管理”里给档案勾 “统筹调度AI” 并填 Key、看到“统筹 1”的计数；实际 `/api/analyze` 调度（`build_candidate_backends` 只读 risk）、反馈调优提案（server 未传 `llm_call`）都不会使用该档案。
- **影响**：功能承诺（UI 的用途列表、模块文档、`summary.orchestrator` 计数）与运行行为不一致；用户为“统筹 AI”额外配 Key 完全无效，只增加 Key 暴露面。UI 已有“暂无消费端”的免责声明，所以不按核心误导定级；但它仍是“该有但没有”的明确缺口。
- **修法**：二选一：① 接线——在 server/feedback 生成 prompt 提案处用 `to_dispatcher_candidates("orchestrator")`/`build_llm_callable` 构造 `llm_call` 传给 `ai_prompt_draft`，并走已有的注入检测/输出校验；路由/兜底若做需明确审核门槛；② 若短期不做，去掉勾选框/计数或标成“尚未开放”，避免用户误配 Key。`orchestrator` 是否需要 `active_default`/多候选顺序也要在产品上定清。
- **测试建议**：勾选 orchestrator 后调用反馈提案入口，断言确实用该档案（monkeypatch fake callable/记录 profile id）；未勾选/无 Key 时仍安全 skipped；UI 若保留该角色则测试“点击保存后提示尚未消费”或已接线后的真实行为。
- **信心**：确认（代码检索 + UI 文案 + 函数返回分支；无真实网络调用）。

### R896-PF-07 · P2 · BUG · `add_user_model(registry=[...])` 不修改调用方列表，也不落盘，返回成功却静默丢注册

- **位置**：`src/model_gateway.py:216-225`（`_ensure_registry_dict` 只在 `isinstance(registry, dict)` 时写回原对象），`:797-803`（传 list 时 `target_path` 仍是 `None`），`:814-816`（只在 `target_path` 非空时保存）。
- **证据原文**：
  - `def _ensure_registry_dict(registry): ... reg = normalize_registry(registry); if isinstance(registry, dict): ... return registry; return reg`（216-225）——list 分支返回新 dict，未修改原 list。
  - `else: reg = _ensure_registry_dict(registry); if registry_path is not None: target_path = Path(registry_path)`（800-803）
  - `if save and target_path is not None: save_registry(reg, target_path)`（814-815）
- **触发条件**：调用 `add_user_model("m", kind="api", base_url="https://…", api_key_env="X", registry=my_list)`（文档/类型签名都允许 list）；函数返回新 entry，但 `len(my_list)` 不变；没有给 `registry_path` 时也根本不会保存；调用方以为注册成功，下一次路由/列举没有该模型。
- **复现**（R6）：`registry=reg_list`（空 list），返回 `entry["id"]="list_model"`，但 `len(reg_list)=0`。
- **影响**：调用方数据丢失（新模型注册未生效），CLI/批量注册脚本或未来 API 用 list 形式时静默失败；文档还写着“registry 传入时会就地追加（便于测试/批量注册）”，使调用方更可能信任。
- **修法**：要么在 list 分支显式不支持并抛 `TypeError`/改写签名只接受 dict（把文档改对）；要么真正实现——list 输入时至少返回新的规范化 registry + entry，并在没有 registry_path 时按约定写入默认路径或明确告知调用方需接返回值；不要让“返回成功 entry”而调用方对象不变。另补 `registry` 为 id→entry 映射、None 的路径测试。
- **测试建议**：`registry=list` + `save=False` 断言调用方看到或明确报错；`registry=list` + `registry_path=tmp` 断言磁盘包含；`registry=dict`（含 models）与 mapping 形式的回归；`replace=True/False` 同测。
- **信心**：确认（R6 复现）。

### R896-PF-08 · P2 · SECURITY · `check_health` 的 Key 擦除只覆盖 `detail`，`endpoint_models` 可回显 Key

- **位置**：`src/model_gateway.py:347-357`（`_finish_health` 只对 `detail` 调 `_scrub`），`:440-442`（成功时直接把 `ids[:20]` 放进 `endpoint_models`），`:452`（传 `secrets=(secret,)` 但后续只擦 detail）。`_parse_model_ids` 接受任意字符串 id（278-305）。
- **证据原文**：
  - `result["detail"] = _scrub(result.get("detail", ""), secrets)`（353）——仅 detail。
  - `if status is not None and 200 <= status < 300: result["status"] = "ok"; result["endpoint_models"] = ids[:20]`（440-442）
  - `return _finish_health(result, started, entry, secrets=(secret,))`（452）
  - 模块承诺 `任何字段都不含 key 值`（376）。
- **触发条件**：`check_health` 的 `/models` 响应把 `Authorization` 对应的 Key 或带 Key 的字符串作为 `data[].id` 返回（恶意代理、被劫持网关、调试代理回显 header、异常自定义服务）。`_get_models` 返回这些 id，`endpoint_models` 原样放入结果并写入 `entry["last_health"]`，随后可被直接调用方、日志、导出或 registry 持久化。
- **复现**（R7）：monkeypatch `_get_models` 返回 `(200, [secret,"m"], "HTTP 200")` 后，`check_health(...)` 的结果 `endpoint_models=['FAKE-AUDIT-SECRET-ECHO','m']`，`secret in json.dumps(res) == True`。
- **影响**：与“任何字段都不含 key”契约相悖的泄露路径。缓解事实：`app/server.py:1424-1432, 3532` 的 `_gateway_status_payload` 会对整个 payload 递归 `_scrub_gateway_secrets`，所以当前 HTTP `/api/gateway_status` 可能擦掉该值；但 `check_health` 的库级返回值、被写入的 `entry["last_health"]` 以及未来其他调用仍可带 Key。属于防御/契约缺口，故 P2 而非 P1。
- **修法**：在 `_finish_health` 对所有外部来源字段递归擦除（至少 `endpoint_models`、`missing_paths`、`detail`、`key_env` 等任一字符串）；`endpoint_models` 也可只保留符合模型 id 白名单的字符串；不要只在 `detail` 上调用 scrub。统一成 server 同款递归 scrub 小函数并复用。
- **测试建议**：让假 `/models` 把 secret 放在 id、name、model、detail（多字段）中，断言 `json.dumps(result, ensure_ascii=False)` 不包含 secret，且 `entry["last_health"]` 也不含；正常由服务端返回的 model id 仍保留；断言 server `/api/gateway_status` 不含 secret。
- **信心**：确认（R7 最小复现；仅假 `_get_models` 无网络）。

### R896-PF-09 · P2 · BUG · **r883 仍存在**：`save_registry` 固定 `.tmp` 且无锁；并发 `add_user_model` 丢注册、报 PermissionError

- **位置**：`src/model_gateway.py:189-199`（固定 `p.name + ".tmp"`、直接 `write_text`、`os.replace`、无锁/无 fsync），`:796-815`（每次 add 都 load→改→save，无 RLock/文件锁）。
- **证据原文**：
  - `tmp = p.with_name(p.name + ".tmp")`（196）；`tmp.write_text(...)`（197）；`os.replace(tmp, p)`（198）
  - `reg = load_registry(target_path)`（799）；`models.append(entry)`（812）；`if save and target_path is not None: save_registry(reg, target_path)`（814-815）
- **触发条件**：两个线程/进程同时对同一 registry 调 `add_user_model`（或一个 `save_registry` 与一个 add 并发）。共享 `.tmp`，Windows 上 `os.replace` 遇到另一个句柄会抛 `PermissionError [WinError 32]`；即使没有报错，read-modify-write 也会丢更新。
- **复现**（`audit_profiles_concurrency_r896.py`）：12 个线程同时 `add_user_model("m{i}", ..., registry_path=temp_registry)` → 盘上最终只有 **1** 个模型（应为 12），8 个线程抛 `PermissionError [WinError 32] ... model_registry.json.tmp`。
- **影响**：用户注册的本地模型条目部分丢失/调用报错；`model_registry.json` 可能被损坏；这是 r883 P3-10 的旧问题，旧审计判 P3，但在本次可复现丢数据，按本次 P0–P2 尺度计 P2。
- **修法**：模块级 RLock + 跨进程文件锁；临时文件用 `tempfile.mkstemp(prefix=p.name+".", suffix=".tmp", dir=p.parent)` 唯一名，`flush+fsync` 后 `os.replace`；`add_user_model` 的整段 load→append→save 在同一锁内；可选在 `save_registry` 前 verify 原 registry 未被别人改动（mtime/sha），冲突时重试。
- **测试建议**：12 线程 barrier + `add_user_model` 后断言 12 条都在且无异常；多进程 `ProcessPool` 同测；线程 A `save_registry` 与 B `add_user_model` 并发；断言不产生残留固定 `.tmp`。
- **信心**：确认（并发复现：12 线程→1 条，8 个 PermissionError）。

### R896-PF-10 · P2 · BUG · **r883 仍存在**：`_models_url` 对带 query/fragment 的 baseURL 拼错健康检查 URL

- **位置**：`src/model_gateway.py:255-275`（用 `base.rstrip("/")` 后直接字符串拼 `/models`）。
- **证据原文**：
  - `base = base.rstrip("/")`（269）；`if base.endswith("/models"): return base`（270-271）；`return base + "/models"`（275）
  - `parts.query` / `parts.fragment` 未检查、未剥离（255-275 无相关访问）。
- **触发条件**：注册的 `baseURL` 带 query，例如带 `?api-version=…` 的 Azure/代理地址、或 `...?key=…`；`check_health` 会请求 `.../v1?api-version=1/models`（query 被污染，路径也不对），正常端点被标成 `unreachable`；某些服务还可能把 query 中的 key 写到异常/日志。这是 r883 `AUDIT_CODE` §6 已点名的旧 P3 问题，代码未改。
- **影响**：这类 baseURL 的健康检查/路由排除行为错误（健康条目被当作不可用），还可能触发多余请求；目前快照配置未必有这种地址，属边角但确定。
- **修法**：用 `urlsplit` 后清空 query/fragment、只用 path 拼接，再 `urlunsplit`；或 `_models_url` 明确拒绝带 query/fragment 的 baseURL 并返回 `""`（`check_health` 已有“缺少合法 baseURL”分支）。同时处理已经以 `/models` 结尾（含 query）的情况。
- **测试建议**：`https://h/v1?api-version=1`、`https://h/v1/?token=x`、`https://h/v1#frag` 三种输入断言返回正确 URL 或明确拒绝；无 query 的 5 个旧样例继续通过；`check_health` 的 detail 仍不含 query/key。
- **信心**：确认（代码静态路径；未真实请求）。

## 已读覆盖 / 未覆盖

### 主范围（全量逐行，`read`）
- `src/model_profiles_r888.py`：1–300、301–600、601–900、901–1200、1201–1448（全）。
- `src/model_gateway.py`：1–300、301–600、601–900、901–1139（全）。
- 合计 **2587 / 2587** 行；无跳行。末段不足 300 行，前置各段均为 300 行。

### 跨文件只读核对（不计入本次行数）
- `app/server.py`：1498–1547（Host/Origin guard）、2980–3139（gateway 健康/发现）、3130–3209、3210–3359（gateway 预览/路由）、4620–4909（profiles 路由与校验、benchmark options）。
- `src/dispatcher_llm_r884.py`：150–409、420–539（profiles 候选接入、`DispatcherLLM`）。
- `src/model_dispatcher_r880.py`：340–629（后端/client）、1010–1039（`_is_local_url`）。
- `src/llm.py`：320–519、590–749、850–1009（协议、客户端、extract_json 相关调用）。
- `ui/index.html`：只 grep/核对 profiles 相关文案（1403–1404 等），未逐行读 UI（由 audit-ui-* 负责）。
- 测试：本报告只跑了三个相关测试文件（80 passed），未逐行读测试（除 grep 定位）。（未审计准确率指标。）

### 未覆盖 / 限制
- 未逐行审 `app/server.py`、`dispatcher_llm_r884.py`、`model_dispatcher_r880.py`、`llm.py`、`ui/index.html` 全文（其他审查员负责）；以上只用于调用链取证。
- 未跑真实 HTTP/模型服务调用（遵守“不联网调模型”）；R1/R2 只验证了分类/构造结果，未真的发送图片/Key。
- 未做 DNS 实际解析、DNS rebinding、代理/企业网络环境测试；`127.evil.example` 是合法域名但本机未解析/外连。
- Windows ACL 只在当前机器的现有 `configs/llm_profiles.json` 上 `icacls` 观察；其他机器/部署的继承 ACL 可能不同（区别于文件里仍明文这一点）。
- 未审 `dist/lab-safety-agent-clean/` 的旧副本、历史报告与生成产物；它们的版本可能与 src 不同。
- 未进行多进程 `add_user_model`/`save_registry` 实机复现（只做了同进程 12 线程）；未测杀进程中断写到一半的崩溃恢复。
- 未审 `llm_profiles.json` 真实内容/Key（仅文件大小/ACL/是否被 gitignore；复现只用假 Key）。

### 去重 / 旧审计对照
- **r883 仍存在**：`model_gateway.py:196-198` 固定 `.tmp`＋无锁（旧 P3-10；本轮升为 PF-09 并复现并发丢数据）；`_models_url` 对带 query 的 baseURL 拼 `/models` 的旧 §6 P3（PF-10）。旧审计其它 gateway 结论（key 只读 env、同源重定向、detail 不泄 URL/头）本轮未发现回归。
- **与其它 r896 报告重合、未重复计数**：
  - `UI4-05`（编辑已停用档案会静默重新启用，`update_profile` `tasks_given` 1019-1027 / `set_tasks` 1084）；`UI4-06`（protocol auto 死控件）；`UI4-16`（保存并测试丢 warning）。本轮读源码时看到了这些行为的根因，但不另列。
  - `S4-01`：`/api/analysis_records/<path>` 任意 JSON 读，可读 `configs/llm_profiles.json` 明文 Key（P0）；本报告 PF-03 讲存储/ACL 根因，不重复计该 P0。
  - `MD-01`：`local_only` 只信 `kind`；本报告 PF-01 是其上游 host 判定函数的另一种绕过，且指出 MD-01 建议的 `_is_local_url` 自身有洞，不能直接当修法。
  - `R896-MD-13`（audit-model 收到本报告 PF-01 广播后补充，P2 SECURITY）：`model_dispatcher_r880.py:1015-1020` 的同一 `_is_local_url` 前缀 bug。它与 PF-01 是**同一事实**，合并去重时只计一次；修法须两处 helper 一起换成 `ipaddress.is_loopback` 的严格判定。
  - `MD-07`：registry `last_health` 在构造后端时被丢弃导致健康排序失效；本报告不重复。`LLM-*` 的 `extract_json` / dispatcher 问题也不重复。
- 旧审计未覆盖的新模块 `model_profiles_r888.py` 是 r888 新增，之前 r883 不在范围；本轮为首次逐行审。

## 最值得先看的 3 条

1. **PF-01**：`_is_local_url` 仅靠 `host.startswith("127.")` / `.endswith(".local")`，实测 `https://127.evil.example/v1` 被当本机→无 Key 也可用→`LocalBackend(kind="local")`→`local_only` 选中。先修两个 helper（profiles + dispatcher），别用字符串前缀当本机证明。
2. **PF-02**：远程 `http://` 端点无告警接受，Bearer/x-api-key 和图片会明文出网；UI 只提示“未配置 Key”，不提示传输不加密。
3. **PF-03**：Key 明文在 `configs/llm_profiles.json` 与 `.bak`；Windows 上 `chmod(600)` 不设 ACL，实测继承 `BUILTIN\Users:(RX)`，且 S4-01 已提供 HTTP 读取路径。优先 DPAPI/Credential Manager + 真正收紧 ACL + 备份不落明文；随后修 PF-04 误清 Key 的边界。
