# LabScope r904 远程访问 · 运行期集成稳定性补充（r16-closure）

- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`，审查时间 2026-12-24 01:18–01:30 Asia/Shanghai
- **范围**：只读代码 + 本地探针；**未改 src/app/ui/tests**，只新增本报告。本报告是两份已交付审查的**未覆盖项补充**，不重复它们的结论：
  - `r904-tunnel`：`reports/fusion/qa/remote_access_r904_tunnel_review.md`（2026-12-24 01:24）——已覆盖 Quick Tunnel 上线顺序、Host allowlist、全局限流 DoS、Quick Tunnel 官方限制等。
  - `r904-bugs`：`reports/fusion/qa/remote_access_r904_bug_review.md`——已独立复现并保留 rotate 不热生效、`sessions` 过期集合不 sweep、旧 UI 每 15s 轮询 `/api/cost/summary` 刷新 `last` 导致开标签页不会 idle 过期等项（按 r904-bugs 2026-12-24 广播；最终文件名/内容以其交付为准）。
- **本补充只保留两项未被覆盖的集成缺口：R904-RT-02（已开 SPA 的 401 不回登录页）与 R904-RT-03（`start_gui.ps1` 就绪探测只认 200，远程开时必超时误报）。**
- 快照：`src/remote_access_r904.py` sha256 `E6C9346F347BB405…`；`tests/test_remote_access_r904.py` `A599C36F14323E0F…`；`docs/REMOTE_ACCESS_r904.md` `7A966BB85FC9BB96…`；`ui/index.html` `F03A24AE75316382…`。审阅期间 lead 在改该模块（例如 386–393 行 cookie name/Path/Domain 已变化）；行号与结论针对上述快照。
- 运行 `tests/test_remote_access_r904.py`：**13 passed in 4.77s**（2026-12-24 01:23 左右本机）。
- 本地探针在 `%TEMP%\r904_tunnel_probe\`：`probe.py`→`probe.out.txt`、`lockout_probe.py`→`lockout_probe.out.txt`（临时空壳工程，不碰仓库数据/真实密钥）。
- 公网真实验收未做成：`cloudflared.exe 2026.10.7` 尝试 `tunnel --url http://127.0.0.1:8899 --protocol http2 --no-autoupdate`（`%TEMP%\r904_tunnel_probe\cf.log`）在 2026-12-23T17:23:55Z 返回 `quick tunnel provisioning failed with status 429`，没有拿到 URL；未启动对应门禁实例。此条只是**未验证限制**，不是代码缺陷；手机微信 WebView/HTTPS Cookie 仍待有 URL 后实测（与 docs 第 69 行一致）。

## 结论

| 编号 | 级别 | 一句话 | 验证方式 |
|---|---|---|---|
| **R904-RT-02** | **P3** | 已打开的 LabScope 页面在会话绝对过期（默认 12h）或服务重启后，不会跳回 `/login`；`api()` 无 401 处理，状态刷新静默失败，只留下“需要输入专属密钥”错误或面板报错，用户需手动刷新整页 | 代码路径（ui/index.html）+ 401 payload 已实测 |
| **R904-RT-03** | **P3** | 远程门禁开着时 `start_gui.ps1` / `LabScope.bat` 的就绪探针仍等 `/api/status` 返回 200；该接口匿名必为 401 → 等满 60s 报“没就绪”，`-Open` 不自动开浏览器，但进程其实已起 | test_client 证明匿名 `/api/status` 401；`start_gui.ps1:131-155,203,289-309` 只接受 HTTP 200；未改启动器 |

**已移交、不重复**：
- rotate 写新配置后运行中旧 key/旧 session 仍有效（我们本地探测也看到同一现象）；`sessions`/`LoginLimiter._locked` 只按访问清理；旧 UI 15s 轮询刷新 `last` 让 idle 失效不触发 —— 均由 `r904-bugs` 保留并独立复现，不另计。
- 匿名 401 验收顺序、`SAFETY_ALLOWED_HOSTS` 必须含隧道主机、cloudflared 重启换域名须同步 allowlist+重启、全局限流可被 20 次失败触发、Quick Tunnel 无 SLA/200 在途/无 SSE、Flask dev server 非生产 WSGI、Cloudflare 边缘可见明文 —— 均见 `r904-tunnel` 报告，不另计。

---

## 一、R904-RT-02 · P3 · 会话绝对过期/服务重启后，已开 SPA 不跳登录页：api() 无 401 处理，状态刷新静默返回

**位置**
- `ui/index.html:2139-2162` `async function api()`：只对 413 特判，随后 `if (!res.ok || data.ok === false)` 统一 throw；没有 `res.status === 401` / `remote_auth_required` 的跳转。`remote_auth_required` 在该文件 grep 0 次；`/api/auth/status`、`/api/auth/login` 在 UI 中也没有调用。
- `ui/index.html:2395-2419` `boot()`：`fetch('/api/status')` 若 `!res.ok` → catch → `state.live=false` → `renderEnv({mode:'offline'})`、禁用控件。
- `ui/index.html:2451-2458` `refreshEnvStatus()`：`if (!res.ok) return;` 静默吞 401。
- `ui/index.html:7554-7557` 每 15s 的事件轮询在未登录时抛 `需要输入专属密钥后使用`，最终显示“读取事件/台账失败…”的 banner。

**可复现步骤**
1. 通过 `/login` 登录后正常打开 LabScope 页面；让**绝对过期**到期（默认 `session_hours` 12h，`src/remote_access_r904.py:566-569` 的 `exp = now + session_hours*3600`），或重启服务（进程内 `sessions` 清空，docs 第 41 行自己说明）。**注意**：开着的旧 UI 每 15s 轮询 `/api/cost/summary`（`ui/index.html:2441`）会刷新 `_session_authed` 的 `last`，所以通常不会先触发 2h idle；这个 idle 根因已由 `r904-bugs` 单独记录，本条的触发是绝对过期/重启。
2. 回到仍开着的页面，点“刷新事件/台账”或等 15s 自动轮询。服务端业务 API 返回 `401 {"error":"需要输入专属密钥后使用","error_code":"remote_auth_required","login_url":"/login"}`（本地 test_client 的匿名 `/api/status` 已实测 401；`login_url` 已返回）。
3. 页面没有跳 `/login`，也没有“重新登录”按钮；出现错误 banner。`refreshEnvStatus` 类调用甚至完全静默。**只有手动刷新整页**，GET `/` 才由服务端 302 到 `/login?next=`，恢复登录。

**影响**：影响已经打开的长驻页面（尤其跨越 12h 绝对过期或服务器重启后）。用户可能误判“本地服务离线”，或对视频/benchmark 的 1s 轮询看到重复错误；不丢已保存数据，故 P3。因为 `/` 有 `Cache-Control: no-store` 且未登录会被重定向，**重新整页加载的路径是正常的**，所以不是门禁漏洞。

**修法建议**：在 `api()` 以及 `boot()/refreshEnvStatus()` 的裸 fetch 返回 401 且 `error_code==='remote_auth_required'` 时，`location.assign('/login?next=' + encodeURIComponent(location.pathname + location.search + location.hash))`；或在全局统一 fetch 包装处处理；并加“会话过期后会回登录页”的浏览器回归测试。服务端已经在 401 里返回 `login_url`，UI 可直接用。

---

## 二、R904-RT-03 · P3 · 开远程门禁时，标准启动器 `start_gui.ps1` 的就绪探测只认 200；匿名 `/api/status` 是 401，启动器会等到超时误报

**位置**
- `start_gui.ps1:203`：`$statusUrl = $url + '/api/status'`；`:131-155` `Test-HttpReady` 只 `return ($head -match '^HTTP/1\.[01]\s+200')`；`:289-309` 轮询 `$WaitSeconds`（默认 `:64` 60 秒）并只在 `$ready` 时打印 `服务已就绪`/执行 `-Open` 开浏览器；`:355-357` 超时打印“可能只是启动慢”。`LabScope.bat` 的主路径就是 `start_gui.ps1 -Open`（README 亦推荐常规启动）。
- 启用 `SAFETY_REMOTE_ACCESS=1` 后，`app/server.py` 注册的 `remote_access_guard` 对匿名 `/api/status` 返回 **401 JSON**（`src/remote_access_r904.py:482-483`、`_unauth_api():461-467`）。`start_gui.ps1` 的 `Test-HttpReady` 只匹配 2xx 的 200，不会把 401 当“服务已起来”。
- `docs/REMOTE_ACCESS_r904.md:26` 的启动示例直接写 `.venv\Scripts\python.exe src\main.py serve --port 8000`，**没有走 start_gui**，因此文档路径可用，但常规启动器/双击路径回归。

**证据**：本地 `probe.py` 的匿名访问（Host 已加入 allowlist、不登录）：

```text
Host=r904probe.trycloudflare.com  GET /api/auth/status -> 200
      （login 前/未登录）GET /api/status -> 401 remote_auth_required
```

（`probe.out.txt` 的 `unauth /api/status -> 401 remote_auth_required`。）`start_gui.ps1:149` 只认 `^HTTP/1\.[01]\s+200`，所以 `$ready` 一直 false。默认 `-Open` 只有 ready 才开浏览器（`:306-317`），用户需等 60s 后看到未就绪警告或手动打开。进程本身没被杀（`:353-359` 只是 warning 后 `Wait-Process`），所以是误报/体验回归，不是服务真正起不来。

**修法建议**：启动器改探公开的 `/api/auth/status`（200 且 `enabled:true`），或在 `SAFETY_REMOTE_ACCESS=1` 时把 `/api/status` 的 `401 remote_auth_required` 也视为 ready；`LabScope.bat` 注释同步；docs 可补一句“远程模式用 start_gui 也可，就绪判断已适配”。**当前按 docs 的直接 `src\main.py serve` 启动不受此条影响。**

---

## 附：本轮验证过的正路径（避免误报）

在 `SAFETY_ALLOWED_HOSTS='127.0.0.1,localhost,r904probe.trycloudflare.com'`、默认 `SAFETY_REMOTE_COOKIE_SECURE`（HTTPS 真实路径）下，用真实 `create_app` 的 test_client 验证：

```text
GET /login Host=r904probe.trycloudflare.com -> 200
POST /api/auth/login (Origin: https://r904probe.trycloudflare.com, 正确 key) -> 200 {'ok': True, 'next': '/'}
Set-Cookie: __Host-labscope_remote=<redacted>; Secure; HttpOnly; Path=/; SameSite=Lax
GET /api/status with cookie -> 200
unauth /api/status -> 401 remote_auth_required
Host 带 :443 / 大写主机名 -> /login 200
Origin=evil.example -> 403；Referer=https://<host>/login -> 200
```

- `SAFETY_ALLOWED_HOSTS` 未包含隧道主机时匿名 `/login` 与 `/api/auth/status` 都是既有 `guard_local_host` 的 403（与 r904-tunnel 报告一致；不重复计新条，docs 第 25/38 行也已明确要求把主机加进去）。
- 没有开启 `SAFETY_REMOTE_ACCESS=1` 时 `install_remote_access` 返回 False、无 `/login`（既有测试也覆盖）；所以部署时必须确认 env 已设且匿名 `/api/status`=401，这部分 r904-tunnel 已强调。

## 可接活清单（供 lead 派活）

| 优先级 | 任务 | 依赖 / 备注 |
|---|---|---|
| P3 | 修 **R904-RT-02**：`ui/index.html` 统一 401 `remote_auth_required` → `/login?next=...`；加“会话过期后自动回登录页”浏览器回归 | 需改 UI；可与 `r904-bugs` 的报告交叉引用，避免重复计条 |
| P3 | 修 **R904-RT-03**：`start_gui.ps1` 就绪探针改探 `/api/auth/status`（或接受 remote 401），同步 `LabScope.bat` 注释；跑一次远程模式启动回归 | 只改启动脚本，不动业务门禁 |
| 待条件 | **公网只读验收**（沿用 r904-tunnel §6 checklist）：先有 8010 门禁实例 + 当前 cloudflared URL，匿名 `/api/status`=401、`/`=302→/login 200、登录后 Cookie/HTTPS 正常、手机微信 WebView 实测 | 需 lead 提供实际 8010 和 tunnel URL；本轮 cloudflared 退 429 拿不到 URL，未做 |
| 待条件 | 对 r904-tunnel 的 PowerShell 守护/告警脚本做只读代码审计或落地评审 | 目前 r904-tunnel 报告只是骨架；我可接代码 review（不改服务） |

> rotate / sessions / idle 轮询三项的修复任务见 r904-bugs 报告的可接活清单；本补充不重复派活。

## 探针文件

- `%TEMP%\r904_tunnel_probe\probe.py` → `probe.out.txt`：Host guard 预条件、成功登录 Cookie、Origin/Host 大小写等；其中也复现了 rotate 不热生效（已移交 r904-bugs，不在此重复列条）。
- `%TEMP%\r904_tunnel_probe\lockout_probe.py` → `lockout_probe.out.txt`：4 个 IP 各 5 次错误（共 20）→ 第 21 次来自全新 IP 的**正确 key** 返回 429、Retry-After 900（此项已由 r904-tunnel 报告覆盖，仅留复现）。
- `%TEMP%\r904_tunnel_probe\tunnel_server.py`：计划用于真实 Quick Tunnel 空壳实例（因为 cloudflared 429，未启动）；未触及仓库数据/真实密钥。
- `%TEMP%\r904_tunnel_probe\cf.log`：`quick tunnel provisioning failed with status 429`（cloudflared 2026.10.7，2026-12-23T17:23:55Z）。

**未修改任何 src/app/ui/tests 或启动脚本；本轮只新增本报告。**
