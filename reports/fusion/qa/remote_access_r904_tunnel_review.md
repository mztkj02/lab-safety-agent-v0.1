# LabScope r904 远程访问：Cloudflare Quick Tunnel 上线与稳定性审查

- 审查角色：部署/基础设施审查（r904-tunnel）
- 时间：2026-12-24 01:24（Asia/Shanghai）
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 范围：只读审阅源码、配置元数据、工具帮助和官方文档；仅写本报告。**未修改业务源码，未启动/停止任何服务或隧道，未做真实公网登录验收。**
- 运行时快照：`.venv\Scripts\python.exe` = Python 3.12.14；`D:\XHHinfo\tools\valoboard\bin\cloudflared.exe` = cloudflared 2026.10.7 (built 2026-10-30)。

---

## 0. 结论先行

1. **现在绝不能把隧道指向 8000。** 01:18–01:19 只读探测：旧服务 `GET /api/auth/status` 返回 **404**，而不带任何 cookie 的 `GET /api/status` 返回 **200** 和业务数据；说明 8000 上的旧版**没有加载 remote gate**。先启动新门禁实例再建隧道；最稳妥是让新实例跑 **127.0.0.1:8010**，旧 8000 保持只在本机回环，不碰它。
2. **门禁是“开关型”的，启动参数漏了不会自动拒绝公网，而是直接退回无门禁模式。** `remote_access_r904.py:374-376`：`SAFETY_REMOTE_ACCESS != 1` 时 `install_remote_access()` 直接返回 `False`；只有显式开启后，配置缺失/损坏才抛 `RemoteAccessConfigError` 阻止启动。因此必须在启动后、开隧道前用本机 HTTP 断言门禁已生效，不能只看“进程起来了”。
3. **今天可用的最短安全路径**：配置就绪 → 新门禁实例只绑 `127.0.0.1:8010` → 本机断言 `/api/auth/status`=200 且匿名 `/api/status`=401 → cloudflared 指向 8010 → 取本次随机域名 → 把**精确域名**加入 `SAFETY_ALLOWED_HOSTS` 并重启门禁实例（仍只绑回环）→ 公网未登录=401/302、登录页可开 → 才把链接发出去。**链接和专属密钥分开发。**
4. **Quick Tunnel 不能承诺“白天稳定”。** Cloudflare 官方当前文档明确：无 uptime 保证；每个 Quick Tunnel 最多 200 个在途请求；不支持 SSE；**每次创建 Quick Tunnel 域名都会变**，且建议仅用于测试/开发、生产改用命名 Tunnel。今天可把 Quick Tunnel 当过渡入口；若“稳定性/安全”是硬要求，应并行准备自有 VPS 反向隧道或命名 Tunnel（见 §7）。
5. **隧道换了域名，门禁必须同步换 allowlist 并重启**：`SAFETY_ALLOWED_HOSTS` 在 `create_app` 时读入（`app/server.py:1843-1847`），不支持通配，也没有热更新接口。重启后内存会话清零 → 旧链接失效、用户需用原密钥重新登录；用户可只换链接，不需要换密钥。

---

## 1. 已核实的证据（截至 2026-12-24 01:23 CST）

| 项目 | 观察/证据 | 部署含义 |
|---|---|---|
| 8000 旧服务 | 只读 `GET http://127.0.0.1:8000/api/auth/status` → 404（`{"error":"接口不存在","ok":false}`）；无 cookie `GET /api/status` → 200 且含业务 JSON | **非门禁版本**；不得作为隧道 back-end，也不要用“8080/8000 惯例”带入 |
| 门禁注册顺序 | `app/server.py:1849-1861`：`guard_local_host` 先注册，紧接着 `remote_access_r904.install_remote_access(app, project_root)`；r904 的 `before_request` 在其后 | 所有请求（含 `/login`、`/api/auth/*`）先过 Host/Origin 白名单，再走门禁；`/login` 不在白名单同样 403 |
| 开启条件 | `src/remote_access_r904.py:374-376` | 不设 `SAFETY_REMOTE_ACCESS=1` = 无门禁；启动脚本必须强制写入并复查 |
| 配置读取 | `remote_access_r904.py:380-382`→`load_remote_config`（123-145）：仅当门禁开启时读 `configs/remote_access_r904.json`（或 `SAFETY_REMOTE_ACCESS_CONFIG`），损坏/缺失令 `create_app` 失败 | 已验证配置存在（01:19 后）；失败是 fail-closed，但会让进程起不来，需要提前备好；不要靠运行中的环境变量热加载配置 |
| Cookie / 会话 | `remote_access_r904.py:386-393`：`__Host-labscope_remote`、HttpOnly、Secure（默认 `SAFETY_REMOTE_COOKIE_SECURE` 未设为 0/false/no/off）、SameSite=Lax、Path=/、无 Domain；`:402-406,424-445`：服务端 `sessions` 存在进程内存，空闲 120 分钟、总时长默认 12 小时 | 公网必须 HTTPS；**重启门禁进程 = 所有在线会话失效**，需重新输同一密钥；不要在生产把 Secure 设 0 |
| Host 白名单 | `app/server.py:1843-1847`：`SAFETY_ALLOWED_HOSTS` 逗号分隔、`strip().lower()`；`:1851` 取 `request.host` 冒号前部分；`origin_host.lower() not in allowed_hosts` 精确匹配 | 只需加**裸主机名**（无 scheme/端口/路径）；不支持通配；改后要重启 |
| Origin 检查 | `app/server.py:1852-1856`；`remote_access_r904.py:443-458`：不安全方法优先看 `Origin`，没有再看 `Referer`，都无则拒绝；与 `request.host` 的 host 部分逐字比较 | 加入隧道域名后，浏览器 POST 的 `Origin: https://<随机>.trycloudflare.com` 才能与 Host 对上；**不要**用 `--http-host-header` 把 Host 改成 127.0.0.1，否则 Origin/Host 对不上，登录 POST 会 403 |
| 客户端 IP | `remote_access_r904.py:196-207`：`remote_addr` 是回环时才信 `CF-Connecting-IP`，否则回退 `X-Forwarded-For` 首项 | cloudflared 本机回环入口 → 可取到 CF 给的真实客户端 IP；**不需要**为了取 IP 去开 `ProxyFix` 或改代码 |
| 审计日志 | `remote_access_r904.py:394, 412-419`：`reports/logs/remote_access_r904.log`，记录事件/IP/UA/`sid8`，不记密钥 | `reports/logs/` 已在 `.gitignore:104`；日志不公开、不外发；注意轮转 |
| 配置入库状态 | `.gitignore:122-124` 覆盖 `configs/remote_access_r904.json` 及其 `.*`；`git status` 未列该文件 | 不要把密钥/摘要/session_secret 贴进报告、聊天或提交 |
| 配置文件权限（次要） | 当前 `configs/remote_access_r904.json` 继承 ACL：`Users` 可读、`Authenticated Users` 可修改（父目录继承） | 同机其他本地账号可读 `key_hash`/`session_secret`；建议 ACL 收紧到当前用户+SYSTEM/Administrators（见 §4.4）。Cookie 伪造仍需内存中活跃 `remote_sid`，但不应留这个面 |
| Quick Tunnel 官方限制 | [Quick Tunnels 文档（更新 2026-12-21）](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)：仅测试/开发；无 uptime 保证；最多 200 在途请求，超出回 429；**不支持 SSE**；每次创建主机名都会变 | 不能把 Quick Tunnel 当生产 SLA；不要把 Cloudflare 返回的 429 误判为 LabScope 登录限流 |
| 当前 UI 是否用 SSE | 在本仓库 `ui/`（`index.html` 等）与 `app/server.py`、`src/streaming.py` 未检出 `EventSource`/`text/event-stream`/`stream_with_context`；stream 相关 API 是普通 REST 轮询/取帧 | 现有页面基本不受“不支持 SSE”限制；今后若加 SSE/长连接推送，Quick Tunnel 会断 |
| 生效工具参数 | `cloudflared tunnel --help` 与 `tunnel run --help` 确认存在 `--url`、`--no-autoupdate`、`--metrics`、`--loglevel`、`--logfile`、`--output`、`--http-host-header`；未在帮助中看到 `--protocol`，不要凭空加 | 启动参数只使用本机版本确认可用的选项 |

### 可用性/安全取舍（部署层）

- **共享单密钥 + 公网 URL 是唯一闸门**。URL 本身不是秘密，别把它当第二因素；链接与密钥分开发，密钥只走私聊/当面。设备丢失或转发链接/密钥后：用 `scripts\remote_access_key_r904.py rotate` 轮换密钥并重启门禁（会使全部会话失效），但本审查不建议在白天使用前临时轮换，除非怀疑泄露。
- **登录限流可被用来锁死入口（DoS）**：`remote_access_r904.py:221-267` 的 `LoginLimiter` 是进程内内存；单 IP 5 次失败锁 10 分钟；**全局 20 次失败（5 分钟窗口）锁 15 分钟**。攻击者/误操作连点 20 次即可令所有用户 15 分钟无法登录；重启门禁会清空限流状态但也会清掉所有人的会话。监控 `login_blocked`/`login_failed` 峰值；不要为了“测试 429”在生产用自己的手机 IP 连输错误密钥（会把自己锁 10 分钟并消耗全局配额）。
- **Flask 内置开发服务器**（`src/main.py:428-430`，`cmd_serve` 非 `LABSCOPE_LOCAL_UNLOCK` 分支走 `app.run`）不是面向公网的生产 WSGI 服务器；对今天的小范围使用够用，但不适合长期稳定。若转为长期，建议后续用 Waitress 等 WSGI 服务器承载同一个 `create_app()`（保留同样的启动前门禁断言；本次不改代码）。
- **数据面经过第三方**：手机 → 微信浏览器 → Cloudflare 边缘（TLS 终止）→ 加密 tunnel → 本机 cloudflared → HTTP 回环 Flask。Cloudflare 边缘可见明文 HTTP 内容；实验室图像/报告属于敏感数据时，需确认允许经过第三方；只把该入口给确有必要的人。

---

## 2. 推荐上线顺序与健康检查（先门禁、后暴露；有任何疑问就保持 502/403）

### 2.1 顺序总览

```
[0] 准备前提与配置（配置已在，勿覆盖；设定本机私有环境变量）
        │
[1] 在 127.0.0.1:8010 启动带门禁的新实例（不开隧道）
        │
[2] 本机健康闸门：/api/auth/status=200&enabled=true、匿名 /api/status=401、
    / 匿名 302 /login、/login 200、错误 Host 403       ── 不过就停在这里
        │
[3] cloudflared 指向 http://127.0.0.1:8010 启动（--no-autoupdate --metrics ...）
        │ 等 “Registered tunnel connection” + 127.0.0.1:20241/ready = 200
[4] 从本次新日志解析 https://<本次随机>.trycloudflare.com
        │
[5] 把该精确域名加入 SAFETY_ALLOWED_HOSTS，重启 8010 门禁实例（仍只绑回环）
        │ 再验一次本机门禁（[2] 的 401/200 仍成立）
[6] 公网闸门验收（§6）：匿名 /api/status=401、/ =302→登录页 200、
    /api/auth/status enabled:true、Set-Cookie 带 Secure/HttpOnly/SameSite=Lax
        │ 任一不过：不发链接
[7] 先私聊发链接 + 分开发密钥 → 手机微信内置浏览器实测（蜂窝网络）
        │
[8] 进入守护/监控（§3、§4）；URL 变更后先自动验收，再重新发链接，密钥不变
```

> 为什么在 [5] 要重启一次：随机域名 [4] 之前未知，而 `SAFETY_ALLOWED_HOSTS` 在 `create_app` 时只读一次。这次重启发生在发给用户之前，公网在此期间最多看到 403/502，**始终看不到无门禁内容**。
>
> 另一条同样安全的顺序：先确认 8010 端口**没有监听**，启动 cloudflared 指向空端口 8010 拿到 URL（此时公网 502，没有业务），再用含该 URL 的 allowlist 一次启动门禁。这样初始阶段少重启一次，但绝不能指向已有旧服务的 8000。

### 2.2 前提与启动命令

在**同一个新开的 PowerShell 窗口**里执行（不要写到系统/用户级持久环境变量，避免影响其它测试进程；不要泄漏密钥）：

```powershell
$Root   = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$Python = Join-Path $Root '.venv\Scripts\python.exe'

# 8010 应为空闲；不要使用 8000（当前旧服务无门禁）
Get-NetTCPConnection -State Listen -LocalPort 8010 -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess

$env:SAFETY_REMOTE_ACCESS        = '1'   # 必填；缺了就是无门禁裸跑
$env:SAFETY_REMOTE_COOKIE_SECURE = '1'   # 生产保持 1；别沿用本地测试的 0
$env:SAFETY_ALLOWED_HOSTS        = '127.0.0.1,localhost'  # 拿到随机域名后再追加
Set-Location $Root
& $Python 'src\main.py' serve --port 8010
```

- 默认 `--host 127.0.0.1`（`src/main.py:561`）；**不要** `--host 0.0.0.0`。启动后另开窗口确认：
  `Get-NetTCPConnection -State Listen -LocalPort 8010 | Select-Object LocalAddress,LocalPort,OwningProcess` 应为 `127.0.0.1`。
- `.venv\Scripts\python.exe` 存在（Python 3.12.14）。`python src\main.py serve --port 8000` 的原始命令不带其它参数时会绑定回环；但本方案用 8010。
- 配置此时已存在；`scripts\remote_access_key_r904.py` 的文档字符串写的文件名是 `remote_access_r904.py`，**实际文件名是 `remote_access_key_r904.py`**。本次不要重新 init；若确需在另一台机器初始化：`.venv\Scripts\python.exe scripts\remote_access_key_r904.py init`（已有配置会拒绝覆盖）。脚本默认会把明文密钥打印到控制台一次：不要复制到报告/群聊/日志；`--key-out` 写出的临时明文文件用完应安全删除。

### 2.3 本机闸门检查（在开隧道前执行）

```powershell
curl.exe -sS -i  http://127.0.0.1:8010/api/auth/status
# 期望：HTTP 200；JSON 含 "enabled": true、"authenticated": false

curl.exe -sS -i  http://127.0.0.1:8010/api/status
# 期望：HTTP 401；JSON 含 "error_code": "remote_auth_required"、login_url=/login
# 若这里返回 200（拿到业务数据）→ 绝不允许开隧道，立刻停手排查

curl.exe -sS -o NUL -w "login=%{http_code}`n"   http://127.0.0.1:8010/login
# 期望：200

curl.exe -sS -o NUL -w "root=%{http_code} redirect=%{redirect_url}`n" http://127.0.0.1:8010/
# 期望：302；Location 形如 /login?next=%2F（同主机）

curl.exe -sS -o NUL -w "evil_host=%{http_code}`n" -H "Host: evil.example" http://127.0.0.1:8010/api/auth/status
# 期望：403（Host/Origin 不在允许列表）；证明白名单 guard 生效
```

**注意**：不要在 `http://127.0.0.1:8010` 上做“浏览器登录 → 进入”的最终验收。Cookie 带 `Secure`，真实浏览器/客户端只应通过 `https://` 发送；本地 HTTP 只用来验证“门禁已装载、匿名被拒”。**不要为了本地方便设置 `SAFETY_REMOTE_COOKIE_SECURE=0`**。最终登录验收用 §6 的公网 HTTPS 地址。

### 2.4 启动隧道并加白名单

```powershell
$Cloudflared = 'D:\XHHinfo\tools\valoboard\bin\cloudflared.exe'
& $Cloudflared tunnel --url http://127.0.0.1:8010 `
    --no-autoupdate --loglevel info --metrics 127.0.0.1:20241
```

首次人工启动可用一个可见控制台便于抄 URL；正式守护用 §3 的重定向日志/骨架。等日志出现 `Registered tunnel connection`，且 `curl.exe -sS -o NUL -w "%{http_code}" http://127.0.0.1:20241/ready` 为 200；从日志取得本次 `<随机>.trycloudflare.com`。然后：

```powershell
# 示例：把 <本次随机域名> 替换为真实主机名（裸主机名，无 https://、无路径、无通配）
$TunnelHost = '<本次随机>.trycloudflare.com'
# 在启动门禁的同一 shell 里设置；若门禁由脚本/任务启动，改脚本/任务里的环境再重启
$env:SAFETY_ALLOWED_HOSTS = "127.0.0.1,localhost,$TunnelHost"
# 重启 8010 上的门禁实例（用受控启动方式，不要误杀其他 python 进程）
```

- 重启后立刻重复 §2.3 的 401/200 检查；然后做 §6 公网验收。
- **不要**把 `*.trycloudflare.com`、`trycloudflare.com`、`0.0.0.0`、`localhost:*` 之类写进 allowlist：代码是精确集合匹配，通配无效还会让你误判。
- 不要把 20241（metrics）或 8000（旧服务）写进任何隧道 URL。

---

## 3. cloudflared Quick Tunnel：参数、日志、失效与守护

### 3.1 推荐启动参数（本机 2026.10.7 已核对帮助）

```powershell
& 'D:\XHHinfo\tools\valoboard\bin\cloudflared.exe' tunnel `
    --url http://127.0.0.1:8010 `
    --no-autoupdate `
    --metrics 127.0.0.1:20241 `
    --loglevel info
```

| 参数/做法 | 原因 |
|---|---|
| `--url http://127.0.0.1:8010` | 明确 IPv4 回环，避免 `localhost` 解析到 `::1` 而 Flask 只监听 127.0.0.1；指向已验证门禁实例，不是 8000 |
| `--no-autoupdate` | 避免自动更新重启进程导致 Quick Tunnel 域名丢失、要重发链接；今天固定 2026.10.7 |
| `--metrics 127.0.0.1:20241` | 只绑回环的本机可观测端口，给守护脚本查 `/ready` 和指标；**绝不**经隧道暴露 |
| `--loglevel info`（默认） | 默认 info 足够；帮助明确 **debug 会记录请求 URL、头、cookie**，不得用于本方案 |
| 日志 `--logfile <私有路径>` 或 `Start-Process -RedirectStandardOutput/-RedirectStandardError` | 方便脚本抓取 URL 和排障；日志放 `reports\logs\`（gitignore），不要公开 |
| `--output json`（可选） | 若日志处理需要稳定字段可用；注意 JSON 输出下 URL 仍在 `message` 文本中，正则同样可用。不是必需 |
| **不要** `--http-host-header 127.0.0.1` | 会把 origin 收到的 Host 改成 127.0.0.1，与浏览器的 Origin 隧道域不一致，登录 POST 被 `_origin_ok()` 拒绝（403） |
| **不要** `--loglevel debug`、`--no-tls-verify`（本地是 http，无需）、`--host 0.0.0.0` | 前者泄敏感到日志；后两者无必要/扩大面 |
| 不推荐 `--allowed-mail` 作为今天的必需层 | 2026.10.7 支持（帮助/文档确认），可作 Cloudflare 侧邮箱 OTP 加固，但增加邮箱交互，且不替代应用门禁；而且 OTP 会话会与 Quick Tunnel 生命周期耦合。不是本次单密钥方案所需 |

> 未在本机 `--help` 中找到 `--protocol`，不要照搬旧文章添加。若 QUIC/UDP 7844 网络不通，cloudflared 会自行尝试其它可用传输；实在不通看日志，不要在无验证下乱加旗标。
>
> 另外，Quick Tunnel 仍经过 Cloudflare 边缘代理：上传大视频/大文件或单次执行时间很长的请求可能触发边缘体积/超时限制（具体阈值随套餐与边缘策略变化，本次未核实，不写死）。手机若主要用于看告警、复核和轻量操作影响较小；上线验收时请实测一次典型操作和最重的一次文件上传（如有），记录耗时与失败表现。

### 3.2 日志解析（URL、就绪、错误）

示意日志（实际格式以本版本输出为准，**不要**把示例当固定字面量）：

```text
INF Thank you for trying Cloudflare Tunnel. ...
INF |  Your quick Tunnel has been created! Visit it at ... |
INF |  https://<随机词语>.trycloudflare.com                    |
INF Starting metrics server on 127.0.0.1:20241/metrics
INF Registered tunnel connection connIndex=0 connection=... location=...
```

- **取本次 URL**：只解析**本次进程新生成/清空后的日志**（或本次 `Start-Process` 的新的重定向文件），否则可能读到上次已失效的域名。每次重启使用新的日志文件名（带时间戳）。
- 正则（PowerShell 可直接用）：
  `https://(?!api\.)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.trycloudflare\.com`
  负向前查排除 `api.trycloudflare.com`（注册 API 地址不是入口）；匹配到 `*.trycloudflare.com` 后仍用 `[uri]$url` 取 `.Host` 并确认以 `.trycloudflare.com` 结尾、单级子域。
- **URL 出现不等于可用**：日志的 banner 可能先于连接注册。必须等 `Registered tunnel connection`（出现 `connIndex=...`）且 `http://127.0.0.1:20241/ready` = **200**；再等公网端到端检查通过才写入 `current_url.txt`/发通知。
- 日志可能先到 stderr（默认）也可能在 stdout/文件；两边都读。读正在被写入的文件用重试+ `-ErrorAction SilentlyContinue`。
- `/ready` 是 cloudflared metrics 的本地端点（帮助：`cloudflared tunnel ready` 即“Call `/ready` endpoint and return proper exit code”；metrics 文档确认默认/自定义 metrics 绑定可改）。若 `--metrics` 端口冲突，改用一个已确认空闲的回环端口（同时更新守护脚本），不要让 metrics 绑到 `0.0.0.0`。
- 可查询的本机指标（[Tunnel metrics 文档](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/monitor-tunnels/metrics/)）：`cloudflared_tunnel_ha_connections`（活跃 HA 连接数，>0 才有隧道连接）、`cloudflared_tunnel_timer_retries`、`cloudflared_tunnel_request_errors`、`quic_client_lost_packets` 等；仅本机读取，无需接 Prometheus 全套。
- **不要**开启 debug 日志：官方帮助写明 debug 记录 request URL/method/protocol/content length 以及请求/响应头，可能暴露 cookie/会话。

**常见故障对照**

| 现象（日志/HTTP） | 含义 | 处置 |
|---|---|---|
| 日志有 `Registered tunnel connection`，但公网 `https://<host>/api/auth/status` 返回 502/530/1033 | 隧道在，origin 不在/未起，或 Cloudflare 边缘问题 | 先看本机 `Test-OriginGate`；本地 origin 健康就查 Cloudflare/网络/域名是否本次；不要误重启门禁 |
| 公网返回 403 JSON `Host/Origin 不在允许列表`（连 `/login` 也是） | 新域名没加到 `SAFETY_ALLOWED_HOSTS`，或加后没重启门禁，或写成了通配 | 按精确主机名追加并重启门禁，再查 |
| `/login` 200，但输入密钥后控制台/网络返回 403 `remote_cross_origin_blocked` | `Origin` 与 `request.host` 对不上（如用了 `--http-host-header`）或 WebView 没发 Origin/Referer | 去掉 Host 重写；确认公网域名在 allowlist；用真机微信复测 |
| 公网 `429` 且是 Cloudflare HTML/纯文本 | Quick Tunnel 200 在途请求上限或 Quick Tunnel 创建限频，不是应用登录限流 | 降低并发/重试退避；本地小团队一般远低于 200 |
| 登录接口 `429` + `retry_after_seconds` | 应用自身限流（5 次/IP 或全局 20 次失败） | 等锁过期；看审计日志；不要连点错误密钥 |
| 日志出现 `no more connections active and exiting` / 进程退出/异常码 | 隧道断了且未恢复；Quick Tunnel 旧 URL 作废 | 守护按退避重启进程 → 新 URL → 更新 allowlist + 重启门禁 → 验收 → 只把新链接通知用户 |
| 日志 `Unable to reach the origin service` | 门禁进程崩溃/未监听/端口错 | 重启 8010 门禁（同一 URL 可继续用，若隧道进程没重启）；会话清零需重输密钥 |
| 公网 `GET /api/status` 返回 200 业务数据 | **门禁未生效/指错旧服务**——安全红线 | 立即停隧道（人工），不要发链接；检查 `SAFETY_REMOTE_ACCESS`、端口是否为 8010、`/api/auth/status` 是否 200 |

### 3.3 URL 失效、守护与退避策略

- Quick Tunnel 的 URL 绑定**该 cloudflared 进程**：文档明确“停止 cloudflared 后 URL 停止工作”“每次创建主机名都会变”。**旧 URL 不会因为重启而回来**；不要把旧链接作为长期入口。
- cloudflared 在进程存活期间会自行重连；**不要**在 `/ready` 短暂 503（几秒到几十秒）时立刻杀进程重启——那会丢 URL，导致全员会话失效和重新发链接。建议：连续失败 ≥3 次或持续 ≥30–60 s，才判定隧道需要重启。
- 进程退出（崩溃/断网过久/手动关）后的守护：
  1. 退避重启 cloudflared：`2s → 4s → 8s → 16s → 30s → 60s` 封顶（可加抖动）；避免紧循环轰炸 Cloudflare 注册接口。连续失败多次告警人工，不要无限重启不通知。
  2. 每次新进程启动后从**新日志**解析新 URL；等待 `/ready`=200（超时 45–60 s）。
  3. 新 host ≠ 当前 host → 设 `SAFETY_ALLOWED_HOSTS=127.0.0.1,localhost,<新host>` 并重启 8010 门禁（**仅重启门禁，不动旧 8000**）→ 再验本机门禁 → 等新公网 `/api/auth/status` 200（DNS/边缘生效可能需几秒–几十秒，要重试至 ~60 s，不能一次失败就把新隧道杀掉造成 URL 抖动）。
  4. 验收通过才更新 `current_url.txt` 并通知管理员/发新链接；验收失败不要发布，继续退避重试并告警。
  5. 重启门禁会清空服务端会话 → 用户需用**同一密钥**重新登录；链接若要继续用新 URL。密钥本身不随隧道重启改变（除非主动 rotate）。
  6. 只有 **tunnel 进程退出/持续不健康** 才换 URL；若只是门禁进程挂了、tunnel 仍健康，**重启门禁即可，URL 不变**，不要无故重启 tunnel。
- 防止双实例：守护脚本启动时用命名互斥量（如 `Local\LabScopeR904TunnelGuard`）或已校验的 pidfile，确保只有一个守护；否则两个 cloudflared 会产生两个不同 URL。不要用宽泛的 `Stop-Process -Name python`（会误杀无关 python 任务）；只操作自己 `Start-Process -PassThru` 记录的 PID，且启动前确认 8010 空闲或正是自己的门禁。
- 守护脚本的首版建议只做“启动 + 验收 + 退避 + 通知”，先在人工可见环境演练一次，再考虑 Windows 计划任务常驻。今天若只用可见控制台，必须保持窗口不关、机器不睡眠、不休眠/不注销；若要更稳，用任务计划程序在用户登录/开机时启动（确保任务里也有 `SAFETY_REMOTE_ACCESS=1` 等环境变量）。本次审查不创建/启动任何计划任务或进程。

### 3.4 PowerShell 参考骨架（**未在本次审查中执行**；语法示意）

> 用途：给实现者的最小骨架，演示“先验门禁→单实例→解析本次 URL→换 host 重启门禁→验收→发 URL”。**第一次使用前先在维护窗口演练**；生产化还需补：`/ready` 与公网连续失败监控、日志轮转、清理旧日志、互斥锁、管理员通知实现（只发 URL）、失败告警。骨架里的 `Send-AdminUrl` 是占位，不是可执行函数。

```powershell
$ErrorActionPreference = 'Stop'
$Root        = 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
$Python      = Join-Path $Root '.venv\Scripts\python.exe'
$Cloudflared = 'D:\XHHinfo\tools\valoboard\bin\cloudflared.exe'
$OriginPort  = 8010          # 绝不使用当前未加门禁的 8000
$MetricsPort = 20241
$StateDir    = Join-Path $Root 'reports\logs\r904_remote'
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null

function Get-HttpCode([string]$Url, [int]$TimeoutSec = 8) {
    $out = & curl.exe -sS -o NUL -w '%{http_code}' --max-time $TimeoutSec $Url 2>$null
    if ($LASTEXITCODE -ne 0) { return '000' }
    return ([string]$out).Trim()
}

function Wait-HttpCode([string]$Url, [string]$Expected, [int]$Seconds = 60) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    do {
        if ((Get-HttpCode $Url) -eq $Expected) { return $true }
        Start-Sleep -Milliseconds 1500
    } while ((Get-Date) -lt $deadline)
    return $false
}

function Test-OriginGate {
    return ((Get-HttpCode "http://127.0.0.1:$OriginPort/api/auth/status") -eq '200' -and
            (Get-HttpCode "http://127.0.0.1:$OriginPort/api/status") -eq '401')
}

function Start-Gate([string]$TunnelHost) {
    if ($script:Gate -and -not $script:Gate.HasExited) {
        Stop-Process -Id $script:Gate.Id -Force
        $script:Gate.WaitForExit(5000) | Out-Null
        Start-Sleep -Milliseconds 800
    }
    $env:SAFETY_REMOTE_ACCESS        = '1'
    $env:SAFETY_REMOTE_COOKIE_SECURE = '1'
    $allow = @('127.0.0.1', 'localhost')
    if ($TunnelHost) { $allow += $TunnelHost }
    $env:SAFETY_ALLOWED_HOSTS = ($allow -join ',')
    $stamp  = Get-Date -Format 'yyyyMMdd_HHmmss'
    $outLog = Join-Path $StateDir "gate_$stamp.out.log"
    $errLog = Join-Path $StateDir "gate_$stamp.err.log"
    $script:Gate = Start-Process -FilePath $Python `
        -ArgumentList @('src\main.py', 'serve', '--port', "$OriginPort") `
        -WorkingDirectory $Root -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Milliseconds 500
        if ($script:Gate.HasExited) { throw "门禁实例退出，见 $errLog" }
        if (Test-OriginGate) { return }
    }
    throw "门禁实例 60 s 内未就绪，见 $errLog"
}

function Start-QuickTunnel {
    $stamp  = Get-Date -Format 'yyyyMMdd_HHmmss'
    $cfOut  = Join-Path $StateDir "cf_$stamp.out.log"
    $cfErr  = Join-Path $StateDir "cf_$stamp.err.log"
    $script:Tunnel = Start-Process -FilePath $Cloudflared -ArgumentList @(
        'tunnel', '--url', "http://127.0.0.1:$OriginPort",
        '--no-autoupdate', '--loglevel', 'info',
        '--metrics', "127.0.0.1:$MetricsPort"
    ) -WorkingDirectory $Root -WindowStyle Hidden -PassThru `
      -RedirectStandardOutput $cfOut -RedirectStandardError $cfErr
    $rx = [regex]'https://(?!api\.)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.trycloudflare\.com'
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        if ($script:Tunnel.HasExited) { throw "cloudflared 提前退出，见 $cfErr" }
        foreach ($f in @($cfErr, $cfOut)) {
            if (-not (Test-Path -LiteralPath $f)) { continue }
            $text = Get-Content -LiteralPath $f -Raw -ErrorAction SilentlyContinue
            if ($text) {
                $m = $rx.Match([string]$text)
                if ($m.Success) { return $m.Value }
            }
        }
        Start-Sleep -Milliseconds 300
    }
    throw "45 s 内未解析到 URL，见 $cfErr"
}

$CurrentHost = $null
$script:Gate = $null
$script:Tunnel = $null
$backoff = 2
while ($true) {
    try {
        if (-not (Test-OriginGate)) { Start-Gate $CurrentHost }
        if (-not $script:Tunnel -or $script:Tunnel.HasExited) {
            $newUrl = Start-QuickTunnel
            if (-not (Wait-HttpCode "http://127.0.0.1:$MetricsPort/ready" '200' 45)) { throw 'cloudflared /ready 未就绪' }
            $newHost = ([uri]$newUrl).Host.ToLowerInvariant()
            if ($newHost -ne $CurrentHost) {
                Start-Gate $newHost
                if (-not (Test-OriginGate)) { throw '新 origin 门禁未通过，禁止发布' }
                if (-not (Wait-HttpCode "https://$newHost/api/auth/status" '200' 60)) { throw '公网端到端未就绪' }
                if ((Get-HttpCode "https://$newHost/api/status") -ne '401') { throw '安全红线：公网匿名访问未被拒绝' }
                $CurrentHost = $newHost
                Set-Content -LiteralPath (Join-Path $StateDir 'current_url.txt') -Value $newUrl -Encoding ascii
                # Send-AdminUrl $newUrl   # 需自行实现：只发送 URL；密钥不进入通道/日志
            }
            $backoff = 2
        }
        Start-Sleep -Seconds 10
    } catch {
        Write-Warning ("{0:HH:mm:ss} {1}" -f (Get-Date), $_.Exception.Message)
        if ($script:Tunnel -and -not $script:Tunnel.HasExited) {
            Stop-Process -Id $script:Tunnel.Id -Force
        }
        Start-Sleep -Seconds $backoff
        $backoff = [Math]::Min(60, $backoff * 2)
    }
}
```

实现提醒（骨架之外的必需项）：

- **互斥**：在脚本开头创建 `System.Threading.Mutex($true, 'Local\LabScopeR904TunnelGuard', [ref]$created)`，`$created` 为 false 立即退出，避免双守护/双隧道。
- 骨架 catch 分支会重启隧道；正式版应区分“暂时 `/ready` 抖动”与“持续故障”，避免偶发抖动导致换域名。同时应增加连续 `/ready` 失败/公网失败的周期监控；骨架仅演示主路径。
- `Start-Gate` 使用 `Stop-Process -Force` 会立即结束 Python；若门禁正在写报告/文件，有中断写风险。更稳妥：通过受控方式优雅停止（或选择不影响持久化的时间窗）；至少只操作自己 PID，不按名称杀进程。
- 所有日志路径（`reports\logs\r904_remote\`）在 `reports/logs/` 下已被 gitignore；需按天/大小清理，旧日志同样可能含 URL/IP/UA，不外发。
- 自动通知/定时任务属于运维自动化，落地时走专门的自动化会话/现有授权通道；本次审查没有创建任何任务或发送通知。

---

## 4. 掉线/换 URL 的监控与重新发链接

### 4.1 分层监控（全部只读本机/公网端点，不带密钥）

| 层 | 检查 | 期望 | 失败时含义/动作 |
|---|---|---|---|
| 门禁进程 | `GET http://127.0.0.1:8010/api/auth/status` | 200，`enabled:true` | 404/连不上 → 门禁没起/指错旧服务 → 重启 8010 门禁；**别重启隧道，URL 不变** |
| 安全不变量（本机） | `GET http://127.0.0.1:8010/api/status` 匿名 | 200 **仅表示已 401**：实际断言 401 + `remote_auth_required` | 200 业务 → 门禁未生效，立即排查/停暴露 |
| 隧道连通 | `GET http://127.0.0.1:20241/ready` | 200 | 503/超时：先观察 30–60 s；持续失败才重启 cloudflared（会换 URL） |
| 公网端到端 | `GET https://<当前host>/api/auth/status` | 200 JSON `enabled:true,authenticated:false` | 530/502/000 → 边缘/隧道/源站；结合本机两项定位。**不发送任何 cookie/密钥** |
| 公网安全不变量 | 匿名 `GET https://<当前host>/api/status` | 401 `remote_auth_required` | **绝不是 200**；若 200 立刻撤下链接并人工停隧道 |
| 公网登录页 | `GET https://<当前host>/login` | 200 且包含“专属密钥”；证书有效 | 异常 → 按 §3.2 对照表 |
| 审计/限流 | `reports/logs/remote_access_r904.log` | 关注 `login_blocked`/`login_failed` 突增；不要打印密钥 | 可能被扫描/误输；全局锁时等待，不要狂试 |
| 资源 | 磁盘、内存、Windows 网络、睡眠状态 | 有空间/不休眠/网络在线 | 日志轮转；白天保持接通电源、不休眠 |

> 监控请求本身不要触发登录接口，避免贡献失败计数；`/api/auth/status` 是公开且只读。Load 不要过密（例如 15–30 s 一次；本机 `/ready` 可更频）。若公网探测返回 TLS/企业网络拦截页，视为失败；不要用 `curl -k` 绕过证书验收。

### 4.2 URL 变更后的处理与“重新发链接”

**触发条件**：cloudflared 进程退出（崩溃/人工重启/主机重启）、或持续不健康由守护重建进程。**不是**每次网络抖动都重发。

1. 守护按 §3.3 重启 cloudflared，解析**新日志**的新 URL；旧 URL 直接视为失效。
2. 更新 `SAFETY_ALLOWED_HOSTS`（只保留 localhost + 新主机名）→ 重启 8010 门禁 → 复验本机门禁 → 重试公网 `/api/auth/status` 200 且匿名 `/api/status` 401。
3. 验收通过后原子更新私有状态文件（例如 `reports\logs\r904_remote\current_url.txt`，只放 URL，不放密钥；同目录日志不外发），导出当前 `host` 供人工/既定管理员通知通道使用。
4. **重新发链接（人工确认后）**：只把**新 URL** 发给实际使用者，密钥不重发也不随链接出现；说明旧链接作废，密钥不变。
   - 推荐消息：`LabScope 远程入口换新链接了：<新链接> 。专属密钥不变，仍用之前单独发给你的那一串；旧链接已失效，请用新链接重开。`（不要在同一群/同一条公开消息里附密钥）
   - 只给确实需要的人；不要把 URL 放在公开群、论坛、工单或可被搜索的页面。URL 是敏感入口，虽然只有密钥能解锁。
5. 若只是 8010 门禁重启（隧道 URL 未变）：**不用重发链接**；可以告知用户“服务重启过，请刷新并重新输入原密钥”（会话在内存里丢了）。
6. 密钥轮换（怀疑泄露）才需要重发密钥：用真实脚本 `scripts\remote_access_key_r904.py rotate`（当前配置会拒绝 `init` 覆盖）并重启门禁；密钥与链接分开渠道发。轮换会让所有现有会话失效。

### 4.3 监控脚本的告警质量

- 区分：`TUNNEL_DOWN`（cloudflared 退出/`/ready` 持续不健康）、`ORIGIN_DOWN`（门禁挂，URL 有效）、`HOST_NOT_ALLOWED`（新域名没同步/没重启）、`AUTH_BYPASS_ALARM`（公网匿名 `/api/status` 非 401；最高优先级）、`LOGIN_LOCKOUT`（应用 429 限流）。
- 告警内容只含状态、时间、URL（URL 视为敏感，仅发管理员）；**绝不含 Cookie、密钥、session_secret、完整请求头**。
- 告警限频/去重：同一 URL 只在域名变化时发“新链接”；重复失败每 15–30 分钟升级一次，不要每分钟轰炸。
- 不要用 agent 自己的会话轮询来监控；落地为运维脚本/计划任务时按其归属规则另办。

### 4.4 上线前后的最低加固补丁（不阻塞今天，但建议很快做）

- 收紧 `configs\remote_access_r904.json` ACL（避免继承的 Users/Authenticated Users 权限）：在验证当前用户确有读写权限的前提下，备份当前 ACL，再禁用继承并只授予当前用户、SYSTEM、Administrators；不要让服务账户失去读取。仅改 ACL 不是改业务源码。
- 运行门禁的终端/任务，其 stdout/stderr 日志也可能被本机其他用户读取（继承 ACL）；放到受控日志目录并轮转，日志里不要出现密钥（启动脚本本身不要 echo 密钥）。
- 不要让旧的 8000 无门禁实例被当成“备用链接”；如果白天需要释放 8000，单独计划：先停旧服务→确认端口无监听→用带同样环境变量的门禁实例占 8000→复查本机门禁，再进行任何指向 8000 的隧道改动。**未完成这套步骤前，隧道永远只指 8010。**
- 机器睡眠/锁屏：今天白天保持插电、电源计划“接通电源时从不睡眠”（修改电源计划属于系统设置，需用户授权后自行执行；本审查未改）；屏幕可关但系统不能睡眠/休眠。若用笔记本合盖策略设为“不采取操作”。保持 Wi-Fi/有线稳定，校园网认证掉线后需重新认证。关闭可能自动重启电脑的 Windows Update 安装（按用户策略操作）。

---

## 5. Host / Origin 与 Cloudflare 头在 Quick Tunnel 下的注意点

1. **Host 必须原样是隧道域名**：cloudflared 默认（未指定 `httpHostHeader` / `--http-host-header`）会把浏览器的 `Host: <随机>.trycloudflare.com` 转发给 127.0.0.1:8010。`guard_local_host` 只取 `request.host` 的 hostname 部分，与 `SAFETY_ALLOWED_HOSTS` 精确比较，因此必须把这个随机域名原样（小写、裸主机名）加入。**不要**用 `--http-host-header` 改成 127.0.0.1/localhost：那样 Host 能过（localhost 在列表），但浏览器 `Origin: https://<随机>.trycloudflare.com` 对不上，POST 登录/写操作会 403。也不要试图改端口或路径；Flask 看到的是白名单中的纯主机名。
2. **`Origin`/`Referer` 同域即可，但不带就拒绝**：浏览器从 `https://<随机>.trycloudflare.com/login` 发 `fetch('/api/auth/login', {method:'POST'})` 时，现代微信 WebView 通常带 `Origin: https://<随机>.trycloudflare.com`。`remote_access_r904.py:443-458` 只比较主机名（不比较 scheme/端口）；没有 Origin 时回退 Referer；**两者都没有 → 403**。部分 WebView 隐私设置/企业代理可能剥离这两个头，导致“登录页能打开但提交报跨站拒绝”。真机微信验收必做；若确实缺失，不要削弱 Origin 检查，应换可控的浏览器/网络环境；这是安全设计而非 bug。
3. **Cloudflare 追加的请求头不应替代应用门禁**：`CF-Connecting-IP` 仅当 Flask 的 `remote_addr` 是 127.0.0.1/::1 时用于限流 key（`remote_access_r904.py:196-207`）；cloudflared 本地回环转发时可用。`X-Forwarded-For`/`X-Forwarded-Proto`、`CF-Ray`、`CF-Visitor`、`Server: cloudflare` 等是边缘/代理元数据，**不是认证**。不要用 `CF-Access-Authenticated-User-Email` 之类未配置 Access 的头做授权判断；当前代码也没有这么做。不要为了代理头启用 `ProxyFix`（可能让应用信任客户端可伪造的头；目前相对跳转/显式 Secure cookie 不需要它）。
4. **Cookie 在边缘/本地不依赖 `request.is_secure`**：本地 Flask 到 cloudflared 是 http，但模块显式设 `SESSION_COOKIE_SECURE=True`（默认）；浏览器侧是 HTTPS `https://<随机>.trycloudflare.com`，`__Host-` 前缀要求 Secure+Path=/+无 Domain，代码满足。**必须用 HTTPS 验收 cookie 回传**；不要用 `SAFETY_REMOTE_COOKIE_SECURE=0` 图方便。若浏览器/WebView 不保存 Cookie（极少数内置浏览器隐私模式），表现为登录 200 后访问仍 302/401；换系统浏览器或检查微信设置，不要关闭 Secure。
5. **Cloudflare 侧的安全响应头会保留**：`remote_security_headers` 给登录页/接口加 `X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: same-origin`、`X-Robots-Tag: noindex, nofollow, noarchive`、`Strict-Transport-Security: max-age=86400`、`Cache-Control: no-store`（login/auth/`/`/api`）。Cloudflare 可能额外附加 `cf-ray`、`server` 等，`Set-Cookie` 属于应保留的头；验收时看最终响应即可。HSTS `max-age` 仅 86400 且没有 `includeSubDomains`/`preload`，对这个随机临时域名够用；不能弥补认证缺陷。
6. **Quick Tunnel 不提供你可配置的 WAF/Bot 防护/访问策略**（没有 Cloudflare 账号/zone 可配）；因此 WAF、IP 白名单、封禁国家/ASN、Bot Fight 等都不可依赖。唯一访问控制是 LabScope 门禁 + 密钥 + 限流 + 最小分发 URL。任何 Cloudflare 的挑战页/限流（429）都可能挡在真实用户前面；真机微信需要实测。
7. **不要经同一个 Quick Tunnel 暴露其它本机服务**：只指向 8010 门禁这一个端口。不要加端口转发、不要把 metrics 20241 或旧 8000 映射到隧道；一个 cloudflared 进程只服务一个 URL → 8010。
8. **Cloudflare 边缘可见明文**：TLS 在 Cloudflare 终止，tunnel 内到本机再由 cloudflared 用 HTTP 回环发；属于可接受的中转设计但需知情。不要在该入口传超出授权范围的数据；不外发密钥。

---

## 6. 上线验收 Checklist（逐项记录时间/结果；全部过才发链接）

> 变量：`$TunnelHost` = 本次真实随机域名；`$BASE = "https://$TunnelHost"`。不要用 `$Host` 作变量名（PowerShell 自动变量，只读）。把临时输出写到 `$env:TEMP` 而非仓库；Cookie jar 用完删除。**不要执行会包含真实密钥的命令回显/历史**；下面登录用 SecureString + stdin。

### A. 基础设施与门禁（发链接前）

- [ ] `cloudflared.exe --version` 为 `2026.10.7`（或明确已验证的固定版本）；`--no-autoupdate` 生效。
- [ ] 8010 是带门禁的新实例且**仅监听 127.0.0.1**；8000 旧服务没有被指向。`Get-NetTCPConnection -State Listen -LocalPort 8010,8000 | Select LocalAddress,LocalPort,OwningProcess`（只读）。
- [ ] 本机 `GET http://127.0.0.1:8010/api/auth/status` → 200 `"enabled":true`；本机匿名 `/api/status` → 401 `error_code=remote_auth_required`。
- [ ] 本机 `/login` → 200；本机 `/` 匿名 → 302 到 `/login?next=%2F`；带 `Host: evil.example` → 403。
- [ ] `SAFETY_ALLOWED_HOSTS` 只含 `127.0.0.1,localhost,<本次TunnelHost>`（无通配/无 scheme/无端口），且设置后门禁已重启。
- [ ] `reports\logs\remote_access_r904.log` 出现本次 `service_ready`（启动时记录）；不包含密钥。
- [ ] 隧道日志显示本次 URL + `Registered tunnel connection`；`http://127.0.0.1:20241/ready`=200；`--loglevel` 不是 debug。

### B. 公网未登录（不携带 cookie，必要时用全新 `curl.exe`）

```powershell
$TunnelHost = '<本次随机>.trycloudflare.com'
$BASE = "https://$TunnelHost"

# 1) 安全红线：匿名访问受保护业务 API 必须 401
curl.exe -sS -i "$BASE/api/status"

# 2) 公开状态端点：200，enabled true，authenticated false
curl.exe -sS -i "$BASE/api/auth/status"

# 3) 根路径匿名访问：302 到 login
curl.exe -sS -o NUL -w "root=%{http_code} redirect=%{redirect_url}`n" "$BASE/"

# 4) 登录页：200；TLS 校验路径验证（不要加 -k）
curl.exe -sS -o NUL -w "login=%{http_code} tls_verify=%{ssl_verify_result}`n" "$BASE/login"

# 5) 关键响应头（登录页；输出到屏幕或临时文件）
curl.exe -sS -D - -o NUL "$BASE/login" | Select-String -Pattern 'HTTP/|cache-control|strict-transport-security|x-frame-options|x-content-type-options|referrer-policy|x-robots-tag'
```

- [ ] 1) 为 **401** + `remote_auth_required`（不是 200 业务；也不是 403/302）；**这是上线前最高优先级断言**。
- [ ] 2) 为 **200**，`"enabled":true`、`"authenticated":false`。
- [ ] 3) 为 **302**，跳转到同域 `/login?next=%2F`（或编码后的等价路径）。
- [ ] 4) 为 **200**、`ssl_verify_result=0`（不使用 `-k`）；页面含“专属密钥”“LabScope”。
- [ ] 5) 登录页包含 `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: same-origin`、`X-Robots-Tag: noindex, nofollow, noarchive`、`Strict-Transport-Security: max-age=86400`。Cloudflare 额外头（`cf-ray`/`server: cloudflare` 等）不视为问题；缺少应用安全头要查明。
- [ ] 公开 `/robots.txt` 200 且 `Disallow: /`；`/favicon.ico` 204（或预期行为）；**不要**公开列目录/日志。
- [ ] 公网响应中没有 `X-Powered-By`/详细 traceback/配置内容（按需检查，敏感文件版本信息越少越好）。

### C. 公网登录与 Cookie（使用新的 Cookie jar；只做必要次数）

```powershell
$jar = Join-Path $env:TEMP 'labscope_r904_cookies.txt'
if (Test-Path -LiteralPath $jar) { Remove-Item -LiteralPath $jar -Force }

$sec  = Read-Host -AsSecureString '专属密钥（输入不显示）'
$key  = [System.Net.NetworkCredential]::new('', $sec).Password   # 仅当前进程内存
$body = @{ key = $key; next = '/' } | ConvertTo-Json -Compress

# 登录：Origin 必须是隧道域；密钥从 stdin 进，不出现在命令行/历史
$body | curl.exe -sS -D "$env:TEMP\labscope_r904_login_headers.txt" -c $jar `
    -H "Origin: $BASE" -H 'Content-Type: application/json' `
    --data-binary '@-' "$BASE/api/auth/login"

Remove-Variable key, body, sec

# 验证：之后不带密钥，只带 cookie jar
curl.exe -sS -b $jar "$BASE/api/auth/status"
curl.exe -sS -b $jar -o NUL -w "authed_api_status=%{http_code}`n" "$BASE/api/status"
curl.exe -sS -b $jar -o NUL -w "authed_root=%{http_code}`n" "$BASE/"
curl.exe -sS -b $jar -o NUL -w "config_probe=%{http_code}`n" "$BASE/configs/remote_access_r904.json"
```

- [ ] 登录响应 HTTP **200** `{"ok":true,"next":"/"}`；检查 `$env:TEMP\labscope_r904_login_headers.txt`：`Set-Cookie: __Host-labscope_remote=...; ...` 必须包含 **Secure、HttpOnly、Path=/、SameSite=Lax**，**不能**有 `Domain=`（`__Host-` 要求），且 cookie 名正确；不记录/外传 cookie 值。
- [ ] 带 jar `/api/auth/status` → `"authenticated":true`。
- [ ] 带 jar `/api/status` → **200**；带 jar `/` → **200**，为现有 LabScope 页面（不是登录页回显）。
- [ ] 带 jar 访问 `/configs/remote_access_r904.json` → **404/403（非 200）**，证明配置未被静态路由泄漏；其它非公开路径同理。
- [ ] 错误密钥一次（**只测一次；不要连点 5 次**）：`401` + `invalid_key`；审计日志出现 `login_failed`，不含密钥明文。不要为验证 429 把测试 IP 锁住；限流由单元测试/审阅确认即可。
- [ ] 带 jar 发**无 Origin/Referer 的 POST**（如 `/api/auth/logout`）→ **403** `remote_cross_origin_blocked`（说明严格 Origin 生效）；不要用会改变业务数据的 POST 做测试。
- [ ] 带 jar 发 `Origin: https://evil.example` 的 POST → **403**（Host/Origin 白名单拦截）；可用 `/api/auth/logout` 作为无副作用探测。
- [ ] 带 jar 且带正确 `Origin: $BASE` 的 `POST /api/auth/logout` → 200 `ok:true`；随后同一 jar 访问 `/api/status` → **401**（登出生效）。
- [ ] 本地 `curl.exe -sS -o NUL -w "evil_host=%{http_code}`n" -H "Host: evil.example" http://127.0.0.1:8010/api/auth/status` → **403**。
- [ ] 确认登录成功/失败时 `reports\logs\remote_access_r904.log` 有 `login_success`/`login_failed` 且**无**密钥；审计中 IP 是 `CF-Connecting-IP` 的实际手机出口（不是 127.0.0.1，除非你在本机）。

### D. 手机微信内置浏览器实测（必须真机；最终验收）

- [ ] 手机关 Wi-Fi 用蜂窝网络（另用不同运营商更佳）→ 微信内置浏览器打开**新链接** → 看到 LabScope 登录页（不是 Cloudflare 错误页、不是原始 403 JSON）。
- [ ] 粘贴密钥（可点显示核对，但避免截图/录屏泄露）→ 提交 → 进入现有 LabScope 页面，主要 API/静态资源加载正常，页面不是空白或仅部分加载。
- [ ] 刷新/重新打开同链接 → Cookie 生效，无需重输；关掉微信页面再进仍可进。
- [ ] 手机上点开一次退出/或等待空闲（默认 120 分钟空闲、12 小时总时长）→ 再次访问需重新输同一密钥（预期行为）。
- [ ] 手机锁屏/微信切后台 1–2 分钟再回来：能继续或重开即可；记录任何异常（这不是掉线证据）。
- [ ] 在手机/另一终端用旧链接确认不可用（旧域名失效）再发新链接。
- [ ] 只让实际使用者知道链接和密钥；不要在群聊中公布密钥。

### E. 失效/应急演练（上线前 5–10 分钟就能做）

- [ ] 人为切一次本机网络/WiFi 短暂断开：cloudflared 若能自愈且 URL 不变，用户无需换链接（仅记录）；若进程退出换了 URL，按 §4 走新域名 + 重启门禁 + 重新发链接流程。
- [ ] 确认守护/值班人知道：**点错了 5 次/全局锁 15 分钟时不要慌、不要重启 tunnel 换 URL**；等锁定过期或按审计处置。
- [ ] 明确“立刻下线”操作：关闭 cloudflared（或防火墙拦进程）→ 公网立即失效；旧 8000 仍只在本机。该操作需由获授权的操作者在白天需要时执行，本次审查未执行。

---

## 7. 更稳的备选（不依赖第三方隧道账号的前提）

| 方案 | 是否需要第三方账号 | 稳定性/适用性 | 建议 |
|---|---|---|---|
| **Cloudflare Quick Tunnel**（本方案） | 否（不需 Cloudflare 账号/域名） | 临时 URL，无 SLA；进程重启换域名；不支持 SSE；200 并发；中国大陆到 Cloudflare 边缘的链路质量需实测；无 WAF | **今天的临时入口可用**，配守护+重新发链接；不要当长期生产入口 |
| Cloudflare Named Tunnel + 自有域名（可加 Access） | 需要 Cloudflare 账号 + 域名（DNS 托管） | 域名稳定、可多副本、可加 Access/策略、有生产级能力；但仍有第三方依赖与配置成本 | 若已有 Cloudflare 账号+域名，今天优先于 Quick Tunnel；可保留现有 LabScope 密钥/门禁，不必上 Access（若上 Access 注意别与单密钥流程冲突） |
| **自有公网 VPS + 反向隧道**：frp / rathole 等，本机主动连 VPS 的 127.0.0.1:8010；VPS 上 Caddy/Nginx 终止 TLS（Let's Encrypt 域名或受信任证书） | 不需要 Cloudflare/ngrok 等隧道 SaaS 账号；但需要自己控制一台有公网 IP 的服务器和域名（本质上是自管基础设施；VPS 供应商账号/备案/域名另行合规） | **最可控的长期稳方案**：固定域名、可重连、可监控、可加 VPS 防火墙/WAF/限速；手机微信只需打开普通 HTTPS 链接，无需装 VPN。成本是运维和一台服务器 | 若要求“稳定+安全”且能拿到公网 VPS，建议今天并行搭这个，Quick Tunnel 仅作过渡；cloudflared 可退役。务必只让 VPS 反代到经 frp/rathole 的 8010，不要让 VPS 直连你内网其它端口 |
| 自建 VPN（WireGuard/OpenVPN 等）+ 内网访问 | 不依赖隧道 SaaS；需要公网入口/VPN 服务器 | 加密强，但手机需装 VPN 客户端/导入配置，**无法满足“手机微信内置浏览器直接点链接就进”**；依赖客户端常驻 | 管理员排障/高敏场景可选；不适合非技术使用者日常微信访问 |
| 校园网/单位内网/VPN 内直接访问自建 HTTPS 反代 | 若已有公网 IPv4/IPv6 或单位 SSO/VPN 基础，不需新账号 | 若仅内网/必须 VPN，则不满足“手机随时随地微信打开”；若单位提供公网 IP/域名，可省云主机 | 询问单位网络管理员是否可提供固定公网入口/反向代理/证书；很多校园网 NAT 入站受限 |
| 纯局域网 IP 直接访问（自签 HTTPS） | 不需第三方账号 | 只能同 Wi-Fi、需处理自签证书/手机安全提示；外网完全不可用，不满足远程访问 | 仅作本地备用/测试，不作为远程方案 |
| ngrok / localhost.run / serveo / pinggy 等其它隧道 | 多数需账号或更弱保障 | 与 Quick Tunnel 同类：无保证/可能随机 URL/限制多/更不适合敏感数据 | 不建议今天为此多引一个第三方；无账号版更不适合真实实验室数据 |

**取舍建议（结合用户要求）**

- 如果“今天白天前能用”是硬期限：Quick Tunnel + 门禁 8010 是**能最快落地且可把门禁做对**的方案；前提是接受“掉线要换链接+重输密钥”的运维成本，并由值班者监控。请把 §2 的顺序和 §6 B 的匿名 401 作为不可跳过的闸门。
- 如果“连接稳定性与安全性非常重要”是长期要求：**不要把 Quick Tunnel 当最终答案**。今天先上 Quick Tunnel 的同时，尽快切到“自有公网 VPS + frp/rathole + Caddy/Nginx TLS + 固定域名”，或（有账号/域名时）Cloudflare Named Tunnel。两者都能保留 LabScope 的 r904 门禁/密钥作为应用层认证，手机微信仍是普通 HTTPS 链接；前者不依赖 Cloudflare 等隧道账号，长期最可控。
- 不要为了稳定性频繁自动重启或换 URL；稳定的关键一是固定域名入口，二是服务进程/机器不休眠不掉网，三是把“门禁重启导致会话丢失”和“URL 变化需重发链接”明示给用户，减少“反复打不开→乱试密钥→触发锁定”的次生故障。

---

## 8. 待用户/负责人拍板/执行的事项

1. 是否接受今天临时使用 Quick Tunnel（无 SLA、URL 会变）；如不接受，是否已有可用 Cloudflare 账号+域名或自管公网 VPS 可在今天上午前搭好固定入口。
2. 由谁首发链接与密钥、用哪个仅私聊渠道发送；由谁值班处理掉线/重新发链接/全局限流。
3. 今天主机由谁保证：插电、不休眠、不锁到断网、校园网认证保持、Windows 不自动重启更新。
4. 请操作者按 §2 启动门禁新实例与隧道；本报告**没有**启动任何进程、没有改配置 ACL/源码/服务设置。请把真实公网验收结果（§6）与审计日志事件作为上线放行依据。

---

## 附：引用与本地证据

- Cloudflare [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)（页面更新 2026-12-21）：Quick Tunnels 仅供测试/开发、无 uptime 保证、200 在途请求、不支持 SSE、每次主机名变化；production 用 named Tunnel。
- Cloudflare [Tunnel metrics](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/monitor-tunnels/metrics/)：metrics 默认可到 `127.0.0.1:<port>/metrics`，可用 `--metrics` 指定回环地址；`cloudflared tunnel ready` 调 `/ready`。
- Cloudflare [Origin parameters](https://developers.cloudflare.com/tunnel/reference/origin-parameters/)：`httpHostHeader` 为空默认不覆盖 Host；设置它会改 origin 收到的 Host（本方案禁用）。
- 本机 `cloudflared.exe --help` / `tunnel --help` / `tunnel run --help`（2026.10.7）：确认 `--url`、`--no-autoupdate`、`--metrics`、`--loglevel`、`--logfile`、`--output`、`--http-host-header`；`--protocol` 未出现在帮助中。
- 本地证据（只读）：`app/server.py:1843-1861`、`src/remote_access_r904.py:49-61,123-145,159-161,196-207,221-267,374-393,402-409,424-445,467-505,524-580`；`.gitignore:104,122-124`；01:18–01:19 CST 对 8000 的本机 HTTP 探测结果（旧服务无门禁）。
- 本报告仅建议；实际启动/停止、发链接、轮换密钥、改 ACL/计划任务均未在本审查中执行。
