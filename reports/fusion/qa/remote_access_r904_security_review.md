# r904 单专属密钥远程访问层 · 独立安全审查报告

| 项 | 值 |
|---|---|
| 审查人 | r904-sec（独立安全审查） |
| 审查时间 | 2026-12-24（Asia/Shanghai） |
| 仓库 | `D:\XHHinfo\projects\lab-safety-agent-v0.1` |
| 基线 | `1ca907a` + 工作区 r904 改动；**审查复核快照**：src `E6C9346F347BB405…`、tests `A599C36F14323E0F…`（初稿后又修了 Secure=0 时的普通 cookie 名并补 2 个测试；本报告行号与结论已按该快照复核；**交付后工作区另有修改，见 §8**） |
| 方式 | 只读代码审查 + 在**临时目录**用 Flask `test_client` 做黑盒验证；未启动/停止服务、未启停隧道、未改业务源码、未 commit |
| 范围 | 仅 r904 新增层及其与既有 Host/Origin 守卫、UI fetch、默认关闭行为的接合；不对全仓库旧代码重新做完整审计 |
| 未覆盖 | 未做真实 Cloudflare/微信 WebView 实测（见 §4 判断依据）；未重跑全量 4397 测试；并发实测受本机 24 核影响，见 P1-1 说明 |

## 1. 结论

**需修（当前不建议直接暴露到公网）。**

- **P0：无。** 未找到未认证读取业务数据、未认证触发业务写/模型花费、登录绕过、或会话伪造/固定。
- **P1：1 项。** 登录限流的 check-then-act 竞态：并发突发可在失败被计数前让任意数量请求通过 5 次/IP 与 20 次/全局上限，并放大 600k 次 PBKDF2 的 CPU/线程开销。**注意：专属密钥是 256-bit 随机量，限流绕过不等于可以爆破出密钥；这项的严重性在“安全控制失效 + 可用性 DoS”，不要写成密钥可被猜中。**
- **P2：6 项**（429 审计无节流可灌日志；Origin 只比 hostname；`X-Forwarded-For` 回退；非 `/api` 认证响应缺 `no-store`；GET 副作用可被顶层导航 CSRF；15s 轮询让 2h idle 失效）。**初稿的 P2-4（`SAFETY_REMOTE_COOKIE_SECURE=0` 与 `__Host-` 冲突）在最终快照已修（Secure=0 改用普通 cookie 名），已撤下，复核记录见 P2-4 段。**
- 另有若干 P3/观察项与测试盲区，见 §3、§5。

**建议放行条件（最小）**：修 P1-1，并补一个真正的并发测试；至少同时处理 P2-1（审计灌水）、P2-5（缓存头）、P2-6（GET 副作用）后再发公网链接；若 2h idle 是硬指标，P2-7 也需先定改法。P2-2/P2-3 属纵深防御与部署正确性，可按风险承担但不要当成“没问题”。上线顺序、`SAFETY_ALLOWED_HOSTS`、Host 精确匹配、全局锁 DoS、Quick Tunnel 限制已被 `remote_access_r904_tunnel_review.md` 完整覆盖，**本报告不重复计分**，只在 §4 引用其已确认的结论。

> 已由其他审查覆盖、本文不重复计分的项：Quick Tunnel 的部署顺序与限制、全局 20 次锁被匿名触发造成的登录 DoS、rotate 后运行中进程仍认旧 key/旧会话、`sessions` 过期项无主动 sweep。见 `remote_access_r904_tunnel_review.md` 与 r16-closure 的 runtime_stability 补充。15s 轮询使 2h idle 失效由 r904-bugs 在 `remote_access_r904_bug_review.md` 独立复现，本文 P2-7 仅作交叉引用。

---

## 2. 问题清单（按 P0 / P1 / P2）

### P0

无。

已排除的具体方向（证据见 §4）：未认证的 HEAD/OPTIONS/路径编码/双斜杠/尾斜杠/点段/`%00`/编码大小写变体、静态 catch-all、错误页、`/api/auth/logout`、`/robots.txt`、`/favicon.ico` 均未返回业务数据或产生有效业务写；未认证只有登录失败/被锁的审计日志追加（见 P2-1）。

---

### [P1-1] 登录限流是 check-then-act：并发突发可突破 5/IP 与 20/全局上限，并放大 PBKDF2 消耗

**位置**：`src/remote_access_r904.py:536-539`（只做 `check` / `check_global`）、`:551-558`（解析 body 后执行 600k 次 PBKDF2）、`:578-579`（PBKDF2 之后才 `fail` / `fail_global`）；`LoginLimiter` 在 `:209-267`。服务端是线程化的：`src/main.py:428-430` 调 `app.run(...)`，Flask 3.1.3 的 `app.run` 默认 `threaded=True`（`options.setdefault("threaded", True)`），没有并发上限。

**攻击 / 复现思路**：

1. 未认证，用 N 个线程在同一个 barrier 同时 `POST /api/auth/login`，body 为错误 key，Origin 为同源。
2. 它们都先通过 `limiter.check(ip)` 与 `limiter.check_global()`（此时还没有任何失败被记录），随后各自进入 600k 次 PBKDF2；最后才各自 `fail()` / `fail_global()`。
3. 本次用 32 线程、`SAFETY_REMOTE_LOGIN_DELAY_S=0`（仅为了不让 0.6s sleep 拖慢观测；竞态窗口在 sleep 之前，与延迟无关）实测：**32 个全部返回 401，0.52s；紧接着正确密钥返回 429、`Retry-After: 900`**。按设计，第 6 个同 IP 请求、第 21 个全局请求本应已是 429。

**影响**：

- 5 次/IP、20 次/全局的“5 分钟 / 15 分钟”保护在突发窗口内失效：一次 burst 能获得远多于 20 次的 key 验证机会。**但 key 是 `secrets.token_urlsafe(32)`（≥256 bit），所以仍不可爆破；不要把这条写成“可猜出密钥”。**
- CPU/线程资源消耗：每个通过 check 的请求都做 600k PBKDF2（本次 32 并发 0.52s 结束，本机 24 逻辑核；更多并发/更慢的机器会线性放大），Werkzeug `ThreadingWSGIServer` 每连接一线程且无上限；可被用来拖慢/打满单一公网入口。攻击者不需要密钥。
- 触发全局锁后合法用户也被 429 900s（全局锁本身的设计后果）。

**最小修复建议**：

- 把“占位（在途尝试也计入限额）”与限额判断放进**同一个锁**里，并在任何 PBKDF2 之前完成；验证成功只清该 IP 的失败计数，不清全局，失败时不再补记。仅把 `fail()` 提前到 PBKDF2 前还不够理想：会改变成功尝试的计数语义，需同时设计“成功回滚”。
- 给 PBKDF2 加**全局并发上限**（如 `threading.BoundedSemaphore(2~4)`，拿不到立刻 429），防止线程/CPU 被一次 burst 拉满。
- 增加并发回归测试（线程 + barrier），断言 burst 中被允许的验证次数 ≤ 限额，且锁生效。

```text
// 伪代码：一个锁内完成 check + reserve; verify; 成功只撤销该 IP 的计数
allowed, retry = limiter.reserve(ip)   # 在途/失败都计入 5/IP、20/global
if not allowed: return 429
ok = verify_access_key(key, key_hash)
limiter.finish(ip, ok)                 # ok 时只清 ip 的失败；不动全局
```

---

### [P2-1] 429 分支每次请求都写审计，可被无节流灌满日志/磁盘

**位置**：`src/remote_access_r904.py:539-550`（被锁时每次 `audit("login_blocked", ip=ip)` 后返回 429）、`audit()` 在 `:413-421`（每次 `open("a")` 追加一行）；日志无轮转、无大小上限。

**攻击 / 复现思路**：

- 用 5 次错误 key 把本 IP 锁住后，继续不断 `POST /api/auth/login`（甚至带正确 key）。此时不跑 PBKDF2、不 sleep，走最轻的 429 路径，但**每个请求都写一行审计**。
- 实测：5 次失败后审计 6 行；再发 25 次被锁请求，审计变成 31 行（新增 25 条 `login_blocked`，`2658 bytes`，约 86 B/条）。全程未认证。

**影响**：低成本、可重复的磁盘填充与 I/O/审计锁竞争。按 86 B/请求、1000 请求/秒估算约 7.4 GB/天；持续刷可写满盘/拖慢主线程外的请求处理，属于可用性 DoS。日志里没有密钥，这一点不受影响。

**最小修复建议**：

- 被锁期间的请求不再逐条写盘：每个 IP（或全局）每个锁定窗口最多记一次，或按概率采样；
- 给 `remote_access_r904.log` 设 `maxBytes` 轮转/上限；`login_blocked` 刷量可单独做计数器而非逐请求 KPI；
- 加测试：锁住后 N 次请求只增加 O(1) 行审计。

---

### [P2-2] “严格同源”实际只比较 hostname：scheme 与端口被忽略，既有 Host 守卫同样如此

**位置**：`src/remote_access_r904.py:447-461`（`host = (request.host or "").split(":")[0]`，只把 `urlsplit(val).hostname` 与它比较）、既有守卫 `app/server.py:1851-1856`（`origin_host.lower() not in allowed_hosts`，同样只比 hostname）。

**攻击 / 复现思路**：

- 设 `SAFETY_ALLOWED_HOSTS=abc.trycloudflare.com`，请求 `Host` 为该隧道域名（HTTPS）。
- 实测用 `Origin: http://abc.trycloudflare.com`、`Origin: https://abc.trycloudflare.com:8443` 登录均 200，随后带登录 cookie 的 `POST /api/analyze` 均返回 400（缺文件；说明已过 Origin 门，而不是 403）。`Origin: http://localhost:9999` 在本地 Host 下同样被接受。
- 即 `_origin_ok()` 只做主机名相等，不是浏览器意义上的 same-origin（scheme+host+port）。

**影响（说清前提，不夸大）**：

- Cookie 按 host 作用域共享，且端口不隔离 cookie/SameSite（不同端口的同 host 是 same-site）。若同一主机名同 scheme 的另一个端口上有其他服务（本地开发最现实：用户登录 `localhost:8000` 时，`localhost:3000` 上的不可信页面/服务），可向门禁发带 cookie 的写请求并过 Origin 检查。**在正常的 Quick Tunnel 部署里，同隧道域名的其他端口仍由同一隧道/本应用响应，未发现攻击者能在该主机名上放自己的内容，所以定 P2，不定 P1。**
- `http://` 与 `https://` 视为通过：现代浏览器对 schemeful same-site 会阻止 HTTP 页面 fetch 带 SameSite=Lax cookie，实际利用受限；但它仍不符合“严格同源”。

**最小修复建议**：

- 用解析出的 `(scheme, hostname, port)` 与 `request.scheme` / `request.host`（默认端口归一化）逐项比较，要求 `https`；或直接与固定的期望 origin 比较（来自部署配置）；
- 既有守卫也改为精确的 Host（含可选端口）校验，避免依赖 `split(":")[0]`（IPv6 `[::1]:8000` 还会被截成 `[`）；
- 补 `http://`、异端口、IPv6 的测试。

---

### [P2-3] 回环请求缺少 `CF-Connecting-IP` 时会信任调用方可控的 `X-Forwarded-For` 首项

**位置**：`src/remote_access_r904.py:195-206`（`remote` 为 `127.0.0.1/::1/localhost` 时，先看 `CF-Connecting-IP`；没有或非法就取 `X-Forwarded-For` 第一个值作为 `_client_ip`）。

**攻击 / 复现思路**：

- 实测（`test_client` 的 `remote_addr=127.0.0.1`，不带 `CF-Connecting-IP`）：`X-Forwarded-For: 203.0.113.11` 五次错误 key 都 401；换 `X-Forwarded-For: 203.0.113.22` 再五次错误 key 也 401 —— 单 IP 锁始终没触发，说明可任意轮换限流 key。再带 `CF-Connecting-IP: 203.0.113.99` + 正确 key 登录得 200（全局 10 次失败仍未到 20）。
- 在**正常的 Cloudflare 流量**里 `CF-Connecting-IP` 由边缘设置且被优先采用，这条通常不可达。可触发面是：任何其他本机反向代理/测试入口、`cloudflared` 配置丢弃该头、或未来边缘行为变化；本地进程当然也可以伪造。代码没有“必须有可信 CF 头才回退”的约束。

**影响**：条件性的单 IP 限流绕过 & 审计 IP 伪造（`login_blocked/login_failed` 的 ip 字段）；全局 20 次仍能兜底，但可先被 P1-1 放大。它偏离了“仅在本机回环时才采信 CF-Connecting-IP”的承诺（本机回环时也不该信 XFF）。

**最小修复建议**：去掉 XFF 回退；只有回环且 `CF-Connecting-IP` 合法时才用它，否则用 `remote_addr`（或拒绝并审计）；如需兼容其他代理，用显式的“可信代理”开关，而不是默认回退。补相应单测。

---

### [原 P2-4 · 最终快照已修，复核记录] `SAFETY_REMOTE_COOKIE_SECURE=0` 与 `__Host-` 前缀的冲突已消除

**初稿问题（旧快照）**：Secure=0 时仍用 `__Host-labscope_remote` 却无 `Secure`，浏览器按前缀规则拒收，导致 `test_client` 假通过、真实登录循环。

**最终快照状态**（src `E6C9346F…`）：`install_remote_access` 新增 `secure_cookie`（`:386`），并令 `SESSION_COOKIE_NAME = COOKIE_NAME if secure_cookie else "labscope_remote_insecure_test"`（`:388`），显式设 `SESSION_COOKIE_PATH="/"`、`SESSION_COOKIE_DOMAIN=None`（`:392-393`）。本次复测：Secure=1 → 名 `__Host-labscope_remote`，属性含 `Secure; HttpOnly; Path=/; SameSite=Lax`；Secure=0 → 名 `labscope_remote_insecure_test`，无 `Secure`。**“登录循环”的 P2 在当前快照不再成立，已从结论中撤下。**

**仍建议（降为 P3）**：`SAFETY_REMOTE_COOKIE_SECURE=0` 没有“仅测试/仅回环”门禁（`:386`），生产/隧道误设会让普通 cookie 以非 Secure 发送；应只允许显式 DEV 模式，或远程启用时拒绝。测试 fixture 仍固定 Secure=0（`tests/test_remote_access_r904.py:56`），且只断言 `HttpOnly`/`SameSite=Lax`（`:95-97`）；未断言 Secure=1 时 cookie 名为 `__Host-…` 且含 `Secure`。

---

### [P2-5] 认证后的非 `/api` 响应缺少 `Cache-Control: no-store`（`/twin/...` 等）

**位置**：`src/remote_access_r904.py:500-503` 只对 `/login`、`/api/auth/*`、`/`、`/api/*` 强制 `no-store`；其余认证路由不设。具体如 `app/server.py:1924-1930` 的 `GET /twin/<sample_id>/<path:filename>`（鉴权后返回 `reports/twin/...` 下的 GIF/JSON），以及 `/<path:filename>` 静态 catch-all（`:1869-1871`）。

**攻击 / 思路**：登录后访问 `/twin/<id>/twin.gif`，响应只有通用安全头，没有 `Cache-Control: no-store`。若 Cloudflare 边缘对 `.gif` 等静态扩展按默认规则缓存，或浏览器/共享代理缓存，可能在登出后仍能取到已认证内容；攻击者需知道 sample id/URL。**本次未实测 Cloudflare 缓存行为**，所以按纵深防御定 P2，不断言一定可被公网缓存命中。

**最小修复建议**：开启远程模式时，除明确公开/可缓存的静态资源外，**所有响应默认** `Cache-Control: no-store`（至少对所有已认证响应）；可用 `CDN-Cache-Control: no-store` 同时提示边缘；给 `/twin/...` 加针对性测试。不要只按路径前缀枚举。

---

### [P2-6] GET 仍有副作用：SameSite=Lax 顶层导航会带 cookie，而 Origin 检查只保护 unsafe 方法

**位置**：`src/remote_access_r904.py:477-481` 只对非 `GET/HEAD/OPTIONS` 调 `_origin_ok()`；`app/server.py:4550-4554` 的 `GET /api/events` 调 `event_store.sync_reports(...)`（会写库/导入）；`:4677-4697` 的 `GET /api/alerts` 调 `_escalation_runtime().tick()`（`src/alert_escalation_runtime.py:142-146` 会 `_save()`，可能发送已配置的 webhook 提醒/升级）。另有 `GET /api/report/<record_key>/pdf`（`:7528` 起）会生成 PDF。

**攻击 / 复现思路**：攻击者只需让已登录用户访问一个链接 / `window.open('https://<隧道域名>/api/alerts?limit=0')`，或让已登录浏览器跳到 `/api/events`。这是跨站顶层 GET 导航，`SameSite=Lax` 会**带上**会话 cookie，guard 因方法为 GET 不走 Origin 检查，从而推进升级定时器/保存状态/发通知或触发同步写。攻击者读不到响应（SOP）。

**影响**：有限的状态推进、非预期 webhook/提示、额外 CPU/IO；不是数据泄露。属于“认证改成 cookie+Lax 后，旧 GET 副作用变成可 CSRF”的接合问题；非 r904 新造的业务函数，但 r904 的“严格 unsafe 方法同源”没有覆盖它。

**最小修复建议**：让 GET handler 真正只读（`tick()`/`sync_reports` 移到 POST 或后台定时器；`/api/alerts` 的展示不要驱动状态机）。不要用“要求 Origin”去补 GET（顶层导航没有 Origin，会误杀正常深链）；也不要靠把 SameSite 改 Strict 来当完整修复。

### [P2-7] 旧 UI 的 15 秒轮询刷新 `last`，2h idle 对开着页面的浏览器不生效（与 r904-bugs 的独立发现重叠，交叉引用）

**位置**：`ui/index.html:2435-2442`（`state.live` 时 `setInterval(loadCostSummary, 15000)`）→ `ui/index.html:5779-5785` 的 `api('/api/cost/summary')`；任何带会话的 GET 都会经过 `src/remote_access_r904.py:476` 的 `_session_authed()`，并在 `:441` 把 `ent["last"] = now`。另有 `ui/index.html:7554-7557` 在事件面板可见时每 15s 轮询（`loadAlertEscalation` / `loadIncidentLedger`）。

**复现**：在临时 app 里冻结 `remote_access_r904.time.time`：登录 → 拨快 7300s（> 默认 2h idle）后 `GET /api/status` → **401**（基线检查本身生效）；重新登录 → 拨快 7000s 后 `GET /api/cost/summary` → **200** → 再拨快 300s 后 `GET /api/status` → **200**（总空闲 > 2h）。UI 在实际浏览器里每 15s 就会发一次这个请求。

**影响**：登录用户只要开着页面，2h 空闲过期永不触发，只剩 12h 绝对过期。设备/标签页忘记锁屏时，预期的空闲保护失效；不是越权或凭证泄露。若需求把“2h idle”当硬指标，则当前行为不满足。

**最小修复建议**：先把“idle”定义清楚。若要求“无用户操作 2h 过期”，后台 15s 轮询不应刷新 `last`，可让前端在真实用户输入时发一个同源活动 ping（或由 `_session_authed` 忽略 `/api/cost/summary` 这类后台 GET）；但要防止“用户一直在看屏却没有输入”被过早登出，需要产品确认。若接受“页面开着即活动”，则把需求文档改成只有 absolute 过期。r904-bugs 已独立复现并会保留该发现，本文交叉引用，不重复要求同一条修复。

---

## 3. 其他观察 / P3（不阻断放行，建议顺手处理）

1. **`SAFETY_REMOTE_ACCESS` 的启用值比需求宽**：`_is_enabled()`（`src/remote_access_r904.py:159-160`）接受 `1/true/yes/on`，需求写“=1 才启用”。这是显式 opt-in，不构成漏洞；若要严格按开关约定，收窄为 `== "1"`。
2. **可配置时长超过需求**：`session_hours` 允许 1–168（`:137-141`），`SAFETY_REMOTE_IDLE_MINUTES` 最低可到 1 分钟（`:406-411`）。默认值确为 12h / 2h；若“12h absolute / 2h idle”是硬约束，应在启动时拒绝超出 12h 的 `session_hours` 或 `idle > 120` 的配置。
3. **`/api/auth/logout` 在 guard 的公开名单里**（`:474`），而需求列的公开项不含它。实际 view 在 `:585-597` 仍校验 Origin、只清当前会话；**未认证无 Origin → 403，带同源 Origin → 200 但无实际作用**，未发现可利用，属于措辞/实现口径差异，记此说明即可。
4. **会话表无主动过期清理**：`sessions: dict`（`:404`）只在被访问到该 sid 时移除（`:433-439`）、登出或重新登录时删旧 sid。已另由 r16-closure 作为运行期补充；这里不重复计分。建议周期 sweep。
5. **`sessions` 仅进程内**：重启清空全部会话（不是漏洞；意味着重启兼作全员登出）。
6. **密钥文件 `--key-out` 的 0600 在 Windows 不生效**（`scripts/remote_access_key_r904.py:50-56`）：Windows 的 `os.chmod` 基本只影响只读位，不提供 POSIX 隐私；如使用该可选参数，明文 key 会写盘并继承目录 ACL。默认只打印一次；建议默认不提供写文件选项，或改用 DPAPI 受保护存储。
7. **配置文件 ACL** 由 r904-tunnel 报告 §4.4 指出（Analysis 提到 `Users` 可读）；`key_hash`+`session_secret` 泄露仍不足以凭空伪造活跃 sid，但应把 ACL 收到当前用户。`.gitignore` 已覆盖 `configs/remote_access_r904.json` 与 `reports/logs/`，已核对。
8. **登录页 CSP 用 `<meta http-equiv>`**（`:279`）：`default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'`，`script-src 'unsafe-inline'` 是该自包含页面的固有设计，注入面（`next`）实测安全（见 §4）。`frame-ancestors` 不能用 meta，但 `X-Frame-Options: DENY` 已覆盖。主 UI 仍无 CSP（既有状态）。
9. **`_origin_ok()` 的 `split(":")[0]` 对 IPv6 literal 会截成 `[`**；若用 `[::1]:8000` 访问会被拒（功能问题，不是绕过）。修 P2-2 时一起处理。

---

## 4. 已确认没问题的点（含验证证据）

### 4.1 默认关闭 / 不影响旧行为与测试

- `install_remote_access()` 第一句判断 `_is_enabled()`，未设置时在 `src/remote_access_r904.py:373-376` 直接 return False，**此前不读 config、不建日志目录、不注册 before/after_request、不注册任何路由**；模块顶层导入只有标准库，没有 Flask 导入或环境副作用（`:32-47`）。`app/server.py:58` 仅多一个 import 和 `:1861` 的 install 调用。
- 本次未重跑全量 4397，但 `tests/test_remote_access_r904.py` 的 `test_disabled_by_default_no_login_route` 验证了关闭时 `/login`、`/api/auth/status` 是 404；且代码路径上默认关闭不注册新行为。`python -m pytest tests/test_remote_access_r904.py -q -p no:cacheprovider` → **13 passed in 4.77s（最终快照；初稿快照曾 5.00s）**（未写 pytest cache，临时项目在系统 temp）。
- `git check-ignore` 确认 `configs/remote_access_r904.json` 与 `reports/logs/remote_access_r904.log` 都被 `.gitignore` 覆盖。

### 4.2 未认证面（§需求 1）

用 test_client 实测（未登录，无 cookie）：

| 请求 | 结果 |
|---|---|
| `GET/HEAD/OPTIONS /api/status` | 全部 401 JSON（`remote_auth_required`），HEAD 无 body |
| `HEAD /` | 302 → `/login?next=%2F` |
| `POST /api/auth/logout` 无 Origin | 403 `remote_cross_origin_blocked` |
| `POST /api/auth/logout` 带同源 Origin | 200 但无会话可清，无副作用；仅审计一行 |
| `GET /api/auth/logout`、`GET /api/auth/login` | 404（落到静态 catch-all；无数据） |
| `/login` | 200，6203 B 自包含页面 |
| `/robots.txt` | 200 仅 `User-agent: * / Disallow: /` |
| `/favicon.ico` | 204 |
| `/login/`、`/api/auth/status/`、`//api/status`、`/api/auth/status%2f`、`/api/auth/status/../logout` 等 | 302/401/403，均未返回业务数据 |
| 未认证路径 fuzz（35 个变体 × GET/HEAD/OPTIONS/POST：`%6cogin`、`/api/%61uth/status`、`/%2fapi/status`、`/api//status`、NUL、点段、分号、大写、多重编码等） | 没有任何“200 且非登录页”的响应；无业务数据泄漏 |

说明：`/%6cogin`、`/api/%61uth/status` 被解码后命中公开路由（符合预期）；`/api/status/` 之类尾斜杠仍是 401；“POST /api/analyze 未登录”是 401，未触发任何处理。**结论：未找到未认证读写/花费路径；未认证唯一写入是 P2-1 的审计日志。** `GET /api/auth/status` 公开只回 `enabled/authenticated/expires_in_seconds/session_hours`，无敏感信息（实测无 cookie 时 200 且 authenticated=false）。

### 4.3 Host/Origin 守卫顺序与隧道 Host

- 既有 `guard_local_host` 注册在 `app/server.py:1849-1857`，`install_remote_access` 在其后（`:1861`）注册 `before_request`；Flask 按注册顺序执行，所以 **Host/Origin 白名单先于新会话 guard**，未发现新 guard 抢跑或旧守卫被绕过的顺序问题。
- 默认 `SAFETY_ALLOWED_HOSTS=127.0.0.1,localhost` 时，实测 `Host: abc.trycloudflare.com` 的 `GET /login` → **403（Host/Origin 不在允许列表）**；设置 `SAFETY_ALLOWED_HOSTS=abc.trycloudflare.com` 后 → 200，且 `Origin: https://abc.trycloudflare.com` 的登录 200。即“必须把本次随机隧道域名精确加入 allowlist、改后重启”是既有守卫的硬前提（r904-tunnel 已详述，宿主名不支持通配）。
- Host 取 `split(":")[0]` 的宽松端口处理没有可利用点：本次未发现任何代码用 `request.host`/`request.host_url` 生成绝对 URL 或重定向（仅这两处守卫使用 `request.host`）。本地自定义 Host 的畸形端口最多只能影响放行判定本身（仍需 Host 主机前缀命中白名单）。
- `Origin: null`、缺失、外域、`http://localhost.evil.com` 等实测 403（外域/`Origin: null`）；登录接口自身也要求同源 Origin（`_origin_ok()` 在 `:528-530`，先于任何限流/验 key/写操作）。

### 4.4 微信浏览器 / UI fetch 是否会被严格 Origin 误杀（§需求 2）

**判断：按当前代码与 UI 用法，现代微信 WebView（Chromium/X5/WKWebView）不应被误杀；未在真机微信/真实隧道实测，这是判断不是实测结论。**

- `ui/index.html` 共 16 处 `fetch(`、20 处 `method: 'POST'`，另有 DELETE/PATCH 的 `method` 字面量（都经 `api()` 或 fetch 发出）；`api()` 封装在 `ui/index.html:2139-2163` 直接 `fetch(url, options)`，全文未发现对 `credentials` 的覆盖，也未发现 `mode:'no-cors'`、`XMLHttpRequest`、`sendBeacon`、`WebSocket`、`EventSource`。
- 3 个 `<form>`（`:1320`、`:1386`、`:4518`）都绑定了 submit handler 并 `preventDefault()`（事件绑定 `:4240`、`:4259`、`:4688`；处理函数分别在 `:3903-3904`、`:4121-4122`、`:4540` 附近），因此不是“原生表单导航”；所有 POST 仍走同源 `fetch`。浏览器对同源非 GET/HEAD 的 fetch 按 Fetch 标准会自动带 `Origin: https://<host>`；同时响应头 `Referrer-Policy: same-origin` 下同源请求也带 Referer。`_origin_ok()` 优先 Origin，没有才看 Referer，所以正常都有。
- fetch 默认 `credentials: 'same-origin'`，`__Host-` HttpOnly cookie 会自动带上；GET 不受 Origin 规则影响（只要求会话）。
- 残余误杀面：隐私插件/企业代理/极旧 WebView 把 Origin 和 Referer 都剥掉 → 写请求 403；这不是代码 bug（该拒绝是设计），但需真机验收（r904-tunnel 的 checklist 已列）。未发现 UI 里有会在微信里触发 403 的 fetch 方式。

### 4.5 会话 / cookie / 撤销 / 固定 / 重放

- 登录成功实测 `Set-Cookie`：名 `__Host-labscope_remote`，属性 `Expires=<session_hours>; Secure; HttpOnly; Path=/; SameSite=Lax`，无 `Domain`；`COOKIE_NAME`/SECURE/HttpOnly/SameSite 设置分别在 `:51, 386-394`，无 Domain（Flask 默认 `SESSION_COOKIE_DOMAIN=None`）；最终快照在 Secure=0 时改用普通名 `labscope_remote_insecure_test`（原 P2-4 已修）。
- `sid = secrets.token_urlsafe(24)`（192-bit，`:565`）；登录时若旧 cookie 有 sid 先 `sessions.pop(old_sid)`（`:560-563`）再 `session.clear()`、写新 sid → 无明显会话固定（attacker 无法为 `__Host-` 域写 cookie，且成功登录会替换）。
- 绝对过期：`exp = now + session_hours*3600`（`:567-569`）；空闲：`now - last > idle_s`（`:437`），每次通过检查更新 `last`（`:441`）。`_session_authed()` 先校验 cookie 中 `remote_key_fp` 与当前 config fingerprint 相等（`:429`）。过期/无 sid → pop 并 `session.clear()`。**注意**：单请求语义正确，但旧 UI 的 15s 轮询会让 `last` 永远很新，2h idle 实际永不触发（见 P2-7，r904-bugs 也有独立复现）。
- 登出：`/api/auth/logout` 同源校验后 `sessions.pop(sid)` + `session.clear()`（`:590-595`）；已有测试 `test_logout_revokes_stolen_cookie_replay` 验证“复制的 cookie 在登出后失效”，本次 13 项测试通过。签名 cookie 本身不含服务端会话表之外的可信状态：即使伪造/篡改 cookie 但 sid 不在 `sessions`，`_session_authed` 返回 False。进程重启清空 sessions → 旧 cookie 失效。
- 密钥轮换（重启后）通过 fingerprint 让旧 cookie 不匹配；本次未改写/轮换真实 config，未触碰真实密钥。运行中修改 config 不生效属 r16-closure 的补充项，不在此重复。
- 会话重放：窃取的 cookie 在过期/登出前可重放，这是无状态 cookie 的预期性质；没有绑定 IP/UA，报告不把它当缺陷。`SameSite=Lax` 下跨站 POST 不带 cookie，另有 Origin 检查。

### 4.6 `next` 开放重定向 / 登录页 XSS / CSP / 响应头

- `_safe_next()`（`:163-184`）拒绝 `scheme/netloc`、`//` 开头、反斜杠、CR/LF/NUL；实测以下都回 `/`：`https://evil.example/`、`//evil.example/`、`\\evil.example\x`、`/login?next=/x`、`/\evil.example`、`javascript:alert(1)`、`https:/evil.example`、`/\t/evil.example`、`///evil.example`（规约成 `/evil.example` 不是外站）。`/%5cevil.example`、`/%2f%2fevil.example`、`/.%2e//evil.example` 等返回站内路径；用 Node WHATWG URL 验证它们都仍解析到 `https://<tunnelhost>/...`（`.%2e` 规范化后是同 host 的 `//evil.example` 路径，不是外站）。`/x?y=%0d%0aInjected:1` 保留为百分号编码，未变成响应头注入。
- 登录页把 `next` 通过 `json.dumps` 嵌入 `<script>`，只把 `</` 转义为 `<\/`（`render_login_page` `:364-366`）；实测 `</script><script>alert(1)</script>`、`"/><script>` 等 payload 在页面里不出现未转义的 `</script>`（`ensure_ascii=True` 也转义非 ASCII）。没有找到 next 反射 XSS。
- 登录页自包含：无外链脚本/样式/图片（唯一 link 是 `data:,` favicon，可能被 CSP 的 `default-src 'none'` 拦掉显示，纯外观）；`<meta CSP>` 在 `:279`；`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff`、`Referrer-Policy: same-origin`、`X-Robots-Tag`、`HSTS max-age=86400` 在 `:492-506` 对启用后的所有响应设置；login/auth/API 有 `Cache-Control: no-store`（缺口见 P2-5）。未发现第三方门户/外部资源。

### 4.7 密钥校验 / 计时 / 审计

- 存储哈希：`PBKDF2-HMAC-SHA256, 600_000`（`:52, 73-79`）；校验用 `hmac.compare_digest` 比较派生值（`:97-98`）；迭代数限制在 100k–5M（`:90-92`），salt ≥8 字节、digest=32 字节（`:93-95`），格式错误/异常一律 False（`:84-100`）。错误 key 与正常 key 走同一条 PBKDF2 路径（无用户名枚举问题，这里只有一个 key）。
- 登录失败响应不区分“key 不存在/格式错/错误 key”；`time.sleep(0.6)` 默认用于拖慢失败（`:581-582`）。未在失败响应中回显 key 或摘要。
- 审计事件 `login_success/login_failed/login_blocked/logout/service_ready` 只写 `ts,event,ip,ua≤180,sid8(sha256前8)`（`:413-421, 575-580, 596, 612`）；实测 `test_audit_log_does_not_contain_key` 通过（正确 key 与错误 key 均未出现在日志）。`sid8` 不可逆；UA 截断 180；`json.dumps` 转义换行，无日志行注入。
- 失败计数实现（单线程视角）：5 次/IP → 10 分钟（`:248-256`，使用 `window_s=600`）；全局 20 次/5 分钟 → 锁 15 分钟（`:228-235`）；锁定期即使正确 key 也 429（单线程下 `test_failed_attempts_are_rate_limited` 通过）；成功只清当前 IP 的 fails/lock（`:264-267`）。**并发语义的缺陷见 P1-1。**
- `_client_ip` 对 `CF-Connecting-IP` 做 `ipaddress` 校验后才采用（`:187-201`）；普通外网直连时 `remote_addr` 非回环 → 不采信 CF/XFF。该点正确；XFF 回退的问题见 P2-3。

### 4.8 其他核对

- `next` 只对 GET/HEAD 保留（`:488-489`），非安全方法未认证一律 next=`/`。
- 错误处理：未知 `/api/*` 未认证仍先 401（除公开项）；已认证后 404/413/500 仍走 Flask errorhandler（`app/server.py:7870-7882`），未发现把堆栈回显给未认证者的路径。
- `after_request` 的 `setdefault` 不会覆盖已有安全头；`Cache-Control` 对 `/login`、`/api/auth/*`、`/`、`/api/*` 是直接赋值。`Strict-Transport-Security` 只 `max-age=86400`、无 includeSubDomains/preload——临时 trycloudflare 域名足够，不是漏洞。
- `.gitignore` 已覆盖 `configs/remote_access_r904.json`（及 `.tmp`）和 `reports/logs/`；`git diff app/server.py` 确认仅新增 import 与 install 调用（外加原守卫上一行注释位置不变），无其他业务逻辑改动。

---

## 5. 测试盲区（现有 13 项通过，但没有覆盖以下）

1. 并发登录 burst（P1-1）；当前测试只有顺序循环 `test_failed_attempts_are_rate_limited`。
2. 被锁后 429 路径的审计写盘放大（P2-1）。
3. `Origin` 的 scheme/端口不一致；`Origin: null` 在**登录**接口。最终快照已补 `test_enabled_login_without_origin_is_forbidden`（缺 Origin 的登录 403）与 `test_global_limiter_blocks_after_20_failures`，但异 scheme/端口与 `Origin: null` 仍无测试。
4. `SAFETY_ALLOWED_HOSTS` + 隧道 Host/Origin 的完整路径；无测试证明默认绑定下隧道 Host 的 403 与配置后的 200。
5. `X-Forwarded-For` / `CF-Connecting-IP` 优先级与缺失 CF 头时的回退；IP 轮换。
6. 生产模式（Secure=1）`Set-Cookie` 是否含 `Secure`、名是否 `__Host-…`；测试 fixture 固定 Secure=0 且只查 HttpOnly/SameSite。
7. 非 `/api` 认证路由（`/twin/...`）的缓存头；302 的 no-store。
8. HEAD/OPTIONS/编码路径/双斜杠/尾斜杠/点段 fuzz（本次黑盒做了但仓库无回归）。
9. GET 副作用（`/api/alerts` tick、`/api/events` sync）的 CSRF 语义。
10. `/api/auth/logout` 的未认证、缺 Origin、错 Origin；`next` 的 XSS payload。
11. `Cache-Control`、`Referrer-Policy`、`X-Frame-Options` 在启用/关闭两种模式下的断言。
12. session 过期（绝对/空闲）边界、服务器重启后 cookie 失效、`sessions` 清理（另一审查也提到）。
13. 15s 后台轮询与 idle 计时的交互（P2-7）；用冻结时钟验证 >2h idle 在无轮询时 401、有轮询时仍 200。

---

## 6. 复现命令 / 证据（本机实测，全部在临时目录 + test_client）

> 以下不连接网络、不启服务/隧道；`SAFETY_REMOTE_ACCESS` 等仅设置在被 pytest/python 子进程环境里，没有改机器环境或业务源码。测试项目模板复用 `tests/test_remote_access_r904.py::_make_project` 的操作，config 由 `ra.new_remote_config(2)` 在临时路径生成，不是真实密钥。

- 单测：`python -m pytest tests/test_remote_access_r904.py -q -p no:cacheprovider` → `13 passed in 4.77s`（最终快照；初稿快照曾 5.00s）。
- 并发 burst：32 线程 + `threading.Barrier(32)`，每线程独立 `app.test_client()`，同一 `Origin: http://localhost`，错误 key；`SAFETY_REMOTE_LOGIN_DELAY_S=0`；结果 `{401: 32}`，`0.52s`；随后正确 key → `429 Retry-After: 900`。
- 审计灌水：5 次错 key 后日志 6 行；再 25 次被锁请求 → 31 行、25 条 `login_blocked`、`2658 bytes`。
- Host：默认 allowed_hosts 下 `GET /login` + `Host: abc.trycloudflare.com` → 403；设 `SAFETY_ALLOWED_HOSTS=abc.trycloudflare.com` 后 → 200。
- Origin：登录后 `/api/analyze`（无文件）分别带 `Origin: http://localhost`、`http://localhost:9999`、`https://localhost` → 400（过了 Origin，到业务的“缺文件”400）；`http://localhost.evil.com`、`http://evil.example`、无头 → 403。隧道 Host 下 `Origin: http://abc.trycloudflare.com`、`https://abc.trycloudflare.com:8443` 登录 200，随后 `/api/analyze` 400。
- XFF：无 CF 头时 `X-Forwarded-For: 203.0.113.11` 5 次 → 都 401（未 429）；换 `203.0.113.22` 5 次 → 都 401；再用 `CF-Connecting-IP: 203.0.113.99` + 正确 key → 200（证明按 IP 的锁未建立，且 CF 头优先采用）。
- Cookie（Secure=1）：属性如上 §4.5；`Content-Type` 登录页 `text/html; charset=utf-8`；`X-Frame-Options: DENY`。
- 未认证矩阵 / fuzz 结果：见 §4.2。
- `next` URL 归一化：用 bundled Node `new URL(p, "https://abc.trycloudflare.com/")` 验证 `/%5cevil.example`、`/%2f%2fevil.example`、`/.%2e//evil.example` 等仍停留在 tunnel host；`///evil.example` 在浏览器语义下会去 evil，但 `_safe_next` 已先返回 `/evil.example`（外站路径被削掉），原 payload 不能直接到达 `location.replace`。
- idle 轮询：冻结 `remote_access_r904.time.time` 后，无轮询 `+7300s` → `/api/status` 401；重新登录、`+7000s` → `/api/cost/summary` 200、再 `+300s` → `/api/status` 仍 200（`session_hours=12`、默认 idle=120min）。
- 未执行：真实 `cloudflared`/公网 URL、真实微信 WebView、真实 4397 全量测试、真实 key 的 rotate/使用。这些不是本次只读范围内可以验证的。

---

## 7. 上线前检查（本审查视角的最小清单）

- [ ] 修 P1-1，并让并发回归测试成为门禁（burst 内被允许的验证次数必须 ≤ 限额）；PBKDF2 设置全局并发上限。
- [ ] 修 P2-1（被锁 → 不逐条写审计；日志轮转）与 P2-5（所有认证响应 no-store）。
- [ ] **保持 `SAFETY_REMOTE_COOKIE_SECURE=1`（默认）**；不要把 `=0` 当生产/隧道排障开关。审查快照里 `=0` 已改用普通 cookie 名（原 P2-4 的 `__Host-` 冲突已修），但非 Secure 仍只应测试用。
- [ ] `SAFETY_ALLOWED_HOSTS` 只加本次真实的 `*.trycloudflare.com` 裸主机名（精确、小写、无 scheme/端口/通配），每次 Quick Tunnel 换域名都要更新并重启；不要 `--http-host-header` 改成 127.0.0.1。
- [ ] 先门禁实例（只绑 127.0.0.1）并通过匿名 `/api/status` = 401、`/api/auth/status` = 200 的断言，再开隧道；任何时刻匿名 `/api/status` 不是 401 就不发链接（r904-tunnel 的红线）。
- [ ] 真机微信验收：登录页 200、浏览器接受 `__Host-` cookie、登录 POST 与至少一个写请求（带 Origin）成功；如被 403，先查是否剥了 Origin/Referer，不要关 Secure/不要削弱 Origin。
- [ ] 密钥只走私聊/当面，不与 URL 放同一渠道；怀疑泄露就 rotate 并重启（旧会话/旧 key 失效）。
- [ ] 留意 429 的 `Retry-After`、审计日志体积与 `login_blocked` 刷量；全局锁是需求内设计（见 r904-tunnel），不能把“连续错 20 次锁全站”当作误报。

---

## 8. 报告边界

- 本报告只以 2026-12-24 的审查快照（src `E6C9346F347BB405…` / tests `A599C36F14323E0F…`，见上表）与上述实测为据；不覆盖旧 UI 业务逻辑缺陷、旧 API 的 XSS/授权问题，也不对真实 Cloudflare 边缘缓存/微信 WebView 做保证。
- “没有找到”仅指本次审查覆盖的路径与测试；P0 为无，不等于证明全仓库不存在其他问题。
- 报告只新增本文件，未改业务源码、测试、服务或隧道，未执行 git commit。
- **快照漂移提示**：本报告结论与全部行号锁定在 src `E6C9346F347BB405…` / tests `A599C36F14323E0F…`。交付后我观察到工作区继续被修改（约 01:33 的 src 已是 `9611F575DB2DF704…`，出现 `auth_slot` 串行化 PBKDF2、`SAFETY_REMOTE_PUBLIC_ORIGIN`、`request.stream.read(16385)` 等新代码，并移除了旧 `idle` 字段）。这些**未在本报告覆盖/复测**；若要放行该更新后的版本，应基于新 hash 重跑并发、完整 Origin、缓存头与 idle/绝对过期回归，不能把本报告的 P1-1 仍成立直接套到新代码。

---

## 9. 修复后快照复核（lead 修复后，只读）

**复核快照**：src `1AF126ED48DF86AB368B9ADBE89A2B4F376FBCAB6B70EF9220B52E10640D4EDC`（653 行）、tests `09E2FB09E36A7A3522DCFAE390A319BD9CDA228B0165C38072E75C63A4D68AB2`（278 行）。仍只用临时目录 + Flask `test_client`，未改源码/服务/隧道。`python -m pytest tests/test_remote_access_r904.py -q -p no:cacheprovider` → **15 passed in 6.62s**。

| 原问题 | 复核结论 | 本轮实测 |
|---|---|---|
| P1-1 并发限流竞态 | **关闭** | `threading.Barrier(32)` 同时发 32 个错误 key（生产默认 delay 0.6s）：状态 `{401: 1, 429: 31}`，0.75s；429 的 error_code 为 `login_busy`。随后串行错误 key：`[401,401,401,401,429]`（整轮真正做 PBKDF2 的 401 仅 5 次）；此时正确 key 也 429。`auth_slot` 非阻塞锁已阻止并发叠加。 |
| P2-2 Origin 只比 hostname | **关闭** | 不设 `PUBLIC_ORIGIN`、请求 base=https：同源 200；异端口 `:8443`→403；`http://`→403；异 host→403；已登录 `POST /api/analyze` 同源 400、异端口/http 403。设 `PUBLIC_ORIGIN=https://<host>` 且模拟 cloudflared 上游为 http：https Origin 登录 200，`http://`/`:8443`/异 host 均 403。 |
| P2-1 429 审计可灌 | **关闭** | 锁住后再发 25 次被锁请求：审计行数 6 → 6（无新增），`login_blocked` 计数 0；日志事件仅 `login_failed`、`service_ready`。 |
| P2-7 15s 轮询让 idle 失效 | **关闭（按新口径）** | 冻结 `time.time`：登录后 `+3h` 请求 `/api/cost/summary` 仍 200（idle 已不再存在，不是续期证明）；`+43190s` 仍 200，`+43201s` `/api/status`→401 且 `/api/auth/status.authenticated=false`。旧 `idle_s`/`last` 代码已移除，仅保留 12h absolute。**注意“2h idle”这一需求现在不再实现**，只能按“12h 绝对过期”验收。 |
| P2-5 非 /api 响应缺 no-store | **关闭** | 已登录 `/api/status` 与 `/` 均 `Cache-Control: no-store`；`after_request` 除 `robots`/`favicon` 外无条件设置。 |
| P2-6 GET 副作用可顶层导航 CSRF | **关闭（现代浏览器路径）** | 已登录带 `Sec-Fetch-Site: cross-site` 的 `GET /api/status`→403 `remote_cross_site_blocked`；同站→200；跨站 `/` 页面仍可打开（200）。该防线依赖浏览器发送 `Sec-Fetch-Site`（现代 Chromium/Safari/Firefox 支持）；不发该头的旧客户端仍可访问，GET 的副作用最好仍按原报告建议移到 POST/定时器。 |
| P2-3 无 CF 头时信 XFF 回退 | **仍在**（P2，非 P1） | 代码仍有 `X-Forwarded-For` 首项回退（`src:202-203`）；本轮未改。正常 Cloudflare 流量下 `CF-Connecting-IP` 优先，该回退只在本地回环且无 CF 头/非法 CF 头时生效（原报告 P2-3 的条件性判断不变）。 |

**还有三点注意（非 P0/P1）**：

1. `auth_slot` 全局串行后，一个失败请求在 PBKDF2 + 默认 0.6s sleep 期间会让其他登录请求得到 429 `login_busy`；这是用可用性换限流正确性的取舍。实测 32 并发中只有 1 个真正校验，剩余立即 429；未发现并发绕过，是否接受短暂 overlapping 用户被 `login_busy` 拒绝由产品判断。
2. 隧道必须设置 `SAFETY_REMOTE_PUBLIC_ORIGIN=https://<本次域名>`（默认 443 时不写端口）；否则 cloudflared 上游是 http、浏览器 Origin 是 https，会被 403。该环境变量只接受精确字符串（`rstrip("/")`、小写）；换 Quick Tunnel 域名要同步更新。
3. 本轮复测未发现剩余 P0/P1；结论仅针对上述 `1AF126ED…` 快照的指定回归项，不是对修复后全量代码的重新完整审计。
