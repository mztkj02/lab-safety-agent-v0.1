# P2_FIX_audit-profiles_r896 — P2_TRIAGE `## audit-profiles` 7 条逐条处置

- 日期：2026-12-22（Asia/Shanghai）；执行：audit-profiles
- 依据：`reports/fusion/qa/P2_TRIAGE_r896.md:421-431`（7 条：PF-04..10）
- 写范围：**仅** `src/model_profiles_r888.py`、`src/model_gateway.py` + `tests`；未改 app/server.py / ui / 其它 src；未 commit、未重启、未删数据、未打印真实 Key（只用假 Key）。
- 结果：**7 条：fixed=6，handoff=1（PF-06），already_fixed=0，wontfix=0**。新增回归 **14 条**（先写失败 14 failed → 修后 14 passed）；9 文件相关回归 **154 passed in 35.37s**（`EXITCODE=0`，原始输出 `p2_tests_audit-profiles.txt`）。
- 产物：本报告、`p2_status_audit-profiles.json`、`p2_tests_audit-profiles.txt`。

## 总表

| ID | 状态 | 处置 | 关键改动 | 新测试 |
|---|---|---|---|---|
| R896-PF-04 | fixed | 先红后修 | `_origin` 归一无端口=默认端口，并去 host 尾点 → 不再误清 Key | 4 |
| R896-PF-05 | fixed | 先红后修 | 迁移失败/无旧配置不写空 store；修好旧配置下次 load 自动重试 | 2 |
| R896-PF-06 | **handoff** | 跨 owner | orchestrator 仍无消费者；需 feedback_tuning/server/ui owner 接线；UI 已明示暂无消费端 | 0 |
| R896-PF-07 | fixed | 先红后修 | `add_user_model(registry=list)` 用 `registry[:] = models` 真正就地同步（含 replace） | 1 |
| R896-PF-08 | fixed | 先红后修 | `_scrub_tree` 递归擦除所有字段；endpoint_models/last_health 不再带 Key | 1 |
| R896-PF-09 | fixed | 先红后修 | `_REGISTRY_LOCK` 串行化 load→改→save；mkstemp 唯一临时文件 + fsync + replace | 1 |
| R896-PF-10 | fixed | 先红后修 | `_models_url` 用 urlsplit/urlunsplit：query 放 /models 后，fragment 丢弃 | 5 |

新增测试文件：`tests/test_profiles_gateway_p2_r896.py`（172 行，14 个用例；全部 temp dir / 假 Key / 无网络）。
**修前**：`14 failed in 0.85s`；**修后**：`14 passed in 0.67s`。
相关问题回归（9 文件：gateway_wiring_r825 / model_gateway_r816 / model_profiles_r888 / profiles_gateway_p2_r896 / profiles_security_r896 / profiles_pf03_r896 / profiles_wiring_r893 / ui_wave2_r892 / usermodel_flow_r839）：**154 passed in 35.37s**。

## 逐条

### R896-PF-04 · fixed · 默认端口等价 URL 被误判换源站 → 误清 Key/停用

- 位置：`src/model_profiles_r888.py:190-204`（`_origin`）。
- 修法：缺省端口按 scheme 归一：`https` 的 `None→443`、`http` 的 `None→80`；host 统一 `.lower().rstrip(".")`（DNS 尾点等价）。`https://h/v1` 与 `https://h:443/v1`、`http://h` 与 `http://h:80`、`https://h./v1` 与 `https://h/v1` 现在同一 origin；真换 host、换 scheme、换非默认端口仍按原逻辑清 Key/停用。
- 修前证据：`_origin('https://api.example.com/v1') != _origin('https://api.example.com:443/v1')`（None vs 443）；`update_profile(base_url='...:443/v1')` 后 has_key=False, enabled=False，warning 含“base_url 源站已变化…”。原 PF-04 报告（R4）已复现。
- 测试：`test_pf04_origin_normalizes_default_port_and_trailing_dot`（3 参数）+ `test_pf04_update_to_explicit_default_port_keeps_key_and_enabled`（4 条，修前全红）。
- 回归：154 passed。

### R896-PF-05 · fixed · 首次迁移失败写空 store，修好旧配置后永不自动重试

- 位置：`src/model_profiles_r888.py:818-820`（`_finish_empty`）、`:853-862`（`load_profiles`）。`migrate_from_llm_config` 文档同步（L775-783 附近）。
- 修法：
  - `_finish_empty(reason)` 只写 `result["reason"]`，**不再** `save_profiles(data, target, backup=False)` 造空 store。
  - `load_profiles`：迁移后若 target 仍不存在，直接返回 `{"schema": SCHEMA, "profiles": [], "active_default": None}`（空 data，不落文件）。
  - 已存在且 `profiles=[]` 的 store（用户主动删空）仍走 `store_empty`，不自动复活，只有 `force=True` 才迁（原有行为保留）。
- 修前证据：坏 `llm_config.json` 首次迁移失败后 `llm_profiles.json` 存在但 `profiles=[]`；修好配置再 `load_profiles` 仍 0，只有 force 才迁移（R5 复现）。
- 测试：`test_pf05_failed_migration_does_not_create_empty_store_and_retries`、`test_pf05_first_load_without_config_does_not_create_empty_store`（2 条，修前全红）。另把既有 `test_migrate_no_config_invalid_config_and_unknown_provider` 改成新契约（无配置不写空 store；后来出现有效旧配置可自动迁移；坏/空配置修好后可重试；主动删空仍 store_empty）。**副作用**：首次 add 不再有“空旧 store”的 .bak（旧 `.bak` 只从第二次写起才有）；同步更新 `test_atomic_save_backup_and_invalid_save_does_not_corrupt` 和 `test_profiles_pf03_r896.py` 的 `bak.unlink(missing_ok=True)`。
- 回归：154 passed；旧测试改 3 处期望，全部与“无旧配置不落空 store”一致。

### R896-PF-06 · handoff（跨 owner）· orchestrator 只存不用

- 原因：本线只拥有 `model_profiles_r888.py`（TASKS 定义/保存/筛选 helper）。要让 orchestrator 真正生效，需改：
  - `src/feedback_tuning_r891.py` 的 `ai_prompt_draft(llm_call)` 消费者——**owner audit-feedback**；
  - `app/server.py` 构造/注入 `llm_call`（当前未传）——**owner audit-server-4**；
  - `ui/index.html:1404` 的“暂无消费端”文案/角色入口——**owner audit-ui-1**。
- 现状证据：全 `src`（tests 除外）无 `profiles_for("orchestrator")` 生产调用；`feedback_tuning_r891.ai_prompt_draft(llm_call=None)` 直接返回 `{"skipped": True, "reason": "未接入统筹调度AI"}`；UI 自己已写“统筹调度AI 目前只保存用途，暂无消费端”。所以这是已披露的 MISSING 功能，不是静默误导；不属本线可改文件。
- 不计数为 fixed；未改代码。

### R896-PF-07 · fixed · `add_user_model(registry=list)` 静默丢注册

- 位置：`src/model_gateway.py:863-891`（`add_user_model` 锁内；list 同步在 L884）。
- 修法：`models` append/replace 后，若传入的 `registry` 是 list，执行 `registry[:] = models`（同一 entry 对象、含 replace 更新）；dict/None 路径原样。文档“registry 传入时就地追加”现在对 list 也成立。
- 修前证据：`registry=[]` 调 `add_user_model(..., registry=reg, save=False)` 返回 entry 但 `len(reg)==0`（R6 复现）；修前新测试 FAILED。
- 测试：`test_pf07_add_user_model_mutates_list_registry`（新增 + replace 覆盖）。
- 回归：154 passed。

### R896-PF-08 · fixed · `check_health` 只擦 detail，Key 回显成模型 id 会进 endpoint_models/last_health

- 位置：`src/model_gateway.py:135-149`（`_scrub_tree`）、`:404-415`（`_finish_health`）。
- 修法：`_finish_health` 先把 secrets 转 tuple，再对 result 递归 `_scrub_tree`（str/dict/list/tuple 全走），之后才写 latency/at 并深拷贝到 `entry["last_health"]`；`endpoint_models` 中 secret → `***`，正常模型 id 保留。
- 修前证据：monkeypatch `_get_models` 返回 `(200, [secret, 'normal-model'], 'HTTP 200')`，`res["endpoint_models"]` 原样含 secret，`secret in json.dumps(res)` 为 True，`entry["last_health"]` 同（R7 复现）。
- 测试：`test_pf08_check_health_scrubs_secret_in_endpoint_models`（修前红）。
- 回归：154 passed。

### R896-PF-09 · fixed（线程并发）· 固定 .tmp + 无锁导致丢注册/PermissionError

- 位置：`src/model_gateway.py:116`（`_REGISTRY_LOCK`）、`:206-230`（`save_registry`）、`:863-891`（`add_user_model`）。
- 修法：模块级 `RLock` 包住 `add_user_model` 的 load→append/replace→save 全程，`save_registry` 也取同锁；临时文件改 `tempfile.mkstemp(prefix=p.name+'.', suffix='.tmp', dir=str(p.parent))` 唯一名，写后 flush+fsync+os.replace，异常清理临时文件。不再共享 `model_registry.json.tmp`。
- 修前证据：12 线程同时 add → 盘上只剩 1 条，8 个线程 `PermissionError [WinError 32] ... model_registry.json.tmp`（audit-profiles 旧并发脚本复现）；新测试修前 FAILED。
- 测试：`test_pf09_concurrent_add_user_model_no_lost_update`（12 线程 barrier；断言无异常、12 id 全在）。
- 回归：154 passed。
- **残余**：仅进程内 RLock（覆盖本次线程并发），**未加跨进程文件锁**；多个独立进程同时 add 同一 registry 仍可能 last-write-wins。当前无已知生产多进程写者；如需彻底消除，另做跨进程文件锁。

### R896-PF-10 · fixed · `_models_url` 对 query/fragment baseURL 拼错

- 位置：`src/model_gateway.py:308-331`。
- 修法：`urlsplit/urlunsplit` 重新拼 URL：path `rstrip('/')`；空→`/v1/models`；已 `/models` 保留；其余 `path + '/models'`；query 原样保留在 /models 之后；fragment 丢弃。无 query/fragment 时输出与旧样例一致。
- 修前证据：`_models_url('https://h.example/v1?api-version=1')` → `'https://h.example/v1?api-version=1/models'`（query 被截进路径）；`.../v1#frag` → `.../v1#frag/models`。
- 测试：`test_pf10_models_url_handles_query_and_fragment`（5 参数；修前全红）。
- 回归：154 passed。

## 相关回归与附带观察

- 相关回归命令（本次 raw log 保存）：
  `.venv\Scripts\python.exe -m pytest tests\test_gateway_wiring_r825.py tests\test_model_gateway_r816.py tests\test_model_profiles_r888.py tests\test_profiles_gateway_p2_r896.py tests\test_profiles_security_r896.py tests\test_profiles_pf03_r896.py tests\test_profiles_wiring_r893.py tests\test_ui_wave2_r892.py tests\test_usermodel_flow_r839.py -q`
  → **154 passed in 35.37s**（EXITCODE=0；保存于 `p2_tests_audit-profiles.txt`；ffmpeg moov/timeout 是既有媒体夹具警告）。
- 附带跑了 `tests/test_cleanroom_r864.py`：**1 failed**，是本机缺少 `weights/expert_router/_r864_stub.pt`（该文件未跟踪、当前不存在；失败与 model_profiles/model_gateway 改动无关），未修、未计入 154 passed；如需可另开环境修复。
- 旧 PF-03 修复（DACL/.bak 脱敏）与 PF-01/02 修复的测试仍在相关回归集中并通过。
- 未 commit、未重启；未改 `app/server.py` / `ui/index.html` / `model_dispatcher_r880.py` / `feedback_tuning_r891.py`。

## 文件快照（修后）

| 文件 | 行数 | SHA256 前缀 |
|---|---:|---|
| `src/model_profiles_r888.py` | 1574 | `c55f057443ee1e97` |
| `src/model_gateway.py` | 1210 | `815612d5fd1fd50c` |
| `tests/test_model_profiles_r888.py` | 1019 | `2b9cc9e75324285a` |
| `tests/test_profiles_gateway_p2_r896.py` | 172 | `5ceeb1f8eadb293f` |
| `tests/test_profiles_pf03_r896.py` | 188 | `91415184fff8d8f2` |
