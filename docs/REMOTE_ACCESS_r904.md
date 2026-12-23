# 远程访问 r904：单专属密钥 + 公网 HTTPS 加密隧道

> 默认关闭（不设 `SAFETY_REMOTE_ACCESS=1` 时，路由、cookie、行为与本机版完全一致）。
> 本文记录 2026-12-24 的当天可用实现：**LabScope 自己的登录页 → 输入唯一专属密钥 → 进入完整 LabScope 界面**。

## 它做什么

- 把本机只监听回环的 LabScope 经公网 HTTPS 隧道暴露为链接（不占用公网 IP、不做路由器端口映射）。**本次实测**：Cloudflare quick tunnel 申请返回 429（error code 1015）用不了，实际用 **Tunnelmole 2.4.4**（`pnpm dlx tunnelmole`）成功拿到 `https://*.tunnelmole.net`；cloudflared 的步骤仍列作备选。门禁跑在 **8011**，原 8000 旧实例仍只在本机回环，隧道未指向它。
- 没登录时，所有人只看到自包含的 LabScope 风格解锁页（`/login`），**看不到原界面、图片、报告或任何 API 数据**。
- 输入唯一专属密钥后，设置会话 cookie，回到原来的页面（支持 `next` 深链接，例如 `/api/events?x=1` 这种站内路径）。
- 只开放一个专属密钥，不做多用户、注册、账号体系。

## 启动方式

```powershell
# 1. 生成配置；明文 key 只显示一次（或写临时 --key-out 文件，勿入库）
.venv\Scripts\python.exe scripts\remote_access_key_r904.py init
#    -> configs/remote_access_r904.json（已 gitignore；只存 PBKDF2 摘要）

# 2a. 备选：cloudflared quick tunnel（能拿到才有用；今天返回 429）
D:\XHHinfo\tools\valoboard\bin\cloudflared.exe tunnel --url http://127.0.0.1:8000 --protocol http2 --no-autoupdate

# 2b. 本次实际可用：bundled node 跑 Tunnelmole（输出 https://xxx.tunnelmole.net）
$env:PATH = 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin;' + $env:PATH
node 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\pnpm\bin\pnpm.cjs' dlx tunnelmole 8011

# 3. 起远控版 LabScope（把 <tunnel-host> 换成上一步的域名；本次跑 8011）
$env:SAFETY_REMOTE_ACCESS = '1'
$env:SAFETY_ALLOWED_HOSTS = '127.0.0.1,localhost,<tunnel-host>'
$env:SAFETY_REMOTE_PUBLIC_ORIGIN = 'https://<tunnel-host>'
.venv\Scripts\python.exe src\main.py serve --port 8011
```

可选环境变量：

| 变量 | 默认 | 说明 |
|---|---|---|
| `SAFETY_REMOTE_ACCESS` | 关 | 只有 `1/true/yes/on` 才启用远程门 |
| `SAFETY_REMOTE_ACCESS_CONFIG` | `configs/remote_access_r904.json` | 配置路径 |
| `SAFETY_REMOTE_COOKIE_SECURE` | `1` | 真实 HTTPS 必须为 1；本机 HTTP 单测才设 0 |
| `SAFETY_REMOTE_LOGIN_DELAY_S` | `0.6` | 失败后的延迟（测试时设 0） |
| `SAFETY_ALLOWED_HOSTS` | `127.0.0.1,localhost` | **必须**加入当前隧道域名，否则 403（Host/Origin guard） |
| `SAFETY_REMOTE_PUBLIC_ORIGIN` | 空 | 经 HTTPS 隧道时必须设为 `https://<tunnel-host>`（完整 scheme+host+port 精确同源；否则 TLS 在反代终止时 `request.scheme=http` 与浏览器 https Origin 不符 → 403） |

换密钥：`scripts\remote_access_key_r904.py rotate`。**配置只在启动时读取：运行中的服务要重启后才读新配置；重启后旧 key 与旧会话才失效。**
**注意**：quick tunnel 的域名是随机的；每次重启隧道都会换 URL，需更新 `SAFETY_ALLOWED_HOSTS`、`SAFETY_REMOTE_PUBLIC_ORIGIN` 并重发链接。**会话存在进程内**，服务重启后旧 cookie 全部失效，重新输入密钥即可。

## 安全设计（默认主链）

- **全站认证**：除 `/login`、`/api/auth/login`、`/api/auth/status`、`/robots.txt`、`/favicon.ico` 外，所有页面与 `/api/*` 都要会话。未登录页面 302 `/login?next=`，未登录 API 401 JSON `remote_auth_required`。静态 `/<path:filename>` 也被这个 guard 拦住。
- **密钥**：`secrets.token_urlsafe(32)`（43 字符，约 256 bit）；配置只存 PBKDF2-HMAC-SHA256（600,000 次 + 16 字节随机 salt），比较用 `hmac.compare_digest`；明文只在生成时给管理员。
- **会话**：Flask 签名 cookie（`SECRET_KEY` 为配置里独立的 64 hex 会话密钥）+ 进程内 `sid → {iat,exp}` 登记表；`__Host-labscope_remote` 前缀 + `Secure` + `HttpOnly` + `SameSite=Lax` + `Path=/`；**12 小时绝对过期、不做滑动续期**（后台 15 秒轮询不会刷新有效期）；登出删除 sid（被偷的旧 cookie 重放也失效）；换 key 并重启后旧会话失效。
- **CSRF**：cookie 是 SameSite=Lax；所有写方法（含登录/登出）要求 `Origin` 或 `Referer` 与当前 origin 精确同源（协议 + host + port；隧道部署用 `SAFETY_REMOTE_PUBLIC_ORIGIN` 显式指定），都没有就 403。浏览器标为 `Sec-Fetch-Site: cross-site` 的 `/api/*` GET 也拒绝（防顶层导航触发旧 GET 路由的副作用）。
- **登录限流**：每 IP 600 秒内 5 次失败 → 锁 10 分钟；全局 300 秒内 20 次失败 → 锁 15 分钟；失败响应延迟 0.6 秒；锁定期即使密钥正确也 429。**同一时刻只允许一个 PBKDF2 校验（并发请求立即 429 login_busy）**，限流 check 与 fail 在同一串行区里，避免先 check 后计数竞态。登录 body 最多读 16 KB+1 字节（无论 Content-Length 在不在）。
- **IP 来源**：只有请求来自本机回环（cloudflared/tunnelmole 客户端）时才用 `CF-Connecting-IP`，其次 `X-Forwarded-For` 第一项，否则 `remote_addr`；公网直连不能伪造该头换 IP，单 IP 失效时还有全局锁。
- **审计**：`reports/logs/remote_access_r904.log`（JSONL）记 login_success/login_failed/logout，含 UTC 时间、IP、UA 前 180 字、sid8；**不记录密钥/Cookie/请求体**；被限流的 429 不再逐条写日志，避免灌日志。
- **响应头**：`X-Content-Type-Options: nosniff`、`X-Frame-Options: DENY`、`Referrer-Policy: same-origin`、`X-Robots-Tag: noindex, nofollow, noarchive`、HSTS `max-age=86400`；除 robots/favicon 外响应均 `Cache-Control: no-store`。登录页自包含（内联 CSS/JS，无外部资源），并有 CSP meta。
- **健康检查**：`GET /api/auth/status`（公开，只返回 enabled/authenticated/expires_in_seconds，不含敏感信息）；`GET /login` 应 200。
- **启动失败策略**：`SAFETY_REMOTE_ACCESS=1` 但配置缺失/损坏时 `create_app` 直接抛 `RemoteAccessConfigError`，**拒绝裸启动**。

## 已知边界（实话）

- 单共享密钥，不是多用户/RBAC；所有登录者权限相同（可改判、改设置、删数据、触发模型调用）。**不要**把密钥给无关人员。
- 进程内会话登记表在单进程（werkzeug `threaded=True`）下正确；如果以后用多进程/gunicorn，需要共享会话存储（当前未做）。
- 第三方免费隧道没有 SLA；电脑睡眠、断网、隧道客户端掉线都会不可用；域名重启会变（本次 cloudflared quick 申请 429；实际 Tunnelmole 可用）。
- 旧 `guard_local_host` 的 `SAFETY_ALLOWED_HOSTS` 需要手填当前隧道域名（不支持通配），换 URL 要重启服务。
- 这个远程门是让现有单用户工具多一层入口保护，不等于把 LabScope 变成多租户、符合生产等保的系统。
- 没有改业务路由的权限模型（仍可访问 `/api/settings`、`/api/profiles` 等管理员接口）——只是必须先登录；如果只给“复核员”，后续需要单独收紧管理接口。

## 验证（r904）

- `tests/test_remote_access_r904.py`：15 passed（默认关闭 / 未登录全拦 / 错 key / 正确 key / cookie 属性 / 严格 Origin 含错端口与错 scheme / 深链接 next / 登出 / 被偷 cookie 重放 / IP 限流 / 全局限流 / 并发串行 / 审计不泄密 / 配置不存明文）。
- 2026-12-24 01:34 CST 公网实测（Tunnelmole）：匿名 `/` 302 `/login?next=%2F`、`/login` 200、`/api/status` 401、`/ui/index.html` 302；真登录 200；`Set-Cookie: __Host-labscope_remote=…; Secure; HttpOnly; SameSite=Lax`；带 cookie `/api/status` 200、`/` 200；无 Origin POST 403、带同源 Origin POST 进入业务（400 缺文件）；登出后 401。审计 ip 显示真实客户端公网 IP `111.187.12.95`。Edge 浏览器公网实测输密钥→完整 LabScope 页面成功。
- 2026-12-24 01:35 CST Kimi K3.1 Pro 最终复审：未发现 P0/P1，结论可上线（前提：单进程、HTTPS、ALLOWED_HOSTS 与 PUBLIC_ORIGIN 正确、Secure Cookie 不关）。报告：`reports/fusion/qa/remote_access_r904_*_review.md`。
- 待手机微信实测：需要用户打开链接输入密钥试用。
