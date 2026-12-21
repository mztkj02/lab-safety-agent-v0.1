# MULTIMODEL_r888 — 多 API Key / 多模型档案 + 按任务勾选用途（QA 报告）

**状态**：模块 + 测试 + 文档 + 报告完成；未 commit；**未改** `app/server.py`、`ui/index.html`、`src/llm.py`、`src/model_dispatcher_r880.py`。
**需求**：用户 17:55「可以接多个 API key（不止一个），能删除；多个模型时给用户选开关：哪些模型做图像识别(bbox)、哪些做风险分析(risk)、哪些两者都做（可多选）」；18:02 补充「GUI 的『统筹调度』要跟『识别』『风险分析』分开……tasks 扩成三类 `recognition / risk / orchestrator`（orchestrator=统筹调度 AI，可选；不配也能跑，主调度仍是本地确定性代码）；模型设置页分三块」。
**一句话**：一个档案 = 一个 API Key + 端点/模型 + 三类用途开关；支持多档案增删改查、按用途多选过滤、首次从旧 `llm_config.json` 迁移、公开视图/候选/日志/备份全链路不泄露 Key。

## 1. 交付文件

| 文件 | 说明 |
| --- | --- |
| `src/model_profiles_r888.py`（1448 行, 60.5 KB） | 存储/校验/公开视图/迁移/任务过滤/dispatcher 候选/llm 构造/探活 |
| `tests/test_model_profiles_r888.py`（999 行, 51.7 KB） | 29 个测试函数（参数化后 35 例），306 条 assert + 24 处 `pytest.raises` |
| `docs/MULTIMODEL_r888.md`（237 行） | 用户向说明：加多个 Key、勾任务、删除、安全提醒、API 速查、接线要点 |
| `reports/fusion/qa/MULTIMODEL_r888.md` | 本报告（设计、验收证据、安全自查、**UI 接线清单**、边界） |
| `.gitignore`（追加 r888 段 6 行：空行+3 注释+2 规则；另保留他人已有改动） | `configs/llm_profiles.json`、`configs/llm_profiles.json.*`（含 `.bak` / 临时文件） |

运行时生成（**已 gitignore，不入库**）：`configs/llm_profiles.json`（本次首次 load 已生成，内容为从当前无 Key 的 `llm_config.json` 迁移出的 `default` 档案，`api_key=""`；559 B）。`configs/llm_config.json`、`.env` 未改。

## 2. 需求 → 实现对照

| 需求 | 实现 | 证据 |
| --- | --- | --- |
| 多个 API Key（不止一个） | `profiles[]` 每项独立 `api_key`；`add_profile` 自动生成 `p_<12hex>`，可 `list_profiles/public_state` | `test_add_profile_structure...`、`test_persistence...`、smoke（3 个 key 共存） |
| 能删除 | `delete_profile(id)`：主文件删档案+Key，`.bak` 中该 id 的 Key 清空，`active_default` 顺延；删到空允许；删空后不自动复活 | `test_delete_removes_key_from_main_and_backup_and_handles_empty`、`test_update_origin...` |
| 识别 / 风险 / 两者（多选） | `tasks={recognition,risk,orchestrator}`；`set_tasks`；`profiles_for(task)` 返回 enabled 且勾了该任务的档案，顺序=保存顺序 | `test_profiles_for_filters_all_three_tasks_and_keeps_order`、`test_set_tasks_and_set_enabled` |
| 18:02 统筹调度 AI 单列、可选、可多选 | `orchestrator` 为第三类任务；`add_profile` 默认 `false`，迁移默认 `false`；`profiles_for("orchestrator")`；`summary()["orchestrator"]`；`to_dispatcher_candidates("orchestrator")` 可用 | `test_summary_counts_all_roles`、`test_tasks_strings...`、`test_to_dispatcher...` |
| 存储 `configs/llm_profiles.json`，结构按要求 + schema | schema `llm_profiles_v1`；profile 含 `id/name/provider/base_url/model/api_key/protocol/tasks/enabled/created_at/updated_at`；顶层 `active_default` | `test_add_profile_structure...`；真实文件 §5 |
| 首次 load 迁移 `llm_config.json` → id=`default`，不破坏原文件 | `load_profiles()` 在文件不存在时调用 `migrate_from_llm_config()`；原文件只读（字节比对）；已有档案/删空后不覆盖/不复活 | `test_migrate_from_llm_config_first_load_keeps_original`、`test_migrate_no_config...`、`test_delete...` |
| 公开视图绝不回显 Key | `public_view` 白名单字段 + `api_key_masked:"***"`/`has_key`；`public_state/list_profiles/profiles_for/get_profile` 全部走它 | `test_add_profile_structure...`、`test_public_view_whitelists...`、`test_public_outputs_never_leak...` |
| Key 写进文件 | `load_profiles()`/`get_profile(include_key=True)` 内部可读；`add`/`update` 落盘；当前真实 `default` 无 Key（旧配置为空） | `test_add_profile_structure...`；`test_persistence...` |
| `to_dispatcher_candidates(task)` 含 key 但不 repr 泄露 | `ProfileCandidate(dict)`：`c["api_key"]/c.get()/c.api_key` 可取；底层 dict / `repr` / `str` / `json.dumps` 均无 Key；`to_settings()` 显式取完整 settings | `test_dispatcher_candidates_include_key_but_repr_and_json_do_not` |
| `build_llm_callable(profile)` | 按 `protocol` 用 `llm.py` 的 `OpenAICompatibleVisionLLM` / `AnthropicVisionLLM`；显式 openai 时绕过 `__new__` 自动切换；public view 可按 id 重读 Key；本机无 Key 用占位 | `test_build_llm_callable_*`（fake + 真实类无网络构造） |
| 43+ 断言 | **306 条 assert**（AST 统计）+ 24 处 `pytest.raises`；35 例全过 | §4 命令输出 |
| 安全提醒 docs | docs §2.2、§10：明文 Key、勿提交/外传、轮换/吊销、不提供任何 Key | `docs/MULTIMODEL_r888.md` |
| UI 接线清单 | 本报告 §7（含三块 UI + 全部端点 + 请求/响应/错误码） | §7 |

## 3. 设计要点

### 3.1 三类用途与启停语义

- `TASKS = ("recognition", "risk", "orchestrator")`；`_DEFAULT_TASKS = {recognition: True, risk: True, orchestrator: False}`（新增档案默认做识别+风险，**不擅自开启**统筹调度；迁移同样）。
- `tasks` 规范化支持：dict（缺键=False）、任务名列表、`"recognition,risk"`/`"recognition+orchestrator"`、`"both"`（识别+风险）、`"all"`/`"*"`（三项全开）、`"none"`/空（全关）。未知任务名报 `ProfileError`。
- `add_profile(tasks=None)` 默认识别+风险；`tasks` 全 false → `enabled=False` + warning；仅 `orchestrator=true` → `enabled=True` 且只出现在 `profiles_for("orchestrator")`。
- `set_tasks(id, recognition, risk, orchestrator=None)`：`orchestrator=None` 保留原值（兼容旧两参调用）；任一 true → 自动 `enabled=True`；三项全 false → 允许保存、强制 `enabled=False`、返回 `warnings`。`set_enabled(True)` 在全 false 时不生效（保持 disabled + warning）。
- `summary()`：`total, enabled, disabled, recognition, risk, orchestrator, both, all_three, neither, with_key, active_default`；任务计数只算 `enabled` 且勾了该任务的档案；`both`=识别+风险（不要求 orchestrator）；`all_three`=三项全勾。
- `enabled` 是“用户开关”，**不等于有 Key**；`public_view.usable = enabled & 有任务 & (has_key | 本机端点)`，无 Key 的远程档案会出现在 `profiles_for`（按需求“enabled 且 tasks[task]”）但 `usable=False`；dispatcher 取候选时用 `require_key=True` 排除（本机 Ollama 例外）。

### 3.2 存储 / 原子写 / 备份

- 写路径：`threading.RLock`（按解析后的绝对路径）内 `load → 修改 → _validate_store → save`；`save_profiles`：临时文件 `llm_profiles.json.<rand>.tmp` → `flush + os.fsync` → `os.replace` → POSIX `chmod 0600`；校验失败不落盘、不破坏旧文件。
- 备份：每次写前把上一版写到 `llm_profiles.json.bak`（仅一份，`0600`；`*.bak*` 已 gitignore）。
- **备份脱敏**：`save_profiles(..., redact_ids=[...])` 会把这些 id 在备份中的 `api_key` 清空。触发场景：`delete_profile`、`update_profile` 中 Key 轮换/清空/因换源站被清。测试扫描整个配置目录（主文件 + `.bak` + 残留 tmp）：删除/轮换/换源站后旧 Key 出现次数为 0。
- 删除清空后再次 load 不会从 `llm_config.json` 复活（store 已存在即空也尊重）；仅显式 `migrate_from_llm_config(force=True)` 且档案为空时重建 `default`。
- 旧配置损坏/缺失/空/未知 provider：不崩、不改原文件；`reason` 为 `invalid_llm_config` / `no_llm_config` / `empty_llm_config` / `store_exists` / `store_empty` / `ok`。未知 provider 归 `custom`；**不读 `.env` / 环境变量 Key**。

### 3.3 Key 脱敏边界

| 出口 | 是否含 Key | 说明 |
| --- | --- | --- |
| `public_view / public_state / list_profiles / profiles_for / get_profile()` | ❌ | 白名单字段；`api_key_masked` 为 `***` 或空；`has_key` bool |
| `add_profile / update_profile / set_tasks / set_enabled / set_active_default / delete_profile` 返回值 | ❌ | 全部 public view |
| `ProfileCandidate` 的 `repr/str/json.dumps/底层 dict` | ❌ | `to_settings()` 才显式带 Key；`redacted()`/`to_settings(include_key=False)` → `***` |
| `to_dispatcher_candidates` 列表整体 `repr/json` | ❌ | 同上；测试含 `json.dumps(cands)` |
| `to_dispatcher_backends` 返回对象 `repr` | ❌ | 后端只存 `.api_key` 属性，默认 `repr` 不输出；`resolve_api_key()` 才取 |
| 日志 `logger.info/warning` | ❌ | 只记 id/provider/protocol/tasks/enabled/has_key/字段名；`caplog` 测试含 key 轮换/换源站/删除 |
| 异常消息 | ❌ | 校验错误不回显原值；`probe_profile` 错误文本替换精确 Key + `Bearer …` / `x-api-key:` 片段为 `***` |
| `load_profiles()` / `get_profile(include_key=True)` | ✅ | **内部用途**，docstring 明示；不要直接返回前端/打印 |
| `probe_profile()` 返回 | ❌ | `ok/profile_id/model/protocol/latency_ms/error`；error 已脱敏 |
| `configs/llm_profiles.json` / `.bak` | ✅ 按需求明文 | 已 gitignore；删除/轮换后旧 Key 不留在主文件/备份 |

**换端点守卫**：`update_profile(base_url=...)` 若 `scheme://host:port` 变了且本次没传新 Key（或传的是 `***`/`********`/空）→ 清空旧 Key、强制 `enabled=False`、返回 warning；同源只改路径保留 Key。显式传新 Key 才绑定新端点（可同时 `enabled=True`）。`api_key` 传 `***`/`********`/空/省略 = 不改；`clear_key=True` 才清空并停用。`base_url` 校验：仅 http/https、必须有主机、禁空白/控制字符/反斜杠/内嵌 userinfo/query/fragment/坏端口；末尾 `/` 去掉。

### 3.4 迁移

- 首次 `load_profiles()` 且 store 不存在 → `migrate_from_llm_config()`：读同目录 `llm_config.json`（也可显式 `config_path`），生成 `id="default"`、`name="默认模型（迁移自模型设置）"`、`provider`、`base_url`（规范去尾 `/`）、`model`、`api_key`、`protocol`（显式 protocol 或推断）、`tasks={recognition:true, risk:true, orchestrator:false}`、`enabled=true`、`active_default="default"`。原始 Key 只来自 `llm_config.json` 的 `api_key` 字段。
- 原文件只读：测试比较迁移前后字节完全一致；旧配置后来改 Key 不会覆盖已有 store。
- store 已有任意档案 → `store_exists`（即使 `force=True` 也不覆盖）；store 为空 → 自动调用返回 `store_empty`；`force=True` 且为空才重建 `default`。
- 无旧配置 → 首次 load 生成空档案（落盘，标记已初始化）。

### 3.5 与既有调度器的衔接（未改既有文件）

- `to_dispatcher_candidates(task, require_key=False)`：返回 `ProfileCandidate` 列表，字段 `id/profile_id/name/provider/base_url/model/protocol/image_format("data_uri")/tasks/enabled/source("llm_profile")/has_key` + 隐藏 `api_key`；顺序=保存顺序；`require_key=True` 跳过无 Key 非本机档案，本机 Ollama 保留。
- `to_dispatcher_backends(task, timeout=120, max_tokens=1024, require_key=True)`：按档案**显式 protocol** 构造 r880 的 `AnthropicBackend` / `LocalBackend` / `OpenAICompatBackend`（不发请求、不建连接；`name="profile_<id>"`）。**不用** r880 的 `backend_from_llm_settings` 猜协议——自定义代理显式 `protocol=anthropic` 而域名不像 Anthropic 时也能选对类（测试覆盖）。
- `build_llm_callable(profile_or_id)`：按 protocol 返回 `llm.py` 客户端；显式 `protocol="openai"` 即使 provider/base_url 像 Anthropic 也绕过 `OpenAICompatibleVisionLLM.__new__` 的自动切换；public view 入参按 id 重读 Key；远程无 Key 抛 `ProfileError`（消息不含 Key），本机无 Key 用 `"local"` 占位；真实类构造测试（不发网络）验证 `OpenAICompatibleVisionLLM`/`AnthropicVisionLLM` 与 `messages_url`。
- `probe_profile(id, timeout=20)`：`POST /api/profiles/<id>/test` 可直接用；最小 `complete_json` 探活，返回 `ok/latency_ms/model/protocol`，异常擦除 Key 后 `ok=False`，不抛。
- **本模块不自动接管现有 `get_llm()` / `DispatcherLLM`**；没改 `src/llm.py`/`src/model_dispatcher_r880.py`。是否把档案候选合并进 r884 调度器由接线方决定（见 §7.5）。

## 4. 验收证据

运行环境：Windows，`.venv\Scripts\python.exe`（Python 3.12.14），pytest 9.2.0；无网络调用。

```text
> .venv\Scripts\python.exe -m pytest tests\test_model_profiles_r888.py -q
...................................                                      [100%]
35 passed in 4.21s

> .venv\Scripts\python.exe -m pytest tests\test_model_profiles_r888.py tests\test_dispatcher_r880.py -q
........................................................................ [ 86%]
...........                                                              [100%]
83 passed in 9.10s

> .venv\Scripts\python.exe -m pytest tests\test_repo_sanity.py tests\test_model_profiles_r888.py -q
............................................                             [100%]
44 passed in 5.50s

`py_compile` OK（`src/model_profiles_r888.py`、`tests/test_model_profiles_r888.py`）。
```

- **断言数**：测试文件 29 个 `test_` 函数（7 个 `parametrize` 组展开=35 例）；AST 统计 `assert` 语句 **306** 条、`pytest.raises` **24** 处（满足 43+）。
- 覆盖：add/list/mask（public view 无 Key 原值串）/delete/update/tasks 三类过滤/迁移/删到空/持久化重载/备份脱敏/换源站守卫/日志不泄露/候选 repr/JSON/后端类选择/llm 构造/探活脱敏/真实类无网络构造/`.gitignore`。
- **真实首次 load**（未带任何 Key）：`configs/llm_profiles.json` 已生成，`summary = {"total":1,"enabled":1,"disabled":0,"recognition":1,"risk":1,"orchestrator":0,"both":1,"all_three":0,"neither":0,"with_key":0,"active_default":"default"}`；`public_state` 中 `default` 档案 `api_key_masked=""`、`has_key=false`、`usable=false`，并带「未配置 API Key」warning。真实文件 559 B，`git check-ignore -v` 命中 `.gitignore:120:configs/llm_profiles.json`（未出现在 `git status`）。
- **临时目录 smoke**（3 个 Key：OpenAI 兼容做识别+风险、Anthropic 做识别、OpenAI 做统筹调度）：
  - `summary`: total 3, enabled 3, recognition 2, risk 1, orchestrator 1, both 1, all_three 0；
  - `profiles_for("recognition")` → 前两个；`risk` → 第 1 个；`orchestrator` → 第 3 个；
  - `ProfileCandidate` repr 显示 `'api_key': '***'`，`public_state`/候选 repr 中 3 个演示 Key 均不出现；
  - 删第 1 个后：主文件 + `.bak` 均无该 Key，`summary`: total 2, recognition 1, risk 0, orchestrator 1, both 0。
- **`.gitignore`**：追加 `configs/llm_profiles.json`、`configs/llm_profiles.json.*`；`git check-ignore -v` 对 `configs/llm_profiles.json`、`.bak`、`*.tmp` 全部命中（`.gitignore:120/121`）；`git status` 不显示该文件。
- `git status`（本次范围）：`M .gitignore`（其中 r875 两行是他人既有改动；我只追加 r888 段）、`?? docs/MULTIMODEL_r888.md`、`?? reports/fusion/qa/MULTIMODEL_r888.md`、`?? src/model_profiles_r888.py`、`?? tests/test_model_profiles_r888.py`；`configs/llm_profiles.json` 与 `configs/llm_config.json` 都不出现在 status 中（前者被忽略，后者未改）。

## 5. 安全审计自查

| 检查 | 结果 |
| --- | --- |
| `public_state` / `list_profiles` / `profiles_for` / `get_profile` / 写操作返回值 是否含 Key | 否（白名单 + 测试 json 断言） |
| `repr(ProfileCandidate)` / `str` / `json.dumps(candidate/list)` | 否；`dict(cand)` 亦无 api_key |
| `caplog` 全流程（add → rotate → 换源站清 Key → 更新 → 启停 → 删除） | 否；只出现事件名/id/字段 |
| 删除档案后扫描目录内全部文件（含 `.bak`、tmp） | 被删 Key 0 命中；删到空后两个 Key 均 0 命中 |
| Key 轮换 / `clear_key` 后扫描目录 | 旧 Key 0 命中（`.bak` 同步脱敏） |
| 换源站 + 掩码 Key | 旧 Key 清空、档案停用、旧 Key 0 命中；新 Key 未给时不会把旧 Key 发新端点 |
| `validate_base_url` 错误消息带内嵌 secret | 不含（测试 `sk-EMBED-SECRET` 不出现） |
| `api_key` 含换行/控制字符 | 拒绝（防 header 注入），错误消息不回显值 |
| `probe_profile` 错误文本含 Key / `Bearer` token | 擦成 `***`（测试断言原 Key 与 token 均不出现） |
| 真实 Key | 本报告/模块/测试/文档**不含任何真实 Key**；测试只用 `sk-r888-UNIQUE-*` 假值；真实仓库 `default` 档案 `api_key=""` |
| 原 `llm_config.json` / `.env` | 未改写；迁移不读环境变量、不把 env Key 写入文件 |

**残余风险 / 边界**（诚实列出）：

1. 明文 Key 是用户要求；未加密、未接系统钥匙串。共享机器/共享盘请勿使用；Key 泄露应到平台吊销，不能只靠删文件。
2. `.bak` 是上一版**结构**备份；删除/轮换/清 Key 时对应 Key 已脱敏，但更早的其它 Key（属于其它未删除档案）可能留在 `.bak` 中——整个配置目录都按敏感数据处理。
3. 文件系统/SSD 不保证物理擦除；备份/快照/回收站若另有副本，需自行清理。
4. 单进程 `RLock` 仅保证同进程线程安全；跨进程并发写未做 OS 文件锁；当前 Flask 单进程可用，若多 worker 建议外层加锁/单写者。
5. `to_dispatcher_candidates(require_key=False)` 会包含 enabled 但无 Key 的远程档案（`has_key=false`）——接线方交给 dispatcher 时必须用 `require_key=True` 或检查 `has_key`，避免空 Key 请求。
6. `orchestrator` 仅提供勾选/过滤/候选/计数；实际“反馈→prompt 提案、路由/兜底决策”的消费端尚未接线（本任务范围外）。
7. `image_format` 固定 `data_uri`；未支持逐档案 `base64` 开关。
8. 有的旧文件若手工把 `enabled:true` 且任务全 false 写入，load 时会规范为 disabled（符合“三者全 false 标 disabled”）。
9. `probe_profile` 会发一次真实模型调用（极短 prompt，可能计费）；UI 测试按钮应明确提示，且不自动循环重试。

## 6. 复用/兼容说明

- `orchestrator` 是加在 `tasks` 里的**新增键**；旧两任务档案（缺 `orchestrator`）读入按 `false`，schema 仍 `llm_profiles_v1`（加字段向后兼容）。
- 未改 `configs/llm_config.json`；旧模型设置页/现有调度逻辑保持原样可用。
- 首次 load 已在本工作区生成 `configs/llm_profiles.json`（default 无 Key）。**新环境/新 checkout 无此文件时**，首次 load 会按当时 `llm_config.json` 重新迁移；如果先把真实 Key 填进旧模型设置再首次打开多模型页，Key 会被迁移进 `default`。
- 迁移后旧配置再改不会同步；更新 `default` 请用 `update_profile("default", ...)` 或删除后 `force` 迁移（仅在空档案时）。
- 没有 commit；没有额外第三方依赖（只用标准库 + 既有 `llm.py` / `model_dispatcher_r880.py`，且只在调用相关函数时导入）。

## 7. UI 接线清单

> 本任务**未改** `app/server.py` / `ui/index.html`；以下是给接线 agent 的落地清单，接口路径按 lead 指定：`GET /api/profiles`、`POST /api/profiles`、`DELETE /api/profiles/<id>`、`PATCH tasks`、`POST /api/profiles/<id>/test`（另需 `PATCH /api/profiles/<id>` 做编辑/启停）。

### 7.1 服务端（Flask，`app/server.py`）

统一约定：

- `import model_profiles_r888 as model_profiles`（`src` 已在 import path）。
- 档案路径用 `profiles_path = project_root / "configs" / "llm_profiles.json"`，旧配置 `config_path = project_root / "configs" / "llm_config.json"`；每个调用都传 `path=profiles_path, config_path=config_path`（**必须**：`create_app(project_root=tmp)` 的测试环境不能写仓库真实配置）。
- **GET 一律用 `public_state()`**，绝不 `jsonify(load_profiles())`。
- `ProfileNotFound` → 404；`ProfileError` → 400；id 冲突 → 409；未预期异常 → 500 但**不要**把请求体/Key 放进日志或响应。
- 请求体 `request.get_json(silent=True) or {}`；只取白名单字段；`api_key` 只从 POST/PATCH body 读取，**不写日志、不回显**。
- 不用 `**body` 直接展开给 `update_profile`（未知字段会 TypeError）；逐字段白名单传参。

| 端点 | 服务端调用 | 请求 | 成功响应 | 错误 / 备注 |
| --- | --- | --- | --- | --- |
| `GET /api/profiles` | `model_profiles.public_state(path=..., config_path=...)` | — | `200 {schema, profiles:[public view...], active_default, summary}` | 首次调用自动迁移/建空档案 |
| `POST /api/profiles` | `add_profile(name, provider, base_url, model, api_key, protocol=..., tasks=..., path=..., config_path=...)` | `{name, provider, base_url, model, api_key, protocol?, tasks?:{recognition,risk,orchestrator}, enabled?}` | `201` + public view（**无 Key**）；建议同时返回最新 `summary` | 400 `ProfileError`（字段校验；消息不含 Key）；409 重复 id |
| `DELETE /api/profiles/<id>` | `delete_profile(id, path=..., config_path=...)` | — | `200 {deleted: public view, summary: ...}` | 404 未知 id；删除不可恢复（Key 与用途撤销，备份脱敏）；删到空 `profiles=[]`、`active_default=null` |
| `PATCH /api/profiles/<id>/tasks` | `set_tasks(id, recognition, risk, orchestrator=body.get("orchestrator"), path=..., config_path=...)` | `{recognition: bool, risk: bool, orchestrator: bool}`（三类都勾/都发，或 `orchestrator` 省略=保留） | `200` + public view（含 `enabled/selected_tasks/warnings`） | 三项全 false → 200 但 `enabled:false` + warnings；前端提示「至少勾一项」；400 类型不合法；404 |
| `PATCH /api/profiles/<id>` | `update_profile(id, name=..., provider=..., base_url=..., model=..., api_key=..., protocol=..., tasks=..., enabled=..., clear_key=..., path=..., config_path=...)` | 任意子集；**Key 不改就省略或传 `"***"`**；清空传 `clear_key:true`；换端点+新 Key 同传 | `200` + public view（含 warnings） | 若 base_url 换源站未带新 Key → 响应 `has_key:false, enabled:false, warnings:[...]`，前端提示重填 Key；400/404/409 |
| `POST /api/profiles/<id>/test` | `probe_profile(id, timeout=20, path=..., config_path=...)` | `{}`（可选 timeout） | `200 {ok, profile_id, model, protocol, latency_ms, error?}` | 探活失败也 **200 + ok:false**（非 500）；error 已脱敏；404 可选（模块对未知 id 返回 ok:false） |
| （可选）`POST /api/profiles/<id>/activate` | `set_active_default(id, path=...)` | — | `200 {active_default: id}` | 仅 UI 默认选中，不改变候选顺序 |

参考（建议写法，非本次改动）：

```python
@app.get("/api/profiles")
def api_profiles():
    return jsonify(model_profiles.public_state(path=profiles_path, config_path=config_path))

@app.post("/api/profiles")
def api_profiles_add():
    body = request.get_json(silent=True) or {}
    try:
        view = model_profiles.add_profile(
            body.get("name"), body.get("provider"), body.get("base_url", ""),
            body.get("model"), body.get("api_key", ""),
            protocol=body.get("protocol") or None, tasks=body.get("tasks"),
            path=profiles_path, config_path=config_path,
        )
    except model_profiles.ProfileError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"profile": view, "summary": model_profiles.summary(path=profiles_path, config_path=config_path)}), 201
```

> 注意：`POST` 时 `base_url` 空串走默认地址，但 `body.get("base_url", "")` 若为 `None` 亦可（`add_profile` 支持）；`tasks` 省略用默认（识别+风险，统筹关）；`api_key` 为空允许（本机模型/稍后补 Key）。

### 7.2 模型设置页 UI（`ui/index.html`）——三块列表

在「模型设置」区新增「多模型 / API Key 管理」面板，**分三块**，每块都是可多选的模型列表（同一档案可在多块出现，按 `tasks` 勾选状态渲染）：

1. **识别模型（可多选）** — 勾选 = `tasks.recognition`；说明「用于图像识别（bbox）」。
2. **风险分析模型（可多选）** — 勾选 = `tasks.risk`；说明「用于风险分析」。
3. **统筹调度 AI（可选，可多选）** — 勾选 = `tasks.orchestrator`；说明「可选：用于反馈→prompt 提案、路由/兜底决策等；**不配也能跑**，主调度仍是本地确定性代码」。

每张卡片至少显示：`name`、`model`、`base_url` 的 host、provider/protocol 徽标、Key 状态（`has_key ? "已配置 · " + api_key_masked : "未配置 Key"`）、`enabled` 徽标、`warnings`（如未配置 Key / 未勾任务）、操作「测试」「删除」「编辑」（编辑可放 list 外统一表单）。**不要渲染真实 Key、不要把 key 放进 `value`/`title`/`data-*`/DOM 文本**。

交互映射：

- 勾/取消某块 checkbox：读取该档案当前 `tasks` 三项，改对应一项后 `PATCH /api/profiles/<id>/tasks` 提交**完整三项**；用响应更新该档案所有块中的展示。若返回 `enabled:false`（三项全 false）→ toast 警告「该模型已停用，至少勾选一项用途」；若取消后仍勾着别的块，则 `enabled:true`。
- 「测试」：`POST /api/profiles/<id>/test`；按钮 loading；成功显示「连接成功 · {latency_ms} ms · {model}/{protocol}」；失败显示 `error`（已脱敏）；提示「会发送一次最小模型调用，可能产生少量费用」。无 Key 远程档案可在点测试前直接提示先填 Key（或让接口返回 ok:false）。
- 「删除」：`confirm("删除后该档案的 API Key 与全部用途将一并撤销，且不可恢复（备份中的 Key 也会清掉）。确认删除？")` → `DELETE`；成功后从三块同时移除；空态提示「还没有模型，点『添加模型』」。删到空允许（显示空态），不要假定至少保留一个。
- 「添加模型」表单：`name`（必填）、`provider` 下拉（openai/anthropic/commandcode/zhipu/kimicode/ollama/custom）、`base_url`（可留空用默认；placeholder 按 provider 给默认地址）、`model`（必填）、`api_key`（password；新建时可空）、`protocol`（auto/openai/anthropic，auto=omit）、三个任务勾选框（默认识别+风险开、统筹关）、`enabled`（默认开）；提交 `POST /api/profiles`。
- 「编辑」：表单预填 public view；`api_key` 输入框**留空**，placeholder「已保存，留空=不修改」；提交时 Key 未填 → **不要传 `api_key`**（或传 `"***"`）；填入新值才传。不要用 `api_key_masked` 当真实值提交。修改 `base_url` 的源站（scheme://host:port）时，若没填新 Key，后端会清旧 Key 并停用 → 前端应明确提示「换端点需重新输入 Key」；建议换端点时把 Key 输入设为必填，并在同一 `PATCH` 里传 `api_key` + `enabled:true`。
- 可选：「设为默认」调用 `POST /api/profiles/<id>/activate`（只影响表单默认选中，不影响候选顺序/调度优先级）。
- 每次 mutation 后用响应或重新 `GET /api/profiles` 刷新三块列表 + `summary` 计数（总/启用/识别/风险/统筹）。
- 空态/引导：默认迁移后只有一个 `default`（Key 为空）；提示用户「添加模型并填写 API Key；识别/风险可分别多选，统筹调度可选」。

### 7.3 Key 安全 UI 要求

- 文本框 `type="password"`、`autocomplete="off"`；不把 Key 写进 localStorage/URL/前端日志/埋点；不复制到剪贴板。
- 错误 toast 只用接口返回的 `error`（模块已保证校验错误不含 Key）；不要把请求体 `JSON.stringify` 到控制台。
- 删除确认文案必须说明「撤销用途 + Key 一并删除」。
- 页面刷新后 Key 输入框为空；仅显示 `api_key_masked`/`has_key`。
- 不要把 `GET /api/profiles` 的返回再加工成包含 `load_profiles()` 原始字段的对象。

### 7.4 与现有模型设置/调度的关系（接线方确认）

- 新面板独立于旧「模型设置」单模型表单；旧 `llm_config.json` 保留，首次 load 前未迁移时自动生成 `default`。旧页保存 Key 不再自动同步到 `default`（迁移只一次）；接线时可在旧设置页提示「新多模型页独立管理 Key」或引导用户去新页编辑 `default`。
- `orchestrator` 的消费端：只有需要“反馈→prompt 提案/路由兜底”的功能才调用 `profiles_for("orchestrator")` / `to_dispatcher_candidates("orchestrator")`；**为空时直接跳过可选功能，不报错、不影响识别/风险/本地确定性调度**。未勾 orchestrator 的模型不得被当成统筹调度模型用。
- 调度候选合并（建议，未做）：识别链用 `to_dispatcher_candidates("recognition")`（或 `to_dispatcher_backends("recognition")`）与现有单模型/registry 候选取并集去重；风险链用 `"risk"`；不要把三类用途混成一个列表。`require_key=True` 过滤无 Key 远程档案（保留本机）。`to_dispatcher_backends` 按档案 protocol 选后端类，可直接交给 `Dispatcher`。
- 风险分析如果走文本 `complete_json` 而非视觉：用 `build_llm_callable(id)` 返回的客户端；`probe_profile` 只做探活，不要作为业务调用。
- 不要改 `llm.py` 或 `model_dispatcher_r880.py` 来适配：本模块已按它们的现有构造签名/类名接入。

### 7.5 验收 UI 接线的最小回归（建议）

1. 打开页面 → `GET /api/profiles` 200；显示三块；空 store 自动迁移出 `default`；Key 不出现。
2. 添加 3 个模型（识别+风险 / 仅识别 / 仅统筹）→ 三块分别出现正确勾选；`summary` 计数正确；响应与页面均无 Key 明文。
3. 勾/取消：只留统筹 → 识别/风险列表消失、统筹列表仍在；三项全取消 → 卡片停用 + warning；重新勾一项 → 恢复。
4. 测试按钮：mock/真实返回 `ok`/`latency_ms`；错误文本无 Key。
5. 编辑 Key 留空保存 → 旧 Key 仍可用（`has_key` 仍 true）；填新 Key → 旧 Key 失效；改 base_url 源站不填 Key → 提示重填且 `has_key:false, enabled:false`。
6. 删除 → 三块同时移除；配置文件中该 id/Key 不存在（含 `.bak`）；删空 → 空态；刷新后仍为空（不复活）。
7. 旧 `llm_config.json` 字节未变；`.gitignore` 仍覆盖；`git status` 不含 `configs/llm_profiles.json`。

## 8. 后续可接活清单（not done）

| 项 | 说明 | 建议归属 |
| --- | --- | --- |
| A. Flask 路由 + UI 三块列表 | 按 §7.1–7.4 接 `GET/POST/PATCH/PATCH tasks/DELETE/test`，三块 checkbox/测试/删除/编辑表单 | UI/server 接线 agent |
| B. 调度候选合并 | 把 `to_dispatcher_candidates("recognition"/"risk")` 并入 r884 `build_candidate_backends`（去重/顺序/降级策略需评审）；orchestrator 可选消费 | dispatcher 接线 agent |
| C. orchestrator 消费端 | 反馈→prompt 提案、路由/兜底决策读取 `profiles_for("orchestrator")`；无配置时跳过；不改确定性判定 | 反馈/路由 agent |
| D. 加密/钥匙串 | 可选：Key 用 Windows DPAPI / 系统钥匙串加密存储；或保留明文但加强文件 ACL | 安全加固 |
| E. 跨进程锁 / 多 worker | 若 Flask 多 worker，加文件锁或单写者 | 运维 |
| F. 逐档案 image_format | 智谱等 base64 端点需要时增加可选字段 `image_format`（schema 扩展/迁移） | 后续 |
| G. Key 泄露响应 | 吊销/轮换 SOP、审计事件（只记 id，不记 key） | 安全 / 文档 |
| H. 真实 API 探活 | 配好真实 key 后手工点一次 `/test`（不在本任务内发请求）；记录脱敏证据 | 接线后验收 |
