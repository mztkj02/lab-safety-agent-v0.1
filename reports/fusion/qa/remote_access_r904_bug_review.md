# r904 单专属密钥远程访问：bug / 兼容性 / Flask 行为 / 测试盲区复审

- 复审人：`r904-bugs`（独立代码审查/QA；只读审查，未改业务源码，未启动/停止服务或隧道，未 git commit）
- 复审时间：2026-12-24（Asia/Shanghai）
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 最终复审快照（源码已由 lead 冻结；SHA-256 前 16 位）：
  - `src/remote_access_r904.py` `E6C9346F347BB405`（613 行，27994 B，mtime 01:19:57）
  - `tests/test_remote_access_r904.py` `A599C36F14323E0F`（219 行，9069 B，mtime 01:20:03）
  - `scripts/remote_access_key_r904.py` `775184C5F6F0CE84`（69 行，2510 B，mtime 01:18:42）
  - `app/server.py` `3846441048E2931D`（439281 B，mtime 01:13:53）
  - `docs/REMOTE_ACCESS_r904.md` `7A966BB85FC9BB96`（69 行，6380 B，mtime 01:20:40）
- 运行环境：Flask 3.1.3 / Werkzeug 3.1.9 / pytest 9.2.0；`src/main.py` 的 `serve` 路径使用 Flask/Werkzeug 线程服务器（`docs/REMOTE_ACCESS_r904.md:59` 明确写明单进程 `threaded=True`）。
- 审查期间 01:17–01:20 源码曾被 lead 并发更新（修 `Secure=0` 时 `__Host-` 前缀被浏览器拒、测试改为 `app.config["SESSION_COOKIE_NAME"]` 等）。本报告**只针对上列最终快照**；旧的 `__Host` + `Secure=0` 问题在当前快照已修复，不再作为活跃缺陷列出，仅在“已验证行为”中说明。

## 结论

- **P0：未发现**（未发现无需认证即可读写业务接口、签名绕过、密钥泄露或数据丢失路径）。
- **P1 × 3**：登录限流并发可绕过并占满线程；后台轮询让 2 小时 idle 失效；`rotate` 后运行中服务仍接受旧密钥/旧会话（与 CLI/文档“立即失效”矛盾）。
- **P2 × 5**：Origin 仅比 hostname（scheme/port/IPv6）；登录 16 KB 限制可被无 Content-Length/chunked 绕过；CLI `--hours` 逻辑与校验；过期会话字典不主动清理；配置哈希/密钥/时长校验偏弱。
- 定向测试命令已运行：`.\\.venv\\Scripts\\python.exe -m pytest -q tests\\test_remote_access_r904.py` → **13 passed in 10.19s**。
- 已知重叠：`r16-closure` 的 runtime stability addendum 也记录 rotate / 会话清理 / SPA 401 / 启动器就绪探测；本报告保留独立复现，便于交叉核对。Cloudflare Tunnel 上线顺序、8010 门禁实例、Host allowlist 等由 `r904-tunnel` 报告覆盖，本报告不重复。

---

## P1

### P1-01 登录限流是“先 check、哈希校验后才 fail”，并发请求可超过 5 次/20 次上限并占住线程

- **位置**：`src/remote_access_r904.py:212-267`（`LoginLimiter`）、`src/remote_access_r904.py:536-538`（只 check）、`:558-579`（PBKDF2 校验、成功/失败才更新计数）、`:581-582`（失败后 sleep）。
- **问题**：每 IP 和全局计数只在 `verify_access_key()` 返回失败后写入。PBKDF2 600,000 次在本机约 **0.118 s/次**；线程服务器上，同一时刻到达的并发请求都在计数为 0 时通过 `check()`/`check_global()`，随后各自完成 PBKDF2、各自返回 401，最后才把失败数累加。因此“600 秒内 5 次失败 → 锁 10 分钟、全局 20 次 → 锁 15 分钟”只对串行请求成立；并发批次的猜测次数等于并发数（可远大于 5/20），同时 0.118 s PBKDF2 + `time.sleep(delay_s)` 会占住工作线程，带来 CPU/线程耗尽风险。
- **复现（进程内 test_client，不改源码；N=10 个线程各建 client，全部发同一个 IP 的错 key；仅在本进程把 `ra.verify_access_key` 换成先 `threading.Barrier(10)` 再返回 False，以稳定制造并发窗口）**：
  ```text
  concurrent wrong-key attempts N=10 statuses=[401 × 10] -> 401_count=10 (MAX_FAILS=5)
  next sequential wrong attempt -> 429
  one real PBKDF2 verify/hash cost ~= 0.118s
  ```
  即使不替换校验函数，真实 0.118 s 窗口也足够让同时发出的请求重叠；替换 barrier 只是把竞态确定化。同样竞态适用于全局计数（20 阈值）和不同 IP 的并发。
- **影响**：在线猜测专属密钥的次数上限失效；攻击者无需登录即可让大量线程停在 PBKDF2/`sleep` 上，降低正常用户可用性。
- **修法（最小且正确）**：
  1. 在 `LoginLimiter` 中先“预占次数”再做昂贵校验：新增 `begin(ip)`，在同一把锁内检查 `失败时间戳 + in_flight` 是否达到每 IP/全局阈值，未达到就 `in_flight += 1` 返回放行；达到则返回 429 和 `Retry-After`。
  2. `verify_access_key()`、`time.sleep(delay_s)` 都在锁外执行。失败时把该预占转为失败时间戳；成功时释放预占并执行现有的每 IP 清零（注意不要清掉全局计数，除非产品明确要求）。
  3. 延迟可保留在锁外；更稳妥是对失败响应使用统一延迟并给并发线程数加保护。
  4. 回归测试：并发 N>5 个错误请求，断言最多 5 个返回 401、其余为 429；不同 IP 并发 N>20 个请求，断言最多 20 个进入校验。
- **为什么 P1**：认证前唯一防暴力猜解的控制可被稳定绕过，且附带线程耗尽面。

### P1-02 `_session_authed()` 对每个请求刷新 `last`，现有 UI 每 15 秒轮询 `/api/cost/summary`，开着标签页时 2 小时 idle 永远不触发

- **位置**：`src/remote_access_r904.py:431-441`（每个通过会话校验的请求执行 `ent["last"] = now`）、`:601`（`/api/auth/status` 也会刷新）；`ui/index.html:2435-2441`（`boot()` 在 `state.live` 时无条件 `setInterval(loadCostSummary, 15000)`）、`:5779-5782`（`loadCostSummary` 调 `/api/cost/summary`，无可见性判断）。
- **问题**：产品口径是“12 小时绝对过期 + 2 小时空闲过期”（`docs/REMOTE_ACCESS_r904.md:47`）。空闲应从用户活动起算，但后台轮询是认证请求，会把 `last` 刷新为当前时间。只要 Remote 登录后的旧界面标签页开着，15 秒一次的花费轮询就让会话一直“活跃”，idle 失效；实际只剩 12 小时绝对过期。`/api/auth/status` 的探测同样会续期。
- **复现（`session_hours=12`、`SAFETY_REMOTE_IDLE_MINUTES=120`，仅在测试进程内替换 `ra.time.time` 为单调递增的假时钟；`ui/index.html` 的轮询路径 `GET /api/cost/summary` 为真实请求）**：
  ```text
  login at t0 -> 200
  t0+7100s  GET /api/cost/summary -> 200
  t0+7115s  GET /api/cost/summary -> 200
  t0+10700s GET /api/cost/summary -> 200
  t0+11340s GET /api/status        -> 200   （距登录 3h09m，期间无人工操作，仅后台轮询）
  t0+14300s GET /api/cost/summary -> 200
  t0+14301s GET /api/cost/summary -> 200   （距首次轮询已 > 2h）
  t0+21501s GET /api/cost/summary -> 200   （距登录约 6h）
  t0+12h+5s GET /api/status        -> 401   （绝对过期仍有效）
  ```
  注意：`GET /api/status` 自己也会刷新 `last`，所以上面的检查必须在先前轮询后、且时间单调递增时做；`+11340s` 能返回 200 已证明登录后 >2h 无人工操作仍未过期。`+14301s`、`+21501s` 证明持续轮询可一直续到 12h。
- **影响**：安全性上，共享密钥登录后的浏览器无人值守可达 12 小时；功能上，期望的 2 小时空闲退出不存在。
- **修法**：
  - 把“认证有效”与“记录用户活动”分开：`GET/HEAD` 后台轮询不更新 `last`；仅页面导航、用户主动触发的 API（尤其是状态变更请求）更新。
  - 最稳妥：前端在 pointer/key 等真实用户事件后带显式活动标记（自定义 header 或单独 `POST /api/auth/activity`），服务端仅在标记存在时刷新 `last`；轮询接口不更新。
  - 最小修复：至少将 `GET /api/cost/summary`、`GET /api/auth/status`（以及无用户交互的轮询路径）排除在续期之外；但还有 bench/video/stream 等条件轮询，单靠路径白名单易漏，仍建议显式活动信号。
  - 回归测试：假时钟推进 >idle 期间调用后台轮询路径，断言会话仍过期；调用一次带用户活动标记的请求，断言会话续期。

### P1-03 `rotate` 只改磁盘配置；运行中服务仍接受旧 key、旧会话，CLI 却打印“旧密钥和旧会话已失效”

- **位置**：`src/remote_access_r904.py:380-394`（配置只在 `install_remote_access` / 应用启动时读一次，`key_hash`、`fingerprint`、`SECRET_KEY`、`session_hours` 被闭包捕获）、`:397-405`（`sessions` 也是该实例内存）；`scripts/remote_access_key_r904.py:48-49,63-64`（写文件后直接打印旧密钥/旧会话已失效）；模块注释 `src/remote_access_r904.py:28` 和 `docs/REMOTE_ACCESS_r904.md:40` 同样声称“立即失效”。
- **复现（同一进程先 `create_app`，旧 key 登录；随后用 `new_remote_config()` 生成新 key/新 secret 覆盖同一 `configs/remote_access_r904.json`，模拟 CLI `rotate`；再 `create_app` 新实例模拟重启）**：
  ```text
  旧 app 用旧 key 登录: 200；旧会话 /api/status: 200
  --- 覆盖配置文件后、未重启旧 app ---
  旧 app 旧会话 -> 200
  旧 app 旧 key 新客户端登录 -> 200
  旧 app 新 key 新客户端登录 -> 401
  --- 新建 app 实例（等价于重启）---
  旧会话 cookie -> 401
  旧 key -> 401
  新 key -> 200
  ```
- **影响**：管理员在怀疑密钥泄露时按文档/CLI 轮换，看到“旧密钥和旧会话已失效”，但正在运行的远程门仍接受旧 key 和旧 cookie，直到有人重启进程；这会给运维错误的安全感。单进程、单实例部署下必然出现。
- **修法**：
  - 最低限度：改 CLI 输出和文档为“配置已写入；**重启远程服务后**旧密钥/旧会话才失效”，并给出重启步骤，避免虚假保证；`rotate` 不应在未重启时声称失效。
  - 若要求“轮换即撤销”：运行中服务在每次登录/会话校验前检查配置文件的 mtime/内容（或提供受保护的 reload 信号），发现 `key_hash`/`session_secret`/`fingerprint` 任一变化即原子替换 `key_hash`/`fingerprint`、清空 `sessions`，并切到新 `SECRET_KEY`；也要更新 `session_hours`。注意与并发请求加锁，解析失败时保留旧配置并审计，避免半写配置导致拒绝服务。
  - 回归测试：运行中实例覆盖配置（或调用 reload）后，旧 key 401、旧会话 401、新 key 200；并测一次损坏新配置时旧配置不被半替换。
  - `r16-closure` 运行期补充也有此项，可交叉引用。

---

## P2

### P2-01 `_origin_ok()` 只比较 hostname，忽略 scheme 和 port（且 `request.host.split(":")` 对 IPv6 错误）

- **位置**：`src/remote_access_r904.py:446-461`（`host = request.host.split(":")[0]`；`got = urlsplit(val).hostname == host`）；旧 `guard_local_host` `app/server.py:1851-1857` 同样只把 Origin 的 hostname 与 allowlist 比。
- **问题**：文档称“所有写方法要求 Origin/Referer 的主机等于当前 Host”（`docs/REMOTE_ACCESS_r904.md:48`），但这不是同源（same-origin）校验。`https://lab.example` 的 Host 会接受 `Origin: https://lab.example:8443`（不同端口）和 `Origin: http://lab.example`（不同 scheme）。旧 API 的 SameSite=Lax 能挡住多数跨站场景，但同主机不同端口（尤其本机 localhost 上另一个端口上的恶意页面）属于 same-site，会带 cookie；`Origin` 检查是第一方 CSRF 防线，不应放行。另：`Host: [::1]:8000` 时 `split(":")[0]` 得 `[`，合法 IPv6 本机请求会被拒（旧 guard 也有同样问题）。
- **复现（allowlist 加入 `lab.example`；`base_url=https://lab.example`，先带 `Origin: https://lab.example` 登录；已登录客户端向业务路由 `POST /api/twin {}` 发请求）**：
  ```text
  Origin: https://lab.example        -> 400 （正常：Origin 通过，进入业务处理，{} 被业务拒绝）
  Origin: https://lab.example:8443   -> 400 （应为 403；跨端口 Origin 被放行）
  Origin: http://lab.example         -> 400 （应为 403；scheme 不同被放行）
  Origin: https://evil.example       -> 403 （旧 Host/Origin 白名单拦截）
  ```
  400 是 `api_twin` 对空 JSON 的业务报错，说明已过认证与 Origin 门；不是被 CSRF 门拒绝。
- **修法**：
  - 比较规范化后的三元组 `(scheme, hostname, effective_port)`，并把 `Origin: null`、畸形/带 userinfo 的 Origin 列为拒绝（`null` 已拒）。
  - **Cloudflare 代理注意**：cloudflared 终止 TLS 后转发到本机通常是 HTTP，`request.scheme` 可能是 `http`，而浏览器正确 Origin 是 `https://<tunnel-host>`。不要简单改成 `origin.scheme == request.scheme` 而破坏生产；应在可信代理配置下读取经认证的转发协议（如受控的 `X-Forwarded-Proto`/ProxyFix）或显式配置允许的外部 origin（scheme+host+可选端口），再做精确匹配。IP/端口用 `urlsplit("//" + request.host)` 或 Werkzeug 的 host 解析，避免 `split(":")`。
  - 测试：正确 Origin 放行；错 scheme、错端口、`null`、坏格式、Referer 回退（同 host 错端口/错 scheme 也拒）、IPv6 host。
- **为什么列 P2 而非 P1**：当前部署多数只有单一 443 入口且 SameSite=Lax 仍在，实际可利用面较窄；但它明确不符合“严格同源”的设计声明，建议作为安全加固优先项补上。

### P2-02 登录请求体 16 KB 限制只检查 `Content-Length`，缺失长度/chunked 传输可绕过

- **位置**：`src/remote_access_r904.py:531-535`（`int(request.content_length or 0) > 16384`）；随后 `:551-553` 才读 JSON/form。
- **问题**：`request.content_length` 来自 `Content-Length` 头，`Transfer-Encoding: chunked` 或无该头的请求为 `None`，被当成 0 放行；之后 `request.get_json()`/`request.form` 仍会读取完整请求体。文档第 49 行“登录 body 限制 16 KB”在代理不补齐 Content-Length 时不成立。请求体会先进入内存解析 JSON，再进入 PBKDF2（key 字段可做大），可被用于额外内存/CPU 消耗。
- **复现（test_client，`Content-Type: application/json`，错 key；前 3 个正常携带 Content-Length，后 2 个去掉 CONTENT_LENGTH 只提供 20000 字节输入流）**：
  ```text
  Content-Length=16383 -> 401 invalid_key
  Content-Length=16384 -> 401 invalid_key
  Content-Length=16385 -> 413 too_large
  no CONTENT_LENGTH, 20000-byte stream -> 401 invalid_key  （限制被绕过，请求体被读取并校验）
  no CONTENT_LENGTH raw wsgi.input   -> 401 invalid_key
  ```
  真实网络下对应 HTTP/1.1 `Transfer-Encoding: chunked`（或某些反代会去掉/改写 Content-Length）；本次按约束未起真实服务，用 WSGI 输入流模拟。
- **修法**：Flask 3.1.3 的 `request.max_content_length` 是可写属性（已确认有 setter）。在读取 body 前设置 `request.max_content_length = 16384`，并在 `get_json`/`form` 外层捕获 `werkzeug.exceptions.RequestEntityTooLarge`（或 Flask 413）返回现有 `{"ok": false, "error": "请求体过大", "error_code": "too_large"}` 413；也可用 `request.stream` 有界读取。保留 `Content-Length` 快速判断作为优化。测试补 16383/16384/16385、缺失 CL、chunked、非法/负 CL。
- **为什么 P2**：不会绕过认证，外层还有现有 64 MB `MAX_CONTENT_LENGTH` 等边界，但 16 KB 限制本身可被绕过且增加解析/哈希开销。

### P2-03 CLI `--hours` 无法把已有配置显式改回 12；0/越界值写到磁盘，启动行为不一致

- **位置**：`scripts/remote_access_key_r904.py:31`（`default=ra.DEFAULT_SESSION_HOURS` 即 12）、`:47`（`hours = args.hours if args.hours != 12 else (old_hours or 12)`）、`:48-49`（写配置）；`src/remote_access_r904.py:107-120`（`new_remote_config` 不校验范围）、`:137`（`raw.get("session_hours") or DEFAULT` 把 0 静默变 12）；CLI 模块说明 `scripts/remote_access_key_r904.py:5-6` 写了不存在的 `scripts\remote_access_r904.py`（实际文件名是 `remote_access_key_r904.py`）。
- **问题/复现（临时配置路径运行当前 CLI，仅打印摘要）**：
  ```text
  init --hours 2                         -> 0, SESSION_HOURS 2，配置 2
  rotate --hours 12（已有配置为 2）      -> 0, SESSION_HOURS 2，落盘仍是 2（显式 12 被当成“未指定”）
  rotate（不带 --hours）                 -> SESSION_HOURS 2（保留旧值，这部分符合预期）
  init --hours 0                         -> 0, SESSION_HOURS 0；落盘 0；load 时静默变 12
  init --force --hours 999               -> 0, SESSION_HOURS 999；落盘 999；之后 create_app 才抛 RemoteAccessConfigError
  ```
- **修法**：argparse 的 `--hours` 默认改为 `None`；`rotate` 仅在 `args.hours is None` 时继承旧值，显式传 12 就用 12；在 `new_remote_config` 或 CLI 写盘前校验 `1 <= hours <= 168`（`load_remote_config` 也一样，不要用 `or DEFAULT` 吞掉 0）；错误时非零退出且不覆盖配置文件。顺手修正模块 docstring 的脚本文件名。测试覆盖 init/rotate/no-flag/explicit-12/0/169，避免只测库函数。
- **为什么 P2**：不破坏默认 12h 初始化，但管理员实际使用的轮换入口存在静默错值/坏配置延迟到启动才暴露的问题；脚本完全无测试。

### P2-04 进程内 `sessions` 只在对应 sid 被再次访问时删除，过期/弃用条目会一直留在内存

- **位置**：`src/remote_access_r904.py:404`（`sessions = {}`）、`:431-441`（仅当请求 cookie 带着的 sid 命中且过期/idle 超时才 `pop`；无 sid、未命中或根本不带该 cookie 的过期项不会清理）、`:560-569`（每次成功登录新增 sid；只删除当前 cookie 携带的旧 sid）。全文件没有 sweep/上限。
- **复现（进程内 30 个不带 cookie 的 client 各用正确 key 登录一次；随后把假时钟推进 >1h 绝对过期，再只调用无 cookie 的 `/api/auth/status`；通过闭包读取只读计数）**：
  ```text
  after 30 logins from 30 cookie-less clients: sessions=30
  at +1h01m (past 1h abs expiry), before presenting any cookie: sessions=30
  expired entries still retained=8   （其余条目因登录耗时，exp 略晚于该假时间；全部仍保留）
  ```
  清掉浏览器 cookie、换设备登录、cookie 自然过期后不再访问，旧 sid 都不会被删除；长期运行进程字典单调增长。只有持有正确 key 的人能这样堆积（每次登录一次 PBKDF2），所以不是未认证 DoS，但仍是资源泄漏且让过期登记长期可被内存转储读出。
- **修法**：在 `sessions_lock` 内做机会式 sweep（例如每次成功登录或每 N 次会话校验/每隔固定时间，遍历并删除 `now >= exp` 或 `now - last > idle_s` 的条目；条目量小可接受），并加总量上限/淘汰策略；或在登录时清理所有过期项。测试推进假时钟后断言旧条目被清理、活跃条目保留。
- **为什么 P2**：需要有效密钥/登录行为，主要影响长寿命进程内存与清理语义；`r16-closure` 也覆盖此点。

### P2-05 `load_remote_config()` 对 `key_hash`/`session_secret`/`session_hours` 的校验弱于文档“配置损坏拒绝启动”

- **位置**：`src/remote_access_r904.py:123-145`：`key_hash` 仅 `startswith("pbkdf2_sha256$")`，不校验迭代数/salt/digest；`session_secret` 仅 `len >= 32`，不要求生成器实际使用的 64 hex；`:137` `int(raw.get("session_hours") or DEFAULT_SESSION_HOURS)`，0/False 走默认；`new_remote_config()` `:107-120` 不校验 `session_hours`；真正的 hash 格式检查只在 `verify_access_key()` `:82-100`。
- **复现（构造配置分别改一个字段，`load_remote_config` + `create_app` + 用原始 key 登录）**：
  ```text
  bad_hash: key_hash="pbkdf2_sha256$garbage" -> load/create_app 成功，loaded_hours=2；原 key 登录 401（所有登录都失败，但服务已启动）
  low_entropy_secret: session_secret="x"*32  -> load/create_app 成功；原 key 登录 200
  zero_hours: session_hours=0                 -> load/create_app 成功；loaded_hours=12（静默变默认，不是报错）
  ```
  文档 `docs/REMOTE_ACCESS_r904.md:54` 称“配置缺失/损坏时 create_app 直接抛 RemoteAccessConfigError，拒绝裸启动”。缺失文件/schema 错确实会抛（已验证），但上述损坏形态不会。
- **影响**：损坏 hash 时服务看似健康但无人能登录，排障困难；弱随机会话密钥如果由管理员手写/脚本生成错误，会削弱 cookie 签名；0 小时被静默改 12 小时不符合预期。没有认证绕过（坏 hash 是 fail-closed）。
- **修法**：抽一个共享的 `parse_key_hash()` 供 `load_remote_config` 和 `verify_access_key` 使用，校验算法、迭代次数范围、salt/digest 长度与 hex；`session_secret` 要求 64 位 hex（`bytes.fromhex` 后 32 字节；如要兼容旧配置可至少在启动日志显式警告非 64 hex）；`session_hours` 用 `if "session_hours" in raw and raw["session_hours"] is not None` 判断并拒绝 bool/非整数/范围外；`new_remote_config` 同样校验 1..168。加配置损坏各形态的启动失败测试。`scripts` 测试应确保坏值不写盘。
- **为什么 P2**：属于启动校验与可诊断性缺陷；不会直接导致未授权访问，但不符合“拒绝损坏配置启动”的声明。

---

## 已验证行为（兼容性 / Flask 行为，不作为缺陷）

### 默认关闭

- 未设置 `SAFETY_REMOTE_ACCESS` 时，`install_remote_access()` 在 `src/remote_access_r904.py:374-376` 立即 `return False`；只多了一次 `import remote_access_r904`（仅标准库 import + 常量/HTML，无 I/O）。
- 实测同一个 `_make_project` 临时工程：
  ```text
  disabled: secret_key=None cookie_name='session' lifetime=31 days enabled_cfg=None
  disabled: before_request=1 after_request=0 rules=91 log_dir_exists=False
  disabled: /api/status=200 /login=404 /robots.txt=404 /api/auth/status=404
  ```
  即默认关闭时仍是 91 条路由、无 remote hooks、没有创建 `reports/logs/remote_access_r904.log`，只有原有 `guard_local_host`；符合默认关闭要求。
- 启用后：规则 97 条（+6 个新路由），`before_request` 2 个、`after_request` 1 个，日志目录创建。新增规则无重复/覆盖既有 endpoint：
  - `/api/auth/login`（POST/OPTIONS）
  - `/api/auth/logout`（POST/OPTIONS）
  - `/api/auth/status`（GET/HEAD/OPTIONS）
  - `/favicon.ico`、`/login`、`/robots.txt`（GET/HEAD/OPTIONS）
- 对原 91 条规则中所有 33 条无路径参数的 GET 规则逐个匿名请求，结果全部为 302 或 401，**没有泄露 2xx/404 业务路由**；`/api/*` 匿名 401 JSON，`remote_auth_required`；其余页面 302 `/login?next=...`。带参数的静态/业务路由也由同一全局 `before_request` 在路由/视图前拦截（hook 不依赖匹配到 endpoint）。
- **hook 顺序**：`guard_local_host`（`app/server.py:1849-1857`）先注册，`remote_access_guard` 后注册，Flask 按注册顺序执行；因此 `SAFETY_ALLOWED_HOSTS` 必须包含隧道域名，否则匿名 `/login` 也会先在旧 guard 得到 403。文档 `docs/REMOTE_ACCESS_r904.md:23-26,38` 和 README 已写明这一点，属预期部署前置条件，不另列 bug。已有 404/413/500 errorhandler（`app/server.py:7870-7882`）未改动；remote 的 401/403/429 都是直接返回 Response，不经过 errorhandler；认证后的 404 仍由旧 404 JSON handler 返回。静态 catch-all `/<path:filename>` 在原位置，新增静态规则注册在其前，两者无冲突。
- 项目 `src/main.py` 的 `serve` 真正启动路径为 Flask/Werkzeug threaded server；但本次按只读约束**没有启动服务/隧道**，也没有做公网或真实浏览器 E2E（`docs` 本身也把公网实测列为待办）。

### Cookie 名称、Secure 与 Flask test client（最终快照）

- 当前代码 `src/remote_access_r904.py:384-394`：`safe_cookie` 按 `SAFETY_REMOTE_COOKIE_SECURE`（默认 1）决定：
  - `Secure=0`：cookie 名 `labscope_remote_insecure_test`（不是 `__Host-...`），避免浏览器 `__Host-` 前缀强制 Secure 而被拒；实测 `Set-Cookie` 属性为 `Expires=...; HttpOnly; Path=/; SameSite=Lax`，无 `Secure`；Flask test client `get_cookie(name)` 为真，随后 `/api/status` 200。
  - `Secure=1`（默认）：cookie 名 `__Host-labscope_remote`，`Set-Cookie` 属性包含 `Secure; HttpOnly; Path=/; SameSite=Lax`，`SESSION_COOKIE_DOMAIN=None`、`Path=/`，满足 `__Host-` 规则；Flask test client（默认 http `localhost` 或 `https://localhost` 均可）`get_cookie(__Host-labscope_remote)` 为真，随后可 200。注意 Werkzeug test client **不执行浏览器对 `__Host-`/Secure 的实际强制**，所以单测不能替代真实浏览器；真实浏览器必须经 HTTPS，且 `Secure=1` 时 HTTP 本机/局域网 IP 不保证可用（Chrome 对 localhost 有特殊视作安全上下文的行为，但 `__Host-` 仍要求 Secure 属性且由 HTTPS 设置；本次未做浏览器实测）。
  - `c.get_cookie(ra.COOKIE_NAME)` 仅适用于 Secure=1 分支；`Secure=0` 时实际名不是 `ra.COOKIE_NAME`，当前测试已改为 `app.config["SESSION_COOKIE_NAME"]`，正确。若测试/运维脚本硬编码 `ra.COOKIE_NAME` 取 cookie，在安全关闭测试模式下会得到 None。
- 真实浏览器 HTTPS 的生产属性结论：默认 `Secure=1` 时名字、Secure、Path=/、无 Domain、HttpOnly、SameSite=Lax 均为期望组合，Flask 3.1.3 按 config 写出；按 RFC 6265bis `__Host-` 可被 HTTPS 浏览器接受。仍建议上线前按 tunnel 报告做真实 HTTPS/手机浏览器验收。

### 其他

- `verify_access_key()` 的异常路径返回 False（`src/remote_access_r904.py:82-100`），`next` 仅允许站内相对路径且拒绝反斜杠/换行/`//`/scheme/netloc（`:163-184`），现有测试覆盖常见恶意值；`logout` 实际删除 sid 并 `session.clear()`，被偷 cookie 重放测试通过。未发现密钥进入审计日志或配置（现有测试通过；本报告未打印任何密钥/cookie）。短期测试生成的 key/cookie 全部只存在于临时目录/子进程内存。
- 重复登录语义：当前成功登录只删除请求 cookie 携带的旧 sid（`:560-563`），新建 sid；同一浏览器重复登录会撤销自身旧会话，其他设备/其他未携带旧 cookie 的会话仍有效。文档未承诺“单会话”，因此不作为 bug，但需要设计确认；测试未覆盖该语义。

---

## 测试覆盖与盲区

### 当前覆盖（13 个测试，全部通过）

`tests/test_remote_access_r904.py` 现测：默认关闭 `/login`、`/api/auth/status` 404；开启后匿名 `/` 302、`/api/status` 401、`POST /api/analyze` 401；错 key 401/对 key 200 + cookie 含 HttpOnly/SameSite + 后续 200；登录缺 Origin 403；无 Origin 的已登录写请求 403、带同源 Origin 可过；`next` 恶意值归 `/`、合法深链接保留；登出后 401；被偷 cookie 在 logout 后失效；5 次失败后（同 IP 串行）429；审计不含误输入 key；hash verify 基本 API；`LoginLimiter.fail_global` 单元测试；robots/status 公开。

**未覆盖的关键点（均有具体缺陷或风险）**：

1. **会话过期**：无绝对 12h、idle 2h、过期后 cookie/字典状态测试；无“后台轮询是否续期”测试；无服务重启/密钥轮换后旧 cookie 失效测试（r16 补充也在补运行期项）。
2. **限流并发与路由级全局限流**：只有串行同 IP 500 的连续 5 次测试，以及 `LoginLimiter` 的单元测试；无并发 6+ 请求（P1-01）、无跨 IP 触发全局 20 次后 429 的端到端测试、无 `_client_ip` 的 CF-Connecting-IP/XFF 分支测试。文档说覆盖“全局限流”，实际只是类单元测试，需明确。
3. **Origin**：只有完全缺少 Origin 登录 403；无错误 Origin host、`Origin: null`、错 scheme/port（P2-01）、Referer 回退、logout 错 Origin、Origin 为空字符串/畸形、多 Origin 头等测试。
4. **request.content_length**：完全无边界/缺失 CL/chunked/表单体测试；本次手动探到 16384 过、16385 413、缺失 CL 20000 字节绕过（P2-02）。
5. **Cookie 安全分支**：fixture 永远 `SAFETY_REMOTE_COOKIE_SECURE=0`；未测试默认 Secure=1 的 cookie 名/Secure/HttpOnly/Path/无 Domain、test client HTTPS 发送、`__Host` 前缀；未测真实浏览器（只能上线验收）。`c.get_cookie` 断言目前只在测试名 `labscope_remote_insecure_test` 上间接覆盖（`test_logout_revokes_stolen_cookie_replay` 使用 `app.config["SESSION_COOKIE_NAME"]`）。
6. **next 边界**：现有值覆盖常见开放重定向；未测 2000/2001 长度、控制字符/编码反斜杠、`/login?` 变体、`next` 是 `/api/auth/logout` 等站内危险路径；未实际跟随 `/login?next=` 验证重定向到安全目标。
7. **配置/启动/CLI**：无配置缺失、schema 错、损坏 key_hash、弱 secret、session_hours 0/1/168/169、环境变量覆盖、CLI init/rotate/no-flag/explicit-12/0、`--key-out` 行为的测试（P2-03/P2-05）；`--key-out` 属于明文落盘，测试需确保日志/报告不打印其内容。
8. **会话清理**：无“多个 client 登录后过期/清理”的测试（P2-04）；无重复登录同/异客户端旧 cookie 行为测试。
9. **只读路由覆盖**：本次一次性检查了 33 条具体 GET 规则；测试套件只抽查 `/`、`/api/status`、`/api/analyze`，未自动遍历 `app.url_map` 做所有非公开规则匿名必须 302/401 的快照，也未测允许 host 后 `/login` 的 Host/Origin 先决条件。
10. **UI 集成**：无自动测试证明 401 JSON 触发 `/login` 跳转或 UI 轮询不续期（r16 负责补充）；无登录后退出按钮/清理 cookie 的浏览器流程测试。当前 UI 代码未出现 `/api/auth/logout` 调用，用户无法从界面主动登出（只能清 cookie/过期/调 API）。

---

## `git diff` / 范围检查

- 审查时 `git status --short -uno` 中与 r904 **直接相关**：
  - `M .gitignore`：diff 实际 +3 行 = 1 行注释 + 2 行 pattern（`configs/remote_access_r904.json`、`configs/remote_access_r904.json.*`），不是用户描述的恰好 2 行；`git check-ignore -v --no-index` 对配置和 `.tmp` 均命中 `.gitignore:123-124`。本地 `configs/remote_access_r904.json` 当前不存在。
  - `M app/server.py`：+5 行（1 行 import + 2 行注释 + 1 行注释 + 1 行 `install_remote_access(app, project_root)`，位置 58、1859-1861 附近）；无删除，无其他改动。
  - `M README.md`：+2 行，其中一行是 r904 文档链接（`docs/REMOTE_ACCESS_r904.md`），另一行是依赖清单说明（`flask、opencv…`），后者与 r904 关系不明确，提请注意范围。
  - 新未跟踪文件：`src/remote_access_r904.py`（613 行）、`scripts/remote_access_key_r904.py`（69 行）、`tests/test_remote_access_r904.py`（219 行）、`docs/REMOTE_ACCESS_r904.md`（69 行）。`docs/REMOTE_ACCESS_r904.md` 和 README 文档链接未在最初任务清单里，但属于 r904 交付文档。
- **非 r904 的已有改动（未回滚、不属于本次审查结论）**：`knowledge/lab_kb.json`（+14/-2，built_at/risk_types/风险类型）、`reports/fusion/resident_optimizer/fp_gate/STATUS.md`、`reports/fusion/resident_optimizer/risk_recall/STATUS.md`、以及 `reports/fusion/resident_optimizer/openvocab/` 下 4 个被删除的报告/模板文件（`git diff --stat` 共显示 9 个 tracked 文件改动，其中很多删除行）。工作区还有大量既有未跟踪报告/文件；没有证据表明这些由 r904 引入，本次未触碰/回退。提交前应只暂存上列 r904 文件，避免把无关删除/知识库改动带入。
- 没有修改业务源码、启动/停止服务或隧道、git commit；本次唯一写入仓库的文件是本报告。临时探针均在系统临时目录的临时工程中运行，未写入项目配置或报告目录（除本文件）。

## 复审限制

- 未运行全量 pytest（按任务只跑定向模块）；未启动真实 HTTP 服务或 Cloudflare 隧道，未做真实浏览器/手机浏览器检查（按只读任务约束）。并发与时钟探针使用 Flask test client / 进程内 monkeypatch（仅测试进程、不改文件）来稳定复现时序；真实部署仍需按 `r904-tunnel` 的报告在启用远程门后做公网/HTTPS/浏览器验收。
- 源码在审查早期被 lead 更新过，已按 lead 通知以最终冻结快照（上列 hash）重读并重新运行全部探针和定向 pytest；若之后还有修改，相关行号和结论需重新核对。
