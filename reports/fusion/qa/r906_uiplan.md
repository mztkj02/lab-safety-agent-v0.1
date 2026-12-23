# r906 多账号 UI 改造最小落点（只读侦察）

- 日期：2026-12-24（Asia/Shanghai）
- 仓库：`D:\XHHinfo\projects\lab-safety-agent-v0.1`
- 侦察快照：`ui/index.html` = 7565 行 / 504850 bytes（mtime 2026-12-24 01:48:49）；`app/server.py` 约 8099 行。行号随并行改动会漂移，补丁请以「锚点文本」为准。
- 纪律：未改任何源码、未启停服务/隧道；本报告是唯一落盘文件。**所有代码均为草案，未应用到源码，未做浏览器实测。**
- 契约来源（本报告的 UI 假设）：
  - r906-accounts 2026-12-24 消息：仅 `SAFETY_ACCOUNTS_R906=1` 时接管；`GET /api/auth/status` 登录后返回 `user{ id,username,display_name,role,must_change_password,... }` 和 `csrf_token`；**所有非 GET/HEAD/OPTIONS 请求需 `X-CSRF-Token`**；仅 `admin` / `member` 两种角色；无任何 HTTP 初始化管理员接口，只能本机 CLI `python src\accounts_r906.py init-admin --root . --username admin --display-name 管理员`（getpass 输入、≥12 位、仅空库）。
  - 同一消息：账号模块**不自动覆盖业务路由的 reviewer**，只提供 `flask.g.user` / `get_authenticated_user()` / `g.csrf_token` 和 `register_audit_sink`。
  - r906-audit 实际落盘（`src/audit_r906.py`，2026-12-24 02:03，1173 行）：`GET /api/audit/recent?after=<非负 id>&limit=<1..200>`；`limit` 默认 100、>200 截为 200、非法 400；返回 `{ok:true, items, latest_id, has_more, has_gap, has_older, limit, after}`；`items` **始终按 id 升序**。无 `after` 返回最近 N 条；有 `after` 返回 `id>after` 的升序最多 `limit` 条；`has_more=true` 表示满页且 `items[-1].id < latest_id`，此时 `has_gap` 也是 true（同义，表示还要用末条 id 继续追，不代表数据空洞）；初始窗口 `has_older=true` 表示还有更早记录未加载。**item.result 是 `'ok'|'error'`，item.status 是 HTTP 状态码 int 或 null**（不是 success/failure 字符串）；item 另有 `method/path/request_id`，details 不入列表；登录成员可读，未登录 401。
  - 落盘状态：本报告初稿时仅见 `src/account_templates_r906.py`；收尾时 `src/accounts_r906.py`（1535 行）、`src/audit_r906.py`（1173 行）、`tests/test_accounts_r906.py` 已由并行成员落盘。**§1-§7 是初稿分析与待用草案；§8 是实际改入 `ui/index.html` 的实现、最终行号与验证结果。** 两者冲突处（如 `has_gap/has_older`、`result/status`、全局 fetch 包装替代仅在 `api()` 注入）以 §8 与最终源码为准。

## 0. 先看结论（给赶时间的人）

1. **侧栏新增「操作日志」只需 4 处既有文件改动 + 一段新 JS/CSS**：`index.html` 941 行后加 tab、1481 行前加 panel、2174 行后加 `pages.audit`、3518 行后加 `selectTab` 分派。点击/键盘/收起/移动端抽屉全部复用现有 `.tab` 逻辑（4216-4226、3494-3519），**不用改绑定**。`data-go` 不需要加。
2. **当前用户 + 退出放侧栏底部、`.connection` 之上**最稳：顶部 `.top-actions` 在 ≤640px 已同时有 `costPill`(固定 94px)、`modePill`、44px 的 `#help`（721/725 行），再塞用户块会挤爆顶栏；侧栏 `.tabs` 已 `flex:1`、`#sidebar` 已 `overflow-y:auto`，新增块会自然落在底部，抽屉模式下随导航一起出现。收起态（≥1001px 的 `.collapsed`）只留头像，≤640px 用 44px 高按钮。
3. **UI 里实际发送的身份字段只有 `reviewer`（以及试剂表单的 `by`）**，另有三处硬编码 `reviewer:'gui'`；全文件 **没有** 发送 `approved_by`、`actor`、`operator`（它们只作为服务端返回字段被显示或后端使用）。账号模块**不自动覆盖**这些 reviewer，故需要另补服务端路由；前端只读展示只是 UX，不是安全边界。
4. 若服务端已用会话身份覆盖，**应把「复核人/提交人/纠错人/确认人/登记人」输入改成只读当前用户**（否则用户填了也没用，会破坏审计信任）；过渡期可以保留 payload 字段（填当前用户值），后端覆盖后再删字段。另需处理三处 `prompt()` 要确认人姓名的晋升/回滚/撤回。
5. **「操作日志」页第一版**：新 panel + 5s 轮询 `/api/audit/recent`（只在页签可见且未暂停时），初始无 `after` 拉最近 N 条；之后只用**已收到最后一条的 id** 作 `after`，`has_more` 时继续取，不直接跳 `latest_id`。UI 倒序显示（最新在上），新事件高亮 5s 并自动滚到顶；暂停=停轮询/停自动滚动，继续时立即补取。20 分钟版可只保留「打开拉一次 + 5s 可见轮询 + 倒序 + 高亮 + 暂停 + 自动置顶」。
6. **账号管理放独立 `/accounts` 页面**（服务端渲染或单独静态模板，像 r905 的 `/remote-access` 一样），不要塞进 500KB 的 `index.html`。管理员在侧栏账号块里看到入口；页面内完成新增/启用停用/改角色/重置密码；后端对页面和 API 双重 admin 门禁 + CSRF。
7. **登录页不用改 r904 了**：r906-accounts 已提供 `src/account_templates_r906.py` 的用户名+密码模板（用户名、密码、显示密码、错误统一 401、429 限流、next 跳转、`_NO_ACCOUNT_NOTICE`）；推荐直接由 r906 渲染它。只有在仍走 r904 登录页的场景，才按第 6 节的字段 diff 补。**绝不要在 /login 加可点击的「初始化管理员」表单/接口**；首管理员只能本机 CLI。

---

## 1. 侧边栏结构与新增「操作日志」的最小改法

### 1.1 结构精确位置（`ui/index.html`）

| 位置 | 内容 |
|---|---|
| 92-113 行 | `#sidebar`、`.identity/.topbar`、`.tabs`、`.group-title`、`.tab`、`.nav-bottom`、`.connection` 样式 |
| 606-613 行 | `@media (min-width:1001px)` 的 `.collapsed` 侧栏收起：`.collapsed .tab span{display:none}`、`.collapsed .connection div{display:none}`、悬停显示 `aria-label` |
| 614-636 行 | 低高度（≤835px 且宽≥761px）压缩：`--header:56px`、`.tab{min-height:40px}`、`.nav-bottom{padding-top:12px}` |
| 637-650 行 | ≤1200px：`--nav:190px`、`.tabs{padding:0 11px}` |
| 651-670 行 | ≤1000px：侧栏变抽屉（`#sidebar` 隐藏/`translateX`，`.nav-open #sidebar` 显示，`#shade` 出现），`--nav:228px`；`setNav()` 切换 `body.nav-open` |
| 671-715 行 | ≤760px：`.tab{min-height:40px}`、`.group-title{padding-top:15px}`，其余压缩 |
| 716-807 行 | ≤640px：隐藏顶栏链接（719：`#materialsLink,#remoteAccessLink`），`#help` 44×44 负 margin（721），`.top-actions{gap:8px;flex-wrap:nowrap}`（724），`#costPill` 固定 94px（725），侧栏 `.nav-bottom{padding-top:12px}`（756） |
| 808-810 行 | `prefers-reduced-motion` 全局关闭动画/过渡 |
| 922-953 行 | `<aside id="sidebar">`：923-931 `.identity`；**932 `<div class="tabs" role="tablist" aria-label="功能页面" aria-orientation="vertical">`**；933 「分析工作台」；934-938 五个 tab；939 「安全管理」；940 `tab-events`、941 `tab-inventory`；942 「模型优化」；943-946 四个 tab；**947 `.nav-bottom` 里 `tab-settings`**；948 关闭 `.tabs`；949-952 `.connection`；953 `</aside>` |
| 2187 行 | `const narrow = matchMedia('(max-width: 1000px)');`、`mobile = matchMedia('(max-width: 760px)')` |
| 2218-2224 行 | `setNav(open)`：只在 `narrow` 时切 `nav-open`、`#shade.hidden`、`.shell.inert`、焦点 |
| 2225-2236 行 | `switchPage(tab)`：从 `pages[tab.dataset.panel]` 取 `[分类, 副标题]`；更新 `#category/#pageSub/#crumbName/#pageTitle/document.title`；`#latestBtn/#returnBtn` 显隐；`narrow` 时 `setNav(false)` |
| 2339-2383 行 | `bindWorkspace()`（由 `boot()` 2393 调用） |
| 2351 行 | `document.querySelectorAll('[data-go]').forEach(button=>button.addEventListener('click',()=>selectTab($('tab-'+button.dataset.go))));` |
| 2386-2446 行 | `boot()`：先 `bindWorkspace()`→`bindEvents()`→`bindR892()`，再请求 `/api/status` 设 `state.live` |
| 3494-3519 行 | `selectTab(tab)`：对全部 `.tab` 设 `active`/`aria-selected`/`tabIndex`；对全部 `.panel` 切 `active`、`hidden`、`aria-hidden`、`tabIndex`；调用 `switchPage(tab)`；按 `tab.dataset.panel` 懒加载各页 |
| 4215-4226 行 | `bindEvents()`：给初始 DOM 里所有 `.tab` 绑定 click → `selectTab(tab)`，↑/↓/←/→ 循环切到前后 tab 并 focus；**新增 tab 只要在初始 HTML 中就会自动获得这些行为** |
| 7562 行 | `boot();` |

现有 12 个 tab（`result, trace, stream, report, records, events, inventory, benchmark, bbox, feedback, versions, settings`）全在同一个 `role="tablist"` 里；`tab-settings` 只是被包在 `.nav-bottom` 内。`data-go` 共 7 个（962/963/974/1012/1174/1176/1177），点击后走 2351 行把目标 tab 传给 `selectTab`。**tab 本身用的是 `data-panel`，没有 `data-go`；新 tab 不需要 `data-go`，也不应给 tab 加。**

### 1.2 最小新增：4 处既有位置 + 新代码

#### (1) 941 行 `tab-inventory` 之后、942 行「模型优化」之前（仍在 `安全管理` 分组）

```html
<!-- r906：操作日志（安全管理的最后一个 tab） -->
<button class="tab" aria-label="操作日志" title="操作日志" role="tab" aria-selected="false" aria-controls="panel-audit" id="tab-audit" data-panel="audit" tabindex="-1"><svg aria-hidden="true" class="ico"><use href="#ic-history"/></svg><span>操作日志</span></button>
```

复用现有 `#ic-history` 符号（911 行）即可，不需要新 SVG symbol。

#### (2) 1481 行 `<div class="panel" id="panel-settings"...>` 之前插入新 panel

完整 HTML 见 §4.1。关键属性：`class="panel"`、`id="panel-audit"`、`role="tabpanel"`、`aria-labelledby="tab-audit"`、初始 `aria-hidden="true" tabindex="-1" hidden`。`selectTab()` 会按 `tab.dataset.panel === 'audit'` 找到 `panel-audit`。

#### (3) 2174 行 `inventory` 之后（`pages` 对象，2169-2182 行）

```js
  audit: ['安全管理', '查看全部成员的操作记录（最近窗口，自动更新；可暂停）。'],
```

**必须有这一项**：`switchPage()` 会执行 `pages[page][0]`，漏了会在切 tab 时抛 `TypeError`。

#### (4) 3518 行（`refreshVersions()` 那句）之后、3519 行 `}` 之前

```js
  if (tab.dataset.panel === 'audit') initAuditLog();
```

其余：
- CSS 追加到第 887 行 `</style>` 之前（或单独 `<style>`，但放同一处最省事）。
- JS（§4.3/§4.4 的 `bindAudit`/`initAuditLog` 等）追加在 7562 行 `boot();` 之前（或 `bindR892` 附近；函数声明会提升，顶层 `const r906Audit = {...}` 只要在 `boot()` 调用前完成初始化即可）。
- `bindEvents`、`bindWorkspace`、`setNav`、`switchPage` **均无需改动**（只有切换 tab 时调用的 `initAuditLog` 是新增）。
- 如果以后想要一个「去操作日志」的 `data-go="audit"` 按钮：把按钮放进初始 HTML 即可，2351 行会自动绑到 `$('tab-audit')`；本次不做。

### 1.3 为什么不用改点击处理

- 点 tab：`bindEvents()` 在 4216-4226 行遍历所有 `.tab`，新建的 `#tab-audit` 自然包括在内。
- 键盘：同段 ↑↓←→ 用 `NodeList` 的 `index` 求相邻 tab，循环包含新 tab。
- 切页：`selectTab` 只依赖 `data-panel` 与 `panel-<name>`，新 id 对齐即可。
- 移动端抽屉/收起：`setNav` 与 CSS 只操作 `.tab` 通用类，新 tab 自动兼容；`.collapsed .tab span{display:none}` 会隐藏新文字，悬停显示 `aria-label`。
- 页签懒加载是 `if` 顺序判断，新增调用点即可。

---

## 2. 当前用户 + 退出登录：放侧栏底部，不动 top-actions

### 2.1 推荐位置

**首选：`<aside id="sidebar">` 内、948 行 `</div>`（`.tabs` 结束）之后、949 行 `<div class="connection">` 之前**：

```html
<div class="account-box" id="accountBox" hidden>
  <span class="account-avatar" id="accountAvatar" aria-hidden="true">·</span>
  <div class="who">
    <b id="accountName">—</b>
    <small id="accountRole"></small>
    <a class="account-admin-link" id="accountsLink" href="/accounts" hidden>账号管理 →</a>
  </div>
  <button type="button" class="ghost account-logout" id="logoutBtn" title="退出登录">退出</button>
</div>
```

- 默认 `hidden`，`loadAuth()` 确认登录后再显示；未登录/无账号模块的旧本地模式下不占位。
- 用户信息用 `textContent` 写入，禁止拼 `innerHTML`。
- 角色只显示 `管理员` / `成员`；`accountsLink` 仅 `auth.user.role === 'admin'` 时 `hidden=false`（后端仍必须自己校验 `/accounts` 和 `/api/accounts`，不能只靠隐藏链接）。
- 退出按钮只做一层 `confirm` 后调 `POST /api/auth/logout`。

**为什么不放顶部 `top-actions`**（961-968 行）：
- `--header` 固定（66px；≤1000 为 55px）；`.topbar` 不换行、`.top-actions{margin-left:auto;flex-wrap:nowrap}`。
- ≤640px 时：719 行隐藏 `#materialsLink,#remoteAccessLink`；`#costPill` 被压成 94px（725）；`#help` 靠 `margin:-10px 0 -10px -27px` 把 44px 热区挤回右侧（721）；还要留 `modePill` 和 `divider`。在 320–390px 屏加用户名必然溢出或压缩状态药丸。
- 侧栏本来就有 `overflow-y:auto`、`.tabs` `flex:1`、`.nav-bottom{margin-top:auto}`，账号块自然贴着连接状态块，不会改变主内容边距（`.shell{margin-left:var(--nav)}` 只跟 `--nav` 有关）。

### 2.2 CSS（追加到 887 行 `</style>` 前）

```css
/* r906：侧栏当前用户 + 退出 */
.account-box{margin:10px 14px 0;padding:9px 10px;display:flex;align-items:center;gap:9px;flex:none;min-width:0;
  border:1px solid var(--line);border-radius:11px;background:#f7fafb}
.account-avatar{width:30px;height:30px;border-radius:50%;flex:none;display:grid;place-items:center;
  background:var(--blue-soft);color:var(--deep);font-weight:700;font-size:13px}
.account-box .who{min-width:0;flex:1;line-height:1.35}
.account-box b,.account-box small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.account-box b{font-size:13px}
.account-box small{font-size:11.5px;color:var(--muted)}
.account-admin-link{display:inline-block;margin-top:2px;font-size:11.5px;color:var(--deep);text-decoration:none}
.account-logout{flex:none;min-height:34px;height:34px;padding:0 9px;font-size:12px}
/* ≥1001px 已存在的折叠态：只留头像，点 navToggle 展开后再退出/管理 */
@media (min-width:1001px){
  .collapsed .account-box{justify-content:center;padding:8px 0;margin-left:10px;margin-right:10px}
  .collapsed .account-box .who,.collapsed .account-box .account-logout{display:none}
}
@media (max-width:640px){
  .account-box{margin:10px 12px 0}
  .account-logout{min-height:44px;height:44px;padding:0 12px;font-size:13px}
}
```

- 640px 规则只影响抽屉内账号块；顶部条不受影响。
- `[hidden]{display:none!important}`（27 行）会盖过上面普通 `display`，所以 `#accountsLink[hidden]`、`#accountBox[hidden]` 可靠隐藏。
- 折叠态只显示头像是一个可接受的 trade-off：点 navToggle 展开即可退出；也可以让头像本身可点击弹出菜单，但第一版不必。

### 2.3 认证状态、CSRF 与退出（插到 `boot();` 之前）

```js
/* ---------- r906：会话 / CSRF / 当前用户 ---------- */
const auth = { enabled: false, authenticated: false, user: null, csrf: '' };

function authName() {
  const u = auth.user;
  return u ? String(u.display_name || u.username || '').trim() : '';
}
function csrfHeader(extra) {
  const h = Object.assign({}, extra || {});
  if (auth.csrf) h['X-CSRF-Token'] = auth.csrf;
  return h;
}
function renderAccount() {
  const box = $('accountBox'); if (!box) return;
  if (auth.user) {
    const name = authName() || '当前用户';
    $('accountAvatar').textContent = Array.from(name)[0] || '?';
    $('accountName').textContent = name;
    $('accountRole').textContent = '@' + (auth.user.username || '—') + ' · ' +
      (auth.user.role === 'admin' ? '管理员' : '成员');
    $('accountsLink').hidden = auth.user.role !== 'admin';
    box.hidden = false;
  } else if (auth.authenticated) {
    // 兼容 r904 单密钥会话：status 没有 user，只显示会话与退出
    $('accountAvatar').textContent = '•';
    $('accountName').textContent = '当前会话';
    $('accountRole').textContent = '远程访问登录';
    $('accountsLink').hidden = true;
    box.hidden = false;
  } else {
    box.hidden = true;
  }
}
async function loadAuth() {
  try {
    const r = await fetch('/api/auth/status', { cache: 'no-store' });
    if (!r.ok) return true;                    // 404：没有账号/远程模块，保持旧本地模式
    const d = await r.json().catch(() => ({}));
    auth.enabled = d.enabled === true;
    auth.authenticated = d.authenticated === true;
    auth.user = d.user || null;
    auth.csrf = typeof d.csrf_token === 'string' ? d.csrf_token : '';
    if (auth.enabled && auth.authenticated === false && location.pathname !== '/login') {
      location.replace('/login?next=' + encodeURIComponent(location.pathname + location.search));
      return false;
    }
    renderAccount();
    applyIdentityUI();                          // §3 的只读身份填充
    return true;
  } catch (e) {
    return true;                                // 网络错误交给原有 boot() 离线分支
  }
}
async function logout() {
  const btn = $('logoutBtn'); if (btn) btn.disabled = true;
  try {
    const r = await fetch('/api/auth/logout', {
      method: 'POST', cache: 'no-store', headers: csrfHeader()
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok || d.ok === false) throw new Error(d.error || ('HTTP ' + r.status));
    location.replace('/login');
  } catch (e) {
    if (btn) btn.disabled = false;
    alert('退出失败：' + (e.message || '未知错误'));
  }
}
```

接线：
- `boot()`（2386 行）第一句加 `if (!(await loadAuth())) return;`，确保渲染主界面前已知登录态/CSRF。
- `bindWorkspace()`（2339-2383 行内）加：
  ```js
  const logoutBtn = $('logoutBtn');
  if (logoutBtn) logoutBtn.addEventListener('click', () => { if (confirm('退出当前登录？')) logout(); });
  ```
- 记住：**不要只在 `loadAuth()` 成功后放松 CSRF**。见下。

### 2.4 每个非 GET 请求都要带 CSRF：改 `api()` + 5 处裸 fetch

r906-accounts 要求已登录的所有写请求带 `X-CSRF-Token`（缺失/不符 403 `error_code:"account_csrf_invalid"`）。现有代码有两类写请求：

**(a) 走 `api()`（2142-2166 行）**：全文件 25 个 `method:` 出现点中 20 个走它（含 5188 行的 `r892Json` 包装），另外 5 处是裸 `fetch`（见下表）。最小改法是在 `fetch` 前注入：

```js
async function api(url, options = {}) {
  let res;
  const method = String(options.method || 'GET').toUpperCase();
  const opts = ['GET', 'HEAD', 'OPTIONS'].includes(method)
    ? options
    : Object.assign({}, options, { headers: csrfHeader(options.headers) });
  try {
    res = await fetch(url, opts);
  } catch (err) {
    if (err && err.name === 'AbortError') throw err;
    throw new Error('无法连接本地服务，请确认服务已启动后重试。');
  }
  if (res.status === 413) { /* 原样保留 2150-2155 行 */ }
  const data = await res.json().catch(() => ({ ok: false, error: `服务返回异常（HTTP ${res.status}）` }));
  // r906：会话过期 → 回登录页（保留当前路径供 next）
  if (res.status === 401 && data && data.error_code === 'account_auth_required' && location.pathname !== '/login') {
    location.replace('/login?next=' + encodeURIComponent(location.pathname + location.search));
  }
  if (!res.ok || data.ok === false) { /* 原样保留 2157-2163 行，err.code = data.error_code */ }
  return data;
}
```

- 原 2145 行 `res = await fetch(url, options);` 被替换为 `fetch(url, opts)`；其余错误处理不动。FormData 请求（`/api/analyze`、`/api/video/analyze` 经 `api()`）不要手动加 `Content-Type`，只需 `X-CSRF-Token`。
- `api()` 里拿到 403 `account_csrf_invalid` 时不要静默重放写请求；提示「登录状态已更新，请刷新页面后重试」并重新 `loadAuth()` 即可（原实现 `err.code` 已带 error_code）。
- 可选：`labscope_csrf` JS 可读 cookie 是 r906-accounts 额外提供的；第一版仍用 `/api/auth/status` 的 `csrf_token`，不必解析 cookie，也**不要写 localStorage**。

**(b) 绕过 `api()` 的裸 fetch 写请求（逐个加 header）**：

| 行 | 函数 | URL | 改法 |
|---|---|---|---|
| 4720-4722 | `runTwin()` | `POST /api/twin` | `headers: csrfHeader({'Content-Type':'application/json'})` |
| 7184-7186 | `submitFeedback()` | `POST /api/feedback` | 同上（当前是 `'Content-Type': 'application/json'`） |
| 7321-7323 | `promote(version)` | `POST /api/promote` | 同上 |
| 7337-7339 | `rollback(version)` | `POST /api/rollback` | 同上 |
| 7355-7357 | `withdrawDraft(version)` | `POST /api/rollback` | 同上 |

其他裸 fetch（`api()` 定义本身、`useSample` 的图片 src、`/api/status`/`/api/latest`/`/api/inventory`/`/api/versions`/报告下载的 GET）无需 CSRF。新增的登录/退出/改密/账号 API 中，除 `POST /api/auth/login` 外都要带 `X-CSRF-Token`。  
落地后可用 `Select-String -Path ui/index.html -Pattern 'method\s*:'` 自查：每个非 GET 写点要么在 `api()` 内被注入，要么显式 `csrfHeader(...)`。

### 2.5 会话细节 / 上线注意

- **路由冲突必须先解决**：r904 与 r906-accounts 都注册 `/login`、`/api/auth/login`、`/api/auth/logout`、`/api/auth/status`；r906-accounts 说两者同时开启会 fail-closed。前端只依赖 `/api/auth/status` 的合并响应（登录后有 `user`+`csrf_token`，无账号模块时可能 404 或只有 `authenticated`）。上线顺序：账号启用时只让 r906 处理这四条，别让 r904 的先注册路由遮蔽它。
- `auth.authenticated` 在 r904 单密钥模式下为 true 但无 `user`：账号块显示「当前会话/远程访问登录」，身份输入保持旧行为（`applyIdentityUI` 仅在 `auth.user` 存在时改只读），保证不会破坏原有远程访问模式。若产品只允许 r906 多账号，可删掉这个兼容分支。
- `user.must_change_password === true` 时（管理员重置/新建账号后），主界面应强制改密：`loadAuth()` 后可显示不可关闭的 `<dialog>`，字段「当前密码/新密码/确认新密码」，提交 `POST /api/auth/change_password`（带 CSRF），成功后 `location.replace('/login')` 重新登录（该接口撤销全部会话）。至少应有阻断提示；若后端不强制，前端的阻断只是 UX。
- 退出失败（网络/CSRF）时不要先清本地状态；保留页面并提示重试。成功后用 `location.replace('/login')`，不要 `push` 保留旧页面。
- `#accountBox` 在 `.connection` 上方会让侧栏内容变高；由于 `#sidebar{overflow-y:auto}`（92-93 行），低屏幕只是滚动，不会挤掉主内容。

---

## 3. 现有写操作里的身份字段：清单、标签改法与前后端边界

### 3.1 全量扫描结果（`ui/index.html` 快照）

- `reviewer` 共 44 处匹配：绝大部分是读/显示/校验；**发送到服务端的写入方**见下表。
- `approved_by` 仅 2 处，都是**读**：7285 行 `<span class="hint">审批：${esc(d.approved_by)}</span>`；7310 行 `String(d.approved_by || '').includes('待人工验收')`。没有前端写入。
- `actor`：0 处；`operator`：0 处。
- 另外有 `by`（试剂登记，1275/3464）和三处硬编码 `reviewer:'gui'`（3275/3312/3343）。
- 其余写表单/按钮（设置保存 2668、设置测试 2708、清 Key 2707、提示词模板 4566/4592/4621、模型档案 5409/5410/5434/5444/5453/5461/5470/5488、偏好 5582/5605、保留清理 6724/6747、benchmark 5981、stream 6312-6348、twin 4720、analyze 5119、video 6137 等）**本体不带任何身份字段**；如要进「操作日志」，靠服务端 `g.user`/audit sink 记录，不靠前端。

### 3.2 发送 `reviewer` / `by` 的位置（精确行 + 函数/事件）

| # | DOM/输入（行） | JS 函数与触发 | 请求 / 字段 | 现取值的来源 |
|---|---|---|---|---|
| 1 | `#invBy` 登记人，1274-1275 | 点 `#invAdd`（4238 行）→ `submitInventory()` 3454-3471 | `POST /api/inventory`，body `by:$('#invBy').value.trim()`（3464）；成功后 3474 行清空 `invBy` | 手填「如 张三」 |
| 2 | `#eventQuickReviewer` 值班复核人，1310-1311（`#eventReviewer` 同步，4250-4251） | 复核卡片按钮 `[data-review-action]` 绑定 3726-3727；改类型 select `[data-review-type]` 绑定 3728-3729 → `quickReview(eventId,action,trigger,...)` 3768-3805 | `POST /api/events/<eventId>/<action>`，body `{reviewer,review_note:''}`（3784/3787）；action 为 confirm/reject/change-type | 3770 行 `eventQuickReviewer` 优先，空则退回 `eventReviewer` |
| 3 | `#eventReviewer` 复核人（必填），1326-1327 | `#eventReviewForm` submit（4243 行）→ `submitEventReview(e)` 3906-3924 | `POST /api/events/<event.event_id>/<action>`，body `{reviewer, review_note, resolution}`（3923） | 3912 行输入框 |
| 4 | `#alertEscalationReviewer` 确认人（必填），1354 | 告警升级列表按钮 7516 行 `data-esc-action` → `alertEscalationAction(alertId,action)` 7519-7526 | `POST /api/alerts/escalation/<alertId>/<action>`，body `{reviewer: who, note}`（7525） | 7520 行输入框 |
| 5 | `#bboxReviewer` 提交人（必填），1400-1401 | `#bboxForm` submit（4262 行）→ `submitBboxCorrection(event)` 4124-4143 | `POST /api/yolo/corrections`，body `{sample_id,report_id,frame,bbox,original_label,corrected_label,reviewer}`（4139-4142） | 4130 行输入框 |
| 6 | 同上 `#bboxReviewer` | `#approveBbox` 按钮点击（4175 绑定）→ `approveBboxCorrection()` 4178-4189 | `POST /api/yolo/corrections/<correction_id>/approve`，body `{reviewer}`（4188） | 4181 行输入框（既当提交人又当批准人） |
| 7 | `#fbReviewer` 纠错人（必填），1438-1439 | 点 `#fbBtn`（4266 行）→ `submitFeedback()` 7170-7194 | `POST /api/feedback`，body `{..., reviewer}`（7184-7195） | 7179 行输入框 |
| 8 | 无输入框，三个 `prompt()` | `promote(version)` 7315-7324（绑定 7289-7290 `[data-promote]`）；`rollback(version)` 7332-7340（绑定 7291-7292 `[data-rollback]`）；`withdrawDraft(version)` 7350-7358（绑定 7293-7294 `[data-withdraw]`） | `POST /api/promote` body `{version, reviewer}`（7323）；`POST /api/rollback` body `{version, reviewer}`（7339 与 7357） | 7318/7334/7352 行 `prompt()` 手填「确认人姓名」 |
| 9 | 无输入框，硬编码 | `fusionToggle(name)` 3265-3276（3265 起）→ 3274-3275；`fusionSaveWeight(name)` 3295-3313 → 3310-3312；`fusionRollback()` 3334-3344 → 3341-3343 | `POST /api/fusion_sources/toggle`、`/weight`、`/rollback`，body 带 `reviewer:'gui'` | 硬编码假名 `'gui'` |

补充：
- `quickReview` 的 reviewer 空校验在 3771-3776；`submitEventReview` 在 3915；`submitBboxCorrection` 在 4131；`approveBboxCorrection` 在 4183；`submitFeedback` 在 7180；`alertEscalationAction` 在 7521；`submitInventory` 没有 `by` 必填校验（当前可空）。
- `submitInventory` 成功后 3474 行 `$('invBy').value=''` 会清空输入。若把 `#invBy` 改成只读显示当前用户，**必须删掉这个清空**（或清空后重新 `applyIdentityUI()`），否则下一次提交登记人变空。
- `eventQuickReviewer` 与 `eventReviewer` 的 4250-4251 双向同步监听可以保留（都填同一当前用户名时无害）；改成静态展示元素时才需要删。

### 3.3 服务端边界（非常关键：r906-accounts 不会自动覆盖）

r906-accounts 只提供 `flask.g.user`；业务路由需自己用会话身份覆盖。`r906-recon` 阶段盘点（`app/server.py` 当时 8099 行）：
- `/api/events/<id>/review` 及 `/<action>` 约 4868 行（`reviewer` 或 `approved_by`）；review/undo 约 4893 行；
- `/api/alerts/escalation/<id>/ack` 4785、`resolve` 4803（`reviewer` 或 `by`，必填）；
- `/api/yolo/corrections` 4968（提交人 `reviewer`，可空）、`/<id>/<action>` 5005（approve/reject 必填）；
- `/api/feedback` 5117+5153（`reviewer`，默认空）；
- `/api/promote` 5188、`/api/rollback` 5231（`reviewer` 必填）；
- `/api/inventory` 5350（`body.by` → `annotated_by`）；
- `/api/fusion_sources[/update|/toggle|/weight]` 经 `_fusion_apply_edit` 3273 取 `reviewer|actor`（缺省 `local-gui`），回滚 3513 同。
- 这些是后端行号快照（并行编辑会漂移），用来对齐改哪里；**在业务路由改成使用 `g.user` 之前，前端只读只是装饰**。`/api/analyze` 是 multipart，不带 reviewer，无需处理。
- 若要「全部日志」里出现复核/配置写入，这些业务路由还要显式调用 audit sink（它只覆盖登录/登出/账号管理钩子）；前端新 tab 不会自动产生日志。

### 3.4 服务端覆盖后，前端标签怎么改：建议 + 最小改法

**建议：改成只读显示当前用户**，因为会话身份才是可信来源；继续让用户手填「复核人」会让人误以为可以代签，而实际被静默覆盖，破坏审计信任。若后端仍暂未覆盖，允许短过渡期发送当前用户值，但绝不能把前端只读当安全措施。

最小前端改法（不重排布局，保留 DOM id，`quickReview` 等读 `.value` 的函数几乎不用改）：

1. **输入框 HTML 改只读 + 标签改文案**（当前行）：
   - 1274：`登记人` → `登记人（当前登录）`；1275 `#invBy` 加 `readonly`。
   - 1310：`值班复核人` → `值班复核人（当前登录）`；1311 `#eventQuickReviewer` 加 `readonly`。
   - 1326：`复核人（必填）` → `复核人（当前登录）`；1327 `#eventReviewer` 加 `readonly`（可留 `required`，readonly 不参与原生校验；JS 仍是必填校验，由 `applyIdentityUI()` 填上值即可通过）。
   - 1354：`确认人（必填）` → `确认人（当前登录）`；input 加 `readonly`。
   - 1400：`提交人（必填）` → `提交人（当前登录）`；1401 `#bboxReviewer` 加 `readonly`。
   - 1438：`纠错人（必填，会写进自进化依据）` → `纠错人（当前登录，会写进自进化依据）`；1439 `#fbReviewer` 加 `readonly`。
2. **CSS**（追加到 887 行前）：
   ```css
   .identity-ro, input[readonly].identity-ro{background:var(--gray-soft);color:#43566d;border-style:dashed;cursor:default}
   .identity-ro:focus{box-shadow:none;border-color:var(--line)}
   ```
3. **JS：在 `loadAuth()` 后填值，并阻止旧逻辑清空**（`boot();` 之前加）：
   ```js
   function applyIdentityUI() {
     if (!auth.user) return;                 // 仅 r906 多账号模式；r904 单密钥保留旧输入
     const who = authName();
     for (const id of ['eventQuickReviewer','eventReviewer','alertEscalationReviewer','bboxReviewer','fbReviewer','invBy']) {
       const el = $(id); if (!el) continue;
       el.value = who;
       el.readOnly = true;
       el.classList.add('identity-ro');
       el.title = '由当前登录账号自动记录，不能代填';
     }
   }
   ```
   - `submitInventory()` 3474 行删除 `$('invBy').value = '';`（或清空后重调 `applyIdentityUI()`）。
   - `quickReview`/`submitEventReview` 等校验继续读 `.value` 即可；值已填为当前用户，旧路由（未覆盖时）也能工作。
   - 过渡期保留 body 里的 `reviewer`/`by`（值=当前用户）；等所有后端路由用 `g.user` 覆盖并确认后，可选删除前端发送字段（减少自报身份面）。`reviewer:'gui'` 的三处应改成 `authName()`（空值则中止并提示刷新）或直接删除，让服务端取 `g.user`。
4. **三处 `prompt()` 改确认**（7315-7324 / 7332-7340 / 7350-7358）：不再让用户输入姓名；用当前 `authName()`，保留确认步骤。示例（三个函数同模式）：
   ```js
   async function promote(version) {
     if (!state.live) return;
     const reviewer = authName();
     if (!reviewer) { alert('尚未取得当前登录用户，请刷新后重试。'); return; }
     if (!confirm(`把 ${version} 设为当前生效策略？\n确认人（当前登录）：${reviewer}`)) return;
     try {
       const res = await fetch('/api/promote', {
         method: 'POST', headers: csrfHeader({'Content-Type':'application/json'}),
         body: JSON.stringify({ version, reviewer })
       });
       const data = await res.json();
       if (!data.ok) throw new Error(data.error || '切换失败');
       await refreshVersions();
       alert(`已切换到策略 ${version}（确认人：${reviewer}），下次分析将使用该版本。`);
     } catch (err) { alert(err.message); }
   }
   ```
   `rollback`、`withdrawDraft` 同样：把 `prompt(...)` 行替换为 `const reviewer = authName(); if (!reviewer) {...; return ...}` + `confirm(...)`，并给 fetch 加 `csrfHeader`；`withdrawDraft` 失败返回 `null`。
5. 若账号模块未启用/r904 单密钥模式：`auth.user` 为 null，`applyIdentityUI()` 不生效，页面仍是旧的可编辑 reviewer，保持原功能。若产品只跑 r906，则恒为只读。

服务端配合（最小但必须）：在 `before_request` 或逐路由用 `g.user` 覆盖上述 JSON body 中的身份字段（`reviewer`/`by`/`approved_by`/`actor`）；仅对 JSON 请求覆盖，`/api/analyze` multipart 不碰；缺少 `g.user` 时不要退回空字符串或旧默认值；旧未登录调用如果必须保留（本地单用户），要有明确兼容开关。

---

## 4. 「全部日志」页：新 tab + panel + 轮询

> 更新（已落地）：以下 §4.1-§4.5 是初稿草案，初稿把 `has_gap` 写成了「数据缺口」；对照实际 `audit_r906.py` 后，`has_gap` 与 `has_more` 同义（满页待追），初始窗口是否还有更早记录看 `has_older`；`item.result` 为 `'ok'|'error'`，`item.status` 为 HTTP 数字码。实际写入 `ui/index.html` 的代码与语义见 §8，以 §8 为准。

### 4.0 命名与契约提醒

r906-audit 只有 `recent`：**无 `after` 只给最近 N 条**，没有 `before` 翻更早页。所以第一版页签建议叫「操作日志」，副标题/状态写「全部成员 · 最近记录」；**不要写「全部历史日志」**。如果必须真的看全量历史，需要后端另加 `before` 翻页或导出接口——不属于 20 分钟第一版。

游标规则：
- 初始：`GET /api/audit/recent?limit=100`（无 `after`）→ items 按 id 升序，`lastId = max(items.id)`。
- 之后：`GET /api/audit/recent?after=<lastId>&limit=100` → 只收 `id>lastId`；把 `lastId` 推进到**实际收到的最后一条 item.id**；若 `has_more=true` 继续用同一 `lastId` 拉，绝不直接赋 `latest_id`（否则满页之间会跳洞）。
- 若 `items` 为空或没有新增但 `has_more=true`，停止本轮并标 `has_gap`，避免死循环。
- 上限：`limit` 1..200；第一版用 100。id 不保证连续（AUTOINCREMENT 会跳号），不要用 `id++` 或 `id===n+1` 推断。
- 401 由 `api()`/gate 统一跳 `/login`；403 显示权限提示；429 等保留旧数据并自动重试。

### 4.1 HTML（插到 1481 行 `panel-settings` 之前）

```html
<!-- r906：操作日志（全部成员；数据源 /api/audit/recent） -->
<div class="panel" id="panel-audit" role="tabpanel" aria-labelledby="tab-audit" aria-hidden="true" tabindex="-1" hidden>
  <div class="audit-head">
    <div>
      <h2>操作日志 <span class="hint" style="font-weight:400;">全部成员 · 最近记录</span></h2>
      <p class="hint" style="margin:4px 0 0;">新记录自动出现在最上方；想仔细看旧记录先点「暂停」。</p>
    </div>
    <div class="audit-tools">
      <button type="button" class="ghost" id="auditPause" aria-pressed="false">暂停</button>
      <button type="button" class="ghost" id="auditRefresh">刷新</button>
    </div>
  </div>
  <p class="audit-status hint" id="auditStatus" role="status" aria-live="polite">尚未读取。</p>
  <div class="audit-list" id="auditList" role="log" aria-live="off" aria-label="操作日志（最新在上）" tabindex="0">
    <p class="empty">打开本页后读取操作日志。</p>
  </div>
</div>
```

### 4.2 CSS（插到 887 行 `</style>` 前）

```css
/* r906：操作日志 */
.audit-head{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;flex-wrap:wrap}
.audit-head h2{display:block}
.audit-head .hint{margin:0}
.audit-tools{display:flex;gap:8px;flex-wrap:wrap}
.audit-tools button{min-height:36px;padding:0 12px}
.audit-status{margin:8px 0 0;min-height:20px;font-size:12.5px}
.audit-list{display:flex;flex-direction:column;gap:8px;margin-top:10px;max-height:min(62vh,640px);overflow:auto;
  padding-right:2px;overscroll-behavior:contain}
.audit-row{display:grid;grid-template-columns:78px minmax(0,1fr);gap:10px;padding:10px 12px;background:#fff;
  border:1px solid var(--line);border-left:3px solid #c6d2dc;border-radius:10px;transition:background .4s,border-color .4s}
.audit-row.is-new{border-left-color:var(--blue);background:var(--blue-soft)}
.audit-time{color:var(--muted);font-size:11.5px;line-height:1.6;font-variant-numeric:tabular-nums}
.audit-main{min-width:0}
.audit-who{font-weight:650;font-size:13px;overflow-wrap:anywhere}
.audit-act{font-size:13px;overflow-wrap:anywhere;margin-top:2px}
.audit-meta{color:var(--muted);font-size:11.5px;margin-top:3px;overflow-wrap:anywhere}
.audit-badge{display:inline-block;margin-left:5px;padding:0 6px;border-radius:6px;font-size:11px;
  background:#f0f3f7;color:#566a7e}
.audit-badge.fail{background:var(--red-soft);color:var(--red)}
@media (max-width:640px){
  .audit-row{grid-template-columns:minmax(0,1fr);gap:3px}
  .audit-tools{width:100%}
  .audit-tools button{flex:1 1 96px;min-height:44px}
  .audit-list{max-height:60dvh}
}
```

（808-810 行的全局 `prefers-reduced-motion` 已会关闭 `.audit-row` 的 transition；高亮仍在，只是不过渡。）

### 4.3 JS（插到 `boot();` 之前；独立命名，避免与业务变量冲突）

```js
/* ---------- r906：操作日志（最近窗口） ---------- */
const r906Audit = {
  items: [], seen: new Set(), lastId: 0, fresh: new Set(),
  paused: false, loading: false, busy: false, loaded: false,
  bound: false, timer: null, freshTimer: null,
};

function auditStatus(text) { const e = $('auditStatus'); if (e) e.textContent = text; }
function auditTime(v) {
  if (!v) return '—';
  const d = new Date(v);
  return isNaN(d.getTime()) ? String(v) : d.toLocaleString('zh-CN', { hour12: false });
}
function auditActor(a) {
  if (!a) return '系统';
  if (typeof a === 'string') return a;
  return a.display_name || a.username || '未知用户';
}
function auditTarget(t) {
  if (!t) return '';
  if (typeof t === 'string') return t;
  return t.label || [t.type, t.id].filter(Boolean).join(':');
}

function renderAudit() {
  const box = $('auditList'); if (!box) return;
  if (!r906Audit.items.length) { box.innerHTML = '<p class="empty">暂无操作记录。</p>'; return; }
  box.innerHTML = r906Audit.items.slice()
    .sort((a, b) => Number(b.id) - Number(a.id))          // API 升序 → UI 最新在上（倒序显示）
    .map(it => {
      const fail = it.status === 'failure' || it.result === 'failure';
      const tgt = auditTarget(it.target);
      const meta = [
        [it.event, it.action].filter(Boolean).map(esc).join(' / '),
        tgt ? '对象：' + esc(tgt) : ''
      ].filter(Boolean).join(' · ');
      const badge = it.status ? `<span class="audit-badge${fail ? ' fail' : ''}">${esc(fail ? '失败' : (it.status === 'success' ? '成功' : it.status))}</span>` : '';
      return `<article class="audit-row${r906Audit.fresh.has(Number(it.id)) ? ' is-new' : ''}" data-audit-id="${esc(it.id)}">
        <time class="audit-time" datetime="${esc(it.ts || '')}">${esc(auditTime(it.ts))}</time>
        <div class="audit-main">
          <div class="audit-who">${esc(auditActor(it.actor))}</div>
          <div class="audit-act">${esc(it.summary || '—')}</div>
          <div class="audit-meta">${meta}${badge}</div>
        </div>
      </article>`;
    }).join('');
}

async function fetchAuditPage(after) {
  const q = new URLSearchParams({ limit: '100' });
  if (Number(after) > 0) q.set('after', String(Number(after)));
  return api('/api/audit/recent?' + q.toString());
}

async function loadAuditInitial() {
  if (r906Audit.loading) return;
  r906Audit.loading = true;
  auditStatus('正在读取操作日志…');
  try {
    const d = await fetchAuditPage(0);                     // 无 after：最近 N 条（升序）
    const rows = (Array.isArray(d.items) ? d.items : []).slice()
      .sort((a, b) => Number(a.id) - Number(b.id));
    r906Audit.items = rows;
    r906Audit.seen = new Set(rows.map(x => Number(x.id)));
    r906Audit.lastId = rows.reduce((m, x) => Math.max(m, Number(x.id) || 0), 0);
    r906Audit.fresh.clear();
    r906Audit.loaded = true;
    renderAudit();
    const list = $('auditList'); if (list) list.scrollTop = 0;   // 最新在上 → 自动滚到顶部
    auditStatus(rows.length
      ? `最近 ${rows.length} 条 · 等待新记录` + (d.has_gap ? ' · 部分区间未覆盖' : '')
      : '暂无操作记录。');
  } catch (e) {
    auditStatus('读取操作日志失败：' + (e.message || '未知错误') + '（可点刷新重试）');
    if (!r906Audit.items.length) $('auditList').innerHTML = '<p class="empty">读取失败，稍后重试。</p>';
  } finally { r906Audit.loading = false; }
}

async function pollAudit() {
  if (!r906Audit.loaded || r906Audit.paused || r906Audit.busy || r906Audit.loading) return;
  const panel = $('panel-audit');
  if (!panel || panel.hidden || document.hidden) return;
  r906Audit.busy = true;
  let added = 0, hasMore = false, gap = false;
  try {
    for (let page = 0; page < 4; page++) {                 // 每轮最多翻 4 页，余下下个周期继续
      const d = await fetchAuditPage(r906Audit.lastId);    // 只用已收到的 lastId，不用 latest_id
      const rows = (Array.isArray(d.items) ? d.items : []).slice()
        .sort((a, b) => Number(a.id) - Number(b.id));
      let got = 0;
      for (const it of rows) {
        const id = Number(it.id);
        if (!Number.isFinite(id) || id <= r906Audit.lastId || r906Audit.seen.has(id)) continue;
        r906Audit.items.push(it);
        r906Audit.seen.add(id);
        r906Audit.fresh.add(id);
        r906Audit.lastId = Math.max(r906Audit.lastId, id);
        got++; added++;
      }
      hasMore = d.has_more === true;
      gap = gap || d.has_gap === true;
      if (!hasMore) break;
      if (!got) { hasMore = false; gap = true; break; }     // 满页但无新增：不要死循环
    }
    if (r906Audit.items.length > 500) {                     // 第一版只留窗口，避免无限增长
      r906Audit.items = r906Audit.items.slice(-500);
    }
    if (added) {
      renderAudit();
      const list = $('auditList'); if (list) list.scrollTop = 0;  // 自动滚动：新事件在最上
      clearTimeout(r906Audit.freshTimer);
      r906Audit.freshTimer = setTimeout(() => { r906Audit.fresh.clear(); renderAudit(); }, 5000);
    }
    auditStatus(`已是最新 · 共显示 ${r906Audit.items.length} 条` +
      (hasMore ? ' · 还有更多未取完，下次刷新继续' : '') +
      (gap ? ' · 部分区间未覆盖（has_gap）' : ''));
  } catch (e) {
    auditStatus('更新失败，将自动重试：' + (e.message || '未知错误'));
  } finally { r906Audit.busy = false; }
}
```

### 4.4 绑定、暂停、轮询（同段 JS）

```js
function initAuditLog() {
  if (!r906Audit.bound) {
    r906Audit.bound = true;
    $('auditPause').addEventListener('click', () => {
      r906Audit.paused = !r906Audit.paused;
      $('auditPause').setAttribute('aria-pressed', String(r906Audit.paused));
      $('auditPause').textContent = r906Audit.paused ? '继续' : '暂停';
      auditStatus(r906Audit.paused ? '已暂停（列表不更新；继续后补取新记录）'
        : (r906Audit.loaded ? `已是最新 · 共显示 ${r906Audit.items.length} 条` : '正在恢复…'));
      if (!r906Audit.paused) (r906Audit.loaded ? pollAudit() : loadAuditInitial());
    });
    $('auditRefresh').addEventListener('click', () => {
      if (r906Audit.loading || r906Audit.busy) return;
      loadAuditInitial();                                   // 重新取最近 N 条（含暂停时的手动刷新）
    });
  }
  if (!r906Audit.timer) {
    r906Audit.timer = setInterval(() => {
      if (r906Audit.paused || document.hidden || ($('panel-audit') || {}).hidden) return;
      if (r906Audit.loaded) pollAudit(); else loadAuditInitial();   // 初次失败也每 5s 重试
    }, 5000);
  }
  if (!r906Audit.loaded) { if (!r906Audit.loading) loadAuditInitial(); }
  else if (!r906Audit.paused) pollAudit();
}
```

行为说明：
- **轮询触发**：第一次切到「操作日志」由 `selectTab` 调 `initAuditLog()`；之后每 5s，仅当 `panel-audit` 未隐藏且 `document.hidden===false` 且未暂停时才发请求。离开 tab 后不拉取；回来立即补一次。
- **倒序/自动滚动**：API 升序 → 渲染用 `sort((a,b)=>Number(b.id)-Number(a.id))`（最新在上）；初次加载、收到新事件、恢复后都把 `#auditList.scrollTop=0`。这满足「自动滚动到最新」，用户要读旧记录就点暂停（暂停能阻止列表重绘/滚动）。
- **暂停**：暂停期间不发请求、不重绘、不滚动；继续时用原 `lastId` 立即补取（`after` 不会丢记录，若新事件多会分周期按 `has_more` 继续取）。暂停中「刷新」是显式动作，会重新拉最近窗口并高亮。
- **新事件高亮**：仅新加入 `fresh` 的 id 有 `.is-new`（蓝绿左边框 + 浅底），5s 后清掉重绘；重绘不改变滚动位置（清 highlighter 时无新增不会执行 `scrollTop=0`）。
- **错误**：保留已显示记录不清空；状态栏提示，5s 自动重试。401 由 `api()` 跳登录。
- **无过滤/搜索/旧记录翻页**：第一版不做；若需要「按人筛选」等，加前端 filter，不要改接口（API 目前无 filter 参数）。
- `role="log"` 配 `aria-live="off"`：避免每 5s 自动播报打断读屏；状态用 `role="status"` 单独播报。`esc()` 全部用于服务端字段。

### 4.5 只有 20 分钟的第一版（最省事但仍可用）

按以下顺序做，够用且不牺牲正确性：
1. `index.html`：加 tab（§1.2(1)）、panel 的极简 HTML/CSS（§4.1/4.2）、`pages.audit`、`selectTab` 调用点。（约 6 分钟）
2. 加 `loadAuditInitial` + `renderAudit` + 一个 5s 的 `setInterval`（检查面板可见/未暂停才 `pollAudit`）。（约 6 分钟）
3. 加暂停按钮（只切一个 `paused` 布尔，暂停不发请求即可）+ 新事件 id 集合做 `.is-new` 高亮 5 秒（可省掉 5s 定时清除，保留到下次渲染也行）。（约 4 分钟）
4. 初始加载/新增后 `scrollTop=0`；状态行写「最近 N 条」或「已暂停」。（约 2 分钟）
5. 暂不做：`has_more` 多层翻页（只取一页，状态注明「最近 100 条」）、500 条截断、`has_gap` 文案、手动刷新按钮、`role=log` 细节打磨。（留着以后补；注意即使不做翻页，也**不要**把 `after` 设成 `latest_id`）

一个更「土」但可接受的 20 分钟替代：如果连自动轮询都来不及，至少给 tab 加「刷新」按钮，打开/点击时 `GET /api/audit/recent?limit=100` 并倒序渲染；但这样就别宣传「实时/自动滚动」。

---

## 5. 账号管理 UI：独立 `/accounts` 页面最稳

### 5.1 建议

**独立 `/accounts` 页面**（不是 index 里的新 panel，也不是新 tab）。

理由：
- 管理功能仅 admin 使用、频率低；放独立页可让后端对页面本身做 admin 门禁（非 admin 直接 403/跳回首页），不必把整套账号 DOM 暴露给普通成员。
- `index.html` 已 500KB/7565 行，内嵌 panel 会继续膨胀，且没有前端 router；`/accounts` 复用 r905 `/remote-access` 的「自包含 HTML + 内联 CSS/JS + CSP」模式即可。
- 页面可单独刷新、单独做响应式，出错不影响主流程；后端 `/api/accounts` 已由 r906-accounts 设计好，页面只是薄壳。
- 入口：仅在 `auth.user.role === 'admin'` 时，把 §2.1 账号块里的 `#accountsLink` 设为 `hidden=false`；桌面和移动端都从侧栏进入（折叠态先展开）。普通成员看不到链接（后端仍必须返回 403）。

### 5.2 页面最小结构

```
LabScope · 账号管理                    [← 返回 LabScope]  [退出]
当前管理员：显示名 (@username)

[+ 新建账号] （展开表单）
  用户名[必填] 显示名（可选） 初始密码[type=password，必填] 角色[admin/member] 
  [x] 首次登录必须改密码（must_change_password=true）   [创建] [取消]
  提示：用户名/密码规则以服务端 400 返回为准；成功后清空密码框，绝不回显。

账号列表（GET /api/accounts）
┌────────┬────────┬───────────────┬────────┬────────────────┐
│ 用户名 │ 显示名 │ 角色（下拉）  │ 状态   │ 操作           │
│ alice  │ 管理员 │ [管理员 v]    │ 启用   │ 重置密码 / 禁用│
│ bob    │ Bob    │ [成员 v]      │ 禁用   │ 重置密码 / 启用│
└────────┴────────┴───────────────┴────────┴────────────────┘
```

- 新建：POST `/api/accounts` `{username, password, display_name?, role:'member'|'admin', must_change_password?}`；成功 201 → 清空敏感字段 → 重拉列表。密码框 `type=password autocomplete=new-password`；显示名可空。不要把密码写进 DOM dataset/console/localStorage。
- 角色变更：行内 `<select>` 触发 PATCH `/api/accounts/<id>` `{role}`；成功用返回 user 更新行；失败恢复原值并 `role="alert"` 显示错误（400/409 等）。自己在 UI 上禁用（`disabled`）自己的角色下拉（服务端还会拦）。
- 启用/禁用：PATCH `/api/accounts/<id>` `{enabled:false|true}`；禁用前 `confirm()`；自己/最后一个启用 admin 服务端会 400/409，显示服务端错误文案。
- 重置密码：行内按钮打开 `<dialog>`（或展开一行表单），输入新密码 + 是否首次登录改密（默认勾选）；POST `/api/accounts/<id>/reset_password` `{password, must_change_password:true}`；成功后提示「已重置；该用户所有会话已失效，需用新密码重新登录」，**不显示密码**。注意这是有副作用的操作，点击按钮后不要乐观更新。
- 角色仅 `admin` / `member`；不要自造 `operator` 等角色。

### 5.3 页面 JS 薄壳（最小骨架）

```js
const A = { csrf: '', me: null, accounts: [] };

function aHeaders(extra) {
  return Object.assign({}, extra || {}, A.csrf ? { 'X-CSRF-Token': A.csrf } : {});
}
async function aLoad() {
  const st = await (await fetch('/api/auth/status', { cache: 'no-store' })).json();
  if (!st.authenticated) { location.replace('/login?next=%2Faccounts'); return; }
  if (!st.user || st.user.role !== 'admin') { location.replace('/'); return; }
  A.csrf = st.csrf_token || '';
  A.me = st.user;
  const r = await fetch('/api/accounts', { cache: 'no-store' });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.ok === false) throw new Error(d.error || ('HTTP ' + r.status));
  A.accounts = d.accounts || [];
  renderAccounts();
}
async function aWrite(url, method, body) {
  const r = await fetch(url, {
    method, headers: aHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body || {})
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok || d.ok === false) {
    const err = new Error(d.error || ('HTTP ' + r.status));
    err.status = r.status; err.code = d.error_code || '';
    throw err;
  }
  return d;
}
// 维护表单：aWrite('/api/accounts','POST',{username,password,display_name,role,must_change_password:true})
// 行内：aWrite('/api/accounts/'+encodeURIComponent(id),'PATCH',{enabled:false|true})
//        aWrite('/api/accounts/'+encodeURIComponent(id),'PATCH',{role:'member'|'admin'})
// 重置：aWrite('/api/accounts/'+encodeURIComponent(id)+'/reset_password','POST',{password,must_change_password:true})
```

- 页面必须 `esc()`/`textContent` 渲染 username/display_name；`Cache-Control: no-store`；不要引用外部字体/脚本（沿用 r905/r906 模板的内联 CSP 风格）。
- 非管理员直接访问 `/accounts`：服务端返回 403 页面或 302 `/`，不要只靠客户端 `location.replace('/')` 隐藏。
- 加载失败/403 `account_admin_required`/CSRF 失效：在页面顶部 `role="alert"` 明文提示，不清空已经填的表单（除密码）。
- 页面上的「当前用户」用 `A.me.display_name || A.me.username`；`must_change_password` 处理后同 §2.5。

### 5.4 实现落点建议

当前 `src/account_templates_r906.py` 只有登录页模板（其文件注释也写「账号管理由 API + lead 的 UI 负责」）。推荐：
- 在 `src/account_templates_r906.py` 追加 `_ACCOUNTS_HTML` 和 `render_accounts_page(...)`，或新建 `src/account_templates_r906.py` 同目录的独立页面模板文件；
- 在 accounts 模块的注册函数里加 `GET /accounts`，仅 admin 可访问（未登录 302 `/login?next=/accounts`，非 admin 403）；
- 不要在 `ui/` 放一个未鉴权的静态 `accounts.html` 当管理页。若时间紧，至少由 Flask 路由读取模板并做 admin 检查。
- **不建议**把账号管理塞进 index.html 的主 tab：除了文件膨胀，还会让「普通成员也加载 admin 表单」且难以单独做页面级 403。

---

## 6. 登录页：r906 已有现成模板；r904 仅在仍走旧页时按 diff 改

### 6.1 现成可用：`src/account_templates_r906.py`（已落盘）

该文件已是要求的用户名+密码+错误提示页，不需要再改 r904：
- 表单字段 60-70 行：`#username`（`type=text autocomplete=username autocapitalize=off spellcheck=false maxlength=64 autofocus required`）、`#password`（`type=password autocomplete=current-password maxlength=1024 required`）、显示/隐藏密码按钮 `#tg`、`#m` 是 `role="alert" aria-live="assertive"`。
- JS 88-108 行：`submit` 阻止默认；trim 用户名但**不 trim 密码**；空值提示「请输入用户名和密码」；`fetch('/api/auth/login',{...body:{username,password,next:NEXT}})`；成功 `location.replace(d.next || NEXT || '/')`；**401 统一「用户名或密码错误」**；429 用 `d.error` 或「尝试次数过多，请稍后再试。」；密码清空并 focus；`finally` 恢复按钮；网络错误独立提示。错误一律 `textContent`，无 XSS。
- 59 行 `__NO_ACCOUNT_NOTICE__`、115-118 行 `_NO_ACCOUNT_NOTICE`、121-129 行 `render_login_page(next_path, has_users=True)`：无任何账号时只显示「当前还没有任何账号。请管理员在服务器本机创建首个管理员（仅本机命令行，本页面不开放初始化）」。**没有网页初始化入口**，符合安全边界。
- 13 行 CSP：`default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'`；无外部依赖。
- 只需确保：r906-accounts 启用时 `/login` 渲染的是这个 `render_login_page(...has_users=False)`，而不是 r904 的旧 `_LOGIN_HTML`。这同时避免两个模块争抢 `/login`。

**可选小增强（不改安全模型）**：当前无账号提示没给命令。建议把 115-118 行改成（仅提示文字，不是表单/按钮/接口）：

```python
_NO_ACCOUNT_NOTICE = (
    '<div class="banner" role="status">当前还没有任何账号。请在服务器本机的终端运行：'
    '<br><code>python src\\accounts_r906.py init-admin --root . --username admin --display-name 管理员</code>'
    '<br>按提示用 getpass 输入两次密码（至少 12 位）。本页面不开放网页初始化。</div>'
)
```

并给 `.banner code` 加 `word-break:break-all`（避免手机溢出）。措辞按最终 CLI 实现为准；**不要**把密码作为命令参数、不要给登录页加「初始化」按钮或 `/api/auth/init-*` 接口。

### 6.2 若仍走旧 r904 `_LOGIN_HTML`：最小字段 diff（`src/remote_access_r904.py`）

旧页 321-332 行是单密钥 `#key`；339-355 行 JS 发送 `{key,next}`、401 显示「专属密钥不正确」。最小改动：
- 321-327 行：标题/提示改用户名+密码；在 `#key` 的位置放 `#username` + `#password`。可直接用下面这块替换旧 `<h1>…</form>` 内对应部分：

```html
<h1>登录 LabScope</h1>
<p class="hint">使用管理员为你创建的账号登录。</p>
<form id="f" autocomplete="on" novalidate>
  <label for="username">用户名</label>
  <input id="username" name="username" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="64" placeholder="输入用户名" required autofocus />
  <label for="password">密码</label>
  <div class="keyrow">
    <input id="password" name="password" type="password" autocomplete="current-password" maxlength="1024" placeholder="输入密码" required />
    <button type="button" class="toggle" id="tg" aria-label="显示密码">显示</button>
  </div>
  <button type="submit" class="go" id="go">登录</button>
  <div class="msg" id="m" role="alert" aria-live="assertive"></div>
</form>
```

- 样式 300 行：旧 `input[type=password],input[type=text]` 用等宽字体，可保留；给 `label` 14px 上下间距（旧 298 行只 6px）或直接用 r906 模板样式。`#key` 的 `keyrow` 类改挂到密码行；旧 `tg`/`go`/`m` id 不变。
- JS 339-355 行改成：

```js
var f=document.getElementById('f'), u=document.getElementById('username'), p=document.getElementById('password');
var m=document.getElementById('m'), go=document.getElementById('go'), tg=document.getElementById('tg');
tg.addEventListener('click', function(){
  var show=p.type==='password'; p.type=show?'text':'password';
  tg.textContent=show?'隐藏':'显示'; tg.setAttribute('aria-label',show?'隐藏密码':'显示密码'); p.focus();
});
f.addEventListener('submit', async function(e){
  e.preventDefault();
  var username=(u.value||'').trim(), password=p.value||'';
  if(!username || !password){ m.textContent='请输入用户名和密码。'; m.className='msg err'; (username?p:u).focus(); return; }
  go.disabled=true; go.textContent='登录中…'; m.textContent=''; m.className='msg';
  try{
    var r=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({username:username,password:password,next:NEXT})});
    var d=await r.json().catch(function(){return {};});
    if(r.ok && d && d.ok){ go.textContent='登录成功，正在进入…'; location.replace(d.next||NEXT||'/'); return; }
    if(r.status===401){ m.textContent='用户名或密码错误'; m.className='msg err'; }
    else if(r.status===429){ m.textContent=(d&&d.error)||'尝试次数过多，请稍后再试。'; m.className='msg err'; }
    else { m.textContent=(d&&d.error)||('登录失败（HTTP '+r.status+'）'); m.className='msg err'; }
    p.value=''; p.focus();
  }catch(err){ m.textContent='网络连接失败，请检查网络后重试。'; m.className='msg err'; }
  finally{ go.disabled=false; go.textContent='登录'; }
});
```

- 把 321-332 行提示中的「专属密钥」文案一起改成「账号密码」；保留 279 行 CSP、335 行 noindex 等。
- 若 r906-accounts 已接管 `/login`，**不要**再改 r904（以免重复登录路径抢注册）；上面只是旧页 fallback 的 diff。

### 6.3 首次无账号：安全设计

r906-accounts 的契约已经很对，UI 只需遵守：
- **不提供网页初始化管理员**：`/login` 只在 `has_users=False` 时显示静态提示（§6.1）；不要按钮、不要隐藏表单、不要「默认 admin/admin123」。
- 首管理员只能服务器本机终端：`python src\accounts_r906.py init-admin --root . --username admin --display-name 管理员`，密码通过 `getpass` 输入两次、≥12 位、仅空库；不要将密码作为命令行参数/环境变量/日志。
- 不在公共网络公布「本机初始化页面」。可选的更好体验是引导管理员到服务器桌面开终端（或带外 SSH）；不需要新增 HTTP 路由。若产品坚持要「本机网页初始化」，最低也要同时满足「仅 loopback Host+来源」「空库」「一次性、短时、高熵 token 只打印在服务器终端」「单次使用并审计」「成功后永久失效」——这需要更多后端安全评审，**不建议在 20 分钟版本里做**。
- 如果页面是经反代/隧道访问的，Host 可被伪造，单靠 `127.0.0.1` 判断不够；所以不要用「仅本机 Host」作为网页初始化的唯一门槛。

---

## 7. 建议落地顺序与可接活清单

### 7.1 顺序（先低风险、可独立验证）

1. **后端接线**：合并 `/api/auth/status`（含 `user`+`csrf_token`），避免 r904/r906 重复路由；让业务写路由从 `g.user` 覆盖身份；接入 audit sink；账号 API 就绪。前端契约必须先稳定。
2. **index.html 认证壳**：`loadAuth` + `csrfHeader`/`api()` 注入 + 5 处裸 fetch + 账号块/退出 + `applyIdentityUI`（reviewer/by 只读、三处 prompt 改 confirm、`invBy` 不清空）。
3. **操作日志面板**：§4 的 HTML/CSS/JS + tab/pages/selectTab 三处；先不碰旧业务逻辑。
4. **`/accounts` 独立页**（新模板/路由，不动 index 布局）；`#accountsLink` admin 显示。
5. **`must_change_password` 强制改密** + 手机/PWA/窄屏手测（`1000px` 抽屉、`640px` 顶栏、低高度侧栏滚动）。
6. 可选清理：后端确认覆盖后删除前端 `reviewer`/`by` payload 字段、`r906` 日志页加 `has_more`/`has_gap` 细节。

### 7.2 可接活清单（每项可独立交付）

- **A. `index.html` 认证壳**（约 80-120 行）：`loadAuth/csrfHeader/api()` 注入、5 处裸 fetch 补 CSRF、401 跳 `/login`、账号块+退出、`applyIdentityUI` + `invBy` 行清理、三处 `prompt()` 改确认；依赖：r906 状态合并完成。
- **B. `index.html` 操作日志面板**：§1.2 的 4 个接入点 + §4 的 HTML/CSS/JS；依赖：`/api/audit/recent` 已注册/登录 gate 正常。
- **C. `/accounts` 独立页**：服务端 admin gate 的模板页 + 新增/禁用/重设密码/改角色四类调用；依赖账号 API + `/api/auth/status`。
- **D. 登录/首账号体验**：用 `account_templates_r906.render_login_page` 渲染；加 §6.1 的无账号 CLI 提示；确认启用 r906 时 `/login` 不是 r904 旧页。
- **E. 后端身份覆盖 + 审计补齐**（不在本报告范围，但必须有人做）：`server.py` 业务写路由用 `g.user` 覆盖 `reviewer/by/approved_by/actor`；业务写操作调用 audit sink；否则「操作日志」看不到复核/配置类操作、且前端只读仍是装饰。
- **F. 验证建议**：用静态检查 grep 所有 `data-panel` 与 `pages` 键一一对应、所有 `.panel` id；用 node 语法检查注入后的 `<script>`；在 1000px/640px 宽度及 `.collapsed` 下检查账号块；用未登录/普通成员/admin 三种身份手测 `/accounts` 与 `/api/accounts`（普通成员 403）、CSRF 缺失 403、过期会话 401 跳转；用暂停期间制造新日志验证恢复后不丢 id、不跳洞。

---

## 附录 A：本次实际核对的关键行（快照）

- 侧栏结构：`ui/index.html` 922-953；tab 932-948；`.account-box` 建议位置 948/949 之间。
- `.topbar`/`.top-actions`：955-969；≤640 规则 716-729。
- `bindWorkspace`：2339-2383；`data-go` 绑定 2351；`boot()` 2386-2446；`boot();` 7562。
- `selectTab`：3494-3519；`switchPage`：2225-2236；`bindEvents` tab 绑定 4215-4226。
- `api()`：2142-2166（改 `fetch` 注入 CSRF / 401 跳转）。
- 身份写点：1275/3464/3470/3474；1311/3770/3784/3787；1327/3912/3923；1354/7520/7525；1401/4130/4139-4142/4143；4181/4188；1439/7179/7184-7195；7318/7323、7334/7339、7352/7357；3275、3312、3343。
- `approved_by` 只读显示：7285、7310；`actor`/`operator` 在 `ui/index.html` 中无匹配。
- r906-accounts 已落盘登录模板：`src/account_templates_r906.py` 60-70（字段）、88-108（submit/错误）、115-118（无账号提示）、121-129（render）；收尾时 `src/accounts_r906.py`（1535 行）与 `src/audit_r906.py`（1173 行）也已落盘（见 §8），初稿引用行号仍以原 index 快照为准。
- r906-audit 契约与 r906-accounts 契约来自本会话消息（2026-12-24）；上线前以最终代码为准。

## 附录 B：不改源码的验证命令（供落地后使用）

```powershell
# 枚举写点（应仅剩下 api() 内部 fetch 与 5 处显式 csrfHeader 的裸 POST）
Select-String -Path ui/index.html -Pattern 'method\s*:'
# 检查 tab / panel 对应
Select-String -Path ui/index.html -Pattern 'data-panel="|id="panel-'
# 检查 review/by 出现位置
Select-String -Path ui/index.html -Pattern 'reviewer|approved_by|\bactor\b|\boperator\b|invBy'
```

（初稿完；以下为实际落地追加。）

---

## 8. 落地记录（追加）：已按 lead 指示实际修改 `ui/index.html`

- 时间：2026-12-24 02:04 之后；范围：**仅** `ui/index.html`（本子任务）与本报告；未改 `app/server.py`、r905、`ui/materials`、登录页；未启停服务/隧道。
- `git diff --stat -- ui/index.html`：`1 file changed, 310 insertions(+)`；`git diff --check` 无输出；`index.html` 收尾为 7872 行 / 520955 bytes（原型 7565 行 / 504850 bytes）。
- 说明：下面行号是落地后的最终行号（与 §1-§7 初稿引用不同）。初稿里的「在 `api()` 内注入 CSRF + 5 处裸 fetch 手动补」**已被 lead 的全局 fetch 包装方案取代**，最终代码没有在 `api()` 里重复加 header，也没有逐个改 5 处裸 fetch。

### 8.1 实际改动位置（最终行号）

| 改动 | 最终位置 | 说明 |
|---|---|---|
| 新增 `<style id="r906-style">` | 888-937 行 | 账号块、折叠/≤640 规则、操作日志列表/高亮/移动端样式 |
| 安全管理的「操作日志」tab | 987 行（`tab-inventory` 之后） | `id="tab-audit" data-panel="audit"`，复用 `#ic-history` |
| 侧栏账号块 `#accountBox` | 995-1006 行（`.tabs` 后、`.connection` 前） | 头像/显示名/角色/`#accountsLink`/`#accountMsg`/退出按钮；默认 `hidden` |
| `#panel-audit` | 1537-1553 行（`panel-settings` 前） | 状态行、暂停/刷新、`role="log"` 列表 |
| `pages.audit` | 2248 行 | 分类「安全管理」 |
| 退出按钮监听 | 2426-2427 行（`bindWorkspace`） | confirm 后 `logoutAccount()` |
| `boot()` 调 `loadAccount()` | 2463 行 | 不阻塞原有 boot；失败/404/无 user 自行隐藏 |
| `selectTab` 调 `initAuditLog()` | 3596 行 | 只在该 tab 打开时初始化；点击/键盘仍走原 `.tab` 绑定 |
| `renderAccount/loadAccount/logoutAccount` | 7641-7680 行 | `GET /api/auth/status`；只认 `data.user`；退出 POST 后 `location.replace('/login')` |
| 操作日志 JS | 7682-7830 行 | `r906Audit`、`loadAuditInitial`、`pollAudit`、`initAuditLog`、`renderAudit` |
| 全局 `window.fetch` 包装 | 7832-7867 行 | 见 8.2 |
| `boot();` | 7869 行 | 包装在 boot 前安装；所有运行时 fetch 都会经过它 |

### 8.2 全局 fetch CSRF 包装（最终语义）

```js
(function () {
  const nativeFetch = window.fetch ? window.fetch.bind(window) : null;
  if (!nativeFetch) return;
  function readCookie(name) { /* document.cookie 逐项解析，decodeURIComponent 失败回退原值 */ }
  function requestMethod(input, init) {
    let method = init && init.method;
    if (method === undefined || method === null || method === '') {
      method = (input && typeof input === 'object' && typeof input.method === 'string') ? input.method : 'GET';
    }
    return String(method || 'GET').toUpperCase();
  }
  window.fetch = function (input, init) {
    const method = requestMethod(input, init);
    if (method === 'GET' || method === 'HEAD' || method === 'OPTIONS') return nativeFetch(input, init);
    const token = readCookie('labscope_csrf');
    if (!token) return nativeFetch(input, init);
    const headers = new Headers();
    const reqHeaders = (input && typeof input === 'object' && input.headers) ? input.headers : null;
    if (reqHeaders) new Headers(reqHeaders).forEach((value, key) => headers.set(key, value));
    if (init && init.headers) new Headers(init.headers).forEach((value, key) => headers.set(key, value));
    if (!headers.has('X-CSRF-Token')) headers.set('X-CSRF-Token', token);
    return nativeFetch(input, Object.assign({}, init || {}, { headers }));
  };
})();
```

- 每次非安全请求从 `document.cookie` 现读 `labscope_csrf`（不缓存、不落 localStorage）；登出/失效后自动不再带旧 token。
- 方法取 `init.method`，没有则取 `Request.method`，否则 `GET`；大小写不敏感地转大写后判断。
- 同时合并 `Request.headers` 与 `init.headers`（后者覆盖前者）；`Headers` 实例、普通对象都经 `new Headers(...)` 处理。
- **不重复加**：合并后用 `headers.has('X-CSRF-Token')`（大小写不敏感）判断，已有就原样保留；不会覆盖调用方已有的 token。
- 无 cookie / 安全方法时直接把原始 `(input, init)` 交给原生 fetch，不改变请求；不修改调用方传入的 `init`/`headers` 对象；保留 `signal`、`body`、`credentials`、FormData 等 `init` 字段。
- 该包装覆盖所有 `fetch` 调用（包括 `api()`、`runTwin`、`/api/feedback`、`promote/rollback` 等），所以初稿里的 5 处裸 fetch 无需逐个补 header。

### 8.3 实际实现的行为细节

**账号块**
- `loadAccount()` 只在 `boot()` 开头调用一次；任何异常、非 2xx、响应没有 `user` 都 `renderAccount(null)` → `#accountBox.hidden=true`，不占用侧栏空间（兼容本地/旧模式）。
- 显示名取 `user.display_name || user.username || '当前用户'`；副行 `@username · 管理员/成员`；全部用 `textContent`。
- `#accountsLink` 默认 `hidden`，仅 `user.role === 'admin'` 显示 `href="/accounts"`；本子任务未新建该页面（见 §5 建议）。
- 「退出」按钮在 `bindWorkspace()` 绑一次；点击 `confirm('退出当前登录？')` → `fetch('/api/auth/logout',{method:'POST'})`；CSRF 由全局包装从 cookie 注入。成功后 `location.replace('/login')`；失败保留页面、恢复按钮并在 `#accountMsg` 显示「退出失败：…，请重试」。
- 折叠态（≥1001px 的 `.collapsed`）只显示头像；≤640px 退出按钮 44px 高；账号块位于 `.tabs` 与 `.connection` 之间，不影响顶栏。

**操作日志**
- API 按实际落盘契约：`GET /api/audit/recent?limit=100`，初始无 `after`；之后 `after=<r906Audit.lastId>`，其中 `lastId` 只推进到实际收到并加入列表的 item.id；**不使用响应的 `latest_id` 作游标**。
- `has_more=true` 时同轮继续翻页（最多 4 页/轮，避免卡死）；`has_more` 但本轮 0 条新增则停止；下个 5s 周期继续。初始 `has_older=true` 在状态栏显示「还有更早记录未加载」（不把它误报为数据缺口）；`has_gap` 与 `has_more` 同义，**未当作数据空洞展示**。
- 已按实际 item 语义渲染：`result` 为 `ok`/`error` → 「成功/失败」badge；`status` 为 HTTP 数字码时显示 `HTTP 200/401/...`；`actor.display_name || actor.username`，失败登录（actor 为 null 但有尝试 username）显示尝试用户名；`ts` 用 `new Date(ts).toLocaleString('zh-CN',{hour12:false})`，无效时回退原文；所有字段 `esc()`。`event/action`、目标 `target.label` 展示为 meta 行。
- 倒序显示（最新在上，`sort((a,b)=>Number(b.id)-Number(a.id))`）；初始加载/收到新增/恢复后 `auditList.scrollTop=0` 自动置顶；新加入 id 加 `.is-new` 高亮 5 秒后清除（`freshTimer`）。
- 暂停按钮：切换 `r906Audit.paused`，`aria-pressed` 与文案更新；暂停时不发轮询、不重绘、不滚动；继续时立即用原 `lastId` 补取。暂停中手动点「刷新」会重新取最近窗口（显式操作，可接受）。
- 5s 定时器只在 `panel-audit` 未隐藏且 `document.hidden===false` 且未暂停时工作；首次失败也由计时器每 5s 重试（`loadAuditInitial`），并显示友好错误。失败保留已有记录；`busy/loading` 防并发重入。
- 列表上限保留最近 500 条窗口；空态/加载/无新记录/被截断（has_older）/错误都有中文状态行；`role="log" aria-live="off"` 避免 5s 重播打断读屏，状态行单独 `aria-live="polite"`。
- 未做（不在本次 lead 的四项指示内）：`reviewer` 等输入只读/去掉自报身份/三处 `prompt()` 改确认、未做 401 统一跳登录、`must_change_password` 强制改密弹窗、`/accounts` 页面、独立 `/accounts` 的后端 admin 页面门禁。这些仍是 §2-§6 的方案，**服务端用 `g.user` 覆盖 reviewer 仍需按 r906-recon 的 13 个读点另做**；前端日志/账号功能不依赖这些未做项。

### 8.4 验证记录（已实际执行）

- 行内脚本语法：提取 `ui/index.html` 两个 `<script>` 块用 Node `new Function` 编译 → 全部通过（主脚本 6047 行）。
- 结构检查：所有 `data-panel` 都有对应 `id="panel-*"`，反之亦然；新增 13 个关键 id 全部存在（`tab-audit/panel-audit/accountBox/...`）。脚本对模板字面量里 `${esc(...)}` 形式的重复 id 报警属于误报（不是静态 DOM id）。
- 全局 fetch 包装：用从实际文件截取的 IIFE 在 Node VM + mock fetch 中验证 9 个情形，全部通过：GET 不加；POST 无 header 加 `X-CSRF-Token` 并保留 `Content-Type`；调用方原有小写 `x-csrf-token` 不被覆盖/不重复；`Headers` 实例；`Request` 自带 header + `init.headers` 合并、且已有 token 不重复加；POST Request 加 token；无 cookie 不处理；OPTIONS/HEAD 不加；调用方原 headers 未被修改。
- 操作日志逻辑：Node VM + mock DOM/api 验证通过：初始无 `after`；第二次请求为 `?limit=100&after=2`；暂停时不发请求；`has_more` 多页时按实际末条 id 发 `after=3` → `after=5`、最终到 id 6；结果/HTTP 状态渲染为「失败 / HTTP 401」「成功」；初始 `has_older` 提示；失败 state 保留原 3 条并显示「更新失败…已有记录保留」。**该验证是逻辑单测，不是浏览器 E2E。**
- Python/JSON：`.venv\Scripts\python.exe -m py_compile src\accounts_r906.py src\audit_r906.py src\account_templates_r906.py` → exit 0；用当前 API 字段构造 `result=error,status=401` 的响应样例并经 `json.loads(json.dumps(..., ensure_ascii=False))` → 通过。未改 Python 源码。
- 未做：启动服务/浏览器手测（遵守原只读/不启停约束，且 lead 本次也只要求改 UI + 简单验证）；手机宽度截图未做，CSS 按现有 1000px/640px 规则设计。目标浏览器验收清单见 §7.2 F。

### 8.5 接下来可接的活（按最新落盘状态）

1. **后端接线（lead）**：`accounts_r906.install_accounts_access(...)` + `audit_r906.install_audit_r906(...)`（两者互斥于 r904；accounts 先于 audit 以便 `g.user` 可用）；确认 `/api/audit/recent` 的 route 在登录门禁之后可读。
2. **server 身份覆盖**：按 `r906-recon` 报告 §4/§6 的 13 个直接读 `reviewer/by/approved_by/actor` 的路由 + 2086 合成假 actor，改成 accounts 开启用 `g.user.display_name`；否则前端仍会发送旧字段（本次未改 reviewer 输入）。`r906-recon` 还指出 `display_name` 长度已由 accounts 收窄到 ≤50 适配 reviewer 上限。
3. **UI 二批**：把 `#eventQuickReviewer/#eventReviewer/#alertEscalationReviewer/#bboxReviewer/#fbReviewer/#invBy` 只读当前用户并改标签；三处 `prompt()` 改只读确认；后端确认覆盖后删除 payload 的 `reviewer/by`；视需要去 `reviewer:'gui'`。
4. **`/accounts` 独立页**：按 §5 设计新建服务端 admin gate 的模板/路由；index 的 `#accountsLink` 已经为 admin 显示、默认隐藏，可直接用。
5. **后续增强**：操作日志 401 跳登录、`has_older` 的「加载更早」需要后端加 `before`（当前只有 `has_older` 标志，无翻页接口）；`must_change_password` 强制改密弹窗；浏览器 E2E（1000/640px、三身份、CSRF 缺失/错误、过期 401、多标签页暂停/恢复）。

（报告完，含落地追加段。）

