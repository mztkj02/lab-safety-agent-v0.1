# LabScope 交给下一个 AI / 运维的接管手册（r906）

> 最后更新：2026-12-24；分支 `1221night`；r906 代码提交 `942b6b7`（前一条 `22739c7`）；
> 本手册自己的 docs commit 可用 `git log -- docs/AI_HANDOFF_r906.md` 看。
> 这是给「要接管这个软件的人或另一个 AI」读的操作手册，不是给普通用户看的宣传页。
> 更窄的账号实现说明见 [`ACCOUNTS_r906.md`](ACCOUNTS_r906.md)；产品功能见仓库根 `README.md`。

## 0. 先记住的六件事

1. **这是研究原型，README 自报状态是 NO-GO（未取得独立验收）**。不要向用户保证
   「已达标」「零漏报」「可以替代正式安全评估」。系统页面也明确写：未识别到风险
   不代表安全，结果须人工复核。
2. **密钥/密码/会话 cookie/CSRF token 绝不写进代码、文档、日志、审计 details
   或微信消息。** 管理员初始密码只通过私有渠道给用户。交付后 `D:\XHHinfo\tmp`
   下的临时口令文件曾存在过，应删除；不要把临时 secret 文件提交。
3. **账号门禁是默认开启的。** 正常启动入口 `src/main.py serve` 会自动
   `SAFETY_ACCOUNTS_R906=1`；只有直接 `create_app()` 的旧单测默认关闭。
4. **远程访问管理只允许本机 localhost。** 公网/手机端故意没有远程开关入口。
   不要因为「手机上找不到设置」就把 `/remote-access` 或
   `/api/remote-access/*` 暴露到隧道子进程。
5. **Host 请求头可以伪造，转发 IP 头也可以伪造。** 任何「这是本机/真实 IP」的
   判断必须用已验证的组合：`SAFETY_REMOTE_TUNNEL_CHILD`、回环 `remote_addr`、
   Host、严格 Origin；IP 必须按 controller 告知的通道分别取。
6. **线上有真实用户数据，改之前先备份关闭服务，不要直接删。** 当前/历史账号数据
   文件在 `configs/`，审计在 `reports/`，都属于运行时数据，`.gitignore` 忽略，
   **不随 git 走**。

## 1. 产品一句话与当前状态

LabScope（实验室安全智能识别）：上传实验室现场照片、视频或监控流，给出风险
类型、位置/时间、证据、建议与不确定性；有人工复核、纠错、策略进化/回滚、
模型评测、试剂登记等。核心目录：

| 目录/文件 | 作用 |
| --- | --- |
| `src/` | Python 业务、账户、审计、远程访问控制器、模板等 |
| `app/server.py` | Flask 应用工厂 `create_app(project_root)`，注册路由与门禁 |
| `ui/index.html` | 主单页界面（大文件；侧栏、操作日志 tab、账号/成员链接） |
| `configs/` | 运行时配置：账号库、模型/策略/偏好/通道选择等（很多含密钥，勿外泄） |
| `reports/` | 报告、审计 DB、QA 产物 |
| `rules/`、`versions/`、`memory/`、`knowledge/`、`models/` | 规则、历史版本、实验室记忆、知识库、权重 |
| `docs/` | 现有 50 个文档；账号看 `ACCOUNTS_r906.md` |
| `tests/` | 测试；用 `.venv\Scripts\python.exe -m pytest` 跑 |
| `scripts/` | bootstrap、check_env、doctor 等运维脚本 |
| `start_gui.bat` / `start_gui.ps1` / `LabScope.bat` / `LabScope.exe` | Windows 启动器 |

运行环境：Windows 优先；仓库 `.venv\Scripts\python.exe` 是 Python 3.12.14。
README 还说明需 Flask、opencv-python、pillow、onnxruntime、rapidocr-onnxruntime、
ultralytics、pytest、cryptography；没有模型 Key 也能进模拟模式，但界面会明确标
`simulated`，不能冒充真实结论。

## 2. 先跑起来 / 正常启动方式

在仓库根（`D:\XHHinfo\projects\lab-safety-agent-v0.1`）：

```powershell
.venv\Scripts\python.exe src\main.py serve --port 8000
# 或 .\start_gui.bat / .\start_gui.ps1 -Port 8001 -Open
```

- 普通 `serve` 默认：启用 accounts，且本地 HTTP 的 `SAFETY_ACCOUNTS_COOKIE_SECURE=0`
  （代码用 `os.environ.setdefault`，在 `src/main.py::cmd_serve` 里）。如果显式设
  `SAFETY_ACCOUNTS_R906=0`，才是旧无账号模式；不要在生产上随手关掉。
- `start_gui.ps1` 的就绪探测是原始 TCP GET `/api/status`，**账号开启时它返回
  401**，所以脚本已把 200 **或 401** 都视为「服务已响应」。不要把它改回只认 200；
  否则新下载启动会一直等不到就绪。测试 fake 服务仍然返回 200。
- `LABSCOPE_LOCAL_UNLOCK=1` 的 `main.py` 分支会打开浏览器；其端口占用检查改用
  `/api/auth/status`，需要账号模式。别无故移除。
- 常用端口：**8000** 本地主服务；**8011** 远程访问子实例（仅由 controller 启停）。
  8000 与 8011 不能各自独立乱起，8011 被残留占用会导致 enable 失败。

### 2.1 全新下载状态（没有账号库）

把 `configs/accounts_r906.sqlite3`、`reports/audit_r906.sqlite3`、
`configs/remote_access_r905_settings.json` 备份并移走后，正常启动就是全新状态：

1. 匿名 `GET /api/auth/status` 返回 `{ok:true, enabled:true, authenticated:false,
   needs_setup:true}`。
2. 本机 `GET /login` 显示「**首次使用：创建 OP（群主）**」表单：用户名、显示名
   （可选）、密码（至少 12 位）、确认密码。
3. 填完点「创建 OP 并进入 LabScope」→ `POST /api/auth/setup`。成功后创建唯一
   owner、自动创建 session + CSRF cookie 并登录，同时写一条 `account_setup`
   审计。之后 `/login` 回到普通登录，`needs_setup` 不再为 true。
4. **setup 只允许本机**：`SAFETY_REMOTE_TUNNEL_CHILD != "1"`、Host hostname 是
   localhost/127.0.0.1/::1、`remote_addr` 回环、严格本机 Origin、账号库空。
   经隧道或非回环来源一律 403 `account_setup_local_only`；已有账号 409
   `account_setup_already_done`；并发也只有一个能成为 owner。
5. 新的 owner 之后从普通 **`/login`**（用户名+密码）登录；不是每次都走 setup。

**手工模拟提示（重要安全）**：不要通过 `request.host == localhost` 单独判断本机。
经 Tunnelmole 的请求 `remote_addr` 会是 127.0.0.1，Host 也能被客户端带成
127.0.0.1；真正拦住它的是 `SAFETY_REMOTE_TUNNEL_CHILD=1`（controller 设置）与
回环等多条件组合。改 setup 判定前请先读 `_is_local_setup_request`。

### 2.2 需要清空账号重新模拟时（仅测试！）

1. window 里要的是「全新安装」就先关闭 8000/8011（关闭顺序见 §6）。
2. 用 SQLite backup 或停机后复制备份：`configs/accounts_r906.sqlite3`、
   `reports/audit_r906.sqlite3`（及其 `-wal/-shm` 若存在）、
   `configs/remote_access_r905_settings.json`。放 `D:\XHHinfo\tmp\<备份名>`。
3. 只移走/删除这三类运行时文件，不改代码；重启 `main.py serve`就回到空库向导。
4. 测完要恢复原数据：停新服务 → 把备份文件复制回原路径 → 确认权限/时间 →
   再重启时用原账号密码。**不能只恢复 accounts 不恢复 audit**，否则账号与审计会
   错位。

## 3. 账号、角色与权限（r906）

### 3.1 三角色

| 能力 | owner（OP/群主） | admin（管理员） | member（普通成员） |
| --- | --- | --- | --- |
| 登录后业务（送检、复核/撤销、纠错、反馈、alerts、inventory、analyze/video/stream/benchmark） | ✓ | ✓ | ✓ |
| `/members`、`/api/lab_members`、`/api/audit/recent`、操作日志 tab | ✓ | ✓ | ✓ |
| `/accounts`、`/api/accounts` 管理 | 全部（自除外） | **仅普通成员** | ✗ |
| 新建/停用/重置密码/改显示名 | admin + member | **仅 member** | ✗ |
| 改 role（提升/撤销管理员） | ✓（只能 admin↔member） | ✗ | ✗ |
| 强制下线 `force_logout` | admin + member（不能自己） | member only | ✗ |
| 全局配置写 | ✓ | ✗ 403 `account_owner_required` | ✗ 403 |

不能做的事：创建第二 owner、把自己的 role 改低、禁用自己、强制下线自己；最后
一个启用的 owner 受事务保护。没有硬删除账号、没有 owner 转让 API、没有账号
恢复邮箱。忘记 owner 密码时不要手改 DB；先备份，再考虑用服务层的密码重置逻辑
（需读 `accounts_r906.py`）或在确实没有数据时新库重来。CLI
`python src/accounts_r906.py init-admin --root ...` **只在空账号库**可创建首个 OP。

**容易踩的 API 细节**：管理员 `POST /api/accounts` 只能新增普通成员，且请求里
**不要传 `role`**；传 `role:"member"` 也会 403（提示「管理员只能新增普通成员，
不能设置账号角色」）。管理页对 admin 会隐藏角色字段。owner 可以传
`role:"admin"|"member"`，默认 member；owner 不能创建 owner。

### 3.2 全局配置写只准 OP（accounts guard）

非 GET/HEAD/OPTIONS 且 role != owner → 403 `account_owner_required`，路径前缀：

`/api/settings`、`/api/prompt_templates`、`/api/fusion_sources`、`/api/profiles`、
`/api/preferences`、`/api/promote`、`/api/rollback`、`/api/retention`、
`/api/feedback-tuning`、`/api/remote-access`。

这覆盖模型/密钥设置、策略草案/晋升/回滚、档案、融合权重、提示词模板、偏好、
保留策略、远程访问。业务写仍所有已登录角色可做。

**“策略”不等于“保存设置”**：`configs/strategy_current.json` 是安全判定策略
（风险类型、提示词、阈值、证据要求、仲裁开关、版本等），只能经纠错草案/晋升/
回滚改变；模型设置、API Key、档案、融合权重、偏好、模板是各自独立配置，
普通「保存设置」不生成策略版本。

### 3.3 账号/会话/密码实现要点

- 文件：`src/accounts_r906.py`（约 2100 行）、`src/account_templates_r906.py`、
  `src/account_admin_templates_r906.py`。模板自包含（无外链），XSS 用
  `textContent` / 服务端 `_escape`；不要图省事改成拼接 innerHTML。
- 密码 PBKDF2-HMAC-SHA256 600,000 次、16B 随机盐、32B；最短 12 字符。
  错误统一「用户名或密码错误」；响应/审计不写密码/哈希/salt/会话 token。
- DB：`configs/accounts_r906.sqlite3`（users / sessions / meta）。session 表只存
  `sha256(sid)`，cookie 里才是原始 sid。支持同账号**多端同时有效**；新登录只
  撤销同浏览器旧 cookie 的会话，不影响其他设备。
- 会话空闲 8h、绝对 24h（测试/环境可覆写）。`session_version` bump 用于禁用、
  重置密码、角色改变；`force_logout` 只 `revoke_all_sessions` 不 bump（对方之后
  仍可重新登录），返回撤销的 session 数并写 `account_force_logout` 审计。
- 用户自改密码：`POST /api/auth/change_password` 用当前密码+新密码；撤销该账号
  全部旧会话，同时在同响应里给当前端发新 session/新 CSRF，返回
  `{authenticated:true, csrf_token,...}`。其他端旧 cookie 立即失效，当前端保持
  登录；`must_change_password` 清 0。管理员 `reset_password` 会踢掉目标全部
  会话，目标需要重登。
- cookie：HTTPS `__Host-labscope_account`（Secure/HttpOnly/SameSite=Lax/Path=/）；
  本地 HTTP 用 `labscope_account_insecure_test`（Secure=0）。另有 JS 可读
  `labscope_csrf`。所有已登录写请求必须 `X-CSRF-Token` == 会话 DB token。
  登录/所有写请求要求严格同源 `Origin`（外部用 `SAFETY_REMOTE_PUBLIC_ORIGIN`）。
  调试 API 时缺 Origin 或缺 CSRF 很容易只得到 401/403，别误判成登录坏了。
- 登录限流：按 IP 5 次失败/10 分钟，以及 (IP, username) 5 次/10 分钟；没有全站锁、
  没有裸用户名跨 IP 锁（早期版本的全站锁是 DoS 已修）。限流状态是 **单进程内存**：
  重启清零，多 worker 不共享；当前部署单 worker。
- 在线：`GET /api/lab_members`（所有登录角色）返回 `id, username,
  display_name, role, enabled, created_at, last_seen, online, online_devices`，
  不含 hash/sid/csrf/IP。`online_devices` 是「启用 + 未撤销 + 未过期 +
  session_version 匹配的未过期会话数」。**它数的是有效会话，不是物理设备数**；
  未 logout 的浏览器关掉后到空闲 8h 前仍可能计数。`/members` 页面每 3 秒轮询
  （页面隐藏时停），所有人可看；不要把它改成高敏数据出口。
- `/accounts` 仅 owner/admin，后端还按可管理集合过滤；所有成员拒绝页是
  403「需要管理员权限」。`/members` 所有已登录成员可看，并有「修改我的密码」。

### 3.4 UI 入口（给用户说明时用）

- 登录后左侧（手机会先点左上角「切换导航」）：底部「实验室成员 →」「账号管理 →」
  （管理员是「管理员」，普通成员只有成员名单）、「退出」；当前名为
  `显示名` + `@username · OP/管理员/成员`。
- 手机直接路径：`https://<当前公网域名>/accounts`、`/members`。公网域名每次
  `enable` 会换；旧链接会 404/502，别再发旧链接。
- 「操作日志」在「安全管理」分组里，5 秒轮询 `/api/audit/recent?after=…`；
  只有新事件亮，不跳最新。`data` 里看 `entries`/`latest_id`/`has_gap` 等（以
  实际响应为准，接口见 `src/audit_r906.py`）。
- 「新增成员」表单在 `/accounts` 最上面。密码 placeholder 明写至少 12 位，
  错误/成功现在显示在**按钮下面**（`#create-msg`、`showCreateMsg`）并报告
  「你输入了 N 个字符」，因为手机端之前顶部 `#flash` 被输入框滚动卷出屏幕，
  看起来像没反应。不要把 `showCreateMsg`/`scrollIntoView` 删回只走顶部 flash；
  校验失败不要清空字段（清空会丢用户输入），**只有创建成功才 `reset()` +
  清空密码 + 提示**。
- 手机点「创建账号」后如果没有反应：先看按钮下面那行字；常见是密码不足 12 位
  或用户名不足 2 位。若合法信息仍失败，让用户告诉「用户名几位、密码几位、
  看到的提示文字」，**不要让他把密码发出来**。

## 4. 统一审计 r906

- DB：`reports/audit_r906.sqlite3`（WAL，append-only triggers 禁止 UPDATE/DELETE）；
  可用 `SAFETY_AUDIT_R906_DB` 覆盖路径（测试用）。
- `audit_r906.install_audit_r906()` 在 after_request 里对**已登录**的
  POST/PUT/PATCH/DELETE 自动记一条（含 4xx/5xx）。**匿名 401/403 不写自动审计**：
  否则任何匿名 POST 任意路径可无限灌库、把真实记录挤出最近列表（已出现过的 P1，
  已修；改 guard 时别回退）。登录失败/限流等账号事件走 accounts 的手工 sink
  （会被 flush，不丢），并有去重 marker。
- 字段：`id, ts, actor_id, username, display_name, event, method, path,
  target_type, target_id, summary, status, result, details_json, ip, request_id`。
  `display_name` 是操作人显示名（见 P2：可重名）；`username/actor_id` 更硬。
  不读取 request body/query 入日志，details 白名单；测试确认无明文密码。
- 读接口：`GET /api/audit/recent?after=<id>&limit<=200`，id 升序，返回
  `entries`/`latest_id`/`has_gap`/`has_more` 等；任何已登录成员可读，GET 不写
  审计。**没有删除 API；不要手工删审计**；retention 不动审计 DB。
- 所有业务写请求的 actor/reviewer/confirmed_by/by 来源由 `app/server.py::_actor`
  从 `g.user` 取，不再信任 JSON 里的 reviewer 字段。accounts 关闭旧模式才保留旧
  行为。改任何写接口时不要新增读 body 的 actor。
- 已登记的写路由映射覆盖 56 个唯一 endpoint（测试静态断言）。新增写路由必须加
  `_STATIC_ROUTE_SPECS` 映射并跑 `tests/test_audit_r906.py`；`account_setup`
  event 已映射，若忘加则静态测试会挂。
- 已知边界（P2，不影响本次上线）：after_request 写不是业务事务的一部分，崩溃/
  回滚窗口可能漏记/多记；过期 session 行不自动清理；不需要在这轮盲改。

## 5. 远程访问 / 公网隧道（r905 controller）

### 5.1 谁可以操作

- `/remote-access` 页面与 `/api/remote-access/*` 只由 **8000 本机**注册；
  8011 子进程有 `SAFETY_REMOTE_TUNNEL_CHILD=1`，`install_remote_control` 直接
  return None，因此公网访问这些路径是 404（要防「Host 伪造成本机」）。
- controller 自己也检查 `local_only()`（`request.host` 是 127.0.0.1/localhost）、
  `manager_role_ok()`（owner/admin）；accounts guard 对 `/api/remote-access*`
  再限 owner-only（所以实际写操作只有 OP）。要改权限，记得两层都看。
- 写请求要 CSRF + `Origin: http://127.0.0.1:8000`。远程/手机端故意不能开关。
  用户在手机上找不到「设置」不是 bug；告诉他在运行服务的那台电脑上打开
  `http://127.0.0.1:8000/remote-access`。

### 5.2 开启/关闭的推荐顺序

1. 本机 owner 普通登录 `POST /api/auth/login`（用 session cookie 保存）。
2. 取 `csrf_token`：`GET /api/auth/status`。
3. `POST /api/remote-access/enable`，header `Origin` + `X-CSRF-Token`，JSON `{}`。
   返回含 `link`/`channel`/`ok`。首次会随机生成 Tunnelmole URL。
4. 发送新链接给用户；**旧链接在重新 enable 或重启隧道后通常失效**。
5. 关闭：先 `POST /api/remote-access/disable`（同 CSRF），确认返回
   `running:false`，**然后**才停 8000 进程。若直接 kill 8000，可能遗留 8011 /
   tunnel 进程占端口；先清残留再重启。

`enable` 的实现先起 8011（先无 host 读 GET /auth/status），再起隧道拿 host，再
停/起 8011 带 `SAFETY_ALLOWED_HOSTS` + `SAFETY_REMOTE_PUBLIC_ORIGIN`，验证公开
登录页 200/API 401 才返回成功。需要本地 8000 的 controller 存活；不要手工
启动 8011 绕过。

### 5.3 通道预设

`configs/remote_access_r905_settings.json`（运行时，可被
`SAFETY_REMOTE_CHANNEL_CONFIG` 覆盖）里有选择；**默认 `tunnelmole`**。
`GET /api/remote-access/status` 返回 `channel`、`selected_channel`、`channels`、
`channel_config_error`。`POST /api/remote-access/channel {"channel":...}`
保存；运行中只保存，返回 `requires_restart:true`，当前 tunnel 不断；下次 enable 生效。

| id | 实际行为（已确认） |
| --- | --- |
| `tunnelmole` | 默认；通过 bundled node/pnpm 的 tunnelmole；URL 自动带本机公网 IP；覆盖 `X-Real-IP`、把真实 IP 追加 `X-Forwarded-For` 末尾；`CF-Connecting-IP` 可被客户端透传，不可信 |
| `localhostrun` | 系统 OpenSSH `ssh -T ... -R 80:127.0.0.1:8011 nokey@localhost.run`；`*.app.lhr.life` 随机域名、不含 IP；域名会轮换且慢；**echo 实测它原样透传客户端的全部 X-Real-IP/XFF/CF 头，不追加真实 IP**；不要把它当默认 |
| `cloudflare` | `cloudflared tunnel --url http://127.0.0.1:<port> --no-autoupdate`；`*.trycloudflare.com`；本机当时测 Cloudflare API 429，可能失败；若成功，边缘会覆盖 `CF-Connecting-IP` |

`SAFETY_REMOTE_PROXY_CHANNEL` 是 controller 给 8011 子进程注入的「当前通道」，
**绝不能被外部用户环境覆盖或信任 request 头**。`accounts_r906._client_ip` 据此：

- tunnelmole：优先合法 `X-Real-IP`，否则 XFF 最后一个合法 IP（不信 CF 头）。
- cloudflare：只信 `CF-Connecting-IP`。
- localhostrun / 缺失 / 未知：**任何转发头都不信**，退回 `remote_addr`。
  经 lhr 时所有请求会共用 127.0.0.1 的限流桶（安全但粒度粗，可能被恶意刷
  登录导致共享锁；仅作临时域名用途）。

把这条改为「都信 XFF」或「先信 CF-Connecting-IP」就是重新打开已修的 P1。
`_client_ip` 的信任前提是 remote_addr 回环 **且** Host 非本机（真正代理请求）。
本地 direct Host localhost 时忽略所有转发头。

`SAFETY_REMOTE_ACCESS` 是旧 r904 单密钥开关，与 accounts 互斥，**不要设置**。
controller 的 `_server_env` 会主动 pop 掉它，并设置 accounts/secure cookie/
child/`SAFETY_REMOTE_PROXY_CHANNEL`。

## 6. 运行时文件与备份清单

| 文件 | 说明 |
| --- | --- |
| `configs/accounts_r906.sqlite3` | 账号+会话；r906 迁移过的 schema；**真数据** |
| `reports/audit_r906.sqlite3` | 全量操作审计；WAL/append-only；**真数据** |
| `configs/remote_access_r905_settings.json` | 通道选择（默认不存在= tunnelmole） |
| `configs/remote_access_r904.json` | 旧 r904 专属密钥文件；accounts 模式不用于登录，不要混用 |
| `configs/remote_access_r905_settings.json.*` | 原子写临时/备份，.gitignore 已覆盖 |
| `reports/logs/gui_*.log` | start_gui 后端日志（可能有本机路径/错误堆，不要整份外发） |
| `reports/fusion/qa/r906_*.md` | 本次账号/审计/UI 的 QA 记录，可读但含内部英文术语 |
| `.env` / `configs/llm_profiles.json` 等 | 模型 Key/档案来源；无法读公开文档，不要打印给用户 |

备份最好停机后用 `sqlite3.connect(src).backup(dst)` 或复制文件（WAL 文件也存在时
一并处理；只在 server 已停时可安全复制）。测试用临时 DB 都放 `tmp_path`，
不要动生产 DB。`.gitignore` 已忽略上述运行文件；提交时只 `git add` 指定文件。

**本机历史试探记录**：`D:\XHHinfo\tmp\labscope_admin_r906_secret.txt` 曾保存过
管理员初始密码，已于本次交付清理时删除（如再发现同类临时 secret 文件也应删）。
`D:\XHHinfo\tmp\r906_fresh_sim_backup_035930` 是
全新建模前的生产账户/审计备份（如存在）；不要在没读清来源时覆盖它。
`D:\XHHinfo\tmp\r906_fresh_sim.py*` 是全新安装流程的模拟脚本/结果，不是生产组件。

## 7. 常用验证/排障命令

用项目 venv：

```powershell
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe -m pytest -q `
  tests\test_accounts_r906.py tests\test_accounts_roles_r906.py `
  tests\test_accounts_admin_page_r906.py tests\test_accounts_sessions_r906.py `
  tests\test_r906_integration.py tests\test_audit_r906.py `
  tests\test_remote_access_r904.py tests\test_remote_access_channels_r906.py
# 本机最近真实结果：98 passed
```

全量参考：最新一轮 `pytest -q tests` 是 4490 passed / 2 skipped / 7 failed；
其中 6 个是旧基线失败（`test_gui_high_risk_ppe_r773`、
`test_gui_model_accuracy_r816`、`test_gui_refresh_r838`、`test_model_gateway_r816`、
`test_repo_sanity::test_readme_data_paths_exist`、`test_ui_p1_round2_r896` 的 PPE 文案），
另一个 `test_runtime_p2_r896::test_rt07_summary_and_progress_dropped_include_pool_queue_drops`
是负载下偶发，单独跑 1 passed。不要把「全量必须 0 fail」误说成当前事实；改完
代码至少先跑 98 项，涉及 UI/主服务再追加全量并核对基线。

检查端口/进程（PowerShell）：

```powershell
Get-NetTCPConnection -LocalPort 8000,8011 -State Listen -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'main.py serve|tunnelmole|cloudflared|localhost.run' } |
  Select-Object ProcessId, Name, CommandLine
```

检查 DB（只读）：

```powershell
.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('configs/accounts_r906.sqlite3'); print(c.execute('select id,username,role,enabled from users order by id').fetchall())"
.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('reports/audit_r906.sqlite3'); print(c.execute('select id,event,username,display_name,status from audit_log order by id desc limit 10').fetchall())"
```

HTTP 模拟的要点（requests）：

```python
import requests
B = "http://127.0.0.1:8000"          # 本机；经隧道则换当前 https 域名
s = requests.Session()
s.post(B + "/api/auth/login", json={"username": "...", "password": "..."},
       headers={"Origin": B}, timeout=30)
st = s.get(B + "/api/auth/status", timeout=30).json()
csrf = st["csrf_token"]                # 每个 session 一个
r = s.post(B + "/api/accounts", json={"username": "u", "password": "至少12位",
                                      "display_name": "U"},   # admin 不要传 role
             headers={"Origin": B, "X-CSRF-Token": csrf}, timeout=30)
```

不要凭 302 判断登录成功（cookie 没存/Origin 不对时也会返回 login 200 的表单）；
要看 `/api/auth/status` 的 `authenticated` 与 `user.role`。本机 HTTP 自动登录后
cookie 名是 `labscope_account_insecure_test`（Secure=0）；经 HTTPS 才是
`__Host-labscope_account`。如果 401 说先登录，先检查 Origin/CSRF/路径而不是改鉴权。

## 8. 最近一次全新安装模拟（便于续测）

2026-12-24 把生产账号/审计/通道设置备份移走后，以 **无账号库** + 普通
`src\main.py serve --port 8000`（不设任何 SAFETY 环境）启动，用真实浏览器 Edge
打开 `http://127.0.0.1:8000/`：

1. `/login?next=%2F` 显示「首次使用：创建 OP（群主）」，输入 `labop`/显示名「群主」
   /密码 ≥12 → 点创建；自动进入主界面，侧栏显示 `@labop · OP`；`/accounts` 能看
   账号管理、4 个用户、强制下线/角色等按钮；审计已写 `account_setup`。
2. 再用脚本走完 53 项检查，全部 PASS：新 OP 普通登录；未登录不再需 setup；
   OP 创建 admin/member（管理员创建 member 不传 role）；admin 列表仅普通成员、
   创建 admin 403、创建普通成员 201；member 读 /members 200、/accounts 与
   /api/accounts 403、POST /api/settings 403 account_owner_required；同一 admin
   两个独立 session 同时有效；改密码撤销旧会话/旧密码、当前端自动续期；OP 强制
   下线 admin 后该会话失效、admin 可再次登录；审计包含 account_setup/login/
   create/change_password/force_logout 且无密码；HTML 包含 `#create-msg`/
   `showCreateMsg` 等。
3. 浏览器实际把临时密码填成 `short`（5 位）点创建：页面新增 alert，文字为
   「临时密码至少需要 12 个字符（你输入了 5 个字符），现在还不能创建。」——说明
   手机端反馈/按钮校验链路已生效（这个菜单是在桌面 Edge 验证的视图，不是实机
   手机；但同一 DOM/JS，手机布局由 CSS 单列）。

**目前状态（本次已执行）**：模拟服务已停止，§2.2 备份的原数据已恢复（回到
`admin` owner + `123456` member 的原账号状态）；当前 8000/8011 都未监听、公网
入口关闭。模拟产生的 `labop`/`simadmin` 等数据只在
`D:\XHHinfo\tmp\r906_fresh_sim_artifact`，不要当生产库。下次要公网访问需重新
本地登录并 enable（会获得新链接）。恢复的原数据在
`D:\XHHinfo\tmp\r906_fresh_sim_backup_035930` 还有一份未动备份。

## 9. 已知限制、待办、别乱改的坑

- **P2 未修（已接受）**：`display_name` 可重名，因此复核记录里显示名可能看起来
  像别人；审计里仍有 username/id 做硬身份。若要做强签名，将 `_actor` 改成
  `display (username)` 或限制 display_name 唯一（会影响旧测试期望）。
- **P2**：改密撤销旧会话与给当前端续新 session 不在同一事务；后者失败会全端
  下线但密码已改变（安全关闭，可用性/审计一致性问题）。
- **P2**：`must_change_password` 门禁重点拦 `/api/*`，`/members` 页面可能仍可读
  名单；低敏但可改。旧 `r905` 的 `enable` 成功 message 还含「沿用已有密钥」/
  页面「重置密钥」历史文案（accounts 已无 key，不构成密钥暴露，只是文案旧）。
- 审计 after_request 非业务事务、过期 session 不清理、限流单进程内存；不适合
  多 worker 横向扩展前的假设。不要把当前单机原型直接当互联网高安全服务。
- 公网地址本身：tunnelmole 免费 URL 自动带 IP；要稳定 `labscope.xxx` 需自有域名/
  付费命名隧道；localhostrun 可出随机无 IP 域名但免费会轮换且转发真实 IP 不可得；
  cloudflare quick tunnel 当时 429。别对用户承诺可以指定子域名。
- `README.md` 的整体状态数字（NO-GO、AP50、吞吐、token）是旧快照；接手前看
  `reports/fusion/QA` 或最新 QA 报告，不要把旧数字当本轮新结果。
- 仓库有无关脏文件（例如 `knowledge/lab_kb.json`、部分 GUI QA JSON/
  `tests/test_r2_server_fixes_repros.py` 等来自别的工作）。**不要 `git add -A`**；
  只列你要提交的文件，commit 后 `git push origin 1221night`（remote 走
  `gh-proxy.com`，如果网络返回 warning 但 To ... 哈希成功仍可用 `git ls-remote` 验证）。
- 本轮提交：`22739c7 r906: multi-account roles, audit log, online roster, tunnel presets`；
  `942b6b7 r906: show mobile account-create feedback near submit button`；之后是
  docs commit（本手册 + README 指针）。以 `git log -3 --oneline` 为准。

## 10. 出错时的第一反应

| 现象 | 优先检查 |
| --- | --- |
| 应用打不开 / 没登录页 | 是否正常 `main.py serve`；8000 是否在听；打开 `/api/auth/status` 应 200；别去看 `/api/status` 的 401 就以为挂了 |
| 401 | 对应 session cookie 是否真保存；看 `authenticated`；经 HTTPS 的 secure cookie 不能用于 http；401 `account_password_change_required` 走改密 |
| 403 account_owner_required | 该账号不是 owner；这是全局配置门禁；别降级门禁 |
| 403 cross-origin/CSRF | `Origin` 精确匹配当前 scheme+host+port；写请求带 `X-CSRF-Token`（每个 session 不同）；登录/写 API 都要求，GET 不要求 |
| 403 account_setup_local_only | 不在运行 LabScope 的本机；经隧道不能 setup，用本机浏览器；检查 `SAFETY_REMOTE_TUNNEL_CHILD` |
| 设置页找不着 | 只有本机 `http://127.0.0.1:8000/remote-access`；手机端故意 404；请勿改 |
| 手机创建账号没反应 | 看按钮下方 `#create-msg`；密码<12/用户名<2 会阻止；让用户报字符数与提示，不要发密码 |
| enable 失败/端口占用 | 是否有残留 8011/tunnel；先请求 disable，再检查进程；不要 kill 前清密钥配置 |
| 公网 404/502 | 链接已因重启/重新 enable 失效；本机 status 的 link 是最新；重新 enable 会新域名 |
| 账号数越来越多/在线数很大 | online_devices 是有效 session 数，不是设备数；可在本机用 `revoke_all_sessions` 清理测试会话（先确认 uid） |
| 全量测试有 6-7 个 fail | 对照 §7 的旧基线/偶发；新失败先单独跑定位，不要声称全绿 |
