# r906 多账号、角色与操作日志

> 2026-12-24。替换 r904 的单专属密钥门禁。`create_app()` 单元测试默认不变（显式
> `SAFETY_ACCOUNTS_R906=1` 才启用）；**普通 `main.py serve`/start_gui 启动默认开启**
> （未显式设置该 env 时由 `cmd_serve` 设为 1，并给本地 HTTP 设 cookie secure=0）。
> `SAFETY_REMOTE_ACCESS=1` 与它互斥（同时开会拒绝启动）。**账号库/审计库/通道设置均为
> 运行时文件，已被 .gitignore 忽略。**

## 入口与文件

| 文件 | 作用 |
| --- | --- |
| `src/accounts_r906.py` | SQLite 账号/会话、密码哈希、登录限流、CSRF、账号 API、`/accounts`、`/members` |
| `src/account_templates_r906.py` | 账号登录页（自包含） |
| `src/account_admin_templates_r906.py` | `/accounts` 管理页、`/members` 名单页（自包含） |
| `src/audit_r906.py` | 独立操作审计库 + `GET /api/audit/recent` + 写请求统一 hook |
| `app/server.py` | accounts/audit 安装；`_actor()` 从 `g.user` 取操作人；替换 13 处可冒名的 reviewer 读点 |
| `src/remote_access_control_r905.py` | 本机远程访问设置（仅 localhost），通道预设 + 子实例不注册管理 API |
| `ui/index.html` | 侧栏「操作日志」实时轮询、当前用户/退出、成员/账号管理链接、全局 fetch CSRF 与 401 跳转 |

运行时文件：
- `configs/accounts_r906.sqlite3`（users / sessions / meta）
- `reports/audit_r906.sqlite3`（audit_log，WAL，append-only trigger）
- `configs/remote_access_r905_settings.json`（通道选择）

## 启用与首个 OP

**全新安装（普通启动）**：运行 `start_gui.bat` / `python src/main.py serve`，没有账号时
`/login` 自动显示「首次使用：创建 OP（群主）」网页向导（用户名、显示名、密码≥12、
确认密码）；提交后自动创建唯一 owner 并登录，不再需要命令行。向导只允许本机直连：
`remote_addr` 回环、Host 是 localhost/127.0.0.1、且不是隧道子进程
（`SAFETY_REMOTE_TUNNEL_CHILD=1` 或经隧道的请求一律 403），且只在空库时可成功。
`start_gui.ps1` 的就绪探测把账号门的 401 也视作服务已响应。

```powershell
$env:SAFETY_ACCOUNTS_R906='1'
# 本地 HTTP 8000 才设 0；经 HTTPS 隧道的 8011 保持默认 1（__Host- cookie/Secure）
$env:SAFETY_ACCOUNTS_COOKIE_SECURE='0'
python src/main.py serve --port 8000

# 仅空账号库生效，本机 CLI；不提供 HTTP 初始化
python src/accounts_r906.py init-admin --root . --username admin --display-name 管理员
```

生产实际从旧 schema 自动迁移：`initialize()` 重建 users 表（保留 hash/会话/外键/自增序号），
旧唯一 admin 升为 `owner`。不创建第二个 owner，不提供 owner 转让（确需转移由本机维护）。

## 三层权限

| 行为 | owner（OP） | admin（管理员） | member（普通成员） |
| --- | --- | --- | --- |
| 登录后使用业务功能（送检、改判、撤销、纠错、反馈、流等） | ✓ | ✓ | ✓ |
| 看 `操作日志` / `实验室成员` | ✓ | ✓ | ✓ |
| 新增/停用/重置密码/改显示名 | admin 与 member | **仅 member** | ✗ |
| 提升/撤销管理员（改角色） | ✓ | ✗ | ✗ |
| 强制下线 | admin 与 member（不能自己） | **仅 member** | ✗ |
| 改全局配置（见下） | ✓ | ✗ | ✗ |

- 最后一名启用的 owner 受事务保护；不能自我禁用/降权/强制下线自己。
- 权限同时在 store 与 HTTP 路由检查，不能只靠 UI 隐藏。
- 管理员给 member 设置 `role` 字段也直接 403（不给 UI 留越权引导）。

### OP-only 全局配置写入

以下**路径前缀的所有非 GET/HEAD/OPTIONS 请求**仅 owner 可做，其余已登录角色返回
`403 account_owner_required`：

`/api/settings`、`/api/prompt_templates`、`/api/fusion_sources`、`/api/profiles`、
`/api/preferences`、`/api/promote`、`/api/rollback`、`/api/retention`、
`/api/feedback-tuning`、`/api/remote-access`。

这涵盖模型/密钥设置、策略草案晋升与回滚、模型档案、融合来源权重、提示词模板、
全局偏好、数据保留、远程访问开关与通道设置。业务写操作不受此门禁影响。

### 策略 ≠ 全部设置

`configs/strategy_current.json` 是安全判定策略（风险类型、提示词、阈值/证据要求、
仲裁开关等），通过纠错草案 → 闸门 → 晋升/回滚变化。模型设置/API Key、
模型档案、融合权重、偏好、提示词模板是各自独立的配置文件；普通「保存设置」
不会生成新策略版本。

## 会话、密码、CSRF

- 密码 PBKDF2-HMAC-SHA256 600,000 次、16B 随机盐、32B 输出；最短 12 字符。
  错误统一「用户名或密码错误」。
- 同一账号**多端同时登录**：新登录只撤销同浏览器旧 cookie 会话，不影响其他设备。
- 会话空闲 8h / 绝对 24h；DB 只存 sha256(sid)。禁用、重置密码、角色变动立即
  `session_version+1` 并撤销该用户全部会话。
- 用户自改密码：撤销该账号全部旧会话（其他端立即 401），同响应为当前端签发新
  sid/新 CSRF 并下发新 cookie；当前端保持登录。`must_change_password` 期间只允许
  `/api/auth/status`、`/api/auth/logout`、`/api/auth/change_password`。
- CSRF：每会话随机 token 存 DB；已登录写请求必须 `X-CSRF-Token` 匹配 DB token。
  前端全局 fetch 从 `labscope_csrf` cookie 读 token 自动加头；401
  `account_auth_required` / `account_password_change_required` 统一带 next 跳登录。
- Cookie：HTTPS 用 `__Host-labscope_account`（Secure/HttpOnly/SameSite=Lax/Path=/）；
  本地 HTTP 测试用 `labscope_account_insecure_test`。登录/写请求要求严格同源
  Origin（`SAFETY_REMOTE_PUBLIC_ORIGIN` 精确匹配）。
- 登录限流按 IP（5 次失败/10 分钟）与 (IP, 用户名)（同样阈值），锁窗口内并发占位
  原子化；**不再有全站锁/裸用户名跨 IP 锁**，攻击者 IP 不能锁死其他人的账号。
  限流是进程内内存态（单 worker 部署；重启清零）。
- 审计 IP：只信代理实际提供的头——Tunnelmole 会覆盖 `X-Real-IP` 并把真实 IP
  追加到 `X-Forwarded-For` 末尾。新逻辑在 tunnel/Host 场景优先 `X-Real-IP`，否则取
  XFF 最后一个合法 IP；**绝不采用客户端可透传的 `CF-Connecting-IP`**；localhost
  直连忽略转发头。否则攻击者可用假 IP 头轮换绕过 IP 限流并伪造审计 IP。
  信任策略按通道区分（控制器用 `SAFETY_REMOTE_PROXY_CHANNEL` 传入）：
  - `tunnelmole`：信 X-Real-IP，否则 XFF 最后一个；不信 CF 头（客户端可透传）。
  - `cloudflare`：只信 Cloudflare 边缘覆盖的 `CF-Connecting-IP`。
  - `localhostrun`：实测它把客户端自带头原样透传，**一个转发头都不信**，退回
    `remote_addr`（共享回环键，安全但限流粒度粗；仅作临时域名用途）。
  - 缺失/未知：一律不信代理头，退回 remote_addr。

## 操作人与审计

- accounts 开启时，`server._actor()` 一律用登录用户的 `display_name`（截断 50），
  不再信请求 JSON 的 reviewer/actor/approved_by/by。覆盖：settings 保存、
  fusion 编辑/回滚、告警 ack/resolve、事件改判/撤销、框选纠错、反馈、promote、
  rollback、inventory。撤销/改判的本次操作人取当前用户；历史记录外键不改。
  accounts 关闭时旧行为保持不变（旧测试/旧本地模式）。
- `audit_r906.install_audit_r906()` 挂 after_request：**已登录**的
  POST/PUT/PATCH/DELETE 记一条（成功/4xx/5xx），从 `g.user` 取 actor，不读 body/query/header，敏感字段
  白名单；request_id、ts、actor、event、method、path、target、status、result、
  summary、ip。追加 only；retention 不删审计。**匿名 401/403 不写自动审计**
  （登录失败/限流等账号事件仍走 accounts 手工 sink），否则匿名 POST 任意路径即可
  无限灌 `audit_log` 并冲掉真实记录。
- 账号手工 sink（登录成功/失败、登出、账号新建/更新/重置、强制下线、改密）与
  自动 hook 互斥去重。`GET /api/audit/recent?after=<id>&limit<=200` 按 id 升序，
  返回 latest_id/has_gap/has_more。GET 不写审计。任何已登录成员可读。
- UI「操作日志」在安全管理分组；初次取最近、后续只带 after，不跳 latest_id，
  5 秒轮询，可暂停；新事件高亮；失败保留旧列表。

## 在线人员

- `AccountStore.list_roster()` / `GET /api/lab_members` 返回所有账号的安全字段：
  `id, username, display_name, role, enabled, created_at, last_seen, online,
  online_devices`。不返回 hash/sid/csrf/session_version/IP。
- `online`/`online_devices` = 账号启用、未撤销、未过期且与当前 `session_version`
  匹配的会话数。`last_seen` 为最新活动时间。
- `/members`（所有已登录成员可看；owner/admin 有 `/accounts` 链接）每 3 秒
  只读轮询上述 API：显示在线/离线、在线端数、最后在线；页面不可见时不轮询。
- 同页有「修改我的密码」表单（当前密码 + 新密码≥12 + 确认），成功后其他端
  立即下线、当前端续期。自己不能通过强制下线 API 下线自己。

## 远程访问通道预设

`GET /api/remote-access/status` 返回 `channels`/`selected_channel`/`channel`；
`POST /api/remote-access/channel {"channel":"..."}` 保存选择（仅 localhost Host +
owner）。设置页 `/remote-access` 有通道卡片。

| id | 说明 |
| --- | --- |
| `tunnelmole`（默认） | 原通道；地址自动含本机公网 IP；稳定与当前相同 |
| `localhostrun` | 系统 ssh `-R 80:127.0.0.1:8011 nokey@localhost.run`；`*.app.lhr.life` 随机域名，不含 IP；免费域名可能轮换、带宽慢 |
| `cloudflare` | 本机 `cloudflared tunnel --url ...`；`*.trycloudflare.com` 不含 IP；本机实测常被 Cloudflare 429 限流，可能启动失败 |

- 运行中保存只改“下次开关使用”的 selection，不立即断开当前隧道；`requires_restart=true`。
- 8011 子进程带 `SAFETY_REMOTE_TUNNEL_CHILD=1`，**不注册** `/remote-access` 与
  `/api/remote-access/*`（否则伪造 Host 可把公网访问当 localhost）；管理只在本机 8000。
- `SAFETY_REMOTE_CHANNEL_CONFIG` 可覆盖配置路径；`LABSCOPE_CLOUDFLARED` 可覆盖二进制路径。

## 已知边界

- 审计是 after_request 的 MVP 通用审计：不与业务写同事务，进程崩溃可能漏记/
  回滚可能多记；不宣称强一致。
- 过期/撤销 sessions 行不会自动清理；单 worker 限流为进程内内存态。
- 无行级并发版本号，两个管理员同时改同一事件时后提交覆盖先提交（操作人各记各）。
- owner 唯一、无转让 API；没有硬删除账号（用停用/移出，保留追溯）。
- Tunnelmole 免费 URL 自动带 IP，自定义 `labscope.xxx` 需要自己的域名/付费命名隧道。

## 验证

2026-12-24 实际命令（`.venv\Scripts\python.exe`）：

```powershell
pytest -q tests/test_accounts_r906.py tests/test_accounts_roles_r906.py `
  tests/test_accounts_admin_page_r906.py tests/test_accounts_sessions_r906.py `
  tests/test_r906_integration.py tests/test_audit_r906.py `
  tests/test_remote_access_r904.py tests/test_remote_access_channels_r906.py
# 98 passed
```

另有 5 个旧 UI 静态断言因新增「操作日志」tab 从 12 个 tab 更新为 13 个；
`tests/test_r2_server_fixes_security_budget.py` 的 closure 检查因 r905 嵌套路由
使用了模块级 flask 引用而恢复。全量先前 4460 passed + 6 个既有旧失败（本轮
1 个计时偶发失败隔离重跑通过）。
